# Sửa quản lý phiên, cookie và cấu hình bảo mật

## 1. Từ một cảnh báo DAST đến bản sửa được kiểm chứng

Ứng dụng web quản lý đơn hàng có chức năng đăng nhập bằng tài khoản. OWASP ZAP phát hiện response đăng nhập đặt cookie `SESSION` không có `HttpOnly`. Một phép thử khác nhận thấy người dùng nhấn **Đăng xuất** rồi bấm **Quay lại** vẫn thấy thông tin riêng trong giao diện. Bộ phận vận hành phản hồi rằng HTTPS đã được bật ở API gateway và frontend đã gọi `localStorage.clear()` khi logout, nên cho rằng cả hai cảnh báo có thể đóng.

Nhận định đó chưa đủ. **Thiếu HttpOnly** phải được xem trên **đúng cookie có chức năng xác thực**, còn việc hiển thị nội dung sau logout có thể đến từ **session server chưa vô hiệu hóa, cache ở browser, Service Worker hoặc lịch sử Back/Forward**. HTTPS bảo vệ truyền tải nhưng không tự làm cookie `HttpOnly` và không hủy trạng thái phiên phía server.

Một bản sửa tốt phải xác định **lớp nào lưu quyền xác thực, lớp nào cấp cookie, request nào gửi cookie, chính sách phiên có hiệu lực ra sao và những tác dụng phụ nào cần dọn**. Sau đó xác minh cả hành vi **được phép** lẫn **bị từ chối** trên bản build đã sửa.

Bài thuộc chương **Khắc phục và xác minh** trong module **DEVSECOPS_SAST_DAST**. Đúng với mục tiêu module, người học sẽ phối hợp **SAST (Semgrep, CodeQL)** với **DAST (OWASP ZAP)** để sửa mã nguồn/cấu hình, giảm cảnh báo sai, xác định những phần chưa kiểm thử và đưa regression tests vào CI/CD.

### Kết quả học tập

Kết thúc bài, người học có thể:

1. Xác định nơi phiên được tạo, chuyển trạng thái, gia hạn, xoay ID, vô hiệu hóa và hết hạn.
2. Phân biệt **cookie phiên**, **cookie preference**, **access/refresh token** và **state/cache phía browser**.
3. Sửa thuộc tính `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, thời hạn và tiền tố `__Host-`/`__Secure-` theo chức năng.
4. Ngăn **session fixation**, quản lý **idle/absolute timeout**, logout, reset password và thay đổi quyền.
5. Phân biệt vấn đề CSRF, XSS, CORS, TLS/reverse proxy, HSTS, CSP, Referrer-Policy và cache policy.
6. Triển khai mẫu Spring Boot/Spring Security có thể kiểm tra được, nhận diện các giới hạn của ví dụ.
7. Xác minh bằng HTTP traffic, browser storage, tài khoản thử và test tự động; không đóng finding chỉ vì alert biến mất.
8. Tổ chức rollout an toàn, giám sát hồi quy và xử lý trường hợp người dùng vẫn có phiên sau bản sửa.

## 2. Chẩn đoán trước khi sửa: đúng cookie, đúng tầng, đúng môi trường

Một tên alert như **Cookie Without HttpOnly Flag**, **Cookie Without Secure Flag**, **Session ID in URL** hoặc **Content Security Policy (CSP) Header Not Set** chỉ là điểm bắt đầu. Đối với mỗi instance, thu thập thông tin tối thiểu:

| Thành phần | Ví dụ hoặc câu hỏi |
|---|---|
| Tên finding, rule và evidence | Cookie nào bị báo? Rule đã quan sát header nào? |
| Host, scheme, port và environment | `https://staging.example.test` có đúng bản được giao không? |
| Method/URL và loại response | `POST /login`, `302` với `Set-Cookie`, hay `200` từ CDN? |
| Chính xác `Set-Cookie` | Tên, `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, `Max-Age`; **ẩn giá trị**. |
| Loại cookie | ID phiên xác thực, CSRF token, lựa chọn giao diện hay cookie bên thứ ba? |
| Nơi phát hành | Spring app, BFF, gateway, IdP, edge proxy hay JavaScript? |
| Phiên và danh tính | Account A/B thử nghiệm, role, tenant, thời điểm login/logout. |
| Build và config | Commit, image digest, Spring version, proxy config tương ứng. |
| Kỳ vọng | Cookie phải bảo vệ dữ liệu gì? Sau logout thao tác nào phải thất bại? |
| Bằng chứng runtime | HTTP History, DevTools, service/gateway trace, test fixture. |

**Không sửa dựa trên tên cookie đoán từ UI.** Một cookie `preferred-theme=dark` cố ý được JavaScript cập nhật có nhu cầu khác với cookie `__Host-session` là bí mật dùng để xác thực. Đồng thời, **cookie `HttpOnly` không đồng nghĩa frontend không thể gọi API trong phiên**; browser vẫn tự gửi cookie theo quy tắc.

### 2.1. Mẫu dữ liệu để theo dõi

```yaml
# Schema triage học tập; không phải cấu hình ZAP/Spring.
finding:
  id: SESSION-REMEDIATION-006
  environment: staging
  build: web-demo-17
  alert: "Session cookie missing HttpOnly"
  affected_response: "POST /login -> 302"
  cookie_name: "__Host-session"
  cookie_value: "<redacted>"
  expected_policy: "Secure; HttpOnly; Path=/; SameSite=Lax"
  observed: "Secure; Path=/; SameSite=Lax"
  source_layer: "web-backend"
  classification: "VALID_FINDING"
  remediation_owner: "team-web"
  verification: "pending"
```

Tất cả giá trị là **giả định**. Nếu nguồn phát hành cookie thực sự là IdP hoặc reverse proxy ngoài quyền chỉnh của team, báo đúng owner và kiểm tra phạm vi trước khi thay config.

## 3. Phân biệt phiên server, token và dữ liệu được giữ ở browser

### 3.1. Kiến trúc phiên truyền thống

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as Web backend / BFF
    participant S as Session store
    participant A as API
    B->>W: POST /login + credentials + CSRF theo flow
    W->>S: Tạo hoặc xoay session ID
    S-->>W: Session mới với principal A
    W-->>B: Set-Cookie: session ID (Secure, HttpOnly)
    B->>W: GET /api/me + cookie
    W->>S: Đọc session và quyền hiện tại
    W->>A: Truy vấn dữ liệu được cấp quyền
    A-->>W: DTO đúng quyền
    W-->>B: JSON tối thiểu, cache policy
    B->>W: POST /logout + CSRF
    W->>S: Vô hiệu hóa phiên
    W-->>B: Expire session cookie
```

Trong mô hình này, browser thường chỉ giữ **mã tham chiếu ngẫu nhiên**; quyền/danh tính được quản lý tại server hoặc session store. Mã session phải không thể đoán được, được tạo bằng nguồn ngẫu nhiên bảo mật và được bảo vệ khỏi lộ qua URL/log.

### 3.2. Cookie không phải dữ liệu phiên phía server

| Thành phần | Được giữ ở đâu? | Điều gì phải xảy ra khi logout? |
|---|---|---|
| Session ID cookie | Browser, theo cookie attributes. | Cookie bị expire/clear với scope phù hợp. |
| Session record | App server, Redis, database hoặc session repository. | Record phải bị invalidate/revoke theo chính sách. |
| CSRF token | Session, request, cookie riêng hoặc cơ chế khác theo kiến trúc. | Token gắn với phiên cũ không được dùng để giả mạo phiên mới. |
| Access token | Backend/BFF hoặc client theo kiến trúc. | Thu hồi khi hỗ trợ hoặc giảm thời hạn hiệu lực; không giả định xóa cookie hủy JWT. |
| Refresh token | Client/BFF/IdP theo policy bảo mật. | Revoke/rotate theo thiết kế, xử lý reuse phù hợp. |
| Browser UI state | JavaScript heap, DOM, app store. | Gỡ dữ liệu riêng, tránh hiển thị stale user. |
| Cache/IndexedDB/Service Worker | Browser hoặc storage riêng. | Dọn/cô lập dữ liệu theo user/tenant nếu yêu cầu. |

**Xóa một key `localStorage` không tự hủy session server.** Ngược lại, xóa session server không chắc xóa mọi nội dung đã được browser lưu offline; hai lớp phải được xác minh độc lập.

## 4. Phát triển một chính sách phiên có thể kiểm thử

Trước khi sửa code, team nên thống nhất các điều kiện:

- **Cấp phiên:** chỉ sau khi xác thực thành công; phiên anonymous có thể tồn tại cho CSRF nhưng không mang quyền đã đăng nhập.
- **Ràng buộc principal:** server tự xác định user/tenant/role từ identity đã xác minh, không tin trường `userId` hoặc `role` từ client.
- **Rotation:** thay session ID khi chuyển mức quyền quan trọng, đặc biệt sau login (chống fixation).
- **Hạn không hoạt động (idle timeout):** thời lượng không có hoạt động được chấp nhận.
- **Hạn tuyệt đối (absolute lifetime):** giới hạn tối đa dù vẫn có hoạt động.
- **Logout:** hủy quyền sử dụng phiên cũ ở backend, xử lý cookie và state phía client.
- **Đổi mật khẩu/MFA/reset quyền:** quyết định có revoke những phiên còn lại hay không; policy phải công bố.
- **Số phiên đồng thời:** có giới hạn per user/device và cách xử lý khi vượt không?
- **Gia hạn:** session có thể được làm mới theo hành vi nào? Thao tác đọc ảnh/assets có nên kéo dài phiên không?
- **Audit:** ghi sự kiện login, rotation, logout, revoke, timeout, nhưng không ghi bí mật phiên.
- **Ứng dụng đa node:** session store và invalidation phải nhất quán trên mọi instance.

