# Kiểm tra Host, scheme, đường dẫn và header chuyển tiếp

Một API gọi bằng HTTPS trả về HTTP 404 qua ingress nhưng truy cập trực tiếp backend lại thành công. Một website chuyển hướng liên tục giữa HTTP và HTTPS dù chứng thư TLS hợp lệ. Một RPC gRPC có thể bắt tay TCP/TLS được, nhận HTTP status 200, nhưng client vẫn báo UNIMPLEMENTED. Những triệu chứng này có thể xuất hiện khi **Host**, **scheme**, **đường dẫn (path)** hoặc **header chuyển tiếp** bị thay đổi giữa client, reverse proxy và ứng dụng.

Bài thuộc chương **HTTP và gRPC** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là xây dựng quy trình kiểm tra từ DNS, IP, route, TCP và TLS đến HTTP/gRPC, xác định mỗi hop thực sự nhận những trường nào, dùng công cụ và log để khoanh vùng nguyên nhân thay vì thay cấu hình theo phỏng đoán. Bài tập trung vào cách đọc và đối chiếu bằng chứng; các lệnh ghi rõ phạm vi thử và các thay đổi tiềm ẩn rủi ro. Những hostname **api.example.test**, **grpc.example.test**, IP **192.0.2.10**, **192.0.2.11**, các request ID và dòng log dưới đây là **ví dụ minh họa**, không phải hệ thống thật.

## 1. Vấn đề cần giải quyết: cùng request nhưng mỗi hop nhìn thấy gì?

Trong hệ thống hiện đại, một request có thể đi qua nhiều thành phần:

~~~mermaid
flowchart LR
    C["Client<br/>https://api.example.test/api/v1/items"] --> E["Edge / WAF<br/>TLS termination"]
    E --> I["Ingress / Reverse proxy<br/>Host, scheme, path, Forwarded"]
    I --> A["Backend HTTP hoặc gRPC"]
    E -. "request ID, raw URI" .-> L["Log / tracing"]
    I -. "upstream route, rewritten URI" .-> L
    A -. "handler, RPC status, response" .-> L
~~~

Một request ban đầu của người dùng có thể có bốn thuộc tính khác với những gì backend nhận:

| Thuộc tính | Client gửi/định truy cập | Backend có thể nhìn thấy | Nguồn gây khác biệt |
| --- | --- | --- | --- |
| **Host/authority** | api.example.test | api.example.test hoặc tên upstream nội bộ | Proxy thay Host hoặc :authority |
| **Scheme** | https | http nếu TLS kết thúc ở edge và backend dùng HTTP | TLS termination, reconstruction từ Forwarded |
| **Path và query** | /api/v1/items?id=42 | /v1/items?id=42 hoặc /items?id=42 | Strip prefix, rewrite, decode/normalize |
| **Client IP / origin metadata** | Kết nối từ máy client | IP của proxy gần backend | NAT, reverse proxy và X-Forwarded-For |

Nếu backend trả 404, không được mặc định API route sai: có thể ingress đã xóa hoặc thêm prefix. Nếu ứng dụng tạo Location: http://... dù người dùng vào https://..., ứng dụng có thể không nhận đúng external scheme. Nếu gRPC trả UNIMPLEMENTED, kiểm tra **tên service/method trong :path** và routing ở HTTP/2 trước khi quy cho firewall.

**Nguyên tắc điều tra:** quan sát request ở ít nhất hai ranh giới, giữ cùng request ID/thời gian, và phân biệt dữ liệu gốc với dữ liệu đã được một proxy đáng tin xác nhận.

## 2. Host trong HTTP/1.1 và :authority trong HTTP/2, HTTP/3

### HTTP/1.1

Ví dụ một HTTP request thường gặp:

~~~http
GET /api/v1/items?id=42 HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-ID: lab-req-001
~~~

**Host** cho biết authority mà request muốn tới, bao gồm tên host và cổng khi cần. Nhiều dịch vụ cùng nghe trên một IP:port có thể dùng Host để chọn virtual host. HTTP/1.1 yêu cầu Host trong request theo quy tắc giao thức; header Host không phải bằng chứng hostname đã được chứng thư TLS xác minh.

Ví dụ các giá trị có ý nghĩa khác nhau:

~~~text
Host: api.example.test
Host: api.example.test:8443
Host: shop.example.test
~~~

Nếu một hệ thống lưu canonical hostname và kiểm tra port, hai cách gửi authority có/không có port có thể cho kết quả khác nhau theo thiết kế. Tránh tự suy rằng mọi app đều chuẩn hóa cổng giống nhau.

### HTTP/2 và HTTP/3

HTTP/2 biểu diễn request bằng các **pseudo-header**; HTTP/3 dùng các trường pseudo-header tương tự trên QUIC:

~~~text
:method     GET
:scheme     https
:authority  api.example.test
:path       /api/v1/items?id=42
accept      application/json
~~~

Chúng là những trường ở lớp HTTP, không phải dòng văn bản HTTP/1.1 thật trên dây. Một reverse proxy có thể chuyển HTTP/2 từ client thành HTTP/1.1 tới backend, hoặc giữ HTTP/2; kiểm tra **protocol ở từng đoạn**. Với HTTP/2, pseudo-header có quy tắc riêng về thứ tự/tính hợp lệ và không được tùy ý giả lập bằng một header thường. Nếu một request vừa có Host vừa có :authority, sự không nhất quán có thể bị server/proxy từ chối hoặc diễn giải theo chính sách.

**Không nhầm :authority với SNI:** SNI nằm trong TLS ClientHello và giúp chọn chứng thư/TLS virtual host; Host hoặc :authority được ứng dụng HTTP dùng sau TLS handshake. Hai tên thường giống nhau nhưng có thể khác vì proxy, HTTP/2 connection reuse/coalescing hoặc cấu hình đặc thù. Chứng thư TLS hợp lệ cho tên nào và HTTP request nhắm tới authority nào là **hai phép kiểm riêng**. HTTP 421 Misdirected Request có thể xuất hiện khi server không thể phục vụ authority trên kết nối đã dùng.

### Khi qua forward proxy

Với HTTP proxy, request có thể dùng absolute-form cho HTTP không mã hóa, hoặc CONNECT để tạo tunnel cho HTTPS. Đừng suy từ chuỗi Host đơn lẻ rằng proxy đã terminate TLS. Trong HTTPS tunnel thông thường, HTTP Host/:authority của website nằm **bên trong phiên TLS** giữa client và website; proxy chỉ chuyển dữ liệu qua tunnel nếu không kiểm tra TLS.

## 3. Scheme: HTTPS bên ngoài không bảo đảm backend thấy HTTPS

**Scheme** là thành phần giao thức của URL, ví dụ http hoặc https. Nó ảnh hưởng đến redirect URL, secure cookies, các liên kết tuyệt đối, callback OAuth/OIDC, origin policy và một số kiểm tra bảo mật. Khi một load balancer kết thúc TLS, có thể xuất hiện hai đoạn:

~~~text
Client -- HTTPS --> Edge / Reverse proxy -- HTTP --> Backend
  scheme=https                             kết nối nội bộ=http
~~~

Nếu backend chỉ nhìn scheme của **kết nối đến nó**, nó có thể nghĩ client dùng HTTP. Khi đó ứng dụng áp luật “ép HTTPS” và phát redirect sang https://api.example.test. Client vốn đang dùng HTTPS tới edge; edge lại chuyển sang HTTP backend, ứng dụng tiếp tục redirect, tạo **redirect loop**.

Để backend biết external scheme, proxy thường sử dụng **Forwarded: proto=https** hoặc **X-Forwarded-Proto: https**, và ứng dụng được cấu hình tin thông tin từ **đúng các proxy đáng tin cậy**. Không được lấy X-Forwarded-Proto do bất kỳ client ngoài Internet gửi để quyết định redirect/secure policy. Nếu sử dụng TLS re-encryption, backend có thể nhận HTTPS thật từ upstream, nhưng external scheme/hostname vẫn cần được hiểu theo kiến trúc.

### Một redirect loop minh họa

~~~text
1. Browser: GET https://api.example.test/login
2. Edge: kết thúc TLS; upstream HTTP tới backend
3. Backend thấy local scheme=http, phát:
   HTTP/1.1 301 Moved Permanently
   Location: https://api.example.test/login
4. Browser gọi lại URL HTTPS giống hệt
5. Các bước 2-4 lặp lại
~~~

**Bằng chứng cần có:** chuỗi Location và status 301/302/307/308 từ cùng request, scheme tại edge, trường proto mà backend nhận và cấu hình trusted proxy. Không thay HSTS, DNS hoặc chứng thư trước khi xác minh có phải loop vì tái tạo scheme sai không.

**Lưu ý về redirect:** 301/302 có thể dẫn tới thay đổi method theo hành vi client, trong khi 307/308 được thiết kế để giữ method/body; không đổi toàn bộ redirect code để sửa loop khi chưa đánh giá tác động đến POST và giao dịch.

## 4. Path và query: chuyển tiếp đúng byte nào, route tới handler nào?

Trong HTTP, **path** chỉ đường dẫn tài nguyên; query string nếu có là phần sau dấu hỏi. Routing có thể dùng raw path, path đã decode/normalize hoặc path sau rewrite tùy reverse proxy/framework. Những khác biệt nhỏ như slash cuối, dấu slash kép, percent-encoding và case sensitivity có thể khiến request vào handler khác.

Ví dụ một request:

~~~text
External URL: https://api.example.test/api/v1/items?sort=asc
External path: /api/v1/items
Query:         sort=asc
Ingress rule:  prefix /api/ -> backend; strip /api
Upstream path: /v1/items
Backend route: GET /v1/items
~~~

Nếu ingress **không strip /api**, backend nhận /api/v1/items và có thể trả 404. Nếu ingress strip quá mức thành /items, backend cũng 404. Nếu redirect Location dùng external path từ backend sai, client có thể bị đưa tới URL thiếu prefix.

### Các vị trí path có thể đổi

| Vị trí | Dữ liệu cần thu | Cạm bẫy |
| --- | --- | --- |
| Client | URL gốc, path, query, method | Browser có thể encode lại URL; redirect thay path |
| CDN/WAF | Raw request target, rule rewrite, HTTP version | Cache key hoặc normalization khác backend |
| Ingress | Original URI, path đã rewrite, route match và upstream pool | Strip prefix hai lần hoặc thêm slash sai |
| Backend | Handler path/method, query parameters | Framework tự decode hoặc mount subpath |
| Response | Location, Link, Set-Cookie Path | Tạo link tuyệt đối/relative theo origin sai |

**Không đồng nhất raw path với decoded/normalized path.** Một proxy và ứng dụng có thể xử lý %2F, %2e, chuỗi hai dấu slash và dấu chấm khác nhau; lệch chuẩn hóa có thể gây lỗi routing hoặc **rủi ro security bypass**. Khi kiểm tra, ưu tiên request mẫu vô hại và log ở từng điểm; không dò path traversal trên hệ thống sản xuất ngoài phạm vi được phép.

### Rewrite có thể gây lỗi chữ ký và xác thực

Nếu API ký request trên canonical path/query, reverse proxy thay đổi path, query ordering hoặc encoding có thể khiến chữ ký không còn hợp lệ. Nguyên nhân trực tiếp khi đó không nhất thiết là DNS/TLS. Kiểm tra thuật toán canonicalization theo hợp đồng API, không thử bỏ xác thực để “chứng minh mạng thông”.

## 5. Header chuyển tiếp: nguồn gốc, ý nghĩa và giới hạn

Trong kiến trúc reverse proxy, backend thường nhận kết nối từ IP proxy thay vì IP client. Proxy có thể chuyển thông tin về request ban đầu qua các header phổ biến:

| Header | Thông tin biểu thị | Lưu ý |
| --- | --- | --- |
| **Forwarded** | Cú pháp chuẩn hóa cho for, by, host, proto (RFC 7239) | Có thể chứa nhiều phần tử qua nhiều proxy; cần parse đúng cú pháp |
| **X-Forwarded-For** | Chuỗi địa chỉ nguồn qua proxy | Không mặc định IP đầu tiên là client thật nếu header do client tự chèn |
| **X-Forwarded-Host** | Host gốc mà proxy ghi nhận | Phải có trust boundary; có thể gây redirect sai nếu bị giả mạo |
| **X-Forwarded-Proto** | Scheme bên ngoài, ví dụ https | Đôi khi có nhiều proxy và nhiều giá trị; cần chính sách nguồn tin |
| **X-Forwarded-Port** | Port gốc từ phía client, nếu hạ tầng dùng | Quy ước triển khai, không phải thay thế mọi logic Host |
| **X-Forwarded-Prefix** | Prefix URL bên ngoài theo quy ước của một số hệ thống | **Không chuẩn hóa thống nhất**; framework có thể bỏ qua |
| **X-Request-ID / traceparent** | Liên kết request qua các hop | Không chứng minh xuất xứ nếu ID do client không tin cậy cung cấp |

Ví dụ một reverse proxy đáng tin ghi các header sau:

~~~http
GET /v1/items?id=42 HTTP/1.1
Host: api.internal.test
Forwarded: for=198.51.100.25;proto=https;host=api.example.test
X-Forwarded-For: 198.51.100.25, 10.0.0.5
X-Forwarded-Host: api.example.test
X-Forwarded-Proto: https
X-Forwarded-Prefix: /api
X-Request-ID: lab-req-001
~~~

