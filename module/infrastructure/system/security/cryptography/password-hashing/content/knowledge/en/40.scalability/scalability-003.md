# Login burst: mở rộng luồng đăng nhập khi nhiều người xác thực cùng lúc

## 1. Vì sao một đợt đăng nhập có thể làm cạn CPU và RAM?

Một nền tảng học tập mở đăng ký học kỳ mới. Hàng chục nghìn học viên cùng đăng nhập vào đầu giờ; nhiều thiết bị tự động gửi lại request khi mạng chậm. Mỗi lần xác minh mật khẩu đều phải chạy password KDF như Argon2id, bcrypt, scrypt hoặc PBKDF2. Nếu mọi request được chuyển thẳng vào hàm verify mà không có giới hạn, hệ thống có thể tăng đột biến CPU, RAM và số kết nối database.

Với Argon2id hoặc scrypt, mỗi phép KDF có thể sử dụng lượng bộ nhớ đáng kể. Khi 100 request đồng thời cùng yêu cầu 64 MiB, riêng vùng nhớ làm việc của KDF có thể cần khoảng 6,25 GiB, chưa tính runtime, database client, cache và hệ điều hành. Nếu container bị OOM kill, toàn bộ instance có thể biến mất; autoscaler lại tạo instance mới, khiến hệ thống tiếp tục chịu áp lực.

Đây là bài toán **login burst**: lưu lượng đăng nhập tăng nhanh trong thời gian ngắn, trong khi mỗi request xác minh mật khẩu có chi phí CPU/RAM chủ đích. Thiết kế tốt phải giữ được mức bảo vệ mật khẩu đã chọn, giới hạn tài nguyên, xử lý công bằng giữa người dùng và từ chối tải dư một cách có kiểm soát.

Bài **“Login burst”** thuộc chương **Khả năng mở rộng** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mô-đun giúp người học lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, áp dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

Sau bài này, bạn có thể:

1. Giải thích vì sao password KDF tạo ra một giới hạn năng lực phục vụ khác với endpoint CRUD thông thường.
2. Ước lượng concurrency theo RAM, CPU và thời gian KDF, sau đó xác nhận bằng benchmark/load test.
3. Thiết kế admission control, semaphore, queue có giới hạn và load shedding.
4. Kết hợp rate limiting theo nguồn, định danh và toàn dịch vụ mà không tạo account enumeration hoặc lockout dễ bị lạm dụng.
5. Mở rộng application tier theo chiều ngang nhưng giữ giới hạn tài nguyên KDF toàn cụm.
6. Xử lý database, KMS/pepper, MFA, session và rehash-on-login khi tải tăng.
7. Đo login burst bằng dữ liệu synthetic và nhận diện dấu hiệu quá tải trước khi người dùng bị ảnh hưởng.

**Nguyên tắc xuyên suốt:** giữ nguyên profile KDF đã được phê duyệt; điều tiết số phép tính chạy đồng thời, giới hạn hàng đợi và từ chối phần tải vượt năng lực trước khi hệ thống cạn tài nguyên.

## 2. Một login request tiêu thụ những tài nguyên nào?

Đăng nhập không chỉ là một câu truy vấn database. Một request có thể đi qua nhiều thành phần:

1. TLS termination, gateway, WAF và rate limiter.
2. Parse request, validate kích thước input và chuẩn bị password bytes theo input policy.
3. Tra cứu account và credential metadata.
4. Lấy pepper từ secret service/KMS nếu thiết kế sử dụng pepper.
5. Verify password bằng KDF.
6. Có thể rehash password nếu verifier cũ cần nâng cấp.
7. Kiểm tra trạng thái account, risk, MFA hoặc step-up.
8. Ghi audit event và tạo session/refresh token.

| Thành phần | Tài nguyên có thể thành nút thắt | Dấu hiệu |
| --- | --- | --- |
| Gateway/rate limiter | CPU, connection, distributed store | 429 tăng, latency trước ứng dụng tăng |
| Account lookup | DB CPU, index, connection pool | Query latency, pool wait tăng |
| Argon2id/scrypt | RAM và CPU | RSS tăng, OOM, KDF queue dài |
| bcrypt/PBKDF2 | CPU và thread scheduling | CPU saturation, request latency tăng |
| Pepper/KMS | Network, quota, provider latency | Timeout, throttling, circuit breaker mở |
| Rehash | Thêm một phép KDF trong login | Latency và memory tăng trên tài khoản legacy |
| MFA provider | Network, quota, delivery capacity | Challenge chậm hoặc không gửi được |
| Session/audit store | DB/cache throughput | Login đã verify nhưng không hoàn tất |

Không nên dùng một chỉ số CPU duy nhất để kết luận login tier còn khả năng nhận thêm request. Với memory-hard KDF, **RAM và concurrency có thể là giới hạn trước CPU**.

## 3. Password KDF là một cơ chế bảo vệ có chủ đích

Password hashing phải làm cho mỗi lần thử mật khẩu tốn chi phí hơn, đặc biệt khi attacker lấy được database và dò đoán ngoại tuyến. Work factor không phải một lỗi hiệu năng cần loại bỏ; nó là một phần của mức bảo vệ đã chọn.

| Thuật toán | Chi phí chính | Điều cần quan sát khi có burst |
| --- | --- | --- |
| **Argon2id** | Bộ nhớ, số passes và parallelism (`m`, `t`, `p`) | Peak RSS, memory per operation, CPU time, concurrency |
| **scrypt** | Tham số `N`, `r`, `p` với memory-hard behavior | RAM theo profile, allocation failure, CPU và parallelism |
| **bcrypt** | Cost logarithmic, CPU | CPU saturation, latency theo cost và hành vi input 72 byte |
| **PBKDF2** | Số iterations và PRF | CPU time, thread pool, throughput |

Hai con số cost thuộc hai thuật toán khác nhau không thể so trực tiếp. Ví dụ bcrypt cost 12 không có nghĩa “mạnh gấp đôi” PBKDF2 với 600.000 iterations. Cấu hình phải được benchmark trên phần cứng và runtime thật, sau đó lưu thành profile do server quản lý.

### 3.1. Không hạ cost để giải quyết login burst

Khi hệ thống quá tải, việc giảm Argon2id `m/t`, scrypt `N/r/p`, bcrypt cost hoặc PBKDF2 iterations ngay trên production có thể làm giảm mức chống dò đoán ngoại tuyến. Nếu profile mới yếu hơn, database dump sau này sẽ dễ bị thử hơn.

Hãy xử lý bằng:

- Giới hạn số phép KDF đồng thời.
- Rate limit và admission control.
- Queue ngắn, có giới hạn, có deadline.
- Load shedding và phản hồi thử lại phù hợp.
- Mở rộng tài nguyên sau khi benchmark và xác minh memory headroom.
- Tạm hoãn rehash không thiết yếu theo policy nếu burst đang cao.

Không đổi cost của hash cũ bằng cách sửa metadata. Muốn nâng cấp, cần password ứng viên đã verify, salt mới và phép hash mới.

## 4. Ước lượng capacity theo RAM và CPU

Capacity planning bắt đầu từ profile KDF, giới hạn container/VM, memory baseline và số phép tính có thể chạy đồng thời.

### 4.1. Công thức giới hạn concurrency theo RAM

Ước lượng ban đầu:

~~~text
C_RAM = floor((M_limit - M_baseline - M_reserve) / M_KDF_peak)

M_limit       = memory limit thực tế của process/container
M_baseline    = memory app/runtime/DB pool/cache khi chưa chạy KDF
M_reserve     = headroom cho GC, thread stack, native allocation, telemetry
M_KDF_peak    = peak memory đo được của một phép KDF
~~~

Đây là **ước lượng capacity**, không phải bảo đảm tuyệt đối. Một số thư viện có allocation overhead hoặc hành vi song song khác nhau; cần benchmark bằng đúng library, build, kiến trúc CPU và container limit.

### 4.2. Ví dụ tính thử

Giả sử một instance có:

| Thành phần | Giá trị giả định |
| --- | ---: |
| Memory limit | 4 GiB |
| Baseline app/runtime | 1,5 GiB |
| Reserve | 0,5 GiB |
| Peak memory mỗi Argon2id operation | 64 MiB |

RAM còn dành cho KDF là 2 GiB, tương đương 2.048 MiB. Giới hạn toán học sơ bộ là 2.048 / 64 = 32 phép đồng thời.

Không nên tự động đặt semaphore bằng 32. Con số đó chưa tính memory peak khi nhiều operation khởi tạo cùng lúc, DB/client buffers, native allocator và sai số đo. Một cấu hình khởi đầu thận trọng có thể thử 8–12 phép đồng thời trong staging, sau đó đo peak RSS và latency khi tải hỗn hợp.

### 4.3. CPU cũng giới hạn concurrency

Memory không phải điều kiện duy nhất. Nếu mỗi phép verify dùng khoảng 250 ms CPU và instance chỉ có một lượng CPU quota nhất định, quá nhiều phép KDF đồng thời sẽ làm thread bị tranh chấp và p95/p99 tăng. Với bcrypt/PBKDF2, CPU có thể là giới hạn chính; với Argon2id/scrypt, cả CPU và RAM đều quan trọng.

Đặt `C_safe = min(C_RAM, C_CPU, C_policy)`. `C_CPU` phải được đo bằng load test; `C_policy` là mức concurrency tối đa mà service owner chấp nhận. Công thức chỉ mô tả giới hạn đồng thời, không thay benchmark hoặc SLO.

### 4.4. Throughput lý thuyết và thực tế

Một xấp xỉ Little's Law cho hệ thống ổn định là `L = λW`. Trong đó `L` là số request trung bình đang xử lý, `λ` là throughput request mỗi giây và `W` là thời gian xử lý trung bình. Nếu tối đa 8 KDF đang chạy và mỗi phép verify trung bình 250 ms, throughput KDF lý thuyết khoảng 8 / 0,25 = 32 phép/giây.

Con số này không phải cam kết năng lực thực tế. Nó bỏ qua thời gian DB, KMS, MFA, session, CPU contention, GC, queue và tail latency. Dùng nó để hiểu quan hệ giữa concurrency và throughput, sau đó đo bằng hệ thống gần production.

## 5. Queueing: hàng đợi ngắn tốt hơn hàng đợi vô hạn

Khi số request vượt concurrency, hệ thống có thể:

- Chờ một slot KDF.
- Bị từ chối ngay bằng admission control.
- Chờ trong queue có giới hạn rồi timeout.

Một queue vô hạn biến burst ngắn thành hàng nghìn request chờ, giữ connection, memory và có thể cả password bytes trong RAM lâu hơn. Khi queue chờ quá deadline của client, các request timeout có thể retry, làm tải tăng thêm.

### 5.1. Thiết kế bounded queue

| Thuộc tính | Khuyến nghị |
| --- | --- |
| Queue capacity | Có giới hạn theo instance và toàn dịch vụ |
| Queue wait deadline | Ngắn hơn request deadline còn lại |
| Admission | Kiểm tra quota trước khi nhận request vào KDF queue |
| Cancellation | Hủy công việc chưa bắt đầu nếu client disconnect/timeout, khi thư viện và runtime hỗ trợ an toàn |
| Fairness | Tránh một account/IP/tenant chiếm hết slot |
| Metrics | Queue depth, wait duration, rejection, timeout |
| Failure mode | Từ chối có kiểm soát; không bỏ qua password verify |

Không nên giữ một database transaction hoặc connection trong lúc request chờ KDF slot. Đọc credential record bằng truy vấn ngắn, giải phóng connection, chờ admission và verify; sau đó mới thực hiện CAS update ngắn nếu rehash cần thiết.

### 5.2. Queue deadline và retry

Nếu queue wait đã chiếm phần lớn request timeout, nhận thêm request chỉ làm tăng retry storm. Khi queue gần đầy, có thể từ chối sớm bằng lỗi tạm thời hoặc rate limit theo policy. Nếu dùng `Retry-After`, đặt giá trị dựa trên khả năng phục vụ và tránh trả khác nhau theo account tồn tại hay không.

Không khuyến khích client retry ngay lập tức theo vòng lặp. Dùng exponential backoff có jitter ở client được kiểm soát; server vẫn phải rate limit vì không phải mọi client đều tuân thủ.

## 6. Admission control và semaphore cho KDF

Admission control quyết định request nào được phép đi vào vùng tính toán đắt tiền. Semaphore giới hạn số operation đang chạy.

### 6.1. Vị trí của các lớp kiểm soát

Một thứ tự điển hình:

1. Gateway/WAF kiểm tra request size, TLS, bot signals và rate limit thô.
2. Ứng dụng validate JSON, password byte length và định dạng định danh.
3. Rate limit theo nguồn/định danh/tenant và global service.
4. Lấy credential metadata bằng query ngắn, nhất quán.
5. Kiểm tra profile/cost bounds từ registry server.
6. Xin slot từ KDF semaphore hoặc bounded queue.
7. Chạy đúng một verifier được chọn.
8. Chỉ khi verify thành công mới cân nhắc rehash, MFA và session.

