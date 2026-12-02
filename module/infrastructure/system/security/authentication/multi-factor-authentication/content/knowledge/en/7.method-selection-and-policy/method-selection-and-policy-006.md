# Chính sách yêu cầu phương thức chống lừa đảo cho nhóm rủi ro cao

**Xác thực chống lừa đảo (*phishing-resistant authentication*)** là xác thực được thiết kế để kẻ tấn công **không thể đơn giản đánh cắp rồi chuyển tiếp bằng chứng đăng nhập** từ một website giả đến dịch vụ thật. Trong mô hình xác thực đa yếu tố (MFA), đây là thuộc tính quan trọng đối với tài khoản quản trị, người phê duyệt giao dịch tài chính, nhân sự có quyền xem dữ liệu nhạy cảm và các hành động thay đổi cơ chế bảo mật tài khoản.

Tuy nhiên, yêu cầu “bật MFA” chưa đủ. Một người dùng có thể bật TOTP hoặc nhận push có number matching nhưng vẫn bị lừa **cung cấp mã** hoặc **phê duyệt phiên của kẻ tấn công**. Chính sách cho nhóm rủi ro cao phải nói rõ **những phương thức được chấp nhận**, **khi nào bắt buộc sử dụng**, **cách kiểm tra bằng chứng**, và **đường dự phòng/khôi phục nào không được làm giảm mức bảo vệ**.

Bài thuộc chương **Lựa chọn phương thức và chính sách** của mô-đun **xác thực đa yếu tố**. Nội dung là kiến thức bảo mật chung, không phụ thuộc ngôn ngữ lập trình hoặc sản phẩm định danh. Sau bài học, bạn có thể thiết kế chính sách chống phishing dựa trên rủi ro, phân biệt WebAuthn/FIDO2 với OTP và push, kiểm soát đăng ký/khôi phục authenticator, đánh giá liên kết IdP–ứng dụng và xác minh chính sách bằng ma trận kiểm thử.

## 1. “Chống lừa đảo” trong xác thực nghĩa là gì?

Trong ngữ cảnh này, **phishing** thường là việc kẻ tấn công giả mạo website, ứng dụng hoặc người hỗ trợ để lấy thông tin đăng nhập hoặc khiến nạn nhân xác thực một yêu cầu không mong muốn. Một phương thức **phishing-resistant** phải có cơ chế mật mã khiến **bằng chứng xác thực không thể được sử dụng hợp lệ cho một verifier khác** hoặc chuyển tiếp dễ dàng từ trang giả sang trang thật.

Theo các hướng dẫn về danh tính số của NIST, hai cơ chế khái niệm quan trọng là:

- **Verifier name binding:** authenticator gắn bằng chứng xác thực với **định danh đã xác thực của verifier**, chẳng hạn RP ID/tên miền được WebAuthn kiểm soát. Bằng chứng cho một tên verifier không có hiệu lực cho tên khác.
- **Channel binding:** bằng chứng mật mã được gắn với **kênh truyền được xác thực** giữa hai bên, theo một giao thức đáp ứng các điều kiện của tiêu chuẩn.

Đối với người dùng web, **FIDO2/WebAuthn** là ví dụ điển hình của verifier name binding. Khi đăng nhập vào một dịch vụ thật, authenticator ký challenge cho đúng RP ID; website giả nằm ở miền khác không thể chỉ lấy mã số hoặc một chữ ký dùng chung rồi đăng nhập thay người dùng vào miền thật.

### Phishing-resistant không có nghĩa là bất khả xâm phạm

Các cơ chế trên giảm mạnh nguy cơ **phishing có chuyển tiếp thông tin xác thực**, nhưng vẫn cần bảo vệ:

- **Phiên đã xác thực**: cookie/token có thể bị đánh cắp sau khi người dùng đăng nhập.
- **Thiết bị đầu cuối**: malware, điều khiển từ xa hoặc thao tác sai do bị lừa vẫn là rủi ro.
- **Đăng ký/khôi phục**: kẻ tấn công có thể cố thêm authenticator của mình hoặc lợi dụng helpdesk.
- **Phân quyền**: xác thực mạnh không tự trao quyền thực hiện mọi hành động.
- **Giao dịch**: chứng minh đăng nhập đúng dịch vụ không tự chứng minh người dùng đồng ý một giao dịch cụ thể.

Vì vậy, **chính sách chống phishing là một phần của phòng thủ nhiều lớp**, không phải cam kết mọi kiểu lừa đảo đều bị loại bỏ.

## 2. Phương thức nào đáp ứng yêu cầu?

| Phương thức | Phishing-resistant? | Vì sao / điều kiện |
| --- | --- | --- |
| **WebAuthn/FIDO2 security key** | **Có, khi triển khai đúng** | Khóa riêng ký challenge, gắn với RP ID/origin; RP phải kiểm chữ ký, challenge và chính sách UP/UV. |
| **Passkey đồng bộ (synced passkey)** | **Có, khi triển khai đúng** | Vẫn sử dụng WebAuthn và ràng buộc RP ID. Rủi ro thêm nằm ở tài khoản đồng bộ/khôi phục khóa, không phải ở khả năng chống phishing của giao thức. |
| **Passkey gắn với thiết bị (device-bound)** | **Có, khi triển khai đúng** | Cùng thuộc tính WebAuthn, bổ sung chính sách khóa không xuất được; không mặc định đạt AAL3 nếu thiếu điều kiện khác. |
| **Thẻ thông minh/PIV với xác thực mật mã được ràng buộc đúng kênh/verifier** | **Có thể đáp ứng** | Cần triển khai giao thức, PKI, chứng chỉ, xác thực hai chiều và quản trị khóa đúng tiêu chuẩn; thẻ vật lý tự nó không đủ. |
| **TOTP/HOTP** | **Không** | Mã có thể được người dùng nhập ở trang giả rồi kẻ tấn công chuyển tiếp ngay tới trang thật. |
| **SMS/voice/email OTP** | **Không** | Mã có thể bị chuyển tiếp, cùng các rủi ro chiếm kênh liên lạc. |
| **Push approval thông thường** | **Không mặc nhiên** | Người dùng có thể bị lừa phê duyệt giao dịch đăng nhập của kẻ tấn công. |
| **Push có number matching** | **Không mặc nhiên** | Giảm nhấn nhầm/push fatigue nhưng số đối chiếu vẫn có thể bị xã hội hóa và chuyển tiếp. |
| **Mật khẩu + câu hỏi bí mật** | **Không** | Không có ràng buộc mật mã với verifier, đồng thời thường không phải hai yếu tố độc lập. |
| **Sinh trắc học đơn lẻ** | **Không thể coi là WebAuthn phishing-resistant** | Sinh trắc dùng cục bộ để mở khóa authenticator có thể hỗ trợ MFA; không tự tạo ràng buộc origin. |

