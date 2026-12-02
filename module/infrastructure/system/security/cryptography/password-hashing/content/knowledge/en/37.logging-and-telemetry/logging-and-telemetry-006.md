# Metric xác minh mật khẩu: đo đúng hiệu năng KDF, kết quả xác thực và tín hiệu an toàn

> **Chương:** Log và telemetry
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Thiết kế hệ thống **metrics cho thao tác xác minh mật khẩu** có định nghĩa và mẫu số rõ ràng; đo đúng số lần KDF được thực thi, match/mismatch, lỗi bản ghi/hash/backend, latency, RAM/CPU và concurrency; theo dõi rate limiting, MFA và tỷ lệ đăng nhập mà không đánh đồng các giai đoạn; sử dụng Prometheus/OpenTelemetry với nhãn ít biến động, không ghi thông tin nhạy cảm; đặt cảnh báo và kiểm thử instrumentation trong môi trường nhiều instance.

## 1. “Metric xác minh” là gì?

Khi một người dùng đăng nhập, backend thường nhận mật khẩu ứng viên, tìm password credential và gọi thuật toán password hashing phù hợp để **xác minh mật khẩu**:

~~~text
Mật khẩu ứng viên -> xử lý input profile -> verifier phù hợp
                                         |
Stored credential: scheme/salt/cost/digest
                                         |
                                      match / mismatch / lỗi
~~~

**Metric xác minh** là những số liệu tổng hợp dùng để trả lời:

- Mỗi phút server gọi **Argon2id/bcrypt/scrypt/PBKDF2 verify bao nhiêu lần**?
- Bao nhiêu lần khớp mật khẩu, không khớp, hoặc không xác minh được vì hash hỏng/dependency lỗi?
- Mỗi phép verify mất bao lâu; **p95/p99** có vượt ngân sách không?
- Có bao nhiêu tác vụ KDF cùng chạy, xếp hàng, bị từ chối do CPU/RAM?
- Các đợt lỗi có trùng với **triển khai thư viện**, tăng cost, chuyển vùng hoặc Redis/KMS outage không?
- Tỷ lệ lỗi đăng nhập tăng là do **người dùng nhập sai**, brute-force, MFA chưa hoàn thành hay hệ thống xác thực bị lỗi?
- Liệu các hash legacy đang được verify theo bcrypt/PBKDF2 có được nâng cấp khi login thành công?

**Metric phải giúp điều hành, nhưng không trở thành nguồn rò mật khẩu hoặc dữ liệu tài khoản.** Password, digest, salt, pepper, reset token và session cookie không bao giờ là label hay payload của telemetry.

### Phân biệt metric, log và trace

| Tín hiệu | Ví dụ | Mục đích |
| --- | --- | --- |
| **Metric** | auth_password_verify_total theo scheme/result; histogram verify_duration_seconds. | Xu hướng, cảnh báo, SLO, so sánh tải và hiệu năng. |
| **Log sự kiện bảo mật** | Login flow thất bại, reset/password change đã commit, correlation ID có bảo vệ. | Điều tra có kiểm soát, theo quyền và retention. |
| **Trace** | Span tra credential, chờ KDF, thực thi verifier, kiểm tra MFA, tạo session. | Xác định bước gây chậm và lỗi giữa các dịch vụ. |

Metric thường có cardinality thấp, không giữ dấu vết từng người. Log và trace có thể chứa metadata riêng tư nên cần ACL/retention và làm sạch dữ liệu độc lập. **Không vì lý do chẩn đoán mà sao chép request body chứa mật khẩu vào bất kỳ tín hiệu nào.**

## 2. Xác định rõ điểm đo trong luồng đăng nhập

Không phải mọi HTTP login request đều thực hiện KDF. Một request có thể bị từ chối vì throttling trước khi đọc credential; một request khác có thể verify đúng password nhưng **chưa hoàn tất MFA**.

~~~mermaid
flowchart TD
    A["POST /login qua TLS"] --> B["Giới hạn input, policy và rate limit"]
    B -->|"Throttled"| T["Đếm request bị giới hạn"]
    B -->|"Được phép"| C["Load credential, account state"]
    C --> D["Chọn verifier và profile lưu trong DB"]
    D --> E["Chờ slot CPU/RAM KDF"]
    E -->|"Quá tải"| O["Đếm KDF capacity reject"]
    E -->|"Có slot"| F["Verify password với salt/cost đã lưu"]
    F -->|"Mismatch"| M["Đếm verify mismatch"]
    F -->|"Format/provider lỗi"| X["Đếm verify error, không cấp session"]
    F -->|"Match"| V["Đếm verify match"]
    V --> G["Kiểm tra account state, revision và MFA"]
    G -->|"Chưa đủ assurance"| H["Đếm step-up required"]
    G -->|"Đủ điều kiện"| I["Cấp session phù hợp"]
    I --> J["Đếm session issued"]
~~~

**Hai số liệu khác nhau:**

1. **Password verify match:** mật khẩu ứng viên khớp với hash của credential tại lần verify. Chưa chứng minh tài khoản được phép đăng nhập, MFA đã đạt, session được cấp hoặc hash không vừa bị thu hồi trong race condition.
2. **Authentication success:** luồng xác thực đã thỏa account policy, MFA/session requirements và hoàn tất cấp phiên. Không được lấy số match chia số lần verify để thay cho tỷ lệ đăng nhập thành công.

Một kết quả verify match có thể bị chặn tiếp bởi **MFA bắt buộc, tài khoản bị khóa, credential revision thay đổi, session store lỗi**. Nếu dashboard gọi tất cả chúng là “successful login”, công cụ vận hành có thể bỏ sót sự cố nghiêm trọng.

## 3. Định nghĩa một bộ metrics có hợp đồng đo rõ ràng

Một bộ metric cần tên, loại, đơn vị, **điểm tăng**, nhãn được phép, quy tắc tránh đếm trùng và chủ sở hữu.

| Metric minh họa | Loại | Điểm phát sinh | Nhãn cardinality thấp |
| --- | --- | --- | --- |
| **auth_password_verify_total** | Counter | Đúng một lần khi thao tác verify kết thúc/throw. | scheme, result |
| **auth_password_verify_duration_seconds** | Histogram | Đo thời gian wrapper verify theo clock đơn điệu. | scheme |
| **auth_password_kdf_wait_seconds** | Histogram | Thời gian chờ semaphore/worker trước verify. | scheme |
| **auth_password_kdf_inflight** | Gauge | Tăng khi vào phép verify; giảm kể cả khi exception. | scheme hoặc không nhãn |
| **auth_password_kdf_rejected_total** | Counter | Không được cấp slot KDF vì quá tải/queue timeout. | reason |
| **auth_login_request_total** | Counter | Một lần với mỗi request ở điểm hoàn thành xử lý request. | outcome |
| **auth_login_flow_terminal_total** | Counter | Một lần cho **mỗi luồng logic** kết thúc hẳn. | result |
| **auth_session_issued_total** | Counter | Sau khi session/token được cấp bền vững theo policy. | assurance_level đã chuẩn hóa nếu cần |
| **auth_rate_limit_decision_total** | Counter | Sau quyết định allow/throttle/degraded. | decision, control |
| **auth_mfa_stepup_total** | Counter | Khi yêu cầu/xác nhận/từ chối step-up. | stage, outcome |
| **auth_password_rehash_total** | Counter | Attempt/commit/conflict/failed của nâng hash. | source_scheme, result |
| **auth_password_verifier_dependency_error_total** | Counter | Lỗi thư viện, KMS/pepper hoặc storage theo loại. | component, reason |
| **auth_password_credential_parse_error_total** | Counter | Bản ghi hash/metadata không thể đọc an toàn. | scheme_family |
| **auth_password_policy_version_info** | Gauge/info | Phản ánh policy được triển khai qua giá trị cố định/allowlist. | version đã giới hạn |

