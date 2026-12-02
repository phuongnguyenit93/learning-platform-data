# CPU cost của scrypt: hiểu, ước lượng và hiệu chỉnh chi phí tính toán

## 1. Vì sao phải xét CPU cost khi dùng scrypt?

Giả sử ứng dụng lưu mật khẩu bằng `SHA256(salt || password)`. Salt ngẫu nhiên khiến hai tài khoản có cùng mật khẩu thường nhận hash khác nhau, nhưng phép SHA-256 vẫn tính rất nhanh. Khi bản sao database bị lộ, kẻ tấn công có thể thử nhiều mật khẩu ứng viên trên phần cứng riêng mà không phải gửi yêu cầu đến API đăng nhập.

**scrypt** là một hàm dẫn xuất khóa từ mật khẩu (*password-based key derivation function*, KDF) được thiết kế để mỗi lần thử tốn cả **công việc tính toán** lẫn **bộ nhớ**. Hai yếu tố này liên hệ với nhau: phép tính cần thực hiện nhiều thao tác xử lý khối dữ liệu và truy cập vùng nhớ lớn; số lượng phép thử chạy đồng thời chịu giới hạn bởi CPU, dung lượng và băng thông RAM/VRAM.

Bài **“CPU cost của scrypt”** thuộc chương **scrypt**, mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Nội dung tập trung vào:

1. CPU cost thực chất là gì, khác với thời gian chạy và chi phí bộ nhớ ra sao.
2. Ba tham số `N`, `r`, `p` ảnh hưởng thế nào đến tổng công việc của **một lần tính scrypt**.
3. Cách đo, hiệu chỉnh và giới hạn tải cho dịch vụ lưu/xác minh mật khẩu.
4. Cách dùng salt, lưu tham số, nâng cấp hash, bảo vệ đăng nhập và so sánh scrypt với Argon2id, bcrypt, PBKDF2.

**Ý chính:** chi phí CPU lớn hơn khiến việc thử từng mật khẩu đắt hơn, nhưng scrypt được lựa chọn đặc biệt vì **kết hợp chi phí CPU với memory hardness**. Không nên đặt `N`, `r`, `p` theo một phép đo đơn lẻ hoặc coi số vòng tính toán càng cao thì luôn an toàn hơn.

## 2. Phân biệt CPU cost, memory cost và thời gian xử lý

Các thuật ngữ nghe tương tự nhưng không đồng nhất:

| Khái niệm | Nói đến điều gì? | Tác động thực tế |
| --- | --- | --- |
| **CPU cost** | Lượng công việc tính toán cần để dẫn xuất một hash, liên quan số lượt xử lý khối và các thao tác mật mã | Tăng tổng tài nguyên tính toán cho mỗi ứng viên |
| **Memory cost** | Dung lượng vùng nhớ làm việc và nhu cầu truy cập dữ liệu khi chạy thuật toán | Giảm khả năng chạy rất nhiều phép thử song song trên phần cứng có RAM/VRAM hữu hạn |
| **Wall-clock latency** | Thời gian đo được từ lúc gọi hàm đến lúc trả kết quả | Phụ thuộc cả CPU, RAM, băng thông, thư viện, hệ điều hành và mức tải |
| **Throughput** | Số phép tạo/xác minh hash hoàn tất trong một khoảng thời gian | Phụ thuộc khả năng song song, giới hạn tài nguyên và cách lập lịch |

**CPU cost không phải một con số mili-giây cố định.** Cùng bộ tham số scrypt có thể chạy với độ trễ khác nhau trên hai máy, hoặc trên cùng máy khi có nhiều request đăng nhập đồng thời. Ngược lại, tăng RAM chưa chắc làm độ trễ tăng tuyến tính trên mọi cấu hình phần cứng.

Một mô hình trực quan:

```text
Một phép scrypt:
  password + salt + (N, r, p)
           |
           v
  công việc tính toán + truy cập bộ nhớ
           |
           v
  derived key / verifier

Nhiều phép thử đồng thời:
  tổng nhu cầu CPU + tổng RAM + băng thông bộ nhớ
           |
           v
  giới hạn năng suất dò đoán / phục vụ đăng nhập
```

