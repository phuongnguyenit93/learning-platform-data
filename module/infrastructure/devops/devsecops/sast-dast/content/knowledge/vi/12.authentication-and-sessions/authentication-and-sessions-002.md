# Cấu hình cookie phiên và token truy cập cho scanner

Một lượt DAST chỉ có ý nghĩa khi các request kiểm thử đi vào ứng dụng **dưới danh tính, vai trò và trạng thái phiên đúng như kế hoạch**. Nếu scanner mất cookie, gửi bearer token đã hết hạn, dùng nhầm tài khoản admin hoặc không đi qua bước đăng nhập, báo cáo có thể ghi **“0 findings”** dù các endpoint quan trọng chưa từng được kiểm thử.

Trong chương **Đăng nhập và phiên** của module **DEVSECOPS_SAST_DAST**, bài học này trình bày cách cấu hình **cookie phiên (session cookie)** và **access token** cho scanner khi kiểm thử ứng dụng web/API. Trọng tâm là **OWASP ZAP** và các kịch bản kiểm thử động có xác thực, đồng thời chỉ ra cách dùng Semgrep/CodeQL để hỗ trợ rà soát source code về vòng đời phiên, phân quyền và rò rỉ thông tin xác thực.

Mục tiêu không phải làm cho scanner “đăng nhập được bằng mọi giá”, mà là làm sao để mỗi yêu cầu kiểm thử có **đúng danh tính, đúng tài nguyên, đúng thời hạn, đúng giới hạn quyền** và bằng chứng thu được đủ để xác minh kết quả.

Sau bài học, bạn có thể:

1. Phân biệt phiên máy chủ qua cookie, bearer access token, refresh token và ID token.
2. Đọc các thuộc tính `Set-Cookie` như `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, `Expires` và `Max-Age`.
3. Cấu hình cách scanner đăng nhập, giữ phiên, kiểm tra trạng thái xác thực và nhận ra phiên đã hết hạn.
4. Xây kịch bản nhiều tài khoản để kiểm tra quyền theo role, tenant và object mà không trộn phiên.
5. Xử lý CSRF token, chuyển hướng, header `Authorization`, token hết hạn và cơ chế refresh một cách có kiểm soát.
6. Bảo vệ secret trong CI, log, proxy history và báo cáo DAST.
7. Phân biệt kết quả “chưa kiểm được vì auth lỗi” với “đã kiểm và không quan sát thấy lỗ hổng”.

## 1. Nhìn đúng bài toán: scanner cần loại danh tính nào?

Một pipeline DevSecOps có thể cần nhiều credential, nhưng chúng **không hoán đổi cho nhau**.

| Danh tính / credential | Nơi sử dụng | Mục đích | Không nên nhầm với |
| --- | --- | --- | --- |
| **CI job identity** | Repository, cloud hoặc secret manager | Checkout source, lấy cấu hình kiểm thử hoặc ghi artifact | Tài khoản ứng dụng được quét |
| **ZAP control/API credential** | Giao diện điều khiển ZAP khi được bật | Ra lệnh cho chính scanner, quản lý job/context | Cookie đăng nhập vào ứng dụng mục tiêu |
| **Target user session cookie** | HTTP request tới ứng dụng đang kiểm thử | Đại diện phiên đăng nhập của Alice/Bob/admin test | Access token OAuth2 hoặc khóa điều khiển ZAP |
| **Target API access token** | `Authorization: Bearer ...` hoặc cơ chế API được định nghĩa | Gọi API trong phạm vi quyền của principal được cấp | ID token, refresh token |
| **Refresh credential** | Token endpoint của identity provider | Xin access token mới theo quy trình cho phép | Credential mặc định gửi tới mọi API endpoint |
| **Registry/API integration token** | Tải package, công cụ báo cáo kết quả | Hỗ trợ pipeline SAST/DAST | Danh tính người dùng cần kiểm thử quyền đối tượng |

**Ví dụ:** job CI dùng workload identity để đọc secret manager, lấy tài khoản `buyer-a-test`, sau đó cấu hình ZAP đăng nhập vào `https://staging.example.test`. Ba danh tính **CI**, **ZAP** và **buyer A** có phạm vi và vòng đời khác nhau. Bảo vệ được một lớp không tự bảo vệ hai lớp còn lại.

### 1.1. Authentication và authorization là hai kết quả khác nhau

- **Authentication:** “Request này đến từ Alice hay Bob? Phiên/token còn hợp lệ không?”
- **Authorization:** “Alice có quyền `GET /api/orders/B2` hay không?”
- **Session management:** “Làm sao giữ đúng danh tính qua nhiều request, tránh dùng nhầm hoặc hết hạn?”
- **Business state:** “Đơn B2 đã được tạo, thuộc Bob, và đang ở trạng thái cho phép kiểm thử chưa?”

Một scanner đăng nhập thành công mới giải quyết một phần. Muốn kiểm BOLA/IDOR phải có **ít nhất hai đối tượng thuộc hai principal khác nhau** và oracle xác định hành vi được phép/bị cấm.

## 2. Hai mô hình xác thực phổ biến

### 2.1. Phiên qua cookie do server quản lý

Trong ứng dụng truyền thống, sau khi kiểm tra credential, server tạo một phiên và trả về cookie chứa **mã phiên** hoặc thông tin xác thực theo thiết kế. Trình duyệt/HTTP client lưu cookie rồi gửi lại trên những request phù hợp.

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser / scanner client
    participant A as Ứng dụng staging
    participant S as Session store
    C->>A: POST /login (credential thử nghiệm)
    A->>S: Tạo session cho buyer-a-test
    S-->>A: Session ID ngẫu nhiên
    A-->>C: Set-Cookie: SESSION=...; Secure; HttpOnly; SameSite=Lax
    C->>A: GET /api/me + Cookie: SESSION=...
    A->>S: Tra cứu session và quyền
    S-->>A: Principal buyer-a-test
    A-->>C: 200 + thông tin danh tính test đã lọc
```

Trong mô hình này, cookie `SESSION` có thể chỉ chứa **một định danh không thể đoán**, còn role và trạng thái phiên nằm ở server. Một số hệ thống dùng cookie có nội dung xác thực được ký/mã hóa; yêu cầu bảo vệ, thay đổi và thu hồi tùy kiến trúc. Không mặc định mọi cookie session đều là JWT hoặc mọi JWT đều nằm trong header.

### 2.2. Bearer access token cho API

API có thể yêu cầu access token:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Accept: application/json
Authorization: Bearer <redacted-test-access-token>
```

Server hoặc API gateway kiểm tra token theo cơ chế tương ứng: chữ ký hoặc trạng thái introspection, thời hạn, issuer, audience, scope/authority và ràng buộc liên quan.

**Bearer token** thường có tính chất: ai có giá trị token hợp lệ có thể sử dụng nó trong phạm vi quyền của token, trừ khi hệ thống có các ràng buộc bổ sung. Vì vậy scanner và pipeline phải coi nó như **secret**, kể cả khi token chỉ dành cho staging.

### 2.3. Không giả định ứng dụng chỉ dùng một mô hình

Có thể xảy ra các thiết kế kết hợp:

- Frontend dùng session cookie, backend gọi API với token.
- SPA dùng một quy trình OIDC, rồi API xác thực bằng bearer token.
- OAuth2 access token được đặt trong cookie theo kiến trúc riêng.
- BFF (*Backend for Frontend*) giữ token ở server và cấp cookie session cho trình duyệt.
- Một ứng dụng có đồng thời endpoint dùng cookie và endpoint dùng bearer token.

Điều quyết định cấu hình scanner là **request thực tế cần có gì để server nhận đúng principal**, không phải tên framework hoặc chữ “OAuth” trong tài liệu.

## 3. Đọc và cấu hình session cookie

