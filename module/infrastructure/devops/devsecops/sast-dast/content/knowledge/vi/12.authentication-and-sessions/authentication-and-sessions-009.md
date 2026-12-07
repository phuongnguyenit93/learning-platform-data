# Phát hiện scanner bị chuyển về trang đăng nhập mà vẫn báo thành công

Một báo cáo DAST hiển thị **“scan completed”, “HTTP 200” hoặc “0 alerts”** có thể tạo cảm giác an toàn giả nếu scanner thực tế chỉ tải được trang đăng nhập. Khi phiên kiểm thử hết hạn, cookie không được gửi, bước xác thực thất bại hoặc ứng dụng chuyển hướng đến hệ thống SSO, scanner có thể tiếp tục đi theo chuyển hướng và nhận **trang login với trạng thái cuối cùng 200 OK**. Từ góc nhìn mạng, request thành công; từ góc nhìn kiểm thử bảo mật, **đường chức năng cần kiểm tra chưa được truy cập bằng đúng danh tính và trạng thái**.

Đây là một lỗi về **độ bao phủ và khả năng xác minh phiên**, không phải bằng chứng rằng ứng dụng không có lỗ hổng. Một crawler chỉ thấy `/login` sẽ khó đánh giá lỗi **BOLA/IDOR**, kiểm soát quyền theo vai trò, XSS ở trang nội bộ hay injection trong API yêu cầu xác thực. Tình huống còn nguy hiểm hơn khi CI chỉ kiểm tra scanner exit code: pipeline xanh mặc dù scanner chưa quét được bề mặt cần bảo vệ.

Bài học thuộc chương **Đăng nhập và phiên** của module **DEVSECOPS_SAST_DAST**. Chúng ta sẽ hiểu cơ chế chuyển hướng của HTTP và browser, nhận diện **“thành công giả” của scanner**, cấu hình việc xác thực và kiểm chứng phiên trong **OWASP ZAP**, xây dựng phép thử đối chứng bằng trình duyệt/Playwright và cURL, rồi đưa những điều kiện kiểm soát này vào CI/CD. **Semgrep** và **CodeQL** hỗ trợ đọc logic xác thực, phân quyền trong mã nguồn, nhưng không thay thế việc xác minh rằng DAST đã thật sự đi đến các trang/API có quyền truy cập.

> **Phạm vi an toàn:** chỉ thực hiện những phép thử trong lab hoặc staging đã được cấp quyền, dùng tài khoản, tenant và dữ liệu giả. Không sử dụng tài khoản production, token thật hoặc mở rộng scan tới dịch vụ SSO/host bên ngoài phạm vi đã duyệt. Thu thập session, cookie và log phải tuân theo chính sách bảo vệ bí mật của dự án.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích vì sao **302/303 → 200 login**, ứng dụng SPA luôn trả HTML 200, hoặc API trả 200 kèm thông điệp “chưa đăng nhập” có thể đánh lừa bộ kiểm tra chỉ dựa vào status.
2. Phân biệt **scanner chạy xong**, **request thành công**, **phiên xác thực hợp lệ**, **route đã được khám phá** và **chức năng đã được kiểm thử bảo mật**.
3. Đặt **điểm xác minh phiên** (*authentication canary*) có đối chứng guest và authenticated, kiểm tra URL cuối, Content-Type, danh tính trả về và marker của nội dung bảo vệ.
4. Chẩn đoán các nguyên nhân mất xác thực trong ZAP: cookie, session expiration, CSRF, SSO/OIDC, scope, proxy, chuyển hướng, shared session hoặc cấu hình role.
5. Tổ chức ZAP Context, user, session management, authentication verification và kiểm tra History/Sites theo vai trò.
6. Thiết kế kiểm thử tự động bằng cURL/Playwright và **quality gate fail-closed** khi scanner không đi tới được phần được yêu cầu.
7. Đọc báo cáo finding với mức tin cậy đúng; liên hệ SAST và DAST để phân loại **false positive**, **false negative** và **analysis incomplete**.

## 2. “HTTP 200” có thể là thành công của trang đăng nhập

### 2.1. Hai chuỗi request nhìn gần giống nhưng có ý nghĩa khác nhau

**Trường hợp hợp lệ:** scanner có phiên hợp lệ và request tài nguyên bảo vệ.

```text
GET /orders                     Cookie: SESSION=<test-session>
    ↓
200 OK
Content-Type: text/html
Body: trang danh sách đơn dành cho customer-a
    ↓
GET /api/orders                 Cookie: SESSION=<test-session>
    ↓
200 OK
Content-Type: application/json
Body: dữ liệu đơn giả đúng quyền customer-a
```

**Trường hợp thất bại nhưng dễ bị hiểu là thành công:**

```text
GET /orders                     Không có cookie hoặc phiên hết hạn
    ↓
302 Found
Location: /login?next=/orders
    ↓  scanner tự follow redirect
GET /login?next=/orders
    ↓
200 OK
Content-Type: text/html
Body: form đăng nhập
    ↓
Scanner chỉ ghi "HTTP 200" hoặc "scan completed"
```

Ở luồng thứ hai, **trang login trả 200 là hành vi HTTP bình thường**. Lỗi nằm ở cách đánh giá kết quả: nếu hệ thống kiểm thử cho rằng response 200 ấy chính là trang `/orders` đã được quét, nó sẽ báo cáo một phạm vi kiểm thử **không thực sự diễn ra**.

### 2.2. Tại sao redirect thường che mất nguyên nhân?

Nhiều HTTP client và browser tự theo chuyển hướng. Nếu chỉ nhìn **mã trạng thái cuối**, ta không thấy request ban đầu đã trả 302/303 hay đi qua domain đăng nhập. Khi dùng `Location: /login` hoặc chuyển tới nhà cung cấp OIDC, URL cuối cùng có thể khác hoàn toàn URL mong muốn.

- **302/303:** thường được dùng để đưa người dùng đến trang login; client có thể thay đổi phương thức khi follow redirect theo ngữ nghĩa/triển khai.
- **307/308:** duy trì phương thức và request body khi chuyển hướng; chúng cũng cần được kiểm soát trong test, đặc biệt đối với thao tác thay đổi trạng thái.
- **200 HTML login:** có thể là response cuối sau nhiều bước chuyển hướng; status 200 không nói gì về quyền truy cập API gốc.
- **200 app shell SPA:** backend trả `index.html` cho route, JavaScript sau đó mới hiển thị màn hình login; **URL thậm chí có thể không thay đổi**.
- **200 JSON báo lỗi nghiệp vụ:** một hệ thống có thể trả `{"ok":false,"reason":"LOGIN_REQUIRED"}` với status 200; cần kiểm tra schema/ý nghĩa dữ liệu, không chỉ mã HTTP.

Một redirect **không luôn là lỗi xác thực**: redirect sau khi login thành công hoặc canonicalize đường dẫn cũng có thể hợp lệ. Kết luận phải dựa trên **đích cuối, phiên, nội dung và điều kiện mong đợi của route**, không phải quy tắc “mọi 302 đều lỗi”.

### 2.3. Sơ đồ quyết định cho một trang bảo vệ

```mermaid
flowchart TD
    A[Scanner yêu cầu URL bảo vệ] --> B{Có response?}
    B -->|Không| X1[Network/TLS/proxy failure]
    B -->|Có| C{Có redirect hoặc SPA auth navigation?}
    C -->|Có| D[Đối chiếu URL cuối / trạng thái UI]
    C -->|Không| E[Đọc content type và body/schema]
    D --> E
    E --> F{Có session identity xác minh từ server?}
    F -->|Không| X2[Không được coi là authenticated coverage]
    F -->|Có| G{Đúng role và protected marker/data?}
    G -->|Không| X3[Wrong role, login shell, thiếu fixture hoặc test thất bại]
    G -->|Có| H[Đã vào route bằng phiên đúng trong phạm vi thử]
    H --> I[Tiếp tục test authorization/input/security]
```