Trong tình huống database bị lộ, kẻ tấn công đọc được **salt, tham số và giá trị hash**. Họ có thể chạy lại scrypt với từng ứng viên. Vì vậy hệ thống phải giả định rằng các tham số không bí mật: sức chống chịu đến từ mật khẩu khó đoán và chi phí có chủ đích của thuật toán.

## 3. scrypt tạo chi phí CPU như thế nào?

scrypt được chuẩn hóa trong **RFC 7914**. Ở mức khái niệm, nó sử dụng PBKDF2-HMAC-SHA-256 để tạo đầu vào ban đầu, xử lý một hoặc nhiều khối bằng **ROMix/BlockMix**, rồi dùng PBKDF2 để dẫn xuất kết quả cuối. ROMix tạo và truy xuất vùng dữ liệu phụ thuộc vào quá trình tính; trong BlockMix, scrypt sử dụng phép biến đổi dựa trên **Salsa20/8**.

Không cần thuộc mọi phép biến đổi nội bộ để vận hành an toàn, nhưng cần hiểu rằng **lặp lại công việc và truy cập bộ nhớ là phần cốt lõi của scrypt**, không phải chỉ là gọi SHA-256 hàng nghìn lần.

```mermaid
flowchart TD
    A["Mật khẩu + salt"] --> B["PBKDF2 khởi tạo các khối"]
    B --> C["p tác vụ ROMix, mỗi tác vụ dùng N và r"]
    C --> D["BlockMix, tạo/truy cập vùng nhớ"]
    D --> E["PBKDF2 hoàn tất"]
    E --> F["Derived key / password verifier"]
```

### 3.1. Những gì thuật toán bảo vệ và không bảo vệ

- **Chống dò đoán ngoại tuyến:** kẻ tấn công vẫn thử được ứng viên, nhưng mỗi lần thử cần trả chi phí CPU và RAM.
- **Salt ngẫu nhiên:** làm hai bản ghi cùng mật khẩu thông thường có hash khác nhau và giảm hiệu quả việc dùng lại bảng hash tính sẵn.
- **Không giải mã:** kết quả scrypt không phải mật khẩu được mã hóa có thể giải mã. Nếu quên mật khẩu, người dùng cần đặt lại mật khẩu sau khi xác minh quyền khôi phục.
- **Không chống phishing hoặc đánh cắp session:** mật khẩu nhập vào trang giả mạo hoặc token đăng nhập bị trộm không được bảo vệ trực tiếp bởi CPU cost của scrypt.

## 4. Ba tham số `N`, `r`, `p` và chi phí CPU

scrypt dùng ba tham số quan trọng:

| Tham số | Ý nghĩa | Tác động nổi bật |
| --- | --- | --- |
| **`N`** — CPU/memory cost parameter | Số bước công việc trong cấu trúc ROMix; phải là lũy thừa của 2 lớn hơn 1 trong scrypt chuẩn | Tăng `N` thường làm tăng **cả CPU lẫn RAM** cho mỗi ROMix |
| **`r`** — block size | Hệ số kích thước khối dữ liệu xử lý | Tăng `r` thường làm tăng **cả công việc trên mỗi bước và lượng RAM** |
| **`p`** — parallelization parameter | Số tác vụ ROMix độc lập trong một lần dẫn xuất | Tăng tổng công việc CPU; các tác vụ có thể xử lý nối tiếp hoặc song song tùy thư viện/phần cứng |

Trong mô hình chi phí gần đúng của scrypt:

```text
CPU work của một lần scrypt  ∝  N × r × p
Vùng nhớ làm việc chính của một ROMix ≈ 128 × N × r byte
```

