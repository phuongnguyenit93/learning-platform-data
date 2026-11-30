# DoS qua password hashing: kiểm soát tài nguyên KDF mà vẫn giữ chính sách xác thực

> **Chương:** Khả năng mở rộng
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Hiểu vì sao password hashing có thể trở thành bề mặt Denial of Service (DoS); ước lượng CPU/RAM theo KDF và concurrency; thiết kế rate limit, admission control, semaphore và queue hữu hạn; bảo vệ login, signup, reset và rehash; xử lý dummy verification, đa tenant, autoscaling và failover; xây dựng metrics, load test, chaos test và runbook mà không hạ cấp độ mạnh của password hash.

## 1. Vì sao password hashing có thể bị lạm dụng để gây DoS?

Password hashing được thiết kế để **cố ý tốn thời gian và tài nguyên**. Khi database hash bị đánh cắp, mỗi lần đoán mật khẩu phải trả chi phí KDF. Với Argon2id hoặc scrypt, chi phí còn sử dụng bộ nhớ đáng kể để làm cho việc mở rộng song song trên phần cứng của attacker tốn kém hơn.

Đặc tính này cũng tạo ra một bề mặt tấn công trực tuyến: nếu endpoint login cho phép request chưa xác thực kích hoạt KDF không giới hạn, attacker có thể gửi rất nhiều mật khẩu sai và buộc server làm công việc đắt tiền.

Một kịch bản đơn giản:

1. Attacker gửi hàng nghìn request tới endpoint đăng nhập.
2. Mỗi request có một username/email khác nhau để né giới hạn theo account.
3. Backend tra credential rồi gọi Argon2id verify.
4. Mỗi verify cấp phát vùng nhớ và tiêu thụ CPU trong một khoảng thời gian.
5. Request hợp lệ phải chờ; queue tăng, latency p95/p99 tăng.
6. Container chạm memory limit, bị OOM kill hoặc restart.
7. Nhiều instance cùng gặp tải dồn; dịch vụ xác thực mất khả năng phục vụ.

**KDF không bị phá về mặt mật mã.** Attacker đang khai thác việc ứng dụng cho phép một người chưa xác thực bắt server trả chi phí tính toán lớn với số lần gần như không giới hạn.

### Các dạng DoS liên quan

| Dạng tấn công | Cách tạo tải | Tác động |
| --- | --- | --- |
| **KDF exhaustion** | Gửi nhiều password verify sai. | CPU/RAM bận, login hợp lệ chậm hoặc thất bại. |
| **Memory exhaustion** | Kích hoạt nhiều Argon2id/scrypt đồng thời. | OOM, swap, container restart. |
| **Queue exhaustion** | Tạo request nhanh hơn tốc độ KDF hoàn thành. | Queue phình, timeout, retry storm. |
| **Account-lockout DoS** | Cố ý nhập sai nhiều lần cho nạn nhân. | Người dùng hợp lệ bị khóa hoặc buộc recovery. |
| **Registration/reset abuse** | Gửi nhiều signup, reset hoặc change requests. | KDF hash-new, email/SMS và DB bị quá tải. |
| **Dummy-verification abuse** | Buộc nhánh account không tồn tại chạy dummy Argon2id. | Cân bằng timing nhưng tăng chi phí cho request không hợp lệ. |
| **Legacy-profile abuse** | Nhắm vào credential có verifier tốn kém hoặc metadata lỗi. | CPU/RAM tăng, parser/verifier gặp lỗi. |
| **Amplification qua retry** | Client/gateway tự retry khi backend chậm. | Một request ban đầu tạo nhiều phép KDF. |
| **Failover concentration** | Chuyển traffic từ node lỗi sang ít node còn lại. | Mỗi node còn sống xử lý concurrency cao hơn. |

**Bảo vệ chống DoS phải giữ nguyên tính chất bảo mật của KDF.** Khi quá tải, hệ thống cần kiểm soát số request được nhận vào công việc đắt tiền, thay vì âm thầm thay Argon2id bằng SHA-256 hoặc giảm cost để mọi request tiếp tục được xử lý.

## 2. Hiểu chi phí tài nguyên của Argon2id, scrypt, bcrypt và PBKDF2

Không phải mọi KDF có cùng kiểu tài nguyên:

| Thuật toán | Tham số chính | Tài nguyên thường chi phối | Dạng DoS cần chú ý |
| --- | --- | --- | --- |
| **Argon2id** | m (memory KiB), t (time cost/pass), p (parallelism/lanes). | RAM và CPU; memory-hard. | Nhiều request đồng thời có thể cấp phát RAM lớn. |
| **scrypt** | N, r, p, dklen. | RAM và CPU; memory-hard. | N/r cao có thể gây cấp phát lớn; p tăng công việc. |
| **bcrypt** | cost/work factor, version. | CPU; công việc tăng theo hàm mũ cost. | Nhiều request gây CPU saturation; legacy input limit cần xử lý đúng. |
| **PBKDF2-HMAC** | PRF, iterations, dklen. | CPU; bộ nhớ tương đối thấp. | Iterations cao và số request lớn gây CPU exhaustion. |

Argon2id là lựa chọn ưu tiên phổ biến cho password hashing mới khi nền tảng hỗ trợ và policy cho phép; bcrypt, scrypt và PBKDF2 vẫn có thể xuất hiện trong hệ thống legacy hoặc yêu cầu tương thích. **Tất cả đều cần giới hạn concurrency và admission control.**

### Ước lượng bộ nhớ Argon2id

