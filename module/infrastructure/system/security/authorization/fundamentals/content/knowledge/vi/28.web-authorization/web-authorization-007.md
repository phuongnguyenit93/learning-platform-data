# CSRF liên quan authorization: khi trình duyệt gửi yêu cầu đúng quyền nhưng sai ý định

Lan đang đăng nhập trang quản trị của tenant `T1`. Lan có quyền `member:invite` và phiên đăng nhập được lưu bằng cookie. Trong một tab khác, Lan mở một trang bên ngoài có nội dung được thiết kế để khiến trình duyệt gửi yêu cầu `POST` tới API mời thành viên của `T1`. Nếu trình duyệt tự đính kèm cookie hợp lệ và server chỉ kiểm tra “Lan đã đăng nhập, Lan có role admin”, hành động có thể được thực hiện dù **Lan không hề chủ ý mời người đó**.

Đó là một ví dụ về **Cross-Site Request Forgery (CSRF)**: kẻ tấn công lợi dụng việc trình duyệt **tự gửi thông tin xác thực hoặc quyền truy cập gắn với phiên** đến một website mà nạn nhân đã đăng nhập, để tạo một request không mong muốn. CSRF không nhất thiết giả mạo mật khẩu hay phá chữ ký session. Nó khiến **một request có authentication đúng được dùng cho một hành động sai ý định**.

Bài **CSRF liên quan authorization** thuộc chương **Web authorization** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta phân tích CSRF trong mô hình **subject – action – resource – context**, phân biệt authentication với authorization, và áp dụng RBAC/ABAC, tenant/object policy, kiểm tra tại server, quản trị chính sách, audit và kiểm thử truy cập.

> **Thông điệp trọng tâm:** Kiểm tra RBAC/ABAC đúng vẫn có thể **PERMIT một yêu cầu CSRF** nếu nạn nhân vốn có quyền thao tác. CSRF defense bổ sung câu hỏi: **request thay đổi trạng thái này có đến từ luồng được ứng dụng chấp nhận và có bằng chứng chống giả mạo phù hợp không?** Hai lớp phải cùng được enforce ở server.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích điều kiện để CSRF xảy ra, vai trò của **ambient credentials** như session cookie và vì sao **authentication thành công không đủ**.
2. Phân biệt **CSRF**, **XSS**, **CORS**, **clickjacking**, **BOLA/IDOR** và lỗi **Broken Function-Level Authorization (BFLA)**.
3. Lựa chọn biện pháp phù hợp: **synchronizer CSRF token**, **signed double-submit cookie**, **SameSite**, **Origin/Referer validation**, **Fetch Metadata** và method/content-type policy.
4. Xây dựng một lớp chống CSRF **kết hợp** authorization theo action, tenant, resource và field cho web app.
5. Phân biệt API chỉ dùng bearer token ở `Authorization` header với API nhận credential tự đính kèm qua cookie; xác định rủi ro trong mô hình BFF và OAuth login.
6. Thiết kế luồng kiểm thử attack/defense, log không lộ token, xử lý các tuyến admin, GraphQL, bulk, upload và worker.

## 2. CSRF xảy ra như thế nào?

### 2.1. Ba điều kiện quan trọng

Một tình huống CSRF điển hình có:

1. **Nạn nhân đã có credential mà browser tự đính kèm** khi gọi website mục tiêu, chẳng hạn session cookie (trong phạm vi mà cookie policy cho phép).
2. **Website mục tiêu có endpoint gây tác động** hoặc có hành vi nhạy cảm mà attacker có thể kích hoạt qua navigation, form, một loại request trình duyệt cho phép, hay một đường tương đương.
3. **Server thiếu biện pháp phân biệt request hợp lệ với request do website khác kích hoạt**. Nó xem cookie hợp lệ và permission của nạn nhân là đủ.

Kẻ tấn công không cần biết giá trị cookie của Lan để thử gửi request: trong những điều kiện phù hợp, **trình duyệt của Lan tự gửi** cookie. Ngày nay, thuộc tính `SameSite` và các cơ chế browser khác có thể chặn nhiều dạng cross-site request, nhưng **không nên giả định chúng giải quyết toàn bộ tình huống**.

```mermaid
sequenceDiagram
  participant U as Lan (trình duyệt)
  participant A as Trang ngoài do attacker kiểm soát
  participant S as SaaS tenant T1
  U->>S: Đăng nhập hợp lệ
  S-->>U: Session cookie của SaaS
  U->>A: Mở trang ngoài
  A-->>U: Nội dung kích hoạt request tới SaaS
  Note over U,S: Cookie có thể tự đính kèm tùy SameSite và ngữ cảnh
  U->>S: Request thay đổi trạng thái với session cookie
  S->>S: Authentication = Lan
  S->>S: RBAC = Lan có quyền action
  alt Thiếu kiểm soát CSRF
    S-->>U: Side effect xảy ra ngoài ý định của Lan
  else Có kiểm soát CSRF và authorization
    S-->>U: Chặn nếu thiếu token/Origin hợp lệ hoặc sai quyền
  end
```

Lưu ý sơ đồ mô tả **khả năng** tùy cookie policy và browser, không có nghĩa mọi trang ngoài luôn ép được trình duyệt gửi cookie. Phải đánh giá thực tế `SameSite`, loại request, phương thức HTTP và các đường truy cập.

### 2.2. Ví dụ yêu cầu mời thành viên

Giả sử API được thiết kế kém:

```http
POST /tenants/T1/members/invitations HTTP/1.1
Cookie: session=<browser-session>
Content-Type: application/x-www-form-urlencoded

email=unwanted@example.test&role=editor
```

Một trang ngoài có thể cố khiến trình duyệt gửi form tương tự:

```html
<!-- Ví dụ minh họa trong môi trường thí nghiệm có kiểm soát.
     Việc cookie có đi kèm hay không phụ thuộc SameSite và browser. -->
<form action="https://app.example.test/tenants/T1/members/invitations"
      method="POST">
  <input type="hidden" name="email" value="unwanted@example.test">
  <input type="hidden" name="role" value="editor">
  <button type="submit">Gửi request</button>
</form>
```

Nếu endpoint nhận form này, cookie được gửi và server không kiểm tra CSRF, nó có thể xử lý request như một thao tác hợp lệ của Lan. Attacker không cần nhìn thấy **response** để gây một **side effect**. Đây là lý do không thể xem chính sách CORS chặn đọc response là giải pháp CSRF đầy đủ.

### 2.3. Vì sao RBAC vẫn có thể cho phép?

Giả sử bộ policy thông thường:

```text
Authentication: actor = Lan, session hợp lệ       -> PASS
RBAC: Lan có tenant_admin tại T1                  -> PASS
Action: member:invite                              -> PASS
Tenant: tài nguyên mời thành viên thuộc T1        -> PASS

Nếu không kiểm chứng nguồn/giao thức bảo vệ request:
=> Có thể PERMIT hành động ngoài ý định người dùng.
```

RBAC không nhất thiết sai: Lan **thực sự có quyền mời thành viên**. Lỗi nằm ở việc server chấp nhận một request state-changing **được khởi phát xuyên site mà không có bằng chứng chống giả mạo cần thiết**. Ngược lại, CSRF token hợp lệ cũng **không** cấp quyền `member:invite` cho viewer; server vẫn phải xét action, tenant và target.

## 3. CSRF so với những lỗ hổng web thường bị nhầm

| Khái niệm | Vấn đề gốc | Phòng vệ chính |
| --- | --- | --- |
| **CSRF** | Website khác khiến browser dùng credential tự đính kèm để gửi request ngoài ý định | CSRF token, Origin/Fetch Metadata, SameSite, session policy |
| **XSS** | Script trái phép chạy trong origin tin cậy của ứng dụng | Output encoding, sanitization, CSP, chống DOM injection |
| **CORS** | Browser có được cho JS của origin khác đọc response/gửi một số request cross-origin hay không | Cấu hình chia sẻ tài nguyên theo origin, **không thay CSRF protection** |
| **Clickjacking** | Người dùng bị lừa click trên giao diện bị nhúng/che | CSP `frame-ancestors`, anti-framing, UX safeguards |
| **BOLA/IDOR** | Đổi ID để truy cập object không có quyền | Kiểm tra object/tenant trên server |
| **BFLA** | Caller thực hiện function/API operation không được cấp | Kiểm tra permission theo action tại server |
| **Session fixation** | Attacker ép nạn nhân dùng session identifier do attacker điều khiển | Đổi session ID sau login, quản lý vòng đời session |

Các vấn đề này có thể kết hợp. Ví dụ CSRF ép một tenant admin gọi endpoint `role:assign`, trong khi endpoint ấy còn thiếu SoD, khiến thiệt hại lớn hơn. XSS chạy ở **chính origin được tin cậy** có thể đọc CSRF token xuất hiện trong DOM và gửi request hợp lệ; **CSRF token không sửa được XSS**.

### 3.1. Cross-origin và cross-site không đồng nghĩa

- **Origin** bao gồm **scheme + host + port**. `https://app.example.test` và `https://admin.example.test` là hai origin khác nhau.
- **Site** trong chính sách cookie hiện đại thường dựa trên **scheme và registrable domain**. Hai subdomain cùng domain, cùng scheme có thể là **same-site nhưng cross-origin**.
- `SameSite` ngăn một số request **cross-site**, nhưng không phải tấm chắn chống một trang **cùng site khác origin** đã bị chiếm hoặc không đáng tin.

