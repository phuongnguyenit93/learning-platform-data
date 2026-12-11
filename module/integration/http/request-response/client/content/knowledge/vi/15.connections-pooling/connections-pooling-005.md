# HTTP/2 stream concurrency và khác biệt với số kết nối vật lý

Trong HTTP/1.1, khi cần gửi nhiều request cùng lúc đến một dịch vụ, client thường phải mở nhiều kết nối TCP hoặc tổ chức hàng đợi theo từng kết nối. **HTTP/2** thay đổi mô hình này bằng **multiplexing**: một kết nối vật lý có thể chứa nhiều **stream** hoạt động đồng thời. Đây là nền tảng quan trọng để thiết kế connection pool cho ứng dụng tích hợp dịch vụ, nhưng cũng là nguồn gốc của một nhầm lẫn phổ biến:

> **Một kết nối HTTP/2 không đồng nghĩa với một request đang chạy. Một trăm request đồng thời cũng không có nghĩa phải mở một trăm socket.**

Bài thuộc chương **Kết nối và pool** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Chủ đề trực tiếp là **HTTP/2 stream concurrency và khác biệt với số kết nối vật lý**, xét cả thông số giao thức, cách connection pool phân bổ stream, giới hạn từ server, flow control, timeout, retry và quan sát vận hành. Các ví dụ dùng **JDK HttpClient** và **Spring WebClient trên Reactor Netty**; khi đánh giá Apache HttpClient 5 cũng cần phân biệt classic và async transport.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **HTTP request**, **HTTP/2 stream**, **connection**, **socket TCP/TLS** và **pool**.
2. Giải thích vì sao nhiều stream có thể chạy trên một kết nối HTTP/2.
3. Hiểu **SETTINGS_MAX_CONCURRENT_STREAMS**: ai công bố, nó giới hạn chiều nào và stream nào được tính.
4. Phân biệt giới hạn số stream với **flow-control window**, băng thông, CPU và số luồng Java.
5. Ước lượng năng lực concurrency của pool mà không nhầm phép tính lý tưởng với throughput thực tế.
6. Cấu hình HTTP/2 và giới hạn đồng thời ở JDK HttpClient và Reactor Netty.
7. Nhận diện những trường hợp pool mở thêm kết nối, request phải xếp hàng, stream bị reset hoặc kết nối nhận GOAWAY.
8. Lập kế hoạch đo đạc, kiểm thử và vận hành để tránh pool starvation và lỗi timeout khi tải cao.

## 2. Bốn khái niệm phải tách riêng

| Khái niệm | Bản chất | Đơn vị hay gặp |
| --- | --- | --- |
| **HTTP request** | Một thao tác ứng dụng gửi tới server: GET, POST, PUT… | Số request; requests/s |
| **HTTP/2 stream** | Một luồng trao đổi frame độc lập về mặt giao thức bên trong một connection | Active streams; pending streams |
| **Kết nối vật lý** | Một đường truyền TCP, thường có TLS khi gọi HTTPS | TCP sockets; active/idle connections |
| **Connection pool** | Bộ quản lý tạo, tái sử dụng, giới hạn và đóng các connection | Max connections; pending acquire |

Với kết nối HTTP/2 qua HTTPS điển hình:

~~~text
                 Một kết nối vật lý TCP + TLS
       +-----------------------------------------------+
       | Connection #1                                 |
       |                                               |
       | Stream 1   GET /products/42   HEADERS, DATA  |
       | Stream 3   GET /products/43   HEADERS, DATA  |
       | Stream 5   POST /events      HEADERS, DATA   |
       | Stream 7   GET /products/44  HEADERS, DATA   |
       |                                               |
       |  Các frame được xen kẽ trên cùng đường TCP     |
       +-----------------------------------------------+
                          |
                          v
                    Một kết nối đến server
~~~

Các **stream ID** phía client trong ví dụ lần lượt là 1, 3, 5, 7, đúng quy tắc HTTP/2 về stream do client khởi tạo. Stream ID là định danh nội bộ của giao thức, không phải số thứ tự request trên toàn hệ thống và không biểu thị độ ưu tiên.

### Một kết nối khác một stream

**Connection #1** là kết nối TCP/TLS tồn tại qua nhiều request. Khi GET /products/42 hoàn tất, stream của nó đóng, nhưng connection có thể tiếp tục phục vụ các request mới. Đóng một stream không có nghĩa phải đóng socket.

Nếu connection bị đóng do sự cố TCP hoặc TLS, **mọi stream đang phụ thuộc vào connection đó** có thể bị ảnh hưởng. Ngược lại, lỗi một stream không nhất thiết làm hỏng cả connection; giao thức có cơ chế reset riêng cho stream.

### Một stream khác một Java thread

HTTP/2 stream không ánh xạ 1:1 tới Java thread. Với HTTP client bất đồng bộ, nhiều stream có thể được điều phối bởi một số ít event-loop thread. Một lời gọi đồng bộ vẫn có thể chặn thread của ứng dụng trong khi đợi kết quả, dù transport bên dưới dùng HTTP/2.

Vì vậy:

- **50 active streams** không có nghĩa ứng dụng sở hữu 50 TCP sockets.
- **50 active streams** cũng không mặc nhiên đồng nghĩa có 50 threads.
- **5 physical connections** không có nghĩa pool chỉ xử lý tối đa 5 request đồng thời.
- **1 HTTP/2 connection** không bảo đảm throughput cao hoặc latency thấp cho mọi workload.

## 3. HTTP/1.1 so với HTTP/2: mức song song nằm ở đâu?

Trong cách dùng HTTP/1.1 thông thường, một connection chỉ phục vụ một trao đổi đang hoạt động tại một thời điểm; muốn nhiều trao đổi đồng thời, pool mở thêm connection. HTTP/1.1 có khái niệm pipelining nhưng việc hỗ trợ hạn chế và rủi ro head-of-line blocking khiến client thực tế thường không dựa vào nó để chạy nhiều response song song.

HTTP/2 cho phép các response gửi DATA frame xen kẽ trên cùng connection. Không cần hoàn tất response A mới được truyền một phần của response B.

~~~text
HTTP/1.1 thông thường

TCP #1: [ Request A ------ Response A -------- ]
TCP #2: [ Request B -- Response B -- ]
TCP #3: [ Request C ---------- Response C ------ ]

HTTP/2 multiplexing

TCP #1: [ A.headers | B.headers | C.headers |
         A.data | B.data | C.data | B.data |
         A.data | C.data | A.end | B.end | C.end ]
~~~

