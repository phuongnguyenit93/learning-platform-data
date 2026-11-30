# Giới hạn worker

**Giới hạn worker** là cách kiểm soát số phép xác minh hoặc tạo password hash được phép chạy đồng thời, số request được chờ, lượng CPU/RAM dành cho KDF và cách hệ thống phản ứng khi năng lực đã đầy. Trong dịch vụ xác thực, một lần gọi **Argon2id, bcrypt, scrypt hoặc PBKDF2** có thể tiêu tốn đáng kể tài nguyên. Nếu mỗi request tự tạo một thread/task rồi gọi KDF không giới hạn, một đợt login hợp lệ hoặc một cuộc tấn công có thể làm cạn RAM, chiếm CPU, tăng độ trễ toàn hệ thống và khiến người dùng không thể đăng nhập.

Bài thuộc chương **Khả năng mở rộng** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module hướng dẫn lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing một chiều với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, dùng salt riêng, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Trong phạm vi này, **worker** là một đơn vị thực thi có thể nhận một tác vụ KDF; nó có thể là thread, process, task trong pool hoặc slot được cấp phát bởi một dịch vụ chuyên trách. Tên gọi không quan trọng bằng việc có **giới hạn tài nguyên thực thi được**.

> **Nguyên tắc:** KDF phải chạy trong một ngân sách CPU/RAM có giới hạn; hàng đợi phải hữu hạn; admission control phải xảy ra **trước KDF**; và khi quá tải, hệ thống phải từ chối hoặc trì hoãn có kiểm soát. Không tạo worker cho từng request, không để queue tăng vô hạn và không tự hạ cost password hash để cứu một node đang quá tải.

## 1. Vì sao password KDF cần giới hạn worker?

Một login request có thể kích hoạt:

1. Đọc password record và kiểm tra metadata;
2. Áp dụng đúng text profile/encoding;
3. Chạy KDF để xác minh candidate;
4. Có thể tạo hash mới nếu rehash sau login;
5. Kiểm tra MFA/session và ghi trạng thái.

Trong đó, KDF thường là bước tiêu tốn CPU/RAM nhất. Một attacker không cần biết mật khẩu đúng: họ có thể gửi nhiều password sai để ép server chạy KDF liên tục. Nếu hệ thống nhận vô hạn request và không giới hạn worker, CPU và RAM bị tiêu thụ cho các phép tính không tạo giá trị cho người dùng.

```mermaid
flowchart TD
    A["Login requests"] --> B["Cheap validation + rate limit"]
    B --> C["Bounded KDF admission"]
    C -->|Slot available| D["Finite worker pool"]
    D --> E["Argon2id / bcrypt / scrypt / PBKDF2"]
    E --> F["Verify result"]
    C -->|Queue full / no slot| G["Reject or controlled retry"]
    F --> H["MFA / session policy"]
```

### Những hậu quả khi không giới hạn

| Vấn đề | Diễn biến | Tác động |
| --- | --- | --- |
| RAM exhaustion | Nhiều Argon2id/scrypt cùng cấp phát memory | OOM kill, restart loop, ảnh hưởng request khác |
| CPU saturation | Nhiều bcrypt/PBKDF2 hoặc KDF song song | Login p95/p99 tăng, API khác chậm |
| Queue growth | Request đến nhanh hơn worker xử lý | Bộ nhớ queue tăng, timeout hàng loạt |
| Thread explosion | Mỗi request tạo thread mới | Scheduler/context switch và memory overhead |
| Retry storm | Client retry khi timeout/503 | Tải tăng thêm đúng lúc hệ thống yếu |
| Cross-tenant starvation | Một tenant chiếm hết KDF slots | Người dùng khác không thể đăng nhập |
| Autoscaling amplification | Traffic xấu khiến cluster scale out | Chi phí tăng và mở rộng bề mặt tấn công |

**Password KDF cố ý đắt** để làm offline guessing tốn kém. Đặc tính này cũng khiến server cần kiểm soát số phép tính đang chạy. Mục tiêu là chọn cost đủ mạnh cho password storage và đặt **concurrency phù hợp với năng lực thật**.

## 2. Worker là gì trong luồng xác thực?

Worker có thể được triển khai theo nhiều cách:

- **Thread pool:** một số thread cố định lấy tác vụ từ queue.
- **Process pool:** một số process riêng, có thể cô lập runtime/memory tốt hơn tùy nền tảng.
- **Async semaphore:** giới hạn số coroutine được phép bước vào đoạn KDF đồng thời; KDF đồng bộ vẫn cần thread/process executor phù hợp để không block event loop.
- **Dedicated KDF service:** auth service gửi yêu cầu tới một dịch vụ riêng có admission control và ngân sách tài nguyên độc lập.
- **Container/pod worker:** số process/slot trong mỗi replica được cấu hình theo CPU/RAM limit.

Một worker đang chạy KDF có thể được coi là **một slot đang bận**. Một request đang chờ slot không phải worker đang chạy. Hệ thống cần giới hạn riêng:

1. Số KDF đang chạy đồng thời;
2. Số request được xếp hàng;
3. Thời gian tối đa chờ trong queue;
4. Tổng thời gian request được phép tồn tại;
5. Số request đến từ một nguồn/tài khoản/tenant.

### Đừng nhầm số thread với số KDF slot

Nếu thread pool có 32 thread nhưng semaphore chỉ cho 4 KDF chạy, tối đa 4 phép KDF đồng thời qua đường đó. Ngược lại, có 4 worker process nhưng mỗi worker tự tạo thêm nhiều thread/parallel KDF, số luồng thực thi có thể lớn hơn dự kiến.

**Một giới hạn chỉ có hiệu lực nếu tất cả đường gọi KDF đều đi qua nó.** Nếu login route dùng semaphore nhưng password reset, signup, change-password, MFA recovery hoặc background rehash gọi KDF trực tiếp, tổng tải vẫn có thể vượt ngân sách.

## 3. Chi phí của từng thuật toán ảnh hưởng worker ra sao?

Các thuật toán có đặc tính tài nguyên khác nhau. Không thể chọn cùng một số worker cho mọi KDF chỉ vì mỗi request được gọi là “một lần verify”.

| KDF | Tài nguyên chính | Tham số quan trọng | Ý nghĩa với worker pool |
| --- | --- | --- | --- |
| **Argon2id** | RAM và CPU; memory-hard | memory cost (KiB), time cost, parallelism | Mỗi tác vụ có thể chiếm hàng chục MiB hoặc hơn; concurrency bị giới hạn bởi RAM trước |
| **scrypt** | RAM và CPU; memory-hard | N, r, p, dkLen | Bộ nhớ phụ thuộc N/r; cần guard metadata và tổng RAM |
| **bcrypt** | CPU | cost/rounds, prefix, input handling | Không memory-hard tương tự Argon2id; cost cao làm worker bận lâu hơn |
| **PBKDF2-HMAC** | CPU | PRF, iterations, dkLen | Iterations cao kéo dài thời gian CPU; nhiều request đồng thời làm bão hòa core |