Ví dụ một trang không đáng tin ở `https://blog.example.test` có thể được browser xem là same-site với `https://app.example.test`. Cookie `SameSite=Strict`/`Lax` có thể vẫn được đính kèm trong một số ngữ cảnh same-site. **Origin validation chính xác** và CSRF token vẫn có giá trị, nhất là khi có subdomain kém tin cậy.

### 3.2. CSRF thường không cần đọc response

Same-Origin Policy có thể ngăn script ở trang ngoài đọc nội dung response từ SaaS, nhưng request vẫn có thể **được gửi** dưới một số điều kiện: form submission, navigation và những request simple được browser hỗ trợ. Nếu mục tiêu là **đổi trạng thái**, không đọc được response không ngăn được hành vi.

### 3.3. Clickjacking và CSRF cần được kiểm soát riêng

Một nút nguy hiểm có thể bị lừa click bằng iframe, hoặc một form có thể bị gửi xuyên site mà không cần iframe. `frame-ancestors 'none'` giúp chống clickjacking nhưng không tự chứng minh form POST không phải CSRF. Các biện pháp chống lạm dụng giao diện và chống request giả mạo phải được phối hợp, không thay nhau.

## 4. Cookie, session và cơ chế ambient credentials

### 4.1. Browser gửi cookie theo phạm vi, không theo ý định người dùng

Cookie được browser quản lý bởi domain/path, scheme/Secure, SameSite và nhiều quy tắc khác. Nếu request đáp ứng điều kiện browser, cookie có thể được đính kèm **dù request do trang ngoài khởi tạo**.

Một cấu hình cookie session dạng minh họa:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Ý nghĩa:

- `Secure`: cookie chỉ được gửi qua kết nối bảo mật phù hợp.
- `HttpOnly`: JavaScript trên trang không thể đọc cookie qua `document.cookie`, nhưng JS có thể vẫn gửi request dùng cookie tự đính kèm.
- `SameSite=Lax`: hạn chế nhiều cross-site request, nhưng vẫn có các trường hợp cookie được gửi, ví dụ top-level navigation dùng method an toàn theo quy tắc browser.
- Tiền tố `__Host-`: yêu cầu cookie có `Secure`, `Path=/` và **không có `Domain`**, giúp giảm một số rủi ro phạm vi cookie/subdomain.

Cookie ở ví dụ là **session identifier**, không phải bản thân authorization policy. Khi server nhận session cookie hợp lệ, vẫn phải kiểm tra principal, action, tenant, object và CSRF nếu request thuộc phạm vi bảo vệ.

### 4.2. `SameSite=Strict`, `Lax` và `None`

| Cấu hình | Ý nghĩa khái quát | Điểm cần lưu ý |
| --- | --- | --- |
| `SameSite=Strict` | Hạn chế gửi cookie trong ngữ cảnh cross-site mạnh nhất trong ba lựa chọn | Có thể ảnh hưởng luồng navigation từ site khác; **same-site khác origin** vẫn là rủi ro |
| `SameSite=Lax` | Cho phép một số top-level navigation cross-site với safe methods | Không thay thế kiểm tra CSRF cho toàn bộ web flow |
| `SameSite=None; Secure` | Cho phép gửi cookie cross-site theo điều kiện browser/chính sách third-party cookie | Nguy cơ CSRF lớn hơn nếu thiếu token/Origin; cần HTTPS |
| Không khai báo `SameSite` | Browser có thể áp default khác nhau | Không dựa vào default; có khác biệt tương thích và cơ chế Lax mặc định |

**Quan trọng:** Một số browser có biến thể mặc định “Lax” cho cookie **không khai báo** SameSite và ngoại lệ tạm thời cho một số top-level POST mới được tạo. Vì vậy cần **khai báo SameSite tường minh** và **không chọn nó làm phòng vệ duy nhất**.

### 4.3. Cookie session và Authorization Bearer header khác nhau

```text
Cookie session:
  Browser tự gắn cookie khi request khớp quy tắc cookie.
  -> Rủi ro CSRF nếu server chấp nhận request không có anti-CSRF.

Access token được JS/client chủ động gắn vào Authorization header:
  Trang ngoài không tự có token để tạo đúng header.
  -> CSRF cổ điển ít áp dụng hơn nếu KHÔNG có credential ambient.
  -> Vẫn phải chống XSS, token theft, BOLA/BFLA và CORS sai.

BFF dùng cookie phiên ở browser, bearer access token nằm ở server:
  Browser vẫn gửi cookie tới BFF.
  -> BFF endpoint dùng cookie vẫn cần CSRF defense.
```

Không kết luận “API dùng bearer nên không bao giờ có CSRF” nếu cùng endpoint còn nhận cookie, HTTP authentication tự động, mTLS client authentication, hoặc server trao bearer quyền từ phiên cookie. Hãy kiểm tra **credential thực tế được browser tự gửi** trong từng đường xử lý.

### 4.4. HTTP method không phải chứng cứ an toàn

Theo semantics HTTP, `GET`, `HEAD` và các safe method không được thiết kế để gây thay đổi trạng thái nghiệp vụ. Nếu API `GET /users/delete?id=42` thực sự xóa user, trang ngoài có thể kích hoạt qua navigation hoặc tài nguyên nhúng tùy browser/cookie policy. **Không triển khai state-changing operation ở GET**.

Ngược lại, `POST` không tự có anti-CSRF: HTML form có thể gửi POST với một số `Content-Type` phổ biến. `PUT/PATCH/DELETE` hoặc JSON content type có thể buộc browser thực hiện preflight trong một số kịch bản, nhưng không được coi là biện pháp duy nhất thay CSRF token và xác minh origin.

## 5. Xây dựng chính sách chống CSRF nhiều lớp

Mô hình đề xuất:

```text
Nếu request dùng browser credentials tự đính kèm
và operation có state change hoặc rủi ro đáng kể:

  1. Xác thực session và kiểm tra state hiện hành.
  2. Kiểm chứng request origin/Fetch Metadata theo policy.
  3. Kiểm chứng CSRF proof/token có ràng buộc phù hợp.
  4. Validate method, Content-Type và input schema.
  5. Xác định subject, action, tenant/resource từ server.
  6. Đánh giá RBAC/ABAC/ACL và obligation.
  7. Chỉ thực thi nếu TẤT CẢ điều kiện đạt.

Nếu thiếu một bằng chứng CSRF bắt buộc => DENY.
Nếu thiếu permission nghiệp vụ => DENY, dù CSRF token đúng.
```

### 5.1. Hai lớp quyết định độc lập

```mermaid
flowchart TD
    R[Request dùng cookie tới web API] --> A[Authentication session hợp lệ?]
    A -->|Không| X[Chặn]
    A -->|Có| C[CSRF proof/Origin/Fetch Metadata đạt?]
    C -->|Không| X
    C -->|Có| P[Permission: subject action resource context]
    P -->|Không| X
    P -->|Có| E[Validate và thực thi có điều kiện]
    E --> L[Audit kết quả]
```

Một request **có token CSRF hợp lệ** nhưng actor chỉ là `viewer` không được mời thành viên. Một request **từ tenant admin hợp lệ** nhưng bị kích hoạt xuyên site thiếu CSRF proof cũng phải bị chặn. Không dùng phép `OR` giữa hai lớp.

### 5.2. Các endpoint nào cần bảo vệ?

| Loại endpoint | Rủi ro | Hướng kiểm soát |
| --- | --- | --- |
| POST/PATCH/PUT/DELETE dùng cookie | Thay đổi dữ liệu hoặc quyền | Anti-CSRF + business authorization |
| Mời user, gán role, xóa tài khoản | Privilege escalation, thay đổi security settings | Anti-CSRF + action/tenant/SoD + MFA/approval nếu cần |
| Chuyển tiền, đổi email, reset MFA | Tác động lớn dù user có quyền | Anti-CSRF + reauthentication/step-up và workflow chuyên biệt |
| Login/logout với cookie | Login CSRF, logout cưỡng bức | Token/Origin, OAuth state và chính sách phiên phù hợp |
| GET/HEAD chỉ đọc | Bình thường không gây side effect | Bảo đảm thực sự safe, kiểm tra read authorization |
| GraphQL mutation qua POST | Tạo side effect bên trong query/mutation | Áp anti-CSRF cho HTTP request và action policy tại resolver |
| Upload/form legacy | Form có thể cross-site submit | Anti-CSRF, origin, validation và upload policy |
| Server-to-server webhook không cookie | Không phải browser session riding điển hình | Signature/mTLS/service authorization; không miễn bảo mật |

**Không miễn CSRF bằng điều kiện role admin**: đó thường là nhóm tài khoản gây thiệt hại lớn nhất khi bị ép request. Các ngoại lệ endpoint phải dựa vào **threat model/credential transport đã được review**, không dựa vào tính thuận tiện.

## 6. Synchronizer CSRF token: cơ chế gắn với session server

**Synchronizer Token Pattern** là lựa chọn rõ ràng cho ứng dụng có **session được lưu ở server**. Server tạo một giá trị ngẫu nhiên khó đoán gắn với session, trả cho trang hợp lệ và yêu cầu mọi thao tác nhạy cảm trình lại qua một trường form hoặc custom header. Trang ngoài **không thể tự đoán token** và thông thường không đọc được token được cung cấp qua phản hồi same-origin.

