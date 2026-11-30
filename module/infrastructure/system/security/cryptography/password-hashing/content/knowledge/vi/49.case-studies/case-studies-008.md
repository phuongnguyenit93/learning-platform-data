# Case study: DoS qua verify — khi password KDF trở thành điểm nghẽn của login

## 1. Bối cảnh

Một dịch vụ xác thực lưu password verifier bằng password KDF. Mỗi lần login, auth service đọc verifier từ database, lấy pepper từ KMS nếu profile yêu cầu, rồi chạy KDF để so sánh password người dùng nhập với verifier đã lưu.

KDF cố ý tiêu tốn CPU, RAM hoặc cả hai để làm chậm việc dò đoán ngoại tuyến khi database bị đánh cắp. Nhưng cùng chi phí đó cũng được trả trong login trực tuyến. Nếu endpoint cho phép request chưa xác thực kích hoạt quá nhiều phép verify đồng thời, attacker có thể làm worker cạn CPU/RAM, kéo dài queue và khiến người dùng hợp lệ không đăng nhập được.

Đây là **DoS qua verify**: lạm dụng đường xác minh password để làm cạn tài nguyên hoặc làm suy giảm khả năng phục vụ. Sự cố có thể xảy ra dù attacker không đoán đúng một password nào và không lấy được credential.

Bài **“DoS qua verify”** thuộc chương **Case study** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào cách lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**, đồng thời phân biệt password hashing với mã hóa thông thường. Case study này cho thấy cách giữ mức bảo vệ password KDF trong khi kiểm soát chi phí login trực tuyến.

> **Điểm cốt lõi:** Không thể giải quyết DoS bằng cách tùy tiện hạ KDF cost. Cần kiểm soát số lần verify được nhận, giới hạn concurrency và queue, validate verifier trước khi cấp phát tài nguyên, đồng thời bảo vệ các dependency.

### Mục tiêu học tập

Sau case study, bạn có thể:

1. Mô tả đường đi của một login request và xác định nơi KDF tiêu tốn tài nguyên.
2. Phân biệt brute force, credential stuffing, KDF resource exhaustion và dependency outage.
3. Tính giới hạn concurrency từ memory/CPU budget thực đo.
4. Thiết kế admission control và rate limit trước KDF.
5. Giới hạn verifier parameters, password input và queue để ngăn resource amplification.
6. Đánh giá trade-off của dummy verification khi account không tồn tại.
7. Xây dựng dashboard, alert và runbook cho KDF saturation.
8. Triển khai containment mà không làm suy yếu password storage hoặc khóa nhầm người dùng.
9. Kiểm thử khả năng chịu tải và phục hồi trong môi trường được phép.
10. Rút ra control và bằng chứng cần duy trì sau incident.

## 2. Kiến trúc hệ thống trong tình huống

Giả sử hệ thống có các thành phần:

- **Edge gateway:** TLS termination, request size limit, coarse rate limit và bot challenge;
- **Auth API:** kiểm tra input, policy, principal và outcome;
- **Rate-limit service:** áp dụng quota theo source/account/tenant;
- **Credential database:** lưu verifier và metadata;
- **Pepper provider:** KMS hoặc secret manager nếu password profile dùng pepper;
- **KDF worker pool:** thực hiện Argon2id/bcrypt/scrypt/PBKDF2;
- **Session service:** cấp session sau khi xác minh và policy/MFA hoàn tất;
- **Observability/SIEM:** thu thập metrics và security events.

```mermaid
flowchart TD
    A["Client request"] --> B["Edge gateway"]
    B --> C["Input validation"]
    C --> D["Admission and rate limits"]
    D -->|Reject / challenge| X["Throttled response"]
    D -->|Admit| E["Credential lookup"]
    E --> F["Verifier parser and bounds"]
    F --> G["Bounded KDF queue"]
    G --> H["KDF worker"]
    H <--> I["Pepper KMS when required"]
    H --> J{"MATCH?"}
    J -->|Yes| K["Account policy / MFA"]
    J -->|No| L["Generic auth rejection"]
    K --> M["Session issuance"]
    E -. "Outcome metadata" .-> N["Metrics / security events"]
    H -. "Latency / resource signals" .-> N
    D -. "Throttle decisions" .-> N
```

Sơ đồ mô tả trust boundary. Trong triển khai thật, rate limit có thể nằm ở gateway, auth service hoặc cả hai. Điều quan trọng là request phải qua admission policy trước khi được phép chiếm slot KDF.

## 3. Luồng login và chi phí của từng bước

Một request login không chỉ tiêu tốn thời gian ở KDF. Cần tách từng bước để biết đâu là nguồn gây nghẽn:

| Bước | Công việc | Tài nguyên chính | Có thể bị lạm dụng? |
| --- | --- | --- | --- |
| Edge | TLS, parse HTTP, bot filtering | CPU, connection, bandwidth | Có |
| Input validation | Kiểm tra type/length/encoding | CPU, memory nhỏ | Có nếu không giới hạn input |
| Admission | Rate limit, challenge, quota | CPU, cache/distributed store | Có nếu backend admission bị quá tải |
| Principal lookup | Đọc account/verifier | DB connections, I/O | Có |
| Verifier parse | Parse algorithm và cost | CPU/memory nhỏ nếu bounded | Có nếu không giới hạn format/length |
| Pepper lookup | Lấy key/secret version | KMS quota/latency | Có |
| KDF verify | Tính password KDF | CPU, RAM, worker slot | Có, đây là trọng tâm |
| Policy/MFA | Account state, MFA challenge | DB/API/CPU | Có |
| Session issue | Tạo và lưu session | DB/cache/crypto | Có |

Nếu dashboard chỉ đo toàn bộ endpoint latency, đội vận hành có thể nhầm DB/KMS/session outage với KDF saturation. Instrument từng span và theo dõi queue wait riêng với KDF execution time.

## 4. Threat model

Attacker không cần tài khoản hợp lệ. Họ chỉ cần gửi đủ login requests để hệ thống thực hiện công việc tốn tài nguyên trước khi từ chối.

### 4.1. Tài sản cần bảo vệ

