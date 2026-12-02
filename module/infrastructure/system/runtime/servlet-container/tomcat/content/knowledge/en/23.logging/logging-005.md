# AccessLogValve và mẫu access log

Khi vận hành Apache Tomcat, câu hỏi “request nào đã tới máy, nhận status bao nhiêu và mất bao lâu?” thường phải được trả lời ngay cả khi ứng dụng không ghi một dòng log nào. **`AccessLogValve`** là thành phần của Catalina ghi nhật ký truy cập HTTP theo mẫu `pattern` được cấu hình. Nó giúp điều tra lỗi 4xx/5xx, lưu lượng truy cập, thời gian xử lý request, nguồn kết nối và tác động của reverse proxy/load balancer.

Access log **không** giống log exception của Servlet, log JULI của Tomcat hay access log của Nginx/Apache HTTP Server phía trước. Một request có thể tạo ra một dòng access log trên Tomcat, vài dòng log ứng dụng và một dòng log proxy; ba nguồn này phản ánh các lớp khác nhau. Để tránh kết luận sai trong production, cần biết trường nào được đo ở đâu, đơn vị đo, cách xác định IP client đáng tin cậy, cơ chế xoay vòng file và rủi ro làm lộ thông tin nhạy cảm.

Đặc biệt, mẫu `%D` trên **Tomcat 9** có đơn vị mili giây, trong khi trên **Tomcat 10.1/11** là **micro giây**. Sao chép dashboard/parser qua các nhánh Tomcat mà không đổi đơn vị có thể làm kết quả độ trễ sai tới 1.000 lần.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `AccessLogValve`, JULI, application logging và log của reverse proxy.
- Chọn vị trí Valve ở `Engine`, `Host` hoặc `Context` theo phạm vi cần quan sát.
- Cấu hình file, prefix/suffix, pattern, encoding, buffering, rotation và retention.
- Đọc mẫu `common`, `combined` và các token `%a`, `%U`, `%s`, `%b`, `%D`, `%T`, `%F`, `%I`, `%{xxx}i`/`o`.
- Xây dựng mẫu log đủ thông tin phân tích latency và lỗi mà không ghi query string, cookie hoặc session ID nhạy cảm.
- Hiểu timestamp bắt đầu/kết thúc request, độ chính xác/đơn vị thời gian và khác biệt Tomcat 9/10/11.
- Cấu hình `RemoteIpValve` kết hợp `requestAttributesEnabled` để lấy địa chỉ client đã được xác minh qua proxy.
- Chọn cách dùng `conditionIf`/`conditionUnless` cho nhu cầu đặc biệt và hiểu rủi ro bỏ sót sự kiện.
- Hiểu `ExtendedAccessLogValve` và `JsonAccessLogValve` trên các nhánh Tomcat được hỗ trợ.
- Chẩn đoán không xuất hiện file, log sai IP, trùng log, mất dòng, sai múi giờ và sai số liệu monitor.

## 1. Access log nằm ở đâu trong đường đi của request?

Một request bình thường đi qua Connector, lớp xử lý Coyote và pipeline Catalina trước khi vào Filter/Servlet. `AccessLogValve` là một **Valve** của Catalina, nằm trong pipeline container mà nó được gắn vào. Khi request đã được xử lý, Valve có thể ghi thông tin về request/response:

~~~text
Browser
   |
   | HTTPS
   v
Reverse proxy / Load balancer
   |
   | HTTP(S) / AJP
   v
Tomcat Connector -> Coyote
   |
   v
Engine pipeline
   |
   +-- AccessLogValve ở Engine (nếu cấu hình)
   |
   v
Host pipeline
   |
   +-- RemoteIpValve (nếu có, trust proxy)
   +-- AccessLogValve ở Host (ví dụ phổ biến)
   |
   v
Context pipeline
   |
   +-- AccessLogValve ở Context (nếu có)
   |
   v
Filters / Servlet / framework -> HTTP response
   |
   v
Valve ghi access log khi request kết thúc qua pipeline
~~~

Sơ đồ là mô hình khái niệm: từng Valve có thể nằm ở tầng khác nhau, và thứ tự thực thi thực tế phụ thuộc cấu hình. Một số request bị từ chối ngay trong parsing HTTP, hoặc redirect tự động từ `/foo` sang `/foo/`, **không đi đến Servlet**. Tài liệu Tomcat mô tả cách Access Log có thể ghi chúng ở Context/Host/Engine phù hợp nếu Tomcat nhận diện được đích, hoặc tìm AccessLog ở Engine/default Host/ROOT khi không xác định được Context. Vì thế, access log đặt **chỉ ở một Context cụ thể** có thể không phản ánh tất cả request lỗi gửi đến instance.

### 1.1. Những loại log không thể thay thế nhau

| Nguồn | Ghi gì? | Cấu hình thường gặp |
|---|---|---|
| `AccessLogValve` | Một bản ghi/request: IP, method, path, status, byte, thời gian | `<Valve>` trong `server.xml` hoặc Context descriptor |
| JULI (Tomcat logging) | Thông báo container, startup, lỗi lifecycle, stack trace | `$CATALINA_BASE/conf/logging.properties` |
| Application log | Sự kiện nghiệp vụ, exception, correlation ID | SLF4J/Logback/Log4j2/JUL theo ứng dụng |
| Reverse proxy access log | Request đến proxy, backend được chọn, thời gian kết nối/upstream | Nginx, Apache httpd, Envoy, LB |
| JVM/GC log | Heap, pause, garbage collection | JVM options hoặc JFR/monitoring |

**AccessLogValve tự ghi file theo cơ chế riêng, không qua Apache Commons Logging/JULI.** Đổi mức `org.apache.catalina` trong `logging.properties` thường không đổi `pattern` hoặc nơi ghi file của AccessLogValve. Ngược lại, sửa `AccessLogValve` không tự thêm stack trace của một exception trong ứng dụng.

Một request HTTP 500 có thể có access log `status=500` nhưng không có exception log nếu ứng dụng cố ý trả 500. Ngược lại, một exception được catch và trả HTTP 200 có thể chỉ xuất hiện ở application log. Muốn tìm nguyên nhân phải đối chiếu cả hai.

## 2. Chọn phạm vi: Engine, Host hay Context

Tomcat cho phép gắn AccessLogValve vào ba container chính:

| Nơi đặt | Phạm vi thông thường | Khi phù hợp |
|---|---|---|
| `Engine` | Requests đi qua Engine và các Host thuộc nó | Muốn một lớp log chung ở cấp instance/Engine |
| `Host` | Requests của một virtual Host và các Context của Host | Phổ biến cho access log theo hostname/Host |
| `Context` | Requests thuộc một web application | Cần policy, retention hoặc định dạng riêng cho một WAR |

Ví dụ Host `localhost` trong `$CATALINA_BASE/conf/server.xml`:

~~~xml
<Host name="localhost" appBase="webapps"
      unpackWARs="true" autoDeploy="true">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="localhost_access_log"
           suffix=".txt"
           pattern="common" />
</Host>
~~~

Đây là **fragment** thể hiện vị trí của Valve trong Host đang tồn tại, không phải yêu cầu tạo một Host trùng tên. Nếu Host đã có `AccessLogValve`, hãy sửa **Valve hiện có** hoặc lập kế hoạch phân tách, đừng copy một Valve khác lên cùng chỗ mà không kiểm tra.

