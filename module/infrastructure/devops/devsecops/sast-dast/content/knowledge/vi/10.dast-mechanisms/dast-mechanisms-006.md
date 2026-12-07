# Kiểm thử có xác thực và không có xác thực

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **DAST không có xác thực** (unauthenticated/anonymous) và **DAST có xác thực** (authenticated), biết mỗi cách nhìn thấy bề mặt nào của ứng dụng.
- Giải thích sự khác nhau giữa **xác thực danh tính**, **quản lý phiên**, **phân quyền theo vai trò/đối tượng** và kiểm thử các cơ chế này.
- Thiết lập kế hoạch kiểm thử theo người dùng, vai trò, endpoint và phương thức HTTP, bao gồm kiểm thử **âm tính** khi không có quyền.
- Nhận ra lỗi mất phiên, chuyển hướng tới trang đăng nhập, token hết hạn, xử lý CSRF hoặc đăng nhập thất bại khiến báo cáo OWASP ZAP sai lệch.
- Đọc bằng chứng request/response, xác minh cảnh báo SAST bằng Semgrep/CodeQL khi phù hợp và đưa kết quả DAST có kiểm soát vào CI/CD.

## 1. Hai góc nhìn của DAST đối với cùng một ứng dụng

Trong module **DEVSECOPS_SAST_DAST**, **DAST** (Dynamic Application Security Testing) tác động hoặc quan sát ứng dụng **đang chạy** thông qua giao diện mà công cụ có thể truy cập. **SAST** (Static Application Security Testing), với Semgrep và CodeQL, phân tích mã nguồn hoặc biểu diễn mã để tìm cấu trúc và luồng dữ liệu có nguy cơ. Hai kỹ thuật bổ sung cho nhau: DAST quan sát hành vi ở một cấu hình và danh tính cụ thể; SAST có thể tìm đường mã mà DAST chưa chạm tới.

Ở DAST, danh tính của client quyết định rất nhiều đến những gì công cụ quan sát:

- **Không có xác thực:** scanner gửi request như khách chưa đăng nhập, không có session/token hợp lệ. Nó có thể kiểm tra trang công khai, endpoint đăng nhập, một số chức năng khôi phục tài khoản, API public và phản hồi từ đường dẫn bảo vệ.
- **Có xác thực:** scanner sử dụng phiên/tài khoản thử nghiệm đã được cho phép để truy cập những chức năng tương ứng với **quyền của tài khoản đó**, chẳng hạn hồ sơ cá nhân, đơn hàng, trang nội bộ hoặc API quản trị.

Hai cách kiểm thử **không thay thế nhau**. Chạy DAST với tài khoản quản trị có thể giúp khám phá nhiều chức năng nhưng không tự chứng minh các chức năng đó được chặn khi gọi từ tài khoản thường. Ngược lại, việc scanner ẩn danh nhận 401/403 không chứng minh dữ liệu chỉ được trả về cho đúng người sở hữu sau khi đăng nhập.

**Ví dụ:** Sản phẩm bán hàng có trang danh mục công khai, giỏ hàng cho MEMBER và giao diện quản lý đơn cho ADMIN. Khi không đăng nhập, ZAP chỉ nhìn thấy trang danh mục và trang login. Khi đăng nhập MEMBER, nó có thể đi qua luồng giỏ hàng. Khi đăng nhập ADMIN, nó có thể xem trang quản trị. Muốn biết một MEMBER có truy cập nhầm chức năng ADMIN không, phải có **phép thử quyền cụ thể** giữa các danh tính, không chỉ đọc danh sách trang đã crawl.

### 1.1. Xác thực khác với phân quyền

| Khái niệm | Câu hỏi | Ví dụ | Sai lầm thường gặp |
|---|---|---|---|
| Authentication | Người gọi là ai, đã chứng minh danh tính chưa? | Session cookie/JWT hợp lệ | Coi mọi người đăng nhập đều có cùng quyền |
| Session management | Danh tính được duy trì qua các request như thế nào? | Cookie, bearer token, refresh token | Scanner mất phiên nhưng báo đã quét chức năng đăng nhập |
| Authorization | Người này được thực hiện hành động nào trên tài nguyên nào? | MEMBER chỉ đọc đơn của mình | Thấy status 200 là cho rằng kiểm tra quyền đã đúng |
| Authentication testing | Có thể vào chức năng cần đăng nhập khi chưa xác thực không? | GET /api/me khi không có session | Chỉ kiểm tra trang HTML, bỏ qua API thực |
| Authorization testing | Vai trò hoặc chủ sở hữu khác có được truy cập trái phép không? | MEMBER A thử xem đơn của MEMBER B trong môi trường test | Dùng một tài khoản để kết luận mọi phân quyền |

Một session **hợp lệ** chỉ cho biết danh tính; việc một người có quyền đọc hay sửa bản ghi còn phụ thuộc vai trò, tenant, quyền trên đối tượng, trạng thái nghiệp vụ và các chính sách khác.

## 2. Phạm vi nhìn thấy của hai kiểu kiểm thử

| Bề mặt | Không xác thực | Có xác thực | Điều cần kiểm chứng |
|---|---|---|---|
| Trang giới thiệu, catalog công khai | Thường truy cập được | Thường truy cập được | Không vô tình buộc đăng nhập đối với public API; phản hồi có lộ dữ liệu không |
| Login, đăng ký, quên mật khẩu | Có thể kiểm tra các luồng công khai được phép | Một số luồng có thể đổi hành vi sau đăng nhập | Giới hạn tác động, tránh tạo tài khoản hoặc gửi email thật hàng loạt |
| Trang hồ sơ | Thường bị từ chối hoặc chuyển tới login | Đọc theo tài khoản | Có kiểm tra đúng phiên và quyền sở hữu không |
| API đơn hàng | Có thể thấy 401/403/404 | Chỉ thấy dữ liệu mà vai trò được phép | BOLA/IDOR, kiểm tra quyền theo từng đối tượng |
| Endpoint quản trị | Cần bị chặn với khách | Chỉ vai trò phù hợp được vào | Phân quyền chức năng, không chỉ ẩn menu UI |
| Luồng thay đổi dữ liệu | Có thể bị từ chối | Có thể thao tác nếu được phép | Ràng buộc CSRF, kiểm tra quyền, tác động phụ và dữ liệu thử nghiệm |
| Chức năng ẩn không có liên kết UI | Spider có thể bỏ sót | Spider cũng có thể bỏ sót | Cần danh mục API/OpenAPI và test case độc lập |