Đây là **output minh họa**. Các tên miền và IP trong ví dụ không phải dữ liệu người dùng thật. Một hệ thống không nhất thiết gửi cả Forwarded và mọi X-Forwarded-*; nếu gửi đồng thời mà chúng **mâu thuẫn**, ứng dụng/proxy cần có quy tắc ưu tiên rõ ràng và log để điều tra. Không tự thêm header ở mọi hop rồi giả định sẽ được diễn giải đồng nhất.

### Header không tự mang tính tin cậy

Client bên ngoài **cũng có thể gửi**:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: admin.example.test
~~~

Nếu backend tin các giá trị này mà không xác minh source hop, nó có thể ghi sai IP người dùng, tạo redirect sai host, áp chính sách bảo mật sai hoặc để lộ đường dẫn quản trị. Những ví dụ này chỉ giải thích rủi ro **header spoofing**, không phải lời mời thử trên hệ thống không được phép.

Thực hành tốt:

1. **Edge proxy đáng tin** nên loại bỏ hoặc chuẩn hóa các header nguồn gốc do client không tin cậy gửi, rồi thiết lập lại từ kết nối và chính sách mà nó thực sự quan sát.
2. **Các proxy tiếp theo** có thể append theo một quy ước được quản trị; backend chỉ tin dải IP/địa chỉ peer thuộc tập proxy đáng tin.
3. **Xác định client IP theo chuỗi trust boundary**, không đơn giản lấy phần tử trái nhất của X-Forwarded-For.
4. **Host và scheme chuẩn hóa** cần được kiểm tra theo danh sách hostname/scheme được phép trước khi dùng để tạo URL tuyệt đối, chuyển hướng, email link hoặc callback bảo mật.
5. **Giảm lưu trữ dữ liệu cá nhân:** client IP, trace ID, query và header có thể nhạy cảm; log cần giới hạn quyền và che thông tin xác thực.

Với RFC 7239, tham số for có thể dùng giá trị IPv6, chuỗi được trích dẫn hoặc identifier đặc biệt; một bộ phân tích tự viết bằng cách tách dấu phẩy/chấm phẩy tùy tiện có thể sai. Sử dụng tính năng parsing/trusted proxy của framework hoặc gateway và kiểm tra theo chính sách.

## 6. Chụp hiện trạng trước khi thay cấu hình

Trong một ticket, ghi tối thiểu:

- **Thao tác thất bại:** URL đầy đủ (tránh đưa token vào log), method, path/query đã rút gọn nhạy cảm, HTTP status hay gRPC status, timestamp có múi giờ.
- **Nguồn và mạng:** client IP, VLAN/VPN, proxy, DNS resolver, backend/edge IP thực; chỉ một máy hay nhiều máy?
- **Kết nối:** DNS A/AAAA, route, TCP connect, TLS handshake, SNI/ALPN, cert chain và HTTP version.
- **Ứng dụng:** Host/:authority, scheme, path, request ID, có redirect không, handler nào được chọn.
- **Hạ tầng:** CDN/WAF/ingress/proxy, route rule, rewrite rule, upstream pool, trusted proxy policy.
- **So sánh:** cùng request qua ingress và từ mạng nội bộ/backend khi được phép; có giữ cùng Host/authority/scheme/path hay chưa?

Ví dụ mô tả chính xác:

> “Từ 10:20 UTC+7, GET https://api.example.test/api/v1/items trả 404 qua ingress. DNS và TLS frontend hợp lệ, TCP 443 kết nối được. Log ingress với request ID lab-req-001 ghi external path /api/v1/items, upstream path /items, trong khi backend khai báo route GET /v1/items. Một request nội bộ tới /v1/items trả 200. Chưa xác minh vì sao rule strip bỏ thêm /v1.”

Mô tả này tách **triệu chứng**, **cơ chế trực tiếp đang nghi vấn** và **nguyên nhân gốc** cần truy lịch sử thay đổi.

## 7. Bộ lệnh Linux/Windows để phân biệt lỗi mạng và HTTP

### Trước HTTP: tên, IP và tuyến

Trên Linux (thay IP/hostname bằng lab phù hợp):

~~~bash
date -Is
dig api.example.test A +short
dig api.example.test AAAA +short
getent ahosts api.example.test
ip -4 route get 192.0.2.10
ip -4 neigh show
~~~

Nếu DNS trả sai endpoint hoặc route tới gateway chưa hợp lệ, các lệnh HTTP sau có thể kiểm tra **nhầm backend**. DNS của terminal cũng có thể khác DNS-over-HTTPS/VPN/proxy của ứng dụng; cần ghi IP mà client thực kết nối.

Windows:

~~~powershell
Get-Date -Format o
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA
Get-NetIPConfiguration
Test-NetConnection -ComputerName api.example.test -Port 443
~~~

**TCP 443 mở không đồng nghĩa Host/scheme/path đã đúng**. Với Windows, sử dụng curl.exe để gọi chương trình curl thực nếu môi trường có alias curl khác.

### Kiểm tra HTTP/1.1 và HTTP/2 bằng curl

~~~bash
curl -v --http1.1 --connect-timeout 5 --max-time 15 \
  -D - -o /dev/null \
  'https://api.example.test/api/v1/items?id=42'

curl -v --http2 --connect-timeout 5 --max-time 15 \
  -D - -o /dev/null \
  'https://api.example.test/api/v1/items?id=42'
~~~

Lệnh --http2 cần bản curl có hỗ trợ HTTP/2. Các output verbose có thể cho thấy IP kết nối, TLS/ALPN, request method, Host hoặc pseudo-header, HTTP status, Location và header response. HTTP/2 dùng framing nhị phân; curl có thể trình bày pseudo-header dạng dễ đọc, không phải raw wire.

**Không dùng HEAD (curl -I) làm đối chứng duy nhất cho GET**: backend hoặc proxy có thể xử lý HEAD khác. Trong ví dụ này dùng GET và bỏ response body cục bộ để quan sát header; nếu endpoint thay đổi dữ liệu hoặc không an toàn, cần dùng API test được phê duyệt thay vì gửi GET/POST tùy tiện.

### Ghim frontend IP nhưng giữ hostname

~~~bash
curl -v --resolve api.example.test:443:192.0.2.10 \
  'https://api.example.test/api/v1/items?id=42'

curl -v --resolve api.example.test:443:192.0.2.11 \
  'https://api.example.test/api/v1/items?id=42'
~~~

**--resolve** chỉ định IP cho cặp hostname:port ở phía curl, còn URL vẫn giữ hostname cho SNI, xác minh chứng thư và Host/:authority khi kết nối trực tiếp thông thường. Điều này tốt hơn việc chỉ gọi https://192.0.2.10/ rồi thêm Host thủ công: SNI và hostname verification trong phép thử IP literal có thể **khác thực tế**, dẫn tới kết luận sai.

Nếu curl dùng explicit proxy, --resolve có thể không ép proxy kết nối tới IP mà bạn mong muốn. Kiểm tra biến proxy, output CONNECT và log proxy. Chỉ thử đường direct với quyền được phép, và ghi rõ rằng đó là phép thử **khác đường sản xuất**.

