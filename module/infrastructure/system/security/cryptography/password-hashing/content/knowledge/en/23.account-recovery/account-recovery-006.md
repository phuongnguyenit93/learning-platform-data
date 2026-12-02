# Khôi phục khi mất MFA: lấy lại quyền truy cập mà không mở đường chiếm tài khoản

## 1. Mất MFA là một sự cố khôi phục, không phải lý do tự động bỏ qua xác thực

Một người dùng vẫn biết mật khẩu nhưng làm mất điện thoại chứa ứng dụng TOTP. Người khác thay điện thoại, mất khóa bảo mật FIDO2, không truy cập được thiết bị đã đăng ký passkey hoặc không còn số điện thoại nhận OTP. Họ cần lấy lại tài khoản; đồng thời hệ thống phải giả định rằng **kẻ tấn công cũng có thể khai báo “tôi mất MFA”** để cố đi vòng qua lớp bảo vệ thứ hai.

**MFA** (*multi-factor authentication*) yêu cầu bằng chứng từ nhiều yếu tố xác thực phù hợp, ví dụ mật khẩu và một authenticator bổ sung. Quy trình **khôi phục khi mất MFA** phải cung cấp con đường có kiểm soát để người dùng hợp lệ đăng ký lại phương thức xác thực, **không được biến một nút “quên MFA” thành lệnh tắt MFA cho bất kỳ ai biết mật khẩu**.

Bài học thuộc chương **Khôi phục tài khoản** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu xuyên suốt của mô-đun là lưu và xác minh mật khẩu an toàn trước việc dò đoán ngoại tuyến, phân biệt password hashing với mã hóa có thể giải mã, sử dụng Argon2id/bcrypt/scrypt/PBKDF2 cùng salt và work factor, rồi bảo vệ toàn bộ vòng đời đăng nhập.

Khôi phục MFA nối tiếp những mục tiêu đó: **mật khẩu được hash tốt vẫn không đủ** nếu đường phục hồi cho phép kẻ tấn công đăng ký yếu tố mới chỉ bằng một email bị chiếm hoặc cuộc gọi hỗ trợ thiếu xác minh.

Sau bài này, bạn sẽ có thể:

1. Phân loại tình huống mất **một yếu tố**, mất **mọi yếu tố** và nghi ngờ **tài khoản bị chiếm**.
2. Thiết kế thứ tự ưu tiên các phương án khôi phục: thiết bị dự phòng, passkey/khóa khác, mã dự phòng, rồi đến quy trình kiểm tra bổ sung.
3. Sinh, lưu và **tiêu thụ một lần** recovery code đủ entropy; không nhầm chúng với OTP sáu chữ số.
4. Xây luồng **xác thực quyền khôi phục → phiên hạn chế → đăng ký và kiểm chứng MFA mới → hoàn tất**, có thông báo và bảo vệ phiên.
5. Xử lý nhân viên hỗ trợ, đăng nhập SSO, cảnh báo rủi ro, dữ liệu riêng tư, kiểm thử đồng thời và các tình huống có nghi ngờ gian lận.

**Nguyên tắc chính:** đường khôi phục là một **đường xác thực có mức rủi ro cao**, không phải chức năng trợ giúp vô hại. Mức tin cậy cần tương xứng với quyền truy cập mà nó có thể khôi phục.

## 2. Những tình huống “mất MFA” thực sự khác nhau

| Tình huống | Người dùng còn gì? | Hướng xử lý thường phù hợp |
| --- | --- | --- |
| Điện thoại TOTP hỏng nhưng còn khóa bảo mật đã đăng ký | Một authenticator độc lập vẫn hoạt động | Xác thực bằng khóa còn lại; đăng ký thay thế sau kiểm tra bổ sung theo chính sách |
| Mất một passkey nhưng có passkey đồng bộ/khóa dự phòng | Có phương thức xác thực khác hợp lệ | Dùng phương thức còn lại, quản lý lại danh sách authenticator |
| Mất ứng dụng OTP nhưng còn **mã khôi phục dùng một lần** đã phát hành | Bí mật phục hồi dự phòng | Kết hợp điều kiện khôi phục được quy định; tiêu thụ mã nguyên tử rồi đăng ký MFA mới |
| Mất toàn bộ authenticator và mã dự phòng | Chỉ còn mật khẩu, email hoặc giấy tờ/thông tin hỗ trợ | Quy trình chứng minh quyền kiểm soát/định danh theo mức bảo đảm, có thể cần kiểm tra thủ công và trì hoãn |
| Nghi email/điện thoại/máy đã bị chiếm | Kênh khôi phục có thể không đáng tin | Dừng tự động khôi phục, chuyển ứng phó sự cố và kiểm tra bằng kênh tin cậy khác |
| Tài khoản doanh nghiệp đăng nhập qua IdP/SSO | Phương thức xác thực được tổ chức quản lý | Khôi phục tại IdP theo chính sách tổ chức, không tự bỏ qua MFA ở ứng dụng phụ thuộc |

“Còn mật khẩu đúng” và “còn quyền kiểm soát tài khoản” không đồng nghĩa. Mật khẩu có thể bị phishing, tái sử dụng từ vụ lộ dữ liệu khác hoặc đã bị đoán từ password hash database bị rò rỉ.

### 2.1. Phân biệt quên mật khẩu và mất yếu tố thứ hai

**Quên mật khẩu:** người dùng cần thiết lập mật khẩu mới qua quy trình reset hợp lệ. Hệ thống không thể giải mã hash để trả mật khẩu cũ.

**Mất MFA:** người dùng cần khôi phục khả năng chứng minh yếu tố bổ sung hoặc đăng ký authenticator mới. **Đặt lại mật khẩu không được mặc định hủy các yếu tố MFA đã đăng ký.**

**Mất cả mật khẩu lẫn MFA:** mức độ rủi ro cao hơn; không nên ghép hai quy trình khôi phục yếu thành một phương thức “không cần bằng chứng”. Cần một chính sách phục hồi xác định rõ nguồn tin cậy độc lập và có thể cần hỗ trợ thủ công hoặc quy trình danh tính mạnh hơn.

## 3. Mối đe dọa lớn nhất: biến khôi phục thành đường vòng chiếm tài khoản

Đặt giả thiết kẻ tấn công đã biết mật khẩu của người dùng nhưng bị chặn bởi passkey/TOTP. Nếu giao diện có nút:

```text
Tôi mất MFA
  -> gửi mã 6 chữ số tới email bất kỳ người yêu cầu nhập
  -> xác nhận mã
  -> tắt MFA
  -> đăng nhập ngay với mật khẩu cũ
```

thì hệ thống đã cấp cho kẻ tấn công một con đường khác để vượt qua lớp bảo vệ, đặc biệt khi email cũng bị chiếm hoặc địa chỉ nhận mã có thể bị thay đổi tùy ý.

Các nguy cơ điển hình:

- **Chiếm kênh khôi phục:** email, SIM hoặc thiết bị nhận thông báo không còn do chủ tài khoản kiểm soát.
- **Social engineering:** người gọi tổng đài biết họ tên, số điện thoại, email, lịch sử mua hàng và gây áp lực để nhân viên xóa MFA.
- **Credential stuffing:** mật khẩu đúng đến từ vụ lộ khác; kẻ tấn công tìm thêm đường reset MFA.
- **Phishing mã dự phòng:** recovery code hoặc reset link bị người dùng nhập vào trang giả.
- **Lạm dụng session cũ:** một phiên đã bị đánh cắp yêu cầu đăng ký authenticator mới mà không reauthenticate.
- **Race/replay:** cùng một mã khôi phục bị gửi đồng thời nhiều lần và được chấp nhận hơn một lần.
- **Account enumeration/DoS:** API tiết lộ ai bật MFA, hoặc kẻ xấu gửi nhiều yêu cầu khôi phục để khóa tài khoản/ném spam.

### Đừng nhầm nguồn tin cậy

Một email dùng để **thông báo về thay đổi MFA** không nhất thiết đủ làm **yếu tố duy nhất cho phép thay đổi MFA**. Tương tự, SMS có thể hỗ trợ một số quy trình nhưng chịu rủi ro hoán đổi SIM và chiếm số. Không có phương án khôi phục nào mặc nhiên đủ an toàn chỉ vì được gửi qua “kênh thứ hai”; cần đánh giá **độc lập của kênh, độ bảo đảm của bước xác minh và giá trị tài khoản**.

## 4. Chuẩn bị từ trước: khôi phục phải được thiết kế ngay lúc bật MFA

Phục hồi an toàn dễ hơn nhiều nếu hệ thống lên kế hoạch **trước khi người dùng mất yếu tố xác thực**.

### 4.1. Khuyến khích nhiều authenticator độc lập

Nếu kiến trúc hỗ trợ, cho người dùng đăng ký nhiều thiết bị/passkey hoặc khóa bảo mật dự phòng. Ví dụ một khóa FIDO2 để dùng hằng ngày và một khóa dự phòng được cất ở nơi an toàn; khi mất một khóa, người dùng vẫn có thể đăng nhập bằng khóa còn lại.

Tuy nhiên **độc lập không phải lúc nào cũng tuyệt đối**: hai passkey đồng bộ qua cùng một tài khoản cloud có thể cùng phụ thuộc vào cơ chế khôi phục của nhà cung cấp đó. Cần giải thích đường khôi phục thực tế chứ không chỉ đếm số “thiết bị đã đăng ký”.

### 4.2. Phát hành recovery codes trước khi có sự cố

Mã khôi phục dự phòng nên được:

- Sinh ngẫu nhiên bằng **CSPRNG**.
- Có **entropy đủ lớn**, không dựa vào mã sáu chữ số hoặc dữ liệu định danh.
- Ràng buộc đúng **tài khoản và mục đích khôi phục MFA**.
- **Chỉ dùng một lần**, bị vô hiệu sau khi sử dụng, và có cơ chế xoay vòng/thu hồi.
- Hiển thị **một lần** cho người dùng lưu ở nơi an toàn; không gửi kèm mã rõ trong log, ticket hoặc email không cần thiết.
- Giới hạn tốc độ thử, kể cả khi mã có entropy cao.

Hệ thống nên cho phép xem **còn bao nhiêu mã chưa dùng**, tạo bộ mã mới sau khi người dùng xác thực đủ điều kiện và vô hiệu bộ mã cũ; **không có chức năng xem lại mã rõ đã phát hành**.

### 4.3. Phương thức dự phòng không được yếu hơn một cách vô tình

| Lựa chọn | Ưu điểm | Giới hạn/rủi ro |
| --- | --- | --- |
| Authenticator/passkey dự phòng đã đăng ký | Ít phụ thuộc nhân viên hỗ trợ, có thể giữ mức xác thực mạnh | Cần người dùng chủ động chuẩn bị; phụ thuộc loại authenticator |
| Mã khôi phục ngẫu nhiên một lần | Hoạt động khi mất thiết bị, dễ triển khai đúng bằng server | Có thể bị lộ/phishing, cần lưu trữ và rate limit |
| Quy trình khôi phục do IdP doanh nghiệp quản lý | Có cơ chế nhân sự/quản trị và nguồn danh tính sẵn | Phụ thuộc chính sách IdP, phân quyền và khả năng giám sát |
| Xác minh hỗ trợ thủ công | Có thể phục vụ người mất mọi phương thức | Dễ bị social engineering; đắt, chậm, cần phê duyệt và audit |
| Email hoặc SMS đơn lẻ | Người dùng quen thuộc, triển khai được trong một số mức rủi ro | Dễ bị chiếm kênh; **không mặc định đủ** để vô hiệu MFA |
| Câu hỏi bảo mật cá nhân | Dễ đưa vào giao diện | Đáp án thường đoán/tìm được; **không nên dùng làm bằng chứng duy nhất** |

## 5. Entropy của recovery code và cách lưu an toàn

Recovery code dạng bearer là **một bí mật có thể được trình lên để khởi động phục hồi**. Với một mã được chọn đồng đều từ `2^H` giá trị, nếu kẻ tấn công thử `q` ứng viên khác nhau vào một mã mục tiêu, xác suất đoán đúng xấp xỉ `q / 2^H` khi `q` nhỏ hơn rất nhiều so với `2^H`.

Ví dụ, `secrets.token_urlsafe(16)` dùng **16 byte ngẫu nhiên**, tức **128 bit entropy nguồn**, trước khi mã hóa Base64URL. Chuỗi biểu diễn dài hơn 16 ký tự nhưng **encoding không tăng entropy**. Đây là ví dụ về một recovery code đủ dài; sản phẩm có thể chọn 32 byte (256 bit) nếu cách trình bày và UX phù hợp.

