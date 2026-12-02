# Benchmark thuật toán: đo hiệu năng password KDF để chọn cấu hình an toàn

## 1. Benchmark để trả lời câu hỏi gì?

Trong chương **Benchmark**, bài **“Benchmark thuật toán”** hướng dẫn đo và so sánh các thuật toán password hashing để chọn cấu hình vừa chống dò đoán ngoại tuyến vừa đáp ứng khả năng vận hành của dịch vụ xác thực.

Một password KDF càng tốn tài nguyên thì mỗi lần thử password offline của kẻ tấn công càng đắt. Nhưng cùng chi phí đó cũng được áp dụng khi người dùng đăng nhập hợp lệ. Nếu chọn cấu hình quá nhẹ, verifier dễ bị đoán hơn; nếu chọn cấu hình vượt khả năng hệ thống, login có thể tăng độ trễ, tạo hàng đợi, cạn RAM hoặc bị lợi dụng gây denial of service.

Benchmark vì vậy phải trả lời đồng thời:

- Một lần hash hoặc verify mất bao lâu?
- Latency p50, p95, p99 thay đổi thế nào dưới tải thực tế?
- Hệ thống xử lý được bao nhiêu login/giây trước khi queue tăng mạnh?
- Mỗi worker dùng bao nhiêu CPU và RAM?
- Bao nhiêu phép KDF có thể chạy đồng thời mà không vượt ngân sách?
- Profile nào đáp ứng policy bảo mật và SLO?
- Khi nâng cấp profile hoặc rehash legacy, tải tăng ra sao?
- Hệ thống phản ứng thế nào khi KDF worker quá tải hoặc record có parameters bất thường?

Module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** tập trung vào việc lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Benchmark là bước định lượng để chọn work factor và capacity cho những yêu cầu đó.

**Nguyên tắc:** benchmark dùng để chọn cấu hình trong một môi trường và workload cụ thể. Một con số nhanh trên laptop không tự động là cấu hình phù hợp cho production.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt benchmark một phép KDF với benchmark toàn bộ luồng login.
2. Đo riêng hash, verify, rehash và dummy verification.
3. Thu thập latency percentile, throughput, CPU, RAM, queue và error rate.
4. Thiết kế phép đo có warm-up, nhiều lần lặp và dữ liệu synthetic.
5. So sánh Argon2id, bcrypt, scrypt và PBKDF2 theo đúng parameters.
6. Ước lượng RAM/CPU khi có nhiều KDF chạy đồng thời.
7. Chọn work factor dựa trên threat model, SLO và giới hạn tài nguyên.
8. Phát hiện bottleneck, queue saturation và KDF denial-of-service.
9. Lập kế hoạch benchmark cho migration và legacy hashes.
10. Ghi lại kết quả đủ để tái lập, review và cập nhật profile sau này.

## 2. Benchmark không phải cuộc thi tìm thuật toán nhanh nhất

Password hashing có mục tiêu làm cho việc thử password trở nên tốn kém. Vì vậy, thuật toán nhanh nhất không mặc nhiên là lựa chọn tốt nhất.

Một benchmark chỉ có ý nghĩa khi so sánh các cấu hình đáp ứng cùng yêu cầu bảo mật. Ví dụ, giảm iterations của PBKDF2 hoặc giảm memory của Argon2id chỉ để tăng throughput sẽ làm thay đổi mức bảo vệ. Kết quả đó không phải so sánh công bằng giữa các profile được policy chấp nhận.

### 2.1. Ba cấp độ benchmark

| Cấp độ | Đo gì? | Câu hỏi trả lời |
|---|---|---|
| **Primitive / microbenchmark** | Một lần hash hoặc verify qua thư viện KDF | Chi phí một phép tính là bao nhiêu? |
| **Service / capacity benchmark** | API login với concurrency, DB, queue, rate limit và session flow | Hệ thống chịu được tải bao nhiêu? |
| **Operational benchmark** | Rehash, migration, autoscaling, failover, peak traffic | Vận hành và nâng cấp có an toàn không? |

Không thay thế cấp độ này bằng cấp độ khác. Một primitive benchmark tốt không phát hiện queue, connection pool, rate limiter hoặc session service đang là bottleneck.

### 2.2. Tách các operation

Đo riêng:

- **Hash:** tạo verifier mới khi signup hoặc password change.
- **Verify:** kiểm tra password ứng viên với encoded hash đã lưu.
- **Rehash:** verify thành công rồi tạo verifier bằng profile mới.
- **Dummy verify:** thực hiện KDF cho nhánh không tìm thấy account để giảm timing enumeration.
- **Malformed-record handling:** parse và reject record không hợp lệ trước khi chạy KDF.
- **End-to-end login:** lookup account, KDF, MFA/session và response.

Hash và verify thường có chi phí gần nhau với một số thư viện, nhưng không nên giả định chúng luôn bằng nhau. Rehash có thể thực hiện hai phép KDF trong một request; dummy verify cũng tiêu tốn capacity dù kết quả không được dùng để xác thực.

## 3. Hiểu các thuật toán và tham số cần đo

### 3.1. Argon2id

Argon2id là password KDF memory-hard, kết hợp các đặc tính của Argon2i và Argon2d. Những tham số quan trọng:

- **Memory cost (m):** lượng RAM KDF yêu cầu, thường biểu diễn bằng KiB trong thư viện.
- **Time cost (t):** số pass/vòng xử lý theo định nghĩa implementation.
- **Parallelism (p):** mức lane/parallelism của thuật toán.
- **Output length:** độ dài kết quả dẫn xuất.
- **Version:** phiên bản định dạng/thuật toán được encoded record ghi lại.

