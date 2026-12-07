# Xử lý CSRF token, nonce và tham số thay đổi theo từng yêu cầu

## Mục tiêu bài học

Trong ứng dụng có đăng nhập và quản lý phiên, hai yêu cầu HTTP có thể **trông giống nhau** về URL, phương thức và nội dung nhưng vẫn không thể dùng lại nguyên xi: ứng dụng có thể đòi **CSRF token hợp lệ**, **nonce của luồng**, tham số ký bằng HMAC, phiên bản bản ghi, thời điểm hết hạn hoặc một mã thao tác chỉ sử dụng một lần. Khi thử bằng proxy như **ZAP**, gửi lại request cũ mà không cập nhật các giá trị này có thể tạo phản hồi 400/403/419, chuyển hướng đăng nhập hoặc thông báo hết hạn. Những phản hồi đó **không tự chứng minh có lỗ hổng**, cũng không chứng minh biện pháp bảo vệ hoạt động đúng.

Bài học thuộc chương **Đăng nhập và phiên** của module **DEVSECOPS_SAST_DAST**. Người học cần phân biệt **SAST** (phân tích mã nguồn/cấu hình, ví dụ Semgrep và CodeQL) với **DAST** (kiểm thử ứng dụng đang chạy, ví dụ ZAP), xác minh phát hiện, xử lý cảnh báo sai và tích hợp kiểm tra vào CI/CD. Ở đây, mục tiêu trực tiếp là **hiểu vòng đời token/nonce và xử lý các tham số động khi kiểm chứng**, nhất là với form HTML, SPA, API có cookie session và các luồng nhiều bước.

Sau bài học, bạn có thể:

1. Giải thích **CSRF**, điều kiện xuất hiện, các kiểu cơ chế phòng vệ và giới hạn của chúng.
2. Phân biệt **CSRF token**, **nonce chống phát lại**, **OAuth/OIDC state/nonce**, **idempotency key**, **ETag/version** và các tham số có giá trị thay đổi theo mỗi bước.
3. Nhận diện nơi sinh, phân phối, gửi, xác minh, đổi mới và vô hiệu hóa token trong Java/Spring hoặc SPA.
4. Thiết lập quy trình kiểm chứng động an toàn với ZAP và dữ liệu giả, không gây nhầm lẫn giữa **token hết hạn**, **phiên đăng nhập sai** và **lỗi thật**.
5. Thiết kế các ca dương/âm, theo dõi độ bao phủ và phản hồi kết quả kiểm chứng vào SAST/DAST và pipeline CI/CD.

> **Phạm vi an toàn:** chỉ thực hiện thao tác trên môi trường, tài khoản và chức năng được ủy quyền. Mọi request, token và domain trong bài đều giả định; không chụp hay lưu cookie, access token hoặc dữ liệu khách hàng thật trong báo cáo, log hay source control.

## 1. CSRF là gì và khi nào rủi ro xuất hiện?

**Cross-Site Request Forgery (CSRF)** là tình huống một trang có nguồn gốc khác khiến trình duyệt của nạn nhân gửi yêu cầu tới ứng dụng mục tiêu **kèm thông tin xác thực tự động được trình duyệt gắn vào**, trong khi hành động đó không phải ý định được ứng dụng xác nhận của người dùng.

Ví dụ ở mức khái niệm: người dùng đã đăng nhập vào hệ thống quản lý tài khoản bằng cookie phiên; một trang ngoài cố khiến trình duyệt gửi yêu cầu thay đổi tùy chọn tài khoản. Nếu server chỉ kiểm tra cookie phiên mà **không phân biệt yêu cầu có được khởi phát từ tương tác hợp lệ** hay không, một hành động ngoài ý muốn có thể được chấp nhận.

### 1.1. Điều kiện và giới hạn của mô hình đe dọa

Thường cần xét đồng thời:

- **Kênh xác thực:** browser có tự gửi cookie/session credential, HTTP authentication hoặc cơ chế credential ambient khác không?
- **Hành động:** request có làm thay đổi trạng thái hoặc tiết lộ dữ liệu qua hành vi có thể quan sát không?
- **Khả năng tạo yêu cầu từ origin khác:** chính sách browser, content type, CORS, SameSite và loại form/request ảnh hưởng những request có thể khởi phát.
- **Bảo vệ phía server:** token ràng buộc phiên, kiểm tra Origin/Referer phù hợp, chính sách Fetch Metadata, kiểm tra xác thực và phân quyền.
- **Trạng thái đăng nhập:** session còn hiệu lực, vai trò có quyền thực hiện và chức năng được bật hay không?

Không phải cứ một form thiếu hidden field là có CSRF. Một API sử dụng **bearer token chỉ được mã JavaScript cùng origin gắn bằng header**, không dùng credential mà browser tự gửi, thường có mô hình CSRF khác với web app dùng cookie session. Tuy nhiên nếu API vẫn chấp nhận cookie, HTTP authentication hoặc có luồng xác thực khác, phải xem **tổng thể đường xác thực**, không mặc nhiên gắn nhãn “stateless nên an toàn”.

### 1.2. Sơ đồ trust boundary

~~~mermaid
flowchart TD
    A["Người dùng đang có cookie phiên"] --> B["Trình duyệt"]
    C["Trang ở origin khác"] -->|Có thể kích hoạt một số loại request| B
    B --> D["Ứng dụng mục tiêu"]
    D --> E{"Có session và quyền?"}
    E -->|Không| F["Từ chối / yêu cầu xác thực"]
    E -->|Có| G{"Có kiểm tra chống CSRF/nguồn yêu cầu phù hợp?"}
    G -->|Không hợp lệ| H["Từ chối, không đổi trạng thái"]
    G -->|Hợp lệ| I["Xử lý thao tác theo quy tắc nghiệp vụ"]
~~~

**CSRF token không thay thế phân quyền.** Một request có token đúng nhưng người dùng không được phép sửa đối tượng vẫn phải bị từ chối. Ngược lại, một request có quyền nhưng token sai cần bị từ chối khi chính sách CSRF áp dụng.

## 2. Phân biệt các giá trị động, tránh coi tất cả là “CSRF token”

Các ứng dụng thực tế có nhiều cơ chế chống giả mạo, chống phát lại và kiểm soát đồng thời; tên trường `token` hay `nonce` không thể hiện đầy đủ ý nghĩa.

| Giá trị | Mục đích chính | Nguồn và vòng đời thường gặp | Kiểm tra khi thử |
| --- | --- | --- | --- |
| **CSRF token** | Chứng minh yêu cầu không chỉ dựa vào credential tự động gửi | Từ server/framework, ràng buộc phiên hoặc cơ chế có bảo vệ tương đương; có thể theo phiên, form hoặc request | Hợp lệ với session, đúng vị trí, sai/thiếu có bị từ chối? |
| **Anti-replay nonce** | Phát hiện/chặn dùng lại một thông điệp hoặc thao tác | Tạo mới theo luồng; cần lưu/chứng minh đã sử dụng hoặc dùng cơ chế xác minh tương đương | Nonce cũ, lặp lại hay của luồng khác có bị từ chối? |
| **OAuth `state`** | Liên kết request authorization với giao dịch khởi tạo và bảo vệ chống trộn luồng/CSRF ở callback | Tạo cho luồng authorization, lưu thông tin so khớp và xác minh khi callback | State callback có đúng giao dịch khởi tạo? |
| **OIDC `nonce`** | Liên kết ID token với giao dịch xác thực, giảm rủi ro phát lại/mix-up ở tầng token theo thiết kế | Client tạo, gửi trong authorization request và so khớp claim `nonce` trong ID token nếu dùng | Claim được xác minh đúng với phiên giao dịch? |
| **PKCE `code_verifier`** | Ràng buộc việc đổi authorization code với bên khởi tạo đã có verifier | Client tạo verifier và challenge cho một luồng OAuth | Có gửi verifier đúng khi token exchange? |
| **Idempotency key** | Nhận diện/làm an toàn yêu cầu lặp trong một cửa sổ thời gian theo contract API | Client tạo cho một thao tác logic; server lưu trạng thái xử lý theo phạm vi | Retry cùng thao tác có tái tạo side effect không? |
| **ETag / `If-Match` / version** | Kiểm soát cập nhật đồng thời, tránh ghi đè dữ liệu đã thay đổi | Theo phiên bản tài nguyên | Sửa với version cũ bị từ chối hoặc yêu cầu refresh? |
| **Transaction ID / flow token** | Liên kết các bước wizard, thanh toán, xác minh, upload | Do ứng dụng quy định theo workflow | ID còn hợp lệ, đúng chủ thể, bước và tài nguyên? |
| **Signed timestamp/HMAC** | Bảo vệ tính toàn vẹn và tính mới của message tùy giao thức | Được ký dựa trên khóa và các trường được xác định | Sửa dữ liệu/thời gian/nonce có làm signature sai? |
| **CSP nonce** | Cho phép một số script/style inline theo chính sách Content Security Policy | Nonce sinh ngẫu nhiên cho một response trang | Không phải CSRF token; không dùng thay token form |
| **Nonce của AES-GCM** | Tránh dùng lại nonce với cùng khóa trong mã hóa AEAD | Được sinh/quản lý cho từng lần mã hóa theo thiết kế | Không liên quan trực tiếp tới yêu cầu HTTP chống CSRF |