Đây là **quan hệ gần đúng để suy luận xu hướng**, không phải định nghĩa thời gian chạy chính xác. Công thức bộ nhớ thường dùng bỏ qua bộ đệm bổ sung, chi phí quản lý và khác biệt triển khai. Nếu `p` tác vụ ROMix được thực hiện **tuần tự**, vùng nhớ làm việc lớn có thể được tái sử dụng; nếu nhiều tác vụ được chạy **đồng thời**, nhu cầu bộ nhớ đỉnh có thể tăng theo số tác vụ thực sự chạy song song.

### 4.1. Khi tăng `N`

Giữ `r` và `p` không đổi, việc tăng `N` từ `2^14` lên `2^15` làm công việc và vùng nhớ ROMix chính tăng gần **gấp đôi** theo mô hình trên. Đây là lý do nhiều tài liệu gọi `N` là tham số *CPU/memory cost*: tăng nó không đơn thuần chỉ yêu cầu thêm CPU.

Ví dụ minh họa khi `r=8`:

| `N` | `r` | `p` | Vùng nhớ ROMix chính ước tính | So sánh công việc CPU tương đối |
| --- | --- | --- | --- | --- |
| `2^14` | 8 | 1 | Khoảng 16 MiB | Mốc 1× |
| `2^15` | 8 | 1 | Khoảng 32 MiB | Khoảng 2× |
| `2^16` | 8 | 1 | Khoảng 64 MiB | Khoảng 4× |

**Đây là bảng minh họa toán học, không phải khuyến nghị tham số sản xuất.** Scrypt còn dùng các bộ đệm khác, và cấu hình khả thi phụ thuộc thư viện, giới hạn bộ nhớ, phần cứng cũng như khuyến nghị bảo mật đang áp dụng.

### 4.2. Khi tăng `r`

Giữ `N` và `p` không đổi, tăng `r` từ 8 lên 16 làm kích thước khối xử lý và vùng nhớ chính tăng gần gấp đôi; CPU work tương đối cũng tăng. `r` không phải một cờ «làm hash mạnh gấp đôi» theo nghĩa tuyệt đối: thay đổi nó còn có thể tác động mô hình truy cập bộ nhớ và tính năng tối ưu của thư viện.

### 4.3. Khi tăng `p`

Giữ `N` và `r` không đổi, tăng `p` từ 1 lên 2 làm số tác vụ ROMix độc lập và lượng công việc tổng thể gần gấp đôi. Song nếu triển khai xử lý hai tác vụ đồng thời trên hai lõi, **độ trễ của một lần scrypt có thể tăng ít hơn gấp đôi**; đổi lại có thể tăng nhu cầu CPU và RAM đỉnh. Một triển khai tuần tự có thể giữ vùng nhớ gần tương tự nhưng mất nhiều thời gian hơn.

**Chỉ số `p` của scrypt không tương đương `p` của Argon2id.** Argon2id dùng `p` để chỉ số lane trong một phép hash với tham số `m` là tổng dung lượng RAM định mức. Trong scrypt, `p` là số tác vụ ROMix độc lập, với chi phí tổng và cách cấp RAM phụ thuộc cách chạy các tác vụ đó.

### 4.4. Đánh giá thay đổi tham số theo cùng lúc

Giả sử cấu hình A là `N=2^15, r=8, p=1` và B là `N=2^14, r=8, p=2`. Theo công thức CPU gần đúng, hai cấu hình có **tổng lượng công việc tương đối cùng cấp**, nhưng bộ nhớ một tác vụ ROMix của A lớn gấp đôi B. Vì vậy **CPU cost gần nhau không có nghĩa mức memory hardness hoặc chi phí tấn công tương đương**.

Đây là điểm quan trọng khi hiệu chỉnh: không tìm cấu hình chỉ bằng cách giữ tích `N × r × p` rồi tuyên bố mọi cấu hình cùng tích đều an toàn như nhau.

## 5. CPU cost dưới góc nhìn kẻ tấn công và máy chủ

### 5.1. Kẻ tấn công có thể song song hóa nhiều ứng viên