### 4.1. Ma trận chính sách ví dụ

| Sự kiện | Kỳ vọng theo chính sách bài thực hành |
|---|---|
| Login thành công | Tạo/rotate session ID; cookie Secure + HttpOnly; user A thấy dữ liệu A. |
| Login thất bại | Không nâng phiên anonymous thành phiên xác thực; không tiết lộ account existence ngoài policy. |
| Session idle quá 20 phút | Request bảo vệ bị từ chối hoặc yêu cầu xác thực lại; không dùng session cũ. |
| Session sống quá 8 giờ từ login | Hết hạn tuyệt đối, kể cả có activity (nếu policy yêu cầu). |
| Logout | Session ID cũ không còn truy cập API, cookie bị clear; UI không hiện dữ liệu riêng. |
| Đổi mật khẩu | Revoke các phiên theo quyết định bảo mật, thông báo user nếu cần. |
| Nâng quyền | Rotation/re-authentication phù hợp; policy object vẫn được thực thi. |
| User A logout rồi user B login cùng browser | Không rò rỉ dữ liệu A qua UI, cache, service worker hoặc API. |

**20 phút và 8 giờ chỉ là số giả định của lab**, không phải giá trị chuẩn bắt buộc cho mọi sản phẩm. Dịch vụ có yêu cầu bảo mật và UX khác nhau; team phải chốt threat model, compliance và phương án gia hạn.

## 5. Khắc phục session fixation: chuyển danh tính phải đổi bí mật phiên

**Session fixation** là vấn đề khi một session identifier được giữ nguyên qua thời điểm người dùng được xác thực/nâng quyền, làm tăng rủi ro kẻ đã biết hoặc kiểm soát ID trước đó tiếp tục sử dụng nó sau khi quyền thay đổi.

### 5.1. Luồng cần sửa

```mermaid
flowchart LR
    A["Anonymous / pre-login session"] --> B["Xác thực thành công"]
    B --> C["Rotate session ID, bind principal"]
    C --> D["Phát cookie ID mới"]
    D --> E["Session authenticated"]
    E --> F["Logout / revoke"]
    F --> G["ID cũ không còn được chấp nhận"]
```

Điều cần kiểm chứng:

1. Trước login có session anonymous hay không; nếu có, lưu **định danh test** bằng test harness an toàn, không in giá trị vào log.
2. Sau login, session ID đã được **thay hoặc session mới được tạo** theo thiết kế.
3. Quyền đã đăng nhập **không gắn với ID cũ**.
4. Sau chuyển role/nâng quyền, policy rotation/re-authentication được áp.
5. Cookie mới có đúng `Secure`, `HttpOnly`, `Path`, `SameSite`.
6. Các tab, WebSocket hoặc API clients liên quan có cơ chế xử lý session transition nhất quán.

Trong Servlet container hiện đại, Spring Security có cơ chế session fixation protection; **không giả định mọi ứng dụng custom login đều tự gọi nó đúng**. Cần test trên stack và version thực tế.

### 5.2. Những sửa sai dễ mắc

- Chỉ gọi `request.getSession()` sau login nhưng không đảm bảo ID thay đổi.
- Tạo cookie mới bằng chuỗi dễ đoán hoặc token hardcode.
- Reset browser UI mà không đổi session record ở backend.
- Rotation khiến principal cũ/tokens khác vẫn dùng được qua một route chưa kiểm tra.
- Dùng IP/User-Agent làm khóa duy nhất để “chống fixation”; thay đổi mạng/thiết bị có thể làm hỏng UX và không phải thay thế rotation.

## 6. Idle timeout, absolute timeout và phiên hoạt động đồng thời

### 6.1. Phân biệt ba thời hạn

| Loại | Cách hiểu | Lưu ý |
|---|---|---|
| **Cookie lifetime** | Thời gian browser còn giữ cookie theo `Max-Age`/`Expires` hoặc cookie phiên. | Không tự quyết định session record ở server còn hợp lệ. |
| **Idle timeout** | Phiên hết hạn sau khoảng không hoạt động được server công nhận. | Sliding expiration cần định nghĩa hoạt động nào được gia hạn. |
| **Absolute lifetime** | Giới hạn từ lúc đăng nhập/cấp phiên, không kéo dài mãi bằng request. | Không phải mọi framework tự cung cấp nếu không cấu hình/thiết kế riêng. |

Nếu cookie còn trong browser nhưng record đã hết hạn, API phải **từ chối quyền**. Nếu cookie bị xóa nhưng session server vẫn còn, một bản sao ID cũ có thể còn hiệu lực nếu không có server invalidation. Vì vậy cả hai chiều đều cần kiểm tra.

### 6.2. Sliding expiration không giống refresh token rotation

Phiên server có thể gia hạn expiry khi user hoạt động; OAuth access/refresh tokens có lifetime và quy tắc rotation/revocation khác. Không nối logic bằng giả định “refresh token còn hạn nên cookie tự an toàn”. Nếu dùng session store phân tán, đồng hồ, TTL và record eviction phải nhất quán.

### 6.3. Xử lý đồng thời và races

- Hai tab logout/login có thể gửi request gần nhau; request tạo trước logout nhưng đến sau cần được xử lý theo chính sách.
- Đổi quyền trong backend có thể cần invalidation các session đang sống để không tiếp tục dùng role cũ.
- Rotation phải tránh gán lại ID cũ hoặc tạo trạng thái hai session cùng có quyền ngoài dự kiến.
- Nếu dùng cache quyền, cần giới hạn stale authorization; không chỉ cập nhật database rồi tin mọi instance đọc ngay.

Các vấn đề này cần integration tests với session store thật ở môi trường kiểm thử, không chỉ unit tests của controller.

## 7. Sửa logout ở đúng tầng và xác minh token cũ bị vô hiệu hóa

### 7.1. Mô hình logout đúng

Một logout cho web session thường gồm:

1. Nhận request logout đã xác thực hoặc theo contract có CSRF protection phù hợp.
2. Server xóa/invalidate session record hoặc đánh dấu revoke.
3. Gỡ authentication context/credential phía server theo framework.
4. Trả `Set-Cookie` xóa cookie tương ứng với scope đã cấp.
5. Frontend xóa state riêng và dữ liệu offline thuộc người dùng khi policy yêu cầu.
6. Các request mới dùng ID phiên cũ không còn truy cập tài nguyên bảo vệ.
7. Không rò rỉ nội dung cũ qua Back/Forward, shared browser profile, Service Worker hoặc API cache.

### 7.2. Vì sao chỉ xóa cookie chưa đủ?

```javascript
// CỐ Ý CHƯA ĐỦ: chỉ dọn state phía client.
localStorage.removeItem("session");
window.location.assign("/login");
```

Đoạn trên không gửi yêu cầu vô hiệu hóa phiên tới backend. Một session ID đã bị sao chép trước đó (nếu có) vẫn có thể được server chấp nhận cho tới lúc hết hạn. Cũng không bảo đảm cache hồ sơ riêng đã bị xóa.

### 7.3. Vì sao chỉ invalidate server chưa đủ?

Hủy session làm request mới không còn quyền, nhưng UI có thể vẫn hiển thị dữ liệu A từ state hoặc cache. Với ứng dụng trên máy dùng chung, luồng test **A → logout → B** phải xác minh giao diện, cache, download/Service Worker và API theo chính sách riêng.

### 7.4. Logout ở hệ thống liên kết

Nếu đăng nhập qua SSO/IdP, cần phân biệt:

- **Local application logout:** hủy phiên của ứng dụng/BFF.
- **IdP session logout:** kết thúc phiên đăng nhập tại nhà cung cấp danh tính, nếu sản phẩm yêu cầu.
- **Refresh/access token revocation:** tùy định dạng/token store/quy trình IdP.
- **Front-channel/back-channel logout:** cần verify signature, audience, correlation và delivery theo tiêu chuẩn/SDK đang dùng.

Không khẳng định `/logout` của web app sẽ tự hủy tất cả phiên SSO ở nơi khác. Đặc biệt **JWT access token tự chứa** có thể tiếp tục hợp lệ tới expiry nếu hệ thống không có denylist/introspection/thiết kế revoke tương ứng.

## 8. Cookie bảo mật: những thuộc tính phải chọn theo mục đích

Cookie là một phần của giao thức HTTP và chính sách browser, **không phải kho bí mật không thể đọc**. Header ví dụ của cookie phiên:

```http
HTTP/1.1 302 Found
Location: /app
Set-Cookie: __Host-session=<opaque-test-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

### 8.1. Bảng quyết định

| Thuộc tính | Vai trò | Cần chú ý khi sửa |
|---|---|---|
| `Secure` | Giới hạn browser gửi cookie trong ngữ cảnh truyền an toàn theo quy tắc cookie. | Cần HTTPS end-to-end ở public entrypoint; không tự có `Secure` vì gateway dùng TLS. |
| `HttpOnly` | Không cho JavaScript page đọc raw value qua `document.cookie`. | Dùng cho session/refresh cookie không cần JS; **không tự ngăn XSS gọi API**. |
| `SameSite=Lax` | Hạn chế nhiều ngữ cảnh cross-site, có một số ngoại lệ điều hướng top-level. | Cần test login redirect và CSRF; không coi là toàn bộ biện pháp CSRF. |
| `SameSite=Strict` | Giới hạn mạnh hơn việc gửi cookie trong ngữ cảnh cross-site. | Có thể ảnh hưởng luồng điều hướng từ website/IdP khác; test UX. |
| `SameSite=None` | Cho phép cookie ở ngữ cảnh cross-site theo chính sách browser. | Phải đi kèm `Secure` trong browser hiện đại; chỉ dùng khi thực sự cần. |
| `Path` | Giới hạn path được gửi cookie. | Không phải ranh giới bảo mật mạnh giữa các ứng dụng cùng origin. |
| `Domain` | Điều khiển phạm vi host/subdomain. | Tránh đặt rộng nếu không có nhu cầu; nguy cơ chia sẻ cookie giữa subdomains. |
| `Max-Age/Expires` | Thời hạn cookie được lưu ở browser. | Không thay server-side TTL/revoke và có thể chịu chính sách browser. |
| `Partitioned` | Phục vụ một số ngữ cảnh cookie phân vùng theo top-level site. | Không phải thay thế `SameSite`/CSRF; tương thích tùy browser/kiến trúc. |

### 8.2. Cookie preference và cookie phiên khác nhau

```http
Set-Cookie: preferred-theme=dark; Path=/; Secure; SameSite=Lax
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Cookie `preferred-theme` có thể cần JS đọc/sửa và không chứa secret. Scanner báo thiếu HttpOnly trên cookie này **không tự là lỗ hổng chiếm phiên**. Ngược lại, cookie mang ID xác thực mà JS đọc được cần review nghiêm túc. Một bản sửa không nên gắn HttpOnly mù quáng cho tất cả cookies rồi làm hỏng tính năng hoặc bỏ qua cookie phiên thật.

### 8.3. Thuộc tính phải được kiểm tra tại **response thật**

Cấu hình framework ở mã nguồn có thể đúng nhưng reverse proxy, custom response handler hoặc một route khác phát `Set-Cookie` sai. Kiểm tra **đúng host, scheme, response login/refresh/logout và path** bằng ZAP/DevTools; không chỉ nhìn file cấu hình.

## 9. Scope cookie, tiền tố và các cookie trùng tên

### 9.1. Host-only cookie so với Domain cookie

Nếu không khai báo `Domain`, browser thường giới hạn cookie cho host đã phát hành. Nếu khai báo `Domain=example.test`, cookie có thể được chia sẻ tới các subdomain phù hợp. Với session đăng nhập của ứng dụng, **host-only** thường làm giảm bề mặt cookie bị gửi tới các subdomain không cần thiết.

Một site có `app.example.test`, `static.example.test` và `admin.example.test` không nên mặc định chia sẻ session cookie qua toàn bộ `example.test`. Nếu thật sự cần SSO, dùng kiến trúc IdP/BFF và token exchange đúng tiêu chuẩn thay cho chia sẻ raw cookie quá rộng.

### 9.2. Tiền tố `__Host-` và `__Secure-`

Với browser hiện đại, một cookie bắt đầu bằng `__Host-` phải thỏa **`Secure`, `Path=/` và không có `Domain`**, đồng thời được đặt từ ngữ cảnh bảo mật. Điều này giúp giảm một số rủi ro cookie bị gán ở scope rộng hoặc shadow bởi subdomain. Tiền tố `__Secure-` yêu cầu `Secure` nhưng **không tự giới hạn Domain/Path**.

**Không đủ chỉ đổi tên cookie thành `__Host-session`.** Nếu server vẫn gắn Domain hoặc thiếu Path=/ hoặc không có Secure, cookie có thể bị browser từ chối. Sau deploy cần kiểm tra cookie có thực sự được lưu và gửi theo flow login.

### 9.3. Nhiều cookie cùng tên gây nhầm lẫn

Browser có thể giữ các cookie trùng tên với scope `Path`/`Domain` khác nhau. Trong logout, `deleteCookies("SESSION")` hoặc trả `Set-Cookie` hết hạn **không chắc xóa tất cả bản sao có scope khác** nếu không khớp policy. Điều cần làm:

- Inventory những nơi phát cookie cùng tên.
- Xác định Name/Domain/Path ở bản cũ và bản mới.
- Dọn các phiên/cookie legacy theo kế hoạch migration.
- Tránh parser lấy “cookie đầu tiên” một cách mơ hồ khi có trùng tên.
- Kiểm tra bằng browser Application/Storage, không chỉ một request header.

### 9.4. Cookie expiration và dọn legacy

Một ví dụ xóa cookie host-only đã dùng `Path=/`:

```http
Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
```

Header trên minh họa việc yêu cầu browser loại cookie phù hợp. Nó **không tự invalidate server session record**. Với cookie có Domain/Path khác, cách xóa phải khớp scope tương ứng và tuân thủ điều kiện prefix. Không đưa thông tin bí mật vào giá trị cookie trong ví dụ hay ticket.

## 10. SameSite không thay thế CSRF protection

### 10.1. Vì sao cùng cookie có thể phát sinh CSRF?

Cookie-based authentication thường được browser gắn tự động khi request thỏa chính sách cookie. Một trang ở origin khác có thể có khả năng **kích hoạt một số request** tới ứng dụng; việc script bên đó không đọc được response theo CORS **không đồng nghĩa request chưa được gửi**.

Với endpoint thay đổi trạng thái dùng cookie, cần mô hình phòng CSRF phù hợp:

- CSRF token được gắn với phiên/ngữ cảnh tin cậy và được server kiểm tra.
- Kiểm tra `Origin`/`Referer` đáng tin khi phù hợp và xử lý các trường hợp thiếu header theo policy.
- `SameSite` giảm một số hành vi cross-site nhưng có giới hạn browser/flow.
- Không dùng `GET` để thực hiện thay đổi quan trọng như xóa dữ liệu hoặc chuyển tiền.
- CORS chỉ cho phép những origin cần thiết, không coi nó là cơ chế chống CSRF hoàn chỉnh.
- Nếu triển khai token double-submit, phải hiểu yêu cầu bảo vệ/ký/ràng buộc token theo thiết kế; không coi cookie bất kỳ là đủ.

### 10.2. Vì sao HttpOnly và CSRF token có thể có yêu cầu khác nhau?

Session cookie chứa bí mật xác thực nên **nên HttpOnly** khi JS không cần đọc. Một SPA có thể cần đọc **một giá trị CSRF token không phải session secret** để gửi vào header và backend xác minh, tùy pattern framework. Trong Spring Security, `CookieCsrfTokenRepository.withHttpOnlyFalse()` là một lựa chọn cho kiểu tích hợp phù hợp, **không phải cấu hình nên áp cho session cookie**.

Nếu CSRF token cần JS-readable, phải phân tích XSS threat model, SameSite, Origin, cơ chế ký/ràng buộc token và vòng đời. Chuyển mọi cookie sang HttpOnly có thể làm hỏng flow CSRF của SPA nếu chưa sửa client/server tương ứng.

### 10.3. Ma trận tối thiểu

| Case | Auth | CSRF token | Kỳ vọng với operation ghi sử dụng session cookie |
|---|---|---|---|
| User A hợp lệ | Có | Có token hợp lệ | Cho phép nếu A có quyền object và input hợp lệ. |
| User A hợp lệ | Có | Thiếu | Từ chối theo CSRF policy. |
| User A hợp lệ | Có | Sai hoặc không thuộc phiên | Từ chối. |
| Anonymous | Không | Có/không | Không được thực hiện operation chỉ dành cho user. |
| User B hợp lệ | Có | Đúng token của B | Vẫn phải kiểm tra object/tenant authorization. |

CSRF protection và authorization là **hai lớp độc lập**. Có CSRF token đúng không có nghĩa user B được sửa object A.

## 11. CORS có credential: chỉ cho phép origin tin cậy

### 11.1. Cấu hình không nên dùng bừa

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Hai giá trị này không hợp lệ như một chính sách CORS credentialed browser request theo tiêu chuẩn hiện đại; nhiều browser sẽ từ chối cho script đọc response. Nhưng việc browser từ chối **không chứng minh backend đang bảo vệ mọi dữ liệu** hoặc ngăn CSRF.

Khi dùng cookie/session và frontend khác origin, cần:

1. Liệt kê **exact origins** được cho phép, gồm scheme, host và port.
2. Chỉ bật credentials cho origin có nhu cầu thực.
3. Không phản chiếu `Origin` tùy ý vào `Access-Control-Allow-Origin`.
4. Nếu phản hồi CORS phụ thuộc Origin, bảo đảm cache có xử lý `Vary: Origin` phù hợp.
5. Giới hạn methods/headers theo contract; không dùng CORS làm kiểm tra authorization.
6. Kiểm tra preflight `OPTIONS` và request thật trong browser, kể cả SameSite/third-party-cookie restrictions.
7. Không coi việc API công khai không có credential là vấn đề chỉ vì thiếu `Access-Control-Allow-Credentials`.

### 11.2. Test cả trước và sau sửa

- Origin được phép: có thể gọi API theo session và đọc response đúng quyền.
- Origin không được phép: browser không cấp quyền đọc response theo CORS.
- Request ghi có cookie: vẫn cần CSRF/authorization độc lập.
- BFF/server-to-server clients: CORS browser **không** phải cơ chế chặn request trực tiếp từ server; backend phải kiểm tra credential và quyền.

