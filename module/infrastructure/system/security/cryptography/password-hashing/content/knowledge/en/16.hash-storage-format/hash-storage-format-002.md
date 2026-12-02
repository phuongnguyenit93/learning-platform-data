# Algorithm identifier

Một cơ sở dữ liệu có thể chứa hàng triệu password hash được tạo ở những thời điểm khác nhau. Một số tài khoản còn dùng bcrypt, tài khoản mới dùng Argon2id, hoặc hệ thống từng sử dụng PBKDF2-HMAC-SHA-256. Khi người dùng đăng nhập, **hệ thống biết phải dùng thuật toán nào để kiểm tra mật khẩu** bằng cách nào? Câu trả lời là **algorithm identifier**: dấu hiệu nhận diện thuật toán gắn với bản ghi xác minh mật khẩu (*password verifier*).

**Algorithm identifier** không phải là mật khẩu, salt, hash hay khóa bí mật. Nó là **metadata** cho biết cách hiểu và xử lý những thành phần còn lại của verifier. Nếu không lưu hoặc diễn giải thông tin này đúng cách, ứng dụng có thể không kiểm tra được hash cũ, không thể nâng cấp an toàn hoặc chấp nhận nhầm một thuật toán yếu ngoài chính sách.

Bài học thuộc chương **Định dạng lưu trữ** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Phạm vi module là lưu và xác minh mật khẩu chống dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Trong bài này, trọng tâm là **tên/định danh thuật toán trong bản ghi**, cách phân tích nó, những ràng buộc bảo mật và quy trình di chuyển giữa các thuật toán.

## 1. Algorithm identifier giải quyết bài toán gì?

Giả sử một người dùng nhập mật khẩu `correct-horse-example`. Để xác minh, máy chủ cần biết phép tính đã dùng khi tạo hash cũ:

```text
password_input + thuật toán + phiên bản + salt + cost
                             │
                             ▼
                     tính lại kết quả
                             │
                  so sánh với hash đã lưu
```

Nếu chỉ còn một chuỗi byte `hash_value` mà không có thuật toán, phiên bản và tham số đi kèm, hệ thống khó biết phải gọi API nào và dùng dữ liệu ra sao. Ví dụ, PBKDF2-HMAC-SHA-256 với 500.000 vòng, bcrypt cost 12 và Argon2id với `m,t,p` không thể được xác minh bằng cùng một phép băm mặc định.

**Algorithm identifier** là một phần của hợp đồng lưu trữ: nó cho phép ứng dụng định tuyến bản ghi đến **bộ kiểm tra phù hợp đã được phê duyệt**. Đối với hệ thống lâu năm, đây cũng là điều kiện để tồn tại song song nhiều thế hệ password verifier trong giai đoạn chuyển đổi.

### Metadata cần đi kèm algorithm identifier

| Trường | Ví dụ minh họa | Ý nghĩa |
| --- | --- | --- |
| **Algorithm identifier** | `argon2id`, `bcrypt`, `scrypt`, `pbkdf2-hmac-sha256` | Chọn họ thuật toán và cơ chế xác minh |
| **Algorithm/format version** | `v=19` ở Argon2id; `2b` ở bcrypt | Chỉ cách diễn giải hoặc biến thể tương thích |
| **Cost parameters** | `m=65536,t=3,p=1`; bcrypt `12`; PBKDF2 `iterations` | Cung cấp mức công việc đã dùng để tạo hash |
| **Salt** | Giá trị ngẫu nhiên riêng cho bản ghi | Giúp các verifier độc lập và hạn chế bảng hash tính sẵn |
| **Hash / derived output** | Byte kết quả được mã hóa để lưu | Dùng làm giá trị kiểm tra mật khẩu |
| **Format/schema version** (nếu dùng schema riêng) | `format_version=1` | Chỉ cách đọc cấu trúc dữ liệu do ứng dụng định nghĩa |

**Không đánh đồng các khái niệm:** tên thuật toán, phiên bản thuật toán, phiên bản định dạng và tham số chi phí là những thông tin khác nhau. Tăng `t` của Argon2id không đồng nghĩa thay thuật toán; đổi từ `argon2i` sang `argon2id` thì có thể là thay thuật toán/biến thể; đổi cách đóng gói từ JSON v1 sang JSON v2 là thay **schema**, chưa chắc thay hàm mật mã.

## 2. Định danh thuật toán thường nằm ở đâu?

Có hai kiểu lưu trữ phổ biến:

1. **Chuỗi verifier tự mô tả:** một cột chứa định dạng do thư viện tạo, bên trong có algorithm identifier, tham số, salt và hash.
2. **Các trường có cấu trúc:** một trường `algorithm` hoặc `algorithm_id` nằm cạnh các trường `version`, `parameters`, `salt` và `hash` trong cùng bản ghi.

