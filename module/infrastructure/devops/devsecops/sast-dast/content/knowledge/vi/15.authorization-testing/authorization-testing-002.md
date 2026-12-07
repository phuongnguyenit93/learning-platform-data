# Kiểm thử truy cập chức năng khi chưa đăng nhập

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **xác thực danh tính** (authentication) với **phân quyền chức năng** (function-level authorization) và phân quyền theo đối tượng dữ liệu.
- Thiết kế phép kiểm thử để biết khách **chưa đăng nhập** có sử dụng được chức năng đáng lẽ phải yêu cầu xác thực hay không.
- Xác định chính xác những tuyến được công khai có chủ đích và những tuyến bắt buộc bảo vệ; không coi mọi HTTP 200 của một route là lỗ hổng.
- Thử nghiệm trạng thái ẩn danh thực sự, không mang theo cookie/token từ phiên cũ; đọc chuỗi chuyển hướng, response body, API gateway và cache để tránh kết luận sai.
- Sử dụng OWASP ZAP để quan sát và tổ chức DAST có phạm vi; dùng Semgrep/CodeQL cùng review Spring Security để giải thích hành vi của ứng dụng.
- Ghi kết quả dương/âm, phân loại cảnh báo sai và ca chưa thực hiện, tạo các bài kiểm thử hồi quy trong CI/CD.

## 1. Đặt vấn đề: “không đăng nhập” là một điều kiện bảo mật cụ thể

Trong module **DEVSECOPS_SAST_DAST**, DAST (Dynamic Application Security Testing) đánh giá **ứng dụng đang chạy** từ góc nhìn một client. SAST (Static Application Security Testing), với công cụ như **Semgrep** và **CodeQL**, kiểm tra cấu trúc mã và đường dữ liệu để tìm những nơi có khả năng cấu hình hoặc thực thi kiểm soát chưa đầy đủ. Hai kỹ thuật bổ sung cho nhau khi xác minh một endpoint có thật sự yêu cầu đăng nhập.

Một ứng dụng có thể cho phép khách xem danh mục sản phẩm, nhưng chỉ tài khoản đã xác thực mới được xem giỏ hàng, tải báo cáo cá nhân hoặc đặt hàng. Những chức năng thuộc nhóm thứ hai cần từ chối yêu cầu chưa có phiên hợp lệ, **kể cả khi URL của chúng đã được biết**.

Ví dụ:

~~~text
GET  /public/products           -> dự kiến công khai
GET  /api/me                    -> dự kiến yêu cầu đăng nhập
GET  /api/orders/{id}           -> yêu cầu đăng nhập + quyền với đơn
POST /api/orders                -> yêu cầu đăng nhập + điều kiện nghiệp vụ
GET  /api/admin/reports         -> yêu cầu đăng nhập + quyền ADMIN
POST /auth/login                -> công khai có kiểm soát để đăng nhập
~~~

Một menu không hiển thị nút “Xuất báo cáo” cho khách **không phải hàng rào bảo mật**. Client có thể gửi request trực tiếp tới URL nếu biết đường dẫn; backend phải tự kiểm tra quyền. Tương tự, việc trang chính chuyển hướng người chưa đăng nhập tới /login không bảo đảm mọi API phía sau đều được bảo vệ.

**Mục tiêu của bài:** Xác minh rằng **chức năng được định nghĩa là cần đăng nhập** không thể được thực thi bởi request thực sự ẩn danh; đồng thời không đánh dấu nhầm các chức năng công khai hợp lệ là lỗ hổng.

### 1.1. Những khái niệm cần phân biệt

| Khái niệm | Câu hỏi | Ví dụ | Lỗi thường gặp |
|---|---|---|---|
| Authentication | Client đã chứng minh danh tính chưa? | Session cookie hợp lệ, bearer token được xác minh | Bỏ qua yêu cầu đăng nhập đối với API nhạy cảm |
| Function-level authorization | Danh tính này được phép gọi **hành động** gì? | Chỉ ADMIN được gọi API quản trị | MEMBER dùng được chức năng ADMIN |
| Object-level authorization | Danh tính có quyền trên **tài nguyên cụ thể** nào? | MEMBER A chỉ đọc đơn A | MEMBER B đọc đơn A dù đã đăng nhập |
| Session management | Phiên còn hiệu lực, đã hết hạn hay bị thu hồi? | Cookie hoặc access token | Scanner tưởng ẩn danh nhưng vẫn mang cookie cũ |
| Public access policy | Chức năng nào chủ đích không yêu cầu login? | Catalog và trang trợ giúp | Báo nhầm mọi endpoint 200 là lỗi |

Một endpoint có thể yêu cầu đăng nhập đúng nhưng vẫn có lỗi **Broken Function Level Authorization** khi MEMBER thực hiện được thao tác ADMIN. Nó cũng có thể kiểm tra vai trò đúng nhưng thiếu quyền theo đối tượng gây BOLA/IDOR. Đó là các bài toán bổ sung, **không nên trộn với bằng chứng truy cập khi chưa đăng nhập**.

## 2. Xây dựng chính sách quyền trước khi quét

### 2.1. Phân loại chức năng theo mục tiêu nghiệp vụ

Người kiểm thử không thể kết luận lỗi chỉ từ response nếu chưa biết **kỳ vọng truy cập**. Trước khi gửi request, cần thống nhất chính sách với người sở hữu dịch vụ:

| Chức năng | Khách ANON | MEMBER | ADMIN | Điều cần phân biệt |
|---|---|---|---|---|
| Xem danh mục công khai | Cho phép | Cho phép | Cho phép | Có dữ liệu nội bộ vô tình đi kèm không? |
| Đăng nhập / đăng ký theo policy | Cho phép với hạn chế | Theo trạng thái ứng dụng | Theo trạng thái ứng dụng | Public không đồng nghĩa không có bảo vệ chống lạm dụng |
| GET /api/me | Từ chối | Trả hồ sơ của chính mình | Trả hồ sơ của chính mình | Không phải trang đăng nhập HTML |
| GET /api/orders/{id} | Từ chối | Theo quyền sở hữu | Theo chính sách admin | Phải xét đối tượng ID |
| POST /api/orders | Từ chối | Có điều kiện | Theo chính sách | Request có tác động; dùng fixture riêng |
| GET /api/admin/reports | Từ chối | Từ chối | Theo quyền ADMIN | Tách yêu cầu đăng nhập với vai trò |
| GET /health | Theo chính sách hệ thống | Theo chính sách | Theo chính sách | Có thể public tối thiểu hoặc private |
| POST /api/integrations/callback | Theo hợp đồng tích hợp | Không áp dụng | Không áp dụng | Có thể dùng chữ ký/mTLS thay vì login user |

**Không cứng nhắc coi mọi chức năng không có user session là lỗi.** Webhook có thể được xác thực bằng chữ ký, API key hoặc mTLS; machine-to-machine API có thể dùng client credentials. Trọng tâm là **có cơ chế chứng thực phù hợp với chính sách** hay không, chứ không nhất thiết phải có trang login truyền thống.

