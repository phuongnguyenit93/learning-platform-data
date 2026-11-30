# Salt lưu ở đâu

**Salt thường được lưu ngay bên cạnh password hash, trong cùng bản ghi tài khoản hoặc cùng chuỗi password verifier.** Salt không phải bí mật cần giấu khỏi cơ sở dữ liệu. Khi người dùng đăng nhập, hệ thống cần đọc lại chính salt đã dùng để tạo hash trước đó; nếu tự tạo salt mới ở lần xác minh, kết quả sẽ khác và mật khẩu đúng có thể bị từ chối.

Đây là bài học của chương **Salt** trong module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module tập trung vào lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt và PBKDF2, sử dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này giải quyết câu hỏi cụ thể: **lưu salt ở đâu, lưu những gì cùng salt, và cách tổ chức dữ liệu thế nào để xác minh, sao lưu và nâng cấp an toàn?**

## 1. Trả lời trực tiếp: salt có thể nằm cùng cơ sở dữ liệu với hash

Hãy hình dung bảng tài khoản chứa một trường `password_verifier`. Trong một hệ thống sử dụng Argon2id, trường này có thể lưu chuỗi tự mô tả theo định dạng PHC, gồm tên thuật toán, phiên bản, tham số chi phí, salt và giá trị hash:

```text
users
┌────┬───────────────────┬─────────────────────────────────────────┐
│ id │ email             │ password_verifier                       │
├────┼───────────────────┼─────────────────────────────────────────┤
│ 42 │ an@example.test   │ $argon2id$v=19$m=65536,t=3,p=1$...$...  │
│ 43 │ binh@example.test │ $argon2id$v=19$m=65536,t=3,p=1$...$...  │
└────┴───────────────────┴─────────────────────────────────────────┘
```

Các dấu `...` ở đây chỉ **chỗ giữ chỗ để minh họa**, không phải giá trị mã hóa hợp lệ. Chuỗi PHC thực tế chứa các phần salt và hash được mã hóa bằng cách biểu diễn thích hợp, có thể được thư viện phân tích để kiểm tra mật khẩu. Giá trị `m=65536` trong ví dụ Argon2id có đơn vị KiB, tương đương 64 MiB; `t` và `p` là các tham số chi phí khác. **Đây là ví dụ định dạng, không phải bộ tham số khuyến nghị cố định cho mọi hệ thống.**

Thiết kế này an toàn hơn lưu mật khẩu dạng rõ vì hệ thống chỉ giữ dữ liệu **xác minh mật khẩu** (*password verifier*). Khi bảng `users` bị lộ, kẻ tấn công không đọc được ngay mật khẩu gốc. Tuy nhiên, họ có thể đem verifier về máy riêng để **dò đoán ngoại tuyến**. Do đó bảo vệ vẫn phụ thuộc vào mật khẩu đủ khó đoán, thuật toán chuyên dụng và chi phí hash phù hợp.

### Tại sao không cần giấu salt?

Salt là dữ liệu **không bí mật**, được tạo ngẫu nhiên riêng cho từng lần hash. Nó đảm bảo hai tài khoản dùng cùng một mật khẩu vẫn có hash khác nhau và hạn chế việc sử dụng lại bảng hash tính sẵn giữa nhiều người dùng. Để chống dò đoán, salt phải **đủ ngẫu nhiên, đủ dài, không được tái sử dụng tùy tiện**; salt không nhất thiết phải nằm ở một nơi bí mật.

Nếu kẻ tấn công chỉ biết salt mà không có hash/verifier, salt riêng lẻ không cho họ biết mật khẩu. Nếu họ lấy được **cả salt và hash**, họ có thể thử đoán, nhưng phải chạy lại thuật toán với tham số tương ứng cho các ứng viên. Đây chính là kịch bản cần phòng vệ bằng Argon2id, scrypt, bcrypt hoặc PBKDF2 có cấu hình thích hợp.

**Không nhầm salt với pepper.** Pepper là bí mật tùy chọn ở phía máy chủ, phải đặt trong ranh giới quyền truy cập tách biệt (chẳng hạn kho quản lý bí mật hoặc HSM). Lưu pepper trong cùng bảng `users`, cùng tệp xuất hoặc backup mà đối tượng tấn công lấy được sẽ làm mất lợi ích bảo vệ bổ sung của pepper.

