# Queue và concurrency

Một dịch vụ đăng nhập dùng Argon2id với `memory_cost=65536 KiB` (64 MiB). Khi lưu lượng bình thường, một instance xử lý 8 lần xác minh mật khẩu đồng thời. Đến giờ cao điểm, autoscaler tăng lên 12 instance; mỗi instance vẫn cho phép 8 phép KDF chạy cùng lúc. Chỉ riêng vùng nhớ thuật toán ước tính đã có thể lên tới **12 × 8 × 64 MiB = 6 GiB**, chưa tính heap, database connection, web workers, cache, thread stack và hệ điều hành. Một đợt credential stuffing có thể làm RAM cạn, worker bị OOM và người dùng hợp lệ không thể đăng nhập.

Password hashing được thiết kế để tốn tài nguyên có chủ đích. Vì vậy, khi hệ thống mở rộng, câu hỏi không chỉ là “có bao nhiêu request mỗi giây?” mà còn là **bao nhiêu phép KDF đang chạy, bao nhiêu phép đang chờ, mỗi phép tiêu tốn bao nhiêu RAM/CPU, request bị hủy có còn chạy hay không, và nhiều node chia sẻ ngân sách ra sao**.

**Queue và concurrency** là cách điều tiết công việc xác minh/tạo password verifier để dịch vụ giữ được giới hạn tài nguyên trong tải bình thường và khi bị tấn công. Với module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, bài này nối các kiến thức về Argon2id, bcrypt, scrypt, PBKDF2, salt, work factor và login flow với **admission control, bounded worker pool, queue có giới hạn, backpressure, fairness, autoscaling và quan sát vận hành**.

Bài **“Queue và concurrency”** thuộc chương **Khả năng mở rộng**. Trọng tâm là cách tính capacity từ RAM/CPU của KDF, tổ chức worker pool và queue có giới hạn, điều phối nhiều node, xử lý cancellation và đảm bảo job chờ không cấp quyền bằng credential đã cũ.

Mục tiêu là xây dựng luồng xác thực có thể chịu tải mà vẫn giữ nguyên chất lượng password hashing. **Không được tăng concurrency vô hạn chỉ để giảm latency, cũng không được giảm work factor một cách tùy tiện để chữa quá tải.**

## 1. Vì sao password KDF cần queue riêng?

Một request login thường thực hiện nhiều công việc khác nhau:

```text
HTTP request
  -> parse/validate body
  -> rate limit / abuse checks
  -> resolve account + read credential metadata
  -> validate verifier format and cost
  -> password KDF verify
  -> account state / MFA / forced-change checks
  -> issue session or reject
```

Trong đó, bước KDF được thiết kế để tiêu tốn CPU và/hoặc RAM. Nếu xử lý trực tiếp trên mọi web worker không giới hạn, một burst request có thể làm:

- **Memory exhaustion:** nhiều Argon2id/scrypt cùng cấp phát vùng nhớ lớn.
- **CPU saturation:** bcrypt/PBKDF2 và các phép KDF khác chiếm CPU khiến request khác chậm.
- **Thread starvation:** worker thread bị giữ lâu bởi KDF, làm DB/network callback chờ.
- **Queue growth:** request tiếp tục đến nhanh hơn tốc độ xử lý, làm backlog và thời gian chờ tăng không giới hạn.
- **Cascading failure:** timeout làm client retry, tạo thêm request/KDF, khiến tải tăng theo vòng lặp.
- **Unequal service:** một tenant, IP hoặc nhóm account chiếm hết slot của những người khác.
- **Autoscaling oscillation:** tăng pod làm tổng KDF concurrency tăng vượt RAM/CPU hoặc DB capacity.

**Queue KDF không thay thế rate limiting.** Rate limit quyết định request nào được phép thử; KDF admission quyết định request đã qua kiểm soát nào được chiếm một slot tính toán. Cần cả hai.

## 2. Phân biệt concurrency, queue depth, throughput và latency

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Concurrency / in-flight KDF** | Số phép KDF đang chạy | 8 phép Argon2id đồng thời |
| **Queue depth** | Số phép đã được nhận nhưng chưa bắt đầu | 4 request chờ slot |
| **Worker count** | Số worker thực thi KDF song song | Thread pool có 8 worker |
| **Throughput** | Số phép hoàn thành trong một đơn vị thời gian | 30 verify/giây |
| **Service time** | Thời gian bản thân KDF thực thi | 120 ms |
| **Queue wait time** | Thời gian request chờ trước khi được chạy | 50 ms |
| **End-to-end latency** | Tổng thời gian từ nhận request tới phản hồi | 210 ms |
| **Admission rejection** | Request bị từ chối vì hết ngân sách | KDF pool đầy |

Một hệ thống có thể có concurrency ổn định nhưng latency tăng do queue wait. Ngược lại, queue depth bằng 0 không đồng nghĩa hệ thống an toàn: nếu concurrency quá cao, RAM có thể đã bị cấp phát vượt giới hạn trước khi queue hình thành.

**Không chỉ theo dõi CPU hoặc số request/giây.** Với password KDF, cần theo dõi đồng thời `kdf_inflight`, `kdf_queue_depth`, `kdf_wait_ms`, `kdf_duration_ms`, RAM peak và số request bị từ chối.

## 3. Chi phí KDF quyết định giới hạn concurrency

### Argon2id

Argon2id có ba tham số chính:

| Tham số | Ý nghĩa |
| --- | --- |
| `m` / `memory_cost` | Bộ nhớ yêu cầu, đơn vị KiB trong nhiều API |
| `t` / `time_cost` | Số pass/chi phí thời gian |
| `p` / `parallelism` | Số lane/parallelism của thuật toán |

Với `memory_cost = 65536 KiB`:

```text
1 phép verify: vùng nhớ thuật toán xấp xỉ 64 MiB
4 phép verify:                  256 MiB
8 phép verify:                  512 MiB
16 phép verify:                 1024 MiB = 1 GiB
32 phép verify:                 2048 MiB = 2 GiB
```

Đây là **ước lượng phần bộ nhớ KDF**, không phải RSS chính xác của process/container. `parallelism` không có nghĩa phải nhân `memory_cost` lên với `p`; Argon2 chia vùng nhớ theo lane. Tuy nhiên `p`, backend và cách triển khai ảnh hưởng CPU, scheduling và overhead. Phải benchmark thư viện thật trên hạ tầng mục tiêu.

### Scrypt

Scrypt thường có các tham số `N`, `r`, `p`. Một ước tính cơ bản cho phần bộ nhớ lõi là:

\[
\mathrm{memory}\ \approx 128 \times N \times r\ \text{bytes}
\]

Ví dụ `N=2^15`, `r=8` cho vùng nhớ lõi xấp xỉ 32 MiB. Đây không phải RSS thực tế và `p`/implementation có thể làm thay đổi CPU, bộ đệm và peak memory. **Không lấy con số scrypt này so trực tiếp với Argon2id `m` mà không benchmark.**

### Bcrypt và PBKDF2

- **Bcrypt** tăng chi phí chủ yếu theo cost/rounds; CPU time là yếu tố quan trọng cho capacity.
- **PBKDF2** tăng chi phí chủ yếu theo iteration count và PRF; CPU time là yếu tố quan trọng.
- Hai thuật toán này không có memory-hard parameter tương đương `memory_cost` của Argon2id.

### Tải xác minh và tải tạo hash

Một login thành công có thể chạy **verify hash cũ rồi tạo hash mới** nếu cần lazy rehash. Đăng ký, reset và đổi mật khẩu cũng tạo verifier mới. Vì thế KDF pool phải tính cả:

1. Password verify thành công.
2. Password verify thất bại.
3. Dummy verify cho account không tồn tại (nếu thiết kế có dùng).
4. Hash khi đăng ký/reset/đổi mật khẩu.
5. Lazy rehash sau verify đúng.
6. Migration/administrative credential workflow.

**Không chỉ tính số login thành công.** Request sai password cũng đã tiêu tốn một phép KDF; attacker không cần biết mật khẩu để làm cạn tài nguyên.

## 4. Tính ngân sách RAM trước khi đặt concurrency

Một công thức planning đơn giản:

\[
C_{\max} \leq
\left\lfloor
\frac{R_{\text{limit}}-R_{\text{baseline}}-R_{\text{reserve}}}
{R_{\text{KDF-per-job}}}
\right\rfloor
\]

Trong đó:

- `R_limit`: memory limit của container/VM.
- `R_baseline`: peak memory của app, runtime, DB pool, cache client, telemetry.
- `R_reserve`: headroom cho burst, GC, deploy, kernel và các workload khác.
- `R_KDF-per-job`: vùng nhớ peak đo được của một KDF trong cấu hình đang chạy.

Ví dụ minh họa:

