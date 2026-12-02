# Hiển thị mật khẩu tạm: một lần, đúng người và không làm lộ bí mật

> **Chương:** Mật khẩu ngẫu nhiên
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Thiết kế luồng **hiển thị mật khẩu tạm** được tạo bằng bộ sinh ngẫu nhiên mật mã (CSPRNG), chỉ tiết lộ cho người được phép tại thời điểm phù hợp, lưu **password hash thay vì mật khẩu bản rõ**, buộc thay mật khẩu và giới hạn thời gian/quyền sử dụng; biết xử lý lỗi, refresh, clipboard, log, retry, nhiều yêu cầu đồng thời và các nguy cơ khi giao mật khẩu tạm cho người khác.

## 1. “Hiển thị mật khẩu tạm” nghĩa là gì?

**Mật khẩu tạm** (*temporary password*) là một bí mật đăng nhập do hệ thống tạo ra hoặc cấp trong một quy trình nhất định, dùng để **khởi tạo hoặc khôi phục quyền truy cập có giới hạn**, sau đó hết hạn hoặc được thay bằng mật khẩu chính thức của người dùng.

Ví dụ: nhân viên quản trị được cấp quyền tạo tài khoản mới cho đồng nghiệp. Hệ thống sinh một mật khẩu tạm đủ ngẫu nhiên và hiển thị nó một lần trong giao diện quản trị để chuyển cho người được cấp qua **kênh giao nhận đã được phê duyệt**. Lần đăng nhập đầu tiên chỉ được vào một phiên giới hạn để người dùng tự đặt mật khẩu mới, xác minh những yếu tố được yêu cầu rồi mới truy cập ứng dụng.

Đây là một luồng **có rủi ro**, vì người thấy mật khẩu tạm có thể đăng nhập trước chủ tài khoản. Trong nhiều hệ thống, **liên kết mời kích hoạt tài khoản hoặc reset token một lần, có hạn** là lựa chọn tốt hơn việc để nhân viên quản trị nhìn thấy bí mật đăng nhập. Mục tiêu bài này là hướng dẫn cách **giảm rủi ro khi nghiệp vụ thật sự phải hiển thị mật khẩu tạm**, không khuyến nghị phát mật khẩu tạm cho mọi trường hợp.

**Một lần hiển thị** và **một lần sử dụng** là hai khái niệm khác nhau:

| Khái niệm | Ý nghĩa | Cách bảo đảm |
| --- | --- | --- |
| **Show once / hiển thị một lần** | Bí mật bản rõ chỉ được đưa ra trong một phản hồi sau khi tạo; không có endpoint “xem lại”. | Không lưu plaintext bền vững, không render lại từ DB, response không cache. |
| **Use once / dùng một lần** | Bí mật chỉ được chấp nhận cho một lần xác minh hoặc một lần đổi sang mật khẩu chính thức. | Trạng thái consumed/used, cập nhật nguyên tử khi cấp phiên giới hạn hoặc đổi mật khẩu. |
| **Time-limited / có hạn** | Bí mật mất hiệu lực sau thời điểm hết hạn. | Backend kiểm tra expires_at ở **mỗi** lần dùng, không dựa vào việc UI ẩn chuỗi. |
| **Restricted-use / giới hạn quyền** | Mật khẩu tạm không được tạo một phiên toàn quyền. | Trạng thái must_change_password và policy cho phép chỉ những thao tác cần thiết. |

Một màn hình tự xóa nội dung sau 30 giây **không có nghĩa** server đã thu hồi mật khẩu. Người dùng có thể đã chụp màn hình, sao chép hoặc lưu lại; hiệu lực của credential luôn phải do backend quyết định.

## 2. Mô hình đe dọa của thao tác hiển thị

Phải phân biệt hai bí mật:

1. **Mật khẩu tạm ở dạng rõ** chỉ nên tồn tại ở bộ nhớ cần thiết để tạo phản hồi và ở màn hình của người được phép trong một khoảng ngắn.
2. **Password hash** được lưu trong database để xác minh về sau. Hash không phải mật khẩu để gửi cho người dùng.

Các nguy cơ chính:

- **Người xem không đúng quyền:** một admin, nhân viên hỗ trợ hoặc session bị chiếm gọi API tạo/xem mật khẩu tạm cho tài khoản không được quản lý.
- **Bị xem trộm qua màn hình:** người đứng gần, trình chia sẻ màn hình, screenshot, phần mềm ghi hình hoặc tiện ích mở rộng trình duyệt thấy chuỗi.
- **Bị thu thập ở đường vận chuyển:** reverse proxy, APM, access log, trace, analytics hoặc lỗi frontend ghi lại response body.
- **Bị lưu ở client:** browser cache, localStorage, sessionStorage, lịch sử biểu mẫu, clipboard, công cụ quản lý trạng thái và crash report.
- **Tấn công replay hoặc gửi lại:** người cũ còn biết mật khẩu tạm, endpoint hiển thị lại hoặc hai yêu cầu cùng phát credential khác nhau.
- **Mật khẩu tạm tồn tại quá lâu:** được chấp nhận như mật khẩu vĩnh viễn, không bị thu hồi sau kích hoạt hoặc vẫn hoạt động dù có reset khác.
- **Phát sinh mật khẩu yếu:** dùng thời gian hiện tại, Math.random(), số thứ tự hoặc mẫu dễ đoán thay vì CSPRNG.

**Bất biến bảo mật:** Nếu một kẻ tấn công chỉ có quyền đọc database, họ **không thể lấy lại trực tiếp mật khẩu tạm ở dạng rõ** từ một cột plaintext. Database chỉ giữ hash KDF một chiều và metadata. Nếu kẻ tấn công có quyền kiểm soát trình duyệt hoặc session của người được phép xem, “show once” **không thể tự ngăn họ nhìn thấy** bí mật; cần thêm xác thực mạnh, quyền tối thiểu và giám sát thao tác.

## 3. Khi nào nên hiển thị mật khẩu tạm, khi nào nên tránh?

