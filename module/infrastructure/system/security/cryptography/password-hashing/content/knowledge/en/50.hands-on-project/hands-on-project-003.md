# Thiết kế record lưu trữ

## Mục tiêu thực hành

Trong bài thực hành này, bạn sẽ thiết kế một record lưu credential để ứng dụng có thể lưu, xác minh và nâng cấp mật khẩu an toàn. Sản phẩm cần thể hiện rõ dữ liệu nào là hash, dữ liệu nào là metadata quản lý policy, cách xử lý salt và pepper, cách cập nhật khi đăng nhập hoặc đổi mật khẩu, và cách kiểm tra inventory mà không xuất bí mật.

Bài tập thuộc module SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING: nắm cách lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt và PBKDF2, thực hành dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

## 1. Bối cảnh bài toán

Bạn đang xây dựng dịch vụ quản lý tài khoản cho một nền tảng có đăng ký, đăng nhập, đổi mật khẩu và khôi phục tài khoản. Dịch vụ dự kiến hỗ trợ nhiều phiên bản hash trong một giai đoạn chuyển đổi: một số tài khoản cũ dùng bcrypt hoặc PBKDF2, tài khoản mới dùng Argon2id. Hệ thống cũng cần có khả năng hỗ trợ scrypt nếu một dịch vụ tích hợp đang dùng định dạng đó.

Nhóm phát triển nhận thấy bảng `users` hiện tại đang chứa nhiều trường xác thực lẫn với hồ sơ người dùng. Một số service có quyền đọc toàn bộ bảng, việc rà soát quyền truy cập credential khó thực hiện và báo cáo inventory phải truy vấn dữ liệu nhạy cảm. Nhóm quyết định tách credential thành một record riêng, giới hạn quyền đọc và tạo đường migration có thể kiểm tra.

### Yêu cầu chức năng

- Một tài khoản có tối đa một credential mật khẩu hiện hành.
- Có thể nhận diện thuật toán, định dạng và policy đã tạo hash.
- Có thể xác minh các định dạng cũ còn được hỗ trợ.
- Có thể nâng cấp hash sau khi xác minh mật khẩu thành công.
- Có thể cập nhật hash an toàn khi hai request cùng thay đổi credential.
- Có thể đổi mật khẩu, reset mật khẩu và thu hồi phiên theo chính sách.
- Có thể tổng hợp số lượng credential theo policy mà không xuất chuỗi hash.
- Có thể xử lý pepper nếu kiến trúc có sử dụng.
- Có thể kiểm tra và bảo vệ backup, replica và bản export.

### Yêu cầu bảo mật

Không lưu mật khẩu rõ hoặc mật khẩu được mã hóa có thể giải mã thay cho password hashing. Không ghi password, encoded hash, salt, pepper, token reset hoặc session token vào log. Không dùng giá trị hash làm khóa tìm kiếm hoặc nhãn metric. Quyền đọc credential phải hẹp hơn quyền đọc hồ sơ người dùng thông thường.

## 2. Chọn mô hình lưu trữ

Có hai cách tổ chức thường gặp:

| Mô hình | Cách làm | Khi phù hợp |
|---|---|---|
| Credential nằm trong bảng tài khoản | Lưu cột hash cùng record người dùng | Ứng dụng nhỏ, quyền truy cập và vòng đời dữ liệu giống nhau |
| Credential ở bảng riêng | Một bảng riêng liên kết tới tài khoản | Hệ thống có nhiều service, cần giới hạn quyền đọc và audit riêng |

Trong bài này, chọn bảng riêng `password_credentials`. Tách bảng giúp cấp quyền cho dịch vụ đăng nhập và một số tác vụ vận hành được phê duyệt, trong khi các service hồ sơ chỉ đọc thông tin tài khoản. Việc tách bảng không tự động bảo vệ dữ liệu; vẫn phải giới hạn quyền ở database, backup, replica và công cụ quản trị.

Một record credential cần chứa ba nhóm thông tin:

1. **Giá trị dùng để xác minh:** chuỗi hash được tạo bởi thư viện password hashing.
2. **Metadata quản lý:** policy ID, phiên bản record, thời điểm tạo hoặc cập nhật.
3. **Tham chiếu bí mật bên ngoài (nếu có):** ID phiên bản pepper trong secret manager, không phải chính pepper.

Không cần lưu mật khẩu gốc sau khi tạo hash. Nếu định dạng hash tự mô tả đã chứa thuật toán, tham số, salt và digest, không cần tách chúng ra thành các cột trùng lặp chỉ để hiển thị. Metadata bổ sung chỉ nên được lưu khi có mục đích vận hành cụ thể và có cách kiểm tra tính nhất quán.

