# Đổi parallelism: nâng cấp tham số song song của password KDF an toàn

## 1. Vì sao thay đổi parallelism cần một kế hoạch riêng?

**Parallelism** là khả năng thực hiện những phần công việc đồng thời. Trong password hashing, từ này thường xuất hiện ở tham số `p` của **Argon2id** hoặc **scrypt**, nhưng hai thuật toán có **ngữ nghĩa khác nhau**. Việc thay `p` có thể ảnh hưởng **kết quả hash, cấu trúc xử lý, độ trễ, CPU và băng thông bộ nhớ**. Nó không phải một nút chỉnh “tăng độ bảo mật” có thể vặn lên mà không đo lường.

Ví dụ: một dịch vụ đang tạo hash Argon2id với `m=65536 KiB, t=3, p=1`. Nhóm vận hành muốn chuyển sang `p=2` vì máy chủ mới có nhiều lõi CPU hơn. Họ cần trả lời được ba câu hỏi:

1. Đối với **mật khẩu mới**, kết quả và tham số lưu trữ sẽ thay đổi như thế nào?
2. Đối với **hash cũ**, verifier có còn xác minh đúng bằng `p=1` đã lưu hay không?
3. Khi nhiều người cùng đăng nhập, `p=2` có khiến **CPU, RAM, băng thông bộ nhớ, độ trễ và throughput** tốt hơn hay tệ hơn?

Bài **“Đổi parallelism”** thuộc chương **Parameter upgrade** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu của module là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào **nâng cấp tham số `p` một cách đúng đắn và có thể vận hành**, không mặc định chọn `p` càng cao càng tốt.

### Kết quả học tập

Sau bài học, bạn có thể:

- Giải thích **Argon2id `p` là số lanes**, không đơn thuần là số request đồng thời.
- Phân biệt `p` của Argon2id, `p` của scrypt, số thread thực tế và giới hạn KDF jobs của ứng dụng.
- Hiểu vì sao **`m` của Argon2id là tổng chi phí bộ nhớ của một phép KDF**, không phải `m × p` theo định nghĩa profile.
- Đánh giá thay đổi `p` cùng với `m,t`, throughput, latency và threat model dò đoán ngoại tuyến.
- Cấu hình writer mới nhưng **verify hash cũ theo tham số đã lưu**, rehash khi đăng nhập đúng.
- Đặt giới hạn tài nguyên, triển khai reader-first, cập nhật CAS và rollback an toàn.
- Xây dựng ma trận kiểm thử không dùng mật khẩu người dùng thật.

## 2. Bốn loại “song song” dễ bị nhầm lẫn

| Thuật ngữ | Đơn vị/cấp độ | Điều kiểm soát | Có nằm trong hash record không? |
| --- | --- | --- | --- |
| **Argon2id `p`** | Số **lanes** của một lần tính Argon2id. | Cấu trúc chia công việc/bộ nhớ và kết quả KDF. | **Có**, ví dụ `p=2` trong PHC. |
| **scrypt `p`** | Tham số **parallelization** của thuật toán scrypt. | Số công việc ROMix độc lập theo cấu trúc scrypt; ảnh hưởng chi phí tính toán. | **Phải lưu hoặc khôi phục được** trong định dạng scrypt của ứng dụng. |
| **OS/runtime threads** | Thread thực sự được tạo/lên lịch. | Cách thư viện chạy công việc trên CPU thực tế. | Thường **không** thuộc một trường hash record chung; phụ thuộc implementation. |
| **Request/KDF concurrency** | Số thao tác verify/hash cùng lúc trong instance. | Tải tổng, hàng đợi, RAM/CPU và nguy cơ DoS. | **Không**; là giới hạn vận hành của dịch vụ. |

**Không nên viết:** “Argon2id `p=4` nghĩa là API có thể xác minh 4 mật khẩu đồng thời.” Một phép Argon2id với `p=4` là **một** lần xử lý mật khẩu với bốn lanes; trong khi ứng dụng có thể đang chạy 10, 100 hoặc 0 request khác.

```text
Ứng dụng xác thực
  |-- KDF request #1 : Argon2id(m=64 MiB, t=3, p=2)
  |                     |-- lane 0
  |                     +-- lane 1
  |
  |-- KDF request #2 : Argon2id(m=64 MiB, t=3, p=2)
  |                     |-- lane 0
  |                     +-- lane 1
  |
  +-- KDF request #3 : chờ do giới hạn concurrency

p=2: hai lanes cho MỖI request đang chạy.
KDF concurrency=2: tối đa HAI request KDF đang thực thi.
```

Một số implementation có cơ chế giới hạn số thread chạy đồng thời khác với số lanes của thuật toán. **Số lanes được ghi vào hash và số thread hệ điều hành tại runtime không phải lúc nào cũng trùng nhau**. Khi benchmark phải xác nhận thư viện/phiên bản đang dùng thay vì dự đoán chỉ từ chữ `p`.

## 3. Ý nghĩa tham số `p` của Argon2id

Argon2id là password KDF có chi phí **bộ nhớ, thời gian và mức song song**. Những tham số thường thấy:

| Tham số | Tên thường dùng | Ý nghĩa |
| --- | --- | --- |
| `m` | `memory_cost` | Tổng dung lượng bộ nhớ làm việc được yêu cầu, thường biểu diễn bằng **KiB** trong API phổ biến/PHC. |
| `t` | `time_cost` | Số lượt xử lý (*passes*) theo quy tắc thuật toán. |
| `p` | `parallelism` | Số **lanes** trong cấu trúc tính toán Argon2. |
| Version/type | `v=19`, `argon2id` | Phiên bản và biến thể Argon2, ảnh hưởng cách diễn giải record. |
| Salt/tag length | Số byte | Đầu vào salt và chiều dài kết quả KDF; cần lưu/giữ đúng định dạng. |

Theo thiết kế Argon2, bộ nhớ được tổ chức thành **lanes**; số lanes liên quan đến cách phân chia và xử lý các khối bộ nhớ. Tổng kích thước bộ nhớ mục tiêu vẫn là `m`, **không nhân `m` với `p`** khi tính ngân sách bộ nhớ cơ bản cho một phép Argon2id.

Ví dụ với `m=65536 KiB`:

| Profile | Tổng memory cost danh nghĩa của **một** phép KDF | Phân chia xử lý |
| --- | --- | --- |
| `m=65536,t=3,p=1` | **64 MiB** | Một lane. |
| `m=65536,t=3,p=2` | **64 MiB** | Hai lanes. |
| `m=65536,t=3,p=4` | **64 MiB** | Bốn lanes. |

**Lưu ý:** đây là **memory cost của thuật toán**, không phải toàn bộ peak RSS của process. Mỗi thư viện có stack, allocator, buffer, thread và overhead riêng; bộ nhớ cần đo dưới tải có thể khác. Khi có nhiều phép KDF đồng thời, **tổng memory cost của các phép đó** vẫn cộng lại.

### `p` tác động đến kết quả hash

Argon2id sử dụng `p` trong tham số tính toán. Nếu giữ cùng password, salt, `m,t` nhưng đổi `p` từ 1 thành 2, **đầu ra KDF không còn là cùng profile**, và record cần chỉ ra giá trị `p` đã dùng.

Một PHC string minh họa:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<tag_base64>
$argon2id$v=19$m=65536,t=3,p=2$<salt_base64>$<tag_base64>
```

Các đoạn `<...>` chỉ là chỗ giữ chỗ, không phải hash thật. Hai profile này **không thể được coi là hai cách viết của cùng kết quả**. Khi xác minh record cũ, thư viện cần đọc lại **`p=1` từ record**, không áp `p=2` của writer mới lên hash đã có.

### Điều kiện hợp lệ của `m` và `p`

Các thông số Argon2 có ràng buộc thuật toán. Theo RFC 9106, lượng bộ nhớ `m` phải đủ cho số lanes `p` (đặc biệt `m\ge 8p` theo đơn vị khối KiB của đặc tả); cách làm tròn/chi tiết tổ chức bộ nhớ phụ thuộc ràng buộc của thuật toán và thư viện.

Vì vậy khi tăng `p`, không chỉ kiểm tra `p>0`. **Validator cần kiểm tra cả bộ `m,t,p` cùng giới hạn của thư viện và profile được phê duyệt.** Không tự truyền `p=4096` vào một cấu hình `m=64 MiB` rồi cho rằng kết quả càng tốt.

## 4. Đổi `p` có làm hash mạnh hơn không?

**Không có quy tắc đơn giản “`p` lớn hơn = khó crack hơn”.** Độ khó tấn công ngoại tuyến phụ thuộc mật khẩu, cấu hình KDF toàn bộ, thuật toán, phương án tối ưu/đánh đổi thời gian-bộ nhớ, phần cứng và khả năng song song của đối thủ.

Trong Argon2id:

- `m` đặt ra yêu cầu bộ nhớ làm việc danh nghĩa; `t` tác động số lượt xử lý.
- `p` quyết định cách phân chia công việc thành lanes và ảnh hưởng đến khả năng thực thi song song.
- Tăng `p` mà **giữ `m,t` không đổi** có thể làm **độ trễ trên một máy nhiều lõi giảm**, nhưng cũng có thể làm **tiêu thụ CPU tức thời, thread và memory bandwidth tăng**.
- Kẻ tấn công cũng có thể có nhiều tài nguyên song song, nên không thể lấy tốc độ hash nhanh hơn trên máy của mình làm bằng chứng tăng chi phí crack.
- Nếu thay `p` đồng thời thay `m` hoặc `t`, phải đánh giá **cả profile**, không gán mọi chênh lệch cho một tham số.

### Hai mục tiêu thường xung đột

**Mục tiêu A — chi phí ngoại tuyến:** muốn một lần thử password gây tốn tài nguyên cho đối thủ. **Mục tiêu B — khả dụng trực tuyến:** muốn hàng nghìn người dùng hợp lệ đăng nhập được trong giới hạn CPU/RAM và độ trễ chấp nhận được.

Tăng `p` để rút ngắn **latency** trên một host có nhiều lõi đôi khi làm giảm **throughput tổng** khi nhiều request tranh CPU/băng thông bộ nhớ. Tăng `p` cũng không thay thế **chính sách password mạnh, breached-password blocklist, salt, rate limit hoặc MFA**.

**Quy tắc thực hành:** khi chỉnh `p`, ghi rõ điều cần tối ưu là **p95/p99 latency, throughput, giới hạn tài nguyên hay tương thích**, rồi benchmark và xem xét an ninh của cả `m,t,p`. Không chọn `p=4` chỉ vì máy có bốn lõi.

## 5. `p` trong scrypt không giống `p` của Argon2id

scrypt cũng có tham số `p`, nhưng ý nghĩa thuật toán không giống Argon2 lanes.

| Thuật toán | `p` biểu diễn | Bộ thông số liên quan | Nhận xét vận hành |
| --- | --- | --- | --- |
| **Argon2id** | Số lanes của quá trình điền/xử lý ma trận bộ nhớ. | `m,t,p`. | `m` là total memory cost; tăng `p` thay phân chia lanes và kết quả. |
| **scrypt** | Tham số parallelization; theo thiết kế có nhiều công việc ROMix độc lập. | `N,r,p`. | Chi phí tính toán tăng theo `p`; memory peak phụ thuộc cách thư viện lên lịch/tái sử dụng buffers. |
| **bcrypt** | **Không có `p` trong hash record chuẩn.** | Work factor `cost`. | Song song nhiều request là cấu hình ứng dụng, không phải đổi bcrypt `p`. |
| **PBKDF2-HMAC** | **Không có `p` password-hash phổ biến tương đương.** | PRF, iterations, salt, dkLen. | Có thể chạy nhiều verify/request đồng thời; không có trường Argon2-style `p` để nâng cấp. |

### scrypt: hai khía cạnh chi phí

Với scrypt, bộ nhớ chủ đạo của một phép ROMix thường được ước lượng theo:

\[
\text{RAM chủ đạo} \approx 128\,N\,r\ \text{byte}
\]

còn khối lượng công việc tổng thể tăng theo `N,r,p`. Đây là **ước lượng thành phần thuật toán**, không phải công thức RSS cho mọi implementation. Khi tăng `p`, thư viện có thể thực hiện những ROMix song song hoặc tuần tự, cần buffers phụ và giới hạn `maxmem` theo API. Vì vậy **không được áp máy móc công thức Argon2id `m\times p` hoặc giả định scrypt `p` là số OS threads**.

Trong scrypt, tăng `p` thường làm tăng tổng phép tính; điều đó **không tự bảo đảm** tăng độ khó dò đoán theo cách tương đương tăng memory hardness `N`. Cần tham khảo đặc tả scrypt và benchmark đúng implementation.

### bcrypt/PBKDF2 cần làm gì khi muốn thêm song song?

- **bcrypt:** giữ profile `cost` theo policy; điều chỉnh **KDF concurrency** ở worker pool, không tạo tham số `p` giả trong record.
- **PBKDF2:** kiểm soát `iterations`, PRF, salt và chiều dài output; pool concurrency là trách nhiệm ứng dụng/hạ tầng.
- Nếu đổi **thuật toán** từ scrypt/bcrypt/PBKDF2 sang Argon2id, đó là migration thuật toán chứ không chỉ đổi parallelism. Reader legacy vẫn phải xác minh đúng record cũ.

## 6. Ba tầng ngân sách tài nguyên khi tăng `p`

Một lựa chọn profile phải xét đồng thời:

1. **Một phép KDF:** thời gian, peak RAM, số thread và memory bandwidth thực tế.
2. **Một instance:** số phép KDF chạy đồng thời, RAM tổng, CPU quota, thread pool, hàng đợi.
3. **Cả hệ thống:** lưu lượng peak, autoscaling, database latency, IdP, circuit breaker và khả năng chống tấn công.

### Ví dụ tính ngân sách cơ bản

Giả sử một instance có tối đa **4 phép Argon2id đang chạy** và mỗi phép cấu hình `m=65536 KiB`:

\[
4 \times 64\ \mathrm{MiB} = 256\ \mathrm{MiB}.
\]

Đây là **256 MiB memory cost danh nghĩa của bốn KDF**, **không phải `4 × 64 × p` MiB** khi `p=2` hoặc `p=4`. Nhưng peak RSS còn gồm overhead, runtime và dữ liệu khác. Nếu implementation tạo tối đa `p` threads cho mỗi KDF, **4 request × 4 lanes có thể tạo áp lực scheduling đáng kể** trên node ít lõi, tùy thư viện.

| Thay đổi giả định | Memory cost/KDF theo Argon2id | Nguy cơ vận hành cần đo |
| --- | --- | --- |
| `p:1 → 2`, giữ `m,t` | Danh nghĩa không đổi. | Thêm hoạt động song song, CPU contention và memory bandwidth. |
| `p:1 → 4`, giữ `m,t` | Danh nghĩa không đổi. | Thread oversubscription, giảm throughput dưới tải. |
| `m:64 → 128 MiB`, giữ `t,p` | Tăng gấp đôi danh nghĩa/KDF. | Peak RSS/OOM và latency. |
| `t:3 → 4`, giữ `m,p` | Memory cost danh nghĩa không đổi. | CPU và latency cao hơn, tùy phần cứng. |
| `max_kdf_jobs:4 → 8` | Tổng memory cost của jobs tăng tương ứng. | RAM/CPU tổng và hàng đợi trên instance. |

**Đừng sử dụng bảng trên như kết quả benchmark:** đây là quan hệ cấu hình. Thời gian, RSS và throughput thật cần được đo trên phần cứng mục tiêu và runtime tương ứng.

## 7. Benchmark thế nào để biết tăng `p` có lợi?

### Thực nghiệm A/B có kiểm soát

Trước khi chỉnh, xác định một baseline `(m,t,p_0)` và một candidate `(m,t,p_1)`. **Giữ những yếu tố còn lại không đổi** trong lượt đầu nếu muốn hiểu tác động riêng của `p`.

| Hạng mục | Những gì phải cố định hoặc ghi nhận |
| --- | --- |
| Phần cứng | CPU model/cores, SMT, RAM, NUMA, container CPU quota và RAM limit. |
| Phần mềm | Phiên bản thư viện Argon2id, runtime, native bindings, OS và build flags. |
| Profile | Cùng `m,t`, type=Argon2id, salt/tag lengths; chỉ `p` thay đổi ở phép so sánh chính. |
| Lưu lượng | Password đúng/sai, account có hash cũ/mới, tỷ lệ rehash, request rate và burst. |
| Concurrency | Số KDF jobs đang chạy, queue length, workers, thread pool và autoscaling policy. |
| Nguồn dữ liệu | Test accounts, password giả, profile hash được tạo hợp lệ cho từng scenario. |
| Metric | p50/p95/p99 latency, request throughput, CPU, RSS peak, OOM, timeout, queue wait. |

### Cần thử ít nhất ba mức tải

- **Một KDF đơn lẻ:** kiểm tra latency của phép hash/verify khi không cạnh tranh.
- **Tải bình thường:** nhiều request đăng nhập đồng thời phản ánh người dùng thật.
- **Burst hoặc rate-limit boundary:** xem điều gì xảy ra khi số request tăng đột ngột, kể cả nhiều password sai.

Quan sát cùng một giá trị `p` có thể mang lại **latency đơn lẻ tốt hơn** nhưng **throughput thấp hơn** dưới tải; không chọn kết quả đơn lẻ làm kết luận. Đo cả **hash tạo mới, verify theo record cũ và rehash on login**, vì những đường này có workload khác nhau.

### Mẫu bảng ghi kết quả (điền từ thử nghiệm thật)

| Profile | p95 verify | p99 verify | Peak RSS/instance | CPU/throttle | Requests/s | Nhận xét |
| --- | --- | --- | --- | --- | --- | --- |
| `m=65536,t=3,p=1` | *Cần đo* | *Cần đo* | *Cần đo* | *Cần đo* | *Cần đo* | Baseline. |
| `m=65536,t=3,p=2` | *Cần đo* | *Cần đo* | *Cần đo* | *Cần đo* | *Cần đo* | Candidate. |
| `m=65536,t=3,p=4` | *Cần đo* | *Cần đo* | *Cần đo* | *Cần đo* | *Cần đo* | Chỉ dùng nếu có lý do kiểm thử. |

Không bịa số liệu “p=2 nhanh hơn 40%” nếu chưa benchmark. Tiêu chí chấp nhận phải được định nghĩa từ **SLO của hệ thống, ngân sách hạ tầng và security review**.

## 8. PHC và xác minh hash cũ sau khi đổi `p`

Khi writer đổi từ `p=1` sang `p=2`, **những record đã lưu không tự biến đổi**. Đây là tính chất quan trọng để duy trì đăng nhập:

```mermaid
flowchart TD
    A["Tài khoản có Argon2id record p=1"] --> B["User gửi password qua TLS"]
    B --> C["Rate limit và validate input/record"]
    C --> D["Verifier đọc m,t,p=1 cùng salt/tag đã lưu"]
    D --> E{"Password khớp?"}
    E -- "Không" --> F["Lỗi xác thực chung"]
    E -- "Có" --> G{"Profile có khác writer p=2 không?"}
    G -- "Không" --> H["Tiếp tục MFA/chính sách phiên"]
    G -- "Có" --> I["Tạo hash mới với p=2, salt ngẫu nhiên mới"]
    I --> J["CAS theo old record và password_version"]
    J --> K{"CAS thành công?"}
    K -- "Có" --> L["Ghi nhận rehash không chứa secret"]
    K -- "Không" --> M["Không ghi đè; kiểm tra trạng thái mới"]
    L --> H
    M --> H
    H --> N["Chỉ cấp phiên sau đủ yếu tố"]