```text
Container memory limit             2048 MiB
Application + runtime baseline      512 MiB
Operational reserve                 512 MiB
Measured KDF peak per invocation     80 MiB

Remaining KDF budget:
    2048 - 512 - 512 = 1024 MiB

RAM-derived concurrency ceiling:
    floor(1024 / 80) = 12
```

Con số 12 chỉ là **trần suy ra từ RAM** trong ví dụ. CPU, thread count, p99 latency, downstream capacity, số pod và burst pattern có thể buộc concurrency thực tế thấp hơn nhiều. Không lấy trần lý thuyết làm cấu hình production ngay lập tức.

### Headroom và peak đồng thời

Không tính theo average RSS. Một phép Argon2id có thể cấp phát gần toàn bộ vùng nhớ của nó trong một khoảng thời gian; nếu 8 phép bắt đầu gần như cùng lúc, peak memory gần tổng của chúng. Hãy đo:

- RSS/container memory khi không có KDF.
- Peak RSS khi 1, 2, 4, 8... phép chạy đồng thời.
- Memory pressure và OOM kill dưới load test.
- Tác động của rehash (verify + hash mới) và dummy verify.
- Độ trễ GC/runtime và memory allocator.
- Peak khi rolling deployment/autoscaling tạo nhiều process mới.

**Không đặt concurrency bằng `RAM_limit / memory_cost`** vì cách đó bỏ qua baseline, overhead và reserve.

## 5. CPU budget và thời gian phục vụ

Memory-hardness không có nghĩa CPU miễn phí. Argon2id và scrypt vẫn dùng CPU; bcrypt/PBKDF2 đặc biệt phụ thuộc work factor tính toán.

Đo theo cấu hình production dự kiến:

| Chỉ số | Mục tiêu |
| --- | --- |
| Verify duration p50/p95/p99 | Độ trễ KDF thực tế theo algorithm/cost |
| Hash duration p50/p95/p99 | Chi phí tạo verifier, nhất là reset/rehash |
| CPU utilization / throttling | Xác định container bị giới hạn CPU |
| KDF throughput | Số phép hoàn thành/giây |
| Run queue / worker occupancy | Worker có bị bão hòa hay không |
| Request latency | Tác động tới login và API khác |
| Memory peak | Không vượt giới hạn khi concurrency đạt trần |

Nếu một phép verify trung bình mất 100 ms CPU-equivalent trên một core, một core lý tưởng có thể xử lý khoảng 10 phép/giây. Nhưng con số thực còn phụ thuộc parallelism, scheduling, CPU quota, contention và memory bandwidth. **Không dùng phép chia đơn giản này thay benchmark.**

## 6. Queue có giới hạn: tại sao queue vô hạn nguy hiểm?

Một queue vô hạn có vẻ giúp không từ chối login khi tải tăng. Thực tế nó chuyển quá tải thành:

- Thời gian chờ tăng mãi.
- Request giữ password candidate và các object liên quan trong memory lâu hơn.
- Client timeout rồi retry, tạo backlog mới.
- Một số request cũ hết giá trị (password đã đổi, reset flow hết hạn) nhưng vẫn được xử lý.
- Memory của queue và executor tăng, ngoài vùng nhớ KDF.
- Một tenant/bot có thể chiếm vị trí trước người dùng hợp lệ.

**Queue phải có giới hạn độ sâu và thời gian chờ.** Khi đầy, dịch vụ phải backpressure hoặc từ chối nhanh với phản hồi phù hợp, thay vì nhận mọi request rồi để chúng timeout sau vài phút.

### Mô hình worker pool

```mermaid
flowchart TD
    A[HTTP login request] --> B[Validate input + rate limit]
    B --> C[Read verifier + preflight cost]
    C --> D{Admission slot available?}
    D -->|No| E[Reject / bounded backpressure]
    D -->|Yes| F[Bounded KDF queue]
    F --> G1[Worker 1]
    F --> G2[Worker 2]
    F --> G3[Worker N]
    G1 --> H[Verify result]
    G2 --> H
    G3 --> H
    H --> I[Recheck credential version / MFA / account state]
    I --> J[Issue session or reject]
```

Worker pool giới hạn số phép KDF chạy. Queue giới hạn số phép đã nhận nhưng chưa chạy. Cả hai cần được quản lý theo **tổng budget của process/pod**, không chỉ theo số HTTP workers.

### Queue policy cần quyết định

- **Max queue length:** tối đa bao nhiêu job chờ.
- **Max wait:** request chờ tối đa bao lâu trước khi bị từ chối.
- **Admission mode:** reject ngay, chờ slot trong thời gian ngắn, hoặc enqueue bounded.
- **Priority:** login, reset, registration, rehash và dummy verification có thứ tự ra sao.
- **Fairness:** một tenant/IP không chiếm toàn bộ slot.
- **Cancellation:** client disconnect có hủy KDF thật hay chỉ hủy việc chờ kết quả?
- **Expiry:** job còn hợp lệ khi đến lượt chạy không?
- **Failure mode:** pool/queue/limiter không khả dụng thì fail closed hay degraded theo policy.

## 7. Admission control trước KDF

Admission control quyết định có cho một request tiêu tốn KDF budget hay không. Nó cần diễn ra **trước khi gọi KDF**, và sau các bước kiểm tra rẻ nhưng cần thiết:

1. Giới hạn kích thước HTTP body và password bytes.
2. Validate định dạng identifier và resolve tenant/account theo quy tắc an toàn.
3. Áp dụng rate limit và abuse checks.
4. Đọc verifier từ nguồn tin cậy.
5. Preflight thuật toán, định dạng PHC, `m,t,p` hoặc cost legacy.
6. Kiểm tra KDF worker budget.
7. Chạy verify trong bounded pool.

**Không cấp phát theo tham số KDF tùy ý từ request.** Cost phải được đọc từ verifier hợp lệ đã lưu, kiểm tra allowlist/bounds trước khi gọi thư viện. Verifier có `m=999999999` cần bị chặn trước KDF; không tự hạ `m` để thử verify.

### Phân biệt rate limit và KDF semaphore

| Cơ chế | Giới hạn | Ví dụ |
| --- | --- | --- |
| Per-IP / prefix rate limit | Tần suất từ nguồn | Tối đa số attempt trong một cửa sổ |
| Per-account/identifier throttle | Tập trung vào account mục tiêu | Hạn chế nhiều attempt nhắm một account |
| Tenant quota | Tránh một tenant chiếm hệ thống | Budget theo tenant |
| Global request admission | Tải tổng của auth service | Tối đa N request login đang xử lý |
| KDF semaphore | Số phép KDF in-flight | Tối đa 8 phép Argon2id/pod |
| Bounded queue | Số job chờ | Tối đa 4 job/pod |

Một IP NAT có thể đại diện nhiều người dùng hợp lệ; một attacker có thể phân tán IP. Không dựa duy nhất vào một limiter. Dùng nhiều tín hiệu và giữ phản hồi công khai đủ đồng nhất để tránh account enumeration.

## 8. Không đưa plaintext password vào durable queue

Đây là quy tắc thiết kế rất quan trọng:

**Không gửi password rõ, password đã normalize, password Base64, password được mã hóa bằng key tạm hoặc request body chứa password vào Redis, Kafka, RabbitMQ, SQS hay một message broker bền vững chỉ để chờ KDF worker.**

Queue bền vững có thể:

- Lưu message vào disk/replica/backup.
- Cho nhiều operator/service đọc.
- Giữ payload sau khi request đã timeout.
- Retry hoặc replay job.
- Ghi message vào dead-letter queue.
- Xuất payload qua tracing/debug tooling.

Mã hóa payload không tự loại bỏ rủi ro: hệ thống vẫn cần quản lý encryption key, quyền decrypt, retention và replay. Password candidate là bí mật ngắn hạn, không nên trở thành message tồn tại lâu hơn request.

### Queue KDF phù hợp hơn

- **In-process bounded queue:** password chỉ tồn tại trong memory của auth process trong thời gian cần thiết; giới hạn worker/queue, không dump payload.
- **Ephemeral worker task:** nếu dùng worker riêng, chỉ truyền qua channel bảo vệ, TTL ngắn và không persist; đánh giá kỹ trust boundary.
- **Durable queue:** dùng cho metadata/job không chứa password, ví dụ gửi thông báo đã được xác nhận, dọn artifact, hoặc thống kê tổng hợp; không dùng làm hàng đợi password candidate.

Python và nhiều runtime không bảo đảm xóa ngay mọi bản sao string khỏi memory. Vì vậy giảm thời gian sống, hạn chế copy, tránh log/trace/core dump và dùng môi trường worker có quyền tối thiểu.

## 9. Backpressure và phản hồi khi hệ thống quá tải

Khi queue đầy hoặc worker pool hết slot, có thể:

