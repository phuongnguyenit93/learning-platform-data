# Cookie, phiên đăng nhập và vòng đời thông tin xác thực

## 1. Vì sao cần hiểu cookie và phiên trước khi dùng SAST/DAST?

HTTP về bản chất không tự ghi nhớ người gửi yêu cầu trước đó. Khi người dùng đăng nhập vào một ứng dụng web, hệ thống cần một cơ chế để liên kết các yêu cầu tiếp theo với **danh tính đã xác thực**, đồng thời kiểm tra người đó có quyền thực hiện từng hành động hay không. Cookie, session và token thường tham gia vào quá trình này nhưng **không phải ba tên gọi của cùng một thứ**.

Trong module `DEVSECOPS_SAST_DAST`, kiến thức nền tảng web này giúp người học chọn kỹ thuật phát hiện lỗ hổng phù hợp: **SAST** (Semgrep, CodeQL) kiểm tra mã nguồn tạo/tiêu thụ cookie, phiên và token; **DAST** (như OWASP ZAP) kiểm tra hành vi thực tế của ứng dụng đang chạy qua luồng đăng nhập, truy cập tài nguyên, làm mới phiên và đăng xuất. Hai cách tiếp cận cần được đối chiếu để xác minh phát hiện, xử lý cảnh báo sai và đưa kiểm tra có ý nghĩa vào CI/CD.

Sau bài học, bạn sẽ có khả năng:

- Giải thích sự khác biệt giữa HTTP cookie, phiên đăng nhập phía máy chủ và token xác thực.
- Hiểu các thuộc tính cookie (`Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Max-Age`) cùng giới hạn bảo vệ của từng thuộc tính.
- Mô tả vòng đời từ đăng nhập, cấp/đổi phiên, sử dụng, hết hạn, thu hồi đến đăng xuất.
- Nhận diện các rủi ro như chiếm phiên, cố định phiên, CSRF, XSS, vượt quyền và quản lý token không đúng cách.
- Lập kiểm thử SAST/DAST cho những rủi ro này và đánh giá bằng chứng trước khi kết luận.

## 2. Ba khái niệm cần tách biệt

| Khái niệm | Bản chất | Nằm ở đâu? | Vai trò |
| --- | --- | --- | --- |
| **Cookie** | Cặp tên–giá trị và các thuộc tính mà máy chủ yêu cầu trình duyệt lưu, rồi trình duyệt gửi lại theo quy tắc cookie | Trình duyệt; truyền qua header HTTP | Vận chuyển một mã nhận diện phiên hoặc một giá trị khác |
| **Session phía máy chủ** | Bản ghi trạng thái liên kết ID phiên với người dùng, thời hạn, quyền và các điều kiện hợp lệ | Bộ nhớ/cache/CSDL phía ứng dụng | Xác định phiên đang còn hiệu lực và ai đang sử dụng |
| **Token** | Chuỗi thông tin xác thực/ủy quyền được kiểm tra theo một quy ước nhất định | Cookie, header `Authorization` hoặc kênh được thiết kế khác | Chứng minh quyền truy cập khi được gửi cùng yêu cầu |

**Cookie không tự có nghĩa là đã đăng nhập.** Một cookie có thể chỉ lưu ngôn ngữ giao diện. Ngược lại, một ứng dụng dùng bearer token trong header `Authorization` có thể không dùng cookie để xác thực API. Session ID là **bí mật mang quyền truy cập** nếu chỉ cần sở hữu nó là có thể sử dụng phiên; không được xem nó như một mã hiển thị vô hại.

### 2.1. Ví dụ HTTP tối giản

Người dùng gửi thông tin đăng nhập qua HTTPS:

```http
POST /login HTTP/1.1
Host: app.example.test
Content-Type: application/json

{"username":"student01","password":"<test-password>"}
```

Sau khi xác thực thành công, máy chủ tạo phiên và trả cookie:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-sid=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
Content-Type: application/json

