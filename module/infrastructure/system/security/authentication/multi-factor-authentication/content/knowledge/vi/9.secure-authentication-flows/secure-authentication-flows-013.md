# Chỉ cấp quyền đầy đủ sau khi xác minh được bằng chứng MFA hợp lệ

## 1. Một mã đúng chưa chắc đã đủ để cấp quyền

Một dịch vụ yêu cầu mật khẩu và mã xác thực dùng một lần (OTP). Sau khi kiểm tra mật khẩu, nó tạo cookie đăng nhập rồi hiển thị trang nhập OTP. Người dùng chưa điền mã, nhưng một API riêng tư chỉ kiểm tra cookie đã tồn tại và trả dữ liệu tài khoản. Trên giao diện có vẻ MFA đang hoạt động; thực tế, **quyền đã được cấp trước khi có bằng chứng MFA hợp lệ**.

Ở tình huống khác, một mã OTP đúng nhưng được tạo cho **tài khoản B** lại hoàn tất yêu cầu xác thực của **tài khoản A**, do dịch vụ nhận `account_id` từ dữ liệu người dùng gửi lên mà không đối chiếu phiên đang chờ. Cũng có hệ thống chấp nhận **cùng mã hai lần** trên các máy xác minh khác nhau. Những lỗi này cho thấy kiểm tra một chuỗi mã có đúng định dạng hoặc khớp thuật toán **chưa phải là kết thúc một giao dịch xác thực an toàn**.

Trong chương **Thiết kế luồng xác thực an toàn**, bài học này tập trung vào **ranh giới quyết định cấp quyền**: chỉ khi máy chủ xác minh đủ bằng chứng về authenticator, tài khoản, giao dịch, thời điểm và mức bảo đảm, nó mới được tạo phiên có quyền tương ứng. Đây là kiến thức **bảo mật xác thực đa yếu tố (MFA) nói chung**, không phụ thuộc ngôn ngữ lập trình, framework hoặc nhà cung cấp cụ thể.

Sau bài, người học có thể: xác định thế nào là bằng chứng MFA hợp lệ; thiết kế cổng cấp phiên bảo đảm (*authorization gate*); bảo vệ trạng thái xác thực một phần; ngăn replay, tráo tài khoản, đua đồng thời và nâng quyền sớm; phân biệt bằng chứng xác thực với quyền nghiệp vụ; và kiểm thử các trường hợp cố ý vượt MFA.

## 2. Phải phân biệt bốn điều: đăng ký, kiểm chứng, mức bảo đảm và quyền

| Điều kiện | Nó chứng minh điều gì? | Nó **không** chứng minh điều gì? |
|---|---|---|
| **Tài khoản đã bật MFA** | Có chính sách hoặc authenticator đã đăng ký | Lần đăng nhập hiện tại đã vượt MFA |
| **Mật khẩu hợp lệ** | Một bằng chứng thuộc loại *điều biết* đã được xác minh | Người đăng nhập đã hoàn thành MFA cần thiết |
| **Bằng chứng MFA hợp lệ** | Verifier đã kiểm chứng yếu tố/giao thức cần thiết trong một giao dịch đúng tài khoản | Người đó được phép làm mọi hành động |
| **Mức bảo đảm xác thực (AAL)** | Mức tin cậy của **sự kiện xác thực thực tế** theo quy tắc tương ứng | Quyền được đọc hồ sơ người khác hoặc cấp admin |
| **Ủy quyền (authorization)** | Tài khoản có quyền với tài nguyên và thao tác cụ thể | Việc kiểm tra MFA có thể bị bỏ qua |

**Authenticator** là cơ chế chứng minh quyền kiểm soát một yếu tố: ví dụ app TOTP, khóa FIDO2 hay thiết bị OTP phần cứng. **Verifier** là thành phần kiểm tra đáp án xác thực. **Phiên (session)** cho phép ứng dụng ghi nhớ sự kiện xác thực hợp lệ qua một bí mật phiên; nó **không tự sinh thêm một yếu tố**.

Ví dụ, `user.mfa_enabled = true` là thuộc tính tài khoản, không phải bằng chứng của phiên. Cờ `client.mfa_complete = true`, `aal = 3` hoặc một thông báo *MFA success* do trình duyệt tự tạo cũng không phải căn cứ để cấp token. Chỉ được tin **kết quả xác minh được máy chủ tin cậy ghi nhận**, hoặc assertion từ một nhà cung cấp danh tính đã được xác thực và kiểm tra đúng giao thức.

## 3. Nguyên tắc bất biến: xác minh trước, cấp quyền sau

Quy trình phải duy trì bất biến sau:

> **Không phát hành phiên/token có quyền người dùng đầy đủ trước khi verifier đã xác minh mọi bằng chứng bắt buộc cho lần xác thực đó và ghi nhận kết quả theo cách không bị dùng lại hoặc tráo sang giao dịch khác.**

Áp dụng bất biến này cho giao diện, API, ứng dụng di động, SSO và cả đường truy cập cũ. Một trang chuyển hướng sang `/mfa` không có giá trị bảo vệ nếu API vẫn tin cookie sau bước mật khẩu.