| Tình huống | Hướng phù hợp | Lý do |
| --- | --- | --- |
| Tạo tài khoản mới với email cá nhân/công việc đã được kiểm chứng | **Ưu tiên invitation link hoặc token kích hoạt** có hạn, dùng một lần. | Admin không phải biết credential của người dùng. |
| Quên mật khẩu | **Ưu tiên reset token** gửi qua kênh đã xác minh, không gửi mật khẩu tạm có thể đăng nhập toàn quyền. | Dễ thiết kế token scope hẹp, thời hạn và thu hồi. |
| Cấp mật khẩu cho thiết bị/tài khoản kỹ thuật không hỗ trợ invitation flow | Có thể dùng **mật khẩu tạm hiển thị một lần** theo quy trình quản trị nghiêm ngặt. | Phải có bàn giao, rotate và giới hạn phạm vi. |
| Hỗ trợ người dùng bị khóa ngoài tài khoản | Dùng **account recovery** đủ bằng chứng và approval, sau đó grant đặt lại mật khẩu. | Không cho nhân viên hỗ trợ tự xem hoặc cấp mật khẩu chỉ dựa vào câu hỏi dễ đoán. |
| Hệ thống yêu cầu hiển thị mật khẩu **đang dùng** | **Không đáp ứng bằng cách giải mã mật khẩu.** | Mật khẩu người dùng phải được lưu bằng hash một chiều, không thể “xem lại”. |
| Nhân viên onboarding không có kênh nhận token điện tử tin cậy | Có thể dùng quy trình **bàn giao trực tiếp được phê duyệt** và ghi nhận người nhận. | Không vì tiện mà gửi credential qua email/chat chung hoặc tài liệu không an toàn. |

**Nguyên tắc chọn kiến trúc:** Một invitation/reset token chỉ chứng minh quyền để **đặt một credential mới**, không nhất thiết dùng được để gọi API ứng dụng. Mật khẩu tạm nếu có thể dùng để đăng nhập sẽ tạo phạm vi rủi ro lớn hơn, nên backend phải **hạn chế quyền phiên** cho tới khi người dùng tự hoàn tất bước thiết lập.

## 4. Tạo mật khẩu tạm đủ ngẫu nhiên

### Dùng CSPRNG, không dùng bộ sinh phục vụ mô phỏng

Mật khẩu tạm cần được tạo trên **server** bằng CSPRNG: Python **secrets**, Node.js **crypto.randomBytes/randomInt**, hoặc API mật mã tương đương. Không dùng thời gian, email, ngày sinh, tên người dùng, số tăng dần hay Math.random().

**Entropy** mô tả độ khó đoán của một giá trị được chọn ngẫu nhiên. Với bảng ký tự có **N** khả năng chọn đều và độc lập cho mỗi vị trí, chuỗi dài **L** ký tự có entropy lý thuyết:

\[
H = L \log_2(N)\;\text{bit}.
\]

Ví dụ một bảng ký tự **64 ký tự** và **24 lần chọn đều độc lập** cho khoảng **144 bit entropy**. Điều kiện “chọn đều và độc lập” rất quan trọng: nếu thuật toán lấy phần dư từ byte ngẫu nhiên nhưng N không chia hết 256, có thể sinh sai lệch phân phối. Dùng API chọn mẫu an toàn được thiết kế để tránh modulo bias.

Một cách gọn hơn là lấy **24 byte ngẫu nhiên = 192 bit entropy**, sau đó mã hóa dạng URL-safe để dễ sao chép. Không nên nhầm **độ dài chuỗi sau mã hóa** với số bit entropy gốc.

### Python: sinh chuỗi URL-safe

~~~python
import secrets


def generate_temporary_password() -> str:
    # 24 byte ngẫu nhiên: 192 bit entropy trước mã hóa.
    # token_urlsafe trả chuỗi ASCII dùng ký tự URL-safe.
    return secrets.token_urlsafe(24)
~~~

Chuỗi tạo ra thường dài khoảng **32 ký tự**, có thể gồm chữ, số, dấu gạch dưới và gạch nối. Đây là một định dạng gợi ý có entropy rất cao; không phải mật khẩu có thể nhớ. Mật khẩu tạm dành cho **bàn giao ngắn hạn và thay thế**, không nên ép người dùng học thuộc.

### Tránh gây lỗi nhập liệu

Nếu người dùng buộc phải gõ thủ công từ giấy hoặc điện thoại, bảng ký tự dễ phân biệt như loại bỏ những cặp **O/0, I/l/1** có thể giúp giảm sai sót, nhưng phải **tính lại entropy** dựa trên kích thước bảng ký tự thực tế. Đừng âm thầm cắt hoặc thêm một hậu tố đoán được sau khi sinh.

Khi có thể, cho phép **copy** qua một hành động có chủ đích để giảm lỗi gõ; nhưng clipboard là **kênh có thể rò bí mật**. Không tự động copy khi trang mở hoặc gửi mật khẩu sang analytics để thống kê tỷ lệ copy thành công.

## 5. Bảo vệ mật khẩu khi lưu: Argon2id và salt mới

Mật khẩu tạm là **password** nếu được dùng để xác thực giống mật khẩu. Vì vậy nó phải được lưu bằng một **password hashing scheme chuyên dụng**, dù nó đã được sinh ngẫu nhiên mạnh. Thiết kế hệ thống có thể chọn token một lần với digest nhanh cho **bearer token có entropy cao**, nhưng không nên lẫn mô hình đó với cột password credential nếu login đang dùng password verifier.

Một chính sách password hashing có thể dùng **Argon2id** khi có thư viện và hạ tầng phù hợp:

~~~text
Mật khẩu tạm trong bộ nhớ request:
    temporary_password = CSPRNG(24 bytes) -> URL-safe ASCII

Lưu sau khi tạo:
    encoded_hash = Argon2id(temporary_password, random_salt, m, t, p)

Database chỉ giữ:
    encoded_hash
    credential_type = temporary
    expires_at
    must_change_password = true
    credential_revision
    audit metadata không chứa mật khẩu
~~~

Không lưu **temporary_password** vào cột database, job queue, outbox, session, Redis cache hoặc nhật ký. Từ encoded hash không thể hiển thị lại mật khẩu ở dạng rõ.

### Vì sao vẫn cần salt và cost?

Kể cả mật khẩu tạm có entropy cao, việc dùng cùng cơ chế verifier giúp:

- Giữ một chính sách password hashing rõ ràng giữa credential tạm và credential chính thức.
- Tránh tạo một đường xác minh mật khẩu mới bằng SHA-1/SHA-256 hoặc phép so chuỗi không an toàn.
- Duy trì khả năng nâng cấp tham số và sử dụng thư viện **verify** thay vì tự viết so sánh.
- Có salt riêng cho mỗi hash, tránh liên hệ các bản ghi do tái sử dụng mật khẩu ngẫu nhiên ngoài ý muốn.

Salt không phải bí mật và được lưu trong chuỗi PHC; Argon2id tạo salt ngẫu nhiên mới cho mỗi lần hash. **Không** lấy hash cũ, nối thêm từ “temporary” rồi hash tiếp để giả thành mật khẩu mới.

### Python: tạo hash, không đưa plaintext vào log

~~~python
import secrets
from argon2 import PasswordHasher, Type

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB, chỉ để minh họa.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def prepare_temporary_credential() -> tuple[str, str]:
    temporary_password = secrets.token_urlsafe(24)
    encoded_hash = password_hasher.hash(temporary_password)
    return temporary_password, encoded_hash
~~~

**Không in cả hai giá trị để debug.** Hàm trả chuỗi plaintext chỉ để tầng điều phối trả về **một lần sau commit**, trong kênh an toàn. Nếu dùng cấu trúc dữ liệu nội bộ, không để cơ chế repr/stringify hoặc logging tự động in field chứa bí mật.

**m = 65.536 KiB, t = 3, p = 1** là cấu hình minh họa, không phải ngưỡng áp dụng bất biến. Phải benchmark chi phí KDF trên hạ tầng thật, có rate limiting và giới hạn số tác vụ hashing đồng thời.

## 6. Chỉ cấp và hiển thị sau khi dữ liệu đã commit

Một lỗi quan trọng là **hiển thị mật khẩu trước khi lưu hash thành công**. Nếu DB transaction sau đó rollback, người dùng giữ một mật khẩu không thể đăng nhập, hoặc một mật khẩu tạm từ yêu cầu cũ bị nhầm với yêu cầu mới.

Luồng đề xuất:

~~~mermaid
flowchart TD
    A["Admin hợp lệ yêu cầu cấp mật khẩu tạm"] --> B["RBAC, step-up MFA, CSRF, rate limit"]
    B --> C["Kiểm tra account state/revision hiện hành"]
    C --> D["CSPRNG sinh mật khẩu tạm"]
    D --> E["Argon2id hash, salt mới"]
    E --> F["BEGIN transaction ngắn"]
    F --> G["CAS cập nhật credential và trạng thái temporary"]
    G --> H["Thu hồi phiên/token theo chính sách"]
    H --> I["Ghi audit và outbox không chứa plaintext"]
    I --> J{"Mọi ghi và constraint thành công?"}
    J -- "Không" --> K["ROLLBACK, không tiết lộ mật khẩu"]
    J -- "Có" --> L["COMMIT"]
    L --> M["Trả plaintext qua response TLS/no-store đúng một lần"]
    M --> N["UI chỉ hiển thị trên màn hình được ủy quyền"]
~~~

**Hash trước transaction:** Argon2id có thể chiếm nhiều CPU/RAM. Không mở DB transaction trong thời gian tính toán nếu không cần thiết; thay vào đó tạo hash ở bộ nhớ request, rồi cập nhật database **nguyên tử bằng revision/CAS**.

**Chỉ trả thành công sau commit:** frontend phải đợi phản hồi thành công xác nhận credential mới đã lưu. Nếu rollback hoặc ràng buộc CAS thất bại, tuyệt đối không hiển thị mật khẩu đã chuẩn bị.

**Không có API “xem lại”:** nếu quản trị viên đóng modal, tải lại trang hoặc làm mất phản hồi HTTP, không được truy vấn DB để hiển thị cùng plaintext. Nếu cần cấp lại, đó là **thao tác tạo mật khẩu tạm mới**, được phân quyền, rate limit và ghi audit, đồng thời vô hiệu hóa credential tạm cũ theo chính sách.

### Chỉ hiển thị sau commit nhưng mất phản hồi thì sao?

Giả sử database đã commit thành công nhưng kết nối HTTP đứt trước khi trình duyệt nhận được plaintext. Khi đó server có thể **không chắc người dùng đã thấy bí mật**. Không giải quyết bằng cách lưu plaintext dài hạn chỉ để có thể phát lại.

Chọn một trong các hướng an toàn:

1. **Hiển thị một lần thực sự:** công nhận khả năng mất phản hồi, trả hướng dẫn “tạo lại mật khẩu tạm” sau khi tái xác thực đủ mạnh. Lần cấp mới vô hiệu hóa mật khẩu tạm trước đó.
2. **Dùng invitation/reset token thay thế:** workflow cấp quyền ngắn hạn có quản lý và phát lại lời mời theo chính sách, không để admin phải biết mật khẩu.
3. Với quy trình đòi hỏi giao nhận tin cậy đặc biệt, thiết kế một kênh bàn giao chuyên dụng và được kiểm toán; **không** tự thêm cơ chế phục hồi plaintext vào database.

**Idempotency key** có thể giúp tránh tự động thực hiện nhiều lần cấp credential khi client retry, nhưng **không tạo lại được plaintext nếu server không lưu nó**. Phải xác định rõ sự khác biệt giữa “biết yêu cầu đã commit” và “có thể xem lại bí mật”.

## 7. Schema và transaction cập nhật credential minh họa

Một mô hình đơn giản cho hệ thống mỗi user có một password credential đang hoạt động:

~~~sql
CREATE TABLE password_credentials (
    user_id UUID PRIMARY KEY REFERENCES users(id),
    scheme TEXT NOT NULL CHECK (scheme IN ('argon2id')),
    encoded_hash TEXT NOT NULL,
    credential_kind TEXT NOT NULL CHECK (
        credential_kind IN ('permanent', 'temporary')
    ),
    must_change_password BOOLEAN NOT NULL DEFAULT FALSE,
    temporary_expires_at TIMESTAMPTZ NULL,
    credential_revision BIGINT NOT NULL DEFAULT 0,
    password_changed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (
        (credential_kind = 'temporary'
         AND must_change_password = TRUE
         AND temporary_expires_at IS NOT NULL)
        OR
        (credential_kind = 'permanent'
         AND must_change_password = FALSE
         AND temporary_expires_at IS NULL)
    )
);
~~~