**Nguyên tắc kiểm tra:** không xác nhận một phương thức là phishing-resistant chỉ vì UI ghi “MFA”, “passkey”, “Face ID” hoặc “security key”. Phải kiểm **giao thức xác thực thực tế** và kết quả được verifier xác minh.

### Passkey nào cũng đạt cùng mức bảo đảm?

Không. **Phishing resistance** và **mức bảo đảm xác thực (AAL)** là hai thuộc tính liên quan nhưng khác nhau:

- **AAL2:** có thể được đáp ứng bằng authenticator đa yếu tố phù hợp; passkey đồng bộ có thể được dùng khi đáp ứng các yêu cầu NIST áp dụng cho syncable authenticators.
- **AAL3:** có yêu cầu cao hơn, bao gồm **khóa xác thực không xuất được** và bảo vệ bằng phần cứng phù hợp. Passkey đồng bộ có khả năng sao chép khóa **không đáp ứng yêu cầu khóa không xuất được** của AAL3.
- **Device-bound passkey:** có thể là thành phần phù hợp cho AAL3 nhưng **không tự chứng nhận AAL3**. Còn phải đánh giá bảo vệ khóa, tính chất authenticator, user verification, validation và chính sách phiên.

Với nhóm rủi ro cao, hãy quyết định trước **mức bảo đảm thật sự cần**. Không được lấy “khóa không đồng bộ” làm tên gọi thay thế cho mọi yêu cầu AAL3, và cũng không loại bỏ passkey đồng bộ khỏi tất cả tài khoản chỉ vì một nhóm đặc biệt cần khóa không xuất được.

## 3. Xác định “nhóm rủi ro cao” bằng tài sản và quyền hạn

Không nên xác định nhóm rủi ro cao dựa trên nhãn nghề nghiệp hoặc dữ liệu cá nhân nhạy cảm. Hãy dựa trên **hậu quả của việc bị chiếm tài khoản**, khả năng tiếp cận tài nguyên và các hành động người dùng được phép thực hiện.

| Nhóm hoặc phạm vi | Tài sản/hành động có rủi ro | Mức ưu tiên chính sách |
| --- | --- | --- |
| **Quản trị định danh và hệ thống** | Tạo tài khoản, cấp quyền, quản lý chính sách MFA, truy cập công cụ quản trị. | Rất cao; bắt buộc phương thức phishing-resistant và step-up cho hành động quan trọng. |
| **Bảo mật và vận hành hạ tầng** | Quản lý secret, hệ thống giám sát, quyền can thiệp production. | Rất cao; kiểm soát authenticator và phiên theo mức bảo đảm phù hợp. |
| **Tài chính/người phê duyệt thanh toán** | Thay người thụ hưởng, phê duyệt thanh toán, thông tin ngân hàng. | Rất cao; phishing-resistant sign-in cộng phê duyệt giao dịch gắn dữ liệu. |
| **Nhân sự/chăm sóc khách hàng có quyền dữ liệu lớn** | Xuất hồ sơ, đổi thông tin nhạy cảm hoặc điều khiển tài khoản khách hàng. | Cao; yêu cầu phishing-resistant theo quyền và step-up khi thao tác rủi ro. |
| **Người dùng có quyền truy cập đặc biệt theo dự án** | Tài liệu nội bộ, dữ liệu nghiên cứu, khóa API. | Phụ thuộc mức nhạy cảm; có thể bắt buộc theo tài nguyên thay vì theo chức danh. |
| **Người dùng phổ thông** | Dịch vụ cá nhân hoặc tài khoản ít đặc quyền. | Khuyến khích/phổ cập passkey; vẫn cần chống chiếm phiên và recovery. |

**Đánh giá theo quyền thực tế.** Một nhân viên bình thường nhưng có quyền xuất toàn bộ dữ liệu có thể rủi ro cao hơn người có chức danh quản lý nhưng không được cấp quyền nhạy cảm. Tài khoản thừa quyền, tài khoản dùng chung hoặc tài khoản tạm có thể làm sai mô hình phân loại nếu chỉ đọc tên nhóm.

### Phân loại ở hai mức

1. **Mức tài khoản:** tài khoản thuộc nhóm quản trị hoặc có quyền cao → **mọi phiên vào môi trường đó** phải đáp ứng yêu cầu mạnh.
2. **Mức hành động/tài nguyên:** người dùng có thể đăng nhập vào ứng dụng thông thường, nhưng khi thực hiện **đổi số tài khoản thụ hưởng, cấp quyền quản trị, xem dữ liệu đặc biệt nhạy cảm** thì phải xác thực bổ sung (*step-up*) với phương thức chống phishing.

Hai mức có thể kết hợp. **Phân tích rủi ro theo ngữ cảnh** như thiết bị mới, hành vi bất thường hoặc vị trí thay đổi có thể khiến chính sách yêu cầu mạnh hơn, nhưng **không được hạ thấp mức tối thiểu** vốn bắt buộc đối với một tài khoản hoặc hành động rủi ro cao.

## 4. Mô hình chính sách: ai, làm gì, ở đâu và với bằng chứng nào?

Một quy tắc tốt phải định nghĩa được:

- **Đối tượng (subject):** người dùng, nhóm, vai trò hoặc mức đặc quyền, được xác minh từ nguồn tin cậy.
- **Tài nguyên/hành động:** ứng dụng, API, cấu hình quản trị hoặc giao dịch cần bảo vệ.
- **Ngữ cảnh:** phiên mới hay cũ, yêu cầu từ thiết bị lạ, mức độ rủi ro, tính mới của lần xác thực.
- **Phương thức được phép:** WebAuthn/FIDO2, loại authenticator, yêu cầu `UV`/quản trị thiết bị, có chấp nhận passkey đồng bộ hay không.
- **Kết quả bắt buộc:** verifier đã kiểm bằng chứng đúng account, RP, challenge; IdP/RP xác minh mức bảo đảm cần đạt.
- **Ngoại lệ và recovery:** trường hợp thiết bị hỏng, mất kết nối hoặc quy trình thay authenticator; không bỏ qua chính sách không kiểm soát.