{"message":"login success"}
```

Ở yêu cầu tiếp theo, trình duyệt tự gắn cookie nếu URL và chính sách cookie phù hợp:

```http
GET /api/me HTTP/1.1
Host: app.example.test
Cookie: __Host-sid=<opaque-random-session-id>
```

Máy chủ tra phiên, kiểm tra hiệu lực và quyền truy cập trước khi trả dữ liệu. **Tên cookie và ID ví dụ chỉ là minh họa; không đưa mật khẩu hay ID phiên thật vào tài liệu, log, ảnh chụp hoặc báo cáo kiểm thử.**

## 3. Thuộc tính cookie và ranh giới bảo vệ

| Thuộc tính | Tác dụng chính | Điểm cần hiểu khi kiểm thử |
| --- | --- | --- |
| `Secure` | Chỉ cho gửi cookie qua kết nối an toàn, thường là HTTPS | Cần thiết với cookie xác thực; không thay thế việc bắt buộc HTTPS toàn ứng dụng |
| `HttpOnly` | Ngăn JavaScript trong trang đọc cookie qua `document.cookie` | Giảm nguy cơ đánh cắp cookie qua XSS; **không ngăn XSS gửi request bằng phiên người dùng** |
| `SameSite=Strict` | Giới hạn gửi cookie với yêu cầu từ site khác một cách nghiêm ngặt | Có thể ảnh hưởng luồng chuyển từ site ngoài vào; vẫn cần bảo vệ thao tác nhạy cảm |
| `SameSite=Lax` | Cho phép một số điều hướng cấp cao từ site khác, điển hình là GET an toàn | Phù hợp nhiều ứng dụng web; không phải lớp chống CSRF duy nhất |
| `SameSite=None` | Cho phép cookie trong ngữ cảnh cross-site khi trình duyệt hỗ trợ | **Phải có `Secure`**; chịu tác động của chính sách chặn cookie bên thứ ba của trình duyệt |
| `Domain` | Quy định phạm vi domain có thể nhận cookie | Nếu không có, cookie có phạm vi host tạo ra; đặt domain quá rộng tăng bề mặt rủi ro |
| `Path` | Quy định đường dẫn URL được gửi cookie | Giúp giới hạn gửi cookie nhưng **không phải ranh giới bảo mật đáng tin cậy** giữa các ứng dụng cùng host |
| `Max-Age` / `Expires` | Xác định thời điểm trình duyệt ngừng dùng cookie | `Max-Age` được ưu tiên khi cả hai có mặt; không thay cho hạn phiên ở máy chủ |

Trên trình duyệt hiện đại, khái niệm **origin** là bộ ba *scheme + host + port*, còn **site** thường dựa trên scheme và miền có thể đăng ký. Ví dụ `https://app.example.test` và `https://api.example.test` khác origin nhưng có thể cùng site. Vì vậy `SameSite` không đồng nghĩa với *same-origin policy*, và một subdomain bị chiếm quyền có thể trở thành nguồn tấn công đáng quan tâm.

Cookie dành cho phiên đăng nhập nên có phạm vi nhỏ nhất có thể. Tiền tố `__Host-` đặt ra yêu cầu trên trình duyệt hỗ trợ: cookie phải có `Secure`, `Path=/`, **không có `Domain`**, và được thiết lập từ nguồn an toàn. Tiền tố `__Secure-` yêu cầu cookie có `Secure` và được thiết lập từ nguồn an toàn, nhưng không áp đặt điều kiện `Domain` như `__Host-`. Tiền tố là một lớp phòng vệ bổ sung; máy chủ vẫn phải xử lý phiên đúng.

> Lưu ý: Cookie không có `Expires`/`Max-Age` thường được gọi là *session cookie* ở trình duyệt; điều đó không đảm bảo nó bị xóa ngay khi đóng cửa sổ vì trình duyệt có thể khôi phục phiên. **Hạn phiên phía máy chủ** cần được thực thi độc lập.

### 3.1. Cookie không được chứa gì?

Không lưu mật khẩu, khóa riêng, mã bí mật dùng lâu dài hay dữ liệu cá nhân nhạy cảm ở dạng rõ trong cookie. Cookie được gửi qua mỗi request phù hợp với phạm vi nên giá trị lớn cũng gây chi phí và tăng nguy cơ lộ qua log/proxy. Nếu lưu JWT trong cookie, JWT chỉ được **mã hóa nếu dùng cơ chế mã hóa riêng (JWE hoặc tương đương)**; chuỗi JWT được *ký* (JWS) thông thường vẫn có payload đọc được bằng cách giải mã Base64URL. Chữ ký chống sửa đổi, **không bảo đảm tính bí mật**.

## 4. Vòng đời phiên đăng nhập

Một thiết kế tốt xử lý toàn bộ vòng đời, chứ không chỉ đoạn mã `POST /login`.

```mermaid
sequenceDiagram
    participant U as Người dùng / Trình duyệt
    participant A as Web / API
    participant S as Kho phiên phía máy chủ
    U->>A: POST /login qua HTTPS
    A->>A: Xác minh thông tin và chính sách đăng nhập
    A->>S: Tạo session ID mới, lưu metadata và hạn phiên
    A-->>U: Set-Cookie: __Host-sid=...; Secure; HttpOnly; ...
    U->>A: GET /api/me + Cookie
    A->>S: Tra phiên, hạn, trạng thái thu hồi
    S-->>A: user_id + trạng thái hợp lệ
    A->>A: Kiểm tra quyền trên tài nguyên
    A-->>U: 200 OK hoặc 403
    U->>A: POST /logout + Cookie
    A->>S: Thu hồi phiên
    A-->>U: Set-Cookie: __Host-sid=; Max-Age=0; ...
```

### 4.1. Trước đăng nhập