Tên là **gợi ý để dạy**, không phải tiêu chuẩn tên bắt buộc. Chọn một convention nhất quán, ví dụ Prometheus dùng đơn vị **seconds** và suffix **_total** cho counter, không tạo nhiều alias trùng ý nghĩa.

**Không phải metric nào cũng cần triển khai ngay.** Nên bắt đầu từ verify outcome, duration, concurrency, throttle, session issuance, MFA, dependency errors rồi mở rộng theo nhu cầu.

### Bất biến đếm

- Một thao tác verify kết thúc → tăng **verify_total đúng một lần**, dù match, mismatch hay exception.
- Request bị rate limit trước KDF → tăng **login_request_total/rate_limit**, nhưng **không** tăng verify_total hoặc histogram KDF nếu KDF chưa chạy.
- Một request được retry → có thể tạo **hai verify invocations**; đây là hai lần thực thi thật, không phải hai người dùng độc lập.
- Một login có MFA qua nhiều request → chỉ đếm một **terminal flow** khi có mô hình flow state/idempotency rõ ràng.
- Một phép rehash tạo xong nhưng DB rollback → tăng attempt/failed, **không tăng committed**.
- Gauge inflight phải về 0 trên instance khi mọi phép KDF kết thúc; lỗi code quên giảm sẽ tạo tín hiệu sai.

## 4. Thiết kế nhãn: tín hiệu hữu ích mà không rò dữ liệu

Prometheus/OTel dùng nhãn để nhóm số liệu. Mỗi tổ hợp label tạo thành một time series. **Cardinality không được tăng theo từng user, request hoặc mật khẩu.**

### Nhãn thường có thể dùng

| Nhãn | Ví dụ từ allowlist | Giá trị phân tích |
| --- | --- | --- |
| **scheme** | argon2id, bcrypt, scrypt, pbkdf2, unsupported | So hiệu năng và lỗi theo thuật toán. |
| **result** | match, mismatch, hash_invalid, provider_error, internal_error | Phân loại kết quả verify. |
| **operation** | verify, hash_new, rehash | Phân biệt hoạt động KDF. |
| **flow** | login, password_change, reset | Nguồn công việc nếu phân loại tin cậy. |
| **dependency** | db, rate_limiter, kms, session_store | Xác định lớp lỗi hạ tầng. |
| **policy_version** | argon2id-v3, legacy-bcrypt | Chỉ dùng tập hữu hạn đã review, không dùng version do request gửi. |
| **mode** | normal, degraded | Giám sát khi limiter/failover suy giảm. |

**Không dùng:** username, email, user_id, tenant_id số lượng lớn, IP đầy đủ, session_id, reset_token, access_token, request_id, raw exception text, mật khẩu đã normalize, toàn bộ encoded hash hoặc pepper làm label. Một chuỗi ngẫu nhiên đưa vào label sẽ tạo series mới cho từng request, làm tăng chi phí và rò dữ liệu.

**Đừng sao chép m/t/p tự do vào label nếu có vô số giá trị từ database legacy hoặc input không tin cậy.** Nếu cần so sánh cost, hãy phân nhóm theo vài **profile đã phê duyệt** (current, known_legacy, other), còn thông số chi tiết dùng inventory/assessment trong hệ thống được kiểm soát. Không cho client tự chọn nhãn scheme, cost hoặc error reason.

### Chú ý nguy cơ account enumeration

Ở endpoint public, **một phản hồi hoặc độ trễ khác biệt cho tài khoản có/không tồn tại** có thể giúp kẻ tấn công xác định username. Telemetry chỉ nên đọc ở backend bởi người có quyền; không trả “user_missing”, “bcrypt cost=10” hay “MFA enabled” trong API response.

Trong nội bộ có thể ghi sự kiện account không tồn tại để chống abuse khi thật cần, nhưng tránh metric labels từng user và hạn chế nhóm quá nhỏ. Không dùng tên metric như một lý do để tiết lộ trạng thái tài khoản cho trình duyệt.

## 5. Phân loại kết quả verify trước khi tính tỷ lệ

**Mismatch không phải lỗi hệ thống.** Nó có thể là người dùng gõ sai, bot đoán mật khẩu hoặc một lệnh kiểm thử. **Provider error** và **hash_invalid** thường là vấn đề cần điều tra riêng.

| Kết quả | Định nghĩa | Vận hành |
| --- | --- | --- |
| **match** | API verifier xác định candidate đúng hash đang được kiểm tra. | Tiếp tục account state, MFA, session/revision guard; chưa tính login success. |
| **mismatch** | Thư viện xác minh và thấy mật khẩu không khớp. | Theo dõi brute-force, credential stuffing, lỗi nhập liệu; áp rate limit. |
| **hash_invalid** | Encoded hash/metadata không đúng format hoặc không được hỗ trợ. | Fail closed, alert dữ liệu, kiểm tra migration/library. |
| **provider_error** | KDF backend, native binding, KMS/pepper hoặc dependency không đáp ứng. | Fail closed, xem sự cố hạ tầng; không chuyển sang fast SHA-256. |
| **internal_error** | Lỗi ứng dụng bất ngờ trong wrapper verify. | Alert theo mức độ, trả phản hồi chung phù hợp. |
| **not_invoked** | Không gọi KDF vì throttle, request invalid, account flow bị chặn trước. | Đếm tại metric request/rate-limit, **không** trong verify_total. |

Nếu API thư viện trả exception, cần **phân loại exception theo hợp đồng của thư viện và version cụ thể**. Ví dụ argon2-cffi có lỗi sai password khác lỗi hash không hợp lệ; không bắt mọi exception rồi gọi là “invalid credentials”. Làm vậy che sự cố và có thể khiến người dùng bị khóa nhầm.

**Hash lỗi không được “fallback” sang so sánh plaintext, bcrypt/PBKDF2 tự đoán hoặc bỏ pepper.** Nếu thiếu dữ liệu để verify, từ chối an toàn và cung cấp recovery phù hợp.

### Nhiều loại mẫu số khác nhau