- Availability của login và các endpoint phụ thuộc auth;
- CPU/RAM của auth service và KDF worker;
- Database connection pool;
- KMS quota/latency khi dùng pepper;
- Session service và shared cache;
- Tài khoản người dùng, đặc biệt admin/service accounts;
- Khả năng xác minh password theo security profile đã duyệt.

### 4.2. Khả năng của attacker

Attacker có thể:

- Gửi request login ẩn danh từ một hoặc nhiều nguồn;
- Thay đổi identifier, user-agent hoặc network source;
- Thử nhiều account hoặc lặp lại một account;
- Phát tán request qua proxy/botnet;
- Gửi input quá dài hoặc không đúng định dạng nếu server không giới hạn;
- Tận dụng account không tồn tại nếu dummy verification luôn chạy KDF;
- Tận dụng verifier parameters bất thường nếu parser tin dữ liệu lưu trữ;
- Tạo burst ngắn để vượt capacity dù average rate thấp.

### 4.3. Ngoài phạm vi giả định

Case study không giả định attacker đã có quyền đọc database, pepper hoặc nội bộ KMS. Nếu có các dấu hiệu đó, cần mở rộng sang incident về credential exposure/key compromise. DoS qua verify có thể xảy ra độc lập với offline guessing.

## 5. Bốn kiểu hoạt động cần phân biệt

| Kiểu hoạt động | Mục tiêu | Dấu hiệu chính | Hướng xử lý |
| --- | --- | --- | --- |
| Brute force | Đoán nhiều password cho một account | Nhiều mismatch trên một principal | Principal/source rate limit, risk controls |
| Password spraying | Thử ít password trên nhiều account | Một source thử nhiều principal | Detect principal diversity và source behavior |
| Credential stuffing | Dùng credential bị lộ từ nơi khác | Nhiều account, source phân tán, có thể có success | Risk scoring, MFA, session review |
| KDF resource exhaustion | Làm cạn tài nguyên verify | KDF in-flight/queue/CPU/RAM tăng, login success giảm | Admission control, concurrency cap, backpressure |

Một chiến dịch có thể kết hợp các kiểu trên. Không kết luận DoS chỉ vì mismatch tăng; cần đối chiếu KDF duration, queue, memory, CPU, request rate và dependency health.

## 6. Timeline của sự cố giả định

Các mốc dưới đây là tình huống mô phỏng, không phải dữ liệu đo từ production.

| Thời điểm | Quan sát | Diễn biến |
| --- | --- | --- |
| T-30 phút | Login bình thường | p95 verify và queue nằm trong baseline |
| T+00 | Login requests tăng đột ngột | Edge nhận burst từ nhiều network |
| T+02 | KDF in-flight đạt giới hạn worker | Queue bắt đầu tăng |
| T+04 | p95/p99 login latency tăng | Request hợp lệ phải chờ slot |
| T+06 | Container memory/CPU pressure | Một số worker bị OOM/restart hoặc throttling |
| T+08 | Login success giảm | Người dùng hợp lệ timeout hoặc nhận throttled response |
| T+10 | On-call nhận alert | Xác nhận auth/KDF saturation |
| T+15 | Admission policy siết lại | Traffic rủi ro bị challenge/throttle trước KDF |
| T+25 | Queue và latency giảm | KDF pool phục hồi |
| T+40 | Điều tra nguyên nhân | Quota theo IP đơn lẻ không chặn được traffic phân tán |
| T+1 ngày | Hardening được triển khai | Bổ sung multidimensional rate limit, parser bounds và load tests |

## 7. Dấu hiệu đầu tiên trên dashboard

Dashboard ban đầu hiển thị:

- Login requests tăng nhanh;
- auth_kdf_in_flight chạm concurrency limit;
- auth_kdf_queue_depth tăng liên tục;
- p95/p99 verify duration hoặc end-to-end login latency tăng;
- CPU throttling và RSS tăng;
- Throttled requests tăng sau khi policy được bật;
- Login success của synthetic user giảm;
- KMS/DB có thể bình thường hoặc tăng latency thứ cấp do contention.

### 7.1. Ma trận chẩn đoán

| Tín hiệu | KDF DoS có khả năng? | Cần kiểm tra |
| --- | --- | --- |
| Request rate tăng, KDF queue tăng | Cao | Source/principal pattern và admission decisions |
| KDF latency bình thường nhưng queue wait tăng | Có | Concurrency cap và worker capacity |
| KDF latency tăng dù in-flight thấp | Có thể là regression | Profile, library, CPU quota, noisy neighbor |
| KMS latency tăng trước KDF queue | Có thể là dependency bottleneck | KMS quota, network, key policy |
| DB latency tăng trước KDF | Có thể là lookup bottleneck | Pool, query, index, database health |
| CPU cao, RAM ổn định | CPU-bound verify/traffic | Algorithm mix, throughput, throttling |
| RAM cao, CPU không tương ứng | Memory-hard KDF hoặc leak | Peak allocation, worker concurrency, RSS |
| Mismatch tăng nhưng queue ổn định | Không đủ bằng chứng DoS | Attack pattern hoặc hành vi người dùng |
| Login success giảm sau deploy, request không tăng | Regression có thể xảy ra | Verifier compatibility, input semantics, KDF profile |

## 8. Vì sao KDF có thể khuếch đại chi phí request?

Một HTTP request nhỏ có thể kích hoạt một phép tính tốn CPU hoặc RAM lớn hơn nhiều so với việc nhận và parse request. Đây là resource amplification.

Ví dụ:

- Một request login kích hoạt một lần Argon2id verify;
- Mỗi verify giữ một vùng nhớ trong thời gian thực thi;
- Nhiều verify đồng thời nhân tổng RAM cần thiết;
- Khi worker pool đầy, request chờ trong queue;
- Queue không giới hạn làm tăng memory và latency ở tầng HTTP;
- Retry từ client có thể tạo thêm request trong lúc request cũ vẫn đang chạy.

KDF được thiết kế tốn tài nguyên là đúng. Lỗi nằm ở việc không giới hạn số lần thực thi đồng thời và lượng công việc được nhận từ nguồn chưa xác thực.

## 9. Tác động theo từng KDF

Không có một profile duy nhất áp dụng cho mọi thuật toán. Cần biết tài nguyên nào là giới hạn chính.

