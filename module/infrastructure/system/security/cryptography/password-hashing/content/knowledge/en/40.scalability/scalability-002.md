# Memory cost khi đăng nhập: quản lý RAM và khả năng mở rộng của password KDF

## 1. Vì sao memory cost ảnh hưởng trực tiếp đến khả năng mở rộng?

**Memory cost** là lượng bộ nhớ một phép password hashing/key derivation function (KDF) được cấu hình để sử dụng. Với Argon2id và scrypt, chi phí bộ nhớ là một phần quan trọng của thiết kế chống dò đoán ngoại tuyến: mỗi lần thử mật khẩu cần cấp phát và xử lý một vùng nhớ đáng kể. Khi database hash bị lấy cắp, điều này làm việc thử hàng loạt password ứng viên tốn tài nguyên hơn.

Nhưng server cũng phải thực hiện KDF mỗi khi người dùng đăng nhập, đăng ký, đổi mật khẩu, reset password hoặc rehash một credential cũ. Nếu mỗi phép Argon2id cần hàng chục MiB và có hàng trăm request chạy cùng lúc, **tổng RAM có thể tăng lên hàng GiB**. Khi bộ nhớ vượt giới hạn container/VM, hệ điều hành có thể OOM-kill process, khiến đăng nhập lỗi hàng loạt.

Vì vậy, **memory cost khi đăng nhập** là bài toán cân bằng giữa:

- Chi phí bộ nhớ của **một phép KDF**.
- Số phép KDF có thể chạy **đồng thời**.
- RAM thực tế được cấp cho process/container.
- CPU, băng thông bộ nhớ, thread và thời gian chờ.
- Số replica và lưu lượng của toàn hệ thống.
- Khả năng chặn request trước khi chúng tạo tải KDF.

Bài **“Memory cost khi đăng nhập”** thuộc chương **Khả năng mở rộng** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào **ngân sách RAM và cách duy trì khả năng phục vụ khi số lượng đăng nhập tăng**.

### Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích memory cost của Argon2id và scrypt, phân biệt với CPU cost và số request đồng thời.
- Tính ước lượng RAM cho một KDF, một instance và toàn fleet.
- Hiểu vì sao Argon2id m là tổng memory cost của một phép KDF, không nhân thêm với p.
- Thiết kế semaphore, bounded queue, rate limit và admission control trước KDF.
- Đo peak RSS, cgroup memory, CPU throttling, latency và throughput dưới tải.
- Xử lý record cũ bằng tham số KDF đã lưu, không ép writer profile mới lên hash cũ.
- Triển khai thay đổi cost an toàn qua benchmark, canary, rollback và giám sát.

## 2. Memory cost trong các thuật toán password hashing

Không phải thuật toán nào cũng có memory cost cùng cách biểu diễn. Không được lấy một con số của Argon2id rồi áp dụng nguyên xi cho scrypt, bcrypt hoặc PBKDF2.

| Thuật toán | Tham số liên quan | Memory behavior | Điểm cần lưu ý khi scale |
| --- | --- | --- | --- |
| **Argon2id** | m, t, p, version, salt/tag length. | m là memory cost tổng danh nghĩa cho một phép KDF, thường tính bằng KiB. | Tổng RAM tăng theo số KDF job đồng thời; p là số lanes, không phải số request. |
| **scrypt** | N, r, p, salt, output length, giới hạn memory của thư viện. | Memory-hard; vùng nhớ chủ đạo thường liên quan 128 × N × r byte cho một ROMix, cách lên lịch nhiều công việc phụ thuộc implementation. | Cần tính cả p, buffer và maxmem; không giả định peak RSS giống công thức lý thuyết. |
| **bcrypt** | Cost, variant/prefix, salt. | Không có memory-hard cost cấu hình như Argon2id/scrypt; chủ yếu tiêu thụ CPU. | Scale theo CPU và số phép verify đồng thời; kiểm tra giới hạn input của thư viện. |
| **PBKDF2-HMAC** | PRF, iterations, salt, derived-key length. | Chủ yếu CPU, không phải memory-hard KDF. | Tăng iterations làm CPU/time tăng; concurrency vẫn có thể gây cạn CPU. |

**Argon2id thường là lựa chọn ưu tiên cho password storage mới khi thư viện và môi trường hỗ trợ**, nhưng profile phải được benchmark và phê duyệt. scrypt cũng memory-hard; bcrypt và PBKDF2 có thể vẫn cần thiết để verify record legacy hoặc vì ràng buộc tương thích/tuân thủ.

### Argon2id: m, t và p

- m (memory cost) là tổng bộ nhớ mà một phép Argon2id được yêu cầu sử dụng, thường biểu diễn bằng KiB trong thư viện phổ biến và PHC string.
- t (time cost) là số passes; ảnh hưởng thời gian xử lý.
- p (parallelism) là số lanes trong thuật toán; không phải giới hạn số HTTP request.

Ví dụ profile minh họa:

~~~text
scheme = argon2id
version = 19
memory_cost = 65536 KiB
time_cost = 3
parallelism = 1
salt_length = 16 bytes
tag_length = 32 bytes
~~~

65536 KiB tương đương **64 MiB** memory cost danh nghĩa cho một phép KDF. Nó không có nghĩa toàn bộ process chỉ dùng 64 MiB: còn Python/Java/Node runtime, heap, native allocator, TLS, DB pool, thread stack, cache và các tác vụ khác.

### scrypt: N, r, p

scrypt có một mô hình memory-hard khác. Một ước lượng thường dùng cho vùng nhớ chủ đạo của một ROMix là:

\[
\text{Memory}_{\text{ROMix}} \approx 128 \times N \times r \text{ bytes}
\]