Không cho client chọn algorithm, cost, pepper key ID hoặc profile trong request login.

### 6.2. Giới hạn theo từng instance và toàn cụm

Semaphore cục bộ bảo vệ một process. Nếu có 20 pod và mỗi pod cho phép 16 KDF, toàn cụm có thể chạy 320 phép đồng thời. Khi autoscaler thêm pod, tổng concurrency lại tăng.

Cần tính:

- **Per-instance cap:** không để một pod vượt memory/CPU budget.
- **Cluster-wide admission/rate budget:** giữ tổng tải trong năng lực database, KMS và backend.
- **Per-tenant fairness:** một tenant lớn không chiếm toàn bộ capacity của tenant khác.
- **Global overload behavior:** khi toàn cụm quá tải, từ chối sớm thay vì tạo thêm queue.

Global limiter có thể dùng token bucket, lease hoặc cơ chế quota phân tán. Cần đánh giá consistency, độ trễ và failure mode của store. Nếu limiter trung tâm mất kết nối, không tự chuyển sang “cho phép tất cả” vì đó là fail-open cho cả tài nguyên lẫn brute force.

### 6.3. Ví dụ Python: semaphore và timeout ở mức minh họa

Ví dụ sau chỉ minh họa admission trong một process. Nó **không phải limiter phân tán**, không bao gồm rate limiting, database, MFA hoặc session. Thư viện KDF có thể chạy native code; trong production cần chọn executor/thread model phù hợp và đo memory thực tế.

~~~python
import asyncio


class KdfCapacityExceeded(Exception):
    pass


class KdfAdmission:
    def __init__(self, max_in_flight: int, max_wait_seconds: float):
        self._semaphore = asyncio.Semaphore(max_in_flight)
        self._max_wait_seconds = max_wait_seconds

    async def acquire(self):
        try:
            await asyncio.wait_for(
                self._semaphore.acquire(),
                timeout=self._max_wait_seconds,
            )
        except asyncio.TimeoutError as exc:
            raise KdfCapacityExceeded() from exc

    def release(self):
        self._semaphore.release()


async def verify_with_admission(admission, blocking_verify, *args):
    # Cancellation while waiting for a slot prevents KDF from starting.
    await admission.acquire()
    future = None
    try:
        loop = asyncio.get_running_loop()
        future = loop.run_in_executor(None, blocking_verify, *args)
        # Shield prevents request cancellation from cancelling the wrapper
        # while native KDF work is still running.
        return await asyncio.shield(future)
    except asyncio.CancelledError:
        # A native KDF generally cannot be force-cancelled safely.
        # Keep the semaphore slot occupied until that work really finishes.
        if future is not None:
            while not future.done():
                try:
                    await asyncio.shield(future)
                except asyncio.CancelledError:
                    continue
                except Exception:
                    break
            try:
                future.exception()  # Consume a late exception after cancellation.
            except BaseException:
                pass
        raise
    finally:
        admission.release()
~~~

Lưu ý:

- `asyncio.Semaphore` chỉ giới hạn trong một process; nhiều worker process có semaphore riêng.
- Semaphore không giới hạn số coroutine đang chờ slot. Cần một admission cap hoặc bounded queue ở lớp trước để số waiter cũng có giới hạn.
- `run_in_executor(None, ...)` dùng executor mặc định; phải cấu hình số worker và memory headroom tương thích với semaphore.
- Timeout chỉ giới hạn thời gian chờ lấy slot. Nó không tự hủy một phép KDF native đã bắt đầu.
- Không bắt exception capacity rồi gọi verify bằng một đường khác không giới hạn.
- Nếu client ngắt kết nối sau khi KDF bắt đầu, native operation có thể vẫn chạy tới khi hoàn tất; ví dụ giữ slot đến khi future hoàn thành để không vượt concurrency cap.

### 6.4. Tách pool KDF khỏi thread pool chung

Nếu KDF chiếm hết worker của executor dùng chung, các tác vụ nhẹ như health checks, DB callbacks hoặc xử lý session cũng có thể bị đói tài nguyên. Một pool chuyên dụng giúp đặt giới hạn và quan sát riêng, nhưng vẫn phải tính tổng memory/CPU của tất cả pool.

Health check nên phản ánh khả năng phục vụ có ý nghĩa mà không chạy một KDF nặng mỗi vài giây. Có thể có liveness nhẹ và readiness dựa trên queue saturation, dependency và overload state; tránh tạo thêm tải trong lúc hệ thống đang khẩn cấp.

## 7. Rate limiting: bảo vệ cả tài nguyên và người dùng

Rate limiting không thay password KDF. Nó giới hạn số lần thử trực tuyến và giảm khả năng một client chiếm toàn bộ năng lực KDF.

### 7.1. Nhiều chiều giới hạn

| Chiều | Mục đích | Lưu ý |
| --- | --- | --- |
| IP/network prefix | Chặn nguồn gửi quá nhiều request | NAT/proxy có thể gom nhiều người dùng; tránh chặn cứng diện rộng |
| Account identifier | Giảm thử dồn vào một account | Không để response tiết lộ account tồn tại |
| IP + account pair | Hạn chế thử có mục tiêu | Có thể bị phân tán qua nhiều IP |
| Device/session/risk signal | Phát hiện hành vi bất thường | Tín hiệu có thể giả mạo; không phải danh tính chắc chắn |
| Tenant/organization | Chia capacity công bằng | Có thể cần quota khác nhau theo hợp đồng |
| Global service | Bảo vệ tổng CPU/RAM/KMS/DB | Cần load shedding khi vượt ngưỡng |

### 7.2. Tránh lockout dễ bị lạm dụng

Nếu sau 5 lần sai password hệ thống khóa account trong một giờ, attacker có thể cố ý gửi 5 request sai để khóa tài khoản người khác. Thay vì chỉ dùng hard lockout:

- Dùng progressive delay và rate limit theo nhiều chiều.
- Áp dụng step-up/MFA hoặc risk challenge khi phù hợp.
- Thông báo bảo mật qua kênh đã xác minh khi phát hiện hoạt động đáng ngờ.
- Không để attacker biết chính xác ngưỡng hoặc trạng thái khóa của account khác.
- Có quy trình phục hồi cho người dùng hợp lệ bị ảnh hưởng.

Rate limit phải có tính công bằng và có khả năng quan sát. Không lấy email thô làm metric label hoặc đưa nó vào public error.

