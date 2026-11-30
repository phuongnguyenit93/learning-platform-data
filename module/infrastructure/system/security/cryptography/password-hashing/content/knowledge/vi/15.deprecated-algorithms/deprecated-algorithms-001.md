# Lưu mật khẩu bằng MD5

**MD5** (*Message Digest Algorithm 5*) là hàm băm tổng quát cũ, tạo ra kết quả dài **128 bit** (thường biểu diễn bằng **32 ký tự thập lục phân**). Một số hệ thống lâu đời từng lưu mật khẩu dưới dạng `MD5(password)` vì dễ lập trình và không phải giữ mật khẩu bản rõ. Tuy nhiên, **không được sử dụng MD5 để lưu mật khẩu cho hệ thống mới** và phải có kế hoạch loại bỏ các bản ghi MD5 còn tồn tại.

Bài **“Lưu mật khẩu bằng MD5”** thuộc chương **Thuật toán lỗi thời** trong module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là lý giải vì sao MD5 không đáp ứng mô hình bảo vệ mật khẩu trước **dò đoán ngoại tuyến**, vì sao thêm salt hoặc băm MD5 nhiều lần không phải cách sửa đạt chuẩn, và cách **xác minh tương thích có giới hạn để di trú** sang Argon2id hoặc password hashing chuyên dụng khác mà không làm mất tài khoản của người dùng.

> **Nguyên tắc:** Mật khẩu cần được lưu bằng hàm password hashing chuyên dụng có **salt ngẫu nhiên riêng**, **chi phí tính toán phù hợp** và **cơ chế nâng cấp hash**. MD5 không cung cấp cơ chế work factor/memory hardness dành cho bài toán này.

## 1. MD5 làm gì, và không làm gì?

MD5 nhận một thông điệp có độ dài bất kỳ và trả về một **digest 128 bit** xác định. Với cùng byte đầu vào, nó luôn tạo cùng kết quả:

```text
password bytes ── MD5 ──> digest 128 bit
                                  │
                                  └── thường được hiển thị dưới dạng 32 ký tự hex

MD5("same-input") == MD5("same-input")
```

MD5 là **hàm băm**, không phải thuật toán mã hóa:

- **Băm** là phép tính một chiều theo mục đích thiết kế; không có khóa giải mã hay API giải mã digest về mật khẩu gốc.
- **Mã hóa** là phép biến đổi có thể khôi phục dữ liệu bằng khóa phù hợp; được sử dụng khi hệ thống thực sự cần đọc lại bí mật.
- **Password hashing** còn cần làm phép thử ứng viên **đắt đỏ** và tách biệt từng lần băm bằng salt; hàm băm tổng quát như MD5 không được thiết kế cho yêu cầu đó.

Không được xem việc “không thể giải mã trực tiếp” như bằng chứng mật khẩu đã an toàn. Kẻ tấn công thường **không cần đảo ngược MD5 bằng công thức**: họ thử các mật khẩu có khả năng xuất hiện, tính MD5 và so sánh digest.

### 1.1. MD5 đã lỗi thời theo những nghĩa nào?

MD5 có hai vấn đề khác nhau, cần phân biệt khi giải thích:

1. **Khả năng chống va chạm (*collision resistance*) của MD5 đã bị phá vỡ.** Có kỹ thuật xây dựng các thông điệp khác nhau cùng MD5 digest. Điều này khiến MD5 không thích hợp cho chữ ký số, chứng nhận và những trường hợp cần tính toàn vẹn chống đối thủ chủ động.
2. **MD5 quá nhanh và không có tham số làm chậm phù hợp với password storage.** Với mật khẩu con người thường có entropy thấp, đối thủ có thể tính MD5 cho rất nhiều ứng viên trên phần cứng song song. **Đây là rủi ro trọng yếu** khi dùng MD5 lưu mật khẩu.

Đừng nhầm tấn công va chạm với việc “từ bất kỳ digest MD5 nào có thể tức thì tìm ra mật khẩu gốc”. Việc tìm **va chạm tùy ý** không đồng nghĩa tìm **tiền ảnh (*preimage*)** của digest cho trước; trong thực tế kẻ tấn công mật khẩu tận dụng **từ điển ứng viên, thói quen chọn mật khẩu và tốc độ băm**.

## 2. Điều gì xảy ra khi database chứa MD5 bị lộ?

Xét một hệ thống cũ có bảng xác thực:

```text
users
--------------------------------------------------------
account_id   password_hash         hash_scheme
alice        MD5(password_alice)   md5-unsalted
bob          MD5(password_bob)     md5-unsalted
carol        MD5(password_carol)   md5-unsalted
```

Nếu đối thủ lấy được bảng, họ có thể làm việc trên máy của mình:

