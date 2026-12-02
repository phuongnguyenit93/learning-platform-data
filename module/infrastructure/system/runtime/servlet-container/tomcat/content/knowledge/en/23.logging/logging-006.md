# Ghi thời gian xử lý, trạng thái HTTP và thông tin định tuyến

Khi vận hành Apache Tomcat, một yêu cầu quan trọng là trả lời được ba câu hỏi từ mỗi HTTP request: **request mất bao lâu**, **server trả mã trạng thái nào**, và **request thực sự đi qua địa chỉ, cổng, ứng dụng và tuyến xử lý nào**. Những thông tin này giúp phân tích lỗi 4xx/5xx, độ trễ p95/p99, cân bằng tải, lỗi reverse proxy, điều hướng sai host và các đợt tăng tải bất thường.

Tomcat có cơ chế **AccessLogValve** để ghi một bản ghi cho HTTP request theo mẫu tùy chỉnh. Access log khác với JULI container log hoặc log của ứng dụng: nó tập trung vào thông tin ở ranh giới HTTP như method, URL path, status, thời gian xử lý, địa chỉ remote, hostname và connection state. Với môi trường sau load balancer, dữ liệu định tuyến phải được diễn giải cùng **RemoteIpValve và ranh giới tin cậy của forwarded headers**.

Bài học giải thích cách chọn pattern chính xác, phân biệt thời gian xử lý với thời gian commit response, ghi HTTP status đúng nghĩa, cấu hình host/port/client IP, bổ sung request ID và route template, tránh rò rỉ token, thu thập JSON access log, kiểm thử bằng curl và xây dựng dashboard/alert production. Ví dụ bám sát Apache Tomcat 11.0.29 và Jakarta Servlet 6.1; nếu đang vận hành phiên bản khác phải đối chiếu tài liệu của chính phiên bản đó.

## 1. Access log đứng ở đâu trong chuỗi xử lý?

### 1.1. Luồng request qua hạ tầng

~~~text
Browser / API client
       |
       v
CDN / WAF / Load balancer
       |
       v
Reverse proxy (TLS termination có thể ở đây)
       |
       v
Tomcat Connector: HTTP/1.1 hoặc HTTP/2
       |
       v
Engine -> Host -> Context -> Filter -> Servlet / Framework
       |
       v
Response -> Connector -> Proxy -> Client
       |
       +-- Tomcat AccessLogValve ghi metadata của request
~~~

Thời gian được AccessLogValve ghi phản ánh **thời gian xử lý mà Tomcat đo được**, không phải toàn bộ thời gian từ lúc browser bắt đầu DNS, kết nối TCP/TLS, chờ ở CDN cho tới lúc browser render giao diện.

AccessLogValve được cài vào pipeline Catalina ở mức `Engine`, `Host` hoặc `Context`. Valve gắn ở container nào ghi các request đi qua container đó. Cùng request có thể được ghi nhiều lần nếu đặt nhiều AccessLogValve ở các mức lồng nhau mà không có thiết kế rõ ràng.

### 1.2. Các nguồn quan sát khác nhau

| Nguồn dữ liệu | Có gì? | Không thể tự biết gì? |
|---|---|---|
| Tomcat AccessLogValve | Method, path, HTTP status, processing duration, remote IP, virtual host, request attributes đã chọn | Toàn bộ thời gian ở browser/CDN, thời gian nghiệp vụ của mọi sub-operation |
| JULI container log | Startup, deploy, connector/realm/servlet exceptions | Không mặc định có một dòng theo từng request kèm latency |
| Log ứng dụng | Business event, exception, trace ID, kết quả thao tác | Không tự phản ánh mọi request bị từ chối trước khi tới ứng dụng |
| Reverse proxy/LB log | Edge client, upstream, retry, proxy-generated 502/504, TLS ở edge | Không tự đo chính xác thời gian trong từng servlet/service |
| Distributed tracing | Các spans và dependency durations nếu được instrument | Chưa chắc đầy đủ nếu sampling hoặc thiếu trace context |
| Metrics | Request rate, error rate, p95/p99, queue size | Chưa có thông tin đủ để debug một request riêng |

Một hệ thống quan sát tốt kết hợp các nguồn theo **request ID/trace ID đã kiểm soát**, thay vì dùng một file access log như nguồn sự thật duy nhất.

### 1.3. Một số request bị từ chối trước Context

Tomcat có thể xử lý một số redirect hoặc request sai cú pháp **trước khi xác định chính xác Context**. Tài liệu Valve của Tomcat 11 cho biết AccessLog implementation sẽ được tìm theo đường fallback thích hợp ở Engine, default Host và default Context khi chưa xác định được app.

Do đó, nếu chỉ bật access log trong một `Context`, bạn có thể không thấy mọi request malformed hay một số trường hợp routing lỗi. Để điều tra lỗi toàn server, cần hiểu vị trí Valve và log của tầng proxy/Connector.

## 2. Cấu hình AccessLogValve tối thiểu

### 2.1. Khai báo trong server.xml

Một ví dụ đặt AccessLogValve bên trong `<Host>` đang có của `$CATALINA_BASE/conf/server.xml`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="http-access."
       suffix=".log"
       encoding="UTF-8"
       rotatable="true"
       maxDays="14"
       buffered="true"
       pattern="%a %t &quot;%m %U %H&quot; %s %b %{ms}T" />
~~~

Ý nghĩa chính:

- `className` xác định implementation mặc định của AccessLogValve.
- `directory="logs"` nằm tương đối dưới `CATALINA_BASE`, không phải luôn dưới `CATALINA_HOME`.
- `prefix`, `suffix` và `fileDateFormat` quyết định tên file.
- `rotatable="true"` cho phép xoay file theo lịch.
- `maxDays="14"` yêu cầu giữ rotated files tối đa khoảng 14 ngày; đây chỉ là policy minh họa.
- `buffered="true"` giảm số lần ghi nhỏ ra disk; bản ghi có thể chưa xuất hiện ngay khi request kết thúc.
- `pattern` quyết định các trường xuất hiện trong mỗi dòng.

Đây là **đoạn Valve**, không phải `server.xml` hoàn chỉnh. Không thay toàn bộ cấu hình Connector, Engine và Host chỉ bằng snippet này.

### 2.2. Ví dụ đầu ra

Với giả định client `203.0.113.18` gọi đường dẫn `/shop/orders/42`, dòng log minh họa:

~~~text
203.0.113.18 [28/Nov/2026:19:30:00 +0700] "GET /shop/orders/42 HTTP/1.1" 200 624 24
~~~

Trong ví dụ, con số cuối `24` là thời gian xử lý **milliseconds** do `%{ms}T` tạo ra. Các số, thời gian và địa chỉ chỉ mang tính minh họa.

### 2.3. AccessLogValve khác JULI

AccessLogValve tự thực hiện cơ chế ghi log truy cập nhằm xử lý số lượng request lớn với chi phí thấp. Nó **không đơn giản là một JULI handler**.

Chỉnh `conf/logging.properties` để đặt mức JULI `FINE`/`INFO` không tự thay đổi pattern, rotation hoặc độ chính xác của AccessLogValve. Ngược lại, `maxDays` của AccessLogValve không quản lý `catalina.out` hay log của Logback/Log4j trong WAR.

## 3. Các pattern cho thời gian xử lý

### 3.1. Phân biệt đơn vị

| Pattern | Đơn vị / ngữ nghĩa | Khi nào dùng? |
|---|---|---|
| `%D` | Tổng thời gian xử lý request, **microseconds** | Muốn phân tích độ trễ ở mức µs |
| `%T` | Tổng thời gian xử lý, **seconds** | Format kiểu Apache truyền thống, ít chi tiết hơn |
| `%{ns}T` | Nanoseconds | Khi cần đơn vị nhỏ, cân nhắc độ chính xác đo thực tế |
| `%{us}T` | Microseconds, tương đương `%D` | Thích đặt tên unit tường minh |
| `%{ms}T` | Milliseconds | Phù hợp log vận hành và dashboard |
| `%{fracsec}T` | Fractional seconds | Khi cần giây có phần thập phân |
| `%{s}T` | Whole seconds, tương đương `%T` | Log ít chi tiết |
| `%F` | Thời gian tới lúc **commit response**, milliseconds | Phân biệt giai đoạn trước commit và phần xử lý còn lại |

