# Đăng ký thêm phương tiện từ phiên đã đạt mức xác thực phù hợp

## 1. Bài toán: đang đăng nhập có đủ để thêm MFA mới?

Một người dùng đã đăng nhập ứng dụng ngân hàng từ sáng hôm qua. Hôm nay, người đó mở mục **Bảo mật → Thêm khóa bảo mật**. Nếu ứng dụng cho đăng ký khóa mới chỉ vì trình duyệt còn cookie phiên hợp lệ, kẻ tấn công đánh cắp cookie có thể tự thêm **authenticator của mình**, rồi chiếm tài khoản lâu dài. Ngược lại, nếu bắt người dùng nhập OTP mỗi khi mở trang cài đặt, hệ thống gây phiền mà chưa chắc giải quyết được rủi ro tại thời điểm **thêm phương tiện**.

Bài này thuộc chương **Đăng ký và vòng đời yếu tố** của lĩnh vực **xác thực đa yếu tố (MFA)**. Nội dung áp dụng cho bảo mật nói chung — tài khoản người dùng, dịch vụ trực tuyến, doanh nghiệp, tài chính và quản trị — không phụ thuộc ngôn ngữ lập trình.

Mục tiêu là thiết kế một quy trình **đăng ký bổ sung phương tiện xác thực** (*bind/enroll additional authenticator*) từ một phiên đã được xác thực, sao cho:

1. Phiên hiện tại thực sự thuộc tài khoản cần thay đổi và có **mức bảo đảm, độ mới** phù hợp với hành động nhạy cảm.
2. Việc thêm phương tiện yêu cầu **xác minh lại hoặc nâng mức xác thực (step-up)** nếu phiên chưa đáp ứng điều kiện.
3. Phương tiện mới phải **chứng minh người dùng kiểm soát được nó** trước khi được kích hoạt.
4. Không có đường tắt qua phiên bị chiếm, trình duyệt giả mạo yêu cầu, liên kết email yếu hoặc quy trình hỗ trợ thiếu kiểm soát.
5. Thay đổi được ghi nhận, thông báo, kiểm toán và có cách thu hồi an toàn.

**Phạm vi:** Bài tập trung vào **thêm phương tiện khi người dùng còn truy cập được một authenticator hợp lệ**. Nếu mất tất cả các phương tiện, đó là **khôi phục tài khoản**, phải có quy trình riêng; không thể giả vờ rằng phiên cũ, email liên hệ hay tên đăng nhập tự động thay thế bằng chứng xác thực.

## 2. Phân biệt phiên đăng nhập, mức xác thực và phương tiện mới

| Đối tượng | Chức năng | Vì sao chưa đủ nếu đứng một mình? |
|---|---|---|
| **Tài khoản/danh tính** | Chỉ ra người mà phương tiện sẽ được gắn vào | Username hoặc email không tự chứng minh quyền kiểm soát |
| **Authenticator hiện có** | Phương tiện được đăng ký trước, như passkey, khóa bảo mật, TOTP | Phải thực sự được kiểm tra theo chính sách khi cần |
| **Phiên đăng nhập (session)** | Cho phép tiếp tục sử dụng ứng dụng sau xác thực | Cookie có thể cũ, bị đánh cắp, hoặc phiên từng được xác thực ở mức thấp |
| **Mức bảo đảm xác thực** | Mức tin cậy vào cách xác thực đã thực hiện, theo chính sách/chuẩn | “Đã đăng nhập” không nói phiên có MFA hay chống phishing không |
| **Thời điểm xác thực gần nhất** | Cho biết mức độ *freshness* của bằng chứng | Một phiên kéo dài nhiều ngày không chứng minh người dùng vừa hiện diện |
| **Phương tiện mới** | Authenticator chuẩn bị thêm, ví dụ khóa FIDO2 hay TOTP app | Hiển thị QR/chọn thiết bị chưa chứng minh bên đăng ký có quyền sử dụng nó |
| **Bản ghi ràng buộc (binding record)** | Gắn authenticator mới với đúng tài khoản và trạng thái | Nếu kích hoạt trước khi chứng minh quyền kiểm soát, có thể dẫn tới account takeover |

**Phiên được xác thực ở mức phù hợp** không có nghĩa đơn giản là “cookie chưa hết hạn”. Hệ thống phải xác định **ai đã xác thực, bằng phương thức nào, khi nào, trong ngữ cảnh nào và liệu các bằng chứng đó đủ mạnh cho thao tác thêm phương tiện hay không**.

Ví dụ: phiên người dùng được tạo bằng mật khẩu đơn lẻ có thể đủ xem nội dung ít nhạy cảm nhưng **không đủ để thêm passkey dùng làm phương tiện đăng nhập sau này**. Một phiên được tạo bằng khóa chống phishing với xác minh người dùng cục bộ có thể có độ bảo đảm cao hơn, nhưng nếu đã quá lâu hoặc vừa có dấu hiệu bị chiếm, chính sách vẫn có thể yêu cầu xác thực lại.

### 2.1. Các từ dễ bị nhầm

- **Authentication:** kiểm tra người dùng kiểm soát authenticator đang liên kết với tài khoản.
- **Reauthentication:** kiểm tra lại danh tính trong phiên hiện có để xác nhận quyền thực hiện hành động nhạy cảm.
- **Step-up authentication:** nâng mức bảo đảm bằng phương thức mạnh hơn khi phiên ban đầu chưa đạt yêu cầu.
- **Enrollment/binding:** thêm một authenticator vào tài khoản sau khi chứng minh quyền đăng ký và quyền kiểm soát phương tiện mới.
- **Recovery:** khôi phục quyền truy cập khi không còn khả năng sử dụng phương tiện hiện có; là đường xử lý khác, có rủi ro riêng.

