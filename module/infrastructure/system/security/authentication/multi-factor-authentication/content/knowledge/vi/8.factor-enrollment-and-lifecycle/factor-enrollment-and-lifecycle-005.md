# Thêm, thay thế và gỡ bỏ yếu tố với yêu cầu xác thực phù hợp

## 1. Vì sao thay đổi yếu tố xác thực là một thao tác nhạy cảm?

Một tài khoản đã bật xác thực đa yếu tố (Multi-Factor Authentication — **MFA**) thường được bảo vệ bằng mật khẩu kết hợp với ứng dụng OTP, khóa bảo mật hoặc passkey có xác minh người dùng cục bộ. Nhưng nếu hệ thống cho phép bất cứ ai đang có một phiên đăng nhập cũ **thêm khóa mới, đổi số điện thoại nhận mã hoặc gỡ yếu tố cũ**, lớp bảo vệ mạnh ở màn hình đăng nhập có thể bị vượt qua ngay tại **quy trình quản lý yếu tố**.

Ví dụ: một người không được phép biết mật khẩu của chủ tài khoản nhưng không có khóa bảo mật của họ. Đối tượng này tìm được chức năng “Tôi mất khóa”, rồi sử dụng một email khôi phục bị chiếm để **xóa khóa cũ và đăng ký khóa của mình**. Các lần đăng nhập sau có thể có chữ ký mật mã hoàn toàn hợp lệ — nhưng credential được gắn với tài khoản **sai chủ thể**. Đây là lỗi **vòng đời authenticator**, không phải lỗi thuật toán chữ ký.

Bài học này thuộc chương **Đăng ký và vòng đời yếu tố** trong module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung áp dụng cho bảo mật xác thực **tổng quát**, không phụ thuộc ngôn ngữ lập trình, framework hay một nhà cung cấp danh tính.

Sau bài học, bạn có thể:

1. Phân biệt **đăng ký lần đầu**, **thêm authenticator**, **thay thế**, **gỡ bỏ/thu hồi** và **khôi phục tài khoản**.
2. Xác định khi nào cần **reauthentication** hoặc **step-up** trước thao tác thay đổi yếu tố.
3. Thiết kế quy trình ràng buộc authenticator mới với **đúng tài khoản**, xác minh quyền kiểm soát và ngăn đăng ký trái phép.
4. Giữ tài khoản hoạt động khi người dùng đổi thiết bị mà không tạo đường vòng yếu hơn MFA chính.
5. Xử lý việc mất một hoặc **toàn bộ** authenticator bằng quy trình recovery riêng, có kiểm soát.
6. Quản lý phiên, token, thông báo, audit và các yêu cầu đồng thời khi xóa/thay yếu tố.
7. Đánh giá luồng bằng tình huống tấn công, ma trận chính sách và kiểm thử phòng thủ.

> **Nguyên tắc chủ đạo:** Quyền **thêm, thay hoặc loại bỏ** một phương thức dùng để xác thực về sau phải được bảo vệ tương xứng với mức truy cập mà phương thức đó sẽ mở ra. Không được cho phép một đường quản lý yếu tố yếu làm vô hiệu chính sách MFA mạnh của luồng đăng nhập.

## 2. Dùng đúng thuật ngữ: yếu tố khác với authenticator

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Yếu tố xác thực (factor)** | Loại bằng chứng: kiến thức, sở hữu hoặc sinh trắc | Mật khẩu thuộc kiến thức; khóa FIDO đã đăng ký thuộc sở hữu/kiểm soát |
| **Authenticator** | Phương tiện tạo bằng chứng cho verifier | Khóa bảo mật, ứng dụng TOTP đã đăng ký, passkey |
| **Credential** | Thông tin giúp verifier nhận diện và kiểm tra authenticator | Public key + credential ID, seed OTP được ràng buộc |
| **Binding / enrollment** | Gắn authenticator hoặc credential với đúng tài khoản | Lưu public key của khóa mới vào tài khoản sau khi xác minh |
| **Reauthentication** | Xác minh lại người dùng trước thao tác cần bảo vệ | Yêu cầu dùng khóa bảo mật khi đang đổi yếu tố |
| **Step-up** | Nâng bằng chứng xác thực đáp ứng mức bảo đảm cao hơn | Từ phiên một yếu tố sang xác thực đáp ứng yêu cầu MFA |
| **Revocation** | Chấm dứt quyền sử dụng credential/authenticator | Đánh dấu khóa bị mất là đã thu hồi |
| **Account recovery** | Khôi phục quyền truy cập khi phương thức thông thường không còn dùng được | Recovery codes, quy trình hỗ trợ được kiểm soát |

**Đếm thiết bị không phải đếm yếu tố.** Hai khóa FIDO được đăng ký có thể là **hai authenticators dự phòng**, nhưng việc sở hữu hai khóa không tự tạo thêm loại yếu tố thứ ba. Tương tự, hai bản sao cùng một seed TOTP **không phải hai authenticators độc lập về bí mật** chỉ vì hiện mã trên hai điện thoại. Ngược lại, một authenticator mật mã yêu cầu PIN/sinh trắc cục bộ có thể cung cấp bằng chứng đa yếu tố khi giao thức và verifier kiểm tra đúng.

### 2.1. Những thao tác vòng đời cần phân biệt

| Thao tác | Tài khoản còn phương thức hợp lệ? | Trạng thái sau thao tác | Rủi ro chính |
| --- | --- | --- | --- |
| **Đăng ký yếu tố đầu tiên** | Có thể chưa | Có authenticator ban đầu được ràng buộc | Gắn nhầm credential ngay lúc tạo tài khoản |
| **Thêm yếu tố dự phòng** | Thường có | Tăng tập authenticator được chấp nhận | Thêm khóa của người không được phép |
| **Thay thế** | Có hoặc không còn cái cũ | Khóa mới hoạt động, cái cũ được thu hồi theo kế hoạch | Chuyển quyền xác thực nhầm chủ |
| **Gỡ bỏ một yếu tố** | Còn phương thức khác phù hợp | Tập authenticator nhỏ đi | Giảm mức bảo đảm hoặc khiến tài khoản không truy cập được |
| **Gỡ bỏ yếu tố cuối** | Có nguy cơ không còn | Có thể mất hoàn toàn cơ chế MFA | Tạo đường đăng nhập chỉ còn một yếu tố |
| **Khôi phục khi mất hết** | Không còn authenticator có thể dùng | Quyền truy cập được tái thiết lập bằng quy trình đặc biệt | Social engineering, chiếm kênh recovery, bypass MFA |

**Reset mật khẩu không đồng nghĩa reset MFA**, và **đăng xuất thiết bị không đồng nghĩa thu hồi credential**. Mỗi thao tác tác động một loại trạng thái khác nhau và cần quy tắc rõ.

## 3. Bất biến bảo mật: thay đổi phương thức không được hạ mức bảo vệ

Với một tài khoản, hãy đặt câu hỏi: *Nếu người lạ có quyền thực hiện thao tác này, họ sẽ có thể đăng nhập hoặc thay đổi những gì trong tương lai?* Quyền tạo hoặc loại bỏ authenticator thường tương đương quyền thiết lập lại **hàng rào truy cập dài hạn**.

Các bất biến nên có:

1. **Chính chủ thể được phép:** chỉ người dùng hợp lệ hoặc nhân sự/quy trình có thẩm quyền mới được thay đổi yếu tố.
2. **Bằng chứng đủ mạnh:** trước khi thay đổi, verifier yêu cầu xác thực lại hoặc bằng chứng recovery tương xứng với rủi ro và mức assurance mục tiêu.
3. **Bằng chứng còn mới:** một phiên được tạo nhiều ngày trước, dù chưa hết hạn, không mặc nhiên đủ để xóa toàn bộ MFA.
4. **Đúng tài khoản và mục đích:** challenge, yêu cầu, authenticator mới và kết quả phải ràng buộc với đúng account và thao tác *thêm/thay/xóa*.
5. **Xác minh authenticator mới:** hệ thống chỉ kích hoạt sau khi chứng minh quyền kiểm soát phương thức mới.
6. **Không tự hạ chính sách:** sau khi gỡ yếu tố, tài khoản vẫn phải đáp ứng số loại yếu tố và phương thức bắt buộc, hoặc chuyển sang trạng thái recovery/khóa có kiểm soát.
7. **Thu hồi có hiệu lực:** credential đã bị xóa không còn được verifier chấp nhận; các phiên/token liên quan được đánh giá lại.
8. **Truy vết được:** ghi nhận ai, khi nào, bằng chứng/mức xác thực nào, thao tác gì, kết quả và nguồn phê duyệt; không ghi secrets.

### 3.1. “Đã đăng nhập” không đồng nghĩa “đủ quyền thay yếu tố”

Cookie phiên còn hạn chỉ cho thấy dịch vụ đang tin tưởng **một phiên đã được tạo**. Phiên có thể bị đánh cắp, tồn tại lâu hoặc chỉ được xác thực ở mức thấp. Trước thao tác thay yếu tố, dịch vụ cần kiểm tra **mức xác thực thực tế**, thời điểm xác thực gần nhất, trạng thái tài khoản, mức rủi ro và quyền thao tác.

Một thông số phía client như `mfa_enabled=true`, `trusted_device=true` hoặc `reauth_ok=true` **không phải bằng chứng** nếu backend không xác minh nguồn và trạng thái tương ứng.

### 3.2. Mức bảo đảm và bằng chứng recovery

**Authentication Assurance Level (AAL)** theo NIST nói về độ tin cậy của quá trình xác thực, chứ không phải số lần nhấn nút. Khi tài khoản yêu cầu AAL2 hoặc AAL3, việc thêm/thay phương thức phải dựa trên chính sách binding/recovery tương ứng; **không tự mặc định** một email, SMS hay câu hỏi bảo mật đủ để thay khóa bảo mật mạnh.

Không có nghĩa mọi thao tác đều bắt buộc dùng cùng một hình thức OTP hay mọi người dùng mất khóa phải bị khóa vĩnh viễn. **Recovery là quy trình được thiết kế riêng**, có kiểm tra, giới hạn rủi ro và mức bảo đảm phù hợp, không phải ngoại lệ “cho qua MFA”.

## 4. Mô hình vòng đời của một authenticator

```mermaid
flowchart LR
    A["Chưa đăng ký"] --> B["Đang xác minh / PENDING"]
    B -->|Bằng chứng mới hợp lệ và đủ quyền| C["Hoạt động / ACTIVE"]
    B -->|Hết hạn hoặc hủy| X["Hủy / EXPIRED"]
    C -->|Bị mất, thay thế, gỡ bỏ| D["Thu hồi / REVOKED"]
    C -->|Cần kiểm tra rủi ro| H["Tạm ngưng / SUSPENDED"]
    H -->|Xác minh và cho phép| C
    H -->|Quyết định thu hồi| D
    D -. "Đăng ký lại bằng quy trình mới" .-> B
```

Tập trạng thái là **mô hình tham khảo**, không bắt buộc mọi sản phẩm dùng đúng tên. Điều quan trọng là:

- **PENDING không có quyền đăng nhập** cho tới khi verifier xác minh credential mới và thao tác được commit.
- **ACTIVE** phải có liên kết đúng tài khoản, định danh credential và chính sách áp dụng.
- **REVOKED** là trạng thái từ chối từ thời điểm hiệu lực; không chỉ là ẩn nút trong UI.
- **SUSPENDED** có thể hữu ích khi đang điều tra, nhưng quy trình bỏ tạm ngưng phải được bảo vệ.
- Đăng ký lại một thiết bị sau thu hồi phải là **một lần binding mới** được xác minh, không tái kích hoạt vô điều kiện bản ghi cũ.

### 4.1. Dữ liệu vòng đời cần lưu

| Dữ liệu | Mục đích |
| --- | --- |
| `account_id`, `authenticator_id/credential_id` | Liên kết đúng tài khoản và định danh thiết bị/phương thức |
| `method_type`, `assurance_properties` | Biết phương thức và khả năng đáp ứng policy |
| `status` | PENDING, ACTIVE, REVOKED... |
| `created_at`, `activated_at`, `last_used_at`, `revoked_at` | Điều tra vòng đời |
| `enrollment_request_id`, `policy_version` | Đối chiếu với yêu cầu và chính sách lúc đăng ký |
| `verified_by` hoặc tham chiếu bằng chứng bảo đảm | Ghi nhận cách chủ thể được xác minh mà không lưu secret |
| `revocation_reason` | Mất thiết bị, thay thế, nghi xâm nhập, yêu cầu hợp lệ |

Với **WebAuthn**, dịch vụ có thể lưu `credential_id`, public key, trạng thái và các metadata cần thiết; **không lưu private key hoặc mẫu vân tay thô** chỉ để xác minh assertion. Với TOTP, seed là bí mật giá trị cao cần lưu trữ/bảo vệ phù hợp và không lộ trong log hoặc mã QR sau giai đoạn provisioning.

## 5. Đăng ký lần đầu: không được nhầm bootstrap với thêm yếu tố

Khi tài khoản **chưa có authenticator**, không thể yêu cầu xác minh bằng “khóa MFA hiện có”. Thay vào đó phải có một **quy trình khởi tạo tin cậy (bootstrap)** phù hợp với cách tài khoản được cấp:

- **Tài khoản cá nhân mới:** xác minh việc tạo tài khoản/kênh liên hệ theo chính sách và ràng buộc credential đầu tiên đúng ngữ cảnh.
- **Tài khoản nhân viên:** sử dụng quy trình cấp danh tính, lời mời hoặc kiểm tra qua hệ thống quản trị danh tính của tổ chức.
- **Tài khoản đặc quyền:** yêu cầu quản trị chặt hơn theo chính sách, có thể cần phê duyệt và authenticator chống phishing ngay từ đầu.

**Chứng minh quyền kiểm soát một hộp thư** không tự là xác minh danh tính pháp lý; cần phân biệt **identity proofing**, **account enrollment** và **authentication**. Đối với tài khoản đòi mức danh tính cao, quy trình ban đầu phải có bằng chứng và chính sách riêng, không chỉ dựa vào một đường link email.

### 5.1. Các bước bootstrap hợp lý

1. Xác định tài khoản được tạo/được cấp quyền từ nguồn có thẩm quyền.
2. Phê duyệt người được phép thiết lập authenticator ban đầu.
3. Tạo một **yêu cầu đăng ký mới**, gắn với đúng tài khoản, thời hạn và mục đích.
4. Kiểm tra quyền kiểm soát authenticator sắp đăng ký theo giao thức của phương thức.
5. Lưu credential vào đúng tài khoản và **chỉ kích hoạt sau khi xác minh thành công**.
6. Cung cấp hướng dẫn đăng ký **authenticator dự phòng** hoặc phương thức recovery phù hợp.
7. Thông báo hoàn tất và lưu audit log không chứa secrets.

Nếu doanh nghiệp yêu cầu MFA trước khi dùng tài nguyên nhạy cảm, tài khoản mới **chưa hoàn thành binding** phải bị giới hạn quyền hoặc nằm trong trạng thái onboarding, không tự được truy cập chỉ vì đã tạo xong mật khẩu.

## 6. Thêm một authenticator khi người dùng còn phương thức hiện hữu

