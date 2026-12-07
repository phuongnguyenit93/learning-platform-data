# Chuẩn bị cách đăng nhập kiểm thử cho MFA hoặc SSO theo thỏa thuận

## 1. Bối cảnh và mục tiêu

Trong module **DEVSECOPS_SAST_DAST**, DAST (Dynamic Application Security Testing) dùng ứng dụng đang chạy để kiểm tra hành vi thực tế; SAST (Static Application Security Testing) như **Semgrep** và **CodeQL** giúp tìm vấn đề trong mã nguồn. Với ứng dụng yêu cầu **MFA (Multi-Factor Authentication)** hoặc **SSO (Single Sign-On)**, một phép quét DAST không được chuẩn bị kỹ có thể chỉ quan sát **trang đăng nhập, trang lỗi xác thực hoặc trang của tài khoản không đúng quyền**. Báo cáo có ít cảnh báo khi đó **không chứng minh phần ứng dụng sau đăng nhập an toàn**.

Bài thuộc chương **Đăng nhập và phiên**. Chủ đề trực tiếp là **chuẩn bị cách đăng nhập kiểm thử MFA hoặc SSO theo thỏa thuận**: xác định phạm vi được phép, thiết lập tài khoản/tenant và thiết bị xác thực thử, chọn cơ chế giữ phiên cho công cụ như **OWASP ZAP**, xác minh ngữ cảnh quyền của mỗi request, rồi báo cáo chính xác những gì đã hoặc chưa được kiểm thử.

Sau khi học, bạn có thể:

1. Phân biệt **xác thực, MFA, SSO, phân quyền và quản lý phiên** trong một chuỗi kiểm thử DAST.
2. Lập thỏa thuận bằng văn bản về **đích kiểm thử, IdP, phương thức MFA, vai trò, dữ liệu, lịch chạy, tác dụng phụ và liên hệ xử lý sự cố**.
3. Chuẩn bị luồng đăng nhập qua **OIDC/OAuth 2.0, SAML, session cookie** và các loại MFA như **TOTP, WebAuthn/passkey, push và mã OTP**, trong phạm vi do bên sở hữu phê duyệt.
4. Cấu hình cách **đăng nhập/nhận biết trạng thái đã đăng nhập/đăng xuất** cho ZAP và test client, không tự coi HTTP 200 là bằng chứng xác thực thành công.
5. Chọn chiến lược tự động hóa phù hợp cho **CI/CD**: xác thực thật trong staging khi khả thi, kiểm thử với IdP giả lập khi cần, và các bước xác nhận thủ công đối với yếu tố yêu cầu người dùng.
6. Đối chiếu các kết quả DAST với kiểm tra SAST, triage cảnh báo sai và chứng minh phạm vi đã quét bằng evidence an toàn.

**Nguyên tắc an toàn:** không tìm cách vượt qua MFA/SSO của production để “cho scanner chạy được”. Nếu một yếu tố xác thực không thể tự động hóa an toàn, hãy thiết kế **test tenant và test flow được phê duyệt**, hoặc ghi rõ **chưa kiểm thử**; không thử lạm dụng recovery code, thiết bị người khác hoặc cấu hình IdP thật.

## 2. MFA và SSO là hai khái niệm khác nhau

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication (AuthN)** | Ai đang yêu cầu? | Xác thực tài khoản với mật khẩu, passkey hoặc IdP |
| **MFA** | Có yêu cầu nhiều yếu tố độc lập theo chính sách? | Mật khẩu + TOTP, passkey phù hợp chính sách, xác nhận trên thiết bị |
| **SSO** | Nhiều ứng dụng tin vào một lần đăng nhập qua IdP? | Ứng dụng chuyển hướng tới một identity provider chung |
| **Authorization (AuthZ)** | Danh tính đó được phép làm gì? | User chỉ xem đơn hàng thuộc tài khoản/tenant của mình |
| **Session management** | Phiên còn hiệu lực, hết hạn hoặc được thu hồi thế nào? | Session cookie, access token, refresh token, idle timeout |
| **Identity provider (IdP)** | Bên nào xác thực và phát hành assertion/token? | IdP tổ chức, IdP thử hoặc nhà cung cấp danh tính |
| **Service provider / relying party** | Ứng dụng nào tin vào kết quả IdP? | Web app với SAML, OIDC client với authorization server |

Một hệ thống có thể dùng **SSO nhưng không yêu cầu MFA cho mọi tài khoản**, hoặc dùng **MFA nội bộ không qua SSO**. Trong SSO, MFA có thể được thực hiện **ở IdP**; ứng dụng chỉ nhận kết quả xác thực cùng claim/context. Chính sách thực tế có thể dựa vào **tenant, nhóm, mức rủi ro, loại thiết bị hoặc thời điểm**.

**MFA thành công không thay thế authorization.** Sau khi user A đăng nhập đúng hai yếu tố, user A vẫn không được phép xem dữ liệu riêng của user B nếu không có quyền. Khi quét, cần xác minh cả **authentication state** và **object/role authorization**.

## 3. Vì sao đăng nhập làm DAST khó?

Một luồng SSO/MFA điển hình có nhiều bước hơn một form truyền thống:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng kiểm thử
    participant B as Trình duyệt / test client
    participant A as Ứng dụng (RP/SP)
    participant I as IdP / MFA sandbox
    participant Z as ZAP proxy
    U->>B: Mở ứng dụng staging
    B->>Z: HTTP request
    Z->>A: Chuyển request
    A-->>B: Chuyển hướng đăng nhập
    B->>I: Yêu cầu xác thực
    I-->>B: Form / yếu tố MFA theo chính sách
    U->>I: Hoàn thành MFA của tài khoản lab
    I-->>B: Kết quả đăng nhập / redirect
    B->>A: Callback theo flow đã đăng ký
    A-->>B: Thiết lập session ứng dụng
    B->>Z: Truy cập trang đã xác thực
    Z->>A: Request có session test
    A-->>B: Response theo role
~~~

Đường đi thực tế phụ thuộc loại OIDC, SAML, IdP, browser và session. Đặc biệt:

- **Redirect cross-domain:** trang xác thực có thể ở host IdP khác host ứng dụng. Không được tự động đưa cả IdP production vào active scan.
- **Cookie state:** session ứng dụng, cookie IdP và cookie CSRF có phạm vi domain/path khác nhau.
- **MFA challenge:** có thể cần thiết bị vật lý, thao tác của người thử hoặc yếu tố dùng một lần.
- **Token lifetime:** access token/session hết hạn giữa lúc spider hoặc active scan chạy.
- **State/nonce và PKCE:** nhiều luồng cần giá trị phát sinh cho từng lần đăng nhập; không thể tái dùng nguyên một callback cũ.
- **Redirect sau đăng nhập:** scanner có thể tưởng đã login khi thực tế bị chuyển về trang lỗi hoặc màn hình lựa chọn tổ chức.
- **Multiple roles:** nếu một tài khoản có quyền cao, scanner có thể thấy endpoint mà user bình thường không thấy, gây lệch coverage.
- **Rate limiting và lockout:** nhiều lần đăng nhập sai hoặc lặp MFA có thể khóa tài khoản test hay gây cảnh báo vận hành.

**Không sử dụng cấu hình “bỏ qua bước MFA” trong production chỉ để DAST hoạt động.** Đường đăng nhập cần được thiết kế với owner, IdP admin và nhóm bảo mật trước khi tự động hóa.

## 4. Thỏa thuận kiểm thử là một đầu vào kỹ thuật bắt buộc

Trước khi cấu hình ZAP hoặc chạy script, nhóm kiểm thử và chủ hệ thống nên ghi rõ điều kiện được phép. Không nhất thiết phải là hợp đồng pháp lý riêng, nhưng cần có **phạm vi, người phê duyệt và bằng chứng chấp thuận** theo quy trình của tổ chức.

### 4.1. Mẫu phạm vi thỏa thuận

