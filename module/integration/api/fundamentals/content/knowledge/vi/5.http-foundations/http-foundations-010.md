# Kết nối dùng lại, ghép kênh và giới hạn tài nguyên kết nối

## 1. Tại sao cách quản lý kết nối ảnh hưởng đến hợp đồng API?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được thiết kế như **hợp đồng giao tiếp giữa các hệ thống**: xác định cách gửi request, nhận response, trao đổi dữ liệu và xử lý lỗi. Bên cạnh phương thức HTTP, URI, header và body, hiệu quả của một API còn phụ thuộc vào cách hệ thống **thiết lập, dùng lại, chia sẻ và giới hạn các kết nối mạng**.

Giả sử dịch vụ bán hàng cần gọi `Inventory API` để kiểm tra tồn kho cho từng sản phẩm. Nếu mỗi request đều mở một kết nối mới, các bước kết nối TCP và thường cả TLS có thể lặp lại nhiều lần. Nếu dùng lại kết nối, chi phí này có thể giảm. Nếu các request cần xử lý đồng thời, HTTP/1.1 và HTTP/2 có cơ chế khác nhau. Nếu mở quá nhiều kết nối hoặc stream, client, gateway và server đều có nguy cơ cạn tài nguyên.

Ba câu hỏi cốt lõi:

1. **Kết nối dùng lại (connection reuse/persistence)**: Có thể gửi nhiều request trên cùng kết nối đã thiết lập hay không?
2. **Ghép kênh (multiplexing)**: Có thể truyền nhiều request/response đồng thời trên một kết nối hay không?
3. **Giới hạn tài nguyên kết nối**: Ai được phép mở bao nhiêu kết nối, có bao nhiêu request/stream hoạt động, chờ bao lâu và đóng khi nào?

| Khái niệm | Ý nghĩa | Lợi ích tiềm năng | Rủi ro nếu quản lý sai |
| --- | --- | --- | --- |
| **Connection reuse** | Nhiều request lần lượt hoặc đồng thời sử dụng kết nối có sẵn, tùy phiên bản HTTP | Giảm độ trễ thiết lập, giảm TLS handshake và áp lực lên hệ thống | Giữ quá nhiều kết nối rảnh, dùng kết nối đã bị đóng |
| **Multiplexing** | Nhiều luồng request/response cùng chia sẻ một kết nối | Tăng mức đồng thời mà không cần mở một kết nối riêng cho mỗi request | Quá nhiều stream, nghẽn flow control, cạnh tranh băng thông |
| **Connection/stream limits** | Giới hạn sockets, stream, hàng đợi, bộ nhớ và thời gian sống | Bảo vệ client, gateway, upstream trước quá tải | Giới hạn quá thấp gây nghẽn; quá cao gây cạn tài nguyên |

**Điểm cần nhớ:** “Một kết nối được dùng lại” không đồng nghĩa “nhiều request được ghép kênh”; “nhiều kết nối” cũng không bảo đảm throughput cao nếu server, database hoặc mạng đã bão hòa.

## 2. Kết nối HTTP gồm những lớp nào?

Một lời gọi API thường đi qua nhiều bước. Với HTTP/1.1 hoặc HTTP/2 trên TLS/TCP:

~~~text
Client                                         API server
  |-- Tra cứu DNS (nếu cần) -------------------|
  |-- Thiết lập TCP -------------------------->|
  |<------------------------ TCP hoàn tất -----|
  |-- Bắt tay TLS (nếu dùng HTTPS) ----------->|
  |<-------------------------- TLS hoàn tất ---|
  |-- HTTP request --------------------------->|
  |<-------------------------- HTTP response --|
  |-- Request tiếp theo trên kết nối sẵn có -->|
  |<-------------------------- Response -------|
~~~

DNS, TCP handshake, TLS handshake, HTTP request và phần xử lý nghiệp vụ là **những chi phí khác nhau**. Chi phí DNS có thể giảm nhờ cache; TLS có cơ chế resume tùy trường hợp; connection reuse giúp tránh việc phải thiết lập lại kết nối cho mỗi request khi kết nối còn phù hợp.

**HTTPS** là HTTP được bảo vệ bởi TLS, nhưng phiên bản HTTP quyết định cách request được truyền trên kết nối đó:

- **HTTP/1.1** thường chạy trên một kết nối TCP, có thể dùng lại cho nhiều request theo thời gian.
- **HTTP/2** thường dùng một kết nối TCP có TLS trong triển khai HTTPS; một kết nối có thể mang nhiều **stream** HTTP đồng thời.
- **HTTP/3** chạy trên **QUIC** qua UDP, tích hợp cơ chế bảo mật TLS 1.3 và ghép kênh các stream QUIC.

Trong hệ thống thực tế có **load balancer, proxy, API gateway**, mỗi chặng có thể dùng một kết nối và một phiên bản giao thức khác nhau:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTP/2 + TLS"| G["API Gateway"]
    G -->|"HTTP/1.1 + TLS"| A["Order API"]
    A -->|"HTTP/2 / gRPC"| I["Inventory Service"]
~~~

Việc client dùng HTTP/2 **không bảo đảm** mọi chặng phía sau đều dùng HTTP/2. Gateway có thể nhận nhiều stream từ client nhưng cần sử dụng **nhiều kết nối upstream HTTP/1.1**, khiến giới hạn pool phía gateway trở thành điểm nghẽn.

## 3. HTTP/1.1: kết nối bền vững và dùng lại kết nối

### 3.1. Keep-alive trong HTTP/1.1