Khác với mật khẩu con người chọn, một recovery code 128–256 bit được sinh đúng bởi CSPRNG là **bí mật có entropy cao**. Vì vậy có thể lưu **SHA-256 digest** của code để tra cứu/xác minh, thay vì dùng Argon2id cho code ngẫu nhiên đó. Với mã số ngắn hoặc giá trị do người dùng tự nghĩ ra thì lập luận này **không còn đúng**.

### 5.1. Mẫu Python: sinh và lưu digest, không lưu code rõ

```python
import hashlib
import secrets

CODE_COUNT = 8           # Giá trị minh họa, không phải chuẩn bắt buộc.
CODE_RANDOM_BYTES = 16   # 128 bit entropy nguồn cho mỗi code.


def recovery_code_digest(code: str) -> str:
    """Domain separation cho verifier mã phục hồi MFA."""
    data = b"mfa-recovery-code:v1\x00" + code.encode("ascii")
    return hashlib.sha256(data).hexdigest()


def issue_recovery_codes() -> tuple[list[str], list[str]]:
    """Trả code rõ cho lần hiển thị duy nhất và digest cho database."""
    plaintext_codes = [
        secrets.token_urlsafe(CODE_RANDOM_BYTES)
        for _ in range(CODE_COUNT)
    ]
    stored_digests = [
        recovery_code_digest(code) for code in plaintext_codes
    ]
    return plaintext_codes, stored_digests


codes_to_display_once, digests_to_store = issue_recovery_codes()
assert len(codes_to_display_once) == CODE_COUNT
assert len(set(digests_to_store)) == CODE_COUNT

# Production: gửi codes_to_display_once qua giao diện bảo mật cho người
# đang thiết lập MFA; không ghi vào log và không lưu các code rõ.
# Chỉ lưu digest cùng account_id, purpose, trạng thái và metadata.
```

**Lưu ý về `\x00` trong ví dụ:** đó là byte phân tách domain ở đầu vào SHA-256, **không phải một phần của code người dùng gõ**. Một thiết kế sản xuất cần đặc tả chính xác định dạng/phiên bản code và dùng cùng quy tắc encoding ở bước phát hành lẫn xác minh.

Hãy dùng nguồn CSPRNG tin cậy. Không gọi `random.randint()`, không tạo mã từ timestamp, UUID có cấu trúc thời gian hoặc hash của email rồi tuyên bố mã đã đủ entropy.

### 5.2. Metadata và trần kiểm tra

| Thuộc tính | Mục đích |
| --- | --- |
| `account_id` | Ràng buộc mã với đúng tài khoản |
| `purpose = mfa_recovery` | Không cho dùng mã này như token reset mật khẩu hoặc xác minh email |
| `code_digest` | Tra cứu mã mà không lưu code rõ |
| `issued_at`, `generation_id` | Theo dõi đời bộ mã, hỗ trợ thay bộ mã |
| `used_at` | Đảm bảo mỗi mã chỉ dùng được một lần |
| `revoked_at` | Vô hiệu mã/bộ mã khi phát hiện lộ hoặc tạo bộ thay thế |
| `expires_at` (nếu chính sách có) | Thời hạn tùy chính sách; không nhầm mã dự phòng lâu dài với grant ngắn hạn |

**Recovery code dự phòng không nhất thiết phải hết hạn sau 15 phút.** Mã được cấp từ trước có thể còn hiệu lực cho đến khi dùng, thu hồi hoặc thay bộ. Ngược lại, **recovery grant**/liên kết được phát hành sau một bước xét duyệt thường nên có thời hạn ngắn. Hai loại secret có vòng đời khác nhau, không nên dùng chung một chính sách TTL mà thiếu lý do.

### 5.3. Dùng một lần phải được thực thi bằng thao tác nguyên tử

Không làm:

```text
SELECT code WHERE used_at IS NULL
if found:
    UPDATE used_at = now
    allow_recovery()
```

Hai request song song có thể cùng đọc `used_at IS NULL` trước khi một request cập nhật. Cần **conditional update hoặc transaction** đảm bảo tối đa một lần dùng thành công.

Ví dụ SQL minh họa (cú pháp tùy DB):

```sql
BEGIN;

UPDATE mfa_recovery_codes
SET used_at = :now
WHERE account_id = :account_id
  AND purpose = 'mfa_recovery'
  AND code_digest = :candidate_digest
  AND used_at IS NULL
  AND revoked_at IS NULL
RETURNING code_id;

-- Chỉ khi UPDATE trả đúng một hàng và các bước xác minh độc lập
-- đã được thỏa mãn, cấp một recovery grant HẠN CHẾ.
-- Không cấp phiên ứng dụng đầy đủ ngay chỉ từ một code.

COMMIT;
```

Với DB không hỗ trợ `RETURNING`, sử dụng phương án atomic tương đương. Bản ghi code chỉ là **một bằng chứng**; backend còn phải kiểm tra ngữ cảnh tài khoản, những điều kiện xác thực khác và hạn mức thử. Không lấy `account_id` tùy ý từ người gọi rồi bỏ qua ràng buộc trong dữ liệu server.

## 6. Luồng khôi phục khuyến nghị: xác minh, quyền hạn chế, rồi bind MFA mới

Một kiến trúc an toàn nên tách **quyền yêu cầu khôi phục** khỏi **quyền sử dụng toàn bộ tài khoản**.

```mermaid
flowchart TD
    A["Người dùng chọn khôi phục MFA"] --> B["Phản hồi chung, điều tiết yêu cầu"]
    B --> C["Chọn phương án đã đăng ký / được phép"]
    C --> D{"Còn authenticator khác?"}
    D -->|Có| E["Xác minh bằng phương thức còn hoạt động"]
    D -->|Không| F{"Còn recovery code hợp lệ?"}
    F -->|Có| G["Kiểm tra các điều kiện cần + tiêu thụ code một lần"]
    F -->|Không| H["Quy trình kiểm tra quyền khôi phục nâng cao"]
    E --> I["Đánh giá rủi ro và quyền khôi phục"]
    G --> I
    H --> I
    I --> J{"Đủ điều kiện theo chính sách?"}
    J -->|Không| K["Từ chối/điều tra, hỗ trợ bằng kênh tin cậy"]
    J -->|Có| L["Cấp grant ngắn hạn: chỉ được bind MFA mới"]
    L --> M["Đăng ký authenticator mới"]
    M --> N["Kiểm chứng quyền kiểm soát authenticator mới"]
    N --> O["Commit thay đổi, thu hồi bằng chứng cũ cần thu hồi"]
    O --> P["Thông báo, xử lý phiên và theo dõi"]
```