**Phạm vi quét** và **phạm vi quyền** phải ghi riêng. Một URL trong allowlist không có nghĩa tài khoản scanner có quyền đọc mọi dữ liệu dưới URL đó. Ngược lại, việc có thông tin đăng nhập không tự tạo quyền quét một host hoặc tenant ngoài phạm vi được phê duyệt.

### 2.1. Có xác thực không phải chỉ là “có cookie”

Một cookie có thể hết hạn, bị ứng dụng bỏ qua hoặc chỉ duy trì trạng thái ẩn danh. Một bearer token có thể hợp lệ nhưng thiếu scope. Một tài khoản có thể đăng nhập xong rồi bị chuyển sang chế độ chờ xác nhận hoặc chọn tenant. Vì thế, mỗi lần scan cần **bằng chứng dương tính rằng chức năng được bảo vệ thực sự mở với danh tính mong muốn**.

## 3. Đọc request/response để nhận biết trạng thái đăng nhập

Giả sử API trả hồ sơ của chính người dùng.

**Request ẩn danh:**

~~~http
GET /api/me HTTP/1.1
Host: app-staging.example.test
Accept: application/json
~~~

Một API có thể phản hồi:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/json

{"error":"authentication_required"}
~~~

Hoặc một ứng dụng web sử dụng session có thể chuyển hướng:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

**Request có xác thực:**

~~~http
GET /api/me HTTP/1.1
Host: app-staging.example.test
Accept: application/json
Authorization: Bearer <REDACTED_TEST_TOKEN>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"userId":"test-member-a","role":"MEMBER"}
~~~

Những message trên chỉ minh họa; ứng dụng có thể dùng session cookie, nhiều mã phản hồi hoặc schema JSON khác. Không lấy **status code đơn lẻ** làm bằng chứng xác thực/phân quyền. Hãy kiểm tra cả body, Content-Type, chuỗi redirect, tài khoản mà server nhận diện và dữ liệu ứng với vai trò.

### 3.1. Những mã thường gây nhầm

| Phản hồi | Ý nghĩa có thể có | Cần làm |
|---|---|---|
| 200 OK | API thành công, trang login HTML hoặc SPA shell | So sánh Content-Type, body và chỉ dấu danh tính |
| 302 Found/303 See Other | Chuyển sang login hoặc trang trung gian | Xem phản hồi **trước khi** công cụ tự theo redirect |
| 401 Unauthorized | Chưa có chứng thực hợp lệ cho tài nguyên | Kiểm tra token/session, WWW-Authenticate và thời hạn |
| 403 Forbidden | Bị từ chối theo chính sách/quyền | Có thể là user thiếu role, WAF chặn hoặc policy khác |
| 404 Not Found | Tài nguyên không tồn tại hoặc chủ động che sự tồn tại | Không suy ra đã kiểm tra quyền đầy đủ; đối chiếu user và ID |
| 429 Too Many Requests | Giới hạn tần suất | Đánh giá scanner có vượt giới hạn được duyệt không |
| 5xx | Lỗi ứng dụng/gateway | Xem log và ảnh hưởng do tải, không tự coi là lỗ hổng xác thực |

**Trường hợp đặc biệt:** Scanner gọi GET /api/me, ứng dụng trả 302 /login, proxy tự theo redirect rồi thấy 200 của trang login. Nếu chỉ nhìn 200 cuối, báo cáo có thể hiểu sai rằng API đã được quét với phiên đăng nhập. **Phải lưu chuỗi redirect và xác minh danh tính thực tế.**

## 4. Các cơ chế xác thực thường gặp khi cấu hình DAST

| Cơ chế | Dấu hiệu trong lưu lượng | Yêu cầu đối với scanner | Nguy cơ vận hành |
|---|---|---|---|
| Form login + session cookie | POST login, Set-Cookie, Cookie ở request sau | Gửi credential test, giữ cookie jar, xác nhận logged-in | CSRF token, cookie hết hạn, logout, session rotation |
| HTTP Basic/Digest | Header Authorization theo challenge | Cung cấp tài khoản test trên TLS, chỉ cho host cho phép | Lộ credential trong log/proxy nếu ghi không đúng |
| Bearer token cho API | Authorization: Bearer ... | Lấy token hợp lệ, gắn vào request API được phép | Token hết hạn, scope sai, refresh thất bại |
| OAuth 2.0/OpenID Connect | Redirect tới identity provider, callback, token | Tái hiện luồng phù hợp với app; xử lý redirect/PKCE và session | MFA, login chéo domain, tài khoản liên kết |
| API key | x-api-key hoặc tham số theo thiết kế | Secret test được cấp, theo hạn mức | Key không gắn user/role; khó kết luận quyền từng đối tượng |
| SSO doanh nghiệp/MFA | Browser login, OTP hoặc xác nhận ngoài | Tài khoản hoặc phương thức kiểm thử đã được duyệt | Luồng không tự động hóa được, account lockout |
| mTLS | Chứng chỉ client trong kết nối TLS | Cấu hình client certificate cho môi trường test | Chứng chỉ có quyền khác nhau; giữ khóa bí mật an toàn |