- Từ chối nhanh với HTTP `429` nếu đó là giới hạn theo caller/rate policy.
- Trả `503 Service Unavailable` khi service KDF đang quá tải chung.
- Gửi `Retry-After` hợp lý nếu client có thể retry có kiểm soát.
- Dùng jitter/backoff phía client để tránh retry đồng loạt.
- Không tiết lộ account có tồn tại hay không trong response body.

**Không trả `200` với thông báo “password sai” chỉ để che quá tải** nếu điều đó khiến người dùng hiểu sai và kích hoạt reset/support. Đồng thời, không tiết lộ chi tiết “account này tồn tại nhưng KDF queue đầy”. Response nên thể hiện trạng thái dịch vụ theo cách nhất quán và không tiết lộ danh tính account.

### Retry storm

Nếu 1.000 request bị `503` cùng lúc và client tự retry ngay, hệ thống nhận thêm 1.000 request khi chưa phục hồi. Cần:

1. Backoff có jitter.
2. Retry budget ở client/gateway.
3. Không retry password login vô hạn.
4. `Retry-After` phù hợp khi có thể.
5. Idempotency/flow handling cho các bước thay đổi trạng thái.
6. Alert khi tỷ lệ rejected/retried tăng nhanh.

Một password verify thường có thể retry request từ đầu nếu chưa cấp session và chưa thay đổi state; tuy nhiên **không được cache một kết quả password MATCH cũ để tránh chạy KDF lại**. Nếu cần chống duplicate trong một flow, dùng challenge/request ID ngắn hạn có ràng buộc version và purpose, không chia sẻ kết quả verify giữa các lần login độc lập.

## 10. Fairness và tránh một tenant chiếm hết KDF slots

Một queue FIFO toàn cục có thể bị một tenant lớn hoặc bot làm đầy. Một số cách:

| Chiến lược | Cách hoạt động | Điểm cần lưu ý |
| --- | --- | --- |
| **Per-tenant quota** | Giới hạn in-flight/waiting jobs của mỗi tenant | Tránh tenant lớn độc chiếm |
| **Per-source rate limit** | Giới hạn theo IP/prefix/ASN hoặc nguồn tin cậy | NAT và IP rotation có thể gây false positive/bypass |
| **Weighted fair queue** | Chia slot theo trọng số tenant/priority | Cần policy rõ và không tạo starvation |
| **Round-robin** | Luân phiên tenant/queue class | Công bằng tương đối, đơn giản |
| **Per-account throttle** | Hạn chế attempt nhắm account cụ thể | Cần tránh lockout DoS vào nạn nhân |
| **Global hard cap** | Giới hạn tổng KDF concurrency | Là hàng rào cuối cùng cho RAM/CPU |

**Global cap vẫn bắt buộc** ngay cả khi đã có per-tenant quota. Tổng các quota không được vượt quá capacity của cụm. Không để account lockout hoặc quota theo email trở thành công cụ cho attacker khóa người dùng; cân bằng rate limit, risk signal và MFA/step-up.

### Priority không được bỏ qua bảo mật

Có thể cần ưu tiên password reset hoặc account recovery để người dùng hợp lệ lấy lại quyền truy cập. Tuy nhiên, nếu ưu tiên reset quá cao, attacker có thể spam reset flow để chiếm worker. Hãy:

- Chỉ ưu tiên sau khi đã xác minh proof/grant ở mức rẻ.
- Giới hạn theo account/tenant và toàn hệ thống.
- Dùng queue class có quota riêng nhưng vẫn chịu global cap.
- Không bỏ KDF hoặc MFA do priority.
- Có deadline/expiry cho job và kiểm tra lại grant trước commit.

## 11. Queue timeout và job expiry

Một job có thể đã hết giá trị trước khi worker chạy:

- User đã đổi password trong lúc login chờ.
- Reset token hết hạn hoặc đã bị consume.
- Account bị disable hoặc compromise flag vừa bật.
- Credential version thay đổi do lazy rehash hoặc password change.
- Request đã vượt timeout và client không còn chờ.

Vì vậy, trước KDF có thể bỏ job đã hết hạn nếu không còn request context; sau verify đúng, **phải recheck credential version, auth epoch và account state trước khi cấp session**. Một lần verify với verifier cũ có thể MATCH nhưng không còn quyền dùng để đăng nhập.

Queue wait deadline và KDF execution deadline là hai thứ khác nhau. Hủy request HTTP không nhất thiết dừng phép KDF đang chạy trong thread/native library.

## 12. Cancellation: request bị hủy không có nghĩa KDF dừng

Một lỗi concurrency phổ biến trong async code:

```python
# PSEUDOCODE SAI: minh họa lỗi cancellation.
async def verify(password, phc):
    async with semaphore:
        return await asyncio.to_thread(hasher.verify, phc, password)
```

Nếu coroutine bị cancel, `async with` có thể thoát và nhả semaphore trong khi thread/native KDF vẫn tiếp tục chạy. Request mới chiếm slot vừa được nhả; số phép KDF thật đang chạy có thể **vượt giới hạn semaphore**.

Nguyên tắc:

- Slot chỉ được trả khi **công việc KDF thật sự hoàn tất**, không phải khi client disconnect.
- Nếu dùng executor, gắn callback release vào completion của future bên trong.
- Dùng `asyncio.shield()` hoặc cơ chế tương đương để cancellation của request không hủy nhầm future theo cách làm mất accounting.
- Nếu thư viện hỗ trợ cancellation thực sự, xác minh hành vi native; không giả định cancel coroutine giết thread.
- Timeout ở HTTP layer không phải timeout CPU của KDF.
- Khi shutdown, chờ/đếm các KDF in-flight theo policy, không drop accounting.

### Ví dụ bounded executor trong Python

Ví dụ dưới minh họa một worker pool có tổng số job đang chạy + chờ được giới hạn bằng semaphore. `ThreadPoolExecutor` có hàng đợi nội bộ, nhưng tổng future đã submit không thể vượt `MAX_INFLIGHT`, nên queue thực tế cũng bị chặn.

```python
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError


KDF_WORKERS = 8
MAX_WAITING = 4
MAX_INFLIGHT = KDF_WORKERS + MAX_WAITING

executor = ThreadPoolExecutor(
    max_workers=KDF_WORKERS,
    thread_name_prefix="password-kdf",
)
slots = threading.BoundedSemaphore(MAX_INFLIGHT)
hasher = PasswordHasher()


class KdfCapacityExceeded(Exception):
    pass


def verify_sync(phc: str, password: str) -> bool:
    try:
        return hasher.verify(phc, password)
    except VerifyMismatchError:
        return False


async def verify_bounded(phc: str, password: str) -> bool:
    # Admission không chờ vô hạn; hết slot thì backpressure ngay.
    if not slots.acquire(blocking=False):
        raise KdfCapacityExceeded()

    loop = asyncio.get_running_loop()
    try:
        future = loop.run_in_executor(
            executor, verify_sync, phc, password
        )
    except BaseException:
        slots.release()
        raise

    # Chỉ release khi future KDF thật sự hoàn tất.
    future.add_done_callback(lambda _completed: slots.release())

    # Nếu request coroutine bị cancel, KDF có thể vẫn chạy.
    # shield giữ future bên trong tiếp tục và callback vẫn accounting.
    return await asyncio.shield(future)
```

**Giới hạn ví dụ:**

- Đây là mẫu minh họa; cần preflight PHC/cost, input size, rate limit, timeout, account state và MFA ở orchestration.
- `MAX_INFLIGHT` giới hạn số job submit vào executor, gồm worker đang chạy và tối đa số chờ. Nếu `MAX_WAITING=0`, chỉ nhận khi worker slot sẵn sàng.
- `ThreadPoolExecutor` chỉ là một lựa chọn. Benchmark xem thư viện KDF, Python GIL/native implementation và CPU scheduling thực tế.
- `asyncio.shield()` không dừng KDF khi request bị cancel; nó chỉ giữ future không bị hủy cùng coroutine. Đây là chủ đích để slot không bị nhả sớm.
- Khi process shutdown hoặc event loop đóng, cần quản lý completion callback và executor lifecycle; không dùng `shutdown(wait=False)` rồi giả định mọi KDF đã dừng.
- Python string không có bảo đảm zeroization. Không log `password`, `phc`, future arguments hoặc exception payload.
- Không chia sẻ `hasher` nếu thư viện cụ thể không bảo đảm thread safety; kiểm tra tài liệu phiên bản và có thể tạo instance theo worker.

## 13. Async web server: không chạy KDF trực tiếp trên event loop

Trong ASGI/async framework, chạy một hàm KDF blocking trực tiếp trong event loop có thể chặn toàn bộ coroutine trên loop đó:

```python
# SAI trong async request handler:
async def login(password, phc):
    ok = hasher.verify(phc, password)  # blocking KDF trên event loop
    return ok
```