Benchmark phải đo memory peak và khả năng chạy đồng thời, không chỉ thời gian đơn lẻ. Hai profile có latency gần nhau nhưng memory cost khác nhau có thể tạo capacity khác biệt rất lớn.

### 3.2. bcrypt

bcrypt dùng cost factor điều khiển số vòng tính toán theo cơ chế tăng theo hàm mũ. Các điểm cần đo:

- Hash và verify latency ở từng cost.
- CPU time và throughput dưới concurrency.
- Hành vi của thư viện với input dài.
- Tương thích variant/format và runtime.

Nhiều implementation bcrypt có giới hạn đầu vào 72 byte hoặc có hành vi riêng với input dài. Benchmark phải dùng password synthetic có encoding/byte length xác định và test boundary theo phiên bản thư viện.

### 3.3. scrypt

scrypt là KDF memory-hard. Các tham số chính:

- **N:** cost parameter thường là lũy thừa hai theo API.
- **r:** block size parameter.
- **p:** parallelization parameter.
- **dkLen:** output length.
- **maxmem:** giới hạn bộ nhớ của API/runtime nếu có.

Bộ nhớ sử dụng phụ thuộc đáng kể vào N và r, ngoài overhead implementation và concurrency. Cần đo RSS/peak memory thực tế; không suy luận capacity chỉ từ thời gian CPU.

### 3.4. PBKDF2-HMAC

PBKDF2 lặp PRF, thường là HMAC với hash function được chọn. Những tham số cần lưu và benchmark:

- PRF/hash function, ví dụ HMAC-SHA-256.
- Iteration count.
- Salt length.
- Output length.
- Version/encoding format.

PBKDF2 chủ yếu tăng chi phí CPU qua iterations, không có memory-hardness như Argon2id/scrypt. Benchmark cần đo throughput CPU và latency khi nhiều verify đồng thời.

### 3.5. Không so sánh bằng tên thuật toán đơn thuần

“Argon2id nhanh hơn bcrypt” không phải kết luận đầy đủ nếu không ghi memory/time/parallelism, bcrypt cost, thư viện, CPU, RAM, runtime và concurrency. Mỗi thuật toán có profile khác nhau; phải so sánh các cấu hình nằm trong phạm vi policy và threat model.

## 4. Chọn chỉ số đo lường

### 4.1. Latency

Latency là thời gian một operation hoàn thành. Ghi:

- **p50 / median:** trải nghiệm ở giữa phân bố.
- **p90 / p95:** phần đuôi có ảnh hưởng đáng kể tới đa số người dùng.
- **p99:** tail latency, thường quan trọng khi hệ thống chịu tải.
- **Min/max:** dùng để quan sát phạm vi, không dùng làm kết luận duy nhất.
- **Mean:** hữu ích khi tính tổng chi phí, nhưng dễ bị outlier chi phối.

Với login, p95/p99 thường có ý nghĩa vận hành hơn một con số average. Một profile có median tốt nhưng p99 tăng mạnh khi concurrency cao có thể làm người dùng thấy login chậm hoặc timeout.

### 4.2. Throughput

Throughput là số operation hoàn thành trong một đơn vị thời gian, thường là verify/second hoặc login/second.

Không đo throughput bằng cách chạy một vòng lặp tuần tự rồi suy ra capacity production. Cần thử ở các mức concurrency và request rate khác nhau, theo dõi queue và error rate.

### 4.3. CPU và memory

Đo:

- CPU utilization và CPU time theo operation.
- RSS/working set của process.
- Peak memory khi KDF chạy.
- Memory pressure, page faults và swap.
- Số worker đang chạy KDF đồng thời.
- Context switching và scheduler contention.

Với Argon2id/scrypt, memory budget có thể giới hạn concurrency trước khi CPU đạt 100%. Nếu container có memory limit, benchmark phải chạy trong đúng giới hạn đó.

### 4.4. Queue và saturation

Ghi:

- Queue depth và queue wait time.
- Worker busy/idle.
- Timeout, rejection, cancellation.
- Rate-limit responses.
- KDF error/resource exhaustion.
- Database lookup và session issuance latency.

Một hệ thống có thể có KDF latency ổn ở tải thấp nhưng queue wait tăng đột ngột khi request rate vượt capacity. Đó là điểm saturation cần xác định.

### 4.5. Bảo mật và correctness

Benchmark chỉ có giá trị nếu operation vẫn đúng:

- Password đúng verify thành công.
- Password sai bị từ chối.
- Salt riêng được tạo và đọc đúng.
- Parameters/profile được parse và giới hạn.
- Malformed record fail closed.
- Không có secret trong output/log.
- Rehash không ghi đè password change đồng thời.

Không đánh đổi correctness hoặc security để có một throughput đẹp hơn.

## 5. Thiết kế benchmark công bằng và có thể tái lập

### 5.1. Cố định môi trường

Ghi rõ:

- CPU model, core count và instruction set nếu có ý nghĩa.
- RAM vật lý và container memory limit.
- OS/kernel, runtime và version.
- Phiên bản thư viện KDF và compiler/build flags.
- CPU governor/power mode và virtualization.
- Số process/worker, thread và concurrency.
- Database/queue/network nếu đo end-to-end.
- Region và khoảng cách network nếu có nhiều dịch vụ.

Không so sánh số đo từ laptop, CI runner và production instance như thể cùng điều kiện.

### 5.2. Cố định dữ liệu và profile

Dùng password synthetic có encoding xác định, salt ngẫu nhiên riêng và record được tạo bằng đúng thư viện đang benchmark. Không dùng password hoặc hash production.