```

Trong phần lớn thư viện Argon2 PHC-aware, **hàm verify đọc các thông số được mã hóa trong hash string**. Hasher object có thể đang cấu hình `p=2` cho **hash mới**, nhưng vẫn verify được record `p=1` khi format được hỗ trợ. Điều này phải được xác nhận bằng **test tương thích phiên bản thực**, không chỉ suy luận.

### Vì sao không sửa trực tiếp `p=1` thành `p=2` trong PHC?

Vì giá trị digest được tính bằng thuật toán với tham số cũ. Sửa text record không chạy KDF lại, khiến password đúng **không còn khớp**. Không có thao tác an toàn nào “chuyển digest Argon2id p=1 sang digest p=2” mà không có mật khẩu gốc hoặc một cơ chế đặc thù khác đã được phân tích.

Khi cần nâng cấp, phải:

1. Verify password ứng viên bằng **thông số cũ trong record**.
2. Quyết định profile **cần nâng** dựa vào policy hiện hành.
3. Hash lại **mật khẩu gốc vừa được xác minh** với `p` mới và **salt mới**.
4. Ghi record bằng **CAS** để không ghi đè thay đổi khác.
5. Tiếp tục MFA/reauthentication và điều kiện cấp quyền theo chính sách.

## 9. Python: minh họa đổi `parallelism` với argon2-cffi

Ví dụ sau dùng **mật khẩu giả phục vụ kiểm thử** và hai `PasswordHasher` có cùng `m,t` nhưng khác `parallelism`. Không dùng nó để xuất/log password hoặc làm benchmark; cần cài thư viện `argon2-cffi`.

```python
from argon2 import PasswordHasher
from argon2.low_level import Type

