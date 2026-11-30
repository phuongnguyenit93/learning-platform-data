# Đo thời gian verify: theo dõi độ trễ xác minh password KDF

## 1. Vì sao phải đo thời gian verify?

Mỗi lần người dùng đăng nhập, hệ thống phải lấy credential record, đọc thuật toán và tham số đã lưu, rồi chạy password hashing/key derivation function (KDF) để xác minh password ứng viên. Với Argon2id, bcrypt, scrypt và PBKDF2, phép tính được cố ý làm tốn tài nguyên để tăng chi phí dò đoán ngoại tuyến. Vì vậy, thời gian verify ảnh hưởng trực tiếp đến trải nghiệm đăng nhập và khả năng phục vụ của authentication service.

Nếu không đo riêng thời gian KDF, một endpoint login chậm có thể bị quy nhầm cho database, network, MFA hoặc session store. Ngược lại, nếu chỉ đo tổng thời gian request, nhóm vận hành sẽ không biết profile Argon2id mới, record bcrypt legacy, hàng đợi KDF hay một backend lỗi đang gây ra độ trễ.

**Đo thời gian verify** là ghi nhận khoảng thời gian thực tế từ lúc bắt đầu đến lúc kết thúc phép xác minh password, sau đó tổng hợp theo thuật toán, profile và kết quả ở mức không định danh. Số đo cần đủ chính xác để phát hiện regression, nhưng không được làm lộ password, hash record, salt, pepper hoặc token.

Bài **“Đo thời gian verify”** thuộc chương **Giám sát vận hành** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt và PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào **đo lường, phân tích và cảnh báo độ trễ xác minh password** trong môi trường thực tế.

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt KDF verify duration với queue wait, database lookup, rehash, MFA và end-to-end login latency.
- Dùng đồng hồ monotonic để đo thời gian xử lý một phép verify.
- Thiết kế histogram, bucket và percentile p50/p95/p99.
- Gắn metric với scheme/profile/outcome có cardinality thấp.
- Instrument Argon2id, bcrypt, scrypt và PBKDF2 mà không ghi dữ liệu bí mật.
- So sánh benchmark với production telemetry và phát hiện regression.
- Đo riêng rehash, admission wait, KDF execution và tổng login flow.
- Thiết lập dashboard, alert và runbook dựa trên SLO.
- Kiểm thử tính đúng đắn của instrumentation, kể cả các nhánh mismatch và exception.

## 2. Định nghĩa chính xác khoảng thời gian cần đo

Thời gian verify là khoảng thời gian thư viện KDF dùng để xác minh password ứng viên với một credential record. Để số đo có ý nghĩa, phải xác định rõ điểm bắt đầu và kết thúc.

\[
T_{\text{verify}} = T_{\text{KDF end}} - T_{\text{KDF start}}
\]

Ví dụ:

1. Ứng dụng đã đọc credential record và kiểm tra định dạng.
2. Ứng dụng gọi hàm verify của thư viện.
3. Thư viện parse record, lấy salt và tham số, chạy KDF và so sánh verifier.
4. Hàm verify trả kết quả hoặc ném exception.
5. Ứng dụng ghi nhận duration rồi xử lý kết quả.

Có thể đo bao gồm chi phí parse/dispatch của thư viện nếu đó là boundary tự nhiên của API verify. Điều quan trọng là giữ boundary nhất quán giữa các lần đo và ghi rõ định nghĩa trong metric documentation.

### Đừng gộp mọi thời gian vào một metric

| Khoảng thời gian | Bắt đầu/kết thúc | Metric nên có |
| --- | --- | --- |
| Credential lookup | Bắt đầu query đến khi có record hoặc not found. | credential lookup duration. |
| KDF admission wait | Bắt đầu chờ semaphore/slot đến khi có slot hoặc timeout. | KDF queue wait duration. |
| KDF verify | Gọi verifier đến khi verifier trả kết quả/exception. | password verify duration. |
| Rehash | Bắt đầu tạo verifier theo writer profile đến khi tạo xong. | password rehash duration. |
| Credential write | Bắt đầu update/CAS đến khi commit hoặc conflict. | credential update duration. |
| MFA | Bắt đầu verify factor đến khi có kết quả. | MFA verify duration. |
| Login end-to-end | Bắt đầu xử lý request ở service đến khi hoàn tất response nội bộ. | login request duration. |

Ví dụ một login có thể mất 350 ms, trong đó database lookup 20 ms, queue wait 40 ms, KDF verify 180 ms, rehash 70 ms và phần còn lại 40 ms. Nếu chỉ ghi một metric login duration, nhóm vận hành không thể biết KDF hay queue đang chiếm phần lớn thời gian.

### Trường hợp không chạy KDF

Nếu account không tồn tại và hệ thống không chạy dummy verification, request không có KDF verify duration. Ghi nhận login outcome ở metric login flow; không tạo một quan sát KDF giả bằng 0 giây.

