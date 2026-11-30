# Đổi memory cost

Một dịch vụ đã lưu hàng triệu password verifier bằng Argon2id với `memory_cost=19456` KiB. Sau khi đánh giá mối đe dọa từ GPU chuyên dụng và đo hiệu năng trên máy chủ mới, đội bảo mật muốn tăng memory cost cho những password được tạo sau này. Họ sửa cấu hình thành `65536` KiB rồi triển khai. Câu hỏi khó là: **các verifier cũ có tự mạnh lên không, tài khoản nào cần tính lại hash, liệu node phiên bản cũ có xác minh được hash mới và hệ thống có chịu được tải RAM khi hàng nghìn người cùng đăng nhập?**

**Đổi memory cost** là một dạng *parameter upgrade*: thay mức bộ nhớ mà thuật toán dẫn xuất password hash sử dụng cho một phép tính. Với Argon2id, tham số `m` được thể hiện trong verifier; với scrypt, chi phí bộ nhớ phụ thuộc chủ yếu vào `N` và `r`. Mục tiêu là tăng chi phí một cuộc tấn công **dò đoán mật khẩu ngoại tuyến**, nhưng phải giữ cho hệ thống **xác minh, đăng nhập, đổi mật khẩu và khôi phục** hoạt động đúng và không bị cạn RAM.

Bài **“Đổi memory cost”** thuộc chương **Parameter upgrade**, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module tập trung vào cách lưu và xác minh password an toàn trước nguy cơ đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Trọng tâm ở đây là **đánh giá memory cost, thay cấu hình, nâng cấp verifier cũ bằng lazy rehash có kiểm soát và triển khai an toàn trên nhiều node**.

## 1. Memory cost là gì và vì sao cần quan tâm?

Password hashing không chỉ cần kết quả khó đoán mà còn phải khiến mỗi phép thử mật khẩu ứng viên của kẻ tấn công **tốn tài nguyên**. Các hàm hash nhanh như một vòng SHA-256 được thiết kế để tính rất nhanh; vì vậy chúng không phải phương án phù hợp để lưu password do con người chọn.

**Memory-hard password KDF** khiến một phép tính cần đến vùng nhớ đáng kể. Kẻ tấn công muốn kiểm tra hàng triệu ứng viên song song phải cân đối dung lượng RAM/VRAM, băng thông bộ nhớ, chip, điện năng và thời gian. Tăng memory cost có thể làm việc song song hóa trên phần cứng chuyên dụng đắt hơn; mức lợi ích thực tế còn phụ thuộc tham số khác và mô hình tấn công.

| Lớp bảo vệ | Chống nguy cơ nào? | Không tự giải quyết |
| --- | --- | --- |
| **Salt ngẫu nhiên riêng** | Dùng chung precomputation/rainbow table, lộ quan hệ password giữa các bản ghi | Không làm mỗi phép đoán tốn bộ nhớ nếu KDF yếu |
| **Memory cost của Argon2id/scrypt** | Tăng tài nguyên bộ nhớ cần cho mỗi phép đoán ngoại tuyến | Không giới hạn bot gọi API đăng nhập |
| **Time/work factor** | Tăng lượng công việc tính toán mỗi lần thử | Không thay salt hoặc kiểm soát phiên |
| **Rate limiting** | Giảm số lần thử *online* và bảo vệ công suất KDF | Không ngăn dò đoán offline sau khi DB đã bị lấy |
| **MFA/passkey** | Giảm khả năng chỉ dùng password đã biết để chiếm account | Không thay yêu cầu lưu verifier an toàn |
| **Thay password đã lộ** | Loại bỏ một bí mật đã bị kẻ tấn công biết | Không thể đạt được chỉ bằng rehash cùng password |

**Không đồng nghĩa “RAM càng lớn thì luôn càng tốt”.** Memory cost quá thấp làm tấn công ngoại tuyến rẻ hơn; cost quá cao có thể biến chính API đăng nhập thành mục tiêu gây hết RAM hoặc kéo dài p99 latency. Cần chọn cấu hình theo ngân sách hệ thống và threat model, không sao chép máy móc một con số từ máy khác.

## 2. Phân biệt memory, time và parallelism của Argon2id

Một password verifier Argon2id có thể mang các tham số:

```text
$argon2id$v=19$m=65536,t=3,p=1$<encoded-salt>$<encoded-hash>
          |     |         |   |
          |     |         |   +-- p: degree of parallelism / lanes
          |     |         +------ t: số passes/time cost
          |     +---------------- m: memory cost, đơn vị KiB
          +---------------------- version thuật toán
```

Các chuỗi `<...>` là placeholder minh họa, không phải hash thật.

| Tham số | Vai trò | Đơn vị và ý nghĩa | Lưu ý khi điều chỉnh |
| --- | --- | --- | --- |
| `m` / `memory_cost` | Ngân sách bộ nhớ Argon2 | **KiB**, không phải byte hay MiB | `65536 KiB = 64 MiB`; tăng `m` ảnh hưởng RAM và băng thông |
| `t` / `time_cost` | Số lượt xử lý bộ nhớ (passes) | Số nguyên, không phải mili giây | Tăng `t` cũng tăng thời gian CPU/bộ nhớ |
| `p` / `parallelism` | Số lanes/degree of parallelism | Số nguyên | Không tự hiểu là mỗi lane cấp phát thêm `m` MiB; tổng memory được cấu hình qua `m` |
| `salt_len` | Độ dài salt mới | Byte | Salt mới khi tạo verifier; không là memory cost |
| `hash_len` | Độ dài derived hash | Byte | Không biến việc tăng độ dài hash thành memory-hardness |
| `v` | Phiên bản Argon2 | Ví dụ `19` trong PHC | Không phải phiên bản input policy hoặc credential |

**Cách đọc quan trọng:** `memory_cost=65536` trong `argon2-cffi` tương đương khoảng 64 MiB cho một phép tính, **không phải 65536 MiB**. Bộ nhớ thực tế của tiến trình có thể cao hơn do runtime, thread, allocator và overhead. Đồng thời, `p=4` không có nghĩa đơn giản rằng 4 × 64 MiB cho cùng một phép hash; bộ nhớ `m` là tổng ngân sách thuật toán theo mô hình Argon2, còn parallelism ảnh hưởng phân chia lanes, CPU và thực thi.

Một lần hash có thể áp dụng những ràng buộc hợp lệ giữa tham số (chẳng hạn bộ nhớ tối thiểu liên quan số lanes). Hãy để thư viện thực thi quy tắc thuật toán và **kiểm tra policy/resource budget** trước khi truyền tham số lấy từ dữ liệu lưu trữ.

## 3. Đổi memory cost không làm thay đổi verifier đã lưu

Giả sử ứng dụng có:

```text
Policy OLD:
    algorithm = Argon2id
    m = 19456 KiB
    t = 2
    p = 1

Policy NEW:
    algorithm = Argon2id
    m = 65536 KiB
    t = 3
    p = 1
```

Nếu đổi cấu hình `PasswordHasher(memory_cost=65536, ...)` trên server, **các password verifier đang lưu vẫn mang tham số cũ**, ví dụ `m=19456`. Đổi cấu hình chỉ quyết định thuật toán/chi phí của **lần tạo hash mới**.

| Sự kiện | Hash cũ có tự đổi không? | Việc cần làm |
| --- | --- | --- |
| Tăng biến cấu hình memory cost | **Không** | Bảo đảm verify được cả verifier cũ và mới |
| Người dùng đăng nhập đúng hash cũ | **Không tự động** | Có thể rehash từ password đã verify đúng |
| Cập nhật cột `memory_cost` trong DB bằng SQL | **Không, và sai** | Không sửa metadata cũ không đi kèm derived hash mới |
| Đăng ký người dùng mới | Có verifier mới | Hash bằng policy mới, salt ngẫu nhiên mới |
| Người dùng đổi/reset password hợp lệ | Có verifier mới | Hash password mới bằng policy hiện hành |
| Password cũ đã bị lộ dạng rõ | Rehash không đủ | Cần yêu cầu **đổi sang password khác** và kiểm tra session theo threat model |

**Không thể tính Argon2id verifier mới với memory cost lớn hơn chỉ từ salt và hash cũ.** Password hashing là phép một chiều; phải có mật khẩu ứng viên và xác minh quyền thao tác. Tạo verifier mới từ **mật khẩu đã xác minh đúng** là hướng *lazy rehash*; khi không có password hợp lệ, phải có phương án recovery/reset thay vì “tái băm hash”.

## 4. Threat model trước khi quyết định tăng RAM

Đừng thay memory cost chỉ vì một con số mới xuất hiện trong blog. Hãy ghi lại những giả định:

1. **Nguồn rò rỉ:** nguy cơ attacker đọc được verifier database, backup, log hay snapshot là gì? Có thể bị lộ salt/metadata và toàn bộ hash hay không?
2. **Độ mạnh mật khẩu:** người dùng có thể chọn mật khẩu yếu, dùng lại password bị lộ, hoặc có blocklist, password manager, MFA?
3. **Phần cứng attacker:** GPU/ASIC/thiết bị nhiều bộ nhớ, khả năng song song hóa và thời gian sở hữu bản sao hash.
4. **Nguồn lực phòng thủ:** số web workers/pods, RAM mỗi pod, CPU quota, p95/p99 login, login burst, khả năng chống credential stuffing.
5. **Mức bảo đảm vận hành:** hệ thống cần chịu bao nhiêu request/s, có nhiều vùng triển khai, có phần cứng cũ và khả năng rollback?
6. **Khả năng tương thích:** hash cũ thuộc Argon2id/bcrypt/scrypt/PBKDF2 nào, input Unicode policy nào, có pepper/version riêng không?
7. **Ràng buộc tuân thủ:** tổ chức có bắt buộc cấu hình hoặc họ thuật toán nhất định, ví dụ PBKDF2 trong môi trường được đánh giá phù hợp không?

Một bảng quyết định:

| Quan sát | Hướng ưu tiên |
| --- | --- |
| Argon2id hiện tại quá nhẹ so với khuyến nghị và benchmark | Đánh giá nâng `m` cùng `t,p` phù hợp |
| KDF đang làm pod OOM trong giờ cao điểm | Cải thiện admission/concurrency và capacity trước khi tăng `m` |
| Mật khẩu phổ biến bị dùng lại | Blocklist, MFA, truyền thông, reset khi có căn cứ; chỉ tăng `m` chưa đủ |
| Verifier cũ bcrypt/PBKDF2 có cost thấp | Migration theo adapter cũ → Argon2id hiện hành khi có password đúng |
| Tài khoản đặc quyền cần bảo vệ cao | Xem xét risk controls, passkey/security key, policy và recovery mạnh bên cạnh password hashing |
| JWT cũ không bị thu hồi sau reset | Sửa session architecture; memory cost không giải quyết lỗi này |

**Memory-hardness là một thuộc tính làm tăng chi phí tấn công**, không phải “khiên chắn tuyệt đối” khi đối thủ đã biết password hoặc có thể tấn công kênh recovery yếu.

## 5. Ước tính RAM trước khi benchmark

Một phép tính sơ bộ:

\[
\text{RAM KDF đồng thời} \approx C \times m
\]

với `C` là **số phép Argon2 đang thực hiện đồng thời** trong cùng phạm vi bộ nhớ, `m` là memory cost đã đổi sang MiB. Đây là **ước tính vùng nhớ làm việc**, không phải total process resident memory.

| Memory cost mỗi phép | 4 phép đồng thời | 12 phép đồng thời | 32 phép đồng thời |
| --- | ---: | ---: | ---: |
| 19 MiB | 76 MiB | 228 MiB | 608 MiB |
| 64 MiB | 256 MiB | 768 MiB | 2 GiB |
| 128 MiB | 512 MiB | 1,5 GiB | 4 GiB |
| 256 MiB | 1 GiB | 3 GiB | 8 GiB |

Các ô trên không tính chi phí web framework, Python/JVM/Node runtime, garbage collector, các thread khác, bộ đệm, page cache và giới hạn cgroup. **Không chọn C = số request login đồng thời nếu chỉ một phần nhỏ đang chạy KDF; cũng không chọn C = CPU cores khi KDF queue không có giới hạn.** Cần đo thực tế số phép chạy song song và ngưỡng memory.

### Ví dụ lập ngân sách cho pod

Giả sử một pod có giới hạn RAM 2 GiB, trong đó:

- 600 MiB dành cho runtime, request buffers, DB client và thành phần khác;
- 300 MiB làm **biên an toàn** cho biến động/overhead;
- còn khoảng 1.148 MiB làm ngân sách vùng nhớ KDF (ước tính đơn giản).

Nếu mỗi phép Argon2id cấu hình 128 MiB, giới hạn đồng thời dựa riêng trên phép chia là:

```text
floor(1148 MiB / 128 MiB) = 8 phép KDF
```

Con số **8 chỉ là upper bound sơ bộ**. Cần dùng benchmark thực và có thể chọn thấp hơn để bảo vệ p99, CPU quota, RSS và các tác vụ khác. Nếu tự khởi tạo semaphore `max=32` vì pod có 32 vCPU trong khi RAM không đủ, hệ thống có thể OOM dù throughput CPU vẫn chưa tới giới hạn.

### Nguy cơ “rehash storm”

Sau khi tăng memory cost, mỗi đăng nhập của tài khoản cũ có thể thực hiện:

1. **Verify** với bộ nhớ cũ;
2. **Hash lại** với bộ nhớ mới;
3. **CAS UPDATE** vào DB.

Trong một đợt người dùng đăng nhập ồ ạt, lượng KDF tăng đáng kể. **Không nên chạy verify và rehash mới song song không giới hạn**. Có thể defer việc nâng cấp hash khi load cao, nhưng chỉ khi vẫn bảo đảm state/authentication chính xác và có kế hoạch hoàn tất migration.

## 6. Benchmark phải đo cả độ trễ và tải đồng thời

Đo một lần `hash()` trên laptop rồi kết luận “RAM 128 MiB chỉ tốn 100 ms” là không đủ. Cần benchmark **trên lớp phần cứng và quota giống production**, với những tỷ lệ request và các tình huống thật:

| Nhóm đo | Cần thu thập |
| --- | --- |
| **Single hash** | p50/p95/p99 thời gian tạo verifier theo cấu hình `m,t,p` |
| **Verify hash cũ và mới** | Độ trễ, RAM, CPU, chính sách preflight/dispatch |
| **Login thường không cần rehash** | Latency tổng, DB và MFA orchestration |
| **Login có lazy rehash** | Hai phép KDF, DB CAS conflict, hiệu ứng burst |
| **Thay/reset password** | Hash mới, token/grant transaction, session invalidation |
| **Concurrent load** | Tải theo số phép KDF đang chạy, throughput, queue wait và backpressure |
| **Abuse / credential stuffing** | Request với nhiều account, account không tồn tại, dummy verifier |
| **Node/pod pressure** | RSS/peak RAM, cgroup OOM, swap, CPU throttle, GC pauses |
| **Cold start / scaling** | Nếu scale tăng số pod, tổng RAM và đồng bộ limiter có đủ không? |

**Định nghĩa ngân sách** trước benchmark: mục tiêu p95/p99 (theo trải nghiệm sản phẩm), số login/s cần chịu, RAM tối đa, timeout và tỉ lệ request bị hạn chế. Mức latency chấp nhận được của cổng nhân viên nội bộ có thể khác một dịch vụ tiêu dùng quy mô lớn.

### Ma trận thử nghiệm thay vì thử một chiều

Một bảng thử có thể gồm:

| Kịch bản | `m` (MiB) | `t` | `p` | Mục tiêu đánh giá |
| --- | ---: | ---: | ---: | --- |
| A — baseline lịch sử | 19 | 2 | 1 | Hiệu năng verifier cũ |
| B — tăng memory | 64 | 2 | 1 | Ảnh hưởng riêng của `m` |
| C — tăng time | 64 | 3 | 1 | Đánh đổi giữa `m` và `t` |
| D — tăng memory tiếp | 128 | 3 | 1 | Tải RAM, latency và throughput |
| E — thay parallelism | 64 | 3 | 2 | Ảnh hưởng `p` trên host thực |

**Đây là ma trận LAB, không phải lộ trình nâng cấp bắt buộc.** Các cấu hình phải thỏa các điều kiện hợp lệ của Argon2 và chính sách bảo mật hiện hành; kết quả benchmark mới quyết định lựa chọn.

### Đừng suy “nhiều RAM thì chắc chắn an toàn hơn X lần”

Từ `m=64 MiB` lên `m=128 MiB` làm ngân sách bộ nhớ mỗi phép tính khoảng gấp đôi, nhưng **không có nghĩa chi phí tấn công tăng đúng hai lần** trong mọi môi trường. Khả năng tối ưu hóa, time-memory trade-offs, loại phần cứng và tổ hợp `t,p` ảnh hưởng kết quả. Đánh giá bảo mật cần dựa trên nghiên cứu và mức đe dọa, không lấy phép nhân RAM làm lời hứa về số bit bảo mật tăng thêm.

## 7. Cấu hình policy có phiên bản, không rải hằng số khắp code

Một ứng dụng có thể lưu:

```text
CURRENT_HASH_POLICY_ID = "argon2id-m64-t3-p1-v1"

new_verifier:
    algorithm = argon2id
    version   = 19
    m         = 65536  # KiB
    t         = 3
    p         = 1
    salt_len  = 16     # byte
    hash_len  = 32     # byte

accepted_legacy_verifiers:
    argon2id with reviewed resource bounds
    bcrypt variant/cost supported by adapter
    scrypt N/r/p supported by adapter
    PBKDF2-HMAC algorithm/iterations supported by adapter
```

**Hai khái niệm khác nhau:**