**Đạt bước H không đồng nghĩa ứng dụng đã an toàn.** Nó chỉ xác nhận **điều kiện đầu vào của phép kiểm thử**: scanner hoặc test thực sự có thể tới route trong phiên đúng. Lúc ấy mới đánh giá được logic chức năng và những điểm yếu như BOLA, XSS hoặc injection.

## 3. Dấu hiệu scanner đã rơi về login

Không dùng một chỉ báo đơn lẻ. Hãy kết hợp các dấu hiệu từ **network, server, browser và kết quả scanner**.

| Dấu hiệu | Ví dụ quan sát | Ý nghĩa có thể có | Cách kiểm tra bổ sung |
| --- | --- | --- | --- |
| Chuỗi chuyển hướng | `GET /orders → 302 /login → 200` | Phiên không được server chấp nhận | Ghi cả redirect chain, kiểm tra phiên test |
| URL cuối | `https://idp.example.test/authorize?...` | Cần SSO hoặc vừa mất phiên | Xem host trong scope, callback và identity cuối |
| HTML login | Body có form login, `type="password"` | Scanner đang xem form đăng nhập | So với marker của trang bảo vệ, đừng chỉ regex chữ “login” |
| SPA đổi route phía client | URL hoặc component chuyển tới `/login` | Client nhận trạng thái guest | Quan sát DOM, API `/me`, network sau khi JavaScript chạy |
| Status API | `401 Unauthorized` hoặc `403 Forbidden` | Không xác thực hoặc không đủ quyền theo thiết kế | Đối chiếu role, endpoint và policy |
| API trả 200 bất thường | Response thực tế là HTML hoặc JSON `loginRequired` | App/proxy trả trang login hoặc thông báo trong 200 | Kiểm tra Content-Type và JSON schema |
| Cookie thiếu/khác | Request không có session cookie của lab | Browser/client không gửi cookie hoặc session đã đổi | Xem domain/path/SameSite/Secure/expiry qua DevTools |
| Chỉ thấy host login trong ZAP | History/Sites chủ yếu `/login` và assets | Discovery không tới khu vực sau đăng nhập | Kiểm tra request tới endpoint bảo vệ và canary |
| “0 alerts”, response rất giống nhau | Nhiều URL trả cùng HTML form | Có thể scanner lặp lại login page | So fingerprint/body title/role và URL cuối |
| Quét rất nhanh, ít request | Scan kết thúc sau vài URL công khai | Chưa chắc có coverage bảo vệ | So scope với route inventory; không kết luận chỉ từ thời gian |

**Chỉ báo “login” ở một chuỗi HTML có thể bị trùng** với menu chung có liên kết “Login” trên mọi trang. Một dấu hiệu UI/regex chỉ nên là một phần của **authentication verification**. Căn cứ mạnh hơn là **endpoint canary do server trả đúng danh tính**, kết hợp route bảo vệ và đối chứng guest.

### 3.1. Phân biệt login page, permission denied và lỗi môi trường

Một scanner có thể rơi vào:

- **401:** chưa xác thực hoặc token không hợp lệ đối với API; với một số thiết kế, browser có thể nhận redirect thay thế.
- **403:** đã xác thực nhưng không có quyền, hoặc một thành phần bảo vệ từ chối theo chính sách; phải xem context.
- **404:** có thể là route không tồn tại, hoặc cố ý che giấu tài nguyên không được phép truy cập.
- **429:** bị giới hạn tốc độ, có thể làm quét thiếu bao phủ.
- **5xx:** lỗi server/proxy; không được coi là bằng chứng xác thực thành công hay dấu hiệu exploit nếu chưa có đối chứng.
- **200 HTML login:** thường là lỗi bề mặt mà status-only checker bỏ sót.

Hãy ghi **điều đã quan sát** và chính sách hệ thống trước khi gắn nhãn nguyên nhân. Ví dụ, `403` cho guest trên một API đặc biệt không tự là lỗ hổng, nhưng làm test xác thực **chưa đạt yêu cầu** nếu nó được kỳ vọng chạy bằng customer đã đăng nhập.

### 3.2. Lưu ý “login form” không nhất thiết đồng nghĩa phiên không hợp lệ

Một trang quản trị có thể chứa đường dẫn login hoặc iframe trợ giúp, một SPA có thể tải shell trước khi fetch profile. Muốn tránh false positive của detector **mất phiên**, phải kiểm tra dữ liệu đặc trưng **chỉ xuất hiện sau khi xác thực** và, tốt hơn, một endpoint do server xác nhận **danh tính đang dùng**.

Ngược lại, một trang có chữ “Welcome” hoặc avatar không đủ chứng minh phiên hợp lệ: đó có thể là HTML cache, dữ liệu mock, một snapshot SSR cũ hoặc thông tin từ local storage chưa được server xác nhận.

## 4. Thiết kế authentication canary và phép thử đối chứng

**Authentication canary** trong bài này là một **điểm xác minh được bảo vệ** mà test/scanner có thể gọi để biết phiên có đang được server chấp nhận và có đúng role/tenant cần kiểm thử không. Đây là một tên gọi vận hành, không phải endpoint do ZAP tự tạo.

### 4.1. Đặc tính của canary tốt

Một điểm kiểm tra hữu ích nên:

1. Thuộc **host, scheme và cơ chế xác thực** phù hợp với API được quét (không phải mock/stub độc lập với ứng dụng).
2. Yêu cầu xác thực thật sự từ phía server.
3. Trả kết quả **ổn định, có cấu trúc** đối với danh tính test đã biết.
4. Phân biệt được **guest**, **customer-a**, **customer-b**, **admin** hoặc vai trò cần thiết mà không tiết lộ bí mật.
5. Không thay đổi trạng thái; không gửi email, tạo đơn hoặc gây tải đáng kể khi gọi.
6. Được gọi **trước, trong và sau** lượt quét dài, vì phiên có thể hết hạn giữa chừng.
7. Có đối chứng âm tính: cùng endpoint khi **không có session** phải không trả danh tính authenticated.

Ví dụ hợp đồng trong lab:

```http
GET /api/me
Cookie: SESSION=<test-cookie>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"authenticated":true,"subject":"customer-a","role":"CUSTOMER","tenant":"tenant-a"}
```

Đối với khách chưa đăng nhập, API test có thể trả:

```http
GET /api/me
Accept: application/json

HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"UNAUTHENTICATED"}
```

Đây là **giao ước API minh họa**, không phải lời khẳng định mọi ứng dụng hoặc Spring Security đều dùng đúng status/field như thế. Nếu hệ thống dùng redirect login, test phải ghi nhận nó và vẫn phân biệt được phiên hợp lệ với guest. Tránh đưa thông tin mật hoặc quyền quản trị ngoài nhu cầu vào response của canary.

### 4.2. Vì sao cần cả phép thử dương và âm?

| Phép thử | Kết quả mong đợi | Phát hiện được |
| --- | --- | --- |
| **Guest negative check**: không có cookie/token | Không có danh tính được xác nhận; ví dụ HTTP 401 cho JSON API | Endpoint canary có thật sự cần xác thực không? |
| **Authenticated positive check**: customer-a | Trả danh tính customer-a, đúng role/tenant | Cookie/token được server chấp nhận chưa? |
| **Wrong identity check**: customer-b | Trả customer-b, không phải customer-a | Có bị lẫn phiên hoặc dùng nhầm shared credentials không? |
| **Protected business check**: `GET /api/orders` với A | Trả JSON đúng schema và fixture của A | Phiên đúng có thật sự tới phần chức năng cần kiểm thử không? |
| **Post-scan recheck** | Session của A vẫn xác thực, hoặc log ghi rõ thời điểm mất phiên | Quét có tiếp tục sau khi session hết hạn không? |

Nếu guest cũng nhận `{"authenticated":true}` thì canary không đủ tin cậy hoặc endpoint đã bị cấu hình sai. Nếu authenticated có 200 nhưng identity là Bob, đó **không** phải thành công của lượt quét được phân vai Alice.