**Bảng trên chỉ để minh họa**, chưa có đầy đủ quản trị tenant, pepper version, session epoch, outbox, retention hay bảo vệ quyền. Một số hệ thống lưu thông tin credential ở bảng khác; điểm quan trọng là **kết quả xác minh và trạng thái temporary đi cùng một revision**.

Nếu cấp mật khẩu tạm cho tài khoản đã có mật khẩu, đây là một thao tác **thay credential**, không chỉ thêm metadata. Không được vô tình giữ **hai mật khẩu đều hoạt động** (mật khẩu cũ và mật khẩu tạm) trừ khi sản phẩm đã thiết kế và bảo vệ rõ hai phương thức đăng nhập.

### Transaction SQL: cập nhật có điều kiện

~~~sql
BEGIN;

UPDATE password_credentials
SET scheme = 'argon2id',
    encoded_hash = :new_phc_hash,
    credential_kind = 'temporary',
    must_change_password = TRUE,
    temporary_expires_at = :expires_at,
    credential_revision = credential_revision + 1,
    password_changed_at = now()
WHERE user_id = :target_user_id
  AND credential_revision = :expected_revision;

-- Ứng dụng PHẢI kiểm tra affected_rows == 1.
-- Nếu 0 hàng, ROLLBACK: có yêu cầu đổi/reset/issue khác đã đến trước.

-- Nếu chính sách thu hồi session sau admin reset:
UPDATE users
SET session_epoch = session_epoch + 1
WHERE id = :target_user_id;

-- INSERT audit event (issuer, target, event ID, TTL, reason)
-- và outbox chỉ chứa metadata, KHÔNG chứa plaintext hoặc PHC hash.

COMMIT;
~~~

Đây là **pseudocode SQL**; việc kiểm tra row count và quyết định COMMIT/ROLLBACK cần được ứng dụng hoặc stored procedure thực thi. Nếu bất kỳ câu lệnh quan trọng nào lỗi, rollback toàn bộ. **Không** ghi session epoch hoặc audit event độc lập rồi commit một phần khi credential update đã thất bại.

**CAS** (*compare-and-swap*) dựa trên expected revision giúp ngăn hai admin cùng cấp hai mật khẩu tạm, hoặc một yêu cầu reset và một thao tác đổi mật khẩu ghi đè lẫn nhau. Khi CAS trả 0 hàng, yêu cầu phải kiểm tra lại trạng thái và chỉ được thử lại bằng quy trình rõ ràng, không tự chuyển sang UPDATE không điều kiện.

**TTL thực tế:** thời hạn có thể là vài phút đến một khoảng phù hợp quy trình bàn giao, nhưng không có một giá trị duy nhất đúng cho mọi hệ thống. Dù chọn TTL nào, backend phải kiểm tra **temporary_expires_at ở thời điểm xác minh**, chứ không chỉ có một cron dọn credential hết hạn.

## 8. Thiết kế API và HTTP response không cache

Ví dụ endpoint cho hệ thống nội bộ:

~~~http
POST /admin/users/123/temporary-password HTTP/1.1
Host: admin.example.test
Content-Type: application/json
X-CSRF-Token: <anti-csrf-token>
Cookie: <session-cookie>

{"expected_revision":18,"reason":"onboarding"}
~~~

Các dữ liệu trong request ở trên **chỉ là ví dụ biểu diễn**. Backend không được tin user ID hay role do body tự khai; phải xác định tài khoản đích từ route có kiểm tra authorization phù hợp, và kiểm soát tính hợp lệ của reason.

Endpoint cần:

- **HTTPS/TLS** và session quản trị hợp lệ; chống CSRF nếu xác thực bằng cookie.
- **RBAC/ABAC** kiểm tra người yêu cầu có quyền cấp cho đúng user/tenant; tránh lỗi IDOR/BOLA.
- **Recent step-up MFA**, ưu tiên phương thức kháng phishing khi đây là thao tác rủi ro cao; không chỉ dựa vào session quản trị mở từ trước.
- **Rate limit và audit** theo người tạo, tài khoản đích và tổ chức để chống tạo credential liên tục.
- Xác nhận trạng thái tài khoản, chính sách phê duyệt và revision mới nhất; không cho admin cấp mật khẩu tạm để bỏ qua account recovery/quy trình bảo mật cần thiết.
- Không ghi raw password vào outbox hoặc webhook; chỉ có backend trả bí mật qua một kênh được phê duyệt.

Khi commit thành công, response minh họa:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Pragma: no-cache
Expires: 0
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff

{
  "temporary_password": "<secret-created-by-server>",
  "expires_at": "2026-11-29T10:45:00Z",
  "must_change_password": true
}
~~~

**Mốc expires_at chỉ minh họa**, không được hard-code theo ngày tháng này. Trường temporary_password phải chứa giá trị do CSPRNG vừa tạo **trong chính request thành công**, không phải một placeholder thực sự được lưu trong hệ thống.

**Cache-Control: no-store** yêu cầu các HTTP cache không lưu nội dung response. **Pragma: no-cache** và **Expires: 0** có thể hỗ trợ một số client cũ, nhưng không thay thế no-store. Header HTTP **không ngăn** người xem chụp màn hình, tiện ích trình duyệt đọc DOM, công cụ APM cấu hình sai hay trang tự ghi vào localStorage. Các lớp phải được cấu hình riêng.

### Tránh rò rỉ qua hệ thống trung gian

- Tắt **request/response body logging** ở endpoint nhạy cảm trên reverse proxy, gateway, tracing và crash reporting.
- Không gửi trường temporary_password vào **Sentry, analytics, frontend state debugger, console.log** hoặc báo cáo lỗi tự động.
- Không đặt mật khẩu trong **URL query, fragment, redirect, Referer header hoặc QR code không được quản lý**.
- Dùng **Content Security Policy (CSP)** và kiểm soát script bên thứ ba trên màn hình hiển thị; script có quyền đọc DOM vẫn có thể lấy plaintext.
- Không dùng đường dẫn GET để sinh mật khẩu tạm: GET có thể bị prefetch, cache, crawler hoặc browser gọi ngoài ý muốn. Dùng POST có kiểm soát và bảo vệ chống CSRF.
- Với CORS, chỉ cho phép origin quản trị được phê duyệt; không cấu hình Access-Control-Allow-Origin tùy tiện cho response chứa bí mật.

