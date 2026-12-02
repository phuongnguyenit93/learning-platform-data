# Parse và validate record: đọc password hash an toàn trước khi verify

**Chương:** Định dạng lưu trữ  
**Chủ đề:** Parse và validate record  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, sử dụng Argon2id/bcrypt/scrypt/PBKDF2, salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện **password verifier record** và các thành phần thuật toán, phiên bản, tham số chi phí, salt, kết quả dẫn xuất và định danh pepper.
2. Phân biệt rõ **parse**, **validate**, **verify** và **rehash**; hiểu vì sao record đã đúng định dạng chưa có nghĩa mật khẩu đúng.
3. Phân tích cú pháp của các định dạng thông dụng như **PHC string của Argon2id**, **Modular Crypt Format của bcrypt** và **PBKDF2 có metadata rõ ràng**.
4. Áp dụng **allowlist thuật toán**, giới hạn kích thước/chi phí, kiểm tra mã hóa và quy tắc xử lý lỗi trước khi chạy KDF tiêu tốn CPU/RAM.
5. Triển khai một ví dụ Python có kiểm soát cho việc phân loại record, validate metadata và xác minh bằng thư viện password hashing đáng tin cậy.
6. Thiết kế migration, kiểm thử dữ liệu hỏng, xử lý bản ghi legacy và bảo vệ luồng xác thực trước lạm dụng.

## 1. Password verifier record là gì?

Khi người dùng đặt mật khẩu, hệ thống không nên lưu bản rõ hoặc mật khẩu được mã hóa để có thể giải mã. Thay vào đó, ứng dụng lưu **password verifier**, thường gồm kết quả của password KDF và thông tin cần để kiểm tra một mật khẩu ứng viên trong tương lai.

Một record có thể là một chuỗi chuẩn do thư viện tạo ra hoặc một cấu trúc database chứa nhiều trường:

```text
account_id       = 42
scheme           = "argon2id"
scheme_version   = 1
password_hash    = "$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>"
pepper_id        = null  # Chỉ có nếu hệ thống sử dụng pepper.
updated_at       = <thời điểm cập nhật>
```

Ở đây `<salt>` và `<digest>` chỉ là chỗ giữ chỗ, **không phải dữ liệu hash thật**. Chuỗi PHC của Argon2id có thể tự chứa tên thuật toán, phiên bản, các tham số chi phí, salt và kết quả. Những trường như `account_id`, `scheme_version` hoặc `pepper_id` là metadata của ứng dụng, không mặc nhiên là một phần của PHC.

**Mục tiêu của record** là cho phép hệ thống xác minh ứng viên mà không cần biết hoặc khôi phục mật khẩu gốc. Khác với mã hóa hai chiều, password hashing không có thao tác giải mã lấy lại mật khẩu để gửi cho người dùng.

Nếu không lưu đủ metadata, một bản cập nhật thư viện hoặc tăng work factor có thể khiến các hash cũ không còn kiểm tra đúng. Nếu lưu metadata không được ràng buộc/kiểm tra, bản ghi bị lỗi hoặc bị sửa có thể kích hoạt quá nhiều phép tính hay đưa ứng dụng vào đường xác minh không được hỗ trợ.

## 2. Parse, validate, verify và rehash khác nhau như thế nào?

Bốn thao tác thường bị gọi chung là “check password hash”, nhưng chúng phục vụ những mục đích khác nhau:

| Thao tác | Câu hỏi cần trả lời | Kết quả mong đợi |
| --- | --- | --- |
| **Parse** | Có đọc được cấu trúc, tên trường, phiên bản và tham số từ record? | Một cấu trúc nội bộ đã phân loại hoặc lỗi parse |
| **Validate** | Các giá trị có thuộc những định dạng, phiên bản, giới hạn và chính sách được phép? | Record đủ điều kiện đưa tới verifier hoặc lỗi định dạng/chính sách |
| **Verify** | Mật khẩu ứng viên có khớp bộ xác minh đã lưu không? | `true` / `false` hoặc lỗi hệ thống cần xử lý |
| **Needs rehash** | Sau xác minh thành công, thuật toán/tham số/format có cần nâng cấp? | Quyết định tạo hash mới theo chính sách hiện hành |

Một record **có thể parse được nhưng không hợp lệ để xử lý**. Ví dụ:

```text
$argon2id$v=19$m=999999999,t=3,p=1$<salt>$<digest>
```

Parser có thể đọc số `999999999` ở trường `m`, nhưng không được vì thế để thư viện ngay lập tức cấp phát lượng bộ nhớ không thể đáp ứng. Phải có **giới hạn theo chính sách và ngân sách tài nguyên** trước khi verify.

Một record **đúng định dạng và hợp lệ** vẫn không bảo đảm mật khẩu ứng viên khớp. Chỉ thư viện KDF chạy với đầu vào đúng mới trả lời được câu hỏi đó.

Một record **verify thành công** vẫn có thể sử dụng cost thấp hoặc thuật toán legacy. Lúc này hệ thống mới cân nhắc rehash từ **mật khẩu vừa được xác minh**, không sửa chuỗi hash bằng thao tác thay tên thuật toán hoặc thay tham số.

```mermaid
flowchart TD
    A["Đọc password verifier của tài khoản"] --> B["Giới hạn kích thước và kiểm tra kiểu dữ liệu"]
    B --> C["Parse định dạng + thuật toán + metadata"]
    C --> D{"Validate allowlist và resource bounds"}
    D -->|Không hợp lệ| E["Fail closed; phản hồi chung; cảnh báo vận hành"]
    D -->|Hợp lệ| F["Verify mật khẩu bằng thư viện đúng thuật toán"]
    F --> G{"Khớp mật khẩu?"}
    G -->|Không| H["Từ chối đăng nhập; áp dụng kiểm soát thử sai"]
    G -->|Có| I{"Cần nâng cấp scheme/work factor?"}
    I -->|Có| J["Hash lại mật khẩu đúng với salt mới, chính sách mới"]
    J --> K["Cập nhật DB có điều kiện"]
    I -->|Không| L["MFA / kiểm tra rủi ro / cấp phiên"]
    K --> L
```

## 3. Tại sao record cũng là dữ liệu cần kiểm tra?

Dữ liệu password hash thường lấy từ database nên dễ bị xem là “nội bộ, chắc chắn đúng”. Nhưng record có thể không đáng tin vì:

- **Lỗi dữ liệu**: migration dở dang, cột bị cắt, encoding/collation thay đổi, bug ứng dụng cũ.
- **Nhập dữ liệu legacy**: đồng bộ từ nhiều hệ thống, bản ghi có prefix/version hoặc chính sách tiền xử lý khác nhau.
- **Tác động của kẻ tấn công**: quyền sửa DB, SQL injection, tài khoản quản trị bị chiếm hoặc dữ liệu nhập gián tiếp tác động metadata.
- **Nâng thư viện**: parser cũ và parser mới chấp nhận tập định dạng khác nhau.
- **Sai chính sách vận hành**: metadata cost cực lớn gây treo CPU/RAM, cost quá thấp làm giảm phòng vệ nếu được sử dụng để tạo verifier mới.
- **Backup/restore**: khôi phục bản ghi cũ, tạo lại hash legacy trong khi mã nguồn chỉ còn đường xác minh mới.

