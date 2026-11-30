# Xóa dữ liệu xác thực trong vòng đời mật khẩu

**Chương:** Vòng đời mật khẩu  
**Chủ đề:** Xóa dữ liệu xác thực  
**Phạm vi:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu trữ và xác minh mật khẩu an toàn, phân biệt password hashing với mã hóa thông thường, quản lý salt, tham số chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **những dữ liệu xác thực cần xóa hoặc vô hiệu hóa** khi người dùng đổi mật khẩu, đăng xuất, gỡ phương thức xác thực hay xóa tài khoản.
2. Phân biệt ba kết quả khác nhau: **ngừng cho phép xác thực**, **xóa dữ liệu ở hệ thống đang hoạt động** và **xử lý dữ liệu còn trong bản sao, cache, log, backup**.
3. Thiết kế quy trình xóa có kiểm tra danh tính, phân quyền, tính nhất quán, khả năng thử lại, ghi nhận bằng chứng và tránh phục hồi nhầm dữ liệu đã xóa.
4. Giải thích vai trò của password hash, salt, pepper, token, TOTP, passkey, session và backup trong yêu cầu xóa.
5. Đánh giá rủi ro nếu dữ liệu xác thực vẫn còn tồn tại sau khi giao diện thông báo “đã xóa”.

## 1. Xóa dữ liệu xác thực là xóa những gì?

Trong một hệ thống đăng nhập bằng mật khẩu, “dữ liệu xác thực” không chỉ là cột `password_hash`. Nó còn bao gồm các giá trị cho phép chứng minh hoặc tái tạo quyền truy cập, những bản ghi dùng để khôi phục tài khoản và dữ liệu liên quan đến trạng thái phiên.

Ví dụ: người dùng đổi mật khẩu nhưng hệ thống vẫn chấp nhận refresh token đã cấp trước đó; hoặc tài khoản bị xóa khỏi bảng người dùng nhưng bản ghi TOTP secret và password reset token vẫn tồn tại trong một dịch vụ riêng. Khi đó **tác vụ xóa chưa hoàn tất về mặt bảo mật**.

Cần phân loại trước khi triển khai:

| Loại dữ liệu | Ví dụ | Hành động khi xóa thông tin xác thực liên quan |
| --- | --- | --- |
| Bộ xác minh mật khẩu | Argon2id/bcrypt/scrypt/PBKDF2 hash, salt và tham số chi phí | Xóa bản ghi xác minh tương ứng; loại bỏ cả phiên bản hash cũ hoặc lịch sử hash nếu còn lưu |
| Bí mật dùng để xác thực đa yếu tố | TOTP seed, mã khôi phục MFA, khóa thiết bị do máy chủ giữ | Xóa bí mật, vô hiệu hóa mã khôi phục chưa dùng; bảo đảm không có đường xác thực thay thế còn hiệu lực |
| Thông tin passkey/WebAuthn | Credential ID, public key, sign counter và metadata liên kết | Gỡ đăng ký credential trên máy chủ; lưu ý khóa riêng thường ở thiết bị người dùng, ngoài quyền xóa của máy chủ |
| Token phục hồi | Reset-password token, email verification token, magic link, mã OTP | Vô hiệu hóa và xóa bản ghi/token hash tương ứng, bao gồm bản đang nằm trong cache |
| Phiên đăng nhập | Session ID, refresh token, remember-me token, thiết bị tin cậy | Thu hồi phiên/token có liên quan; xử lý quy tắc hiệu lực của access token |
| Dữ liệu chống lạm dụng | Bộ đếm đăng nhập thất bại, trạng thái giới hạn thử, risk signal | Xóa, rút gọn hoặc lưu đến hạn theo mục đích và chính sách đã xác định; không giữ vô thời hạn mặc định |
| Bản sao dữ liệu | Cache, bản đọc phụ, chỉ mục tìm kiếm, hàng đợi, báo cáo, backup | Có cơ chế xóa/đồng bộ/đặt hạn lưu cụ thể; tránh tái tạo bí mật từ nguồn cũ |
| Log và dấu vết kiểm toán | Sự kiện đăng nhập, đổi mật khẩu, yêu cầu xóa | Không ghi bí mật vào log; chỉ giữ metadata tối thiểu trong thời hạn cần thiết, theo quy định áp dụng |

**Phân biệt quan trọng:** salt của password hash thường **không phải bí mật**; pepper (nếu dùng) thường là **bí mật dùng chung được quản lý bên ngoài cơ sở dữ liệu**. Xóa tài khoản không đồng nghĩa xóa pepper dùng chung, vì làm vậy có thể khiến các tài khoản khác không xác minh được. Hãy xóa **liên kết và bộ xác minh của tài khoản**, còn việc xoay vòng pepper phải theo kế hoạch quản lý khóa riêng.

## 2. Xác định đúng sự kiện và phạm vi xóa

