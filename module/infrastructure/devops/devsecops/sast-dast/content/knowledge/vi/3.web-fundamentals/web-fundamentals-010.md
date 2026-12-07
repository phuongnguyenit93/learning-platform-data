# Reverse proxy, API gateway, WAF và ảnh hưởng đến quan sát kết quả quét

## 1. Vì sao cần hiểu các tầng đứng trước ứng dụng?

Khi kiểm thử một ứng dụng web, người kiểm thử thường gửi yêu cầu đến một URL như `https://staging.example.test/api/orders`. Nhưng dịch vụ xử lý nghiệp vụ có thể không trực tiếp nhận yêu cầu đó. Trên đường đi, request còn có thể qua **reverse proxy**, **API gateway**, **Web Application Firewall (WAF)** và các thành phần mạng khác.

Những tầng này có thể thay đổi đường dẫn, xác thực, giới hạn tốc độ, chặn request, chuyển hướng, lưu cache hoặc tự tạo HTTP response. Vì vậy, một cảnh báo DAST liên quan đến **URL và response quan sát được** chưa chắc phản ánh trực tiếp mã nguồn hoặc hành vi của backend. Ngược lại, việc WAF chặn một payload đáng ngờ cũng **không chứng minh backend đã được sửa lỗi**.

Bài học thuộc chương **Nền tảng web** của module **DEVSECOPS_SAST_DAST**. Trong module, SAST dùng để phân tích bảo mật tĩnh ở mã nguồn, DAST dùng để kiểm thử ứng dụng đang chạy; người học cần biết chọn kỹ thuật, xác minh kết quả, xử lý cảnh báo sai và tích hợp các phép kiểm tra trong CI/CD bằng những công cụ như **Semgrep, CodeQL, OWASP ZAP**. Hiểu kiến trúc trung gian là điều kiện quan trọng để đọc kết quả DAST chính xác.

**Mục tiêu sau bài học:**

1. Phân biệt vai trò của reverse proxy, API gateway và WAF, kể cả khi một sản phẩm thực hiện nhiều vai trò.
2. Giải thích các thay đổi đối với request/response có thể làm sai lệch việc quan sát của scanner.
3. Đọc các dấu hiệu như `301/302`, `401/403`, `429`, `502/504`, cache, header và trang chặn mà không vội gán lỗi cho backend.
4. Thiết kế phạm vi quét, phiên xác thực, log tương quan và kiểm tra đối chứng để phân biệt lỗi ứng dụng với hành vi của tầng trung gian.
5. Kết hợp SAST và DAST trong CI/CD để kiểm tra cả **lỗi tại nguồn** lẫn **hành vi tại điểm vào thực tế**.

## 2. Bức tranh đường đi của một HTTP request

Một kiến trúc minh họa:

```mermaid
flowchart LR
    U["Trình duyệt / ZAP"] --> E["Điểm vào công khai"]
    E --> W["WAF"]
    W --> P["Reverse proxy"]
    P --> G["API gateway"]
    G --> A["Service A"]
    G --> B["Service B"]
    A --> DB[("Cơ sở dữ liệu")]
    B --> DB
```

Đây là **một ví dụ về luồng xử lý**, không phải thứ tự bắt buộc. Trong hệ thống thực tế, WAF có thể tích hợp ngay trong CDN, load balancer hoặc reverse proxy; gateway có thể đảm nhiệm định tuyến, TLS và kiểm tra bảo mật; ứng dụng đơn giản có thể không có gateway.

Một yêu cầu đi qua các ranh giới đáng chú ý:

| Ranh giới | Điều có thể xảy ra | Tác động đến phép quét |
|---|---|---|
Client → điểm vào | DNS, TLS, tên miền, đường dẫn, cookie và token được gửi | Scanner chỉ thấy endpoint mà nó thực sự gọi và tin cậy chứng chỉ của endpoint đó. |
Điểm vào → WAF | Rule có thể phân tích, ghi log, cho phép, chặn, challenge hoặc giới hạn request | DAST có thể quan sát phản hồi của WAF, chưa đến ứng dụng. |
WAF/proxy → gateway | Rewrite path, thay đổi header, định tuyến, xác thực, rate limit, cache tùy cấu hình | URL công khai có thể khác URL backend; nội dung phản hồi có thể đến từ proxy/gateway. |
Gateway → service | Chuyển tiếp danh tính/ngữ cảnh xác thực, áp chính sách, timeout, retry | Hai yêu cầu trông giống nhau bên ngoài có thể đến các service hoặc phiên bản khác nhau. |
Service → database/khác | Thực thi nghiệp vụ, truy vấn, cập nhật dữ liệu | Đây có thể là nơi tồn tại lỗi mã nguồn mà lớp ngoài đang che khuất. |
Đường phản hồi về client | Tầng trung gian có thể sửa hoặc thêm header, nén nội dung, cache, đổi mã lỗi | Bằng chứng HTTP cuối cùng có thể không trùng phản hồi ban đầu của service. |

**Quan sát của một DAST scanner ở bên ngoài** là toàn bộ hành vi từ điểm quét đến URL được phép truy cập. Nó hữu ích để đánh giá trải nghiệm/rủi ro tại điểm vào đó, nhưng không tự chỉ ra thành phần nào tạo ra từng response.

## 3. Reverse proxy là gì và ảnh hưởng đến kết quả ra sao?

**Reverse proxy** là thành phần đứng trước một hoặc nhiều server, nhận request từ client rồi chuyển tiếp tới upstream tương ứng. Client thường chỉ biết tên miền của proxy, không cần biết địa chỉ thực của backend.

