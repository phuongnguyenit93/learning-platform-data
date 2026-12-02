# PBKDF2-HMAC-SHA256: nguyên lý, chi phí và cách lưu mật khẩu an toàn

## 1. PBKDF2-HMAC-SHA256 giải quyết vấn đề gì?

Một dịch vụ cần xác minh mật khẩu người dùng nhưng **không nên lưu mật khẩu dạng rõ** hoặc dưới dạng mã hóa có thể giải mã. Nếu chỉ dùng `SHA256(password)` hoặc `SHA256(salt || password)`, kẻ tấn công có bản sao database có thể thử rất nhiều ứng viên ngoại tuyến vì SHA-256 được thiết kế để xử lý dữ liệu nhanh.

**PBKDF2** (*Password-Based Key Derivation Function 2*) là một hàm dẫn xuất khóa từ mật khẩu, được mô tả trong **RFC 8018**. Khi chọn **HMAC-SHA256** làm hàm giả ngẫu nhiên (*pseudorandom function*, PRF), PBKDF2 sử dụng nhiều vòng tính HMAC để biến mật khẩu và salt thành một kết quả dẫn xuất. Số vòng lặp là **work factor**: có thể điều chỉnh để mỗi phép thử mật khẩu tốn CPU hơn.

Trong mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, PBKDF2-HMAC-SHA256 là một trong bốn lựa chọn cần hiểu bên cạnh **Argon2id, bcrypt và scrypt**. Mục tiêu học tập là biết cách dùng salt, chọn và nâng cấp số vòng lặp, xác minh hash đúng cách, bảo vệ đăng nhập và hiểu hạn chế của PBKDF2 trước nguy cơ **dò đoán mật khẩu ngoại tuyến**.

Sau bài này, người học có thể:

1. Phân biệt **PBKDF2**, **HMAC** và **SHA-256**, thay vì gộp chúng thành một phép hash thông thường.
2. Giải thích ý nghĩa của `password`, `salt`, `iterations` và `dkLen`.
3. Tạo, lưu, xác minh một password hash bằng `hashlib.pbkdf2_hmac` trong Python.
4. Thiết kế metadata đủ để verify hash cũ và **rehash sau đăng nhập thành công**.
5. Nhận biết vì sao PBKDF2 tăng chi phí CPU nhưng **không có memory hardness** như Argon2id và scrypt.

**Điểm trọng tâm:** PBKDF2-HMAC-SHA256 là phương án được tiêu chuẩn hóa, có khả năng tăng chi phí tính toán và được hỗ trợ rộng. Nó phù hợp trong một số môi trường yêu cầu tương thích; tuy nhiên, khi có thể sử dụng một password hashing memory-hard hiện đại, **Argon2id thường là lựa chọn ưu tiên cho hệ thống mới**.

## 2. Phân biệt SHA-256, HMAC-SHA256 và PBKDF2-HMAC-SHA256

Ba thuật ngữ có liên quan, nhưng giữ vai trò khác nhau:

| Thành phần | Bản chất | Phù hợp dùng độc lập để lưu mật khẩu? |
| --- | --- | --- |
| **SHA-256** | Hàm băm mật mã cho đầu ra 256 bit; tính toán nhanh | **Không**; quá nhanh để chống thử mật khẩu ngoại tuyến |
| **HMAC-SHA256** | Mã xác thực thông điệp dùng khóa và SHA-256; cho ra kết quả phụ thuộc khóa và thông điệp | **Không nên dùng độc lập** làm password hashing; nó không tự tạo cơ chế nhiều vòng lặp với chi phí thích hợp |
| **PBKDF2-HMAC-SHA256** | KDF dùng HMAC-SHA256 lặp lại theo số vòng cấu hình; kết hợp mật khẩu, salt, số vòng và độ dài đầu ra | **Có thể dùng** để lưu/xác minh mật khẩu khi cấu hình đúng, với salt và vòng lặp đủ lớn |

HMAC không phải chỉ là `SHA256(key || message)`. Nó là cấu trúc mã hóa thông điệp có khóa được chuẩn hóa, dùng hai lớp xử lý khóa và hàm hash bên trong. Với PBKDF2, **mật khẩu đóng vai trò khóa bí mật đầu vào của PRF**, salt và các dữ liệu vòng lặp đóng vai trò thông điệp đưa vào PRF.

PBKDF2 không «mã hóa» mật khẩu. Kết quả dẫn xuất dùng để **so sánh xác minh** hoặc để tạo vật liệu khóa trong những bối cảnh được thiết kế đúng. Không tồn tại thao tác giải mã PBKDF2 để trả mật khẩu gốc cho người dùng khi họ quên mật khẩu.

### 2.1. Sơ đồ khái niệm