HTTP/1.1 mặc định hỗ trợ **persistent connections**: sau một cặp request–response, kết nối thường có thể được tái sử dụng cho request tiếp theo, trừ khi điều kiện giao thức hoặc một bên yêu cầu đóng. Ví dụ:

~~~http
GET /v1/products/BOOK-42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 33

{"sku":"BOOK-42","available":120}
~~~

Sau khi client nhận đầy đủ response này, nó có thể tiếp tục gửi request khác qua cùng kết nối đang mở. Sự có mặt của `Content-Length` hoặc cách đóng khung message hợp lệ giúp client xác định **điểm kết thúc body**; nếu client không đọc hết hoặc không đóng body đúng cách, một số thư viện không thể tái sử dụng kết nối an toàn.

Trong HTTP/1.1, có thể gửi:

~~~http
Connection: close
~~~

để báo kết nối sẽ không tiếp tục được dùng lại sau trao đổi hiện tại. Header `Keep-Alive` đôi khi được dùng để truyền thông tin gợi ý như timeout; **nó không phải cam kết tuyệt đối** rằng server sẽ giữ kết nối đến đúng thời điểm đó.

**Không nhầm lẫn ba thứ có tên gần giống nhau:**

| Thuật ngữ | Chức năng | Phạm vi |
| --- | --- | --- |
| **HTTP persistent connection / keep-alive** | Tái sử dụng kết nối để gửi thêm request | Cách ứng dụng HTTP quản lý kết nối |
| **TCP keepalive** | Probe mức TCP để phát hiện kết nối hỏng sau thời gian rảnh | Hệ điều hành và TCP stack |
| **HTTP/2 PING** | Kiểm tra kết nối HTTP/2 còn phản hồi ở mức giao thức | Kết nối HTTP/2, cần dùng tiết chế |

Các cơ chế này **không thay thế** timeout của từng request và không nên dùng PING quá dày đặc khiến hạ tầng phát sinh thêm tải hoặc ngắt kết nối.

### 3.2. Giới hạn khi nhiều request đồng thời

HTTP/1.1 truyền thông điệp theo chuỗi byte trên kết nối TCP. Cơ chế **HTTP pipelining** từng cho phép gửi nhiều request trước khi nhận xong các response, nhưng response phải được trả theo thứ tự; cách này ít được sử dụng rộng rãi vì khó khăn về tương thích và **head-of-line blocking**.

Ví dụ ý tưởng:

~~~text
HTTP/1.1 trên một kết nối:
Request A -> Response A
Request B -> Response B
Request C -> Response C

Muốn xử lý đồng thời mà không đợi các response theo thứ tự:
thường phải có nhiều kết nối HTTP/1.1 trong connection pool.
~~~

Một response A chậm có thể chặn response B phía sau trong cùng chuỗi phản hồi. Vì thế, các client HTTP/1.1 thường mở **một số kết nối song song tới origin** thay vì dùng pipelining.

**Kết luận cho HTTP/1.1:** dùng lại kết nối giảm chi phí thiết lập, nhưng mức đồng thời thực tế thường được tạo bằng **nhiều kết nối**; số kết nối cần được giới hạn bằng connection pool.

## 4. Connection pool: dùng lại có kiểm soát

**Connection pool** là cơ chế client hoặc gateway giữ một tập kết nối có thể tái sử dụng cho cùng đích (hoặc nhóm đích phù hợp), thay vì tạo kết nối mới cho từng request.

~~~mermaid
flowchart LR
    R1["Request A"] --> P["Connection Pool"]
    R2["Request B"] --> P
    R3["Request C"] --> P
    P --> C1["TCP/TLS connection 1"]
    P --> C2["TCP/TLS connection 2"]
    P --> C3["TCP/TLS connection 3"]
    C1 --> S["API Server"]
    C2 --> S
    C3 --> S
~~~

Pool có thể chứa **kết nối đang được sử dụng** và **kết nối nhàn rỗi**, tùy thư viện và phiên bản HTTP. Không phải mọi pool đều hoạt động giống nhau: nhiều thư viện HTTP/2 sử dụng một hoặc vài kết nối có thể đồng thời chứa nhiều stream.

### 4.1. Những giới hạn thường gặp

| Cấu hình | Nó giới hạn gì? | Đặt quá thấp | Đặt quá cao |
| --- | --- | --- | --- |
| **Max connections per origin/host** | Số kết nối tới một đích hoặc route | Request phải chờ lấy kết nối | Tốn file descriptors, sockets, RAM, TLS handshakes |
| **Max idle connections** | Số kết nối rảnh được giữ để tái sử dụng | Thường phải kết nối lại | Giữ tài nguyên rảnh lâu |
| **Idle timeout** | Thời gian kết nối rảnh được giữ | Đóng và mở lại quá thường xuyên | Giữ sockets đã không còn hữu ích hoặc bị middlebox đóng |
| **Max connection lifetime** | Tuổi tối đa của một kết nối | Tăng churn nếu quá ngắn | Kết nối cũ có thể tồn tại lâu hơn chu kỳ vận hành mong muốn |
| **Pending acquisition queue** | Số request được phép chờ kết nối/stream | Từ chối sớm hoặc timeout lúc đỉnh | Queue dài, tăng độ trễ và tốn bộ nhớ |
| **Connection acquisition timeout** | Chờ tối đa để lấy tài nguyên trong pool | Bỏ cuộc khi còn khả năng phục vụ | Chờ quá lâu, vượt deadline của caller |
| **Max concurrent requests** | Số thao tác được phép xử lý đồng thời ở client hoặc server | Giảm throughput | Gây quá tải CPU, DB, downstream |