### 6.1. Không đồng nhất “đủ điều kiện khôi phục” với “đã đăng nhập”

Một recovery code đúng có thể chứng minh người dùng giữ một bí mật dự phòng; nó **không nhất thiết thay thế tất cả các yếu tố** theo chính sách của dịch vụ. Ví dụ, tài khoản dùng mật khẩu + TOTP có thể yêu cầu mật khẩu hợp lệ **và** recovery code để mở luồng đăng ký TOTP mới.

Với tài khoản dùng passkey làm phương thức xác thực chính, không nên mặc định một recovery code đơn lẻ cho phép tạo mật khẩu và chiếm toàn bộ tài khoản. **Chính sách cần xác định cụ thể loại tài khoản, các bằng chứng đủ dùng và quyền mà grant khôi phục cấp**.

### 6.2. Recovery grant có phạm vi hẹp

Sau khi xác minh điều kiện khôi phục, tạo một **grant có mục đích riêng**. Grant không phải session đăng nhập đầy đủ:

```text
purpose     = bind_replacement_mfa
account_id  = tài khoản đã được xác định bởi server
expires_at  = hạn ngắn, do chính sách quyết định
used_at     = chưa sử dụng
scope       = đăng ký/kiểm chứng authenticator mới
issued_from = phương thức và sự kiện khôi phục đã được phê duyệt
```

Grant cần ngẫu nhiên đủ entropy hoặc được ký/xác thực bằng cơ chế an toàn, có kiểm soát một lần khi phù hợp, gắn phiên giao dịch/CSRF protection nếu dùng cookie. Không cho grant đổi email, chuyển tiền, xuất dữ liệu, tắt mọi chính sách bảo vệ hoặc cấp access token ứng dụng đầy đủ trước khi đạt điều kiện xác thực.

### 6.3. Verify authenticator mới trước khi hoàn tất

Với TOTP, hiển thị secret mới qua kênh bảo mật rồi yêu cầu người dùng nhập **một mã hiện tại** để chứng minh ứng dụng authenticator đã nhận secret. Không lưu seed TOTP dạng rõ trong log; bảo vệ secret khi lưu bằng cơ chế quản lý khóa phù hợp.

Với WebAuthn/passkey/FIDO2, hoàn tất **nghi thức đăng ký và xác minh attestation/challenge/chính sách** qua thư viện phù hợp, ràng buộc đúng tài khoản và nguồn gốc (origin/rpId). Không tự coi việc client gửi một public key hay tên thiết bị là đã chứng minh kiểm soát authenticator.

Chỉ sau khi kiểm chứng authenticator mới và các bước bảo vệ đáp ứng chính sách, cập nhật danh sách MFA, thu hồi grant và ghi audit event. Trong trường hợp có nghi ngờ chiếm quyền, có thể cần xem xét giữ authenticator cũ tạm thời, chờ xét duyệt hoặc thông báo trên kênh tin cậy **trước khi** vô hiệu; lựa chọn này phụ thuộc threat model.

## 7. Khôi phục khi còn một phiên đăng nhập hợp lệ

Một phiên hiện tại có thể giúp người dùng vào trang “Bảo mật tài khoản”, nhưng **session tồn tại không tự chứng minh người đang thao tác là chủ hợp pháp**. Phiên có thể bị đánh cắp, cookie có thể bị lộ, hoặc thiết bị còn đăng nhập đang nằm trong tay người khác.

Việc xóa/đổi phương thức MFA là **hành động nhạy cảm**. Nên cân nhắc:

- Yêu cầu **reauthentication hoặc step-up** bằng authenticator còn dùng được trước khi xóa yếu tố cũ.
- Đánh giá **độ mới của lần xác thực** và bối cảnh thiết bị/rủi ro, không dựa chỉ vào `session_id` tồn tại.
- Nếu không còn authenticator nào, chuyển sang **luồng recovery có kiểm soát**, không biến session cũ thành quyền gỡ MFA vô điều kiện.
- Gửi thông báo thay đổi qua kênh đã xác minh và cho phép người dùng báo cáo thao tác đáng ngờ.
- Thu hồi/giới hạn các phiên có rủi ro, rotate session token và tránh session fixation khi nâng cấp quyền.

**Không** coi yêu cầu đổi mật khẩu đã xác minh là bằng chứng tự động được phép tắt MFA. Mật khẩu và MFA là các lớp bảo vệ khác nhau.

## 8. Khôi phục thủ công khi đã mất hết phương án dự phòng

Đây thường là tình huống có **rủi ro chiếm đoạt cao nhất**. Không có một câu hỏi bảo mật hay quy trình xác minh qua email áp dụng an toàn cho mọi mức độ bảo đảm.

### 8.1. Thiết kế chính sách phục hồi theo mức rủi ro

| Loại tài khoản | Điều nên cân nhắc | Không nên làm |
| --- | --- | --- |
| Tài khoản cá nhân rủi ro thấp | Kênh khôi phục đã đăng ký, kiểm tra bổ sung, hạn mức và thông báo | Dựa vào thông tin công khai dễ biết như ngày sinh |
| Tài khoản học tập có dữ liệu cá nhân | Bằng chứng độc lập theo chính sách, thời gian chờ hoặc hỗ trợ xác minh khi cần | Cấp toàn quyền chỉ vì biết email + mật khẩu |
| Tài khoản quản trị viên | Nhiều bên phê duyệt, danh tính nội bộ/IdP, bước xác thực có mức bảo đảm cao | Cho một nhân viên hỗ trợ tắt MFA mà không audit |
| Tài khoản doanh nghiệp/SSO | Khôi phục tại nhà cung cấp danh tính được ủy quyền, theo quy trình tổ chức | Ứng dụng phụ thuộc tự sinh “mật khẩu dự phòng” bỏ qua IdP |
| Tài khoản đang có dấu hiệu chiếm quyền | Bảo toàn chứng cứ, cô lập đường khôi phục rủi ro và xác minh bằng kênh độc lập | Gửi grant tới email/điện thoại vừa bị nghi chiếm |

Mức bảo đảm của tài khoản có thể liên quan quy định/nội quy riêng. Cần đối chiếu chính sách và các chuẩn xác thực đang áp dụng; không khẳng định một bộ giấy tờ hoặc cuộc gọi video **mặc nhiên** đáp ứng mọi mức bảo đảm.

### 8.2. Chống social engineering ở bộ phận hỗ trợ

