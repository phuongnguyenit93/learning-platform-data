# Lộ trình học từ nguyên lý đến vận hành

## 1. Đích đến của lộ trình

**Password hashing** là kỹ thuật tạo một giá trị kiểm chứng một chiều từ mật khẩu để máy chủ có thể xác minh lần đăng nhập sau mà không cần giữ mật khẩu gốc. Đây là một lớp bảo vệ thiết yếu khi dữ liệu tài khoản bị rò rỉ, đặc biệt trước **tấn công dò đoán ngoại tuyến (offline guessing)**: kẻ tấn công có bản sao cơ sở dữ liệu và được thử rất nhiều mật khẩu trên phần cứng của chính họ.

Trong phạm vi **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, người học sẽ đi từ mô hình đe dọa, phân biệt hashing với mã hóa, lựa chọn giữa Argon2id, bcrypt, scrypt và PBKDF2, đến xây dựng luồng đăng ký/đăng nhập, điều chỉnh chi phí tính toán, nâng cấp hash và vận hành an toàn. Mục đích cuối cùng là **giải thích được quyết định thiết kế, triển khai được luồng tối thiểu và biết cách kiểm chứng nó trong thực tế**.

Sau bài học, bạn cần làm được năm việc:

1. Giải thích vì sao không được lưu mật khẩu rõ, không nên dùng MD5/SHA-256 trực tiếp và vì sao một hàm băm nhanh không giải quyết được bài toán mật khẩu.
2. Phân biệt **salt**, **pepper**, chi phí tính toán, tính chất *memory-hard* và dữ liệu cần lưu kèm bản hash.
3. Chọn thuật toán phù hợp với ràng buộc hệ thống và đo chi phí xác minh trước khi đưa vào sản xuất.
4. Thiết kế luồng đăng ký, xác minh, đổi mật khẩu, nâng cấp hash và khôi phục tài khoản mà không làm lộ bí mật.
5. Giám sát và xử lý các tình huống vận hành: tăng tải đăng nhập, thay đổi cấu hình, dữ liệu hash cũ và nghi ngờ rò rỉ cơ sở dữ liệu.

### Bản đồ các chặng học

```mermaid
flowchart TD
    A["Chặng 1: Hiểu rủi ro và nguyên lý"] --> B["Chặng 2: So sánh thuật toán"]
    B --> C["Chặng 3: Chọn tham số và benchmark"]
    C --> D["Chặng 4: Đăng ký và xác minh"]
    D --> E["Chặng 5: Nâng cấp hash"]
    E --> F["Chặng 6: Bảo vệ luồng đăng nhập"]
    F --> G["Chặng 7: Vận hành và ứng phó"]
```

| Chặng | Câu hỏi phải trả lời được | Sản phẩm thực hành |
| --- | --- | --- |
| 1. Nguyên lý | Điều gì xảy ra nếu bảng người dùng bị sao chép? | Sơ đồ mối đe dọa và lựa chọn dữ liệu được phép lưu |
| 2. Thuật toán | Khi nào chọn Argon2id, bcrypt, scrypt, PBKDF2? | Bảng quyết định có lý do |
| 3. Điều chỉnh | Mỗi lần xác minh tiêu tốn bao nhiêu thời gian và bộ nhớ? | Kết quả đo nhiều mức tải |
| 4. Tích hợp | Đăng ký và đăng nhập kiểm chứng mật khẩu như thế nào? | Luồng hash/verify và kiểm thử hành vi |
| 5. Nâng cấp | Làm sao chuyển hash cũ sang cấu hình mới? | Kịch bản đăng nhập rồi *rehash* an toàn |
| 6. Phòng vệ | Làm sao giảm nguy cơ đoán mật khẩu qua giao diện đăng nhập? | Chính sách giới hạn thử, thông báo lỗi và phiên |
| 7. Vận hành | Phát hiện lỗi cấu hình và phản ứng khi có sự cố ra sao? | Checklist triển khai, theo dõi và ứng phó |

Các chặng có thứ tự phụ thuộc: **hiểu nguy cơ → chọn hàm phù hợp → đo được chi phí → tích hợp đúng → bảo trì và bảo vệ hệ thống**. Bạn có thể dùng một dịch vụ đăng nhập mẫu nhỏ xuyên suốt, thay vì xây bảy ứng dụng khác nhau.

## 2. Chặng 1 — Hiểu nguyên lý từ góc nhìn kẻ tấn công

### 2.1. Hash mật khẩu không giống hash dữ liệu thông thường

Giả sử người dùng đăng ký bằng mật khẩu `P`. Ba phương án lưu trữ dẫn đến ba mô hình rủi ro khác nhau:

| Cách lưu | Có lấy lại `P` từ dữ liệu lưu được không? | Khi cơ sở dữ liệu bị lộ |
| --- | --- | --- |
| Mật khẩu rõ | Có, đọc trực tiếp | Toàn bộ mật khẩu bị lộ ngay |
| Mật khẩu được mã hóa đối xứng | Có, nếu có khóa giải mã | Nếu khóa cũng bị lộ, có thể giải mã hàng loạt |
| Hash mật khẩu bằng KDF chuyên dụng | Không có phép giải mã trực tiếp | Kẻ tấn công phải **đoán từng mật khẩu và kiểm tra**; chi phí mỗi lần đoán được cố ý làm cao |

**Mã hóa (encryption)** được thiết kế để giải mã khi có khóa; **password hashing** được thiết kế để xác minh một bí mật mà không cần khôi phục bí mật đó. Hai kỹ thuật giải quyết hai nhu cầu khác nhau. Mã hóa dữ liệu khi lưu trữ vẫn hữu ích như một lớp phòng vệ chung, nhưng không thay thế cơ chế password hashing.

Hàm băm nhanh như SHA-256 có thể là công cụ phù hợp cho kiểm tra toàn vẹn, nhưng là lựa chọn yếu khi dùng **trực tiếp** cho mật khẩu: GPU/ASIC có thể thử số lượng rất lớn ứng viên. Lặp một số vòng SHA-256 tự thiết kế cũng không thay thế được một cơ chế password hashing đã được phân tích và duy trì bởi cộng đồng mật mã.

### 2.2. Phân biệt tấn công ngoại tuyến và trực tuyến

- **Ngoại tuyến:** kẻ tấn công lấy được chuỗi hash và tự thử ứng viên, không đi qua API đăng nhập. Giới hạn số lần thử hay CAPTCHA ở máy chủ **không** ngăn được kiểu tấn công này. Lựa chọn KDF, salt, chi phí tính toán và độ mạnh mật khẩu mới là các thành phần chính.
- **Trực tuyến:** kẻ tấn công gọi API đăng nhập thật, có thể bị giới hạn theo tài khoản/IP/thiết bị, giám sát, thử thách bổ sung và MFA. KDF đắt tiền giúp tăng giá mỗi lần thử nhưng **không** thay thế được kiểm soát ở tầng ứng dụng.

Một mật khẩu phổ biến hoặc có trong danh sách rò rỉ vẫn có thể bị đoán ra, ngay cả khi dùng Argon2id đúng cách. Hashing làm tăng giá của cuộc tấn công; nó không biến mật khẩu yếu thành mật khẩu mạnh.

### 2.3. Salt, tham số và pepper đóng vai trò gì?

Một mô hình khái niệm:

```text
Khi đăng ký:
  password --(KDF: algorithm, salt ngẫu nhiên, cost)--> encoded_hash
  lưu encoded_hash trong bảng người dùng

Khi đăng nhập:
  lấy salt / algorithm / cost từ encoded_hash
  kiểm chứng password nhập vào bằng thư viện KDF
  thư viện trả về khớp / không khớp
```

**Salt** là chuỗi ngẫu nhiên riêng cho mỗi lần tạo hash, sinh bằng bộ tạo số ngẫu nhiên an toàn mật mã (CSPRNG). Salt **không cần giữ bí mật**; nó ngăn hai người dùng có cùng mật khẩu tạo ra cùng hash và làm giảm hiệu quả tính sẵn các bảng hash dùng chung. Mốc thực hành thông dụng là salt ngẫu nhiên **16 byte (128 bit)** khi thư viện cho cấu hình; ưu tiên để thư viện đáng tin cậy tự sinh và mã hóa salt.

**Cost** là tập tham số quyết định độ khó của một lần thử. Hàm *memory-hard* như Argon2id/scrypt còn buộc mỗi phép thử dùng bộ nhớ đáng kể, khiến việc tăng tốc song song ở phía kẻ tấn công tốn tài nguyên hơn. Chi phí cao cũng tiêu hao tài nguyên máy chủ, nên phải được đo.

**Pepper** là bí mật bổ sung, dùng chung theo chính sách hệ thống và được giữ **ngoài cơ sở dữ liệu** (ví dụ trong kho quản lý bí mật hoặc HSM). Pepper có thể tăng độ khó khi chỉ lộ DB, nhưng làm phức tạp quản lý khóa, khôi phục và luân chuyển. Không nhầm pepper với salt, không đặt pepper ngay cạnh hash trong DB và không tự ghép pepper theo một cách thiếu thiết kế. Cơ chế hash chuẩn với salt/cost đúng vẫn là nền tảng.

Một chuỗi lưu theo kiểu **PHC string** có thể trông như sau (các giá trị được rút gọn để minh họa):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

