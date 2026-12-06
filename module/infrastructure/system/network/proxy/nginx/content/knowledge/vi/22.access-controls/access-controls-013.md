# Giới hạn bảo vệ của Nginx trước XSS, SQL injection, CSRF và DDoS

## 1. Nginx bảo vệ được những gì ở lớp biên?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

Khi đứng trước ứng dụng, Nginx là một điểm kiểm soát quan trọng. Nó có thể kết thúc TLS, chuẩn hóa một số request, giới hạn kích thước và tốc độ, kiểm soát IP, thêm security headers, chuyển request tới WAF hoặc từ chối traffic không phù hợp. Những biện pháp này giảm bề mặt tấn công và bảo vệ tài nguyên backend.

Tuy nhiên, Nginx không hiểu đầy đủ ngữ cảnh nghiệp vụ của ứng dụng. Nó không biết một chuỗi đang được đưa vào HTML body, JavaScript string hay SQL query; không biết một thao tác chuyển tiền có đúng quyền của người dùng hay không; cũng không thể tự xác minh CSRF token gắn với session nếu ứng dụng không cung cấp cơ chế đó.

Bài này tập trung vào bốn nhóm rủi ro thường gặp:

- **XSS (Cross-Site Scripting):** dữ liệu không tin cậy được đưa vào trang hoặc DOM theo cách khiến trình duyệt diễn giải thành nội dung thực thi.
- **SQL injection:** dữ liệu không tin cậy bị ghép vào cấu trúc câu lệnh SQL.
- **CSRF (Cross-Site Request Forgery):** trình duyệt của người dùng đã đăng nhập bị dụ gửi một request thay đổi trạng thái tới ứng dụng.
- **DDoS (Distributed Denial of Service):** lượng request hoặc traffic lớn làm cạn băng thông, kết nối, CPU, bộ nhớ hoặc tài nguyên backend.

Nginx có thể giảm tác động của các rủi ro này, nhưng không thay thế secure coding, authorization trong ứng dụng, database hardening, WAF phù hợp và dịch vụ chống DDoS ở lớp mạng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt khả năng bảo vệ ở reverse proxy với bảo vệ trong ứng dụng.
2. Giải thích vì sao Nginx không tự sửa được lỗi XSS và SQL injection.
3. Dùng security headers như Content-Security-Policy và X-Content-Type-Options đúng phạm vi.
4. Hiểu vai trò và giới hạn của WAF khi kiểm tra request.
5. Giải thích vì sao CSRF token và kiểm tra quyền phải được thực hiện ở ứng dụng.
6. Phân biệt CORS với CSRF protection.
7. Phân loại DDoS theo lớp mạng, transport và HTTP/application.
8. Cấu hình limit_req và limit_conn cho endpoint phù hợp.
9. Giới hạn kích thước request và đặt timeout để giảm lãng phí tài nguyên.
10. Xử lý đúng IP client khi Nginx đứng sau load balancer.
11. Thiết kế log và monitoring để phát hiện request bất thường mà không làm lộ bí mật.
12. Xây dựng kiểm thử nhiều lớp trước khi đưa cấu hình lên production.

## 2. Bản đồ trách nhiệm bảo vệ

Một kiến trúc web thường có nhiều lớp:

~~~text
Internet
   |
   v
DDoS filtering / CDN / Edge WAF
   |
   v
Nginx reverse proxy
   |-- TLS termination
   |-- IP access control
   |-- rate / connection limits
   |-- request size and timeout
   |-- security response headers
   |-- optional WAF integration
   |
   v
Application
   |-- authentication / authorization
   |-- output encoding / HTML sanitization
   |-- parameterized SQL
   |-- CSRF token / Origin validation
   |-- business rules and quotas
   |
   v
Database / internal services
   |-- least privilege
   |-- network isolation
   |-- resource limits
   |-- audit
~~~

| Rủi ro | Nginx có thể hỗ trợ | Lớp phải xử lý nguyên nhân chính |
| --- | --- | --- |
| XSS | CSP, nosniff, WAF, chặn request bất thường, TLS | Output encoding theo ngữ cảnh, safe DOM API, HTML sanitization trong ứng dụng |
| SQL injection | WAF, giới hạn body/request, kiểm soát route, log | Parameterized query, allowlist identifier, quyền database tối thiểu |
| CSRF | Chuyển tiếp header tin cậy, giới hạn route/method, WAF rule, một số kiểm tra Origin thô | CSRF token, SameSite, kiểm tra Origin/Referer và authorization trong ứng dụng |
| DDoS | Rate limit, connection limit, timeout, body size, cache và upstream protection | CDN/ISP scrubbing, network filtering, autoscaling, quota ứng dụng và capacity planning |

Nginx là một lớp phòng thủ ở ingress. Khi request đã tới Nginx, một phần băng thông và tài nguyên mạng đã được tiêu thụ. Nếu đường truyền hoặc thiết bị mạng phía trước bị bão hòa, Nginx không thể tự khôi phục kết nối Internet đã bị nghẽn.

## 3. Giới hạn quan sát của Nginx

Nginx xử lý HTTP request ở lớp proxy, nhưng khả năng quan sát phụ thuộc kiến trúc TLS và module được bật.

### 3.1. Khi Nginx kết thúc TLS

Nếu Nginx nhận HTTPS và giải mã TLS tại HTTP server, nó có thể xử lý HTTP method, URI, request headers và body theo cấu hình/module. Một WAF được tích hợp tại điểm này có thể kiểm tra nội dung HTTP mà nó được cấu hình hỗ trợ.

Dù vậy, nhìn thấy request body không có nghĩa Nginx hiểu ngữ nghĩa nghiệp vụ của body. Một trường JSON có thể là tên hiển thị, HTML, SQL parameter hoặc dữ liệu ký số; chỉ ứng dụng mới biết trường đó được sử dụng như thế nào.

### 3.2. Khi dùng TLS passthrough ở stream

Nếu Nginx dùng stream để chuyển tiếp TLS nguyên vẹn, payload HTTP vẫn được mã hóa tới backend. Nginx có thể đọc một số thông tin ClientHello như SNI/ALPN khi bật SSL preread, nhưng không thể kiểm tra HTTP path, cookie, token, HTML, SQL parameter hoặc CSRF token bên trong ciphertext.

Vì vậy, không thể kỳ vọng một HTTP WAF chạy ở Nginx stream kiểm tra được nội dung HTTPS khi Nginx chỉ passthrough. Điểm kết thúc TLS phải nằm tại WAF/gateway có khả năng giải mã và kiểm tra, hoặc tại backend.

### 3.3. Nginx không có ngữ cảnh ứng dụng đầy đủ

Nginx không tự biết:

- User hiện tại thuộc tenant nào.
- Người dùng có quyền sửa bản ghi đang yêu cầu hay không.
- Một giá trị có được đưa vào JavaScript, HTML attribute hay SQL string.
- Request có chứa CSRF token đúng với session không.
- Một thao tác có vi phạm hạn mức nghiệp vụ hay không.
- Một chuỗi trông bình thường ở HTTP có tạo ra SQL động nguy hiểm trong stored procedure hay không.

Không dùng regex ở reverse proxy để thay thế validation, authorization hoặc parameter binding ở backend.

## 4. XSS: Nginx có thể giảm tác động, không sửa được output unsafe

XSS xảy ra khi dữ liệu không tin cậy được trình duyệt diễn giải như HTML, JavaScript, CSS hoặc URL có thể thực thi.

Ví dụ về nguyên nhân trong ứng dụng:

- Một bình luận được render trực tiếp vào HTML mà không encode.
- Một giá trị tìm kiếm được ghép vào JavaScript string.
- Một URL do người dùng cung cấp được đặt vào href mà không kiểm tra scheme.
- Frontend đưa dữ liệu không tin cậy vào DOM bằng API diễn giải HTML.

### 4.1. Phòng ngừa chính ở ứng dụng

Các biện pháp quan trọng:

- Dùng template engine có auto-escaping và không vô hiệu hóa cơ chế này tùy tiện.
- Encode output theo đúng ngữ cảnh: HTML text, HTML attribute, JavaScript, CSS hoặc URL.
- Dùng DOM API an toàn để thêm text thay vì chèn chuỗi HTML không tin cậy.
- Nếu cần chấp nhận HTML do người dùng tạo, dùng HTML sanitizer được duy trì và cấu hình allowlist.
- Tránh các sink nguy hiểm như eval hoặc API diễn giải chuỗi thành markup/script.
- Kiểm tra URL trước khi đặt vào href/src; chỉ cho phép scheme cần thiết.
- Kiểm thử cả dữ liệu phản chiếu, dữ liệu lưu trữ và DOM-based XSS.

Validation đầu vào có ích để giới hạn định dạng, độ dài và kiểu dữ liệu. Nó không thay thế output encoding theo ngữ cảnh.

### 4.2. Content Security Policy là lớp giảm tác động

Nginx có thể thêm **Content-Security-Policy (CSP)** vào response:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    add_header Content-Security-Policy
        "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        always;

    location / {
        proxy_pass http://application;
    }
}
~~~

Ý nghĩa của các directive trong ví dụ:

- **default-src 'self'**: mặc định chỉ tải tài nguyên từ cùng origin.
- **object-src 'none'**: không cho tải plugin/object content.
- **base-uri 'self'**: giới hạn URL base của tài liệu.
- **frame-ancestors 'none'**: không cho trang được nhúng trong frame của website khác.

Đây là policy khởi đầu để minh họa, không phải policy phù hợp cho mọi website. Ứng dụng dùng CDN, font bên ngoài, inline script hoặc payment widget có thể cần policy cụ thể. Hãy kiểm kê tài nguyên hợp lệ trước khi enforce.

### 4.3. Triển khai CSP theo giai đoạn

CSP quá chặt có thể làm hỏng chức năng hợp lệ. Một quy trình phù hợp:

1. Xác định script, style, image, font, connect và frame origin mà ứng dụng thực sự cần.
2. Triển khai **Content-Security-Policy-Report-Only** để quan sát vi phạm mà chưa chặn.
3. Phân loại vi phạm hợp lệ và không hợp lệ.
4. Điều chỉnh policy, ưu tiên nonce/hash cho script khi phù hợp thay vì mở rộng unsafe-inline.
5. Chuyển sang Content-Security-Policy enforce.
6. Theo dõi lỗi trình duyệt và báo cáo CSP sau triển khai.

Ví dụ report-only:

~~~nginx
add_header Content-Security-Policy-Report-Only
    "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    always;
~~~

Nginx chỉ phát header. Nó không tạo nonce an toàn cho từng response, không tự phân tích script của ứng dụng và không bảo đảm CSP không có allowlist quá rộng.

### 4.4. Security headers bổ sung

Nginx có thể thêm một số response headers:

~~~nginx
server {
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
}
~~~

- **X-Content-Type-Options: nosniff** yêu cầu trình duyệt không tự suy đoán một số MIME type trong các tình huống được quy định.
- **Referrer-Policy** kiểm soát lượng thông tin Referer trình duyệt gửi đi.

Với website HTTPS, có thể dùng HSTS:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    add_header Strict-Transport-Security "max-age=31536000" always;
}
~~~

Chỉ gửi HSTS từ HTTPS. Chỉ thêm **includeSubDomains** nếu tất cả subdomain liên quan đã sẵn sàng HTTPS. Tham gia preload là quyết định dài hạn, cần kiểm tra toàn bộ domain trước khi thực hiện.

Các header này là defense-in-depth. Chúng không thay thế output encoding, authorization hoặc kiểm soát nội dung.

### 4.5. Lưu ý kế thừa add_header

Theo quy tắc mặc định, các directive **add_header** ở cấp con chỉ được kế thừa từ cấp cha khi cấp con không khai báo add_header riêng. Một location thêm header riêng có thể khiến bộ header ở cấp server không còn được kế thừa như người vận hành dự kiến.

Ví dụ:

~~~nginx
server {
    add_header X-Content-Type-Options "nosniff" always;

    location /api/ {
        add_header Cache-Control "no-store" always;
        proxy_pass http://application;
    }
}
~~~

Không giả định location /api/ chắc chắn vẫn nhận X-Content-Type-Options. Kiểm tra response thực tế và dùng include file hoặc khai báo policy ở các context phù hợp. Chỉ thị **add_header_inherit** có thêm tùy chọn merge ở các phiên bản mới; kiểm tra phiên bản trước khi dùng.

Không dựa vào header **X-XSS-Protection** cũ như một biện pháp XSS hiện đại. Hãy ưu tiên CSP và bảo vệ ở ứng dụng.

## 5. SQL injection: reverse proxy không thể sửa câu SQL

SQL injection xảy ra khi dữ liệu không tin cậy bị ghép vào cấu trúc câu lệnh SQL hoặc ngôn ngữ truy vấn tương tự.

Ví dụ logic nguy hiểm trong ứng dụng:

~~~text
query = "SELECT * FROM users WHERE name = '" + userInput + "'"
~~~

Nginx chỉ nhìn thấy HTTP request được gửi tới backend. Nó không biết driver database sẽ tạo câu SQL nào, stored procedure có ghép chuỗi động hay ORM có thực thi truy vấn không an toàn.

### 5.1. Biện pháp chính: parameterized queries

Ứng dụng cần tách cấu trúc truy vấn khỏi dữ liệu:

~~~sql
SELECT * FROM users WHERE name = ?
~~~

Giá trị được truyền qua parameter binding của database driver. Không nối trực tiếp dữ liệu người dùng vào câu SQL rồi chỉ cố escape thủ công.

Các lựa chọn cấu trúc không thể bind như table name, column name hoặc sort direction phải được ánh xạ qua allowlist cố định do ứng dụng quản lý.

~~~text
sort = allowlist[userSelectedSort]
direction = allowlist[userSelectedDirection]
query = "SELECT ... ORDER BY " + sort + " " + direction
~~~

Ví dụ trên chỉ minh họa nguyên tắc: giá trị được chọn phải đến từ tập literal đã định nghĩa trong ứng dụng, không phải chuỗi tùy ý của client.

### 5.2. Least privilege ở database

Nếu ứng dụng có lỗi SQL injection, quyền database quá rộng làm hậu quả nghiêm trọng hơn.

- Tách tài khoản database theo service và môi trường.
- Chỉ cấp SELECT/INSERT/UPDATE/DELETE cần thiết.
- Không dùng tài khoản DBA/admin cho request thông thường.
- Giới hạn quyền trên schema, table hoặc view phù hợp.
- Không cấp quyền filesystem hoặc quyền thực thi ngoài nhu cầu.
- Kiểm tra stored procedure và dynamic SQL bên trong procedure.
- Audit các truy vấn có dữ liệu đầu vào từ request.

### 5.3. Nginx giúp gì với SQL injection?

Nginx có thể:

- Giới hạn kích thước body bằng client_max_body_size.
- Giới hạn request rate với limit_req.
- Chặn một số IP hoặc route không được phép.
- Gửi request qua WAF có rule phát hiện mẫu SQL injection.
- Ghi log metadata phục vụ điều tra.
- Chỉ cho phép backend nhận traffic từ Nginx hoặc mạng tin cậy.

Nginx không thể bảo đảm chuỗi request không tạo ra SQL nguy hiểm. Một request hợp lệ về HTTP vẫn có thể kích hoạt một câu SQL sai trong ứng dụng.

### 5.4. WAF phát hiện mẫu không đồng nghĩa chứng minh request an toàn

WAF có thể kiểm tra URI, headers và body theo rule/signature. Nó giúp phát hiện nhiều mẫu bất thường nhưng có giới hạn:

- Có thể có false positive với dữ liệu nghiệp vụ hợp lệ.
- Có thể bỏ sót payload do encoding, parsing khác biệt hoặc logic ứng dụng.
- Có thể không nhìn thấy DOM-based XSS chỉ phát sinh trong JavaScript ở trình duyệt, vì luồng thực thi nguy hiểm có thể không xuất hiện trong request HTTP tới WAF.
- Không biết quyền của user trên từng bản ghi.
- Không thay thế parameterized query.
- Không bảo vệ stored procedure có SQL động nếu request không biểu hiện mẫu mà WAF nhận diện.
- Có thể làm tăng CPU và latency khi kiểm tra body lớn.

Hãy xem WAF là một lớp phát hiện/chặn bổ sung, có tuning và giám sát.

## 6. CSRF: Nginx không tự xác minh ý định của người dùng

CSRF lợi dụng việc trình duyệt tự động gửi credential như session cookie khi người dùng truy cập website. Một website khác có thể khiến trình duyệt gửi request tới ứng dụng mà người dùng đã đăng nhập.

Nginx nhìn thấy request, nhưng không tự biết request đó có được khởi tạo bởi thao tác hợp lệ trong giao diện của người dùng hay không.

### 6.1. CSRF token ở ứng dụng

Với ứng dụng có session state, cơ chế phổ biến là synchronizer token:

1. Server tạo token ngẫu nhiên, khó đoán và gắn với session.
2. Ứng dụng đưa token vào form hoặc response mà client được phép đọc.
3. Client gửi token trong form field hoặc custom request header khi thực hiện thao tác thay đổi trạng thái.
4. Server so sánh token nhận được với token của session.
5. Request thiếu hoặc sai token bị từ chối.

Token không nên được đặt trong URL hoặc log. Không chỉ kiểm tra token có tồn tại; phải kiểm tra token có đúng session và được so sánh an toàn.

Với hệ thống stateless, có thể dùng signed double-submit cookie gắn với session. Không chỉ so sánh hai cookie/client-controlled values theo cách ngây thơ; cần chữ ký mật mã và ràng buộc session phù hợp.

### 6.2. SameSite là defense-in-depth

Cookie session có thể đặt thuộc tính:

~~~http
Set-Cookie: session=...; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

- **Strict** hạn chế gửi cookie trong các cross-site context rộng hơn, nhưng có thể ảnh hưởng điều hướng hợp lệ từ website ngoài.
- **Lax** thường cho phép một số top-level navigation dùng safe method và chặn nhiều cross-site subrequest.
- **None** cho phép cookie trong cross-site context và yêu cầu Secure.

SameSite không thay thế CSRF token trong phần lớn ứng dụng. Cần kiểm tra subdomain cùng site, browser compatibility và bảo đảm GET/HEAD không làm thay đổi trạng thái.

### 6.3. Kiểm tra Origin và Referer

Ứng dụng có thể kiểm tra **Origin** hoặc **Referer** của request thay đổi trạng thái với public origin đã biết.

Việc so sánh phải khớp origin đầy đủ gồm scheme, host và port khi thích hợp. Không dùng phép so khớp chuỗi lỏng như kiểm tra hostname chỉ chứa tên domain mong muốn.

Nếu cả Origin và Referer đều thiếu hoặc Origin là null, không mặc định coi request là đáng tin. Hãy dùng fallback token hoặc chính sách tương ứng với client hợp lệ.

Khi ứng dụng đứng sau proxy, target origin nên được cấu hình từ giá trị server-side đáng tin cậy. Không tin X-Forwarded-Host hoặc X-Forwarded-Proto do client tùy ý gửi.

### 6.4. Fetch Metadata

Một số trình duyệt gửi các header như:

- Sec-Fetch-Site
- Sec-Fetch-Mode
- Sec-Fetch-Dest
- Sec-Fetch-User

Ứng dụng có thể dùng Sec-Fetch-Site để nhận biết request same-origin, same-site, cross-site hoặc none. Đây là tín hiệu bổ sung để chặn các cross-site state-changing request không mong muốn.

Phải có fallback cho client không gửi Fetch Metadata. Cũng cần xác minh proxy trung gian không xóa hoặc sửa các header này. Không coi header do mọi HTTP client gửi là bằng chứng danh tính; nó chỉ cung cấp context của request.

### 6.5. CORS không phải CSRF protection

CORS quyết định JavaScript từ origin khác có được đọc response hay không. Nó không tự ngăn mọi cross-origin request được gửi tới server.

Một form HTML hoặc một số request đơn giản có thể gửi request mà không cần đọc response. Vì vậy, CORS không thay thế CSRF token, SameSite và kiểm tra Origin.

### 6.6. Nginx có thể hỗ trợ CSRF ở mức nào?

Nginx có thể:

- Chuyển tiếp đúng Host, scheme và client address từ trusted proxy.
- Chặn một số method hoặc route không cần thiết.
- Thêm/ẩn header theo policy.
- Tích hợp WAF có rule kiểm tra Origin/Fetch Metadata.
- Ghi log các request bị từ chối.

Nhưng Nginx không tự tạo token gắn với session, không biết token nào hợp lệ cho user nào và không hiểu thao tác nào làm thay đổi trạng thái nghiệp vụ. Để xác thực CSRF đúng, ứng dụng phải kiểm tra token hoặc cơ chế tương đương.

Không chặn toàn bộ request thiếu Origin ở mọi location một cách máy móc: webhook, health check, API client và một số điều hướng hợp lệ có thể có hành vi khác. Xác định endpoint và client trước khi áp dụng policy.

## 7. WAF trước ứng dụng: hữu ích nhưng có giới hạn

Web Application Firewall phân tích request/response theo protocol rules, signatures và policy. WAF có thể phát hiện một số mẫu XSS, SQL injection, protocol violation, file type không được phép và request bất thường.

Một WAF có thể được triển khai:

- Tại CDN/edge trước Nginx.
- Tích hợp với Nginx bằng module được hỗ trợ.
- Trong một gateway riêng giữa Nginx và backend.
- Tại nền tảng cloud/application delivery có WAF.

Tài liệu F5 hiện có **F5 WAF for NGINX** như một lựa chọn sản phẩm riêng. Khả năng triển khai phụ thuộc nền tảng, package, phiên bản và license. Không giả định tính năng WAF có sẵn trong Nginx open source mặc định.

### 7.1. WAF cần TLS visibility

WAF phải nhìn thấy request cần kiểm tra. Nếu TLS kết thúc tại CDN, CDN/WAF có thể kiểm tra trước khi forward. Nếu TLS passthrough qua Nginx stream, HTTP payload không hiển thị tại Nginx để WAF HTTP phân tích.

Xác định rõ TLS termination ở đâu và ai chịu trách nhiệm giải mã, kiểm tra, rồi mã hóa lại chặng tiếp theo.

### 7.2. False positive và tuning

Một rule có thể chặn request hợp lệ, ví dụ nội dung người dùng có ký tự đặc biệt hoặc JSON chứa trường có hình thức giống chữ ký tấn công.

Quy trình triển khai WAF:

1. Bắt đầu ở chế độ monitor/log hoặc policy ít chặn nếu nền tảng hỗ trợ.
2. Thu thập false positive từ traffic hợp lệ.
3. Phân loại theo endpoint, content type và trường dữ liệu.
4. Điều chỉnh policy hẹp theo route/parameter; tránh tắt toàn bộ rule set.
5. Chạy regression tests cho login, upload, search, API và webhook.
6. Chuyển sang blocking theo giai đoạn.
7. Theo dõi false positive, latency, CPU, lỗi 4xx/5xx và phiên bản signature.
8. Có quy trình rollback policy khi phát sinh lỗi.

### 7.3. Kiểm tra vòng đời module

Không cài một module WAF cũ chỉ vì tìm thấy hướng dẫn cấu hình trên Internet. Kiểm tra trạng thái bảo trì, tương thích với Nginx version/ABI, package repository, bản vá bảo mật và hỗ trợ của nhà cung cấp.

Tài liệu Nginx ghi nhận module NGINX Plus ModSecurity WAF cũ đã End-of-Life từ tháng 3 năm 2024. Hãy phân biệt module cũ này với các sản phẩm F5 WAF for NGINX hiện hành và các tích hợp bên thứ ba khác.