Đặc biệt, **`nonce` không phải một khái niệm có thể tráo đổi giữa các giao thức**. Không đưa OAuth `state` vào header CSRF, không lấy CSP nonce để xác thực form và không lấy nonce AES-GCM để xác minh tính hợp lệ của một lệnh cập nhật tài khoản.

### 2.1. Token theo phiên khác token theo từng request

Không phải mọi CSRF token đều thay đổi sau mỗi lần gửi:

1. **Per-session token:** tồn tại trong một session và được server chấp nhận ở nhiều request thuộc phiên đó. Tái sử dụng trong cùng phiên **có thể hoàn toàn đúng theo thiết kế**.
2. **Per-form/per-flow token:** gắn với một form, bước hoặc workflow, có thể được làm mới sau khi hoàn tất.
3. **Per-request/single-use token:** mỗi yêu cầu cần một token mới hoặc một token chưa sử dụng; replay có thể bị từ chối.
4. **Signed double-submit token:** cookie/token được kiểm tra theo cơ chế ký và ràng buộc session cụ thể; hành vi đổi token tùy thiết kế.

Đừng viết test “gửi lại token cũ mà vẫn được chấp nhận = có CSRF” khi hệ thống dùng **per-session synchronizer token**. Cần đánh giá tính **khó đoán, ràng buộc phiên, bảo vệ khỏi bên ngoài tạo/biết token và logic kiểm chứng** theo hợp đồng, không áp đặt chính sách single-use mà ứng dụng chưa hứa.

### 2.2. Chức năng nào thực sự đòi cập nhật dữ liệu động?

Giả sử một form có các trường:

~~~text
email=example-user@example.test
csrf_token=<dynamic-csrf-token>
version=7
flow_id=<dynamic-flow-id>
~~~

Những trường có nhiệm vụ khác nhau: `email` là input nghiệp vụ; `csrf_token` bảo vệ chống giả mạo; `version` phát hiện cập nhật chồng lấp; `flow_id` liên kết bước thao tác. Nếu gửi lại cùng request, server có thể trả lỗi do **một trong nhiều điều kiện**. Phải xác định từng điều kiện trước khi diễn giải phản hồi.

## 3. Các cơ chế chống CSRF phổ biến

### 3.1. Synchronizer token pattern

Mẫu phổ biến cho ứng dụng có server-side session:

1. Server tạo giá trị khó dự đoán, gắn với session người dùng.
2. Khi render form hoặc cung cấp bootstrap data, server đưa token cho chính ứng dụng/client.
3. Client gửi token trong trường hidden hoặc header được quy ước khi thực hiện thao tác thay đổi trạng thái.
4. Server kiểm tra giá trị và **từ chối** nếu thiếu/sai theo chính sách.
5. Token được cấp mới hoặc vô hiệu hóa theo vòng đời session/workflow phù hợp.

Thông thường cần tránh đưa token vào **URL/query string**, vì URL có thể xuất hiện trong browser history, log, analytics, referrer hoặc chia sẻ ngoài ý muốn. Không đưa token vào telemetry, message lỗi hoặc báo cáo scan dưới dạng thô.

~~~mermaid
sequenceDiagram
    participant U as Trình duyệt hợp lệ
    participant S as Ứng dụng
    U->>S: GET /account/settings (cookie phiên)
    S-->>U: Form / bootstrap có token theo cơ chế được duyệt
    U->>S: POST /account/email (cookie + CSRF token)
    S->>S: Xác thực, phân quyền, kiểm tra CSRF và input
    alt Token, quyền, dữ liệu hợp lệ
        S-->>U: Thao tác được xử lý
    else Token hoặc điều kiện khác không hợp lệ
        S-->>U: Phản hồi từ chối, không đổi trạng thái
    end
~~~

Đây là mô hình đơn giản hóa: vị trí lưu token và cơ chế truyền/kiểm tra thực tế tùy framework, kiểu SPA/server-rendered và cookie policy.

### 3.2. Double-submit cookie và ràng buộc phiên

Với phương án **double-submit**, phía client gửi một giá trị từ cookie dưới dạng một tham số hoặc header để server đối chiếu. Một thiết kế mạnh thường sử dụng **signed double-submit cookie ràng buộc với session**, tránh kiểu so khớp cookie/header trần mà kẻ tấn công có thể ảnh hưởng tới cookie trong một số cấu hình/domain.

Điểm cần đánh giá:

- Token có gắn với session/context chính xác không, hoặc có cơ chế ký không thể giả mạo phù hợp?
- Phạm vi cookie (`Domain`, `Path`), `Secure`, `SameSite` và khả năng tiêm/ghi đè cookie từ subdomain có rủi ro không?
- Client có thể lấy token để gửi header theo chính sách không?
- Server có thật sự kiểm tra token trên các phương thức/hành động cần bảo vệ?
- Cơ chế chống XSS có được xem xét? **XSS có thể phá vỡ giả định của nhiều phòng vệ CSRF**.

Một số ứng dụng SPA cố ý dùng cookie CSRF **không HttpOnly** để JavaScript đọc rồi gửi header. Điều đó **không đồng nghĩa cookie session xác thực** cũng được bỏ HttpOnly. Quyết định cần dựa trên cấu hình framework và threat model; không tự thiết kế token độc lập khi middleware bảo mật đã hỗ trợ.

### 3.3. SameSite, Origin/Referer và Fetch Metadata

Các biện pháp bổ sung có giá trị:

| Cơ chế | Lợi ích | Điều không nên suy ra |
| --- | --- | --- |
| `SameSite=Lax/Strict` | Hạn chế các trường hợp cookie được gửi cross-site | Không phải bảo đảm hoàn chỉnh cho mọi luồng browser, subdomain hay ngoại lệ |
| `Secure` cho cookie | Chỉ gửi cookie qua kết nối HTTPS trong điều kiện hỗ trợ | Không tự bảo vệ khỏi CSRF hoặc XSS |
| `HttpOnly` cho cookie phiên | Giảm khả năng JavaScript đọc trực tiếp cookie | Không ngăn browser tự gửi cookie và không thay CSRF check |
| Kiểm tra `Origin`/`Referer` | Có thể xác minh nguồn request theo chính sách và điều kiện giao thức | Cần xử lý trường hợp header vắng mặt/đặc biệt đúng cách; không dựa vào so chuỗi sơ sài |
| Fetch Metadata như `Sec-Fetch-Site` | Có thể giới hạn request cross-site không hợp lệ | Cần policy phù hợp với browser, client và các luồng hợp lệ |
| CORS | Giới hạn một số truy cập cross-origin theo browser | **Không phải** cơ chế chống CSRF toàn diện; form cross-site vẫn có thể gửi một số loại request |
| Bảo vệ XSS | Giảm khả năng mã lạ chạy trong origin ứng dụng | Không tự thay thế xác minh CSRF và phân quyền |

Việc chọn/ghép nhiều lớp phải tránh phá vỡ các luồng hợp lệ như login callback, tích hợp liên origin được duyệt hoặc ứng dụng mobile; mọi ngoại lệ cần có đánh giá và regression test.

### 3.4. Method và trạng thái thay đổi

Phía server nên tuân thủ ngữ nghĩa HTTP: thao tác có tác dụng thay đổi không nên được thực hiện chỉ vì một yêu cầu GET bình thường. Tuy nhiên, trong một ứng dụng thực tế có thể tồn tại **GET gây tác dụng phụ do lỗi thiết kế**. Khi kiểm chứng, không suy rằng **crawler chỉ theo link GET là vô hại**; cần xác định các đích nhạy cảm trước khi spider.

CSRF check thường tập trung vào các phương thức không được coi là an toàn (ví dụ POST, PUT, PATCH, DELETE), nhưng **phạm vi thực tế phụ thuộc framework và cấu hình**. Nếu server thực hiện đổi trạng thái bằng GET, cần sửa thiết kế và kiểm soát phù hợp; chỉ “bật CSRF mặc định” có thể chưa bảo vệ đường đi sai đó.

## 4. Nơi token xuất hiện trong HTML, SPA và API

### 4.1. Form server-rendered

Ví dụ một form được render bởi server có thể chứa trường hidden:

~~~html
<!-- HTML minh họa: token thật phải do server/framework cấp. -->
<form method="post" action="/account/email-change">
  <input type="email" name="email" value="demo@example.test">
  <input type="hidden" name="_csrf" value="<DYNAMIC_CSRF_TOKEN>">
  <button type="submit">Yêu cầu thay đổi email</button>