- Trình duyệt có thể có cookie tùy chọn hoặc phiên ẩn danh. Nếu sau đăng nhập hệ thống dùng lại ID phiên ẩn danh mà người khác đã biết, có nguy cơ **session fixation**.
- Form đăng nhập cần kênh HTTPS; bảo vệ trước dò mật khẩu bằng giới hạn tốc độ, cơ chế phát hiện lạm dụng và MFA khi phù hợp. Tránh để lộ tài khoản tồn tại qua thông báo lỗi khác biệt quá rõ.
- Đăng nhập cũng có thể chịu **login CSRF**, ví dụ nạn nhân bị đăng nhập vào tài khoản do kẻ tấn công kiểm soát; xác minh Origin và/hoặc CSRF token là lựa chọn cần xét theo kiến trúc.

### 4.2. Đăng nhập thành công và cấp phiên

Máy chủ xác minh thông tin xác thực rồi tạo **session ID không thể dự đoán**, sinh bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG) với entropy đủ lớn, ví dụ 32 byte ngẫu nhiên. Không tạo ID từ thời gian, ID người dùng, chuỗi tăng dần hoặc `Math.random()`. Session ID là chuỗi mờ (opaque); việc phân quyền phải dựa vào thông tin phía máy chủ, không tin dữ liệu role do client tự cung cấp.

Khi chuyển từ chưa đăng nhập sang đã đăng nhập, **đổi session ID**. Cũng cần đổi hoặc thu hồi phù hợp khi nâng quyền, kích hoạt chế độ quản trị hay sau sự kiện nhạy cảm. Nếu dùng middleware phiên, ưu tiên cơ chế tái tạo phiên của framework thay vì tự thao tác cookie.

Ví dụ logic phía máy chủ dưới dạng *pseudocode* (không phải mã production):

```text
POST /login:
  validate_request_and_origin()
  user = verify_credentials(username, password)
  if user is invalid:
      rate_limit_and_reject()

  invalidate_or_rotate_existing_session()
  sid = cryptographically_secure_random_bytes(32)
  persist_session(
      id_lookup = secure_hash(sid),
      user_id = user.id,
      created_at = now(),
      idle_expires_at = now() + idle_timeout,
      absolute_expires_at = now() + absolute_timeout,
      revoked = false
  )
  respond_with_cookie(
      name = "__Host-sid", value = encode(sid),
      secure = true, http_only = true,
      same_site = "Lax", path = "/"
  )
```

Đây là cấu trúc khái niệm. Hệ thống thực tế còn cần đảm bảo chống CSRF, session store an toàn, xử lý tranh chấp khi đổi phiên, giới hạn số phiên đồng thời nếu chính sách yêu cầu, quản lý cookie trên nhiều domain và cơ chế giám sát bảo mật. Dùng thư viện phiên đã được duy trì thay vì tự xây toàn bộ cơ chế xác thực.

### 4.3. Trong khi sử dụng phiên

Với **mỗi** request cần xác thực, máy chủ kiểm tra: ID phiên hợp lệ, chưa hết hạn, chưa bị thu hồi, người dùng còn hoạt động, có quyền truy cập đúng hành động và đúng **đối tượng dữ liệu**. Chỉ có `session.user_id` chưa đủ để cho phép người dùng A đọc thông tin người dùng B.

Có hai loại hạn thường dùng:

| Hạn phiên | Cách tính | Ý nghĩa |
| --- | --- | --- |
| **Idle timeout** | Phiên hết hạn sau một khoảng không hoạt động; có thể gia hạn khi có hoạt động hợp lệ | Giới hạn cơ hội sử dụng phiên bị bỏ quên |
| **Absolute timeout** | Phiên buộc hết hạn sau một khoảng từ khi cấp, dù có hoạt động liên tục | Tránh một phiên tồn tại vô hạn nhờ cơ chế gia hạn |

Thiết lập thời gian tùy độ nhạy nghiệp vụ; thao tác như đổi mật khẩu, thay MFA hoặc xuất dữ liệu nhạy cảm có thể yêu cầu **xác thực lại** dù phiên hiện tại chưa hết hạn. Chỉ thay `Max-Age` của cookie mà không kiểm tra hạn ở session store là chưa đủ.

### 4.4. Đăng xuất, thu hồi và khôi phục tài khoản

Đăng xuất đúng phải **thu hồi phiên ở máy chủ** và trả cookie hết hạn với cùng tên, phạm vi `Path`/`Domain` phù hợp để trình duyệt xóa bản tương ứng. Xóa cookie trên trình duyệt mà không thu hồi phía máy chủ có thể khiến ID đã bị sao chép vẫn dùng lại được.

Các sự kiện như đổi mật khẩu, đặt lại mật khẩu, mất thiết bị, nghi ngờ phiên bị chiếm hoặc thay đổi vai trò cần chính sách thu hồi phiên rõ ràng. Link đặt lại mật khẩu phải có token độc lập, ngẫu nhiên, thời hạn ngắn, dùng một lần, chỉ dành cho đúng mục đích; không đồng nhất reset token với session cookie.

