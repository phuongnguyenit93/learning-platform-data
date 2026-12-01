# Log header injection: ngăn HTTP header giả mạo dòng log và làm sai lệch dấu vết bảo mật

Một ứng dụng web thường ghi log để phát hiện lỗi, điều tra sự cố, theo dõi request và dựng bằng chứng kiểm toán. Ngoài timestamp, endpoint và HTTP status, nhiều hệ thống còn ghi **User-Agent**, **Referer**, **X-Forwarded-For**, **X-Request-ID**, **Forwarded** hoặc những header tùy chỉnh. Các giá trị này trông giống metadata kỹ thuật, nhưng phần lớn có thể do client hoặc một thành phần upstream tác động.

**Log header injection** xảy ra khi một giá trị HTTP header không tin cậy được đưa vào bản ghi log theo cách làm nó **thay đổi cấu trúc hoặc ý nghĩa của log**. Một chuỗi chứa CR/LF có thể làm log dạng dòng xuất hiện như nhiều sự kiện khác nhau. Các ký tự điều khiển, Unicode separators hoặc escape codes có thể làm sai cách hiển thị ở terminal, log viewer hoặc công cụ xử lý downstream. Nếu dữ liệu bị đưa vào một ngôn ngữ truy vấn, template hoặc HTML khác ở bước tiếp theo, rủi ro còn có thể chuyển thành loại injection mới.

Trong chương **Header và CRLF** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, bài học này tập trung vào **log forging/log injection từ HTTP headers**, phân biệt nó với **HTTP response splitting**, **request smuggling**, **XSS trong log viewer** và **lộ thông tin nhạy cảm do logging**. Bài học hướng dẫn thiết kế log có cấu trúc, kiểm soát tin cậy của proxy headers, xử lý control characters, giới hạn kích thước và kiểm thử để mỗi request không thể giả mạo sự kiện bảo mật khác.

> **Nguyên tắc cốt lõi:** HTTP headers là dữ liệu đầu vào; **không để header value quyết định ranh giới dòng, trường, cấp độ, timestamp hoặc danh tính của một log event**. Hãy dùng event schema do server sở hữu, chỉ ghi các header thật sự cần, kiểm tra loại/độ dài, encode các ký tự đặc biệt và bảo vệ log sink đến tận nơi hiển thị hoặc phân tích.

Các giá trị CRLF trong ví dụ được thể hiện **dưới dạng escape sequences**, sử dụng fixture local hoặc unit test do người học kiểm soát. Không cần gửi request bất thường tới hệ thống bên thứ ba để hiểu hoặc kiểm thử vấn đề.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích CR, LF, CRLF, log injection và vì sao header do client cung cấp vẫn là **untrusted data**.
- Phân biệt log forging với HTTP header injection, response splitting, request smuggling và DOM XSS.
- Chỉ ra luồng **client/proxy → header parser → application → logger → collector → SIEM/dashboard** và những ranh giới tin cậy ở từng bước.
- Nhận diện header thường bị lạm dụng: **User-Agent**, **Referer**, **X-Forwarded-For**, **Forwarded**, **X-Request-ID**, **X-Correlation-ID** và các custom headers.
- Giải thích vì sao **SLF4J parameterized logging** hoặc string formatting không tự làm sạch ký tự xuống dòng.
- Thiết kế **structured one-event-per-record logging** với timestamp/level/event type do server xác định.
- Escape/reject **CR/LF, C0/C1 controls, Unicode line separators và ANSI escape sequences** theo đúng đích log.
- Áp giới hạn số byte, chuẩn hóa kiểu, xử lý trường trùng lặp và chính sách header allowlist/redaction.
- Phân biệt việc kiểm soát **log record boundary** với việc bảo vệ **log viewer HTML**, công cụ SIEM truy vấn và xuất CSV.
- Xây dựng test oracle, unit tests và integration tests để phát hiện giả mạo dòng log mà không cần tải phá hoại.
- Viết checklist review cho Node.js, Python, Java, reverse proxy, observability pipeline và audit logs.

## 2. Log header injection là gì?

Giả sử một ứng dụng ghi log theo dạng text:

~~~text
2026-11-30T10:00:00Z INFO request path=/search ua=Browser/1.0 status=200
~~~

Đoạn code phía ứng dụng:

~~~javascript
// KHÔNG AN TOÀN nếu rawUserAgent chứa ký tự điều khiển.
logger.info(
  "request path=" + req.path +
  " ua=" + rawUserAgent +
  " status=200"
);
~~~

Nếu nguồn dữ liệu có thể chứa một ký tự newline thực, một **log event** có thể được ghi thành hai dòng. Ví dụ, giá trị giả lập dưới dạng JavaScript string literal:

~~~javascript
const rawUserAgent =
  "Browser/1.0\r\n2026-11-30T10:00:01Z INFO security login=success user=admin";
~~~

Khi được nối trực tiếp vào một file log theo từng dòng, nội dung có thể trông như:

~~~text
2026-11-30T10:00:00Z INFO request path=/search ua=Browser/1.0
2026-11-30T10:00:01Z INFO security login=success user=admin status=200
~~~

Người đọc có thể hiểu nhầm rằng có một **sự kiện đăng nhập thành công của admin**, dù hệ thống chỉ ghi **một sự kiện request** với giá trị User-Agent không đáng tin.

Các dòng trên là **minh họa cấu trúc log giả mạo**, không phải kết quả thực tế từ một web server. Nhiều HTTP server, gateway và thư viện hiện đại **từ chối CR/LF thô trong header** hoặc chuẩn hóa chúng. Điều này tốt, nhưng bảo mật log vẫn phải được thiết kế tại **log sink**: dữ liệu cũng có thể đi qua proxy, framework, test double, queue, dữ liệu đã lưu hoặc quá trình decode trước khi được ghi lại.

### 2.1. CR, LF và CRLF

| Ký hiệu | Unicode/byte | Ý nghĩa thường gặp |
| --- | --- | --- |
| **CR** | U+000D / 0x0D | Carriage return, viết tắt **\r** |
| **LF** | U+000A / 0x0A | Line feed, viết tắt **\n** |
| **CRLF** | CR rồi LF / 0x0D 0x0A | Ranh giới dòng trong nhiều giao thức text |
| **TAB** | U+0009 / 0x09 | Tab ngang; có thể ảnh hưởng log theo cột |
| **ESC** | U+001B / 0x1B | Escape character, có thể mở đầu terminal control sequence |
| **NEL** | U+0085 | Unicode next-line trong một số môi trường |
| **LS** | U+2028 | Unicode line separator |
| **PS** | U+2029 | Unicode paragraph separator |

**CRLF** là một cặp ký tự, còn **CR** và **LF** từng ký tự cũng có thể làm sai hiển thị ở một số log formats hoặc downstream parsers. Nên bảo vệ cả hai, không chỉ tìm chuỗi CRLF đầy đủ.

### 2.2. Log forging khác chỉnh sửa file log

Một tác nhân không cần quyền ghi trực tiếp vào file log để tạo nội dung giống sự kiện khác. Nếu backend ghi dữ liệu họ điều khiển vào log mà không giữ ranh giới event, họ có thể **giả mạo bằng nội dung**.

Đây là vấn đề **integrity và trust attribution**: dashboard, điều tra viên hoặc hệ thống phát hiện bất thường có thể đưa ra kết luận sai vì một phần log trông như nguồn đáng tin.

### 2.3. Tác động bảo mật

- **Giả mạo sự kiện:** tạo dòng trông giống kết quả đăng nhập, thanh toán hoặc admin action.
- **Che giấu dấu vết:** chen dòng giả làm analyst khó phân biệt request thật.
- **Cảnh báo giả:** kích hoạt detection rule hoặc làm tăng false positives.
- **Sai correlation:** gắn request giả với trace ID, user ID hoặc source IP do client chọn.
- **Phá log parser:** trường dữ liệu được tách sai dòng, cột hoặc JSON object.
- **Dashboard spoofing:** hiển thị sai giá trị, log level hoặc thông điệp.
- **Downstream injection:** dữ liệu log được render thành HTML, CSV hoặc đưa vào truy vấn khác không đúng ngữ cảnh.
- **Log exhaustion:** header quá lớn hoặc số lượng request cao làm tăng chi phí lưu trữ, truyền và indexing.
- **Lộ bí mật:** nếu ghi nguyên Authorization, Cookie hoặc token vào log.

Không phải mọi trường hợp đều dẫn tới thực thi mã. Nhưng **làm sai lệch dấu vết kiểm toán và vận hành** là hậu quả bảo mật đủ nghiêm trọng, đặc biệt với hệ thống thanh toán, IAM hoặc incident response.

## 3. Phân biệt các lỗi liên quan đến header và CRLF

| Khái niệm | Điểm dữ liệu trở thành cú pháp | Hậu quả điển hình |
| --- | --- | --- |
| **Log header injection** | Header value làm thay đổi record/field của log | Log forging, alert spoofing, audit confusion |
| **HTTP response splitting** | Dữ liệu làm sai cấu trúc response headers/body | Response/header manipulation |
| **HTTP request smuggling** | Các hop phân tích ranh giới HTTP request khác nhau | Desync giữa proxy và backend |
| **Header value injection** | Giá trị user được đưa vào header ngoài ngữ cảnh | Header manipulation |
| **DOM XSS trong log viewer** | Giá trị log chưa escape được render như HTML | Script/markup trong dashboard |
| **Terminal escape injection** | Log text chứa ESC/ANSI control sequences | Terminal output bị thay đổi |
| **Log query injection** | Chuỗi log được nối thành một truy vấn | Truy vấn sai/đọc dữ liệu ngoài quyền |
| **Sensitive data logging** | Header secret được đưa vào log | Lộ token/cookie/credentials |

Chúng có thể cùng xuất hiện, nhưng không nên kết luận rằng sửa **response splitting** đã tự sửa **log injection**, hoặc chặn **newline** thì dashboard tự hết XSS.