### Quan sát chuỗi redirect, không vô tình theo redirect vô hạn

~~~bash
curl -v -I --max-time 10 \
  'https://api.example.test/login'

curl -v -L --max-redirs 5 --max-time 20 \
  -o /dev/null \
  'https://api.example.test/login'
~~~

Phép thử -I gửi **HEAD** và chỉ giúp xem một cách nhanh Location; nó không thay thế GET thực. Với -L, theo dõi từng status/Location và external scheme/Host mà ứng dụng dựng ra. Tránh tự động follow redirect mang token/credential giữa các domain ngoài phạm vi được phép; không đăng thông tin Cookie, Authorization hoặc callback URL chứa secret vào ticket.

### Đọc thời gian HTTP để tách chậm mạng và chậm backend

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} status=%{http_code}\n' \
  'https://api.example.test/api/v1/items'
~~~

Các mốc curl là thời gian tích lũy theo giai đoạn trong request thử; proxy, HTTP reuse và cache có thể làm một số giá trị khác kỳ vọng. TTFB lớn với TCP/TLS nhanh gợi ý cần kiểm tra thời gian xử lý proxy/backend, nhưng chưa đủ để kết luận backend là root cause nếu chưa có log/request ID.

## 8. So sánh request qua edge, ingress và backend

Hãy tạo một **ma trận bằng chứng** cho cùng request ID:

| Điểm đo | Host/:authority | Scheme theo ngữ cảnh | Path + query | Kết quả |
| --- | --- | --- | --- | --- |
| Client | api.example.test | https | /api/v1/items?id=42 | Chờ response |
| Edge | api.example.test | https (TLS frontend) | /api/v1/items?id=42 | Forward ingress |
| Ingress upstream | api.internal.test | http (upstream) | /items?id=42 | Rewrite |
| Backend | api.internal.test | http | /items?id=42 | 404: route not found |

Nếu backend khai báo route **/v1/items**, bảng này cho thấy request bị đổi path quá mức tại hoặc trước ingress. Tuy nhiên cần kiểm chứng **log ghi raw request URI hay URI sau rewrite**, bởi một số trường log do proxy xuất ra có ý nghĩa khác nhau. Không sửa rule chỉ từ hai dòng log mà chưa biết trường nào biểu diễn URL ở điểm nào.

Trong môi trường Nginx, các khái niệm thường cần phân biệt gồm **raw request target**, **URI đã chuẩn hóa/đổi**, **Host header gốc** và **hostname được Nginx chọn**. Tên biến và cú pháp phụ thuộc bản triển khai; khi thiết kế log hãy ghi rõ trường nào là original URI, trường nào là rewritten URI, chứ không gọi chung “URL”.

### Các phép thử kiểm chứng một giả thuyết rewrite

1. Kiểm tra path gốc ở client/edge và status trả về.
2. Lấy log ingress cho **cùng request ID**, nhìn route match, backend được chọn, path trước và sau rewrite.
3. Lấy log backend với method, handler, path thực, status và thời gian.
4. Từ môi trường lab được phép, gửi request tới backend trên đúng path nó khai báo để kiểm tra handler, giữ header authentication và scheme cần thiết một cách an toàn.
5. Đối chiếu config/diff của ingress nếu có thay đổi gần thời điểm lỗi; thay đổi phải có phương án rollback.

Chỉ khi so được trước/sau trên cùng tuyến mới nên phát biểu **“ingress đã làm sai path”**. Trả HTTP 404 ở backend có thể còn do route chưa được deploy, version API khác, authorization che giấu tài nguyên hoặc Host-based routing.

## 9. gRPC sử dụng Host/authority, scheme và method path như thế nào?

gRPC nguyên bản thường dùng **HTTP/2**. Một RPC được biểu diễn bằng HTTP/2 request với pseudo-header và một đường dẫn service/method xác định:

~~~text
:method     POST
:scheme     https
:authority  grpc.example.test
:path       /catalog.v1.Inventory/GetItem
content-type: application/grpc
te: trailers
grpc-timeout: 3000m
~~~

Trong đó:

- **:authority** tương tự authority của host đích, có thể ảnh hưởng virtual host/gRPC routing tại proxy.
- **:scheme** là http hoặc https theo ngữ cảnh HTTP/2 của đoạn kết nối; khi TLS termination và re-encryption, scheme từ client và scheme upstream có thể khác.
- **:path** điển hình là **/package.Service/Method**, phân biệt chữ hoa/chữ thường theo định danh proto. Một proxy xóa prefix hoặc rewrite tên service sai có thể làm server trả **UNIMPLEMENTED**.
- **content-type** thường bắt đầu bằng application/grpc cho gRPC thuần; gRPC-Web hay JSON/HTTP transcoding sử dụng định dạng/cơ chế khác, không mặc định tương đương.
- **te: trailers** và **grpc-status** liên quan cách client nhận trạng thái gRPC.

### HTTP status 200 chưa có nghĩa RPC thành công

Với gRPC qua HTTP/2, **grpc-status** thường nằm ở **trailing metadata** (trailers), hoặc có thể có trong response kiểu trailers-only. Ví dụ:

~~~text
HTTP/2 :status = 200
content-type = application/grpc

[gRPC message frames]

grpc-status = 12
grpc-message = Method not found
~~~

HTTP status 200 ở đây chỉ nói transport HTTP/2 đã trả response phù hợp; **grpc-status 12 = UNIMPLEMENTED** mới thể hiện RPC thất bại. Khi báo cáo lỗi gRPC, phải ghi cả HTTP status, grpc-status, grpc-message (nếu có), backend routing và thời điểm. Không dùng curl chỉ nhìn mã HTTP 200 để xác nhận thành công một RPC.

Một số mã gRPC thường gặp:

| gRPC status | Ý nghĩa cần xem | Giả thuyết ban đầu |
| --- | --- | --- |
| 12 UNIMPLEMENTED | Service/method không được triển khai hoặc route sai | :path bị rewrite, sai package/service, backend không đúng version |
| 14 UNAVAILABLE | Dịch vụ tạm không khả dụng | LB không tới backend, GOAWAY/reset, upstream error, endpoint down |
| 4 DEADLINE_EXCEEDED | Hết deadline RPC | Timeout backend, queue, mạng chậm, deadline quá ngắn |
| 16 UNAUTHENTICATED | Không xác thực được | Metadata credential không đúng/không chuyển tiếp |
| 7 PERMISSION_DENIED | Không có quyền thực hiện | ACL/application authorization, identity mapping |
| 0 OK | RPC thành công theo status | Còn cần kiểm tra payload/semantics phù hợp yêu cầu |

Một gateway có thể ánh xạ lỗi sang HTTP status khác; nếu sử dụng gRPC-Web hoặc HTTP JSON transcoding, cần biết **đoạn nào là gRPC thuần**, đoạn nào là protocol translation. Không áp dụng máy móc bảng status vào một HTTP REST endpoint.