Tên tham số thực tế phụ thuộc thư viện; không được hiểu các tên trong bảng là cấu hình chuẩn chung của HTTP.

### 4.2. Vì sao pool phải được dùng chung?

Nếu một ứng dụng tạo **HTTP client mới cho mỗi request**, mỗi client có thể tạo pool riêng; kết quả là mất reuse và khó kiểm soát tổng số kết nối. Thông thường nên giữ **HTTP client/pool có vòng đời phù hợp với ứng dụng**, chia sẻ giữa các request cùng chính sách kết nối, rồi đóng có kiểm soát khi shutdown.

Ví dụ ý tưởng:

~~~text
Khởi động ứng dụng:
  inventoryClient = HTTPClient(
    connection_pool = shared,
    max_connections_per_origin = configured_limit,
    idle_timeout = configured_timeout
  )

Khi có request nghiệp vụ:
  response = inventoryClient.GET("/v1/inventory/BOOK-42")
  đọc/đóng response body đúng cách

Khi shutdown:
  ngừng nhận việc mới
  cho request đang chạy hoàn tất trong giới hạn
  đóng pool và giải phóng kết nối
~~~

Đây là **pseudocode**, không phải API của một thư viện cụ thể. Khi dùng thực tế, phải tìm hiểu semantics của connection manager: pool có được chia theo origin, proxy, TLS identity, HTTP version hoặc tenant hay không.

### 4.3. Một nguyên tắc vận hành quan trọng

Pool là **nguồn lực hữu hạn**. Khi tất cả kết nối/stream bận, request mới cần **xếp hàng có giới hạn, bị từ chối hoặc chuyển hướng phù hợp**; không nên để hàng đợi phình vô hạn. Pool lớn cũng không giải quyết vấn đề nếu nguồn dữ liệu phía sau chỉ xử lý được một lượng request nhất định.

## 5. HTTP/2: nhiều stream trên một kết nối

### 5.1. Ghép kênh là gì?

HTTP/2 chia dữ liệu thành các **frame** và gắn frame vào những **stream** có định danh riêng. Nhiều stream có thể hoạt động đồng thời trên một kết nối, và frame thuộc các stream khác nhau có thể **xen kẽ** nhau.

~~~text
Một kết nối HTTP/2 (minh họa):

Thời gian --->
| Stream 1: HEADER | Stream 3: HEADER | Stream 1: DATA |
| Stream 5: HEADER | Stream 3: DATA   | Stream 5: DATA |
| Stream 1: DATA   | Stream 3: DATA   | Stream 5: DATA |

Client:
  Request A -- Stream 1 -- Response A
  Request B -- Stream 3 -- Response B
  Request C -- Stream 5 -- Response C
~~~

Trong HTTP/1.1, một response chậm có thể chặn response khác do yêu cầu thứ tự trên cùng kết nối. HTTP/2 cho phép các luồng có **vòng đời và frame riêng**, nên response B có thể tiếp tục truyền dù response A đang chậm ở tầng ứng dụng.

**Multiplexing không phải là “mọi request chạy vô hạn cùng lúc”**: server vẫn có giới hạn stream, CPU, bộ nhớ, tốc độ mạng, database và các phụ thuộc khác.

### 5.2. Các lợi ích thường có

- **Giảm nhu cầu mở nhiều kết nối** để đạt concurrency so với cách dùng nhiều kết nối HTTP/1.1.
- **Giảm chi phí handshake lặp lại**, nhờ dùng một kết nối đã sẵn sàng cho nhiều stream.
- **Nhiều phản hồi cùng tiến triển**, không buộc phải đợi response trước kết thúc như pipeline có thứ tự.
- **Nén header bằng HPACK** để tránh truyền lặp nhiều trường header giữa các request; cần cấu hình/giới hạn kích thước và bộ nhớ phù hợp.

Không nên suy diễn rằng HTTP/2 luôn nhanh hơn HTTP/1.1. Nếu chỉ có một request nhỏ trên một kết nối mới hoặc upstream đang nghẽn CPU, lợi ích có thể ít. Hiệu năng phải được đo dưới workload thực tế.

### 5.3. Giới hạn số stream đồng thời

HTTP/2 có thiết lập **SETTINGS_MAX_CONCURRENT_STREAMS** để mỗi endpoint thông báo số stream đồng thời mà nó cho phép phía còn lại tạo. Đây là **giới hạn theo kết nối và hướng mở stream**, không phải quota tổng thể của dịch vụ.

Ví dụ ý nghĩa:

~~~text
Server cho phép tối đa 100 stream đang mở trên kết nối HTTP/2.
Client có 250 request cần gửi cùng lúc.

Một cách quản lý có thể là:
  100 request sử dụng stream đang hoạt động
  150 request chờ slot hoặc dùng kết nối khác nếu chính sách cho phép
~~~

Con số **100 chỉ là giả định minh họa**. Giá trị thực tế do endpoint và client/server library cấu hình, có thể thay đổi trong thời gian kết nối hoạt động. Không mặc định là mọi HTTP/2 server đều hỗ trợ cùng một số stream.

Nếu workload có nhiều request chậm, chỉ một vài stream rảnh sẽ khiến hàng đợi chờ stream tăng. Thư viện client có thể lựa chọn mở thêm kết nối khi đã chạm giới hạn stream, nhưng điều đó **phụ thuộc implementation và chính sách pool**, không phải hành vi bắt buộc chung.