**Phân biệt thêm:** OAuth 2.0 là một khung ủy quyền; OIDC cung cấp lớp danh tính trên OAuth 2.0. Với client credentials, token thường đại diện cho client/service chứ **không trực tiếp tương đương phiên của một user**. Một access token có scope phù hợp không tự chứng minh mọi bản ghi có thể truy cập đều thuộc đúng người dùng.

Nếu SSO, MFA, CAPTCHA hoặc cơ chế chống bot khiến scanner không thể đăng nhập, hãy thỏa thuận **đường kiểm thử được cho phép**: tài khoản sandbox, staging identity provider hoặc luồng cấp token test chuyên dụng. Không phá hoặc vô hiệu hóa bảo vệ production ngoài phạm vi phê duyệt; khi không tự động hóa được cần ghi rõ khoảng trống.

### 4.1. Phiên và danh tính có thể thay đổi trong lúc quét

Một đợt DAST kéo dài có thể gặp:

- **Idle timeout:** session hết hạn vì không hoạt động.
- **Absolute timeout:** session có thời điểm hết hạn cố định.
- **Refresh/rotation:** cookie hoặc access token được thay sau đăng nhập/refresh.
- **CSRF token:** token phải được lấy từ response thích hợp và gửi lại với request thay đổi trạng thái.
- **Multi-tenant context:** người dùng đã đăng nhập nhưng chưa chọn tổ chức hoặc bị đổi tenant.
- **Logout và account lockout:** spider/active scan vô tình gọi endpoint đăng xuất hoặc gửi login sai nhiều lần.

Scanner cần cơ chế cập nhật phiên, phát hiện logout hoặc vô hiệu hóa token và **dừng hoặc đánh dấu không hợp lệ** phần quét không còn xác thực. Việc tài khoản từng đăng nhập thành công ở đầu bài test không chứng minh mọi request sau đó vẫn có xác thực.

## 5. Thiết kế ma trận danh tính, vai trò và đối tượng

Kiểm thử chỉ với một tài khoản trả lời rất ít câu hỏi phân quyền. Hãy chuẩn bị các danh tính thử nghiệm có quan hệ rõ ràng, ví dụ:

- **ANON:** không gửi chứng thực.
- **MEMBER_A:** chủ đơn ORD-A thuộc tenant T1.
- **MEMBER_B:** chủ đơn ORD-B thuộc cùng tenant T1, không có quyền đối với ORD-A.
- **ADMIN_T1:** quản trị viên của tenant T1, chỉ có quyền mà chính sách đã cấp.
- **MEMBER_T2:** người dùng khác tenant T2, không có quyền trên dữ liệu T1.

Mỗi tài khoản phải được cấp và sử dụng theo phạm vi. Không nên dùng tài khoản khách hàng thực hoặc token admin production.

### 5.1. Ví dụ ma trận kỳ vọng

| Endpoint/hành động | ANON | MEMBER_A | MEMBER_B | ADMIN_T1 | MEMBER_T2 |
|---|---|---|---|---|---|
| GET /public/products | Công khai | Công khai | Công khai | Công khai | Công khai |
| GET /api/me | Từ chối | Hồ sơ A | Hồ sơ B | Hồ sơ admin | Hồ sơ T2 |
| GET /api/orders/ORD-A | Từ chối | Dữ liệu A | Từ chối | Theo chính sách T1 | Từ chối |
| GET /api/orders/ORD-B | Từ chối | Từ chối | Dữ liệu B | Theo chính sách T1 | Từ chối |
| GET /api/admin/users | Từ chối | Từ chối | Từ chối | Theo chính sách T1 | Từ chối |
| POST /api/orders | Từ chối | Chỉ dữ liệu thử A | Chỉ dữ liệu thử B | Theo chính sách | Theo chính sách T2 |

Đây là **kỳ vọng minh họa**, không phải chuẩn áp cho mọi ứng dụng. Các ô “từ chối” có thể dùng 401, 403, 404 hoặc hành vi phù hợp chính sách; điều cần xác minh là không trả dữ liệu hoặc thực hiện thao tác trái quyền. **Phân quyền theo đối tượng (BOLA/IDOR)** xảy ra khi ứng dụng dùng ID do client chọn mà không kiểm tra người đó được phép truy cập đối tượng tương ứng.

### 5.2. Phân biệt phép thử dương và âm

- **Dương:** MEMBER_A gọi GET /api/orders/ORD-A và nhận đúng dữ liệu A. Xác minh chức năng hoạt động trong bối cảnh hợp lệ.
- **Âm:** MEMBER_B gọi cùng URL và bị từ chối. Xác minh kiểm soát quyền trên **đúng đối tượng**.
- **Không có xác thực:** ANON gọi URL tương tự và bị từ chối. Xác minh hàng rào đăng nhập.
- **Khác tenant:** MEMBER_T2 gọi ORD-A và bị từ chối dù đã đăng nhập. Xác minh ranh giới tenant.

Không dùng kết quả của test dương để suy ra test âm sẽ đạt. Cũng không dùng một request bị chặn ở proxy để kết luận backend đã kiểm tra quyền đúng: cần biết lớp nào trả response và liệu có đường gọi khác không.

## 6. Quy trình kiểm thử không có xác thực

### Bước 1 — Xác định bề mặt công khai

Liệt kê host, path, phương thức và API public thuộc phạm vi; phân biệt các trang đăng nhập/đăng ký/khôi phục tài khoản với các endpoint bảo vệ. Đối chiếu cấu hình route, OpenAPI, gateway và danh mục chức năng để tránh bỏ sót endpoint không có link trên UI.

### Bước 2 — Chạy ở trạng thái ẩn danh thật sự