Trong đó N là cost parameter, r là block size parameter, p là parallelization parameter. Đây **không phải công thức peak RSS cho mọi thư viện**. Implementation có thể xử lý các ROMix tuần tự hoặc song song, cấp phát thêm buffer và áp dụng maxmem. Hãy đọc tài liệu thư viện và benchmark thực tế.

### bcrypt và PBKDF2

bcrypt và PBKDF2 thường không đặt ra vùng RAM lớn như Argon2id/scrypt. Nhưng điều đó **không có nghĩa có thể chạy số lượng không giới hạn**. Một lượng lớn phép bcrypt/PBKDF2 đồng thời vẫn làm cạn CPU, thread pool, request worker và tăng latency toàn ứng dụng.

## 3. Ba tầng ngân sách bộ nhớ

Để thiết kế production, cần tính riêng ba tầng:

1. **Một KDF job:** memory cost và overhead khi một phép hash/verify chạy.
2. **Một instance/container:** tổng KDF jobs đồng thời cộng với memory footprint còn lại của ứng dụng.
3. **Toàn fleet:** số replica nhân với số jobs/instance, cộng các dịch vụ khác dùng cùng node hoặc cùng cluster.

### Công thức ước lượng ban đầu

Với Argon2id:

\[
M_{\text{KDF, instance}} \approx J \times m
\]

Trong đó J là số KDF job đang chạy đồng thời ở một instance và m là memory cost của một phép KDF, đổi sang cùng đơn vị.

Với toàn fleet có R replica đồng nhất:

\[
M_{\text{KDF, fleet}} \approx R \times J \times m
\]

Đây là **memory cost danh nghĩa**, không phải tổng RSS thực tế. Cần cộng headroom và các phần bộ nhớ khác bằng số đo trên runtime thật.

### Ví dụ 1: một instance

Giả sử:

- Argon2id m=65536 KiB = 64 MiB.
- Tối đa 4 KDF jobs cùng chạy.
- Ứng dụng có 350 MiB baseline RSS khi không chạy KDF.
- Phần overhead KDF/native allocator được đo trong staging là 12 MiB/job.

Ước lượng:

\[
M_{\text{KDF}} = 4 \times 64 = 256\ \text{MiB}
\]

\[
M_{\text{total}} \approx 350 + 256 + 4 \times 12
=654\ \text{MiB}
\]

Nếu container limit là 768 MiB, phần dư danh nghĩa chỉ còn khoảng 114 MiB. Đây có thể là headroom quá thấp khi có traffic burst, GC, cache hoặc tác vụ nền. Phải đo peak RSS và cgroup memory trong tải thật.

### Ví dụ 2: toàn fleet

Với 20 replica, mỗi replica tối đa 4 KDF jobs:

\[
20 \times 4 \times 64\ \text{MiB}
=5120\ \text{MiB}
=5\ \text{GiB}
\]

Đây là memory cost danh nghĩa cho 80 phép Argon2id đang chạy. Nó **không có nghĩa phải cấp đúng 5 GiB tổng RAM cho fleet**: mỗi replica có baseline, overhead và giới hạn riêng; scheduler có thể đặt nhiều pod trên một node; một node có thể có nhiều workload khác. Cần capacity plan ở cả pod/container và node.

### Bảng nhanh: memory cost và concurrency

| Memory cost/KDF | Jobs đồng thời | Memory cost danh nghĩa |
| ---: | ---: | ---: |
| 32 MiB | 2 | 64 MiB |
| 64 MiB | 2 | 128 MiB |
| 64 MiB | 4 | 256 MiB |
| 64 MiB | 8 | 512 MiB |
| 128 MiB | 4 | 512 MiB |
| 128 MiB | 8 | 1 GiB |

Bảng chỉ nhân m × jobs; chưa cộng baseline/overhead và không áp dụng trực tiếp cho scrypt, bcrypt hoặc PBKDF2.

## 4. Không nhân Argon2id memory cost với parallelism

Một lỗi thường gặp là thấy Argon2id m=64 MiB, p=4 rồi tính một phép KDF cần 256 MiB. Theo định nghĩa tham số Argon2, m là tổng memory cost; p là số lanes.

| Profile | Memory cost danh nghĩa/một phép KDF | Lanes |
| --- | ---: | ---: |
| m=65536,t=3,p=1 | 64 MiB | 1 |
| m=65536,t=3,p=2 | 64 MiB | 2 |
| m=65536,t=3,p=4 | 64 MiB | 4 |

Tuy nhiên, p vẫn ảnh hưởng cách thuật toán phân chia công việc, thread scheduling, CPU và memory bandwidth. Nếu một thư viện dùng thread cho lanes, tăng p có thể làm áp lực scheduling tăng. **Đừng nhân m × p để tính memory cost cơ bản, nhưng cũng đừng bỏ qua overhead/behavior của implementation.**

Với scrypt, p có ý nghĩa khác và memory behavior phụ thuộc cách thư viện thực thi các công việc ROMix. Không dùng quy tắc Argon2id để suy ra scrypt.

## 5. Vì sao chỉ tăng memory cost có thể làm dịch vụ mất khả dụng?

Password KDF được thiết kế để tốn tài nguyên có chủ đích. Khi đổi profile từ 32 MiB sang 128 MiB, một lần verify có thể dùng lượng memory cost danh nghĩa gấp bốn. Nếu concurrency giữ nguyên, tổng memory demand tăng tương ứng.

Các biểu hiện có thể xảy ra:

- Container bị OOM-kill hoặc restart liên tục.
- Node bị memory pressure, eviction hoặc swap.
- GC pause tăng vì heap và native memory cạnh tranh.
- Request worker bị chiếm lâu, gây nghẽn cả endpoint không dùng KDF.
- p95/p99 login latency tăng.
- Autoscaler tạo thêm replica nhưng mỗi replica lại nhận một phần burst, làm tổng KDF jobs tăng.
- Database connection pool bị giữ lâu trong khi request chờ KDF.
- Hàng đợi request không giới hạn tích tụ password payload trong RAM.

**Memory-hardness giúp chống dò đoán ngoại tuyến, nhưng không tự bảo vệ availability trực tuyến.** Cần rate limit, concurrency admission và capacity planning song song với việc chọn KDF.

## 6. Admission control: giới hạn trước khi chạy KDF

Một kiến trúc cơ bản:

~~~mermaid
flowchart TD
    A["Login request"] --> B["TLS, body limit, input validation"]
    B --> C["Edge/source and account rate limits"]
    C --> D{"Allowed?"}
    D -- "No" --> E["Throttled response"]
    D -- "Yes" --> F["Local KDF semaphore"]
    F --> G{"Slot available?"}
    G -- "No" --> H["Bounded queue or load shedding"]
    G -- "Yes" --> I["Validate credential record/cost"]
    I --> J["Verify password with stored profile"]
    J --> K{"Matched?"}
    K -- "No" --> L["Record safe failure event"]
    K -- "Yes" --> M["Optional rehash within budget"]
    M --> N["MFA and account-state checks"]
    N --> O["Issue session only after policy passes"]
~~~

Thứ tự có thể khác tùy hệ thống, nhưng các nguyên tắc cần giữ:

- Kiểm tra body size và rate limit trước khi chạy KDF.
- Không lấy cost parameters từ client.
- Parse/validate hash record và giới hạn profile trước khi cấp phát RAM.
- Chỉ đưa request vào KDF khi còn slot hoặc queue có giới hạn.
- Không để request chờ vô hạn trong memory.
- Không coi password mismatch, KDF backend error và limiter unavailable là cùng một trạng thái.
- Chỉ cấp session sau khi password, MFA và account policy hoàn tất.

### Semaphore khác rate limit

| Cơ chế | Giới hạn điều gì? | Ví dụ |
| --- | --- | --- |
| Rate limit | Số lần thử trong một khoảng thời gian. | Một account/source chỉ được một số lượt thử theo policy. |
| Semaphore | Số KDF jobs đang chạy đồng thời. | Tối đa 4 phép Argon2id trên một instance. |
| Bounded queue | Số request được phép chờ. | Tối đa 8 job chờ; đầy thì từ chối hoặc retry sau. |
| Global quota | Ngân sách chung qua nhiều replica. | Hạn chế tổng KDF workload toàn fleet. |
| Timeout/deadline | Thời gian chờ tối đa. | Không giữ worker vô hạn khi KDF pool quá tải. |

Rate limit không thay thế semaphore: một account có thể gửi ít request nhưng hàng nghìn account cùng gửi một lượt. Semaphore không thay thế rate limit: một request được xử lý nhanh vẫn có thể cho phép đoán mật khẩu liên tục theo thời gian.

## 7. Ví dụ Python: bounded KDF concurrency

Ví dụ dưới đây minh họa giới hạn số tác vụ Argon2id đồng thời bằng threading.BoundedSemaphore. Nó dùng argon2-cffi; giá trị profile chỉ là minh họa và phải được benchmark/phê duyệt cho hệ thống thật.

~~~python
from threading import BoundedSemaphore
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

# Profile minh họa; không phải giá trị mặc định cho mọi production.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,  # KiB = 64 MiB cho một phép KDF.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

MAX_KDF_JOBS = 4
MAX_WAITING_SECONDS = 0.05
kdf_slots = BoundedSemaphore(MAX_KDF_JOBS)


class KdfCapacityExceeded(Exception):
    pass


def verify_password_with_capacity(stored_phc, candidate_password):
    # Ở ứng dụng thật, validate input length và PHC/cost allowlist
    # trước khi chiếm slot KDF.
    acquired = kdf_slots.acquire(timeout=MAX_WAITING_SECONDS)
    if not acquired:
        raise KdfCapacityExceeded("kdf_capacity_exceeded")

    try:
        return hasher.verify(stored_phc, candidate_password)
    except exceptions.VerifyMismatchError:
        return False
    except (exceptions.InvalidHashError, exceptions.VerificationError):
        # Lỗi record/backend không được coi là password đúng.
        raise
    finally:
        kdf_slots.release()
~~~

### Giới hạn của ví dụ

- Đây là **semaphore trong một process**, không phải limiter toàn fleet. Nếu có 10 replica, tổng số job có thể lên đến 40.
- Semaphore không giới hạn số request đang chờ ở web server. Cần bounded admission/queue trước khi gọi hàm.
- Không log stored_phc hoặc candidate_password.
- Thư viện có thể ném exception khác theo phiên bản/API; production cần phân loại mismatch, malformed record, backend error và resource error rõ ràng.
- Cần test timeout/release slot, cancellation và process restart; không để slot bị giữ sau lỗi.
- KDF memory cost không phải toàn bộ memory footprint. Theo dõi RSS/cgroup thay vì chỉ dựa công thức.
- Đối với bcrypt/PBKDF2, semaphore vẫn hữu ích để giới hạn CPU/worker dù memory cost nhỏ hơn.
- Với scrypt, giới hạn memory theo N,r,p và maxmem của thư viện, không dùng memory_cost Argon2id.

### Một lỗi rất nguy hiểm

~~~python
# SAI: queue vô hạn có thể tích tụ request/password payload.
executor.submit(verify_password_with_capacity, stored_phc, password)

# NÊN: admission control ở trước, bounded queue, từ chối khi đầy.
~~~