</form>
~~~

`_csrf` là tên trường phổ biến trong một số cấu hình, **không phải tên bắt buộc**. Framework có thể dùng tên khác, header thay thế hoặc token được mask; cách kiểm chứng phải dựa trên contract của ứng dụng.

Khi lập bản đồ, ghi **tên trường**, cách lấy token, điều kiện session/flow và hành vi hết hạn. Không chép giá trị thật vào ticket hoặc file Markdown.

### 4.2. SPA dùng header do ứng dụng cung cấp

Một SPA có thể lấy token từ nội dung bootstrap cùng origin hoặc endpoint được ứng dụng bảo vệ, rồi gửi trong header khi thực hiện yêu cầu:

~~~javascript
// Minh họa client: getCurrentCsrfToken() do ứng dụng cung cấp.
// Không hard-code token hoặc lấy giá trị từ site không tin cậy.
async function changeEmail(newEmail) {
  const token = await getCurrentCsrfToken();

  const response = await fetch("/api/account/email-change", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-TOKEN": token
    },
    body: JSON.stringify({ email: newEmail })
  });

  if (!response.ok) {
    // Phân biệt auth/session, CSRF, concurrency và input errors.
    throw new Error("Action was not accepted");
  }
}
~~~

Đây là **mã minh họa**, không phải hàm hoàn chỉnh: `getCurrentCsrfToken()` phải được định nghĩa theo API/config thực tế và có khả năng lấy token mới khi vòng đời yêu cầu. Tên header cũng thay đổi theo framework. Đừng dùng giá trị token cũ từ một fixture cho mọi user/session.

Nếu trình duyệt gửi **cookie phiên** tự động qua `credentials`, cần xét CSRF. Nếu ứng dụng chỉ dùng bearer token do JS chủ động gắn và không chấp nhận ambient cookies, mô hình rủi ro có thể khác; vẫn phải bảo vệ XSS, token storage, authorization và CORS.

### 4.3. Header, cookie, meta tag và response JSON

| Nguồn token | Cách phát hiện trong môi trường được phép | Bẫy thường gặp |
| --- | --- | --- |
| Hidden input trong DOM | Kiểm tra form đã render; đọc tên field | Form được tạo động, token chỉ có sau đăng nhập |
| HTML meta tag | Kiểm tra DOM/bootstrap HTML | Dữ liệu có thể stale sau rotate/session refresh |
| Cookie chống CSRF | Browser/proxy trong phiên test | Nhầm CSRF cookie với session cookie; bỏ qua ký/ràng buộc |
| Response JSON/bootstrap endpoint | Network và API contract | Token hết hạn hoặc endpoint cần session mới |
| Response header | Network tab theo request liên quan | Nhầm header auth/challenge với CSRF token |
| JavaScript state/store | Theo event flow của SPA | Token có thể được cập nhật khi nhận response mới |

**Không bật logging toàn bộ request/response** trong CI nếu trong đó có `Cookie`, `Authorization` hoặc giá trị chống CSRF thực. Lưu metadata, field name, trạng thái, timestamp và ID của test run; nội dung bí mật phải được redacted.

## 5. Token vòng đời: cấp, ràng buộc, sử dụng và vô hiệu hóa

Để đánh giá vì sao một request replay bị từ chối, cần hiểu **token state machine**:

~~~mermaid
stateDiagram-v2
    [*] --> Issued: Server cấp token/flow value
    Issued --> Accepted: Đúng phiên, luồng, chính sách và thời hạn
    Issued --> Rejected: Thiếu/sai phiên/sai scope/hết hạn
    Accepted --> Issued: Nếu thiết kế phát token mới
    Accepted --> Consumed: Với token single-use
    Consumed --> Rejected: Replay không còn hợp lệ
    Issued --> Invalidated: Logout/session rotate/flow cancel
    Invalidated --> Rejected: Gửi lại
~~~

Sơ đồ thể hiện **những khả năng**, không bắt buộc mọi hệ thống có cùng vòng đời. Per-session CSRF token có thể tiếp tục hợp lệ qua nhiều request. Nonce một lần thì cần cơ chế đánh dấu đã dùng hoặc kiểm tra tính mới theo đặc tả.

### 5.1. Những sự kiện làm thay đổi token

- Login thành công, logout, session regeneration hoặc thay user.
- Refresh trang/form, mở wizard mới, đổi bước trong luồng.
- Hoàn thành giao dịch một lần, sử dụng nonce/action token.
- Hết TTL hoặc timeout không hoạt động.
- Đổi session cookie, thiết lập lại thiết bị/role hay điều kiện bảo mật.
- Chuyển sang tab khác có cùng session và thay đổi trạng thái ứng dụng.
- Retry mạng, chuyển hướng, token exchange trong OAuth/OIDC.

Không đoán token rotate dựa trên số lần request: phải quan sát **cơ chế được ứng dụng hỗ trợ** và các signal hợp lệ, không cố dự đoán/sinh token thay server.

### 5.2. Session binding và token ở hai phiên khác nhau

Một bài test quan trọng là xác minh token từ **phiên A** không được chấp nhận thay token của **phiên B** đối với cơ chế yêu cầu session binding. Cần tách browser profile, cookie jar và tài khoản thử, tránh “lẫn phiên” khiến kết quả sai.

Tuy nhiên, **không chuyển token hoặc cookie thật giữa tài khoản/người dùng production**. Nếu muốn kiểm chứng ràng buộc, chỉ dùng tài khoản và session do owner cấp trong staging, theo kịch bản đã được duyệt, với thao tác vô hại hoặc có rollback.

### 5.3. Token lộ có thể làm mất tác dụng phòng vệ

Token hoặc nonce có thể lọt vào log, URL, browser history, analytics, lỗi JavaScript hoặc artifact CI. Một cơ chế chống CSRF mạnh vẫn phụ thuộc việc kẻ tấn công **không thể tự tạo/lấy giá trị hợp lệ** theo mô hình đe dọa. Cần kiểm tra:

- Token có vô tình xuất hiện trong query string hoặc URL redirect?
- Cookie `Domain`/`Path` có thể bị subdomain hoặc thành phần ngoài tin cậy ảnh hưởng?
- Trang có XSS, thư viện độc hại hoặc nội dung bên thứ ba chạy cùng origin không?
- Cache/proxy có phát lại bootstrap HTML chứa token của người khác không?
- Lỗi debug và test report có ghi token thô hoặc cookie không?

Không suy “có hidden token = chống CSRF chắc chắn”. Server phải **kiểm tra**, và cách tạo, ràng buộc, phân phối cũng phải phù hợp.

## 6. Tại sao ZAP hoặc proxy thường gặp lỗi với tham số động?

DAST gửi request tới ứng dụng đang chạy. Một proxy có thể thu được request hợp lệ lúc T1, nhưng ở T2:

- Token/nonce đã **bị tiêu thụ** hoặc hết hạn.
- Session cookie đã bị xoay, user logout hoặc role thay đổi.
- `version`/`If-Match` không còn phù hợp do bản ghi được cập nhật.
- `flow_id` thuộc wizard cũ hoặc một thao tác mới cần ID mới.
- `timestamp` hoặc chữ ký HMAC chỉ hợp lệ trong cửa sổ thời gian ngắn.
- Token phụ thuộc một **request khởi tạo** hoặc response từ bước trước mà scanner chưa thực hiện.
- CSRF token được tạo lại sau một lần submit hoặc frontend nhận token từ response.

Nếu scanner chỉ thay trường `email` nhưng giữ nguyên mọi trường khác của request cũ, kết quả có thể là **rejection do cơ chế bảo vệ**, chứ không phản ánh validation của trường email.

### 6.1. Ví dụ request với nhiều biến động

~~~http
POST /api/profile/change-email HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Cookie: SESSION=<TEST_SESSION_REDACTED>
X-CSRF-TOKEN: <FRESH_CSRF_TOKEN>
If-Match: "profile-version-7"

{"email":"new-demo@example.test","flowId":"<FRESH_FLOW_ID>"}
~~~

Để request hợp lệ, hệ thống có thể yêu cầu **cả token CSRF, session, version và flow ID**. Nếu request bị từ chối, phải đọc bằng chứng về pha nào thất bại; không kết luận ngay “CSRF chống tấn công” chỉ vì HTTP 403 hoặc “tham số email an toàn” chỉ vì không đổi được email.

### 6.2. Phân loại phản hồi tránh kết luận nhầm