Một bản dump chứa các chuỗi salt/hash không giới hạn kẻ tấn công ở một CPU. Họ có thể thử đồng thời nhiều mật khẩu ứng viên, hoặc nhiều tài khoản; mỗi phép thử phải tạo đúng kết quả scrypt theo salt và tham số của hash mục tiêu.

```mermaid
flowchart TD
    A["Kẻ tấn công có dump chứa salt, tham số, hash"] --> B["Danh sách ứng viên mật khẩu"]
    B --> C["Thử ứng viên 1 bằng scrypt"]
    B --> D["Thử ứng viên 2 bằng scrypt"]
    B --> E["Thử ứng viên N bằng scrypt"]
    C --> F["Tranh chấp CPU + RAM + băng thông bộ nhớ"]
    D --> F
    E --> F
    F --> G["Đối chiếu với hash mục tiêu"]
```

Năng suất thử/giây phụ thuộc RAM/VRAM khả dụng, băng thông bộ nhớ, CPU/GPU/ASIC, thư viện và chiến lược triển khai. Memory hardness làm quy mô hóa việc thử mật khẩu trở nên tốn kém hơn so với hash nhanh, **không khiến tấn công song song hoàn toàn bất khả thi**.

Với mật khẩu phổ biến như `123456`, kẻ tấn công có thể đoán trúng chỉ sau một ít ứng viên dù mỗi lần thử chậm hơn. Vì thế cần chính sách mật khẩu đủ dài, chặn mật khẩu bị lộ/phổ biến, khuyến khích mật khẩu duy nhất và trình quản lý mật khẩu.

### 5.2. Máy chủ cũng phải trả CPU cost

Đăng nhập hợp lệ và đăng nhập sai thường đều cần một lần xác minh password hash. Nếu cấu hình dùng nhiều CPU/RAM, bot có thể gửi nhiều request nhằm làm đầy hàng đợi, bão hòa CPU hoặc cạn bộ nhớ.

Vì vậy khi tăng CPU cost của scrypt, cần đồng thời quản lý:

- Số yêu cầu tạo/xác minh hash được chạy đồng thời trên mỗi instance.
- Hạn mức CPU và RAM thực tế, hàng đợi/timeout, số phiên ứng dụng và autoscaling.
- Rate limit, phát hiện tấn công đăng nhập, MFA và thông báo lỗi chung.
- Kích thước mật khẩu đầu vào để tránh nhận chuỗi quá lớn trong đường xác minh.
- Dịch vụ khác dùng chung CPU/RAM trên cùng nút.

Không được giảm `N` hoặc chuyển sang SHA-256 trong lúc máy chủ quá tải để làm «đường đăng nhập nhanh»: việc đó tạo hai chính sách an toàn khác nhau và có thể bị lạm dụng. Hãy **giới hạn tải hoặc tăng năng lực hệ thống**, báo lỗi phục vụ khi thật sự quá tải.

### 5.3. Ví dụ ước lượng giới hạn đồng thời

Giả sử cấu hình scrypt cần gần 64 MiB vùng nhớ chính cho mỗi phép xác minh, và một instance dành tối đa 2 GiB cho các tác vụ hash:

```text
2 GiB / 64 MiB = 32 phép xác minh đồng thời (giới hạn theo dung lượng lý thuyết)
```

**32 không phải số lượng request an toàn được phép chạy.** Cần trừ bộ nhớ phụ, overhead, lưu ý `p` và thư viện, đồng thời đo CPU, băng thông RAM, độ trễ p95/p99 và khả năng phục vụ chức năng khác. Giới hạn concurrency thực tế có thể thấp hơn nhiều.

## 6. Thực hành với Python `hashlib.scrypt`

Python có API `hashlib.scrypt()` cho phép chỉ định `n`, `r`, `p` và salt. Ví dụ bên dưới minh họa **tạo và xác minh hash**, đồng thời kiểm tra xem hai lần tạo với cùng mật khẩu có salt khác nhau dẫn đến kết quả khác nhau hay không.