| Tiêu chí | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Đồng thời trên một connection | Thường một request đang trao đổi | Nhiều stream song song về mặt giao thức |
| Phân biệt message | Theo thông điệp trên byte stream | Theo HTTP/2 frame và stream ID |
| Tái sử dụng TCP/TLS | Keep-alive giữa các request | Keep-alive và multiplexing đồng thời |
| Giới hạn cấp connection | Pool và trạng thái trao đổi | Pool cộng stream limit và flow control |
| Lỗi một trao đổi | Có thể ảnh hưởng connection | Có thể reset một stream mà không đóng connection |
| Mất gói ở TCP | Ảnh hưởng connection | Vẫn ảnh hưởng mọi stream cùng connection |

**Điểm quan trọng:** HTTP/2 giải quyết head-of-line blocking ở tầng **HTTP message scheduling** trên một kết nối. Nó **không loại bỏ TCP head-of-line blocking**: nếu một TCP segment bị mất, byte phía sau trên cùng socket vẫn phải chờ truyền lại trước khi ứng dụng nhận dữ liệu theo thứ tự TCP. HTTP/3 dùng QUIC giải quyết vấn đề ở tầng transport theo cách khác; không trộn cơ chế HTTP/3 vào mô hình TCP của HTTP/2.

## 4. Stream concurrency nghĩa là gì?

**Concurrent streams** là các stream chưa hoàn tất đang tồn tại đồng thời trên một HTTP/2 connection, không phải tổng số stream đã từng được tạo. Một connection có thể phục vụ hàng nghìn request theo thời gian mà tại một thời điểm chỉ có vài stream hoạt động.

Theo RFC 9113:

- Stream ở trạng thái **open** được tính vào giới hạn concurrency.
- Stream **half-closed (local)** hoặc **half-closed (remote)** cũng được tính.
- Stream đã **closed** không còn chiếm slot.
- Stream **reserved** không được tính vào giới hạn active streams theo cùng quy tắc.

Một GET đơn giản thường trải qua các bước:

~~~text
idle
  |
  | Client gửi HEADERS (GET ...)
  v
open hoặc half-closed (local) nếu request đã END_STREAM
  |
  | Server trả response HEADERS / DATA
  v
half-closed / tiếp tục nhận body
  |
  | Nhận END_STREAM từ server
  v
closed --> slot stream được giải phóng
~~~

Nếu client gửi xong request nhưng server đang tạo response hoặc stream response còn kéo dài, stream vẫn chiếm một phần năng lực concurrency của connection. **Nhận được status và headers không đồng nghĩa stream đã kết thúc.**

### Ví dụ dòng thời gian

Giả sử connection cho phép tối đa **3 active streams**:

| Mốc | Stream còn hoạt động | Số slot còn lại |
| --- | --- | --- |
| t0 | Không có | 3 |
| t1 | GET A, GET B | 1 |
| t2 | GET A, GET B, GET C | 0 |
| t3 | A kết thúc; B, C còn sống | 1 |
| t4 | GET D được mở; B, C, D còn sống | 0 |

Một GET E tới ở t2 có thể phải chờ, hoặc pool có thể chọn **một connection HTTP/2 khác** nếu chính sách và tài nguyên cho phép. Nó không tự biến thành stream thứ tư trên connection đã hết slot.

## 5. SETTINGS_MAX_CONCURRENT_STREAMS: giới hạn do peer công bố

HTTP/2 dùng **SETTINGS frame** để các phía công bố tham số của connection. Trường quan trọng ở đây là **SETTINGS_MAX_CONCURRENT_STREAMS (0x03)**.

Theo RFC 9113, giá trị này chỉ số lượng stream đồng thời **mà bên gửi SETTINGS chấp nhận cho peer tạo**. Đây là giới hạn **theo chiều**, không phải một con số chung cho cả hai phía.

~~~text
Client                                     Server
  |                                          |
  |<--- SETTINGS_MAX_CONCURRENT_STREAMS=80 --|
  |                                          |
  | Client được tạo tối đa 80 active streams |
  | do client khởi tạo trên connection này   |
  |                                          |
  |--- SETTINGS_MAX_CONCURRENT_STREAMS=N --->|
  |                                          |
  | Giới hạn cho streams do server khởi tạo  |
  | (không phải limit request của client)    |
~~~

Đối với HTTP API kiểu client-request/server-response, **giá trị server quảng bá** là giá trị bạn quan tâm để biết số request stream do client mở đồng thời trên một connection.

### Không có “mặc định HTTP/2 = 100 streams”

Chuẩn HTTP/2 xác định **giá trị khởi tạo của SETTINGS_MAX_CONCURRENT_STREAMS là không giới hạn** khi chưa có giá trị được thiết lập, đồng thời **khuyến nghị** một endpoint nếu công bố thì không nên đặt thấp hơn 100 một cách không cần thiết. Điều đó **không có nghĩa mọi server mặc định chính xác là 100**:

- Một server có thể quảng bá 50, 100, 250 hoặc giá trị khác.
- Server có thể không quảng bá giới hạn cụ thể.
- Client có thể đặt giới hạn cục bộ thấp hơn server.
- Proxy hoặc load balancer có thể có giới hạn riêng trên từng chặng.
- Giá trị có thể thay đổi bằng SETTINGS mới trong suốt vòng đời connection.

Nếu server giảm limit, client phải tôn trọng giới hạn mới đối với việc mở thêm stream. Những stream đã hoạt động có thể được cho hoàn tất hoặc bị phía server kết thúc tùy quy tắc giao thức/implementation. Đừng coi stream limit như một hằng số hard-code lấy từ ví dụ.

### Giá trị 0 cũng có ý nghĩa

Giới hạn **0** tạm thời ngăn tạo stream mới theo chiều đó. Nó không phải “không giới hạn” hay “vô hiệu hóa giới hạn”. Khi gặp setting mới bằng 0, HTTP client phải tôn trọng trạng thái này; ứng dụng có thể cần xếp hàng, đổi connection hoặc kết thúc theo timeout, tùy implementation.

### Stream vượt limit không phải HTTP 429

Khi một endpoint thực sự gửi HEADERS vượt giới hạn đã được peer công bố, đó là vi phạm cấp giao thức HTTP/2; RFC 9113 mô tả stream error như **PROTOCOL_ERROR** hoặc **REFUSED_STREAM**. Đây **khác** HTTP status **429 Too Many Requests** mà API server trả theo chính sách rate limiting.