### 6.1. Vòng đời token

1. User đăng nhập, server tạo hoặc **regenerate session identifier** để hạn chế session fixation.
2. Server tạo CSRF token ngẫu nhiên bằng CSPRNG, ví dụ 32 byte, gắn với session vừa tạo.
3. Khi render trang/form hợp lệ, server xuất token vào hidden input hoặc meta field; với SPA/BFF có thể cung cấp qua endpoint same-origin có `Cache-Control: no-store`.
4. Request POST/PATCH/DELETE trình token ở `X-CSRF-Token` hoặc form field được server chấp nhận.
5. Server tra token **kỳ vọng ở session đang được xác thực** và so sánh an toàn. Không có token, token sai hoặc session khác thì chặn **trước side effect**.
6. Session hết hạn/thu hồi thì token không còn dùng được; rotate token khi thay session hoặc theo chính sách.

```mermaid
sequenceDiagram
  participant B as Browser cùng origin
  participant S as Web server
  B->>S: GET /settings (cookie session)
  S->>S: Đảm bảo CSRF token ngẫu nhiên gắn session
  S-->>B: HTML form chứa csrfToken
  B->>S: POST /settings (cookie + csrfToken)
  S->>S: Xác thực session, Origin, token
  S->>S: Authorization cho action và resource
  alt Tất cả điều kiện đạt
    S-->>B: Thay đổi được commit
  else Thiếu bất kỳ điều kiện nào
    S-->>B: Chặn, không side effect
  end
```

### 6.2. Ví dụ form và request AJAX

```html
<!-- Server render: csrfToken từ session, escape HTML đúng cách. -->
<form method="POST" action="/tenants/T1/documents/D42/rename">
  <input type="hidden" name="csrfToken" value="{{csrfToken}}">
  <input type="text" name="title" maxlength="120">
  <button type="submit">Đổi tên</button>
</form>
```

Nếu dùng JavaScript ở trang hợp lệ, có thể đính kèm token qua header:

```js
// Chạy trong origin tin cậy; readCsrfTokenFromPage() lấy token do
// server cung cấp ở trang hiện tại, không tải từ domain khác.
const csrfToken = readCsrfTokenFromPage();
await fetch("/tenants/T1/documents/D42/rename", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken,
  },
  body: JSON.stringify({ title: "Kế hoạch mới" }),
});
```

**Hidden field hay custom header đều phải được kiểm tra ở server.** Custom header thường làm các form cross-site thông thường không thể giả lập cùng request; nếu server CORS lại cho phép mọi origin và credential đọc endpoint cấp token, tầng bảo vệ có thể bị phá.

### 6.3. TypeScript: kiểm chứng synchronizer token tại PEP

```ts
// Pseudocode TypeScript/Node; req.session là session được server
// xác thực và lưu ở server-side store, không phải JSON do client gửi.
import { randomBytes, timingSafeEqual } from "node:crypto";

type ServerSession = {
  id: string;
  subjectId: string;
  active: boolean;
  csrfToken: string | null;
};

function newCsrfToken(): string {
  return randomBytes(32).toString("base64url");
}

function getOrCreateCsrfToken(session: ServerSession): string {
  if (!session.csrfToken) session.csrfToken = newCsrfToken();
  // Session store phải lưu thay đổi trước khi token được dùng.
  return session.csrfToken;
}

function constantTimeTokenEqual(actual: unknown, expected: unknown): boolean {
  if (typeof actual !== "string" || typeof expected !== "string") return false;
  // Token ví dụ có 32 random bytes -> 43 ký tự Base64URL không padding.
  if (!/^[A-Za-z0-9_-]{43}$/.test(actual) ||
      !/^[A-Za-z0-9_-]{43}$/.test(expected)) return false;
  const a = Buffer.from(actual, "utf8");
  const b = Buffer.from(expected, "utf8");
  return a.length === b.length && timingSafeEqual(a, b);
}

function csrfTokenValid(
  session: ServerSession | null,
  providedToken: unknown,
): boolean {
  return session !== null && session.active &&
    constantTimeTokenEqual(providedToken, session.csrfToken);
}
```

**Giới hạn của ví dụ:** token là giá trị ngẫu nhiên lưu trong **session store tin cậy**; `getOrCreateCsrfToken()` không phải hàm được gọi để cấp token mới **ngay trước khi xác minh request sai**, vì làm vậy có thể phá logic vòng đời. Session phải được xác thực trước; không tạo session/token chỉ để cho request lạ vượt kiểm tra. Khi người dùng logout, đổi user hoặc session ID, cần vô hiệu token cũ theo hợp đồng.

So sánh constant-time giảm một số nguy cơ rò rỉ qua so sánh bí mật; điều quan trọng hơn vẫn là **token CSPRNG khó đoán, bind session, không rò qua bên ngoài**. Một CSRF token **không phải** access token hoặc permission nghiệp vụ, không nên đưa nó vào URL, access log, analytics, email hay domain khác.

### 6.4. Rotation và nhiều tab

Rotate CSRF token sau mỗi request có thể làm lỗi những form còn mở ở tab khác hoặc những request AJAX đang chạy song song. Một token gắn **session** và rotate khi login/logout/đổi session là mô hình hợp lý; với action cực nhạy cảm có thể cân nhắc token theo form/action hoặc one-time proof và xử lý concurrency/idempotency rõ ràng.

**Không biến token CSRF thành một lần xác thực đặc quyền**: đổi mật khẩu, gán role admin, tắt MFA hoặc chuyển tiền vẫn có thể cần step-up MFA, approval hoặc transaction signing độc lập.

## 7. Double-submit cookie: khi không lưu CSRF token ở server

Trong một số ứng dụng stateless, **double-submit cookie** có thể dùng hai kênh: browser lưu CSRF cookie, còn trang hợp lệ gửi cùng giá trị ở header/form. Server so sánh **đồng thời xác minh chữ ký và ràng buộc session** theo thiết kế.

### 7.1. Vì sao double-submit “naive” có rủi ro?

Mẫu đơn giản:

```text
csrfCookie == csrfHeader  => ALLOW
```

nếu hai giá trị đều do attacker có thể điều khiển thì không an toàn. Trong những cấu hình cookie/domain kém bảo vệ, một subdomain không đáng tin có thể **cookie injection**, khiến cả hai giá trị đều là giá trị do attacker chọn. Chỉ kiểm tra chúng bằng nhau, không ràng buộc session hay không có chữ ký tin cậy, sẽ làm cơ chế dễ bị qua mặt trong một số threat model.

### 7.2. Signed, session-bound double submit

Một thiết kế mạnh hơn:

1. Dùng cookie tên có tiền tố `__Host-` để hạn chế scope/injection, nếu browser hỗ trợ.
2. Tạo **nonce** bằng CSPRNG và tính **HMAC** bằng secret chỉ server biết, gắn nonce với một **session identifier có integrity**.
3. Phát token kết hợp nonce và MAC, ví dụ `nonce.mac` (không chứa session ID thô).
4. Client gửi token lại ở header/form cùng cookie; server kiểm tra cả equality và **HMAC session-bound** với phép so sánh an toàn.
5. Token mất hiệu lực khi session đổi/thu hồi, hoặc hết hiệu lực theo chính sách. Key rotation phải có chiến lược rõ.

```text
nonce = random(32 bytes)
mac = HMAC(serverSecret, lengthPrefixed(sessionId) || nonce)
csrfToken = encode(nonce) + "." + encode(mac)

Request:
  cookie "__Host-csrf" = csrfToken
  header "X-CSRF-Token" = csrfToken

Server:
  verify trusted session
  verify cookie == header
  recompute HMAC using THAT session
  compare MAC in constant time
  -> chỉ đạt điều kiện CSRF, còn phải kiểm tra authorization
```

Đây là **mô tả thuật toán**, không phải mã mật mã production. Cần dùng thư viện/framework đã được kiểm toán, cẩn thận encoding, domain/cookie attributes, key rotation, session binding và nguồn nonce. Cookie CSRF có thể cần JS đọc để đặt header, nên `HttpOnly` của **CSRF cookie** tùy thiết kế; cookie **session xác thực** vẫn cần `HttpOnly`. **XSS cùng origin vẫn có thể đánh bại cả synchronizer và double-submit token** bằng cách gửi request hợp lệ trong phiên.

### 7.3. Chọn mẫu nào?

| Kiến trúc | Lựa chọn ưu tiên thường hợp lý | Lưu ý |
| --- | --- | --- |
| Server-rendered web + session store | **Synchronizer token** | Đơn giản để ràng buộc session |
| SPA/BFF + session store | Synchronizer token qua page hoặc endpoint same-origin | Endpoint cấp token không bị cache/đọc cross-origin |
| Stateless web session phù hợp | **Signed, session-bound double submit** | Không dùng random cookie == header thiếu integrity |
| API bearer-only, không ambient credential | Không cần cơ chế CSRF truyền thống cho request bearer-only thuần túy | Vẫn chống token theft, XSS, replay, sai CORS |
| Endpoint hỗ trợ cả cookie và bearer | Áp policy theo **cơ chế credential thực được chấp nhận** | Không bỏ qua CSRF chỉ vì header token có thể tồn tại |