| Trạng thái tại máy chủ | Được phép | Không được phép |
|---|---|---|
| **Chưa xác thực** (`ANON`) | Xem tài nguyên công khai; bắt đầu đăng nhập | Truy cập tài nguyên riêng, phát hành access/refresh token đủ quyền |
| **Đã qua bước đầu, chờ MFA** (`MFA_PENDING`) | Hoàn tất đúng thử thách, chọn phương thức đã được phép, hủy giao dịch | Đọc dữ liệu riêng, thêm authenticator, gọi API nghiệp vụ, cấp quyền admin |
| **Đã xác minh MFA đủ yêu cầu** (`AUTHENTICATED`) | Có thể tạo phiên với AAL đã chứng minh; truy cập **nếu đủ quyền** | Tự động bỏ qua kiểm tra ủy quyền, bước xác thực lại hoặc phê duyệt giao dịch đặc biệt |
| **Đang step-up** (`STEP_UP_PENDING`) | Hoàn tất xác thực bổ sung cho hành động nhạy cảm | Thực thi hành động trước khi mức bảo đảm mới được xác nhận |

Một **multi-factor cryptographic authenticator** thích hợp có thể hoàn thành MFA trong **một nghi thức** (chẳng hạn WebAuthn có xác minh người dùng đáp ứng chính sách); không bắt buộc đi qua hai màn hình hoặc bước mật khẩu trước. Cái quyết định là **bằng chứng đã được kiểm tra**, không phải số bước giao diện.

```mermaid
flowchart TD
  A[Nhận yêu cầu xác thực] --> B[Kiểm tra bước đầu và chính sách]
  B --> C{Đã đủ bằng chứng cho mức yêu cầu?}
  C -->|Chưa| D[MFA_PENDING: chỉ cho quyền hoàn tất xác thực]
  D --> E[Verifier kiểm tra bằng chứng bổ sung]
  E --> F{Đúng tài khoản, giao dịch, authenticator, còn hạn, chưa dùng, đủ mức?}
  F -->|Không| G[Từ chối, ghi nhận thử sai, không cấp quyền]
  F -->|Có| H[Tiêu thụ thử thách và chốt kết quả xác thực]
  C -->|Đủ qua một nghi thức hợp lệ| H
  H --> I[Phát hành phiên/token mới ở AAL đã xác minh]
  I --> J[Kiểm tra authorization khi truy cập từng tài nguyên]
  G --> D
```

Nhánh từ chối chỉ giữ trạng thái chờ **khi còn thời gian và lượt thử theo chính sách**; nếu hết hạn, bị khóa hoặc có dấu hiệu tấn công, phải vô hiệu hóa giao dịch và yêu cầu bắt đầu lại. Sơ đồ là mô hình nguyên tắc, không phải giao thức cho từng loại authenticator.

## 4. Một bằng chứng MFA được coi là hợp lệ khi nào?

Máy chủ không nên kiểm tra duy nhất *mã OTP có khớp không?*. Cần xác nhận đầy đủ các điều kiện phù hợp với phương thức xác thực:

| Câu hỏi cần kiểm chứng | Lý do | Ví dụ kiểm thử âm tính |
|---|---|---|
| **1. Đúng tài khoản?** | Đáp án từ authenticator phải gắn với chủ tài khoản đang đăng nhập | Gửi mã của tài khoản B vào phiên của A |
| **2. Authenticator đã đăng ký, còn hiệu lực?** | Khóa/token mới đang chờ hoặc đã bị thu hồi không được sử dụng | Dùng mã từ thiết bị đã báo mất |
| **3. Đúng giao dịch/phiên?** | Phản hồi của một thử thách không được nâng trạng thái của phiên khác | Đổi `attempt_id` hoặc dùng push của tab khác |
| **4. Bằng chứng có đúng mật mã/giao thức?** | Không tin thông điệp success tự báo, chữ ký sai hoặc OTP đoán được | Thay payload `approved=true` ở client |
| **5. Còn thời hạn và chưa dùng lại?** | Ngăn replay hoặc phiên chờ tồn tại vô hạn | Nộp lại mã/challenge đã được chấp nhận |
| **6. Đủ loại yếu tố và thuộc tính AAL?** | Một yếu tố sở hữu không luôn đủ chính sách hai yếu tố | Chỉ xác minh TOTP rồi ghi phiên là AAL2 khi thiếu yếu tố khác |
| **7. Đúng chính sách hiện hành?** | Quyền/vai trò hoặc mức yêu cầu có thể thay đổi khi chờ | Quyền cao vừa được yêu cầu nhưng chỉ dùng fallback không đạt mức |
| **8. Không có điều kiện từ chối bắt buộc?** | Tài khoản bị khóa, authenticator thu hồi, quá lượt thử, yêu cầu có nguy cơ bất thường | Dùng challenge cũ sau khi đã thu hồi thiết bị |

Đối với TOTP, **mã sáu chữ số không được gắn mật mã với riêng một tab hoặc URL**. Verifier phải sử dụng trạng thái giao dịch phía máy chủ để gắn việc kiểm tra mã với **tài khoản và authenticator đã đăng ký**, và phải ngăn **sử dụng lại mã đã được chấp nhận** trong thời hạn hiệu lực, kể cả qua các phiên song song. Cơ chế này **không khiến TOTP chống phishing**: kẻ tấn công vẫn có thể lừa người dùng nhập hoặc chuyển tiếp mã ngay lúc mã còn hạn.

### 4.1. Đặc tính bắt buộc khác nhau theo phương thức