Thông tin thuật toán, phiên bản, tham số và salt thường đã nằm trong chuỗi; ứng dụng không cần lưu mật khẩu rõ, cũng không cần tự phát minh cấu trúc lưu mới. Nếu dùng một định dạng khác theo thư viện, vẫn phải lưu đủ thông tin để kiểm tra hash cũ và nâng cấp sau này.

**Bài tập chặng 1:** Vẽ hai nhánh tấn công khi kẻ xấu (a) biết mật khẩu một tài khoản và (b) sao chép được bảng `users`. Gắn vào mỗi nhánh những lớp phòng vệ thực sự có tác dụng. Bạn đạt chặng này khi giải thích được vì sao rate limiting không giải quyết vấn đề ngoại tuyến, còn salt không làm mật khẩu yếu trở nên mạnh.

## 3. Chặng 2 — Chọn thuật toán có lý do

Không có một tham số chung dùng được cho mọi máy chủ; trước hết phải hiểu đặc tính của bốn họ thuật toán phổ biến.

| Thuật toán | Đặc điểm | Khi nào phù hợp | Điểm cần chú ý |
| --- | --- | --- | --- |
| **Argon2id** | KDF hiện đại, *memory-hard*; điều chỉnh bộ nhớ, số lượt và mức song song | Thường là lựa chọn ưu tiên cho **hệ thống mới** khi thư viện và hạ tầng hỗ trợ | Đo giới hạn RAM khi có nhiều xác minh đồng thời; dùng đúng biến thể **id** |
| **bcrypt** | KDF lâu đời, chủ yếu điều chỉnh chi phí CPU theo hệ số `2^cost` | Duy trì hệ thống đã dùng bcrypt, hoặc khi ràng buộc thư viện chưa cho phép chuyển đổi ngay | Giới hạn đầu vào lịch sử **72 byte** ở nhiều bản triển khai; cần xử lý rõ hành vi với mật khẩu dài và Unicode |
| **scrypt** | KDF *memory-hard* với các tham số `N`, `r`, `p` | Khi có thư viện tin cậy, chính sách hỗ trợ scrypt hoặc yêu cầu tương thích | Cấu hình khó đọc hơn; cần kiểm tra công thức sử dụng tài nguyên và hành vi triển khai |
| **PBKDF2-HMAC** | KDF đã chuẩn hóa, lặp nhiều vòng tính HMAC, chủ yếu tốn CPU | Môi trường có yêu cầu tương thích hoặc tuân thủ, ví dụ triển khai mật mã theo chính sách FIPS | Không *memory-hard* như Argon2id/scrypt; số vòng phải theo chính sách cập nhật và benchmark thực tế |

**Quy trình lựa chọn:**

1. Kiểm tra ràng buộc về chính sách, thư viện, phiên bản runtime và khả năng vận hành.
2. Với dịch vụ mới không bị ràng buộc tương thích, bắt đầu đánh giá **Argon2id**; nếu không thể dùng, đánh giá scrypt hoặc lựa chọn phù hợp còn lại cùng lý do kỹ thuật.
3. Với dữ liệu bcrypt/PBKDF2 đã tồn tại, giữ khả năng **xác minh hash cũ** trong giai đoạn chuyển đổi. Việc nâng cấp nên đi qua đăng nhập thành công hoặc đặt lại mật khẩu, không thể tính ngược mật khẩu gốc từ hash cũ.
4. Ghi rõ thuật toán, thư viện, định dạng lưu, cấu hình dự kiến và cách nâng cấp. Tránh chỉ ghi “dùng hash an toàn” mà không có quyết định cụ thể.

**Bài tập chặng 2:** Viết một bản ghi quyết định kỹ thuật cho hai bối cảnh: (a) API mới có thể cài Argon2id, (b) hệ thống cũ lưu bcrypt và yêu cầu đăng nhập liên tục. Với mỗi bối cảnh, nêu lựa chọn, rủi ro chính và kế hoạch đổi cấu hình trong tương lai.

## 4. Chặng 3 — Điều chỉnh chi phí bằng số đo

Độ an toàn của password hashing phụ thuộc lớn vào **cấu hình cost**. Mục tiêu là làm một lần đoán tốn tài nguyên đáng kể, đồng thời bảo đảm hệ thống xử lý được lượng đăng nhập hợp lệ và chống quá tải.

### 4.1. Đọc đúng tham số

Với Argon2id:

- `m` hoặc `memory_cost`: lượng bộ nhớ của một tác vụ, thường tính bằng **KiB**.
- `t` hoặc `time_cost`: số lượt xử lý.
- `p` hoặc `parallelism`: mức song song nội bộ của một lần hash, khác với số request đăng nhập chạy đồng thời.

Ví dụ cấu hình thực hành `m=65536 KiB`, `t=3`, `p=1` tương đương yêu cầu khoảng **64 MiB bộ nhớ làm việc cho một phép tính**, cộng chi phí của runtime/thư viện. Đây là **điểm xuất phát để benchmark**, không phải mức cố định phù hợp mọi tổ chức.