Nếu Argon2id dùng memory_cost = 65536 KiB, một phép KDF có vùng nhớ theo tham số khoảng 64 MiB.

| Verify đồng thời | Vùng nhớ KDF ước lượng |
| ---: | ---: |
| 1 | 64 MiB |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 16 | 1 GiB |
| 32 | 2 GiB |
| 64 | 4 GiB |

Đây là **ước lượng phần memory cost**, không phải peak RSS chính xác. Còn có heap runtime, thread stack, allocator/native overhead, DB connection pool, web server, cache và hệ điều hành. Đo RSS/working set thật trên image và máy production.

### Ước lượng vùng nhớ scrypt

Với scrypt, vùng nhớ lõi thường được ước lượng:

\[
M \approx 128 \times N \times r \quad \text{byte}.
\]

Ví dụ N = 32768 và r = 8:

\[
128 \times 32768 \times 8 = 33{,}554{,}432 \text{ byte} \approx 32 \text{ MiB}.
\]

Công thức là ước lượng vùng nhớ chính, chưa tính overhead và giới hạn riêng của provider. Không suy ra toàn bộ memory từ p bằng một công thức đơn giản áp dụng cho mọi implementation.

### CPU và cost

- Với **bcrypt**, tăng cost lên một đơn vị thường làm công việc tăng gần gấp đôi trong cùng implementation.
- Với **PBKDF2**, iterations tăng làm số vòng HMAC tăng tương ứng gần tuyến tính.
- Với **Argon2id**, t tăng thêm pass; m tăng vùng nhớ; p ảnh hưởng lanes và parallelism.
- Với **scrypt**, N/r/p cùng tác động tới CPU, memory và tổng công việc.

Đừng chỉ benchmark một phép verify đơn lẻ. **DoS xuất hiện ở concurrency và tổng tải**, nên phải đo khi nhiều request cùng chạy trên số node còn lại.

## 3. Xác định ngân sách tài nguyên trước khi mở endpoint

Một hệ thống cần có ngân sách cho KDF, không để số request đồng thời được quyết định bởi số kết nối HTTP.

Giả sử một instance có 2 GiB memory có thể dành riêng cho KDF sau khi trừ heap, web server, DB pool và safety margin. Với profile Argon2id khoảng 64 MiB, ngân sách lý thuyết chỉ cho 32 phép đồng thời; thực tế phải thấp hơn để giữ khoảng dự phòng.

Ví dụ minh họa:

~~~text
Container memory limit:        4 GiB
Runtime + web + DB pools:      1.2 GiB
OS/native safety reserve:      0.8 GiB
KDF budget:                    2.0 GiB

Argon2id memory_cost:          64 MiB
Theoretical slots:             32
Configured max in-flight:      16
Remaining headroom:            dành cho variance/other overhead
~~~

Các số trên không phải cấu hình khuyến nghị phổ quát. Dùng benchmark và tải thật để chọn max in-flight, không chia memory limit cho memory_cost rồi dùng toàn bộ phần thương.

### Phân biệt các giới hạn

| Giới hạn | Phạm vi | Mục đích |
| --- | --- | --- |
| **Request body/input limit** | Mỗi HTTP request. | Không để payload cực lớn tiêu thụ parser/memory. |
| **Per-IP rate limit** | Một nguồn mạng đã xác minh. | Giảm bot/nguồn gửi dồn dập. |
| **Per-identifier rate limit** | Định danh đã canonicalize hoặc HMAC key. | Chống thử nhiều mật khẩu cho cùng account. |
| **Global endpoint budget** | Toàn dịch vụ/cụm. | Chặn tổng số công việc đắt tiền. |
| **Per-process KDF semaphore** | Một process/container. | Bảo vệ RAM/CPU cục bộ ngay cả khi Redis down. |
| **Bounded queue** | Worker pool. | Không nhận nhiều công việc hơn khả năng xử lý. |
| **DB connection/query budget** | Storage. | Tránh DoS chuyển từ KDF sang DB. |
| **Email/SMS budget** | Signup/reset. | Chặn lạm dụng provider ngoài KDF. |

**Rate limit và KDF semaphore giải quyết hai vấn đề khác nhau.** Một IP có thể nằm dưới quota nhưng hàng nghìn IP cùng gửi request; do đó vẫn cần global budget và local concurrency cap.

## 4. Admission control: chặn trước khi gọi KDF

Admission control quyết định một request có được phép đi vào công việc tốn tài nguyên hay không. Nên đặt nó sau những kiểm tra rẻ và đáng tin cậy, **trước password verify/hash**.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Giới hạn body và password input"]
    B --> C["Xác minh trusted proxy/client IP"]
    C --> D["Rate limit IP + identifier"]
    D -->|"Reject"| R["429 / response theo policy"]
    D -->|"Admit"| E["Global KDF budget"]
    E -->|"Full"| Q["Bounded queue hoặc 503"]
    E -->|"Slot available"| F["Load credential + validate stored parameters"]
    F --> G["Local KDF semaphore"]
    G -->|"No slot"| Q
    G -->|"Slot"| H["Verify đúng scheme/salt/cost"]
    H --> I["Account/MFA/revision/session policy"]
    I --> J["Kết quả xác thực"]
~~~

Thứ tự thực tế có thể điều chỉnh để cân bằng account enumeration và chi phí DB lookup, nhưng **không được để KDF chạy trước khi có giới hạn tài nguyên**. Một số kiến trúc cần lookup credential trước để chọn verifier; khi đó phải đặt global/per-IP limiter trước lookup, rồi kiểm tra parameter guard và semaphore trước KDF.