Nếu hệ thống có dummy verification để giảm account enumeration, đó là một KDF job thực tế. Có thể đo duration với profile dummy được allowlist và outcome nội bộ phù hợp, nhưng không tiết lộ trạng thái account qua response hoặc telemetry có quyền truy cập rộng.

## 3. Dùng monotonic clock, không dùng wall clock

Để đo duration, dùng **đồng hồ monotonic**: đồng hồ chỉ tiến về phía trước và không bị thay đổi bởi đồng bộ NTP, người dùng chỉnh giờ hoặc thay đổi múi giờ.

Trong Python, dùng:

- **time.perf_counter_ns()** để đo khoảng thời gian với độ phân giải cao.
- **time.perf_counter()** nếu cần số giây dạng float.

Không dùng **time.time()** để tính duration vì wall clock có thể nhảy tiến/lùi. Wall clock vẫn phù hợp để gắn timestamp cho event, nhưng không phải nguồn đo elapsed time.

Ví dụ:

~~~python
from time import perf_counter_ns


started_ns = perf_counter_ns()
# Thực hiện một phép verify.
elapsed_seconds = (perf_counter_ns() - started_ns) / 1_000_000_000
~~~

Đồng hồ monotonic không cho biết thời điểm lịch thực tế. Nó chỉ dùng để tính khoảng thời gian trong cùng một process/clock domain.

### Quy tắc đo

- Bắt đầu ngay trước khi gọi verifier.
- Kết thúc ngay sau khi verifier trả về hoặc ném exception.
- Đo cả mismatch và lỗi thực thi; phân loại outcome riêng.
- Không bắt đầu timer trước khi chờ semaphore nếu metric chỉ muốn đo KDF.
- Nếu cần đo queue wait, dùng timer riêng.
- Không trừ timestamp từ hai process hoặc hai máy khác nhau.
- Dùng cùng đơn vị cho toàn metric, ưu tiên giây trong telemetry.
- Không làm tròn quá sớm trước khi đưa vào histogram.

## 4. Thời gian verify của từng thuật toán

Các thuật toán khác nhau về cách sử dụng CPU, RAM và tham số. Không nên gộp tất cả thành một đường latency mà không có nhãn scheme/profile.

| Thuật toán | Tham số có thể ảnh hưởng duration | Điều cần theo dõi |
| --- | --- | --- |
| **Argon2id** | Memory cost m, time cost t, parallelism p, phiên bản và implementation. | Duration, peak RSS, memory pressure, CPU throttling và concurrency. |
| **bcrypt** | Cost factor, variant, implementation và giới hạn input. | Duration theo cost/legacy profile, CPU và worker saturation. |
| **scrypt** | N, r, p, max memory và implementation. | Duration, peak memory, allocation failure và CPU/memory bandwidth. |
| **PBKDF2** | PRF, iteration count, derived-key length và implementation. | Duration theo iteration profile và CPU saturation. |

### Không có một ngưỡng thời gian chung cho mọi hệ thống

Một profile Argon2id có thể mất thời gian khác nhau giữa máy developer, container production, CPU quota khác nhau hoặc thư viện được build khác nhau. Bcrypt cost cao hơn thường làm verify chậm hơn; PBKDF2 nhiều iterations cũng làm thời gian tăng. Với scrypt, N/r/p và cách implementation lập lịch ảnh hưởng cả memory lẫn thời gian.

Hãy xác định profile hiện hành theo hướng dẫn bảo mật, sau đó benchmark trên phần cứng và giới hạn tài nguyên gần production. **Không hạ KDF cost chỉ vì dashboard báo chậm** trước khi tìm nguyên nhân và đánh giá rủi ro.

### Record legacy

Credential database có thể đồng thời chứa Argon2id profile mới, Argon2id profile cũ, bcrypt, scrypt và PBKDF2. Verifier phải dùng tham số lưu trong record đã được validate. Vì thế, latency có thể có nhiều cụm phân bố.

Gắn metric với một profile ID nội bộ, ví dụ argon2id_current hoặc bcrypt_legacy. Không gắn nguyên PHC/MCF string hay tham số tùy ý lấy từ record vào label.

## 5. Instrumentation: đo đúng boundary của verifier

Ví dụ sau minh họa với Python, Prometheus client và thư viện argon2-cffi. Profile ID phải được phân loại từ một allowlist đã validate; không nhận label tùy ý từ request hoặc hash record.

~~~python
from time import perf_counter_ns

from argon2 import PasswordHasher, exceptions
from prometheus_client import Histogram


VERIFY_SECONDS = Histogram(
    "auth_password_verify_duration_seconds",
    "Time spent inside the password verifier.",
    labelnames=("scheme", "profile", "outcome"),
    buckets=(
        0.01, 0.025, 0.05, 0.075, 0.1,
        0.15, 0.2, 0.3, 0.5, 0.75, 1.0, 2.0,
    ),
)

hasher = PasswordHasher()
ALLOWED_ARGON2_PROFILES = {
    "argon2id_current",
    "argon2id_legacy",
}