| KDF | Chi phí nổi bật | Tín hiệu capacity |
| --- | --- | --- |
| Argon2id | RAM và CPU theo memory/time/parallelism | Peak RSS, memory allocation, concurrency, verify latency |
| scrypt | Memory và CPU theo N/r/p | Memory per verify, maxmem, worker count |
| bcrypt | CPU theo cost | CPU utilization, verify throughput, tail latency |
| PBKDF2 | CPU theo PRF/iteration count | CPU time, throughput, p95/p99 |

### 9.1. Argon2id

Argon2id thường có memory cost đáng kể. Nếu mỗi worker thực thi một verify có thể cần vùng nhớ lớn, tăng concurrency quá cao sẽ làm tổng memory vượt budget. Không chỉ nhìn memory cost được lưu trong verifier; hãy đo peak RSS của process/container với đúng thư viện và runtime.

### 9.2. scrypt

scrypt có memory requirement phụ thuộc N, r và p. Ước lượng lý thuyết giúp sàng lọc cấu hình nhưng không thay phép đo thực tế. Giới hạn maxmem và kiểm tra combination trước khi gọi KDF.

### 9.3. bcrypt

bcrypt chủ yếu tạo áp lực CPU theo cost. Khi request tăng, worker có thể bị chiếm CPU lâu hơn, làm queue tăng dù memory không phải bottleneck chính.

### 9.4. PBKDF2

PBKDF2 tiêu tốn CPU theo PRF và iterations. Khi concurrency tăng, CPU saturation và tail latency có thể xuất hiện. Cần tách KDF worker khỏi event loop/request thread để tránh ảnh hưởng các endpoint khác.

## 10. Tính capacity cho KDF worker

Không chọn concurrency theo số core đơn thuần. Phải xét memory budget, CPU throughput, SLO và tài nguyên dùng chung.

### 10.1. Memory budget

Mô hình ước lượng:

```text
usable_kdf_memory
  = container_memory_limit
  - measured_app_baseline
  - database_client_and_cache
  - safety_headroom

max_concurrency_memory
  = floor(usable_kdf_memory / measured_peak_memory_per_verify)
```

Đây là giới hạn sơ bộ. measured_peak_memory_per_verify cần đo với đúng KDF library, version, container limit và concurrency. Memory allocator, thread stacks, TLS, runtime và các request khác tạo overhead.

### 10.2. Ví dụ số liệu giả định

Giả sử một container có 2 GiB memory limit. Sau khi trừ baseline ứng dụng, cache và headroom, đội vận hành dành 768 MiB cho KDF worker. Đo trong staging cho thấy một verify Argon2id dùng peak 64 MiB trong profile đã được duyệt.

\[
\text{memory concurrency cap} =
\left\lfloor\frac{768}{64}\right\rfloor = 12
\]

Con số 12 chỉ là kết quả của giả định minh họa. Production phải dùng số đo, overhead và safety margin thực tế. Không coi phép chia này là cấu hình khuyến nghị.

### 10.3. CPU budget

Với KDF CPU-bound, cần đo:

- CPU time mỗi verify;
- Throughput tại concurrency khác nhau;
- CPU quota/throttling;
- p95/p99 khi có traffic nền;
- Tác động tới API khác cùng container/node;
- Thời gian phục hồi sau burst.

Không đặt concurrency cao hơn mức hệ thống có thể duy trì chỉ vì có queue. Queue chỉ hấp thụ burst ngắn; queue kéo dài sẽ chuyển overload thành latency và memory pressure.

### 10.4. Admission limit thực tế

Concurrency cap cuối cùng là giới hạn nhỏ nhất trong các giới hạn:

- Memory budget;
- CPU/SLO budget;
- KMS quota nếu pepper lookup nằm trong đường verify;
- Database connection budget;
- Worker pool capacity;
- Tenant/service fairness;
- Global service availability target.

## 11. Nguyên nhân gốc trong case study

Sau điều tra, đội vận hành phát hiện bốn lỗ hổng kết hợp:

1. Rate limit chỉ theo IP, trong khi traffic đến từ nhiều network.
2. Auth API đưa mọi request hợp lệ về mặt cú pháp vào KDF pool ngay sau lookup, không có global admission limit đủ chặt.
3. Queue không có giới hạn cứng và client retry khi timeout, làm số request chờ tiếp tục tăng.
4. Một số verifier parameters chỉ được validate một phần, khiến parser chưa có bounds thống nhất giữa các KDF.

Không có bằng chứng cho thấy password database hoặc pepper bị đánh cắp. Incident được phân loại là availability attack qua authentication endpoint, chưa phải credential compromise.

## 12. Root cause và contributing factors

| Nhóm | Nguyên nhân | Tác động |
| --- | --- | --- |
| Admission | Chỉ rate limit theo IP | Bỏ sót distributed sources |
| Concurrency | Không có global KDF semaphore | Nhiều request cùng chiếm tài nguyên |
| Queue | Queue unbounded | Backlog và memory tăng |
| Retry | Client retry không có jitter/idempotency policy | Khuếch đại request |
| Parser | Parameter bounds không thống nhất | Có nguy cơ allocation/CPU bất thường |
| Input | Giới hạn password bytes chưa rõ | Input lớn gây thêm chi phí |
| Observability | Chỉ nhìn endpoint latency | Chẩn đoán chậm |
| Testing | Load test không mô phỏng traffic phân tán | Không phát hiện lỗ hổng capacity |
| Operations | Không có stop condition cho KDF saturation | Rollout/response chậm |

## 13. Containment trong 15 phút đầu

Mục tiêu containment là giảm công việc không cần thiết trước KDF, giữ slot cho traffic hợp lệ và bảo vệ shared dependencies.

### 13.1. Xác nhận sự cố

- Kiểm tra auth request rate và KDF in-flight/queue;
- So sánh verify duration với queue wait;
- Kiểm tra CPU/RAM/OOM và throttling;
- Kiểm tra DB/KMS latency;
- Xác nhận synthetic login và login success;
- Kiểm tra deploy/config change gần thời điểm bắt đầu.

### 13.2. Giảm traffic trước KDF