OLD = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,  # KiB = 64 MiB.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

TARGET = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,
    time_cost=3,
    parallelism=2,
    salt_len=16,
    hash_len=32,
)

demo_password = "DEMO-ONLY-never-use-as-a-real-password"

# Giả lập record được tạo trước khi thay p.
stored_old_record = OLD.hash(demo_password)
assert ",p=1$" in stored_old_record

# Verifier sử dụng thông số m,t,p nằm trong record cũ.
assert TARGET.verify(stored_old_record, demo_password)

# check_needs_rehash chỉ so profile, KHÔNG verify mật khẩu.
assert TARGET.check_needs_rehash(stored_old_record)

# Chỉ hash lại khi password đã được xác minh đúng.
new_record = TARGET.hash(demo_password)
assert ",p=2$" in new_record
assert TARGET.verify(new_record, demo_password)
assert not TARGET.check_needs_rehash(new_record)

# Trong ứng dụng thật: CAS old record -> new record;
# không print các record/password hay giữ chúng trong log.
```

### Rút ra điều gì?

- `TARGET.verify(stored_old_record, demo_password)` **không dùng `p=2` để tính lại digest của record `p=1`**; nó đọc tham số được lưu trong record.
- `check_needs_rehash` so cấu hình hiện hành với record và trả về một **tín hiệu chính sách**, không chứng minh người dùng đã nhập đúng password.
- `TARGET.hash` tạo record mới có `p=2` và **salt ngẫu nhiên mới** theo API thư viện.
- `new_record` không được lưu nếu một thao tác đổi/reset password đã xảy ra trước lúc ghi. Cần transaction/CAS.
- Dù đổi `p` thôi, **rehash thực sự tính lại KDF**, tốn tài nguyên. Không thực hiện trên toàn bộ account nếu không có plaintext.

**Giới hạn ví dụ:** đây là đoạn mã nhỏ minh họa API, chưa có bảo vệ input, resource limiter, account lookup, MFA, secret manager, logging policy, race prevention hay thao tác DB. `m=64 MiB,t=3,p=1/2` là profile ví dụ, **không phải mặc định bắt buộc** cho mọi môi trường.

## 10. Startup validation: không cho `p` tùy ý vào production

Một lỗi thường gặp là đọc trực tiếp `ARGON2_PARALLELISM` từ environment, chỉ kiểm tra nó là số nguyên rồi chấp nhận mọi giá trị. Khi một instance có `p=1` và instance khác có `p=8` ngoài chính sách:

- Hash tạo mới ở mỗi region có profile khác nhau.
- Workload và độ trễ không đồng đều, có thể tạo tăng/giảm profile không mong muốn.
- Nếu mỗi instance coi profile của mình là mục tiêu, record có thể **bị rehash qua lại** khi người dùng đăng nhập vào các instance khác nhau.

Nên phát hành một **policy version và bộ `m,t,p` đã phê duyệt**, xác thực trước khi nhận traffic.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Argon2WriterPolicy:
    memory_cost_kib: int
    time_cost: int
    parallelism: int
    policy_version: str

    def validate(self) -> None:
        if self.policy_version != "argon2id-prod-v2":
            raise ValueError("unapproved_policy_version")
        if (
            self.memory_cost_kib,
            self.time_cost,
            self.parallelism,
        ) != (65536, 3, 2):
            raise ValueError("unapproved_argon2_profile")
        if self.memory_cost_kib < 8 * self.parallelism:
            raise ValueError("invalid_argon2_memory_lanes")


# Policy thực tế phải do thay đổi cấu hình đã được review cung cấp.
policy = Argon2WriterPolicy(
    memory_cost_kib=65536,
    time_cost=3,
    parallelism=2,
    policy_version="argon2id-prod-v2",
)
policy.validate()
```