Chuyển KDF sang thread/process worker giúp event loop tiếp tục xử lý network và các request khác, nhưng **không tự tạo capacity limit**. `asyncio.to_thread()` hoặc default executor có thể có queue nội bộ không được kiểm soát theo budget của ứng dụng. Cần bounded admission như ví dụ trước hoặc một service KDF worker có giới hạn rõ.

### Process pool hay thread pool?

| Lựa chọn | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Thread pool | Ít overhead truyền dữ liệu, dễ tích hợp native KDF | GIL/library behavior, thread cancellation, shared memory và thread safety |
| Process pool | Cách ly process, có thể dùng nhiều core Python | Serialize/copy password vào process, memory baseline cao, process lifecycle phức tạp |
| Dedicated KDF service | Quản lý budget tập trung hơn | Network hop, thêm trust boundary, không được gửi plaintext qua durable broker |
| In-process native library | Độ trễ thấp | Phải giới hạn concurrency trong từng process/pod |

Không có lựa chọn đúng cho mọi stack. Chọn dựa trên benchmark và cách thư viện thực thi KDF; giữ password candidate trong memory càng ít nơi càng tốt.

## 14. Không dùng distributed queue để biến password thành durable job

Một kiến trúc “scale worker bằng Kafka” có thể hấp dẫn khi traffic lớn, nhưng nếu message là:

```json
{
  "account_id": "123",
  "password": "cleartext-candidate",
  "operation": "verify"
}
```

thì password đã trở thành dữ liệu bền vững trong broker, replica, backup, consumer log và dead-letter queue. Mã hóa message không xóa rủi ro key access/replay/retention.

**Không dùng Kafka/Redis/SQS/RabbitMQ durable queue để chứa plaintext password hoặc password đã encode/encrypt chỉ nhằm chờ KDF.** Nếu cần tách KDF worker:

- Dùng RPC/channel ngắn hạn có xác thực service-to-service, TLS và quyền tối thiểu.
- Giới hạn request body, memory, timeout và in-flight trên cả caller lẫn worker.
- Không persist payload, không log body, không đưa vào tracing.
- Không retry/replay password payload tùy tiện.
- Chỉ worker KDF được nhận candidate; output chỉ là kết quả/metadata cần thiết.
- Kiểm tra credential version trước khi cấp session.

Một service KDF từ xa có thể tăng isolation/capacity, nhưng cũng trở thành nơi xử lý password rõ và cần bảo vệ đặc biệt. Không truyền password qua một queue bền vững chỉ để có thể tăng worker count.

## 15. Nhiều process/pod: local semaphore không phải global limit

Giả sử mỗi pod có:

```text
KDF_WORKERS = 8
MAX_WAITING = 4
MAX_INFLIGHT = 12
```

Khi chỉ có 2 pod, tổng số job được nhận tối đa là 24. Khi autoscaler tăng lên 12 pod, tổng có thể thành 144. **Local semaphore chỉ giới hạn từng process**, không tự giới hạn toàn cluster.

### Tổng ngân sách cụm

Nếu mỗi pod có RAM budget cho 8 phép Argon2id, 12 pod có thể chạy 96 phép. Với `memory_cost=64 MiB`, vùng nhớ thuật toán ước tính là:

\[
12 \times 8 \times 64\ \text{MiB}=6144\ \text{MiB}=6\ \text{GiB}
\]

Đó là tổng across pods, không phải một process. Nếu cluster node capacity, CPU quota hoặc downstream auth dependencies không đủ, việc scale out có thể **làm hệ thống quá tải rộng hơn** thay vì giải quyết backlog.

### Hai lớp giới hạn

1. **Per-pod hard cap:** bảo vệ RAM/CPU của từng pod ngay cả khi central limiter lỗi.
2. **Cluster/global budget:** bảo vệ tổng KDF capacity, downstream dependency và fairness giữa pod/tenant.

Một công thức đơn giản:

\[
C_{\text{cluster}} \leq \min
(C_{\text{RAM}}, C_{\text{CPU}}, C_{\text{latency}}, C_{\text{policy}})
\]

Sau đó chia `C_cluster` thành ngân sách per-pod theo số replica tối đa hoặc phân bổ động có giới hạn.

### Cách lập cấu hình an toàn

- Đặt `maxReplicas`/replica ceiling và tính tổng `replicas × perPodKdfLimit`.
- Per-pod limit phải phù hợp memory limit của chính pod, không chỉ RAM node.
- Nếu dùng rolling deployment, tính cả pod cũ và mới chạy đồng thời.
- Khi HPA tăng replica, global budget không tự tăng nếu CPU/RAM cluster chưa tăng tương ứng.
- Nếu node bị eviction hoặc một pod restart, request đang chạy có thể bị gián đoạn; client retry phải có backoff.
- Không đặt per-pod concurrency dựa trên tổng RAM cluster rồi nhân lại cho từng pod.

## 16. Global concurrency limiter: dùng khi nào và rủi ro gì?

Một global limiter có thể cấp token/slot cho toàn cụm:

```mermaid
flowchart TD
    A[Pod A] --> L[Global KDF budget]
    B[Pod B] --> L
    C[Pod C] --> L
    L -->|Grant slot| W[Run bounded KDF]
    L -->|No slot| R[Reject or bounded wait]
    W --> D[Release slot after actual completion]
    D --> L
```

Lợi ích là tổng concurrency không vượt budget dù HPA tăng pod. Nhưng một limiter qua Redis/DB/network cũng có failure mode:

- **Central store unavailable:** nếu tất cả pod fail-open, global cap biến mất.
- **Lease hết hạn khi KDF còn chạy:** slot có thể được cấp lại và tổng KDF vượt budget.
- **Pod crash trước release:** slot bị rò rỉ tới khi lease hết hạn.
- **Network partition:** pod không biết slot đã được cấp/thu hồi ở phía khác.
- **Duplicate release:** counter có thể vượt giới hạn nếu release không idempotent.
- **Central bottleneck:** mọi login phải gọi limiter, làm tăng latency và tạo điểm nghẽn.

Nếu dùng distributed lease, cần thiết kế token ID duy nhất, lease duration phù hợp, fencing/version, idempotent release, renewal nếu job dài và fail-closed/degraded policy. **Lease timeout không chứng minh KDF đã dừng.** Nếu pod mất kết nối nhưng native thread vẫn chạy, cấp lại slot khi lease hết hạn có thể oversubscribe tài nguyên thật.

Một phương án đơn giản và thường dễ kiểm chứng hơn là **per-pod hard cap + max replica ceiling** để suy ra tổng worst-case. Dùng global limiter khi có nhu cầu cluster budget thực sự và có khả năng kiểm chứng semantics của lease/failure.

## 17. Autoscaling theo queue depth mà không tạo KDF storm

HPA có thể scale theo CPU, memory, request rate hoặc queue depth. Nếu chỉ scale theo queue depth:

1. Queue tăng do login burst.
2. HPA tăng pod.
3. Mỗi pod mang thêm KDF worker slots.
4. Tổng KDF concurrency tăng nhanh.
5. CPU/RAM hoặc DB/secret dependency vượt capacity.
6. Pod restart/timeout khiến client retry và queue tăng thêm.

**Autoscaler không phải rate limiter.** Scale chỉ nên tăng khi có capacity vật lý và downstream budget tương ứng.

### Các tín hiệu scale

| Tín hiệu | Dùng để | Giới hạn |
| --- | --- | --- |
| Queue depth | Phát hiện backlog | Một spike ngắn có thể scale quá mức |
| Queue wait p95/p99 | Đo user experience | Có độ trễ trước khi scale phản ứng |
| CPU utilization | Phát hiện CPU-bound KDF | Argon2id có thể bị RAM/memory bandwidth bound |
| Memory pressure | Bảo vệ khỏi OOM | Không chờ tới gần OOM mới scale |
| KDF worker occupancy | Đo mức dùng slot | 100% occupancy lâu dài cần backpressure |
| Rejection rate | Phát hiện capacity thiếu | Không nên scale chỉ vì attacker tạo request |
| Validated demand | Tách traffic hợp lệ khỏi abuse | Không thể luôn xác định hoàn hảo trước KDF |

### Autoscaling guardrails

- Đặt max replica theo **tổng ngân sách cluster**, không chỉ quota cloud.
- Giữ per-pod KDF cap cố định hoặc thay đổi theo memory limit thực.
- Dùng cooldown/stabilization window để tránh scale dao động.
- Scale web/API tier không đồng nghĩa scale KDF tier; tách worker capacity nếu cần.
- Không scale theo số request thô mà bỏ qua rate-limit/abuse signals.
- Khi KDF saturation do bot, load shedding và rate limiting thường đúng hơn scale vô hạn.
- Kiểm thử rolling deploy, pod termination và graceful shutdown với KDF đang chạy.

## 18. Queueing theory: dùng Little's Law và utilization đúng cách