### Ví dụ ma trận chính sách minh họa

| Điều kiện | Chính sách xác thực | Bước bổ sung |
| --- | --- | --- |
| Nhân viên đăng nhập ứng dụng thông thường | Khuyến khích passkey; bắt buộc MFA theo đánh giá rủi ro tổ chức. | Tăng cường khi ngữ cảnh bất thường. |
| Thành viên nhóm quản trị đăng nhập bảng điều khiển | **Bắt buộc phishing-resistant MFA**; từ chối đường OTP-only. | Session ngắn và phát hiện hành vi rủi ro. |
| Quản trị viên thêm authenticator cho tài khoản khác | Phishing-resistant **reauthentication** gần thời điểm thao tác. | Kiểm soát quyền, audit và có thể cần phê duyệt thứ hai. |
| Nhân viên tài chính đổi tài khoản nhận tiền | Phishing-resistant sign-in **và** transaction-specific approval theo chính sách. | Hiển thị/đối chiếu dữ liệu giao dịch thật. |
| Người dùng chưa đăng ký phương thức được phép | Không cấp quyền nhóm/tác vụ rủi ro cao. | Chuyển sang enrollment hoặc recovery có xác minh đầy đủ. |
| IdP không trả được bằng chứng mức bảo đảm | **Fail closed** với tài nguyên yêu cầu cao. | Thông báo rõ đường hỗ trợ an toàn; không tự chuyển sang OTP-only. |

Bảng là **ví dụ chính sách**, không phải mức bắt buộc chung cho mọi tổ chức. Mức bảo đảm và các yêu cầu bổ sung phải dựa trên rủi ro nghiệp vụ, hướng dẫn hiện hành và trách nhiệm pháp lý/tuân thủ nếu có.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Yêu cầu truy cập hoặc hành động"] --> B["Xác định subject / role / resource"]
    B --> C{"Nhóm hoặc hành động<br/>rủi ro cao?"}
    C -->|Không| D["Áp dụng chính sách xác thực cơ sở<br/>và tín hiệu rủi ro"]
    C -->|Có| E["Yêu cầu phương thức<br/>phishing-resistant"]
    E --> F{"Có bằng chứng WebAuthn/<br/>phương thức tương đương đạt policy?"}
    F -->|Không| G["Không cấp quyền<br/>Enrollment/recovery được bảo vệ"]
    F -->|Có| H{"Đủ độ mới, AAL<br/>và điều kiện thiết bị?"}
    H -->|Không| I["Step-up / reauthenticate<br/>hoặc từ chối"]
    H -->|Có| J["Kiểm tra phân quyền<br/>và ràng buộc giao dịch"]
    J --> K{"Được phép thực hiện?"}
    K -->|Có| L["Cho phép + ghi audit tối thiểu"]
    K -->|Không| G
    D --> M["Xác minh chính sách cơ sở<br/>và authorization"]
```

**Không sử dụng cờ do client tự khai** như `mfa_passed=true` hoặc `is_trusted_device=true` để quyết định. Những điều kiện trong sơ đồ phải được kiểm tra **ở hệ thống có thẩm quyền** dựa trên kết quả xác thực đáng tin cậy.

## 5. Áp chính sách tại IdP và ứng dụng như thế nào?

Trong hệ thống có **Identity Provider (IdP)**, việc xác thực có thể diễn ra ở IdP, nhưng **Relying Party (RP)/ứng dụng** vẫn phải xác định kết quả đó có đáp ứng yêu cầu tài nguyên hay không.

### Luồng tổng thể

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client / Browser
    participant RP as Ứng dụng cần bảo vệ
    participant IDP as Identity Provider
    participant V as MFA Verifier
    participant A as Authenticator FIDO2
    U->>C: Yêu cầu tài nguyên nhạy cảm
    C->>RP: Request / session
    RP->>RP: Xác định chính sách và độ mới cần có
    RP-->>C: Chuyển sang xác thực/step-up hợp lệ
    C->>IDP: Yêu cầu xác thực + context đã bảo vệ
    IDP->>IDP: Kiểm tra policy cho subject/action
    IDP->>V: Yêu cầu phương thức phishing-resistant
    V->>A: Challenge qua luồng WebAuthn
    A->>A: Kiểm user presence/verification
    A-->>V: Assertion gắn RP ID/challenge
    V->>V: Kiểm origin, chữ ký, UV và trạng thái
    V-->>IDP: Xác thực đạt mức chính sách
    IDP-->>C: Hoàn tất giao thức liên kết định danh
    C->>RP: Callback hợp lệ
    RP->>RP: Xác minh token/assertion, mức xác thực và quyền
    RP-->>C: Truy cập được cấp theo chính sách
```

Đây là sơ đồ khái niệm: khi sử dụng WebAuthn, dữ liệu thường đi giữa client và RP/IdP thông qua các API chuẩn; verifier có thể nằm trong IdP. **Không nhất thiết có một kết nối mạng trực tiếp từ verifier tới authenticator.**

### Với OpenID Connect (OIDC)

Một RP dùng OIDC cần xác minh các thuộc tính chuẩn của kết quả xác thực theo profile triển khai:

- Chữ ký và thuật toán ID token, **issuer (`iss`)**, **audience (`aud`)**, thời hạn, `nonce` và liên kết với yêu cầu đã tạo.
- `state`, redirect URI và yêu cầu bảo vệ authorization code/PKCE theo loại client.
- **`acr` (*authentication context class reference*)** nếu IdP có cung cấp một mức bảo đảm theo hợp đồng; RP phải biết chính xác mỗi giá trị nghĩa là gì.
- **`amr` (*authentication methods references*)** nếu có và đủ tin cậy để mô tả phương thức; không tự suy ra một giá trị chung “mfa” nghĩa là phishing-resistant.
- **`auth_time`** nếu cần kiểm tra độ mới (*freshness*), hoặc sử dụng cơ chế yêu cầu xác thực lại được giao thức/hợp đồng hỗ trợ.

