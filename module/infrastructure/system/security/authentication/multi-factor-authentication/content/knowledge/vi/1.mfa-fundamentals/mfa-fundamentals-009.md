# Quan hệ giữa MFA, IAM, SSO và vòng đời tài khoản

## 1. Bức tranh tổng thể: bốn khái niệm giải quyết bốn câu hỏi khác nhau

Một tổ chức có thể triển khai **xác thực đa yếu tố (Multi-Factor Authentication – MFA)** trên cổng đăng nhập, **đăng nhập một lần (Single Sign-On – SSO)** cho hàng chục ứng dụng và **quản lý danh tính và truy cập (Identity and Access Management – IAM)** tập trung, nhưng vẫn gặp rủi ro: nhân viên đã nghỉ việc vẫn mở được một phiên ứng dụng cũ; nhân viên chuyển bộ phận giữ quyền quản trị không còn cần thiết; hoặc kẻ gian gọi bộ phận hỗ trợ để đăng ký một thiết bị MFA mới.

Nguyên nhân không nhất thiết là MFA hay SSO bị phá vỡ. Thường là **các lớp kiểm soát không được nối với nhau xuyên suốt vòng đời tài khoản**.

Hãy phân biệt bốn câu hỏi:

| Khái niệm | Câu hỏi chính | Ví dụ kiểm soát |
|---|---|---|
| **IAM** – Quản lý danh tính và truy cập | *Ai được phép có tài khoản, được truy cập tài nguyên nào, theo điều kiện nào?* | Tạo tài khoản, nhóm, vai trò, chính sách quyền, đánh giá và thu hồi truy cập |
| **MFA** – Xác thực đa yếu tố | *Người đang yêu cầu đăng nhập có chứng minh được quyền kiểm soát nhiều yếu tố xác thực độc lập không?* | Passkey có xác minh người dùng, khóa bảo mật, mật khẩu kết hợp TOTP |
| **SSO** – Đăng nhập một lần | *Làm sao người dùng đăng nhập một lần vào hệ thống định danh rồi truy cập nhiều ứng dụng tin cậy?* | Luồng liên kết qua nhà cung cấp danh tính, OIDC hoặc SAML |
| **Vòng đời tài khoản** | *Khi nào phải cấp, sửa, tạm khóa, thu hồi hoặc xóa danh tính, quyền và phương thức xác thực?* | Quy trình vào tổ chức – chuyển vai trò – rời tổ chức, xử lý tài khoản tạm và khôi phục |

**IAM là phạm vi quản trị rộng**; MFA là một cơ chế xác thực; SSO là trải nghiệm và kiến trúc đăng nhập liên kết; vòng đời tài khoản là quy trình xuyên suốt quyết định khi nào những cơ chế đó được áp dụng hoặc phải chấm dứt. Bài học này thuộc chương **Nền tảng xác thực đa yếu tố**, trong module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung đặt trong **bảo mật hệ thống nói chung**, không phụ thuộc một ngôn ngữ lập trình, sản phẩm hoặc nền tảng cụ thể.

> **Thông điệp xuyên suốt:** MFA giúp tăng độ tin cậy rằng người đăng nhập kiểm soát các yếu tố xác thực; SSO truyền đạt kết quả đăng nhập giữa các bên; IAM quyết định quyền truy cập; còn quản trị vòng đời bảo đảm những quyền và yếu tố ấy chỉ tồn tại trong khoảng thời gian hợp lệ. Không lớp nào tự thay thế hoàn toàn lớp còn lại.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa chính xác MFA, IAM, SSO, IdP, ứng dụng tin cậy và vòng đời tài khoản.
2. Phân biệt **định danh, chứng minh danh tính, xác thực, cấp quyền, tạo phiên và ghi nhận kiểm toán**.
3. Mô tả luồng một người dùng đăng nhập qua IdP có MFA để vào ứng dụng dùng SSO.
4. Giải thích vì sao **SSO không đồng nghĩa MFA**, và MFA thành công không tự cấp quyền truy cập.
5. Phân biệt quản lý **tài khoản người dùng**, **quyền ứng dụng**, **các yếu tố MFA đã đăng ký** và **các phiên/token đang tồn tại**.
6. Phân tích ba biến cố chính của vòng đời **Joiner – Mover – Leaver (JML)**.
7. Thiết kế các bước tiếp nhận, thay đổi quyền, nghỉ việc, mất thiết bị và khôi phục MFA ở mức chính sách.
8. Nhận diện lỗ hổng ở đường đăng nhập phụ, tài khoản khách, hệ thống cũ, phiên SSO và quy trình hỗ trợ.
9. Xây dựng ma trận chính sách MFA theo mức rủi ro, vai trò và hành động nhạy cảm.
10. Đề xuất chỉ số giám sát, phép kiểm tra và cách cải tiến thiết kế tổng thể.

## 3. Sáu hoạt động thường bị gọi chung là “đăng nhập”

Trong thực hành, cần tách các bước sau:

| Hoạt động | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| **Identification – Nhận diện** | Người dùng khai báo định danh, chẳng hạn tên tài khoản | “Tôi đang nói mình là ai?” |
| **Identity proofing – Chứng minh/kiểm chứng danh tính** | Xác minh cá nhân thực sự gắn với một định danh, phù hợp rủi ro | “Tài khoản nên được cấp cho ai?” |
| **Authentication – Xác thực** | Kiểm tra người đăng nhập kiểm soát các yếu tố đã gắn với tài khoản | “Có phải người có quyền kiểm soát authenticator không?” |
| **Authorization – Phân quyền/cấp quyền** | Xác định hành động/tài nguyên được phép sau xác thực | “Người này được làm gì?” |
| **Session management – Quản lý phiên** | Duy trì trạng thái đã xác thực trong một thời gian | “Lần xác thực còn đủ mới và phiên còn hiệu lực không?” |
| **Audit/governance – Kiểm toán/quản trị** | Ghi sự kiện, đánh giá và điều chỉnh việc cấp quyền | “Ai quyết định, khi nào và dựa trên điều kiện gì?” |

Một người có thể **xác thực rất mạnh** nhưng vẫn không được phép xem bảng lương nếu không có quyền tương ứng. Ngược lại, một tài khoản có quyền quản trị nhưng phương thức đăng nhập quá yếu lại trở thành rủi ro cao. MFA và authorization cần phối hợp nhưng không được đánh đồng.

### Ba cấp độ bảo đảm có liên quan

Các hướng dẫn định danh số của NIST phân biệt:

- **IAL (Identity Assurance Level):** mức bảo đảm của quá trình chứng minh danh tính, liên quan việc tài khoản gắn đúng với người thực.
- **AAL (Authentication Assurance Level):** mức bảo đảm khi người dùng chứng minh quyền kiểm soát authenticator tại một lần xác thực.
- **FAL (Federation Assurance Level):** mức bảo đảm của việc truyền đạt kết quả định danh/xác thực qua liên kết giữa các bên.

Ba trục này xử lý **ba vấn đề khác nhau**. Một phiên SSO được bảo vệ bằng giao thức liên kết tốt chưa chắc có AAL cao nếu lúc đăng nhập chỉ dùng mật khẩu; một lần MFA tốt không bù được cho việc cấp sai tài khoản ngay từ đầu. Khi ứng dụng cần mức bảo đảm cao, phải xem xét **toàn bộ quy trình**, không chỉ màn hình nhập mã OTP.

## 4. MFA bảo vệ bước nào?

MFA yêu cầu bằng chứng thuộc **ít nhất hai nhóm yếu tố xác thực khác nhau**, hoặc một authenticator đa yếu tố đáp ứng yêu cầu tương ứng:

| Nhóm yếu tố | Ví dụ | Rủi ro điển hình |
|---|---|---|
| **Điều bạn biết** | Mật khẩu, PIN | Đoán mật khẩu, rò rỉ, tái sử dụng, lừa nhập |
| **Điều bạn có** | Khóa bảo mật, thiết bị chứa khóa mật mã, ứng dụng sinh OTP | Mất thiết bị, đánh cắp hoặc nhân bản bí mật, giả mạo phiên |
| **Điều thuộc về bạn** | Dấu vân tay, khuôn mặt dùng để kích hoạt authenticator | Lỗi cảm biến, giả mạo sinh trắc, khôi phục thiết bị yếu |

Các tín hiệu như **vị trí địa lý, địa chỉ IP, giờ truy cập, độ tin cậy của thiết bị** hữu ích cho đánh giá rủi ro, nhưng **không tự trở thành yếu tố xác thực độc lập** chỉ vì được kiểm tra trong cùng phiên.

### Những trường hợp hay bị gọi nhầm là MFA

- **Mật khẩu + câu hỏi bí mật:** thường vẫn là hai dạng thông tin người dùng biết, không phải hai nhóm độc lập.
- **Mật khẩu + PIN:** cả hai thuộc nhóm kiến thức, không tự tạo MFA.
- **Hai mật khẩu khác nhau:** vẫn là một loại yếu tố.
- **Mật khẩu + IP công ty:** IP là tín hiệu ngữ cảnh/quy tắc truy cập, không phải authenticator thứ hai.
- **Nhận OTP qua email:** độ độc lập phụ thuộc phương thức bảo vệ tài khoản email, khả năng cùng thiết bị/phiên bị chiếm; không nên mặc định đây là lớp thứ hai mạnh.
- **Một passkey có bước xác minh người dùng:** khi được thực hiện bằng authenticator mật mã kết hợp yếu tố kích hoạt như PIN hoặc sinh trắc theo thiết kế phù hợp, có thể tạo xác thực đa yếu tố mà người dùng chỉ thấy một thao tác. **Không nên coi mọi cách dùng passkey đều tự động tương đương cùng một mức AAL**; cần kiểm tra phương thức và chính sách verifier.

### Mạnh – yếu tương đối của các phương thức