Little's Law:

\[
L=\lambda W
\]

Trong đó:

- `L`: số job trung bình trong hệ thống (đang chạy + đang chờ).
- `λ`: throughput/job arrival rate trung bình trong trạng thái ổn định.
- `W`: thời gian trung bình job ở trong hệ thống (queue wait + service time).

Ví dụ: nếu hệ thống hoàn thành trung bình 40 phép verify/giây và mỗi job trung bình ở trong queue + worker 0,2 giây:

\[
L=40 \times 0.2=8\ \text{jobs}
\]

Đây là **số job trung bình**, không phải max concurrency hoặc queue capacity. Nếu throughput lớn hơn khả năng phục vụ trong thời gian dài, queue sẽ tăng và hệ thống không còn ở trạng thái ổn định; Little's Law không biến một queue vô hạn thành an toàn.

### Utilization

Với `C` worker và service time trung bình `S`, throughput lý tưởng ở trạng thái bão hòa xấp xỉ:

\[
\mu \approx \frac{C}{S}
\]

Utilization:

\[
\rho=\frac{\lambda S}{C}
\]

Khi `ρ` tiến sát 1, biến động arrival/service time có thể làm queue wait và p99 latency tăng rất nhanh. Đặt mục tiêu vận hành thấp hơn 100% để giữ headroom cho burst, variance và các công việc hash/rehash khác.

Ví dụ giả định:

```text
Workers C                  = 8
Average service time S     = 0.1 seconds
Ideal saturation rate μ    = 8 / 0.1 = 80 KDF jobs/second

Arrival rate λ             = 50 jobs/second
Utilization ρ              = 50 × 0.1 / 8 = 0.625 = 62.5%
```

Con số lý tưởng không bao gồm CPU throttling, RAM contention, p99 service time, dummy verify, rehash, DB wait và request overhead. Benchmark phải xác định **safe operating point** chứ không chỉ theoretical maximum.

### Tách queue wait khỏi KDF time

Một login latency 400 ms có thể gồm:

```text
HTTP + DB lookup + preflight       30 ms
KDF queue wait                    150 ms
Argon2id verify                   180 ms
MFA/session checks                 40 ms
Total                             400 ms
```

Nếu chỉ nhìn tổng latency, có thể nhầm cần giảm Argon2id cost trong khi bottleneck là queue wait. Đo riêng từng pha để biết nên tăng capacity, giảm burst, điều chỉnh queue policy hay tối ưu DB.

## 19. Tách queue class cho verify, hash, rehash và recovery

Các loại KDF job có mức độ khẩn cấp và hậu quả khác nhau:

| Job class | Ví dụ | Chính sách gợi ý |
| --- | --- | --- |
| **Login verify** | Password candidate trong login | Admission nghiêm ngặt, latency budget rõ |
| **Registration hash** | Tạo verifier cho account mới | Quota riêng, không làm login starvation |
| **Password change/reset hash** | Tạo verifier mới sau proof hợp lệ | Ưu tiên có kiểm soát, deadline và proof validation |
| **Lazy rehash** | Nâng cost sau password MATCH | Có thể defer khi tải cao nếu policy cho phép |
| **Dummy verify** | Che timing/account enumeration | Phải chịu global KDF budget và rate limit |
| **Migration/admin** | Tác vụ chuyển đổi verifier | Batch nhỏ, maintenance window, quota thấp |

### Tránh starvation

Nếu queue login luôn được ưu tiên tuyệt đối, password reset hợp lệ có thể chờ mãi. Nếu reset luôn được ưu tiên tuyệt đối, attacker có thể spam reset flow. Một thiết kế có thể dùng:

- Reserved capacity nhỏ cho flow recovery đã xác minh proof.
- Login queue có quota và global cap.
- Rehash queue có thể defer hoặc chỉ chạy khi còn headroom.
- Migration queue có giới hạn thấp, có thể pause.
- Weighted fair scheduling để các class đều có tiến triển.

**Không dùng priority để bỏ qua xác minh quyền.** Reset phải xác thực token/grant đúng account/purpose trước khi chiếm KDF slot; MFA và session policy vẫn áp dụng sau KDF.

### Lazy rehash không nên tạo durable password job

Lazy rehash cần password candidate vừa được xác minh. Nếu request đã kết thúc, hệ thống không còn nên lưu plaintext để chạy lại trong một queue lâu dài. Có thể:

- Chạy rehash trong cùng request nếu còn budget và deadline.
- Defer rehash cho lần login tiếp theo, giữ verifier cũ trong allowlist verify.
- Nếu có flow riêng được thiết kế, chỉ dùng ephemeral in-memory task trong thời gian ngắn và không persist candidate; đánh giá kỹ cancellation, memory và credential-version race.

Không dùng rehash để thay password đã bị lộ; yêu cầu user đặt password mới theo recovery policy.

## 20. Queue và credential version: không cấp session từ job stale

Một login có thể chờ queue trong khi người dùng đổi password trên node khác:

```text
T0: Login request đọc H0, credential_version=7.
T1: Request chờ KDF queue.
T2: User reset password thành H1, version=8, auth_epoch=9.
T3: Job cũ được worker lấy ra, verify password cũ với H0 -> MATCH.
T4: Nếu app cấp session ngay -> password đã bị thu hồi vẫn đăng nhập được.
```

**KDF MATCH không đồng nghĩa credential còn hiện hành.** Sau verify đúng cần kiểm tra:

- `credential_version` hiện tại vẫn bằng version đã verify.
- `auth_epoch`/security event version vẫn phù hợp.
- Account vẫn active, không bị disabled/locked/compromised.
- Forced-change và MFA policy vẫn được thực thi.
- Nếu rehash, CAS theo old verifier/version để không ghi đè password mới.

Nếu version thay đổi trong lúc chờ hoặc đang verify, trả kết quả stale theo policy và yêu cầu flow mới. Không tự retry KDF vô hạn trên credential mới; retry phải có giới hạn và admission lại.

### Rehash queue và CAS

Lazy rehash có thể chạy verify H0 rồi hash H1. Nếu password reset H2 commit trước, CAS của rehash phải thất bại:

```sql
UPDATE password_credentials
SET password_verifier = :new_phc,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_verifier = :old_phc
RETURNING credential_version;
```

**Không UPDATE không điều kiện** sau khi một job chờ lâu mới được chạy. Queue không làm mất race; thời gian chờ còn mở rộng cửa sổ stale.

## 21. Capacity planning theo pod và node

Ví dụ một pod có:

```text
Memory limit:                   1536 MiB
Baseline peak (no KDF):          384 MiB
Operational reserve:             384 MiB
Measured KDF peak per job:         72 MiB

KDF memory budget:
    1536 - 384 - 384 = 768 MiB

RAM-derived KDF ceiling:
    floor(768 / 72) = 10 jobs
```

Có thể bắt đầu benchmark với concurrency thấp hơn 10, chẳng hạn 6 hoặc 8, rồi đo p95/p99 và CPU throttling. Đây là **ví dụ minh họa**, không phải cấu hình khuyến nghị chung.

### Cần tính nhiều lớp capacity

| Phạm vi | Câu hỏi |
| --- | --- |
| **Process** | Bao nhiêu thread/process KDF đang chạy trong một runtime? |
| **Pod/container** | Tổng RSS và KDF peak có nằm trong memory limit không? |
| **Node** | Các pod khác có cùng tranh CPU/RAM/memory bandwidth không? |
| **Cluster** | Tổng KDF concurrency có vượt capacity được duyệt không? |
| **Downstream** | DB, Redis limiter, secret manager, session store có chịu được throughput không? |
| **Region** | Failover traffic có dồn toàn bộ vào một region/pool không? |
| **Deployment** | Rolling update/blue-green có nhân đôi pod tạm thời không? |

**Không đặt concurrency chỉ dựa trên pod memory limit.** Một pod có thể đủ RAM nhưng node bị CPU throttling; cả cluster có thể đủ RAM nhưng DB primary hoặc rate limiter trở thành bottleneck.

## 22. Load test: benchmark cấu hình thật, không đoán

Một benchmark có ý nghĩa cần phản ánh cấu hình và pattern production:

1. Dùng cùng phiên bản KDF library, runtime, CPU architecture, container limit và kernel tương tự production.
2. Test từng algorithm/cost cần hỗ trợ: Argon2id, scrypt, bcrypt, PBKDF2 legacy.
3. Test verify và hash riêng; đo cả lazy rehash gồm verify + hash.
4. Tăng concurrency theo bậc: 1, 2, 4, 8, 12, 16... tới khi chạm SLO hoặc resource limit.
5. Mô phỏng burst, steady-state, retry, account không tồn tại/dummy verify và password sai.
6. Chạy trên node/pod có workload cạnh tranh, không chỉ máy benchmark rảnh.
7. Đo queue wait, service time, p50/p95/p99, throughput, RSS peak, CPU throttling, OOM, error/rejection.
8. Lặp lại khi rolling deploy, autoscale và failover.
9. Chọn safe operating point có headroom; ghi lại cấu hình, môi trường, phiên bản thư viện và ngày benchmark.