- **KDF verify error rate** = (hash_invalid + provider_error + internal_error) / **số verify invocation**.
- **Password mismatch share** = mismatch / **số verify invocation**; tăng không tự chứng minh có tấn công vì hành vi người dùng thay đổi.
- **Rate-limit rate** = requests throttled / **requests đi qua điểm quyết định rate limit**.
- **Login flow success rate** = terminal flows có session issued / **terminal flows có outcome được xác định**.
- **End-to-end request availability** = requests đáp ứng SLO / tổng requests theo cách đo ở gateway và policy.

Không được lấy counter **session_issued** chia **verify_total** rồi đặt tên “success rate” nếu một người dùng có thể có MFA nhiều bước, retry hoặc passwordless sessions. Chúng không đếm cùng đơn vị.

## 6. Histogram thời gian xác minh: tách KDF, queue và toàn luồng

Độ trễ đăng nhập có ít nhất ba lớp:

~~~text
total_login_latency
  = request/network overhead
  + limiter / credential lookup
  + KDF queue wait
  + KDF verify execution
  + MFA / session issuance / other work
~~~

Những phần này có thể chạy song song hoặc bất đồng bộ nên phép cộng chỉ là **mô hình giải thích**, không phải luôn cộng được chính xác từng span trong mọi triển khai. Để chẩn đoán, đo **riêng** mỗi điểm đáng quan tâm.

### Nên đo ở đâu?

1. Dùng **monotonic clock** quanh lời gọi verifier để tránh lỗi do đồng hồ hệ thống đổi.
2. Đo **thời gian chờ KDF semaphore/worker pool** tách khỏi thời gian thực thi; nếu chung một histogram, khó biết chậm do thuật toán hay queue.
3. Đo **HTTP/login end-to-end** riêng, gồm database, MFA và session.
4. Đo **KDF rehash/hash_new** riêng với verify, vì đăng ký/đổi/reset có tải và rủi ro khác.
5. Lấy histogram theo **scheme** để phân biệt Argon2id memory-hard, bcrypt cost và PBKDF2 iterations.
6. Kiểm tra độ trễ trên **instance/region bị failover**, không chỉ bình quân toàn cluster.

### p50, p95, p99 có ý nghĩa gì?

- **p50:** 50% các phép verify hoàn thành không chậm hơn ngưỡng này.
- **p95:** khoảng 95% không chậm hơn ngưỡng này; giúp phát hiện nhóm request đuôi dài.
- **p99:** khoảng 99% không chậm hơn ngưỡng này; nhạy với contention và quá tải.

**Histogram bucket cần được thiết kế theo latency thực đo.** Các bucket quá thô làm p95/p99 ước lượng kém chính xác; bucket quá dày có thể tăng series và storage. Các giá trị bucket ví dụ trong code ở phần sau **không phải SLO bắt buộc**.

### KDF cost và bề mặt tài nguyên

| KDF | Tham số ảnh hưởng chi phí | Số liệu bổ sung nên đo |
| --- | --- | --- |
| **Argon2id** | m (KiB), t (pass), p (parallelism). | Verify duration, RAM peak/RSS, in-flight, queue, OOM. |
| **bcrypt** | Work factor cost; nhiều implementation có giới hạn input 72 byte. | Duration theo policy bucket, CPU saturation, verification errors. |
| **scrypt** | N/r/p và maxmem/provider. | RAM estimate/peak, duration, blocked queue, maxmem errors. |
| **PBKDF2-HMAC** | PRF (ví dụ SHA-256), iterations, dklen. | CPU utilization, duration, legacy verifier traffic. |

**Không coi một phép verify nhanh là thành công bảo mật.** Giảm cost có thể làm latency tốt hơn nhưng giảm chi phí đoán ngoại tuyến; mọi thay đổi policy phải được review và benchmark thay vì dùng dashboard để tự động hạ m/t/p.

## 7. Quan sát KDF concurrency và giới hạn bộ nhớ

KDF như Argon2id/scrypt có thể dùng nhiều RAM cho mỗi lần xác minh. Nếu traffic tăng hoặc một số node chết, việc chạy nhiều phép verify đồng thời có thể làm dịch vụ cạn tài nguyên.

Ví dụ Argon2id với **m = 65536 KiB ≈ 64 MiB**, chỉ tính vùng nhớ theo cấu hình KDF:

| KDF verify đồng thời | Ước lượng vùng nhớ theo m |
| ---: | ---: |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 16 | 1024 MiB, khoảng 1 GiB |
| 32 | 2048 MiB, khoảng 2 GiB |

**Đây là số ước lượng**, chưa gồm Python/Node/Java heap, thread stacks, native allocator, DB connections và dịch vụ khác. Đo **RSS/peak memory thực tế** trên image production và benchmark ở tải tương ứng.

Các metric cần kết hợp:

- **KDF inflight gauge** theo process, và tổng theo cluster.
- **KDF queue length và queue wait histogram**.
- **KDF capacity rejection counter** khi semaphore/queue đầy.
- **RSS/working set, OOM kills, CPU utilization** của instance/container.
- **Auth p95/p99** tại gateway để biết tác động tới người dùng.
- **Per-instance/region metrics** để phát hiện tải không cân bằng sau failover.

Một gauge chỉ theo process **không phải quota toàn cụm**. Có thể dùng shared limiter và gateway overload protection, nhưng mỗi worker vẫn cần **local semaphore** làm ranh giới an toàn kể cả khi Redis failover mất state.

### Mô hình bảo vệ khi quá tải

~~~mermaid
flowchart TD
    A["Login request"] --> B["Rate limit theo IP/account"]
    B -->|"Throttled"| C["Đếm 429, chưa gọi KDF"]
    B -->|"Admitted"| D["Chờ semaphore KDF có giới hạn"]
    D -->|"Queue timeout/full"| E["Đếm KDF capacity reject, trả lỗi phù hợp"]
    D -->|"Có slot"| F["Verify đúng salt/cost, không hạ policy"]
    F --> G["Ghi counter result và histogram duration"]
    G --> H["MFA/account state/session policy"]
~~~

**Từ chối/queue có giới hạn tốt hơn tự giảm strength.** Thời gian KDF dài bất thường phải dẫn đến điều chỉnh capacity/timeout/policy có review, không tự chuyển sang SHA-256 hoặc bỏ Argon2id.

## 8. Thực hành Python: instrument Argon2id với Prometheus

Ví dụ sử dụng **argon2-cffi** và **prometheus-client**. Mục tiêu là minh họa metric được ghi đúng **mỗi lần wrapper verify kết thúc** và dùng nhãn cố định không chứa dữ liệu người dùng.

~~~bash
pip install argon2-cffi prometheus-client
~~~

Trong ứng dụng thật, pin dependency theo lockfile, cấu hình exporter/scrape, thêm rate limiter và giới hạn concurrency ở lớp điều phối. Không chạy lệnh này trực tiếp trên production ngoài quy trình deployment.

### Định nghĩa counters, histogram và gauge

~~~python
import time

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from prometheus_client import Counter, Gauge, Histogram


VERIFY_TOTAL = Counter(
    "auth_password_verify_total",
    "Password hash verification invocations by result",
    ("scheme", "result"),
)