- **Stream limit:** giới hạn tài nguyên giao thức trên một connection.
- **429:** phản hồi ứng dụng hoặc gateway thông báo giới hạn request/rate.
- **503:** dịch vụ không sẵn sàng; có thể hoàn toàn không liên quan stream limit.

Khi chẩn đoán, cần tách **pending stream**, **stream reset** và **HTTP error status**.

## 6. Tính năng lực lý tưởng của một pool HTTP/2

Giả sử một connection có:

- Giới hạn từ **remote peer** là \(S_{\text{peer}}\).
- Giới hạn **local/client** là \(S_{\text{local}}\) nếu thư viện cho phép cấu hình.

Khi cả hai giới hạn đều được công bố, giới hạn khả dụng để mở stream theo chiều client → server không vượt quá:

\[
S_{\text{effective}} = \min(S_{\text{peer}}, S_{\text{local}})
\]

Nếu không có giới hạn local cụ thể, hiệu lực vẫn phải tuân thủ peer và những hạn chế khác của implementation. Ký hiệu trên là **mô hình giới hạn slot**, không phải công thức dự báo throughput.

Trong trường hợp lý tưởng có \(C\) kết nối đồng nhất đến cùng một đích, với \(S_{\text{effective}}\) stream trên mỗi kết nối, số slot stream theo mô hình là:

\[
K_{\text{slots}} \leq C \times S_{\text{effective}}
\]

Khi connection có giới hạn khác nhau, cộng theo từng connection: \(K_{\text{slots}} \leq \sum_{i=1}^{C} S_i\).

**Không suy ra throughput = số slot.** Năng lực phục vụ thực tế bị giới hạn bởi băng thông, thời gian server xử lý, lưu lượng dữ liệu, flow control, CPU, bộ nhớ, policy điều phối và downstream.

### Ba ví dụ tính capacity

| Ví dụ | Số connections | Server limit / local limit | Slot lý tưởng |
| --- | ---: | ---: | ---: |
| **A** | 1 | 100 / 50 | **50** |
| **B** | 2 | 100 / 100 | **200** |
| **C** | 4 | 30 / 50 | **120** |

Ở **A**, một trăm request cùng tới: tối đa 50 stream trên connection theo giới hạn local, phần còn lại có thể xếp hàng nếu không mở thêm connection. Ở **B**, nếu pool thật sự sử dụng hai connection và phân bố stream phù hợp, 150 request có thể có slot mà không cần 150 socket. Ở **C**, tăng giới hạn local từ 50 lên 100 không giúp nếu server chỉ cho 30 trên mỗi connection.

Đừng dùng phép chia “đang có 180 request / 100 stream = phải có 2 TCP connections” như một quy tắc thực thi tuyệt đối. Pool có thể mở nhiều hơn, ít hơn hoặc xếp hàng tùy policy, trạng thái TLS, số origin, khả năng reuse và tải tức thời.

### Liên hệ định luật Little khi lập kế hoạch

Với trạng thái ổn định, số request đang hoạt động trung bình \(L\), throughput \(\lambda\) và thời gian nằm trong hệ thống \(W\) liên hệ gần đúng:

\[
L = \lambda W
\]

Ví dụ, dịch vụ nhận **400 request/giây**, thời gian response trung bình **0,2 giây**, thì số request đang hoạt động trung bình khoảng **80**. Điều này giúp định hướng concurrency cần thiết, **nhưng không thay thế đo P95/P99, burst traffic hay phân tích tail latency**. Khi W tăng lên vì upstream chậm, concurrency tăng dù incoming RPS không đổi.

Trong thiết kế thực tế, nên đặt ngưỡng concurrency ứng dụng thấp hơn mức khiến backend quá tải, chứ không tận dụng tối đa stream slot bằng mọi giá.

## 7. Multiplexing không bỏ qua giới hạn băng thông và flow control

Mỗi DATA frame của HTTP/2 mang **stream ID**. Nhiều stream có thể đan xen DATA frame, nhưng tất cả vẫn dùng chung băng thông của một TCP connection và phải tuân thủ **hai tầng flow control**:

1. **Stream-level window**: giới hạn số byte DATA được gửi thêm cho một stream khi chưa có thêm credit.
2. **Connection-level window**: giới hạn số byte DATA được gửi thêm trên **tất cả stream** của connection.

~~~text
                    TCP CONNECTION
                Connection window = Wc
                     /     |     \
                    /      |      \
               Stream A  Stream B  Stream C
                Window A  Window B  Window C

     Muốn gửi DATA của stream B:
     - Window B phải còn credit
     - Connection window Wc cũng phải còn credit
~~~

Receiver cấp thêm credit bằng frame **WINDOW_UPDATE**. Theo RFC 9113, cửa sổ khởi tạo là **65.535 byte** cho mỗi stream và cả connection; các implementation có thể điều chỉnh và cập nhật. Đây là các **byte window**, không phải số stream đồng thời. Không được đánh đồng `SETTINGS_INITIAL_WINDOW_SIZE` với `SETTINGS_MAX_CONCURRENT_STREAMS`.

### Khi stream bị chậm, điều gì xảy ra?

Giả sử ứng dụng đọc response của stream A rất chậm:

- Stream A có thể sử dụng hết receive window của chính nó.
- Nếu credit cấp connection cũng bị cạn, những stream khác trên cùng connection có thể bị chặn gửi DATA.
- Nếu client không tiêu thụ hoặc giải phóng response body đúng cách, stream A có thể tồn tại lâu, chiếm slot concurrency và làm tăng pending.
- Dù có 100 stream slot, chúng không nhận được 100 lần băng thông của một connection.

Do đó, **quản lý body lifecycle** quan trọng không kém số lượng connection. Đọc xong, đóng hoặc giải phóng stream đúng giao thức; tránh giữ InputStream/Flux mở mãi hoặc buffer mọi response vô hạn trong RAM.

### HTTP/2 không tự bảo đảm công bằng

Các stream chia sẻ kết nối nhưng scheduling và ưu tiên truyền frame phụ thuộc implementation, server, proxy và network. Không giả định mỗi stream luôn được cấp một phần băng thông bằng nhau. Cơ chế priority cũ trong HTTP/2 đã thay đổi qua các phiên bản chuẩn; ứng dụng không nên dựa vào HTTP/2 stream ID hoặc một priority header tùy ý để cam kết SLA.

## 8. Tác động của TCP head-of-line blocking

Multiplexing giúp một response lớn không bắt buộc chặn toàn bộ request nhỏ ở **lớp HTTP**. Tuy nhiên, mọi frame của connection vẫn được chở bởi một byte stream TCP.