### Bảng ghi benchmark mẫu

| Algorithm / cost | Workers | Queue cap | Throughput | KDF p95 | Queue p95 | Peak RSS | CPU throttle | Kết quả |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Argon2id policy A | 2 | 1 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Chưa đánh giá |
| Argon2id policy A | 4 | 2 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Chưa đánh giá |
| Argon2id policy A | 8 | 4 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Chưa đánh giá |
| scrypt policy B | 4 | 2 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Chưa đánh giá |
| bcrypt/PBKDF2 legacy | 8 | 4 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Chưa đánh giá |

Không điền số đo giả định vào báo cáo như thể đã benchmark. Cost và hardware khác nhau sẽ cho kết quả khác nhau.

### Test cả overload và recovery

Load test không chỉ tìm throughput tối đa. Cần xác minh:

- Khi queue đầy, service từ chối trong thời gian bounded.
- Khi tải giảm, queue drain và latency phục hồi.
- Client retry có backoff, không tạo retry storm.
- KDF in-flight không vượt cap kể cả khi caller bị cancel.
- OOM không xảy ra ở concurrency được phê duyệt.
- HPA không tăng tổng concurrency vượt global budget.
- Pod termination không làm semaphore release sớm.
- Login hợp lệ không bị starvation bởi tenant/job class khác.

## 23. Observability: metric nào cần có?

Một dashboard KDF nên có tối thiểu:

| Metric | Ý nghĩa |
| --- | --- |
| `kdf_inflight` | Số phép KDF thực sự đang chạy |
| `kdf_capacity` | Tổng slot được cấu hình |
| `kdf_queue_depth` | Job đang chờ |
| `kdf_queue_wait_seconds` | Thời gian chờ trước KDF |
| `kdf_execution_seconds` | Thời gian KDF thực thi |
| `kdf_rejected_total` | Số request bị từ chối vì hết slot |
| `kdf_timeout_total` | Job/request timeout |
| `kdf_cancelled_waiter_total` | Caller bị cancel trong khi KDF vẫn chạy |
| `kdf_completion_after_cancel_total` | KDF hoàn tất sau khi caller rời đi |
| `kdf_memory_peak_bytes` | Peak memory của process/container |
| `kdf_worker_utilization` | Tỷ lệ worker đang bận |
| `kdf_cpu_throttled_seconds` | CPU throttling |
| `kdf_rehash_deferred_total` | Lazy rehash bị hoãn theo policy |
| `kdf_cost_rejected_total` | Verifier cost vượt resource bounds |
| `kdf_version_conflict_total` | Credential thay đổi trong lúc queue/verify |

### Metric theo algorithm và cost

Có thể phân nhóm theo **algorithm family** và policy ID đã được duyệt để phát hiện legacy verifier chậm hơn hoặc cost mới làm latency tăng. Tránh label cardinality cao như account ID/email/IP đầy đủ; không đưa password, PHC, salt, pepper hoặc token vào metric label.

Không ghi verifier raw vào trace/span. Span chỉ nên có:

- operation: `password_verify` / `password_hash` / `password_rehash`.
- algorithm family và policy ID.
- queue wait/duration và outcome class.
- credential version nếu cần theo dõi race, không chứa PHC.
- request ID nội bộ và tenant pseudonymous theo policy.

**Không phân biệt account tồn tại/không tồn tại qua metric công khai hoặc response.** Telemetry nội bộ có thể phân loại để điều tra, nhưng cần quyền truy cập và retention phù hợp.

## 24. Alert và ngưỡng vận hành

Ngưỡng nên dựa trên baseline/load test và SLO, không lấy một giá trị chung cho mọi hệ thống. Những điều kiện đáng cảnh báo:

- KDF worker occupancy cao liên tục.
- Queue depth tăng trong nhiều cửa sổ đo.
- Queue wait p95/p99 vượt latency budget.
- Rejection rate tăng bất thường hoặc tăng đồng thời với login failures.
- Memory pressure/working set tiến gần limit, OOM kill.
- CPU throttling tăng hoặc throughput giảm dù arrival rate tăng.
- Cancellation completion tăng, gợi ý client timeout trong khi KDF vẫn chạy.
- Một tenant/IP/ASN chiếm phần lớn queue slots.
- Rehash deferred tăng kéo dài sau rollout cost.
- Cost rejected/invalid verifier tăng đột biến.
- HPA scale tới max replicas nhưng queue không giảm.
- Redis/global limiter unavailable hoặc slot lease bị rò rỉ.

Alert cần chỉ ra hành động: load shedding, giảm migration/rehash queue, điều chỉnh autoscaling, tăng capacity đã duyệt, hoặc kích hoạt incident response. **Không tự động giảm Argon2id memory cost chỉ vì alert latency** nếu chưa đánh giá tác động bảo mật.

## 25. Graceful shutdown và deploy

Khi pod bị terminate trong rolling deployment:

1. Ngừng nhận KDF job mới.
2. Không nhận thêm request vào queue; trả backpressure hoặc để load balancer drain.
3. Theo dõi job đang chạy và đợi trong thời hạn shutdown đã định.
4. Nếu hết thời hạn, xử lý job dang dở theo policy; không giả định thread/native KDF bị kill ngay.
5. Đảm bảo slot accounting không bị giải phóng sớm hoặc lưu sai trạng thái.
6. Không persist password candidate để “tiếp tục job ở pod khác”.
7. Client retry có backoff và phải chạy lại flow xác thực theo credential hiện hành.

Nếu process bị kill đột ngột, OS thu hồi memory process nhưng request client có thể retry. Điều đó không có nghĩa session đã được cấp hay credential đã thay đổi. Với password reset, transaction/CAS quyết định commit; không dùng kết quả queue worker chưa xác nhận.

## 26. KDF queue và rate limiter khi dependency lỗi

Một auth service có thể phụ thuộc Redis/global limiter, DB, KMS/pepper service và session store:

| Dependency lỗi | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| DB credential read | Không biết verifier/version hiện hành | Không xác minh bằng verifier cũ từ cache nếu policy yêu cầu freshness |
| Redis rate limiter | Có thể mất abuse controls | Local hard cap + degraded rate policy; không fail-open vô hạn |
| Global KDF limiter | Không biết budget cụm | Giữ per-pod hard cap, giảm admission hoặc từ chối |
| Pepper/KMS | Không thể thực hiện đúng scheme | Fail closed; không verify bỏ pepper |
| Session store | Password MATCH nhưng không thể tạo/quản lý phiên an toàn | Không cấp full session bằng fallback thiếu revocation |
| Audit sink | Mất dấu vết hoạt động | Bounded buffer/outbox theo policy; privileged operation có thể bị chặn |

**KDF queue không được biến lỗi dependency thành bypass authentication.** Nếu không xác minh được đúng verifier hoặc không thể duy trì policy bắt buộc, trả lỗi tạm thời có kiểm soát.

## 27. Dummy verification và queue budget

Một số hệ thống chạy dummy KDF khi account không tồn tại để giảm khác biệt timing. Dummy verify:

- Tiêu thụ cùng loại CPU/RAM như verify bình thường nếu dùng cùng policy.
- Có thể bị lợi dụng để DoS qua nhiều identifier giả.
- Có thể tạo tải cao hơn dự kiến nếu không nằm trong KDF admission.
- Không tự tạo constant-time behavior cho toàn bộ HTTP request.

Dummy KDF phải chịu rate limit, bounded pool và global capacity. Không tạo dummy verifier nặng mới mỗi request; không dùng một dummy cost quá thấp khiến timing khác biệt lớn; cũng không dùng cost cao nhất không giới hạn khiến attacker làm cạn RAM.

**Chọn dummy policy bằng threat model và benchmark**, sau đó kiểm tra timing ở cả account tồn tại/không tồn tại, rate limiting và KDF saturation. Phản hồi công khai nên đồng nhất về account existence.

## 28. Tình huống thực tế

### Tình huống A — HPA nhân concurrency lên nhiều lần

Mỗi pod cho phép 8 Argon2id verify, HPA tăng từ 2 lên 10 pod. Tổng in-flight có thể tăng từ 16 lên 80.

**Phân tích:** local semaphore không phải global cap. Tính worst-case theo max replicas và RAM/CPU cluster; đặt per-pod cap, replica ceiling hoặc global limiter có lease semantics được kiểm chứng.

### Tình huống B — Queue vô hạn giữ password trong memory

Bot gửi nhiều login request. Queue nhận tất cả và giữ candidate password tới vài phút.