Không phải mọi sự kiện đều cần xóa cùng một tập dữ liệu. Điều quan trọng là định nghĩa kết quả mong muốn **trước** khi viết lệnh SQL.

| Sự kiện | Dữ liệu thường cần cập nhật/xóa | Quyền truy cập còn lại |
| --- | --- | --- |
| Đăng xuất một thiết bị | Phiên hiện tại, refresh token hoặc remember-me token gắn với thiết bị | Các thiết bị khác có thể tiếp tục theo lựa chọn sản phẩm |
| Đăng xuất khỏi mọi thiết bị | Tất cả phiên và refresh token đang hiệu lực | Yêu cầu đăng nhập lại trên các thiết bị |
| Đổi mật khẩu | Thay hash cũ bằng hash mới có salt mới; thu hồi reset token còn hiệu lực; xử lý phiên cũ theo chính sách | Phiên cũ có thể phải bị thu hồi, nhất là sau nghi ngờ lộ mật khẩu |
| Đặt lại mật khẩu sau quên mật khẩu | Tiêu thụ token reset một lần; thay hash; thu hồi các đường truy cập rủi ro | Không cho token reset đã dùng hoạt động lại |
| Gỡ phương thức MFA/passkey | Xóa đúng credential hoặc seed và mã khôi phục liên quan; cập nhật trạng thái MFA | Các phương thức còn lại phải đủ để xác thực theo chính sách |
| Vô hiệu hóa tài khoản | Chặn xác thực và thu hồi phiên/token | Tài khoản có thể còn dữ liệu để phục hồi có kiểm soát |
| Xóa tài khoản | Chặn truy cập; xóa các bộ xác minh, token, phương thức MFA và dữ liệu liên quan trong phạm vi đã định; xử lý các bản sao | Không thể dùng thông tin cũ để đăng nhập hoặc khôi phục tài khoản đã xóa |
| Ứng phó sự cố lộ credential | Thu hồi phiên/token, buộc thay mật khẩu hoặc phương thức xác thực phù hợp, loại bỏ credential bị lộ | Chỉ cho phép truy cập lại sau các điều kiện bảo mật mới |

Không nên tự động coi một sự kiện **đổi mật khẩu** là yêu cầu xóa **tài khoản**. Ngược lại, nếu người dùng chọn “xóa tài khoản”, chỉ đặt cờ `deleted_at` trong bảng `users` mà vẫn giữ nguyên password hash và refresh token **chưa phải** là xóa dữ liệu xác thực.

## 3. Mô hình đe dọa khi xóa không đầy đủ

Đặt câu hỏi: kẻ tấn công có thể giữ lại hoặc sử dụng dữ liệu cũ theo con đường nào?

**Tình huống A — Token còn hiệu lực sau khi đổi mật khẩu.**  
Một người dùng biết thiết bị đã bị mất nên đổi mật khẩu. Nếu refresh token cũ vẫn đổi được sang access token mới, kẻ đang giữ thiết bị có thể tiếp tục đăng nhập mà không cần biết mật khẩu mới.

**Tình huống B — Hash cũ còn trong bản ghi lịch sử.**  
Hệ thống chuyển từ bcrypt sang Argon2id và cập nhật hash chính, nhưng giữ nguyên bcrypt hash cũ trong bảng audit, log hay snapshot vô thời hạn. Nếu bản sao đó bị lộ, kẻ tấn công vẫn có mục tiêu dò đoán ngoại tuyến theo chi phí của hash cũ.

**Tình huống C — Xóa tài khoản ở một dịch vụ, không xóa ở dịch vụ khác.**  
Dịch vụ quản lý người dùng xóa tài khoản, nhưng identity service, Redis cache hoặc kho MFA vẫn giữ credential. Việc đồng bộ trễ, logic fallback hoặc khôi phục dữ liệu từ backup có thể khiến thông tin xác thực cũ hoạt động trở lại.

**Tình huống D — Endpoint xóa bị chiếm quyền.**  
Nếu thao tác xóa hoàn toàn dựa vào session cũ, kẻ tấn công đang giữ session có thể xóa phương thức MFA hoặc tài khoản của nạn nhân. Vì vậy **chức năng xóa chính là một thao tác nhạy cảm phải được bảo vệ**.

**Tình huống E — Log vô tình trở thành kho bí mật.**  
Một ứng dụng log body yêu cầu `POST /reset-password`, chứa mật khẩu mới hoặc token reset. Xóa hash trong DB không xóa được những giá trị nhạy cảm đã xuất hiện trong hệ thống quan sát.

Một mô hình đe dọa đầy đủ phải bao gồm cả **lộ bí mật sau khi người dùng tưởng đã xóa** và **lạm dụng quyền yêu cầu xóa**.

## 4. Ba lớp kết quả: vô hiệu hóa, xóa ở hệ thống sống và xử lý bản sao

### 4.1. Vô hiệu hóa quyền truy cập (*revocation*)