## 5. Session phía máy chủ và cơ chế token

| Thiết kế | Dữ liệu gửi ở mỗi request | Ưu điểm | Điểm cần bảo vệ |
| --- | --- | --- | --- |
| **Session ID trong cookie + session store** | ID phiên mờ | Có thể thu hồi từng phiên trực tiếp; metadata lưu phía máy chủ | Cookie, session store, hạn phiên, CSRF nếu dùng cookie tự động |
| **Access token dạng bearer trong header** | `Authorization: Bearer <token>` | Phổ biến ở API/mobile; không tự động được browser gắn như cookie | Mọi ai có token đều có thể sử dụng; lưu trữ và truyền token an toàn |
| **Access token/JWT trong cookie** | Cookie chứa token | Có thể dùng `HttpOnly` để hạn chế JS đọc | CSRF, vòng đời token, cookie scope, thu hồi và hạn token |
| **Access token ngắn hạn + refresh token** | Hai token với vai trò khác nhau | Hạn chế thời gian sử dụng access token | Refresh token có giá trị cao; cần lưu giữ, xoay vòng và phát hiện tái sử dụng phù hợp |

**JWT không tự an toàn hơn hoặc kém an toàn hơn session ID.** Sự an toàn phụ thuộc vào thuật toán và khóa được xác minh, đối tượng nhận (`aud`), bên phát hành (`iss`), hạn (`exp`), nơi lưu, cách thu hồi và cách ủy quyền. JWT đã phát hành thường khó thu hồi tức thì nếu hệ thống chỉ xác minh chữ ký và thời hạn mà không có trạng thái/khóa thu hồi phù hợp.

Với các ứng dụng dùng OAuth 2.0/OIDC, cần phân biệt **ID token** (thông tin xác thực danh tính tại client phù hợp) và **access token** (trình cho API/resource server theo audience/quyền). Không dùng ID token tùy tiện như access token. Authorization Code Flow với PKCE là cơ chế thường được khuyến nghị cho ứng dụng công khai; việc cài đặt nên dựa trên thư viện và cấu hình chuẩn thay vì tự tạo giao thức.

Với refresh token, chiến lược phổ biến là xoay vòng và phát hiện token cũ bị dùng lại khi kiến trúc hỗ trợ; khi bị nghi ngờ rò rỉ, thu hồi chuỗi token liên quan và yêu cầu xác thực lại. Không ghi giá trị access/refresh token vào log, mã nguồn, báo cáo ZAP hay artifact CI.

## 6. Các kiểu tấn công và kiểm soát trọng tâm

### 6.1. Session fixation: cố định ID phiên trước đăng nhập

**Điều kiện:** kẻ tấn công khiến nạn nhân sử dụng một session ID mà kẻ đó biết; sau khi nạn nhân đăng nhập, máy chủ nâng quyền trên chính ID đó. **Phòng vệ:** tạo phiên mới/đổi session ID khi đăng nhập và khi chuyển mức quyền; không chấp nhận ID phiên từ URL hay nguồn không đáng tin.

**Bằng chứng kiểm thử:** với tài khoản thử nghiệm, so sánh ID trước và sau đăng nhập; kiểm tra ID cũ có còn quyền truy cập sau khi đã chuyển trạng thái không. Giá trị mới khác chưa đủ nếu ID cũ vẫn hoạt động với quyền đã nâng.

### 6.2. Session hijacking: chiếm quyền sử dụng phiên

ID phiên bị lộ qua HTTP không bảo mật, XSS, log, URL, mã độc máy khách hoặc sai cấu hình cookie có thể bị dùng lại. **Phòng vệ:** HTTPS, `Secure`, `HttpOnly`, phạm vi cookie hẹp, hạn phiên và thu hồi, bảo vệ log, phòng XSS và giám sát phiên bất thường. Việc khóa phiên theo địa chỉ IP tuyệt đối có thể gây lỗi với mạng di động/proxy và không nên coi là biện pháp duy nhất.

**Bằng chứng kiểm thử:** chỉ trên staging với tài khoản/tệp thử nghiệm, kiểm tra request chứa phiên đã bị thu hồi hoặc hết hạn nhận `401`/điều hướng yêu cầu đăng nhập; không sử dụng cookie thật của người khác.

### 6.3. CSRF: yêu cầu thay đổi trạng thái được gửi ngoài ý muốn

Khi xác thực dựa vào cookie do trình duyệt tự động đính kèm, trang độc hại có thể tìm cách khiến trình duyệt của nạn nhân gửi yêu cầu thay đổi trạng thái. Ví dụ: một form có thể gửi yêu cầu `POST` tới endpoint thay email nếu máy chủ không kiểm tra tính hợp lệ của yêu cầu.