| Phương thức | Đặc điểm | Hướng đánh giá |
|---|---|---|
| **Khóa bảo mật FIDO2/WebAuthn** | Khóa mật mã gắn với nguồn gốc (origin) của dịch vụ; có thể yêu cầu user verification | Ưu tiên cho người dùng đặc quyền và tài nguyên rủi ro cao |
| **Passkey có user verification phù hợp** | Đăng nhập bằng khóa mật mã, người dùng thường xác minh qua PIN/sinh trắc của thiết bị | Tốt cho giảm phishing; đánh giá đồng bộ khóa, khôi phục và mức bảo đảm cần đạt |
| **TOTP từ authenticator app** | Mã đổi theo thời gian; có thể bị lừa nhập vào trang giả | Tốt hơn chỉ mật khẩu, nhưng **không chống phishing thời gian thực** |
| **Push approval** | Người dùng phê duyệt trên thiết bị; có thể thêm number matching | Cần hạn chế spam lời nhắc và chống phê duyệt nhầm |
| **SMS/voice OTP** | Phụ thuộc số điện thoại và nhà mạng | Có nguy cơ chuyển SIM, đánh cắp số, phishing; nên thay dần bằng lựa chọn chống phishing |
| **Recovery code một lần** | Kênh khôi phục khi thiết bị không có sẵn | Phải phát hành, lưu, dùng một lần và thu hồi an toàn |

Không có một phương thức tối ưu cho **mọi người và mọi hoàn cảnh**. Chính sách cần cân bằng mức bảo đảm, khả năng tiếp cận, phục hồi, chi phí vận hành và nguy cơ khóa người dùng hợp lệ. Với ứng dụng rủi ro cao, nên ưu tiên **phương thức chống phishing** khi khả thi.

## 5. IAM bao gồm những gì ngoài đăng nhập?

**Identity and Access Management (IAM)** là tập hợp chính sách, quy trình và hệ thống quản lý **danh tính số** cùng **quyền sử dụng tài nguyên**. Trong tổ chức, IAM thường bao phủ:

1. **Nguồn danh tính:** thông tin nhân sự, nhà thầu, đối tác hoặc khách hàng; chủ sở hữu danh tính.
2. **Tạo và đồng bộ tài khoản:** tài khoản trung tâm và tài khoản tại từng ứng dụng.
3. **Liên kết danh tính:** bảo đảm cùng một người được nhận diện đúng giữa các hệ thống.
4. **Xác thực:** mật khẩu, MFA, passkeys, phiên đăng nhập và chính sách rủi ro.
5. **Phân quyền:** vai trò, nhóm, thuộc tính, chính sách truy cập tối thiểu.
6. **Cấp phát và thu hồi:** thêm/bớt quyền khi vào, chuyển vai trò, nghỉ việc.
7. **Quản trị và kiểm toán:** phê duyệt, rà soát định kỳ, phát hiện quyền không còn cần thiết.
8. **Ứng phó sự cố:** khóa tài khoản, thu hồi phiên, token, authenticator và khôi phục truy cập.

Các thuật ngữ liên quan:

- **IdP (Identity Provider):** thực hiện xác thực và cung cấp tuyên bố về người dùng cho ứng dụng tin cậy. IdP thường là một thành phần trong kiến trúc IAM, không phải toàn bộ IAM.
- **IGA (Identity Governance and Administration):** tập trung vào vòng đời danh tính, yêu cầu/phê duyệt quyền, rà soát và chứng minh tuân thủ.
- **PAM (Privileged Access Management):** quản trị truy cập đặc quyền, tài khoản quản trị và phiên nhạy cảm.
- **Directory:** nguồn lưu và tra cứu tài khoản, nhóm hoặc thuộc tính; có thể đồng bộ với IdP/IGA.
- **Policy engine:** đánh giá các điều kiện truy cập, chẳng hạn vai trò, thiết bị, mức rủi ro và mức bảo đảm xác thực.

Một tổ chức có IAM tốt không chỉ trả lời “đăng nhập được hay không”, mà còn trả lời **vì sao người đó được truy cập**, **ai phê duyệt** và **khi nào quyền phải hết hiệu lực**.

## 6. SSO là gì? Nó giải quyết trải nghiệm và sự tin cậy liên kết

**Single Sign-On (SSO)** giúp người dùng xác thực qua một nơi trung tâm rồi sử dụng nhiều ứng dụng trong cùng hệ sinh thái tin cậy mà không phải nhập lại thông tin xác thực riêng tại mỗi ứng dụng. Điều này thường dựa vào **federation**:

- **IdP:** nhà cung cấp danh tính xác thực người dùng.
- **Relying Party (RP)/Service Provider (SP):** ứng dụng dựa vào kết quả IdP cung cấp.
- **Federation assertion/token:** thông điệp có thể kiểm chứng dùng để thông báo kết quả xác thực và những thuộc tính cần thiết.
- **Trust configuration:** khóa ký, metadata, issuer, audience, redirect endpoint, các điều kiện thời gian và chính sách liên kết.

Các chuẩn thường gặp là **OpenID Connect (OIDC)** và **SAML 2.0**. OAuth 2.0 chủ yếu là khung **ủy quyền truy cập**, không nên gọi bản thân OAuth 2.0 là chuẩn xác thực hoặc mặc định dùng access token như bằng chứng danh tính tại ứng dụng.

### Luồng đăng nhập SSO kết hợp MFA

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant RP as Ứng dụng A (RP)
    participant IDP as IdP / hệ thống xác thực
    participant P as Chính sách IAM/MFA

    U->>RP: Yêu cầu truy cập ứng dụng
    RP-->>U: Chuyển tới IdP theo phiên SSO
    U->>IDP: Khai báo tài khoản / bắt đầu đăng nhập
    IDP->>P: Kiểm tra trạng thái tài khoản, chính sách, rủi ro
    alt Cần xác thực MFA hoặc tăng cường
        IDP->>U: Yêu cầu yếu tố xác thực phù hợp
        U->>IDP: Hoàn thành thử thách xác thực
        IDP->>P: Kiểm tra điều kiện hoàn tất
    else Phiên IdP hiện tại còn phù hợp
        IDP->>P: Xác nhận assurance/session đáp ứng chính sách
    end
    IDP-->>U: Gửi kết quả liên kết theo giao thức
    U->>RP: Chuyển kết quả đến ứng dụng
    RP->>RP: Xác minh assertion/token và quyền cục bộ
    RP-->>U: Thiết lập phiên ứng dụng nếu được phép
~~~

Đây là sơ đồ **khái niệm**, không phải mô tả từng bước của mọi giao thức. Trong OIDC hoặc SAML có các bước chuyển hướng, trao đổi mã hoặc back-channel tùy cấu hình.

**Điểm cần nhớ:** MFA thường được thực thi tại IdP khi người dùng đăng nhập SSO; RP phải **xác minh kết quả liên kết** và có thể áp dụng chính sách riêng để yêu cầu mức xác thực thích hợp. Không phải ứng dụng nào cũng tự động biết tất cả yếu tố đã được dùng; dữ liệu về mức bảo đảm phải được cung cấp và diễn giải theo một **thỏa thuận tin cậy**.

## 7. SSO không tự động tạo ra MFA

Một hệ thống SSO có thể được thiết kế chỉ với mật khẩu. Khi ấy, người dùng có thể vào nhiều ứng dụng sau **một lần xác thực đơn yếu tố**. SSO giảm số lần nhập mật khẩu, nhưng nếu tài khoản IdP bị chiếm, phạm vi ảnh hưởng có thể mở rộng.

| Cấu hình | Có SSO? | Có MFA? | Nhận định |
|---|---|---|---|
| Nhiều ứng dụng dùng cùng IdP, người dùng chỉ nhập mật khẩu | Có | Không | Đăng nhập tiện hơn nhưng thiếu yếu tố bổ sung |
| IdP yêu cầu mật khẩu + TOTP, các ứng dụng dùng phiên liên kết | Có | Có | MFA tại IdP, nhưng TOTP chưa chống phishing thời gian thực |
| Một ứng dụng độc lập yêu cầu mật khẩu + khóa bảo mật | Không nhất thiết | Có | MFA không cần SSO |
| Ứng dụng cho vào thẳng bằng tài khoản local bỏ qua IdP | Có thể có SSO cho đường khác | Không bảo đảm | Tồn tại **đường bypass** chính sách |
| IdP dùng passkey phù hợp chính sách, RP kiểm tra assurance và quyền | Có thể có | Phụ thuộc cơ chế xác minh | Cần đối chiếu chính sách và tín hiệu bảo đảm |

### Vì sao bật MFA trên IdP chưa đủ?

Hãy đặt câu hỏi cho **tất cả đường truy cập**:

1. Ứng dụng có còn mật khẩu **local** hoặc “đăng nhập với email” song song với SSO không?
2. Có **API tokens**, app passwords, protocol cũ hoặc khóa truy cập không đi qua chính sách MFA không?
3. Có tài khoản **quản trị khẩn cấp**, tài khoản đối tác/khách, tài khoản robot hoặc service account?
4. Người dùng có thể **khôi phục mật khẩu hoặc thay yếu tố MFA** bằng một quy trình yếu hơn đăng nhập thông thường?
5. Khi tài khoản bị khóa, phiên tại ứng dụng có còn sống không?
6. RP có xác minh đúng issuer/audience/signature và điều kiện của assertion không?
7. Có ứng dụng nào chỉ nhận SSO ở web UI, còn ứng dụng di động hoặc công cụ khác vẫn đăng nhập local?

MFA coverage phải được đo trên **mọi đường truy cập có ý nghĩa**, không chỉ trên màn hình SSO chính.

## 8. IAM, IdP và ứng dụng phân chia trách nhiệm thế nào?

Trong mô hình phổ biến, hệ thống quản trị danh tính và nguồn thông tin nhân sự quyết định **ai nên có tài khoản**, IdP quản lý phiên và phương thức xác thực, còn từng ứng dụng kiểm tra **quyền nghiệp vụ** của mình.

~~~mermaid
flowchart LR
    H["Nguồn nhân sự / hợp đồng<br/>sự kiện Joiner–Mover–Leaver"] --> G["IAM/IGA<br/>vòng đời, phê duyệt, vai trò"]
    G --> IDP["IdP<br/>đăng nhập + MFA + phiên"]
    G --> PR["Provisioning/SCIM<br/>tạo/sửa/vô hiệu hóa tài khoản"]
    PR --> A["Ứng dụng A"]
    PR --> B["Ứng dụng B"]
    IDP -->|"SSO assertions"| A
    IDP -->|"SSO assertions"| B
    A --> AUTH["Phân quyền cục bộ và phiên ứng dụng"]
    B --> AUTH