Theo tài liệu Tomcat 11, `%D` **không phải milliseconds**. Việc ghi nhận sai đơn vị sẽ làm ngưỡng cảnh báo và biểu đồ latency sai theo hệ số 1000.

### 3.2. Tổng thời gian và thời gian đến commit

Giả sử log chứa:

~~~text
total_ms=245 commit_ms=68 status=200 method=GET path=/api/report
~~~

Cách đọc:

- Tomcat đo request processing duration khoảng 245 ms.
- Response được **commit** sau khoảng 68 ms.
- Phần còn lại có thể liên quan xử lý/ghi response sau commit hoặc các giai đoạn khác tùy implementation.

**Commit response không phải lúc browser chắc chắn nhận byte đầu tiên.** `%F` phản ánh thời điểm Tomcat commit response ở phía server; nó không phải đo TTFB từ góc nhìn Internet client. Không thể suy ra chính xác network egress từ phép trừ `total_ms - commit_ms`.

### 3.3. Đo theo request hoàn tất, không theo business transaction

Một request trả 202 sau khi enqueue job có thể có latency nhỏ dù job mất 30 giây. Một request gọi downstream qua HTTP có thể phản ánh một phần thời gian chờ downstream nhưng không cho bạn biết chính xác dependency nào chậm.

Với WebSocket, access log thường ghi opening handshake, **không tạo một dòng HTTP access log cho mỗi WebSocket message**. Với streaming hoặc Servlet async, thời lượng được phản ánh theo cách request lifecycle được hoàn tất, không giống request JSON ngắn.

### 3.4. Hiệu chỉnh đơn vị khi phân tích

Nếu một dòng có `%D=245000`:

~~~text
duration_microseconds = 245000
duration_milliseconds = 245000 / 1000 = 245 ms
duration_seconds      = 245000 / 1000000 = 0.245 s
~~~

Khi xây pipeline thống kê, tốt nhất lưu một field số `duration_ms` hoặc `duration_us` với unit rõ ràng. Không trộn các giá trị `%D` và `%{ms}T` vào cùng một cột không có đơn vị.

## 4. Ghi thời điểm bắt đầu, kết thúc và múi giờ

### 4.1. Timestamp thông thường

`%t` tạo timestamp theo Common Log Format:

~~~text
[28/Nov/2026:19:30:00 +0700]
~~~

Nếu muốn format để dễ parse bằng pipeline, Tomcat hỗ trợ `%{xxx}t` với `SimpleDateFormat` hoặc các extension đặc biệt.

### 4.2. begin và end

Một điểm rất hữu ích của Tomcat là cho phép ghi **timestamp ở đầu và cuối request**:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="timed-access."
       suffix=".log"
       pattern="start_ms=%{begin:msec}t end_ms=%{end:msec}t duration_ms=%{ms}T status=%s method=%m path=%U" />
~~~

`begin:msec` và `end:msec` tạo epoch milliseconds ở thời điểm tương ứng. Khi dùng `%{xxx}t` có format `SimpleDateFormat`, có thể ghi múi giờ nhưng cần thống nhất timezone và formatter giữa các node.

Các `msec`, `sec` và `msec_frac` là extension dành riêng của Tomcat; chúng không được trộn với chuỗi `SimpleDateFormat` trong **cùng một token**.

### 4.3. begin/end khác duration khi clock thay đổi

Tính `end_ms - start_ms` chỉ là phép kiểm tra phụ; không nên thay mặc định duration mà Tomcat đo bằng clock phù hợp. Đồng hồ wall-clock có thể chịu ảnh hưởng đồng bộ thời gian/NTP hoặc đổi cấu hình timezone; timer dùng để đo khoảng thời gian có semantics khác.

Với request chậm, ghi cả start, end và duration giúp đặt đúng sự kiện trong timeline incident. Khi tổng hợp giữa các node, cần đồng bộ NTP/time source và gắn source node/instance qua pipeline đáng tin cậy.

### 4.4. Timestamp của log không phải lúc client thấy response

Khi có reverse proxy, CDN, mobile network hoặc response body streaming, một request có thể kết thúc ở Tomcat trước thời điểm client tải xong nội dung. Nếu cần thời gian end-user, kết hợp **RUM/client timings** hoặc edge metrics thay vì coi timestamp access log là toàn bộ trải nghiệm.

## 5. Ghi HTTP status và ý nghĩa vận hành

### 5.1. %s là mã HTTP response

`%s` ghi HTTP status code của response được xử lý tại Tomcat:

~~~text
GET /api/items       -> 200
POST /api/orders     -> 201
POST /api/tasks      -> 202
GET /not-found       -> 404
GET /restricted      -> 403
GET /api/failure     -> 500
~~~

Bản ghi có `status=500` nói kết quả HTTP là 500, **không chứng minh chính xác ngoại lệ nào xảy ra**. Phải xem log ứng dụng, trace và log container liên quan.

### 5.2. Nhóm trạng thái thường dùng

| Nhóm | Mô tả | Câu hỏi nên hỏi |
|---|---|---|
| 1xx | Thông tin tạm | Có handshake/protocol đặc biệt? |
| 2xx | Request được chấp nhận/thành công theo semantics HTTP | 200, 201 hay 202 có ý nghĩa gì ở API này? |
| 3xx | Redirect | Redirect có sai host, port, scheme hoặc loop? |
| 4xx | Client error/chính sách | 400 malformed, 401 auth, 403 quyền, 404 mapping, 429 rate limit? |
| 5xx | Server xử lý thất bại | 500 do code, 503 do overload, lỗi dependency? |

`429` có thể xuất phát từ WAF/proxy **trước khi vào Tomcat**. Tương tự, edge proxy có thể tự sinh `502/504` khi không kết nối được backend; những request đó **không nhất thiết có access log trong Tomcat**.

### 5.3. Status cần gắn với route/method

Một tỷ lệ lỗi 404 cao trên `/favicon.ico` có mức ưu tiên khác 404 ở `/api/orders/{id}`. Tỷ lệ 500 trên một route cũng có thể bị che khuất bởi tổng request lớn của health endpoint.

Khi thống kê:

- Gắn status với method, route template, tenant/service (nếu chính sách cho phép) và instance.
- Tính tỷ lệ lỗi theo **số request phù hợp**, không chỉ tổng lỗi tuyệt đối.
- Theo dõi xu hướng 4xx/5xx và latency theo route.
- Tránh dashboard trộn lẫn liveness probes, static assets và API trọng yếu nếu không tách nhóm.

### 5.4. Status kết thúc và connection state

`%X` cho biết connection state lúc response hoàn tất:

| Giá trị | Ý nghĩa |
|---|---|
| `X` | Connection bị abort trước khi response hoàn tất |
| `+` | Connection có thể tiếp tục keep-alive |
| `-` | Connection sẽ đóng |

`%X` bổ sung ngữ cảnh khi client disconnect hoặc response chưa hoàn tất, nhưng không tự xác định nguyên nhân network/client/proxy. Dùng cùng `status`, duration, bytes và exception/edge logs.

### 5.5. Bytes và sendfile

`%b` ghi response bytes **không tính HTTP headers** và dùng `-` khi bằng 0; `%B` cũng là bytes body nhưng định dạng zero khác. Khi Tomcat dùng `sendfile`, việc ghi file thực tế diễn ra bất đồng bộ ở thread khác và Valve có thể chỉ biết số byte được chuyển cho sendfile thread, **không phải chính xác số byte client đã nhận**.

Không lấy `%b` làm số byte đã được người dùng tải xuống một cách tuyệt đối. Với yêu cầu network billing/bandwidth, dùng metric ở tầng tương ứng.

## 6. Ghi thông tin định tuyến: method, path, host và port

### 6.1. Pattern thường dùng