## 2. Hai cách lưu trữ phổ biến

### Cách A — Một chuỗi verifier tự mô tả: thường được ưu tiên

Nhiều thư viện password hashing cung cấp API cấp cao trả về **một chuỗi đã chứa toàn bộ metadata** cần để xác minh. Ứng dụng lưu chuỗi đó vào một cột văn bản, chẳng hạn `password_hash` hoặc `password_verifier`.

Ví dụ minh họa một chuỗi PHC của Argon2id:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
  │         │    │                     │              │
  │         │    │                     │              └─ Giá trị hash
  │         │    │                     └─ Salt riêng, công khai
  │         │    └─ Chi phí bộ nhớ, số vòng, độ song song
  │         └─ Phiên bản Argon2
  └─ Thuật toán
```

Giá trị giữa dấu `<...>` là chỗ giữ chỗ trong tài liệu; **không nên tự ghép chuỗi theo sơ đồ này**. Thư viện chịu trách nhiệm sinh salt, mã hóa kết quả và phân tích verifier khi đăng nhập.

Ưu điểm của một chuỗi tự mô tả:

- Khó vô tình **đánh tráo salt hoặc tham số** của tài khoản này với hash của tài khoản khác.
- Sao lưu và khôi phục dễ hơn: copy đúng một giá trị verifier là giữ được bộ dữ liệu xác minh.
- Có thể quản lý nhiều thuật toán/chi phí theo từng tài khoản trong lúc **nâng cấp dần**.
- API xác minh biết cách đọc đúng salt và tham số từ giá trị đã lưu, giảm nguy cơ lập trình viên tự ghép các bước xử lý.

Điều kiện quan trọng là dùng **thư viện tin cậy** và hiểu định dạng mà thư viện thực sự tạo. Ví dụ, bcrypt thường dùng định dạng *modular crypt*:

```text
$2b$12$<22-ký-tự-salt-và-phần-hash-được-mã-hóa>
```

Ở bcrypt, salt và phần hash được trình bày trong cùng chuỗi theo một bố cục riêng; không thể suy diễn cú pháp PHC của Argon2id sang bcrypt. Nếu thư viện đã sinh và lưu salt trong chuỗi bcrypt thì **không cần sinh thêm một salt bên ngoài** chỉ để đặt vào cột khác.

### Cách B — Nhiều cột hoặc cấu trúc dữ liệu có phiên bản

Một số hệ thống cần lưu theo cấu trúc riêng vì giao thức tích hợp hoặc cơ sở dữ liệu hiện có. Khi ấy, các thành phần có thể nằm trong những cột khác nhau:

```sql
-- Sơ đồ minh họa, không bắt buộc dùng đúng tên cột này.
CREATE TABLE user_credentials (
    user_id        BIGINT PRIMARY KEY,
    kdf_algorithm  VARCHAR(32) NOT NULL,
    kdf_version    VARCHAR(32),
    cost_params    TEXT NOT NULL,
    salt           BYTEA NOT NULL,
    hash_value     BYTEA NOT NULL
);
```

Nếu dùng dạng này, ứng dụng phải bảo đảm `kdf_algorithm`, `kdf_version`, `cost_params`, `salt` và `hash_value` luôn được tạo, cập nhật và đọc **như một bộ dữ liệu nhất quán**. Chúng nên nằm trong cùng bản ghi hoặc cùng cấu trúc có liên kết không nhập nhằng, được cập nhật trong một giao dịch. `BYTEA` là kiểu minh họa theo PostgreSQL; hệ quản trị khác có kiểu nhị phân tương ứng.

**Không có yêu cầu mật mã nào bắt buộc phải tách salt sang một bảng khác.** Việc chia bảng có thể phục vụ kiến trúc phân quyền, nhưng không làm salt trở nên bí mật hoặc tự nâng mức an toàn của hash. Ngược lại, nếu thiết kế khiến hash và salt dễ mất liên kết trong quá trình sao lưu, chuyển dữ liệu hay nâng cấp thì hệ thống có thể làm người dùng không đăng nhập được.

| Tiêu chí | Một chuỗi verifier tự mô tả | Nhiều cột riêng |
| --- | --- | --- |
| Nơi lưu salt | Bên trong chuỗi hash/verifier | Cột `salt` hoặc trường nhị phân tương ứng |
| Nơi lưu tham số | Trong verifier | Các cột phiên bản/tham số |
| Lợi thế chính | Đơn giản và khớp với API hash/verify của thư viện | Dễ truy vấn metadata hoặc tích hợp schema có sẵn |
| Nguy cơ triển khai | Chọn thư viện hoặc định dạng thiếu tương thích | Ghép sai thuật toán, salt, cost và hash; cập nhật không đồng bộ |
| Chuyển đổi thuật toán | Lưu được verifier cũ và mới theo định dạng được hỗ trợ | Cần schema và logic đọc bản ghi theo phiên bản |

## 3. Salt được sinh khi nào và được đọc khi nào?

**Salt mới được sinh tại thời điểm tạo password hash**, thường khi người dùng đăng ký, đổi mật khẩu, đặt lại mật khẩu hoặc khi hệ thống rehash sau một lần xác minh thành công. Salt **không được sinh mới cho mỗi lần thử đăng nhập**.

```mermaid
flowchart TB
    A[Đăng ký hoặc đổi mật khẩu] --> B[Thư viện sinh salt ngẫu nhiên mới]
    B --> C[Password KDF xử lý mật khẩu, salt và cost]
    C --> D[Lưu verifier gồm thuật toán, tham số, salt và hash]
    D --> DB[(Cơ sở dữ liệu)]
    E[Đăng nhập lần sau] --> F[Lấy verifier đã lưu]
    DB --> F
    F --> G[Thư viện đọc salt và cost cũ từ verifier]
    G --> H[Xác minh với mật khẩu vừa nhập]
    H --> I{Mật khẩu đúng?}
    I -->|Không| J[Từ chối đăng nhập]
    I -->|Có| K[Tiếp tục luồng xác thực và tạo phiên]