### Admission phải dùng thông tin đáng tin

- IP client phải lấy từ **trusted reverse proxy/gateway** đã cấu hình; không tin header X-Forwarded-For do client tự gửi.
- Account identifier phải canonicalize theo cùng quy tắc signup/login/reset.
- Scheme, cost và profile phải lấy từ **credential record phía server**, không lấy từ request body.
- Tenant quota lấy từ identity đã được xác thực hoặc mapping tin cậy; không để client tự khai tenant khác để né giới hạn.
- Queue slot và concurrency budget phải do service control, không dựa vào số connection mà load balancer đang mở.

### Không dùng lockout vĩnh viễn như rate limiter

Nếu mỗi lần password sai làm account bị khóa cứng, attacker có thể cố tình khóa tài khoản nạn nhân. Dùng progressive throttling, cooldown, challenge hoặc risk-based step-up với policy không cho phép người chưa xác thực gây khóa vĩnh viễn dễ dàng.

## 5. Rate limiting nhiều lớp

Không có một limiter duy nhất chống được mọi hình thức DoS.

| Lớp | Key/đơn vị | Mục tiêu | Hạn chế |
| --- | --- | --- | --- |
| **Edge/WAF** | IP, network, route. | Chặn lưu lượng lớn trước khi vào app. | NAT/proxy có thể gom nhiều người dùng; IP xoay vòng né được. |
| **Per-IP** | IP đã xác minh. | Giảm bot từ một nguồn. | Botnet phân tán có nhiều IP. |
| **Per-identifier** | HMAC của normalized username/email. | Giới hạn thử cùng account. | Attacker đổi identifier; key cần bảo vệ. |
| **Per-device/risk** | Device/session signal đã được phép thu thập. | Bổ sung tín hiệu cho bot/automation. | Có thể giả mạo; cần xem xét riêng tư. |
| **Global KDF budget** | Tổng KDF operations/in-flight. | Bảo vệ tài nguyên đắt tiền. | Có thể làm từ chối cả user hợp lệ nếu quá thấp. |
| **Per-tenant quota** | Tenant ID đáng tin. | Tránh một tenant chiếm toàn bộ capacity. | Cần fairness và chính sách ưu tiên. |
| **Email/SMS quota** | Recipient HMAC, IP, provider. | Chặn reset/signup abuse. | Không được lộ account existence. |

### HMAC identifier làm limiter key

Không nên dùng raw email/username trong Redis key, metrics hoặc log. Một lựa chọn là:

~~~text
normalized_identifier
    -> HMAC(limiter_secret, normalized_identifier)
    -> opaque_identifier_key
~~~

HMAC key phải được bảo vệ và version hóa. Hash thường của email không đủ che giấu nếu identifier dễ đoán vì attacker có thể dựng dictionary. Opaque HMAC key vẫn là dữ liệu có thể liên kết; cần retention ngắn và giới hạn quyền truy cập.

### Không để rate limiter trở thành side channel

Nếu account tồn tại có quota riêng còn account không tồn tại không có quota, response 429 có thể giúp enumeration. Áp dụng limiter theo identifier **cho cả định danh chưa tồn tại**, với phản hồi công khai chung theo policy. Nội bộ vẫn có thể phân biệt để điều tra nhưng không đưa thông tin account existence vào response.

## 6. Local semaphore và queue hữu hạn

Rate limit phân tán có thể bị mất state khi Redis failover, mạng partition hoặc service không truy cập được. Vì vậy **mỗi process vẫn cần local KDF semaphore** để không cấp phát RAM vô hạn.

Mẫu Python minh họa:

~~~python
import threading
from contextlib import contextmanager


class KdfCapacityExceeded(Exception):
    pass


class KdfBudget:
    def __init__(self, max_inflight: int):
        self._slots = threading.BoundedSemaphore(max_inflight)

    @contextmanager
    def acquire(self, timeout_seconds: float):
        acquired = self._slots.acquire(timeout=timeout_seconds)
        if not acquired:
            raise KdfCapacityExceeded()

        try:
            yield
        finally:
            self._slots.release()


# Giá trị minh họa; phải benchmark theo memory_cost, RAM và tải.
kdf_budget = KdfBudget(max_inflight=8)


def verify_password(verifier, encoded_hash, candidate):
    with kdf_budget.acquire(timeout_seconds=0.05):
        return verifier.verify(encoded_hash, candidate)
~~~

**Semaphore chỉ giới hạn một process**, không phải toàn cluster. Nếu chạy 10 instance và mỗi instance có 8 slot, tổng lý thuyết vẫn có thể lên tới 80 phép KDF. Global admission control và autoscaling policy phải tính tổng này; local semaphore là lớp cuối cùng bảo vệ mỗi container.

### Queue phải có giới hạn

Nếu mọi request không lấy được slot đều được đẩy vào queue không giới hạn, server chỉ trì hoãn lúc cạn RAM chứ không giải quyết DoS.

- Đặt **max queue length** và **max wait time**.
- Queue có thể ưu tiên login tương tác hơn batch rehash, nhưng không để một nhóm ưu tiên chiếm hết capacity.
- Khi queue đầy, từ chối nhanh theo response policy; không giữ request mở hàng chục giây vô hạn.
- Đảm bảo cancellation/timeout giải phóng slot khi client disconnect; một số native KDF không thể cancel giữa chừng, nên phải để worker hoàn tất và không giả vờ đã thu hồi RAM.
- Theo dõi queue wait riêng với KDF duration.
- Không retry tự động một request verify đã bị từ chối vì capacity.

