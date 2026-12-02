# Chọn chi phí password hashing theo phần cứng

## 1. Vì sao work factor phải gắn với phần cứng?

Trong chương **Work factor**, bài **“Chọn chi phí theo phần cứng”** giải quyết một quyết định vận hành quan trọng: cấu hình thuật toán password hashing **tốn tài nguyên đến mức nào** để làm chậm việc dò đoán mật khẩu từ một bản sao hash bị lộ, nhưng vẫn cho phép người dùng hợp lệ đăng nhập với độ trễ và độ ổn định chấp nhận được.

Đây là một nội dung trọng tâm của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**: lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; đánh giá **Argon2id, bcrypt, scrypt, PBKDF2**; dùng **salt**, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

Không tồn tại một work factor “tốt nhất cho mọi máy”. Tham số phụ thuộc CPU, dung lượng và băng thông RAM, số request đăng nhập đồng thời, loại máy ảo/container, khả năng mở rộng, yêu cầu độ trễ, phiên bản thư viện và các ràng buộc tuân thủ. Một cấu hình chạy ổn trên máy phát triển có thể làm quá tải hệ thống xác thực khi nhiều người đăng nhập hoặc khi kẻ tấn công gửi yêu cầu hàng loạt.

Sau bài này, người học có thể:

- Nêu đúng ý nghĩa chi phí của từng thuật toán và ảnh hưởng lên kẻ tấn công ngoại tuyến.
- Lập ngân sách CPU/RAM và giới hạn số phép xác minh mật khẩu chạy đồng thời.
- Đo hiệu năng trên **phần cứng đại diện cho production**, thay vì chọn tham số chỉ theo tài liệu hoặc số đo ở máy cá nhân.
- Quyết định tham số theo mục tiêu độ trễ, thông lượng, khả năng chịu tải và mức bảo vệ.
- Triển khai thay đổi work factor theo từng giai đoạn, có kiểm chứng và khả năng khôi phục.
- Thiết kế việc **rehash** cho bản ghi cũ mà vẫn giữ tính tương thích và an toàn cho luồng đăng nhập.

## 2. Work factor bảo vệ trước mối đe dọa nào?

Nếu cơ sở dữ liệu chứa password hash bị đánh cắp, kẻ tấn công có thể thử các ứng viên mật khẩu **ngoại tuyến** bằng phần cứng riêng. Họ không bị giới hạn bởi rate limiting hoặc CAPTCHA của ứng dụng vì đã có dữ liệu cần thiết để tính và đối chiếu kết quả.

```mermaid
flowchart LR
    A["Ứng viên mật khẩu của kẻ tấn công"]
    B["KDF theo salt và tham số hash đã lưu"]
    C{"Digest trùng?"}
    D["Thử ứng viên kế tiếp"]
    E["Có thể xác định mật khẩu đã đoán trúng"]
    F["Work factor tăng chi phí mỗi lần thử"]

    A --> B --> C
    C -- "Không" --> D --> A
    C -- "Có" --> E
    F -. "Tác động lên thời gian / bộ nhớ" .-> B
```

**Work factor** là cấu hình chủ động tăng chi phí tính toán cho mỗi ứng viên. Kẻ tấn công càng cần nhiều phép tính hoặc càng cần nhiều bộ nhớ cho mỗi lần kiểm tra, số phỏng đoán họ có thể thử trong cùng ngân sách càng giảm.

Tuy nhiên, cùng một phép verify cũng phải chạy khi **người dùng hợp lệ** đăng nhập, nên chi phí bảo mật có đối ứng về hiệu năng. Phần cứng mạnh hơn không có nghĩa là nên tự động tăng tất cả tham số lên tối đa: cần dành tài nguyên cho ứng dụng, các dịch vụ khác và các tình huống lưu lượng tăng đột biến.

**Giới hạn bảo vệ:** KDF đủ mạnh không biến mật khẩu rất phổ biến thành một bí mật khó đoán và không chặn credential stuffing khi kẻ tấn công **đã biết đúng mật khẩu**. Vì vậy, hệ thống vẫn cần chống mật khẩu yếu/bị lộ, MFA hoặc passkey, giới hạn tốc độ và quản lý phiên.

## 3. Work factor của từng thuật toán

Mỗi thuật toán có cách biểu diễn “chi phí” khác nhau. Không thể so sánh trực tiếp `cost=12` của bcrypt với `time_cost=3` của Argon2id hay 600.000 vòng lặp PBKDF2; chúng không cùng đơn vị, không cùng kiểu tài nguyên và không chạy với tốc độ tương đương trên mọi phần cứng.