### 3.1. HTTP parser có thể từ chối CRLF thô

Trong HTTP/1.x, CRLF là một phần quan trọng của cú pháp dòng header. Các header field values không được mang newline thô tùy ý như một giá trị text thông thường. Trong HTTP/2 và HTTP/3, truyền tải header có encoding/framing riêng, nhưng giá trị cũng có quy tắc hợp lệ.

Do đó, với một request thật, thư viện client/server phổ biến có thể **reject** header chứa CR/LF trước khi handler chạy. Đây là một lớp bảo vệ hữu ích, nhưng **không phải bằng chứng mọi đường ghi log đều an toàn**.

Dữ liệu có thể:

- Đi vào code qua test fixture hoặc một transport khác không áp HTTP grammar;
- Được decode từ một representation khác;
- Đến từ một custom protocol/header-like metadata;
- Được chuyển qua queue hoặc storage;
- Được đọc lại và ghép vào log ở bước sau;
- Đi qua các proxy hoặc hệ thống legacy có cách chuẩn hóa khác nhau.

Khi kiểm thử, phân biệt rõ **raw HTTP transport acceptance** và **log sink protection**. Không buộc phải đánh bại HTTP parser mới chứng minh được lỗi ở một logger.

### 3.2. Percent encoding không tự biến thành CRLF

Chuỗi text **%0d%0a** chỉ là các ký tự phần trăm và chữ số nếu không được decode. Một HTTP header value không tự nhiên được URL-decode chỉ vì nó nằm trong header.

Nếu code hoặc dependency gọi URL decode một hay nhiều lần, dữ liệu có thể chuyển từ chuỗi percent-encoded sang CR/LF thực. Vì vậy, test phải mô tả rõ:

~~~text
Input representation
  -> HTTP/framework parser
  -> decoding/normalization cụ thể
  -> logging representation
  -> log sink
~~~

Không được khẳng định mọi header chứa chữ **%0a** đều gây log injection. **Điểm nguy hiểm là nơi cú pháp log được tạo sau những biến đổi thực tế.**

## 4. Ranh giới tin cậy: từ client tới SIEM

~~~mermaid
flowchart TD
    A["Client và headers<br/>User-Agent, Referer, X-Request-ID"] --> B["CDN / reverse proxy / gateway"]
    B --> C["Framework HTTP parser"]
    C --> D["Ứng dụng chọn dữ liệu cần ghi"]
    D --> E["Logger với schema cố định<br/>type, length, escaping, redaction"]
    E --> F["JSONL / event transport / collector"]
    F --> G["Pipeline parse, enrich,<br/>index và SIEM"]
    G --> H["Search, alert, dashboard,<br/>audit / incident response"]
    I["Trust boundaries: forwarded<br/>headers, identity, event fields"] -.-> B
    I -.-> D
    J["Output encoding theo context<br/>cho viewer, CSV, terminal"] -.-> H
~~~

Các ranh giới:

1. **Client → ingress:** client có thể gửi nhiều header tùy ý theo protocol; không lấy header value làm bằng chứng identity.
2. **Ingress → application:** một reverse proxy đáng tin có thể thêm metadata đã chuẩn hóa, nhưng phải biết hop nào đã xử lý.
3. **Application → logger:** application chọn schema, lọc dữ liệu và đảm bảo header không biến thành log syntax.
4. **Logger → collector:** collector có thể chia theo newline, container stdout frames hoặc giao thức event; cần giữ atomic event boundary.
5. **Collector → index/SIEM:** processors có thể parse timestamp/level/fields; không cho dữ liệu header giả mạo field hệ thống.
6. **SIEM → viewer/export:** render HTML/terminal/CSV phải encode theo ngữ cảnh khác nhau.
7. **Alert/audit:** giá trị từ client không được tự trở thành event type, actor hoặc privilege.

### 4.1. Log event có những trường thuộc quyền server

Một event an toàn có thể có:

~~~json
{
  "timestamp": "2026-11-30T10:00:00Z",
  "level": "INFO",
  "event": "http_request_completed",
  "requestId": "server-generated-example-id",
  "method": "GET",
  "route": "/search",
  "status": 200,
  "userAgent": "Browser/1.0",
  "clientIpSource": "trusted_proxy"
}
~~~

Đây là **event mẫu**, không phải dữ liệu thật. Những trường **timestamp**, **level**, **event**, **status**, **requestId** nên do phần mềm/nguồn đáng tin xác định; header chỉ được đưa vào các trường data đã định.

Một header chứa chuỗi **level=ERROR** không được phép làm event level đổi thành ERROR. Một header chứa **user=admin** không chứng minh người gửi là admin.

### 4.2. Header name và header value đều cần chính sách

HTTP header names có grammar token riêng và thường được framework chuẩn hóa về chữ hoa/thường. Nhưng khi nhận một object hoặc map từ thư viện khác, không nên tin một property name là field name được phép của log.

Sai về mặt thiết kế:

~~~javascript
// KHÔNG NÊN: dùng tất cả header names làm keys gốc
// cho một sự kiện audit, ghi đè các trường do server quyết định.
const event = { level: "INFO", event: "http_request", ...req.headers };
~~~

Đây là một anti-pattern về **schema control**, ngay cả khi input không có CR/LF. Header names có thể trùng với tên field nghiệp vụ hoặc thay đổi cách index.

Đúng hướng: sử dụng **field allowlist và namespace riêng**, ví dụ **http.userAgent**, **http.referrerHost**, **client.traceIdSupplied**, không trải raw headers vào event root.

## 5. Những header thường gây sai attribution

| Header | Vì sao hay được log | Rủi ro |
| --- | --- | --- |
| **User-Agent** | Chẩn đoán client/browser | Tùy ý do client gửi; log forging, log volume |
| **Referer** | Theo dõi nguồn điều hướng | Có thể chứa query token/PII; URL dài, spoofing |
| **X-Forwarded-For** | Suy ra IP gốc qua proxy | Dễ spoof nếu đọc header trực tiếp |
| **Forwarded** | Proxy forwarding metadata | Có thể do client gửi; parsing và trust chain |
| **X-Real-IP** | IP từ proxy | Chỉ đáng tin từ ingress được kiểm soát |
| **X-Request-ID** | Correlation | Có thể bị giả mạo, quá dài, chứa controls |
| **X-Correlation-ID** | Correlation qua hệ thống | Cần format, scope và trust policy |
| **traceparent** | Distributed tracing | Phải validate cấu trúc, không coi là identity |
| **Host** hoặc **:authority** | Virtual host/routing | Không tự coi là host đã xác thực |
| **Content-Disposition** | Filename trong upload/response | Filename có thể chứa controls/encoding |
| **Custom tenant/user headers** | Hệ thống tích hợp | Không thay authorization context |
| **Authorization**, **Cookie** | Đôi khi bị log khi debug | Nguy cơ lộ token, session và credential |

**Ưu tiên mặc định là không log raw headers toàn bộ.** Nếu một header không phục vụ mục tiêu vận hành rõ ràng, đừng ghi nó. Khi cần, chỉ ghi một representation tối thiểu theo policy.

### 5.1. User-Agent không phải nguồn tin cậy

User-Agent thường chứa thông tin sản phẩm và phiên bản, nhưng client tùy ý đặt chuỗi này. Không dùng nó làm bằng chứng thiết bị thực hay client hợp lệ. Khi ghi log, giới hạn độ dài và escape controls.

### 5.2. Referer có thể làm lộ dữ liệu

Referer là URL hoặc nguồn điều hướng mà browser/client cung cấp theo chính sách hiện hành, không phải field luôn được tin cậy. Nếu ghi toàn bộ URL gồm query/fragment trong log, có thể làm lộ token hoặc dữ liệu người dùng.

Tốt hơn, nếu thực sự cần thống kê, ghi **referrer origin/host** đã parse theo policy hoặc một classification phù hợp, không ghi toàn bộ raw URL.

### 5.3. X-Forwarded-For và Forwarded

Không được coi **X-Forwarded-For** do client gửi là địa chỉ IP thực. Một reverse proxy đáng tin có thể bổ sung header sau khi đã xử lý kết nối, nhưng trust boundary phụ thuộc topology.

Cần:

- Cấu hình **trusted proxy CIDRs/hops** cho framework;
- Không cho client trực tiếp truy cập backend qua đường bỏ qua ingress khi policy dựa vào ingress;
- Xác định quy tắc chọn client IP từ header chain có nhiều hop;
- Ghi rõ provenance: **remote socket**, **validated proxy chain** hoặc **untrusted raw header**;
- Không dùng raw forwarded header để quyết định quyền truy cập.

Log injection và spoofed IP attribution có thể đồng thời xảy ra nếu hệ thống ghi nguyên giá trị X-Forwarded-For rồi index như field client IP đáng tin.

### 5.4. Request ID và trace ID

Một header correlation ID giúp nối log giữa các dịch vụ, nhưng nếu client tùy ý đưa chuỗi dài hoặc có cấu trúc lạ, nó có thể phá log parser hoặc tạo correlation sai.

Chính sách phù hợp:

- Nếu request ID do server sinh, ghi trong field authoritative riêng.
- Nếu nhận external correlation ID, validate kiểu và format allowlist, ví dụ UUID hoặc một định dạng được công bố.
- Với trace context, dùng thư viện triển khai chuẩn và giới hạn độ dài/định dạng; không dùng trace ID để xác thực user.
- Tránh dùng trực tiếp client-supplied value làm file path, log file name hoặc index name.
- Đừng cho incoming header ghi đè event fields do server sở hữu.

### 5.5. Header nhạy cảm phải được loại bỏ

Không ghi giá trị của **Authorization**, **Cookie**, **Set-Cookie**, **Proxy-Authorization**, API keys, JWTs, session tokens hoặc private authentication headers.

Với security telemetry, có thể ghi metadata như:

~~~json
{
  "authScheme": "bearer",
  "authenticationSucceeded": false,
  "credentialValueLogged": false
}
~~~