Đây là trường hợp thuận lợi nhất: người dùng **vẫn có thể chứng minh quyền kiểm soát tài khoản** bằng phương thức đã đăng ký. Luồng nên tách **xác minh quyền thay đổi** khỏi **xác minh authenticator mới**.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant RP as Dịch vụ / Verifier
    participant OLD as Authenticator hiện hữu
    participant NEW as Authenticator mới
    U->>RP: Yêu cầu thêm phương thức mới
    RP->>RP: Kiểm tra quyền, phiên, rủi ro, policy
    RP->>OLD: Yêu cầu xác thực lại / step-up
    OLD-->>RP: Bằng chứng từ phương thức đã đăng ký
    RP->>RP: Xác minh và tạo enrollment request ngắn hạn
    RP->>NEW: Challenge hoặc provisioning được bảo vệ
    NEW-->>RP: Bằng chứng quyền kiểm soát phương thức mới
    RP->>RP: Xác minh binding, trùng lặp, hạn dùng, chính sách
    RP->>RP: Commit credential mới vào đúng tài khoản
    RP-->>U: Thông báo hoàn tất; mời kiểm tra phương thức dự phòng
```

### 6.1. Bước A — Xác thực lại để được phép thêm

Trước tiên xác định:

- Tài khoản có đang hoạt động và người yêu cầu có quyền quản lý authenticator không?
- Phiên hiện tại đã đạt **mức bảo đảm cần thiết** và đủ mới chưa?
- Phương thức dùng để step-up có còn ACTIVE, chưa bị thu hồi và được chấp nhận theo policy không?
- Có cảnh báo vừa mất thiết bị, đổi recovery, đăng nhập lạ hoặc bị giới hạn tài khoản không?
- Với tài khoản nhạy cảm, có cần quy trình phê duyệt bổ sung hay thời gian chờ hợp lý không?

**Không dùng một OTP nhận trên số điện thoại mới chưa được xác minh để chứng minh quyền thay đổi tài khoản cũ.** Bằng chứng “tôi có số mới” chỉ giúp chứng minh sở hữu **phương thức mới**, không đủ chứng minh đó là chủ tài khoản được phép thêm.

### 6.2. Bước B — Xác minh quyền kiểm soát phương thức mới

Tùy loại phương thức:

- Với FIDO2/WebAuthn: authenticator tạo credential, RP xác minh **registration response** phù hợp với challenge, origin, RP ID và chính sách.
- Với TOTP: ứng dụng nhận secret provisioning; người dùng nhập một mã sinh ra từ seed để chứng minh authenticator mới đã được thiết lập và đồng bộ.
- Với kênh SMS/điện thoại: gửi mã tới số mới để xác nhận kênh liên lạc, đồng thời thẩm định rủi ro SIM swap và chính sách cho phép dùng kênh đó.

Việc nhận phản hồi đúng **chưa tự cho phép kích hoạt** nếu bước A chưa đạt. Hai điều kiện **quyền được thêm** và **quyền kiểm soát phương thức mới** đều phải đạt.

### 6.3. Bước C — Commit binding và thông báo

Chỉ sau khi xác minh thành công, hệ thống mới:

1. Chuyển credential từ PENDING sang ACTIVE một cách nhất quán.
2. Gắn đúng tài khoản, loại phương thức và thuộc tính bảo đảm.
3. Không cho một request đã dùng/đã hết hạn **đăng ký lại** hay thay mục đích.
4. Lưu sự kiện audit và **thông báo** qua kênh đáng tin đã có từ trước, không chỉ kênh mới.
5. Cho người dùng cách nhận diện và thu hồi authenticator không do mình đăng ký.

Nếu có nhiều requests cùng lúc, backend phải ngăn tạo binding trùng bất hợp lý hoặc **tự vượt giới hạn số yếu tố**, đồng thời kiểm tra quyền ở thời điểm commit thay vì chỉ khi mở màn hình.

## 7. Điểm kiểm tra riêng cho từng phương thức

| Phương thức mới | Xác minh bắt buộc trước ACTIVE | Lưu ý quan trọng |
| --- | --- | --- |
| **Khóa FIDO2/WebAuthn** | Registration response, challenge, origin/RP ID, credential public key, UP/UV theo policy | Không chấp nhận public key do client tự khai ngoài luồng đăng ký đáng tin |
| **Passkey nền tảng** | WebAuthn registration và chính sách UV/credential phù hợp | Có thể là passkey đồng bộ hoặc gắn thiết bị; không suy bảo đảm chỉ từ tên sản phẩm |
| **Ứng dụng TOTP** | Mã phát sinh từ đúng seed mới trong khoảng thời gian cho phép | Bảo vệ QR/seed, tránh ghi log, không cho seed cũ tự tái kích hoạt |
| **Token HOTP** | Mã chứng minh token và counter được đồng bộ đúng | Cập nhật counter an toàn, chống phát lại |
| **SMS OTP** | Mã gửi tới số mới và kiểm tra trong hạn | Số điện thoại có rủi ro SIM swap và chuyển số; không phù hợp mọi mức assurance |
| **Recovery codes** | Phát hành từ luồng được phép, xác nhận đã được cung cấp theo chính sách | Mã phải ngẫu nhiên, mỗi mã dùng một lần; không xem là phương thức đăng nhập hằng ngày |

### 7.1. Với WebAuthn: đăng ký và đăng nhập là hai hành động khác nhau

Trong **registration**, authenticator tạo credential key và RP lưu public key được ràng buộc. Trong **authentication**, RP kiểm tra chữ ký assertion từ credential đã đăng ký.

Đừng dùng việc một public key “có thể kiểm tra chữ ký” để suy chủ tài khoản **đã cho phép đăng ký**. Một người lạ có thể tạo cặp khóa hợp lệ của họ. Bảo mật nằm ở **quy trình ràng buộc** credential với tài khoản và các kiểm tra WebAuthn.

Attestation có thể được sử dụng nếu chính sách doanh nghiệp yêu cầu xác định loại thiết bị; **không phải mọi dịch vụ đều cần attestation**, và attestation không thay thế việc xác thực người có quyền thêm khóa.

### 7.2. Với TOTP: seed provisioning là bí mật có giá trị cao

TOTP dựa trên secret chung giữa authenticator và verifier. Khi người dùng quét QR, ảnh QR chứa thông tin cấu hình/seed và phải được bảo vệ. Hệ thống nên:

- Chỉ hiển thị provisioning trong phiên đăng ký đã được bảo vệ.
- Không log seed, QR hoặc token còn hiệu lực.
- Đặt thời hạn cho enrollment request, hủy seed chưa kích hoạt.
- Xác minh ít nhất một mã đúng để xác nhận thiết lập trước khi đánh dấu ACTIVE.
- Áp giới hạn thử, trạng thái tiêu thụ mã và chống replay phù hợp.
- Khi thay thế seed, thu hồi seed cũ theo kế hoạch; **không giữ cả hai vô hạn vì tiện lợi**.

Một bản sao cùng seed trên hai điện thoại vẫn kiểm soát **cùng bí mật**. Nếu cần dự phòng độc lập, nên đăng ký phương thức/credential dự phòng riêng khi hệ thống hỗ trợ.

### 7.3. Với SMS: kiểm soát số mới không chứng minh kiểm soát tài khoản cũ

Một mã SMS gửi tới số mới chỉ cho thấy đối tượng đang có khả năng nhận thông điệp tại số đó, không chứng minh người ấy là chủ tài khoản đang cần thay MFA. Đặc biệt với tài khoản quan trọng, đừng cho **một số mới vừa thêm** trở thành phương thức duy nhất để xác nhận chính thao tác thêm số ấy.

SMS/PSTN có rủi ro **SIM swap, chuyển số, chiếm đường nhận và social engineering**; NIST coi các phương thức ngoài băng dựa trên PSTN là phương án có điều kiện hạn chế. Ưu tiên authenticator chống phishing cho tài khoản nhạy cảm khi triển khai được.

## 8. Thay thế khi vẫn còn authenticator cũ: thêm trước, gỡ sau

Nếu người dùng đổi điện thoại nhưng **vẫn có thiết bị cũ**, quy trình an toàn và ít gián đoạn thường là:

1. **Đăng nhập/reauthenticate** bằng phương thức còn tin cậy.
2. **Thêm** authenticator mới qua luồng binding đầy đủ.
3. **Kiểm tra** authenticator mới có thể xác thực hợp lệ cho tài khoản.
4. **Gỡ/thu hồi** authenticator cũ qua thao tác được bảo vệ.
5. **Xác nhận** sau thay thế tài khoản vẫn đáp ứng chính sách MFA và recovery.
6. **Thông báo** thay đổi; kiểm tra trạng thái các phiên và quyền của thiết bị cũ.

```mermaid
flowchart TD
    A["Đang có authenticator cũ ACTIVE"] --> B["Reauthentication đủ mức"]
    B --> C["Đăng ký phương thức mới PENDING"]
    C --> D{"Đã xác minh mới và đạt policy?"}
    D -- Không --> E["Hủy PENDING, giữ phương thức cũ"]
    D -- Có --> F["Kích hoạt phương thức mới"]
    F --> G["Thử xác thực bằng phương thức mới"]
    G --> H{"Đã hoạt động và còn phương án dự phòng?"}
    H -- Không --> I["Dừng, điều tra trước khi xóa"]
    H -- Có --> J["Thu hồi phương thức cũ"]
    J --> K["Kiểm tra phiên, thông báo, audit"]