~~~

Không có quy tắc rằng tất cả tổ chức phải dùng đúng các hệ thống như sơ đồ: có nơi IdP làm nhiều chức năng IAM, có nơi ứng dụng tự quản lý quyền, có nơi không dùng SCIM. Điều quan trọng là **phân công ai là nguồn sự thật cho mỗi loại dữ liệu** và có cơ chế kiểm tra đồng bộ.

| Dữ liệu/quyết định | Chủ sở hữu có thể là | Hệ quả khi không rõ |
|---|---|---|
| Người còn thuộc tổ chức? | HR/hệ thống hợp đồng | Người đã nghỉ vẫn được xem là đang hoạt động |
| Tài khoản và định danh trung tâm | IAM/IdP | Trùng tài khoản, nhầm người, đổi email làm mất liên kết |
| Người dùng đã đăng ký phương thức MFA nào? | IdP/authenticator service | Authenticator cũ không được thu hồi |
| Vai trò trong ứng dụng | IAM + chủ ứng dụng | Tài khoản còn quyền sau khi chuyển bộ phận |
| Phiên ứng dụng đang hoạt động | RP/ứng dụng | Khóa IdP không lập tức chấm dứt truy cập |
| API key/personal token | RP hoặc nền tảng phát hành token | Token cũ tiếp tục hoạt động ngoài phiên SSO |
| Người được phê duyệt quyền đặc biệt | Owner tài nguyên/IGA/PAM | Quyền cao tồn tại vĩnh viễn hoặc không được kiểm toán |

## 9. Provisioning không giống SSO

Một trong những nhầm lẫn phổ biến nhất là **“dùng SSO rồi thì không cần tạo/xóa account ở ứng dụng”**.

Thực tế thường có hai đường riêng:

- **Authentication/federation:** người dùng xác thực với IdP, RP xác minh assertion và thiết lập phiên.
- **Provisioning/deprovisioning:** tạo, cập nhật, vô hiệu hóa hoặc xóa hồ sơ/tài khoản tại RP theo chính sách vòng đời.

Một ứng dụng có thể tự tạo tài khoản khi người dùng đăng nhập lần đầu qua SSO, thường gọi là **Just-In-Time (JIT) provisioning**. Nhưng việc tự tạo vào lần đầu **không đồng nghĩa có cơ chế tự thu hồi khi người dùng nghỉ việc**.

### SCIM nằm ở đâu?

**System for Cross-domain Identity Management (SCIM)** là chuẩn giúp trao đổi và quản lý các tài nguyên danh tính như Users/Groups giữa các hệ thống. Trong nhiều triển khai, công cụ provisioning dùng SCIM để tạo tài khoản, cập nhật thuộc tính/nhóm và đánh dấu tài khoản không còn hoạt động.

Ví dụ tình huống:

| Tình huống | SSO giải quyết | Provisioning/SCIM cần giải quyết |
|---|---|---|
| Nhân viên đăng nhập ứng dụng lần đầu | Xác thực và tạo phiên liên kết | Tài khoản có được tạo không, gắn đúng quyền không |
| Nhân viên đổi bộ phận | Vẫn có thể dùng IdP cũ | Bỏ nhóm/quyền cũ, cấp quyền mới đã duyệt |
| Nhân viên nghỉ việc | IdP không cho đăng nhập mới | Vô hiệu hóa tài khoản RP, thu hồi khóa/token/phiên theo khả năng |
| Đối tác hết hợp đồng | Không cấp thêm phiên SSO | Thu hồi guest account và các quyền chia sẻ còn tồn tại |
| Người dùng đổi email | SSO phải liên kết đúng danh tính | Không tạo tài khoản mới nhầm hoặc chiếm nhầm tài khoản người khác |

**Không coi kết quả SCIM thành công là bằng chứng đã chấm dứt mọi phiên/token.** Tác động phụ thuộc việc ứng dụng triển khai cơ chế deprovisioning và quản lý session. Cần đo cả kết quả thực tế trên ứng dụng.

### Định danh ổn định quan trọng hơn email

Email có thể đổi tên, thay tên miền hoặc được tái sử dụng. Khi liên kết tài khoản giữa IdP và RP, nên dựa vào **định danh ổn định, không dễ bị tái sử dụng** trong phạm vi tin cậy: chẳng hạn subject identifier do IdP cấp, hoặc ID đối tượng được quản lý theo hợp đồng. Các thuộc tính như email có thể được cung cấp để hiển thị/giao tiếp nhưng không luôn phù hợp làm khóa định danh duy nhất.

Đặc biệt, cần đánh giá các trường hợp **đổi email, merge tài khoản, chuyển nhà cung cấp danh tính và tái tuyển dụng** để tránh gán dữ liệu một người cho người khác.

## 10. Vòng đời tài khoản: Joiner – Mover – Leaver (JML)

Vòng đời tài khoản nên phản ánh **vòng đời quyền được phép truy cập** chứ không chỉ một thao tác tạo user và xóa user. Mô hình JML là cách tổ chức phổ biến:

~~~mermaid
flowchart TD
    A["Chưa được cấp danh tính"] --> B["Joiner<br/>Tạo tài khoản, chứng minh danh tính<br/>gắn MFA và cấp quyền ban đầu"]
    B --> C["Active<br/>Đánh giá phiên, quyền và yếu tố"]
    C --> D["Mover<br/>Đổi vai trò, thu hồi quyền cũ<br/>cấp quyền mới có phê duyệt"]
    D --> C
    C --> E["Suspended<br/>Tạm khóa khi có sự cố/nghỉ dài"]
    E --> C
    C --> F["Leaver<br/>Khóa đăng nhập, thu hồi phiên/token<br/>deprovision, lưu giữ/xóa theo chính sách"]
    E --> F
    F --> G["Đã kết thúc<br/>Kiểm tra quyền và dữ liệu còn lại"]
~~~

Các tổ chức có thể thêm trạng thái **pre-hire, probation, contractor, inactive, compromised, alumni** hoặc quy trình xử lý dữ liệu theo quy định. Quan trọng là mỗi trạng thái có **người chịu trách nhiệm, điều kiện kích hoạt và hành động bảo mật**.

### Bốn đối tượng phải xét trong mọi sự kiện JML

1. **Tài khoản:** còn tồn tại/được kích hoạt ở IdP và các RP không?
2. **Quyền:** nhóm, vai trò, tài nguyên và quyền đặc biệt có đúng không?
3. **Authenticators:** mật khẩu, passkey, khóa bảo mật, ứng dụng OTP, thiết bị và các phương thức dự phòng nào còn gắn với người dùng?
4. **Phiên/token:** SSO session, RP sessions, refresh tokens, personal access tokens, API keys và remembered devices còn hiệu lực không?

Chỉ thay một trong bốn đối tượng có thể để lại đường truy cập ngoài ý muốn.

## 11. Joiner: tạo danh tính và đưa MFA vào đúng thời điểm

**Joiner** là khi một người bắt đầu cần truy cập tổ chức, chẳng hạn nhân viên mới, nhà thầu hoặc người dùng đối tác. Mục tiêu không phải chỉ là “tạo được username” mà là **cấp đúng danh tính, đúng vai trò ban đầu và một phương thức xác thực không bị chiếm ngay từ lần đăng nhập đầu**.

### Quy trình đề xuất

1. **Xác định nguồn sự thật:** sự kiện tuyển dụng/hợp đồng đã được phê duyệt, ngày hiệu lực, người quản lý, loại người dùng.
2. **Kiểm chứng danh tính phù hợp mức rủi ro:** đối chiếu thông tin và kênh liên hệ đã được xác minh, đặc biệt trước khi cấp quyền nhạy cảm.
3. **Tạo định danh ổn định:** tránh username trùng hoặc tự liên kết bằng email chưa kiểm chứng.
4. **Cấp quyền tối thiểu:** theo chức danh/nhiệm vụ và ngày hiệu lực; các quyền cao cần phê duyệt riêng.
5. **Thiết lập kênh kích hoạt:** gửi lời mời hoặc thông tin khởi tạo qua kênh an toàn, có hạn dùng; không gửi mật khẩu chung qua email hàng loạt.
6. **Đăng ký authenticator ban đầu:** ưu tiên phương thức chống phishing theo rủi ro; xác minh đúng người được gắn thiết bị/khóa.
7. **Đăng ký phương thức dự phòng:** khi chính sách cho phép, dùng một lựa chọn độc lập và quy trình khôi phục được bảo vệ.
8. **Áp dụng chính sách truy cập:** chỉ khi hoàn tất điều kiện đăng ký MFA mới được vào ứng dụng nhạy cảm.
9. **Kiểm tra tại RP:** tài khoản và quyền ứng dụng đã được tạo đúng hay chưa, không chỉ thấy IdP đăng nhập thành công.
10. **Ghi bằng chứng:** ai phê duyệt, thời điểm cấp quyền, loại authenticator, trạng thái hoàn thành và sự kiện bất thường; không lưu bí mật khôi phục ở log.

### Vì sao bootstrap là thời điểm nhạy cảm?

Ở lần đầu, người dùng **chưa có authenticator đã được xác thực trước đó**. Nếu kẻ gian có thể chặn email mời hoặc gọi hỗ trợ tự nhận là nhân viên mới, chúng có thể đăng ký thiết bị của mình rồi trở thành chủ tài khoản trên thực tế.

Do đó, quy trình đăng ký MFA ban đầu cần có **bước xác minh danh tính và kênh chuyển giao** phù hợp. Đối với tài khoản đặc quyền, có thể yêu cầu cấp khóa bảo mật trực tiếp hoặc cơ chế được quản lý chặt hơn. Không nhầm một link đăng ký được gửi qua email với chứng cứ danh tính mạnh.

### Ví dụ

Nhân viên A bắt đầu làm ở bộ phận hỗ trợ khách hàng. Hệ thống nguồn tạo yêu cầu cấp tài khoản cho A, IAM cấp nhóm hỗ trợ, IdP yêu cầu đăng ký một authenticator thích hợp. Khi A vào hệ thống ticket qua SSO, ứng dụng kiểm tra người dùng được cấp quyền hỗ trợ.