| Phương thức | Phải xác minh thực chất | Lỗi nghiêm trọng thường gặp |
|---|---|---|
| **Mật khẩu + TOTP/HOTP** | Mật khẩu đúng, OTP tính từ seed đúng tài khoản, thời gian/bộ đếm phù hợp, chống replay và giới hạn thử | Tin một mã đúng nhưng bỏ qua bước mật khẩu hoặc chấp nhận lại TOTP |
| **Mật khẩu + push** | Phản hồi từ authenticator đã đăng ký, thử thách đúng phiên, chưa dùng, còn hạn, thao tác chấp thuận thực sự | Chấp nhận chỉ vì có request `approve=true` hoặc push của tài khoản khác |
| **WebAuthn/FIDO2** | Challenge, chữ ký, credential ID/public key đã đăng ký, RP ID/origin, cờ user presence/user verification theo chính sách | Chỉ tin credential ID hay cờ user verification do client báo ngoài kết quả đã xác minh |
| **OTP/recovery code** | Phân biệt mã xác thực đã đăng ký với **mã dành cho quy trình recovery** | Nhận mã khôi phục rồi cấp ngay phiên MFA đầy đủ như OTP thường |
| **SSO/federation** | Assertion/token hợp lệ từ IdP tin cậy, đúng chủ thể và ứng dụng đích, authentication context và độ mới | Tin redirect thành công hoặc claim `mfa=true` không được xác thực |

Các phương thức còn phải đáp ứng quy định riêng của mức bảo đảm áp dụng. NIST **SP 800-63B-4 (2025)** nêu AAL2 yêu cầu hai yếu tố hoặc multi-factor authenticator phù hợp và **cung cấp ít nhất một lựa chọn chống phishing**; AAL3 có điều kiện chặt hơn, gồm sử dụng giao thức chống phishing và khóa riêng không xuất được được bảo vệ thích hợp. **Không suy AAL chỉ từ tên sản phẩm hoặc số màn hình.**

## 5. Thiết kế giao dịch đăng nhập chỉ có quyền tối thiểu trước MFA

Sau khi mật khẩu đúng nhưng chưa hoàn thành MFA, máy chủ có thể cần lưu một **giao dịch tạm** để biết người dùng đang chờ xác minh. Đó **không phải phiên đăng nhập đủ quyền**.

Một cấu trúc logic có thể có:

```text
pending_authentication:
  attempt_id:       định danh ngẫu nhiên, khó đoán
  subject_id:       tham chiếu tài khoản ở server
  first_step:       trạng thái bằng chứng đầu đã kiểm chứng
  required_level:   yêu cầu AAL và đặc tính chính sách
  allowed_methods:  authenticator hợp lệ cho giao dịch
  challenge_ref:    thử thách và authenticator được chọn
  expires_at:       thời điểm kết thúc giao dịch
  retry_budget:     giới hạn thử và gửi lại
  status:           PENDING | VERIFIED | CONSUMED | EXPIRED | REVOKED

Đây là mô hình dữ liệu để giải thích, không phải format chuẩn cần lưu nguyên văn.
```

**Quan trọng:** dữ liệu này được **máy chủ giữ và kiểm soát**. Trình duyệt chỉ có thể mang một tham chiếu tạm có giới hạn; không được tự sửa `first_step`, `subject_id`, `required_level`, `status` rồi khiến server cấp quyền. Không đưa mật khẩu, seed, OTP hoặc recovery code vào định danh phiên, URL hay log.

### 5.1. Chính xác cái gì được phép trong trạng thái chờ?

Chỉ các endpoint được xác định rõ cho **hoàn tất giao dịch**: xem thông báo tối thiểu, nhập đáp án thử thách, chọn giữa những authenticator phù hợp đã đăng ký, hủy hoặc thử lại trong giới hạn. Không cho thay email, thêm khóa, xuất dữ liệu, tạo API key, phát hành refresh token hoặc nhận quyền admin.

Nếu ứng dụng cần hiển thị nickname, chỉ hiển thị dữ liệu tối thiểu và phòng **liệt kê tài khoản**. Không để người có một mật khẩu bị lộ tra được toàn bộ phương thức MFA, địa chỉ email/điện thoại recovery hoặc lịch sử giao dịch của chủ tài khoản.

## 6. Quy trình kiểm chứng và chốt cấp phiên: điều kiện nào phải đi trước?

Một lần đăng nhập nhiều bước có thể mô tả bằng sơ đồ sau:

```mermaid
sequenceDiagram
  participant U as Người dùng
  participant C as Trình duyệt/ứng dụng
  participant V as Verifier
  participant S as Kho trạng thái tin cậy
  U->>C: Bắt đầu đăng nhập
  C->>V: Gửi bằng chứng bước đầu
  V->>S: Kiểm tra, tạo giao dịch PENDING đúng tài khoản
  V-->>C: Ticket tạm có scope giới hạn
  U->>C: Đưa bằng chứng MFA bổ sung
  C->>V: Gửi ticket và đáp án qua kênh bảo vệ
  V->>S: Đọc giao dịch, xác minh account/challenge/AAL
  V->>S: Chốt kết quả; đánh dấu challenge đã dùng
  S-->>V: Kết quả cuối cùng hợp lệ và chưa được tiêu thụ
  V->>V: Phát hành session secret/token ở mức đã xác minh
  V-->>C: Session đủ quyền theo scope được phép
  C->>V: Yêu cầu tài nguyên riêng
  V->>V: Kiểm tra session, AAL và authorization
```

