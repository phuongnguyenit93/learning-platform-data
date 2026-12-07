# Session fixation, tái sử dụng phiên và hủy phiên

## Mục tiêu bài học

Khi một người dùng đăng nhập thành công, ứng dụng thường tạo hoặc nâng cấp **phiên xác thực (authenticated session)**. Từ đó, trình duyệt gửi kèm cookie phiên trong các yêu cầu tiếp theo. Nếu ứng dụng không thay đổi định danh phiên khi chuyển từ trạng thái chưa đăng nhập sang đã đăng nhập, một **session fixation** có thể làm một định danh đã biết trước đó trở thành định danh có quyền. Nếu phiên không được hủy thực sự khi đăng xuất, yêu cầu cũ có thể tiếp tục được chấp nhận. Trong các hệ thống SPA, SSO, load balancer và API dùng token, việc kiểm chứng càng dễ sai nếu chỉ nhìn giao diện hoặc một lần phản hồi HTTP.

Bài học thuộc chương **Bảo mật trình duyệt**, module **DEVSECOPS_SAST_DAST**. Theo định hướng module, **SAST** dùng những công cụ như **Semgrep** và **CodeQL** để xem mã/cấu hình, còn **DAST** với **ZAP** quan sát hành vi ứng dụng đang chạy. Hai cách bổ trợ nhau để phát hiện vấn đề xác thực và phiên, xác minh cảnh báo sai, ghi nhận phần chưa được kiểm thử và đưa regression tests vào CI/CD.

Sau bài học, bạn có thể:

1. Giải thích **session fixation**, **chiếm quyền phiên**, **tái sử dụng phiên hợp lệ**, **session replay** và **không hủy phiên sau logout** mà không đánh đồng chúng.
2. Mô tả vòng đời **anonymous → authenticated → elevated privilege → logout/expiry**, những nơi phải thay đổi định danh hoặc thu hồi quyền.
3. Phân tích cookie phiên, thuộc tính `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` và trạng thái trong trình duyệt.
4. Xây ma trận kiểm thử **trước/sau đăng nhập, sau nâng quyền, sau đăng xuất, hết hạn, nhiều tab và nhiều thiết bị** trên tài khoản test được cấp phép.
5. Đọc ví dụ Java/Spring Security, kiểm chứng bằng browser/ZAP có giới hạn, bổ sung unit/integration tests và xác định giới hạn của Semgrep/CodeQL.
6. Đánh giá khác biệt giữa **server-side session**, **JWT access token**, **refresh token** và **SSO logout**; xây quality gate CI/CD có bằng chứng.

> **Phạm vi an toàn:** Chỉ thực hành trên staging hoặc môi trường được cho phép, với các tài khoản/phiên do nhóm kiểm thử sở hữu. Không sử dụng cookie, token, URL phiên hoặc danh tính của người khác; không thử ép trình duyệt của người dùng thật chấp nhận phiên đã biết. Các giá trị và HTTP messages trong bài là **giả lập và đã che thông tin bí mật**.

## 1. “Phiên” là gì trong ứng dụng web?

**Phiên (session)** biểu diễn một trạng thái liên tục giữa nhiều yêu cầu HTTP. Với mô hình truyền thống, trình duyệt giữ một **session identifier** dưới dạng cookie; phía server lưu thông tin tương ứng như user ID đã xác thực, vai trò, thời điểm hoạt động và trạng thái an ninh.

Ví dụ luồng bình thường:

~~~mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant S as Web app / Security middleware
    participant D as Session store
    B->>S: GET /login
    S->>D: Có thể tạo anonymous session
    S-->>B: Trang đăng nhập (+ cookie phiên nếu cần)
    B->>S: POST /login với credential test và CSRF hợp lệ
    S->>S: Kiểm tra thông tin đăng nhập
    S->>D: Thay session ID / thiết lập authenticated state
    S-->>B: Set-Cookie session ID sau xác thực
    B->>S: GET /account (cookie phiên)
    S->>D: Resolve session và quyền của người dùng
    S-->>B: Dữ liệu thuộc quyền
~~~

Không phải tất cả ứng dụng đều tạo anonymous session, sử dụng cookie hay lưu session ở bộ nhớ server. Có ứng dụng dùng bearer token/JWT, reverse proxy session hoặc identity provider (IdP). Khi kiểm chứng cần **xác định kiến trúc đang dùng**, không tự áp giả định.

### 1.1. Session ID, cookie và dữ liệu phiên không phải một thứ

| Thành phần | Ý nghĩa | Vị trí thường gặp |
| --- | --- | --- |
| **Session identifier** | Giá trị có tính bí mật, dùng để tra trạng thái phiên | Cookie như `JSESSIONID` hoặc cookie app |
| **Session record** | Thông tin xác thực, quyền và metadata của phiên | Server memory, Redis, database, managed session service |
| **Cookie** | Cơ chế trình duyệt lưu và tự gửi các giá trị trong phạm vi host/path/policy | Browser cookie jar |
| **Access token** | Credential cho API theo contract OAuth/bearer/JWT | Memory hoặc kênh lưu khác được thiết kế; không mặc nhiên là session cookie |
| **Refresh token** | Credential được dùng để lấy access token mới, có vòng đời riêng | Bên client/server được thiết kế để bảo vệ và thu hồi |
| **CSRF token** | Chống các thao tác giả mạo dựa trên credential tự động gửi | Form/header/cookie chuyên dụng; khác session ID |

**Session ID chính là một credential bí mật** trong nhiều kiến trúc. Một ID được sinh ngẫu nhiên dài không có ích nếu bị lộ hoặc vẫn được chấp nhận ngoài thời hạn và quyền được phép.

### 1.2. Điều gì là “tái sử dụng phiên” bình thường?

Trình duyệt dùng **cùng một cookie phiên trong nhiều yêu cầu** khi đã đăng nhập thường là **đúng thiết kế**. Tình huống nguy hiểm không phải “cookie xuất hiện hai lần”, mà là:

- Một ID đã tồn tại trước khi user đăng nhập vẫn tiếp tục đại diện cho phiên **có quyền** mà không đổi định danh theo chính sách chống fixation.
- Credential phiên bị biết bởi người không được phép và có thể **truy cập như user khác**.
- Cookie/token bị thu hồi hoặc hết hạn vẫn dùng được để truy cập tài nguyên cần xác thực.
- Một session được nâng quyền nhưng ID và trạng thái an ninh không được quản lý đúng.
- Server không hủy quyền phiên dù UI đã hiển thị “Đăng xuất thành công”.

Do đó cần **định nghĩa trạng thái kỳ vọng** trước khi gắn nhãn lỗi.

## 2. Session fixation: khi định danh có trước đăng nhập trở thành định danh có quyền

### 2.1. Cơ chế ở mức khái niệm

**Session fixation** xảy ra khi hệ thống cho phép một định danh phiên được biết/ấn định **trước khi nạn nhân xác thực** tiếp tục dùng cho trạng thái **đã đăng nhập**. Đối tượng biết định danh đó có thể có cơ hội sử dụng phiên đã nâng cấp nếu các điều kiện khác cho phép.

Mô hình khái niệm:

~~~mermaid
flowchart TD
    A["Trạng thái chưa xác thực, session ID S0"] --> B["Người dùng đăng nhập hợp lệ"]
    B --> C{"Ứng dụng có thay session ID?"}
    C -->|Có: S0 sang S1| D["S1 là session có quyền; S0 không cấp quyền đã login"]
    C -->|Không: vẫn S0| E["S0 có thể trở thành session có quyền"]
    E --> F["Rủi ro fixation nếu S0 bị biết/kiểm soát trước login"]
    D --> G["Kiểm tra trạng thái, invalidation và quyền sau chuyển đổi"]
~~~

Đây là **sơ đồ phân tích rủi ro**, không phải hướng dẫn làm cho trình duyệt người khác nhận một ID. Trong môi trường thử có phép, chỉ so sánh trạng thái và định danh của **chính phiên test**.

### 2.2. Điều kiện để đánh giá đúng

Không chỉ tìm một cookie có trước login. Hãy xác minh:

1. Ứng dụng có phát **session ID trước login** không?
2. Có **đổi định danh** khi xác thực thành công, nếu framework dùng server-side session có rủi ro fixation?
3. Nếu có đổi, ID cũ có còn mang quyền **đã xác thực** hay chỉ còn là anonymous/invalid?
4. Nếu không đổi, có **kiểm soát bù độc lập đã được chứng minh** phù hợp với kiến trúc không?
5. Có con đường nào giúp một chủ thể khác biết/đặt ID trước auth không? Không cần thực hiện thử nghiệm nguy hiểm để bắt đầu review.
6. Trong SSO hoặc custom filter, ai là tầng **tạo authentication** và ai chịu trách nhiệm rotation?

Trong thiết kế cookie session điển hình, **thay session ID sau đăng nhập** là biện pháp chuẩn. Việc chỉ đặt `Secure`, `HttpOnly` hoặc dùng UUID dài **không thay cho rotation** tại ranh giới xác thực.

### 2.3. Phân biệt fixation, hijacking và replay

| Tình huống | Cơ chế chính | Kiểm tra ưu tiên |
| --- | --- | --- |
| **Session fixation** | ID đã biết/định trước, sau login vẫn đại diện phiên có quyền | Rotation ở auth boundary; ID cũ không thừa hưởng quyền |
| **Session hijacking** | Credential phiên hợp lệ bị chiếm/lộ trong thời gian hoạt động | Bảo vệ vận chuyển/lưu trữ, phát hiện lạm dụng, khả năng thu hồi |
| **Session replay** | Một credential hoặc message cũ được gửi lại | Vòng đời credential, revocation, nonce khi hợp đồng yêu cầu, trạng thái server |
| **Session not invalidated** | Logout/timeout/revoke không hủy quyền ở server | Session store, logout workflow và yêu cầu sau logout |
| **Concurrent sessions** | Nhiều phiên riêng cùng thuộc một user | Chính sách số thiết bị/phiên và thu hồi phiên cụ thể |
| **Session renewal** | ID được thay để giảm cửa sổ rủi ro theo policy | Độ ổn định ứng dụng, ID cũ, timestamp, quyền hiện tại |