| Thuật toán | Tham số điều chỉnh chính | Tài nguyên bị tác động | Điểm cần nhớ |
|---|---|---|---|
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism` | RAM, băng thông bộ nhớ, CPU và độ trễ | Có tính **memory-hard**; `memory_cost` là ngân sách bộ nhớ tổng thể của một phép tính theo định nghĩa thư viện, không nhân trực tiếp thêm với `parallelism` |
| **scrypt** | `N` (work factor), `r` (block size), `p` (parallelization) | Bộ nhớ và CPU | Gần đúng, phần bộ nhớ lõi thường tỷ lệ với `128 × N × r` byte mỗi tác vụ; cần tính overhead và hành vi triển khai |
| **bcrypt** | `cost` / logarithmic work factor | Chủ yếu thời gian CPU | Trong mô hình chi phí của bcrypt, tăng cost một đơn vị thường làm công việc tính gần gấp đôi |
| **PBKDF2** | Số vòng lặp và biến thể PRF/HMAC | Chủ yếu thời gian CPU | Chi phí thường tăng gần tuyến tính theo số vòng; không tạo thuộc tính memory-hard tương tự Argon2id/scrypt |

### 3.1. Argon2id: ba nút điều chỉnh khác nhau

- **`memory_cost`**: lượng bộ nhớ dự kiến cho một phép hash. Một số thư viện như `argon2-cffi` dùng đơn vị **KiB**; `memory_cost=65536` tương ứng **64 MiB**.
- **`time_cost`**: số lượt xử lý được thuật toán thực hiện. Tăng tham số thường tăng thời gian tính, nhưng quan hệ thực tế phụ thuộc bộ nhớ, mức song song và thiết bị.
- **`parallelism`**: số lane/mức song song nội tại của phép tính. Có thể ảnh hưởng độ trễ của **một** lần hash, CPU sử dụng và băng thông RAM. Nó **không** phải số request đăng nhập được phép xử lý cùng lúc.

Ví dụ `m=65536,t=3,p=1` là một **bộ tham số minh họa**, không phải cấu hình cố định cho mọi dịch vụ. Một server nhiều lõi và RAM nhanh có thể đạt kết quả khác máy ảo nhỏ, ngay cả khi chạy cùng thư viện và cùng tham số.

**Lưu ý quan trọng:** `memory_cost` của Argon2id biểu thị tổng bộ nhớ dùng cho một instance KDF theo API thông dụng. Không được tính sai “64 MiB × 4 lane = 256 MiB” chỉ vì chọn `p=4`. Dù vậy, chạy **nhiều instance KDF đồng thời** thực sự làm tổng bộ nhớ tăng gần theo số instance, cộng overhead.

### 3.2. scrypt: kiểm soát cả kích thước bộ nhớ và độ song song

scrypt dùng các tham số `N`, `r`, `p` với những điều kiện hợp lệ riêng. Công thức gần đúng **`128 × N × r` byte** giúp ước lượng một thành phần bộ nhớ quan trọng, nhưng không thay việc đo RSS/peak memory của thư viện thực tế. Tham số `p` có thể tăng công việc tính và nhu cầu tài nguyên theo cách triển khai; một số API còn có giới hạn `maxmem`.

Không tự động coi `N` của scrypt là cùng khái niệm và đơn vị với số vòng lặp của PBKDF2 hoặc cost của bcrypt.

### 3.3. bcrypt: chi phí tăng nhanh theo cost

bcrypt có cách biểu diễn work factor theo lũy thừa. Việc tăng `cost` từng đơn vị thường dẫn tới gần gấp đôi thời gian tính trên cùng thiết bị và cùng triển khai, nên một thay đổi nhỏ có thể ảnh hưởng đáng kể thông lượng đăng nhập.

Ngoài chi phí, cần kiểm tra giới hạn đầu vào của thư viện: **nhiều triển khai bcrypt chỉ xử lý tối đa 72 byte mật khẩu**, không phải 72 ký tự. Tránh cắt ngầm đầu vào hoặc thay đổi quy ước mã hóa Unicode khi nâng cấp.

### 3.4. PBKDF2: số vòng lặp và loại HMAC

PBKDF2 thường dùng HMAC với một hàm băm mật mã cụ thể, chẳng hạn HMAC-SHA-256. Số vòng lặp càng cao, thời gian verify thường càng lớn. Đây là KDF dùng trong môi trường yêu cầu tương thích và một số phạm vi kiểm định, nhưng đặc tính memory-hard của nó khác Argon2id/scrypt.

Nếu hệ thống yêu cầu một thuật toán hoặc module đã được kiểm định, phải đánh giá **đúng thư viện, bản build, tham số và phạm vi kiểm định**; sử dụng tên “PBKDF2” không tự động đáp ứng mọi nghĩa vụ tuân thủ.

## 4. Các ràng buộc hiệu năng cần xác định trước khi benchmark

Muốn chọn chi phí theo phần cứng, trước hết cần lập **ngân sách vận hành**. Ít nhất phải trả lời được những câu hỏi sau:

| Nhóm ràng buộc | Câu hỏi cần trả lời | Ví dụ thông tin cần thu thập |
|---|---|---|
| **Độ trễ** | Login được phép chậm tối đa bao lâu trong điều kiện bình thường và giờ cao điểm? | p50/p95/p99 của toàn bộ API, không chỉ thời gian KDF |
| **Thông lượng** | Mỗi giây có bao nhiêu lần cần verify mật khẩu? | Số lần đăng nhập, số lần nhập sai, đăng nhập sau phiên hết hạn |
| **Lưu lượng đột biến** | Hệ thống có cao điểm theo giờ, ngày hoặc chiến dịch không? | Peak QPS và khoảng thời gian tăng tải |
| **CPU** | Máy có bao nhiêu vCPU/lõi và có bị chia sẻ với workload khác không? | CPU quota, giới hạn container, CPU throttling |
| **RAM** | Bao nhiêu bộ nhớ thật sự dành cho KDF sau khi dự trữ cho ứng dụng? | Memory limit, working set, overhead, số instance |
| **Mạng và hạ tầng** | Độ trễ DB, cache, IAM/MFA và network có góp phần lớn vào login không? | Trace từng giai đoạn của request |
| **Sẵn sàng** | Khi một node chết, node còn lại có chịu được lưu lượng không? | Hệ số dự phòng N−1, autoscaling và health check |
| **Bảo mật** | Có bao nhiêu truy cập độc hại có thể đến tầng verify? | Rate limiting, anti-abuse, giới hạn đồng thời và hàng đợi |
| **Thay đổi thuật toán** | Có bao nhiêu hash cũ cần nâng cấp ngay sau login hợp lệ? | Tỷ lệ cần rehash, tác động của hash + verify cùng request |

**Không dùng chỉ số thời gian trung bình** làm tiêu chí duy nhất. Một thuật toán đạt 150 ms ở máy phát triển nhưng gây p99 nhiều giây khi CPU bị throttling là cấu hình vận hành kém, dù thông số KDF nghe có vẻ mạnh.

### Nhu cầu ngoài KDF

Một request đăng nhập còn có truy vấn tài khoản, đọc trạng thái, kiểm tra chính sách, MFA/step-up, log bảo mật và phát hành phiên. Ngân sách độ trễ KDF phải được phân bổ từ **SLO của toàn luồng** và đo dưới các mức tải đại diện, không lấy toàn bộ thời gian cho phép đăng nhập làm thời gian KDF.

Nếu cùng một instance phục vụ API khác, CPU và RAM của KDF còn cạnh tranh với các API đó. Nên thiết kế cô lập tài nguyên hoặc hạn mức tác vụ để các yêu cầu đăng nhập sai không làm suy giảm toàn bộ sản phẩm.

## 5. Tính ngân sách CPU, RAM và số phép verify đồng thời

### 5.1. Bộ nhớ: nhân chi phí mỗi phép verify với số tác vụ chạy đồng thời

Với một cơ chế password hashing dùng khoảng `M` MiB mỗi phép tính, và `C` phép tính đang thực sự chạy đồng thời:

```text
RAM_KDF_xấp_xỉ = C × M + overhead
```

Nếu mỗi Argon2id dùng **64 MiB**, 32 phép verify đồng thời cần khoảng:

```text
32 × 64 MiB = 2.048 MiB = 2 GiB
```

Đây chỉ là phần bộ nhớ tính cho thuật toán, **chưa** gồm runtime, DB client, HTTP worker, heap, thread stack, overhead của thư viện và hoạt động khác. Một container có giới hạn RAM 2 GiB **không nên** cho phép 32 tác vụ loại này chạy đồng thời.

Về nguyên tắc, nếu ngân sách RAM dành riêng cho KDF là `B` MiB, cận trên lý thuyết có thể ước lượng là:

```text
C_mem ≤ floor(B / M)
```

Cận này chỉ dành cho thiết kế ban đầu: phải giảm thêm để có headroom và được xác minh bằng theo dõi memory peak trong thử tải. Với scrypt và các thư viện có overhead riêng, cần dùng số đo bộ nhớ thật để thay `M` lý thuyết.

### 5.2. CPU: tăng cost có thể giảm thông lượng

Nếu thời gian CPU hiệu dụng của một lần verify là `S` **core-second** (giả định đo được) và có `V` lõi CPU thực sự được phân bổ cho KDF, một cận trên giản lược là:

```text
QPS_ly_thuyet ≲ V / S
```

Ví dụ hoàn toàn giả định: mỗi phép verify cần `0,20 core-second` và chỉ có `2 core` dành cho KDF, cận trên thô là **10 phép/giây** trước khi tính scheduling, chia sẻ tài nguyên, contention hoặc dự phòng. Đây **không phải phép đo thật** cho Argon2id và cũng không phải thông lượng nên chạy liên tục ở mức 100% CPU.

Tính toán CPU có thể phức tạp hơn với nhiều lane, băng thông bộ nhớ, SMT hoặc nguồn tài nguyên bị chia sẻ. Đừng suy ra thông lượng trực tiếp từ **wall-clock latency** của một yêu cầu nếu phép tính sử dụng nhiều lõi.

### 5.3. Ước lượng tác vụ đang thực hiện bằng Little’s law

Ở tải ổn định, số tác vụ trung bình đang xử lý `L`, tốc độ đến `λ` (yêu cầu/giây) và thời gian tác vụ trung bình `W` (giây) liên hệ bởi:

```text
L = λ × W
```

Ví dụ **giả định**: trung bình 40 yêu cầu cần verify mỗi giây, thời gian verify trung bình **0,25 giây** ở điều kiện đo đó. Nếu hệ thống ổn định, số tác vụ đang xử lý trung bình khoảng **10**. Với 64 MiB mỗi phép, riêng phần memory-hard trung bình khoảng **640 MiB**.

Nếu lưu lượng tăng gấp 5 lần và thời gian verify vẫn giữ nguyên, kết quả mô hình là **50 tác vụ**, cần khoảng **3.200 MiB** trước overhead. Trong thực tế khi CPU/RAM tranh chấp, thời gian verify có thể **tăng**, làm số tác vụ tồn đọng lớn hơn mô hình này. Vì vậy phải dùng giới hạn đồng thời và điều khiển hàng đợi, không dựa duy nhất vào công thức.

**Chú ý:** Little’s law dùng **giá trị trung bình trong trạng thái ổn định**; không được thay `W` bằng p95 rồi diễn giải là số tác vụ p95, cũng không dùng nó để dự báo chính xác một đợt burst ngắn.

### 5.4. Đặt hạn mức đồng thời ở đâu?

Áp dụng giới hạn theo **instance hoặc pool thực thi KDF** phù hợp với tài nguyên thực tế. Giới hạn có thể dựa vào semaphore/worker pool; một hàng đợi nhỏ có backpressure, timeout và cơ chế từ chối quá tải rõ ràng sẽ giúp tránh tích lũy request không giới hạn.

Hạn mức thực tế phải không vượt ngân sách **RAM lẫn CPU** và nên chừa khoảng trống cho rehash, tính dummy hash và hoạt động khác. Nếu KDF được thực hiện bởi nhiều instance, cần tính tổng thể: nhân số instance có thể làm tăng khả năng phục vụ nhưng cũng tăng áp lực lên kho tài khoản, hệ thống chống lạm dụng và cơ sở dữ liệu.

## 6. Phương pháp benchmark có thể tái lập

Benchmark phải được thực hiện trên hệ thống kiểm thử được kiểm soát, có **cấu hình phần cứng giống hoặc gần production**: CPU, quota, RAM, kernel, runtime, trình biên dịch, phiên bản thư viện, cấu hình container và giới hạn điều phối tài nguyên.

### Bước 1. Chọn danh sách ứng viên cấu hình

Không thử mọi tổ hợp vô hạn. Chọn một số cấu hình có ý nghĩa: cấu hình hiện tại; cấu hình tối thiểu cần đánh giá từ hướng dẫn cập nhật; và vài phương án tăng bộ nhớ/số lượt/cost theo mục tiêu rủi ro. **Không giảm các tham số xuống dưới yêu cầu bảo mật của tổ chức chỉ để đạt benchmark đẹp.**

### Bước 2. Đo một phép hash/verify độc lập

- Làm ấm runtime, ghi rõ thư viện và cấu hình.
- Đo cả thời gian **hash** khi đăng ký/rehash và **verify** khi đăng nhập, vì hai thao tác sẽ cùng xuất hiện trong quá trình nâng cấp.
- Lấy nhiều mẫu, ghi p50/p95/p99 khi số mẫu đủ lớn để các phân vị có ý nghĩa; đo trên nhiều lần chạy.
- Theo dõi CPU, memory peak và các thông số throttling bên ngoài chương trình thử nghiệm.
- Dùng mật khẩu **giả lập**; không ghi mật khẩu hoặc hash thật của người dùng vào báo cáo.

### Bước 3. Thử tải đồng thời và các đường login thật

Thử với số request đồng thời tăng dần, bao gồm password đúng, password sai, tài khoản không tồn tại, login phải nâng cấp hash và các bước MFA hợp lệ. Các trường hợp này có thể có chi phí khác nhau. Không tạo lưu lượng tấn công trên hệ thống production ngoài quy trình được cho phép.

Quan sát sự khác biệt giữa **thời gian KDF** và **thời gian toàn request**. Phần mềm có thể tăng hàng đợi khi CPU/RAM chạm trần dù thời gian một phép hash độc lập có vẻ ổn.

### Bước 4. Đo trong các tình huống suy giảm

- Một node mất kết nối, node còn lại chịu tải lớn hơn.
- CPU bị throttling do quota hoặc cùng host có workload khác.
- Nhiều yêu cầu xác thực sai hoặc chiến dịch credential stuffing giả lập trong môi trường kiểm thử.
- Dòng hash cũ cần upgrade hàng loạt sau một đợt triển khai.
- Dịch vụ chống lạm dụng hoặc một thành phần upstream có độ trễ cao.

### Bước 5. Đánh giá theo ngưỡng chấp nhận được

| Chỉ số | Yêu cầu đánh giá |
|---|---|
| KDF p50/p95/p99 | Ổn định ở độ tải mục tiêu, không có đuôi trễ bất thường |
| Login end-to-end p95/p99 | Thỏa SLO của dịch vụ khi bao gồm DB, MFA, session |
| CPU utilization/throttling | Có headroom để chịu lỗi và tăng tải |
| RSS/peak memory, OOM | Không vượt giới hạn trong trường hợp nhiều verify đồng thời |
| QPS và tỷ lệ lỗi | Đạt nhu cầu thực; không rơi vào hàng đợi không giới hạn |
| Thời gian hash khi rehash | Không tạo đỉnh tải bất thường khi nhiều hash cũ được nâng cấp |
| Tác động chống lạm dụng | Có thể hạn chế tải KDF do bot, không khóa hàng loạt người dùng hợp lệ |

Không chấp nhận một cấu hình chỉ vì thời gian benchmark thấp ở môi trường không có tải. Cũng không có cơ sở khẳng định một số mili-giây nhất định là mức phòng vệ tuyệt đối: tốc độ của phần cứng bên tấn công không nhất thiết giống phần cứng máy chủ.

## 7. Ví dụ Python: đo Argon2id trên máy thử nghiệm

Ví dụ dùng `argon2-cffi` để đo **chi phí của một số cấu hình có tên rõ ràng** trên máy được chạy. Nó **không tự đề xuất cấu hình production**, không benchmark tính đồng thời hoặc số bộ nhớ đỉnh, và không ghi hash/mật khẩu vào output.

```python
from __future__ import annotations