VERIFY_DURATION = Histogram(
    "auth_password_verify_duration_seconds",
    "Time spent in password hash verification wrapper",
    ("scheme",),
    buckets=(
        0.01, 0.025, 0.05, 0.1, 0.2, 0.4, 0.8,
        1.5, 3.0, 6.0, 12.0
    ),
)

KDF_INFLIGHT = Gauge(
    "auth_password_kdf_inflight",
    "KDF verification invocations active in this process",
    ("scheme",),
)

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; chỉ minh họa.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


class StoredCredentialUnavailable(Exception):
    """Không thể xác minh credential từ bản ghi/hạ tầng hiện tại."""


def verify_argon2id_with_metrics(
    stored_phc: str, candidate_password: str
) -> bool:
    # Scheme cố định bởi adapter, KHÔNG lấy từ request.
    scheme = "argon2id"
    result = "internal_error"
    started = time.monotonic()

    KDF_INFLIGHT.labels(scheme=scheme).inc()
    try:
        try:
            matched = hasher.verify(
                stored_phc, candidate_password
            )
        except VerifyMismatchError:
            result = "mismatch"
            return False
        except InvalidHashError as exc:
            result = "hash_invalid"
            raise StoredCredentialUnavailable(
                "Invalid stored password hash"
            ) from exc
        except VerificationError as exc:
            result = "provider_error"
            raise StoredCredentialUnavailable(
                "Password verification failed"
            ) from exc

        result = "match" if matched else "mismatch"
        return bool(matched)

    finally:
        VERIFY_DURATION.labels(scheme=scheme).observe(
            time.monotonic() - started
        )
        VERIFY_TOTAL.labels(
            scheme=scheme, result=result
        ).inc()
        KDF_INFLIGHT.labels(scheme=scheme).dec()
~~~

**Điểm đúng của ví dụ:**

- **result** được gán từ **tập trạng thái cố định**, không dùng message exception hay input do client cung cấp.
- **VERIFY_TOTAL** tăng trong finally để bao phủ match, mismatch và lỗi; không bị cộng hai lần ở mỗi nhánh return.
- **time.monotonic()** đo độ trễ theo đồng hồ đơn điệu, đơn vị là **giây**.
- **KDF_INFLIGHT** giảm trong finally ngay cả khi verifier ném exception.
- Exception InvalidHashError và VerificationError được phân biệt ở mức telemetry. Response public vẫn phải là thông báo chung phù hợp; không tiết lộ hash, account existence hay thông số KDF.
- **KDF cost và salt đã nằm trong PHC**, thư viện verify phải đọc từ bản ghi. Không tạo hash mới rồi so chuỗi vì salt khác.
- Lời gọi từ caller chỉ được diễn ra sau khi scheme/profile đã được chọn, tham số resource đã được giới hạn và rate limit/KDF budget cho phép.

**Giới hạn quan trọng:** Histogram trên đo **thời gian wrapper gọi thư viện**, có thể bao gồm parsing hash, và có thể ghi rất nhanh cho bản ghi hỏng không thực sự chạy KDF. Không nên tự gọi nó “thuần CPU time của Argon2id”. Muốn đo riêng queue wait hoặc memory thì cần instrumentation khác. Đây là ví dụ minh họa API, **chưa phải ứng dụng được chạy hoặc đã qua production review**.

### Đếm giai đoạn ngoài KDF

~~~python
from prometheus_client import Counter

LOGIN_REQUEST_TOTAL = Counter(
    "auth_login_request_total",
    "Requests to password-login entrypoint",
    ("outcome",),
)

SESSION_ISSUED_TOTAL = Counter(
    "auth_session_issued_total",
    "Sessions issued after all required auth checks",
)

RATE_LIMIT_TOTAL = Counter(
    "auth_rate_limit_decision_total",
    "Rate limit decisions on authentication endpoints",
    ("decision",),
)


def record_login_request_outcome(outcome: str) -> None:
    # Caller PHẢI gọi đúng một lần khi request hoàn tất.
    allowed = {
        "invalid_credentials",
        "rate_limited",
        "mfa_pending",
        "session_issued",
        "dependency_error",
        "policy_denied",
    }
    if outcome not in allowed:
        raise ValueError("Unknown login outcome")
    LOGIN_REQUEST_TOTAL.labels(outcome=outcome).inc()
~~~

Một request trả “MFA pending” chưa phát session. **SESSION_ISSUED_TOTAL** chỉ tăng sau khi session được cấp thành công theo policy, không tăng ngay sau password match.

**Mọi lần gọi metric đều phải được thiết kế đúng vị trí trong framework.** Pseudocode trên không chứa route/controller, nên caller phải tránh đếm request vừa ở middleware vừa ở handler. Dùng định nghĩa rõ cho trường hợp client retry, request timeout hoặc connection drop.

## 9. PromQL: từ counter/histogram tới biểu đồ điều hành

Dưới đây là các query **minh họa** với một dịch vụ chỉ dùng các metric có tên theo ví dụ. Nếu triển khai thực có nhãn job, namespace hoặc service, hãy lọc các nhãn đó phù hợp để không cộng nhầm nhiều hệ thống.

### Số verify mỗi giây theo kết quả

~~~promql
sum by (result) (
  rate(auth_password_verify_total[5m])
)
~~~

Kết quả có thể gồm match, mismatch, hash_invalid, provider_error, internal_error. **rate()** được dùng cho counter để xử lý reset khi process restart; không nên lấy hai giá trị counter thô trừ nhau nếu reset có thể xảy ra.

### Lỗi kỹ thuật trong số phép verify

~~~promql
sum(
  rate(auth_password_verify_total{
    result=~"hash_invalid|provider_error|internal_error"
  }[5m])
)
/
sum(rate(auth_password_verify_total[5m]))
~~~

Nếu mẫu số bằng 0, biểu đồ nên hiển thị **không có đủ dữ liệu/N/A**, không tự diễn giải là 0% hoặc 100%. Tách thêm theo scheme khi cần tìm thư viện/format có lỗi. Dữ liệu quá ít phải có **minimum traffic gate** để tránh alert nhiễu.

### p95 thời gian wrapper verify theo scheme

~~~promql
histogram_quantile(
  0.95,
  sum by (le, scheme) (
    rate(auth_password_verify_duration_seconds_bucket[5m])
  )
)
~~~

Đây là cách tính trên **classic Prometheus histogram**. p95 là **ước lượng nội suy theo bucket**, không phải percentile chính xác từ toàn bộ request. Nếu dùng native histograms, cú pháp/kiểu metric phải được điều chỉnh theo exporter và Prometheus thực tế.

### Thời gian trung bình verify theo scheme

~~~promql
sum by (scheme) (
  rate(auth_password_verify_duration_seconds_sum[5m])
)
/
sum by (scheme) (
  rate(auth_password_verify_duration_seconds_count[5m])
)
~~~

Average có ích để so tài nguyên nhưng có thể che **đuôi p99**. Dashboard nên hiển thị cả histogram percentile, error và throughput, không chỉ một average.