**Một session ID được dùng trong nhiều request của chính user không tự là “replay vulnerability”.** Nhiều hệ thống intentionally cho phép cùng phiên hoạt động qua nhiều tab. Cần xét chính sách và ranh giới quyền.

## 3. Vòng đời phiên và các mốc phải cân nhắc thay đổi định danh

### 3.1. Các trạng thái điển hình

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous: Mở ứng dụng
    Anonymous --> Authenticated: Login thành công + rotate/bind ID
    Anonymous --> Anonymous: Login thất bại, không cấp quyền
    Authenticated --> Elevated: Step-up MFA / nâng quyền
    Elevated --> Authenticated: Hạ quyền theo policy
    Authenticated --> LoggedOut: Logout server-side
    Elevated --> LoggedOut: Logout server-side
    Authenticated --> Expired: Idle/absolute timeout
    Elevated --> Expired: Idle/absolute timeout
    LoggedOut --> [*]
    Expired --> [*]
~~~

Đây là mô hình tổng quát: app thực tế có thể có **reauthentication**, password reset, device revoke, session transfer hoặc IdP callback. Mục tiêu là chỉ ra mỗi thay đổi quyền cần **chính sách rõ**.

### 3.2. Login thành công

Một ứng dụng cookie/session nên:

- Xác thực credential và MFA nếu được yêu cầu.
- **Rotate/change session ID** tại ranh giới chuyển từ anonymous sang authenticated, theo cơ chế framework.
- Bảo đảm ID cũ **không cấp quyền đã login**.
- Giữ lại dữ liệu anonymous thật sự cần thiết (ví dụ giỏ hàng) bằng cơ chế an toàn, không sao chép các quyền/flag đáng ngờ.
- Phát cookie mới có thuộc tính an toàn đúng phạm vi.
- Ghi nhận metadata an ninh theo chính sách mà không log ID phiên thô.

Nếu login thất bại, không được tạo phiên có quyền. Có thể vẫn giữ anonymous session cho UX; đó là một trạng thái khác.

### 3.3. Nâng quyền và step-up authentication

Một user đang đăng nhập có thể nâng quyền sau MFA hoặc bước xác minh bổ sung để thực hiện tác vụ nhạy cảm. Khi đó cần xem xét:

1. Ranh giới **privilege elevation** có đòi thay ID/session binding không?
2. Quyền mới có hạn, bị giới hạn theo hành động hay tài nguyên không?
3. Quyền cũ và mới có được ghi vào server state đáng tin không?
4. Khi hết step-up window, có thu hồi phần quyền nâng cao không?
5. Logout, đổi mật khẩu hoặc thu hồi thiết bị có làm mất các quyền nâng cao không?

Không phải mọi thao tác role/permission đều bắt buộc rotate cookie theo một giao thức chung; nhưng **giữ nguyên ID đã biết tại thời điểm nâng quyền** có thể kéo dài rủi ro nếu không có cơ chế xử lý phù hợp.

### 3.4. Idle timeout, absolute timeout và logout

| Sự kiện | Ý nghĩa | Kỳ vọng bảo mật |
| --- | --- | --- |
| **Idle timeout** | Phiên không hoạt động trong thời gian cấu hình | Không còn cho phép truy cập xác thực khi server xác định hết hạn |
| **Absolute timeout** | Phiên hết hạn theo tổng thời gian sống, kể cả có hoạt động | Không kéo dài vô hạn vì request liên tục |
| **Manual logout** | User chủ động kết thúc phiên | Server hủy quyền của phiên mục tiêu; client xóa credential theo thiết kế |
| **Session renewal** | Đổi ID hoặc cấp credential mới khi phiên còn hoạt động | Phiên cũ không được thừa hưởng quyền ngoài policy |
| **Admin/device revoke** | Chủ sở hữu thu hồi phiên hoặc thiết bị | Những phiên bị chọn không còn quyền, có độ trễ nếu architecture công bố |
| **Password/credential change** | Đổi bí mật đăng nhập | Áp chính sách về thu hồi các phiên khác; không tự giả định mọi app phải giống nhau |

Một cookie **session-only** không có `Expires`/`Max-Age` không bảo đảm “đóng tab là logout”. Trình duyệt có cơ chế **khôi phục phiên**, nhiều tab dùng chung cookie; server timeout/revocation mới là ranh giới bảo mật đáng tin.

## 4. Cookie phiên và các thuộc tính browser cần kiểm tra

### 4.1. Một phản hồi Set-Cookie minh họa

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"status":"authenticated"}
~~~

Đây là **ví dụ giả**, không phải cookie thật. Tiền tố `__Host-` có các yêu cầu riêng: cookie phải được đặt qua HTTPS, có `Secure`, `Path=/` và **không có `Domain`**; browser hỗ trợ thực thi những ràng buộc này. Tên và path cookie trong ứng dụng có thể khác hoàn toàn.

### 4.2. Tác dụng của từng thuộc tính

| Thuộc tính | Vai trò | Giới hạn phải nhớ |
| --- | --- | --- |
| `Secure` | Cookie chỉ gửi qua HTTPS theo quy tắc browser | Không làm ID tự rotate hoặc vô hiệu hóa sau logout |
| `HttpOnly` | JavaScript thông thường không đọc cookie trực tiếp | Browser vẫn gửi cookie kèm request; không thay bảo vệ CSRF |
| `SameSite=Lax/Strict/None` | Điều khiển một số trường hợp gửi cookie cross-site | Không tự giải quyết fixation, XSS, mọi dạng CSRF hoặc quyền server |
| `Domain` | Xác định domain và subdomain có thể nhận cookie | Mở rộng domain tăng bề mặt; cần đánh giá khả năng can thiệp của subdomain |
| `Path` | Giới hạn đường dẫn gửi cookie | **Không** phải ranh giới authorization đáng tin giữa các ứng dụng cùng origin |
| `Max-Age` / `Expires` | Vòng đời cookie ở browser | Server cần giới hạn phiên độc lập; client còn cookie không có nghĩa session hợp lệ |
| `__Host-` prefix | Ràng buộc cookie không Domain, Path=/ và Secure | Chỉ có tác dụng khi browser thực thi; không tự tạo quyền/hủy phiên |
| `SameSite=None; Secure` | Thường cần cho một số luồng cross-site hợp lệ | Mở rộng ngữ cảnh gửi cookie; CSRF/threat model phải được đánh giá |

**SameSite khác “same origin”.** Một số subdomain được xem là cùng site theo khái niệm site, nhưng vẫn có trust boundary quan trọng; không dùng SameSite để suy mọi subdomain đáng tin.

### 4.3. Domain, Path và cookie trùng tên

Có thể tồn tại các cookie **cùng tên nhưng khác Domain hoặc Path**. Vì thế:

- Khi xem DevTools hoặc ZAP, ghi **tên cookie, domain, path, thuộc tính** (không lưu giá trị thô).
- Đối chiếu cookie nào server thực sự dùng làm credential phiên.
- Đừng suy “đã xóa cookie `SESSION`” nếu còn một cookie trùng tên trong scope khác.
- Đừng xem `Path=/admin` là cách phân quyền cho API admin. Server phải kiểm tra quyền.
- Không gắn `Domain=.example.test` rộng nếu ứng dụng chỉ cần cookie host-only.

Phân tích sự cố cookie cần sự tham gia của owner, nhất là khi reverse proxy đổi tên cookie hoặc nhiều ứng dụng cùng domain.

### 4.4. Cookie có an toàn không khi chỉ kiểm tra header?

**Không thể kết luận chỉ từ `Set-Cookie`.** Header tốt không chứng minh:

- ID có đổi ở ranh giới đăng nhập/nâng quyền.
- ID cũ không có quyền sau khi đã rotate.
- Session store thu hồi đúng khi logout.
- Browser không làm rò credential qua lỗ hổng XSS hoặc chỗ lưu khác.
- API/worker thực sự kiểm tra quyền ở mọi request.

Header là một **tập bằng chứng**, cần kết hợp với hành vi và code.

## 5. “Hủy phiên” gồm những hành động nào?

### 5.1. Frontend logout khác server-side invalidation

~~~mermaid
sequenceDiagram
    participant B as Trình duyệt test
    participant A as Ứng dụng
    participant R as Session store
    B->>A: POST /logout (credential + CSRF theo chính sách)
    A->>R: Hủy session/trạng thái xác thực hiện tại
    R-->>A: Xác nhận thay đổi trạng thái
    A-->>B: Set-Cookie xóa cookie phù hợp + chuyển trang
    B->>A: GET /account với credential cũ (test được phép)
    A->>R: Tra credential/session cũ
    R-->>A: Không còn phiên có quyền
    A-->>B: 401/redirect login/403 theo contract, không lộ dữ liệu
~~~

Việc SPA chuyển về màn hình login hoặc xóa một biến `isLoggedIn` **không đủ**. Nếu phía server còn chấp nhận cookie/token cũ để gọi API bảo vệ, logout chưa đạt tính chất thu hồi mà người dùng kỳ vọng.

### 5.2. Xóa cookie ở browser và hủy ở server là hai lớp

- **Server-side:** vô hiệu session record, xóa principal/authorization context, thông báo đến session store phân tán nếu cần.
- **Client-side:** gửi `Set-Cookie` xóa cookie phù hợp hoặc xóa credential nằm trong bộ nhớ/storage theo thiết kế.
- **Authorization:** mọi request sau đó phải đánh giá lại trạng thái, không chỉ tin một cache của gateway.
- **UX:** cập nhật UI và chuyển hướng hợp lệ, nhưng không nhầm UX với security property.
- **Audit:** ghi hành động logout/revocation với timestamp và opaque event ID, không lưu secret.