### 7.3. Token bucket ở mức khái niệm

Token bucket cho phép một lượng burst ngắn trong giới hạn, sau đó refill theo tốc độ đã cấu hình. Ví dụ một account có bucket capacity 5 và refill 1 token mỗi 30 giây có thể gửi tối đa 5 request ngay lúc đầu, rồi được phục hồi dần. Đây chỉ là **ví dụ thuật toán**, không phải cấu hình khuyến nghị áp dụng cho mọi dịch vụ.

Khi triển khai phân tán, cần tránh mỗi pod có bucket độc lập mà không có global cap: 20 pod có thể nhân số lần thử cho phép lên 20 lần. Cân nhắc partitioning key, distributed counter, lease hoặc quota service có độ sẵn sàng phù hợp.

## 8. Chống account enumeration khi tải cao

Hệ thống thường có nhánh account không tồn tại và account tồn tại nhưng sai password. Nếu nhánh đầu trả ngay còn nhánh sau chạy Argon2id, attacker có thể đo timing.

### 8.1. Dummy verification có chi phí thật

Một số hệ thống chạy verify trên một dummy hash hợp lệ khi account không tồn tại. Kết quả nhánh dummy **luôn phải thất bại**, không cấp session.

Nhưng dummy KDF tiêu tốn CPU/RAM. Nếu attacker gửi hàng nghìn định danh ngẫu nhiên, dummy verify có thể tự trở thành vector DoS. Vì vậy:

1. Rate limit và admission control phải chạy trước dummy KDF.
2. Dùng một hoặc số ít dummy verifier được tạo trước với profile đã kiểm tra, không tạo mới mỗi request.
3. Giới hạn concurrency/queue và theo dõi dummy operation riêng bằng metric bucket.
4. Đánh giá timing trên môi trường tải thực; cost legacy có thể khác dummy profile.
5. Không cam kết toàn endpoint constant-time chỉ vì có dummy verify.

### 8.2. Public response vẫn nhất quán

Body/status cho account không tồn tại và password sai nên tránh khác biệt rõ rệt. Khi service quá tải, có thể trả lỗi tạm thời hoặc rate limit theo policy, nhưng không nên để một account có thật nhận `429` trong khi account không tồn tại luôn nhận `401` theo một cách tạo oracle.

Log nội bộ vẫn phân biệt `account_not_found`, `password_mismatch`, `kdf_capacity_exceeded` và `rate_limited` bằng mã sự kiện được kiểm soát. Không ghi password hoặc full verifier.

## 9. Database và consistency trong login burst

KDF thường là phần đắt nhất nhưng database vẫn có thể trở thành nút thắt.

### 9.1. Query ngắn, không giữ connection khi chờ KDF

Luồng gợi ý:

1. Query account ID và credential metadata bằng index.
2. Đọc verifier/profile/version.
3. Giải phóng DB connection.
4. Chờ KDF admission và verify.
5. Nếu cần rehash, thực hiện CAS update ngắn với credential version/revision đã đọc.
6. Kiểm tra trạng thái credential còn hợp lệ trước khi cấp session.

Không giữ transaction mở trong toàn bộ thời gian Argon2id/scrypt chạy. Một transaction dài có thể giữ connection, lock hoặc snapshot, làm cạn DB pool khi burst.

### 9.2. Đọc credential từ replica có thể gây stale authentication

Replica lag có thể khiến request đọc password hash cũ ngay sau khi người dùng vừa reset mật khẩu. Nếu request verify password cũ trên replica rồi cấp session, nó có thể chấp nhận credential đã bị thu hồi.

Các lựa chọn:

- Đọc credential từ primary hoặc nguồn có consistency đủ mạnh cho bước xác thực.
- Dùng credential epoch/version đơn điệu được kiểm tra từ nguồn không rollback/stale.
- Trước khi cấp session, kiểm tra version còn hiệu lực; không chỉ tin snapshot đã đọc ban đầu.
- Thiết kế session để authorization middleware có thể từ chối version đã cũ.

Không mặc định mọi replica read đều an toàn cho dữ liệu credential. Tính nhất quán của password change/reset là một phần của authentication security.

### 9.3. Index và connection pool

- Index định danh đăng nhập đã chuẩn hóa theo quy tắc của hệ thống.
- Primary key/unique key trên account credential để truy xuất đúng một record.
- Không index toàn bộ password verifier để “tìm mật khẩu”.
- Đặt DB pool cap theo tổng số instance, không nhân pool mặc định quá lớn khi autoscale.
- Giám sát pool wait, query latency, lock contention và replica lag.
- Audit/telemetry nên có queue/retention riêng; không để logging làm nghẽn đường verify.

## 10. Pepper/KMS là dependency có capacity riêng

Nếu thiết kế dùng pepper, login có thể phải gọi KMS/secret service hoặc dùng key đã được tải vào memory theo policy. Khi login burst, KMS quota/latency có thể thành nút thắt dù CPU của app còn trống.

### 10.1. Những điều cần thiết kế

- Kiểm tra key version và quyền service trước khi rollout.
- Hiểu quota, latency, retry policy và rate limit của KMS.
- Tránh retry đồng loạt không có jitter khi provider timeout.
- Circuit breaker có trạng thái rõ và không làm fail-open bỏ pepper.
- Nếu được phép cache secret trong memory, xác định TTL, quyền truy cập, rotation, memory dump và cách revoke.
- Không đưa pepper vào database, config repo, log hoặc metrics.

### 10.2. Không cache kết quả password verification tùy tiện

Cache `password_verified=true` theo username có thể cho phép người khác dùng lại kết quả mà không chứng minh đang sở hữu password, hoặc giữ hiệu lực sau password reset. Nếu có pre-auth state, nó phải là challenge/session token ngẫu nhiên, ngắn hạn, gắn với đúng browser/session, account, auth stage và version; không dùng cache chung keyed chỉ bằng account ID.

Pepper secret caching và **cache kết quả xác thực** là hai quyết định khác nhau. Cái trước là quản lý secret; cái sau là quản lý bằng chứng đăng nhập và có rủi ro replay.

## 11. Rehash-on-login trong lúc burst

Một request login với hash legacy có thể cần:

1. Verify bằng KDF cũ.
2. Tạo hash mới bằng profile đích.
3. CAS update database.

Như vậy một login có thể chạy hai phép KDF. Nếu hàng nghìn account legacy đăng nhập cùng lúc sau nhiều tháng không hoạt động, rehash wave có thể nhân đôi tải.