**Không phải mọi IdP đều phát hành `acr`, `amr` và `auth_time` giống nhau.** Một IdP có thể cấu hình chính sách nội bộ chính xác nhưng chỉ đưa “MFA passed” cho RP. Với tài nguyên rủi ro cao, RP cần **hợp đồng tin cậy đã được thử nghiệm**: IdP bảo đảm điều gì, claim/đường API nào chứng minh, và RP làm gì nếu không thể kiểm chứng.

### Phải có cơ chế ngăn downgrade

Những đường sau thường làm hỏng chính sách nếu bỏ sót:

- Một endpoint ứng dụng cho phép đăng nhập **bằng mật khẩu + OTP** dù giao diện chính yêu cầu FIDO2.
- Giao thức cũ, API, tài khoản ngoại lệ hoặc đường SSO dự phòng tạo phiên mà không áp mức bảo đảm tương đương.
- IdP chuyển sang **SMS/TOTP** khi FIDO2 không khả dụng nhưng vẫn gắn cùng mức `acr`.
- Phiên tồn tại trước khi triển khai chính sách vẫn được sử dụng vô thời hạn để truy cập tài nguyên mới.
- RP chỉ dựa vào nhóm người dùng trong client hoặc dữ liệu vai trò đã lỗi thời.

Chính sách phải được thực thi **tại mọi điểm cấp phiên hoặc quyền truy cập**. Không đủ nếu chỉ ẩn nút đăng nhập yếu ở giao diện.

## 6. Trường hợp WebAuthn: verifier phải kiểm tra những gì?

Nếu tổ chức bắt buộc WebAuthn/FIDO2, việc người dùng chọn nút “Passkey” chưa đủ. RP/IdP cần xác minh **bằng chứng thực** theo WebAuthn:

1. **Challenge** được tạo ở phía server, đủ ngẫu nhiên, đúng giao dịch, chưa hết hạn và chưa bị tiêu thụ.
2. **Origin** từ client data phải thuộc danh sách origin hợp lệ.
3. **RP ID hash** phải khớp RP ID mà verifier chấp nhận.
4. **Credential ID** phải được liên kết với đúng account, còn hiệu lực và được phép bởi chính sách.
5. **Chữ ký** trên dữ liệu cần xác minh phải hợp lệ theo khóa công khai của credential.
6. **`UP`/`UV` flags** phải đạt yêu cầu; nếu chính sách muốn passkey đóng vai trò authenticator đa yếu tố với xác minh cục bộ thì phải yêu cầu và kiểm tra **`UV`**.
7. **`BE`/`BS`, thuộc tính device-bound/backup**, nếu dùng để chọn mức bảo đảm, phải được xử lý đúng WebAuthn. `BE=0` không thay thế attestation hoặc đánh giá phần cứng cho AAL3.
8. **Trạng thái credential:** credential bị thu hồi không thể xác thực lại; phát hiện các bất thường theo policy mà không mặc định một bộ đếm chữ ký bằng 0 là gian lận.
9. **Transaction/session binding:** kết quả chỉ nâng mức xác thực cho **đúng phiên** đang được yêu cầu.

```text
Yêu cầu chính sách: phishing-resistant MFA cho trang quản trị

Được chấp nhận:
  - WebAuthn assertion hợp lệ cho RP ID của dịch vụ
  - Credential active, thuộc đúng account
  - Challenge chưa dùng và còn hạn
  - User verification (UV) đạt yêu cầu
  - Kết quả được ghi vào đúng transaction
  - Các thuộc tính AAL/thiết bị khác phù hợp chính sách

Bị từ chối:
  - OTP đúng nhưng không có bằng chứng phishing-resistant
  - Push đã được duyệt nhưng chính sách yêu cầu WebAuthn
  - Assertion WebAuthn sai origin / RP ID / challenge
  - Credential của tài khoản khác hoặc đã bị thu hồi
  - UV không đạt khi chính sách yêu cầu
```

Đây là mô tả **quy tắc nghiệp vụ**, không phải đoạn mã cần cài đặt. Khi triển khai, nên dùng thư viện/protocol WebAuthn được bảo trì và các bài kiểm thử tương ứng, không tự viết bộ parser chữ ký hoặc bỏ qua xác minh origin để “cho người dùng đăng nhập được”.

## 7. Đăng ký authenticator: không để chính sách bị vượt ngay từ đầu

Một chính sách đăng nhập rất mạnh có thể trở nên vô nghĩa nếu người đã biết mật khẩu được phép **tự thêm passkey của họ** vào tài khoản quản trị.

### Nguyên tắc enrollment cho nhóm rủi ro cao

- **Người dùng phải có phiên đủ tin cậy** hoặc đi qua quy trình xác minh danh tính riêng trước khi thêm authenticator.
- **Yêu cầu step-up** bằng phương thức đã được chấp nhận, đặc biệt khi thêm credential cho tài khoản quản trị.
- **Liên kết account, challenge và phiên đăng ký**; credential mới chỉ active sau khi verifier xác minh đầy đủ.
- Có **thông báo qua kênh đã đăng ký**, audit thao tác thêm/xóa thiết bị và yêu cầu phê duyệt thêm khi cần.
- Mỗi authenticator có **credential ID riêng**; lưu thông tin để thu hồi theo thiết bị/phương thức.
- Với nhóm cần device-bound/hardware key, kiểm tra chính sách **BE/BS, attestation và nguồn cấp phát** theo mức bảo đảm đã chọn.
- Chuẩn bị **authenticator dự phòng** ngay khi đăng ký, để giảm phụ thuộc vào đường recovery khẩn cấp.

**Không buộc dùng sinh trắc học như điều kiện duy nhất.** PIN cục bộ hoặc loại authenticator phù hợp khác có thể đáp ứng yêu cầu xác minh người dùng mà vẫn hỗ trợ người khuyết tật hoặc người không sử dụng được sinh trắc.

## 8. Khôi phục, fallback và tài khoản khẩn cấp

Đây thường là nơi chính sách phishing-resistant bị phá vỡ. Người dùng có thể mất điện thoại, hỏng khóa vật lý hoặc không truy cập được kho passkey đồng bộ. Một lựa chọn fallback kiểu “bỏ FIDO2, gửi OTP qua SMS” có thể mở lại đường phishing mà tổ chức muốn đóng.