## 7. Không tin parameter KDF do client cung cấp

Một lỗi thiết kế nguy hiểm là cho request body chọn memory_cost, time_cost, bcrypt cost, scrypt N/r/p hoặc PBKDF2 iterations:

~~~json
{
  "username": "demo@example.test",
  "password": "candidate",
  "memory_cost": 2097152,
  "time_cost": 999
}
~~~

Server có thể bị ép cấp phát bộ nhớ cực lớn hoặc chạy KDF lâu hơn dự kiến. **KDF parameters là quyết định của server và metadata của credential**, không phải option của client.

### Hai luồng phải tách biệt

**Khi tạo hash mới:**

- Dùng policy hiện hành do server quản lý.
- Sinh salt mới bằng CSPRNG/thư viện.
- Chọn Argon2id (hoặc KDF được policy cho phép) với parameters đã benchmark.
- Lưu encoded hash/metadata và policy/input profile version.

**Khi verify hash đã lưu:**

- Đọc scheme, variant, salt và cost từ credential record.
- Chỉ chấp nhận scheme/format/version nằm trong allowlist.
- Kiểm tra giới hạn resource trước khi gọi KDF.
- Verify bằng đúng tham số đã lưu.
- Chỉ sau khi match mới cân nhắc rehash bằng policy mới.

### Parameter guard

Một bản ghi PHC hỏng hoặc bị sửa có thể khai memory/time quá lớn. Guard phải từ chối trước KDF:

~~~python
def guard_argon2_params(info):
    # Các ngưỡng chỉ minh họa, cần khớp policy và legacy inventory.
    if info.scheme != "argon2id":
        raise ValueError("Unsupported scheme")
    if info.version != 19:
        raise ValueError("Unsupported Argon2 version")
    if not (8 * 1024 <= info.memory_kib <= 256 * 1024):
        raise ValueError("Memory outside approved range")
    if not (1 <= info.time_cost <= 10):
        raise ValueError("Time cost outside approved range")
    if not (1 <= info.parallelism <= 8):
        raise ValueError("Parallelism outside approved range")
    if not (8 <= info.salt_len <= 64):
        raise ValueError("Invalid salt length")
    if not (16 <= info.hash_len <= 64):
        raise ValueError("Invalid digest length")
~~~

Các giới hạn trên là **ví dụ minh họa**, không phải tiêu chuẩn universal. Nếu legacy inventory có hash hợp lệ ngoài ngưỡng, cần xử lý migration có chủ đích thay vì cho phép parameter vô hạn hoặc chặn hàng loạt người dùng mà không có recovery.

Với scrypt cần kiểm tra N là lũy thừa 2 theo API phổ biến, r/p/dklen là số nguyên và trong allowlist; với PBKDF2 cần allowlist PRF và iterations; với bcrypt cần kiểm tra prefix/version và cost. Không chỉ dựa vào regex để kết luận hash hợp lệ; verify bằng thư viện được hỗ trợ.

## 8. Giới hạn kích thước password input và request body

Password hashing có thể bị lạm dụng ngay cả trước khi vào KDF nếu ứng dụng nhận chuỗi rất lớn, parse JSON lớn hoặc chuyển đổi Unicode nhiều lần.

Nên có:

- Giới hạn HTTP body ở gateway và application.
- Giới hạn số ký tự/byte của password input theo policy, có tính tới Unicode encoding.
- Không âm thầm truncate password; truncate có thể làm hai mật khẩu khác nhau trở thành cùng input.
- Không trim khoảng trắng hoặc normalize Unicode tùy tiện nếu input profile không quy định.
- Dùng cùng input preparation cho signup, login, change và reset.
- Giới hạn kích thước username/email, header và các field khác trước lookup.
- Tránh tạo nhiều bản sao của password bytes trong log/trace/exception.
- Không giữ password input trong queue lâu hơn cần thiết; không persist vào message broker.

### Giới hạn phải tương thích với người dùng hiện tại

Nếu ứng dụng trước đây cho phép password rất dài, đặt giới hạn mới thấp hơn có thể khiến người dùng hợp lệ không đăng nhập được. Cần kiểm tra contract hiện có, chọn giới hạn đủ cao theo policy, thông báo khi tạo/đổi mật khẩu và có kế hoạch hỗ trợ legacy.

**Không dùng bcrypt 72-byte truncation như cơ chế giới hạn input chung.** Nhiều bcrypt implementation có giới hạn 72 byte hoặc xử lý khác nhau giữa phiên bản. Phải tuân theo thư viện cụ thể và có input profile tương thích; không tự cắt mật khẩu.

## 9. Dummy verification chống enumeration có thể trở thành DoS multiplier

Một số hệ thống dùng dummy Argon2id hash khi username không tồn tại để giảm timing side channel. Điều này có thể hữu ích, nhưng attacker có thể gửi vô số username ngẫu nhiên để buộc server chạy dummy KDF mỗi lần.

**Anti-enumeration và DoS protection phải được thiết kế cùng nhau.**

~~~text
Request chưa qua admission control
    -> không chạy real KDF hoặc dummy KDF

Request được admission control
    -> account tồn tại: verify stored hash đã guard
    -> account không tồn tại: verify dummy hash đã provision

