# HTTP/1.1 và ghép kênh của HTTP/2

HTTP/1.1 và HTTP/2 đều là phiên bản của giao thức HTTP dùng để trao đổi yêu cầu và phản hồi giữa client với server. Chúng có cùng những khái niệm ở tầng ứng dụng như method, URI, status code, header và nội dung message, nhưng cách truyền các message qua kết nối mạng khác nhau đáng kể.

HTTP/1.1 thường duy trì kết nối TCP để tái sử dụng, nhưng một kết nối không ghép kênh nhiều cặp request/response độc lập theo cách HTTP/2 thực hiện. HTTP/2 chia dữ liệu thành các frame thuộc những stream riêng, nhờ đó nhiều request và response có thể được truyền xen kẽ trên cùng một kết nối. Cơ chế này giảm thời gian chờ do phải xếp hàng ở tầng HTTP và giảm nhu cầu mở nhiều kết nối TCP tới cùng một máy chủ.

Trong Apache Tomcat, khác biệt này chủ yếu nằm ở connector và tầng giao thức truyền tải. Ứng dụng Servlet vẫn xử lý request, response, cookie và session theo mô hình quen thuộc; HTTP/2 thay đổi cách các message được đóng khung và truyền qua kết nối.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả cách HTTP/1.1 tái sử dụng kết nối và giới hạn của việc gửi nhiều request trên một kết nối.
- Giải thích connection, stream, frame và cơ chế ghép kênh của HTTP/2.
- Phân biệt head-of-line blocking ở tầng HTTP với hiện tượng chặn do TCP.
- So sánh HTTP/1.1 và HTTP/2 về kết nối, thứ tự message, nén header và điều khiển luồng.
- Kiểm tra phiên bản HTTP mà client thực sự thương lượng được và nhận biết các điểm cần cấu hình khi chạy Tomcat.

## 1. HTTP/1.1 hoạt động như thế nào?

### 1.1. Cấu trúc request và response

HTTP/1.1 dùng request line hoặc status line và các header dạng văn bản; body (nếu có) chứa dữ liệu theo nội dung và có thể là byte bất kỳ. Một request có request line, các header, một dòng trống phân cách header với phần nội dung và có thể có body:

```http
GET /products/42 HTTP/1.1
Host: shop.example.test
Accept: application/json
Cookie: session=abc123

```

Response cũng có cấu trúc tương tự, bắt đầu bằng status line:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 27

{"id":42,"name":"Keyboard"}
```

Request line chứa method, request target và phiên bản HTTP. Status line chứa phiên bản HTTP, status code và reason phrase. Header truyền metadata như kiểu nội dung, thông tin xác thực, cache hoặc cookie. Body mang dữ liệu ứng dụng nếu message cần gửi nội dung.

### 1.2. Persistent connection (Keep-Alive)

HTTP/1.1 mặc định cho phép kết nối được duy trì sau khi một response hoàn tất. Client có thể gửi request tiếp theo trên cùng kết nối TCP thay vì thiết lập lại kết nối cho từng request. Header `Connection: close` yêu cầu đóng kết nối sau message hiện tại; trong HTTP/1.1, thông thường không cần gửi `Connection: keep-alive` để bật hành vi mặc định này.

Tái sử dụng kết nối giúp giảm chi phí bắt tay TCP và, với HTTPS, giảm số lần bắt tay TLS. Tuy vậy, persistent connection không đồng nghĩa với ghép kênh. Nếu client không dùng pipelining, nó thường phải nhận xong response hiện tại trước khi gửi request tiếp theo trên cùng kết nối. Các request khác có thể được gửi qua những kết nối TCP song song.

### 1.3. Pipelining và head-of-line blocking ở tầng HTTP

HTTP/1.1 định nghĩa pipelining: client có thể gửi nhiều request liên tiếp mà chưa chờ từng response. Server vẫn phải trả response theo đúng thứ tự request đã nhận trên kết nối đó. Vì vậy, nếu request đầu tiên xử lý lâu, các response phía sau phải chờ dù server có thể đã xử lý xong chúng. Đây là một dạng head-of-line blocking (HOL) ở tầng HTTP.

```text
HTTP/1.1 - một kết nối, không pipelining

Client                         Server
  | -------- Request A --------> |
  | <------- Response A -------- |
  | -------- Request B --------> |
  | <------- Response B -------- |

HTTP/1.1 - pipelining