### 2.1. Tránh ghi trùng và đè file

- Nếu đặt cả Engine-level và Host-level AccessLogValve, một request có thể được ghi vào **hai file**. Điều này đôi khi có chủ đích, nhưng dễ làm bộ phân tích tính gấp đôi RPS nếu tổng hợp cả hai.
- Nếu có nhiều AccessLogValve, **mỗi Valve phải dùng một output file khác nhau**, nhờ `directory`, `prefix` và `suffix` phù hợp. Hai writer độc lập cùng ghi một file có thể gây dữ liệu lẫn/khó xoay vòng.
- Nếu đặt Context-specific log vì dữ liệu nhạy cảm, vẫn phải đánh giá log ở tầng Engine/Host/proxy có ghi thông tin nhạy cảm của Context đó không.
- Đừng coi việc không thấy request ở Context log là bằng chứng request không tới Tomcat: request có thể bị reject trước khi tìm Context.

### 2.2. Log khi Host có nhiều Context

Một Host chứa `/catalog`, `/reports` và `/manager` có thể cùng đi vào Host AccessLogValve. Dùng `%U` để biết path, nhưng không dựa vào prefix đường dẫn làm bảo đảm phân loại tài nguyên nhạy cảm: URL rewriting, proxy path mapping hoặc routing đặc biệt có thể thay đổi cách nhìn path. Với Manager/JMX, nên giới hạn network và có audit riêng, không chỉ lọc dòng access log.

## 3. Cấu hình tối thiểu và vòng đời file

Ví dụ production-like theo **Tomcat 10.1/11**:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="app_access"
       suffix=".log"
       pattern="%a %t %m %U %s %b %{ms}T"
       rotatable="true"
       fileDateFormat=".yyyy-MM-dd"
       buffered="true"
       encoding="UTF-8"
       maxDays="14" />
~~~

Thêm đoạn trên **bên trong Host/Engine/Context được chọn**, không đặt trực tiếp dưới `Server` hoặc `Service`. Những thông số như `maxDays="14"` chỉ là **giá trị ví dụ**: cần chọn retention theo lưu lượng, dung lượng, yêu cầu pháp lý và chính sách tổ chức.

Nếu `CATALINA_BASE=/srv/tomcat-instance-a`, file điển hình vào ngày giả định 2026-11-28 sẽ là:

~~~text
/srv/tomcat-instance-a/logs/app_access.2026-11-28.log
~~~

Tên file được tạo bằng **prefix + timestamp theo fileDateFormat + suffix**. `directory="logs"` là đường dẫn tương đối với `CATALINA_BASE`, không nhất thiết tương đối với working directory của process. Nếu `rotatable=false`, phần timestamp ở tên file bị bỏ qua và Tomcat không thực hiện việc xoay file dựa vào ngày.

### 3.1. Thuộc tính quan trọng

| Thuộc tính | Ý nghĩa | Giá trị mặc định/lưu ý theo docs Tomcat 10.1/11 |
|---|---|---|
| `className` | Lớp Valve cụ thể | `org.apache.catalina.valves.AccessLogValve` |
| `directory` | Folder chứa log | `logs`, tương đối `CATALINA_BASE` |
| `prefix` | Đầu tên file | `access_log` nếu không chỉ định |
| `suffix` | Cuối tên file | Chuỗi rỗng nếu không chỉ định |
| `pattern` | Các token của bản ghi hoặc `common`/`combined` | Phải đặt theo dữ liệu cần quan sát |
| `encoding` | Character set của log file | `UTF-8` |
| `buffered` | Có đệm ghi file hay không | Mặc định `true` |
| `rotatable` | Xoay log khi thời điểm định dạng đổi | Mặc định `true` |
| `fileDateFormat` | Phần timestamp trong tên file | Mặc định `.yyyy-MM-dd` |
| `renameOnRotate` | Chỉ gắn timestamp khi xoay file | Mặc định `false` |
| `maxDays` | Giới hạn số ngày giữ file xoay | Mặc định `-1`, không tự xóa theo số ngày |
| `requestAttributesEnabled` | Dùng thuộc tính do RemoteIpValve/Valve tương tự cung cấp | Mặc định `false` |
| `conditionIf`/`conditionUnless` | Ghi theo attribute request | Chỉ dùng nếu có lý do rõ ràng |
| `locale` | Locale dùng cho timestamp tùy chỉnh | Mặc định locale JVM; CLF dùng en_US |

Tomcat dùng cơ chế tự ghi file tối ưu cho lượng request lớn. `buffered=true` thường có overhead thấp, nhưng một dòng log **có thể chưa xuất hiện ngay tức khắc** trên disk. `buffered=false` giúp ghi sớm hơn sau mỗi request, đổi lại có thể tăng I/O. Không đồng nhất buffered write với bảo đảm fsync hoặc durability khi process/OS crash.

## 4. Mẫu common và combined

Tomcat hỗ trợ hai alias phổ biến:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs" prefix="access" suffix=".log"
       pattern="common" />
~~~

`common` tương ứng mẫu **Common Log Format (CLF)**:

~~~text
%h %l %u %t "%r" %s %b
~~~

Giải thích theo thứ tự: hostname/IP remote, identd username (thường dấu `-`), username đã xác thực, timestamp CLF, dòng request, status và body bytes gửi.

Ví dụ **dữ liệu giả lập**:

~~~text
192.0.2.10 - - [28/Nov/2026:15:23:07 +0700] "GET /catalog/items HTTP/1.1" 200 5321
~~~

Với `pattern="combined"`, Tomcat bổ sung giá trị header `Referer` và `User-Agent` vào sau `common`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs" prefix="access" suffix=".log"
       pattern="combined" />
~~~

Ví dụ giả lập:

~~~text
192.0.2.10 - - [28/Nov/2026:15:23:07 +0700] "GET /catalog/items HTTP/1.1" 200 5321 "https://app.example.test/catalog/" "ExampleClient/1.0"
~~~

**Chú ý bảo mật:** `common` có `%r` (request line) và `combined` có thêm `Referer`, `User-Agent`. URL/query string hoặc Referer có thể vô tình chứa email, mã reset, OAuth authorization code, token hay dữ liệu cá nhân. `combined` tiện phân tích hành vi web, nhưng **không nhất thiết phù hợp mặc định cho production có dữ liệu nhạy cảm**. Mẫu tối giản tách `%m` và `%U` thường dễ kiểm soát hơn.

## 5. Các token cơ bản trong pattern

Mẫu tùy chỉnh là chuỗi kết hợp literal và token bắt đầu bằng `%`:

| Token | Giá trị | Ứng dụng/điểm cần lưu ý |
|---|---|---|
| `%%` | Ký tự phần trăm `%` | Dùng khi thật sự muốn ký tự literal |
| `%a` | Remote IP sau khi request được xử lý | Với reverse proxy phải xác định trust chain |
| `%A` | Local IP của Tomcat | Dùng khi nhiều interface |
| `%h` | Remote hostname, hoặc IP khi không reverse DNS | Có thể liên quan `enableLookups` của Connector |
| `%l` | Tên identd | Theo docs Tomcat thường luôn `-` |
| `%u` | User đã xác thực, hoặc `-` | Có thể là PII, không mặc định nên log |
| `%t` | Timestamp theo Common Log Format | Đọc cả timezone offset |
| `%r` | Dòng request đầu tiên | Có thể chứa query string, URI nhạy cảm |
| `%m` | HTTP method, ví dụ GET/POST | Ít rủi ro hơn log cả request line |
| `%U` | Requested URL path | Phù hợp metric theo endpoint, vẫn cần kiểm tra URL chứa identifier/token |
| `%q` | Query string, có dấu `?` nếu tồn tại | **Tránh mặc định** vì thường chứa PII/token |
| `%s` | HTTP response status | Phân tích 2xx, 4xx, 5xx |
| `%b` | Bytes gửi, không tính header; `-` nếu 0 | Giá trị 0 khác `-` trong một số trường hợp |
| `%B` | Bytes gửi, không tính header, dạng số | Hiển thị 0 thay vì `-` |
| `%H` | Protocol request, ví dụ HTTP/1.1 | Proxy HTTP/2 có thể dùng HTTP/1.1 upstream |
| `%p` | Local port của request | Port Tomcat nhận, không chắc là public port |
| `%v` | Local server name | Hữu ích cho virtual host |
| `%I` | Tên thread xử lý request | So khớp với thread dump |
| `%X` | Trạng thái kết nối khi response hoàn tất | `X` abort; `+` có thể keep-alive; `-` đóng |
| `%S` | ID HttpSession hợp lệ nếu có | **Không nên log**: session ID là bearer credential |

Không chọn `%S` để “phân tích số user” và không ghi `%{JSESSIONID}c` để debug production. Một người dùng có thể có nhiều session, một session chưa xác thực và ID bị lộ có thể dẫn đến chiếm phiên.

### 5.1. Đọc %b và byte count

Theo tài liệu Tomcat, `%b` và `%B` là số bytes response **không bao gồm HTTP headers**, không phải tổng bytes trên dây mạng và cũng không phải số byte request body mà server nhận. Khi sendfile được dùng, dữ liệu có thể được ghi bất đồng bộ bằng thread khác và AccessLogValve có thể chỉ biết số bytes **đã giao cho sendfile thread**. Không lấy giá trị này để tính chính xác egress billing hay khối lượng TLS record.

### 5.2. Khi %h khác %a

`%a` là IP, còn `%h` có thể là hostname nếu Connector bật DNS reverse lookup. Reverse DNS thường không cần cho access log production vì làm tăng chi phí và phụ thuộc DNS; dùng `%a` khi chỉ cần địa chỉ đã xác định.

## 6. Thời gian xử lý: %D, %T, %F và đơn vị

Đây là phần cần kiểm tra kỹ nhất khi xây dashboard:

| Token | Tomcat 9 | Tomcat 10.1/11 | Diễn giải |
|---|---|---|---|
| `%D` | **Mili giây** | **Micro giây** | Thời gian xử lý request ở lớp Tomcat |
| `%T` | Giây với độ phân giải tới mili giây theo cách Tomcat 9 mô tả | Giây | Thời gian xử lý request tính theo giây |
| `%F` | Mili giây | Mili giây | Thời gian tới lúc commit response |
| `%{ms}T` | Kiểm tra hỗ trợ theo bản đích | Mili giây | Cách ghi rõ đơn vị thay vì dùng `%D` |
| `%{us}T` | Kiểm tra hỗ trợ theo bản đích | Micro giây | Tương đương `%D` trên Tomcat 10.1/11 |
| `%{fracsec}T` | Tùy bản đích | Giây có phần thập phân | Dùng khi cần quan sát thang giây |

Ví dụ khi một request được xử lý trong **125 ms**:

~~~text
Thời gian thật (minh họa): 125 milliseconds
Tomcat 9,    %D -> 125
Tomcat 10.1, %D -> 125000
Tomcat 11,   %D -> 125000
Tomcat 11,   %{ms}T -> 125
~~~

**Đừng** lấy dữ liệu `%D` của Tomcat 9 và Tomcat 11 cộng chung histogram mà không chuẩn hóa. Nếu log processor coi mọi giá trị là mili giây, một request 125 ms trên Tomcat 11 có thể bị hiển thị như 125 giây.

`%F` là thời gian tới **commit response**, không nhất thiết giống “Time To First Byte” mà browser/proxy quan sát trên mạng. Thời gian xử lý Tomcat không gồm toàn bộ độ trễ DNS, TLS handshake với client ngoài, hàng đợi tại proxy hay thời gian browser render. Khi có streaming, async request hoặc sendfile, cần đánh giá chính xác điểm kết thúc mà Valve ghi thời gian.

### 6.1. Dùng đơn vị explicit cho dashboard

Ví dụ cho Tomcat 10.1/11:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs" prefix="latency_access" suffix=".log"
       pattern="%{begin:msec}t %a %m %U %s %B %{ms}T %F %I" />
~~~

`%{begin:msec}t` là timestamp đầu request dưới dạng milliseconds epoch. `%{ms}T` là elapsed time theo milliseconds. `%F` là thời gian tới commit response theo milliseconds. Khi nạp vào log pipeline, gắn tên trường có đơn vị như `duration_ms` và `commit_ms`; không lưu một cột chung tên `duration` mơ hồ.

Một request đang chờ service/DB lâu có thể có `%F` gần `%{ms}T` nếu response được commit muộn. Ngược lại, streaming có thể commit response sớm, nhưng kéo dài thời gian hoàn tất. Dựa vào số liệu thật và backend traces để giải thích.

## 7. Timestamp: bắt đầu, kết thúc, timezone và đổi định dạng

Tomcat hỗ trợ thêm timestamp tùy chỉnh:

| Token | Ý nghĩa |
|---|---|
| `%t` | Timestamp CLF, ví dụ `[28/Nov/2026:15:23:07 +0700]` |
| `%{msec}t` | Milliseconds từ Unix epoch, mặc định thời điểm kết thúc request |
| `%{begin:msec}t` | Milliseconds epoch khi bắt đầu request |
| `%{end:msec}t` | Milliseconds epoch khi kết thúc request |
| `%{yyyy-MM-dd'T'HH:mm:ss.SSSZ}t` | Thời gian được định dạng theo `SimpleDateFormat` của Java |
| `%{begin:yyyy-MM-dd'T'HH:mm:ss.SSSZ}t` | Tương tự nhưng chọn thời điểm bắt đầu request |

Các kiểu đặc biệt `sec`, `msec`, `msec_frac` **không được trộn với SimpleDateFormat trong một token**. Nếu cần hai thời điểm, thêm hai token riêng biệt và định nghĩa tên cột tường minh:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       pattern="%{begin:msec}t %{end:msec}t %m %U %s %{ms}T" />
~~~

Một bản ghi có thể mô tả request **bắt đầu trước nửa đêm nhưng kết thúc sau nửa đêm**; ngày trong file log phụ thuộc cấu hình rotation và thời điểm Tomcat ghi file, không được coi là timestamp bắt đầu request. Cần bảo toàn timezone offset hoặc chuẩn hóa tất cả bản ghi sang UTC trong pipeline phân tích.

`locale` ảnh hưởng một số timestamp được format tường minh; timestamp CLF được Tomcat định dạng theo `en_US`. `fileDateFormat` của tên file sử dụng quy tắc riêng được Tomcat mô tả là cố định theo locale en_US. Đừng đổi múi giờ hệ điều hành rồi giả định mọi log consumer đều hiểu giống nhau.