### 11.1. Chính sách ưu tiên

- Ưu tiên **xác minh đúng** và hoàn tất authentication theo policy.
- Chỉ rehash nếu profile legacy cần nâng cấp, target profile đã duyệt và có KDF budget.
- Nếu budget không đủ, có thể bỏ qua rehash lần này theo policy và để lần đăng nhập sau xử lý; không lưu password rõ vào queue.
- Không hạ cost để rehash nhanh.
- Rehash chỉ từ password ứng viên vừa verify, dùng salt mới và CAS theo hash/version cũ.
- Nếu CAS conflict do password reset/change, không ghi đè; kiểm tra secret version trước khi cấp session.

### 11.2. Không đẩy plaintext password vào background queue

Một queue lưu `password_to_rehash` có thể tồn tại trong memory, disk, broker, dead-letter queue, tracing và retry log. Điều đó mở rộng thời gian sống và số bản sao của plaintext password.

Nếu rehash không thể chạy ngay trong request, **bỏ qua lần này** thường an toàn và đơn giản hơn; người dùng có thể được nâng cấp ở lần đăng nhập sau. Mọi kiến trúc deferred rehash phải có threat model riêng chứng minh cách xử lý secret, không xem queue là vùng lưu trữ an toàn mặc định.

### 11.3. Rehash không đổi thời điểm người dùng chọn mật khẩu

Rehash tăng `hash_revision`/`hash_updated_at` nhưng không đổi `password_changed_at` hoặc `password_secret_version` nếu bí mật không đổi. Tách hai version giúp session/revocation và audit không hiểu nhầm một lần bảo trì verifier thành password change.

## 12. Horizontal scaling và autoscaling

Application tier có thể scale ngang vì xử lý request phần lớn stateless, nhưng mỗi instance vẫn phải có KDF cap riêng và toàn cụm phải có global admission.

### 12.1. Autoscaling chỉ là một phần giải pháp

Autoscaler dựa CPU hoặc queue depth có thể cần thời gian để khởi tạo instance, tải image, warm runtime và kết nối dependency. Login burst có thể đạt đỉnh trước khi pod mới sẵn sàng.

Nếu mỗi pod có semaphore 8 và autoscaler tăng từ 5 lên 20 pod, tổng KDF concurrency tăng từ 40 lên 160. Nếu DB/KMS không mở rộng tương ứng, nút thắt chỉ chuyển sang dependency khác.

Thiết kế cần:

- Giới hạn per-pod memory/CPU và KDF concurrency.
- Global quota hoặc admission budget phù hợp tổng capacity.
- Scale signal dựa queue wait, KDF in-flight, rejection, CPU/RAM và dependency latency.
- Warm capacity hoặc scheduled pre-scaling khi biết trước sự kiện đăng nhập.
- Load shedding ngay trong burst, không chờ autoscaler cứu.
- DB pool và KMS quota được tính theo số instance tối đa.

### 12.2. Scale theo CPU và memory

CPU utilization thấp không có nghĩa có thể nhận thêm Argon2id nếu RAM gần giới hạn. Memory utilization thấp cũng không có nghĩa PBKDF2 có thể tăng concurrency nếu CPU quota đã bão hòa.

Quan sát tối thiểu:

| Chỉ số | Dùng để quyết định |
| --- | --- |
| CPU utilization/throttling | Có đang tranh chấp CPU hoặc bị quota throttle? |
| Container RSS/working set | Còn memory headroom cho KDF không? |
| KDF in-flight | Bao nhiêu phép tính đang chạy? |
| KDF queue depth/wait | Người dùng đang chờ bao lâu? |
| Admission rejection | Bao nhiêu request bị từ chối do capacity? |
| p95/p99 login latency | Tail latency có vượt SLO? |
| DB pool wait/replica lag | Database có thành nút thắt hoặc stale read? |
| KMS latency/throttle | Pepper dependency có đang quá tải? |

Không chỉ scale theo số request/giây vì request login có thể dùng các profile KDF khác nhau và chi phí khác nhau.

### 12.3. Tránh autoscaling feedback loop

Khi queue tăng, autoscaler tạo pod; mỗi pod mới có thể mở thêm KDF slots; DB/KMS bị quá tải; login chậm hơn; queue tiếp tục tăng. Nếu autoscaler chỉ nhìn queue, nó có thể tạo một vòng khuếch đại.

Đặt **global cap** cho KDF và DB/KMS admission. Autoscaler chỉ tăng năng lực khi dependency còn headroom; nếu dependency đã bão hòa, cần load shedding thay vì tăng vô hạn số pod.

## 13. Fairness giữa người dùng và tenant

Trong login burst, một tenant có hàng nghìn thiết bị hoặc một bot có thể chiếm slot của người khác. Chỉ dùng global FIFO queue có thể khiến một nguồn tải chiếm toàn bộ capacity.

### 13.1. Fair scheduling

Có thể phân bổ budget theo:

- Tenant/organization.
- Account bucket (không nhất thiết khóa cứng account).
- Source/network bucket.
- Request class: login, password reset verification, MFA challenge.
- Priority/SLO theo chính sách đã công bố.

Không ưu tiên người dùng chỉ vì họ có account tồn tại trước khi xác minh; điều đó có thể tạo enumeration. Có thể áp quota theo tenant/nguồn hoặc risk class không nhạy cảm.

### 13.2. Tránh starvation

Nếu một tenant liên tục gửi request, queue của tenant khác không nên chờ vô hạn. Weighted fair queueing hoặc token bucket riêng có thể giúp, nhưng phải giới hạn state và cardinality. Với hệ thống nhỏ, per-source buckets + global cap có thể đơn giản hơn một scheduler phức tạp.

### 13.3. Không khóa account chỉ để bảo vệ capacity

Account lockout vĩnh viễn dễ bị attacker lạm dụng. Dùng rate limit có thời hạn, progressive delay, challenge/MFA và recovery; giữ message công khai nhất quán. Không để một nguồn có thể khóa hàng loạt account bằng password sai.

## 14. Load shedding và degraded mode

Khi vượt capacity, từ chối có kiểm soát tốt hơn để mọi request chờ tới timeout và làm sập toàn bộ service.

### 14.1. Phân loại request

| Request | Hành vi khi overload |
| --- | --- |
| Login password | Admission theo KDF budget; từ chối sớm nếu không có slot |
| Password reset request | Giới hạn riêng; không để endpoint gửi email/SMS vô hạn |
| Password reset token verify | Bảo vệ KDF/DB và token rate limit theo policy |
| MFA challenge | Có quota/provider capacity riêng; không tự bypass MFA |
| Rehash-on-login | Có thể skip/defer lần này nếu policy cho phép |
| Health check | Nhẹ, không chạy KDF đắt mỗi lần probe |
| Admin recovery | Luồng có quyền cao, kiểm soát riêng và audit |