```

Ví dụ giả định: người dùng đặt mật khẩu `TaoViDu123!`. Lần tạo hash đầu tiên dùng salt `S1` để sinh verifier `H1`. Khi người đó đăng nhập, hệ thống phải dùng lại **S1**, không tạo `S2`. Nếu dùng S2 thì ngay cả cùng mật khẩu cũng thường cho kết quả khác. Sau khi người dùng **đổi mật khẩu**, hệ thống tạo verifier mới và nên sinh salt `S3` mới.

Một salt dài **16 byte (128 bit)**, sinh bằng bộ tạo số ngẫu nhiên mật mã (*CSPRNG*), là lựa chọn phổ biến; nhiều thư viện uy tín tự thực hiện phần này. Với 128 bit ngẫu nhiên, nguy cơ hai salt trùng nhau trong quy mô tài khoản thông thường rất nhỏ. Độ dài và định dạng salt cụ thể phải thỏa yêu cầu của thuật toán/thư viện đang dùng.

Đừng sinh salt bằng thời gian, `Math.random()` trong môi trường không được thiết kế cho bí mật, email, tên đăng nhập hay một chuỗi cố định trong file cấu hình. Những giá trị đó có thể đoán được hoặc trùng lặp, làm giảm hiệu quả chống bảng tra cứu và chống sử dụng chung kết quả giữa các tài khoản.

### Một mã giả tối thiểu

```text
đăng_ký(user_id, password):
    verifier = password_hasher.hash(password)
    # Thư viện sinh salt riêng và nhúng tham số vào verifier.
    lưu(user_id, verifier)

đăng_nhập(user_id, password_nhập):
    verifier = đọc_verifier(user_id)
    hợp_lệ = password_hasher.verify(verifier, password_nhập)
    # verify lấy chính salt và tham số từ verifier đã lưu.
    nếu không hợp_lệ:
        trả_lỗi_chung()
    nếu password_hasher.needs_rehash(verifier):
        verifier_mới = password_hasher.hash(password_nhập)
        cập_nhật_có_điều_kiện(user_id, verifier_cũ=verifier,
                            verifier_mới=verifier_mới)
    tiếp_tục_kiểm_tra_MFA_và_tạo_phiên()