## 9. Giao diện hiển thị an toàn và dễ sử dụng

UI nên giữ mật khẩu ở **vùng hiển thị riêng, ngắn hạn**, không hiện sẵn trong bảng danh sách người dùng hay màn hình audit. Người dùng cần biết rõ đây là **bí mật tạm và không thể xem lại**.

Gợi ý trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Ready: Admin vào màn hình có quyền
    Ready --> Generating: Bấm Tạo mật khẩu tạm
    Generating --> Displayed: Server COMMIT thành công và trả plaintext
    Generating --> Failed: API lỗi / CAS conflict
    Displayed --> Hidden: Người dùng bấm Ẩn / đóng
    Displayed --> Hidden: Chuyển trang hoặc hết thời gian hiển thị UI
    Failed --> Ready: Kiểm tra trạng thái, xác thực lại nếu cần
    Hidden --> [*]: Không có chức năng xem lại
~~~

**Thông điệp UI quan trọng:**

- “Mật khẩu này chỉ được hiển thị một lần. Hãy chuyển qua kênh đã phê duyệt.”
- “Có hiệu lực đến thời điểm …; người nhận phải đổi mật khẩu khi đăng nhập.”
- “Nếu làm mất, hãy yêu cầu cấp **mật khẩu mới**; mật khẩu cũ có thể bị vô hiệu hóa.”
- “Không gửi qua nhóm chat, email chung, ảnh chụp không được bảo vệ hoặc ticket hỗ trợ.”

### Các thao tác UI nên có

| Thành phần | Cách thiết kế | Vì sao? |
| --- | --- | --- |
| **Reveal/Hide** | Chỉ hiện sau hành động có chủ đích, mặc định che nếu policy yêu cầu. | Giảm lộ tình cờ khi chia sẻ màn hình hoặc ở nơi đông người. |
| **Copy** | Cho phép khi cần, giải thích clipboard có thể bị đọc; không tự copy. | Hỗ trợ bàn giao chính xác nhưng cần hiểu rủi ro. |
| **Dismiss** | Xóa chuỗi khỏi vùng hiển thị và state đang giữ; không có nút “xem lại”. | Giảm thời gian tồn tại của bí mật trong UI. |
| **TTL indicator** | Hiển thị thời gian hết hạn theo server, không chỉ đồng hồ client. | Người dùng biết thời gian bàn giao; server vẫn quyết định hiệu lực. |
| **Mất response** | Không tự POST lại âm thầm; yêu cầu kiểm tra trạng thái và cấp lại có kiểm soát. | Tránh tạo nhiều credential khác nhau khi client retry. |
| **Accessibility** | Nút có nhãn rõ, hỗ trợ bàn phím/screen reader; tránh đọc to toàn bộ bí mật ngoài ý muốn. | Bảo mật phải đi cùng khả năng sử dụng thực tế. |
| **Audit** | Ghi “đã tạo” và “đã gọi thao tác hiển thị” nếu cần, không ghi giá trị. | Truy vết người thao tác mà không giữ plaintext. |

**Không thể bảo đảm xóa sạch bộ nhớ của trình duyệt chỉ bằng cách đặt biến JavaScript thành null.** JavaScript có garbage collector, tiện ích mở rộng có thể đọc DOM, hệ điều hành có thể dùng clipboard history. Các thao tác ẩn/xóa UI **giảm nguy cơ lộ** chứ không phải cơ chế xóa mật mã có thể chứng minh.

### Pseudocode frontend minh họa

~~~javascript
// Chỉ là pseudocode giao diện: csrfToken, expectedRevision,
// UI helpers và URL tài khoản đích lấy từ context đã được bảo vệ.
async function issueAndDisplayTemporaryPassword() {
  const response = await fetch("/admin/users/123/temporary-password", {
    method: "POST",
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrfToken
    },
    body: JSON.stringify({
      expected_revision: expectedRevision,
      reason: "onboarding"
    })
  });

  if (!response.ok) {
    showGenericIssueFailure();
    return; // Không tự retry POST chỉ vì không nhận được plaintext.
  }

  const result = await response.json();

  // Render dạng text, không dùng innerHTML để ghép dữ liệu.
  const output = document.getElementById("temporary-password");
  output.textContent = result.temporary_password;
  showExpiration(result.expires_at);
  showOneTimeDisclosureWarning();

  // Khi user bấm Ẩn/đóng, handler của UI phải xóa textContent,
  // gỡ giá trị khỏi state và hủy vùng hiển thị.
  // Không ghi vào localStorage/sessionStorage hoặc analytics.
}
~~~

Code này **không phải ứng dụng hoàn chỉnh** và không tự chống việc lộ nội dung cho script bên thứ ba đã chạy trên cùng trang. Trong sản phẩm thật phải có CSP, kiểm soát bundle, sanitization và chính sách bảo mật frontend; UI chỉ là **lớp cuối** sau authorization, backend transaction, password hashing và response protection.

**Clipboard:** có thể cung cấp nút sao chép theo quyết định của người dùng. Không cam kết “tự xóa clipboard sau 30 giây” là bảo đảm an toàn: ứng dụng khác hoặc clipboard history có thể đã đọc; việc ghi đè clipboard cũng có thể xóa dữ liệu hợp lệ của người dùng và phụ thuộc quyền trình duyệt.

## 10. Đăng nhập bằng mật khẩu tạm không được cấp quyền toàn phần

Ngay cả khi chuỗi bí mật khớp với Argon2id hash đã lưu, nó vẫn là **temporary credential**. Đừng xem đăng nhập bằng mật khẩu tạm là một login hoàn tất.

Một thiết kế có thể:

1. Kiểm tra **rate limit theo IP/tài khoản**, giới hạn số phép hash đồng thời và xác định credential hiện hành.
2. Kiểm tra credential_kind = temporary và **expires_at chưa qua**; không dựa vào cron xóa dữ liệu.
3. Verify mật khẩu ứng viên bằng API Argon2id **verify** dùng salt/cost lưu trong PHC.
4. Nếu đúng, chỉ cấp một **restricted session** có quyền vào màn hình thay mật khẩu/chứng thực bổ sung theo policy, không cấp quyền tài nguyên nghiệp vụ.
5. Người dùng nhập mật khẩu mới do họ chọn và hoàn tất MFA/enrollment khi được yêu cầu.
6. Backend kiểm tra chính sách mật khẩu mới, tạo Argon2id hash với **salt mới**, rồi transaction atomically thay credential_kind = permanent, must_change_password = false, expires_at = null, tăng revision/session epoch và ghi audit.
7. Chỉ khi quy trình hoàn thành và policy xác thực đạt yêu cầu mới cho phép vào ứng dụng.

~~~mermaid
flowchart TD
    A["Login với mật khẩu tạm"] --> B["IP/account rate limit và KDF budget"]
    B --> C["Kiểm tra temporary status và expiry"]
    C --> D["Argon2id verify theo PHC hiện hành"]
    D --> E{"Khớp, chưa hết hạn, state hợp lệ?"}
    E -- "Không" --> F["Lỗi chung, không tạo session toàn quyền"]
    E -- "Có" --> G["Restricted session: chỉ change-password/setup"]
    G --> H["Người dùng đặt mật khẩu riêng + MFA nếu cần"]
    H --> I["Argon2id hash mới và salt mới"]
    I --> J["Transaction CAS: temporary -> permanent"]
    J --> K{"Commit thành công?"}
    K -- "Không" --> L["Không cho truy cập nghiệp vụ"]
    K -- "Có" --> M["Hoàn tất xác thực và cấp session phù hợp"]
~~~

**Phân biệt trạng thái của session:** Nếu yêu cầu mật khẩu tạm chỉ được dùng **một lần đăng nhập**, phải đánh dấu credential đã tiêu thụ trong một transaction đi cùng việc lưu restricted session hoặc chứng thực chuyển tiếp; hai request đồng thời không được cùng nhận phiên hợp lệ. Nếu chính sách cho phép dùng lại trong thời gian ngắn để tiếp tục onboarding khi mất kết nối, phải ghi rõ là **show-once nhưng không use-once**, giới hạn số lần và thu hồi ngay sau khi đổi password.

Điểm dễ bị bỏ qua: **mật khẩu tạm không phải MFA**. Dù được tạo ngẫu nhiên mạnh, đó vẫn là **một bí mật được truyền cho người nhận**, không phải bằng chứng của một yếu tố độc lập. Nếu tài khoản yêu cầu MFA, chính sách enrollment/step-up vẫn phải được thực thi trước khi cấp quyền đầy đủ.

### Có nên giữ nguyên mật khẩu tạm sau khi người dùng đổi mật khẩu?

**Không.** Khi mật khẩu mới đã commit, mật khẩu tạm phải mất hiệu lực. Nếu lưu cả hai bộ hash, phải thu hồi rõ bản ghi tạm; tránh đường legacy verifier vô tình tiếp tục chấp nhận nó.

Một tài khoản từng dùng bcrypt hoặc PBKDF2 legacy có thể được chuyển sang Argon2id khi tạo mật khẩu tạm và sau đó đặt mật khẩu mới, nhưng **không hash lại hash cũ**. Credential mới luôn được tính từ **bí mật đầu vào phù hợp** với salt riêng. Việc cấp mật khẩu tạm cho tài khoản đang hoạt động phải được coi như **thay/reset mật khẩu có tác động tới session**, có policy phê duyệt tương ứng.

## 11. Thu hồi, hết hạn, tạo lại và xử lý đồng thời

Các sự kiện cần làm mất hiệu lực mật khẩu tạm:

| Sự kiện | Phản ứng mong đợi |
| --- | --- |
| Người dùng đặt mật khẩu chính thức thành công. | Thay credential atomically; tạm không còn hợp lệ. |
| Hết thời gian temporary_expires_at. | Backend từ chối khi xác minh, dù DB chưa dọn. |
| Admin cấp lại mật khẩu tạm mới sau khi xác minh quyền. | CAS thay hash và revision; mật khẩu tạm cũ mất hiệu lực. |
| Tài khoản bị khóa, phát hiện chiếm quyền hoặc yêu cầu hủy. | Thu hồi credential tạm/đình chỉ đăng nhập theo policy. |
| Người dùng reset qua kênh khác đã được phê duyệt. | Credential revision đổi; yêu cầu cũ không được ghi đè. |
| Hai admin cùng nhấn nút cấp mật khẩu. | Tối đa một cập nhật revision cũ thành công; request còn lại nhận conflict. |
| Login bằng mật khẩu tạm cùng lúc với một admin reset. | Kiểm tra lại revision và loại credential trước commit restricted session/password change. |
| Email hoặc SMS bàn giao đến chậm. | Không kéo dài TTL ngầm; yêu cầu cấp mới có kiểm soát nếu đã hết hạn. |

Để ngăn race condition, các đường **đổi password, reset, cấp mật khẩu tạm và hoàn tất onboarding** nên dùng cùng một cơ chế revision/CAS. Mỗi hành động tạo hoặc vô hiệu credential tăng revision, khiến các kết quả verify/hash cũ không được commit muộn để ghi đè thay đổi mới.

### Lỗi commit mơ hồ

Nếu server mất kết nối đúng lúc COMMIT, có thể không biết credential mới đã được lưu hay chưa. Client **không được tự gửi lại lệnh POST và mặc định đó là cùng lần cấp trước**. Có thể truy vấn trạng thái không bí mật hoặc cấp lại có kiểm soát sau step-up, dùng event ID/idempotency record cho thao tác quản trị, nhưng **không** lưu lại plaintext để “hiển thị đúng giá trị cũ”.

Nếu đổi mật khẩu khi hoàn tất onboarding thất bại trong transaction, credential tạm vẫn ở trạng thái cũ (nếu chưa bị đánh dấu consumed trước đó). Nếu policy **use-once tại lần đầu login**, cần cơ chế phiên chuyển tiếp và đường khôi phục được thiết kế để không khóa người dùng vĩnh viễn khi trình duyệt mất kết nối.

## 12. Logging, giám sát và quản trị rủi ro

Màn hình hiển thị mật khẩu tạm là **điểm tiết lộ bí mật có chủ đích**. Do đó, quyền truy cập và logging phải được thiết kế nghiêm ngặt hơn trang danh sách tài khoản.