**Thứ tự logic phải đúng**: kiểm chứng thực sự → chốt kết quả có chống dùng lại → phát hành session. Nếu phát hành token đủ quyền **trước** khi trạng thái được kiểm tra/chốt, một lỗi ở bước cuối hoặc một lần thử trùng có thể để lại phiên hợp lệ không có bằng chứng MFA tương ứng.

### 6.1. Mã giả không phụ thuộc công nghệ

```text
function finish_authentication(pending_ticket, response):
    attempt = load_verified_pending_attempt(pending_ticket)
    if attempt missing, expired, revoked or consumed:
        return DENY

    if account_locked_or_authenticator_revoked(attempt):
        return DENY_AND_INVALIDATE_ATTEMPT

    method = select_method_from_server_policy(attempt)
    result = verify_authenticator_evidence(method, response, attempt)

    if not result.valid:
        record_failure_and_enforce_attempt_limits(attempt)
        return DENY

    if not result.bound_to_expected_account_and_attempt:
        return DENY_AND_FLAG_ANOMALY

    achieved = calculate_assurance_from_verified_evidence(attempt, result)
    if not meets_required_policy(achieved, attempt.required_policy):
        return DENY

    commit = consume_evidence_and_finalize_attempt_atomically(attempt, result)
    if not commit.success:
        return DENY

    return issue_new_session_from_verified_result(commit, achieved)
```

Đây là **mã giả về nguyên tắc**, không phải thư viện xác thực hoàn chỉnh. Với OTP không có challenge riêng từng phiên, thao tác tiêu thụ phải kiểm soát **OTP/bước thời gian theo authenticator** trên toàn hệ thống; với các giao thức có challenge, gắn challenge với giao dịch và chỉ chấp nhận một lần. Giao dịch đồng thời cần thiết kế chống race, không chỉ đặt một cờ boolean trong bộ nhớ một máy.

### 6.2. Chốt ở nhiều máy chủ

Giả sử hai yêu cầu gửi cùng mã TOTP gần như đồng thời tới hai instance verifier. Nếu mỗi máy cùng đọc `unused` rồi phát hành session trước khi ghi nhận, **cả hai đều có thể thành công**. Cần một cơ chế lưu trạng thái **nhất quán và cập nhật nguyên tử** để một lần sử dụng bằng chứng chỉ được chấp nhận theo chính sách. Khóa phiên, trạng thái tài khoản và thông tin thu hồi cũng phải được áp dụng nhất quán khi hạ tầng có nhiều replica.

Khi một hệ thống tách verifier và dịch vụ phát hành phiên thành hai thành phần, dịch vụ cấp phiên phải nhận được **kết quả đã kiểm chứng từ kênh tin cậy**, ràng buộc đúng giao dịch, không nhận tín hiệu `MFA_SUCCESS` chỉ từ browser hoặc webhook không xác thực. Nếu xảy ra lỗi mạng giữa các bước, không được **giả định thành công**; xử lý retry/idempotency có kiểm soát, làm rõ việc cấp phiên đã xảy ra hay chưa trước khi cấp tiếp.

## 7. Sau khi kiểm chứng: cấp session đúng mức, đúng tài khoản và đúng thời điểm

**Sự kiện xác thực** và **phiên duy trì đăng nhập** là hai đối tượng riêng. Phiên hợp lệ được tạo sau khi verifier có kết quả xác thực thực sự, với session secret được sinh an toàn và gắn với đúng chủ thể.

Theo **NIST SP 800-63B-4**, phiên **không được xem là có AAL cao hơn sự kiện xác thực đã tạo ra nó**. Phiên có thể được đánh giá ở mức thấp hơn theo chính sách, nhưng không được nâng từ AAL1 lên AAL2 chỉ bằng việc sửa claim. NIST cũng yêu cầu session secret có ít nhất **64 bit** được tạo từ bộ sinh ngẫu nhiên được phê duyệt và được trao đổi qua kênh được bảo vệ; tổ chức nên dùng cơ chế quản lý phiên đã kiểm chứng thay vì tự thiết kế token có thể đoán.

### 7.1. Giữ token tạm và token đầy đủ tách biệt

| Thành phần | Trước khi hoàn tất MFA | Sau khi hoàn tất MFA |
|---|---|---|
| **Ticket/phiên tạm** | Chỉ cho thao tác cần hoàn thành MFA | Đánh dấu kết thúc/vô hiệu hóa; không tiếp tục dùng làm full session |
| **Session ID/cookie** | Không mang quyền truy cập dữ liệu riêng | Cấp hoặc **rotate** sang secret mới gắn với kết quả xác thực |
| **Access token** | Không phát hành quyền API đầy đủ | Chỉ phát hành scope/claim phù hợp mức xác thực và quyền thực có |
| **Refresh token** | Không cấp refresh token đủ quyền từ giao dịch chưa hoàn tất | Chỉ cấp sau kết quả hợp lệ, với chính sách hạn dùng/thu hồi thích hợp |
| **AAL và `auth_time`** | Không được tự tuyên bố hoàn tất | Ghi từ bằng chứng/sự kiện xác thực đã được verifier kiểm chứng |