Client                         Server
  | -------- Request A --------> |
  | -------- Request B --------> |
  | -------- Request C --------> |
  | <------- Response A -------- |
  | <------- Response B -------- |
  | <------- Response C -------- |
              (response phải theo thứ tự A, B, C)
```

Pipelining ít được triển khai rộng rãi trong trình duyệt do các vấn đề tương thích, xử lý lỗi và HOL. Một cách phổ biến để tăng số request đồng thời với HTTP/1.1 là mở nhiều kết nối TCP tới cùng origin. Cách này có thể cải thiện độ trễ trong một số tình huống, nhưng tiêu tốn thêm socket, tài nguyên server và chi phí thiết lập kết nối; nó cũng không loại bỏ mọi giới hạn về thứ tự và truyền tải.

## 2. HTTP/2: framing và stream

HTTP/2 giữ lại ngữ nghĩa HTTP quen thuộc nhưng thay đổi cách mã hóa message trên đường truyền. Thay vì gửi toàn bộ request/response theo cấu trúc văn bản của HTTP/1.1, HTTP/2 dùng giao thức framing nhị phân. Một kết nối HTTP/2 có thể chứa nhiều stream; mỗi stream là một luồng trao đổi độc lập, được nhận diện bằng stream ID.

### 2.1. Connection, stream, message và frame

- **Connection** là kết nối HTTP/2 giữa hai đầu cuối, thường chạy trên một kết nối TCP. Với HTTPS, hai bên thường thương lượng giao thức `h2` qua TLS ALPN.
- **Stream** là một chuỗi frame hai chiều có ID riêng. Nhiều stream có thể tồn tại đồng thời trên cùng connection.
- **Message** là request hoặc response HTTP được truyền trong một stream.
- **Frame** là đơn vị truyền nhỏ nhất của HTTP/2. Frame có header nhị phân, trong đó có loại frame, độ dài và stream ID; payload chứa dữ liệu tương ứng.

Một request thường được mở bằng frame `HEADERS`, sau đó có thể có một hoặc nhiều frame `DATA`. Response được truyền trên cùng stream theo chiều ngược lại. Cờ `END_STREAM` cho biết một phía đã kết thúc việc gửi dữ liệu trên stream đó. Một số frame như `SETTINGS`, `PING` và `GOAWAY` phục vụ điều khiển connection; `WINDOW_UPDATE` điều chỉnh cửa sổ điều khiển luồng; `RST_STREAM` kết thúc một stream.

Các frame thuộc những stream khác nhau có thể xen kẽ nhau trên connection. Tuy nhiên, thứ tự frame trong cùng một stream vẫn được duy trì để bên nhận ghép lại đúng message. HTTP/2 không yêu cầu response của stream A phải hoàn tất trước khi response của stream B được gửi.

### 2.2. Ghép kênh (multiplexing)

Giả sử trình duyệt cần tải HTML, CSS, JavaScript và một ảnh từ cùng origin. Với HTTP/1.1, trình duyệt thường phải dùng nhiều kết nối hoặc chờ request trước hoàn tất trên một kết nối. Với HTTP/2, các request có thể được đặt trên những stream riêng và frame của chúng được truyền xen kẽ trên một connection:

```text
HTTP/2 - một connection, nhiều stream

Client                                      Server
  | ---- HEADERS (stream 1: HTML) ----------> |
  | ---- HEADERS (stream 3: CSS) -----------> |
  | ---- HEADERS (stream 5: JavaScript) ----> |
  | <--- HEADERS (stream 3) ----------------- |
  | <--- DATA    (stream 1) ----------------- |
  | <--- DATA    (stream 5) ----------------- |
  | <--- DATA    (stream 1) ----------------- |
  | <--- DATA    (stream 3) ----------------- |
  | <--- DATA    (stream 5, END_STREAM) ----- |
  | <--- DATA    (stream 1, END_STREAM) ----- |
  | <--- DATA    (stream 3, END_STREAM) ----- |

  Frame của các stream có thể xen kẽ; mỗi stream vẫn được ghép
  lại theo đúng thứ tự frame của chính stream đó.