Mục tiêu trước tiên là **ngăn credential cũ dùng để cấp quyền mới**. Với tài khoản cần xóa, máy chủ phải chuyển tài khoản sang trạng thái không thể xác thực, rồi thu hồi session, refresh token, reset token và các phương thức liên quan.

Với session phía máy chủ hoặc opaque token có tra cứu ở mỗi request, việc thu hồi có thể thực hiện bằng xóa bản ghi hoặc đánh dấu bất hợp lệ trong kho trung tâm. Cần tính đến cache, replica và request đã bắt đầu trước thời điểm thu hồi.

**JWT access token tự chứa** thường được xác minh chữ ký và thời gian hết hạn mà không gọi về DB. Chỉ xóa refresh token có thể ngăn cấp access token **mới**, nhưng access token **đã cấp** vẫn có thể được chấp nhận đến khi hết hạn. Nếu yêu cầu thu hồi gần như tức thời, cần bổ sung một cơ chế như:

- Kiểm tra trạng thái người dùng hoặc `auth_version` ở bước xác thực/phân quyền quan trọng.
- Danh sách token đã thu hồi, định danh phiên bị thu hồi hoặc một kho trạng thái chung có giới hạn thời gian.
- Access token sống ngắn, kết hợp cơ chế thu hồi thích hợp với mức rủi ro.

Thời điểm “đã vô hiệu hóa” phải được định nghĩa theo **hành vi thực tế của toàn hệ thống**, không chỉ theo lúc một lệnh `DELETE` trả về thành công.

### 4.2. Xóa dữ liệu ở hệ thống đang hoạt động (*active-data purge*)

Sau khi chặn quyền truy cập, xóa bộ xác minh mật khẩu và các bản ghi có thể phục hồi quyền truy cập từ những kho đang phục vụ ứng dụng. Tập này có thể gồm DB chính, kho phiên, cache, chỉ mục và dịch vụ xác thực tách biệt.

Một `DELETE` SQL không chứng minh rằng bytes trên đĩa đã bị ghi đè ngay lập tức. Cơ sở dữ liệu có thể giữ dữ liệu cũ trong WAL/transaction log, page chưa được tái sử dụng, snapshot và replica. Vì vậy phải phân biệt:

- **Xóa logic:** bản ghi không còn truy cập được qua đường nghiệp vụ.
- **Xóa vật lý theo vòng đời lưu trữ:** cơ chế lưu trữ và chính sách retention dần loại bỏ dữ liệu cũ ở các bản sao.
- **Xóa bằng mật mã (*cryptographic erasure*):** trong kiến trúc mã hóa bằng khóa phù hợp, hủy khóa cần thiết để giải mã có thể khiến ciphertext còn lại không thể đọc; hiệu quả phụ thuộc cách quản lý khóa, bản sao khóa và phạm vi khóa. Phương pháp này **không tự áp dụng** cho password hash, vốn không phải dữ liệu được mã hóa hai chiều.

### 4.3. Xử lý bản sao, log và backup

Bản sao backup có thể được thiết kế chỉ đọc và không hỗ trợ xóa một bản ghi ngay. Khi đó cần **thời hạn giữ backup xác định**, mã hóa và kiểm soát truy cập, quy trình hết hạn/hủy backup, cùng cơ chế áp dụng lại các yêu cầu xóa sau một lần khôi phục.

Không được quảng bá “đã xóa vĩnh viễn khỏi tất cả bản sao ngay lập tức” nếu backup, log, nhà cung cấp bên ngoài hoặc vùng lưu trữ khác vẫn nằm ngoài phạm vi xử lý tức thì.

## 5. Quy trình xóa an toàn từ đầu đến cuối

Giả sử người dùng yêu cầu xóa tài khoản và toàn bộ dữ liệu xác thực có thể xóa theo chính sách áp dụng. Một luồng chuẩn có thể gồm các giai đoạn sau.

```mermaid
flowchart TD
    A["Người dùng yêu cầu xóa"] --> B["Xác minh phiên hiện tại, quyền và step-up authentication"]
    B --> C{"Yêu cầu hợp lệ?"}
    C -->|Không| D["Từ chối an toàn; ghi sự kiện tối thiểu"]
    C -->|Có| E["Ghi nhận yêu cầu duy nhất; chuyển tài khoản sang deleting"]
    E --> F["Chặn xác thực và thu hồi session/token"]
    F --> G["Xóa các credential trong kho chính"]
    G --> H["Ghi sự kiện outbox để xóa ở hệ thống liên quan"]
    H --> I["Worker xóa cache, MFA store, chỉ mục, bên tích hợp"]
    I --> J{"Tất cả bước bắt buộc đã được xác nhận?"}
    J -->|Chưa| K["Retry có giới hạn, cảnh báo và xử lý lỗi"]
    K --> I
    J -->|Rồi| L["Ghi nhận hoàn thành; xử lý bản sao theo retention"]
```