```mermaid
flowchart TD
    A["Mật khẩu nhập vào"] --> D["PBKDF2-HMAC-SHA256"]
    B["Salt CSPRNG riêng từng hash"] --> D
    C["Số vòng lặp và độ dài đầu ra"] --> D
    D --> E["Derived key / password verifier"]
    E --> F[("Database: thuật toán, salt, iterations, dkLen, verifier")]
    G["Mật khẩu ứng viên khi đăng nhập"] --> H["Tính lại PBKDF2 theo metadata đã lưu"]
    F --> H
    H --> I{"So khớp an toàn?"}
    I -->|Đúng| J["Tiếp tục MFA và phát hành session"]
    I -->|Sai| K["Từ chối và áp dụng rate limit"]
```

Ứng dụng không được tin rằng vì mật khẩu được dẫn xuất bằng HMAC-SHA256 thì không còn phải quan tâm đến cách chọn mật khẩu, nguy cơ credential stuffing, phishing hay quản lý session.

## 3. Công thức PBKDF2 và ý nghĩa từng tham số

Ở mức mô hình, gọi:

```text
DK = PBKDF2(PRF=HMAC-SHA256, P, S, c, dkLen)

P     = password, sau khi chuyển thành byte theo quy tắc ổn định
S     = salt ngẫu nhiên riêng cho lần tạo hash
c     = iteration count, số vòng HMAC trên mỗi khối kết quả
dkLen = số byte đầu ra cần dẫn xuất
DK    = derived key
```

Theo cấu trúc PBKDF2 trong RFC 8018, khối đầu ra thứ `i` được tính bằng:

```text
U1 = PRF(P, S || INT_32_BE(i))
U2 = PRF(P, U1)
U3 = PRF(P, U2)
...
Uc = PRF(P, U(c-1))

T_i = U1 XOR U2 XOR ... XOR Uc

DK = T_1 || T_2 || ... || T_l, cắt còn dkLen byte
```

`INT_32_BE(i)` là số thứ tự khối `i` được mã hóa bằng bốn byte big-endian. Với HMAC-SHA256, mỗi `Uj` có **32 byte**, vì SHA-256 cho đầu ra 256 bit.

Nếu `dkLen=32` byte, PBKDF2 chỉ cần **một khối kết quả**. Nếu cần nhiều hơn 32 byte, thuật toán tính thêm khối tương ứng. Việc tăng `dkLen` không thay thế yêu cầu chọn `c` thích hợp: giá trị dài hơn không đồng nghĩa mật khẩu yếu trở nên khó đoán hơn.

### 3.1. Các tham số vận hành

| Tham số | Vai trò bảo mật | Quy tắc triển khai |
| --- | --- | --- |
| **`P` — password** | Đầu vào bí mật do người dùng biết | Không log, không gửi sang analytics; mã hóa byte/Unicode nhất quán khi tạo và verify |
| **`S` — salt** | Phân biệt bản ghi, hạn chế đối chiếu mật khẩu trùng và bảng hash tính sẵn | Sinh bằng CSPRNG cho **mỗi** lần tạo hash; ví dụ 16 byte ngẫu nhiên trở lên |
| **`c` — iterations** | Tăng chi phí CPU của **mỗi phép thử** | Chọn dựa trên khuyến nghị hiện hành và benchmark; lưu cùng hash để xác minh hash cũ |
| **`dkLen`** | Xác định độ dài verifier dẫn xuất | Có thể dùng 32 byte với HMAC-SHA256; lưu/chuẩn hóa định dạng rõ ràng |
| **Tên PRF** | Xác định HMAC và hash bên trong | Lưu rõ `PBKDF2-HMAC-SHA256`, không diễn giải nhập nhằng thành PBKDF2-SHA1 |

**Salt không phải pepper.** Salt thường được lưu công khai cùng password hash; pepper (nếu dùng) là khóa bí mật riêng ở ngoài database, cần quản lý vòng đời và khôi phục. Salt không làm một vòng HMAC chậm đi theo thiết kế; **iterations mới làm mỗi lần thử mất thêm công việc**.

### 3.2. Vì sao HMAC-SHA256 là lựa chọn rõ ràng?

PBKDF2 có thể dùng nhiều PRF khác nhau. Nếu một hệ thống lưu hash dựa trên PBKDF2-HMAC-SHA1 và chuyển sang HMAC-SHA256, **đây là thay đổi thuật toán**, không chỉ là tăng số vòng; việc xác minh phải biết PRF lịch sử trước khi rehash. SHA-1 có vấn đề collision trong các ứng dụng khác, nhưng khi đánh giá hệ thống mật khẩu vẫn phải xem cả **iterations, đầu vào, chính sách mật khẩu và khả năng dò đoán ngoại tuyến**. Với hệ thống mới lựa chọn PBKDF2, dùng HMAC-SHA256 là phương án phổ biến và rõ ràng hơn.

