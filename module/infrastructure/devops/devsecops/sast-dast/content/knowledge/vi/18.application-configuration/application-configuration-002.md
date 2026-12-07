# Kiểm tra phương thức HTTP, nội dung mặc định và endpoint chẩn đoán

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **HTTP method**, phân biệt ngữ nghĩa an toàn (safe), tính lặp không đổi kết quả mong đợi (idempotent) và việc một method được server chấp nhận có thật sự tạo tác động hay không.
- Thiết kế ma trận kiểm thử theo **origin, đường dẫn, method, tài khoản/vai trò và môi trường** để phát hiện method mở ngoài hợp đồng hoặc quy tắc bảo vệ không nhất quán.
- Nhận diện **nội dung mặc định** như trang chào mừng của máy chủ, trang lỗi có thông tin nội bộ, ví dụ triển khai, giao diện tài liệu API và thư mục được liệt kê công khai.
- Phân loại endpoint **health, metrics, info, mappings, environment, logging, thread/heap dump** theo độ nhạy; hiểu vì sao một số endpoint chẩn đoán có thể công khai có chủ đích, còn một số cần bảo vệ nghiêm ngặt.
- Kiểm tra trên môi trường được phép bằng **OWASP ZAP**, HTTP client và review cấu hình; đối chiếu finding của **Semgrep/CodeQL** với hành vi ứng dụng đang chạy.
- Triage cảnh báo đúng bằng chứng, khắc phục bằng cấu hình/cơ chế cấp quyền phù hợp và tạo kiểm thử hồi quy trong CI/CD.

## 1. Bối cảnh: cấu hình ứng dụng cũng thuộc bề mặt tấn công

Trong module **DEVSECOPS_SAST_DAST**, phân tích mã nguồn **SAST** có thể phát hiện một controller, route, cấu hình framework hay lời gọi nhạy cảm. **DAST** kiểm tra ứng dụng đang chạy để biết cấu hình thực sự có hiệu lực trên một host, phiên bản triển khai và danh tính cụ thể hay không. Cấu hình sai có thể làm lộ những khả năng mà code ứng dụng không chủ đích cung cấp:

- Một endpoint chỉ nên hỗ trợ GET nhưng proxy/framework vẫn nhận các method khác.
- Một trang chào mừng mặc định, tệp ví dụ hoặc trang lỗi cho biết tên phần mềm, đường dẫn nội bộ, cấu hình hoặc thông tin phiên bản.
- Endpoint chẩn đoán để hỗ trợ vận hành bị mở cho người dùng ngoài phạm vi dự kiến.
- Một API bảo vệ GET nhưng thiếu kiểm tra quyền ở POST, PUT hoặc DELETE.
- Gateway, reverse proxy, service mesh và backend có **những quy tắc method/path khác nhau**.

Ví dụ minh họa:

~~~text
Internet / Test client
         |
         v
 CDN / WAF / API Gateway
         |
         v
 Reverse proxy / Ingress
         |
         v
 Spring Boot application
         |
         +--> /api/reports
         +--> /public/
         +--> /actuator/health
         +--> /actuator/env
         +--> /internal/debug
~~~

Mỗi tầng có thể định tuyến hoặc từ chối request theo cách khác nhau. Vì vậy một HTTP status 200, 403, 404 hoặc 405 **đơn lẻ** chưa cho biết mọi lớp bảo vệ đã đúng; cần biết **lớp nào** tạo response và chức năng nào thực sự được thực thi.

**Nguyên tắc:** Cấu hình an toàn phải được kiểm tra theo **quyền truy cập, tính cần thiết, mức nhạy cảm và bối cảnh triển khai**, chứ không chỉ so mọi response với một danh sách mã trạng thái cố định.

### 1.1. SAST và DAST hỗ trợ nhau thế nào?

| Kỹ thuật | Bằng chứng điển hình | Giới hạn cần nhớ |
|---|---|---|
| Semgrep/CodeQL hoặc review mã | Route, annotation, filter, property, lời gọi chẩn đoán, đường xử lý lỗi | Không tự biết cấu hình gateway/biến môi trường của bản đang chạy |
| ZAP/HTTP client (DAST) | Request thực, status, header, body, redirect, cookie, role | Không luôn nhìn thấy code đã chặn hay dữ liệu bị lọc ở tầng nào |
| Integration test | Phương thức được/không được thực hiện; fixture có bị thay đổi không | Cần setup mô phỏng hoặc môi trường đủ giống deployment |
| Review triển khai | Ingress, management port, proxy, allowlist mạng, secrets | Tài liệu/config có thể khác trạng thái runtime |
| Log/telemetry được phép | Route được match, filter áp dụng, actor và thời điểm | Cần bảo vệ secret và không dựa vào log không đầy đủ |

Không được suy rằng “SAST không tìm thấy” đồng nghĩa không có lộ endpoint, hay “DAST nhận 404” đồng nghĩa không tồn tại route trong mọi môi trường. Mỗi kết luận phải gắn với phạm vi và bằng chứng cụ thể.

## 2. Hiểu đúng các phương thức HTTP

### 2.1. Bảng ngữ nghĩa và ảnh hưởng kiểm thử

| Method | Mục đích thường gặp | Safe theo ngữ nghĩa HTTP? | Idempotent theo ngữ nghĩa HTTP? | Lưu ý khi thử |
|---|---|---|---|---|
| GET | Lấy biểu diễn tài nguyên | Có | Có | Chỉ thử nếu endpoint thực sự đọc dữ liệu, không tạo tác động |
| HEAD | Tương tự GET nhưng không có nội dung response | Có | Có | Header/status có thể khác vì triển khai; không mặc định có body |
| OPTIONS | Hỏi lựa chọn giao tiếp của target | Có | Có | Cần phân biệt Allow với CORS preflight |
| TRACE | Phản chiếu request theo cơ chế protocol nếu được hỗ trợ | Có về ngữ nghĩa | Có | Thường bị tắt; không chủ động gửi trên hạ tầng ngoài phép thử |
| PUT | Tạo hoặc thay thế trạng thái đích theo contract | Không | Có | Có thể ghi dữ liệu; cần fixture và quyền rõ |
| DELETE | Yêu cầu xóa tài nguyên | Không | Có | Idempotent không có nghĩa không gây hậu quả |
| POST | Xử lý dữ liệu theo nghiệp vụ | Không | Không bảo đảm | Có thể tạo job, đơn hàng hoặc gửi thông báo |
| PATCH | Sửa một phần tài nguyên | Không | Không bảo đảm | Có thể được thiết kế idempotent, nhưng không mặc định |
| CONNECT | Thiết lập đường hầm tới đích được chỉ định | Không | Không | Không dùng để dò proxy công khai nếu chưa được cấp phép |

**Safe** nghĩa là client không yêu cầu làm thay đổi trạng thái theo mục đích định nghĩa của method; nó không bảo đảm một ứng dụng viết sai sẽ không gây tác dụng phụ. **Idempotent** nghĩa là hiệu ứng dự định của nhiều request giống nhau tương đương với một request; nó **không** nghĩa là không có tác động, không ghi log hay an toàn để tự retry vô hạn.

Ví dụ DELETE là idempotent theo ngữ nghĩa nhưng lần đầu có thể xóa bản ghi thật. Vì vậy không gửi các method ghi/xóa chỉ để “xem server có cho phép không”, trừ khi có phép thử được phê duyệt với dữ liệu giả.

### 2.2. Method được biết, được cho phép và được phân quyền là ba việc khác nhau

Phân biệt:

1. HTTP stack **hiểu tên method** và phân tích request.
2. Router/gateway **có mapping cho method + path**.
3. Security layer **cho principal hiện tại gọi method đó**.
4. Handler/service **thực sự hoàn thành action** theo policy.

~~~mermaid
flowchart TD
    A[Request: origin + method + path] --> B{Giao thức/HTTP parser chấp nhận?}
    B -->|Không| Z1[Từ chối cú pháp]
    B -->|Có| C{Gateway và router có mapping?}
    C -->|Không| Z2[404 / 405 / 501 tùy tình huống]
    C -->|Có| D{Xác thực và phân quyền?}
    D -->|Không| Z3[401 / 403 / redirect / policy-specific]
    D -->|Có| E[Handler và nghiệp vụ]
    E --> F[Response và tác dụng thực]
~~~

Một response **405 Method Not Allowed** thường có nghĩa method được hiểu nhưng không được hỗ trợ trên tài nguyên đích; theo HTTP, response 405 cần có header **Allow** liệt kê các phương thức hiện được hỗ trợ. Tuy nhiên, danh sách Allow có thể phản ánh lớp trả response chứ chưa chứng minh tất cả các phương thức đó truy cập được với mọi user.

**501 Not Implemented** thường dành cho method mà server không nhận biết hoặc chưa hỗ trợ ở mức server; **404** có thể chỉ là không tìm được route, hoặc là cách application che tài nguyên. Proxy/WAF có thể trả lỗi khác trước khi tới backend.

### 2.3. HEAD có thể được triển khai tự động

Một số framework hỗ trợ HEAD dựa trên route GET, nên việc HEAD trả 200 trong khi code chỉ khai báo GET **không nhất thiết là lỗi**. Kiểm thử phải so:

- HEAD có trả status/headers phù hợp với cùng tài nguyên không?
- HEAD có vô tình chạy hành động không an toàn hoặc lộ thông tin đặc biệt không?
- Header thông tin riêng có bị trả cho anonymous không?
- Response body có được loại bỏ theo ngữ nghĩa HEAD không?

Không dùng HEAD thành “bằng chứng vượt quyền” chỉ vì response có Content-Length. Việc lộ sự tồn tại hoặc kích thước tài nguyên có thể là vấn đề riêng tùy threat model, nhưng phải xác định dữ liệu nào bị tiết lộ và chính sách cần bảo vệ.