### 5.4. Flow control ở cấp stream và kết nối

HTTP/2 có **flow control** để ngăn sender truyền DATA nhanh hơn mức receiver có thể nhận và xử lý:

- **Stream-level window** giới hạn luồng dữ liệu có thể gửi trên từng stream.
- **Connection-level window** giới hạn tổng lượng DATA được phép gửi trên cả kết nối.
- Khi receiver tiêu thụ dữ liệu, việc cập nhật cửa sổ (ví dụ `WINDOW_UPDATE`) cho phép sender truyền tiếp.

Ví dụ, nếu ứng dụng nhận stream tải dữ liệu lớn nhưng **không tiêu thụ body**, cửa sổ có thể không được mở lại đầy đủ. Điều này làm stream chậm hoặc tắc; trong một số trường hợp, còn ảnh hưởng các stream khác qua cửa sổ cấp kết nối hoặc tài nguyên chung.

**Flow control không tương đương rate limit nghiệp vụ**. Flow control quản lý luồng byte để bảo vệ bộ đệm; rate limiting quản lý số request hoặc lượng tài nguyên theo client/tenant và có thể phản hồi `429 Too Many Requests`.

### 5.5. HTTP/2 vẫn có giới hạn TCP head-of-line blocking

Mọi stream HTTP/2 trong cùng một kết nối TCP cùng dùng **một luồng byte có thứ tự của TCP**. Khi một segment TCP mất và phải truyền lại, dữ liệu phía sau không thể được bàn giao theo thứ tự cho lớp HTTP/2 cho tới khi TCP khôi phục phần thiếu. Do đó:

> HTTP/2 loại bỏ tình trạng response phải đi theo thứ tự của pipeline HTTP/1.1, **nhưng không loại bỏ TCP-level head-of-line blocking khi mất gói**.

Đây là một lý do HTTP/3 sử dụng QUIC với nhiều stream độc lập ở tầng truyền tải.

## 6. HTTP/3 và QUIC: giới hạn nghẽn theo luồng thay đổi ra sao?

HTTP/3 chạy trên **QUIC (UDP)**. QUIC cung cấp kết nối được mã hóa, điều khiển tắc nghẽn, truyền lại dữ liệu và nhiều stream độc lập. Mỗi HTTP request/response thường sử dụng một stream HTTP/3 trên QUIC.

### 6.1. Điểm khác quan trọng

| Tính năng | HTTP/2 trên TCP | HTTP/3 trên QUIC |
| --- | --- | --- |
| Lớp vận chuyển | TCP, thường kèm TLS | QUIC qua UDP, tích hợp TLS 1.3 |
| Ghép kênh request | Có, bằng HTTP/2 streams | Có, bằng QUIC/HTTP/3 streams |
| Mất gói thuộc một stream | Có thể chặn tiến triển của dữ liệu các stream khác tại tầng TCP | Truyền lại dữ liệu stream bị ảnh hưởng không buộc các stream khác chờ cùng một thứ tự byte |
| Chia sẻ băng thông | Các stream chia sẻ kết nối TCP | Các stream vẫn chia sẻ đường mạng và congestion control của QUIC |
| Giới hạn stream | HTTP/2 có `SETTINGS_MAX_CONCURRENT_STREAMS` | QUIC điều khiển giới hạn stream có thể mở qua cơ chế transport của QUIC |
| Vận hành | Phù hợp rộng với hạ tầng HTTP/2 | Phụ thuộc hỗ trợ QUIC/UDP của client, proxy, mạng và server |

HTTP/3 có thể cải thiện tình huống mất gói đối với nhiều stream, nhưng **không loại bỏ mọi độ trễ do tắc nghẽn**. Nếu băng thông vật lý bị giới hạn hoặc server đang quá tải, nhiều stream vẫn cạnh tranh tài nguyên.

### 6.2. Không thể thay giao thức bằng một dòng cấu hình bất kỳ

Khả năng dùng HTTP/3 phụ thuộc cả **client, server, cơ chế thương lượng giao thức, firewall, proxy và hạ tầng UDP**. Nếu proxy trước server chỉ hỗ trợ HTTP/2, chặng phía sau có thể không sử dụng QUIC. Khi chọn phiên bản giao thức, hãy thử tải thực tế, quan sát tỷ lệ negotiation và fallback, và bảo đảm timeout/retry vận hành đúng trong mọi trường hợp.

## 7. Giới hạn tài nguyên kết nối ở client, gateway và server

Không có một tham số “max connections” duy nhất giải quyết được bài toán. Mỗi tầng có các giới hạn riêng:

~~~mermaid
flowchart LR
    C["Client pool<br/>connections + pending queue"] --> G["Gateway<br/>active requests + streams"]
    G --> U["Upstream pool<br/>connections / streams"]
    U --> A["API workers<br/>CPU + memory"]
    A --> D["Database pool<br/>concurrent queries"]
~~~

| Tầng | Tài nguyên/giới hạn điển hình | Dấu hiệu khi chạm giới hạn |
| --- | --- | --- |
| **Client** | Số socket, kết nối theo origin, stream, pending queue, deadline | Thời gian chờ lấy kết nối tăng; timeout dù server còn nhanh |
| **Gateway/load balancer** | Kết nối frontend/backend, stream, request đang xử lý, bộ đệm | 502/503/504, reset, hàng đợi upstream tăng |
| **API server** | File descriptors, bộ nhớ mỗi socket/stream, CPU, request workers | Kết nối mới bị từ chối, latency tăng, 503 |
| **Database** | Connection pool DB, transaction/locks, query concurrency | Pool acquire time tăng, truy vấn chờ lâu, lock contention |
| **Operating system/mạng** | File descriptor, ephemeral port, socket buffers, conntrack | Lỗi mở socket, port exhaustion, nhiều TIME_WAIT |
| **Consumer/tenant** | Quota request, byte rate, stream count, số job nền | 429 hoặc lỗi giới hạn theo hợp đồng |