## 4. Vòng lặp làm chậm phép thử như thế nào?

Khi kẻ tấn công chỉ lấy được database chứa salt và verifier, họ có thể thử từng mật khẩu ứng viên bằng cùng hàm PBKDF2 và số vòng đã lưu. Nếu tăng iteration count từ `c` lên `2c`, lượng công việc HMAC cốt lõi của mỗi khối kết quả tăng **xấp xỉ gấp đôi**.

Ví dụ mang tính định tính:

```text
c = 100,000  -> chi phí HMAC tham chiếu
c = 200,000  -> xấp xỉ 2 lần công việc của 100,000
c = 600,000  -> xấp xỉ 6 lần công việc của 100,000
```

Số vòng ở đây **không phải tốc độ hay mốc cấu hình chuẩn cho mọi sản phẩm**. Với thư viện, CPU, cache và tải khác nhau, độ trễ thực tế có thể thay đổi. Hãy chọn số vòng theo khuyến nghị bảo mật đang được cập nhật và benchmark trên môi trường thực; **600.000 iterations với HMAC-SHA256** có thể được dùng làm *giá trị minh họa*, không phải lời hứa «an toàn tuyệt đối» hoặc thay thế việc tra cứu hướng dẫn mới.

### 4.1. Minh họa tác động lên thời gian dò đoán

Giả sử kẻ tấn công cần kiểm tra **2 triệu ứng viên** cho một hash:

- Nếu thiết bị giả định kiểm tra được **10.000 ứng viên/giây**, cần khoảng **200 giây**.
- Nếu cấu hình làm tốc độ còn **100 ứng viên/giây**, cần khoảng **20.000 giây**, tức gần **5,6 giờ**.

**Các con số trên hoàn toàn giả định**, không phải tốc độ benchmark của PBKDF2. Kẻ tấn công có thể dùng GPU/ASIC, nhiều thiết bị, ưu tiên mật khẩu phổ biến trước; nếu mật khẩu yếu xuất hiện trong 10 ứng viên đầu, tăng iterations cũng không làm nó trở thành mật khẩu mạnh.

### 4.2. Hạn chế lớn: PBKDF2 không memory-hard

PBKDF2 tạo ra chuỗi phép tính HMAC có phụ thuộc giữa các vòng cho **mỗi khối đầu ra**, nhưng bộ nhớ làm việc của nó tương đối nhỏ. Một kẻ tấn công có phần cứng song song có thể tính **nhiều ứng viên độc lập** cùng lúc; chỉ tăng iterations không tạo yêu cầu RAM lớn cho mỗi ứng viên như các thuật toán memory-hard.

Đây là khác biệt cốt lõi:

| Thuật toán | Chi phí CPU điều chỉnh | Chi phí bộ nhớ điều chỉnh lớn |
| --- | --- | --- |
| **PBKDF2-HMAC-SHA256** | Có, qua `iterations` | **Không**, không có cơ chế memory-hard như Argon2id/scrypt |
| **bcrypt** | Có, qua `cost` | Không memory-hard theo kiểu Argon2id/scrypt |
| **scrypt** | Có, qua `N`, `r`, `p` | Có, thuật toán memory-hard |
| **Argon2id** | Có, qua `t` và các tương tác cấu hình | Có, qua `m` với cấu trúc memory-hard |

Nếu một tổ chức cần dùng PBKDF2 vì yêu cầu tương thích hoặc chính sách về mô-đun mật mã đã được phê chuẩn, vẫn phải đánh giá nguy cơ offline cracking và cấu hình iterations đủ cao. **Việc thuật toán thuộc chuẩn không bảo đảm tự động một hệ thống triển khai đạt FIPS**: còn phụ thuộc cách sử dụng, phiên bản và chứng nhận của mô-đun mật mã thực tế.

## 5. Thiết kế lưu verifier và metadata

Một password hash không chỉ có phần dữ liệu dẫn xuất. Muốn xác minh đúng sau nhiều năm và tăng chi phí khi cần, cần lưu **thuật toán, PRF, iterations, salt và độ dài kết quả**.

Ví dụ định dạng dành riêng cho ứng dụng:

```text
pbkdf2_sha256$600000$<salt-base64>$<verifier-base64>
```

Đây là **minh họa cú pháp**, không phải hash hợp lệ. Định dạng này giả định verifier dài 32 byte; bản ghi thật sẽ có salt và verifier mã hóa Base64 hợp lệ. Một hệ thống khác có thể dùng định dạng chuẩn hóa hoặc các cột độc lập:

| Trường | Dữ liệu minh họa | Chức năng |
| --- | --- | --- |
| `algorithm` | `pbkdf2_hmac_sha256` | Định danh chính xác thuật toán |
| `iterations` | `600000` | Số vòng ở thời điểm tạo hash |
| `salt` | 16 byte ngẫu nhiên, mã hóa Base64 | Salt riêng cho mỗi hash |
| `hash` | 32 byte kết quả, mã hóa Base64 | Giá trị xác minh |
| `format_version` | `1` | Cho phép thay đổi encoding hoặc định dạng về sau |

### Chọn định dạng và xử lý dữ liệu đầu vào

- **Không lưu mật khẩu rõ**, không giữ bản «mã hóa có thể giải mã» để gửi lại khi quên mật khẩu.
- Không đưa mật khẩu, salt theo cách lạ hoặc verifier thực vào log truy cập; salt không bí mật nhưng bản ghi password hash vẫn nên được hạn chế quyền đọc.
- Dữ liệu đầu vào mật khẩu phải được xử lý **nhất quán**: ví dụ Unicode UTF-8 và quy tắc normalization (nếu có) không được thay đổi bất ngờ khi xác minh tài khoản cũ.
- **Không `trim()`, chuyển lowercase hoặc cắt mật khẩu tùy tiện** trước khi hash. Hai chuỗi người dùng cho là khác nhau không nên bị âm thầm biến thành cùng một mật khẩu.
- Giới hạn độ dài đầu vào **hợp lý và được công bố** để ngăn lạm dụng tài nguyên, nhưng hỗ trợ passphrase dài và trình quản lý mật khẩu. Tốt nhất xác định cả giới hạn số ký tự hiển thị và số byte theo cách triển khai.
- Nếu đọc tham số từ database, phải có **định dạng và danh sách cấu hình lịch sử được phép**, đặt trần iterations và độ dài đầu ra. Không để request bên ngoài đưa vào iteration count cực lớn để gây DoS.

Khi hai tài khoản dùng cùng một mật khẩu, salt ngẫu nhiên riêng khiến hai verifier PBKDF2 **thông thường khác nhau**. Do đó, việc so sánh chuỗi hash thô giữa hai tài khoản không kết luận được chúng có dùng cùng mật khẩu hay không.

## 6. Thực hành Python: tạo, xác minh và nâng cấp PBKDF2-HMAC-SHA256

Python cung cấp `hashlib.pbkdf2_hmac()`, giúp triển khai PBKDF2 bằng thư viện mật mã có sẵn thay vì tự viết vòng lặp HMAC. Đoạn mã dưới đây là **ví dụ giáo dục có kiểm tra dữ liệu cơ bản**; nó không thay thế toàn bộ dịch vụ đăng nhập.

### 6.1. Tạo password hash với salt ngẫu nhiên

```python
import base64
import hashlib
import hmac
import secrets

ALGORITHM_TAG = "pbkdf2_sha256"
CURRENT_ITERATIONS = 600_000  # Ví dụ; cần rà soát hướng dẫn và benchmark
SALT_BYTES = 16
DK_BYTES = 32


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.b64decode(value, validate=True)


def _derive(password: str, salt: bytes, iterations: int) -> bytes:
    # Không strip/lower/truncate mật khẩu.
    # Nếu sản phẩm dùng Unicode normalization, áp dụng nhất quán
    # và có kế hoạch xử lý mật khẩu của tài khoản lịch sử.
    password_bytes = password.encode("utf-8")
    return hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        salt,
        iterations,
        dklen=DK_BYTES,
    )


def create_password_hash(password: str) -> str:
    # Backend cần kiểm tra password policy trước bước này:
    # độ dài, blocklist, giới hạn input và rủi ro tái sử dụng.
    salt = secrets.token_bytes(SALT_BYTES)
    derived = _derive(password, salt, CURRENT_ITERATIONS)
    return "$".join(
        (ALGORITHM_TAG, str(CURRENT_ITERATIONS), _b64(salt), _b64(derived))
    )
```

Giá trị `CURRENT_ITERATIONS` chỉ để minh họa **cách lưu cấu hình**, không phải con số đảm bảo phù hợp mọi sản phẩm hoặc luôn phản ánh mức khuyến nghị mới nhất. Trước khi triển khai, cần đo thời gian trên hạ tầng thật, phân tích tải đồng thời và đối chiếu hướng dẫn PBKDF2 đang được duy trì.

### 6.2. Xác minh và đề xuất nâng cấp hash