### 2.4. OPTIONS và CORS preflight là các khái niệm khác nhau

Một request OPTIONS bình thường:

~~~http
OPTIONS /api/reports HTTP/1.1
Host: app-staging.example.test
~~~

Có thể nhận:

~~~http
HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS
~~~

Một **CORS preflight** từ browser bổ sung các header:

~~~http
OPTIONS /api/reports HTTP/1.1
Host: app-staging.example.test
Origin: https://portal-staging.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Các header **Access-Control-Allow-Methods**, **Access-Control-Allow-Origin** liên quan chính sách CORS của browser; chúng **không chứng minh API đã cấp quyền nghiệp vụ** cho POST. CORS không thay cho authentication/authorization, và client không phải browser không bị cơ chế CORS của trình duyệt giới hạn theo cùng cách.

Ngay cả khi preflight chấp nhận POST, request POST thực vẫn phải kiểm tra quyền, CSRF (khi phù hợp) và nghiệp vụ. Ngược lại, preflight bị từ chối không chứng minh backend an toàn với các client khác.

## 3. Xây ma trận kiểm thử method theo route và vai trò

### 3.1. Chuẩn bị hợp đồng thử nghiệm

Giả sử staging có:

~~~text
GET    /public/catalog          -> public
GET    /api/me                  -> MEMBER/ADMIN đã xác thực
GET    /api/reports/{id}        -> owner hoặc quyền được chia sẻ
POST   /api/reports             -> MEMBER có quyền tạo
PATCH  /api/reports/{id}        -> owner, trạng thái cho phép
DELETE /api/reports/{id}        -> chỉ vai trò có quyền xóa
GET    /actuator/health         -> công khai tối thiểu theo policy
GET    /actuator/env            -> management private, không internet public
~~~

Với mỗi route phải ghi origin, phương thức chính thức, actor/role, tenant, dữ liệu test, phiên bản deploy và kỳ vọng. Nếu GET có thể gây tác dụng phụ do code viết sai, cần chuyển sang phép thử chuyên biệt đã được phê duyệt thay vì mặc định GET luôn không tác động.

### 3.2. Ma trận kiểm tra minh họa

| Ca | Method + path | Principal | Mục tiêu | Kỳ vọng |
|---|---|---|---|---|
| M1 | GET /public/catalog | ANON | Chức năng public | 200 đúng schema, không có dữ liệu riêng |
| M2 | HEAD /public/catalog | ANON | Hành vi HEAD | Status/header phù hợp, không trả body |
| M3 | OPTIONS /api/reports | ANON | Mapping/CORS | Phản hồi theo policy; không suy ra quyền POST |
| M4 | GET /api/me | ANON | Authentication | Từ chối hoặc redirect login theo contract |
| M5 | GET /api/me | MEMBER_A | Đối chứng | Trả đúng principal A |
| M6 | GET /api/reports/RPT-A | MEMBER_B | BOLA | Không trả báo cáo riêng của A |
| M7 | POST /api/reports | MEMBER_A | Action ghi | Chỉ trong integration fixture |
| M8 | PATCH /api/reports/RPT-A | MEMBER_B | Quyền sửa | Không sửa báo cáo A |
| M9 | DELETE /api/reports/RPT-A | MEMBER_A | Chức năng nhạy cảm | Không gửi trực tiếp nếu thiếu phép thử/rollback |
| M10 | GET /actuator/health | ANON | Chính sách health | Chỉ trả thông tin tối thiểu được công bố |
| M11 | GET /actuator/env | ANON | Bảo vệ thông tin nhạy cảm | Không tiết lộ nội dung configuration |

**Một ca “không chạy” khác một ca “PASS”.** Nếu endpoint DELETE chưa được cấp quyền kiểm thử, ghi BLOCKED_SCOPE hoặc NOT_RUN, không thực hiện request rồi coi kết quả là đã có bằng chứng.

### 3.3. HTTP Method Override và sự nhất quán

Một số ứng dụng cho phép **ghi đè HTTP method** thông qua middleware, form parameter hoặc header như X-HTTP-Method-Override, thường phục vụ client cũ. Nếu tính năng được bật, route/security filter ở các tầng có thể thấy **method gốc** hoặc **method sau biến đổi** khác nhau.

Ví dụ chỉ để phân tích:

~~~text
Gateway nhìn thấy: POST /api/reports/RPT-A
Middleware đổi method: PATCH /api/reports/RPT-A
Service thực hiện: cập nhật báo cáo
~~~

Đó là nguồn rủi ro nếu gateway chỉ chặn PATCH nhưng cho POST đi qua, và backend tin middleware để biến POST thành PATCH. Tuy nhiên không phải mọi framework bật override, không phải mọi header có tên giống nhau đều có tác dụng. Cần xem code/config rồi dùng **integration fixture riêng** để xác minh, không gửi request thay đổi trạng thái vào dữ liệu thật.

Nguyên tắc khắc phục là xác định một **điểm chuẩn hóa method đáng tin** và áp quyền nhất quán trước action; nếu không cần override, tắt tính năng. Không chỉ chặn một method ở CDN rồi mặc định backend không thể thực hiện action đó qua bất kỳ đường nào khác.

### 3.4. Cách đọc status khi quét nhiều method

| Quan sát | Có thể có nghĩa | Cần xác minh |
|---|---|---|
| 200 sau GET | Dữ liệu hợp lệ, SPA shell hoặc login HTML | Body, Content-Type, redirect, session |
| 204 sau OPTIONS | Framework trả khả năng giao tiếp/CORS | Allow và chính sách backend riêng |
| 301/302/307/308 | Redirect canonical path, login hoặc gateway | Host, Location, method chuyển hướng |
| 401 | Không có credential hợp lệ | Kiểm tra đúng role và nguồn phản hồi |
| 403 | Thiếu quyền, CSRF, WAF hoặc policy khác | Xác định tầng chặn và kiểm soát nghiệp vụ |
| 404 | Không có route, route chưa deploy hoặc che tài nguyên | Đối chứng đúng host/version |
| 405 | Method không hỗ trợ tại resource | Header Allow và route được áp dụng |
| 415 | Content-Type không hỗ trợ | Không tự kết luận method bị cấm |
| 429 | Rate limit | Giảm tốc, tôn trọng Retry-After |
| 500/502/503/504 | Backend/ingress gặp lỗi | Điều tra an toàn; không tự coi là lỗ hổng |

Một **403 do CSRF** trên POST có thể xuất hiện trước cả khi kiểm tra role của action. Không tắt CSRF để “test vượt qua” nếu chưa có môi trường và cách thử phù hợp. Một **200** sau redirect login cũng không chứng minh route private được gọi thành công.

## 4. Quy trình kiểm tra phương thức HTTP có kiểm soát

### Bước 1 — Lập inventory từ source/spec và runtime

Đối chiếu controller, OpenAPI, gateway/ingress, proxy config và đường đi UI, nhưng chỉ trong phạm vi tài liệu/file được tổ chức cho phép. Với mỗi entry ghi **method + route template + host + actor + tác dụng + bản triển khai**. Không chỉ dựa vào một liên kết từ frontend.

### Bước 2 — Chốt danh sách được phép gửi

Ưu tiên các request **đọc/chẩn đoán nhẹ** đã được cấp phép. Với PUT/POST/PATCH/DELETE, thiết kế test riêng trên fixture để không tạo/sửa/xóa dữ liệu thật. TRACE, CONNECT và các method lạ chỉ nên kiểm tra ở lab/kiểm thử được phê duyệt rõ.

### Bước 3 — Chuẩn hóa client và danh tính

Phân biệt ANON và account test, kiểm tra Cookie, Authorization, SSO và proxy header. Một browser còn cookie ADMIN không phù hợp để thử yêu cầu anonymous. Chỉ lưu trace đã che secret.

### Bước 4 — Gửi phép thử ít tác động

Ví dụ với curl trên **host staging thuộc phạm vi được phê duyệt**:

~~~bash
# Chỉ đọc nội dung công khai; không tự theo redirect.
curl --silent --show-error --include --max-time 10 \
  "https://app-staging.example.test/public/catalog"

# Kiểm tra HEAD; không cần lấy body.
curl --silent --show-error --head --max-time 10 \
  "https://app-staging.example.test/public/catalog"

# OPTIONS cho route test; đọc status/header.
curl --silent --show-error --include --request OPTIONS --max-time 10 \
  "https://app-staging.example.test/api/reports"
~~~

Trước khi dùng lệnh, bảo đảm curl không bị cấu hình cục bộ hoặc proxy tự gắn credential, và host là endpoint test hợp lệ. Không suy kết quả chung cho production từ một request ở staging. Một phép đo đơn lẻ cũng không đủ kết luận khả năng chịu tải.

### Bước 5 — Xác minh tác động/nguồn phản hồi

Với GET/HEAD, kiểm tra nội dung có đúng contract hay bị cache/redirect. Với method ghi, kiểm tra fixture trước/sau, account thực tế và log được phép; một status 202 không bảo đảm tác vụ chưa chạy. Nếu request bị timeout sau khi gửi, không tự retry thao tác có tác dụng phụ.

### Bước 6 — Phân loại và ghi lại giới hạn

Ghi PASS, FAIL, BLOCKED_SCOPE, BLOCKED_AUTH, INCONCLUSIVE hoặc NOT_RUN. Cần có policy ban đầu, request/response được làm sạch, nơi đã phát status, bản deploy và điều chưa biết. Những ca chưa gửi do giới hạn phạm vi không được coi là an toàn.

## 5. Nội dung mặc định: điều gì thực sự tạo rủi ro?