Nếu A xác thực MFA thành công nhưng **chưa được cấp nhóm hỗ trợ**, ứng dụng phải từ chối quyền xử lý ticket. Đây là **kết quả đúng về bảo mật**, không phải lỗi MFA.

## 12. Mover: quyền phải thay đổi theo vai trò, không chỉ thêm mới

**Mover** xảy ra khi nhân viên chuyển bộ phận, được thăng chức, đổi dự án hoặc chuyển từ nhân viên chính thức sang nhà thầu.

Rủi ro thường gặp là **permission accumulation**: hệ thống cấp quyền mới nhưng quên thu hồi quyền cũ. MFA vẫn hoạt động bình thường, SSO vẫn thành công, còn quyền truy cập vượt quá nhu cầu thực tế.

### Các bước cần làm

- Xác định vai trò nguồn và vai trò đích, ngày thay đổi có hiệu lực.
- Xác nhận ai chịu trách nhiệm phê duyệt quyền mới, nhất là nhóm quản trị hoặc tài nguyên nhạy cảm.
- **Thu hồi quyền không còn phù hợp** trước hoặc đồng thời với việc cấp quyền mới theo chính sách.
- Cập nhật nhóm/thuộc tính ở IdP và hồ sơ tại từng ứng dụng.
- Đánh giá thay đổi yêu cầu MFA: tài khoản mới có quyền xem dữ liệu nhạy cảm có thể cần phương thức mạnh hơn hoặc step-up.
- Đánh giá các phiên/token đã mở dưới quyền cũ: nếu ứng dụng cache quyền trong phiên, cần làm mới hoặc thu hồi phiên phù hợp.
- Kiểm tra sự đồng bộ thành công ở từng RP, không chỉ sự kiện “group changed” ở hệ thống trung tâm.
- Lên lịch review sau chuyển vai trò để xử lý quyền bị bỏ sót.

### Ví dụ về tích lũy quyền

Nhân viên B chuyển từ kế toán sang vận hành hệ thống.

| Trạng thái | Quyền kế toán | Quyền vận hành | Yêu cầu MFA |
|---|---|---|---|
| Trước khi chuyển | Có, theo nhiệm vụ kế toán | Không | MFA theo chính sách kế toán |
| Ngay sau khi chuyển, nhưng xử lý sai | **Vẫn có** | Có | Đã MFA vẫn không sửa được quyền thừa |
| Sau khi hoàn tất đúng quy trình | Thu hồi trừ ngoại lệ được phê duyệt | Cấp đúng vai trò | Phương thức đủ mạnh cho quyền vận hành, step-up khi cần |

**MFA không phải bộ lọc tự động xóa quyền.** Người có mật khẩu và khóa bảo mật hợp lệ vẫn có thể lạm dụng hoặc vô tình truy cập dữ liệu không cần thiết nếu IAM cấp quyền quá rộng.

## 13. Leaver: vô hiệu hóa đăng nhập chưa chắc đã thu hồi mọi truy cập

**Leaver** là khi nhân viên nghỉ việc, hợp đồng hết hạn, đối tác bị chấm dứt hoặc một định danh không còn đủ điều kiện sử dụng.

Sai lầm nguy hiểm: chỉ **disable ở IdP**, thấy người đó không đăng nhập SSO mới được, rồi kết luận mọi ứng dụng đã an toàn. Một số RP có phiên riêng, refresh token, API key, password local hoặc cơ chế hoạt động offline; các tài sản này có thể tiếp tục dùng cho đến khi hết hạn hoặc bị thu hồi theo khả năng của hệ thống.

### Trình tự xử lý theo rủi ro

1. Nhận sự kiện chấm dứt từ nguồn có thẩm quyền, xác định **thời điểm phải khóa**.
2. Khóa/vô hiệu hóa danh tính trung tâm, ngăn các lần xác thực mới.
3. Thu hồi các phiên IdP và token còn hoạt động theo khả năng nền tảng.
4. Kích hoạt deprovision tại các RP (SCIM, API quản trị hoặc quy trình thủ công có kiểm chứng).
5. Thu hồi phiên RP, refresh tokens, personal access tokens, API keys, app passwords và tài khoản local khi các cơ chế đó tồn tại.
6. Thu hồi quyền nhóm, guest access, đặc quyền tạm, liên kết thiết bị và authenticator đã đăng ký.
7. Xử lý tài sản và dữ liệu: bàn giao owner, lưu giữ hồ sơ theo chính sách, không xóa dữ liệu pháp lý cần bảo tồn chỉ để “dọn tài khoản”.
8. Xác nhận kết quả thực tế trên các ứng dụng trọng yếu; ghi những ngoại lệ và người chịu trách nhiệm.
9. Giám sát bất thường sau khi khóa, thử đăng nhập/kiểm tra token theo phương thức kiểm thử an toàn.

### SSO logout không phải nút “xóa mọi phiên”

Có thể tồn tại đồng thời:

- **Phiên IdP:** cho phép IdP nhận diện người dùng ở các lần truy cập tiếp theo.
- **Phiên tại RP:** do ứng dụng cấp sau khi xác minh kết quả SSO.
- **Access token:** được dùng gọi tài nguyên/API trong phạm vi và thời hạn của token.
- **Refresh token:** có thể dùng lấy access token mới nếu chưa bị thu hồi và các điều kiện cho phép.
- **Ứng dụng/thiết bị offline:** có thể giữ dữ liệu hoặc phiên bản cache ngoài mạng.

Khả năng “logout toàn hệ thống” tùy các giao thức và sự hỗ trợ của RP. Một số phương án như front-channel/back-channel logout, token revocation, session management và continuous access evaluation có thể giảm độ trễ, nhưng **không phải mặc định mọi ứng dụng triển khai đầy đủ**.

**Tiêu chí hoàn thành Leaver phải là quyền truy cập đã bị chặn theo chính sách tại các hệ thống liên quan**, không phải chỉ là một sự kiện “User disabled” ở bảng điều khiển IdP.

## 14. Vòng đời của chính yếu tố MFA

Tài khoản có vòng đời JML; **mỗi authenticator gắn với tài khoản cũng có vòng đời riêng**:

~~~mermaid
flowchart LR
    A["Xác minh người đăng ký"] --> B["Enroll / Bind<br/>Gắn authenticator"]
    B --> C["Active<br/>Dùng khi xác thực"]
    C --> D["Replace / Rotate<br/>Đổi điện thoại, khóa, passkey"]
    D --> C
    C --> E["Suspend / Revoke<br/>Mất, nghi lộ, nghỉ việc"]
    E --> F["Retired<br/>Không còn được chấp nhận"]
    C --> G["Recovery<br/>Cơ chế đã phê duyệt"]
    G --> B
~~~

Các sự kiện cần bảo vệ:

| Sự kiện | Nguy cơ chính | Kiểm soát cần xét |
|---|---|---|
| Đăng ký factor đầu tiên | Kẻ khác giả làm người nhận tài khoản | Chứng minh danh tính, kênh bootstrap đáng tin |
| Thêm factor mới | Kẻ chiếm phiên thêm thiết bị của mình | Reauthentication/step-up, thông báo độc lập, ghi audit |
| Đổi số điện thoại | SIM swap hoặc chiếm quyền số | Không coi số điện thoại là bằng chứng danh tính duy nhất |
| Mất khóa/điện thoại | Người hợp lệ bị khóa, attacker giả yêu cầu hỗ trợ | Quy trình recovery nhiều bước, giới hạn quyền hỗ trợ |
| Đổi thiết bị | Factor cũ vẫn được giữ và có thể bị dùng | Thu hồi cũ theo chính sách, kiểm tra thiết bị mới |
| Nghỉ việc | Token/khóa/passkey còn gắn với account | Revoke authenticator và account access |
| Nghi tài khoản bị chiếm | Kẻ tấn công có thể đã thêm factor mới | Kiểm kê factors, revoke, reset session, điều tra |

### Vì sao recovery là “đường đăng nhập thứ hai”?

Nếu người dùng phải dùng khóa bảo mật chống phishing để đăng nhập nhưng hỗ trợ có thể **tắt MFA chỉ sau một cuộc gọi và vài thông tin dễ tìm**, kẻ tấn công sẽ chọn tấn công bộ phận hỗ trợ thay vì tấn công khóa bảo mật.

Một quy trình recovery tốt thường cân nhắc:

- Xác minh người yêu cầu bằng cách **không chỉ dựa vào dữ liệu dễ biết** như ngày sinh, số nhân viên hoặc email.
- Sử dụng factor dự phòng đã đăng ký trước, recovery code một lần hoặc xác minh có người phê duyệt phù hợp.
- Ghi nhận yêu cầu, người xử lý, phương thức xác minh và thời điểm.
- Cảnh báo qua kênh liên hệ **đã được xác minh trước**, nhất là khi thêm/thay authenticator.
- Giới hạn thời gian/quyền của đường truy cập tạm; không tự chuyển tài khoản sang mật khẩu đơn yếu tố vô thời hạn.
- Với quyền cao, có thể yêu cầu **phê duyệt kép** và cách xác minh mạnh hơn.
- Thu hồi factor cũ khi mất hoặc nghi đã bị xâm phạm và xem xét tất cả các phiên còn hoạt động.

Khả năng phục hồi là yêu cầu vận hành thật, không phải điều nên loại bỏ để tăng bảo mật. Thiết kế tốt cho phép người dùng hợp lệ khôi phục quyền với **kiểm soát tương xứng rủi ro**, không tạo một đường bypass mặc định yếu hơn.

## 15. Step-up MFA và rủi ro của phiên SSO đã tồn tại

Không phải mọi hành động đều cần cùng một mức xác thực. Ví dụ một nhân viên đã đăng nhập SSO vào cổng thông tin chung, sau đó mở giao diện **thay đổi thông tin chuyển tiền** hoặc **cấp quyền quản trị**. Ứng dụng cần cân nhắc **xác thực lại gần thời điểm hành động nhạy cảm**.

Đây là ý tưởng của **step-up authentication**:

1. RP phát hiện hành động có rủi ro cao.
2. RP yêu cầu bằng chứng xác thực đủ mạnh hoặc đủ mới theo chính sách.
3. IdP thực hiện xác thực lại/MFA phù hợp, nếu có khả năng và hợp đồng liên kết hỗ trợ.
4. RP kiểm tra kết quả, thời điểm và ngữ cảnh trước khi cho phép hành động.
5. RP ghi lại quyết định mà không lưu OTP, thông tin sinh trắc hay bí mật authenticator vào log.

### Một số tín hiệu dùng trong hệ thống liên kết

Trong OpenID Connect, các khái niệm có thể liên quan:

- **`auth_time`:** thời điểm xác thực người dùng tại nhà cung cấp định danh.
- **`acr`:** thông tin về *authentication context class* khi nhà cung cấp định danh hỗ trợ và các bên thống nhất ý nghĩa.
- **`amr`:** thông tin về phương thức xác thực đã sử dụng khi được cung cấp.
- **`max_age`:** tham số có thể yêu cầu giới hạn tuổi của lần xác thực.
- **`prompt`:** tham số ảnh hưởng đến hành vi tương tác, trong đó `login` yêu cầu xác thực lại trong ngữ cảnh chuẩn.

Các tín hiệu này **không phải bằng chứng đủ** khi được đọc mà không kiểm tra **issuer, audience, chữ ký, thời hạn, ngữ cảnh giao thức và quy ước giá trị**. Ví dụ, thấy một claim `amr` có chữ “mfa” không tự chứng minh phiên đáp ứng yêu cầu chống phishing của ứng dụng; cần có chính sách và sự tin cậy cụ thể.

### Reauthentication khác việc chỉ hiển thị màn hình hỏi mật khẩu

Một ứng dụng chỉ hỏi lại mật khẩu trước khi xóa tài nguyên có thể hữu ích, nhưng không đương nhiên đạt yêu cầu MFA mới. Ngược lại, một RP có thể có khả năng dùng bằng chứng về phiên xác thực mạnh còn đủ mới tại IdP mà không cần lại một prompt, nếu chính sách và giao thức cho phép.

**Quyết định cần dựa trên rủi ro và mức bảo đảm đã kiểm chứng**, không chỉ số lượng popup người dùng đã nhìn thấy.

## 16. Ba lớp phiên/token phải được quản lý xuyên vòng đời

Hãy tưởng tượng một người dùng có:

- Phiên tại IdP kéo dài theo chính sách.
- Phiên tại ứng dụng A và B có thời hạn riêng.
- Một API token cá nhân tạo trong ứng dụng B.

Nếu tài khoản bị khóa ở IdP, lần truy cập mới yêu cầu SSO có thể bị từ chối. Nhưng **ứng dụng A/B hoặc API có thể tiếp tục chấp nhận phiên/token hiện tại** nếu không có cơ chế thu hồi tương ứng.

| Loại trạng thái | Nơi quản lý | Khi đổi vai trò/nghỉ việc cần hỏi |
|---|---|---|
| IdP session | Nhà cung cấp danh tính | Có bị chấm dứt hoặc yêu cầu reauthentication không? |
| RP/application session | Từng ứng dụng | Có bị invalidated hay vẫn đến khi timeout? |
| Access token | Authorization server/resource server | Token còn hiệu lực bao lâu, có bị thu hồi/đánh giá lại không? |
| Refresh token | Nhà phát hành token/ứng dụng | Có cơ chế revoke, rotation và phát hiện replay không? |
| Personal/API token | Ứng dụng hoặc nền tảng phát hành | Có bị thu hồi khi user disabled hoặc role thay đổi không? |
| Device trust/remembered MFA | IdP và/hoặc ứng dụng | Dấu “trusted device” có bị gỡ khi sự cố/leaver không? |
| Offline/local data | Ứng dụng và thiết bị | Dữ liệu đã được tải về có thể bị sử dụng tiếp không? |

Việc vô hiệu hóa một tài khoản **không thể thu hồi dữ liệu mà người dùng đã sao chép hợp lệ trước đó**. Do đó, vòng đời truy cập còn liên quan đến DLP, quản lý thiết bị, mã hóa và phân loại dữ liệu, không chỉ MFA/SSO.

## 17. Thiết kế chính sách theo mức độ rủi ro

Một chính sách triển khai hợp lý thường xét **ai**, **tài nguyên nào**, **hành động nào**, **ngữ cảnh phiên** và **phương thức MFA có thể dùng**.

| Nhóm / hoạt động | Chính sách xác thực gợi ý | Kiểm soát IAM và vòng đời |
|---|---|---|
| Người dùng thông thường vào ứng dụng công việc | MFA theo chính sách tổ chức; ưu tiên phương thức chống phishing khi có thể | Quyền tối thiểu và review theo vai trò |
| Nhân viên có dữ liệu nhạy cảm | MFA mạnh hơn và kiểm tra ngữ cảnh rủi ro | Nhóm quyền được phê duyệt, audit truy cập |
| Quản trị viên / PAM | Phishing-resistant MFA, reauthentication/step-up cho hành động cao rủi ro | Quyền đặc biệt theo thời hạn, phê duyệt, giám sát phiên |
| Tài khoản guest/đối tác | MFA phù hợp quan hệ liên kết và khả năng xác minh | Sponsor, ngày hết hạn, review và deprovision |
| Bộ phận hỗ trợ reset MFA | MFA mạnh cho chính nhân viên hỗ trợ và quy trình xác minh người yêu cầu | Tách nhiệm vụ, ghi audit, hạn chế quyền reset |
| Tài khoản khẩn cấp | Cơ chế dự phòng được quản trị rất chặt và thử định kỳ | Sở hữu rõ, cảnh báo mọi lần sử dụng, ngoại lệ có thời hạn |
| Tài khoản service/workload | Không dùng MFA tương tác theo kiểu người dùng nếu không phù hợp | Workload identity, chứng chỉ/khóa ngắn hạn, ít quyền, rotation |

Đây là **ma trận minh họa**; tổ chức phải tự xác định mức rủi ro, yêu cầu pháp lý và khả năng triển khai. Không có quy tắc chung rằng mỗi ứng dụng, mỗi cá nhân đều cần một số phút timeout giống nhau.

### Tài khoản máy và API không nên bị “bỏ quên” vì không có MFA popup

Một tiến trình tự động không thể bấm xác nhận push hay cắm khóa bảo mật như người dùng. Với **non-human identities**, mục tiêu tương đương là xác minh workload và giới hạn quyền qua các cơ chế phù hợp: identity ràng buộc với môi trường chạy, khóa/chứng chỉ được bảo vệ, mTLS khi thích hợp, token ngắn hạn, quyền tối thiểu, rotation và theo dõi sử dụng.

**Không** tạo một tài khoản người dùng “miễn MFA mãi mãi” rồi dùng cho nhiều dịch vụ vì hệ thống tự động không tiện xác thực tương tác. Đây là loại ngoại lệ dễ trở thành đường bypass.

## 18. Những đường bypass có thể phá hỏng thiết kế MFA + SSO

Mô hình kiểm soát nên bắt đầu từ những đường truy cập thực tế:

| Đường truy cập | Thất bại có thể xảy ra | Biện pháp ưu tiên |
|---|---|---|
| Web SSO chính | IdP chỉ yêu cầu mật khẩu | Chính sách MFA dựa rủi ro, ưu tiên chống phishing |
| Login local của ứng dụng | Bỏ qua IdP và chính sách MFA tập trung | Vô hiệu hóa nếu không cần, hoặc bảo vệ ngang mức |
| Legacy protocol | Không hỗ trợ MFA hiện đại | Loại bỏ/chặn hoặc áp dụng cổng kiểm soát được phê duyệt |
| Password reset | Có thể tự đổi mật khẩu bằng email bị chiếm | Kênh recovery phù hợp, thông báo, chống lạm dụng |
| MFA reset / factor change | Helpdesk bị giả mạo người dùng | Xác minh người yêu cầu mạnh, audit, tách nhiệm vụ |
| Guest account | Chính sách MFA khác người dùng nội bộ | Kiểm tra trust đối tác và owner/expiry |
| API key/token | Tiếp tục hoạt động sau khi người dùng nghỉ | Kiểm kê, giới hạn quyền/hạn dùng, revoke |
| IdP session bị chiếm | Người dùng không bị hỏi lại yếu tố | Bảo vệ phiên, step-up, phát hiện bất thường |
| RP session kéo dài | IdP disable nhưng RP còn active | Session revocation, timeout, test leaver |
| Break-glass account | Ngoại lệ MFA không kiểm soát | Dùng cực hạn chế, quản lý độc lập, cảnh báo và diễn tập |

**Đường yếu nhất quyết định khả năng phòng thủ tổng thể.** Người tấn công thường không cần phá khóa FIDO2 nếu có một đường phục hồi hoặc login local yếu hơn để đi vòng.

## 19. Đăng nhập bị chiếm không luôn đồng nghĩa yếu tố xác thực bị phá

Phải phân biệt ba nhóm sự cố:

1. **Credential compromise:** mật khẩu hoặc authenticator bị đánh cắp/chiếm quyền.
2. **Session compromise:** kẻ tấn công có cookie/token hợp lệ mà không cần thực hiện lại MFA.
3. **Authorization/lifecycle error:** danh tính có quyền quá rộng hoặc còn truy cập sau khi hết hợp đồng.

MFA đặc biệt hữu ích trong nhóm đầu, nhưng **không tự loại bỏ** hai nhóm sau.

### Một kịch bản điển hình

Nhân viên đã MFA thành công tại IdP. Sau đó, trình duyệt bị nhiễm mã độc và cookie phiên của một ứng dụng bị lấy đi. Dù attacker không biết mật khẩu hay sở hữu khóa bảo mật, chúng vẫn có thể thử dùng cookie nếu ứng dụng chấp nhận.

Ứng phó không phải “tắt MFA vì vô dụng”, mà là bổ sung:

- Bảo vệ endpoint, hạn chế và giám sát session tokens.
- Thiết lập session lifetime/re-authentication phù hợp.
- Step-up khi thực hiện thao tác nhạy cảm.
- Cơ chế revoke phiên/token khi phát hiện sự cố.
- Phân quyền tối thiểu và nhật ký kiểm toán để giới hạn/đánh giá tác động.