Không chỉ KDF đang chạy mới tiêu tốn RAM; request đang chờ cũng giữ body, object, session context và tham chiếu tới dữ liệu. **Queue phải có giới hạn**, và không lưu plaintext password trong hàng đợi phân tán.

## 8. Container và cgroup: giới hạn nào mới là giới hạn thật?

Trong production, memory cost KDF chạy trong process nhưng hệ điều hành thường quản lý theo container/cgroup hoặc job scheduler. Đừng chỉ nhìn RAM vật lý của node.

Cần kiểm tra:

- **Container memory limit:** tổng memory cgroup mà container có thể dùng.
- **Process RSS:** resident memory hiện tại của process.
- **Peak RSS:** mức sử dụng resident memory cao nhất trong khoảng quan sát.
- **Memory working set:** chỉ số do nền tảng cung cấp; cách tính có thể khác.
- **OOM events/restarts:** container bị kernel/runtime giết do vượt giới hạn.
- **CPU quota/throttling:** CPU bị giới hạn có thể làm KDF chậm hơn, khiến request tồn tại lâu và concurrency tăng.
- **Native memory:** thư viện Argon2/scrypt có thể cấp phát ngoài managed heap; heap metric không phản ánh hết.
- **Swap:** không nên dựa vào swap để “bù” memory-hard KDF mà không đánh giá latency, secret handling và policy.

### Minh họa headroom

Giả sử container có memory limit 1 GiB:

| Thành phần | Ngân sách minh họa |
| --- | ---: |
| Runtime, framework, TLS, DB pool và cache baseline | 400 MiB |
| Native/runtime overhead và biến động | 120 MiB |
| Dự phòng cho burst/GC/side work | 100 MiB |
| Còn lại cho KDF memory cost | 404 MiB |

Nếu mỗi KDF có m=64 MiB, ngân sách số phép KDF đồng thời theo phép chia thô là:

\[
\left\lfloor \frac{404}{64} \right\rfloor = 6
\]

Không nên mặc định chọn 6 chỉ vì phép chia cho ra 6. Cần benchmark peak memory, headroom an toàn và CPU. Một giới hạn 4 có thể phù hợp hơn để giữ khoảng trống khi workload thay đổi.

### Đo peak, không chỉ đo trung bình

Memory cost được cấp phát theo từng phép KDF. Nếu quan sát trung bình 2 job nhưng burst có 8 job, peak mới quyết định nguy cơ OOM. Cần ghi nhận:

- KDF jobs in-flight và queue depth.
- Peak RSS/cgroup memory theo instance.
- OOM/restart/eviction.
- CPU throttled time và thời gian KDF.
- Số request bị admission từ chối.
- Sự khác nhau giữa login verify, hash mới và rehash.

## 9. Autoscaling không tự giải quyết memory pressure

Khi login chậm, autoscaler có thể tăng replica. Điều này giúp tăng tổng năng lực nếu node còn tài nguyên, nhưng cũng có thể làm tổng KDF concurrency tăng.

Ví dụ:

- 5 replica × 4 KDF jobs = 20 job.
- Autoscale lên 25 replica × 4 jobs = 100 job.

Với 64 MiB/job, memory cost danh nghĩa tăng từ 1,25 GiB lên 6,25 GiB trên toàn fleet. Nếu node pool không tăng tương ứng, pod có thể tranh RAM, bị evict hoặc tạo node pressure.

### Cần phối hợp ba bộ điều khiển

1. **Autoscaler:** số replica dựa trên request/CPU/queue/SLO.
2. **KDF admission:** giới hạn job trên từng instance và nếu cần giới hạn fleet.
3. **Capacity manager:** số node, RAM/CPU quota và placement của pod.

Nếu chỉ autoscale theo CPU, memory-hard KDF có thể làm RAM cạn trước khi CPU đạt ngưỡng. Nếu chỉ scale theo memory, có thể tăng replica liên tục và tạo thêm tổng KDF jobs mà không có giới hạn toàn hệ thống.

### Hạn mức fleet có thật sự cần không?

Một local semaphore đủ trong nhiều kiến trúc khi mỗi pod có memory limit rõ và cluster có capacity plan. Nhưng nếu toàn fleet có ngân sách KDF tuyệt đối hoặc shared database/KMS bị giới hạn, có thể cần **global admission/quota**.

Distributed semaphore/lease có trade-off:

- Coordinator lỗi có thể làm request bị từ chối.
- Lease hết hạn khi KDF job vẫn chạy có thể vượt hard cap vật lý.
- Coordinator trở thành điểm nóng hoặc single point of failure nếu thiết kế kém.
- Autoscaling và retry có thể làm nhiều worker tranh slot.
- Cần owner token, renew/release có điều kiện và fencing khi tác động tới tài nguyên phía sau.

Dù có global quota, **local semaphore vẫn cần thiết** để bảo vệ memory limit của từng container. Không thể dựa vào coordinator toàn fleet để ngăn một pod tự chạy quá nhiều KDF.

## 10. Giữ nguyên memory cost khi verify hash cũ

Một hash record có thể lưu tham số memory cost đã dùng. Ví dụ PHC Argon2id:

~~~text
$argon2id$v=19$m=32768,t=3,p=1$<salt_base64>$<tag_base64>
~~~

Đây là record minh họa với m=32768 KiB. Nếu writer hiện hành dùng m=65536 KiB, verifier vẫn cần xác minh record cũ theo **tham số đã lưu**. Không tự ghi đè m trong chuỗi hoặc áp profile mới khi verify.

Luồng đúng:

1. Nhận candidate password qua TLS và kiểm tra giới hạn input.
2. Đọc record từ credential store.
3. Validate format, version, salt/tag lengths và KDF parameters bằng allowlist/giới hạn.
4. Chạy verifier theo **tham số record cũ**.
5. Nếu password sai, không rehash.
6. Nếu đúng và profile cần nâng cấp, hash candidate bằng profile writer hiện hành và salt ngẫu nhiên mới.
7. Ghi bằng CAS/optimistic locking để không ghi đè lần password change/reset đồng thời.
8. Tiếp tục MFA và kiểm tra account state trước khi cấp session.

### Không tin tham số KDF vô hạn từ database

Verifier phải dùng thông số lưu trong record để tái tạo phép KDF, nhưng record có thể bị sửa/hỏng hoặc chứa cost cực lớn. Trước khi cấp phát:

- Chỉ chấp nhận scheme/version đã được phép.
- Kiểm tra m,t,p hoặc N,r,p theo allowlist profile lịch sử.
- Giới hạn chiều dài record, salt, tag và encoding.
- Từ chối tham số vượt ngưỡng an toàn của service.
- Không fallback sang SHA-256/MD5 hoặc một KDF rẻ hơn khi verify lỗi.
- Ghi mã lỗi an toàn, không log full PHC string.

## 11. Benchmark profile và concurrency

Không có một memory cost phù hợp mọi máy chủ. Cần benchmark trên **đúng runtime, container limit, CPU quota và workload production-like**.

### Thử nghiệm A/B

Giữ các yếu tố khác ổn định khi so sánh profile:

| Hạng mục | Cần ghi nhận |
| --- | --- |
| CPU | Model, số core, SMT, CPU quota và throttling. |
| RAM | Container limit, baseline RSS, peak RSS, native overhead. |
| KDF | Algorithm, version, m,t,p hoặc N,r,p, thư viện và build. |
| Concurrency | Số KDF jobs đồng thời, worker pool, queue depth. |
| Workload | Login đúng/sai, record legacy, rehash, password change/reset. |
| Latency | p50, p95, p99 cho verify và hash mới. |
| Throughput | Request/s và KDF ops/s dưới tải. |
| Stability | OOM, restart, timeout, queue rejection và DB pool pressure. |

### Ba mức tải nên thử

- **Một job:** latency cơ bản và memory footprint đơn lẻ.
- **Tải thông thường:** nhiều login đúng/sai ở concurrency dự kiến.
- **Burst:** số request tăng đột ngột, kể cả bot gửi nhiều username và mật khẩu sai.

Đo cả **verify cũ + rehash mới**. Một login có thể chạy hai phép KDF nếu record cần nâng cấp; benchmark chỉ verify không phản ánh giai đoạn migration.

### Bảng kết quả mẫu

| Profile | KDF concurrency | p95 verify | p99 verify | Peak RSS | OOM | Throughput |
| --- | ---: | --- | --- | --- | --- | --- |
| Argon2id m=32768,t=3,p=1 | 2 | Cần đo | Cần đo | Cần đo | Cần đo | Cần đo |
| Argon2id m=65536,t=3,p=1 | 2 | Cần đo | Cần đo | Cần đo | Cần đo | Cần đo |
| Argon2id m=65536,t=3,p=1 | 4 | Cần đo | Cần đo | Cần đo | Cần đo | Cần đo |
| Argon2id m=65536,t=3,p=2 | 4 | Cần đo | Cần đo | Cần đo | Cần đo | Cần đo |

Không điền số liệu ước đoán rồi coi là benchmark. Các profile là ứng viên minh họa, phải được security review và đo trên hệ thống thật.

## 12. Rate limit, dummy verification và nguy cơ DoS

Đăng nhập cần rate limit **trước KDF**. Nếu request sai được phép chạy Argon2id vô hạn, attacker có thể làm cạn RAM dù không đoán được password.

Một số hệ thống chạy **dummy verification** cho username không tồn tại để giảm timing account enumeration. Tuy nhiên, dummy KDF cũng tốn RAM/CPU. Nếu không giới hạn theo nguồn/global budget, attacker có thể gửi hàng loạt username ngẫu nhiên và kích hoạt dummy KDF liên tục.

Thiết kế cần:

- Source/global admission ở edge trước KDF.
- Account/identifier throttling để chống phân tán vào một tài khoản.
- KDF semaphore và bounded queue.
- Dummy verifier chỉ khi cần theo threat model, với cùng ngân sách và profile được quản lý.
- Thông báo công khai chung nhưng metric nội bộ phân biệt nhóm lỗi.
- Fail closed khi không thể verify password hoặc kiểm tra MFA; không cấp quyền vì limiter/backend lỗi.

**Rate limit và KDF concurrency là hai lớp khác nhau.** Rate limit hạn số lần thử theo thời gian; semaphore hạn số công việc cùng chạy. Một request có thể hợp lệ theo rate limit nhưng vẫn phải chờ hoặc bị từ chối vì KDF pool đầy.

## 13. Rehash khi đăng nhập và memory cost tăng gấp đôi

Khi nâng memory cost từ profile cũ lên profile mới, một login đúng có thể cần:

1. Verify password với KDF cũ.
2. Hash password vừa xác minh với KDF mới.
3. CAS cập nhật credential record.

Trong khoảng đó, một request có thể cần **hai KDF operations tuần tự**, không nhất thiết cùng lúc. Nếu ứng dụng vô tình chạy verify và rehash đồng thời hoặc giữ cả hai vùng nhớ lâu, peak memory có thể cao hơn dự kiến.

### Kiểm soát rehash

- Đặt rehash trong cùng KDF admission budget hoặc một budget riêng nhưng được cộng vào tổng.
- Không chạy rehash batch từ password hash cũ; không có plaintext thì không thể tạo verifier mới theo cách thông thường.
- Không rehash mỗi lần login nếu profile đã hiện hành.
- Chỉ rehash sau password verify thành công.
- Dùng salt mới và profile writer đã phê duyệt.
- Dùng CAS để không ghi đè password change/reset.
- Không giữ plaintext trong pending MFA, session hoặc queue chờ xử lý.
- Không cấp session đầy đủ chỉ vì rehash đã commit; MFA và account policy vẫn phải hoàn tất.