- **Policy tạo hash mới:** một cấu hình được duyệt mà `hash_new()` sử dụng từ thời điểm rollout.
- **Policy đọc/xác minh hash cũ:** tập thuật toán/format/params được phép verify, gồm cả legacy đã lưu từ trước, nhưng phải nằm trong **giới hạn tài nguyên an toàn**.

Nếu bật `hash_new()` dùng `m=128 MiB` trong khi **verifier preflight** trên vài node vẫn giới hạn `m <= 64 MiB`, người dùng tạo/đổi mật khẩu ở node mới có thể **không đăng nhập được trên node cũ**. Vì vậy, thứ tự rollout phải chuẩn bị **khả năng đọc/verify** trước khi đổi chính sách tạo mới.

**Không lưu một số `memory_cost` vào DB rồi cho client tự thay bằng giá trị khác**. Tham số verify được lấy từ verifier đã lưu do server quản lý và phải được parse/giới hạn; cấu hình tạo mới nằm phía server, được phê duyệt qua release policy.

## 8. Định dạng Argon2id PHC và nguyên tắc đọc hash cũ

Argon2id thường có định dạng PHC tự mô tả. Ví dụ giả:

```text
OLD: $argon2id$v=19$m=19456,t=2,p=1$<salt-old>$<hash-old>
NEW: $argon2id$v=19$m=65536,t=3,p=1$<salt-new>$<hash-new>
```

Trong cả hai trường hợp, hàm verify phải:

1. Đọc bản ghi credential từ repository và **input policy** (ví dụ raw UTF-8 hoặc NFC) nếu ứng dụng có versioning.
2. **Kiểm tra format/algorithm/version và resource bounds** của PHC trước khi cho thư viện xử lý.
3. Áp dụng chuẩn hóa/encoding mật khẩu đúng với **policy của bản ghi ấy**.
4. Gọi `PasswordHasher.verify(saved_phc, candidate)`. Thư viện sử dụng `m,t,p,salt` trong PHC đã lưu; **không tạo salt mới khi verify**.
5. Phân biệt mismatch với verifier hỏng/lỗi thư viện. **Chỉ sau MATCH** mới xét upgrade và cho orchestration tiếp tục MFA/session.

**Không tự sửa `m=19456` thành `m=65536` trong chuỗi PHC cũ.** Derived hash đã được tính với `m=19456`; sửa tham số phá khả năng verify.

### Không dùng regex làm xác thực mật mã cuối cùng

Preflight có thể dùng parser/regex hoặc decoder PHC được kiểm thử để **đọc giới hạn chi phí**. Nhưng parser không thay thế thư viện Argon2id:

- Giới hạn độ dài PHC, alphabet, số lượng/độ dài tham số, salt, hash.
- Chỉ chấp nhận thuật toán/version nằm trong allowlist.
- Đánh giá `m,t,p` có hợp lệ và nằm trong RAM/CPU budget không.
- Nếu format bị hỏng, **fail closed**; không tự đoán một kiểu hash “gần giống”.
- Sau preflight, vẫn cần `verify()` từ thư viện đã được duyệt.

Trường hợp một verifier legacy có cost thấp hơn policy tạo mới thì **vẫn có thể được verify** để migrate. Ngược lại, một verifier có `m` vượt xa mức cho phép phải bị phân loại để điều tra hoặc hướng dẫn recovery; đừng để metadata bị sửa ép server cấp phát RAM vô hạn.

## 9. Python: minh họa chính sách memory cost với argon2-cffi

Ví dụ dưới sử dụng `argon2-cffi`. Nó cho thấy **cấu hình hasher mới khác cách verify hash cũ**, cách phát hiện cần nâng cost, và cách tạo một verifier mới với salt mới sau khi password đúng.

```python
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


@dataclass(frozen=True)
class KdfPolicy:
    memory_kib: int
    time_cost: int
    parallelism: int
    salt_len: int = 16
    hash_len: int = 32

    def build_hasher(self) -> PasswordHasher:
        return PasswordHasher(
            type=Type.ID,
            memory_cost=self.memory_kib,
            time_cost=self.time_cost,
            parallelism=self.parallelism,
            salt_len=self.salt_len,
            hash_len=self.hash_len,
        )


LEGACY = KdfPolicy(memory_kib=19456, time_cost=2, parallelism=1)
CURRENT = KdfPolicy(memory_kib=65536, time_cost=3, parallelism=1)

legacy_hasher = LEGACY.build_hasher()
current_hasher = CURRENT.build_hasher()

# Chỉ dùng password tổng hợp cho LAB; không in secret production.
password = "Practice-Password-Only-2026!"
old_verifier = legacy_hasher.hash(password)

# Hasher cấu hình NEW vẫn đọc tham số OLD từ stored PHC.
assert current_hasher.verify(old_verifier, password)

# Policy NEW nhận biết verifier cũ cần được nâng cấp.
assert current_hasher.check_needs_rehash(old_verifier)

# Chỉ vì ta vừa verify MATCH mới được hash từ password đã biết đúng.
new_verifier = current_hasher.hash(password)  # Salt mới.
assert current_hasher.verify(new_verifier, password)
assert not current_hasher.check_needs_rehash(new_verifier)
assert old_verifier != new_verifier
```

**Không nhầm test này với quyền đăng nhập:** trong ứng dụng thật, password MATCH mới chỉ là một bước. Cần kiểm tra account state, MFA, forced-change flag và session policy. Quan trọng hơn, `check_needs_rehash` so sánh policy thư viện/thuật toán/salt/hash lengths; nó **không quyết định liệu người dùng có bắt buộc phải đổi một mật khẩu đã bị lộ hay không**.

### Nếu password không khớp thì xử lý thế nào?

```python
def verify_password_only(stored_phc: str, candidate: str) -> bool:
    # PHẢI chạy preflight bounds/format trước khi gọi hàm này.
    try:
        current_hasher.verify(stored_phc, candidate)
    except VerifyMismatchError:
        return False  # Password không khớp.
    except (InvalidHashError, VerificationError):
        # Verifier hỏng/lỗi kỹ thuật: fail closed và telemetry riêng.
        return False
    return True
```

Trong production, trả `False` ở cả hai trường hợp là **phản hồi ngoài** có thể phù hợp để tránh enumeration; **trong telemetry nội bộ** phải phân biệt password sai với verifier hỏng, resource bounds bị vượt và dependency error. Bắt `VerifyMismatchError` **trước** `VerificationError` vì mismatch là một trường hợp cụ thể hơn.

## 10. Preflight giới hạn memory cost trước khi gọi KDF

Khi verifier nằm trong database, không nên giả định mọi byte trong nó luôn hợp lệ. Dữ liệu có thể bị corruption, nhập từ hệ thống legacy sai định dạng, hoặc bị sửa bởi đối tượng đã có quyền ghi. Một verifier có `m=999999999` có thể làm node cố cấp phát một lượng RAM vượt xa ngân sách.

Một **resource gate** cần kiểm tra định dạng và các giới hạn cho phép **trước** khi gọi Argon2id. Ví dụ Python dưới chỉ minh họa preflight cho format Argon2id hiện hành; production nên dùng parser/validation được kiểm thử và có chính sách riêng cho format legacy.

```python
import re
from dataclasses import dataclass
from enum import Enum


PHC_ARGON2ID = re.compile(
    r"\$argon2id\$v=(?P<v>\d{1,3})"
    r"\$m=(?P<m>\d{1,9}),t=(?P<t>\d{1,3}),p=(?P<p>\d{1,3})"
    r"\$(?P<salt>[A-Za-z0-9+/]{16,128})"
    r"\$(?P<digest>[A-Za-z0-9+/]{16,128})"
)


class PreflightStatus(str, Enum):
    ACCEPTED = "accepted"
    INVALID = "invalid"
    UNSUPPORTED = "unsupported"
    COST_REJECTED = "cost_rejected"


@dataclass(frozen=True)
class ResourceBounds:
    # Đây là policy LAB, không phải giới hạn tiêu chuẩn toàn cầu.
    min_memory_kib: int = 8192
    max_memory_kib: int = 262144
    min_time: int = 1
    max_time: int = 8
    min_parallelism: int = 1
    max_parallelism: int = 4


def preflight_argon2id(phc: str, bounds: ResourceBounds) -> PreflightStatus:
    if not isinstance(phc, str) or len(phc) > 512:
        return PreflightStatus.INVALID
    if not phc.startswith("$argon2id$"):
        return PreflightStatus.UNSUPPORTED

    match = PHC_ARGON2ID.fullmatch(phc)
    if match is None:
        return PreflightStatus.INVALID
    if int(match["v"]) != 19:
        return PreflightStatus.UNSUPPORTED

    memory = int(match["m"])     # KiB
    passes = int(match["t"])
    lanes = int(match["p"])

    if not (
        bounds.min_memory_kib <= memory <= bounds.max_memory_kib
        and bounds.min_time <= passes <= bounds.max_time
        and bounds.min_parallelism <= lanes <= bounds.max_parallelism
        and memory >= 8 * lanes
    ):
        return PreflightStatus.COST_REJECTED

    # Preflight chỉ xác nhận cấu trúc/cost theo policy.
    # Thư viện Argon2 vẫn phải verify format và hash mật mã cuối cùng.
    return PreflightStatus.ACCEPTED


LAB_BOUNDS = ResourceBounds()
assert preflight_argon2id(old_verifier, LAB_BOUNDS) is PreflightStatus.ACCEPTED
assert preflight_argon2id(new_verifier, LAB_BOUNDS) is PreflightStatus.ACCEPTED
```