## 8. Truy cập header, cookie và attribute trong pattern

Ngoài token một ký tự, AccessLogValve có cú pháp `%{xxx}X` với `xxx` là tên header/attribute hoặc đơn vị:

| Token | Nguồn dữ liệu | Ví dụ có mục đích |
|---|---|---|
| `%{X-Request-ID}i` | HTTP request header client → server | Correlation ID **đã được chuẩn hóa/xác minh** |
| `%{X-Request-ID}o` | HTTP response header server → client | Correlation ID do proxy/ứng dụng phát |
| `%{User-Agent}i` | Header inbound | Client agent, có thể chứa PII/dữ liệu giả mạo |
| `%{Location}o` | Header outbound | Debug redirect, nhưng có thể chứa token/PII |
| `%{JSESSIONID}c` | Cookie session | **Không log trong production** |
| `%{tenant}r` | ServletRequest attribute tên `tenant` | Không tự log nếu giá trị là dữ liệu nhạy cảm |
| `%{cartId}s` | HttpSession attribute tên `cartId` | Không nên log state cá nhân |
| `%{remote}a` | Effective remote address | Có thể được xử lý qua proxy trust policy |
| `%{peer}a` | Địa chỉ TCP/AJP peer kết nối tới Tomcat | Hữu ích phân biệt proxy với client |
| `%{ms}T` | Elapsed time | Dùng đơn vị mili giây rõ ràng |
| `%{c}L` | Connection identifier | Không mặc định là request ID độc nhất |

Ở hệ thống có tracing, một ID tương quan có thể được lấy từ `traceparent` (W3C Trace Context) hoặc header ID do edge proxy cấp. Không coi mọi giá trị `X-Request-ID` do client gửi là đáng tin: cần giới hạn độ dài/ký tự, tránh dùng làm quyền truy cập hay làm nhãn metric có cardinality vô hạn.

### 8.1. Mẫu correlation ID được kiểm soát

Ví dụ **hạn chế thông tin nhạy cảm** cho Tomcat 10.1/11:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="catalog_access"
       suffix=".log"
       pattern="%{begin:msec}t %a %m %U %s %B %{ms}T %{X-Request-ID}o" />
~~~

Trong ví dụ, ứng dụng hoặc proxy có thể thêm `X-Request-ID` đã tạo và kiểm soát vào response. Nếu không có header này, log ghi giá trị thiếu theo quy tắc implementation. Để tương quan request với application logs, phải bảo đảm cùng một ID được truyền tới logging context (MDC) ở code ứng dụng và được reset sau request để không lẫn giữa các worker thread.

Mẫu trên cố ý **không** dùng `%q`, `%r`, `%S`, `%{Cookie}i` hoặc `%{Authorization}i`. Tuy nhiên, bản thân `%U` vẫn có thể chứa email, mã đơn hàng, token trong path nếu thiết kế URL không an toàn; pattern không tự động ẩn các path segment nhạy cảm.

### 8.2. Output ví dụ

Với request giả lập:

~~~http
GET /catalog/products HTTP/1.1
Host: app.example.test
~~~

Mẫu có thể tạo dòng minh họa:

~~~text
1795850587000 192.0.2.10 GET /catalog/products 200 5321 127 rq-7c12ab
~~~

Ở đây `127` là **mili giây** vì dùng `%{ms}T`, không phải micro giây. Các giá trị hoàn toàn giả lập, không phải log thật từ hệ thống nào.

## 9. Access log khi Tomcat đứng sau reverse proxy

Mô hình production thường là:

~~~text
Browser 203.0.113.10
      |
      | HTTPS
      v
Reverse proxy 10.50.0.5
      |
      | HTTP nội bộ + X-Forwarded-* do proxy chuẩn hóa
      v
Tomcat 10.50.0.11
      |
      v
AccessLogValve
~~~

Nếu không có cấu hình proxy-aware, `%a` có thể là `10.50.0.5` (proxy), không phải IP browser. Một số hệ thống muốn log **cả IP client đã xác minh và IP peer thực**, nhưng tuyệt đối không được đọc `X-Forwarded-For` thô từ client rồi gán nó thành IP đáng tin.

### 9.1. RemoteIpValve + requestAttributesEnabled

Ví dụ trong **Host** của Tomcat 10.1/11 khi chỉ tin proxy `10.50.0.5`:

~~~xml
<Host name="app.internal.example.test" appBase="webapps">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           internalProxies="10.50.0.5/32"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           protocolHeaderHttpsValue="https" />

    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="app_access"
           suffix=".log"
           requestAttributesEnabled="true"
           pattern="%{begin:msec}t %a %{peer}a %m %U %s %{ms}T" />
</Host>
~~~

Đoạn trên **chỉ minh họa hai Valve trong một Host đã có**. Đừng tạo Host trùng tên hoặc copy toàn bộ cấu hình vào instance không khớp Host/Engine thực. `RemoteIpValve` có thể đặt request attributes như `org.apache.catalina.AccessLog.RemoteAddr`, còn `AccessLogValve` phải được cấu hình `requestAttributesEnabled="true"` để dùng những giá trị đó cho các trường hỗ trợ.

Điểm bảo mật bắt buộc là **proxy đầu tiên trong trust chain phải xóa/ghi đè forwarded headers do client bên ngoài tự gửi**. Ở Tomcat 11, cấu hình `internalProxies` nhận CIDR; cần kiểm tra cú pháp tương ứng khi chạy Tomcat 9/nhánh cũ. Danh sách mạng nội bộ mặc định có thể rộng hơn topology tin cậy; không để mặc định nếu những mạng đó có client không tin cậy.

### 9.2. Phân biệt ba địa chỉ

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Client IP đã được proxy xác minh | `203.0.113.10` | Khách gửi request ngoài Internet |
| Connection peer vào Tomcat | `10.50.0.5` | Proxy trực tiếp mở kết nối tới Connector |
| Local Tomcat address | `10.50.0.11` | Interface của Connector nhận request |

Khi cấu hình đúng, có thể log `%a` cho client đã được suy ra từ trusted proxy metadata và `%{peer}a` để quan sát hop kết nối thật. Nếu source là AJP hoặc có nhiều lớp proxy, kết quả có thể khác tùy cách metadata được chuyển tiếp; đối chiếu với log của từng proxy và kiểm tra spoofing có kiểm soát ở staging.

### 9.3. Không chỉ thêm %{X-Forwarded-For}i

Mẫu:

~~~text
%{X-Forwarded-For}i
~~~

chỉ ghi **chuỗi header request**; không xác minh IP nào thuộc proxy tin cậy hay việc client đã giả mạo header. Dùng chuỗi này làm IP trong audit, IP allowlist, fraud detection hoặc rate limit có thể dẫn đến quyết định bảo mật sai. Muốn IP client đáng tin, phải xử lý trust chain ở edge và Tomcat, không giải quyết bằng token log.

## 10. Mẫu riêng cho phân tích lỗi và latency

Một access log nên đủ thông tin để trả lời:

- Bao nhiêu request trả 4xx/5xx theo path và method?
- Endpoint nào có p95/p99 cao?
- Request bị lỗi tập trung trên node/Host nào?
- Lỗi phát sinh trước servlet, trong Tomcat, tại proxy hay ở database?
- Trường hợp client ngắt kết nối có pattern gì?