```python
# Các giới hạn này nhằm minh họa lớp kiểm soát metadata.
# Trong sản xuất cần thống kê cấu hình legacy thực tế để chấp nhận
# đúng những phiên bản đã từng được phát hành.
MIN_SUPPORTED_ITERATIONS = 10_000
MAX_SUPPORTED_ITERATIONS = 2_000_000
MAX_PASSWORD_BYTES = 4096


def verify_and_maybe_upgrade(
    password: str, stored: str
) -> tuple[bool, str | None]:
    try:
        if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
            return False, None

        tag, iterations_text, salt_text, hash_text = stored.split("$")
        if tag != ALGORITHM_TAG or not iterations_text.isascii():
            return False, None
        if not iterations_text.isdecimal():
            return False, None

        iterations = int(iterations_text)
        if not (MIN_SUPPORTED_ITERATIONS <= iterations <= MAX_SUPPORTED_ITERATIONS):
            return False, None

        salt = _unb64(salt_text)
        expected = _unb64(hash_text)
        if not (16 <= len(salt) <= 64 and len(expected) == DK_BYTES):
            return False, None

        actual = _derive(password, salt, iterations)
        if not hmac.compare_digest(actual, expected):
            return False, None

        # Chỉ rehash mật khẩu vừa xác minh thành công.
        if iterations < CURRENT_ITERATIONS:
            return True, create_password_hash(password)
        return True, None

    except (ValueError, UnicodeError, TypeError):
        # Cấu trúc bản ghi hoặc mật khẩu không hợp lệ.
        return False, None
```

Khi hàm trả về `(True, new_hash)` với `new_hash` khác `None`, backend cần lưu hash mới **bằng cập nhật có điều kiện** (hash hiện tại vẫn là hash vừa xác minh) hoặc trong transaction phù hợp để tránh ghi đè một thay đổi mật khẩu đồng thời.

Ví dụ nhỏ:

```python
stored_a = create_password_hash("MatKhauDemo-Rieng-Cho-ViDu!")
stored_b = create_password_hash("MatKhauDemo-Rieng-Cho-ViDu!")

assert stored_a != stored_b  # Salt mỗi lần tạo được sinh ngẫu nhiên
assert verify_and_maybe_upgrade("MatKhauDemo-Rieng-Cho-ViDu!", stored_a)[0]
assert not verify_and_maybe_upgrade("chuoi-sai", stored_a)[0]
```

**Giới hạn quan trọng của mẫu:** ví dụ chỉ xử lý một định dạng PBKDF2-HMAC-SHA256 và giới hạn metadata minh họa. Nếu hệ thống có hash cũ dùng thuật toán khác, iteration count thấp hơn, salt ngắn hơn hoặc Unicode normalization khác, cần bộ xác minh tương thích được kiểm soát riêng. Không thay đổi quy tắc kiểm tra cũ mà chưa có kế hoạch để tránh khóa người dùng. Mẫu cũng chưa có DB, MFA, session, giới hạn đăng nhập, reset token hoặc đường kiểm tra mật khẩu bị lộ.

### 6.3. Vì sao sử dụng `compare_digest`?

Khi đối chiếu kết quả dẫn xuất, `hmac.compare_digest(actual, expected)` giúp tránh một số khác biệt thời gian do so sánh byte theo từng phần. Nhưng **không được coi đây là toàn bộ biện pháp chống timing attack**: thời gian xử lý API còn có thể khác nhau khi tài khoản tồn tại hoặc không tồn tại, khi metadata lỗi, khi hash có iterations khác nhau. Cần thiết kế phản hồi đăng nhập chung, hạn chế lộ thông tin và đo luồng end-to-end.

## 7. Chọn iterations theo benchmark và kiểm soát tải

Vì `iterations` ảnh hưởng trực tiếp chi phí CPU, tham số này phải được chọn cùng với ngân sách tài nguyên của **server xác thực**.

### 7.1. Quy trình đo trên môi trường gần production

1. **Tham khảo hướng dẫn đang được duy trì** (ví dụ OWASP và chính sách an toàn nội bộ) để xác định mức sàn phù hợp trước khi chạy benchmark.
2. Đo thời gian `hashlib.pbkdf2_hmac("sha256", ...)` ở vài iteration count trên CPU và runtime thực sẽ triển khai.
3. Đo **nhiều phép xác minh đồng thời**: độ trễ p50/p95/p99, CPU, RAM, hàng đợi, số lần verify/giây và timeout.
4. Thử tình huống bot gửi nhiều lần đăng nhập sai; áp dụng rate limit, hạn chế số phép KDF chạy đồng thời và cơ chế chống cạn tài nguyên.
5. Chốt cấu hình có thể vận hành ổn định, theo dõi hash legacy và xây lộ trình tăng iterations/thuật toán khi phần cứng, rủi ro hoặc khuyến nghị thay đổi.

Không có mốc thời gian `100 ms` hoặc `1 giây` nào luôn đúng. Số vòng lặp tăng có thể giảm tốc độ dò mật khẩu ngoại tuyến, nhưng cũng khiến máy chủ tốn CPU ở **mỗi** yêu cầu đăng nhập.