| Token | Dữ liệu |
|---|---|
| `%m` | Method: GET, POST, PUT... |
| `%U` | URL **path** được request, không gồm query string |
| `%q` | Query string, có thể chứa bí mật |
| `%r` | Request line; có thể bao gồm query string |
| `%H` | Request protocol, ví dụ HTTP/1.1 |
| `%v` | Local server name theo góc nhìn Tomcat |
| `%p` | Local port mà Tomcat dùng để nhận request theo API |
| `%A` | Địa chỉ IP local của server |
| `%a` | Remote client IP theo ngữ cảnh request |
| `%{peer}a` | Địa chỉ peer TCP của kết nối tới Tomcat |
| `%h` | Remote host name, có thể chỉ là IP nếu không lookup |
| `%u` | Username đã được xác thực, hoặc dấu `-` |

### 6.2. %U là URL path, không phải tên controller/action

Ví dụ:

~~~text
GET /shop/api/orders/42
GET /shop/api/orders/43
GET /shop/api/orders/44
~~~

`%U` sẽ ghi **ba path khác nhau**. Đối với dashboard theo route, thường muốn cùng một nhãn:

~~~text
GET /api/orders/{orderId}
~~~

AccessLogValve không tự biết template của Spring MVC/JAX-RS/business router. Phải để framework hoặc instrumentation chuẩn hóa template và cung cấp nó dưới dạng một **request attribute** hoặc tracing span attribute.

### 6.3. Không log query string nếu không cần

`%r` và `%q` có thể ghi:

~~~http
GET /password/reset?token=NOT_A_REAL_SECRET HTTP/1.1
~~~

Khi cần routing analytics, thông thường `%m` + `%U` + route template là đủ. Token không nên được đưa trong URL ngay từ thiết kế; pattern chỉ ghi path giúp giảm rủi ro nhưng **không che bí mật nằm trong path segment**.

### 6.4. %v và %p không tự nói tên public host

Tomcat sau proxy có thể nhận:

~~~text
Client -> https://api.example.test:443 -> proxy -> http://10.10.0.20:8080
~~~

Nếu cấu hình chưa chuẩn, `%v` và `%p` có thể phản ánh hostname/port mà **Tomcat nhìn thấy**, không phải hostname/port người dùng đã truy cập ở edge. Các giá trị cũng có thể chịu ảnh hưởng của Host header, Connector proxy settings hoặc RemoteIpValve.

Cần xác định đích bạn muốn đo: local backend endpoint, virtual host, **hay** public hostname. Không gộp các định nghĩa đó vào một field tên chung `host` không có chú thích.

### 6.5. Không tin nguyên raw Host header làm route label

`%{Host}i` ghi HTTP Host header do request gửi, có thể bị giả mạo hoặc bị proxy forward sai. Nó có thể tạo giá trị cardinality lớn hoặc đưa dữ liệu không mong muốn vào analytics.

Nếu thật sự cần audit Host header, phải có ingress validation, giới hạn ký tự, bảo vệ log và tách field `request_host_raw` khỏi tên virtual host đã chuẩn hóa. Không dùng giá trị raw để cấp quyền hoặc phân phối tenant nếu không có kiểm tra whitelist.

## 7. Cấu hình pattern có đơn vị rõ và an toàn dữ liệu

### 7.1. AccessLogValve cho production

Ví dụ cài trong đúng `Host` của Tomcat:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="http-traffic."
       suffix=".log"
       encoding="UTF-8"
       rotatable="true"
       maxDays="14"
       buffered="true"
       pattern="start_ms=%{begin:msec}t end_ms=%{end:msec}t client=%a peer=%{peer}a host=%v port=%p method=%m path=%U protocol=%H status=%s duration_ms=%{ms}T commit_ms=%F bytes=%B conn=%X" />
~~~

Pattern có literal labels cố định giúp người học đọc dễ, nhưng với log collector cần kiểm chứng parser khi trường giá trị chứa dấu cách/escape. Nếu cần structured ingestion ở quy mô lớn, cân nhắc `JsonAccessLogValve` ở phần tiếp theo.

### 7.2. Một dòng minh họa

~~~text
start_ms=1795875000000 end_ms=1795875000245 client=203.0.113.18 peer=10.10.0.10 host=api.example.test port=8080 method=GET path=/shop/api/orders/42 protocol=HTTP/1.1 status=200 duration_ms=245 commit_ms=68 bytes=624 conn=+
~~~

Đây là **dữ liệu giả lập**, không phải kết quả đo máy thật. Nếu client đã đi qua proxy, muốn `client` là IP gốc, Tomcat cần cấu hình trust boundary và `requestAttributesEnabled` phù hợp (phần 9).

### 7.3. Một số giá trị có thể thiếu

Request bị reject rất sớm có thể chưa có user, Context hoặc route metadata. Trường custom request attribute có thể không tồn tại. Không mặc định mọi dòng sẽ có đầy đủ `route.template` hoặc trace ID.

Parser cần chấp nhận missing values và phân biệt "không có dữ liệu" với "giá trị lỗi". Không gán default một route không xác định thành `/` rồi vô tình nhóm tất cả request vào homepage.

### 7.4. Cân đối chi phí

Pattern quá dài, nhiều headers và attributes có thể tăng dung lượng, chi phí I/O, rủi ro privacy và kích thước pipeline ingest. Nên chọn những field phục vụ rõ một câu hỏi vận hành, hạn chế username/session IDs/IP theo chính sách và tránh ghi mọi HTTP header chỉ vì có thể.

## 8. JSON Access Log Valve cho phân tích có cấu trúc

### 8.1. JsonAccessLogValve là gì?

Tomcat 11 cung cấp `org.apache.catalina.valves.JsonAccessLogValve`. Nó kế thừa cơ chế ghi file của AccessLogValve nhưng xuất JSON object theo RFC 8259 thay vì dòng văn bản truyền thống.

Ví dụ:

~~~xml
<Valve className="org.apache.catalina.valves.JsonAccessLogValve"
       directory="logs"
       prefix="http-json."
       suffix=".json"
       rotatable="true"
       maxDays="14"
       encoding="UTF-8"
       pattern="%a %m %U %H %s %D %F %v %p %X" />
~~~

Đoạn này là một lựa chọn **thay thế** cho AccessLogValve văn bản, không nhất thiết phải dùng đồng thời cả hai. Nếu đặt cả hai, Tomcat có thể ghi hai bản cho mỗi request; chỉ làm vậy khi có lý do và ngân sách log rõ ràng.

### 8.2. JSON mapping có tên field riêng

Theo tài liệu Tomcat 11:

| Pattern | JSON property |
|---|---|
| `%a` | `remoteAddr` |
| `%m` | `method` |
| `%U` | `path` |
| `%s` | `statusCode` |
| `%D` | `elapsedTime` (giữ đơn vị microseconds của `%D`) |
| `%F` | `firstByteTime` (tên field của implementation; semantics là time-to-commit) |
| `%v` | `localServerName` |
| `%p` | `port` |
| `%H` | `protocol` |
| `%X` | `connectionStatus` |

Với JSON output, các literal text giữa các pattern codes **bị bỏ qua**, và một số pattern có subkey sinh tên field khác với text mode. Không dựa vào tiền tố kiểu `status=` để tạo JSON key mới.

### 8.3. Route và trace ID trong JSON

`%{route.template}r` và `%{trace.id}r` có thể lấy ServletRequest attributes để đưa vào object lồng `requestAttributes` theo JsonAccessLogValve. Nên kiểm tra dữ liệu mẫu thực tế của Tomcat version đang sử dụng trước khi cấu hình parser/dashboard.

Nếu cần schema JSON chính xác theo đặc tả nội bộ, bạn có thể transform tại collector từ tên field Tomcat sang tên chuẩn như `http.response.status_code` hoặc `http.server.request.duration`; ghi rõ đơn vị trong schema.

### 8.4. Không giả định JSON tự làm dữ liệu đáng tin

JSON giúp chuẩn hóa escaping và parsing, nhưng không tự xác thực raw Host, Forwarded headers hay request attributes do ứng dụng đặt. Với những field client có thể ảnh hưởng, phải áp dụng validation, source trust, retention và limit cardinality.

## 9. RemoteIpValve và địa chỉ client sau proxy

### 9.1. Tại sao log IP có thể sai?

Một request đi qua reverse proxy:

~~~text
Client public IP: 203.0.113.18
      |
      v