Mẫu gợi ý cho Tomcat 10.1/11:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="service_access"
       suffix=".log"
       pattern="%{begin:msec}t %v %a %{peer}a %m %U %s %B %{ms}T %F %I %X %{X-Request-ID}o"
       requestAttributesEnabled="true" />
~~~

Nên đặt log parser theo **vị trí cột rõ ràng** hoặc chuyển sang JSON để tránh lỗi khi có các trường chứa dấu cách. Nếu log `%U` có path phức tạp/encoded data, kiểm tra parser đúng quy tắc escape của Tomcat. Đừng tính p95 chỉ từ log của các request thành công: những request timeout và request bị từ chối cũng ảnh hưởng trải nghiệm.

### 10.1. Hiểu %X: trạng thái kết nối

Theo tài liệu, `%X` có ba trạng thái:

- `X`: connection đã abort trước khi response hoàn tất.
- `+`: connection có thể được keep alive sau response.
- `-`: connection sẽ bị đóng khi response gửi xong.

`%X` không phải HTTP status code, không phải số lần retry của LB và không phải kết quả ping mạng. Một request HTTP 200 vẫn có thể có client disconnect tùy thời điểm/streaming; cần đối chiếu proxy logs và application logs.

### 10.2. %I và thread dump

`%I` là tên thread xử lý request. Khi nghi ngờ nghẽn worker, có thể tìm các thread name xuất hiện thường xuyên trong log chậm, rồi so sánh với `jcmd Thread.print`/thread dump ở thời điểm vấn đề xảy ra. Tên thread được tái sử dụng cho nhiều request; nó **không phải request ID bất biến** và không đủ để nối một request đã kết thúc với một thread dump lấy rất lâu sau đó.

## 11. Conditional logging: conditionIf và conditionUnless

Tomcat hỗ trợ ghi log có điều kiện dựa trên request attribute:

| Thuộc tính Valve | Khi nào ghi dòng access log? |
|---|---|
| `conditionIf="auditThis"` | Chỉ ghi khi `ServletRequest.getAttribute("auditThis") != null` |
| `conditionUnless="skipAccessLog"` | Chỉ ghi khi attribute `skipAccessLog` bằng `null` |
| `condition="skipAccessLog"` | Alias cũ tương đương `conditionUnless` |

Ví dụ mục đích **lab**: bỏ log những request health endpoint từ một nguồn tin cậy để giảm lượng log. Trong Context hoặc Host đã cấu hình:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="app_access"
       suffix=".log"
       conditionUnless="skipAccessLog"
       pattern="%a %m %U %s %{ms}T" />
~~~

Một Filter của ứng dụng chạy trên Tomcat 10.1/11 có thể đặt attribute:

~~~java
package com.example.catalog.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import java.io.IOException;

@WebFilter(urlPatterns = "/health/ready")
public final class SuppressLabHealthAccessLog implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        // Chỉ dùng trong lab có chính sách quan sát thay thế.
        request.setAttribute("skipAccessLog", Boolean.TRUE);
        chain.doFilter(request, response);
    }
}
~~~

Tomcat kiểm tra **request attribute**, không phải header `skipAccessLog` client gửi. Request bị từ chối **trước khi vào Filter** không có attribute này và vẫn có thể được log theo cơ chế của container. Nếu ứng dụng dùng dispatcher/async đặc biệt, phải kiểm thử đường đi Filter và thời điểm ghi log.

**Cảnh báo:** loại bỏ health requests có thể che giấu scanning, DoS hoặc lỗi readiness thực. Trong production, nên mặc định **ghi toàn bộ** request quan trọng, hoặc chỉ bỏ một loại rất hẹp khi vẫn có log proxy/metric đáng tin. `conditionIf` càng dễ vô tình bỏ sót mọi request nếu application không set attribute; cần test trường hợp bình thường, lỗi và reject.

## 12. Rotation và retention: tránh đầy đĩa

Access logs có thể tăng rất nhanh ở hệ thống có nhiều request. Với một dòng trung bình khoảng 220 byte và 2.000 request/giây:

~~~text
2.000 request/s × 220 byte/line = 440.000 byte/s
≈ 38 GB/ngày (decimal, chỉ ví dụ, chưa tính log khác).
~~~

Nếu áp dụng retention 14 ngày, cần dự trù hàng trăm GB cho một node nếu không compress/forward/xóa theo chính sách. Con số thực tế phải đo, vì `combined`, Referer/User-Agent, custom headers và path dài có thể làm line size lớn hơn.

### 12.1. Xoay file theo ngày hoặc giờ

Tomcat mặc định `rotatable=true` và `fileDateFormat=".yyyy-MM-dd"`. Ví dụ:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access"
       suffix=".log"
       fileDateFormat=".yyyy-MM-dd.HH"
       rotatable="true"
       maxDays="7"
       pattern="%a %m %U %s" />
~~~

Với định dạng này, Tomcat đổi file khi phần giờ của timestamp thay đổi. `maxDays` giới hạn tuổi các file đã được xoay mà Tomcat chịu trách nhiệm quản lý; nó không có nghĩa file đang mở sẽ bị cắt xuống kích thước giới hạn. Không dựa vào `maxDays=-1` (mặc định giữ vô hạn) nếu hệ thống có giới hạn disk nghiêm ngặt.

### 12.2. renameOnRotate

- `renameOnRotate=false` (mặc định): active file đã có ngày trong tên, ví dụ `access.2026-11-28.log`; khi sang ngày khác thì đóng/mở file mới.
- `renameOnRotate=true`: active file có tên ổn định như `access.log`, đến lúc rotate Tomcat mới rename nó để gắn timestamp.

Nếu log collector/sidecar tail theo đường dẫn cụ thể, hai chế độ này có tác động khác nhau. Kiểm tra collector có theo dõi file rename/rotation inode hay không, có đọc trùng hoặc mất dòng khi chuyển ngày hay không.

### 12.3. Tomcat rotation và logrotate của OS

Đừng để cả Tomcat và external `logrotate` tùy tiện rename/xóa **cùng file active** mà không thiết kế cơ chế reopen. Nếu collector hoặc tool ngoài chuyển tên file nhưng Tomcat tiếp tục ghi vào file handle cũ, log có thể bị xem như “mất” dù process vẫn ghi.

`checkExists` ở AccessLogValve là một thuộc tính có thể kiểm tra sự tồn tại của file trước khi ghi, hỗ trợ một số tình huống quản lý file ngoài, nhưng không giải quyết tự động mọi race giữa writer, rotator và collector. Dùng giải pháp rotation/retention do một thành phần chịu trách nhiệm và thử nghiệm khi node có tải.

### 12.4. Quyền truy cập và ổ đĩa

Thư mục log phải được tạo/ghi bởi tài khoản OS chạy Tomcat, không nằm trong `webapps` hoặc thư mục static của WAR. Giới hạn quyền đọc log và backup vì chứa IP, đường dẫn có thể nhận diện người dùng, thời điểm và dữ liệu request. Theo dõi free disk/inode; disk đầy có thể làm AccessLogValve ngừng ghi hoặc ứng dụng/container gặp lỗi khác.

## 13. Logging trong container/Kubernetes và collector