### 7.2. Đo iterations bằng Python

```python
from statistics import median
from time import perf_counter

import hashlib
import secrets


def measure_iterations(count: int, repetitions: int = 5) -> float:
    salt = secrets.token_bytes(16)
    password = b"benchmark-only-not-a-real-password"
    elapsed_ms = []

    for _ in range(repetitions):
        start = perf_counter()
        hashlib.pbkdf2_hmac(
            "sha256", password, salt, count, dklen=32
        )
        elapsed_ms.append((perf_counter() - start) * 1000)

    return median(elapsed_ms)


for count in (200_000, 400_000, 600_000):
    print(count, measure_iterations(count), "ms (median)")
```

Code trên **không đưa ra kết quả chuẩn** cho mọi máy, không đo được trực tiếp năng lực của kẻ tấn công và chưa thể hiện tải đồng thời. Hãy bổ sung đo số yêu cầu đồng thời, đặc biệt khi có nhiều công việc KDF cùng chạy trên một nút.

### 7.3. Phòng chống DoS và lạm dụng tham số

Đường verify không nên nhận tùy ý `iterations`, `dkLen`, tên thuật toán hoặc định dạng hash do client cung cấp. Chỉ đọc metadata từ dữ liệu tài khoản được server quản lý, xác minh theo danh sách thuật toán và cấu hình **đã từng phát hành**, áp dụng giới hạn trên có chủ đích.

Việc tăng iterations **không thay thế** giới hạn số lượt thử đăng nhập. Nếu bot gửi hàng nghìn request, mỗi request đều phải thực hiện nhiều vòng HMAC thì hệ thống có thể bị cạn CPU. Nên dùng rate limit theo nhiều tín hiệu, hàng đợi giới hạn, quota đồng thời và giám sát. Không giải quyết quá tải bằng cách âm thầm **giảm iterations** khi xác minh mật khẩu.

## 8. Nâng cấp hash và chuyển đổi thuật toán

Một dịch vụ có thể cần nâng `iterations` khi khả năng tính toán tăng hoặc khi hướng dẫn mới nâng mức tối thiểu. Các hash cũ không tự chuyển sang cấu hình mới chỉ vì ứng dụng đã đổi biến môi trường.

### 8.1. Rehash khi đăng nhập đúng

```mermaid
flowchart TD
    A["Người dùng nhập mật khẩu"] --> B["Xác định thuật toán/iterations của hash cũ"]
    B --> C["Verify với salt và tham số lịch sử"]
    C --> D{"Mật khẩu khớp?"}
    D -->|Không| E["Từ chối và giới hạn thử"]
    D -->|Có| F{"Hash cần nâng cấp?"}
    F -->|Có| G["Tạo hash mới từ mật khẩu vừa được xác minh"]
    G --> H["Salt mới + iterations/thuật toán hiện tại"]
    H --> I["Cập nhật có điều kiện để tránh ghi đè"]
    F -->|Không| J["Giữ hash hiện tại"]
    I --> K["Tiếp tục MFA/session"]
    J --> K
```

Ví dụ hệ thống cũ dùng 200.000 iterations, cấu hình mới dùng 600.000. Cách làm đúng là:

1. Xác minh mật khẩu theo **200.000 vòng** và salt đã lưu.
2. Sau khi mật khẩu được xác minh đúng, tính PBKDF2 mới **600.000 vòng với salt ngẫu nhiên mới**.
3. Lưu hash và metadata mới bằng cập nhật an toàn.

Không thể lấy kết quả PBKDF2 cũ rồi chỉ «chạy thêm 400.000 vòng HMAC» để tạo kết quả tương đương PBKDF2 chuẩn với 600.000 vòng. Do PBKDF2 XOR các giá trị trung gian, **verifier cũ không đủ để tái tạo verifier mới** khi không biết mật khẩu gốc.

### 8.2. Di chuyển từ PBKDF2 sang Argon2id

Khi tổ chức có thể triển khai memory-hard password hashing hiện đại, có thể chuyển dần sang Argon2id. Hệ thống vẫn phải nhận biết hash cũ theo **định dạng/metadata đáng tin**, verify đúng bằng PBKDF2-HMAC-SHA256, rồi tạo hash Argon2id mới sau khi đăng nhập hợp lệ.

Với tài khoản không đăng nhập trong thời gian dài, có thể cần yêu cầu đặt lại mật khẩu theo chính sách. Quy trình reset sử dụng token ngẫu nhiên một lần, thời hạn ngắn và kênh đã được xác minh; **không** gửi lại mật khẩu cũ.

