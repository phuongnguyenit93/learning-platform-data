# Phân biệt URL nhìn thấy bên ngoài với địa chỉ máy chủ nội bộ

Một người dùng mở trình duyệt và truy cập:

~~~text
https://api.example.com/v1/orders/42
~~~

Nhưng trong log ứng dụng Java, bạn lại thấy request được xử lý tại:

~~~text
http://orders-service:8080/orders/42
~~~

Hai địa chỉ này có mâu thuẫn không? **Không nhất thiết.** Người dùng gửi request đến một **URL công khai (public/external URL)**; reverse proxy hoặc API gateway có thể chuyển tiếp request đến một **địa chỉ upstream nội bộ (internal address)**, đồng thời thay đổi scheme, port, hostname hoặc path. HTTP client bên ngoài không cần biết tên service, cổng nội bộ hay topology triển khai của backend.

Ngược lại, nếu ứng dụng tự tạo redirect:

~~~http
HTTP/1.1 302 Found
Location: http://orders-service:8080/login
~~~

thì đó thường là lỗi: trình duyệt bên ngoài có thể không phân giải hoặc không truy cập được **orders-service**, và địa chỉ nội bộ vô tình bị lộ ra ngoài. Đây là lý do phân biệt **địa chỉ người dùng nhìn thấy** với **địa chỉ mà ứng dụng thực sự nhận kết nối** là kiến thức nền tảng khi triển khai HTTP.

Bài học nằm trong chương **Địa chỉ và URL** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**: hiểu hành trình request-response qua URL, method, status, header, body, giao thức và kết nối; vận dụng khi phân tích redirect, cache, content negotiation, routing và lỗi truyền tải.

**Sau bài học, bạn có thể:**

- Phân biệt **external URL**, **origin công khai**, **địa chỉ upstream**, **service discovery name**, địa chỉ IP và cổng máy chủ nội bộ.
- Theo dõi một request từ DNS, TCP/TLS, load balancer, reverse proxy/API gateway tới ứng dụng Java và ngược lại.
- Giải thích vai trò của **Host**, **:authority**, **Forwarded**, **X-Forwarded-Proto**, **X-Forwarded-Host**, **X-Forwarded-Port**, **X-Forwarded-Prefix**.
- Biết vì sao TLS có thể kết thúc ở proxy và backend nhận HTTP mặc dù browser dùng HTTPS.
- Phân tích lỗi URL nội bộ lộ trong **Location**, các absolute links, cookie và định tuyến path prefix.
- Cấu hình đúng hướng cho Java/Spring và kiểm tra tin cậy đối với forwarded headers.
- Chẩn đoán lỗi **404**, redirect loop, mixed content, CORS, cookie, cache và sai scheme/port/hostname.

## 1. Hai địa chỉ, hai vai trò khác nhau

Hãy xét hệ thống đặt hàng có tên miền public và một backend chạy bên trong mạng dịch vụ:

| Khái niệm | Ví dụ | Ai thường sử dụng? |
|---|---|---|
| **External/public URL** | **https://api.example.com/v1/orders/42** | Browser, mobile app, bên tích hợp API |
| **External origin** | **(https, api.example.com, 443)** | Browser khi áp dụng same-origin/CORS; HTTP client khi tạo kết nối |
| **Reverse proxy/gateway public listener** | **api.example.com:443** | Kết nối đến từ Internet |
| **Internal upstream URL** | **http://orders-service:8080/orders/42** | Reverse proxy/gateway gọi backend |
| **Tên service nội bộ** | **orders-service** | DNS/service discovery trong mạng riêng |
| **Backend socket** | **10.20.4.17:8080** | Kết nối mạng sau khi giải tên hoặc cân bằng tải |

Ví dụ **orders-service**, **10.20.4.17** và các địa chỉ dưới domain **example.com** chỉ mang tính minh họa. Địa chỉ backend thực tế còn phụ thuộc hạ tầng Docker, Kubernetes, máy ảo hoặc máy chủ vật lý.

**External URL** là giao diện mà API công bố cho người dùng hoặc client. Nó có thể ổn định lâu dài ngay cả khi backend đổi máy chủ, đổi IP, được scale thành nhiều replica, nâng phiên bản hoặc chuyển data center.

**Internal upstream address** là nơi proxy kết nối để lấy response. Nó có thể dùng tên DNS chỉ tồn tại trong nội bộ, IP private, port 8080 hoặc một đường dẫn không giống hệt path công khai.

### Không nhầm các thuật ngữ

- **URL** gồm scheme, authority, path và các thành phần URI khác; không chỉ là IP và port.
- **Hostname** là tên như **api.example.com** hoặc **orders-service**; không phải bản thân địa chỉ IP.
- **DNS resolution** chuyển tên thành thông tin địa chỉ cần thiết, không tự biết **/v1/orders/42**.
- **Origin** của URL HTTP(S) dựa vào scheme, host và effective port; **path và query không nằm trong origin**.
- **Server address** có thể chỉ socket kết nối thực tế hoặc địa chỉ cấu hình ở service discovery. Cần nói rõ đang xét lớp nào.

**Không phải URL có hostname nội bộ thì luôn là URL sai.** Nó hợp lệ cho giao tiếp server-to-server trong mạng nơi tên đó được phân giải và truy cập. Vấn đề là **sử dụng sai phạm vi**, chẳng hạn gửi link nội bộ cho client Internet.

## 2. Sơ đồ một request qua reverse proxy

Giả sử kiến trúc:

~~~text
Browser / Mobile client
    |
    | 1. https://api.example.com/v1/orders/42
    |    (DNS -> địa chỉ public của gateway)
    |    TCP 443 + TLS
    v
Public load balancer / API gateway
    |
    | 2. Route: /v1/orders/* -> orders-service
    |    Có thể bỏ prefix /v1 trước khi chuyển tiếp
    |    http://orders-service:8080/orders/42
    v
Reverse proxy / internal service discovery
    |
    | 3. Kết nối đến backend container/pod, ví dụ 10.20.4.17:8080
    v
Java Orders API
    |
    | 4. HTTP response: status, headers, body
    v
Gateway -> TLS -> Browser / Mobile client
~~~

Trong kiến trúc này có **ít nhất hai chặng kết nối**:

1. **Client → gateway:** URL công khai dùng HTTPS, tên **api.example.com**, port hiệu dụng 443.
2. **Gateway → backend:** kết nối nội bộ tới **orders-service:8080**, trong ví dụ dùng HTTP.

Backend có thể không mở cổng nào trực tiếp ra Internet. Nó chỉ cần trả response cho proxy; proxy chuyển response về client ở kết nối ngoài.

### Những gì có thể thay đổi tại proxy

| Thành phần | Phía public | Phía upstream minh họa |
|---|---|---|
| Scheme | **https** | **http** |
| Host kết nối | **api.example.com** | **orders-service** |
| Port | **443** | **8080** |
| Path request | **/v1/orders/42** | **/orders/42** |
| Header Host | **api.example.com** | Có thể giữ nguyên hoặc viết lại |
| TLS | Có | Có thể không, hoặc có TLS riêng |
| HTTP version | Có thể là HTTP/2 hoặc HTTP/3 | Có thể là HTTP/1.1 |

**Không bắt buộc mọi proxy phải đổi tất cả các thành phần.** Một proxy có thể giữ nguyên path và Host; một proxy khác rewrite path hoặc đổi Host cho virtual hosting phía backend. Việc HTTP/2 bên ngoài được proxy chuyển thành HTTP/1.1 bên trong cũng không tự làm thay đổi method hay ý nghĩa request.

## 3. Trình tự thực tế: DNS, kết nối, HTTP request và response

Để phân tích chính xác, hãy theo dõi từng bước.

### Bước 1 — Client phân tích URL công khai

~~~text
https://api.example.com/v1/orders/42?include=items#summary
~~~

Client xác định:

~~~text
Scheme:       https
Host:         api.example.com
Port:         443 (nếu không ghi cổng)
Path:         /v1/orders/42
Query:        include=items
Fragment:     summary
~~~

Fragment **#summary** được client xử lý, **không được đưa vào HTTP request target**. Path và query vẫn quan trọng vì chúng xác định target URI mà client yêu cầu.

### Bước 2 — DNS trỏ đến điểm vào công khai

Client phân giải **api.example.com** để kết nối tới endpoint của load balancer/gateway. DNS có thể trả địa chỉ IP hoặc một chuỗi bí danh tùy cấu hình.

**DNS chỉ biết hostname, không biết route HTTP.** DNS không quyết định request **/v1/orders/42** đi đến service orders hay service khác. Việc phân loại path thường do gateway hoặc thành phần xử lý HTTP thực hiện sau khi nhận request.

### Bước 3 — Thiết lập kết nối và TLS

Với HTTPS, client thiết lập kết nối phù hợp rồi thực hiện TLS handshake. Trong triển khai dùng reverse proxy, TLS có thể được **terminate** tại gateway: gateway trình bày chứng chỉ phù hợp cho hostname public, giải mã HTTP của chặng ngoài và tạo request mới hoặc chuyển tiếp request trên chặng nội bộ.

Nếu backend chỉ nhận HTTP từ gateway, điều đó **không có nghĩa browser đã dùng HTTP**. Nó có nghĩa các chặng có scheme/trạng thái TLS khác nhau.

**Lưu ý bảo mật:** Chặng nội bộ HTTP không được mã hóa bằng TLS của kết nối ngoài. Khi mô hình đe dọa hoặc chính sách hạ tầng yêu cầu, có thể dùng HTTPS/mTLS cho **gateway → backend** và kiểm soát mạng riêng.

### Bước 4 — Gateway xử lý HTTP request

Ở phía ngoài, một request HTTP/1.1 minh họa:

~~~http
GET /v1/orders/42?include=items HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Gateway có thể route và rewrite path thành:

~~~http
GET /orders/42?include=items HTTP/1.1
Host: orders-service:8080
Accept: application/json
~~~

Đây là **request phía upstream** trong một phương án cấu hình. Giá trị Host **không nhất thiết** bị viết lại như trên; proxy có thể giữ **Host: api.example.com**. Ngoài ra, proxy có thể thêm metadata về request gốc để backend biết người dùng thực sự truy cập URL nào.

### Bước 5 — Backend xử lý và trả response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{"id":42,"status":"paid"}
~~~

Gateway trả response về client qua kết nối HTTPS công khai. Client biết **status, headers, body** của HTTP response nhưng không nhất thiết biết tên **orders-service** hay IP của backend.

Đây là lý do một request-response có thể **trông giống một lần gọi API duy nhất ở client**, dù phía hạ tầng có nhiều kết nối và thành phần trung gian.

## 4. HTTP Host, HTTP/2 :authority và địa chỉ kết nối

Hai khái niệm cần tách:

- **Địa chỉ kết nối mạng (connection target):** nơi một thành phần TCP/QUIC kết nối tới, ví dụ gateway công khai hoặc backend private IP:port.
- **HTTP target authority:** hostname/port của URI mục tiêu được HTTP request nhắm đến.

Trong HTTP/1.1, request origin-form thường có:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
~~~

Trong HTTP/2, thông tin tương ứng nằm ở pseudo-header:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/orders/42
accept: application/json
~~~

HTTP/3 dùng các pseudo-header cùng ngữ nghĩa HTTP ở chặng hỗ trợ giao thức đó. Khi proxy chuyển tiếp HTTP/2 thành HTTP/1.1, nó phải truyền đạt thông tin target và các header cần thiết theo đúng quy tắc chuyển đổi, không đơn giản sao chép nguyên chuỗi pseudo-header.

### Host có thể không giống hostname của kết nối upstream

Gateway có thể kết nối tới **10.20.4.17:8080** nhưng chuyển:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
~~~

Điều này có thể hợp lệ nếu backend được thiết kế nhận authority public. Ngược lại, một proxy có thể ghi Host thành **orders-service:8080**. Vì vậy, chỉ thấy **Host** trong log chưa chắc biết được **IP/port socket mà gateway dùng**.

**Đừng đồng nhất Host header với dữ liệu được tin cậy tuyệt đối.** Host và các forwarded headers đều có thể bị client đưa giá trị giả nếu hạ tầng không lọc hoặc xác thực đúng.

## 5. Forwarded headers: cách giữ ngữ cảnh URL bên ngoài

Khi ứng dụng nhận HTTP nội bộ tại **orders-service:8080**, nó có thể cần biết request gốc của client dùng **https://api.example.com** để tạo redirect, absolute link, URL trong email hoặc chính sách bảo mật.

Proxy thường truyền thông tin này bằng header tiêu chuẩn **Forwarded** (RFC 7239) hoặc các header thực tế phổ biến mang tiền tố **X-Forwarded-**.

### 5.1. Header Forwarded theo RFC 7239

Ví dụ minh họa:

~~~http
Forwarded: for=203.0.113.25;proto=https;host=api.example.com
~~~

Các tham số thường thấy:

| Tham số | Ví dụ | Ý nghĩa |
|---|---|---|
| **for** | **203.0.113.25** | Thông tin về client của chặng trước theo proxy |
| **proto** | **https** | Scheme phía trước mà proxy ghi nhận |
| **host** | **api.example.com** | Host mà proxy ghi nhận từ request phía trước |
| **by** | Một định danh proxy | Thông tin về proxy, nếu được cung cấp |

Header **Forwarded** có quy tắc cú pháp riêng, gồm cách biểu diễn địa chỉ IPv6, giá trị trích dẫn và nhiều phần tử cho nhiều proxy. **Không nên tự parse bằng split dấu chấm phẩy hoặc dấu phẩy một cách tùy tiện** khi triển khai production; hãy dùng parser/thành phần hạ tầng hỗ trợ tiêu chuẩn.

### 5.2. Các header X-Forwarded-* thông dụng

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Port: 443
X-Forwarded-For: 203.0.113.25
X-Forwarded-Prefix: /v1
~~~

| Header | Tác dụng thường gặp | Cần kiểm tra |
|---|---|---|
| **X-Forwarded-Proto** | Ghi scheme mà client dùng ở chặng ngoài | Có thực sự do proxy tin cậy đặt không |
| **X-Forwarded-Host** | Ghi hostname/authority của request ngoài | Có bị giả mạo từ phía client không |
| **X-Forwarded-Port** | Ghi port ngoài | Có nhất quán với proto/host không |
| **X-Forwarded-For** | Ghi thông tin client IP qua các chặng | Danh sách nhiều IP, chính sách trusted hops |
| **X-Forwarded-Prefix** | Ghi prefix public có thể bị proxy loại bỏ | Framework có hỗ trợ và hiểu đúng rewrite không |

**X-Forwarded-*** không phải một bộ header có ngữ nghĩa thống nhất được mọi reverse proxy và framework triển khai giống nhau. Cấu hình thực tế phải được kiểm tra trên **proxy đang dùng** và **ứng dụng đang chạy**.

### 5.3. Không phải request nào cũng có các header này

Nếu ứng dụng Java được truy cập trực tiếp mà không qua proxy, có thể không có forwarded headers. Nếu qua nhiều proxy, có thể có nhiều phần tử hoặc quy ước ghi đè/appending khác nhau. Backend cần có chiến lược rõ ràng khi metadata **vắng mặt**, **mâu thuẫn** hoặc **đến từ nguồn không tin cậy**.

## 6. Ranh giới tin cậy: không tin Forwarded do client tự gửi

Nguy cơ quan trọng nhất không phải thiếu header, mà là **tin dữ liệu từ nguồn có thể bị giả mạo**.

Ví dụ client bên ngoài tự gửi:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
X-Forwarded-Proto: http
X-Forwarded-Host: attacker.example
~~~