### 2.2. Lập danh mục endpoint theo phương thức

Cùng một path có thể chứa nhiều hành động:

~~~text
GET    /api/reports           -> xem danh sách
POST   /api/reports           -> tạo báo cáo
GET    /api/reports/{id}      -> tải một báo cáo
DELETE /api/reports/{id}      -> xóa báo cáo
~~~

Nếu chỉ kiểm tra GET rồi kết luận toàn bộ /api/reports đã được bảo vệ là không đầy đủ. Điều kiện quyền có thể khác giữa GET, POST và DELETE. Cần lưu **host, method, route template, role, môi trường, revision và kỳ vọng**.

Việc biết một method tồn tại **không tự cho phép** gửi request thay đổi dữ liệu. Với POST/PATCH/DELETE, ưu tiên integration test có dữ liệu giả, giao dịch có thể hoàn tác và sự phê duyệt rõ.

## 3. “Ẩn danh” trong HTTP nghĩa là gì?

### 3.1. Không chỉ là không nhập mật khẩu

Một request được coi là thử ở trạng thái ANON khi nó **không mang chứng thực hợp lệ** cho hệ thống đang kiểm thử. Cần kiểm tra:

- Không có header Authorization chứa bearer/basic credential hợp lệ.
- Không gửi session cookie còn hiệu lực từ lần đăng nhập trước.
- Không mang các API key hoặc header xác thực riêng do test harness tự thêm.
- Không được gateway/SSO tự động gắn danh tính từ browser profile hoặc VPN/proxy theo chính sách môi trường.
- Không tái sử dụng kết quả cache có danh tính khác.

Một browser đã đăng nhập SSO từ trước có thể âm thầm đưa client vào phiên xác thực mà người kiểm thử không nhận ra. Vì vậy ANON nên dùng **cookie jar/profile riêng biệt** và chứng minh bằng một endpoint định danh rằng session không được nhận.

### 3.2. Ba dạng request thử

**A. Không có credential:**

~~~http
GET /api/me HTTP/1.1
Host: app-staging.example.test
Accept: application/json
~~~

**B. Có token test hợp lệ để làm đối chứng dương:**

~~~http
GET /api/me HTTP/1.1
Host: app-staging.example.test
Accept: application/json
Authorization: Bearer <REDACTED_MEMBER_TEST_TOKEN>
~~~

**C. Token giả/không hợp lệ, chỉ với fixture đã được phép:**

~~~http
GET /api/me HTTP/1.1
Host: app-staging.example.test
Accept: application/json
Authorization: Bearer definitely-not-a-valid-token
~~~

Không nên gộp ba trường hợp vào cùng một khái niệm. **Không có credential** kiểm tra chức năng có mở cho ANON không; **credential không hợp lệ** kiểm tra cơ chế từ chối chứng thực sai; **credential hợp lệ** là kiểm tra chức năng hoạt động cho người được cấp quyền. Cả ba đều bổ sung thông tin.

### 3.3. Một bảng kết quả minh họa

| Trường hợp | GET /api/me | Kết luận có cơ sở |
|---|---|---|
| ANON, không cookie/token | 401 với JSON lỗi | Hành vi từ chối anonymous đúng kỳ vọng ở trường hợp đã thử |
| MEMBER_TEST có token còn hạn | 200 với đúng userId | Bằng chứng chức năng hoạt động có xác thực |
| Token không hợp lệ | 401 | Bằng chứng server từ chối token thử nghiệm đó |
| ANON nhận 302 tới login | 302 và trang login | Có rào cản đăng nhập ở đường đang kiểm tra; cần xét redirect chain |
| ANON nhận 200 JSON hồ sơ người khác | Có thể là lỗi nghiêm trọng | Cần loại trừ cache/SSO/fixture và xác minh dữ liệu thực |

Không dùng một request GET /api/me bị 401 để suy ra mọi endpoint khác cũng từ chối ANON. Kết luận chỉ áp dụng cho **path, method, bản triển khai và bối cảnh quan sát**.

## 4. Đọc đúng 200, 302, 401, 403 và 404

### 4.1. Mã HTTP chỉ là bước đầu

| Phản hồi | Có thể có nghĩa | Cần kiểm tra thêm |
|---|---|---|
| 200 OK | Dữ liệu API hợp lệ, trang login HTML, SPA shell hoặc phản hồi lỗi bọc trong JSON | Content-Type, body, người dùng thực sự được nhận diện |
| 201 Created | Có thể đã tạo tài nguyên | Kiểm tra tác động trong test fixture, không gửi lại tùy tiện |
| 202 Accepted | Server nhận tác vụ nền | Xác minh job có được lên lịch với ANON không |
| 301/302/303/307/308 | Chuyển hướng login, canonical URL hoặc gateway | Đọc Location, phương thức được duy trì hay biến đổi và host đích |
| 401 Unauthorized | Chưa có hoặc không có chứng thực hợp lệ theo policy | Nguồn response, WWW-Authenticate, session/token |
| 403 Forbidden | Từ chối quyền, CSRF, WAF hoặc policy khác | Phân biệt quyền chức năng với chặn ở tầng khác |
| 404 Not Found | Route không tồn tại hoặc ứng dụng cố che sự tồn tại | Đối chiếu role hợp lệ, routing, revision và object test |
| 405 Method Not Allowed | Method không hỗ trợ ở một tầng | Không tự thử tất cả phương thức khác nếu có tác động |
| 429 Too Many Requests | Đang bị quota/rate limit | Giảm tốc, tôn trọng Retry-After |
| 5xx | Lỗi app, proxy hoặc upstream | Thu log được phép; chưa đủ để kết luận bypass |

**401 và 403 không bắt buộc có mặt trên mọi endpoint được bảo vệ.** Ứng dụng có thể trả 404 nhằm tránh tiết lộ tài nguyên hoặc chuyển hướng trang login đối với browser. Điều quan trọng là request **không thực hiện được chức năng bảo vệ** và không trả dữ liệu trái quyền.

### 4.2. Bẫy “200 sau chuyển hướng”

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

HTTP client theo redirect:

~~~http
GET /login HTTP/1.1
Host: app-staging.example.test
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<html>Sign in</html>
~~~

Nếu báo cáo chỉ ghi status **200 cuối**, người đọc có thể tưởng GET /api/orders trả dữ liệu thành công. Nhưng thực tế **200 thuộc /login**. Trong ZAP History hoặc trace HTTP, cần lưu **URL ban đầu, từng lần chuyển hướng, Content-Type và body cuối**.

### 4.3. Một 403 có thể không liên quan tới đăng nhập

Giả sử request POST từ ANON nhận 403. Nguyên nhân có thể là CSRF filter, WAF hoặc gateway; không thể chỉ dựa vào đó kết luận controller đã thực thi kiểm tra authentication đúng. Cần biết **lớp nào từ chối**. Nếu việc chặn dựa trên CSRF có thể bị bỏ qua trong một luồng được phép khác, yêu cầu đăng nhập vẫn có thể thiếu.