### Ước lượng sơ bộ Argon2id

Nếu memory cost của Argon2id là `65536 KiB`, giá trị đó tương đương khoảng **64 MiB cho một phép KDF** theo đơn vị memory cost của thư viện. Với 8 phép chạy đồng thời:

\[
8 \times 64\ \mathrm{MiB} = 512\ \mathrm{MiB}.
\]

Đây chỉ là vùng memory chính được yêu cầu bởi KDF; **chưa** tính heap, runtime, thread stack, HTTP buffers, DB pool, allocator overhead, các tác vụ nền và hệ điều hành. Vì vậy, pod có giới hạn RAM 1 GiB không nên mặc định cho phép 8 phép Argon2id cùng lúc.

### Ước lượng sơ bộ scrypt

Một công thức thường dùng để ước lượng vùng bộ nhớ chính của scrypt là:

\[
M \approx 128 \times N \times r\ \text{bytes}.
\]

Ví dụ `N=2^{15}, r=8`:

\[
128 \times 32768 \times 8 = 33{,}554{,}432\ \text{bytes}
\approx 32\ \mathrm{MiB}.
\]

Con số này là ước lượng cho phần memory chính, chưa gồm overhead và các chi tiết triển khai. `p` có thể làm tăng tổng công việc và ảnh hưởng tài nguyên theo cách thư viện triển khai. Cần kiểm tra API cụ thể và đặt giới hạn memory.

### bcrypt và PBKDF2

Với bcrypt, cost tăng làm thời gian CPU tăng mạnh (thường xấp xỉ theo cấp số nhân với cost). Với PBKDF2, iterations tăng gần tuyến tính lượng HMAC cần tính. Cả hai có thể làm CPU bận lâu hơn khi concurrency cao. Không được suy ra “bcrypt không dùng RAM nên số worker là vô hạn” — mỗi thread/process vẫn có overhead và CPU vẫn hữu hạn.

**Các ví dụ số chỉ minh họa cách tính ngân sách**, không phải cấu hình mặc định production. Cost cần được benchmark trên phần cứng và môi trường triển khai thực tế.

### Salt không phải worker ID

Khi **tạo password hash mới**, thư viện hoặc ứng dụng phải sinh salt riêng bằng **CSPRNG** (cryptographically secure pseudorandom number generator), theo độ dài và format của KDF. Không tạo salt từ worker ID, pod name, timestamp, username hoặc một biến môi trường dùng chung. Khi verify, dùng salt đã lưu trong encoded record; không sinh salt mới để kiểm tra password. Hai worker cùng tạo hash cho cùng một password thường phải tạo hai salt khác nhau và hai encoded hash khác nhau — đó là hành vi đúng, không phải config drift.

## 4. Tính ngân sách RAM trước khi chọn concurrency

Với KDF memory-hard, đặt giới hạn worker từ ngân sách RAM là bước quan trọng.

Một công thức bảo thủ để lập kế hoạch:

\[
C_{\text{RAM}} =
\left\lfloor
\frac{R_{\text{pod}} - R_{\text{base}} - R_{\text{reserve}}}
{M_{\text{KDF}}}
\right\rfloor
\]

Trong đó:

- `R_pod`: memory limit thực tế của container/pod;
- `R_base`: mức dùng RAM nền khi chưa chạy KDF cao điểm;
- `R_reserve`: khoảng dự phòng cho spike, allocator, runtime và các tiến trình khác;
- `M_KDF`: ngân sách RAM ước lượng cho một phép KDF;
- `C_RAM`: số phép KDF đồng thời tối đa theo RAM.

Ví dụ minh họa:

| Thành phần | Giá trị giả định |
| --- | ---: |
| Pod memory limit | 1024 MiB |
| Runtime + app + DB pool khi tải cao | 280 MiB |
| Reserve cho spike/overhead | 168 MiB |
| Argon2id memory cost | 64 MiB |
| RAM còn dành cho KDF | 576 MiB |
| Giới hạn theo RAM lý thuyết | 9 phép |

Không nhất thiết cấu hình 9 slot. Có thể chọn 6 hoặc ít hơn để có khoảng an toàn và đo thực tế. Nếu allocator hoặc thư viện có peak memory cao hơn giả định, số slot thực tế phải giảm.

### Dùng ngân sách tổng thay vì chỉ nhìn KDF

Container còn phải xử lý HTTP, TLS, serialization, database connections, logging và các tác vụ nền. Một worker KDF có thể giữ input/output và stack trong lúc memory-hard allocation đang hoạt động. **Không cấp toàn bộ RAM còn lại cho KDF**.

### Không tính RAM bằng cách lấy memory limit chia đều một cách máy móc

Memory cost trong PHC hoặc record là metadata do record cũ lưu. Nếu record có cost lớn hơn current policy, verifier vẫn cần kiểm tra guard và xử lý theo profile được cho phép. Không để record bất thường buộc cấp phát vượt giới hạn chỉ vì phép chia cho ra một số worker hợp lệ.

## 5. Tính ngân sách CPU và parallelism

RAM không phải giới hạn duy nhất. bcrypt và PBKDF2 chủ yếu tiêu thụ CPU; Argon2id và scrypt cũng cần CPU đáng kể. Một dịch vụ có thể đủ RAM cho 20 tác vụ nhưng chỉ có CPU để xử lý 5 tác vụ mà vẫn giữ latency hợp lý.

Một cách ước lượng sơ bộ:

\[
C_{\text{CPU}} \le
\frac{N_{\text{core}} \times U_{\text{budget}}}
{K_{\text{CPU per job}}}
\]

Trong đó:

- `N_core` là số core CPU có thể sử dụng theo cgroup/container limit;
- `U_budget` là phần CPU dành cho KDF sau khi chừa ngân sách cho HTTP/runtime/DB;
- `K_CPU per job` là mức CPU trung bình một KDF chiếm trong thời gian chạy, đo trên đúng cấu hình thư viện.

Đây là **mô hình lập kế hoạch**, không phải công thức chính xác cho mọi scheduler. CPU có thể được chia theo thời gian, một KDF có thể dùng nhiều thread, và latency chịu ảnh hưởng bởi memory bandwidth/cache contention.

### Argon2id parallelism không phải số worker của ứng dụng

Tham số `p` trong Argon2id điều khiển mức parallelism bên trong một phép KDF. Nó **khác** với số phép KDF ứng dụng cho chạy đồng thời.

Ví dụ:

```text
Application KDF slots = 4
Argon2id parallelism p = 2

Tối đa 4 phép verify đồng thời.
Mỗi phép có thể sử dụng tối đa 2 lane/worker nội bộ tùy implementation.
Tổng runnable execution có thể lớn hơn 4.
```