Nhân viên hỗ trợ thường bị yêu cầu “giải quyết gấp, xóa MFA giúp tôi”. Những dữ kiện như họ tên, email, tên lớp, số đơn hàng, lịch sử đăng nhập hoặc địa chỉ có thể **đã bị lộ** hoặc dễ được thu thập. Chúng có thể hỗ trợ điều tra nhưng không nên là bằng chứng duy nhất cho phép thay đổi MFA.

Quy trình thủ công nên có:

1. **Phân định rõ quyền**: nhân viên tuyến đầu không thể một mình trực tiếp gỡ MFA/đăng ký authenticator mới cho tài khoản đặc quyền.
2. Bằng chứng độc lập phù hợp với cấp độ bảo đảm; xác minh qua **kênh đã đăng ký trước đó**, không dùng địa chỉ mới do người gọi cung cấp mà chưa xác nhận.
3. **Dual control/four-eyes** hoặc phê duyệt cấp cao với tài khoản nhạy cảm; log người phê duyệt, lý do và tham chiếu ticket.
4. Grant **hạn chế và có thời hạn**, thay vì tắt MFA vô hạn rồi nhắn người dùng “tự bật lại”.
5. Thông báo trên kênh tin cậy, khả năng đánh dấu yêu cầu gian lận và cơ chế ngưng khôi phục khi phát hiện mâu thuẫn.
6. Audit và rà soát định kỳ các hành động hỗ trợ; tránh lưu bản sao giấy tờ tùy thân vượt mục đích/thời hạn cần thiết.

**Không chỉ dựa vào email hoặc SMS có thể đã bị chiếm** khi nguy cơ đã thể hiện chính kênh đó bị xâm nhập. Nếu không thể xác minh đủ, một kết quả an toàn có thể là **không khôi phục ngay** và cung cấp quy trình giải quyết có giám sát.

### 8.3. Thời gian chờ không thay thế xác minh

Một số hệ thống áp dụng **delay/cooling-off period** trước khi thay đổi yếu tố xác thực. Nó tạo cơ hội gửi cảnh báo và can thiệp, nhưng không giúp một yêu cầu thiếu bằng chứng trở nên hợp lệ. Thời gian chờ chỉ hữu ích khi kết hợp với kênh thông báo tin cậy, cơ chế phản đối/khóa khẩn cấp và đánh giá rủi ro tương xứng.

## 9. Phân biệt reset token, recovery code và TOTP

| Bí mật/cơ chế | Nguồn hoặc vòng đời | Mục đích | Cách bảo vệ và lưu trữ |
| --- | --- | --- | --- |
| **Password** | Người dùng chọn; có thể dùng lâu | Yếu tố “biết” | Password hashing có salt/work factor: Argon2id, scrypt, bcrypt, PBKDF2 |
| **TOTP seed** | Secret chia sẻ khi enroll; sinh mã theo thời gian | Authenticator OTP | Cần bảo vệ secret khi lưu; không thể verify TOTP nếu chỉ giữ hash một chiều của seed |
| **Mã TOTP 6 chữ số** | Giá trị ngắn, thay đổi định kỳ | Chứng minh sở hữu seed trong thời gian ngắn | Giới hạn thử, cửa sổ thời gian, replay control; không coi là recovery code entropy cao |
| **Recovery code CSPRNG** | Bộ mã được cấp khi enroll, thường tồn tại đến khi dùng/thu hồi | Phương thức dự phòng cho bước khôi phục | Digest/HMAC của code, gắn tài khoản, một lần, rate limit, không hiển thị lại |
| **Password-reset token** | Bí mật ngẫu nhiên, cấp khi yêu cầu reset | Đặt mật khẩu mới | Digest, hạn ngắn, một lần, đúng tài khoản/mục đích |
| **Recovery grant** | Sau khi đạt điều kiện phục hồi | Chỉ cho phép bind MFA mới | Scope hẹp, TTL ngắn, kiểm tra lần dùng và trạng thái |
| **Session token** | Sau khi xác thực hoàn tất | Truy cập dịch vụ theo quyền đã cấp | Bảo vệ cookie, expiry/rotation/revocation, không dùng thay bằng chứng khôi phục một cách mặc định |

### Tại sao không dùng SHA-256 cho mọi bí mật?

Recovery code đủ entropy do CSPRNG tạo có thể được lưu dưới dạng SHA-256 digest, vì việc đoán trực tiếp giá trị 128–256 bit gần như không khả thi với mô hình brute force thông thường.

**Mật khẩu** con người chọn thường không có entropy tương đương; nếu lưu `SHA256(password)`, người tấn công có bản sao database có thể thử các mật khẩu phổ biến với tốc độ lớn. Password hashing cần work factor (và nếu có thể, memory hardness) cùng salt riêng.

**TOTP seed** cần được lấy ra để tính/xác minh mã TOTP; thường phải bảo vệ bằng encryption có quản lý khóa và phân quyền phù hợp, thay vì chỉ lưu một hash không thể truy xuất seed.

Những bí mật này có vòng đời và threat model khác nhau; không chọn thuật toán chỉ theo việc chúng đều được gọi chung là “token”.

## 10. Luồng ứng dụng: kiểm soát replay, privilege escalation và thay đổi đồng thời

Ở quy mô nhiều instance, cần suy nghĩ về **thao tác nguyên tử**, **trạng thái giao dịch** và **quyền hạn tối thiểu**.

### 10.1. State machine minh họa

```text
NORMAL_MFA_ENABLED
   |
   | yêu cầu khôi phục, rate limit và xác minh bằng chứng
   v
RECOVERY_PENDING
   |
   | phê duyệt theo policy, tạo grant giới hạn
   v
RECOVERY_AUTHORIZED
   |
   | enroll + verify authenticator mới
   v
NEW_FACTOR_VERIFIED
   |
   | transaction: bind mới, xử lý factor cũ, revoke grant
   v
RECOVERED_MFA_ENABLED

Nhánh từ chối/hết hạn/hủy: REJECTED_OR_EXPIRED
   -> Không được cấp quyền ứng dụng đầy đủ.
```

Không cho phép request thứ hai đi từ `RECOVERY_PENDING` thẳng tới `RECOVERED_MFA_ENABLED` chỉ vì có `account_id` giống nhau. Mỗi bước cần kiểm tra quyền và **phiên bản trạng thái hiện tại** ở server.

### 10.2. Tiêu thụ grant và commit authenticator