Không dùng từ “xác minh email” hay “xác minh số điện thoại” để mặc nhiên thay thế mọi yêu cầu của reauthentication. Những thao tác đó có thể xác nhận khả năng nhận thông điệp, nhưng **không tự chứng minh** người đó đạt mức xác thực cần thiết để cấp một authenticator mới.

## 3. Thế nào là “phiên đã đạt mức xác thực phù hợp”?

Đây là **quyết định dựa trên chính sách và rủi ro**, không phải một cờ bật/tắt chung cho mọi tài khoản. Trước khi cho thêm phương tiện, dịch vụ cần kiểm tra tối thiểu bốn khía cạnh.

### 3.1. Phiên thật sự gắn với đúng tài khoản

Phiên phải được cấp bởi hệ thống xác thực đáng tin, chưa hết hạn/chưa bị thu hồi và gắn với **đúng account ID nội bộ**. Không tin tài khoản đích lấy từ form do trình duyệt gửi lên để đăng ký phương tiện cho một người khác.

Nếu ứng dụng sử dụng SSO, nó có thể dựa vào kết quả xác thực từ nhà cung cấp danh tính (IdP) đã được tin cậy, nhưng phải kiểm tra đúng issuer, audience, subject, session và các thuộc tính xác thực được giao thức hỗ trợ. Một ID token có chữ ký hợp lệ nhưng dành cho **ứng dụng khác** hoặc phiên không phù hợp không được tự động coi là đủ.

### 3.2. Phương thức đã dùng đủ mạnh

Ví dụ, với thao tác thêm khóa cho tài khoản đặc quyền, tổ chức có thể yêu cầu **MFA chống phishing**, thay vì chỉ mật khẩu hay một mã có thể bị chuyển tiếp. Những chính sách khác có thể cho phép một authenticator đã đạt mức bảo đảm cần thiết với yếu tố bổ sung thích hợp.

Nếu ứng dụng lưu thông tin bối cảnh xác thực như phương thức đã sử dụng và mức bảo đảm, phải lấy từ **nguồn tin cậy phía xác thực**, không tin một cờ `mfa=true` do client tự điền. Các thuộc tính `amr`/`acr` trong liên kết định danh chỉ hữu ích khi nhà cung cấp và bên nhận đã có **thỏa thuận ngữ nghĩa, tin cậy và cách kiểm tra phù hợp**.

### 3.3. Xác thực đủ gần thời điểm thay đổi

Một phiên đang hoạt động được tạo từ nhiều ngày trước có thể không đáp ứng yêu cầu thêm authenticator, dù tài khoản chưa đăng xuất. Chính sách nên kiểm tra **thời điểm xác thực thực tế**, độ nhạy của thao tác và tín hiệu bất thường. Khi không đáp ứng, yêu cầu người dùng **reauthenticate/step-up** bằng phương thức được phê duyệt.

Đừng nhầm việc người dùng vừa tải trang hoặc refresh token với **vừa xác thực lại**. Thời gian tạo session token mới không nhất thiết là thời gian người dùng trình yếu tố mới.

### 3.4. Không có tín hiệu rủi ro cần xử lý thêm

Thiết bị mới, IP/địa điểm khác thường, phiên bị nghi đánh cắp, thay đổi recovery gần đây hoặc nhiều lần đăng ký thất bại có thể đòi hỏi bảo vệ bổ sung: xác thực lại, tạm giữ yêu cầu, cảnh báo hoặc chuyển sang hỗ trợ có kiểm tra. IP hay vị trí **là tín hiệu rủi ro, không phải yếu tố MFA mới**.

| Ngữ cảnh minh họa | Quyết định phù hợp hơn |
|---|---|
| Vừa đăng nhập bằng phương thức đã đạt chính sách và không có dấu hiệu bất thường | Có thể tiếp tục quy trình binding trong **khoảng thời gian chính sách cho phép** |
| Phiên hợp lệ nhưng chỉ đăng nhập bằng password | Yêu cầu **step-up** trước khi cho thêm phương tiện được dùng đăng nhập |
| Phiên SSO còn hiệu lực nhưng đã xác thực từ lâu | Yêu cầu xác thực lại tại IdP và kiểm tra **độ mới thực tế** của kết quả |
| Cookie bị nghi chiếm hoặc tài khoản đang bị điều tra | Chặn/thách thức phiên, thu hồi khi thích hợp; không cho thêm phương tiện |
| Người dùng mất toàn bộ authenticator hiện có | Chuyển sang **recovery** được kiểm soát, không hạ ngưỡng ngầm |

**Không ấn định một số phút “đúng cho mọi tổ chức”.** Cửa sổ reauthentication và mức xác thực tối thiểu phải dựa vào loại tài khoản, chính sách, tiêu chuẩn được áp dụng và mức tác động khi phương tiện mới bị lợi dụng.

## 4. Mô hình đe dọa tại thời điểm đăng ký

Thêm phương tiện là một **thao tác thay đổi gốc tin cậy (trust-anchor change)**: từ lúc kích hoạt, authenticator mới có thể được dùng để đăng nhập mà không cần phương tiện cũ. Vì thế rủi ro không chỉ là một lần truy cập trái phép, mà có thể là **quyền truy cập dai dẳng**.