~~~text
TCP byte order: [A1][B1][C1][A2][B2][C2]
                       X
                 mất segment B1

TCP cần khôi phục thứ tự byte trước khi ứng dụng
có thể nhận các byte đến sau theo thứ tự đó.
=> Cả A, B, C trên connection có thể chịu ảnh hưởng.
~~~

Các trường hợp nên cân nhắc mở thêm connection hoặc cô lập workload:

- Tải file lớn cùng tồn tại với request RPC nhỏ cần latency rất thấp.
- Một số request stream kéo dài nhiều phút hoặc vô hạn.
- Mạng có loss/jitter cao, một connection không đạt throughput kỳ vọng.
- Service có nhiều nhóm QoS hoặc tenant yêu cầu cách ly tài nguyên.

Không nên kết luận “càng ít TCP socket càng tốt” cho mọi workload. Có điểm cân bằng giữa chi phí TCP/TLS, memory, số stream, băng thông và mức độ cách ly lỗi.

## 9. Pool HTTP/2 ra quyết định mở connection hay stream?

Hãy tưởng tượng ứng dụng gửi **150 request đồng thời** tới một origin, và server cho phép **100 active streams trên mỗi connection**.

Nếu pool ưu tiên tận dụng một connection trước, lịch sử có thể là:

~~~text
T0: Connection #1 mở, 0 active streams
T1: Client mở stream 1..100 trên connection #1
T2: 50 request bổ sung đến
T3: Pool chọn một trong các cách:
    - Mở thêm connection #2 nếu được phép
    - Xếp hàng chờ stream cũ kết thúc
    - Từ chối/timed out nếu vượt chính sách pool
~~~

Nếu pool mở connection #2, có thể có **2 physical connections và 150 active streams**. Nếu chỉ được phép một connection, tối đa có **100 active streams và 50 request đang chờ**, trong giả định tất cả request vẫn chưa hoàn tất.

### Ba kiểu giới hạn có thể gây xếp hàng

| Giới hạn | Nằm ở đâu? | Hiện tượng |
| --- | --- | --- |
| **Max physical connections** | Connection pool | Không được mở thêm TCP/TLS connections |
| **Max concurrent streams** | SETTINGS của server hoặc policy của client | Không được mở stream mới trên connection đã hết slot |
| **Application concurrency** | Semaphore, rate limiter, Reactor flatMap concurrency… | Request chưa đi tới HTTP transport |

Tách ba loại queue rất quan trọng khi chẩn đoán latency. Nếu application semaphore đầy, nâng max connection có thể **không có tác dụng**. Nếu response body chậm làm đầy active streams, tăng số worker thread cũng có thể không giải quyết gốc rễ.

### Connection pool của HTTP/2 không luôn dùng mô hình HTTP/1.1

Với HTTP/1.1, một connection được **lease** để thực hiện một request rồi trả về pool. Với HTTP/2, nhiều request có thể cùng sử dụng một connection để mở các stream độc lập. Vì vậy, số **active connections** và số **active streams** có thể chênh nhau rất lớn.

Một số thư viện mặc định chọn mở connection mới khi gặp nhiều yêu cầu đồng thời dù connection hiện tại vẫn còn chỗ. Một số thư viện cho phép **strict connection reuse** để ưu tiên sử dụng hết stream capacity của connection sẵn có trước. Hành vi cụ thể phải được xác nhận bằng tài liệu/version của transport đang dùng.

## 10. Đàm phán HTTP/2: không phải mọi HTTPS request đều là H2

HTTP/2 trên HTTPS thường được thương lượng bằng **ALPN** trong quá trình TLS handshake. Khi server hoặc proxy không hỗ trợ HTTP/2 và client cho phép fallback, request có thể chạy bằng **HTTP/1.1**.

~~~text
Client -- TLS ClientHello (ALPN: h2, http/1.1) --> Server
Client <-- TLS/ALPN chọn protocol              -- Server

Nếu chọn h2:
    một connection có thể mang nhiều stream

Nếu chọn http/1.1:
    áp dụng mô hình pooling HTTP/1.1 tương ứng
~~~

Một vài lưu ý:

- Chỉ đặt “prefer HTTP/2” không bảo đảm kết nối thực tế là H2.
- Proxy có thể làm một chặng dùng HTTP/2, chặng tiếp theo dùng HTTP/1.1.
- HTTP/2 cleartext (**h2c**) tồn tại nhưng không phải tương đương mọi kết nối HTTP thường; cần hỗ trợ rõ từ client và server.
- Một server có thể dùng HTTP/2 ở ingress nhưng gọi upstream bằng HTTP/1.1; số stream ở phía client không mô tả pool TCP phía backend.
- Connection coalescing cho nhiều authority có các điều kiện chặt chẽ về certificate, hostname/origin và hành vi implementation; **không mặc định** có một socket dùng chung cho mọi domain.

Khi benchmark hoặc xử lý sự cố, hãy ghi nhận **phiên bản HTTP thực tế trên đường đi mà client quan sát được**, không chỉ protocol được cấu hình.

## 11. JDK HttpClient: chọn HTTP/2 và kiểm tra protocol thực tế

JDK HttpClient hỗ trợ HTTP/2 và HTTP/1.1. Trong Java 11+, bạn có thể chọn phiên bản ưu tiên ở mức client và kiểm tra `response.version()`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkHttp2Example {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/health"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request,
                HttpResponse.BodyHandlers.discarding());

        System.out.println("status=" + response.statusCode());
        System.out.println("version=" + response.version());
    }
}
~~~

Địa chỉ `api.example.com` là endpoint minh họa; cần thay bằng server thật khi chạy. `BodyHandlers.discarding()` không giữ body trong RAM nếu ứng dụng chỉ quan tâm status và version.

**Chú ý:** `version(HTTP_2)` chỉ chọn phiên bản ưu tiên; một request có thể sử dụng HTTP/1.1 do khả năng hỗ trợ hoặc thương lượng giao thức. JDK có quản lý kết nối nội bộ; API HttpClient public **không cung cấp một cấu hình portable cho số stream trên mỗi connection giống Http2AllocationStrategy của Reactor Netty**. Đừng dùng con số stream limit ví dụ làm mặc định JDK.

### sendAsync không tạo “một TCP connection cho mỗi future”

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<Void>> first =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.discarding());
CompletableFuture<HttpResponse<Void>> second =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.discarding());

CompletableFuture.allOf(first, second).join();
~~~