Với bcrypt, tăng hệ số cost thêm 1 thường làm khối lượng tính toán tăng xấp xỉ gấp đôi. Với scrypt, các tham số `N`, `r`, `p` cùng ảnh hưởng đến RAM và CPU. Với PBKDF2, số vòng `iterations` cần được đánh giá theo thuật toán HMAC, thư viện, chính sách bảo mật và năng lực máy chủ; đừng sao chép một con số không rõ thời điểm hoặc môi trường áp dụng.

### 4.2. Benchmark đúng điều kiện tải

Thực hiện trong môi trường gần với production và ghi nhận **thời gian p50/p95/p99** cho `hash` và `verify`, mức dùng CPU, RAM, số request xác minh đồng thời, tác động lên các endpoint khác. So sánh ít nhất một cấu hình nhẹ hơn và một cấu hình nặng hơn trên cùng phần cứng.

Giả sử 100 xác minh Argon2id cùng chạy và mỗi phép tính dùng 64 MiB, phần bộ nhớ làm việc có thể lên đến:

```text
100 × 64 MiB = 6.400 MiB ≈ 6,25 GiB
```

Con số này **chưa bao gồm** bộ nhớ ứng dụng, hệ điều hành, database client và vùng nhớ phụ. Vì vậy việc tăng cost mà không giới hạn concurrency có thể làm dịch vụ cạn bộ nhớ hoặc bị khai thác để gây từ chối dịch vụ.

**Một quy trình đo hợp lý:** khởi tạo một số hash thử nghiệm bằng thư viện thực tế; xác minh với tải đơn lẻ và tải đồng thời; theo dõi thông lượng cùng tình trạng hết bộ nhớ; giới hạn số tác vụ KDF song song bằng hàng đợi/worker pool nếu cần; sau đó chọn cấu hình có mức chống dò đoán tốt nhất trong ngân sách tài nguyên được đo. Thực hiện lại khi đổi phần cứng, runtime hoặc cấu hình sản xuất.

**Bài tập chặng 3:** Tạo bảng đo có cột `algorithm`, `parameters`, `requests_concurrent`, `p95_ms`, `peak_memory_mib`, `error_rate` và `decision`. Giải thích quyết định cuối cùng bằng kết quả đo, không chỉ bằng câu “càng chậm càng an toàn”.

## 5. Chặng 4 — Xây dựng luồng đăng ký và xác minh

### 5.1. Quy tắc dữ liệu

Mật khẩu người dùng nhập chỉ nên tồn tại trong thời gian cần xử lý của request, truyền qua kết nối TLS và **không xuất hiện trong log, thông báo lỗi, URL, analytics hoặc message queue**. Trước khi hash, xử lý chuỗi theo chính sách mã hóa nhất quán; không âm thầm `trim()` khoảng trắng hoặc cắt mật khẩu dài. Đối với bcrypt, cần kiểm tra giới hạn **theo byte** của thư viện cụ thể, tránh trường hợp nhiều chuỗi khác nhau bị xem như cùng một mật khẩu do cắt ở 72 byte.

Database chỉ cần trường lưu **chuỗi hash đã mã hóa định dạng**, cùng thông tin người dùng. Chọn kiểu cột có dung lượng cho các định dạng hiện tại và trong tương lai (ví dụ `TEXT`), không tự tách salt nếu thư viện đã đưa salt vào chuỗi hash. Không dùng salt cố định cho tất cả người dùng.

### 5.2. Ví dụ Python với Argon2id

Ví dụ dưới đây minh họa **phần lõi password hashing**, sử dụng thư viện `argon2-cffi`. Nó chưa phải endpoint đăng nhập production: ứng dụng còn phải thêm kiểm soát tần suất, quản lý phiên, xử lý dữ liệu và quan sát vận hành.

```bash
pip install argon2-cffi
```

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Giá trị minh họa: phải benchmark trước khi áp dụng vào production.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, tương đương 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def hash_for_registration(password: str) -> str:
    """Thư viện tự sinh salt ngẫu nhiên và trả chuỗi hash có metadata."""
    return hasher.hash(password)


def verify_and_plan_upgrade(
    password: str, stored_hash: str
) -> tuple[bool, str | None]:
    """Trả (đăng_nhập_hợp_lệ, hash_mới_nếu_cần_nâng_cấp)."""
    try:
        hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(password)
    return True, None