**Cần làm thêm ở production:** các kiểm tra RAM/CPU quota, limits của thư viện, salt/tag length, số jobs đồng thời, secret source, config drift và không bật profile test. Profile ID chỉ cần chứa dữ liệu cấu hình **không bí mật**, không đưa pepper/password/record vào health endpoint.

### Không nhầm “đọc được hash cũ” với “được ghi hash cũ”

Verifier có thể tiếp tục hỗ trợ `p=1` để người dùng cũ đăng nhập, trong khi writer **chỉ tạo `p=2`**. Nếu `p=2` chưa được triển khai tới mọi reader, cần làm **reader-first rollout** trước khi bật writer mới.

## 11. CAS khi rehash để không ghi đè đổi mật khẩu

Một tình huống race:

```text
Request A: Password cũ đúng, chuẩn bị rehash p=1 -> p=2.
Request B: Người dùng reset password; lưu hash mật khẩu MỚI.
Request A: UPDATE không có WHERE version; ghi đè record MỚI.
```

Nếu không có CAS, nâng cấp tham số có thể **khôi phục lại bí mật cũ** ngoài ý muốn. Dùng optimistic locking:

```sql
-- Mã minh họa; các giá trị :... phải được bind parameter.
UPDATE account_credentials
SET password_scheme = 'argon2id',
    password_hash_record = :new_hash,
    password_version = password_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND password_scheme = :expected_scheme
  AND password_hash_record = :expected_old_hash
  AND password_version = :expected_password_version;

-- 1 row: rehash thành công.
-- 0 row: trạng thái đã thay đổi; KHÔNG ghi lại vô điều kiện.
```

**Tính Argon2id mới bên ngoài transaction khóa dòng dài** nếu có thể, sau đó dùng CAS ngắn. Nếu CAS thất bại:

1. Không retry UPDATE mù hoặc buộc record mới quay về profile cũ.
2. Phân biệt một request khác đã rehash cùng mật khẩu với việc người dùng **đổi/reset** mật khẩu hoặc account bị khóa.
3. Xem lại khả năng tiếp tục cấp session; không dựa vào trạng thái password cũ khi account đã bị thu hồi.
4. Ghi metric an toàn như `rehash_cas_conflict` và kiểm tra lại khi cần, **không log password/hash đầy đủ**.

**Lưu ý thiết kế phiên:** một lần **rehash cùng password** có thể tăng version lưu trữ nhưng không phải **thay bí mật đăng nhập**. Nếu hệ thống dùng `password_version` để thu hồi session, hãy thiết kế rõ **hash-record version** và **credential-reset/authentication epoch** để không logout người dùng vô cớ. Đồng thời, ở nơi cần chống race, vẫn kiểm tra thao tác đổi/reset thực sự.

## 12. Đặt rehash ở đâu trong luồng login có MFA?

Nếu MFA bắt buộc, **password đúng chưa phải đăng nhập hoàn tất**.

```text
password verified
   |
   +--> optional rehash theo profile mới + CAS
   |     (không đồng nghĩa nâng quyền)
   |
   v
pending MFA / risk policy
   |
   v
fully authenticated session
```

**Cách A — rehash ngay sau password verify**: mật khẩu rõ đang nằm trong request nên có thể tạo hash mới và xóa buffer kiểm soát được trước khi chờ MFA. Cách này giảm nguy cơ lưu plaintext trong session nhưng cho phép một người biết password đúng **kích hoạt nâng hash** dù chưa vượt MFA. Phải có rate limit, kiểm soát KDF budget và policy chấp thuận hành vi ấy.

**Cách B — chỉ rehash sau full MFA**: mức xác thực cao hơn trước khi cập nhật credential. Để tránh giữ plaintext trong pending MFA, có thể **yêu cầu người dùng nhập lại password** ở phiên đã được xác thực hoặc chỉ nâng cấp trong luồng đổi mật khẩu. Có thể mất thêm lượt thao tác và tốc độ migration chậm hơn.

**Không nên làm:** lưu plaintext password trong Redis/pending session hoặc gửi qua hàng đợi để chờ OTP. Memory clearing sau đó không giải quyết được bản sao đã tồn tại trong cache/log/snapshot.

### Sau khi tăng `p`, bước xác minh có thay đổi không?

Phần **đăng nhập trực tuyến** vẫn phải:

- Giới hạn thử mật khẩu trước KDF, tránh online guessing và credential stuffing.
- Đọc `m,t,p` của record cũ sau khi validate profile/size để bảo vệ tài nguyên.
- Chỉ hoàn tất session sau MFA/reauthentication và kiểm tra account state.
- Xử lý error DB/KMS/pepper/Argon2 khác với **password mismatch**; không fail-open.
- Không gửi pepper/password/PHC string đầy đủ vào log, analytics hoặc request trace.

## 13. Rollout, canary và rollback khi thay `p`

Đổi `p` trên production không nên chỉ là sửa một environment variable rồi restart tất cả node:

```mermaid
flowchart TD
    A["Review mục tiêu, baseline m,t,p"] --> B["Kiểm tra thư viện và profile allowlist"]
    B --> C["Benchmark & load test môi trường production-like"]
    C --> D{"SLO/nguồn lực đạt?"}
    D -- "Không" --> E["Giữ profile cũ, đánh giá lại"]
    D -- "Có" --> F["Deploy reader tương thích p cũ + mới"]
    F --> G["Xác minh mọi instance, region, worker"]
    G --> H["Bật writer p mới / rehash canary"]
    H --> I["Giám sát latency, CPU, RSS, CAS, login/MFA"]
    I --> J{"Canary đạt tiêu chí?"}
    J -- "Không" --> K["Tắt writer/rehash mới, giữ reader tương thích"]
    J -- "Có" --> L["Mở rộng dần, theo dõi account còn p cũ"]
```