### Khi verify thành công nhưng rehash không có capacity

Chính sách có thể cho phép **hoãn migration** nếu lỗi chỉ liên quan đến capacity của tác vụ nâng cấp và password/MFA verification vẫn hoàn tất theo policy. Ghi nhận profile còn cũ để retry ở lần sau. Nhưng nếu KDF verifier, KMS/pepper hoặc nguồn dữ liệu không đủ điều kiện xác minh, **không được coi là đăng nhập thành công**.

Phân biệt:
- PASSWORD_MISMATCH: ứng viên không khớp.
- VERIFIER_ERROR: record/backend không thể xác minh.
- KDF_CAPACITY_EXCEEDED: không có tài nguyên để bắt đầu hoặc hoàn thành.
- REHASH_DEFERRED: password đã verify nhưng migration được hoãn theo policy.
- REHASH_COMMITTED: record mới đã được cập nhật thành công.

## 14. Cấu hình production: writer profile và resource budget

Ví dụ YAML dưới đây chỉ minh họa cách liên kết writer profile với ngân sách runtime:

~~~yaml
password_hash:
  writer:
    scheme: argon2id
    version: 19
    memory_cost_kib: 65536
    time_cost: 3
    parallelism: 1
    salt_length_bytes: 16
    tag_length_bytes: 32

  verifier:
    accepted_profiles:
      - argon2id_current
      - argon2id_legacy
      - bcrypt_legacy
      - scrypt_legacy
      - pbkdf2_legacy

kdf_runtime:
  max_inflight_per_instance: 4
  max_waiting_per_instance: 8
  queue_wait_timeout_ms: 50
  reject_when_saturated: true
  reserve_memory_mib: 320

observability:
  record_profile_id: true
  record_full_hash: false
  record_password_input: false
~~~

Các con số 65536, 3, 1, 4, 8, 50 và 320 chỉ là **giá trị minh họa**. Không copy trực tiếp vào production khi chưa đo baseline, peak RSS, native overhead, CPU quota và lưu lượng.

### Startup validation

Ứng dụng cần fail startup/deploy nếu:

- Writer scheme không nằm trong allowlist.
- m, t, p, salt/tag length không khớp profile được phê duyệt.
- max_inflight hoặc queue limit không hợp lệ.
- Tổng memory budget không có headroom theo capacity policy.
- Profile legacy chưa có verifier hoặc không còn được phép.
- Production bật test bypass, fast hash hoặc logging request body.
- Mỗi region đang dùng writer policy khác nhau ngoài rollout có chủ đích.

Không tự động đổi cost xuống mức thấp hơn khi biến môi trường thiếu. **Thiếu cấu hình bảo mật phải được phát hiện**, không được che bằng default yếu.

## 15. Cảnh báo khi scale-out và multi-tenant

Một dịch vụ nhiều tenant có thể dùng chung KDF pool. Cần ngăn một tenant tiêu thụ hết ngân sách của các tenant khác:

- Rate limit theo tenant/account/source.
- Global KDF concurrency cap.
- Fair queue hoặc weighted admission nếu có yêu cầu ưu tiên.
- Per-tenant quota có giới hạn, tránh tenant mới tạo vô hạn key.
- Giới hạn registration/reset/recovery để tránh KDF workload không gắn với login.
- Theo dõi workload theo profile và tenant tier ở mức aggregate, không log password hoặc full hash.

Nếu một tenant được cấp ngân sách KDF cao hơn, phải tính vào **tổng memory budget** và tránh cấu hình m tùy ý theo tenant. Client không được chọn memory cost hoặc time cost cho request của mình.

## 16. Failover, restart và cancellation

KDF job có thể đang chạy khi:

- Client ngắt kết nối.
- Request timeout.
- Process bị shutdown.
- Container bị restart.
- Autoscaler scale-in.
- KMS/DB lỗi sau khi verify.
- Queue worker bị hủy.

Cần quyết định rõ job có thể dừng ở đâu và khi nào semaphore slot được giải phóng. Nếu chỉ release slot khi response client hoàn tất, nhưng KDF native vẫn chạy sau khi client disconnect, số job vật lý có thể vượt giới hạn mà ứng dụng nghĩ đang áp dụng.

Các kiểm soát:

- KDF execution phải gắn với worker lifecycle có thể theo dõi.
- Timeout ở HTTP layer không tự đảm bảo native KDF đã dừng.
- Không release slot quá sớm nếu công việc vẫn chạy.
- Shutdown có drain period, sau đó dừng worker theo khả năng runtime.
- Process restart phải giải phóng bộ nhớ và không để job retry vô hạn.
- Không retry KDF tốn tài nguyên vô điều kiện sau timeout.
- Ghi metric kdf_cancel_requested, kdf_completed, kdf_worker_terminated theo trạng thái thực.

## 17. Metrics và cảnh báo