```

Đây là mã giả, không phải API cố định của mọi thư viện. Trong triển khai thật, cần xử lý bản ghi không tồn tại, verifier sai định dạng, ngoại lệ khi xác minh và rò rỉ thông tin về sự tồn tại của tài khoản. Khi cập nhật do rehash, thao tác **có điều kiện dựa trên giá trị cũ** giúp tránh ghi đè kết quả đổi mật khẩu vừa diễn ra từ một luồng khác.

## 4. Ví dụ Python: thư viện quản lý salt và lưu vào một cột

Ví dụ sau sử dụng API của `argon2-cffi`. Lựa chọn thực tế cho xác thực mật khẩu là để `PasswordHasher` xử lý salt và chuỗi verifier; ứng dụng chỉ lưu kết quả trả về và đưa chính kết quả đó vào hàm `verify`:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()


def create_verifier(password: str) -> str:
    # Salt ngẫu nhiên và tham số nằm trong chuỗi PHC do thư viện tạo.
    return hasher.hash(password)


def check_verifier(saved_verifier: str, password: str):
    try:
        hasher.verify(saved_verifier, password)
    except (VerificationError, InvalidHashError):
        return False, None

    if hasher.check_needs_rehash(saved_verifier):
        # Sinh verifier mới, thường có salt ngẫu nhiên mới.
        return True, hasher.hash(password)
    return True, None


# Ví dụ kết nối với tầng dữ liệu:
# saved = create_verifier(password_on_registration)
# database.store_verifier(user_id, saved)
# ok, replacement = check_verifier(database.get_verifier(user_id), password_input)
# if ok and replacement is not None:
#     database.update_if_current_value_matches(user_id, saved, replacement)
```

Trong một ứng dụng thật, `database` là lớp dữ liệu của hệ thống; lời gọi lưu/cập nhật ở cuối chỉ minh họa ý tưởng. Không gọi `create_verifier` mỗi lần kiểm tra đăng nhập rồi so sánh hai chuỗi mới, vì mỗi chuỗi có salt riêng nên không thể dùng so sánh ký tự đơn thuần. Không ghi các mật khẩu đầu vào vào log, bản xuất giám sát hoặc thông báo lỗi.

Các tham số mặc định của thư viện có thể thay đổi giữa phiên bản; cấu hình production cần được kiểm tra theo yêu cầu hiệu năng và mối đe dọa của hệ thống. Khi nâng cấu hình, API kiểu `check_needs_rehash` giúp xác định verifier cũ cần thay thế sau khi đã xác minh thành công.

## 5. Lưu salt cùng hash có khiến cơ sở dữ liệu kém an toàn?

**Không.** Salt vốn được giả định là có thể bị kẻ tấn công biết. Thiết kế password hashing đúng phải vẫn có giá trị phòng vệ khi toàn bộ salt, hash và tham số tính toán bị lộ. Điều quan trọng là kẻ tấn công không có sẵn mật khẩu gốc, và việc thử từng ứng viên phải trả chi phí tính toán/bộ nhớ đáng kể.

| Dữ liệu bị lộ | Kẻ tấn công làm được gì? | Hệ quả thiết kế |
| --- | --- | --- |
| Chỉ salt | Biết dữ liệu ngẫu nhiên công khai, chưa có verifier để xác nhận ứng viên | Không có lý do phải giữ salt như khóa bí mật |
| Salt và hash nhanh như `SHA-256(password + salt)` | Có thể đoán offline với tốc độ cao dù salt khác nhau | Salt không làm SHA-256 trở thành thuật toán lưu mật khẩu đủ chậm |
| Salt và Argon2id verifier có cost phù hợp | Có thể đoán offline, nhưng mỗi phép thử phải trả chi phí đáng kể | Vẫn cần mật khẩu khó đoán và biện pháp hạn chế lộ verifier |
| Plaintext password trong DB/log | Đọc được trực tiếp, không cần đoán | Không lưu mật khẩu rõ vào nơi lưu bền vững |
| DB cùng pepper hoặc khóa bí mật phía máy chủ | Có thể mất lợi ích bảo vệ bổ sung của pepper | Tách ranh giới truy cập kho bí mật khỏi nơi lưu verifier |

