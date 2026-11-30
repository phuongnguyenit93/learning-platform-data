# Iteration count trong PBKDF2

## 1. Iteration count là gì và vì sao quan trọng?

**PBKDF2** (*Password-Based Key Derivation Function 2*) là hàm dẫn xuất khóa từ mật khẩu được đặc tả trong PKCS #5 (RFC 8018). PBKDF2 kết hợp mật khẩu, **salt**, một hàm giả ngẫu nhiên (*pseudorandom function*, PRF) như HMAC-SHA-256, cùng một tham số **iteration count** (số vòng lặp, ký hiệu `c`) để tạo khóa dẫn xuất. Khi dùng để lưu mật khẩu, một giá trị `c` đủ lớn khiến **mỗi lần thử đoán một mật khẩu tốn nhiều công việc tính toán hơn**.

Trong chương **PBKDF2** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chúng ta học cách lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt và PBKDF2, đồng thời thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.

Iteration count chính là một **nút điều chỉnh chi phí**: tăng số vòng khiến kẻ tấn công có bản sao password hash tốn tài nguyên hơn khi kiểm tra ứng viên, nhưng server cũng phải trả chi phí tương tự khi người dùng đăng nhập. Chọn `c` quá thấp làm tấn công rẻ; chọn quá cao có thể gây quá tải CPU và DoS.

Sau bài học, bạn có thể:

1. Giải thích `c` đếm số lần PRF nào và tác động thế nào đến tổng công việc.
2. Phân biệt iteration count với salt, độ dài khóa dẫn xuất và entropy mật khẩu.
3. Chọn số vòng bằng hướng dẫn được phê duyệt và **benchmark hạ tầng thực tế**.
4. Lưu số vòng cùng hash để xác minh được bản ghi cũ và nâng cấp có kiểm soát.
5. Nhận diện giới hạn của PBKDF2 trước tấn công ngoại tuyến, tấn công API và các sự cố vận hành.

> **Nguyên tắc cốt lõi:** Tăng iteration count **tăng chi phí kiểm tra một ứng viên**, không tự làm mật khẩu yếu trở thành bí mật khó đoán và không thay thế MFA hay rate limiting.

## 2. PBKDF2 tính toán theo iteration count ra sao?

### 2.1. Các thành phần đầu vào

```text
DK = PBKDF2(
    PRF        = HMAC-SHA-256,
    password   = P,
    salt       = S,
    iterations = c,
    dkLen      = 32 bytes
)
```

| Thành phần | Ý nghĩa | Lưu ý triển khai |
| --- | --- | --- |
| `P` | Mật khẩu sau khi chuyển thành byte theo một chính sách nhất quán | Là bí mật người dùng; không lưu/ghi log dạng rõ |
| `S` | Salt ngẫu nhiên riêng cho mỗi bản hash | Có thể công khai trong DB, nhưng phải được sinh bằng CSPRNG |
| `PRF` | Hàm giả ngẫu nhiên như HMAC-SHA-256 | Tên thuật toán phải được lưu cùng verifier hoặc nhận diện rõ từ format |
| `c` | Số vòng PRF **trên mỗi khối đầu ra** | Phải là số nguyên dương, có ngưỡng kiểm soát tài nguyên |
| `dkLen` | Chiều dài khóa dẫn xuất yêu cầu | Không phải số bit entropy mật khẩu |
| `DK` | Kết quả dẫn xuất dùng để xác minh | Bảo vệ DB vì kẻ tấn công có thể thử đoán ngoại tuyến nếu lấy được |

PBKDF2 là KDF, **không phải mã hóa có khóa giải mã ngược mật khẩu**. Khi người dùng quên mật khẩu, hệ thống phải cung cấp luồng reset an toàn, không “giải mã” verifier.

### 2.2. Công thức một khối đầu ra

Trong PBKDF2 theo RFC 8018, đối với khối có chỉ số `i`:

```text
U_1 = PRF(P, S || INT_32_BE(i))
U_2 = PRF(P, U_1)
U_3 = PRF(P, U_2)
...
U_c = PRF(P, U_(c-1))

T_i = U_1 XOR U_2 XOR ... XOR U_c
```

`INT_32_BE(i)` là số nguyên chỉ số khối biểu diễn bằng 4 byte big-endian. Phép XOR tạo `T_i`; các khối được nối lại rồi cắt đến `dkLen`. **Mỗi khối cần đúng `c` lời gọi PRF** theo cấu trúc thuật toán.

Với HMAC-SHA-256, mỗi khối đầu ra có `hLen = 32 byte`. Số khối và số phép PRF tương ứng:

```text
blocks    = ceil(dkLen / hLen)
PRF_calls = c × blocks
```

**Ví dụ A:** `c=600000`, `dkLen=32`, HMAC-SHA-256: một khối, **600.000 lời gọi PRF**.

**Ví dụ B:** vẫn `c=600000`, `dkLen=64`: hai khối, **1.200.000 lời gọi PRF**.

Đây là **số lời gọi PRF**, không phải số mili giây, số byte RAM phải cấp hay số bit an toàn. Thời gian thực còn tùy thuật toán HMAC, triển khai thư viện, CPU và tải đồng thời. Đừng nhầm `c` với `t` của Argon2id, `N` của scrypt hoặc cost dạng số mũ của bcrypt.

### 2.3. Tại sao dùng nhiều vòng HMAC?

Một phép hash nhanh như SHA-256 trực tiếp trên mật khẩu cho phép kẻ tấn công thử lượng lớn ứng viên khi có DB. PBKDF2 yêu cầu lặp PRF để làm mỗi ứng viên tốn thêm CPU, tạo bất lợi kinh tế cho việc dò đoán hàng loạt.

Tuy nhiên PBKDF2 **không được thiết kế memory-hard** như Argon2id hoặc scrypt. GPU và phần cứng chuyên dụng vẫn có thể chạy nhiều thử nghiệm song song. Iteration count làm chậm các lần thử, **không bảo đảm chống phần cứng mạnh** và không sửa được mật khẩu phổ biến như `123456`.

## 3. Tăng iteration count làm chi phí thay đổi thế nào?

Nếu giữ nguyên PRF, `dkLen`, thư viện và môi trường, phần công việc PBKDF2 chủ đạo tăng gần **tuyến tính** với `c`.

| Iteration count | PRF calls với HMAC-SHA-256, `dkLen=32` | So với 100.000 vòng |
| ---: | ---: | ---: |
| 100.000 | 100.000 | 1 lần |
| 300.000 | 300.000 | 3 lần |
| 600.000 | 600.000 | 6 lần |
| 900.000 | 900.000 | 9 lần |
| 1.200.000 | 1.200.000 | 12 lần |

Tăng từ 300.000 lên 600.000 vòng **gấp đôi số phép PRF**. Tăng từ 300.000 lên 900.000 vòng **gấp ba**. Đây chỉ là tỷ lệ công việc theo mô hình, không phải phép đo độ trễ p95 hay p99.

### Ví dụ độ trễ giả định

Giả sử trên **một máy cụ thể**, PBKDF2-HMAC-SHA-256 với 300.000 vòng cần khoảng 100 ms CPU tương đương. Với 600.000 vòng, phần xử lý PRF có thể cần gần gấp đôi; **200 ms chỉ là ước tính minh họa**, chưa phải kết quả benchmark.

Nếu có 50 lượt xác minh đồng thời, mỗi lượt tiêu thụ xấp xỉ 200 ms CPU, tổng công việc vào khoảng `50 × 0,2 = 10 giây-CPU`. Con số đó không đồng nghĩa mỗi request chờ đúng 10 giây: CPU core, hàng đợi, scheduler và mức sử dụng tài nguyên quyết định độ trễ thực tế.

**Đánh đổi:** tăng `c` làm kẻ tấn công ngoại tuyến tốn nhiều chi phí hơn, nhưng đồng thời tăng chi phí xác minh của **người dùng hợp lệ và những request đăng nhập sai**.

## 4. Đối chiếu với mô hình đe dọa

| Tình huống | Kẻ tấn công có gì? | Iteration count giúp gì? | Kiểm soát khác cần thiết |
| --- | --- | --- | --- |
| Dò đoán **ngoại tuyến** | Hash, salt và metadata DB đã bị sao chép | Tăng chi phí PBKDF2 **mỗi ứng viên** | Mật khẩu khó đoán, salt riêng, bảo vệ DB/backup; cân nhắc KDF memory-hard |
| Dò đoán **trực tuyến** | API login đang hoạt động | Không phải rào cản chính; bản thân server phải chạy KDF | Rate limiting, concurrency limit, chống credential stuffing, MFA |
| **Credential stuffing** | Mật khẩu rõ bị lộ từ nơi khác | Không chặn được việc nhập mật khẩu đúng | Mật khẩu duy nhất, blocklist mật khẩu lộ, MFA/passkeys |
| **Phishing** | Người dùng cung cấp bí mật cho trang giả | Không ngăn bị lừa lấy mật khẩu/phiên | Xác thực chống phishing, quản lý phiên, bảo vệ thiết bị |
| **DoS** qua login | Đối phương gửi nhiều request | `c` cao có thể **làm server quá tải** | Điều tiết request, giới hạn tác vụ KDF, giám sát và cơ chế phục hồi |