**Biện pháp phòng vệ** kết hợp: CSRF token do máy chủ xác minh đúng cách (synchronizer token hoặc double-submit có ký/ràng buộc với phiên), kiểm tra `Origin`/`Referer` thích hợp, `SameSite` và cấm thay đổi trạng thái qua `GET`. Với API, xác định rõ việc xác thực có tự động được trình duyệt gửi hay không; kiểm soát CORS không phải là cơ chế chống CSRF toàn diện.

Ví dụ hành động hợp lệ:

```http
POST /api/profile/email HTTP/1.1
Host: app.example.test
Cookie: __Host-sid=<session-id>
Origin: https://app.example.test
X-CSRF-Token: <session-bound-csrf-token>
Content-Type: application/json

{"email":"student@example.test"}
```

Khi thiếu hoặc sai token CSRF, hành động cần bị từ chối theo hợp đồng ứng dụng, và dữ liệu không thay đổi. `SameSite=Lax` giảm một số tình huống cross-site nhưng không thay thế kiểm soát ở server; ví dụ nguy cơ từ các subdomain cùng site vẫn cần đánh giá.

### 6.4. XSS và sự khác biệt của `HttpOnly`

`HttpOnly` ngăn JavaScript trực tiếp đọc giá trị cookie phiên, nhưng JavaScript độc hại chạy **trên origin ứng dụng** vẫn có thể phát request được xác thực thay mặt nạn nhân. Do đó cần kiểm soát XSS bằng output encoding theo ngữ cảnh, framework template/DOM API an toàn, kiểm tra dữ liệu khi cần, CSP như lớp phòng vệ bổ sung và rà soát các DOM sink nguy hiểm.

Token lưu trong `localStorage`/bộ nhớ client có mô hình rủi ro khác cookie: script có quyền chạy trên origin có thể truy cập token trong `localStorage`, trong khi `HttpOnly` bảo vệ việc đọc trực tiếp cookie. Việc chọn nơi lưu phụ thuộc kiến trúc, nhưng **không** được bỏ qua XSS, CSRF và quản lý vòng đời.

### 6.5. Lỗi ủy quyền trong phiên còn hiệu lực

Ứng dụng có thể xác thực đúng mà vẫn cho phép người dùng A truy cập `/api/students/B/results`. Đây là lỗi **ủy quyền ở cấp đối tượng (BOLA/IDOR)** chứ không phải lỗi cookie. Mỗi endpoint phải kiểm tra quan hệ giữa danh tính/role/tenant trong phiên và đối tượng được yêu cầu; không chỉ kiểm tra “đã đăng nhập”.

### 6.6. Cookie quá rộng và rò rỉ thông tin xác thực

Đặt `Domain=.example.test` khi chỉ ứng dụng `app.example.test` cần cookie có thể làm tăng số host được nhận cookie. `Path` không cô lập an toàn những ứng dụng cùng host. Dữ liệu bí mật trong URL query có thể xuất hiện ở lịch sử, log hoặc hệ thống giám sát. `Set-Cookie` cũng có thể bị lộ qua bản chụp HTTP response và báo cáo quét nếu không che dữ liệu.

## 7. Bài thực hành: kiểm thử phiên của một nền tảng học tập

Giả sử ứng dụng staging `https://app.example.test` có các endpoint sau:

| Endpoint | Hành động | Yêu cầu bảo mật |
| --- | --- | --- |
| `POST /login` | Đăng nhập | Giới hạn lạm dụng, cấp phiên mới, cookie an toàn |
| `GET /api/me` | Lấy thông tin người dùng hiện tại | Chỉ trả dữ liệu khi phiên còn hiệu lực |
| `GET /api/students/{id}/results` | Xem điểm | Ủy quyền theo học viên/giảng viên và bản ghi |
| `POST /api/profile/email` | Đổi email | Xác thực, chống CSRF phù hợp, xác minh thay đổi nhạy cảm |
| `POST /logout` | Đăng xuất | Thu hồi phiên server và xóa cookie |

**Giả định an toàn:** đây là ứng dụng và tài khoản thử nghiệm được nhóm sở hữu/cấp quyền trên staging, có hai học viên `studentA` và `studentB`, một tài khoản giảng viên, dữ liệu mẫu và không ảnh hưởng người dùng thật. Mục tiêu là xác minh kiểm soát, không khai thác hệ thống ngoài phạm vi.

### 7.1. Thiết lập bộ kiểm thử hành vi