**Các giới hạn của mã minh họa:**

- Regex không thay thế parser PHC production: còn phải kiểm tra encoding, độ dài thực của salt/hash sau giải mã, format tương thích và những quy tắc của thư viện.
- `m` và `t` có thể hợp lệ về thuật toán nhưng **không được phép theo ngân sách RAM/CPU của một cụm nhỏ**. Policy nên bám vào khả năng triển khai thực tế.
- Không nên lấy `bounds.max_memory_kib` đúng bằng cost **hiện tại** nếu còn các bản ghi legacy đã từng được tạo với cost lớn hơn. Khi đó hãy thiết kế adapter riêng hoặc đường recovery an toàn.
- Không được giảm `memory_cost` đang dùng chỉ vì nhìn thấy một verifier legacy có cost thấp. Việc đọc được hash yếu để nâng cấp không có nghĩa **tạo hash mới** với cùng cost yếu.
- Nếu production dùng pepper/Unicode input policy, đó là metadata và logic riêng; chỉ parse `m,t,p` chưa đủ để xác minh đúng.

**Không bao giờ sửa PHC trong bước preflight** theo kiểu `if m > allowed: m = allowed`: verifier được sinh từ một bộ tham số cụ thể. Tự giảm `m` rồi verify không chỉ sai về tính toán mà còn che giấu lỗi dữ liệu hoặc tấn công gây tốn tài nguyên.

## 11. Lazy rehash: nâng cost khi người dùng đăng nhập đúng

**Lazy rehash** là cơ chế tăng work factor/đổi thuật toán mà không cần biết mật khẩu hàng loạt. Khi người dùng đăng nhập:

1. Đọc verifier và metadata của **đúng credential**.
2. Xác minh mật khẩu bằng thuật toán và tham số **đã lưu**.
3. Nếu `MATCH`, xem chính sách hiện tại có cần nâng cấp không.
4. Nếu cần, **sinh verifier mới từ mật khẩu vừa xác minh đúng** bằng cost hiện hành và salt mới.
5. Ghi verifier mới **có điều kiện** bằng `credential_version` hoặc so giá trị hash cũ.
6. Nếu CAS fail, **không ghi đè** dữ liệu mới hoặc coi đó là lý do bỏ qua MFA.

```mermaid
flowchart TD
    A[Nhận request login] --> B[Admission / rate limit / giới hạn input]
    B --> C[Đọc verifier và input_policy theo account]
    C --> D[Preflight format + giới hạn m,t,p]
    D --> E[Verify với params đã lưu]
    E --> F{Password MATCH?}
    F -->|Không| G[Từ chối chung; telemetry phù hợp]
    F -->|Có| H[Kiểm tra account state và MFA policy]
    H --> I{Policy cần rehash?}
    I -->|Không| J[Tiếp tục xác thực / quản lý phiên]
    I -->|Có| K{Có đủ ngân sách KDF cho rehash?}
    K -->|Không| L[Để lại verifier cũ, ghi metric và thử lần sau]
    K -->|Có| M[Hash password đã verify với m mới + salt mới]
    M --> N[CAS verifier + input_policy + version]
    N --> O{Commit thành công?}
    O -->|Có| J
    O -->|Không| P[Không ghi đè; đánh giá state mới]
    L --> J
    P --> J
```

**Đây là sơ đồ khái niệm.** Một cuộc đăng nhập thành công từ password cũ **không nên tự cấp full session** nếu MFA chưa hoàn tất, account bị buộc đổi password hoặc credential đã bị thay trong lúc request đang xử lý. Tùy threat model, có thể **thực hiện rehash sau khi toàn bộ xác thực đã đủ**, hoặc dùng worker/mô hình xử lý đồng bộ theo điều kiện. Nếu chọn defer việc rehash, **không lưu plaintext password vào hàng đợi bền vững** để hash sau khi request đã kết thúc.

### Lúc nào không nên rehash?

- Password **không khớp**, verifier **không hợp lệ**, hoặc account không thể xác minh đúng.
- Người dùng đã bị yêu cầu **thay mật khẩu đã lộ**. Rehash cùng password bị lộ **không** làm bí mật đó an toàn.
- Ngân sách KDF đã chạm ngưỡng và việc chạy thêm hash có thể OOM; có thể defer theo policy, không bỏ limiter.
- Luồng auth đã phát hiện credential version hoặc security event thay đổi, nên hash cũ không còn là bản ghi hiện hành.
- Input policy legacy chưa được xác định; không tự đổi normalization theo mặc định mới mà chưa verify đúng cách.
- Thuật toán legacy không được hỗ trợ theo allowlist; phải điều tra/migrate bằng kênh có chứng cứ, không tự fallback SHA-256.

## 12. CAS/transaction: chống ghi đè mật khẩu mới trong lúc nâng cost

Một cuộc đua dễ xảy ra:

```text
T0: DB có verifier H0 (m=19456), credential_version=7.

Login:
    đọc H0/v7, verify password hiện tại đúng,
    bắt đầu tính H1 (m=65536) để nâng memory cost.

Password reset:
    người dùng hoàn tất recovery đủ quyền,
    tạo password MỚI và verifier H2 (m=65536),
    cập nhật DB thành H2/v8.

Login:
    nếu UPDATE verifier=H1 không điều kiện
    -> GHI ĐÈ H2, khôi phục password cũ!

CAS:
    UPDATE ... WHERE credential_version=7
    -> 0 dòng vì DB đã là v8; H1 bị bỏ.
```

### SQL cập nhật verifier có điều kiện

```sql
-- Ví dụ PostgreSQL. Chỉ gọi sau khi verify password đúng
-- và sau khi đã tạo verifier mới ở bộ nhớ tin cậy.
UPDATE password_credentials
SET password_verifier = :new_phc,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_verifier = :previous_phc
RETURNING credential_version;
```

**Quy tắc xử lý:**

- UPDATE **1 dòng, transaction commit**: nâng cost thành công.
- UPDATE **0 dòng**: có thể phiên bản/hash đã thay do change/reset/recovery hoặc luồng khác. **Không retry UPDATE không điều kiện**.
- UPDATE bị lỗi DB: không ghi plaintext để “retry sau”; đo lỗi và giữ account xử lý an toàn.
- Với rehash cùng password, **không cập nhật `password_changed_at`**, không xóa `password_change_required` và không tự tăng `auth_epoch` trừ khi policy đã xác định khác.
- Khi cờ bảo mật hoặc security event thay đổi đồng thời, orchestration phải **kiểm tra lại auth epoch và trạng thái** trước khi cấp session, không chỉ dựa vào kết quả rehash.

Một transaction **đổi password thật** cần bổ sung kiểm tra quyền, token/grant một lần, password policy, cập nhật `auth_epoch`, forced-change flag và audit/outbox. Đừng trộn thay mật khẩu với lazy rehash rồi vô tình cho phép một request login cũ sửa các trạng thái bảo mật ấy.

### Sơ đồ sequence khi rehash đụng password change

```mermaid
sequenceDiagram
    participant L as Login
    participant DB as Credential DB
    participant R as Reset/Change
    L->>DB: Đọc H0, v7, m cũ
    L->>L: Verify password cũ MATCH
    R->>DB: Đọc v7, kiểm tra quyền đổi
    R->>R: Hash password mới thành H2
    R->>DB: CAS v7 -> H2, v8
    DB-->>R: Commit thành công
    L->>L: Hash cùng password cũ thành H1
    L->>DB: CAS v7 -> H1
    DB-->>L: 0 dòng, conflict
    Note over L,DB: Không ghi H1 đè lên H2
```

**CAS bảo vệ tính nhất quán của credential**, không tự thay thế cơ chế bảo vệ session, rate limiter, MFA hay recovery proof.

## 13. Python: điều phối upgrade có điều kiện (pseudocode repository)

Đoạn dưới tách **lõi mật mã** khỏi **repository và auth orchestration**. Các API `repo`, `admission` và `session_policy` là interface giả định. Quan trọng là việc verify và rehash không được tự cấp quyền, và việc ghi phải CAS.