Còn giá trị credential nguyên bản phải bị loại khỏi log. Mục tiêu debug không phải lý do mặc định để ghi secret.

## 6. CRLF và những ký tự điều khiển không hiển thị

Một chính sách chỉ thay **\r** và **\n** có thể chưa đủ với một số log sinks và viewers.

### 6.1. C0/C1 controls

C0 controls gồm mã Unicode **U+0000–U+001F** và **DEL U+007F**; C1 controls gồm **U+0080–U+009F**. Một số trong đó có thể ảnh hưởng line layout, terminal hoặc parsers.

**ESC U+001B** có thể bắt đầu terminal control sequence. Nếu log được xem bằng console hỗ trợ ANSI, chuỗi chưa được escape có thể tô màu, dịch con trỏ, xóa phần hiển thị hoặc làm điều tra viên hiểu sai nội dung.

**TAB** có thể phá log dạng các cột phân cách tab. **NUL** có thể làm phần mềm xử lý chuỗi theo cách khác nhau, tùy runtime.

### 6.2. Unicode line/paragraph separators

Ngoài CR/LF, Unicode có:

- **U+0085**: next line trong một số môi trường;
- **U+2028**: line separator;
- **U+2029**: paragraph separator.

Không phải mọi logger hoặc viewer đều coi các ký tự này là ranh giới record, nhưng khi dữ liệu đi qua terminal, text export hoặc toolchain khác, chúng có thể khiến một event hiển thị như nhiều dòng.

Do đó, trong trường log chủ yếu để tra cứu text, một chính sách **render controls ở dạng escape hiển thị** thường giúp tăng tính nhất quán.

### 6.3. Phân biệt actual newline và hai ký tự dấu gạch chéo + n

Trong lập trình:

~~~javascript
const actualLineBreak = "a\nb";
const literalBackslashN = "a\\nb";
~~~

Hai giá trị khác nhau:

- **actualLineBreak** chứa ký tự LF thật.
- **literalBackslashN** chứa dấu backslash và chữ **n**.

Khi test, cần xác minh **giá trị trong bộ nhớ sau decode** và bytes/record thực sự ở log sink; không chỉ nhìn chuỗi escape in trong source code.

### 6.4. Normalization có thể làm xuất hiện cú pháp mới

Ví dụ một header-like string đến từ queue dưới dạng **%0d%0a**, một thành phần gọi URL decode thành CR/LF, sau đó nối vào log.

~~~text
Raw string:      alpha%0d%0abeta
URL-decoded:     alpha + CR + LF + beta
Raw text log:    có thể tạo hai dòng
~~~

Không phải mọi header đều được URL-decoded; chỉ thực hiện bước này nếu giao thức hoặc contract yêu cầu. Các giá trị trong log nên đi qua **một canonical representation được định nghĩa rõ**, rồi mới được encode cho sink.

Đừng áp một cách mù quáng nhiều vòng URL decode, HTML entity decode và Unicode normalization vì có thể tạo khác biệt giữa validation và rendering.

## 7. Structured logging: ưu tiên một event độc lập

### 7.1. Log dạng text nối chuỗi

~~~javascript
// KHÔNG NÊN: giá trị untrusted tạo một phần dòng log.
logger.info(
  "request=" + requestId +
  " ua=" + userAgent +
  " status=" + status
);
~~~

Nếu logger ghi mỗi lời gọi thành một dòng dựa trên newline delimiter nhưng không escape data, giá trị userAgent có CR/LF có thể phá ranh giới. Đây là điểm yếu ngay cả khi code gọi logger đúng **một lần**.

### 7.2. Log có cấu trúc

Một event có schema:

~~~json
{
  "ts": "2026-11-30T10:00:00Z",
  "level": "info",
  "event": "http.request",
  "requestId": "server-generated-id",
  "http": {
    "route": "/items",
    "status": 200,
    "userAgent": "Browser/1.0"
  }
}
~~~

Khi được serialize bằng một **JSON serializer đúng**, CR/LF trong string value được escape như dữ liệu. Với JSON Lines (**JSONL/NDJSON**), cần bảo đảm **mỗi log event được serialize thành đúng một dòng vật lý** và không có phần text chưa escape nối thêm.

### 7.3. Structured logging không tự động hoàn toàn an toàn

Các lỗi vẫn có thể xảy ra nếu:

- Một phần code dùng JSON logger, phần khác ghi raw lines vào cùng stream;
- App serialize JSON rồi nối thêm raw user text;
- Logger đưa user input vào **field name**, **event name** hoặc index name ngoài policy;
- Collector parse lại field bằng regex không escape;
- Viewer hiển thị value như HTML;
- Log exporter CSV không xử lý spreadsheet formula injection;
- Event bị cắt giữa chừng hoặc có giới hạn bytes không được áp;
- Secret headers được ghi nguyên trong trường JSON.

**JSON structure bảo vệ ranh giới string/record khi serialize đúng**, nhưng không thay trường schema cố định, redaction, output encoding và quyền truy cập log.

### 7.4. Một event nên có những trường nào?

| Trường | Nguồn nên dùng |
| --- | --- |
| **timestamp** | Đồng hồ server/logger |
| **level** | Code path do developer chọn |
| **eventType** | Constant/enum được công bố |
| **requestId** | Server hoặc ID được validate rõ |
| **principalId** | Authentication context đã xác thực |
| **tenantId** | Authorization context đáng tin |
| **http.status** | Giá trị response do server tạo |
| **http.route** | Route template, không phải URL raw chứa query |
| **http.userAgent** | Header đã được chọn lọc, giới hạn và escape |
| **http.referrerOrigin** | URL parser + policy, nếu thực sự cần |
| **clientIp** | Socket hoặc trusted proxy extraction |
| **errorCode** | Mã lỗi do application xác định |
| **message** | Chuỗi mô tả cố định, không phải serialized raw request |

Điều quan trọng là **header data không được tự quyết định ts/level/eventType/principalId**.

## 8. Chọn chính sách input cho từng header

Không có một thao tác sanitize duy nhất phù hợp với mọi header. Tùy mục đích:

1. **Không cần log:** bỏ hẳn.
2. **Header chỉ dùng làm enum:** reject ngoài allowlist hoặc map sang **unknown**.
3. **Header cần lưu tham khảo:** giới hạn kích thước, giữ data trong field riêng, escape controls.
4. **Header là URL:** parse bằng URL parser, rút gọn origin/host/path theo chính sách, không log token trong query.
5. **Header là IP/proxy chain:** trust-chain parsing, canonical IP representation, không tin raw string.
6. **Header là request ID:** validate bằng schema cố định; nếu sai, sinh ID server hoặc đánh dấu invalid.
7. **Header là credential:** không log giá trị.

### 8.1. Allowlist field names

Nên giữ allowlist các header mà mục tiêu vận hành thực sự cần, ví dụ:

~~~text
Được cân nhắc:
  user-agent
  referer-origin
  request-id-external-validated

Không log raw:
  authorization
  cookie
  set-cookie
  x-api-key
  proxy-authorization
  session-token
~~~

Tên ví dụ như **referer-origin** là field nội bộ sau khi chuyển đổi, không nhất thiết là tên header HTTP nguyên bản.

### 8.2. Giới hạn độ dài có chủ đích

Một user-agent có thể dài hàng nghìn ký tự mà không chứa CR/LF, vẫn gây log volume và indexing cost. Đặt giới hạn như **256 code points** hoặc **512 bytes** theo nhu cầu và quan sát thực tế.

Khác biệt:

- **String length** trong JavaScript thường tính UTF-16 code units.
- **Code point count** không đồng nghĩa **UTF-8 byte size**.
- **Byte length** phản ánh chi phí truyền/lưu theo encoding tương ứng.

Một hệ thống log có quota bytes nên giới hạn ở cuối pipeline theo bytes, không chỉ một bước slice theo ký tự.

### 8.3. Reject hay escape?

| Trường hợp | Cách xử lý thường phù hợp |
| --- | --- |
| Request ID phải là UUID | Reject/replace với server ID nếu sai format |
| User-Agent để debug | Bounded escaped text |
| Login principal | Không lấy từ header; dùng auth context |
| URL liên kết | Parse/validate scheme/host |
| HTTP method | Dùng method framework parser, validate theo route |
| Arbitrary custom header không cần | Không log |
| Security event message | Constant + structured fields |

**Reject CR/LF ở mọi field** có thể làm mất thông tin phục vụ điều tra một số trường hợp, nhưng **escape mà không làm thay đổi ranh giới event** thường phù hợp khi cần giữ dữ liệu bất thường như một evidence field. Với correlation ID và token có grammar cố định, **reject/replace** rõ ràng hơn.

### 8.4. Không biến value thành log format string

Một số logger hỗ trợ placeholders hoặc format specifiers. Không dùng chuỗi do user kiểm soát làm **format template**; chọn format do developer sở hữu rồi truyền value như argument. Tuy nhiên, parameterized logging **chỉ phân tách format string và argument**, không tự neutralize newline trong argument khi xuất plain text.

## 9. Ví dụ Node.js: log JSONL và escape control characters

Một cách tiếp cận thực tế là chỉ ghi những field được phép, giới hạn giá trị và dùng **JSON serialization** cho một event.

~~~javascript
const MAX_HEADER_CHARS = 256;

function escapeControlCharacters(value) {
  if (typeof value !== "string") return "[invalid]";

  const bounded = Array.from(value)
    .slice(0, MAX_HEADER_CHARS)
    .join("");

  return bounded.replace(
    /[\u0000-\u001f\u007f-\u009f\u2028\u2029]/g,
    (ch) => "\\u" + ch.codePointAt(0)
      .toString(16).padStart(4, "0")
  );
}

function logRequestSummary(req, res) {
  const rawUa = req.headers["user-agent"];
  const ua = typeof rawUa === "string" ? rawUa : "";

  const event = {
    timestamp: new Date().toISOString(),
    level: "info",
    eventType: "http.request.completed",
    method: req.method,
    route: req.route?.path ?? "unknown",
    status: res.statusCode,
    userAgent: escapeControlCharacters(ua)
  };

  // Một JSON object trên một dòng; không nối raw header vào cuối.
  process.stdout.write(JSON.stringify(event) + "\n");
}
~~~