**HttpOnly cookie không thể bị xóa đáng tin chỉ bằng JavaScript** vì script không đọc/chỉnh cookie có thuộc tính HttpOnly theo cách thông thường. Server nên phát `Set-Cookie` xóa cookie với phạm vi tương ứng và thực hiện **server-side invalidation**.

### 5.3. Cookie deletion cần đúng name, Domain, Path

Ví dụ về cookie được xóa:

~~~http
HTTP/1.1 204 No Content
Set-Cookie: JSESSIONID=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Đây là **mẫu** cho cookie host-only với `Path=/`. Nếu cookie gốc dùng `Domain` hoặc `Path` khác, lệnh xóa phải nhắm đúng cookie tương ứng. `Secure`/`SameSite` nên phù hợp với cấu hình, nhưng **name + domain + path** là các thành phần quan trọng để xác định cookie nào bị thay/xóa.

Nếu cookie đã biến mất khỏi browser nhưng server vẫn còn một phiên có quyền mà có thể được trình bày lại, đó là một **khoảng trống thu hồi phía server**. Ngược lại, nếu cookie vẫn hiển thị trong DevTools nhưng server đã từ chối mọi truy cập xác thực bằng nó, đó có thể là vấn đề dọn phía client/UX, không tự chứng minh vẫn có quyền.

### 5.4. Logout một thiết bị hay tất cả thiết bị?

Phân biệt hai hành vi:

1. **Logout current session:** chỉ hủy session đang được dùng ở browser/device này.
2. **Logout all sessions / revoke other devices:** hủy tất cả hoặc một tập session/token thuộc tài khoản, tùy chính sách.

Một user logout ở laptop nhưng vẫn đăng nhập ở điện thoại **có thể hoàn toàn đúng** nếu ứng dụng chỉ hứa logout phiên hiện tại. Không gắn nhãn lỗi nếu policy không yêu cầu global logout. Ngược lại, nếu giao diện nói “Đăng xuất trên tất cả thiết bị” thì phải kiểm chứng **các session khác** bằng tài khoản test và cơ chế thu hồi tương ứng.

### 5.5. Logout không đồng nghĩa xóa ngay mọi dấu vết hiển thị

Sau logout, nút **Back** có thể hiển thị một trang cũ từ **browser cache hoặc back-forward cache**. Điều cần đánh giá:

- Có dữ liệu nhạy cảm còn hiển thị trái chính sách trong browser dùng chung không?
- Nếu trang phát **request mới** tới API, server có từ chối session cũ không?
- Các response nhạy cảm có chính sách `Cache-Control`/caching phù hợp không?
- Có service worker/client cache nào giữ thông tin không được dọn theo contract không?

Không kết luận “logout không hủy phiên” **chỉ vì Back hiển thị một ảnh cũ của UI**. Đây có thể là vấn đề cache/privacy riêng; muốn xác nhận server-side invalidation cần kiểm tra hành vi request sau logout trên fixture.

## 6. Tái sử dụng phiên, nhiều tab, nhiều thiết bị và ranh giới thu hồi

### 6.1. Nhiều tab cùng browser profile

Hai tab cùng origin thường chia sẻ cookie jar. Vì vậy:

- Logout ở tab A thường làm request mới của tab B **mất quyền** nếu server đã invalidation đúng.
- Tab B có thể vẫn giữ dữ liệu trong memory/DOM; cần refresh/fetch hoặc cơ chế đồng bộ logout nếu policy yêu cầu.
- Việc tab B vẫn hiển thị một bảng cũ không tự chứng minh server tiếp tục chấp nhận session.
- Một cơ chế event giữa tab như `BroadcastChannel` có thể giúp đồng bộ UX; **không phải ranh giới security thay cho server**.

### 6.2. Nhiều trình duyệt/thiết bị

Trình duyệt A và B được đăng nhập riêng có thể có **hai session IDs khác nhau**. Nếu user logout trên A, B có thể tiếp tục hoạt động theo contract. Với chính sách “một phiên hoạt động”, ứng dụng cần quản lý session registry/store và hủy phiên cũ chính xác, đặc biệt với cluster nhiều node.

Không nên mặc định chặn mọi phiên song song: một số sản phẩm có yêu cầu sử dụng nhiều thiết bị, hỗ trợ thiết bị tin cậy hoặc session độc lập. Kiểm thử phải đọc policy.

### 6.3. Session store phân tán và race condition

Với nhiều application nodes và Redis/database session store:

- Invalidation có được phát hiện bởi **tất cả node** không?
- Caching của gateway/service có thể tiếp tục tin credential cũ trong một khoảng không?
- Có sự lệch thời gian khi logout và một request đang xử lý đồng thời không?
- Session renew/change ID có được áp dụng **atomic hoặc nhất quán** theo khả năng framework không?
- Restart một node có làm mất/khôi phục sai trạng thái phiên không?

Một request **đã được chấp nhận trước thời điểm logout** có thể hoàn tất sau logout. Đây là một **điều kiện cạnh tranh** cần xác định chính sách; không thể yêu cầu hủy ngược một giao dịch đã commit trước revocation, nhưng phải bảo đảm request **mới sau khi thu hồi được ghi nhận** không nhận quyền trái policy.

### 6.4. Quyền cache tại API gateway

Nếu gateway giữ kết quả xác thực trong cache, có thể có **revocation propagation delay**. Đối với chức năng nhạy cảm, cần xem:

- TTL và invalidation của cache.
- Độ trễ chấp nhận được theo hợp đồng.
- Khả năng bị dùng lại bởi session đã bị thu hồi.
- Cache key có ràng buộc đúng user/tenant/permission và token không?

Không tuyên bố logout “ngay lập tức trên mọi thành phần” nếu kiến trúc có độ trễ được công bố. Ngược lại, độ trễ không được tự coi là hợp lệ nếu chính sách yêu cầu thu hồi ngay.

## 7. Access token/JWT và refresh token: logout có nghĩa khác

### 7.1. Server session và stateless access token khác nhau

| Đặc tính | Server-side session ID | JWT/bearer access token |
| --- | --- | --- |
| Tra quyền | Server giải mã tham chiếu đến session record | Token có claims được ký và verify; có thể kết hợp server-side checks |
| Thu hồi từng credential | Thường có thể invalidation session record | Token tự chứa thông tin có thể còn dùng đến `exp` nếu không có denylist/introspection/key hoặc cơ chế thu hồi |
| Rotation | Change/renew session ID qua session management | Cấp token mới; policy về token cũ tùy hệ thống |
| Client storage | Thường dùng cookie phiên | Có thể dùng header do JS/client chủ động gắn hoặc cookie theo kiến trúc |
| Rủi ro CSRF | Thường cần xét khi browser tự gửi cookie xác thực | Phụ thuộc credential có được browser tự gửi hay không |
| Rủi ro khi lộ | Ai có session ID hợp lệ có thể bị xem như user | Ai có bearer token hợp lệ có thể bị xem như chủ token |

**JWT hợp lệ về chữ ký không đồng nghĩa chưa bị thu hồi**, trừ khi hệ thống có kiểm tra revocation phù hợp. Một SPA “logout” bằng cách xóa token khỏi memory có thể không làm access token đã phát hành mất hiệu lực ngay tại API.

### 7.2. Access token hết hạn và refresh token bị thu hồi

Một phương án thường gặp:

1. Access token có **TTL ngắn** và được verify chữ ký, issuer, audience, thời hạn và claims.
2. Refresh token được bảo vệ, có khả năng **revoke** và có thể rotate theo policy.
3. Khi logout, client xóa credential của mình; authorization server hoặc backend **thu hồi refresh token/session**.
4. Access token đã phát trước đó có thể tiếp tục hợp lệ đến hết hạn nếu API dùng **stateless validation** mà không kiểm tra revocation.
5. Với yêu cầu “logout ngay” trên mọi access token, kiến trúc cần cơ chế revocation phù hợp, không chỉ xóa token client-side.

Không gắn nhãn “lỗ hổng logout” chỉ vì một access token cũ còn dùng được **trong TTL đã công bố**, nếu chính sách chấp nhận rủi ro đó và có cơ chế bù. Nhưng nếu sản phẩm cam kết “thu hồi tức thì” hoặc token còn hợp lệ **sau `exp`**, phải đánh giá riêng.

### 7.3. Refresh token rotation và reuse detection

Với refresh token rotation, mỗi lần đổi token có thể nhận một refresh token mới và làm token cũ không còn hợp lệ. Một hệ thống có thể phát hiện **reuse** của refresh token cũ và thu hồi token family theo chính sách.

Để kiểm chứng an toàn:

- Chỉ dùng tài khoản test và refresh token của **chính phiên test**.
- Xác minh luồng refresh hợp lệ trước; không replay token của người khác.
- Phân biệt **access token replay**, **refresh token reuse** và **cookie session reuse**.
- Kiểm tra phản hồi thiếu/sai/hết hạn token theo contract và log đã được redacted.
- Không in refresh token thô vào test fixture, terminal log hay CI artifact.

## 8. SSO, OAuth/OIDC và logout qua nhiều hệ thống

### 8.1. Local logout không nhất thiết là IdP logout

Một ứng dụng có **SSO** có thể có hai tầng phiên:

~~~mermaid
flowchart LR
    B["Browser"] --> A["Session cục bộ ứng dụng A"]
    B --> C["Session IdP / SSO"]
    B --> D["Session cục bộ ứng dụng B"]
    A -. "Login federation" .-> C
    D -. "Login federation" .-> C
    A --> E["Logout A: hủy phiên A"]
    C --> F["IdP logout theo cơ chế hỗ trợ"]
    D --> G["Logout B theo chính sách"]
~~~

Logout tại ứng dụng A có thể:

- Chỉ hủy **session local** của A.
- Điều hướng tới cơ chế **RP-initiated logout** hoặc IdP logout nếu kiến trúc hỗ trợ.
- Dùng front-channel/back-channel logout được hỗ trợ để thông báo các ứng dụng liên quan, với độ tin cậy/điều kiện riêng.