| Quan sát | Giả thuyết cần kiểm chứng | Không được kết luận ngay |
| --- | --- | --- |
| 401 hoặc chuyển hướng login | Session hết hạn/không hợp lệ, auth flow khác | Tất cả phép thử bảo mật đều pass |
| 403 | CSRF fail, thiếu quyền hoặc chính sách khác | Có CSRF protection đúng và đầy đủ |
| 400/422 | Schema/input validation, thiếu field, signature không hợp lệ | Chắc chắn đã thử được logic nghiệp vụ |
| 409/412 | Xung đột version, `If-Match` không khớp | Request bị chặn vì CSRF |
| 419 (ở một số ứng dụng) | Token/session hết hạn theo quy ước framework | Mọi framework đều dùng 419 |
| 302 về form hoặc trang xác thực | Redirect theo session/CSRF/auth | Thao tác đã thành công hay thất bại |
| 200 với body báo lỗi | Ứng dụng dùng HTTP status không nhất quán | Thao tác đã thực sự được ghi |
| 200/204 và dữ liệu đã đổi | Có xử lý trạng thái ở server | Không còn lỗ hổng ở nhánh khác |

Mã HTTP chỉ là **một bằng chứng**. Cần xem phản hồi, hành vi server, log an toàn, database fixture và quyền kiểm thử để phân loại theo **nguyên nhân thực**.

## 7. Runbook xử lý token/nonce khi kiểm chứng bằng ZAP

ZAP có thể hỗ trợ context, authentication, session handling và xử lý **anti-CSRF token** trong một số chức năng/phương thức quét. Tên menu, tùy chọn, add-on và phạm vi tự động phụ thuộc **phiên bản ZAP đang dùng**. Vì vậy cần kiểm tra help/tài liệu bản cài và xác minh trên **request hợp lệ** trước khi mở rộng quét; không coi ZAP tự động xử lý mọi nonce hoặc flow token riêng của ứng dụng.

### Bước 1 — Xác nhận ROE và tạo dữ liệu test

- Xác định hostname, origin, path, API, thời gian và tài khoản được phép.
- Chỉ chọn hành động an toàn hoặc thao tác có dữ liệu fixture/rollback rõ ràng.
- Loại trừ các đường đổi quyền, xóa thật, thanh toán, gửi email/SMS ngoài mục tiêu hoặc tác vụ nặng.
- Tách phiên test, profile/browser và log khỏi dữ liệu người dùng thật.
- Ghi phiên bản ZAP, browser, ứng dụng, commit và cách kiểm tra được duyệt.

**Crawling không mặc nhiên vô hại**: thậm chí một GET sai thiết kế có thể tạo tác dụng phụ. Active scan là hoạt động riêng và không được tự bật khi chưa có quyền rõ ràng.

### Bước 2 — Thu một chuỗi thao tác hợp lệ

Trong browser test đã được cấp:

1. Đăng nhập bằng tài khoản fixture.
2. Mở form, quan sát cách token được cấp.
3. Chỉ **khi được phép**, thực hiện một thay đổi vô hại (ví dụ đổi tên hiển thị của tài khoản test).
4. Ghi **thứ tự request**, tên field/header/cookie và response code; không lưu giá trị secret thật.
5. Kiểm tra server có cấp token mới sau submit hoặc trong response tiếp theo hay không.

Trường hợp chưa được phép submit, có thể dừng ở **quan sát form và mapping tham số**. Không bỏ qua ràng buộc an toàn chỉ để có đủ dữ liệu kiểm thử.

### Bước 3 — Phân nhóm tham số

| Trường quan sát | Phân loại | Cách xử lý khi tái hiện |
| --- | --- | --- |
| `_csrf`, `X-CSRF-TOKEN` | CSRF token | Lấy từ nguồn chính thức và ràng buộc session; không hard-code |
| `state` trong callback authorization | OAuth state | Dùng luồng authorization hợp lệ có state tương ứng |
| `nonce` của OTP/action | Nonce/flow anti-replay | Không tái dùng nếu thiết kế one-time; khởi tạo flow mới |
| `version`, `If-Match` | Concurrency control | Lấy version của fixture hiện tại trước cập nhật |
| `timestamp`, `signature` | Request signing | Dùng client/test harness được duyệt để tạo đúng; không tắt ký |
| `requestId`, `correlationId` | Tracing/idempotency tùy contract | Không suy thay đổi có cần tái tạo hay giữ nguyên; đọc semantics |
| `email`, `displayName` | Input nghiệp vụ | Dùng giá trị giả; thay đổi có kiểm soát |
| `SESSION` cookie | Thông tin phiên | Quản lý qua browser/session handling; không sao chép giữa người dùng |

Không gắn nhãn tất cả trường thay đổi là “CSRF”. Một `idempotencyKey` phải có logic retry khác với một nonce single-use. Một `nonce` cùng tên có thể là CSP, OIDC hoặc hành động giao dịch; cần kiểm tra nơi phát sinh/tiêu thụ.

### Bước 4 — Cấu hình context, authentication và session