Đừng giảm bảo mật khi di chuyển: thay PBKDF2 iterations cao bằng Argon2id có tham số bộ nhớ quá thấp mà không đánh giá hiệu quả có thể không đạt mục tiêu. Hãy benchmark các thuật toán theo ngân sách CPU/RAM, tải đồng thời và khả năng chống dò đoán ngoại tuyến.

### 8.3. Pepper có thay thế iterations không?

**Không.** Pepper là secret tùy chọn nằm ngoài database, giúp tạo rào cản khi chỉ có hash bị lộ mà secret vẫn an toàn. Pepper đòi hỏi quản lý khóa, kiểm soát quyền sử dụng và kế hoạch thay đổi/mất khóa. Nếu pepper bị lộ cùng database, PBKDF2 vẫn cần đủ iterations và người dùng vẫn cần mật khẩu khó đoán. Salt riêng cũng không thể bỏ đi.

## 9. PBKDF2-HMAC-SHA256 trong toàn bộ luồng đăng nhập

Password hashing là một phần của hệ thống xác thực, không phải toàn bộ lớp an toàn.

| Giai đoạn | Việc cần làm | Sai lầm cần tránh |
| --- | --- | --- |
| **Đăng ký** | Kiểm tra mật khẩu mới đủ dài, không phổ biến/đã lộ; tạo salt CSPRNG; hash với iterations hiện tại | Lưu `SHA256(password)` vì nhanh hoặc lưu mật khẩu rõ |
| **Đăng nhập** | Xác minh với thuật toán, salt, iterations đã lưu; so khớp an toàn; rate limit | Tin cấu hình iterations do client gửi; tiết lộ email nào có tài khoản |
| **MFA/session** | Yêu cầu yếu tố bổ sung phù hợp; cấp session và bảo vệ refresh token | Coi mật khẩu đúng là đủ bỏ qua các yếu tố xác thực khác |
| **Đổi mật khẩu** | Xác thực lại khi cần; hash mật khẩu mới với salt mới và cấu hình hiện hành; cân nhắc thu hồi phiên | Chỉ chỉnh iterations trong bản ghi cũ |
| **Quên mật khẩu** | Token reset ngẫu nhiên một lần, hạn ngắn, kênh đã xác minh; đặt hash mới | Cố «giải mã» PBKDF2 hoặc tự động gỡ MFA |
| **Database bị lộ** | Đánh giá thuật toán, iterations, chất lượng mật khẩu, mức ảnh hưởng; ứng phó sự cố | Cho rằng salt hoặc số vòng rất cao khiến mật khẩu yếu không thể bị đoán |
| **Nâng cấp** | Verify đúng cấu hình lịch sử, rehash khi đã biết mật khẩu hợp lệ, theo dõi hash còn cũ | Đổi thuật toán trong metadata mà không dẫn xuất lại từ mật khẩu |

**Online vs offline:** rate limit và kiểm soát đăng nhập hạn chế số lần gọi API; chúng **không trực tiếp giới hạn** chương trình của kẻ tấn công đang thử PBKDF2 trên bản sao database. Ngược lại, PBKDF2 với iterations lớn làm mỗi lần xác minh tốn CPU nhưng không thay thế MFA, bảo vệ chống phishing, session và reset token.

### Những lỗi triển khai nên kiểm thử

- Hai tài khoản có cùng mật khẩu nhưng salt khác phải cho verifier khác nhau.
- Mật khẩu đúng phải xác minh thành công với metadata lịch sử; mật khẩu sai phải thất bại.
- Thay đổi một byte verifier hoặc salt làm xác minh thất bại.
- Đầu vào Unicode và khoảng trắng phải được xử lý nhất quán; không `trim()` mật khẩu.
- `iterations=0`, số âm, quá lớn, định dạng Base64 sai, thuật toán không hỗ trợ phải bị từ chối an toàn.
- Dữ liệu lỗi không được làm ứng dụng ngốn CPU vô hạn hoặc ghi lại mật khẩu.
- Rehash chỉ xảy ra sau xác minh thành công, không ghi đè đổi mật khẩu đồng thời.
- Đăng nhập sai nhiều lần bị điều tiết, không rò thông tin người dùng tồn tại hay không.
- Đổi hoặc reset mật khẩu không tự bỏ qua MFA, không để session cũ tồn tại trái chính sách.

## 10. Tình huống và câu hỏi tự kiểm tra

Một nền tảng học tập có 100.000 tài khoản. Dịch vụ dùng `PBKDF2-HMAC-SHA256` với salt 16 byte độc lập và `iterations=100000`. Đội phát triển đề xuất tăng lên `600000` vì database backup từng bị cấu hình sai quyền đọc. Một người khác cho rằng chỉ cần thêm pepper là đủ; bộ phận vận hành lo CPU tăng quá tải ở giờ đăng nhập cao điểm.