Nếu gateway **chuyển nguyên** các header này mà backend mặc định tin chúng, ứng dụng có thể tạo:

~~~http
HTTP/1.1 302 Found
Location: http://attacker.example/login
~~~

hoặc tạo link khôi phục tài khoản, URL trong email và quyết định bảo mật trên một hostname giả. Đây là một dạng rủi ro **Host header injection/forwarded header spoofing**.

### Nguyên tắc cấu hình an toàn

1. **Chỉ tin forwarded metadata từ proxy được quản lý và xác định rõ** trong topology.
2. Tại biên công khai, **loại bỏ hoặc thay thế** các forwarded headers do client tùy ý gửi, rồi tạo lại metadata đã xác minh.
3. Xác định chính sách với **nhiều proxy**: hop nào được tin, phần tử nào đại diện chặng gốc và cách xử lý giá trị trùng/mâu thuẫn.
4. Backend cần hạn chế đường truy cập trực tiếp bỏ qua gateway khi quyền và logic dựa vào proxy.
5. Khi tạo URL nhạy cảm như link đăng nhập, reset password hoặc callback, ưu tiên **public base URL được cấu hình/allowlist rõ ràng** thay vì tin mọi Host/X-Forwarded-Host.
6. Kiểm tra scheme, hostname, port và prefix sau khi xác định metadata tin cậy; không dùng raw string matching để ra quyết định bảo mật.

**Không có một quy tắc “lấy IP đầu tiên trong X-Forwarded-For là client thật” đúng cho mọi mạng.** Điều đó phụ thuộc chuỗi proxy và nơi tin cậy kết thúc; xử lý IP sai có thể khiến rate limit, audit hoặc kiểm tra quyền bị sai.

## 7. Path rewrite: URL công khai và route nội bộ có thể khác nhau

Ví dụ gateway công bố endpoint:

~~~text
Public:   https://api.example.com/v1/orders/42
Upstream: http://orders-service:8080/orders/42
~~~

Ở đây gateway đã **bỏ prefix /v1**. Nếu backend chỉ khai báo route **/orders/{id}**, yêu cầu nội bộ sẽ khớp. Nhưng nếu gateway không bỏ prefix hoặc backend lại cấu hình context path **/v1**, có thể phát sinh **404** hoặc một path bị lặp:

~~~text
/v1/orders/42              (gateway không bỏ prefix)
/v1/v1/orders/42           (prefix được thêm hai lần)
/orders/42                 (gateway bỏ prefix đúng theo hợp đồng)
~~~

### 7.1. Phân biệt context path và path rewrite

| Vị trí | Khái niệm | Ví dụ |
|---|---|---|
| Public API contract | URL công bố cho client | **/v1/orders/42** |
| Reverse proxy | Routing và rewrite | Bỏ **/v1** rồi chuyển tới service |
| Web container | Context path (nếu dùng) | **/** hoặc **/orders-api** |
| Framework router | Mẫu endpoint của ứng dụng | **/orders/{orderId}** |
| Business handler | ID và logic nghiệp vụ | **orderId = 42** |

Không thể dựa vào tên controller để suy ra chính xác public URL. Public URL là **kết quả của toàn chuỗi gateway + container + router**.

### 7.2. X-Forwarded-Prefix không tự rewrite request

Một proxy có thể chuyển:

~~~http
GET /orders/42 HTTP/1.1
Host: orders-service:8080
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

Header **X-Forwarded-Prefix: /v1** chỉ là metadata cho thành phần hỗ trợ nó. **Nó không tự làm request target /orders/42 biến thành /v1/orders/42 trong mọi framework**. Tác dụng cụ thể tới URL được tái dựng, redirect và link phụ thuộc cấu hình ứng dụng.

### 7.3. Một backend có thể có nhiều URL public

Một service nội bộ đôi khi được công bố qua:

~~~text
https://api.example.com/v1/orders
https://partner.example.com/orders
https://staging.example.net/api/orders
~~~

Các hostname/prefix này có thể trỏ tới cùng backend hoặc các môi trường khác nhau. Vì vậy, **không có phép biến đổi chung từ URL nội bộ sang URL công khai duy nhất** nếu thiếu ngữ cảnh routing hoặc cấu hình public base URL.

Khi thiết kế absolute links/callback URL, cần phân biệt link công khai cố định được sản phẩm quy định với link phụ thuộc chính request đang được xử lý.

## 8. Vì sao redirect có thể làm lộ internal URL?

Một endpoint sau khi nhận POST có thể muốn điều hướng client đến một tài nguyên khác. Nếu ứng dụng tái dựng địa chỉ từ **socket nội bộ** và không biết public URL, nó có thể tạo:

~~~http
HTTP/1.1 303 See Other
Location: http://orders-service:8080/orders/42
~~~

Browser ngoài Internet thường không thể đi đến **orders-service:8080**. Kết quả có thể là không phân giải được DNS, connection timeout hoặc báo lỗi URL không an toàn.

Trong khi đó, URL người dùng cần nhận thường là:

~~~http
HTTP/1.1 303 See Other
Location: https://api.example.com/v1/orders/42
~~~

### 8.1. Location có thể là absolute URI hoặc relative reference

HTTP cho phép giá trị **Location** là một URI reference. Chẳng hạn:

~~~http
HTTP/1.1 303 See Other
Location: /v1/orders/42
~~~

Với request công khai tại **https://api.example.com/v1/orders**, client resolve **/v1/orders/42** thành URL trên cùng scheme và authority public của request.

**Relative Location có thể giảm việc hard-code host**, nhưng không tự giải quyết mọi vấn đề:

- Nếu backend chỉ biết path **/orders/42** và trả **Location: /orders/42**, browser sẽ điều hướng đến **https://api.example.com/orders/42** — có thể thiếu prefix **/v1**.
- Nếu backend trả reference **../42**, kết quả phụ thuộc base URI hiện tại.
- Nếu ứng dụng cần redirect sang host khác, absolute URI có thể là chủ đích; khi đó phải áp dụng chính sách host/scheme phù hợp.

### 8.2. Redirect loop do hiểu sai HTTPS

Giả sử browser đã gọi HTTPS, nhưng gateway terminate TLS và chuyển HTTP nội bộ. Backend có logic:

~~~text
Nếu request.scheme != "https":
    redirect sang https://...
~~~

Nếu backend luôn nhìn thấy **http** và không sử dụng metadata đã được tin cậy, nó có thể tiếp tục redirect **ngay cả khi browser đã ở HTTPS**:

~~~text
Browser: https://api.example.com/account
    -> gateway dùng HTTP tới backend
Backend thấy HTTP -> Location: https://api.example.com/account
Browser gọi lại HTTPS -> gateway tiếp tục dùng HTTP -> ...
~~~

Đây là một nguyên nhân thường gặp của **too many redirects**. Cần thống nhất tầng nào chịu trách nhiệm chuyển HTTP thành HTTPS và cách backend nhận biết scheme public. **Không chữa bằng cách vô điều kiện tin X-Forwarded-Proto từ mọi client**.

### 8.3. Status code redirect vẫn có ngữ nghĩa riêng

| Status | Đặc điểm liên quan |
|---|---|
| **301 Moved Permanently** | Redirect lâu dài; một số client có lịch sử đổi POST thành GET |
| **302 Found** | Redirect tạm thời; cũng có hành vi lịch sử liên quan method |
| **303 See Other** | Thường điều hướng đến tài nguyên xem kết quả, với GET khi phù hợp |
| **307 Temporary Redirect** | Redirect tạm thời, không tự đổi method |
| **308 Permanent Redirect** | Redirect lâu dài, không tự đổi method |

Việc sửa public URL trong **Location** không làm các status này tương đương. Khi debug, hãy xem **method của request tiếp theo** và cả header/body liên quan.

### 8.4. Redirect sang HTTP có thể tạo mixed content hoặc downgrade