### 7.1. Ba loại giới hạn cần tách

**Connection limit** là số kết nối đang mở. **Stream/concurrency limit** là số hoạt động đồng thời. **Rate limit** là lượng request hoặc byte được cho phép **trong một khoảng thời gian**. Ví dụ:

~~~text
Max open connections:        20
Max concurrent HTTP requests: 200
Rate limit:                1000 requests/phút/tenant
~~~

Đây là **ba chỉ số ví dụ hoàn toàn khác nhau**, có thể cùng tồn tại. Một kết nối HTTP/2 có thể mang nhiều request đồng thời; một request mất vài giây sẽ giữ tài nguyên hoạt động lâu hơn request chỉ mất vài mili giây.

### 7.2. Tại sao concurrency tăng khi latency tăng?

Trong điều kiện ổn định, quan hệ gần đúng của **Little's Law**:

\[
\text{Số request đồng thời trung bình} \approx
\text{Request/giây} \times
\text{Thời gian đáp ứng trung bình (giây)}
\]

Giả sử 300 RPS với thời gian trung bình **0,2 giây**, mức đồng thời trung bình liên quan sẽ khoảng **60 request**. Nếu latency tăng lên **2 giây** nhưng vẫn tiếp nhận 300 RPS, mức đồng thời sẽ khoảng **600 request** nếu hệ thống còn giữ được tốc độ đó. Đây là phép tính minh họa theo trạng thái ổn định, không áp dụng trực tiếp cho peak hoặc queue biến động.

Hệ quả: **hạ tầng chậm đi có thể khiến số request đang mở tăng mạnh**, kéo theo bộ nhớ, sockets và hàng đợi tăng; điều này tiếp tục làm hệ thống chậm. Vì vậy không nên đặt concurrency limit chỉ dựa vào RPS trung bình.

### 7.3. Ephemeral ports và TIME_WAIT

Khi tạo nhiều kết nối TCP ngắn, hệ điều hành phải quản lý local ports và trạng thái của các kết nối đã đóng. Trong một số mô hình NAT/proxy, số kết nối ngắn lớn có thể gây **ephemeral port exhaustion** hoặc áp lực lên bảng kết nối. **Connection reuse** giúp giảm churn, nhưng không biến số lượng socket hoạt động thành vô hạn.

Không nên “sửa” vấn đề bằng cách tắt TIME_WAIT hoặc tăng giới hạn hệ điều hành tùy tiện. Trước tiên hãy xác định client có đang **tạo HTTP client/pool mới liên tục**, không tiêu thụ response body, không giới hạn concurrency hoặc retry quá nhiều hay không.

## 8. Timeout ở các lớp khác nhau

“Timeout 5 giây” là một phát biểu chưa đủ. Một request qua mạng có nhiều mốc chờ:

| Timeout / deadline | Bắt đầu và kết thúc | Khi vượt ngưỡng |
| --- | --- | --- |
| **Connection acquisition timeout** | Chờ slot trong connection/stream pool | Client chưa có tài nguyên gửi request |
| **Connect timeout** | Thiết lập kết nối TCP (hoặc transport tương đương) | Không kết nối được đúng hạn |
| **TLS handshake timeout** | Hoàn tất bắt tay bảo mật | Không có phiên an toàn đúng hạn |
| **Request write timeout** | Gửi request body | Gửi body chưa hoàn tất đúng hạn |
| **Response-header / first-byte timeout** | Đợi server bắt đầu trả response | Không nhận được đầu phản hồi đúng hạn |
| **Read/idle timeout** | Chờ dữ liệu tiếp theo khi đang đọc/stream | Không có dữ liệu trong khoảng cho phép |
| **Overall request deadline** | Toàn bộ thời gian mà lời gọi được phép sử dụng | Client ngừng chờ theo ngân sách tổng |
| **Idle connection timeout** | Kết nối không hoạt động sau request | Đóng kết nối nhàn rỗi để giải phóng tài nguyên |

Tên và cách vận hành các timeout khác nhau giữa thư viện. Cần biết **timeout nào đang kích hoạt**, vì hướng khắc phục hoàn toàn khác:

- Chờ slot trong pool lâu → xem **pool occupancy, concurrency và pending queue**.
- Kết nối mới chậm → xem **DNS, TCP/TLS, mạng hoặc giới hạn server**.
- Response đầu chậm → xem **queue, CPU, DB, upstream**.
- Stream dừng giữa chừng → xem **flow control, receiver đọc chậm, mất kết nối**.

### Timeout và tính đúng đắn nghiệp vụ

Client timeout **không đồng nghĩa server chưa thực thi**. Nếu POST tạo đơn đã được gửi và kết nối mất sau khi server commit, gửi lại vô điều kiện có thể tạo đơn thứ hai. API cần **idempotency key, request ID hoặc API kiểm tra trạng thái** theo hợp đồng.

Việc server hoặc client đóng một kết nối **không tự rollback** giao dịch cơ sở dữ liệu hay thu hồi thanh toán đã thực hiện.

## 9. Đóng kết nối, reset stream và graceful shutdown