```python
import hashlib
import hmac
import secrets

# CHỈ LÀ CẤU HÌNH HỌC TẬP. Tham số thực tế phải chọn theo
# hướng dẫn bảo mật đang áp dụng và benchmark hạ tầng đích.
N = 1 << 15
R = 8
P = 1
DKLEN = 32
MAXMEM = 128 * 1024 * 1024  # Hạn mức thư viện cho phép phân bổ


def derive(password: str, salt: bytes, *, n: int, r: int, p: int) -> bytes:
    # Encoding/Unicode normalization phải thống nhất khi tạo và xác minh.
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=DKLEN,
        maxmem=MAXMEM,
    )


def create_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(16)  # CSPRNG, riêng cho mỗi lần tạo
    derived = derive(password, salt, n=N, r=R, p=P)
    return {
        "algorithm": "scrypt",
        "n": N,
        "r": R,
        "p": P,
        "salt_hex": salt.hex(),
        "hash_hex": derived.hex(),
    }


def verify_record(password: str, record: dict[str, object]) -> bool:
    # Minh họa bản ghi lấy từ nơi lưu trữ có kiểm soát.
    # Ứng dụng thực tế phải parse/validate metadata và có trần CPU/RAM
    # trước khi chạy KDF; không tin tham số do request gửi trực tiếp.
    if record["algorithm"] != "scrypt":
        return False

    n = int(record["n"])
    r = int(record["r"])
    p = int(record["p"])
    if n not in (1 << 14, 1 << 15) or r != 8 or p != 1:
        # Các cấu hình lịch sử được phép phải có chính sách riêng.
        return False

    salt = bytes.fromhex(str(record["salt_hex"]))
    expected = bytes.fromhex(str(record["hash_hex"]))
    candidate = derive(password, salt, n=n, r=r, p=p)
    return hmac.compare_digest(candidate, expected)
```

Ví dụ:

```python
first = create_record("Passphrase-Demo-Do-Kho-Doan")
second = create_record("Passphrase-Demo-Do-Kho-Doan")

assert first["salt_hex"] != second["salt_hex"]
assert first["hash_hex"] != second["hash_hex"]
assert verify_record("Passphrase-Demo-Do-Kho-Doan", first)
assert not verify_record("mat-khau-khac", first)
```

**Những điều cần hiểu trước khi sử dụng trong hệ thống thật:**

1. `MAXMEM` là **giới hạn phân bổ khi gọi thư viện**, không phải tham số mật mã được lưu cùng hash. Nếu đặt quá nhỏ so với `N,r,p` và overhead, thư viện có thể báo lỗi thay vì dẫn xuất kết quả.
2. Mẫu `record` mô tả định dạng dữ liệu cho học tập; sản xuất nên dùng thư viện password hashing có định dạng/metadata được kiểm chứng, xử lý đầu vào và hạn mức rõ ràng.
3. Hàm verify phải xử lý dữ liệu lưu hỏng hoặc metadata không hợp lệ (loại, hex, độ dài, `N` không là lũy thừa của 2, chi phí vượt hạn mức) theo lỗi an toàn. Mẫu ở trên minh họa **danh sách cấu hình lịch sử được phép**, chưa có mọi xử lý lỗi sản xuất.
4. Salt 16 byte là dữ liệu ngẫu nhiên **không bí mật**, có thể lưu cùng hash. Pepper là khóa bí mật bổ sung, nếu dùng phải quản lý ngoài database; không tráo hai khái niệm.
5. Không tự động `strip()`, `lower()` hoặc cắt mật khẩu khi đăng nhập. Nếu chuẩn hóa Unicode, phải dùng quy tắc thống nhất tại cả lúc tạo và verify, kể cả với hash cũ.
6. `hmac.compare_digest()` dùng để so giá trị dẫn xuất và giá trị đã lưu; nó **không thay thế** scrypt bằng HMAC hay SHA-256.

## 7. Benchmark CPU cost mà không gây hiểu nhầm

Để chọn tham số cho ứng dụng thật, cần đo hai lớp khác nhau:

- **Độ trễ của một phép dẫn xuất/xác minh** trên một instance.
- **Năng lực xử lý nhiều xác minh đồng thời** trong giờ cao điểm hoặc lúc bị gọi API hàng loạt.

### 7.1. Ví dụ đo độ trễ từng cấu hình

Đo bằng `time.perf_counter()`, dùng mật khẩu demo và salt mới, không ghi mật khẩu thật vào log:

```python
import hashlib
import secrets
from statistics import median
from time import perf_counter


def benchmark_scrypt(n: int, r: int, p: int, repeats: int = 5) -> float:
    salt = secrets.token_bytes(16)
    elapsed = []

    for _ in range(repeats):
        start = perf_counter()
        hashlib.scrypt(
            b"benchmark-only-password",
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=32,
            maxmem=256 * 1024 * 1024,
        )
        elapsed.append((perf_counter() - start) * 1000)

    return median(elapsed)


for n, r, p in ((1 << 14, 8, 1), (1 << 15, 8, 1), (1 << 15, 8, 2)):
    print((n, r, p), benchmark_scrypt(n, r, p), "ms (median)")
```

Các cấu hình trong đoạn mã chỉ để thấy **cách đo**, không phải mức tối thiểu nên dùng. Thư viện/phiên bản OpenSSL có thể áp dụng các giới hạn bộ nhớ riêng; nếu gặp lỗi về tài nguyên phải xác định giới hạn và RAM thực, không tự ý hạ tham số trên dữ liệu sản xuất.

### 7.2. Diễn giải kết quả

Giả sử phép đo trên một máy cho thấy tăng `N` làm độ trễ lớn hơn. Điều đó phù hợp với mô hình CPU cost tăng, nhưng **không suy ra chính xác** tốc độ dò đoán của kẻ tấn công, bởi thiết bị và mức song song của họ khác máy chủ.

Với `p=2`, một thư viện có thể chạy các tác vụ ROMix nối tiếp và làm độ trễ tăng; một thư viện khác có thể khai thác song song để rút ngắn phần chờ. Dù latency không tăng gấp đôi, **tổng công việc thuật toán vẫn tăng** theo tham số `p`.

Hãy theo dõi ít nhất độ trễ p50/p95/p99, CPU sử dụng, RAM đỉnh, số phép verify/giây và độ trễ hàng đợi khi nhiều request đồng thời. Chỉ dựa vào một phép thử trên laptop của lập trình viên dễ dẫn đến cấu hình không chịu nổi tải thật.

### 7.3. Quy trình hiệu chỉnh trong sản xuất

1. Chọn thư viện được duy trì và mức cấu hình bắt đầu từ **khuyến nghị bảo mật đang được cập nhật**; coi bảng tham số của bài này là minh họa, không là mức chuẩn cố định.
2. Benchmark `N,r,p` trên phần cứng gần giống production, bao gồm CPU bị chia sẻ, container memory limit và giới hạn của runtime/crypto provider.
3. Ước tính RAM theo `128 × N × r` và thêm overhead; giới hạn số tác vụ KDF chạy đồng thời để bảo vệ tài nguyên.
4. Thử tải đăng nhập thành công và thất bại; tích hợp rate limit, giám sát, chống liệt kê tài khoản và MFA.
5. Lưu thuật toán, tham số và salt cùng hash, theo dõi phiên bản; thực hiện nâng cấp hash sau khi xác minh thành công.
6. Đánh giá lại khi tăng trưởng người dùng, thay hạ tầng, xuất hiện dữ liệu sự cố hoặc khuyến nghị bảo mật thay đổi.

Không có mốc «100 ms», «500 ms» hay «1 giây» nào luôn tối ưu: quyết định phụ thuộc tải, cấu trúc triển khai, mức rủi ro và khả năng đáp ứng tài nguyên.

## 8. Nâng cấp scrypt hash khi CPU cost cần tăng