Nếu ứng dụng dưới HTTPS tạo **Location: http://...**, client có thể gặp chính sách bảo mật hoặc chuyển sang kết nối không mã hóa ở chặng ngoài, tùy ngữ cảnh. Tương tự, HTML sinh các đường dẫn **http://orders-service:8080/static/app.js** có thể bị browser từ chối vì địa chỉ không truy cập được hoặc vì chính sách mixed content.

Điều cần sửa là **sự hiểu biết về public URL tại nơi tạo redirect/link**, không phải chuyển tất cả client sang dùng URL nội bộ.

## 9. Absolute links, pagination và URL trong response

Vấn đề không chỉ xuất hiện ở redirect. Một API thường trả các link liên quan:

~~~json
{
  "id": 42,
  "links": {
    "self": "https://api.example.com/v1/orders/42",
    "items": "https://api.example.com/v1/orders/42/items"
  }
}
~~~

Nếu code lấy scheme/host/port trực tiếp từ request nội bộ, nó có thể sinh:

~~~json
{
  "id": 42,
  "links": {
    "self": "http://orders-service:8080/orders/42"
  }
}
~~~

JSON vẫn có thể được gửi bằng **200 OK**, nhưng liên kết bên trong body sai phạm vi sử dụng.

### Những chỗ khác cần external URL

- Header **Location** khi tạo tài nguyên mới hoặc chuyển hướng.
- Hypermedia links trong JSON/XML.
- Link **next**, **previous**, **self** ở API phân trang.
- Link download, ảnh, CSS/JavaScript trên HTML.
- OAuth redirect URI/callback URL được đăng ký với nhà cung cấp danh tính.
- URL trong email xác minh tài khoản hoặc khôi phục mật khẩu.
- URL hiển thị trên OpenAPI/Swagger hoặc tài liệu của API.
- Absolute links được tạo cho các sự kiện webhook.

**Không phải tất cả link đều cần absolute URL.** Với những nơi hỗ trợ và hợp đồng cho phép, dùng relative reference có thể tránh hard-code scheme/host. Tuy nhiên, prefix công khai và base URI vẫn phải đúng.

### Public base URL trong tác vụ không có request

Một background job gửi email không có HTTP request đầu vào để đọc **Host** hoặc forwarded headers. Khi đó cần một **public base URL được cấu hình rõ**, ví dụ:

~~~text
PUBLIC_API_BASE_URL=https://api.example.com/v1/
~~~

Giá trị này nên được quản lý theo môi trường và kiểm tra hợp lệ. Không dùng địa chỉ backend **http://orders-service:8080/** chỉ vì job đang chạy bên cạnh service đó.

### Client gửi query thì link phân trang phải giữ đúng dữ liệu

Public request:

~~~text
https://api.example.com/v1/orders?status=paid&page=1
~~~

Link trang tiếp có thể là:

~~~text
https://api.example.com/v1/orders?status=paid&page=2
~~~

Cần giữ hostname, scheme, prefix, bộ lọc và quy tắc encode. **Không chỉ thay page trên upstream URL nội bộ** rồi trả thẳng ra response.

## 10. Cookies, Secure, Domain và Path ở sau proxy

Cookie do server gửi qua **Set-Cookie** và được browser xử lý dựa trên **URL public**, các thuộc tính cookie và quy tắc trình duyệt. Không thể dùng hostname upstream nội bộ làm cookie domain cho browser ngoài Internet.

Ví dụ ứng dụng dưới HTTPS:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: text/plain

Welcome
~~~

Ý nghĩa:

- **Secure:** browser chỉ gửi cookie qua những kết nối được coi là an toàn theo quy tắc cookie/browser.
- **HttpOnly:** hạn chế JavaScript truy cập cookie qua các API thông thường.
- **SameSite:** điều khiển cookie trong một số ngữ cảnh cross-site.
- **Path=/**: phạm vi path của cookie trong URL mà browser sử dụng; không phải path tới filesystem hoặc upstream route.
- Khi **Domain** không được khai báo, cookie thường là **host-only**, ràng buộc vào hostname public phản hồi.

### Cookie domain sai

Sai trong ngữ cảnh browser dùng **api.example.com**:

~~~http
Set-Cookie: session=abc123; Domain=orders-service; Path=/; Secure
~~~

Browser có thể từ chối hoặc không dùng cookie theo ý định vì **orders-service** không phải miền phù hợp của trang public.

### Cookie path và rewrite prefix

Nếu app upstream đặt cookie **Path=/orders** nhưng public API nằm dưới **/v1/orders**, browser dùng URL public để xét phạm vi cookie. Cấu hình cookie path có thể cần xét đến prefix public; một số reverse proxy hỗ trợ viết lại thuộc tính cookie theo chính sách đã được cấu hình.

### Secure flag và TLS termination

Backend nhìn thấy **http** nội bộ có thể suy luận sai rằng public request không an toàn và tạo cookie không có **Secure**, hoặc logic login bảo mật có thể từ chối request. Cần cấu hình nguồn sự thật về **scheme công khai** từ proxy đáng tin cậy hoặc sử dụng chính sách cookie riêng được xác định rõ.

Không dùng cookie behavior làm bằng chứng rằng chặng gateway→backend được mã hóa; **Secure** liên quan việc browser sử dụng cookie trên URL ngoài theo quy tắc của browser.

## 11. CORS và origin: backend có thể xử lý origin công khai

Browser có thể chạy frontend:

~~~text
https://app.example.com
~~~

và gọi API:

~~~text
https://api.example.com/v1/orders
~~~

Đây là hai origin khác nhau vì hostname khác nhau, dù cùng HTTPS và port 443. Browser có thể gửi:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Accept: application/json
~~~

Gateway chuyển tiếp tới backend nội bộ. **CORS không được cấu hình bằng cách so Origin của browser với http://orders-service:8080**. Backend hoặc gateway cần xét **Origin công khai** và chính sách chia sẻ tài nguyên dự định công bố.

### Preflight và routing

Với những cross-origin request cần preflight, browser có thể gửi OPTIONS kèm **Origin** và **Access-Control-Request-Method/Headers**. Gateway phải chuyển tiếp hoặc tự xử lý request theo chính sách CORS đúng. Một rewrite sai prefix có thể khiến preflight trả **404** hoặc thiếu header CORS dù GET thực tế có route.

### Phân biệt Origin với Host và địa chỉ upstream

| Giá trị | Ví dụ | Nguồn/ngữ nghĩa |
|---|---|---|
| Request public authority | **api.example.com** | Target HTTP phía client |
| Origin request header | **https://app.example.com** | Origin nơi browser khởi tạo request |
| Upstream connection | **orders-service:8080** | Kết nối gateway→backend |
| Response header CORS | **Access-Control-Allow-Origin: https://app.example.com** | Quyết định chia sẻ của server theo chính sách |

Đây là bốn khái niệm khác nhau. Phản hồi CORS có thể đúng ngay cả khi backend kết nối qua HTTP nội bộ, miễn chính sách và cấu hình bảo mật các chặng phù hợp.

## 12. Cache, CDN và sự khác biệt giữa public URL với upstream URL

Một CDN hoặc reverse proxy cache có thể nhận:

~~~text
https://api.example.com/v1/orders?status=paid
~~~

rồi hỏi upstream:

~~~text
http://orders-service:8080/orders?status=paid
~~~

Cache phải biết **request public** nào tương ứng với response nào. Nếu cache key chỉ sử dụng path upstream và quên hostname public, scheme, query hoặc header biến thể, các tài nguyên không tương đương có thể bị gộp.

### Những khác biệt có thể quan trọng

| Request công khai | Điều có thể ảnh hưởng |
|---|---|
| **api.example.com/v1/orders** | Authority và route công khai |
| **partner.example.com/orders** | Khác hostname, có thể khác dữ liệu/quyền |
| **?status=paid** và **?status=new** | Query khác, kết quả có thể khác |
| **Accept-Language: vi** so với **en** | Response có thể chọn representation khác và cần xét **Vary** |
| **Authorization** hoặc session cookie | Tính riêng tư, chính sách cache và quyền |