**Nội dung mặc định** là những trang, thông báo, tài nguyên hoặc tính năng được máy chủ, framework, template hoặc quy trình triển khai tạo ra mà không phải lúc nào nhóm phát triển cũng chủ ý công bố.

Các ví dụ:

- Trang “Welcome to ...” của reverse proxy/web server.
- Landing page khởi tạo của framework hoặc service chưa được cấu hình.
- Trang lỗi debug hiển thị exception, tên class, stack trace, đường dẫn và tên host nội bộ.
- Ví dụ/demo chưa xóa, đường dẫn setup/install hoặc tài liệu hướng dẫn vận hành được publish.
- Tài liệu OpenAPI và trang Swagger UI được công khai ngoài chính sách.
- Danh sách tệp tự động tại một thư mục web nếu cấu hình directory listing không phù hợp.
- Build metadata, tên phiên bản và các header tiết lộ chi tiết triển khai vượt nhu cầu.
- Một trang mặc định phản hồi 200 cho mọi route do SPA fallback, dễ gây nhầm khi DAST tìm URL.

**Sự tồn tại của trang mặc định không tự động là lỗ hổng nghiêm trọng.** Ví dụ một trang công khai chỉ ghi “dịch vụ đang hoạt động” có thể vô hại. Mức độ rủi ro phụ thuộc vào **thông tin tiết lộ, khả năng truy cập, vai trò của trang, cấu hình liên quan và cách dữ liệu đó hỗ trợ hoặc tạo hành động trái phép**.

### 5.1. Phân loại nội dung mặc định theo tác động

| Nội dung | Có thể hợp lệ? | Rủi ro cần xác minh | Hướng xử lý |
|---|---|---|---|
| Trang chào mừng chung | Có, nếu chủ đích | Dấu hiệu chưa cấu hình site hoặc thông tin phần mềm | Thay trang mặc định, hạn chế nội dung tiết lộ |
| Trang 404 chung | Có | Stack trace/path/hostname trong body | Trả lỗi tối thiểu, log nội bộ riêng |
| Swagger UI/OpenAPI | Có, khi policy cho phép | Lộ endpoint/metadata, đôi khi thông tin riêng | Xác thực hoặc chỉ đưa vào môi trường cho phép |
| Trang tài liệu API công khai | Có, với API public | Nhầm tài liệu vận hành/internal với public docs | Tách tài liệu theo đối tượng |
| Trang setup/demo | Thường không cần trên production | Bề mặt không sử dụng và thông tin ví dụ | Gỡ bỏ, vô hiệu hóa, không triển khai kèm |
| Directory listing | Hiếm khi cần | Liệt kê file không chủ đích | Tắt autoindex hoặc giới hạn thư mục |
| Thông tin phiên bản/header | Có trường hợp cần | Hỗ trợ fingerprint hoặc lộ thành phần cũ | Giảm metadata thừa, quản lý bản vá |
| Nội dung backup/tệp cấu hình | Không nên public | Có thể chứa secret, credential hoặc dữ liệu riêng | Không đặt trong web root, chặn ở nguồn và rotation secret nếu lộ |

Đối với **tệp cấu hình, backup hoặc dump nghi chứa dữ liệu thật**, không tự tải toàn bộ nội dung để chứng minh. Nếu chủ hệ thống xác nhận đường dẫn thuộc phạm vi, có thể dùng response metadata hoặc fixture riêng để kiểm tra mà không thu thập secret. Khi thấy nội dung nhạy cảm thực, dừng tiếp xúc, hạn chế lưu trữ và áp quy trình ứng phó của tổ chức.

### 5.2. Phân biệt trang lỗi “rò rỉ” với thông tin hữu ích

Ví dụ **không phù hợp** nếu response công khai vô tình lộ chi tiết nội bộ:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/plain

java.lang.IllegalStateException: Failed to read settings
at com.example.internal.ReportService.load(ReportService.java:87)
config.path=/srv/app/private/config.yaml
db.host=db-internal.staging.local
~~~

Response minh họa này không chứa secret thật, nhưng cho thấy các loại thông tin **không nên trả cho client ngoài**: tên class, đường dẫn filesystem, hostname nội bộ, cấu hình runtime.

Một response nên ít tiết lộ hơn:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{"error":"internal_error","requestId":"REQ-EXAMPLE-001"}
~~~

Server vẫn có thể ghi **log có kiểm soát quyền truy cập** để hỗ trợ điều tra; requestId cho phép ghép log với phản hồi mà không phải gửi stack trace cho mọi client. Log nội bộ cũng cần che token, mật khẩu và dữ liệu cá nhân.

Không nên tạo ra các lỗi nghiêm trọng hay thao tác ghi/xóa chỉ để buộc server xuất stack trace. Ưu tiên **đọc log test, unit test error handler, hoặc thử lỗi validation vô hại được phép**.

### 5.3. 200 từ SPA fallback không đồng nghĩa nội dung tồn tại

Giả sử:

~~~http
GET /some/unmapped/path HTTP/1.1
Host: app-staging.example.test
Accept: text/html
~~~

Nhận:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<!doctype html><html><div id="root"></div></html>
~~~

Đây có thể chỉ là **index.html của frontend SPA**, không phải endpoint xử lý /some/unmapped/path. Nếu DAST chỉ dựa trên status 200 để xây inventory, nó sẽ đánh dấu nhầm nhiều path là “tồn tại”.

Khi kiểm tra, so Content-Type, cấu trúc body, response của API thực, router behavior và gateway. Không mở finding “lộ đường dẫn nội bộ” chỉ vì một URL có status 200 nhưng nội dung là cùng trang shell.

### 5.4. Phiên bản công khai và severity

Một banner cho biết sản phẩm/server version có thể làm việc fingerprint thuận lợi hơn, nhưng **không tự chứng minh khả năng khai thác một CVE**. Cần chứng minh phiên bản thực, cấu hình, phạm vi phơi lộ và điều kiện lỗ hổng tương ứng nếu định gắn với rủi ro cụ thể. Không lấy một header giả định rồi suy server đang chạy một bản đã lỗi thời.

Với mọi finding, nên phân biệt:

- **Information disclosure:** dữ liệu/config nào thực sự được tiết lộ?
- **Security misconfiguration:** feature hoặc nội dung không cần thiết nào đang được bật?
- **Unauthorized action:** người ngoài có thay đổi cấu hình hoặc thực thi thao tác vận hành không?
- **Reliability concern:** trang lỗi hoặc method tạo ra vấn đề độ ổn định nhưng chưa chứng minh lỗi bảo mật?

## 6. Endpoint chẩn đoán: từ health tới cấu hình nhạy cảm

Endpoint chẩn đoán (diagnostic/management endpoint) hỗ trợ quan sát, giám sát, cấu hình vận hành hoặc điều tra lỗi. **Chúng không đồng mức nhạy cảm** và không thể đánh giá bằng chính sách “tất cả phải 404”.

Trong hệ sinh thái Spring Boot có thể gặp **Spring Boot Actuator**. Tên đường dẫn dưới đây là **ví dụ thường gặp**, phụ thuộc vào dependencies, endpoint enablement, web exposure, security, base path, management port, profile và phiên bản triển khai.

### 6.1. Các nhóm dữ liệu và rủi ro

| Endpoint loại ví dụ | Thông tin hoặc khả năng có thể cung cấp | Phân loại đề xuất cần xác nhận |
|---|---|---|
| /actuator/health | Trạng thái dịch vụ, health components | Public tối thiểu hoặc internal theo policy |
| /actuator/health/liveness | Trạng thái sống của ứng dụng | Có thể phục vụ probe nội bộ |
| /actuator/health/readiness | Khả năng phục vụ request | Thường dành cho orchestrator/monitoring |
| /actuator/info | Build/version/Git hoặc metadata do app công bố | Tùy nội dung; không mặc định công khai mọi trường |
| /actuator/metrics | Tên metric và số liệu hiệu năng/runtime | Thường giới hạn cho monitoring |
| /actuator/prometheus | Dữ liệu metric ở định dạng scrape | Bảo vệ theo mạng/identity của metrics system |
| /actuator/mappings | Mapping controller, handler và route | Có thể tiết lộ bề mặt API nội bộ |
| /actuator/env | Property và thông tin environment | Nhạy cảm, không public theo mặc định policy |
| /actuator/configprops | Giá trị/configuration properties | Nhạy cảm; có thể gồm thông tin vận hành |
| /actuator/beans | Bean và wiring metadata | Thường dành cho operator |
| /actuator/loggers | Trạng thái/cấu hình mức log, đôi khi cho phép thay đổi | Cần giới hạn đọc và đặc biệt là ghi |
| /actuator/threaddump | Thread state, stack trace | Có thể lộ chi tiết thực thi |
| /actuator/heapdump | Ảnh chụp bộ nhớ heap, dung lượng lớn | Rất nhạy cảm, có thể chứa dữ liệu và credential |
| /actuator/httpexchanges | Metadata lịch sử HTTP nếu được cấu hình | Có thể chứa thông tin request nhạy cảm |
| /actuator/shutdown | Yêu cầu dừng ứng dụng nếu được bật | Có tác động phá hoại, không thử trên hệ thống thật |

**Không phải endpoint nào cũng có sẵn hoặc được công bố bằng web.** Một số cần phụ thuộc, registry, điều kiện enablement hoặc expose riêng; mặc định của Spring Boot có thể khác theo phiên bản và cấu hình. Vì vậy không liệt kê bảng rồi khẳng định tất cả đang mở.

### 6.2. Health endpoint công khai có thể hợp lý

Một health endpoint chỉ trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"UP"}
~~~

có thể phù hợp nếu thiết kế cho monitoring từ bên ngoài và không tiết lộ chi tiết nhạy cảm.