| Hạng mục | Câu hỏi bắt buộc | Ví dụ giả định |
| --- | --- | --- |
| **Ứng dụng đích** | Host, đường dẫn, port và môi trường nào? | https://app.staging.example.test |
| **IdP cho thử nghiệm** | IdP/tenant nào, thuộc ai quản trị? | https://idp.staging.example.test |
| **Mục đích** | Chỉ discovery/passive hay có active scan? | Chỉ các GET/API fixture được phép |
| **Tài khoản test** | Vai trò, tenant, owner, lifecycle? | user-a, user-b, admin-lab riêng |
| **MFA** | TOTP, WebAuthn, push, OTP; ai sở hữu thiết bị? | TOTP secret của tài khoản lab do test team quản lý |
| **SSO** | OIDC hay SAML; callback/metadata nào? | OIDC code flow với PKCE ở test client |
| **Dữ liệu** | Có bản ghi thật hay chỉ fixture? | Dữ liệu tổng hợp, reset sau mỗi lượt |
| **Các thao tác cấm** | Xóa, gửi mail, thanh toán, thay đổi quyền? | Chặn khỏi crawler; chỉ fake adapter |
| **Tần suất/hạn mức** | RPS, concurrency, giờ chạy, timeout? | Theo giới hạn staging đã phê duyệt |
| **Phiên/credential** | Secret lấy/lưu/thu hồi bằng cách nào? | Vault/CI secret store, TTL ngắn |
| **Giám sát** | Log, alert IdP, lockout, người trực? | Test scan ID + kênh liên lạc |
| **Dừng thử nghiệm** | Khi nào phải dừng? | Lockout, bất thường dữ liệu, request lệch scope |
| **Bằng chứng** | Ai được xem HAR/HTTP log/token đã che? | AppSec và service owner |
| **Kết thúc** | Ai thu hồi test users, reset dữ liệu? | IdP admin và QA/security |

**Không mặc định IdP và ứng dụng có cùng chủ sở hữu.** Nếu SSO dùng dịch vụ identity bên thứ ba, thỏa thuận kiểm thử ứng dụng chưa đồng nghĩa được phép chạy crawler/active scan đối với toàn bộ hạ tầng IdP. Trong nhiều trường hợp chỉ cần kiểm tra **luồng đăng nhập hợp lệ** và phản hồi callback của ứng dụng.

### 4.2. Phân loại các thao tác được phép

| Nhóm | Ví dụ | Chính sách triển khai |
| --- | --- | --- |
| **Quan sát không thay đổi** | Đọc trang/dashboard dùng dữ liệu test | Có thể chạy sau preflight và giới hạn |
| **Tạo/sửa fixture** | Đổi tên bản ghi giả, upload tệp test | Chỉ ở sandbox có cleanup và quota |
| **Tác động nhạy cảm** | Thanh toán, xóa, gửi email, quản trị tài khoản | Không đưa vào crawl tự động; cần ca test riêng với fake service |
| **Hành động trên IdP** | Reset MFA, cấp quyền, khóa/mở tài khoản | IdP admin thực hiện theo kịch bản được chấp thuận |
| **Không được phép** | Tài khoản production, user thật, secret của người khác | Loại khỏi scope, chặn kỹ thuật nếu có thể |

Ngay cả **GET** có thể gây side effect nếu ứng dụng triển khai sai. Cần kiểm tra operation dựa trên thực thi và nghiệp vụ thay vì phương thức HTTP đơn thuần.

## 5. Thiết kế tenant và tài khoản kiểm thử

### 5.1. Nên có ít nhất hai vai trò hoặc danh tính

Tạo tài khoản riêng biệt có thể dùng để xác minh **đăng nhập, phiên và phân quyền**:

| Tài khoản giả định | Tenant | Vai trò | MFA | Dữ liệu / mục đích |
| --- | --- | --- | --- | --- |
| **lab-user-a** | tenant-lab-a | User | Theo chính sách test | Đọc đơn và hồ sơ giả thuộc A |
| **lab-user-b** | tenant-lab-a | User | Theo chính sách test | Kiểm tra B không thấy dữ liệu của A |
| **lab-admin** | tenant-lab-a | Admin-lab | MFA test riêng | Kiểm tra role admin được cấp đúng scope |
| **lab-tenant-b** | tenant-lab-b | User | Theo chính sách test | Kiểm tra cô lập liên tenant |
| **lab-disabled** | tenant-lab-a | Disabled/locked | Không dùng để brute force | Kiểm tra session bị từ chối và trạng thái tài khoản |

Thay vì tận dụng một account admin để quét mọi endpoint, hãy có **một run theo vai trò**, ghi nhận những URL và operation thực sự được quan sát. Một tài khoản có quyền cao có thể che lấp lỗi phân quyền của tài khoản thường.

### 5.2. Yêu cầu dữ liệu và chính sách tài khoản

- Không dùng tài khoản của nhân viên thật, không đăng ký số điện thoại hoặc hộp thư cá nhân của người khác.
- Thiết lập **đúng loại MFA** dự kiến kiểm thử; nếu chính sách production khác staging, nêu giới hạn rõ ràng.
- Tài khoản có **mật khẩu/token riêng**, không chia sẻ giữa jobs chạy song song.
- Gắn mỗi tài khoản với **fixture và quyền** có thể xác minh, ví dụ order-a chỉ thuộc user A.
- Có reset/cleanup theo ca; giới hạn quyền và tài nguyên.
- Đặt lockout/threshold có chủ đích để kiểm thử không phá hủy lịch sử đăng nhập.
- Không ghi giá trị **TOTP secret, recovery code, passkey private key, access token hoặc session cookie** trong file bài học hay report.

**Test tenant riêng** là lớp cô lập quan trọng, nhưng không bảo đảm an toàn nếu ứng dụng staging vẫn gọi **payment/email/production queue**. Cần kiểm soát cả dependency và egress.

## 6. Chọn phương pháp kiểm thử theo loại MFA

| Loại MFA | Đặc điểm | Phương pháp an toàn trong lab/staging |
| --- | --- | --- |
| **TOTP** | Mã thời gian dựa trên secret dùng chung | Tài khoản test có secret quản lý trong vault, đồng bộ thời gian, chỉ tự động hóa khi được phê duyệt |
| **HOTP** | Mã dựa trên bộ đếm | Tránh nhiều job cùng dùng chung tài khoản làm lệch counter; tách tài khoản test |
| **Email OTP** | Mã gửi đến hộp thư | Dùng mail sink/hộp thư test riêng; không gửi email thật ra ngoài |
| **SMS OTP** | Mã gửi qua hệ thống SMS | Dùng sandbox/fake gateway và số test thuộc quyền; không gây chi phí/gửi tới số thật |
| **Push approval** | Thông báo xác nhận trên thiết bị | Dùng thiết bị/tài khoản test do người được phân công sở hữu; điều phối ca tương tác thủ công |
| **WebAuthn / FIDO2 / passkey** | Xác thực dựa trên khóa gắn với authenticator và origin/RP ID | Dùng authenticator ảo trong test harness được hỗ trợ hoặc thiết bị test; không xuất private key thật |
| **Recovery code** | Cơ chế phục hồi khẩn cấp, thường dùng một lần | Chỉ kiểm thử trong tài khoản sandbox, cấp trước/thu hồi theo kế hoạch; không dùng để né MFA production |
| **Adaptive/step-up MFA** | Challenge phụ thuộc rủi ro, giao dịch hoặc hành vi | Thỏa thuận các policy branch cần kiểm tra và điều kiện tái hiện |

**Passkey có thể đáp ứng MFA theo chính sách hệ thống dù không hiển thị hai ô nhập tách biệt.** Đừng đánh giá mức bảo vệ chỉ bằng số màn hình. Cần hiểu phương thức chứng thực, điều kiện user verification và chính sách IdP.

### 6.1. TOTP: tự động hóa khi có quyền sở hữu secret lab

Một ca test có thể dùng **secret TOTP riêng của user lab**, lưu trong secret manager và cung cấp cho test runner đã được ủy quyền. Không ghi secret ra file source hoặc artifact. Đồng hồ của IdP và runner phải được đồng bộ; nếu mã không được chấp nhận, cần phân biệt **clock skew, mã đã hết hiệu lực, thay đổi policy, rate limit** và lỗi code.

Không dùng một secret TOTP cho nhiều tài khoản/tenant hoặc nhiều CI jobs đồng thời nếu làm sai mô hình kiểm thử. Tránh tự động đoán/thử hàng loạt OTP; kịch bản được chấp thuận chỉ tạo **mã hợp lệ của chính tài khoản test**.

### 6.2. Push và WebAuthn: không ép mọi bước thành headless

Với **push approval**, người sở hữu thiết bị test nên thực hiện và ghi nhận thao tác theo lịch. Với **WebAuthn**, môi trường trình duyệt và authenticator có ràng buộc origin/RP ID/challenge và user presence hoặc verification. Những thao tác này không nhất thiết có thể mô phỏng chính xác bằng cách chỉ copy cookie.