def verify_argon2id(
    stored_phc: str,
    candidate_password: str,
    profile_id: str,
) -> bool:
    # profile_id is classified from the validated record using an allowlist.
    if profile_id not in ALLOWED_ARGON2_PROFILES:
        raise ValueError("unsupported_profile")
    started_ns = perf_counter_ns()
    outcome = "backend_error"

    try:
        hasher.verify(stored_phc, candidate_password)
        outcome = "matched"
        return True
    except exceptions.VerifyMismatchError:
        outcome = "mismatch"
        return False
    except exceptions.InvalidHashError:
        outcome = "invalid_record"
        raise
    except exceptions.VerificationError:
        outcome = "backend_error"
        raise
    finally:
        elapsed_seconds = (
            perf_counter_ns() - started_ns
        ) / 1_000_000_000

        try:
            VERIFY_SECONDS.labels(
                scheme="argon2id",
                profile=profile_id,
                outcome=outcome,
            ).observe(elapsed_seconds)
        except Exception:
            # Telemetry failure must not replace the authentication result.
            # Report it through a separate, non-blocking health path.
            pass
~~~

### Vì sao dùng finally?

Nếu chỉ observe duration khi verify thành công, dashboard sẽ bỏ qua các lần password mismatch và backend exception. Những nhánh này vẫn tiêu tốn thời gian và có thể là tín hiệu của credential stuffing, record hỏng hoặc lỗi hạ tầng.

Trong ví dụ, mismatch là một kết quả xác minh bình thường; record không hợp lệ và backend error được ném lại sau khi metric đã ghi. Ứng dụng thật cần ánh xạ exception theo đúng phiên bản thư viện và giữ nguyên semantics của authentication flow.

### Điều cần hoàn thiện trong production

- Phân loại profile trước khi gọi hàm, bằng parser/allowlist có giới hạn.
- Không log stored_phc, candidate_password, salt hoặc digest.
- Chỉ dùng các giá trị label cố định.
- Đặt histogram registration một lần ở cấp module/process.
- Tránh tạo metric object mới cho mỗi request.
- Đảm bảo metric exporter không công khai endpoint cho người dùng không có quyền.
- Kiểm tra lỗi metric backend không làm thay đổi kết quả xác thực.

## 6. Đo queue wait và KDF duration riêng biệt

Nếu service dùng semaphore để giới hạn KDF concurrency, request có thể phải chờ trước khi bắt đầu verify. Thời gian chờ này không phải thời gian tính toán password hash.

~~~python
from time import perf_counter_ns


def acquire_kdf_slot(semaphore, queue_wait_histogram, timeout_seconds):
    started_ns = perf_counter_ns()
    acquired = semaphore.acquire(timeout=timeout_seconds)

    elapsed_seconds = (
        perf_counter_ns() - started_ns
    ) / 1_000_000_000

    try:
        queue_wait_histogram.observe(elapsed_seconds)
    except Exception:
        # A metrics failure must not lose or leak an acquired semaphore slot.
        pass
    return acquired
~~~

Một request có thể có:

- Queue wait thấp, KDF duration cao: profile KDF hoặc CPU/memory behavior cần xem xét.
- Queue wait cao, KDF duration ổn định: concurrency hoặc traffic vượt capacity.
- Queue wait và KDF duration cùng tăng: có thể do resource contention hoặc CPU throttling.
- KDF duration ổn định nhưng login duration tăng: điều tra DB, MFA, session, network hoặc downstream service.

Không đặt timer quanh cả semaphore và KDF rồi gắn nhãn đó là password verify duration. Làm vậy sẽ khiến việc phân tích cost của thuật toán sai lệch.

## 7. Histogram và percentile p50/p95/p99

Một metric duration nên dùng **histogram** để giữ phân bố quan sát. Histogram ghi số lượng observation vào các bucket; từ đó hệ thống telemetry có thể ước lượng percentile trên một cửa sổ thời gian.

- **p50:** một nửa số lần verify nhanh hơn hoặc bằng mức này.
- **p95:** khoảng 95% số lần verify nằm ở hoặc dưới mức này.
- **p99:** khoảng 99% số lần verify nằm ở hoặc dưới mức này; hữu ích để theo dõi tail latency.
- **max:** lần chậm nhất trong tập đo, rất nhạy với outlier và không thay thế percentile.
- **count/rate:** số phép verify và tốc độ phát sinh observation.

Ví dụ, p50 là 80 ms nhưng p99 là 900 ms có thể cho thấy phần lớn request bình thường trong khi một nhóm nhỏ bị queue, throttling hoặc contention.

### Bucket phải dựa trên profile thật

Một bộ bucket minh họa có thể bao phủ từ 10 ms đến 2 giây, nhưng không phải cấu hình mặc định cho mọi service. Hãy:

1. Benchmark profile KDF hiện hành trên đúng runtime.
2. Xem phân bố production baseline.
3. Đặt bucket dày hơn quanh vùng SLO và nơi cần phát hiện regression.
4. Có bucket đủ lớn để nhận diện outlier.
5. Giữ cấu trúc bucket ổn định để so sánh theo thời gian.
6. Kiểm tra số observation và traffic trước khi kết luận từ percentile.