| Metric | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| kdf_jobs_inflight | Số phép KDF đang chạy. | Chạm giới hạn thường xuyên hoặc vượt invariant. |
| kdf_queue_depth | Số tác vụ đang chờ. | Tăng liên tục, không giảm sau peak. |
| kdf_queue_wait_seconds | Thời gian chờ slot. | p95/p99 vượt SLO. |
| kdf_verify_duration_seconds | Thời gian verify theo profile. | Tăng đột ngột theo deploy/CPU quota. |
| kdf_hash_duration_seconds | Thời gian tạo hash mới/rehash. | Rehash gây latency spike. |
| process_resident_memory_bytes | RSS của process. | Tiến sát container limit. |
| container_memory_working_set_bytes | Memory working set theo nền tảng. | Tiến sát limit hoặc tăng không giải thích được. |
| container_oom_events_total | Số lần OOM. | Bất kỳ sự kiện OOM liên quan auth service. |
| cpu_throttled_seconds_total | Thời gian CPU bị throttling. | Tăng đồng thời với KDF latency. |
| kdf_admission_rejected_total | Số request bị từ chối do hết capacity. | Tăng bất thường hoặc kéo dài. |
| auth_rate_limited_total | Request bị chặn bởi policy online. | Bot/credential stuffing spike. |
| rehash_deferred_total | Migration bị hoãn do capacity. | Tích lũy nhiều record legacy. |

Metrics không nên gắn email, username, password, PHC string, salt, pepper hoặc session token làm label. Dùng profile ID, region, instance class và outcome enum có cardinality thấp.

## 18. Tình huống thực hành

**Tình huống A — Tăng memory cost nhưng giữ concurrency cũ.** Một service tăng Argon2id từ 32 MiB lên 128 MiB, vẫn cho 8 job cùng lúc.

*Phân tích:* Memory cost danh nghĩa tăng từ 256 MiB lên 1 GiB cho 8 jobs. Nếu container chỉ có 1 GiB tổng, baseline/overhead khiến OOM rất có thể xảy ra. Cần benchmark, giảm concurrency theo ngân sách hoặc tăng capacity có kiểm soát; không tự hạ writer cost ngoài policy.

**Tình huống B — Autoscale làm tổng KDF jobs tăng.** 10 pod có 4 slots mỗi pod được scale lên 40 pod.

*Phân tích:* Local cap vẫn là 4 nhưng fleet capacity tăng bốn lần. Cần capacity plan node/RAM và nếu cần global admission; local semaphore vẫn bảo vệ từng pod.

**Tình huống C — Đếm m × p sai.** Nhóm vận hành tính Argon2id m=64 MiB,p=4 thành 256 MiB/job.

*Phân tích:* m là tổng memory cost danh nghĩa, p là lanes. Tính theo m × KDF jobs, cộng overhead đo được; vẫn kiểm tra thread và memory bandwidth theo implementation.

**Tình huống D — Chỉ dùng rate limit.** Mỗi account được thử 5 lần/phút, nhưng bot dùng hàng triệu account khác nhau để kích hoạt KDF.

*Phân tích:* Account limit không bảo vệ global CPU/RAM. Thêm source/global admission và KDF semaphore, kiểm soát dummy verify và bounded queue.

**Tình huống E — Chỉ dùng semaphore.** Mỗi lúc tối đa 4 KDF chạy, nhưng queue không giới hạn giữ hàng nghìn request cùng password body.

*Phân tích:* KDF concurrency bị giới hạn nhưng queue vẫn tiêu tốn memory và worker. Đặt bounded queue, timeout, rate limit trước KDF và load shedding.

**Tình huống F — Hash cũ có memory cost thấp.** Writer hiện tại dùng 64 MiB nhưng database có Argon2id record m=32768.

*Phân tích:* Verify theo m=32768 đã lưu; sau khi password đúng mới rehash với profile writer và salt mới. Validate profile trước KDF và CAS khi cập nhật.

**Tình huống G — Record bị sửa cost cực lớn.** Attacker sửa database record thành m hàng trăm GiB.

*Phân tích:* Không cấp phát dựa trên record tùy ý. Validate scheme, parameters và record length bằng allowlist/limits trước khi gọi KDF; fail closed và cảnh báo nội bộ.

**Tình huống H — Client disconnect nhưng native KDF còn chạy.** HTTP handler giải phóng semaphore khi request bị hủy, nhưng thư viện KDF chưa dừng.

*Phân tích:* Slot logic được giải phóng quá sớm, khiến nhiều phép KDF vật lý vượt cap. Slot phải theo worker thật; kiểm tra cancellation semantics của thư viện/runtime và metric job lifecycle.

**Tình huống I — Rehash làm login chậm gấp đôi.** Record cũ cần verify, rồi tạo Argon2id mới.

*Phân tích:* Một login có thể thực hiện hai KDF operations tuần tự. Tính cả verify + rehash trong workload benchmark, đặt budget và có thể hoãn rehash theo policy khi capacity không đủ nhưng vẫn hoàn tất xác thực an toàn.

**Tình huống J — Dummy KDF chống account enumeration bị lạm dụng.** Bot gửi hàng loạt username ngẫu nhiên.

*Phân tích:* Dummy KDF cũng memory/CPU expensive. Giới hạn ở edge/source/global, semaphore và queue; giữ phản hồi công khai phù hợp nhưng không cho dummy work vô hạn.

**Tình huống K — KDF profile mới làm p99 tăng.** CPU quota container thấp hơn staging, thread bị throttle.

*Phân tích:* Kết quả laptop/staging không dự báo production. Benchmark trên đúng CPU quota/RAM limit, đo p95/p99, RSS và throttling; rollout canary và giữ rollback reader-compatible.

**Tình huống L — Bcrypt/PBKDF2 không memory-hard nên bỏ limiter.** Nhóm nghĩ không cần semaphore vì mỗi phép dùng ít RAM.

*Phân tích:* CPU và worker vẫn hữu hạn; số lượng verify lớn có thể làm nghẽn service. Giữ concurrency/rate limits phù hợp, benchmark theo CPU thay vì chỉ RAM.