### 14.2. Degraded mode không làm yếu xác thực

Trong degraded mode:

- Không bỏ bước password verify.
- Không bỏ pepper khi KMS lỗi.
- Không bỏ MFA/step-up.
- Không chấp nhận hash unknown hoặc malformed.
- Không cấp session chỉ vì queue đầy.
- Có thể tạm hoãn rehash, telemetry phụ trợ hoặc tác vụ không thiết yếu theo policy.
- Trả response tạm thời hoặc rate limit có hướng dẫn thử lại.

Nếu database hoặc KMS không đủ khả năng xác minh, hệ thống phải từ chối xác thực có kiểm soát. Availability không được mua bằng cách chấp nhận credential chưa xác minh.

## 15. Error response và client retry trong login burst

Thông báo overload cần giúp client hiểu có thể thử lại sau mà không lộ trạng thái account.

Ví dụ response:

~~~json
{
  "code": "AUTH_TEMPORARILY_UNAVAILABLE",
  "message": "Dịch vụ đăng nhập đang bận. Vui lòng thử lại sau.",
  "request_id": "req_8e14b2c17d3a4f98"
}
~~~

Một số endpoint có thể dùng HTTP 429 khi rate limit theo policy; lỗi phụ thuộc hạ tầng có thể dùng 503. Cần nhất quán theo API contract và tránh biến status/body thành oracle account existence.

Client retry:

- Có exponential backoff và jitter.
- Tôn trọng `Retry-After` nếu được gửi.
- Không retry liên tục khi người dùng đóng trang hoặc hủy đăng nhập.
- Không giữ password trong local storage/analytics để retry nền.
- Không retry các lỗi credential mismatch như lỗi tạm thời.

Server vẫn phải kiểm soát request lặp vì client không đáng tin và có thể bỏ qua backoff.

## 16. Load testing: mô phỏng login burst bằng dữ liệu synthetic

Không nên benchmark bằng tài khoản/mật khẩu người dùng thật hoặc xuất hash production sang công cụ load test. Tạo dataset synthetic với các profile KDF và password giả.

### 16.1. Những kịch bản cần đo

| Scenario | Mục tiêu |
| --- | --- |
| Warm steady state | Baseline throughput và p95/p99 |
| Sudden burst | Đột ngột tăng request từ mức thấp lên đỉnh |
| Ramp-up | Xác định điểm bắt đầu queue/rejection |
| Sustained peak | Kiểm tra khả năng duy trì tải lâu |
| Mixed KDF profiles | Argon2id, bcrypt, scrypt, PBKDF2 legacy |
| Rehash wave | Nhiều tài khoản legacy đăng nhập cùng lúc |
| Wrong-password traffic | Đo chi phí verify và response contract |
| Unknown-account traffic | Đo dummy verify và enumeration behavior |
| KMS latency/failure | Đánh giá pepper dependency |
| DB slowdown/replica lag | Đánh giá connection pool và stale credential risk |
| Pod restart/autoscale | Kiểm tra cold start và tổng concurrency |
| Retry storm | Kiểm tra client/server backoff và admission |

### 16.2. Metrics cần thu thập

- Request rate, success/failure/429/503 theo bucket tổng hợp.
- KDF duration p50/p95/p99 theo profile bucket.
- KDF in-flight, queue depth, queue wait và rejection.
- CPU utilization/throttling và memory peak/RSS/OOM.
- DB query latency, connection pool wait và replica lag.
- KMS latency, throttling, timeout và circuit breaker state.
- Rehash attempted/succeeded/skipped/CAS conflict.
- MFA completion và session issuance rate.
- Client retry rate và request cancellation.

Không dùng email, username, password, verifier, token hoặc raw request ID làm metric label. Chỉ dùng labels có cardinality thấp như algorithm family/profile bucket, result class, app version và region đã được phép.

### 16.3. Tìm knee point

Tăng load theo từng nấc, quan sát điểm mà:

- Throughput không tăng thêm nhưng latency tiếp tục tăng.
- Queue wait bắt đầu tăng nhanh.
- CPU throttling hoặc RSS tiến gần limit.
- Rejection/OOM xuất hiện.
- DB/KMS latency tăng dù KDF tier chưa bão hòa.

Đây là vùng hệ thống chạm giới hạn. Đặt operating capacity thấp hơn knee point với headroom đủ cho burst, deploy và sự cố dependency. Không lấy throughput tối đa một lần chạy làm capacity hằng ngày.

### 16.4. Kiểm tra theo SLO

Một ví dụ SLO giả định:

| Chỉ số | Mục tiêu minh họa |
| --- | --- |
| Login p95 khi tải bình thường | Dưới 1 giây |
| Login p99 trong burst được hỗ trợ | Dưới 2 giây |
| KDF admission rejection ở tải mục tiêu | Gần 0 |
| OOM kill | 0 |
| Queue wait | Nằm trong request deadline |
| KMS availability | Theo SLO của dependency |

Các số trên chỉ minh họa cách đặt SLO; không phải ngưỡng chuẩn cho mọi Argon2id profile hoặc mọi hạ tầng. SLO thật cần thống nhất với trải nghiệm người dùng, threat model, chi phí KDF và capacity.

### 16.5. Luồng admission và xử lý burst

~~~mermaid
flowchart TD
    A["Login request"] --> B["Validate input và edge rate limit"]
    B --> C{"Global/tenant quota còn?"}
    C -->|Không| R["Load shed: 429/503 theo policy"]
    C -->|Có| D["Đọc credential metadata bằng query ngắn"]
    D --> E["Validate scheme và cost bounds"]
    E --> F{"KDF slot sẵn sàng trong deadline?"}
    F -->|Không| R
    F -->|Có| G["Verify password với KDF lịch sử"]
    G --> H{"Password hợp lệ?"}
    H -->|Không| I["Public invalid credentials; audit reason nội bộ"]
    H -->|Có| J["Kiểm tra account state, MFA và secret version"]
    J --> K{"Đủ điều kiện?"}
    K -->|Không| L["Restricted flow; không cấp full session"]
    K -->|Có| M["Rehash nếu cần và có budget"]
    M --> N["CAS update nếu rehash"]
    N --> O["Cấp session theo policy"]
~~~