import math
import statistics
from time import perf_counter

from argon2 import PasswordHasher
from argon2.low_level import Type

# Mật khẩu thử nghiệm giả lập; không dùng mật khẩu người dùng thật.
TEST_PASSWORD = "chi-la-mat-khau-kiem-thu-argon2id"
SAMPLES = 20

# Bộ tham số chỉ để so sánh có kiểm soát trên máy đo.
# memory_cost tính bằng KiB; 65536 KiB = 64 MiB.
CANDIDATES = {
    "candidate_A": dict(time_cost=2, memory_cost=32768, parallelism=1),
    "candidate_B": dict(time_cost=3, memory_cost=65536, parallelism=1),
}

def percentile_ms(samples: list[float], percentile: float) -> float:
    ordered = sorted(samples)
    index = max(0, min(len(ordered) - 1, math.ceil(percentile * len(ordered)) - 1))
    return ordered[index] * 1000

for name, cost in CANDIDATES.items():
    hasher = PasswordHasher(
        **cost,
        hash_len=32,
        salt_len=16,
        type=Type.ID,
    )

    # Warm-up để giảm ảnh hưởng lần khởi tạo đầu tiên.
    warmup_hash = hasher.hash(TEST_PASSWORD)
    assert hasher.verify(warmup_hash, TEST_PASSWORD)

    hash_times: list[float] = []
    verify_times: list[float] = []

    for _ in range(SAMPLES):
        started = perf_counter()
        stored = hasher.hash(TEST_PASSWORD)
        hash_times.append(perf_counter() - started)

        started = perf_counter()
        assert hasher.verify(stored, TEST_PASSWORD)
        verify_times.append(perf_counter() - started)

    print(
        name,
        "hash_p50_ms=", round(statistics.median(hash_times) * 1000, 1),
        "hash_p95_ms=", round(percentile_ms(hash_times, 0.95), 1),
        "verify_p50_ms=", round(statistics.median(verify_times) * 1000, 1),
        "verify_p95_ms=", round(percentile_ms(verify_times, 0.95), 1),
    )