Cả hai nhánh
    -> response generic theo policy
    -> metrics nội bộ phân biệt dummy/real, không lộ ra public
~~~

### Quy tắc với dummy hash

- Tạo dummy hash **một lần khi provisioning/deploy**, không tạo mới cho mỗi request.
- Dùng profile được phê duyệt và cập nhật có kiểm soát khi policy thay đổi.
- Không để client chọn dummy scheme/cost.
- Dummy verification đi qua **cùng semaphore, global KDF budget, rate limit và timeout** như real verification.
- Ghi metric dummy invocation để biết tỷ lệ tải do nhánh này tạo ra.
- Không để dummy hash có thể tạo session hoặc được lưu như credential của account giả.
- Nếu service dùng nhiều legacy schemes/cost, dummy Argon2id đơn lẻ không đảm bảo timing equalization hoàn hảo; cần đánh giá threat model và migration.
- Không chạy mọi KDF legacy trên mỗi request để cân bằng timing; chi phí có thể trở thành DoS.

Có thể trả generic throttled/service-busy response trước KDF khi admission budget cạn. Điều này không tiết lộ account existence nếu quyết định được đưa ra **trước khi phân nhánh theo credential** và áp dụng nhất quán. Không dùng dummy KDF vô hạn chỉ để cố giữ timing giống nhau khi máy chủ đã quá tải.

## 10. Bảo vệ mọi endpoint có thể tạo KDF workload

Không chỉ login mới gọi password hashing:

| Endpoint | KDF operation | Cách bảo vệ |
| --- | --- | --- |
| **Login** | Verify hash đã lưu. | Rate limit, parameter guard, semaphore, queue bounded. |
| **Signup** | Hash password mới. | IP/identifier/global quotas, email abuse control, KDF budget. |
| **Password change** | Verify password cũ + hash password mới. | Có thể chạy hai KDF; kiểm soát tổng chi phí, step-up và rate limit. |
| **Password reset** | Hash password mới sau token verification. | Token one-time, rate limit, KDF budget, outbox. |
| **Account recovery** | Có thể hash password mới hoặc verify credential. | Throttle theo account/IP và recovery state. |
| **Rehash-on-login** | Verify cũ + hash mới. | Không chạy rehash không giới hạn; đo tổng KDF per flow. |
| **Admin credential rotation** | Hash password mới hoặc service secret. | Admin quota, audit, worker concurrency. |
| **Migration batch** | Có thể hash dữ liệu hoặc thực hiện verify thử nghiệm. | Không thể rehash password hash cũ nếu không có password gốc; giới hạn batch và tránh production path. |

Password change có thể gồm **một verify + một hash mới**; rehash-on-login cũng có thể gồm **verify + hash mới**. Vì vậy một request thành công có thể tiêu thụ gần gấp đôi công việc so với mismatch. Dashboard cần đo **KDF operations per flow** và tách operation=verify/hash_new/rehash.

### Ưu tiên công việc

- **Interactive login verify:** ưu tiên đủ để không làm người dùng hợp lệ chờ vô hạn.
- **Password change/reset:** quan trọng nhưng cần quota/queue rõ.
- **Background migration/rehash:** ưu tiên thấp hơn, có thể pause khi auth traffic tăng.
- **Synthetic health checks:** tần suất thấp và được giới hạn.

Không để background migration chiếm hết RAM khi login traffic tăng; cũng không để một nhóm endpoint ưu tiên có thể tiêu thụ toàn bộ KDF pool.

## 11. Fairness và multi-tenant: tránh một khách hàng chiếm hết capacity

Trong hệ thống SaaS, một tenant lớn hoặc bị tấn công có thể sử dụng phần lớn KDF slots. Nếu chỉ có global limit, tenant đó có thể làm tenant khác không đăng nhập được.

Các lớp fairness:

1. **Global ceiling:** tổng in-flight KDF của cụm không vượt ngân sách an toàn.
2. **Per-tenant quota:** giới hạn một tenant chiếm bao nhiêu phần capacity; tenant identity phải đáng tin.
3. **Per-IP/account limits:** giảm nguồn abuse nhỏ lẻ.
4. **Weighted fair queue:** chia lượt phục vụ theo trọng số/loại account đã được policy phê duyệt.
5. **Reserved capacity:** giữ một phần slot cho admin/security-critical hoặc recovery nếu có yêu cầu rõ.
6. **Queue isolation:** background rehash không chặn interactive login.
7. **Noisy-neighbor metrics:** đo throughput/rejection theo tenant cohort bằng nhãn cardinality đã kiểm soát.

**Không để client tự khai tenant ID** để chọn quota. Dùng tenant mapping từ domain/session/token đã xác thực hoặc lookup server-side. Với login trước xác thực, phải thiết kế cách phân bổ công bằng mà không tiết lộ account existence.

Fairness không đồng nghĩa bỏ giới hạn toàn cục. Một tenant có quota riêng nhưng tổng cluster không có global ceiling vẫn có thể làm hệ thống OOM.

## 12. Autoscaling và failover không tự giải quyết KDF DoS

Khi KDF queue tăng, autoscaler có thể tạo thêm pod. Tuy nhiên Argon2id cần RAM và native CPU; khởi động pod mới mất thời gian, node pool có thể hết capacity, và mọi pod mới lại làm tăng số phép KDF có thể chạy đồng thời.

### Những lỗi autoscaling thường gặp