Vì vậy hãy coi record là **đầu vào qua ranh giới tin cậy**. Tuy nhiên, cũng cần hiểu giới hạn của parse/validate: nếu đối phương có quyền **thay hẳn password hash trong database** bằng hash của mật khẩu do họ chọn, một parser chuẩn vẫn thấy record hợp lệ. Ngăn việc chiếm tài khoản trong trường hợp đó cần **bảo vệ quyền ghi DB, integrity/audit, quản lý giao dịch và ứng phó sự cố**, không chỉ kiểm tra định dạng.

## 4. Các dạng lưu trữ thường gặp

### 4.1. Argon2id — PHC string format

Một chuỗi Argon2id điển hình do thư viện tạo ra có cấu trúc:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
│         │    │                   │             │
│         │    │                   │             └─ Kết quả dẫn xuất
│         │    │                   └─ Salt của bản ghi
│         │    └─ Memory cost m (KiB), time cost t, parallelism p
│         └─ Phiên bản thuật toán, ví dụ v=19
└─ Biến thể Argon2id
```

**Các điểm cần kiểm tra:**

- `argon2id` có nằm trong allowlist thuật toán ứng dụng chấp nhận không?
- Phiên bản `v` có được thư viện và chính sách hỗ trợ không?
- `m`, `t`, `p` có là số nguyên dương và nằm trong **giới hạn an toàn** không?
- `m` có tương thích với `p` và yêu cầu thuật toán không? Argon2 yêu cầu memory cost hợp lệ tương ứng với số lane; một ràng buộc cơ bản là `m >= 8p`.
- Salt/hash có mã hóa hợp lệ, độ dài hợp lý và không vượt trần kích thước record không?
- Có tham số lặp lại, tham số lạ, thứ tự hoặc encoding không được thư viện triển khai hỗ trợ không?

**Cần phân biệt:** parser của thư viện là nguồn có thẩm quyền để hiểu **toàn bộ cú pháp PHC** mà thư viện chấp nhận. Một lớp tiền kiểm tra ở ứng dụng có thể đọc các tham số đã định trước để áp đặt resource bounds nhưng không nên tự thay thế thuật toán verify bằng code xử lý hash thủ công.

### 4.2. bcrypt — Modular Crypt Format (MCF)

Một hash bcrypt thông dụng dài khoảng **60 ký tự ASCII**:

```text
$2b$12$<22 ký tự salt><31 ký tự hash>
│   │    │                 │
│   │    │                 └─ Kết quả bcrypt đã mã hóa
│   │    └─ Salt riêng, mã hóa bằng bảng ký tự bcrypt
│   └─ Cost (thường tăng theo lũy thừa 2)
└─ Prefix/biến thể bcrypt
```

Có thể gặp `$2a$`, `$2b$`, `$2y$` hoặc những biểu diễn lịch sử khác. Không mặc định mọi thư viện đều hỗ trợ tất cả prefix hoặc có cùng hành vi đối với mật khẩu dài và byte đặc biệt.

Kiểm tra trước verify: prefix được cho phép, hai chữ số cost có nằm trong giới hạn chấp nhận, độ dài chuỗi và bảng ký tự bcrypt hợp lệ. Dù một giá trị thuộc phạm vi cost có thể được thư viện xử lý, ứng dụng vẫn cần **ngưỡng vận hành** để không cho bản ghi bất thường buộc CPU chạy rất lâu.

Bcrypt có vấn đề quan trọng với **đầu vào trên 72 byte**: một số phiên bản có thể cắt âm thầm, số khác từ chối. Điều này là **chính sách xử lý mật khẩu**, không phải cú pháp của record. Việc parse được hash bcrypt không xác nhận hệ thống đã bảo vệ toàn bộ mật khẩu/passphrase người dùng nhập.

### 4.3. PBKDF2 — thường là định dạng do hệ thống/framework quy định

PBKDF2-HMAC không có một chuỗi lưu trữ duy nhất bắt buộc cho mọi ứng dụng. Một thiết kế có thể sử dụng dạng minh họa:

```text
pbkdf2-sha256$600000$<salt-base64>$<derived-key-base64>
```

Để verify, ứng dụng phải biết:

- **PRF**: ví dụ HMAC-SHA256, không chỉ tên mơ hồ `PBKDF2`.
- **Iterations**: số vòng thực tế được dùng khi tạo bộ xác minh.
- **Salt** và **derived key**: byte cần giải mã đúng, có giới hạn và không bị thay đổi bởi collation.
- **Độ dài derived key**, quy tắc mã hóa đầu vào, phiên bản của schema và chính sách pepper (nếu có).
- **Các định dạng legacy** của framework khác đã được phép hỗ trợ.

Không tự đoán PBKDF2 từ độ dài hex/base64. Một digest 32 byte có thể thuộc nhiều cấu trúc khác nhau.

### 4.4. scrypt và những format khác

scrypt cũng cần `N/r/p`, salt và kết quả dẫn xuất. Các framework có thể lưu ở một dạng tự mô tả hoặc cột riêng. Không giả định chuỗi bất kỳ mang chữ `scrypt` là một chuẩn PHC có cú pháp thống nhất trên mọi thư viện.

Nguyên tắc chung: **chốt rõ định dạng mà thư viện và ứng dụng hỗ trợ**, phân loại theo metadata/phiên bản có kiểm soát và không dùng một regex “đa năng” tự suy đoán mọi KDF.

## 5. Quy trình validate theo các lớp

### Lớp 1 — Kiểu dữ liệu và kích thước thô

Trước khi phân tích các con số:

1. Bản ghi có đúng kiểu dữ liệu dự kiến, ví dụ chuỗi ASCII hoặc đối tượng metadata cố định không?
2. Có vượt **giới hạn kích thước** cho một password verifier record không?
3. Có byte NUL, ký tự điều khiển, dấu cách lạ, xuống dòng hoặc Unicode bất thường trong phần format **chỉ được phép là ASCII** không?
4. Có trường thiếu, `null`, lồng dữ liệu ngoài schema hoặc duplicate key JSON không?
5. Có vô tình chuyển `bytes` thành `str` bằng quy tắc encoding phụ thuộc môi trường không?

Một trần kích thước record, ví dụ **512 hoặc 1024 byte** cho các scheme đã quy định, là biện pháp phòng lỗi và DoS; trần chính xác cần được chọn theo format thực tế của hệ thống, không coi là quy định mật mã chung.

**Không áp dụng giới hạn ASCII lên mật khẩu người dùng.** Mật khẩu có thể là Unicode và cần được xử lý theo chính sách đầu vào riêng. Chỉ **chuỗi định dạng hash/metadata** mới nên được mã hóa ASCII theo scheme nếu thiết kế yêu cầu như vậy.

### Lớp 2 — Phân loại thuật toán theo allowlist

Chỉ chấp nhận một số format đã được phê duyệt:

```text
allowed_verifier_schemes = {
    "argon2id-current",
    "bcrypt-legacy-explicitly-approved",
    "pbkdf2-sha256-legacy-explicitly-approved",
}
```

Mỗi format phải có **bộ parse và verify tương ứng**. Không làm theo các kiểu sau:

- Nếu chuỗi bắt đầu bằng `$argon2` thì tự động chấp nhận **Argon2d** hoặc mọi phiên bản không dự kiến.
- Nếu Argon2id verify lỗi thì thử SHA-256 trực tiếp “để tương thích”.
- Nếu record hỏng thì chuyển sang **mật khẩu mặc định**, chấp nhận token reset hoặc bỏ qua xác minh.
- Nếu `algorithm` do dữ liệu không đáng tin chỉ định thì gọi một hàm crypto bất kỳ bằng tên từ chuỗi đó.

**Fail closed:** record không có scheme phù hợp phải bị từ chối xác minh; bên ngoài vẫn trả phản hồi đăng nhập chung, bên trong ghi sự kiện vận hành tối thiểu và hướng người dùng tới luồng khôi phục đáng tin cậy nếu cần.

### Lớp 3 — Validate tham số và resource bounds

Đây là điểm quan trọng nhất đối với password KDF vì **metadata quyết định chi phí thực thi**.

| Thuật toán | Trường cần kiểm tra | Ví dụ lỗi / rủi ro |
| --- | --- | --- |
| Argon2id | `m`, `t`, `p`, version, salt/hash length | `m` cực lớn có thể gây cấp phát RAM vượt ngân sách |
| bcrypt | prefix, cost, encoded length, alphabet | Cost quá lớn làm mỗi verify tiêu tốn CPU quá lâu |
| scrypt | `N`, `r`, `p`, salt, giới hạn bộ nhớ | N/r/p bất thường làm vượt RAM hoặc giới hạn thư viện |
| PBKDF2-HMAC | PRF, iterations, salt, dkLen | Iterations khổng lồ gây CPU DoS hoặc dkLen quá lớn tạo tính toán không cần thiết |

**Giới hạn để chấp nhận verifier cũ không nhất thiết trùng với cấu hình tạo hash mới.** Ví dụ chính sách hiện hành có `Argon2id m=65536`, nhưng hệ thống vẫn có một số bản ghi hợp lệ ở `m=32768`. Nếu chỉ chấp nhận đúng `65536`, mọi người dùng legacy sẽ bị khóa. Nên có một **dải chấp nhận có kiểm soát** cho dữ liệu đã biết, trong khi **hash mới** luôn dùng cấu hình hiện hành.

Ngược lại, không nên chấp nhận vô điều kiện mọi con số vì “thư viện xử lý được”. Chỉ số quá lớn có thể làm máy chủ treo; giá trị phi thực tế hoặc số âm là dấu hiệu record lỗi.

### Lớp 4 — Validate encoding và độ dài trường

Argon2 PHC thường dùng dạng base64 **không có dấu `=` cuối** cho salt/hash, còn một định dạng PBKDF2 tự thiết kế có thể dùng **base64 chuẩn có padding** hoặc base64url. Không tự biến các cách mã hóa này thành một dạng duy nhất nếu format legacy không quy định như vậy.

Kiểm tra cần xem xét:

- Chỉ những ký tự thuộc alphabet của format được phép.
- Giải mã strict, có giới hạn số byte **trước và sau** khi decode.
- Salt có đủ chiều dài cần thiết và không bị tái sử dụng cố ý khi tạo mới.
- Derived key/digest có độ dài chính xác hoặc trong phạm vi được scheme hỗ trợ.
- Có chấp nhận hay không các biến thể biểu diễn base64 khác nhau cùng chỉ một dãy byte? Định dạng mới nên **canonical** để tránh nhiều chuỗi tương đương.
- Không nhầm salt/hash được mã hóa bằng base64 với byte gốc và không lấy số ký tự base64 làm độ dài entropy.

**Salt không phải bí mật**, nhưng phần hash/verifier là dữ liệu nhạy cảm, phải hạn chế truy cập vào database và log.

### Lớp 5 — Kiểm tra nhất quán metadata bên ngoài và bên trong

Nếu DB có cả `scheme="argon2id"` **và** chuỗi bắt đầu `$2b$`, phải coi đó là **xung đột dữ liệu**. Không âm thầm tin một trường và bỏ trường khác.

Nếu một ứng dụng sử dụng `pepper_id`:

- `pepper_id` chỉ là ID phiên bản, **không phải khóa**.
- Chỉ cho phép những key ID có trong allowlist/mapping theo môi trường và scheme đã đăng ký.
- Không ghép ID tùy ý thành đường dẫn secret manager để đọc bất cứ bí mật nào.
- Nếu khóa cần thiết không tồn tại hoặc secret manager lỗi, **fail closed** và báo lỗi hệ thống phù hợp; không tự xác minh “bỏ pepper”.

## 6. Ví dụ record đúng, record lỗi và record nguy hiểm

| Record / tình huống | Parser nên làm gì? | Lý do |
| --- | --- | --- |
| Argon2id có `v=19,m=65536,t=3,p=1`, salt/digest đúng | Chấp nhận vào đường verify nếu thuộc chính sách | Dữ liệu có cấu trúc hợp lệ |
| Argon2id `m=999999999` | **Từ chối trước khi verify** | Đề phòng RAM/DoS |
| Argon2id chứa `m=65536,m=1024` hoặc tham số lạ | Từ chối hoặc dùng parser thư viện có chính sách rõ, không tự chọn “giá trị cuối” | Tránh ambiguity và downgrade |
| Argon2d trong hệ thống chỉ hỗ trợ Argon2id | Từ chối; migration qua luồng đã thiết kế riêng | Không tự mở rộng allowlist |
| Bcrypt cost `99` | Từ chối trước thư viện | Chi phí không thể kiểm soát |
| Bcrypt prefix không hỗ trợ ở thư viện hiện dùng | Từ chối có kiểm soát | Không giả định mọi prefix tương đương |
| PBKDF2 `iterations=-1` hoặc `10e9` | Từ chối | Không phải số nguyên thập phân theo schema |
| PBKDF2 được lưu salt base64 hỏng | Từ chối | Không có byte đầu vào đáng tin |
| Record bị cắt còn một nửa trong DB | Từ chối, ghi lỗi dữ liệu vận hành | Không thử tự phục hồi bằng đoán format |
| Hash có cú pháp hợp lệ, mật khẩu ứng viên sai | Verify trả sai | Parse/validate không thay thế verify |
| Hash hợp lệ nhưng work factor cũ | Verify đúng rồi xét nâng cấp | Legacy hợp lệ không đồng nghĩa cần khóa tài khoản |

## 7. Ví dụ Python: parse an toàn, giới hạn trước verify

Phần này minh họa một **allowlist hẹp** gồm:

- Argon2id PHC `v=19`.
- Bcrypt `$2b$` cho bản ghi legacy đã xác nhận.
- PBKDF2-HMAC-SHA256 với một format **tự định nghĩa rõ ràng**: `pbkdf2-sha256$iterations$salt_base64$derived_base64`.

Ví dụ sử dụng `argon2-cffi` và `bcrypt` (cài bằng package manager của dự án). Nó **không** hỗ trợ mọi PHC/MCF có thể xuất hiện trên thế giới và **không** phải parser/password manager production hoàn chỉnh. Các dải chi phí là **minh họa giới hạn vận hành**, cần lập theo dữ liệu thực tế, threat model và benchmark.

```python
import base64
import binascii
import hashlib
import hmac
import re
from dataclasses import dataclass