```

**Cách dùng đúng:** chạy trong môi trường kiểm thử có giới hạn tài nguyên rõ ràng, lặp nhiều lần để đánh giá độ dao động, ghi cấu hình CPU/RAM/container và phiên bản thư viện ở hệ thống kiểm thử. Sau đó thử tải **đồng thời** bằng một công cụ riêng và đo RSS/CPU cùng độ trễ của toàn API. Không dùng số đo đơn luồng để suy ra trực tiếp khả năng chống phần cứng GPU/ASIC của đối thủ.

**Giới hạn của mã ví dụ:** 20 mẫu chỉ là minh họa ban đầu; p95 ở cỡ mẫu nhỏ có độ tin cậy hạn chế. Mã không đo đồng thời, không đo cgroup memory, không có lưu lượng nền và không ước lượng tỷ lệ thành công của một chiến dịch đoán mật khẩu. Các phần đó phải được bổ sung bằng kiểm thử hạ tầng phù hợp.

## 8. Ra quyết định từ kết quả đo

Hãy đánh giá theo **ràng buộc** thay vì công bố một tham số tối đa:

1. **Yêu cầu bảo mật:** thuật toán có đúng mục đích password hashing và tham số có đáp ứng chính sách/khuyến nghị cập nhật không?
2. **Nhu cầu người dùng:** p95/p99 login ở tải mục tiêu có đáp ứng SLO không?
3. **Dung lượng:** CPU, RAM và băng thông bộ nhớ còn đủ headroom khi mất một instance hoặc tải tăng không?
4. **Phòng vệ bot:** hệ thống có hạn chế người không đáng tin gửi vô số phép verify đắt tiền không?
5. **Khả năng di trú:** bản ghi cũ có thể xác minh và rehash một cách có kiểm soát không?
6. **Khả năng vận hành:** cấu hình, version thư viện, metrics và rollback đã có cơ chế quản lý rõ ràng chưa?

### Điều chỉnh theo ưu tiên tài nguyên

| Kết quả benchmark | Phương án cân nhắc | Cần đo tiếp |
|---|---|---|
| CPU còn đủ nhưng RAM gần giới hạn | Đánh giá giảm số phép verify đồng thời, cân đối memory cost và số instance | Memory peak, độ trễ hàng đợi, hiệu quả memory-hard |
| RAM còn nhưng CPU bị bão hòa | Điều chỉnh concurrency, time cost, CPU quota hoặc năng lực CPU | CPU core-second, throughput, throttling |
| Login đơn lẻ nhanh nhưng p99 dưới tải xấu | Giảm queue buildup, backpressure, thử tải theo nhiều mức đồng thời | p95/p99 end-to-end, timeout, lỗi |
| Một node hỏng làm cả cụm quá tải | Tăng headroom/phân phối tải hoặc thay đổi giới hạn verify theo capacity | Chịu lỗi N−1 và tốc độ scale out |
| Nhiều hash cũ cần nâng cấp | Giảm rủi ro đồng thời rehash qua rollout có kiểm soát | Tỷ lệ nâng cấp, CPU/RAM bổ sung, CAS update |
| Cost có vẻ đủ trên server nhưng mật khẩu người dùng yếu | Kiểm tra mật khẩu phổ biến/bị lộ, hỗ trợ passkey/MFA | Rủi ro từ mật khẩu dễ đoán và ATO |

**Không đánh đổi bảo mật bằng cách hạ cost tùy tiện khi bị bot tấn công.** Cần ưu tiên giải quyết giới hạn thử đăng nhập, giới hạn đồng thời, queue/backpressure và khả năng mở rộng. Nếu cân nhắc thay đổi tham số vì áp lực hiệu năng dài hạn, phải đánh giá lại mô hình đe dọa và chính sách bảo mật.

## 9. Tình huống: chọn cấu hình cho máy chủ xác thực

Giả định một instance chạy API đăng nhập có:

- **4 GiB** RAM được cấp cho toàn bộ tiến trình/container.
- **2 vCPU** có chia sẻ tài nguyên với các công việc ứng dụng.
- Nhóm vận hành tạm dành tối đa **1 GiB** cho các phép tính KDF đồng thời.
- Một ứng viên Argon2id dùng **64 MiB** memory cost mỗi lần verify (chỉ là cấu hình thử nghiệm).
- Số lượng đăng nhập và tỷ lệ nhập sai biến động theo thời điểm.

Về bộ nhớ, cận đơn giản là:

```text
1 GiB / 64 MiB = 16 phép verify đồng thời (cận lý thuyết)
```

**Không nên đặt ngay giới hạn bằng 16**: có overhead của thư viện, runtime và biến động mức sử dụng RAM; 2 vCPU cũng có thể nghẽn trước khi tới giới hạn RAM. Nhóm có thể thử lần lượt những giới hạn đồng thời thấp hơn, ví dụ **8 rồi 12**, như **điểm thử tải**, chứ không phải ngưỡng production được mặc định chấp nhận. Chỉ chọn giá trị sau khi quan sát độ trễ, CPU throttling, RSS/peak, tỷ lệ timeout và throughput.

Nếu không đủ năng lực phục vụ tải dự kiến, cần kết hợp phân luồng chống lạm dụng, queue có hạn, scale out hoặc tăng tài nguyên đã được đo. Chạy thêm pod/instance chỉ hữu ích khi tổng tài nguyên và hệ thống phụ trợ đủ sức chịu tải.

### Một thử nghiệm cần có

Thực hiện trong môi trường được cấp phép, với dữ liệu tổng hợp:

1. Đo verify đơn lẻ cho cấu hình Argon2id hiện tại và ứng viên mới.
2. Thử tăng dần lưu lượng đăng nhập hợp lệ, ghi p95/p99 và RAM.
3. Đưa vào tỷ lệ mật khẩu sai đại diện; quan sát số lần verify/giây.
4. Mô phỏng mất một instance và một đợt truy cập cao bất thường.
5. Xác nhận khi đạt giới hạn tài nguyên, hệ thống **giữ khả dụng trong phạm vi được thiết kế**, không OOM hoặc treo không giới hạn.
6. Đánh giá khả năng rehash của người dùng có hash cũ và chính sách bảo vệ tài khoản.

**Kết quả cần có** là một hồ sơ quyết định ghi rõ hardware, thuật toán, cost, library version, SLO, giới hạn đồng thời, quan sát tải, rủi ro còn lại và mốc rà soát tiếp theo. Chỉ ghi “Argon2id m=…, t=…” mà không có hồ sơ đo sẽ khó duy trì khi phần cứng đổi.

## 10. Tăng work factor mà không làm hỏng đăng nhập

Khi phần cứng mạnh hơn, tổ chức có thể tăng work factor hoặc chuyển từ thuật toán cũ sang thuật toán phù hợp hơn. Nhưng hệ thống đang lưu các bản ghi được tạo bằng **thuật toán và cost cũ**.

Chuỗi password hash có định dạng tự mô tả (ví dụ PHC với Argon2id) thường chứa đủ thông tin để **verify bằng tham số gốc**. Khi xác minh thành công, ứng dụng có thể đánh giá hash có cần nâng cấp và tạo hash mới từ **mật khẩu vừa được người dùng nhập**, với **salt mới**.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant Auth as Auth service
    participant DB as Kho credential
    participant KDF as Thư viện password hashing

    U->>Auth: Đăng nhập bằng mật khẩu
    Auth->>Auth: Anti-abuse và kiểm soát ngân sách verify
    Auth->>DB: Lấy hash có thuật toán/cost cũ
    DB-->>Auth: Stored hash
    Auth->>KDF: verify(password, storedHash)
    KDF-->>Auth: Đúng
    Auth->>Auth: Kiểm tra MFA/rủi ro/trạng thái tài khoản
    opt Hash cần nâng cấp
        Auth->>KDF: hash(password) với cost mới, salt mới
        KDF-->>Auth: Upgraded hash
        Auth->>DB: Cập nhật có điều kiện nếu hash cũ chưa đổi
    end
    Auth-->>U: Cấp phiên sau khi xác thực đầy đủ
```