- Bật coarse edge rate limit theo source network;
- Bật multidimensional rate limit theo principal pseudonym, tenant và source bucket;
- Challenge traffic có risk score cao;
- Chặn request malformed/oversized trước auth service;
- Dùng global admission cap cho KDF;
- Trả throttled response rõ ràng và Retry-After khi phù hợp;
- Tắt hoặc giảm client retry storm qua cấu hình retry policy nếu kiểm soát được.

### 13.3. Giữ worker pool ổn định

- Giới hạn KDF concurrency theo memory/CPU budget;
- Giới hạn queue depth;
- Từ chối sớm khi queue đầy thay vì nhận thêm công việc;
- Đặt deadline cho queue wait và KDF execution;
- Tách KDF pool khỏi request event loop;
- Bảo vệ worker health và tránh OOM cascade.

### 13.4. Bảo vệ dependency

- Kiểm tra DB pool và KMS quota;
- Không tạo retry storm tới KMS;
- Dùng timeout/backoff có jitter cho dependency calls;
- Không fallback bỏ pepper;
- Không tăng connection pool vô hạn để che queue.

### 13.5. Những hành động không nên làm

- Không giảm Argon2id memory/time, bcrypt cost, scrypt N/r/p hoặc PBKDF2 iterations tùy tiện;
- Không vô hiệu hóa password KDF;
- Không trả MATCH khi KMS hoặc verifier parser lỗi;
- Không khóa vĩnh viễn account chỉ vì có nhiều lần login thất bại;
- Không tắt MFA hoặc các kiểm soát xác thực khác để giảm tải;
- Không log password/verifier để debug.

## 14. Rate limiting nhiều chiều

Một giới hạn duy nhất theo IP không đủ trong môi trường NAT, proxy hoặc botnet. Nên kết hợp nhiều bucket với mục đích khác nhau.

| Dimension | Mục tiêu | Rủi ro nếu dùng đơn độc |
| --- | --- | --- |
| Source IP/network | Chặn nguồn gửi quá nhiều request | NAT/proxy làm ảnh hưởng người dùng chung IP |
| Principal pseudonym | Hạn chế tập trung vào một account | Có thể bị lợi dụng để khóa account nạn nhân |
| Tenant/organization | Bảo vệ fairness giữa tenant | Tenant lớn có traffic cao tự nhiên |
| Device/client signal | Nhận diện automation hoặc thay đổi bất thường | Fingerprint có thể giả mạo và ảnh hưởng privacy |
| ASN/network reputation | Phát hiện nguồn rủi ro theo nhóm | Shared hosting/VPN tạo false positive |
| Global service budget | Bảo vệ tổng capacity KDF | Có thể làm giảm traffic hợp lệ nếu không ưu tiên |

### 14.1. Account-based throttle không được biến thành account lockout DoS

Không khóa account vô thời hạn chỉ vì nhiều lần sai. Attacker có thể gửi password sai để khóa tài khoản người khác. Dùng progressive delay, challenge, step-up hoặc temporary throttle có thời hạn và cơ chế recovery an toàn.

### 14.2. Token bucket

Một rate limiter có thể dùng token bucket:

```text
tokens = min(capacity, tokens + elapsed * refill_rate)

if tokens >= request_cost:
    tokens = tokens - request_cost
    admit()
else:
    throttle_or_challenge()
```

Đây là mô hình khái niệm. Hệ thống phân tán cần xử lý atomic update, clock skew, cache outage và consistency. Không dùng client-provided key làm bucket key mà không canonicalize/validate.

### 14.3. Rate limit backend bị lỗi

Nếu Redis hoặc rate-limit store unavailable, policy fallback phải được thiết kế trước:

- Fail closed cho traffic có risk cao hoặc global capacity đang cạn;
- Dùng local emergency limit có bounds nếu kiến trúc cho phép;
- Không để mỗi instance mở unlimited traffic;
- Theo dõi fail-open/fail-closed decision;
- Có runbook phục hồi store.

## 15. Admission control và KDF semaphore

Rate limit quyết định request nào được phép tiếp tục theo hành vi. Admission control quyết định hệ thống còn capacity để chạy KDF hay không.

### 15.1. Hai lớp cần kết hợp

- **Policy admission:** source/account/tenant/risk quota;
- **Capacity admission:** còn slot KDF và queue budget hay không.

Request vượt policy bị throttle/challenge. Request có hành vi bình thường nhưng hệ thống hết slot có thể nhận 503/429 phù hợp, không nên chờ vô hạn.

### 15.2. Bounded semaphore

Ví dụ pseudocode:

```python
class KdfAdmission:
    def __init__(self, max_in_flight, max_queue):
        self.max_in_flight = max_in_flight
        self.max_queue = max_queue
        self.in_flight = 0
        self.queued = 0

    def try_admit(self):
        if self.in_flight < self.max_in_flight:
            self.in_flight += 1
            return "RUN"
        if self.queued < self.max_queue:
            self.queued += 1
            return "QUEUE"
        return "REJECT"
```

Pseudocode minh họa ý tưởng. Production phải dùng semaphore/thread-safe primitive hoặc queue có giới hạn; tăng/giảm slot trong finally, xử lý cancellation và đảm bảo không leak permit khi worker lỗi.

### 15.3. Queue timeout

Một request đã chờ lâu hơn ngân sách không nên được chạy KDF khi client đã timeout hoặc request đã hết giá trị. Hủy công việc an toàn nếu thư viện/runtime hỗ trợ; nếu không, giới hạn queue và worker để công việc bị bỏ vẫn không làm hệ thống cạn tài nguyên.

## 16. Verifier parser và parameter bounds

Verifier string có thể mang algorithm và cost. Không được xem nó là dữ liệu đáng tin chỉ vì lấy từ database.

### 16.1. Kiểm tra trước khi chạy KDF

1. Giới hạn chiều dài verifier;
2. Parse theo format/thư viện được hỗ trợ;
3. Allowlist algorithm, variant và version;
4. Kiểm tra cost và parameter combination;
5. Kiểm tra salt/output length;
6. Kiểm tra pepper/key version nằm trong allowlist;
7. Chỉ sau đó mới cấp phát RAM/CPU và chạy verify.

### 16.2. Hành vi khi verifier không hợp lệ

Các trường hợp cần outcome riêng:

- invalid_verifier;
- unsupported_algorithm;
- parameter_out_of_bounds;
- pepper_unavailable;
- kdf_runtime_error;
- invalid_credentials.