1. Đăng nhập `studentA` và quan sát header `Set-Cookie`. Ghi **tên và thuộc tính** cookie; che mọi giá trị ID phiên khi lưu bằng chứng.
2. Gọi `GET /api/me` khi chưa đăng nhập, khi phiên hợp lệ, khi phiên hết hạn/đã thu hồi; xác minh phản hồi và việc không lộ dữ liệu.
3. Đăng nhập từ trạng thái ẩn danh, xác minh ID phiên được thay đổi và ID cũ không được nâng quyền.
4. Gọi `GET /api/students/{id}/results` bằng `studentA` với ID của A và B; xác minh quyền theo từng đối tượng. Kiểm thử tương tự với vai trò giảng viên đúng phạm vi lớp học.
5. Gửi yêu cầu đổi email với CSRF token hợp lệ, thiếu và sai; so sánh phản hồi **và trạng thái dữ liệu thực**. Các trường hợp không hợp lệ không được tạo thay đổi.
6. Đăng xuất, dùng lại ID đã được cấp trước đó trong một request kiểm thử do nhóm kiểm soát; xác minh máy chủ từ chối ID cũ. Lặp lại với trường hợp đổi mật khẩu/reset tài khoản nếu có chính sách thu hồi.

**Không kiểm thử bằng phiên thật lấy từ tài khoản người khác.** Nếu cần chứng minh cơ chế thu hồi, dùng phiên được tạo cho tài khoản thử nghiệm thuộc quyền nhóm; lưu bằng chứng đã xóa giá trị nhạy cảm.

### 7.2. Ma trận kết quả kỳ vọng

| Trường hợp | Kết quả kỳ vọng | Lưu ý khi đánh giá |
| --- | --- | --- |
| Không có cookie phiên → `GET /api/me` | `401` hoặc redirect tới đăng nhập theo hợp đồng ứng dụng | Không mặc định mọi API phải dùng đúng một mã trạng thái |
| Cookie phiên hợp lệ → `GET /api/me` | Trả dữ liệu đúng tài khoản | Không lộ metadata/token không cần thiết |
| Cookie phiên đã hết hạn/thu hồi | Không còn quyền truy cập | Kiểm tra cả state server, không chỉ cookie trình duyệt |
| Đăng nhập sau phiên ẩn danh | ID được tái tạo; ID cũ không có quyền đã nâng | Cần so sánh trạng thái trước và sau |
| `studentA` đọc điểm của `studentB` | Bị từ chối, thường `403`/`404` | Không dùng `200` với dữ liệu B hoặc lộ thông tin riêng tư |
| `POST` nhạy cảm thiếu/sai CSRF token | Không thực hiện thay đổi nếu thiết kế dùng CSRF token | Cần đánh giá cơ chế CSRF tương đương trong kiến trúc thực tế |
| Logout rồi thử lại phiên cũ | Phiên không còn hiệu lực | Thử response thực tế; không chỉ kiểm tra `Max-Age=0` |

## 8. Phân biệt khả năng phát hiện của SAST, DAST và test nghiệp vụ

| Rủi ro | SAST: Semgrep/CodeQL | DAST: ZAP hoặc kiểm thử HTTP | Kết luận cần xác minh |
| --- | --- | --- | --- |
| Thiếu `Secure`/`HttpOnly`/`SameSite` | Tìm chỗ cấu hình cookie thiếu/tắt thuộc tính; phân tích nhánh logic | Quan sát `Set-Cookie` ở response đang chạy | Cookie nào là cookie xác thực? Thuộc tính có bị proxy/môi trường thay đổi? |
| Session ID yếu/dễ dự đoán | Tìm nguồn sinh ID không an toàn, gọi random không phù hợp | Quan sát mẫu ID thử nghiệm; DAST thường không đủ để chứng minh entropy | Kiểm tra thư viện/cấu hình và nguồn ngẫu nhiên thật |
| Session fixation | Rà logic giữ/tái tạo phiên sau login hoặc nâng quyền | So sánh ID trước/sau đăng nhập và quyền dùng ID cũ | Kiểm tra cả trạng thái server, không suy ra chỉ từ tên cookie |
| CSRF | Tìm route thay đổi trạng thái thiếu middleware/kiểm tra token hoặc Origin | Dùng yêu cầu thiếu/sai token/Origin với tài khoản thử nghiệm | Hành động có thực sự xảy ra không? Có biện pháp tương đương? |
| XSS gây thao tác trong phiên | Phân tích luồng dữ liệu không tin cậy đến HTML/DOM sink | Kiểm tra điểm phản chiếu/lưu trữ trong phạm vi được duyệt | `HttpOnly` không chứng minh không có XSS |
| IDOR/BOLA | Rà middleware, policy và đường đi truy cập bản ghi | Thử phân quyền giữa A/B bằng kịch bản API | Test theo role/tenant thường quan trọng hơn quét tự động đơn thuần |
| Logout không thu hồi | Tìm handler chỉ xóa cookie mà không xóa/đánh dấu vô hiệu phiên | Đăng xuất rồi thử lại phiên cũ trong test | Phải quan sát server từ chối, không dừng ở HTTP response logout |
| Token lộ trong log, URL hoặc mã | Theo dõi dữ liệu nhạy cảm tới log, hard-coded token; bổ sung secret scanning | Quan sát phản hồi/redirect/cấu hình công khai | Gỡ/redact giá trị thật khỏi artifact và xử lý theo chính sách secret |