### Bước 1 — Xác thực người yêu cầu xóa

Tại API, phải kiểm tra người dùng có quyền xóa **đúng tài khoản** hay không. Với thao tác nhạy cảm như xóa tài khoản hoặc gỡ MFA cuối cùng, nên áp dụng **tái xác thực gần thời điểm thao tác** hoặc step-up authentication phù hợp. Kiểm tra CSRF nếu dùng cookie tự động gửi; không nhận `user_id` từ request rồi xóa tài khoản bất kỳ mà thiếu kiểm tra quyền ở máy chủ.

Nếu xác nhận qua liên kết/token, token phải được tạo bằng bộ sinh ngẫu nhiên an toàn, ràng buộc với tài khoản và hành động, hết hạn sớm, chỉ dùng một lần và không bị ghi vào log.

### Bước 2 — Khóa đường đăng nhập trước khi xóa phân tán

Chuyển trạng thái tài khoản sang `deleting` hoặc `disabled`; mọi endpoint xác thực và cấp token phải kiểm tra trạng thái này. Điều này giảm nguy cơ phát sinh **phiên hoặc credential mới** trong lúc các worker đang xóa từng kho dữ liệu.

Cần có quy ước rõ ràng cho request đang chạy: tránh trường hợp một request đổi mật khẩu hoặc đăng nhập chạy song song tạo lại hash/token sau khi worker vừa xóa.

### Bước 3 — Xóa/thu hồi dữ liệu xác thực tại nguồn chính

Xác định một nguồn dữ liệu có thẩm quyền cho từng loại credential, chẳng hạn `password_credentials`, `refresh_tokens`, `mfa_credentials`, `password_reset_tokens`, `sessions`. Nếu xóa các bảng trong một DB, có thể nhóm thay đổi thành một giao dịch. Nếu dữ liệu trải trên nhiều dịch vụ, không thể giả định một transaction SQL bao phủ tất cả.

Đảm bảo cả **hash lịch sử**, token đang chờ, mã khôi phục, remember-me và credential không còn được gắn với tài khoản đã xóa đều được xét đến. Hãy kiểm tra rõ các trường hợp một tài khoản có nhiều passkey, nhiều thiết bị và nhiều phương thức xác thực.

### Bước 4 — Đồng bộ sang cache, replica và dịch vụ khác

Dùng sự kiện outbox hoặc cơ chế giao việc có độ tin cậy phù hợp để yêu cầu các hệ thống liên quan xóa dữ liệu. Mỗi thao tác nên **idempotent**: chạy lần thứ hai vẫn cho kết quả đúng, không khôi phục hoặc tạo thêm dữ liệu xác thực.

Sự kiện xóa nên mang ID nội bộ và correlation ID tối thiểu để xử lý; **không chứa mật khẩu, hash, salt, pepper hay token**. Nếu một nơi xóa thất bại, hệ thống phải có khả năng thử lại và báo động; đừng đánh dấu “hoàn tất” khi còn tác vụ bắt buộc bị lỗi.

### Bước 5 — Chứng minh kết quả và kết thúc

Chỉ chuyển yêu cầu sang `completed` sau khi các điều kiện hoàn thành được định nghĩa đã đạt. Lưu dấu vết kiểm toán tối thiểu như thời điểm yêu cầu, loại hành động, trạng thái, actor đã được kiểm tra, ID tác vụ và kết quả của các hệ thống. Tránh lưu nội dung nhạy cảm chỉ để “có bằng chứng”.

Phần backup và log cần hiển thị đúng trạng thái xử lý theo retention; nếu có ngoại lệ lưu giữ bắt buộc, phải phân quyền chặt, tách khỏi đường xác thực và ghi rõ phạm vi còn giữ.

## 6. Ví dụ SQL: khóa đăng nhập và xóa tại nguồn dữ liệu chính

Ví dụ dùng cú pháp gần PostgreSQL và một **schema minh họa**. Tên bảng, constraint và chính sách lưu giữ cần điều chỉnh theo ứng dụng thật. Giả định request đã qua kiểm tra quyền và step-up; thao tác bắt buộc dùng giao dịch, quản lý concurrency và idempotency.