Không nhân máy móc `4 × 2 = 8 CPU cores` trong mọi trường hợp, nhưng cần tính đến nội bộ parallelism khi benchmark. Nếu mỗi KDF tự tạo thread pool và app cũng tạo thread pool lớn, oversubscription có thể làm CPU context switch tăng và latency xấu đi.

### Cân bằng RAM, CPU và latency

Giới hạn concurrency nên thỏa đồng thời:

\[
C_{\text{KDF}} \le \min(C_{\text{RAM}}, C_{\text{CPU}}, C_{\text{operational}})
\]

`C_operational` là giới hạn vận hành theo SLO, khả năng chịu tải, số worker thực tế và phần headroom dành cho các endpoint khác. Giá trị cuối cùng nên được xác định bằng **benchmark và load test**, không chỉ từ công thức.

## 6. Queue phải hữu hạn

Khi mọi KDF slot đều bận, request mới có thể chờ trong queue. Queue hữu hạn giúp hệ thống có **điểm dừng rõ ràng**.

| Thiết kế | Hành vi | Hậu quả |
| --- | --- | --- |
| Queue vô hạn | Nhận mọi request, chờ tới lượt | Memory tăng, request hết hạn trước khi chạy, retry storm |
| Queue hữu hạn + timeout | Chỉ nhận số request chờ đã định | Từ chối sớm khi quá tải, bảo vệ worker |
| Không queue, try-acquire | Chỉ chạy nếu có slot ngay | Latency dễ dự đoán, cần client retry hợp lý |
| Queue lớn nhưng không có deadline | Request cũ vẫn chạy sau khi client bỏ cuộc | KDF tiêu tốn tài nguyên vô ích |

**Queue length là một phần của ngân sách**, không chỉ là một tham số hiệu năng. Mỗi item có thể giữ request context, identifier, connection state, callback và buffer. Queue lớn cũng kéo dài thời gian chờ trước khi KDF bắt đầu.

### Công thức thời gian chờ đơn giản

Nếu có `C` worker và mỗi KDF trung bình mất `T` giây, throughput lý thuyết gần đúng là:

\[
\lambda_{\text{service}} \approx \frac{C}{T}
\]

Nếu 4 worker, mỗi KDF mất 0,4 giây:

\[
\lambda_{\text{service}} \approx \frac{4}{0.4}=10
\text{ phép/giây}.
\]

Đây là ước lượng lý tưởng khi tác vụ độc lập và không có contention; thực tế throughput có thể thấp hơn khi RAM bandwidth/CPU bị tranh chấp. Nếu request đến đều 20 phép/giây, queue sẽ tăng dần vì arrival rate lớn hơn service rate.

### Queue không thay thế admission control

Nếu queue chứa 1000 request nhưng mỗi KDF slot chỉ xử lý 10 phép/giây, request cuối có thể chờ gần 100 giây. Nhiều request login đã hết deadline vẫn được thực thi sau đó. **Từ chối sớm** thường tốt hơn nhận quá nhiều việc mà không thể hoàn thành trong thời gian hữu ích.

## 7. Admission control trước KDF

Admission control quyết định một request có được phép tiêu thụ KDF resource hay không. Nó nên chạy sau những kiểm tra rẻ, trước khi gọi KDF nặng.

### Thứ tự xử lý tham khảo

1. Giới hạn body size, parse request và validate định dạng cơ bản;
2. Kiểm tra rate limit theo nguồn/identifier/tenant theo policy;
3. Tìm credential record và kiểm tra account state theo consistency contract;
4. Validate scheme, salt, tag, cost, text profile và record size;
5. Kiểm tra deadline/request cancellation;
6. Cấp KDF slot hoặc queue slot có giới hạn;
7. Chạy đúng một verifier;
8. Trả kết quả hoặc xử lý rehash theo ngân sách riêng.

**Không chạy KDF trước khi kiểm tra cost metadata.** Một record Argon2id có `m` cực lớn, scrypt có `N/r` bất thường hoặc PBKDF2 có iterations khổng lồ có thể tạo DoS chỉ bằng một request.

### Sơ đồ admission control

```mermaid
flowchart TD
    A["HTTP request"] --> B["Body / encoding limits"]
    B --> C["Rate limit + account policy"]
    C --> D["Load and validate password record"]
    D --> E{"Scheme and cost allowed?"}
    E -->|No| F["Fail closed / recovery"]
    E -->|Yes| G{"KDF slot available?"}
    G -->|Yes| H["Run KDF"]
    G -->|No| I{"Bounded queue has room?"}
    I -->|Yes| J["Wait within deadline"]
    I -->|No| K["429 / 503 controlled rejection"]
    J --> H
    H --> L["Verify result"]
```

### Admission control phải dùng cùng một đường cho mọi endpoint

Các route có thể vô tình bỏ qua limiter:

- Login bằng password;
- Signup/đăng ký tài khoản;
- Change password;
- Password reset hoàn tất;
- Rehash sau login;
- Admin reset credential;
- Import/migration hoặc background batch.

**Tổng tải KDF là tổng của mọi route**, không phải chỉ endpoint login. Tất cả phải qua resource budget chung hoặc pool được phân bổ có chủ ý.

## 8. Pseudocode bounded worker pool

Ví dụ dưới đây minh họa **giới hạn số tác vụ KDF và queue**. Đây là pseudocode theo phong cách Python async; cách dùng thread/process executor cần điều chỉnh theo thư viện và runtime.

```python
import asyncio


class KdfBusy(Exception):
    pass


class BoundedKdfGate:
    def __init__(self, max_inflight: int, max_waiting: int):
        self.slots = asyncio.Semaphore(max_inflight)
        self.max_inflight = max_inflight
        self.max_waiting = max_waiting
        self.waiting = 0
        self.lock = asyncio.Lock()

    async def run(self, operation, *, wait_timeout: float):
        # Chỉ minh họa giới hạn số request đang chờ admission.
        async with self.lock:
            if self.slots.locked() and self.waiting >= self.max_waiting:
                raise KdfBusy()
            self.waiting += 1

        acquired = False
        try:
            await asyncio.wait_for(
                self.slots.acquire(), timeout=wait_timeout
            )
            acquired = True
        except asyncio.TimeoutError:
            raise KdfBusy()
        finally:
            async with self.lock:
                self.waiting -= 1

        try:
            # operation phải chạy trong executor/process pool phù hợp.
            return await operation()
        finally:
            if acquired:
                self.slots.release()
```

**Giới hạn của pseudocode:** đây là minh họa cho semaphore và bounded waiting counter, không phải queue implementation production. `asyncio.Semaphore.locked()` không phải phép atomic try-acquire; giữa bước kiểm tra và acquire có thể có race, và các task chờ semaphore vẫn được tạo trong event loop. Trong production nên dùng **bounded queue + worker cố định** hoặc primitive try-acquire/admission có tính nguyên tử; không tạo task vô hạn rồi mới đợi semaphore.

### Mẫu worker queue cố định