```python
from dataclasses import dataclass
from enum import Enum
import unicodedata


class UpgradeStatus(str, Enum):
    NO_MATCH = "no_match"
    MATCH_NO_UPGRADE = "match_no_upgrade"
    MATCH_UPGRADED = "match_upgraded"
    MATCH_DEFERRED = "match_deferred"
    MATCH_CONFLICT = "match_conflict"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class CredentialRecord:
    account_id: str
    password_verifier: str
    input_policy: str
    credential_version: int
    auth_epoch: int


def normalize_for_record(password: str, policy: str) -> str:
    if policy == "utf8-nfc-v1":
        return unicodedata.normalize("NFC", password)
    if policy == "utf8-raw-v0":
        return password
    raise ValueError("unsupported input policy")


def upgrade_after_verified_login(
    account_id: str,
    candidate: str,
    *,
    repo,
    admission,
    kdf_budget,
    session_policy,
) -> UpgradeStatus:
    # admission phải kiểm soát nguồn/account/global TRƯỚC KDF.
    if not admission.allow(account_id):
        return UpgradeStatus.UNAVAILABLE

    record = repo.read_credential(account_id)
    if record is None:
        return UpgradeStatus.NO_MATCH

    # Phải chặn verifier cost quá cao TRƯỚC verify.
    status = preflight_argon2id(record.password_verifier, LAB_BOUNDS)
    if status is not PreflightStatus.ACCEPTED:
        return UpgradeStatus.UNAVAILABLE

    try:
        prepared_old = normalize_for_record(candidate, record.input_policy)
        current_hasher.verify(record.password_verifier, prepared_old)
    except VerifyMismatchError:
        return UpgradeStatus.NO_MATCH
    except (InvalidHashError, VerificationError, ValueError):
        return UpgradeStatus.UNAVAILABLE

    # Password MATCH chưa đủ để cấp session:
    # check account state/MFA/session trong orchestration.
    session_policy.record_password_match(account_id, record.auth_epoch)

    needs_upgrade = (
        record.input_policy != "utf8-nfc-v1"
        or current_hasher.check_needs_rehash(record.password_verifier)
    )
    if not needs_upgrade:
        return UpgradeStatus.MATCH_NO_UPGRADE

    # Không tạo hash mới khi KDF budget không đủ.
    # Budget phải được áp cho cả verify và hash thật.
    if not kdf_budget.allow_additional_hash():
        return UpgradeStatus.MATCH_DEFERRED

    prepared_new = unicodedata.normalize("NFC", candidate)
    fresh_verifier = current_hasher.hash(prepared_new)  # Salt mới.

    # API repo phải bảo đảm CAS nguyên tử và không cập nhật
    # password_changed_at/forced-change flag như đổi password thật.
    committed = repo.cas_rehash_credential(
        account_id=record.account_id,
        expected_version=record.credential_version,
        expected_verifier=record.password_verifier,
        new_verifier=fresh_verifier,
        new_input_policy="utf8-nfc-v1",
    )
    if not committed:
        # Orchestration phải kiểm tra lại auth_epoch/state;
        # không mặc định tiếp tục cấp session từ stale password.
        return UpgradeStatus.MATCH_CONFLICT
    return UpgradeStatus.MATCH_UPGRADED
```

**Giới hạn quan trọng:** code trên là **mã minh họa luồng, không thể chạy độc lập** vì các API repo/admission/budget/session chưa được định nghĩa. Nó cố ý chỉ trả trạng thái; việc có được đăng nhập hay không vẫn phải do **auth orchestration** kiểm tra account state, MFA và session policy. Trong implementation thật còn phải giới hạn input bytes, xác thực identifier, bảo vệ thời gian phản hồi account không tồn tại, xử lý timeout và kiểm soát concurrent KDF.

**Lưu ý thứ tự:** kiểm tra budget trước khi chạy *mỗi* phép KDF, kể cả verify. Đoạn minh họa dùng `admission.allow` trước verify và `kdf_budget.allow_additional_hash` trước hash mới; production nên có một **bounded KDF execution wrapper duy nhất** bao quanh cả verify/rehash để không tạo hai đường tiêu tài nguyên khác nhau.

Nếu `MATCH_CONFLICT`, không được dựa riêng kết quả password verify cũ để phát full session: một password reset đã commit có thể khiến yêu cầu đăng nhập trước đó trở thành stale. Có thể đọc lại credential/auth epoch và thực hiện chính sách xác thực lại phù hợp.

## 14. Triển khai nhiều node: thứ tự rollout an toàn

Một deployment có nhiều phiên bản app cần xử lý giai đoạn **node cũ và node mới cùng phục vụ request**. Thứ tự an toàn mang tính nguyên tắc:

```mermaid
flowchart TD
    A[Đánh giá threat model + benchmark + capacity] --> B[Định nghĩa current policy và accepted verifier bounds]
    B --> C[Deploy khả năng VERIFY hash cũ và cost mới tới mọi node]
    C --> D[Canary + đo lỗi, p99, RAM, KDF concurrency]
    D --> E{Verifier mới đã được mọi node hỗ trợ?}
    E -->|Không| F[Chưa bật hash mới, sửa khả năng tương thích]
    E -->|Có| G[Bật hash_new với memory cost mới cho phạm vi nhỏ]
    G --> H[Canary registration/change/reset + rehash có giới hạn]
    H --> I{SLO và bảo mật đạt?}
    I -->|Không| J[Tạm ngừng tạo hash mới / rehash; vẫn VERIFY hash đã phát]
    I -->|Có| K[Mở dần rollout và đo tỉ lệ migration]
    K --> L[Duy trì adapter verify legacy và kế hoạch sunset]
```

### Vì sao cần hỗ trợ đọc trước khi ghi?

Giả sử:

- Node A đã tăng `memory_cost` lên 128 MiB và cho tạo hash mới;
- Node B chạy preflight cũ chặn mọi `m > 64 MiB`.

Người dùng reset password qua node A, sau đó login qua node B và bị từ chối dù password đúng. Đây là **lỗi triển khai trong giai đoạn hỗn hợp phiên bản**, không phải password hash bị hỏng. Vì vậy cần canary các đường register, reset, change, login và MFA trên **mọi loại node và vùng** trước khi mở ghi policy mới.

### Chiến lược rollout gợi ý

| Giai đoạn | Hành động | Mốc kiểm tra |
| --- | --- | --- |
| 0 — Inventory | Đếm verifier theo algorithm/memory cost/time/parallelism và input policy | Không log full verifier hoặc password |
| 1 — Read compatibility | Mở rộng parser/allowlist cho cost mới, giữ verify cũ | Các node đọc được hash cũ/mới |
| 2 — Load benchmark | Test single, concurrent, stress, rehash storm | Peak RAM, p99, OOM, throughput đạt ngân sách |
| 3 — Canary writes | Chỉ một phần user/password mới dùng cost mới | Login qua mọi node, không lỗi rollback |
| 4 — Controlled lazy rehash | Bật rehash có quota và CAS | Tỉ lệ upgrade tăng, conflict/errors trong ngưỡng |
| 5 — Expansion | Tăng traffic theo từng vòng | Không vượt RAM/KDF budget |
| 6 — Long-tail strategy | Xử lý tài khoản lâu không đăng nhập theo policy | Không bắt reset hàng loạt chỉ để tăng cost nếu chưa đánh giá |

**Đừng thay toàn bộ production chỉ vì một phép benchmark đơn lẻ qua ngưỡng p95.** Memory pressure phụ thuộc đồng thời, scheduling, số user login, hành vi bot và quá trình scale.

## 15. Rollback: giảm cấu hình mới không “giảm” hash đã tạo

Giả sử đã phát 20.000 verifier với `m=128 MiB`. Sau đó phát hiện một nhóm node chỉ có 1 GiB RAM và không thể chịu tải khi verify các hash này.

Thao tác:

```text
Set CURRENT_MEMORY_COST = 65536 KiB
```

**chỉ khiến các verifier mới** (được tạo từ lúc đổi policy) dùng 64 MiB; **20.000 verifier đã được tạo với 128 MiB vẫn yêu cầu verify theo `m=128 MiB`**.

Các hướng xử lý tùy rủi ro:

1. **Giảm/constrain concurrency** trên node, tăng RAM capacity hoặc điều phối các request tới pool xử lý phù hợp.
2. **Tạm dừng lazy rehash** sang cost cao trong lúc đánh giá, không phá khả năng verify verifier đã phát.
3. **Bảo đảm tất cả node vẫn đọc được format và đủ RAM** cho hash hiện hữu trước khi rollback code.
4. Nếu thực sự phải hạ cost những verifier đã phát, cần **password đúng** để rehash với chính sách mới, hoặc quy trình đặt lại mật khẩu đủ quyền; không sửa `m` trong PHC.
5. Đánh giá tác động bảo mật của việc hạ cost, ghi quyết định/phạm vi/thời hạn rõ ràng; không giảm âm thầm để che lỗi capacity.

**Rollback chính sách tạo hash không đồng nghĩa rollback dữ liệu.** Đây là lý do thứ tự rollout “verify trước, write sau” và năng lực vận hành đủ RAM là yêu cầu quan trọng.

## 16. Scrypt: memory cost không phải một biến `m` duy nhất

Scrypt cũng là một KDF memory-hard, nhưng giao diện thường sử dụng:

| Tham số | Vai trò |
| --- | --- |
| `N` | CPU/memory cost, thường là lũy thừa của 2 theo API |
| `r` | Block size, ảnh hưởng bộ nhớ |
| `p` | Parallelization/work factor |
| `salt` | Ngẫu nhiên riêng cho mỗi verifier |
| `dklen` | Độ dài khóa/hash dẫn xuất |