HTTP cache tuân theo ngữ nghĩa về method, target URI, freshness, Cache-Control và response selection. Reverse proxy có thể dùng cấu hình cache key riêng nhưng **cấu hình đó không được phép làm lộ dữ liệu của tenant/người dùng khác**.

### Cache redirect sai

Nếu gateway hoặc backend trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: http://orders-service:8080/orders/
~~~

và redirect được cache theo quy tắc áp dụng, client có thể tiếp tục gặp Location sai cả sau khi một phần cấu hình đã được sửa. Khi debug, kiểm tra cả response **3xx**, cache headers và cache của các tầng trung gian.

### Content negotiation không bị thay bằng hostname nội bộ

Gateway cần chuyển tiếp hoặc xử lý các header như **Accept**, **Accept-Language** theo hợp đồng. Chuyện upstream dùng **orders-service:8080** không tự thay đổi mong muốn nhận JSON hay ngôn ngữ phản hồi. Khi backend không trả đúng representation, hãy kiểm tra header forwarding, **Vary**, media type và logic server, không chỉ URL upstream.

## 13. Java Servlet: request mà ứng dụng nhìn thấy khác URL gốc

Một ứng dụng Servlet ở sau proxy có thể đọc thông tin request:

~~~java
import jakarta.servlet.http.HttpServletRequest;

public class RequestInfoExample {
    public void inspect(HttpServletRequest request) {
        System.out.println("scheme=" + request.getScheme());
        System.out.println("serverName=" + request.getServerName());
        System.out.println("serverPort=" + request.getServerPort());
        System.out.println("requestURI=" + request.getRequestURI());
        System.out.println("query=" + request.getQueryString());
        System.out.println("requestURL=" + request.getRequestURL());
        System.out.println("remoteAddr=" + request.getRemoteAddr());
    }
}
~~~

Đây là các thuộc tính mà **Servlet container/framework trình bày cho ứng dụng**, không phải một bản sao bảo đảm của URL công khai ban đầu.

### Các giá trị có thể phụ thuộc cấu hình

Với public URL:

~~~text
https://api.example.com/v1/orders/42?include=items
~~~

và upstream request sau rewrite:

~~~text
http://orders-service:8080/orders/42?include=items
~~~

ứng dụng **có thể** thấy các giá trị tương tự:

| Thuộc tính | Nếu chưa tái dựng public URL | Nếu framework đã dùng forwarded metadata đáng tin |
|---|---|---|
| Scheme | **http** | **https** |
| Server name | **orders-service** hoặc host được proxy chuyển | **api.example.com** |
| Server port | **8080** hoặc port suy ra từ Host | **443** |
| Request URI | **/orders/42** | Tùy cơ chế prefix/rewrite; không mặc định trở lại **/v1/orders/42** |
| Query string | **include=items** | Thường vẫn là **include=items** |
| Remote address | IP proxy gần ứng dụng | Tùy cấu hình: có thể vẫn là proxy hoặc client IP đã xác minh |

Lưu ý: **getServerName()** có thể chịu ảnh hưởng của **Host** mà proxy chuyển đến, ngay cả khi chưa bật xử lý X-Forwarded-Host. Bảng chỉ minh họa những tình huống thường gặp, **không phải đầu ra cố định** cho mọi Servlet container.

### getRequestURL() không tự chứa query

Trong Servlet API, **getRequestURL()** tái dựng URL đến phần path; **query string** là thông tin riêng được trả bởi **getQueryString()**. Nếu muốn tái dựng full URL phục vụ mục đích được phép, phải xét cả query.

Ngay cả khi ghép hai phần này, kết quả cũng chưa chắc là **public URL gốc**, nếu scheme/host/prefix chưa được ứng dụng hiểu đúng hoặc request đã bị proxy rewrite.

### Không công bố endpoint debug chứa thông tin triển khai

Các đoạn code quan sát request nên dùng trong môi trường phát triển hoặc log bảo vệ phù hợp. Không tạo endpoint public tùy tiện trả IP nội bộ, full headers, cookie, Authorization, tên service hoặc chi tiết topology.

## 14. Spring Boot/Spring MVC sau reverse proxy

Spring Boot có thể nhận biết forwarded metadata qua cấu hình hoặc tích hợp container. Với các phiên bản Spring Boot hiện đại, một lựa chọn cấu hình thường gặp là:

~~~properties
# Ví dụ khi ứng dụng chỉ nhận request từ reverse proxy tin cậy
server.forward-headers-strategy=framework
~~~

Giá trị **framework** sử dụng cơ chế của framework để xử lý forwarded headers. Một lựa chọn khác là **native**, cho phép thành phần web server/container xử lý chúng nếu được hỗ trợ; **none** tắt chiến lược đó. Chi tiết khác nhau theo phiên bản Spring Boot, container và cấu hình deployment.

**Quan trọng:** Bật **framework** không tự làm mọi forwarded header trở nên đáng tin. Cần cấu hình **reverse proxy ở ranh giới mạng** để xóa/ghi đè header do client gửi, đảm bảo ứng dụng không bị truy cập trực tiếp qua một đường không được bảo vệ.

### 14.1. Spring ForwardedHeaderFilter

Spring Framework có **ForwardedHeaderFilter** để giúp xử lý thông tin như **Forwarded** và **X-Forwarded-*** khi ứng dụng dùng các API request tương ứng.

Một cấu hình Boot có thể tự thiết lập cơ chế này khi chọn chiến lược thích hợp. **Không nên cài thêm một filter thủ công chồng lên một filter/server strategy đã bật**, vì thứ tự hoặc việc xử lý hai lần có thể gây sai lệch.

Đối với deployment không muốn sử dụng forwarded headers, cần bảo đảm chúng bị loại bỏ ở điểm thích hợp; cơ chế chỉ xóa headers mà không áp dụng cũng có thể cần thiết trong những kiến trúc cụ thể.

### 14.2. Controller Java minh họa quan sát request

~~~java
import jakarta.servlet.http.HttpServletRequest;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderDebugController {

    @GetMapping("/orders/{id}")
    public Map<String, Object> inspect(
        @PathVariable("id") long id,
        HttpServletRequest request
    ) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("id", id);
        result.put("scheme", request.getScheme());
        result.put("host", request.getServerName());
        result.put("port", request.getServerPort());
        result.put("path", request.getRequestURI());
        return result;
    }
}
~~~

Nếu gateway bỏ prefix **/v1**, route ở Spring có thể chỉ là **/orders/{id}**. Controller không cần biết rằng client gọi **/v1/orders/42**, trừ khi nó phải tạo link công khai hoặc có logic phụ thuộc prefix.

Đoạn code dùng để giảng giải, **không nên đưa endpoint debug này ra Internet** khi không cần thiết.

### 14.3. Public base URL cố định cho link nhạy cảm

Với link email hay callback vốn phải dùng domain đã đăng ký, có thể cấu hình:

~~~properties
app.public-base-url=https://api.example.com/v1/
~~~

Ứng dụng có thể dùng **URI.resolve()** để tạo một link từ base đã xác thực:

~~~java
import java.net.URI;

public class PublicLinkDemo {
    public static void main(String[] args) {
        URI publicBase = URI.create(
            "https://api.example.com/v1/"
        );
        URI orderLink = publicBase.resolve("orders/42");

        System.out.println(orderLink);
        // https://api.example.com/v1/orders/42
    }
}
~~~