Trong container, phần lớn ứng dụng ghi stdout/stderr để runtime thu gom; `AccessLogValve` lại **mặc định ghi file trong `CATALINA_BASE/logs`**, không tự được đưa vào stdout chỉ vì JULI log nằm trên console. Phải có kế hoạch:

- Gắn volume đủ quyền và dung lượng cho file access log, với lifecycle phù hợp.
- Dùng agent/sidecar/collector tail file rồi gửi về hệ thống lưu trữ trung tâm, bảo đảm nhận rotation/rename.
- Hoặc dùng cơ chế đã được kiểm thử để chuyển access log tới stdout/stderr nếu platform yêu cầu, **không** mặc định coi stdout là đích mặc nhiên của AccessLogValve.
- Gắn nhãn instance/pod/Host/Context ở **pipeline**, tránh nhồi nhãn có cardinality cao vào mỗi URL raw.
- Thiết kế backpressure và behavior khi log collector không sẵn sàng để tránh lấp disk.

Không nhầm `catalina.out` với file access log. `catalina.out` thường là kết quả redirect console trong một số launch scripts trên Unix, không phải output chuẩn thống nhất cho mọi hình thức chạy Tomcat, đặc biệt systemd service/Windows service/container.

## 14. Structured access log: Extended và JSON

Tomcat còn có các Valve khác cùng mục đích access logging:

### 14.1. ExtendedAccessLogValve

`ExtendedAccessLogValve` ghi theo định dạng mở rộng kiểu W3C, dùng tên token khác `AccessLogValve`:

~~~xml
<Valve className="org.apache.catalina.valves.ExtendedAccessLogValve"
       directory="logs"
       prefix="w3c_access"
       suffix=".log"
       pattern="date time c-ip cs-method cs-uri-stem sc-status time-taken-ms" />
~~~

Một số token đặc trưng:

- `date` và `time`: ngày/giờ GMT.
- `c-ip`: client IP.
- `cs-method`: HTTP method.
- `cs-uri-stem`: URL path.
- `sc-status`: response status.
- `time-taken-ms`: elapsed time theo milliseconds.

Đây là cú pháp **W3C Extended**, không hoán đổi với chuỗi `%a %m %U %s` của AccessLogValve mặc định. Tài liệu Tomcat 11 liệt kê thêm `time-taken-us`, `cs-uri-query`, header và một số giá trị app-specific. Cân nhắc tránh query string để bảo vệ dữ liệu.

### 14.2. JsonAccessLogValve

Trong Tomcat 10.1/11 có `org.apache.catalina.valves.JsonAccessLogValve`, sử dụng **cùng kiểu pattern tokens** như AccessLogValve nhưng ghi JSON objects:

~~~xml
<Valve className="org.apache.catalina.valves.JsonAccessLogValve"
       directory="logs"
       prefix="access_json"
       suffix=".json"
       pattern="%a %m %U %s %D %{X-Request-ID}o"
       buffered="true" />
~~~

Với JSON Valve, token `%s` có key `statusCode`, `%U` có key `path`, `%m` có key `method`, `%D` có key `elapsedTime`; header outbound có thể được đưa vào object `responseHeaders`. `%D` trên Tomcat 10.1/11 là **micro giây**, nên collector phải đổi đơn vị sang mili giây khi cần. **Văn bản literal ngoài pattern tokens bị bỏ qua**. Đây không phải hệ thống cho phép tự đặt key tùy ý bằng cách thêm chữ `status=` hoặc dấu ngoặc JSON quanh token.

Ví dụ hình dạng bản ghi JSON giả lập (tên/trị và cấu trúc còn phụ thuộc version):

~~~json
{
  "remoteAddr": "192.0.2.10",
  "method": "GET",
  "path": "/catalog/products",
  "statusCode": "200",
  "elapsedTime": "127000",
  "responseHeaders": {
    "X-Request-ID": "rq-7c12ab"
  }
}
~~~

**Không copy sample trên làm JSON schema bất biến**; đối chiếu output thực tế, kiểu dữ liệu và key của chính bản Tomcat đích trước khi tạo dashboard/parser. Ví dụ `127000` biểu diễn **127 ms** theo đơn vị micro giây của `%D` trên Tomcat 10.1/11, không phải 127.000 ms. Nếu hệ thống log pipeline cần schema cố định lâu dài, phải version hóa parser và kiểm thử sau upgrade.

### 14.3. Chọn dạng log theo mục đích

| Dạng | Dễ đọc thủ công | Dễ parse máy | Ghi chú |
|---|---|---|---|
| `common` / `combined` | Cao | Khá, nếu parser CLF chuẩn | Dễ chứa URI/query, Referer/UA nhạy cảm |
| Custom text pattern | Cao nếu ít cột | Cần schema cột rõ ràng | Chủ động chọn fields; chú ý escape/field delimiter |
| Extended/W3C | Khá | Tốt với parser W3C | Token và quy tắc khác custom text |
| JSON Access Log | Trung bình | Tốt với JSON pipeline | Chọn tokens, không nhét text literal làm key |

Không giả định JSON tự làm sạch thông tin nhạy cảm. Nếu chọn `%S`, `%q` hay `%{Authorization}i`, giá trị nhạy cảm vẫn có thể bị ghi dưới dạng JSON.

## 15. Bảo mật access logs và dữ liệu cá nhân

**Access log là dữ liệu vận hành nhưng vẫn có thể là dữ liệu nhạy cảm.** Các trường tưởng chừng vô hại như URL path, IP và User-Agent khi kết hợp timestamp có thể cho phép suy ra hành vi hoặc nhận diện thiết bị/người dùng.

### 15.1. Không log các giá trị sau theo mặc định

| Nguồn | Ví dụ token/cách ghi | Rủi ro |
|---|---|---|
| Session ID | `%S`, `%{JSESSIONID}c`, `%{Cookie}i` | Chiếm quyền phiên nếu ID còn hiệu lực |
| Authorization header | `%{Authorization}i` | Lộ Bearer token, Basic credential |
| Set-Cookie response | `%{Set-Cookie}o` | Lộ session/token do server cấp |
| Query string | `%q`, `%r` với URL chứa query | Lộ reset token, email, OAuth code |
| Referer | `combined` hoặc `%{Referer}i` | Có thể lộ URL của trang trước chứa dữ liệu |
| User/session attributes | `%{xxx}s` và `%{xxx}r` | Lộ dữ liệu nghiệp vụ/PII |
| URL path chứa secret | `%U` nếu ứng dụng đặt token trong path | Trích xuất secret từ log dù không có `%q` |

Tomcat escape một số ký tự nguy hiểm trong các trường log (như quote, newline, control characters), giúp giảm rủi ro phá định dạng log, nhưng **escaping không phải redaction và không chứng minh dữ liệu đã an toàn để lưu**. Một token thật vẫn là token thật sau khi escape.

### 15.2. Nguyên tắc thu thập tối thiểu

1. Chọn mục tiêu log: incident response, SLA, capacity, audit; không ghi “mọi thứ” chỉ vì dễ.
2. Tránh query/header/cookie raw nếu không có lý do thật sự đã được đánh giá.
3. Dùng URL template/route name có cardinality thấp ở analytics nếu có thể, thay vì lưu toàn bộ ID trong path.
4. Bảo vệ quyền file, collector, kho lưu trữ, backup, export và quyền tìm kiếm log.
5. Đặt retention phù hợp chính sách và có phương án xóa dữ liệu theo nghĩa vụ áp dụng.
6. Kiểm tra redaction ở **mọi hop**: browser, LB, Tomcat, application log, trace, APM và log shipping.
7. Dùng correlation ID ngắn, không chứa thông tin định danh người dùng; không dùng ID đó làm token xác thực.