### Đường đi gRPC qua proxy

~~~mermaid
flowchart LR
    C["gRPC client<br/>HTTP/2, :path=/catalog.v1.Inventory/GetItem"] --> P["Ingress / Envoy / API gateway"]
    P --> S["gRPC server<br/>Catalog v1"]
    P -. "Có thể translate gRPC-Web/HTTP JSON" .-> G["Gateway khác"]
~~~

Một route HTTP phù hợp với GET /api/* **không đảm bảo** xử lý POST /catalog.v1.Inventory/GetItem. Proxy cần hỗ trợ HTTP/2 upstream hoặc h2c nếu dùng gRPC không TLS trong mạng nội bộ theo thiết kế. Việc chuyển HTTP/2 thành HTTP/1.1 không có xử lý gRPC tương ứng có thể làm RPC lỗi dù TCP 443 hoạt động.

## 10. Kiểm tra gRPC bằng công cụ và log

Trên máy lab có **grpcurl** được cài, có thể khám phá dịch vụ nếu server bật **server reflection** và bạn được cấp quyền:

~~~bash
grpcurl -vv grpc.example.test:443 list
grpcurl -vv grpc.example.test:443 describe catalog.v1.Inventory
~~~

Với CA nội bộ được phê duyệt, có thể cần:

~~~bash
grpcurl -vv -cacert /path/to/approved-ca.pem \
  grpc.example.test:443 list
~~~

Đường dẫn CA chỉ là placeholder. **Không dùng -insecure làm cách sửa lỗi TLS**: cờ này bỏ xác minh chứng thư trong grpcurl và có thể che lỗi SNI/SAN/trust. Nếu endpoint lab không TLS, có thể dùng **-plaintext** theo đúng kiến trúc; không dùng nó để kết nối tới cổng HTTPS sản xuất.

Một lời gọi RPC giả định (chỉ chạy nếu API và payload được phép):

~~~bash
grpcurl -vv -cacert /path/to/approved-ca.pem \
  -d '{"item_id":"sample-42"}' \
  grpc.example.test:443 catalog.v1.Inventory/GetItem
~~~

**Nếu server không bật reflection**, lệnh list/describe có thể thất bại ngay cả khi RPC vẫn hoạt động. Lúc ấy cần descriptor/proto được cung cấp theo chính sách; không kết luận dịch vụ down chỉ từ lỗi reflection. Metadata xác thực (Authorization, cookie, token) phải được xử lý an toàn; tránh xuất token và payload nhạy cảm vào stdout/ticket.

Trong log gRPC/proxy, đối chiếu:

- **:authority**, **:scheme**, **:path**, **content-type** thực ở từng hop.
- Service/method được route, upstream cluster/backend, HTTP/2 stream ID và request/trace ID.
- HTTP status, **grpc-status** trong trailers, grpc-message và reset reason.
- TLS/SNI/ALPN nếu endpoint qua TLS, chính sách h2/h2c nội bộ.
- Deadline, timeout, retry, số lần gọi lại và thời điểm request đã đến handler.

Một lỗi **UNIMPLEMENTED** xuất hiện từ chính ứng dụng khi method không tồn tại khác với **UNIMPLEMENTED** do proxy/gateway tạo trước khi gọi backend; log method/route và request ID ở hai phía giúp phân biệt.

## 11. Lỗi Host, scheme, path và forwarded headers thường xuất hiện dưới dạng nào?

| Triệu chứng | Cơ chế cần phân biệt | Bằng chứng ưu tiên |
| --- | --- | --- |
| HTTP 404 qua ingress, direct backend 200 | Strip/add path prefix sai, Host-based route sai, version backend khác | Original/rewrite path, route match, backend logs |
| HTTP 400 Bad Request | Header Host/pseudo-header không hợp lệ, request target sai, policy validation | HTTP version, parser/proxy error logs |
| HTTP 403 | Auth/WAF/host policy, forwarded spoofing bị chặn | Rule hit, verified client IP, request headers đã sanitize |
| HTTP 421 Misdirected Request | Authority không hợp lệ cho connection/virtual host | :authority, SNI, certificate, h2 connection reuse |
| HTTP 301/302/307/308 lặp lại | External scheme/host sai, force-HTTPS loop, prefix redirect | Location chain, X-Forwarded-Proto, trusted proxies |
| HTTP 502/503 | Proxy/backend không phục vụ, upstream TLS/TCP, route sai | Upstream error log, connect/handshake, backend health |
| gRPC status 12 UNIMPLEMENTED | Sai :path/method hoặc backend không triển khai service | gRPC :path, routing, proto version, backend dispatch |
| gRPC status 14 UNAVAILABLE | Backend unreachable, connection reset/GOAWAY, proxy error | HTTP/2 reset, upstream counters, route/firewall logs |
| URL tuyệt đối chứa hostname nội bộ | X-Forwarded-Host/Forwarded host bị mất hoặc app external URL config sai | Header ở backend, URL builder config, Location |
| Session/cookie lỗi sau TLS termination | Secure cookie, SameSite, domain/path hoặc scheme suy luận sai | Set-Cookie, XFP/trusted proxy, redirect chain |

**Không thay đổi DNS hoặc TLS** khi bằng chứng cho thấy request đã đến đúng edge nhưng route/path/host bị đổi. Ngược lại, một HTTP timeout có thể chỉ là triệu chứng của TCP/TLS/proxy upstream, chưa đủ để kết luận path sai.

## 12. Tình huống A — Redirect loop sau TLS termination

**Bối cảnh giả định:** client gọi https://api.example.test/login. Edge giải mã TLS và chuyển HTTP tới backend. Backend bật “force HTTPS”.

~~~text
Client -> Edge: HTTPS /login
Edge -> Backend: HTTP /login
Backend thấy scheme=http và trả:
  302 Location: https://api.example.test/login
Client làm theo Location, chu trình lặp.
~~~

**Triệu chứng:** trình duyệt báo quá nhiều redirect; DNS/TCP/TLS frontend vẫn thành công.

**Nguyên nhân trực tiếp ứng viên:** backend dựng scheme từ kết nối edge→backend là HTTP vì cấu hình trusted forwarded proto thiếu hoặc bị proxy ghi đè. Để xác nhận, so request log ở edge/backend và chuỗi Location cùng timestamp.

**Nguyên nhân gốc cần tìm:** thay đổi cấu hình TLS termination hoặc trusted proxy khiến external scheme bị mất, hoặc backend chưa cấu hình nhận header từ edge. Kiểm tra config diff/lịch sử deploy trước khi kết luận.

**Khắc phục có kiểm soát:** định nghĩa rõ proxy đáng tin, chuẩn hóa Forwarded/X-Forwarded-Proto và ứng dụng chỉ tin giá trị do edge xác nhận; giữ rule force-HTTPS theo thiết kế. Đo lại login flow và cookie Secure sau sửa. **Không** tắt HTTPS redirect hay trust mọi header từ Internet để che loop.

## 13. Tình huống B — Strip prefix quá mức làm API 404

**Bối cảnh giả định:** API công khai ở **/api/v1/items**. Ingress được yêu cầu bỏ /api, backend khai báo GET /v1/items.

