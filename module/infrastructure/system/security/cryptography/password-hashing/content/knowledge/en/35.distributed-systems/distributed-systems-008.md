# Đo latency toàn hệ thống

Một lần đăng nhập có thể chỉ mất **150 ms để kiểm tra mật khẩu bằng Argon2id** nhưng người dùng lại phải chờ **800 ms** mới thấy ứng dụng phản hồi. Nguyên nhân có thể nằm ở mạng, API gateway, hàng đợi xác minh, truy vấn database, kiểm tra MFA, kho session hoặc tài nguyên máy chủ bị tranh chấp. Nếu chỉ đo thời gian chạy `hash`/`verify`, nhóm phát triển sẽ bỏ sót phần lớn trải nghiệm thực tế và có thể tối ưu sai chỗ.

Bài **“Đo latency toàn hệ thống”** thuộc chương **Hệ thống phân tán** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Chúng ta sẽ đo từ góc nhìn người dùng đến từng thành phần trong luồng đăng nhập, kết hợp **distributed tracing, metrics, p95/p99, hàng đợi, đồng hồ đơn điệu, giới hạn đồng thời** và phép đo chi phí của **Argon2id, bcrypt, scrypt, PBKDF2**. Bài cũng giải thích cách đánh giá việc tăng work factor, nâng cấp hash và bảo vệ hệ thống trước dò đoán mật khẩu mà không làm lộ bí mật qua công cụ quan sát.

> **Nguyên tắc:** Latency của một request xác thực là thời gian trên **đường đi tới kết quả mà người dùng nhận được**, không chỉ là thời gian tính password KDF. Đo **end-to-end** và **theo từng giai đoạn**, dùng các số liệu thống kê có ý nghĩa với tải phân tán; luôn ghi nhận **lỗi, request bị hạn chế và đuôi phân bố** thay vì chỉ tối ưu giá trị trung bình.

## 1. Latency nào cần đo?

Trước khi đo phải định nghĩa **điểm bắt đầu**, **điểm kết thúc**, **đơn vị** và **tập request**. Cùng một hệ thống có thể báo các con số rất khác nhau mà không ai sai về mặt đo đạc.

| Chỉ số | Bắt đầu | Kết thúc | Trả lời câu hỏi |
| --- | --- | --- | --- |
| **User-perceived latency** | Người dùng nhấn Đăng nhập/gửi biểu mẫu | UI nhận phản hồi và hiển thị trạng thái | Người dùng chờ bao lâu? |
| **Network / edge latency** | Request rời browser | Gateway nhận / response tới client | Mạng, TLS, edge có chậm không? |
| **API/server request latency** | Server nhận request ở ranh giới được định nghĩa | Server gửi xong phản hồi | Backend chịu trách nhiệm bao lâu? |
| **Authentication service latency** | Auth service nhận yêu cầu | Auth service trả kết quả | Bên trong dịch vụ xác thực chậm ở đâu? |
| **Repository/DB latency** | Bắt đầu truy vấn credentials | Nhận đủ dữ liệu hoặc lỗi | Tra cứu/cập nhật credential có chậm không? |
| **KDF verification latency** | Bắt đầu gọi Argon2id/bcrypt/scrypt/PBKDF2 | Verifier hoàn tất hoặc ném lỗi | Mỗi phép xác minh tiêu tốn bao lâu? |
| **Queue wait** | Request được đưa vào hàng đợi/admission | Được phép bắt đầu công việc | Đang chờ CPU/RAM/worker bao lâu? |
| **MFA/IdP latency** | Gọi bước xác thực ngoài | Nhận kết quả bước đó | Phụ thuộc ngoài ảnh hưởng thế nào? |
| **Session persistence latency** | Bắt đầu tạo/lưu phiên | Session được xác nhận theo policy | Có chậm ở kho session/DB không? |

### 1.1. Phạm vi đo phải ghi rõ

Một biểu đồ ghi “Login p95 = 400 ms” vẫn còn mơ hồ:

- Đo ở **browser**, gateway hay auth service?
- Bao gồm **MFA** hay chỉ **bước nhập mật khẩu**?
- Chỉ tính login **thành công**, hay gồm mật khẩu sai, account không tồn tại và request bị 429?
- Có tính **queue time**, connection time và thời gian đợi tài nguyên Argon2id không?
- Dữ liệu từ **một instance** hay tổng hợp mọi vùng/instance?
- Khoảng thời gian lấy mẫu là 5 phút, một ngày hay toàn đợt triển khai?

Một tên metric tốt cần có **mô tả ngữ nghĩa cố định**. Không đổi điểm bắt đầu/kết thúc khi triển khai phiên bản mới mà tiếp tục so p95 như thể dữ liệu tương thích.

### 1.2. Các luồng có đường đi khác nhau

Đăng nhập bằng mật khẩu, đăng ký, đổi mật khẩu, reset mật khẩu và đăng nhập SSO/passkey không đi qua cùng số bước.

```text
Đăng nhập bằng password:
  rate limit -> lookup credential -> verify KDF
    -> account policy -> MFA nếu cần -> session

Đăng ký:
  validate policy -> kiểm tra mật khẩu đã lộ
    -> hash KDF mới -> transaction tạo account / invitation

Đổi mật khẩu:
  re-auth bằng current password -> kiểm tra password mới
    -> hash mới -> compare-and-swap -> session policy

Reset:
  verify one-time reset token -> kiểm tra password mới
    -> hash mới -> consume token + update credential

SSO/passkey:
  giao thức identity provider / passkey
    -> account linking -> session
```

Vì vậy phải có **SLI riêng cho mỗi luồng** hoặc ít nhất **nhãn route/operation chuẩn hóa**, thay vì gộp mọi thao tác vào một metric “auth latency”.

## 2. Bản đồ đường đi end-to-end

Một ứng dụng web phân tán có thể có luồng như sau:

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant E as Edge / Gateway
    participant A as Auth Service
    participant R as Redis / Limiter
    participant D as Credential DB
    participant K as Password KDF
    participant M as MFA / Risk
    participant S as Session Store
    U->>E: POST /auth/login (TLS)
    E->>A: Forward / trace context
    A->>R: Check rate limit / backoff
    R-->>A: Allow / deny
    A->>D: Load credential + version
    D-->>A: Encoded hash / account state
    A->>K: Verify with stored scheme and cost
    K-->>A: Match / mismatch / error
    opt Password matched, further checks required
      A->>M: Account risk / MFA decision
      M-->>A: Result
      A->>S: Create or persist session
      S-->>A: Commit / acknowledgement
    end
    A-->>E: Authentication response
    E-->>U: HTTP response / cookie
```

Đường đi thực tế còn có DNS lookup, TLS handshake, load balancer, reverse proxy, service mesh, DNS giữa các service, connection pool, cache, retries và thậm chí **hàng đợi trước KDF**. Từng thành phần này có thể ảnh hưởng end-to-end latency.

### 2.1. Ví dụ một login không có bước MFA

Các con số dưới đây **giả định** và chỉ để thực hành phân tích:

| Giai đoạn trên đường tuần tự | Thời gian minh họa |
| --- | ---: |
| Browser gửi request và nhận response qua mạng (gộp hai chiều) | 70 ms |
| Edge/gateway xử lý, định tuyến | 8 ms |
| Chờ admission/worker tại auth service | 34 ms |
| Kiểm tra limiter và đọc credential DB | 22 ms |
| Argon2id verify | 145 ms |
| Account/risk policy nội bộ | 10 ms |
| Lưu session và chuẩn bị response | 13 ms |
| Browser cập nhật UI sau response | 35 ms |
| **Tổng trên đường minh họa** | **337 ms** |

Trong ví dụ này, chỉ đo Argon2id sẽ báo **145 ms**, trong khi người dùng chờ **337 ms**. Không có nghĩa hệ thống bắt buộc phải tối ưu 145 ms xuống thấp hơn: một phần **queue wait 34 ms** có thể tăng đột biến khi quá tải và tác động mạnh hơn tới p99.

**Lưu ý cách đo:** bảng đã gom tổng mạng hai chiều vào một hàng nhưng vẫn giả định các bước được quy đổi thành một **đường tuần tự không chồng lấp** để phép cộng có ý nghĩa. Với tracing thực, cần phân tích quan hệ cha–con, bước chạy song song và thời gian thực sự nằm trên **critical path**.

## 3. Critical path: không cộng tất cả các span

Trong hệ thống phân tán, nhiều hoạt động có thể chạy **song song**. Tổng thời gian của các span có thể **lớn hơn** thời gian người dùng chờ.

Giả sử sau khi đọc credential, service làm hai việc song song:

```text
                          ┌── Verify Argon2id: 160 ms ──┐