Do đó, sau logout A, browser có thể được đăng nhập lại **không nhập mật khẩu** nếu IdP session còn hiệu lực. Điều này **không tự chứng minh session local A chưa bị hủy**; có thể đã bắt đầu một phiên **mới** nhờ SSO.

### 8.2. Ba testcase cần tách riêng

| Testcase | Đối tượng cần kiểm tra | Kết quả theo policy |
| --- | --- | --- |
| **Local logout** | Cookie/session của ứng dụng A tại thời điểm logout | ID cũ không còn quyền trong A |
| **IdP logout** | Session ở nhà cung cấp danh tính | IdP có yêu cầu xác thực lại hay không theo hợp đồng |
| **Global/federated logout** | Ứng dụng A, B và những phiên liên kết | Propagation và phạm vi thu hồi đúng thiết kế |

Nếu muốn chứng minh logout local đã hoạt động, phải **kiểm tra giá trị phiên cũ trước khi SSO tạo phiên mới** và so sánh ngữ cảnh, thay vì chỉ xem user đã vào lại dashboard. Tránh lặp callback OAuth/OIDC cũ: `state`, `nonce`, authorization code và PKCE verifier có vòng đời riêng.

### 8.3. Session fixation tại callback và authentication filter

Với app tích hợp OAuth/OIDC custom:

- Xác định **điểm authentication thành công** được ghi vào security context/session.
- Xác minh session fixation protection của framework áp dụng cho **đường SSO**, không chỉ form login.
- Kiểm tra `state` và PKCE/OIDC nonce theo giao thức khi dùng; những tham số này **không thay session ID rotation**.
- Bảo đảm session cũ/anonymous không tự mang quyền mới do custom callback handler.
- Thử local logout/reauthentication trên fixture và phân biệt ID cũ với session mới.

Một thiết kế dùng middleware chuẩn vẫn cần kiểm tra cấu hình integration và session store; không suy rằng “SSO đã an toàn” chỉ nhờ thư viện có tên tin cậy.

## 9. Java/Spring Security: cấu hình session fixation và logout

Với ứng dụng Spring MVC dùng **HTTP session/cookie** và form login, nên ưu tiên **cơ chế quản lý phiên có sẵn của Spring Security** thay vì tự sinh một “login session ID” hoặc lưu cờ `authenticated=true` trong một session tùy biến.

### 9.1. Cấu hình minh họa

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID"));

        return http.build();
    }
}
~~~

Đoạn mã minh họa **cho kiến trúc Spring Security với form login, Servlet session**, không phải cấu hình phù hợp mọi API, reverse proxy, SSO hoặc phiên bản Spring:

- Với Servlet container hỗ trợ **`changeSessionId()`**, chiến lược `changeSessionId` thay đổi session identifier khi authentication thành công; Spring Security trong những cấu hình hiện đại thường có session fixation protection mặc định thích hợp.
- `invalidateHttpSession(true)` yêu cầu hủy HTTP session liên quan khi logout; `clearAuthentication(true)` làm sạch authentication context theo luồng framework.
- `deleteCookies("JSESSIONID")` có ích **nếu đúng cookie name, path và cơ chế quản lý cookie**. Khi dùng Spring Session, tên cookie có thể là `SESSION`; cần review cookie serializer, Domain/Path và cách xóa.
- Khi CSRF protection bật, logout `POST /logout` thường được bảo vệ bằng CSRF; không mặc nhiên dùng `GET /logout` hoặc tắt CSRF cho tiện test.
- Không giả định các custom authentication filters, reverse proxy, SSO callback và thứ tự filter **đều đi qua** login handler mặc định; phải thử đúng đường xác thực đang deploy.

**Một đoạn config đúng cú pháp không tự chứng minh** session ID thực sự đổi trên browser hoặc store phân tán đã invalidation ở tất cả node. Cần test hành vi runtime.

### 9.2. Anti-pattern: vô hiệu bảo vệ fixation

~~~java
// CẢNH BÁO: ví dụ cấu hình làm mất bảo vệ session fixation
// trong một ứng dụng dùng server-side cookie session.
http.sessionManagement(session -> session
    .sessionFixation(fixation -> fixation.none()));
~~~

Không dùng `none()` chỉ để giữ một session ID ổn định giúp automation test dễ viết. Nếu ứng dụng đặc biệt có lý do cần chiến lược khác, phải có threat model, review và test chứng minh tính an toàn; không suy rằng mọi endpoint đều giống nhau.

### 9.3. Cơ chế ở Servlet API

Trong một luồng xác thực **tùy biến** trên Servlet container hiện đại, `HttpServletRequest.changeSessionId()` có thể đổi ID của session hiện tại mà không phải tự copy các attribute bằng tay. Ví dụ **khái niệm**, không phải login handler hoàn chỉnh:

~~~java
import jakarta.servlet.http.HttpServletRequest;

// Trong đường xác thực tùy biến được review và chạy đúng thời điểm:
// Chỉ sau khi xác thực hợp lệ, trước khi cấp quyền phiên.
String newSessionId = request.changeSessionId();
// Không ghi newSessionId vào log; không trả cho client ngoài cơ chế cookie.
~~~

**Không tự gọi `changeSessionId()` thêm lần nữa** nếu Spring Security đã xử lý rotation; việc tự can thiệp sai thời điểm có thể gây mất đồng bộ session, CSRF token, session registry hoặc request đồng thời. Mẫu này chỉ giải thích primitive bên dưới, không hướng dẫn thay middleware bảo mật chuẩn.

### 9.4. Session timeout và concurrent sessions

Một hệ thống thường cần:

- **Idle timeout** được enforcement phía server/session store, không chỉ là bộ đếm JavaScript.
- **Absolute lifetime** nếu threat model yêu cầu giới hạn tổng thời gian phiên.
- Chính sách **nhiều session**/thiết bị rõ ràng và test khi user login lần hai.
- Thu hồi session khi admin hoặc owner yêu cầu, đồng bộ với session store nếu phân tán.
- Xử lý session expired và redirect login không làm lộ nội dung cũ.

Spring Security hỗ trợ các cơ chế quản lý phiên đồng thời trong những cấu hình phù hợp, nhưng cách hoạt động phụ thuộc **SessionRegistry, HttpSession events, Spring Session và kiến trúc cluster**. Không thêm một giới hạn tối đa một phiên chỉ vì “bảo mật hơn” khi sản phẩm cần nhiều thiết bị; cũng không khẳng định giới hạn đã hiệu lực nếu test đa phiên chưa được thực hiện.

### 9.5. Cấu hình cookie trong Spring Boot

Một số phiên bản Spring Boot cho phép cấu hình cookie phiên qua thuộc tính `server.servlet.session.cookie.*`. Ví dụ minh họa:

~~~yaml
# Kiểm tra khả năng hỗ trợ của đúng Spring Boot version đang dùng.
server:
  servlet:
    session:
      cookie:
        http-only: true
        secure: true
        same-site: lax
~~~

Các giá trị trên phù hợp với nhiều ứng dụng HTTPS session cookie truyền thống, **nhưng không thay rotation hoặc logout invalidation**. Hệ thống SSO, OAuth callback cross-site hoặc embedding được phép có thể cần xem lại `SameSite`. Ngoài ra, proxy TLS termination phải truyền đúng thông tin scheme/HTTPS đến ứng dụng để tránh cookie/callback sai.

## 10. Thiết kế kiểm thử bằng browser và ZAP

**DAST** có thể kiểm chứng các hành vi phân phối cookie, rotate ID, logout và invalidation; nhưng cần **đối tượng là phiên của người kiểm thử**, không phải người dùng thật. ZAP giúp quan sát request/response và cookie trong proxy được cấu hình hợp lệ, song công cụ **không tự suy ra** chính sách đăng nhập, nhiều thiết bị hay logout toàn hệ thống.

### 10.1. Chuẩn bị trước khi chạm vào ứng dụng

Xác nhận **Rules of Engagement (ROE)**:

- Host/origin, môi trường staging, thời gian, URL và role được cho phép.
- Tài khoản test và phương thức login/MFA/SSO được cấp.
- Hành động chỉ đọc và những request logout/login được phép; giới hạn nhịp.
- Số browser profiles, session stores hoặc nodes nếu cần test cluster.
- Cách xử lý lỗi, báo cáo, log redaction và người phụ trách sự cố.
- Kế hoạch hủy session/credential thử sau mỗi kịch bản.

Không quét brute force, không tìm cách biết session ID của user khác, không ép cookie vào trình duyệt ngoài quyền hoặc dùng môi trường production khi chưa có kịch bản riêng.

### 10.2. Tách các lần kiểm chứng trong browser profile

Đối với hai phiên độc lập, dùng hai profile/isolated cookie jars **do test harness được phép quản lý**. Với hai tab trong cùng profile, hiểu rằng chúng thường chia sẻ cookie và có thể ảnh hưởng lẫn nhau.

Trong báo cáo chỉ ghi metadata:

~~~text
case: SF-LOGIN-ROTATE-01
test_account: fixture-user-A
browser_profile: isolated-test-profile-A
pre_auth_session_id_present: true
post_auth_session_id_present: true
session_id_changed: true
old_id_authenticated_after_login: false
cookie_flags_checked: Secure, HttpOnly, SameSite, Path
credentials_recorded: false
~~~

Đây là **mẫu kết quả giả định**, không phải kết quả một lần chạy thực. Giá trị session ID được so sánh **trong bộ nhớ test được bảo vệ**, không đưa vào report/log. Đừng tự xây fingerprint bằng cách hash cookie rồi công bố hash nếu policy không cho phép; hash vẫn là dữ liệu dẫn xuất từ credential.

### 10.3. Runbook kiểm chứng session fixation

**Bước 1 — Chốt precondition.** Chọn ứng dụng cookie-session và login flow được phép. Ghi URL login, build, role, session store; xác minh chưa đăng nhập.