Với MFA chống phishing, nguy cơ relay thông tin xác thực giảm rõ rệt; nhưng **trạng thái phiên sau xác thực vẫn cần phòng vệ**.

## 20. Ca thực hành 1 — Nhân viên mới đăng nhập được nhưng không vào ứng dụng

**Bối cảnh:** Nhân viên C được cấp tài khoản công ty và đã đăng ký authenticator. Khi truy cập hệ thống tài liệu qua SSO, IdP báo đăng nhập thành công, nhưng ứng dụng báo “Không có quyền”.

### Chẩn đoán theo lớp

| Câu hỏi | Nếu câu trả lời là “có” | Bước tiếp |
|---|---|---|
| Tài khoản IdP đang active? | Danh tính trung tâm tồn tại | Xem luồng SSO |
| MFA đã thành công? | Xác thực đã đạt | Không tiếp tục reset factor vô cớ |
| Assertion/response hợp lệ với RP? | Liên kết xác thực đúng | Kiểm tra account mapping |
| Ứng dụng có bản ghi user đúng subject? | Đã provision/liên kết | Kiểm tra quyền nghiệp vụ |
| User có nhóm/vai trò cần thiết? | Được cấp quyền | Kiểm tra chính sách ứng dụng |
| Quyền đã cập nhật tại RP? | Đồng bộ hoàn tất | Xem rule/constraint còn lại |

**Kết luận:** Đăng nhập thành công tại IdP chỉ chứng minh **xác thực** đã được chấp nhận. Nó không có nghĩa HR/IGA đã phê duyệt quyền, SCIM đã provision thành công hoặc ứng dụng phải cho phép mọi hành động.

### Hành động khắc phục

- Đối chiếu danh tính theo identifier ổn định, không ghép bừa theo email.
- Kiểm tra sự kiện cấp quyền từ nguồn IAM và trạng thái đồng bộ.
- Chỉ cấp nhóm/vai trò đã được phê duyệt, không thêm quyền quản trị để “chữa nhanh”.
- Xác minh lại quyền tại RP và lưu audit trail.

## 21. Ca thực hành 2 — Nhân viên nghỉ việc nhưng vẫn mở được ứng dụng

**Bối cảnh:** Nhân viên D bị vô hiệu hóa tài khoản IdP lúc 17:00. Lúc 17:10, một trình duyệt đã mở ứng dụng từ trước vẫn tải được nội dung.

### Nguyên nhân có thể

- Ứng dụng có **session cookie riêng** chưa hết hạn.
- RP không hỗ trợ logout/revocation khi IdP disable.
- Quyền vẫn có hiệu lực trong cache hoặc trong access token.
- Tài khoản RP chưa được deprovision; đồng bộ đang chậm hoặc thất bại.
- Tài khoản local hoặc token API không phụ thuộc vào SSO.

### Cách đánh giá và xử lý

1. Xác nhận yêu cầu thu hồi quyền của D và thời điểm có hiệu lực.
2. Kiểm tra IdP đã chặn xác thực mới chưa.
3. Kiểm tra luồng provisioning/SCIM tại RP.
4. Xem chức năng revoke **phiên RP và token**; nếu không hỗ trợ, xác định nguy cơ và giới hạn thời hạn phiên.
5. Kiểm kê API keys, app passwords, guest sharing và quyền local có liên quan.
6. Dùng một tài khoản/thử nghiệm được cấp phép để xác minh rằng cả **đăng nhập mới lẫn phiên cũ** bị xử lý theo chính sách.
7. Ghi lại độ trễ và ngoại lệ để điều chỉnh thiết kế.

Đừng chỉ chụp ảnh màn hình “Disabled” ở IdP làm bằng chứng duy nhất cho toàn bộ quy trình Leaver.

## 22. Ca thực hành 3 — Mất điện thoại MFA và nguy cơ chiếm tài khoản

**Bối cảnh:** Người dùng E làm mất điện thoại chứa ứng dụng OTP. E gọi bộ phận hỗ trợ yêu cầu xóa factor cũ và đăng ký điện thoại mới.

Có hai kết quả cần đảm bảo **đồng thời**:

- E thật có đường khôi phục truy cập hợp lý.
- Kẻ giả danh E không thể dùng quy trình hỗ trợ để thay factor bằng thiết bị của mình.

### Thiết kế xử lý

1. Ghi nhận yêu cầu từ kênh hỗ trợ được kiểm soát.
2. Xác minh danh tính theo quy trình phù hợp rủi ro; không hỏi một vài thông tin dễ biết làm bằng chứng duy nhất.
3. Kiểm tra factor dự phòng hoặc recovery code đã cấp trước nếu có.
4. Giới hạn người có thể phê duyệt reset và lưu audit.
5. Thu hồi authenticator mất hoặc nghi lộ theo quy trình.
6. Cho đăng ký authenticator mới bằng một luồng bảo vệ, không dùng link vô hạn.
7. Thu hồi/đánh giá phiên hiện có nếu có nghi vấn bị chiếm tài khoản.
8. Gửi thông báo độc lập về sự kiện thay factor.
9. Với tài khoản đặc quyền, tăng điều kiện xác minh hoặc phê duyệt kép.

**Điểm rút ra:** bảo mật của MFA không chỉ nằm ở lúc bấm “Approve” hoặc nhập OTP, mà còn ở **cách factor được gắn, thay thế và thu hồi**.

## 23. Ca thực hành 4 — Chuyển vai trò, SSO và MFA vẫn xanh nhưng quyền đã sai

**Bối cảnh:** Người dùng F chuyển từ tài chính sang dự án kỹ thuật. IdP vẫn yêu cầu khóa bảo mật và mọi lần đăng nhập đều thành công. Tuy nhiên, F vẫn truy cập được báo cáo tài chính cũ.

### Phân tích

- **MFA:** không có dấu hiệu thất bại; người dùng kiểm soát authenticator hợp lệ.
- **SSO:** đúng cơ chế, ứng dụng nhận diện F.
- **IAM:** có lỗi quản trị quyền theo vòng đời Mover.
- **RP:** có thể cache quyền trong session hoặc còn nhóm local chưa thu hồi.

### Cần thực hiện

Thu hồi quyền tài chính không còn cần, cập nhật nhóm và role ở mọi ứng dụng, kiểm tra session/token chịu ảnh hưởng, ghi bằng chứng và tổ chức access review. Khi F nhận quyền kỹ thuật mới, xem xét **MFA mạnh hơn/step-up** nếu phạm vi đó nhạy cảm.

Mấu chốt là **đúng người nhưng sai quyền cũng là một sự cố bảo mật**.

## 24. Trường hợp tài khoản khách, đối tác và người dùng bên ngoài

Với khách/đối tác, các tổ chức có thể tin cậy IdP bên ngoài thay vì trực tiếp đăng ký mọi authenticator. Khi đó, cần trả lời:

- Ai là **sponsor/owner** của khách và ai chứng nhận vẫn cần quyền?
- IdP bên ngoài có yêu cầu MFA ở mức độ tương đương chính sách nội bộ không?
- Ứng dụng có phân biệt loại người dùng, issuer và nguồn trust?
- Đối tác có thông báo khi người đó nghỉ việc không?
- Quyền chia sẻ và tài khoản guest có **ngày hết hạn**, review hoặc cơ chế thu hồi không?
- Nếu đối tác thay đổi IdP, khóa ký hoặc subject identifier, quá trình account linking xử lý thế nào?
- Có phương án thu hồi khẩn cấp quyền guest mà không cần chờ hệ thống bên ngoài không?

Không mặc định một assertion “đã được xác thực” từ đối tác có nghĩa họ dùng cùng phương thức MFA hoặc cùng quy trình identity proofing. Mức độ tin cậy cần được **xác định trong thỏa thuận federation/chính sách** và kiểm tra tương ứng.

## 25. Quản lý ngoại lệ và tài khoản khẩn cấp

Một hệ thống SSO/MFA tập trung có thể trở thành **điểm phụ thuộc lớn**. Khi IdP gặp sự cố, tổ chức cần phương án để khôi phục khả năng quản trị mà không thiết lập một đường bypass phổ biến cho mọi người.

Những kiểm soát thường cần cân nhắc:

- Chỉ một số rất ít tài khoản khẩn cấp với **mục đích và chủ sở hữu rõ ràng**.
- Authentication method và credential được bảo vệ độc lập theo mô hình rủi ro.
- Quyền sử dụng hạn chế cho tình huống khẩn cấp; giám sát mọi lần đăng nhập.
- Không để tài khoản khẩn cấp trở thành tài khoản công việc hằng ngày.
- Thử diễn tập có kiểm soát để bảo đảm cách khôi phục thật sự hoạt động.
- Review/rotate thông tin xác thực và sự kiện sử dụng sau mỗi lần diễn tập hoặc sự cố.
- Ngoại lệ MFA hoặc điều kiện truy cập phải **có lý do, phê duyệt, hạn dùng và báo cáo**.

Không có một hướng dẫn cứng rằng **mọi** tài khoản khẩn cấp phải bỏ MFA; quyết định phụ thuộc kiến trúc, cách quản trị khóa và khả năng truy cập khi IdP hoặc phương thức xác thực chính bị lỗi. Điều quan trọng là **tránh phụ thuộc vòng lặp** và không mở một đường tắt không được kiểm soát.

## 26. Các chỉ số để biết MFA, IAM, SSO và JML có thực sự hiệu quả

Chỉ số có ích phải đo **rủi ro còn lại**, không chỉ đo số lần người dùng bấm xác nhận MFA.