Một xấp xỉ bộ nhớ cho lõi scrypt là:

\[
\mathrm{memory}\ \approx 128\,N\,r\ \mathrm{bytes}
\]

Ví dụ:

```text
N = 2^14 = 16384, r = 8:
    memory ~ 128 * 16384 * 8 = 16 MiB

N = 2^15 = 32768, r = 8:
    memory ~ 32 MiB

N = 2^16 = 65536, r = 8:
    memory ~ 64 MiB
```

Đây là **ước tính thành phần bộ nhớ**, không phải RSS thực tế. Các bộ đệm bổ sung, `p`, môi trường và cách triển khai có thể làm bộ nhớ/CPU thực khác. Với Python `hashlib.scrypt`, còn có `maxmem` giới hạn bộ nhớ theo backend; cấu hình `N,r,p` không thể tăng vô hạn rồi mong thư viện tự cân bằng.

### Ví dụ nâng tham số scrypt có ghi metadata

```python
import hashlib
import secrets


def scrypt_hash_new(password_bytes: bytes, *, n: int, r: int, p: int):
    # Caller phải kiểm tra policy/cost/memory budget trước khi gọi.
    salt = secrets.token_bytes(16)
    key = hashlib.scrypt(
        password_bytes,
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=32,
        maxmem=128 * 1024 * 1024,  # LAB bound; không phải chuẩn chung.
    )
    return {
        "algorithm": "scrypt",
        "n": n,
        "r": r,
        "p": p,
        "salt": salt,
        "key": key,
    }


old_record = scrypt_hash_new(
    b"demo-password-only", n=2**14, r=8, p=1
)
# Không cập nhật old_record["n"] thành 2**16 để "nâng"!
# Verify phải dùng old_record n/r/p/salt và derived key.
# Chỉ sau verify MATCH mới tạo record mới có n mới + salt mới.
```

**Scrypt và Argon2id không dùng cùng đơn vị cấu hình**, nên không thể đổi `m=65536` Argon2id thành `N=65536` scrypt rồi kết luận bộ nhớ/chi phí bằng nhau. Cần benchmark từng thuật toán.

## 17. Bcrypt và PBKDF2: không có memory cost tương đương Argon2id

Bcrypt và PBKDF2 vẫn là password hashing/KDF có thể được sử dụng trong các điều kiện phù hợp, nhưng **không có một tham số `memory_cost` cùng ý nghĩa với Argon2id**:

| Thuật toán | Work factor chính | Có thể “chỉ tăng memory cost” không? |
| --- | --- | --- |
| **Argon2id** | `m,t,p` | **Có tham số memory riêng** |
| **scrypt** | `N,r,p` | **Memory phụ thuộc tổ hợp tham số**, không có `m` như Argon2id |
| **bcrypt** | Cost logarit/`rounds` | Không; tăng cost chủ yếu tăng công việc tính toán |
| **PBKDF2-HMAC** | PRF + iteration count | Không; tăng iterations chủ yếu tăng CPU work |

Nếu yêu cầu nghiệp vụ là **đưa thêm bộ nhớ vào phép đoán ngoại tuyến**, không thể chỉ đổi `bcrypt rounds` rồi gọi đó là memory-hardness tương đương Argon2id. Đối với hệ thống được phép chuyển thuật toán, cần thiết kế **migration từ bcrypt/PBKDF2 sang Argon2id hoặc scrypt** sau khi verify đúng mật khẩu hoặc qua reset có chứng cứ. Với môi trường cần tuân thủ thuật toán nhất định, chọn cost theo tài liệu áp dụng chứ không giả vờ có memory cost như Argon2id.

**Bcrypt truyền thống có giới hạn đầu vào khoảng 72 byte**; một số thư viện/phiên bản cắt, phiên bản khác có thể từ chối. Nếu migration bcrypt sang Argon2id, phải biết encoding, xử lý Unicode và hành vi legacy, không âm thầm thay phép tiền xử lý rồi làm user không login được.

## 18. Unicode, salt, pepper và phiên bản chính sách đầu vào

Một lần nâng memory cost vẫn phải giữ đúng hợp đồng password input:

```text
stored verifier:
    algorithm = argon2id
    PHC m/t/p + salt + hash
    input_policy = utf8-raw-v0 hoặc utf8-nfc-v1
    credential_version = v

verify:
    apply input_policy đã lưu
    -> KDF(candidate, salt + m/t/p từ verifier cũ)

rehash (chỉ sau MATCH):
    apply input_policy MỚI
    -> KDF(candidate, salt mới + m/t/p mới)
    -> CAS verifier + input_policy + credential_version
```

Nếu `é` được lưu trước đây dưới dạng `U+0065 U+0301` (decomposed) và hệ thống mới tự áp NFC trước **verify legacy**, password đó có thể không khớp hash cũ. **Đừng kết luận cần tăng memory cost khi thực ra đang có lỗi Unicode normalization.**

| Thành phần | Khi nâng memory cost |
| --- | --- |
| **Salt** | Tạo mới cho mỗi verifier rehash, lưu cùng hash |
| **Input normalization** | Verify theo policy **cũ**, rehash theo policy mới sau MATCH |
| **Pepper** | Không tự thay key/version chỉ vì `m` đổi; nếu có rotation thì cần kế hoạch riêng |
| **Verifier algorithm/version** | Không sửa nhãn; dùng đúng parser/adapter |
| **Credential version** | CAS để chống ghi đè password mới |
| **Password changed timestamp** | Không thay chỉ vì rehash cùng password |

Đừng lưu mật khẩu rõ hay bản sao normalization trong log, tracing, queue nhằm “rehash dần vào ban đêm”. **Không thể hash lại offline từ verifier cũ** nếu không có mật khẩu ứng viên; chạy một batch sửa `m` trong DB sẽ phá tính đúng đắn.

## 19. Bảo vệ đăng nhập khi rehash làm tăng số phép KDF

Một lần login sau nâng cost thường có **hai bước tốn chi phí**: verify bằng `m` cũ rồi hash mới bằng `m` mới. Kẻ tấn công có thể spam account để làm CPU/RAM cạn, kể cả nếu họ không biết password; chỉ riêng verify thất bại cũng gây tải.

Một hệ thống cần kết hợp:

1. **Admission rate limit trước KDF** theo IP/prefix tin cậy, attempted identifier, tenant và tổng dịch vụ.
2. **Bounded KDF worker pool** cho cả verify và hash mới; đo số phép đang chạy và peak RAM.
3. **Queue ngắn, có giới hạn**, timeout và backpressure; tuyệt đối không persist plaintext password vào queue.
4. **Verifier preflight** trước khi cấp phát bộ nhớ theo `m,t,p`; dữ liệu cost bất thường phải fail closed.
5. **Rehash có quota**: có thể ưu tiên login thường và trì hoãn rehash ở lúc tải cao, nhưng không dùng đây làm lý do cho các tài khoản bị buộc đổi do password compromise.
6. **MFA và account state** sau khi password MATCH, không cấp full session trước khi đủ yếu tố.
7. **Giám sát account enumeration** qua thời gian phản hồi, thông báo lỗi, status code và đường dummy verification.

### Dummy verifier và bộ nhớ

Để hạn chế enumeration qua timing, một số hệ thống verify một **dummy verifier hợp lệ** cho account không tồn tại. Khi nâng memory cost:

- Nếu dummy verifier vẫn dùng cost rất nhẹ, thời gian request không tồn tại có thể khác nhiều so với hash mới.
- Nếu dummy verifier luôn dùng cost cao nhất, request tới vô số identifier giả có thể tạo **DoS tài nguyên**.
- Rate limiting, worker budget và cách chọn chính sách dummy phải được đánh giá cùng nhau; không thể hứa constant-time toàn API chỉ từ việc chạy một dummy KDF.

Không tự tạo dummy verifier mới ở mỗi request chưa xác thực. Với hệ thống dùng nhiều loại cost legacy, cần đo latency/timing và bảo vệ tài nguyên trong trạng thái hỗn hợp.

## 20. Metrics, cảnh báo và tiêu chí hoàn tất migration

**Đừng coi “đã đổi cấu hình” là đồng nghĩa “toàn bộ database đã nâng memory cost”.** Cần theo dõi tỷ lệ verifier theo tham số đã lưu và kết quả khi chạy:

| Chỉ số | Ý nghĩa và giới hạn |
| --- | --- |
| `verifier_memory_cost_distribution` | Số bản ghi theo `m`/policy; không log full PHC |
| `password_verify_duration_ms` p50/p95/p99 | Độ trễ verify hash cũ/mới |
| `password_hash_duration_ms` p50/p95/p99 | Độ trễ hash mới/lazy rehash |
| `kdf_inflight`, `kdf_queue_depth` | Ngân sách đồng thời và nguy cơ backlog |
| `kdf_peak_rss_bytes` / OOM kills | Áp lực RAM thực tế |
| `rehash_eligible_total` | Số verifier cần nâng sau verify |
| `rehash_success_total` | Số bản ghi đã nâng thành công |
| `rehash_deferred_total` | Tải cao hoặc policy cho phép hoãn |
| `rehash_cas_conflict_total` | Cạnh tranh với password change/reset hoặc rehash khác |
| `verify_invalid_format_total` | Verifier hỏng hoặc parser/rollout không tương thích |
| `verify_cost_rejected_total` | Verifier ngoài resource bounds; cần điều tra |
| `legacy_algorithm_count` | Phần còn lại bcrypt/scrypt/PBKDF2 |
| `auth_failure_rate`, `MFA_failure_rate` | Có lỗi UX, retry, sai password hoặc rủi ro takeover |