- Giới hạn **Context** hoặc phạm vi scan vào host/path được cấp.
- Chọn authentication/session management tương thích với ứng dụng và xác minh login thực sự thành công.
- Đặt dấu hiệu **logged-in**/**logged-out** có thể kiểm chứng, tránh coi response login là nội dung app.
- Cấu hình cách nhận biết/tự xử lý anti-CSRF token nếu phiên bản ZAP và chức năng đang dùng hỗ trợ.
- Với flow đặc biệt, cân nhắc script/session handling hoặc browser-based authentication do nhóm cho phép, **không tự sinh giả CSRF token**.
- Bảo vệ log và report, tránh xuất header `Cookie`, `Authorization` và token thật.

Nếu token thay đổi ở mỗi request, cần kiểm tra ZAP có thật sự **lấy token mới cùng phiên và bước đúng** trước request thử hay không. Một tính năng anti-CSRF được bật nhưng chỉ nhận tên field mà không lấy được token hợp lệ vẫn có thể cho kết quả sai.

### Bước 5 — Kiểm tra baseline hợp lệ

Trước bất kỳ test âm tính nào, gửi/quan sát **một yêu cầu đúng theo luồng của ứng dụng** trên dữ liệu test:

- Session còn sống, đúng role và đúng object fixture.
- Token đã được cấp bởi server và gửi trong vị trí đúng.
- Nonce/flowId/concurrency version còn hợp lệ.
- Request đến được handler mong đợi; tác dụng phụ được ghi và có cách hoàn nguyên.

Nếu baseline hợp lệ còn thất bại, **không đánh giá cơ chế chống CSRF từ kết quả âm tính tiếp theo**. Sửa authentication, token retrieval hoặc trạng thái dữ liệu trước.

### Bước 6 — Chỉ kiểm tra biến thể được phép

Khi đã có phê duyệt cho kiểm thử CSRF trên fixture:

- So với baseline, thử thiếu token hoặc token sai trong **cùng điều kiện session**.
- Với cơ chế cần ràng buộc phiên, kiểm tra trường hợp dùng token từ một **phiên thử độc lập**, không sử dụng tài khoản thật.
- Với per-request token/nonce, kiểm tra replay hoặc nonce đã tiêu thụ **theo đúng contract**, tránh đánh giá nhầm per-session token.
- Xem tác động thực tế: **không có cập nhật trạng thái** ở biến thể bị từ chối.
- Không “tắt CSRF trên server”, không bypass auth hoặc giả mạo chữ ký để làm một test DAST chạy được.

Nếu kiểm tra có thể đổi dữ liệu hoặc gửi thông báo, sử dụng fixture cô lập và kịch bản rollback. Nếu chưa có quyền, đánh dấu `NOT_EXECUTED` chứ không đoán kết quả.

### Bước 7 — Triage và lặp lại khi khác biệt

Khi request thử khác baseline, kiểm tra **từng giả thuyết**:

1. Token có còn mới/đúng phiên không?
2. Có sai quyền hoặc khác role không?
3. Có version/flow ID không còn hợp lệ?
4. Header, content type hoặc cookie có khác bản hợp lệ không?
5. Server có thực sự vào chức năng nghiệp vụ không?
6. Có redirect, retry, caching hoặc client tự động cập nhật token?
7. Có side effect nào đã diễn ra hoặc cần dọn dẹp?

Ghi kết quả theo **nguyên nhân**, không theo status code đơn lẻ. Nếu chưa chứng minh được, giữ `NEEDS_INVESTIGATION` hoặc `TEST_SETUP_FAILED`.

### Bước 8 — Hoàn nguyên và lưu bằng chứng an toàn

Khôi phục fixture, hủy token/session thử nếu quy trình yêu cầu, xóa file hoặc job sinh ra, kiểm tra người nhận thông báo giả, rồi lưu **report được redacted**. Bản báo cáo cần có test ID, phiên bản ứng dụng, vai trò, trạng thái, loại token và bằng chứng phản hồi; không cần chứa token thô.

## 8. Ví dụ Spring Security: để framework xử lý CSRF đúng chỗ

### 8.1. Cấu hình cơ bản cho ứng dụng dựa trên session cookie

Với một ứng dụng Spring Security có form login và phiên HTTP, CSRF protection thường được bật mặc định cho những yêu cầu thay đổi trạng thái theo chính sách framework. Có thể thể hiện cấu hình bảo vệ một cách tường minh như sau:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**", "/login").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

**Ví dụ chỉ là nền tảng:** cấu hình router/API, phiên bản Spring Security, form và cách đưa token tới client còn phải phù hợp thực tế. Không xem việc có `.csrf(Customizer.withDefaults())` là bằng chứng mọi endpoint và luồng đã được bảo vệ; còn phải xác minh matcher, loại authentication, CSRF token repository, entry point, custom filter và những đường bị bỏ qua.

### 8.2. Form render với Thymeleaf

Trong ứng dụng đã tích hợp Spring MVC, Security và Thymeleaf phù hợp, form có thể nhận thông tin CSRF qua request attribute:

~~~html
<!-- Ví dụ fragment Thymeleaf cho app dùng Spring Security. -->
<form th:action="@{/account/email-change}" method="post">
  <label>
    Email mới
    <input type="email" name="email" required>
  </label>
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Gửi yêu cầu</button>
</form>
~~~

Trong cấu hình Thymeleaf/Spring Security, cơ chế tích hợp form có thể **tự thêm hidden token** tùy template và cấu hình. Ví dụ trên làm rõ vị trí biến; không nên thêm trùng field một cách máy móc. Cần xác nhận HTML **đã render**, tên tham số và token được xử lý ở backend đang dùng.

Một số phiên bản Spring Security hỗ trợ token **được mask** hoặc sinh theo cơ chế deferred để giảm nguy cơ như BREACH; đừng so sánh hai giá trị chuỗi ở client để tự phán “token không hợp lệ” khi framework dùng cách mã hóa trình bày khác nhau. Điều quan trọng là server xác minh được yêu cầu đúng và từ chối yêu cầu không hợp lệ.

### 8.3. SPA và CookieCsrfTokenRepository

Spring Security có cơ chế `CookieCsrfTokenRepository` được dùng trong một số thiết kế SPA để JavaScript đọc một **cookie CSRF riêng** và đưa giá trị vào header. Ví dụ cấu hình thường được thảo luận:

~~~java
// MINH HỌA Ý TƯỞNG, không phải cấu hình đầy đủ cho mọi phiên bản:
// csrf.csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
~~~

**Cảnh báo quan trọng:**

- `withHttpOnlyFalse()` ở đây nói về **cookie CSRF** để JavaScript đọc, **không phải** cookie xác thực session.
- Phiên bản Spring Security và cách áp dụng `CsrfTokenRequestHandler`/BREACH masking có thể yêu cầu cấu hình đặc thù để SPA gửi đúng token dạng header.
- Cần xác minh token được cấp lúc login, cập nhật sau logout/rotate và được gửi đúng header.
- Không chỉ thêm cấu hình rồi suy rằng SPA đã an toàn; phải có kiểm thử hợp lệ/thiếu/sai token và authorization.

Nếu ứng dụng dùng JWT bearer header thực sự không có ambient cookies, **đánh giá kiến trúc trước** thay vì bắt buộc cùng cấu hình session-based. Không tắt CSRF hàng loạt chỉ để làm DAST dễ chạy.

### 8.4. Anti-pattern: tắt bảo vệ để scanner không bị từ chối

~~~java
// CẢNH BÁO: không áp dụng cách này để né lỗi test ở app dùng session cookie.
// http.csrf(csrf -> csrf.disable());
~~~

Một scanner không đưa được token mới **không phải** lý do hợp lệ để vô hiệu hóa phòng vệ. Nếu có endpoint thật sự không chịu rủi ro CSRF theo mô hình xác thực, mọi ngoại lệ/matcher phải có lý do, review và test; không bật `disable()` cho toàn bộ ứng dụng chỉ vì một job bị 403.

## 9. Mô hình OAuth/OIDC và nonce: xử lý đúng luồng, không phát lại tùy tiện

Đăng nhập liên kết có các tham số động riêng, quan trọng nhưng **không đồng nhất** với token CSRF của form.

### 9.1. OAuth authorization code + PKCE

Một luồng được phép có thể gồm:

~~~mermaid
sequenceDiagram
    participant B as Browser/Client
    participant A as Authorization Server
    participant C as Client Backend
    B->>C: Bắt đầu login
    C-->>B: Chuyển hướng với state và PKCE challenge
    B->>A: Authorization request
    A-->>B: Redirect với code và state
    B->>C: Callback code + state
    C->>C: Kiểm tra state thuộc đúng giao dịch
    C->>A: Token request kèm code_verifier phù hợp
    A-->>C: Kết quả token exchange nếu hợp lệ
~~~

Trong OIDC, khi dùng `nonce`, client cần kiểm tra giá trị nonce trong ID token **tương ứng giao dịch đã khởi tạo**. Mỗi field có chức năng và nơi kiểm tra riêng.

### 9.2. Vì sao replay callback cũ dễ tạo false alarm?

Một request callback `?code=...&state=...` có thể không dùng lại được sau khi code đã được đổi. Nếu ZAP chỉ gửi lại URL cũ, nhận lỗi `invalid_grant` hoặc state mismatch **không có nghĩa phát hiện lỗ hổng**, và cũng không chứng minh giao thức được bảo vệ đầy đủ.

Khi kiểm chứng trong scope:

- Bắt đầu **luồng đăng nhập mới** qua ứng dụng, không hard-code code/state cũ.
- Giữ session, redirect chain và browser profile tương ứng.
- Để thư viện OAuth/OIDC chính thức thực hiện PKCE, state/nonce check.
- Xác minh callback và lưu trạng thái thành công/thất bại ở mức metadata, không lưu authorization code, ID token hoặc client secret.
- Không tự viết proxy script để đoán hoặc vô hiệu hóa `state`/`code_verifier` chỉ để replay.

Nếu phát hiện thư viện tùy biến bỏ qua kiểm tra `state` hoặc `nonce`, đó là đối tượng code review/SAST và integration test riêng; cần bằng chứng về contract và luồng thực tế trước khi kết luận.

## 10. Các tham số đổi theo request khác: version, chữ ký và idempotency

### 10.1. Optimistic locking với ETag hoặc version

Giả sử client đọc tài nguyên và thấy:

~~~http
GET /api/profile HTTP/1.1
Host: staging.example.test
Accept: application/json
~~~

Server trả metadata phiên bản:

~~~http
HTTP/1.1 200 OK
ETag: "v7"
Content-Type: application/json

{"displayName":"Demo"}
~~~

Khi cập nhật, client gửi:

~~~http
PATCH /api/profile HTTP/1.1
Host: staging.example.test
Content-Type: application/json
If-Match: "v7"
X-CSRF-TOKEN: <FRESH_TEST_CSRF>

{"displayName":"Demo Updated"}
~~~

Nếu bản ghi đã lên phiên bản `v8`, server có thể từ chối với `412 Precondition Failed` theo contract. Đây là **kiểm soát đồng thời**, không phải dấu hiệu CSRF. Khi kiểm thử, cần lấy `ETag` mới từ response hợp lệ; không được chỉnh backend để bỏ kiểm tra version chỉ nhằm làm request chạy.

### 10.2. Idempotency key và retry

Trong API tạo một giao dịch logic, cùng một `Idempotency-Key` có thể dùng cho **retry của cùng thao tác** nhằm tránh tạo nhiều giao dịch khi mạng chập chờn. Ngược lại, tạo **giao dịch mới** có thể cần key mới. Nếu test harness sinh key ngẫu nhiên mới cho **mỗi retry**, test có thể vô tình tạo nhiều side effect; nếu giữ một key cũ cho nhiều thao tác khác nhau, server có thể từ chối.

Phân loại theo **contract API**:

| Hành động | Cách dùng key cần xem xét |
| --- | --- |
| Retry đúng một request logic do mạng lỗi | Thường giữ key của thao tác đó để deduplicate |
| Tạo request logic mới | Thường dùng key mới |
| Đổi nội dung nhưng giữ key | Có thể bị từ chối hoặc tạo xung đột theo server contract |
| Đánh giá token CSRF | Không lấy idempotency key thay cho CSRF token |

Khi có tác dụng phụ như thanh toán, đặt hàng hoặc gửi thông báo, **không dùng môi trường sản xuất** để thử hành vi retry nếu chưa có kịch bản và quyền rõ ràng.

### 10.3. HMAC/timestamp signatures

Một API có thể ký request dựa trên `timestamp`, body, path, nonce và khóa bí mật. Thay một field mà không tạo lại chữ ký sẽ gây lỗi signature, ngay cả khi input nghiệp vụ hoàn toàn hợp lệ.

Với DAST có ủy quyền:

1. Dùng **SDK/client test chính thức** hoặc một signer test được owner cung cấp.
2. Ghi contract: trường nào được ký, thời hạn, nonce, thứ tự chuẩn hóa, account/scope.
3. Không nhúng secret thật vào script hoặc output của proxy.
4. Không tự gỡ bước verify signature phía server.
5. Khi có lỗi, phân biệt **signature mismatch** với lỗi của endpoint nghiệp vụ cần kiểm chứng.

Việc chữ ký phải cập nhật khi body đổi **không đồng nghĩa** cùng một loại token chống CSRF; hai cơ chế có rủi ro và mục đích khác nhau.

## 11. Viết ca kiểm thử có đối chứng (positive/negative/edge)

Chọn một hành động **đổi tên hiển thị** của tài khoản test trong staging (thao tác có thể hoàn nguyên), không chọn thanh toán, thay role hay xóa dữ liệu.

### 11.1. Ma trận kiểm chứng bảo vệ

| Ca | Điều kiện | Yêu cầu mong đợi | Cách kết luận |
| --- | --- | --- | --- |
| BASE-01 | Session test hợp lệ, CSRF token đúng, dữ liệu hợp lệ | Thao tác được xử lý theo hợp đồng | Kiểm soát dương cho test setup |
| CSRF-01 | Cùng session/quyền, **thiếu** CSRF token | Bị từ chối nếu endpoint nằm trong scope CSRF | Kiểm tra không có side effect |
| CSRF-02 | Cùng session/quyền, token **sai/giả** | Bị từ chối | Kiểm tra response và trạng thái server |
| CSRF-03 | Token từ session test khác | Bị từ chối khi thiết kế yêu cầu session binding | Xác minh hai phiên và cách bind |
| CSRF-04 | Dùng lại token đúng của cùng session | Theo cơ chế per-session/per-request đã công bố | Không gắn nhãn lỗi nếu token được phép dùng lại |
| AUTH-01 | Session hết hạn, token có vẻ hợp lệ | Không được thực hiện thao tác | Phân biệt auth failure với CSRF failure |
| AUTHZ-01 | User test không có quyền sửa tài nguyên | Bị từ chối ngay cả khi CSRF hợp lệ | Phân biệt phân quyền và CSRF |
| FLOW-01 | Nonce/flow ID bị dùng lại sau bước single-use | Bị từ chối nếu contract yêu cầu one-time | Không tổng quát hóa cho mọi CSRF token |
| CONC-01 | `If-Match`/version cũ | Từ chối cập nhật theo concurrency contract | Không xem là CSRF pass |
| INPUT-01 | Input không hợp lệ nhưng CSRF đúng | Validation phản hồi theo contract | Xác nhận request đã tới validation |
| UNSCOPED | Hành động chưa được phê duyệt thử | **NOT_EXECUTED** | Ghi gap, không gửi request |

**Test setup phải qua BASE-01** mới có căn cứ so sánh các case khác. Cùng giá trị input với hai token khác nhau có thể nhận response khác vì auth, flow hoặc version; cần cố định những điều kiện không phải đối tượng test.

### 11.2. Phân biệt test một thuộc tính với test toàn bộ hệ thống

Một yêu cầu thiếu token bị từ chối chỉ chứng minh **điều kiện thử đó** bị từ chối. Muốn khẳng định việc bảo vệ theo scope đã định, cần kiểm tra:

- Các HTTP methods và endpoint thay đổi trạng thái được owner liệt kê.
- Các đường bypass/ngoại lệ trong cấu hình filter và reverse proxy.
- Session binding và token issuance theo chính sách.
- Vai trò và phân quyền ở server.
- Trạng thái đăng nhập, logout và token rotation.
- Cách ứng dụng xử lý form, SPA requests và non-browser clients.

Số case cần chọn theo rủi ro và ROE. Không khuyến khích quét toàn bộ chức năng có tác dụng phụ chỉ để tăng coverage.

## 12. SAST giúp tìm chỗ nào, DAST chứng minh được điều gì?

SAST và DAST bổ sung lẫn nhau:

| Câu hỏi | SAST: Semgrep/CodeQL và review | DAST: ZAP/browser/test tích hợp |
| --- | --- | --- |
| CSRF có bị tắt trong cấu hình Spring? | Tìm `csrf.disable()` hoặc matcher bỏ qua trong phạm vi rule | Kiểm tra hành vi thực tế của endpoint có cookie |
| Endpoint nào làm đổi trạng thái? | Tìm controller mapping, service và phương thức thay đổi dữ liệu | Quan sát request/side effect trên staging |
| Token có thực sự được kiểm tra? | Xem middleware/filter và code verify, framework config | So baseline với thiếu/sai token và trạng thái server |
| Session binding có phù hợp? | Review cách tạo/lưu/verify token và scope | Dùng hai session test theo kịch bản được duyệt |
| Nonce có bảo vệ replay? | Đọc logic đánh dấu đã dùng/hạn dùng và model | So hành vi request mới vs replay trên fixture |
| OAuth state/nonce có được verify? | Xem config thư viện và callback implementation | Quan sát luồng hợp lệ, kiểm chứng trong sandbox chuyên dụng |
| Token có bị rò rỉ? | Theo log, URL, response, cache và sink nhạy cảm | Quan sát đường truyền và phản hồi trong phiên thử đã được cấp |
| Lỗi token gây false alarm scanner? | Biết contract và code xử lý token | Kiểm tra đúng phiên, token mới, flow/version và response |

ZAP không thể tự suy ra mọi contract bên trong. Một request bị 403 có thể do **CSRF, authz hoặc WAF**. Semgrep tìm thấy `csrf.disable()` cũng không tự chứng minh một API stateless không dùng credential ambient là có thể bị CSRF; cần xem config đầy đủ và threat model.

### 12.1. Ví dụ rule Semgrep tín hiệu cho Java/Spring

~~~yaml
# Ví dụ minh họa: phát hiện lời gọi tắt CSRF ở cấu hình Java.
# Cần kiểm thử với Semgrep, parser và version đang dùng.
rules:
  - id: spring-csrf-disabled-review
    languages: [java]
    severity: WARNING
    message: "CSRF bị tắt; cần đánh giá mô hình xác thực và các endpoint."
    pattern: $HTTP.csrf($C -> $C.disable())
~~~

Đây là **dấu hiệu cần review**, không phải kết luận mọi cấu hình `disable()` chắc chắn có lỗ hổng. Rule có thể bỏ sót các biến thể DSL, matcher/extension hoặc cấu hình ở file khác; nếu sản phẩm dùng JWT/stateless đúng nghĩa, kết luận phụ thuộc khả năng browser tự gắn credential.

### 12.2. Positive và negative fixtures minh họa

~~~java
// Đây là những đoạn trong cùng context có HttpSecurity http.
// Chỉ là fixture cho rule ở trên, không dùng để triển khai production.
class CsrfRuleFixtures {
    void disableCsrf(HttpSecurity http) throws Exception {
        // ruleid: spring-csrf-disabled-review
        http.csrf(csrf -> csrf.disable());
    }

    void keepDefaultCsrf(HttpSecurity http) throws Exception {
        // ok: spring-csrf-disabled-review
        http.csrf(org.springframework.security.config.Customizer.withDefaults());
    }
}
~~~

Để kiểm thử rule, dùng annotation `ruleid`/`ok` theo convention và CLI Semgrep phù hợp với phiên bản cài; ca negative **không khớp rule** chưa có nghĩa application được bảo vệ CSRF trên mọi route. Ca `disableCsrf` có thể cần review môi trường trước khi xác nhận severity.

### 12.3. CodeQL và khoảng trống mô hình

CodeQL có thể phân tích các đường gọi trong Java/Spring hoặc các implementation tùy biến của token/session khi query/model phù hợp. Tuy vậy:

- Một checker dựa trên tên `verifyCsrfToken()` có thể tạo FP nếu phương thức chỉ đọc nhưng không kiểm tra.
- Một custom filter qua thư viện nội bộ có thể bị bỏ sót nếu model thiếu.
- Những tính chất như token **không thể đoán** hoặc nonce **không lặp qua nhiều phiên** thường cần thêm lập luận, kiểm thử và kiến thức runtime; không suy ra từ việc “có SecureRandom”.
- Nếu module chứa filter/controller không được extract, CodeQL có thể không thấy đường nguy hiểm; đó là **coverage gap**.

Viết positive/negative/edge fixtures có review độc lập để kiểm chứng query trước khi dùng làm gate, tránh tắt cả bộ query khi chỉ có một cảnh báo sai.

## 13. Phân loại TP, FP, FN và lỗi kiểm thử

| Tình huống | Kết luận phù hợp | Hành động |
| --- | --- | --- |
| Cookie-session endpoint thay trạng thái và nhận request không token từ phiên thử trái contract | Có khả năng **TP** cần xác minh đầy đủ | Ghi điều kiện, side effect, fix và regression |
| Form có hidden token nhưng server không validate | **Vấn đề bảo vệ** nếu threat model phù hợp | Kiểm tra middleware, các đường bypass và test lại |
| API chỉ dùng bearer token không ambient cookie; rule chung báo “thiếu CSRF token” | **Có thể FP** theo contract CSRF sau review | Thu hẹp rule/model, giữ test cho cookie-session |
| DAST nhận 403 vì session hết hạn | **TEST_SETUP_FAILED** / auth issue | Làm mới session và baseline, không ghi CSRF pass |
| DAST nhận 412 do version cũ | **Concurrency conflict** | Lấy version mới trước khi test thuộc tính khác |
| ZAP không refresh nonce single-use | **DYNAMIC_PARAMETER_HANDLING_FAILED** | Bổ sung flow initialization/session handling |
| Rule không phát hiện endpoint đổi trạng thái ngoài CSRF matcher | **FN** nếu thuộc scope đã cam kết | Thêm positive fixture và sửa rule/model |
| Scanner không quét Java class chứa filter | **COVERAGE_INCOMPLETE** | Sửa build/extraction, chưa tính TN |
| User test không được phép sửa tài nguyên | **AUTHZ_REJECTION** | Phân biệt với CSRF; chỉ test thêm nếu có phê duyệt |
| Chưa xác định token nào bị rotate | **NEEDS_INVESTIGATION** | Review contract và log đã redacted |

**False positive** là cảnh báo SAST/DAST sai so với ground truth và hợp đồng phát hiện đã xác minh. **Risk acceptance** là chấp nhận một vấn đề có thật, không được đổi nhãn TP thành FP cho tiện quản trị.

### 13.1. Mẫu phiếu triage

~~~yaml
# Mẫu hồ sơ redacted, không phải cấu hình ZAP.
case:
  id: "AUTH-SESSION-CSRF-006"
  app: "demo-profile"
  environment: "authorized-staging"
  commit: "abc1234"
  role: "customer-test"
  method: "POST"
  path_pattern: "/api/account/email-change"
  authentication: "session-cookie"
  dynamic_parameters:
    - name: "X-CSRF-TOKEN"
      scope: "session-or-flow; verify contract"
      value: "<REDACTED>"
    - name: "flowId"
      scope: "flow"
      value: "<REDACTED>"
  baseline:
    result: "valid request accepted on test fixture"
    side_effect: "fixture email-change recorded"
  variation:
    change: "omit CSRF token"
    observed_result: "rejected; no fixture update"
  conclusion: "works for this case; broader scope not inferred"
  evidence_ref: "REDACTED-TEST-RUN-042"
  next_action: "check other approved state-changing routes"
~~~

Trong báo cáo thật, tránh ghi token/flowId thô ngay cả trong YAML mẫu. Các trường `baseline` và `observed_result` chỉ được điền khi **đã thực hiện test thực tế** trong phạm vi có phép.

## 14. Tích hợp kiểm tra vào CI/CD không làm giảm an ninh ứng dụng

Một pipeline tốt tách **unit/integration test cơ chế token**, **SAST của cấu hình mã** và **DAST có kiểm soát** trong staging:

~~~mermaid
flowchart LR
    A["PR đổi auth/session/form/API"] --> B["SAST: Spring Security, filter, matcher, token handling"]
    B --> C["Unit/MockMvc tests: valid/missing/invalid token"]
    C --> D["Deploy staging với account và dữ liệu giả"]
    D --> E["Browser/ZAP DAST có scope; refresh token đúng flow"]
    E --> F{"Auth, token, concurrency và coverage hợp lệ?"}
    F -->|Không| G["Lỗi setup/coverage hoặc finding cần triage"]
    F -->|Có| H["Review bằng chứng và xác minh side effect"]
    G --> I["Fix, regression hoặc exception có owner"]
    H --> I
    I --> J["Lưu report redacted, so sánh thay đổi theo phiên bản"]
~~~

### 14.1. Kiểm thử Spring với MockMvc theo ngữ nghĩa

Trong một dự án Spring Security Test đã cấu hình đúng, có thể viết integration test với **MockMvc** để xác minh request có/không có CSRF token theo contract. Đoạn sau **minh họa hướng kiểm thử**, không phải test class đầy đủ có thể chạy không chỉnh sửa:

~~~java
// Mô tả ý tưởng, giả sử MockMvc mvc đã được khởi tạo và có user test.
// static import: post(...), csrf(), user(...), status().

// Baseline: test fixture và token hợp lệ.
mvc.perform(post("/api/profile/display-name")
        .with(user("fixture-user"))
        .with(csrf())
        .param("displayName", "Demo Updated"))
    .andExpect(status().is2xxSuccessful());

// Negative: cùng user/endpoint, thiếu token nếu CSRF được yêu cầu.
mvc.perform(post("/api/profile/display-name")
        .with(user("fixture-user"))
        .param("displayName", "Demo Updated"))
    .andExpect(status().isForbidden());
~~~

**Các điều kiện quan trọng:**

- Chỉ áp dụng nếu app và filter chain **thực sự yêu cầu CSRF** cho endpoint; nếu matcher bỏ qua hoặc API có contract khác, kỳ vọng phải được xem lại.
- `status().isForbidden()` là một kỳ vọng thường gặp trong cấu hình minh họa, **không phải chuẩn bắt buộc** cho mọi framework/exception handler.
- Môi trường test có thể cần security context, CSRF token repository và cách thiết lập session phù hợp.
- Phải xác nhận **trạng thái dữ liệu không bị đổi** khi request bị từ chối; chỉ so mã HTTP là chưa đủ.
- Tùy phiên bản `spring-security-test`, kiểu request, endpoint, body và builder có cú pháp khác; điều chỉnh theo API thực tế.

Không nên thay kiểm tra server bằng việc xem frontend có gắn header CSRF hay không: server phải từ chối request thiếu/sai theo chính sách.

### 14.2. Ba lớp quality gate

| Lớp | Test bắt buộc theo rủi ro | Khi nào cần chặn hoặc triage |
| --- | --- | --- |
| **SAST/Code Review** | Không tắt CSRF vô căn cứ; matcher và flow token được review | Có thay đổi bảo vệ ở endpoint cookie-session |
| **Integration tests** | Request hợp lệ, thiếu/sai token, quyền, session hết hạn, replay nếu contract single-use | Positive baseline không qua hoặc negative tạo side effect |
| **DAST staging** | Đúng phiên, token refresh, kết quả thực tế, giới hạn scope và tác dụng phụ | Test setup/coverage fail, finding cần xác minh hoặc ứng dụng không nhất quán |

**Không cho phép job quét tự động tắt bảo vệ CSRF** hay dùng một session production để vượt lỗi kiểm thử. Nếu không tự động xử lý được nonce, ghi coverage gap và dùng kịch bản browser/integration test phù hợp với quyền.

### 14.3. Lưu metadata nhưng không lưu bí mật

Nên lưu:

- Commit/build, phiên bản Spring/Security, ZAP và rule/query pack.
- Endpoint/path pattern, method, role, trạng thái session dưới dạng mô tả.
- Tên header/field token, kiểu vòng đời (per-session/per-flow/per-request), vị trí cấp token.
- Kết quả baseline và negative test, mã HTTP kèm hành vi server.
- Tình trạng `SCAN_FAILED`, `COVERAGE_INCOMPLETE` hoặc `NEEDS_INVESTIGATION`.
- Owner, issue, quyết định triage, regression test và cách hoàn nguyên.

Không nên lưu `Set-Cookie`/`Cookie`, `Authorization`, CSRF token thô, OAuth code, ID token, PKCE verifier, secret signing key hoặc body chứa thông tin cá nhân. Nếu công cụ bắt buộc giữ request để debug, áp dụng cơ chế redaction/quyền truy cập/retention đã được duyệt.

## 15. Những sai lầm phổ biến

| Sai lầm | Vì sao dễ sai? | Cách xử lý |
| --- | --- | --- |
| Xem mọi token thay đổi là CSRF token | Nonce, ETag, OAuth state và signature có ý nghĩa khác | Xác định contract và nơi verify |
| Replay request cũ rồi suy “CSRF an toàn” vì 403 | Có thể do session, flow ID, concurrency hoặc quyền | So baseline cùng điều kiện, kiểm tra side effect |
| Xem CSRF token per-session tái sử dụng là lỗ hổng | Per-session token có thể hợp lệ qua nhiều POST | Đánh giá khả năng giả mạo/ràng buộc, không ép single-use |
| Tắt `csrf.disable()` để ZAP quét được | Loại bỏ lớp bảo vệ thật của cookie-session app | Sửa cơ chế lấy token cho test; giữ bảo vệ |
| Chỉ kiểm tra hidden input có mặt | Server có thể không validate; token có thể không ràng buộc phiên | Test request thiếu/sai và xem server state |
| Tin rằng CORS luôn chặn CSRF | Một số loại request vẫn được browser tạo | Kiểm tra SameSite/token/origin policy theo threat model |
| Lưu token trong query string hoặc report | Rò qua log, history, referrer, artifact | Truyền theo cơ chế an toàn và khử dữ liệu |
| Dùng một cookie jar cho nhiều vai trò | Lẫn session khiến triage sai | Tách profile/test accounts |
| Tạo `Idempotency-Key` mới cho từng retry | Có thể tạo tác dụng phụ nhiều lần | Theo contract, giữ key cho cùng thao tác |
| Tái dùng OAuth `code`/`state` đã xử lý | Flow one-time hoặc hết hạn nên fail | Bắt đầu luồng login mới đúng giao thức |
| Không kiểm tra tác động thật | Status 200/403 có thể không phản ánh cập nhật | Đối chiếu fixture/server state đã được phép |
| Gán mọi scan 0 finding là an toàn | Request có thể bị từ chối trước handler | Báo lỗi auth/token/coverage riêng |
| Tự tăng concurrency của crawler | Nonce/flow và dữ liệu test có thể xung đột | Giới hạn tải và state isolation |
| Tắt rule SAST vì API có vẻ stateless | Có thể vẫn chấp nhận ambient cookie | Kiểm tra đầy đủ đường auth và threat model |

## 16. Bài tập tình huống

### Tình huống A — CSRF token giữ nguyên qua nhiều POST

Một ứng dụng Spring dùng cookie session, phát token khi vào form. Hai POST hợp lệ trong cùng phiên gửi cùng token và đều thành công.

**Câu hỏi:** có đủ bằng chứng kết luận CSRF không?

**Gợi ý:** chưa. Nếu thiết kế là **per-session synchronizer token**, điều đó có thể đúng. Cần xác minh token khó đoán, được kiểm tra, ràng buộc phiên và request thiếu/sai bị từ chối; đồng thời xem các phòng vệ và endpoint thuộc phạm vi.

### Tình huống B — ZAP trả 403 ở mọi request

ZAP replay một request đổi email đã thu từ browser lúc trước; response là 403. Browser hiện cũng đã tự logout vì hết phiên.

**Câu hỏi:** có thể báo “CSRF protection PASS” không?

**Gợi ý:** không. Cần sửa **authentication/session setup**, lấy token mới, kiểm tra baseline thành công với fixture rồi mới thử biến thể thiếu/sai token. 403 có thể do session hoặc authz; không tự phân loại.

### Tình huống C — Request vừa có CSRF token vừa có ETag

Một endpoint PATCH yêu cầu `X-CSRF-TOKEN` và `If-Match`. ZAP thay field business nhưng dùng ETag cũ, nhận 412.

**Câu hỏi:** test CSRF đã hợp lệ chưa?

**Gợi ý:** chưa xác minh được. 412 thường phù hợp với kiểm soát đồng thời. Lấy ETag/version mới của fixture, giữ CSRF/session đúng, sau đó mới đánh giá riêng thuộc tính CSRF.

### Tình huống D — Nonce chỉ một lần nhưng scanner retry

Một flow xác minh hành động cấp `actionNonce` chỉ dùng một lần. Request thành công, nhưng proxy tự gửi lại cùng request để thử dữ liệu khác và bị từ chối.

**Câu hỏi:** nên thay đổi server hay test harness?

**Gợi ý:** không tắt one-time check. Mỗi thao tác mới cần khởi tạo một **flow hợp lệ** và lấy nonce mới từ nguồn chính thức; nếu chỉ retry cùng thao tác, áp dụng contract retry tương ứng. Ghi giới hạn tự động hóa nếu chưa hỗ trợ.

### Tình huống E — OAuth callback bị từ chối

Tester gửi lại `code`/`state` cũ sau khi login đã hoàn tất, nhận lỗi liên quan authorization code.

**Câu hỏi:** có phải bug trong OAuth không?

**Gợi ý:** không suy như vậy. Authorization code thường không dùng lại sau exchange, `state` gắn với giao dịch. Muốn test, cần khởi tạo luồng mới, đúng cookie/session, PKCE và nonce khi áp dụng; không vô hiệu hóa check.

### Tình huống F — Rule báo csrf.disable() là HIGH

Một rule Semgrep phát hiện `http.csrf(csrf -> csrf.disable())` trong Java. Nhóm nói API chỉ dùng bearer header nhưng đồng thời có filter nhận cookie phiên cho một số route.

**Câu hỏi:** nên gắn nhãn FP ngay không?

**Gợi ý:** không. Cần lập bản đồ những endpoint chấp nhận cookie, session auth và hành động thay đổi trạng thái; review security matcher và browser behavior. Nếu cookie-based route không có phòng vệ phù hợp, có rủi ro thật. Nếu kiến trúc không có ambient credentials cho toàn bộ scope, verdict phải dựa trên bằng chứng.

### Tình huống G — Test thiếu token trả 200

Một POST không gửi CSRF token vẫn trả HTTP 200, nhưng body là trang login và bản ghi fixture không thay đổi.

**Câu hỏi:** có thể kết luận bỏ qua CSRF không?

**Gợi ý:** không. Cần phân biệt response HTTP với auth redirect/HTML login và kiểm tra session còn hợp lệ. Baseline có token phải thật sự tới được handler trước khi thử thiếu token.

### Tình huống H — Token xuất hiện trong URL

Một SPA đưa token chống CSRF vào `/change-email?csrfToken=...` và URL được gửi tới hệ thống analytics.

**Câu hỏi:** phát hiện nào cần ghi và sửa theo hướng nào?

**Gợi ý:** có nguy cơ **rò token qua URL/log/analytics**. Xác minh loại token, khả năng sử dụng lại và quyền truy cập dữ liệu; ưu tiên chuyển sang kênh truyền/kiểm tra được framework hỗ trợ, hạn chế lưu log/referrer và xử lý các giá trị đã lộ theo quy trình.

## 17. Checklist xử lý token động an toàn

### Trước khi kiểm thử

- [ ] Có ROE rõ host/path, thời gian, quyền, tài khoản test và giới hạn request.
- [ ] Phân loại các thao tác có side effect; chỉ chọn fixture/rollback được phép.
- [ ] Ghi commit/build, framework, browser, ZAP/engine version và bộ rule.
- [ ] Phân biệt cookie-session, bearer-header, OAuth/OIDC và luồng client khác.
- [ ] Xác định tên, nguồn, vị trí gửi và vòng đời của CSRF token/nonce/version/signature.

### Khi thu thập và phát lại request

- [ ] Đã có baseline hợp lệ dưới cùng session/role/flow.
- [ ] Không lấy token/flow ID cũ rồi dùng cho mọi request nếu cơ chế yêu cầu đổi mới.
- [ ] Với token per-session, không nhầm tái sử dụng hợp lệ với lỗ hổng.
- [ ] Đã phân biệt session expiry, authorization, CSRF, version và input errors.
- [ ] Không lẫn cookie jar giữa người dùng, phiên hoặc các ca kiểm thử.
- [ ] Không vô hiệu hóa phòng vệ trên server để scanner hết lỗi.
- [ ] Nếu chức năng ZAP không tự xử lý tham số động, có test harness được duyệt hoặc ghi gap.
- [ ] Đã kiểm tra **tác động thực tế** chứ không chỉ status code.

### Với Spring, SAST và CI/CD

- [ ] Cấu hình CSRF, matcher, session và client header/form được review.
- [ ] SPA gửi token đúng cách theo phiên bản Spring Security và vòng đời thực tế.
- [ ] Có integration tests cho request hợp lệ, thiếu/sai token, quyền và phiên hết hạn.
- [ ] Nonce single-use/OAuth state/PKCE/concurrency được test theo **đúng contract**.
- [ ] Semgrep/CodeQL được dùng đúng phạm vi, findings và FP/FN được xác minh.
- [ ] Lỗi parser/build/extraction, auth setup và dynamic token handling được báo riêng.
- [ ] CI không chứa token/cookie/secret trong fixture, log hoặc report không kiểm soát.
- [ ] Có owner, kết luận, regression test và hoàn nguyên dữ liệu test.

## Ghi nhớ

**Xử lý CSRF token, nonce và tham số thay đổi theo từng yêu cầu là quản lý đúng trạng thái giao dịch — không phải sao chép request cũ rồi thay mỗi dữ liệu đầu vào.** CSRF token cần được đánh giá theo threat model của ứng dụng có credential tự động gửi và có thể là **per-session hoặc per-request**. Nonce chống phát lại, OAuth state/OIDC nonce, PKCE, idempotency key, ETag và chữ ký có **mục đích, nguồn và vòng đời khác nhau**. Khi dùng ZAP, trước tiên bảo đảm **baseline hợp lệ**, session/role đúng và các trường động được lấy từ nguồn chính thức; sau đó mới kiểm chứng các biến thể được ủy quyền, xem cả hành vi server và tác dụng phụ. Kết hợp SAST (Semgrep, CodeQL), integration tests và DAST để phát hiện lỗi thực, giảm cảnh báo sai, ghi rõ phần chưa kiểm tra và duy trì phòng vệ thay vì tắt nó để pipeline chuyển màu xanh.