```mermaid
flowchart TD
    A[Đánh cắp bảng hash MD5] --> B[Chọn mật khẩu ứng viên]
    B --> C[Tính MD5 của ứng viên]
    C --> D{Digest có trùng hash bị lộ?}
    D -->|Có| E[Tìm được ứng viên phù hợp với bản ghi]
    D -->|Không| F[Thử ứng viên kế tiếp]
    F --> C
```

Quá trình này là **dò đoán ngoại tuyến (*offline guessing*)**. Nó không gửi request tới API đăng nhập, nên các cơ chế CAPTCHA, rate limiting, khóa tạm tài khoản và thông báo lỗi của website **không giới hạn tốc độ tính MD5 trên thiết bị của đối thủ**.

Kẻ tấn công có thể ưu tiên mật khẩu đã lộ từ các sự cố khác, mật khẩu phổ biến, biến thể thêm năm/ký tự hoặc các mẫu lựa chọn thường gặp. Một mật khẩu ngắn hoặc dễ đoán có thể bị tìm thấy rất sớm dù MD5 vẫn là hàm một chiều.

### 2.1. MD5 không salt làm rủi ro lớn hơn

Với công thức `H = MD5(P)`:

- Hai người dùng đặt cùng mật khẩu sẽ có **cùng hash**. Đối thủ nhìn thấy nhóm tài khoản trùng hash mà chưa cần biết mật khẩu.
- Một bảng hash/danh sách ứng viên **đã tính trước** có thể áp dụng cho nhiều người dùng, nhiều bản ghi và nhiều hệ thống sử dụng cùng công thức.
- Khi tìm được một mật khẩu ứng viên khớp, đối thủ có thể xác định ngay các bản ghi khác có cùng hash.

**Rainbow table** là một cấu trúc đánh đổi thời gian tính trước với dung lượng lưu cho một tập mật khẩu/thuật toán đã chọn. Nó không phải cơ chế “giải mã” MD5. Với hash không salt, rainbow table hoặc tập tra cứu tính trước có thể dùng lại ở nhiều mục tiêu. Tuy nhiên, nhiều cuộc tấn công hiện đại dùng dò từ điển và quy tắc biến đổi trực tiếp; **không cần rainbow table** mới tấn công được MD5.

### 2.2. Đầu ra 128 bit không có nghĩa mật khẩu mạnh 128 bit

Một digest MD5 dài 128 bit, nhưng độ khó đoán của **mật khẩu** không tự động thành 128 bit. Mật khẩu `123456` vẫn nằm trong số những ứng viên thường được thử sớm. Độ dài digest và entropy mật khẩu là hai khái niệm khác nhau.

Nếu ứng viên đến từ tập `D` có kích thước `|D|`, kiểm tra hết tập bằng MD5 không salt có thể cần khoảng `|D|` phép băm cho một công thức chung; điều đó không có nghĩa sẽ tìm thấy mật khẩu nếu nó nằm ngoài tập, hoặc rằng phải kiểm tra hết tập theo thứ tự cố định.

## 3. Có thể “cứu” MD5 bằng cách thêm salt không?

**Không đủ.** Salt là một giá trị ngẫu nhiên được tạo riêng cho mỗi lần tạo hash, thường lưu ngay cùng hash. Ví dụ:

```text
record_A: salt_A | MD5(salt_A || password_A)
record_B: salt_B | MD5(salt_B || password_B)
```

Nếu `salt_A` và `salt_B` khác nhau, hai tài khoản cùng mật khẩu thường cho kết quả khác nhau. Điều này giảm khả năng dùng chung bảng tính trước và làm khó việc nhận biết mật khẩu trùng.

Nhưng MD5 vẫn **rất nhanh**. Khi database bị đánh cắp, salt thường cũng bị lấy theo; đối thủ có thể tính `MD5(salt_A || candidate)` cho từng ứng viên nhắm vào bản ghi A. Như vậy salt cản **tái sử dụng tính toán giữa các bản ghi**, nhưng không làm **mỗi phép thử** đủ đắt.

| Cách lưu | Lợi ích thực sự | Vấn đề còn lại |
| --- | --- | --- |
| `MD5(password)` | Không lưu bản rõ trong cột hash | Quá nhanh, không salt, dễ dùng lại bảng đã tính |
| `MD5(randomSalt || password)` | Cô lập hash theo salt, chống bảng tính trước dùng chung | Mỗi phép thử MD5 vẫn quá nhanh |
| `MD5(globalSalt || password)` | Làm bảng không salt tính sẵn không khớp trực tiếp | Salt chung cho phép tạo bảng mới dùng chung; hash trùng nếu cùng mật khẩu |
| `MD5(MD5(password))` | Thêm một số phép tính | Không có work factor được thiết kế/điều chỉnh, không memory-hard |
| Lặp MD5 bằng vòng `for` tự viết | Có thể tăng CPU time trên một cấu hình | Thiếu tiêu chuẩn password KDF và review mật mã, dễ lỗi trong encoding, salt, số vòng |
| **Argon2id/scrypt/bcrypt/PBKDF2 với salt riêng và chi phí phù hợp** | Có thiết kế và tham số chuyên dụng cho password hashing | Vẫn cần mật khẩu khó đoán, vận hành đúng và nâng cấp định kỳ |