## 3. Phân biệt hash, salt, pepper và policy metadata

### Hash được lưu

Thư viện thường trả về một chuỗi encoded hash. Ví dụ minh họa với Argon2id:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

Chuỗi này chứa tên thuật toán, phiên bản, tham số, salt và digest theo định dạng PHC. Ứng dụng lưu nguyên chuỗi do thư viện tạo và đưa chuỗi đó trở lại API verify khi đăng nhập.

Với bcrypt, chuỗi encoded thường biểu diễn biến thể, cost, salt và kết quả. Với scrypt, một số thư viện có định dạng tự mô tả chứa tham số và salt. PBKDF2 không có một định dạng chuỗi thống nhất được mọi thư viện sử dụng; cần lưu theo định dạng được thư viện hỗ trợ hoặc lưu các trường thuật toán, PRF, số vòng lặp, salt và digest theo schema đã được review. Không tự tạo định dạng mật mã mới bằng cách nối chuỗi tùy ý.

### Salt

Salt là dữ liệu không bí mật, được sinh ngẫu nhiên riêng cho mỗi lần tạo hash. Salt làm cho hai tài khoản có cùng mật khẩu vẫn có encoded hash khác nhau, đồng thời ngăn việc dùng một bảng tra cứu chung cho mọi tài khoản.

Nếu thư viện tạo định dạng PHC hoặc bcrypt tự mô tả, salt thường đã nằm trong chuỗi hash. Khi đó không cần cột `salt` riêng. Nếu định dạng thư viện yêu cầu lưu salt riêng, lưu đúng kiểu dữ liệu và độ dài mà thư viện quy định, nhưng không xem salt là bí mật và không dùng một salt cố định cho nhiều tài khoản.

### Pepper

Pepper là bí mật bổ sung tùy chọn, được giữ bên ngoài database, ví dụ trong secret manager hoặc HSM. Nếu dùng pepper, record chỉ lưu một tham chiếu như `pepper_key_id` hoặc `pepper_version`; không lưu giá trị pepper vào cùng database với hash.

Ứng dụng phải có quy trình lấy pepper, giới hạn quyền truy cập, xoay vòng, khôi phục và xử lý khi pepper bị lộ. Không dùng ID pepper làm bằng chứng rằng secret manager đang được bảo vệ; cần audit quyền và truy cập riêng. Pepper không thay thế salt hoặc thuật toán password hashing có chi phí phù hợp.

Khi xoay vòng pepper, policy mới dùng key version mới cho hash được tạo sau thời điểm chuyển đổi. Các record cũ vẫn cần key version cũ để xác minh cho tới khi được rehash hoặc reset; vì vậy không xóa key cũ chỉ vì đã chuyển cấu hình hiện tại. Theo dõi số credential theo `pepper_key_id`, giới hạn thời gian giữ key cũ và gỡ key sau khi inventory xác nhận không còn record cần nó. Chỉ dùng cách tích hợp pepper đã được thư viện hoặc thiết kế mật mã được review hỗ trợ; không tự thêm một phép biến đổi mật khẩu tùy ý.

### Policy metadata

`hash_policy_id` xác định cấu hình được phê duyệt đã tạo hash, ví dụ `pwd-argon2id-v1`. Policy registry ánh xạ ID này tới thuật toán, biến thể, tham số, định dạng, phiên bản thư viện và trạng thái hỗ trợ.

Policy ID nên bất biến. Khi thay đổi tham số, tạo policy ID mới thay vì thay đổi ý nghĩa của ID cũ. Chuỗi hash vẫn là nguồn thông tin để xác minh; policy ID hỗ trợ quản trị, inventory và quyết định rehash. Khi hai nguồn không khớp, ứng dụng phải xử lý như lỗi dữ liệu và điều tra, không tự chọn cấu hình yếu hơn.

## 4. Thiết kế schema cho record credential

Ví dụ dưới đây dùng PostgreSQL. Đây là schema minh họa cần điều chỉnh theo kiểu ID, hệ quản trị, thư viện và chính sách của dự án.