## 8. Origin, Referer và Fetch Metadata: phòng vệ bổ sung

Token CSRF là một cơ chế chính ở nhiều web app. Các tín hiệu browser khác giúp **chặn sớm** và tăng khả năng chống sai cấu hình.

### 8.1. Kiểm tra Origin chính xác

Khi browser gửi header `Origin`, server có thể so với **origin cho phép được cấu hình trước**, ví dụ `https://app.example.test`. Không so chuỗi bằng cách chỉ kiểm tra chứa `example.test` hoặc kết thúc bằng một suffix thiếu ranh giới, vì `evil-example.test` hay một subdomain không đáng tin có thể lọt qua.

```text
Allowed Origin: https://app.example.test

Origin: https://app.example.test       -> có thể hợp lệ
Origin: https://evil.example.test      -> không tự hợp lệ
Origin: https://app.example.test.evil  -> không hợp lệ
Origin: http://app.example.test        -> không hợp lệ với HTTPS origin
Origin: null                           -> cần chính sách riêng; thường deny
```

So sánh origin theo scheme/host/port đã parse/canonicalize, với danh sách **cấu hình cố định** cho môi trường. Đừng tạo expected origin trực tiếp từ header `Host` hoặc `X-Forwarded-Host` chưa xác minh, vì attacker có thể thao túng host nếu reverse proxy cấu hình sai.

### 8.2. Nếu không có Origin thì sao?

Một số browser/legacy flow có thể không gửi `Origin` ở mọi loại request. Server có thể dùng `Referer` hợp lệ làm nguồn dự phòng nếu chính sách cho phép, nhưng:

- Không có cả hai header **không đồng nghĩa an toàn**.
- Header `Referer` có thể bị giảm thông tin bởi privacy/referrer policy.
- Native client và server-to-server không nhất thiết gửi các browser headers, nên cần **authentication/authorization transport riêng**, không miễn toàn hệ thống.
- Với admin/money/security-setting endpoint nhạy cảm, nên **fail closed** khi không xác minh được tín hiệu bắt buộc theo contract.

### 8.3. Fetch Metadata headers

Browser hiện đại có thể gửi các header như:

```http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
```

`Sec-Fetch-Site` có các giá trị thường gặp `same-origin`, `same-site`, `cross-site`, `none`. Một policy có thể **chặn cross-site requests tới endpoint unsafe**, trong khi xử lý `same-origin` và `none` phù hợp với luồng hợp lệ.

**Không xem `same-site` là đáng tin tuyệt đối** vì subdomain cùng site có thể bị chiếm; CSRF token/Origin exact check tiếp tục cần thiết. Các header Fetch Metadata cũng có thể thiếu ở client cũ, không phải dữ liệu cấp quyền thay cho session/tenant/object policy.

### 8.4. Content-Type và custom header

API JSON có thể chỉ chấp nhận `Content-Type: application/json` và header CSRF riêng. Điều này giảm khả năng form HTML gửi request tương thích, vì cross-origin request với một số custom header hoặc content type không-simple thường cần CORS preflight.

Tuy vậy:

1. Một endpoint legacy chấp nhận `application/x-www-form-urlencoded`, `multipart/form-data` hoặc `text/plain` có thể bị gửi form.
2. Method override như `_method=DELETE` trên POST phải chịu cùng policy.
3. Preflight/CORS chặn đọc hoặc một số dạng gửi từ browser, không ngăn mọi form/navigation.
4. Nếu CORS cho phép origin xấu và credential, JS ở origin ấy có thể tương tác sâu hơn.
5. Parser fallback hoặc content-type sniffing sai có thể khiến API JSON nhận payload “simple” trái dự kiến.

**Strict content type + custom header là defense in depth, không thay thế bộ kiểm tra CSRF đáng tin cậy.**

## 9. CORS và SameSite phải khớp với kiến trúc web

### 9.1. Một cấu hình CORS không an toàn

```text
Request Origin: https://attacker.example
Server trả:
  Access-Control-Allow-Origin: https://attacker.example
  Access-Control-Allow-Credentials: true
```

Nếu server **phản chiếu bất kỳ Origin** nào mà vẫn bật credential, JavaScript của trang ngoài có thể được browser cho phép đọc response và tương tác với API credentialed trong các tình huống cookie policy cho phép. CORS wildcard `*` cũng không phải cách hợp lệ để cho phép browser đọc response credentialed theo quy tắc CORS, nhưng **cấm wildcard không đủ** nếu server reflect origin tùy ý.

### 9.2. Khi thật sự cần frontend khác origin

Một ứng dụng có frontend `https://console.example.test` và API `https://api.example.test` phải định nghĩa:

- **Origin allowlist chính xác** theo môi trường, không dùng suffix wildcard không kiểm soát.
- `credentials` có cần thiết không? Nếu không, **không bật** credentialed requests.
- Cookie `SameSite`, `Secure`, `Domain` và scope phù hợp. Hai subdomain cùng site vẫn là **cross-origin**, yêu cầu CORS nếu dùng JS fetch tới API.
- Cách cấp token CSRF qua frontend tin cậy, không để domain khác đọc được.
- Origin, token/session và permission trên từng operation vẫn kiểm tra ở server.

Không dùng “CORS configured” như một checklist thay cho “CSRF controlled”.

### 9.3. Vì sao SameSite và CSRF token cùng tồn tại?

SameSite là một **chính sách browser/cookie**; CSRF token là một **bằng chứng ứng dụng kiểm tra tại server**. SameSite có thể giảm số request attacker khiến browser đính kèm cookie; token giúp server từ chối request không có secret hợp lệ ngay cả khi cookie đi kèm. Origin/Fetch Metadata tiếp tục cung cấp tín hiệu độc lập để chặn cross-site và hỗ trợ giám sát.

## 10. TypeScript: tích hợp anti-CSRF và authorization tại server

Ví dụ xây dựng một endpoint **mời thành viên tenant**. Client có session cookie và role `tenant_admin` trong tenant `T1`. API phải **đồng thời** có CSRF proof hợp lệ và quyết định authorization theo tenant/role/target.

### 10.1. Middleware chống CSRF cho session-cookie endpoints

```ts
// Mã giả Express-like. Session được xác thực/lấy từ server store
// trước middleware này; constantTimeTokenEqual() định nghĩa ở mục 6.
const TRUSTED_WEB_ORIGIN = "https://app.example.test";
const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function requestOriginAllowed(req: Request): boolean {
  const origin = req.get("Origin");
  if (origin !== undefined) {
    try {
      return new URL(origin).origin === TRUSTED_WEB_ORIGIN;
    } catch {
      return false;
    }
  }
  // Chính sách minh họa: chấp nhận Referer hợp lệ nếu thiếu Origin.
  const referer = req.get("Referer");
  if (!referer) return false;
  try {
    return new URL(referer).origin === TRUSTED_WEB_ORIGIN;
  } catch {
    return false;
  }
}

function browserCsrfGuard(req: Request, res: Response, next: NextFunction) {
  if (!UNSAFE_METHODS.has(req.method)) return next();
  // Không bypass vì user có role admin hoặc vì cookie session "hợp lệ".
  const session = req.session as ServerSession | null;
  if (!session?.active || !req.auth?.authenticated ||
      session.subjectId !== req.auth.subjectId) {
    return res.sendStatus(401);
  }

  if (req.get("Sec-Fetch-Site") === "cross-site") {
    return res.sendStatus(403);
  }
  if (!requestOriginAllowed(req)) {
    return res.sendStatus(403);
  }
  const submittedToken = req.get("X-CSRF-Token");
  if (!csrfTokenValid(session, submittedToken)) {
    return res.sendStatus(403);
  }
  return next();
}
```

**Đây là policy nghiêm ngặt cho web app một origin.** Nó có thể chủ động từ chối request POST từ bookmark, browser/client cũ hoặc form không gửi Origin/Referer. Nếu sản phẩm cần những luồng này, phải **thiết kế ngoại lệ có kiểm chứng và thử nghiệm riêng**, không nới toàn bộ middleware. Với form HTML, có thể đọc `csrfToken` từ body **sau parser an toàn**, nhưng không nên cho browser gửi token qua URL.

Ngoài ra, `Request`/`Response`/`NextFunction`, `req.auth` và `req.session` cần type declaration/integration thật. Middleware chỉ áp cho **cookie-authenticated routes** đã đăng ký; bảo đảm **method override** và GraphQL mutation được phân loại đúng trước khi quyết định. Cấu hình origin phải đến từ **server config**, không được lấy trực tiếp từ `Host` do client tự gửi.

### 10.2. Permission của tenant admin còn phải được đánh giá riêng