Không tái sử dụng cookie hoặc token còn sót từ test trước. Có thể dùng browser profile riêng hoặc session test đã xóa credential. Kiểm tra một endpoint bảo vệ mẫu trả kết quả “chưa có xác thực” như kỳ vọng.

### Bước 3 — Quan sát phản hồi và sự cố rò rỉ

Với các request an toàn trong phạm vi, xác minh trang công khai không làm lộ dữ liệu riêng, endpoint bảo vệ không trả response nhạy cảm, redirect không dẫn sang host ngoài phạm vi và lỗi không tiết lộ token/chi tiết nội bộ. Không coi 404/403 đơn lẻ là bảo đảm.

### Bước 4 — Ghi rõ giới hạn nhìn thấy

Nếu anonymous spider chỉ khám phá được /, /login, /catalog và /api/health, ghi đúng bốn nhóm tài nguyên đã chạm tới. Không kết luận toàn bộ /api/orders hoặc khu vực admin đã được kiểm thử đủ. Hãy giữ danh sách chức năng chưa truy cập được để chuyển sang kiểm thử có xác thực.

## 7. Quy trình kiểm thử có xác thực

### Bước 1 — Chuẩn bị tài khoản và dữ liệu giả

Tạo tài khoản test theo vai trò và tenant cần xác minh. Chuẩn bị các bản ghi tài nguyên có quan hệ sở hữu rõ ràng (đơn A, đơn B). Người phê duyệt phải đồng ý với host, khung giờ, phạm vi hành vi và tác động. Với luồng tạo/sửa/xóa, chỉ dùng dữ liệu thử và có cách dọn dẹp.

### Bước 2 — Thực hiện đăng nhập hoặc cấp token thử nghiệm

Theo luồng mà ứng dụng hỗ trợ: form login, API token, OIDC hoặc cơ chế khác. Xác minh token/cookie thuộc **đúng danh tính** và đúng môi trường; không gửi credential qua HTTP không mã hóa hoặc lưu vào source/config công khai.

### Bước 3 — Kiểm tra phiên đã thực sự đăng nhập

Gọi một endpoint yêu cầu xác thực và trả về danh tính, ví dụ GET /api/me. So sánh response với user test dự kiến, role và tenant. Tiêu chí “đã đăng nhập” nên bao gồm **dữ liệu đặc trưng của tài khoản**, không chỉ chuỗi chung “Logout” xuất hiện trong giao diện.

### Bước 4 — Khám phá chức năng theo từng vai trò

Với mỗi vai trò, giới hạn scanner trong context/allowlist, sử dụng session tương ứng và lập danh sách URL/phương thức thực sự chạm tới. Lưu phân biệt trang, API và request tự động từ SPA; có endpoint chỉ được gọi khi chạy tương tác cụ thể hoặc import OpenAPI.

### Bước 5 — Thử kiểm tra quyền theo ma trận

Gửi request hợp lệ với tài nguyên của chính tài khoản, sau đó thử tài nguyên giả của tài khoản khác **trong dữ liệu thử nghiệm**. Đối chiếu status, body, thao tác phía server và log. Với hành động thay đổi trạng thái, cần test chuyên biệt có rollback/dọn dữ liệu thay vì để active scanner tự phát sinh nhiều giao dịch.

### Bước 6 — Giám sát thời hạn phiên

Sau từng nhóm test, xác minh lại /api/me hoặc chỉ dấu logged-in được cấu hình. Nếu session hết hạn, tách rõ các kết quả trước và sau thời điểm mất phiên, phục hồi hoặc đánh dấu chưa thực hiện. Đừng trộn request anonymous sinh ra sau logout vào báo cáo authenticated rồi coi là đã kiểm tra mọi route.

### Bước 7 — Triage và đối chiếu bằng chứng

Phân loại finding theo **account/role/tenant, method, endpoint, test data, thời điểm, session validity, bản triển khai**. Nếu cần kiểm tra nguyên nhân, đối chiếu logic xác thực/phân quyền trong mã và cấu hình gateway/framework bằng Semgrep/CodeQL hoặc review mã.

## 8. Cấu hình DAST có xác thực với OWASP ZAP

ZAP có thể hoạt động như proxy để quan sát lưu lượng, spider/khám phá và chạy các phép kiểm tra tùy chế độ. Việc dùng ZAP cho ứng dụng đã đăng nhập cần quản lý nhiều khái niệm riêng:

1. **Context:** ranh giới URL và phần ứng dụng được phép kiểm thử; khai báo include/exclude, tránh crawl ra host/đường dẫn ngoài phạm vi.
2. **Authentication method:** cách lấy hoặc tái tạo phiên đăng nhập, chẳng hạn form, script hoặc browser-based flow tùy hệ thống và phiên bản công cụ.
3. **Session management:** cách ZAP gửi cookie, token hoặc trạng thái được server yêu cầu cho các request tiếp theo.
4. **Users:** danh tính thử nghiệm và credential/secret tương ứng; có thể có nhiều role.
5. **Logged-in/logged-out indicators:** dấu hiệu **đủ đáng tin** để nhận biết scanner còn giữ đúng phiên hay đã bị chuyển sang trang đăng nhập.
6. **Scan user/identity:** mỗi hoạt động khám phá/kiểm tra phải dùng đúng account được chọn; không suy ra mọi scanner job tự dùng phiên đã thấy trong trình duyệt.

Các chức năng thực tế của ZAP và cú pháp Automation Framework có thể thay đổi giữa các phiên bản/add-on. Trước khi chạy CI, hãy xác minh loại authentication và session management được môi trường ZAP cài đặt hỗ trợ; **không đưa credential thật vào file cấu hình commit lên Git**.

### 8.1. Một lượt kiểm tra cấu hình ZAP

Theo thứ tự:

1. Kiểm tra context chỉ chứa những host/path được phê duyệt.
2. Thử đăng nhập test user qua proxy hoặc phương thức automation đã cấu hình.
3. Mở History và xác minh request sau đăng nhập có cookie/token đúng; che secret khi lưu bằng chứng.
4. Gửi GET /api/me, đối chiếu user ID/role/tenant và body của API thực. Nếu thấy trang HTML login, cấu hình chưa đạt.
5. Tạo một request ẩn danh tương đương và xác nhận behavior khác theo chính sách.
6. Sau một khoảng hoạt động, gọi /api/me lại để phát hiện token hết hạn/đổi session.
7. Thực hiện khám phá và quét **đã được duyệt** theo user, rồi kiểm tra trong kết quả thực tế có URL, method và account như kế hoạch hay không.

Với **SPA** hoặc OAuth/OIDC, luồng login có thể có redirect, popup, JavaScript, CSRF token, PKCE và trạng thái trình duyệt. Trong trường hợp này, một HTTP form đơn giản có thể không tái tạo đủ. Cần dùng phương pháp browser/script thích hợp hoặc cơ chế cấp token test được phê duyệt; nếu không đạt, báo trạng thái bị chặn và không nhận là đã quét authenticated.

### 8.2. Chỉ dấu login/logout phải chắc chắn

**Chỉ dấu yếu:** response có status 200 hoặc body chứa chữ Welcome.

**Chỉ dấu tốt hơn:** GET /api/me trả JSON định dạng kỳ vọng, userId khớp tài khoản đã cấu hình, role/tenant phù hợp, session vẫn được chấp nhận. Chỉ dấu logout có thể là 401 của API hoặc redirect tới login **kèm kiểm tra chuỗi redirect**, không chỉ một mã 302 bất kỳ.

Cần xem cả những trường hợp app trả 200 kèm JSON error, SPA trả HTML cho mọi route, CDN phục vụ cùng một trang cache hoặc WAF chặn request trước backend. Một chỉ dấu tốt cho bài test này chưa chắc dùng nguyên xi được ở ứng dụng khác.

### 8.3. Quét thụ động và quét chủ động khi đã đăng nhập

**Passive scanning** phân tích các request/response đã được ghi nhận; nhưng quá trình **spider/crawl tạo ra request thật** và có thể kích hoạt chức năng nếu ứng dụng sử dụng GET sai ngữ nghĩa. **Active scanning** có thể gửi payload thử nghiệm, số lượng request lớn, phương thức thay đổi dữ liệu hoặc tác động workflow.

Chỉ chạy active scan trên những endpoint, vai trò và môi trường đã được cho phép; giới hạn tốc độ, thời gian, dữ liệu và hành động. Cần loại trừ hoặc kiểm soát các thao tác gửi email/SMS thật, thanh toán thật, xóa dữ liệu, cập nhật thông tin nhạy cảm, đăng xuất và gọi hệ thống bên thứ ba. Một tài khoản admin giúp tăng quyền của scanner và cũng **tăng mức độ tác động có thể xảy ra**.

## 9. Ví dụ API và cách so sánh trạng thái

Giả sử MEMBER_A sở hữu ORD-A và MEMBER_B sở hữu ORD-B. Dùng ba request sau chỉ trên môi trường test đã được phép:

~~~http
GET /api/orders/ORD-A HTTP/1.1
Host: api-staging.example.test
Accept: application/json
~~~

~~~http
GET /api/orders/ORD-A HTTP/1.1
Host: api-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_A_TOKEN>
Accept: application/json
~~~

~~~http
GET /api/orders/ORD-A HTTP/1.1
Host: api-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_B_TOKEN>
Accept: application/json
~~~

**Mong đợi minh họa:** request đầu bị từ chối; request thứ hai trả dữ liệu đơn A; request thứ ba không được trả dữ liệu đơn A cho B. Có thể hệ thống trả 403 hoặc 404 đối với B để che sự tồn tại của tài nguyên. Việc body request thứ ba chứa dữ liệu A khi B không có quyền là dấu hiệu **BOLA/IDOR** cần xác minh.

Khi đánh giá, nhớ kiểm tra:

- Token nào được dùng và đã được server xác minh? Session còn hiệu lực không?
- ORD-A có thật sự thuộc A, và B có được chia sẻ quyền truy cập theo nghiệp vụ không?
- Response có đến từ endpoint đặt hàng hay trang lỗi/login của gateway?
- Body có chứa dữ liệu riêng hay chỉ thông báo lỗi/metadata công khai?
- Trạng thái phía server có bị thay đổi ngoài ý định hay không?

**Không tự coi cùng status 200 là cùng mức quyền.** API có thể trả 200 với kết quả lọc theo user, hoặc 200 chứa lỗi được bọc trong JSON. Nội dung và quan hệ đối tượng mới quyết định ý nghĩa bảo mật.

## 10. Các lớp kiểm thử bảo mật liên quan trạng thái xác thực

| Vấn đề | Thử ẩn danh | Thử có xác thực | Giới hạn kết luận |
|---|---|---|---|
| Thiếu rào chắn đăng nhập | Gọi trực tiếp API được bảo vệ | Đối chiếu behavior hợp lệ | 401 ở một route không chứng minh mọi route đều bảo vệ |
| BOLA/IDOR | Thường bị chặn từ đầu | So A/B/tenant với dữ liệu test | Cần xác minh chính sách chia sẻ đối tượng |
| Broken Function Level Authorization | Khách gọi API admin | MEMBER gọi API admin; ADMIN gọi hợp lệ | Ẩn nút trên UI không phải kiểm soát backend |
| Session fixation/rotation | Xem session trước login | Xem session sau login, logout, session lifecycle | Không suy ra lỗi chỉ vì cookie xuất hiện cả trước/sau; cần kiểm tra cơ chế thực |
| CSRF | Xem cookie/session và endpoint | Kiểm tra hành động đổi trạng thái theo điều kiện được phép | SameSite/CORS không thay thế toàn bộ kiểm soát CSRF |
| Cookie security | Đọc Set-Cookie nếu có | Kiểm tra session cookie và thuộc tính | Thiếu header trên JSON API không tự là lỗ hổng tương đương trên HTML |
| CORS sai cấu hình | Gửi Origin thử nghiệm trong phạm vi | Xem cơ chế credential của browser và dữ liệu đọc được | CORS không phải cơ chế authentication/authorization |
| Rate limiting/account lockout | Quan sát phản hồi công khai | Quan sát giới hạn theo user/token | Không brute-force hoặc khóa tài khoản ngoài kế hoạch |
| Token scope/lifetime | Quan sát yêu cầu xác thực | Kiểm tra token test với scope đúng/sai | Phải xem issuer/audience, cấu hình và thời hạn |