| Chỉ số | Cách hiểu | Rủi ro khi chỉ nhìn con số |
|---|---|---|
| **Tỷ lệ người dùng có MFA hợp lệ** | Số tài khoản đủ điều kiện có factor theo chính sách / tổng tài khoản đủ điều kiện | Không đo tài khoản bị bỏ qua, đường login local hoặc factor yếu |
| **Tỷ lệ đường truy cập được bảo vệ** | Số con đường đăng nhập quan trọng có bảo vệ / tất cả con đường đã kiểm kê | Nếu không kiểm kê API/legacy login thì mẫu số sai |
| **Tỷ lệ phương thức chống phishing** | Số người dùng/tài khoản trong phạm vi sử dụng phương thức yêu cầu / tổng trong phạm vi | Không chứng minh mọi lần đăng nhập đều dùng phương thức đó |
| **MFA enrollment completion** | Người dùng mới hoàn tất bootstrap an toàn trong thời hạn mục tiêu | Không chứng minh người đăng ký là đúng người |
| **MFA reset rate & suspicious resets** | Số yêu cầu thay/khôi phục, tỷ lệ bị từ chối và sự kiện bất thường | Không tự kết luận mọi reset cao là gian lận |
| **Leaver deprovision latency** | Thời gian từ sự kiện có hiệu lực đến chặn truy cập ở các hệ thống | Thời điểm IdP disabled không đo RP sessions |
| **Mover excess entitlement** | Quyền không còn cần sau chuyển vai trò | Khó đo nếu chưa có owner và chuẩn quyền |
| **Orphaned accounts** | Tài khoản ứng dụng không còn liên kết với danh tính có owner | Cần tránh tính sai account dịch vụ hợp lệ |
| **Privileged session assurance** | Lần truy cập cao quyền đạt phương thức và độ mới theo policy | Chỉ có MFA enrollment chưa đủ |
| **Recovery exception aging** | Thời gian tồn tại các quyền bypass/tạm | Bypass kéo dài có thể phá hỏng kiểm soát |

### Cách thiết kế dashboard có ý nghĩa

- Tách **người dùng nội bộ, khách/đối tác, tài khoản đặc quyền và non-human identities**.
- Ghi mẫu số cho từng chỉ số và thay đổi phạm vi theo thời gian.
- Xem cả **ứng dụng chưa tích hợp SSO/SCIM**; không loại khỏi dashboard vì khó đo.
- Ghi độ trễ kết thúc phiên/token khi thu hồi tài khoản.
- Phân biệt **MFA được đăng ký** và **MFA thực sự được thực thi** ở sự kiện.
- Bảo vệ audit logs: chỉ ghi thông tin cần thiết, thời gian, mã sự kiện, đối tượng, ứng dụng, kết quả và nguyên nhân; **không lưu OTP, khóa riêng, recovery code hoặc biometric raw data**.

Các ngưỡng SLA trong bảng điều khiển phải được tổ chức xác định theo mức rủi ro. Không dùng một con số phổ quát làm chuẩn cho mọi ngành.

## 27. Cách đánh giá một thiết kế IAM + SSO + MFA trước triển khai

### Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Người dùng muốn truy cập tài nguyên"] --> B{"Tài khoản còn đủ điều kiện?"}
    B -- Không --> X["Từ chối + audit"]
    B -- Có --> C{"Có quyền cho tài nguyên/hành động?"}
    C -- Không --> X
    C -- Có --> D{"Đường truy cập có qua policy thống nhất?"}
    D -- Không --> E["Chặn hoặc bảo vệ đường bypass tương đương"]
    D -- Có --> F{"Assurance MFA và phiên đủ mới?"}
    F -- Không --> G["Yêu cầu MFA/step-up theo chính sách"]
    G --> H{"Đạt?"}
    H -- Không --> X
    H -- Có --> I["Thiết lập/tiếp tục phiên RP hợp lệ"]
    F -- Có --> I
    I --> J["Giám sát quyền, phiên, sự kiện JML"]
    J --> K{"Có thay đổi quyền/trạng thái/sự cố?"}
    K -- Có --> L["Thu hồi/quyết định lại quyền, factor, phiên/token"]
    K -- Không --> M["Tiếp tục theo thời hạn/điều kiện cho phép"]
~~~

Sơ đồ là **mô hình chính sách**, không phải thứ tự kỹ thuật bắt buộc ở mọi hệ thống. Một số quyết định quyền được kiểm tra sau khi RP xác thực assertion; một số điều kiện được thực thi trực tiếp tại IdP, gateway hoặc authorization server. Miễn mỗi quyết định có **nguồn dữ liệu, nơi chịu trách nhiệm và kiểm chứng hiệu lực**.

### Bảng kiểm trước khi phê duyệt

| Câu hỏi kiểm tra | Bằng chứng mong muốn |
|---|---|
| Có danh sách mọi loại danh tính và ứng dụng? | Inventory identity/application có owner |
| Có nguồn sự thật cho sự kiện JML? | Kênh HR/hợp đồng, thời điểm hiệu lực và trách nhiệm |
| Mọi đường truy cập con người có MFA theo policy? | Tài liệu đường login, test local/legacy/guest paths |
| Có phương thức chống phishing cho nhóm rủi ro cao? | Chính sách, bằng chứng thực thi và ngoại lệ |
| IdP và RP có kiểm tra sự tin cậy đúng? | Giao thức và xác minh issuer, audience, signature, session |
| Quyền ứng dụng có owner và review? | Bằng chứng phê duyệt nhóm/role, access reviews |
| Provisioning/deprovisioning hoạt động? | Thử tạo, đổi và khóa account trên RP |
| Session/token bị xử lý khi leaver/compromise? | Test thu hồi phiên cũ và API token theo khả năng |
| Đăng ký/thay/reset MFA được bảo vệ? | Runbook, log, thông báo và phân quyền helpdesk |
| Break-glass có kiểm soát và diễn tập? | Owner, điều kiện sử dụng, cảnh báo, bằng chứng thử |
| Dữ liệu log được bảo vệ? | Không lưu OTP/secret/biometric, retention và RBAC |
| Có kịch bản IdP outage? | Phân tích phụ thuộc, phục hồi và vận hành tối thiểu |

## 28. Lộ trình triển khai theo từng giai đoạn

Nếu tổ chức có nhiều ứng dụng cũ, hiếm khi có thể chuyển mọi thứ sang IAM–SSO–MFA tập trung trong một ngày. Lộ trình điển hình:

### Giai đoạn 1 — Khảo sát và phân loại

Lập danh sách danh tính, ứng dụng, chủ sở hữu, loại đăng nhập, loại tài khoản (người/khách/máy), quyền cao và dữ liệu nhạy cảm. Đánh dấu **đường bypass MFA/SSO**, session/token riêng và cách thu hồi tài khoản.

### Giai đoạn 2 — Thiết kế danh tính và vai trò

Chọn nguồn dữ liệu có thẩm quyền cho Joiner/Mover/Leaver, nguyên tắc định danh ổn định, chính sách cấp quyền tối thiểu và người phê duyệt. Đừng triển khai công nghệ trước khi biết ai quyết định quyền.

### Giai đoạn 3 — Chuẩn hóa xác thực và recovery

Chọn phương thức MFA phù hợp từng nhóm, ưu tiên chống phishing cho quyền cao; thiết kế enrollment, recovery, factor replacement và ngoại lệ. Thử quy trình hỗ trợ bằng trường hợp giả mạo danh tính ở mức diễn tập an toàn.

### Giai đoạn 4 — Tích hợp SSO và provisioning

Kết nối ứng dụng theo giao thức phù hợp; xác minh token/assertion, account linking, role mapping, SCIM hoặc quy trình deprovision. Test cả **đăng nhập mới, chuyển vai trò và nghỉ việc**.

### Giai đoạn 5 — Phủ kín phiên và đường phụ

Đánh giá local login, API keys, legacy protocols, guest invitations, remembered devices, logout và session revocation. Chặn đường không đáp ứng policy hoặc thiết kế kiểm soát tương đương có thời hạn.

### Giai đoạn 6 — Giám sát và cải tiến

Theo dõi tỷ lệ thực thi MFA, tỷ lệ dùng phương thức chống phishing, độ trễ deprovision, orphaned accounts, các sự kiện recovery đáng ngờ và quyền tích lũy sau chuyển vai trò. Mỗi kỳ review nên có hành động khắc phục cụ thể, không chỉ báo cáo số lượng.

## 29. Tình huống luyện tập

### Bài 1 — SSO có nhưng MFA chưa có

Một công ty có 12 ứng dụng dùng chung IdP. Nhân viên chỉ dùng mật khẩu, đăng nhập một lần rồi mở được cả 12 ứng dụng.

**Yêu cầu:** Chỉ ra đâu là SSO, đâu là IAM, MFA có hay chưa và rủi ro nào phát sinh khi tài khoản IdP bị chiếm. Đề xuất hướng cải thiện mà không cần bỏ SSO.

### Bài 2 — MFA đúng nhưng quyền sai

Nhân viên đã đăng nhập bằng khóa bảo mật và được ứng dụng SSO cho phép tạo phiên. Tuy nhiên, người này chưa được phê duyệt vai trò phê duyệt chi phí.

**Yêu cầu:** Ứng dụng phải cho phép hành động duyệt chi phí không? Vì sao việc hoàn thành MFA không thay thế authorization?

### Bài 3 — Nghỉ việc và phiên còn hiệu lực

Một người đã nghỉ việc nhưng cửa sổ ứng dụng mở từ sáng vẫn dùng được trong một khoảng thời gian sau khi IdP bị khóa.

**Yêu cầu:** Liệt kê tối thiểu bốn loại đối tượng cần kiểm tra ngoài trạng thái IdP, đề xuất cách đo thời gian thu hồi truy cập và cách chứng minh việc thu hồi đã hiệu lực.

### Bài 4 — Đổi điện thoại MFA

Một người yêu cầu helpdesk gỡ authenticator cũ và thêm điện thoại mới, nhưng không còn giữ thiết bị cũ.

**Yêu cầu:** Thiết kế bước xác minh danh tính, phê duyệt, thông báo, thời hạn truy cập tạm và ghi nhận audit. Vì sao câu hỏi bí mật đơn giản không đủ?

### Bài 5 — Chuyển phòng ban

Một nhân viên chuyển từ nhân sự sang kỹ thuật, được cấp thêm nhóm kỹ thuật nhưng vẫn còn quyền xem hồ sơ nhân sự.

**Yêu cầu:** Chỉ rõ lớp nào thất bại; viết checklist Mover để thu hồi quyền cũ, cập nhật session và review hiệu lực.

### Bài 6 — Tài khoản đối tác

Một đối tác đăng nhập thông qua IdP của chính đối tác, đã có MFA nhưng sắp hết hợp đồng với công ty bạn.