```

**Vì sao không gỡ trước?** Nếu phương thức mới chưa hoạt động hoặc bị ràng buộc sai, người dùng có thể tự khóa tài khoản, phải dùng recovery, làm tăng nguy cơ và chi phí hỗ trợ.

### 8.1. Khoảng thời gian hai phương thức cùng ACTIVE

Trong giai đoạn chuyển tiếp, hai authenticators có thể cùng hoạt động. Điều này giúp tránh gián đoạn nhưng cũng tăng số credential có thể dùng để đăng nhập. Cần:

- Giữ thời gian chuyển tiếp phù hợp với chính sách.
- Hiển thị rõ tên/loại, thời điểm đăng ký, lần dùng cuối để người dùng nhận diện.
- Yêu cầu xác thực lại thích hợp khi xóa yếu tố cũ.
- Thu hồi sớm phương thức cũ khi đã xác minh cái mới và người dùng xác nhận.
- Không để các seeds hoặc recovery methods “tạm thời” tồn tại vô hạn.

**Ngoại lệ quan trọng:** nếu phương thức cũ **đang bị nghi xâm nhập**, không nên giữ ACTIVE chỉ để hoàn thành thứ tự “thêm trước, gỡ sau”. Cần tạm ngưng/thu hồi khẩn cấp theo runbook và chuyển sang quy trình phục hồi an toàn.

## 9. Khi mất một yếu tố hoặc mất tất cả: recovery không phải đăng ký thông thường

### 9.1. Mất một thiết bị nhưng còn authenticator khác

Nếu tài khoản đã đăng ký **hai khóa độc lập** hoặc có authenticator dự phòng phù hợp, người dùng có thể:

1. Xác thực bằng authenticator còn sử dụng được.
2. Báo mất và **thu hồi** credential của thiết bị cũ.
3. Thêm phương thức thay thế, xác minh trước khi kích hoạt.
4. Xem xét các phiên/thiết bị liên quan và thu hồi phiên nghi ngờ.
5. Nhận thông báo và kiểm tra bảo vệ tài khoản.

Đừng để màn hình quản lý chỉ **ẩn khóa bị mất** mà verifier vẫn tiếp tục chấp nhận assertion của credential đó.

### 9.2. Mất toàn bộ yếu tố đã đăng ký

Khi không còn phương thức nào để xác thực lại, hệ thống không thể đòi bằng chứng **không còn khả năng xuất trình**. Phải chuyển sang **account recovery được thiết kế trước**, có mức rủi ro và bảo đảm rõ ràng:

- **Recovery code** đã phát trước, đủ mạnh, được kiểm tra một lần, giới hạn thử và lưu an toàn.
- **Recovery contact/method** được đăng ký, xác minh và bảo vệ trước sự cố theo chính sách thích hợp.
- **Quy trình hỗ trợ có kiểm soát** cho trường hợp không còn bằng chứng tự phục hồi: xác minh người yêu cầu theo chuẩn của tổ chức, hạn chế thẩm quyền, ghi log và phê duyệt khi cần.
- **Tạm hạn chế chức năng nhạy cảm** cho tới khi credential mới được gắn và kiểm tra, nếu chính sách/rủi ro yêu cầu.

Không có một “mật khẩu thần kỳ” để thay tất cả yếu tố. Việc tự động **tắt MFA khi người dùng bấm “Tôi mất điện thoại”** hoặc chỉ dựa vào thông tin có thể tra cứu là một đường vòng nguy hiểm.

### 9.3. Một luồng recovery có thể gồm những giai đoạn nào?

```text
Người dùng báo mất authenticator
          |
          v
Đối chiếu tài khoản và tình trạng nghi xâm nhập
          |
          v
Chọn recovery method đã phê duyệt
          |
          v
Xác minh bằng chứng recovery + giới hạn thử/phê duyệt
          |
          v
Tạo quyền khôi phục NGẮN HẠN, chỉ cho đăng ký lại
          |
          v
Đăng ký và kiểm tra credential mới
          |
          v
Thu hồi credential cũ + đánh giá thu hồi phiên
          |
          v