Salt ngẫu nhiên riêng cho từng hash làm các kết quả khác nhau và ngăn sử dụng chung phép tính/tập hash tính sẵn giữa các salt. **Salt công khai không bổ sung entropy bí mật vào mật khẩu**. Nếu kẻ tấn công lấy hash, họ cũng thường biết `c` và salt; họ vẫn có thể thử từng mật khẩu yếu.

**Pepper** là khóa bí mật bổ sung *tùy chọn*, nếu dùng phải được giữ ngoài DB với kế hoạch luân chuyển/khôi phục. Pepper không thay thế salt, iteration count, mật khẩu khó đoán hoặc MFA.

## 5. Chọn iteration count cho hệ thống thực tế

### 5.1. Không có một con số đúng cho mọi ứng dụng và mọi năm

Các hướng dẫn từ OWASP, NIST, tiêu chuẩn nội bộ hoặc yêu cầu compliance có thể quy định con số hoặc phương pháp chọn tham số khác nhau theo **PRF và bối cảnh**. Các mức iteration cần được rà soát định kỳ vì phần cứng và khả năng tấn công thay đổi.

Trong mã ví dụ ở dưới, `600000` là **tham số minh họa để thực hành**, không phải lời khẳng định mọi dịch vụ hay mọi phiên bản hướng dẫn hiện hành đều phải dùng đúng con số đó. Trước triển khai, kiểm tra tiêu chuẩn áp dụng và benchmark thật; nếu cần tuân thủ, xét cả **mô-đun mật mã và thư viện được phê duyệt**, không chỉ cách viết tên PBKDF2.

### 5.2. Quy trình chọn số vòng

1. **Xác định mục tiêu:** loại dịch vụ, rủi ro lộ DB, số lượt đăng nhập cao điểm, số node/pod, CPU khả dụng, SLA và nghĩa vụ tuân thủ.
2. **Khóa thông số thuật toán:** chọn chính xác `PBKDF2-HMAC-SHA-256` (hoặc PRF được duyệt), salt length, `dkLen`, cách mã hóa mật khẩu và format lưu.
3. **Chọn mức iteration khởi điểm** từ tài liệu hướng dẫn còn hiệu lực; không dùng vòng lặp bằng 1 hoặc con số tùy tiện cho production.
4. **Benchmark trên môi trường gần production:** đo nhiều lượt hash và verify; thu p50/p95/p99, CPU, throughput và queue length.
5. **Kiểm thử tải đồng thời:** mô phỏng tấn công login, các đợt tải bất thường và mất một node; đặt giới hạn số tác vụ KDF chạy song song.
6. **Chọn điểm cân bằng:** gây tốn chi phí cho dò đoán ngoại tuyến nhưng giữ được trải nghiệm đăng nhập và khả năng sẵn sàng.
7. **Ghi lại quyết định:** thuật toán, số vòng, thư viện/phiên bản, dữ liệu benchmark, người phê duyệt và mốc rà soát.

Không lấy một phép đo trên laptop cá nhân để ước lượng toàn cụm; cũng không chỉ benchmark luồng đăng ký mà bỏ qua **lượng xác minh sai** có thể tăng đột biến.

### 5.3. Khi có yêu cầu FIPS hay tiêu chuẩn cụ thể

PBKDF2-HMAC xuất hiện trong nhiều môi trường cần tương thích hoặc tuân thủ. Nhưng một triển khai **không tự động đạt FIPS chỉ vì gọi PBKDF2**: còn phải đánh giá phiên bản chuẩn áp dụng, thư viện/mô-đun mật mã được chứng nhận hay phê duyệt, chế độ vận hành và cấu hình của hệ thống.

Trong hệ thống mới không bị ràng buộc như vậy, **Argon2id** thường được ưu tiên vì cho phép điều chỉnh chi phí **bộ nhớ** cùng thời gian. Nếu phải dùng PBKDF2, cần bảo đảm mức iteration, salt và các lớp bảo vệ khác đáp ứng mục tiêu, thay vì coi số vòng là tuyến phòng thủ duy nhất.

## 6. Lưu iteration count trong password verifier

Một bản ghi PBKDF2 phải chứa hoặc tham chiếu chắc chắn đến:

- KDF/PRF (ví dụ `pbkdf2_sha256`).
- Iteration count `c` được dùng khi tạo hash.
- Salt ngẫu nhiên riêng của bản hash.
- Derived key / verifier và thông tin định dạng đủ để xác định `dkLen`.
- Phiên bản quy tắc mã hóa mật khẩu nếu hệ thống đã thay đổi cách xử lý đầu vào qua thời gian.