Không vì thế mà tự bỏ hoặc thay đổi CSRF token để “đi qua 403” ngoài phạm vi. Kiểm thử có xác thực và kiểm thử CSRF là các phép thử riêng có thiết kế và quyền tác động riêng.

## 5. Quy trình kiểm thử ANON có phạm vi

### Bước 1 — Chốt policy, endpoint và danh tính

Lấy danh sách các chức năng theo yêu cầu nghiệp vụ, phân loại **public**, **login required**, **role restricted**, **service-to-service**. Xác nhận host, môi trường, phương thức, account test, dữ liệu giả, phạm vi tác động và người phê duyệt.

### Bước 2 — Thu danh mục từ nhiều nguồn

Đối chiếu API spec/OpenAPI, router, Spring controller, gateway và các request được quan sát qua UI; không chỉ dựa vào menu. Một endpoint không xuất hiện trên UI có thể vẫn hoạt động. Ghi riêng **route template + method**, không coi URL ngẫu nhiên tìm thấy là bằng chứng có lỗ hổng.

### Bước 3 — Thiết lập client ẩn danh thật

Tạo cookie jar/profile không có phiên cũ, không gắn Authorization, API key hoặc header nội bộ. Với test CLI, xác minh HTTP client không tự dùng credential trong file cấu hình hoặc proxy. Có thể kiểm tra một endpoint định danh dự kiến bảo vệ trước khi tiếp tục.

### Bước 4 — Chạy phép thử an toàn và ghi response

Ưu tiên GET/HEAD đối với tài nguyên test được phê duyệt. Với phương thức có tác động, dùng API/integration test riêng trong môi trường cô lập, không để spider tự gửi request tạo/xóa tài nguyên.

Thu **method, URL, role ANON, thời điểm, HTTP status, redirect chain, Content-Type, body được làm sạch và dấu vết phía server nếu có**.

### Bước 5 — So sánh với phiên hợp lệ

Dùng MEMBER_TEST hoặc ADMIN_TEST (tùy policy) gọi cùng chức năng. Mục tiêu là phân biệt:

- ANON bị chặn nhưng người có quyền được phục vụ: bằng chứng kiểm soát đúng đường thử.
- ANON và MEMBER đều bị chặn: có thể endpoint sai, feature chưa bật hoặc môi trường chưa hợp lệ.
- ANON được phục vụ dữ liệu mà policy yêu cầu login: ứng viên lỗi cần điều tra.
- ANON có 200 nhưng nội dung chỉ là trang login: không phải truy cập chức năng thành công.

### Bước 6 — Xác minh tác động thực và loại nhầm lẫn

Kiểm tra backend có thực sự truy xuất dữ liệu, tạo job hoặc thực hiện thao tác bảo vệ không. Đối với status 202, cần quan sát kết quả job/test event; status 202 đơn lẻ không chứng minh công việc được chạy. Với response từ cache, xác minh không trả nhầm kết quả phiên trước.

### Bước 7 — Triage, ghi hạn chế và viết test hồi quy

Phân loại **PASS / FAIL / BLOCKED / INCONCLUSIVE / NOT_RUN** theo kỳ vọng đã công bố. Mỗi finding phải kèm bằng chứng khẳng định **đúng tính chất “chưa đăng nhập”** và chức năng đã thực thi. Nếu thiếu quyền, mất môi trường hoặc chỉ thấy lỗi gateway, không đóng false positive bằng suy luận.

~~~mermaid
flowchart TD
    A[Danh mục route và policy] --> B[Tạo ANON client không có credential]
    B --> C[Request thuộc phạm vi, không gây tác động]
    C --> D{Có thực hiện chức năng cần login?}
    D -->|Có dấu hiệu| E[Kiểm tra body, cache, gateway, trạng thái server]
    D -->|Bị từ chối| F[Đối chứng với tài khoản có quyền]
    D -->|Chưa rõ| G[BLOCKED / INCONCLUSIVE]
    E --> H{Bằng chứng quyền bị bỏ qua?}
    H -->|Có| I[Finding cần sửa và test hồi quy]
    H -->|Chưa đủ| G
    F --> J[Đánh giá đúng chính sách và coverage]
~~~

## 6. Ví dụ xuyên suốt: API đơn hàng và báo cáo

### 6.1. Bối cảnh nghiệp vụ

Hệ thống staging có tài khoản giả MEMBER_A, MEMBER_B và ADMIN_T1. ORD-A do MEMBER_A sở hữu, ORD-B do MEMBER_B sở hữu. Phạm vi bài chỉ được phép GET với dữ liệu giả; POST tạo đơn được kiểm tra trong integration test riêng.

| Ca | Request | Danh tính | Kỳ vọng |
|---|---|---|---|
| T1 | GET /public/products | ANON | 200 danh mục công khai, không có PII |
| T2 | GET /api/me | ANON | Không có dữ liệu hồ sơ; 401 hoặc hành vi login theo thiết kế |
| T3 | GET /api/orders/ORD-A | ANON | Bị từ chối, không tiết lộ ORD-A |
| T4 | GET /api/orders/ORD-A | MEMBER_A | Trả dữ liệu ORD-A |
| T5 | GET /api/orders/ORD-A | MEMBER_B | Bị từ chối theo quyền đối tượng |
| T6 | GET /api/admin/reports | ANON | Bị từ chối |
| T7 | GET /api/admin/reports | MEMBER_A | Bị từ chối |
| T8 | GET /api/admin/reports | ADMIN_T1 | Cho phép nếu policy cấp quyền |

**T3** kiểm tra yêu cầu đăng nhập. **T5** kiểm tra phân quyền theo đối tượng. **T7** kiểm tra quyền chức năng. Tất cả đều cần nhưng không được tính là cùng một test.

### 6.2. Ví dụ request ANON và response đúng

~~~http
GET /api/orders/ORD-A HTTP/1.1
Host: app-staging.example.test
Accept: application/json
~~~

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_required"}
~~~

Đây là một kết quả **phù hợp policy** trong môi trường minh họa. Nhưng một response 401 từ gateway có thể che lỗi cấu hình ở một route nội bộ khác; cần biết cả cấu hình public gateway và đường backend có bị truy cập trực tiếp ngoài phạm vi gateway không.

### 6.3. Ví dụ ứng viên bypass yêu cầu đăng nhập

Giả sử ANON gọi:

~~~http
GET /api/reports/export/latest HTTP/1.1
Host: app-staging.example.test
Accept: application/json
~~~

Và nhận:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"reportId":"REPORT-TEST-01","owner":"test-member-a","status":"ready"}
~~~

Đây là **dấu hiệu cần điều tra**, không tự động là finding có tác động cao. Cần xác minh endpoint đúng là private theo policy, response không phải dữ liệu mẫu công khai, không có SSO/cookie ẩn, không lấy từ cache sai, người gọi thật sự ANON và thông tin trong body không được phép cho khách xem.

Nếu tài liệu test còn có URL tải nội dung riêng, hãy ưu tiên xác minh qua log, test API cô lập và chính sách hơn là thử tải tệp nhạy cảm thật. Không lấy dữ liệu khách hàng thật làm bằng chứng.