```

Đó là ý nghĩa của multiplexing: nhiều luồng HTTP cùng chia sẻ một connection và tiến triển độc lập ở tầng HTTP. Server có thể xử lý các request đồng thời nếu kiến trúc và tài nguyên ứng dụng cho phép. Multiplexing không đảm bảo mọi request sẽ được thực thi song song, cũng không tự làm cho mã ứng dụng chạy nhanh hơn; nó loại bỏ một số ràng buộc xếp hàng trong cách truyền message.

### 2.3. Nén header bằng HPACK

Các request web thường lặp lại nhiều header như `:authority`, `user-agent`, `accept` và cookie. HTTP/2 dùng HPACK để mã hóa header hiệu quả hơn bằng cách kết hợp bảng tĩnh, bảng động và mã hóa giá trị. Nhờ đó, các header lặp lại có thể được biểu diễn ngắn hơn sau khi trạng thái bảng được đồng bộ giữa hai đầu.

HPACK chỉ xử lý header. Nó không tự nén body của response. Nếu muốn nén nội dung như JSON, HTML hoặc CSS, ứng dụng và server vẫn sử dụng cơ chế content coding như gzip hoặc Brotli theo khả năng hỗ trợ và cấu hình của hai bên.

### 2.4. Điều khiển luồng và giới hạn stream

HTTP/2 có flow control để một bên gửi không làm bên nhận bị tràn bộ đệm. Cơ chế này hoạt động ở hai phạm vi:

- **Stream-level flow control** giới hạn lượng DATA đang chờ trên từng stream.
- **Connection-level flow control** giới hạn tổng lượng DATA đang chờ trên toàn connection.

Bên nhận có thể gửi `WINDOW_UPDATE` để tăng cửa sổ khi đã xử lý dữ liệu. Hai đầu cũng trao đổi các tham số bằng `SETTINGS`; ví dụ `SETTINGS_MAX_CONCURRENT_STREAMS` công bố số stream đồng thời tối đa mà một đầu sẵn sàng chấp nhận. Giới hạn thực tế còn phụ thuộc client, server, proxy và tài nguyên hệ thống.

Một số triển khai hỗ trợ thông tin ưu tiên stream để gợi ý cách phân bổ tài nguyên, nhưng cách hỗ trợ và lập lịch có thể khác nhau giữa client, server và proxy. Không nên dựa vào thứ tự stream ID để suy ra thứ tự xử lý hoặc thời điểm response sẽ hoàn tất.

## 3. So sánh HTTP/1.1 và HTTP/2

| Khía cạnh | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Biểu diễn trên đường truyền | Start line và header dạng văn bản; body là dữ liệu nội dung | Frame nhị phân |
| Kết nối | Có thể tái sử dụng bằng persistent connection | Nhiều stream chia sẻ một connection |
| Nhiều request đồng thời trên một connection | Không có multiplexing; pipelining bị ràng buộc thứ tự response | Các stream có thể truyền frame xen kẽ |
| Thứ tự response | Pipelining yêu cầu response theo thứ tự request | Các stream độc lập ở tầng HTTP; thứ tự được giữ trong từng stream |
| Header | Gửi theo định dạng header HTTP/1.1 | HPACK nén header |
| Điều khiển luồng | Không có flow control theo stream của HTTP/2 | Có flow control theo stream và connection |
| Head-of-line blocking | Có thể xảy ra do xếp hàng request/response trên một connection | Giảm HOL ở tầng HTTP; vẫn chịu HOL của TCP |
| Ngữ nghĩa HTTP | Method, status, header, body | Giữ ngữ nghĩa HTTP, thay đổi framing và truyền tải |

HTTP/2 không làm HTTP/1.1 trở nên vô dụng. Hai phiên bản có thể cùng tồn tại trong hệ thống: client thương lượng giao thức với điểm kết thúc kết nối, còn proxy hoặc load balancer có thể dùng một phiên bản khác ở chặng kết nối tiếp theo.

## 4. Phân biệt hai dạng head-of-line blocking

Multiplexing giải quyết một vấn đề quan trọng của HTTP/1.1, nhưng cần phân biệt hai tầng:

1. **HOL ở tầng HTTP:** request/response bị xếp hàng do cách HTTP/1.1 xử lý nhiều message trên một connection, đặc biệt khi dùng pipelining và response phải theo thứ tự. HTTP/2 cho phép frame của nhiều stream xen kẽ nên giảm vấn đề này.
2. **HOL ở tầng truyền tải TCP:** TCP cung cấp một luồng byte có thứ tự. Nếu một segment TCP bị mất, dữ liệu phía sau segment đó chưa thể được chuyển lên HTTP/2 cho đến khi TCP khôi phục phần bị thiếu. Vì mọi stream HTTP/2 cùng đi qua một connection TCP, mất gói có thể tạm thời làm chậm tất cả stream trên connection đó.

HTTP/3 dùng QUIC trên UDP và có luồng truyền tải độc lập ở cấp QUIC stream, nhờ đó mất gói trên một stream không nhất thiết chặn việc giao dữ liệu của các stream khác. HTTP/3 là một giao thức khác; không nên coi nó chỉ là một tùy chọn framing của HTTP/2.

## 5. HTTP/2 trong Apache Tomcat

### 5.1. Ảnh hưởng tới ứng dụng Servlet

Tomcat nhận kết nối qua connector, giải mã giao thức và chuyển request vào pipeline xử lý của container. Khi HTTP/2 được bật, Tomcat xử lý framing và stream HTTP/2 trước khi request được đưa tới ứng dụng web. Ứng dụng vẫn làm việc với các API Servlet như `HttpServletRequest`, `HttpServletResponse`, filter, listener và session.

Điều đó có nghĩa là:

- `request.getMethod()`, URI, header và body vẫn thể hiện ngữ nghĩa request của ứng dụng.
- Cookie và `HttpSession` vẫn được sử dụng theo cách thông thường; HTTP/2 không tự thay đổi mô hình session.
- Một trình duyệt có thể gửi nhiều request đồng thời trên một connection, nhưng mỗi request vẫn tiêu thụ tài nguyên xử lý, bộ nhớ và có thể cả worker thread tùy cấu hình, phiên bản và đường đi xử lý của Tomcat.
- Cần đánh giá giới hạn đồng thời, timeout, kích thước header, kích thước request và năng lực ứng dụng khi bật HTTP/2.

### 5.2. Ví dụ cấu hình connector HTTPS

Một connector HTTPS của Tomcat có thể khai báo `Http2Protocol` như sau. Đây là ví dụ minh họa; thay cổng, đường dẫn keystore, mật khẩu và chứng thư bằng cấu hình của môi trường triển khai:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    SSLEnabled="true">

    <UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol" />

    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="conf/server-keystore.p12"
            certificateKeystorePassword="change-this-password"
            certificateKeystoreType="PKCS12" />
    </SSLHostConfig>
</Connector>
```

