# Graceful degradation: giữ an toàn khi hệ thống password hashing quá tải

Một dịch vụ đăng nhập dùng **Argon2id** để chống dò đoán mật khẩu ngoại tuyến. Khi lượng request tăng đột biến, mỗi phép xác minh cần nhiều RAM và CPU; số tác vụ KDF đồng thời tăng làm pod gần chạm memory limit, hàng đợi kéo dài và p99 tăng cao. Nếu hệ thống cố xử lý mọi request, nó có thể OOM, ảnh hưởng database, MFA và cả các dịch vụ không liên quan. Nếu tự giảm memory cost hoặc chuyển sang SHA-256 để “đăng nhập nhanh hơn”, hệ thống lại làm yếu chính lớp bảo vệ mật khẩu.

**Graceful degradation** là khả năng duy trì những chức năng quan trọng nhất khi một phần tài nguyên hoặc phụ thuộc không còn đáp ứng được tải, bằng cách giới hạn, trì hoãn hoặc từ chối có kiểm soát những công việc ít ưu tiên hơn. Với password hashing, mục tiêu là **bảo vệ tính đúng đắn của xác minh và các bất biến bảo mật**, đồng thời khôi phục dịch vụ nhanh và minh bạch khi CPU, RAM, database, KMS hoặc telemetry gặp sự cố.

Module **Security Cryptography Password Hashing** hướng dẫn lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, sử dụng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Bài **“Graceful degradation”** thuộc chương **Khả năng mở rộng**, tập trung vào kiểm soát tải của KDF và cách ứng dụng suy giảm chức năng mà không biến quá tải thành bypass xác thực.

Nguyên tắc cốt lõi: **khi không thể xác minh mật khẩu an toàn, hệ thống phải từ chối xác minh hoặc yêu cầu thử lại; không được tự ý bỏ qua KDF, giảm cost theo request hay chấp nhận password chưa được kiểm tra**. Có thể trì hoãn một số việc không bắt buộc như rehash sau login nếu policy cho phép và verifier cũ vẫn được chấp nhận; không thể trì hoãn bằng cách lưu plaintext password vào queue.

## 1. Graceful degradation trong xác thực nghĩa là gì?

Một hệ thống xác thực có nhiều công đoạn:

1. Nhận request qua TLS và áp dụng giới hạn đầu vào.
2. Rate limit, kiểm tra trạng thái tài khoản và admission control.
3. Đọc verifier từ database.
4. Xác minh password bằng Argon2id, bcrypt, scrypt hoặc PBKDF2.
5. Có thể rehash verifier nếu password đúng và policy yêu cầu.
6. Xác minh MFA, risk policy và trạng thái account.
7. Cấp session hoặc access token.
8. Ghi audit event và telemetry.

Khi tải cao, không phải công đoạn nào cũng có thể bỏ qua. Có thể giảm sampling hoặc tạm dừng rehash tùy chọn; **không thể bỏ password verification, bỏ MFA bắt buộc, bỏ kiểm tra quyền hoặc cấp session khi dependency cần thiết không xác minh được**.

| Hoạt động | Có thể suy giảm thế nào? | Ranh giới bảo mật |
| --- | --- | --- |
| Password verify | Giới hạn concurrency, từ chối sớm, trả unavailable | Không xác minh được thì không đăng nhập |
| Rehash sau verify đúng | Có thể trì hoãn nếu verifier hiện tại còn được policy chấp nhận | Không lưu candidate vào queue; không bỏ rehash vĩnh viễn |
| Đăng ký/đổi/reset password | Giới hạn tải hoặc trả retryable error | Không lưu password mới nếu chưa tạo verifier an toàn |
| MFA bắt buộc | Retry hoặc unavailable theo policy | Không bỏ MFA để giữ tỷ lệ login |
| Database lookup | Circuit breaker, pool limit, fail closed | Không dùng cache stale để xác thực nếu semantics không cho phép |
| Pepper/KMS | Retry có giới hạn, fail closed | Không bỏ pepper hoặc dùng key mặc định yếu |
| Telemetry không thiết yếu | Giảm sampling, drop span có kiểm soát | Không làm mất audit event bắt buộc |
| Audit/outbox | Bounded retry và durable outbox | Không âm thầm bỏ sự kiện bảo mật phải lưu |
| API phụ trợ | Timeout/circuit breaker | Không làm thay đổi quyết định xác thực |

**Graceful degradation không đồng nghĩa mọi request đều phải thành công.** Mục tiêu là giữ dịch vụ ổn định và giữ đúng security invariant, ngay cả khi phải từ chối một phần lưu lượng.

## 2. Xác định security invariants trước khi tối ưu tải

Trước khi thiết kế queue, cache hoặc autoscaling, hãy ghi rõ các điều kiện không được vi phạm:

- Chỉ cấp session sau khi password verify thành công và các yếu tố bắt buộc khác đã hoàn tất.
- Chỉ dùng verifier được nhận diện theo allowlist; tham số KDF phải nằm trong profile được phê duyệt.
- Không giảm work factor tự động để vượt qua tải cao.
- Không thay KDF bằng SHA-256 nhanh, mã hóa thuận nghịch hoặc phép so sánh chuỗi.
- Không bỏ pepper khi KMS unavailable.
- Không coi lỗi database/KDF/resource là password mismatch.
- Không rehash khi candidate chưa được xác minh đúng.
- Không lưu plaintext password trong queue, cache, database, log hoặc trace.
- Không để rehash ghi đè password mới do reset/change xảy ra đồng thời; dùng CAS/version.
- Không bỏ MFA, account status, authorization hoặc kiểm tra session vì hệ thống đang degraded.