DB lookup: 20 ms ─────────┤                             ├── Session: 12 ms
                          └── Risk service: 90 ms ───────┘

Tổng elapsed sau lookup (bỏ overhead):
  20 + max(160, 90) + 12 = 192 ms

Sai nếu tính:
  20 + 160 + 90 + 12 = 282 ms
```

**Critical path** là chuỗi công việc quyết định thời điểm request hoàn tất. Những span chạy ngoài critical path vẫn tiêu thụ CPU/RAM và có thể gây cạnh tranh tài nguyên, nhưng việc cộng tất cả duration để suy ra latency sẽ gây **double counting**.

### 3.1. Ba dạng thời gian thường bị trộn

1. **Wall-clock elapsed:** thời gian thực trôi từ lúc bắt đầu tới lúc kết thúc một operation.
2. **CPU time:** tổng thời gian CPU thực thi; có thể nhỏ hơn wall-clock khi chờ I/O hoặc lớn theo tổng nhiều thread.
3. **Cumulative service time:** tổng duration của nhiều span con; có thể vượt end-to-end do chồng lấp, lồng nhau hoặc concurrency.

Để trả lời “người dùng chờ bao lâu?”, ưu tiên **elapsed time trên boundary**. Để phân tích “CPU/RAM dùng bao nhiêu?”, dùng metric tài nguyên riêng. Để xác định nguyên nhân, kết hợp **trace spans + queueing + resource metrics**.

## 4. Đo bằng đồng hồ nào?

### 4.1. Duration trong một tiến trình: dùng monotonic clock

Đừng lấy hiệu hai thời điểm hiển thị của đồng hồ hệ thống để đo duration:

```python
# Không nên dùng để benchmark elapsed time:
duration = time.time() - started_at_wall_clock
```

Đồng hồ wall clock có thể bị điều chỉnh bởi NTP, thay đổi cấu hình thời gian hoặc bước nhảy của hệ thống. Đo khoảng thời gian bên trong một process nên dùng **đồng hồ đơn điệu** như `time.perf_counter_ns()` hoặc `time.monotonic_ns()` trong Python.

```python
import time

start_ns = time.perf_counter_ns()
try:
    # call_password_verifier(...)  # Chỉ minh họa điểm đặt đo.
    pass
finally:
    elapsed_seconds = (
        time.perf_counter_ns() - start_ns
    ) / 1_000_000_000
```

`elapsed_seconds` là duration; thời điểm wall clock vẫn hữu ích để ghi nhận **event xảy ra lúc nào**, nhưng không nên dùng làm nguồn chính để tính thời gian xử lý cục bộ.

### 4.2. Tracing xuyên nhiều máy và clock skew

Hai service ở hai host có thể có sai lệch đồng hồ. Khi so timestamp bắt đầu/kết thúc của các span ở **hai máy**, timeline có thể trông như service con chạy **trước** service cha hoặc thời gian mạng âm.

Hướng xử lý:

- Dùng đồng hồ đơn điệu để tính **duration bên trong mỗi process**.
- Đồng bộ thời gian host bằng cơ chế vận hành phù hợp để timeline trace chính xác hơn.
- Hiểu rằng **monotonic clock của hai process/host không chia sẻ chung một mốc thời gian**; không lấy chênh lệch trực tiếp giữa chúng.
- Ghi trace context/correlation ID thay vì tự đo network latency bằng hiệu hai timestamp từ máy khác nhau.
- Khi cần đo RTT, đặt bộ đo ở một phía của lời gọi và đo **trọn request–response**.

Sai lệch thời gian cần được giám sát; **không** “sửa” span duration bằng cách tự cộng một offset không được hiệu chuẩn.

## 5. Instrumentation: span cho từng giai đoạn, metric cho toàn bộ lưu lượng

Một hệ thống thường cần đồng thời:

- **Metrics:** dữ liệu có thể tổng hợp cho nhiều request, dùng để theo dõi SLI/SLO và cảnh báo.
- **Distributed traces:** chuỗi span của các request cụ thể, dùng tìm nguyên nhân trên critical path.
- **Logs/audit events:** kết quả nội bộ, lỗi và sự kiện nghiệp vụ đã được lọc dữ liệu nhạy cảm.
- **Resource telemetry:** CPU, RAM, số KDF đang chạy, queue length, pool saturation.

Không nên chọn “chỉ metrics” hoặc “chỉ tracing”. Metrics giúp phát hiện vấn đề **đang xảy ra trên toàn hệ thống**; traces giúp hiểu một nhóm request **vì sao chậm**.

### 5.1. Đề xuất tên stage

```text
auth.login.total
auth.login.rate_limit
auth.login.credential_lookup
auth.login.kdf_queue_wait
auth.login.password_verify
auth.login.account_policy
auth.login.mfa_or_risk
auth.login.session_commit
auth.login.rehash_after_match
auth.login.rehash_cas
```

Không nhất thiết tạo đúng các tên này; điểm quan trọng là **tên hữu hạn, nhất quán và mang ngữ nghĩa**. Không tạo tên span kiểu `verify_alice@example.com` hoặc gắn mật khẩu, encoded hash, reset token vào attributes.

### 5.2. Python: đo stage bằng `perf_counter_ns`

Ví dụ dưới đây là **helper có thể dùng trong môi trường thử nghiệm**. Nó không chứa framework cụ thể; callback `observe_seconds` có thể đưa duration vào một histogram được khai báo ở tầng ứng dụng.

```python
from contextlib import contextmanager
from time import perf_counter_ns
from typing import Callable, Iterator


ALLOWED_STAGES = frozenset({
    "rate_limit",
    "credential_lookup",
    "kdf_queue_wait",
    "password_verify",
    "account_policy",
    "session_commit",
    "rehash_after_match",
    "rehash_cas",
})


@contextmanager
def measure_stage(
    stage: str,
    observe_seconds: Callable[[str, float], None],
) -> Iterator[None]:
    if stage not in ALLOWED_STAGES:
        raise ValueError("Unsupported telemetry stage")
    started = perf_counter_ns()
    try:
        yield
    finally:
        duration_seconds = (perf_counter_ns() - started) / 1e9
        observe_seconds(stage, duration_seconds)


# Fake collector dùng cho bài học, không chứa mật khẩu/account ID.
measured: list[tuple[str, float]] = []

with measure_stage(
    "credential_lookup",
    lambda label, seconds: measured.append((label, seconds)),
):
    fake_database_lookup = {"scheme": "argon2id"}  # Dữ liệu giả.