### 4.3. Tránh chỉ dùng status và HTML marker

Một điều kiện như “request trả 200” quá yếu; “HTML chứa chữ logout” cũng có thể bị template chung hoặc cache làm sai. Hãy ưu tiên phép kiểm tra nhiều điều kiện:

```text
authenticated_canary_ok :=
    final_origin in approved_origins
    AND response.status == expected_authenticated_status
    AND Content-Type == expected_type
    AND response.identity == expected_test_identity
    AND response.role/tenant satisfies expected_test_context
    AND protected_route_test passes its own assertion
```

Đây là **biểu thức logic minh họa**; cần chuyển thành test thực của ứng dụng. Với API sử dụng token Bearer, phép kiểm tra có thể không cần cookie. Với browser session, cookie và CSRF token là những tín hiệu hỗ trợ chẩn đoán, nhưng **phán quyết cuối cùng vẫn cần được server xác nhận**.

## 5. Chẩn đoán nguyên nhân mất xác thực

Việc phát hiện thất bại cần dẫn tới bước sửa **đúng tầng**. Chuyển hướng tới login có thể do scanner, browser, proxy, ứng dụng hoặc nhà cung cấp danh tính.

### 5.1. Cookie và thuộc tính phiên

Các thuộc tính cookie cần xem trong browser DevTools, ZAP History hoặc cấu hình server:

| Thuộc tính / vấn đề | Hậu quả có thể có | Hướng kiểm tra |
| --- | --- | --- |
| `Domain` | Cookie không gửi tới API subdomain mong muốn | So host request với phạm vi cookie |
| `Path` | Cookie chỉ được gửi dưới path phù hợp | So path login và path API |
| `Secure` | Cookie chỉ đi qua kết nối bảo mật phù hợp | Dùng HTTPS staging và proxy TLS đúng |
| `SameSite` | Một số luồng cross-site/SSO không gửi cookie như dự kiến | Rà luồng top-level navigation, callback, fetch và chính sách browser |
| `HttpOnly` | JavaScript không đọc cookie, nhưng browser vẫn có thể tự gửi cookie | Không kết luận cookie thiếu chỉ vì `document.cookie` không thấy nó |
| `Expires/Max-Age` | Phiên/cookie hết hạn trước hoặc trong scan | Ghi thời gian và kiểm tra re-auth/refresh |
| Session store/rotation | Server vô hiệu hóa hoặc đổi ID sau login | Kiểm tra canary sau redirect/callback, dùng phiên mới |
| CSRF token | Request thay đổi trạng thái bị từ chối dù đã đăng nhập | Phân biệt 403 do CSRF với 403 do authorization |

Một số ứng dụng dùng **server session** với cookie, số khác dùng **Bearer token** hoặc giải pháp lai. Đừng sửa scanner theo giả định “luôn phải có JSESSIONID”. Spring Boot, Node.js, OAuth/OIDC hoặc gateway tùy cấu hình sẽ có cách quản lý khác nhau.

### 5.2. Đăng nhập thành công ở browser nhưng scanner vẫn là guest

Khi login thủ công thành công trong Chrome nhưng request do ZAP phát ra bị đưa về `/login`, hãy hỏi:

- Scanner có dùng **cùng cookie jar/session context** với browser không?
- Cookie chỉ nằm trong browser profile, nhưng scanner dùng HTTP client riêng không có cookie?
- ZAP có cấu hình đúng **User** của Context hay chỉ chạy anonymous spider?
- URL được quét có ở host/subdomain/path khác cookie scope không?
- Scanner có tự gửi request sau logout hoặc sau thời điểm refresh token không?
- Những API yêu cầu Bearer token có được truyền token đúng luồng không?
- Hệ thống có yêu cầu CSRF token cho POST/PUT/DELETE?
- Proxy hoặc network redirect làm thay đổi origin/host/port hay không?

Không giải quyết bằng cách sao chép một cookie sống từ production vào cấu hình chia sẻ. Ưu tiên cơ chế **đăng nhập test và quản lý phiên được thiết kế cho lab**, lưu secret ở vùng được cấp quyền và có cách thu hồi.

### 5.3. SSO/OIDC, MFA và vòng lặp callback

Với SSO, request tới ứng dụng có thể dẫn qua các bước:

```text
GET /orders
  → 302 tới IdP /authorize
  → browser đăng nhập / xác minh MFA theo quy trình test
  → redirect về ứng dụng /callback
  → cookie/session mới được thiết lập
  → GET /orders bằng phiên authenticated
```

Nếu scanner chỉ thực hiện redirect mà **không hoàn tất authorization code flow**, nó có thể dừng ở trang IdP 200 hoặc lặp lại callback. Với môi trường có MFA/CAPTCHA, cần quy trình **tài khoản và luồng test được phê duyệt** (chẳng hạn test identity provider hoặc authentication method dành cho staging). Không cố vô hiệu hóa chính sách MFA/anti-bot của hệ thống production chỉ để crawler chạy.

Nhận diện login thất bại phải phân biệt:

- **Login chưa thực hiện:** browser/test đang ở IdP;
- **Login đã gửi nhưng server từ chối:** sai tài khoản, token, rate limit, MFA chưa xong;
- **Callback đã chạy nhưng phiên không có hiệu lực:** cookie/path/SameSite/store hoặc proxy;
- **Đã đăng nhập đúng người nhưng sai role:** canary trả identity/role khác kỳ vọng;
- **Phiên mất giữa scan:** refresh/expiration hoặc session bị client khác/logout hủy.

### 5.4. Khi các test chạy song song dùng chung session

Nếu hai worker CI dùng **cùng tài khoản và cookie** rồi một worker logout, đổi role, xoay token hoặc làm mới phiên theo cơ chế không cho phép nhiều session, worker kia có thể đột ngột bị chuyển đến login.

Hướng giảm thiểu: cấp **tài khoản test riêng theo worker** khi cần, tách cookie jar/browser context, tránh chia sẻ mutable session state, và ghi rõ mapping `test-run → user → tenant → session lifecycle`. Khi phiên hết hạn, **đánh dấu khoảng thời gian/lượt request không hợp lệ**, không đơn giản re-login rồi coi toàn bộ scan trước đó đủ coverage.

## 6. Kiểm tra redirect và URL cuối bằng cURL

Trước khi cấu hình một bộ scan lớn, có thể dùng cURL để **xác minh hành vi HTTP của endpoint lab**. Hai lệnh sau chỉ truy cập URL staging minh họa bằng phương thức GET, không bao gồm cookie/secret.

### 6.1. Không follow redirect: xem response gốc

```bash
curl --silent --show-error --output /dev/null \
  --max-redirs 0 \
  --write-out 'status=%{http_code} redirect=%{redirect_url}\n' \
  https://staging.example.test/orders
```

Ví dụ kết quả trên một ứng dụng **yêu cầu login**:

```text
status=302 redirect=https://staging.example.test/login?next=%2Forders
```

`--max-redirs 0` giới hạn số lần chuyển hướng; cURL mặc định không follow redirect nếu không có `--location`. Dòng này ghi **status/redirect URL**, không gửi thông tin xác thực. Nhưng URL chuyển hướng thực tế có thể chứa mã nhạy cảm trong những hệ thống khác; đừng in raw `redirect_url` vào log CI công khai nếu có khả năng chứa token/state.

### 6.2. Follow redirect: xem status và đích cuối

```bash
curl --silent --show-error --location --output /dev/null \
  --write-out 'final_status=%{http_code} final_url=%{url_effective}\n' \
  https://staging.example.test/orders
```

Ví dụ:

```text
final_status=200 final_url=https://staging.example.test/login?next=%2Forders
```

Hai kết quả khác nhau ở cách trình bày nhưng **cùng cho thấy guest đã đến login**. Không gọi đó là thành công của test `/orders`, và không tự gắn nhãn lỗ hổng vì ứng dụng bảo vệ route có thể đang hoạt động đúng.