Một kết nối có thể bị đóng dù ứng dụng mong đợi dùng lại: server deploy, idle timeout, load balancer thay backend, proxy reset, lỗi mạng hoặc chính sách tài nguyên.

### 9.1. Kết nối dùng lại không phải cam kết tồn tại mãi

Client cần xử lý tình huống:

- Pool chọn một kết nối rảnh nhưng server đã đóng từ trước.
- Kết nối mất trong khi đang gửi request hoặc đọc response.
- Một stream HTTP/2 bị reset trong khi các stream khác vẫn hoạt động.
- Gateway đang thực hiện graceful shutdown và ngừng nhận request mới.

Client nên cho phép thư viện HTTP quản lý việc loại bỏ kết nối hỏng, tạo kết nối thay thế khi cần và retry **chỉ khi thao tác an toàn theo hợp đồng**. Không tự động gửi lại POST có tác dụng phụ nếu chưa xác định được kết quả.

### 9.2. GOAWAY trong HTTP/2

HTTP/2 có frame **GOAWAY** để endpoint báo rằng không nhận thêm stream mới trên kết nối đó. Nó cũng mang thông tin giúp bên nhận biết ngưỡng stream mà endpoint có thể đã xử lý. Client thường chuyển những request mới sang kết nối khác theo chính sách thư viện.

Điều này hữu ích khi **rolling deployment hoặc shutdown**. Tuy nhiên, GOAWAY không tự bảo đảm mọi request đang chạy đã hoàn tất; việc xác định yêu cầu nào có thể gửi lại cần tuân thủ ngữ nghĩa giao thức, trạng thái thực tế và idempotency của operation.

HTTP/3 cũng có cơ chế thông báo đóng có kiểm soát, với ngữ nghĩa riêng của HTTP/3/QUIC. Không nên dùng quy tắc stream ID của HTTP/2 để tự diễn giải byte-level HTTP/3.

### 9.3. Shutdown có kiểm soát

Quy trình vận hành tham khảo:

1. Ngừng nhận request/stream mới hoặc thông báo drain qua gateway.
2. Cho các request đang chạy hoàn tất trong **drain deadline** phù hợp.
3. Thông báo trạng thái đóng kết nối bằng cơ chế giao thức/hạ tầng tương ứng.
4. Đóng kết nối, giải phóng sockets và kết thúc process.

Nếu drain quá ngắn, request bị ngắt hàng loạt; nếu quá dài, quá trình triển khai có thể bị treo bởi stream tồn tại lâu. Với server streaming/gRPC, cần quy tắc **hủy, nối lại và replay** rõ ràng.

## 10. Phân biệt lưu lượng, số kết nối và số stream

Ví dụ giả định có hai cách phục vụ **500 request đồng thời**:

| Cách triển khai minh họa | Kết nối | Đơn vị đồng thời | Điều đáng quan tâm |
| --- | --- | --- | --- |
| HTTP/1.1, không pipelining | Có thể cần nhiều kết nối để xử lý song song | Thường một request đang xử lý trên mỗi kết nối | Số sockets và TLS sessions |
| HTTP/2 ghép kênh | Có thể sử dụng ít kết nối hơn | Nhiều stream trên mỗi kết nối, trong giới hạn cho phép | Stream limit, flow control, memory và queue |
| HTTP/3 ghép kênh | Có thể sử dụng ít kết nối QUIC hơn | Nhiều stream QUIC đồng thời | QUIC stream limit, flow control và congestion control |

Không nên chốt rằng “HTTP/2 chỉ cần đúng một kết nối” hay “HTTP/3 luôn tốt hơn”. Số kết nối tối ưu còn phụ thuộc vào origin, load balancer, bandwidth, loss rate, số endpoint, chính sách pool và tài nguyên.

### Trường hợp gateway trở thành nút nghẽn

~~~text
100 client HTTP/2 connections
   | nhiều stream đồng thời
   v
API Gateway
   | pool chỉ có 10 kết nối HTTP/1.1 tới upstream
   v
Order API
~~~

Phía ngoài gateway nhìn thấy HTTP/2 được ghép kênh, nhưng upstream HTTP/1.1 có thể chỉ xử lý được một phần request đồng thời qua 10 kết nối, khiến phần còn lại phải xếp hàng. Đây là lý do phải đo **từng chặng** và không chỉ nhìn biểu đồ latency từ client.

### Connection coalescing không được giả định tùy tiện

Một số client HTTP/2 có thể tái sử dụng kết nối cho nhiều origin khi thỏa các điều kiện về chứng chỉ, phân giải tên và thẩm quyền server. Tuy vậy, không được coi hai hostname bất kỳ dùng được chung một kết nối chỉ vì cùng địa chỉ IP. Chính sách bảo mật TLS, origin và authorization phải được thư viện tuân thủ.

## 11. Thiết kế giới hạn theo nhu cầu tích hợp

Để chọn cấu hình cho một `Inventory API`, cần thu thập các yêu cầu:

| Nhóm | Câu hỏi cần hỏi | Bằng chứng |
| --- | --- | --- |
| **Traffic** | RPS trung bình và peak? Burst kéo dài bao lâu? | Access logs, forecast flash sale |
| **Latency** | p95/p99 ở tải mục tiêu? Timeout client bao nhiêu? | Gateway latency, load test |
| **Concurrency** | Có bao nhiêu request/stream hoạt động đồng thời? | Active streams, in-flight requests |
| **Protocol** | Client/gateway/upstream dùng HTTP/1.1, HTTP/2 hay HTTP/3? | ALPN/negotiation metrics, cấu hình proxy |
| **Pool** | Max active/idle connections, pending queue, idle timeout? | Pool metrics và timeout counters |
| **Payload** | Body request/response lớn nhất? Có stream dài? | Payload histogram, memory profile |
| **Reliability** | Nếu mất kết nối, request nào retry an toàn? | Idempotency contract, operation status |
| **Security** | TLS/mTLS, xác thực mỗi request, tenant isolation? | Architecture review, auth metrics |
| **Operations** | Deploy/drain ảnh hưởng kết nối dài thế nào? | Shutdown test, GOAWAY/reset metrics |

### Một mẫu ngân sách giới hạn (giá trị giả định)

~~~yaml
service: Inventory API
consumers: Order Service, Web Gateway
traffic:
  averageRps: 120
  peakRps: 600
  peakDurationSeconds: 180
http:
  preferredProtocol: HTTP/2
  fallback: HTTP/1.1 (nếu hệ thống cho phép)
clientPool:
  maxConnectionsPerOrigin: TBD
  maxIdleConnections: TBD
  connectionAcquireTimeoutMs: TBD
  idleTimeoutSeconds: TBD
request:
  overallDeadlineMs: TBD
  maxInFlightRequests: TBD
server:
  maxConcurrentStreams: TBD  # Áp dụng khi dùng HTTP/2
  maxRequestBodyBytes: TBD
acceptance:
  p95LatencyMsAtPeak: TBD
  successfulResponseRatioAtPeak: TBD
  maxPendingRequests: TBD
~~~

Đây là **phiếu yêu cầu minh họa**, không phải tệp cấu hình hợp lệ cho một thư viện cụ thể. Các giá trị `TBD` phải được xác định từ dữ liệu thực nghiệm. Việc chọn giới hạn connections, streams và queue cần được kiểm tra cùng **CPU, DB pool, upstream latency và error rate**; tăng riêng từng giới hạn có thể làm throughput giảm nếu hệ thống rơi vào quá tải.

### Ví dụ cấu hình sai và hậu quả

| Lựa chọn | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Mở HTTP client mới cho mỗi lần GET | Tăng TCP/TLS handshakes và churn | Dùng client/pool có vòng đời phù hợp |
| Pool HTTP/1.1 chỉ có một kết nối khi nhiều request đồng thời | Request chờ dài, mặc dù server có thể phục vụ thêm | Điều chỉnh số kết nối và concurrency sau khi đo |
| Giữ hàng nghìn kết nối idle quá lâu | Tốn sockets, RAM và file descriptors | Đặt idle timeout, max idle, giám sát sử dụng |
| Không giới hạn request chờ pool | Hàng đợi vô hạn, tăng latency và bộ nhớ | Queue có giới hạn, deadline và backpressure |
| Tin HTTP/2 cho phép vô hạn stream | Overload stream/CPU/DB, stream reset | Tôn trọng SETTINGS, giới hạn in-flight |
| Không đọc hết/đóng response body | Leak hoặc giảm khả năng reuse tùy thư viện | Quản lý body và lifecycle đúng |
| Retry mọi timeout của POST | Có thể tạo đơn hoặc thanh toán trùng | Idempotency key, tra cứu trạng thái |
| Server đóng kết nối ngay khi deploy | Ngắt nhiều request/stream đang xử lý | Graceful shutdown, drain và reconnect |

## 12. Quan sát và kiểm thử các đặc tính kết nối

Một bài load test API chỉ báo **RPS và p95 latency** chưa đủ để chứng minh connection reuse và multiplexing đang hoạt động tốt. Cần nhìn thêm tài nguyên và điểm chờ.

### 12.1. Metrics nên thu thập

| Metric | Ý nghĩa khi phân tích |
| --- | --- |
| **Connections created / second** | Tốc độ tạo kết nối; tăng bất thường có thể là mất reuse |
| **Open connections (active/idle)** | Pool có đầy hoặc giữ kết nối rảnh quá nhiều không |
| **Connection acquisition wait time** | Request chậm do chờ pool, không nhất thiết do server |
| **TLS handshake rate và latency** | Chi phí thiết lập kết nối mới |
| **HTTP/2 active streams per connection** | Mức sử dụng ghép kênh và độ gần giới hạn |
| **Pending requests/queue depth** | Backpressure và nguy cơ timeout |
| **Flow-control stalled time** | Có stream nghẽn vì receiver đọc chậm hoặc window không mở |
| **Reset/GOAWAY/connection close counts** | Có gián đoạn kết nối, deploy hoặc lỗi giao thức không |
| **p50/p95/p99 request latency** | Chất lượng phản hồi ở từng phân vị |
| **Error rate (429/502/503/504)** | Áp lực quota, upstream, gateway và timeout |
| **Process sockets, file descriptors, memory** | Chi phí thực sự của kết nối và stream |

Tên metrics và khả năng truy xuất khác nhau giữa thư viện/hạ tầng. Cần gắn **service, endpoint, instance, consumer và HTTP version** phù hợp mà không tạo nhãn có cardinality quá lớn.

### 12.2. Kịch bản kiểm thử nên có