### KDF đang chạy trong cụm

~~~promql
sum by (scheme) (
  auth_password_kdf_inflight
)
~~~

Gauge này là **số tác vụ trong từng process tại thời điểm scrape**, không bảo đảm biết mọi slot trống giữa hai lần scrape. Nếu chạy nhiều worker/process, cần xác nhận cách exporter tổng hợp gauge; tuyệt đối không nghĩ mỗi process giữ số toàn cụm.

### Rehash đã commit và metric chất lượng

~~~promql
sum by (source_scheme) (
  increase(auth_password_rehash_total{result="committed"}[1h])
)
~~~

Ví dụ này yêu cầu ứng dụng **thật sự phát metric rehash_total** sau khi CAS/transaction commit. Chỉ tăng lúc hàm hash() trả về không đủ; việc commit mơ hồ hoặc outbox replay phải được dedup hoặc đối soát DB.

## 10. Đếm verify và login trong môi trường có nhiều bước MFA

Một phép verify match chưa chắc dẫn tới một session; vì vậy không có một “success percentage” duy nhất trả lời mọi câu hỏi.

### Ba loại tỷ lệ khác nhau

| Chỉ số | Tử số | Mẫu số | Điều đo được |
| --- | --- | --- | --- |
| **Password match ratio** | Verify match | Tất cả verify invocations | Tỷ lệ candidate khớp trong lượt kiểm tra KDF. |
| **KDF technical error ratio** | Hash invalid/provider/internal errors | Tất cả verify invocations | Độ tin cậy kỹ thuật của verifier/dependencies. |
| **Terminal login success ratio** | Luồng logic kết thúc với session issued | **Tất cả luồng đã kết thúc** được dedup | Khả năng hoàn tất đăng nhập theo account/MFA/session policy. |

Nếu MFA kéo dài qua nhiều HTTP requests, **auth_login_request_total** không phải mẫu số đáng tin cho tỷ lệ “mỗi người thử login có thành công không”. Cần định nghĩa **logical auth flow** với thời hạn, terminal outcomes và idempotency. Mỗi flow kết thúc đúng một lần: session_issued, invalid, policy_denied, expired hoặc system_error.

Ví dụ instrumentation nội bộ:

~~~text
auth_login_flow_terminal_total{result="session_issued"}
auth_login_flow_terminal_total{result="invalid"}
auth_login_flow_terminal_total{result="policy_denied"}
auth_login_flow_terminal_total{result="expired"}
auth_login_flow_terminal_total{result="system_error"}
~~~

**Flow ID dùng để dedup trong kho bảo vệ, không làm metric label.** Một flow có thể đổi state, timeout hoặc người dùng rời đi; cần định nghĩa khi nào là terminal. Số request, số verify, số challenge MFA và số session có thể khác nhau hoàn toàn.

### Ví dụ nhầm lẫn cần tránh

Trong một giờ giả lập:

- Có **1.200** phép password verify match.
- Có **500** phép mismatch.
- Có **20** lỗi provider/hash.
- Chỉ có **850** session thực sự được cấp vì MFA, account state, timeout hoặc người dùng bỏ dở.

Không được báo “1.200 successful logins” chỉ vì KDF trả match. Để tính login success rate thật, cần có **đếm terminal flows tương ứng**, không được lấy 850 chia 1.720 verify invocations rồi gọi đó là tỷ lệ đăng nhập.

## 11. Kết nối rate limiting, account enumeration và tín hiệu tấn công

Số mismatch tăng có thể là credential stuffing hoặc brute force, nhưng **không tự đủ để kết luận**.

Tín hiệu cần kết hợp:

- **Verify mismatch rate** theo scheme và xu hướng thời gian.
- **Rate limit allow/throttle/degraded** theo control type đã chuẩn hóa.
- **HTTP 401/429/503** ở gateway, gắn với request outcome đúng.
- **Requests không thực hiện KDF** vì throttle hoặc reject trước KDF.
- **KDF queue pressure**: tấn công online có thể chủ đích làm cạn RAM/CPU, không chỉ đoán mật khẩu.
- **MFA challenge failures, lockout/step-up decisions** và session issued.
- **Các phiên bản client/region** nếu đã có cohort ít biến động được kiểm duyệt.
- **Security audit riêng** khi cần phân tích một IP/account cụ thể; không đưa định danh đó vào metric labels.

### Account enumeration

Nếu tài khoản không tồn tại và backend bỏ qua KDF, trong khi tài khoản tồn tại chạy Argon2id, attacker có thể quan sát **khác biệt thời gian**. Một số hệ thống chọn **dummy verification** có cost tương đương để giảm timing discrepancy, nhưng phải xem xét DoS budget và rate limiting.

Telemetry phải phản ánh đúng tình huống:

- Nếu dummy KDF thực sự chạy, nó vẫn tiêu tốn CPU/RAM và nên được tính vào **workload metrics** theo cách không rò account existence ra public.
- Không ghi nhãn **username_exists=true/false** trên metric có thể được truy cập bởi người không đủ quyền.
- Khi phân tích login security events cần quyền và giới hạn retention riêng, không xuất danh sách username bị thử trong Prometheus.
- Không cố làm phản hồi công khai khác nhau cho “password sai” và “account không tồn tại” chỉ để dashboard đẹp hơn.

**MFA là biện pháp bổ sung, không giải quyết nguy cơ dò đoán ngoại tuyến khi DB hash bị lộ.** Với Hash Storage, salt ngẫu nhiên và cost đủ mạnh của Argon2id/scrypt/bcrypt/PBKDF2 vẫn là trọng tâm. Metric mismatch chủ yếu phản ánh hoạt động **online** ở endpoint xác thực.

## 12. Quan sát rehash-on-login và nâng cấp cost

Một hệ thống đang migration có thể lưu đồng thời bcrypt/scrypt/PBKDF2 legacy và Argon2id policy mới.

~~~text
Login với hash legacy
  -> chọn đúng verifier/salt/cost/input profile
  -> verify password đúng
  -> kiểm tra policy có cần rehash?
  -> Argon2id.hash(password vừa được verify, salt mới)
  -> CAS cập nhật credential revision/hash
  -> COMMIT
  -> ghi rehash_committed
~~~

**Metric read profile không được đồng nghĩa “yếu” theo một phép so cost đơn giản.** Một hash m cao/t khác có thể không có thứ tự an toàn đơn giản so với policy hiện hành. Cần policy classifier có version và allowlist những legacy formats còn được hỗ trợ.

### Bộ chỉ số migration kết hợp verify

| Metric | Ý nghĩa |
| --- | --- |
| **legacy_verify_total{scheme}** | Lượng verify còn dùng các KDF/format cũ. |
| **rehash_eligible_total** | Password match và policy đánh giá đủ điều kiện nâng. |
| **rehash_started_total** | Bắt đầu tính KDF cho hash mới; có thể thất bại. |
| **rehash_committed_total** | DB update bằng CAS + commit thành công. |
| **rehash_cas_conflict_total** | Credential vừa bị change/reset từ request khác. |
| **rehash_failed_total{reason}** | Lỗi KDF/DB hoặc policy không thể hoàn tất. |
| **credential_compliance_gauge** | Snapshot từ DB về số credential thực sự đạt policy mục tiêu. |