Nếu bucket quá rộng ở vùng latency thường gặp, p95/p99 sẽ kém chính xác. Nếu quá nhiều bucket, chi phí telemetry và storage tăng.

### Prometheus query minh họa

p95 theo scheme/profile:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, scheme, profile) (
    rate(auth_password_verify_duration_seconds_bucket[5m])
  )
)
~~~

p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, scheme, profile) (
    rate(auth_password_verify_duration_seconds_bucket[5m])
  )
)
~~~

Throughput verify theo profile:

~~~promql
sum by (scheme, profile) (
  rate(auth_password_verify_duration_seconds_count[5m])
)
~~~

Các query chỉ là ví dụ cho Prometheus classic histogram. Tên metric và label phải khớp instrumentation thực tế.

### Histogram và Summary

| Loại | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| Histogram | Lưu bucket counts, có thể tổng hợp qua nhiều instance. | Thường phù hợp cho percentile service-wide. |
| Summary | Có thể tính quantile ở client/process. | Hữu ích cho quan sát cục bộ nhưng quantile không cộng gộp đơn giản qua replicas. |

Nếu service có nhiều replica, đừng cộng p99 Summary của từng pod để suy ra p99 toàn fleet. Dùng histogram bucket counts và tính quantile sau khi aggregate.

## 8. OpenTelemetry: dùng đơn vị giây và attributes có giới hạn

Nếu hệ thống dùng OpenTelemetry, tạo Histogram instrument với unit s và mô tả boundary. Ví dụ pseudo-code:

~~~python
meter = meter_provider.get_meter("auth-service")

verify_duration = meter.create_histogram(
    name="auth.password.verify.duration",
    unit="s",
    description="Duration of a password verification operation",
)

verify_duration.record(
    elapsed_seconds,
    attributes={
        "auth.scheme": "argon2id",
        "auth.profile": "argon2id_current",
        "auth.outcome": "mismatch",
    },
)
~~~

Tên API cụ thể phụ thuộc SDK và ngôn ngữ. Điều quan trọng là attributes phải có cardinality thấp, được chuẩn hóa và không chứa dữ liệu người dùng.

### Không đưa các trường sau vào attributes

- Password, password fragment hoặc password-derived digest.
- PHC/MCF record, salt hoặc pepper.
- Username, email, account ID hoặc phone.
- Session ID, access/refresh token, reset token.
- Raw IP hoặc user-agent nếu không có policy và mục đích riêng.
- Exception message hoặc request body.
- Cost parameters tùy ý từ record chưa validate.

Dùng profile ID allowlist thay cho nguyên chuỗi hash. Nếu cần điều tra một account cụ thể, dùng quy trình audit có quyền hạn riêng; không biến account identifier thành metric label.

## 9. Đo theo outcome nhưng không tiết lộ danh tính

Thời gian verify có thể được tổng hợp theo một tập outcome nhỏ:

| Outcome | Ý nghĩa | Có KDF duration? |
| --- | --- | --- |
| matched | Password khớp với record. | Có. |
| mismatch | Password không khớp; KDF đã chạy. | Có. |
| invalid_record | Record hỏng hoặc không hợp lệ. | Có thể rất ngắn nếu bị từ chối trước KDF; nên tách parser metric. |
| backend_error | KDF library/resource/backend phát sinh lỗi. | Có nếu lỗi xảy ra sau khi bắt đầu verifier. |
| capacity_rejected | Không có slot hoặc admission bị từ chối trước KDF. | Không; ghi admission/queue metric. |
| account_not_found | Không có credential record và không chạy dummy KDF. | Không; ghi login flow outcome. |

Đừng dùng username, email hoặc account ID làm label để biết ai thường đăng nhập chậm. Các label đó tạo cardinality rất lớn và tăng nguy cơ lộ dữ liệu cá nhân.

Nếu hệ thống có dummy verification, đó là một phép KDF thật và có thể được đo bằng profile dummy đã allowlist. Tuy vậy, metric không được đưa trạng thái account vào telemetry có quyền truy cập rộng.

## 10. Tách verify duration khỏi rehash duration

Khi một password đúng được xác minh bằng profile cũ, ứng dụng có thể tạo verifier mới với profile hiện hành. Một login như vậy thực hiện hai KDF operations:

1. Verify password bằng scheme/profile trong record cũ.
2. Rehash password vừa xác minh bằng writer profile hiện hành.
3. Cập nhật credential record bằng transaction hoặc CAS.

Nên có metric riêng:

- auth_password_verify_duration_seconds
- auth_password_rehash_duration_seconds
- auth_credential_update_duration_seconds
- auth_login_duration_seconds

Nếu gộp rehash vào verify duration, profile cũ có thể bị đánh giá chậm hơn thực tế. Ngược lại, nếu chỉ đo verify, dashboard có thể bỏ sót việc rehash làm login latency tăng.

### Khi rehash bị hoãn