Tuy nhiên, health response có thể đi sâu vào disk, database, queue, địa chỉ nội bộ, trạng thái backend hoặc thông tin tài nguyên. Khi cấu hình hiển thị chi tiết quá rộng, **một health endpoint vốn có chủ đích công khai** vẫn có thể lộ thông tin không cần thiết.

Chính sách nên tách:

1. **External health**: chỉ trạng thái tối thiểu mà hệ thống muốn công bố.
2. **Internal readiness/liveness**: chỉ cho hệ thống vận hành có quyền hoặc mạng tin cậy khi yêu cầu.
3. **Detailed diagnostics**: yêu cầu authentication/authorization và giới hạn mạng ở mức phù hợp.

Không mặc định một response health=DOWN chứng minh lỗ hổng bảo mật; có thể là vấn đề vận hành trong cửa sổ triển khai hoặc lỗi upstream. Cần xem mục tiêu kiểm tra.

### 6.3. Metrics và thông tin bản build

Metrics có thể tiết lộ tên service, đường dẫn API, nhãn tenant nếu được cấu hình sai, mã response, số lượng kết nối hoặc trạng thái hạ tầng. Endpoint info có thể tiết lộ Git commit, build version, tên module, deployment metadata.

Một số thông tin này được phép công khai theo thiết kế; phần còn lại nên chỉ để hệ thống quan sát và nhân sự được cấp quyền xem. Đối với metrics, còn cần kiểm soát **cardinality, label và nội dung nhạy cảm**, không chỉ authentication.

**Không dùng thông tin phiên bản làm bằng chứng đủ để khẳng định một lỗ hổng CVE đã có thể khai thác.** Độ nghiêm trọng cần dựa trên cấu hình thực, phơi lộ và khả năng ảnh hưởng.

### 6.4. Heap/thread dump: đọc cũng có thể gây rủi ro

Heap dump có thể rất lớn, tiêu tốn tài nguyên và chứa dữ liệu nhạy cảm trong bộ nhớ. Một request đến endpoint dump **không phải phép thử đọc vô hại theo nghĩa vận hành**, dù dùng GET. Thread dump cũng có thể cung cấp chi tiết stack và chi phí xử lý.

**Trong bài học này không gửi request lấy heap dump trên ứng dụng đang chạy.** Khi cần xác minh bảo vệ:

- Ưu tiên kiểm tra config, security chain, port binding và định tuyến.
- Dùng integration test hoặc endpoint mock trong môi trường cô lập.
- Nếu cần xác nhận runtime, phối hợp operator và chỉ lấy **bằng chứng từ chối/không công bố** theo cách được phê duyệt, không tải nội dung nhạy cảm.
- Không đưa dump vào report, log CI hoặc nơi chia sẻ chung.

Tương tự, không gọi endpoint shutdown, thay đổi loggers, bật cấu hình debug, hoặc thao tác quản trị có tác động chỉ để thử xem server có cho phép không.

### 6.5. Đọc “exposed” không đồng nghĩa “unprotected”

Phải phân biệt ít nhất bốn khái niệm:

~~~text
endpoint code tồn tại
       != endpoint được enable
       != endpoint được expose qua HTTP
       != endpoint truy cập được bởi mọi actor
~~~

Ví dụ /actuator/env có thể có dependency phù hợp nhưng không được expose qua web; hoặc được expose trong management port nội bộ và bảo vệ bằng policy. Cũng có thể gateway chặn bên ngoài nhưng service lắng nghe trên một địa chỉ có thể bị truy cập qua đường khác. Các câu hỏi cần đặt:

- Endpoint có được bật và đăng ký ở profile đang chạy không?
- Được expose qua HTTP, JMX hay transport khác?
- Management web base path và port là gì?
- Được bind vào interface nào, mạng nào có thể định tuyến tới?
- SecurityFilterChain/policy nào áp dụng?
- Với account ANON, monitoring account và application account, kết quả có khác nhau không?
- Reverse proxy có rewrite hoặc làm lộ endpoint vô tình không?

Một response 404 **có thể** là cấu hình không expose endpoint, cũng có thể do sai path/port/ingress, hoặc security policy cố ý che tài nguyên. Đừng kết luận toàn bộ hệ thống an toàn từ một 404 ngoài gateway.

## 7. Kiểm thử endpoint chẩn đoán theo quyền và mức tác động

### 7.1. Ma trận phân quyền đề xuất

| Ca | Nhóm chức năng | Principal | Kỳ vọng |
|---|---|---|---|
| D1 | Public health tối thiểu | ANON | Chỉ nội dung cho phép theo policy |
| D2 | Health details | ANON | Không lộ dependency/config nếu private |
| D3 | Health details | MONITOR_TEST | Truy cập đúng mức nếu được cấp quyền |
| D4 | Metrics | ANON | Không lộ số liệu private theo policy |
| D5 | Metrics | MONITOR_TEST | Trả dữ liệu test được phép |
| D6 | Info/build metadata | ANON | Chỉ trường đã công bố |
| D7 | Mappings/beans/env/configprops | ANON | Không tiết lộ chi tiết nhạy cảm |
| D8 | Loggers có khả năng ghi | ANON | Không được thay đổi cấu hình |
| D9 | Heapdump/threaddump | ANON | Xác minh guard qua config/test cô lập, không tải dump thật |
| D10 | Shutdown/management write | Không thực hiện trên service thật | Kiểm tra bằng source/config/mock, không gây tác động |

Không dùng một tài khoản ADMIN ứng dụng làm đại diện cho quyền operator: **quyền quản trị nghiệp vụ và quyền quản trị hạ tầng là hai phạm vi khác nhau**. Principle of least privilege đề xuất account MONITOR_TEST chỉ có quyền xem metric đã phê duyệt, không có quyền thay đổi log level hay dừng ứng dụng.

### 7.2. Khi nào một phản hồi là finding?

Để mở finding “diagnostic information exposure”, nên có:

1. Endpoint thuộc hệ thống và bản triển khai được kiểm tra.
2. Chính sách yêu cầu dữ liệu/khả năng này **không công khai** với principal đã dùng.
3. Response thực sự tiết lộ **thông tin không được phép** hoặc cho phép thay đổi trạng thái, không chỉ status 200 của SPA shell.
4. Đã loại trừ credential ẩn, gateway cache, màn hình đăng nhập sau redirect hoặc fixture công khai.
5. Có request/response đã **che thông tin nhạy cảm**, cấu hình/owner và giới hạn điều tra.

Một endpoint /health trả {"status":"UP"} cho ANON có thể là PASS, trong khi cùng endpoint trả chi tiết biến môi trường hoặc thông tin database có thể thành finding. Ngược lại, việc /actuator/env trả 401 cho ANON không chứng minh mọi endpoint khác cũng được bảo vệ.

### 7.3. Kiểm chứng “không lộ” thay vì “phải trả 404”

Ứng dụng có thể dùng 401, 403 hoặc 404 cho endpoint nhạy cảm, tùy thiết kế. Cũng có thể không expose endpoint trên cổng ứng dụng chính. **Trọng tâm là kết quả truy cập không trái policy**, không ép tất cả đường dẫn phải cho cùng một mã lỗi.

Với một endpoint có quyền, chạy thêm ca dương bằng MONITOR_TEST (trên môi trường thử và theo quyền đã cấp) để biết chức năng thực sự được triển khai. Nếu cả ANON lẫn MONITOR_TEST đều gặp 404, cần xem deployment/path, không kết luận chức năng đã có authz đúng.

## 8. Phòng vệ cấu hình: giảm bề mặt và dùng nguyên tắc quyền tối thiểu

### 8.1. Danh sách hành động ưu tiên

1. **Gỡ hoặc tắt tính năng không cần thiết** ở bản production: demo, cài đặt ban đầu, debug mode, endpoint thử nghiệm, tài liệu vận hành nội bộ.
2. **Chỉ expose management endpoint cần dùng.** Không bật wildcard toàn bộ management endpoints chỉ để thuận tiện vận hành.
3. **Phân tách mạng và danh tính:** health public tối thiểu nếu cần; metrics/detail dành cho monitoring; operation thay đổi cấu hình chỉ cho operator phù hợp.
4. **Tối thiểu hóa response:** hạn chế stack trace, secret, path, hostname, Git metadata và thông tin cấu hình không được phép công bố.
5. **Default deny:** phương thức, route, tài nguyên và action chưa được phê duyệt phải bị từ chối theo chính sách.
6. **Bảo vệ ở nhiều tầng phù hợp:** proxy/ingress, Spring Security, service và quy tắc mạng. Đừng phụ thuộc một nguồn cấu hình không nhất quán.
7. **Review theo profile:** staging/dev/prod có thể bật tính năng khác nhau, phải đảm bảo artifact và config production không lộ ngoài ý muốn.
8. **Kiểm tra lại sau deploy:** xác minh actual method + origin + identity tại gateway và backend, không chỉ đọc configuration file.

### 8.2. Ví dụ Spring Boot Actuator exposure có kiểm soát

Một mẫu application YAML minh họa:

~~~yaml
# Chỉ là ví dụ cấu hình; xác nhận Spring Boot version và profile thật.
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
~~~

Mục tiêu của cấu hình là giới hạn endpoint Actuator được **expose qua web** và ẩn các health detail không cần công bố. Tuy nhiên:

- **Expose chỉ xác định sự hiện diện qua web**, không thay cho authentication, authorization hay segmentation mạng.
- /actuator/info vẫn cần review thông tin build/commit được đưa vào response. Có thể bỏ info khỏi danh sách nếu không cần.
- Endpoint custom, base path, management port và profile có thể làm bề mặt khác ví dụ.
- Các cấu hình ở môi trường thật có thể bị override bởi biến môi trường, lệnh khởi chạy, Helm chart hoặc config service.
- Không dùng ví dụ trên để khẳng định các phiên bản Spring Boot đều có cùng mặc định enablement/exposure.