assert measured[0][0] == "credential_lookup"
assert measured[0][1] >= 0
```

Phần `finally` bảo đảm vẫn ghi duration khi operation **ném lỗi**. Trong production cần thêm **outcome/error classification** theo nhóm hữu hạn, nhưng không log toàn bộ exception chứa password, hash hoặc SQL parameters. Nếu metric backend bị lỗi, luồng xác thực không nên vô tình thay đổi kết quả chỉ vì helper telemetry ném exception; adapter quan sát phải có hợp đồng lỗi riêng.

### 5.3. Đặt bộ đo quanh đúng phạm vi

Ví dụ pseudocode:

```text
start total_request_timer
  record rate_limit timer
  read credential with DB timer
  wait for KDF permit with queue_wait timer
  verify encoded hash with password_verify timer
  classify result
  on MATCH:
      account/MFA timers
      optionally rehash timer + CAS timer
      session_commit timer
end total_request_timer
```

Nếu `password_verify` bao gồm cả thời gian chờ semaphore, kết quả không còn là thời gian chạy **KDF thuần**. Phải đặt timer **sau khi có permit** nếu muốn đo computation, và dùng timer **riêng cho queue wait**. Đồng thời đo tổng thời gian người dùng chờ, vì việc tách stage không được làm mất toàn bộ latency.

## 6. Distributed tracing: nối các service mà không lộ bí mật

Một request có thể đi qua edge, auth service, Redis, database, IdP, session store. **Trace ID và span ID** giúp liên kết hoạt động ở các service; các chuẩn lan truyền context như `traceparent` có thể được dùng theo cấu hình tracing được tổ chức phê duyệt.

### 6.1. Một trace minh họa

```text
Trace: <opaque-trace-id>

POST /auth/login                     420 ms
├── edge.forward                      12 ms
└── auth.login                       396 ms
    ├── limiter.read                    5 ms
    ├── credentials.lookup             24 ms
    ├── kdf.admission_wait             85 ms
    ├── password.verify              170 ms
    ├── account.policy                14 ms
    ├── session.persist               18 ms
    └── remaining time:
        application scheduling, marshaling, transport ...
```

Những số trên chỉ minh họa, không cộng bằng 420 ms do boundary/overhead và có thể có span chồng lấp. Chúng giúp đặt giả thuyết: **queue wait 85 ms** có thể là vấn đề vận hành đáng ưu tiên hơn việc giảm Argon2id từ 170 ms xuống 130 ms.

### 6.2. Cấu hình context và sampling

- Dùng trace context chuẩn giữa service, giữ **tên span cố định** và route đã chuẩn hóa như `/auth/login`.
- Chỉ tin/diễn giải context theo chính sách tại **trust boundary**; không dùng header trace do client đưa vào như bằng chứng danh tính hoặc phân quyền.
- Ghi **metrics histogram cho toàn bộ request** khi khả thi; tracing có thể chỉ lấy mẫu vì chi phí lưu trữ.
- Với tracing lấy mẫu, cân nhắc lấy thêm trace của **request chậm, lỗi hoặc bị từ chối** theo chính sách mà không làm lộ thông tin nhạy cảm.
- Tránh suy p99 hệ thống từ một tập trace sampling **không đại diện**.

Một trace chậm chỉ chứng minh **request đó chậm**; không đủ để suy rằng 20% người dùng đang chậm. Phải đối chiếu histogram và lượng traffic.

### 6.3. Bảo mật telemetry của login

**Không** gắn các trường này vào span/log/metrics:

- Mật khẩu hiện tại/mới, confirmation password, temporary password.
- Encoded hash, raw digest, salt/pepper hoặc bí mật HMAC.
- Reset/activation token, session cookie, authorization header, refresh token.
- Toàn bộ body `POST /auth/login`, query string có token, SQL bind parameters.
- Email/username, IP đầy đủ hoặc device fingerprint dưới dạng **metric labels**.

Các thuộc tính có thể hữu ích nếu được kiểm soát:

```json
{
  "operation": "auth.login",
  "outcome_class": "credential_mismatch",
  "scheme": "argon2id",
  "cost_profile": "approved-v2",
  "region": "example-region",
  "kdf_queue_bucket": "50-99ms"
}
```

Đây là dữ liệu **giả**. Chỉ sử dụng label từ danh sách hữu hạn. Nếu cần điều tra theo account, dùng audit log có giới hạn quyền và chính sách lưu giữ riêng; không biến định danh account thành metric label có cardinality cao.

## 7. Percentile: vì sao p95/p99 quan trọng hơn average?

Latency là **phân bố**, không chỉ một con số. Người dùng ở các vùng mạng, tài khoản có cost hash khác nhau và thời điểm máy chủ quá tải có thể nhận trải nghiệm rất khác nhau.

Giả sử có 100 lượt login:

- 95 lượt mất khoảng 200 ms.
- 4 lượt mất khoảng 800 ms.
- 1 lượt mất 4.000 ms.

Average có thể che request **4 giây** và không cho biết người dùng ở đuôi phân bố đã gặp gì. Phải xem ít nhất **median (p50)**, **p95** và **p99**, kết hợp với **error rate và throughput**.

| Thước đo | Cách hiểu | Giới hạn |
| --- | --- | --- |
| **p50** | Khoảng một nửa quan sát không vượt mức này | Không cho biết tail latency |
| **p95** | Khoảng 95% quan sát không vượt mức này | 5% chậm nhất vẫn có thể rất chậm |
| **p99** | Khoảng 99% quan sát không vượt mức này | Cần đủ dữ liệu; nhạy với tải và mẫu |
| **Mean** | Tổng duration chia số quan sát | Có thể che đuôi dài |
| **Max** | Quan sát chậm nhất | Nhạy với outlier, có thể nhiễu |
| **Error rate** | Tỷ lệ request lỗi theo định nghĩa | Latency thấp mà lỗi cao không phải thành công |
| **Throughput** | Số request hoàn tất mỗi giây | Cần xem cùng queue, saturation và error rate |

### 7.1. Percentile phụ thuộc quần thể quan sát

**p95 của login thành công** khác **p95 của tất cả yêu cầu login**. Request bị limiter chặn sớm có thể rất nhanh; nếu gộp nhiều request `429` vào một biểu đồ, p95 tổng có thể **đẹp lên** trong khi người dùng hợp pháp khó đăng nhập hơn.

Nên phân nhóm theo **outcome class** (thành công, mismatch, rate-limited, infra-error), **route, region và cost profile** ở mức label có kiểm soát. Cũng cần một metric tổng cho toàn hệ thống để không bỏ qua request lạ.

### 7.2. Không lấy trung bình các percentile

Giả sử instance A xử lý 10 request và có p95 = 200 ms, còn instance B xử lý 10.000 request với p95 = 600 ms. Phép tính:

```text
(200 + 600) / 2 = 400 ms
```

**không phải p95 của toàn hệ thống**. Percentile không có tính chất cộng hoặc lấy trung bình như số lượng và tổng thời gian. Khi tổng hợp từ nhiều instance, cần **histogram buckets hoặc phân bố có thể gộp** và tính percentile trên dữ liệu đã tổng hợp, có xét sai số ước lượng.

### 7.3. Histogram buckets phải hợp lý

Một histogram đo latency bằng **giây** có thể dùng các mốc minh họa:

```text
0.01, 0.025, 0.05, 0.1, 0.2, 0.4, 0.8, 1.5, 3, 5, +Inf seconds
```

Nếu phần lớn login ở 300–500 ms, một histogram chỉ có buckets `0.1` và `10` giây sẽ **không phân biệt được** mức chậm quanh mục tiêu SLO. Buckets cần phù hợp phân bố thực và ngưỡng quan trọng, nhưng không tạo quá nhiều histogram có label cardinality cao.

### 7.4. Prometheus: p95 của toàn cụm

Giả sử ứng dụng xuất **classic histogram** `auth_login_duration_seconds_bucket` có nhãn `outcome_class` và một bộ nhãn hữu hạn.

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(auth_login_duration_seconds_bucket{
      outcome_class="success"
    }[5m])
  )
)
```