| Kịch bản | Kẻ tấn công có gì? | Nguy cơ nếu binding yếu | Kiểm soát chính |
|---|---|---|---|
| Chiếm cookie phiên | Token phiên nhưng không có authenticator cũ | Thêm khóa của kẻ tấn công | Reauthentication gần thời điểm thêm, kiểm tra phiên/rủi ro |
| Lộ mật khẩu | Một yếu tố kiến thức | Vượt luồng enrollment chỉ yêu cầu nhập password | MFA/step-up đủ mạnh và độc lập |
| CSRF từ trang độc hại | Khả năng khiến trình duyệt gửi request trong phiên | Khởi tạo/hoàn tất thay đổi không có chủ ý | CSRF protection, origin checks, xác nhận hành động |
| QR TOTP bị lộ | Bản sao seed đăng ký | Kẻ khác tạo OTP giống app của người dùng | Bảo vệ seed, pending state ngắn hạn, xác minh/chặn khi nghi lộ |
| Support/recovery bị lạm dụng | Quyền thao tác giúp người dùng | Gỡ phương tiện cũ, thêm phương tiện giả | Quy trình xác minh rủi ro, audit, phân quyền và dual control khi cần |
| Malware hoặc trình duyệt bị chiếm | Kiểm soát phiên/thiết bị | Thao tác đăng ký dưới danh tính người thật | Bảo vệ endpoint, reauth, thông báo, phát hiện bất thường |
| Race condition giữa nhiều request | Hai yêu cầu thêm/thay đang diễn ra | Kích hoạt sai credential hoặc bỏ qua kiểm tra | Challenge/token gắn giao dịch, xử lý trạng thái nguyên tử |

**Không có một biện pháp đơn lẻ giải quyết mọi dòng trong bảng.** Đặc biệt, reauthentication giúp chống chiếm phiên ở nhiều trường hợp nhưng **không chứng minh thiết bị không có mã độc**. Phải kết hợp an toàn giao thức, thiết kế phiên, kiểm soát quyền và phản ứng khi xảy ra sự cố.

## 5. Luồng chuẩn: xác thực đủ mức → tạo pending → xác minh → kích hoạt

```mermaid
flowchart TD
    A[Người dùng yêu cầu thêm authenticator] --> B[Kiểm tra tài khoản và phiên]
    B --> C{Mức bảo đảm và độ mới phù hợp?}
    C -- Không --> D[Reauthentication / step-up theo chính sách]
    D --> E{Bằng chứng hợp lệ?}
    E -- Không --> X[Từ chối và ghi sự kiện]
    E -- Có --> F[Tạo yêu cầu đăng ký pending]
    C -- Có --> F
    F --> G[Khởi tạo challenge hoặc seed mới]
    G --> H[Phương tiện mới chứng minh quyền kiểm soát]
    H --> I{Kiểm tra đầy đủ, chưa hết hạn?}
    I -- Không --> Y[Giữ pending hoặc hủy theo chính sách]
    I -- Có --> J[Ràng buộc credential với đúng tài khoản]
    J --> K[Kích hoạt nguyên tử + audit]
    K --> L[Thông báo và cho phép quản lý/thu hồi]
```

### Nguyên tắc thiết kế

1. **Thứ tự bắt buộc:** chỉ bắt đầu binding sau khi đã đánh giá phiên và hoàn thành yêu cầu xác thực lại nếu cần. Không kích hoạt từ việc người dùng chỉ nhìn thấy QR hoặc chạm nút mở trang.
2. **Pending trước active:** trạng thái chờ có thời hạn, chỉ sử dụng cho **một loại phương tiện và một yêu cầu**; nếu timeout/hủy thì không âm thầm kích hoạt về sau.
3. **Chứng minh phương tiện mới:** WebAuthn phải xác minh kết quả registration; TOTP cần nhập **mã đầu tiên** từ seed mới để xác nhận người dùng đã cấu hình authenticator.
4. **Binding đúng danh tính:** sử dụng account ID từ phiên đã xác minh và bản ghi giao dịch phía server, không lấy tùy ý từ input của client.
5. **Chống phát lại và tranh chấp:** challenge/token một lần, hết hạn, được tiêu thụ nguyên tử; kết quả thành công không cho phép đăng ký credential khác ngoài yêu cầu đó.
6. **Hiển thị và giám sát:** đặt nhãn dễ hiểu, ghi thời điểm/phương thức/thiết bị theo chính sách, thông báo khi phương tiện mới được kích hoạt.

Đây là mô hình cơ bản cho **đăng ký bổ sung**. Nếu phải **thay thế** một authenticator cũ, việc gỡ phương tiện cũ cần quy tắc riêng: kiểm tra rằng phương tiện mới đã hoạt động, giữ đường phục hồi hợp lệ, và xử lý trường hợp khẩn cấp khi thiết bị cũ bị đánh cắp.

## 6. Ví dụ A: thêm khóa bảo mật hoặc passkey FIDO2/WebAuthn

**Tình huống:** Lan đã đăng nhập cổng làm việc bằng một khóa bảo mật được phê duyệt. Lan muốn thêm khóa dự phòng để có thể tiếp tục làm việc nếu khóa chính bị mất.

### Các bước cần được bảo đảm