```python
# PSEUDOCODE: queue có maxsize và số worker cố định.
queue = asyncio.Queue(maxsize=MAX_WAITING)


async def submit_kdf(job, deadline):
    if deadline <= monotonic():
        raise RequestExpired()
    try:
        queue.put_nowait(job)
    except asyncio.QueueFull:
        raise KdfBusy()
    return await wait_for_job_result(job, deadline=deadline)


async def kdf_worker():
    while service_is_running():
        job = await queue.get()
        try:
            if job.cancelled or job.deadline <= monotonic():
                job.complete_as_expired()
                continue
            result = await run_in_dedicated_executor(job.operation)
            job.complete(result)
        except Exception as exc:
            job.complete_as_error(classify_kdf_error(exc))
        finally:
            queue.task_done()
```

Các hàm `monotonic`, `wait_for_job_result`, `run_in_dedicated_executor` và `job` là abstraction giả định. Cần đảm bảo exception không bị nuốt thành login success, job result không chứa plaintext trong log và worker có shutdown/drain policy.

### Không block event loop

Nếu gọi KDF đồng bộ trực tiếp trong async request handler, event loop có thể bị block trong lúc tính toán. Điều này làm cả health check, cancellation, network I/O và request nhẹ bị chậm. Chuyển KDF sang **thread/process executor được giới hạn** hoặc dịch vụ riêng, và giới hạn cả số công việc gửi vào executor.

## 9. Thread pool, process pool và KDF service

| Mô hình | Ưu điểm | Rủi ro/điểm cần đo |
| --- | --- | --- |
| Thread pool cố định | Ít overhead khởi tạo, tích hợp thư viện native thuận tiện | Thread stack, GIL/runtime semantics, native thread nội bộ, memory sharing |
| Process pool cố định | Cô lập process, có thể giới hạn tài nguyên theo process | IPC, copy dữ liệu, worker restart, tổng RAM mỗi process |
| Dedicated KDF worker deployment | Scale và đặt cgroup riêng, tách tải khỏi API | Network hop, bảo vệ request, queue và service-to-service auth |
| KDF managed service | Tách quản trị capacity/policy | Phụ thuộc vendor, latency, dữ liệu nhạy cảm đi qua boundary khác |

Không có một mô hình tốt nhất cho mọi ngôn ngữ. Cần xem **thư viện KDF có native code hay không, thread safety, cancellation semantics, memory allocation và cách runtime quản lý worker**.

### Cẩn thận nested parallelism

Một app có 8 worker process, mỗi process cho 4 KDF đồng thời, mỗi Argon2id có `p=2`. Có thể có nhiều luồng runnable và vùng memory hơn cách nhìn “8 process” ban đầu. Cần benchmark trên container có cgroup CPU/RAM limit tương tự production.

### Tách KDF khỏi các worker khác

Không dùng chung một thread pool không giới hạn cho:

- KDF memory-hard;
- Gửi email reset;
- HTTP outbound;
- Thumbnail/image processing;
- Database query;
- Telemetry export.

Nếu KDF chiếm hết pool chung, những việc nhẹ như health check hoặc phát thông báo có thể bị starvation. Dùng pool riêng hoặc quota riêng và đặt priority hợp lý.

## 10. Backpressure và phản hồi khi quá tải

Khi không còn KDF slot hoặc queue đã đầy, service cần phản hồi rõ để client biết không nên retry liên tục.

| Tình huống | Phản hồi có thể dùng | Ý nghĩa |
| --- | --- | --- |
| Rate limit theo account/IP bị vượt | HTTP 429 | Hạn mức request vượt policy |
| KDF pool/queue đầy tạm thời | HTTP 503 + `Retry-After` phù hợp | Service đang quá tải |
| Credential record sai/không hỗ trợ | Phản hồi xác thực chung hoặc recovery path | Không tiết lộ thuật toán/account state |
| KDF internal error/OOM guard | Lỗi dịch vụ phù hợp, không cấp session | Lỗi kỹ thuật, fail closed |
| Request deadline hết trước khi được nhận | 503/429 theo API contract | Không chạy job đã hết hữu ích |

**Không trả lỗi quá chi tiết** như “account này có Argon2id m=262144 nên server hết RAM” hoặc “username không tồn tại”. Thông tin nội bộ có thể ghi reason class; phản hồi bên ngoài cần hạn chế account enumeration.

### Retry phải có giới hạn

- Dùng `Retry-After` nếu phù hợp;
- Client dùng exponential backoff và jitter;
- Không retry password sai;
- Không tự gửi nhiều request song song cho cùng một lần login;
- Idempotency key chỉ dùng cho tác vụ có semantics idempotent; không biến login/refresh token thành request có thể replay tùy tiện.

Một client retry nhanh hơn tốc độ server xử lý sẽ làm hàng đợi tăng và kéo dài outage. **Backpressure cần truyền từ KDF pool ra gateway/client**, không chỉ nằm trong worker.

## 11. Fairness: một tenant không được chiếm hết KDF slots

Nếu mọi tenant dùng chung queue FIFO, một khách hàng có lượng request lớn có thể chiếm gần hết slot/queue. Đối với dịch vụ multi-tenant, cần cân nhắc quota và fairness.

### Các chiều phân bổ

- Theo tenant/customer;
- Theo account identifier;
- Theo source IP/network hoặc risk bucket;
- Theo loại tác vụ: login, reset, signup, admin action, rehash;
- Theo mức ưu tiên/SLO.

Không nên dùng một khóa đơn giản duy nhất. Rate limit theo IP có thể bị NAT/shared network ảnh hưởng; theo username có thể bị attacker làm cạn quota của nạn nhân; theo tenant cần bảo đảm không ảnh hưởng tenant khác.

### Queue theo lớp ưu tiên

Một thiết kế có thể tách:

| Class | Ví dụ | Policy |
| --- | --- | --- |
| Interactive authentication | Login, password step trước MFA | Latency SLO rõ, quota công bằng |
| Credential recovery | Hoàn tất password reset sau xác minh | Được bảo vệ để tránh starvation, vẫn rate limit |
| New credential creation | Signup/change password | Có thể dùng pool/quota phù hợp |
| Opportunistic rehash | Nâng hash sau login thành công | Có thể bỏ qua hoặc trì hoãn khi quá tải |
| Bulk migration | Công việc nội bộ có kiểm soát | Chạy nền, quota thấp, giới hạn batch |

**Không cho bulk rehash cạnh tranh ngang bằng với login tương tác** trong giờ cao điểm. Rehash là cải tiến lưu trữ; nếu không đủ slot, có thể giữ hash cũ hợp lệ và nâng vào lần login sau, theo policy.

### Công bằng không được làm yếu xác thực

Nếu một tenant dùng record cost cao hơn, không tự chuyển nó sang cost thấp chỉ để đạt quota giống tenant khác. Fairness điều tiết **lượt chạy và tài nguyên**, không thay đổi mức bảo vệ mật khẩu.