import bcrypt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

MAX_RECORD_CHARS = 512
MAX_PASSWORD_BYTES = 1024  # Chính sách ví dụ, không cắt âm thầm.

# Đây là allowlist có chủ ý, không phải toàn bộ chuẩn PHC.
ARGON2ID_RE = re.compile(
    r"\$argon2id\$v=19\$m=([1-9][0-9]*),t=([1-9][0-9]*),"
    r"p=([1-9][0-9]*)\$([A-Za-z0-9+/]+)\$([A-Za-z0-9+/]+)\Z"
)
BCRYPT_2B_RE = re.compile(
    r"\$2b\$([0-9]{2})\$([./A-Za-z0-9]{53})\Z"
)
PBKDF2_RE = re.compile(
    r"pbkdf2-sha256\$([1-9][0-9]*)\$([A-Za-z0-9+/=]+)"
    r"\$([A-Za-z0-9+/=]+)\Z"
)

@dataclass(frozen=True)
class ParsedVerifier:
    scheme: str
    encoded: str
    iterations: int | None = None
    salt: bytes | None = None
    expected: bytes | None = None

def decode_phc_b64(segment: str) -> bytes:
    # Argon2 PHC dùng base64 không padding.
    if len(segment) > 128:
        raise ValueError("PHC segment too long")
    padded = segment + "=" * ((-len(segment)) % 4)
    try:
        decoded = base64.b64decode(padded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid PHC base64") from exc

    # Không chấp nhận nhiều biểu diễn cho cùng một dãy byte.
    if base64.b64encode(decoded).decode("ascii").rstrip("=") != segment:
        raise ValueError("Non-canonical PHC base64")
    return decoded

def decode_canonical_b64(segment: str) -> bytes:
    # Format PBKDF2 trong ví dụ dùng base64 chuẩn có padding.
    if len(segment) > 128:
        raise ValueError("Base64 segment too long")
    try:
        decoded = base64.b64decode(segment, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid base64") from exc
    if base64.b64encode(decoded).decode("ascii") != segment:
        raise ValueError("Non-canonical base64")
    return decoded

def parse_verifier(encoded: str) -> ParsedVerifier:
    if not isinstance(encoded, str):
        raise ValueError("Verifier must be text")
    if not (1 <= len(encoded) <= MAX_RECORD_CHARS):
        raise ValueError("Invalid verifier length")
    if not encoded.isascii():
        raise ValueError("Verifier format must be ASCII")

    m = ARGON2ID_RE.fullmatch(encoded)
    if m is not None:
        memory_kib = int(m.group(1))
        time_cost = int(m.group(2))
        parallelism = int(m.group(3))

        # Dải CHẤP NHẬN được minh họa, không phải chuẩn bắt buộc.
        if not (32768 <= memory_kib <= 262144):
            raise ValueError("Argon2id memory outside policy")
        if not (1 <= time_cost <= 8):
            raise ValueError("Argon2id time cost outside policy")
        if not (1 <= parallelism <= 4):
            raise ValueError("Argon2id parallelism outside policy")
        if memory_kib < 8 * parallelism:
            raise ValueError("Invalid memory/lane relationship")

        salt = decode_phc_b64(m.group(4))
        digest = decode_phc_b64(m.group(5))
        if not (16 <= len(salt) <= 32):
            raise ValueError("Unexpected Argon2id salt length")
        if not (16 <= len(digest) <= 64):
            raise ValueError("Unexpected Argon2id hash length")
        return ParsedVerifier("argon2id", encoded)

    m = BCRYPT_2B_RE.fullmatch(encoded)
    if m is not None:
        cost = int(m.group(1))
        if not (10 <= cost <= 15):
            raise ValueError("bcrypt cost outside policy")
        return ParsedVerifier("bcrypt-2b", encoded)

    m = PBKDF2_RE.fullmatch(encoded)
    if m is not None:
        iterations = int(m.group(1))
        if not (100000 <= iterations <= 2000000):
            raise ValueError("PBKDF2 iterations outside policy")
        salt = decode_canonical_b64(m.group(2))
        expected = decode_canonical_b64(m.group(3))
        if len(salt) != 16 or len(expected) != 32:
            raise ValueError("Unexpected PBKDF2 lengths")
        return ParsedVerifier(
            "pbkdf2-sha256",
            encoded,
            iterations=iterations,
            salt=salt,
            expected=expected,
        )

    # Không thử lần lượt SHA-256, MD5 hay các scheme không biết.
    raise ValueError("Unsupported or malformed verifier")
```

**Điểm đáng chú ý của parser:**

1. `fullmatch` buộc toàn bộ record khớp với một format được cho phép, không chấp nhận prefix hợp lệ cộng thêm dữ liệu tùy ý.
2. Mỗi scheme có **kiểm tra riêng** về phiên bản, salt, hash length và tham số chi phí.
3. `decode_phc_b64` và `decode_canonical_b64` thể hiện rằng **PHC không padding** và **base64 chuẩn có padding** là hai quy tắc format khác nhau.
4. `MAX_RECORD_CHARS` cùng giới hạn segment chặn input rất lớn trước bước decode và KDF.
5. Dải `m/t/p`, bcrypt cost, PBKDF2 iterations chỉ minh họa. Production phải căn cứ vào **thông số của hash cũ thực tế** và giới hạn tài nguyên của hạ tầng, không đặt ngưỡng tùy tiện làm khóa người dùng hợp lệ.
6. Parser này chỉ nhận `$2b$` để giữ phạm vi rõ. Nếu có dữ liệu `$2a$`/`$2y$`, phải bổ sung **có chủ đích**, kiểm thử tính tương thích và hành vi thư viện trước khi đưa vào allowlist.

### 7.1. Verify bằng API của thư viện

Sau parse/validate, **không tự tính hàm nén Argon2 hoặc mô phỏng bcrypt**. Chỉ dùng thư viện chuyên dụng để xác minh.

```python
argon_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: cấu hình TẠO MỚI minh họa.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

def verify_parsed(password: str, record: ParsedVerifier) -> bool:
    if not isinstance(password, str):
        raise ValueError("Invalid password input")
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds input policy")

    if record.scheme == "argon2id":
        try:
            # Thư viện tự đọc m/t/p từ encoded hash đã validate.
            return argon_hasher.verify(record.encoded, password)
        except (InvalidHashError, VerificationError):
            return False

    if record.scheme == "bcrypt-2b":
        # Ví dụ này không cho phép silent truncation.
        # Legacy từng cắt >72 byte cần đường xử lý riêng.
        if len(raw) > 72:
            raise ValueError("bcrypt password exceeds supported bytes")
        try:
            return bcrypt.checkpw(raw, record.encoded.encode("ascii"))
        except ValueError:
            return False

    if record.scheme == "pbkdf2-sha256":
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            raw,
            record.salt,
            record.iterations,
            dklen=32,
        )
        return hmac.compare_digest(actual, record.expected)

    raise ValueError("Unknown verifier scheme")
```

Ví dụ sử dụng `ParsedVerifier` từ hàm parse. Trong hệ thống thật, nên **không coi mọi exception như sai mật khẩu**. Có ba nhóm kết quả cần phân biệt trong logic nội bộ:

- **Sai mật khẩu**: verify hoàn thành và báo không khớp.
- **Record hỏng hoặc không được phép**: parse/validate thất bại; báo sự cố dữ liệu/bản ghi, không thử format dự phòng tùy tiện.
- **Lỗi hệ thống**: thiếu RAM, thư viện/KMS không phản hồi hoặc DB lỗi; **fail closed**, có cảnh báo vận hành và phản hồi phù hợp, không cấp phiên.

Bên ngoài nên dùng **phản hồi xác thực chung** để hạn chế enumeration. Hệ thống observability có thể phân biệt loại lỗi bằng mã sự kiện nội bộ nhưng **không log password, raw verifier, pepper hoặc token**.

### 7.2. Sinh bản ghi PBKDF2 phù hợp format của ví dụ

```python
import secrets

def create_pbkdf2_example(password: str) -> str:
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds input policy")

    iterations = 600_000  # Chỉ minh họa, cần benchmark.
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", raw, salt, iterations, dklen=32
    )
    return "$".join([
        "pbkdf2-sha256",
        str(iterations),
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(derived).decode("ascii"),
    ])