Reverse proxy thường đảm nhận một số nhiệm vụ:

- **Định tuyến:** chuyển `/api/` tới backend API và `/assets/` tới nơi phân phối tài nguyên tĩnh.
- **TLS termination:** xử lý HTTPS ở điểm vào; kết nối từ proxy đến upstream có thể được mã hóa hoặc không tùy thiết kế mạng.
- **Cân bằng tải:** chia yêu cầu cho nhiều instance.
- **Sửa/chuẩn hóa request:** thêm header ngữ cảnh, chuyển tiếp tên host, giao thức ban đầu, địa chỉ client hoặc rewrite path.
- **Điều chỉnh response:** nén, gắn cache header, thêm header bảo mật, chuyển hướng từ HTTP sang HTTPS, chuyển lỗi upstream sang trang lỗi chung.

Ví dụ **cấu hình Nginx minh họa**, không phải cấu hình production hoàn chỉnh:

```nginx
server {
    listen 443 ssl;
    server_name staging.example.test;

    # Chứng chỉ TLS, upstream và chính sách tin cậy cần
    # được cấu hình riêng cho môi trường thực tế.
    location /api/ {
        proxy_pass http://internal-api-gateway;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

Trong ví dụ, request tới `/api/orders` được chuyển tới upstream `internal-api-gateway`. Việc Nginx có **giữ nguyên hay viết lại phần đường dẫn** còn phụ thuộc cú pháp `proxy_pass` và `location`; cần kiểm tra cấu hình đang chạy. Phần khai báo chứng chỉ, DNS, truy cập upstream và nhiều thiết lập bắt buộc khác đã được lược bỏ.

### 3.1. Các khác biệt quan trọng khi quét qua proxy

**Chuyển hướng.** HTTP có thể trả `301/308` để chuyển sang HTTPS. Scanner cần đi theo đúng URL, không trộn cảnh báo từ HTTP và HTTPS khi đánh giá rủi ro.

**Thay đổi host/path.** `/public-api/v1/users` có thể được proxy đổi thành `/users` ở backend. Nếu spider chỉ tìm đường dẫn nội bộ trong OpenAPI mà gọi thẳng qua host công khai, nhiều request có thể trả `404` dù route có tồn tại sau bước rewrite phù hợp.

**Header do proxy gắn.** `Strict-Transport-Security` có thể được cấu hình tại điểm kết thúc HTTPS; `Content-Security-Policy` có thể do proxy thêm đối với các trang HTML. Kết quả DAST ở URL công khai cần được gán trách nhiệm cho đúng tầng. CSP và các header khác cần đánh giá theo loại nội dung và mục tiêu bảo vệ, không yêu cầu mọi JSON response có cùng bộ header như trang HTML.

**Trang lỗi thay thế.** Proxy có thể trả trang `502 Bad Gateway` khi không kết nối upstream, hoặc hiển thị trang `index.html` với `200 OK` cho mọi đường dẫn không biết trong một ứng dụng SPA. Một kết quả dựa riêng trên HTTP status có thể dẫn đến kết luận sai.

**Cache.** Một tầng edge/proxy có thể phục vụ nội dung đã lưu mà không gọi backend. Khi kiểm tra lỗi quyền truy cập hoặc dữ liệu nhạy cảm, cần biết dữ liệu nào được cache, cache key có phân tách người dùng/token không và response đang kiểm tra có thực sự đi tới service hay không.

### 3.2. Header chuyển tiếp và ranh giới tin cậy

Các header như `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, `X-Forwarded-Proto` thường truyền ngữ cảnh giữa proxy và backend, nhưng **client cũng có thể tự gửi những header có tên tương tự**.

Backend chỉ nên tin thông tin chuyển tiếp do **những proxy đã được cấu hình tin cậy** cung cấp; tầng điểm vào cần thiết lập hoặc chuẩn hóa header theo chính sách. Nếu ứng dụng mù quáng tin `X-Forwarded-For` để quyết định quyền hoặc giới hạn truy cập, một client có thể làm sai lệch thông tin danh tính/nguồn truy cập. Nếu tin `X-Forwarded-Host` ngoài phạm vi cho phép, ứng dụng có thể sinh URL hoặc redirect không như dự định.

SAST có thể nhận ra một số mẫu dùng header không an toàn trong code, còn DAST quan sát hành vi qua chuỗi proxy đang chạy. Cần phối hợp hai góc nhìn để xác minh lỗi.

## 4. API gateway là gì và khác reverse proxy ở điểm nào?

**API gateway** là điểm vào quản lý các API, thường đứng trước nhiều dịch vụ. Nó có thể sử dụng chức năng reverse proxy, nhưng còn cung cấp các chính sách API tập trung như:

- Định tuyến theo API, phiên bản, tenant hoặc loại client.
- **Authentication:** xác minh token/API key, tích hợp hệ thống danh tính, cấp ngữ cảnh định danh cho upstream.
- **Authorization:** áp dụng một số quyền ở mức route, scope hoặc policy; quyền đến từng tài nguyên vẫn có thể cần kiểm tra trong service.
- **Rate limiting, quota:** giới hạn request theo khóa API, tài khoản, tenant hoặc chính sách khác.
- Kiểm tra schema, biến đổi request/response, aggregate dữ liệu từ nhiều service.
- Cân bằng tải, retry, timeout, giám sát, ghi log và xuất chỉ số.

Tên “API gateway” không bảo đảm hệ thống đã thực hiện đầy đủ những chức năng này. Cần đọc chính sách và quan sát cấu hình đang có.

### 4.1. Vì sao gateway làm khó việc suy luận từ DAST?

Ví dụ request:

```http
GET /api/v1/orders/123 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <test-token>
Accept: application/json
```

Nếu gateway trả `401 Unauthorized` do token hết hạn, scanner **chưa kiểm tra thành công** logic phân quyền trong service quản lý đơn hàng. Nếu gateway chỉ xác thực token rồi service không kiểm tra chủ sở hữu đơn, có thể tồn tại lỗi **Broken Object Level Authorization (BOLA)** mà gateway không phát hiện.

Tương tự, một schema validator ở gateway có thể từ chối kiểu dữ liệu bất thường trước khi service nhận request. Điều đó cho thấy một lớp kiểm soát đang hoạt động tại đường đi được quét, nhưng chưa đủ để kết luận code ở backend xử lý đầu vào an toàn trong mọi đường đi, nhất là khi tồn tại route nội bộ hoặc phiên bản API khác.

### 4.2. Gateway có thể đổi ý nghĩa của mã trạng thái

| Mã HTTP quan sát | Có thể do ai tạo | Cần kiểm tra gì trước khi kết luận |
|---|---|---|
`200/204` | Gateway trả cache, trả đáp ứng mock, hoặc backend xử lý thành công | Response có đến từ backend không? Dữ liệu cuối có đúng quy tắc? |
`301/302/307/308` | Reverse proxy, gateway, ứng dụng hoặc IdP qua luồng đăng nhập | `Location` trỏ đâu? Scanner có đi theo và giữ đúng session không? |
`401` | Gateway xác thực, reverse proxy auth, service | Token có hợp lệ? Request có tới service không? |
`403` | WAF, gateway authorization, service authorization | Rule/policy nào chặn? Có request ID và log tương ứng không? |
`404` | Gateway không có route, rewrite sai, service không có tài nguyên | Đường dẫn công khai và đường dẫn upstream có khớp không? |
`429` | WAF, gateway hoặc service thực thi rate limit | Giới hạn nào kích hoạt? Tần suất quét có làm biến dạng coverage không? |
`502/503/504` | Proxy/gateway khi upstream lỗi hoặc timeout, hoặc service trả lỗi | Kết nối, health, retry, timeout và log upstream nói gì? |

**Mã trạng thái là dấu hiệu ban đầu, không phải chữ ký xác định nguồn phát.** Cùng một mã có thể mang ý nghĩa rất khác nhau tùy kiến trúc, ngữ cảnh xác thực và nội dung response.

## 5. WAF là gì, phát hiện và chặn những gì?

**Web Application Firewall (WAF)** kiểm tra lưu lượng HTTP/HTTPS theo tập rule hoặc mô hình phát hiện để nhận diện và xử lý các mẫu request được xem là rủi ro. Tùy cấu hình, WAF có thể:

- Phát hiện chuỗi đầu vào giống mẫu SQL injection, XSS hoặc path traversal.
- Áp dụng chính sách chặn, theo dõi (log/monitor), challenge, hạn chế tốc độ hoặc luật riêng.
- Dùng ngữ cảnh IP, URI, header, cookie hoặc dấu hiệu bất thường để quyết định cách xử lý.
- Ghi sự kiện theo rule ID, action, thời điểm và định danh request để điều tra.

Không phải WAF nào cũng hiểu toàn bộ nghiệp vụ, hoạt động như nhau hoặc có khả năng phát hiện mọi biến thể tấn công. Cấu hình “phát hiện nhưng không chặn” khác cấu hình “block”; cần biết **chế độ đang chạy và bộ rule áp dụng**.

### 5.1. WAF là lớp bảo vệ bổ sung

Giả sử trong service có đoạn SQL ghép chuỗi chưa tham số hóa:

```python
# Ví dụ minh họa cách triển khai không an toàn.
email = request.args.get("email", "")
sql = f"SELECT id FROM users WHERE email = '{email}'"
rows = db.execute(sql).fetchall()
```

Nếu một payload mang dấu hiệu SQL injection bị WAF chặn với `403`, từ bên ngoài người kiểm thử chỉ quan sát được **WAF đã chặn request cụ thể trong điều kiện đó**. Code bên trong vẫn có thể nguy hiểm. Một đường gọi khác (API nội bộ, route chưa được WAF bao phủ hoặc chính sách WAF thay đổi) có thể bộc lộ lỗi.

Sửa ở nguồn bằng **truy vấn có tham số** (placeholder và API theo driver) vẫn là cách xử lý cốt lõi. WAF có thể giảm rủi ro trong thời gian xử lý nhưng không thay thế biện pháp bảo vệ đúng ở code, xác thực và phân quyền.

### 5.2. WAF và cảnh báo sai

**False positive của WAF:** request hợp lệ bị đánh giá là nguy hiểm, ví dụ người dùng nhập một chuỗi có ký tự đặc biệt trong mô tả sản phẩm nhưng WAF hiểu nhầm thành payload. Hậu quả là chức năng bị chặn.

**False negative của WAF:** request nguy hiểm vượt qua rule và tới ứng dụng.

Hai khái niệm trên nói về **quyết định của WAF**; còn false positive/negative của **scanner DAST** nói về việc kết quả quét có phản ánh đúng lỗ hổng hay không. Một response `403` do WAF tạo ra có thể khiến scanner không tái hiện được lỗ hổng dù backend còn vấn đề; đồng thời phản hồi chặn cũng có thể bị scanner phân loại nhầm là kết quả từ ứng dụng.

## 6. Những cách tầng trung gian làm thay đổi quan sát DAST

### 6.1. Quét bị chặn trước khi vào ứng dụng

Ví dụ bản ghi đơn giản hóa:

```http
GET /api/search?q=probe-input HTTP/1.1
Host: staging.example.test
User-Agent: Security-Scan-Lab

HTTP/1.1 403 Forbidden
Content-Type: text/html
X-Request-ID: lab-203

<html><body>Request blocked</body></html>
```

`X-Request-ID` và trang “Request blocked” ở đây là **dữ liệu minh họa**, không phải dấu hiệu bắt buộc của mọi WAF. Người kiểm tra cần đối chiếu sự kiện trong log của WAF, gateway, proxy và backend (nếu có quyền). Nếu không có bản ghi ở backend nhưng có log WAF tương ứng, request nhiều khả năng đã dừng ở tầng trung gian.

Không kết luận `403` nghĩa là lỗi injection đã được khắc phục. Kết quả đúng là “request kiểm thử cụ thể đã bị chặn tại đường đi này”; tình trạng an toàn của code cần kiểm chứng bằng SAST, review và kiểm thử được cấp phép ở môi trường phù hợp.

### 6.2. Quét bị giới hạn tốc độ

ZAP hoặc công cụ DAST khác có thể gửi nhiều request trong thời gian ngắn. Gateway/WAF có thể bắt đầu trả `429 Too Many Requests` hoặc challenge, khiến các URL sau đó không được kiểm tra.

Hậu quả có thể là:

- Scanner ghi nhận ít endpoint hơn thực tế.
- Kết quả không ổn định giữa hai lần quét vì thời điểm đạt hạn mức khác nhau.
- Công cụ ghi nhận phản hồi từ rate limiter thay vì phản hồi thật của API.
- Một số phát hiện biến mất ở lần chạy sau, nhưng không vì code đã thay đổi.

Cách xử lý là xác định rate limit tại điểm vào, dùng tốc độ kiểm thử phù hợp và tài khoản/khóa test đã được chuẩn bị; ghi nhận số request thất bại do hạn mức. Nếu cần chính sách riêng cho scanner, chỉ cấu hình trong môi trường được ủy quyền, có phạm vi và thời hạn rõ ràng.

### 6.3. Chuyển hướng đến đăng nhập hoặc challenge

Một API yêu cầu xác thực có thể trả `302` tới trang đăng nhập hoặc `401` do gateway. Nếu scanner không có context/session hợp lệ, nó có thể liên tục kiểm tra trang đăng nhập thay vì endpoint nghiệp vụ.

Kiểm tra URL cuối sau redirect, cookie/token, hạn phiên đăng nhập, các điều kiện CSRF và vai trò tài khoản test. Không coi việc spider tìm thấy đường dẫn là bằng chứng nó đã truy cập đúng trạng thái đã xác thực.

### 6.4. Cache và response không đến backend

Nếu CDN/reverse proxy phục vụ bản cache, scanner có thể nhìn thấy `200` từ dữ liệu cũ. Đặc biệt với các API chứa thông tin người dùng, cấu hình cache key sai có thể trở thành rủi ro riêng (lộ dữ liệu giữa các phiên). Tuy nhiên, có header `Age` hoặc `X-Cache` chỉ là manh mối phụ thuộc hệ thống, không đủ để kết luận cache có lỗi.

Khi xác minh, cần xem quy tắc cache thực tế, mức phân tách theo user/token/tenant, header `Cache-Control`, response body và log truy cập upstream.

### 6.5. Proxy trả thành công cho đường dẫn không tồn tại

Một ứng dụng SPA có thể cấu hình fallback sang `index.html` cho mọi route frontend. Request tới `/missing-path` cũng nhận `200 OK`, dù backend không có tài nguyên tương ứng. Scanner nếu chỉ dựa trên status có thể báo “đường dẫn nhạy cảm tồn tại”.

Phải so sánh **body**, `Content-Type`, độ dài, dấu hiệu HTML của ứng dụng và một URL không tồn tại đã biết. Tránh dùng riêng status `200` làm bằng chứng truy cập thành công tài nguyên nhạy cảm.

### 6.6. Header bảo mật bị thêm, bỏ hoặc trùng

Một số header có thể được tạo ở backend rồi bị proxy ghi đè, hoặc bị thêm lần nữa. Quan sát cuối cùng tại URL công khai mới là hành vi mà trình duyệt/client nhận được, nhưng việc sửa có thể nằm ở cấu hình proxy hoặc app.

Ví dụ, phát hiện “thiếu header bảo mật” cần làm rõ **đáp ứng nào** (HTML, JSON, redirect, trang lỗi WAF) và **điểm vào nào**. Một trang lỗi do WAF tạo ra không nhất thiết sử dụng cùng bộ header với trang ứng dụng; kiểm tra theo chính sách rủi ro của từng bề mặt.

## 7. Phân biệt lỗi ứng dụng, lỗi cấu hình và nhiễu từ scanner

Mục tiêu triage là đi từ một quan sát bên ngoài đến **giả thuyết nguyên nhân có bằng chứng**.