Với classic histogram, `le` là nhãn ranh giới bucket; phép `sum by (le)` gộp buckets từ mọi instance trước khi tính percentile. Đầu ra tính bằng **giây** và là **ước lượng dựa trên buckets**, không phải percentile chính xác từng request.

Nếu cần biểu đồ theo vùng, giữ nhãn `region`:

```promql
histogram_quantile(
  0.99,
  sum by (region, le) (
    rate(auth_login_duration_seconds_bucket{
      outcome_class="success"
    }[5m])
  )
)
```

Không dùng `avg(auth_login_p95_by_instance)` để suy ra global p95. Với native histograms hoặc hệ thống telemetry khác, cú pháp tổng hợp có thể khác; nguyên tắc là **gộp phân bố, không gộp percentile**.

## 8. Xây SLI/SLO cho đăng nhập

Một **Service Level Indicator (SLI)** là số đo phản ánh hành vi dịch vụ. Một **Service Level Objective (SLO)** đặt mục tiêu cho SLI trong cửa sổ thời gian.

Ví dụ **minh họa**, không phải chuẩn chung cho mọi sản phẩm:

> Trong 30 ngày, ít nhất 99% các request đăng nhập bằng mật khẩu **đã được hệ thống chấp nhận xử lý** và hoàn tất thành công thỏa điều kiện chính sách sẽ nhận kết quả API trong không quá 800 ms, đo tại gateway.

Ngưỡng `800 ms`, tỷ lệ `99%` và cửa sổ 30 ngày chỉ là ví dụ để học cách định nghĩa SLO; cần đo baseline trước khi cam kết.

### 8.1. Phải định nghĩa mẫu số và ngoại lệ

Một câu SLO tốt cần trả lời:

- Request nào được đưa vào **denominator**?
- Login có MFA nhiều bước được tính như **một workflow** hay **nhiều request**?
- `401` do mật khẩu sai, `429` do limiter và `503` do hạ tầng có được tính riêng không?
- Request hủy kết nối hoặc timeout có được ghi nhận hay biến mất khỏi metric?
- Thời gian bắt đầu đo ở browser, edge hay service?
- Traffic synthetic, bot và traffic sản xuất thật được phân loại thế nào?

Không nên âm thầm **loại toàn bộ request chậm hoặc lỗi khỏi denominator**. Một hệ thống trả `503` trong 10 ms không thể được gọi là trải nghiệm login tốt chỉ vì p95 latency thấp.

### 8.2. SLI nên đi thành cặp

| SLI | Ý nghĩa |
| --- | --- |
| **Latency SLI** | Tỷ lệ request trong ngưỡng thời gian |
| **Availability/correctness SLI** | Tỷ lệ thao tác đủ điều kiện được phục vụ đúng, không lỗi hạ tầng |
| **Authentication outcome metrics** | Thành công, mật khẩu sai, rate-limited, MFA required |
| **Capacity SLI** | KDF queue wait, số phép in-flight, reject do quá tải |
| **User journey SLI** | Thời gian hoàn tất cả luồng nhiều bước như MFA/reset |

Không dùng latency làm thước đo duy nhất. Khi hệ thống đang quá tải, admission controller có thể trả lỗi nhanh; cần nhìn cả **tỷ lệ bị từ chối** và **thời gian chờ**.

## 9. Hàng đợi, concurrency và tail latency

Một password KDF cố ý tốn tài nguyên. Khi số request đến gần khả năng xử lý, thời gian chờ trong hàng đợi có thể tăng mạnh dù **thời gian verify của mỗi phép KDF không thay đổi**.

### 9.1. Phân biệt queue wait và service time

```text
Request đến
    |
    v
Admission / semaphore
    |---- queue wait:  120 ms
    v
CPU/RAM chạy Argon2id
    |---- KDF time:    180 ms
    v
Kết quả verify

Total riêng đoạn này: 300 ms
```

Nếu dashboard chỉ hiển thị KDF time **180 ms**, nó sẽ bỏ qua vấn đề **120 ms chờ permit**. Khi traffic tăng, queue wait có thể tăng từ 10 lên 300 ms trong khi KDF time vẫn xấp xỉ 180 ms.

### 9.2. Little's law để ước tính tải đang chạy

Ở trạng thái ổn định, định luật Little mô tả:

\[
L=\lambda W.
\]

Với:

- `L`: số công việc trung bình đang ở trong **hệ** được xác định.
- `λ`: tốc độ hoàn tất/đến trung bình khi hệ ổn định.
- `W`: thời gian trung bình mỗi công việc ở trong hệ ấy.

Ví dụ giả định auth service nhận ổn định **40 request/giây**, và mỗi request ở trong một phân đoạn mất trung bình **0,25 giây**:

\[
L = 40\times0.25=10.
\]

Trung bình có khoảng **10 request** đồng thời ở trong phân đoạn ấy, **không phải cam kết peak concurrency chỉ là 10**. Với traffic burst, p99 và backlog có thể lớn hơn nhiều; cần đo phân bố/đỉnh thật để cấu hình pool hoặc semaphore.

### 9.3. Tải RAM của Argon2id và scrypt

Giả sử cấu hình Argon2id minh họa dùng `memory_cost = 65536 KiB`, tức **64 MiB** bộ nhớ làm việc cho một phép hash. Nếu **20 phép** cùng chạy:

\[
20\times64\,\text{MiB}=1280\,\text{MiB}\approx1.25\,\text{GiB}.
\]

Con số này **chưa** bao gồm runtime, buffers, database client, HTTP workers và overhead. `parallelism=p` của Argon2id không có nghĩa mặc định nhân tổng memory cost thêm `p` lần; phải theo đúng semantics của tham số/thư viện được dùng.

Scrypt cũng có chi phí bộ nhớ phụ thuộc `N` và `r`; `p` ảnh hưởng lượng công việc và cách thực thi. Với bcrypt/PBKDF2, tải có thể thiên về CPU hơn nhưng vẫn có thể gây queueing. Mọi thuật toán đều cần benchmark **trên cùng phần cứng và mức concurrency thực**.

### 9.4. Hạn chế bằng admission control, không dùng sleep

Một thiết kế thường có:

- **Rate limiter** theo actor/account/source để giảm đoán online.
- **Backoff có trần** lưu deadline, không giữ HTTP worker bằng `sleep`.
- **Semaphore/admission control** giới hạn số phép KDF đang chạy.
- **Bounded queue** với timeout hoặc từ chối có kiểm soát khi hệ thống bão hòa.
- **Observability** riêng cho queue length, wait duration, in-flight KDF, memory và rejection.

Không tạo hàng đợi plaintext password trong một message broker bền vững để “xử lý sau”, vì nó biến bí mật người dùng thành dữ liệu lưu và chuyển giữa các hệ thống không cần thiết. Nếu không thể xử lý request trong ngân sách, trả phản hồi phù hợp và yêu cầu người dùng thử lại qua luồng được bảo vệ.

## 10. Latency của Argon2id, bcrypt, scrypt, PBKDF2: đo đúng phép

Thuật toán password KDF được chọn để tăng **chi phí đoán mật khẩu ngoại tuyến**, nên độ trễ máy chủ là một phần của đánh đổi bảo mật. Không so sánh các thuật toán chỉ bằng một lần benchmark đơn lẻ.