```mermaid
flowchart TB
    A[Password verifier trong DB] --> B{Định dạng lưu trữ?}
    B -->|Chuỗi tự mô tả| C[Đọc prefix / identifier theo định dạng thư viện]
    B -->|Bản ghi có cấu trúc| D[Đọc algorithm_id và schema_version]
    C --> E[Kiểm tra allowlist và tham số]
    D --> E
    E --> F[Bộ xác minh tương ứng]
    F --> G[Đúng/sai, sau đó xét rehash]
```

Thông thường, **dùng nguyên chuỗi verifier do thư viện password hashing trả về** giúp giảm số lỗi ghép sai salt, cost và thuật toán. Nếu hệ thống phải lưu thành nhiều cột, phải cập nhật cả bộ trong cùng một giao dịch và có quy tắc mã hóa dữ liệu rõ ràng.

### Không cần giữ algorithm identifier bí mật

Algorithm identifier, salt và cost thường **không phải bí mật**. Thiết kế an toàn phải giả định kẻ tấn công lấy được cả ba cùng password hash và vẫn phải chịu chi phí thử đoán tương ứng. Nhưng **toàn bộ verifier vẫn là dữ liệu nhạy cảm**: không tự động đưa nó ra API, log, báo cáo hoặc analytics chỉ vì metadata là công khai.

## 3. Đọc định danh trong chuỗi PHC của Argon2id

Một định dạng thường gặp cho Argon2id là chuỗi PHC (*Password Hashing Competition string format*):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
  │        │    │                 │                │
  │        │    │                 │                └─ Hash đã mã hóa để lưu
  │        │    │                 └─ Salt đã mã hóa để lưu
  │        │    └─ Tham số memory/time/parallelism
  │        └─ Phiên bản thuật toán Argon2
  └─ Algorithm identifier
```

Các phần `<...>` chỉ là **chỗ giữ chỗ trong tài liệu**, không phải verifier hợp lệ. Thư viện thực tế tạo salt và biểu diễn hash theo đúng định dạng mà nó hỗ trợ.

Ở ví dụ này:

- `argon2id` là **algorithm identifier**, chỉ biến thể Argon2id.
- `v=19` là **phiên bản Argon2**, không phải cost và không phải phiên bản của ứng dụng.
- `m=65536` thông thường biểu thị bộ nhớ 65.536 KiB, tức khoảng **64 MiB**.
- `t=3` và `p=1` là những tham số công việc của Argon2id.
- Hai phần cuối là salt và kết quả hash đã được mã hóa để lưu; chúng **không phải mật khẩu có thể giải mã**.

**Quan trọng:** `argon2id`, `argon2i` và `argon2d` không phải những chuỗi tên tùy ý có thể thay qua lại. Chúng biểu thị các biến thể khác nhau. Nếu hệ thống chỉ phê duyệt Argon2id cho lưu mật khẩu, không được tự động chấp nhận Argon2i hoặc Argon2d chỉ vì tiền tố giống nhau.

Không nên tự sửa tiền tố `$argon2i$` thành `$argon2id$` rồi hy vọng thư viện sẽ xác minh hash cũ. Thay đổi định danh không tính lại được hash. Khi cần chuyển đổi, phải **verify bằng thuật toán cũ được phép**, rồi **tạo verifier mới bằng thuật toán hiện hành** từ mật khẩu đã xác minh đúng.

## 4. Đọc định danh trong định dạng bcrypt

Verifier bcrypt thường sử dụng một biến thể *modular crypt format*. Ví dụ hình dạng:

```text
$2b$12$<22-ký-tự-salt><31-ký-tự-hash>
 │  │   └─────────────────────────────────
 │  └─ cost = 12
 └─ Tiền tố biến thể bcrypt: 2b