Ngay cả khi salt không bí mật, **password verifier vẫn là dữ liệu nhạy cảm**. Không nên trả salt/hash cho client, đưa vào API hồ sơ, cho phép mọi nhân sự đọc cột verifier, gửi qua hệ thống analytics hoặc ghi toàn bộ bản ghi tài khoản vào log. Khi verifier bị đánh cắp, đối tượng tấn công có thể thử dò mật khẩu ngoại tuyến.

Mã hóa ổ đĩa, mã hóa backup và TLS đều hữu ích, nhưng không biến salt thành bí mật và không thay thế password hashing. Người có quyền `SELECT` hợp lệ hoặc bản dump đã giải mã vẫn đọc được verifier. Cần đồng thời hạn chế quyền đọc và dùng thuật toán băm mật khẩu có cost phù hợp.

## 6. Salt khác gì với pepper, nonce và khóa bí mật?

| Thuật ngữ | Có phải bí mật không? | Lưu ở đâu? | Vai trò |
| --- | --- | --- | --- |
| **Salt cho password hash** | Không | Cùng verifier trong DB hoặc cùng bản ghi tương ứng | Tách hash giữa các mật khẩu giống nhau và hạn chế bảng tính sẵn |
| **Pepper** (tùy chọn) | **Có** | Secret manager, HSM hoặc kho khóa có quyền tách biệt | Tăng rào cản nếu chỉ DB bị lộ; cần kế hoạch xoay/thu hồi |
| **Nonce/IV của mã hóa** | Thường không cần bí mật; yêu cầu tính duy nhất/ngẫu nhiên tùy thuật toán | Cùng ciphertext và metadata mã hóa | Đảm bảo tính đúng đắn/an toàn của chế độ mã hóa |
| **Khóa mã hóa** | **Có** | KMS/HSM hoặc cơ chế quản lý khóa phù hợp | Cho phép mã hóa, giải mã; lộ khóa có thể làm mất tính bí mật |
| **Password hash/verifier** | Không phải mật khẩu gốc, nhưng cần hạn chế lộ | DB xác thực, có kiểm soát quyền và backup | Kiểm tra mật khẩu; lộ verifier mở đường dò đoán offline |

Không dùng salt như thể nó là *secret token* hay khóa mã hóa. Một salt Argon2id không phải nonce được tự động đưa vào AES-GCM; hai cơ chế có yêu cầu tạo và dùng giá trị khác nhau. Với password hashing, điều cần lưu là **salt đã dùng để tạo verifier**; với mã hóa xác thực, phải lưu nonce đúng theo yêu cầu của thuật toán mã hóa và bảo vệ khóa riêng.

Nếu ứng dụng dùng pepper, cần xác định kỹ thứ tự áp dụng (ví dụ cơ chế dựa trên HMAC được thiết kế và đánh giá), quyền truy cập, tính sẵn sàng của secret manager và tác động khi thay pepper. Không tự “thêm pepper” bằng cách ghép chuỗi tùy tiện vào đầu/cuối mật khẩu mà không xem xét thư viện và vòng đời hệ thống.

## 7. Salt trong sao lưu, khôi phục và đồng bộ dữ liệu

Vì salt là một thành phần của password verifier, sao lưu cần giữ **đúng cặp hash–salt** cùng thuật toán, phiên bản và tham số chi phí. Nếu một bản restore chỉ khôi phục hash nhưng sinh salt mới, xác minh mật khẩu sẽ thất bại với mật khẩu gốc. Nếu một lần đồng bộ cập nhật hash và salt vào hai thời điểm khác nhau, người dùng cũng có thể bị khóa đăng nhập tạm thời.

```mermaid
flowchart LR
    V[Verifier đầy đủ] --> B[(Backup có kiểm soát)]
    B --> R[Restore đúng phiên bản / tham số]
    R --> A[API verify dùng salt gốc]
    A --> C{Đúng mật khẩu?}
    C -->|Có| S[Đăng nhập hoặc nâng cấp hash]
    C -->|Không| E[Từ chối an toàn]
```