1. Lan mở trang quản lý phương tiện ở **đúng cổng dịch vụ**, yêu cầu thêm khóa mới.
2. Dịch vụ kiểm tra phiên có xác thực phù hợp và **đủ mới**. Nếu không, yêu cầu Lan sử dụng **phương tiện hiện có** để xác thực lại.
3. Dịch vụ tạo một yêu cầu WebAuthn registration với **challenge mới**, RP ID và yêu cầu user verification (UV) phù hợp; giao dịch gắn với account ID và phiên/yêu cầu đã được phê duyệt.
4. Trình duyệt yêu cầu **khóa mới** tạo credential; Lan thực hiện chạm và PIN/sinh trắc nếu thiết bị và chính sách yêu cầu.
5. Verifier kiểm tra response: **challenge**, **origin**, **RP ID**, cấu trúc credential, dữ liệu authenticator và yêu cầu UV/UP theo chính sách; đánh giá **attestation** nếu chính sách yêu cầu.
6. Dịch vụ chỉ lưu/bật credential mới sau khi kiểm tra thành công; thông tin ràng buộc gồm **credential ID, public key và metadata cần thiết**. Không lưu private key của Lan. Nếu yêu cầu xác nhận khóa mới thực sự dùng được, dịch vụ có thể thực hiện **một lần xác thực thử bằng credential mới** trước khi kết thúc quy trình.
7. Lan nhận thông báo “đã thêm khóa mới”, kiểm tra danh sách phương tiện; dịch vụ có thể yêu cầu thử đăng nhập bằng khóa mới theo quy trình an toàn.

```mermaid
sequenceDiagram
    actor User as Lan
    participant Web as Trình duyệt
    participant IdP as Dịch vụ/IdP
    participant Key as Khóa mới
    User->>IdP: Yêu cầu thêm khóa
    IdP->>IdP: Kiểm tra mức xác thực + độ mới
    alt Cần xác thực lại
        IdP-->>User: Yêu cầu dùng authenticator hiện có
        User->>IdP: Hoàn thành reauthentication
    end
    IdP-->>Web: WebAuthn registration options + challenge
    Web->>Key: Yêu cầu tạo credential cho RP
    Key-->>User: UP/UV theo chính sách
    User-->>Key: Tương tác với khóa mới
    Key-->>Web: Registration response
    Web->>IdP: Trả bằng chứng đăng ký
    IdP->>IdP: Xác minh và lưu credential cho đúng account
    IdP-->>User: Thông báo kết quả + tên khóa
```

**Phân biệt hai bằng chứng:** Xác thực lại bằng **khóa cũ** chứng minh người dùng có quyền *thay đổi danh sách authenticator*. WebAuthn registration bằng **khóa mới** chứng minh *phương tiện mới được kiểm soát trong giao dịch*. Chỉ làm một trong hai có thể chưa đủ cho chính sách binding.

**Không phải mọi registration đều có chữ ký attestation cần xác minh:** WebAuthn cho phép những cách xử lý attestation khác nhau, gồm cả trường hợp không cung cấp attestation danh tính thiết bị. Verifier phải kiểm tra **đúng dữ liệu và quy tắc của loại phản hồi thực tế**, không bắt mọi authenticator xuất trình một chữ ký attestation mà giao thức/chính sách không yêu cầu. Khi mức bảo đảm đòi hỏi kiểm chứng riêng khả năng sử dụng private key vừa tạo, có thể yêu cầu **authentication assertion thử nghiệm** bằng credential mới.

### Những chi tiết hay bị bỏ qua

- **Chạm khóa mới** thường thể hiện *user presence*; khi policy đòi UV, verifier phải kiểm tra kết quả, không chỉ tin rằng thiết bị có cảm biến sinh trắc.
- **Attestation**, nếu được yêu cầu, giúp xem xét loại/nguồn authenticator; không thay cho bằng chứng người dùng có quyền thêm nó. Mức độ bắt buộc phụ thuộc chính sách và quyền riêng tư.
- Để chống dùng lại/chèn nhầm response, challenge phải gắn với yêu cầu còn hiệu lực. Không chấp nhận kết quả đăng ký của một tài khoản trong phiên của tài khoản khác.
- Nếu Lan đăng ký **passkey có thể đồng bộ**, cơ chế đồng bộ và khôi phục của nhà cung cấp là một phần mô hình rủi ro. Không tự suy ra mọi passkey đều được giữ trên một thiết bị duy nhất.

## 7. Ví dụ B: thêm ứng dụng sinh mã TOTP

**Tình huống:** Minh dùng khóa bảo mật để đăng nhập tài khoản cá nhân. Minh được phép đăng ký thêm ứng dụng TOTP như một phương án đăng nhập/dự phòng theo chính sách dịch vụ.

### Quy trình hợp lý

1. Kiểm tra phiên hiện tại và yêu cầu Minh xác thực lại nếu thiếu mức bảo đảm hoặc quá cũ.
2. Verifier sinh **seed TOTP ngẫu nhiên bằng CSPRNG** dành riêng cho yêu cầu, lưu ở trạng thái **pending** và không bật ngay.
3. Hiển thị QR/URI `otpauth://` qua phiên đăng ký được bảo vệ. QR thường **chứa seed bí mật**, nên không lưu vào log, email, ảnh chụp hay analytics.
4. Minh quét QR bằng authenticator dự định dùng và nhập **mã TOTP đầu tiên**.
5. Verifier kiểm tra mã theo seed pending, cấu hình thuật toán/số chữ số/chu kỳ và giới hạn thử. Chỉ sau khi thành công mới kích hoạt phương tiện.
6. Tạo thông báo và bản ghi audit; hủy seed pending hết hạn hoặc bị hủy. Nếu muốn thay authenticator cũ, thực hiện quy trình thu hồi **riêng**, không mặc nhiên thay seed đã có.