Hai future là hai trao đổi HTTP **logic**; transport có thể dùng cùng một connection HTTP/2, hai connection khác nhau hoặc fallback HTTP/1.1 tùy implementation/trạng thái mạng. Đoạn code không kiểm soát số stream vật lý. Với hàng nghìn request, cần giới hạn concurrency ở tầng ứng dụng và theo dõi timeout; không tạo vô hạn future rồi kỳ vọng pool tự bảo vệ toàn bộ hệ thống.

Khi response body trả về dưới dạng `InputStream`, caller vẫn phải tiêu thụ/đóng stream đúng cách. Future hoàn tất **không bảo đảm body stream được đọc hết** nếu BodyHandler chỉ bàn giao InputStream cho ứng dụng.

## 12. Spring WebClient và Reactor Netty: hai bộ giới hạn riêng

Khi Spring WebClient dùng **Reactor Netty**, có thể cấu hình HTTP/2 transport và các tham số pool. Tài liệu Reactor Netty hiện đại mô tả **Http2AllocationStrategy** để điều chỉnh số connection và concurrent streams.

### Ví dụ giới hạn tối đa 4 connection, 50 stream/connection

Đoạn sau minh họa với phiên bản Reactor Netty có `Http2AllocationStrategy` và các API được tài liệu release hiện hành mô tả. Cần chọn dependency phù hợp Spring Boot của dự án, không trộn các phiên bản thủ công:

~~~java
import java.time.Duration;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.Http2AllocationStrategy;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("catalog-h2")
        .allocationStrategy(Http2AllocationStrategy.builder()
                .maxConnections(4)
                .maxConcurrentStreams(50)
                .strictConnectionReuse(true)
                .build())
        .metrics(true)
        .build();

HttpClient nettyClient = HttpClient.create(provider)
        .protocol(HttpProtocol.H2)
        .secure()
        .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .build();
~~~

Giải thích:

- **maxConnections(4)**: giới hạn số connection theo phạm vi pool của provider, **không phải tối đa bốn request đồng thời**.
- **maxConcurrentStreams(50)**: giới hạn local 50 stream/connection; nếu server chỉ cho 30, giới hạn thực tế trên connection không thể vượt 30.
- **strictConnectionReuse(true)**: ưu tiên sử dụng connection sẵn có còn stream capacity trước khi tạo thêm connection; có thể giảm chi phí TCP/TLS.
- **protocol(H2)**: yêu cầu transport H2; với HTTPS sử dụng TLS/ALPN. Nếu cần hỗ trợ fallback HTTP/1.1, cấu hình các protocol phù hợp với môi trường, không giả định H2-only sẽ tự fallback.
- **metrics(true)**: bật số liệu pool qua Micrometer khi các dependency tương ứng hiện diện.

Với giả định cả bốn connection đều có limit local 50 và server chấp nhận ít nhất 50, pool có **tối đa 200 stream slots lý tưởng**. Đây không phải lời hứa rằng luôn có 200 request đồng thời, cũng không có nghĩa mỗi stream sẽ đạt latency như khi chạy một mình.

**Quản lý vòng đời:** Provider có thể được dùng chung giữa nhiều WebClient; chỉ dispose khi ứng dụng shutdown hoặc khi không còn client nào sử dụng. Không tạo và dispose một provider cho từng API request.

### Capping concurrency ở tầng Reactor

Ngoài pool, đặt ngưỡng ở luồng công việc:

~~~java
import java.time.Duration;
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<List<String>> productResponses =
        Flux.range(1, 120)
                .flatMap(id -> webClient.get()
                        .uri("/v1/products/{id}", id)
                        .retrieve()
                        .bodyToMono(String.class)
                        .timeout(Duration.ofSeconds(5)),
                        24) // Tối đa 24 inner publishers hoạt động tại một lúc.
                .collectList();
~~~

Trong pipeline này, `flatMap(..., 24)` hạn chế concurrency của **một subscription** xuống 24 request/inner publishers. Nó **không** thiết lập SETTINGS_MAX_CONCURRENT_STREAMS, không bảo đảm HTTP/2, không giới hạn tổng request của mọi luồng công việc khác trong process. Nếu `productResponses` được subscribe bởi nhiều caller cùng lúc, tổng concurrency có thể lớn hơn 24.

Đoạn code dùng `String.class` để tập trung vào cơ chế concurrency. Với response lớn, không gom 120 chuỗi vào `collectList()` nếu không có giới hạn bộ nhớ; dùng DTO, streaming hoặc xử lý từng phần phù hợp.

### Không chỉ cấu hình pool rồi bỏ qua admission control

Ví dụ một pool có 200 stream slots nhưng backend thực tế chỉ xử lý tốt 40 request đồng thời. Đặt concurrency ứng dụng 40–60 có thể cho latency ổn định hơn việc cố dùng hết 200 slots. HTTP/2 cho phép mở thêm stream; nó không tự tăng năng lực database, CPU hoặc downstream của server.

## 13. Apache HttpClient 5: classic khác async

Apache HttpClient 5 có nhiều implementation:

- **Classic HttpClient:** API dựa trên blocking I/O, phù hợp nhiều kịch bản HTTP/1.1 và sử dụng connection pool thông thường.
- **Async HttpClient:** event-driven, có hỗ trợ multiplexing HTTP/2.
- **Async HTTP/2 HttpClient:** tập trung vào HTTP/2 và khả năng gửi nhiều exchange qua connection, không phải một bản thay tên của classic client.

Đừng lấy giới hạn `max connections per route` của **classic HTTP/1.1 pool** rồi hiểu rằng nó tương đương số HTTP/2 streams. Trước khi benchmark, kiểm tra chính xác implementation (classic/async), phiên bản giao thức thực tế, stream limit từ peer và API quản lý connection đang hoạt động.

Với Spring RestClient dùng Apache HttpClient classic làm request factory, không nên suy ra request đi bằng HTTP/2 chỉ vì artifact có số phiên bản **5**. Nếu yêu cầu multiplexing là tiêu chí quan trọng, chọn transport có hỗ trợ HTTP/2 rõ ràng và xác minh bằng test.

## 14. Cancellation, RST_STREAM và GOAWAY

### Hủy một stream

HTTP/2 có frame **RST_STREAM** để hủy một stream hoặc báo lỗi cấp stream. Trong điều kiện bình thường, hủy stream A **không yêu cầu** đóng connection chứa stream B và C:

~~~text
Connection #1
  Stream A: GET /slow  -- RST_STREAM --> closed
  Stream B: GET /fast  -- DATA -------> completes
  Stream C: GET /tiny  -- DATA -------> completes