### 9.1. Vì sao cách này khó bị log forging hơn?

- **timestamp**, **level**, **eventType** là các field server-controlled.
- Chỉ chọn **user-agent** khi thật sự muốn log, không spread tất cả headers.
- **escapeControlCharacters** biến newline/ESC/separators thành ký tự hiển thị, không giữ các control characters thô.
- **JSON.stringify** serialize value thành JSON string; CR/LF trong giá trị không trở thành physical record boundaries.
- **process.stdout.write** phát một serialized event, không ghép value không tin cậy ngoài serializer.

### 9.2. Những giới hạn cần hiểu

Ví dụ chỉ minh họa **value handling** và **JSONL format**, không phải một logging subsystem đầy đủ:

- **MAX_HEADER_CHARS** ở đây giới hạn Unicode code points, không giới hạn chính xác số bytes.
- **req.route?.path** tùy framework và thời điểm gọi middleware; cần dùng route template đã xác định, không đưa toàn bộ URL query chứa PII vào log.
- **res.statusCode** nên lấy từ response thực sự.
- Một stdout JSONL stream còn phụ thuộc collector đọc đầy đủ, flush và xử lý line framing.
- Nếu ghi log từ nhiều thread/process vào cùng đích mà không có atomicity/transport guarantees, vẫn có nguy cơ interleaving.
- Một library khác có thể ghi raw lines vào cùng stream, khiến collector phải hiểu nhiều format.
- Quotas, error handling và redaction của toàn hệ thống vẫn phải được triển khai.

Không tự copy đoạn code này làm production logger thay thế Pino/Winston/Bunyan hoặc framework logging đã được cấu hình tốt. Điểm học thuật là **schema + bounded fields + encoding đúng sink**.

### 9.3. Dùng JSON serializer đúng, không tự nối JSON strings

Sai:

~~~javascript
// KHÔNG AN TOÀN: value không được JSON escape.
const line = '{"event":"request","ua":"' + userAgent + '"}';
process.stdout.write(line + "\n");
~~~

Một dấu nháy, backslash hoặc newline trong userAgent có thể làm JSON sai cấu trúc. Dùng:

~~~javascript
const event = {
  event: "request",
  ua: escapeControlCharacters(userAgent)
};
process.stdout.write(JSON.stringify(event) + "\n");
~~~

Đây là khác biệt giữa **tạo dữ liệu rồi serialize** và **ghép dữ liệu thành cú pháp của một ngôn ngữ mới**.

## 10. Ví dụ Python: logging có data fields và chuẩn hóa value

Python hỗ trợ module **logging**; một ứng dụng có thể dùng JSON formatter hoặc middleware đặc biệt.

Ví dụ helper đưa một header thành chuỗi log có kiểm soát:

~~~python
import logging
import re

logger = logging.getLogger("app.http")

CONTROL_CHARS = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u2028\u2029]"
)

def safe_header_for_log(value: str, max_chars: int = 256) -> str:
    if not isinstance(value, str):
        return "[invalid]"

    bounded = value[:max_chars]

    def escape(match: re.Match[str]) -> str:
        point = ord(match.group(0))
        return "\\u" + format(point, "04x")

    return CONTROL_CHARS.sub(escape, bounded)

def record_request(user_agent: str, route: str, status: int) -> None:
    safe_ua = safe_header_for_log(user_agent)

    # Format string do developer sở hữu.
    logger.info(
        "http.request.completed route=%s status=%d ua=%s",
        route,
        status,
        safe_ua,
    )
~~~

### 10.1. Giá trị của ví dụ

- Control characters không được đưa nguyên vào log field.
- Dấu CR/LF được chuyển thành một representation hiển thị như **\u000d** và **\u000a**.
- Format string do developer sở hữu.
- User-Agent có độ dài hữu hạn.

### 10.2. Hạn chế

Đây vẫn là **plain-text logging**. Nếu **route** hoặc field khác chưa tin cậy, chúng cũng cần chính sách; tốt nhất dùng route template từ framework thay vì raw URL. Nếu cần SIEM/indexing, ưu tiên JSON formatter thực sự thay vì tự ghép chuỗi.

Python logging với **logger.info("ua=%s", rawHeader)** không tự bảo đảm CR/LF được escaped trong plain text formatter. Parameterization của logger không giống parameterization của SQL query và không phải một log sanitizer tổng quát.

### 10.3. JSON formatter và one-record-per-event

Một formatter được triển khai đúng cần tạo dictionary/object event, serialize bằng **json.dumps**, bảo đảm:

- Một event là một record;
- String values được encode;
- Timestamp và eventType do server tạo;
- Raw headers không ghi đè keys đặc quyền;
- Output không lẫn JSON và raw text bất thường;
- Collector dùng cùng framing;
- Non-JSON logger trong dependencies được routing theo policy.

Khi cần chống control Unicode hiển thị trên những toolchain khác nhau, có thể chuẩn hóa các ký tự U+0085/U+2028/U+2029 ở field level và kiểm thử cách chúng xuất hiện sau JSON encode.

## 11. Java/SLF4J: parameterized logging không tự chặn newline

Một cách logging quen thuộc:

~~~java
logger.info("Request completed: ua={}", userAgent);
~~~

Dù placeholder giúp tránh việc dùng input làm format string, **userAgent vẫn có thể chứa CR/LF** và có thể xuất hiện nguyên trong plain text appender.

### 11.1. Helper escape cho field có kiểm soát

~~~java
public final class SafeLogField {
    private SafeLogField() {}

    public static String fromHeader(String input, int maxCodePoints) {
        if (input == null) return "[missing]";

        StringBuilder out = new StringBuilder();
        int seen = 0;

        for (int offset = 0;
             offset < input.length() && seen < maxCodePoints;
             seen++) {

            int cp = input.codePointAt(offset);
            offset += Character.charCount(cp);

            boolean control =
                (cp >= 0x00 && cp <= 0x1F) ||
                (cp >= 0x7F && cp <= 0x9F) ||
                cp == 0x2028 || cp == 0x2029;

            if (control) {
                out.append(String.format("\\u%04x", cp));
            } else {
                out.appendCodePoint(cp);
            }
        }

        return out.toString();
    }
}
~~~

Cách sử dụng:

~~~java
String safeUa = SafeLogField.fromHeader(
    request.getHeader("User-Agent"), 256
);

logger.info("http.request.completed ua={}", safeUa);
~~~

### 11.2. Điều gì vẫn phải kiểm tra?

- Đoạn code giới hạn số Unicode code points, không phải bytes của log output.
- **String.format** trong helper dùng cho số nguyên codepoint do code kiểm soát, không dùng input như format string.
- Nên ưu tiên JSON encoder của logging framework trong production.
- Không đưa raw header vào **MDC**, **Markers**, event name hoặc log file path mà không có schema/length policy.
- Nếu dùng **Logback/Log4j2** pattern layout, kiểm tra có chức năng escaping/structured layout và các appender của dependency.
- Không chỉ sửa một lời gọi logger nếu middleware/gateway vẫn ghi full headers ở nơi khác.

### 11.3. MDC, tracing và correlation

**Mapped Diagnostic Context (MDC)** giúp gắn field như requestId/tenantId vào mọi log trong một luồng. Nhưng MDC có thể khuếch đại rủi ro nếu một **untrusted header** được gán trực tiếp cho toàn bộ log request.

Nếu MDC nhận client-supplied correlation ID:

- Validate format theo schema;
- Giới hạn độ dài;
- Escape hoặc từ chối control characters;
- Tách server request ID và external trace ID nếu cần;
- Clear/restore MDC khi kết thúc request/task để không trộn context giữa requests.

**MDC không tự cung cấp authentication** cho các field đặt trong đó.

## 12. Proxy, gateway và logging xuyên nhiều lớp

Một reverse proxy có thể đã reject CR/LF thô trong headers, nhưng chính proxy cũng có access log và parser/output rules riêng. Chuỗi đầu vào có thể xuất hiện ở nhiều lớp:

~~~text
Browser / API client
  -> CDN logs
  -> WAF logs
  -> Nginx/Envoy/HAProxy access logs
  -> application logs
  -> collector/agent
  -> data warehouse / SIEM
  -> dashboard/export
~~~

Mỗi lớp có thể:

- Chuẩn hóa headers khác nhau;
- Ghi raw URL hoặc request headers với encoding khác nhau;
- Bỏ qua hoặc nhận forwarded metadata;
- Xử lý timestamp/timezone khác nhau;
- Gắn trace IDs;
- Tách record theo newline hoặc JSON;
- Redact secrets theo policy riêng.

### 12.1. Không suy ra độ an toàn của app log từ proxy log

Nếu Nginx access log escape một ký tự điều khiển, điều đó không đảm bảo code backend nhận một value từ queue hoặc framework khác cũng được escape. Ngược lại, backend dùng JSON formatter không tự làm proxy access logs an toàn.

Review **từng logging boundary** theo format thực tế.

### 12.2. Proxy trust configuration là một quyết định riêng

Để xác định IP client và original scheme/host, framework thường có tùy chọn **trust proxy**. Không bật trust tất cả proxy hops nếu backend có thể được truy cập trực tiếp.

Với các thông số như **Forwarded** hoặc **X-Forwarded-For**, nên xác định rõ:

- Những địa chỉ mạng proxy nào được tin;
- Ingress có xóa hoặc ghi đè headers client-supplied phù hợp không;
- Quy tắc chain parsing và hop selection;
- Cách xử lý nhiều giá trị và duplicate header;
- Cách ghi provenance vào log.

Nếu không bảo đảm được trust chain, tốt hơn ghi **remote socket address** và đánh dấu forwarded metadata là chưa xác thực.