## 8. DDoS: phân loại theo lớp và giới hạn của reverse proxy

DDoS không phải một loại request duy nhất. Biện pháp phù hợp phụ thuộc nơi tài nguyên bị cạn.

| Nhóm | Tài nguyên bị ảnh hưởng | Lớp bảo vệ phù hợp |
| --- | --- | --- |
| Volumetric/network | Băng thông Internet, thiết bị edge, đường truyền | ISP, upstream filtering, CDN/Anycast, dịch vụ DDoS scrubbing |
| Transport/protocol | Connection state, socket, handshake và thiết bị mạng | Firewall/edge mitigation, kernel/network tuning, load balancer |
| HTTP/application flood | Worker, CPU, request processing và upstream | CDN/WAF, Nginx limit_req/limit_conn, cache, app quotas |
| Resource-intensive endpoint | Database, search, export, report, login | Rate limit theo route/user/API key, queue, query budget, app authorization |
| Slow client/request | Socket, memory buffer và thời gian chờ | Header/body timeout, request size limit, edge protection, capacity planning |

### 8.1. Nginx không thể hấp thụ một đường truyền đã bị bão hòa

Nếu traffic vượt quá khả năng của đường truyền trước khi tới máy chủ, Nginx không nhận được đủ packet để xử lý. Rate limit trong Nginx chỉ hoạt động sau khi traffic đã đi qua các lớp mạng phía trước.

Với volumetric DDoS, cần phối hợp ISP, CDN/Anycast, cloud DDoS protection hoặc upstream filtering. Nginx là một lớp bảo vệ bổ sung cho HTTP/application traffic.

### 8.2. Rate limit theo IP không chặn được mọi bot phân tán

Giới hạn theo IP hữu ích với một client gửi quá nhiều request, nhưng một hệ thống phân tán có thể dùng nhiều IP khác nhau. Ngược lại, nhiều người dùng hợp lệ có thể đi qua cùng NAT/proxy và bị tính chung một IP.

Kết hợp nhiều tín hiệu phù hợp:

- IP sau trusted proxy.
- API key hoặc account identity ở ứng dụng.
- Route và mức độ tốn tài nguyên.
- CDN bot management/challenge.
- Quota theo tenant/user.
- Cache cho nội dung công khai.
- Giới hạn concurrency tại backend.

Không dùng IP làm danh tính người dùng.

## 9. Giới hạn tốc độ request bằng limit_req

Module **ngx_http_limit_req_module** sử dụng thuật toán leaky bucket để giới hạn tốc độ xử lý request theo một key. Thông thường key là địa chỉ client.

### 9.1. Khai báo zone

Directive **limit_req_zone** đặt trong context http:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m
        rate=10r/s;
}
~~~

Ý nghĩa:

- **$binary_remote_addr**: key là địa chỉ client ở dạng nhị phân, tiết kiệm bộ nhớ hơn dạng chuỗi.
- **zone=api_per_ip:20m**: vùng shared memory giữ trạng thái rate limit.
- **rate=10r/s**: tốc độ trung bình 10 request mỗi giây cho mỗi key.

Shared memory zone được các worker trong cùng một Nginx instance sử dụng chung. Các máy Nginx độc lập không tự đồng bộ trạng thái zone với nhau.

### 9.2. Áp dụng limit_req

~~~nginx
location /api/search/ {
    limit_req zone=api_per_ip burst=20;
    limit_req_status 429;

    proxy_pass http://application;
}
~~~

Nếu request đến nhanh hơn tốc độ cho phép, Nginx trì hoãn request trong phạm vi burst. Khi vượt quá khả năng burst, request bị từ chối.

### 9.3. Hiểu burst và nodelay

~~~nginx
limit_req zone=api_per_ip burst=20;
~~~

Với cấu hình mặc định, request vượt tốc độ có thể bị trì hoãn để giữ tốc độ xử lý gần với rate đã đặt. Điều này tạo hàng đợi ngắn nhưng có thể làm tăng latency.

~~~nginx
limit_req zone=api_per_ip burst=20 nodelay;
~~~

Với **nodelay**, các request nằm trong burst được chuyển tiếp ngay thay vì xếp hàng. Những request vượt burst vẫn bị từ chối. Điều này có thể tạo tải tức thời lên backend, vì vậy không dùng nodelay chỉ để giảm thời gian chờ mà không xem xét capacity.

### 9.4. Giới hạn theo route

Không nên dùng cùng một rate cho mọi endpoint. Ví dụ:

- Login và gửi mã xác minh: giới hạn chặt hơn.
- Search/report/export: giới hạn thấp hơn do tốn tài nguyên.
- Read-only API nhẹ: có thể cho rate cao hơn.
- Health check: cần policy riêng để tránh bị rate limit nhầm.

Ví dụ khai báo nhiều zone trong http:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=login_per_ip:10m
        rate=5r/m;

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m
        rate=10r/s;

    server {
        location = /login {
            limit_req zone=login_per_ip burst=5 nodelay;
            limit_req_status 429;
            proxy_pass http://application;
        }

        location /api/ {
            limit_req zone=api_per_ip burst=20;
            limit_req_status 429;
            proxy_pass http://application;
        }
    }
}
~~~

Các giá trị trong ví dụ chỉ để minh họa. Login rate cần cân nhắc người dùng dùng chung IP; API rate cần tính theo hành vi hợp lệ và năng lực backend.

### 9.5. Dry run trước khi enforce

Nginx hỗ trợ **limit_req_dry_run** từ phiên bản 1.17.1. Trong chế độ dry run, Nginx ghi nhận request vượt ngưỡng nhưng không thực sự giới hạn chúng.

~~~nginx
http {
    limit_req_dry_run on;
}
~~~

Dùng log/metrics để quan sát lượng request sẽ bị delay/reject. Sau khi xác định ngưỡng phù hợp, chuyển dry run sang off và theo dõi tỷ lệ 429.

### 9.6. Status code cho rate limit

Mặc định, limit_req dùng status 503. Có thể đổi sang 429:

~~~nginx
limit_req_status 429;
~~~

HTTP 429 diễn đạt rõ rằng client đã gửi quá nhiều request trong một khoảng thời gian. Ứng dụng có thể bổ sung Retry-After khi có chính sách retry cụ thể; không tự đặt thời gian retry cố định nếu hệ thống chưa xác định được.

## 10. Giới hạn kết nối đồng thời bằng limit_conn

Rate limit và connection limit xử lý hai vấn đề khác nhau:

- **limit_req** giới hạn tốc độ request.
- **limit_conn** giới hạn số request/kết nối đồng thời được tính theo module.

Khai báo zone trong http:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr
        zone=per_ip_conn:10m;

    limit_conn_zone $server_name
        zone=per_server_conn:10m;
}
~~~

Áp dụng:

~~~nginx
location /downloads/ {
    limit_conn per_ip_conn 5;
    limit_conn per_server_conn 500;

    proxy_pass http://download_backend;
}
~~~

Ví dụ giới hạn tối đa 5 connection/request đồng thời được tính cho mỗi IP và tối đa 500 cho virtual server. Cần điều chỉnh theo tải thật và giao thức.

### 10.1. HTTP/2 và HTTP/3

Trong HTTP/2 và HTTP/3, mỗi request đồng thời được xem là một connection riêng cho mục đích limit_conn. Vì vậy, limit_conn không đơn giản là đếm số TCP socket vật lý của trình duyệt.

Hãy kiểm thử với multiplexing và concurrency thực tế. Một trình duyệt có thể dùng một transport connection nhưng gửi nhiều request đồng thời.

### 10.2. Dry run và status

Directive **limit_conn_dry_run** có từ Nginx 1.17.6. Có thể bật để ghi nhận trường hợp vượt ngưỡng mà chưa từ chối request.

~~~nginx
limit_conn_dry_run on;
limit_conn_status 429;
~~~

Mặc định status của limit_conn cũng là 503. Dùng 429 nếu muốn biểu thị giới hạn concurrency đã bị vượt.