Ví dụ **định dạng ứng dụng tự định nghĩa để minh họa** — **không phải định dạng PHC phổ quát của PBKDF2**:

```text
pbkdf2_sha256$600000$<salt-base64>$<derived-key-base64>
```

Base64 chỉ là cách biểu diễn byte, **không mã hóa bí mật**. Tốt hơn nên dùng định dạng đã được thư viện/framework hỗ trợ nếu có. Dù có salt và số vòng, hash vẫn là dữ liệu nhạy cảm, cần bảo vệ DB/backup và không đưa lên API response hoặc log.

Giả sử tài khoản A lưu `c=200000`, nhưng chính sách tạo hash mới đã thành `c=600000`. Khi A đăng nhập phải **xác minh theo 200.000 vòng đã lưu**, rồi mới tạo hash mới với số vòng hiện hành nếu mật khẩu đúng. **Không thể nâng cấp bằng cách sửa chữ số trong DB**: đầu ra cũ được tính bằng cost cũ.

### Luồng xác minh và nâng cấp

```mermaid
flowchart TD
    A["Đăng nhập: người dùng nhập mật khẩu"] --> B["Đọc thuật toán, c, salt và verifier"]
    B --> C["Kiểm tra format và giới hạn chi phí"]
    C --> D{"Có hỗ trợ bản ghi?"}
    D -- "Không" --> E["Từ chối an toàn và ghi metric không chứa bí mật"]
    D -- "Có" --> F["Tính PBKDF2 theo c và salt đã lưu"]
    F --> G{"So sánh an toàn thành công?"}
    G -- "Không" --> H["Từ chối và giới hạn lượt thử"]
    G -- "Có" --> I{"Thấp hơn cost hiện hành?"}
    I -- "Có" --> J["Salt mới + hash mới với c hiện hành"]
    J --> K["Cập nhật có điều kiện, không ghi đè đổi mật khẩu"]
    I -- "Không" --> L["Kiểm tra MFA/trạng thái tài khoản và cấp phiên"]
    K --> L
```

Khả năng **xác minh hash cũ** và **tạo hash mới** là hai thao tác khác nhau. Khi đổi cost hoặc thuật toán, phải duy trì verifier cũ theo chính sách trong giai đoạn chuyển đổi; không có cách chuyển từ `DK` cũ sang `DK` mới của mật khẩu gốc nếu không biết mật khẩu đó.

## 7. Thực hành Python: PBKDF2-HMAC-SHA-256

Python cung cấp `hashlib.pbkdf2_hmac`. Ví dụ dưới dùng metadata rõ ràng, salt ngẫu nhiên, kiểm tra giới hạn iteration và so sánh byte bằng `hmac.compare_digest`. Đây là **mã minh họa lõi hash/verify**, chưa có luồng đăng nhập production hoàn chỉnh.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

SCHEME = "pbkdf2_sha256"
CURRENT_ITERATIONS = 600_000   # Minh họa, phải benchmark và đối chiếu chuẩn.
MIN_SUPPORTED_ITERATIONS = 100_000  # Dải hash legacy được phê duyệt (ví dụ).
MAX_SUPPORTED_ITERATIONS = 2_000_000  # Ngăn bản ghi bất thường gây DoS.
SALT_LEN = 16
DK_LEN = 32


def password_bytes(password: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("Mật khẩu cần là chuỗi")
    # Không trim, lowercase hoặc cắt mật khẩu.
    return password.encode("utf-8")


def derive(password: str, salt: bytes, count: int) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes(password),
        salt,
        count,
        dklen=DK_LEN,
    )


def create_hash(password: str) -> str:
    salt = secrets.token_bytes(SALT_LEN)
    result = derive(password, salt, CURRENT_ITERATIONS)
    salt_b64 = base64.b64encode(salt).decode("ascii")
    result_b64 = base64.b64encode(result).decode("ascii")
    # Format minh họa: scheme$iterations$salt$derived_key
    return "$".join((SCHEME, str(CURRENT_ITERATIONS), salt_b64, result_b64))


def parse_hash(stored: str):
    if not isinstance(stored, str) or len(stored) > 256:
        return None
    parts = stored.split("$")
    if len(parts) != 4 or parts[0] != SCHEME:
        return None
    count_text = parts[1]
    if not count_text.isascii() or not count_text.isdigit():
        return None
    if len(count_text) > 9:
        return None
    count = int(count_text)
    if not MIN_SUPPORTED_ITERATIONS <= count <= MAX_SUPPORTED_ITERATIONS:
        return None

    try:
        salt = base64.b64decode(parts[2], validate=True)
        expected = base64.b64decode(parts[3], validate=True)
    except (ValueError, binascii.Error):
        return None
    if len(salt) != SALT_LEN or len(expected) != DK_LEN:
        return None
    return count, salt, expected