Reverse proxy: 10.10.0.10
      |
      v
Tomcat: 10.10.0.20:8080
~~~

Theo socket TCP trực tiếp, Tomcat nhìn thấy peer `10.10.0.10`. Nếu muốn log IP của client thật, proxy phải chuyển metadata đáng tin, Tomcat phải cấu hình `RemoteIpValve`, và AccessLogValve phải được thiết lập để lấy thông tin đó.

### 9.2. RemoteIpValve xử lý forwarded headers

`org.apache.catalina.valves.RemoteIpValve` hỗ trợ diễn giải các header như:

- `X-Forwarded-For`: chuỗi IP đã đi qua các proxy.
- `X-Forwarded-Proto`: thông tin scheme gốc (HTTPS/HTTP).
- Các header host/port nếu hạ tầng thực sự dùng và đã cấu hình đầy đủ.

Tomcat kiểm tra các proxy theo `internalProxies` và `trustedProxies`; không mặc định tin mọi IP có trong header. Bên ngoài trust boundary, một client có thể tự gửi header tùy ý.

### 9.3. Cấu hình Engine-level

Ví dụ đặt RemoteIpValve trong `Engine`, còn AccessLogValve đặt ở `Host`:

~~~xml
<Engine name="Catalina" defaultHost="localhost">

    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           internalProxies="10.10.0.10/32,10.10.0.11/32"
           requestAttributesEnabled="true" />

    <Host name="localhost" appBase="webapps">
        <Valve className="org.apache.catalina.valves.AccessLogValve"
               directory="logs"
               prefix="http-proxy."
               suffix=".log"
               requestAttributesEnabled="true"
               pattern="client=%a peer=%{peer}a host=%v port=%p method=%m path=%U status=%s duration_ms=%{ms}T" />
    </Host>
</Engine>
~~~

Đây là một **sơ đồ cấu hình rút gọn**: không thay toàn bộ Engine/Host thật và không dùng hai địa chỉ ví dụ làm danh sách proxy production. Phải thay `internalProxies` bằng CIDR của **đúng các proxy do bạn quản lý**.

### 9.4. Vì sao cần requestAttributesEnabled ở AccessLogValve?

Điểm dễ bỏ sót nhất:

- `RemoteIpValve.requestAttributesEnabled` mặc định là `true`: nó ghi các giá trị remote address/host/protocol/port đã diễn giải vào request attributes dành cho access logging.
- `AccessLogValve.requestAttributesEnabled` mặc định là `false`: Valve không sử dụng các attributes này trừ khi bật rõ.

RemoteIpValve còn khôi phục các request properties gốc sau khi request đi qua Valve, **trước khi access logging xảy ra**. Vì vậy nếu không bật `requestAttributesEnabled="true"` ở AccessLogValve, log vẫn có thể ghi IP peer thay vì client IP ngay cả khi ứng dụng Servlet nhìn thấy `getRemoteAddr()` đã được sửa.

### 9.5. Request attributes liên quan

Tomcat dùng các attributes điển hình:

~~~text
org.apache.catalina.AccessLog.RemoteAddr
org.apache.catalina.AccessLog.RemoteHost
org.apache.catalina.AccessLog.Protocol
org.apache.catalina.AccessLog.ServerPort
org.apache.tomcat.remoteAddr
~~~

Không đặt các attribute này bằng dữ liệu do browser tự gửi để giả mạo IP/protocol. Chúng phải được sinh bởi thành phần ở trust boundary đã xác minh.

### 9.6. Proxy ingress phải loại header không tin cậy

Proxy đầu tiên nhận request từ Internet phải **xóa hoặc ghi đè** các headers forwarding mà nó dùng trước khi chuyển vào vùng tin cậy; ví dụ `X-Forwarded-For`, `X-Forwarded-Proto` và, nếu dùng, `X-Forwarded-Host`/`X-Forwarded-Port`.

Nếu Tomcat Connector vẫn có thể bị truy cập trực tiếp từ Internet, attacker có thể bypass proxy và cố giả mạo metadata. Cần network firewall/security groups chỉ cho proxy được phép gọi backend.

### 9.7. So sánh client và peer

Tomcat 11 hỗ trợ `%{remote}a` và `%{peer}a` để ghi remote/client address và connection peer address. Khi điều tra proxy bypass hoặc trust misconfiguration, lưu **hai field có định nghĩa rõ ràng** giúp xác định request tới Tomcat từ proxy hợp lệ hay từ nguồn ngoài.

Không lấy raw `X-Forwarded-For` làm danh sách IP đã xác minh chỉ bằng cách thêm `%{X-Forwarded-For}i` vào log. Nó có thể chứa chuỗi do client tự tạo và dễ tạo log injection/cardinality bất thường.
## 10. Forwarded scheme, public host và định tuyến nhiều tầng

### 10.1. Một request có nhiều lớp địa chỉ