| Vị trí | Path minh họa |
| --- | --- |
| Client | /api/v1/items |
| Edge | /api/v1/items |
| Ingress sau rewrite | /items |
| Backend nhận | /items |
| Backend route thực | /v1/items |

**Triệu chứng:** qua ingress 404, gọi đúng /v1/items trong mạng backend được phép thì 200.

**Nguyên nhân trực tiếp:** path trước khi tới backend đã mất thêm /v1 ngoài prefix mong muốn; không phải chứng thư TLS sai. **Nguyên nhân gốc ứng viên:** rule rewrite chồng chéo giữa hai tầng proxy, thay đổi ingress annotation hoặc backend mount path thay đổi nhưng route rule chưa cập nhật. Xác minh bằng log before/after rewrite, request ID và diff cấu hình.

**Khắc phục:** sửa chính xác tầng rewrite gây mất prefix, bảo toàn query và path encoding theo hợp đồng API; thêm kiểm thử qua public URL và canary path trước rollout. Không chỉ sửa backend route để “chấp nhận mọi URL” khi nguyên nhân nằm ở proxy.

## 14. Tình huống C — gRPC HTTP 200 nhưng RPC UNIMPLEMENTED

**Bối cảnh giả định:** client gọi method **/catalog.v1.Inventory/GetItem** qua ingress. Một rule được thiết kế cho REST xóa phần /catalog.v1 khỏi path.

~~~text
Client HTTP/2:
  :authority grpc.example.test
  :path /catalog.v1.Inventory/GetItem

Proxy upstream HTTP/2:
  :authority inventory.internal.test
  :path /Inventory/GetItem

Response:
  :status 200
  grpc-status 12
  grpc-message "unknown service"
~~~

**Triệu chứng:** TCP/TLS hoạt động; công cụ chỉ nhìn HTTP 200 có thể báo sai “thành công”, nhưng gRPC client trả UNIMPLEMENTED.

**Nguyên nhân trực tiếp:** :path tới gRPC backend không còn tên package.Service/Method như định nghĩa proto, nếu log dispatch và proxy rewrite xác nhận. **Nguyên nhân gốc ứng viên:** reuse rule rewrite của REST cho gRPC hoặc cấu hình gateway không phân biệt route gRPC.

**Kiểm chứng:** đối chiếu :path, upstream cluster và grpc-status/trailers ở cả hai phía, thử cùng service/method trên backend được phép. Chỉ đổi route/rewrite sau khi xác minh; thêm test gRPC thực chứ không chỉ curl nhận 200.

## 15. Tình huống D — HTTP 421 vì authority khác kết nối TLS

**Bối cảnh giả định:** client HTTP/2 tái sử dụng một kết nối TLS tới edge, nhưng gửi :authority shop.example.test trên một connection/node hiện không được cấu hình phục vụ tên này; kết quả HTTP 421.

**Giả thuyết:** route authority của edge khác cấu hình listener/SNI/certificate, hoặc HTTP/2 connection coalescing không tương thích với policy virtual host. Cần kiểm tra SNI trong TLS handshake, SAN của cert, :authority của stream, địa chỉ frontend thực và edge access/error logs.

**Không kết luận:** “chứng thư hết hạn” chỉ từ mã 421. Cũng không tự chỉnh SNI để khớp một hostname khác khi ứng dụng thật yêu cầu shop.example.test. Hướng sửa phụ thuộc policy serving authority, DNS/frontend route và cách client dùng connection.

## 16. Tình huống E — X-Forwarded-Host không được tin đúng ranh giới

**Bối cảnh giả định:** reverse proxy chuyển tiếp request bên ngoài nhưng backend tự tạo URL callback dựa trên X-Forwarded-Host. Một client không tin cậy có thể gửi một giá trị X-Forwarded-Host khác; edge không ghi đè header này và backend tin nó.

**Triệu chứng:** Location hoặc link tuyệt đối được tạo với hostname không mong muốn; hệ thống có nguy cơ **host-header poisoning/open redirect**, tùy cách URL được sử dụng. Đây là vấn đề **bảo mật và tính đúng đắn**, không chỉ lỗi hiển thị URL.

**Nguyên nhân trực tiếp:** backend sử dụng header chuyển tiếp chưa được xác nhận nguồn làm canonical host. **Nguyên nhân gốc ứng viên:** thiếu quy tắc strip/rebuild ở trusted edge và thiếu allowlist hostname trong app. Không thử payload độc hại trên production; dùng unit/integration test hoặc lab và log có kiểm soát để xác minh.

**Khắc phục:** edge chuẩn hóa header, backend chỉ tin proxy được phép, kiểm tra external host theo allowlist và dùng external-base-URL rõ ràng nếu thiết kế phù hợp. Cần kiểm chứng redirect và chức năng xác thực sau thay đổi.

## 17. Tình huống F — Proxy chuyển HTTP/2 sang HTTP/1.1 làm gRPC lỗi

**Bối cảnh giả định:** gRPC client thương lượng HTTP/2 với edge nhưng ingress chuyển upstream sang HTTP/1.1 thường, trong khi backend chỉ nói gRPC nguyên bản qua HTTP/2.

**Triệu chứng:** client báo UNAVAILABLE hoặc response/protocol error; TCP và TLS phía ngoài thành công. Điều tra cần phân biệt lỗi layer protocol với lỗi :path và backend service version.

**Bằng chứng:** edge frontend ALPN = h2, upstream protocol được log là HTTP/1.1 hoặc không hỗ trợ h2c/TLS h2 theo thiết kế, backend không thấy request gRPC hợp lệ. **Nguyên nhân gốc ứng viên:** deploy mới thay upstream protocol hoặc dùng route HTTP/1.1 cho endpoint gRPC.

**Hướng xử lý:** cấu hình giao tiếp upstream đúng gRPC over HTTP/2 (hoặc cơ chế translation được hỗ trợ), xác minh mTLS/TLS nếu có và chạy grpcurl với RPC thực. Không chuyển hết cổng sang plaintext hoặc tắt xác minh TLS chỉ để thử.

## 18. Tình huống G — X-Forwarded-For có địa chỉ giả và log điều tra sai người dùng

**Bối cảnh giả định:** edge nhận request từ client ngoài mạng có kèm X-Forwarded-For giả. Ứng dụng ghi phần tử trái nhất thành “client IP”; khi điều tra HTTP 403, log quy lỗi cho một địa chỉ nội bộ không thực sự phát request.