- Có thể dùng **optimistic locking/transaction** theo version của bản ghi bảo mật để tránh hai lần enroll đồng thời ghi đè hoặc tái kích hoạt một authenticator đã thu hồi.
- Đảm bảo recovery grant **chỉ dùng cho mục đích và account đã cấp**. Không tin `account_id`/`purpose`/`scope` chỉ vì client đưa chúng vào JSON.
- Thu hồi grant ngay khi hoàn tất, hết hạn hoặc tài khoản bị khóa do rủi ro; không để grant sống mãi trong tab trình duyệt.
- Việc tạo authenticator mới phải có **bằng chứng kiểm soát authenticator**; không đơn thuần ghi seed/public key bất kỳ.
- Không mở session đầy đủ trước khi bước MFA và các bước đánh giá rủi ro hoàn tất theo chính sách.

### 10.3. Race condition trong khôi phục

Giả sử kẻ tấn công có một recovery code đã bị lộ và đồng thời gửi hai request. Nếu server thực hiện `SELECT code unused` rồi sau đó `UPDATE used_at` riêng lẻ, cả hai request có thể cho rằng code còn hợp lệ.

Vì vậy bước **claim code** phải atomic; sau khi claim, grant cần ràng buộc với đúng một recovery flow và không bị dùng lại. Một mã đã dùng có thể không hoàn tất recovery vì người dùng đóng tab; đây là **đánh đổi an toàn/UX** nên giải quyết bằng mã dự phòng khác hoặc đường khôi phục hợp lệ, không “đặt lại used_at=NULL” theo yêu cầu hỗ trợ chưa xác minh.

## 11. Thông báo, phiên đăng nhập và an toàn sau khi phục hồi

Khôi phục MFA không chỉ kết thúc ở việc lưu seed mới.

### 11.1. Những hành động cần đánh giá sau khi bind MFA mới

1. **Thông báo thay đổi MFA** tới các kênh đã được xác minh và có khả năng vẫn an toàn, nêu thời gian và cách phản hồi nếu không phải chủ tài khoản thực hiện.
2. Xem lại **authenticator cũ**: thu hồi yếu tố đã mất/nghi lộ theo chính sách; không thu hồi các yếu tố độc lập còn an toàn một cách máy móc nếu làm tăng rủi ro khóa người dùng.
3. **Thu hồi grant** và các mã dự phòng đã tiêu thụ; khi tạo bộ recovery code mới, vô hiệu hóa bộ cũ theo quy tắc đã công bố.
4. Xem xét **thu hồi session/refresh token** hoặc yêu cầu xác thực lại cho các phiên có rủi ro, đặc biệt khi nghi ngờ tài khoản bị chiếm.
5. Áp dụng **step-up/reauthentication** cho những thao tác nhạy cảm ngay sau phục hồi nếu mức rủi ro cao.
6. Lưu **audit event** có thời gian, loại phương thức, tác nhân/hành động hỗ trợ và kết quả, nhưng không chứa mã bí mật hoặc token.

**Nếu người dùng bị mất MFA vì thiết bị bị đánh cắp**, nên đánh giá nguy cơ phiên trên chính thiết bị đó đang còn hoạt động. Đổi TOTP seed mà không vô hiệu phiên bị đánh cắp có thể không chặn kẻ tấn công tiếp tục sử dụng session.

### 11.2. Tránh account enumeration và quấy rối bằng yêu cầu khôi phục

Không cho endpoint `/mfa/recovery/request` trả khác nhau kiểu “email này có bật MFA” và “email không tồn tại” nếu thông tin đó không được phép công khai. Thời gian xử lý cũng có thể rò trạng thái nếu một nhánh trả về ngay còn nhánh kia gọi KDF hay gửi email.

Áp dụng giới hạn yêu cầu theo nhiều chiều (tài khoản/định danh được chuẩn hóa, IP/nguồn, hệ thống) và giới hạn gửi thông báo. Không khóa vĩnh viễn MFA chỉ vì có người lạ liên tục yêu cầu recovery: đây có thể là hình thức **denial of service** đối với chủ tài khoản.

### 11.3. Trường hợp bắt buộc điều tra

Nếu có nhiều lần yêu cầu xóa MFA, thay đổi số điện thoại/email, truy cập từ thiết bị/mạng lạ, thất bại mật khẩu bất thường hoặc có dấu hiệu nhân viên hỗ trợ bị lừa, hãy **tăng mức kiểm tra và cân nhắc dừng tự động phục hồi**. Không dùng riêng IP hoặc GeoIP làm bằng chứng gian lận: VPN, mạng dùng chung và di chuyển hợp lệ có thể tạo tín hiệu sai.

## 12. Tích hợp với password hashing và nâng cấp hash an toàn

Khôi phục MFA là **quy trình chứng minh quyền truy cập**, còn password hashing là **cách lưu/xác minh mật khẩu**. Cả hai phải phối hợp nhưng không thay thế nhau.

| Yếu tố hệ thống | Vai trò | Không nên nhầm với |
| --- | --- | --- |
| **Argon2id/scrypt** | Password hashing memory-hard, salt riêng và tham số CPU/RAM | Mã dự phòng MFA hoặc reset token |
| **bcrypt** | Password hashing theo cost, salt lưu trong chuỗi hash; lưu ý giới hạn byte ở nhiều thư viện | Phép mã hóa có thể giải mã mật khẩu |
| **PBKDF2-HMAC-SHA256** | Password KDF với salt và số vòng lặp để verify mật khẩu | SHA-256 digest của recovery code entropy cao |
| **Recovery code** | Bí mật dự phòng được sinh ngẫu nhiên và dùng một lần | Mật khẩu người dùng hoặc mã TOTP ngắn |
| **Risk engine/rate limit** | Giới hạn thử trực tuyến và hành vi phục hồi bất thường | Bảo vệ chống crack hash ngoại tuyến khi DB bị lộ |
| **MFA/step-up** | Bổ sung bằng chứng xác thực cho login hoặc thao tác nhạy cảm | Một lần verify mật khẩu thành công |

### 12.1. Không reset MFA tự động chỉ vì mật khẩu được đổi

Khi người dùng đặt lại mật khẩu hợp lệ, tạo password hash **mới** với salt ngẫu nhiên và work factor hiện hành. Nhưng **không tự coi reset mật khẩu là bằng chứng cho phép xóa MFA**. Nếu đang mất cả mật khẩu lẫn MFA, chuyển sang nhánh phục hồi có chính sách riêng và mức kiểm tra phù hợp.