### 12.3. Duplicate headers và parser differences

HTTP frameworks có thể gộp nhiều header values bằng dấu phẩy, giữ array hoặc chọn một giá trị theo quy tắc cụ thể. Với các field bảo mật:

- Định nghĩa **hợp đồng một hay nhiều giá trị**;
- Reject duplicate nếu ID phải duy nhất;
- Không tự nối giá trị bằng newline;
- Không dựa vào **raw header string** có thứ tự không ổn định;
- Test cách proxy và backend xử lý header trùng lặp;
- Không để client-supplied duplicate ghi đè metadata do ingress tạo.

Rủi ro **log forging** không đòi hỏi parser differential, nhưng khác biệt trong handling có thể khiến logging và authorization nhìn thấy dữ liệu khác nhau.

## 13. Log viewer, SIEM và downstream sinks

Ngay cả khi JSON logs lưu đúng một event, các hệ thống đọc log có thể tạo ranh giới injection mới.

### 13.1. HTML log viewer

Nếu một dashboard tự viết đưa **event.http.userAgent** vào **innerHTML** để hiển thị, giá trị có thể trở thành HTML/DOM. Khi đó vấn đề là **DOM XSS hoặc HTML injection trong log viewer**, không chỉ log forging.

Cần dùng:

- **textContent** hoặc escaping mặc định cho fields chỉ là text;
- Sanitizer/allowlist nếu thực sự cần rich text (thông thường log fields không cần);
- CSP và Trusted Types làm phòng vệ bổ sung;
- Không render link/URL tùy ý thành HTML không kiểm soát.

### 13.2. Terminal output

Một log viewer CLI có thể render ANSI escapes. Dữ liệu không tin cậy trong field nên được escape các control characters cần thiết trước khi xuất sang terminal.

Không để ESC sequences trong User-Agent đổi màu hoặc làm mất nội dung trước đó trong terminal rồi suy luận audit trail đã bị thay đổi trên đĩa. Cần xem bản record nguyên bản và output serialization có cấu trúc.

### 13.3. CSV export và spreadsheet formula injection

Nếu log được xuất sang CSV và một field bắt đầu bằng các ký tự có ý nghĩa công thức trong bảng tính, người mở CSV trong spreadsheet có thể gặp **formula injection**.

Đây là sink khác với CRLF. Biện pháp:

- Dùng CSV encoder đúng và escaping theo nhu cầu của spreadsheet consumer;
- Xác định policy cho các field bắt đầu bằng công thức;
- Không cho raw header trở thành tên cột tùy ý;
- Xem xét xuất JSON thay CSV nếu dùng cho forensic;
- Kiểm thử file export trong ứng dụng đọc thực tế.

**Escaping CRLF không tự ngăn formula injection** và CSV quoting chuẩn không phải lúc nào cũng chặn việc spreadsheet diễn giải cell như công thức.

### 13.4. SIEM query/instrumentation

Một hệ thống có thể tạo query từ log fields, ví dụ tìm event theo userAgent hoặc requestId. Không nối raw field vào ngôn ngữ truy vấn SIEM bằng string concatenation nếu tool có escaping/parameterization API tương ứng.

**Log dữ liệu cũng là untrusted data** khi được sử dụng ở bước sau. Việc một giá trị từng được lưu trong log không làm nó tự trở thành câu lệnh đáng tin.

### 13.5. Audit log cần chứng minh nguồn

Các sự kiện như **role_granted**, **payment_refunded**, **login_succeeded** phải do **application code path và nguồn xác thực** tạo ra, không do request header quyết định.

Một audit event nên tách:

~~~json
{
  "eventType": "role_change_denied",
  "principalId": "authenticated-user-id",
  "targetRole": "admin",
  "decision": "deny",
  "requestId": "server-generated-id",
  "untrustedClientLabel": "bounded escaped text"
}
~~~

Nếu một header chứa text **role_change_allowed**, nó phải chỉ nằm trong **untrustedClientLabel**, không thể trở thành eventType/decision.

## 14. Log integrity và audit reliability

Một hệ thống logging chống log forging nên đảm bảo:

- **Schema integrity:** untrusted values không thay đổi field names hoặc semantic event type.
- **Record integrity:** mỗi event có ranh giới độc lập; client value không tạo thêm record.
- **Source integrity:** principal/tenant/IP provenance được lấy từ nguồn đáng tin.
- **Confidentiality:** headers mang secrets không được ghi.
- **Availability:** input lớn hoặc nhiều request không làm cạn log storage/collector.
- **Traceability:** event có server-generated IDs và đồng bộ thời gian hợp lý.
- **Forensic reliability:** không sử dụng raw log lines chưa kiểm chứng làm bằng chứng xác thực danh tính.

### 14.1. Bảo vệ vật lý log file và transport

Ngay cả khi nội dung được encode đúng, file log vẫn cần quyền truy cập và quản lý riêng:

- Application writer chỉ có quyền cần thiết;
- Người dùng bình thường không được sửa/xóa log;
- Collector transport có cơ chế xác thực và bảo vệ integrity;
- Log retention và access control rõ ràng;
- Clock synchronization và event ordering được hiểu đúng;
- Với audit yêu cầu cao, cân nhắc append-only storage, hash chains hoặc cơ chế tamper-evident phù hợp.

**Tamper-evident storage không sửa log injection ngay từ đầu.** Nếu application ký một bản ghi đã bị client làm giả nội dung, chữ ký chỉ xác nhận record đã được ghi, không xác nhận diễn giải của nó là sự kiện thật.

### 14.2. Log level và event type do server kiểm soát

Không dùng một header để chọn trực tiếp:

~~~text
level = request.headers["X-Log-Level"]
eventType = request.headers["X-Event-Type"]
~~~

trừ khi đó là một giao thức đã được phân quyền và kiểm soát rất chặt, thường không cần với log phục vụ audit.

Thay vào đó:

~~~text
Code path: authentication denied
  -> eventType = "auth.denied"
  -> level = "warn"
  -> principal = auth context
  -> client labels = bounded, escaped data
~~~

### 14.3. Phòng chống log volume exhaustion

Một header dài và lượng request lớn có thể làm chi phí log tăng ngay cả khi không có CRLF:

- Giới hạn giá trị từng header được ghi;
- Hạn chế số fields/array elements;
- Có quota per-request và per-tenant nếu cần;
- Rate-limit repetitive error logging theo chính sách;
- Không log full request/response bodies mặc định;
- Redact PII và tokens;
- Đo collector ingestion/indexing cost;
- Không drop mọi security event mà không có chiến lược sampling/alert rõ.

Log security events cần đủ bằng chứng nhưng không nên biến mọi input tùy ý thành lượng dữ liệu vô hạn.

## 15. Quy trình thiết kế bản ghi an toàn

### Bước 1: Xác định nhu cầu quan sát

Với một endpoint, hỏi **cần log header nào để thực hiện mục tiêu gì?** Nếu chỉ cần đo request latency và HTTP status, có thể không cần User-Agent hoặc Referer.

### Bước 2: Phân loại provenance

Một field có thể đến từ:

- Server-generated constant;
- Authentication/authorization context;
- Trusted proxy metadata;
- Header do client gửi;
- Bản ghi từ queue/partner;
- Derived value sau URL parse hoặc normalization.

Không gộp chúng vào một field có tên gây hiểu nhầm **trustedClientIp** hoặc **actorId** nếu nguồn không đáng tin.

### Bước 3: Định nghĩa event schema

Ví dụ:

~~~text
eventType: enum do server sở hữu
timestamp: thời điểm do server/logger tạo
requestId: server generated
http.route: route template
http.status: integer từ response
http.userAgent: optional bounded escaped string
network.clientIp: provenance-aware canonical value
auth.principalId: authentication context
~~~

### Bước 4: Validate dữ liệu có cấu trúc

- ID: enum/UUID/traceparent theo grammar;
- IP: parser/canonical representation và trusted proxy chain;
- URL: URL parser + tránh query tokens;
- String để tham khảo: bounded, escaped;
- Secret: remove/redact;
- Header duplicates: chính sách nhất quán.

### Bước 5: Serialize bằng logger phù hợp

Ưu tiên structured logger JSON/event transport. Không tự ghép JSON strings hoặc thêm raw text bên ngoài serializer. Kiểm tra collector hiểu một event là một record.

### Bước 6: Kiểm soát downstream

Bảo đảm SIEM parser, HTML viewer, terminal formatter và CSV export đều áp encoding phù hợp. Một record đúng JSON không tự an toàn trong mọi context tiêu thụ.

### Bước 7: Test và giám sát

Tạo canary CR/LF nội bộ, test record count, schema, source attribution, logging secrets và resource quota. Theo dõi parser failures, multiline rate và schema violations.

## 16. Kiểm thử log header injection an toàn

Một bài kiểm thử tốt nên xác minh **log record boundary** chứ không cần cố gửi một raw HTTP request bất thường qua Internet. Trong môi trường test, có thể tạo trực tiếp một object chứa header value và gọi **log formatting function**. Sau đó quan sát số record và event fields.

### 16.1. Fixture có CR/LF ở dạng string escape

Giả sử client-controlled value:

~~~javascript
const injectedUa =
  "BrowserX\r\n2026-11-30T10:00:01Z WARN auth.login_succeeded actor=admin";
~~~

Chuỗi này được tạo trong unit test, không phải một header hợp lệ mà mọi HTTP server đều nhận. Nó giúp kiểm tra rằng **dù một dữ liệu chứa newline đi tới logging boundary, ranh giới log event vẫn không bị thay đổi**.

Oracle:

~~~text
Một lần gọi logRequestSummary(...)
  -> đúng 1 JSON event được tạo
  -> eventType vẫn là http.request.completed
  -> level vẫn là info
  -> actor/principal không được suy ra từ User-Agent
  -> CR/LF trong userAgent được escape thành data
  -> không có event auth.login_succeeded giả
~~~

### 16.2. Unit test cho Node.js helper