```

Chuỗi bcrypt thật thường dài **60 ký tự ASCII** với bố cục được xác định bởi thư viện. Phần `<...>` ở đây không phải chuỗi thật và không thể đưa trực tiếp vào hàm verify.

Đừng nhầm:

- `2b` là **dấu hiệu biến thể/định dạng bcrypt**; nó không có nghĩa “băm hai lần”.
- `12` là **cost factor**, lượng công việc cốt lõi tăng gần theo `2^cost`.
- Salt và hash nằm trong phần còn lại theo cách mã hóa riêng của bcrypt.

Các tiền tố lịch sử như `$2a$` hoặc `$2y$` cũng có thể xuất hiện trong dữ liệu cũ, nhưng khả năng hỗ trợ và ngữ nghĩa tương thích phụ thuộc thư viện và dữ liệu từng được tạo. **Không dùng phép thay chuỗi** để đổi `2a`, `2y` thành `2b`. Chỉ hỗ trợ các biến thể đã kiểm tra tương thích và có chính sách migration rõ ràng.

Một đặc điểm khác phải tính khi migration là bcrypt thường có giới hạn đầu vào **72 byte mật khẩu** (không phải 72 ký tự Unicode); cách xử lý đầu vào dài khác nhau giữa thư viện/phiên bản. Algorithm identifier riêng lẻ không mô tả toàn bộ chính sách chuyển UTF-8, chuẩn hóa Unicode hay hành vi cắt/không cắt đầu vào: các quy tắc đó cũng cần được quản lý.

## 5. PBKDF2 và scrypt: không giả định một chuỗi chung cho mọi thư viện

Với **PBKDF2** và **scrypt**, cần đặc biệt tránh nhầm giữa *tên KDF* với *định dạng verifier*. Không phải mọi thư viện đều tạo một chuỗi tự mô tả giống PHC Argon2id hoặc bcrypt.

| Họ thuật toán | Identifier gợi ý | Tham số phải giữ | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **PBKDF2-HMAC-SHA-256** | `pbkdf2-hmac-sha256` hoặc `algorithm=pbkdf2` cùng `prf=hmac-sha256` | Iterations, salt, output length, hash, format | PRF và quy tắc mã hóa đầu vào có được xác định đầy đủ không? |
| **PBKDF2-HMAC-SHA-512** | `pbkdf2-hmac-sha512` hoặc một cặp algorithm/PRF tương đương | Iterations, salt, output length, hash, format | Không nhầm với biến thể HMAC-SHA-256 |
| **scrypt** | `scrypt` | `N`, `r`, `p`, salt, output length, hash, format | Thư viện có tạo verifier tự mô tả hay chỉ trả byte khóa? |
| **Argon2id** | `argon2id` trong PHC | `v`, `m`, `t`, `p`, salt và hash | Thư viện có hiểu và kiểm tra phiên bản không? |
| **bcrypt** | Ví dụ `2b` trong modular crypt | Biến thể, cost, salt và hash | Thư viện có hỗ trợ đúng các biến thể lịch sử không? |

**PBKDF2-HMAC-SHA-256 và PBKDF2-HMAC-SHA-512 không phải hai cách viết của cùng một phép tính.** Nếu một bản ghi chỉ ghi `pbkdf2` mà không xác định PRF, hệ thống có thể không đủ metadata để xác minh đúng sau khi thay cấu hình mặc định của thư viện.

Tương tự, API `hashlib.scrypt` của Python chỉ trả về **byte khóa dẫn xuất**, không tự đóng gói tất cả metadata thành một password verifier tiêu chuẩn chung. Nếu chọn API cấp thấp đó, ứng dụng phải thiết kế và kiểm thử định dạng lưu trữ riêng hoặc ưu tiên thư viện cấp cao hỗ trợ verifier.

### Ví dụ một schema có cấu trúc

```json
{
  "format_version": 1,
  "algorithm": "pbkdf2-hmac-sha256",
  "iterations": 400000,
  "dklen": 32,
  "salt": "<encoded-salt>",
  "hash": "<encoded-hash>"
}
```

Đây là **mô hình JSON minh họa**, không phải một chuẩn PBKDF2 chung và không phải một verifier thực. `400000` là số ví dụ, **không phải khuyến nghị production**. Cần định nghĩa byte encoding, cách biểu diễn salt/hash (ví dụ Base64 với các quy tắc cố định), giới hạn kích thước, kiểu dữ liệu và cách xác thực schema trước khi triển khai.

Trong một schema tách `algorithm` và `prf`, ví dụ sau thể hiện cùng ý tưởng:

```json
{
  "format_version": 1,
  "algorithm": "pbkdf2",
  "prf": "hmac-sha256",
  "iterations": 400000,
  "dklen": 32,
  "salt": "<encoded-salt>",
  "hash": "<encoded-hash>"
}
```

Cả hai kiểu đều có thể diễn giải được nếu **hợp đồng định dạng** rõ ràng, nhất quán. Ngược lại, chỉ lưu `algorithm=pbkdf2` rồi ngầm dùng “PRF mặc định hôm nay” khiến việc nâng cấp thư viện hoặc chuyển hệ thống trở nên nguy hiểm.

## 6. Identifier khác phiên bản, cost, salt và mật khẩu như thế nào?

Để tránh sai lầm trong kiểm tra và migration, hãy phân biệt bốn loại phiên bản/tham số:

| Loại thông tin | Ví dụ | Có thể thay riêng trong bản ghi cũ? |
| --- | --- | --- |
| **Algorithm identifier** | `argon2id` thay `bcrypt` | **Không**: phải tạo hash mới bằng thuật toán mới |
| **Algorithm version / variant** | `v=19` của Argon2, `2b` của bcrypt | **Không**: thay metadata có thể khiến giá trị cũ không hợp lệ |
| **Work factor / cost** | Argon2id `m,t,p`, bcrypt `cost`, PBKDF2 `iterations` | **Không**: phải rehash từ mật khẩu hợp lệ |
| **Format/schema version** | `format_version=1` sang `2` | Chỉ được chuyển đổi theo quy tắc biểu diễn có kiểm chứng; không được làm đổi ý nghĩa hash |
| **Salt / hash bytes** | Salt ngẫu nhiên và kết quả | Không thể thay salt một mình; phải tính lại hash tương ứng |

Một verifier không phải tập hợp các trường có thể chỉnh sửa tùy ý. Nó mô tả **một phép tính lịch sử cụ thể**. Những tham số này cần được khôi phục chính xác mỗi khi xác minh mật khẩu.

Ví dụ không hợp lệ:

```text
Trước khi nâng cấp:
$argon2id$v=19$m=32768,t=2,p=1$<salt-old>$<hash-old>