Những nguyên tắc vận hành quan trọng:

- **Backup verifier như một đơn vị:** giữ toàn bộ chuỗi PHC/modular crypt hoặc đồng bộ tất cả trường cấu thành bản ghi xác minh.
- **Bảo vệ backup bằng quyền truy cập, mã hóa và thời hạn lưu giữ:** salt công khai không làm cho toàn bộ verifier trở thành dữ liệu có thể công khai.
- **Đảm bảo tương thích khi khôi phục:** phần mềm sau restore phải hiểu định dạng thuật toán, phiên bản và cost cũ, hoặc có lộ trình phục hồi hợp lệ.
- **Đồng bộ theo bản ghi/giao dịch:** tránh trạng thái hash mới nhưng salt cũ, hoặc tham số mới nhưng hash cũ.
- **Không xuất verifier khi không cần:** hệ thống báo cáo, hỗ trợ khách hàng và kho phân tích thường chỉ cần ID hoặc trạng thái tài khoản, không cần salt/hash.

Hệ thống có thể mã hóa toàn bộ cơ sở dữ liệu hoặc cột verifier khi lưu trữ để giảm rủi ro ở một số lớp truy cập. Đây là lớp bổ sung; ứng dụng vẫn phải dùng password hashing. Việc tách salt sang một dịch vụ khác không nên được dùng như lý do bỏ kiểm soát quyền trên nơi lưu hash.

## 8. Điều gì thay đổi khi đổi mật khẩu hoặc nâng cấp hash?

### Đổi mật khẩu và đặt lại mật khẩu

Khi người dùng đổi hoặc đặt lại mật khẩu, hệ thống nên tạo **hash mới với salt ngẫu nhiên mới** theo cấu hình hiện tại. Không tái sử dụng salt cũ chỉ vì cùng tài khoản. Bản ghi verifier mới thay bản ghi cũ; quy trình đặt lại phải được bảo vệ bằng token có thời hạn, dùng một lần và kiểm soát phiên đăng nhập.

### Nâng cấp từ tham số cũ lên tham số mới

Một bản ghi cũ có thể chứa Argon2id với mức cost thấp; bản ghi mới cần cấu hình mạnh hơn sau khi benchmark. Nếu verifier lưu đầy đủ metadata, hệ thống có thể xác minh bằng tham số cũ, rồi **rehash sau khi người dùng nhập đúng mật khẩu**. Rehash thường sinh salt mới, thay hash và cập nhật tham số cùng lúc.

```text
Trước:
  algorithm = argon2id
  params    = cấu hình A
  salt      = salt_A
  hash      = hash_A

Sau khi verify thành công và cần rehash:
  algorithm = argon2id
  params    = cấu hình B
  salt      = salt_B mới, ngẫu nhiên
  hash      = hash_B
```

Hệ thống **không thể nâng cấp đúng cách chỉ bằng cách thay salt hoặc tăng số vòng lặp trong metadata** khi không có mật khẩu gốc. Hash mới phải được tính lại bằng mật khẩu người dùng vừa nhập đúng (hoặc được tạo trong luồng đặt lại hợp lệ). Với tài khoản không đăng nhập lâu và không còn hỗ trợ thuật toán quá cũ, có thể cần yêu cầu đặt lại mật khẩu.

### Di chuyển từ lưu mật khẩu kém an toàn

Nếu hệ thống cũ lưu `SHA-256(password)` không salt, chỉ thêm cột `salt` vào DB **không làm digest cũ trở thành một hash có salt**. Một quy trình chuyển đổi có thể hỗ trợ xác minh thuật toán cũ tạm thời, rồi thay bằng verifier mới từ mật khẩu thực người dùng cung cấp sau xác minh; đồng thời phải có kế hoạch ngừng chấp nhận định dạng yếu. Không giả định chỉ “hash lại digest cũ” sẽ tương đương một password hasher tiêu chuẩn.