Những invariant này giúp phân biệt **suy giảm hiệu năng có kiểm soát** với **suy giảm bảo mật**. Nếu một giải pháp cải thiện availability bằng cách vi phạm một invariant, đó không phải graceful degradation an toàn.

## 3. Hiểu nguồn tiêu thụ tài nguyên của các password KDF

Các thuật toán không sử dụng tài nguyên giống nhau:

| Thuật toán | Chi phí chính | Khi tải cao cần theo dõi |
| --- | --- | --- |
| **Argon2id** | Memory-hard; memory cost, passes và parallelism | RAM mỗi phép KDF, peak RSS, CPU, số phép chạy đồng thời |
| **scrypt** | Memory-hard; N, r, p | RAM theo N/r, CPU, implementation overhead và concurrency |
| **bcrypt** | CPU, cost theo bậc lũy thừa | CPU saturation, throttling, latency và số tác vụ đồng thời |
| **PBKDF2** | CPU lặp nhiều vòng | CPU time, iteration count, throughput và queue wait |

Không thể so sánh trực tiếp một con số Argon2id với bcrypt cost hoặc PBKDF2 iterations. Mỗi cấu hình phải được benchmark trên phần cứng, runtime và thư viện thực tế.

### Ước lượng RAM cho Argon2id

Giả sử một profile minh họa có memory cost `m=65536` KiB, tương đương khoảng 64 MiB cho một phép tính. Nếu có 12 phép verify chạy cùng lúc:

\[
12 \times 64\ \mathrm{MiB}=768\ \mathrm{MiB}.
\]

Đây là phần bộ nhớ theo tham số KDF, **không phải tổng RSS của pod**. Runtime, thread stack, allocator, request buffers, DB pool, telemetry và các tác vụ khác còn cần RAM.

Với scrypt, vùng nhớ ROMix thường được ước lượng theo:

\[
M_{\mathrm{scrypt}}\approx 128Nr\ \mathrm{bytes}
\]

cho một lần thực thi, chưa tính overhead của implementation và các cấu trúc phụ. Tham số p và cách thư viện triển khai ảnh hưởng công việc/parallelism; cần đo peak RSS thực tế thay vì coi công thức là tổng bộ nhớ chính xác.

### CPU-bound KDF

Bcrypt và PBKDF2 thường gây áp lực CPU rõ hơn. Nếu số request vượt số worker có thể chạy, queue wait tăng dù RAM vẫn còn. CPU throttling trong container có thể làm thời gian KDF tăng mạnh; vì thế **CPU quota và scheduler cũng là một phần của work-factor benchmark**.

## 4. Admission control: quyết định trước khi chạy KDF

Admission control quyết định request nào được phép sử dụng tài nguyên đắt đỏ tại thời điểm hiện tại.

```mermaid
flowchart TD
    A[Login request] --> B[Validate size and route]
    B --> C[Rate limit by policy]
    C --> D{Allowed?}
    D -->|No| E[429 or policy response]
    D -->|Yes| F[Check KDF capacity]
    F --> G{Slot available?}
    G -->|No| H[Reject early with retry guidance]
    G -->|Yes| I[Lookup and validate verifier]
    I --> J[Run password KDF]
    J --> K{Verify result}
    K -->|Mismatch| L[Generic auth failure]
    K -->|Unavailable| M[Fail closed / service unavailable]
    K -->|Match| N[MFA and session policy]
```

Các bước nên diễn ra theo thứ tự:

1. **Giới hạn request body và password input bytes** trước khi đưa dữ liệu vào KDF.
2. Rate limit theo nhiều chiều phù hợp: nguồn mạng, account key đã chuẩn hóa, thiết bị/risk signal và toàn hệ thống.
3. Kiểm tra capacity của KDF pool.
4. Chỉ khi được nhận vào mới đọc/validate record và chạy KDF theo profile được phê duyệt.
5. Phân biệt mismatch, rate-limited, malformed verifier và resource unavailable.

Đặt rate limit trước KDF giúp tránh việc bot ép server chạy Argon2id hàng nghìn lần. Tuy nhiên, không chỉ giới hạn theo IP: người dùng hợp lệ có thể dùng NAT/proxy chung; attacker có thể phân tán nguồn. Cần nhiều tín hiệu và chính sách tránh lockout do kẻ tấn công cố ý gây ra.

### Reject sớm hay xếp hàng?

Khi không còn slot, có hai lựa chọn:

- **Reject sớm**: trả kết quả retryable, không tạo queue chờ dài. Đây thường là cách dễ kiểm soát memory và latency.
- **Queue hữu hạn, rất ngắn**: chỉ khi có SLO rõ, giới hạn số phần tử/thời gian chờ và có admission trước queue.

Không dùng queue vô hạn. Queue dài làm tăng latency, giữ request và có thể giữ password candidate trong RAM lâu hơn cần thiết. **Không đưa password vào message broker hoặc persistent job store** để worker hash sau.

## 5. Bounded concurrency và ngân sách tài nguyên

Nếu một pod có ngân sách RAM dành cho KDF là 1 GiB, không thể suy ra cứ 16 phép Argon2id 64 MiB là an toàn. Cần dành headroom cho runtime và các thành phần khác.

Một cách ước lượng ban đầu:

\[
C_{\max}\leq
\left\lfloor
\frac{B_{\mathrm{KDF}}}{M_{\mathrm{per\ operation}}}
\right\rfloor
\]

Trong đó:

- `B_KDF` là ngân sách RAM thực sự dành cho KDF sau khi trừ headroom.
- `M_per operation` là peak memory đo được cho một KDF, không chỉ tham số cấu hình.
- `C_max` là concurrency tối đa dự kiến cho profile đó.

Đây là **ước lượng thiết kế**, cần kiểm chứng bằng load test. Nếu có nhiều profile khác nhau, nên tính ngân sách theo profile/cost bucket và tổng tài nguyên dùng chung.

### Pool riêng hay semaphore chung?

Có thể dùng:

- Một semaphore chung cho tất cả KDF, đơn giản và dễ giới hạn tổng concurrency.
- Pool riêng cho Argon2id/scrypt và bcrypt/PBKDF2 để tránh một nhóm chiếm hết slot.
- Reservation cho interactive login và giới hạn riêng cho đăng ký/reset/rehash.

Nhưng pool riêng không làm biến mất giới hạn CPU/RAM tổng. Phải có **global budget** hoặc cơ chế phối hợp giữa pool. Một pod chạy 8 Argon2id và 8 scrypt đồng thời vẫn có thể vượt RAM dù từng pool riêng đều “đúng giới hạn”.

### Đừng nhầm Argon2id parallelism với request concurrency

Tham số p của Argon2id là lanes trong một phép tính. Nó không phải số login đồng thời mà service được phép nhận. Hai khái niệm phải benchmark và giới hạn riêng.

## 6. Ưu tiên công việc: giữ đường xác minh, trì hoãn việc tùy chọn

Không phải mọi tác vụ tạo KDF đều có mức ưu tiên giống nhau:

| Công việc | Ưu tiên vận hành gợi ý | Khi quá tải |
| --- | --- | --- |
| Verify password cho login | Cao, có rate limit | Admit có kiểm soát; nếu hết capacity thì từ chối retryable |
| Verify password trước thao tác nhạy cảm | Cao theo policy | Không bỏ verify; có thể yêu cầu retry/step-up |
| Tạo verifier cho password mới | Cần thiết để hoàn tất thay đổi | Giới hạn hoặc từ chối tạm thời; không lưu password plaintext |
| Rehash sau login đúng | Có thể tùy chọn nếu legacy còn được chấp nhận | Có thể bỏ qua trong lượt này, ghi metric và thử lại ở login sau |
| Batch migration không có password | Không thể tạo verifier chuẩn của cùng password | Không chạy job giả định có thể rehash offline |
| Telemetry span chi tiết | Thấp hơn xác minh | Giảm sampling/attributes, không chặn login |
| Audit event bắt buộc | Bảo mật/tuân thủ | Dùng durable outbox; không âm thầm drop |

**Rehash-on-login có thể là phần tùy chọn sau khi password đã verify**, nhưng chỉ khi verifier hiện tại vẫn nằm trong chính sách chấp nhận. Nếu thuật toán legacy đã bị cấm hoặc có bằng chứng credential compromise, không được bỏ qua nâng cấp rồi cấp session như bình thường; cần forced reset hoặc recovery theo policy.

Không trì hoãn rehash bằng cách ghi candidate password vào queue. Nếu muốn thử lại ở lần login sau, chỉ lưu trạng thái migration không nhạy cảm như scheme/policy version, không lưu password.

## 7. Không giảm work factor để vượt qua quá tải

Một anti-pattern:

```text
if server_is_busy:
    use_sha256(password)
else:
    use_argon2id(password)
```

Điều này tạo ra hai mức bảo vệ theo tải và có thể bị attacker cố ý kích hoạt. Những verifier yếu được ghi trong thời điểm quá tải có thể trở thành mục tiêu dễ dò đoán ngoại tuyến hơn nhiều.

Không nên:

- Giảm memory cost/iterations tự động theo số request đang chờ.
- Fallback từ Argon2id/bcrypt/scrypt/PBKDF2 sang SHA-256 hoặc MD5.
- Dùng hash nhanh khi KMS/pepper unavailable.
- Bỏ salt hoặc dùng salt chung để tiết kiệm chi phí.
- Bỏ verify và chỉ kiểm tra account tồn tại.
- Chấp nhận password dựa trên cache kết quả chưa có policy rõ ràng.

Nếu cần thay đổi work factor, phải thực hiện như **một policy upgrade/rollback có phê duyệt**, benchmark, version hóa và kiểm soát reader/writer. Không điều chỉnh cost theo request hoặc theo tình trạng tải nhất thời.

## 8. Mã HTTP và phản hồi khi hệ thống degraded

Mã phản hồi cần phản ánh đúng loại giới hạn ở tầng API, đồng thời chống account enumeration:

| Tình huống | Phản hồi có thể phù hợp | Ghi chú |
| --- | --- | --- |
| Request vượt rate limit của caller | `429 Too Many Requests` | Có thể dùng Retry-After; tránh tiết lộ account |
| KDF pool của server hết capacity | `503 Service Unavailable` | Không phải password sai; retry có jitter |
| Database hoặc KMS không sẵn sàng | `503 Service Unavailable` | Fail closed, không bỏ dependency bảo mật |
| Password verify chạy xong và mismatch | Phản hồi xác thực thất bại chung theo contract | Không tiết lộ verifier/scheme |
| Verifier malformed/unsupported | Lỗi nội bộ/unavailable theo policy | Không biến thành login thành công |
| MFA bắt buộc nhưng service MFA lỗi | Unavailable hoặc retry flow an toàn | Không bỏ MFA |
| Session store không ghi được | Unavailable | Không trả thành công nếu session chưa được cấp an toàn |