**Phân tích:** backlog là kho secret ngắn hạn tồn tại quá lâu và tạo memory pressure. Giới hạn queue depth/wait, reject sớm, rate limit và không persist payload.

### Tình huống C — Semaphore nhả khi coroutine bị cancel

Client timeout sau 100 ms; Argon2id native thread vẫn chạy 200 ms. Coroutine thoát và nhả slot, request mới chiếm slot.

**Phân tích:** concurrency accounting thấp hơn số phép KDF thực. Release slot theo completion future, không theo request task; test cancellation.

### Tình huống D — KDF chạy trên event loop

Một endpoint async gọi `hasher.verify()` trực tiếp. Trong lúc KDF chạy, event loop không xử lý request khác.

**Phân tích:** đưa KDF sang bounded thread/process pool; không chỉ dùng default executor không giới hạn queue.

### Tình huống E — Retry storm sau 503

Gateway từ chối 500 login cùng lúc. Mobile client retry ngay và tạo thêm 500 request.

**Phân tích:** backoff+jitter, retry budget và Retry-After. Không cache password MATCH để bỏ KDF ở lần login khác.

### Tình huống F — Rehash làm tăng gấp đôi công việc

Sau nâng work factor, mỗi login cũ chạy verify rồi hash lại với Argon2id mới. Login peak khiến KDF pool bão hòa.

**Phân tích:** tính cả hai phép KDF, quota rehash và defer storage upgrade khi tải cao nếu policy cho phép. Password bị lộ vẫn phải thay thật.

### Tình huống G — Tenant lớn chiếm hết queue

Một tenant gửi 70% request và chiếm toàn bộ waiting slots.

**Phân tích:** per-tenant quota, weighted fair scheduling, global hard cap và monitor starvation. Không để quota trở thành cơ chế lockout account.

### Tình huống H — Global lease hết hạn trước KDF

Pod mất kết nối tới Redis, lease hết hạn trong khi native KDF vẫn chạy. Limiter cấp slot đó cho pod khác.

**Phân tích:** lease expiry không chứng minh worker dừng. Thiết kế fencing/renewal và local hard cap; khi không thể bảo đảm, giảm admission hoặc fail closed.

### Tình huống I — DB replica lag trong lúc chờ queue

Login đọc verifier version 7, queue chờ. Password reset commit version 8. Job cũ chạy và MATCH.

**Phân tích:** recheck credential_version/auth_epoch sau verify, không cấp session stale. Không retry vô hạn.

### Tình huống J — Dummy verify bị lạm dụng

Bot gửi hàng nghìn email ngẫu nhiên để ép hệ thống chạy dummy Argon2id.

**Phân tích:** limiter trước KDF, dummy job chịu cùng worker/global budget, bounded queue và monitor unknown-identifier load.

### Tình huống K — Queue reset ưu tiên quá cao

Attacker spam password reset, khiến login hợp lệ chờ mãi vì reset queue có priority tuyệt đối.

**Phân tích:** xác minh proof trước admission, quota riêng, reserved capacity giới hạn và weighted fairness; không bỏ MFA/recovery checks.

### Tình huống L — Hạ memory cost để chữa OOM

Một node OOM ở concurrency 24. Đội vận hành giảm Argon2id memory cost cho mọi verifier mới nhưng không giới hạn concurrency.

**Phân tích:** nguyên nhân là capacity/admission. Giảm cost làm yếu bảo vệ offline guessing và không xử lý queue storm; đặt concurrency theo measured memory budget, load shed và scale có kiểm soát.

### Tình huống M — Durable queue chứa password

Để scale worker, ứng dụng gửi password Base64 vào Kafka. Message bị giữ trong backup và dead-letter queue.

**Phân tích:** password trở thành dữ liệu bền vững và có thể replay. Chuyển sang bounded in-process/ephemeral channel được bảo vệ; durable queue chỉ chứa metadata không có bí mật.

### Tình huống N — Rolling deploy làm tăng worker count

Trong deploy, 8 pod cũ và 8 pod mới cùng chạy vài phút, mỗi pod có 8 worker.

**Phân tích:** capacity tạm thời gần gấp đôi. Tính max surge, drain KDF và global cap; HPA/rollout phải phối hợp.

## 29. Bảng kiểm production

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Đã benchmark từng KDF/cost chưa? | Có số liệu p50/p95/p99, RSS, CPU và throughput |
| Đã tính RAM theo concurrency chưa? | Có baseline, per-job peak và reserve |
| Đã tính scrypt `N,r,p` đúng không? | Không nhầm với Argon2id `m,t,p` |
| Bcrypt/PBKDF2 CPU cost có đo riêng không? | Có capacity cho legacy verifier |
| Verify, hash, dummy, rehash có cùng budget không? | Không có đường KDF không giới hạn |
| Có worker pool bounded không? | Số worker và in-flight có hard cap |
| Queue có giới hạn depth và wait không? | Không backlog vô hạn |
| Có admission trước KDF không? | Rate limit, preflight, semaphore |
| Có chặn PHC cost bất thường trước cấp phát không? | Resource bounds/allowlist |
| Có tránh plaintext trong durable queue không? | Không có password payload ở broker/DLQ |
| Async cancellation có accounting đúng không? | Slot release sau KDF completion |
| KDF không chạy trên event loop không? | Worker/thread/process được giới hạn |
| Có per-pod và cluster budget không? | HPA không nhân concurrency ngoài capacity |
| Có replica/max surge ceiling không? | Rolling deploy nằm trong worst-case budget |
| Global lease có xử lý expiry/partition không? | Fencing, idempotent release và local cap |
| Có fairness giữa tenant/job class không? | Không starvation/tenant monopolization |
| Có backpressure và retry policy không? | 429/503, jitter, Retry-After, retry budget |
| Có recheck credential version/auth epoch không? | Job stale không cấp session |
| Lazy rehash có CAS không? | Không ghi đè password change/reset |
| Rehash có thể defer khi tải cao không? | Policy rõ, không ảnh hưởng forced reset |
| Có graceful shutdown không? | Drain queue, account KDF in-flight |
| Có dummy verify budget không? | Không tạo KDF DoS qua identifier giả |
| Có metrics queue/KDF/memory/cancel không? | Quan sát được cả wait và execution |
| Có alert theo SLO không? | Không tự hạ work factor để chữa quá tải |
| Có load/chaos tests không? | Burst, cancel, HPA, outage và recovery |

## 30. Rollout work factor và kiểm soát rehash storm

Tăng Argon2id memory cost hoặc chuyển verifier legacy sang thuật toán mới làm thay đổi workload KDF. Cấu hình mới không tự thay đổi các verifier đã lưu; login đúng có thể chạy **verify theo cost cũ rồi hash lại theo cost mới**, tức hai phép KDF trong một request.

Một rollout có kiểm soát:

1. Benchmark policy mới và xác định RAM/CPU/concurrency budget trước khi phát hành.
2. Deploy khả năng **verify hash cũ và mới** tới tất cả node trước khi node nào tạo hash mới.
3. Canary đăng ký, reset, đổi password và login trên từng loại node/region.
4. Bật policy tạo hash mới theo phạm vi nhỏ; theo dõi KDF duration, queue, memory và error.
5. Bật lazy rehash với quota; defer khi tải cao nếu policy cho phép.
6. Mở dần rollout theo capacity; giữ allowlist verify legacy trong thời gian migration.
7. Theo dõi phân phối verifier theo algorithm/cost mà không log full PHC.

### Không tạo bulk rehash từ database hash cũ

Không thể tính Argon2id mới từ một verifier bcrypt/PBKDF2 cũ mà không có password candidate. **Stored hash không thể đảo ngược để lấy lại password**. Chuyển đổi chỉ có thể xảy ra sau khi password đúng được xác minh trong login, hoặc qua một quy trình reset có chứng cứ.

Không tạo một background job chứa plaintext password để “rehash toàn bộ ban đêm”. Lazy rehash nên chạy trong request đã xác minh, có budget và CAS; nếu không đủ budget, để lần login sau. Nếu password đã bị lộ, rehash cùng password cũ không khắc phục compromise.

### Rehash storm

Sau khi nâng policy, nhiều tài khoản cũ đăng nhập trong cùng khoảng thời gian:

```text
Một login cần rehash:
    verify old PHC  -> tốn 1 KDF
    hash new PHC    -> tốn thêm 1 KDF

100 login đồng thời đủ điều kiện:
    có thể tạo 200 phép KDF, chưa tính login sai/dummy
```

Kiểm soát:

- Rehash có quota hoặc queue class riêng nhưng không lưu password vào durable queue.
- Chỉ rehash sau MATCH; không hash lại password sai.
- Chỉ tạo hash mới khi có slot/budget; nếu defer, giữ verifier cũ trong allowlist verify.
- CAS theo `credential_version` và old verifier để tránh ghi đè password vừa đổi.
- Không thay `password_changed_at`, forced-change flag hoặc auth epoch chỉ vì rehash storage.
- Không giảm work factor cũ một cách âm thầm để giảm queue; điều chỉnh capacity/admission trước.