## 11. IP client khi Nginx đứng sau load balancer

Rate limit theo IP chỉ đúng khi Nginx nhìn thấy địa chỉ client đáng tin.

Nếu Nginx nhận kết nối từ load balancer, biến **$remote_addr** có thể là IP của load balancer. Khi đó, tất cả client có thể bị gom vào cùng một rate-limit key.

Có thể cấu hình Real IP module:

~~~nginx
http {
    set_real_ip_from 10.20.0.10;
    set_real_ip_from 10.20.0.11;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
~~~

Các địa chỉ trên chỉ là ví dụ cho hai proxy tin cậy. Chỉ khai báo chính xác IP/CIDR của load balancer mà Nginx thực sự nhận traffic từ đó.

### 11.1. Không tin X-Forwarded-For từ mọi client

Nếu Nginx chấp nhận X-Forwarded-For từ nguồn Internet bất kỳ, client có thể tự khai địa chỉ khác và làm sai access log hoặc rate-limit key.

Cần:

- Chỉ tin header từ proxy được xác minh bằng set_real_ip_from.
- Chặn hoặc hạn chế đường truy cập trực tiếp tới Nginx nếu kiến trúc yêu cầu traffic phải đi qua load balancer.
- Xác định đúng real_ip_header hoặc PROXY protocol.
- Kiểm tra real_ip_recursive phù hợp chuỗi proxy.
- Không dùng một header client-controlled làm danh tính.

### 11.2. NAT và mạng dùng chung

Một trường học, văn phòng hoặc mạng di động có thể có nhiều người dùng cùng địa chỉ public IP. Rate limit quá chặt theo IP sẽ tạo false positive.

Có thể kết hợp quota theo user/API key tại ứng dụng và rate limit theo IP ở edge. Không thay IP key bằng header tùy ý do client gửi.

## 12. Giới hạn kích thước request và timeout

Các directive này giúp giảm tài nguyên dành cho request quá lớn hoặc kết nối không tiến triển.

### 12.1. client_max_body_size

~~~nginx
location /api/ {
    client_max_body_size 2m;
    proxy_pass http://application;
}
~~~

Directive giới hạn kích thước request body. Nếu body vượt ngưỡng, Nginx trả **413 Request Entity Too Large** (tên phrase có thể khác theo phiên bản).

Giá trị mặc định là 1m. Đặt 0 sẽ tắt kiểm tra kích thước body; không dùng 0 như cách giải quyết lỗi upload trong production.

Đặt giới hạn theo endpoint:

- JSON API thường cần giới hạn nhỏ.
- Upload file cần ngưỡng riêng và xác minh file ở ứng dụng.
- Không đặt body limit quá lớn cho mọi route chỉ vì một endpoint upload cần tệp lớn.

### 12.2. Header và body timeout

Ví dụ:

~~~nginx
server {
    client_header_timeout 10s;
    client_body_timeout 15s;
}
~~~

- **client_header_timeout** giới hạn thời gian nhận toàn bộ request header.
- **client_body_timeout** giới hạn khoảng chờ giữa các lần đọc body.

Các timeout này không phải tổng thời gian tối đa cho toàn bộ request. Một client tiếp tục gửi dữ liệu trong từng khoảng nhỏ hơn timeout có thể giữ request lâu hơn. Cần chọn giá trị dựa trên mạng người dùng, kích thước upload và yêu cầu nghiệp vụ.

### 12.3. Timeout tới upstream

~~~nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 30s;

    proxy_pass http://application;
}
~~~

- **proxy_connect_timeout** giới hạn thời gian thiết lập kết nối tới upstream.
- **proxy_send_timeout** giới hạn khoảng thời gian giữa các lần ghi request tới upstream.
- **proxy_read_timeout** giới hạn khoảng thời gian giữa các lần đọc response từ upstream.

proxy_read_timeout không phải giới hạn tổng thời gian response. Với endpoint streaming, SSE hoặc long polling, phải đặt timeout phù hợp với nhịp dữ liệu và heartbeat của ứng dụng.

### 12.4. Không dùng timeout ngắn cho mọi route

Timeout quá ngắn có thể làm hỏng:

- Upload file qua mạng chậm.
- WebSocket hoặc long polling.
- Báo cáo/export hợp lệ.
- API xử lý nghiệp vụ dài.
- Streaming response.

Tạo location riêng cho route có đặc tính khác nhau, đặt timeout theo SLA và theo dõi tỷ lệ 408/499/502/504.

## 13. Cấu hình mẫu: bảo vệ API bằng nhiều lớp giới hạn

Ví dụ sau kết hợp rate limit, connection limit, body size, timeout và log metadata:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=login_per_ip:10m
        rate=5r/m;

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m
        rate=10r/s;

    limit_conn_zone $binary_remote_addr
        zone=per_ip_conn:10m;

    limit_conn_zone $server_name
        zone=per_server_conn:10m;

    log_format edge_security
        'time=$time_iso8601 '
        'remote=$remote_addr '
        'method=$request_method '
        'uri="$uri" '
        'status=$status '
        'request_length=$request_length '
        'request_time=$request_time '
        'upstream_time=$upstream_response_time '
        'limit_req=$limit_req_status';

    upstream application {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 443 ssl;
        server_name api.example.com;

        access_log /var/log/nginx/edge-security.log edge_security;

        client_header_timeout 10s;
        client_body_timeout 15s;

        location = /login {
            limit_req zone=login_per_ip burst=5 nodelay;
            limit_req_status 429;

            client_max_body_size 64k;

            proxy_connect_timeout 3s;
            proxy_send_timeout 15s;
            proxy_read_timeout 15s;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://application;
        }

        location /api/ {
            limit_req zone=api_per_ip burst=20;
            limit_req_status 429;

            limit_conn per_ip_conn 20;
            limit_conn per_server_conn 1000;
            limit_conn_status 429;

            client_max_body_size 2m;
            client_body_timeout 15s;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 30s;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://application;
        }
    }
}
~~~

Đây là cấu hình minh họa, không phải giá trị production mặc định. Trước khi áp dụng:

- Thay địa chỉ upstream bằng backend thực.
- Thêm certificate/key đúng vị trí.
- Kiểm tra Nginx build có các module cần thiết.
- Kiểm tra Real IP nếu có load balancer phía trước.
- Xác định location matching và quy tắc kế thừa limit_req/limit_conn.
- Chạy dry run và đo traffic hợp lệ trước khi enforce.
- Điều chỉnh ngưỡng theo endpoint và capacity backend.

### 13.1. Quy tắc kế thừa rate/connection limit

Các directive limit_req và limit_conn được kế thừa từ cấp cha khi cấp hiện tại không khai báo directive cùng loại. Khi một location khai báo một limit_req riêng, không giả định toàn bộ limit_req ở cấp server vẫn được cộng vào location đó.

Nếu cần áp dụng đồng thời giới hạn theo IP và theo virtual server, khai báo cả hai zone và cả hai directive tại cùng cấp thích hợp.

### 13.2. Rate limit không phải bandwidth limit

limit_req giới hạn tốc độ xử lý request. Nó không giới hạn tổng byte tải xuống.

Nginx có directive **limit_rate** để giới hạn tốc độ truyền response cho client trong một số tình huống. Đây là giới hạn băng thông response, không thay thế rate limit request hoặc DDoS scrubbing.

## 14. WAF và rate limit phải được phối hợp

Rate limit và WAF giải quyết hai nhóm câu hỏi khác nhau:

| Cơ chế | Câu hỏi |
| --- | --- |
| limit_req | Một key đang gửi request nhanh tới mức nào? |
| limit_conn | Một key đang có bao nhiêu request/kết nối đồng thời được tính? |
| WAF | Request có vi phạm protocol/security policy hoặc khớp dấu hiệu tấn công không? |
| Authentication | Ai đang gửi request? |
| Authorization | Danh tính đó có quyền thực hiện hành động này không? |
| Application quota | User/tenant có còn hạn mức nghiệp vụ không? |