OWASP khuyến nghị **đổi session ID khi mức đặc quyền thay đổi**, đặc biệt khi chuyển từ pre-auth sang authenticated, để giảm nguy cơ **session fixation**. Với web cookie nên dùng `Secure`, `HttpOnly`, `SameSite` phù hợp, TLS và bảo vệ CSRF cho thao tác thay đổi trạng thái. Cookie an toàn không thay thế kiểm tra MFA hoặc quyền; mã độc trên thiết bị và lộ session vẫn là rủi ro cần quản lý.

### 7.2. Không trộn trạng thái giao diện với trạng thái tin cậy

Một giao diện có thể ẩn/hiện màn hình dựa trên trạng thái client, nhưng **mỗi request truy cập tài nguyên riêng** phải được kiểm tra bằng trạng thái/credential đáng tin ở phía dịch vụ. Không tin `localStorage.mfaDone`, query parameter, header tự đặt hoặc payload JSON chứa `mfa: true` nếu chúng không được xác minh như một token/claim phát hành bởi thực thể đáng tin.

Đừng gửi session secret qua URL vì có nguy cơ lộ trong history, referrer và log. Cần giới hạn thời gian tồn tại, hỗ trợ logout/thu hồi, kiểm tra token đã hết hạn và quyền đã thay đổi. MFA đúng lúc đăng nhập không tự bảo vệ được một cookie bị đánh cắp sau đó.

## 8. Bằng chứng đúng nhưng **không đủ mức** vẫn phải từ chối

Một mã TOTP có thể đúng về mặt thuật toán nhưng hệ thống đang yêu cầu phương thức **chống phishing**. Một khóa WebAuthn có thể xác minh chữ ký đúng nhưng không có dấu hiệu **user verification** trong khi chính sách đòi xác minh người dùng. Một người dùng có thể hoàn tất AAL2 nhưng hành động cần mức hoặc đặc tính mạnh hơn. Trong tất cả trường hợp, **không được cấp quyền cao hơn kết quả đã xác minh**.

| Kết quả kỹ thuật | Chính sách của tài nguyên | Quyết định |
|---|---|---|
| Mật khẩu đúng, OTP chưa được xác minh | Cần MFA | Chỉ duy trì trạng thái tạm, **không cấp quyền** |
| TOTP hợp lệ và yếu tố đầu hợp lệ | Cho phép tổ hợp này, đủ điều kiện cụ thể | Có thể tạo phiên ở mức thực sự đạt được |
| TOTP hợp lệ | Tài khoản đặc quyền bắt buộc chống phishing | **Không đủ**, không nâng lên phiên đặc quyền |
| WebAuthn chữ ký hợp lệ nhưng thiếu user verification theo yêu cầu | Cần multi-factor authenticator với UV | **Không đủ** mức đích |
| WebAuthn đáp ứng kiểm tra giao thức và mức yêu cầu | Tài khoản còn hoạt động, không có chặn khác | Có thể cấp phiên **sau** chốt xác minh; quyền vẫn kiểm tra riêng |
| Assertion IdP nói người dùng xác thực nhưng thiếu ngữ cảnh cần thiết | RP yêu cầu MFA ở mức xác định | Yêu cầu IdP cung cấp bằng chứng hoặc thực hiện step-up |

Không phải cứ dùng khóa FIDO2 là **đạt AAL3**: NIST 2025 còn yêu cầu private key không xuất được, bảo vệ phần cứng và những điều kiện kỹ thuật khác. **Tên phương thức không phải mức bảo đảm**; mức bảo đảm là kết quả kiểm chứng của giao dịch theo khung áp dụng.

## 9. MFA không thể thay việc kiểm tra phân quyền và phê duyệt giao dịch

Sau khi cấp phiên đầy đủ, hệ thống vẫn cần kiểm tra:

1. **Ai được phép?** Vai trò, phạm vi tài nguyên, quyền hiện hành và trạng thái tài khoản.
2. **Đã xác thực ở mức nào?** Phiên có đáp ứng mức AAL, tính chống phishing hoặc đặc tính policy yêu cầu?
3. **Có cần xác thực lại?** Thời gian từ lần xác thực gần nhất, rủi ro và yêu cầu step-up của hành động.
4. **Có cần phê duyệt nội dung không?** Người nhận thanh toán, số tiền, quyền được cấp, phạm vi/xóa dữ liệu có cần xác nhận và/hoặc một người duyệt độc lập?

Ví dụ, một người dùng không có quyền admin đăng nhập thành công bằng WebAuthn rất mạnh. Người này vẫn **không được cấp quyền admin** chỉ vì AAL cao. Ngược lại, một admin có quyền nhưng phiên chưa vượt MFA **không được vào trang quản trị** chỉ vì authorization có thể cho phép vai trò đó.

### 9.1. Step-up là một cổng xác thực mới cho hành động nhạy cảm

Khi người dùng đang ở phiên hợp lệ nhưng yêu cầu đổi địa chỉ khôi phục, thêm authenticator hoặc cấp quyền, máy chủ có thể yêu cầu **reauthentication/step-up**. Chỉ khi bước xác thực bổ sung **đạt chính sách và còn đủ mới** mới thực hiện hành động. Nếu người dùng hủy hoặc hết hạn, **không thực thi giao dịch nhạy cảm**; phiên trước đó có thể tiếp tục ở mức cũ nếu vẫn hợp lệ và chính sách cho phép.