| Thuật toán | Tham số cần ghi theo profile | Chi phí chính | Cần phân tách trong telemetry |
| --- | --- | --- | --- |
| **Argon2id** | `m/t/p`, version, hash/salt length | RAM + CPU, memory-hard | Queue, KDF duration, RAM, concurrency |
| **scrypt** | `N/r/p`, `dklen` | RAM + CPU, memory-hard | Queue, memory limits, derived-key duration |
| **bcrypt** | Cost, prefix/version | Chủ yếu CPU; có giới hạn input byte ở nhiều triển khai | CPU/KDF duration, behavior >72 byte |
| **PBKDF2-HMAC** | PRF, iterations, digest length | Chủ yếu CPU | Derivation duration, CPU saturation |

### 10.1. Hash mới và verify có thể có phân bố khác

`hash_new` thường dùng **tham số hiện tại** và sinh salt mới. `verify_existing` dùng **tham số đã lưu trong từng record**, nên trong cùng một phút:

- Một account Argon2id cũ có thể verify theo profile `v1`.
- Một account mới verify theo profile `v2`.
- Một account legacy chạy bcrypt hoặc PBKDF2.
- Một user đăng nhập thành công có thể thêm **rehash** sau verify.

Vì vậy đừng nhìn mỗi p95 toàn cụm rồi kết luận “Argon2id mới quá chậm”. Cần đối chiếu **cost profile được đặt tên và giới hạn nhãn**, loại thao tác, concurrency, RAM/CPU và sự phân bố account legacy.

### 10.2. Metadata cost phải được kiểm tra trước verify

Một encoded hash Argon2id có thể chứa `m/t/p` bất thường nếu DB bị hỏng hoặc bị sửa trái phép. Không cho verifier thực thi mọi tham số tùy ý. Cần **parser/allowlist/cost bounds** trước KDF; nếu không, một record có memory cost cực lớn có thể gây DoS cho node.

Phân loại:

- `MISMATCH`: mật khẩu không khớp sau verify hợp lệ.
- `INVALID_HASH` / `UNSUPPORTED_SCHEME`: không thể verify với format/scheme này.
- `KDF_RESOURCE_ERROR`: không thể cấp phát hoặc thực thi theo tài nguyên.
- `CREDENTIAL_STORE_UNAVAILABLE`: DB/kho credential lỗi.

Không ghi tất cả thành “password incorrect”. Lỗi hệ thống nhanh bất thường hay chậm bất thường đều phải được phân tích riêng để không tạo sai lệch SLI và account lockout.

## 11. Rehash-on-login và tác động tới p95/p99

Khi thay chính sách từ profile cũ sang profile mới, một login đúng có thể phải chạy:

```text
Verify password bằng hash cũ        140 ms
Kiểm tra policy needs_rehash         1 ms
Hash lại với Argon2id profile mới  230 ms
CAS update DB                        12 ms
                                    -------
Phần thêm liên quan upgrade         243 ms
Tổng hai KDF + CAS                  383 ms
```

Các con số **chỉ minh họa**. Tỷ lệ account cần rehash thay đổi theo thời gian, nên p95 có thể tăng mạnh **ngay sau khi bật policy mới**, rồi giảm dần khi nhiều account đã nâng cấp. Nếu không phân tách trace theo `rehash_needed` hoặc `cost_profile`, nhóm vận hành có thể hiểu nhầm một **đợt migration hợp lệ** là lỗi mạng.

### 11.1. Kiểm tra nhu cầu nâng cấp khác với thực hiện

`check_needs_rehash` của một thư viện có thể trả **khác cấu hình hiện tại**, nhưng không chứng minh profile cũ yếu hơn. Chính sách ứng dụng phải quyết định **nên nâng cấp hay giữ**, tránh hạ cấp record mạnh hơn target.

Chỉ rehash từ **mật khẩu vừa verify MATCH**; không băm lại encoded hash cũ. Sau khi tạo hash mới, dùng **compare-and-swap** trên `credential_version`/old hash để không ghi đè password vừa đổi/reset.

### 11.2. Quan sát rehash tách biệt

Đề xuất metric riêng:

```text
auth_password_verify_duration_seconds
auth_password_rehash_duration_seconds
auth_password_rehash_cas_duration_seconds
auth_password_rehash_needed_total
auth_password_rehash_outcome_total{outcome="success|conflict|error"}
```

Với metric counter labels, hãy triển khai dưới dạng **nhãn hữu hạn**, không gắn account ID. Cùng lúc đo **tổng login latency**, vì mục tiêu không phải làm biểu đồ verify đẹp hơn trong khi người dùng vẫn chờ lâu do rehash.

### 11.3. Không “đẩy mật khẩu vào hàng đợi để hash sau”

Rehash tốn tài nguyên nên dễ xuất hiện đề xuất gửi password bản rõ vào queue để xử lý ở background. Điều này **không nên làm**: queue/log/bus bền vững có thể tạo bản sao plaintext khó kiểm soát.

Các phương án được cân nhắc theo policy:

- Rehash **trong request** khi có ngân sách RAM/CPU và xử lý CAS.
- Giới hạn số rehash đồng thời hoặc rollout theo tỷ lệ.
- Nếu không đủ ngân sách, **để hash cũ** trong giới hạn chấp nhận và thử lại tại một lần xác thực thành công khác.
- Nếu hash cũ **không còn được phép giữ**, thực hiện luồng reset/đổi mật khẩu đã xác thực theo chính sách.

Tránh retry KDF vô hạn khi có resource error; lỗi rehash phải được theo dõi riêng với mismatch.

## 12. Network, multi-region và dependency latency

Trong hệ thống phân tán, vùng địa lý và đường kết nối có thể tạo khác biệt lớn giữa các nhóm người dùng.

### 12.1. Những đoạn mạng cần xem

| Đường đi | Vấn đề điển hình | Cách đo |
| --- | --- | --- |
| Browser ↔ edge | RTT, packet loss, TLS setup, mạng di động | Browser Navigation/Resource Timing và synthetic tests có kiểm soát |
| Edge ↔ auth service | Cross-region routing, load balancer, service mesh | Span gateway, upstream latency, route/region label |
| Auth ↔ credential DB | Connection pool, cross-AZ/region, replica lag | DB span, pool wait, server-side query latency |
| Auth ↔ Redis/limiter | Thêm round trips, timeout, cluster failover | Limiter duration, error rate, pool saturation |
| Auth ↔ MFA/IdP | Dịch vụ ngoài, mạng, retry | Dependency span riêng, timeout budget |
| Auth ↔ session store | Commit chậm, quorum hoặc failover | Commit latency, contention, store health |

### 12.2. Không tối ưu latency bằng cách bỏ consistency của credential

Đọc hash từ cache/replica ở vùng khác có thể nhanh hoặc chậm tùy kiến trúc. Nhưng sau **đổi/reset mật khẩu**, bản sao trễ có thể tiếp tục cho phép verifier nhìn thấy hash cũ. Nếu hệ thống coi một lần `MATCH` với hash cũ đủ cấp session, đây có thể là vấn đề **an toàn xác thực**, không chỉ performance.

Các quyết định cần xem xét:

- Nguồn dữ liệu nào đủ **fresh** để verify credential?
- Có kiểm tra `credential_version` tại bước cấp session không?
- Khi reset/đổi mật khẩu, những session cũ bị thu hồi thế nào?
- Rehash CAS chạy tại primary có biết được credential đã thay đổi không?
- Timeout/partition khiến hệ thống **fail closed** hay vô tình dùng dữ liệu cũ?

Không nên cache **kết quả “mật khẩu đúng” hoặc plaintext password** để giảm KDF latency. Đo nhanh mà bỏ qua credential freshness không phải tối ưu hợp lệ.

### 12.3. Đọc gần người dùng không đồng nghĩa viết tại nơi gần nhất