Với từng thuật toán, ghi đầy đủ parameters và output format. Khi đo verify, tạo sẵn encoded record ngoài vùng timing để thời gian tạo fixture không bị cộng vào verify latency.

### 5.3. Warm-up và cold start

Thư viện/native runtime có thể cần warm-up, load code hoặc cấp phát memory lần đầu. Thu một số lần warm-up riêng, sau đó mới bắt đầu phép đo ổn định.

Nếu cold start là một phần SLO, đo và báo cáo nó như một scenario riêng. Không bỏ qua cold start rồi tuyên bố benchmark phản ánh mọi request.

### 5.4. Lặp lại và thứ tự thử

- Chạy nhiều vòng độc lập.
- Xen kẽ thứ tự profile để giảm bias do nhiệt độ/cache/tải.
- Tránh chạy mọi phép đo của một thuật toán trước rồi mới đo thuật toán khác nếu máy có drift.
- Giữ cùng số lượng mẫu và điều kiện tải.
- Báo cáo phân bố, median/percentile và khoảng tin cậy khi cần.
- Ghi lại outlier và nguyên nhân có thể có; không tùy tiện xóa mẫu xấu.

### 5.5. Tách hash setup khỏi thời gian verify

Ví dụ: tạo 1.000 encoded hashes trước khi đo verify. Sau đó benchmark verify trên các record đã tạo. Nếu tạo hash ngay trong vòng đo verify, kết quả sẽ không còn là verify-only benchmark.

## 6. Ma trận so sánh KDF

| Thuật toán | Trọng tâm chi phí | Chỉ số cần chú ý | Rủi ro capacity nổi bật |
|---|---|---|---|
| **Argon2id** | Memory + time + parallelism | Latency, peak RAM, concurrent workers | RAM/queue saturation |
| **bcrypt** | CPU cost theo rounds | Latency theo cost, CPU throughput | CPU saturation, input length semantics |
| **scrypt** | Memory + CPU qua N/r/p | Peak RAM, latency, maxmem | RAM và memory pressure |
| **PBKDF2-HMAC** | CPU iterations | CPU time, throughput, latency | CPU saturation ở concurrency cao |

Bảng này mô tả đặc tính chung, không phải xếp hạng bảo mật tuyệt đối. Cần dùng implementation được bảo trì và profile được policy chấp nhận.

### 6.1. Chọn candidate profile

Lập bảng candidate trước khi chạy:

| Candidate | KDF | Parameters cần ghi | Mục đích |
|---|---|---|---|
| A | Argon2id | m, t, p, output length, version | Profile mục tiêu |
| B | bcrypt | variant, cost, input handling | Tương thích hệ thống cũ |
| C | scrypt | N, r, p, dkLen, maxmem | Candidate memory-hard |
| D | PBKDF2-HMAC | PRF, iterations, salt length, dkLen | Candidate tương thích policy |
| E | Legacy | Scheme và parameters thực tế | Đo chi phí xác minh dữ liệu cũ |

Không tự chọn một candidate yếu chỉ để làm baseline “rất nhanh” rồi dùng nó làm lựa chọn production. Nếu cần baseline, ghi rõ nó chỉ là số đo tham chiếu, không được phép lưu credential mới.

## 7. Quy trình benchmark từng bước

### 7.1. Bước 1 — xác định mục tiêu và giới hạn

Ghi SLO login, peak request rate, concurrency dự kiến, memory budget, CPU budget, timeout và yêu cầu security policy. Đặt tiêu chí thành công trước khi chạy.

Ví dụ mục tiêu có thể là: p95 login không vượt SLO ở peak traffic, KDF worker không vượt memory budget, queue ổn định và profile đáp ứng baseline bảo mật nội bộ. Không áp dụng một con số latency phổ quát cho mọi hệ thống.

### 7.2. Bước 2 — tạo fixtures synthetic

Tạo một bộ record synthetic cho mỗi candidate profile. Lưu fixture trong memory hoặc test storage, không ghi password/hash vào console hoặc artifact. Xác minh fixture đúng trước khi benchmark.

### 7.3. Bước 3 — đo một operation

Đo hash và verify tách biệt. Dùng timer monotonic độ phân giải cao. Chạy warm-up, thu đủ mẫu, tính percentile và ghi error count.

### 7.4. Bước 4 — tăng concurrency

Thử các mức concurrency tăng dần, ví dụ 1, 2, 4, 8, 16 worker nếu phù hợp với máy. Không coi các mức này là khuyến nghị cố định. Ghi throughput, latency, RAM và queue ở từng mức.

### 7.5. Bước 5 — kiểm tra tải bền vững

Giữ tải trong khoảng thời gian đủ để quan sát memory growth, garbage collection, CPU throttling, queue accumulation và autoscaling. Một burst ngắn có thể bỏ qua vấn đề xuất hiện sau vài phút.

### 7.6. Bước 6 — kiểm tra overload và recovery

Tăng tải có kiểm soát đến gần saturation, sau đó giảm về mức bình thường. Quan sát hệ thống có drain queue, phục hồi latency và giải phóng memory hay không. Không dùng benchmark này để gây DoS production.

### 7.7. Bước 7 — tổng hợp và quyết định

So sánh với tiêu chí đã đặt. Chọn profile đáp ứng policy bảo mật, SLO và capacity, ghi tradeoff, owner, ngày benchmark và điều kiện cần chạy lại.

## 8. Quy trình đo lường và luồng dữ liệu