**Phê duyệt đúng nội dung** là lớp khác: không thể chỉ xác nhận người duyệt mà bỏ qua việc số tiền, người nhận hoặc vai trò đã bị thay sau màn hình xác nhận. Khi cần, máy chủ phải liên kết phê duyệt với **nội dung giao dịch bất biến** và kiểm tra lại ngay trước thực thi.

## 10. Xử lý các đường thất bại theo nguyên tắc fail-closed

| Sự kiện | Hệ thống nên làm | Tuyệt đối tránh |
|---|---|---|
| OTP sai hoặc chưa có | Giữ trạng thái chờ trong giới hạn; ghi nhận thử sai | Cấp access token vì mật khẩu đã đúng |
| Thử thách hết hạn | Vô hiệu hóa; yêu cầu tạo thử thách mới hợp lệ | Chấp nhận mã cũ để 'hỗ trợ người dùng' |
| OTP đã dùng | Từ chối replay, ghi nhận khi cần | Chấp nhận lại trong cùng thời hạn |
| Người dùng hủy MFA | Kết thúc giao dịch chờ, không cấp phiên đầy đủ | Giữ `logged_in` và cho truy cập API |
| Push bị từ chối hoặc quá nhiều lần gửi | Không cấp quyền; giới hạn thông báo/điều tra | Đổi sang phương thức yếu tự động |
| Verifier/IdP không phản hồi | Không chấp nhận kết quả chưa được xác minh; kích hoạt quy trình sự cố | 'Tạm coi MFA thành công' để giữ dịch vụ hoạt động |
| Phát hiện authenticator bị thu hồi | Từ chối và vô hiệu hóa giao dịch liên quan | Tin cache cũ mà bỏ trạng thái thu hồi |
| Mất mọi authenticator | Dùng quy trình **account recovery riêng** | Tự biến email recovery link thành lần MFA hợp lệ |
| Lỗi sau khi chốt xác minh nhưng trước khi trả phiên | Kiểm tra trạng thái cuối, xử lý retry an toàn và tránh phát hành trùng | Phát hành full token dựa trên đoán rằng lần đầu đã thành công |

**Fail-closed** không đồng nghĩa khóa người dùng vĩnh viễn khi mạng lỗi. Có thể cung cấp một authenticator dự phòng đã đăng ký hoặc quy trình recovery phù hợp, nhưng **không cấp quyền cho một giao dịch chưa có bằng chứng hợp lệ**. Những tài khoản phục hồi khẩn cấp phải có chính sách riêng, quyền hạn và giám sát chặt; không biến thành bypass MFA diện rộng.

### 10.1. MFA đã thành công nhưng thiết bị bị đánh cắp sau đó

Một lần MFA hợp lệ không đảm bảo phiên an toàn vô hạn. Nếu cookie/session token bị lấy sau login, kẻ tấn công có thể dùng phiên mà không cần vượt lại OTP. Cần timeout, reauthentication cho hành động nhạy cảm, phát hiện bất thường và thu hồi phiên khi có nguy cơ chiếm quyền.

## 11. Liên kết nhiều hệ thống: bằng chứng MFA từ IdP/SSO

Trong SSO, ứng dụng tiếp nhận (**Relying Party — RP**) thường không tự xác minh mật khẩu/khóa, mà dựa vào **assertion hoặc token do IdP phát hành**. Đây có thể là bằng chứng tin cậy **nếu** RP kiểm tra đúng giao thức, không phải chỉ nhận được một redirect thành công.

Tại RP, cần kiểm chứng chữ ký/bảo vệ tính toàn vẹn, **issuer**, **audience**, thời hạn, **state/nonce** và chống replay khi giao thức yêu cầu, gắn đúng chủ thể và mức xác thực được thỏa thuận. Với OpenID Connect, `acr`, `amr`, `auth_time` có thể cung cấp ngữ cảnh, nhưng ý nghĩa cụ thể phụ thuộc hợp đồng giữa IdP và RP. Không tùy tiện diễn giải chuỗi `mfa` thành AAL3.

**Rủi ro đặc biệt:** một phiên SSO cũ có thể còn hiệu lực dù RP cần người dùng xác thực lại mới. RP phải kiểm tra **độ mới và mức bảo đảm của sự kiện tại IdP**, không chỉ chấp nhận một token mới được phát hành từ phiên IdP cũ. Việc RP cấp full session chỉ hợp lệ khi assertion đã được kiểm tra và **đáp ứng chính sách riêng của RP**.

## 12. Bộ ca kiểm thử: chứng minh rằng không thể cấp quyền sớm

Các kiểm thử sau dành cho **tài khoản thử nghiệm trên hệ thống được cấp phép**. Mục đích là xác minh thiết kế, không thử trên tài khoản người khác.