Một request có thể không vi phạm WAF nhưng vẫn tiêu tốn CPU/database quá nhiều. Ngược lại, một request có thể nằm trong rate limit nhưng vẫn chứa dữ liệu độc hại. Cần kết hợp policy theo route, identity và chi phí xử lý.

### 14.1. Endpoint đắt cần quota riêng

Các endpoint như tìm kiếm toàn văn, export dữ liệu, tạo báo cáo hoặc gửi email có thể tốn tài nguyên hơn nhiều so với endpoint đọc đơn giản.

Nên cân nhắc:

- Rate limit riêng theo route.
- Quota theo account/API key ở ứng dụng.
- Giới hạn concurrency cho job nặng.
- Queue và worker pool.
- Thời hạn tối đa cho tác vụ.
- Cache khi dữ liệu cho phép.
- Idempotency key cho thao tác tạo job.
- Giới hạn số bản ghi hoặc thời gian truy vấn.

Không chỉ tăng rate limit vì client có thể gửi nhiều request hợp lệ về cú pháp.

## 15. Logging và quan sát dấu hiệu bất thường

Một access log hữu ích nên ghi đủ để điều tra nhưng tránh thu thập bí mật.

Ví dụ:

~~~nginx
log_format edge_security
    'time=$time_iso8601 '
    'remote=$remote_addr '
    'method=$request_method '
    'uri="$uri" '
    'status=$status '
    'request_length=$request_length '
    'request_time=$request_time '
    'upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_time=$upstream_response_time '
    'limit_req=$limit_req_status';

access_log /var/log/nginx/edge-security.log edge_security;
~~~

Các trường hữu ích:

- **remote**: địa chỉ client theo góc nhìn Nginx sau cấu hình Real IP.
- **method/uri**: loại request và path, không tự động ghi query string.
- **status**: kết quả HTTP.
- **request_length**: kích thước request nhận được.
- **request_time**: thời gian xử lý tổng thể tại Nginx.
- **upstream_status/upstream_time**: kết quả và thời gian backend.
- **limit_req**: trạng thái rate limiting trên phiên bản hỗ trợ biến này.

### 15.1. Không log bí mật

Tránh ghi trực tiếp:

- Authorization header.
- Cookie hoặc session ID.
- CSRF token.
- API key.
- Password.
- Request body có dữ liệu cá nhân.
- Query string nếu có thể chứa token hoặc thông tin nhạy cảm.

Biến $request_uri và $request có thể chứa query string. Nếu log chỉ cần path, dùng $uri và method thay vì ghi toàn bộ request line.

### 15.2. Metrics cần theo dõi

Theo dõi theo route, virtual host và backend:

- Request rate và concurrency.
- Tỷ lệ HTTP 429, 413, 408, 499, 502, 503 và 504.
- CPU, memory, file descriptors và worker connections.
- Số kết nối upstream và thời gian response.
- Cache HIT/MISS nếu route có cache.
- Số request bị rate limit/delay.
- WAF alert, block, false positive và policy version.
- Database connection pool, query latency và queue depth.

Một đợt tăng 429 có thể là bot, nhưng cũng có thể là ngưỡng quá thấp hoặc client hợp lệ retry quá nhanh. Đối chiếu log ứng dụng và metrics trước khi chặn thêm.

## 16. Lab A: kiểm tra limit_req trong môi trường local

Lab này dùng một backend thử nghiệm và Nginx loopback. Không chạy thử nghiệm tải cao trên production hoặc hệ thống không thuộc quyền quản lý.

### 16.1. Sơ đồ

~~~text
curl
 |
 v
Nginx 127.0.0.1:8080
 |-- limit_req
 |
 v
Test backend 127.0.0.1:9000
~~~