Nếu không có hạ tầng test authenticator được phê duyệt, có thể:

- Chạy **bước xác thực bằng tay** để cấp session test ngắn hạn cho lượt kiểm thử, nếu chính sách cho phép và có cơ chế kiểm soát.
- Dùng **stub/mock IdP trong test tích hợp** để kiểm tra ứng dụng xử lý authorization/session; ghi rõ nó **không thay thế** kiểm thử luồng WebAuthn hoặc IdP thật.
- Chạy kịch bản đăng nhập end-to-end trên staging theo lịch với nhân sự phụ trách thiết bị test.

Không giả danh thiết bị hoặc chuyển qua đường phục hồi không được duyệt chỉ để vượt challenge.

### 6.3. Không bỏ qua kiểm thử nhánh lỗi

Sau khi đường đăng nhập hợp lệ chạy được, cần kiểm tra theo hợp đồng:

- Session chưa hoàn thành MFA không được truy cập tài nguyên chỉ dành cho user đã xác thực đầy đủ.
- MFA bị hủy/hết thời gian phải kết thúc đúng trạng thái.
- Tài khoản bị vô hiệu hóa không còn được mở session mới.
- Step-up MFA cho hành động nhạy cảm không được bỏ qua chỉ vì đã có session bình thường.
- Logout/thu hồi phiên phải có kết quả dự kiến cả ở ứng dụng và IdP theo thiết kế.

Tất cả negative tests trên tài khoản giả, giới hạn số lần và được IdP owner phê duyệt; không thực hiện thử đoán OTP, password spraying hay push bombing.

## 7. Hiểu luồng SSO để chọn đúng điểm kiểm thử

### 7.1. OIDC/OAuth 2.0: ứng dụng tin vào IdP

Trong luồng **OpenID Connect** thông dụng, ứng dụng chuyển browser tới **authorization endpoint**, xác thực tại IdP, nhận **authorization code** qua redirect URI đã đăng ký, sau đó trao đổi code qua kênh phù hợp để lấy token. Với client public, **PKCE** giúp ràng buộc yêu cầu cấp code với client khởi tạo; bảo vệ **state** và **nonce** theo các mục đích cụ thể vẫn quan trọng.

~~~mermaid
sequenceDiagram
    actor U as User lab
    participant B as Browser / test client
    participant R as Relying party (app)
    participant I as IdP test
    U->>B: Mở trang cần đăng nhập
    B->>R: Request trang bảo vệ
    R-->>B: Authorization request (state, PKCE...)
    B->>I: Điều hướng tới IdP
    I->>U: Xác thực và MFA theo chính sách
    U->>I: Hoàn thành kiểm tra lab
    I-->>B: Redirect với authorization code
    B->>R: Callback redirect URI
    R->>I: Trao đổi code và xác minh kết quả
    R-->>B: Session ứng dụng / trang đã xác thực
~~~

**Authorization code không phải access token**, và **ID token không phải token dùng mặc định để gọi mọi API**. Ứng dụng phải xác minh đúng token/claim theo vai trò của từng token; cơ chế lưu token và thiết lập session do kiến trúc quyết định.

### 7.2. Những thông số cần ghi trong inventory OIDC

| Trường | Điều cần biết | Nguyên tắc an toàn |
| --- | --- | --- |
| **Issuer/discovery URL** | IdP nào phát hành token | Chỉ dùng IdP/tenant test được cấp quyền |
| **Client ID** | Ứng dụng nào đăng ký với IdP | Không nhầm client ID với client secret |
| **Redirect URI** | Endpoint nhận callback | URI phải nằm trong danh sách được đăng ký |
| **Scopes** | Quyền/requested claims | Chỉ dùng scope cần cho bài thử |
| **Response type/flow** | Authorization code, PKCE... | Xác minh đúng flow được triển khai |
| **state/nonce** | Bảo vệ và ràng buộc yêu cầu/response theo flow | Không tái sử dụng một giá trị cố định cho mọi lần đăng nhập |
| **Claims/roles/groups** | Thông tin danh tính/phân quyền | Kiểm tra mapping theo policy, không tin claims tự sửa từ client |
| **Token lifetime** | Hết hạn, refresh, thu hồi | Thiết kế lượt scan phù hợp, kiểm tra thay phiên |
| **JWKS/signature policy** | Khóa và validation token | Kiểm tra issuer, audience, chữ ký và thời gian theo hợp đồng |

**Không hướng ZAP active scan vào authorization/token endpoints của IdP** nếu chúng ngoài phạm vi. Có thể cho browser **đi qua luồng xác thực hợp lệ** để lấy session ứng dụng, trong khi bề mặt quét chủ động chỉ gồm các endpoint của ứng dụng staging đã duyệt.

### 7.3. SAML: metadata, assertion và session

Với **SAML SSO**, ứng dụng thường là **Service Provider (SP)**, IdP phát hành **SAML Response/Assertion** thông qua binding và endpoint như **Assertion Consumer Service (ACS)**. Những dữ liệu kiểm thử cần lập danh mục:

- **Entity ID** và metadata SP/IdP test.
- **ACS URL**, binding, cấu hình chứng thư/chữ ký.
- **Audience, Recipient, Destination, InResponseTo, Conditions** và giới hạn thời gian.
- Thuộc tính định danh, nhóm/role, ánh xạ người dùng và tenant.
- Cơ chế **Single Logout (SLO)** nếu được hỗ trợ, cùng giới hạn thực tế.

Việc một response SAML quay lại **ACS với HTTP 200/302** không tự chứng minh assertion đã được **xác minh chữ ký, đối tượng nhận, thời gian, liên kết request và quyền** đúng. Kiểm chứng phải quan sát session ứng dụng cuối cùng và log/behavior phù hợp.

Không sửa assertion/chữ ký hoặc replay response của user thật trong hệ thống production. Các negative cases như assertion không hợp lệ, audience sai hoặc replay phải dùng **fixture IdP/SP lab**, có thỏa thuận và không chứa credential thật.

## 8. Chuẩn bị môi trường SSO và các dependency

~~~mermaid
flowchart TD
    A["Test owner + phạm vi được duyệt"] --> B["Application staging"]
    A --> C["IdP test tenant"]
    C --> D["User / role / MFA test enrollment"]
    B --> E["Synthetic database + fixture"]
    B --> F["Fake email / payment / webhook"]
    B --> G["Logs có redaction + scan ID"]
    C --> H["Policy/claims/redirect test"]
    D --> I["Browser / ZAP / runner"]
    I --> B
~~~

**Checklist cấu hình ban đầu:**

1. Ứng dụng staging và IdP test dùng **issuer, client registration, ACS/redirect URI, certificate/key** đã được quản trị.
2. Browser/test runner truy cập được host cần thiết và **TLS hợp lệ**. Không tắt kiểm tra TLS như một giải pháp mặc định.
3. Đồng hồ và timezone được đồng bộ cho **TOTP**, token expiry, SAML Conditions và cookie.
4. Cấu hình ứng dụng dùng database fixture và fake integrations, **không trỏ tới production**.
5. IdP owner đã cho phép số lượng lượt login, refresh, MFA challenge và tần suất phù hợp.
6. Có đường kiểm tra **đã đăng nhập**, **chưa đăng nhập**, **đúng role** và **hết hạn** độc lập với giao diện chỉ hiển thị.
7. Test accounts được tách riêng; key/secret nằm trong **vault/CI secret store** và có cơ chế rotate/revoke.
8. Có log tương quan từ scanner, app và IdP mà không để lộ token, mã OTP, cookie hoặc assertion nguyên bản.

Không đưa khóa ký hoặc client secret của tenant production vào CI chỉ để mô phỏng môi trường thật. Với các phép thử đặc thù cấu hình bảo mật, dùng **test keys và test client** riêng.

## 9. Lập bản đồ trạng thái đăng nhập và phiên

Một ứng dụng không chỉ có trạng thái “login” và “logout”. Một mô hình thử nghiệm tối thiểu:

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> PrimaryAuth: Gửi yêu cầu xác thực
    PrimaryAuth --> MFARequired: Chính sách yêu cầu MFA
    PrimaryAuth --> Authenticated: Chính sách không yêu cầu bước bổ sung
    MFARequired --> Authenticated: MFA của user test hoàn thành
    MFARequired --> Anonymous: Hủy / hết hạn / thất bại
    Authenticated --> StepUpRequired: Truy cập hành động nhạy cảm
    StepUpRequired --> Authenticated: Step-up thành công
    Authenticated --> Expired: Idle/absolute timeout
    Authenticated --> Revoked: Logout / admin revoke
    Expired --> Anonymous
    Revoked --> Anonymous