Một thuật toán lỗi thời không trở thành phù hợp chỉ vì ứng dụng tự nối salt, thêm pepper hoặc gọi nhiều vòng tùy ý.

### 3.1. Phân biệt salt và pepper

| Thuộc tính | Salt | Pepper |
| --- | --- | --- |
| Có cần bí mật? | **Không** | **Có**, nếu sử dụng |
| Phạm vi | Gần như duy nhất cho mỗi lần tạo hash | Tùy thiết kế, có thể dùng chung cho một nhóm tài khoản |
| Mục tiêu | Cô lập các hash, chống bảng tính trước | Bổ sung bí mật ngoài database trong mô hình đe dọa phù hợp |
| Nơi lưu | Cùng hash hoặc trong chuỗi định dạng chuẩn | Kho bí mật/thiết bị quản lý khóa tách khỏi database |
| Có thay thế password hashing chuyên dụng? | **Không** | **Không** |

Pepper có thể giảm một phần rủi ro khi **chỉ có database bị lộ**, nhưng kéo theo bài toán lưu trữ bí mật, xử lý khi mất, phân phối và xoay vòng. Không nên tự thêm một “chuỗi bí mật” rồi kết luận MD5 đã đạt yêu cầu.

## 4. So sánh MD5 với các lựa chọn password hashing hiện đại

| Thuật toán | Cơ chế chi phí chính | Salt | Mức phù hợp cho lưu mật khẩu |
| --- | --- | --- | --- |
| **MD5** | Hàm băm tổng quát, tính nhanh, không có work factor chuẩn cho password storage | Phải tự tổ chức nếu dùng | **Không phù hợp** |
| **SHA-1/SHA-256 thuần** | Hàm băm tổng quát, cũng tính nhanh | Thêm salt không tạo ra password KDF | **Không phù hợp nếu dùng trực tiếp** |
| **Argon2id** | Điều chỉnh `m` (RAM), `t` (lượt xử lý), `p` (song song); memory-hard | Thư viện cấp cao thường sinh và lưu salt | Thường là lựa chọn tốt cho hệ thống mới khi thư viện và môi trường đáp ứng |
| **scrypt** | Điều chỉnh `N`, `r`, `p`; memory-hard | Salt ngẫu nhiên riêng | Lựa chọn phù hợp khi triển khai được đánh giá và tham số đúng |
| **bcrypt** | `cost` tăng chi phí theo thang gần hàm mũ | Thường mã hóa salt và cost trong chuỗi hash | Hợp lệ trong môi trường phù hợp; chú ý giới hạn mật khẩu theo byte của nhiều triển khai |
| **PBKDF2-HMAC** | Số vòng lặp PRF như HMAC-SHA-256 | Salt riêng, lưu PRF/số vòng | Có thể cần cho tương thích/tuân thủ; không memory-hard như Argon2id/scrypt |

Không có một số vòng lặp chung để so trực tiếp mọi thuật toán. Ví dụ `time_cost=3` của Argon2id **không tương đương** `cost=12` của bcrypt hay số vòng lặp PBKDF2. Chọn chi phí cần dựa trên hướng dẫn bảo mật **hiện hành**, mô hình tải và benchmark hạ tầng thực.

### 4.1. Vì sao memory hardness quan trọng?

Một phép thử MD5 chỉ cần lượng trạng thái nhỏ, phù hợp cho việc tính nhiều ứng viên song song. **Argon2id** và **scrypt** được thiết kế để yêu cầu vùng nhớ làm việc đáng kể và truy cập bộ nhớ theo cấu trúc thuật toán. Muốn chạy hàng loạt phép thử, đối thủ phải tính đến dung lượng/băng thông bộ nhớ, số thiết bị và chi phí phần cứng, thay vì chỉ nhân số lõi tính toán.

Memory-hard **không có nghĩa** không thể chạy bằng GPU hoặc ASIC. Nó làm thay đổi đánh đổi chi phí trong các mô hình phần cứng. Bất kể thuật toán, mật khẩu yếu vẫn có thể bị thử thành công với số lượng ứng viên nhỏ.

## 5. Làm sao biết hệ thống cũ đang lưu MD5?

Trong hệ thống cũ, bạn có thể gặp một cột tên `password`, `passwd_hash`, `password_digest` hoặc các hàm `md5()` trong code. Tuy nhiên, **một chuỗi 32 ký tự hex không đủ để kết luận chắc chắn là MD5**. Những ứng dụng khác cũng có thể dùng định dạng 32 hex cho mục đích khác hoặc đã cắt ngắn digest của thuật toán khác.

Quy trình kiểm kê phù hợp:

1. **Xác định luồng tạo hash cũ** từ phiên bản ứng dụng, cấu hình hoặc mô tả dữ liệu có căn cứ. Phân biệt MD5 không salt, MD5 có salt theo quy tắc cụ thể, MD5 nhiều vòng và các định dạng cũ khác.
2. **Xác định encoding và chuẩn hóa mật khẩu** lúc tạo: UTF-8 hay bảng mã khác, có tự cắt khoảng trắng, có xử lý Unicode hay không, mã hóa digest dạng hex chữ thường/chữ hoa hay byte nhị phân.
3. **Xác định nơi lưu salt và tham số** nếu có: cột riêng, chuỗi prefix hoặc metadata khác; không giả định salt là chuỗi có thể đọc hay đặt ở đầu/cạnh password theo thứ tự tùy ý.
4. **Đánh giá phạm vi dữ liệu và quyền truy cập:** môi trường nào còn dùng MD5, hash nằm trong bản sao lưu/log nào, có nguy cơ DB từng bị lộ hay không.
5. **Bổ sung metadata phiên bản định dạng rõ ràng** cho quá trình di trú: `md5-unsalted-v1`, `argon2id` hoặc định danh tương ứng với thuật toán được phép, tránh phỏng đoán thuật toán từ độ dài chuỗi.

Không nên “thử mọi công thức có thể” cho từng mật khẩu đầu vào rồi âm thầm chọn cách đầu tiên khớp. Logic như vậy khó kiểm soát, kéo dài tuổi thọ các cơ chế yếu và có thể tạo lỗi xác thực. Nếu chưa biết format cũ một cách đáng tin cậy, cần xác minh thiết kế hệ thống hoặc dùng **quy trình đặt lại mật khẩu**.

## 6. Di trú khỏi MD5 mà không làm mất tài khoản

Hệ thống **không thể khôi phục mật khẩu gốc từ hash để tự động tạo Argon2id đúng nghĩa**. Kỹ thuật thường dùng là **rehash khi đăng nhập thành công**: người dùng nhập mật khẩu; hệ thống xác minh bản ghi cũ trong thời gian chuyển đổi; nếu đúng, dùng chính mật khẩu vừa nhập để tạo hash mới an toàn.

### 6.1. Luồng di trú khuyến nghị

```mermaid
flowchart TD
    A[Nhận thông tin đăng nhập] --> B[Rate limit, kiểm tra đầu vào, tra tài khoản]
    B --> C{Định dạng hash đã được phép?}
    C -->|Argon2id| D[Verify theo salt và tham số trong hash]
    C -->|Legacy MD5 đã xác nhận| E[Xác minh bằng bộ kiểm tra tương thích có giới hạn]
    C -->|Khác hoặc không rõ| F[Không xác thực; đưa vào quy trình khôi phục]
    E --> G{Mật khẩu đúng?}
    D --> G
    G -->|Không| H[Phản hồi thất bại chung]
    G -->|Có| I{Hash cũ hoặc chi phí lỗi thời?}
    I -->|Có| J[Argon2id hash mật khẩu vừa nhập với salt mới]
    J --> K[Cập nhật DB có điều kiện]
    K --> L[Kiểm tra MFA/trạng thái và cấp phiên]
    I -->|Không| L
```

Những yêu cầu bắt buộc:

- **Chỉ chấp nhận những định dạng legacy đã được xác nhận.** Nếu MD5 có salt hoặc công thức nhiều vòng, phải dùng đúng cách tạo cũ để xác minh; không giả định mọi bản ghi 32 hex là `MD5(password)`.
- **Chỉ rehash sau xác minh thành công.** Không bao giờ lấy mật khẩu sai hoặc chuỗi digest cũ làm đầu vào “mật khẩu” để tạo hash mới.
- **Sinh salt mới khi tạo hash mới.** Dùng API của thư viện Argon2id hoặc thuật toán được duyệt; lưu toàn bộ chuỗi tự mô tả gồm thuật toán, tham số, salt, hash.
- **Cập nhật DB có điều kiện.** Một yêu cầu rehash chậm không được ghi đè hash của lần đổi mật khẩu xảy ra đồng thời.
- **Không duy trì MD5 mãi mãi.** Có thời hạn ngừng xác minh legacy, cách xử lý tài khoản không quay lại và luồng đặt lại mật khẩu an toàn.
- **Nếu đã có sự cố lộ hash**, đánh giá nhu cầu bắt buộc reset và biện pháp ứng phó khác: việc rehash database hiện tại **không thu hồi được bản MD5 đã bị đánh cắp**.

### 6.2. Ví dụ Python: bộ xác minh MD5 cũ chỉ dành cho di trú

Đoạn code minh họa **duy nhất** cho định dạng **`md5-unsalted-v1`**, trong đó lịch sử hệ thống đã được xác nhận dùng `MD5(password.encode("utf-8"))` rồi lưu digest **32 hex**. Nó **không** xử lý các công thức MD5 khác và **không được dùng để tạo mật khẩu mới**.