**Thực hành an toàn khi kiểm tra session:** dùng cookie jar/Authorization của tài khoản **test** được lưu trong vùng được cấp quyền, không chép token vào command line hoặc báo cáo. Các ví dụ trên dùng guest để tránh vô tình công khai secret; việc xác nhận **authenticated path** cần thêm canary/API assertion của môi trường thực hành.

### 6.3. Nếu SPA không đổi URL

Một SPA có thể luôn trả `200 index.html` trên `/orders`, còn JavaScript kiểm tra session rồi render login component. Khi đó cả hai lệnh cURL có thể không chứng minh điều cần biết. Hãy bổ sung:

- Playwright/browser thật chạy JavaScript;
- network request tới `/api/me` hoặc API của chức năng;
- marker DOM của nội dung bảo vệ;
- identity/role do server xác nhận;
- HTTP status và schema từ API, không chỉ document.

## 7. Thiết lập ZAP Context và authentication verification

Trong **OWASP ZAP**, muốn quét nội dung có đăng nhập, cần cấu hình các thành phần phục vụ xác thực thay vì chỉ nạp URL. Tên menu/tính năng cụ thể có thể thay đổi theo phiên bản hoặc add-on; ý tưởng quan trọng là **Context xác định phạm vi**, **authentication/session handling giúp có phiên**, và **verification kiểm tra phiên vẫn còn hợp lệ**.

### 7.1. Những thành phần phải tách riêng

| Thành phần | Vai trò | Lỗi thường gặp |
| --- | --- | --- |
| **Context** | Xác định các URL/host trong scope; loại trừ auth/third-party khi cần | URL bảo vệ ngoài scope, chỉ login page nằm trong scope |
| **Authentication method** | Cách ZAP đăng nhập hoặc duy trì authentication flow | Form/script/browser authentication chưa phù hợp SSO hoặc API |
| **Session management** | Cách giữ session/cookie/token cho các request | Scanner không gửi cookie, mất refresh, lẫn session |
| **Users** | Danh tính test được cấu hình với thông tin cần thiết | Quét bằng anonymous hoặc sai tài khoản |
| **Authentication verification** | Cách xác định ZAP đã đăng nhập hay bị logout | Regex chỉ kiểm tra 200 hoặc một từ chung trên mọi trang |
| **Spider/AJAX/browser/API test** | Cách khám phá request có thể truy cập | Chỉ khám phá login và assets |
| **Passive/active scanners** | Phân tích traffic và, khi được phép, gửi request kiểm thử | Scanner kết thúc dù dữ liệu trong scope chưa được truy cập |

Không nên mặc định rằng bật “scan as user” hoặc một chế độ forced user tự nó **đảm bảo** phiên sẽ luôn hợp lệ. Cần kiểm tra **History, canary, trạng thái thực tế** trong từng bước. Nếu tool không hỗ trợ chính xác luồng auth hiện tại, kết quả nên được ghi **partial coverage** thay vì tự nhận đã quét authenticated.

### 7.2. Chọn cơ chế đăng nhập phù hợp

- **Form-based:** phù hợp login form truyền thống nếu ZAP có thể gửi dữ liệu và xử lý CSRF/session đúng.
- **JSON/API authentication:** phù hợp khi ứng dụng có endpoint trả token hoặc thiết lập session theo JSON; cần kiểm tra cách sử dụng token tiếp theo.
- **Browser-based authentication:** hữu ích khi login có JavaScript hoặc redirect phức tạp; vẫn cần cách xử lý MFA/SSO test hợp lệ.
- **Script/custom authentication:** dùng khi ứng dụng có giao thức đặc thù và team có khả năng bảo trì script an toàn.
- **Manual authenticated browsing:** có thể thu thập traffic có phiên thật rồi phân tích thụ động, nhưng không mặc định thay thế cơ chế tái đăng nhập/refresh cho active scan dài.

Việc chọn phương pháp tùy ứng dụng và phiên bản ZAP; cấu hình cookie, CSRF, token expiry phải dựa trên **hợp đồng xác thực thực tế**, không dựa vào suy đoán tên header.

### 7.3. Thiết kế chỉ báo logged-in và logged-out

Ví dụ ứng dụng lab có endpoint `/api/me` trả JSON authenticated với field:

```json
{"authenticated":true,"subject":"customer-a","role":"CUSTOMER"}
```

Khi xác định status phiên trong ZAP, một chiến lược là dùng **verification URL** đến endpoint này kết hợp điều kiện **logged-in** dựa vào nội dung JSON đặc trưng đã xác minh, và **logged-out** khi endpoint trả trạng thái guest. Những vị trí cấu hình và kiểu regex/tiêu chí hỗ trợ cụ thể phụ thuộc phiên bản và add-on.

Một ví dụ logic (không phải cú pháp cấu hình ZAP có thể copy-paste):

```text
Verification request:
  GET /api/me  (bằng session của ZAP user)

Logged-in condition:
  HTTP 200
  AND JSON Content-Type
  AND authenticated == true
  AND subject == expected_test_user

Logged-out condition:
  HTTP 401/403 theo hợp đồng API
  OR redirect tới login/IdP
  OR JSON authenticated == false
```

Nếu phiên bản ZAP chỉ hỗ trợ điều kiện đơn giản hơn, bạn có thể cần **bước xác minh độc lập** từ test runner hoặc custom verification. Không nên coi một regex `200 OK` hoặc chuỗi “Welcome” là đủ. Với mã JSON chứa nhiều field, ưu tiên **parse JSON theo cấu trúc** khi dùng test ngoài ZAP; regex đơn thuần dễ sai khi format/whitespace thay đổi.

### 7.4. Trình tự kiểm tra ZAP trước khi quét

1. Xác nhận context bao gồm host, path và API trong phạm vi được duyệt.
2. Dùng tài khoản test có quyền rõ ràng; kiểm tra identity trong browser/test.
3. Chạy authentication flow và gọi canary **qua chính session mà scanner sẽ dùng**.
4. Kiểm tra ZAP History thấy request canary và endpoint bảo vệ, không chỉ `/login`.
5. Tạo một phép thử **guest negative** để biết điều kiện verification có phân biệt hai trạng thái.
6. Kiểm tra cookie/token/CSRF lifecycle và login expiry trong khoảng thời gian quét.
7. Bắt đầu **passive analysis hoặc bước scan được cấp quyền riêng** chỉ khi preflight đạt.
8. Trong và sau lượt quét, xác nhận canary/identity và đọc các response đáng ngờ.
9. Nếu phiên bị mất, ghi **thời điểm, URL đã thực sự quét được và phần cần chạy lại**, không tiếp tục giả định coverage đầy đủ.

Một ZAP Context có thể gắn **nhiều users/roles** để kiểm thử các lớp quyền khác nhau. Điều này cần session riêng và ma trận kỳ vọng, không dùng một tài khoản admin làm bằng chứng mọi user route đã được kiểm tra.

## 8. Đọc ZAP History, Sites và kết quả scan

Sau lượt quét, việc quan trọng là **xác định những request bảo vệ đã được gửi và phản hồi**. Một báo cáo có 0 alert nhưng chỉ có traffic tới trang login cần được xử lý như **coverage gap**.

### 8.1. Đối chiếu đường redirect trong History

Ví dụ luồng minh họa:

```text
Timestamp   Method  Host                    Path            Status
10:00:00    GET     staging.example.test    /orders         302
10:00:00    GET     staging.example.test    /login          200
10:00:01    GET     staging.example.test    /static/app.js   200
10:00:02    GET     staging.example.test    /orders/123     302
10:00:02    GET     staging.example.test    /login          200
```

Đây là bằng chứng của **một lượt request bị chuyển về login**, chưa chứng minh các chức năng ở `/orders` hay `/orders/123` đã được xử lý bằng phiên hợp lệ. Kết quả 200 của file `app.js` cũng không giúp xác minh quyền API.