def verify_and_plan_upgrade(stored: str, candidate: str):
    parsed = parse_hash(stored)
    if parsed is None:
        return False, None
    count, salt, expected = parsed
    try:
        actual = derive(candidate, salt, count)
    except (TypeError, UnicodeError):
        return False, None
    if not hmac.compare_digest(actual, expected):
        return False, None

    # Chỉ nâng iteration count sau khi mật khẩu vừa verify thành công.
    if count < CURRENT_ITERATIONS:
        return True, create_hash(candidate)
    return True, None
```

### 7.1. Cách hiểu đúng ví dụ

1. `secrets.token_bytes(16)` sinh salt ngẫu nhiên mới **cho mỗi lần tạo hash**. Salt được lưu cùng verifier.
2. `hashlib.pbkdf2_hmac` do thư viện triển khai; **đừng tự viết PBKDF2/HMAC/XOR** cho production.
3. `hmac.compare_digest` hạn chế lộ thông tin về vị trí byte sai khi so hai byte string cùng chiều dài; nó **không xóa mọi khác biệt thời gian của toàn API**.
4. `MIN_SUPPORTED_ITERATIONS` và `MAX_SUPPORTED_ITERATIONS` là **ngưỡng minh họa**. Hệ thống thật phải kiểm kê cost của hash cũ trước khi đặt ngưỡng: không vô tình khóa tài khoản hợp lệ có `c` thấp hơn.
5. `count` lấy từ **metadata do server quản lý**, không lấy từ request của client. Parser vẫn giới hạn chiều dài và cost vì bản ghi hỏng hoặc bị sửa không được phép chiếm CPU vô hạn.
6. Nếu chuyển PRF, `dkLen`, salt length hoặc quy tắc Unicode, cần một scheme/verifier tương ứng và test legacy, không diễn giải mọi hash cũ bằng quy tắc mới.
7. Giới hạn kích thước đầu vào, tần suất thử và số phép KDF đồng thời phải nằm ở lớp API; lỗi không tồn tại tài khoản và sai mật khẩu không nên làm lộ danh sách tài khoản.

### 7.2. Kiểm tra tính chất của salt và verify

```python
sample = "Mat-khau-minh-hoa-khong-dung-that"
record_a = create_hash(sample)
record_b = create_hash(sample)

assert record_a != record_b   # Salt mới, xác suất trùng cực nhỏ.
assert verify_and_plan_upgrade(record_a, sample)[0]
assert verify_and_plan_upgrade(record_b, sample)[0]
assert not verify_and_plan_upgrade(record_a, "sai-mat-khau")[0]
```

Hai bản hash khác nhau là hành vi mong muốn vì salt khác nhau, không có nghĩa mật khẩu tự thay đổi hay tăng độ mạnh. Chỉ dùng mật khẩu giả trong kiểm thử; không in hash/mật khẩu thật vào log.

### 7.3. Benchmark tại môi trường thử nghiệm

```python
import hashlib
import statistics
import time

sample_password = b"benchmark-only-no-real-password"
sample_salt = b"example-salt-001"  # Chỉ dùng cố định trong benchmark.

for count in (200_000, 400_000, 600_000, 900_000):
    times_ms = []
    for _ in range(5):
        start = time.perf_counter()
        hashlib.pbkdf2_hmac(
            "sha256",
            sample_password,
            sample_salt,
            iterations=count,
            dklen=32,
        )
        times_ms.append((time.perf_counter() - start) * 1000)
    print(count, round(statistics.median(times_ms), 1), "ms")