### Phân tích hướng giải quyết

1. **Đánh giá sự cố dữ liệu:** xác định database có thực sự bị truy cập trái phép hay chưa, phạm vi hash bị lộ, rủi ro mật khẩu đã bị đoán và biện pháp thông báo/reset cần thiết. Tăng iterations không «thu hồi» mật khẩu đã bị kẻ tấn công biết.
2. **Xem xét cấu hình hiện hành:** đối chiếu khuyến nghị được duy trì, đo thời gian một phép hash và tải đồng thời khi tăng iterations; lựa chọn cấu hình phù hợp thực tế.
3. **Bảo vệ vận hành:** áp dụng quota login, giới hạn concurrency và giám sát CPU. Không âm thầm giảm iterations khi máy chủ bận.
4. **Lộ trình nâng cấp:** giữ verifier cũ với iterations lịch sử; sau khi verify hợp lệ thì rehash bằng salt mới và iterations hiện hành. Với tài khoản không đăng nhập lâu ngày, cân nhắc reset.
5. **Đánh giá thuật toán tương lai:** nếu môi trường không buộc duy trì PBKDF2, cân nhắc chuyển dần sang Argon2id để có memory hardness; nếu cần dùng PBKDF2 vì tiêu chuẩn và tương thích, chú trọng số vòng và kiểm soát nhiều lớp.
6. **Pepper là lớp tùy chọn:** chỉ có ý nghĩa khi secret thực sự được bảo vệ ngoài database và có quy trình quản lý/luân chuyển; không thay thế salt và iterations.

### Câu hỏi tự kiểm tra

1. Vì sao `SHA256(salt || password)` không tương đương `PBKDF2-HMAC-SHA256` dù cả hai có thể dùng SHA-256?
2. Trong công thức PBKDF2, salt nằm ở đâu và `U2` phụ thuộc vào `U1` như thế nào?
3. Tăng `iterations` từ 100.000 lên 600.000 tăng công việc HMAC tương đối ra sao, và vì sao độ trễ thực tế không được coi là một hằng số phổ quát?
4. Vì sao PBKDF2 không có memory hardness tương tự Argon2id/scrypt, dù rất nhiều vòng HMAC?
5. Salt có phải giữ bí mật không? Vì sao hai tài khoản có cùng mật khẩu nên dùng salt riêng?
6. Vì sao phải lưu PRF, iterations và salt trong metadata của password hash?
7. Có thể nâng cấp hash PBKDF2 chỉ bằng cách sửa số vòng lặp trong chuỗi đã lưu không?
8. Khi tăng iterations, máy chủ cần kiểm tra những nguy cơ hiệu năng và DoS nào?
9. Khi nào PBKDF2-HMAC-SHA256 là lựa chọn phù hợp hơn về tương thích, và điều kiện gì cần thêm để triển khai theo các yêu cầu FIPS cụ thể?
10. Vì sao một hệ thống có PBKDF2 mạnh vẫn cần MFA, rate limit, cơ chế khôi phục và quản lý session?

**Ghi nhớ:** PBKDF2-HMAC-SHA256 dùng HMAC-SHA256 lặp lại để tăng **CPU cost mỗi lần đoán mật khẩu**, kết hợp **salt ngẫu nhiên riêng** và tham số iterations được lưu cùng verifier. Thuật toán được tiêu chuẩn hóa và tương thích rộng, nhưng **không memory-hard**; trong hệ thống mới, Argon2id thường là lựa chọn ưu tiên nếu phù hợp. Để dùng PBKDF2 an toàn, cần chọn iterations từ hướng dẫn cập nhật và benchmark, xử lý đầu vào nhất quán, kiểm soát tải, rehash sau khi đăng nhập đúng và bảo vệ luồng xác thực đầy đủ.

### Tài liệu tham khảo

- IETF, [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018.html) — định nghĩa PBKDF2, cấu trúc `U_j`/`T_i` và các tham số.
- NIST, [SP 800-132 — Recommendation for Password-Based Key Derivation](https://csrc.nist.gov/pubs/sp/800/132/final) — nguyên tắc PBKDF và cách chọn tham số cho mục tiêu dẫn xuất khóa; cần đối chiếu phạm vi áp dụng.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — hướng dẫn lưu mật khẩu, PBKDF2-HMAC-SHA256, salt, work factor và Argon2id.
- Python, [`hashlib.pbkdf2_hmac()` documentation](https://docs.python.org/3/library/hashlib.html#hashlib.pbkdf2_hmac) — API PBKDF2 trong thư viện chuẩn.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — hướng dẫn xác thực, mật khẩu và các biện pháp phòng vệ bổ sung.