Sai: chỉ sửa metadata thành m=65536,t=3,p=1
$argon2id$v=19$m=65536,t=3,p=1$<salt-old>$<hash-old>
```

Việc thay metadata mà không tính lại hash có thể làm người dùng nhập đúng mật khẩu vẫn không đăng nhập được. Cách đúng là **verify với thông tin cũ**, sau đó tạo verifier mới bằng mật khẩu vừa được xác minh.

## 7. Algorithm identifier là dữ liệu cần xác thực trước khi sử dụng

Dù algorithm identifier không bí mật, bộ phân tích phải coi chuỗi verifier lưu trong DB hoặc nhận từ nguồn bên ngoài là **dữ liệu không mặc nhiên đáng tin**. Một kẻ tấn công đã sửa được bản ghi, một lỗi đồng bộ hoặc một import thiếu kiểm soát có thể tạo giá trị bất thường.

Thiết kế an toàn cần hai lớp:

1. **Cho phép đúng những thuật toán/biến thể đã được phê duyệt** (*allowlist*), không tự động nhận mọi identifier mà một thư viện có thể hỗ trợ.
2. **Kiểm tra giới hạn tài nguyên và định dạng trước khi thực thi** KDF, đặc biệt với tham số có thể yêu cầu rất nhiều CPU/RAM.

Ví dụ bảng chính sách:

| Trường hợp | Hành vi an toàn |
| --- | --- |
| Identifier hợp lệ, thuật toán hiện hành | Verify bằng API đúng và xét rehash khi cần |
| Identifier hợp lệ nhưng thuật toán **legacy còn được cho phép đọc** | Verify để hỗ trợ migration, sau đó rehash theo policy mới |
| Identifier không biết hoặc bị lỗi cấu trúc | Từ chối an toàn, không tự đoán thuật toán |
| Identifier trỏ đến SHA-256 một vòng không nằm trong policy | Không chấp nhận như verifier mới; chỉ xử lý qua quy trình migration legacy có kiểm soát nếu thực sự có |
| Cost/`m,t,p`/iterations vượt giới hạn | Không chạy phép hash có khả năng làm cạn tài nguyên; xử lý lỗi/khôi phục theo policy |
| Client yêu cầu “hãy xác thực bằng `algorithm=none`” | Không tin thuật toán do client chọn; quyết định từ bản ghi máy chủ và allowlist |

**Lỗi algorithm confusion/downgrade:** nếu ứng dụng tự động chọn “thuật toán” từ một tham số của client, chấp nhận tên `none`, hoặc mặc định chuyển về một hash nhanh khi parser thất bại, có thể tạo đường bỏ qua hoặc hạ tiêu chuẩn xác thực. Đây là **lỗi ứng dụng**, không phải đặc tính bắt buộc của PHC hay bcrypt.

Không suy diễn rằng chỉ đổi identifier của một verifier đúng chuẩn là đủ để vượt qua xác thực. Thông thường **hash sẽ không khớp** nếu chỉ sửa tên thuật toán. Rủi ro thực sự nằm ở parser sai, fallback không an toàn, chọn API nhầm, hoặc quyền ghi verifier quá rộng. Nếu kẻ tấn công đã có quyền tùy ý ghi toàn bộ verifier cho một tài khoản, đó là sự cố nghiêm trọng ngay cả khi algorithm identifier được kiểm tra đúng.

### Nguyên tắc fail closed

```text
Verifier không rõ loại / bị lỗi / vượt giới hạn
    -> Không xác minh mật khẩu
    -> Không chuyển sang hash nhanh mặc định
    -> Không tự ghi lại verifier từ dữ liệu chưa kiểm tra
    -> Ghi sự kiện kỹ thuật đã khử dữ liệu nhạy cảm
    -> Xử lý theo quy trình phục hồi/điều tra