```python
import hashlib
import hmac
import re


LEGACY_MD5_HEX = re.compile(r"[0-9a-fA-F]{32}")


def verify_legacy_md5_only(
    password: str, stored_hex: str
) -> bool:
    """
    CHỈ dùng để đọc bản ghi MD5 cũ đã biết chính xác format.
    Không sử dụng MD5 để tạo mới hoặc thay thế hash an toàn.
    """
    if not isinstance(stored_hex, str):
        return False
    if LEGACY_MD5_HEX.fullmatch(stored_hex) is None:
        return False

    # Quy tắc encode phải là quy tắc đã được xác minh của hệ thống cũ.
    candidate_hex = hashlib.md5(
        password.encode("utf-8")
    ).hexdigest()
    return hmac.compare_digest(candidate_hex, stored_hex.lower())
```

**Vì sao cần `hmac.compare_digest`?** Khi so sánh digest đã chuẩn hóa độ dài và định dạng, API so sánh chuyên dụng hạn chế rủi ro sai khác thời gian so với cách so sánh tự viết. Nó **không làm MD5 khó crack hơn**. Việc so sánh MD5 vẫn chỉ tồn tại để xác minh bản ghi cũ, sau đó phải tạo hash mới.

Trong môi trường kiểm soát tuân thủ mật mã, việc dùng MD5 có thể bị giới hạn hoặc cấm kể cả cho xác minh legacy; cần chính sách tổ chức và lộ trình reset thích hợp. Không tìm cách âm thầm vượt qua kiểm soát của runtime nếu thư viện từ chối MD5.

### 6.3. Ví dụ Python: xác minh đúng định dạng và chuẩn bị rehash Argon2id

Ví dụ tiếp theo dùng gói `argon2-cffi`; có thể cài trong môi trường học tập bằng `python -m pip install argon2-cffi`. Các tham số chỉ **minh họa**, chưa phải khuyến nghị cố định cho production.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type


current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,
)