**Nguyên nhân trực tiếp:** nguồn IP được suy từ header không đáng tin thay vì từ proxy chain đã xác minh. **Nguyên nhân gốc ứng viên:** ứng dụng không giới hạn trusted proxy hops hoặc edge không strip thông tin do client gửi.

**Xử lý:** đối chiếu remote peer IP ở từng hop, trusted proxy CIDR, cách append header và access log; xác nhận nguồn theo chính sách rồi sửa parsing/edge sanitization. Không dùng IP bị giả mạo làm căn cứ kết luận danh tính người dùng hoặc áp chính sách khóa tài khoản.

## 19. Một ma trận ra quyết định nhanh

~~~mermaid
flowchart TD
    A["Lỗi HTTP/gRPC từ client"] --> B{"DNS, IP, TCP, TLS tới peer đúng?"}
    B -->|Không| C["Kiểm tra DNS, route, firewall, TLS/SNI/CA"]
    B -->|Có| D{"Host/:authority và scheme đúng ở edge?"}
    D -->|Không| E["Xem virtual host, Host, SNI, trusted Forwarded"]
    D -->|Có| F{"Path/query đến backend đúng hợp đồng?"}
    F -->|Không| G["Đối chiếu original URI và rewrite ở từng proxy"]
    F -->|Có| H{"Dịch vụ là gRPC?"}
    H -->|Có| I["Kiểm tra h2/h2c, :path, grpc-status, trailers"]
    H -->|Không| J["Kiểm tra HTTP status, handler, redirect, app logs"]
    C --> K["Đối chứng cùng request ID / source / timestamp"]
    E --> K
    G --> K
    I --> K
    J --> K
    K --> L["Sửa tối thiểu theo phê duyệt và đo lại"]
~~~

Các nhánh không loại trừ nhau: một reverse proxy có thể vừa rewrite path vừa đổi Host; một lỗi HTTP 502 cũng có thể do TLS upstream. Ma trận giúp chọn **phép đo tiếp theo**, không phải bộ quy tắc tự động quy trách nhiệm.

## 20. Những ngộ nhận cần tránh

| Nhận định vội | Cách kiểm chứng |
| --- | --- |
| “DNS đúng và TLS thành công nên API route chắc chắn đúng.” | So Host/:authority, scheme, path tại edge/ingress/backend |
| “HTTP Host chính là TLS SNI.” | Kiểm tra hai lớp riêng và chứng thư SAN |
| “HTTPS bên ngoài nghĩa là backend cũng thấy https.” | Xem termination và proto header do proxy đáng tin thiết lập |
| “X-Forwarded-For đầu tiên luôn là client IP.” | Xây chain từ trusted proxy và quy tắc ghi đè |
| “X-Forwarded-Host do backend nhận luôn là tên thật.” | Kiểm tra nguồn header, trust boundary và allowlist |
| “X-Forwarded-Prefix được mọi framework tự hiểu.” | Xem hỗ trợ từng framework/proxy và log path thực |
| “HTTP 404 chỉ có thể do backend thiếu handler.” | Kiểm tra Host-based route, rewrite, version, auth và virtual host |
| “curl -H Host tới IP là tương đương browser.” | Phép thử đó có thể dùng SNI khác; ưu tiên --resolve khi thử HTTPS |
| “HTTP 200 nghĩa là gRPC thành công.” | Đọc grpc-status trong trailers và payload |
| “grpcurl list lỗi nghĩa là gRPC service chết.” | Reflection có thể bị tắt hoặc hạn chế; dùng proto/descriptor được cấp |
| “Proxy CONNECT đã giải mã HTTPS.” | CONNECT có thể chỉ là tunnel; đọc cert/inspection policy |
| “Một output curl duy nhất xác định root cause.” | Dùng cùng request ID và đối chiếu nhiều điểm, thời gian, điều kiện |

## 21. Thay đổi an toàn và xác minh sau xử lý

| Hành động | Rủi ro | Kiểm chứng trước và sau |
| --- | --- | --- |
| Sửa Host/:authority upstream | Chuyển request sang virtual host khác hoặc sai policy auth | So listener/route, cert/SNI upstream, backend handler |
| Sửa X-Forwarded-Proto | Redirect/cookie/origin/security logic đổi | Log external scheme, redirect chain, Secure cookie, callback |
| Rewrite/strip prefix | Vô tình đổi route, encoding, query, chữ ký request | Golden test cho raw path, query, trailing slash và từng API version |
| Thay trusted proxy list | Tin nhầm header ngoài hoặc mất client IP thật | Kiểm thử spoofing trong lab, log peer/trust chain, allowlist |
| Thay HTTP/2 upstream cho gRPC | Ảnh hưởng health, TLS, ALPN, retry, stream limits | grpcurl RPC thật, grpc-status, backend load, error metrics |
| Bỏ kiểm tra chứng thư để thử nhanh | Che lỗi TLS và giảm bảo mật | **Không dùng làm biện pháp sửa**; xác minh SNI/SAN/CA đúng chỗ |

Sau khi sửa, dùng **cùng nguồn/người dùng từng bị ảnh hưởng**, đúng FQDN, IP path và proxy đã xác định. Đo DNS/TCP/TLS, Host/scheme/path ở từng ranh giới, HTTP status hoặc grpc-status, latency và request ID. Nếu có nhiều backend, thực hiện canary/kiểm tra từng nhánh theo khả năng. Chỉ kết luận hoàn thành khi tác vụ ứng dụng thực hoạt động mà không vô hiệu hóa xác thực, TLS hoặc chính sách bảo mật.

## 22. Mẫu phiếu điều tra HTTP/gRPC

~~~text
Mã sự cố, thời điểm, múi giờ và phạm vi:
URL/FQDN, HTTP method, path và query đã che thông tin nhạy cảm:
Client, nguồn IP, VLAN/VPN, proxy và DNS resolver:
IP:port thực kết nối, route/gateway, TCP/TLS, SNI, ALPN:
HTTP version / gRPC / gRPC-Web / HTTP transcoding:
Host hoặc :authority, :scheme, :path client thực gửi:
Edge: virtual host, raw request target, Host, scheme:
Forwarded / X-Forwarded-* do proxy đáng tin thiết lập:
Ingress: route match, path gốc, path sau rewrite, backend pool:
Backend: received Host, scheme context, path, method, handler:
Trạng thái HTTP, Location, Set-Cookie, request/trace ID:
Nếu gRPC: service/method, :path, HTTP status, grpc-status, trailers:
Proxy chain, trusted hops và chính sách parse/strip headers:
Log/capture, interface, clock, request ID, mức tin cậy dữ liệu:
Giả thuyết cạnh tranh cùng phép thử bác bỏ:
Nguyên nhân trực tiếp đã có bằng chứng:
Nguyên nhân gốc và thay đổi liên quan (nếu đã xác minh):
Thay đổi được duyệt, rollback và người phụ trách:
Đối chứng DNS/TCP/TLS/HTTP/gRPC từ nguồn từng lỗi:
Biện pháp chống tái diễn, monitoring và chủ sở hữu:
~~~