### Phân loại ba tình huống

| Tình huống | Giải pháp ưu tiên | Điều cần tránh |
| --- | --- | --- |
| **Mất một authenticator, còn authenticator dự phòng** | Dùng authenticator dự phòng đã đăng ký với mức bảo đảm phù hợp; thu hồi thiết bị mất. | Cho phép thiết bị đã revoke tiếp tục xác thực. |
| **Mất toàn bộ authenticators** | Quy trình recovery định danh được kiểm soát, có ghi audit, phê duyệt/giám sát theo rủi ro, sau đó đăng ký credential mới. | Dùng email/SMS đơn lẻ hoặc chỉ một mật khẩu để cấp ngay quyền quản trị. |
| **Sự cố diện rộng với IdP/FIDO2 hoặc thiết bị** | Kế hoạch khẩn cấp được phê duyệt trước: tài khoản break-glass, thiết bị dự phòng, đường quản trị hạn chế và giám sát tăng cường. | Tắt chính sách MFA trên toàn bộ tổ chức để xử lý nhanh. |

### Thiết kế quy trình recovery

1. **Xác định mức rủi ro** và quyền của tài khoản đang khôi phục.
2. **Chứng minh danh tính** qua các bước tương xứng; tài khoản đặc quyền có thể cần người phê duyệt thứ hai hoặc biện pháp xác minh trực tiếp.
3. **Đóng các phiên/challenge đáng ngờ** và thu hồi credential bị báo mất hoặc nghi bị chiếm.
4. **Đăng ký authenticator mới** trong một phiên recovery có thời hạn và quyền hạn chế.
5. **Thông báo thay đổi** tới kênh tin cậy trước đó, ghi audit và theo dõi hoạt động sau recovery.
6. **Chỉ khôi phục quyền cao** sau khi điều kiện xác thực và phê duyệt đã đạt.

Recovery là **một sự kiện bảo mật có mức rủi ro cao**. Không được ghi nhận một lần reset qua helpdesk như thể đó là một lần đăng nhập phishing-resistant bình thường.

### Break-glass account là ngoại lệ có quản trị, không phải đường tắt

Tổ chức có thể cần tài khoản khẩn cấp phục vụ sự cố IdP. Nếu có:

- Hạn chế số lượng và phạm vi quyền.
- Sử dụng authenticators/khóa độc lập, được bảo vệ và kiểm tra định kỳ theo kế hoạch.
- Định nghĩa điều kiện sử dụng, người phê duyệt, thời hạn phiên, ghi audit/alert và rà soát sau sự cố.
- Không dùng tài khoản khẩn cấp cho công việc hàng ngày.
- Không cho ngoại lệ mặc định lan sang các tài khoản hoặc luồng nghiệp vụ khác.

Mục tiêu là **duy trì khả năng phục hồi mà không phá vỡ mức bảo đảm** của hệ thống.

## 9. Step-up theo hành động nhạy cảm và độ mới xác thực

Ngay cả khi đăng nhập bằng passkey chống phishing, một phiên được tạo từ nhiều giờ trước có thể không đủ để **đổi phương thức thanh toán** hoặc **cấp quyền quản trị**. Chính sách cần tính đến *authentication freshness*.

### Ví dụ hành động

Một người dùng trong nhóm tài chính đã đăng nhập đúng cách, sau đó mở chức năng thay đổi thông tin người thụ hưởng:

1. Ứng dụng xác định **hành động có rủi ro cao** và kiểm tra mức xác thực của phiên hiện tại.
2. Nếu thiếu bằng chứng phù hợp hoặc lần xác thực đã quá cũ, ứng dụng yêu cầu **step-up bằng phishing-resistant authenticator**.
3. IdP/verifier tạo challenge mới, kiểm chứng bằng chứng cho **đúng người dùng và phiên**.
4. Ứng dụng kiểm tra kết quả step-up, quyền thực hiện hành động và **chi tiết giao dịch** đang được duyệt.
5. Khi dữ liệu giao dịch bị đổi sau bước xác nhận, hệ thống **không tái sử dụng phê duyệt cũ**; phải đánh giá lại và có thể yêu cầu xác nhận mới.

**Lưu ý quan trọng:** xác thực WebAuthn cho mục đích **đăng nhập** chứng minh người dùng đang tương tác với RP thật. Nó **không mặc nhiên chứng minh người dùng đã chấp thuận số tiền/người thụ hưởng cụ thể**. Các giao dịch nhạy cảm có thể cần cơ chế **transaction authorization** riêng, gắn nội dung được hiển thị và ký/xác minh với giao dịch thật.

### Định nghĩa độ mới theo rủi ro

Chính sách nên ghi:

- Hành động nào cần step-up.
- Yêu cầu phương thức nào và mức bảo đảm nào.
- Kết quả xác thực có hiệu lực trong **bao lâu** cho loại hành động này.
- Khi nào phải **bắt buộc xác thực lại** (đổi vai trò, phiên mới, chuyển thiết bị, dấu hiệu chiếm đoạt).
- Phiên và token được thu hồi hoặc hạ mức thế nào khi có sự kiện rủi ro.

Không dùng một khoảng thời gian mặc định cho mọi hành động nếu mức thiệt hại khác nhau; cần có quyết định rủi ro và yêu cầu tuân thủ tương ứng.

## 10. Chính sách minh họa độc lập công nghệ

Dưới đây là pseudocode nhằm làm rõ **logic quyết định**. Nó không phải cấu hình một IdP cụ thể.

```text
function authorize_request(subject, resource, action, session):
    required_policy = resolve_policy(subject.roles, resource, action)

    if not session.is_valid or session.is_revoked:
        return DENY

    if required_policy.phishing_resistant:
        if not session.has_verified_phishing_resistant_authentication:
            return REQUIRE_STEP_UP

        if not session.method_meets_required_assurance:
            return DENY_OR_REQUIRE_STRONGER_AUTHENTICATOR

        if required_policy.requires_user_verification and not session.uv_verified:
            return REQUIRE_STEP_UP

        if not authentication_is_fresh_enough(session.auth_time, action):
            return REQUIRE_STEP_UP

    if required_policy.device_bound_required:
        if not session.authenticator_meets_approved_device_bound_policy:
            return REQUIRE_APPROVED_AUTHENTICATOR

    if required_policy.transaction_binding_required:
        if not verify_authorization_for_exact_transaction(action):
            return DENY_OR_REQUIRE_TRANSACTION_APPROVAL

    if not permission_allows(subject, resource, action):
        return DENY

    return ALLOW_WITH_AUDIT
```