### Điểm cần bảo vệ khi rehash

- **Chỉ rehash sau khi verify thành công**. Nếu dùng nhánh nâng cấp ngay trong login, cần tính cả công việc **verify cũ + hash mới** trong ngân sách CPU/RAM và giới hạn đồng thời.
- **Cập nhật có điều kiện** để không ghi đè một thay đổi mật khẩu vừa xảy ra ở request khác, ví dụ so sánh `password_hash` cũ hoặc version của credential khi ghi.
- **Xác minh trạng thái tài khoản/MFA** theo chính sách trước khi cấp quyền đầy đủ. Luồng nâng cấp không được trở thành cách bỏ qua các bước bảo vệ.
- **Không biến hash cũ thành hash mới bằng cách hash thêm digest cũ** rồi coi như nâng cấp tương đương. Muốn sinh hash mới đúng nghĩa cần mật khẩu vừa nhập hoặc quy trình đặt lại mật khẩu.
- **Tài khoản không hoạt động lâu:** cân nhắc phương án yêu cầu đặt lại mật khẩu an toàn, đặc biệt với thuật toán cũ đã quá yếu.
- **Theo dõi tỷ lệ rehash** và tuổi của từng nhóm hash; hệ thống cần biết khi nào có thể ngừng hỗ trợ thuật toán cũ.
- **Không log** mật khẩu, hash nguyên vẹn, OTP hoặc phiên; telemetry chỉ chứa metadata vận hành được phép.