Không gộp parser/dependency error vào password mismatch. Public response có thể giữ thông báo trung tính để tránh account enumeration, nhưng telemetry nội bộ cần đủ phân loại.

### 16.3. Không tự hạ cost khi gặp verifier quá nặng

Nếu verifier có parameters vượt giới hạn, reject/fail closed và điều tra record. Không sửa cost tại chỗ để thử xác minh; điều đó có thể khiến semantics của verifier thay đổi và tạo downgrade.

## 17. Giới hạn password input

Password input cũng có thể gây resource exhaustion trước khi KDF bắt đầu:

- HTTP body quá lớn;
- Chuỗi Unicode có encoding bất thường;
- Input normalization tạo bản sao lớn;
- Logging/debug middleware sao chép body;
- Client gửi nhiều request song song với input dài.

Controls:

- Giới hạn request body ở edge;
- Giới hạn password length theo **byte/Unicode semantics** được tài liệu hóa;
- Validate type và encoding trước KDF;
- Không truncate password âm thầm;
- Không normalize khác nhau giữa enrollment và login;
- Không log password hoặc request body;
- Tránh copy string/byte buffer không cần thiết.

Giới hạn input phải tương thích với policy/password manager và semantics của KDF. Với bcrypt, phải hiểu rõ giới hạn 72 byte và hành vi thư viện. Không thay đổi cách xử lý password dài trong một incident response nóng nếu chưa có migration plan.

## 18. Dummy verification và account enumeration

Một số hệ thống chạy dummy KDF khi principal không tồn tại để giảm khác biệt timing giữa “account không tồn tại” và “password sai”.

Dummy verification có lợi cho anti-enumeration nhưng cũng tiêu tốn KDF. Nếu mọi identifier tùy ý đều kích hoạt dummy KDF, attacker có thể tận dụng đường này để tạo tải lớn.

### 18.1. Cách triển khai có kiểm soát

- Giữ public response thống nhất;
- Áp dụng edge/admission/rate limit trước dummy KDF;
- Dùng dummy verifier có profile hợp lệ và cost đã được duyệt;
- Giới hạn concurrency/queue giống verify thật;
- Không tạo account hoặc lưu verifier dựa trên dummy path;
- Đo dummy verify riêng bằng operation label hữu hạn;
- Kiểm thử timing/behavior và abuse resistance.

### 18.2. Không bỏ dummy path một cách tùy tiện

Tắt dummy verification có thể tạo timing/account enumeration signal. Quyết định thay đổi phải đánh giá threat model và có test. Có thể cần challenge/rate-limit theo identifier bucket và nguồn trước khi chạy dummy KDF.

## 19. Client retry và request amplification

Khi login timeout, client có thể retry. Nếu mỗi lần retry tạo KDF mới, một user action có thể biến thành nhiều công việc.

Controls:

- Retry chỉ cho lỗi transient được xác định;
- Exponential backoff và jitter;
- Giới hạn retry count;
- Không retry tự động khi nhận 429/Retry-After;
- Request deadline end-to-end;
- Client cancellation được truyền xuống queue nếu có thể;
- Idempotency/correlation để phân tích duplicate;
- Không cache kết quả password verify theo plaintext hoặc verifier.

Không dựa vào idempotency key do client cung cấp để bỏ qua xác minh nếu không có thiết kế an toàn. Một request mới có thể chứa password candidate khác.

## 20. KMS/pepper và dependency protection

Nếu password profile dùng pepper, mỗi verify có thể cần lấy key hoặc thực hiện operation với KMS. Khi KMS bị throttle hoặc chậm, login có thể thất bại dù KDF worker còn capacity.

### 20.1. Controls

- Cache key material theo policy của KMS/HSM và key-management standard, không log key;
- Dùng workload identity/least privilege;
- Giới hạn KMS concurrency và timeout;
- Retry có backoff/jitter, không retry vô hạn;
- Circuit breaker có recovery policy;
- Không fallback bỏ pepper;
- Tách metric KMS latency/error khỏi KDF duration;
- Kiểm thử key rotation và outage.

### 20.2. Dependency failure khác password mismatch

Nếu không lấy được pepper, server không thể xác minh đúng theo profile. Outcome phải là dependency error, không phải invalid_credentials. Public response có thể trung tính nhưng alert nội bộ phải chỉ ra KMS outage.

## 21. Observability: metric cần có

Một dashboard DoS qua verify cần đo request, admission, KDF và dependency riêng.

| Metric | Loại | Câu hỏi |
| --- | --- | --- |
| auth_login_requests_total | Counter | Có bao nhiêu request tới endpoint? |
| auth_login_outcomes_total | Counter | Bao nhiêu success/mismatch/throttled/system error? |
| auth_rate_limit_decisions_total | Counter | Policy có đang chặn/challenge không? |
| auth_kdf_in_flight | Gauge | Có bao nhiêu KDF đang chạy? |
| auth_kdf_queue_depth | Gauge | Backlog hiện tại là bao nhiêu? |
| auth_kdf_queue_wait_seconds | Histogram | Request phải chờ slot bao lâu? |
| auth_password_verify_duration_seconds | Histogram | KDF thực thi mất bao lâu? |
| auth_kdf_rejected_total | Counter | Bao nhiêu request bị từ chối do capacity? |
| auth_kdf_memory_bytes | Gauge | KDF worker dùng bao nhiêu RAM? |
| auth_kdf_worker_restarts_total | Counter | Có OOM/restart không? |
| auth_pepper_provider_errors_total | Counter | KMS có lỗi không? |
| auth_synthetic_login_success | Gauge | Synthetic login còn hoạt động không? |

### 21.1. Label cardinality

Chỉ dùng label có tập giá trị hữu hạn: service, environment, region, algorithm family, operation, outcome, client class. Không đưa username, email, account ID, raw IP, request ID hoặc verifier vào metric label.

Principal/source correlation chi tiết thuộc security event store/SIEM có access control và retention. Dùng pseudonymous reference khi cần phân tích account pattern.

### 21.2. PromQL minh họa

KDF concurrency:

```promql
max by (service, region) (auth_kdf_in_flight)
```

Queue depth:

```promql
max by (service, region) (auth_kdf_queue_depth)
```

Verify p95:

```promql
histogram_quantile(
  0.95,
  sum by (le, service, algorithm_family) (
    rate(auth_password_verify_duration_seconds_bucket[5m])
  )
)
```

Tỷ lệ request bị từ chối do capacity:

```promql
sum by (service, region) (
  rate(auth_kdf_rejected_total[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(auth_login_requests_total[5m])
  ),
  1e-9
)
```

Metric names và labels là ví dụ. Chọn denominator theo đúng semantics và loại trừ traffic không đi qua KDF khi tính verify-specific ratios.

## 22. Alert và SLO

Alert phải kết hợp nhiều tín hiệu; chỉ alert CPU cao có thể gây false positive.

| Alert | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| KDF saturation | In-flight gần cap và queue tăng liên tục | Kiểm tra traffic/admission, giảm load trước KDF |
| Queue overload | Queue chạm hard limit hoặc wait vượt budget | Reject sớm, kiểm tra retry |
| Memory pressure | RSS gần limit, OOM/restart tăng | Giữ concurrency cap, scale/contain |
| Verify latency regression | p95/p99 vượt SLO | Tách queue wait/KDF time, kiểm tra profile/deploy |
| KMS degradation | Pepper errors/latency tăng | Dependency incident, không fallback |
| Login availability drop | Synthetic login fail hoặc success giảm bất thường | Kiểm tra end-to-end |
| Parser bounds violation | Out-of-bounds verifier tăng | Fail closed, kiểm tra data integrity |
| Rate-limit backend outage | Policy store lỗi | Bật emergency policy có bounds |

Các ngưỡng cụ thể phải được xác định từ SLO, baseline và capacity test của hệ thống. Không dùng các điều kiện minh họa như production threshold.

## 23. Response playbook

### 23.1. Triage

1. Xác nhận alert, service, region và thời điểm bắt đầu;
2. Xem request rate, KDF in-flight, queue và queue wait;
3. So sánh verify duration với queue wait;
4. Kiểm tra CPU/RAM/OOM và worker restarts;
5. Kiểm tra KMS, database và rate-limit backend;
6. Xem deploy/config/KDF profile changes;
7. Xác định traffic pattern qua security event store;
8. Xác nhận synthetic login và user impact.

### 23.2. Containment

1. Bật/tăng edge protection và challenge theo risk;
2. Áp multidimensional rate limit;
3. Giới hạn global KDF concurrency;
4. Giới hạn queue và từ chối sớm;
5. Dừng client retry storm nếu có thể;
6. Ưu tiên traffic theo tenant/service policy;
7. Cô lập instance drift hoặc parser bất thường;
8. Giữ security profile hiện hành.

### 23.3. Recovery

1. Chờ queue giảm về baseline;
2. Xác nhận worker memory/CPU ổn định;
3. Chạy synthetic login;
4. Xác nhận KMS/DB healthy;
5. Nới policy từng bước theo telemetry;
6. Theo dõi recurrence và false positives;
7. Ghi timeline, scope, decision và evidence.

### 23.4. Post-incident

- Root cause và contributing factors;
- Capacity assumptions sai ở đâu;
- Rate-limit dimensions còn thiếu;
- Parser/input bounds còn thiếu;
- Retry behavior của client;
- Alert có phát hiện sớm không;
- Test nào cần bổ sung;
- Owner/deadline cho remediation;
- Review security profile và SLO.

## 24. Những thay đổi dài hạn

### 24.1. Edge và API

- Request body limit;
- Header/connection timeout;
- Bot challenge;
- Rate limit nhiều chiều;
- Fairness theo tenant;
- Generic authentication response;
- Không expose verifier metadata cho client.

### 24.2. KDF execution

- Dedicated worker pool;
- Bounded semaphore;
- Bounded queue;
- Queue deadline;
- CPU/RAM budget;
- Per-algorithm capacity;
- Parser bounds;
- Input length/encoding contract;
- No cost downgrade.

### 24.3. Database và KMS

- Connection pool bound;
- Query timeout;
- KMS timeout/circuit breaker;
- Key access least privilege;
- Audit key usage;
- Dependency health alert.

### 24.4. Client behavior

- Retry budget;
- Exponential backoff with jitter;
- Honor Retry-After;
- Cancellation;
- Không retry password mismatch;
- Không gửi song song nhiều login attempts từ cùng action.

## 25. Kiểm thử trong môi trường được phép

Load/security test chỉ chạy trên staging hoặc môi trường được phê duyệt, với account tổng hợp, traffic giới hạn và stop condition rõ. Không thử gây quá tải trên production hoặc hệ thống bên ngoài phạm vi cho phép.

### 25.1. Test matrix

| Test ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| DOS-01 | Login bình thường ở baseline | SLO đạt |
| DOS-02 | Burst trong quota | Admission hoạt động, queue bounded |
| DOS-03 | Burst vượt quota | Throttle/challenge trước KDF |
| DOS-04 | Nhiều source thử một principal | Principal-level risk control hoạt động |
| DOS-05 | Một source thử nhiều principal | Spraying detection hoạt động |
| DOS-06 | Traffic phân tán | Global capacity cap vẫn bảo vệ service |
| DOS-07 | Account không tồn tại | Dummy path không vượt admission limit |
| DOS-08 | Verifier malformed | Reject trước KDF |
| DOS-09 | Cost vượt bounds | Không cấp phát tài nguyên lớn |
| DOS-10 | Password input quá dài | Reject trước KDF theo input policy |
| DOS-11 | Queue đầy | Reject sớm, không tăng unbounded memory |
| DOS-12 | Client retry storm mô phỏng | Retry budget/backoff hạn chế amplification |
| DOS-13 | KMS latency tăng | Timeout/circuit breaker; không bỏ pepper |
| DOS-14 | Rate-limit store unavailable | Emergency policy có bounds |
| DOS-15 | KDF worker restart | Queue/availability phục hồi có kiểm soát |
| DOS-16 | Rollout profile mới | Capacity/SLO gates có hiệu lực |
| DOS-17 | CPU quota thấp | Alert throttling và capacity hoạt động |
| DOS-18 | Memory limit chạm ngưỡng | Concurrency cap ngăn OOM cascade |
| DOS-19 | Cancel request khi đang queue | Permit/queue slot được giải phóng |
| DOS-20 | Repeated mismatch | Không tạo account lockout vô thời hạn |