**Yêu cầu:** Ai chịu trách nhiệm xác định quyền còn hiệu lực? Vì sao không thể chỉ phụ thuộc vào việc đối tác tự khóa tài khoản? Cần giới hạn ngày hết hạn và audit thế nào?

### Bài 7 — Chính sách step-up

Người dùng đăng nhập SSO vào buổi sáng. Cuối ngày họ yêu cầu đổi tài khoản ngân hàng nhận thanh toán.

**Yêu cầu:** Thiết kế quyết định cần xác thực lại hay không. Phân biệt session vẫn còn hiệu lực với bằng chứng MFA đủ mới/đủ mạnh cho hành động nhạy cảm.

### Bài 8 — Đường bypass legacy

Mọi người dùng đã đăng ký MFA tại IdP nhưng một ứng dụng vẫn cho phép đăng nhập qua tài khoản local với mật khẩu.

**Yêu cầu:** Tỷ lệ “100% người dùng có MFA” có chứng minh an toàn không? Hãy đề xuất cách kiểm kê, ưu tiên chặn và đo độ phủ thực thi.

### Bài 9 — Non-human identity

Một tác vụ tự động cần truy cập API nhiều lần trong ngày, không có người tương tác.

**Yêu cầu:** Vì sao thiết kế “bỏ MFA, dùng chung tài khoản admin với mật khẩu lâu dài” là lựa chọn kém? Đề xuất các lớp kiểm soát cho workload identity, quyền và vòng đời credential.

### Bài 10 — Sự cố IdP ngừng hoạt động

IdP không khả dụng trong thời gian ngắn nhưng tổ chức cần duy trì quyền xử lý sự cố ở hạ tầng trọng yếu.

**Yêu cầu:** Thiết kế khái niệm tài khoản/đường khẩn cấp có kiểm soát, phân công chủ sở hữu, cảnh báo, giới hạn sử dụng và diễn tập. Phân tích vì sao một “bypass MFA cho mọi nhân viên” là không thể chấp nhận.

## 30. Câu hỏi tự kiểm tra

1. MFA, SSO và IAM lần lượt trả lời ba câu hỏi gì?
2. Một người dùng SSO chỉ với mật khẩu có được bảo vệ MFA chưa?
3. Mật khẩu + PIN có được coi là hai yếu tố độc lập không?
4. Vì sao vị trí địa lý không tự trở thành yếu tố xác thực?
5. Sự khác nhau giữa authentication và authorization là gì?
6. IdP khác với RP/SP ở đâu?
7. SSO và SCIM giải quyết hai luồng khác nhau như thế nào?
8. Vì sao JIT provisioning không đảm bảo tài khoản sẽ được thu hồi khi leaver?
9. Vòng đời Joiner – Mover – Leaver liên quan đến những đối tượng nào ngoài tài khoản?
10. Vì sao email không phải lúc nào cũng là khóa định danh tốt để liên kết người dùng?
11. MFA enrollment và MFA recovery có liên quan gì đến việc chứng minh danh tính?
12. Vì sao một phiên ứng dụng có thể còn hoạt động sau khi IdP khóa tài khoản?
13. Khi một người đổi vai trò, yếu tố MFA đã đăng ký có tự thu hồi quyền cũ không?
14. Step-up authentication có ý nghĩa gì ở giao dịch rủi ro cao?
15. Vì sao `auth_time` và `acr` không nên được hiểu mà bỏ qua trust configuration?
16. Một passkey lúc nào cũng mặc nhiên có cùng mức bảo đảm MFA không?
17. Vì sao API key của người đã nghỉ việc phải được xem trong quy trình Leaver?
18. Tỷ lệ đăng ký MFA và tỷ lệ thực sự thực thi MFA khác nhau như thế nào?
19. Nhóm quản trị đặc quyền nên ưu tiên loại phương thức xác thực nào?
20. Tài khoản khẩn cấp cần có những kiểm soát nào?
21. MFA có ngăn hoàn toàn tình huống cookie phiên bị đánh cắp không?
22. Vì sao kiểm thử cả đường đăng nhập local quan trọng dù hệ thống có SSO?

**Gợi ý trả lời:** (1) bảo đảm xác thực, liên kết đăng nhập, quản lý danh tính/quyền; (2) chưa; (3) không; (4) là tín hiệu ngữ cảnh; (5) xác minh người dùng so với quyết định họ được làm gì; (6) IdP xác thực và phát hành thông tin liên kết, RP tiêu thụ và tạo phiên; (7) liên kết xác thực so với cấp phát/thu hồi tài khoản; (8) tạo khi đăng nhập không có nghĩa xóa khi nghỉ; (9) quyền, authenticator, phiên/token; (10) có thể thay đổi/tái sử dụng; (11) chống gắn factor cho người giả mạo; (12) RP có session riêng; (13) không; (14) nâng mức/độ mới của xác thực trước hành động nhạy cảm; (15) claims phải được xác minh và có ý nghĩa thống nhất; (16) không; (17) có thể bypass phiên SSO; (18) đăng ký không chứng minh phương thức được áp dụng mọi nơi; (19) phương thức chống phishing phù hợp; (20) ít tài khoản, owner, giám sát, diễn tập; (21) không; (22) tránh bypass.

## 31. Những hiểu lầm cần nhớ để không mắc lại

| Nhận định | Đúng hay sai? | Giải thích ngắn |
|---|---|---|
| “Đã có SSO nghĩa là mọi ứng dụng đều có MFA.” | **Sai** | SSO có thể dùng xác thực đơn yếu tố hoặc có đường phụ không đi qua IdP |
| “MFA tốt thì người dùng được phép làm mọi việc sau đăng nhập.” | **Sai** | Authorization là quyết định riêng dựa trên quyền và ngữ cảnh |
| “Mọi người đã đăng ký MFA, tức mọi luồng truy cập đều thực thi MFA.” | **Sai** | Cần kiểm tra từng login path và session |
| “Mật khẩu và PIN là hai yếu tố.” | **Sai** | Cùng nhóm kiến thức |
| “Khóa người dùng ở IdP là mọi token và phiên ứng dụng lập tức chết.” | **Sai trong nhiều triển khai** | Session/token ở RP có thể hoạt động riêng |
| “SCIM là chuẩn đăng nhập SSO.” | **Sai** | SCIM tập trung quản lý tài nguyên danh tính |
| “Gắn lại factor sau khi mất điện thoại chỉ là tác vụ hỗ trợ vô hại.” | **Sai** | Đó là luồng có thể bị lạm dụng để chiếm tài khoản |
| “Người dùng đổi vai trò thì chỉ việc cấp thêm nhóm mới.” | **Sai** | Phải thu hồi quyền cũ không còn cần |
| “Phương thức chống phishing cũng tự ngăn mọi loại cướp phiên.” | **Sai** | Bảo vệ xác thực không đồng nghĩa bảo vệ mọi session token |
| “Vòng đời tài khoản chỉ là tạo user và xóa user.” | **Sai** | Bao gồm quyền, factor, phiên, token, dữ liệu và audit |
| “IdP là toàn bộ IAM.” | **Không nhất thiết** | IAM còn governance, provisioning, authorization và lifecycle |
| “Bảo vệ tài khoản máy giống tài khoản người dùng bằng push MFA.” | **Không phù hợp phổ quát** | Workload cần identity, credential và vòng đời phi tương tác riêng |

## 32. Kết luận

MFA, IAM, SSO và vòng đời tài khoản có mối quan hệ **bổ trợ**, không phải bốn cách gọi khác nhau cho cùng một chức năng:

- **IAM** quản lý danh tính, quyền và trách nhiệm ra quyết định truy cập.
- **MFA** củng cố bằng chứng xác thực, giảm nguy cơ chiếm tài khoản bằng một loại thông tin đơn lẻ.
- **SSO** cho phép ứng dụng dựa trên kết quả xác thực từ IdP để thiết lập trải nghiệm đăng nhập liên kết.
- **Vòng đời tài khoản** đảm bảo danh tính, quyền, yếu tố MFA và phiên/token được tạo, điều chỉnh, thu hồi đúng thời điểm.

Hệ thống an toàn không chỉ đạt trạng thái “đăng nhập thành công”. Nó phải chứng minh rằng **đúng người**, **đã xác thực đủ mạnh**, **được cấp đúng quyền**, **trong đúng thời gian**, và **quyền đó được thu hồi kịp thời khi điều kiện thay đổi**.

Trong thực hành bảo mật chung, hãy thiết kế theo **đường đi hoàn chỉnh của một danh tính**: từ lúc được xác minh và cấp quyền, qua mỗi lần đăng nhập và đổi vai trò, đến khi authenticator, quyền, token và phiên truy cập được thu hồi. Đây chính là cách MFA phát huy hiệu quả khi được đặt đúng vị trí trong IAM, SSO và quản trị vòng đời.

## Tài liệu tham khảo chính thức

- [NIST SP 800-63-4 — Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63.html): tổng thể bảo đảm danh tính số, phân biệt IAL, AAL, FAL và cách lựa chọn theo rủi ro.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yếu tố xác thực, mức bảo đảm, liên kết/thu hồi authenticator, chống phishing và quản lý phiên.
- [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): quan hệ IdP–RP, thiết lập phiên dựa trên assertion, bảo đảm liên kết và ranh giới trách nhiệm.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn phương thức, rủi ro MFA, thay/reset yếu tố, phục hồi và các đường bypass.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, giám sát, thông báo lỗi và bảo vệ quy trình đăng nhập.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): cách tạo phiên đăng nhập liên kết; `auth_time`, `acr`, `amr`, `max_age` và các quy tắc xác minh.
- [IETF RFC 7643 — SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643): mô hình tài nguyên Users/Groups và thuộc tính dùng cho provisioning.
- [IETF RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644): trao đổi, cập nhật, vô hiệu hóa tài nguyên danh tính theo giao thức.
- [Microsoft Learn — What are lifecycle workflows?](https://learn.microsoft.com/en-us/entra/id-governance/what-are-lifecycle-workflows): minh họa mô hình Joiner–Mover–Leaver trong quản trị danh tính.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): tổng quan về passkey và xác thực mật mã chống phishing.