429 thường biểu thị giới hạn theo caller/policy; 503 thường biểu thị server hoặc dependency không thể phục vụ. Cách phản hồi công khai phải nhất quán để không tiết lộ account tồn tại. Không trả một thông điệp khác nhau kiểu account này đang bị khóa do nhiều lần sai nếu điều đó cho phép dò danh tính.

### Retry-After và retry storm

Khi trả retryable response:

- Dùng thời gian chờ có giới hạn, phù hợp SLO.
- Khuyến khích exponential backoff và jitter ở client.
- Không để browser/mobile tự retry ngay lập tức nhiều lần.
- Giới hạn tổng retry và không retry password mismatch.
- Không retry KDF tự động vô hạn trong server.

Một hệ thống đang quá tải có thể bị **retry storm**: mỗi request thất bại sinh nhiều request mới, khiến capacity càng giảm. Retry policy là một phần của admission control.

## 9. Circuit breaker và timeout cho dependency

Circuit breaker có thể bảo vệ auth service khi DB, KMS hoặc session store liên tục lỗi. Tuy nhiên, cần phân biệt dependency nào có thể degrade:

| Dependency | Có thể bỏ qua khi lỗi? | Cách xử lý |
| --- | --- | --- |
| Credential database | Không | Fail closed; không xác minh bằng record không đáng tin |
| Pepper KMS/HSM khi credential cần pepper | Không | Fail closed; không thử đường không pepper |
| MFA provider khi MFA bắt buộc | Không | Retry/unavailable/recovery đã xác minh |
| Session store | Không nếu cần tạo/kiểm tra session tại đó | Không báo login thành công nếu session không tồn tại |
| Telemetry collector | Có thể giảm/drop telemetry không bắt buộc | Bounded queue, timeout, audit tách riêng |
| Feature/config service | Tùy cache policy đã được phê duyệt | Chỉ dùng config đã xác minh, có version và fallback an toàn |
| Email notification | Có thể retry qua outbox sau commit | Không rollback password change chỉ vì email tạm lỗi nếu policy cho phép; phải có audit/outbox |

Timeout phải nhỏ hơn ngân sách tổng của request và phù hợp với thời gian KDF. **Không đặt timeout thấp đến mức hủy await nhưng KDF native vẫn chạy mà semaphore đã được giải phóng**; việc đó có thể làm số tác vụ thực tế vượt giới hạn.

## 10. Python: admission control cho KDF với semaphore hữu hạn

Ví dụ dưới đây minh họa cách giới hạn số phép verify Argon2id đang chạy trong một process. Nó dùng thread pool có số worker hữu hạn và semaphore để **không submit vô hạn tác vụ vào executor**.

```python
import asyncio
from concurrent.futures import ThreadPoolExecutor
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class KDFCapacityUnavailable(Exception):
    pass


class VerifyStatus(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    UNAVAILABLE = "unavailable"


KDF_CONCURRENCY = 4  # Ví dụ; phải benchmark theo RAM/CPU thật.
KDF_SLOTS = asyncio.Semaphore(KDF_CONCURRENCY)
KDF_EXECUTOR = ThreadPoolExecutor(max_workers=KDF_CONCURRENCY)

hasher = PasswordHasher(
    memory_cost=65536,  # KiB: profile minh họa
    time_cost=3,
    parallelism=1,
)


def verify_sync(stored_verifier: str, candidate: str) -> bool:
    try:
        return hasher.verify(stored_verifier, candidate)
    except VerifyMismatchError:
        return False


async def verify_with_admission(
    stored_verifier: str,
    candidate: str,
) -> VerifyStatus:
    # Body byte cap, rate limit, verifier parser/cost allowlist
    # phải chạy trước hàm này ở tầng service.
    if KDF_SLOTS.locked():
        raise KDFCapacityUnavailable()

    await KDF_SLOTS.acquire()
    loop = asyncio.get_running_loop()
    future = None
    try:
        future = loop.run_in_executor(
            KDF_EXECUTOR,
            verify_sync,
            stored_verifier,
            candidate,
        )
        # shield giữ worker native tiếp tục chạy nếu HTTP task
        # bị cancel; slot chỉ được trả khi KDF thực sự hoàn tất.
        matched = await asyncio.shield(future)
        return VerifyStatus.MATCH if matched else VerifyStatus.MISMATCH
    except (InvalidHashError, VerificationError, ValueError, MemoryError):
        return VerifyStatus.UNAVAILABLE
    finally:
        if future is None or future.done():
            KDF_SLOTS.release()
        else:
            # Request bị cancel không có nghĩa thread KDF đã dừng.
            # Callback trả slot sau khi underlying future hoàn tất.
            future.add_done_callback(lambda _: KDF_SLOTS.release())
```

### Giới hạn của ví dụ

- Semaphore chỉ giới hạn **một process**. Nếu chạy 10 pod, tổng concurrency có thể lên tới 10 lần số slot; cần tính global capacity.
- Ví dụ không có rate limiter, verifier parser, PHC cost allowlist, body-size cap, metrics hoặc MFA.
- Không dùng một thread pool không giới hạn submission; semaphore phải bao quanh cả thời gian worker thực sự chạy.
- Hủy request không nhất thiết dừng native KDF. Giữ slot tới khi future hoàn tất để tránh overcommit.
- Không log candidate hoặc stored verifier.
- Khi KDF hết slot, trả capacity error; không đổi thuật toán/cost để tiếp tục.

Trong production, cần kiểm tra hành vi cancellation của runtime, executor và thư viện cụ thể; thêm shutdown/drain policy, bounded ingress concurrency và semaphore theo profile nếu nhiều loại KDF cùng tồn tại.

## 11. Tách ngân sách verify, hash mới và rehash