**Với mật khẩu đã bị lộ**, tăng work factor cho chính mật khẩu đó không xóa rủi ro kẻ tấn công biết bí mật. Cần đánh giá yêu cầu đổi mật khẩu, thu hồi phiên nghi vấn, hỗ trợ MFA/passkey và ứng phó sự cố.

## 11. Bảo vệ tầng đăng nhập khi KDF đắt tiền

Work factor tăng đồng nghĩa mỗi request sai có thể tiêu tốn thêm CPU/RAM. Phải coi luồng xác minh là **tài nguyên hữu hạn** cần được bảo vệ.

### Luồng điều khiển khuyến nghị

```text
login(request):
    account_key = normalize_identifier(request.identifier)

    # Kiểm tra rủi ro / giới hạn theo tài khoản, nguồn, toàn hệ thống.
    if anti_abuse.reject_or_challenge(account_key, request.context):
        return safe_failure_or_challenge()

    # Kiểm soát số phép KDF chạy đồng thời.
    if not kdf_budget.try_acquire():
        return controlled_backpressure()

    try:
        stored_hash = credential_store.lookup(account_key)
        candidate_hash = stored_hash if exists else dummy_hash
        password_ok = password_hasher.verify(request.password, candidate_hash)
    finally:
        kdf_budget.release()

    anti_abuse.record_attempt(account_key, request.context, password_ok)
    if not exists or not password_ok:
        return generic_login_failure()

    # Đánh giá các bước bổ sung; chỉ cấp phiên khi hoàn tất.
    complete_risk_checks_and_mfa()
    return issue_authenticated_session()
```