Các phép thử token hết hạn, login sai hoặc logout có thể làm hỏng session mà scanner đang dùng. Nên thực hiện riêng bằng account test hoặc ở giai đoạn riêng, sau đó phục hồi phiên và xác minh lại trước khi tiếp tục scan.

## 11. Đọc finding sai và finding bỏ sót do trạng thái xác thực

### 11.1. Một số tình huống thường gặp

| Quan sát | Có thể là | Cách xác minh |
|---|---|---|
| ZAP báo 0 finding sau 40 phút authenticated scan | Phiên hết hạn sớm; scanner chỉ quét trang login | Kiểm tra History, /api/me và URL thực sự đã truy cập |
| Nhiều endpoint 200 với HTML giống nhau | SPA shell hoặc trang login sau redirect | Đối chiếu Content-Type, body, redirect chain và danh tính |
| Admin API trả 403 khi dùng MEMBER | Phân quyền đúng hoặc WAF/policy chặn | Dùng ADMIN test để đối chiếu; xem nguồn phản hồi |
| MEMBER_B đọc được ORD-A | Có thể BOLA hoặc chia sẻ quyền hợp lệ | Xác minh metadata sở hữu và chính sách chia sẻ |
| API trả 404 cho B nhưng 200 cho A | Có thể cơ chế che tồn tại của tài nguyên | Xác minh body/log và cả các phương thức khác |
| ZAP chỉ thấy GET, không thấy POST/PATCH | Spider không khám phá action hoặc bị chặn CSRF | Đối chiếu API spec và phép thử chức năng có kiểm soát |
| Scan tự chuyển tới trang SSO ngoài host | Redirect hợp lệ nhưng vượt phạm vi quét | Giới hạn context và có kế hoạch riêng cho IdP |
| Report ghi thiếu CSRF token | Có thể session cookie cần CSRF, hoặc API bearer token không tự gửi | Đánh giá cơ chế browser, SameSite, Origin và hành vi endpoint |

**Cảnh báo sai (false positive)** cần có bằng chứng phủ định **đúng điều rule khẳng định**. Một lỗi không tái hiện được do mất session hoặc thiếu quyền không đủ để kết luận false positive. **Bỏ sót (false negative)** có thể xuất hiện khi crawler chưa chạm tới một route, scanner dùng role thấp hoặc mô hình login không đúng.

### 11.2. Mẫu hồ sơ triage

~~~yaml
finding_id: DAST-AUTH-EXAMPLE-01
application: checkout-staging
deployment_revision: "<COMMIT_SHA>"
endpoint: "GET /api/orders/ORD-A"
expected_access:
  owner: MEMBER_A
  denied: [ANON, MEMBER_B, MEMBER_T2]
observed:
  anonymous: "401 from API"
  member_a: "200 with test order A"
  member_b: "404 with no order data"
session_check:
  method: "GET /api/me"
  result: "Correct user ID for each test account"
evidence: "Sanitized request/response plus test fixture ownership"
status: "Expected authorization behavior in tested cases"
limits: "Does not cover all endpoints or all roles"
~~~

Đây là **hồ sơ minh họa**, không phải cấu hình chính thức của ZAP hoặc báo cáo kiểm thử thật. Mọi log và report phải che Cookie, Authorization, Set-Cookie, token CSRF, secret và dữ liệu cá nhân. Lưu tài khoản theo **mã vai trò** thay vì nội dung credential.

## 12. Kết hợp SAST để tìm nguyên nhân

Kết quả DAST cho thấy **hành vi tại endpoint đang chạy**, nhưng đôi khi không xác định nơi thiếu kiểm soát. SAST và review mã có thể tìm các lớp chứa logic:

- **Controller và route:** endpoint có annotation yêu cầu quyền hay chỉ dựa vào kiểm tra ở gateway?
- **Spring Security filter chain:** request matcher, thứ tự rule, rule permitAll và cơ chế token/session.
- **Service và repository:** truy vấn có ràng buộc ownerId/tenantId không?
- **Object-level authorization:** quyền được xác minh với đúng bản ghi trước khi trả dữ liệu hoặc sửa trạng thái chưa?
- **Config triển khai:** gateway, proxy, trusted header, chính sách cookies/CORS/CSRF có khác môi trường test không?

Ví dụ service được thiết kế để chỉ trả đơn của người dùng được xác thực:

~~~java
@GetMapping("/api/orders/{orderId}")
public ResponseEntity<OrderDto> getOrder(
        @PathVariable UUID orderId,
        Authentication authentication) {
    String subject = authentication.getName();
    return orderService.findByIdForOwner(orderId, subject)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
}
~~~

Mẫu trên **giả định findByIdForOwner thực sự kiểm tra chủ sở hữu ở service/repository**; chỉ nhìn tên hàm chưa đủ để kết luận an toàn. Cần xem liệu subject được ánh xạ đúng user/tenant, account admin có quyền như kỳ vọng và có endpoint khác lấy đơn mà không qua kiểm tra tương đương hay không.