### Vì sao cần reader-first?

Hash mới chứa `p` trong record. Một phiên bản thư viện cũ hoặc verifier tự triển khai có thể không đọc được profile mới. Ngay cả khi hai `p` đều hợp lệ theo chuẩn, **khả năng hỗ trợ của runtime cũ vẫn phải được kiểm thử**.

Lộ trình gợi ý:

1. Kiểm kê các record `p=1`, `p=2`, thuật toán và các profile legacy khác.
2. Đưa reader biết đọc **mọi profile hợp lệ đang tồn tại hoặc sắp ghi** lên toàn bộ instance.
3. Đổi writer profile trên một phạm vi canary, chỉ rehash sau password verify đúng.
4. Kiểm tra mixed-version cluster, kiểm soát các instance cũ và cấu hình drift.
5. Phát hành rộng nếu chất lượng dịch vụ đạt và security review đồng ý.
6. Có lịch xử lý record còn `p` cũ, nhất là các account không đăng nhập.

### Rollback phải giữ được khả năng đọc hash mới

Nếu canary đã ghi record `p=2`, rollback sang bản chỉ đọc `p=1` có thể gây lỗi login. **Không sửa text `p=2` thành `p=1`** để giả lập rollback. Cách an toàn thường là **tắt ghi mới/rehash sang profile mới**, nhưng **giữ reader có khả năng xác minh các record đã tạo**.

Không rollback database về snapshot cũ nếu có thể làm mất lần đổi/reset password hợp lệ. Nếu đổi phiên bản thuật toán hoặc schema cùng lúc với `p`, cần ma trận tương thích và chiến lược phục hồi riêng.

## 14. Khi thay `p`, những dữ liệu nào cần theo dõi?

| Metric | Tác dụng | Không được ghi kèm |
| --- | --- | --- |
| `kdf_hash_latency_p95_p99` | Đo thời gian tạo hash mới/rehash theo profile. | Password, secret hoặc full PHC string. |
| `kdf_verify_latency_p95_p99` | Đo hiệu quả verify record `p` cũ/mới. | Plaintext hay raw request body. |
| `kdf_jobs_inflight`, `queue_wait` | Kiểm tra KDF concurrency và nghẽn hàng đợi. | Thông tin cá nhân không cần thiết. |
| `process_peak_rss`, `oom_count` | Phát hiện RAM tăng và crash. | Heap dump chứa password. |
| `cpu_usage`, `cpu_throttled_time` | Phát hiện thread oversubscription/CPU quota. | Dữ liệu mật khẩu. |
| `credential_count_by_profile` | Tiến độ chuyển record `p=1` sang `p=2`. | Full hash record hoặc email làm metric label. |
| `rehash_attempted/committed/conflict` | Đánh giá tốc độ/độ tin cậy migration. | Old/new hash string, salt gắn account. |
| `login_error_rate`, `mfa_completion_rate` | Phát hiện lỗi xác thực khi thay KDF profile. | OTP, recovery token, cookie. |
| `runtime_writer_policy_version` | Cảnh báo drift giữa node/region. | Dump environment chứa khóa/pepper. |

**Không suy ra mức bảo mật chỉ từ latency thấp.** Một `p` cao cho thời gian ngắn hơn không tự chứng minh mật khẩu khó đoán hơn. Báo cáo nên đối chiếu **tham số hiện hành, hiệu năng đo được và risk assessment**.

## 15. Bảng lỗi thường gặp

| Sai lầm | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| “Tăng Argon2id `p` từ 1 lên 4 chắc chắn mạnh hơn bốn lần.” | `p` không phải hệ số độ mạnh; ảnh hưởng cấu trúc lanes/hiệu năng. | Đánh giá toàn profile `m,t,p` và threat model. |
| “`m=64 MiB,p=4` tức một KDF dùng 256 MiB.” | Argon2id `m` là tổng memory cost danh nghĩa. | Tính RAM theo `m × KDF_concurrency`, cộng overhead đo được. |
| “`p=4` nghĩa là service chỉ có bốn request đồng thời.” | Lanes khác KDF concurrency. | Đặt limiter/queue riêng cho tổng KDF jobs. |
| Dùng `p` của scrypt như số lanes Argon2id. | Khác cấu trúc thuật toán/chi phí. | Xem `N,r,p` scrypt và benchmark implementation. |
| Đổi `p` trong PHC string hiện có mà không rehash. | Digest không được tính với tham số mới. | Verify cũ rồi tạo record mới với salt mới. |
| Luôn rehash dù profile đã đúng. | Tăng CPU/RAM/DB writes và gây độ trễ. | Dùng policy/`check_needs_rehash` sau verify thành công. |
| Cho request client gửi `parallelism` để chọn verifier. | Mở khả năng điều khiển cost/downgrade/DoS. | Chọn từ hash record và allowlist server-side. |
| Cho record tự khai `p` cực lớn rồi cấp phát vô hạn. | Có thể làm quá tải tài nguyên hoặc lỗi thư viện. | Validate profile/format trước KDF. |
| Mỗi region có writer `p` khác nhau. | Drift, rehash qua lại, latency không ổn định. | Một policy version, startup checks và cảnh báo. |
| Đo latency một request rồi kết luận throughput tăng. | Bỏ qua contention, CPU quota và memory bandwidth. | Benchmark các mức tải, đo p95/p99, RSS, throughput. |
| Tăng `p` đồng thời bỏ rate limit vì “hash đã mạnh”. | Password sai vẫn tiêu tốn CPU/RAM; online guessing chưa được chặn. | Giữ limiter trước KDF và anti-bot/MFA. |
| Lưu password trong pending MFA để rehash sau. | Tạo bản sao bí mật sống lâu. | Rehash trong scope đã verify hoặc xác thực lại sau MFA. |
| Rehash UPDATE không có CAS. | Có thể ghi đè mật khẩu người dùng vừa reset. | CAS old record/version, xử lý conflict. |
| Rollback binary không đọc được profile mới. | Account có hash mới bị lỗi đăng nhập. | Reader-first và rollback giữ verifier tương thích. |
| Log hash đầy đủ và mật khẩu để so profile. | Tạo thêm kho dữ liệu nhạy cảm. | Metric profile ID, trạng thái và thời gian tổng hợp. |
| Cho rằng tăng `p` thay thế tăng `m` hoặc `t`. | Các tham số bảo vệ/chi phí khác nhau. | Chọn toàn profile theo đánh giá KDF và tài nguyên. |