```text
Phiên đã xác thực đủ mức
  └─ yêu cầu thêm TOTP
       └─ tạo seed mới (pending)
            └─ QR đăng ký [chứa seed; giữ bí mật]
                 └─ người dùng quét bằng ứng dụng
                      └─ nhập OTP xác nhận đầu tiên
                           ├─ sai/hết hạn → chưa kích hoạt
                           └─ đúng         → active + audit + thông báo
```

**Lưu ý an toàn:** Một mã TOTP đúng chứng minh bên trả lời đang có **khả năng tạo mã từ seed vừa cấp**, chứ **không tự chứng minh người đó là chủ tài khoản**. Quyền thêm phương tiện phải được kiểm tra **trước** khi cấp và ràng buộc seed mới. TOTP cũng không tự chống phishing: mã có thể bị chuyển tiếp ngay trong lúc còn hiệu lực.

Nếu mã QR bị người lạ quan sát/sao chép trong quá trình đăng ký, nên **hủy seed đó và bắt đầu một yêu cầu mới** thay vì chỉ đổi tên ứng dụng hoặc chờ mã sáu số hết hạn.

## 8. Điểm kiểm soát phía dịch vụ: mọi quyết định nhạy cảm ở server

Mặc dù giao diện cần hướng dẫn rõ, **trình duyệt không phải nơi đưa ra quyết định cuối cùng** về quyền thêm authenticator.

| Điểm kiểm soát | Yêu cầu tối thiểu | Nếu bỏ qua |
|---|---|---|
| **Authorization** | Tài khoản đích lấy từ danh tính đã xác thực; chỉ chủ thể được phép mới thay phương tiện | Gắn credential vào account khác |
| **Authentication freshness** | Kiểm tra thời điểm/mức xác thực từ nguồn tin cậy; reauth khi cần | Cookie cũ/chiếm phiên có thể đủ để thêm phương tiện |
| **Transaction binding** | Mỗi pending request có ID nội bộ, account, loại phương tiện, trạng thái, hạn sử dụng | Response của yêu cầu khác có thể được dùng nhầm |
| **CSRF/origin protection** | Ngăn request thay đổi trạng thái do trang khác kích hoạt; kiểm tra ngữ cảnh và ý định người dùng | Giao dịch thêm phương tiện bị khởi tạo trái ý muốn |
| **Proof of possession / kiểm chứng phương tiện** | Kiểm tra WebAuthn registration đúng giao thức (và assertion thử nếu policy yêu cầu), hoặc OTP đầu tiên từ seed mới | Kích hoạt credential chưa được kiểm chứng |
| **Replay/concurrency control** | Challenge/token chỉ được dùng đúng mục đích, hết hạn và tiêu thụ một lần | Một kết quả có thể kích hoạt nhiều bản ghi hoặc vượt bước |
| **Rate limit/abuse** | Giới hạn thử mã, số yêu cầu pending, thêm/xóa liên tiếp và các lỗi | Brute force, spam, quấy rối hoặc lạm dụng API |
| **Audit/notification** | Ghi người/tài khoản, loại phương tiện, thời gian, ngữ cảnh và kết quả; thông báo không chứa secret | Khó phát hiện hoặc điều tra enrollment trái phép |

### 8.1. Ví dụ máy trạng thái (pseudo-policy, không phải mã triển khai)

```text
REQUESTED
  -> REQUIRE_AUTHENTICATION_LEVEL
  -> PENDING_PROOF
      -> (verify new authenticator successfully) -> ACTIVE
      -> (expire/cancel/too many failures)       -> INVALID

Không được:
  PENDING_PROOF -> ACTIVE chỉ vì API nhận "confirmed=true"
  INVALID -> ACTIVE bằng cách gửi lại một challenge đã dùng
  ACTIVE cho account khác với account của phiên/yêu cầu
```

Trạng thái chuyển từ pending sang active nên được xử lý **nguyên tử** trong kho dữ liệu đáng tin. Việc client hiển thị “Đã đăng ký” chỉ là kết quả của quyết định thành công phía server.

### 8.2. Bảo vệ thao tác từ các phiên đồng thời

Người dùng có thể đăng nhập trên nhiều thiết bị cùng lúc. Khi có hai yêu cầu đăng ký mở song song, dịch vụ phải ngăn **tráo response giữa hai tài khoản/giao dịch** và quản lý version/trạng thái bản ghi phù hợp. Có thể cho phép nhiều pending requests nếu bảo vệ chính xác từng yêu cầu, hoặc giới hạn một yêu cầu tại một thời điểm theo chính sách.

Không cần tự động đăng xuất mọi thiết bị mỗi khi một authenticator được thêm, nhưng với tài khoản nhạy cảm hoặc tín hiệu chiếm đoạt, có thể yêu cầu **reauthentication, thu hồi phiên hoặc hạn chế thay đổi tiếp theo**. Quy tắc này phải có chủ đích và được kiểm thử.

## 9. Thông báo, xác nhận và khả năng thu hồi sau khi đăng ký

**Thông báo thay đổi** không thay thế xác thực lại; nó là lớp giúp chủ tài khoản phát hiện việc thêm credential ngoài ý muốn.

Thông báo nên nêu **loại phương tiện, nhãn dễ nhận biết, thời điểm, ngữ cảnh/thiết bị ở mức phù hợp và đường báo cáo chính thức**. Tránh đính kèm seed TOTP, private key, recovery code hoặc đường link có thể tự gỡ bảo vệ chỉ bằng một cú nhấp.