**Bước 2 — Xem trạng thái anonymous.** Quan sát xem có session cookie trước login không; nếu không có, ghi lại. Không tự giả định phải có `JSESSIONID`.

**Bước 3 — Đăng nhập bình thường.** Dùng account test; thực hiện CSRF/MFA theo contract. Quan sát phản hồi `Set-Cookie` hoặc cơ chế đổi session theo framework.

**Bước 4 — So định danh trước/sau.** Nếu có session ID trước login, xác định nó có được thay khi chuyển sang authenticated không, **chỉ trong phiên test**. Nếu không có anonymous ID, xác minh credential mới được cấp ở login; không đánh dấu fixation chỉ vì “không có gì để rotate”.

**Bước 5 — Kiểm tra ID cũ không có quyền.** Trong kịch bản được duyệt, test harness kiểm tra credential anonymous trước login **không cấp quyền authenticated** sau login. ID cũ có thể bị invalid hoặc vẫn là anonymous tùy thiết kế; điều cốt lõi là **không được thừa hưởng quyền**.

**Bước 6 — Kiểm tra ID mới.** Phiên sau login phải truy cập được đúng tài nguyên của account test và chịu giới hạn quyền tương ứng. Nếu cả hai đều không vào được API vì WAF/CSRF/session, test setup chưa hợp lệ.

**Bước 7 — Lặp với các đường auth khác.** Nếu ứng dụng có form login, OAuth/OIDC callback, MFA step-up hoặc remember-me, xem mỗi đường có kích hoạt chính sách rotation/binding đúng không.

**Bước 8 — Dọn và ghi bằng chứng.** Logout, thu hồi phiên test, lưu pass/fail và evidence reference đã che credential.

**Điểm quan trọng:** Kiểm tra **rotation** và kiểm tra **ID cũ có quyền hay không** là hai assertion riêng. Một response `Set-Cookie` mới có thể chỉ đổi cookie theo cơ chế khác, không bảo đảm server đã xóa quyền gắn với ID cũ.

### 10.4. Runbook kiểm chứng logout và vô hiệu hóa

1. **Login bình thường** bằng user test; xác minh một API bảo vệ trả dữ liệu fixture đúng quyền.
2. Ghi nhận **session context** trong test harness bảo mật; không xuất cookie giá trị thô.
3. Thực hiện **logout bằng chức năng chính thức** với CSRF token nếu được yêu cầu.
4. Quan sát phản hồi logout, Set-Cookie và session state theo cơ chế app.
5. Kiểm tra **yêu cầu mới sau logout** với credential cũ trong phạm vi test có phê duyệt; kỳ vọng không còn quyền.
6. Kiểm tra một login **mới** nếu cần: session mới phải được phân biệt, không suy “logout fail” chỉ vì SSO đăng nhập lại tự động.
7. Với yêu cầu global logout, kiểm tra phiên thứ hai ở một profile/device test riêng và policy đúng.
8. Dọn fixture, kiểm tra sự kiện đăng xuất và lưu bằng chứng đã redacted.

**Không được replay vô hạn** một credential cũ để tăng độ tin cậy. Chỉ cần số testcase nhỏ đã được duyệt; không thử với credential của người dùng thực hoặc request có tác dụng phụ.

### 10.5. Kiểm thử timeout và token renewal

Để kiểm tra idle/absolute timeout trên staging:

- Biết **timeout kỳ vọng** từ chính sách/config được owner cung cấp.
- Tách kịch bản **có hoạt động** và **không hoạt động**; đo thời gian theo đồng hồ đáng tin.
- Xác minh sau timeout server từ chối yêu cầu mới với credential đã hết hạn.
- Với renewal, xác định **ID/token cũ có mất quyền** theo contract.
- Kiểm tra các luồng request ngầm như polling/keep-alive có thể làm mới idle timeout.
- Khi cần test nhanh, dùng **cấu hình test riêng được review**, không tùy ý giảm TTL production.

Một ứng dụng có thể có **sliding expiration** (gia hạn theo hoạt động) và **absolute expiration** (hạn tuyệt đối). Nếu chỉ thử một trong hai, không kết luận toàn bộ chính sách timeout đã đạt.

### 10.6. ZAP có thể quan sát gì và không thể tự kết luận gì?

| Quan sát qua browser/ZAP | Hữu ích để xác minh | Không đủ để kết luận |
| --- | --- | --- |
| `Set-Cookie` sau login | Có credential mới, thuộc tính cookie | ID cũ đã mất quyền ở server |
| `Cookie` được gửi trong request | Browser có gửi credential theo scope | Ai sở hữu credential hoặc policy có đúng |
| 302 sau logout | Luồng logout chuyển hướng | Session record đã bị hủy |
| 401/403 sau logout | Credential cũ có thể đã bị từ chối | Từ chối do logout hay do WAF/role/CSRF |
| API trả 200 sau logout | Có thể đang truy cập được nội dung | Response có phải public/cache/login/fixture không |
| Hai tab hiển thị dữ liệu khác nhau | Trạng thái UI/cache không đồng nhất | Server vẫn cấp quyền cho cookie cũ |
| JWT có `exp` | Token có hạn theo claim | API thật sự verify `exp` và revocation |

**Không chỉ so status code.** Cần kiểm tra URL cuối, content type, response body/fixture, auth state và log server khi được owner cung cấp.

## 11. Ma trận kiểm thử: trạng thái, tác nhân, kỳ vọng

### 11.1. Session lifecycle test matrix

| ID | Trạng thái/điều kiện | Yêu cầu/kỳ vọng theo kiến trúc cookie-session | Kết luận cần có |
| --- | --- | --- | --- |
| **ANON-01** | Chưa login | Protected API không tiết lộ dữ liệu | Authentication boundary đúng |
| **LOGIN-01** | Login thành công | Authenticated session có quyền đúng user | Positive baseline |
| **FIX-01** | Có anonymous session ID trước login | ID cũ không trở thành credential có quyền; rotation theo policy | Chống fixation |
| **FIX-02** | Login thất bại | Không tạo session có quyền | Không nâng trạng thái sai |
| **STEPUP-01** | Nâng quyền sau MFA nếu có | Session/quyền được cập nhật và ràng buộc đúng | Privilege transition |
| **LOGOUT-01** | Logout session hiện tại | Session/token tương ứng bị hủy hoặc thu hồi theo contract | Server-side logout |
| **LOGOUT-02** | Yêu cầu mới với session cũ | Không trả dữ liệu bảo vệ | Không reuse sau logout |
| **RELOGIN-01** | Login lại sau logout | Có context mới; session cũ không được khôi phục quyền | Ranh giới phiên mới |
| **IDLE-01** | Không hoạt động qua idle timeout | Session cũ không còn quyền | Enforcement phía server |
| **ABS-01** | Qua absolute timeout dù có hoạt động | Hết hạn theo policy | Không gia hạn vô hạn |
| **TABS-01** | Logout từ tab A cùng profile | Request mới từ tab B không có quyền cũ | Server invalidation giữa tabs |
| **DEVICE-01** | Logout current device | Các session khác xử lý đúng policy | Không nhầm local/global |
| **DEVICE-02** | Revoke all devices khi được hỗ trợ | Các session bị chọn mất quyền | Thu hồi nhiều phiên |
| **SSO-01** | Local logout của app liên kết IdP | Local ID cũ mất quyền; reauth mới được phân biệt | Không nhầm SSO login lại |
| **JWT-01** | Xóa client token / revoke refresh | Access/refresh behavior đúng TTL và policy | Không áp dụng kỳ vọng server-session mù |
| **SETUP-01** | WAF/CSRF/rate limit/infra ngăn test | Ghi incomplete, không gắn pass | Scan quality gate |

Đây là **bản mẫu**, cần lược/chọn các case tương ứng kiến trúc. Một hệ thống chỉ dùng stateless bearer token không có anonymous HTTP session thì `FIX-01` theo cookie-session không áp dụng nguyên xi; thay bằng kiểm thử **token issuance, binding và revocation** đúng mô hình.

### 11.2. Khác biệt giữa positive và negative assertions

Ví dụ testcase logout:

**Positive control:** session trước logout đọc được một resource thuộc chính test account. Nếu không, có thể login setup sai, WAF chặn hoặc fixture không tồn tại.

**Negative control:** sau logout, cùng credential cũ **không thể đọc resource đó** bằng yêu cầu mới, và không được phép tạo side effect ngoài scope.

**Edge case:** mở lại trình duyệt hoặc Back hiển thị UI cũ. Cần phân biệt **cache** với yêu cầu server mới. Một phản hồi 200 của trang login cũng không phải đọc được protected resource.

### 11.3. Các nguyên nhân khiến test sai

| Quan sát | Nguyên nhân khác cần loại trừ | Xử lý |
| --- | --- | --- |
| Session ID không có trước login | App chỉ tạo session sau auth | Không tự gắn lỗi fixation |
| Không thấy Set-Cookie khi login | Session đã được cấp qua cơ chế khác hoặc proxy | Đối chiếu framework/browser và yêu cầu trước/sau |
| ID cũ trả 403 | Có thể do WAF, CSRF hoặc quyền | Kiểm tra chính request và app trace |
| Sau logout vẫn vào dashboard | SSO có thể tạo session mới | So session local cũ với session mới |
| Back vẫn hiện tên user | Browser cache/bfcache/SPA state | Thử request API mới hợp lệ có phép |
| Tab B vẫn hiển thị dữ liệu | DOM chưa đồng bộ | Xác minh server-side request |
| App trả 429/503 trong test expiry | Quota/hạ tầng | Ghi TEST_INCOMPLETE, không suy hết hạn |
| Hai browser được gán cùng cookie | Test harness dùng chung cookie jar | Cách ly phiên trước khi test concurrency |
| Token còn dùng trước `exp` | Access token stateless chưa có revocation | Xem TTL và chính sách được công bố |
| Refresh token cũ còn dùng sau rotation | Có thể là lỗi reuse detection, hoặc test setup | Xác minh contract, token family và owner logs |