**Log/metrics không chứa password, full verifier, token, pepper hay TOTP seed.** Có thể lưu metadata algorithm/`m,t,p` ở nơi vận hành có quyền kiểm soát để lập biểu đồ migration; cần giảm khả năng gắn dữ liệu này với account cụ thể nếu không cần cho điều tra.

### Kết thúc rollout nghĩa là gì?

Cần đạt **đồng thời**:

- Người dùng có verifier cũ vẫn xác minh được.
- Verifier mới được mọi node chấp nhận, không có lỗi preflight giả.
- RAM peak, p99, KDF queue, throughput và recovery hoạt động trong ngân sách.
- Lazy rehash/cost migration tiến triển có kiểm soát, không tạo overload.
- Không có phiên cũ được cấp quyền từ password đã bị đổi đồng thời.
- Đã có kế hoạch với tài khoản **không đăng nhập lâu ngày** mà không yêu cầu reset đại trà vô căn cứ.
- Có khả năng tiếp tục rollback **mà vẫn đọc được hash đã phát**.

## 21. Các lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Khắc phục |
| --- | --- | --- |
| Nghĩ tăng `memory_cost` trong config sẽ nâng hash DB | Hash cũ vẫn có `m` cũ | Lazy rehash sau verify MATCH hoặc reset hợp lệ |
| Sửa `m` trong chuỗi PHC cũ | Không còn verify được mật khẩu đúng | Sinh verifier mới từ password đúng, salt mới |
| Đặt memory cost từ KiB thành MiB | Cấu hình sai hàng nghìn lần, OOM hoặc lỗi | Quy ước đơn vị rõ, test `65536 KiB = 64 MiB` |
| Nhân `m` với `p` như thể mỗi lane dùng nguyên `m` | Ước tính RAM sai | Hiểu mô hình bộ nhớ Argon2, đo RSS thực tế |
| Tăng `m` mà không giới hạn KDF concurrency | RAM/OOM dưới credential stuffing | Bounded pool, rate limit, canary và capacity |
| Chỉ benchmark một hash trên laptop | Thiếu dữ liệu peak load và p99 | Benchmark nhiều mức đồng thời và điều kiện production |
| Node mới tạo hash `m` cao, node cũ chặn `m` cao | Người dùng login chập chờn theo node | Rollout **verify compatibility trước** |
| Rollback chỉ giảm config mới | Hash đã phát vẫn cần RAM cao để verify | Capacity/compatibility plan cho dữ liệu đã phát |
| Parser chấp nhận verifier `m` cực lớn | Resource-exhaustion từ dữ liệu hỏng/tampered | Preflight budget trước KDF |
| Parser chặn toàn bộ hash legacy `m` thấp | Người dùng cũ không login để migrate | Phân tách verify allowlist và create policy |
| Hash lại mọi password bằng script từ stored hash | Không thể tái tạo mật khẩu gốc | Chỉ rehash sau verify hoặc reset |
| Login rehash UPDATE không có CAS | Ghi đè lần đổi/reset password mới | `credential_version`/old-verifier match |
| Lazy rehash làm thay `password_changed_at` | Sai audit/lịch sử và chính sách đổi mật khẩu | Phân biệt user change và storage upgrade |
| Password đã bị lộ chỉ được rehash với m mới | Attacker vẫn biết password | Yêu cầu password **mới**, xử lý session/MFA |
| Tự bật rehash qua queue có plaintext | Tạo kho bí mật bị lưu bền vững | Hash trong request context/worker tin cậy, không persist secret |
| Giảm cost tùy tiện khi thấy timeout | Làm yếu bảo vệ mà không giải quyết nguyên nhân | Điều chỉnh admission, capacity và policy đã đánh giá |
| Dùng time cost của bcrypt/PBKDF2 làm memory cost | Sai mô hình thuật toán | Benchmark/chọn KDF đúng và migrate có kiểm soát |
| Không có cảnh báo CAS conflict/malformed verifier | Lỗi dữ liệu kéo dài hoặc bug race | Metrics và mã lỗi nội bộ an toàn |

## 22. Tình huống thực tế

### Tình huống A — Cấu hình mới chỉ áp cho tài khoản mới

Đội triển khai tăng memory cost lên 128 MiB nhưng kiểm tra DB thấy 90% verifier vẫn có `m=19 MiB`.

**Phân tích:** điều này bình thường nếu chỉ đổi policy tạo hash mới. Bật lazy rehash có kiểm soát sau verify đúng; không đổi metadata cũ và không buộc mọi user reset chỉ để cải thiện storage cost khi chưa có đánh giá riêng.

### Tình huống B — Hash được tạo ở node A không verify được ở node B

Node A chấp nhận `m=128 MiB` nhưng node B có preflight `max_memory=64 MiB`. Login thành công hoặc thất bại tùy load balancer.

**Phân tích:** rollout sai thứ tự. Cho tất cả node đọc/verifier cost mới trước khi bật tạo hash với policy mới. Kiểm thử cả registration/reset/change và login qua từng loại node.

### Tình huống C — RAM tăng sau deployment

Server có 2 GiB RAM, cho chạy 32 phép Argon2id 128 MiB đồng thời. Node OOM khi bot tạo burst đăng nhập.

**Phân tích:** riêng vùng nhớ KDF lý thuyết đã ~4 GiB, vượt giới hạn pod trước khi tính overhead. Giảm concurrency/queue, mở rộng capacity, rate limit trước KDF và benchmark lại. Không chạy KDF trực tiếp không giới hạn trên web worker.

### Tình huống D — Password reset trùng lúc rehash

Login đọc verifier cũ, đang hash lại với `m` mới. Cùng lúc người dùng reset password thành công.

**Phân tích:** CAS theo credential version và hash cũ phải làm rehash stale thất bại. Không retry UPDATE không điều kiện hoặc coi rehash thành công là user đã đổi password.

### Tình huống E — Cần rollback cấu hình vì p99 cao

Đội giảm `m` tạo mới từ 128 về 64 MiB nhưng các account đã đổi trong canary tiếp tục cần 128 MiB để login.

**Phân tích:** cấu hình create policy và verifier đã phát là hai lớp khác nhau. Giữ năng lực verify các hash mới đã tồn tại; đánh giá capacity và nếu cần có quy trình rehash có chứng cứ, không sửa PHC.

### Tình huống F — Bị lộ password rõ

Người dùng có password đã xuất hiện trong dữ liệu rò rỉ. Hệ thống chỉ tăng Argon2id memory cost từ 19 lên 64 MiB rồi bỏ cờ cảnh báo.

**Phân tích:** đây là xử lý không đủ. Password vẫn là bí mật đã bị biết; phải yêu cầu người dùng đặt password **khác**, có step-up/recovery phù hợp và thu hồi phiên rủi ro. Rehash chỉ bảo vệ verifier trước tấn công offline.

### Tình huống G — Legacy hash cost rất cao nhưng máy mới nhỏ

Một số account có `m=256 MiB` từ một đời triển khai khác, trong khi chính sách hiện tại tạo mới 64 MiB.

**Phân tích:** verifier legacy không phải “lỗi” chỉ vì cost lớn hơn chính sách hiện hành. Nhưng nếu node không đủ RAM để verify, cần route/pool phù hợp hoặc recovery theo policy; không giảm `m` trong chuỗi để đạt giới hạn.

### Tình huống H — Migrate cả normalization và memory cost

Verifier cũ dùng raw UTF-8 với dấu tiếng Việt; policy mới dùng NFC và memory cost cao hơn. User nhập cùng mật khẩu trên bộ gõ khác.

**Phân tích:** phải verify đúng input policy cũ trước; sau MATCH mới tạo verifier mới theo NFC/`m` mới, CAS cập nhật cả hash và policy. Không nhầm lỗi byte encoding với lỗi tham số memory.

### Tình huống I — Hệ thống có bcrypt và PBKDF2

Nhóm muốn “tăng RAM cho mọi password hash” bằng cách thêm field `memory_cost=65536` vào bảng credential cũ.

**Phân tích:** bcrypt/PBKDF2 không có cùng memory knob; field mới không làm algorithm trở thành memory-hard. Phải chọn chiến lược migrate sang Argon2id/scrypt cho bản ghi được phép, hoặc tăng cost legacy theo ràng buộc riêng.

### Tình huống J — Deferred rehash khi tải cao