def verify_and_plan_upgrade(
    password: str,
    scheme: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    """
    Trả (đã xác minh, hash thay thế nếu cần).
    Không tự ghi DB và không tự cấp phiên.
    """
    if scheme == "argon2id":
        try:
            current_hasher.verify(stored_hash, password)
        except (InvalidHashError, VerificationError):
            return False, None

        if current_hasher.check_needs_rehash(stored_hash):
            return True, current_hasher.hash(password)
        return True, None

    if scheme == "md5-unsalted-v1":
        if not verify_legacy_md5_only(password, stored_hash):
            return False, None
        # Chỉ ở đây mới tạo hash mới từ mật khẩu VỪA NHẬP ĐÚNG.
        return True, current_hasher.hash(password)

    # Không đoán thuật toán theo chiều dài của stored_hash.
    return False, None
```

Ở production, cần thêm phân quyền, quản lý ngoại lệ tài nguyên, giới hạn độ dài đầu vào, chính sách Unicode nhất quán và giới hạn tham số Argon2 của hash được đọc. Nếu database chứa hash có tham số chi phí giả tạo quá lớn, việc gọi `verify` không có giới hạn có thể gây cạn RAM; phải bảo vệ tính toàn vẹn dữ liệu và chỉ cho phép các định dạng/chính sách đã phê duyệt.

**Hàm này chưa phải endpoint đăng nhập đầy đủ.** Một lần xác minh đúng chưa đủ để cấp session nếu tài khoản bị vô hiệu, cần MFA hoặc đang chịu kiểm soát rủi ro. Ngược lại, lỗi định dạng/hash hỏng cần được giám sát nội bộ bằng **mã sự kiện không chứa bí mật**, còn phản hồi công khai nên đủ chung để tránh lộ sự tồn tại của tài khoản.

### 6.4. Ghi hash mới bằng cập nhật có điều kiện

Hệ thống cần bảo đảm một yêu cầu đăng nhập không làm mất lần đổi mật khẩu mới. Ví dụ pseudocode:

```text
record = database.find_account_by_login(login)
if record is None:
    handle_failure_without_account_enumeration()
else:
    ok, replacement_hash = verify_and_plan_upgrade(
        password_from_request,
        record.hash_scheme,
        record.password_hash,
    )

    if not ok:
        deny_with_generic_message()
    else:
        if replacement_hash is not None:
            database.update_password_if_unchanged(
                account_id=record.id,
                expected_scheme=record.hash_scheme,
                expected_hash=record.password_hash,
                new_scheme="argon2id",
                new_hash=replacement_hash,
            )
        apply_account_policy_and_mfa_before_issuing_session()
```

`update_password_if_unchanged` tương đương cập nhật **compare-and-swap**: chỉ ghi khi cả `hash_scheme` và `password_hash` vẫn đúng như lúc đọc. Nếu một thao tác khác đã đổi mật khẩu, không được ghi đè kết quả của thao tác mới. Đối với lỗi ghi DB, cần cơ chế xử lý rõ ràng và giám sát, không im lặng giả vờ đã di trú.

### 6.5. Trường hợp không thể di trú bằng login

Không phải mọi người dùng đều đăng nhập đủ sớm để được rehash. Với những bản ghi MD5 cũ chưa chuyển đổi, có thể áp dụng **đặt lại mật khẩu** với kênh xác thực và token ngắn hạn phù hợp. Quy trình reset không được gửi lại mật khẩu cũ, vì hệ thống không nên có dữ liệu để khôi phục nó.

Nếu cơ sở dữ liệu MD5 đã từng bị lộ, cần cân nhắc **bắt buộc reset**, thu hồi phiên/tokens liên quan tùy sự cố, đánh giá mật khẩu dùng lại và thông báo phù hợp. Đợi người dùng đăng nhập để rehash là chưa đủ: đối thủ có thể đã có bản sao MD5 và tiếp tục dò từ đó.

## 7. Vì sao không “bọc” MD5 bằng Argon2id để di trú nhanh?

Một ý tưởng thường gặp là không có mật khẩu gốc thì lấy chuỗi MD5 đã lưu làm đầu vào cho Argon2id:

```text
old = MD5(password)
new = Argon2id(old, newSalt, params)
```

Cách làm này **không tương đương** với `Argon2id(password, newSalt, params)`. Nếu hash MD5 cũ từng bị lộ hoặc còn tồn tại trong backup, kẻ tấn công có thể tận dụng bản đó; công thức mới cũng đòi một quy trình xác minh lồng nhiều tầng và có thêm độ phức tạp khi di trú.

Trong một số thiết kế đặc thù, có thể có những phương án nâng cấp nhiều tầng tạm thời được nghiên cứu riêng, nhưng **không nên quảng bá chúng là thay thế tương đương cho rehash từ mật khẩu đúng**. Đối với hệ thống ứng dụng phổ thông, hướng dễ kiểm toán là: xác minh legacy đã được phê duyệt, **rehash từ mật khẩu vừa nhập**, sau đó ngừng hỗ trợ định dạng cũ và reset cho tài khoản còn lại.

**Tuyệt đối không** sửa tên thuật toán hoặc cost trong metadata rồi giữ nguyên digest MD5; kết quả không phải hash của thuật toán mới và sẽ khiến hệ thống xác minh sai hoặc tạo lỗ hổng.

## 8. Bảo vệ luồng đăng nhập trong giai đoạn di trú

Di trú là thời điểm dễ phát sinh lỗi xác thực và tình huống đặc biệt. Một thiết kế tốt cần xét đầy đủ:

| Khu vực | Kiểm soát cần có | Vì sao đặc biệt quan trọng với MD5 legacy? |
| --- | --- | --- |
| **Rate limiting** | Giới hạn theo nhiều tín hiệu như tài khoản, nguồn truy cập, thiết bị, hành vi; giám sát login lỗi | Giảm dò đoán **trực tuyến** trên nhánh tương thích |
| **MFA/passkey** | Bảo vệ phiên đăng nhập khi mật khẩu có nguy cơ đã bị biết | MD5 cũ có thể đã bị dò từ bản sao lưu lộ trước đây |
| **Thông báo lỗi** | Dùng phản hồi đủ chung; không tiết lộ “tài khoản MD5”, tài khoản tồn tại hay không | Tránh giúp đối thủ phân loại mục tiêu |
| **Logging** | Không ghi mật khẩu, request body, hash, pepper, token; chỉ ghi chỉ số/sự kiện an toàn | Debug di trú có thể vô tình đưa bí mật vào log |
| **Encoding** | Giữ đúng cách diễn giải mật khẩu của bản ghi cũ khi xác minh; quy định UTF-8/Unicode cho hash mới | Sai encoding hoặc normalize tùy tiện có thể khiến người dùng mất quyền đăng nhập |
| **Giới hạn tài nguyên** | Giới hạn số phép Argon2id chạy đồng thời, kiểm soát RAM/CPU và hàng đợi | Nhánh rehash có thể tốn thêm chi phí sau verify MD5 |
| **Cập nhật nguyên tử** | Compare-and-swap, lưu đúng thuật toán và hash cùng giao dịch | Tránh mất mật khẩu mới khi nhiều luồng ghi đồng thời |
| **Giám sát rollout** | Đo tỷ lệ MD5 còn lại, tỉ lệ login/reset lỗi, độ trễ, RAM | Phát hiện sự cố chuyển đổi và mốc cần đóng nhánh legacy |

Sử dụng Argon2id với bộ nhớ làm việc lớn cần benchmark trên hạ tầng thực, nhất là khi có nhiều người đăng nhập cùng lúc. Giảm cấu hình hash xuống mức yếu **chỉ vì giờ cao điểm** không phải phương án an toàn; ưu tiên giới hạn tác vụ, admission control và thiết kế năng lực phục vụ.

### 8.1. Bảo vệ khỏi dò đoán trực tuyến không sửa được hash yếu

CAPTCHA, rate limiting, MFA và giám sát vẫn cần thiết để giảm đăng nhập trái phép. Tuy nhiên, nếu bảng MD5 đã lộ, đối thủ có thể thử mật khẩu **ngoại tuyến** mà không bị hạn chế bởi máy chủ. Phải cải thiện **định dạng lưu hash** và xử lý **dữ liệu đã bị lộ**, không chỉ tăng kiểm soát ở trang login.

### 8.2. Điều kiện cho một chính sách di trú kết thúc

Một chương trình di trú nên định nghĩa trước:

1. Ngày bắt đầu ghi toàn bộ hash mới bằng password KDF được duyệt.
2. Các định dạng legacy còn được verify tạm thời, giới hạn đối tượng và thời hạn hỗ trợ.
3. Các chỉ số đo tỷ lệ tài khoản đã di trú và trường hợp không thể xác minh.
4. Kênh đặt lại mật khẩu an toàn cho tài khoản không hoạt động.
5. Mốc ngừng nhánh MD5, kiểm tra bản sao lưu và chính sách lưu giữ.
6. Cách phản ứng khi phát hiện đã lộ bảng MD5 trong quá khứ.

Chỉ bật một hàm `verify_legacy_md5` mà không có mốc loại bỏ sẽ khiến thuật toán yếu tồn tại vô hạn trong hệ thống.

## 9. Các hiểu lầm thường gặp

**“MD5 là mã hóa nên có thể giải mã nếu biết khóa.”** Sai. MD5 là hàm băm không dùng khóa giải mã. Vấn đề là dễ **kiểm tra mật khẩu đoán được**, không phải một thao tác giải mã MD5 chuẩn.

**“MD5 có 128 bit đầu ra nên mật khẩu an toàn 128 bit.”** Sai. Entropy của mật khẩu phụ thuộc cách sinh/chọn mật khẩu; nhiều mật khẩu người dùng thuộc tập ứng viên rất nhỏ so với không gian 128 bit.

**“MD5 chỉ nguy hiểm vì có collision; với password thì collision không quan trọng.”** Thiếu. MD5 còn quá nhanh, không có cost/memory hardness dành cho mật khẩu; đây là lý do độc lập và quyết định để không dùng.

**“Chỉ cần thêm salt cho MD5 là đạt chuẩn.”** Sai. Salt có ích nhưng không làm mỗi phép thử MD5 tốn tài nguyên theo cách của một password KDF.

**“Băm MD5 1.000 lần tương đương PBKDF2 1.000 vòng.”** Sai. PBKDF2 có cấu trúc và PRF được định nghĩa; chuỗi MD5 tùy ý không có cùng đặc tính, định dạng và cơ sở đánh giá.

**“Cứ thấy 32 ký tự hex là MD5.”** Sai. Phải xác nhận từ metadata hoặc quy trình tạo hash đã biết; đoán theo độ dài có thể tạo lỗ hổng xác minh.

**“Đổi tất cả MD5 sang Argon2id bằng cách băm chuỗi MD5 là xong.”** Sai. Cách đó không giống rehash từ mật khẩu gốc và không thu hồi được nguy cơ từ bản MD5 đã lộ.

**“Đã rehash thì cơ sở dữ liệu MD5 bị đánh cắp trong quá khứ hết nguy hiểm.”** Sai. Kẻ tấn công vẫn giữ bản cũ và có thể tiếp tục thử mật khẩu từ nó; cần ứng phó sự cố, reset và biện pháp tài khoản phù hợp.

**“MD5 có thể dùng làm checksum nên có thể dùng làm password hash.”** Sai. Mục tiêu **phát hiện lỗi ngẫu nhiên** của một tập tin và mục tiêu **chống tấn công chủ động vào mật khẩu** khác nhau; việc một hệ thống cũ dùng MD5 checksum không khiến MD5 phù hợp để bảo vệ mật khẩu.

## 10. Bài tập tình huống

### Tình huống A: “Chúng tôi đã salt MD5”

Một hệ thống lưu `MD5(uniqueSalt || password)`, salt 16 byte riêng cho mỗi người dùng. Kỹ sư kết luận mọi rủi ro cracking đã được giải quyết.

**Phân tích:** Salt riêng là cải tiến có ý nghĩa: khó dùng lại hash tính sẵn và nhóm tài khoản trùng. Nhưng mỗi phép MD5 vẫn rất nhanh; database bị lộ vẫn cho phép dò từ điển theo từng salt. Cần di trú sang KDF chuyên dụng và định nghĩa work factor thích hợp.

### Tình huống B: nhận định từ digest 32 hex

Một bản ghi có giá trị hash dạng 32 ký tự hex, nhưng tài liệu cũ không cho biết thuật toán và encoding. Có nên bật tự động kiểm tra MD5 cho mọi bản ghi như vậy?

**Phân tích:** Không. Chuỗi 32 hex không chứng minh thuật toán, có thể làm ứng dụng chấp nhận các định dạng ngoài ý muốn. Cần truy vết cơ chế tạo hash đã được xác nhận hoặc yêu cầu reset nếu không thể xác định an toàn.

### Tình huống C: rehash đua với đổi mật khẩu

Luồng 1 xác minh MD5 rồi đang tạo hash Argon2id. Luồng 2 đổi mật khẩu thành công và ghi hash mới. Luồng 1 ghi đè kết quả ngay sau đó.

**Phân tích:** Luồng 1 có thể phục hồi mật khẩu **cũ** như mật khẩu còn hiệu lực. Cần so khớp `expected_hash` và `expected_scheme` khi cập nhật, không ghi đè nếu bản ghi đã đổi.

### Tình huống D: database MD5 đã bị công khai

Nhóm đã chuyển toàn bộ tài khoản sang Argon2id, nhưng bản sao bảng MD5 cũ từng bị rò rỉ và có thể còn lưu ngoài hệ thống.

**Phân tích:** Hash mới bảo vệ bản hiện tại, nhưng không thu hồi thông tin đã lộ trong bản cũ. Cần đánh giá khả năng mật khẩu bị giải đoán hoặc tái sử dụng, áp dụng reset/thu hồi phiên/giám sát theo mức độ sự cố và thông báo phù hợp.

### Tình huống E: vì sao bcrypt, PBKDF2 không phải “cũng lỗi như MD5”?

Một người lập trình thấy bcrypt hoặc PBKDF2 chủ yếu tiêu tốn CPU nên cho rằng chúng không khác MD5.

**Phân tích:** Cả bcrypt và PBKDF2 đều là **các cơ chế password hashing/KDF có tham số chi phí** và sử dụng salt, không thể đánh đồng với MD5 thuần. Argon2id/scrypt có lợi thế thiết kế memory-hard trong nhiều mô hình, nhưng lựa chọn cụ thể còn phụ thuộc yêu cầu và cấu hình triển khai.

## 11. Checklist loại bỏ MD5 khỏi password storage

- [ ] **Ngừng tạo hash MD5 mới** cho đăng ký, đổi mật khẩu và reset; dùng thuật toán password hashing được phê duyệt.
- [ ] Kiểm kê chính xác format MD5 legacy: có/không salt, công thức kết hợp, encoding, cách lưu digest; không suy đoán từ 32 hex.
- [ ] Giới hạn nhánh `verify` tương thích vào những định dạng cũ đã xác nhận và đặt mốc loại bỏ.
- [ ] Tạo hash mới từ **mật khẩu vừa xác minh thành công**, không dùng chuỗi MD5 làm mật khẩu thay thế.
- [ ] Salt ngẫu nhiên được tạo mới và các tham số chi phí được lưu đầy đủ trong định dạng hash mới.
- [ ] Cập nhật thuật toán + hash bằng một thao tác có điều kiện, tránh ghi đè mật khẩu đổi đồng thời.
- [ ] Có quy trình reset cho tài khoản không thể di trú; cân nhắc reset bắt buộc khi MD5 đã lộ.
- [ ] Benchmark Argon2id/scrypt/bcrypt/PBKDF2 trên hạ tầng thật, tính độ trễ, CPU/RAM và số yêu cầu đồng thời.
- [ ] Bảo vệ luồng đăng nhập bằng rate limiting, MFA/phương án xác thực mạnh, phản hồi chung và giám sát an toàn.
- [ ] Không ghi mật khẩu, hash, pepper hay token vào log/debug/trace; bảo vệ quyền truy cập DB và bản sao lưu.
- [ ] Theo dõi tỷ lệ hash cũ còn tồn tại và kiểm tra lịch sử bản sao/hash MD5 khi đóng giai đoạn di trú.

**Kết luận:** Lưu mật khẩu bằng MD5 là một thiết kế lỗi thời vì MD5 vừa có những vấn đề mật mã đã biết, vừa **quá nhanh** để chống dò đoán mật khẩu ngoại tuyến. Salt riêng giảm việc dùng lại kết quả tính trước nhưng không sửa được tốc độ MD5; mã hóa thông thường cũng không phải thay thế phù hợp cho cơ chế xác minh mật khẩu. Hướng đúng là **Argon2id hoặc password hashing chuyên dụng với salt và work factor được cấu hình**, di trú có kiểm soát từ các bản ghi cũ, xử lý rủi ro của hash đã lộ và bảo vệ toàn bộ luồng đăng nhập.