## 12. SAST: nhận diện anti-pattern và giới hạn rule

### 12.1. Rule Semgrep tín hiệu cho session fixation protection bị tắt

Một rule tĩnh có thể giúp ưu tiên review các nơi **vô hiệu hóa cơ chế quản lý phiên**. Ví dụ Semgrep YAML **minh họa**, cần được chạy test với version/language parser đang sử dụng:

~~~yaml
# Rule gợi ý review, không kết luận mọi match đều exploitable.
rules:
  - id: java-spring-session-fixation-disabled-review
    languages: [java]
    severity: WARNING
    message: >-
      Có lời gọi none() trong cấu hình session fixation.
      Xem threat model, phiên đăng nhập và kiểm chứng runtime.
    pattern: $FIXATION.none()
~~~

Rule này **có thể match nhiều lời gọi `none()` không liên quan đến session**. Nó được đưa ra để minh họa **một tín hiệu cần review**, không phải rule production đã tối ưu. Để cải thiện:

1. Thu hẹp ngữ cảnh vào cấu hình `sessionManagement/sessionFixation` theo cú pháp framework và parser hỗ trợ.
2. Viết **positive fixture** cho `sessionFixation(f -> f.none())` trong configuration thật.
3. Viết **negative fixture** cho `sessionFixation(f -> f.changeSessionId())` và các method tên tương tự không thuộc security API.
4. Kiểm tra rule test expected/actual, thử trên nhiều codebase trước khi bật chặn CI.
5. Đối chiếu với **runtime rotation**, không gắn TP chỉ vì một pattern match.

### 12.2. SAST có thể xem những dấu hiệu nào khác?

| Dấu hiệu trong source/config | Giả thuyết | Giới hạn |
| --- | --- | --- |
| `sessionFixation(... none())` | Không rotate khi auth nếu dùng Spring session | Cần xem loại authentication/biện pháp bù |
| Custom login handler tự lưu `authenticated` trong session | Có thể không đổi ID hoặc bỏ security context | Cần xem toàn bộ flow/filter và code path |
| Logout handler chỉ redirect, không invalidation | Có thể còn server session | Framework có thể tự hủy ở filter khác |
| JWT logout chỉ xóa token client-side | Access token cũ có thể còn hiệu lực | TTL/revocation contract quyết định verdict |
| Cookie `Secure/HttpOnly/SameSite` thiếu | Cấu hình có thể yếu cho browser threat model | Proxy/framework có thể gắn header ở tầng khác |
| Session ID trong URL/query | Có nguy cơ lộ credential, session tracking mode bất hợp lý | Cần xác minh ứng dụng có thật sự chấp nhận ID từ URL |
| Logout-all chỉ xóa một local session | Có thể sai contract global logout | Cần xem registry/store/IdP |
| Không có idle/absolute timeout | Có thể phiên tồn tại quá lâu | Cần xem store TTL, gateway policy và yêu cầu sản phẩm |

Đừng viết rule “tất cả request không gọi `session.invalidate()` là nguy hiểm”: nhiều ứng dụng quản lý logout ở filter/middleware trung tâm. Ngược lại, một code có gọi `invalidate()` không chứng minh các refresh tokens, session khác hoặc IdP session đều đã bị thu hồi.

### 12.3. CodeQL và data-flow

Với CodeQL, một truy vấn riêng có thể giúp lần theo:

- **Source:** cookie/session ID, request parameter hoặc header dùng làm session identifier.
- **Điểm xác thực:** handler thiết lập `Authentication`, custom filter, callback SSO/OIDC, remember-me.
- **Điểm nâng quyền:** MFA/step-up, role/permission trong server-side context.
- **Điểm hủy:** session invalidation, token revoke, session registry/database operations.
- **Sink nguy hiểm:** ghi ID vào URL, log, redirect hoặc lộ token ra response/public trace.

Tuy nhiên, một truy vấn thường **không thể chứng minh đầy đủ** session ID cũ mất quyền ở mọi node phân tán, và không tự hiểu TTL, cookie jar hay IdP logout. Cần:

1. Xác minh CodeQL **đã extract** module Java/Spring và thư viện liên quan.
2. Mô hình hóa đúng framework/custom wrappers; không suy từ tên `rotate()`.
3. Có fixtures với luồng chuẩn và luồng lỗi, đặc biệt custom authentication.
4. Chạy query tests và phân tích FP/FN; không chấp nhận golden output mới một cách tự động.
5. Bổ sung integration/DAST tests để xác nhận hành vi thật của session store.

Nếu bộ quét không xử lý phần callback/filter quan trọng, ghi **COVERAGE_INCOMPLETE**, không tính “0 findings” thành bằng chứng không có lỗi.

## 13. Kiểm thử tích hợp và hồi quy cho session lifecycle

Một lần kiểm chứng thủ công có thể xác nhận vấn đề ở một build, nhưng **regression tests** mới giúp phòng ngừa nó quay lại khi đổi security filter chain, session store hoặc framework.

### 13.1. Kiểm thử rotation qua login

Trong một dự án Spring Security Test có **form login, user fixture và MockMvc**, có thể thiết kế test ở mức ý tưởng:

~~~java
// Đoạn test minh họa; cần đúng TestConfig, fixture và các import của dự án.
// Trong test class đã có MockMvc mvc và test account hợp lệ.

MockHttpSession anonymousSession = new MockHttpSession();
String anonymousIdBeforeLogin = anonymousSession.getId();

MvcResult result = mvc.perform(post("/login")
        .session(anonymousSession)
        .with(csrf())
        .param("username", "fixture-user-A")
        .param("password", "test-secret-from-secure-fixture"))
    .andReturn();

// Phải kiểm tra login thành công theo hợp đồng trước khi kết luận ID đổi.
MockHttpSession loggedInSession =
        (MockHttpSession) result.getRequest().getSession(false);

assertThat(loggedInSession).isNotNull();
assertThat(loggedInSession.getId()).isNotEqualTo(
        anonymousIdBeforeLogin);
~~~

**Lưu ý khi áp dụng:**

- Các tên `MockHttpSession`, `MvcResult`, `post`, `csrf` và `assertThat` cần import/test dependencies của project; ví dụ chỉ là fragment, không chạy độc lập.
- **Không so `anonymousSession.getId()` sau login với ID mới** nếu cùng object session đã được đổi ID tại chỗ; phải lưu `anonymousIdBeforeLogin` **trước thao tác**.
- Kiểm tra response/login thành công và principal thật sự được thiết lập theo test setup; ID đổi trên một login thất bại **không chứng minh** protection ở auth boundary.
- Không hard-code **credential thật** vào repository. Giá trị minh họa phải được thay bằng secret fixture an toàn.
- Test cần thêm assertion **ID cũ không còn quyền authenticated**, bằng kịch bản integration được hỗ trợ; một khác biệt chuỗi ID chưa đủ.
- Với SSO/custom auth, test phải kích hoạt **đúng filter/callback** mà production dùng, không chỉ form login.

### 13.2. Kiểm thử logout có hai loại assertion

Một test chất lượng cần kiểm tra:

~~~text
Given:
  user A is authenticated in server-side session S1
  GET /api/me returns user A's fixture identity

When:
  POST /logout is performed through the real security filter chain
  with valid CSRF protection if the app requires it

Then:
  S1 loses authenticated access on subsequent NEW requests
  response cookie-clearing matches configured name/path/domain
  request with S1 does not return protected fixture data
  legitimate fresh login can establish a NEW valid context

Separately:
  other device sessions follow the documented local/global policy
  browser Back/cache behavior is evaluated as a distinct concern
~~~

Với server-side session, bài test nên xác minh **session record hoặc authentication context sau logout** và hành vi của request mới, không chỉ thấy UI chuyển sang login. Với JWT, thay assertion bằng **token expiration/revocation/refresh behavior** đúng kiến trúc.

### 13.3. Test idle và absolute timeout

Đối với unit/integration tests, ưu tiên **đồng hồ thử nghiệm có thể điều khiển** hoặc cấu hình timeout staging riêng do owner phê duyệt, thay vì khiến CI chờ nhiều giờ. Cần phân biệt:

- Không hoạt động đủ lâu → server session không còn quyền.
- Hoạt động thường xuyên → idle timeout có thể được gia hạn theo policy.
- Tổng thời gian vượt absolute timeout → session hết hạn dù vẫn có hoạt động.
- Background polling không được tự tạo “hoạt động của người dùng” trái contract.
- Session refresh/relogin sau expiry tạo context mới và không tái sử dụng quyền cũ.

Trong hệ thống phân tán, cần ít nhất một integration suite đánh giá session store/cluster thật hoặc tương đương đại diện; fake clock ở unit level **không chứng minh** TTL/invalidation Redis, gateway hay IdP đang deploy đúng.

### 13.4. Test nhiều phiên và thu hồi có chọn lọc

Giả sử user A đăng nhập ở profile P1 và P2 (hai session độc lập):

| Case | Sự kiện | P1 | P2 |
| --- | --- | --- | --- |
| MULTI-BASE | Cả hai vừa login | Được phép | Được phép nếu policy cho phép nhiều phiên |
| LOCAL-LOGOUT | Logout trên P1 | Không còn quyền | Theo chính sách, có thể vẫn có quyền |
| GLOBAL-REVOKE | User chọn logout all devices | Không còn quyền | Không còn quyền khi policy yêu cầu |
| SESSION-LIMIT | P2 login khi tối đa 1 session | Theo quyết định hủy phiên cũ hoặc từ chối login mới | Theo policy |
| ROLE-REVOKE | User bị thu hồi một quyền | Không được làm hành động cũ ngoài quyền | Không được làm hành động cũ ngoài quyền |