~~~mermaid
flowchart TD
    A["Chọn threat model + SLO"]
    B["Chọn KDF/profile candidates"]
    C["Tạo synthetic password/hash fixtures"]
    D["Warm-up"]
    E["Microbenchmark hash / verify"]
    F["Load test concurrency"]
    G["Đo latency, CPU, RAM, queue, errors"]
    H["So sánh với security/capacity limits"]
    I{"Đạt policy và SLO?"}
    J["Chọn profile + ghi version"]
    K["Điều chỉnh candidate / capacity"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -- "Có" --> J
    I -- "Chưa" --> K --> B
~~~

### 8.1. Ghi nhận kết quả

Một dòng kết quả nên có:

- KDF và profile ID.
- Parameters đầy đủ.
- Operation (hash/verify/rehash).
- Environment/build/library version.
- Concurrency và request rate.
- Số sample và warm-up policy.
- p50/p95/p99, throughput.
- CPU, RSS/peak RAM và queue wait.
- Error/timeout/rejection count.
- Correctness test result.

Không lưu password, raw salt/digest hoặc full encoded hash vào báo cáo benchmark.

## 9. Ví dụ harness Python cho latency đơn lẻ

Ví dụ dưới đây là khung đo một callable đã được chuẩn bị sẵn. Hàm operation phải thực hiện đúng một loại công việc, chẳng hạn verify một encoded record synthetic. Đây không phải benchmark production và không tự chọn profile an toàn.

~~~python
import statistics
import time

def percentile(sorted_values, q):
    if not sorted_values:
        raise ValueError("No samples")
    index = round((len(sorted_values) - 1) * q)
    return sorted_values[index]

def benchmark_operation(operation, warmup=10, samples=100):
    for _ in range(warmup):
        operation()

    durations_ms = []
    errors = 0

    for _ in range(samples):
        start = time.perf_counter_ns()
        try:
            operation()
        except Exception:
            errors += 1
        finally:
            elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
            durations_ms.append(elapsed_ms)

    ordered = sorted(durations_ms)
    return {
        "samples": len(ordered),
        "errors": errors,
        "median_ms": statistics.median(ordered),
        "p95_ms": percentile(ordered, 0.95),
        "p99_ms": percentile(ordered, 0.99),
    }
~~~

### 9.1. Cách sử dụng đúng

- Tạo encoded hash synthetic trước khi gọi benchmark.
- Dùng password đúng cho verify success scenario; đo wrong-password scenario riêng nếu cần.
- Không tạo salt/hash mới bên trong verify operation.
- Không in exception message hoặc encoded record.
- Chạy benchmark riêng cho từng profile và operation.
- Lưu kết quả aggregate, không lưu dữ liệu đầu vào.

Khung code trên đo wall-clock latency của callable. Nó chưa đo CPU/RAM, throughput concurrency, queue hoặc network. Không dùng kết quả này thay cho load test.

### 9.2. Chuẩn bị operation riêng cho từng thư viện

Các đoạn dưới đây minh họa cách tạo hai callable riêng: một callable hash và một callable verify. Dùng profile đã được phê duyệt hoặc profile test riêng cho harness; không lấy các giá trị minh họa làm khuyến nghị production.

**Argon2id — thư viện argon2-cffi:**

~~~python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

password = "synthetic-password-for-benchmark"
ph = PasswordHasher(
    time_cost=APPROVED_TIME_COST,
    memory_cost=APPROVED_MEMORY_KIB,
    parallelism=APPROVED_PARALLELISM,
)
argon_record = ph.hash(password)  # tạo fixture trước khi đo verify

def argon_hash_operation():
    return ph.hash(password)

def argon_verify_operation():
    try:
        return ph.verify(argon_record, password)
    except VerifyMismatchError:
        return False
~~~

**bcrypt — tạo fixture và verify riêng:**

~~~python
import bcrypt

password_bytes = b"synthetic-password-for-benchmark"
bcrypt_record = bcrypt.hashpw(
    password_bytes,
    bcrypt.gensalt(rounds=APPROVED_BCRYPT_COST),
)

def bcrypt_hash_operation():
    fresh_salt = bcrypt.gensalt(rounds=APPROVED_BCRYPT_COST)
    return bcrypt.hashpw(password_bytes, fresh_salt)

def bcrypt_verify_operation():
    return bcrypt.checkpw(password_bytes, bcrypt_record)
~~~

**scrypt — lưu salt và parameters cùng digest:**

~~~python
import hashlib
import hmac
import secrets

password_bytes = b"synthetic-password-for-benchmark"
scrypt_salt = secrets.token_bytes(16)

def scrypt_derive(salt):
    return hashlib.scrypt(
        password_bytes,
        salt=salt,
        n=APPROVED_SCRYPT_N,
        r=APPROVED_SCRYPT_R,
        p=APPROVED_SCRYPT_P,
        dklen=APPROVED_SCRYPT_DKLEN,
        maxmem=APPROVED_SCRYPT_MAXMEM,
    )

scrypt_digest = scrypt_derive(scrypt_salt)

def scrypt_hash_operation():
    fresh_salt = secrets.token_bytes(16)
    return scrypt_derive(fresh_salt)

def scrypt_verify_operation():
    candidate = scrypt_derive(scrypt_salt)
    return hmac.compare_digest(candidate, scrypt_digest)
~~~

**PBKDF2-HMAC — cố định PRF/iterations trong fixture:**

~~~python
import hashlib
import hmac
import secrets

password_bytes = b"synthetic-password-for-benchmark"
pbkdf2_salt = secrets.token_bytes(16)

def pbkdf2_derive(salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        salt,
        APPROVED_PBKDF2_ITERATIONS,
        dklen=APPROVED_PBKDF2_DKLEN,
    )

pbkdf2_digest = pbkdf2_derive(pbkdf2_salt)

def pbkdf2_hash_operation():
    fresh_salt = secrets.token_bytes(16)
    return pbkdf2_derive(fresh_salt)

def pbkdf2_verify_operation():
    candidate = pbkdf2_derive(pbkdf2_salt)
    return hmac.compare_digest(candidate, pbkdf2_digest)
~~~

### 9.3. Giới hạn của các adapter minh họa

- Các hằng APPROVED_* là placeholder; lấy parameters từ profile đã được security review và ghi rõ trong báo cáo.
- Ví dụ scrypt/PBKDF2 minh họa primitive, không định nghĩa format lưu trữ production. Ứng dụng phải serialize scheme, version, salt, PRF/parameters và digest bằng một format có version.
- Verify ở production nên dùng password-hashing adapter đã được kiểm thử, parser giới hạn parameters và API chính thức nếu thư viện cung cấp.
- Hash operation tạo salt mới mỗi lần; verify operation dùng fixture có salt cố định đã chuẩn bị trước.
- Đo hash và verify thành hai lượt riêng. Không so sánh raw digest giữa các thuật toán hoặc in encoded record ra console.
- Với Argon2id/bcrypt, fixture phải được tạo trước vùng đo verify. Với scrypt/PBKDF2, phần derive và compare trong verify callable mô phỏng công việc xác minh; cần kiểm thử adapter production riêng.
- Nếu muốn đo wrong-password verify, tạo callable riêng và chuẩn hóa mismatch theo API thư viện; không để exception handling chi phối phép đo thành công.
- Không benchmark với password, hash hoặc salt lấy từ database production.

## 10. Ví dụ load test concurrency ở cấp ứng dụng

Có thể dùng load-testing tool phù hợp hoặc harness nội bộ để gửi request đến staging. Mô hình đơn giản:

~~~text
for concurrency in approved_levels:
    start N workers
    each worker:
        send login request with synthetic account
        record status, latency and outcome
    wait until test window completes
    collect:
        requests_per_second
        p50 / p95 / p99
        queue_wait
        CPU / RSS
        timeout / 429 / 5xx
    stop workers and verify system recovers
~~~

### 10.1. Những scenario nên tách

1. Login success với một KDF profile.
2. Login failure với password sai.
3. Unknown account đi qua dummy KDF.
4. Legacy account cần verify profile cũ.
5. Login thành công rồi rehash profile mới.
6. MFA/session issuance sau KDF.
7. Rate-limited request không chạy KDF nếu policy thiết kế như vậy.
8. Credential store chậm hoặc unavailable.

Không trộn tất cả scenario thành một con số “login throughput” mà không biết tỷ trọng. Workload thực tế cần có tỷ trọng request gần với production nhưng chỉ dùng fixture synthetic.

## 11. Calibrate work factor theo mục tiêu bảo mật và SLO

Work factor không phải tham số để tối ưu latency đến mức thấp nhất. Nó là một phần của defense against offline guessing. Hãy bắt đầu từ baseline bảo mật được tổ chức chấp thuận, sau đó benchmark để xác định hệ thống có thể vận hành profile đó ở tải dự kiến hay không.

### 11.1. Quy trình lựa chọn

1. Xác định password KDF được phép và baseline parameters hiện hành.
2. Chọn vài candidate nằm trong policy hoặc lộ trình được review.
3. Benchmark trên loại máy và memory limit production.
4. Đo verify p50/p95/p99 ở tải thấp và peak.
5. Đo concurrency tối đa trước khi queue/RAM/CPU vượt guardrail.
6. Chọn profile đạt SLO với headroom vận hành.
7. Ghi profile ID/version để credential mới dùng thống nhất.
8. Lập lịch benchmark lại khi đổi phần cứng, runtime, thư viện hoặc tải.

### 11.2. Không hạ cost chỉ để chữa quá tải

Nếu Argon2id gây quá tải, trước hết kiểm tra queue, concurrency, worker count, autoscaling, request rate và memory limit. Có thể tăng capacity hoặc điều chỉnh kiến trúc. Hạ memory/time cost làm giảm chi phí đoán offline và cần security review, không nên là phản ứng tự động của autoscaler.

### 11.3. Không tăng cost mà không đo tail latency

Tăng cost có thể cải thiện khả năng chống guessing nhưng cũng tăng p95/p99 và RAM. Đặt guardrail cho cả security baseline lẫn login SLO. Rehash hàng loạt cần chạy theo batch, giới hạn concurrency và không tranh worker với login interactive.

## 12. Ước lượng capacity cho KDF

### 12.1. CPU budget

Một ước lượng thô cho CPU cần thiết:

\[
\text{CPU cores consumed} \approx
\text{verify operations per second} \times
\text{CPU seconds per verify}
\]

Ví dụ giả định: nếu tải cần 40 verify/giây và mỗi verify tiêu thụ 0,05 CPU-second, lượng công việc tương đương khoảng 2 core CPU trước khi cộng overhead và headroom. Đây chỉ là phép tính lập kế hoạch; throughput thực tế phụ thuộc scheduling, parallelism, contention và runtime.

### 12.2. Memory budget

Với memory-hard KDF, ước lượng ban đầu:

\[
\text{KDF memory} \approx
\text{active KDF workers} \times
\text{memory per operation}
\]

Cộng thêm memory của application, database client, queue, runtime và operating system. Memory cost của Argon2id thường được cấu hình theo KiB; scrypt phụ thuộc N/r và overhead. Dùng RSS/peak memory thực tế để xác nhận.

### 12.3. Worker pool và backpressure

Giới hạn số KDF chạy đồng thời theo CPU/RAM budget. Dùng bounded queue, deadline, cancellation phù hợp và backpressure. Không tạo một thread/process cho mỗi request không giới hạn.

Nếu queue đầy, hệ thống cần từ chối hoặc trì hoãn có kiểm soát theo policy. Không bỏ verify, không tự dùng cost thấp hơn và không cấp session khi KDF chưa hoàn tất.

### 12.4. Rehash capacity

Khi login thành công với legacy profile, rehash có thể cần thêm một phép KDF. Có thể:

- Thực hiện rehash đồng bộ khi latency budget cho phép.
- Đưa rehash vào queue riêng có giới hạn sau khi xác thực, nếu thiết kế lưu credential đảm bảo an toàn.
- Hoãn rehash khi capacity thấp và thử lại ở lần đăng nhập sau.
- Yêu cầu reset có kiểm soát cho profile quá yếu.

Không để rehash background chiếm hết memory/CPU dành cho login bình thường. Cập nhật record bằng compare-and-swap/version để tránh ghi đè password change.

## 13. Benchmark memory-hard KDF dưới tải đồng thời

Argon2id và scrypt cần quan sát memory chặt chẽ. Một cấu hình chạy tốt với một worker có thể thất bại khi 20 request đồng thời.

Đo ở các mức concurrency tăng dần và ghi:

- RSS và peak RSS.
- Container memory working set/limit.
- Allocation failures và OOM events.
- Swap/page faults.
- Queue depth/wait.
- CPU utilization/throttling.
- KDF latency p95/p99.

### 13.1. Tránh oversubscription

Nếu mỗi operation cần lượng RAM đáng kể, số worker không thể chỉ dựa vào số CPU core. Một server 8 core không có nghĩa chạy đồng thời 8 hoặc 32 Argon2id operations luôn an toàn.

Parallelism bên trong KDF và concurrency ở tầng request là hai khái niệm khác nhau. Tăng cả hai cùng lúc có thể gây oversubscription. Benchmark ma trận combinations có giới hạn thay vì mặc định mỗi request được dùng toàn bộ CPU.

### 13.2. Kiểm tra container limit thật

Benchmark trên máy host với RAM lớn không đại diện cho container production có memory limit thấp. Cần chạy trong cùng cgroup/container limits, worker configuration và runtime flags.

## 14. Đánh giá từng thuật toán trong workload thực tế

### 14.1. Argon2id

Đo ma trận memory/time/parallelism được policy cho phép. Quan sát latency và memory peak theo concurrency. Argon2id thường là lựa chọn ưu tiên cho hệ thống mới khi có thư viện tốt, nhưng profile cụ thể phải được benchmark và review.

Không chọn memory cost cao nhất mà máy có thể chạy một lần. Cần đủ headroom cho peak login, dummy verification, rehash và các service khác.

### 14.2. bcrypt

Đo các cost được chấp thuận và quan sát mức tăng latency/CPU khi cost tăng. Cost tăng theo hàm mũ nên thay đổi một đơn vị có thể tạo khác biệt lớn. Kiểm tra behavior input byte length và variant trong thư viện.

bcrypt có thể hữu ích cho tương thích legacy. Không dùng benchmark đơn lẻ để quyết định chuyển đổi nếu còn vấn đề format, password dài hoặc phiên bản implementation.

### 14.3. scrypt

Đo N/r/p cùng maxmem. Không chỉ ghi throughput; cần ghi memory peak và số worker an toàn. Nếu runtime/API có giới hạn memory mặc định, ghi rõ để kết quả tái lập.

### 14.4. PBKDF2-HMAC

Đo iterations, PRF và output length. PBKDF2 có thể phù hợp với môi trường cần tương thích hoặc profile được yêu cầu, nhưng thiếu memory-hardness. Không tăng iterations tùy ý mà không tính CPU capacity và DoS.

### 14.5. Đánh giá migration, không chỉ fresh hash

Nếu hệ thống đã có bcrypt hoặc PBKDF2, benchmark verify legacy record thực tế (synthetic fixtures mô phỏng format/profile) và đường rehash sang profile mới. Một hệ thống hỗ trợ nhiều profile có thể có latency phân tán; cần inventory profile distribution.

## 15. Benchmark chống denial-of-service

Password KDF vốn tiêu tốn tài nguyên; attacker có thể cố buộc server chạy nhiều verify. Kiểm tra:

- Rate limit trước KDF theo nhiều chiều.
- Bounded KDF worker pool và queue.
- Input length limit trước KDF.
- Hash record parser giới hạn algorithm và parameters.
- Reject cost ngoài policy trước khi cấp tài nguyên.
- Timeout/deadline và cancellation semantics.
- Load shedding khi queue đầy.
- Dummy KDF không thể bị kích hoạt vô hạn ngoài quota.
- Autoscaling không gây chi phí hoặc memory storm.

### 15.1. Record parameters là input không đáng tin

Nếu attacker có thể sửa database hoặc đưa encoded hash qua một đường API, parameters cực lớn có thể khiến verify tốn RAM/CPU bất thường. Parse và validate scheme, version, cost, salt length, output length trước khi gọi KDF. Không để client chọn thuật toán hoặc cost.

### 15.2. Kiểm tra overload có kiểm soát

Dùng staging với quota và ramp-up theo từng bước. Dừng khi vượt guardrail về error rate, memory, latency hoặc queue. Không thực hiện flood test trên production nếu chưa có kế hoạch được phê duyệt.

## 16. Benchmark end-to-end login

Một login request có nhiều thành phần:

~~~mermaid
flowchart LR
    A["HTTP request"]
    B["Rate limit"]
    C["Account lookup"]
    D["KDF verify"]
    E["MFA challenge"]
    F["Session/token"]
    G["Response"]
    A --> B --> C --> D --> E --> F --> G
~~~

Đo span/duration của từng phase bằng telemetry không chứa secret. Tổng latency có thể là:

\[
T_{\text{login}} =
T_{\text{network}} +
T_{\text{rate-limit}} +
T_{\text{lookup}} +
T_{\text{KDF}} +
T_{\text{MFA}} +
T_{\text{session}} +
T_{\text{response}}
\]

Công thức chỉ là mô hình phân rã. Các phase có thể overlap hoặc được cache tùy kiến trúc. Đo thực tế thay vì cộng các percentile riêng lẻ để suy ra percentile tổng.

### 16.1. Phân biệt KDF latency và request latency

Nếu login chậm, đừng mặc định KDF là nguyên nhân. DB pool, network, MFA provider, session signing hoặc queue cũng có thể chi phối. Đo riêng phase durations và correlation ID độc lập.

### 16.2. Dummy verify cũng thuộc capacity

Nếu unknown account chạy dummy KDF để giảm account enumeration, benchmark phải tính cả lưu lượng đó. Khi bị enumeration attempts hoặc credential stuffing, dummy verify có thể làm tăng KDF load. Rate limiting và worker budget cần bao phủ cả existing và unknown candidates.

## 17. Kết quả benchmark và quyết định profile

Một báo cáo hữu ích nên có:

| Trường | Nội dung |
|---|---|
| Benchmark ID | Mã lần đo |
| Date/build | Ngày, commit/release và build |
| Hardware | CPU, RAM, container limit |
| Runtime/library | OS, runtime, KDF library/version |
| KDF profile | Scheme, version và mọi parameters |
| Operation | Hash, verify, rehash, dummy verify hoặc end-to-end |
| Load | Concurrency, request rate, test duration |
| Latency | p50/p95/p99 |
| Capacity | Throughput, worker count, queue |
| Resources | CPU, RSS/peak RAM, throttling |
| Reliability | Error, timeout, OOM, rejected requests |
| Security gate | Profile có nằm trong policy được duyệt không? |
| Decision | Chọn, loại hoặc cần đo lại; lý do và owner |

Không đưa password, encoded hash, salt, digest, pepper hoặc token vào báo cáo. Nếu cần tham chiếu record, dùng fixture ID không chứa credential.

### 17.1. Ví dụ bảng kết quả minh họa

Các số dưới đây **hoàn toàn giả định**, chỉ minh họa cách đọc báo cáo, không phải khuyến nghị cost hay mục tiêu production:

| Candidate | Verify p50 | Verify p95 | Peak memory/worker | Throughput ở concurrency test | Kết luận mẫu |
|---|---:|---:|---:|---:|---|
| Argon2id profile A | 90 ms | 125 ms | 64 MiB | 42/s | Đạt SLO trong fixture |
| bcrypt profile B | 105 ms | 150 ms | 4 MiB | 37/s | Dễ tương thích legacy |
| scrypt profile C | 110 ms | 170 ms | 96 MiB | 30/s | RAM giới hạn worker |
| PBKDF2 profile D | 95 ms | 140 ms | 2 MiB | 39/s | CPU cao, ít memory |

Không suy ra thuật toán nào an toàn nhất từ bảng giả định. Security properties, implementation, profile và threat model vẫn phải được đánh giá riêng.

### 17.2. Tiêu chí quyết định

Chọn profile khi đồng thời:

- Được policy/security review chấp nhận.
- Đạt latency SLO ở peak traffic.
- RAM/CPU còn headroom.
- Queue và error rate ổn định.
- Có thể phục vụ dummy verify và rehash.
- Có kế hoạch migration legacy.
- Có observability không chứa secret.
- Có profile ID/version và owner chịu trách nhiệm.

## 18. Những sai lầm thường gặp khi benchmark

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ đo một lần | Kết quả bị nhiễu | Warm-up, nhiều mẫu, nhiều vòng |
| Chỉ báo average | Che khuất tail latency | Báo p50/p95/p99 |
| Đo hash nhưng gọi là verify | Sai operation | Tách hash/verify/rehash |
| Tạo fixture trong vòng đo verify | Latency bị cộng lẫn | Tạo record trước |
| So profile khác policy | Benchmark không công bằng | Chỉ so candidate được chấp thuận |
| Không ghi parameters | Không tái lập được | Ghi toàn bộ m/t/p, cost, N/r/p, iterations |
| Không đo RAM | Bỏ qua giới hạn memory-hard KDF | Đo RSS/peak và concurrency |
| Chỉ đo một worker | Bỏ sót queue/oversubscription | Load test nhiều mức concurrency |
| Benchmark trên laptop | Không đại diện production | Dùng staging/instance tương đương |
| Chạy profile yếu nhất để có throughput đẹp | Hạ bảo vệ offline guessing | Security baseline trước, benchmark sau |
| Bỏ qua legacy profiles | Không thấy latency cohort | Inventory và test từng profile |
| Rehash không giới hạn | Cạnh tranh login và OOM | Batch, bounded queue |
| Ghi full hash vào log | Tạo thêm credential store | Aggregate metrics, fixture ID |
| Flood production | Gây outage thật | Staging/quota/approval |
| Dùng một con số làm chuẩn mãi mãi | Phần cứng/tải thay đổi | Benchmark lại có lịch và trigger |

## 19. CI, performance regression và lịch benchmark

### 19.1. CI không phải nơi duy nhất benchmark

CI runner thường biến động về CPU sharing, memory, virtualization và background load. Dùng CI cho correctness tests, config validation và regression signal nhẹ. Performance baseline có ý nghĩa nên chạy trên dedicated runner hoặc staging instance có cấu hình được ghi lại.

### 19.2. Tách performance test khỏi unit test

Không chạy benchmark KDF nặng trong mọi unit-test invocation. Có thể có:

- Unit test xác minh profile ID/parameters.
- Integration test xác minh hash/verify correctness.
- Performance suite riêng theo lịch hoặc trước release lớn.
- Capacity test khi thay phần cứng/runtime/library.
- Security review khi thay thuật toán hoặc giảm cost.

### 19.3. Trigger chạy lại benchmark

Chạy lại khi:

- Đổi KDF library/version hoặc runtime.
- Thay CPU/RAM/container limits.
- Tăng peak login traffic hoặc concurrency.
- Thay rate limiter, queue, database hoặc MFA dependency.
- Thêm dummy verification hoặc đổi account-enumeration mitigation.
- Bắt đầu migration/rehash legacy quy mô lớn.
- SLO hoặc threat model thay đổi.

Không tự động giảm work factor chỉ vì benchmark regression. Mở incident/performance review và đánh giá capacity, implementation, rollout trước.

## 20. Checklist benchmark trước khi chốt profile

### 20.1. Phạm vi và dữ liệu

- [ ] Mục tiêu benchmark và threat model được ghi rõ.
- [ ] Dùng password/account/hash synthetic.
- [ ] Đo riêng hash, verify, rehash, dummy verify và end-to-end login.
- [ ] Candidate profiles nằm trong policy hoặc có security approval.
- [ ] Ghi đầy đủ KDF parameters, library/version và output format.

### 20.2. Môi trường và phương pháp

- [ ] CPU, RAM, OS, runtime và container limits được ghi.
- [ ] Có warm-up/cold-start scenario rõ.
- [ ] Nhiều mẫu và nhiều vòng chạy.
- [ ] Thứ tự profile được xen kẽ để giảm drift.
- [ ] Báo p50/p95/p99 và throughput.
- [ ] Đo CPU, RSS/peak memory, queue wait và error rate.
- [ ] Có concurrency và sustained-load test.
- [ ] Có overload/recovery test ở staging với guardrail.

### 20.3. Quyết định và vận hành

- [ ] Profile đạt security baseline và login SLO.
- [ ] Có headroom cho peak, dummy KDF và rehash.
- [ ] KDF worker/queue có giới hạn.
- [ ] Cost/parameters từ record được validate trước khi KDF.
- [ ] Có plan migration cho legacy profiles.
- [ ] Báo cáo không chứa password/hash/salt/token/pepper.
- [ ] Có profile ID/version, owner và ngày review tiếp theo.
- [ ] Có trigger benchmark lại khi thay library, hardware hoặc workload.

## 21. Câu hỏi tự kiểm tra

1. Vì sao benchmark password KDF không chỉ tìm thuật toán nhanh nhất?
2. Khác biệt giữa microbenchmark, service capacity benchmark và operational benchmark là gì?
3. Vì sao cần đo hash, verify, rehash và dummy verify riêng?
4. p50, p95 và p99 mô tả những khía cạnh nào của latency?
5. Throughput ở concurrency cao có thể giảm dù single-operation latency ổn định vì sao?
6. Argon2id memory cost, time cost và parallelism ảnh hưởng gì?
7. bcrypt cost factor ảnh hưởng latency theo cách nào?
8. scrypt N/r/p và maxmem cần được ghi nhận ra sao?
9. PBKDF2 cần lưu PRF và iteration count vì sao?
10. Vì sao không thể so sánh hai tên thuật toán mà bỏ qua parameters và phần cứng?
11. Warm-up giúp tránh sai lệch nào?
12. Vì sao cần xen kẽ thứ tự benchmark candidate?
13. Memory-hard KDF có thể bị giới hạn bởi RAM trước CPU thế nào?
14. Cách ước lượng sơ bộ CPU cores consumed từ verify rate và CPU time?
15. Cách ước lượng KDF memory từ active workers và memory mỗi operation?
16. Vì sao container memory limit phải giống production?
17. Vì sao rehash và dummy KDF phải được tính vào capacity?
18. Vì sao không nên hạ cost tự động khi server quá tải?
19. Những kiểm soát nào giúp chống KDF denial-of-service?
20. Vì sao parameters trong encoded record phải được validate trước khi chạy KDF?
21. Vì sao không cộng percentile của từng phase để suy ra percentile tổng login?
22. Một báo cáo benchmark cần lưu metadata nào để tái lập?
23. Vì sao không ghi full encoded hash vào báo cáo?
24. CI runner dùng chung có hạn chế gì cho performance benchmark?
25. Khi nào cần chạy lại benchmark và ai chịu trách nhiệm review profile?

**Ghi nhớ:** **Benchmark password KDF phải cân bằng chi phí đoán offline, trải nghiệm login và capacity của hệ thống.** Đo riêng hash/verify/rehash/dummy verify; ghi p50/p95/p99, throughput, CPU, RAM, queue và lỗi; thử concurrency trên môi trường tương đương production. Argon2id và scrypt cần đặc biệt quan tâm memory, bcrypt và PBKDF2 cần theo dõi CPU cost. Chọn work factor từ baseline bảo mật được duyệt rồi dùng benchmark để xác nhận SLO và headroom. Không hạ cost chỉ để tăng tốc, không benchmark bằng credential thật và không lưu hash/password trong báo cáo.