1. **Tải đều**: đo RPS, p95/p99 latency, connection creation rate và pool reuse.
2. **Burst ngắn**: tăng đồng thời gấp nhiều lần rồi quan sát queue, stream limit, 429/503 và phục hồi.
3. **Response body lớn/stream dài**: kiểm tra flow control, RAM và việc client tiêu thụ dữ liệu.
4. **Client đọc chậm**: xem server/gateway có giữ quá nhiều buffer hay ảnh hưởng các stream khác không.
5. **Mạng mất gói và tăng RTT**: so sánh hành vi HTTP/1.1, HTTP/2, HTTP/3 khi môi trường hỗ trợ.
6. **Đóng kết nối idle ở một phía**: xác nhận client phát hiện và tái tạo kết nối đúng, retry an toàn.
7. **Rolling deployment**: kiểm tra drain, GOAWAY/reset và các request đang chạy.
8. **Downstream chậm hoặc hết DB connection**: xác minh queue có giới hạn, fail fast và không lan truyền quá tải.
9. **Retry sau khi response bị mất**: xác nhận thao tác có tác dụng phụ không bị xử lý trùng.

**Điểm nghiệm thu nên nêu rõ hoàn cảnh:** phiên bản HTTP, cấu hình pool/stream, kích thước request, tỷ lệ đọc/ghi, vùng mạng, thời gian giữ peak, tiêu chí lỗi và ngưỡng latency. Không nên tuyên bố “đạt 600 RPS” khi phần lớn request timeout hoặc dữ liệu trả sai.

## 13. Bài tập thực hành: phân tích một tình huống chịu tải

Một hệ thống có `OrderService` gọi `InventoryService`:

- Trung bình 120 request/giây, đỉnh 600 request/giây trong ba phút.
- HTTP client được khởi tạo lại cho từng request.
- Gateway bên ngoài dùng HTTP/2 nhưng gọi upstream bằng HTTP/1.1.
- Gateway chỉ giữ mười kết nối upstream.
- Trong đợt cao điểm, nhiều request chờ 2 giây trước khi thực sự đến InventoryService.
- Một số request POST giữ hàng bị timeout rồi được gửi lại tự động.

**Câu hỏi:**

1. Vì sao số TLS handshake có thể tăng mạnh dù request gửi cùng một API?
2. Việc client dùng HTTP/2 có đồng nghĩa phía upstream cũng đang ghép kênh không?
3. Đâu là dấu hiệu cho thấy **chờ pool** đang đóng góp đáng kể vào latency?
4. Có nên lập tức tăng max connections upstream lên 1.000 mà không đo thêm không?
5. Rủi ro khi retry POST giữ hàng sau timeout là gì?
6. Cần thu thập metrics nào để kiểm tra giả thuyết trước khi thay đổi cấu hình?

### Gợi ý đáp án

1. Việc tạo HTTP client mới cho từng request có thể tạo pool riêng, khiến không tận dụng được kết nối TCP/TLS sẵn có.
2. Không; gateway có thể chuyển từ HTTP/2 phía ngoài sang HTTP/1.1 phía upstream. Giới hạn kết nối upstream vẫn có thể là nút nghẽn.
3. Thời gian `connection acquisition` lớn, pending queue tăng, trong khi upstream latency thuần không tăng tương ứng.
4. Không; phải đo CPU, sockets, DB pool, thời gian xử lý và tải từng instance. Tăng quá mạnh có thể chuyển nút nghẽn sang upstream hoặc gây cạn tài nguyên.
5. Request đầu có thể đã giữ hàng thành công nhưng response bị mất; retry có thể giữ hàng lần thứ hai. Cần request ID/idempotency và cơ chế xác minh trạng thái.
6. Connection creation rate, active/idle pool, wait time, queue depth, active streams, open sockets, p95/p99 theo từng chặng, upstream errors và timeout count.

## 14. Checklist thiết kế và review

- [ ] Đã xác định **phiên bản HTTP của từng chặng** client–gateway–server, không giả định toàn tuyến dùng cùng giao thức.
- [ ] HTTP client/pool được dùng lại theo vòng đời phù hợp và quản lý response body đúng.
- [ ] Phân biệt **persistent connection** với **multiplexing**, **TCP keepalive** và **HTTP/2 PING**.
- [ ] Có giới hạn và metrics cho **kết nối active/idle**, **stream**, **request in-flight** và **hàng đợi chờ**.
- [ ] Có chính sách **idle timeout, connect timeout, acquire timeout và overall deadline**.
- [ ] Ghi rõ các giới hạn **rate/traffic**, **concurrency** và **connection** là những đại lượng khác nhau.
- [ ] Tôn trọng cơ chế flow control và giới hạn stream của giao thức; có chính sách xử lý client đọc chậm.
- [ ] Retry chỉ diễn ra khi an toàn theo ngữ nghĩa thao tác; các request có tác dụng phụ có idempotency hoặc cách xác minh kết quả.
- [ ] Đã thử **mất kết nối, reset stream, rolling deploy, burst traffic và downstream slow**.
- [ ] Cấu hình được xác nhận bằng **latency, throughput, error rate và mức sử dụng tài nguyên** trên workload đại diện.

---

**Ghi nhớ:** **Dùng lại kết nối** giúp tránh chi phí thiết lập lặp lại; **ghép kênh** cho phép nhiều request/response hoạt động trên một kết nối; **giới hạn tài nguyên** giúp những cơ chế đó vận hành ổn định khi tải tăng. HTTP/1.1 thường cần nhiều kết nối để xử lý song song, HTTP/2 ghép kênh bằng stream trên TCP, còn HTTP/3 dùng stream của QUIC để giảm tác động của TCP head-of-line blocking. Thiết kế API đáng tin cậy cần kết hợp **pool, timeout, flow control, giới hạn đồng thời, retry an toàn và quan sát từng chặng**, thay vì chỉ tăng số kết nối.