Dùng module chứa **escapeControlCharacters** trong mục 9 và các assertions minh họa:

~~~javascript
import assert from "node:assert/strict";

// Giả sử escapeControlCharacters được export từ module under test.
assert.equal(
  escapeControlCharacters("BrowserX\r\nnext"),
  "BrowserX\\u000d\\u000anext"
);

assert.equal(
  escapeControlCharacters("A\u001b[31mB"),
  "A\\u001b[31mB"
);

assert.equal(
  escapeControlCharacters("A\u2028B"),
  "A\\u2028B"
);

const userAgent =
  "BrowserX\r\nINFO fake-event principal=admin";

const record = {
  timestamp: "2026-11-30T10:00:00Z",
  level: "info",
  eventType: "http.request.completed",
  userAgent: escapeControlCharacters(userAgent)
};

const serialized = JSON.stringify(record);

assert.equal(serialized.includes("\r"), false);
assert.equal(serialized.includes("\n"), false);
assert.equal(
  JSON.parse(serialized).eventType,
  "http.request.completed"
);
assert.equal(
  JSON.parse(serialized).level,
  "info"
);
assert.ok(
  JSON.parse(serialized).userAgent.includes("\\u000a")
);
~~~

Ở đây **serialized** không có ký tự newline thực ở giữa record. Khi logger tự thêm đúng **một** dấu xuống dòng làm delimiter, một event vẫn tương ứng với một physical line.

**Không chỉ test substring:** Cần chắc chắn field **eventType** không đổi, actor không được bổ sung từ input, và collector có thể parse được record thật.

### 16.3. Unit test Python

Với helper ở mục 10:

~~~python
def test_safe_header_for_log():
    injected = "BrowserX\r\nERROR auth admin"
    sanitized = safe_header_for_log(injected)

    assert "\r" not in sanitized
    assert "\n" not in sanitized
    assert sanitized == (
        "BrowserX\\u000d\\u000aERROR auth admin"
    )

def test_control_unicode():
    sanitized = safe_header_for_log(
        "X\u001b[31mY\u2028Z"
    )

    assert "\x1b" not in sanitized
    assert "\u2028" not in sanitized
    assert "\\u001b" in sanitized
    assert "\\u2028" in sanitized
~~~

Những test này chỉ xác minh **field escaping helper**. Integration test còn phải xác minh rằng mọi code path thực sự dùng helper hoặc structured logger có policy tương đương.

### 16.4. Test collector end-to-end

Một integration test cần một stack quan sát có kiểm soát:

~~~text
Local test request / direct handler fixture
  -> actual application logger
  -> stdout/file transport
  -> collector/agent
  -> searchable event store
  -> query/count assertions
~~~

Với một request fixture:

- Chỉ tạo **một** event http.request.completed tương ứng, trừ những event phụ mà ứng dụng thực sự được thiết kế để ghi.
- Không có **auth.login_succeeded** event mới chỉ vì User-Agent giống log line.
- Collector parse đúng JSON, không đẩy nhiều record do newline trong data.
- Field **principalId** không bị tạo từ header.
- Field **sourceIp** có provenance phù hợp.
- Header bí mật không xuất hiện trong event store.
- Query/dashboard hiển thị userAgent như dữ liệu, không diễn giải thành HTML hoặc terminal controls.

Nếu HTTP ingress từ chối raw CR/LF ngay từ transport, test đó cũng đạt một lớp phòng thủ; nhưng vẫn cần **direct logger unit test** để xác minh sink trong trường hợp dữ liệu đến từ đường khác hoặc sau một bước transform.

### 16.5. Kiểm tra representation ở nhiều bước

Một mẫu text có thể tồn tại ở nhiều dạng:

~~~text
Header-like input:      "alpha%0d%0abeta"
Sau URL decode:        alpha + CR + LF + beta
Sau field escaping:    alpha\u000d\u000abeta
Sau JSON serialization: một JSON string value
Sau SIEM indexing:     một event, không tạo timestamp/level giả
~~~

Không coi percent-encoding luôn được decode. Đặt test theo **chuỗi các transform thật trong codebase** và assert ở ranh giới cuối.

### 16.6. Không dùng dữ liệu hay tài khoản thật

Nội dung giả có thể chứa từ **admin**, **login** hoặc **payment**, nhưng không cần gọi endpoint thanh toán hoặc thay đổi quyền thật. Hãy kiểm thử bằng fixture và sự kiện giả, không yêu cầu hệ thống thực hiện side effects. Với những luồng audit, dùng test identities và database cô lập.

## 17. Ma trận kiểm thử chuyên sâu

| ID | Nhóm | Tình huống | Kết quả mong đợi |
| --- | --- | --- | --- |
| LH-01 | Baseline | User-Agent bình thường | Một log event đúng schema |
| LH-02 | CRLF | User-Agent chứa CR+LF trong fixture | Không tạo event/dòng giả |
| LH-03 | LF | Chỉ chứa LF | LF được escaped/không thay record boundary |
| LH-04 | CR | Chỉ chứa CR | Không thay hiển thị/cấu trúc record |
| LH-05 | TAB | Có tab trong header field | Không phá parser dạng cột |
| LH-06 | NUL | Có ký tự NUL | Không truncate hoặc phá downstream |
| LH-07 | ESC | Chứa ANSI escape control | Hiển thị escaped, không điều khiển terminal |
| LH-08 | Unicode | Chứa U+0085 | Không tạo dòng ảo trong viewer |
| LH-09 | Unicode | Chứa U+2028 | Không tạo multiline event ngoài policy |
| LH-10 | Unicode | Chứa U+2029 | Không tạo paragraph/record giả |
| LH-11 | Encoding | Text literal %0d%0a không decode | Giữ data literal theo contract |
| LH-12 | Encoding | Code path thực hiện URL decode | Control characters được xử lý tại sink |
| LH-13 | Encoding | Double-decoding không được dự kiến | Không bypass validation |
| LH-14 | Size | Header vừa bằng limit | Hành vi boundary nhất quán |
| LH-15 | Size | Header vượt limit | Truncate/reject theo policy |
| LH-16 | Multi-value | Header có nhiều values | Chuẩn hóa không nối newline |
| LH-17 | Duplicate | Hai request ID headers | Reject/chọn policy nhất quán |
| LH-18 | Missing | Không có User-Agent | Không lỗi và không tạo string "undefined" có ý nghĩa sai |
| LH-19 | Type | Header field array/object trong mock | Type validation áp dụng |
| LH-20 | Schema | Header chứa text "level=ERROR" | Event level vẫn do server quyết định |
| LH-21 | Schema | Header chứa text "actor=admin" | Principal không đổi |
| LH-22 | Schema | Header chứa text "event=auth.success" | Event type không đổi |
| LH-23 | Schema | Raw headers được spread vào event | Test phát hiện collision, không cho phép |
| LH-24 | Auth | Authorization header có token | Không log secret |
| LH-25 | Auth | Cookie có session ID | Không log secret |
| LH-26 | Referrer | URL có query token | Không ghi token raw |
| LH-27 | Client IP | Client tự gửi X-Forwarded-For | Không làm giả authoritative IP |
| LH-28 | Proxy | Trusted proxy chain hợp lệ | Truy xuất IP theo policy |
| LH-29 | Proxy | Backend được truy cập trực tiếp | Không tin forwarded metadata |
| LH-30 | Correlation | External request ID sai format | Reject/replace theo contract |
| LH-31 | Correlation | External request ID hợp lệ | Truy vết đúng, không trao quyền |
| LH-32 | Java | SLF4J placeholder với raw CRLF | Test phát hiện newline nếu không escape |
| LH-33 | Node | JSON.stringify một structured event | Một JSON record |
| LH-34 | Python | JSON formatter | Một JSON event, string được encode |
| LH-35 | Collector | JSONL line splitting | Không sinh record từ header |
| LH-36 | Collector | Log từ nhiều processes | Không interleave sai record |
| LH-37 | Viewer | User-Agent chứa HTML-like text | Hiển thị text, không thành DOM |
| LH-38 | Terminal | Header chứa ESC | CLI hiển thị escaped |
| LH-39 | CSV export | Header giống công thức spreadsheet | Export theo CSV/spreadsheet policy |
| LH-40 | SIEM query | Header dùng làm search filter | Không query injection |
| LH-41 | Audit | Header giả dạng auth success | Không sinh audit event thật |
| LH-42 | Audit | Header giả dạng timestamp | Server timestamp không đổi |
| LH-43 | Storage | Queue replay lại header-like value | Cùng log policy tại consumer |
| LH-44 | Failure | JSON serializer/formatter lỗi | Không fallback raw log data |
| LH-45 | Failure | Collector parse lỗi | Alert/metric, không drop lặng lẽ audit |
| LH-46 | Volume | Nhiều headers lớn | Có quotas/rate limits |
| LH-47 | Upgrade | Logger/collector thay version | Regression tiếp tục PASS |
| LH-48 | Privacy | Export toàn bộ log | Permission/retention/redaction đúng |
| LH-49 | Context | MDC giữ từ request trước | Không trộn principal/tenant |
| LH-50 | Mixed sinks | Dependency ghi plain text chung JSONL stream | Được tách hoặc chuẩn hóa |
| LH-51 | HTTP parser | Raw CRLF trên HTTP ingress bị reject | Hành vi được ghi nhận và phân biệt với sink test |
| LH-52 | Downstream | Copy data sang email/report | Encoding lại theo ngữ cảnh |
| LH-53 | Forensic | Giả sự kiện với principal nhạy cảm | Chỉ xuất hiện như data field |
| LH-54 | Availability | Collector queue bị đầy | Backpressure/retry có giới hạn |
| LH-55 | Tenant | Header có tenant ID khác | Không thay authenticated tenant context |

### 17.1. Không chỉ so sánh số dòng nhìn thấy trên màn hình

Một log viewer có thể wrap một field dài thành nhiều dòng thị giác mà vẫn chỉ có **một event đúng schema**. Cần phân biệt:

- **Physical newline trong log transport**;
- **Serialized JSON string escape**;
- **Một record trong event store**;
- **Visual text wrapping trong dashboard**.

Oracle nên ưu tiên **event count và parsed fields**, sau đó mới đánh giá cách hiển thị. Một trường bị xuống dòng do CSS wrap không nhất thiết là log forging.

### 17.2. Đừng kiểm tra một API giả thay vì đường production

Một helper test riêng có thể escape đúng, nhưng middleware thực tế vẫn gọi **console.log(req.headers)** hoặc logger khác. Integration test cần chạy đúng code path và logging configuration của production, trong môi trường có dữ liệu giả.

### 17.3. Regression cho multi-tenant và correlation

Tạo hai request từ tenant A và B với external request ID giống nhau, nhưng server-generated request IDs khác nhau. Kiểm tra:

- Hai sự kiện không bị gộp;
- Principal/tenant được lấy từ authentication context;
- External ID chỉ là tham chiếu phụ được validate;
- MDC/request context được dọn sạch;
- Query correlation không vô tình trộn dữ liệu khác tenant.

## 18. Tình huống thực tế và quyết định bảo vệ

### 18.1. API ghi User-Agent khi phát hiện lỗi 500

**Rủi ro:** Một error logger nối raw User-Agent vào dòng log. Nếu có newline sau các biến đổi của pipeline, analyst thấy một log line giả.

**Khắc phục:** Chỉ ghi bounded, escaped User-Agent trong một structured event. Ghi errorCode và traceId theo nguồn đáng tin; không trả toàn bộ exception stack về client.

### 18.2. Hệ thống phát hiện truy cập từ IP đáng ngờ

**Rủi ro:** Dashboard dùng X-Forwarded-For như authoritative client IP mà không cấu hình trusted proxies. Tác nhân có thể tự gửi header nhằm làm sai attribution.

**Khắc phục:** Chỉ tin forwarded headers từ proxy hops đã được định nghĩa; giữ provenance và khả năng giải thích source IP. Không coi raw header là bằng chứng pháp lý hoặc bảo mật xác thực.

### 18.3. Correlation ID từ request dùng làm tên file log

**Rủi ro:** Header X-Request-ID được đưa vào đường dẫn file, mở thêm nguy cơ path traversal, filename confusion hoặc tạo quá nhiều file.

**Khắc phục:** Sử dụng server-generated ID với format cố định. Không để client quyết định file path, log filename hoặc index name. Truyền external ID như một string data field riêng.

### 18.4. Header chứa URL được đưa vào CSV export

**Rủi ro:** Log storage lưu đúng JSON, nhưng export báo cáo tạo một spreadsheet cell từ raw field. Công cụ bảng tính có thể diễn giải giá trị bắt đầu bằng cú pháp công thức.

**Khắc phục:** Dùng CSV writer đúng và chính sách neutralization cho cell theo consumer; kiểm tra encoding khi xuất, không chỉ khi log.

### 18.5. Dashboard quản trị tự render log message thành HTML

**Rủi ro:** Một User-Agent chứa HTML-like text được đưa vào innerHTML, tạo HTML injection/XSS ở log viewer.

**Khắc phục:** Render log fields bằng textContent hoặc framework text escaping. Một HTML sanitizer chỉ cần khi sản phẩm thực sự hỗ trợ rich text, điều thường không cần với audit logs. Dùng CSP/Trusted Types để bổ sung.

### 18.6. Security alert dựa vào regex trên raw log lines

**Rủi ro:** Nếu detector tìm các chuỗi như **login=success** trong bất kỳ dòng nào, một giá trị header có cùng chuỗi có thể tạo false positive hoặc che khuất sự kiện thật.

**Khắc phục:** Detection rules nên dựa trên **structured eventType**, **principalId** và **decision** do server sinh, không dựa vào text tự do của header. Với log legacy, cần phân biệt nguồn và độ tin cậy của từng field.

### 18.7. Service A ghi JSON, service B ghi log text

**Rủi ro:** Collector cấu hình multiline parser hoặc regex phù hợp service B nhưng áp cho service A, khiến event split/merge sai.

**Khắc phục:** Định nghĩa format/transport theo service, tránh trộn JSONL và raw text trong cùng nguồn; test collector bằng fixture end-to-end. Tracing metadata phải được validation nhất quán.

### 18.8. Middleware debug bật “log all headers”

**Rủi ro:** Đội vận hành bật debug mode để xử lý lỗi, vô tình ghi Authorization, Cookie hoặc token của khách hàng vào central logging.

**Khắc phục:** Debug logging phải theo allowlist/redaction mặc định. Quyền bật debug, thời hạn retention và phạm vi traffic cần được giới hạn. Tránh “tắt redaction tạm thời” trên môi trường chứa secret thật.

## 19. Giám sát và xử lý sự cố

### 19.1. Những metric hữu ích

| Metric | Mục đích |
| --- | --- |
| **log_event_serialization_error_total** | Phát hiện formatter không serialize được |
| **log_record_parse_error_total** | Collector gặp record sai cấu trúc |
| **log_untrusted_control_chars_total** | Tần suất field có control characters trước escaping |
| **log_field_truncated_total** | Số field vượt giới hạn |
| **log_header_redacted_total** | Quan sát hoạt động redaction |
| **log_ingest_bytes_total** | Theo dõi lưu lượng log |
| **log_ingest_drop_total** | Xác định loss do quota/collector |
| **log_late_or_duplicate_event_total** | Truy vết event bị lặp hoặc đến trễ |
| **trusted_proxy_chain_invalid_total** | Theo dõi proxy header sai policy |
| **external_correlation_id_invalid_total** | Theo dõi correlation values không hợp lệ |
| **audit_event_schema_violation_total** | Cảnh báo eventType/field không đúng schema |
| **log_viewer_render_error_total** | Phát hiện lỗi viewer/HTML formatting |

Không cần ghi raw header đầy đủ vào telemetry chỉ để biết nó chứa control characters. Có thể ghi **reason code, độ dài và loại ký tự** ở mức tổng hợp.

### 19.2. Quy trình khi phát hiện log forging

1. Xác định source/log pipeline nào hiển thị event bất thường.
2. Kiểm tra record gốc trong structured store và raw transport nếu có quyền.
3. So sánh **server-generated request ID**, eventType, source authentication context và trace.
4. Xác minh liệu một header data field chứa dòng trông giống log metadata hay không.
5. Xác định logger, collector hoặc viewer đã xử lý newline/controls như thế nào.
6. Không mặc định kết luận admin login hoặc payment action từ một raw text line.
7. Khắc phục tại **log boundary** và thêm regression.
8. Đánh giá tác động tới forensic, alert và audit records có liên quan.

Đối với hệ thống yêu cầu bằng chứng kiểm toán, cần quy trình đánh dấu **độ tin cậy và provenance** của event. Không xóa log chứa dữ liệu đáng ngờ trước khi thực hiện retention/forensic policy phù hợp.

### 19.3. Phòng mất log khi quá tải

Nếu quá nhiều request chứa header dài làm collector nghẽn:

- Áp per-field và per-record byte quotas;
- Rate limit spam requests theo policy;
- Bounded queue và backpressure;
- Ưu tiên retention cho security-critical event types;
- Đo dropped-event metrics;
- Tách debug verbose logs khỏi audit logs;
- Không ghi raw request body/headers vô hạn.

Một hệ thống chỉ “cắt bớt log” mà không quan sát loss có thể bỏ lỡ sự cố thật. Cần chính sách rõ về **availability và integrity** của audit trail.

## 20. Những sai lầm thường gặp

### “Header là metadata do browser gửi nên đáng tin”

Không. Client có thể tự đặt nhiều headers; ngay cả User-Agent và Referer cũng không phải chứng cứ xác thực. Một proxy chỉ làm tăng độ tin cậy khi topology và trust configuration được thiết kế rõ.

### “HTTP server từ chối raw CRLF nên ứng dụng không cần bảo vệ log”

Không đầy đủ. Dữ liệu có thể đến qua decode, queue, storage, test doubles hoặc dependencies. Phải bảo vệ **điểm dữ liệu được serialize thành log**.

### “Chỉ thay CRLF hoàn chỉnh là đủ”

Không. CR hoặc LF riêng lẻ có thể làm sai hiển thị. Còn TAB, ESC, NEL, Unicode separators và các control characters khác tùy log sink/viewer.

### “%0d%0a trong mọi header đều là newline”

Không. Đó chỉ là text percent-encoded khi không có bước URL decode. Kiểm thử phải dựa trên **đường transform thực tế**.

### “Parameterized SLF4J tự escape tất cả input”

Không. Placeholder phân tách format và argument, không tự neutralize newline trong plain-text log layout. Cần field encoding hoặc structured layout phù hợp.

### “JSON logging là giải pháp hoàn chỉnh cho mọi log injection”

Không. JSON serializer giúp bảo vệ cấu trúc string/record khi dùng đúng, nhưng viewer, SIEM query, CSV export, redaction, schema collisions và mixed log formats vẫn cần phòng vệ.

### “Ghi tất cả headers sẽ giúp điều tra chính xác hơn”

Thường gây quá nhiều dữ liệu và lộ secrets. Chỉ ghi header có mục đích quan sát rõ, ở dạng rút gọn, giới hạn và đã redacted.

### “X-Forwarded-For luôn là IP thật”

Sai. Nếu không thiết lập trusted proxy boundary, client có thể tự gửi giá trị này. Cần xem remote socket/proxy chain và provenance.

### “Request ID từ client có thể dùng làm principal hoặc audit identity”

Không. Correlation không phải authentication. Dùng server-generated ID hoặc external ID đã validate, tách khỏi principal/tenant.

### “Log viewer chỉ xem text nên không thể có XSS”

Không chắc. Viewer tự viết có thể dùng innerHTML hoặc raw HTML template. Dữ liệu log vẫn là untrusted strings ở browser sink.

### “Escaping HTML ở đầu vào là đủ cho terminal và CSV”