```

Không ghi nguyên verifier, mật khẩu đầu vào hoặc byte khóa dẫn xuất vào log. Có thể ghi mã lỗi, phiên bản phần mềm hoặc loại lỗi đã chuẩn hóa nếu chính sách giám sát cho phép.

## 8. Luồng verify khi có nhiều thuật toán trong DB

Một hệ thống chuyển từ bcrypt sang Argon2id có thể tạm thời chứa hai loại verifier. **Định danh được đọc từ bản ghi phía máy chủ**, sau đó đối chiếu danh sách thuật toán được hỗ trợ:

```mermaid
flowchart TD
    A[Người dùng nhập mật khẩu] --> B[Đọc verifier theo tài khoản ở DB]
    B --> C[Phân tích định danh và kiểm tra giới hạn]
    C --> D{Thuật toán có trong allowlist?}
    D -->|Không| E[Từ chối an toàn và ghi nhận lỗi kỹ thuật]
    D -->|Có| F{Loại verifier}
    F -->|Argon2id| G[Verify bằng thư viện Argon2id]
    F -->|bcrypt legacy| H[Verify bằng thư viện bcrypt]
    G --> I{Khớp?}
    H --> I
    I -->|Không| J[Đăng nhập thất bại với lỗi chung]
    I -->|Có| K{Cần rehash?}
    K -->|Có| L[Hash mới bằng Argon2id hiện hành và salt mới]
    L --> M[Cập nhật có điều kiện]
    K -->|Không| N[Tiếp tục MFA và thiết lập phiên]
    M --> N
```

Thao tác parser, lựa chọn thuật toán và verify phải chạy trong **server** hoặc thành phần xác thực tin cậy. Client không được cung cấp tên thuật toán để buộc server chọn một nhánh tùy ý. Đối với tài khoản không tồn tại hoặc verifier lỗi, ứng dụng cần xử lý thông báo và thời gian phản hồi để hạn chế lộ thông tin trạng thái tài khoản.

### Chính sách tạo mới và chính sách đọc legacy là hai việc khác nhau

Không nhất thiết mọi thuật toán có thể **verify** đều được phép **hash mới**. Một chính sách chuyển đổi hợp lý:

| Nhánh xử lý | Thuật toán được dùng |
| --- | --- |
| **Create**: đăng ký và đổi mật khẩu | Chỉ Argon2id với cấu hình hiện hành |
| **Verify**: tài khoản Argon2id | Argon2id có phiên bản/cost được hỗ trợ |
| **Verify legacy**: tài khoản bcrypt cũ | Bcrypt chỉ với biến thể và cost legacy được cho phép |
| **Rehash**: mật khẩu đã xác minh đúng | Tạo verifier Argon2id mới, salt ngẫu nhiên mới |
| **Unknown identifier** | Từ chối hoặc chuyển qua phục hồi hợp lệ, không fallback |

Nói cách khác, việc để **bcrypt trong allowlist đọc legacy** không có nghĩa hệ thống mới được tạo thêm mật khẩu bcrypt. Đây là một bước quan trọng để chấm dứt nợ kỹ thuật thay vì duy trì thuật toán cũ vô thời hạn.

## 9. Ví dụ Python: nhận diện verifier và chuyển bcrypt sang Argon2id

Ví dụ sau dùng `argon2-cffi` và package `bcrypt` để minh họa định tuyến theo **identifier được lưu trong DB**. Bộ kiểm tra chặn verifier quá dài, chỉ chấp nhận một số định dạng đã biết và giới hạn cost trước khi chuyển đến API mật mã. Những ngưỡng được dùng là **giới hạn minh họa dành cho hệ thống thử nghiệm**, không phải khuyến nghị production hoặc cách thay thế kiểm tra đầy đủ của thư viện.

```python
import re
import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

# Policy tạo hash MỚI. Đo và điều chỉnh trên hạ tầng thực tế.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, khoảng 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

# Dùng fullmatch để không chấp nhận tiền tố hợp lệ kèm đuôi rác.
ARGON2ID = re.compile(
    r"\$argon2id\$v=19\$m=(\d+),t=(\d+),p=(\d+)"
    r"\$[A-Za-z0-9+/]+\$[A-Za-z0-9+/]+"
)
BCRYPT_2B = re.compile(r"\$2b\$(\d{2})\$[./A-Za-z0-9]{53}")


def classify_stored_verifier(value: str) -> str | None:
    if not isinstance(value, str) or len(value) > 512:
        return None

    a = ARGON2ID.fullmatch(value)
    if a:
        m, t, p = map(int, a.groups())
        # Chỉ minh họa giới hạn tài nguyên. Policy thật phải kiểm
        # tra cả dữ liệu legacy đã lưu và năng lực server.
        if 16384 <= m <= 262144 and 1 <= t <= 10 and 1 <= p <= 4:
            return "argon2id"
        return None

    b = BCRYPT_2B.fullmatch(value)
    if b:
        cost = int(b.group(1))
        if 10 <= cost <= 16:
            return "bcrypt_2b_legacy"
    return None