```ts
type Actor = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  mfaAtMs: number | null;
}>;

type TenantMembership = Readonly<{
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly ("viewer" | "editor" | "tenant_admin")[];
  version: number;
}>;

type InviteRequest = Readonly<{
  targetTenantId: string;
  inviteeEmail: string;
  requestedRole: "viewer" | "editor";
  nowMs: number;
}>;

type Decision =
  | { effect: "PERMIT" }
  | { effect: "DENY"; reason: string };

function authorizeMemberInvite(
  actor: Actor | null,
  membership: TenantMembership | null,
  request: InviteRequest,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor?.authenticated || !actor.active) {
    return deny("INVALID_ACTOR");
  }
  if (!membership?.active || membership.userId !== actor.id ||
      membership.tenantId !== request.targetTenantId) {
    return deny("TENANT_MEMBERSHIP_MISMATCH");
  }
  if (!membership.roles.includes("tenant_admin")) {
    return deny("INVITE_PERMISSION_MISSING");
  }
  if (request.requestedRole !== "viewer" &&
      request.requestedRole !== "editor") {
    return deny("ROLE_NOT_DELEGABLE");
  }
  if (!Number.isFinite(request.nowMs) ||
      actor.mfaAtMs === null ||
      !Number.isFinite(actor.mfaAtMs) ||
      actor.mfaAtMs > request.nowMs ||
      request.nowMs - actor.mfaAtMs > 5 * 60_000) {
    return deny("FRESH_MFA_REQUIRED");
  }
  // Email normalization/allowlist, quota, target account state, approval
  // và business rules khác cần được service kiểm tra.
  return { effect: "PERMIT" };
}
```

Ở ví dụ này, không cho một tenant admin gán role `tenant_admin` bằng endpoint mời thành viên thông thường. Quyền cấp role cao hơn đòi policy/approval riêng. **MFA mới cũng không thay CSRF proof**: attacker có thể ép request trong lúc nạn nhân vừa làm MFA nếu server bỏ qua CSRF.

### 10.3. Route thực thi: phải qua cả hai cửa

```ts
// Pseudocode. requireCookieSession bắt buộc chạy trước browserCsrfGuard.
app.post(
  "/tenants/:tenantId/members/invitations",
  requireCookieSession,
  browserCsrfGuard,
  requireJsonContentType,
  async (req, res) => {
    try {
      const actor = await identity.currentVerifiedActor(req.auth);
      const tenant = await tenants.loadVerified(req.params.tenantId);
      if (!tenant) return res.sendStatus(404);

      const body = parseStrictInvitationBody(req.body);
      // Body chỉ có email và role được phép; không nhận actorId,
      // tenantId, isAdmin, approved hoặc grantedPermissions từ client.
      const membership = await memberships.currentFor(
        actor?.id, tenant.id
      );
      const decision = authorizeMemberInvite(actor, membership, {
        targetTenantId: tenant.id,
        inviteeEmail: body.email,
        requestedRole: body.role,
        nowMs: Date.now(),
      });
      await audit.recordInviteDecision(actor?.id, tenant.id, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      const result = await invitations.createIfCurrentAndAuthorized({
        actorId: actor!.id,
        tenantId: tenant.id,
        inviteeEmail: body.email,
        role: body.role,
        expectedMembershipVersion: membership!.version,
      });
      if (!result.committed) return res.sendStatus(409);
      return res.status(201).json({ id: result.id });
    } catch (error) {
      reportInvitationOrPolicyFailure(error);
      return res.sendStatus(503);
    }
  }
);
```

Đây là **pseudocode tích hợp**, không phải server chạy độc lập. `createIfCurrentAndAuthorized()` phải thực sự kiểm tra permission/membership, tenant/role và version/approval tại commit theo hợp đồng thu hồi; không chỉ có tên hàm mang nghĩa bảo mật. Audit bắt buộc đối với invitation nên dùng transaction/outbox để không có trạng thái commit nhưng log cho rằng chưa xảy ra.

**Trình tự cần giữ:** xác thực session → CSRF proof/Origin → validate payload → xác minh actor và tenant → RBAC/ABAC → side effect có điều kiện → audit kết quả. Một `PERMIT` RBAC không được bypass middleware CSRF; một token CSRF hợp lệ không được bypass kiểm tra role/tenant hoặc kiểm soát field.

### 10.4. Nếu API chỉ dùng Authorization: Bearer thì sao?

Với endpoint thật sự **không dùng cookie hoặc credential trình duyệt tự đính kèm**, và frontend tự thêm access token bí mật vào `Authorization: Bearer`, cơ chế CSRF dựa trên session cookie **không trực tiếp áp dụng như trên**. Attacker bên ngoài không biết token để tự thêm header.

Tuy nhiên phải chắc chắn endpoint không:

- Chấp nhận **cookie session làm fallback** khi không có bearer header.
- Dùng **BFF cookie** để đổi thành bearer token ở server rồi bỏ chống CSRF.
- Tự động dùng credential ambient khác trong browser.
- Cho origin lạ đọc token từ endpoint cấp token nhờ CORS quá rộng.

Bearer-only vẫn cần token hygiene, XSS defense, origin/CORS phù hợp, scope/action/tenant/object authorization và kiểm tra thu hồi. Phân biệt đúng **nguồn credential** quan trọng hơn một nhãn “API” hay “web”.

## 11. Các luồng web đặc biệt: login, OAuth, logout, GraphQL và worker

### 11.1. Login CSRF: nạn nhân bị đăng nhập vào tài khoản khác

CSRF không chỉ nhắm tới endpoint sau khi đăng nhập. Với **login CSRF**, attacker có thể khiến nạn nhân bắt đầu hoặc hoàn tất một luồng đăng nhập liên quan tới **tài khoản do attacker kiểm soát**. Nạn nhân sau đó có thể nhập dữ liệu vào một tài khoản không phải của mình, gây nhầm lẫn, lộ dữ liệu hoặc gắn nhầm hoạt động.

Điểm khác so với session riding:

| Trường hợp | Credential hiện có | Hành động bị ép |
| --- | --- | --- |
| CSRF trên endpoint admin | Nạn nhân đã có cookie session mang quyền admin | Gửi yêu cầu mời member, đổi cấu hình… |
| Login CSRF | Có thể chưa có session đăng nhập hợp lệ | Ép thiết lập session hoặc callback đăng nhập không đúng ý định |
| Logout CSRF | Nạn nhân có session đang active | Ép kết thúc phiên, gây gián đoạn |

Phải xem endpoint tạo session là **state-changing** dù nó không sửa document. Hãy dùng token/Origin/session-state và các biện pháp phù hợp với cơ chế login; không coi form login là ngoại lệ không cần threat model.

### 11.2. OAuth/OIDC callback: kiểm tra state và sự gắn kết luồng đăng nhập

Trong luồng OAuth authorization code hoặc OpenID Connect, ứng dụng chuyển hướng người dùng sang Authorization Server rồi nhận callback. Vì callback thường qua **top-level navigation GET** từ domain khác, chỉ áp bộ chặn cross-site POST của API nghiệp vụ một cách máy móc có thể phá luồng đăng nhập.

Thay vào đó, callback phải có **bảo vệ riêng đã được thiết kế**:

1. Ứng dụng tạo giá trị `state` khó đoán, gắn với **lần bắt đầu đăng nhập/session trình duyệt tương ứng** và issuer/flow dự kiến.
2. Khi callback trở lại, kiểm tra `state` khớp và còn hiệu lực, chống reuse/replay theo policy; không chỉ chấp nhận có parameter `state`.
3. Dùng **PKCE** cho authorization code flow theo profile và xác minh `code_verifier` tại token exchange; PKCE bảo vệ các rủi ro riêng của mã ủy quyền, **không tự thay mọi kiểm tra CSRF/state trong tất cả thiết kế**.
4. Với OIDC, kiểm tra ID token theo issuer, audience, nonce khi profile yêu cầu, `exp` và các điều kiện cần thiết; kiểm soát các nguy cơ mix-up giữa nhiều issuer.
5. Sau callback thành công, tạo/regenerate session riêng và áp CSRF defense của web app cho các thao tác tiếp theo.

```text
Ứng dụng -> Authorization Server:
  authorization request + state + PKCE challenge (+ nonce khi cần)

Authorization Server -> Ứng dụng:
  redirect callback + code + state

Ứng dụng:
  verify state gắn với browser login flow
  verify expected issuer/client/redirect URI
  exchange code với PKCE
  verify tokens theo profile
  tạo session, không nhận callback không khớp
```

**Điểm học thuật:** `state` bảo vệ **sự liên kết response với yêu cầu bắt đầu từ cùng browser flow**, không phải permission nghiệp vụ của user trên tenant/resource. Một OAuth callback hợp lệ không tự cấp quyền gọi endpoint `member:assign-role`.

### 11.3. Logout CSRF và safe HTTP methods

Nếu `GET /logout` thay đổi trạng thái phiên, một cross-site navigation có thể làm user bị logout không mong muốn tùy cookie policy. Hãy thiết kế logout theo **method và CSRF policy rõ ràng**, ví dụ POST được bảo vệ khi dùng cookie session. Đồng thời cần đặt expiration/clearing cookie đúng scope và vô hiệu session server-side; chỉ xóa cookie trên browser mà không revoke session store có thể không đủ.

Ngược lại, endpoint GET hiển thị trang xác nhận logout mà **không thực hiện logout** có thể là safe navigation; hành động xác nhận phía sau cần request state-changing hợp lệ.

### 11.4. GraphQL: query string không quyết định side effect

GraphQL thường truyền query/mutation qua POST với JSON body, nhưng cấu hình server có thể cho phép GET trong vài tình huống:

```graphql
mutation {
  inviteTenantMember(tenantId: "T1", email: "unwanted@example.test") {
    invitationId
  }
}
```

Một middleware chỉ gắn anti-CSRF vào REST admin routes có thể bỏ sót GraphQL. Cần:

- Áp bảo vệ CSRF tại HTTP transport nếu endpoint chấp nhận cookie credential cho mutation.
- Không cho mutation hoặc action gây side effect chạy qua GET dù framework cho cấu hình tiện lợi.
- Kiểm tra **RBAC/ABAC/object/tenant tại resolver/service**, không suy rằng HTTP request có CSRF token thì mọi mutation bên trong đều được phép.
- Kiểm soát batching/persisted queries, introspection và custom transport theo cùng nguyên tắc, tránh một operation độc hại được gói trong batch hợp lệ.

### 11.5. Upload, multi-part form và file có side effect

HTML form có thể gửi `multipart/form-data` không cần custom header. Nếu endpoint upload sử dụng cookie mà không kiểm tra CSRF, attacker có thể gây tác động như tạo asset hoặc tiêu tốn tài nguyên trong giới hạn browser. Hãy yêu cầu token hợp lệ trong form hoặc thiết kế luồng upload tách biệt có proof phù hợp; đồng thời kiểm tra quyền tạo file, tenant, path, file type/size và scan theo policy.

Phòng vệ CSRF không thay thế kiểm tra nội dung tệp. Việc một form upload có CSRF token đúng không làm tệp tự nhiên an toàn hoặc người gửi được phép ghi vào mọi thư mục.

### 11.6. WebSocket và Server-Sent Events

WebSocket handshake có thể mang cookie/session tự đính kèm trong một số tình huống browser. **WebSocket không dùng chính sách CORS giống fetch/XHR** theo cùng cách; server phải kiểm soát `Origin` ở handshake, xác thực session và phân quyền cho từng subscription/message/tenant/resource. Nếu có mutation qua WebSocket, cần thiết kế xác minh request provenance/session hoặc token cấp cho kênh tương đương, không mặc định handshake authentication là permit vĩnh viễn.

Với SSE/stream đọc dữ liệu, nguy cơ CSRF side effect có thể thấp nếu thực sự read-only, nhưng **authorization và tenant isolation** vẫn cần; nếu subscribe tạo side effect hoặc tăng tải đáng kể, đánh giá phương thức và các phòng vệ cụ thể.

### 11.7. Webhooks và service-to-service: không dùng miễn CSRF để miễn authorization

Một webhook từ hệ thống thanh toán không dựa trên session browser của nạn nhân nên **không phải CSRF cookie-session điển hình**. Nó có thể được miễn CSRF token **cho đúng endpoint webhook** khi sử dụng cơ chế bảo vệ thay thế: chữ ký payload, timestamp/chống replay, mTLS/service token, allowlist phù hợp và kiểm soát nghiệp vụ.

Không tạo rule `if (path.startsWith("/api")) skipCsrf()` vì API trong cùng namespace có thể vẫn chấp nhận cookie. Và **không cho callback/webhook được phép thực hiện mọi action** chỉ vì đã qua xác thực chữ ký: vẫn phải map action, tenant, resource và tránh confused deputy.

### 11.8. Worker chỉ xử lý yêu cầu được chấp nhận, không đồng nghĩa vĩnh viễn được phép

Ví dụ request web có CSRF token đúng và permission tại `t1`, sau đó enqueue job. Tại `t2`, user bị thu hồi role hoặc tenant bị khóa; worker chạy ở `t3`. CSRF proof ở `t1` chỉ xác nhận một **điều kiện của request ban đầu**, không phải quyền vĩnh viễn cho job.

Worker phải kiểm tra quyền/lease hợp lệ tại thời điểm thực thi theo revocation contract, chống giả mạo message và áp tenant/object policy. Đừng truyền `csrfVerified=true` hoặc `authorized=true` trong queue rồi dùng chúng làm permit cuối.

## 12. Kết hợp CSRF với quản trị phân quyền, tenant và SoD

### 12.1. Thao tác thay đổi quyền là mục tiêu có giá trị cao

Các endpoint sau đặc biệt cần hai lớp:

| Action | CSRF defense | Authorization bổ sung |
| --- | --- | --- |
| `member:invite` | Token/Origin/session policy | Chỉ admin đúng tenant, role được phép cấp, quota |
| `role:assign` | Token/Origin/session policy | Scope role, SSD/SoD, target và version |
| `policy:publish` | Token/Origin/session policy | Platform role, approval độc lập, policy version |
| `delegation:create` | Token/Origin/session policy | Quyền nguồn, scope/expiry, max depth |
| `support:impersonate` | Token/Origin/session policy | Ticket, consent, approval, actor/target, MFA |
| `tenant:delete` | Token/Origin/session policy | Role phù hợp, step-up, confirmation/workflow |
| `payment:approve` | Token/Origin/session policy | SoD, tenant/object, status, hạn mức, MFA |

Một hành động có CSRF token hợp lệ nhưng **vi phạm Static Separation of Duties** vẫn phải bị chặn. Ngược lại, một platform admin đủ role và approval nhưng request bị ép từ origin không tin cậy vẫn không được chạy.

### 12.2. Tenant context không được lấy từ trang ngoài

Attacker có thể cố gửi `tenantId=T2` trong path, form hoặc hidden field. Server xác thực user Lan rồi phải đối chiếu:

1. Lan có membership active ở tenant được yêu cầu không?
2. Target/resource thực thuộc tenant nào?
3. Action được cấp ở scope tenant nào?
4. CSRF token gắn với session trình duyệt hợp lệ không?
5. Chính sách ABAC/object/SoD và các nghĩa vụ khác có đạt không?

Token CSRF **không được coi là bằng chứng membership tenant**. Nếu Lan có quyền quản trị T1 nhưng không có T2, một request CSRF hợp lệ của session Lan vẫn phải bị chặn ở T2.

### 12.3. Không gộp session check, CSRF check và permission check bằng OR

```ts
// SAI: admin có thể bỏ qua CSRF hoặc CSRF token đủ để bỏ qua RBAC.
if (actor.isAdmin || csrfTokenValid(session, req.get("X-CSRF-Token"))) {
  await performSensitiveAction();
}

// ĐÚNG về nguyên tắc: các điều kiện bắt buộc là AND.
if (!sessionAuthenticated) return deny("UNAUTHENTICATED");
if (!csrfProofValid) return deny("CSRF_PROOF_INVALID");
if (!authorizationPermit) return deny("NOT_AUTHORIZED");
await performSensitiveActionWithCommitGuards();
```

**CSRF token chỉ chứng minh request biết một giá trị gắn với phiên hợp lệ**, không chứng minh con người thật sự đã đọc và đồng ý từng chi tiết. Chống phishing, clickjacking, XSS và giao dịch giá trị cao có thể cần bước xác nhận/transaction signing hoặc reauthentication bổ sung. Không quảng bá anti-CSRF như công nghệ “xác minh ý định người dùng” tuyệt đối.

### 12.4. Thu hồi session, role và token CSRF

Khi user logout, session bị khóa, tenant membership revoked hoặc role admin bị gỡ, cần kiểm tra **trạng thái hiện hành** tại PEP. Token CSRF có thể vẫn đang nằm trong tab cũ, nhưng:

- Session bị revoke → authentication thất bại.
- Session hợp lệ, role admin bị revoke → authorization thất bại.
- Session và role hợp lệ, token CSRF sai/hết hiệu lực → anti-CSRF thất bại.
- Session và CSRF hợp lệ, target đổi trạng thái/tenant → resource/ABAC hoặc commit guard thất bại.

Không giữ một `PERMIT` được cache trước lúc revoke chỉ vì CSRF token vẫn hợp lệ. Cache authorization phải xét actor, action, tenant, resource, role/grant/policy version, session/assurance và TTL.

### 12.5. Điều kiện tại commit và xử lý retry

CSRF proof chỉ bảo vệ request trước khi vào nghiệp vụ; nó không giải quyết race khi role, target hoặc policy đổi sau check. Với thao tác nguy hiểm, repository phải dùng conditional update, transaction và/hoặc authorization fence theo yêu cầu consistency; audit/outbox phải thể hiện kết quả commit thật.

Một request hợp lệ bị retry do timeout cũng có thể gây side effect lặp, như mời thành viên hai lần. Nên có **idempotency key** hoặc ràng buộc duy nhất theo nghiệp vụ; CSRF token không phải idempotency key.

## 13. Audit, vận hành và quản lý ngoại lệ chống CSRF

### 13.1. Ghi lý do chặn, không ghi secret

Một sự kiện minh họa:

```json
{
  "event": "web.authorization_enforcement",
  "requestId": "req_521",
  "actorId": "usr_lan",
  "action": "member:invite",
  "tenantId": "T1",
  "httpMethod": "POST",
  "requestOrigin": "https://outside.example.test",
  "fetchSite": "cross-site",
  "csrfDecision": "DENY",
  "csrfReason": "ORIGIN_NOT_ALLOWED",
  "businessDecision": "NOT_EVALUATED",
  "enforcement": "NO_INVITATION_CREATED"
}
```

**Không ghi CSRF token raw**, session ID, cookie, bearer token, mật khẩu, MFA code hoặc dữ liệu nhạy cảm trong request. Log có thể dùng identifier pseudonymous và reason code, giới hạn retention và quyền đọc theo chính sách. Nếu request bị chặn ở middleware CSRF, business PDP có thể **chưa chạy**; audit cần phản ánh điều này thay vì tự suy đoán RBAC sẽ permit.