Để giảm nguy cơ kẻ tấn công chỉ đổi email rồi giấu thông báo, có thể gửi thông báo tới **kênh liên hệ đã đăng ký trước thay đổi** và kênh mới theo chính sách. Tuy nhiên email/SMS chỉ là **kênh cảnh báo**; không nên coi việc mở thông báo là bằng chứng thay thế yêu cầu đăng ký.

### Người dùng phải kiểm tra được điều gì?

- Danh sách những phương tiện đang hoạt động, loại, tên và thời điểm thêm gần nhất.
- Phương tiện nào là **dự phòng**, phương tiện nào đã bị thu hồi.
- Quy trình báo “Tôi không thêm phương tiện này” qua kênh chính thức.
- Cách gỡ credential **đúng bản ghi** và xác minh tài khoản vẫn có đường đăng nhập an toàn.
- Những phiên đang hoạt động hoặc thay đổi nhạy cảm liên quan, nếu dịch vụ cung cấp.

**Ví dụ:** Lan đã thêm khóa dự phòng ở mục 6. Nếu hôm sau thấy một “Khóa FIDO2 thứ ba” mà Lan không đăng ký, đó là dấu hiệu cần kiểm tra. Không xóa ngẫu nhiên tất cả khóa rồi tự khóa tài khoản; sử dụng quy trình ứng phó và recovery đã chuẩn bị, đồng thời **thu hồi đúng credential không được phép**.

## 10. Nếu không còn authenticator hiện có: đây là khôi phục, không phải thêm thông thường

Một tình huống khó là người dùng nói: “Tôi đã mất điện thoại chứa OTP, nhưng trình duyệt ở nhà vẫn đang đăng nhập. Cho tôi thêm điện thoại mới mà không cần xác minh nữa.”

**Không nên mặc định phiên đang mở là đủ**, nhất là với tài khoản giá trị cao. Nếu cookie bị chiếm, ngoại lệ này biến thành **đường thêm phương tiện của kẻ tấn công**. Cần một quy trình recovery riêng theo rủi ro và mức bảo đảm cần duy trì.

### Những đường dự phòng có thể xem xét

| Đường dự phòng | Lợi ích | Điều kiện kiểm soát |
|---|---|---|
| Khóa/passkey dự phòng đã đăng ký | Vẫn có authenticator hợp lệ để reauthenticate | Kiểm tra mức bảo đảm và freshness theo chính sách |
| Recovery codes được cấp trước | Có thể khôi phục khi mất thiết bị | Mã entropy cao, dùng một lần, lưu/thu hồi an toàn; mức bảo đảm cần được đánh giá |
| Quy trình khôi phục danh tính có kiểm tra | Hỗ trợ người không còn phương tiện | Xác minh phù hợp rủi ro, hạn chế quyền hỗ trợ, thông báo và audit |
| Hỗ trợ có kiểm soát cho tài khoản đặc quyền | Bảo đảm vận hành liên tục | Phân nhiệm/phê duyệt khi cần, thời gian chờ hoặc hạn chế tạm thời, giám sát |

**Email liên hệ và SMS** có thể hữu ích để thông báo hoặc bổ trợ xác minh, nhưng **không mặc nhiên đủ để thay thế một authenticator mạnh**. Đặc biệt không cho phép nhân viên hỗ trợ thêm khóa mới chỉ từ câu trả lời bảo mật dễ tìm hoặc tin nhắn gửi từ một hộp thư có thể bị chiếm.

Khi không thể đạt lại mức bảo đảm cần thiết, dịch vụ có thể phải **từ chối thêm phương tiện và chuyển sang quy trình khôi phục**; ưu tiên an toàn hơn việc tự động hạ yêu cầu để hoàn thành tác vụ.

### Phân biệt ba thao tác vận hành

1. **Đăng ký bổ sung:** người dùng vẫn có phương tiện hợp lệ, muốn thêm khóa mới.
2. **Thay thế:** người dùng muốn ngừng dùng phương tiện cũ; trước khi thu hồi nên xác minh phương tiện mới và đường dự phòng, trừ tình huống khẩn cấp.
3. **Khôi phục:** người dùng mất khả năng chứng minh bằng các phương tiện hiện có; cần cơ chế chứng minh quyền tài khoản qua **đường recovery được thiết kế riêng**.

Không trộn các luồng này thành một nút “Quên MFA” với quy tắc chỉ kiểm tra có cookie phiên hay không.

## 11. Chính sách theo mức rủi ro: ví dụ thiết kế

Không có cấu hình duy nhất đúng cho mọi dịch vụ. Một chính sách có thể chia theo độ nhạy của **tài khoản và hành động**:

| Nhóm | Ví dụ | Điều kiện trước khi thêm authenticator | Kiểm soát sau khi thêm |
|---|---|---|---|
| Tài khoản thông thường | Ứng dụng không lưu dữ liệu đặc biệt nhạy cảm | Phiên đáng tin, xác thực lại khi chưa đạt chính sách/không đủ mới, proof-of-possession của phương tiện mới | Audit, thông báo, cơ chế gỡ credential |
| Tài khoản có dữ liệu cá nhân/tài chính | Hộp thư chính, hệ thống thanh toán | Reauthentication/MFA phù hợp, có thể yêu cầu freshness chặt hơn và xét rủi ro thiết bị/phiên | Cảnh báo, giám sát phiên, hạn chế thay đổi liên tiếp khi cần |
| Tài khoản đặc quyền | Quản trị IdP, khóa dữ liệu, quyền cấp phép người khác | Ưu tiên MFA chống phishing, xác minh lại đủ gần, xác minh loại authenticator theo chính sách | Audit chi tiết, notification độc lập, review thay đổi, kiểm soát recovery nghiêm ngặt |
| Trường hợp khôi phục ngoại lệ | Mất toàn bộ phương tiện | **Không coi là binding thường**; dùng quy trình recovery phù hợp | Hạn chế quyền tạm thời/giám sát khi cần, thông báo và rà soát |