~~~

Tuy vậy, cancellation của publisher/CompletableFuture **không chứng minh server chưa xử lý request**. Server có thể đã ghi database hoặc hoàn thành nghiệp vụ trước khi nhận RST_STREAM.

### GOAWAY là tín hiệu ở mức connection

Frame **GOAWAY** thông báo một endpoint đang dừng nhận stream mới trên connection theo quy tắc của HTTP/2. Nó mang **last stream ID** liên quan đến stream có thể đã được xử lý. Những stream đang hoạt động có thể hoàn tất hoặc gặp lỗi, tùy tình huống.

Khi nhận GOAWAY, HTTP client thường cần kết nối mới để gửi request tiếp theo. Nhưng ứng dụng **không được tự retry mọi thao tác ghi chỉ vì GOAWAY hoặc connection reset**. Phải xét request có thể đã được server xử lý hay chưa và dùng idempotency key/đối soát khi cần.

### Phạm vi sự cố

| Sự cố | Phạm vi có thể ảnh hưởng | Cần làm gì? |
| --- | --- | --- |
| RST_STREAM cho stream X | Thường riêng stream X | Phân loại error code và điều kiện retry |
| Một stream chậm không đọc body | Slot của stream; có thể gây áp lực flow control | Tiêu thụ hoặc giải phóng body |
| TCP socket reset | Mọi stream trên connection | Tạo connection khác, phân loại kết quả không chắc chắn |
| TLS failure lúc thiết lập | Connection mới | Sửa cấu hình trust/certificate, không retry mù |
| GOAWAY | Connection hiện tại và stream mở sau mốc cho phép | Ngừng mở stream mới, kiểm soát retry |
| Server thay SETTINGS limit | Số stream được phép mở mới | Tôn trọng limit mới, đo pending |

### Body stream không được giải phóng có thể làm nghẽn pool

Đây là nguyên nhân khó nhìn thấy khi số physical connections ít nhưng latency tăng:

1. Client nhận response headers của 100 stream.
2. Code không subscribe/đọc body hoặc bỏ quên InputStream.
3. Nhiều stream vẫn sống và chiếm slots hoặc flow-control credit.
4. Request mới đợi slot dù pool chỉ có một vài socket.
5. Ứng dụng tăng max connections, che triệu chứng nhưng không giải quyết body leak.

Với **JDK HttpClient**, dùng try-with-resources khi nhận BodyHandlers.ofInputStream(). Với **WebClient**, sử dụng `retrieve().bodyToMono(...)`, `bodyToFlux(...)` hoặc quản lý `ClientResponse.releaseBody()` khi tự xử lý response. Nếu tự thao tác pooled DataBuffer, tuân thủ quy tắc release buffer, đặc biệt khi lỗi và cancellation.

## 15. Timeout và latency khi stream phải chờ

Tổng thời gian một lời gọi có thể gồm nhiều giai đoạn:

~~~text
Application queue
      |
      v
Pool pending acquire
      |
      v
Kết nối TCP / TLS / ALPN nếu cần
      |
      v
Chờ stream slot (nếu HTTP/2)
      |
      v
Server nhận request / xử lý
      |
      v
Response HEADERS
      |
      v
Response DATA / decode body
      |
      v
Application hoàn tất
~~~

Một **response timeout** chỉ nhắm tới một số giai đoạn của HTTP transport; nó không đương nhiên bao trùm thời gian nằm trong mọi hàng đợi, backoff retry, giải mã hoặc xử lý nghiệp vụ. Cần phân biệt:

| Timeout | Ý nghĩa |
| --- | --- |
| **Pending acquire timeout** | Request đợi pool cấp connection/stream quá lâu |
| **Connect timeout** | Thiết lập TCP connection mới quá lâu |
| **TLS handshake timeout** | Bắt tay TLS quá lâu |
| **Response/read timeout** | Chờ dữ liệu phản hồi theo ngữ nghĩa transport |
| **Overall deadline** | Tổng thời gian cho cả thao tác, gồm queue, exchange, retry và xử lý |

Đặt overall deadline sát yêu cầu SLA và đảm bảo cancellation/cleanup được truyền xuống transport. Nếu chỉ tăng timeout lớn hơn mỗi khi có 504, request có thể giữ stream slot lâu hơn và làm pool càng nghẽn.

## 16. Quan sát đúng số liệu: connections khác streams

Để vận hành HTTP/2, cần ít nhất **hai nhóm metric**:

### Nhóm kết nối vật lý

- **Total connections**: số connection còn tồn tại.
- **Active/idle connections**: trạng thái connection theo cách implementation định nghĩa.
- **Connection creation / close rate**: tần suất tạo và hủy TCP/TLS connection.
- **TLS handshake latency**: thời gian tạo connection mới.
- **Connection errors**: reset, GOAWAY, lỗi socket/TLS.

### Nhóm streams và request

- **Active streams**: số stream HTTP/2 đang tồn tại.
- **Pending streams**: số request đang chờ slot HTTP/2.
- **Stream reset/error**: lỗi cấp stream như REFUSED_STREAM hoặc RST_STREAM.
- **Request latency**: tổng thời gian logic request, tách TTFB và body completion nếu có.
- **In-flight requests**, **timeouts**, **retries**, **response status** theo endpoint.

Trong Reactor Netty có thể bật Micrometer trên ConnectionProvider để thu những metric như:

~~~text
reactor.netty.connection.provider.total.connections
reactor.netty.connection.provider.active.connections
reactor.netty.connection.provider.pending.connections
reactor.netty.connection.provider.active.streams
reactor.netty.connection.provider.pending.streams
~~~

Các tên metric trên dựa theo tài liệu Reactor Netty release; sự sẵn có và tag phụ thuộc version, provider và cấu hình instrumentation. Đọc số liệu **cùng nhau**, ví dụ:

| Hiện tượng | Khả năng cần kiểm tra |
| --- | --- |
| Ít connections, nhiều active streams, pending thấp | Multiplexing hoạt động hiệu quả |
| Connections chạm trần, pending streams tăng | Stream capacity hoặc policy pool bị nghẽn |
| Active streams cao nhưng traffic rất thấp | Body chưa đọc xong, stream kéo dài hoặc flow control |
| Connections tăng nhanh khi active streams thấp | Pool mở connection mới, không reuse, redirect hoặc thay đổi origin |
| HTTP/1.1 connection tăng nhưng không có active streams H2 | ALPN/transport fallback hoặc chưa thực sự chạy HTTP/2 |
| P99 latency tăng trong khi RPS ổn định | Upstream chậm, queue tăng, retry hay flow control |