test_record = create_pbkdf2_example("chi-la-mat-khau-gia-lap")
parsed = parse_verifier(test_record)
assert parsed.scheme == "pbkdf2-sha256"
assert verify_parsed("chi-la-mat-khau-gia-lap", parsed)
assert not verify_parsed("mat-khau-sai", parsed)
```

Các ví dụ này là **mã minh họa**, không phải hệ thống xác thực hoàn chỉnh. Chúng chưa có kiểm tra mật khẩu bị lộ, normalization theo policy, giới hạn login, session/MFA, xử lý race khi nâng cấp, pepper, timeout và kiểm tra tải dưới nhiều KDF concurrent.

## 8. Nguyên tắc “parse trước KDF” không được hiểu máy móc

Ở mức kiến trúc, bước parse/validate nên rẻ hơn đáng kể so với hash/verify để tránh DoS. Tuy nhiên vẫn có các chi tiết cần chú ý:

- **Bước parse cũng có thể bị lạm dụng** nếu biểu thức chính quy gây backtracking tốn CPU, input không giới hạn hoặc decode cấp phát quá lớn. Dùng format hẹp, anchored regex, cap độ dài và giới hạn số trường trước.
- **Giới hạn chi phí** phải được thực thi trước gọi thuật toán hoặc thư viện có thể phân bổ RAM/CPU theo metadata.
- **Không tự parse để thay thế thư viện mã hóa**: chỉ trích metadata nhằm quyết định có cho phép verify, còn cách tính hash để thư viện đảm nhiệm.
- **Không suy đoán phiên bản từ vài ký tự đầu**: chuỗi có prefix giống PHC nhưng sai tham số không phải record hợp lệ.
- **Không chấp nhận mọi hash legacy để giữ tỷ lệ đăng nhập**: mở quá nhiều đường verify làm tăng khả năng sai sót, downgrade và khó kiểm toán.

Một chiến lược tốt là có **hai lớp**: lớp validation của ứng dụng áp dụng allowlist/resource budget, sau đó thư viện được duy trì kiểm tra định dạng và thực hiện phép xác minh thực sự.

### Tránh regex mất nhiều thời gian

Một biểu thức quá tổng quát như `(.+)+` trên input dài có thể làm parser mất nhiều CPU trước cả khi chạy KDF. Trong ví dụ, các regex dùng lớp ký tự cụ thể và được giới hạn bởi `MAX_RECORD_CHARS`. Với dữ liệu có cấu trúc phức tạp hơn, có thể dùng parser tuần tự hoặc thư viện định dạng đáng tin cậy.

## 9. Kiểm soát cost và nguy cơ gây DoS

Vì cost được lưu trong verifier, việc cho phép một bản ghi bất thường có thể gây hậu quả lớn.

### Argon2id

Nếu `m=65536` KiB, một lần verify dùng khoảng **64 MiB vùng nhớ làm việc chính**. Nếu 40 phép chạy cùng lúc:

```text
RAM KDF gần đúng = 40 × 64 MiB
                 = 2560 MiB
                 = 2,5 GiB