Một login thành công có thể cần hai phép KDF:

1. Verify password với verifier đã lưu.
2. Tạo verifier mới nếu policy yêu cầu rehash.

Nếu cả hai dùng chung pool và tải cao, bước rehash có thể làm tăng thời gian phản hồi. Một chiến lược là:

- **Ưu tiên capacity cho verify bắt buộc**.
- Chỉ chạy rehash nếu còn capacity và policy cho phép.
- Nếu không rehash trong lượt này, giữ verifier cũ nếu nó vẫn nằm trong allowlist và thời gian hỗ trợ.
- Ghi metric tổng hợp để biết backlog migration.
- Không lưu password candidate để rehash sau.

Đăng ký, password change và reset cần hash mới để hoàn tất. Khi không có capacity, không thể lưu password chưa hash; trả retryable error và để client gửi lại qua kênh được bảo vệ.

### Điều kiện để bỏ qua rehash tạm thời

Chỉ được trì hoãn khi:

- Password đã verify đúng theo verifier hiện tại.
- Scheme/cost hiện tại vẫn được policy cho phép.
- Không có incident buộc đổi password hoặc tắt legacy ngay.
- Có metric/backlog và thời hạn xử lý.
- Việc bỏ qua không làm bypass MFA, account state hoặc session policy.

Nếu verifier yếu đã bị cấm hoặc password được xác định là compromised, không được tiếp tục login chỉ vì rehash pool đang đầy. Dùng forced reset/recovery theo chính sách.

## 12. Bảo vệ signup, password change và reset khi quá tải

Các thao tác tạo password mới cần chạy password KDF. Có thể phân bổ capacity riêng, nhưng không được dùng hash nhanh làm fallback.

| Luồng | Khi hết capacity | Không được làm |
| --- | --- | --- |
| Signup | Từ chối tạm thời hoặc retry có jitter | Tạo account với password plaintext hoặc hash nhanh |
| Password change | Giữ credential cũ; báo chưa hoàn tất và cho retry | Báo thành công khi verifier mới chưa được lưu |
| Password reset | Giữ token hợp lệ trong giới hạn policy hoặc yêu cầu bắt đầu lại; trả trạng thái rõ | Tiêu thụ token rồi bỏ dở mà không có recovery |
| Rehash-on-login | Bỏ qua tạm thời nếu legacy còn được phép | Lưu candidate trong queue hoặc downgrade |
| API key issuance | Có thể dùng quy trình CSPRNG/DB phù hợp; giới hạn riêng | Dùng password KDF như biện pháp thay cho entropy |

Reset flow cần cẩn trọng với token một lần: nếu token bị consume trước khi KDF và transaction cập nhật verifier hoàn tất, người dùng có thể mất khả năng reset. Thiết kế transaction/consume order để token chỉ được tiêu thụ khi cập nhật thành công; có thể dùng reservation có TTL nếu cần xử lý KDF ngoài transaction.

## 13. Không để telemetry làm auth service quá tải

Trong một đợt traffic spike, số span, log và exception cũng tăng. Nếu exporter đồng bộ hoặc queue không giới hạn, observability có thể làm tăng latency và memory pressure của auth service.

Có thể suy giảm:

- Giảm sampling của trace thành công bình thường.
- Giới hạn số span và attributes mỗi trace.
- Drop debug logs hoặc sampling log không thiết yếu.
- Dùng exporter queue hữu hạn và timeout.
- Bỏ baggage/attributes không cần thiết.

Không nên:

- Tắt audit event bắt buộc mà không có kế hoạch thay thế.
- Ghi password/verifier vào log để “đỡ cần tracing”.
- Chặn login vô hạn để chờ collector.
- Gửi telemetry production vào backend không được phê duyệt.

Tách **trace sampling** khỏi **audit durability**. Audit quan trọng có thể ghi vào transactional outbox trong cùng transaction credential; worker chuyển tiếp sau. Nếu outbox đầy hoặc audit store bắt buộc unavailable, hành động nhạy cảm có thể phải từ chối theo policy.

## 14. Rate limiting nhiều tầng

Rate limiting giảm lượng request có thể đi tới KDF, nhưng cần tránh tạo denial of service cho người dùng hợp lệ.

| Tầng | Khóa/chiều giới hạn | Mục đích |
| --- | --- | --- |
| Edge/gateway | IP/network, route, global request rate | Chặn burst lớn trước khi vào ứng dụng |
| Account | Account key đã canonicalize, trạng thái rủi ro | Giảm thử đoán tập trung vào một account |
| Device/session risk | Tín hiệu thiết bị đã được đánh giá | Bổ sung ngữ cảnh, không dùng làm định danh tuyệt đối |
| KDF pool | Số phép verify/hash đang chạy | Bảo vệ RAM/CPU trực tiếp |
| Global service | Tổng KDF concurrency/throughput | Bảo vệ cụm khi nhiều pod cùng tải |
| Recovery | Request reset/email/SMS theo account/source | Chống spam và account enumeration |

**Không chỉ lock account sau một số lần sai cố định** nếu attacker có thể cố ý khóa tài khoản nạn nhân. Kết hợp delay/rate limit, risk signal, MFA và thông báo phù hợp. Không ghi nhận KDF unavailable như một lần nhập sai password.

### Account key cần được bảo vệ

Nếu dùng email/username làm khóa rate limit, canonicalization phải nhất quán với account lookup; không log khóa thô nếu chứa PII. Có thể dùng keyed hash nội bộ cho metric/correlation khi cần, nhưng khóa HMAC phải được quản lý riêng và dữ liệu này không thay thế audit.