## 16. Tình huống thực hành

**Tình huống A — Máy mới có 16 lõi, ứng dụng tăng `p=1` lên `p=16`.** Đội kỹ thuật thấy thời gian hash đơn lẻ giảm nhưng đăng nhập vào giờ cao điểm chậm hơn.

*Phân tích:* Nhiều KDF cùng tạo áp lực CPU và memory bandwidth; số lanes tăng không đồng nghĩa tăng throughput. So sánh `p=1,2,4` dưới tải, đặt KDF concurrency phù hợp và chọn profile theo SLO/security review thay vì số lõi danh nghĩa.

**Tình huống B — Service tính RAM bằng `m × p × concurrency`.** Một phép Argon2id `m=64 MiB,p=4` bị tính thành 256 MiB memory cost.

*Phân tích:* Argon2id định nghĩa `m` là **tổng memory cost** cho một phép. Sửa mô hình ngân sách thành tổng `m` theo số KDF jobs cùng overhead được benchmark; vẫn theo dõi thread/CPU/băng thông.

**Tình huống C — Sửa field PHC từ `p=1` thành `p=2`.** Nhóm muốn “nâng cấp nhanh” toàn bộ database mà không chờ người dùng đăng nhập.

*Phân tích:* Đây không phải rehash; digest cũ không hợp lệ dưới profile mới. Cần verify password hợp lệ rồi hash lại bằng writer `p=2` với salt mới, hoặc thực hiện reset/recovery khi không có plaintext.

**Tình huống D — Reader mới có `p=2`, record cũ `p=1`.** Developer lo rằng `TARGET.verify(old_record, password)` sẽ dùng tham số mới và làm login thất bại.

*Phân tích:* Với thư viện PHC-aware được hỗ trợ, verifier đọc `p` từ record cũ. Test tương thích thực tế với hash cũ/phiên bản thư viện; đừng tự áp writer config lên phép verify record cũ.

**Tình huống E — Một instance dùng `p=2`, instance khác vẫn dùng `p=1`.** Cả hai đều rehash vì thấy profile của record không giống profile writer cục bộ.

*Phân tích:* Có thể tạo vòng rehash qua lại, tốn tài nguyên và ghi DB liên tục. Dùng policy version thống nhất, startup validation và rollout reader-first, bật writer mới sau khi đồng bộ.

**Tình huống F — Password được reset trong lúc rehash.** Một login cũ đã verify, đang tính Argon2id `p=2`; thao tác reset cập nhật record trước.

*Phân tích:* CAS theo old hash/version khiến rehash cũ không ghi đè mật khẩu mới. Đọc lại account state trước quyết định session; không retry UPDATE vô điều kiện.

**Tình huống G — Đổi `p` ở hệ thống có MFA.** Nhóm quyết định lưu password rõ trong Redis chờ OTP để chỉ rehash sau khi hoàn tất hai yếu tố.

*Phân tích:* Lưu plaintext trong pending MFA tạo thêm bề mặt rò rỉ. Có thể rehash ngay sau password verify **không cấp quyền**, hoặc yêu cầu nhập lại password sau MFA nếu policy đòi full authentication trước đổi credential.

**Tình huống H — Chỉ bật `p=4` ở staging rảnh rỗi.** Kết quả rất nhanh, nhưng production có CPU quota và nhiều request sai đến cùng lúc.

*Phân tích:* Benchmark staging ít tải không dự báo được production. Đo đúng quota, concurrency, rate limit, p95/p99, throughput, RSS, CPU throttling, timeout và trường hợp rehash.

**Tình huống I — Thay scrypt `p=1` thành `p=4` vì nghĩ memory-hardness tăng bốn lần.** Chương trình theo dõi chỉ đo RAM mà không đo CPU.

*Phân tích:* scrypt `p` tạo thêm công việc ROMix theo đặc tả và có ảnh hưởng CPU/implementation; không nên coi nó là bộ nhân memory cost đơn giản hay số threads. Đo `N,r,p`, memory overhead và throughput đúng thư viện.

**Tình huống J — Đã nâng profile nhưng vẫn còn nhiều tài khoản không hoạt động.** Sau nhiều tháng, 20% record vẫn ở `p=1`.

*Phân tích:* Rehash-on-login chỉ chuyển record của người dùng thực sự đăng nhập đúng. Cần policy cho tài khoản dormant, thông báo, reset/recovery an toàn, thời hạn hỗ trợ profile cũ và đánh giá mức rủi ro, không giữ legacy verifier mãi.

## 17. Ma trận kiểm thử trước khi tăng parallelism

| Ca kiểm thử | Kết quả mong muốn |
| --- | --- |
| Argon2id writer `p=2` tạo record mới | PHC có `p=2`, salt mới, verify đúng. |
| Verifier cấu hình writer `p=2` đọc record `p=1` | Verify password đúng và từ chối password sai. |
| `check_needs_rehash` với record `p=1` | Trả true khi target profile khác, nhưng **không** coi là verify. |
| Record đã theo `p=2` và profile hiện hành | Không rehash lặp lại ở mỗi login. |
| PHC `p` bị sửa văn bản nhưng digest cũ | Không verify được; không sửa record thủ công. |
| PHC sai format, `m,t,p` ngoài allowlist | Từ chối an toàn trước KDF với profile nguy hiểm. |
| Mật khẩu sai trên record cũ | Không rehash, không cấp phiên, áp dụng rate limit. |
| `p` môi trường là 0, âm, chuỗi sai hoặc ngoài policy | Startup/release gate chặn. |
| Hai instance có writer policy khác nhau | Phát hiện drift; không cho tạo vòng rehash qua lại. |
| Load với `p=1,2,4` và cùng `m,t` | Có số đo latency, throughput, CPU, RSS, memory bandwidth/queue. |
| CPU quota ít hơn số runnable KDF lanes | Có giám sát throttling, không OOM/timeout mất kiểm soát. |
| 4, 8, 16 request KDF cùng lúc | Global KDF limiter giữ tài nguyên trong giới hạn. |
| Rehash và đổi/reset password đồng thời | CAS ngăn ghi đè password mới. |
| Password đúng nhưng MFA chưa hoàn tất | Không cấp session đầy đủ, không giữ plaintext trong pending. |
| Lỗi writer KDF nhưng password verify thành công | Phân loại rehash failure theo policy; không bypass xác thực. |
| Lỗi KMS/pepper/reader | Fail closed khi không thể verify; không fallback thiếu pepper. |
| Canary `p=2` rồi rollback code | Reader vẫn verify được các record `p=2` đã ghi. |
| Tài khoản cũ không đăng nhập đến deadline | Có phương án reset/recovery, không hứa rehash toàn bộ tự động. |
| Logs, traces, APM, metrics | Không chứa password, PHC đầy đủ, pepper, cookie, OTP. |