~~~text
Browser HTTPS:      api.example.test:443
Edge/CDN:           edge.example.test:443
Reverse proxy:      10.10.0.10:443
Tomcat Connector:   10.10.0.20:8080
Tomcat Context:     /shop
Servlet mapping:    /api/orders/*
Business route:     /api/orders/{orderId}
~~~

Các giá trị này **không phải cùng một đại lượng**. Một dòng log chỉ chứa `%v`, `%p` và `%U` có thể chưa nói đủ tầng routing. Khi đưa dữ liệu vào collector nên đặt tên rõ ràng:

| Field chuẩn hóa | Nguồn |
|---|---|
| `public_host_verified` | Metadata đã được proxy xác minh |
| `tomcat_server_name` | `%v` sau cấu hình Connector/RemoteIpValve |
| `tomcat_server_port` | `%p` theo semantics Tomcat |
| `tcp_peer_ip` | `%{peer}a` |
| `client_ip_verified` | `%a` qua RemoteIpValve/trusted proxies |
| `http_path` | `%U` |
| `http_route` | Route template do router ứng dụng cung cấp |
| `context_path` | App lấy từ `HttpServletRequest.getContextPath()` |
| `http_status` | `%s` |

### 10.2. Connector proxyName và proxyPort

Nếu **tất cả request trên Connector** đều có một public endpoint cố định, có thể khai báo metadata proxy:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           proxyName="api.example.test"
           proxyPort="443"
           scheme="https"
           secure="true" />
~~~

`proxyName`/`proxyPort` ảnh hưởng `request.getServerName()`/`getServerPort()`. `scheme`/`secure` mô tả scheme và bảo mật được ứng dụng nhìn thấy. Đây là metadata cho ứng dụng; **không tự bật TLS trên backend Connector**. Chỉ dùng mô hình tĩnh khi backend thật sự nằm sau proxy đáng tin và mọi request dùng cùng public hostname.

Một Connector phục vụ nhiều host có thể cần RemoteIpValve, nhiều virtual Hosts hoặc cơ chế routing khác. Đừng gán cứng một `proxyName` cho toàn bộ request nếu nó không đúng.

### 10.3. Host header và SNI không đồng nghĩa

SNI là hostname ở TLS handshake, còn HTTP Host/`:authority` là thông tin ở HTTP request. Nếu TLS terminate ở proxy, Tomcat có thể không thấy SNI gốc.

Muốn xác định routing sai, kiểm tra theo thứ tự: hostname client, SNI và certificate tại edge, HTTP Host do proxy gửi tới backend, Tomcat Host mapping, Context path, URL rewrite và application router.

`%v` không phải bằng chứng rằng TLS SNI và HTTP Host gốc của browser khớp nhau. `%{Host}i` có thể chứa dữ liệu attacker gửi; chỉ dùng trong audit đã validation và không làm nguồn identity đáng tin.

### 10.4. Status 3xx và lỗi redirect

Tỷ lệ 301/302/307/308 tăng có thể do:

- Tomcat suy luận `http` thay vì public `https`.
- Proxy đang nghe 443 nhưng backend tạo URL với port 8080.
- Context path bị thiếu hoặc thêm slash.
- Application redirect tới hostname nội bộ.
- Proxy path rewrite tạo vòng lặp.
- Cấu hình `RemoteIpValve` hoặc `proxyName` không đồng bộ.

Nếu phải log `Location` response header để chẩn đoán, hãy làm có thời hạn và có redaction: Location có thể chứa query/token/PII. Không mặc định ghi `%{Location}o` vĩnh viễn.

## 11. Ghi route template và request ID

### 11.1. Raw path có cardinality rất cao

~~~text
GET /shop/api/orders/1001
GET /shop/api/orders/1002
GET /shop/api/orders/1003
~~~

`%U` tạo ba path khác nhau, dù các request có thể xử lý bởi cùng một business route:

~~~text
GET /api/orders/{orderId}
~~~

Để thống kê latency p95/p99 theo route và method, cần **route template đã chuẩn hóa**, không dùng raw path chứa ID làm metric label.

### 11.2. Dùng ServletRequest attribute trong AccessLogValve

AccessLogValve hỗ trợ `%{xxx}r` để lấy request attribute tên `xxx`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="http-routes."
       suffix=".log"
       pattern="status=%s duration_ms=%{ms}T method=%m route=%{route.template}r trace=%{trace.id}r" />
~~~

Tomcat **không tự biết route.template**: ứng dụng/framework phải gán attribute này, tốt nhất sau khi hoàn tất routing. Nếu request bị reject trước application hoặc không route được, field có thể thiếu; parser không nên gán bừa nó bằng route mặc định `/`.

### 11.3. Ví dụ Filter tạo correlation ID và lấy Servlet mapping

~~~java
package com.example.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletMapping;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;

@WebFilter("/*")
public class AccessMetadataFilter implements Filter {

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {

        if (request instanceof HttpServletRequest http &&
            response instanceof HttpServletResponse res) {

            String correlationId = UUID.randomUUID().toString();

            http.setAttribute("trace.id", correlationId);
            res.setHeader("X-Request-Id", correlationId);

            HttpServletMapping mapping = http.getHttpServletMapping();
            String route = mapping != null
                    ? mapping.getPattern()
                    : "unmapped";

            if (route == null || route.isBlank()) {
                route = "unmapped";
            }

            http.setAttribute("route.template", route);
            http.setAttribute("route.context", http.getContextPath());
        }

        chain.doFilter(request, response);
    }
}
~~~

Ở đây `trace.id` là **correlation ID do server sinh**, không tự là W3C Trace Context. Nếu hệ thống có OpenTelemetry, nên dùng trace/span ID đã được instrument đúng chuẩn để nối proxy và app traces, không tạo ID mới độc lập ở mỗi tầng.

### 11.4. Servlet mapping chưa chắc là business route

Trong ứng dụng có `@WebServlet("/api/orders/*")`, `getHttpServletMapping().getPattern()` có thể là `/api/orders/*`: hữu ích để nhóm path.

Nhưng với Spring MVC, `DispatcherServlet` có thể map `/` cho mọi controller; khi đó Filter trên sẽ ghi cùng pattern `/` cho nhiều route khác nhau. **Framework router** phải ghi template chi tiết sau khi tìm thấy handler, ví dụ `/api/orders/{orderId}`. Không đoán route business từ chuỗi URL tùy ý.

### 11.5. Async/error dispatch và thiếu metadata

Một request có thể đi qua forward, error dispatch hoặc Servlet async. Attribute ghi từ Filter đầu tiên có thể chưa phản ánh route cuối. Thành phần biết handler cuối phải gán template phù hợp **trước khi AccessLogValve ghi log**.

Request bị từ chối ngay ở Connector có thể không có correlation ID do Filter tạo. Đây là lý do không dùng một request ID ở tầng app để kết luận mọi request edge đã vào ứng dụng.

### 11.6. Không dùng ID tùy ý làm metric label

Không nên đặt các giá trị sau làm metric labels:

- Raw `%U` với nhiều IDs.
- `%q` và query parameters.
- Session/user IDs.
- Request ID hoặc trace ID.
- Raw Host hay Referer.
- Exception message.

Có thể giữ request ID trong log để tìm kiếm một request cụ thể, nhưng histogram/metrics nên nhóm bằng route template, method, status class, service và những field cardinality có giới hạn.

## 12. Kết hợp AccessLogValve với Servlet instrumentation

### 12.1. Một request có nhiều span

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Proxy
    participant T as Tomcat
    participant A as Servlet/App
    participant D as Database
    U->>P: GET /orders/42
    P->>T: HTTP request
    T->>A: Dispatch
    A->>D: Query
    D-->>A: Result
    A-->>T: Response 200
    T-->>P: HTTP response
    P-->>U: HTTP response
    Note over T,A: Access log measures Tomcat request processing
    Note over A,D: Tracing measures dependency spans
~~~

Access log trả lời `status` và `duration` phía Tomcat. Muốn biết chính xác query database, cache, network downstream hay business logic nào chậm, cần thêm application tracing hoặc metrics.

### 12.2. Filter tự đo latency có giới hạn

Một Filter có thể đo khoảng thời gian nó xử lý:

~~~java
long startNs = System.nanoTime();
try {
    chain.doFilter(request, response);
} finally {
    long elapsedNs = System.nanoTime() - startNs;
    // Chỉ đo phần Filter/dispatch thực sự chạy.
}
~~~

**Không mặc định phép đo này bằng duration của AccessLogValve.** Với Servlet async `request.startAsync()`, `chain.doFilter` có thể trả về trong khi response chưa hoàn tất. Nếu cần end-to-end async duration, dùng `AsyncListener` hoặc instrumentation của framework biết đúng điểm hoàn tất.

### 12.3. Nhiều luồng xử lý không làm request ID tự propagate

Một executor, CompletableFuture hoặc reactive framework có thể chuyển việc sang thread khác. `ThreadLocal`/MDC logging context không tự truyền qua mọi thread boundary. Tracing framework hoặc cơ chế explicit context propagation phải được cấu hình, dọn và kiểm thử.

`%I` của AccessLogValve là tên request thread; nó hữu ích để đối chiếu thread dump, nhưng thread pool tái sử dụng thread, vì vậy không phải request ID.

### 12.4. Connection ID cũng khác request ID

Tomcat hỗ trợ `%{c}L` để ghi connection identifier. Một HTTP/1.1 keep-alive connection có thể xử lý nhiều requests; HTTP/2 còn có nhiều streams đồng thời trên một connection.

Dùng request/trace ID cho correlation từng request. Connection ID dùng để điều tra connection reuse, network behavior hoặc proxy routing, không dùng như định danh nghiệp vụ của một request.

## 13. Ghi có điều kiện và lựa chọn cấp Valve

### 13.1. conditionIf và conditionUnless

AccessLogValve có:

- `conditionIf="name"`: ghi nếu ServletRequest attribute `name` khác null.
- `conditionUnless="name"`: ghi nếu attribute `name` bằng null.

Ví dụ:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="conditional."
       suffix=".log"
       conditionUnless="skip.access.log"
       pattern="%m %U %s %{ms}T" />
~~~

Ứng dụng có thể đặt:

~~~java
request.setAttribute("skip.access.log", Boolean.TRUE);
~~~

Nhưng bỏ tất cả health checks có thể che giấu thời điểm health endpoint chuyển sang 500 hoặc latency cao. Chỉ bỏ/sample theo policy có metric/alert thay thế, và cân nhắc logging các health failures.

### 13.2. condition không trực tiếp hiểu status

`conditionUnless` dựa trên **sự tồn tại request attribute**, không hiểu cú pháp điều kiện `status < 400`. Nếu cần tách health success khỏi failure, một Filter phải biết response status cuối và đánh dấu đúng thời điểm; với async và error dispatch, status có thể thay đổi sau khi Filter ban đầu kết thúc.

Không dùng conditional access logging để thay thế các audit logs bắt buộc.

### 13.3. Đặt ở Engine, Host hay Context?

| Vị trí | Lợi ích | Hạn chế |
|---|---|---|
| `Engine` | Nhìn trên nhiều virtual hosts và nhiều Contexts | Nên có vhost/route labels rõ |
| `Host` | Tách traffic từng virtual host | Một số invalid requests có thể bị từ chối trước khi Host được xác định |
| `Context` | Tách traffic từng WAR | Không đầy đủ cho request chưa vào Context |
| Nhiều cấp | Có thể phục vụ audit và phân loại | Trùng dòng, tăng storage và dễ double count |

Nếu nhiều AccessLogValve ghi vào **cùng một file**, có thể gây lỗi/đua ghi. Tomcat khuyến nghị mỗi Valve ghi **file khác nhau**. Chọn một cấp log chính và chỉ bổ sung cấp khác khi có lý do.
## 14. Bảo vệ dữ liệu nhạy cảm trong log HTTP

### 14.1. Chọn field theo nhu cầu, không theo khả năng ghi

Tomcat hỗ trợ rất nhiều pattern identifiers nhưng không có nghĩa production nên ghi tất cả:

| Field | Rủi ro | Phương án an toàn hơn |
|---|---|---|
| `%r` / `%q` | Token hoặc OTP nằm trong query | `%m %U %H`, sửa API không đưa secret vào URL |
| `%U` | Order/user ID, secret có thể nằm trong path | Route template hoặc path đã loại ID |
| `%{Authorization}i` | Lộ Bearer/API token | Không log |
| `%{Cookie}i` / `%S` | Lộ JSESSIONID | Không log mặc định |
| `%{Host}i` | Host spoofing và cardinality không giới hạn | Ingress allowlist, vhost đã chuẩn hóa |
| `%{X-Forwarded-For}i` | Header do client tự đặt hoặc chuỗi proxy dài | RemoteIpValve có trusted proxies |
| `%u` | Username có thể là PII | Pseudonymization/retention policy |
| `%{trace.id}r` | ID giả mạo nếu lấy thẳng input | ID do server/tracing system xác minh |

Nếu bắt buộc giữ một field nhạy cảm để audit, phải định nghĩa rõ mục đích, quyền đọc, retention, redaction, log encryption và điều kiện loại bỏ khi không còn cần thiết.

### 14.2. Query, header và URL path là dữ liệu không tin cậy

Client có thể kiểm soát phần lớn URL và headers. Các ký tự newline, dấu nháy hoặc ký tự điều khiển nếu bị đưa vào log sai cách có thể dẫn tới **log injection** hoặc parser confusion.

Tomcat AccessLogValve có escaping cho dấu nháy kép, backslash, control characters và các code points liên quan theo tài liệu. Tuy vậy, escaping **không có tác dụng biến Host/X-Forwarded-For thành dữ liệu được xác minh**. Cần kiểm tra ranh giới tin cậy và giới hạn kích thước/cardinality.

### 14.3. Structured JSON không giải quyết privacy tự động

`JsonAccessLogValve` có định dạng có cấu trúc, thuận tiện cho collector. Nhưng nếu pattern yêu cầu cookie, session ID, raw query hoặc Authorization, JSON vẫn ghi dữ liệu đó.

Nên bắt đầu với allowlist: method, normalized route, status, duration, bytes, connection state, verified client IP khi cần và correlation ID do server cấp.

### 14.4. Rotating và retention riêng của AccessLogValve

Theo Tomcat 11:

- `rotatable` mặc định `true`.
- `fileDateFormat` mặc định `.yyyy-MM-dd`.
- `buffered` mặc định `true`, nên log có thể chưa được flush tức thời.
- `maxDays` mặc định **`-1`**, nghĩa là không tự xóa rotated logs vì tuổi.

Điều này khác JULI file handlers, thường có mặc định giữ log **90 ngày**. `catalina.out`/stdout và application framework log có lifecycle riêng.

Ví dụ retention 14 ngày chỉ có ý nghĩa khi chính sách an toàn/pháp lý phù hợp. Không xóa log đang được dùng cho điều tra sự cố hoặc audit bắt buộc.

### 14.5. maxLogMessageBufferSize không phải giới hạn độ dài dòng

Tomcat 11 còn có `maxLogMessageBufferSize`, dùng để quyết định khi nào một buffer tạm có kích thước lớn không được tái sử dụng. Nó **không phải** cơ chế đáng tin cậy để cắt bớt mọi URL/header quá dài khi ghi log.

Nếu muốn bảo vệ khỏi request path hoặc header bất thường, phải có giới hạn Connector/proxy, validation ở ứng dụng và log policy phù hợp. Không kỳ vọng chỉnh một buffer reuse threshold là đã giải quyết log abuse.

## 15. Phân tích latency, status và route trên dashboard

### 15.1. Các chỉ số HTTP nền tảng

Một dashboard có ích nên theo dõi:

- Requests per second (RPS), tách theo service và route.
- HTTP status count, error rate 4xx và 5xx.
- p50, p95, p99 duration theo method và route.
- Tỷ lệ 301/302/307/308 theo virtual host.
- Request/response size khi cần.
- Connection abort rate qua `%X`.
- Tỷ lệ request vượt latency SLO.
- So sánh latency ở edge, upstream và Tomcat.
- Chênh lệch traffic giữa các Tomcat nodes.
- Xu hướng request không có route template hoặc correlation ID.

### 15.2. Tính error rate với mẫu số đúng

Ví dụ trong một khoảng 5 phút:

~~~text
all_requests        = 10,000
responses_5xx       = 150
total_5xx_rate      = 150 / 10,000 = 1.5%
~~~

Nhưng nếu riêng route `POST /api/orders` có 200 request và 100 phản hồi 5xx, tỷ lệ lỗi route đó là **50%**. Một tổng tỷ lệ lỗi nhỏ có thể che incident của một endpoint quan trọng.

Khi xây biểu đồ, tách health endpoints, static assets, business APIs và batch/streaming endpoints theo định nghĩa thống nhất.

### 15.3. Percentile và dữ liệu mẫu

p95/p99 không thể tính đúng chỉ từ một giá trị average. Cần có histogram/distribution hoặc nhiều mẫu latency, cùng đơn vị và cùng phạm vi thời gian.

Câu hỏi trước khi so sánh p99:

1. Có đủ số request trong cửa sổ đo không?
2. Đã lọc cùng method và normalized route chưa?
3. Có tách thành công và thất bại không?
4. Request bị abort/time out có còn trong mẫu không?
5. Streaming/large uploads có đang trộn chung với JSON API không?
6. AccessLogValve có bị mất log vì full disk, pipeline failure hay do conditional logging không?
7. Có trộn milliseconds với microseconds không?

### 15.4. Route template giúp tránh cardinality explosion

Nhãn metric hợp lý:

~~~text
service=orders
method=GET
route=/api/orders/{orderId}
status_group=2xx
instance=tomcat-1
~~~

Không dùng request ID, session ID hoặc raw path chứa hàng triệu order IDs làm metric label. Request ID vẫn nên có trong log/traces để truy vết nhưng không cần trở thành mỗi time-series riêng.

### 15.5. Chuỗi thu thập

~~~mermaid
flowchart TD
    A[Tomcat AccessLogValve] --> C[Collector parse and validate]
    B[Reverse proxy access logs] --> C
    C --> N[Normalize units and route labels]
    N --> L[Searchable request logs]
    N --> M[Route/status latency histograms]
    N --> T[Correlate distributed traces]
    M --> E[Alerts for 5xx, p99, redirect loops]
~~~

Collector phải có schema, validation và retention; nếu log từ nhiều instance có tên `duration` nhưng đơn vị khác nhau, phải đổi về một unit chuẩn. Không suy ra giá trị thiếu mặc định bằng 0 vì nó có thể khiến latency dashboard đẹp giả.

## 16. Tomcat duration không đồng nghĩa end-user latency

### 16.1. Những giai đoạn ở ngoài Tomcat

~~~text
Client DNS + TCP/TLS
      |
      v
CDN/WAF queuing và routing
      |
      v
Proxy -> Tomcat network
      |
      v
Tomcat request processing --------- AccessLogValve duration
      |
      v
Proxy buffering/response egress
      |
      v
Client receive và render
~~~

Một access log của Tomcat có `duration_ms=200` trong khi browser ghi `total=1000ms` không tự chứng minh Tomcat xử lý sai. Phần chênh lệch có thể đến từ queue ở proxy, network, retry, response buffering hoặc client.

### 16.2. Ví dụ so sánh bốn thước đo

~~~text
Client total time:          1,250 ms
Proxy upstream time:          310 ms
Tomcat request duration:      240 ms
Tomcat commit time:            60 ms
~~~

Các con số là giả lập. Không thể kết luận chính xác 1.250 - 240 = 1.010 ms chỉ là network. Phải biết mỗi tầng định nghĩa start/end ra sao, thời điểm bắt đầu, có timeout/retry và có đồng bộ thời gian hay không.

### 16.3. Khi edge trả 502/504

Nếu proxy không kết nối được Tomcat:

~~~text
Proxy HTTP 502
Tomcat không nhận request
=> Không có access log Tomcat tương ứng
~~~

Nếu proxy timeout khi chờ backend:

~~~text
Proxy HTTP 504
Tomcat có thể vẫn đang xử lý
=> Sau đó Tomcat có thể log abort/timeout hoặc status khác
~~~

Vì vậy số 5xx tại edge có thể cao hơn số 5xx tại Tomcat. So sánh theo cùng cửa sổ, host, route và correlation ID; không chỉ nhìn status tổng.

### 16.4. Redirect ở edge khác redirect ở backend

Một 301 HTTP→HTTPS do CDN xử lý có thể không bao giờ tới Tomcat. Một 302 do Servlet sinh có thể xuất hiện trong Tomcat AccessLogValve.

Khi nghi có redirect loop, cần so cả edge và backend, Location header được kiểm soát, public scheme, server name và port. Không suy luận toàn bộ chuỗi từ một bản log duy nhất.

### 16.5. HTTP/2, keep-alive và WebSocket

- HTTP/1.1 keep-alive có nhiều HTTP requests trên một connection; access log thường có một entry cho mỗi request.
- HTTP/2 có thể multiplex nhiều streams trên một connection; connection ID không phải request ID.
- WebSocket opening handshake xuất hiện ở tầng HTTP; messages tiếp theo không tạo access log entry như request HTTP mới.

Nếu muốn đo tỷ lệ WebSocket messages, send latency hoặc close reasons, cần instrument WebSocket endpoints và lifecycle riêng.

## 17. Bài thực hành kiểm tra AccessLogValve

### 17.1. Mục tiêu và môi trường

Chuẩn bị một Tomcat 11 chạy trên localhost/staging, có một ứng dụng `/shop` với:

- `GET /health` trả HTTP 200.
- `GET /missing` tạo 404.
- Một endpoint hợp lệ `/api/orders/42`.
- Một endpoint test có kiểm soát trả 500 nếu muốn kiểm tra server-error path.
- Một reverse proxy test có IP/CIDR rõ nếu muốn đo `RemoteIpValve`.

Không thử cố tình tạo 500 trên production hoặc gửi secret thật qua URL để xác minh log.

### 17.2. Cấu hình log có đơn vị rõ

Dùng AccessLogValve sau trong Host đã có:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="lab-http."
       suffix=".log"
       encoding="UTF-8"
       rotatable="true"
       maxDays="7"
       pattern="start_ms=%{begin:msec}t end_ms=%{end:msec}t client=%a peer=%{peer}a method=%m path=%U status=%s dur_ms=%{ms}T dur_us=%D commit_ms=%F conn=%X" />
~~~

Nếu dùng một URL `/shop/health` thì `%U` cần thể hiện path mà Tomcat nhận, không phải business route template tự động.

### 17.3. Gọi các status khác nhau bằng curl

~~~bash
curl -i http://localhost:8080/shop/health
curl -i http://localhost:8080/shop/missing

curl -sS -o /dev/null \
  -w 'status=%{http_code} client_total_s=%{time_total}\n' \
  http://localhost:8080/shop/health
~~~

Lệnh `curl -w` đo **từ góc nhìn client của curl**, không cùng định nghĩa với `%{ms}T` trong Tomcat. Với localhost, hai thước đo có thể gần nhau nhưng vẫn khác vì TCP, buffering và overhead.

### 17.4. Đối chiếu status và duration

Kiểm tra file `$CATALINA_BASE/logs/lab-http.<date>.log` được tạo. Nếu buffered logging chưa flush ngay, xem sau khi có thêm request/đợi flush theo runtime thay vì kết luận không có log.

Cần xác minh:

1. Mỗi request hợp lệ có log entry phù hợp.
2. `status` phản ánh 200/404/500 theo response thực tế.
3. `dur_us` và `dur_ms` cùng magnitude sau đổi đơn vị.
4. `commit_ms` biểu thị thời gian tới commit chứ không phải client TTFB.
5. `path` không bao gồm query string.
6. `client` và `peer` bằng nhau khi không có trusted proxy rewrites.
7. `start_ms` và `end_ms` có thể dùng để correlate timeline.
8. Log không chứa password/token/query marker.

### 17.5. Test với dữ liệu giả trong query

~~~bash
curl -i \
  'http://localhost:8080/shop/health?demo_token=NOT_A_SECRET'
~~~

Vì pattern chỉ có `%U`, query giả không nên xuất hiện **trong trường path của Valve**. Tuy nhiên proxy và application logger có thể ghi query string riêng; phải kiểm tra toàn bộ log pipeline.

### 17.6. Test client IP thật qua reverse proxy

Trong lab, đặt một proxy ở `10.10.0.10` và chỉ cho phép nó truy cập Tomcat backend. Proxy phải strip/replace các forwarded headers đến từ client chưa được tin.

Sau đó cấu hình `RemoteIpValve` với chính xác CIDR proxy trong `internalProxies` và `AccessLogValve.requestAttributesEnabled="true"`. So sánh:

~~~text
Trước khi cấu hình: client=10.10.0.10, peer=10.10.0.10
Sau khi cấu hình:  client=203.0.113.18, peer=10.10.0.10
~~~

Đây chỉ là ví dụ địa chỉ; số thực tế tùy topology. Nếu vẫn thấy peer ở cả hai field, kiểm tra chain, CIDR, request attributes và thứ tự đặt Valves.

### 17.7. Negative test spoofed headers

Từ một client test không nằm trong trusted proxy CIDR, thử:

~~~bash
curl -i \
  -H 'X-Forwarded-For: 198.51.100.99' \
  -H 'X-Forwarded-Proto: https' \
  http://127.0.0.1:8080/shop/health
~~~

Trong cấu hình chỉ trust proxy `10.10.0.10/32`, không được chấp nhận `198.51.100.99` là remote client chỉ vì header đó xuất hiện. Trên production, backend Connector nên **không truy cập được từ Internet**; phép thử trực tiếp này chỉ dành cho lab cô lập.

### 17.8. Test conditionIf/Unless và invalid request

Nếu bật conditional logging, xác minh health thành công và health lỗi có được ghi đúng theo policy. Thử một request path không hợp lệ **trong lab** để thấy một số lỗi có thể xuất hiện ở Engine/default Host access log nhưng không vào Servlet Filter.

Không tự kết luận ứng dụng không nhận request chỉ vì thiếu `trace.id`.

## 18. Case study: ba lỗi có triệu chứng giống nhau

### 18.1. Case A: p99 Tomcat tăng

Dấu hiệu:

~~~text
route=/api/orders/{orderId}
status=200
p99_tomcat_duration_ms tăng từ 80 lên 900
proxy_upstream_time cũng tăng
~~~

Phân tích:

1. Xem Connector/thread pool và queued requests.
2. Correlate trace spans của database/downstream.
3. Xem GC/heap pressure.
4. Kiểm tra slow queries, locks và application thread saturation.
5. Tách route/HTTP status để tránh static assets làm lệch số liệu.

Không bắt đầu bằng việc tăng `maxThreads` nếu chưa biết backend chậm ở đâu: điều đó có thể đẩy thêm load vào database đang bão hòa.

### 18.2. Case B: User chậm nhưng Tomcat duration thấp

~~~text
client_total_ms=1500
proxy_total_ms=1400
tomcat_duration_ms=60
status=200
~~~

Có thể nghi DNS/TLS, WAF queue, proxy buffering, network từ edge đến client hoặc edge retry. Cần kiểm tra proxy logs, network metrics và browser timings.

Không gán lỗi cho Servlet chỉ vì client total lớn.

### 18.3. Case C: 502 tăng, Tomcat hầu như không có 5xx

~~~text
proxy status=502
tomcat access log: no matching request
~~~

Khả năng gồm backend chưa sẵn, connection refusal, routing sai IP/port, DNS, upstream pool hết healthy nodes hoặc TLS protocol mismatch giữa proxy và backend.

Cần kiểm tra health của Connector và backend routing trước khi phân tích `%s` của Tomcat. Không có entry không có nghĩa không có outage.

### 18.4. Case D: Redirect loop sau khi bật HTTPS

~~~text
Browser: https://api.example.test/order
Proxy: forwards http://10.10.0.20:8080/order
Tomcat thinks scheme=http
App redirects to https://api.example.test/order repeatedly
~~~

Kiểm tra `RemoteIpValve.protocolHeader`, proxy strip/replace `X-Forwarded-Proto`, Connector scheme/secure và Location header. Không đặt `secure=true` tùy tiện để che triệu chứng khi trust boundary chưa đúng.

## 19. Troubleshooting nhanh

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy access log | Valve chưa gắn đúng Host/Engine, permission hoặc buffer chưa flush | server.xml, log directory, restart/config |
| Mỗi request có hai dòng | Hai AccessLogValve cùng ghi | Rà soát Engine/Host/Context |
| Duration lớn hơn dự kiến 1000 lần | Nhầm `%D` microseconds với ms | Chuẩn hóa unit |
| `%F` rất thấp nhưng client chậm | Commit time không phải end-user TTFB | So proxy/client timings |
| Log IP của reverse proxy | `requestAttributesEnabled` của AccessLogValve đang false | Bật tại AccessLogValve, kiểm tra RemoteIpValve |
| Log IP có thể bị giả | Trust quá rộng hoặc proxy không strip headers | CIDR/ingress validation/network ACL |
| `%v`/`%p` sai hostname/port public | Proxy metadata/Host mapping sai | proxyName, proxyPort, RemoteIpValve |
| 301/302 lặp lại | Scheme/redirect host sai | Kiểm tra public HTTPS và Location |
| Route template toàn là `/` | DispatcherServlet root mapping | Framework phải ghi business route |
| Log thiếu `trace.id` | Request bị reject trước Filter hoặc app không tạo ID | Kiểm tra Engine/Host and tracing |
| Raw path quá nhiều metric series | Dùng `%U` thay route template | Normalize routes |
| Log lộ reset token | Pattern chứa `%r` hoặc `%q` | Sửa pattern, revoke token nếu lộ |
| 502/504 ở proxy nhưng không có Tomcat log | Request không đến Tomcat hoặc bị timeout trước backend | Upstream connection/LB logs |
| 500 ở Tomcat nhưng app log thiếu | Lỗi trước servlet, exception không log hoặc log ở JULI | Connector/container logs |
| Access log tăng đầy disk | `maxDays=-1` hoặc thiếu external rotation | Retention, disk alerts |
| JSON parser không thấy key literal | JsonAccessLogValve bỏ literal text trong pattern | Dùng supported pattern keys |
| JSON elapsedTime nhìn quá cao | `%D` có unit µs | Transform sang ms |
| `%I` không xác định được request | Thread được tái sử dụng | Dùng request ID và trace ID |
| Log thiếu một số invalid requests | Valve chỉ ở Context | Xem Engine/default Host fallback |
| Dữ liệu sau proxy không thống nhất | Một số nodes khác config hoặc proxy chain khác | So từng instance và hop |

## 20. Checklist production

Trước khi đưa log latency/status/routing vào vận hành:

1. Biết chính xác phiên bản Tomcat và vị trí `CATALINA_BASE`.
2. Chọn vị trí AccessLogValve ở Engine/Host/Context có chủ đích.
3. Không ghi trùng ngoài nhu cầu đã phê duyệt.
4. Pattern ghi method, path, status, duration với **unit rõ ràng**.
5. Phân biệt `%D`, `%{ms}T`, `%T` và `%F`.
6. Thống nhất timezone và start/end timestamps khi cần correlate.
7. Có route template đã được application router gán đúng.
8. Không dùng raw path, query hay trace ID làm metric label cardinality lớn.
9. Có request/trace ID được tạo hoặc xác minh bởi hệ thống tin cậy.
10. Phân biệt hostname/port ở edge, Tomcat Connector và vhost.
11. RemoteIpValve có `internalProxies`/`trustedProxies` đúng topology.
12. Proxy đầu tiên strip/replace forwarded headers không đáng tin.
13. Backend Connector được cô lập, không public trực tiếp.
14. AccessLogValve có `requestAttributesEnabled=true` khi cần client IP đã xử lý.
15. Có thể so client address với peer address khi chẩn đoán.
16. Không log Authorization, Cookie, JSESSIONID, raw query token.
17. Chỉ lưu IP/username theo privacy policy, retention và access control.
18. Có rotation/`maxDays` và kiểm soát disk/inodes.
19. Với `JsonAccessLogValve`, collector hiểu tên key và unit đúng.
20. Có dashboard RPS, 4xx/5xx, p95/p99 theo method/route/instance.
21. Không lấy Tomcat duration làm toàn bộ end-user latency.
22. Có correlation với proxy logs, app logs và traces.
23. Có bài test 200/302/404/500 và tình huống 502 upstream.
24. Có negative test spoofed forwarded headers.
25. Có test response streaming, Servlet async hoặc WebSocket nếu ứng dụng dùng.
26. Đã xác minh không có leak token trong access/app/proxy logs.
27. Có runbook rollback khi đổi pattern hoặc trust boundary.
28. Theo dõi sự thay đổi log schema sau nâng cấp Tomcat.

## 21. Tổng kết

**Ghi thời gian xử lý, trạng thái HTTP và thông tin định tuyến** bằng AccessLogValve là lớp quan sát quan trọng cho ứng dụng Java chạy trên Tomcat. `%s` ghi HTTP response status, `%U` ghi URL path, `%m` ghi method, `%v`/`%p` ghi server name/port theo ngữ cảnh Tomcat, `%a` và `%{peer}a` giúp phân biệt client với peer, còn `%D`/`%{ms}T`/`%F` giúp xác định thời gian xử lý và thời điểm commit response.

Điểm dễ sai nhất là **nhầm đơn vị latency**, **coi IP sau proxy là đáng tin chỉ vì X-Forwarded-For hiện diện**, **coi URL path cụ thể là route template**, và **coi Tomcat duration là toàn bộ latency người dùng**. Khi dùng RemoteIpValve, phải thiết lập trust boundary và bật `requestAttributesEnabled` tại AccessLogValve để log phản ánh thông tin đã xử lý.

Với production, hãy chọn pattern ít nhạy cảm, có đơn vị rõ, log route và correlation ID được kiểm soát, tách lỗi ở edge với lỗi tại Tomcat, bảo vệ rotation/retention, và xây dashboard trên những trường có cardinality hợp lý. Access log hữu ích nhất khi kết hợp cùng metrics, tracing và application diagnostics.

## Tài liệu tham khảo

- [Apache Tomcat 11.0.29 – The Valve Component](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): AccessLogValve, `%s`, `%D`, `%F`, `%{ms}T`, route/request attributes, JsonAccessLogValve, RemoteIpValve và `requestAttributesEnabled`.
- [Apache Tomcat 11.0.29 – HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): Connector `proxyName`, `proxyPort`, `scheme` và `secure`.
- [Apache Tomcat 11.0.29 – Proxy Support How-To](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html): reverse proxy mapping và hostname/port handling.
- [Apache Tomcat 11.0.29 – Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html): JULI, access logging, stdout và các pipeline log.
- [Apache Tomcat 11 – RemoteIpValve API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/valves/RemoteIpValve.html): xử lý proxy chain, remote address và request attributes.
- [Apache Tomcat 11 – AccessLog API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/AccessLog.html): các request attributes hỗ trợ access logging.
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): Servlet request, filter, async lifecycle và HTTP mapping.
- [W3C Trace Context Recommendation](https://www.w3.org/TR/trace-context/): `traceparent`, `tracestate` và distributed trace propagation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): bảo vệ dữ liệu, correlation, log injection và retention.