- **Scale theo CPU đơn lẻ:** Argon2id có thể bị giới hạn RAM trước CPU; CPU còn thấp nhưng container đã sát memory limit.
- **Scale theo queue không giới hạn:** attacker tạo queue dài, autoscaler tiếp tục thêm worker, chi phí hạ tầng tăng mà backlog vẫn tăng.
- **Scale out nhưng không có global budget:** tổng concurrency tăng theo số pod, vô tình tăng mức tải KDF.
- **Scale-in quá nhanh:** đang có KDF chạy bị terminate, tạo retry/latency và làm request hợp lệ thất bại.
- **Failover dồn traffic:** số node giảm một nửa, nhưng limiter và per-process semaphore vẫn giữ giá trị cũ; node còn lại OOM.
- **Cross-region cold start:** region dự phòng chưa warm library/secret hoặc không đủ memory capacity.

### Quy tắc scaling

- Đặt **max cluster KDF budget** dựa trên RAM/CPU toàn cụm và policy KDF.
- Khi thêm pod, phân bổ lại slot có kiểm soát; không nhân global concurrency vô hạn.
- Scale dựa trên **queue wait, KDF in-flight, RSS, CPU, rejection và latency**, không chỉ một metric.
- Có N-1/region-loss capacity test và giới hạn tải trong failover.
- Drain pod trước khi terminate; không cắt ngang native KDF nếu có thể.
- Có admission control ở gateway để queue không phình trong thời gian autoscaling.
- Nếu capacity cạn, trả 429/503 có retry guidance phù hợp, không bypass KDF.
- **Không tự hạ m/t/p hoặc cost khi scale thiếu.** Policy change cần review, benchmark và rollout riêng.

## 13. Retry, timeout và circuit breaker

Khi KDF hoặc dependency chậm, client/gateway có thể tự retry. Nếu mỗi lần retry đều gọi một KDF mới, một thao tác login ban đầu có thể biến thành nhiều lần tiêu thụ CPU/RAM.

- Không retry tự động **password verify** chỉ vì KDF chậm hoặc bị từ chối do capacity.
- Retry DB lookup có thể phù hợp theo policy, nhưng không lặp toàn bộ auth flow nếu không biết trạng thái request trước.
- Dùng timeout ở gateway/application và queue wait timeout; một native KDF đã bắt đầu có thể không dừng ngay khi client disconnect.
- Tránh retry storm bằng exponential backoff có jitter ở thành phần nội bộ có quyền retry.
- Circuit breaker nên dừng nhận thêm công việc khi dependency/worker pool đang không đáp ứng, không mở bypass verifier.
- Phân biệt 429 do rate limit với 503 do service capacity/dependency; response public vẫn không tiết lộ account existence.
- Có idempotency/operation ID cho password reset/change và outbox; timeout sau commit không được khiến server ghi lại credential mù quáng.

**Không xếp request verify vào queue vô hạn để chờ capacity hồi phục.** Queue là bộ đệm hữu hạn, không phải nơi cất DoS.

## 14. Overload response: từ chối có kiểm soát, không hạ cấp KDF

Khi admission control từ chối request, hệ thống nên dùng response đã được thiết kế:

| Nguyên nhân | Response có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Per-IP/identifier quota exceeded | 429 Too Many Requests. | Không làm lộ account existence; áp dụng nhất quán cho identifier. |
| Global KDF capacity exhausted | 503 Service Unavailable hoặc 429 theo API contract. | Không gọi KDF; có thể cung cấp Retry-After nếu phù hợp. |
| Queue full/wait timeout | 503 hoặc response overload chung. | Không giữ connection vô hạn. |
| DB/KMS dependency unavailable | 503. | Không giả thành password mismatch hoặc bỏ pepper. |
| Hash format invalid/unsupported | Generic auth failure public; alert nội bộ. | Fail closed, không fallback yếu. |
| Password mismatch | 401 generic invalid credentials. | Không tiết lộ account status. |

Không phải lúc nào cũng cần trả 429 cho mọi tình huống. Điều quan trọng là **response không phân biệt account tồn tại/không tồn tại trong cùng nhóm trạng thái**, và không cấp session khi KDF chưa được xác minh.

### Không dùng 200 giả

Một số hệ thống trả HTTP 200 với thông báo chung cho mọi login failure nhằm chống enumeration. Có thể thiết kế như vậy theo contract, nhưng không được dùng 200 để che một request **chưa hề chạy KDF do quá tải** rồi ghi nhận như password mismatch. Nội bộ phải phân biệt throttled, capacity reject, dependency error và mismatch.

## 15. Metrics để phát hiện KDF DoS sớm

Tối thiểu nên có:

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| auth_kdf_operations_total{operation,scheme,result} | Counter | Tổng verify/hash/rehash theo kết quả. |
| auth_kdf_duration_seconds{operation,scheme} | Histogram | Thời gian thực thi KDF. |
| auth_kdf_queue_wait_seconds{operation} | Histogram | Thời gian chờ slot trước khi KDF chạy. |
| auth_kdf_inflight{operation} | Gauge | Số phép KDF đang chạy tại process. |
| auth_kdf_queue_depth{pool} | Gauge | Công việc đang chờ trong queue hữu hạn. |
| auth_kdf_capacity_rejected_total{reason} | Counter | Request bị từ chối trước KDF. |
| auth_kdf_memory_rss_bytes | Gauge | Bộ nhớ process/container đang dùng. |
| auth_kdf_oom_restarts_total | Counter | Số lần container bị OOM/restart. |
| auth_rate_limit_decisions_total{control,decision} | Counter | Allow/throttle/degraded decisions. |
| auth_login_terminal_total{result} | Counter | Kết quả cuối của luồng login đã dedup. |
| auth_password_rehash_total{result} | Counter | Attempt/committed/conflict/failed. |
| auth_dependency_errors_total{dependency} | Counter | DB, Redis, KMS, session provider errors. |