Một phiên có mức bảo đảm cao lúc đăng nhập **không được cấp quyền thay đổi vĩnh viễn**. Chính sách nên xét cả **thời gian, rủi ro hiện tại và cách mà phương tiện mới sẽ được dùng trong tương lai**.

### Với SSO và đăng nhập liên kết

Ứng dụng có thể chuyển người dùng sang IdP để reauthenticate. Hãy kiểm tra rằng IdP **thực sự yêu cầu bằng chứng mới** khi policy yêu cầu, không chỉ tái sử dụng SSO cookie rồi trả một response làm ứng dụng tưởng đã xác thực lại.

Một số giao thức hỗ trợ yêu cầu/claims về thời điểm xác thực hoặc phương thức thực hiện. Tuy nhiên, ứng dụng phải hiểu và kiểm tra chúng theo **hợp đồng tin cậy đã thống nhất**; không suy ra mức bảo đảm chỉ vì một token xuất hiện hoặc màn hình SSO tải lại.

## 12. Kiểm thử quy trình bằng tình huống giả định

Các bài sau dành cho **môi trường lab, tài khoản thử nghiệm hoặc đánh giá thiết kế được phép**. Không cần tìm cách chiếm cookie của người khác hay đăng ký authenticator trên tài khoản thật không được ủy quyền.

### Bài A — Phiên cũ nhưng vẫn còn hiệu lực

**Đề:** User đăng nhập từ nhiều ngày trước, session cookie vẫn hợp lệ. User mở trang thêm passkey. Backend chỉ kiểm tra `logged_in=true`.

**Đáp án:** Chưa đủ. Backend cần đánh giá **phương thức xác thực và độ mới**, yêu cầu reauthentication/step-up nếu chưa đạt policy, rồi mới bắt đầu registration challenge. Cookie tồn tại không bằng bằng chứng người dùng vừa xác thực.

### Bài B — Đã xác thực lại nhưng chưa chứng minh khóa mới

**Đề:** Người dùng vừa xác thực lại bằng khóa FIDO2 cũ. Hệ thống lập tức thêm một public key do form gửi lên mà không xác minh WebAuthn registration response.

**Đáp án:** Sai ranh giới thứ hai. Reauthentication chỉ cho phép **thay đổi danh sách**; việc ràng buộc khóa mới phải kiểm tra đúng WebAuthn registration response, challenge, origin, RP ID, credential và các thuộc tính policy thích hợp. Không chấp nhận một public key tùy ý như bằng chứng hoàn tất registration.

### Bài C — QR TOTP đã hiển thị nhưng chưa nhập mã

**Đề:** Dịch vụ kích hoạt TOTP ngay khi trang đã hiển thị QR. Người dùng đóng trình duyệt và seed bị sao chép qua ảnh chụp.

**Đáp án:** Seed phải ở trạng thái **pending** đến khi mã TOTP xác nhận được kiểm tra; khi timeout/hủy phải vô hiệu hóa. Nếu seed bị lộ, tạo seed mới và không tái sử dụng seed cũ. Việc chỉ hiển thị QR chưa chứng minh người dùng đã đăng ký đúng authenticator.

### Bài D — Mất phương tiện, còn một phiên mở

**Đề:** Nhân viên mất khóa bảo mật, nhưng còn một trình duyệt đăng nhập sẵn. Support đề xuất gỡ khóa và thêm một khóa mới chỉ dựa trên cookie.

**Đáp án:** Không nên dùng đường binding thường như vậy. Kiểm tra khả năng dùng authenticator dự phòng; nếu không có, chuyển sang **recovery được phê duyệt** và tăng kiểm soát theo rủi ro. Cookie đang mở có thể đã bị đánh cắp.

### Bài E — Hai lần gửi response đồng thời

**Đề:** Cùng một kết quả xác minh OTP pending được gửi hai lần; hệ thống ghi nhận hai authenticator `active`.

**Đáp án:** Cần xử lý **một lần, nguyên tử** tại server, gắn response với đúng request/account và hủy quyền sử dụng lại. Cần test cả khi nhiều instance cùng xử lý.

### Bài F — Thêm khóa xong nhưng không ai được báo

**Đề:** Bản ghi credential mới được tạo đúng quy trình, nhưng người dùng không nhận thông báo và trang bảo mật không hiển thị lịch sử thay đổi.

**Đáp án:** Quy trình có thể đã đúng về chứng minh mật mã, nhưng thiếu **phát hiện và khả năng quản lý vòng đời**. Nên thông báo không chứa bí mật, ghi audit và cho chủ tài khoản kiểm tra/thu hồi credential.

### Bài G — Phiên SSO được làm mới

**Đề:** Ứng dụng redirect người dùng sang SSO rồi trở lại mà không yêu cầu nhập hay sử dụng authenticator; timestamp của token mới vừa cập nhật.

**Đáp án:** Timestamp cấp token không nhất thiết là thời điểm xác thực người dùng. Nếu policy yêu cầu xác thực lại, phải kiểm tra IdP đã thực sự thực hiện reauthentication hoặc step-up và cung cấp **bằng chứng về freshness/method** đáng tin.