def verify_and_maybe_rehash(
    password: str, saved_verifier: str
) -> tuple[bool, str | None]:
    kind = classify_stored_verifier(saved_verifier)
    if kind is None:
        return False, None  # Không fallback sang SHA-256/none.

    if kind == "argon2id":
        try:
            hasher.verify(saved_verifier, password)
        except (InvalidHashError, VerificationError):
            return False, None
        needs_rehash = hasher.check_needs_rehash(saved_verifier)
    else:
        password_bytes = password.encode("utf-8")
        # Policy minh họa: từ chối đầu vào vượt giới hạn truyền thống
        # thay vì tự cắt im lặng. Migration dữ liệu lịch sử cần đánh giá riêng.
        if len(password_bytes) > 72:
            return False, None
        try:
            matched = bcrypt.checkpw(
                password_bytes, saved_verifier.encode("ascii")
            )
        except ValueError:
            return False, None
        if not matched:
            return False, None
        needs_rehash = True  # Không tạo bcrypt mới.

    fresh = hasher.hash(password) if needs_rehash else None
    return True, fresh


# Bản ghi lấy từ DB, KHÔNG đọc identifier từ client:
# old = database.get_password_verifier(user_id)
# ok, fresh = verify_and_maybe_rehash(password_input, old)
# if ok and fresh is not None:
#     database.update_if_unchanged(user_id, old=old, new=fresh)
# if ok:
#     continue_mfa_and_establish_session()
```

**Giới hạn và lưu ý khi vận dụng:**

- Regex chỉ là **lớp lọc sơ bộ** phục vụ định tuyến, không thay thế parser chuẩn và API verify. Thư viện có thể hỗ trợ những định dạng hợp lệ khác; trong ví dụ, các định dạng đó bị từ chối theo allowlist chủ ý.
- Các giới hạn `m,t,p` và bcrypt `cost` chỉ minh họa cách chặn yêu cầu tốn tài nguyên hoặc phiên bản không được phê duyệt. Hệ thống có dữ liệu legacy ngoài khoảng này phải có quy trình xử lý tương thích/đặt lại, **không được âm thầm khóa người dùng do thay policy**.
- Thư viện/phiên bản bcrypt có thể khác nhau về xử lý đầu vào trên 72 byte. Đặc biệt khi di chuyển từ các triển khai từng cắt âm thầm, phải đánh giá quy tắc xác minh cũ và thiết kế chuyển đổi đúng, không sửa dữ liệu lịch sử bằng một quy tắc mới tùy tiện.
- Không dùng ví dụ này như hệ thống đăng nhập production hoàn chỉnh: còn cần xử lý tên tài khoản không tồn tại, chống quan sát thời gian, giới hạn request, log an toàn, cấu hình cost dựa trên benchmark, MFA và quản lý phiên.
- Cập nhật hash mới bằng phép **so sánh và thay thế có điều kiện** (*compare-and-swap*) giúp không ghi đè mật khẩu vừa thay ở request song song. Nên triển khai khả năng verify Argon2id trên mọi node trước khi tạo verifier mới.

Nếu dùng thư viện password hashing cấp cao có khả năng nhận diện và verify đa thuật toán an toàn, hãy ưu tiên các API được duy trì đó. **Đừng tự viết parser mật mã hoặc regex phức tạp trong production chỉ vì một bản ghi có nhiều tên thuật toán.**

## 10. Các lỗi bảo mật liên quan đến identifier

| Lỗi | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Không lưu algorithm identifier mà phụ thuộc cấu hình hiện tại | Hash cũ không xác minh được sau khi đổi thuật toán | Lưu metadata theo từng verifier |
| Lấy `algorithm` từ request của client để quyết định verify | Dễ tạo nhánh thuật toán ngoài chính sách hoặc algorithm confusion | Quyết định từ verifier của server và allowlist |
| Parser thất bại thì thử SHA-256 hoặc một thuật toán nhanh | Tạo đường downgrade hoặc logic không mong muốn | **Fail closed**, không fallback yếu |
| Chấp nhận `argon2i` như thể đó là `argon2id` | Chọn sai biến thể, đọc sai chính sách | Phân biệt đầy đủ tên thuật toán/biến thể |
| Chấp nhận mọi chuỗi bắt đầu bằng `$argon2id$` | Có thể bỏ qua cấu trúc/trường rác hoặc cost không hợp lệ | Parse toàn bộ, kiểm tra version, tham số và giới hạn |
| Chỉ lưu `pbkdf2` mà không lưu PRF | Không biết HMAC-SHA-256 hay HMAC-SHA-512 | Có identifier đầy đủ hoặc trường `prf` rõ ràng |
| Không giới hạn `iterations` hoặc `m,t,p` từ verifier | Có thể gây CPU/RAM exhaustion | Validate tham số trước khi gọi KDF |
| Đổi prefix bcrypt `$2a$` sang `$2b$` bằng thay chuỗi | Rủi ro sai tương thích hoặc không xác minh được | Verify bằng implementation/variant cũ được kiểm thử, sau đó rehash |
| Đổi `algorithm_id` trong DB mà giữ nguyên salt/hash | Verifier không còn mô tả phép tính đã tạo hash | Tính hash mới từ mật khẩu đã xác minh |
| Trả toàn bộ verifier vì “identifier không bí mật” | Lộ dữ liệu có thể dùng để dò đoán offline | Chỉ cho hệ thống xác thực đọc verifier, bảo vệ backup/log |
| Tạo hash mới bằng thuật toán legacy trong giai đoạn chuyển đổi | Kéo dài nợ kỹ thuật và làm chậm migration | Tách allowlist verify cũ khỏi policy create mới |

### Lưu ý về quyền truy cập

Algorithm identifier không phải khóa bí mật, nhưng **khả năng sửa verifier** phải được kiểm soát nghiêm ngặt. Nếu một nhân sự hoặc dịch vụ có thể ghi trực tiếp `algorithm`, salt và hash, họ có thể làm hỏng xác thực hoặc thay toàn bộ verifier bằng một hash của mật khẩu do họ biết. Cần áp dụng phân quyền DB, truy vết thay đổi credential, bảo vệ backup và luồng đổi/đặt lại mật khẩu.

## 11. Di chuyển thuật toán và triển khai nhiều phiên bản

Giả sử một hệ thống đang lưu:

```text
Tài khoản A: $2b$12$...          (bcrypt legacy)
Tài khoản B: $argon2id$v=19$...  (Argon2id hiện hành)
Tài khoản C: bản ghi PBKDF2 với PRF/iterations rõ ràng
```

Đó là cách mô tả **ba loại bản ghi**, không phải ba chuỗi verifier đầy đủ. Khi tổ chức quyết định chỉ tạo Argon2id:

1. **Thống kê các identifier hiện có** mà hệ thống đang hỗ trợ và xác định các biến thể legacy thật sự cần được xác minh.
2. **Đảm bảo mọi node có khả năng verify định dạng mới** trước khi bật chính sách tạo hash mới; tránh trường hợp một node tạo hash mà node khác không đọc được.
3. **Chỉ tạo verifier mới bằng Argon2id** theo policy hiện hành, với salt ngẫu nhiên và tham số benchmark phù hợp.
4. **Với bản ghi legacy**, verify theo thuật toán/cost cũ đã được cho phép; nếu mật khẩu đúng, tạo verifier Argon2id và cập nhật nguyên bản ghi an toàn.
5. **Theo dõi tỷ lệ còn legacy**, xử lý các tài khoản không đăng nhập lâu bằng chính sách phục hồi/đặt lại phù hợp trước khi ngừng hỗ trợ.
6. **Giữ log thay đổi ở mức metadata an toàn**, không ghi mật khẩu hoặc nguyên verifier vào hệ thống giám sát.

```mermaid
flowchart LR
    A[Verifier legacy có algorithm id cũ] --> B[Verify bằng thuật toán cũ được cho phép]
    B --> C{Đúng mật khẩu?}
    C -->|Không| D[Từ chối]
    C -->|Có| E[Tạo verifier mới bằng Argon2id]
    E --> F[Lưu salt/cost/identifier/hash mới cùng lúc]
    F --> G[Không tạo thêm verifier legacy]