Nếu trước đây lưu mật khẩu dạng rõ, có thể tạo hash chuẩn từ những giá trị hiện có trong một đợt chuyển đổi có kiểm soát; tuy nhiên phải đánh giá các bản sao plaintext, log, backup đã tồn tại và nguy cơ dữ liệu bị lộ trước đó. Việc xóa cột plaintext khỏi bảng hiện tại **không thu hồi được mật khẩu từng bị tiết lộ**.

## 9. Những lỗi phổ biến về nơi lưu salt

| Lỗi thiết kế | Hậu quả | Cách sửa |
| --- | --- | --- |
| Sinh salt mới khi **verify** mật khẩu | Mật khẩu đúng cũng không khớp với hash cũ | Đọc salt từ verifier đã lưu |
| Một salt chung trong file cấu hình cho mọi tài khoản | Mất tính độc lập giữa các bản ghi; thuận lợi cho việc dùng chung kết quả dò | Sinh salt ngẫu nhiên riêng cho từng lần tạo hash |
| Tạo salt từ email/tên đăng nhập hoặc thời gian | Giá trị dự đoán được, có thể trùng hoặc thay đổi | Để thư viện sinh bằng CSPRNG |
| Giữ salt ở service bí mật nhưng không sao lưu/khôi phục nhất quán | Mất salt có thể khiến người dùng không xác minh được mật khẩu | Lưu cùng verifier; tách và giữ bí mật **pepper** nếu có |
| Đã có salt trong chuỗi PHC nhưng tự nối thêm một salt nữa | Logic xác minh không nhất quán hoặc lệ thuộc cơ chế tự chế | Dùng API hash/verify của thư viện; tránh ghép tay |
| Chỉ lưu `salt` và `hash` mà bỏ phiên bản hoặc cost | Không biết tham số cũ để xác minh và nâng cấp | Lưu toàn bộ metadata xác minh |
| Trả verifier qua API vì “salt công khai” | Làm lộ hash, tăng nguy cơ tấn công ngoại tuyến | Hạn chế truy cập toàn bộ verifier |
| Đổi salt trong DB mà không tính lại hash | Không còn xác minh được mật khẩu | Tạo cặp salt/hash mới từ mật khẩu hợp lệ |
| Lưu pepper cùng DB vì nhầm với salt | Nếu DB bị lộ, lớp bảo vệ pepper có thể mất | Quản lý pepper ở ranh giới quyền riêng |
| Dùng salt với một lần SHA-256 rồi cho là đủ an toàn | Salt không làm hash nhanh trở thành hash chống dò đoán | Dùng Argon2id, scrypt, bcrypt hoặc PBKDF2 với cost phù hợp |

## 10. Bài tập tình huống: nên đặt salt ở đâu?

**Tình huống 1 — PostgreSQL lưu một cột `password_hash`:** ứng dụng dùng Argon2id qua thư viện cấp cao, nhận được chuỗi PHC đã bao gồm salt. **Giải pháp:** lưu nguyên chuỗi vào cột `password_hash`; khi đăng nhập đưa nguyên chuỗi vào hàm verify. Không cần cột salt bổ sung.

**Tình huống 2 — Tích hợp yêu cầu tách `salt` và `hash_value`:** hệ thống lưu thuật toán, phiên bản, cost, salt và hash trong cùng một bản ghi credential. **Giải pháp:** có thể chấp nhận nếu luôn đồng bộ các trường và dùng API đúng định dạng. Đảm bảo chuyển đổi từ dạng lưu trữ sang đầu vào mà thư viện xác minh mong đợi được thực hiện nhất quán.

**Tình huống 3 — Nhân viên đề xuất đưa salt vào KMS để kẻ tấn công DB không biết:** **Không cần thiết về mặt bảo mật password hash.** Lưu salt cùng verifier sẽ đơn giản và dễ vận hành hơn. Nếu muốn thêm một bí mật không nằm trong DB, phải xem xét **pepper** với kiến trúc, quyền và kế hoạch xoay khóa riêng.