## 13. Lỗi triển khai thường gặp

| Dấu hiệu/thiết kế | Vấn đề | Cách sửa về nguyên tắc |
|---|---|---|
| “Đăng nhập là được thêm bất kỳ phương tiện nào” | Chưa xét mức xác thực, độ mới và chiếm phiên | Yêu cầu kiểm tra phiên và reauth theo chính sách |
| Chỉ yêu cầu nhập mật khẩu hiện tại | Có thể không đủ nếu chính sách yêu cầu MFA | Step-up bằng authenticator đạt yêu cầu, chống phishing khi cần |
| Chỉ gửi email xác nhận là cho thêm khóa | Email không mặc nhiên thay thế authenticator hiện có | Xác thực lại qua đường phù hợp hoặc recovery riêng |
| WebAuthn public key được tin từ form | Không có proof-of-possession/challenge hợp lệ | Verifier kiểm tra đầy đủ kết quả registration |
| Kích hoạt seed TOTP ngay khi tạo QR | Bỏ qua xác minh người dùng đã sở hữu seed trên authenticator mới | Trạng thái pending và mã xác nhận |
| Dựa vào `confirmed=true` từ JavaScript | Client có thể bị thay đổi hoặc bị chiếm | Mọi quyết định quyền/kích hoạt ở server |
| Challenge/token không hết hạn hoặc dùng lại | Phát lại, lẫn giao dịch | Ràng buộc request và tiêu thụ một lần |
| Không kiểm tra CSRF khi đổi cấu hình bảo mật | Request có thể phát sinh trái ý muốn | CSRF, origin và xác nhận hành động phù hợp |
| Không có log/thông báo | Không phát hiện kịp phương tiện bị thêm trái phép | Audit có kiểm soát, notification và màn hình quản lý |
| Recovery chỉ cần cookie hoặc email | Biến đường dự phòng thành điểm yếu vượt MFA | Quy trình recovery theo rủi ro và độ bảo đảm |
| Gỡ khóa cũ trước khi thử khóa mới | Có thể khóa người dùng hợp lệ | Kiểm thử credential mới trước khi thu hồi khi điều kiện cho phép |
| Coi việc mở lại màn hình SSO là đã reauthenticate | Có thể chỉ tái sử dụng phiên IdP | Kiểm tra bằng chứng về auth method/freshness của IdP |

## 14. Checklist trước khi cho phép thêm phương tiện

- [ ] Đã phân biệt **đăng ký bổ sung**, **thay thế** và **khôi phục**.
- [ ] Tài khoản đích được xác định từ danh tính đã xác thực, không tin `account_id` do client tự chọn.
- [ ] Phiên hiện tại hợp lệ, không bị thu hồi và không có tín hiệu nghiêm trọng chưa xử lý.
- [ ] Đã kiểm tra **mức xác thực và thời điểm xác thực gần nhất**, không chỉ hạn cookie.
- [ ] Khi cần, reauthentication/step-up bằng phương tiện đã đăng ký có độ bảo đảm phù hợp.
- [ ] Có bảo vệ CSRF/origin và xác nhận ý định thực hiện thay đổi nhạy cảm.
- [ ] Yêu cầu đăng ký có ID, thời hạn và trạng thái `pending` gắn với đúng account/giao dịch.
- [ ] WebAuthn được kiểm tra challenge, RP ID, origin, cấu trúc/thuộc tính registration, attestation nếu yêu cầu và UV/UP theo policy.
- [ ] TOTP seed được bảo vệ; chỉ kích hoạt khi mã đầu tiên được kiểm tra thành công.
- [ ] Bảo vệ chống phát lại, thử nhiều lần, lẫn giao dịch và race condition.
- [ ] Không ghi token đăng ký, private key, seed, QR hay OTP vào log/analytics.
- [ ] Có audit và thông báo sau khi thêm phương tiện, qua kênh được bảo vệ.
- [ ] Người dùng thấy và có thể quản lý/thu hồi từng authenticator một cách an toàn.
- [ ] Khi mất hết phương tiện, chuyển sang recovery đã phê duyệt; không tự hạ chính sách.
- [ ] Đã thử tình huống phiên cũ, phiên nghi bị chiếm, chứng minh phương tiện mới lỗi và hai request đồng thời.

## 15. Tài liệu chuẩn và kết luận

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): định nghĩa authenticator, binding, reauthentication, recovery và mức bảo đảm xác thực.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): đăng ký public-key credential, challenge, origin/RP ID, UP/UV và yêu cầu đối với verifier.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): thêm/thay yếu tố, xác minh lại, thay đổi nhạy cảm và recovery.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication và bảo vệ luồng xác thực.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): quản lý phiên, cookie và các ranh giới an toàn sau đăng nhập.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): chống yêu cầu thay đổi trạng thái ngoài ý muốn.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): nền tảng thuật toán TOTP và xác minh mã.

**Kết luận:** Một phiên còn hợp lệ **không tự cấp quyền vĩnh viễn để thêm phương tiện xác thực**. Dịch vụ phải xác nhận phiên **đạt đúng mức bảo đảm và độ mới**, yêu cầu reauthentication/step-up khi cần, rồi **kiểm tra riêng quyền kiểm soát authenticator mới** trước khi ràng buộc với tài khoản. Pending state, challenge một lần, kiểm tra phía server, thông báo, audit và recovery có kiểm soát giúp việc thêm phương tiện không trở thành đường vòng chiếm tài khoản.