Nếu scanner ghi lại nhiều URL nhưng mọi URL trả **cùng một trang login**, ta không được đếm mỗi URL như một endpoint đã quét bảo mật thành công. Cần **nhóm theo method+route, role, session và kết quả xác minh**, không chỉ đếm request hay mã 200.

### 8.2. Sites tree có thể tạo cảm giác đã “khám phá”

Một URL `/orders` trong Sites có thể có nghĩa là ZAP đã **quan sát đường dẫn**, không nhất thiết là đã nhận HTML/JSON nội dung thật của route. Thậm chí một URL bị chặn ở gateway vẫn có thể xuất hiện ở cây Sites.

Hãy giữ tối thiểu:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| Target method + route | `GET /api/orders/{id}` | Phân biệt các chức năng |
| Expected role/tenant | `customer-a / tenant-a` | Xem đúng quyền |
| Session verification | Canary `/api/me` trả identity A | Chứng minh đã có phiên |
| Response status/content-type | `200 application/json` | Tránh nhầm HTML login |
| Assertion về nội dung | Có ID đơn test thuộc A | Tránh đánh giá chỉ theo status |
| Redirect/final URL | Không đi tới `/login`/IdP | Chỉ báo quan trọng |
| Scanner/test provenance | ZAP authenticated user, API test J05 | Tái kiểm tra được |
| Confidence/coverage | Confirmed in scope / not observed / incomplete | Báo cáo đúng giới hạn |

### 8.3. Khi nào cần gắn nhãn “analysis incomplete”?

Ví dụ:

- scanner chỉ thu được login/IdP và assets, không có protected canary;
- không chứng minh được login thực sự thành công cho user được cấu hình;
- API trả 200 HTML login nhưng test kỳ vọng JSON đơn hàng;
- phiên hết hạn một phần scan, không biết những request nào đã bị redirect;
- chỉ tài khoản admin chạy được nhưng report ghi “customer coverage”;
- proxy bypass khiến request browser không được ZAP thấy;
- login có MFA/SSO mà cấu hình ZAP chưa hoàn tất;
- scanner job lỗi parser/network nhưng CI coi log trống là “no findings”.

**Không nên đổi những trường hợp này thành “false positive”** của một finding bảo mật, cũng không xem chúng là “không tìm thấy lỗ hổng”. Đây là **thiếu khả năng xác minh hoặc thiếu độ bao phủ** và phải được xử lý riêng.

## 9. Kiểm tra bằng Playwright: đừng chỉ assert HTTP 200

Playwright có thể kiểm tra cả **browser navigation, DOM, API và session**. Ví dụ dưới đây là mẫu test dành cho một **ứng dụng lab giả định** có `/login`, `/orders` và `/api/me`; trong ứng dụng thật phải thay URL, selector, field JSON và contract theo bản triển khai.

### 9.1. Test dương: phiên thực sự đăng nhập và tới route

```typescript
// tests/authenticated-canary.spec.ts
import { test, expect } from '@playwright/test';

test('customer-a thực sự tới vùng được bảo vệ', async ({ page }) => {
  const email = process.env.LAB_TEST_EMAIL;
  const password = process.env.LAB_TEST_PASSWORD;
  if (!email || !password) {
    throw new Error('Missing isolated test identity');
  }

  // Cấu hình baseURL tới staging được cấp quyền trong playwright.config.
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();

  // Kiểm tra thật sự rời login và hiển thị phần có quyền.
  await page.goto('/orders');
  await expect(page).toHaveURL(/\/orders(?:[?#]|$)/);
  await expect(page.getByTestId('orders-private-marker')).toBeVisible();

  // APIRequestContext gắn với page dùng cookie của context browser này.
  // maxRedirects: 0 giúp không che chuyển hướng tới trang đăng nhập.
  const response = await page.request.get('/api/me', {
    maxRedirects: 0,
  });
  expect(response.status()).toBe(200);
  expect(response.headers()['content-type']).toContain('application/json');

  const identity = await response.json();
  expect(identity.authenticated).toBe(true);
  expect(identity.subject).toBe('customer-a');
  expect(identity.role).toBe('CUSTOMER');
});
```

Những assertion này bổ sung cho nhau:

- URL của browser không quay lại login theo route dự kiến;
- marker DOM của trang bảo vệ xuất hiện;
- **server** xác nhận phiên đang dùng đúng identity và role qua API;
- response canary đúng JSON, tránh đọc HTML login như JSON thành công.

Nếu UI dùng SPA giữ nguyên URL khi hiển thị login component, bước `toHaveURL` có thể không đủ; **marker + canary** là bằng chứng quan trọng hơn. Nên xác minh marker chỉ xuất hiện khi nội dung đã được tải thật và không phải mock/cache.

### 9.2. Test âm: guest phải bị từ chối

```typescript
import { test, expect } from '@playwright/test';

test('guest không nhận authenticated canary', async ({ browser }) => {
  const context = await browser.newContext({
    storageState: { cookies: [], origins: [] },
  });
  try {
    const response = await context.request.get('/api/me', {
      maxRedirects: 0,
    });

    // Minh họa hợp đồng lab: JSON API phải trả 401 cho guest.
    expect(response.status()).toBe(401);
  } finally {
    await context.close();
  }
});
```

Để ví dụ hoạt động, Playwright phải có `baseURL` và endpoint canary như mô tả; trong dự án thật điều chỉnh status kỳ vọng theo thiết kế được kiểm chứng. Nếu guest cũng được `200 authenticated:true`, đây có thể là lỗi chính sách ở canary hoặc test đang dùng session không thực sự riêng, cần điều tra.

**Cẩn thận khi áp dụng:** `storageState` có thể chứa cookie/token và là một **artifact nhạy cảm**. Ví dụ guest dùng state rỗng để tránh mang phiên; các test user khác phải tách context. Khi dùng login setup hoặc lưu state, bảo vệ file, quyền xem và thời gian lưu tương ứng.

### 9.3. Test API chức năng sau khi đã có canary

Không dừng ở identity. Nếu mục tiêu là `GET /api/orders`, hãy thêm:

```typescript
// Giả định test chạy trong page context đã đăng nhập như ca trước.
const ordersResponse = await page.request.get('/api/orders', {
  maxRedirects: 0,
});
expect(ordersResponse.status()).toBe(200);
expect(ordersResponse.headers()['content-type']).toContain('application/json');

const orders = await ordersResponse.json();
expect(Array.isArray(orders)).toBe(true);
// Kiểm tra fixture/order ownership theo hợp đồng thật của ứng dụng.
```

Một JSON array rỗng **có thể hợp lệ** khi user không có đơn; nếu muốn chứng minh có dữ liệu bảo vệ được tải, nên tạo fixture thuộc test user và assert đúng dữ liệu. Không dùng response chứa PII thật chỉ để có một marker nhận diện.

### 9.4. Nếu test runner dùng proxy ZAP

Khi Playwright được cấu hình gửi traffic qua ZAP, ngoài những assertion trên, cần kiểm tra **ZAP History** có request `/api/me` và `/api/orders` với thời điểm, host và session tương ứng.

Một browser test chạy thành công không đảm bảo ZAP thu traffic: proxy bypass, cache, service worker, network mocking hoặc cấu hình khác có thể làm History trống. **Test xác thực và test capture là hai điều kiện độc lập**, đều cần có bằng chứng khi pipeline tuyên bố “authenticated DAST coverage”.

## 10. Chiến lược giám sát phiên trong scan dài

Với lượt quét dài, xác minh canary **chỉ một lần trước scan** là chưa đủ. Phiên có thể hết hạn, người dùng bị logout, token refresh thất bại hoặc scanner thay cookie jar ở giữa.

### 10.1. Mốc kiểm tra gợi ý