## 12. TLS, reverse proxy và lý do cookie mất Secure dù dùng HTTPS

Một hệ thống có thể dùng:

```text
Browser --HTTPS--> Load Balancer / Reverse Proxy --HTTP nội bộ--> Spring app
```

Browser nhìn thấy HTTPS, nhưng Spring app có thể thấy kết nối nội bộ là HTTP. Nếu ứng dụng tạo cookie dựa vào request scheme mà chưa được cấu hình **trusted forwarded headers**, nó có thể phát cookie thiếu `Secure` hoặc xây redirect URL `http://...`.

### 12.1. Quy trình sửa

1. Xác định **public TLS entrypoint** và hop kết thúc TLS.
2. Xác nhận request từ mạng bên ngoài không thể tự ý quyết định `X-Forwarded-Proto`/`Forwarded` mà backend tin.
3. Cấu hình proxy **xóa/ghi đè các forwarded headers** từ client không tin cậy, chỉ chuyển metadata do proxy xác nhận.
4. Cấu hình Spring Boot hiểu forwarded headers từ **trusted proxy** theo kiến trúc.
5. Đặt `Secure` cho **session cookie production** dựa trên public HTTPS policy, không dựa vào hi vọng framework tự phát hiện.
6. Kiểm tra redirect URLs, cookie flags và absolute links trong response từ **public origin thực tế**.
7. Bảo vệ hop nội bộ bằng mạng riêng, mTLS hoặc TLS khi threat model yêu cầu.

### 12.2. Ví dụ cấu hình có điều kiện

```yaml
# Ví dụ cho Spring Boot, chỉ dùng khi upstream proxy đáng tin
# đã loại bỏ forwarded headers do client ngoài tự đưa vào.
server:
  forward-headers-strategy: framework
```

Đây không phải một biện pháp an toàn tự thân: nếu ứng dụng trực tiếp tin `Forwarded` do client gửi, attacker có thể tác động cách app suy ra scheme/host. Thiết kế phải ràng buộc trust boundary của proxy và kiểm thử qua đúng public entrypoint.

### 12.3. Đừng “sửa” bằng cách tắt HTTPS validation

Khi ZAP/browser không kết nối được vì chứng thư staging, cần cấu hình **CA thử nghiệm do team kiểm soát** hoặc TLS chain đúng, không tắt kiểm tra chứng thư cho production client. Lỗi proxy/TLS trong một lần DAST là **SCAN_ERROR**, không phải chứng cứ ứng dụng không có lỗ hổng.

## 13. HSTS: buộc dùng HTTPS với giới hạn triển khai rõ

`Strict-Transport-Security` (HSTS) thông báo browser ưu tiên/kết nối HTTPS với host theo policy. Ví dụ:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**Đây là ví dụ, không phải mặc định bắt buộc.** Trước khi bật `includeSubDomains`, phải xác minh **mọi subdomain nằm trong phạm vi** hỗ trợ HTTPS đúng. `preload` là cam kết rộng hơn, cần đáp ứng điều kiện của chương trình preload và có kế hoạch rollback khó/không tức thời. HSTS chỉ có ý nghĩa khi được gửi trên kết nối HTTPS hợp lệ; HTTP redirect vẫn nên được cấu hình đúng.

### 13.1. Quy trình rollout

- Thử trên staging với `max-age` ngắn theo kế hoạch và kiểm tra các subdomain liên quan.
- Đảm bảo CDN/LB và backend không phát header mâu thuẫn.
- Đo lỗi TLS/certificate và các khách hàng cũ trước khi tăng thời hạn.
- Không thêm `includeSubDomains` hoặc `preload` chỉ để hết một alert nếu domain có dịch vụ HTTP hợp lệ chưa chuyển.
- Xem xét browser preload list và ảnh hưởng tới DNS/hostnames nội bộ.

HSTS không thay `Secure` trên cookie và không sửa authorization hoặc session fixation.

## 14. CSP, chống clickjacking, referrer và MIME sniffing

Bài toán “cấu hình bảo mật” không chỉ xoay quanh cookie. Một số header giảm tác động của XSS, clickjacking hoặc lộ URL:

| Header/cơ chế | Mục tiêu | Điều cần xét khi sửa |
|---|---|---|
| **Content-Security-Policy** | Giới hạn nguồn script/style/frame và các khả năng browser theo directive. | Cần inventory script/nonce/hash, loại bỏ inline không an toàn; không coi CSP là thay thế output encoding. |
| **frame-ancestors** (CSP) | Kiểm soát site nào được phép nhúng trang trong frame. | Đặt ở response có thể bị nhúng; không có hiệu lực qua `<meta>`. |
| **X-Frame-Options** | Biện pháp tương thích để hạn chế framing ở browser hỗ trợ. | `DENY` hoặc `SAMEORIGIN` theo chức năng; không áp máy móc cho widget được nhúng hợp lệ. |
| **Referrer-Policy** | Kiểm soát thông tin URL nguồn gửi trong `Referer`. | `no-referrer` hoặc policy phù hợp; không xóa URL khỏi server log/history. |
| **X-Content-Type-Options: nosniff** | Giảm việc browser xử lý sai MIME type trong các ngữ cảnh nhất định. | Server vẫn cần `Content-Type` đúng. |
| **Permissions-Policy** | Kiểm soát quyền truy cập một số browser features. | Chọn theo nhu cầu thực, browser support và UX. |
| **Cache-Control** | Điều chỉnh HTTP caching theo loại response. | `no-store` cho response nhạy cảm khi phù hợp, không gộp với cache của Service Worker. |

### 14.1. Ví dụ header theo từng loại response

```http
# Cho một HTML trang tài khoản được xác thực (minh họa).
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Cache-Control: no-store
```

**Nonce trong ví dụ không phải giá trị để dùng nguyên trong production.** Nonce thật cần được sinh đủ ngẫu nhiên **cho từng response** và được sử dụng nhất quán trong HTML/scripts được phép. Nếu hệ thống chưa hỗ trợ nonce/hash an toàn, cần migration CSP có kiểm soát, có thể dùng `Content-Security-Policy-Report-Only` để quan sát trước khi enforce; không thêm `'unsafe-inline'` bừa chỉ để trang hoạt động.

### 14.2. XSS vẫn là lỗi cần sửa gốc

CSP và HttpOnly cookie có thể giảm một số tác động của XSS nhưng không làm code render HTML không an toàn trở nên đúng. Cần escaping/output encoding theo ngữ cảnh, DOM APIs an toàn, template/framework behavior và dependency review. Nếu lỗ hổng XSS được xác minh, sửa **sink**, không chỉ thêm CSP rồi đóng finding.

## 15. Response nhạy cảm và cache: tránh lộ dữ liệu sau logout

### 15.1. HTTP cache khác Cache Storage và BFCache

- **HTTP cache** tuân theo HTTP caching directives và ngữ cảnh browser/proxy.
- **Cache Storage** do code browser/Service Worker chủ động quản lý.
- **IndexedDB** có thể lưu dữ liệu hồ sơ/offline nhiều phiên.
- **BFCache** có thể giữ/khôi phục trạng thái trang trong navigation history theo browser/version.
- **JavaScript state** giữ dữ liệu khi SPA chưa hủy component hoặc store.

Một `Cache-Control: no-store` trên API response hướng dẫn cache tuân thủ HTTP không lưu response, nhưng **không thay thế việc dọn cache do JavaScript đã chủ động tạo** và không thể dùng như bảo đảm tuyệt đối rằng mọi trang/private state biến mất khi người dùng bấm Back.

### 15.2. Sửa ở ba lớp

1. **Backend:** chỉ trả DTO được phép, kiểm tra quyền mỗi request và áp cache policy thích hợp cho dữ liệu riêng.
2. **Frontend:** không để dữ liệu A tồn tại ở state/cache sau logout hoặc đăng nhập B ngoài policy.
3. **Offline/PWA:** tránh cache endpoint riêng tư nếu không cần; nếu cần, cô lập theo user/tenant và dọn khi đổi tài khoản.

Không nên đặt `no-store` cho mọi asset công khai versioned vì sẽ giảm hiệu năng không cần thiết. Phân loại response **private vs public** trước.

### 15.3. Ca kiểm thử chia sẻ thiết bị

```text
Browser profile test mới
  1. Login A -> tải profile/đơn A
  2. Xác minh A thấy dữ liệu A
  3. Logout A -> session cũ bị vô hiệu hóa
  4. Login B trong CÙNG browser profile
  5. Back/Forward, reload và offline theo chức năng
  6. B không được nhìn/đọc dữ liệu riêng A
```

Nếu test luôn tạo browser context mới cho B, lỗi cache/state liên tài khoản có thể bị bỏ sót.

## 16. Token OAuth/OIDC và kiến trúc BFF: sửa đúng loại phiên

### 16.1. Không trộn lẫn token

| Loại | Mục đích | Điều cần bảo vệ |
|---|---|---|
| **Authorization code** | Đổi lấy token theo flow OIDC/OAuth phù hợp. | `state`, PKCE theo loại client, callback URI, không log code. |
| **Access token** | Cho resource server thực thi quyền truy cập API. | Audience, scope, expiry, ký/issuer theo định dạng; không dùng như ID token. |
| **Refresh token** | Xin access token mới theo policy. | Lưu trữ, rotation/reuse detection/revocation tùy IdP/client. |
| **ID token** | Xác nhận danh tính cho OIDC client theo flow. | Signature/issuer/audience/nonce theo flow; không dùng làm bearer API thay access token. |
| **App session ID** | Tham chiếu một phiên tại web backend/BFF. | Opaque, rotate/invalidate, cookie flags và CSRF. |