Thông báo, audit, khôi phục quyền theo chính sách
```

Đặc biệt, một **recovery session** không nhất thiết nên có **toàn bộ quyền tài khoản**. Nó có thể chỉ cho phép gắn phương thức mới; quyền nhạy cảm được mở sau khi quá trình xác thực bình thường được tái lập.

### 9.4. Câu hỏi bảo mật và email có đủ không?

Các câu hỏi như “Tên trường học đầu tiên?”, “Ngày sinh?” thường có câu trả lời đoán hoặc tìm được; không nên coi chúng là MFA hay bằng chứng mạnh để thay khóa bảo mật. Email có thể là kênh liên lạc/phục hồi theo chính sách nhưng **không tự có cùng mức bảo đảm** với một authenticator chống phishing, nhất là khi email đã bị chiếm hoặc cũng phụ thuộc cùng mật khẩu.

Khi một tổ chức đặt mục tiêu assurance cao, recovery phải được thiết kế cụ thể theo mục tiêu đó; không được suy “người mở được email tức là chủ tài khoản” trong mọi trường hợp.

## 10. Gỡ bỏ yếu tố: giảm bề mặt rủi ro mà không khóa nhầm người dùng

Gỡ một yếu tố cũng nhạy cảm như thêm vì nó có thể **hạ mức bảo vệ của các lần đăng nhập sau**. Trước khi cho gỡ, verifier cần:

1. Kiểm tra chủ thể và **reauthentication/step-up** phù hợp.
2. Kiểm tra credential cần xóa **thực sự thuộc tài khoản** và trạng thái hiện hành.
3. Xác định sau xóa còn phương thức nào đủ đáp ứng **chính sách bắt buộc**.
4. Nếu đang xóa **yếu tố cuối cùng**, chặn thao tác thường hoặc chuyển sang quy trình đặc biệt được phê duyệt; không để tài khoản nhạy cảm tự động trở thành single-factor.
5. Commit thu hồi ở **backend có thẩm quyền**; không chỉ xóa một dòng hiển thị trên UI.
6. Ghi audit và gửi thông báo qua kênh đã có từ trước.
7. Xem xét thu hồi phiên/token tạo trước thao tác, đặc biệt nếu yếu tố bị lộ.

### 10.1. Tránh khóa nhầm tài khoản

Chính sách “phải còn ít nhất hai authenticators” có thể là một biện pháp vận hành hữu ích, nhưng **không đồng nghĩa** “phải có hai loại yếu tố” và không áp dụng cứng nhắc cho mọi người dùng. Một multi-factor authenticator có thể cung cấp hai loại yếu tố trong một phương thức; ngược lại hai TOTP apps chia sẻ cùng seed không phải hai bí mật độc lập.

Chính sách cần quy định:

- Yêu cầu **mức xác thực** sau thay đổi.
- Yêu cầu **phương án dự phòng/recovery** khả thi và an toàn.
- Quy tắc đối với **tài khoản đặc quyền** hoặc khu vực có hạn chế thiết bị.
- Kênh hỗ trợ cho người dùng có nhu cầu tiếp cận hoặc không thể dùng một loại authenticator nhất định.

### 10.2. Xóa trong ứng dụng khác với thu hồi tại verifier

Gỡ passkey khỏi một thiết bị **không tự xóa public key tại RP**; nếu có bản sao đồng bộ trên thiết bị khác, credential đó vẫn có thể được sử dụng. Để thu hồi **quyền đăng nhập vào tài khoản**, RP phải vô hiệu credential ID tương ứng ở phía mình.

Ngược lại, xóa credential trong danh sách RP **không nhất thiết xóa private key khỏi mọi thiết bị**; điều quan trọng là RP **từ chối các assertion tương lai** với credential đã thu hồi.

Với TOTP, xóa ứng dụng trên một điện thoại không làm seed phía verifier vô hiệu. Việc thu hồi phải ngăn seed còn bản sao ở nơi khác xác thực thành công.

## 11. Chọn yêu cầu xác thực phù hợp theo thao tác và rủi ro

Bảng sau là **chính sách tham khảo**; mức bảo đảm và phương thức cụ thể cần được tổ chức lựa chọn theo loại tài khoản, tài nguyên và tiêu chuẩn đang áp dụng.

| Tình huống | Bằng chứng phù hợp trước thay đổi | Hành động bổ sung |
| --- | --- | --- |
| Thêm phương thức dự phòng khi còn khóa mạnh | **Reauthentication** bằng authenticator đã đăng ký, đủ mới và đạt policy | Xác minh phương thức mới, thông báo |
| Thay điện thoại khi còn điện thoại cũ | Dùng phương thức cũ và kiểm tra quyền thay đổi | Thêm và thử mới trước khi thu hồi cũ |
| Gỡ một phương thức không còn cần | Xác thực lại, kiểm tra chính sách tối thiểu sau xóa | Audit, đánh giá phiên và phương thức dự phòng |
| Gỡ **yếu tố cuối** của tài khoản yêu cầu MFA | Không cho gỡ bằng luồng thường nếu hạ dưới policy | Chuyển quy trình có phê duyệt/khôi phục phù hợp |
| Mất một khóa nhưng còn khóa dự phòng | Xác thực bằng khóa dự phòng hợp lệ | Thu hồi khóa mất, thêm khóa mới |
| Mất toàn bộ authenticator | **Recovery** đã định nghĩa, bảo vệ tương xứng | Quyền khôi phục hạn chế, kiểm tra mới, audit |
| Thay yếu tố tài khoản quản trị | Phương thức mạnh, còn mới; chính sách có thể đòi phê duyệt bổ sung | Thông báo độc lập, giám sát và giới hạn thao tác |
| Nghi credential/phiên đã bị chiếm | Không tin một phiên cũ là đủ xác thực lại | Khoanh vùng, thu hồi phiên/yếu tố và kiểm tra chủ thể |
| Thay số điện thoại nhận SMS | Xác minh chủ tài khoản bằng phương thức **hiện có đáng tin** | Đồng thời xác minh quyền kiểm soát số mới; xem xét SIM swap |
| Nhân viên rời tổ chức | Thẩm quyền quản trị được xác minh theo quy trình nhân sự | Thu hồi credential/quyền/phiên; không phụ thuộc thiết bị cá nhân |

### 11.1. AAL không phải một công tắc “đã bật MFA”

NIST SP 800-63B-4 có các mức **AAL1, AAL2, AAL3** với yêu cầu về loại bằng chứng, authenticator và giao thức. Việc một tài khoản **đã đăng ký** MFA không có nghĩa phiên hiện tại **đã xác thực** ở AAL2.

Quyết định thay yếu tố nên đánh giá **assurance đã đạt**, thời điểm và phương thức xác thực, không chỉ tồn tại một cờ `mfa_enabled`. Với SSO, các thông tin như thời điểm hoặc phương thức xác thực có thể được IdP truyền tới RP nếu giao thức và các bên quy định rõ; RP vẫn phải **tự thực thi** chính sách cho thao tác nhạy cảm.

### 11.2. Tín hiệu rủi ro không thể thay thế authenticator

IP quen thuộc, dấu vân tay trình duyệt, “thiết bị đã tin cậy”, vị trí thường dùng hoặc thời gian đăng nhập có thể hỗ trợ **chấm rủi ro**. Chúng không tự chứng minh yếu tố **sở hữu** hoặc **sinh trắc**.

Một lần xóa khóa bảo mật từ “IP công ty” vẫn cần bằng chứng xác thực phù hợp. Trong các vụ chiếm quyền endpoint, chính thiết bị bị kiểm soát có thể giữ **đủ tín hiệu quen thuộc** khiến risk score thấp.

## 12. Recovery codes, phương thức dự phòng và khả năng truy cập

Một chiến lược vòng đời tốt không chỉ bảo vệ khỏi tấn công mà còn tránh **khóa vĩnh viễn người dùng hợp lệ**.

### 12.1. Recovery codes có vị trí nào?

Recovery codes thường là tập mã **sinh ngẫu nhiên, dùng một lần**, được phát khi người dùng còn truy cập hợp lệ. Để bảo vệ chúng:

- Mỗi mã chỉ được chấp nhận **một lần**, kể cả các yêu cầu đồng thời.
- Giới hạn thử sai, thời hạn/tình trạng thu hồi theo chính sách.
- Lưu phần kiểm chứng có bảo vệ; không ghi mã rõ trong log và không đưa vào ảnh chụp hỗ trợ.
- Cho tạo mới/vô hiệu bộ cũ sau khi xác thực phù hợp.
- Thông báo khi mã được sử dụng, đặc biệt nếu dùng để thêm authenticator mới.
- Khuyên lưu mã tách biệt với thiết bị và mật khẩu chính.

Một recovery code **không tự trở thành yếu tố sở hữu** chỉ vì được in ra giấy. Nó là **cơ chế khôi phục được kiểm soát**, có mức rủi ro riêng.

### 12.2. Dự phòng phù hợp hơn “giữ cùng seed ở mọi nơi”

Nếu được, nên chuẩn bị **authenticator dự phòng độc lập** trước sự cố, ví dụ một khóa bảo mật khác đã đăng ký riêng. Tuy nhiên thiết kế phải cân nhắc chi phí, thiết bị hỗ trợ, người dùng không thể dùng sinh trắc, khả năng làm việc ngoại tuyến và môi trường quản lý thiết bị.

Passkey đồng bộ có thể giảm nguy cơ bị khóa khi mất một thiết bị, nhưng **làm xuất hiện ranh giới tin cậy với hệ sinh thái đồng bộ và quy trình khôi phục của nó**. Không mặc định một passkey đồng bộ chỉ nằm trên một phần cứng không xuất được, hoặc việc đổi điện thoại luôn cần RP đăng ký credential mới.

### 12.3. Tính tiếp cận là một yêu cầu bảo mật

Người dùng có thể bị mất thiết bị, không có smartphone, hạn chế vận động hoặc không thể dùng một loại sinh trắc. Cần cung cấp **phương án xác thực và recovery thay thế nhưng vẫn đủ bảo đảm**, thay vì tạo ngoại lệ “hỏi vài câu thông tin cá nhân rồi tắt MFA”.

Một phương thức quá khó sử dụng có thể khiến người dùng lưu secrets không an toàn hoặc tìm đường vòng; trải nghiệm và mức bảo đảm phải được thiết kế cùng nhau.

## 13. Ranh giới phiên, SSO và yêu cầu đồng thời

### 13.1. Thay credential có thể cần xử lý cả phiên

Thông tin vòng đời liên quan nhưng khác nhau:

- **Credential** cho phép tạo bằng chứng xác thực trong lần đăng nhập sau.
- **Session cookie/token** cho phép tiếp tục quyền truy cập đã được cấp.
- **Refresh token** có thể cấp access token mới mà không yêu cầu người dùng đăng nhập lại ngay.
- **Phiên IdP** và **phiên ứng dụng RP** có thể có thời hạn/thu hồi khác nhau.

Khi khóa bảo mật bị mất, **thu hồi credential cũ** chặn assertion mới nhưng **không tự kết thúc mọi session trước đó**. Theo mức rủi ro, tổ chức cần thu hồi phiên, refresh tokens hoặc buộc reauthentication. Với SSO, cần phối hợp IdP/RP theo cơ chế được hỗ trợ, không giả định logout IdP tự thu hồi mọi phiên ứng dụng tức thì.

### 13.2. API và mobile không được bỏ qua chính sách

Nếu website yêu cầu step-up để xóa authenticator nhưng **API của ứng dụng di động** cho xóa chỉ bằng session ID, chính sách đã bị bypass. Backend cần thực thi cùng điều kiện bảo đảm trên **mọi client**: web, mobile, quản trị viên, đối tác và luồng tự động được cấp thẩm quyền.

Tài khoản máy-máy cần cơ chế workload identity và quyền riêng, không áp dụng máy móc MFA tương tác của con người. Nhưng service account cũng không được có quyền sửa MFA của người dùng mà không có thẩm quyền và kiểm toán tương xứng.

### 13.3. Đồng thời và TOCTOU khi thêm/xóa

Hai yêu cầu có thể đến gần đồng thời:

1. Request A thêm một khóa mới.
2. Request B xóa khóa cuối cùng.
3. Cả hai cùng đọc số phương thức ACTIVE trước khi bên nào cập nhật.
4. Nếu xử lý không nhất quán, tài khoản có thể còn **không phương thức hợp lệ**, hoặc khóa mới được thêm sau khi quyền đã bị thu hồi.

Một thiết kế đúng phải kiểm tra **trạng thái hiện hành** và cam kết kết quả theo thao tác cập nhật **nguyên tử/transaction** ở nguồn có thẩm quyền. Sau commit, chính sách tài khoản vẫn phải đúng: không có credential trùng trái phép, không giảm dưới mức bắt buộc và không kích hoạt một yêu cầu đã hết hạn.

```text
Nhận yêu cầu thay đổi yếu tố
    -> kiểm tra trạng thái tài khoản + xác thực lại hiện hành
    -> kiểm tra challenge/yêu cầu còn hạn và đúng mục đích
    -> khóa/cập nhật có điều kiện tập credential của tài khoản
    -> xác minh bất biến về số/phương thức và mức bảo đảm
    -> commit thay đổi
    -> sau commit: thông báo, audit, cập nhật phiên theo policy