| Quan sát khi quét | Khả năng cần điều tra | Bước xác minh |
|---|---|---|
Payload nghi vấn nhận `403` | WAF chặn, gateway từ chối quyền, hoặc app chủ động từ chối | Đối chiếu request ID, WAF rule/action và log route upstream. |
Mọi URL đều trả `200` với cùng HTML | SPA fallback hoặc proxy trả trang mặc định | So sánh response body/Content-Type với đường dẫn chắc chắn không tồn tại. |
Chỉ một số endpoint `404` | Rewrite sai, gateway chưa khai báo route, phiên bản API sai | So sánh public path với route gateway và upstream path. |
Hầu hết request `401` | Thiếu/hết hạn token, context ZAP sai, gateway auth | Kiểm tra luồng đăng nhập và request đã xác thực. |
Lúc đầu `200`, sau đó `429` | Rate limit hoặc chống bot | Đối chiếu thời điểm, giới hạn và tổng request từ scanner. |
Cảnh báo “thiếu header” chỉ ở trang lỗi | Header do tầng khác tạo | Kiểm tra response ứng dụng thật và trang lỗi riêng. |
Nội dung không đổi sau khi deploy bản sửa | Cache còn dữ liệu cũ, sai backend, rollout chưa xong | Gắn build ID vào log, kiểm tra routing/cache và phiên bản instance. |
`502/504` trong lúc quét | Upstream chậm, timeout hoặc lỗi mạng | Kiểm tra health, tài nguyên, retry, timeout và log. |

Một finding có thể có **nhiều nguyên nhân liên quan**. Ví dụ WAF trả `403` nhưng backend vẫn có lỗ hổng; khi đó “WAF đang chặn payload” và “code cần sửa” đều có thể đúng. Không nên xóa finding SAST chỉ vì finding DAST không tái hiện được qua WAF.

### 7.1. Lưu hồ sơ bằng chứng tối thiểu

Khi phân tích một cảnh báo, lưu những thông tin cần thiết trong phạm vi được phép:

1. **Điểm quét:** URL công khai, môi trường, DNS/route dự kiến, thời điểm và vị trí scanner.
2. **Danh tính:** vai trò, loại xác thực, phiên test; không đưa token/password nguyên văn vào báo cáo.
3. **Yêu cầu:** method, path, query và body đã ẩn dữ liệu nhạy cảm, các header cần thiết.
4. **Phản hồi:** status, chuỗi redirect, body/kiểu nội dung, header liên quan và độ trễ.
5. **Tương quan:** request/trace ID (nếu có), log WAF/proxy/gateway/service, build/version được truy cập.
6. **Kết luận có phạm vi:** đã tới service hay chưa, tầng đã trả response, giả thuyết còn thiếu bằng chứng nào và hướng kiểm thử tiếp.

Không tự coi các header như `Server`, `Via` hoặc `X-Request-ID` là chỉ dấu đáng tin tuyệt đối: chúng có thể bị bỏ, sửa hoặc giả mạo. Log bên trong đáng tin hơn khi có cấu hình truy vết và phân quyền phù hợp.

## 8. Ví dụ thực hành: WAF che dấu kết quả kiểm thử injection

**Bối cảnh giả định:** một dịch vụ nội bộ có endpoint tìm tài khoản `GET /api/users?email=...`, phía trước là gateway và WAF. Team phát triển nghi ngờ code dùng ghép chuỗi SQL. Môi trường thực hành là staging riêng, có dữ liệu giả và được phép quét.

### 8.1. Ba góc nhìn cùng lúc

| Góc nhìn | Dữ liệu nhìn thấy | Kết luận hợp lệ |
|---|---|---|
Semgrep/CodeQL quét source | Đường dữ liệu từ tham số `email` đến nơi tạo/thực thi SQL nếu rule/query nhận diện được | Code có mẫu đáng ngờ cần kiểm tra và sửa; không cần vượt qua WAF để phân tích. |
ZAP gọi URL công khai qua WAF | Một số input nhận phản hồi bình thường, input bị rule WAF nhận diện nhận `403` | Tầng ngoài chặn các request cụ thể; chưa đủ kết luận backend an toàn. |
Kiểm thử được kiểm soát trên môi trường tích hợp riêng | Cùng phiên bản backend, dữ liệu giả, đường vào chỉ dành cho test và giám sát được | Có thể xác minh hành vi của backend độc lập với tác động của WAF, nếu được ủy quyền và cấu hình an toàn. |

**Không tự ý đổi DNS, truy cập IP nội bộ, tắt WAF hoặc loại bỏ chính sách production để “lấy kết quả thật”.** Nếu cần tách từng lớp trong quá trình điều tra, nhóm vận hành phải bố trí môi trường test riêng với phạm vi, quyền truy cập và dữ liệu phù hợp. Hai phép kiểm tra “qua tầng ngoài” và “trong vùng tích hợp” có mục đích khác nhau; không gộp báo cáo.

### 8.2. Quy trình xác minh

1. **Chụp điều kiện ban đầu:** commit/build, URL staging, đường định tuyến, phiên bản rule WAF và tài khoản test.
2. **Chạy SAST:** tìm vị trí code liên quan, kiểm tra đã dùng parameterized query hay chưa và rule có bao phủ flow này không.
3. **Chạy DAST trên URL public của staging:** dùng phiên xác thực hợp lệ, theo dõi status, body và các request bị chặn.
4. **Tương quan log:** tìm action/rule WAF và request ID; kiểm tra gateway/service có nhận request cụ thể không.
5. **Phân loại:** phản hồi `403` do WAF là một kết quả về **biện pháp phòng vệ tại edge**, không phải bằng chứng đã sửa code. Nếu thiếu dữ liệu, đánh dấu “chưa xác minh” thay vì “không có lỗ hổng”.
6. **Sửa tại nguồn:** thay ghép chuỗi SQL bằng truy vấn có tham số phù hợp với driver/ORM; bổ sung regression test.
7. **Quét lại:** xác nhận SAST không còn phát hiện cùng nguồn lỗi, kiểm tra endpoint staging hoạt động đúng và WAF không chặn nhầm request hợp lệ.

### 8.3. Mẫu kết luận có trách nhiệm