BFF có thể giữ OAuth tokens phía backend và chỉ đưa browser một session cookie `HttpOnly`. Cách này giảm nhu cầu lưu raw token trong JS nhưng **không miễn trừ CSRF, XSS, authorization hoặc bảo vệ backend token store**.

### 16.2. Khi dùng JWT stateless

Nếu resource server chỉ kiểm tra JWT signature/expiry mà không có danh sách thu hồi hoặc introspection, một JWT đã được phát hành có thể còn dùng được **sau khi browser logout** đến khi hết hạn. Biện pháp cần thiết kế tùy hệ thống:

- Access tokens có thời hạn ngắn phù hợp.
- Refresh token rotation và revoke ở nơi lưu phù hợp.
- Session/revocation store, token versioning hoặc introspection khi yêu cầu thu hồi tức thời.
- Re-authentication cho thao tác nhạy cảm.
- Quan sát reuse/race và clock skew, không dựa vào client xóa token để bảo vệ backend.

**Không tuyên bố mọi JWT phải bị đưa vào denylist**; cách xử lý phụ thuộc yêu cầu thu hồi, tải và kiến trúc. Nhưng nếu sản phẩm hứa “logout làm token cũ vô hiệu hóa ngay”, hệ thống phải có cơ chế bảo đảm điều đó và test thực tế.

## 17. Ví dụ sửa cookie trong Spring Boot theo environment

Ví dụ sau giả định ứng dụng web dùng **server-side session cookie** trên HTTPS public origin:

```yaml
# application-prod.yml — minh họa, KHÔNG tự áp vào mọi dự án.
server:
  servlet:
    session:
      timeout: 20m
      cookie:
        name: __Host-session
        path: /
        secure: true
        http-only: true
        same-site: lax
# Không đặt cookie.domain: __Host- yêu cầu host-only cookie.
```

**Lưu ý về phiên bản:** tên property và hành vi session/cookie phụ thuộc phiên bản Spring Boot, Spring Session, Servlet container và proxy. Phải kiểm tra cấu hình **đã được version dự án hỗ trợ** và header `Set-Cookie` thực tế. `timeout: 20m` hướng tới session idle timeout kiểu servlet; **không tự thực hiện absolute lifetime 8 giờ** của ví dụ policy.

### 17.1. Các lỗi khi triển khai

- Production HTTPS nhưng `secure: false` vì dev chạy HTTP.
- Đặt `cookie.domain: example.test` cùng `__Host-session`, khiến browser từ chối cookie.
- Ứng dụng custom tự gọi `response.addCookie(...)` và ghi đè flag dù config mặc định đúng.
- Spring Session hoặc gateway dùng tên cookie khác, nên config sửa không áp vào cookie thực.
- Proxy thiếu forwarded headers đáng tin, phát redirect sai scheme.
- Session cookie được set ở nhiều path/domain không nhất quán.
- Không kiểm tra phiên cũ sau đổi cookie name/rotation.

### 17.2. Development không phải production

Nếu dev dùng `http://localhost`, browser có ngoại lệ/behavior cookie khác tùy môi trường. Đừng “để dev chạy được” bằng cách hạ `Secure` cho production. Tốt hơn có **profile cấu hình tách biệt**, và dùng HTTPS cục bộ khi cần kiểm tra đúng hành vi cookie production.

## 18. Ví dụ Spring Security: session fixation, CSRF và logout

Một cấu hình minh họa cho Spring Security 6 với form-based login và server-managed session:

```java
// Imports/bean wiring phụ thuộc dự án thực; đây là khung minh họa.
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**", "/error").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .sessionManagement(session -> session
            .sessionFixation(fixation -> fixation.changeSessionId()))
        .logout(logout -> logout
            .logoutUrl("/logout")
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .deleteCookies("__Host-session"))
        .build();
}
```

### 18.1. Đoạn cấu hình này giải quyết gì?

- `authorizeHttpRequests` yêu cầu xác thực với những route không được `permitAll`.
- `formLogin` minh họa flow login dựa trên session.
- `csrf` giữ cơ chế CSRF được cấu hình phù hợp với form/session.
- `changeSessionId` yêu cầu rotation theo Servlet session fixation protection khi framework/container hỗ trợ.
- `logout` invalidate session, clear security context và yêu cầu xóa cookie theo tên.

**Đây không phải cấu hình production đầy đủ.** Cần cấu hình user provider/password encoder, session store, error handling, cookie issuance, timeout, absolute lifetime (nếu cần), quyền object/tenant, CSRF token integration và hạ tầng proxy. Khi dùng Spring Session, custom cookie serializer hay một tên cookie khác, phải kiểm tra `deleteCookies` có thực sự xóa đúng cookie/scope và session backend có bị invalidate.

### 18.2. Dù có authenticated() vẫn cần object authorization

Ví dụ `GET /api/orders/{id}`: bất cứ user đăng nhập nào có thể vượt qua `authenticated()`, nhưng chỉ được xem object theo policy. Phải kiểm tra owner/tenant/membership trong service/repository:

```java
// Pseudocode: quyền owner-only theo chính sách lab.
public OrderPublicDto getOrder(String orderId, String subject) {
    Order order = orderRepository
        .findByIdAndOwnerSubject(orderId, subject)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));
    return orderMapper.toPublicDto(order);
}
```

`subject` phải được lấy từ security context đã xác minh chứ không từ body/query do client tự gửi. Chính sách read-only này là ví dụ, hệ thống có chia sẻ cần mô hình quyền rộng hơn đúng nghiệp vụ.

### 18.3. Một thay đổi quá dễ gây lỗi: tắt CSRF để sửa 403

```java
// MẪU KHÔNG NÊN COPY: vô hiệu hóa CSRF toàn bộ cho cookie-auth.
http.csrf(csrf -> csrf.disable());
```

Nếu test `POST /logout` hoặc form submit bị 403 do thiếu CSRF token, **đừng vội tắt CSRF toàn hệ thống**. Hãy sửa browser/test harness gửi token theo flow, phân biệt endpoint thực sự dùng cookie/session với API stateless bearer theo threat model và đưa exception nhỏ có giải thích nếu cần.

## 19. Test Spring/MockMvc: từ policy đến assertion

### 19.1. Test CSRF với authenticated test principal

```java
// Khung JUnit 5 + Spring Security Test / MockMvc.
// Giả định có endpoint POST /api/profile và fixture test.
@Test
void stateChangingRequestWithoutCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/api/profile")
            .with(user("user-A-test"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Updated\"}"))
        .andExpect(status().isForbidden());
}

@Test
void stateChangingRequestWithCsrfCanReachBusinessValidation()
        throws Exception {
    mockMvc.perform(post("/api/profile")
            .with(user("user-A-test"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Updated\"}"))
        .andExpect(status().is2xxSuccessful());
}
```

Đoạn test thứ hai **chỉ minh họa hướng assertion**: status cụ thể có thể là 200, 204 hoặc kết quả khác theo contract. Khi test thật, phải có fixture/service/config đảm bảo request được phép và chỉ sửa dữ liệu giả. Nếu request bị object authorization chặn, đó là một bài test quyền khác, không dùng để chứng minh CSRF hoạt động.

### 19.2. Test session fixation và logout

Các trường hợp cần kiểm tra bằng integration test thay vì chỉ nhìn config:

| Case | Input/điều kiện | Assertion |
|---|---|---|
| S01 | Pre-login session → login A | Session ID sau login đã rotation; không tái dùng ID cũ có quyền. |
| S02 | Session A hợp lệ gọi API private | Đúng response/role, cookie có flags theo policy. |
| S03 | Logout bằng request CSRF hợp lệ | Session A bị invalidate; cookie bị expire. |
| S04 | Dùng ID cookie cũ sau logout | Không thể đọc API private bằng session cũ. |
| S05 | Session idle timeout | Request sau timeout bị từ chối/đòi login. |
| S06 | Absolute timeout (nếu có) | Session không kéo dài vượt giới hạn dù activity. |
| S07 | Role/permission bị thu hồi | Request sau event tuân thủ policy mới. |
| S08 | A logout → B login cùng browser | Không lộ data/cache/UI của A. |
| S09 | CSRF token sai/thiếu ở POST | Từ chối theo policy; không có DB side effect. |
| S10 | Cùng cookie name khác Path/Domain | Không còn cookie legacy ngoài ý muốn sau migration. |

**Lưu ý:** Unit test gọi security filter bằng `with(user(...))` hoặc `with(jwt())` thường **giả lập authentication**, không kiểm chứng ký JWT, login thực hoặc TTL của session store. Muốn xác minh session lifecycle phải có end-to-end/integration test qua login/logout thật ở môi trường test có state.

## 20. Browser test bằng Playwright: quan sát cookie và logout

Các ví dụ TypeScript dưới đây **chỉ là khung test minh họa** cho dự án đã cài Playwright. `loginAsTestUser` là fixture/helper do team cung cấp và không được in token/mật khẩu trong log.

### 20.1. Kiểm tra cookie thực được browser nhận