Nếu password verify và MFA đã hoàn tất nhưng rehash được hoãn theo policy vì capacity, ghi outcome migration riêng như rehash_deferred. Không ghi nó thành verifier error hoặc password mismatch.

Nếu KDF verify không chạy được do backend/capacity hoặc pepper không truy cập được, không được giả lập một kết quả verify thành công. Metric phải phản ánh đúng giai đoạn thất bại.

## 11. So sánh production telemetry với benchmark

Benchmark trả lời câu hỏi: một profile chạy nhanh/chậm thế nào trong điều kiện thử nghiệm đã kiểm soát? Production telemetry trả lời: người dùng thực tế đang trải nghiệm gì dưới traffic, concurrency và hạ tầng hiện tại?

| Khía cạnh | Benchmark | Production telemetry |
| --- | --- | --- |
| Mục tiêu | So sánh profile và capacity. | Phát hiện regression và sự cố đang xảy ra. |
| Workload | Có thể cố định password giả và record test. | Traffic thật nhưng không thu password. |
| Phần cứng | Cần ghi rõ CPU/RAM/runtime. | Phản ánh nhiều host class và contention. |
| Concurrency | Do test harness điều khiển. | Thay đổi theo traffic và autoscaling. |
| Đo lường | p50/p95/p99, throughput, RSS, CPU. | Histogram duration, queue, error, resource metrics. |
| Giới hạn | Không đại diện toàn bộ production. | Không tự chứng minh nguyên nhân nếu thiếu phân rã. |

### Quy trình benchmark có thể lặp lại

- Chạy warm-up để thư viện và runtime ổn định.
- Dùng password và credential records giả.
- Test từng scheme/profile legacy và hiện hành.
- Giữ cùng CPU quota, memory limit, runtime và dependency version.
- Đo một job, tải thông thường và burst.
- Tách verify mismatch, verify matched và rehash.
- Ghi p50/p95/p99, throughput, peak RSS, CPU throttling và lỗi.
- Lặp lại đủ nhiều lần, ghi rõ phiên bản build và môi trường.
- Không chạy profile memory-hard quá nặng trên shared production mà chưa có capacity approval.

Không dùng một con số benchmark từ laptop làm SLO production.

## 12. Phân tích nguyên nhân khi verify chậm

Khi p95/p99 tăng, kiểm tra theo thứ tự để khoanh vùng:

| Quan sát | Khả năng cần điều tra | Metric đối chiếu |
| --- | --- | --- |
| Verify duration tăng, queue wait ổn định | CPU quota, memory bandwidth, profile cost, library build. | CPU throttling, RSS, profile distribution. |
| Queue wait tăng, verify duration ổn định | KDF concurrency cap, traffic burst, worker pool. | In-flight jobs, queue depth, admission rejection. |
| Chỉ một profile chậm | Legacy cost khác, parser, implementation hoặc record population. | Scheme/profile histogram. |
| Chỉ một region chậm | Host class, node pressure, network dependency hoặc deployment drift. | Region/instance class, CPU/RAM, build. |
| Verify bình thường, login chậm | DB lookup, MFA, session, downstream services. | Component durations, end-to-end latency. |
| Rehash tăng, login p99 tăng | Tỷ lệ legacy records hoặc writer profile mới nặng hơn. | Rehash count/duration, profile age. |
| Error tăng cùng duration | KDF allocation failure, malformed records, dependency errors. | Outcome counts, exception code, OOM. |
| Duration có spikes rời rạc | GC, noisy neighbor, autoscaling, cold start. | Runtime pauses, node metrics, deployment events. |

Đừng lập tức giảm time/memory cost. Trước hết xác định liệu latency đến từ profile, queue, CPU/RAM contention, record legacy hay dependency ngoài KDF.

## 13. Dashboard vận hành cho password verify

Một dashboard hữu ích có thể chia thành bốn hàng:

**Hàng 1 — Latency**
- KDF verify p50/p95/p99 theo scheme/profile.
- Login end-to-end p50/p95/p99.
- Queue wait p95/p99.
- Rehash duration và credential update duration.

**Hàng 2 — Volume và outcome**
- Verify operations/second.
- Matched, mismatch, invalid record và backend error rates.
- Admission rejected và queue timeout.
- Rehash needed, committed, deferred và CAS conflict.

**Hàng 3 — Resource**
- CPU utilization và throttling.
- Process RSS/peak RSS và container memory working set.
- OOM/restarts.
- KDF jobs in-flight và queue depth.
- Worker/thread pool saturation.

**Hàng 4 — Change context**
- Release/build version.
- KDF writer profile version.
- Tỷ lệ record legacy theo scheme/profile.
- Region và instance class.
- Thời điểm rollout, config change và autoscaling.

Giữ dashboard aggregate. Không tạo panel cho từng account hoặc hiển thị password record trong exemplar/trace.

## 14. Cảnh báo và SLO

Alert cần dựa trên SLO của authentication service và baseline đã đo. Không có một p95/p99 threshold đúng cho mọi ứng dụng.

Ví dụ policy minh họa:

- p95 verify vượt ngưỡng đã phê duyệt liên tục trong một cửa sổ đủ dài.
- p99 login tăng cùng queue wait hoặc CPU throttling.
- KDF admission rejection tăng bất thường.
- OOM hoặc memory allocation failure xuất hiện.
- Backend error rate tăng theo scheme/profile.
- Tỷ lệ rehash deferred tăng kéo dài.
- Một profile legacy tạo tail latency lớn hơn baseline.
- Metric ngừng gửi hoặc histogram count về 0 bất thường trong khi login traffic vẫn tồn tại.

### Alert tránh nhiễu

- Dùng cửa sổ thời gian đủ để loại bỏ một spike ngắn.
- Kết hợp latency với traffic/error/resource signals.
- Tách alert per region khi cần để khoanh vùng.
- Không alert theo username hoặc account ID.
- Có no-data alert cho pipeline metrics quan trọng.
- Ghi runbook link và hành động đầu tiên cho mỗi alert.
- Không tự động downgrade KDF cost chỉ vì alert latency.

## 15. Timing và bảo mật: không biến metric thành kênh rò rỉ

Thời gian xử lý có thể phụ thuộc thuật toán, cost profile, tình trạng cache, CPU load và loại record. Nếu công khai metric chi tiết, attacker có thể suy luận một số thông tin về hệ thống hoặc trạng thái tài khoản.

Các nguyên tắc:

- Metrics endpoint chỉ truy cập từ monitoring network/identity được phép.
- Không expose per-account verify latency.
- Không trả profile ID hoặc nguyên nhân nội bộ cho client.
- Giữ thông báo login failure công khai chung theo policy.
- Không dùng duration để phân biệt username tồn tại/không tồn tại ở public response.
- Nếu dùng dummy verification để giảm account enumeration, kiểm soát KDF budget và đo nội bộ.
- Dùng constant-time comparison khi ứng dụng tự so sánh derived key.
- Không kỳ vọng toàn bộ login flow có thời gian hoàn toàn constant-time; giảm timing signal theo threat model và tránh lộ thông tin trực tiếp.

Một KDF có thể cần thời gian khác nhau khi record dùng profile khác nhau. Điều đó không phải lý do để sửa tham số trong record. Verifier phải xác minh theo profile đã lưu và được allowlist.

## 16. Sampling, overhead và độ tin cậy của metric

Histogram metric thường ghi một observation cho mỗi phép verify; số lượng này thường phù hợp nếu instrumentation nhẹ. Trace sampling có thể được dùng để giảm chi phí trace, nhưng không nên dựa vào trace sampling làm nguồn duy nhất cho percentile của KDF.

- Histogram là nguồn tổng hợp chính cho latency distribution.
- Trace giúp phân rã một request cụ thể khi cần, với sampling và quyền truy cập phù hợp.
- Log event có thể ghi outcome/profile, không cần ghi mọi duration nếu histogram đã đủ.
- Nếu sample log, không sample theo password hoặc account ID.
- Đo overhead instrumentation trong benchmark; không serialize object lớn trong hot path.
- Không gọi network exporter đồng bộ trên thread đang chạy KDF.
- Dùng batch exporter/async pipeline theo cấu hình an toàn.
- Khi metrics backend lỗi, authentication không được thay đổi kết quả chỉ vì metric không gửi được.

### Cardinality là một phần của độ tin cậy

Nếu mỗi account tạo một label riêng, metric store có thể phình ra và mất khả năng truy vấn. Dùng tập scheme/profile/outcome nhỏ, ổn định; không đưa raw parameters hoặc request identifiers vào label.

## 17. Kiểm thử instrumentation

Cần kiểm tra cả độ chính xác của timer và nội dung metric.

| Test | Cách kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Monotonic timer | Mock clock hoặc đo function stub có delay kiểm soát. | Duration không âm và gần khoảng delay theo sai số test. |
| Success | Verify password đúng. | Một observation với outcome matched. |
| Mismatch | Verify password sai. | Một observation với outcome mismatch. |
| Invalid record | Cấp record malformed. | Outcome invalid_record/parser error được phân loại đúng. |
| Backend exception | Giả lập KDF library error. | Observation được ghi trong finally; exception vẫn được xử lý đúng. |
| Capacity reject | Không cấp KDF slot. | Queue/admission metric tăng; không có KDF observation giả. |
| Queue wait | Giữ semaphore trong test. | Queue wait được đo riêng với verify duration. |
| Rehash | Profile cũ cần nâng. | Verify và rehash có metric riêng. |
| CAS conflict | Update credential đồng thời. | Rehash conflict metric, không tính là verify mismatch. |
| Profile legacy | Verify record từ scheme cũ. | Label profile đúng allowlist. |
| Label validation | Cấp profile/outcome ngoài allowlist. | Không tạo label mới tùy ý. |
| Secret hygiene | Tìm canary trong metrics/logs/traces. | Không có password, PHC, salt, pepper hoặc token. |
| Multi-replica aggregation | Tổng hợp histogram từ nhiều instance. | p95/p99 được tính từ bucket aggregate. |
| No traffic | Không có verify operation. | Dashboard thể hiện no data/zero count rõ ràng. |
| Exporter failure | Làm metrics exporter lỗi trong test. | Authentication vẫn tuân theo verifier result và policy. |