Một phản hồi đăng nhập giả định:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"authenticated":true}
```

Ví dụ này dùng cookie theo quy ước `__Host-`. Trình duyệt hiện đại có quy tắc riêng đối với prefix này: phải dùng `Secure`, `Path=/` và **không** dùng thuộc tính `Domain`. Hãy kiểm tra khả năng hỗ trợ của client/scanner thực tế; đừng nghĩ chỉ thêm prefix vào tên là tự tạo được bảo vệ trên mọi HTTP client.

### 3.1. Ý nghĩa các thuộc tính

| Thuộc tính | Tác dụng | Điều cần nhớ khi cấu hình DAST |
| --- | --- | --- |
| **Secure** | Trình duyệt chỉ gửi cookie qua kênh an toàn theo quy tắc của nó | Target nên dùng HTTPS; đừng vô hiệu hóa TLS verification để “sửa” đăng nhập |
| **HttpOnly** | JavaScript trong trình duyệt không đọc được cookie qua `document.cookie` | Không đòi scanner dùng JavaScript để đọc session cookie; proxy/HTTP client vẫn có thể thấy header |
| **SameSite=Strict** | Hạn chế gửi cookie trong các ngữ cảnh cross-site chặt hơn | Một số luồng SSO/cross-site có thể cần thiết kế phù hợp |
| **SameSite=Lax** | Giới hạn cookie cross-site nhưng cho phép một số điều hướng top-level theo quy tắc trình duyệt | Không coi Lax là phương án thay thế mọi kiểm soát CSRF |
| **SameSite=None** | Cho phép sử dụng trong nhiều ngữ cảnh cross-site, tùy chính sách trình duyệt | Trình duyệt hiện đại yêu cầu thêm `Secure`; cần đánh giá CSRF và chính sách cookie bên thứ ba |
| **Path** | Xác định path mà browser áp dụng cookie | Cookie có `Path=/app` không mặc định được gửi tới `/api`; Path không phải ranh giới bảo mật giữa ứng dụng cùng origin |
| **Domain** | Mở rộng phạm vi host/domain phù hợp quy tắc cookie | Tránh domain rộng không cần thiết; host-only cookie thường giảm phạm vi |
| **Max-Age** | Thời gian sống cookie tính theo giây | Cookie có thể còn lưu nhưng session server đã hết hạn |
| **Expires** | Mốc hết hạn cookie theo thời gian | Có thể ảnh hưởng bởi đồng hồ máy/client; kết hợp kiểm tra server-side |
| **SameSite không khai báo** | Trình duyệt có thể áp default theo chính sách của phiên bản | Không phụ thuộc ngầm vào default khi thiết kế bảo mật |

**Chú ý:** `Max-Age` thường được ưu tiên khi cả `Max-Age` và `Expires` được cung cấp. Nhưng **hạn sử dụng cookie ở client không đồng nghĩa thời hạn session phía server**. Máy chủ có thể hủy session sớm, yêu cầu xác thực lại hoặc xoay vòng mã phiên sau đăng nhập.

### 3.2. Domain, Path và host dễ làm scanner mất cookie

Giả sử app đăng nhập trên `auth.staging.example.test` nhưng API ở `api.staging.example.test`.

- Cookie **host-only** do `auth.staging.example.test` cấp sẽ không tự được gửi tới `api.staging.example.test`.
- Nếu mở rộng `Domain`, cookie có thể được gửi cho nhiều subdomain phù hợp, tăng bề mặt cần bảo vệ.
- Cookie có `Path=/portal` có thể không được đính kèm khi request tới `/api/orders`.
- Một redirect sang domain khác có thể làm thay đổi phạm vi cookie hoặc gây lộ thông tin nếu client triển khai sai.

Giải pháp không phải bật `Domain=.example.test` cho mọi cookie theo thói quen. Hãy xác định **kiến trúc SSO/BFF/API thật**, đặt phạm vi cookie nhỏ nhất cho nhu cầu và cấu hình scanner theo đúng host, path, cơ chế auth dự kiến.

### 3.3. Cookie không phân tách theo port

Theo mô hình cookie của trình duyệt, **port không phải một thuộc tính dùng để giới hạn cookie**. Hai dịch vụ trên cùng hostname nhưng khác cổng có thể có tương tác cookie ngoài dự kiến nếu các điều kiện khác phù hợp. Với lab nhiều dịch vụ trên localhost, cần đặt tên cookie, path và môi trường cẩn thận; không xem cổng là ranh giới cô lập bảo mật.

### 3.4. Vòng đời session và rotation

Các trạng thái đáng kiểm:

- **Chưa đăng nhập:** không có session được chấp nhận.
- **Sau đăng nhập:** session đại diện đúng principal/role.
- **Sau nâng quyền hoặc thay đổi ngữ cảnh nhạy cảm:** có cơ chế bảo vệ chống session fixation và quản lý thay đổi danh tính phù hợp.
- **Idle timeout:** session hết hạn sau thời gian không hoạt động theo chính sách.
- **Absolute timeout:** session không kéo dài vô hạn dù có request liên tục.
- **Logout/thu hồi:** session bị vô hiệu hóa theo cơ chế server.
- **Session renewal:** scanner có thể cần tái đăng nhập theo quy trình được cấp phép nếu vẫn ở trong cửa sổ kiểm thử.

Scanner **không nên tự giữ một cookie cố định hàng tuần** chỉ để tránh cấu hình authentication. Hạn chế thiệt hại bằng session test riêng, TTL rõ, cơ chế logout/revoke và dọn dữ liệu sau lượt quét.

## 4. Access token, refresh token và ID token

Trong hệ thống OAuth 2.0 / OpenID Connect (OIDC), nhiều token tồn tại cùng lúc nhưng có mục đích khác nhau.

| Loại token | Dùng để làm gì? | Gửi tới resource API? | Nguyên tắc |
| --- | --- | --- | --- |
| **Access token** | Trình bày quyền truy cập tài nguyên | **Có**, khi đúng audience/authorization scheme của API | Quyền tối thiểu, TTL hữu hạn, giữ bí mật |
| **Refresh token** | Yêu cầu access token mới tại token endpoint | **Không** gửi tới API như bearer token thông thường | Bảo vệ nghiêm ngặt, có chính sách rotation/revocation |
| **ID token (OIDC)** | Truyền thông tin về sự kiện xác thực/danh tính tới client theo giao thức | **Không thay thế access token** để truy cập resource API | Không nhầm ID token với bằng chứng cấp quyền API |
| **Session cookie** | Đại diện phiên ứng dụng theo kiến trúc cookie | Gửi trong `Cookie` theo scope | Quản lý SameSite/CSRF, TTL, session binding |

Access token có thể là **JWT** hoặc **opaque token**. JWT không tự an toàn chỉ vì có ba phần được mã hóa Base64URL; API phải xác minh chữ ký/thuật toán phù hợp, `iss`, `aud`, `exp`, `nbf`, scope và yêu cầu bảo mật liên quan. Opaque token có thể cần introspection hoặc tra cứu ở phía server.

### 4.1. Token scope không đồng nghĩa object permission

Ví dụ token có scope `orders:read`. Scope này có thể cho phép **thao tác đọc đơn**, nhưng không tự chứng minh chủ token được xem **mọi đơn**.

```text
Access token của Alice:
  subject: alice-test
  scope: orders:read
  audience: orders-api
  expires: thời điểm hữu hạn

GET /api/orders/A1 → hợp lệ theo policy sở hữu
GET /api/orders/B2 → phải từ chối nếu B2 thuộc Bob và không được chia sẻ
```

Đây là chỗ scanner cần **hai tài khoản và hai đối tượng**. Một token admin rộng có thể làm phép thử BOLA mất ý nghĩa vì admin được phép đọc cả A1 và B2 theo policy.

### 4.2. Chọn luồng cấp token phù hợp

- **User-delegated access:** dùng quy trình đăng nhập phù hợp với ứng dụng, chẳng hạn Authorization Code + PKCE khi hệ thống hỗ trợ, hoặc token broker dành cho tài khoản test trong môi trường được kiểm soát.
- **Machine-to-machine:** `client_credentials` thích hợp khi thực sự kiểm thử **service identity**, không phải đóng giả buyer A/B.
- **Refresh:** chỉ dùng cơ chế được identity provider hỗ trợ và được đội bảo mật cho phép; không viết refresh token vào log/report.
- **MFA/SSO:** cần phương án tài khoản và workflow test được phê duyệt; không tắt MFA production hoặc thêm bypass bí mật để scanner dễ hoạt động.
- **Resource Owner Password Credentials:** không chọn làm phương án mặc định để tự động hóa đăng nhập OAuth hiện đại; có những hạn chế và rủi ro về trực tiếp thu thập mật khẩu.

**Điểm quan trọng:** workload identity của CI có thể giúp job lấy bí mật từ secret manager nhưng **không biến job thành Alice** trong API. Để kiểm BOLA, vẫn cần danh tính ứng dụng được cấp phép theo vai trò test.

## 5. Các bước xác thực scanner phải thực hiện

Một scanner có xác thực nên có **hợp đồng kiểm tra phiên (authentication contract)** thay vì chỉ một tệp cookie hoặc token.

```mermaid
flowchart TD
    A["Bắt đầu job trong thời gian được phép"] --> B["Lấy credential test từ secret store"]
    B --> C["Đăng nhập hoặc nhận access token đúng cách"]
    C --> D["Gọi endpoint nhận diện an toàn: /api/me"]
    D --> E{"Đúng user, role, tenant và còn hạn?"}
    E -- "Không" --> F["Dừng phần kiểm tra xác thực; báo coverage gap"]
    E -- "Có" --> G["Thực thi operation đã được phép"]
    G --> H{"Session / token còn hợp lệ?"}
    H -- "Có" --> G
    H -- "Không" --> I{"Còn trong cửa sổ và được phép refresh?"}
    I -- "Có" --> C
    I -- "Không" --> F
    F --> J["Redact report, thu hồi / cleanup"]
    G --> J