## 15. Autoscaling: hữu ích nhưng không thay admission control

Autoscaling có thể tăng số pod khi CPU/RAM/queue tăng, nhưng password KDF tạo ra một số đặc điểm:

- Pod mới cần thời gian khởi động và nạp thư viện/native runtime.
- Tăng pod cũng tăng tổng số phép KDF đồng thời, có thể đẩy database/KMS/session store vào quá tải.
- Nếu node không đủ RAM, scheduler có thể đặt pod vào node gây memory pressure.
- Scale-out theo CPU có thể đến quá muộn khi Argon2id đã làm memory pressure tăng.
- Scale-in khi còn KDF đang chạy có thể làm request bị gián đoạn hoặc retry.

Do đó:

1. Dùng **admission control cục bộ** ngay cả khi có autoscaling.
2. Đặt resource requests/limits phản ánh peak KDF và overhead.
3. Scale theo nhiều tín hiệu: CPU, RSS/memory pressure, active KDF, queue wait, request latency.
4. Có startup/readiness và graceful shutdown để drain tác vụ đang chạy.
5. Giới hạn tổng concurrency toàn cụm, không chỉ mỗi pod.
6. Kiểm tra downstream capacity trước khi tăng số pod.

Autoscaling không làm cho một cấu hình KDF bất hợp lý trở nên an toàn. Benchmark và resource budget vẫn là nền tảng.

## 16. Multi-region và failover capacity

Nếu một region gặp sự cố, traffic có thể chuyển sang region còn lại. Nếu region đích vốn chạy gần ngưỡng capacity, failover toàn bộ có thể làm nó sụp theo.

Kế hoạch failover cần biết:

- KDF capacity khả dụng của region đích dưới tải failover.
- Database replica/primary có consistency đủ cho credential và credential version không.
- KMS/HSM có thể truy cập key/pepper cần thiết từ region đích không.
- Session store và revoke state có nhất quán theo yêu cầu không.
- Profile Argon2id/scrypt/bcrypt/PBKDF2 nào được hỗ trợ ở region đó.
- Rate limit và global concurrency có phối hợp xuyên region không.

**Không giảm cost ở region failover để nhận được nhiều login hơn.** Nếu capacity không đủ, shed traffic theo policy, ưu tiên các chức năng quan trọng và trả unavailable cho phần không thể phục vụ an toàn.

Nếu dùng local rate limit ở từng region, attacker có thể phân tán request qua nhiều region để vượt tổng quota. Cần giới hạn global hoặc risk control tương ứng khi threat model yêu cầu.

## 17. Graceful shutdown, cancellation và request timeout

Một request HTTP có thể bị client hủy trong khi native KDF vẫn đang chạy. Nếu server lập tức giải phóng semaphore khi coroutine bị cancel, nó có thể nhận thêm KDF mới trong khi tác vụ cũ vẫn tiêu thụ RAM/CPU.

Các nguyên tắc:

- Theo dõi **thời gian thực của KDF worker**, không chỉ thời gian sống của HTTP request.
- Không giải phóng slot cho tới khi native task thực sự kết thúc.
- Khi shutdown, ngừng nhận KDF mới, drain tác vụ trong giới hạn thời gian.
- Không kill worker theo cách làm memory accounting sai.
- Nếu vượt shutdown deadline, ghi nhận tác vụ bị gián đoạn và để client retry theo policy; không cấp session.
- Giữ queue hữu hạn và không lưu password vào persistent queue.

Không phải thư viện native nào cũng hỗ trợ cancellation an toàn. Kiểm tra hành vi thực tế của runtime và binding được dùng.

## 18. Metrics và alert cho graceful degradation

Để biết hệ thống đang suy giảm ở đâu, cần metric tách biệt:

| Metric | Ý nghĩa |
| --- | --- |
| `kdf_active_operations` | Số KDF đang thực thi |
| `kdf_admission_rejected_total` | Số request bị từ chối do hết slot |
| `kdf_queue_wait_seconds` | Thời gian chờ nếu có queue hữu hạn |
| `kdf_verify_duration_seconds` | Latency verify theo scheme/profile bucket |
| `kdf_hash_duration_seconds` | Latency tạo hash mới |
| `kdf_memory_peak_bytes` | Peak memory được đo/ước lượng ở worker hoặc pod |
| `kdf_worker_utilization` | Mức sử dụng worker pool |
| `auth_rate_limited_total` | Request bị rate limit |
| `auth_unavailable_total` | Verify không thể hoàn tất do dependency/resource |
| `password_rehash_skipped_total` | Rehash tùy chọn bị trì hoãn |
| `password_rehash_cas_conflict_total` | CAS conflict khi cập nhật verifier |
| `auth_login_p95_p99_seconds` | Trải nghiệm tổng thể |
| `db_pool_wait_seconds` | Thời gian chờ connection DB |
| `kms_request_errors_total` | Lỗi lấy pepper/key |
| `telemetry_export_dropped_total` | Span/log không thiết yếu bị drop |

Không dùng account ID, email, password, verifier, trace ID hoặc token làm metric label có cardinality cao. Ghi theo scheme, policy version, region, outcome enum và bucket đã được phê duyệt.

### Alert nên gắn với hành động

- Active KDF chạm cap liên tục → kiểm tra load shedding và capacity.
- p99 tăng kèm RSS tăng → xem Argon2id/scrypt concurrency.
- CPU throttling tăng → xem bcrypt/PBKDF2 worker và quota.
- Rehash skipped tăng → theo dõi backlog và thời hạn legacy.
- Unavailable tăng nhưng mismatch ổn định → điều tra resource/KMS/DB thay vì khóa account.
- Telemetry drop tăng → giảm instrumentation hoặc tăng collector capacity; không tăng KDF cost/giảm KDF cost tùy tiện.