| Kịch bản thử | Kết quả mong đợi |
|---|---|
| Nhập đúng mật khẩu, **chưa cung cấp MFA** rồi truy cập API `/profile` | **Từ chối**, không trả dữ liệu riêng |
| Truy cập thẳng download, GraphQL, WebSocket hoặc API mobile ở trạng thái chờ | **Từ chối** các chức năng cần phiên đầy đủ |
| Thay `mfa_done=true`, `aal=3`, `account_id` trong payload client | Không nâng trạng thái máy chủ, không phát token |
| Gửi OTP của tài khoản B cho phiên chờ của A | Từ chối; không đổi chủ thể xác thực |
| Dùng OTP của authenticator đã thu hồi | Từ chối, ghi nhận nếu cần |
| Dùng lại một OTP/challenge đã được chấp nhận | Từ chối replay, không cấp phiên khác |
| Hai request song song dùng cùng bằng chứng | Không có hai kết quả xác thực độc lập từ cùng chứng cứ dùng một lần |
| TOTP đúng nhưng thiếu yếu tố đầu mà chính sách yêu cầu | Không coi là đã đạt MFA |
| OTP đúng nhưng policy bắt buộc chống phishing | Không cấp quyền đặc quyền cần chống phishing |
| WebAuthn có chữ ký đúng nhưng thiếu cờ user verification bắt buộc | Không nâng AAL theo yêu cầu |
| MFA sai/hết hạn/hủy hoặc verifier lỗi | Không có đường cấp quyền mặc định |
| SSO assertion sai audience/issuer hoặc thiếu ngữ cảnh yêu cầu | Không cấp full session |
| Bước MFA hợp lệ, hoàn tất thành công | Cấp session/token mới, đúng AAL và đúng tài khoản; ticket tạm vô hiệu |
| Phiên MFA đã hoàn tất nhưng người dùng không có role | Từ chối tài nguyên do thiếu authorization |
| Yêu cầu hành động nhạy cảm rồi hủy step-up | Hành động không được thực thi; mức phiên cũ không bị nâng |
| Thu hồi session sau khi báo mất thiết bị | Cookie/token cũ không còn quyền theo chính sách thu hồi |

### 12.1. Kiểm thử bằng cách nào để tránh hiểu nhầm?

Không chỉ xem giao diện hiển thị trang MFA. Hãy kiểm tra **phản hồi thực sự từ máy chủ**, phiên được cấp, claims/scopes, cookie trước và sau xác thực, tính nhất quán giữa nhiều instance và trạng thái khi gửi yêu cầu song song. Bảo đảm hệ thống không lưu OTP, seed, session token hoặc thông tin bí mật vào artifact kiểm thử.

Các phép kiểm tra âm tính phải **thất bại như mong đợi**; đây là tín hiệu hệ thống chặn bypass, không phải kiểm thử hỏng. Lưu kết quả và liên hệ với yêu cầu chính sách cụ thể để có thể đánh giá lại sau mỗi thay đổi luồng đăng nhập.

## 13. Ba tình huống minh họa và cách sửa

### Tình huống A — 'Mật khẩu đúng' bị hiểu thành 'đăng nhập thành công'

Dịch vụ sau khi kiểm tra mật khẩu đặt `logged_in=true` trong session, gửi push rồi hiển thị màn hình chờ. Một đường API cũ chỉ kiểm tra `logged_in` nên cho tải file riêng tư.

**Lỗi:** cấp quyền khi mới có bằng chứng bước đầu. **Sửa:** chỉ cấp ticket `MFA_PENDING` có scope hạn chế; API phải kiểm tra session `AUTHENTICATED` và AAL thực; chỉ sau khi verifier có kết quả MFA hợp lệ mới rotate/cấp phiên đầy đủ. Kiểm thử cả API cũ, không chỉ màn hình đăng nhập mới.

### Tình huống B — Hai phiên dùng cùng mã TOTP

Tài khoản có hai lần đăng nhập cùng chờ TOTP. Hai request ở cùng khoảng thời gian chạy đến hai verifier khác nhau và đều thành công, vì mỗi instance chỉ lưu trạng thái 'đã dùng' trong bộ nhớ riêng.

**Lỗi:** không chống dùng lại OTP trên toàn hệ thống. **Sửa:** dùng cơ chế ghi nhận việc chấp nhận mã theo authenticator và bước thời gian, đủ nhất quán khi xử lý đồng thời; kiểm tra/tiêu thụ theo thao tác nguyên tử. Không phát hành hai phiên độc lập chỉ vì cùng một mã đã được gửi tới hai instance.

### Tình huống C — MFA đúng nhưng thiếu điều kiện cho giao dịch admin

Nhân viên đăng nhập bằng password + TOTP, cả hai đều được kiểm tra đúng. Sau đó họ yêu cầu đổi chính sách bảo mật, nơi tổ chức bắt buộc dùng phương thức **chống phishing** và có phê duyệt độc lập.

**Lỗi nếu cho phép:** nhầm bằng chứng MFA nói chung với **đúng mức/đặc tính** của hành động; bỏ qua authorization và phê duyệt. **Sửa:** giữ phiên thường ở mức đã đạt, yêu cầu step-up với phương thức phù hợp, kiểm tra quyền, hiển thị nội dung thay đổi và yêu cầu phê duyệt độc lập khi chính sách quy định. Nếu step-up không thành công, hành động không được thực thi.

## 14. Bài tập tự đánh giá

### Bài 1 — Tài khoản có MFA, phiên chưa có MFA

Một hồ sơ ghi `mfa_enabled = true`. Người dùng vừa nhập đúng mật khẩu, trang xác thực hiển thị yêu cầu mã. Có thể trả thông tin hồ sơ riêng cho API không? Nêu bằng chứng còn thiếu và trạng thái đúng.

**Đáp án định hướng:** không. Hồ sơ đã đăng ký MFA khác với sự kiện hiện tại; trạng thái phải là `MFA_PENDING`, chỉ có quyền hoàn tất xác thực.

### Bài 2 — Mã đúng cho sai tài khoản