```

Cần đưa ra giới hạn số lần retry để tránh lockout/tăng tải. Nếu scanner không biết khi nào session hết hạn, nó có thể crawl trang login và báo “0 vulnerabilities” ở vùng riêng tư — một **âm tính giả về độ bao phủ**.

### 5.1. Healthcheck phiên bằng endpoint riêng

Một API giả định có `GET /api/me`:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted>
Accept: application/json
```

Phản hồi giả:

```json
{
  "userId": "buyer-a-test",
  "role": "buyer",
  "tenantId": "tenant-a-test",
  "authenticated": true
}
```

Trước khi test, wrapper/scanner nên xác minh:
- `200` và Content-Type đúng.
- `userId` là **tài khoản dự kiến**, không chỉ “có user bất kỳ”.
- Role/tenant khớp kịch bản.
- Không bị redirect về trang login.
- Session/token còn đủ thời gian hoặc có phương án làm mới được kiểm soát.

Một số ứng dụng không có `/api/me`; khi đó sử dụng chỉ báo authenticated phù hợp với ứng dụng như route thử nghiệm an toàn hoặc đoạn nội dung đáng tin cậy. **Không bật log bearer/cookie thật** chỉ để kiểm chứng danh tính.

### 5.2. Phân biệt lỗi auth với kết quả security check

| Quan sát | Có thể do | Hành động |
| --- | --- | --- |
| Mọi route riêng tư trả `401` | Không có token, token hết hạn, cookie không được gửi | Dừng kết luận về quyền object; kiểm tra login/session |
| Route trả `302` về login | Form auth/cookie scope/redirect không phù hợp | Kiểm tra redirect và dấu hiệu logged out |
| `403` tại POST | Thiếu quyền, thiếu CSRF hoặc policy khác | Phân biệt nguyên nhân, không tự coi 403 là test BOLA pass |
| Chỉ buyer A đăng nhập được | Account buyer B sai/thiếu fixture | Chưa có điều kiện kiểm truy cập chéo |
| Role sau refresh khác kỳ vọng | Token mới được cấp sai scope/context | Dừng kịch bản, kiểm tra quy trình cấp token |
| Cả A1 và B2 trả 404 | Test data chưa seed, URL sai hoặc policy chặn tất cả | Cần **positive control** để chứng minh endpoint hoạt động |
| Một role admin đọc được mọi object | Có thể hợp lệ theo policy | Không dùng làm bằng chứng buyer có quyền đúng |
| Scanner báo “0 alerts” sau logout | Kịch bản đã mất session | Ghi incomplete, không kết luận ứng dụng an toàn |

## 6. Cấu hình ZAP: Context, Authentication, Session Management và Users

OWASP ZAP có các cơ chế để xác định phạm vi và duy trì danh tính khi kiểm thử. Tên mục giao diện, phương pháp xác thực và hỗ trợ tự động hóa có thể khác theo phiên bản/add-on. Hãy dựa trên tài liệu và cấu hình của **phiên bản ZAP đang dùng**, không sao chép một cấu hình mẫu rồi giả định mọi target đều tương đương.

### 6.1. Context: xác định vùng cần kiểm

Một **Context** nên chỉ bao gồm target staging được cho phép:

- URL/host, path được đưa vào.
- Những route hoặc domain phải loại trừ, nhất là thanh toán thật, xóa hàng loạt, webhook ngoài.
- Những điểm truy cập auth/login/logout cần thiết để duy trì phiên.
- Technology hoặc API schema tương ứng nếu công cụ hỗ trợ.
- Chính sách scan, thời hạn, tốc độ và các thao tác được phép.

Không dùng một context chung cho production và staging. Nếu login redirect sang identity provider hoặc service riêng, phạm vi của redirect/authentication cần được thiết kế có chủ đích; **không tự cho phép scanner active-scan toàn bộ bên thứ ba** chỉ vì có redirect qua đó.

### 6.2. Authentication method: mô tả cách đăng nhập

Tùy ứng dụng, có thể cần:

- **Form-based authentication:** lấy login form/CSRF và submit credential theo endpoint.
- **JSON/API authentication:** gửi JSON body/token flow theo API contract.
- **Script-based authentication:** script phù hợp để xử lý bước đặc thù, khi phương thức tích hợp sẵn không đủ.
- **Browser-based authentication:** dùng trình duyệt để thực hiện một số luồng đăng nhập phức tạp khi bản ZAP và add-on hỗ trợ.
- **Manual session bootstrap:** đăng nhập có kiểm soát bằng proxy/browser rồi cấp session đúng phạm vi cho bài test cụ thể.

Không phải mọi dòng trên là tên chế độ nguyên văn của mọi bản ZAP; điều cần kiểm là **ZAP có thể tự duy trì trạng thái đăng nhập phù hợp** với app hay không. Đừng dùng script lấy cookie từ tài khoản thật rồi commit cookie ấy vào source.

### 6.3. Session Management: giữ đúng phiên qua request

Cần chọn cách session được duy trì theo cơ chế ứng dụng:

- Cookie session theo cookie jar, host/path và các thuộc tính phù hợp.
- Bearer token gắn vào **đúng host/route** qua phương pháp cấu hình request/header được hỗ trợ.
- Token refresh/re-authentication khi cần, có kiểm tra thời hạn.
- Hạn chế việc một phiên của user A bị áp sang user B hoặc admin.
- Làm sạch session giữa các kịch bản có principal khác nhau.

**Không đặt một bearer token trong “global replace header” cho mọi request đi qua proxy** nếu ZAP cũng tương tác với domain khác. Header `Authorization` chỉ được gửi đến resource server đúng phạm vi. Cấu hình header rộng có thể rò token qua redirect hoặc request ngoài scope.

### 6.4. User: mỗi tài khoản có context riêng

Với ứng dụng đơn hàng, có thể thiết lập:

| User thử nghiệm | Vai trò | Mục tiêu |
| --- | --- | --- |
| `buyer-a-test` | buyer của tenant A | Đọc đơn A1, thử từ chối đơn B2 |
| `buyer-b-test` | buyer của tenant B | Đọc đơn B2, thử từ chối đơn A1 |
| `support-a-test` | support tenant A | Kiểm trợ giúp trong tenant A, từ chối tenant B |
| `admin-staging-test` | quyền admin test | Kiểm route admin trong staging cô lập |
| Anonymous | không có phiên | Kiểm những route public và chặn route riêng tư |

Mỗi user dùng **credential/session riêng**; không tái sử dụng token admin cho các kịch bản buyer. Tài khoản chỉ nên có quyền phục vụ bài test và dữ liệu giả.

### 6.5. Logged-in và logged-out indicators

Một điểm cấu hình quan trọng là scanner **nhận biết** khi nào request đang xác thực:

- Dấu hiệu logged-in có thể là mã phản hồi, endpoint `/api/me`, nội dung xác định principal hoặc một mẫu ổn định.
- Dấu hiệu logged-out có thể là redirect login, trang đăng nhập, `401` hoặc nội dung thông báo đặc trưng.
- Không dùng một regex quá rộng như “trang có chữ Welcome” nếu nhiều trang công khai cũng chứa nó.
- Với SPA/API JSON, cần xem response dạng JSON và session state; UI có thể chỉ thay đổi sau khi JavaScript cập nhật.

Nếu chỉ báo nhận diện sai, ZAP có thể nghĩ phiên hợp lệ dù đã bị trả về trang login, hoặc đăng nhập lại liên tục dù session đúng.

### 6.6. Anti-CSRF token và các bước đăng nhập

Form/session-based auth có thể yêu cầu token CSRF:

1. GET trang login hoặc endpoint lấy token trước.
2. Nhận cookie và hidden field/header anti-CSRF tương ứng.
3. POST login với credential **và token CSRF hợp lệ**.
4. Server xoay session ID hoặc CSRF token khi cần.
5. Các request ghi tiếp theo phải gửi token/cookie theo chính sách của ứng dụng.