```

Việc **rehash** khác với “sửa nhãn thuật toán” ở database: đó là phép tính mật mã mới từ mật khẩu đã được xác minh. Nếu không có mật khẩu gốc hoặc không thể verify hash cũ một cách an toàn, cần quy trình khôi phục có xác thực phù hợp.

## 12. Bài tập tình huống

**Tình huống A — Chỉ lưu `hash` và `salt`.** Một hệ thống đổi từ PBKDF2-HMAC-SHA-256 sang Argon2id, nhưng không ghi tên thuật toán trong bản ghi cũ. **Đánh giá:** không thể tự động biết chắc cách kiểm tra từng bản ghi nếu thiếu hợp đồng dữ liệu hoặc nguồn metadata đáng tin. Cần xác định nguồn gốc trước khi migration; không tự thử mọi thuật toán một cách tùy tiện.

**Tình huống B — Client gửi `algorithm=sha256` cùng mật khẩu.** Đội phát triển muốn cho API sử dụng tên thuật toán theo request để tăng tính linh hoạt. **Đánh giá:** không phù hợp. Client chỉ cung cấp dữ liệu xác thực; máy chủ lấy verifier theo tài khoản và lựa chọn thuật toán từ allowlist phía server.

**Tình huống C — PBKDF2 ghi `algorithm=pbkdf2` nhưng bỏ `prf`.** Sau khi nâng thư viện, default PRF thay đổi. **Đánh giá:** hash cũ có thể không còn xác minh được. Cần lưu PRF cụ thể hoặc identifier mã hóa cả PRF, cùng iterations, salt và độ dài.

**Tình huống D — Thay `$2b$12$` bằng `$argon2id$...` trong DB.** Người quản trị kỳ vọng đây là migration từ bcrypt sang Argon2id. **Đánh giá:** không hợp lệ; hai thuật toán khác nhau. Phải verify bcrypt cũ trước rồi tạo Argon2id mới từ mật khẩu đúng.

**Tình huống E — Bản ghi giả chứa `m=1000000000`.** Nếu server chạy Argon2id ngay theo tham số chưa kiểm tra, tài nguyên có thể bị cạn kiệt. **Đánh giá:** identifier hợp lệ chưa đủ; phải kiểm tra giới hạn cost, phiên bản, kiểu dữ liệu và kích thước bản ghi trước khi gọi thư viện.

**Tình huống F — Một vài node chưa biết Argon2id.** Hệ thống bật tạo hash Argon2id nhưng một node chỉ hỗ trợ bcrypt. **Đánh giá:** người dùng có thể đăng nhập thành công ở node mới rồi bị từ chối ở node cũ. Cần rollout khả năng đọc/verify trước, sau đó mới bật ghi định dạng mới.

**Tình huống G — Hash Argon2i cũ còn trong DB.** Hệ thống hiện hành chỉ muốn Argon2id. **Đánh giá:** không thay identifier Argon2i thành Argon2id. Nếu có quy trình legacy được phê duyệt, verify bằng Argon2i rồi rehash bằng Argon2id; nếu không thể duy trì xác minh cũ, phải xử lý qua luồng đặt lại mật khẩu có kiểm soát.

## 13. Bảng kiểm trước khi triển khai

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Có xác định thuật toán cho từng verifier không? | Identifier rõ ràng trong chuỗi chuẩn hoặc trường có cấu trúc |
| Có phân biệt algorithm, PRF, variant, version và cost không? | Không nhập nhằng `argon2id` với `v=19` hay `pbkdf2` với `hmac-sha256` |
| Identifier có do server quản lý không? | Không tin tên thuật toán do client yêu cầu |
| Có allowlist thuật toán/biến thể theo policy không? | Unknown/unsupported bị từ chối an toàn |
| Parser có yêu cầu khớp toàn bộ định dạng không? | Không chỉ kiểm tra tiền tố, không bỏ qua dữ liệu rác |
| Có giới hạn tham số trước khi chạy KDF không? | Cost, iterations, `m/t/p`, salt/hash length đều được kiểm tra |
| Có lưu salt và thông tin xác minh cũ đầy đủ không? | Có thể verify mỗi đời hash theo metadata của chính nó |
| Có tách quyền **create** khỏi **verify legacy** không? | Không tạo thêm hash cũ chỉ vì còn hỗ trợ verify |
| Có cập nhật nguyên bộ verifier khi rehash không? | Salt, algorithm, version, cost, hash được cập nhật nhất quán |
| Có chiến lược rollout nhiều node không? | Tất cả node biết verify mới trước khi bật ghi mới |
| Có bảo vệ verifier trong DB, backup, log và API không? | Quyền tối thiểu; không để lộ dữ liệu giúp crack offline |
| Có kiểm thử trường hợp định dạng lỗi/unknown/chi phí cực lớn không? | Fail closed, không fallback, không làm cạn tài nguyên |

## 14. Ghi nhớ

- **Algorithm identifier cho biết phải dùng thuật toán nào để xác minh verifier đã lưu.** Đây là metadata quan trọng trong hash storage format, không phải mật khẩu hay bí mật.
- **Argon2id thường mang `argon2id` trong chuỗi PHC; bcrypt dùng tiền tố như `$2b$`.** Các phần đó khác với phiên bản, salt và cost; không chỉnh sửa bằng phép thay chuỗi để “đổi thuật toán”.
- **PBKDF2 và scrypt phải được lưu theo định dạng có hợp đồng rõ ràng.** Với PBKDF2, cần xác định PRF cụ thể; với scrypt, cần giữ `N,r,p`. Không giả định mọi thư viện có cùng verifier format.
- **Chỉ định tuyến tới thuật toán được phê duyệt ở phía server.** Parser phải kiểm tra cấu trúc, version, giới hạn cost và identifier trước khi gọi thư viện; unknown phải fail closed.
- **Có thể verify legacy mà không tạo thêm legacy.** Verify hash cũ bằng thông tin đã lưu, rồi rehash thành định dạng mới từ mật khẩu vừa xác minh đúng.
- **Identifier không bí mật, nhưng toàn bộ verifier phải được kiểm soát truy cập.** Khi hash và salt bị lấy cắp, đối tượng tấn công có thể thử đoán mật khẩu ngoại tuyến; cần Argon2id/bcrypt/scrypt/PBKDF2 cấu hình phù hợp cùng MFA, rate limiting và quản lý tài khoản an toàn.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hash formats, algorithm migration, work factor, salt, pepper và nâng cấp verifier.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id, phiên bản thuật toán và tham số `m,t,p`.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): tham số `N,r,p` của scrypt.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, PRF, iterations và salt.
- [argon2-cffi — API PasswordHasher](https://argon2-cffi.readthedocs.io/): định dạng verifier, `verify` và `check_needs_rehash`.
- [pyca/bcrypt — Python bcrypt](https://github.com/pyca/bcrypt): tiền tố bcrypt, API `hashpw`, `checkpw` và các thay đổi tương thích của thư viện.