~~~

| Trạng thái | Điều người kiểm thử phải quan sát | Sai lầm cần tránh |
| --- | --- | --- |
| **Anonymous** | Truy cập tài nguyên bảo vệ bị từ chối hoặc chuyển login | Tưởng trang login có status 200 là đã login |
| **Primary authentication complete** | Chính sách có thể vẫn yêu cầu MFA | Coi session tạm là session đầy đủ |
| **MFA challenge pending** | Tài nguyên yêu cầu MFA chưa được cấp | Ghi “authenticated” ngay sau form password |
| **Authenticated** | Endpoint kiểm tra danh tính trả đúng account/role | Chỉ nhìn URL sau redirect |
| **Step-up required** | Hành động nhạy cảm đòi kiểm tra thêm | Chạy active scan khi đang ở màn hình step-up |
| **Expired/revoked** | API từ chối session cũ | Scanner âm thầm chuyển sang guest |
| **Wrong tenant/role** | Dữ liệu và quyền không khớp account dự kiến | Gộp kết quả scan của hai vai trò |

Điểm quan trọng nhất của **authenticated DAST** là xác minh ngữ cảnh của **từng giai đoạn/nhóm request**, không chỉ login một lần trước khi chạy scanner.

## 10. Cấu hình OWASP ZAP cho xác thực có MFA/SSO

ZAP có cơ chế **Context**, **authentication**, **session management**, **Users**, **verification/login state** và các cách cấu hình dựa trên browser/script tùy phiên bản và add-on. Tên menu hoặc tính năng hỗ trợ khác nhau theo phiên bản, nên cần xem cấu hình thực tế; đừng ghi “ZAP tự đăng nhập được mọi MFA/SSO”.

### 10.1. Chọn một chiến lược theo khả năng thực tế

| Chiến lược | Khi phù hợp | Giới hạn |
| --- | --- | --- |
| **Manual login qua browser được proxy** | MFA cần con người, luồng phức tạp | Session có hạn; không tự tái xác thực khi hết hạn |
| **Browser-based authentication** nếu phiên bản/add-on hỗ trợ | Form + redirect có thể được browser tự thực hiện với test credentials | MFA push/WebAuthn có thể cần tương tác hoặc tích hợp đặc thù |
| **Scripted authentication được kiểm thử** | Luồng custom/IdP lab có API test chính thức | Phải quản lý script, token, clock, state và không vượt MFA |
| **Pre-provisioned short-lived test session** theo thỏa thuận | Ca chỉ cần kiểm tra authorization/API sau login | Không chứng minh MFA login flow; phải có expiry/revocation |
| **Stub IdP trong integration tests** | PR nhanh, kiểm tra session/claim/authorization của app | Không kiểm thử đầy đủ handshake với IdP thật |
| **Human-assisted staging flow** | Push/passkey/hardware security key | Tốn người phối hợp; không phù hợp chạy không giám sát |

**Không có một cách duy nhất tối ưu cho mọi ứng dụng.** Chọn phương án dựa trên nhu cầu kiểm thử: đang kiểm tra **luồng đăng nhập** hay **các API sau khi đăng nhập**? Nếu dùng session thử có sẵn, báo cáo phải ghi **auth flow itself: not exercised**.

### 10.2. Phạm vi Context

Trong ZAP, cần giới hạn **host/path ứng dụng** được phép. Ví dụ minh họa:

~~~text
In-scope:
  https://app.staging.example.test/
  https://api.staging.example.test/

Identity flow (login only, no active scan):
  https://idp.staging.example.test/

Explicitly excluded from automated attacks:
  /api/payments/capture
  /api/orders/delete
  /api/notifications/send
  /admin/users/reset-mfa
~~~

Đây là **mô tả phạm vi**, không phải định dạng Context import trực tiếp. Mỗi URL redirect hoặc host phụ phải được xem xét quyền, **không mặc định toàn bộ domain dùng chung thuộc scope**.

### 10.3. Kết nối session đã đăng nhập với user test

Quy trình tổng quát:

1. Khởi chạy browser được cấu hình proxy qua ZAP, dùng **profile test riêng**.
2. Người phụ trách đăng nhập bằng tài khoản lab và hoàn thành MFA được phê duyệt.
3. ZAP ghi nhận request/response ứng dụng sau callback; kiểm tra cookie/token mà không đưa giá trị vào báo cáo.
4. Gán các request vào **Context/User/session management** phù hợp tính năng bản ZAP đang dùng.
5. Chọn hoặc xác minh **authenticated indicator** và **unauthenticated indicator** dựa trên response thực.
6. Trước khi spider hoặc active scan, truy cập endpoint kiểm tra session để chắc account/role đúng.
7. Trong và sau scan, theo dõi logout/expiry; nếu trạng thái thay đổi, tạm dừng và tái xác thực theo thỏa thuận.

**Forced User Mode** hoặc cấu hình user trong ZAP có thể hữu ích ở một số cách kiểm thử, nhưng không tự làm session hết hạn trở nên hợp lệ, cũng không tự giải quyết mọi challenge MFA. Người kiểm thử phải xác minh request cuối cùng được xử lý dưới danh tính nào.

## 11. Chọn dấu hiệu “đã đăng nhập” đáng tin

### 11.1. Không dùng status 200 làm bằng chứng duy nhất

Ứng dụng có thể trả **200** cho cả trang login và trang tài khoản, hoặc redirect sang IdP bằng **302**, hoặc trả JSON **200** có trường “login required”. Vì vậy:

| Phương pháp | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Kiểm tra URL sau redirect | Dễ thu thập | URL có thể trỏ trang lỗi/consent hoặc trang public |
| Regex trong HTML | Có thể nhận diện dấu hiệu đăng nhập | Ngôn ngữ/UI có thể đổi, dễ báo sai |
| API **/me** hoặc **/session** với tài khoản test | Có thể xác nhận định danh và role | Cần endpoint đáng tin được ứng dụng cung cấp |
| Request tài nguyên fixture chỉ user A xem được | Kiểm chứng được authentication và phần nào authorization | Phải bảo đảm fixture/role đúng và không có side effect |
| Log server/IdP được gắn scan ID | Đối chiếu nguồn xác thực | Cần quyền truy cập log và bảo vệ dữ liệu nhạy cảm |

### 11.2. Tình huống minh họa

Giả sử ứng dụng lab có endpoint **GET /api/me**:

~~~http
GET /api/me HTTP/1.1
Host: api.staging.example.test
Cookie: session=<redacted-test-session>
Accept: application/json
~~~

Kỳ vọng cho user A:

~~~json
{
  "id": "lab-user-a",
  "tenant": "tenant-lab-a",
  "role": "USER",
  "mfaSatisfied": true
}
~~~

Đây là **response giả định dành riêng cho lab**, không phải schema chuẩn mà mọi ứng dụng bắt buộc cung cấp. Nếu hệ thống không có trường **mfaSatisfied** hoặc không cung cấp thông tin MFA ra API, dùng evidence từ luồng IdP/test policy được phê duyệt; **không tin một claim do client tự sửa**.

Những kiểm tra cần thực hiện:

- **Anonymous:** bị từ chối theo hợp đồng.
- **User A:** trả đúng ID/tenant/role.
- **User B:** không nhận ID hay dữ liệu A.
- **Session hết hạn:** API không tiếp tục trả trạng thái đã xác thực.
- **MFA pending:** endpoint bảo vệ không cho truy cập nếu policy yêu cầu hoàn tất MFA.

Nếu ZAP báo hết phiên giữa scan, hãy ghi **coverage gap/partial scan**, không coi những phản hồi login như bằng chứng endpoint business đã được kiểm tra.

## 12. Chuẩn bị cookie, token, CSRF và trạng thái trình duyệt

### 12.1. Cookie và session

Khi đăng nhập, ứng dụng có thể thiết lập cookie:

~~~http
Set-Cookie: lab_session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Với mọi cookie test cần biết:

- **Domain, Path:** request nào gửi cookie?
- **Secure/HttpOnly/SameSite:** phù hợp giao thức và chính sách không?
- **Idle timeout/absolute timeout:** session hết hạn khi nào, có cơ chế refresh không?
- **Session rotation:** session identifier có thay khi hoàn tất login, MFA hoặc nâng quyền theo thiết kế không?
- **Logout/revoke:** cookie cũ có còn được chấp nhận ở backend không?
- **Nhiều subdomain:** trình duyệt có gửi đúng cookie đến host API không?

Không hardcode cookie vào script lâu dài; không đưa raw **Cookie** hoặc **Set-Cookie** vào artifact chia sẻ. Cookie đã hoàn tất MFA là một **credential mạnh**, không được lưu và phát tán như dữ liệu kiểm thử vô hại.

### 12.2. Access token, ID token và refresh token

Không hoán đổi vai trò các token:

| Thành phần | Mục đích điển hình | Cách quản lý trong test |
| --- | --- | --- |
| **ID token** | Thông tin xác thực/danh tính trong OIDC | Kiểm tra issuer, audience, nonce và thời gian theo flow |
| **Access token** | Truy cập resource/API theo quyền và scope | Giữ bí mật, hết hạn ngắn, gắn đúng audience |
| **Refresh token** | Cấp lại token khi được phép | Hạn chế quyền truy cập, rotate/revoke theo policy |
| **Session cookie** | Duy trì phiên ở ứng dụng | Bảo vệ như credential, kiểm tra scope/expiry |
| **CSRF token** | Bảo vệ những thao tác theo mô hình CSRF liên quan | Cần lấy và gửi đúng kịch bản, không dùng lại một giá trị tùy tiện |

Với SPA hoặc mobile SDK, token có thể nằm ở header **Authorization** thay vì cookie. Với ứng dụng server-rendered, session cookie có thể là cơ chế chính. DAST harness cần mô phỏng **cách client thật được phép sử dụng credential**, không tự thêm token vào các request đến host khác.

### 12.3. Vấn đề với token/cookie copy thủ công

Việc copy một cookie sau login vào tất cả request có thể tạm hoạt động trên lab, nhưng:

1. Token/cookie có thể hết hạn và tạo cảnh báo sai.
2. Cookie có thể ràng buộc với session, device hoặc context.
3. CSRF token có thể thay đổi theo request/session.
4. Một thao tác nhạy cảm có thể yêu cầu **step-up MFA** riêng.
5. Logout của ứng dụng/IdP có thể thu hồi phiên.
6. Quét song song có thể làm token được rotate hoặc session bị thay đổi.

Do đó, nếu dùng session cấp sẵn theo thỏa thuận, phải có **TTL, owner, cách cấp lại và cách xác minh phiên còn hợp lệ**; không dùng session thực được lấy từ môi trường production.

## 13. Khi nào cần CSRF token và state của request?

Với form hoặc endpoint thay đổi trạng thái được bảo vệ bằng CSRF token, một test client có thể phải lấy **token mới hợp lệ** trước khi gửi request. Đây là yêu cầu của ứng dụng, không phải lý do để tắt CSRF trên staging. Một luồng kiểm thử đúng có thể:

1. Đăng nhập với session test.
2. Truy cập trang/form hoặc API cho phép lấy CSRF token.
3. Lấy token theo cách client thật được phép.
4. Chỉ gửi operation trong danh sách đã duyệt.
5. Xác minh token bị từ chối khi sai/hết hạn bằng fixture và giới hạn thử.

**SSO state/nonce, CSRF token và MFA challenge khác nhau về mục đích.** Một tool có thể cần quản lý đồng thời chúng, nhưng không có “mã chung” dùng thay được tất cả.

Nếu yêu cầu kiểm thử chỉ là **discovery đọc dữ liệu**, không nên cố vượt qua CSRF để chạy các request ghi. Hãy phân loại endpoint theo tác động trước.

## 14. Đăng nhập thủ công có hỗ trợ DAST

Đây là cách thường phù hợp khi **MFA push/WebAuthn** không thể tự động hóa an toàn.

### 14.1. Runbook mẫu

1. **Preflight:** IdP test, tài khoản lab, thiết bị MFA test, fixture, scope, thời gian và owner được xác nhận.
2. Khởi động ZAP và browser **profile lab** mới, bảo đảm proxy và TLS interception được thiết lập **theo chính sách phòng lab**.
3. Mở ứng dụng staging bằng URL đã duyệt, quan sát redirect về đúng IdP test.
4. Hoàn thành login/MFA của **chính tài khoản test**, tránh dùng recovery/temporary bypass không được phê duyệt.
5. Mở endpoint identity/role đã định nghĩa; xác nhận **ID, tenant, role và trạng thái MFA** bằng dữ liệu được phép.
6. Thu thủ công một số request đọc dữ liệu fixture và kiểm tra ZAP history; không ghi raw token vào báo cáo.
7. Thiết lập context/user/session và login-state indicator phù hợp, rồi thử thêm request của user test.
8. Chạy các phép khám phá/phân tích được duyệt với quota và giám sát expiration/lockout.
9. Nếu bị đưa về trang login, **dừng**, đánh dấu các request bị mất authentication và tái xác thực theo quy trình.
10. Kết thúc: logout/thu hồi credential, dọn fixture và lưu bằng chứng đã che dữ liệu nhạy cảm.

### 14.2. Khi nào cách thủ công không đủ?

- Lượt quét dài hơn TTL của session.
- Cần chạy nhiều role hoặc tenant theo lịch.
- Ứng dụng thường xuyên yêu cầu step-up MFA.
- IdP chính sách ràng buộc thiết bị hoặc thử thách người dùng.
- Hệ thống dùng token refresh và client/browser state phức tạp.

Khi đó cần phối hợp với owner để chọn **browser-based login automation được hỗ trợ**, **test identity infrastructure**, hoặc **chia scan thành nhiều đợt ngắn sau login**. Không “chữa” bằng tắt MFA toàn hệ thống.

## 15. Tự động hóa trong CI/CD: chọn độ chân thực phù hợp

Có thể chia kiểm thử thành **ba lớp**, mỗi lớp phục vụ một mục tiêu khác nhau.

| Lớp | Hạ tầng | Kiểm tra được | Không thể kết luận |
| --- | --- | --- | --- |
| **Unit/component** | Mock authentication và claims trong test code | Logic authorization, state transitions, validation | Handshake thật với IdP/MFA |
| **Integration với IdP giả lập** | Test IdP có khóa/cert và chính sách mô phỏng | OIDC/SAML callback, mapping claims, session app | Cấu hình production IdP hoặc hành vi authenticator thật |
| **Staging end-to-end với IdP test** | Test tenant, tài khoản MFA riêng, browser thật/test authenticator | Luồng SSO/MFA phù hợp phạm vi và API sau login | Mọi trường hợp production, mọi loại thiết bị hay mọi chính sách ngoài scope |

Ví dụ bảng công việc:

| CI stage | Công việc | Điều kiện pass |
| --- | --- | --- |
| **Build/test** | Unit test kiểm soát quyền với principal giả | User/tenant access đúng theo fixture |
| **SAST** | Semgrep, CodeQL kiểm tra xử lý token/session/guards | Scanner chạy đầy đủ, finding được triage |
| **Integration auth** | OIDC/SAML lab, state/nonce/callback/session handling | Assertions và negative cases đạt |
| **Staging MFA smoke** | User lab hoàn thành MFA được cấp quyền | Identity/role check xác nhận thành công |
| **DAST authenticated** | ZAP quét endpoint ứng dụng đã duyệt | Scope đúng, authentication còn hiệu lực, báo cáo có coverage |
| **Cleanup/revoke** | Hủy phiên test, reset fixture, kiểm tra side effect | Không còn secret/session test vượt TTL |

### 15.1. Job CI không nên dùng một tài khoản chung vô hạn

Mỗi job cần có **ID phiên chạy, test identity và quyền phù hợp**. Nếu chạy song song:

- Tạo **tài khoản test riêng** hoặc lịch chạy tuần tự khi IdP/session có state độc quyền.
- Không để job A rotate session hoặc secret làm job B mất đăng nhập.
- Không dùng cùng TOTP counter/state cho tất cả phương pháp MFA.
- Gắn session và fixture theo job/tenant, cleanup khi hoàn tất.
- Đặt timeout và cảnh báo cho mọi login/MFA attempt bất thường.

### 15.2. Chỉ dùng test-only login shortcut khi thật sự được chấp thuận