Mã TOTP hợp lệ cho B được gửi cùng trường `account_id=A`. Hãy nêu những kiểm tra máy chủ phải thực hiện trước khi chấp nhận.

**Đáp án:** tìm giao dịch/tài khoản từ ticket đáng tin phía server, chọn authenticator gắn với A, kiểm tra mã và trạng thái đã sử dụng, không tin `account_id` do client sửa. Mã của B không thể hoàn tất A.

### Bài 3 — Hai verifier cùng nhận một mã

Hai máy xác minh đồng thời chấp nhận cùng mã OTP. Việc đặt `used = true` trong bộ nhớ mỗi máy giải quyết được không? Vì sao?

**Đáp án:** không, vì trạng thái không nhất quán giữa các instance. Cần lưu việc tiêu thụ trên phạm vi toàn hệ thống và cập nhật nguyên tử để ngăn replay/race.

### Bài 4 — Phân biệt MFA hợp lệ và quyền admin

Một nhân viên không có role admin đăng nhập bằng khóa bảo mật và user verification hợp lệ. Người đó có được cấp quyền admin không?

**Đáp án:** không. Xác thực hợp lệ không thay authorization; dịch vụ phải kiểm tra role/phạm vi hiện hành và từ chối nếu thiếu quyền.

### Bài 5 — OTP hợp lệ nhưng chưa đủ mức yêu cầu

Một giao dịch đòi phishing-resistant MFA, nhưng người dùng hoàn tất password + TOTP. Hệ thống nên xử lý ra sao?

**Đáp án:** có thể ghi nhận bằng chứng đã kiểm chứng ở mức phù hợp với chính sách đăng nhập chung, nhưng **không** cho thực hiện giao dịch đòi chống phishing; yêu cầu phương thức đáp ứng chính sách, hoặc từ chối khi không có.

### Bài 6 — Kết quả MFA đến từ IdP

RP nhận một ID token có chuỗi `amr=["mfa"]`, nhưng chưa kiểm tra issuer, chữ ký, audience hoặc thời điểm xác thực. Nó có được cấp full session không?

**Đáp án:** không. Phải kiểm tra token/assertion theo giao thức, nguồn tin cậy, chủ thể, audience, hạn, chống replay và ngữ cảnh/độ mới xác thực theo chính sách RP. Một claim chưa được xác minh không phải bằng chứng.

## 15. Checklist trước khi đưa luồng xác thực vào sử dụng

- [ ] Trạng thái chưa xác thực, chờ MFA, hoàn tất MFA và step-up được xác định và thực thi **ở server**.
- [ ] Mật khẩu đúng hoặc `mfa_enabled` không tự tạo full session/access token.
- [ ] Bằng chứng xác thực được kiểm tra **đúng tài khoản, authenticator, giao dịch, thời hạn, trạng thái thu hồi và chính sách**.
- [ ] Mỗi OTP/challenge dùng một lần theo quy tắc, có giới hạn thử và chống replay/race giữa các máy xác minh.
- [ ] Trạng thái thử thách được chốt đáng tin trước khi phát hành session; lỗi mạng/IdP không tự được coi thành công.
- [ ] Phiên đầy đủ được cấp/rotate sau xác thực; ticket tạm bị vô hiệu hóa và không thể dùng như access/refresh token.
- [ ] Phiên không được gán **AAL cao hơn sự kiện xác thực thật**; các đặc tính chống phishing và user verification được kiểm tra theo policy.
- [ ] API, web, mobile, GraphQL, WebSocket, download và đường cũ đều kiểm tra trạng thái, AAL và quyền ở server.
- [ ] `mfa=true`, `aal=3`, `logged_in=true` từ client không thể nâng trạng thái tin cậy.
- [ ] SSO kiểm tra assertion/ID token, issuer, audience, auth context và độ mới; không tin redirect thành công là đủ MFA.
- [ ] Hành động nhạy cảm có reauth/step-up và kiểm tra quyền, phê duyệt nội dung khi cần.
- [ ] MFA sai/hủy/hết hạn, tài khoản khóa, authenticator bị thu hồi và IdP gián đoạn đều **không cấp quyền**.
- [ ] Recovery là quy trình riêng có xác minh phù hợp, không thành nút bỏ qua MFA.
- [ ] Có kiểm thử đường âm tính, gửi đồng thời, revocation và lưu audit **không chứa bí mật**.

## Tài liệu tham khảo chính thức

- [NIST SP 800-63B-4 — Authentication and Authenticator Management (2025)](https://pages.nist.gov/800-63-4/sp800-63b.html): verifier, các phương thức xác thực, AAL và chống replay.
- [NIST SP 800-63B-4 — Authenticator Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): kiểm chứng authenticator, OTP, mật mã, tính mới và chống dùng lại bằng chứng.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): session secret, tính liên tục của phiên và giới hạn AAL của phiên.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): sự kiện xác thực tại AAL1/AAL2/AAL3, chống phishing và điều kiện mức bảo đảm.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): thực thi MFA, chống bypass, thay phương thức và quản lý recovery.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác minh, chống thử sai và reauthentication.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation, đổi session ID sau đăng nhập, cookie và logout.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default và kiểm tra quyền trên từng yêu cầu.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID Token, issuer/audience, `acr`, `amr`, `auth_time`, `nonce` và độ tin cậy của kết quả đăng nhập liên kết.