### 12.2. Rehash mật khẩu cũ khi phù hợp

Nếu người dùng vẫn biết mật khẩu và verify thành công với một hash lịch sử, có thể nâng cấp sau xác minh:

```mermaid
flowchart TD
    A["Nhập mật khẩu trong bước xác minh hợp lệ"] --> B["Verify bằng thuật toán/salt/cost đã lưu"]
    B --> C{"Khớp?"}
    C -->|Không| D["Từ chối, không cho bắt đầu recovery"]
    C -->|Có| E{"Hash cần nâng cấp?"}
    E -->|Có| F["Hash mới bằng mật khẩu vừa verify, salt mới/cost hiện tại"]
    F --> G["Cập nhật có điều kiện, tránh ghi đè thay đổi đồng thời"]
    E -->|Không| H["Giữ hash hiện tại"]
    G --> I["Tiếp tục xác minh độc lập cho khôi phục MFA"]
    H --> I
```

Nếu mật khẩu **không biết**, không có cách biến một verifier cũ thành `Argon2id(password_gốc)` từ digest đơn thuần. Cần đặt lại mật khẩu bằng quy trình được xác minh; **không bao giờ giải mã hash** để gửi lại mật khẩu.

### 12.3. Chi phí xác minh và DoS

Argon2id/scrypt có thể tiêu tốn RAM đáng kể; bcrypt/PBKDF2 cần CPU. Các endpoint recovery có thể bị bot thử mật khẩu hoặc mã. Hãy hạn chế số tác vụ KDF đồng thời, kiểm tra kích thước input, áp dụng rate limit và giới hạn bộ nhớ, đồng thời không giảm cost một cách âm thầm khi bị tấn công.

## 13. Logging, riêng tư và kiểm toán

Quy trình khôi phục có thể xử lý thông tin cực kỳ nhạy cảm: phương thức xác thực, mã dự phòng, thông tin liên hệ và hồ sơ hỗ trợ. Do đó, chỉ ghi những gì cần thiết.

### 13.1. Sự kiện nên theo dõi

```text
mfa_recovery_requested
mfa_recovery_method_selected
mfa_recovery_code_redeemed        # Không có giá trị code rõ
mfa_recovery_evidence_approved
mfa_recovery_rejected
mfa_recovery_grant_issued
mfa_replacement_enrollment_started
mfa_replacement_verified
mfa_recovery_completed
mfa_recovery_grant_revoked
mfa_recovery_suspicious_activity
```

Thông tin audit có thể gồm `event_id`, mốc thời gian UTC, `account_id` nội bộ, loại phương án phục hồi, chính sách áp dụng, trạng thái, nguồn rủi ro ở mức tối thiểu, người/phương thức phê duyệt và tham chiếu ticket.

**Không ghi** mật khẩu, recovery code rõ, TOTP seed, reset token, khóa HMAC/pepper, session cookie, mã OTP hoặc ảnh giấy tờ tùy thân vào log ứng dụng. Nếu cần xử lý bằng chứng danh tính, phải có kho dữ liệu riêng được phân quyền, thời hạn lưu, mục đích và quy trình xóa.

### 13.2. Giám sát bất thường

Theo dõi tần suất yêu cầu recovery theo account và nguồn mạng; số lần code sai, grant hết hạn, thao tác hỗ trợ thủ công, thay đổi MFA hàng loạt, số tài khoản bị khóa nhầm và **độ trễ xử lý**. Phân biệt giữa sự cố người dùng mất thiết bị với chiến dịch thử nhiều tài khoản để tránh chặn hàng loạt người dùng hợp lệ cùng một gateway.

## 14. Kiểm thử bảo mật khôi phục MFA

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| M-01 | Người dùng còn khóa dự phòng hợp lệ | Có thể phục hồi theo quyền và chính sách; không xóa toàn bộ MFA một cách tự động |
| M-02 | Recovery code đúng, chưa dùng | Có thể **tiếp tục luồng khôi phục hạn chế** khi các điều kiện khác cũng đúng |
| M-03 | Recovery code sai hoặc bị sửa một ký tự | Bị từ chối, tăng bộ đếm phù hợp |
| M-04 | Một recovery code đã dùng được gửi lại | Không được chấp nhận lần thứ hai |
| M-05 | Hai request cùng redeem một code | Tối đa một lần claim thành công |
| M-06 | Code của tài khoản A được dùng cho tài khoản B | Không cấp quyền do ràng buộc account |
| M-07 | Code reset mật khẩu được đưa vào API MFA recovery | Không hợp lệ do sai purpose |
| M-08 | Người dùng thiếu tất cả authenticator và recovery codes | Không tự động bỏ qua MFA; chuyển thủ tục kiểm tra nâng cao |
| M-09 | Nhân viên hỗ trợ chỉ biết tên/email/đơn hàng | Không có quyền xóa MFA nếu thiếu bằng chứng độc lập |
| M-10 | Kẻ tấn công biết mật khẩu nhưng không có yếu tố phục hồi | Không đăng ký được authenticator mới |
| M-11 | Grant đã hết hạn/đã dùng/của account khác | Không thể hoàn tất bind MFA |
| M-12 | Grant chỉ có scope bind MFA cố truy cập API dữ liệu | Bị từ chối do không có session đầy đủ |
| M-13 | TOTP seed mới chưa được xác nhận bằng mã hiện tại | Không hoàn tất đăng ký TOTP |
| M-14 | WebAuthn registration challenge/origin không hợp lệ | Không lưu authenticator mới |
| M-15 | Khôi phục thành công | Có audit, thông báo, thu hồi grant, xử lý phiên theo chính sách |
| M-16 | Mật khẩu được reset trong khi MFA recovery đang mở | Không tự hạ điều kiện MFA; kiểm soát thay đổi trạng thái đồng thời |
| M-17 | Tài khoản dùng SSO/IdP | Tôn trọng ranh giới IdP, không phát hành bypass cục bộ |
| M-18 | Email/điện thoại phục hồi bị nghi đã chiếm | Không tự chuyển grant sang chính kênh bị nghi ngờ |
| M-19 | Bot gửi nhiều yêu cầu hồi phục cùng lúc | Rate limit, hạn mức KDF, quota gửi thông báo còn hiệu lực |
| M-20 | Thay MFA nhưng phiên cũ trên thiết bị mất còn hợp lệ | Xử lý/revoke session theo rủi ro, không để đường chiếm quyền còn mở |