### 13.2. Theo dõi tín hiệu bất thường

Các chỉ số hữu ích gồm số request bị chặn do Origin sai, token thiếu/không khớp, `Sec-Fetch-Site=cross-site` trên route unsafe, mutation gửi qua GET, form POST từ subdomain lạ, tỷ lệ lỗi bất thường sau deploy, cookie SameSite không đúng kỳ vọng và các endpoint mới chưa được gắn middleware.

Phân biệt tín hiệu tấn công với sự cố tích hợp/compatibility bằng điều tra và dữ liệu an toàn; đừng lập tức tắt bảo vệ CSRF toàn hệ thống khi tỷ lệ `403` tăng sau release.

### 13.3. Quản lý policy và thay đổi kiến trúc

Khi chuyển từ SPA bearer-only sang BFF dùng cookie, **threat model CSRF thay đổi** dù frontend trông giống nhau. Khi thêm domain/subdomain frontend, OAuth provider, mobile web, GraphQL endpoint hay tích hợp đối tác, phải review lại:

- Đường credential nào browser tự gửi?
- Endpoint nào thực sự có side effect?
- Origin nào được cho phép và được kiểm soát?
- CSRF token được phát, lưu và xác minh như thế nào?
- Cookie SameSite/CORS có khớp với cách triển khai không?
- RBAC/ABAC/tenant/field policy có còn hoạt động với endpoint mới không?
- Sự cố xác minh token/Origin/PIP có **fail closed** không?

Ngoại lệ có thể cần cho OAuth callback, webhook hay endpoint health check; mỗi ngoại lệ phải **có căn cứ, phạm vi rõ, owner review, kiểm thử và phương pháp xác minh thay thế**. Không có một công tắc `skipCsrfForAllApiRoutes=true`.

### 13.4. Tránh rò CSRF token từ cache và response

HTML chứa token hoặc endpoint trả token nên có chính sách cache phù hợp, thường là `Cache-Control: no-store` đối với nội dung nhạy cảm gắn session; không đặt token trong shared CDN cache, URL hoặc response có thể bị đọc bởi origin không tin cậy. CSRF token không phải bí mật tương đương password, nhưng **mất tính bí mật/ngữ cảnh session** có thể làm giảm hoặc mất hiệu lực cơ chế bảo vệ.

## 14. Ma trận kiểm thử CSRF kết hợp authorization

Kiểm thử hai lớp **request provenance/CSRF** và **quyền nghiệp vụ** bằng nhiều principal, tenant và cookie policy. Với mọi request `DENY`, phải xác minh **không có thay đổi dữ liệu, email được gửi, job được enqueue, token được cấp hoặc tài nguyên nhạy cảm được trả ra**.

| Ca kiểm thử | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| POST hợp lệ từ same-origin | Session Lan, Origin đúng, token đúng, action được phép | Có thể **PERMIT** sau PDP |
| POST thiếu cookie | Có CSRF token nhưng không session | **401**, không side effect |
| POST thiếu CSRF token | Có session cookie hợp lệ, role admin | **DENY**, không chạy invitation |
| POST token sai | Session hợp lệ, CSRF token do client đoán | **DENY** |
| Token của session khác | Lấy token từ phiên Bình để gửi với cookie Lan | **DENY** |
| Token cũ sau logout/login | Session đã rotate, token phiên cũ | **DENY** |
| Token đúng nhưng sai Origin | Request đến từ site ngoài | **DENY** |
| Origin có suffix giả | `https://app.example.test.evil` | **DENY** |
| Origin khác scheme | `http://app.example.test` thay vì HTTPS | **DENY** |
| Origin `null` | Browser sandbox/file context | **DENY** theo chính sách nhạy cảm |
| Origin thiếu, Referer hợp lệ | Chính sách cho phép fallback | Kiểm tra Referer exact origin và CSRF token |
| Origin và Referer đều thiếu | Admin POST không có chứng cứ provenance | **DENY** theo policy strict |
| Origin hợp lệ, token thiếu | Same-origin request nhưng không có proof | **DENY** trong policy nhiều lớp |
| `Sec-Fetch-Site=cross-site` | POST tới web API có cookie | **DENY** |
| `Sec-Fetch-Site=same-site` | Trang con cùng site, khác origin | Không tự permit; kiểm tra Origin và token |
| Fetch Metadata thiếu | Client/browser cũ | Áp Origin/token theo compatibility policy; không tự permit |
| Trang ngoài gửi HTML form | `application/x-www-form-urlencoded` vào route legacy | Bị chặn nếu không có CSRF proof hợp lệ |
| Form multipart upload | User đăng nhập, request từ site lạ | Không tạo file khi CSRF check fail |
| JSON route nhận `text/plain` | Parser fallback nhận sai content type | Từ chối payload/method trái contract |
| Method override | POST `_method=DELETE` | Áp anti-CSRF và permission theo action **delete** |
| GET có side effect | GET endpoint xóa account | Test phát hiện thiết kế sai; không thực thi side effect |
| DELETE từ client hợp lệ | Session + header CSRF đúng | Vẫn cần permission delete và object policy |
| Viewer có token CSRF đúng | Viewer gọi `member:invite` | **DENY** RBAC |
| Tenant admin bị ép request | Admin T1 có `member:invite` nhưng token CSRF thiếu | **DENY** CSRF |
| Admin T1 mời member T2 | Token CSRF đúng, tenant T2 | **DENY** tenant authorization |
| Cấp role vượt trần | Admin T1 có CSRF token, xin cấp `platform_admin` | **DENY** permission/delegation ceiling |
| SSD bị vi phạm | Token CSRF và admin role hợp lệ, gán role xung đột | **DENY** theo SoD |
| Target resource khác owner | Token CSRF đúng, cập nhật document người khác | **DENY** BOLA/IDOR |
| Field sai quyền | PATCH chứa `ownerId`/`acl` | **DENY** hoặc lọc đúng theo contract; không mass assignment |
| Session bị revoke | CSRF token vẫn nằm trong tab cũ | Authentication fail, không side effect |
| Role bị revoke | Cookie/CSRF còn hợp lệ, role admin bị thu hồi | Business authorization **DENY** |
| Document archived trước commit | PDP từng PERMIT nhưng state đổi | Conditional write/fence chặn commit trái quyền |
| Hai request song song | Cùng token CSRF/session, cùng invitation | Idempotency/uniqueness xử lý đúng |
| Multi-tab hợp lệ | Tab A/B dùng session token hiện hành | Không lỗi vô lý do rotation mỗi request |
| CSRF token lộ trong URL | Form action/query chứa token | Test/log scan phát hiện, chuyển sang field/header |
| CSRF token trong shared cache | Trang Lan bị cache dùng cho Bình | Không dùng sai token/session, không leak |
| CSRF token raw trong audit | Middleware ghi request body/header | Kiểm thử redaction, không log secret |
| Cookie `SameSite=Lax` | Cross-site top-level navigation GET | Không có GET gây side effect |
| Cookie `SameSite=None` | Cross-site request có thể gửi cookie | Token/Origin vẫn chặn khi request trái nguồn |
| Cookie không có SameSite | Browser có default riêng | Không dựa vào default; cấu hình rõ |
| Subdomain không đáng tin | Trang `blog.example.test` cùng site | Origin exact/token chặn yêu cầu không được phép |
| Double-submit cookie bị chèn | Cookie/header do attacker kiểm soát trong threat model | Signed session-bound HMAC chặn |
| Signed token đổi session | HMAC hợp lệ cho session khác | **DENY** khi bind sai session |
| CORS reflect arbitrary Origin | Có `Access-Control-Allow-Credentials:true` | Integration/config test phát hiện lỗi |
| CORS preflight bị từ chối | Cross-origin JS không được đọc/gửi dạng preflight | Không coi đây là bảo vệ duy nhất cho form simple |
| BFF dùng cookie | Browser → BFF → API bearer | BFF vẫn kiểm tra CSRF trước hành động |
| Bearer-only API | Header do JS/client chủ động thêm, không cookie fallback | Không bắt anti-CSRF cookie một cách máy móc; vẫn enforce OAuth scope/ACL |
| API fallback cookie | Không có bearer header nhưng session cookie vẫn được nhận | Cookie path phải có anti-CSRF |
| Login CSRF | Callback/form login không gắn đúng browser flow | Không lập phiên sai ngữ cảnh |
| OAuth callback state sai | Callback có code nhưng state không khớp | **DENY** login flow |
| OAuth state replay | Dùng lại callback cũ | **DENY** theo chính sách callback |
| Logout GET | Một link ngoài kích hoạt logout | Không thực thi logout từ safe GET |
| GraphQL mutation | Cookie session hợp lệ, thiếu CSRF token | **DENY** trước resolver side effect |
| GraphQL mutation qua GET | Framework cho query chứa mutation qua GET | Không được thực thi mutation |
| GraphQL batch | Một operation read, một operation ghi | Chống CSRF và authorization cho operation ghi |
| WebSocket handshake từ origin lạ | Cookie session hợp lệ, Origin ngoài allowlist | Chặn handshake/kênh |
| WebSocket message thay đổi state | Handshake trước đó hợp lệ | Enforce action/tenant/resource và ngữ cảnh hiện hành |
| Webhook không có cookie | Chữ ký sai/không có service authorization | **DENY** theo webhook policy; không dựa vào CSRF token |
| Worker nhận job giả | Producer gửi `csrfVerified=true` | Worker không tin cờ; xác minh grant/scope |
| PDP/PIP timeout | CSRF token đúng nhưng quyền không xác minh được | **Fail closed** |
| CSRF verifier lỗi | Actor admin và RBAC đúng nhưng CSRF store lỗi | **Fail closed**, không mời thành viên |
| Audit bắt buộc lỗi | Không bảo đảm ghi audit trước side effect | Không commit trái contract |