Nếu chính sách không hỗ trợ global logout, **không tự tạo testcase bắt buộc** rồi báo lỗi khi P2 vẫn đăng nhập. Nếu chính sách hứa “thu hồi tất cả thiết bị” nhưng còn session được dùng, cần kiểm tra cách session registry, token store, IdP và API gateway thực thi.

## 14. Phân loại TP, FP, FN và tình trạng kiểm thử chưa hợp lệ

### 14.1. Bảng kết luận có bằng chứng

| Quan sát | Nhãn có thể phù hợp | Yêu cầu xác minh |
| --- | --- | --- |
| ID anonymous trước login vẫn có quyền authenticated sau login | **TP nghi session fixation** trong kiến trúc phù hợp | Chứng minh đúng auth boundary, ID cũ và policy |
| `Set-Cookie` đã đổi nhưng ID cũ vẫn cấp quyền | **Có thể vẫn có rủi ro** | Kiểm tra session store và request mới với ID cũ |
| Cookie duy trì qua nhiều request đã login | **Hành vi bình thường** | Không gán lỗi chỉ vì ID không đổi mỗi request |
| Logout chỉ đổi UI, credential cũ vẫn gọi protected API được | **TP nghi lỗi hủy phiên** | Xác nhận không có SSO/relogin/cache/đường public |
| Browser Back hiển thị trang đã xem | **Cache/privacy hoặc UX concern**, không tự là session reuse | Thử request server mới và cache policy |
| JWT stateless cũ dùng được trước `exp` dù logout local | **Tùy hợp đồng revocation** | TTL, token type, user expectation và biện pháp bù |
| WAF 403 ngăn request với old session | **NOT_EVALUATED** | Chưa chứng minh server invalidation |
| SAST báo `none()` nhưng là API không liên quan session | **FP rule heuristic** | Xem AST/type và Spring config |
| Scanner không theo custom SSO callback | **Coverage/model gap**, có thể FN so với rule scope | Viết fixture và nâng model |
| Session registry/store không được kiểm tra ở cluster | **NEEDS_INVESTIGATION** | Có owner, môi trường và kịch bản |
| Phiên bị revoke nhưng backend cache vẫn cho phép quá contract | **TP nghi không nhất quán revocation** | So timestamp, cache TTL và policy |

**Một finding bảo mật** là kết luận về hành vi sai so với chính sách được chứng minh. **Scan error** (session hết hạn, token động sai, WAF block, TLS lỗi) là **lỗi setup/coverage**, không được gắn thành true negative chỉ vì không tái hiện được.

### 14.2. Học từ FP/FN để cải thiện quy tắc

Một rule Semgrep tìm lời gọi `sessionFixation.none()` có thể:

- **FP** nếu lời gọi `none()` thuộc một DSL không liên quan phiên.
- **FN** nếu session fixation protection bị vô hiệu trong file config khác, custom auth flow hoặc thư viện mà rule không mô hình hóa.
- **Coverage gap** nếu Java source bị ignore hoặc scanner parser lỗi.

Chu trình xử lý:

1. Chốt finding/scan ID, commit, rule version, session architecture.
2. Xác minh cơ chế login/logout ở code và runtime test.
3. Với **TP**, sửa code/config, thêm positive regression của bug.
4. Với **FP**, cập nhật ngữ cảnh rule/model, thêm negative fixture.
5. Với **FN**, thêm positive fixture cho biến thể bị bỏ sót, mở rộng rule/model trong phạm vi engine hỗ trợ.
6. Giữ ca chưa có bằng chứng ở `NEEDS_INVESTIGATION`; không ép mọi kết quả thành TP/FP.
7. So sánh phiên bản rule cũ/mới trên cùng bộ fixture, theo dõi thời gian quét và phạm vi.

Không đặt một rule heuristic làm cổng chặn toàn bộ CI nếu chưa có precision phù hợp và review.

### 14.3. Mẫu hồ sơ kiểm chứng đã che bí mật

~~~yaml
# Mẫu giả định, không phải cấu hình ZAP.
session_validation:
  id: "BROWSER-SESSION-007"
  environment: "authorized-staging"
  app_commit: "abc1234"
  auth_architecture: "server-side-session-cookie"
  role: "fixture-user-A"
  test_case: "LOGOUT-02"
  session_id_values_stored: false
  baseline:
    authenticated_api_access: "PASS"
  action:
    logout_method: "POST"
    csrf_applied: true
  observation:
    prior_session_authorized_after_logout: false
    app_response_verified: true
    sso_reauthentication_excluded: true
  verdict: "PASS_FOR_THIS_TEST_CASE"
  coverage_note: "other devices not tested"
  evidence_ref: "REDACTED-TEST-RUN-007"
  reviewer: "AppSec + application owner"
  cleanup: "test session revoked"
~~~

**Các giá trị trên chỉ minh họa**, không phải một phát hiện đã xác minh ở hệ thống thật. Trong báo cáo thực tế, chỉ đánh dấu `PASS` sau khi đã có bằng chứng; không ghi cookie/token thô, authorization header, refresh token, session store secret hoặc payload PII.

## 15. Tích hợp kiểm thử phiên vào CI/CD

Một hệ thống tốt có **nhiều lớp kiểm tra**, không phó mặc toàn bộ cho ZAP hoặc chỉ cho một rule SAST.

### 15.1. Một quy trình điển hình

~~~mermaid
flowchart TD
    A["PR thay auth/session/logout/token policy"] --> B["SAST: Spring filter, cookie config, unsafe token flow"]
    B --> C["Unit tests: auth boundary và policy"]
    C --> D["Integration tests: ID rotation, logout, timeout, revoke"]
    D --> E{"Test positive + negative pass?"}
    E -->|Không| F["Dừng merge; triage setup hay security regression"]
    E -->|Có| G["Deploy staging đúng build với account test"]
    G --> H["DAST ZAP/browser trong scope đã duyệt"]
    H --> I{"Baseline, phiên và phạm vi hợp lệ?"}
    I -->|Không| J["TEST_INCOMPLETE; không suy an toàn"]
    I -->|Có| K["Review findings, cache/SSO khác biệt, redacted evidence"]
    K --> L["Áp dụng policy release, lưu test matrix & owner"]
    J --> L
~~~

### 15.2. Quality gate cần hai chiều

| Chiều | Câu hỏi | Khi nào cần dừng/điều tra |
| --- | --- | --- |
| **Test execution quality** | Login hợp lệ? Session/fixture đúng? ZAP tới được API? | Baseline fail, WAF/infra/CSRF/SSO flow không hợp lệ |
| **Security result** | ID cũ có quyền sau auth/logout? Có lộ session? | Test có bằng chứng không đạt contract |
| **Coverage** | Đã thử các auth flows và session stores quan trọng chưa? | Bỏ sót SSO callback, cluster hoặc JWT refresh logic |
| **Regression** | Test cũ vẫn pass sau framework/config update? | Mất positive/negative fixture |
| **Governance** | Có owner, phê duyệt, redaction và cleanup? | Không có quyền, thiếu rollback hoặc ghi bí mật |

Một job ZAP hoàn tất với **0 findings** có thể chỉ chứng minh nó quét được trang login. Ngược lại, integration tests pass ở một node chưa chứng minh logout lan tới toàn bộ cluster.

### 15.3. Policy minh họa cho pipeline

~~~yaml
# Định dạng khái niệm, không phải file cấu hình ZAP/Spring có thể chạy ngay.
session_security_gate:
  environment: "authorized-staging"
  require_valid_authentication_baseline: true
  check_session_rotation_on_authentication: true
  check_old_session_unauthorized_after_login: true
  check_old_session_unauthorized_after_logout: true
  check_timeouts_per_application_policy: true
  check_global_revocation_if_feature_exists: true
  check_token_revocation_according_to_architecture: true
  fail_on_critical_coverage_gap: true
  store_raw_session_tokens: false
  require_owner_review_for_exceptions: true
~~~

Các trường là **đề xuất về mặt quản trị**. Job thực tế cần triển khai với framework test, biến môi trường, secret store và ứng dụng cụ thể, không copy YAML này vào ZAP rồi coi đã bật kiểm thử.

### 15.4. Đo độ bao phủ đúng với planned scope

Ví dụ có 12 testcase được chấp thuận:

| Nhóm | Số testcase |
| --- | ---: |
| Đã chạy đúng precondition và có kết luận | 8 |
| Lỗi setup login/session | 1 |
| WAF/rate limit/hạ tầng ngăn | 1 |
| SSO/global logout chưa có môi trường | 1 |
| Thử nghiệm trên thiết bị ngoài scope | 1 |
| **Tổng** | **12** |

Tỷ lệ **valid execution coverage** trong tập đã lập kế hoạch là:

\[
\frac{8}{12}\times 100\%\approx 66{,}7\%.
\]

Đây chỉ là số liệu **minh họa**. Nếu cả 8 ca được đánh giá không thấy lỗi, không thể báo “mọi session đều an toàn”: còn 4 ca chưa đánh giá và tập kiểm thử có thể chưa bao phủ toàn bộ giao thức/thiết bị.

Ngoài số ca, cần ghi **mức rủi ro của gap**. Một testcase “ID cũ còn quyền sau logout” chưa được chạy có thể quan trọng hơn vài kiểm tra flag cookie ít rủi ro.

### 15.5. Phiên bản và rollback

Khi nâng cấp Spring Security, Spring Session, browser automation, ZAP hoặc gateway:

- Chạy lại fixture login/logout/SSO và test session store phân tán.
- Ghi version của session strategy, cookie serializer và IdP integration.
- Kiểm tra behavior có thay đổi do cookie flags, SameSite, CSRF handler hoặc session ID policy.
- So sánh cùng code/build và cùng thời điểm cấu hình có hiệu lực.
- Có rollback/incident playbook nếu người dùng bị logout nhầm hàng loạt hoặc session cũ không được thu hồi.

Không tự động “update expected” chỉ vì test đổi kết quả sau nâng cấp; phải xem đó là **thay đổi hợp lệ, regression bảo mật hay lỗi môi trường**.