## 12. Timeout và cancellation: request hết hạn không có nghĩa KDF đã dừng

Một lỗi dễ gặp là dùng timeout HTTP rồi nghĩ phép KDF cũng đã bị dừng. Trong nhiều thư viện native, khi KDF đã bắt đầu, hủy coroutine hoặc ngắt kết nối client **không chắc dừng được phép tính đang chạy**.

Ví dụ:

```text
Client gửi login
  -> KDF worker bắt đầu Argon2id
  -> Client timeout sau 2 giây và đóng kết nối
  -> Server hủy HTTP task
  -> Native KDF vẫn chạy tới khi hoàn tất
```

Nếu mỗi client timeout rồi retry, server có thể tiếp tục chạy phép KDF của request cũ và thêm phép mới. Đây là **work amplification**.

### Ba loại thời gian cần phân biệt

| Deadline | Ý nghĩa | Khi hết hạn |
| --- | --- | --- |
| Admission wait timeout | Thời gian chờ slot/queue | Không nhận KDF job mới |
| Request deadline | Thời gian toàn request được phép tồn tại | Không cấp session nếu request không còn hợp lệ |
| KDF execution duration | Thời gian phép KDF thực tế chạy | Có thể không ngắt được native computation giữa chừng |

### Cách xử lý

- Trước khi đưa vào queue, kiểm tra deadline còn đủ thời gian;
- Nếu job chưa bắt đầu và client hủy, đánh dấu canceled và loại khỏi queue;
- Nếu KDF đã bắt đầu, giữ slot tới khi phép tính thực sự kết thúc hoặc process được dừng theo cơ chế an toàn;
- Khi KDF hoàn tất nhưng request đã hủy, bỏ kết quả và không tạo session;
- Không giải phóng semaphore ngay khi HTTP coroutine bị cancel nếu native KDF vẫn chạy, vì sẽ làm số KDF thực tế vượt giới hạn;
- Đặt timeout dựa trên benchmark p95/p99 và queue budget, không chọn tùy tiện quá ngắn.

**Không gửi password candidate vào job queue bền vững hoặc log.** Queue trong bộ nhớ nên giữ dữ liệu tối thiểu, có TTL/deadline và không serialize plaintext ra disk. Nếu dùng dedicated service, kênh truyền cần TLS/mTLS và payload không được lưu lại ngoài thời gian xử lý cần thiết.

## 13. Autoscaling: tăng replica làm tăng tổng số KDF slot

Một pod có 4 KDF slots không có nghĩa toàn hệ thống chỉ có 4. Nếu autoscaler tạo 10 pod, tổng số phép KDF có thể chạy đồng thời gần 40 (chưa kể các pool nội bộ).

\[
C_{\text{cluster}} \approx
N_{\text{replica}} \times C_{\text{per replica}}
\]

Ví dụ:

| Số pod | KDF slots/pod | Tổng slot gần đúng |
| ---: | ---: | ---: |
| 2 | 4 | 8 |
| 5 | 4 | 20 |
| 10 | 4 | 40 |
| 20 | 4 | 80 |

Autoscaling có thể giúp xử lý login burst hợp lệ, nhưng nếu traffic là bot, hệ thống có thể **tự tăng chi phí hạ tầng để phục vụ thêm KDF request xấu**. Mỗi pod vẫn cần giới hạn local; toàn cluster cần quota/rate control phù hợp.

### Local bound và global bound

| Cơ chế | Bảo vệ điều gì? | Hạn chế |
| --- | --- | --- |
| KDF slots per pod | Không để một pod vượt RAM/CPU local | Tổng concurrency tăng theo replica count |
| Rate limit phân tán | Hạn chế lượt thử theo account/IP/tenant trên toàn dịch vụ | Không trực tiếp đo RAM từng KDF |
| Global admission quota | Giới hạn tổng công việc được nhận | Cần service/quota store đáng tin cậy, xử lý partition |
| Autoscaling max replicas | Giới hạn tổng capacity/chi phí | Không ngăn một pod bị flood hoặc queue local đầy |
| Gateway concurrency limit | Chặn request trước auth service | Phải áp dụng trên mọi entry point |

### Không nên dựa vào distributed semaphore duy nhất

Một global semaphore dựa trên Redis/lease có thể gặp vấn đề:

- Node mất kết nối nhưng KDF vẫn chạy, lease hết hạn và slot được cấp lại;
- Consumer crash không giải phóng slot;
- TTL/clock/renewal sai gây over-admission hoặc slot bị kẹt;
- Redis failover làm trạng thái slot không rõ;
- Một lease đại diện cho nhiều phép KDF nếu app không giữ đúng vòng đời.

Nếu dùng global admission, nó cần token/lease có semantics rõ và local hard cap vẫn phải tồn tại. **Local memory/CPU safety không được phụ thuộc hoàn toàn vào một distributed lock**.

### Autoscaling theo queue cần có giới hạn

Queue depth tăng có thể là tín hiệu scale out, nhưng nên kết hợp:

- Request rate đã qua rate limit;
- KDF service time và CPU/RAM;
- Tỷ lệ queue timeout/rejection;
- Số replica tối đa và ngân sách cloud;
- Dấu hiệu traffic bất thường;
- Khả năng scale database/session store/KMS theo cùng tải.

Không scale vô hạn chỉ vì queue tăng. Khi đạt max replicas, backpressure phải hoạt động.

## 14. Rate limiting khác với worker limiting

Hai lớp bổ trợ nhau nhưng không thay thế nhau.

| Rate limiting | Worker limiting |
| --- | --- |
| Giới hạn số request trong khoảng thời gian | Giới hạn số KDF đang chạy tại một thời điểm |
| Bảo vệ theo IP, account, tenant, device/risk | Bảo vệ CPU/RAM và latency của service |
| Giảm brute force/password spraying online | Ngăn request được chấp nhận tiêu thụ quá nhiều tài nguyên cùng lúc |
| Thường đặt ở gateway/auth layer | Đặt ngay trước KDF executor/worker |
| Có thể dùng token bucket/sliding window | Dùng bounded queue/semaphore/worker pool |

Một attacker có thể phân tán request qua nhiều IP để né limiter per-IP nhưng vẫn làm đầy KDF pool. Ngược lại, một số lượng request hợp lệ dồn cùng lúc có thể làm đầy worker pool dù không vượt rate limit theo phút.

### Thứ tự nên áp dụng

1. Gateway: request size, connection limits, global abuse controls;
2. Auth service: rate limit theo account/IP/tenant và risk signal;
3. Credential layer: validate record/cost;
4. KDF admission: bounded slots/queue;
5. KDF execution;
6. Session/MFA policy.

**Không chỉ rate limit sau khi KDF hoàn tất.** Khi đó tài nguyên đắt đã bị tiêu thụ.

### Unknown account và dummy KDF

Một số hệ thống chạy dummy KDF khi username không tồn tại để giảm timing difference. Dummy KDF cũng tiêu tốn worker slot và CPU/RAM. Vì vậy:

- Dummy verifier phải dùng pool/admission/rate limit như verifier thật;
- Không chạy nhiều dummy KDF hoặc thử mọi scheme;
- Chọn cost phù hợp và đo tác động dưới traffic không tồn tại account;
- Không để attacker gửi identifier ngẫu nhiên làm server thực hiện KDF vô hạn;
- Phản hồi bên ngoài nên hạn chế account enumeration, nhưng không đánh đổi worker budget.

## 15. Record cost phải được kiểm tra trước khi cấp worker

KDF parameters thường nằm trong encoded hash hoặc metadata record. Verifier cần kiểm tra **trước khi đưa job vào pool**.

| KDF | Kiểm tra trước KDF |
| --- | --- |
| Argon2id | PHC scheme/version, `m/t/p`, độ dài salt/tag, record length, giới hạn RAM và thời gian |
| bcrypt | Prefix/variant hợp lệ, cost trong dải, encoded hash length, input byte behavior (72-byte legacy) |
| scrypt | `N/r/p/dkLen` đúng kiểu và trong allowlist, salt/tag size, ước lượng memory, maxmem |
| PBKDF2 | PRF allowlist, iterations min/max, dkLen, salt/tag size và encoding |

**Không chấp nhận cost từ request client.** Client chỉ gửi password candidate; scheme/cost/profile phải đến từ password record do server quản lý và được validate. Record trong database vẫn cần guard vì import lỗi, corruption hoặc attacker có quyền sửa DB có thể thay metadata.

### Không để parser tự cấp phát trước khi guard

Một số thư viện parse PHC/encoded string trong hàm verify và có thể cấp phát tài nguyên dựa trên metadata. Nếu cần chặn cost vượt trần trước KDF, hãy dùng parser/adapter có kiểm soát hoặc API cho phép inspect metadata trước. Kiểm tra version thư viện và semantics thực tế; đừng giả định mọi verifier đều validate cost theo policy của ứng dụng.

### Phân biệt mismatch và technical error

- **Mismatch:** password candidate không khớp record hợp lệ; áp dụng failed-attempt/risk policy.
- **Invalid record:** schema/prefix/cost/salt/tag không hợp lệ; fail closed, audit reason class.
- **Resource limit:** record vượt trần KDF được phê duyệt; không chạy và không fallback sang thuật toán nhanh.
- **Infrastructure error:** worker pool, KMS hoặc thư viện gặp lỗi; không cấp session, xử lý availability riêng.

Không bắt exception chung rồi coi như password sai và thử KDF khác. Một lỗi kỹ thuật không phải tín hiệu để chạy thêm thuật toán.

## 16. Rehash và batch migration phải có ngân sách riêng

Sau khi xác minh password đúng, hệ thống có thể nâng record legacy sang current policy. Nhưng rehash tạo thêm một phép KDF:

```text
Login request:
  verify old hash (1 KDF)
  if match and needs upgrade:
      create current hash (1 KDF)
  => có thể tốn 2 KDF trong một login
```

Nếu mọi login thành công đều rehash ngay, một đợt traffic lớn có thể gần gấp đôi số phép KDF. Cần tính cả **verify + create** vào worker budget.

### Cách phân bổ

- Dùng cùng admission budget nhưng có quota theo loại KDF operation;
- Ưu tiên verify tương tác để không chặn đăng nhập;
- Rehash opportunistic có thể bỏ qua khi pool bận và thực hiện ở lần login sau;
- Batch migration chỉ chạy với tốc độ thấp, có pause/resume và giới hạn số tác vụ;
- Không lưu password plaintext để chạy batch rehash về sau;
- Không hash encoded hash cũ thay cho password candidate.

### Ví dụ quyết định

| Tình huống | Hành động |
| --- | --- |
| Pool còn nhiều slot, password vừa verify đúng, record legacy hợp lệ | Có thể rehash ngay |
| Pool gần đầy, login đang ở ngưỡng SLO | Hoãn rehash, vẫn tiếp tục MFA/session theo policy |
| Record bcrypt legacy có ngữ nghĩa 72-byte mơ hồ | Không rehash mù; có thể yêu cầu password mới |
| Record cost vượt guard | Fail closed/recovery, không chạy KDF vượt trần |
| Bulk migration ngoài giờ | Chạy pool nền riêng, quota thấp, có stop switch |

### CAS vẫn cần khi worker rehash

Rehash có thể đua với password reset/change. Sau khi tạo hash mới, cập nhật bằng compare-and-swap theo record version/hash cũ. Nếu CAS conflict, bỏ output mới; không ghi đè password reset và không retry vô hạn.

## 17. Cấu hình worker và khởi động an toàn

Worker limits nên được quản lý như cấu hình bảo mật/vận hành có version, không phải con số tùy tiện ở từng pod.

Ví dụ YAML khái niệm:

```yaml
password_kdf:
  policy_id: argon2id-v4
  current_creation:
    algorithm: argon2id
    memory_cost_kib: 65536
    time_cost: 3
    parallelism: 1

  execution:
    max_inflight_per_instance: 4
    max_waiting_per_instance: 12
    admission_wait_ms: 150
    request_deadline_ms: 2500
    worker_shutdown_grace_ms: 5000

  limits:
    max_password_bytes: 1024
    max_encoded_record_bytes: 4096
    reject_cost_outside_allowlist: true
    allow_fallback_to_fast_hash: false

  background:
    rehash_enabled: true
    rehash_max_inflight: 1
```

**Các con số chỉ minh họa**, không phải khuyến nghị production chung. Cần benchmark trên CPU/RAM limit thực tế và đánh giá các record legacy. Không nên áp dụng cùng `max_inflight` cho mọi capacity class nếu phần cứng khác nhau; nhưng mọi class phải đáp ứng cùng policy bảo mật về scheme/cost được phép tạo.

### Startup validation

Khi service khởi động, kiểm tra:

1. Worker count, queue size và timeout là số nguyên dương trong dải được duyệt;
2. Tổng RAM ước lượng cho KDF slots còn headroom;
3. CPU limit đủ cho parallelism đã chọn;
4. Executor/worker pool được tạo hữu hạn, không tạo theo từng request;
5. Tất cả verifier profile đang được hỗ trợ và guard cost đã cấu hình;
6. Background rehash có quota riêng;
7. Readiness chỉ bật khi pool, dependency và policy snapshot hợp lệ.

Nếu config thiếu hoặc vượt giới hạn, fail startup/readiness theo policy thay vì âm thầm đặt worker count rất lớn hoặc bỏ giới hạn.

## 18. Graceful shutdown và deploy nhiều replica

Khi pod bị terminate trong rolling deployment, KDF job đang chạy có thể chưa hoàn tất. Cần shutdown có kiểm soát:

1. Ngừng nhận job mới;
2. Đánh dấu readiness false để load balancer không gửi thêm request;
3. Loại job đã hết deadline/chưa bắt đầu theo policy;
4. Drain worker đang chạy trong khoảng grace period;
5. Không cấp session cho request đã canceled hoặc không còn hợp lệ;
6. Nếu process buộc phải dừng, xử lý job chưa hoàn tất như failure, client retry có backoff;
7. Không ghi password candidate/job payload vào disk để phục hồi queue.

### Đừng để rolling deploy nhân đôi worker vượt ngân sách

Trong lúc deploy, Kubernetes có thể chạy pod mới trước khi pod cũ kết thúc. Nếu cả hai đều có KDF slots đầy đủ, tổng concurrency tạm thời có thể vượt dự kiến. Tính đến:

- `maxSurge` và `maxUnavailable`;
- số replica tối đa khi autoscale;
- pod terminating nhưng vẫn drain KDF;
- CPU/RAM quota của node;
- shared database, Redis và KMS capacity.

Nếu cluster có ngân sách KDF tổng, cần tính **peak deployment capacity**, không chỉ desired replica count.

### Policy rollout không được hạ cost

Worker count có thể thay đổi theo capacity; password creation cost phải theo current policy đã phê duyệt. Khi deploy node cũ và mới cùng tồn tại, node cũ không được rehash record mới xuống cost thấp hơn. Dùng transition allowlist, policy version và CAS.

## 19. Benchmark và chọn số worker thực tế

Không chọn worker count chỉ từ laptop developer. KDF performance phụ thuộc CPU model, RAM bandwidth, cgroup, container runtime, thư viện native, parallelism và các workload khác.

### Benchmark tối thiểu

Đo từng scheme/profile được hỗ trợ:

- Thời gian verify đúng và sai;
- Thời gian hash mới;
- CPU time và utilization;
- RSS/peak memory của process/container;
- Throughput khi 1, 2, 4, 8… phép KDF đồng thời;
- p50/p95/p99 latency;
- Queue wait và timeout/rejection;
- OOM, throttling và context switching;
- Tác động lên endpoint nhẹ, health check, DB pool và MFA.

### Ví dụ bảng kết quả minh họa

| KDF / concurrency | p50 verify | p95 verify | Peak RAM | CPU utilization |
| --- | ---: | ---: | ---: | ---: |
| Argon2id, 1 | 180 ms | 210 ms | 90 MiB | 25% |
| Argon2id, 2 | 190 ms | 250 ms | 165 MiB | 48% |
| Argon2id, 4 | 230 ms | 410 ms | 315 MiB | 88% |
| Argon2id, 8 | 470 ms | 900 ms | 610 MiB | 100% |

Các con số trên **hoàn toàn giả định để minh họa xu hướng**, không đại diện phần cứng hay khuyến nghị cost. Khi concurrency tăng, throughput có thể tăng tới điểm bão hòa rồi latency p95/p99 xấu đi nhanh. Chọn điểm có headroom, không chọn điểm peak throughput nếu nó làm service không còn khả năng chịu burst.

### Test dưới tải hỗn hợp

Đừng chỉ benchmark KDF trong process trống. Chạy cùng lúc:

- HTTP request parsing và TLS;
- DB lookup/session writes;
- Rate limiter;
- MFA challenge;
- Logging/metrics;
- Signup/reset/rehash;
- Health check và background task.

Đảm bảo KDF không làm cạn worker pool chung và không ảnh hưởng khả năng quản trị/health của service.

## 20. Metrics và cảnh báo worker pool

Các metric cần phân biệt **tác vụ đang chạy, đang chờ, bị từ chối và đã hoàn tất**.

| Metric minh họa | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `kdf_inflight{scheme,operation}` | Số phép KDF đang chạy | Gần trần liên tục |
| `kdf_queue_depth{class}` | Số job chờ | Tăng liên tục/đạt max |
| `kdf_queue_wait_seconds` | Thời gian chờ admission | p95/p99 vượt budget |
| `kdf_duration_seconds{scheme,operation}` | Thời gian KDF | Tăng đột biến theo release/cost |
| `kdf_rejected_total{reason}` | Request bị từ chối trước KDF | Spike có thể là flood hoặc capacity thiếu |
| `kdf_timeout_total{stage}` | Timeout ở admission/request/execution | Phân biệt stage |
| `kdf_worker_restart_total` | Worker/process restart | Crash/OOM/native error |
| `kdf_memory_bytes{instance}` | RSS/peak memory | Tiến gần container limit |
| `kdf_cpu_throttled_seconds` | CPU throttling | Latency tăng do quota |
| `kdf_rehash_skipped_total{reason}` | Rehash bị hoãn | Backlog migration tăng |
| `kdf_policy_reject_total{scheme,reason}` | Record cost/format không được phép | Import/corruption/attack |

### Không gắn dữ liệu nhạy cảm vào metric label

Không dùng password, username, email, session ID, raw hash, salt, pepper hoặc token làm label. Cardinality tăng và dữ liệu nhạy cảm có thể tồn tại lâu trong monitoring. Dùng scheme, operation, release, region, capacity class và reason class.

### Alert nên dẫn đến hành động

- Queue full/rejection tăng: kiểm tra traffic, rate limiter, capacity và autoscaling max;
- RSS gần limit: giảm KDF concurrency có kiểm soát, kiểm tra memory estimate/record cost;
- CPU throttling tăng: xem cgroup limit, parallelism và contention;
- KDF latency tăng sau release: so thư viện, cost policy, node class;
- Background rehash cạnh tranh login: giảm hoặc pause batch;
- Worker restart/OOM: giữ fail closed, kiểm tra crash/allocator;
- Một scheme có duration bất thường: kiểm tra cost metadata và phân bố record.

## 21. Tình huống thực hành: login burst làm pod OOM

**Bối cảnh giả định:** auth service chạy trong pod memory limit 1 GiB, Argon2id dùng memory cost 64 MiB. Đội phát triển đặt thread pool 32 worker vì máy có nhiều CPU; queue mặc định không giới hạn. Mỗi request login tạo một task và đợi semaphore nhưng task vẫn giữ request context. Gateway timeout sau 2 giây, client retry tự động.

Khi bot gửi login burst:

1. 32 phép Argon2id bắt đầu và chiếm phần lớn RAM;
2. Hàng trăm task khác chờ semaphore, giữ memory/connection;
3. Gateway timeout và client retry, tạo thêm request;
4. Pod OOM kill, Kubernetes restart;
5. Các pod còn lại nhận thêm traffic, cũng quá tải;
6. Autoscaler tăng replica, chi phí tăng nhưng database/Redis/KMS cũng chịu tải;
7. Một số health check bị starvation, cluster khó phục hồi.

### Phân tích