**Unit test** kiểm tra bộ xác minh CSRF token theo session, parser Origin/Referer, policy Fetch Metadata, đánh giá tenant/RBAC và action mapping. **Integration test** phải gửi request thật qua middleware, session store, parser, PIP/PDP, database/queue và audit; xác minh ngay cả khi HTTP trả `403` thì **state không đổi**.

### 14.1. Mẫu test kết hợp bảo vệ nhiều lớp

Ví dụ pseudocode minh họa:

```ts
// Test runner giả lập: agent có cookie session của admin T1.
const adminSession = await testLoginAsTenantAdmin("T1");
const csrf = await testFetchCsrfFromSameOrigin(adminSession);
const initialInvitations = await testReadInvitations("T1");

// 1. CSRF bị chặn dù admin thực sự có quyền mời member.
const forged = await testPostInvitation({
  session: adminSession,
  origin: "https://outside.example.test",
  csrfToken: null,
  tenantId: "T1",
  role: "editor",
});
expect(forged.status).toBe(403);
expect(await testReadInvitations("T1")).toEqual(initialInvitations);

// 2. CSRF hợp lệ vẫn không cấp quyền sang tenant T2.
const crossTenant = await testPostInvitation({
  session: adminSession,
  origin: "https://app.example.test",
  csrfToken: csrf,
  tenantId: "T2",
  role: "editor",
});
expect(crossTenant.status).toBe(403);
expect(await testReadInvitations("T2")).toHaveLength(0);

// 3. Cả hai điều kiện đạt -> action có thể được ghi.
const allowed = await testPostInvitation({
  session: adminSession,
  origin: "https://app.example.test",
  csrfToken: csrf,
  tenantId: "T1",
  role: "viewer",
});
expect(allowed.status).toBe(201);
```

Các hàm `testLoginAsTenantAdmin`, `testPostInvitation` là **giả lập bộ thử nghiệm**, không phải API chạy sẵn. Khi kiểm thử cookie `SameSite`, hãy sử dụng browser automation hoặc môi trường browser thật vì HTTP test client cấp thấp **không tự thực thi chính sách SameSite như browser**. Dùng cả unit/integration HTTP tests và browser E2E cho những giả định phụ thuộc trình duyệt.

### 14.2. Test trình duyệt và nguồn request

Một bài test browser thực tế cần quan sát:

1. Cookie session có `Secure`, `HttpOnly`, `SameSite` và scope đúng không?
2. Từ origin ngoài, browser có gửi cookie ở từng loại navigation/form/Fetch không?
3. Server có chặn request state-changing thiếu proof dù cookie thực sự đi kèm không?
4. Từ origin đúng, ứng dụng có lấy được CSRF token gắn session và gửi lại đúng header/form không?
5. Nếu một subdomain cùng site nhưng khác origin bị attacker kiểm soát, Origin exact allowlist/token còn chặn không?
6. Sau logout, rotate session, revoke role hoặc đổi tenant, request cũ có còn gây side effect trái quyền không?

Không chỉ thử một nút trên UI: attacker có thể gửi form trực tiếp hoặc khai thác route cũ không qua giao diện.

## 15. Bài tập tình huống

Một hệ thống quản trị SaaS có:

- Tenant `T1` và `T2`; Lan là `tenant_admin` của T1, chỉ là `viewer` ở T2.
- Session được xác thực bằng cookie `__Host-session`, có `Secure; HttpOnly; SameSite=Lax`.
- Endpoint `POST /tenants/:tenantId/members/invitations` nhận JSON và yêu cầu `X-CSRF-Token` gắn session, `Origin` tin cậy, permission `member:invite` theo tenant.
- Một route cũ `POST /legacy/tenant-invite` nhận `application/x-www-form-urlencoded`, chỉ kiểm tra `session.userId` và `session.isAdmin` trước khi gửi lời mời.
- GraphQL mutation `assignRole` có thể được gọi từ browser với cookie session.

Một trang không đáng tin cố khiến browser của Lan gửi các request tới hệ thống.

**Câu hỏi:**

1. Vì sao cookie `SameSite=Lax` làm giảm rủi ro nhưng chưa thể chứng minh toàn hệ thống an toàn trước CSRF?
2. Nếu request tới endpoint JSON mới có session hợp lệ, token CSRF đúng nhưng mục tiêu là `T2`, server có được mời member không?
3. Nếu request tới endpoint JSON mới có role admin T1 nhưng thiếu CSRF token, kết quả gì?
4. Route legacy có rủi ro gì khi dựa vào `session.isAdmin`?
5. GraphQL mutation có thể miễn CSRF chỉ vì middleware của REST đã bảo vệ route mới không?
6. Việc đặt bearer token ở backend BFF thay vì localStorage có làm CSRF trên cookie session biến mất không?
7. Có thể sửa nhanh bằng cách bật CORS chỉ cho `https://app.example.test` rồi tắt CSRF token không?

**Lời giải:**

1. `SameSite=Lax` hạn chế nhiều cross-site requests nhưng còn các trường hợp navigation/browser behavior, sai cấu hình, route GET gây side effect và **same-site khác origin**. Nó là defense in depth; cần xem từng luồng.
2. **Không.** Token CSRF chứng minh một điều kiện request provenance, không cấp membership/permission T2. Lan chỉ là viewer T2 nên `member:invite` tại T2 phải **DENY**.
3. **DENY** trước khi tạo invitation, dù Lan có role admin T1; RBAC không thay anti-CSRF.
4. `session.isAdmin` có thể không có scope tenant, không xét quyền role target và thiếu CSRF proof. Với route nhận form, nếu cookie được gửi trong điều kiện thích hợp, attacker có thể kích hoạt side effect. Cần refactor dùng cùng PEP và anti-CSRF middleware.
5. **Không.** GraphQL là entry point riêng; mutation qua cookie session cần chống CSRF và service/resolver phải kiểm tra action/tenant/resource tương ứng.
6. **Không.** BFF giữ bearer token ở server làm browser khó lộ token đó hơn, nhưng browser vẫn tự gửi **cookie tới BFF**. BFF phải kiểm chứng CSRF trước khi dùng bearer token thay user gọi API.
7. **Không.** CORS chủ yếu kiểm soát việc JS cross-origin truy cập response và các request cần preflight; HTML form/navigation không được bảo vệ toàn diện chỉ bằng CORS. Cần token/provenance policy và business authorization.

### Thực hành đề xuất

Hãy tìm tất cả endpoint trong ứng dụng sử dụng **cookie session**, phân loại theo **safe/unsafe method và side effect**, rồi lập bảng: có CSRF token hay không, Origin/Fetch Metadata được kiểm tra ở đâu, role/tenant/object PDP ở đâu, database commit được bảo vệ ra sao. Chọn một route legacy nhận form, thêm middleware chống CSRF, chuẩn hóa action và viết test **admin có quyền nhưng request giả vẫn bị DENY**.

## 16. Ghi nhớ

- **CSRF lợi dụng credential được browser tự đính kèm**, nhất là session cookie, để kích hoạt request ngoài ý định. Nó không yêu cầu attacker biết cookie hay làm authentication thất bại.
- **Authentication, anti-CSRF và authorization là các điều kiện khác nhau**. Role admin hợp lệ không miễn CSRF; token CSRF đúng không cấp quyền trên tenant/object không thuộc actor.
- **Synchronizer token gắn session** là mẫu rõ ràng cho web có session store; nếu dùng double-submit cookie thì ưu tiên **signed, session-bound** thay vì chỉ so hai giá trị bằng nhau.
- **SameSite, Origin/Referer, Fetch Metadata, strict methods/content type và CORS** là các lớp hỗ trợ có phạm vi/giới hạn khác nhau. Đừng coi một lớp thay thế toàn bộ phần còn lại.
- **Cookie-authenticated BFF/API cần chống CSRF**, trong khi API **bearer-only thực sự không dùng ambient credentials** có threat model CSRF khác; cả hai vẫn phải kiểm tra RBAC/ABAC/ACL và tenant.
- **OAuth login, logout, GraphQL, WebSocket, upload, webhook và worker** cần được phân tích theo đường credential và side effect thật, không miễn toàn bộ bằng tên route.
- **Enforce tại server và kiểm tra side effect thực tế**: thiếu CSRF proof hoặc thiếu permission đều phải chặn; audit phải giữ đúng actor, action và kết quả, còn role/grant/policy thu hồi phải có hiệu lực theo hợp đồng đã định.

**Kết luận:** Một ứng dụng an toàn không chỉ hỏi “ai đang đăng nhập?” hoặc “người ấy có role gì?”, mà còn xác minh request web có **đủ bằng chứng chống giả mạo phù hợp** và operation có **đủ quyền trên đúng tài nguyên**. Nếu không chứng minh được một trong các điều kiện bắt buộc, hãy **deny by default/fail closed**, không gây side effect trái quyền.