```text
T0: trước khi scan
    - authenticated canary hợp lệ?
    - đúng user/role/tenant?
    - guest negative test đạt?

T1: sau bước discovery đầu
    - request protected routes có xuất hiện?
    - content-type/schema đúng?

T2: trong scan hoặc sau nhóm request quan trọng
    - session canary vẫn hợp lệ?
    - có redirect login lặp lại hoặc 401 tăng đột ngột?

T3: sau scan
    - canary còn hợp lệ hoặc có ghi lại lần mất phiên?
    - số route bảo vệ thực sự được tiếp cận là bao nhiêu?

Decision:
    - nếu canary / protected assertions thất bại,
      đánh dấu phần coverage bị ảnh hưởng là INCOMPLETE.
```

Tần suất kiểm tra tùy thời gian quét, TTL token, chi phí canary và khả năng công cụ. Không nên đặt canary quá tốn tài nguyên hoặc thay đổi trạng thái. Với hệ thống có token rất ngắn, cần thiết kế refresh/re-auth có kiểm soát và vẫn **ghi lại khoảng thiếu bằng chứng** khi nó xảy ra.

### 10.2. Phát hiện tỷ lệ login bất thường

Một cảnh báo vận hành có thể dựa trên số lượng response chuyển hướng tới login, status 401/403 hoặc số lần canary thất bại. Tuy nhiên, **không dùng tỷ lệ đơn lẻ** như “hơn 20% request 302 thì fail” cho mọi ứng dụng: redirect có thể là hành vi hợp lệ của OAuth hoặc canonical URL.

Nên kết hợp:

- những **route bắt buộc** phải tiếp cận được;
- số phiên/role được xác minh;
- các response của **protected endpoint** có đúng kiểu dữ liệu không;
- tỷ lệ request redirect login **sau khi đăng nhập**, không gộp traffic guest cố ý;
- thời điểm canary chuyển từ authenticated sang guest;
- số finding/scan request trong khoảng phiên hợp lệ.

### 10.3. Ghi độ bao phủ thực sự

Ví dụ test plan có 12 cặp **method+route bảo vệ** và runner xác nhận 9 cặp đã được gọi với phiên authenticated đúng role; 3 cặp còn lại bị redirect login hoặc chưa quan sát. Có thể ghi:

```text
Protected-route observation coverage = 9 / 12 = 75%
Session verification = passed at T0/T1, failed at T2
Effective security-test coverage = phải đánh giá riêng theo test assertions
Overall status = INCOMPLETE, cần chạy lại phần bị ảnh hưởng
```

Con số 75% chỉ mô tả **mức quan sát route trong scope đã biết**, không phải “75% an toàn” và không đồng nghĩa 9 route đã được kiểm thử mọi role, input hoặc trạng thái.

## 11. Đối chiếu SAST và DAST khi phiên không hợp lệ

Semgrep và CodeQL có thể tìm bằng chứng về đường mã, còn ZAP xác minh hành vi HTTP của ứng dụng **trong scope runtime đã truy cập**. Khi ZAP bị đưa về login, cần hiểu đúng ý nghĩa của kết quả.

### 11.1. Ví dụ mã có nghi vấn phân quyền

```java
@RestController
public class OrdersController {

    @GetMapping("/api/orders/{id}")
    public OrderDto readOrder(@PathVariable String id) {
        return orderService.findById(id);
    }
}
```

Một phép rà SAST có thể nghi ngờ thiếu kiểm tra chủ sở hữu/tenant ở controller/service. Nhưng chỉ nhìn snippet **chưa đủ kết luận**: authorization có thể nằm ở method security, service, repository hoặc filter. Để xác minh BOLA cần đọc policy và thực hiện test với chủ thể A/B, tài nguyên có thật.

Nếu ZAP với user Bob luôn bị đưa về login, nó **chưa kiểm tra được** điều kiện “Bob đã đăng nhập nhưng không được đọc đơn A”. Không thể dùng kết quả ZAP “0 alerts” để bác bỏ nghi vấn SAST.

### 11.2. Phân biệt false positive và thiếu coverage

| Tình huống | Phân loại hợp lý | Vì sao? |
| --- | --- | --- |
| Semgrep báo SQL injection nhưng driver dùng SQL cố định + bind parameters đã xác nhận | **Có thể false positive** đối với giả thuyết nối SQL text | Có bằng chứng mã bác bỏ nguy cơ cụ thể |
| CodeQL báo XSS trong route nội bộ; ZAP chỉ thấy `/login` | **Chưa xác minh runtime / analysis incomplete** | Không có bằng chứng sink được truy cập bằng phiên hợp lệ |
| ZAP báo thiếu header ở trang login | **Finding tại trang login**, không phải mặc nhiên ở trang admin | Chỉ nên gắn scope đã thấy |
| ZAP có 200 HTML login cho `/api/orders`, parser test kỳ vọng JSON | **Authentication failure / invalid test** | 200 không khớp nội dung chức năng |
| Guest không truy cập được `/api/orders`, nhưng Bob đã đăng nhập vẫn đọc đơn Alice | **Có thể confirmed BOLA** nếu đối chứng, policy và response phù hợp | Cơ chế authentication không giải quyết object authorization |
| Công cụ quét 0 alerts vì sai context, thiếu script login | **Coverage gap**, không phải “secure” | Không đủ quan sát để kết luận về ứng dụng |

### 11.3. Cảnh báo sai của detector mất phiên

Không chỉ scanner DAST có false positive; **hệ kiểm tra xác thực** cũng có thể báo nhầm nếu:

- URL chứa `/login` như một phần của redirect hợp lệ trước khi trở lại nội dung bảo vệ;
- trang bảo vệ có link “Login” chung ở header;
- API trả 403 **đúng policy** cho một thao tác không được phép dù user vẫn authenticated;
- trang dùng `/login` như slug nội dung nhưng server identity còn hợp lệ;
- một request asset/callback công khai bị dùng để suy toàn bộ session.

Lý do phải dùng canary và negative test là để đánh giá **trạng thái phiên** độc lập với dấu hiệu dễ trùng.

## 12. Đưa preflight authentication vào CI/CD

Một pipeline DAST có giá trị chỉ khi nó nói rõ: **đã quét bản triển khai nào, bằng danh tính gì, và đường bảo vệ nào đã thực sự được chạm tới**. Việc scanner process kết thúc với exit code 0 chỉ chứng minh tiến trình hoàn tất theo tiêu chí riêng, không phải scanner đã xác thực hoặc quét đủ.

### 12.1. Vị trí của kiểm tra phiên trong pipeline

```mermaid
flowchart TD
    PR[Commit / pull request] --> SAST[Semgrep + CodeQL trên source]
    PR --> BUILD[Build & deploy staging cô lập]
    BUILD --> FIXTURE[Tạo account / tenant / dữ liệu giả]
    FIXTURE --> AUTH[Thực hiện login test qua cơ chế được phép]
    AUTH --> NEG[Guest negative check]
    NEG --> CANARY[Authenticated canary đúng user/role]
    CANARY --> READY{Canary + protected route OK?}
    READY -->|Không| FAIL[Fail-closed: DAST NOT RUN / INCOMPLETE]
    READY -->|Có| ZAP[ZAP browse / passive / scan đã cấp quyền]
    ZAP --> RECHECK[Kiểm tra canary trong/sau scan]
    RECHECK --> COVER[Coverage, redirect patterns, response schema]
    COVER --> GATE{Authenticated coverage đạt yêu cầu?}
    GATE -->|Không| FAIL
    GATE -->|Có| TRIAGE[Đánh giá alert, kết hợp SAST & test API]
    TRIAGE --> REPORT[Report & regression tests]
```

Nếu preflight thất bại, **không nên tiếp tục chạy active scan** với mục tiêu “đợi nó tự đăng nhập” trừ khi đó là cơ chế được cấu hình, kiểm chứng và phê duyệt của công cụ. Cần sửa auth flow trước. Nếu phiên mất sau 20 phút, đánh dấu phần thời gian đó có độ bao phủ không đáng tin rồi chạy lại các kiểm tra bị ảnh hưởng.

### 12.2. Mẫu workflow mang tính kiến trúc