## 23. Bài tự luyện có gợi ý đáp án

### Bài 1 — HTTP Host và SNI

Client truy cập https://api.example.test/ qua VIP 192.0.2.10. Một kỹ sư thử https://192.0.2.10/ rồi thêm header Host: api.example.test và nhận chứng thư sai. Có thể kết luận backend API sai chứng thư không?

**Gợi ý:** chưa. Với URL IP literal, SNI hoặc hostname verification có thể khác so với truy cập tên thật. Dùng curl --resolve api.example.test:443:192.0.2.10 để giữ hostname cho SNI, TLS verification và Host/:authority; sau đó kiểm tra lớp HTTP.

### Bài 2 — Scheme và redirect

Client HTTPS qua LB, backend HTTP liên tục trả Location: https://api.example.test/login. Lỗi ưu tiên kiểm tra thuộc trường nào?

**Gợi ý:** scheme bên ngoài không được tái tạo đúng tại backend hoặc app force-HTTPS không nhận thông tin trusted Forwarded/X-Forwarded-Proto. So request log, proxy trust và Location chain; không tắt HTTPS redirect theo cảm tính.

### Bài 3 — Strip prefix

Client GET /api/v1/items, backend chỉ có /v1/items. Ingress chuyển thành /items. Nêu cơ chế trực tiếp và phép đo tiếp theo.

**Gợi ý:** path bị rewrite quá mức làm backend không match handler. Lấy log original URI/rewritten URI và request ID tại ingress, so route ở backend, kiểm tra rules và lịch sử thay đổi; không kết luận chỉ từ một 404.

### Bài 4 — Header nguồn IP

Client tự gửi X-Forwarded-For: 127.0.0.1. Edge không loại bỏ, backend coi địa chỉ đầu chuỗi là IP thật. Có thể dùng địa chỉ ấy để xác định ai phát request không?

**Gợi ý:** không. Đây là giá trị do client không tin cậy gửi; phải dựa trên remote peer và trusted proxy chain có chính sách strip/append rõ ràng. Không dựa vào header có thể giả mạo để khóa người dùng hoặc xác thực quyền.

### Bài 5 — HTTP 200 nhưng gRPC lỗi

gRPC response có HTTP/2 :status 200 nhưng trailer grpc-status: 12. Phép thử thành công không?

**Gợi ý:** không. grpc-status 12 là UNIMPLEMENTED. Kiểm tra :path /package.Service/Method, proxy route và backend version; HTTP 200 không thay thế gRPC application status.

### Bài 6 — gRPC reflection bị tắt

Lệnh grpcurl list trả lỗi reflection, nhưng một client đã có proto gọi phương thức thành công. Có thể nói server gRPC down không?

**Gợi ý:** không. Reflection là một tính năng tùy chọn; dùng descriptor/proto được cấp để thử một RPC thực và ghi grpc-status, backend logs.

### Bài 7 — HTTP 421

HTTP/2 client dùng :authority shop.example.test trên một TLS connection nhưng edge hiện không phục vụ authority ấy và trả 421. Nhóm thông tin nào phải đối chiếu?

**Gợi ý:** SNI lúc lập TLS connection, SAN cert, :authority của stream, HTTP/2 connection reuse, listener/virtual host policy và frontend IP. Không chỉ nhìn thông báo “TLS OK”.

### Bài 8 — Ghi nhận redirect có rủi ro

Một backend tạo Location từ X-Forwarded-Host không được xác minh. Kẻ gửi request có thể chọn host tùy ý. Hãy nêu rủi ro và biện pháp.

**Gợi ý:** host-header poisoning, open redirect hoặc tạo link sai; kiểm tra trong lab, edge strip/rebuild header, backend tin proxy danh sách rõ ràng, dùng hostname allowlist và log an toàn.

### Bài 9 — gRPC upstream HTTP/1.1

Edge nhận gRPC HTTP/2 nhưng upstream dùng HTTP/1.1 thường tới gRPC server. Client báo UNAVAILABLE. Có nên chỉnh deadline RPC trước không?

**Gợi ý:** trước hết xác minh protocol translation/upstream h2/h2c, ALPN, HTTP/2 reset và backend nhận request; lỗi có thể xảy ra trước handler, không phải do deadline quá ngắn.

### Bài 10 — Sự khác nhau giữa raw path và normalized path

Client gửi một URL có encoding theo hợp đồng API; ingress log raw path khác path framework đã giải mã. Có nên kết luận ingress tấn công hoặc mất dữ liệu không?

**Gợi ý:** chưa. Xác định chính sách decode/normalize của mỗi hop và so URI thực, route match, query, request signature trong phép thử vô hại; không tự giả định mọi phép biến đổi là lỗi, nhưng phải chú ý rủi ro security mismatch.

### Bài 11 — Một backend lỗi, một backend tốt

Ghim cùng hostname/SNI vào hai edge IP. Một edge forward Host api.example.test, edge kia forward Host default.internal.test. Chỉ edge thứ hai trả 404. Cần làm gì?

**Gợi ý:** đối chiếu route/frontend config, request ID và Host upstream ở mỗi edge; sửa node khác biệt theo rollout được duyệt, kiểm tra lại toàn bộ pool. Đây là lỗi Host-based routing ứng viên, không mặc định do DNS.

### Bài 12 — Chẩn đoán từ nguyên nhân trực tiếp đến gốc

Một log cho thấy ingress bỏ /v1 khỏi path sau khi cập nhật deployment, backend trả 404. Phân biệt ba cấp độ triệu chứng, cơ chế trực tiếp và nguyên nhân gốc.

**Gợi ý:** triệu chứng là API public trả 404; cơ chế trực tiếp là path bị rewrite thiếu /v1 nên route không match; nguyên nhân gốc ứng viên là thay đổi template/annotation ingress, cần diff, lịch sử và test trước/sau để xác nhận.

## Ghi nhớ

Trong HTTP và gRPC, **Host/:authority quyết định virtual host**, **scheme quyết định ngữ cảnh HTTP/HTTPS**, **path/query quyết định route hoặc RPC method**, còn **Forwarded/X-Forwarded-* chuyển thông tin qua các proxy nhưng chỉ đáng tin sau khi xác minh ranh giới nguồn**. Khi có lỗi, hãy truy vết cùng request qua client → edge → ingress → backend, so giá trị **trước và sau rewrite**, phân biệt SNI với HTTP authority và kiểm tra **grpc-status** thay vì chỉ nhìn HTTP 200. Đối chiếu log/request ID, DNS, TCP, TLS và hành vi ứng dụng để xác minh nguyên nhân trực tiếp; tìm lịch sử cấu hình để kết luận nguyên nhân gốc. Thay đổi phải có phê duyệt, kiểm tra bảo mật và rollback rõ ràng.