**Giới hạn quan trọng:** SAST có thể cảnh báo một nhánh mã không được chạy ở bản triển khai; DAST chỉ thấy hành vi khi đã vào đúng endpoint, trạng thái và role. ZAP spider không tự động hiểu toàn bộ luồng đăng nhập đa bước, mã OTP, chức năng WebSocket hoặc tất cả API sau xác thực. Kiểm tra quyền đối tượng thường cần test có dữ liệu và vai trò cụ thể.

### 8.1. Đọc bằng chứng, đừng chỉ đọc mức độ nghiêm trọng

Khi Semgrep hoặc CodeQL chỉ ra `httpOnly: false`, cần mở rộng ngữ cảnh: cookie đó có dùng để xác thực không, giá trị nhạy cảm hay chỉ lưu tùy chọn giao diện? Khi ZAP báo thiếu `Secure`, cần xem response/host/scheme thực tế và nguyên nhân từ cấu hình reverse proxy; không tự động coi mọi cookie như nhau.

Một báo cáo phát hiện có thể theo mẫu:

```yaml
finding_id: AUTH-COOKIE-01
asset: learning-api-staging
endpoint: POST /login
cookie_name: __Host-sid
category: missing-cookie-attribute
evidence:
  source: "DAST response header (redacted)"
  observed: "Set-Cookie thiếu HttpOnly"
expected: "Cookie xác thực có Secure, HttpOnly và SameSite phù hợp"
validation:
  status: confirmed
  checked_by: security-reviewer
  environment: staging
  session_value_saved: false
remediation: "Thêm HttpOnly vào cấu hình phát hành cookie"
retest: pending
```

Không được lưu giá trị token/phiên nguyên bản trong báo cáo. Với cảnh báo sai, ghi nguyên nhân có bằng chứng (ví dụ cookie chỉ chứa ngôn ngữ hoặc biện pháp tương đương đã được xác minh), phiên bản được kiểm tra và người duyệt; tránh đánh dấu *false positive* chỉ vì ứng dụng “vẫn chạy được”.

## 9. Tích hợp kiểm tra cookie và phiên vào CI/CD

Mỗi giai đoạn có phạm vi và tín hiệu riêng:

| Giai đoạn | Kiểm tra | Cần chuẩn bị | Tiêu chí đánh giá |
| --- | --- | --- | --- |
| Pull request | Semgrep/CodeQL trên cấu hình cookie, middleware xác thực, quản lý session, truy cập dữ liệu và sink nguy hiểm | Rule phù hợp framework/ngôn ngữ, repo/commit cụ thể | Không có thay đổi tạo ra lỗi xác thực/phiên được xác minh ở mức chặn |
| Unit/integration test | Phiên đổi sau login, timeout, logout thu hồi, CSRF, phân quyền từng đối tượng | Session store thử nghiệm, đồng hồ giả lập, nhiều role/tài khoản mẫu | Test khẳng định trạng thái server và nghiệp vụ đúng |
| Sau deploy staging | ZAP baseline/DAST theo scope, quan sát cookie và header, kiểm tra route được xác thực | HTTPS staging, tài khoản mẫu, cấu hình context/đăng nhập, giới hạn scan | Những route mục tiêu thực sự được truy cập; phát hiện có bằng chứng |
| Kiểm thử trước phát hành | API test theo vai trò, kiểm tra refresh/revoke/replay trong luồng được phép | Kịch bản đa phiên, dữ liệu mẫu, quyền kiểm thử | Trường hợp hết hạn, đổi quyền, đăng xuất được phủ và truy vết |
| Sau sửa lỗi | Quét lại SAST/DAST và chạy regression test | Cùng kịch bản trước/sau sửa; báo cáo đã khử nhạy cảm | Kiểm soát được xác minh, không phát sinh lỗi liên quan |

Ví dụ SAST thực hiện trên kho mã thuộc phạm vi:

```bash
semgrep scan --config auto --json --output semgrep-auth-results.json
```

`--config auto` chỉ cung cấp tập rule có sẵn; **không bảo đảm nhận diện đầy đủ lỗi session và ủy quyền nghiệp vụ**. Với CodeQL, cần cấu hình phân tích đúng ngôn ngữ, nhánh và bước build thực tế. Những tình huống quan trọng như “logout có thu hồi session store không?” thường cần thêm test chuyên biệt.

Với ZAP, cấu hình context theo đúng origin/host được phê duyệt, kiểm tra cách duy trì phiên, thao tác đăng nhập/đăng xuất, CSRF token và tài khoản theo role. Chạy **baseline/thụ động** ở các thời điểm phù hợp, chỉ cho phép active scan với môi trường, thời gian và dữ liệu thử nghiệm đã được chấp thuận. Active scan có thể gửi yêu cầu thay đổi trạng thái nên cần giới hạn đích và lưu lượng. Sau quét, kiểm tra session có còn hợp lệ và crawler đã vào được các trang bảo vệ hay chưa; một lượt quét chỉ thấy trang login không chứng minh được an toàn sau đăng nhập.