```

**Lưu ý:** salt cố định trong đoạn benchmark **không phải cách tạo password hash thật**. Khi lưu verifier, dùng CSPRNG và salt mới. Kết quả ở đây chỉ là trung vị một thao tác trên máy thử nghiệm; cần đo p95/p99 và tải song song trên hạ tầng gần production trước khi kết luận.

## 8. Nâng iteration count mà không làm khóa người dùng

Giả sử dữ liệu cũ có `c=200000`, còn hệ thống chuyển sang `c=600000`. Đây là **tình huống mô phỏng**, không phải kết luận rằng một mức nào đó là yêu cầu của tiêu chuẩn hiện hành.

### Giai đoạn A — Kiểm kê và chuẩn bị

- Thống kê số tài khoản theo **thuật toán và iteration count** mà không xuất hash thật lên dashboard.
- Xác định mọi luồng tạo hoặc xác minh mật khẩu: đăng ký, đăng nhập, reset, đổi mật khẩu, ứng dụng di động và dịch vụ phụ.
- Benchmark cấu hình mới dưới tải, có giới hạn tác vụ KDF và giám sát độ trễ.
- Đảm bảo schema có đủ PRF, cost, salt và derived key; verifier cũ vẫn được hỗ trợ.

### Giai đoạn B — Triển khai reader trước writer

- Triển khai mọi node có khả năng **verify cả hash 200.000 và 600.000 vòng**.
- Sau khi toàn bộ node sẵn sàng, chuyển cấu hình **tạo hash mới** sang 600.000 vòng.
- Đăng ký và đổi mật khẩu mới dùng salt mới cùng iteration mới.

### Giai đoạn C — Rehash khi đăng nhập đúng

- Khi gặp hash cũ, verify bằng **200.000 vòng đã lưu**.
- Nếu đúng, sinh salt mới, tạo bản hash 600.000 vòng và lưu bằng cập nhật có điều kiện.
- Nếu người dùng nhập sai, **không rehash**.
- Tài khoản lâu không đăng nhập không thể nâng cấp chỉ từ hash; tiếp tục hỗ trợ verifier cũ trong thời gian cho phép hoặc đặt lại mật khẩu an toàn.

Ví dụ *compare-and-swap* khi cập nhật DB:

```sql
UPDATE users
SET password_hash = :new_hash
WHERE id = :user_id
  AND password_hash = :previous_hash;