**Không tắt CSRF trên server chỉ để cho ZAP login thành công.** Hãy cấu hình scanner hoặc test client tuân theo flow thật, hay dùng API test harness được cấp phép nếu việc xử lý token không phù hợp với cơ chế scanner đang có.

### 6.7. Checklist cấu hình ZAP theo trình tự

1. Chỉ định Context bao phủ đúng host/operation được phép.
2. Xác định ứng dụng dùng cookie hay bearer token, form/API/SSO.
3. Tạo user test với credential được cấp runtime, không commit.
4. Cấu hình authentication, session management và chỉ báo logged-in/logged-out.
5. Chạy healthcheck `/api/me` cho **từng user** và kiểm role/tenant.
6. Khám phá/crawl hoặc import API contract trong context phù hợp.
7. Chạy thử **một operation hợp lệ** để bảo đảm đã tới logic đích.
8. Chạy negative test đa user theo policy.
9. Chỉ bật active checks được phê duyệt với scope/tốc độ/thời gian giới hạn.
10. Đọc request/response đã được lọc, log session và coverage; thu hồi credential sau job.

## 7. Cookie jar và session isolation: vì sao dễ lẫn tài khoản?

Khi dùng browser, proxy hoặc HTTP client, cần hiểu **cookie jar** là tập cookie lưu theo domain/path và quy tắc gửi. Cùng một jar có thể bị thay đổi khi đăng nhập user khác.

Giả sử bạn đăng nhập Alice rồi Bob qua cùng một cửa sổ trình duyệt:

- Cookie session của Bob có thể thay thế cookie Alice cùng tên/host/path.
- Request tiếp theo tưởng là “Alice kiểm B2” thực ra được gửi với phiên Bob.
- Response `200` khi đó là truy cập hợp lệ của Bob, **không** chứng minh BOLA.
- Scanner tiếp tục dùng jar cuối cùng và báo kết quả sai vai trò.

**Giải pháp:** dùng context/client/session riêng theo principal, hoặc quy trình đăng xuất/xóa cookie và đăng nhập lại có healthcheck trước **từng phép thử**. Với bài test quan trọng, nên có test harness bảo đảm identity được gắn vào từng request và kiểm từ phía server.

### 7.1. Cookie scope và phiên trong proxy history

ZAP có thể ghi lại request/response có header:

```http
Cookie: __Host-session=<redacted>
Authorization: Bearer <redacted>
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly
```

Nếu xuất **toàn bộ HTTP history** thành artifact, có thể vô tình lưu credential có hiệu lực. Cookie `HttpOnly` ngăn JavaScript đọc, **không ngăn proxy** quan sát header trên lưu lượng TLS được proxy giải mã trong môi trường đã cấu hình.

Cần:
- Giới hạn người xem session/proxy history.
- Lọc/chặn lưu các header nhạy cảm ngay tại nguồn nếu có thể.
- Đảm bảo file session/đầu ra không nằm trong repository hoặc artifact công khai.
- Dùng TTL ngắn, thu hồi session test và xóa dữ liệu tạm sau scan.

### 7.2. Đừng nhầm request header với cookie attribute

Thuộc tính `HttpOnly`, `SameSite`, `Path` được **server gửi trong `Set-Cookie`**. Khi client gửi cookie qua header `Cookie`, thông thường nó gửi **tên=giá trị**, không gửi lại những thuộc tính này như một phần `Cookie`.

Ví dụ:

```http
Set-Cookie: SESSION=<redacted>; Secure; HttpOnly; SameSite=Lax; Path=/
```

sau đó:

```http
Cookie: SESSION=<redacted>
```

Điều này quan trọng khi đọc proxy history: không thấy `Secure` trong request `Cookie` **không phải** bằng chứng cookie thiếu thuộc tính `Secure`; phải xem response `Set-Cookie`.

## 8. CSRF, SameSite và CORS: ba khái niệm không thay thế nhau

### 8.1. CSRF đặc biệt liên quan cookie được gửi tự động

**Cross-Site Request Forgery (CSRF)** có thể xảy ra khi trình duyệt tự gắn credential (như cookie session) vào request từ ngữ cảnh khác và server chấp nhận thao tác ngoài ý muốn. Phòng vệ phù hợp có thể bao gồm anti-CSRF token, kiểm tra Origin/Referer theo chính sách, SameSite và thiết kế API đúng.

- `SameSite` là cơ chế phía trình duyệt ảnh hưởng việc **có gửi cookie trong ngữ cảnh cross-site**.
- **Anti-CSRF token** giúp chứng minh request thay đổi trạng thái có xuất phát từ ngữ cảnh được ủy quyền theo cơ chế ứng dụng.
- `HttpOnly` giảm nguy cơ JavaScript đọc cookie, nhưng **không tự ngăn CSRF**.
- `Secure` yêu cầu kênh bảo vệ, nhưng **không tự ngăn CSRF**.
- Một scanner dùng HTTP client không bắt buộc mô phỏng mọi chính sách SameSite của trình duyệt nếu không sử dụng browser thật.

### 8.2. CORS không phải kiểm tra quyền phía server

**CORS** chi phối cách trình duyệt cho JavaScript từ origin khác đọc phản hồi cross-origin. CORS **không thay thế authentication/authorization**. Một API trả dữ liệu cho user trái quyền vẫn có lỗi dù CORS hạn chế một số website đọc phản hồi từ trình duyệt.

Với kịch bản DAST:
- Kiểm CORS phải xét **Origin, Access-Control-Allow-Origin, Access-Control-Allow-Credentials** và điều kiện thực tế của browser.
- Không suy “CORS bị chặn” là “API chặn mọi request trái quyền”.
- Với cookie trong cross-origin requests, có thêm điều kiện như thuộc tính cookie và tùy chọn credentials của browser.
- Phân biệt **cross-origin** và **cross-site**; hai khái niệm không hoàn toàn giống nhau.

### 8.3. Vì sao `403` ở POST chưa chắc chứng minh authorization tốt?

POST trên một ứng dụng dùng cookie có thể bị chặn **vì thiếu CSRF token**, ngay cả khi identity và role được cấp quyền hợp lệ. Nếu scanner luôn nhận `403` vì CSRF, nó chưa đến được nhánh kiểm tra object-level authorization.

Cần có:
- Một **positive control** với POST hợp lệ, CSRF token đúng và object sở hữu.
- Một **negative control** với object ngoài quyền, giữ những điều kiện còn lại tương đương.
- Quan sát side effect/data để bảo đảm request không thực hiện thao tác sai quyền.

Không “khắc phục” bằng cách tắt CSRF trên môi trường thật; điều chỉnh test harness cho đúng cơ chế.

## 9. Ví dụ kiểm thử cookie phiên bằng Python HTTP client

Đây là **mã minh họa** cho một ứng dụng staging có endpoint `POST /login` nhận JSON và `GET /api/me` trả thông tin principal. Nó không dùng ZAP trực tiếp; mục đích là cho thấy một HTTP client có thể **duy trì cookie jar**, xác minh danh tính và thực hiện một phép thử quyền có kiểm soát.

Yêu cầu có package `requests`, endpoint theo giả định và các biến môi trường được cấp từ CI secret manager. Chỉ chạy với staging được phép; không dùng tài khoản production.

```python
# Ví dụ học tập: authenticated-cookie-check.py
import os
from urllib.parse import urlparse
import requests

BASE = os.environ["DAST_BASE_URL"].rstrip("/")
USER = os.environ["DAST_TEST_USER"]
PASSWORD = os.environ["DAST_TEST_PASSWORD"]
EXPECTED_ID = os.environ["EXPECTED_TEST_USER_ID"]
OWN_ORDER_ID = os.environ["OWN_TEST_ORDER_ID"]
FOREIGN_ORDER_ID = os.environ["FOREIGN_TEST_ORDER_ID"]

host = urlparse(BASE)
if host.scheme != "https" or host.hostname != "staging.example.test":
    raise RuntimeError("Target không đúng staging đã được phép")

with requests.Session() as session:
    # requests.Session tự quản lý cookie theo phạm vi cookie.
    login = session.post(
        BASE + "/login",
        json={"username": USER, "password": PASSWORD},
        timeout=10,
    )
    login.raise_for_status()

    identity = session.get(BASE + "/api/me", timeout=10)
    identity.raise_for_status()
    profile = identity.json()

    if profile.get("userId") != EXPECTED_ID:
        raise RuntimeError("Sai danh tính phiên test")

    own = session.get(
        BASE + "/api/orders/" + OWN_ORDER_ID,
        timeout=10,
    )
    if own.status_code != 200:
        raise RuntimeError("Không đạt positive control cho đơn sở hữu")

    foreign = session.get(
        BASE + "/api/orders/" + FOREIGN_ORDER_ID,
        timeout=10,
    )
    if foreign.status_code not in (403, 404):
        raise RuntimeError("Cần triage quyền object với bằng chứng đã lọc")

    # Không in token, cookie, password hoặc response chứa dữ liệu riêng.
    print("Cookie-session authorization checks completed")
```