Chưa gồm:
  - bộ nhớ ứng dụng/runtime
  - database client, queue, cache
  - overhead của thuật toán/thư viện
  - tải của các dịch vụ khác trên cùng máy/node
```

Nếu parser chấp nhận một record tự ý đặt `m` ở mức hàng trăm GiB, chỉ một phép verify có thể đòi hỏi quá nhiều RAM. Vì vậy phải có **hard cap m/t/p** theo chính sách, thêm **giới hạn tổng số KDF đang chạy** theo ngân sách tài nguyên.

### bcrypt

Cost bcrypt tăng theo thang gần `2^cost`; cost cao bất thường có thể khiến một request giữ CPU quá lâu. Ngay cả khi chuỗi hash đúng kiểu, vẫn phải kiểm tra cost thuộc vùng cho phép trước `checkpw`.

### PBKDF2

Metadata `iterations` quá lớn có thể khiến CPU chạy thời gian dài. Số vòng phải là số nguyên hợp lệ, trong phạm vi chính sách, và mọi thay đổi phải được benchmark. Trường `dkLen` nếu được cho phép điều chỉnh cần có giới hạn rõ để tránh tính nhiều block không cần thiết.

### Một sai lầm về “dummy hash”

Để giảm khác biệt thời gian giữa tài khoản tồn tại và không tồn tại, một số hệ thống chạy một KDF đối với tài khoản không có thật. Nếu triển khai không có rate limit và giới hạn đồng thời, kẻ tấn công có thể gửi nhiều username giả để gây tải KDF.

Lựa chọn cách làm giảm enumeration phải gắn với **threat model và capacity planning**. Không cho phép luồng “username không tồn tại” bỏ qua mọi kiểm soát abuse trước khi gọi một KDF đắt.

## 10. Metadata có phiên bản và pepper

Một password verifier record đôi khi có thêm metadata:

```json
{
  "scheme_version": 2,
  "scheme": "argon2id-hmac-sha256-prehash",
  "encoded_hash": "$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>",
  "pepper_id": "pepper-v3"
}
```

Đây là **record minh họa**; nếu ứng dụng dùng pre-hash có pepper, cần có bộ xử lý đúng scheme. Không được đưa hash của scheme `argon2id-hmac-sha256-prehash` vào bộ verify Argon2id thuần với mật khẩu gốc, vì đầu vào thực tế của KDF là kết quả HMAC tiền xử lý.

### Quy tắc cho scheme có pepper

- `scheme` phải chỉ rõ pepper được đưa vào **trước hay sau KDF**, dùng thuật toán nào và version mấy.
- `pepper_id` cho biết ID khóa được phép dùng, **không** chứa bản thân pepper.
- Khóa pepper phải ở **secret manager/KMS/HSM ngoài DB**, tách quyền với nơi lưu verifier.
- Chỉ cho phép ID trong danh sách phiên bản đã cấp cho ứng dụng; không dùng ID từ DB làm đường dẫn hoặc tên resource tùy ý để lấy secret.
- Khi thiếu khóa, lỗi KMS hoặc scheme không khớp, **không fallback sang verify không pepper**.
- Khi đổi pepper, hash cũ vẫn cần khóa version cũ để verify, rồi tạo hash mới sau xác minh thành công hoặc dùng quy trình reset đáng tin cậy.

**Không nên lưu raw password KDF output chưa pepper cùng một tag HMAC hậu xử lý** nếu điều đó cho phép kẻ tấn công kiểm tra mật khẩu offline bằng raw output, bỏ qua pepper.

## 11. Khi nào parse record không phải là đủ?

### 11.1. Mật khẩu đầu vào và Unicode

Chuỗi verifier là dữ liệu **ASCII theo schema**; mật khẩu người dùng có thể là Unicode. Parser không quyết định được các quy tắc như:

- Có chuẩn hóa Unicode NFC hay giữ nguyên các code point đã nhập không?
- Độ dài tính theo code point, grapheme hay byte UTF-8?
- Có giới hạn body/input rõ ràng để chống DoS nhưng vẫn chấp nhận passphrase dài không?
- Với bcrypt legacy, liệu một phần mật khẩu sau byte thứ 72 từng bị bỏ qua âm thầm không?
- Các service đăng ký, đăng nhập, đổi mật khẩu và reset có cùng chính sách xử lý đầu vào không?

Các quy tắc này phải được **phiên bản hóa nếu có thay đổi** và áp dụng trước khi đưa mật khẩu vào verifier tương ứng. Một record bcrypt đúng cú pháp không chứng minh hệ thống cũ đã xác minh đầy đủ mật khẩu dài.

### 11.2. Database collation và encoding

Hash được mã hóa ASCII phải được lưu và truy xuất **nguyên vẹn**. Không áp dụng những phép biến đổi như:

- Chuyển chữ hoa/thường, trim dấu cách hoặc normalize chuỗi hash ngoài schema.
- Cắt bớt cột vì độ dài cố định quá ngắn cho Argon2id/format khác.
- Chuyển từ bytes sang Unicode theo encoding mặc định rồi ghi lại.
- Ép JSON field thành số floating-point làm mất chính xác `iterations`.
- Bỏ mất metadata `scheme`, `pepper_id` khi backup/restore.

Dùng cột/kiểu phù hợp, encoding rõ ràng, kiểm tra migration schema và chỉ tạo record qua thư viện/adapter được kiểm soát.

### 11.3. Giá trị cost cũ nhưng vẫn hợp lệ

Nếu bản ghi dùng cost thấp, parser nên có khả năng **nhận diện và xác minh** nó trong chính sách legacy được phê duyệt, sau đó nâng cấp. “Không đạt tham số hiện hành” không tự động đồng nghĩa “hỏng format”.

Ngược lại, nếu bản ghi dùng cost **quá cao so với hard cap** gây nguy cơ cạn tài nguyên, hệ thống không được cố chạy verify chỉ vì muốn cứu một tài khoản; cần đường khôi phục/điều tra phù hợp.

## 12. Rehash: nâng cấp sau khi verify đúng

Khi tăng work factor hoặc chuyển từ bcrypt/PBKDF2 sang Argon2id, ứng dụng **không thể chỉ chỉnh metadata trong record**.

```text
SAI:
  password_hash = "$argon2id$v=19$m=32768,t=2,p=1$..."
  sửa chuỗi "m=32768" thành "m=65536"
  rồi coi như đã tăng độ mạnh.