### 16.2. Cấu hình

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=lab_api:10m
        rate=2r/s;

    log_format lab_limit
        'remote=$remote_addr '
        'uri=$uri '
        'status=$status '
        'limit_req=$limit_req_status';

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        access_log /var/log/nginx/lab-limit.log lab_limit;

        location /api/ {
            limit_req zone=lab_api burst=3 nodelay;
            limit_req_status 429;

            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

### 16.3. Kiểm tra cú pháp

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Xác nhận backend test đang lắng nghe cổng 9000.

### 16.4. Gửi một chuỗi request nhỏ

~~~bash
for i in $(seq 1 8); do
    curl -s -o /dev/null -w '%{http_code}\n' \
      http://127.0.0.1:8080/api/ping
done
~~~

Với rate 2r/s và burst 3 nodelay, một số request vượt ngưỡng có thể được chuyển ngay trong burst; request vượt khả năng burst sẽ nhận 429. Kết quả phụ thuộc thời điểm gửi và trạng thái zone.

### 16.5. Quan sát log

~~~bash
sudo tail -f /var/log/nginx/lab-limit.log
~~~

Kiểm tra trạng thái limit_req. Trên các phiên bản hỗ trợ, biến có thể hiển thị PASSED, DELAYED, REJECTED hoặc trạng thái dry-run tương ứng.

### 16.6. Thử dry run

Thêm:

~~~nginx
limit_req_dry_run on;
~~~

Gửi lại cùng số request. Nginx ghi nhận request vượt ngưỡng nhưng không từ chối chúng trong chế độ dry run.

Sau khi hiểu traffic hợp lệ, tắt dry run và kiểm thử lại status 429.

## 17. Lab B: kiểm tra request size và timeout

Dùng endpoint upload thử nghiệm trên loopback.

### 17.1. Cấu hình

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    client_header_timeout 5s;
    client_body_timeout 5s;

    location /upload/ {
        client_max_body_size 64k;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

### 17.2. Gửi body trong giới hạn

~~~bash
curl -i -X POST \
  --data-binary @small-file.bin \
  http://127.0.0.1:8081/upload/
~~~

Backend test cần hỗ trợ endpoint POST tương ứng.

### 17.3. Gửi body vượt giới hạn

Tạo file thử nghiệm lớn hơn 64 KB trong thư mục lab, sau đó gửi lại. Nginx dự kiến trả **413** trước khi chuyển request body tới backend.

Không dùng file dữ liệu thật hoặc dữ liệu nhạy cảm trong lab.

### 17.4. Kiểm tra timeout

Dùng một client test có thể gửi header/body chậm trong môi trường local. Quan sát request timeout và log. Nhớ rằng timeout áp dụng cho khoảng giữa các lần đọc, không phải tổng thời gian request.

## 18. Lab C: kiểm tra security headers và CSP

Dùng một static page thử nghiệm không chứa script bên ngoài.

### 18.1. Cấu hình report-only

~~~nginx
server {
    listen 127.0.0.1:8082;
    server_name localhost;

    add_header Content-Security-Policy-Report-Only
        "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        always;

    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    location / {
        root /srv/www/security-lab;
        index index.html;
    }
}
~~~

### 18.2. Kiểm tra response

~~~bash
curl -i http://127.0.0.1:8082/
~~~

Xác nhận các security headers xuất hiện đúng. Dùng browser developer tools để quan sát CSP report-only violation nếu trang có tài nguyên không khớp policy.

### 18.3. Kiểm tra nội dung không tin cậy ở ứng dụng

Tạo một trường nhập liệu lab và hiển thị giá trị như text thuần bằng framework/DOM API an toàn. Dùng chuỗi đánh dấu vô hại như **<b>demo</b>** để xác nhận trình duyệt hiển thị ký tự như text thay vì diễn giải thành markup.

Nginx không thể biến một output sink nguy hiểm thành an toàn chỉ bằng cách thêm CSP. Hãy sửa output encoding ở ứng dụng.

## 19. Lab D: kiểm thử CSRF policy ở ứng dụng

Lab này cần một endpoint state-changing trong ứng dụng thử nghiệm.

Kiểm thử các trường hợp:

1. Request POST thiếu CSRF token.
2. Request POST có token sai.
3. Request POST có token hợp lệ của session.
4. Request POST có Origin hợp lệ.
5. Request POST có Origin không được phép.
6. Request thiếu Origin/Referer nhưng có token hợp lệ.
7. Request GET không làm thay đổi trạng thái.
8. Request từ cross-site có Fetch Metadata khác dự kiến.

Kết quả mong đợi:

- Token thiếu/sai bị từ chối.
- Token hợp lệ và session hợp lệ được chấp nhận nếu authorization cho phép.
- Origin không hợp lệ bị từ chối theo policy.
- Safe method không thực hiện thao tác thay đổi trạng thái.
- Header Fetch Metadata chỉ là tín hiệu bổ sung; ứng dụng vẫn có fallback.

Nginx có thể đứng trước ứng dụng và chuyển tiếp header, nhưng việc so sánh token/session và quyết định nghiệp vụ phải do ứng dụng thực hiện.

## 20. Troubleshooting: giới hạn bảo vệ không hoạt động như mong đợi

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Rate limit không có tác dụng | limit_req_zone/limit_req sai context hoặc location khác được chọn | Kiểm tra nginx -T và location matching. |
| Nhiều user bị giới hạn cùng lúc | Nginx nhìn thấy IP của load balancer/NAT | Kiểm tra $remote_addr và trusted Real IP. |
| Client thay IP để né giới hạn | Rate limit chỉ dựa vào IP | Kết hợp quota theo account/API key ở ứng dụng và edge bot controls. |
| Request hợp lệ nhận 429 | Rate/burst quá thấp hoặc client retry nhanh | Đo baseline và thử dry run trước khi enforce. |
| Backend vẫn quá tải dù đã limit_req | Nhiều IP phân tán hoặc endpoint tốn tài nguyên | Kết hợp CDN, WAF, global quota, queue và app-level limits. |
| limit_conn không phản ánh số TCP socket | HTTP/2/HTTP/3 tính từng request đồng thời | Kiểm thử concurrency ở tầng HTTP và đọc tài liệu module. |
| 413 xuất hiện ở upload hợp lệ | client_max_body_size thấp hơn yêu cầu nghiệp vụ | Tạo location upload riêng và giới hạn theo loại file. |
| 408 xảy ra với client mạng chậm | client_header_timeout/body_timeout quá ngắn | Đối chiếu mạng người dùng và khoảng đọc giữa các chunk. |
| 504 từ upstream | proxy_read_timeout hoặc backend xử lý quá lâu | Kiểm tra upstream time, backend log và timeout giữa các lần đọc. |
| CSP làm hỏng trang | Policy không bao gồm nguồn tài nguyên hợp lệ hoặc script inline | Dùng report-only, phân tích violation và điều chỉnh policy hẹp. |
| XSS vẫn xảy ra dù có CSP | Output không an toàn, policy quá rộng hoặc DOM XSS | Sửa output encoding/safe DOM và kiểm tra CSP. |
| SQL injection vẫn lọt qua WAF | WAF không hiểu query context hoặc request không khớp signature | Kiểm tra parameterized query và dynamic SQL trong ứng dụng. |
| CSRF vẫn xảy ra dù có CORS | CORS không ngăn mọi request cross-origin | Bổ sung token, SameSite và Origin validation ở ứng dụng. |
| CSRF check lỗi sau khi thêm proxy | Origin/Host/Proto bị thay đổi hoặc header bị strip | Kiểm tra trusted proxy và canonical public origin. |
| WAF chặn request hợp lệ | False positive hoặc policy/signature quá chặt | Dùng monitor mode, phân tích route/parameter và tuning hẹp. |
| WAF không thấy payload HTTPS | TLS passthrough hoặc WAF nằm sau điểm không giải mã | Xác định nơi TLS kết thúc và chuyển WAF tới điểm có visibility. |
| Log thiếu security headers | add_header inheritance hoặc response code | Kiểm tra location và response thực tế bằng curl -i. |
| Log lộ token/session | Ghi $request, query, Cookie hoặc Authorization | Loại bỏ dữ liệu nhạy cảm và chỉ log metadata cần thiết. |
| DDoS vẫn làm nghẽn đường truyền | Traffic bị bão hòa trước khi tới Nginx | Dùng ISP/CDN/upstream DDoS filtering. |
| Rate limit không đồng bộ giữa các node | Shared memory zone chỉ dùng chung trong một instance | Đồng bộ policy ở edge hoặc quota tập trung ở ứng dụng. |

### Quy trình chẩn đoán

1. Xác định traffic bị chặn ở CDN, firewall, Nginx WAF, Nginx core hay ứng dụng.
2. Kiểm tra TLS termination và điểm có thể quan sát HTTP payload.
3. Xác nhận virtual server/location và module thực tế được build.
4. Kiểm tra rate-limit key, burst, status code và Real IP.
5. Đối chiếu request rate với CPU, connection, backend latency và queue.
6. Kiểm tra body size và timeout theo endpoint.
7. Với XSS, kiểm tra output encoding, sanitizer và CSP report.
8. Với SQL injection, kiểm tra parameter binding, dynamic SQL và database privileges.
9. Với CSRF, kiểm tra token/session, SameSite, Origin/Referer và Fetch Metadata.
10. Với WAF, kiểm tra policy version, false positive và audit event.
11. Với DDoS volumetric, kiểm tra băng thông/edge metrics và liên hệ upstream provider.
12. Không log raw password, cookie, authorization hoặc CSRF token để tìm nguyên nhân.

## 21. Checklist thiết kế bảo vệ trước production

### Nginx ingress

- [ ] Xác định TLS termination ở CDN, WAF, Nginx hay backend.
- [ ] Chỉ tin forwarded headers từ proxy được xác minh.
- [ ] Cấu hình limit_req theo endpoint và key phù hợp.
- [ ] Cấu hình limit_conn cho route cần giới hạn concurrency.
- [ ] Dùng dry run để quan sát trước khi enforce nếu phiên bản hỗ trợ.
- [ ] Đặt client_max_body_size theo route.
- [ ] Đặt client_header_timeout, client_body_timeout và upstream timeouts theo hành vi hợp lệ.
- [ ] Không giả định Nginx rate limit chống được volumetric DDoS.

### XSS

- [ ] Ứng dụng encode output theo đúng context.
- [ ] Dùng safe DOM API và sanitizer được duy trì khi chấp nhận HTML.
- [ ] CSP được kiểm tra bằng report-only trước khi enforce.
- [ ] Kiểm tra add_header inheritance.
- [ ] Bật nosniff và security headers phù hợp.
- [ ] HSTS chỉ bật trên HTTPS và chỉ mở rộng subdomain khi sẵn sàng.

### SQL injection

- [ ] Query dùng parameterized statements.
- [ ] Dynamic identifiers/sort direction dùng allowlist.
- [ ] Stored procedure không ghép SQL động từ input.
- [ ] Database account có least privilege.
- [ ] WAF chỉ là lớp phát hiện/chặn bổ sung.
- [ ] Không dựa vào regex ở Nginx để sửa query.

### CSRF

- [ ] State-changing requests có CSRF token hoặc cơ chế phù hợp.
- [ ] Session cookie có Secure, HttpOnly và SameSite phù hợp.
- [ ] GET/HEAD không làm thay đổi trạng thái.
- [ ] Origin/Referer được kiểm tra bằng exact origin.
- [ ] Fetch Metadata có fallback cho client thiếu header.
- [ ] CORS không bị coi là CSRF protection.
- [ ] Canonical public origin và forwarded headers được tin cậy đúng cách.

### DDoS và vận hành

- [ ] Có CDN/ISP/upstream DDoS plan cho volumetric attacks.
- [ ] Có capacity baseline cho bandwidth, worker, file descriptor và backend.
- [ ] Endpoint tốn tài nguyên có quota/concurrency riêng.
- [ ] Có cache cho nội dung công khai khi phù hợp.
- [ ] Có log/metrics cho 429, 413, 408, 499, 502, 503 và 504.
- [ ] Không ghi token, cookie hoặc request body nhạy cảm.
- [ ] WAF có quy trình tuning, signature update và rollback.
- [ ] Có runbook khi traffic tăng đột biến hoặc backend quá tải.

## 22. Bài tập và câu hỏi tự kiểm tra

### Bài 1. Phân chia trách nhiệm XSS

Một trang bình luận được render từ dữ liệu người dùng. Hãy xác định việc nào thuộc Nginx và việc nào thuộc ứng dụng. Giải thích vì sao CSP không thay thế output encoding.

### Bài 2. SQL injection và WAF

Một API tìm kiếm nhận tên cột sắp xếp từ query parameter. Hãy mô tả cách dùng allowlist trong ứng dụng và vì sao parameterized query không thể bind tùy ý tên cột. Nêu vai trò bổ sung của WAF.

### Bài 3. CSRF và CORS

Một frontend cho phép CORS từ một origin tin cậy nhưng không có CSRF token. Giải thích vì sao CORS chưa đủ. Đề xuất token, SameSite và Origin validation phù hợp.

### Bài 4. Dùng limit_req

Một endpoint login có rate trung bình 5 request/phút cho mỗi IP. Viết limit_req_zone, limit_req burst và status 429. Giải thích khác biệt giữa nodelay và delay mặc định.

### Bài 5. Kết hợp rate và connection limit

Một API có thể nhận burst ngắn nhưng backend chỉ xử lý được 20 request đồng thời cho mỗi IP. Viết cấu hình kết hợp limit_req và limit_conn. Giải thích mỗi directive bảo vệ loại tài nguyên nào.

### Bài 6. Real IP sau load balancer

Nginx nhìn thấy toàn bộ request đến từ cùng một IP load balancer. Hãy mô tả cách dùng set_real_ip_from và real_ip_header. Vì sao không tin X-Forwarded-For từ mọi client?

### Bài 7. Slow request và timeout

Một client gửi request body rất chậm. Chọn client_header_timeout, client_body_timeout và client_max_body_size phù hợp. Giải thích vì sao timeout giữa các lần đọc không phải tổng thời gian request.

### Bài 8. DDoS volumetric

Nginx đã giới hạn 10 request/giây/IP nhưng đường truyền vẫn nghẽn. Hãy xác định giới hạn của biện pháp này và đề xuất lớp ISP/CDN/upstream cần bổ sung.

### Bài 9. WAF false positive

WAF chặn một endpoint upload JSON hợp lệ. Hãy thiết kế quy trình monitor, phân tích event, tuning policy và regression test trước khi bật blocking lại.

### Bài 10. Nhiều Nginx node

Một cụm có bốn Nginx instance dùng limit_req_zone theo IP. Vì sao trạng thái rate limit không tự chia sẻ giữa các máy? Đề xuất cách bổ sung quota tập trung ở edge hoặc ứng dụng.

### Câu hỏi tự kiểm tra

1. Nginx có tự sửa lỗi XSS trong ứng dụng không?
2. Vì sao output encoding phải phụ thuộc context?
3. CSP giúp giảm tác động XSS theo cách nào?
4. Vì sao CSP nên được thử bằng report-only?
5. add_header inheritance có thể gây lỗi gì?
6. Nginx có biết SQL query cuối cùng mà backend thực thi không?
7. Parameterized query bảo vệ SQL injection ra sao?
8. Vì sao cần allowlist cho tên cột và sort direction?
9. WAF có thể bỏ sót SQL injection trong trường hợp nào?
10. Vì sao database account cần least privilege?
11. CSRF lợi dụng hành vi nào của browser?
12. Synchronizer token phải gắn với điều gì?
13. SameSite Strict và Lax khác nhau ra sao?
14. Vì sao SameSite không thay thế CSRF token trong mọi ứng dụng?
15. Origin và Referer cần được so sánh theo nguyên tắc nào?
16. Fetch Metadata cung cấp thông tin gì?
17. CORS có ngăn mọi cross-origin request không?
18. Vì sao Nginx không tự xác minh CSRF token của session?
19. WAF cần điểm TLS termination để làm gì?
20. False positive của WAF ảnh hưởng ứng dụng như thế nào?
21. DDoS volumetric khác HTTP flood ở điểm nào?
22. Vì sao Nginx không thể tự xử lý đường truyền đã bị bão hòa?
23. limit_req dùng thuật toán nào?
24. limit_req_zone khai báo trong context nào?
25. burst và nodelay ảnh hưởng request ra sao?
26. limit_conn khác limit_req như thế nào?
27. HTTP/2 và HTTP/3 ảnh hưởng cách đếm limit_conn ra sao?
28. Vì sao rate limit theo IP có thể chặn nhầm người dùng sau NAT?
29. Vì sao chỉ tin forwarded header từ trusted proxy?
30. client_max_body_size trả status nào khi body quá lớn?
31. client_body_timeout có phải tổng thời gian nhận body không?
32. proxy_read_timeout đo khoảng thời gian nào?
33. Dry run giúp triển khai rate limit an toàn ra sao?
34. Vì sao cần quota theo account/API key ngoài IP?
35. Những trường nào nên tránh ghi vào security access log?

## 23. Kiến thức cần ghi nhớ

- Nginx là reverse proxy và lớp kiểm soát ingress; nó giảm bề mặt tấn công nhưng không thay thế secure coding và authorization ở ứng dụng.
- Với **XSS**, biện pháp chính là output encoding theo context, safe DOM API và HTML sanitization khi cần. CSP, nosniff và WAF là lớp bổ sung.
- Với **SQL injection**, dùng parameterized query, allowlist identifier và database least privilege. Nginx không biết câu SQL cuối cùng backend thực thi.
- Với **CSRF**, dùng token gắn session, SameSite, kiểm tra Origin/Referer và Fetch Metadata theo policy. CORS không phải CSRF protection.
- Với **DDoS**, phân biệt volumetric/network, protocol, HTTP flood và endpoint tốn tài nguyên. Dùng ISP/CDN/upstream filtering cho lớp mạng; Nginx rate/connection limit cho HTTP traffic.
- **limit_req** giới hạn tốc độ request bằng leaky bucket; burst cho phép lưu lượng vượt ngưỡng trong giới hạn, nodelay chuyển burst ngay thay vì trì hoãn.
- **limit_conn** giới hạn concurrency; với HTTP/2 và HTTP/3 mỗi request đồng thời được tính riêng theo module.
- **client_max_body_size** giới hạn body và trả 413 khi vượt; timeout thường đo khoảng giữa các lần đọc/ghi, không phải tổng thời gian request.
- Rate limit theo IP cần Real IP/trusted proxy chính xác; không tin X-Forwarded-For từ client tùy ý và không dùng IP làm danh tính.
- WAF cần TLS visibility, policy tuning, cập nhật signature, monitoring và rollback. WAF có false positive và không bảo đảm phát hiện mọi lỗi ứng dụng.
- Các Nginx instance độc lập không tự chia sẻ rate-limit state; quota toàn cụm cần edge hoặc application-level coordination.
- Log metadata vừa đủ; không ghi password, cookie, authorization, CSRF token hoặc request body nhạy cảm.

### Tài liệu chính thức để đối chiếu

- Nginx — Request rate limiting module: https://nginx.org/en/docs/http/ngx_http_limit_req_module.html
- Nginx — Connection limiting module: https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html
- Nginx — Core module (request size and timeouts): https://nginx.org/en/docs/http/ngx_http_core_module.html
- Nginx — Headers module: https://nginx.org/en/docs/http/ngx_http_headers_module.html
- Nginx — Real IP module: https://nginx.org/en/docs/http/ngx_http_realip_module.html
- F5 — WAF for NGINX: https://docs.nginx.com/app-delivery/platform/app-protect/enable-waf/
- OWASP — Cross-Site Scripting Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
- OWASP — SQL Injection Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- OWASP — CSRF Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- OWASP — Denial of Service Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html

Các hostname, IP, rate, body size, timeout và policy trong ví dụ chỉ để minh họa. Trước production, đo baseline traffic hợp lệ, xác nhận module/phiên bản, thử dry run và staging, kiểm tra false positive, rồi rollout theo từng endpoint với monitoring và rollback rõ ràng.