Các script dưới đây là **tên bước giả định**, không phải file thực sự đã được tạo; nhóm phải tự xây dựng dựa trên ZAP/Playwright và hạ tầng của mình.

```yaml
# Pseudocode CI - cần điều chỉnh cú pháp runner và scripts của dự án.
steps:
  - name: Deploy approved staging artifact
    run: ./ci/deploy-staging.sh

  - name: Seed synthetic identities and protected resources
    run: ./ci/seed-auth-fixtures.sh

  - name: Start scoped ZAP and prepare test authentication
    run: ./ci/start-zap.sh

  - name: Verify guest and authenticated canaries
    run: npm run test:security:auth-preflight

  - name: Run approved authenticated discovery / passive checks
    run: ./ci/run-zap-authenticated.sh

  - name: Verify session and route coverage after scan
    run: npm run test:security:auth-postflight

  - name: Publish sanitized inventory and findings
    run: ./ci/publish-safe-reports.sh

  - name: Cleanup sessions and test data even after failure
    run: ./ci/cleanup-staging.sh
```

Trong workflow thật, cleanup phải dùng cơ chế **luôn chạy** của nền tảng (ví dụ `if: always()` trong GitHub Actions, finalizer hoặc teardown), chứ không chỉ đặt bước cuối rồi hy vọng không có job nào dừng sớm.

### 12.3. Điều kiện gate tối thiểu

| Điều kiện | Đạt khi nào? | Nếu không đạt |
| --- | --- | --- |
| Staging đúng build | Artifact/commit trùng phiên bản cần đánh giá | **Infrastructure/preflight failure** |
| Auth test credential | Account test hợp lệ, không lộ secret vào log | **Auth setup failure** |
| Guest negative | Không có identity authenticated khi không có session | **Canary invalid / auth policy issue** |
| Authenticated canary | Server xác nhận đúng user/role/tenant | **DAST blocked: invalid session** |
| Protected route | Trả content type/schema và fixture kỳ vọng | **Invalid coverage**, không chỉ “status failed” |
| ZAP capture | History thấy request thực đến protected API | **Proxy/capture gap** |
| Session recheck | Không mất phiên không kiểm soát trong phần scan được dùng làm bằng chứng | **Partial/incomplete scan** |
| Security tests | Các test phân quyền và kịch bản trọng yếu đạt | **Security regression** |
| Report safety | Log/HAR không lộ credentials và PII | **Artifact security failure** |

Một finding SAST thực sự nghiêm trọng vẫn phải được xử lý theo chính sách, ngay cả khi DAST không chạy được vì lỗi xác thực. Ngược lại, lỗi authentication preflight không tự chứng minh có lỗ hổng bảo mật trong ứng dụng; nó là **lỗi quy trình kiểm thử** cần khắc phục.

### 12.4. Lưu ý quyền CI và secret

- Tài khoản dùng cho scan phải là **test account**, có scope tối thiểu đủ cho kịch bản, không dùng admin mặc định để “truy cập được nhiều hơn”.
- Credentials/token lưu ở secret store của CI, không đặt trong code, URL hoặc dòng lệnh hiển thị public.
- Không cấp production secret cho pull request từ nguồn chưa tin cậy.
- Nếu CI upload HAR, ZAP session hoặc screenshot, phải áp dụng **redaction, ACL và thời hạn lưu**. HTTP 302 có thể chứa mã/tokens trong `Location`.
- Sau run, đóng phiên, xóa fixture và thu hồi token test theo thiết kế.
- Khi chạy nhiều vai trò, tách context/session để không trộn bằng chứng của Alice với Bob hoặc admin.

## 13. Một báo cáo kiểm chứng “scanner bị chuyển login” nên ghi gì?

Hồ sơ cần cho người vận hành biết **vì sao scanner không quét được và phải sửa ở đâu**, đồng thời tránh tuyên bố hệ thống đã an toàn.

### 13.1. Mẫu báo cáo gọn có thể áp dụng

```text
Finding / Run ID:
Target build, commit, environment:
Approved scope (hosts, protected method+routes):
Scanner/engine and version:
Authentication method / Context / test user role:
Test identity: <synthetic user label, no password/token>

Preflight:
  Guest canary: PASS | FAIL | NOT RUN
  Authenticated canary: PASS | FAIL | NOT RUN
  Expected vs actual subject/role:
  Protected business route assertion:

During scan:
  Requests to protected method+routes:
  Requests redirected to login/IdP:
  First observed session failure timestamp:
  Evidence: History IDs, sanitized redirect chain, content type/schema
  Scanner status / process exit code:

Postflight:
  Canary result:
  Protected route coverage and test assertions:
  Unobserved / partial methods, roles and states:

Disposition:
  AUTH_VALID | AUTH_FAILURE | PARTIAL_COVERAGE | ANALYSIS_INCOMPLETE
  Security findings confirmed separately:
  Confidence and remaining assumptions:
  Fix owner / action / re-run plan:
  Artifact access controls and data redaction:
```

Không nên đặt tên trạng thái `AUTH_VALID` là “SECURE”. Auth hợp lệ chỉ là **tiền đề** để quét các bề mặt bảo vệ, không phải kết luận không có vulnerability.

### 13.2. Ví dụ kết luận giới hạn theo bằng chứng

Giả sử một run ghi:

```text
Scope: GET /api/orders, GET /api/orders/{id}, POST /api/orders/{id}/cancel
Expected user: customer-a (tenant-a)
Preflight /api/me: HTTP 200 JSON subject=customer-a
10:20:00 /api/orders: HTTP 200 JSON, correct fixture
10:35:10 /api/orders/ORDER-A: HTTP 302 -> /login -> 200 HTML
10:35:12 /api/me: HTTP 401
Scanner process: exited 0, report says 0 alerts
```

Kết luận đúng:

> “Lượt quét đã xác thực thành công tại thời điểm preflight nhưng **mất phiên trong quá trình chạy**. Sau 10:35:10, request tới route bảo vệ chuyển về trang login; báo cáo `0 alerts` **không thể dùng làm bằng chứng các endpoint còn lại an toàn**. Phân loại: **PARTIAL_COVERAGE / AUTH_FAILURE**, cần sửa vòng đời session và chạy lại phần bị ảnh hưởng.”

Không nên ghi:

> “Ứng dụng không có lỗ hổng vì scanner chạy thành công và nhận HTTP 200.”

### 13.3. Mức tin cậy và phạm vi

Khi có redirect chain, canary 401 và HTML login, bạn có thể có **confidence cao rằng phiên scan đã mất hiệu lực** tại thời điểm cụ thể, nhưng chưa biết nguyên nhân là cookie hết hạn, timeout, SSO hay worker khác logout. Vì vậy:

- **Kết luận đã xác minh:** scanner không còn authenticated trong một khoảng thời gian.
- **Nguyên nhân chưa xác minh:** session timeout, refresh lỗi hoặc cấu hình proxy.
- **Mức bao phủ:** những request/route bị ảnh hưởng không được xem là đã quét bằng session đúng.
- **Hành động:** điều tra cookie lifecycle, fix, chạy lại và test xác nhận.

Confidence của **vấn đề coverage** và severity của **lỗ hổng SAST/DAST** là hai trục khác nhau; không cần tạo severity “Critical vulnerability” chỉ vì scanner bị logout.

## 14. Bài tập thực hành: xử lý bốn trường hợp “scanner thành công giả”

### Bài 1. 302 thành 200

Bạn nhận chuỗi:

```text
GET /admin/reports   → 302 Location: /login
GET /login           → 200 text/html
ZAP scan status      → completed; 0 alerts
```

**Câu hỏi:** có thể báo “admin reports đã được kiểm tra bảo mật” không? Bạn cần chứng minh điều gì trước khi quét?

**Đáp án:** không. Scanner chỉ quan sát request bị chuyển hướng tới login. Cần user test có quyền phù hợp, authentication canary đúng identity/role, request tới `/admin/reports` nhận nội dung bảo vệ đúng ngữ cảnh, rồi thực hiện các kịch bản kiểm tra được cấp quyền. `0 alerts` chỉ nói không có alert trong những gì scanner thực sự đã xử lý.