**Điểm cần kiểm tra:** thuộc tính của `session` phải đến từ **kết quả xác thực đã được phía server xác minh**, không phải giá trị do trình duyệt tự đặt. Nếu không có bằng chứng xác thực chống phishing đủ tin cậy, hãy từ chối hoặc yêu cầu hoàn thành đúng phương thức, không “đoán” từ cookie thiết bị quen thuộc.

### Ưu tiên của các quy tắc

- **Chính sách tối thiểu của nhóm rủi ro cao** luôn áp dụng, kể cả khi đánh giá rủi ro thời điểm hiện tại thấp.
- **Chính sách tài nguyên/hành động nhạy cảm** có thể yêu cầu mức cao hơn mức tài khoản.
- **Đánh giá rủi ro động** chỉ được làm tăng bảo vệ hoặc kích hoạt xác minh bổ sung, không tự giảm chính sách bắt buộc.
- **Ngoại lệ/recovery** phải có cơ chế riêng, phạm vi và thời hạn rõ, có người chịu trách nhiệm.
- **Authorization** tiếp tục được đánh giá sau authentication.

Ví dụ: một quản trị viên đăng nhập vào bảng điều khiển bằng FIDO2 vẫn **không** được đọc dữ liệu tài chính nếu vai trò không cấp quyền. Ngược lại, nhân viên tài chính không mặc nhiên có quyền quản trị chỉ vì đã hoàn tất step-up.

## 11. Tổ chức triển khai theo đợt để tránh gián đoạn

Một chính sách đúng nhưng triển khai đột ngột có thể khóa người dùng hợp lệ khỏi hệ thống. Nên chuẩn bị theo các giai đoạn:

### Giai đoạn 1 — Kiểm kê và lựa chọn

- Xác định tài khoản đặc quyền, tài nguyên trọng yếu, API và các đường tạo phiên.
- Kiểm kê phương thức MFA đang bật, thiết bị được quản lý, nguồn IdP, chính sách fallback.
- Đánh giá rủi ro và yêu cầu AAL để quyết định **synced passkey có được chấp nhận không**, hay nhóm nào cần device-bound/hardware authenticator.
- Lập danh sách người dùng có nhu cầu tiếp cận đặc biệt và phương án thay thế tương đương.

### Giai đoạn 2 — Đăng ký và thử nghiệm

- Cấp phát/đăng ký phương thức phishing-resistant trước khi cưỡng chế.
- Cung cấp authenticator dự phòng và hướng dẫn tự phục hồi đúng chính sách.
- Chạy pilot trên nhóm nhỏ, kiểm tra trình duyệt, thiết bị, SSO, môi trường mobile, kịch bản mất khóa và helpdesk.
- Thử claim/mức xác thực giữa IdP–RP trên **đúng đường đăng nhập thực**.

### Giai đoạn 3 — Áp bắt buộc và giám sát

- Bắt đầu từ tài nguyên/nhóm đã sẵn sàng, theo mức ưu tiên rủi ro.
- Bật cưỡng chế tại IdP **và** điểm quyết định truy cập ở ứng dụng khi cần.
- Giám sát yêu cầu bị từ chối, lỗi WebAuthn, số lần recovery, dấu hiệu fallback hoặc phiên không đạt.
- Hạn chế sự mở rộng của ngoại lệ, có owner và ngày hết hạn.

### Giai đoạn 4 — Mở rộng và bảo trì

- Mở rộng cho các nhóm còn lại và các hành động nhạy cảm.
- Thu hồi phương thức yếu tại các đường từng dùng cho nhóm rủi ro cao.
- Kiểm thử định kỳ việc thêm/xóa authenticator, đổi thiết bị, khôi phục và tài khoản khẩn cấp.
- Rà soát danh sách nhóm rủi ro khi thay đổi quyền, không chỉ khi tuyển người mới.

```mermaid
flowchart LR
    A["Kiểm kê và phân tầng rủi ro"] --> B["Chọn phương thức/assurance"]
    B --> C["Đăng ký authenticators + dự phòng"]
    C --> D["Pilot & test IdP/RP/recovery"]
    D --> E{"Tiêu chí đạt?"}
    E -->|Không| F["Sửa chính sách / hỗ trợ thiết bị"]
    F --> D
    E -->|Có| G["Cưỡng chế theo nhóm/tài nguyên"]
    G --> H["Giám sát, audit, rà soát ngoại lệ"]
```

**Không hạ mức bảo vệ đại trà** chỉ để tránh một số lỗi thiết bị. Hãy sửa đường hỗ trợ, bổ sung thiết bị/phương thức có độ bảo đảm phù hợp và điều chỉnh rollout có kiểm soát.

## 12. Những chỉ số cần đo

| Chỉ số | Mục đích | Cách diễn giải thận trọng |
| --- | --- | --- |
| **Coverage nhóm rủi ro cao** | Bao nhiêu tài khoản thuộc diện bắt buộc đã có authenticator phù hợp? | Đếm tài khoản thật, không chỉ số khóa đã đăng ký. |
| **Enforcement coverage** | Bao nhiêu đường tạo phiên/tài nguyên nhạy cảm thực sự cưỡng chế? | Đăng ký FIDO2 không đồng nghĩa mọi endpoint đều bắt buộc dùng nó. |
| **Tỷ lệ session đáp ứng phishing-resistant policy** | Đo kết quả sử dụng thực tế. | Cần dữ liệu tin cậy từ IdP, không suy luận từ tên nút UI. |
| **Tỷ lệ step-up thành công/thất bại** | Đánh giá trải nghiệm và lỗi xác thực bổ sung. | Tách lỗi thiết bị, policy, gian lận và timeout. |
| **Số trường hợp fallback yếu bị chặn** | Phát hiện đường downgrade. | Có thể bao gồm sai cấu hình hợp lệ cần sửa. |
| **Tần suất recovery và tài khoản bị khóa oan** | Đánh giá khả năng phục hồi/an toàn. | Recovery thành công không tự chứng minh xác minh danh tính đầy đủ. |
| **Số ngoại lệ còn hoạt động và tuổi ngoại lệ** | Tránh ngoại lệ vô thời hạn. | Ngoại lệ phải có phạm vi, owner và thời hạn. |
| **Sự kiện thêm/xóa authenticator, đổi vai trò** | Phát hiện chiếm đoạt tài khoản hoặc sai quy trình. | Phân biệt thay thiết bị hợp pháp với lạm dụng qua ngữ cảnh. |