**Các sự kiện nên ghi (không kèm plaintext):**

- Temporary credential issued: event ID, target user, admin ID, thời điểm, policy version, TTL và reason code.
- Credential replaced/revoked/expired và người chịu trách nhiệm nếu có.
- Step-up MFA đã đạt, kết quả kiểm tra quyền và các lần từ chối cấp lại.
- Temporary credential used for restricted login, first-password-change completed, session revocation queued/applied.
- Anomaly: nhiều admin cấp cho cùng một user, số lần cấp bất thường hoặc credential vẫn temporary quá lâu.

**Các dữ liệu không được ghi:** raw temporary password, request/response body chứa password, encoded password hash trong audit chung, pepper, access token, cookie, reset token hoặc ảnh chụp màn hình mặc định. Nếu cần điều tra, dựa trên event metadata và quyết định phê duyệt, không giữ bí mật của người dùng.

**Quyền của người vận hành:** Support có thể xem trạng thái “đã cấp/mất hiệu lực” nhưng **không được cấp hoặc xem mật khẩu tạm** nếu không có thẩm quyền. Với tài khoản đặc quyền, có thể cần phê duyệt độc lập và MFA kháng phishing trước thao tác cấp.

### Số liệu cần theo dõi

| Metric | Điều muốn biết |
| --- | --- |
| Lần cấp mật khẩu tạm theo admin/user/tenant | Phát hiện thao tác bất thường và lạm quyền. |
| Tỷ lệ người dùng hoàn tất onboarding | Đo trải nghiệm chuyển từ temporary sang permanent. |
| Số credential tạm hết hạn mà chưa dùng | Phát hiện vấn đề kênh bàn giao và TTL quá ngắn. |
| Số lần cấp lại do mất plaintext | Đánh giá UX “show once”, không đánh đổi bằng việc lưu plaintext. |
| Thời gian từ issue tới first use và rotate | Kiểm tra thời gian sống của bí mật tạm. |
| Số thất bại login/429 và KDF latency | Chống brute force và DoS trên endpoint temporary. |
| Tỷ lệ restricted session bị từ chối truy cập nghiệp vụ | Xác định đường bypass khi chưa đổi password. |
| Session revocation outcome sau reset | Không chỉ tuyên bố đã revoke khi mới xếp hàng. |

## 13. Các sai lầm thường gặp

| Sai lầm | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Lưu mật khẩu tạm bản rõ để người quản trị xem lại. | Lộ DB đồng nghĩa lộ credential đang dùng. | Chỉ lưu Argon2id hash, không có endpoint reveal lại. |
| Tạo bằng Math.random() hoặc nối timestamp với email. | Giá trị có thể đoán được. | Sử dụng CSPRNG như secrets.token_urlsafe. |
| Hiển thị trước khi DB commit. | Người nhận giữ mật khẩu không có hiệu lực, khó đối soát. | Chỉ trả plaintext sau commit thành công. |
| Tự động retry POST cấp mật khẩu sau timeout. | Có thể vô tình vô hiệu mật khẩu vừa hiển thị hoặc tạo hai credential. | Truy hồi trạng thái không bí mật, cấp lại theo quy trình. |
| Đặt response vào cache/localStorage cho tiện refresh. | Bí mật sống lâu ngoài phạm vi kiểm soát. | Cache-Control: no-store, không persist ở client. |
| Ghi response body vào APM/console. | Rò mật khẩu qua hạ tầng quan sát. | Redact và tắt body logging trên đường nhạy cảm. |
| Gửi mật khẩu tạm qua email/chat chung. | Người trung gian/các thành viên có thể đọc lại. | Invitation/reset token hoặc kênh bàn giao được phê duyệt. |
| Cho đăng nhập bằng mật khẩu tạm như mật khẩu chính thức. | Bên cấp mật khẩu có thể giữ quyền truy cập toàn phần. | Restricted session, bắt buộc đổi và đủ MFA. |
| Chỉ ẩn chuỗi trên UI sau 1 phút. | Backend vẫn chấp nhận credential, clipboard/screenshot còn tồn tại. | TTL và revocation được thực thi ở server. |
| Dùng một salt chung hoặc SHA-256(password). | Không tuân thủ chính sách password hashing an toàn. | Argon2id với salt riêng và cost phù hợp. |
| Cho hai admin ghi đè nhau mà không kiểm tra revision. | Mật khẩu cuối cùng không rõ và có thể vô hiệu thao tác hợp lệ. | CAS transaction, audit và cập nhật đồng nhất. |
| Coi mật khẩu tạm là yếu tố MFA độc lập. | Có thể cấp quyền bỏ qua second factor. | MFA vẫn theo assurance floor và policy tài khoản. |
| Không giới hạn thử mật khẩu tạm. | Tạo bề mặt brute force và tiêu thụ CPU/RAM KDF. | Rate limit IP/account + KDF concurrency. |
| Thêm một credential tạm nhưng vẫn cho dùng credential cũ ngoài ý muốn. | Mở rộng số đường đăng nhập, tăng bề mặt chiếm quyền. | Chính sách thay credential rõ, revocation atomically. |
| Copy tự động và hứa đã xóa sạch clipboard. | Clipboard history hoặc ứng dụng khác có thể đọc. | Chỉ copy theo lựa chọn, cảnh báo rủi ro, không hứa xóa tuyệt đối. |

## 14. Tình huống thực hành và kiểm thử

### Bài toán

Doanh nghiệp tạo một tài khoản mới cho nhân viên, nhưng chưa có quy trình invitation bằng email. Nhân viên IT có quyền cấp một mật khẩu tạm, bàn giao trực tiếp cho người nhận. User chỉ được sử dụng ứng dụng sau khi tự đổi mật khẩu và đăng ký MFA cần thiết.

**Thiết kế có thể kiểm chứng:**