**Không lấy số lần rehash_started làm tiến độ migration.** Một lần Argon2id hash xong có thể rollback. Cần kiểm tra stock trong database theo credential revision và policy version; event chỉ giúp giải thích thay đổi.

Trong trường hợp logout/reset đồng thời với rehash, **không cấp session từ kết quả verify trên credential đã bị revoke**. Instrument các **CAS conflicts** và trạng thái session guard, không coi mọi conflict là một lỗi nghiêm trọng cần retry ghi đè.

## 13. Tracing, logging và bảo vệ dữ liệu nhạy cảm

Có thể tạo tracing span theo các bước:

~~~text
auth.login_request
  auth.rate_limit_check
  auth.credential_lookup
  auth.kdf_queue_wait
  auth.password_verify
  auth.account_policy_check
  auth.mfa_assurance_check
  auth.session_issue
~~~

Các tên trên là **span minh họa**, không phải chuẩn semantic convention bắt buộc. Các thuộc tính span nên được allowlist:

~~~text
auth.kdf.scheme = "argon2id"
auth.kdf.policy_class = "current"
auth.verify.outcome = "match"
auth.rate_limit.mode = "normal"
auth.session.issue_outcome = "issued"
~~~

### Tuyệt đối không gắn bí mật vào span/log

- Raw password hoặc byte password sau NFC/encoding.
- Toàn bộ PHC string bcrypt/Argon2id/scrypt/PBKDF2, salt/digest chi tiết.
- Pepper, key handle có thể lộ secret, reset token, recovery code.
- Session/access/refresh token, cookie, Authorization header.
- Raw HTTP request body của **/login**, **/password-change**, **/reset**.
- Exception object/SQL query string có thể chứa credential thô.
- Email, username, account ID ở trace attributes không có chính sách quyền riêng tư thích hợp.

**Trong metadata vận hành** có thể giữ event ID, request correlation ID không nhạy cảm và lý do lỗi ở mức enum. Correlation ID có thể liên kết tới audit nhạy cảm, nên vẫn cần ACL và retention; không tự coi nó hoàn toàn vô hại.

### Không phụ thuộc chỉ vào redaction sau thu thập

Dữ liệu nhạy cảm có thể đã xuất hiện ở agent APM, proxy, log collector hoặc crash report **trước** khi đi qua bộ lọc ở backend telemetry. Cần:

1. Tắt request/response body capture trên endpoint xác thực.
2. Allowlist các field được xuất từ instrumentation.
3. Không in object chứa candidate_password/encoded_hash bằng cơ chế repr/stringify mặc định.
4. Phân quyền tới hệ thống giám sát, mã hóa đường truyền/lưu trữ theo chính sách.
5. Đặt retention và thủ tục xóa incident data; kiểm tra cả exporter, sidecar và storage backend.
6. Thử nghiệm có chủ đích với **secret giả** để xác nhận pipeline không phát tán dữ liệu.

**Traces sampled không đủ để tính tổng số verify.** Dùng counters/histograms cho chỉ số tổng hợp; tracing sampling để điều tra latency/đường lỗi. Đừng extrapolate số lượng mật khẩu khớp từ các span được lấy mẫu mà không biết sampling policy.

## 14. Multi-instance, failover và độ tin cậy của telemetry

Trong distributed systems, số liệu được thu từ **nhiều process**, nên cần hiểu cách mỗi loại metric hoạt động.

### Vấn đề thường gặp

| Tình huống | Sai lệch có thể tạo ra | Cách xử lý |
| --- | --- | --- |
| Process restart | Counter quay về 0 ở instance mới. | Dùng rate()/increase(), kiểm tra target churn. |
| Pod scaling up/down | Sum across current instances thay đổi. | Gắn với throughput và replica count; đừng so gauge như tổng lịch sử. |
| Prometheus scrape miss | Khoảng dữ liệu rỗng, alert có thể nhiễu. | Theo dõi exporter/up, data freshness và rule đủ điều kiện. |
| Worker multi-process | Gauge/hist tổng hợp sai nếu exporter cấu hình không đúng. | Chọn cách multiprocess instrumentation được thư viện hỗ trợ. |
| Region failover | Tải KDF dồn vào region còn sống. | Nhìn per-region latency, RSS, queue/rejection, không chỉ tổng. |
| Redis rate-limit failover | Một số counter limiter bị mất, quota có thể tăng. | Đo degraded mode, fallback/edge throttling và KDF budget. |
| KMS/pepper unavailable | Verify không thể thực hiện dù PHC đọc được. | Alert provider_error; **không** bỏ pepper. |
| Replica credential lag | Verify hash cũ có thể match nhưng state đã đổi. | Đo stale revision conflicts; kiểm tra authoritative state. |
| Library upgrade không đồng nhất | Node cũ không hiểu hash mới/PHC format. | Đo hash_invalid và policy/version distribution, rollout read-before-write. |
| Metrics backend outage | Không nhìn thấy tình trạng đang xảy ra. | Không bỏ kiểm soát auth; có health/alert trên telemetry freshness. |

Metrics backend **không được nằm trên đường quyết định mật khẩu đúng hay sai** nếu việc ghi metric lỗi có thể khiến login bị kẹt hoặc tạo bypass. Thiết kế exporter theo nguyên tắc giảm phụ thuộc và không đồng bộ phù hợp. Tuy nhiên, mất observability kéo dài là sự cố vận hành cần cảnh báo riêng.

### Split-brain số liệu

Nếu hai database leaders cùng ghi credential, việc cộng metric từ hai region không nói được credential **nào là authoritative**. Phải giải quyết leader election/fencing và đối soát DB trước khi kết luận thành công, không dùng “nhiều event thành công” làm bằng chứng consistency.

Trong failover, password hash cũ có thể được đọc từ replica stale. Metrics có thể cho thấy **verify match tăng** nhưng đó không phải thành công nếu session được cấp từ revision đã bị revoke. Cần đo hoặc audit **revision conflicts/session epoch rejects**, và kiểm thử bất biến này.

## 15. Dashboard và cảnh báo: kết nối SLO với hành động

Một dashboard nên hiển thị cùng lúc **số lượng, chất lượng, hiệu năng và giới hạn tài nguyên**.

### Bảng điều hành mẫu