Log chỉ nên ghi metadata cần thiết: account/transaction ID được quản lý theo chính sách riêng tư, phương thức/assurance đã xác minh, trạng thái, lý do lỗi và nguồn IdP. **Không ghi khóa riêng, cookie, access/refresh token, OTP, recovery code hoặc dữ liệu sinh trắc thô.**

## 13. Ma trận kiểm thử chính sách

| Trường hợp | Kỳ vọng |
| --- | --- |
| Quản trị viên chỉ dùng mật khẩu | **Không được cấp phiên quản trị đầy đủ**. |
| Quản trị viên dùng mật khẩu + TOTP | **Bị từ chối** nếu chính sách bắt buộc phishing-resistant và không có phương thức khác đạt. |
| Push có number matching thành công | Không tự nâng thành phishing-resistant nếu giao thức thực tế không đáp ứng. |
| WebAuthn assertion đúng origin, RP ID, challenge, chữ ký, UV và policy | Có thể đáp ứng yêu cầu đăng nhập cho đúng subject/transaction. |
| WebAuthn sai origin hoặc RP ID | Từ chối, không tắt kiểm tra để “khắc phục”. |
| Credential đã bị revoke | Từ chối dù chữ ký hợp lệ. |
| Credential không đáp ứng chính sách device-bound | Không cấp quyền tài nguyên yêu cầu khóa không xuất được. |
| Synced passkey ở nhóm chỉ cần AAL2 | Có thể chấp nhận nếu đáp ứng đầy đủ chính sách, không tự từ chối vì được đồng bộ. |
| Synced passkey ở luồng yêu cầu AAL3 | Không coi là đáp ứng yêu cầu khóa không xuất được. |
| RP không nhận được `acr` đáng tin cậy khi policy cần | Không giả định MFA đạt; yêu cầu lại qua cơ chế hợp lệ hoặc từ chối. |
| IdP gửi `amr=mfa` nhưng không phân biệt phương thức | Không suy ra phishing-resistant khi chưa có hợp đồng/kiểm chứng bổ sung. |
| Cổng đăng nhập cũ cấp phiên bằng OTP | Bị kiểm soát/chặn theo cùng chính sách, không bypass. |
| Session cũ trước ngày áp chính sách | Không được vô thời hạn truy cập tài nguyên mới yêu cầu cao. |
| Thiết bị FIDO2 bị mất | Hỗ trợ qua authenticator dự phòng/recovery đủ mạnh, thu hồi credential cũ. |
| Người dùng cố thêm authenticator mới chỉ bằng mật khẩu đã lộ | Bị chặn bởi quy trình step-up/identity verification. |
| Một quản trị viên hợp lệ truy cập tài nguyên không thuộc quyền | Từ chối theo authorization, bất kể MFA đã đạt. |
| Giao dịch bị sửa sau step-up | Không tái sử dụng phê duyệt cho giao dịch mới. |
| IdP gặp sự cố | Tài nguyên rủi ro cao fail closed; dùng quy trình break-glass có giám sát nếu đã thiết kế. |
| Thiết bị không có sinh trắc nhưng có PIN + authenticator phù hợp | Được xem xét theo policy và khả năng tiếp cận, không bắt buộc sinh trắc thô. |
| Challenge bị phát lại hoặc kết quả từ session khác | Bị từ chối; không thể tái sử dụng bằng chứng. |

Các trường hợp trên nên được thử ở **môi trường kiểm thử có quyền**, với tài khoản và authenticators thử nghiệm. Không yêu cầu người khác cung cấp mã hoặc thực hiện phishing thật để kiểm tra hệ thống.

## 14. Ba tình huống quyết định chính sách

### Tình huống A — Người phụ trách thanh toán có passkey đồng bộ

Một nhân viên tài chính sử dụng passkey đồng bộ trên điện thoại và laptop. Công việc đòi hỏi truy cập hệ thống tài chính, nhưng tổ chức chưa có yêu cầu AAL3.

**Cách đánh giá:** passkey đồng bộ **vẫn có thể chống phishing theo WebAuthn**. Chính sách có thể cho phép nếu người dùng đạt yêu cầu UV/MFA, kho đồng bộ và recovery được bảo vệ tương xứng, và các giao dịch nhạy cảm được yêu cầu xác nhận riêng. Không có cơ sở tự động từ chối chỉ vì passkey đồng bộ.

**Điều cần bổ sung:** bước phê duyệt thay người thụ hưởng phải gắn với **đúng nội dung giao dịch**, có kiểm soát phân quyền và giám sát bất thường.

### Tình huống B — Quản trị viên có TOTP và khóa bảo mật FIDO2

Nhân viên vận hành đăng nhập bằng mật khẩu + TOTP vào giao diện quản trị, trong khi hệ thống đã đăng ký khóa FIDO2.

**Quyết định:** nếu chính sách yêu cầu **phishing-resistant MFA cho phiên quản trị**, lần đăng nhập qua TOTP **không đủ**. Cần dùng khóa FIDO2 hoặc phương thức tương đương đạt chính sách; việc tài khoản “có đăng ký khóa” không đồng nghĩa lần đăng nhập này đã sử dụng khóa.

**Điều cần kiểm chứng:** log/khẳng định từ IdP phải cho RP biết **phương thức thực sự đã dùng**, không chỉ phương thức đang tồn tại trong profile người dùng.

### Tình huống C — Mất khóa phần cứng của tài khoản quản trị cấp cao

Người dùng mất khóa đã đăng ký, không còn khóa dự phòng. Helpdesk muốn gửi mã qua email để người dùng quay lại làm việc.