Một số tổ chức xây **test-only identity fixture** hoặc API cấp session cho môi trường cô lập. Đây là một **cơ chế đặc quyền**, không phải cách mặc định để “bypass MFA”. Nếu sử dụng:

1. **Chỉ tồn tại và chỉ được bật trong môi trường test** với cô lập hạ tầng rõ ràng.
2. Được security owner và IdP/app owner phê duyệt.
3. Có xác thực mạnh giữa runner và service cấp session, audit đầy đủ và TTL ngắn.
4. Không tạo backdoor có thể được build/deploy vào production.
5. Quyền của session được giới hạn theo fixture và vai trò.
6. Báo cáo ghi rõ **MFA login path không được thực thi** trong ca quét dùng shortcut.

Kiểm thử logic ứng dụng với mock IdP khác với kiểm thử bảo mật MFA thật. Hai kết quả không thể thay thế nhau.

## 16. Mẫu cấu hình test plan, không phải file chạy trực tiếp

~~~yaml
# Test plan nội bộ minh họa; không phải ZAP Context hoặc GitHub Actions.
environment: isolated-staging
application:
  base_url: https://app.staging.example.test
  api_url: https://api.staging.example.test
identity:
  issuer: https://idp.staging.example.test
  protocol: oidc
  login_method: approved-browser-flow
  mfa:
    type: totp
    secret_source: ci-secret-store
    account: lab-user-a
    interactive_fallback_owner: identity-test-owner
users:
  - id: lab-user-a
    role: user
    tenant: tenant-lab-a
  - id: lab-user-b
    role: user
    tenant: tenant-lab-a
authorization_checks:
  identity_endpoint: GET /api/me
  anonymous_expected: denied
  cross_user_fixture: order-owned-by-a
scope:
  allowed:
    - GET /api/me
    - GET /api/orders/{orderId}
  active_scan_excluded:
    - POST /api/payments/capture
    - POST /api/notifications/send
    - DELETE /api/orders/{orderId}
controls:
  allow_production_accounts: false
  default_egress: deny
  redact_auth_headers: true
  fail_if_authentication_lost: true
  fail_if_required_scan_incomplete: true
~~~

YAML trên là **mẫu để thống nhất trách nhiệm**, không tự thiết lập chính sách bảo vệ. Cần triển khai bằng các bước có quyền kiểm soát thật tại IdP, ứng dụng, ZAP, runner và network; không nên tin rằng ghi **default_egress: deny** trong file minh họa tự chặn được lưu lượng.

## 17. Preflight trước mỗi lần quét

| Kiểm tra | Bằng chứng cần có | Nếu không đạt |
| --- | --- | --- |
| **Đúng hostname/môi trường** | Base URL, certificate và môi trường staging | Dừng, không scan |
| **IdP/tenant đúng** | Issuer/entity ID, client registration, metadata test | Dừng, báo owner |
| **Test account hợp lệ** | User/tenant/role và policy MFA thử | Không thay bằng tài khoản thật |
| **MFA yếu tố sẵn sàng** | Test authenticator/mail sink/vault, đồng hồ đồng bộ | Hoãn phần auth; ghi blocker |
| **Tài khoản không bị lockout** | Trạng thái từ IdP admin/monitoring | Dừng retry, xử lý có phê duyệt |
| **Session identity check** | Endpoint test trả đúng principal và tenant | Dừng scan authenticated |
| **Fixture và quyền** | Order A/B, role policy và dữ liệu reset được | Chưa test authorization |
| **Không có side effect ngoài** | Fake integrations, network policy, queue riêng | Không chạy crawler/active scan |
| **Scope ZAP giới hạn** | Context và exclude list đã review | Dừng cho tới khi sửa |
| **Report redaction** | Token/cookie/secret được che và artifact có ACL | Không xuất report rộng |
| **Stop condition và người trực** | Scan ID, kênh liên hệ, quota, rollback | Không bắt đầu quét |

Không đạt preflight không đồng nghĩa có lỗ hổng; nó có nghĩa phép kiểm thử **chưa đủ điều kiện hợp lệ**. Trạng thái cần ghi là **BLOCKED/UNTESTED/SCAN FAILURE** tùy nguyên nhân, không ghi “PASS, 0 findings”.

## 18. Kiểm tra các nhánh nghiệp vụ sau đăng nhập

Đăng nhập thành công chỉ là điều kiện để bắt đầu khám phá bề mặt. Các ca kiểm thử nên xác minh quyền theo vai trò và tenant:

| Ca | Actor | Operation lab | Kết quả mong đợi |
| --- | --- | --- | --- |
| **Anonymous** | Không session | GET /api/me | Bị từ chối đúng policy |
| **User A** | lab-user-a | GET order A | Nhận dữ liệu fixture A |
| **User B** | lab-user-b | GET order A | Không nhận dữ liệu riêng của A |
| **Other tenant** | lab-tenant-b | GET order A | Không nhận dữ liệu tenant-lab-a |
| **Admin-lab** | lab-admin | GET dữ liệu admin fixture | Chỉ scope đã được phê duyệt |
| **MFA pending** | lab-user-a chưa hoàn tất MFA | GET endpoint yêu cầu MFA | Không được cấp quyền trước khi hoàn tất |
| **Expired session** | Session hết TTL | GET /api/me | Bị từ chối/reauth theo policy |
| **Revoked session** | Session đã logout/revoke | GET /api/me | Không tiếp tục được sử dụng |
| **Step-up required** | User có session thông thường | Xem action test cần step-up | Bị yêu cầu xác thực lại theo policy |

**Không chỉ kiểm tra status code.** API có thể trả **200 kèm JSON lỗi**, GraphQL trả HTTP 200 với **errors**, WebSocket dùng sự kiện báo lỗi riêng hoặc gRPC dùng **grpc-status**. Điều phải xác minh là **nội dung ngoài quyền không bị trả**, không có side effect trái phép và ngữ cảnh user/tenant đúng.

## 19. Những rủi ro authentication/session cần SAST và DAST bổ trợ nhau

| Vấn đề | SAST có thể gợi ý | DAST/integration xác minh |
| --- | --- | --- |
| **Session fixation/rotation** | Chỗ tạo/cập nhật session và cấu hình cookie | Session có được rotate ở mốc đăng nhập/step-up theo policy không? |
| **Thiếu kiểm tra quyền** | Controller/service gọi repository không thấy guard | User B có lấy được fixture A không? |
| **Tin header/claim do client gửi** | Code đọc X-User-Id, X-Tenant-Id, role từ request | Client có thể thay role/tenant mà không được server xác minh không? |
| **JWT/token validation** | Kiểm tra issuer, audience, signature, exp, nbf, alg policy trong code | Token không hợp lệ của lab có bị từ chối qua API phù hợp không? |
| **OAuth/OIDC callback** | Cách sử dụng state/nonce/PKCE và redirect URI | End-to-end login và negative tests trong IdP lab |
| **SAML assertion validation** | Cách kiểm chữ ký, conditions, audience, recipient | Fixture SAML lab hợp lệ/bất hợp lệ được chấp nhận đúng? |
| **Session timeout/logout** | Code expiry/revoke và cache/session store | Session cũ thực sự không còn quyền sau timeout/revoke? |
| **CSRF** | Middleware, token enforcement, route exemptions | Request ghi từ trình duyệt test có bị từ chối khi thiếu token theo policy? |
| **MFA/step-up enforcement** | Guard, state machine, phân quyền tại endpoint | Tài khoản lab chưa hoàn tất MFA không qua được operation bảo vệ |
| **Security context async** | Cách truyền principal/tenant qua @Async, task và Reactor | Không bị dùng nhầm/thiếu identity giữa các tác vụ |

**Semgrep/CodeQL** có thể đưa ra finding từ mã, nhưng nó không tự biết mọi cấu hình IdP, cookie do gateway tạo hoặc mọi session đang chạy. **ZAP** quan sát ứng dụng nhưng có thể không nhìn thấy tất cả guard ở backend. Cần đối chiếu cả hai nguồn và tình trạng cấu hình, không suy luận an toàn chỉ từ một lượt quét không có alert.

### 19.1. Triage false positive phổ biến