**Dấu /** cuối base rất quan trọng: nếu base là **https://api.example.com/v1** thì resolve **orders/42** theo URI rules có thể tạo **https://api.example.com/orders/42**.

### 14.4. Đừng tin mọi Host/X-Forwarded-Host để tạo email

Nếu bạn xây URL reset mật khẩu bằng:

~~~text
"https://" + request.getHeader("X-Forwarded-Host") + "/reset?token=..."
~~~

thì một giá trị header giả mạo có thể khiến link trỏ sang tên miền không mong muốn. Với URL nhạy cảm, ưu tiên **base URL cấu hình đã được kiểm tra** hoặc **allowlist hostname đáng tin**. Nếu dùng request metadata, chỉ lấy từ cơ chế đã xác thực đúng trusted proxy chain.

## 15. Cấu hình proxy: ví dụ mô hình, không phải cấu hình production hoàn chỉnh

Ví dụ Nginx khi chính Nginx là điểm vào HTTPS công khai và backend có route **/orders/** (không có prefix **/v1/**):

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    # Cấu hình chứng chỉ và khóa TLS hợp lệ của triển khai thực tế.
    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location /v1/ {
        proxy_pass http://orders-service:8080/;

        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header X-Forwarded-Port  443;
        proxy_set_header X-Forwarded-Prefix /v1;
    }
}
~~~

Ở cách dùng **location /v1/** và **proxy_pass http://orders-service:8080/** có dấu slash cuối, Nginx có thể thay prefix **/v1/** bằng **/** khi tạo upstream URI theo quy tắc của **proxy_pass**. Vì vậy:

~~~text
Public request path:   /v1/orders/42
Upstream request path: /orders/42
~~~

**Cảnh báo:** Ví dụ chỉ minh họa path rewrite và metadata cơ bản. Triển khai production còn phải quản lý header **Forwarded/X-Forwarded-For** và các header có thể bị giả mạo, giới hạn host, xác thực upstream, timeout, TLS, xử lý nhiều proxy, logging và các trường hợp path đặc biệt. Không copy nguyên ví dụ làm cấu hình bảo mật hoàn chỉnh.

### Nếu có thêm load balancer phía trước Nginx

Giả sử client kết nối HTTPS tới cloud load balancer nhưng balancer chuyển **HTTP** tới Nginx. Khi đó ở Nginx, biến scheme của **chặng nhận tại Nginx** có thể là **http**, dù browser dùng HTTPS.

Không được luôn suy rằng **$scheme** hay một header từ hop liền trước chính là scheme của client ban đầu. Cần xác định **điểm kết thúc TLS**, chuỗi proxy đáng tin và chính sách giữ/ghi đè metadata cho từng hop.

### Docker/Kubernetes có thể sử dụng tên service nội bộ

Ví dụ trong mạng container:

~~~text
http://orders-service:8080
~~~

Trong một cluster Kubernetes, địa chỉ có thể mang tên service DNS nội bộ dưới một namespace/domain của cluster. Nhưng không nên hard-code đường dẫn DNS cụ thể rồi coi đó là URL public.

**Tên nội bộ có thể chỉ tồn tại trong mạng riêng** và có thể trỏ tới nhiều backend instances. API consumer bên ngoài cần kết nối qua hostname public, không phải qua service DNS nội bộ.

## 16. Những lỗi thường gặp và cách nhận diện

| Triệu chứng tại client | Nguyên nhân đáng kiểm tra | Bằng chứng hữu ích |
|---|---|---|
| Browser không mở được redirect | **Location** chứa **orders-service:8080** hoặc private IP | Raw response header **Location** |
| Vòng lặp HTTPS redirect | TLS terminate ở proxy, backend vẫn thấy HTTP | Scheme ở mỗi hop, X-Forwarded-Proto tin cậy |
| GET public trả 404 | Prefix **/v1** bị rewrite sai hoặc bị thêm hai lần | Public path, upstream path, route Spring |
| Link phân trang sai host | Backend xây URL từ địa chỉ upstream | JSON **next/self** và public-base config |
| Cookie không được lưu/gửi | Domain hoặc Path sai public URL; Secure/SameSite | Header **Set-Cookie**, browser cookie diagnostics |
| CORS preflight thất bại | OPTIONS không được route hoặc Origin bị kiểm tra sai | OPTIONS, Origin và CORS response headers |
| Kết quả cache sai giữa host/tenant | Cache key không phân biệt public host/query | Cache configuration, Vary, Cache-Control |
| Client thấy mixed content | HTML/link/redirect có **http://** khi trang HTTPS | Network/console URL và response |
| Rate limit dùng nhầm IP | Coi IP proxy là client hoặc tin X-Forwarded-For giả | Trusted proxy chain và IP logs được bảo vệ |
| URL reset password trỏ tên lạ | Host/X-Forwarded-Host giả mạo | Nguồn public base URL và kiểm tra allowlist |
| Backend gọi được service nhưng browser không | Hostname chỉ có DNS nội bộ | DNS resolution từ từng môi trường |
| HTTP 502/504 từ gateway | Upstream không sẵn sàng hoặc phản hồi quá hạn | Gateway error log, health, kết nối nội bộ |

**Không suy ra nguyên nhân chỉ từ status code.** Một HTTP **404** có thể do proxy, gateway hoặc backend trả; HTTP **502 Bad Gateway** và **504 Gateway Timeout** thường thể hiện gateway gặp vấn đề với upstream theo ngữ nghĩa HTTP. Lỗi DNS/TCP/TLS của client đến gateway có thể xảy ra **trước khi nhận được HTTP response nào**.

## 17. Quy trình kiểm tra từ public URL đến upstream

Một quy trình có hệ thống giúp tránh sửa một lỗi ở proxy nhưng tạo lỗi mới ở backend.

### 17.1. Xác định URL và HTTP target phía client

Ví dụ đầu vào:

~~~text
https://api.example.com/v1/orders/42?include=items
~~~

Hãy ghi nhận:

~~~text
Public scheme = https
Public host   = api.example.com
Public port   = 443
Public path   = /v1/orders/42
Public query  = include=items
~~~

Nếu có redirect, cần theo dõi **mỗi Location và URL sau resolution**, không chỉ URL cuối cùng. Đồng thời ghi method, status code, header liên quan và thời điểm.

### 17.2. Kiểm tra public endpoint từ môi trường client

Ví dụ dùng curl:

~~~bash
curl -v 'https://api.example.com/v1/orders/42?include=items'
curl -I 'https://api.example.com/v1/orders/42'
~~~

Các lệnh là minh họa; chỉ chạy trên dịch vụ bạn có quyền kiểm tra. **-v** giúp xem kết nối, request và response; **-I** thường gửi HEAD chứ không phải GET nên response có thể khác về body hoặc cách server xử lý. Không chia sẻ output chứa cookie, token hoặc dữ liệu cá nhân.

Với một DNS public cụ thể mà bạn có quyền quản trị, curl có thể được cấu hình phân giải một hostname đến IP chỉ định để kiểm tra đường đi. Điều đó vẫn **không thay hostname HTTP/TLS mà client xác thực** nếu thao tác đúng kiểu giữ hostname URL; không tự thay URL bằng IP rồi coi hai phép thử tương đương.

### 17.3. Phân biệt lỗi DNS/TLS public và lỗi upstream

| Lỗi | Nơi cần kiểm tra đầu tiên |
|---|---|
| **Không resolve được api.example.com** | Public DNS và resolver của client |
| **TLS certificate mismatch** | Hostname public, TLS endpoint, chứng chỉ |
| **Connection refused ở port 443** | Load balancer/public listener/firewall |
| **HTTP 502 Bad Gateway** | Gateway kết nối upstream, response không hợp lệ hoặc lỗi upstream |
| **HTTP 504 Gateway Timeout** | Timeout ở gateway khi chờ upstream |
| **HTTP 404 Not Found** | Route public, rewrite prefix, route backend hoặc dữ liệu |
| **HTTP 301/302/307/308 bất ngờ** | Location, canonical URL, scheme logic, cookies/auth |

Một client nhận **502** có thể cho thấy đã kết nối được với một thành phần HTTP gateway, nhưng gateway không nhận được kết quả phù hợp từ upstream. Điều đó khác hoàn toàn việc client không thể phân giải tên miền public.