## 16. Tình huống thực hành

### Tình huống A — Cookie trước và sau login giống nhau

Ứng dụng Java dùng cookie `JSESSIONID`. Trong tài khoản staging test, cùng một giá trị cookie xuất hiện ở trang login và sau login, và server session record tương ứng đổi thành authenticated. Không tìm thấy logic rotation khác.

**Câu hỏi:** có thể kết luận ngay một lỗ hổng khai thác được không? Bước tiếp theo là gì?

**Gợi ý:** đây là **dấu hiệu đáng lo về session fixation protection** trong mô hình server-side session. Cần xem security filter/session strategy, xác minh ID cũ có thừa hưởng quyền và khả năng một ID có trước login có thể bị biết/kiểm soát theo threat model. Không tự thử đặt cookie cho người khác hoặc báo exploitability khi thiếu bằng chứng.

### Tình huống B — Session ID đổi nhưng cookie cũ vẫn vào API

Sau login, browser nhận ID mới. Trong integration fixture được cấp phép, yêu cầu bằng ID anonymous trước login lại nhận được dữ liệu tài khoản đã login.

**Câu hỏi:** rotate đã đủ chưa?

**Gợi ý:** chưa. **ID cũ không được thừa hưởng quyền authenticated**. Cần xem session store, alias ID cũ, cache hoặc custom security context, rồi thêm negative regression.

### Tình huống C — Logout chỉ xóa localStorage

Một SPA xóa tên user và token trong localStorage khi nhấn Logout, nhưng API của ứng dụng vẫn chấp nhận cookie phiên cũ do browser tự gửi.

**Câu hỏi:** rủi ro nằm ở đâu?

**Gợi ý:** logout phía client không hủy credential server-side. Phải invalidation hoặc revoke phiên phù hợp và xóa cookie đúng scope; thêm testcase API mới sau logout.

### Tình huống D — Nút Back vẫn hiện hóa đơn

Sau logout, nút Back hiển thị trang hóa đơn cũ; khi refresh trang, server chuyển về login và API dữ liệu không trả nội dung.

**Câu hỏi:** có khẳng định session invalidation thất bại không?

**Gợi ý:** không. Đây có thể là browser bfcache/SPA cache, cần phân tích **privacy/caching** và policy của dữ liệu nhạy cảm. Server có vẻ đã từ chối request mới; hai thuộc tính cần ghi riêng.

### Tình huống E — Spring Security dùng `sessionFixation.none()`

Một PR thêm `none()` vì test browser cũ giả định cookie không đổi. Web app có login session cookie và không có giải pháp thay thế.

**Câu hỏi:** nên sửa test hay cấu hình?

**Gợi ý:** không làm suy yếu phòng vệ để giữ test xanh. Khôi phục session fixation protection thích hợp, sửa test để **kiểm tra** đổi ID và old-ID denial theo contract. Review toàn bộ auth flows.

### Tình huống F — JWT sau logout vẫn còn hiệu lực trong TTL

Ứng dụng dùng access token JWT có TTL 5 phút, refresh token bị revoke khi logout. Sau logout, một request test dùng access token cũ trong vài phút vẫn được API chấp nhận.

**Câu hỏi:** verdict là gì?

**Gợi ý:** cần đối chiếu **chính sách revocation của access token**. Nếu hệ thống chỉ cam kết thu hồi refresh token và chấp nhận TTL ngắn của access token, đây là hành vi được thiết kế nhưng cần đánh giá rủi ro; nếu cam kết thu hồi tức thì, có thể là lỗi. Không gộp hai loại token.

### Tình huống G — Đăng nhập lại qua SSO không cần mật khẩu

User logout khỏi ứng dụng A, rồi bấm Login lại và ngay lập tức thấy dashboard. Test runner báo “logout không hoạt động”.

**Câu hỏi:** nhận định này có đủ bằng chứng không?

**Gợi ý:** chưa. Session local A có thể đã bị hủy và **IdP vẫn còn SSO session**, tạo local session mới. So credential/session context cũ, luồng IdP redirect và policy logout; không kết luận chỉ từ UX.

### Tình huống H — Logout một tab, tab khác còn dữ liệu trên màn hình

Tab 1 logout, tab 2 vẫn hiển thị bảng từ memory nhưng mọi fetch mới đều nhận 401.

**Câu hỏi:** cần báo lỗi nào?

**Gợi ý:** server-side invalidation có thể đã hoạt động; xem thêm rủi ro **nội dung nhạy cảm còn hiển thị/cache** và UX sync giữa tab theo policy. Không nói server tiếp tục cấp quyền chỉ vì DOM chưa đổi.

### Tình huống I — Cookie trùng tên nhưng khác Path

Hệ thống có hai cookie cùng tên `SESSION`, một ở `Path=/` và một ở `Path=/app`. Logout chỉ phát lệnh xóa cookie thứ nhất.

**Câu hỏi:** điều gì cần kiểm tra?

**Gợi ý:** cookie thứ hai có thể vẫn được gửi tới `/app`. Xem cookie nào ứng dụng thực sự dùng, cách chọn/ưu tiên cookie, Domain/Path và **server-side invalidation**. Không tự cho rằng cookie thứ hai có quyền nếu chưa có bằng chứng.

### Tình huống J — Cluster có session store nhưng logout không nhất quán

Trong staging hai node, logout được chấp nhận tại node A; một request mới với chính session test cũ tới node B đôi khi vẫn đọc được dữ liệu bảo vệ.

**Câu hỏi:** hướng điều tra và biện pháp gì?

**Gợi ý:** xác minh session store invalidation, cache, replication delay, sticky sessions, timestamp và auth context tại node B. Nếu hành vi vượt hợp đồng, ghi finding và có integration regression đa node. Không gửi nhiều request gây tải để “ép” tái hiện.

### Tình huống K — 403 sau logout do WAF

Sau logout, request với session cũ nhận 403. WAF event log cho biết yêu cầu bị chặn ở edge trước khi ứng dụng nhận được.

**Câu hỏi:** có thể đánh dấu logout invalidation PASS không?

**Gợi ý:** không. Trường hợp này **NOT_EVALUATED_AT_APPLICATION**. Cần phương án kiểm thử được phép để xác minh server-side invalidation hoặc integration test trong môi trường chuẩn, không né WAF production.

## 17. Checklist rà soát session fixation, reuse và logout

### Xác định mô hình và phạm vi

- [ ] Có ROE, môi trường thử, commit/build và tài khoản fixture được cấp quyền.
- [ ] Đã phân biệt server-side cookie session, bearer/JWT, refresh token, SSO/IdP session.
- [ ] Có chính sách timeout, concurrent sessions, logout current/global và quyền nâng cao.
- [ ] Không lưu cookie, access/refresh token hoặc session ID thô trong ticket, log, fixture.
- [ ] Browser profiles/session jars được cách ly, tránh lẫn người dùng test.

### Cookie và vòng đời

- [ ] Đã xem `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` phù hợp threat model.
- [ ] Không nhầm cookie khó đoán hoặc `SameSite` với session fixation protection.
- [ ] Có kiểm tra login thành công tạo/đổi credential theo kiến trúc.
- [ ] ID anonymous cũ không được nâng thành credential authenticated.
- [ ] Có review bước privilege elevation/MFA và phiên sau khi nâng quyền.
- [ ] Session timeout được server enforce, không chỉ dựa trên frontend timer.
- [ ] Cookie deletion nhắm đúng tên, domain/path và cơ chế cookie của framework.

### Logout và revocation

- [ ] Logout thật sự hủy quyền server-side của credential/phiên mục tiêu.
- [ ] Request mới bằng session cũ sau logout không được trả protected data.
- [ ] Có phân biệt browser cache/bfcache với quyền truy cập API mới.
- [ ] Local logout, logout all devices và IdP logout được test theo đúng chính sách.
- [ ] JWT access token và refresh token có test revocation/expiry riêng.
- [ ] Session store đa node, gateway cache và session registry được kiểm tra khi liên quan.
- [ ] Những request đang xử lý đồng thời và độ trễ revoke được diễn giải theo contract.

### SAST, DAST và CI/CD

- [ ] Semgrep/CodeQL được dùng để tìm các dấu hiệu phù hợp, không tự phán exploitability từ một pattern.
- [ ] Mỗi vấn đề đã xác minh có regression positive/negative theo auth boundary.
- [ ] DAST/ZAP chỉ kiểm tra credential thuộc phiên test đã được cấp phép.
- [ ] Không xem WAF/CSRF/rate limit/infra failure thành bằng chứng phiên đã bị hủy.
- [ ] Có baseline trước login/logout, kiểm tra response body và quyền thực tế.
- [ ] Chất lượng scan, coverage gaps và security findings được báo cáo tách riêng.
- [ ] Có owner, bằng chứng đã redacted, kế hoạch rollback và quy trình dọn session.

## Ghi nhớ

**Session fixation là vấn đề một định danh phiên có trước xác thực tiếp tục mang quyền sau khi đăng nhập; tái sử dụng cùng session trong các yêu cầu hợp lệ lại là hành vi bình thường.** Biện pháp quan trọng với web app cookie-session là **thay/ràng buộc lại định danh ở ranh giới xác thực**, bảo đảm ID cũ không có quyền, và **hủy phiên phía server** khi logout hoặc hết hạn theo chính sách. Các thuộc tính cookie `Secure`, `HttpOnly`, `SameSite` hỗ trợ giảm rủi ro nhưng **không thay thế rotation, authorization hay revocation**. Với JWT và SSO, cần phân biệt access token, refresh token, local session và IdP session để hiểu một lần “đăng xuất” thực sự thu hồi điều gì. Kết hợp code review/SAST (Semgrep, CodeQL), browser/ZAP trong phạm vi có phép và integration tests có positive–negative controls; luôn xác minh **quyền của credential cũ trên request mới**, chứ không chỉ nhìn trang login hay màu xanh của pipeline.