```sql
BEGIN;

-- Khóa tài khoản đang xử lý để hạn chế thao tác đồng thời.
SELECT id, status
FROM accounts
WHERE id = :account_id
FOR UPDATE;

-- Mọi đường xác thực phải từ chối tài khoản ở trạng thái deleting.
UPDATE accounts
SET status = 'deleting'
WHERE id = :account_id
  AND status <> 'deleted';

-- Các bảng bên dưới chỉ là ví dụ về mô hình dữ liệu.
DELETE FROM password_credentials
WHERE account_id = :account_id;

DELETE FROM password_hash_history
WHERE account_id = :account_id;

DELETE FROM password_reset_tokens
WHERE account_id = :account_id;

DELETE FROM mfa_recovery_codes
WHERE account_id = :account_id;

DELETE FROM totp_credentials
WHERE account_id = :account_id;

DELETE FROM webauthn_credentials
WHERE account_id = :account_id;

DELETE FROM refresh_tokens
WHERE account_id = :account_id;

DELETE FROM login_sessions
WHERE account_id = :account_id;

-- Lưu yêu cầu đồng bộ cho hệ thống khác trong cùng giao dịch.
-- event_id phải duy nhất và được tái sử dụng khi retry cùng yêu cầu.
INSERT INTO auth_deletion_outbox
    (event_id, account_id, event_type, created_at)
VALUES
    (:event_id, :account_id, 'AUTH_CREDENTIALS_PURGE', NOW())
ON CONFLICT (event_id) DO NOTHING;

COMMIT;
```

**Giới hạn của ví dụ:** giao dịch trên chỉ bao phủ dữ liệu ở **một** DB. Nó không mặc nhiên thu hồi access JWT tự chứa, xóa Redis, nhà cung cấp định danh, backup hay bản sao ở hệ thống khác. Trong nhiều hệ thống, cần chuyển trạng thái `deleting` và commit **trước** khi bắt đầu tác vụ xóa lớn để ngăn đăng nhập sớm; ví dụ gộp thao tác giúp thấy rõ các bảng cần xử lý, không ép mọi hệ thống giữ một transaction dài.

Khi tạo worker xử lý outbox, hãy dùng khóa idempotency và một bảng tiến độ để ghi nhận kết quả từng nơi. Ví dụ:

```text
deletion_id = 6f9...           # Mã yêu cầu, không phải mật khẩu/token
account_id  = internal-123
state       = deleting
steps:
  primary_credentials = done
  sessions            = done
  cache               = done
  identity_provider   = retryable_error
  search_index        = pending
final_state = pending
```

Không nên chứa email, số điện thoại hoặc hash trong bản ghi tiến độ nếu mã nội bộ đã đủ cho việc tra cứu. Khi hệ thống định danh ngoài gặp lỗi, giữ trạng thái `pending` và duy trì chặn đăng nhập thay vì coi thao tác đã hoàn tất.

## 7. Phân biệt xóa hash với mã hóa và hủy khóa

**Password hashing** (Argon2id, bcrypt, scrypt, PBKDF2) tạo **bộ xác minh một chiều**. Hash chứa tham số, salt và kết quả cần để kiểm tra mật khẩu ứng viên. Hệ thống không giải mã hash để lấy lại mật khẩu.

**Mã hóa** là biến đổi dữ liệu bằng khóa để có thể giải mã khi cần. Hủy khóa **có thể** đóng vai trò xóa bằng mật mã trong thiết kế mã hóa phù hợp, nhưng phải kiểm soát mọi bản sao khóa và các bản sao bản rõ.

Với password hashing, cách xóa đúng trọng tâm là **loại bỏ bộ xác minh khỏi tất cả kho dữ liệu thuộc phạm vi xử lý**, kết hợp thu hồi các credential khác có thể dùng để đăng nhập. Không có thao tác “giải mã rồi xóa mật khẩu gốc” trong một thiết kế hash mật khẩu đúng; bản rõ **không được lưu** để phải xóa sau này.

Một vài tình huống dễ nhầm:

- **Salt:** được lưu cùng hash; khi xóa bản ghi hash, dữ liệu salt gắn với nó cũng cần đi theo. Xóa salt riêng mà giữ hash thường không phải một quy trình xóa có thể kiểm chứng.
- **Pepper dùng chung:** giữ trong secret manager hoặc HSM theo kiến trúc; không hủy khi một người dùng xóa tài khoản. Nếu pepper bị lộ, cần có quy trình luân chuyển/ứng phó riêng.
- **Hash mật khẩu cũ:** nếu giữ để chống tái sử dụng mật khẩu, hãy có chính sách thời hạn và quyền truy cập cụ thể. Khi xóa tài khoản cần xét cả lịch sử đó, không chỉ hash mới nhất.
- **Token đã hash:** một reset token có thể được lưu ở dạng hash trong DB; nó vẫn là dữ liệu phục vụ xác thực và phải bị vô hiệu hóa/xóa khi không còn hợp lệ.

## 8. Backups, WAL, cache và nguy cơ dữ liệu quay trở lại

### 8.1. Không thể đồng nhất “đã xóa bản ghi” với “không còn byte nào”

Nhiều hệ thống dùng WAL, snapshot, point-in-time recovery, backup ngoại tuyến và bản sao ở vùng khác. Cơ chế quản trị lưu trữ có thể chưa thu hồi vật lý dữ liệu ngay khi lệnh xóa hoàn thành. Do đó, chính sách xóa nên mô tả:

- Dữ liệu ở DB và API hoạt động bị vô hiệu hóa/xóa vào thời điểm nào.
- Backup được giữ trong bao lâu, được mã hóa và giới hạn quyền truy cập như thế nào.
- Khi phục hồi từ backup cũ, yêu cầu xóa sau thời điểm chụp backup được **áp dụng lại** bằng cách nào trước khi dịch vụ mở cho người dùng.
- Log, công cụ giám sát, export và dịch vụ bên ngoài có chính sách retention và vòng đời riêng ra sao.

### 8.2. “Hồi sinh” credential sau khi restore

Ví dụ: ngày 10, người dùng xóa tài khoản. Ngày 12, nhóm vận hành phục hồi backup ngày 8 để xử lý sự cố. Nếu đưa DB phục hồi vào phục vụ ngay, hệ thống có thể vô tình khôi phục password hash và refresh token của tài khoản đã xóa.

Một thiết kế phòng ngừa là giữ **sổ sự kiện xóa có kiểm soát** hoặc nguồn trạng thái độc lập đủ tin cậy để áp dụng lại các yêu cầu xóa sau khi restore; đồng thời chặn đăng nhập cho đến khi đối soát hoàn tất. Bản ghi đối soát phải tối thiểu hóa dữ liệu và có vòng đời retention riêng.

### 8.3. Cache, job và sự kiện chạy trễ

Một job gửi thông báo hoặc đồng bộ identity có thể đang chạy với payload cũ. Worker cần kiểm tra trạng thái `deleting/deleted` trước khi tạo credential hay cấp token mới. Cache phải có xóa rõ ràng hoặc TTL phù hợp, cùng cơ chế vô hiệu hóa ngay nếu yêu cầu bảo mật cần. Không nên chỉ chờ TTL nếu trong khoảng đó credential cũ vẫn có thể đăng nhập.

## 9. Phòng lạm dụng chức năng xóa

Thao tác xóa là một phần của bề mặt tấn công. Một người đang giữ session bị đánh cắp có thể cố xóa phương thức MFA hoặc làm tài khoản của nạn nhân không thể phục hồi. Các biện pháp sau cần được thiết kế theo mức nhạy cảm:

1. **Phân quyền ở máy chủ:** người dùng chỉ tác động lên tài khoản/credential thuộc quyền; endpoint quản trị phải có phạm vi quyền và ghi nhận trách nhiệm riêng.
2. **Reauthentication/step-up:** yêu cầu xác thực lại gần thời điểm xóa tài khoản hoặc gỡ MFA cuối cùng; lựa chọn phương thức mạnh phù hợp với rủi ro.
3. **Chống CSRF và replay:** bảo vệ request dùng cookie; confirmation token ràng buộc đúng hành động, có thời hạn và dùng một lần.
4. **Tránh enumeration:** phản hồi không vô tình xác nhận email/tên tài khoản tồn tại hay không qua luồng xóa/khôi phục.
5. **Giới hạn tần suất và phát hiện bất thường:** giảm khả năng gây từ chối dịch vụ bằng hàng loạt yêu cầu xóa hoặc xác nhận.
6. **Không yêu cầu nhập và log mật khẩu gốc ở bước không cần thiết:** nếu cần reauthentication, gửi qua kênh TLS đến đúng điểm kiểm tra, không lưu bản rõ vào log hoặc hàng đợi.
7. **Giới hạn quyền của worker:** chỉ được xóa tài nguyên thuộc yêu cầu đã được phê duyệt bằng kiểm tra máy chủ; audit và cảnh báo cho thao tác bất thường.

Đặc biệt, khi một người gỡ phương thức MFA cuối cùng, hệ thống cần kiểm tra chính sách xác thực còn lại và phương thức phục hồi hợp lệ. Không để một request đơn giản biến tài khoản an toàn thành tài khoản có thể chiếm bằng một mật khẩu cũ.

## 10. Thiết kế API và trạng thái xử lý rõ ràng

Một API xóa có thể sử dụng `DELETE /account/credentials/{credential_id}` để gỡ một phương thức, hoặc một luồng riêng cho xóa tài khoản. Chọn HTTP method theo hợp đồng API, nhưng các yêu cầu bảo mật vẫn giữ nguyên.

Ví dụ một luồng **xóa tài khoản không đồng bộ**:

```http
POST /v1/account/deletion-requests
Authorization: Bearer <access-token>
Idempotency-Key: <random-request-id>
Content-Type: application/json

{"confirmation_token":"<one-time-token>"}
```

Phản hồi minh họa:

```json
{
  "request_id": "req_internal_abc",
  "status": "deleting"
}
```

```http
GET /v1/account/deletion-requests/req_internal_abc
Authorization: Bearer <authorized-token>
```

Ở sản phẩm thật, nếu đã thu hồi phiên ngay sau yêu cầu xóa, endpoint trạng thái cần một cơ chế tra cứu **giới hạn và an toàn** (ví dụ biên nhận có quyền tra cứu riêng) để không phụ thuộc vào access token đã bị vô hiệu hóa. Không để `request_id` dễ đoán trở thành khóa có thể đọc dữ liệu của người khác. Một số sản phẩm chọn chỉ gửi xác nhận qua kênh đã xác minh, thay vì cung cấp endpoint trạng thái công khai.