### Pseudocode kiểm tra rehash + CAS

```python
# Pseudocode ứng dụng: các interface account_store, auth_policy,
# limiter, logger là giả định; KHÔNG chạy độc lập.
def login_password_stage(account_id: str, candidate_password: str):
    limiter.require_capacity(account_id)  # Trước KDF tốn tài nguyên.
    record = account_store.fetch_credentials(account_id)
    auth_policy.validate_record_profile(record)

    if not auth_policy.verify_password(record, candidate_password):
        return {"status": "rejected"}

    if auth_policy.needs_rehash(record):
        # Chỉ dùng password vừa verify và giữ scope ngắn.
        candidate_new_record = auth_policy.hash_current(candidate_password)
        changed = account_store.cas_rehash(
            account_id=account_id,
            old_hash=record.password_hash,
            old_version=record.version,
            new_hash=candidate_new_record,
        )
        if not changed:
            auth_policy.reconcile_changed_credential(account_id)

    # Password hợp lệ CHƯA cấp session khi cần MFA.
    return auth_policy.create_pending_mfa(account_id)
```

Đoạn code nhằm minh họa **đúng ranh giới chức năng**, không cung cấp implementation secure login. Cần `finally`/scope cho secret, anti-enumeration, CSRF/session, DB transaction, rate limit phân tán, chống replay MFA, xử lý lỗi, trạng thái account đổi trong lúc KDF và logging an toàn. Không dùng nó thay cho thư viện/password service đã được kiểm thử.

## 18. Checklist triển khai thay `parallelism`

- [ ] Xác định đang thay `p` của **Argon2id hay scrypt**, không nhầm với thread pool/concurrency.
- [ ] Đã ghi mục tiêu thực tế: latency, throughput, CPU/RAM, chi phí crack ngoại tuyến hay tương thích.
- [ ] Giải thích đúng `m,t,p` Argon2id; **`m` là tổng memory cost/KDF**, không tự nhân với `p`.
- [ ] Không coi tăng `p` là tăng bảo mật tuyến tính; có security review cho toàn profile.
- [ ] Benchmark `p` cũ và mới **giữ `m,t` không đổi** trong so sánh đầu tiên.
- [ ] Đo p50/p95/p99, throughput, peak RSS, CPU throttling và queue wait ở nhiều mức tải.
- [ ] Giới hạn KDF jobs đồng thời, tránh oversubscription và OOM; cân nhắc memory bandwidth.
- [ ] Writer profile mới có allowlist, version và startup validation; không cho client chọn cost.
- [ ] Reader xác minh **m,t,p của record đã lưu**, giới hạn profile trước khi gọi KDF.
- [ ] Không sửa `p` trên hash string cũ; chỉ rehash sau password verify đúng.
- [ ] Rehash bằng plaintext vừa verify với **salt mới**, dùng CAS old record/version.
- [ ] Có chính sách xử lý mật khẩu rõ trong scope MFA; không cache password chờ MFA.
- [ ] Không cấp session đầy đủ trước khi MFA và account policy đạt.
- [ ] Reader-first rollout trên mọi instance/region, canary và rollback giữ đọc được record mới.
- [ ] Theo dõi record còn profile cũ, xử lý account dormant và hạn hỗ trợ legacy.
- [ ] Với scrypt, đo đúng `N,r,p` và `maxmem`; không áp công thức Argon2id cho scrypt.
- [ ] Giữ salt, password hash record, pepper, reset token và log đúng phân loại bảo mật.
- [ ] Có ma trận kiểm thử đúng/sai password, profile lạ, KDF errors, concurrency, CAS và rollback.
- [ ] Báo cáo kết quả có dữ liệu **đo được**, quyết định chấp nhận rủi ro và người chịu trách nhiệm.

## 19. Ghi nhớ

**Đổi parallelism không phải đổi số request song song và không bảo đảm password hash mạnh hơn chỉ bằng tăng một con số.** Với Argon2id, `p` là số lanes và nằm trong thông số tạo hash; `m` là tổng memory cost danh nghĩa của một phép tính. Với scrypt, `p` có ngữ nghĩa thuật toán riêng; bcrypt và PBKDF2 không có cùng tham số `p` trong password hash record.

Để nâng cấp an toàn, phải **chọn một writer profile được phê duyệt, benchmark trên tải production-like, triển khai reader tương thích trước, xác minh record cũ bằng tham số đã lưu rồi rehash từ mật khẩu vừa xác minh với salt mới**. Ghi bằng CAS, quản lý MFA/phiên và giám sát tài nguyên; khi cần rollback phải vẫn đọc được hash mới đã ghi. Đây là cách gắn chặt **tính an toàn trước dò đoán ngoại tuyến** với **tính sẵn sàng và tính đúng đắn** của hệ thống đăng nhập thực tế.

### Tài liệu tham khảo

- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — số lanes `p`, memory `m`, passes `t`, ràng buộc tham số và định dạng.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — tham số `N,r,p` và cấu trúc scrypt.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, work factor, salt và migration.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — `PasswordHasher`, `verify` và `check_needs_rehash`.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — bảo vệ và xác minh memorized secrets.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — bảo vệ login, rate limit và reauthentication.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA và các ranh giới của luồng xác thực.