- Scanner báo “unauthenticated exposure” vì nhận **200**, nhưng body thực tế là trang login hoặc JSON lỗi.
- Scanner báo endpoint không được bảo vệ trong khi tài nguyên là **public** theo policy.
- Rule SAST báo thiếu guard ở controller nhưng **authorization ở interceptor/service/repository** đã được kiểm chứng.
- DAST thấy dữ liệu user B vì **đang dùng nhầm cookie B** hoặc browser profile chia sẻ giữa hai ca.
- Scanner báo logout không hiệu quả nhưng thực tế vẫn còn **cookie SSO IdP hợp lệ**, trong khi session ứng dụng đã bị thu hồi; cần phân biệt **SP logout** và **global SSO logout** theo hợp đồng.

Ngược lại, “không thấy lỗi” có thể là **false negative** nếu scanner hết phiên, không vào được tenant đúng, thiếu bước MFA/consent, hoặc test data không đi đến nhánh bảo vệ.

## 20. Thu bằng chứng không lộ credential

Một report DAST có xác thực cần nhiều metadata nhưng không cần giá trị token gốc.

| Trường | Nên ghi | Không nên ghi |
| --- | --- | --- |
| **Ứng dụng** | Host test, build/commit và môi trường | Host production ngoài phạm vi nếu có thể chứa bí mật |
| **IdP** | Issuer/entity ID test, policy version | Client secret, signing private key |
| **Tài khoản** | Mã định danh lab, vai trò, tenant | Mật khẩu, TOTP secret, recovery codes |
| **MFA** | Loại MFA, hoàn tất/chưa hoàn tất, thời điểm | Mã OTP thực hoặc ảnh nhạy cảm từ thiết bị |
| **Request** | Method, path, parameter names, scan ID | Authorization header và cookie nguyên bản |
| **Response** | Status, dạng lỗi, body fixture đã làm sạch | PII/token/claims nhạy cảm |
| **Session** | Loại và TTL, trạng thái valid/expired | ID session có thể dùng lại |
| **Coverage** | Operation × role × state đã kiểm tra | Khẳng định coverage tổng khi thiếu login |
| **Lỗi công cụ** | Auth failure, timeout, lockout, redirect loop | Giấu lỗi rồi ghi “0 findings” |

Để đối chiếu cùng phiên trong log, dùng **correlation ID riêng do test runner tạo** và không gắn credential vào ID. HAR/ZAP history có thể chứa cookie, query token hoặc assertion; phải có **quy trình redaction và kiểm soát truy cập** trước khi xuất artifact.

## 21. Khi nào cần dừng, không cố làm cho scan “xanh”?

| Tình trạng | Hành động đúng |
| --- | --- |
| Redirect bất ngờ sang IdP production | Dừng, báo owner, không tiếp tục theo redirect |
| MFA push được gửi đến thiết bị không thuộc nhóm test | Dừng, kiểm tra enrollment và thông báo người phụ trách |
| Tài khoản lab bị khóa vì nhiều lần thử | Dừng retry, báo IdP admin |
| ZAP liên tục nhận trang login | Tạm dừng authenticated scan, kiểm tra session/indicator |
| Scanner kích hoạt endpoint gửi thư hoặc thanh toán | Dừng, xác minh fake adapters và side effect |
| Token test xuất hiện trong log/artifact công khai | Thu hồi/rotate theo sự cố, giới hạn quyền, redaction |
| Test cross-tenant thấy dữ liệu thật | Ngừng thu thập, giữ bằng chứng tối thiểu theo quy trình, xử lý incident |
| Thiếu người phê duyệt thay đổi chính sách MFA | Không tự sửa IdP policy, ghi blocker |
| Staging không tương thích production ở flow quan trọng | Ghi rõ giới hạn, đề xuất test scope khác được duyệt |

**Có blocker là kết quả hữu ích.** Việc báo “không thể xác minh MFA của IdP thật vì không có tenant thử” đáng tin hơn một báo cáo “DAST pass” dựa trên session giả nhưng không ghi giới hạn.

## 22. Tích hợp kiểm tra đăng nhập vào quy trình CI/CD

~~~mermaid
flowchart TD
    A["Commit / PR / kế hoạch quét"] --> B["Build + unit tests"]
    B --> C["SAST: Semgrep / CodeQL"]
    C --> D["Auth integration tests với IdP lab"]
    D --> E{"Staging preflight hợp lệ?"}
    E -->|Không| F["BLOCKED / scan failure / báo owner"]
    E -->|Có| G["MFA/SSO login được phê duyệt"]
    G --> H{"Identity/role đúng?"}
    H -->|Không| F
    H -->|Có| I["Authenticated DAST theo scope"]
    I --> J["Kiểm tra mất phiên và side effect"]
    J --> K["Triage + coverage + regression report"]
    K --> L["Gate theo policy"]
~~~

### 22.1. Chính sách kết quả

| Trạng thái | Ý nghĩa |
| --- | --- |
| **PASS** | Bước bắt buộc chạy đủ scope, identity/role đúng, assertion đạt |
| **FAIL** | Test có bằng chứng vi phạm chính sách hoặc finding thuộc gate |
| **BLOCKED** | Thiếu phê duyệt/IdP/MFA/test account nên không được thực hiện |
| **SCAN_FAILURE** | Lỗi kỹ thuật làm scanner không hoàn thành |
| **PARTIAL** | Có một phần operation/role được quét, phần khác hết phiên hoặc bị loại |
| **UNTESTED** | Ca chưa có bằng chứng đã thực thi, dù nằm trong tài liệu |
| **NEEDS_TRIAGE** | Scanner alert cần người xác minh trước khi kết luận |

Không biến **BLOCKED/SCAN_FAILURE/PARTIAL** thành PASS chỉ vì báo cáo trả số findings bằng không.

### 22.2. Gate hai lớp

- **Lớp tự động mỗi PR:** SAST, unit test và integration authorization với IdP stub; job phải fail nếu scanner lỗi hoặc test bắt buộc không chạy.
- **Lớp staging theo lịch/phát hành:** kiểm tra end-to-end với IdP test thật và MFA được phê duyệt; khi cần push/WebAuthn có người tham gia và báo cáo được bổ sung đúng phạm vi.

Nếu dự án chọn dùng session đặc biệt do test IdP cấp cho authenticated DAST, hãy gắn nhãn **MFA login not exercised in this run**. CI có thể chấp nhận điều này theo chính sách, nhưng không được tuyên bố đó là bằng chứng MFA không thể bị bỏ qua.

## 23. Bài thực hành: thiết kế một ca đăng nhập kiểm thử

**Bối cảnh giả định:** ứng dụng cửa hàng chạy trong lab có API:

~~~text
GET  /api/me
GET  /api/orders/{orderId}
GET  /api/admin/audit
POST /api/orders/{orderId}/send-receipt
POST /api/payments/capture
~~~

Ứng dụng dùng OIDC SSO với IdP sandbox. Nhóm có test user A/B, admin-lab và dữ liệu đơn hàng giả. Chính sách MFA yêu cầu TOTP cho user A/B và WebAuthn cho admin-lab. Endpoint gửi biên nhận và thanh toán **không được dùng trong crawler tự động**; chỉ có fake adapter khi thực hiện test riêng.

### Bài tập 1 — Viết thỏa thuận

Ghi:

1. Host app, host IdP và scope callback được phép.
2. Những operation được phép quét tự động; những operation phải loại trừ.
3. Tài khoản/tenant và người sở hữu yếu tố MFA.
4. Token/secret được cấp, lưu, hết hạn và thu hồi như thế nào.
5. Dữ liệu fixture, fake integrations và network egress.
6. Hạn mức, thời gian và điều kiện dừng thử nghiệm.
7. Người xác nhận kết quả và owner khắc phục.

### Bài tập 2 — Chuẩn bị session cho ZAP

1. Trong browser test có ZAP proxy, mở ứng dụng lab và hoàn thành đăng nhập OIDC/MFA hợp lệ bằng user A.
2. Ghi đúng **host IdP** và **host app**, không active scan host IdP.
3. Dùng **GET /api/me** xác minh ID/tenant/role của user A.
4. Đọc một đơn thuộc A bằng test fixture.
5. Hết hạn/thu hồi session theo cơ chế lab rồi xác minh GET /api/me không còn cho biết đã đăng nhập.
6. Báo cáo những bước có thể tự động hóa và những bước phải có người thao tác.

### Bài tập 3 — Kiểm tra quyền và trạng thái MFA

Tạo các ca:

| Ca | Đăng nhập và vai trò | Tác vụ an toàn | Kỳ vọng |
| --- | --- | --- | --- |
| C1 | Anonymous | GET /api/me | Từ chối |
| C2 | User A, MFA complete | GET order A | Thành công |
| C3 | User B, MFA complete | GET order A | Không nhận dữ liệu A |
| C4 | User A, session expired | GET /api/me | Từ chối/reauth |
| C5 | User A, MFA pending | GET order A nếu policy yêu cầu MFA | Từ chối đến khi MFA hoàn tất |
| C6 | Admin-lab, WebAuthn | GET /api/admin/audit fixture | Thành công với quyền admin lab |
| C7 | User A thường | GET /api/admin/audit | Từ chối |
| C8 | User A, MFA complete | POST send-receipt | **Không chạy qua crawler; chỉ kịch bản fake riêng** |

**Chỉ thực hiện những ca có cách tạo trạng thái hợp lệ trong lab**. Nếu không thể tạo **MFA pending** hoặc **expired session** có kiểm soát, ghi chưa kiểm thử thay vì chỉnh token thật hay lặp lại challenge vô hạn.

### Bài tập 4 — Kết hợp SAST và DAST

- Dùng Semgrep/CodeQL đã được cấu hình cho Java/Python/TypeScript theo ứng dụng lab để tìm các điểm đọc **principal, session, token, role, tenant** và guard.
- Đối chiếu với các ca C1–C7: điểm nào đã được kiểm thử qua API, điểm nào chỉ thấy trong mã?
- Ghi một false positive giả định: “API trả 200 nhưng body là lỗi đăng nhập”, chứng minh vì sao không thể gọi authenticated success.
- Xây regression test để ngăn **user B đọc order A** hoặc **session hết hạn vẫn được truy cập**.
- Đề xuất gate yêu cầu preflight và identity check, đồng thời cho phép đánh dấu blocker MFA tương tác bằng tay.

### Mẫu biên bản nghiệm thu

| Mục | Bằng chứng |
| --- | --- |
| **Phê duyệt** | Scope, chủ app/IdP, hoạt động được phép và giới hạn |
| **Test identity** | Account ID giả, role, tenant, phương thức MFA, owner |
| **SSO flow** | Protocol, IdP test, redirect/ACS và kết quả identity check |
| **ZAP scope** | App endpoints đã duyệt; IdP không bị active scan |
| **Session** | Kết quả valid, expired, revoked, step-up nếu hỗ trợ |
| **Authorization** | A/B fixture và kết quả từ chối vượt quyền |
| **Coverage** | Operation × role × login state đã thực hiện |
| **An toàn** | Không gọi payment/mail thật, không lộ secret, cleanup xong |
| **Kết luận** | PASS/FAIL/BLOCKED/UNTESTED, finding và giới hạn |

## 24. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Đã nhập đúng mật khẩu thì đã đăng nhập đầy đủ.” | Có thể còn MFA, consent, step-up hoặc state chưa hoàn tất. |
| “SSO có nghĩa MFA luôn bật.” | SSO và MFA là hai chính sách khác nhau; MFA có thể phụ thuộc tenant/user/risk. |
| “ZAP được cookie nên tự kiểm tra được MFA.” | Cookie có thể chứng minh session của app; không có nghĩa scanner đã kiểm tra MFA flow. |
| “HTTP 200 chứng minh authenticated.” | Có thể là trang login hoặc JSON lỗi; cần endpoint kiểm tra identity/role. |
| “TOTP của account test có thể ghi vào repository vì không phải production.” | Đó vẫn là credential; phải quản lý bằng secret store, TTL/revoke. |
| “Có thể tắt MFA ở production một lúc cho tiện scan.” | Không được biến kiểm thử thành lỗ hổng vận hành; dùng test tenant/flow được duyệt. |
| “Copy cookie làm scan thành công thì toàn bộ endpoint đã được kiểm thử.” | Session có thể hết hạn, scope thiếu vai trò/tenant và request ngoài quyền chưa được chạy. |
| “Bật MFA thì không thể có BOLA/IDOR.” | MFA xác thực danh tính; quyền trên từng object vẫn phải kiểm tra. |
| “Scanner không có alert thì SSO đã an toàn.” | Có thể thiếu IdP test, account, auth coverage, rule hoặc scanner bị lỗi. |
| “SAML/OIDC token hợp lệ nghĩa role đúng.” | Cần verify token/assertion và ánh xạ quyền, tenant, audience theo policy. |
| “Logout khỏi app luôn logout khỏi IdP.” | SP/local logout và global SSO logout có ngữ nghĩa riêng theo kiến trúc. |

## 25. Câu hỏi tự đánh giá

**Câu 1.** Vì sao không nên active scan host IdP production chỉ vì ứng dụng staging chuyển hướng đăng nhập đến đó?

**Câu 2.** TOTP có thể được tự động hóa trong CI theo cách nào mà vẫn tôn trọng chính sách MFA?

**Câu 3.** Với push MFA hoặc WebAuthn thiết bị vật lý, nên làm gì khi không có phương án test authenticator được phê duyệt?

**Câu 4.** Một request tới /api/me trả HTTP 200 nhưng body là trang login. Có thể coi session còn hiệu lực không?

**Câu 5.** User A đã hoàn tất MFA. Điều đó có chứng minh user A được phép xem đơn hàng của B không?

**Câu 6.** Vì sao dùng session cấp sẵn cho ZAP không tương đương kiểm thử end-to-end MFA?

**Câu 7.** Khi tài khoản test bị lockout hoặc MFA push gửi đến thiết bị lạ, hành động nào đúng?

**Câu 8.** Những loại thông tin nào bắt buộc phải che khi lưu HAR/ZAP history?

**Câu 9.** Sự khác biệt giữa **ID token**, **access token** và **session cookie** ảnh hưởng thế nào tới test client?

**Câu 10.** Nếu scanner hết phiên ở giữa lượt quét và trả 0 alerts trong phần còn lại, báo cáo coverage phải ghi gì?

**Câu 11.** Tại sao cần kiểm tra cả **session của ứng dụng** và **SSO session tại IdP** khi đánh giá logout?

**Câu 12.** Một chương trình chỉ kiểm tra SSO bằng mock IdP trong PR có thể công bố “MFA production đã được kiểm tra” không?

### Gợi ý trả lời

1. Scope kiểm thử ứng dụng không tự cấp quyền kiểm thử hệ thống IdP của bên khác; cần tenant/IdP test và giới hạn request rõ.
2. Chỉ dùng secret **của tài khoản test**, lưu trong secret manager, được IdP owner phê duyệt, giới hạn số lần, không in mã hoặc secret.
3. Dùng ca staging có người phụ trách thiết bị, test authenticator được duyệt, hoặc ghi **blocked/untested**; không tự bypass production.
4. Không. Phải kiểm tra identity/role bằng endpoint và nội dung phù hợp, không chỉ status.
5. Không. MFA là xác thực, còn object-level authorization phải được kiểm tra riêng bằng fixture A/B.
6. Session đã xác thực bỏ qua những bước handshake/MFA trong ca hiện tại; chỉ có thể khẳng định phần API sau login được kiểm tra.
7. Dừng retry/scan, báo owner và kiểm tra enrollment/policy; không tiếp tục gây challenge.
8. Password, TOTP/recovery codes, session cookie, Authorization, access/refresh/ID tokens khi nhạy cảm, SAML assertion chứa claim và PII.
9. Mỗi loại token có mục đích/audience/expiry khác nhau; không hoán đổi hoặc gửi tới host không liên quan.
10. Ghi **partial/scan failure/coverage gap** và các endpoint chưa kiểm thử, không gọi “pass”.
11. Logout cục bộ có thể xóa session app nhưng IdP vẫn còn SSO và có thể cấp phiên mới theo policy; cần biết kỳ vọng của từng tầng.
12. Không. Mock IdP chỉ kiểm thử một phần logic ứng dụng; phải có test end-to-end theo thỏa thuận mới xác minh luồng MFA thật.

**Ghi nhớ:** muốn DAST kiểm tra được ứng dụng dùng **MFA/SSO**, trước tiên phải có **thỏa thuận phạm vi → test tenant/account và yếu tố MFA → cấu hình IdP/redirect/session → login đúng policy → xác minh identity/role → quét ứng dụng trong scope → giám sát expiry/side effect → báo cáo coverage và cleanup**. **Semgrep/CodeQL** bổ sung phân tích mã kiểm soát phiên và phân quyền; **ZAP** kiểm tra hành vi runtime khi đã có session test hợp lệ. Không đánh đổi an toàn hoặc bỏ qua MFA production để đổi lấy báo cáo quét “xanh”.