### 9.1. Những điều nên kiểm tra bằng test tự động ổn định

- Đối với cookie xác thực, test phản hồi đăng nhập luôn thiết lập `Secure`, `HttpOnly`, `SameSite` đúng chính sách, cùng `Path`/`Domain` mong đợi.
- Sau login hoặc đổi đặc quyền, session ID được tạo mới; phiên trước đó không giữ quyền cao hơn.
- Session store từ chối phiên hết hạn, thu hồi hoặc của tài khoản bị vô hiệu hóa.
- Endpoint thay đổi trạng thái từ chối yêu cầu thiếu kiểm soát CSRF theo thiết kế.
- Tài khoản A không xem/sửa được bản ghi riêng của B; kiểm tra các role nhạy cảm.
- Logout và các sự kiện thu hồi khác vô hiệu hóa phiên/token phù hợp, kể cả khi client còn giữ chuỗi cũ.

Trong quality gate, gắn kết quả với **commit, release, môi trường và kịch bản**. Không nên lấy chỉ số “0 alert” làm thước đo duy nhất nếu ZAP chưa đăng nhập được hoặc rule SAST không bao phủ framework đang dùng. Những cảnh báo đã có triage nên đi kèm lý do, thời hạn xem xét lại và bản ghi re-test.

## 10. Bài tập tự thực hành

**Tình huống:** sau khi học viên đăng xuất, ứng dụng xóa cookie `sid` khỏi trình duyệt nhưng session store vẫn giữ bản ghi trong 60 phút. Trong staging, nhóm dùng lại giá trị `sid` được tạo từ **tài khoản kiểm thử của chính nhóm** và endpoint `/api/me` vẫn trả `200`.

Hãy trả lời:

1. Có thể kết luận logout đã thu hồi phiên ở server chưa? **Chưa; bằng chứng cho thấy ID cũ còn hiệu lực.**
2. SAST nên tập trung vào đâu? **Handler logout, middleware session và thao tác xóa/thu hồi session store.**
3. DAST hoặc API regression test nên xác minh điều gì? **Sau logout, mọi request dùng ID cũ bị từ chối và dữ liệu không được trả về.**
4. Nếu chỉ thay `Max-Age=0` thì đã xử lý được nguyên nhân chưa? **Chưa, vì một bản sao ID phiên vẫn có thể được gửi lại nếu server chưa thu hồi.**
5. Báo cáo cần chứa gì? **Môi trường và phiên bản, bước tái hiện bằng tài khoản thử nghiệm, phản hồi trước/sau đã che token, tác động, nơi sửa và kết quả test lại.**

### Checklist trước khi đánh giá phiên đăng nhập

- [ ] Xác định kiểu xác thực (server session, bearer access token, JWT/refresh token, OAuth/OIDC...) và ai cấp/thu hồi thông tin xác thực.
- [ ] Phân biệt cookie chức năng với cookie chứa bí mật xác thực; kiểm tra thuộc tính từng cookie.
- [ ] Xác minh HTTPS và phạm vi cookie phù hợp; không lưu secret ở log, URL hoặc artifact.
- [ ] Kiểm tra việc tạo/đổi session ID tại đăng nhập và chuyển quyền.
- [ ] Kiểm tra xác thực **và** ủy quyền theo đối tượng với nhiều tài khoản thử nghiệm.
- [ ] Có cơ chế chống CSRF cho thao tác nhạy cảm khi xác thực dùng cookie tự gửi.
- [ ] Có idle timeout, absolute timeout và chính sách thu hồi khi logout/đổi mật khẩu/sự kiện rủi ro.
- [ ] Kết quả SAST được đối chiếu nhánh mã thực tế; kết quả DAST được đối chiếu endpoint và role đã đi qua.
- [ ] Mỗi cảnh báo có bằng chứng đã khử nhạy cảm, kết luận triage và kế hoạch kiểm tra lại.
- [ ] CI/CD có kiểm tra hồi quy các hành vi quan trọng; các luồng chưa được kiểm thử được ghi rõ.

**Ghi nhớ:** Cookie là một cơ chế vận chuyển trạng thái của trình duyệt; session/token quyết định cách hệ thống nhận diện yêu cầu; và phân quyền quyết định yêu cầu đó được phép làm gì. Bảo mật chỉ hoàn chỉnh khi **cả cấu hình cookie, vòng đời thông tin xác thực và kiểm tra quyền trên từng tài nguyên** đều được thực thi và xác minh. SAST giúp nhìn vào mã nguồn; DAST giúp quan sát ứng dụng chạy; test nghiệp vụ kiểm tra những ranh giới quyền mà công cụ quét tự động khó hiểu hết.