Sơ đồ mô tả luồng khái niệm. Thực tế có thể đặt global quota trước hoặc sau account lookup tùy threat model; bất biến là **không chạy KDF đắt tiền khi request chưa được admission**, không giữ DB connection trong lúc chờ và không bỏ bước xác minh khi quá tải.

### 16.6. Ma trận kiểm thử login burst

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| LB-01 | Tải đăng nhập steady state | p95/p99 nằm trong SLO |
| LB-02 | Sudden burst gấp nhiều lần baseline | Queue và concurrency không vượt cap |
| LB-03 | Sustained peak trong thời gian dài | Không OOM hoặc rò memory tăng dần |
| LB-04 | Argon2id memory cost lớn nhất được duyệt | Peak RSS nằm trong headroom |
| LB-05 | scrypt profile legacy | Memory cap và semaphore có hiệu lực |
| LB-06 | bcrypt cost cao trong allowlist | CPU saturation được đo và kiểm soát |
| LB-07 | PBKDF2 iterations lịch sử | Thread pool không bị chiếm vô hạn |
| LB-08 | Nhiều worker process trên một pod | Tổng concurrency không vượt pod budget |
| LB-09 | Nhiều pod cùng chạy | Global admission giữ tổng capacity |
| LB-10 | Autoscaler tăng gấp đôi instance | DB/KMS pool/quota không bị nhân quá mức |
| LB-11 | Queue đạt capacity | Request mới bị từ chối có kiểm soát |
| LB-12 | Queue wait vượt deadline | Timeout/rejection không tạo retry storm |
| LB-13 | Client disconnect trước khi có slot | KDF không bắt đầu |
| LB-14 | Client disconnect sau khi native KDF bắt đầu | Slot vẫn bị giữ đến khi KDF kết thúc |
| LB-15 | KDF executor bão hòa | Health check nhẹ vẫn phản hồi |
| LB-16 | Account không tồn tại | Response không tiết lộ account qua body/status |
| LB-17 | Dummy verify dưới burst | Có quota và không gây OOM |
| LB-18 | Rate limit theo IP sau NAT | Không khóa nhầm diện rộng người dùng hợp lệ |
| LB-19 | Rate limit theo account identifier | Không tạo account enumeration oracle |
| LB-20 | Một tenant gửi phần lớn traffic | Tenant khác vẫn có capacity theo fairness policy |
| LB-21 | Bot gửi password sai liên tục | Không chiếm toàn bộ KDF slots |
| LB-22 | Rehash wave của legacy accounts | Rehash quota không làm nghẽn verify |
| LB-23 | Rehash budget hết | Login theo policy; không queue plaintext password |
| LB-24 | Password reset xảy ra trong lúc rehash | CAS không ghi đè verifier mới |
| LB-25 | Replica lag sau password reset | Credential cũ không được dùng để cấp session |
| LB-26 | KMS throttle/timeout | Circuit breaker/retry có giới hạn, không bỏ pepper |
| LB-27 | DB pool hết connection | KDF không giữ connection khi chờ; load shed phù hợp |
| LB-28 | Client retry đồng loạt | Backoff/jitter và server admission giữ tải ổn định |
| LB-29 | Pod restart giữa burst | Không tạo vòng lặp retry/restart khuếch đại |
| LB-30 | Metrics trong tải cao | Không có email, username, password, verifier hoặc token làm label |
| LB-31 | Login response khi overload | Status/body không tạo account enumeration |
| LB-32 | KDF profile metadata ngoài allowlist | Bị từ chối trước khi chạy KDF |
| LB-33 | Password đúng nhưng MFA chưa hoàn tất | Không cấp full session |
| LB-34 | Global limiter unavailable | Không fail-open cho toàn bộ request |
| LB-35 | Autoscaler đạt max replicas | Load shedding vẫn bảo vệ dependency |
| LB-36 | Kết thúc burst và queue drain | Latency phục hồi, không còn backlog vô hạn |

Chạy ma trận bằng **synthetic accounts/passwords** trong staging hoặc môi trường performance test. Đặt giới hạn tải và thời gian; không dùng hash/password production hoặc chạy brute-force trên dữ liệu người dùng.

## 17. Ví dụ capacity planning với số liệu giả định

Giả sử một cụm có 10 instance. Mỗi instance có KDF semaphore 8, peak memory KDF 64 MiB và mean verify time 250 ms trong benchmark synthetic.

| Đại lượng | Giá trị giả định |
| --- | ---: |
| Instance | 10 |
| KDF concurrency/instance | 8 |
| Tổng concurrency lý thuyết | 80 |
| Memory KDF đồng thời lý thuyết | 5 GiB |
| Mean verify duration | 0,25 giây |
| Throughput lý thuyết theo KDF slots | 320 verify/giây |

Không được coi 320 verify/giây là năng lực production. Cần trừ headroom, account lookup, KMS, rehash, MFA, DB pool, GC và tail latency. Nếu mỗi instance chỉ có thể chạy an toàn 5 phép KDF sau benchmark, cụm có 50 slots; nếu global admission cap chỉ cho phép 40, **40 mới là giới hạn được phép nhận**, không phải 80.

### 17.1. Rehash wave làm thay đổi năng lực

Nếu 20% login cần verify legacy và rehash mới, số KDF operation trung bình trên mỗi login có thể lớn hơn 1. Với một phép verify và một phép hash tuần tự, thời gian xử lý KDF cho nhóm này có thể gần gấp đôi trong trường hợp tương đương; thực tế phụ thuộc profile cũ/mới và overlap tài nguyên.

Theo dõi tỷ lệ rehash và đặt quota riêng. Có thể ưu tiên xác minh, còn rehash bỏ qua lần này khi capacity không đủ, nếu chính sách cho phép. Không đưa password vào queue nền để bù sau.

### 17.2. Đừng nhân concurrency khi scale pod mà không tính dependency

Tăng từ 10 lên 20 instance có thể nhân đôi KDF slots, nhưng nếu DB pool mỗi instance giữ 30 connection thì tổng pool có thể tăng từ 300 lên 600. KMS quota hoặc DB max connections có thể bị vượt trước khi KDF đạt capacity.

Capacity planning phải tính toàn đường đi, không chỉ hàm Argon2id.

## 18. Case study: giờ mở bài học làm login tier quá tải

Một nền tảng học tập có 60.000 học viên bắt đầu buổi học lúc 08:00. Trong 2 phút đầu, nhiều thiết bị cùng đăng nhập và một số client retry khi mạng di động chậm.

Ban đầu hệ thống:

- 8 instance ứng dụng.
- Mỗi instance chạy không giới hạn số KDF async tasks.
- Argon2id profile có memory cost 64 MiB.
- DB pool 40 connections mỗi instance.
- Không có global admission control.
- Autoscaler chỉ nhìn CPU.

Triệu chứng:

1. RSS tăng nhanh và một số container bị OOM kill.
2. Pod restart làm request đang xử lý bị mất, client retry tạo thêm tải.
3. DB pool wait tăng do request giữ connection trong lúc chờ KDF.
4. Autoscaler tạo thêm pod, tổng DB connections vượt giới hạn database.
5. Login p99 tăng, reset flow cũng bị chậm.

### 18.1. Phân tích nguyên nhân

- KDF memory không được giới hạn theo instance.
- Không có bounded queue và admission control.
- Autoscaler thêm pod nhưng không có global cap cho KDF/DB.
- DB transaction/connection bị giữ trong thời gian KDF.
- Retry client không có backoff/jitter.
- Chưa có phân biệt rehash budget và verify capacity.

### 18.2. Kế hoạch sửa

**Bước 1 — Bảo vệ instance:** benchmark peak memory, đặt semaphore per-instance, bounded queue và deadline; không thay Argon2id cost để giảm tải.

**Bước 2 — Bảo vệ toàn cụm:** global admission/token budget, quota theo tenant/nguồn và DB connection budget theo số pod tối đa.

**Bước 3 — Rút ngắn DB occupancy:** đọc credential trong query ngắn, giải phóng connection trước KDF; CAS update sau verify trong transaction ngắn.

**Bước 4 — Xử lý burst:** rate limit, load shedding, retry-after và backoff có jitter; dummy verify chỉ chạy sau admission.

**Bước 5 — Rehash:** quota riêng; skip rehash khi burst cao nếu policy cho phép; không queue plaintext password.

**Bước 6 — Autoscaling:** scale dựa queue wait, KDF in-flight, CPU/RAM và dependency headroom; pre-scale trước giờ mở lớp.

**Bước 7 — Xác minh:** load test synthetic cho sudden burst, sustained peak, KMS slowdown, DB lag, pod restart và rollback.

### 18.3. Câu hỏi phân tích

1. Vì sao 100 request Argon2id có thể gây OOM dù mỗi request riêng lẻ chạy bình thường?
2. Khi nào RAM giới hạn concurrency trước CPU?
3. Vì sao semaphore cục bộ không đủ khi có nhiều pod?
4. Tại sao queue vô hạn có thể biến burst thành retry storm?
5. Vì sao không nên giữ DB connection trong lúc chờ KDF slot?
6. Khi nào dummy verify giúp chống enumeration, và tại sao nó cũng tạo DoS cost?
7. Rehash-on-login có thể nhân đôi KDF work như thế nào?
8. Tại sao không gửi password rõ vào background queue để rehash?
9. Replica lag có thể làm password cũ được chấp nhận sau reset ra sao?
10. Vì sao autoscaling theo CPU đơn thuần không đủ cho Argon2id/scrypt?

## 19. Checklist triển khai login burst

- [ ] Profile Argon2id/bcrypt/scrypt/PBKDF2 được phê duyệt và benchmark trên phần cứng/runtime thật.
- [ ] Không hạ work factor trong burst để tăng throughput.
- [ ] Đã đo peak memory/CPU cho từng profile, bao gồm native allocation và runtime overhead.
- [ ] Có KDF concurrency cap per-instance và global admission budget.
- [ ] Queue có giới hạn, deadline và fairness; không giữ DB transaction/connection khi chờ.
- [ ] Có load shedding trước khi CPU/RAM/DB/KMS cạn tài nguyên.
- [ ] Rate limit theo nguồn, định danh, tenant và toàn dịch vụ được thiết kế tránh lockout/enumeration.
- [ ] Dummy verify có quota, không tạo hash mỗi request và không chạy trước admission control.
- [ ] Không cho client chọn algorithm, cost, input policy hoặc pepper key ID.
- [ ] DB query credential dùng index; pool được tính theo số instance tối đa.
- [ ] Credential reads có consistency phù hợp; session không dựa trên secret version đã cũ.
- [ ] KMS/pepper quota, timeout, retry jitter và circuit breaker được kiểm tra; không fail-open.
- [ ] Rehash có quota; có thể skip theo policy khi burst cao, không lưu plaintext vào queue.
- [ ] CAS/transaction bảo vệ rehash khỏi password change/reset đồng thời.
- [ ] Autoscaling xét CPU, memory, queue, KDF in-flight và dependency headroom.
- [ ] Retry client có exponential backoff/jitter và không retry sai password.
- [ ] Metrics có cardinality thấp, không chứa password, verifier, email, token hoặc request ID.
- [ ] Load test dùng synthetic accounts/passwords và nhiều KDF profiles.
- [ ] Có test sudden burst, sustained peak, retry storm, KMS/DB degradation và pod restart.
- [ ] Có SLO, knee point, operating headroom, runbook và quy trình rollback.

**Điểm cần nhớ:** login burst là bài toán capacity của **toàn luồng xác thực**, trong đó password KDF tạo chi phí CPU/RAM có chủ đích. Mở rộng an toàn bằng cách benchmark profile đã duyệt, giới hạn concurrency, bounded queue, admission control, rate limiting, fairness và load shedding; scale ngang phải có global cap để không đẩy quá tải sang database hoặc KMS. Rehash chỉ chạy khi đủ budget, không giữ password rõ trong queue và không ghi đè credential mới. Khi không còn khả năng verify an toàn, từ chối có kiểm soát thay vì bỏ KDF, pepper hoặc MFA.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salt và work factor.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — xác thực, rate limiting, account enumeration và reauthentication.
- OWASP, [Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) — giới hạn tài nguyên và chống DoS.
- OWASP, [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — phát hiện và giảm credential stuffing.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id và tham số memory/time/parallelism.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt và chi phí bộ nhớ.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2.
- Python, [asyncio synchronization primitives](https://docs.python.org/3/library/asyncio-sync.html) — semaphore và giới hạn concurrency trong một event loop.
- Python, [asyncio task and executor APIs](https://docs.python.org/3/library/asyncio-eventloop.html#executing-code-in-thread-or-process-pools) — chuyển tác vụ blocking khỏi event loop.
- Google SRE, [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) — overload, queueing, retries và cascading failure.
- Google SRE, [Handling Overload](https://sre.google/sre-book/handling-overload/) — admission control, load shedding và capacity.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — bảo vệ password và luồng xác thực.