## 19. Runbook khi password KDF quá tải

### Giai đoạn 1: xác nhận và khoanh vùng

1. Xác nhận login latency, 429/503, KDF active, queue wait, RSS, CPU throttling.
2. Phân biệt traffic burst hợp lệ, credential stuffing, bot, retry storm và dependency outage.
3. Xác định scheme/profile gây áp lực: Argon2id/scrypt memory hay bcrypt/PBKDF2 CPU.
4. Kiểm tra DB pool, KMS, MFA và session store để tránh nhầm bottleneck.
5. Kiểm tra có release/parameter change/rehash rollout mới hay không.

### Giai đoạn 2: bảo vệ capacity

1. Bật/siết admission control và bounded concurrency.
2. Áp dụng rate limit theo edge/account/global policy.
3. Reject sớm khi hết slot; dùng 429 cho quota caller và 503 cho capacity/dependency.
4. Giảm trace sampling/debug logs và các công việc không thiết yếu.
5. Tạm bỏ rehash tùy chọn nếu legacy verifier vẫn được chấp nhận.
6. Tạm hạn chế signup hoặc password change/reset theo cách trả retryable error, không lưu plaintext.
7. Giữ MFA, password verify, pepper và authorization bắt buộc.

### Giai đoạn 3: khôi phục và xác minh

1. Scale hoặc route tới worker có capacity phù hợp nếu downstream còn đủ tài nguyên.
2. Theo dõi active KDF, queue, p95/p99 và tỷ lệ unavailable.
3. Kiểm tra request cancellation không làm giải phóng slot quá sớm.
4. Xác nhận các thao tác password change/reset bị từ chối không để lại trạng thái một phần.
5. Đảm bảo session không được cấp khi password verify/MFA/session store chưa hoàn tất.
6. Khi tải ổn định, bật lại rehash theo canary và quota.
7. Đánh giá số verifier legacy còn lại theo account và kế hoạch nâng cấp.

### Giai đoạn 4: hậu kiểm

- Tìm nguyên nhân: benchmark sai, concurrency quá cao, retry storm, bot, rollout cost hay thiếu capacity.
- Cập nhật capacity model và alert threshold.
- Kiểm tra log/trace không chứa password, verifier, pepper hoặc token.
- Ghi nhận số request bị từ chối, thời gian degraded và ảnh hưởng người dùng.
- Không tuyên bố sự cố đã khắc phục nếu còn verifier không thể verify hoặc dependency bảo mật đang fail-open.

## 20. Ma trận hành vi khi từng thành phần lỗi

| Thành phần lỗi | Hành vi an toàn | Hành vi không được phép |
| --- | --- | --- |
| KDF pool đầy | Reject/retry có kiểm soát; bounded wait nếu policy cho phép | Tạo KDF không giới hạn hoặc dùng hash nhanh |
| Argon2id memory allocation lỗi | Unavailable, đo và phục hồi capacity | Bỏ qua verify hoặc giảm m/t/p tự động |
| bcrypt/PBKDF2 CPU bão hòa | Limit worker/throughput, shed traffic | Chấp nhận password mà chưa verify |
| Credential DB lỗi | Fail closed, circuit breaker | Dùng verifier không rõ nguồn hoặc cache stale ngoài policy |
| Pepper KMS lỗi | Unavailable, giữ key requirement | Verify không pepper |
| MFA provider lỗi | Retry/recovery phù hợp | Bỏ MFA bắt buộc |
| Session store lỗi | Không cấp session, retry có giới hạn | Trả login success nhưng không có session state |
| Telemetry collector lỗi | Drop noncritical spans, bounded exporter | Chặn KDF vô hạn để chờ collector |
| Audit store lỗi | Durable outbox hoặc từ chối thao tác nhạy cảm theo policy | Âm thầm bỏ audit bắt buộc |
| Email/SMS lỗi sau reset | Outbox retry; trạng thái credential rõ | Gửi plaintext password hoặc token qua log |
| Autoscaler lỗi | Admission control tại service, shed traffic | Tin rằng scale sẽ tự giải quyết |
| Region failover | Capacity-aware routing và quota | Dồn toàn bộ traffic vượt capacity region đích |

## 21. Tình huống tự đánh giá

### Tình huống A — Argon2id làm pod OOM

Một pod chạy profile Argon2id 64 MiB và nhận 30 request đồng thời. RSS vượt memory limit và container bị OOM-kill.

**Câu hỏi:** Nên giảm memory cost xuống 8 MiB ngay trong handler?

**Gợi ý trả lời:** Không. Giới hạn concurrency/admission theo ngân sách RAM, từ chối sớm khi hết slot, kiểm tra retry storm và benchmark capacity. Thay đổi work factor là policy change có phê duyệt, không điều chỉnh theo từng request.

### Tình huống B — PBKDF2 CPU saturation

Một hệ thống dùng PBKDF2 với iteration count cao. CPU throttling tăng, request queue kéo dài nhưng RAM vẫn còn.

**Câu hỏi:** Chỉ thêm RAM có giải quyết không?

**Gợi ý trả lời:** Không. Cần giới hạn worker/concurrency, đo CPU time, quota và throughput; scale CPU có kiểm soát hoặc shed traffic. Không giảm iterations tùy tiện.

### Tình huống C — Rehash làm login chậm gấp đôi