```typescript
import { test, expect } from "@playwright/test";

test("session cookie có flags theo policy", async ({ page, context }) => {
  await page.goto("https://staging.example.test/login");
  await loginAsTestUser(page, "user-A-test");

  const cookies = await context.cookies("https://staging.example.test");
  const session = cookies.find(c => c.name === "__Host-session");

  expect(session).toBeDefined();
  expect(session?.httpOnly).toBe(true);
  expect(session?.secure).toBe(true);
  expect(session?.path).toBe("/");
  expect(session?.sameSite).toBe("Lax");
  expect(session?.domain).toBe("staging.example.test");
  // Không log session.value hoặc toàn bộ cookie object.
});
```

Giá trị `sameSite`, domain và tên cookie trong test phải khớp **policy/flow thật**. Playwright `context.cookies()` có thể cung cấp metadata cookie, nhưng **không chứng minh** session backend đã được hủy hay CSRF đã bảo vệ operation. Tên miền từ `cookies().domain` có thể cần chuẩn hóa theo cách browser trả về; assertion exact chỉ có ý nghĩa với host-only cookie mẫu.

### 20.2. Kiểm tra logout thật, không chỉ UI redirect

Một flow E2E nên gồm:

1. Login A và xác minh một request `/api/me` trả đúng principal A.
2. Logout bằng **thao tác giao diện hợp lệ** theo CSRF/auth flow.
3. Dùng một client kiểm thử riêng có thể tái sử dụng **session ID test cũ** (giữ trong test harness bảo mật, không log) gọi endpoint private và xác nhận bị từ chối.
4. Kiểm tra browser không còn cookie phiên có quyền và giao diện không giữ nội dung riêng A.
5. Login B trong **cùng browser context**; xác minh không thể đọc dữ liệu A qua Back/Forward/cache.
6. Kiểm tra phiên không bị vô hiệu hóa ngoài ý muốn trên các thiết bị khác nếu contract nói logout chỉ phiên hiện tại.

Nếu test chỉ xác nhận `page.url().endsWith("/login")` sau logout, đó là **coverage thiếu** đối với server-side invalidation.

### 20.3. Tránh rò rỉ credential trong test artifact

Browser HAR, video, screenshot, ZAP session và CI traces có thể chứa cookie/token hoặc PII. Dùng account/fixture giả, tắt hoặc mask capture nhạy cảm, giới hạn quyền đọc/retention và không xuất raw values sang ticket. Nếu cần bảo đảm token cũ vô hiệu hóa, test harness có thể giữ giá trị trong bộ nhớ được kiểm soát rồi xóa sau test, thay vì in nó vào report.

## 21. Xác minh bằng OWASP ZAP: đọc từng HTTP message

### 21.1. ZAP quan sát được gì?

OWASP ZAP có thể proxy traffic, xem `Set-Cookie`, `Cookie`, status, headers, redirect và các cảnh báo về configuration tùy rule/add-on. Nhưng **một alert không đồng nghĩa session/server state đã được kiểm thử**. ZAP không tự biết mọi cache browser, token store, quyền object hay session ID cũ có còn hiệu lực sau logout nếu không có test workflow cụ thể.

### 21.2. Workflow kiểm tra sau sửa

1. Chốt **build/commit**, ZAP version, target origin và scope staging.
2. Xóa trạng thái test cũ theo kế hoạch, nhưng giữ riêng một ca migration dùng profile có legacy cookie.
3. Login với account A qua browser/API client test đi qua ZAP.
4. Mở message chứa `Set-Cookie`; so **tên cookie, flags, scope, expiry** với chính sách, ẩn giá trị.
5. Gọi protected API; xác minh response là **JSON đúng principal**, không phải `200 HTML` login/SPA fallback.
6. Logout bằng flow hợp lệ; mở response xóa cookie và xác minh request tiếp theo không còn quyền.
7. Với test có quyền, kiểm tra session ID cũ từ harness bị từ chối bởi backend.
8. Kiểm tra các response nhạy cảm có cache policy phù hợp và frontend không để lộ dữ liệu khi đổi user.
9. Đối chiếu logs gateway/service/session store để xác nhận response origin và session invalidation.
10. Ghi alert còn lại/FP/NOT_COVERED cùng bằng chứng và owner, không chỉ tổng số risk.

### 21.3. ZAP passive và active: giới hạn an toàn

Một passive scanning **rule** không tự chèn payload tấn công, nhưng spider/crawler **vẫn gửi HTTP request** và có thể gây side effect nếu ứng dụng có endpoint không idempotent. Không chạy active scan vô điều kiện trên login/logout/reset password/IdP hoặc chức năng ghi dữ liệu; cấu hình các test case rõ ràng, giới hạn tốc độ, scope và có cleanup.

### 21.4. Không nhầm origin của cookie

Cookie có thể được set bởi:

- Ứng dụng web/BFF.
- Identity provider trên host khác.
- Gateway/reverse proxy.
- Một script browser không phải response backend.
- Thành phần bên thứ ba trong phạm vi cookie riêng.

Khi ZAP báo thiếu flag, mở **đúng response và hostname** rồi xác định owner. Không chỉnh Spring app nếu cookie bị phát từ IdP ngoài phần sở hữu của team; thay vào đó xử lý với đơn vị quản lý IdP và test lại luồng liên quan.

## 22. SAST: xác định đường phát cookie hoặc config sai

Semgrep/CodeQL giúp tìm **source và cấu hình tạo cookie, redirect, session state hoặc response header** ở mã nguồn. Các vị trí cần review:

| Mẫu code/config | Câu hỏi |
|---|---|
| `Cookie cookie = new Cookie(...)` | Có `setHttpOnly`, `setSecure`, Path và policy tương ứng không? |
| `ResponseCookie.from(...)` | Chuỗi builder cuối cùng có flags đúng không? |
| `document.cookie = ...` | Có đang ghi session secret từ JS không? |
| `localStorage.setItem(...)` | Giá trị có là refresh/access token nhạy cảm không? |
| `HttpSecurity.csrf(... disable ...)` | Ứng dụng có dùng cookie auth và operation ghi không? |
| Session creation/login custom | Có rotate ID sau nâng quyền và invalidate đúng lúc logout không? |
| Redirect URL builder | Có dùng scheme/host từ forwarded headers không tin cậy không? |
| CORS `allowedOriginPatterns` | Origin pattern có quá rộng khi dùng credentials không? |
| Response header filter | CSP/HSTS/no-store áp cho đúng loại route/response không? |

### 22.1. Rule Semgrep minh họa để tìm cookie có HttpOnly bị tắt

```yaml
# Rule minh họa hẹp; không phải chứng cứ lỗ hổng hoàn chỉnh.
rules:
  - id: demo.java-cookie-httponly-false-review
    languages: [java]
    severity: WARNING
    message: "Review cookie purpose before disabling HttpOnly."
    pattern: $COOKIE.setHttpOnly(false);
```

Rule này có thể **báo FP** với cookie preference hoặc CSRF token được cố ý cho JS đọc theo kiến trúc. Nó cũng có thể **bỏ sót** cấu hình YAML, `ResponseCookie` builder, wrapper hoặc cookie do proxy/IdP phát. Phải chạy trên source roots đúng, review call sites và test header runtime.

### 22.2. CodeQL và dữ liệu runtime khác nhau

CodeQL có thể hỗ trợ truy dấu API gọi tạo cookie hoặc luồng dữ liệu nhạy cảm đến storage/URL theo query/model phù hợp. Nhưng **CodeQL không tự quan sát proxy đã gắn header gì** và DAST không tự hiểu mọi đường mã nguồn hoặc config deploy. Vì vậy:

- **SAST:** tìm vị trí và nguyên nhân cần sửa.
- **Configuration review:** xác nhận policy và config version của từng environment.
- **DAST/browser:** quan sát `Set-Cookie`/session/headers tại public origin.
- **Integration tests:** khẳng định logout, rotation, timeout, authz và side effects.
- **Logs:** đối chiếu session store và response origin.

Không đóng finding chỉ vì rule im lặng nếu DAST/browser vẫn thấy cookie yếu.

## 23. Phân biệt cảnh báo sai, sửa chưa đủ và thiếu coverage

| Quan sát | Phân loại hợp lý | Hành động |
|---|---|---|
| ZAP báo `HttpOnly` trên cookie `preferred-theme` không nhạy và policy cho JS đọc. | Có thể **FALSE_POSITIVE** hoặc cấu hình được chấp nhận. | Ghi cookie purpose và evidence, chỉnh rule/filter có scope. |
| Cookie phiên thật thiếu `HttpOnly` trên `/login`. | **VALID_FINDING** nếu đúng policy. | Sửa ở nơi phát cookie và verify browser behavior. |
| Sau sửa, cookie đã `HttpOnly` nhưng `Secure` vẫn thiếu. | **PARTIAL_REMEDIATION**. | Sửa TLS/proxy/config; không đóng ticket. |
| UI đưa về `/login` nhưng session ID cũ gọi API vẫn 200. | **VERIFIED_ISSUE** theo policy logout. | Hủy session server, xử lý token lifecycle. |
| ZAP hết alert vì login thất bại, mọi API trả 401. | **NOT_COVERED / AUTH_NOT_READY**. | Sửa auth context/test, không gọi remediation PASS. |
| `POST /logout` trả 403 vì thiếu CSRF ở test runner. | **TEST_SETUP_ERROR hoặc EXPECTED_CSRF_DENIAL** tùy case. | Phân biệt test âm tính với lỗi flow hợp lệ. |
| Session cookie đúng trên app nhưng cookie cùng tên do gateway còn sai. | **PARTIAL_REMEDIATION**. | Inventory lại tất cả Set-Cookie origins. |
| Header `no-store` đúng nhưng Service Worker cache hồ sơ A. | **VALID_CACHE_LEAK_RISK** nếu trái policy. | Sửa Service Worker/cache isolation và browser tests. |
| Login sau sửa bị kẹt redirect hoặc mất cookie vì `__Host-` sai Domain. | **REGRESSION_FAILURE**. | Sửa cookie scope, retest positive login. |
| CodeQL tìm session fixation nhưng framework thay ID và test chứng minh. | Có thể **FALSE_POSITIVE** của model. | Ghi implementation/version và evidence của rotation. |