| Nhóm | Widget/biểu đồ | Câu hỏi vận hành |
| --- | --- | --- |
| **Volume** | Verify ops/s theo scheme/result. | Lượng xác minh thực tế tăng ở đâu? |
| **Correctness** | Technical error ratio: hash_invalid/provider/internal. | Dependency/format đang lỗi hay chỉ nhiều người nhập sai? |
| **Latency** | Verify p50/p95/p99 và queue p95. | KDF chậm hay người dùng chỉ đang chờ slot? |
| **Capacity** | Inflight, KDF rejected, RSS, CPU, OOM. | Quá tải memory-hard KDF có thể làm auth outage không? |
| **Abuse** | Rate limit decisions, mismatch trends, 429. | Có dấu hiệu đoán mật khẩu trực tuyến? |
| **Authentication** | MFA step-up, session issuance, terminal login success. | Mật khẩu đúng có chuyển được thành session hợp lệ không? |
| **Migration** | Legacy verify, rehash committed/conflicts, stock compliant. | Hash cũ đang được nâng lên target policy không? |
| **Resilience** | Region, replica lag, KMS errors, limiter degraded. | Failover có giữ đủ bảo vệ không? |
| **Telemetry health** | Exporter up, scrape age, dropped metrics. | Có thiếu dữ liệu khiến dashboard báo xanh giả không? |

### Ví dụ định nghĩa SLO

**SLO cần dùng dữ liệu vận hành và chính sách được duyệt.** Dưới đây là cách diễn giải, không phải ngưỡng áp đặt:

- **KDF verify technical error SLO:** phần trăm lời gọi verify kết thúc vì lỗi hệ thống/bản ghi không vượt ngân sách lỗi.
- **Authenticated session issuance SLO:** tỷ lệ **terminal login flows** kết thúc được cấp session trong điều kiện chính sách bình thường.
- **Latency SLO:** p95/p99 của luồng login hoặc verify dưới ngưỡng dựa trên KDF cost và môi trường production.
- **Capacity SLO:** rejection do KDF pool overload không vượt ngân sách đã được duyệt; theo dõi RSS/OOM.
- **Security control SLO:** MFA/anti-abuse/session epoch checks vẫn hoạt động, không có bypass trong lúc dependency failover.

### Bốn loại cảnh báo có ích

1. **Provider/hash error tăng:** ví dụ sau nâng thư viện Argon2id hoặc deploy native binding mới. Điều tra format, input profile, pepper KMS và rollback compatibility; không tự coi là nhập sai password.
2. **p95/p99 và queue wait tăng cùng lúc:** quá tải hoặc semaphore contention. Tăng capacity hoặc điều chỉnh limit theo review; không giảm KDF cost im lặng.
3. **Mismatch và throttle tăng có tương quan:** có thể là credential stuffing/brute force. Kiểm tra tín hiệu security bổ sung, áp chính sách chống abuse, không lưu password/username vào metrics.
4. **Verify match bình thường nhưng session issuance giảm:** kiểm tra MFA provider, account policy, session store và revision/epoch guard; không gọi tất cả là KDF error.

**Alert phải tránh nhiễu khi lưu lượng thấp hoặc thiếu dữ liệu.** Định nghĩa lookback window, minimum request count, error budget, thời gian duy trì bất thường, nhãn service/region đủ tin cậy và runbook action. Không chọn số ngưỡng cố định cho mọi hệ thống.

## 16. Ma trận kiểm thử instrumentation

### Kiểm thử logic và bảo mật

| Trường hợp | Metric đúng cần xuất | Điều không được làm |
| --- | --- | --- |
| Argon2id password đúng | verify_total{result="match"} tăng một; duration có quan sát. | Không tăng session issued khi chưa qua MFA. |
| Password sai | verify_total{result="mismatch"} tăng một. | Không trả public response khác nhau lộ account state. |
| Encoded PHC hỏng | hash_invalid tăng; không cấp session. | Không fallback SHA-256 hoặc log PHC. |
| Native KDF/provider lỗi | provider_error/internal_error tăng; fail closed. | Không gọi sai thành mismatch rồi khóa user. |
| Request bị IP/account throttle trước KDF | rate-limit/request counter tăng, verify_total **không tăng**. | Không đo một phép KDF chưa chạy. |
| KDF semaphore đầy | kdf_rejected tăng; queue/reject metrics phản ánh đúng. | Không chạy KDF vượt ngân sách RAM. |
| Password match nhưng MFA chưa xong | verify match tăng, mfa_pending tăng, session issued giữ nguyên. | Không coi match là full login success. |
| Password match nhưng account đã reset trong lúc verify | Revision guard từ chối cấp phiên; event phù hợp. | Không phát session dựa trên hash stale. |
| Hash legacy bcrypt được verify thành công | Metric scheme=bcrypt, latency đúng. | Không gắn nhãn argon2id chỉ vì policy mới. |
| Rehash-on-login tính được PHC mới nhưng CAS conflict | rehash_conflict tăng, committed không tăng. | Không ghi đè reset mới. |
| Rehash CAS + DB commit thành công | rehash_committed tăng sau commit, snapshot compliant đối soát được. | Không tính hash() success là migration success. |
| KMS pepper mất kết nối | Dependency error tăng; credential cần pepper không verify được. | Không bỏ pepper hoặc sử dụng key mặc định. |
| Redis limiter down | degraded mode và fallback được ghi; anti-abuse còn bảo vệ. | Không để mọi login bypass rate limiting. |
| Pod restart | Counter tăng lại từ 0 theo process, rate query xử lý. | Không dùng raw delta sai khi counter reset. |
| Multi-process workers | Gauge/counter tổng hợp hợp lệ theo exporter mode. | Không cộng nhầm do cùng metric được đăng ký/lấy mẫu sai. |
| Username có ký tự nhạy cảm hoặc cực dài | Không xuất username vào metric labels/logs. | Không phát sinh series theo từng account. |
| Secret giả đặt trong password input | Không xuất hiện ở telemetry backend, APM, log, trace. | Không chỉ dựa vào redaction ở dashboard. |
| Không có traffic trong khoảng đo | Query trả no-data/N/A đúng. | Không diễn giải mẫu số bằng 0 thành thành công. |
| Scrape mất dữ liệu | Telemetry freshness alert và gap trên dashboard. | Không tuyên bố lỗi KDF bằng 0 vì thiếu series. |
| Region failover | Per-region KDF latency/queue/resource được quan sát. | Không bỏ qua user-visible auth SLO vì tổng còn ổn. |

### Pseudocode kiểm tra counter/result

~~~python
# Pseudocode pytest — cần fixture hasher, registry riêng
# để mỗi test không làm nhiễu counters/histogram toàn bộ suite.

def test_match_is_not_full_login_success(
    verifier, credential, auth_metrics, session_metrics
):
    before_verify = auth_metrics.snapshot()
    before_sessions = session_metrics.snapshot()

    assert verifier.verify(credential, "test-passphrase") is True

    assert auth_metrics.delta(before_verify, "match") == 1
    # Chưa chạy MFA/session issuance:
    assert session_metrics.delta(before_sessions, "issued") == 0


def test_invalid_hash_fails_closed(
    verifier, auth_metrics
):
    before = auth_metrics.snapshot()
    try:
        verifier.verify("not-an-argon2-phc", "test")
    except StoredCredentialUnavailable:
        pass
    else:
        raise AssertionError("Expected failure")

    assert auth_metrics.delta(before, "hash_invalid") == 1
~~~