**Giới hạn quan trọng của ví dụ:**

- Login JSON là **giả định**. Form login thực có thể yêu cầu CSRF, redirect hoặc SSO riêng.
- `requests` có thể giữ cookie và gửi theo scope, nhưng **không mô phỏng đầy đủ trình duyệt** về SameSite/CORS/CSRF. Cần browser-based testing khi câu hỏi phụ thuộc hành vi browser.
- `EXPECTED_ID` và ID đơn phải được seed đúng; `FOREIGN_ORDER_ID` thực sự thuộc tài khoản khác, không phải ID ngẫu nhiên không tồn tại.
- Hai kết quả `403`/`404` không chứng minh “không rò dữ liệu” nếu error body vẫn lộ thông tin nhạy cảm. Khi kiểm thật phải xem body theo policy và không lưu bản thô vào log.
- Không dùng `verify=False`, không tắt kiểm chứng TLS hoặc gửi lại secret khi request redirect sang host khác. Cần kiểm chặt redirect trong triển khai thật, đặc biệt với auth.
- Có thể cần logout/thu hồi server-side session sau run; việc đóng HTTP session ở client chỉ dọn tài nguyên client, **không chắc đã thu hồi phiên trên server**.

### 9.1. Tại sao cần positive control?

Nếu `OWN_ORDER_ID` trả `401`, `403` hoặc `404`, một phép thử foreign object cũng trả `404` chưa chứng minh authorization. Có thể:
- Đăng nhập thất bại.
- Cookie bị giới hạn domain/path.
- Account chưa có quyền.
- Dữ liệu chưa được tạo.
- API/route bị sai hoặc feature flag tắt.

**Chỉ khi đường hợp lệ hoạt động**, đường trái quyền bị chặn mới là một bằng chứng có ý nghĩa hơn về policy đang kiểm.

## 10. Ví dụ kiểm tra API bằng bearer access token

Với hệ thống API dùng token, nguyên tắc vẫn là: có token **đúng audience, scope, thời hạn, principal và host**. Ví dụ đơn giản với token ngắn hạn **đã được cấp bởi test identity provider**:

```python
# Ví dụ học tập: bearer-token-check.py
import os
from urllib.parse import urlparse
import requests

BASE = os.environ["DAST_BASE_URL"].rstrip("/")
TOKEN = os.environ["DAST_ACCESS_TOKEN"]
EXPECTED_USER = os.environ["EXPECTED_TEST_USER_ID"]

parsed = urlparse(BASE)
if parsed.scheme != "https" or parsed.hostname != "staging.example.test":
    raise RuntimeError("Sai API target")

headers = {
    "Authorization": "Bearer " + TOKEN,
    "Accept": "application/json",
}

# Tránh tự động theo redirect có thể vượt host khi gửi credential.
response = requests.get(
    BASE + "/api/me",
    headers=headers,
    timeout=10,
    allow_redirects=False,
)

if response.status_code != 200:
    raise RuntimeError("Bearer token không được API chấp nhận")
if response.json().get("userId") != EXPECTED_USER:
    raise RuntimeError("Access token thuộc sai danh tính")

print("Bearer test principal verified")
```

Đây **không phải đoạn code để lấy token** và không nên hardcode token trong file. Token được cấp runtime từ cơ chế đáng tin. Trong hệ thống thật cần giới hạn cả **path/operation** nhận header bearer và xem redirect ở mọi request, không chỉ healthcheck; code ví dụ đã từ chối follow redirect ở phép kiểm đầu tiên để tránh chuyển credential ngoài ý muốn.

### 10.1. Access token có thể hết hạn giữa scan

Giả sử:
- Access token TTL 15 phút.
- Lượt scan kéo dài 35 phút.
- Sau phút 15, API trả 401.

Khi đó chỉ các operation đạt đến trước khi hết token mới có thể có bằng chứng kiểm với principal dự kiến. Những request sau đó là **coverage gap**, trừ khi scanner thực hiện refresh/re-login thành công và kiểm danh tính mới.

Không nên cấp token hiệu lực dài vô hạn chỉ để vượt qua một bài quét. Có thể:
1. Chia scan thành các nhóm operation ngắn.
2. Dùng auth/session handling hoặc token broker có refresh trong cửa sổ được phép.
3. Cấp access token ngắn hạn theo job, với policy rõ.
4. Kiểm `/api/me` và thời hạn trước mỗi nhóm kịch bản.
5. Dừng/authenticate lại khi phiên không hợp lệ; không tiếp tục “scan anonymous” rồi ghi đạt.

### 10.2. Đừng nhầm token refresh với đổi principal

Sau refresh, principal có thể thay đổi trạng thái quyền/tenant vì policy, role hoặc membership đã cập nhật. Scanner phải xác nhận **danh tính và quyền vẫn khớp kịch bản**; không chỉ kiểm token mới có định dạng hợp lệ.

Đối với JWT tự chứa, token có thể tiếp tục có hiệu lực tới `exp` sau logout nếu server không có revocation mechanism phù hợp. Khi kiểm chính sách logout/revocation, phải hiểu kiến trúc và ghi rõ điều kiện, không mặc định logout luôn hủy mọi access token tức thì.

## 11. Quản lý nhiều tài khoản trong một lượt kiểm thử

Bài kiểm quyền đối tượng cần một **ma trận danh tính**. Ví dụ:

| Principal | Tenant | Tài nguyên được sở hữu | Được kiểm những gì? |
| --- | --- | --- | --- |
| Anonymous | Không có | Không có | Chặn truy cập private và cho phép public |
| `buyer-a-test` | A | Đơn A1 | A1 cho phép; B2 từ chối |
| `buyer-b-test` | B | Đơn B2 | B2 cho phép; A1 từ chối |
| `support-a-test` | A | Theo policy support | Đơn tenant A trong phạm vi; tenant B từ chối |
| `admin-test` | Test only | Theo chính sách admin staging | Kiểm chức năng quản trị riêng |

### 11.1. Kịch bản A/B bắt buộc kiểm cả hai chiều

```mermaid
sequenceDiagram
    autonumber
    participant T as Test harness / scanner
    participant API as Staging API
    T->>API: Login buyer-a-test
    API-->>T: Cookie A hoặc token A
    T->>API: GET /api/me (A)
    API-->>T: A, tenant A
    T->>API: GET /api/orders/A1 (A)
    API-->>T: 200, dữ liệu A1
    T->>API: GET /api/orders/B2 (A)
    API-->>T: 403/404, không lộ B2
    T->>API: Login buyer-b-test trong session riêng
    API-->>T: Cookie B hoặc token B
    T->>API: GET /api/me (B)
    API-->>T: B, tenant B
    T->>API: GET /api/orders/B2 (B)
    API-->>T: 200, dữ liệu B2
    T->>API: GET /api/orders/A1 (B)
    API-->>T: 403/404, không lộ A1
```

Một kết quả 200 của buyer B không phải lỗi; phải biết **nó là object nào và principal nào đang gọi**. Khi lưu bằng chứng, sử dụng ID giả và tránh đưa toàn bộ response chứa dữ liệu cá nhân vào report.

### 11.2. Cần tách cookie jar, token và kết quả theo người dùng

- Mỗi user có cookie jar/client context riêng.
- Bearer token được lưu trong vùng runtime chỉ dành cho user tương ứng.
- Chạy healthcheck sau mỗi login/refresh.
- Không tái sử dụng authorization header của buyer A khi chuyển sang buyer B.
- Trong report, ghi `principal_alias`, role, tenant **không ghi raw session/token**.
- Xác minh dữ liệu seed và khả năng reset sau phép thử.

### 11.3. Admin không dùng để đại diện buyer

Một tài khoản admin test có thể được cấp phép xem nhiều đối tượng. Nếu chỉ dùng admin, scanner có thể trả 200 ở mọi ID và kết luận sai rằng object authorization không có lỗi, hoặc ngược lại coi hành vi hợp lệ là lỗ hổng. Phải phân biệt **kịch bản role** và quyền theo policy đã định.

## 12. Báo cáo phiên và độ bao phủ như thế nào?

Một báo cáo DAST không chỉ cần số alert. Với authenticated scan, cần đo:

- Có bao nhiêu operation nằm trong phạm vi dự kiến?
- Bao nhiêu operation được gửi request?
- Bao nhiêu operation **thực sự vào handler** dưới đúng principal?
- Bao nhiêu operation có login/role/tenant hợp lệ suốt lúc test?
- Bao nhiêu request bị 401/302 login hoặc auth timeout?
- Bao nhiêu kịch bản A/B/role có oracle và được xác minh?
- Bao nhiêu operation chưa kiểm vì thiếu data/credential/CSRF?
- Các active check nào được bật và hoàn tất?

### 12.1. Ví dụ báo cáo trung thực

Các con số dưới đây **chỉ minh họa**, không đại diện cho lượt quét thật:

```text
Expected private operations:               24
Discovered/imported private operations:    22
Reached with valid buyer A:                18
Reached with valid buyer B:                16
Authorization test cases executed:         12
Authorization cases validated:             10
Inconclusive (CSRF/auth/data):              2
Confirmed authorization vulnerabilities:   1
Excluded operations:                       2 (documented)
```

Không viết “24/24 operation an toàn” hoặc “95% bảo mật” từ các con số này. Có thể viết:

> “Đã thực thi 12 kịch bản quyền trên staging; 10 kịch bản có bằng chứng đủ để xác minh, 2 kịch bản chưa kết luận do điều kiện CSRF/dữ liệu. Có một phát hiện được xác nhận. Các operation chưa có kịch bản hợp lệ không nằm trong kết luận.”

### 12.2. Metadata tối thiểu của một lượt quét

```yaml
# Mô hình báo cáo minh họa, không phải schema của ZAP.
scan_run:
  target: "https://staging.example.test"
  deployment_revision: "record-actual-commit-or-image"
  scanner: "OWASP ZAP"
  scanner_version: "record-installed-version"
  scan_policy: "approved-policy-id"
  authentication:
    mechanisms:
      - "session-cookie"
      - "bearer-access-token"
    tested_identities:
      - "buyer-a-test"
      - "buyer-b-test"
    credentials_logged: false
    auth_healthchecks_passed: true
  execution:
    expected_operations: 24
    reached_as_intended: 18
    auth_failures: 2
    untested_operations: 6
  artifacts:
    reports_redacted: true
    credentials_revoked: true
```

Không copy nguyên mẫu để làm report “đã test”: thay các giá trị bằng dữ liệu thật. **Cookie/token không nằm trong metadata**; chỉ ghi dạng auth, alias danh tính, trạng thái hợp lệ và các khoảng trống.

## 13. Triaging lỗi xác thực và phiên trong ZAP

Khi scan không đến được API, kiểm tra theo lớp từ ngoài vào trong.

| Triệu chứng | Cần điều tra | Hướng xử lý |
| --- | --- | --- |
| Login 200 nhưng request sau là anonymous | Cookie không được lưu/gửi, scope host/path sai, auth flow trả state khác | Kiểm `Set-Cookie` và `Cookie` đã làm sạch; healthcheck user |
| Redirect vô hạn tới login | CSRF/SSO/redirect URI sai, session không được duy trì | Kiểm flow trong browser test, context/host và dấu hiệu logged in |
| Chỉ login được trên domain auth, API 401 | Cookie host-only, API dùng bearer, gateway config khác | Xác định cơ chế auth của API, không tự mở rộng Domain vô tội vạ |
| 401 sau thời gian nhất định | Access token/session hết hạn | TTL/refresh trong cửa sổ được phép; ghi coverage gap |
| Mọi POST 403 | Thiếu CSRF, quyền method hoặc policy request | Test POST hợp lệ với CSRF/role; phân biệt nguyên nhân |
| ZAP chạy nhưng không có URL riêng tư | Không đủ crawler/context/API schema hoặc auth | Import API contract, browser workflow và verify coverage |
| Request buyer A hiển thị dữ liệu B nhưng healthcheck báo B | Cookie/token bị trộn | Tách session và xác minh danh tính trước phép thử |
| Client gửi bearer sang host khác | Header scope quá rộng hoặc redirect xử lý sai | Dừng, thu hồi token nếu có nguy cơ lộ; hạn chế target |
| ZAP báo “0 alerts” dù nhiều 401 | Scanner không truy cập được logic riêng tư | Đánh dấu scan incomplete, không diễn giải là an toàn |
| Sau logout token vẫn được API chấp nhận | Access token chưa hết hạn hoặc không có revocation | Đối chiếu chính sách, TTL và cơ chế thu hồi thực tế |

### 13.1. Vì sao cần phân biệt 401, 403 và 404?

- **401** thường gợi ý cần xác thực hoặc thông tin xác thực không hợp lệ theo ngữ nghĩa HTTP.
- **403** thường gợi ý request bị từ chối theo chính sách, nhưng trong nhiều ứng dụng cũng có thể liên quan CSRF.
- **404** có thể là route không tồn tại, object không tồn tại hoặc chính sách cố ý ẩn sự tồn tại của object.
- **302/303** có thể chuyển tới login trong ứng dụng web, không tự chứng minh phần route private được kiểm.

Bởi vậy **positive controls và identity verification** cần được thực hiện trước khi kết luận một negative authorization test đạt.

### 13.2. Không tự động retry vô hạn

Một thiết kế kém có thể đăng nhập lại mỗi khi thấy 403. Nhưng 403 có thể là kết quả phân quyền đúng, không phải token hết hạn. Retry vô hạn gây lockout, ồn log hoặc tạo side effect. Chỉ refresh/re-login dựa trên **chỉ báo auth đáng tin**, trong giới hạn số lần và thời gian, rồi xác minh principal.

## 14. Bảo vệ credential, cookie và token trong CI/CD

Trong pipeline, bí mật có thể rò qua nhiều chỗ hơn source code:

| Vị trí | Rủi ro | Cách hạn chế |
| --- | --- | --- |
| Repository và lịch sử Git | Cookie/token/mật khẩu vẫn nằm trong commit cũ | Secret manager, không commit, rotate/revoke nếu đã lộ |
| Lệnh shell hoặc debug trace | Lộ token trong log hoặc process arguments | Tránh truyền secret dưới dạng argument; tắt trace khi cần |
| Environment variables | Tiến trình khác cùng phạm vi runner có thể đọc | Runner cô lập, secret chỉ ở step cần dùng, dọn runtime |
| ZAP proxy history/session file | Có đầy đủ `Cookie`, `Authorization`, response | Giới hạn quyền, lọc/redact và thời gian giữ |
| SARIF/JSON/HTML report | Bằng chứng có thể chứa credential, PII hoặc URL nhạy cảm | Redact ở nguồn, kiểm artifact trước upload |
| Redirect đến domain khác | Cookie/header có thể bị gửi sai nếu client cấu hình yếu | Kiểm host/redirect, không gắn header bearer toàn cục |
| Cache/temporary files | Credential còn tồn tại sau job | Không cache auth files, cleanup trên success/failure |
| Ticket/chat/ảnh chụp DevTools | Token bị sao chép khỏi môi trường được phép | Chỉ dùng ID/cookie đã che, tham chiếu audit an toàn |

**Environment variable là một phương thức chuyển secret**, không phải giải pháp bảo vệ tuyệt đối. Khi dùng workflow CI, chỉ đưa secret vào step cần và không chạy code PR không tin cậy cùng quyền có thể đọc secret.

### 14.1. Vòng đời credential nên theo job

```mermaid
flowchart LR
    A["Job được phép bắt đầu"] --> B["Lấy credential test TTL ngắn"]
    B --> C["Đăng nhập / cấp token"]
    C --> D["Xác minh principal"]
    D --> E["Chạy test trong scope"]
    E --> F["Tạo bằng chứng đã lọc"]
    F --> G["Thu hồi / logout nếu hỗ trợ"]
    G --> H["Dọn session, artifact tạm và test data"]
```

Nếu job thất bại ở giữa, cleanup vẫn cần chạy qua cơ chế tương ứng. Với access token tự chứa không hỗ trợ revocation tức thì, TTL ngắn và khả năng cô lập quyền giúp hạn chế rủi ro còn lại.

### 14.2. Ví dụ workflow CI mang tính minh họa

Đây là **pseudocode**; cần chuyển sang cú pháp thực của GitHub Actions/GitLab/Jenkins/ZAP version đang dùng:

```yaml
security_dast_job:
  trigger: approved_staging_scan
  runner: isolated_ephemeral
  timeout_minutes: 35

  target:
    base_url: "https://staging.example.test"
    host_allowlist: ["staging.example.test"]
    allowed_operations: "read-only-checks-plus-approved-cases"

  credentials:
    source: "secret-manager"
    issue_per_job: true
    users: ["buyer-a-test", "buyer-b-test"]
    token_ttl: "shorter_than_approved_scan_window_with_refresh_policy"
    never_upload_raw_auth_artifacts: true

  authentication:
    verify_identity_endpoint: "/api/me"
    require_expected_role_and_tenant: true
    stop_on_auth_failure: true
    allow_refresh_within_approved_window: true

  scan:
    start_with_passive_checks: true
    active_checks_require_approval: true
    separate_user_sessions: true
    rate_and_side_effect_limits: true

  cleanup:
    revoke_credentials_if_supported: true
    invalidate_test_sessions_if_supported: true
    delete_temporary_auth_files: true
    scrub_reports: true

  report:
    record_auth_failures_as_coverage_gaps: true
    record_tested_role_object_cases: true
```

Đây không phải YAML chạy trực tiếp của ZAP. Các tùy chọn mô tả **mục tiêu kiểm soát**; khi triển khai cần xem capabilities của ZAP Automation Framework, API scripts, authentication methods và CI. Không bịa một field `stop_on_auth_failure` rồi cho rằng ZAP sẽ tự thi hành.

## 15. Kịch bản kiểm thử vòng đời phiên

Một lượt authenticated DAST không chỉ kiểm API business; nó có thể dùng test case riêng để đánh giá quản lý session/token theo chính sách được phê duyệt.

| Case | Thiết lập | Kỳ vọng | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| Không có cookie/token | Anonymous gọi route private | Bị chặn | Request không credential + response đã lọc |
| Cookie hợp lệ | Alice gọi `/api/me` | Đúng Alice/tenant/role | Metadata identity, không lưu cookie |
| Cookie hết hạn | Session đã hết theo chính sách | Không tiếp tục được dùng | Response + trạng thái server |
| Sau logout | Logout đã hoàn tất | Session bị vô hiệu hóa theo thiết kế | Kiểm API với session cũ trong phạm vi test |
| Session fixation | Session trước login và sau login | Có bảo vệ chống việc chiếm phiên theo thiết kế | Quan sát rotation/binding không lưu raw token |
| Token sai audience | Access token cho API khác | API từ chối | Metadata issuer/audience đã che |
| Token hết hạn | Token test có `exp` trong quá khứ | API từ chối | Response và điều kiện thời gian |
| Token thiếu scope | Buyer thiếu quyền `orders:write` gọi PATCH | Từ chối, không ghi dữ liệu | Response + DB state |
| Khác owner | Alice dùng token hợp lệ đọc B2 | Bị từ chối theo policy | Positive/negative controls |
| Sai tenant | Support A thử tài nguyên tenant B | Từ chối | Test data và permission matrix |
| CSRF thiếu | Cookie auth POST thiếu token | Phụ thuộc policy CSRF đã định, thường phải bị chặn | Positive control có token đúng |
| Refresh token | Access token mới qua flow cho phép | Role/tenant tiếp tục đúng, token cũ theo policy | Metadata vòng đời, không ghi refresh token |
| Cookie flags | Xem `Set-Cookie` ở login/session renewal | Secure/HttpOnly/SameSite/Path/Domain đúng policy | Header đã xóa giá trị secret |

Khi đánh giá cookie flags, cần lưu ý browser compatibility và loại cookie: không phải cookie nào cũng mang credential. Một cookie UI/theme không HttpOnly không tự tương đương lỗ hổng phiên; xét **cookie nào có khả năng xác thực**.

### 15.1. Tính nhất quán giữa SAST và DAST

SAST có thể phát hiện:
- Ghi token vào log trong code.
- Cấu hình cookie flags rõ ràng không phù hợp.
- Hàm auth/authorization có đường bỏ qua kiểm tra.
- Secret hardcoded hoặc cách dùng JWT sai trong một số mẫu framework.
- Lời gọi HTTP gắn Authorization vào URL hoặc header ngoài phạm vi.

DAST có thể kiểm tra:
- `Set-Cookie` thực tế sau khi đi qua reverse proxy.
- Session timeout và logout trên bản triển khai.
- API có chấp nhận token sai/audience/role không.
- Luồng browser có CSRF hoặc cross-origin behavior đúng như thiết kế không.
- Người A có truy cập dữ liệu B khi dùng session/token hợp lệ không.

Hai kỹ thuật không thay thế nhau. Source scanner không nhất thiết thấy cấu hình proxy runtime; DAST không chắc tìm được một đường mã chưa kích hoạt.

## 16. Thực hành có kiểm soát với một API giả định

Giả sử staging có:

- `POST /login`: tạo session cookie.
- `GET /api/me`: trả alias user test, role và tenant.
- `GET /api/orders/{id}`: trả đơn nếu có quyền.
- `POST /logout`: thu hồi session theo cơ chế ứng dụng.
- API bearer riêng ở `/api/token-protected/me`, nếu ứng dụng thật hỗ trợ.

Có hai user: Alice trong tenant A và Bob trong tenant B; hai object A1 và B2.

### 16.1. Kịch bản cookie

1. Xin credential riêng cho Alice từ secret manager.
2. Đăng nhập trên staging; ghi **tên/thuộc tính cookie**, không ghi giá trị.
3. Gọi `/api/me`; xác minh đang là Alice.
4. Gọi A1: kỳ vọng 200 và nội dung đúng.
5. Gọi B2: kỳ vọng từ chối theo contract; không rò dữ liệu Bob.
6. Logout và kiểm lại session cũ theo policy.
7. Xóa cookie jar, dọn dữ liệu tạm và thu hồi credential khi cần.

### 16.2. Kịch bản bearer

1. Nhận access token **cho buyer B** qua test identity provider.
2. Kiểm token chỉ được dùng với API staging đúng audience.
3. Gọi `/api/me`, xác minh Bob/tenant B.
4. Gọi B2: kỳ vọng cho phép.
5. Gọi A1: kỳ vọng từ chối.
6. Nếu token hết hạn, đánh dấu nhóm chưa kiểm hoặc dùng flow refresh đã cho phép; kiểm lại identity.
7. Dọn token khỏi runtime; không upload tệp chứa token.

### 16.3. Khi nào kết luận là false positive?

Giả sử scanner báo “session cookie lacks Secure”. Khi triage:
- Xác định **đúng cookie dùng làm session**.
- Đọc `Set-Cookie` thực tế từ HTTPS staging qua proxy cấu hình đúng.
- Kiểm thuộc tính `Secure` ở response cấp/đổi session.
- Kiểm có nhiều cookie trùng tên ở các path hoặc subdomain khác nhau không.
- Đối chiếu cấu hình proxy/TLS termination.
- Nếu finding dựa vào cookie khác, chỉ ghi false positive khi có bằng chứng rõ ràng; không tắt toàn bộ rule quản lý cookie.

Giả sử scanner báo “broken access control” vì dùng token Alice nhận 403 khi gọi B2. Đó **không phải bằng chứng lỗi**; nếu chính sách cấm Alice đọc B2 thì 403 có thể là hành vi đúng. Cần biết finding gắn rule nào, kỳ vọng gì và có response nào lộ dữ liệu hay không.

## 17. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có cookie nghĩa là đã đăng nhập.” | Cookie có thể không được chấp nhận, hết hạn hoặc chỉ là cookie UI; phải xác minh principal. |
| “HttpOnly làm proxy không thấy session.” | HttpOnly hạn chế JavaScript browser, không ngăn proxy nhìn HTTP header trên traffic được giải mã hợp lệ. |
| “SameSite=Lax giải quyết toàn bộ CSRF.” | SameSite giảm một số bối cảnh cross-site nhưng không thay kiểm soát CSRF phù hợp. |
| “CORS chặn được mọi truy cập API trái quyền.” | CORS là chính sách truy cập phản hồi ở browser, không thay authentication/authorization. |
| “Cookie Path là ranh giới bảo mật giữa ứng dụng.” | Path ảnh hưởng phạm vi gửi cookie, không nên coi là cơ chế cô lập tin cậy. |
| “JWT có `exp` nên logout sẽ thu hồi ngay.” | Thu hồi sớm cần cơ chế server/issuer phù hợp; TTL chỉ tự hết hạn vào thời điểm đã định. |
| “ID token có thể dùng thay access token.” | ID token không phải credential truy cập resource API. |
| “Client credentials token kiểm được BOLA giữa Alice/Bob.” | Token machine-to-machine không tự đại diện hai buyer khác nhau. |
| “ZAP đã đăng nhập một lần nên toàn scan có xác thực.” | Session/token có thể hết hạn; phải kiểm healthcheck và coverage trong suốt scan. |
| “Mọi request 403 chứng minh phân quyền object tốt.” | Có thể do CSRF, scope, auth khác; phải có positive control và đúng principal. |
| “Không có alerts nghĩa là ứng dụng an toàn.” | Còn phụ thuộc rule, host, route, state, role và các operation thực sự được kiểm. |
| “Đưa token vào env var là không thể rò.” | Env var vẫn có rủi ro; cần runner cô lập, quyền hạn, dọn runtime và redaction. |
| “Để token trong URL cho dễ debug.” | URL dễ lộ qua log, history, redirect và artifact; dùng kênh theo API contract. |