Khi điều tra sự cố cần log nhạy cảm tạm thời, ưu tiên môi trường cô lập và bật theo khung thời gian có phê duyệt, kiểm soát truy cập, sau đó tắt và xử lý dữ liệu theo chính sách.

## 16. Phân tích log: điều gì đo được và điều gì không?

Access log hữu ích để tính:

- Request rate theo HTTP status, method hoặc endpoint nếu đường dẫn được chuẩn hóa.
- Tỷ lệ HTTP 5xx/4xx theo node và thời gian.
- Phân bố duration để ước lượng p50/p95/p99 của những request **đã ghi nhận**.
- Volume response body tương đối, giúp phát hiện bất thường lưu lượng.
- Dấu hiệu client abort thông qua `%X`.
- Một phần hành vi retry/route nếu đã log ID/node và có log proxy tương quan.

Nó **không tự cung cấp**:

- Root cause database query chậm, stack trace exception hay câu lệnh SQL.
- Toàn bộ thời gian client DNS/TLS, mạng/queue ở LB hoặc browser render.
- Số user online chính xác chỉ từ IP/session.
- Những request chưa từng tới Tomcat hoặc đã bị proxy chặn.
- Dữ liệu request bị mất khi process crash/buffer chưa flush hoặc log collector gián đoạn.

### 16.1. Ví dụ tính lỗi 5xx từ JSON đã chuẩn hóa

Khi hệ thống collector đã chuẩn hóa bản ghi thành object có `statusCode` và `path`, có thể dùng `jq` trong lab:

~~~bash
# Chỉ chạy với dữ liệu JSON log đã được cho phép xử lý.
# Dùng tonumber vì parser/source có thể lưu statusCode dạng string.
jq -r 'select((.statusCode | tonumber) >= 500) | .path' access.json
~~~

Đây là ví dụ đọc file log đã có. Nó không sửa cấu hình Tomcat hay tạo metric production. Muốn xác định tỷ lệ lỗi, phải chia số request lỗi cho **tổng số request tương ứng trong cùng khoảng thời gian** và dùng đúng phạm vi Host/Context; đừng đếm hai lần proxy log và Tomcat log.

### 16.2. p95 không thể đọc từ một dòng

`%{ms}T` là duration của một request. p95 là **thống kê phân vị** trên tập hợp nhiều request trong một cửa sổ thời gian xác định. Phải xử lý histogram/distribution đủ mẫu, phân loại endpoint và trạng thái nếu cần. Không gọi một request 950 ms là p95 nếu chưa có tập phân bố.

## 17. Chẩn đoán lỗi logging thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có file access log | Valve chưa gắn đúng Host/Context, directory sai, quyền ghi | Kiểm tra `server.xml`/Context có hiệu lực, `CATALINA_BASE` và startup log |
| File nằm “sai chỗ” | Nhầm `CATALINA_HOME` với `CATALINA_BASE` | Kiểm tra instance BASE và directory tuyệt đối/tương đối |
| Dòng xuất hiện trễ | `buffered=true` hoặc collector chưa flush/tail | Kiểm tra sau request hoàn tất và collector lag |
| Một request có hai dòng | Cả Engine và Host/Context đều có AccessLogValve | Xem vị trí tất cả Valve của đường đi (trong phạm vi được phép) |
| Log chỉ thấy IP LB | Chưa xử lý trusted forwarded headers | Kiểm tra RemoteIpValve và requestAttributesEnabled |
| Log thấy IP client có thể giả mạo | Tin `X-Forwarded-For` từ nguồn untrusted | Kiểm tra edge header sanitization, proxy allowlist |
| Duration tăng 1.000 lần sau upgrade | `%D` đổi ms (Tomcat 9) sang µs (Tomcat 10+) | Chuẩn hóa unit/parser, ưu tiên `%{ms}T` khi hỗ trợ |
| Log không có 400 request bất thường | Context log không thấy request bị reject sớm | Kiểm tra Engine/default Host access log và proxy |
| Log không có health requests | `conditionUnless` hoặc Filter đã đặt attribute | Kiểm tra điều kiện, cân nhắc audit/proxy logs |
| Dòng có `???X???` | Pattern token không được hỗ trợ hoặc gõ sai | Kiểm tra tài liệu Valve đúng version |
| File ngày hiện tại không đúng tên | `fileDateFormat`, `rotatable`, `renameOnRotate` | Kiểm tra current file/rotated file và timezone |
| Disk đầy do logs | `maxDays=-1`, collector chậm, duplicate logs | Đo disk/inode, rotation/retention/compression |
| Parser cột bị lệch | Pattern đổi hoặc giá trị trường chứa dấu cách/escape | Version schema, dùng JSON/W3C nếu phù hợp |
| JSON thiếu key tùy chọn | Header/attribute không có hoặc pattern khác | Kiểm tra JsonAccessLogValve và output thật |
| Không có stack trace trong access log | AccessLogValve chỉ ghi access data | Xem JULI, application logs, tracing và error response |
| Log bị mất sau rename ngoài Tomcat | Rotator/collector tranh chấp writer/active file | Chỉ định một chiến lược rotation rồi test dưới tải |

### 17.1. Quy trình điều tra từng lớp

1. Ghi rõ Tomcat version, JVM, instance, `CATALINA_BASE`, Host và Context cần quan sát.
2. Xác định đang đọc **AccessLogValve**, JULI, proxy log hay stdout; đừng chỉ tìm mọi file chứa chữ “access”.
3. Kiểm tra Valve nằm ở Engine/Host/Context phù hợp và có bị duplicate/ghi chung file không.
4. Đối chiếu `directory + prefix + fileDateFormat + suffix` và quyền file/volume.
5. Gửi request test có method/path/status biết trước; xác minh nhận log **sau khi request kết thúc**.
6. Với proxy, đối chiếu IP peer, header trust chain và `requestAttributesEnabled`.
7. Với dashboard, kiểm tra token/đơn vị `%D`, `%T`, `%{ms}T` và thời điểm timestamp.
8. Với log thiếu, kiểm tra `conditionIf/Unless`, lỗi bị reject sớm, buffered output và collector.
9. Kiểm tra token nhạy cảm, retention và quyền truy cập sau khi sửa pattern.
10. Chạy smoke/load test có kiểm soát trước khi áp dụng thay đổi vào fleet.

## 18. Lab: tạo access log và phân tích kết quả

**Chuẩn bị:** một instance Tomcat 10.1/11 trong lab với Context `/catalog`, một endpoint trả 200, một endpoint trả 404 và quyền đọc file dưới `CATALINA_BASE/logs`. Không dùng dữ liệu người dùng thật, session token thật hoặc endpoint quản trị production.

### 18.1. Bước 1 — Bật pattern an toàn

Thêm hoặc chỉnh `AccessLogValve` hiện có trong Host:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="lab_access"
       suffix=".log"
       pattern="%{begin:msec}t %a %m %U %s %B %{ms}T %I"
       rotatable="true"
       maxDays="3" />
~~~