Labels phải là enum hữu hạn: scheme, operation, result, pool, region/service đã giới hạn. **Không dùng username, email, IP đầy đủ, tenant ID tùy ý, password, hash, salt, pepper hoặc request ID làm metric label.**

### PromQL minh họa

Tỷ lệ KDF capacity rejection:

~~~promql
sum(rate(auth_kdf_capacity_rejected_total[5m]))
/
clamp_min(
  sum(rate(auth_kdf_operations_total[5m]))
  + sum(rate(auth_kdf_capacity_rejected_total[5m])),
  1
)
~~~

p95 KDF duration theo scheme:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, scheme) (
    rate(auth_kdf_duration_seconds_bucket{operation="verify"}[5m])
  )
)
~~~

Tổng KDF in-flight:

~~~promql
sum(auth_kdf_inflight)
~~~

Các query trên là **ví dụ**, cần khớp tên metric và loại histogram exporter thực tế. Nếu không có traffic hoặc scrape bị mất, hiển thị N/A/no data; đừng coi thiếu dữ liệu là 0% overload. Đo rejection riêng với mismatch: request bị từ chối trước KDF không phải password sai.

### Dấu hiệu DoS

- KDF in-flight chạm trần liên tục.
- Queue wait tăng cùng p95/p99 login.
- Capacity reject, 429/503 và OOM tăng.
- Mismatch tăng mạnh từ nhiều IP/identifier; có thể là brute force nhưng cần thêm tín hiệu.
- Dummy verify chiếm phần lớn KDF workload.
- Một tenant hoặc route chiếm phần lớn slot.
- DB lookup latency hoặc Redis limiter latency tăng trước KDF.
- Sau failover, per-instance in-flight tăng gấp đôi dù tổng request gần như không đổi.

## 16. Kiểm thử tải và chaos test

Không chỉ chạy benchmark một phép Argon2id. Phải kiểm tra **tải đồng thời, giới hạn và hành vi khi bị từ chối**.

### Ma trận kiểm thử

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Login hợp lệ với concurrency bình thường | KDF hoàn tất, p95/p99 trong SLO. |
| Nhiều password sai từ một IP | IP limiter chặn trước khi KDF vượt budget. |
| Nhiều IP thử một identifier | Identifier limiter giảm tải và không lockout vĩnh viễn nạn nhân. |
| Nhiều username ngẫu nhiên | Global KDF budget giới hạn tổng dummy/real verify. |
| Username không tồn tại | Dummy KDF (nếu dùng) đi qua cùng semaphore/queue budget. |
| Request body/password cực lớn | Bị từ chối trước parser/KDF theo input limit. |
| PHC khai m/t/p quá lớn | Parameter guard fail closed trước cấp phát KDF. |
| Hash hỏng/unsupported scheme | Không gọi fallback yếu, không tạo session. |
| Signup/reset flood | Endpoint quotas và email provider limits có hiệu lực. |
| Rehash-on-login dưới tải cao | Background/hash-new budget không chiếm hết interactive verify slots. |
| Redis failover mất counters | Local semaphore và global/edge protection còn hoạt động. |
| Một nửa auth instances chết | Node còn lại không OOM; admission giảm tải theo capacity. |
| Autoscaling chậm | Queue bounded, request bị từ chối có kiểm soát. |
| Client disconnect trong khi KDF chạy | Worker hoàn tất/giải phóng slot đúng; không rò slot. |
| Retry từ gateway | Không nhân request KDF vô hạn. |
| Một tenant gửi tải lớn | Fairness/quota ngăn chiếm toàn pool. |
| KMS/pepper outage | Fail closed cho credential cần key, không bỏ pepper. |
| Metrics exporter down | KDF controls vẫn hoạt động; telemetry outage được cảnh báo. |

### Load test theo bước

1. Dùng synthetic accounts có hash Argon2id/scrypt/bcrypt/PBKDF2 đã provision.
2. Bắt đầu với tải thấp để xác định baseline latency/RAM/CPU.
3. Tăng concurrency theo từng bước, quan sát queue, RSS và rejection.
4. Tạo traffic sai mật khẩu từ một IP, nhiều IP và nhiều identifier.
5. Tạo signup/reset/rehash traffic cùng lúc login.
6. Mô phỏng mất Redis và một phần auth nodes.
7. Xác nhận KDF budget không vượt giới hạn, queue không tăng vô hạn và node không OOM.
8. Xác nhận policy KDF vẫn giữ nguyên; request quá tải bị reject trước KDF.
9. Kiểm tra response generic và telemetry không lộ định danh/secret.
10. Đối soát metrics với số request và KDF invocations thực tế.

Không dùng password/hash production hoặc danh sách người dùng thật trong load test. Không chạy flood test trên production nếu chưa có phê duyệt, giới hạn blast radius và runbook dừng thử nghiệm.

## 17. Tình huống thực hành: login latency tăng và container OOM

Một dịch vụ dùng Argon2id với memory_cost 64 MiB. Bình thường mỗi instance giới hạn 8 verify đồng thời. Sau một đợt traffic bất thường, login p99 tăng từ dưới một giây lên nhiều giây và container bắt đầu OOM.

### Điều tra theo thứ tự