Nếu hệ thống đang dùng `N=2^14` nhưng chính sách mới yêu cầu cấu hình có chi phí lớn hơn, ứng dụng **không thể** đổi metadata `N=2^14` thành `N=2^15` và giữ nguyên digest. Kết quả KDF phụ thuộc vào cả `N`, `r`, `p`, salt và mật khẩu.

Một luồng nâng cấp đúng:

```mermaid
flowchart TD
    A["Người dùng nhập mật khẩu"] --> B["Đọc hash lịch sử và N/r/p/salt"]
    B --> C["Verify bằng tham số của hash cũ"]
    C --> D{"Mật khẩu đúng?"}
    D -->|Không| E["Từ chối, áp dụng rate limit"]
    D -->|Có| F{"Hash cần nâng cấp?"}
    F -->|Có| G["Tạo hash mới từ mật khẩu vừa xác minh"]
    G --> H["Salt mới + N/r/p hiện tại"]
    H --> I["Cập nhật có điều kiện, tránh ghi đè đồng thời"]
    F -->|Không| J["Giữ hash cũ"]
    I --> K["Tiếp tục MFA, cấp phiên theo chính sách"]
    J --> K
```

Những điểm quan trọng:

- **Verify với tham số đã lưu**: nếu hash được tạo bằng cấu hình cũ, dùng đúng `N,r,p` và quy tắc encoding cũ để kiểm tra trước.
- **Chỉ rehash khi đã biết mật khẩu thật**: mật khẩu vừa được nhập và xác minh đúng, hoặc mật khẩu mới từ quy trình reset hợp lệ. Không thể «nâng scrypt hash» chỉ từ một digest cũ mà không có mật khẩu gốc.
- **Sinh salt mới khi rehash**: salt là một phần dữ liệu của mỗi lần tạo password hash, cần độc lập và ngẫu nhiên.
- **Cập nhật nguyên tử/có điều kiện**: tránh thay thế hash được cập nhật bởi một yêu cầu đổi mật khẩu đồng thời.
- **Có kế hoạch cho tài khoản không đăng nhập**: nếu cần ngừng hẳn cấu hình yếu, có thể cần yêu cầu reset mật khẩu với token ngẫu nhiên, giới hạn thời gian, một lần, gửi qua kênh đã xác minh.

Khi có bằng chứng mật khẩu đã bị lộ, chỉ rehash bằng `N` lớn hơn **không thể khiến kẻ tấn công quên mật khẩu họ đã biết**. Cần ứng phó sự cố, đổi/reset mật khẩu, bảo vệ session và khuyến nghị người dùng tránh tái sử dụng mật khẩu.

## 9. So sánh CPU cost của scrypt với thuật toán khác

| Thuật toán | Cách điều chỉnh chi phí | Tính chất cần lưu ý |
| --- | --- | --- |
| **scrypt** | `N`, `r`, `p` | CPU work và memory cost gắn chặt, khó mở rộng số ứng viên mà không tăng nhu cầu RAM/băng thông |
| **Argon2id** | `m` (tổng RAM), `t` (passes), `p` (lanes) | Thuật toán memory-hard thường được ưu tiên cho thiết kế mới; cách hiểu `p` khác scrypt |
| **bcrypt** | `cost` với công việc tăng xấp xỉ theo `2^cost` | Không memory-hard theo kiểu scrypt/Argon2id; nhiều triển khai có giới hạn đầu vào 72 byte |
| **PBKDF2-HMAC** | Số lượt `iterations` | Tăng công việc CPU nhưng không có cấu trúc memory-hard tương tự scrypt |
| **SHA-256 trực tiếp** | Không có tham số work factor chuyên dụng | Quá nhanh để lưu mật khẩu con người, dù có salt riêng |

Không thể so mức an toàn của `scrypt N=32768`, `bcrypt cost=12` và `Argon2id t=3` chỉ bằng cách so các con số. Phải xem **tham số bộ nhớ, khả năng song song, mức chống chịu ngoại tuyến, cách triển khai và chi phí trên phần cứng**.