### 23.1. Không trộn ba trạng thái

- **False positive:** một nhận định của tool không đúng theo evidence/policy được kiểm tra.
- **Not covered:** không đến đúng flow/role/browser/route hoặc thiếu assertion.
- **Risk accepted:** rủi ro còn tồn tại nhưng được chấp nhận có owner, điều kiện và thời hạn.

Một kiểm tra **không tái hiện được vì WAF, 401 hoặc proxy/TLS lỗi** không tự là false positive. Đã có WAF cũng không thay thế sửa session/cookie root cause ở backend.

## 24. Kế hoạch khắc phục có thể rollback và không làm hỏng đăng nhập

### 24.1. Thay đổi cookie có thể phá luồng hợp lệ

Ví dụ:

- Thêm `Secure` nhưng staging/test đang chạy trên HTTP nên browser không gửi cookie trong flow dự kiến.
- Chuyển `SameSite=None` sang `Strict` khiến callback từ IdP hoặc chuyển trang cross-site không còn cookie theo giả định cũ.
- Đổi tên sang `__Host-session` nhưng vẫn gắn Domain dẫn tới cookie bị reject.
- Thay `Path=/app` sang `Path=/` mà không migrate cookies cũ khiến tồn tại hai bản.
- Tăng CSP đột ngột và chặn JS cần thiết cho login, MFA hoặc consent.
- Bật HSTS `includeSubDomains` trong khi một subdomain chưa hỗ trợ HTTPS.
- Bật CSRF global nhưng mobile/API test client không dùng cookie có quy trình khác và bị từ chối ngoài ý muốn.

**Một bản sửa đúng bảo mật nhưng làm login/logout/auth API không hoạt động vẫn là triển khai chưa đạt.** Cần positive controls và kế hoạch rollback.

### 24.2. Quy trình triển khai đề xuất

1. Lập inventory nơi phát cookie, các client (web/mobile/SSO), môi trường và proxy.
2. Viết **policy mong đợi** bằng bảng test trước khi sửa.
3. Đổi cấu hình/code ở đúng owner; thêm integration/browser tests.
4. Deploy staging qua **cùng public entrypoint** và HTTPS như production.
5. Chạy login, MFA/SSO, reset password, logout, reconnect, Back/Forward và cookie migration.
6. Kiểm tra protected API, CSRF, object authorization và session ID cũ.
7. Giám sát login success, 401/403 bất thường, redirect loops và support tickets.
8. Rollout theo canary/phased deployment nếu hệ thống đủ lớn; theo dõi lỗi trước khi mở rộng.
9. Đảm bảo rollback không tái mở cookie/session flaw đã biết; phương án mitigation tạm có owner.
10. Chốt remediation khi build đã deploy và regression evidence được lưu an toàn.

### 24.3. Nếu xảy ra lộ session token

Nếu phát hiện raw session cookie/access token thật đã được log hoặc chia sẻ, xử lý theo quy trình sự cố bảo mật: bảo vệ log, đánh giá phạm vi, revoke/rotate credential/keys thích hợp và thông báo các bên theo chính sách. **Đổi cookie HttpOnly không thu hồi credential đã bị lộ trước đó.**

## 25. Đưa sửa và xác minh vào CI/CD

```mermaid
flowchart TD
    A["PR: session/cookie/header code + config"] --> B["Semgrep / CodeQL + config review"]
    B --> C["Unit tests CSRF/authorization/session policy"]
    C --> D["Build + deployment metadata"]
    D --> E["Deploy HTTPS staging qua trusted proxy"]
    E --> F["Browser login, cookie, rotation, logout"]
    F --> G["ZAP/HTTP header passive checks"]
    G --> H["Account switch + cache + protected API"]
    H --> I{"Security assertions và coverage đạt?"}
    I -- "Có" --> J["Release evidence + monitor canary"]
    I -- "Không / chưa rõ" --> K["Fix / triage / NOT_COVERED / SCAN_ERROR"]
    K --> A
```

### 25.1. Gate độc lập

| Gate | Điều phải đạt | Khi thất bại |
|---|---|---|
| **SAST** | Rule/query chạy đúng source roots; cảnh báo config/cookie được review. | Không tính parser error là “0 findings”. |
| **Build/config** | Cookie/session policy theo environment; secrets không ở frontend. | Dừng/triage sai cấu hình. |
| **Authentication smoke** | A đăng nhập thành công, API trả JSON đúng principal. | `AUTH_NOT_READY`, không chạy kết luận DAST protected. |
| **Cookie/header** | Flags/scope/HSTS/CSP/cache đúng response/role theo policy. | `CONFIG_VALIDATION_FAIL` hoặc exception có owner. |
| **Session lifecycle** | Rotation, logout, expiry và old-cookie denial được xác minh. | `SESSION_REGRESSION_FAIL`. |
| **CSRF/authorization** | State-changing requests và object policy đúng. | `SECURITY_POLICY_FAIL`. |
| **Browser data isolation** | A→logout→B không rò rỉ UI/cache riêng. | `CROSS_USER_DATA_FAIL`. |
| **DAST coverage** | Scan không bị 401/403 gateway hoặc parser lỗi làm mất phạm vi. | `NOT_COVERED`/`SCAN_ERROR`, không PASS. |
| **Release** | Verified issues, blockers, owner và evidence đầy đủ. | Quyết định theo risk policy, không chỉ severity. |

### 25.2. Trạng thái máy đọc được (minh họa)

```text
COOKIE_POLICY_PASS
COOKIE_POLICY_FAIL
SESSION_ROTATION_PASS
SESSION_ROTATION_FAIL
LOGOUT_REVOCATION_PASS
LOGOUT_REVOCATION_FAIL
CSRF_POLICY_PASS
CSRF_POLICY_FAIL
AUTH_NOT_READY
BROWSER_NOT_COVERED
DAST_SCAN_ERROR
FINDING_NEEDS_REVIEW
VERIFIED_SECURITY_ISSUE
REGRESSION_PASS
```

Những nhãn là **quy ước ví dụ của pipeline**, không phải trạng thái mặc định của ZAP/Semgrep/CodeQL. Một scan có thể đạt cookie flag nhưng thất bại logout; dashboard phải giữ các chiều độc lập, không gộp thành một màu xanh.

### 25.3. Bằng chứng để chốt PR/release

- Commit/image digest và environment.
- Danh sách cookie **theo tên/flags, không có giá trị**.
- HTTP status và response headers đã redacted.
- Case ID: login rotation, logout old-session denial, CSRF positive/negative.
- Test tài khoản A/B và browser cache isolation.
- ZAP rule/instance sau sửa, kèm trường hợp FP/exception có bằng chứng.
- Tình trạng auth coverage, scanner errors, proxy/TLS consistency.
- Owner, thời hạn và điều kiện mở lại finding.

## 26. Bài thực hành: sửa ba lỗi trên một ứng dụng Spring

### 26.1. Đề bài

Một ứng dụng quản lý hóa đơn staging có:

- Form login phát cookie `APPSESSID`, hiện tại `HttpOnly=false` và `Secure=false`.
- Website public qua HTTPS reverse proxy nhưng Spring thấy internal HTTP.
- Controller `POST /logout` chỉ chuyển frontend về `/login` mà không invalidate session.
- Backend dùng cookie auth và có `POST /api/invoices/{id}/approve` thay đổi trạng thái.
- Có `GET /api/me` trả dữ liệu riêng và một PWA lưu response vào Cache Storage.
- Sau logout A, user B trong cùng browser còn nhìn thấy profile A khi offline.
- Scanner ZAP báo missing cookie flags, CSP và cache warning.

**Mọi dữ liệu ở tình huống đều là giả và chỉ dùng trong lab được cấp phép.**

### 26.2. Nhiệm vụ của học viên

1. Xác định những vấn đề nào thuộc **session backend**, **cookie issuance**, **reverse proxy**, **CSRF**, **browser cache** và **response headers**.
2. Chỉ rõ vì sao HTTPS ở proxy chưa đủ để cookie tự có `Secure`.
3. Đề xuất policy cookie mới, giải thích có dùng `__Host-`, `SameSite=Lax` và không có `Domain` hay không.
4. Sửa flow login để chống fixation và tạo session ID mới sau xác thực.
5. Sửa logout để vô hiệu hóa session backend và dọn đúng cookie/path; giải thích giới hạn với JWT/SSO nếu có.
6. Viết test dùng cookie ID cũ sau logout gọi `/api/me` và phải bị từ chối.
7. Với `POST /api/invoices/{id}/approve`, nêu phép thử CSRF có/không token và kiểm tra authorization của principal với invoice.
8. Thiết kế một testcase A→logout→B cùng browser, offline và Back/Forward để phát hiện cache leak.
9. Xác định nên đặt CSP/HSTS/no-store ở response nào và rủi ro nếu áp bừa.
10. Phân biệt **alert cookie preference** với **alert session cookie** khi xác nhận sau sửa.
11. Lập kế hoạch rollout kiểm tra login/MFA/SSO và kiểm soát cookie legacy.
12. Chọn các gate CI bắt buộc để không đóng finding chỉ vì ZAP hết cảnh báo.