~~~sql
CREATE TABLE password_credentials (
    credential_id UUID PRIMARY KEY,
    account_id UUID NOT NULL UNIQUE
        REFERENCES accounts(id) ON DELETE CASCADE,

    password_hash TEXT NOT NULL,
    hash_policy_id VARCHAR(64) NOT NULL,

    pepper_key_id VARCHAR(64),

    credential_version BIGINT NOT NULL DEFAULT 1
        CHECK (credential_version > 0),

    password_changed_at TIMESTAMPTZ NOT NULL,
    hash_updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

`ON DELETE CASCADE` trong ví dụ chỉ phù hợp khi chính sách vòng đời cho phép xóa credential cùng tài khoản. Nếu tổ chức cần giữ bằng chứng, áp dụng soft-delete hoặc retention riêng, hãy dùng quy tắc xóa có kiểm soát và ghi audit thay vì cascade tự động. PostgreSQL cũng không tự cập nhật `updated_at` ở mọi lần `UPDATE`; ứng dụng hoặc trigger phải đặt timestamp này trong cùng transaction.

### Giải thích từng trường

| Trường | Bắt buộc | Mục đích | Lưu ý |
|---|---|---|---|
| `credential_id` | Có | Khóa chính của record | UUID hoặc kiểu ID chuẩn của hệ thống |
| `account_id` | Có | Liên kết tới tài khoản | `UNIQUE` để bảo đảm một credential mật khẩu hiện hành cho mỗi tài khoản |
| `password_hash` | Có | Encoded hash do thư viện tạo | Không lưu mật khẩu rõ; không ghi log hoặc index giá trị này |
| `hash_policy_id` | Có | Policy dùng để tạo hash | Tham chiếu registry bất biến |
| `pepper_key_id` | Tùy chọn | Phiên bản pepper được dùng | Chỉ là ID tham chiếu tới secret manager |
| `credential_version` | Có | Phiên bản record tăng khi credential thay đổi | Dùng cho cập nhật có điều kiện và phát hiện ghi đè đồng thời |
| `password_changed_at` | Có | Lần gần nhất người dùng thực sự đổi/reset mật khẩu | Không thay đổi chỉ vì rehash |
| `hash_updated_at` | Có | Lần gần nhất encoded hash được tạo hoặc nâng cấp | Có thể thay đổi khi rehash |
| `created_at` | Có | Thời điểm record được tạo | Dùng audit vòng đời |
| `updated_at` | Có | Thời điểm record được cập nhật | Cập nhật cùng transaction |

`credential_version` hỗ trợ concurrency control. Nếu ứng dụng muốn dùng phiên bản để thu hồi phiên đăng nhập, nên có trường hoặc cơ chế `session_epoch` riêng với ngữ nghĩa được thiết kế rõ. Không tự động coi `credential_version` là session revocation counter nếu các luồng cập nhật hash cũng làm tăng phiên bản.

### Vì sao không lưu riêng cột salt và digest?

Với định dạng tự mô tả, tách salt và digest thành cột có thể tạo ra hai nguồn dữ liệu phải đồng bộ. Một ứng dụng có thể cập nhật hash nhưng quên cập nhật salt, hoặc metadata có thể không còn khớp với chuỗi encoded. Lưu nguyên chuỗi do thư viện tạo giúp giảm nguy cơ sai lệch.

Nếu thư viện PBKDF2 đang dùng không có encoded format tự mô tả, thiết kế một cấu trúc rõ ràng theo API và tài liệu thư viện, chẳng hạn các trường riêng cho `kdf_scheme`, `prf`, `iterations`, `salt` và `derived_key`. Giới hạn quyền ghi và kiểm tra miền giá trị của từng trường. Không tự tạo chuỗi định dạng tùy ý mà không có phiên bản, parser và test vector.

## 5. Quản lý policy registry

Một registry có thể được quản lý trong cấu hình version control hoặc bảng dữ liệu bất biến. Ví dụ:

| Policy ID | Thuật toán/định dạng | Tham số | Trạng thái |
|---|---|---|---|
| `pwd-argon2id-v1` | Argon2id, PHC | m, t, p theo cấu hình đã benchmark | Current |
| `pwd-bcrypt-v1` | bcrypt encoded | Biến thể và cost được phê duyệt | Verify only |
| `pwd-scrypt-v1` | scrypt encoded | N, r, p và giới hạn bộ nhớ | Verify only |
| `pwd-pbkdf2-v1` | PBKDF2 theo format của thư viện | PRF, iterations, salt length, output length | Verify only |

Các giá trị tham số cần được điền bằng kết quả benchmark và chính sách của tổ chức. Không dùng bảng này như một khuyến nghị số cố định. Trạng thái có thể là `current`, `verify_only`, `deprecated` hoặc `disabled`, nhưng phải xác định rõ ý nghĩa và điều kiện chuyển trạng thái.

Ứng dụng đăng ký và đổi mật khẩu chỉ được tạo hash theo policy `current`. Luồng đăng nhập có thể xác minh policy `verify_only` trong thời hạn chuyển đổi. Policy `deprecated` có thể vẫn cần được xác minh để người dùng đăng nhập và reset theo quy trình; không được gỡ verifier chỉ dựa trên tên trạng thái mà chưa kiểm tra inventory. Policy `disabled` cần có quy trình xử lý riêng cho bản ghi còn sót lại.

Registry không nên cho phép service đăng nhập tự ý sửa tham số. Thay đổi cần review, phê duyệt, benchmark và release record. Nếu registry là bảng database, cấp quyền đọc cho runtime và chỉ cấp quyền ghi cho quy trình triển khai được kiểm soát.

## 6. Ánh xạ thuật toán vào record

| Thuật toán | Dữ liệu thường được mã hóa trong record | Điều cần chú ý |
|---|---|---|
| Argon2id | Variant, phiên bản, memory cost, time cost, parallelism, salt và digest | Định dạng PHC tự mô tả phổ biến; giới hạn tham số trước verify |
| bcrypt | Prefix/variant, cost, salt và checksum | Kiểm tra giới hạn độ dài đầu vào và hành vi của thư viện |
| scrypt | N, r, p, salt và derived key | Kiểm soát tham số bộ nhớ và concurrency |
| PBKDF2 | PRF, iterations, salt, output length và derived key | Định dạng lưu trữ phụ thuộc thư viện; cần ghi rõ PRF và số vòng lặp |

Không nên suy luận đầy đủ policy chỉ từ tên thuật toán. Ví dụ, hai hash bcrypt có cost khác nhau có chi phí xác minh khác nhau; hai hash Argon2id có memory cost hoặc time cost khác nhau cũng có mức bảo vệ và nhu cầu tài nguyên khác nhau. Policy ID và parser đáng tin cậy giúp ứng dụng hiểu đúng cấu hình.

Không đặt một giá trị mặc định duy nhất cho tất cả record nếu hệ thống phải hỗ trợ nhiều thế hệ hash. Dữ liệu cũ phải được xác minh bằng tham số đã lưu trong định dạng hoặc metadata được kiểm chứng; dữ liệu mới dùng policy hiện tại.

## 7. Tạo record khi đăng ký

Quy trình đăng ký gồm:

1. Kiểm tra định dạng tài khoản và chính sách mật khẩu.
2. Từ chối mật khẩu phổ biến hoặc đã bị lộ theo blocklist phía máy chủ.
3. Kiểm tra giới hạn độ dài và cách xử lý Unicode nhất quán.
4. Chọn policy hiện tại từ registry đã phê duyệt.
5. Gọi API hash của thư viện; để thư viện sinh salt riêng.
6. Lưu encoded hash, policy ID và metadata trong một transaction.
7. Chỉ trả thành công sau khi transaction được commit.

Pseudocode:

~~~python
def create_password_credential(account_id, password):
    validate_password_length(password)
    reject_if_blocklisted(password, account_id)

    policy = policy_registry.current()
    encoded_hash = password_hasher.hash(
        password,
        policy=policy,
    )

    with database.transaction():
        credential_store.insert(
            account_id=account_id,
            password_hash=encoded_hash,
            hash_policy_id=policy.id,
            pepper_key_id=policy.pepper_key_id,
            credential_version=1,
            password_changed_at=now_utc(),
            hash_updated_at=now_utc(),
        )
~~~

Đây là pseudocode mô tả cấu trúc xử lý. Tên API, cách truyền pepper và transaction phải theo thư viện và database thực tế. Nếu tạo tài khoản và credential cùng lúc, hai thao tác nên nằm trong transaction phù hợp để tránh tài khoản đã tạo nhưng không có credential hoặc ngược lại.

Không ghi `password` hoặc `encoded_hash` vào log khi xử lý lỗi. Chỉ ghi mã lỗi đã chuẩn hóa, request ID và kết quả tổng quát.

## 8. Xác minh và rehash khi đăng nhập

Khi đăng nhập, ứng dụng đọc record credential, tìm policy trong registry, parse hash bằng thư viện và kiểm tra thuật toán cùng tham số có được phép hay không. Sau đó gọi API verify. Không tự tách digest rồi so sánh bằng toán tử chuỗi.

Luồng logic:

~~~python
def verify_login(account_id, submitted_password):
    record = credential_store.get_by_account(account_id)
    if record is None:
        return generic_auth_failure()

    policy = policy_registry.get(record.hash_policy_id)
    if policy is None or not policy.supports_verification:
        record_auth_error("unsupported_policy")
        return generic_auth_failure()

    parsed = password_hasher.inspect(record.password_hash)
    if not policy.accepts(parsed):
        record_auth_error("policy_format_mismatch")
        return generic_auth_failure()

    enforce_parameter_limits(parsed)
    verified = password_hasher.verify(
        record.password_hash,
        submitted_password,
    )

    if not verified:
        record_failed_attempt(account_id)
        return generic_auth_failure()

    if password_hasher.needs_rehash(
        record.password_hash,
        policy_registry.current(),
    ):
        upgrade_credential(record, submitted_password)

    return continue_mfa_and_session(account_id)
~~~

Pseudocode giả định parser và verifier đã được review. Với PBKDF2 hoặc định dạng legacy, `inspect` phải trả về đầy đủ metadata cần thiết theo adapter của thư viện. Nếu không parse được hoặc policy không hỗ trợ, không thử lần lượt mọi thuật toán trên dữ liệu tùy ý; ghi sự kiện lỗi an toàn và đưa tài khoản vào quy trình khôi phục.

### Cập nhật có điều kiện

Rehash chỉ được thực hiện sau khi mật khẩu vừa nhập đã được xác minh thành công. Tạo encoded hash mới bằng policy hiện tại, sau đó cập nhật nếu record vẫn ở phiên bản đã đọc:

~~~sql
UPDATE password_credentials
SET password_hash = :new_password_hash,
    hash_policy_id = :new_policy_id,
    pepper_key_id = :new_pepper_key_id,
    credential_version = credential_version + 1,
    hash_updated_at = CURRENT_TIMESTAMP,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :expected_credential_version;
~~~

Nếu số hàng được cập nhật bằng 0, một request khác có thể đã đổi mật khẩu hoặc nâng cấp record trước đó. Đọc lại record mới và xác minh lại theo policy tương ứng trước khi tiếp tục cấp phiên. Không ghi đè mù quáng.

Rehash không phải là người dùng đổi mật khẩu. Vì vậy, không cập nhật `password_changed_at` chỉ vì thuật toán hoặc tham số hash thay đổi. `hash_updated_at` phản ánh lần nâng cấp kỹ thuật; `password_changed_at` phản ánh thời điểm mật khẩu gốc thay đổi.

## 9. Đổi và reset mật khẩu

Khi người dùng chủ động đổi mật khẩu, xác minh mật khẩu hiện tại hoặc step-up MFA theo mức rủi ro. Sau đó kiểm tra chính sách mật khẩu, tạo hash mới với salt mới và policy hiện tại. Cập nhật record trong transaction:

~~~sql
UPDATE password_credentials
SET password_hash = :new_password_hash,
    hash_policy_id = :current_policy_id,
    pepper_key_id = :current_pepper_key_id,
    credential_version = credential_version + 1,
    password_changed_at = CURRENT_TIMESTAMP,
    hash_updated_at = CURRENT_TIMESTAMP,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :expected_credential_version;
~~~

Luồng reset phải xác minh token khôi phục có thời hạn và chỉ dùng một lần. Khi reset thành công, vô hiệu hóa token, cập nhật credential và áp dụng chính sách thu hồi phiên trong cùng quy trình. Không gửi mật khẩu mới qua email hoặc tin nhắn.

Nếu sản phẩm dùng `session_epoch` để thu hồi phiên, tăng giá trị đó khi đổi/reset theo quy tắc đã định. Không dùng `credential_version` cho mục đích này nếu rehash tự động cũng làm tăng phiên bản và khiến người dùng bị đăng xuất ngoài ý muốn.

## 10. Quyền truy cập và bảo vệ dữ liệu

Tách record credential giúp quản lý quyền rõ hơn. Ví dụ ma trận quyền:

| Vai trò | Quyền phù hợp |
|---|---|
| Dịch vụ xác thực | Đọc record theo tài khoản; cập nhật hash theo luồng được phép |
| Dịch vụ hồ sơ | Không có quyền đọc `password_hash` |
| Tác vụ inventory | Chỉ truy cập báo cáo aggregate hoặc parser trong môi trường kiểm soát |
| DBA vận hành | Quyền quản trị theo quy trình, có audit và phê duyệt |
| Auditor | Xem policy, cấu hình đã làm sạch và báo cáo aggregate |
| Công cụ hỗ trợ | Không hiển thị password hash hoặc token khôi phục |

Ngoài bảng chính, phải kiểm soát replica, backup, snapshot, data warehouse, export, môi trường debug và bản sao phục vụ hỗ trợ. Mã hóa ổ đĩa hoặc database at rest là lớp bảo vệ bổ sung; nó không thay thế password hashing vì dữ liệu có thể được đọc khi hệ thống hoặc tài khoản database đã bị xâm nhập.

Không cấp quyền `SELECT *` trên bảng credential cho service không cần thiết. Hạn chế export, bật audit truy cập, rà soát role định kỳ và dùng tài khoản dịch vụ riêng. Nếu cần cung cấp evidence cho kiểm toán, ưu tiên thống kê và cấu hình đã làm sạch thay vì record thật.

## 11. Truy vấn inventory mà không lộ hash

Một báo cáo inventory cơ bản chỉ cần policy ID và số lượng:

~~~sql
SELECT
    hash_policy_id,
    COUNT(*) AS credential_count
FROM password_credentials
GROUP BY hash_policy_id
ORDER BY hash_policy_id;
~~~

Đếm record thiếu policy hoặc metadata bất thường:

~~~sql
SELECT
    COUNT(*) AS records_missing_policy
FROM password_credentials
WHERE hash_policy_id IS NULL
   OR hash_policy_id = '';
~~~

Schema có `NOT NULL` sẽ ngăn phần lớn record thiếu policy mới, nhưng truy vấn này vẫn hữu ích khi kiểm tra dữ liệu legacy hoặc bảng được nhập từ hệ thống cũ.

Không chạy truy vấn export `password_hash` vào CSV để lập inventory. Nếu cần xác minh policy metadata có khớp encoded hash hay không, dùng một job kiểm tra có quyền giới hạn, parse trong bộ nhớ bằng thư viện đã phê duyệt và chỉ xuất số lượng theo nhóm: khớp, không khớp, không parse được. Không ghi giá trị hash vào output hoặc log.

Không dùng `password_hash` làm nhãn metrics. Dùng các nhãn có tập giá trị nhỏ như `hash_policy_id`, `scheme` và `result`. Không đưa account ID, email, IP, salt hoặc digest vào nhãn.

## 12. Chỉ mục và ràng buộc dữ liệu

Chỉ tạo chỉ mục phục vụ đường truy cập thực tế. Trong schema ví dụ, `account_id UNIQUE` đã tạo chỉ mục duy nhất để tìm credential theo tài khoản. Không cần chỉ mục trên `password_hash`; ứng dụng không tìm credential bằng cách tra ngược từ digest. Không tạo unique constraint trên hash vì mục tiêu của salt là làm các hash cho cùng mật khẩu khác nhau, và hash không phải định danh tài khoản.

Các ràng buộc cần cân nhắc:

- `account_id NOT NULL` và khóa ngoại để record thuộc về một tài khoản hợp lệ.
- `UNIQUE(account_id)` nếu chỉ có một mật khẩu hiện hành cho mỗi tài khoản.
- `password_hash NOT NULL` và giới hạn độ dài hợp lý theo các định dạng được hỗ trợ.
- `hash_policy_id NOT NULL` cho record mới.
- `credential_version > 0`.
- Kiểm tra timestamp và cập nhật nhất quán.
- Nếu dùng pepper, `pepper_key_id` phải trỏ tới phiên bản key được quản lý trong secret manager.

Không dùng một `CHECK` đơn giản dựa trên prefix để khẳng định toàn bộ encoded hash hợp lệ. Việc parse và xác minh cấu trúc phải do thư viện xử lý. Database constraint có thể giới hạn độ dài và trạng thái null, còn parser của ứng dụng xác nhận định dạng, tham số và policy.

## 13. Migration từ schema cũ

Giả sử hệ thống cũ lưu `password_hash` trong bảng `users`. Kế hoạch migration:

1. Lập inventory số lượng record, định dạng và trạng thái dữ liệu cũ bằng báo cáo có kiểm soát.
2. Tạo bảng `password_credentials` và role database mới.
3. Viết adapter xác minh định dạng cũ; tạo fixture tổng hợp để xác nhận cách ghép salt, encoding và digest.
4. Di chuyển record trong batch có kiểm tra, bảo toàn liên kết account ID và policy ID legacy.
5. Đối chiếu số lượng nguồn/đích, record lỗi và record không thể phân loại.
6. Chuyển luồng đăng nhập sang đọc bảng mới; trong giai đoạn cần thiết, duy trì khả năng rollback theo kế hoạch.
7. Sau khi xác minh thành công, rehash sang policy hiện tại và cập nhật record có điều kiện.
8. Xử lý tài khoản không hoạt động bằng quy trình đã phê duyệt.
9. Gỡ cột cũ sau khi kiểm tra ứng dụng, backup và báo cáo không còn phụ thuộc.

Không xóa cột hoặc bảng cũ ngay sau khi copy. Giữ một giai đoạn đối chiếu và rollback có thời hạn, với quyền truy cập được giới hạn. Backup chứa hash cũ vẫn là dữ liệu credential nhạy cảm và phải được bảo vệ theo retention policy.

### Bảng đối chiếu migration

| Nguồn cũ | Record mới | Kiểm tra |
|---|---|---|
| User ID | `account_id` | Không mất hoặc gán nhầm tài khoản |
| Hash cũ | `password_hash` | Giữ nguyên bytes/encoding theo định dạng đã xác nhận |
| Loại thuật toán | `hash_policy_id` | Ánh xạ đúng policy legacy |
| Pepper version (nếu có) | `pepper_key_id` | Tham chiếu đúng secret version |
| Thời điểm đổi mật khẩu | `password_changed_at` | Giữ nguyên ý nghĩa timestamp |
| Không có trường phiên bản | `credential_version` | Khởi tạo giá trị mặc định được thống nhất |

Nếu hệ thống cũ không ghi rõ thuật toán hoặc tham số, không suy đoán từ một vài mẫu hash. Dùng bằng chứng từ code và cấu hình cũ, tạo test vector, xác minh với chủ sở hữu dịch vụ và phân loại phần không chắc chắn thành ngoại lệ cần xử lý.

## 14. Kiểm thử record lưu trữ

Dùng tài khoản synthetic và mật khẩu giả trong môi trường kiểm thử. Không dùng credential production làm fixture.

| Ca kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| Tạo credential | Đăng ký một tài khoản mới | Có một record, policy hiện tại, hash không rỗng |
| Salt riêng | Tạo hai hash cho cùng mật khẩu | Encoded hash khác nhau do salt mới |
| Không lưu mật khẩu rõ | Kiểm tra database và log test | Không có trường hoặc log chứa password |
| Xác minh đúng | Đăng nhập bằng mật khẩu giả đúng | Verify thành công |
| Xác minh sai | Đăng nhập bằng mật khẩu khác | Verify thất bại |
| Hash không hỗ trợ | Đưa fixture sai định dạng | Từ chối có kiểm soát, không tiêu tốn tài nguyên bất thường |
| Policy mismatch | Metadata không khớp encoded hash | Báo lỗi và không tự chọn policy yếu hơn |
| Rehash | Verify thành công với policy cũ | Hash mới và policy mới được cập nhật |
| Rehash khi mật khẩu sai | Verify thất bại | Record không thay đổi |
| Request đồng thời | Hai request cập nhật cùng version | Chỉ một cập nhật CAS thành công; request còn lại đọc lại |
| Đổi mật khẩu | Thay mật khẩu sau xác minh | `password_changed_at` được cập nhật |
| Rehash | Chỉ thay thuật toán/tham số | `hash_updated_at` thay đổi, `password_changed_at` giữ nguyên |
| Inventory | Chạy báo cáo policy | Chỉ trả số lượng, không xuất hash |

Kiểm tra thêm giới hạn độ dài, Unicode, khoảng trắng, parser, tham số Argon2id/scrypt quá lớn và các định dạng bcrypt/PBKDF2 đang được hỗ trợ. Đo thời gian và bộ nhớ của verify dưới tải đồng thời để xác nhận record không cho phép tham số bất thường gây cạn tài nguyên.

## 15. Bài tập thực hành

Hãy thiết kế record cho một dịch vụ có các yêu cầu sau:

- Tài khoản mới dùng Argon2id.
- Tài khoản cũ có thể dùng bcrypt hoặc PBKDF2.
- Một hệ thống tích hợp có một nhóm credential scrypt.
- Pepper được bật cho một nhóm tài khoản, lưu trong secret manager.
- Có thể rehash khi đăng nhập đúng.
- Auditor cần biết số lượng credential theo policy mà không xem giá trị hash.

Thực hiện các nhiệm vụ:

1. Vẽ mô hình quan hệ giữa `accounts` và `password_credentials`.
2. Chọn các trường bắt buộc và giải thích vì sao cần từng trường.
3. Quyết định dùng encoded hash tự mô tả hay metadata có cấu trúc cho từng thuật toán.
4. Thiết kế policy registry có trạng thái `current` và `verify_only`.
5. Viết DDL có khóa chính, khóa ngoại, unique constraint và giới hạn phiên bản.
6. Mô tả luồng tạo record, xác minh và rehash.
7. Viết truy vấn inventory chỉ trả policy ID và số lượng.
8. Thiết kế cập nhật có điều kiện để tránh ghi đè khi hai request cùng thay đổi mật khẩu.
9. Mô tả cách lưu và xoay vòng `pepper_key_id` mà không lưu pepper trong database.
10. Viết bộ test bằng tài khoản synthetic và nêu bằng chứng cần lưu.

### Tiêu chí tự đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Mô hình dữ liệu | Mỗi tài khoản có một credential hiện hành; quan hệ và vòng đời rõ |
| An toàn lưu trữ | Không lưu password rõ; encoded hash được tạo bởi thư viện |
| Salt | Mỗi lần hash có salt riêng; không nhầm salt với pepper |
| Policy | Nhận diện được thuật toán, tham số và trạng thái hỗ trợ |
| Concurrency | Rehash và đổi mật khẩu có cập nhật có điều kiện |
| Pepper | Chỉ lưu key ID, bí mật nằm ngoài database |
| Inventory | Báo cáo aggregate không xuất hash hoặc định danh người dùng |
| Vận hành | Có kế hoạch migration, backup, quyền truy cập và xử lý tài khoản cũ |
| Kiểm thử | Có test đúng/sai, format lỗi, policy mismatch và request đồng thời |

## 16. Các lỗi thiết kế thường gặp

- **Lưu mật khẩu đã mã hóa để có thể giải mã:** thay bằng password hashing chuyên dụng.
- **Dùng SHA-256 một lần:** chuyển sang Argon2id hoặc thuật toán password hashing phù hợp với yêu cầu và môi trường.
- **Dùng salt chung:** để thư viện sinh salt ngẫu nhiên riêng cho từng hash.
- **Lưu pepper trong cùng database:** chỉ lưu ID tham chiếu, giữ bí mật trong secret manager/HSM.
- **Chỉ lưu tên thuật toán:** lưu encoded hash có tham số hoặc metadata đầy đủ và policy ID.
- **Cho runtime tự thay tham số:** quản lý policy bất biến, thay đổi qua review và release.
- **Rehash bằng cách băm chuỗi hash cũ:** chỉ rehash sau khi xác minh mật khẩu gốc thành công.
- **Ghi đè credential khi request đồng thời:** dùng credential version hoặc compare-and-swap.
- **Cập nhật password_changed_at khi rehash:** phân biệt thay đổi mật khẩu với nâng cấp hash.
- **Xuất hash để làm inventory:** chỉ xuất số liệu aggregate theo policy.
- **Cho mọi service đọc bảng credential:** áp dụng quyền tối thiểu và audit.
- **Gỡ verifier cũ khi vẫn còn record legacy:** đối chiếu inventory và xử lý tài khoản không hoạt động trước khi loại bỏ.

## 17. Checklist bàn giao thiết kế

- [ ] Có bảng credential riêng hoặc lý do rõ ràng nếu lưu cùng bảng tài khoản.
- [ ] Một tài khoản chỉ có một credential mật khẩu hiện hành theo mô hình đã chọn.
- [ ] `password_hash` chứa encoded hash do thư viện được phê duyệt tạo.
- [ ] `hash_policy_id` ánh xạ tới registry bất biến.
- [ ] Salt được sinh riêng; không lưu hoặc log bí mật không cần thiết.
- [ ] Nếu dùng pepper, chỉ lưu key ID và quản lý bí mật bên ngoài database.
- [ ] Có version/timestamp để cập nhật an toàn và truy vết.
- [ ] Rehash chỉ xảy ra sau xác minh thành công.
- [ ] Rehash không làm thay đổi thời điểm người dùng thực sự đổi mật khẩu.
- [ ] Có truy vấn inventory aggregate và kiểm tra metadata/hash mismatch.
- [ ] Có quyền riêng cho auth service, inventory job, DBA và auditor.
- [ ] Backup, replica và export được đưa vào phạm vi bảo vệ.
- [ ] Có test fixture synthetic cho tất cả định dạng còn được hỗ trợ.
- [ ] Có kế hoạch migration và xử lý tài khoản không hoạt động.

Một record lưu trữ được thiết kế tốt giúp ứng dụng xác minh mật khẩu bằng đúng thuật toán và tham số, đồng thời cho phép vận hành theo dõi policy, nâng cấp hash và điều tra thay đổi. Khi encoded hash, metadata, pepper reference, quyền truy cập và concurrency được xác định rõ, nhóm có thể hỗ trợ Argon2id, bcrypt, scrypt và PBKDF2 mà không làm lộ thêm credential trong quá trình vận hành.