**Tình huống 4 — Hai người vô tình có cùng mật khẩu:** nếu salt được sinh ngẫu nhiên riêng, hai verifier thông thường vẫn khác nhau. **Không cần ngăn người dùng dùng cùng mật khẩu bằng cách so sánh hash**; việc phòng vệ cần tập trung vào mật khẩu bị lộ/phổ biến, cách chọn mật khẩu và bảo mật luồng đăng nhập.

**Tình huống 5 — Khôi phục một backup chỉ chứa hash, không chứa salt:** ứng dụng không thể xác minh các mật khẩu cũ bằng cách tự sinh salt thay thế. **Giải pháp:** tìm bản sao lưu đầy đủ hoặc dùng luồng đặt lại mật khẩu hợp lệ; sửa thiết kế backup để giữ nguyên bộ metadata verifier về sau.

**Tình huống 6 — Đổi cấu hình bcrypt sang Argon2id:** một số tài khoản còn verifier bcrypt có salt nằm trong chuỗi modular crypt, các tài khoản mới dùng chuỗi PHC Argon2id. **Giải pháp:** hỗ trợ đọc đúng định dạng cũ trong giai đoạn chuyển tiếp, verify thành công rồi rehash sang Argon2id với salt mới. Không cần chuyển salt bcrypt sang định dạng Argon2id thủ công.

## 11. Bảng kiểm thiết kế trước khi triển khai

| Câu hỏi kiểm tra | Kết quả mong đợi |
| --- | --- |
| Salt có được tạo bằng nguồn ngẫu nhiên mật mã không? | Có; ưu tiên để thư viện uy tín sinh |
| Mỗi lần tạo password verifier có salt riêng không? | Có; tránh salt chung và salt dự đoán được |
| Salt được lưu cùng hash và tham số đủ để verify không? | Có; một chuỗi verifier tự mô tả hoặc một bộ cột nhất quán |
| Ứng dụng có dùng lại salt đã lưu khi đăng nhập không? | Có; không tạo salt mới trong bước verify |
| Có lưu thuật toán/phiên bản/cost bên cạnh hash không? | Có; phục vụ xác minh cũ và nâng cấp an toàn |
| Có lộ hash/salt qua API, log, export hoặc analytics không? | Hạn chế toàn bộ verifier dù salt không bí mật |
| Pepper có nằm ngoài DB và ngoài quyền truy cập của người chỉ đọc verifier không? | Có, nếu hệ thống thực sự dùng pepper |
| Backup/restore có giữ được toàn bộ metadata verifier không? | Có; kiểm tra tính nhất quán và khả năng tương thích |
| Khi đổi mật khẩu/rehash có sinh salt mới và cập nhật nguyên bộ không? | Có; cập nhật an toàn và tránh ghi đè đồng thời |
| Cost và thuật toán lưu mật khẩu có phù hợp nguy cơ offline không? | Được benchmark và cập nhật; có kế hoạch chuyển đổi |

## 12. Ghi nhớ

- **Salt được lưu cùng password hash là thiết kế bình thường và đúng.** Nhiều thư viện nhúng salt, thuật toán, phiên bản và cost vào một chuỗi verifier; một số hệ thống lưu các thành phần bằng cột riêng.
- **Salt không cần bí mật; password verifier vẫn phải hạn chế đọc.** Nếu hash và salt bị lộ, kẻ tấn công có thể đoán mật khẩu ngoại tuyến, nên phải dùng password hashing có cost thích hợp.
- **Tạo salt ngẫu nhiên mới khi tạo hash, dùng lại salt đã lưu khi verify.** Đừng tự đặt lại salt ở lần đăng nhập hoặc thay một mình trường salt.
- **Salt và pepper khác nhau.** Salt được lưu gần hash; pepper là bí mật tùy chọn được bảo vệ ngoài DB và có vòng đời quản lý riêng.
- **Backup và nâng cấp phải giữ tính nhất quán.** Cần đủ metadata để xác minh hash cũ, và chỉ thay sang hash mới sau khi có mật khẩu hợp lệ hoặc một luồng khôi phục phù hợp.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): salt, pepper, lựa chọn thuật toán, work factor và nâng cấp password hash.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): cấu trúc đầu vào, salt và tham số của Argon2.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): lưu password verifier chống dò đoán ngoại tuyến và quản lý quá trình xác thực.