### 26.3. Gợi ý lời giải

| Vấn đề | Hướng sửa | Bằng chứng xác minh |
|---|---|---|
| `APPSESSID` thiếu `HttpOnly` | Đặt flag trên cookie chứa secret phiên. | `Set-Cookie` thực tế và browser không cho page JS đọc raw cookie. |
| `APPSESSID` thiếu `Secure` | Production cookie Secure=true; xử lý forwarded headers từ trusted proxy. | Browser nhận cookie Secure khi vào public HTTPS, login vẫn hoạt động. |
| Session fixation | Rotate ID khi login/nâng quyền. | Pre/post-login session ID khác nhau; ID cũ không có quyền. |
| Logout UI-only | Invalidate session store + clear cookie với đúng scope. | Reuse ID cũ bị từ chối; UI chuyển login và không còn data riêng. |
| `POST approve` có cookie auth | CSRF protection + object-level authorization. | Missing/invalid CSRF deny; valid token và quyền cho phép; mutation trái quyền không đổi DB. |
| Cache profile A | Network-only hoặc cache cô lập/dọn theo user. | B không đọc thấy dữ liệu A qua UI/offline/cache. |
| CSP/HSTS | Định nghĩa policy cho HTML/public HTTPS và rollout an toàn. | Headers có ở response phù hợp, không phá JS/subdomain. |
| ZAP không thấy alert nữa | Chỉ là một tín hiệu. | Đủ integration/browser tests, không có scan error/401 coverage gap. |

### 26.4. Phiếu nộp kết quả sửa lỗi

```yaml
# Schema báo cáo học tập, không phải file cấu hình framework.
remediation:
  finding_id: SESSION-REMEDIATION-006
  environment: staging
  build: web-demo-18
  root_causes:
    - "session cookie issued without required flags"
    - "logout did not invalidate server session"
    - "private profile cached across account switch"
  changes:
    - "secure HttpOnly host-only session cookie"
    - "session rotation and invalidation"
    - "per-user cache cleanup"
  verification:
    allowed_login: PASS
    session_cookie_flags: PASS
    session_id_rotation: PASS
    old_session_after_logout: DENIED
    csrf_negative_case: DENIED
    account_A_to_B_cache_isolation: PASS
    zap_scan_error: false
    untested: ["other identity providers not enabled in this lab"]
  owner: team-web
  next_action: "rollout review and monitoring"
```

Phiếu là ví dụ **kết quả giả định**, không phải tuyên bố công cụ đã chạy. Khi dùng trong dự án, thay các nhãn bằng dữ liệu test thực và giữ liên kết tới evidence đã ẩn bí mật.

## 27. Ngộ nhận thường gặp khi sửa session và security headers

**“Bật HTTPS là cookie tự Secure và HttpOnly.”** Sai. Cookie flags phải được phát hành đúng, đặc biệt khi TLS kết thúc ở proxy.

**“HttpOnly ngăn hoàn toàn XSS.”** Sai. Nó giảm khả năng page JS đọc raw cookie; XSS vẫn có thể gọi API và đọc nội dung có quyền.

**“SameSite=Lax là đủ để chống mọi CSRF.”** Sai. Cần CSRF policy phù hợp với session-based state-changing operations.

**“CORS chặn tất cả cross-site requests nên không cần CSRF.”** Sai. CORS hạn chế quyền script đọc response và một số request, không thay CSRF/authorization.

**“Đăng xuất chỉ cần xóa localStorage hoặc redirect tới /login.”** Sai. Phải invalidate server-side session và xử lý credential/token còn hiệu lực.

**“Xóa cookie nghĩa tất cả session đã chết.”** Sai. Server session record và JWT có thể vẫn hợp lệ nếu không revoke.

**“Dùng cookie `__Host-` là đủ mà không cần Path/Secure.”** Sai. Tiền tố có điều kiện; browser có thể từ chối cookie cấu hình sai.

**“Cookie nào thiếu HttpOnly cũng là lỗ hổng chiếm phiên.”** Sai. Phải xác định cookie có chứa credential hay chỉ là preference/CSRF token.

**“`no-store` đảm bảo browser không bao giờ hiện dữ liệu sau Back.”** Sai. UI state, BFCache, IndexedDB và Service Worker Cache Storage có vòng đời riêng.

**“HSTS includeSubDomains luôn tốt và không có rủi ro triển khai.”** Sai. Cần kiểm tra mọi subdomain và tác động tới client.

**“CSP có header là hết XSS.”** Sai. Directive có thể quá rộng; CSP chỉ là defense-in-depth và cần bảo vệ sink đúng cách.

**“SAST không còn cảnh báo thì runtime cookie đã an toàn.”** Sai. Cần kiểm tra header/behavior thực trên public origin.

**“ZAP không báo vì scanner chỉ nhận 401 nên remediation đã đạt.”** Sai. Đó là auth coverage gap, không phải positive verification.

**“Login vẫn được là đủ xác nhận bản sửa.”** Sai. Cần thử logout, session cũ, CSRF, role, expiry, SSO và cache isolation.

## 28. Checklist nghiệm thu trước khi đóng finding

| Nhóm | Câu hỏi kiểm tra |
|---|---|
| **Scope/build** | Bản build, environment và public origin có đúng release cần sửa? |
| **Cookie owner** | Cookie từ backend, BFF, proxy, IdP hay JS? |
| **Cookie purpose** | Đã phân biệt session cookie, CSRF token và preference cookie? |
| **Secure** | Cookie phiên chỉ gửi trong chính sách HTTPS mong đợi? |
| **HttpOnly** | Session secret không bị page JS đọc trực tiếp qua cookie API? |
| **SameSite** | Phù hợp auth/CSRF và luồng điều hướng SSO/third-party? |
| **Domain/Path** | Host-only khi phù hợp, không có scope quá rộng, không trùng legacy cookie? |
| **Prefix** | Nếu dùng `__Host-`, đã xác minh Secure/Path=/, không Domain? |
| **Lifetime** | Cookie, idle timeout và absolute lifetime (nếu có) nhất quán? |
| **Rotation** | Sau login/nâng quyền, session ID có đổi theo policy và ID cũ mất quyền? |
| **Logout** | Session server bị invalidate, cookie clear đúng scope, token khác xử lý theo kiến trúc? |
| **Concurrent state** | Đổi quyền, đa tab, nhiều node/Redis và race có được kiểm tra? |
| **CSRF** | Request ghi bằng cookie-auth có bảo vệ, không tắt CSRF toàn hệ thống? |
| **Authorization** | User B không đọc/sửa object của A dù có session hợp lệ? |
| **CORS** | Exact origins/credentials/preflight/cache behavior đúng policy? |
| **Proxy/TLS** | Chỉ tin forwarded headers từ proxy được quản lý, public HTTPS ổn? |
| **HSTS** | Đã kiểm tra max-age, subdomains và rollout? |
| **CSP** | Header theo response, script nonce/hash/allowed sources đúng chức năng? |
| **Headers khác** | Cache-Control, Referrer-Policy, nosniff, frame restrictions phù hợp? |
| **Browser cache** | A→logout→B không lộ data qua UI, Back, offline/Service Worker? |
| **SAST** | Semgrep/CodeQL và config review đã chạy đủ scope, rule không lỗi? |
| **DAST** | ZAP/HTTP header scan và auth context đã tới đúng protected flow? |
| **Evidence** | Đã ẩn token, PII, cookie values, HAR và log nhạy cảm? |
| **Regression** | Positive và negative controls đều đạt, bản fix đã deploy thật? |
| **Owner** | Mọi exception/untested flow có owner và hạn review không? |

## 29. Tổng kết

**Sửa quản lý phiên, cookie và cấu hình bảo mật phải xử lý cả vòng đời xác thực**, không chỉ thay một dòng header để báo cáo DAST hết cảnh báo. Bắt đầu bằng việc phân loại đúng cookie và nơi phát hành, xác minh phiên server, xác định auth/CSRF/authorization policy, sửa rotation–timeout–logout, rồi áp những thuộc tính cookie và security headers phù hợp với browser, reverse proxy và kiến trúc ứng dụng.

**Cookie `Secure`, `HttpOnly`, `SameSite`, `__Host-`, CSP, HSTS, Referrer-Policy và no-store là các lớp bảo vệ có mục đích khác nhau**. Không lớp nào tự thay thế xác minh quyền ở backend, chống XSS/CSRF hay quản lý session/token. Một response đẹp sau login không chứng minh session ID cũ đã bị revoke, và một UI trống sau logout không chứng minh cache của tài khoản trước đã được xóa.

Trong module **DEVSECOPS_SAST_DAST**, hãy dùng **Semgrep/CodeQL** để định vị chỗ phát cookie và logic phiên ở mã nguồn, **OWASP ZAP** để xem giao dịch HTTP và cảnh báo runtime, cùng **MockMvc/Playwright và integration tests** để xác minh rotation, CSRF, logout, cookie scope và account-switch cache isolation. Chỉ đóng finding khi đã có **bằng chứng từ bản build triển khai, ca positive/negative đạt, không có khoảng trống kiểm thử trọng yếu và phương án giám sát hồi quy trong CI/CD**.