### 17.4. Kiểm tra kết nối nội bộ từ đúng nơi được phép

Trong mạng dịch vụ và môi trường phát triển có quyền truy cập:

~~~bash
curl -v 'http://orders-service:8080/orders/42?include=items'
~~~

Lệnh này **có thể thành công từ container hoặc pod nội bộ nhưng thất bại từ laptop ngoài Internet**. Đó không nhất thiết là sự cố; chính sách mạng có thể cố tình giới hạn upstream.

Không dùng việc chạy được lệnh nội bộ để kết luận public hostname, TLS, CORS hoặc URL redirect đã đúng. Hai chặng cần được kiểm tra riêng.

### 17.5. So sánh path và headers ở hai phía proxy

Một bảng trace hữu ích (đã loại bỏ bí mật):

| Trường | Gateway nhận | Backend nhận |
|---|---|---|
| Scheme | **https** | **http** |
| Authority/Host | **api.example.com** | **orders-service:8080** hoặc Host public tùy cấu hình |
| Path | **/v1/orders/42** | **/orders/42** |
| Query | **include=items** | **include=items** |
| Accept | **application/json** | Thường được giữ |
| Forwarded metadata | Được tạo tại biên | Có thể chứa proto/host/prefix public |
| TLS | Trực tiếp giữa client và gateway | Tùy cấu hình có hoặc không |

Nếu request đi qua nhiều proxy, ghi lại **mỗi hop được quản lý**; đừng chỉ so client và backend rồi đoán tầng nào đã rewrite.

### 17.6. Kiểm tra cả response phía upstream và phía client

So sánh các thành phần:

- HTTP status code có bị gateway chuyển đổi không?
- Header **Location** là URL public hay internal?
- Có sửa **Set-Cookie Domain/Path** không và cookie có được browser chấp nhận không?
- **Content-Type**, **Content-Encoding** và **Vary** có đúng không?
- Body có chứa absolute URLs nội bộ không?
- **Cache-Control** có phù hợp với dữ liệu và quyền truy cập không?
- Có **Access-Control-Allow-Origin** đúng theo chính sách hay không?

HTTP body có thể được proxy nén, giải nén, lọc hoặc chuyển đổi theo cấu hình. Không nên mặc định rằng mọi byte response upstream đều đến client không đổi.

### 17.7. Dùng correlation ID để theo dấu một request

Hệ thống có nhiều proxy nên có một mã định danh request/correlation ID đáng tin cậy để đối chiếu log mỗi hop. Quy tắc tạo, ghi đè, chuyển tiếp mã này cần được thiết kế để tránh client tự giả mạo hoặc gây lẫn log.

Một bảng trace có **request ID, timestamp, hop, public target, upstream target, status, latency** thường giúp tìm lỗi nhanh hơn việc đọc riêng một log backend.

## 18. Bài tập thực hành và đáp án

### Bài 1 — Xác định external và internal URL

Client truy cập **https://api.example.com/v1/books/42**, gateway gửi đến **http://books-service:8080/books/42**. URL nào là external?

**Đáp án:** **https://api.example.com/v1/books/42** là external/public URL. **http://books-service:8080/books/42** là upstream nội bộ được gateway dùng để giao tiếp với backend.

### Bài 2 — Có phải DNS sẽ biết route HTTP?

DNS của **api.example.com** trỏ đến load balancer. DNS có phân biệt **/v1/books** với **/v1/orders** để chọn service không?

**Đáp án:** **Không.** DNS phân giải hostname thành thông tin địa chỉ; route theo HTTP path thường do gateway/router quyết định.

### Bài 3 — HTTP nội bộ có nghĩa browser không dùng HTTPS?

Browser kết nối tới **https://api.example.com**, proxy terminate TLS, rồi gọi **http://orders-service:8080**. Có thể kết luận browser gửi HTTP không mã hóa không?

**Đáp án:** **Không.** Chặng browser→proxy dùng HTTPS; chặng proxy→backend trong ví dụ dùng HTTP. Bảo mật từng chặng phải được đánh giá riêng.

### Bài 4 — Port ngoài và port nội bộ

External URL dùng port mặc định **443**; backend lắng nghe **8080**. Cổng nào thuộc origin mà browser thấy?

**Đáp án:** **443**, vì origin phía browser dựa trên scheme HTTPS, hostname public và effective port 443. **8080** thuộc kết nối upstream nội bộ.

### Bài 5 — Rewrite path

Gateway được cấu hình bỏ prefix **/v1**. Client gọi **/v1/orders/42**. Backend khai báo route **/orders/{id}**. Path upstream cần là gì?

**Đáp án:** **/orders/42**, theo hợp đồng rewrite đã mô tả. Nếu gửi **/v1/orders/42** thì route này có thể không khớp.

### Bài 6 — Host header

Gateway kết nối tới IP nội bộ **10.20.4.17:8080** nhưng gửi header **Host: api.example.com**. Điều này có nhất thiết là lỗi không?

**Đáp án:** **Không.** Host/authority của HTTP request có thể khác địa chỉ kết nối upstream; proxy có thể cố ý giữ public Host để backend xử lý virtual host hoặc xây URL. Hành vi cần phù hợp cấu hình và chính sách tin cậy.

### Bài 7 — Header nào gợi ý scheme ngoài?

Backend nhận HTTP và thấy **X-Forwarded-Proto: https**. Có thể hiểu đây là dấu hiệu client dùng HTTPS ở phía trước không?

**Đáp án:** **Có thể**, nếu giá trị được tạo bởi proxy đáng tin cậy theo topology. **Không tin vô điều kiện** header do một client ngoài tự gửi.

### Bài 8 — Forwarded và X-Forwarded-Host

Header **Forwarded: proto=https;host=api.example.com** cung cấp thông tin gì?

**Đáp án:** Nó ghi metadata mà proxy báo về scheme và host ở một chặng phía trước. Backend chỉ nên sử dụng khi tin cậy proxy đã tạo/chuyển header và parse đúng cú pháp.

### Bài 9 — X-Forwarded-Prefix

Public path **/v1/orders/42** bị rewrite thành **/orders/42**. Header **X-Forwarded-Prefix: /v1** có tự động thay đổi request target trên mọi backend không?

**Đáp án:** **Không.** Nó là metadata ngoài tiêu chuẩn đồng nhất; ứng dụng/framework cần hỗ trợ và được cấu hình thích hợp để tái dựng public URL.

### Bài 10 — Location sai hostname

Backend trả **Location: http://orders-service:8080/login** cho browser Internet. Vấn đề là gì?

**Đáp án:** Link trỏ tới hostname/cổng nội bộ, có thể không phân giải/truy cập được từ browser và có thể làm lộ topology. Cần tạo redirect dựa trên public URL hoặc relative Location đúng prefix.

### Bài 11 — Relative Location cũng có thể sai

Client vừa gọi **https://api.example.com/v1/orders/42**. Backend trả **Location: /orders/43**. URL mà browser tạo sau redirect là gì và có lỗi tiềm ẩn nào?

**Đáp án:** **https://api.example.com/orders/43**; có thể thiếu public prefix **/v1**, nếu gateway chỉ công bố route dưới prefix đó.

### Bài 12 — Redirect loop

Vì sao backend luôn nhìn thấy scheme **http** có thể gây redirect loop khi client thực sự đã dùng HTTPS tại gateway?

**Đáp án:** Backend liên tục yêu cầu HTTPS cho mỗi upstream request HTTP dù browser đã ở HTTPS. Cần chọn nơi thực thi HTTPS enforcement và cung cấp scheme public từ proxy đã tin cậy hoặc cấu hình đúng.

### Bài 13 — Cookie domain

Browser nhận response từ **https://api.example.com**, trong đó có **Set-Cookie: sid=abc; Domain=orders-service; Path=/**. Có thể giả định cookie dùng được cho api.example.com không?

**Đáp án:** **Không.** Domain của cookie phải phù hợp với domain public theo quy tắc browser; tên service nội bộ không phải miền phù hợp.