Đây là **mã giả kiến trúc**, chưa xử lý đầy đủ timeout, exception, chống đua tranh, cập nhật rehash, giữ tài khoản bí mật khi phản hồi, cookie/session hoặc phân tán trạng thái giữa các instance. Trong thực tế phải đảm bảo không rò rỉ sự tồn tại tài khoản qua mã HTTP, phản hồi hoặc thời gian; xử lý chi phí của dummy hash và các nhánh chống lạm dụng nhất quán với mô hình rủi ro.

Các lớp kiểm soát nên kết hợp:

- **Rate limiting nhiều chiều:** theo định danh tài khoản chuẩn hóa, nguồn, thiết bị/tín hiệu rủi ro và tổng lưu lượng.
- **Giới hạn số phép KDF đồng thời:** dựa trên CPU/RAM thực, không xếp hàng vô hạn.
- **Backpressure/challenge có kiểm soát:** giảm lưu lượng đáng ngờ mà hạn chế khóa tài khoản của người hợp lệ.
- **MFA hoặc passkey:** giảm thiệt hại khi mật khẩu đã bị đoán/lộ; bảo vệ cả luồng khôi phục và thay đổi yếu tố xác thực.
- **Theo dõi tải:** CPU throttling, RAM, queue depth, KDF p95/p99, tỷ lệ timeout và tỷ lệ người dùng thật bị ảnh hưởng.

Không phụ thuộc CAPTCHA hoặc ngưỡng IP đơn lẻ: lưu lượng phân tán, NAT hợp pháp và thiết bị di động có thể khiến các tín hiệu này thiếu chính xác.

## 12. Triển khai chính sách cost theo từng giai đoạn

Việc tăng work factor là một thay đổi có tác động đến dữ liệu và vận hành, nên cần quản lý bằng quy trình rõ ràng:

1. **Lập hồ sơ hiện trạng:** thuật toán, phiên bản, tham số, tỷ lệ hash cũ, SLO, hiệu năng theo phần cứng hiện có.
2. **Chọn cấu hình ứng viên:** đối chiếu chính sách bảo mật và hướng dẫn cập nhật, kèm mục tiêu khả năng phục vụ.
3. **Benchmark và thử tải:** đo các chỉ số trong chương này trên hạ tầng tương đương production.
4. **Triển khai giới hạn theo cụm/instance:** điều chỉnh kdf worker pool, hàng đợi có giới hạn, chống lạm dụng và giám sát.
5. **Canary/cập nhật dần:** áp dụng hash mới cho một nhóm luồng tạo/đổi mật khẩu được kiểm soát, theo dõi latency và lỗi. Bảo đảm mọi instance có thể verify các định dạng được phép đang tồn tại.
6. **Kích hoạt rehash có điều kiện:** nâng cấp từ mật khẩu xác minh hợp lệ; giới hạn tác động khi nhiều người dùng cùng cần rehash.
7. **Giám sát và phản ứng:** nếu lỗi tăng, ưu tiên rollback mã gây lỗi hoặc thay đổi cách phân phối tải. Không làm mất khả năng verify hash mới đã được tạo.
8. **Đánh giá định kỳ:** xem lại cost sau khi thay đổi phần cứng, thư viện, quy mô người dùng, mô hình tấn công hoặc yêu cầu tuân thủ.

### Rủi ro khi rollback

Nếu canary đã tạo một số hash bằng tham số mới, phiên bản ứng dụng cũ phải vẫn có thể **verify hash mới**. Rollback toàn bộ thư viện/cấu hình về bản không hỗ trợ định dạng mới có thể khiến người dùng không đăng nhập được. Vì vậy, khả năng đọc **cả hash cũ và hash mới** cần được xác minh trước khi mở rộng rollout.

Một thay đổi cost có thể được hoàn tác ở phần **chính sách tạo hash mới**, nhưng không được giả định rằng bản ghi đã nâng cấp sẽ tự biến về cấu hình cũ. Kế hoạch rollback nên phân biệt cấu hình cho các hash tương lai với khả năng xử lý dữ liệu hiện có.