| Dấu hiệu | Nguyên nhân |
| --- | --- |
| OOM dù mỗi KDF chỉ dùng 64 MiB | 32 phép cùng chạy cộng overhead và app baseline |
| Task chờ quá nhiều | Semaphore không đi kèm bounded queue |
| KDF tiếp tục sau client timeout | Native computation không bị hủy cùng HTTP task |
| Retry làm tải tăng | Không có backoff/jitter và response overload rõ |
| Autoscaling làm tổng slot tăng | Không có global admission/replica ceiling |
| Health check bị chậm | Dùng chung executor/pool hoặc CPU/RAM bị chiếm |

### Kế hoạch khắc phục

**Bước 1 — Đặt local hard cap:** tính ngân sách RAM/CPU, giảm KDF slots/pod theo benchmark; giữ headroom cho runtime và traffic khác.

**Bước 2 — Bounded queue:** dùng worker cố định, queue có maxsize, deadline; reject sớm khi đầy thay vì tạo task vô hạn.

**Bước 3 — Admission trước KDF:** request size, rate limit, record cost guard và deadline được kiểm tra trước khi chiếm slot.

**Bước 4 — Backpressure:** trả 429/503 phù hợp, `Retry-After`, client exponential backoff/jitter; không retry login sai hoặc gửi song song.

**Bước 5 — Tách workload:** rehash/batch migration có quota nền riêng, có thể pause khi interactive login tăng.

**Bước 6 — Giới hạn autoscaling:** đặt max replicas/global budget, theo dõi tổng slot và dependency capacity.

**Bước 7 — Kiểm thử cancellation/shutdown:** xác nhận slot chỉ được giải phóng khi KDF thực sự kết thúc; request canceled không tạo session.

### Câu hỏi thảo luận

1. Vì sao 32 thread không đồng nghĩa pod có đủ RAM cho 32 Argon2id?
2. Queue không giới hạn gây tác động gì ngay cả khi semaphore đã giới hạn KDF đang chạy?
3. Vì sao client timeout không chứng minh native KDF đã dừng?
4. Autoscaling từ 2 lên 10 pod làm tổng số KDF slots thay đổi thế nào?
5. Rehash nên được ưu tiên ngang login tương tác không? Vì sao?
6. Những metric nào giúp phân biệt memory exhaustion, CPU saturation và queue overload?

## 22. Checklist và câu hỏi tự kiểm tra

### Checklist giới hạn worker

- [ ] Mọi đường gọi Argon2id/bcrypt/scrypt/PBKDF2 đều đi qua **bounded KDF admission**?
- [ ] Số KDF inflight có giới hạn theo **RAM, CPU, parallelism và SLO**?
- [ ] Có tính peak memory cho Argon2id/scrypt cùng runtime/allocator/HTTP/DB overhead?
- [ ] Argon2id `p` được tính riêng với số KDF worker ứng dụng?
- [ ] Thread/process/executor là pool hữu hạn, không tạo theo từng request?
- [ ] Async handler không chạy KDF đồng bộ trực tiếp trên event loop?
- [ ] Queue có `maxsize`, deadline và admission timeout?
- [ ] Request đã hết hạn/canceled trước khi chạy được loại khỏi queue?
- [ ] Nếu native KDF không thể hủy, slot vẫn được giữ tới khi phép tính thực sự kết thúc?
- [ ] Rate limit theo IP/account/tenant chạy trước KDF và worker limit vẫn bảo vệ tài nguyên?
- [ ] Record scheme/cost/size được validate trước khi gọi verifier?
- [ ] Unknown/invalid scheme hoặc cost vượt trần fail closed, không fallback sang hash nhanh?
- [ ] Queue/worker fairness ngăn một tenant hoặc batch rehash chiếm toàn bộ capacity?
- [ ] Rehash verify + create được tính thành hai phép KDF và có quota riêng?
- [ ] Background migration có thể pause/throttle và không lưu plaintext để batch rehash?
- [ ] Local slots, global quota, autoscaling max replicas và peak rollout capacity đã được tính?
- [ ] Client nhận 429/503 phù hợp và dùng retry backoff/jitter có giới hạn?
- [ ] Worker shutdown drain có kiểm soát, không cấp session cho job canceled?
- [ ] Benchmark có p50/p95/p99, CPU/RAM, concurrency, queue wait, OOM/throttling?
- [ ] Metrics không chứa password, username, raw hash, salt, pepper hoặc token?
- [ ] Có test load hỗn hợp, flood, queue full, KMS/Redis/DB outage, cancellation và rolling deploy?

### Câu hỏi tự kiểm tra

1. Vì sao password KDF cần worker limit ngay cả khi rate limiting đã được bật?
2. Argon2id và scrypt tạo áp lực RAM như thế nào khi concurrency tăng?
3. Tham số Argon2id `p` khác số worker ứng dụng ở điểm nào?
4. Công thức ước lượng số KDF worker theo RAM cần chừa những phần nào?
5. Vì sao queue vô hạn vẫn gây sự cố dù số KDF inflight đã giới hạn?
6. Khi arrival rate lớn hơn service rate, queue thay đổi ra sao?
7. Admission control nên chạy trước hay sau KDF? Vì sao?
8. Vì sao không nên tạo task vô hạn rồi để tất cả chờ semaphore?
9. Thread pool và process pool có đánh đổi gì về memory/IPC/cô lập?
10. Khi client timeout, tại sao KDF native có thể vẫn tiếp tục chạy?
11. Nếu giải phóng slot khi coroutine bị cancel nhưng native KDF chưa dừng, giới hạn worker còn đúng không?
12. Autoscaling tăng replica count làm tổng KDF concurrency thay đổi thế nào?
13. Worker limit per-pod và rate limit toàn cluster bảo vệ những mục tiêu khác nhau nào?
14. Vì sao một tenant có thể làm tenant khác starvation trong queue FIFO?
15. Có nên cho bulk rehash chạy cùng ưu tiên với login tương tác?
16. Vì sao rehash sau login có thể cần hai phép KDF?
17. Cost metadata của Argon2id/scrypt/PBKDF2 cần validate ở bước nào?
18. Tại sao không được giảm cost password hash khi pod quá tải?
19. Những metric nào báo hiệu queue overload thay vì CPU saturation?
20. Khi queue đầy, vì sao 503/429 có backpressure tốt hơn nhận vô hạn request?

**Ghi nhớ:** worker limit là một phần của bảo vệ password hashing. **Argon2id/scrypt** cần ngân sách RAM và CPU; **bcrypt/PBKDF2** vẫn có thể bão hòa CPU khi nhiều phép chạy đồng thời. Dùng worker/executor hữu hạn, queue hữu hạn, admission control trước KDF, deadline và backpressure; tính cả verify, rehash, signup/reset, batch job và mọi replica/autoscale. Khi quá tải, từ chối có kiểm soát hoặc trì hoãn rehash — **không hạ cost hoặc fallback sang hash nhanh**. Benchmark trên môi trường thật, theo dõi p95/p99/RAM/CPU/queue và kiểm thử cancellation, shutdown, fairness, flood và multi-region để giữ dịch vụ xác thực an toàn và sẵn sàng.