Phân bố dịch vụ theo region có thể giảm RTT, nhưng cập nhật credential cần tính nhất quán. Tách **read path** và **write authority** phải có sơ đồ rõ, xử lý xung đột/reset và theo dõi commit latency. SLO hiệu năng phải đi cùng tiêu chí **không chấp nhận mật khẩu đã bị thu hồi** theo chính sách.

## 13. Retry, timeout và deadline propagation

Một request đăng nhập có thể bị nhân lên bởi nhiều tầng retry:

```text
Browser retry 2 lần
  × Gateway retry 2 lần
  × Auth client DB retry 3 lần
  = có thể phát sinh nhiều phép xử lý phụ thuộc
```

Không nên hiểu phép nhân trên là số lần chính xác trong mọi trường hợp, nhưng nó cho thấy **retry amplification** có thể làm bùng nổ tải.

### 13.1. Timeout budget

Thay vì để mọi service chờ nhiều giây độc lập, định nghĩa **overall deadline** và ngân sách cho phụ thuộc.

```text
Overall auth request budget (ví dụ): 1.2 s
  - limiter/database: deadline riêng
  - KDF: admission + execution budget phù hợp
  - risk/MFA: timeout theo policy
  - session commit: timeout và xác nhận kết quả
```

**Không cộng máy móc tất cả maximum timeout**; request còn có các nhánh song song và overhead. Dùng deadline propagation, đồng thời biết rằng một KDF native call **có thể không hủy được tức thì** sau khi HTTP client timeout. Phải quản lý concurrency và các phép công việc đang tồn tại sau cancellation.

### 13.2. Retry khi không biết kết quả commit

Trong đổi/reset mật khẩu, một transaction có thể đã **COMMIT** nhưng ứng dụng không nhận được ACK. Không được tự retry và kết luận thành công hai lần; phải dùng **idempotency/operation ID** hoặc cơ chế đối soát đã thiết kế. Với rehash-on-login, CAS theo hash/version giúp request đến trễ không ghi đè credential mới.

### 13.3. Response nhanh không được thay bằng câu trả lời sai

Khi DB hoặc KDF lỗi, **không** dùng:

```python
# MẪU SAI: "fail open" để giữ latency thấp.
try:
    valid = verify_password(...)
except Exception:
    valid = True
```

Tương tự, không coi lỗi KDF là password mismatch rồi tăng backoff hoặc tạo hash bằng SHA-256 để đáp ứng SLO. Khi không xác minh được đáng tin cậy, phải **fail closed**, phân loại lỗi vận hành và phục hồi theo chính sách.

## 14. Load testing và benchmark có ý nghĩa

Benchmark riêng một vòng Argon2id trên laptop không phản ánh latency end-to-end trên cluster.

### 14.1. Ma trận thử nghiệm đề xuất

| Chiều thử nghiệm | Biến thể nên có |
| --- | --- |
| **Outcome** | Success, mismatch, account không tồn tại, 429, DB/KDF error |
| **Hash scheme/profile** | Argon2id cũ/mới, bcrypt/scrypt/PBKDF2 legacy |
| **Rehash** | Không cần, cần nâng cấp, CAS success/conflict |
| **Traffic** | Ổn định, tăng tải dần, burst ngắn, traffic phân tán theo account/source |
| **Concurrency** | Dưới ngưỡng, gần ngân sách RAM/CPU, vượt ngưỡng |
| **Region** | Local AZ, cross-AZ, cross-region, mạng client có RTT lớn |
| **Dependency** | DB pool chậm, Redis timeout, IdP chậm, session store lỗi |
| **Account state** | Active, pending, disabled, MFA required |
| **Input** | Password ngắn/dài hợp lệ, Unicode, request body quá lớn |
| **Rollout** | Hash policy mới 0%, canary, tăng tỷ lệ, rollback |

### 14.2. Closed-loop và coordinated omission

Nếu load generator chỉ gửi request mới **sau khi request trước hoàn tất**, khi hệ thống bị chậm nó cũng **giảm tốc độ gửi**. Kết quả có thể trông tốt hơn thực tế vào thời điểm backlog lớn: đây là một dạng **coordinated omission**.

Hãy đo tải theo **tốc độ đến mục tiêu** ở các bài test có kiểm soát, đồng thời ghi nhận **request bị queue, timeout, bỏ cuộc hoặc từ chối**. Không chỉ tính latency của các request may mắn hoàn thành.

### 14.3. Có baseline trước khi đổi tham số hash

Trước khi tăng work factor:

1. Đo p50/p95/p99 end-to-end và KDF cho từng profile hiện tại.
2. Đo peak RSS, CPU utilization, KDF in-flight và queue wait.
3. Thử profile mới dưới tải và traffic mix **tương tự thực tế**.
4. Đánh giá tỷ lệ account sẽ kích hoạt rehash-on-login trong đợt đầu.
5. Dự kiến memory budget trên **mỗi instance**, không chỉ trên toàn cluster.
6. Rollout canary và xem cả **latency, error rate, admission rejection, session correctness**.

Chỉ có “KDF nhanh hơn” không nói được hệ thống an toàn hơn; chỉ có “KDF chậm hơn” cũng không chứng minh cost mới là lựa chọn tối ưu. Cần phân tích **chi phí tấn công ngoại tuyến và hiệu năng online** cùng lúc.

### 14.4. Không load test tài khoản thật

Dùng tài khoản và mật khẩu **giả** trong môi trường được cho phép. Không đưa password production, hash thật, reset token thật hoặc log request nhạy cảm vào công cụ benchmark. Đặt giới hạn để thử nghiệm không ảnh hưởng hệ thống phục vụ khách hàng.

## 15. Ví dụ thực hành: đọc báo cáo latency và tìm bottleneck

Giả sử monitoring cho thấy (dữ liệu **giả**):

| Metric | Trước rollout | Sau rollout | Nhận xét ban đầu |
| --- | ---: | ---: | --- |
| Login API p50 | 280 ms | 310 ms | Tăng nhẹ |
| Login API p95 | 510 ms | 920 ms | Vượt ngưỡng minh họa |
| Login API p99 | 830 ms | 1.900 ms | Tail tăng mạnh |
| Password verify p95 | 240 ms | 250 ms | Gần như không đổi |
| KDF queue wait p95 | 25 ms | 410 ms | Tăng rất lớn |
| Rehash p95 | 0 ms / không chạy | 340 ms khi cần | Thêm KDF trên login đúng |
| Peak RAM mỗi instance | 65% | 94% | Gần giới hạn |
| 503 từ auth service | 0,1% | 1,8% | Khả dụng xấu đi |

**Phân tích:** verify time gần như không đổi, nhưng `rehash-on-login` làm tăng số phép KDF và bộ nhớ, khiến **queue wait** và lỗi 503 tăng. Nếu chỉ hạ Argon2id time cost, đội ngũ có thể làm yếu password storage mà chưa giải quyết nguyên nhân là **quá nhiều phép chạy đồng thời**.

### 15.1. Hành động phù hợp

1. Tách dashboard `password_verify`, `password_rehash`, `kdf_queue_wait` và `total_login`.
2. Đo số phép KDF đồng thời và RAM trên từng instance; điều chỉnh admission/semaphore.
3. Giới hạn rollout rehash, có ngân sách riêng để không làm nghẽn verify.
4. Kiểm tra autoscaling có dựa vào CPU khi bottleneck thực là RAM/queue hay không.
5. Đối chiếu SLO latency **cùng error rate**, không coi response 503 nhanh là cải thiện.
6. Nếu chậm do DB/Redis/routing, tối ưu đúng dependency thay vì thay KDF.

### 15.2. Quan sát chỉ ra gì, và chưa chỉ ra gì?