**Đối chiếu source và runtime là bước bắt buộc.** Một dòng cấu hình không chứng minh file đó thực sự được dùng trong deploy.

### 8.3. Tách quyền xem health với management details

Một cấu hình route-based minh họa cho môi trường Spring Security có resource server:

~~~java
import static org.springframework.security.config.Customizer.withDefaults;
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;

@Bean
@Order(1)
SecurityFilterChain managementSecurity(HttpSecurity http) throws Exception {
    http.securityMatcher(EndpointRequest.toAnyEndpoint())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(EndpointRequest.to("health")).permitAll()
            .anyRequest().hasAuthority("SCOPE_ops.read"))
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(withDefaults()));
    return http.build();
}
~~~

Đây là **đoạn minh họa phương pháp**, không phải file Java độc lập hoặc cấu hình hoàn chỉnh cho mọi deployment. Cần cấu hình JWT verifier, authority mapping, dependencies, profile, base path, management port và SecurityFilterChain cho **các route ứng dụng khác**. Nếu management web chạy trên cổng/application context khác, cần xác nhận chính sách security của context đó được áp dụng thực sự.

Một quyền đọc như SCOPE_ops.read **không nên tự cấp quyền đổi loggers hoặc shutdown**. Nếu expose thêm endpoint quản trị có hành động ghi, phải tạo policy phân quyền action/method cụ thể và ưu tiên không expose ra public network.

### 8.4. Bảo vệ riêng các API nghiệp vụ theo method

Ví dụ một SecurityFilterChain cho API:

~~~java
import static org.springframework.security.config.Customizer.withDefaults;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/public/**").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .requestMatchers(HttpMethod.GET, "/api/**").authenticated()
            .requestMatchers(HttpMethod.HEAD, "/api/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(withDefaults()));
    return http.build();
}
~~~

Đoạn này **cố ý denyAll các method ghi** để minh họa default-deny; trong sản phẩm, POST/PATCH/PUT/DELETE cần rule và policy nghiệp vụ **được phê duyệt riêng**, không bỏ hẳn các chức năng hợp lệ.

Quy tắc:

- Matcher cụ thể nên đứng trước matcher tổng quát.
- Tách **quyền thực hiện method** với **quyền trên object**. Một GET /api/reports/{id} được xác thực vẫn cần kiểm tra owner/tenant.
- Với API dùng session cookie, CSRF cần được cấu hình theo threat model. Không tự tắt CSRF để test POST.
- Kiểm tra nhiều filter chain, context path và gateway rewrite; snippet không tự xác định các trường hợp đó.
- Default-deny phải được đưa vào test để tránh chặn nhầm các ca hợp lệ, không chỉ có ca âm.

### 8.5. Quyền mạng bổ sung, không phải thay thế

Với endpoint dành cho monitoring/ops:

| Biện pháp | Giá trị | Giới hạn |
|---|---|---|
| Bind vào interface nội bộ | Giảm khả năng được định tuyến từ internet | Có thể thay đổi theo container/ingress |
| Cổng management riêng | Tách lưu lượng vận hành | Không tự bảo đảm cổng đó được firewall |
| Firewall/network policy | Chỉ cho subnet hoặc service cần dùng | Cần review đường truy cập gián tiếp |
| Authentication/mTLS | Xác minh client/operator | Vẫn cần authorization và quản lý chứng chỉ |
| Allowlist endpoint và method | Giảm bề mặt tính năng | Không thay thế policy dựa trên role |
| Response sanitization | Tránh lộ secret/stack trace | Phải được test với code thực |
| Monitoring/audit | Phát hiện truy cập bất thường | Không thay thế việc chặn truy cập |

**Một endpoint nằm trên cổng nội bộ không mặc định an toàn.** Nếu proxy định tuyến nhầm hoặc mạng nội bộ có nhiều actor, vẫn cần xem authentication và privilege phù hợp.

## 9. OWASP ZAP: kiểm tra mà không biến thành phép quét phá hoại

### 9.1. Vai trò của ZAP trong bài học

OWASP ZAP có thể ghi HTTP History, quan sát header, status, body, redirect, cookie và chạy passive scan trên traffic đã thu. Đây là công cụ hữu ích để:

- Kiểm tra URL public có trả nội dung mặc định ngoài ý muốn.
- So sánh response dưới ANON và tài khoản test được cấp quyền.
- Kiểm tra OPTIONS và các header trả về trên route được phê duyệt.
- Nhận diện metadata hoặc thông tin nội bộ trong body/trang lỗi.
- Theo dõi một route đổi status ở các tầng gateway/security/backend.

Tuy nhiên, **ZAP không tự hiểu toàn bộ policy** rằng endpoint health nào cần public hay mỗi HTTP method nào có được phép thực hiện. Scanner cũng không tự biết một path thuộc framework Actuator hay thuộc app khác trên gateway.

### 9.2. Tách passive discovery và active probing

**Passive scan:** phân tích các response đã nhận, thường phù hợp để xem header, cookie flags và thông tin tiết lộ. Bản thân passive analysis không gửi payload mới, nhưng browser/spider tạo traffic cho nó vẫn tạo request thật.

**Active scan:** có thể thử nhiều biến thể method, parameter và payload; vì vậy không bật mặc định trên endpoint quản trị, tác vụ ghi, cấu hình logging, shutdown, heap dump hoặc service production khi chưa có phép thử chuyên biệt. Scan có thể chạm cả route không xuất hiện ở UI.

Thiết lập trước:

1. Context **chỉ chứa origin/path đúng phạm vi** và exclude host bên thứ ba.
2. Đối chiếu OpenAPI và inventory để biết phương thức của từng route.
3. Thử GET/HEAD/OPTIONS nhẹ trên endpoint đã phân loại an toàn.
4. Tách ANON, MONITOR_TEST, ADMIN_TEST và session riêng.
5. Chạy active scan hạn chế cho phần API đã được phê duyệt, với rule/scan policy thích hợp.
6. Đặt rate/concurrency thấp, timeout hợp lý và ngân sách request.
7. Dừng khi 429, 5xx kéo dài, mất phiên hoặc owner yêu cầu.
8. Lưu request/response đã che secret, không lưu dump/config nhạy cảm vào artifact.

**Không có một cấu hình ZAP duy nhất** đảm bảo mọi HTTP client, spider, active scan và proxy đều có cùng giới hạn. Kiểm tra phiên bản ZAP/add-on và lưu lượng thực tế trước khi dựa vào giá trị cấu hình.

### 9.3. Kiểm tra CORS trong ZAP mà không suy quá mức

Một phản hồi CORS permissive có thể đáng rà soát:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal-staging.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, OPTIONS
~~~

Trước khi kết luận:

- Origin đó có nằm trong allowlist được chủ dịch vụ phê duyệt không?
- Browser thực sự cho phép gửi cookie hoặc credential theo chính sách không?
- Response dữ liệu private có được phép chia sẻ cross-origin không?
- Backend có kiểm tra authorization và CSRF độc lập với CORS không?

Một header **Access-Control-Allow-Methods: POST** không cấp quyền cho MEMBER dùng POST. CORS là một lớp của chính sách browser, không phải quyền nghiệp vụ.

### 9.4. Chỉ kiểm tra management endpoint theo độ rủi ro

Với health public tối thiểu, có thể dùng GET để đọc status/headers theo policy. Với env, mappings, heapdump hoặc shutdown, **không dùng crawler tải nội dung nhằm xác nhận “có lộ không”** khi chưa có quyền và kế hoạch xử lý dữ liệu nhạy cảm.

Thay vào đó:

- Xem source/config trong phạm vi dự án được phép.
- Dùng integration test xác minh ANON bị chặn, MONITOR_TEST có quyền phù hợp.
- Dùng fixture/mocked diagnostic endpoints nếu cần xem response.
- Phối hợp operator để xác minh routing/network/permission.
- Khi có dấu hiệu lộ secret, dừng và báo theo quy trình ứng phó; không chụp lại giá trị secret trong finding.

## 10. Semgrep, CodeQL và review cấu hình

### 10.1. SAST tìm vấn đề nào?

| Nguồn mã/cấu hình | Câu hỏi review |
|---|---|
| Spring @RequestMapping/@GetMapping/... | Route + method có đúng hợp đồng? |
| SecurityFilterChain / matchers | Rule áp theo method/path/role hay mở quá rộng? |
| WebMvc/HTTP method override config | Có dùng phương thức override không cần thiết? |
| Actuator exposure properties | Endpoint nào được enable/expose theo profile? |
| Controller lỗi / exception handler | Có trả stack trace và metadata nội bộ cho client không? |
| API documentation configuration | Swagger/OpenAPI có đang public theo policy không? |
| Static resources / web server config | Có autoindex, demo, template hoặc default page không? |
| Management security/network config | Có tách quyền operator, network và method nhạy cảm không? |

**Semgrep** có thể tìm pattern AST/cấu hình rõ ràng. **CodeQL** có thể hỗ trợ truy vấn đường gọi, data flow, nguồn input hoặc các mẫu security theo query được sử dụng. Nhưng không engine nào mặc định hiểu **toàn bộ cấu hình proxy, tài khoản runtime, profile, network path và policy vận hành**.

### 10.2. Rule Semgrep gợi ý vị trí permitAll

Một rule Java minh họa:

~~~yaml
rules:
  - id: spring-request-matcher-permit-all-review
    languages: [java]
    severity: INFO
    message: >-
      Rà soát requestMatchers(...).permitAll() theo route,
      HTTP method, management endpoint và chính sách public.
    pattern: $AUTH.requestMatchers(...).permitAll()
~~~

Rule này **không khẳng định lỗ hổng**: health hoặc public catalog có thể sử dụng permitAll hợp lệ. Nó cũng có thể bỏ sót pattern DSL khác, nhiều SecurityFilterChain hoặc guard ở service; phải dùng fixture dương/âm và kiểm chứng với phiên bản Semgrep/Spring đang dùng.

Không được coi mọi chỗ thiếu @PreAuthorize là thiếu phân quyền; filter chain, proxy hoặc service có thể thực thi quyền đúng. Ngược lại, permitAll có thể áp cho một nhóm path rộng không chủ đích và cần điều tra.

### 10.3. Review cấu hình Actuator nhiều profile

Ví dụ hai nguồn cấu hình có thể cùng tồn tại:

~~~yaml
# Giả sử một profile giới hạn expose.
management:
  endpoints:
    web:
      exposure:
        include: health
~~~

Ở một nguồn cấu hình khác, biến môi trường hoặc deployment chart có thể thay đổi exposure, base path hoặc port. **Không dựa vào một file application.yml đơn lẻ** để kết luận sản phẩm đang chạy đã chặn management endpoint.

Cần kiểm tra theo chuỗi:

~~~mermaid
flowchart TD
    A[Source và file cấu hình] --> B[Build artifact + active profile]
    B --> C[Deployment overrides / environment]
    C --> D[Management port, base path, exposure]
    D --> E[Gateway, ingress và network policy]
    E --> F[Runtime principal và method]
    F --> G[DAST hoặc integration evidence]
~~~

Nếu cấu hình cho thấy một endpoint có thể được expose, đó là **ứng viên cần rà soát**. Để xác nhận tình trạng runtime, cần đối chiếu network route và quyền, không tự kết luận nó public chỉ từ một property.

### 10.4. CodeQL và truy tìm đường thực thi

Với endpoint nghiệp vụ, các câu hỏi phù hợp khi xem data flow/call graph:

- Request method được biến đổi ở tầng nào, có method override không?
- Một request chưa xác thực có thể tới handler nào theo routing và security chain?
- Người gọi GET/HEAD có tới một service làm thay đổi trạng thái không?
- Error handler có lấy exception message, đường dẫn và secret từ config rồi trả ra body không?
- Có code custom management route/diagnostic nằm ngoài Actuator không?
- Một đường service/worker khác có bỏ qua kiểm tra quyền trên action không?

Không gọi tất cả điều trên là “CodeQL có rule sẵn” nếu chưa xác minh bộ query cụ thể. SAST hỗ trợ **tạo giả thuyết có địa chỉ mã**, DAST/integration test chứng minh behavior theo phiên bản và tài khoản thực.

### 10.5. Ba kiểu false positive quan trọng

1. **Rule tìm permitAll trên /actuator/health:** có thể đúng policy public minimal. Cần xem nội dung health và quyền thực tế.
2. **Rule phát hiện property expose rộng trong test profile:** nếu production không dùng profile đó thì có thể không phải lỗ hổng production, nhưng vẫn cần kiểm tra việc profile có thể bị kích hoạt nhầm.
3. **Rule tìm TRACE/OPTIONS ở server config:** một directive cho phép method không chứng minh handler thực thi hành động nhạy cảm hoặc dữ liệu bị lộ. Cần kiểm thử hợp pháp và hiểu lớp nhận method.

Ngược lại, một DAST 404 do sai origin hoặc routing **không đủ** để đóng finding về cấu hình sai trong một đường triển khai khác.

## 11. Ví dụ xuyên suốt: một API staging có trang mặc định và Actuator

### 11.1. Hợp đồng hệ thống

Giả sử nhóm được cấp phép kiểm thử:

~~~text
Application origin: https://app-staging.example.test
Public catalog:     GET /public/catalog
Private API:        GET /api/reports/{id}
Private API:        POST /api/reports
Minimal health:     GET /actuator/health
Internal operations: metrics, env, mappings, loggers
Proxy:              ingress + Spring Boot application
Role test:          ANON, MEMBER_A, MONITOR_TEST, OPS_ADMIN_TEST
Data test:          report RPT-A và product SKU-TEST
~~~

Owner cho phép các GET/HEAD/OPTIONS nhẹ và một integration test tạo báo cáo **có rollback**, nhưng **không cho phép tải heap dump, đổi logger, dừng ứng dụng hoặc gửi method phá hoại**. Đây là phạm vi ràng buộc quan trọng khi đánh giá.

### 11.2. Quan sát giả định

| Ca | Request | Principal | Response/quan sát | Cần kết luận gì? |
|---|---|---|---|---|
| A | GET / | ANON | 200 trang “Welcome” mặc định của proxy | Kiểm tra vì sao default page được publish, dữ liệu có lộ không |
| B | GET /unknown-frontend-route | ANON | 200 cùng HTML SPA | Không suy route backend tồn tại |
| C | OPTIONS /api/reports | ANON | 204, Allow: GET, POST, OPTIONS | Đây là thông tin method, chưa chứng minh ANON được POST |
| D | GET /api/reports/RPT-A | ANON | 302 /login rồi 200 HTML | Không chứng minh truy cập báo cáo |
| E | GET /api/reports/RPT-A | MEMBER_A | 200 JSON fixture | Ca đối chứng dương nếu đúng user và object |
| F | GET /actuator/health | ANON | 200 {"status":"UP"} | Có thể đúng policy public minimal |
| G | GET /actuator/info | ANON | 200 metadata build | Xem có cần public thông tin đó không |
| H | GET /actuator/env | ANON | 403 từ gateway | Chưa biết bảo vệ backend nếu có đường vào khác |
| I | Một request API lỗi validation | MEMBER_A | 400 JSON lỗi tối thiểu | Có thể đúng chính sách xử lý lỗi |
| J | Diagnostic operation có khả năng ghi | Không thử | Không có response | Ghi BLOCKED_SCOPE, không PASS |

**Không có dữ liệu thật** trong bảng. Đây là kịch bản học, không phải kết quả quét của một hệ thống đã xác minh.

### 11.3. Phân tích ca C: OPTIONS không cấp quyền POST

Header Allow cho thấy một tầng server biết route có hỗ trợ những method nào, nhưng **ANON không nhất thiết có quyền sử dụng POST**. Để đánh giá quyền POST, có thể dùng integration test có fixture và principal:

~~~text
Given: METHOD POST được khai báo cho /api/reports
And:   account ANON không có quyền tạo
When:  gửi request tạo báo cáo giả trong test sandbox
Then:  request bị từ chối theo policy
And:   không có bản ghi mới hoặc job mới được tạo
~~~

Không cần gửi POST lên staging dùng chung khi chính sách chỉ cho phép GET/HEAD/OPTIONS; một ca chưa được phép thực hiện phải được báo BLOCKED_SCOPE. Không đưa vào kết quả PASS dựa trên OPTIONS 204.

### 11.4. Phân tích ca H: bị gateway chặn có đủ không?

ANON nhận 403 từ gateway cho /actuator/env là bằng chứng rằng **đường công khai đang thử** bị chặn. Nhưng để xác minh toàn bộ exposure cần xem:

- Endpoint có được enable và expose ở cổng management khác không?
- Backend có thể bị định tuyến tới từ mạng không được dự kiến không?
- Có management security chain/role guard hay chỉ phụ thuộc một rule của gateway?
- Nếu môi trường nội bộ cho phép MONITOR_TEST hoặc OPS_ADMIN_TEST, quyền có đúng mức cần thiết không?

Không được tự tìm hoặc quét địa chỉ backend nằm ngoài scope. Yêu cầu owner/ops cung cấp config, access-control evidence và integration test cho các đường hợp lệ.

### 11.5. Phân tích ca A: trang Welcome

Một trang mặc định ở / có thể là:

1. Bằng chứng deploy chưa gắn đúng ứng dụng hoặc ingress định tuyến nhầm.
2. Nội dung công khai nhưng không tiết lộ thông tin nhạy cảm, rủi ro thấp.
3. Trang liên kết tới tài nguyên demo, hướng dẫn vận hành hoặc cấu hình riêng gây phơi lộ.

Cần kiểm tra chính xác **body, thông tin công bố, policy, origin và bản deploy**. Đừng tự định mức nghiêm trọng cao chỉ vì thấy chữ “Welcome”. Nếu trang mặc định cho thấy ứng dụng chưa phục vụ đúng, đó có thể là **configuration/deployment issue** cần đội vận hành xử lý dù chưa đủ yếu tố bảo mật.

## 12. Triage finding: bằng chứng nào đủ, cái gì chưa đủ?

### 12.1. Ma trận kết luận

| Quan sát | Kết luận tạm thời | Việc cần làm |
|---|---|---|
| TRACE bị từ chối theo config hoặc response | Tốt cho đường đang xét | Chưa chứng minh mọi port/host khác cùng policy |
| OPTIONS Allow gồm POST | POST được hỗ trợ ở tầng phản hồi | Chưa chứng minh mọi role gọi POST thành công |
| HEAD 200 với GET route | Có thể do framework hỗ trợ HEAD | Xem contract, dữ liệu nhạy cảm và tác dụng |
| GET /actuator/health trả UP | Có thể public hợp lệ | Kiểm tra health detail và yêu cầu công bố |
| GET /actuator/env trả 200 HTML SPA | Có thể chỉ frontend fallback | Xem Content-Type/body, routing thực |
| GET /actuator/env trả properties private | Ứng viên information exposure | Xác minh principal, policy; tránh lưu secret |
| Gateway trả 403 tới management | Có bằng chứng chặn ở public path | Review management context và đường hợp lệ khác |
| Trang lỗi hiển thị stack trace nội bộ | Ứng viên information disclosure | Dùng trace đã che, sửa error handler |
| Banner có version | Có thông tin fingerprint | Xác minh độ nhạy; không tự gắn CVE |
| 500 khi phương thức lạ | Có lỗi cần review | Chưa chắc là vulnerability có tác động |
| 429 khi test nhiều | Rate limit đang hoạt động | Giảm tốc, ghi các ca chưa kiểm tra |

### 12.2. False positive và false negative

**Các nguồn false positive:**

- Trang SPA trả 200 cho một URL không phải API thật.
- User tưởng đang ANON nhưng vẫn có cookie/token từ SSO.
- Nội dung build metadata được phép công bố theo hợp đồng.
- Endpoint health minimal public bị rule máy móc gắn nhãn “unprotected management”.
- Header Allow/CORS được nhầm thành quyền truy cập chức năng.
- Route chỉ có trong code nhưng chưa được expose/deploy ở môi trường đã kiểm tra.

**Các nguồn false negative:**

- Chỉ kiểm tra GET mà bỏ qua POST/PATCH cùng route.
- Chỉ kiểm tra cổng ứng dụng nhưng bỏ qua management listener đã được khai báo trong phạm vi.
- Tất cả request về 404 do sai host, sai prefix hoặc chưa bật feature.
- Scanner tự theo redirect và chỉ ghi status cuối.
- Một endpoint bị WAF chặn khi test, trong khi có policy ở đường hợp lệ khác cần xác minh.
- Công cụ không nhận thấy nội dung nhạy cảm vì response đã được che hoặc không có quyền xem log.

**Không tái hiện được** không đồng nghĩa **false positive**. Nếu thiếu quyền kiểm thử, sai môi trường, mất phiên hoặc không đủ dữ liệu, dùng INCONCLUSIVE/BLOCKED với lý do thay vì tự đóng finding.

### 12.3. Tiêu chí phân loại severity

Severity cần bám vào **tác động có thể chứng minh**:

- **Cấu hình thừa nhưng chưa tiết lộ dữ liệu nhạy cảm** có thể là vấn đề hardening hoặc severity thấp tùy tiêu chuẩn.
- **Lộ stack trace, internal host, route inventory** có thể là information disclosure; độ ảnh hưởng phụ thuộc nội dung và bối cảnh.
- **Lộ secret, dữ liệu cá nhân hoặc khả năng thay đổi cấu hình nhạy cảm** có tác động cao hơn nếu đã xác minh.
- **Chức năng phá hoại có thể thực thi trái quyền** là nghi vấn nghiêm trọng nhưng không tự thử để chứng minh trên hệ thống thật.

Đừng trộn “độ nghiêm trọng nếu bị khai thác trong lý thuyết” với “bằng chứng thực tế đã có”. Khi chưa xác minh được tác động, giữ trạng thái cần review và mô tả giả thuyết rõ ràng.

### 12.4. Mẫu hồ sơ kiểm chứng

~~~yaml
finding_id: CONFIG-DIAG-EXAMPLE-001
module: DEVSECOPS_SAST_DAST
environment: staging
revision: "<COMMIT_SHA>"
origin: "https://app-staging.example.test"
route: "/actuator/info"
method: GET
principal: "ANON; no Authorization or session cookie"
expected_policy: "Only approved public metadata"
observed:
  status: 200
  content_type: "application/json"
  body_summary: "Synthetic build metadata; no secret copied"
  redirect_chain: "none"
checks:
  - "Verified correct origin and backend response"
  - "Compared fields with approved information policy"
pending:
  - "Confirm deploy profile and owner sign-off"
classification: "NEEDS_REVIEW"
recommended_action: "Limit publicly exposed metadata as required"
owner: "team-platform"
~~~

Đây là **mẫu**, không phải finding có thật. Với trang chứa secret/dump, chỉ lưu bằng chứng tối thiểu đã che, giới hạn người xem và làm theo quy trình ứng phó. Không chèn nguyên config, token hoặc dữ liệu nhạy cảm vào báo cáo và artifacts.

## 13. CI/CD: kiểm tra cấu hình theo mỗi phiên bản

### 13.1. Các pha nên phối hợp

~~~mermaid
flowchart TD
    A[Pull request thay mã/config] --> B[SAST Semgrep/CodeQL và review cấu hình]
    B --> C[Kiểm tra route + method + management policy]
    C --> D[Unit/integration tests có fixture]
    D --> E[Deploy staging cùng cấu hình cần kiểm tra]
    E --> F[ZAP/HTTP smoke ít tác động]
    F --> G[Đối chiếu status, body, role và side effects]
    G --> H[Triage PASS/FAIL/BLOCKED]
    H --> I[Release gate + lưu bằng chứng]
~~~

**Đừng chỉ kiểm tra source rồi bỏ qua môi trường.** Một cấu hình an toàn trong repo có thể bị một môi trường override. Ngược lại, một file dev mở debug không đồng nghĩa build production sẽ expose cùng tính năng; cần kết nối **config effective** với artifact đang chạy.

### 13.2. Manifest chính sách cho pipeline

~~~yaml
# Mẫu chính sách - KHÔNG phải schema ZAP chạy trực tiếp.
service: reports-api
environment: staging
revision: "<COMMIT_SHA>"
origin: "https://app-staging.example.test"
allowed_test_methods: [GET, HEAD, OPTIONS]
route_policies:
  - path: "/public/catalog"
    methods: [GET, HEAD]
    anonymous: allowed
  - path: "/api/reports/{id}"
    methods: [GET, HEAD]
    anonymous: denied
    authenticated: owner_or_share
  - path: "/api/reports"
    methods: [POST]
    execution: isolated_integration_only
management_policies:
  - path: "/actuator/health"
    anonymous: minimal_status_only
  - path: "/actuator/metrics"
    anonymous: denied
  - path: "/actuator/env"
    anonymous: denied
    sensitive_content_download: prohibited
  - path: "/actuator/heapdump"
    runtime_probe: prohibited
  - path: "/actuator/shutdown"
    runtime_probe: prohibited
test_limits:
  max_parallel_requests: 2
  max_requests_per_second: 1
  max_duration_minutes: 15
report:
  include_role: true
  record_redirect_chain: true
  redact_secrets: true
~~~

Giá trị minh họa là **policy để thiết kế test harness**, không phải cấu hình có thể dùng nguyên trạng cho ZAP Automation Framework hoặc Spring Security. Những ca ghi/xóa cần integration job riêng nếu có quyền; những endpoint cấm dò thực tế cần được xác minh bằng config và test giả.

### 13.3. Test tích hợp bằng pseudo-assertion

~~~text
assert GET /public/catalog as ANON -> expected public content
assert HEAD /public/catalog as ANON -> expected status/headers, no body
assert OPTIONS /api/reports as ANON -> contract response (not privilege)
assert GET /api/me as ANON -> no private user data
assert GET /api/me as MEMBER_A -> own profile only
assert GET /actuator/health as ANON -> minimal approved status
assert GET /actuator/env as ANON -> no configuration content
assert management write action on mock service as ANON -> denied
assert error handler on synthetic validation exception -> no stack trace
assert default page content -> only approved content
~~~

Các assertion phải xét contract thực; một endpoint private có thể trả 401, 403, redirect hoặc 404 theo chính sách. **Không assert duy nhất status 404** để chứng minh mọi diagnostic route được bảo vệ. Với endpoint nhạy cảm, cách đo thích hợp có thể nằm ở **unit/integration test hoặc config audit**, không nhất thiết là request DAST thật.

### 13.4. Đo độ bao phủ có mẫu số đúng

Hai mẫu số cần tách:

~~~text
HTTP method coverage =
  số ca method + route + role được thực hiện và đánh giá hợp lệ
  / tổng số ca method + route + role được phê duyệt

Configuration exposure coverage =
  số ca default-content/diagnostic policy có bằng chứng hợp lệ
  / tổng số ca cấu hình/exposure đã phê duyệt
~~~

Ví dụ **30 ca** method có 20 PASS, 3 FAIL, 4 BLOCKED và 3 NOT_RUN. Có **(20 + 3)/30 = 76,7%** ca có thể đánh giá. **20 ca** diagnostic có 12 PASS, 2 FAIL, 4 BLOCKED và 2 NOT_RUN: tỷ lệ là **(12 + 2)/20 = 70%**. Không gộp hai tỷ lệ thành “95% bảo mật ứng dụng” vì mục tiêu và mẫu số khác nhau.

### 13.5. Release gate và trách nhiệm

- Khi tìm thấy **bí mật hoặc dữ liệu nội bộ thực sự bị công bố trái quyền**, báo động cho owner và xử lý theo quy trình ứng phó; không tái công bố dữ liệu trong report.
- Khi policy phát hành yêu cầu không có endpoint quản trị nhạy cảm public, dùng config review/integration evidence để đặt gate.
- Những ca chưa được phép thử hoặc không đủ bằng chứng phải có owner và lịch xử lý, không đánh dấu PASS.
- Không tắt rule hàng loạt chỉ để pipeline xanh.
- Ghi **tool version, effective profile, gateway config, principal, host, method, revision, phép thử, status và giới hạn**.
- Phân biệt scan job chạy thành công với **coverage và kết luận bảo mật**.

## 14. Bài thực hành: audit cấu hình API staging

**Bối cảnh:** Nhóm DevSecOps được phép kiểm tra ứng dụng staging bằng hai account test: MEMBER_A và MONITOR_TEST; ANON dùng HTTP client không có cookie/token. Chỉ GET/HEAD/OPTIONS trên host được duyệt; không được thử endpoint quản trị ghi, shutdown, dump hay dữ liệu thật. Chủ dịch vụ cung cấp route contract:

~~~text
GET /public/catalog: public
GET /api/reports/{id}: chỉ owner hoặc người được chia sẻ
POST /api/reports: cần login và kiểm tra quyền tạo
GET /actuator/health: public minimal
GET /actuator/metrics: MONITOR_TEST
GET /actuator/env: chỉ ops; không kiểm thử nội dung thật
~~~

### Nhiệm vụ A — Đọc bảng response

| Request | Principal | Response quan sát |
|---|---|---|
| GET / | ANON | 200 text/html chứa trang Welcome của reverse proxy |
| HEAD /public/catalog | ANON | 200 với Content-Type và Content-Length; không có body |
| OPTIONS /api/reports | ANON | 204, Allow: GET, POST, OPTIONS |
| GET /api/reports/RPT-A | ANON | 302 tới /login, response cuối 200 HTML |
| GET /actuator/health | ANON | 200 JSON {"status":"UP"} |
| GET /actuator/metrics | ANON | 403 từ ingress |
| GET /actuator/info | ANON | 200 metadata build được publish |

Hãy phân loại **PASS**, **NEEDS_REVIEW**, **INCONCLUSIVE** cho mỗi dòng theo chính sách và dữ liệu hiện có. Giải thích tại sao không gọi OPTIONS 204 là bằng chứng ANON được POST và không gọi 200 của login là truy cập báo cáo thành công.

### Nhiệm vụ B — Xây ma trận method

Viết ít nhất sáu ca theo method/path/role: GET/HEAD catalog, OPTIONS reports, GET reports với ANON và MEMBER_A, POST reports trong integration sandbox và một ca method không được phép **chỉ kiểm tra bằng contract/config** khi có tác động. Chỉ ra ca nào có thể gửi trực tiếp và ca nào không được phép chạy.

### Nhiệm vụ C — Phân loại endpoint chẩn đoán

Giả sử nhóm vận hành cung cấp danh sách endpoint: health, info, metrics, env, mappings, heapdump, loggers, shutdown. Hãy chia thành:

1. **Có thể public tối thiểu** khi policy cần.
2. **Yêu cầu bảo vệ thông tin** và account giám sát/ops.
3. **Có thể tạo tác động hoặc dữ liệu đặc biệt nhạy cảm**, chỉ kiểm tra quyền bằng config/mock trên môi trường thử.

Giải thích vì sao **heapdump** không nên được tải chỉ để có ảnh chụp chứng minh nó “mở”.

### Nhiệm vụ D — Review cấu hình Spring Security

~~~java
@Bean
SecurityFilterChain apiFilter(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll());
    return http.build();
}
~~~

Điểm cần review khi GET và POST cùng nằm dưới /api/** là gì? Vì sao cấu hình này chưa đủ chứng minh có BFLA/BOLA, và vì sao không thể chỉ ẩn nút POST trên frontend để giải quyết?

### Nhiệm vụ E — Đọc finding SAST về endpoint management

Semgrep tìm thấy một method permitAll trong repo và một cấu hình management exposure rộng trong dev profile. Nêu **ít nhất bốn bằng chứng** cần kiểm tra trước khi kết luận endpoint nhạy cảm public trên bản production. Nêu khi nào finding là review item, khi nào đã có bằng chứng đủ mở incident bảo mật.

### Nhiệm vụ F — Tính coverage

Một đợt kiểm thử có 24 ca:

| Trạng thái | Số ca |
|---|---:|
| PASS | 13 |
| FAIL | 3 |
| BLOCKED_SCOPE | 5 |
| NOT_RUN | 3 |
| Tổng | 24 |

Tính tỷ lệ ca có bằng chứng đánh giá được. Vì sao năm ca bị chặn do scope không được chuyển sang PASS, dù ZAP báo “0 alert”?

### Gợi ý đáp án

1. **A:** Trang Welcome là NEEDS_REVIEW về deploy/nội dung thực; HEAD catalog có thể PASS nếu đúng contract; OPTIONS 204 chỉ phản ánh method negotiation/CORS, chưa chứng minh quyền POST; GET reports redirect login không trả dữ liệu private theo đường thử; health minimal có thể PASS; 403 metrics từ ingress cho thấy đường public bị chặn nhưng cần xem policy/backend context; info public cần review trường dữ liệu.
2. **B:** GET/HEAD/OPTIONS nhẹ theo scope có thể chạy. POST tạo tài nguyên chỉ trong integration sandbox. Method có tác động hoặc không được cho phép gửi thì dùng review config/contract và ghi BLOCKED_SCOPE nếu chưa kiểm thử được.
3. **C:** Health minimal có thể public theo policy; info/metrics/mappings/env cần xem nội dung và phạm vi account; heapdump/threaddump, loggers ghi và shutdown có thể nhạy cảm hoặc gây tác động, không tải/điều chỉnh trong quét thường.
4. **D:** Rule authenticated chỉ yêu cầu login, chưa phân quyền chức năng hoặc đối tượng. Cần check service, security chain, method và policy; UI không phải ranh giới tin cậy.
5. **E:** Đối chiếu active profile, environment overrides, management port/exposure, gateway/network, security chain, runtime role và thông tin thực trong response. Một permitAll công khai health hợp lệ chỉ là review item; lộ secret hoặc thao tác admin trái quyền có bằng chứng là vấn đề thực.
6. **F:** Ca có thể đánh giá = 13 + 3 = **16/24 = 66,7%** (làm tròn). Tám ca BLOCKED/NOT_RUN không chứng minh an toàn; báo cáo phải giữ nguyên trạng thái.

**Tiêu chí đạt:** Phân biệt route/method/authz với CORS, nhận diện đúng nội dung mặc định và management endpoint nhạy cảm, có kế hoạch không tải dump hoặc gây tác động, có ma trận ca và coverage minh bạch.

## 15. Checklist trước khi hoàn tất kiểm tra cấu hình

### HTTP method

- [ ] Có inventory host + route + method + principal + action.
- [ ] Đã phân biệt safe, idempotent và request có tác dụng phụ.
- [ ] GET/HEAD/OPTIONS được kiểm tra đúng theo contract.
- [ ] Không suy Allow hoặc Access-Control-Allow-Methods là cấp quyền nghiệp vụ.
- [ ] Đã review method override, gateway, router và security chain.
- [ ] Chỉ gửi method ghi/xóa trên fixture có quyền và rollback.
- [ ] Không tự retry POST/PATCH/DELETE sau timeout chưa rõ tác động.

### Nội dung mặc định

- [ ] Đã kiểm tra trang Welcome, error template và thông tin mặc định trong scope.
- [ ] Đã tách 200 SPA/login HTML khỏi API response thực.
- [ ] Đã xem metadata build/version, directory listing và tài liệu API theo policy.
- [ ] Response lỗi không tiết lộ stack trace, secret, hostname/path nội bộ quá mức.
- [ ] Không tải hoặc lưu backup/config/dump chứa dữ liệu thật để lấy chứng cứ.
- [ ] Cảnh báo được phân loại theo thông tin thực sự tiết lộ, không chỉ tên sản phẩm.

### Endpoint chẩn đoán

- [ ] Đã phân biệt enabled, exposed, network-reachable và authorized.
- [ ] Health public chỉ trả chi tiết tối thiểu được phép.
- [ ] Metrics, info, mappings, env, configprops và loggers được review theo độ nhạy.
- [ ] Các endpoint dump/shutdown/config write có policy hạn chế riêng.
- [ ] Management port/base path/network/security chain đã được đối chiếu với deployment.
- [ ] Không tự gọi endpoint phá hoại hoặc tạo dump trên dịch vụ thật.
- [ ] Tách account MONITOR_TEST/OPS_TEST khỏi ADMIN nghiệp vụ nếu policy cần.

### Công cụ và kết quả

- [ ] ZAP/context chỉ chạy origin/path trong scope, giới hạn rate/concurrency.
- [ ] Đọc redirect chain, Content-Type, body và nguồn response khi kết quả bất thường.
- [ ] Semgrep/CodeQL được dùng để khoanh vùng, có fixture và review giới hạn.
- [ ] Đã đối chiếu source/config, active profile, gateway và runtime revision.
- [ ] Đã lưu bằng chứng che Authorization, Cookie, secret và dữ liệu riêng.
- [ ] Có PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT_RUN cùng owner và số liệu coverage.
- [ ] Không đánh đồng tool exit code 0 hoặc không có alert với bảo mật đã xác nhận.

## Tổng kết

**Kiểm tra phương thức HTTP, nội dung mặc định và endpoint chẩn đoán** là ba phần bổ sung cho nhau trong đánh giá cấu hình ứng dụng. HTTP method cần được so theo **route, actor, hành động và quyền**, chứ không chỉ dựa vào OPTIONS hay Allow. Trang mặc định và trang lỗi phải được đánh giá theo **nội dung thực sự tiết lộ** thay vì chỉ status 200. Endpoint chẩn đoán cần phân biệt rõ **tồn tại, enable, expose, truy cập được qua mạng và được cấp quyền**; health public tối thiểu có thể hợp lệ, nhưng config details, dump và chức năng ghi vận hành cần bảo vệ tương xứng.

Trong **DEVSECOPS_SAST_DAST**, Semgrep/CodeQL giúp điều tra source/config và đường thực thi; OWASP ZAP cùng HTTP client giúp kiểm chứng response ở môi trường được phép. Một bài kiểm thử đáng tin phải có **hợp đồng method, chính sách public/private, dữ liệu giả, tài khoản test, giới hạn tác động, bằng chứng đọc lại và báo cáo coverage**. Các ca không được phép hoặc chưa đủ quan sát phải giữ trạng thái BLOCKED/INCONCLUSIVE, không được biến “0 alert” thành lời khẳng định toàn bộ ứng dụng đã an toàn.