### Unit test minh họa cho mã dự phòng

```python
def test_generated_recovery_codes_are_distinct_and_hashable():
    plain, stored = issue_recovery_codes()
    assert len(plain) == CODE_COUNT
    assert len(stored) == CODE_COUNT
    assert len(set(plain)) == CODE_COUNT
    assert len(set(stored)) == CODE_COUNT
    assert all(
        recovery_code_digest(code) == digest
        for code, digest in zip(plain, stored)
    )
```

Test trên phát hiện một số lỗi dùng salt/code cố định nhưng **không chứng minh chất lượng CSPRNG**. Với giá trị 128 bit ngẫu nhiên, xác suất trùng vẫn khác 0 về mặt toán học nhưng rất nhỏ. Các test thực thi quan trọng khác cần kiểm tra transaction dùng một lần, ràng buộc account/purpose, tính giới hạn của grant và tình huống nhiều request cạnh tranh.

## 15. Tình huống thực tế: mất điện thoại, biết mật khẩu nhưng email có rủi ro

Một học viên làm mất điện thoại có ứng dụng TOTP. Người này vẫn nhớ mật khẩu nhưng báo rằng email thường dùng cũng bị truy cập lạ. Hệ thống có ba lựa chọn:

**A.** Nhập đúng mật khẩu và nhấn “Tôi mất MFA”; hệ thống tắt TOTP ngay.

**B.** Gửi mã xác minh vào email cũ rồi tự động xóa MFA nếu mã được nhập đúng.

**C.** Kiểm tra có authenticator hoặc recovery code dự phòng đã đăng ký không. Nếu không có, chuyển quy trình chứng minh quyền phục hồi theo chính sách; không dựa vào email đang bị nghi chiếm. Sau khi đủ điều kiện, cấp grant chỉ để enroll MFA mới, xác minh authenticator mới, cập nhật có điều kiện, thông báo và xử lý các phiên rủi ro.

**Hướng phù hợp là C.** A biến mật khẩu bị lộ thành đường tắt bỏ MFA. B có thể trao quyền cho kẻ đã chiếm email. C cho phép giữ mức bảo vệ của tài khoản trong khi vẫn mở một đường khôi phục có kiểm chứng.

### Câu hỏi phân tích

1. Vì sao “biết mật khẩu” chưa đủ chứng minh người yêu cầu là chủ tài khoản?
2. Nếu recovery code đã bị phishing, những lớp bảo vệ nào còn có thể giảm rủi ro?
3. Khi nào email/SMS chỉ nên dùng làm **thông báo**, không phải bằng chứng duy nhất?
4. Vì sao một grant phục hồi không nên là session ứng dụng đầy đủ?
5. Vì sao phải chứng minh kiểm soát TOTP/passkey mới trước khi commit thay đổi?
6. Tại sao thay MFA mới nhưng giữ session đã bị đánh cắp là chưa xử lý đủ sự cố?
7. Nếu mất cả password lẫn MFA, đội hỗ trợ có thể “reset cả hai” chỉ dựa trên ngày sinh không?
8. Bản ghi audit phải có những trường gì và tuyệt đối không được giữ những dữ liệu nào?

## 16. Checklist triển khai và kết luận

- [ ] Người dùng được hướng dẫn đăng ký authenticator dự phòng hoặc lấy recovery codes **ngay khi bật MFA**.
- [ ] Recovery codes do CSPRNG tạo, đủ entropy, hiển thị một lần, lưu digest, ràng buộc account và purpose.
- [ ] Code được **tiêu thụ nguyên tử**, không replay/đổi account/cross-purpose.
- [ ] Mã dự phòng, reset token và recovery grant có **vòng đời/phạm vi khác nhau**.
- [ ] Khôi phục mất MFA không tự động được mở chỉ bằng reset mật khẩu hay biết email.
- [ ] Phương án tự phục hồi phù hợp được phân biệt với phương án mất toàn bộ yếu tố cần kiểm tra nâng cao.
- [ ] Nhân viên hỗ trợ có policy, phân quyền, phê duyệt và audit; không dựa vào câu hỏi bảo mật/PII dễ tra cứu làm bằng chứng duy nhất.
- [ ] Grant phục hồi có scope hẹp, TTL và kiểm soát trạng thái; không tự cấp quyền truy cập dữ liệu.
- [ ] Authenticator mới phải được **kiểm chứng** trước khi lưu và hoàn tất khôi phục.
- [ ] Có thông báo, xử lý phiên, thu hồi grant/secret và đường phản đối khi phát hiện thay đổi gian lận.
- [ ] API và hệ thống gửi thông báo có rate limit, hạn mức CPU/RAM và bảo vệ account enumeration.
- [ ] Không log mã khôi phục, mật khẩu, TOTP seed, pepper, token hoặc cookie.
- [ ] Password mới/rehash dùng Argon2id hoặc KDF phù hợp, **salt mới và work factor hiện hành**; không giải mã password hash.
- [ ] Quy trình có test race, replay, SSO, MFA factor binding, session theft và false positive.

**Điểm cần ghi nhớ:** **khôi phục khi mất MFA phải được bảo vệ như một luồng xác thực nhạy cảm**. Ưu tiên phương thức dự phòng đã đăng ký; khi dùng recovery code, bảo đảm entropy CSPRNG, lưu digest và một lần sử dụng; khi không còn phương thức, tăng mức chứng minh và kiểm tra thay vì tự động bỏ MFA. Sau khi đủ điều kiện, chỉ cấp grant hạn chế, yêu cầu kiểm chứng authenticator mới, xử lý phiên và thông báo. Những biện pháp này **bổ sung**, không thay thế password hashing mạnh với salt và cost phù hợp.

### Tài liệu tham khảo

- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA recovery, backup codes, thay đổi phương thức và phòng chống bỏ qua MFA.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — token khôi phục, chống liệt kê tài khoản, thời hạn và một lần sử dụng.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — reauthentication, bảo vệ đăng nhập và quản lý hành vi bất thường.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salt và work factor.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — thiết lập/thay thế authenticator, khôi phục và các mức bảo đảm liên quan (đối chiếu phiên bản áp dụng).
- W3C, [Web Authentication: An API for accessing Public Key Credentials](https://www.w3.org/TR/webauthn-3/) — đăng ký và xác minh WebAuthn/passkey theo relying party.
- Python, [`secrets` module](https://docs.python.org/3/library/secrets.html) — tạo code ngẫu nhiên mật mã.