```

Khi đăng ký, gọi `hash_for_registration(password)` và lưu giá trị trả về. Khi đăng nhập, đọc hash từ DB, gọi `verify_and_plan_upgrade(password, stored_hash)`; chỉ cấp phiên sau khi kết quả xác minh hợp lệ và các kiểm tra tài khoản khác đã đạt. Nếu có `hash_mới_nếu_cần_nâng_cấp`, dùng cập nhật có điều kiện để tránh ghi đè dữ liệu từ một request khác.

Thư viện đáng tin cậy tự sinh salt, đọc tham số từ chuỗi hash và thực hiện so khớp thích hợp. Không nên tự viết thuật toán hash hoặc tự so sánh các digest bằng toán tử chuỗi thông thường.

### 5.3. Các nhánh của luồng xác minh

```mermaid
flowchart TD
    A["Nhận yêu cầu đăng nhập qua TLS"] --> B["Áp dụng giới hạn thử và kiểm tra trạng thái"]
    B --> C["Tìm tài khoản"]
    C --> D{"Tài khoản tồn tại?"}
    D -- "Không" --> E["Thực hiện kiểm chứng giả lập có kiểm soát"]
    E --> F["Trả lỗi thông tin đăng nhập chung"]
    D -- "Có" --> G["Verify bằng thuật toán của hash đã lưu"]
    G --> H{"Mật khẩu khớp?"}
    H -- "Không" --> F
    H -- "Có" --> I{"Hash cần nâng cấp?"}
    I -- "Có" --> J["Hash lại và cập nhật có điều kiện"]
    I -- "Không" --> K["Kiểm tra MFA / quy định truy cập"]
    J --> K
    K --> L["Cấp phiên an toàn và ghi sự kiện tối thiểu"]