Ứng dụng xác minh password đúng nhưng phát hiện hàng đợi KDF đã vượt ngưỡng nên bỏ qua rehash nâng memory cost cho request này.

**Phân tích:** có thể chấp nhận theo chính sách nếu verifier cũ vẫn được phép và không có password-compromise event cần thay bí mật. Ghi metric deferred; không hứa đã nâng, không lưu password trong queue để chạy sau.

### Tình huống K — Account không tồn tại làm nóng KDF

Để chống enumeration, mọi email không tồn tại đều chạy dummy Argon2id với m mới 256 MiB. Bot gửi hàng nghìn email ngẫu nhiên.

**Phân tích:** timing hardening làm tăng bề mặt DoS. Cần limit trước KDF, worker budget, mô hình dummy hợp lý và test latency thực; không dùng một dummy computation nặng vô hạn.

### Tình huống L — Parser bỏ qua cost tampered

Một verifier có `m=999999999` được đưa thẳng vào Argon2 mà không preflight.

**Phân tích:** fail closed, chặn trước KDF, cảnh báo bất thường và kiểm tra quyền ghi DB. Không “tạm verify bằng `m` thấp hơn” hoặc bỏ hash.

## 23. Bảng kiểm thiết kế và kiểm thử

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Đã phân biệt `m,t,p` của Argon2id chưa? | Hiểu `m` tính bằng KiB, `t` passes, `p` lanes |
| Đã nêu mục tiêu chống offline guessing và bảo vệ online chưa? | Không coi memory cost thay rate limit/MFA |
| Đã benchmark cấu hình mới trên hạ tầng tương tự production chưa? | Có số liệu p95/p99, RSS, throughput, concurrent KDF |
| Đã tính RAM cho peak concurrency và headroom chưa? | Không vượt pod/cgroup limit, có worker cap |
| Có policy tạo hash mới và allowlist verify cũ riêng không? | Legacy verifier vẫn xác minh, hash mới theo policy mới |
| Có kiểm tra format/`m,t,p` trước verify không? | Không để cost tampered gây OOM |
| Đã rollout khả năng verify trước khi bật hash mới chưa? | Mọi node có thể đọc PHC cost mới |
| Có rehash chỉ sau verify đúng không? | Không cố rehash từ hash cũ, không rehash password sai |
| Có salt mới và metadata đúng cho verifier mới không? | PHC lưu cost/salt/hash hiện hành |
| Có CAS theo credential version và old verifier không? | Không ghi đè password change/reset |
| Có tránh sửa `password_changed_at` khi lazy rehash không? | Storage upgrade không giả thành đổi bí mật |
| Có giữ forced-change/recovery flags khi rehash không? | Rehash không xóa trạng thái bảo mật |
| Có quản lý UTF-8/NFC/legacy input policy không? | Verify theo policy cũ, rehash policy mới sau MATCH |
| Có xử lý tài khoản lâu không đăng nhập không? | Có chính sách long-tail, không reset vô cớ |
| Có chiến lược rollback sau khi đã tạo verifier `m` cao không? | Vẫn đủ khả năng verify hash đã phát |
| Có giảm tải rehash storm không? | Rehash quota, bounded KDF pool, không persist plaintext |
| Có giải thích scrypt memory theo `N,r` không? | Không nhầm scrypt `N` với Argon2 `m` |
| Có phân biệt bcrypt/PBKDF2 không có memory knob tương đương không? | Adapter/migration có chính sách riêng |
| Có telemetry migration không log verifier không? | Metrics theo policy/param aggregate, account privacy |
| Có kiểm thử canary và nhiều node không? | Không gặp lỗi xác minh ngẫu nhiên theo node |

### Bộ kiểm thử gợi ý

```text
01. Hash mới dùng m/t/p hiện hành                   -> PHC ghi đúng policy.
02. Cùng password hash hai lần                      -> salt và PHC khác nhau.
03. Verifier cũ m thấp, password đúng              -> verify MATCH với stored params.
04. Verifier cũ m thấp, password sai                -> MISMATCH; không rehash.
05. Password đúng, cần upgrade                     -> tạo hash mới có salt/m mới.
06. Hash mới đã đúng policy                        -> không rehash lại vô ích.
07. Đổi config create policy                       -> verifier DB cũ không tự thay.
08. Tamper m cực lớn trong PHC                      -> COST_REJECTED trước KDF.
09. PHC malformed/unknown version                  -> fail closed, telemetry riêng.
10. PHC m hiện hành trong canary                    -> mọi node verify được.
11. Node cũ không hỗ trợ m mới                      -> không bật hash_new toàn cụm.
12. 20+ KDF đồng thời, m tăng                       -> bounded worker, không OOM.
13. Rehash storm khi login peak                     -> quota/defer có metric.
14. Lazy rehash và password reset race             -> CAS không ghi đè password mới.
15. CAS fail, server retry                          -> không bỏ điều kiện WHERE.
16. Lazy rehash                                     -> password_changed_at không đổi.
17. Password-change-required flag                   -> rehash không tự clear.
18. Password rõ đã lộ                               -> không dùng rehash để gỡ cảnh báo.
19. Account legacy raw Unicode                      -> verify raw trước khi NFC rehash.
20. Account mới NFC                                 -> verify composed/decomposed tương đương.
21. Cost scrypt N/r/p mới                           -> đo RAM, lưu params, salt mới.
22. bcrypt/PBKDF2 legacy                            -> adapter đúng thuật toán, không giả m.
23. Rollback create policy                          -> vẫn verify hash m cao đã phát.
24. Dummy verifier/account không tồn tại            -> limiter trước KDF, không DoS.
25. Parser lỗi dữ liệu                              -> không tự sửa salt/m/algorithm.
26. KDF worker/Redis limiter failure                -> policy fail closed/degrade có kiểm soát.
27. DB rehash commit error                          -> không tuyên bố upgrade hoàn tất.
28. Phát session sau concurrent password change     -> kiểm tra auth epoch/state.
29. Metrics/log/tracing                             -> không chứa password hoặc full verifier.
30. Multi-tenant peak và canary rollout             -> p99/RAM theo SLO đã phê duyệt.
```

## 24. Ghi nhớ

- **Đổi memory cost là thay chính sách tạo password verifier mới**, không tự thay đổi các hash đã lưu; verifier Argon2id cũ vẫn mang `m,t,p` lịch sử.
- Với **Argon2id**, `memory_cost` tính bằng **KiB**: `65536 KiB = 64 MiB`. `t`, `p` và overhead ảnh hưởng thời gian/CPU/RAM, phải benchmark toàn bộ cấu hình.
- **Memory cost bảo vệ trước tấn công đoán ngoại tuyến**, còn rate limit, bounded KDF workers, MFA và quản lý session bảo vệ luồng online. Không có lớp nào thay thế lớp kia.
- **Rehash chỉ sau verify đúng**, tạo salt mới, dùng cost hiện hành và **CAS** để không ghi đè một lần đổi/reset password xảy ra đồng thời. Lazy rehash không phải đổi mật khẩu thật.
- **Đọc trước, ghi sau khi rollout:** mọi node phải verify được hash cost mới trước khi bất kỳ node nào phát verifier mới với cost ấy. Rollback create policy **không giảm RAM cần để verify các hash đã phát**.
- **Đừng tăng RAM quá sức hạ tầng:** đo p95/p99, peak RSS, CPU, concurrency, rehash storm, admission và hiệu quả load shedding trên môi trường giống production.
- **Không sửa PHC cũ hoặc hash lại từ stored hash** để nâng `m`; một salt/cost khác chỉ có ý nghĩa khi tính verifier mới từ **mật khẩu ứng viên đã được xác minh**.
- **Scrypt có mô hình `N,r,p`**; bcrypt và PBKDF2 **không có memory knob tương đương**. Migration thuật toán cần adapter đúng, chính sách input/Unicode và kế hoạch chuyển đổi có kiểm soát.
- Nếu **password đã bị lộ dạng rõ**, tăng memory cost không làm bí mật cũ trở lại an toàn: cần thay password, xác thực đủ quyền và xử lý phiên/token có nguy cơ.

### Tài liệu tham khảo

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): các biến thể Argon2, tham số bộ nhớ/thời gian/parallelism và tính memory-hard.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): cấu hình password hashing, work factor, nâng cấp hash, salt và pepper.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `memory_cost` tính bằng KiB, `time_cost`, `parallelism`, `hash()`, `verify()` và `check_needs_rehash()`.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifier, thay đổi secret khi bị compromise, bảo vệ thử đoán và vòng đời xác thực.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): `N,r,p`, tính memory-hard và đặc điểm scrypt.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, iteration count, salt và các thành phần dẫn xuất khóa.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): rate limiting, reauthentication, MFA và phòng ngừa account enumeration.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset password và sử dụng token một lần có kiểm soát.
- [Python — hashlib](https://docs.python.org/3/library/hashlib.html): API `scrypt()` và `pbkdf2_hmac()` khi tích hợp verifier legacy.
- [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/): NFC/normalization để bảo toàn khả năng xác minh password đa ngôn ngữ.