Một thiết kế cũng phải phân biệt **password hashing với mã hóa thông thường**: mật khẩu không cần giải mã để kiểm tra. Nếu dùng pepper bí mật ngoài database, pepper chỉ là lớp bổ sung và cần kế hoạch quản lý/luân chuyển khóa; không thay thế salt riêng và work factor.

## 10. Bài tập tình huống và tự kiểm tra

Một hệ thống có 50.000 tài khoản lưu scrypt với `N=2^14, r=8, p=1`, salt ngẫu nhiên 16 byte mỗi tài khoản. Khi database bị lộ, đội phát triển đề xuất «tăng `p` từ 1 lên 4 vì CPU cost gấp bốn; giữ nguyên `N` và `r` để RAM không tăng; không cần benchmark».

**Hãy phân tích:**

1. Tăng `p` làm lượng công việc tăng ra sao, và trong điều kiện nào RAM đỉnh **có thể** tăng theo việc chạy đồng thời?
2. So với tăng `N`, việc tăng `p` có tạo cùng hiệu ứng memory hardness cho mỗi tác vụ ROMix không?
3. Tại sao số lần thử/giây của kẻ tấn công có thể không suy ra trực tiếp từ độ trễ một lần hash của máy chủ?
4. Nếu ứng dụng cho phép hàng trăm request đăng nhập đồng thời, phải đo những chỉ số vận hành nào?
5. Có thể cập nhật toàn bộ digest cũ chỉ bằng thay `p=1` thành `p=4` không? Vì sao?

**Gợi ý:** tăng `p` tăng tổng công việc nhưng không làm `N × r` của mỗi tác vụ ROMix lớn hơn. Nếu các tác vụ chạy đồng thời, yêu cầu RAM đỉnh có thể tăng; nếu chạy tuần tự, thời gian có thể tăng nhiều hơn. Hash cũ cần được xác minh bằng tham số đã lưu, rồi mới tạo hash mới từ mật khẩu đã xác minh.

### Câu hỏi tự kiểm tra

- `N`, `r`, `p` của scrypt cùng tham gia chi phí CPU như thế nào?
- Vì sao `128 × N × r` chỉ là ước tính vùng nhớ chính, không phải RAM thực chính xác đến từng byte?
- Vì sao tăng `N` khác tăng `p` khi đánh giá memory hardness?
- Vì sao salt dài và ngẫu nhiên không đủ để biến SHA-256 thành một password hashing algorithm thích hợp?
- Giới hạn tốc độ tại API có làm chậm chương trình thử scrypt trên bản sao database hay không?
- Khi thay đổi cấu hình scrypt, hệ thống phải xử lý hash lịch sử và tài khoản không đăng nhập như thế nào?
- Khi nào `hashlib.scrypt()` có thể báo lỗi về hạn mức bộ nhớ và vì sao không nên hạ tham số một cách âm thầm?

**Điểm cần ghi nhớ:** CPU cost của scrypt phụ thuộc mạnh vào `N × r × p`, nhưng **memory hardness còn phụ thuộc lượng nhớ trên mỗi ROMix, cách chạy song song và băng thông bộ nhớ**. Salt riêng bảo vệ các bản ghi khỏi việc dùng lại kết quả tính sẵn; tham số scrypt làm từng lần đoán tốn tài nguyên. Hãy benchmark cả một phép hash lẫn tải đăng nhập đồng thời, lưu metadata để xác minh hash cũ, nâng cấp sau đăng nhập hợp lệ và bảo vệ hệ thống bằng MFA, rate limit, quản lý phiên và khôi phục an toàn.

### Tài liệu tham khảo

- IETF, [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — đặc tả scrypt, cấu trúc ROMix và các tham số `N,r,p`.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn scrypt, Argon2id, bcrypt/PBKDF2, salt và work factor.
- Python, [`hashlib.scrypt()` documentation](https://docs.python.org/3/library/hashlib.html#hashlib.scrypt) — API, tham số và giới hạn tài nguyên của implementation.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — đối chiếu thiết kế memory-hard của Argon2id.