**Quyết định:** không dùng email OTP như một **ngoại lệ tự động** để cấp ngay quyền quản trị. Cần quy trình recovery đã duyệt, xác minh danh tính tương xứng, giới hạn phiên/chức năng, thông báo và đăng ký khóa thay thế. Nếu có cơ chế khẩn cấp, phải theo **quy trình break-glass riêng** với giám sát.

**Bài học:** mức bảo mật của hệ thống không vượt quá mức bảo vệ của **đường phục hồi yếu nhất**.

## 15. Những ngộ nhận thường gặp

**“Có MFA là chống phishing.”** Không đúng. Mã TOTP, SMS OTP và push thông thường có thể bị lừa chuyển tiếp hoặc chấp thuận sai yêu cầu.

**“Number matching biến push thành phishing-resistant.”** Không đúng theo nghĩa ràng buộc mật mã với verifier. Nó giúp giảm xác nhận nhầm nhưng vẫn có thể bị xã hội hóa.

**“Passkey đồng bộ không chống phishing.”** Không đúng. WebAuthn vẫn ràng buộc RP ID/origin; điểm khác biệt là mô hình xuất khóa và quản lý đồng bộ.

**“Mọi khóa FIDO2 đều đáp ứng AAL3.”** Không đúng. Còn yêu cầu về khóa không xuất được, bảo vệ phần cứng, UV, validation và các thành phần khác của AAL3.

**“Nếu người dùng đã đăng ký security key thì phiên hiện tại an toàn.”** Không đúng. Phải xác minh **phương thức thực sự đã dùng** cho phiên và thời điểm đó.

**“Tài khoản quản trị ít đăng nhập nên không cần cưỡng chế.”** Không đúng. Hậu quả của một lần chiếm quyền có thể rất lớn, dù tần suất đăng nhập thấp.

**“Đăng nhập bằng WebAuthn thì mọi giao dịch đều đã được phê duyệt.”** Không đúng. Cần authorization và có thể cần transaction-specific approval cho hành động nhạy cảm.

**“Nếu mất khóa thì có thể tắt MFA vài ngày.”** Không nên là quy trình mặc định. Recovery phải được bảo vệ theo mức rủi ro và không tạo lối đi vòng vô thời hạn.

**“Chỉ cần bật policy ở trang login.”** Không đủ. API, SSO, phiên cũ, recovery, kênh đăng nhập phụ và điểm cấp quyền tại RP cũng phải được kiểm soát.

## 16. Checklist phê duyệt chính sách

- [ ] Đã xác định nhóm rủi ro cao dựa trên **quyền và thiệt hại tiềm tàng**, không chỉ tên chức danh.
- [ ] Phân biệt chính sách theo tài khoản với chính sách theo **tài nguyên/hành động nhạy cảm**.
- [ ] Ghi rõ những phương thức **phishing-resistant được phép**, không chỉ yêu cầu “bật MFA”.
- [ ] Biết TOTP, SMS OTP và push number matching **không mặc nhiên** đáp ứng yêu cầu.
- [ ] Chọn yêu cầu AAL và thuộc tính authenticator phù hợp; không suy ra AAL3 chỉ từ từ “device-bound”.
- [ ] Với WebAuthn, verifier kiểm chứng challenge, origin, RP ID, chữ ký, account/credential binding và UV khi yêu cầu.
- [ ] Nếu cần khóa không xuất được, đánh giá BE/BS, attestation/phần cứng và nguồn cấp phát phù hợp.
- [ ] RP xác minh kết quả định danh từ IdP theo hợp đồng; không tin client flag hoặc `amr=mfa` mơ hồ.
- [ ] Đã kiểm thử mọi đường tạo phiên: SSO, ứng dụng, API, legacy login và remembered device.
- [ ] Không cho đăng ký authenticator mới bằng đường xác minh yếu hơn mức đã yêu cầu.
- [ ] Có phương thức dự phòng và recovery an toàn, gồm quy trình break-glass nếu cần.
- [ ] Phiên nhạy cảm có thời hạn, cơ chế thu hồi và quy tắc step-up/freshness phù hợp.
- [ ] Thao tác nhạy cảm còn được kiểm soát bằng **authorization và transaction binding**.
- [ ] Đã chuẩn bị hỗ trợ tiếp cận cho người không có smartphone hoặc không dùng được sinh trắc.
- [ ] Có rollout theo nhóm, thử nghiệm thiết bị/IdP/RP và kế hoạch xử lý khóa oan.
- [ ] Có audit/metrics về phương thức **thực sự được sử dụng**, fallback bị chặn và recovery.
- [ ] Ngoại lệ có owner, phạm vi và thời hạn; không âm thầm giảm yêu cầu nhóm rủi ro cao.
- [ ] Đã thử toàn bộ các trường hợp trong ma trận kiểm thử trước khi cưỡng chế rộng.

**Kết luận:** Một chính sách chống phishing cho nhóm rủi ro cao không dừng ở câu “mọi người phải bật MFA”. Chính sách phải **xác định nhóm/tài nguyên có rủi ro**, **chỉ chấp nhận bằng chứng xác thực có ràng buộc mật mã phù hợp**, **buộc IdP và RP kiểm tra mức xác thực thực tế**, đồng thời bảo vệ **enrollment, recovery, phiên và hành động nhạy cảm**. WebAuthn/FIDO2 là lựa chọn phổ biến để đáp ứng yêu cầu phishing resistance, nhưng cách chọn synced/device-bound, bảo vệ thiết bị, mức AAL và khả năng phục hồi phải dựa trên rủi ro cụ thể. Nếu toàn bộ các đường truy cập, phê duyệt và khôi phục đều giữ cùng mức bảo vệ, tổ chức mới có thể giảm thực chất nguy cơ chiếm tài khoản qua lừa đảo.

### Tài liệu tham khảo tiêu chuẩn

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [NIST SP 800-63B-4 — Authenticator Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/)
- [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/)
- [W3C — Web Authentication (WebAuthn) Level 3](https://www.w3.org/TR/webauthn-3/)
- [FIDO Alliance — Passkeys and phishing resistance](https://fidoalliance.org/passkeys/)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)
- [OpenID Connect Core 1.0 — Authentication Context and Tokens](https://openid.net/specs/openid-connect-core-1_0.html)