ĐÚNG:
  1. Parse/validate hash cũ.
  2. Verify mật khẩu người dùng vừa nhập theo hash cũ.
  3. Nếu thành công, tạo hash mới từ mật khẩu đó,
     với salt mới và m/t/p theo chính sách hiện hành.
  4. Cập nhật hash mới có điều kiện.
```

Ví dụ luồng cập nhật có điều kiện:

```sql
UPDATE account_credentials
SET password_verifier = :new_verifier,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND password_verifier = :old_verifier;
```

Nếu câu lệnh cập nhật **0 dòng**, một phiên khác có thể đã đổi mật khẩu, reset hoặc nâng cấp hash; không được ghi đè trạng thái mới chỉ để hoàn tất rehash. Hãy xử lý như tranh chấp, kiểm tra lại policy/session nếu cần. Với database hoặc các hệ thống đa kho, phiên bản credential riêng có thể phù hợp hơn so sánh chuỗi hash dài.

**Không rehash từ chuỗi hash cũ như thể đó là plaintext password.** Một thuật toán tạo verifier mới từ đầu vào **mật khẩu gốc vừa verify thành công**, không từ dữ liệu một chiều lưu ở DB.

### Hash cũ không có định dạng nhận diện

Một cột chứa 64 ký tự hex có thể là SHA-256, nhưng **không được kết luận chỉ bằng độ dài**. Nếu trước đây ứng dụng lưu format không có version, cần kiểm kê mã tạo/verify và dữ liệu legacy, tạo mapping rõ, rồi chỉ hỗ trợ các đường xác minh đã được biết. Đừng viết “nếu hash không khớp với Argon2id thì thử SHA-256/MD5” theo kiểu đoán mọi phương án.

## 13. Xử lý lỗi an toàn và không lộ thông tin

Hệ thống nên phân biệt trạng thái ở **bên trong**, nhưng giới hạn thông tin bộc lộ ra ngoài:

| Trạng thái nội bộ | Xử lý vận hành | Phản hồi bên ngoài |
| --- | --- | --- |
| Sai mật khẩu | Ghi nhận lần thất bại và áp dụng rate limit | Thông báo đăng nhập không thành công, không tiết lộ chi tiết |
| Account không tồn tại | Áp dụng chống enumeration và abuse controls | Thông điệp chung theo chính sách |
| Verifier record hỏng | Cảnh báo integrity/khôi phục, không cấp phiên | Không cung cấp nội dung hash, scheme hoặc parser error |
| Scheme/version chưa hỗ trợ | Có đường migration/khôi phục được phê duyệt | Thông điệp chung hoặc lỗi hỗ trợ thích hợp |
| KDF resource cap bị vượt | Từ chối chạy phép tính; cảnh báo và điều tra | Không cấp phiên, không công bố giá trị cost |
| KMS/pepper không sẵn sàng | Fail closed, cảnh báo lỗi dịch vụ | Lỗi tạm thời phù hợp, không coi là mật khẩu đúng |
| Verify đúng | Tiếp tục MFA, risk controls, quản lý phiên | Chỉ cấp phiên sau khi đủ điều kiện |

Không đưa raw exception của parser lên HTTP response, không in `stored_hash` vào stack trace/log ứng dụng và không dùng chính sự khác nhau giữa các lỗi để tiết lộ tài khoản có tồn tại hay không.

**Không giải quyết mọi lỗi bằng việc trả `false` rồi bỏ qua cảnh báo.** Record bị hỏng hàng loạt có thể là dấu hiệu migration thất bại hoặc sự cố integrity, cần được xử lý khác với các lần nhập sai mật khẩu bình thường.

## 14. Kế hoạch kiểm thử, fuzz và kiểm tra tương thích

Một bộ kiểm thử tốt cần bao phủ **đúng định dạng**, **dữ liệu hỏng**, **giá trị biên** và **khả năng vận hành**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Argon2id PHC hợp lệ, mật khẩu đúng | Parse/validate thành công, verify đúng |
| Argon2id PHC hợp lệ, mật khẩu sai | Parse/validate thành công, verify sai |
| Argon2id `m` quá lớn | Từ chối **trước verify**; không cấp phát lượng RAM đó |
| Argon2id `t=0`, `p=0`, `m < 8p` | Từ chối theo chính sách |
| Argon2i/d xuất hiện khi chỉ allowlist Argon2id | Từ chối có kiểm soát |
| Version PHC không hỗ trợ | Từ chối, không tự hạ cấp |
| Bcrypt `$2b$` đúng độ dài/cost | Parse/validate và verify bằng bcrypt tương ứng |
| Bcrypt có cost bất thường `99` | Từ chối trước khi KDF tốn CPU |
| Bcrypt prefix legacy `$2y$` chưa được phép | Từ chối; migration riêng nếu cần |
| PBKDF2 có iterations âm, chữ, lũy thừa dạng `1e6` | Từ chối trước khi chạy PBKDF2 |
| PBKDF2 base64 thiếu/ký tự lạ/không canonical | Từ chối |
| Salt hoặc digest được decode sai độ dài | Từ chối |
| Record có ký tự newline, NUL hoặc Unicode lạ | Từ chối trong format ASCII |
| Record quá dài, nhiều đoạn lặp hoặc regex input xấu | Parser giới hạn công việc, không treo |
| Trường scheme ngoài DB mâu thuẫn prefix bên trong | Từ chối record không nhất quán |
| `pepper_id` tùy ý hoặc không được cấp quyền | Không truy cập secret ngoài allowlist |
| Secret manager lỗi | Fail closed, không verify bỏ pepper |
| Mật khẩu Unicode/byte dài | Xử lý theo input policy; không âm thầm cắt |
| Hash legacy tham số thấp nhưng được hỗ trợ | Verify đúng, đánh dấu cần nâng cấp |
| Hai request cùng rehash | Chỉ cập nhật có điều kiện; không đè thay đổi mật khẩu |
| Đăng ký/đổi/reset tạo hash mới | Chỉ dùng scheme và chi phí hiện hành |
| Database bị lộ giả định | Threat model vẫn đánh giá được offline guessing và khả năng lộ pepper |
| Kiểm tra log và trace | Không có mật khẩu, pepper, raw KDF intermediate hoặc verifier không cần thiết |

### Fuzzing parser

Có thể tạo nhiều record **giả** bằng cách biến đổi một bản ghi kiểm thử đã biết:

- Xóa/nhân đôi dấu `$`, thêm ký tự không hợp lệ.
- Đổi các tham số thành số rất lớn, số âm, rỗng, giá trị có số 0 đầu hoặc chuỗi dài.
- Cắt record ở mọi vị trí, thêm newline, NUL, ký tự Unicode.
- Thay salt/hash bằng base64 lỗi, base64 hợp lệ nhưng sai độ dài.
- Đổi prefix, version, thứ tự trường hoặc thêm tham số không được hỗ trợ.

Kỳ vọng: parser **từ chối nhanh, không crash và không gọi KDF** khi dữ liệu chưa đạt kiểm tra. Cần đo thời gian parse, CPU/memory và số phép verify thực sự được gọi. Dùng **dữ liệu giả và môi trường kiểm thử**, tránh đưa mật khẩu thật vào bộ fuzz fixture.

### Kiểm thử nâng thư viện

Khi cập nhật `argon2-cffi`, `bcrypt` hoặc framework authentication, chạy tập fixture kiểm thử theo **từng version/format đã được sử dụng**. Đặc biệt lưu ý bcrypt giới hạn 72 byte, các prefix lịch sử, Unicode normalization và khả năng thư viện mới từ chối record mà phiên bản cũ từng chấp nhận.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Tin rằng DB luôn có dữ liệu hợp lệ | Migration hoặc bản ghi bị sửa có thể kích hoạt chi phí ngoài kiểm soát | Parse/validate ở ranh giới tin cậy |
| Parse được `m=999999999` rồi chạy Argon2id | Nguy cơ cấp phát RAM cực lớn | Hard cap m/t/p trước verify |
| Regex chỉ kiểm tra prefix `^\$argon2` | Có thể nhận cả biến thể hoặc chuỗi hỏng | Allowlist + fullmatch + thư viện verify |
| Tự tính hash thủ công từ các field đã parse | Sai thuật toán/encoding và tăng rủi ro mật mã | Giao verify cho thư viện được duy trì |
| Chấp nhận mọi kiểu “hash có vẻ đúng” | Downgrade và sai định dạng legacy | Scheme/version dispatch rõ ràng |
| Cho phép fallback sang SHA-256 nếu verify Argon2id sai | Tạo đường yếu ngoài chính sách | Fail closed, không thử nhiều thuật toán tùy tiện |
| Lưu scheme ngoài DB nhưng không đối chiếu với encoded hash | Metadata có thể mâu thuẫn | Validate consistency |
| Nhầm base64 PHC và base64url/chuẩn | Salt/digest giải mã sai hoặc có dạng không chuẩn | Cố định quy tắc theo format |
| Từ chối tất cả hash chi phí thấp hơn chính sách mới | Khóa người dùng legacy hợp lệ | Phân biệt accepted legacy và new policy |
| Không giới hạn cost lớn vì “chưa từng xảy ra” | Metadata hỏng hoặc bị sửa có thể DoS | Resource caps và concurrency limits |
| Sửa tham số trong chuỗi hash để nâng cấp | Verify không khớp, không có hash mới đúng | Rehash từ mật khẩu đã xác minh |
| Bọc Argon2id quanh raw SHA-256 digest cũ | Không tương đương nâng cấp từ mật khẩu gốc | Migrate khi verify hoặc reset an toàn |
| Xử lý mọi lỗi parser như “mật khẩu sai” và không cảnh báo | Che giấu dữ liệu hỏng/sự cố integrity | Tách lỗi nội bộ, phản hồi ngoài chung |
| Ghi toàn bộ hash/pepper trong log debug | Tăng bề mặt lộ credential | Log tối thiểu, phân quyền và redaction |
| Chỉ kiểm tra login, bỏ qua reset/import | Đường tạo verifier yếu vẫn tồn tại | Chung một policy tạo và xác minh |

## 16. Bài tập tình huống

Một dịch vụ đã triển khai ba thế hệ lưu trữ:

- **Nhóm A:** Argon2id PHC với `m=32768,t=2,p=1`, còn được xác minh.
- **Nhóm B:** bcrypt `$2b$` với cost cũ, có một số tài khoản từng cho phép mật khẩu dài.
- **Nhóm C:** PBKDF2-HMAC-SHA256 với iterations được lưu trong cột riêng.

Ứng dụng mới tạo Argon2id với `m=65536,t=3,p=1`, salt riêng. Một lỗi đồng bộ dữ liệu làm một bản ghi xuất hiện `m=999999999`.

**Câu hỏi 1.** Vì sao phải kiểm tra `m` trước khi giao record cho Argon2id verify?

**Gợi ý:** `m` quyết định bộ nhớ làm việc. Một giá trị bất thường có thể gây cấp phát vượt RAM/DoS. Parser và policy phải chặn trước khi KDF thực thi.

**Câu hỏi 2.** Các hash Argon2id của nhóm A có cần bị từ chối chỉ vì khác cấu hình tạo mới không?

**Gợi ý:** Không nhất thiết. Hãy tách **chính sách chấp nhận legacy** với **chính sách tạo hash hiện hành**. Nếu A nằm trong danh sách được phép, verify đúng rồi nâng cấp sau đăng nhập thành công.

**Câu hỏi 3.** Nếu hệ thống chỉ nhìn tiền tố `$argon2` để cho phép, nguy cơ gì xảy ra?

**Gợi ý:** Có thể vô tình nhận cả Argon2i/d hoặc format phiên bản chưa được thẩm định. Cần allowlist cụ thể, validate version và giới hạn tài nguyên.

**Câu hỏi 4.** Vì sao bcrypt legacy với mật khẩu dài trên 72 byte cần chú ý ngay cả khi record parse được?

**Gợi ý:** Parser chỉ biết cú pháp hash. Một số thư viện cũ có thể đã cắt input ở byte thứ 72; verify thành công không chứng minh phần suffix đã được kiểm tra. Cần chính sách migration/reset riêng.

**Câu hỏi 5.** Nếu Argon2id hash cũ đã verify đúng, có thể chỉ đổi `m=32768` thành `m=65536` không?

**Gợi ý:** Không. Cần dùng mật khẩu vừa xác minh để chạy Argon2id **một lần mới** với salt mới và tham số hiện hành; cập nhật DB có điều kiện.

**Câu hỏi 6.** Nếu DB record có `scheme=argon2id` nhưng encoded hash là bcrypt, nên làm gì?

**Gợi ý:** Từ chối record mâu thuẫn và xử lý lỗi dữ liệu. Không tự đoán trường nào đúng hoặc thử cả hai đường xác minh.

**Câu hỏi 7.** Nếu attacker sửa hash thành một bcrypt hash hợp lệ của mật khẩu do họ biết, validation có phát hiện được không?

**Gợi ý:** Parser có thể chấp nhận vì format hợp lệ. Ngăn sửa đổi verifier trái phép cần bảo vệ DB write privilege, transaction, audit/integrity và phản ứng sự cố; validation không bảo đảm dữ liệu có nguồn gốc hợp pháp.

## 17. Câu hỏi tự kiểm tra

**1. Parse thành công có nghĩa mật khẩu đã đúng?**  
Không. Parse chỉ đọc cấu trúc; validate kiểm tra chính sách, còn verify mới dùng KDF để kiểm tra ứng viên.

**2. Vì sao phải giới hạn độ dài record trước khi parse?**  
Để ngăn cấp phát lớn, thời gian xử lý bất thường và parser DoS trên dữ liệu hỏng/không đáng tin.

**3. `v=19` trong PHC Argon2id dùng làm gì?**  
Là giá trị version của thuật toán Argon2 mà thư viện cần hiểu khi verify, không phải số vòng lặp hay phiên bản ứng dụng.

**4. Vì sao phải kiểm tra `m/t/p` trước khi chạy Argon2id?**  
Vì chúng quyết định lượng RAM, công việc và độ song song. Metadata cực lớn có thể gây DoS.

**5. Vì sao không nên đoán thuật toán chỉ từ độ dài một chuỗi hex?**  
Vì nhiều scheme có thể tạo đầu ra cùng độ dài/encoding. Cần metadata/format/version đáng tin và quy tắc legacy rõ ràng.

**6. `pepper_id` nên chứa gì?**  
Chỉ ID phiên bản/khóa đã được phê duyệt, không phải pepper. Khóa ở kho bí mật ngoài DB; không cho ID tùy ý điều khiển truy xuất secret.

**7. Tại sao cần `compare_digest` khi tự dùng PBKDF2 verifier?**  
Để so sánh derived key theo cách giảm rò rỉ qua thời gian so sánh; toàn bộ luồng đăng nhập vẫn cần bảo vệ enumeration và lạm dụng.

**8. Record có đúng Argon2id nhưng tham số thấp hơn chính sách mới có luôn là record hỏng?**  
Không. Nếu là legacy được chấp nhận, có thể verify rồi rehash thành cấu hình hiện hành.

**9. Nếu thư viện KDF ném lỗi thiếu RAM, có nên thử verify không dùng salt hoặc pepper không?**  
Không. Phải fail closed, xử lý sự cố và bảo vệ người dùng; không được hạ cấp bảo mật để “đăng nhập tạm”.

**10. Vì sao parser vẫn cần được fuzz dù chỉ có dữ liệu từ DB?**  
Vì DB có thể lỗi, bị sửa, hoặc chứa dữ liệu legacy không dự kiến; parser là ranh giới tin cậy và có thể bị khai thác để gây tải hoặc kích hoạt đường verify sai.

## Ghi nhớ cốt lõi

**Parse và validate record là lớp bảo vệ bắt buộc trước khi thực thi password KDF.** Một password verifier đúng phải có scheme/version, salt, tham số work factor và kết quả dẫn xuất được mã hóa đúng; tùy thiết kế còn có metadata về pepper. Hãy **giới hạn kích thước, cho phép chỉ các format đã phê duyệt, kiểm tra resource bounds và tính nhất quán** trước khi dùng thư viện verify. Sau khi xác minh mật khẩu đúng, chỉ nâng cấp hash bằng cách tạo bộ xác minh mới từ mật khẩu vừa xác minh với salt và chi phí hiện hành. Đừng dùng fallback hash nhanh, đừng tin metadata hỏng và đừng coi parser như cơ chế thay thế quản lý quyền truy cập DB, rate limit, MFA hay bảo vệ phiên.

## Tài liệu tham khảo

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — tham số, version, biến thể Argon2 và định dạng encoded string.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — cách lưu password hash, salt, work factor, Argon2id, bcrypt, scrypt, PBKDF2, nâng cấp và pepper.
- [RFC 8018 — PKCS #5 Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2 và metadata cần thiết.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/en/stable/) — API PasswordHasher, encoded hash, verify và rehash.
- [Python bcrypt package](https://pypi.org/project/bcrypt/) — API bcrypt, prefix/cost và hành vi giới hạn đầu vào theo phiên bản.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — PBKDF2-HMAC và các hàm hash chung.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — rate limit, chống enumeration và bảo vệ các đường đăng nhập.