Các trạng thái hữu ích gồm:

| Trạng thái | Ý nghĩa | Hành vi bảo mật cần duy trì |
| --- | --- | --- |
| `requested` | Yêu cầu vừa được tiếp nhận, đang kiểm tra điều kiện | Chưa tuyên bố dữ liệu đã xóa |
| `deleting` | Yêu cầu hợp lệ, đang vô hiệu hóa và xóa các nơi liên quan | Chặn xác thực và cấp credential mới |
| `pending_retry` | Một hoặc nhiều hệ thống chưa xóa xong | Giữ chặn đăng nhập; retry và cảnh báo |
| `completed` | Các điều kiện hoàn thành ở hệ thống hoạt động đã đạt | Không còn đường xác thực cũ, backup/log theo retention đã công bố |
| `rejected` | Yêu cầu không qua xác minh quyền hoặc điều kiện cần thiết | Không vô tình xóa dữ liệu người khác |

Trạng thái `completed` phải có định nghĩa rõ về **phạm vi và các ngoại lệ lưu giữ**. Nếu yêu cầu xóa dữ liệu còn phải tuân thủ quy định pháp lý hoặc hợp đồng, cần quy trình xác định đối tượng, lý do và thời hạn lưu giữ, tránh quy tắc “xóa tất cả ngay” thiếu kiểm soát.

## 11. Kiểm thử và tiêu chí nghiệm thu

Mỗi loại credential nên có ít nhất một bài kiểm tra cho tình huống **đã thu hồi nhưng còn một con đường khác có thể sử dụng**.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Đăng xuất một thiết bị | Session/refresh token đúng thiết bị bị thu hồi; các phiên khác đúng theo chính sách |
| Xóa tài khoản khi đang đăng nhập ở hai thiết bị | Không thiết bị nào tiếp tục cấp được quyền mới sau thời điểm vô hiệu hóa đã cam kết |
| Đổi mật khẩu | Hash mới xác minh được, hash cũ không còn được dùng; phiên/token xử lý theo chính sách |
| Yêu cầu reset mật khẩu đang chờ khi tài khoản bị xóa | Link/token reset thất bại; không thể tạo lại mật khẩu cho tài khoản đã xóa |
| Một tài khoản có hai passkey và TOTP | Xóa tài khoản loại bỏ tất cả credential máy chủ, không sót một phương thức |
| Một job gửi sự kiện xóa hai lần | Cả hai lần đều an toàn, không tạo credential mới và không gây xóa nhầm |
| Cache vẫn còn bản ghi cũ | Auth service vẫn từ chối người dùng ở trạng thái deleting/deleted |
| Worker xóa ở dịch vụ ngoài gặp lỗi tạm thời | Trạng thái chưa hoàn tất, có retry và tín hiệu để vận hành can thiệp |
| Khôi phục backup trước thời điểm xóa | Yêu cầu xóa được tái áp dụng trước khi hệ thống phục vụ đăng nhập |
| Kẻ tấn công cố xóa credential của tài khoản khác | Bị từ chối bằng kiểm tra quyền ở máy chủ |
| CSRF hoặc confirmation token dùng lại | Request không tạo tác dụng xóa trái phép |
| Kiểm tra log và queue | Không có plaintext password, password hash, TOTP secret, reset token, refresh token trong payload giám sát |

Ngoài kiểm thử chức năng, theo dõi các chỉ số vận hành: số yêu cầu xóa đang chờ, thời gian từ lúc vô hiệu hóa tới khi hoàn thành, tỷ lệ retry, số hệ thống chưa xác nhận, số lần từ chối xác thực bằng credential cũ, kết quả kiểm tra restore và số bản ghi credential mồ côi.

Một KPI như “100% API trả HTTP 200” **không đủ**; phải kiểm tra trạng thái dữ liệu và khả năng xác thực thực tế.

## 12. Bài tập tình huống

Một dịch vụ lưu:

- Password hash Argon2id và salt trong PostgreSQL.
- Refresh token trong Redis; access JWT còn hạn tối đa 15 phút.
- TOTP secret và mã khôi phục trong một dịch vụ MFA độc lập.
- DB backup hằng ngày được giữ 30 ngày; hệ thống có khả năng restore backup bất kỳ trong khoảng đó.

Người dùng yêu cầu xóa tài khoản. API xóa bản ghi `users` và phản hồi `200 OK` sau 30 ms.

**Câu hỏi 1.** Vì sao API thành công chưa chứng minh rằng dữ liệu xác thực đã xóa đầy đủ?