Khởi động lại instance lab phù hợp sau thay đổi cấu hình cấp Host. Trước khi start, chạy `configtest` nếu có script được cài:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

`configtest` chỉ kiểm tra một số lỗi cấu hình; không bảo đảm file access log đã được ghi, đúng IP hoặc đúng field. Cần kiểm tra bằng request thật.

### 18.2. Bước 2 — Tạo traffic giả lập

~~~bash
# Ví dụ HTTP trên localhost lab; production nên dùng HTTPS.
curl -i http://localhost:8080/catalog/health
curl -i http://localhost:8080/catalog/not-found
curl -i -X HEAD http://localhost:8080/catalog/health
~~~

Tùy endpoint/Servlet mapping, request `HEAD` có thể có response status/byte count khác GET. Kiểm tra log file có ba bản ghi tương ứng hay không và duration là milliseconds. Không kiểm tra bằng cách giả định một lần `curl` luôn tạo chính xác một request nếu client gặp redirect hoặc retry.

### 18.3. Bước 3 — Đọc log mà không làm lộ dữ liệu

~~~bash
# Thay bằng tên file ngày hiện tại thật.
tail -n 20 "$CATALINA_BASE/logs/lab_access.2026-11-28.log"
~~~

Ví dụ tên file trong lệnh dựa theo ngày lab minh họa, không phải ngày thực tế bắt buộc. Chọn file thực sự đang active. Quan sát `timestamp, IP, method, path, status, bytes, duration_ms, thread` và ghi lại cách mapping từng cột.

### 18.4. Bước 4 — Thử proxy và rotation

1. Đặt một reverse proxy lab nhận request từ client, kết nối tới Tomcat bằng private IP.
2. Trước RemoteIpValve, ghi nhận `%a` có thể là địa chỉ proxy.
3. Cấu hình trust chain chỉ chấp nhận proxy lab; bật `requestAttributesEnabled=true`; so sánh `%a` và `%{peer}a`.
4. Gửi header `X-Forwarded-For` giả mạo từ client **trong lab**; xác minh edge proxy đã chuẩn hóa và Tomcat không tin IP giả.
5. Thử `pattern="common"` rồi `combined` với URL **không có dữ liệu nhạy cảm**, nhận diện trường nào chứa header và query.
6. Thử thay `fileDateFormat` sang theo giờ và kiểm tra log collector xử lý file mới/rename đúng.
7. Đối chiếu `%D` và `%{ms}T` trên Tomcat 10.1/11 để xác nhận hệ số 1.000; không dùng Tomcat 9 làm căn cứ cho cùng đơn vị.
8. Khôi phục pattern tối giản, retention và quyền file trước khi kết thúc.

Kết quả mong đợi là một **bảng field mapping có đơn vị**, file logs có thể rotate, client IP đã được xử lý tin cậy và không có session/token/PII bị ghi vào access log.

## 19. Checklist production

- [ ] AccessLogValve được đặt ở đúng Engine/Host/Context; không ghi trùng do nhiều Valve ngoài dự kiến.
- [ ] Mỗi Valve có output file/path riêng, quyền ghi hợp lệ và disk/inode monitoring.
- [ ] `pattern` có field mapping và unit rõ ràng; không copy `%D` giữa Tomcat 9 với 10+/11 mà không đổi đơn vị.
- [ ] Các field tối thiểu gồm timestamp, method, path, status và latency được cân nhắc theo nhu cầu.
- [ ] Không ghi `JSESSIONID`, `Cookie`, `Authorization`, `Set-Cookie` hoặc URL/query chứa token theo mặc định.
- [ ] Nếu có reverse proxy, header được chuẩn hóa ở edge; RemoteIpValve có whitelist chính xác và AccessLogValve sử dụng `requestAttributesEnabled=true` khi cần.
- [ ] Client IP và connection peer không bị nhầm với nhau, đặc biệt khi có AJP/HTTP proxy nhiều hop.
- [ ] `fileDateFormat`, `rotatable`, `renameOnRotate`, `maxDays` và collector xử lý rotation đúng.
- [ ] Không để Tomcat và external logrotate cùng đổi tên active log mà không có thiết kế.
- [ ] Access log file không nằm trong webapp directory hoặc public static content.
- [ ] Retention, quyền đọc, mã hóa storage/backup và chính sách bảo vệ dữ liệu đã được thống nhất.
- [ ] Conditional logging chỉ được dùng có chủ đích; request quan trọng và lỗi vẫn có evidence đủ.
- [ ] Trên container, access log thật sự được thu gom dù JULI đã ghi ra stdout.
- [ ] Dashboard phân loại field/status và tránh double-count request giữa proxy và Tomcat.
- [ ] Theo dõi log shipping lag, dropped events, file permissions và dung lượng lưu trữ.
- [ ] Pattern đã được kiểm thử khi Tomcat/JDK/proxy nâng version, với request 2xx/4xx/5xx và khi connection abort.
- [ ] Có runbook ghép access log với application logs, trace và proxy metrics qua correlation ID an toàn.

## 20. Những điểm cần nhớ

- `AccessLogValve` ghi metadata truy cập HTTP theo `pattern` ở pipeline Catalina; nó **không dùng JULI** để ghi file access log.
- Đặt Valve ở Engine, Host hay Context quyết định phạm vi quan sát; request bị reject sớm có thể cần xem log tầng rộng hơn.
- `common` và `combined` tiện đọc nhưng dễ ghi request line, Referer/User-Agent có dữ liệu nhạy cảm; custom pattern tối giản thường an toàn hơn.
- `%D` có **đơn vị mili giây trên Tomcat 9**, **micro giây trên Tomcat 10+/11**; có thể dùng `%{ms}T` để minh thị milliseconds trên phiên bản hỗ trợ.
- `%F` là thời gian tới commit response, không tự đồng nhất với TTFB mà client nhìn thấy.
- Phía sau proxy, `%a` chỉ đáng tin khi chain forwarded headers và `RemoteIpValve` được cấu hình/kiểm chứng; `%{X-Forwarded-For}i` thô chỉ là nội dung header.
- `buffered`, file rotation, retention và log collector có tác động tới tính đầy đủ của nhật ký.
- `conditionIf`/`conditionUnless` dùng request attributes để lọc bản ghi, nhưng có thể che khuất điều tra sự cố nếu dùng quá rộng.
- `ExtendedAccessLogValve` và `JsonAccessLogValve` hữu ích cho hệ thống cần W3C/JSON structured logs; vẫn phải kiểm soát PII và version parser.

## Tài liệu tham khảo

- [Apache Tomcat 11 — The Valve Component: Access Log Valve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 10.1 — The Valve Component: Access Log Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html)
- [Apache Tomcat 9 — The Valve Component (lưu ý %D/%T)](https://tomcat.apache.org/tomcat-9.0-doc/config/valve.html)
- [Apache Tomcat 11 — AccessLogValve API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/valves/AccessLogValve.html)
- [Apache Tomcat 11 — Proxies Support / RemoteIpValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Tomcat Configuration: Host](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)

Khi thiết kế access log có **trường, đơn vị, phạm vi và mức độ tin cậy rõ ràng**, bạn có thể nối request từ proxy tới Tomcat và ứng dụng, định vị điểm nghẽn hoặc lỗi production, đồng thời hạn chế rủi ro lộ session, token và thông tin cá nhân qua hệ thống logging.