1. **Xem KDF in-flight:** có chạm 8 slot liên tục không?
2. **Xem queue depth/wait:** queue có bị tạo quá lớn không?
3. **Xem RSS:** memory peak có tương ứng với concurrency hay còn có memory leak/allocator overhead?
4. **Phân tích nguồn request:** cùng IP, nhiều IP, username ngẫu nhiên, signup/reset flood hay dummy verify?
5. **Kiểm tra limiter:** Redis có failover hoặc key/counter bị mất? Trusted proxy IP có được parse đúng?
6. **Kiểm tra parameter guard:** có record hash cost bất thường hoặc metadata không hợp lệ không?
7. **Kiểm tra gateway retry:** một request có bị lặp thành nhiều KDF operations?
8. **Kiểm tra node loss/autoscaling:** traffic có dồn lên ít instance hơn không?
9. **Giảm admission:** hạ số request được nhận vào queue/KDF theo capacity đã review; không hạ Argon2id cost.
10. **Khôi phục từ từ:** theo dõi login success, queue, RAM, rejection, rate-limit mode và MFA/session behavior.

### Hành động có thể làm

- Bật hoặc siết **global KDF admission budget**.
- Dùng edge/WAF và per-IP/per-identifier limiter với key được bảo vệ.
- Hạ queue length và queue wait timeout.
- Tạm pause background rehash/batch work.
- Giảm traffic tenant noisy-neighbor theo quota đã định.
- Scale compute/RAM nếu capacity plan cho phép, giữ concurrency ceiling an toàn.
- Trả 429/503 theo contract khi không thể nhận thêm KDF work.
- Điều tra limiter/Redis/KMS/DB dependency và triển khai fix.

### Hành động không nên làm

- Chuyển verify sang SHA-256(password).
- Tự sửa m/t/p trong PHC hoặc giảm bcrypt cost cho mọi account.
- Bỏ pepper khi KMS chậm.
- Tăng concurrency vô hạn vì muốn giữ throughput.
- Tạo queue không giới hạn và hy vọng autoscaling xử lý.
- Bỏ MFA hoặc rate limiting.
- Coi mọi capacity rejection là password mismatch.

**Khôi phục availability bằng cách quản lý admission và capacity**, không bằng cách thay đổi ngầm mức bảo vệ password.

## 18. Checklist production

1. **Benchmark từng KDF/profile** trên phần cứng production; đo cả single request lẫn concurrency, p95/p99 và peak RSS.
2. **Tính KDF memory budget** từ container limit, runtime overhead và safety reserve; không dùng toàn bộ RAM cho slots.
3. **Đặt global và per-process KDF ceilings**, semaphore và queue hữu hạn.
4. **Rate limit trước KDF** theo IP đáng tin, normalized identifier, endpoint và global capacity.
5. **Không lấy KDF parameters từ client**; stored metadata phải được allowlist và guard trước verify.
6. **Giới hạn request body/password input** nhưng không truncate hoặc normalize password ngoài input profile.
7. **Bảo vệ login, signup, change, reset, recovery và rehash** vì tất cả đều có thể gọi KDF.
8. **Dummy verification có budget** và đi qua cùng limiter/semaphore; đo tải dummy riêng.
9. **Không dùng account lockout vĩnh viễn** như biện pháp chống brute force; tránh attacker gây DoS nạn nhân.
10. **Fairness theo tenant/route/operation**, có global ceiling và reserved capacity được duyệt.
11. **Tách interactive verify khỏi background rehash/hash-new**, pause batch khi auth load cao.
12. **Autoscaling/failover có N-1 capacity plan**; không tự nhân concurrency theo số pod hoặc hạ KDF cost.
13. **Retry/timeouts/circuit breakers có giới hạn**, không tạo retry storm hay queue vô hạn.
14. **Overload response rõ ràng**: 429/503 theo contract, không cấp session khi chưa verify.
15. **Metrics bao gồm in-flight, queue, duration, RSS, rejection, OOM và limiter state**, không chứa identifier/secret.
16. **Load/chaos test** với synthetic accounts, nhiều IP, username ngẫu nhiên, Redis outage, node loss và retry.
17. **Failover không làm mất rate limits hoặc key policy**; KMS/pepper lỗi thì fail closed theo thiết kế.
18. **Không tự downgrade Argon2id/bcrypt/scrypt/PBKDF2** để đạt availability; thay đổi policy phải review, benchmark và rollout có version.

**Ghi nhớ:** DoS qua password hashing xuất hiện khi attacker buộc server thực hiện quá nhiều phép KDF đắt tiền, đặc biệt với Argon2id/scrypt memory-hard. Hệ thống cần **admission control trước KDF, rate limiting nhiều lớp, parameter guard, local/global concurrency budget, queue hữu hạn, fairness, overload response và quan sát CPU/RAM/latency**. Dummy verification giúp giảm account enumeration nhưng cũng tiêu thụ tài nguyên nên phải có cùng giới hạn. Khi tải vượt khả năng, từ chối request có kiểm soát vẫn giữ được mức bảo vệ của password hash; âm thầm hạ cost hoặc bỏ kiểm tra sẽ tạo ra rủi ro lớn hơn.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [Python argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [Python hashlib — scrypt and PBKDF2](https://docs.python.org/3/library/hashlib.html), [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/), [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Các con số capacity trong bài là ví dụ; phải benchmark và xác nhận theo runtime, thư viện KDF, container limit và lưu lượng thật trước khi triển khai.