Semgrep có thể tìm các mẫu truy cập route/annotation đáng rà soát; CodeQL có thể hỗ trợ truy vết dữ liệu, đường gọi hoặc query phù hợp. Không nên suy từ **thiếu @PreAuthorize ở một controller** rằng chắc chắn thiếu phân quyền: kiểm tra có thể nằm ở filter chain, method service hoặc repository. Ngược lại, sự hiện diện của annotation cũng không tự chứng minh kiểm tra đúng đối tượng.

## 13. Đưa kiểm thử ẩn danh và có xác thực vào CI/CD

### 13.1. Phân tách công việc theo danh tính và mục tiêu

~~~mermaid
flowchart TD
    A[Deploy staging với dữ liệu giả] --> B[Kiểm tra host, version và allowlist]
    B --> C[Anonymous checks]
    B --> D[Login MEMBER_A/MEMBER_B]
    B --> E[Login ADMIN test]
    D --> F[Xác minh /api/me và session]
    E --> G[Xác minh /api/me và session]
    C --> H[So sánh ma trận quyền]
    F --> H
    G --> H
    H --> I[ZAP discovery/scan theo phạm vi]
    I --> J[Báo cáo coverage, triage và gate]
~~~

Một pipeline có thể tách các job:

1. **Anonymous DAST:** không credential; kiểm tra public surface và các endpoint bị từ chối đúng kỳ vọng.
2. **Authenticated discovery/scan per role:** dùng secret test riêng, kiểm tra login, giới hạn context và thu endpoint thực sự truy cập.
3. **Authorization regression:** các test A/B/tenant được viết có kỳ vọng rõ ràng, cần thực thi độc lập với crawler chung.
4. **Triage/gate:** hợp nhất kết quả theo phiên bản, đảm bảo không có job bị coi thành công khi **login thất bại** hoặc không đạt ngưỡng bao phủ tối thiểu.

Không đưa secret vào cấu hình công khai. Dùng secret manager hoặc biến môi trường được CI cung cấp an toàn; hạn chế quyền của từng tài khoản, thời hạn token và quyền đọc log/artifact.

### 13.2. Ví dụ hợp đồng kiểm tra (minh họa, không phải cú pháp ZAP)

~~~yaml
application: checkout
environment: staging
base_url: "https://app-staging.example.test"
allowed_hosts:
  - "app-staging.example.test"
test_identities:
  - id: ANON
    authentication: none
  - id: MEMBER_A
    credential_ref: "secret-store/staging/member-a"
  - id: MEMBER_B
    credential_ref: "secret-store/staging/member-b"
  - id: ADMIN_T1
    credential_ref: "secret-store/staging/admin-t1"
login_verification:
  endpoint: "/api/me"
  expected_fields: ["userId", "role"]
required_checks:
  - "ANON cannot read /api/me"
  - "MEMBER_A can read test order ORD-A"
  - "MEMBER_B cannot read test order ORD-A"
  - "MEMBER_A cannot use admin-only function"
excluded_actions:
  - "real payment"
  - "delete production data"
  - "send external notifications"
~~~

Đây là bản **hợp đồng kiểm thử minh họa** để nhóm triển khai thành cấu hình ZAP Automation Framework, integration test hoặc hệ thống policy nội bộ. Nó không được giả định là một file chạy trực tiếp bằng ZAP. Đối với automation thật, cần xác minh schema của phiên bản ZAP, cấu hình context, auth/session, user, jobs, output và cơ chế kiểm tra logged-in.

### 13.3. Tránh “pipeline xanh” nhưng quét sai vai trò

Cần phân biệt ba điều kiện:

- **Execution success:** job chạy xong, không lỗi công cụ.
- **Authentication success:** từng user login thành công, vẫn giữ đúng phiên tại các checkpoint.
- **Coverage success:** những URL, HTTP method và role dự kiến thực sự được kiểm tra; phép thử quyền đã cho kết quả quan sát được.

Nếu login MEMBER_A thất bại nhưng ZAP vẫn chạy spider ẩn danh, **job phải báo không đạt điều kiện kiểm thử có xác thực**, bất kể có hay không có finding.

### 13.4. Đo coverage theo ngữ cảnh

Thay vì chỉ đếm URL, dùng đơn vị **endpoint + phương thức + danh tính/role + điều kiện dữ liệu**, ví dụ:

~~~text
GET /api/orders/ORD-A | ANON      | phải bị từ chối
GET /api/orders/ORD-A | MEMBER_A  | phải trả ORD-A
GET /api/orders/ORD-A | MEMBER_B  | phải bị từ chối
GET /api/orders/ORD-A | ADMIN_T1  | theo quyền đã duyệt
~~~

Một cách đo:

~~~text
Coverage = số ca trong ma trận đã thực thi và thu được bằng chứng hợp lệ
           / tổng số ca trong ma trận được phê duyệt
~~~

Ví dụ có 18 ca kiểm tra quyền được duyệt, thực hiện được 15 ca và ba ca bị chặn do thiếu session admin, hãy báo **15/18 ca có bằng chứng; ba ca chưa kiểm tra do lỗi phiên admin**. Con số 15/18 không chứng minh 15 ca đều an toàn; cần tách **passed**, **failed**, **blocked** và **not applicable**. Các ca blocked phải có owner và kế hoạch xử lý.

## 14. Bài thực hành: thiết kế DAST cho hệ thống đơn hàng

**Bối cảnh:** Hệ thống staging có các endpoint /public/products, /api/me, /api/orders/{id}, /api/orders (POST) và /api/admin/users. Nhóm có bốn tài khoản test: MEMBER_A, MEMBER_B, ADMIN_T1, MEMBER_T2; dữ liệu ORD-A, ORD-B và mỗi tenant đã được tạo sẵn.