> Scanner DAST nhận HTTP 403 cho một số request kiểm thử tại `staging.example.test`. Log cho thấy WAF chặn trước khi request tới backend. Kết quả này xác minh hiệu lực của một rule WAF trong điều kiện quan sát, nhưng chưa xác định mức độ an toàn của code xử lý `email`. Phân tích SAST và review code là phần bằng chứng cần kết hợp trước khi đóng finding.

Một báo cáo tốt phân biệt **điều đã quan sát** với **điều mới suy đoán** và nêu rõ phạm vi.

## 9. Cấu hình phạm vi quét DAST khi có proxy, gateway và WAF

### 9.1. Xác định mục tiêu trước khi quét

Có ít nhất hai câu hỏi khác nhau:

**A. “Người dùng bên ngoài nhìn thấy và có thể tương tác gì?”** Quét qua URL công khai của staging với WAF/gateway/proxy giống cấu hình vận hành dự kiến. Đây là góc nhìn hệ thống tích hợp và bề mặt phơi lộ.

**B. “Riêng backend xử lý request thế nào?”** Phân tích SAST, code review, integration/API security tests và khi cần kiểm thử bên trong mạng staging được bố trí riêng. Kết quả không đại diện trực tiếp cho đường đi public nhưng giúp xác định nguyên nhân gốc.

Kế hoạch test phải ghi rõ đang trả lời câu hỏi nào. Không gọi một bài quét có ít endpoint là “đầy đủ” chỉ vì scanner kết thúc thành công.

### 9.2. Chuẩn bị tài liệu định tuyến và xác thực

Trước khi chạy, xác định:

- Public base URL, API version/prefix, route rewrite và API spec/OpenAPI tương ứng.
- Nơi TLS kết thúc, đường đi HTTPS, chứng chỉ được tin cậy và tên miền được phép quét.
- Cách đăng nhập/đổi token, redirect, CSRF, cookie, phiên hết hạn và các role test.
- Điểm đặt WAF/gateway, rule/action, ngưỡng rate limit, challenge và retry/timeout.
- Những endpoint có tác động dữ liệu phải giới hạn hoặc loại trừ khỏi active scan.
- Nơi lấy log/trace ID và người có quyền điều tra khi bài quét không đến backend.

**Phạm vi quét cho phép** gồm môi trường, URL, tài khoản, thời gian, loại kiểm thử và mức tải. Bất kỳ thay đổi nào về WAF/rate limit để phục vụ kiểm thử đều phải có chủ đích, được ghi lại và phù hợp mục tiêu kiểm tra.

### 9.3. Ví dụ ZAP Baseline trên staging

Với Docker và shell tương thích POSIX, lệnh minh họa:

```bash
# Quét mục tiêu staging đã được cho phép.
# Thư mục hiện tại được mount để lưu báo cáo HTML.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

`staging.example.test` chỉ là địa chỉ giả định, phải đổi thành mục tiêu được phép và truy cập được từ container. ZAP Baseline thường kết hợp khám phá với **passive scanning**; đây không phải một bài quét active toàn diện. Nếu scanner không vào được các API cần token, kết quả chỉ phản ánh những request thực tế được gửi và nhận.

Với API khó khám phá từ HTML, cung cấp OpenAPI/endpoint list và thiết lập authentication context, session và user phù hợp. Khi dùng active scan, chuẩn bị staging có dữ liệu giả, giới hạn tốc độ, thời gian và phạm vi được phê duyệt; không tự động chạy active scan vào production.

### 9.4. Đối chứng trước khi tin báo cáo

Sau khi chạy ZAP, không nên chỉ xem số lượng alerts. Hãy kiểm tra:

| Câu hỏi đối chứng | Dấu hiệu cần xem |
|---|---|
Scanner đã gọi đúng base URL? | Host, protocol, public path và redirect cuối. |
Scanner đã đăng nhập đúng? | Cookie/token test, status các endpoint chỉ dành cho người có quyền. |
Gateway có chuyển đúng route? | Request ID và log route/upstream. |
WAF có chặn traffic scan? | Action, rule ID, tỷ lệ request bị 403/challenge. |
Có bị rate limit? | 429 theo thời gian, số request từng khoảng, log quota. |
Response có thực sự từ backend? | Trace/log service, body, response header và chính sách cache. |
Độ bao phủ có đủ? | Endpoint quan trọng, method, role, trạng thái nghiệp vụ và API version. |
Alert đã được xác minh? | Request/response và bằng chứng độc lập, không chỉ severity do tool gán. |

Ví dụ nếu báo cáo có 0 alert nhưng 90% các API bảo vệ đều trả `401`, kết quả **thiếu độ bao phủ**, không chứng minh ứng dụng an toàn. Tỷ lệ 90% ở đây chỉ minh họa trường hợp thiếu xác thực; nhóm cần đo số liệu thực tế của lần quét.

## 10. SAST nhìn thấy gì khi ứng dụng nằm sau nhiều tầng?

**Semgrep và CodeQL** phân tích code/biểu diễn chương trình theo rule và query. Chúng không cần gửi request qua gateway hoặc WAF để tìm các mẫu lỗi trong code đã nằm trong phạm vi phân tích.

Điều này mang lại các ưu điểm:

- Một lỗi ghép SQL, xử lý đầu vào hoặc API nguy hiểm vẫn có thể bị phát hiện dù WAF chặn request khi thử từ bên ngoài.
- Kết quả thường gắn với file, dòng hoặc flow để xác định nguyên nhân sửa.
- Có thể chạy khi tạo PR, trước khi deploy môi trường kiểm thử.

Nhưng SAST cũng có những giới hạn:

- Quét source của service không tự đọc được cấu hình WAF do đội hạ tầng quản lý hoặc policy gateway nằm ở hệ thống khác.
- Không thể chỉ từ một dòng code biết chính xác TLS/header/cache và route cuối cùng người dùng thấy.
- Việc có kiểm tra quyền ở gateway không đảm bảo logic phân quyền theo tài nguyên của service đúng; ngược lại, không thấy middleware trong service chưa đủ kết luận endpoint công khai không được bảo vệ.
- Rule, query, framework và cấu trúc build có thể tạo false positive/false negative.

Với cấu hình proxy/gateway/WAF lưu dưới dạng code, có thể dùng **configuration/IaC scanning** hoặc rule chuyên biệt để bổ sung. Tuy nhiên, phải xác nhận phạm vi của các rule đó, không mặc định mọi finding hạ tầng đều được phát hiện bằng SAST ứng dụng.

### Ví dụ phối hợp tín hiệu

| Nguồn | Phát hiện | Hành động phù hợp |
|---|---|---|
Semgrep/CodeQL | Phát hiện luồng dữ liệu đến SQL không tham số hóa | Review và sửa code, viết regression test. |
ZAP qua staging public | Request nghi vấn nhận 403 do WAF | Xác minh WAF rule/action; ghi nhận khả năng che khuất kết quả DAST. |
Kiểm tra gateway/proxy | Route bypass auth ở đường dẫn phiên bản cũ | Sửa routing/policy, kiểm thử toàn bộ entry point. |
Kiểm thử API có role | User A xem được đơn của user B | Xác minh BOLA và sửa phân quyền theo đối tượng ở service hoặc tầng chịu trách nhiệm. |

Các kết quả này có thể cùng tồn tại; chúng phản ánh **những lớp kiểm soát và mục tiêu kiểm thử khác nhau**.

## 11. Đưa kiểm tra các tầng vào CI/CD

Mục tiêu là có **hai nhóm bằng chứng bổ sung**: lỗi có thể nằm trong code trước khi chạy và hành vi của bản triển khai qua điểm vào thật sau khi chạy.

```mermaid
flowchart TD
    PR["Pull request"] --> SA["Semgrep / CodeQL"]
    SA --> B["Build và kiểm thử"]
    B --> DEP["Deploy staging cùng gateway/WAF"]
    DEP --> HF["Kiểm tra health, route và auth"]
    HF --> ZA["ZAP Baseline + API tests"]
    ZA --> T{"Traffic có đến đúng endpoint?"}
    T -- "Không" --> CFG["Điều tra redirect, WAF, 401, 429, rewrite"]
    T -- "Có" --> TRI["Triage findings + đối chiếu log"]
    CFG --> HF
    TRI --> G["Áp dụng release gate theo rủi ro"]