Password verify thành công, nhưng ứng dụng lập tức chạy thêm Argon2id hash mới cho mọi tài khoản cũ. Trong spike, login p99 tăng mạnh.

**Câu hỏi:** Có thể trì hoãn rehash không?

**Gợi ý trả lời:** Có, nếu verifier cũ vẫn được policy chấp nhận và không có incident bắt buộc nâng cấp. Ghi metric backlog, chỉ rehash khi còn capacity; không đưa password candidate vào queue.

### Tình huống D — KMS unavailable

Pepper cần thiết không lấy được từ KMS. Nhóm tạm bỏ pepper để login tiếp tục.

**Câu hỏi:** Vì sao đây không phải graceful degradation?

**Gợi ý trả lời:** Nó thay đổi security semantics và tạo đường verify yếu hơn. Phải fail closed, phục hồi KMS hoặc dùng recovery được xác minh.

### Tình huống E — Request bị cancel

Client timeout sau 100 ms nhưng thread native Argon2id vẫn chạy 300 ms. Server giải phóng semaphore ngay khi HTTP task bị cancel và nhận thêm request.

**Câu hỏi:** Hậu quả và cách sửa?

**Gợi ý trả lời:** Số KDF thực tế vượt concurrency cap. Giữ slot cho tới khi worker/native future thực sự hoàn tất; kiểm tra cancellation semantics và drain khi shutdown.

### Tình huống F — Retry storm sau 503

Mobile client tự retry login 5 lần ngay khi nhận 503. Nhiều client làm tải tăng thêm.

**Câu hỏi:** Cần điều chỉnh gì?

**Gợi ý trả lời:** Retry-After phù hợp, exponential backoff với jitter, giới hạn retry; server reject sớm và không tự retry KDF vô hạn.

### Tình huống G — Audit collector chậm

Trace exporter bị chậm khiến auth service chờ trước khi trả login response. Nhóm muốn tắt mọi logging và audit.

**Câu hỏi:** Có thể suy giảm phần nào?

**Gợi ý trả lời:** Có thể giảm sampling/drop telemetry không thiết yếu và dùng bounded exporter. Audit bắt buộc phải có durable path như transactional outbox hoặc từ chối thao tác nhạy cảm theo policy; không âm thầm bỏ audit.

### Tình huống H — Failover region

Region A mất điện, toàn bộ login chuyển sang region B vốn chỉ có capacity cho 40% tải bình thường.

**Câu hỏi:** Nên giảm Argon2id cost để phục vụ 100%?

**Gợi ý trả lời:** Không. Admission control, global quota, capacity-aware routing và thông báo retry; giữ verifier, pepper, MFA và session invariants. Không làm yếu password KDF để che thiếu capacity.

## 22. Checklist graceful degradation cho password hashing

1. **Ghi rõ security invariants:** không cấp session khi chưa verify; không bỏ MFA/pepper/authorization.
2. **Benchmark từng KDF:** Argon2id/scrypt memory, bcrypt/PBKDF2 CPU, p95/p99 và peak RSS.
3. **Tính concurrency:** dựa trên ngân sách thực tế và headroom, không chỉ tham số KDF.
4. **Admission control trước KDF:** giới hạn input, rate limit và kiểm tra slot.
5. **Concurrency cap:** semaphore/pool hữu hạn ở từng pod và global capacity.
6. **Queue hữu hạn:** ngắn, có deadline; ưu tiên reject sớm khi hết slot.
7. **Không lưu plaintext:** không queue password, không log/trace/cache candidate.
8. **Không downgrade:** không SHA-256 fallback, không giảm work factor theo tải.
9. **Tách ưu tiên:** verify bắt buộc trước; rehash tùy chọn có thể trì hoãn nếu policy cho phép.
10. **Không bỏ legacy an toàn:** nếu scheme đã bị cấm/compromised, dùng forced reset/recovery.
11. **Mã lỗi chính xác:** mismatch khác 429, 503, KMS unavailable và malformed verifier.
12. **Retry có kiểm soát:** Retry-After, exponential backoff, jitter và giới hạn tổng retry.
13. **Circuit breaker:** áp dụng cho DB/KMS/session store theo fail-closed semantics.
14. **Timeout/cancel an toàn:** không giải phóng slot trước khi KDF native kết thúc.
15. **Telemetry bounded:** giảm sampling/debug span, giữ audit event bắt buộc.
16. **Autoscaling có giới hạn:** xét CPU, RAM, queue, KDF active và downstream capacity.
17. **Failover capacity:** kiểm tra global quota, region, KMS, DB và session consistency.
18. **CAS và transaction:** không để rehash ghi đè password change/reset đồng thời.
19. **Monitoring:** active KDF, reject, queue wait, RSS, p99, unavailable, rehash skipped và KMS errors.
20. **Runbook:** có trigger, owner, kill switch write-only, recovery và hậu kiểm.

**Graceful degradation cho password hashing là giữ nguyên chất lượng xác minh trong giới hạn tài nguyên có thể kiểm soát.** Khi KDF quá tải, hệ thống nên giới hạn concurrency, rate limit, từ chối sớm và trì hoãn những việc tùy chọn như rehash nếu verifier cũ còn được chấp nhận. Nó phải tiếp tục yêu cầu password verify, MFA, pepper và session policy; không lưu password vào queue, không tự giảm cost hoặc dùng hash nhanh thay thế. Khi kết hợp capacity model cho Argon2id/scrypt/bcrypt/PBKDF2, admission control, timeout/cancellation đúng, telemetry bounded và runbook rõ ràng, dịch vụ có thể suy giảm có kiểm soát mà không biến sự cố availability thành lỗ hổng xác thực.