### 25.2. Test harness có giới hạn

Harness staging nên:

- Dùng synthetic account/password;
- Có maximum request count và duration;
- Có concurrency cap được phê duyệt;
- Ghi stop condition;
- Theo dõi CPU/RAM/queue;
- Không xuất password/verifier;
- Dừng tự động khi vượt ngưỡng an toàn.

Ví dụ pseudocode:

```python
def run_bounded_staging_test(
    client,
    synthetic_accounts,
    max_requests,
    max_concurrency,
    stop_signal,
):
    submitted = 0
    while submitted < max_requests and not stop_signal.triggered():
        account = synthetic_accounts[submitted % len(synthetic_accounts)]
        client.submit_login(
            account=account,
            password="synthetic-test-password",
            concurrency_limit=max_concurrency,
        )
        submitted += 1
        observe_kdf_queue_and_memory()
        if stop_signal.triggered():
            client.stop_submissions()
            break
```

Đây là pseudocode kiểm thử có giới hạn, không phải công cụ tạo tải tùy ý. Test owner phải đặt max_requests, max_concurrency, thời lượng và stop thresholds trước khi chạy.

### 25.3. Acceptance criteria

- KDF in-flight không vượt concurrency cap;
- Queue không vượt hard limit;
- Overload request bị từ chối trước khi chiếm KDF slot;
- p95/p99 trong mục tiêu ở baseline đã định;
- Memory/CPU không gây OOM hoặc ảnh hưởng critical services;
- Synthetic login vẫn thành công trong tải được phép;
- KMS/DB outage không bị phân loại thành password mismatch;
- Không có verifier parameters ngoài bounds được chạy;
- Recovery sau burst nằm trong ngân sách;
- Logs/metrics không chứa credential.

## 26. Ví dụ so sánh hai thiết kế

| Thiết kế | Hành vi khi burst | Kết quả |
| --- | --- | --- |
| A: Không giới hạn concurrency, queue không giới hạn | Mọi request được nhận và chờ KDF | RAM/latency tăng, OOM cascade, login outage |
| B: Rate limit theo IP đơn lẻ | Chặn một số nguồn nhưng bỏ sót distributed traffic | Attacker thay nguồn vẫn gây tải |
| C: Global KDF semaphore, queue bounded, multidimensional rate limit | Chỉ lượng công việc trong budget được chạy/chờ | Availability ổn định hơn, excess traffic bị throttle |
| D: Hạ KDF cost khi queue tăng | Latency có thể giảm tức thời | Verifier mới yếu hơn, tạo security downgrade |

Thiết kế C là hướng kiểm soát tổng thể. Nó vẫn cần tuning, fairness, monitoring và review false positives.

## 27. Rủi ro phụ và trade-off

### 27.1. Rate limit quá chặt

Người dùng sau NAT, văn phòng hoặc mạng di động có thể bị throttle cùng nhau. Dùng nhiều dimension, tenant fairness, challenge và exception có kiểm soát.

### 27.2. Rate limit quá lỏng

Distributed sources có thể tránh từng bucket. Kết hợp global capacity admission và anomaly detection.

### 27.3. Dummy verify

Giảm timing enumeration nhưng tạo KDF work cho identifier không tồn tại. Giữ dummy path sau admission/risk checks và theo dõi riêng.

### 27.4. Queue lớn

Giảm số request bị reject tức thì nhưng tăng tail latency và memory backlog. Queue phải có hard limit và deadline.

### 27.5. Scale out

Thêm instance có thể tăng capacity nhưng cũng tăng tổng concurrency tới DB/KMS. Global quota và downstream budget phải được tính lại.

### 27.6. Fail open của rate limiter

Có thể giữ login hoạt động khi rate-limit backend lỗi nhưng làm mất protection. Cần emergency local/global limit và alert; không để unlimited admission.

## 28. Bằng chứng cần giữ sau case study

- Sơ đồ login flow và trust boundaries;
- KDF profile và parameter bounds đã duyệt;
- Capacity report theo hardware/runtime;
- Rate-limit/admission configuration;
- Worker concurrency và queue settings;
- Dashboard/alert definitions;
- Load test report và stop criteria;
- Incident timeline và root-cause analysis;
- Change/approval/rollback records;
- Parser/input validation tests;
- Client retry policy;
- KMS/DB dependency test;
- Access review và log redaction evidence;
- Remediation owner và due date.

Không đưa password, password verifier, pepper hoặc token vào incident evidence. Dùng synthetic fixture, redacted config và metadata.

## 29. Bài tập tình huống kèm lời giải

### Bài 1 — CPU tăng nhưng RAM ổn định

**Đề:** Login requests tăng, CPU đạt quota, RAM ổn định, KDF queue tăng. Khả năng nào cần ưu tiên kiểm tra?

**Lời giải:** Có thể là CPU-bound KDF như bcrypt/PBKDF2, hoặc concurrency vượt throughput. Kiểm tra CPU time mỗi verify, algorithm mix, CPU throttling và request pattern; không kết luận chỉ từ CPU.

### Bài 2 — RAM tăng nhanh

**Đề:** Argon2id verify latency ổn định nhưng RSS tăng cùng in-flight count và OOM. Vì sao?

**Lời giải:** Tổng memory của nhiều verify đồng thời có thể vượt budget. Đo peak memory mỗi verify, đặt concurrency cap và queue bounded, chừa headroom.

### Bài 3 — Nhiều IP khác nhau

**Đề:** Rate limit IP không chặn được traffic. Cần thêm gì?

**Lời giải:** Global KDF admission, principal/tenant/source-network buckets, device/risk signal và challenge. IP chỉ là một dimension.

### Bài 4 — Account không tồn tại

**Đề:** Mọi identifier lạ đều kích hoạt dummy Argon2id verify. Rủi ro?

**Lời giải:** Dummy path cũng tốn KDF. Áp admission/rate limit trước dummy verify, giới hạn queue và đo operation riêng; vẫn giữ anti-enumeration behavior theo threat model.

### Bài 5 — Verifier cost cực lớn