```

### 11.1. Chia kiểm tra theo giai đoạn

| Giai đoạn | Hoạt động | Điều kiện cần quan sát |
|---|---|---|
PR | SAST Semgrep/CodeQL; review thay đổi proxy/gateway config nếu có | Finding mới, code context, rule được quản lý, chính sách review. |
Build/unit/integration | Unit tests, API authorization tests, kiểm tra quy tắc dữ liệu | Bất biến nghiệp vụ được bảo đảm độc lập WAF. |
Deploy staging | Triển khai app cùng cấu hình tuyến edge dự kiến | Route, DNS, TLS, upstream, build ID và logging hoạt động. |
Smoke test | Kiểm tra URL public, auth, redirect và một endpoint được phép | Scanner sẽ tới service đúng với phiên phù hợp. |
DAST | ZAP Baseline/API tests; active scan ở job được cấp phép | Coverage thực tế, tỷ lệ 401/403/429, request đã tới upstream. |
Triage/release | Đối chiếu bằng chứng, sửa code hoặc edge config | Lỗi nghiêm trọng được xử lý, khoảng trống kiểm thử được ghi nhận. |

### 11.2. Gate phải phân biệt “không có lỗi” và “không quét được”

Một pipeline nên tách tối thiểu các kết quả:

- **SCAN_ERROR:** không kết nối được, hỏng xác thực, proxy/gateway lỗi, cấu hình công cụ sai.
- **NOT_COVERED:** route, role hoặc trạng thái quan trọng chưa được gọi thành công.
- **FINDINGS_NEED_TRIAGE:** có cảnh báo, chưa xác minh nguồn và mức độ.
- **VERIFIED_ISSUE:** có bằng chứng lỗi ở code, gateway, WAF policy hoặc triển khai.
- **TESTED_NO_FINDING:** các ca kiểm tra đã chạy theo phạm vi được mô tả và không tìm được vấn đề ở những ca đó.

Đừng tự đổi SCAN_ERROR hoặc NOT_COVERED thành thành công chỉ vì file báo cáo rỗng. Ngược lại, cũng đừng đánh đồng mọi cảnh báo từ trang chặn WAF với một lỗ hổng backend.

### 11.3. Quản lý sự khác biệt giữa môi trường

Staging và production có thể khác DNS, phiên bản gateway, tập rule WAF, rate limit, TLS termination hoặc cache. Điều tra phải lưu **cấu hình và phiên bản thực tế** của hệ thống được kiểm thử. Một ca PASS ở staging không tự đảm bảo production giống hệt; một ca FAIL ở staging cũng chưa cho phép suy diễn tình trạng production khi đường đi khác nhau.

Khi cập nhật policy WAF, API gateway hoặc route proxy, nên kiểm thử hồi quy với các request **hợp lệ** để tránh chặn nhầm chức năng, cùng các request **không hợp lệ** trong môi trường cho phép để bảo đảm bảo vệ theo yêu cầu.

## 12. Bài thực hành: điều tra một báo cáo ZAP bất thường

**Tình huống giả định:** ZAP quét staging của một hệ thống bán hàng. Báo cáo có rất ít alert. Trong lịch sử request xuất hiện:

```text
GET /api/items?category=books       -> 200
GET /api/orders                      -> 302 /login
GET /api/orders/123                  -> 302 /login
GET /api/search?q=sample             -> 200
GET /api/search?q=scan-marker        -> 403
GET /api/search?q=scan-marker        -> 403
GET /api/health                      -> 429
GET /api/nonexistent                 -> 200 (text/html, trang SPA)
```

Đây là **dữ liệu mô phỏng**, không có đủ dữ liệu để khẳng định request nào là payload tấn công hay policy nào đã kích hoạt.

### 12.1. Yêu cầu phân tích

1. Vì sao không thể kết luận “API orders an toàn” từ hai phản hồi `302 /login`?
2. Với `403` ở `/api/search`, còn cần thông tin gì để biết WAF hay backend đã trả response?
3. `429` làm giảm độ bao phủ các request sau như thế nào?
4. Vì sao `/api/nonexistent` trả 200 không chứng minh đường dẫn đó tồn tại ở backend?
5. Nên phối hợp finding SAST nếu CodeQL/Semgrep báo nguy cơ injection ở code search như thế nào?

### 12.2. Một bảng triage có thể dùng

| Quan sát | Trạng thái kiểm thử nên ghi | Bằng chứng cần bổ sung |
|---|---|---|
`/api/items` trả 200 | Endpoint có phản hồi, chưa chắc mọi rule đã được kiểm chứng | Kiểm tra body, role, dữ liệu và phép thử cụ thể. |
`/api/orders` chuyển tới login | **NOT_COVERED** cho logic sau đăng nhập | Cấu hình phiên xác thực và account test. |
`/api/search` trả 403 | **Cần triage**, chưa xác nhận an toàn backend | WAF action/rule, request ID, log gateway/backend, mã nguồn. |
`/api/health` trả 429 | **Có nhiễu/quá giới hạn** | Tốc độ quét, quota/rate limit, thử lại có kiểm soát. |
`/api/nonexistent` trả HTML 200 | **Nghi có SPA fallback** | So sánh response body với `index.html` và log upstream. |

### 12.3. Thực hành mở rộng

Trên staging do nhóm quản lý, bổ sung một tài khoản test để ZAP truy cập được `/api/orders`. Ghi lại path công khai và upstream, theo dõi request ID qua các tầng, sau đó chạy lại quét và so sánh:

- Số endpoint nghiệp vụ truy cập thành công.
- Số phản hồi do WAF/gateway tạo ra.
- Số finding có bằng chứng request tới backend.
- Số finding được xác minh, cảnh báo sai hoặc vẫn thiếu dữ liệu.

Mục tiêu không phải tăng số alert bằng mọi giá, mà là **biết chính xác điều gì đã được kiểm tra**.

## 13. Những ngộ nhận thường gặp

**“DAST thấy 403 nghĩa là backend an toàn.”** Sai. Phản hồi có thể đến từ WAF, gateway hoặc service; một request bị chặn không chứng minh mọi đường tấn công bị ngăn và lỗi gốc đã sửa.

**“DAST báo 0 alert nghĩa là không có lỗ hổng.”** Sai. Cần xem auth, redirects, WAF, rate limit, endpoint coverage và độ bao phủ rule.

**“Có API gateway thì không cần kiểm tra quyền ở backend.”** Sai. Gateway thường kiểm tra danh tính/scope/route; quyền theo chủ sở hữu tài nguyên và quy tắc nghiệp vụ có thể chỉ được đánh giá chính xác ở service.

**“SAST phát hiện được mọi lỗi của reverse proxy và WAF.”** Sai. SAST chỉ nhìn thấy code/biểu diễn/config được đưa vào phạm vi và theo khả năng của rule. Chính sách runtime có thể nằm ngoài phạm vi đó.

**“Tắt WAF thì DAST sẽ chính xác hơn.”** Không thể suy luận chung. Thay đổi WAF làm thay đổi hệ thống được đánh giá. Muốn tách nguyên nhân gốc, cần môi trường kiểm thử phù hợp và lưu kết quả riêng cho từng đường đi.

**“HTTP 200 luôn chứng minh request đã chạm endpoint nghiệp vụ.”** Sai. Cache, gateway mock hoặc SPA fallback có thể tạo 200 mà không thực thi logic dự kiến.

## 14. Kết luận

**Reverse proxy** quản lý việc nhận/chuyển tiếp và biến đổi lưu lượng; **API gateway** quản lý điểm vào và chính sách API; **WAF** phân tích, giám sát và có thể chặn lưu lượng theo quy tắc bảo vệ. Các khả năng có thể chồng lấn hoặc được triển khai trong cùng một sản phẩm.

Khi đọc kết quả kiểm thử, luôn hỏi **“scanner đã đi qua những tầng nào, request có tới backend không, và ai tạo ra response?”**. Chỉ sau khi đối chiếu route, auth, WAF/rate-limit, cache và log mới nên gán finding cho thành phần liên quan. SAST với Semgrep/CodeQL giúp phát hiện nguy cơ trong mã nguồn; DAST với ZAP giúp kiểm tra hành vi ứng dụng tại điểm vào đang chạy. Kết hợp cả hai cùng kiểm thử phân quyền, quy tắc nghiệp vụ và cấu hình hạ tầng giúp kết luận có căn cứ, xử lý đúng nguyên nhân và xây dựng CI/CD đáng tin cậy.