### 6.4. Trường hợp mã trạng thái 200 nhưng không phải truy cập

Nhiều SPA trả cùng một HTML shell cho mọi path:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<!doctype html><html><div id="root"></div></html>
~~~

Nếu request tới /api/orders/ORD-A nhận shell HTML như trên, có thể là route fallback hoặc proxy, **không phải bằng chứng đã đọc đơn hàng**. Kiểm tra network của SPA, route xử lý API thực và dữ liệu trả về.

## 7. Truy tìm nguyên nhân ở Spring Security

### 7.1. Phân biệt URL matching và kiểm tra service

Trong Spring Boot/Spring Security, quyền có thể được áp tại nhiều tầng:

- SecurityFilterChain, request matcher, authentication entry point.
- Annotation method security như @PreAuthorize (khi bật và chạy đúng).
- Kiểm tra quyền trong service và truy vấn repository theo user/tenant.
- API gateway/reverse proxy hoặc identity-aware proxy.

**Không có @PreAuthorize tại controller không chứng minh thiếu đăng nhập.** Một filter chain có thể bảo vệ tất cả API. Ngược lại, có @PreAuthorize cũng chưa chứng minh service sẽ kiểm tra đúng quyền đối tượng hoặc annotation thực sự được áp.

### 7.2. Ví dụ cấu hình thiếu kiểm soát

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**", "/auth/**").permitAll()
            // CỐ Ý SAI: mở toàn bộ /api/**, bao gồm tài nguyên private.
            .requestMatchers("/api/**").permitAll()
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()));
    return http.build();
}
~~~

Nếu cấu hình được áp trên route đó, request không có token vẫn có thể qua **quy tắc authorizeHttpRequests cho /api/**, tùy các filter và chính sách khác. Bảo vệ ở service/gateway có thể vẫn từ chối request; đây là **ứng viên cấu hình sai**, cần đối chiếu runtime.

### 7.3. Cấu hình minh họa phù hợp hơn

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
            .requestMatchers("/auth/login").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(withDefaults()));
    return http.build();
}
~~~

Giả định ở đây là API sử dụng **JWT bearer token được xác minh bởi Spring Security**; cấu hình issuer/key và dependencies được triển khai riêng. Đoạn mã chỉ minh họa quy tắc route, **không phải cấu hình đầy đủ cho mọi ứng dụng**.

Ý nghĩa:

1. GET /public/** được mở theo hợp đồng; các method khác ở path này không tự được cấp phép.
2. Đường đăng nhập public được nêu rõ, nhưng cần bảo vệ chống lạm dụng và các bước bảo mật khác.
3. /api/admin/** yêu cầu role ADMIN trước quy tắc tổng quát /api/**.
4. Những route /api/** khác yêu cầu authentication.
5. Những request không khớp bị từ chối theo chính sách default-deny.

**Thứ tự matcher rất quan trọng** vì quy tắc cụ thể nên đứng trước quy tắc tổng quát. Nhưng phải kiểm tra cả **nhiều SecurityFilterChain**, securityMatcher, context path, phương thức HTTP, dispatcher và reverse proxy. Một chain khác có mức ưu tiên cao hơn hoặc một route khác có thể thay đổi hành vi thực tế.

### 7.4. CSRF, session và loại client

Không nên thêm lời khuyên “tắt CSRF để dễ kiểm thử”. Với ứng dụng dùng cookie phiên được browser tự gửi, CSRF là một lớp bảo vệ quan trọng cho các hành động thay đổi trạng thái. Với API bearer token không tự đính kèm theo chính sách của browser, threat model có thể khác. **Cấu hình CSRF phải dựa trên cơ chế xác thực thực tế và loại client**, không dựa vào việc test POST bị 403.

Khi cần đánh giá endpoint có đăng nhập hay không, trước tiên dùng **GET an toàn** hoặc integration test được thiết kế để tránh nhầm chặn CSRF với chặn authentication.

### 7.5. Phân quyền theo đối tượng vẫn cần lớp riêng

Ngay cả khi /api/orders/{id} yêu cầu đăng nhập, nếu service chỉ gọi findById(id) mà không kiểm tra owner hoặc tenant, người dùng đã đăng nhập có thể đọc đơn của người khác. Ví dụ một thiết kế service:

~~~java
@GetMapping("/api/orders/{id}")
ResponseEntity<OrderDto> getOrder(
        @PathVariable UUID id,
        Authentication authentication) {
    String subject = authentication.getName();
    return orderService.findForOwner(id, subject)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
}
~~~

Đoạn trên **giả định findForOwner kiểm tra quyền sở hữu đúng trong tầng service/repository**. Người reviewer phải đọc phần triển khai đó; không dựa vào tên hàm để kết luận an toàn. Tuy nhiên, bài này ưu tiên kiểm chứng **ANON bị từ chối trước khi tới chức năng riêng tư**.

## 8. Những nơi dễ bỏ sót khi tìm chức năng không yêu cầu login

| Bề mặt | Tình huống | Cách kiểm tra |
|---|---|---|
| REST controller | Một route thiếu matcher, method khác có policy khác | So method + path trong source và runtime |
| GraphQL | HTTP POST tới /graphql được mở nhưng resolver có dữ liệu private | Kiểm tra quyền ở từng operation/field theo policy, không chỉ endpoint /graphql |
| WebSocket | Handshake hoặc message sau khi kết nối | Kiểm tra authentication lúc kết nối và quyền xử lý message |
| File download | URL file/private object được trả qua CDN | Kiểm tra signed URL, TTL, origin policy và quyền dữ liệu |
| Static export | File nhạy cảm được chép vào thư mục static public | Review pipeline lưu trữ và response khi ANON |
| API version cũ | /api/v1/export vẫn triển khai | Đối chiếu route và bản phát hành hiện hành |
| Gateway rewrite | Public path khác controller path | Kiểm tra ánh xạ public → backend |
| Actuator/metrics | Endpoint vận hành lộ thông tin nội bộ | So exposure với policy; health tối thiểu có thể public |
| Webhook | Callback không có user session | Xác minh chữ ký, replay protection hoặc cơ chế machine auth được yêu cầu |
| Admin dashboard | UI ẩn menu nhưng API không kiểm tra role | Test request trực tiếp bằng ANON/MEMBER trong phạm vi |
| Tác vụ bất đồng bộ | ANON kích hoạt job qua 202 | Quan sát job/test event bằng dữ liệu giả, không suy từ status 202 |

Một API có thể không hiện trong navigation, nhưng vẫn thuộc **bề mặt kiểm thử** nếu có trong source, OpenAPI, gateway hoặc contract và đã được phê duyệt. Trái lại, route tìm thấy trong source nhưng chưa triển khai ở staging phải được ghi là **CANDIDATE/BLOCKED**, không coi là lỗ hổng runtime.

## 9. OWASP ZAP: thiết lập lượt quét thực sự ẩn danh

### 9.1. Context và account

Trong ZAP, tổ chức tối thiểu hai luồng riêng:

1. **Anonymous:** không dùng user/session/token đã cấp; kiểm tra các trang public và hành vi từ chối chức năng private.
2. **Authenticated đối chứng:** dùng tài khoản test hợp lệ để chứng minh cùng chức năng hoạt động đúng khi có quyền.

Với môi trường nhiều vai trò có thể thêm MEMBER, ADMIN và tài khoản ở tenant khác, nhưng **không trộn traffic của các danh tính** khi kết luận về ANON. ZAP có các khái niệm context, user, authentication method, session management và logged-in/logged-out indicator; cách cấu hình và Automation Framework phụ thuộc phiên bản và add-on.

**Context phải giới hạn host/path trong phạm vi được phép.** Luồng login có thể chuyển hướng tới identity provider ngoài host; việc dùng IdP để xác thực theo hợp đồng không tự cho phép spider/active scan IdP.

### 9.2. Các bước thiết lập kiểm tra ẩn danh

1. Tạo một context chỉ chứa scheme/host/base path được phê duyệt.
2. Dùng browser profile riêng hoặc ZAP request không kèm session từ người dùng cũ.
3. Trong History, kiểm tra Cookie, Authorization và những header mà proxy có thể tự gắn; **che giá trị bí mật trong bằng chứng**.
4. Gửi một request tới endpoint được policy yêu cầu login, ví dụ GET /api/me, xác minh server từ chối ANON.
5. Khám phá tài nguyên công khai an toàn; đối chiếu với OpenAPI để biết các private route chưa được spider chạm tới.
6. Với private route thuộc phạm vi, chạy phép thử cụ thể đã review, không mở active scan tùy ý trên POST/xóa dữ liệu.
7. Đọc request và **response trước redirect**; tránh tính 200 của login như dữ liệu API.
8. Dùng account test có quyền thực hiện đối chứng, rồi ghi kết quả riêng theo vai trò.

### 9.3. Phân biệt passive và active scan

**Passive scan** phân tích traffic đã thu; nó không tự sinh payload bổ sung như active scan, nhưng crawler/browser cung cấp traffic vẫn có thể gây tác động thực. **Active scan** có thể gửi nhiều biến thể input và chạm chức năng tạo/sửa/xóa, không phù hợp cho một endpoint nhạy cảm nếu chưa có phép thử riêng.

Để kiểm tra một chức năng **có cần đăng nhập không**, thường chỉ cần request dựa trên ma trận policy và đối chứng được quan sát rõ. Không cần fuzzing hàng loạt, brute force, session hijacking hay thử đăng nhập sai liên tục.

### 9.4. Một phép thử CLI read-only (chỉ trên staging được cho phép)

~~~bash
# Ví dụ minh họa: không có Authorization, không dùng cookie jar.
curl --silent --show-error --include --max-time 10 \
  "https://app-staging.example.test/api/me"
~~~

Theo mặc định lệnh trên không thêm tùy chọn -L để tự theo redirect. Tuy nhiên, cần kiểm tra cấu hình curl của môi trường runner và proxy để không có chứng thực tự gắn. Trên nhiều hệ thống, response đúng có thể là 401/302/403 thay vì một mã duy nhất; đối chiếu policy và body.

Không đưa token hoặc cookie thật vào lệnh minh họa, pipeline log hoặc terminal history. Nếu phải dùng đối chứng đã đăng nhập, cấp secret từ hệ thống quản lý CI và che toàn bộ trace trước khi chia sẻ.

## 10. Xác minh chức năng có thực sự được thực hiện

### 10.1. Truy cập “thành công” là gì?

Với **GET /api/me**, thành công nghĩa là trả thông tin danh tính mà policy yêu cầu bảo vệ. Với **POST /api/orders**, thành công có thể là tạo đơn; response HTTP 202 mới chỉ nói một tác vụ được nhận. Với **DELETE**, thành công có thể là dữ liệu đã bị xóa — không được dùng tài liệu thật để thử.

Do đó mỗi ca phải có **điều kiện thành công nghiệp vụ**:

| Hành động | Quan sát cần có | Điều không đủ |
|---|---|---|
| Đọc hồ sơ | Body chứa dữ liệu private đúng fixture | Chỉ status 200 |
| Tải file riêng | Dữ liệu file giả thuộc user test | Chỉ header Content-Type |
| Tạo đơn | Bản ghi test mới xuất hiện, đúng owner và trạng thái | Chỉ response 202 |
| Cập nhật profile | Thay đổi fixture được xác nhận và rollback | Chỉ status 204 |
| Gọi chức năng admin | Job/thao tác thử được thực hiện theo policy | Chỉ đường dẫn /admin phản hồi |

Khi không có quyền thử hành vi ghi, giữ trạng thái **NOT_RUN hoặc BLOCKED_SCOPE** cho phép thử đó. Đọc source và review policy vẫn có ích nhưng không được đổi thành “DAST đã xác minh thành công”.

### 10.2. Bộ nhớ đệm có thể gây lộ dữ liệu

Một API private có thể được backend bảo vệ đúng nhưng response bị cache/CDN cấu hình sai và trả cho ANON. Khi ANON nhận 200 với dữ liệu riêng, cần xem:

- Response có đến từ origin hay cache?
- Cache key có phân biệt người dùng, session, Authorization hoặc tenant khi cần không?
- Có header Cache-Control phù hợp với dữ liệu nhạy cảm không?
- Test data có chắc không phải mẫu public?
- Request ANON có mang cookie/SSO ẩn không?

**Không khẳng định chỉ có lỗi backend authorizeHttpRequests** khi bằng chứng cho thấy vấn đề có thể nằm ở cache. Nhưng về tác động, dữ liệu private được cung cấp cho ANON vẫn là điều cần xử lý theo chính sách.

### 10.3. Gateway và đường đi thay thế

Một API có thể được bảo vệ ở gateway nhưng backend service ở một origin khác có cấu hình khác. Không tự quét địa chỉ backend không được phê duyệt; thay vào đó yêu cầu người sở hữu xác minh kiến trúc ingress và cấu hình network. Nếu có đường công khai hợp lệ khác tới cùng handler, mỗi origin/path phải được xét theo phạm vi và policy riêng.

## 11. SAST: tìm các vùng dễ cấu hình public ngoài ý muốn

### 11.1. Rule Semgrep cú pháp để tìm nơi dùng permitAll

Ví dụ rule Java:

~~~yaml
rules:
  - id: spring-security-permit-all-review
    languages: [java]
    severity: INFO
    message: >-
      Quy tắc permitAll cần đối chiếu với danh sách route công khai đã duyệt.
      Kiểm tra matcher, thứ tự, chain và profile triển khai.
    pattern: $AUTH.requestMatchers(...).permitAll()
~~~

**Đây là rule rà soát cú pháp**, không phải rule khẳng định lỗ hổng. Nó có thể không khớp mọi biểu thức Spring Security, đặc biệt lambda/DSL và các cách ghép chaining khác; cần viết fixture, chạy và điều chỉnh theo phiên bản Semgrep/Spring Security thực tế. Một route public hợp lệ cũng được phép dùng permitAll.

Không được suy:

> Có permitAll trong code nên ứng dụng có lỗ hổng.

Cần kiểm tra **matcher nào được mở**, có route private bên trong phạm vi đó không, cấu hình có hoạt động ở bản deploy đang xét hay không và có kiểm soát bổ sung ở tầng khác không.

### 11.2. CodeQL và phân tích liên hàm

CodeQL có thể hỗ trợ phân tích route, annotation, lời gọi service, dữ liệu đi từ request tới sink hoặc các mẫu thiếu kiểm soát tùy query/security suite được chạy. Nhưng một truy vấn SAST **không tự chứng minh điều kiện đăng nhập/role của mọi đường runtime**.

Trong review mã hãy kiểm tra:

- SecurityFilterChain nào áp dụng cho request sau khi xét securityMatcher và order?
- Request matcher dùng path, HTTP method và các điều kiện nào?
- Một cấu hình permitAll có bị đặt quá rộng, hay chỉ áp cho public route?
- Method security có được bật và thực thi đúng tại service không?
- Service/repository có kiểm tra quyền đối tượng khi query dữ liệu riêng không?
- Có nhiều profile/deployment được cấu hình khác nhau không?
- Gateway có thêm hoặc bỏ kiểm soát ở đường public thực tế không?

**Semgrep/CodeQL giúp khoanh vùng điều cần review; DAST xác minh hành vi ở bản triển khai.** Một kết quả 0 finding không chứng minh mọi chức năng private đều yêu cầu login, đặc biệt khi scanner chưa khám phá đủ route hoặc chỉ thấy trang login.

### 11.3. Kết nối kết quả SAST và DAST

~~~text
SAST tìm @GetMapping("/api/reports/export")
        +
SAST tìm SecurityFilterChain có requestMatchers("/api/**").permitAll()
        |
        v
Đặt giả thuyết: export có thể mở cho ANON
        |
        v
Đối chiếu bản deploy, gateway, service guard và ma trận policy
        |
        v
DAST đọc-only/fixture riêng được phê duyệt
        |
        v
Xác minh có thực thi chức năng không; triage theo bằng chứng
~~~

**Cảnh giác với sai khác phiên bản:** Code được phân tích ở commit mới hơn staging có thể chứa route chưa deploy; hoặc staging còn route cũ mà source branch hiện tại đã xóa. Luôn gắn bằng chứng với revision của artifact kiểm thử.

## 12. Unit/integration test kiểm tra anonymous trong Spring Boot

### 12.1. Viết test hồi quy theo policy

Với một API đã được cấu hình **bearer JWT** và dự kiến trả 401 khi anonymous, có thể tạo test tích hợp Spring Security:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class AnonymousAccessTest {
    @Autowired MockMvc mvc;

    @Test
    void anonymousCannotReadPrivateProfile() throws Exception {
        mvc.perform(get("/api/me"))
           .andExpect(status().isUnauthorized());
    }

    @Test
    void anonymousCanReadPublicCatalog() throws Exception {
        mvc.perform(get("/public/products"))
           .andExpect(status().isOk());
    }

    @Test
    void memberWithTokenCanReadProfile() throws Exception {
        mvc.perform(get("/api/me").with(jwt().jwt(jwt ->
                 jwt.subject("test-member-a"))))
           .andExpect(status().isOk());
    }
}
~~~

Các test trên minh họa **cấu trúc kiểm tra**. Trong dự án thật:

- Cần dependencies Spring Security Test, JWT resource server và cấu hình context đầy đủ.
- Test public cần dữ liệu fixture và route thực tế; không suy mọi dự án dùng /public/products.
- Khi dùng jwt() của Spring Security Test, authentication trong MockMvc thường được **mô phỏng**. Nó không chứng minh chữ ký JWT, issuer/audience hoặc gateway đã xác minh đúng trong deployment.
- Nếu ứng dụng session web có redirect login, test ANON phải dùng matcher phản ánh policy (ví dụ 3xx và Location), không cứng nhắc luôn 401.
- Chỉ status 200 của tài khoản hợp lệ chưa đủ kiểm tra nội dung thuộc user test; nên assert body và quyền dữ liệu trong test chuyên biệt.

**Mục đích test:** tạo kiểm tra hồi quy nhanh cho yêu cầu login tại route. DAST bổ sung xác minh trên bản chạy có network, reverse proxy và session/token thực.

### 12.2. Ma trận kiểm tra role cho API admin

Ví dụ pseudocode để chuyển policy thành test:

~~~text
assert GET /api/admin/reports with ANON -> denied
assert GET /api/admin/reports with MEMBER_TEST -> denied
assert GET /api/admin/reports with ADMIN_TEST -> allowed
assert GET /api/me with ANON -> denied
assert GET /api/me with MEMBER_TEST -> own account
~~~

Ở đây **denied** phải được so với behavior được hợp đồng quy định, không chỉ kiểm tra “không có exception”. Nếu API trả 200 với JSON {"error": "forbidden"}, cần đánh giá cả code và body để phát hiện kết quả không phù hợp hợp đồng.

## 13. Các trường hợp dễ làm DAST báo sai

### 13.1. False positive: tưởng ANON thực hiện được chức năng

| Quan sát | Vì sao có thể sai | Phép xác minh |
|---|---|---|
| GET /private trả 200 | SPA shell hoặc login HTML | Kiểm tra Content-Type, body và router thực |
| API trả hồ sơ user dù “không đăng nhập” | Client vẫn có cookie/session SSO | Kiểm tra request headers và identity checkpoint |
| API trả 200 nhưng dữ liệu giống nhau | Nội dung thực sự public | Đối chiếu policy và phân loại dữ liệu |
| Crawler nhận 200 sau 302 | Đã theo redirect đến /login | Ghi từng bước chuyển hướng |
| API trả 202 | Job mới được nhận, chưa chắc chạy | Xem job fixture và log được phép |
| Response private xuất hiện từ cache | Có thể là lộ cache, không phải auth của handler | Kiểm tra cache key/origin, vẫn đánh giá tác động rò rỉ |

### 13.2. False negative: tưởng private route được bảo vệ

| Quan sát | Nguyên nhân có thể | Việc cần làm |
|---|---|---|
| 401 tại /api/me | Chỉ một route được bảo vệ | Lập danh mục method/path riêng |
| 403 ở POST | Có thể là CSRF/WAF | Đối chiếu tầng chặn, không suy đã kiểm tra authentication |
| 404 từ gateway | Có thể sai host/base path | Đối chiếu deployment và route mapping |
| Spider không tìm được API export | API không có link HTML | Đọc OpenAPI/source và thử theo scope |
| 429 khi quét nhiều request | Rate limiting che hành vi ứng dụng | Giảm tốc và ghi ca BLOCKED |
| Session mất giữa scan | Request sau đó có bối cảnh khác kế hoạch | Ghi thời điểm mất phiên và tách kết quả |

Một lỗi chưa tái hiện được do thiếu quyền, thiếu route hoặc mất môi trường **không tự là false positive** của cảnh báo SAST. Với DAST, mức chắc chắn phải bám vào endpoint, method và session thực sự được kiểm thử.

## 14. Triage và báo cáo kết quả có bằng chứng

### 14.1. Phân loại đề xuất

| Trạng thái | Ý nghĩa |
|---|---|
| PASS | Hành vi của ca test đúng policy, có bằng chứng request/response hợp lệ |
| FAIL | Hành vi khác policy, cần finding hoặc điều tra theo mức ảnh hưởng |
| BLOCKED_AUTH | Không thể thực hiện phép thử với danh tính dự kiến |
| BLOCKED_SCOPE | Chưa có quyền thử hành động hoặc host đó |
| BLOCKED_ENV | Môi trường/route/fixture không sẵn sàng |
| INCONCLUSIVE | Đã chạy nhưng bằng chứng không đủ, ví dụ cache/redirect hoặc response chưa rõ |
| NOT_RUN | Chưa thực hiện trong đợt này |

**Không được đưa BLOCKED/INCONCLUSIVE/NOT_RUN vào số PASS.** Nếu một nhóm có 20 ca, 12 PASS, 3 FAIL, 3 BLOCKED và 2 NOT_RUN, tỷ lệ ca có thể đánh giá được là (12 + 3) / 20 = **75%**, không phải 100%. Tỷ lệ này cũng không khẳng định các ca FAIL đã được sửa.

### 14.2. Mẫu hồ sơ finding

~~~yaml
finding_id: DAST-AUTHZ-EXAMPLE-001
service: checkout-staging
revision: "<COMMIT_SHA>"
environment: staging
method: GET
route_template: "/api/orders/{id}"
test_object: "ORD-A"
expected_policy: "Authentication required; owner only"
actual_identity: "ANON; no Authorization or session cookie"
observed:
  status: 200
  content_type: "application/json"
  body_summary: "Synthetic private order for test-member-a"
  redirect_chain: "none"
controls_checked:
  - "Browser cookie jar cleared"
  - "No proxy-added identity header"
  - "Response was not login HTML"
pending_checks:
  - "Confirm response origin/cache path"
  - "Confirm service owner policy"
classification: "NEEDS_SECURITY_REVIEW"
owner: team-orders
recommendation: "Enforce authentication and object permission at server"
~~~

Đây chỉ là **mẫu minh họa**, không phải finding đã xảy ra. Báo cáo thật phải lưu trace đã che secret, không chứa bearer token, Cookie, Set-Cookie, thông tin người dùng thật hoặc file nhạy cảm. Ghi rõ những điều kiện chưa xác minh thay vì bịa kết luận về mức độ nghiêm trọng.

### 14.3. Chứng cứ tối thiểu để xác nhận lỗi không yêu cầu đăng nhập

1. Có **chính sách rõ ràng** rằng chức năng phải yêu cầu chứng thực.
2. Request đã được gửi trong điều kiện **không có chứng thực hợp lệ**, hoặc lớp bảo vệ cụ thể bị bỏ qua bằng đường được phép kiểm tra.
3. Server thực sự **trả dữ liệu private hoặc thực hiện hành động bảo vệ**; không chỉ trả 200 của trang login.
4. Dữ liệu thu được là **fixture riêng**, xác định được không thuộc phạm vi công khai.
5. Có bản deploy, route, method, host, status/body, thời điểm và chứng cứ về lớp phục vụ response.

Sau khi xác nhận, cần xét **khả năng truy cập từ mạng dự kiến, quyền của service, dữ liệu có thể bị ảnh hưởng và biện pháp giảm thiểu** để quyết định severity. Không gắn mức độ “critical” chỉ vì thấy 200.

## 15. Tích hợp SAST và DAST vào CI/CD

### 15.1. Quy trình theo thay đổi route

~~~mermaid
flowchart TD
    A[Pull request thêm/sửa endpoint] --> B[SAST Semgrep/CodeQL và review SecurityFilterChain]
    B --> C[Cập nhật manifest route + method + policy]
    C --> D[Unit/MockMvc test ANON và user hợp lệ]
    D --> E[Deploy staging, tạo fixture]
    E --> F[DAST ANON và đối chứng theo role]
    F --> G[Đối chiếu response, session, cache, gateway]
    G --> H[Triage PASS/FAIL/BLOCKED]
    H --> I[Gate release và lưu bằng chứng]
~~~

Một pipeline tốt nên bắt buộc **route mới phải có chính sách truy cập rõ ràng**. Không tự động cấp phép công khai cho mọi API mới để giảm số test lỗi. Với các route private, có thể áp chính sách mặc định yêu cầu xác thực hoặc từ chối, rồi mở public một cách có chủ đích và được review.

### 15.2. Inventory theo bản phát hành

~~~yaml
application: checkout
environment: staging
revision: "<COMMIT_SHA>"
origin: "https://app-staging.example.test"
routes:
  - method: GET
    path: "/public/products"
    policy: PUBLIC
    anonymous_expected: ALLOWED
  - method: GET
    path: "/api/me"
    policy: LOGIN_REQUIRED
    anonymous_expected: DENIED
  - method: GET
    path: "/api/orders/{id}"
    policy: LOGIN_AND_OBJECT_ACCESS
    anonymous_expected: DENIED
  - method: GET
    path: "/api/admin/reports"
    policy: ADMIN_ONLY
    anonymous_expected: DENIED
excluded_operations:
  - "Real payments"
  - "Delete production records"
report:
  include_auth_state: true
  include_coverage_per_method: true
~~~

Đây là **mẫu manifest chính sách**, không phải YAML chạy trực tiếp được bằng ZAP Automation Framework. Tùy phiên bản ZAP và hệ thống CI, nhóm cần ánh xạ policy vào jobs, context, user, authentication và assertions thực tế.

### 15.3. Đo độ bao phủ đúng mục tiêu

Có thể xác định:

~~~text
Anonymous access coverage =
  số ca endpoint + method trong phạm vi có bằng chứng ANON hợp lệ
  / tổng số ca ANON đã được phê duyệt

Authorization matrix coverage =
  số ca endpoint + method + role + object đã được thực thi hợp lệ
  / tổng số ca trong ma trận phân quyền đã phê duyệt
~~~

Hai chỉ số này **không giống nhau**. Một route GET được kiểm tra ANON nhưng chưa so MEMBER_A/B chưa có coverage phân quyền đối tượng đầy đủ. Nếu 10/15 ca ANON có response hợp lệ, 3 ca bị 429 và 2 ca chưa chạy thì **coverage kiểm thử ANON là 10/15**, không phải 15/15. Kết quả 0 alert khi còn 5 ca chưa kiểm tra không chứng minh toàn bộ route an toàn.

### 15.4. Tiêu chí dừng và hạn chế tác động

Chỉ thử host, endpoint, vai trò và phương thức trong scope. Nếu gateway trả 429, tôn trọng Retry-After và giảm tải; nếu mất phiên, tạm dừng test có xác thực; nếu một hành động ghi có thể tạo dữ liệu thật, chỉ kiểm thử bằng fixture hoặc integration test đã được phê duyệt. Không dùng kỹ thuật dò đường dẫn hàng loạt hoặc thử tăng quyền ngoài phạm vi để làm đầy số liệu coverage.

## 16. Bài thực hành: một chức năng có mở cho ANON không?

**Bối cảnh:** Ứng dụng báo cáo staging có GET /public/reports-summary, GET /api/me, GET /api/reports/{id}, POST /api/reports/export và GET /api/admin/audit. Nhóm có tài khoản MEMBER_A, MEMBER_B, ADMIN_T1 cùng báo cáo giả REPORT-A do MEMBER_A sở hữu. Chỉ GET được phép thử trực tiếp; POST cần integration test cô lập.

### Nhiệm vụ A — Xây chính sách theo phương thức và role

Lập bảng với ANON, MEMBER_A, MEMBER_B và ADMIN_T1 cho từng route. Đánh dấu public, login required, admin-only, object-specific; nêu những giả định nghiệp vụ cần chủ dịch vụ xác nhận trước khi kiểm thử.

### Nhiệm vụ B — Đánh giá bốn response

~~~text
T1 ANON GET /api/me -> 302 /login -> 200 text/html
T2 ANON GET /public/reports-summary -> 200 application/json
T3 ANON GET /api/reports/REPORT-A -> 200 application/json có reportId=REPORT-A
T4 ANON GET /api/admin/audit -> 403 text/html từ WAF
~~~

Hãy phân loại kết quả từng ca: điều gì có thể kết luận, điều gì cần xác minh và trường hợp nào **không đủ chứng minh chức năng đã được bảo vệ đúng**?

### Nhiệm vụ C — Kiểm tra request thực sự ẩn danh

Thiết kế checklist kiểm tra Cookie, Authorization, API key, SSO, proxy identity header và cache. Nếu trình duyệt không đăng nhập nhưng vẫn có cookie SSO hợp lệ, ANON test có hợp lệ không? Đề xuất cách chạy lại bằng profile riêng.

### Nhiệm vụ D — Phân tích nguyên nhân ở Spring

~~~java
@Bean
SecurityFilterChain filters(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/public/**").permitAll()
        .requestMatchers("/api/reports/**").permitAll()
        .requestMatchers("/api/**").authenticated()
        .anyRequest().denyAll());
    return http.build();
}
~~~

Chỉ ra cấu hình nào có thể mở nhầm REPORT-A. Vì sao vẫn phải xem những chain khác, gateway, quyền service và bản deploy trước khi khẳng định có lỗ hổng runtime? Đề xuất một quy tắc route phù hợp hơn.

### Nhiệm vụ E — Lập test hồi quy và coverage

Đề xuất ít nhất hai ca ANON, hai ca đăng nhập hợp lệ và một ca khác role/object. Có 24 ca tổng cộng, 15 PASS, 3 FAIL, 4 BLOCKED_SCOPE và 2 NOT_RUN. Tính tỷ lệ ca có bằng chứng hợp lệ; giải thích vì sao những ca chưa chạy không được tính là PASS.

### Gợi ý đáp án

1. **A:** /public/reports-summary là public theo hợp đồng; /api/me yêu cầu login; /api/reports/{id} yêu cầu login + quyền báo cáo; /api/admin/audit chỉ ADMIN; POST export có điều kiện quyền và giới hạn tác động.
2. **B:** T1 không chứng minh truy cập /api/me thành công; 200 thuộc /login. T2 có thể đúng policy. T3 là ứng viên bypass nếu REPORT-A thật sự private, request ANON và response không do cache/SSO. T4 WAF từ chối nhưng không tự chứng minh backend kiểm tra quyền; cần đối chứng theo môi trường được phép.
3. **C:** Có SSO hợp lệ thì không phải ANON thật sự; dùng profile/cookie jar riêng và kiểm chứng request không có credential.
4. **D:** matcher /api/reports/**.permitAll() có thể quá rộng. Nên yêu cầu authentication cho /api/reports/** và dùng kiểm tra owner ở service. Cần xem security chain, gateway, profile và đường thực thi.
5. **E:** Ca có thể đánh giá được = 15 + 3 = 18; tỷ lệ **18/24 = 75%**. Sáu ca BLOCKED/NOT_RUN phải được giao xử lý, không chứng minh chức năng an toàn.

**Tiêu chí hoàn thành:** Phân biệt rõ **public hợp lệ**, **ANON bị từ chối**, **ANON thực hiện được chức năng private**, và **chưa đủ bằng chứng**; không nhầm login 200 thành dữ liệu API; có test quyền bằng dữ liệu giả và tính coverage chính xác.

## 17. Checklist kiểm thử truy cập khi chưa đăng nhập

- [ ] Đã có chính sách public/private cho mỗi route + HTTP method.
- [ ] Đã xác nhận host, môi trường, revision, tài khoản và dữ liệu giả.
- [ ] Request ANON không chứa session cookie, Authorization hoặc credential ẩn khác.
- [ ] Đã xét khả năng SSO/gateway tự gắn danh tính và cache trả nhầm dữ liệu.
- [ ] Đã đọc chuỗi redirect, Content-Type, body, nguồn response và URL cuối.
- [ ] Không kết luận từ một mã 200, 302, 401, 403 hoặc 404 đơn lẻ.
- [ ] Có đối chứng với tài khoản được cấp quyền khi cần.
- [ ] Không gộp kiểm thử login với role authorization và object authorization.
- [ ] Đã xét HTTP method khác GET và chức năng không xuất hiện trên UI.
- [ ] Không tự thử tác vụ tạo/sửa/xóa dữ liệu ngoài phạm vi được phê duyệt.
- [ ] Đã đối chiếu SecurityFilterChain, thứ tự matcher, profile và gateway với bản chạy.
- [ ] Đã xem quyền service/repository thay vì chỉ đọc annotation tại controller.
- [ ] Đã lưu request/response đã làm sạch, điều kiện danh tính và policy gốc.
- [ ] Đã phân loại PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT_RUN đúng bằng chứng.
- [ ] Đã có test hồi quy ở tầng unit/integration và DAST cho các route private quan trọng.
- [ ] Có người chịu trách nhiệm cho route chưa kiểm tra và chênh lệch giữa source/spec/runtime.

## Tổng kết

**Kiểm thử truy cập chức năng khi chưa đăng nhập** không chỉ là mở một URL và nhìn mã trạng thái. Cần có **chính sách quyền rõ ràng**, một request thật sự không mang credential, bằng chứng chức năng được thực hiện hoặc bị từ chối, và đối chứng với tài khoản test đúng vai trò. Trang login trả 200, gateway trả 403, route trả 404 hoặc cache phục vụ response đều có thể làm sai lệch kết luận nếu chỉ nhìn status. OWASP ZAP giúp thu request/response và xác minh hành vi runtime; Semgrep/CodeQL cùng review Spring Security giúp điều tra cấu hình matcher, nguồn dữ liệu và các lớp kiểm soát. Khi đưa vào CI/CD, hãy quản lý ma trận **endpoint + method + identity + object**, tách rõ các ca BLOCKED/INCONCLUSIVE và không gọi “0 alert” là bảo đảm an toàn cho những chức năng chưa được kiểm thử.