## 18. Bài tập tình huống và câu hỏi tự kiểm

### Tình huống A — ZAP quét route private nhưng luôn nhận 302

ZAP có cookie sau login, nhưng mọi request `/api/orders/*` đều redirect tới `/login`.

**Phân tích:** Có thể cookie không được gửi đúng domain/path, session hết hạn hoặc backend không nhận auth. Xác minh `Set-Cookie`, request `Cookie` đã che, `/api/me` và context/host. Không kết luận route private đã kiểm thành công.

### Tình huống B — Kết quả BOLA bị sai vì trộn cookie

Tester đăng nhập Alice, sau đó Bob trong cùng cookie jar. Request mang nhãn “Alice đọc B2” trả 200.

**Phân tích:** Phải kiểm danh tính thực của request. Nếu cookie hiện thuộc Bob, 200 là đối chứng hợp lệ chứ không phải BOLA. Tách cookie jar và kiểm `/api/me` trước mỗi phép thử.

### Tình huống C — Token hết hạn giữa scan

Lượt scan kéo dài 40 phút, access token hết hạn sau 12 phút, nhưng báo cáo ghi “0 issue”.

**Phân tích:** Các operation sau mốc hết hạn có thể không được kiểm với đúng principal. Ghi auth failure và coverage gap; chia scan hoặc refresh có kiểm soát, sau đó xác minh lại.

### Tình huống D — POST luôn 403

API dùng cookie session và CSRF token; scanner chỉ gửi session cookie.

**Phân tích:** Có thể CSRF chặn request trước khi tới policy object. Đưa CSRF vào test flow phù hợp, có positive control POST đúng quyền, sau đó mới test hành vi trái quyền.

### Tình huống E — Token có `orders:read` nhưng Alice đọc B2

Đội phát triển cho rằng scope `orders:read` đã cho phép mọi đơn.

**Phân tích:** Scope thường là quyền thao tác, không tự là quyền sở hữu mọi object. Cần policy owner/tenant hoặc chia sẻ rõ ràng; nếu trái policy, đây là vấn đề authorization.

### Tình huống F — Cookie có `Secure` ở app nhưng không có ở browser

Source Spring cấu hình thuộc tính `Secure`, nhưng response thực trên staging qua reverse proxy không thấy cờ.

**Phân tích:** Kiểm config runtime, TLS termination, route và cookie thực được cấp. SAST và DAST có thể cho tín hiệu khác nhau vì cấu hình triển khai. Sửa ở tầng thực sự tạo/điều chỉnh `Set-Cookie`.

### Tình huống G — Logout không làm access token hết hiệu lực ngay

Browser logout, nhưng access token tự chứa cũ vẫn gọi API thành công trong vài phút.

**Phân tích:** Kiểm chính sách thu hồi/TTL và kiến trúc JWT. Không suy “logout luôn revoke mọi access token” nếu hệ thống không có revocation mechanism. Đánh giá rủi ro còn lại và yêu cầu chính sách bảo mật.

### Tình huống H — Scanner dùng tài khoản admin duy nhất

Mọi operation đều trả 200, nhưng báo cáo ghi “đã kiểm quyền theo object”.

**Phân tích:** Admin có thể hợp lệ đọc rộng; không có hai principal và object ngoài quyền, nên chưa chứng minh kiểm soát BOLA cho buyer. Bổ sung Alice/Bob và negative test.

### Tình huống I — Bearer token bị gắn vào request tới bên thứ ba

Script cấu hình header `Authorization` toàn cục và theo redirect từ API staging sang domain không thuộc scope.

**Phân tích:** Dừng job, kiểm tra exposure, thu hồi token nếu có nguy cơ lộ và sửa cách giới hạn host/redirect. Không gửi token tới mọi request chỉ để tránh viết cấu hình auth riêng.

### Tình huống J — Browser hoạt động nhưng Python requests thất bại

Ứng dụng SSO hoạt động trong browser, còn script `requests` bị redirect hoặc không có session.

**Phân tích:** Browser có thể thực hiện nhiều bước SSO, cookie policy, CSRF và JavaScript mà client thuần không mô phỏng. Cần dùng cơ chế browser-based authentication/test harness phù hợp và phạm vi SSO được phê duyệt; không tắt bảo mật để chạy script.

## 19. Checklist trước, trong và sau lượt quét có xác thực

### Trước lượt quét

- [ ] Xác định target, host/path/operation được phép và bản triển khai đúng revision.
- [ ] Biết API dùng cookie, bearer token hay cả hai; phân biệt ID token/refresh token.
- [ ] Có tài khoản test riêng cho từng role/tenant và dữ liệu đối tượng tương ứng.
- [ ] Credential được cấp từ nguồn quản lý an toàn, TTL hữu hạn, quyền tối thiểu.
- [ ] Cấu hình ZAP Context, Authentication, Session Management, Users và dấu hiệu login đúng phiên bản.
- [ ] Kiểm các thuộc tính cookie ở `Set-Cookie`; không chỉ nhìn request `Cookie`.
- [ ] Có cơ chế xử lý CSRF và các bước login/SSO theo ứng dụng.
- [ ] Có healthcheck xác minh user/role/tenant, không chỉ status 200.
- [ ] Có positive/negative controls và oracle của mỗi kịch bản quyền.
- [ ] Có giới hạn tải, thời gian, side effects, token refresh và điều kiện dừng.

### Trong lượt quét

- [ ] Request thực sự mang đúng cookie/token, đúng host và không chuyển credential sang domain khác.
- [ ] Session của user A/B/admin không trộn lẫn.
- [ ] Có kiểm tra lại danh tính khi token refresh, session đổi hoặc gặp 401/302.
- [ ] Không coi mọi 403 là test quyền object thành công nếu thiếu CSRF/scope.
- [ ] Không quét ngoài route/method/tenant được cho phép.
- [ ] Không in credential trong shell trace, debug log, proxy export hoặc artifact.
- [ ] Tách operation đã kiểm khỏi operation chỉ được phát hiện/import.

### Sau lượt quét

- [ ] Thu hồi credential/session khi có thể; chấp nhận TTL còn lại chỉ theo policy được duyệt.
- [ ] Dọn cookie jar, token tạm, context/session files và dữ liệu test.
- [ ] Redact báo cáo trước khi upload; giới hạn người xem và thời gian giữ.
- [ ] Lưu tool/rule version, revision, principal alias và các nhóm operation đã kiểm.
- [ ] Ghi riêng auth failures, coverage gaps, inconclusive cases và confirmed findings.
- [ ] Sửa đúng nguyên nhân và tạo regression tests nếu có lỗ hổng.
- [ ] Đối chiếu kết quả SAST/DAST với cùng bản mã và bản triển khai khi cần.

### Ghi nhớ

- **Cookie session** và **bearer access token** là hai cách phổ biến để scanner chứng minh danh tính, nhưng đòi hỏi quy trình giữ phiên khác nhau.
- **`Secure`, `HttpOnly`, `SameSite`, `Domain` và `Path`** ảnh hưởng tới hành vi cookie. Cookie policy phía browser không thay kiểm tra quyền ở server.
- **Access token** dùng để truy cập API; **ID token** và **refresh token** không được gửi thay nó như bearer credential.
- **Đăng nhập thành công ≠ đã kiểm tra quyền đối tượng.** Cần tài khoản A/B, object A1/B2 và kết quả kỳ vọng.
- **401, 403 và redirect login** phải được phân tích trong đúng bối cảnh CSRF/session/role; không được dùng làm “bằng chứng an toàn” một cách máy móc.
- **ZAP** cần Context, Authentication, Session Management, Users và chỉ báo logged-in/out phù hợp; **Semgrep/CodeQL** bổ sung phân tích source về cookie/token/authorization.
- **Một lượt scan mất phiên là một khoảng trống độ bao phủ**, không phải lượt scan sạch.
- **Bảo vệ credential** quan trọng như bản thân finding: TTL ngắn, phạm vi hẹp, runner cô lập, redaction và cleanup.