Không. HTML, terminal controls, CSV/spreadsheet formula và log line framing là các ngữ cảnh khác nhau. Encode theo sink cuối.

### “Một dòng trong viewer bằng một event”

Không nhất thiết. Text wrapping có thể hiển thị nhiều dòng dù JSONL vẫn một record; ngược lại collector có thể merge/split sai. Cần kiểm tra event count và parsed schema.

### “Nếu event đã có chữ ký thì nội dung header là sự thật”

Không. Chữ ký/tamper-evident storage bảo vệ integrity của record đã ghi, không chứng minh client-provided strings là sự kiện xác thực.

### “Chỉ cần log input đã sanitize ở HTTP controller”

Có thể không đủ. Middleware, exception handler, proxy hoặc background worker có thể log dữ liệu trước/sau controller. Cần inventory tất cả log sinks.

### “Không có CRLF nghĩa là không thể giả mạo security event”

Không đúng hoàn toàn. Header value còn có thể chứa text gây hiểu nhầm, field collision, trace ID spoofing hoặc JSON field override nếu schema bị kiểm soát sai. Cần bảo vệ **event provenance** cùng record framing.

## 21. Checklist review pull request

- [ ] Đã inventory tất cả nơi ghi headers vào proxy, application, middleware, error handlers, jobs và observability agents.
- [ ] Không coi bất kỳ client-provided header value nào là authentication hoặc authorization evidence.
- [ ] Chỉ log những headers thực sự cần, không log raw full headers mặc định.
- [ ] Authorization, Cookie, Set-Cookie, API keys và session tokens được redact/omit.
- [ ] Event timestamp, level, type, principal, tenant, status do server hoặc trusted context quyết định.
- [ ] Untrusted headers nằm trong data fields riêng, không spread vào event root.
- [ ] JSON/event serializer được dùng đúng; không tự nối strings thành JSON hoặc log line.
- [ ] Mỗi log call tạo một event có framing nhất quán qua logger → collector.
- [ ] CR, LF, CRLF, TAB, NUL, ESC, C0/C1 và Unicode separators được xử lý theo sink policy.
- [ ] Không giả định percent-encoded text tự động được decode; validation xét đúng transform pipeline.
- [ ] Header values có type, length, UTF-8 byte và output budget khi phù hợp.
- [ ] Header names và field mapping có allowlist; không cho value quyết định field/event names.
- [ ] Request ID/trace ID có schema; external ID tách khỏi server-generated identity.
- [ ] Trusted proxy hops được cấu hình rõ; forwarded headers không được tin khi direct backend access.
- [ ] Duplicate headers/multi-value headers được xử lý theo contract; không ghép bằng newline.
- [ ] Referer/URL headers được parse/rút gọn; tránh ghi query tokens và PII.
- [ ] SLF4J, Python logging và Node.js logging được kiểm tra formatter thực tế, không dựa vào placeholders như sanitizer.
- [ ] MDC/request context được clear, không trộn tenant giữa requests.
- [ ] Log viewer dùng text encoding; không đưa raw header vào innerHTML.
- [ ] Terminal output neutralize ESC/controls; CSV export bảo vệ spreadsheet formula context.
- [ ] SIEM queries không nối raw strings thành truy vấn.
- [ ] Có unit tests với CRLF trong memory, không phụ thuộc wire-level HTTP parser có nhận newline không.
- [ ] Có integration tests xác minh event count, parsed schema, provenance và collector framing.
- [ ] Có test Authorization/Cookie không lộ và audit event không bị giả mạo.
- [ ] Có quota cho header size, record size, log volume, queue/concurrency và retention.
- [ ] Error handling không fallback từ structured logging sang raw log text không kiểm soát.
- [ ] Cập nhật logger, collector, proxy hoặc dashboard phải chạy regression tests.
- [ ] Monitoring theo dõi parsing errors, truncation, redaction, dropped events và schema violations.
- [ ] Kiểm thử sử dụng fixture và tài khoản giả, không chạy payload bất thường lên hệ thống ngoài phạm vi.

## 22. Câu hỏi tự đánh giá

**Câu 1.** Vì sao User-Agent không nên được coi là metadata đáng tin để tạo audit event?

**Trả lời:** User-Agent chủ yếu do client chọn và có thể mang dữ liệu tùy ý. Nó chỉ nên được ghi như bounded data field, không quyết định event type, actor hoặc quyền.

**Câu 2.** Log header injection khác HTTP response splitting ở điểm nào?

**Trả lời:** Log header injection ảnh hưởng **cấu trúc hoặc diễn giải bản ghi log**, còn response splitting ảnh hưởng **cú pháp response HTTP**. Chúng có thể liên quan CRLF nhưng khác sink.

**Câu 3.** CR và LF khác nhau ra sao?

**Trả lời:** CR là U+000D, LF là U+000A; CRLF là cặp hai ký tự. Một số log formats hoặc tools có thể bị ảnh hưởng bởi từng ký tự riêng, không chỉ cặp CRLF.

**Câu 4.** Nếu HTTP server từ chối header chứa LF, đã đủ chứng minh logger an toàn chưa?

**Trả lời:** Chưa. Dữ liệu có thể đi qua storage/queue/decoder hoặc các code paths khác. Cần kiểm thử trực tiếp log formatter và log collector.

**Câu 5.** Chuỗi %0d%0a có phải newline thật không?

**Trả lời:** Không nếu chưa URL decode. Chỉ khi một bước transform có ngữ nghĩa chuyển nó thành CR/LF thì log sink mới nhận control characters thực.

**Câu 6.** Vì sao logger.info với placeholder không tự ngăn log forging trong plain-text layout?

**Trả lời:** Placeholder thường giúp format arguments nhưng không tự escape newline trong argument. Nếu layout ghi nguyên string, newline vẫn có thể thay physical line boundary.

**Câu 7.** Structured JSON logging giúp gì?

**Trả lời:** Nó tách event schema và value, dùng serializer để giữ CR/LF như dữ liệu string, tránh một giá trị tự thành record mới khi framing đúng. Tuy vậy phải kiểm soát redaction, size, viewer và downstream contexts.

**Câu 8.** Vì sao spread raw req.headers vào event object có thể nguy hiểm dù không có CRLF?

**Trả lời:** Header names/values có thể trùng field schema, làm sai event identity hoặc gây index/schema collision. Nên map field theo allowlist và namespace riêng.

**Câu 9.** Làm sao biết X-Forwarded-For có đáng tin?

**Trả lời:** Phải biết topology/trusted proxy hops, ingress có xóa/ghi đè client-supplied values và backend có thể được truy cập trực tiếp không. Không chỉ kiểm tra header có tồn tại.

**Câu 10.** Vì sao không ghi Authorization hoặc Cookie vào log để debug?

**Trả lời:** Chúng thường chứa credentials/session data, có thể bị lộ qua log storage, SIEM, export hoặc người có quyền đọc log. Nên dùng redaction và ghi metadata tối thiểu.

**Câu 11.** Một JSON log đã an toàn về record boundary có thể gây DOM XSS không?

**Trả lời:** Có nếu log viewer lấy field text và đưa vào innerHTML. Cần textContent/HTML encoding tại điểm viewer.

**Câu 12.** Vì sao một CSV export từ log có thể tạo thêm rủi ro?

**Trả lời:** Spreadsheet có thể diễn giải cell chứa cú pháp công thức. CSV writer/escaping và formula-neutralization theo consumer cần được xét riêng với CRLF.

**Câu 13.** Dùng signed log store có chứng minh header value phản ánh sự kiện thật không?

**Trả lời:** Không. Chữ ký giúp phát hiện thay đổi của record đã ghi, không biến chuỗi client-provided thành authentication evidence.

**Câu 14.** Test oracle mạnh nhất với CRLF fixture là gì?

**Trả lời:** Một lời gọi ghi event tạo đúng một parsed event; timestamp/level/eventType/principal do server giữ nguyên; CR/LF nằm trong escaped value; không có event giả trong collector.

**Câu 15.** Nếu dashboard wrap userAgent thành ba dòng, có phải log forging không?

**Trả lời:** Không nhất thiết. Visual wrapping khác với physical record boundaries hoặc event count. Cần kiểm tra dữ liệu/structure trong collector.

**Câu 16.** Log injection và thiếu authorization có quan hệ ra sao?

**Trả lời:** Header có thể giả mạo actor/tenant trong log nếu code tin sai nguồn, trong khi authorization thật phải dựa trên auth context server-side. Một log không bị CRLF vẫn có thể sai attribution nếu dùng header làm quyền.

**Câu 17.** Vì sao cần test collector thay vì chỉ test escape helper?

**Trả lời:** Collector có thể parse multiline, merge/split, sửa field hoặc dùng format khác. Cần xác minh end-to-end rằng một event vẫn là một event và hệ thống alert dùng field đáng tin.

## Kết luận

**Log header injection là lỗi vượt ranh giới giữa dữ liệu HTTP header không tin cậy và cấu trúc có thẩm quyền của log event.** CR/LF có thể tạo dòng giả trong logging dạng text; các controls, Unicode separators và mã ANSI có thể ảnh hưởng cách công cụ vận hành hiển thị, còn những trường như X-Forwarded-For hoặc X-Request-ID có thể tạo sai lệch danh tính và correlation nếu bị tin quá mức.

Phòng vệ vững chắc không chỉ là thay newline. Hãy **giới hạn và chọn lọc header cần ghi, xác định field provenance, tạo event schema do server sở hữu, dùng structured serialization, escape controls, redact secrets và kiểm soát collector/viewer/export theo từng ngữ cảnh**. Test một fixture CRLF nhỏ đã đủ kiểm tra record integrity: dữ liệu phải ở lại trong **một value**, không trở thành **một sự kiện thật**. Đồng thời kiểm tra proxy trust, phân quyền, log quotas và telemetry để audit trail đáng tin cậy trong cả điều tra bảo mật lẫn vận hành hàng ngày.