Không lấy số thread JVM làm chỉ số thay thế active streams. Tương tự, không đánh giá “pool khỏe” chỉ vì số TCP connections nhỏ: phải kiểm tra pending, stream utilization và thời gian xử lý body.

## 17. Bài toán thực tế: 300 yêu cầu cùng lúc đến Catalog API

Một ứng dụng cần truy vấn thông tin **300 sản phẩm** ngay sau khi người dùng mở trang báo cáo. Giả sử:

- Mỗi GET nhỏ, được xử lý trung bình trong 100–200 ms khi backend chưa quá tải.
- Server HTTP/2 công bố 100 concurrent streams/connection.
- Client cho phép tối đa 2 connection và local limit 80 stream/connection.
- Công việc ứng dụng ban đầu tạo 300 request đồng thời.

### Phân tích theo tầng

1. **Giới hạn peer:** 100 stream/connection.
2. **Giới hạn local:** 80 stream/connection.
3. **Stream slots lý tưởng trên mỗi connection:** min(100, 80) = **80**.
4. **Hai connection:** tối đa **160 slots lý tưởng** nếu cả hai được mở và sử dụng đầy đủ.
5. **300 request cùng lúc:** phần vượt 160 phải chờ, bị từ chối hoặc được xử lý theo cơ chế queue/backpressure khác; không thể đồng thời mở tất cả trên chỉ hai connection đó.

Lựa chọn thiết kế có thể là:

- Giảm concurrency ở tầng ứng dụng xuống 40–80 để tránh tạo queue quá lớn.
- Dùng pagination/batching nếu API hỗ trợ và dữ liệu phù hợp.
- Đo TTFB, response body time, pending streams, server CPU và downstream database.
- Điều chỉnh max connections hoặc local stream limit **sau khi** đo, không thay cả hai vô tội vạ.
- Áp timeout và retry budget; ưu tiên hoàn thành một phần/kết quả cache nếu UX cho phép.

### Vì sao chỉ tăng connections lên 10 có thể làm xấu kết quả?

Mười connection với 80 slots tạo 800 slot lý tưởng, nhưng server có thể chỉ xử lý hiệu quả 120 request cùng lúc. Tăng concurrency quá mạnh khiến:

1. Server queue tăng, P99 latency tăng.
2. Số timeout và retry tăng.
3. Retry tiếp tục tăng tải cho server.
4. Client tăng connection để “giải quyết queue” và tạo vòng phản hồi xấu.

Giải pháp bền vững là **admission control + giới hạn số lượt thử + quan sát đúng điểm nghẽn**, không phải chỉ tăng trần stream.

## 18. Thiết kế thử nghiệm phân biệt concurrency và pool size

Thiết lập một mock HTTP/2 server thực sự hỗ trợ H2 qua TLS, có thể chủ động đặt SETTINGS_MAX_CONCURRENT_STREAMS, trì hoãn HEADERS, gửi DATA chậm, reset stream và GOAWAY.

### Ma trận thử nghiệm

| Bài test | Cấu hình/điều kiện | Điều phải quan sát |
| --- | --- | --- |
| 1. Negotiation | H2 qua HTTPS | Phiên bản thực tế là HTTP/2 |
| 2. Một connection | 1 connection, server limit 50 | Có thể có nhiều active streams trên cùng socket |
| 3. Hết slot | 1 connection, 50 slot, 80 request | Pending stream hoặc policy từ chối đúng cách |
| 4. Mở thêm connection | 2 connection, 50 slot/connection | Tổng streams có thể vượt 50 khi pool cho phép |
| 5. Server limit nhỏ hơn local | Peer 20, local 50 | Không mở quá 20 stream trên từng connection |
| 6. Server cập nhật SETTINGS | Giảm stream limit khi đang tải | Client tôn trọng limit mới |
| 7. Flow control | Một stream đọc body rất chậm | Kiểm tra window và ảnh hưởng stream khác |
| 8. Cancellation | Hủy một request đang stream | Stream được hủy/đóng, connection khác vẫn phục vụ |
| 9. GOAWAY | Server ngừng dùng connection | Client ngừng mở stream mới và xử lý retry hợp đồng |
| 10. TCP reset | Reset socket khi nhiều stream active | Các stream cùng connection được báo lỗi phù hợp |
| 11. HTTP/1.1 fallback | Đích chỉ hỗ trợ HTTP/1.1 | Không giả định còn multiplexing |
| 12. Slow body | HEADERS nhanh, DATA chậm | TTFB khác thời gian body completion |
| 13. Pool teardown | Đóng provider khi còn request | Xác nhận lifecycle/shutdown đúng và không leak |
| 14. Retry POST | Mất response sau khi server ghi dữ liệu | Không tạo trùng nếu có idempotency |

### Những giá trị cần lưu trong báo cáo benchmark

- Phiên bản JDK, Spring WebClient, Reactor Netty hoặc Apache HttpClient.
- Server/gateway version và HTTP protocol thực tế.
- Các limit được quảng bá: SETTINGS_MAX_CONCURRENT_STREAMS và flow-control windows nếu đo được.
- Pool max connections, local stream limit, reuse policy, pending timeout.
- Tổng yêu cầu, độ lớn body, độ trễ server, mức lỗi mạng.
- Active/pending streams, active/pending connections, requests/s, latency P50/P95/P99.
- Số timeout, retry, stream resets, GOAWAY và tác động tới tài nguyên backend.

So sánh cần giữ nguyên RPS mục tiêu và kích thước payload; đừng so cấu hình HTTP/1.1 ở 10 concurrent requests với HTTP/2 ở 200 concurrent requests rồi quy toàn bộ khác biệt cho giao thức.

## 19. Những hiểu lầm thường gặp