```

Nếu không có hàng nào được cập nhật, có thể một request khác đã rehash hoặc đổi mật khẩu. Không ghi đè mù quáng; việc cấp phiên cũng phải xét trạng thái thông tin xác thực sau xung đột để tránh chấp nhận một mật khẩu đã bị thay đổi đồng thời.

**Không thể nâng cấp hash bằng cách sửa `200000` thành `600000` ngay trong DB**: derived key phải được tính lại từ mật khẩu với cost mới. Việc đổi cost cũng không đồng nghĩa phải buộc người dùng chọn mật khẩu khác mỗi vài tháng.

## 9. Giới hạn tài nguyên và phòng chống DoS

PBKDF2 cố ý tốn CPU có thể trở thành **điểm nghẽn** nếu một API nhận hàng loạt request sai. Để không biến tăng iteration count thành lỗ hổng từ chối dịch vụ:

- Giới hạn request theo tài khoản và tín hiệu rủi ro, không chỉ dựa trên IP. Tránh khóa cứng vô thời hạn chỉ sau vài lần sai.
- Giới hạn số tác vụ PBKDF2 **đồng thời** bằng worker pool/semaphore và hàng đợi có kích thước tối đa.
- Giới hạn kích thước đầu vào trước khi chạy KDF, từ chối rõ ràng thay vì **cắt mật khẩu im lặng**.
- Kiểm tra metadata: tên PRF và số vòng phải nằm trong allowlist và ngưỡng đã được phê duyệt.
- Dùng phản hồi chung phù hợp để giảm dò tài khoản; không ghi mật khẩu, hash đầy đủ hoặc token vào log/trace.
- Theo dõi CPU, p95/p99, queue length, timeout, tốc độ thử sai và tỷ lệ hash cũ còn tồn tại.
- Bảo vệ cơ sở dữ liệu và backup: rate limiting không còn tác dụng với bản hash đã bị sao chép.

**Không cần tối đa hóa `c` bằng mọi giá.** Một cấu hình khiến hệ thống thường xuyên không thể đăng nhập có thể làm giảm an toàn vận hành, trong khi mật khẩu phổ biến vẫn là ứng viên dễ đoán.

## 10. So sánh iteration count với cost của KDF khác

| Thuật toán | Tham số nổi bật | Tài nguyên được điều chỉnh | Không nên nhầm với |
| --- | --- | --- | --- |
| **PBKDF2-HMAC** | `c` (số lần PRF mỗi khối) | Chủ yếu công việc CPU | Số bit entropy mật khẩu, bộ nhớ Argon2 |
| **bcrypt** | Cost là số mũ `2^cost` | Công việc mở rộng khóa, tăng theo cấp số mũ | Một vòng PBKDF2; cần lưu ý giới hạn 72 byte ở nhiều triển khai |
| **scrypt** | `N, r, p` | Thời gian, bộ nhớ và mức xử lý theo thuật toán | `p` của Argon2 |
| **Argon2id** | `m, t, p` | Bộ nhớ, số lượt và số lane | `t` của Argon2 không tương đương `c` của PBKDF2 |

Không thể kết luận “PBKDF2 một triệu vòng mạnh hơn Argon2id ba lượt” chỉ từ các con số. Cần xét thư viện, phần cứng tấn công, memory hardness, dữ liệu mật khẩu của người dùng và ngân sách server.

Trong môi trường mới không bị ràng buộc bởi tuân thủ hoặc tương thích, Argon2id thường được ưu tiên vì điều chỉnh được chi phí bộ nhớ. PBKDF2-HMAC vẫn có vai trò ở môi trường yêu cầu tương thích hoặc module mật mã được phê duyệt, với cấu hình và vận hành cẩn thận.

## 11. Các nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Càng nhiều vòng thì mật khẩu càng nhiều entropy.” | `c` tăng chi phí thử, không đổi cách sinh mật khẩu. |
| “Có salt thì có thể đặt `c=1`.” | Salt chống phép tính dùng chung; cost phù hợp vẫn thiết yếu. |
| “PBKDF2 nhiều vòng miễn nhiễm GPU/ASIC.” | PBKDF2 chủ yếu tốn CPU, không memory-hard như Argon2id/scrypt. |
| “Cost 12 của bcrypt bằng 12 vòng PBKDF2.” | Hai tham số có ngữ nghĩa thuật toán khác nhau. |
| “Hash cũ tự tăng cost khi cấu hình server thay đổi.” | Phải verify bằng `c` cũ rồi rehash từ mật khẩu hợp lệ. |
| “Sửa số `c` trong DB là nâng cấp.” | Không; derived key phải tính lại. |
| “Tăng `dkLen` từ 32 lên 64 byte làm mật khẩu khó đoán gấp đôi.” | `dkLen` không làm tăng entropy; có thể tăng số khối PRF cần tính. |
| “Client có thể yêu cầu iteration count bất kỳ.” | Số vòng phục vụ verify là metadata được server quản lý và phải được giới hạn. |
| “Nếu API chậm thì hạ `c` còn một vòng lúc tải cao.” | Không nên âm thầm downgrade; hãy giới hạn tải, cân đối chính sách và nâng cấp có kế hoạch. |
| “Dùng PBKDF2 là tự động tuân thủ FIPS.” | Còn phụ thuộc module, mode, phiên bản chuẩn và cấu hình phê duyệt. |
| “Đã dùng PBKDF2 thì không cần MFA hay chống credential stuffing.” | Password KDF không thay thế các lớp bảo vệ đăng nhập. |

## 12. Bài tập có lời giải

### Bài 1 — Đếm số phép PRF

**Đề:** PBKDF2-HMAC-SHA-256, `dkLen=32` byte, `c=450000`. Cần bao nhiêu khối và lời gọi PRF?

**Lời giải:** `hLen=32`, số khối `ceil(32/32)=1`. Cần **450.000 lời gọi PRF**.

### Bài 2 — Đổi chiều dài đầu ra

**Đề:** Vẫn dùng `c=450000`, HMAC-SHA-256, nhưng `dkLen=64`. Số lời gọi PRF thay đổi ra sao?

**Lời giải:** Có `ceil(64/32)=2` khối, tổng **900.000 lời gọi PRF**. Điều đó **không khiến mật khẩu mạnh gấp đôi**.

### Bài 3 — So sánh hai mức iteration

**Đề:** Một hệ thống tăng từ 300.000 lên 900.000 vòng với cùng PRF và `dkLen`. Tỷ lệ công việc PBKDF2 chính là bao nhiêu?

**Lời giải:** `900000/300000=3`, nên số phép PRF gấp **3 lần**. Không kết luận p99 production chính xác gấp ba nếu chưa benchmark dưới tải.

### Bài 4 — Salt và mật khẩu dễ đoán

**Đề:** Tài khoản dùng mật khẩu `123456`, salt ngẫu nhiên và PBKDF2 với iteration count cao. Có thể coi mật khẩu đã mạnh?

**Lời giải:** **Không.** Cost tăng giá thành thử, nhưng `123456` vẫn là ứng viên phổ biến. Cần blocklist, mật khẩu dài/duy nhất, MFA khi phù hợp và bảo vệ DB.

### Bài 5 — Nâng cấp cũ sang mới

**Đề:** Bản ghi lưu `c=200000`; cấu hình mới là 600.000. Người dùng nhập đúng mật khẩu. Các bước cần thực hiện?

**Lời giải:** Verify bằng **200.000 vòng** và salt cũ; nếu đúng, sinh salt mới, tạo verifier 600.000 vòng, cập nhật có điều kiện. Không sửa metadata cũ mà bỏ qua phép rehash; không nâng cấp khi mật khẩu sai.

### Bài 6 — Tấn công làm cạn CPU

**Đề:** Dịch vụ chấp nhận 1.000 request login đồng thời, mỗi PBKDF2 tiêu thụ khoảng 200 ms CPU. Ước tính tổng công việc và cách giảm rủi ro?

**Lời giải:** Xấp xỉ **200 giây-CPU** cho nhóm request; cần rate limiting, concurrency limit, queue có kiểm soát, phân tán tải, giám sát và benchmark.

### Bài 7 — Metadata bị lỗi

**Đề:** Một bản ghi có `c=999999999`. Nếu verifier chạy nguyên giá trị đó, điều gì có thể xảy ra?

**Lời giải:** CPU có thể bị chiếm rất lâu, tạo DoS. Cần giới hạn cost, kiểm tra định dạng, alert và quy trình xử lý hash hỏng. Không tự xác minh theo cấu hình yếu hơn.

### Bài 8 — Khi nào cần cân nhắc Argon2id?

**Đề:** Ứng dụng mới không có nghĩa vụ chọn PBKDF2, nhưng nhóm phát triển nói “PBKDF2 một triệu vòng chắc chắn hơn Argon2id ba lượt”. Nhận xét?

**Lời giải:** Không thể so trực tiếp số vòng giữa hai KDF. Cần xét bộ nhớ, thời gian, phần cứng, hỗ trợ thư viện, yêu cầu tuân thủ và kết quả benchmark; Argon2id thường là lựa chọn được ưu tiên khi có thể sử dụng.

## 13. Checklist triển khai và tiêu chí hoàn thành

- [ ] Chọn PBKDF2-HMAC từ thư viện đáng tin cậy, không tự triển khai vòng PRF/XOR.
- [ ] Ghi rõ PRF, `c`, salt length, `dkLen`, mã hóa đầu vào và phiên bản format.
- [ ] Salt ngẫu nhiên **riêng cho mỗi lần tạo hash**, không dùng salt cố định hoặc ID người dùng.
- [ ] Chọn số vòng dựa trên hướng dẫn áp dụng **còn hiệu lực** và benchmark trên hạ tầng gần production.
- [ ] Có giới hạn số tác vụ PBKDF2 đồng thời và kích thước request để chống DoS.
- [ ] Lưu thuật toán/cost/salt/verifier để đọc được hash cũ khi cấu hình thay đổi.
- [ ] Kiểm tra dữ liệu đầu vào/metadata và từ chối số vòng quá cao hoặc format không hỗ trợ.
- [ ] So sánh kết quả bằng hàm an toàn; không đưa mật khẩu/hash thật vào log hoặc API.
- [ ] Không nhầm PBKDF2 chủ yếu tốn CPU với KDF memory-hard và không coi hash là mã hóa có thể giải mã.
- [ ] Có rate limiting, phát hiện credential stuffing, quản lý phiên, MFA/passkeys theo rủi ro.
- [ ] Rehash **chỉ sau verify thành công**, salt mới và cập nhật có điều kiện; có kế hoạch cho tài khoản không hoạt động.
- [ ] Giám sát p50/p95/p99, CPU, queue, lỗi, tỷ lệ hash chi phí thấp và lịch rà soát.

**Tiêu chí hoàn thành:** Bạn có thể giải thích iteration count là **số lần PRF trên mỗi khối đầu ra**, tính được xu hướng chi phí khi thay `c` hoặc `dkLen`, chọn tham số bằng benchmark và tiêu chuẩn phù hợp, lưu/verify hash có metadata và nâng cấp cost an toàn; đồng thời phân biệt giới hạn PBKDF2 so với Argon2id, bcrypt và scrypt.

### Tài liệu tham khảo

- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018): công thức PBKDF2, PRF, salt, iteration count, chiều dài khóa dẫn xuất.
- [NIST SP 800-132 — Recommendation for Password-Based Key Derivation](https://csrc.nist.gov/pubs/sp/800/132/final): nguyên tắc dẫn xuất khóa từ mật khẩu; cần xét phạm vi áp dụng trước khi dùng cho login.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): tham số PBKDF2 theo hướng dẫn cập nhật, lựa chọn Argon2id/scrypt/bcrypt, salt và nâng cấp hash.
- [Python hashlib — pbkdf2_hmac](https://docs.python.org/3/library/hashlib.html#hashlib.pbkdf2_hmac): API PBKDF2-HMAC trong Python.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): hướng dẫn password verifier, mật khẩu và các lớp bảo vệ xác thực.