**Gợi ý trả lời:** Refresh token trong Redis, TOTP secret/mã khôi phục và JWT đã cấp có thể vẫn dùng được theo cách triển khai; backup còn chứa dữ liệu; yêu cầu xóa chưa đồng bộ các nơi. Cần kiểm soát những đường cấp quyền này và xác nhận kết quả xóa theo phạm vi cam kết.

**Câu hỏi 2.** Điều gì cần làm để ngăn sử dụng access JWT còn thời hạn?

**Gợi ý trả lời:** Nếu cần thu hồi trước khi token tự hết hạn, tài nguyên phải kiểm tra thêm trạng thái tài khoản, auth version hoặc token/session revoke list. Chỉ xóa refresh token không thu hồi tức thì JWT đã được cấp.

**Câu hỏi 3.** Xóa pepper được lưu trong secret manager có giúp xóa mật khẩu riêng của người dùng này không?

**Gợi ý trả lời:** Không. Pepper có thể dùng chung cho nhiều người; xóa nó còn làm hỏng xác thực của tài khoản khác. Cần xóa bản ghi hash/salt của người dùng và xử lý credential liên quan; pepper có quy trình quản lý khóa riêng.

**Câu hỏi 4.** Nếu khôi phục backup ngày hôm qua, làm sao tránh đưa credential đã xóa trở lại?

**Gợi ý trả lời:** Đối soát với nguồn sự kiện/trạng thái xóa được quản lý an toàn, áp dụng lại yêu cầu xóa và xác nhận hoàn tất trước khi mở đường đăng nhập trên môi trường phục hồi. Backup phải được bảo vệ và có hạn lưu.

**Câu hỏi 5.** Làm sao bảo đảm worker chạy lại sau lỗi không xóa nhầm tài khoản mới có cùng email?

**Gợi ý trả lời:** Gắn yêu cầu xóa với **định danh nội bộ bất biến của bản ghi tài khoản** và mã idempotency của thao tác, không định vị mục tiêu chỉ bằng email/tên đăng nhập có thể được tái sử dụng. Worker phải xác minh phạm vi và trạng thái trước khi thao tác.

## 13. Câu hỏi tự kiểm tra

**1.** Chỉ đặt `deleted_at` cho người dùng đã đáp ứng yêu cầu xóa dữ liệu xác thực chưa?  
**Trả lời:** Chưa đủ. Nếu hash, reset token, MFA, session hoặc refresh token còn tồn tại và có thể được sử dụng, dữ liệu xác thực chưa được xử lý trọn vẹn. Cần quy trình vô hiệu hóa và xóa các kho liên quan.

**2.** Vì sao không nên lưu password hash vào audit log chỉ để phục vụ điều tra?  
**Trả lời:** Hash là bộ xác minh có thể bị dùng cho dò đoán ngoại tuyến sau khi lộ. Việc sao chép sang log làm tăng bề mặt rủi ro và khiến việc xóa khó kiểm chứng. Nên ghi sự kiện, actor và thời điểm ở mức tối thiểu.

**3.** Xóa refresh token có lập tức thu hồi mọi access JWT không?  
**Trả lời:** Không nhất thiết. JWT tự chứa đã cấp có thể còn hiệu lực đến khi hết hạn nếu phía kiểm tra token không có cơ chế thu hồi bổ sung.

**4.** Tại sao một quy trình xóa phân tán cần idempotency?  
**Trả lời:** Vì thông điệp và worker có thể chạy lại sau timeout, retry hoặc sự cố. Lặp thao tác phải an toàn và không tạo lại dữ liệu hay xóa sai đối tượng.

**5.** Hủy một khóa mã hóa dùng chung có phải giải pháp xóa tài khoản an toàn không?  
**Trả lời:** Không. Nó có thể khiến dữ liệu của nhiều người dùng không thể giải mã; hơn nữa password hash không phải ciphertext. Xóa bằng mật mã chỉ phù hợp khi kiến trúc khóa, bản sao và phạm vi dữ liệu thực sự đáp ứng điều kiện.

## Ghi nhớ cốt lõi

Trong vòng đời mật khẩu, **xóa dữ liệu xác thực là một quy trình bảo mật xuyên suốt nhiều thành phần**, không đơn thuần là xóa một hàng trong cơ sở dữ liệu. Cần xác minh quyền yêu cầu xóa; chặn đường đăng nhập và thu hồi token; xóa hash, dữ liệu MFA và phục hồi tương ứng; xử lý cache, dịch vụ ngoài, log và backup theo chính sách; kiểm tra kết quả và ngăn dữ liệu bị tái tạo sau restore. Thiết kế an toàn cũng phải tránh việc chính endpoint xóa bị lạm dụng để chiếm hoặc phá hoại tài khoản.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lưu password hash, salt, pepper và thuật toán dẫn xuất.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — quản lý vòng đời phiên và thu hồi session.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — bảo vệ thao tác xác thực và các luồng nhạy cảm.
- [NIST SP 800-63B, Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — yêu cầu và hướng dẫn cho xác thực số.