**Đề:** Một record scrypt có N/r/p vượt bounds. Có nên thử verify?

**Lời giải:** Không. Parser phải reject trước cấp phát KDF, ghi parameter_out_of_bounds và điều tra record.

### Bài 6 — Queue không giới hạn

**Đề:** Team tăng queue size để tránh trả 429. Tại sao nguy hiểm?

**Lời giải:** Queue chuyển overload thành memory backlog và tail latency. Đặt hard limit, queue deadline và reject sớm.

### Bài 7 — KMS chậm

**Đề:** Pepper KMS timeout làm login fail. Có thể fallback verify không pepper?

**Lời giải:** Không. Fail closed theo profile, phân loại dependency error, circuit breaker/alert và recovery procedure.

### Bài 8 — Client retry

**Đề:** Client tự retry 5 lần khi login timeout. Điều gì xảy ra?

**Lời giải:** Retry nhân số KDF operations và làm queue nặng hơn. Dùng retry budget, exponential backoff, jitter, honor Retry-After và cancellation.

### Bài 9 — Khóa account

**Đề:** Đội vận hành khóa account sau 5 lần sai để giảm tải. Rủi ro?

**Lời giải:** Attacker có thể khóa account nạn nhân. Dùng risk-based throttle/challenge, progressive delay và recovery có kiểm soát.

### Bài 10 — Hạ cost khẩn cấp

**Đề:** p99 login tăng, engineer hạ Argon2id memory cost tại runtime. Đánh giá?

**Lời giải:** Đây là downgrade không qua review. Dừng thay đổi, khôi phục approved profile nếu an toàn, kiểm soát admission/concurrency và đề xuất profile mới qua security/capacity approval.

### Bài 11 — 429 tăng sau containment

**Đề:** Sau khi bật global admission, 429 tăng nhưng synthetic login thành công và KDF queue ổn định. Có phải containment thất bại?

**Lời giải:** Chưa. Kiểm tra tỷ lệ false positive, tenant fairness, traffic hợp lệ và user impact. Mục tiêu là giữ SLO trong budget; điều chỉnh policy có kiểm soát.

### Bài 12 — KDF latency thấp nhưng login chậm

**Đề:** Verify duration không tăng nhưng login end-to-end latency tăng. Kiểm tra gì?

**Lời giải:** Queue wait, DB lookup, KMS, rate-limit store, MFA hoặc session issuance. Tách spans để tìm bottleneck.

### Bài 13 — Rate-limit backend outage

**Đề:** Redis rate limiter down và gateway fail open. Rủi ro?

**Lời giải:** Unlimited admission có thể gây KDF exhaustion. Cần emergency local/global cap có bounds, alert và runbook.

### Bài 14 — Password input dài bất thường

**Đề:** Request body lớn làm auth API tăng memory trước KDF. Cần kiểm soát?

**Lời giải:** Giới hạn body ở edge và password input theo byte/encoding semantics; không truncate âm thầm hoặc log body.

### Bài 15 — Đánh giá sau incident

**Đề:** Login đã phục hồi. Khi nào đóng incident?

**Lời giải:** Khi service ổn định, synthetic checks pass, queue/latency trở lại baseline, containment được nới an toàn, scope và evidence được ghi nhận, remediation có owner/deadline và follow-up được lên lịch.

## 30. Checklist phòng DoS qua verify

- [ ] Login flow có instrumentation riêng cho lookup, queue, KDF, KMS và session.
- [ ] Request body và password input có giới hạn rõ.
- [ ] Verifier length, algorithm, version và cost được validate trước KDF.
- [ ] Parser có allowlist và bounds riêng cho Argon2id/bcrypt/scrypt/PBKDF2.
- [ ] KDF chạy trong worker pool có concurrency cap.
- [ ] Queue có hard limit, deadline và reject sớm.
- [ ] Admission control hoạt động trước KDF, kể cả dummy verify.
- [ ] Rate limit nhiều chiều, có global capacity budget và tenant fairness.
- [ ] Account throttle không tạo lockout DoS vô thời hạn.
- [ ] Client retry có budget, backoff, jitter và honor Retry-After.
- [ ] KMS/DB/rate-limit dependency có timeout, circuit breaker và alert.
- [ ] Không fallback bỏ pepper hoặc hạ KDF cost khi overload.
- [ ] Dashboard có in-flight, queue, wait, verify duration, RSS, CPU và OOM.
- [ ] Synthetic login xác nhận người dùng hợp lệ vẫn đăng nhập được.
- [ ] Alert phân biệt KDF saturation, dependency outage và auth regression.
- [ ] Load test chạy trong staging với request/concurrency/duration giới hạn.
- [ ] Test cover burst, distributed traffic, dummy verify, malformed verifier và queue full.
- [ ] Stop condition và rollback plan được xác định trước test/deploy.
- [ ] Logs/metrics không chứa password, verifier, pepper hoặc token.
- [ ] Incident runbook có triage, containment, recovery và post-incident review.

## 31. Kết luận case study

DoS qua verify xảy ra khi một endpoint chưa xác thực có thể kích hoạt nhiều phép password KDF hơn năng lực hệ thống chịu được. KDF mạnh vẫn cần thiết để chống dò đoán ngoại tuyến; availability được bảo vệ bằng admission control, rate limit nhiều chiều, concurrency cap, queue bounded, parser bounds, input limits và capacity planning.

Trong case study này, nguyên nhân không nằm ở việc chọn Argon2id hay một thuật toán cụ thể. Nguyên nhân là hệ thống nhận quá nhiều công việc tốn tài nguyên mà không kiểm soát trước khi chạy KDF. Một thiết kế tốt giữ nguyên profile bảo mật, phân loại đúng mismatch với dependency failure, và từ chối sớm request vượt budget để dành tài nguyên cho traffic hợp lệ.

### Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDF, salt, pepper và work factor.
- [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): kiểm soát tài nguyên và DoS.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực, lỗi đăng nhập và account enumeration.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): phát hiện và giảm credential stuffing.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): tham số và đặc tính Argon2.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): tham số scrypt.
- [RFC 8018 — PKCS #5](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2.
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/): metrics và alerting.
- [Google SRE Workbook — Handling Overload](https://sre.google/workbook/handling-overload/): admission control và overload management.