### Nhiệm vụ A — Phân biệt hai lượt quét

Viết phạm vi cho đợt **ANON** và **MEMBER_A**. Với mỗi đợt nêu:

- Endpoint, phương thức và dữ liệu nào được phép thử.
- Trạng thái session mong đợi.
- Chỉ dấu nào sẽ chứng minh scanner giữ đúng danh tính.
- Những chức năng có khả năng bị bỏ sót nếu chỉ crawl trang chủ.

### Nhiệm vụ B — Xây ma trận phân quyền

Tạo ít nhất sáu ca dương và âm cho /api/me, ORD-A, ORD-B và endpoint admin. Đảm bảo có **không xác thực**, **cùng chủ sở hữu**, **khác chủ sở hữu**, **khác tenant** và **khác role**. Nêu dữ liệu giả cần thiết để kiểm tra kết quả.

### Nhiệm vụ C — Phân tích dấu hiệu scan lỗi

Giả sử log có:

~~~text
10:01 Login MEMBER_A -> 302 /dashboard
10:02 GET /api/me -> 200 {"userId":"test-member-a"}
10:17 GET /api/orders/ORD-A -> 302 /login
10:17 GET /login -> 200 HTML
10:20 Scan finished: 0 alerts
~~~

**Câu hỏi:** Có thể báo “DAST authenticated hoàn tất, không có lỗ hổng” không? Bằng chứng nào cho thấy phiên đã mất và cần xử lý những kết quả nào?

### Nhiệm vụ D — Triage một quan sát phân quyền

MEMBER_B gửi GET /api/orders/ORD-A và nhận 200 kèm nội dung đơn A. Hãy nêu điều kiện để đánh giá đây là BOLA/IDOR, thông tin quyền sở hữu cần xác minh và bằng chứng tối thiểu để mở finding. Không dùng dữ liệu của người dùng thực.

### Gợi ý đáp án

1. **A:** ANON chỉ có phép thử public và yêu cầu bảo vệ endpoint. MEMBER_A cần login/session hợp lệ, kiểm tra /api/me, phạm vi data OWNED và những API được phép; phân biệt việc spider chưa tìm thấy endpoint với endpoint thực sự an toàn.
2. **B:** Kết hợp ANON bị từ chối /api/me, MEMBER_A đọc ORD-A, MEMBER_B bị từ chối ORD-A, MEMBER_T2 bị từ chối ORD-A, ADMIN_T1 theo chính sách, MEMBER_A bị từ chối /api/admin/users.
3. **C:** Không. GET ORD-A bị chuyển login lúc 10:17; mọi ca phụ thuộc phiên sau thời điểm đó phải xem lại và có thể cần chạy lại với session hợp lệ. “0 alerts” là kết quả thiếu bối cảnh, không chứng minh an toàn.
4. **D:** Xác minh B không có quyền hợp lệ với ORD-A, response thực sự chứa dữ liệu riêng của A, token B hợp lệ và endpoint/bản deploy đúng; đối chiếu logic phân quyền theo đối tượng trong code trước khi kết luận.

**Tiêu chí hoàn thành:** Bảng ma trận có cả ca dương/âm, mỗi ca có **identity, endpoint, phương thức, object ID, kỳ vọng, kết quả thực và bằng chứng session**; có cách phát hiện login failure và không coi scan thiếu phiên là scan thành công.

## 15. Checklist trước khi kết luận DAST có/không xác thực

- [ ] Host, path, phương thức và hành vi trong phạm vi đều được phê duyệt.
- [ ] Có tài khoản test, vai trò/tenant, quyền và dữ liệu giả rõ ràng.
- [ ] Không trộn credential từ job anonymous vào job authenticated.
- [ ] Chỉ dấu login được xác minh bằng một endpoint/response nhận dạng tài khoản thật.
- [ ] Có kế hoạch xử lý cookie/token hết hạn, refresh, logout, CSRF và SSO/MFA.
- [ ] ZAP context/allowlist ngăn mở rộng sang host/đường dẫn ngoài phạm vi.
- [ ] Spider và active scan được giới hạn theo quyền tác động, tốc độ và dữ liệu.
- [ ] Mỗi đối tượng quan trọng có ca cho chính chủ, người khác, khác tenant và anonymous khi phù hợp.
- [ ] Đọc toàn bộ redirect chain, status, Content-Type và body trước khi triage.
- [ ] Ghi endpoint + method + role + object và phân biệt passed/failed/blocked.
- [ ] Cảnh báo sai chỉ được đóng bằng bằng chứng; thiếu quyền/thiếu phiên ghi blocked.
- [ ] Kết quả DAST có đối chiếu với mã nguồn, rule SAST, deployment revision khi cần.
- [ ] Credential/token/cookie và dữ liệu nhạy cảm đã được che khỏi báo cáo và log.

## Tổng kết

**DAST không có xác thực** cho thấy bề mặt công khai và cách hệ thống ngăn truy cập khi chưa đăng nhập; **DAST có xác thực** mở thêm những luồng được cấp cho từng danh tính. Muốn đánh giá đúng bảo mật, cần thiết kế **ma trận quyền theo vai trò, tenant và đối tượng**, giữ phiên ổn định và kiểm tra rằng scanner thực sự đang dùng đúng account. Một lượt quét trả 0 alert có thể vô nghĩa nếu scanner đã bị logout hoặc chỉ thấy trang login. OWASP ZAP cung cấp bằng chứng request/response ở runtime; Semgrep, CodeQL và review mã giúp giải thích điều kiện phân quyền và các đường mã chưa chạm tới. Kết quả có giá trị trong CI/CD khi đi kèm bối cảnh đăng nhập, phạm vi, phiên bản, độ bao phủ và quyết định triage có chứng cứ.