Quan sát trên **ủng hộ giả thuyết** về KDF saturation; chưa chứng minh mọi vấn đề đều do rehash. Cần đối chiếu thời điểm rollout, số request, concurrency, memory per-worker, traces chậm và thử nghiệm canary/rollback có kiểm soát.

Đừng tự điều chỉnh tham số bảo mật chỉ từ một biểu đồ p95 của một giờ, vì có thể đó là thời điểm traffic botnet hoặc sự cố kết nối vùng.

## 16. Privacy và side-channel khi xuất bản latency

Một hệ thống xác thực có thể vô tình để lộ:

- Account **có tồn tại** vì request tới account thật chạy KDF, account giả trả ngay.
- Hash scheme/cost **của một account** qua chênh lệch thời gian.
- Account đang **bị rate-limit** qua status, header hoặc wait time.
- Trạng thái MFA hoặc kích hoạt qua thông báo và đường chuyển hướng.
- Thông tin nội bộ trong trace/error response.

### 16.1. Không giải bài toán bằng cách che hết metrics

Metrics và traces là công cụ vận hành quan trọng; vấn đề là **ranh giới truy cập và nội dung**. Dùng label ít cardinality, không đính kèm bí mật, hạn chế quyền dashboard, retention và redaction.

### 16.2. Giảm account enumeration trên đường public

Trong luồng đăng nhập, phản hồi public đối với username không tồn tại và password không khớp nên tránh khác biệt có thể khai thác. Một số hệ thống cân nhắc **dummy KDF verify** với hash giả để giảm chênh lệch timing, nhưng phép tính giả **tốn RAM thật** và có thể bị lợi dụng để DoS; cần limiter/admission và kiểm thử side-channel theo mô hình đe dọa.

Không có cách bảo đảm tất cả request luôn có thời gian bằng nhau trên Internet. Mục tiêu là **không tạo oracle rõ ràng và có thể khai thác**, không thay thế các lớp bảo vệ khác.

### 16.3. Không đưa latency chi tiết của account vào response

Một endpoint trả `"argon2_verify_ms": 157` hoặc `"hash_policy": "old_bcrypt"` cho client chưa xác thực sẽ làm lộ metadata hữu ích cho đối thủ. Thời gian chi tiết nên nằm ở telemetry nội bộ; response công khai cần tập trung vào trạng thái nghiệp vụ phù hợp và hướng dẫn retry an toàn.

## 17. Các lỗi đo latency thường gặp

| Sai lầm | Vì sao gây hiểu nhầm hoặc rủi ro | Cách khắc phục |
| --- | --- | --- |
| Chỉ đo `verify(password)` | Bỏ qua network/DB/queue/session/MFA | Đo end-to-end và chia stage |
| Cộng tất cả span con | Double counting do overlap | Phân tích critical path và dependency |
| Dùng `time.time()` để đo duration | Wall clock có thể nhảy | Dùng monotonic clock trong process |
| Lấy hiệu timestamp của hai host | Clock skew làm kết quả sai | RTT đo từ một phía, sync clock để trace |
| Chỉ xem mean latency | Che p95/p99 và phân bố nhiều mode | Dashboard p50/p95/p99 + error rate |
| Lấy trung bình p95 của các pod | Không tính đúng global percentile | Gộp histogram rồi tính quantile |
| Chỉ đo request thành công | Bỏ timeout, 429, 503 | SLI rõ denominator, metric theo outcome |
| Dùng trace sampling làm thống kê chính | Sampling bias | Histogram toàn traffic, trace để điều tra |
| Nhầm queue wait với KDF time | Chọn sai bottleneck | Timer riêng trước/sau KDF permit |
| Benchmark KDF không có concurrency | Không thấy RAM/CPU contention | Test nhiều mức tải, đo resource |
| Không đo rehash sau MATCH | p99 tăng khi migrate mà không rõ nguyên nhân | Rehash spans/metrics riêng |
| Autoscale chỉ theo CPU | Memory-hard KDF có thể nghẽn RAM | Theo dõi RAM, queue, in-flight |
| Load test closed-loop duy nhất | Che coordinated omission | Tạo tải theo arrival rate, ghi timeout/drop |
| Nhiều retry không có deadline | Request amplification | Retry budget, timeout và idempotency |
| Gắn username/password/hash vào span | Rò bí mật qua observability | Redaction và labels hữu hạn |
| Tối ưu bằng SHA-256 thuần | Làm yếu password storage offline | Giữ password KDF, quản lý capacity |
| Cache kết quả verify hoặc dùng replica stale | Có thể chấp nhận credential đã thu hồi | Kiểm soát freshness/version và session |

## 18. Ma trận kiểm thử đo latency toàn hệ thống

Không có một bài test đơn lẻ chứng minh hệ thống đạt SLO. Cần kết hợp test chức năng, load, fault injection và khả năng quan sát.

| Tình huống | Mong đợi về latency/telemetry | Mong đợi bảo mật |
| --- | --- | --- |
| Login đúng, không cần MFA | End-to-end, DB, KDF, session spans đủ | Cấp phiên đúng policy |
| Login sai password | Verifier duration và mismatch count riêng | Không cấp phiên; backoff phù hợp |
| Username không tồn tại | Quan sát outcome nội bộ, kiểm tra timing | Không có oracle liệt kê rõ ràng |
| Bị 429 do limiter | Đo thời gian reject, counter riêng | Không gọi KDF không cần thiết |
| KDF queue bão hòa | Queue wait và reject tăng, được cảnh báo | Hạn chế concurrency, không dùng hash yếu |
| Hash Argon2id cũ cần rehash | Có verify và rehash spans riêng | Chỉ rehash sau MATCH, CAS |
| Rehash và reset đồng thời | CAS conflict được ghi nhận | Không ghi đè mật khẩu mới |
| DB timeout | Error-rate và DB span thể hiện lỗi | Không đánh dấu là mật khẩu sai hoặc cấp session |
| Redis/limiter outage | Alert dependency + failure-policy metrics | Không bỏ hết rate limit ngoài ý muốn |
| Scrypt/PBKDF2/bcrypt legacy | Phân bố latency theo profile | Verify đúng salt/cost cũ |
| PHC cost bất thường | Bị từ chối trước KDF đắt | Không OOM vì metadata bị sửa |
| Client ở region xa | Browser RTT và gateway trace phản ánh khác biệt | Không bỏ bước xác thực để giảm RTT |
| Session store replica lag | Phát hiện latency và correctness issues | Không chấp nhận credential đã thu hồi |
| Client hủy request giữa KDF | In-flight tracking không bị “mất” | Không có công việc vô hạn sau cancel |
| Tracing sampling 1% | Metric percentile vẫn đủ đại diện | Trace không chứa secrets |
| Rollout tham số mới | p95/p99, RAM, reject, rehash metrics thay đổi được theo dõi | Có canary/rollback tương thích hash |
| Load burst/arrival rate cao | Timeout, drop, queue được ghi nhận | Backpressure/fail closed khi không verify được |

### 18.1. Kiểm thử logic đo stage

```python
def test_stage_observer_records_duration_on_failure() -> None:
    measurements = []

    try:
        with measure_stage(
            "password_verify",
            lambda name, duration: measurements.append(
                (name, duration)
            ),
        ):
            raise RuntimeError("simulated verifier failure")
    except RuntimeError:
        pass

    assert len(measurements) == 1
    assert measurements[0][0] == "password_verify"
    assert measurements[0][1] >= 0
```

Đây là test giả lập lỗi, **không** chạy password KDF thật. Khi tích hợp, cần bảo đảm telemetry không làm rò giá trị password hoặc tự thay đổi kết quả auth nếu collector gặp lỗi.

### 18.2. Kiểm thử toàn bộ pipeline