## 19. Ma trận kiểm thử scalability

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Một Argon2id verify ở profile mục tiêu | Đo latency, peak RSS và CPU thực tế. |
| Tăng KDF concurrency từ 1 lên 2/4/8 | Xác định throughput, p95/p99 và memory scaling. |
| Container ở RAM limit production | Không OOM trong tải được phê duyệt; còn headroom. |
| CPU quota thấp | Throttle được phát hiện, KDF latency nằm trong policy hoặc admission từ chối. |
| Burst login sai | Rate limit trước KDF và bounded queue hoạt động. |
| Nhiều account khác nhau gửi một request | Global/source budgets ngăn cạn KDF capacity. |
| Hash record Argon2id cũ | Verify theo memory/time/parallelism đã lưu. |
| Hash record có cost ngoài allowlist | Từ chối trước khi cấp phát memory lớn. |
| Rehash sau password verify | Hash mới theo profile hiện hành, salt mới, CAS thành công. |
| Rehash và password reset đồng thời | CAS conflict không ghi đè password mới. |
| Client disconnect trong KDF | Slot chỉ được release khi job thực sự kết thúc hoặc worker bị dừng. |
| Worker restart/scale-in | Không retry vô hạn, slot/queue được dọn đúng. |
| Autoscale replica tăng | Capacity plan tính tổng KDF jobs và node memory. |
| Redis/rate limiter unavailable | Áp dụng outage policy, không fail-open vô hạn. |
| KDF semaphore đầy | Bounded queue hoặc load shedding; không chạy vượt cap. |
| Dummy verification | Có source/global limits và workload budget. |
| bcrypt legacy verify | CPU concurrency được giới hạn; input compatibility được kiểm tra. |
| PBKDF2 legacy verify | Iteration profile được allowlist và CPU budget được đo. |
| scrypt verify | N,r,p,maxmem được kiểm tra theo thư viện và peak RSS được đo. |
| Logging/metrics | Không chứa password, full hash, salt gắn account, pepper hoặc token. |

## 20. Checklist triển khai production

- [ ] Chọn KDF và writer profile theo policy hiện hành; ưu tiên Argon2id khi phù hợp.
- [ ] Xác định memory cost của mỗi phép KDF theo đúng đơn vị, không nhầm KiB với byte/MiB.
- [ ] Phân biệt m,t,p của Argon2id với N,r,p của scrypt và cost/iterations của bcrypt/PBKDF2.
- [ ] Tính RAM danh nghĩa theo KDF jobs × memory cost, cộng baseline/native overhead/headroom đo được.
- [ ] Xác minh container/cgroup limit, process RSS, peak RSS, native memory và OOM events.
- [ ] Có local semaphore, bounded queue, timeout và load shedding.
- [ ] Có rate limit trước KDF theo account/source/global; không chỉ dựa semaphore.
- [ ] Tính cả login, register, change/reset, password history và rehash vào tổng KDF workload.
- [ ] Không cho client hoặc record không tin cậy điều khiển cost vô hạn.
- [ ] Reader xác minh profile đã lưu; writer tạo profile hiện hành và salt mới.
- [ ] Rehash chỉ sau verify thành công, dùng CAS, không giữ plaintext trong pending MFA/queue.
- [ ] Đặt policy khi verify thành công nhưng rehash thiếu capacity; không nhầm với verifier error.
- [ ] Benchmark trên đúng CPU/RAM quota, runtime và concurrency; đo p50/p95/p99, throughput, RSS, OOM.
- [ ] Kiểm thử autoscale, node placement, multi-tenant fairness và tổng KDF fleet budget.
- [ ] Kiểm tra cancellation/timeout: không release slot trước khi native KDF thực sự dừng.
- [ ] Fail closed khi không thể xác minh password/pepper/MFA; không downgrade KDF để cứu tải.
- [ ] Log/metric chỉ chứa profile ID, outcome và resource metrics; không chứa secret hoặc full hash.
- [ ] Canary profile mới, theo dõi và rollback với reader còn hỗ trợ hash đã tạo.
- [ ] Có runbook khi OOM, queue saturation, KMS outage, DB latency và login p99 tăng.
- [ ] Restore/backup vẫn giữ credential records, KDF metadata và key versions tương thích.

## 21. Ghi nhớ

**Memory cost chỉ là chi phí của một phép KDF; khả năng mở rộng phụ thuộc vào tổng số phép KDF chạy đồng thời và bộ nhớ thực tế của hệ thống.** Với Argon2id, m là tổng memory cost danh nghĩa cho một phép, p là lanes; không nhân m × p để ước lượng RAM cơ bản. Với scrypt, cần hiểu N,r,p và giới hạn của implementation. bcrypt/PBKDF2 chủ yếu gây áp lực CPU nhưng vẫn cần concurrency control.

Một hệ thống production nên chọn profile theo hướng dẫn bảo mật và benchmark, tính ngân sách ở cấp job/instance/fleet, giới hạn KDF bằng semaphore và bounded queue, rate limit trước KDF, theo dõi RSS/CPU/latency và triển khai thay đổi qua canary. Khi nâng cấp, verifier đọc đúng cost trong record cũ; chỉ sau password verify thành công mới rehash với profile mới và salt mới. **Không hạ bảo mật âm thầm để xử lý quá tải, cũng không cho KDF không giới hạn làm mất khả năng đăng nhập của toàn hệ thống.**

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn Argon2id/scrypt/bcrypt/PBKDF2, salt, work factor và migration.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — tham số m, t, p và cách tổ chức memory.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — tham số N, r, p và chi phí memory.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — API hash, verify và check_needs_rehash.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — bảo vệ memorized secrets và xác minh.
- OWASP, [Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) — giới hạn tài nguyên và bảo vệ khả dụng.
- Kubernetes, [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — memory/CPU requests, limits và hành vi container.
- Linux Kernel, [Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) — memory controller và giới hạn tài nguyên.