```

Đây là **giả mã kiến trúc**, không phải lệnh triển khai của một hệ quản trị dữ liệu cụ thể. Không giữ transaction mở trong lúc chờ người dùng quét QR, nhập PIN, nhận SMS hoặc gọi hệ thống ngoài; hãy dùng trạng thái PENDING và chỉ commit binding sau khi tất cả điều kiện hoàn tất.

## 14. Mô hình đe dọa và kiểm soát phòng thủ

| Kịch bản | Sai lệch ở đâu? | Kiểm soát trọng yếu |
| --- | --- | --- |
| Kẻ có mật khẩu thêm khóa FIDO của mình | Luồng thêm không đòi bằng chứng đủ mạnh | Reauthentication/step-up, bảo vệ binding |
| Kẻ có cookie phiên cũ xóa MFA | Tin session đã đăng nhập là đủ quyền | Kiểm tra tuổi và assurance, thực thi backend |
| Chiếm email recovery rồi thay toàn bộ yếu tố | Đường recovery yếu hơn đăng nhập chính | Recovery có bảo đảm phù hợp, kiểm tra độc lập và audit |
| SIM swap rồi đổi số nhận mã | Tin quyền nhận SMS là quyền kiểm soát tài khoản | Xác minh bằng phương thức hiện có, đánh giá rủi ro PSTN |
| Help desk bị lừa reset khóa | Social engineering ở quy trình hỗ trợ | Phân quyền, xác minh người yêu cầu, phê duyệt, audit |
| QR TOTP hoặc seed bị lộ trong giai đoạn setup | Lộ secret provisioning | Phạm vi hiển thị ngắn, không log, hủy seed chưa kích hoạt |
| Khóa bị xóa trên UI nhưng RP vẫn chấp nhận | Thu hồi chỉ ở frontend hoặc cache chậm | Revocation ở verifier, kiểm thử nhiều instances |
| Passkey bị xóa trên máy nhưng còn bản sao đồng bộ | Nhầm xóa thiết bị với thu hồi credential | RP thu hồi credential ID, hướng dẫn phạm vi đồng bộ |
| Đồng thời xóa cuối và thêm mới | Race/TOCTOU | Kiểm tra bất biến trong transaction hoặc cập nhật điều kiện |
| Tạo tài khoản xong cấp quyền nhạy cảm trước khi hoàn tất MFA | Enrollment chưa có điều kiện hoàn tất | Trạng thái onboarding, chặn quyền trước ACTIVE |
| API phụ cho thêm yếu tố không step-up | Policy chỉ đặt tại UI chính | Policy tập trung phía tin cậy trên mọi luồng |
| Nhân viên rời công ty nhưng còn app token | Chỉ xóa credential mà không rà phiên/quyền | Thu hồi tập trung, phối hợp IdP/RP, audit |

### 14.1. Phòng thủ không chỉ là “gửi email thông báo”

Thông báo thay đổi rất hữu ích để phát hiện nhưng **không phải biện pháp thay thế xác thực lại**. Một thông báo có thể bị bỏ lỡ hoặc đến hộp thư đã bị chiếm. Hệ thống cần **ngăn hành động trái phép trước khi commit**, sau đó dùng thông báo và nhật ký để phát hiện, phản ứng và phục hồi.

### 14.2. Thời gian chờ và phê duyệt có ích khi nào?

Với tài khoản có quyền cao hoặc tình huống rủi ro, chính sách có thể đặt **cooling-off period**, yêu cầu phê duyệt bổ sung hoặc tạm hạn chế giao dịch nhạy cảm sau khi thay yếu tố. Tuy nhiên:

- Thời gian chờ không thể thay thế **kiểm tra chủ thể được phép**.
- Khi khóa đã bị lộ, việc thu hồi khẩn cấp phải không bị trì hoãn vô lý.
- Thông báo/giải quyết tranh chấp phải có kênh đủ tin cậy.
- Cần xác định rõ tác động tới khả năng truy cập và vận hành liên tục.

## 15. Ma trận kiểm thử vòng đời yếu tố

Các ca sau áp dụng cho **tài khoản lab/staging được ủy quyền**, dữ liệu giả và authenticator thử nghiệm. Chỉ kiểm thử các tình huống mất thiết bị, hồi phục và thay đổi quyền trong môi trường được phép; không thu thập mã hoặc thông tin sinh trắc thật của người khác.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **E1** | Người dùng đủ quyền thêm credential mới | Binding chỉ ACTIVE sau khi xác minh credential và commit |
| **E2** | Chỉ có mật khẩu, policy đòi step-up để thêm | Từ chối hoặc yêu cầu phương thức phù hợp |
| **E3** | Session hợp lệ nhưng xác thực quá cũ | Yêu cầu reauthentication trước thao tác nhạy cảm |
| **E4** | WebAuthn registration có challenge/origin không hợp lệ | Không lưu public key thành ACTIVE |
| **E5** | TOTP seed chưa xác nhận mã hợp lệ | Giữ PENDING/hủy khi hết hạn, không dùng đăng nhập |
| **E6** | OTP xác minh phương thức mới từ sai tài khoản hoặc sai mục đích | Không ràng buộc vào tài khoản đang thao tác |
| **E7** | Request đăng ký đã hết hạn hoặc bị dùng lại | Không tạo binding mới |
| **E8** | Hai requests cạnh tranh thêm credential trùng | Không tạo trùng trái phép; trạng thái nhất quán |
| **R1** | Thay yếu tố khi còn thiết bị cũ | Có thể thêm/thử mới rồi thu hồi cũ mà không mất quyền |
| **R2** | Thu hồi thiết bị đã mất | Verifier không chấp nhận credential cũ cho đăng nhập mới |
| **R3** | Người dùng mất toàn bộ authenticator | Recovery được bảo vệ; không tự tắt MFA chỉ bằng một click |
| **R4** | Recovery code test đã được sử dụng | Không chấp nhận lần thứ hai |
| **D1** | Xóa một authenticator khi còn phương thức đáp ứng policy | Chỉ xóa sau reauthentication và kiểm tra đúng tài khoản |
| **D2** | Xóa authenticator cuối, policy yêu cầu MFA | Từ chối ở luồng thường hoặc chuyển quy trình đặc biệt |
| **D3** | Hai yêu cầu thêm/xóa gần đồng thời | Không vi phạm bất biến sau commit |
| **D4** | Xóa trên UI nhưng gửi assertion credential đã thu hồi | Backend từ chối |
| **S1** | Mất thiết bị và có session/refresh token đang hoạt động | Thu hồi hoặc tái đánh giá phiên theo risk policy |
| **S2** | Thêm yếu tố qua API/mobile/SSO | Chính sách assurance và quyền thống nhất ở backend |
| **N1** | Thêm/xóa yếu tố hoàn tất | Audit và thông báo phát hành đúng, không lộ secret |
| **N2** | Đổi phương thức có cảnh báo rủi ro nghiêm trọng | Kiểm soát bổ sung/hold/deny theo chính sách, không auto-approve |

**Cách chấm PASS:** kiểm tra **kết quả API/response**, **tập credential ACTIVE thực tế**, **trạng thái challenge**, **phiên còn dùng được hay không**, **sự kiện audit** và thông báo. Chỉ thấy giao diện hiện “Đã xóa” chưa đủ chứng minh verifier thật sự từ chối khóa.

### 15.1. Bằng chứng kiểm thử nên lưu

- Phiên bản chính sách, tài khoản test và quyền tại thời điểm kiểm thử.
- Loại authenticator, định danh credential được ẩn bớt, trạng thái trước/sau.
- Phương thức và thời điểm reauthentication, mức assurance đã xác minh.
- ID yêu cầu đăng ký, kết quả kiểm tra challenge và ràng buộc tài khoản.
- Trạng thái phiên/token sau thay đổi; có ngoại lệ/approval hay không.
- Kết quả thông báo/audit và các lỗi do cạnh tranh trạng thái.

**Không lưu** OTP còn hiệu lực, recovery code, seed TOTP, private key, PIN, mẫu sinh trắc hoặc session cookie ở dạng rõ.

## 16. Vận hành, giám sát và xử lý sự cố

### 16.1. Sự kiện đáng theo dõi

| Tín hiệu | Nguy cơ có thể có | Cách phản ứng |
| --- | --- | --- |
| Nhiều lần thử thêm authenticator sau đăng nhập lạ | Có thể chiếm mật khẩu/phiên | Step-up, giới hạn thử, xác minh hoạt động |
| Thêm phương thức mới rồi xóa tất cả phương thức cũ | Có thể chuyển quyền tài khoản trái phép | Cảnh báo mức cao, kiểm tra ràng buộc và chủ tài khoản |
| Thay recovery email/số điện thoại rồi đăng ký lại yếu tố | Có thể lạm dụng recovery | Tăng bảo vệ, xem lại chuỗi sự kiện |
| Help desk reset MFA nhiều lần hoặc ngoài giờ | Lạm dụng quyền nội bộ hoặc social engineering | Kiểm toán, xác minh phê duyệt và tính hợp lệ |
| Credential thu hồi vẫn được dùng thành công | Lỗi thu hồi/đồng bộ verifier | Khoanh vùng, thu hồi phiên, sửa nhất quán |
| Nhiều người dùng bị khóa sau luồng thay điện thoại | UX hoặc logic trình tự sai | Kiểm tra quy trình thêm trước/xóa sau, recovery |
| Tăng thất bại khi đăng ký TOTP/passkey | Lỗi client, time skew, tương thích hoặc cấu hình policy | Điều tra môi trường, hướng dẫn người dùng |

### 16.2. Khi nghi có authenticator được đăng ký trái phép

1. **Khoanh vùng** tài khoản, credential mới, yêu cầu đăng ký, các phiên liên quan.
2. **Ngăn truy cập tiếp** bằng cách tạm ngưng hoặc thu hồi credential nghi ngờ; hạn chế thay đổi khác theo chính sách.
3. **Xác minh chủ tài khoản** qua phương thức đáng tin hoặc recovery được phê duyệt.
4. **Đánh giá phiên/token** đã cấp bằng credential nghi ngờ và thu hồi nếu cần.
5. **Rà lịch sử** thay yếu tố, thay recovery, cấp token và các thao tác nhạy cảm đã thực hiện.
6. **Khôi phục** tập authenticator hợp lệ; tạo phương thức dự phòng phù hợp.
7. **Sửa nguyên nhân**: thiếu reauthentication, kênh help desk yếu, API bypass hoặc race condition.
8. **Thông báo và theo dõi** theo chính sách, không cung cấp thông tin đủ để giả mạo recovery.

**Đổi mật khẩu một mình chưa đủ** nếu credential trái phép vẫn ACTIVE hoặc phiên được cấp trước đó còn hiệu lực. Điều tra phải xét **credential store, session store và các quyền liên quan**.

## 17. Bài tập tình huống

### Bài tập 1 — Thêm khóa qua phiên cũ

Ứng dụng cho người dùng có cookie phiên 30 ngày thêm passkey mới mà không yêu cầu xác thực lại. Hãy xác định giả định tin cậy nguy hiểm và sửa luồng theo hai bước: **xác minh quyền được thêm** và **xác minh credential mới**.

### Bài tập 2 — Chuyển điện thoại khi còn máy cũ

Một người dùng có TOTP trên điện thoại cũ và muốn dùng điện thoại mới. Hãy thiết kế thứ tự thêm/xác minh/thử/thu hồi. Giải thích vì sao không xóa seed cũ trước khi kiểm tra thiết bị mới, trừ trường hợp nghi seed đã lộ.

### Bài tập 3 — Mất tất cả authenticator

Người dùng mất cả hai khóa bảo mật và không có recovery code. Thiết kế quy trình giúp họ lấy lại tài khoản **mà không chỉ dựa vào ngày sinh hoặc lời yêu cầu qua email**. Giải thích quyền hạn nào của recovery session nên bị giới hạn.

### Bài tập 4 — Gỡ yếu tố cuối

Một tài khoản đặc quyền yêu cầu MFA nhưng có yêu cầu xóa khóa duy nhất. Nêu các điều kiện không được phép chấp nhận, cách tạo phương thức dự phòng hoặc chuyển recovery, và các sự kiện phải được ghi nhận.

### Bài tập 5 — Passkey đã đồng bộ

Một người xóa passkey trên điện thoại A nhưng passkey vẫn có trên thiết bị B. RP vẫn cho đăng nhập. Đây có phải lỗi thu hồi không? Phân biệt **xóa cục bộ**, **đồng bộ credential** và **thu hồi tại RP**.

### Bài tập 6 — SIM swap và kênh mới

Một người vừa kiểm soát số điện thoại mới yêu cầu dùng mã SMS gửi tới số đó để xóa khóa FIDO cũ. Hãy giải thích vì sao xác minh số mới **không chứng minh quyền quản lý tài khoản cũ**.

### Bài tập 7 — Race condition trong quản lý yếu tố

Hai requests đồng thời: một yêu cầu xóa khóa cuối, một yêu cầu thêm khóa mới. Cả hai đọc trạng thái cũ rồi commit độc lập. Hãy đề xuất các bất biến cần giữ và cách xác minh trong transaction/conditional update.

### Bài tập 8 — SSO và thu hồi

Tài khoản nhân viên bị thu hồi credential ở IdP sau khi mất thiết bị, nhưng một ứng dụng RP vẫn còn phiên hoạt động. Hãy mô tả những cơ chế phối hợp và câu hỏi kiểm tra cần có để tránh giả định “xóa khóa = đã đăng xuất mọi nơi”.

### Câu hỏi tự đánh giá

1. Vì sao thay đổi authenticator có thể nguy hiểm ngang với đăng nhập?
2. Hai điều kiện tách biệt khi **thêm phương thức mới** là gì?
3. Vì sao một phiên hợp lệ nhưng quá cũ có thể không đủ để xóa yếu tố?
4. Phân biệt **đăng ký lần đầu** và **thêm authenticator cho tài khoản đã tồn tại**.
5. Vì sao việc nhận mã SMS ở số mới không chứng minh quyền sở hữu tài khoản cũ?
6. Khi nào dùng quy trình recovery thay vì reauthentication thông thường?
7. Vì sao không nên xóa phương thức cũ trước khi xác minh cái mới?
8. Xóa passkey khỏi một thiết bị có thu hồi quyền xác thực ở RP không?
9. Có thể mất toàn bộ MFA dù “còn một ứng dụng TOTP” trong trường hợp nào?
10. Vì sao phải kiểm tra state sau commit khi có hai requests thêm/xóa đồng thời?
11. Thu hồi credential có tự kết thúc session/refresh token cũ không?
12. Một recovery code đã dùng có được chấp nhận lần thứ hai không?

## 18. Gợi ý đáp án và tiêu chí đánh giá

**Bài 1:** Cookie 30 ngày có thể bị chiếm và không chứng minh người dùng vừa xác thực ở mức phù hợp. Cần reauthentication/step-up với phương thức hiện có trước khi cấp enrollment request, rồi xác minh WebAuthn registration/challenge và ràng buộc đúng tài khoản.

**Bài 2:** Dùng TOTP cũ để xác thực lại → cấp seed mới trong luồng bảo vệ → nhập mã từ ứng dụng mới để xác minh → thử đăng nhập → thu hồi seed cũ → thông báo/audit. Nếu seed cũ đã bị lộ, ưu tiên thu hồi và chuyển quy trình phục hồi thay vì giữ hoạt động.

**Bài 3:** Đây là **account recovery**, không phải đăng ký thông thường. Tổ chức cần kiểm tra theo phương pháp được phê duyệt và mức rủi ro, có thể kết hợp xác minh chủ tài khoản và quy trình hỗ trợ/approval; recovery session chỉ nên cho phép tái ràng buộc authenticator trong thời hạn ngắn.

**Bài 4:** Không cho phép thao tác thường làm tài khoản quản trị giảm dưới policy. Cần đăng ký phương thức thay thế hoặc recovery/ngoại lệ được kiểm soát; ghi nhận xác thực lại, phê duyệt nếu áp dụng, credential bị xóa và xử lý session.

**Bài 5:** Chưa chắc là lỗi vì xóa trên A không đồng nghĩa thu hồi credential trên RP và có thể còn bản đồng bộ trên B. Nếu mục tiêu là **chặn đăng nhập với credential đó**, phải thu hồi tại RP.

**Bài 6:** Mã SMS chứng minh quyền nhận trên **số mới**, không chứng minh quyền thay yếu tố của **tài khoản hiện hữu**. Trước khi thay, phải xác minh chủ tài khoản qua phương thức đáng tin hoặc recovery có bảo vệ.

**Bài 7:** Cần đảm bảo mọi credential ACTIVE đều được ràng buộc đúng account và tập còn lại đáp ứng chính sách; không cho hai transaction quan sát dữ liệu cũ rồi cùng commit trái quy tắc. Dùng transaction/conditional update phù hợp và kiểm tra trạng thái cuối.

**Bài 8:** Credential tại IdP và session tại RP là các đối tượng khác nhau. Cần đánh giá cơ chế revocation/logout, thời hạn phiên, token còn dùng, step-up và quyền của ứng dụng. Không giả định chỉ xóa authenticator đã thu hồi mọi quyền hiện có.

**Một bài làm đạt yêu cầu** phải xác định được *chủ thể có quyền, bằng chứng đủ mạnh, trạng thái yếu tố mới và cũ, thời điểm commit, tình trạng phiên và recovery*. Chỉ nói “gửi OTP là xong” không đủ để bảo vệ thao tác thay phương thức MFA.

## 19. Kết luận

Quản trị vòng đời MFA không chỉ là cho người dùng bấm **Thêm**, **Thay thế** hoặc **Xóa** một mục trong cài đặt. Mỗi hành động thay đổi **ai có thể chứng minh quyền truy cập tài khoản trong tương lai**. Vì vậy, hệ thống phải phân biệt **xác thực lại chủ thể có quyền** với **chứng minh quyền kiểm soát phương thức mới**, đồng thời bảo vệ mọi thao tác thu hồi bằng chính sách phù hợp.

Khi người dùng còn phương thức cũ, luồng an toàn thường là **xác thực lại → thêm và kiểm tra phương thức mới → thu hồi phương thức cũ → xác minh hậu trạng thái**. Khi người dùng mất toàn bộ yếu tố, phải áp dụng **recovery được thiết kế riêng**, không hạ MFA bằng một liên kết hoặc câu hỏi yếu. Với thiết bị đã mất hoặc nghi bị chiếm, cần thu hồi credential và **đánh giá cả các phiên/token**.

Ba điều phải giữ xuyên suốt: **binding đúng người**, **không có đường vòng có mức bảo vệ thấp hơn chính sách** và **thu hồi có hiệu lực thực sự**. Đó là nền tảng để MFA vừa chống chiếm tài khoản vừa đủ khả năng khôi phục cho người dùng hợp lệ.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): quản lý authenticator, ràng buộc, recovery, mức bảo đảm.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): loại authenticator, kích hoạt cục bộ và yêu cầu verifier.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL và các yêu cầu xác thực tương ứng.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): quản lý, thay phương thức MFA, recovery và phòng chống bypass.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication và quản lý tài khoản.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): nguyên tắc khôi phục an toàn, kiểm soát mã và kênh liên lạc.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): quản lý session, timeout, rotation và thu hồi.
- [W3C — Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/): đăng ký và xác minh credentials WebAuthn.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkey, bảo vệ credential và trải nghiệm đa thiết bị.