### Bài 14 — Cookie Secure

Backend dùng HTTP nội bộ, nhưng browser dùng HTTPS công khai. Có nên bỏ cookie **Secure** chỉ vì backend thấy scheme http không?

**Đáp án:** **Không.** Secure flag cần xét phạm vi sử dụng cookie ở browser và chính sách an toàn public URL, không suy từ một chặng upstream HTTP.

### Bài 15 — CORS

Frontend ở **https://app.example.com** gọi API **https://api.example.com/v1/orders**. CORS xét origin của frontend với **http://orders-service:8080** hay với origin public của API?

**Đáp án:** Browser áp dụng CORS giữa origin của frontend và origin **https://api.example.com** mà nó gọi. Backend/gateway cấu hình CORS theo ngữ cảnh public, không lấy hostname upstream làm origin của browser.

### Bài 16 — Phân biệt 502 và DNS lỗi

Client nhận HTTP **502 Bad Gateway** từ gateway. Có thể nói client không phân giải được DNS public không?

**Đáp án:** **Không.** Client đã nhận HTTP response từ một gateway. 502 thường liên quan việc gateway không nhận được phản hồi hợp lệ từ upstream; cần kiểm tra logs và kết nối nội bộ.

### Bài 17 — Link trong JSON

API trả **200 OK** nhưng **links.self** là **http://orders-service:8080/orders/42**. Vì sao response vẫn có thể là lỗi tích hợp?

**Đáp án:** Status 200 chỉ thể hiện xử lý thành công theo ngữ nghĩa response; absolute link trong body có thể không sử dụng được từ bên ngoài và tiết lộ hostname nội bộ. Cần tạo link theo public URL contract.

### Bài 18 — Background job

Một tác vụ không nhận HTTP request cần gửi email chứa link đơn hàng. Nên lấy hostname từ đâu?

**Đáp án:** Dùng public base URL đã được cấu hình, kiểm tra và quản lý theo môi trường. Không tự lấy hostname của container hoặc upstream socket làm external URL.

### Bài 19 — Multi-host

Cùng một backend được truy cập qua **api.example.com** và **partner.example.com**. Có thể lấy duy nhất một hostname từ **orders-service** rồi suy ra cả hai external URL không?

**Đáp án:** **Không.** Cần biết routing/domain và ngữ cảnh request hoặc chính sách base URL phù hợp. Một internal service có thể có nhiều URL công khai.

### Bài 20 — Header giả mạo

Client tự gửi **X-Forwarded-Host: attacker.example**. Vì sao backend không nên lập tức tạo link reset password theo giá trị này?

**Đáp án:** Header do nguồn ngoài có thể giả mạo. Chỉ tin forwarded metadata do proxy tin cậy tạo sau khi lọc/ghi đè dữ liệu client; link nhạy cảm nên dùng public host được allowlist hoặc cấu hình.

### Bài 21 — Public và upstream query

Client gọi **/v1/orders?status=paid&page=2**, gateway bỏ prefix **/v1**. Query upstream nên xử lý ra sao?

**Đáp án:** Nếu hợp đồng rewrite chỉ thay path prefix, upstream thường dùng **/orders?status=paid&page=2**. Query vẫn là dữ liệu target URI cần giữ nguyên ngữ nghĩa; không được xóa chỉ vì đổi route.

### Bài 22 — Cache qua nhiều host

Proxy phục vụ cả **api.example.com** và **partner.example.com**, nhưng cache key chỉ dùng path **/orders/42**. Có rủi ro không?

**Đáp án:** **Có.** Nếu dữ liệu/phạm vi quyền khác nhau theo public host hoặc các yếu tố khác, cache có thể gộp các response không tương đương. Cache key và chính sách cache phải phù hợp với target public và biến thể.

### Bài 23 — Request URI qua Java Servlet

Gateway nhận **/v1/orders/42** và chuyển tiếp **/orders/42**. Trong Servlet, **getRequestURI()** có luôn trả path public **/v1/orders/42** không?

**Đáp án:** **Không.** Nó phản ánh request theo cách container/framework trình bày; path đã rewrite có thể là **/orders/42**. Việc tái dựng prefix public cần cơ chế/config hỗ trợ, không được giả định tự động.

### Bài 24 — Host và remote address

Backend thấy **Host: api.example.com** và **remoteAddr=10.20.1.5**. Có thể kết luận người dùng thực sự có IP **10.20.1.5** không?

**Đáp án:** **Không.** Remote address có thể là proxy trực tiếp kết nối backend. Muốn biết IP client cần chính sách xác thực trusted proxy chain, không chỉ lấy một header hoặc giá trị đầu tiên.

### Bài 25 — Tại sao URL nội bộ gọi được từ pod nhưng không gọi được từ laptop?

Một pod giải được **orders-service**, laptop bên ngoài thì không. Có nhất thiết backend đã hỏng không?

**Đáp án:** **Không.** Tên service có thể chỉ được đăng ký trong DNS nội bộ của cluster. Truy cập public phải đi qua hostname/gateway được công bố.

## 19. Tổng kết

~~~text
CLIENT NHÌN THẤY
https://api.example.com/v1/orders/42
          |
          v
Public DNS -> Load balancer / HTTPS gateway :443
          |
          | Route /v1/orders/*, có thể rewrite path
          | Forwarded metadata do proxy tin cậy đặt
          v
BACKEND NHẬN KẾT NỐI NỘI BỘ
http://orders-service:8080/orders/42
          |
          v
HTTP status + headers + body
          |
          v
Proxy trả response qua URL/connection public
~~~

**External URL** trả lời câu hỏi “người dùng/client cần gọi địa chỉ nào?”. **Internal upstream address** trả lời “proxy/backend kết nối tới đâu trong mạng triển khai?”. Chúng có thể khác scheme, host, port, path và giao thức HTTP trên từng hop, mà vẫn thuộc cùng một chuỗi request-response logic.

Ba nguyên tắc cần ghi nhớ:

1. **Giữ tách biệt public contract và topology nội bộ.** Đừng để IP private, tên service, cổng 8080 hoặc path đã rewrite xuất hiện sai chỗ trong Location, absolute links, cookie hay callback.
2. **Chỉ sử dụng forwarded metadata trong ranh giới tin cậy được cấu hình rõ.** Biên công khai phải xử lý header giả mạo; backend và gateway cần thống nhất scheme/host/port/prefix.
3. **Debug từng hop và từng lớp:** DNS, TCP/TLS, HTTP Host/authority, path/query, forwarded headers, routing, response, redirect, cache, cookie, CORS và log. Một request công khai có thể bao gồm nhiều kết nối nội bộ.

Trong Java/Spring, hãy sử dụng public base URL được cấu hình cho những link cần ổn định, hoặc dùng thông tin request đã được proxy tin cậy tái dựng khi thật sự cần URL theo ngữ cảnh. Cách tiếp cận đó giúp client-server giao tiếp đúng ngữ nghĩa mà không vô tình công khai chi tiết hạ tầng.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, authority, method, response, Location và intermediary.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target, Host và xử lý thông điệp HTTP/1.1.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers như **:scheme**, **:authority** và **:path**.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): header **Forwarded** và metadata qua proxy.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache key, Cache-Control và lựa chọn response.
- [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454): nguyên tắc origin trong web.
- [Spring Boot Reference — Running Behind a Front-end Proxy Server](https://docs.spring.io/spring-boot/reference/how-to/webserver.html#howto.webserver.use-behind-a-proxy-server): cấu hình forwarded headers.
- [Spring Framework — ForwardedHeaderFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ForwardedHeaderFilter.html): xử lý thông tin forwarded trong ứng dụng web.
- [Jakarta Servlet — HttpServletRequest](https://jakarta.ee/specifications/servlet/): request URL, request URI, scheme, server name và query.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): **proxy_pass** và **proxy_set_header**.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parse, resolve và xử lý URI references.