**Pseudocode chỉ mô tả bất biến mong đợi**, không phải test executable với các fixture có sẵn; chưa chạy mã trong bài này. Ngoài unit tests, cần kiểm tra **số liệu exporter thực tế** và các collector trung gian: instrument đúng ở ứng dụng nhưng bị duplicate trong gateway hoặc mất series ở monitoring backend vẫn có thể làm dashboard sai.

## 17. Tình huống thực hành: khi KDF p99 tăng sau khi bật cost mới

**Bối cảnh:** Hệ thống đã dùng Argon2id và vừa tăng memory cost cho password hash **mới**. Một số credential legacy vẫn có m/t/p cũ. Sau rollout, p99 của login tăng, tỉ lệ 503 có lúc tăng và nhiều người dùng phản hồi “mật khẩu đúng nhưng bị từ chối”.

### Cách điều tra từ metrics

1. **Phân biệt failure:** verify mismatch có thật sự tăng không, hay provider_error, rate_limited, KDF capacity rejected hoặc MFA/session errors tăng?
2. **Xem workload:** KDF verify_total theo scheme, policy cohort và old/new hash profile; không gán nhãn từ input do user gửi.
3. **Tách queue wait và execution:** verify p99 tăng do thuật toán thực thi lâu hơn hay do chờ semaphore?
4. **Đối chiếu RAM/CPU:** memory_cost mới × in-flight có vượt dung lượng node không? Có OOM/restarts không?
5. **Kiểm tra reader compatibility:** mọi instance/region đã support hash mới chưa? Hash_invalid tăng có thể là deployment mismatch.
6. **Kiểm tra rehash-on-login:** hash_new để nâng cấp có đang chạy **trong request** làm tăng tải KDF, hay bị CAS conflict rồi lặp lại?
7. **Xem hệ thống phụ thuộc:** DB leader/replica lag, Redis limiter degraded mode, KMS pepper timeout, MFA/session provider?
8. **So sánh synthetic login bằng test credential** ở runtime mới/cũ, không sử dụng password người dùng thật.
9. **Quyết định hành động:** giới hạn queue/concurrency, bổ sung compute, tạm dừng rehash background hoặc rollout write-new có kiểm soát; không tự hạ Argon2id hoặc bỏ salt/pepper.
10. **Theo dõi lại cả latency, login terminal outcomes và security control availability**, không chỉ một đường p99.

**Một lỗi chẩn đoán phổ biến:** thấy 503 tăng rồi kết luận “Argon2id bị hỏng” trong khi thực ra phần lớn request bị **từ chối trước KDF vì Redis limiter hoặc queue full**. Nếu không phân biệt request, KDF invocation và full auth flow, mọi quyết định sẽ dựa trên mẫu số sai.

### Bảng câu hỏi để nghiệm thu

| Câu hỏi | Bằng chứng cần |
| --- | --- |
| KDF mới có làm yếu an toàn không? | Policy/PHC metadata và review cost, không chỉ latency. |
| Tăng p99 xảy ra ở bước nào? | KDF duration + queue wait + end-to-end spans. |
| Lỗi có ảnh hưởng mọi account? | Aggregate theo scheme/policy/region, không công khai từng user. |
| Sai mật khẩu và lỗi backend đã tách đúng chưa? | verify outcome counter + log đã redacted. |
| Có vô tình bypass MFA/rate limit khi quá tải không? | MFA/limiter mode metrics và security tests. |
| Rollback code có verify được hash đã tạo không? | Fixture compatibility trên image rollback và canary. |
| Telemetry có lộ secret không? | Kiểm thử canary secret giả qua gateway/APM/log/trace/metrics. |

## 18. Checklist đưa metric xác minh vào production

1. **Tách rõ ba lớp:** KDF verify, HTTP login request và full authentication flow/session issuance.
2. **Chốt điểm tăng counter:** một verify invocation kết thúc đếm một lần, không đếm trước KDF hoặc đếm trùng ở middleware/handler.
3. **Result labels là enum cố định:** match/mismatch/hash_invalid/provider_error/internal_error; không lấy exception text.
4. **Metric labels có cardinality thấp**, không chứa user/email/IP/request ID/password/hash/pepper/token.
5. **Duration dùng monotonic clock**, đơn vị giây; tách verify, queue wait và end-to-end login.
6. **KDF inflight, rejected, queue, RSS/CPU/OOM** được giám sát cùng latency, đặc biệt cho Argon2id/scrypt memory-hard.
7. **Hash verification dùng salt/cost/input profile của bản ghi**, không lấy policy tạo mới thay cho metadata cũ.
8. **MFA/session/account state** được đo riêng; password match không bằng login success.
9. **Rate limit và dummy verification** được instrument không lộ account existence; không hạ limiter khi Redis lỗi.
10. **Rehash-on-login** có attempt/commit/conflict/failed và snapshot DB đối soát; không tăng committed trước transaction commit.
11. **Hệ thống nhiều instance/region** có phân biệt target/process, đúng cách tính rate từ counter reset và gauge aggregation.
12. **PromQL histogram percentile** dùng bucket phù hợp, có traffic gate và cách hiển thị N/A khi không có dữ liệu.
13. **Logs/traces/collector được redacted ngay tại nguồn**, không capture login request body hay credential fields.
14. **Đặt alert có runbook** cho provider/hash error, p95/p99, capacity overload, limiter/KMS outage, authentication SLO và thiếu telemetry.
15. **Kiểm thử các đường lỗi**: sai mật khẩu, hash malformed, rate-limited, MFA pending, CAS conflict, region failover và exporter outage.
16. **Đối chiếu metric với thực tế** bằng synthetic accounts/fixtures, không dùng mật khẩu production trong test.
17. **Review access/retention** đối với security logs/audit, metrics và traces; mọi correlation ID phải có chính sách truy cập.
18. **Không dùng kết quả telemetry làm lý do tự hạ KDF** hoặc chấp nhận credential chưa được xác minh.

**Ghi nhớ:** **Metric xác minh** cần đo đúng số lần password KDF được gọi, kết quả match/mismatch/lỗi, thời gian verify, queue wait và tài nguyên KDF. Đây **không phải tỷ lệ đăng nhập thành công** cho đến khi account state, MFA, session issuance và các điều kiện nhất quán đều đạt. Số liệu hữu ích nhất là số liệu **có mẫu số, ranh giới và quyền riêng tư rõ ràng**: đủ để nhận biết brute force, lỗi thư viện Argon2id/bcrypt/scrypt/PBKDF2, quá tải và vấn đề migration, nhưng không bao giờ làm lộ mật khẩu hay hạ cấp xác thực.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/), [Prometheus Histograms and Summaries](https://prometheus.io/docs/practices/histograms/), [Prometheus Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/), [OpenTelemetry Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/), [OpenTelemetry Traces](https://opentelemetry.io/docs/concepts/signals/traces/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Khi triển khai thực, cần đối chiếu phiên bản SDK, exporter, thư viện mật mã và chính sách bảo vệ dữ liệu đang áp dụng.