Để client trình duyệt sử dụng HTTP/2 qua HTTPS, điểm kết thúc TLS phải hỗ trợ ALPN và quảng bá giao thức `h2`. Khả năng ALPN phụ thuộc phiên bản Tomcat, Java runtime và TLS implementation đang dùng. Hãy đối chiếu tài liệu đúng phiên bản Tomcat và Java của hệ thống trước khi áp dụng cấu hình; không sao chép nguyên ví dụ keystore thử nghiệm vào production.

HTTP/2 cũng có thể được triển khai ở reverse proxy thay vì trực tiếp tại Tomcat. Ví dụ, trình duyệt kết nối HTTP/2 tới Nginx hoặc load balancer, còn proxy chuyển tiếp request tới Tomcat bằng HTTP/1.1. Trong trường hợp đó, trình duyệt vẫn nhìn thấy HTTP/2 nhưng connector phía Tomcat có thể chỉ nhận HTTP/1.1. Khi điều tra sự cố, cần xác định giao thức trên từng chặng thay vì suy ra giao thức backend từ giao thức trình duyệt.

## 6. Kiểm tra giao thức đang được sử dụng

### 6.1. Dùng curl

Kiểm tra phiên bản HTTP thực tế mà curl sử dụng:

```bash
curl -sS -o /dev/null -w 'HTTP version: %{http_version}\n' https://example.com/
```

Ép thử HTTP/1.1:

```bash
curl -v --http1.1 https://example.com/
```

Yêu cầu HTTP/2:

```bash
curl -v --http2 https://example.com/
```

Tùy bản build, curl cần được biên dịch với thư viện hỗ trợ HTTP/2. Nếu curl không hỗ trợ HTTP/2, lệnh có thể báo lỗi hoặc không thực hiện được phép thử như mong muốn. Trong output verbose, chú ý kết quả thương lượng ALPN và dòng mô tả phiên bản HTTP được sử dụng.

### 6.2. Kiểm tra bằng trình duyệt

Trong Chrome hoặc Edge, mở Developer Tools, vào tab Network và bật cột Protocol. Giá trị thường hiển thị `h2` cho HTTP/2 và `http/1.1` cho HTTP/1.1. Nếu có service worker, cache hoặc proxy, hãy kiểm tra request thực tế và đường đi mạng trước khi kết luận server gốc đang dùng phiên bản nào.

### 6.3. Đọc kết quả theo từng chặng

Khi xác minh một hệ thống Tomcat, hãy trả lời lần lượt:

1. Client đã thương lượng `h2` với điểm kết thúc TLS chưa?
2. TLS được kết thúc tại Tomcat hay tại reverse proxy/load balancer?
3. Connector Tomcat đang nhận HTTP/2 hay HTTP/1.1?
4. Có proxy nào chuyển đổi giao thức giữa frontend và backend không?
5. Cấu hình giới hạn stream, timeout và tài nguyên có phù hợp với tải thực tế không?

Một kết nối HTTPS thành công chỉ chứng minh TLS hoạt động; nó không chứng minh HTTP/2 đã được thương lượng. Tương tự, cấu hình `Http2Protocol` trong Tomcat không chứng minh client đang sử dụng HTTP/2 nếu ALPN hoặc cấu hình proxy chưa đúng.

## 7. Lưu ý vận hành và xử lý sự cố

**Client vẫn dùng HTTP/1.1:** kiểm tra khả năng hỗ trợ HTTP/2 của client, ALPN trên TLS endpoint và cấu hình reverse proxy. Kiểm tra cả log khởi động Tomcat để phát hiện connector hoặc HTTP/2 protocol handler không được khởi tạo.

**Frontend dùng HTTP/2 nhưng backend không dùng:** xác định nơi kết thúc TLS và giao thức proxy dùng để kết nối tới Tomcat. Đây có thể là thiết kế bình thường; chỉ cần đảm bảo timeout, header và giới hạn kết nối phù hợp trên từng chặng.

**Thông lượng không tăng như kỳ vọng:** multiplexing giảm chi phí xếp hàng và số kết nối, nhưng không loại bỏ thời gian xử lý trong Servlet, truy vấn cơ sở dữ liệu, gọi dịch vụ phụ thuộc hoặc nghẽn CPU. Đo độ trễ theo từng request, mức sử dụng CPU, bộ nhớ, thread, connection pool và thời gian chờ I/O trước khi thay đổi giới hạn.

**Request bị reset hoặc chậm khi tải cao:** kiểm tra `SETTINGS_MAX_CONCURRENT_STREAMS`, flow control, timeout, giới hạn header và cấu hình tương ứng trên proxy. Đừng tăng giới hạn đồng thời một cách tùy tiện; nhiều stream hơn có thể làm tăng áp lực lên heap, thread pool, database pool và dịch vụ downstream.

**Header không hợp lệ qua proxy:** HTTP/2 không cho phép một số header mang ý nghĩa kết nối riêng của HTTP/1.x như `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding` và `Upgrade` trong message HTTP/2. `TE` chỉ được dùng với giá trị `trailers`. Proxy phải chuyển đổi header đúng quy tắc khi chuyển giữa HTTP/2 và HTTP/1.1.

Khi đo hiệu năng, hãy so sánh cùng endpoint, cùng dữ liệu, cùng điều kiện cache và tải đồng thời. Theo dõi cả độ trễ p50/p95/p99, thông lượng, lỗi, số kết nối và tài nguyên server. Một phép đo chỉ dựa trên thời gian tải một file nhỏ không đủ để kết luận HTTP/2 luôn nhanh hơn HTTP/1.1 trong mọi workload.

## 8. Khi nào nên dùng HTTP/1.1 hoặc HTTP/2?

HTTP/2 phù hợp khi client và hạ tầng đều hỗ trợ, đặc biệt với trang có nhiều tài nguyên và request tới cùng origin. Nó giảm nhu cầu mở nhiều kết nối và cho phép các response tiến triển xen kẽ. Với ứng dụng mới hoặc hệ thống có thể cấu hình TLS/ALPN đầy đủ, nên đánh giá HTTP/2 ở frontend và kiểm thử dưới tải gần với production.

HTTP/1.1 vẫn cần thiết để tương thích với client cũ, proxy cũ hoặc hệ thống nội bộ chưa hỗ trợ HTTP/2. Trong thực tế, một dịch vụ có thể phục vụ đồng thời cả hai phiên bản; client và server chọn giao thức theo khả năng thương lượng trên mỗi kết nối.

Hãy nhớ ba điểm cốt lõi: HTTP/1.1 có persistent connection nhưng không có multiplexing chuẩn như HTTP/2; HTTP/2 ghép nhiều stream bằng cách xen kẽ frame trên một connection; và khi HTTP/2 chạy trên TCP, mất gói vẫn có thể ảnh hưởng tới mọi stream cùng connection. Hiểu rõ ba điểm này giúp cấu hình Tomcat, reverse proxy và công cụ giám sát đúng với đường đi request thực tế.