```

Thực tế nên giảm khác biệt về thời gian và câu trả lời giữa “không tồn tại tài khoản” và “sai mật khẩu”. Một cách là xác minh với **hash giả được chuẩn bị sẵn** khi không tìm thấy tài khoản; đồng thời dùng thông báo lỗi chung. Đây là biện pháp giảm rò rỉ thông tin qua thời gian, không thay thế việc giới hạn số lần thử và không bảo đảm mọi đường dẫn chạy hoàn toàn cùng thời gian.

Nếu hash lưu trữ hỏng, có định dạng lạ hoặc phiên bản không được hỗ trợ, **từ chối đăng nhập an toàn và ghi cảnh báo kỹ thuật không chứa bí mật**, thay vì tự động coi đó là tài khoản không cần mật khẩu hoặc rơi về thuật toán yếu.

**Bài tập chặng 4:** Viết kiểm thử xác nhận cùng một mật khẩu được hash hai lần cho ra chuỗi khác nhau nhưng đều xác minh thành công; mật khẩu sai bị từ chối; chuỗi có dấu tiếng Việt, emoji và khoảng trắng không bị biến đổi âm thầm; dữ liệu log không chứa mật khẩu. Thêm kiểm thử cho chuỗi hash bị sửa và tài khoản không tồn tại.

## 6. Chặng 5 — Nâng cấp hash và di trú từ hệ thống cũ

Password hashing là cấu hình có vòng đời. Khi nâng cấp phần cứng hoặc chính sách, cấu hình từng được xem là đủ mạnh có thể cần thay đổi. Cách xử lý phụ thuộc vào việc hệ thống có biết **mật khẩu rõ tại thời điểm người dùng đăng nhập thành công** hay không.

### 6.1. Rehash khi đăng nhập

1. Đọc hash cũ cùng thuật toán/tham số được nhận biết qua chuỗi lưu.
2. Xác minh mật khẩu người dùng cung cấp bằng **đúng thuật toán của hash cũ**.
3. Nếu xác minh thành công nhưng thuật toán/tham số chưa đạt chính sách hiện hành, tạo hash mới từ chính mật khẩu vừa nhập bằng cấu hình mới.
4. Ghi hash mới theo kiểu cập nhật có điều kiện: `UPDATE ... WHERE user_id = ? AND password_hash = ?` để tránh ghi đè lần đổi mật khẩu hay đăng nhập đồng thời.
5. Cấp phiên theo chính sách, ghi số liệu tổng hợp về tốc độ chuyển đổi và dần loại bỏ code xác minh legacy khi không còn phụ thuộc.

Ví dụ chuyển từ bcrypt sang Argon2id: có thể giữ đường xác minh bcrypt cho các chuỗi có định dạng bcrypt trong một giai đoạn; sau khi đăng nhập hợp lệ thì tạo Argon2id mới. **Không thể “rehash hàng loạt” từ các chuỗi bcrypt cũ sang Argon2id mà không có mật khẩu rõ**. Tài khoản lâu không đăng nhập có thể cần luồng đặt lại mật khẩu có token ngắn hạn, dùng một lần.

Trong thời gian di trú, đặt giới hạn rõ cho thuật toán legacy và giám sát lượng tài khoản còn lại. Không cho phép client tự chọn thuật toán yếu hoặc cấu hình cost thấp khi đăng nhập. Nếu xác minh hash cũ dùng thư viện có giới hạn 72 byte, phải đánh giá ảnh hưởng thực tế trước khi thiết kế phương án chuyển đổi.

### 6.2. Đổi hoặc đặt lại mật khẩu

Khi người dùng **đổi mật khẩu**, xác minh quyền truy cập theo chính sách rồi hash **mật khẩu mới** bằng cấu hình hiện hành; vô hiệu hóa các phiên liên quan nếu chính sách yêu cầu. Khi người dùng **quên mật khẩu**, sử dụng quy trình xác minh danh tính và token đặt lại có thời hạn, một lần dùng, chống thử đoán; không thể gửi lại mật khẩu gốc vì hệ thống không giữ nó.

Nếu sử dụng pepper và phải luân chuyển pepper, cần thiết kế phiên bản khóa, kế hoạch xác minh chuyển tiếp và quy trình reset cho tài khoản không thể tự nâng cấp. Không được luân chuyển bằng cách thay một biến cấu hình rồi bỏ mặc toàn bộ hash hiện có không thể xác minh.

**Bài tập chặng 5:** Tạo dữ liệu minh họa với một hash cũ và một hash hiện hành. Chứng minh rằng đăng nhập thành công với hash cũ dẫn đến bản lưu mới, trong khi đăng nhập thất bại không làm thay đổi DB. Mô phỏng hai request đồng thời để chứng minh cập nhật có điều kiện không ghi đè một lần đổi mật khẩu mới hơn.

## 7. Chặng 6 — Bảo vệ toàn bộ luồng đăng nhập

Chỉ chọn KDF tốt vẫn chưa đủ. Những thành phần còn lại của xác thực cần cùng được thiết kế để chống đoán mật khẩu trực tuyến, lộ thông tin tài khoản và chiếm phiên.

| Lớp phòng vệ | Mục đích | Sai lầm thường gặp |
| --- | --- | --- |
| **TLS và bảo vệ bí mật đầu vào** | Giảm nguy cơ lộ mật khẩu khi truyền và trong hệ thống | Gửi mật khẩu trong URL, log request body hoặc sự kiện analytics |
| **Rate limiting và kiểm soát lạm dụng** | Hạn chế các lần thử trực tuyến theo tài khoản, nguồn và tín hiệu rủi ro | Chỉ giới hạn IP; kẻ tấn công phân tán IP vẫn có thể thử |
| **Kiểm soát tải KDF** | Giảm rủi ro CPU/RAM cạn kiệt khi lượng request tăng | Cho mỗi request tạo tác vụ Argon2id không giới hạn |
| **Thông báo lỗi chung** | Hạn chế dò tìm tài khoản tồn tại | Trả “email chưa đăng ký” ở một nhánh và “sai mật khẩu” ở nhánh khác |
| **MFA / passkeys khi phù hợp** | Giảm tác động nếu mật khẩu bị lộ | Coi password hashing là thay thế cho yếu tố xác thực bổ sung |
| **Quản lý phiên an toàn** | Giảm chiếm phiên sau khi đăng nhập | Cookie thiếu `Secure`, `HttpOnly`, `SameSite` phù hợp hoặc không luân chuyển session ID |
| **Chính sách mật khẩu** | Giảm xác suất chọn mật khẩu yếu | Ép thay đổi định kỳ không có lý do, hoặc cắt/biến đổi mật khẩu khiến người dùng khó dùng mật khẩu dài |
| **Luồng reset và thay đổi thông tin** | Chống chiếm tài khoản qua đường vòng | Token reset không hết hạn, dùng lại được hoặc bị ghi log |

Khi thiết kế hạn chế đăng nhập, cần cân bằng giữa chống tấn công và khả năng truy cập của người dùng hợp lệ: việc khóa tài khoản vô thời hạn sau vài lần sai có thể bị lợi dụng để từ chối dịch vụ. Ưu tiên kiểm soát rủi ro theo nhiều tín hiệu, có thể áp dụng chậm dần, thử thách bổ sung và phục hồi hợp lý.

Một chi tiết dễ bị bỏ sót: **client-side hashing không thay thế server-side password hashing**. Nếu hash ở trình duyệt trở thành thông tin đăng nhập gửi cho máy chủ, giá trị đó có thể hoạt động như một mật khẩu thay thế khi bị đánh cắp. Máy chủ vẫn phải dùng giao thức xác thực và lưu trữ an toàn phù hợp.

**Bài tập chặng 6:** Lập ma trận các trường hợp: đăng nhập sai liên tục, tài khoản không tồn tại, IP có nhiều tài khoản bị thử, tải đăng nhập tăng đột biến, reset token bị dùng lần thứ hai và phiên cũ sau đổi mật khẩu. Với mỗi trường hợp, ghi trạng thái trả về, hành vi kiểm soát, sự kiện được phép ghi log và lý do.

## 8. Chặng 7 — Triển khai, quan sát và ứng phó sự cố

### 8.1. Trước khi triển khai

Kiểm tra cấu hình KDF đã được benchmark trên môi trường tương đồng production, cả dưới tải đồng thời và khi máy chủ ít tài nguyên. Khóa phiên bản thư viện được kiểm tra, duy trì quy trình cập nhật bản vá, lưu rõ thuật toán/format và xác nhận cơ chế phục hồi DB không làm sai lệch chuỗi hash.

Tổ chức phát hành theo từng phần nhỏ nếu thay đổi thuật toán hoặc tăng cost đáng kể. Giám sát quá trình chuyển đổi, có quy trình rollback **code tương thích với hash đã tồn tại**. Không dùng rollback bằng cách ghi đè hash mới thành hash cũ: điều này có thể đòi hỏi mật khẩu rõ và vô tình làm suy yếu bảo vệ.

### 8.2. Theo dõi tín hiệu vận hành

Giữ các số liệu tổng hợp như `login_success_rate`, `login_failure_rate`, thời gian `password_verify_p95`, số tác vụ KDF đang chạy, đỉnh RAM, `rate_limit_triggered`, `legacy_hash_count`, `rehash_success_count` và số lỗi định dạng hash. Đặt cảnh báo cho biến động bất thường, suy giảm hiệu năng và lỗi xác minh tăng đột biến.

**Không ghi** mật khẩu, hash đầy đủ, salt/pepper bí mật, token đăng nhập hoặc reset token vào log. Hash dù không phải mật khẩu rõ vẫn là dữ liệu nhạy cảm: lộ hash có thể mở đường cho tấn công ngoại tuyến. Chỉ lưu mã lỗi, thời điểm, định danh sự kiện đã hạn chế khả năng nhận diện và chỉ số tổng hợp cần thiết.

### 8.3. Nếu nghi ngờ cơ sở dữ liệu hash bị lộ

1. Kích hoạt quy trình ứng phó sự cố, cô lập và điều tra phạm vi truy cập trái phép.
2. Xác định nhóm tài khoản, thuật toán và tham số bị ảnh hưởng; ưu tiên hash legacy/cost thấp và tài khoản đặc quyền.
3. Thu hồi hoặc luân chuyển các bí mật **thực sự có nguy cơ bị lộ** (bao gồm pepper nếu có), theo kế hoạch bảo đảm đăng nhập/khôi phục.
4. Xem xét buộc đặt lại mật khẩu, vô hiệu hóa phiên, tăng giám sát và thông báo theo chính sách/pháp luật áp dụng; không giả định dữ liệu hash là vô hại chỉ vì “không giải mã được”.
5. Sau khi khống chế, nâng cấp tham số hoặc thuật toán và kiểm tra nguyên nhân gốc khiến dữ liệu bị truy cập.

Quyết định ứng phó phải dựa trên thực tế dữ liệu bị lộ, độ mạnh cấu hình, dấu hiệu khai thác và yêu cầu tổ chức; không có một hành động duy nhất phù hợp mọi sự cố.

**Bài tập chặng 7:** Viết runbook một trang cho hai tình huống: (a) sau phát hành, thời gian verify tăng mạnh khiến API trễ; (b) phát hiện bản sao bảng hash bị tải về trái phép. Runbook cần có tín hiệu phát hiện, người xử lý, biện pháp giảm tác động, cách phục hồi và điều kiện đóng sự cố.

## 9. Bài thực hành tổng hợp: Dịch vụ tài khoản mẫu

Xây một dịch vụ nhỏ có `register`, `login`, `change-password` và `reset-password`. Dùng bảng `users(id, login_id, password_hash, ...)`; lưu toàn bộ chuỗi hash của thư viện. Luồng reset có thể mô phỏng bằng kho token có hạn dùng và trạng thái đã sử dụng, nhưng không hiển thị token trong log.

| Tình huống kiểm thử | Kết quả đạt yêu cầu |
| --- | --- |
| Hai tài khoản đăng ký cùng mật khẩu | Hai chuỗi hash khác nhau; cả hai xác minh đúng nhờ salt riêng |
| Mật khẩu sai, tài khoản không tồn tại | Không tạo phiên; thông báo lỗi bên ngoài không tiết lộ sự tồn tại tài khoản |
| Mật khẩu dài, Unicode, khoảng trắng | Không bị cắt hoặc biến đổi bất ngờ; hành vi đã có chính sách rõ |
| Hash bị sửa/không nhận diện | Từ chối an toàn, có tín hiệu kỹ thuật, không ghi dữ liệu nhạy cảm |
| Hash dùng tham số cũ | Đăng nhập đúng sẽ nâng cấp; đăng nhập sai không nâng cấp |
| Hai request cập nhật hash cùng lúc | Chỉ cập nhật khi hash đang lưu vẫn là bản đã đọc |
| Nhiều lần thử từ một tài khoản hoặc nguồn | Kiểm soát lạm dụng hoạt động mà không làm dịch vụ cạn tài nguyên |
| Khôi phục mật khẩu | Token một lần, có thời hạn; mật khẩu mới dùng KDF hiện hành |
| Đổi cost hoặc phiên bản thư viện | Có benchmark, khả năng xác minh hash cũ và kế hoạch rollout |
| Mô phỏng sự cố rò rỉ DB | Có đánh giá mức ảnh hưởng, runbook và hành động khôi phục |

Để hoàn thành bài thực hành, nộp **sơ đồ dữ liệu + luồng đăng nhập**, **bản ghi lựa chọn thuật toán**, **bảng benchmark** và **bằng chứng kiểm thử** các tình huống trên. Một hệ thống chỉ “đăng nhập được” nhưng thiếu quyết định cost, thiếu đường nâng cấp hoặc không kiểm soát tải KDF vẫn chưa đạt mục tiêu vận hành.

## 10. Tự kiểm tra năng lực và các ngộ nhận cần tránh

**Câu hỏi 1 — Vì sao hai người dùng có cùng mật khẩu không nên có cùng hash?** Vì salt ngẫu nhiên, riêng biệt khiến kết quả khác nhau, giảm hiệu quả phát hiện mật khẩu trùng và tính sẵn bảng dùng chung. Salt không cần bí mật.

**Câu hỏi 2 — Vì sao không dùng AES để “hash” mật khẩu?** AES là mã hóa có thể đảo ngược bằng khóa. Với lưu trữ xác thực mật khẩu, ta cần hàm kiểm chứng một chiều được thiết kế để làm chậm việc đoán mật khẩu.

**Câu hỏi 3 — Có cần tự sinh salt và lưu ở một cột khác?** Thường không: thư viện password hashing đáng tin cậy đã tự sinh salt và đóng gói metadata. Chỉ tự quản lý khi API/thư viện yêu cầu và có lý do cụ thể.

**Câu hỏi 4 — Dùng Argon2id rồi có bỏ rate limiting được không?** Không. Argon2id chủ yếu làm tăng chi phí thử đoán ngoại tuyến; kẻ tấn công vẫn có thể tấn công API thật, đồng thời tạo tải CPU/RAM nếu không giới hạn.

**Câu hỏi 5 — Tăng cost càng cao càng tốt?** Không tuyệt đối. Cost lớn có thể gây trễ đăng nhập, giảm thông lượng hoặc cạn RAM; chọn tham số cần benchmark và ngân sách tài nguyên cụ thể.

**Câu hỏi 6 — Chuyển bcrypt sang Argon2id bằng cách hash chuỗi bcrypt cũ được không?** Không phải cách di trú mật khẩu thông thường: giá trị đó chỉ bọc thêm một lớp hash, làm thay đổi cơ chế xác minh và có thể tạo bẫy tương thích. Cách chuẩn là xác minh mật khẩu do người dùng vừa cung cấp rồi tạo **Argon2id trực tiếp từ mật khẩu đó**, hoặc thực hiện reset có kiểm soát.

**Câu hỏi 7 — Nếu chưa dùng pepper có nghĩa là triển khai sai?** Không. Pepper là biện pháp bổ sung, đòi hỏi quản lý bí mật nghiêm túc. Salt riêng và KDF đúng với cost hợp lý vẫn là yêu cầu nền tảng.

**Câu hỏi 8 — Có thể hiển thị lại mật khẩu người dùng quên không?** Không. Hệ thống đúng không lưu mật khẩu để phục hồi; phải cung cấp quy trình đặt lại mật khẩu an toàn.

### Tài liệu tham khảo để tiếp tục

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): định hướng lựa chọn thuật toán, tham số, salt và chiến lược nâng cấp theo thực hành bảo mật ứng dụng.
- [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106): cơ chế và tham số Argon2, trong đó có Argon2id.
- Tài liệu thư viện **đúng phiên bản đang sử dụng**: kiểm tra đơn vị bộ nhớ, kiểu dữ liệu đầu vào, xử lý lỗi, mã hóa salt và khả năng xác minh chuỗi hash cũ.

**Tiêu chí hoàn thành lộ trình:** Bạn không chỉ trình bày được vì sao cần Argon2id/bcrypt/scrypt/PBKDF2 và salt, mà còn **chứng minh bằng cấu hình, kết quả đo, kiểm thử và runbook** rằng dịch vụ có thể lưu, xác minh, nâng cấp và bảo vệ mật khẩu an toàn trong suốt vòng đời hoạt động.