| Hiểu lầm | Điều đúng |
| --- | --- |
| “HTTP/2 một connection chỉ chạy một request” | Một connection có thể có nhiều streams cùng hoạt động |
| “Có 100 futures là có 100 TCP sockets” | Futures là các trao đổi logic, không phải sockets |
| “Server HTTP/2 luôn cho 100 streams” | Limit do peer công bố, không có mặc định cố định bằng 100 |
| “maxConnections=10 có nghĩa chỉ chạy được 10 request” | HTTP/2 có thể mang nhiều streams trên mỗi connection |
| “Có 500 stream slots là phục vụ 500 RPS” | Concurrency slots không phải throughput |
| “SETTINGS_INITIAL_WINDOW_SIZE là số streams” | Đó là cửa sổ byte của flow control |
| “HTTP/2 hết TCP head-of-line blocking” | HTTP/2 vẫn chạy trên TCP, nên mất gói ảnh hưởng nhiều streams |
| “Status 429 nghĩa là hết HTTP/2 stream slots” | 429 là HTTP status/rate limiting, không phải stream protocol error |
| “Đã nhận response headers thì slot stream được trả về” | Stream có thể còn body chưa kết thúc |
| “Tăng maxConnections luôn giảm latency” | Có thể tăng tải/timeout trên backend và chi phí TCP/TLS |
| “Đã chọn H2 thì chắc chắn gọi bằng H2” | ALPN, server, proxy và fallback ảnh hưởng protocol thực tế |
| “Hủy future bảo đảm server chưa xử lý” | Request có thể đã được xử lý trước cancellation |
| “Pool active connections thấp nghĩa là không nghẽn” | Cần xem active/pending streams và body lifecycle |

## 20. Checklist cho HTTP/2 client dùng trong production

- [ ] Xác minh **protocol thực tế** (HTTP/2 hay HTTP/1.1) và các chặng proxy/load balancer.
- [ ] Phân biệt metric **physical connections** với **active/pending streams**.
- [ ] Biết server đang quảng bá SETTINGS_MAX_CONCURRENT_STREAMS bao nhiêu; không hard-code “100”.
- [ ] Cấu hình local stream limit và max connections phù hợp version/transport.
- [ ] Có admission control và tổng deadline ở tầng ứng dụng, không chỉ ở connection pool.
- [ ] Theo dõi pending acquire, pending streams, P95/P99 và lỗi cấp stream/connection.
- [ ] Quản lý response body: tiêu thụ, đóng hoặc release cả khi lỗi và cancellation.
- [ ] Không để streaming lâu dài chiếm toàn bộ slot của RPC latency thấp.
- [ ] Kiểm tra flow-control windows, payload size, bandwidth và backpressure khi body lớn.
- [ ] Có test SETTINGS thay đổi, RST_STREAM, GOAWAY, TCP reset và HTTP/1.1 fallback.
- [ ] Không retry request tạo side effect nếu không có idempotency hoặc đối soát.
- [ ] Đóng/dispose connection pool lúc ứng dụng shutdown, không sau mỗi request.
- [ ] Không chia sẻ token/cookie sai host khi client hỗ trợ nhiều authority hoặc redirect.
- [ ] Điều chỉnh cấu hình bằng benchmark có giới hạn tải backend, không tối đa hóa connections bằng cảm tính.

## 21. Câu hỏi tự kiểm tra

1. Một kết nối HTTP/2 đang có 40 active streams. Có nhất thiết đang có 40 TCP sockets không?
2. Server công bố SETTINGS_MAX_CONCURRENT_STREAMS=30. Điều này giới hạn stream do phía nào tạo trên connection tương ứng?
3. Nếu client đặt local max=20 còn server đặt max=80, có thể mở bao nhiêu active request streams trên một connection theo mô hình hai giới hạn?
4. Nếu có 3 connections, mỗi connection tối đa 50 streams, số slot lý tưởng là bao nhiêu? Tại sao không thể coi đó là RPS?
5. Vì sao stream ở trạng thái half-closed vẫn có thể chiếm slot?
6. Phân biệt SETTINGS_MAX_CONCURRENT_STREAMS với SETTINGS_INITIAL_WINDOW_SIZE.
7. HTTP/2 có loại bỏ hoàn toàn head-of-line blocking khi TCP bị mất gói không?
8. Khi pool có một connection và mọi stream slot đang bận, hai lựa chọn phổ biến của pool là gì?
9. Vì sao nhận ClientResponse hoặc HttpResponse<InputStream> chưa chắc đồng nghĩa stream đã hoàn tất?
10. Reactor `flatMap(..., 24)` có giới hạn được tất cả request trong JVM xuống 24 streams không?
11. Khi có RST_STREAM, toàn bộ connection có bắt buộc bị đóng không?
12. Vì sao tăng maxConnections chưa chắc cải thiện P99 khi server đã quá tải?

**Đáp án gợi ý:** (1) Không, 40 streams có thể đi chung một socket. (2) Giới hạn số stream mà server cho client tạo khi server là bên gửi setting. (3) 20. (4) 150 slots lý tưởng, nhưng RPS còn phụ thuộc latency và năng lực xử lý. (5) Một chiều đã đóng, chiều còn lại vẫn có thể truyền dữ liệu. (6) Một cái đếm streams, một cái là credit bytes/stream. (7) Không. (8) Mở connection mới nếu được phép hoặc xếp hàng/chờ slot. (9) Body có thể chưa được đọc hoặc đóng. (10) Không, chỉ giới hạn publisher trong một luồng xử lý/subscription đó. (11) Không, thường có thể hủy riêng stream. (12) Backend CPU/DB/queue vẫn là giới hạn, thêm kết nối có thể tăng tải.

## 22. Tài liệu chuẩn và nguồn đối chiếu

- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): Streams and Multiplexing (mục 5), Stream Concurrency (5.1.2), Flow Control (5.2), SETTINGS (6.5), RST_STREAM (6.4) và GOAWAY (6.8).
- [Reactor Netty — HTTP Client, Connection Pool / HTTP/2](https://projectreactor.io/docs/netty/release/reference/http-client.html): Http2AllocationStrategy, maxConnections, maxConcurrentStreams, strictConnectionReuse và Micrometer active/pending stream metrics.
- [JDK 21 — HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP version, send, sendAsync và quản lý kết nối.
- [Apache HttpClient 5 — Getting Started](https://hc.apache.org/httpcomponents-client-5.7.x/getting-started.html): phân biệt classic, async và async HTTP/2 client, multiplexing theo mô hình I/O.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): semantics của method, idempotency và các response status.

**Ghi nhớ:** HTTP/2 tăng năng lực xử lý nhiều trao đổi đồng thời **trên cùng một kết nối vật lý** nhờ multiplexing, nhưng concurrency được quản lý bằng **stream slots**, còn tốc độ truyền dữ liệu chịu **flow control, TCP, mạng và tài nguyên server**. Một pool khỏe không được đánh giá bằng số sockets đơn lẻ: phải nhìn đồng thời protocol thực tế, số connections, active/pending streams, thời gian tiêu thụ body, P99 latency và lỗi. Chỉ khi đo đúng các lớp này, bạn mới có thể chọn số kết nối và stream phù hợp cho HTTP client tin cậy.