Không test timer bằng sleep dài trong unit suite. Dùng fake clock hoặc stub có thời gian điều khiển được; benchmark hiệu năng là một loại test riêng.

## 18. Tình huống thực hành

**Tình huống A — Login p99 tăng nhưng KDF p99 ổn định.** Người dùng báo đăng nhập chậm sau khi thêm một bước MFA.

*Phân tích:* KDF không phải nguyên nhân chính. So sánh login end-to-end với MFA duration, session lookup và downstream latency.

**Tình huống B — Argon2id verify duration tăng sau khi tăng memory cost.** CPU không tăng nhiều nhưng container memory pressure cao.

*Phân tích:* Kiểm tra profile mới, concurrency, RSS, cgroup memory và node placement. Xác nhận KDF admission vẫn giữ cap; không nhân memory cost với lanes khi ước lượng cơ bản.

**Tình huống C — Queue wait tăng, KDF duration không đổi.** Nhiều request chờ semaphore trong giờ cao điểm.

*Phân tích:* Traffic/concurrency vượt capacity. Xem queue depth, in-flight jobs, rate limit, replica và node capacity; không kết luận KDF profile chậm.

**Tình huống D — Bcrypt legacy có tail latency cao.** Một nhóm record dùng cost factor cũ cao hơn phần còn lại.

*Phân tích:* Tách profile distribution, xác minh record theo cost đã lưu và lập kế hoạch rehash sau login thành công. Không sửa cost trực tiếp trong record.

**Tình huống E — Dashboard chỉ ghi duration khi password đúng.** Tỷ lệ login sai tăng mạnh nhưng KDF load không xuất hiện.

*Phân tích:* Instrumentation bỏ qua mismatch. Ghi duration trong finally cho mọi lần verifier thực sự chạy; phân loại mismatch riêng.

**Tình huống F — Metric label chứa username.** Mỗi lần login tạo một time series mới.

*Phân tích:* Cardinality cao và rò rỉ dữ liệu cá nhân. Loại username/email/account ID khỏi labels; dùng profile/outcome enum.

**Tình huống G — Metric ghi 0 ms khi KDF slot đầy.** Hệ thống đặt duration bằng 0 cho request không chạy verify.

*Phân tích:* Đây không phải một phép verify. Ghi admission rejection và queue wait; không đưa observation giả vào KDF histogram.

**Tình huống H — Rehash làm tăng login duration nhưng verify dashboard không đổi.** Người dùng legacy đều rehash sau login.

*Phân tích:* Đây là hành vi mong đợi khi metrics được tách đúng. Xem rehash duration, tỷ lệ record cần nâng và credential update latency.

**Tình huống I — Một region chậm hơn sau rollout.** Các region khác giữ baseline.

*Phân tích:* So sánh build, CPU class, quota, memory limit, profile config và node pressure. Không gộp fleet ngay nếu cần khoanh vùng.

**Tình huống J — p99 nhảy do ít traffic.** Chỉ có vài request trong cửa sổ 5 phút.

*Phân tích:* Percentile từ mẫu ít không ổn định. Xem histogram count, mở rộng cửa sổ và dùng no-data/low-volume handling trong alert.

**Tình huống K — Account không tồn tại có login latency ngắn hơn.** Hệ thống không chạy dummy KDF.

*Phân tích:* Có thể tạo timing signal về account existence. Đánh giá threat model, response uniformity và dummy verification có kiểm soát; không công khai per-account timing.

**Tình huống L — Metrics exporter lỗi làm login thất bại.** Code instrumentation ném exception khi backend metrics không sẵn sàng.

*Phân tích:* Telemetry phải fail independently theo policy. Bắt lỗi exporter ở adapter, không làm thay đổi kết quả KDF hoặc cấp session sai.

## 19. Ma trận kiểm thử vận hành