## 13. Sai lầm thường gặp khi chọn chi phí

| Sai lầm | Vì sao sai? | Cách xử lý |
|---|---|---|
| Chọn tham số theo máy lập trình viên | CPU/RAM/quota khác production, kết quả thiếu giá trị vận hành | Benchmark trên hạ tầng đại diện |
| Dùng một con số cost để so mọi KDF | Thuật toán và đơn vị tham số khác nhau | So trên cả rủi ro mật mã, CPU/RAM và workload |
| Tăng cost tối đa để “an toàn tuyệt đối” | Có thể làm suy giảm login và gây OOM/DoS; không cứu mật khẩu bị lộ | Chọn cost theo chính sách, tải và ngân sách tài nguyên |
| Chỉ đo thời gian 1 lần hash | Bỏ qua đuôi độ trễ, tranh chấp RAM/CPU và quá tải hàng đợi | Đo nhiều mẫu và thử tải đồng thời |
| Đếm RAM Argon2id bằng `memory_cost × parallelism` | `memory_cost` thường là **tổng memory của một phép Argon2id**, không phải mỗi lane | Nhân memory mỗi phép với số phép đang chạy, cộng overhead |
| Không tính rehash trong login | Hash cũ cần verify và hash lại, tạo thêm áp lực khi rollout | Dự toán riêng và rollout kiểm soát |
| Chỉ giới hạn request theo IP | Có thể bị né tránh; NAT có thể tạo báo động nhầm | Kết hợp account/source/global quota và tín hiệu khác |
| Hạ cost khi bị credential stuffing | Làm giảm bảo vệ hash trong rò rỉ ngoại tuyến, chưa xử lý gốc | Chống bot, limit verify đồng thời, backpressure |
| Chỉ nâng cấu hình mà bỏ qua hash cũ | Hash đã lưu vẫn dùng tham số cũ và dữ liệu lộ trước đó vẫn yếu | Rehash sau login hợp lệ, reset khi cần, quản lý phiên bản |
| Coi tốc độ server là tốc độ tấn công | Đối thủ có thể dùng phần cứng khác hoặc tối ưu hóa khác | Không suy ra thời gian bị phá tuyệt đối từ một benchmark |

## 14. Checklist nghiệm thu và câu hỏi tự kiểm tra

**Checklist:**

- [ ] Dùng password hashing chuyên dụng (ưu tiên Argon2id khi thích hợp; scrypt/bcrypt/PBKDF2 theo ràng buộc), không dùng SHA-256/MD5 thuần để lưu mật khẩu.
- [ ] Mỗi bản ghi có salt ngẫu nhiên riêng và lưu đủ thuật toán, cost, salt, digest để verify/nâng cấp.
- [ ] Có hồ sơ phần cứng, CPU quota, memory limit, phiên bản thư viện và SLO đăng nhập.
- [ ] Benchmark cả hash/verify độc lập và tải đồng thời; theo dõi p95/p99, CPU, RAM, throughput và queue.
- [ ] Tính ngân sách số phép KDF đồng thời, chừa tài nguyên cho ứng dụng và tình huống node hỏng.
- [ ] Có anti-abuse trước KDF, giới hạn đồng thời và hàng đợi/backpressure hữu hạn.
- [ ] Kịch bản đăng nhập sai, tài khoản không tồn tại, rehash và MFA đều đã được thử trong môi trường phù hợp.
- [ ] Lộ trình nâng cấp hash cũ có kiểm soát và không làm hỏng tương thích khi canary/rollback.
- [ ] Cost được rà soát sau thay đổi phần cứng, phiên bản thư viện và khi có khuyến nghị bảo mật mới.
- [ ] Không đưa mật khẩu, OTP, token hoặc bản ghi hash nguyên vẹn vào log/telemetry thông thường.

**Câu hỏi tự kiểm tra:**

1. Tại sao `time_cost=3` của Argon2id không tương đương `cost=12` của bcrypt?
2. Với Argon2id dùng `64 MiB`/phép và 24 phép verify thực sự đồng thời, riêng bộ nhớ thuật toán xấp xỉ bao nhiêu?
3. Vì sao không thể chọn concurrency chỉ dựa vào RAM mà bỏ qua CPU/throttling?
4. Đâu là sự khác nhau giữa p95 của một phép hash và p95 toàn luồng đăng nhập?
5. Vì sao tăng work factor làm giảm số phỏng đoán ngoại tuyến nhưng đồng thời có thể gây DoS nếu thiếu chống lạm dụng?
6. Nếu hash cũ dùng cost thấp, khi nào có thể nâng cấp mà không buộc người dùng đặt lại mật khẩu?
7. Vì sao rollback mã sau canary phải giữ khả năng verify hash do phiên bản canary đã tạo?
8. Tại sao benchmark trên máy chủ không cho biết chính xác tốc độ dò mật khẩu của GPU/ASIC bên tấn công?

**Kết luận:** chọn work factor là quyết định dựa trên **mô hình đe dọa và số đo tài nguyên thực tế**. KDF cần đủ tốn kém để làm việc thử mật khẩu ngoại tuyến đắt hơn, nhưng phải vận hành được dưới lưu lượng hợp lệ và lưu lượng bất thường. Chọn thuật toán phù hợp, dùng salt độc lập, đo CPU/RAM/độ trễ theo tải thực, giới hạn số phép verify đồng thời và nâng cấp hash có kiểm soát là các phần không thể tách rời của một hệ thống lưu và xác minh mật khẩu an toàn.