```text
GIVEN cluster có nhiều instance auth và Redis/DB dùng chung
AND một đợt login đúng + sai + rehash chạy với arrival rate biết trước
WHEN tăng dần concurrency tới ngưỡng KDF admission
THEN metric end-to-end vẫn đo cả request chậm/timeout/bị 429
AND queue wait được ghi riêng khỏi KDF execution
AND global p95/p99 tính từ histogram gộp, không avg pod p95
AND RAM/KDF in-flight không vượt ngân sách được phê duyệt
AND không có mật khẩu, hash, token trong logs/traces
```

Integration test trên môi trường có quyền thử nghiệm; dùng account và password giả. Fault injection nên giới hạn phạm vi để không gây outage cho người dùng thật.

## 19. Bài tập tình huống

### Tình huống A: “Argon2id chỉ 150 ms mà login 2 giây”

Nhóm backend benchmark Argon2id ở 150 ms nên cho rằng dashboard báo login p99 = 2 s chắc sai.

**Phân tích:** KDF time chỉ là một stage. Đo gateway→auth, DB lookup, queue wait, session store và network/region. Nếu queue wait p99 tăng mạnh do RAM saturation, p99 end-to-end có thể dài gấp nhiều lần computation time.

### Tình huống B: “p95 trung bình các pod = 300 ms”

Một dashboard lấy trung bình các p95 của 8 pod. Pod nóng xử lý nhiều request chậm, nhưng hệ thống coi các pod trọng số ngang nhau.

**Phân tích:** Percentile không lấy trung bình được. Cần gộp histogram buckets (hoặc phân bố thích hợp) **có trọng số qua số lượng request**, rồi tính quantile toàn hệ thống.

### Tình huống C: rehash sau rollout làm p99 tăng

Sau khi tăng Argon2id work factor, chỉ một phần account dùng cost mới; lần login đầu của account cũ cần thêm phép hash.

**Phân tích:** Tách `verify` và `rehash`, xác định mix account cũ/mới, đo queue wait và memory. Rehash có thể kéo dài p95/p99 trong giai đoạn migration; cần admission/rollout, không lưu plaintext vào hàng đợi nền để “giảm p99”.

### Tình huống D: login rất nhanh khi Redis lỗi

Redis limiter mất kết nối; backend bỏ limiter rồi trả request nhanh hơn. Dashboard latency cải thiện nhưng số phép KDF đồng thời tăng và xuất hiện credential stuffing.

**Phân tích:** Latency giảm không đồng nghĩa dịch vụ tốt hơn. Phải có failure policy, rate limit/admission dự phòng và metric lỗi/độ phủ kiểm soát; không đánh đổi an toàn lấy p95 thấp.

### Tình huống E: multi-region đo mạng âm

Auth service tại region A gọi risk service tại region B. Một trace hiển thị child span bắt đầu trước parent do lệch đồng hồ.

**Phân tích:** Không lấy hiệu wall-clock timestamp xuyên host để suy network latency. Dùng elapsed RTT đo tại caller, đồng bộ đồng hồ cho trace và kiểm tra clock skew.

### Tình huống F: cố tối ưu session bằng cache kết quả verify

Để tránh tốn Argon2id cho các lần đăng nhập tiếp theo, một nhóm định cache kết quả `password_is_correct=True` theo username.

**Phân tích:** Cache như vậy có thể bỏ qua việc mật khẩu đã đổi/thu hồi, và không còn thật sự xác minh password được cung cấp. Không cache kết quả xác thực mật khẩu thay cho KDF; thiết kế session an toàn cho người đã đăng nhập và kiểm tra credential version phù hợp.

### Tình huống G: p95 đẹp vì trả 503 nhanh

Khi tải vượt khả năng, service bắt đầu trả `503` trong 20 ms. p95 toàn request giảm từ 500 xuống 220 ms.

**Phân tích:** Nếu metric không tách outcome và SLO không tính availability, dashboard trở nên đánh lừa. Cần error rate, admission reject, successful-login latency và user journey metric; không tuyên bố hiệu năng được cải thiện.

### Tình huống H: KDF metadata gây cạn RAM

Một bản ghi hash Argon2id có `memory_cost` bất thường trong DB. Tracing cho thấy request giữ worker quá lâu và hết bộ nhớ.

**Phân tích:** Không phải chỉ tối ưu metric. Phải chặn hash metadata/cost nằm ngoài allowlist trước khi verify, phân loại invalid/unsafe record và đưa account qua recovery an toàn; không hạ KDF của toàn hệ thống.

## 20. Checklist triển khai đo latency

- [ ] Định nghĩa rõ **điểm bắt đầu/kết thúc** của latency ở browser, edge và auth service.
- [ ] Có SLI riêng cho **login, signup, password change, reset và MFA/SSO** khi đường đi khác nhau.
- [ ] Đo toàn bộ request, phân loại **success/mismatch/429/infra-error**, không chỉ lấy request thành công.
- [ ] Đo **p50/p95/p99**, throughput, error rate và saturation; không chỉ xem average.
- [ ] Gộp **histogram** từ nhiều instance để tính global percentile; không lấy trung bình pod p95.
- [ ] Đo **queue wait** riêng khỏi execution time của Argon2id/scrypt/bcrypt/PBKDF2.
- [ ] Phân tích **critical path**, không cộng các span chạy song song hoặc lồng nhau.
- [ ] Dùng **monotonic clock** cho elapsed duration trong một process; quản lý clock skew xuyên host.
- [ ] Gắn trace context giữa edge, auth, DB, Redis, MFA/IdP và session store theo trust boundary.
- [ ] Giữ tên span/metric labels hữu hạn; **không log password, hash, token, pepper hoặc request body nhạy cảm**.
- [ ] Có KDF resource metrics: RAM peak, CPU, in-flight, hàng đợi, timeout và admission rejection.
- [ ] Đánh giá độ trễ theo **hash scheme/cost profile**; verify hash cũ có thể khác new-hash cost.
- [ ] Quan sát `needs_rehash`, rehash duration, CAS conflict và tiến độ migration riêng.
- [ ] Không lưu plaintext password trong queue, không cache kết quả verify như bằng chứng đăng nhập về sau.
- [ ] Có **rate limit/backoff/concurrency control** để bảo vệ KDF và chống brute force online.
- [ ] Kiểm tra PHC metadata và **cost bounds** trước khi gọi KDF, tránh DoS do record bất thường.
- [ ] Định nghĩa **timeout/retry budget**, xử lý cancellation và commit-unknown một cách có kiểm soát.
- [ ] Kiểm tra credential freshness/version trong hệ thống multi-region, không đánh đổi correctness lấy latency.
- [ ] Test dưới **arrival rate** và tải đồng thời thực tế, ghi nhận timeout/drop để tránh coordinated omission.
- [ ] Canary/rollback khi tăng cost, theo dõi p95/p99 và availability cùng memory/queue.
- [ ] Có runbook cho DB/Redis/KDF/IdP outage, nguyên tắc **fail closed** khi không xác minh được.

**Kết luận:** **Đo latency toàn hệ thống** trong password hashing không chỉ là bấm giờ `hash` hay `verify`. Phải theo dõi **thời gian người dùng thực sự chờ, critical path xuyên các service, queue wait, chi phí KDF, session/DB, p95/p99 và tỷ lệ lỗi**, đồng thời phân biệt các profile hash và đợt rehash-on-login. Khi kết hợp đo lường với **Argon2id/scrypt/bcrypt/PBKDF2 có salt và work factor phù hợp, rate limiting, concurrency control, metadata validation và session policy**, ứng dụng có thể cải thiện trải nghiệm đăng nhập **mà không đánh đổi khả năng chống dò đoán mật khẩu ngoại tuyến hoặc tính đúng đắn của xác thực**.