| ID | Ca kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| VM-01 | Verify Argon2id đúng | Duration được ghi với profile và matched outcome. |
| VM-02 | Verify Argon2id sai | Duration được ghi với mismatch outcome. |
| VM-03 | Verify bcrypt legacy | Duration gắn đúng profile legacy. |
| VM-04 | Verify scrypt | Duration được ghi; resource metrics theo dõi riêng. |
| VM-05 | Verify PBKDF2 | Duration phản ánh iteration profile. |
| VM-06 | Malformed credential record | Không ghi duration giả nếu KDF chưa bắt đầu; parser error được ghi riêng. |
| VM-07 | Backend exception sau khi bắt đầu | Duration vẫn được quan sát; lỗi được phân loại. |
| VM-08 | KDF capacity rejection | Không có KDF duration observation; admission metric tăng. |
| VM-09 | Queue wait có kiểm soát | Queue duration khác verify duration. |
| VM-10 | Rehash sau verify | Verify, rehash và update có metric riêng. |
| VM-11 | Multi-replica histogram | Percentile tổng hợp từ bucket counts. |
| VM-12 | Low traffic | Dashboard hiển thị count/no-data để tránh kết luận sai. |
| VM-13 | Profile rollout | Có thể so sánh trước/sau theo profile và build. |
| VM-14 | CPU throttling | Correlate với verify duration và queue wait. |
| VM-15 | Memory pressure/OOM | Có resource alert và runbook phù hợp. |
| VM-16 | Mismatch burst | Duration, outcome và rate-limit metrics phản ánh tải. |
| VM-17 | Account not found | Login metric được ghi; không tạo KDF observation nếu không chạy KDF. |
| VM-18 | Dummy verification | Chỉ ghi KDF duration khi dummy KDF thực sự chạy. |
| VM-19 | Label cardinality | Không có username, email, token hoặc raw record trong labels. |
| VM-20 | Exporter outage | Authentication vẫn tuân theo verifier result và security policy. |
| VM-21 | Monotonic clock | Duration không bị ảnh hưởng bởi wall-clock adjustment. |
| VM-22 | Metrics endpoint access | Chỉ monitoring identity/network được phép truy cập. |
| VM-23 | p95/p99 alert | Alert chỉ kích hoạt theo ngưỡng và cửa sổ đã phê duyệt. |
| VM-24 | Secret scan | Không tìm thấy password, PHC/MCF, salt/digest pair, pepper hoặc token. |

## 20. Checklist triển khai production

- [ ] Định nghĩa rõ boundary của password verify duration.
- [ ] Dùng monotonic clock để đo elapsed time.
- [ ] Đo queue wait, credential lookup, verify, rehash, MFA và end-to-end riêng.
- [ ] Ghi duration cho matched, mismatch và exception sau khi verifier đã bắt đầu.
- [ ] Không tạo KDF observation giả cho account not found hoặc capacity reject.
- [ ] Gắn metric với scheme/profile/outcome từ allowlist có cardinality thấp.
- [ ] Không đưa username, email, account ID, IP, token, password, PHC string hoặc salt vào labels.
- [ ] Dùng histogram và bucket dựa trên benchmark/SLO thực tế.
- [ ] Aggregate histogram buckets trước khi tính percentile fleet-wide.
- [ ] Đọc p50/p95/p99 cùng count, throughput, queue wait và error rate.
- [ ] Đo rehash duration và credential update riêng.
- [ ] Benchmark trên CPU/RAM quota, runtime và library build gần production.
- [ ] So sánh profile legacy/current trước và sau rollout.
- [ ] Theo dõi CPU throttling, RSS, memory pressure, in-flight jobs và OOM.
- [ ] Có dashboard theo region/instance class/build mà không lộ định danh cá nhân.
- [ ] Alert theo SLO và baseline, không dùng một ngưỡng chung cho mọi KDF.
- [ ] Kiểm tra low traffic/no-data để tránh percentile gây hiểu nhầm.
- [ ] Metrics exporter lỗi không được làm thay đổi authentication result.
- [ ] Metrics endpoint được bảo vệ bằng network/identity controls.
- [ ] Có test cho success, mismatch, malformed record, exception, capacity reject và rehash.
- [ ] Có runbook phân biệt KDF slowdown, queue saturation và downstream latency.
- [ ] Không giảm work factor hoặc đổi record parameters chỉ để làm dashboard xanh.

## 21. Ghi nhớ

**Đo thời gian verify phải đo riêng phép KDF, dùng đồng hồ monotonic và tổng hợp bằng histogram theo scheme/profile/outcome có cardinality thấp.** Queue wait, database lookup, rehash, MFA và tổng login duration là những khoảng khác nhau; nếu trộn chúng, nhóm vận hành sẽ khó tìm nguyên nhân khi latency tăng.

Theo dõi p50/p95/p99 cùng throughput, count, resource pressure và error rate. Benchmark profile trên môi trường gần production, nhưng dùng telemetry để hiểu tải thực tế. Không ghi password, salt, PHC/MCF record, pepper hoặc token vào metric/log/trace; không tạo label theo account. Khi verify chậm, kiểm tra profile, queue, CPU/RAM và downstream trước khi cân nhắc thay đổi cost. **Mục tiêu là phát hiện và giải thích độ trễ mà vẫn giữ nguyên tính an toàn của password verifier.**

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn KDF, salt, pepper và work factor.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id và các tham số KDF.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt parameters.
- Prometheus, [Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — histogram, bucket và percentile.
- Prometheus, [Metric types](https://prometheus.io/docs/concepts/metric_types/) — counter, gauge, histogram và summary.
- OpenTelemetry, [Metrics API](https://opentelemetry.io/docs/specs/otel/metrics/api/) — histogram instrument, attributes và unit.
- Python, [time — Time access and conversions](https://docs.python.org/3/library/time.html) — monotonic/performance counter clocks.
- Python, [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — API tạo và xác minh Argon2id.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — bảo vệ password verifier và xác thực.