## 31. Bộ kiểm thử queue và concurrency

Các test cần dùng password tổng hợp, PHC fixture hợp lệ và môi trường benchmark cô lập:

```text
01. Một KDF job được nhận khi có slot.
02. KDF worker count không vượt hard cap.
03. Số job submit (running + waiting) không vượt MAX_INFLIGHT.
04. Queue đầy -> reject/backpressure trong thời gian bounded.
05. Queue wait timeout -> job không bắt đầu sau deadline.
06. Password body vượt byte limit -> reject trước KDF.
07. Rate limit chặn attempt trước khi chiếm KDF slot.
08. PHC malformed -> fail closed trước KDF.
09. Argon2id m vượt bound -> COST_REJECTED trước cấp phát.
10. scrypt N/r/p vượt policy -> reject trước KDF.
11. bcrypt/PBKDF2 legacy dùng adapter đúng và CPU budget riêng.
12. Verify mismatch vẫn được tính vào KDF in-flight.
13. Dummy verify chịu cùng admission và global cap.
14. Registration hash chịu quota KDF.
15. Password reset hash chịu quota và proof validation.
16. Lazy rehash tính cả verify + hash vào capacity.
17. Rehash defer khi pool đầy nếu policy cho phép.
18. Migration/admin queue pause được khi login peak.
19. Một tenant không chiếm toàn bộ global slots.
20. Per-IP limiter không gây lockout diện rộng qua NAT ngoài policy.
21. Per-account throttle không bị dùng để DoS khóa nạn nhân.
22. Client nhận 429/503 phù hợp khi capacity hết.
23. Retry-After/backoff/jitter không tạo retry storm.
24. Async handler không chạy KDF blocking trên event loop.
25. Caller cancellation không release slot trước KDF completion.
26. Future completion sau caller cancel vẫn release đúng một slot.
27. Executor submit failure release slot chính xác một lần.
28. Executor shutdown drain/track KDF in-flight.
29. Thread/process pool không vượt worker cap khi nhiều request.
30. HPA scale-out không vượt cluster concurrency budget.
31. Rolling deploy max surge nằm trong capacity planning.
32. Pod restart không làm distributed lease cấp trùng slot đang chạy.
33. Global limiter outage vẫn giữ per-pod hard cap.
34. Lease expiry/partition không được coi là KDF đã dừng.
35. Credential version đổi khi job chờ -> kết quả cũ không cấp session.
36. Auth epoch/account status đổi khi verify -> session bị từ chối theo policy.
37. Rehash CAS conflict không ghi đè password change/reset.
38. Password verifier mới được mọi node verify trước khi rollout create policy.
39. Load test concurrency 1/2/4/8... đo p95/p99, RSS và CPU.
40. Burst test queue drain và latency phục hồi sau khi tải giảm.
41. OOM/CPU throttling không xảy ra tại safe operating point đã duyệt.
42. Queue depth, wait, KDF duration và in-flight metrics đúng.
43. Metric labels không chứa account/email/IP hoặc PHC.
44. Logs/traces không chứa plaintext, normalized password, token hoặc verifier.
45. Rehash storm/cost rollout không làm login hợp lệ starvation.
```

## 32. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng queue vô hạn | Backlog/memory tăng, password candidate sống lâu | Queue bounded, max wait, reject sớm |
| Chỉ giới hạn HTTP worker | KDF vẫn có thể chạy vượt RAM | KDF-specific semaphore/worker cap |
| Chỉ tính concurrency trên một pod | HPA nhân tổng slot toàn cụm | Tính max replicas và cluster budget |
| Dùng average memory | Peak đồng thời gây OOM | Đo RSS peak và reserve |
| Nhân Argon2id memory với p một cách máy móc | Ước lượng sai | Hiểu lane model, đo implementation |
| So sánh scrypt N trực tiếp với Argon2id m | Nhầm đơn vị/chi phí | Benchmark và dùng đúng công thức |
| Bỏ qua bcrypt/PBKDF2 legacy | Legacy login gây CPU spike | Capacity theo từng algorithm/cost |
| Không tính verify thất bại | Bot làm cạn KDF dù không đăng nhập được | Tính mọi phép KDF vào budget |
| Không tính lazy rehash | Login cũ dùng hai phép KDF | Quota/defer và benchmark |
| Chạy KDF trên event loop | Chặn cả server | Worker pool bounded |
| Dùng default executor không giới hạn | Queue nội bộ có thể tăng | Bound tổng future submit |
| Release semaphore khi request cancel | KDF native vẫn chạy, oversubscribe | Release khi future thực sự hoàn tất |
| Dùng durable broker chứa password | Secret tồn tại trong backup/DLQ | In-process/ephemeral channel, không persist |
| Scale theo queue depth không guardrail | Tạo KDF storm | Max replicas + global budget |
| Global lease expiry coi như job dừng | Cấp slot trùng | Fencing, renewal, local cap |
| Fail-open khi Redis limiter lỗi | Brute force/DoS dễ hơn | Degraded admission có giới hạn |
| Priority reset không quota | Reset spam làm login starvation | Proof validation + fair scheduling |
| Cache MATCH để tiết kiệm KDF | Replay/stale authentication | Verify theo request, dùng session an toàn |
| Không recheck credential version | Job stale cấp session | Version/epoch guard |
| Retry ngay khi 503 | Retry storm | Backoff, jitter, retry budget |
| Hạ memory cost để chữa OOM | Giảm bảo vệ offline guessing | Fix capacity/admission trước |
| Bulk rehash từ verifier cũ | Không thể khôi phục password | Lazy rehash sau MATCH hoặc reset |
| Metric có account ID/email | Cardinality và lộ PII | Aggregate/pseudonymous dimensions |

## 33. Ghi nhớ

- **Password KDF là workload đắt có chủ đích.** Queue và concurrency phải được thiết kế như một resource budget, không phải chỉ là tối ưu throughput.
- **Tính RAM/CPU trước khi đặt worker count.** Với Argon2id, `memory_cost` tính bằng KiB; tổng vùng nhớ KDF xấp xỉ số phép đồng thời nhân memory cost, cộng overhead. `parallelism` không đơn giản là hệ số nhân memory.
- **Scrypt dùng `N,r,p`; bcrypt và PBKDF2 chủ yếu tăng CPU work.** Benchmark đúng thư viện/cost trên hạ tầng thật.
- **Bounded worker + bounded queue + admission** bảo vệ service. Queue vô hạn biến quá tải thành backlog, latency và thời gian lưu password candidate dài hơn.
- **Không gửi plaintext password vào durable queue.** Không dùng Base64 hoặc encryption như lý do để lưu password vào broker/backup/dead-letter queue.
- **Cancellation của HTTP request không nhất thiết dừng native KDF.** Slot chỉ được release khi phép KDF thật sự hoàn tất.
- **Local semaphore không phải global limit.** HPA, max replicas, rolling deploy và max surge có thể nhân tổng concurrency; cần per-pod hard cap và cluster budget.
- **Backpressure tốt hơn nhận mọi request.** Dùng 429/503, retry budget, jitter và Retry-After theo policy; tránh retry storm.
- **Fairness và job priority phải có quota.** Login, reset, dummy verify, hash, rehash và migration đều chịu global cap.
- **Queue có thể làm credential stale.** Sau MATCH phải recheck credential version/auth epoch/account state; lazy rehash dùng CAS.
- **Không hạ work factor để chữa OOM/DoS.** Giới hạn concurrency, admission, capacity và load shedding trước; mọi thay đổi KDF policy cần đánh giá bảo mật và benchmark.

### Tài liệu tham khảo

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id, memory/time/parallelism và đặc tính memory-hard.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): scrypt, tham số `N,r,p` và ước tính bộ nhớ.
- [RFC 8018 — PKCS #5](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, PRF, salt và iteration count.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): chọn KDF, work factor, salt, pepper và nâng cấp verifier.
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): resource limits, throttling và chống DoS.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): rate limiting, login flow và account protection.
- [Python — asyncio](https://docs.python.org/3/library/asyncio-task.html): task cancellation, shield và coroutine lifecycle.
- [Python — concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html): executor, worker threads/processes và future completion.
- [Python — threading](https://docs.python.org/3/library/threading.html): semaphore và đồng bộ hóa thread.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash()`, `verify()`, `check_needs_rehash()` và tham số Argon2.
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): autoscaling replicas và metric behavior.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): termination, shutdown và thời gian drain.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): admission control, load shedding, queueing và overload protection.
- [Little, J. D. C. — A Proof for the Queuing Formula: L = λW](https://doi.org/10.1287/opre.9.3.383): định luật Little cho hệ thống hàng đợi ổn định.