### Bài 2. API JSON trả HTML login

Test kỳ vọng `GET /api/orders` trả JSON:

```text
Actual status:       200
Actual Content-Type: text/html
Actual body:         <html><title>Sign in</title>...</html>
Test assertion:      status == 200  (PASS)
```

**Câu hỏi:** test thiếu gì?

**Đáp án:** thiếu kiểm tra **Content-Type**, JSON schema, authenticated identity và dữ liệu/fixture thuộc vai trò. Có thể bổ sung chặn auto-follow redirect ở client, kiểm tra `/api/me` trước/sau và xác nhận final URL/điều kiện render. 200 ở đây không chứng minh API orders đã chạy bằng phiên hợp lệ.

### Bài 3. SPA giữ nguyên URL

Playwright truy cập `/orders`, URL không đổi, response document là 200 nhưng giao diện hiển thị form login. Một detector chỉ kiểm tra URL nói “authenticated”.

**Câu hỏi:** làm sao tăng độ tin cậy?

**Đáp án:** kiểm tra server-side canary với subject/role, marker DOM đặc trưng của trang orders đã tải dữ liệu thật, network request tới API orders, Content-Type/schema và trạng thái của request. URL chỉ là tín hiệu yếu với client-side routing.

### Bài 4. Phiên A bị trộn với B

Hai worker CI dùng chung cookie jar. Preflight của worker A trả `customer-a`. Sau đó worker B đăng nhập `customer-b` và worker A quét `/orders`; canary của A giờ trả `customer-b`, nhưng các request vẫn trả 200.

**Câu hỏi:** có được giữ kết quả A như “đã quét bằng customer-a” không?

**Đáp án:** không. Status 200 không xác nhận đúng identity; phải đánh dấu phần scan A kể từ lúc lẫn phiên là **invalid/partial**, tách cookie jar và test account hoặc browser context, xác định thời điểm đổi identity và chạy lại. Cần kiểm tra quyền A/B bằng session tách biệt.

### Bài 5. Semgrep/CodeQL và ZAP đưa ra kết quả khác nhau

CodeQL báo đường HTTP input tới SQL text trong một route sau đăng nhập. ZAP `0 alerts` nhưng History chỉ có `/login` và assets.

**Câu hỏi:** có đủ bằng chứng đóng finding CodeQL là false positive không?

**Đáp án:** không. ZAP không tới được route, vì vậy chưa có bằng chứng runtime bác bỏ đường tĩnh. Cần rà mã, driver, validation/parameterization, sửa cấu hình auth/capture, kiểm chứng trong scope được phép. Nếu sau đó chứng minh SQL text cố định và input được bind đúng qua wrapper, có thể đánh giá false positive của **giả thuyết SQL injection cụ thể** bằng bằng chứng mã, không nhờ “0 alerts” của một scan thiếu coverage.

## 15. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “HTTP 200 là đã vào được endpoint bảo vệ.” | Có thể là **trang login 200**, SPA shell hoặc JSON thông báo lỗi; phải kiểm tra nội dung và phiên. |
| “ZAP completed là quét đủ.” | Hoàn thành tiến trình không bảo đảm **authenticated coverage**. |
| “ZAP Sites có `/orders` nên route đã được test.” | Sites có thể chỉ ghi nhận URL bị redirect; cần request/response + identity + assertion. |
| “Mọi redirect đều có vấn đề.” | Một số redirect hợp lệ; cần xem đích cuối và kết quả xác thực. |
| “Có cookie trong browser là scanner dùng được.” | Scanner có thể dùng cookie jar hoặc client khác, domain/path/expiry khác. |
| “Chỉ cần tìm chữ Login trong HTML.” | Template chung có thể chứa chữ đó; cần canary và negative test. |
| “Chạy bằng admin kiểm tra được quyền user thường.” | Admin có thể vượt qua kiểm soát mà user thường phải chịu; cần test A/B/role/tenant riêng. |
| “401/403 luôn là lỗ hổng.” | Có thể là chính sách đúng; với authenticated scan, nó là tín hiệu cần phân loại và đối chiếu. |
| “0 alerts nghĩa SAST finding sai.” | DAST không có coverage đủ để bác bỏ phân tích mã. |
| “Cứ bật ignore TLS errors là sẽ qua được ZAP.” | Che mất lỗi TLS và làm yếu test; dùng trust CA đúng trong lab. |
| “Đã xác thực lúc T0 thì session đúng cả scan.” | Session có thể hết hạn hoặc bị trộn giữa workers; phải recheck. |
| “Scan thất bại auth nên app chắc chắn có vulnerability.” | Thường là **lỗi cấu hình/phạm vi kiểm thử**; không tự là điểm yếu của ứng dụng. |

## 16. Checklist phát hiện scanner bị chuyển về login

- [ ] Đã xác định **URL bảo vệ, method, role, tenant và fixture** thật cần kiểm tra?
- [ ] Đã ghi target commit/build, môi trường và scope được cấp quyền?
- [ ] Authentication canary dùng **cơ chế xác thực thật** của ứng dụng, không phải mock?
- [ ] Có **guest negative** để chứng minh canary không trả authenticated cho mọi người?
- [ ] Có **authenticated positive** xác nhận đúng subject/role/tenant, không chỉ status 200?
- [ ] Đã theo dõi **chuỗi redirect**, URL/host cuối và phân biệt login/SSO với route bảo vệ?
- [ ] Đã kiểm tra **Content-Type, JSON schema, marker bảo vệ và dữ liệu test** sau login?
- [ ] Với SPA, có test browser/DOM và network API, không chỉ HTML document 200?
- [ ] ZAP Context bao gồm protected routes; Users, Session Management và Authentication Verification được cấu hình/phê duyệt?
- [ ] Có bằng chứng ZAP History nhận protected traffic bằng **đúng session**, không chỉ browser tự tải trang?
- [ ] Đã xem xét cookie Domain/Path/Secure/SameSite/expiration, CSRF và luồng OIDC/SSO khi cần?
- [ ] Nhiều runner/role đã dùng session riêng, tránh lẫn account?
- [ ] Canary được kiểm tra lại **trong và sau** scan dài, có mốc thời gian mất phiên?
- [ ] Khi có 302→200 login hoặc 200 HTML ở API JSON, có đánh dấu coverage invalid thay vì PASS?
- [ ] Đã phân biệt **request observed**, **authenticated reachability**, **security test executed** và **no finding**?
- [ ] Đã đối chiếu inventory route/spec/code với request có phiên đúng, nêu rõ phần chưa thử?
- [ ] Artifact ZAP/HAR/log đã loại token, cookie, PII và có quyền/TTL lưu phù hợp?
- [ ] CI **fail-closed** khi authentication preflight/postflight thất bại, không coi exit code 0 là bảo đảm?
- [ ] Với finding Semgrep/CodeQL, không dùng “ZAP 0 alerts” thiếu auth coverage làm lý do false positive?
- [ ] Báo cáo có owner, bằng chứng, mức tin cậy, giới hạn, bước sửa và kế hoạch chạy lại?

**Ghi nhớ:** “scanner trả HTTP 200” chỉ có thể chứng minh một request đã nhận response thành công; **nó không chứng minh request đã đến được chức năng bảo vệ bằng phiên hợp lệ**. Để phát hiện thành công giả, hãy kiểm tra redirect chain, URL/host cuối, Content-Type, marker nội dung và đặc biệt là **authentication canary có đối chứng guest và đúng danh tính**. Với ZAP, cần kết hợp Context, user, session và verification cùng History/Sites và kịch bản browser/API. Khi scanner bị chuyển về login, kết luận đúng là **authentication failure hoặc coverage incomplete**, không phải ứng dụng “đã quét sạch”. Cách ghi nhận này giúp kết hợp DAST với Semgrep/CodeQL và xây CI/CD đáng tin cậy hơn.