1. Admin mở trang quản trị qua TLS, xác thực mạnh và vừa hoàn thành step-up; backend kiểm tra quyền trên đúng tenant và user.
2. Admin nhấn “Tạo mật khẩu tạm”. Backend dùng CSPRNG sinh 24 byte ngẫu nhiên rồi URL-safe encode.
3. Backend tạo Argon2id hash với **salt mới** và cost hiện hành; không log plaintext.
4. Một transaction CAS chuyển password credential sang temporary, đặt must_change_password=true, expires_at, revision mới và audit event.
5. Sau commit, API trả plaintext **một lần** với Cache-Control: no-store. UI hiện trong modal riêng, cho phép copy theo chủ đích, sau đó xóa khỏi vùng hiển thị khi đóng.
6. IT bàn giao qua kênh đã được chính sách phê duyệt. Nếu mất mật khẩu hoặc phản hồi thất lạc, **cấp một mật khẩu mới** sau bước xác minh quyền, không xem lại.
7. Khi nhân viên đăng nhập, hệ thống verify đúng Argon2id hash và TTL; chỉ cho **restricted session**.
8. Nhân viên đặt mật khẩu mới, hoàn thành MFA cần thiết. Backend cập nhật atomically sang permanent với salt mới, thu hồi credential tạm và phiên cũ theo chính sách.
9. Audit cho phép thấy **ai cấp, cấp cho ai, vào lúc nào, đã đổi chưa**, nhưng không thể xem bí mật đã cấp.

### Ma trận kiểm thử tối thiểu

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Admin hợp lệ, đã step-up, user đúng phạm vi | Có thể cấp, commit và nhận plaintext một lần. |
| Admin không đủ quyền hoặc sai tenant | Từ chối, không tạo hash/không tiết lộ password. |
| Session quản trị cũ, chưa re-auth khi bắt buộc | Yêu cầu step-up, không thực hiện cấp. |
| Hai lần gọi CSPRNG độc lập | Xác suất trùng cực nhỏ; entropy đúng cấu hình. |
| DB lỗi trước COMMIT | Không trả plaintext và không đổi credential. |
| Commit thành công nhưng HTTP response mất | Không có endpoint xem lại; có luồng cấp mới sau xác minh. |
| Refresh trang sau khi xem mật khẩu | Không hiển thị lại bí mật từ cache/storage. |
| Ghi trace, access log và analytics | Không xuất hiện raw password hoặc response body chứa bí mật. |
| Response bị proxy/cache xử lý | Có no-store và proxy được cấu hình không ghi/lưu nội dung. |
| Mật khẩu tạm đã hết hạn | Login bị từ chối, dù row vẫn còn trong DB. |
| Mật khẩu tạm đúng và còn hạn | Chỉ tạo restricted session, không cấp quyền nghiệp vụ. |
| Cố gọi API nghiệp vụ từ restricted session | Bị từ chối theo policy, không phụ thuộc UI. |
| Đặt mật khẩu chính thức thành công | Hash mới/salt mới, temporary mất hiệu lực, phiên được xử lý đúng. |
| Nhập lại mật khẩu tạm sau khi đã đổi | Verify không còn chấp nhận credential cũ. |
| Hai admin cấp đồng thời | Tối đa một CAS với expected revision thành công. |
| Admin cấp mới trong lúc user đang đổi password | Giao dịch conflict, không ghi đè mật khẩu chính thức ngoài ý muốn. |
| Credential tạm bị brute force từ nhiều IP | IP/account limiter và KDF concurrency bảo vệ dịch vụ. |
| Mất kết nối sau first use với chính sách use-once | Có đường khôi phục phù hợp; không tạo phiên toàn quyền bất hợp lệ. |
| MFA bắt buộc chưa hoàn thành | Không cấp phiên nghiệp vụ dù mật khẩu đã verify đúng. |
| Công cụ đọc database bị lộ | Không có cột mật khẩu tạm bản rõ để lấy lại. |

### Checklist trước khi triển khai

1. **Cân nhắc invitation/reset token trước**; chỉ hiển thị mật khẩu tạm nếu nghiệp vụ thực sự cần.
2. Mật khẩu tạm được tạo bằng **CSPRNG**, entropy được tính từ nguồn ngẫu nhiên thực; không dùng mẫu đoán được.
3. Backend lưu **Argon2id/bcrypt/scrypt/PBKDF2 phù hợp**, salt riêng và cost đã benchmark; không lưu plaintext.
4. Có quyền quản trị theo đúng tenant/user, step-up MFA, chống CSRF, rate limit và audit cho thao tác cấp.
5. Mật khẩu chỉ được **trả một lần sau commit**, không có API xem lại, không retry tạo âm thầm.
6. Response qua **TLS + no-store**; proxy, logging, APM, telemetry và frontend không lưu/ghi bí mật.
7. UI có cảnh báo “show once”, nút ẩn/đóng, copy theo chủ đích, hỗ trợ accessibility và không hứa xóa clipboard tuyệt đối.
8. Có TTL ở server, must_change_password và **restricted session** cho lần sử dụng đầu.
9. Khi người dùng đặt mật khẩu mới, cập nhật **atomically** và thu hồi credential tạm; MFA vẫn được thực thi.
10. Các đường cấp/đổi/reset dùng **credential revision/CAS**, không ghi đè thay đổi đồng thời.
11. Có chính sách revocation/session epoch, kiểm tra thực thi tại auth middleware; không cho JWT cũ toàn quyền chỉ vì password đã đổi.
12. Có đường cấp lại sau mất plaintext/response và xử lý người dùng không hoàn tất onboarding, không lưu bí mật lâu hơn để “dễ hỗ trợ”.
13. Thử nghiệm KDF latency/RAM, giới hạn concurrency, IP/account throttling và các đường lỗi ở tải thực tế.
14. Audit giữ metadata/decision, **không** giữ password, hash trong log chung hoặc ảnh chụp màn hình chứa bí mật.

**Ghi nhớ:** “Hiển thị mật khẩu tạm” an toàn là một quy trình **cấp và tiết lộ bí mật có kiểm soát**, không chỉ là một ô text trên giao diện. Bí mật phải sinh từ CSPRNG, được hash và lưu với salt/cost phù hợp, **chỉ hiện sau commit, không lưu để xem lại**, hết hạn ở backend và chỉ cấp quyền hạn chế cho tới khi người dùng tự thiết lập credential chính thức. Nếu có thể dùng **invitation/reset token một lần** thay cho việc cho admin biết mật khẩu, hãy ưu tiên kiến trúc đó.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Python secrets](https://docs.python.org/3/library/secrets.html), [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Đối chiếu phiên bản framework, chính sách xác thực và yêu cầu tuân thủ trước khi đưa ví dụ vào production.
