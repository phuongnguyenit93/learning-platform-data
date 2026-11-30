# CPU cost khi đăng nhập: mở rộng hệ thống password hashing an toàn

**Chương:** Khả năng mở rộng  
**Chủ đề:** CPU cost khi đăng nhập  
**Phạm vi module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt và PBKDF2; dùng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao xác minh password là phép tính có chủ đích tốn CPU/RAM và tác động của nó lên năng lực phục vụ login.
2. Phân biệt CPU time, wall-clock latency, memory cost, memory bandwidth, concurrency và throughput khi benchmark Argon2id, bcrypt, scrypt, PBKDF2.
3. Ước lượng CPU cores, KDF workers và RAM cần thiết từ lưu lượng đăng nhập, chi phí mỗi verify và mục tiêu utilization.
4. Thiết kế bounded KDF worker pool, semaphore, queue có giới hạn, backpressure và timeout để tránh cạn tài nguyên khi login tăng đột biến.
5. Đặt rate limit và admission control trước khi chạy KDF, kết hợp giới hạn account/source/global/tenant và phát hiện password spraying.
6. Hiểu chi phí tăng thêm của signup, password reset, password change và rehash on login so với verify thông thường.
7. Chọn work factor bằng benchmark trên hạ tầng thật, theo dõi p95/p99, RAM, CPU throttling và concurrency; không tự hạ cost khi hệ thống bị tấn công.
8. Triển khai scale-out, autoscaling và rollout policy đồng nhất mà không tạo rehash loop, downgrade hoặc node không tương thích.
9. Xây dựng telemetry hữu ích mà không log password, encoded verifier, salt, pepper hoặc token.

## 1. Vì sao CPU cost là một phần của thiết kế đăng nhập?

Password hashing cố ý làm cho mỗi lần thử một mật khẩu trở nên đắt hơn. Nếu chỉ dùng một hàm hash nhanh như SHA-256 một vòng, attacker có thể thử rất nhiều candidate khi lấy được database verifier. Password KDF như Argon2id, scrypt, bcrypt và PBKDF2-HMAC tạo work factor lớn hơn để tăng chi phí cho từng lần đoán ngoại tuyến.

Cùng một phép tính mà attacker phải trả giá, server cũng phải thực hiện khi xác minh đăng nhập:

~~~text
Người dùng gửi password
        ↓
Auth service đọc verifier đã lưu
        ↓
KDF verify(candidate, stored verifier)
        ↓
Kết quả match / mismatch
        ↓
MFA, risk policy và session issuance
~~~

Vì thế có hai mục tiêu cần cân bằng:

- **Security:** mỗi candidate phải đủ đắt để làm offline guessing tốn kém.
- **Availability:** login hợp lệ vẫn được phục vụ trong giới hạn độ trễ, CPU, RAM và chi phí hạ tầng.

Nếu chọn work factor quá thấp, password verifier dễ bị dò đoán hơn khi database bị lộ. Nếu chọn cost vượt năng lực vận hành, lượng login hợp lệ hoặc một chiến dịch online guessing có thể làm CPU/RAM bão hòa và khiến người dùng không thể đăng nhập.

**CPU cost không phải lý do để chuyển password hashing thành một hash nhanh.** Nó là một ngân sách cần đo, giới hạn và mở rộng cùng các lớp bảo vệ khác.

## 2. Phân biệt CPU time, latency và throughput

Ba chỉ số thường bị nhầm:

| Khái niệm | Ý nghĩa | Câu hỏi vận hành |
| --- | --- | --- |
| **CPU time** | Thời gian CPU thực sự chạy cho một phép KDF | Một verify tiêu thụ bao nhiêu CPU-seconds? |
| **Wall-clock latency** | Thời gian từ lúc bắt đầu đến khi có kết quả | Người dùng phải chờ bao lâu? |
| **Throughput** | Số phép verify hoàn tất trong một đơn vị thời gian | Một instance phục vụ được bao nhiêu verify/giây? |
| **Concurrency** | Số phép KDF đang chạy cùng lúc | Có bao nhiêu RAM/CPU bị giữ đồng thời? |
| **Queue time** | Thời gian chờ trước khi KDF được cấp worker | Hệ thống đã nghẽn trước khi bắt đầu tính chưa? |
| **Memory footprint** | Bộ nhớ mà một phép KDF và runtime sử dụng | Bao nhiêu phép KDF có thể chạy đồng thời an toàn? |
| **Memory bandwidth** | Tốc độ đọc/ghi RAM khi KDF hoạt động | CPU có thể chờ dữ liệu bộ nhớ thay vì chạy lệnh không? |

### CPU time khác wall-clock latency

Một phép KDF chạy trong 200 ms wall-clock không nhất thiết chỉ tiêu thụ 0,2 CPU-seconds:

- Nếu chỉ dùng một core gần như liên tục, CPU time có thể xấp xỉ wall time.
- Nếu thư viện sử dụng nhiều threads, tổng CPU time có thể lớn hơn wall time.
- Nếu process bị CPU throttling hoặc chờ memory bandwidth, wall time có thể tăng dù lượng công việc thuật toán không đổi.
- Khi nhiều request tranh CPU, latency của từng request tăng vì chờ scheduling.

Vì vậy benchmark chỉ ghi “hash mất 200 ms” là chưa đủ để sizing. Cần đo **wall latency, CPU consumption, peak memory và throughput dưới concurrency**.

### Vì sao chỉ đo trung bình là nguy hiểm?

Một hệ thống có thể có p50 login latency tốt nhưng p99 rất cao vì queue, throttling hoặc contention. Người dùng ở median thấy bình thường, nhưng một nhóm request phải chờ nhiều giây. Với login, p95/p99 ảnh hưởng trực tiếp trải nghiệm, retry behavior và khả năng hệ thống tự khuếch đại tải.

## 3. CPU cost khác nhau giữa bốn password KDF

Không thể so sánh trực tiếp con số cost giữa các thuật toán. Mỗi KDF có mô hình công việc và tài nguyên khác nhau.

| KDF | Tham số chính | Tác động tài nguyên | Đặc điểm khi scale |
| --- | --- | --- | --- |
| **Argon2id** | m, t, p | CPU, RAM và memory bandwidth | Cần giới hạn đồng thời theo cả CPU lẫn RAM |
| **scrypt** | N, r, p | CPU và RAM đáng kể | Peak memory có thể quyết định concurrency |
| **bcrypt** | cost | Chủ yếu CPU; work tăng gần theo lũy thừa hai của cost | CPU saturation khi concurrency cao |
| **PBKDF2-HMAC** | iterations, PRF | Chủ yếu CPU | Iterations tăng làm verify tốn CPU hơn |

### Argon2id

- m là memory cost, thường biểu diễn theo KiB trong PHC/API phổ biến.
- t là time cost/số pass.
- p là parallelism.
- Tăng m/t có thể tăng chi phí và thời gian; p ảnh hưởng cách phân chia công việc.
- Memory-hardness làm RAM và memory bandwidth thành phần quan trọng của capacity planning.

Không nên coi tăng p là tăng bảo mật tuyến tính hoặc tăng p luôn cải thiện throughput. Parallelism có thể cạnh tranh threads và CPU scheduler. Phải benchmark toàn bộ tuple m/t/p.

### scrypt

- N là CPU/memory cost parameter.
- r là block-size parameter.
- p là parallelization parameter.
- Ước lượng bộ nhớ lõi thường dùng là khoảng 128 × N × r bytes, chưa gồm mọi overhead.
- N/r/p phải được kiểm tra trước khi verify để record bất thường không ép process cấp phát RAM vô hạn.

scrypt có thể trở thành memory bottleneck trước khi CPU đạt 100%, tùy cấu hình và máy chủ.

### bcrypt

- Cost thường được lưu trong encoded hash.
- Tăng cost thêm 1 thường làm work lõi tăng gần gấp đôi trong cùng implementation.
- Đây là KDF CPU-intensive; nhiều verify đồng thời có thể chiếm hết CPU.
- Các triển khai legacy có thể giới hạn input ở 72 byte; tăng cost không sửa được vấn đề truncation.

### PBKDF2-HMAC

- Iterations là số vòng lặp chính.
- PRF, ví dụ HMAC-SHA-256, là một phần của scheme.
- Tăng iterations thường tăng CPU work gần tương ứng trong cùng môi trường.
- PBKDF2 không phải memory-hard KDF như Argon2id/scrypt; không nên suy ra có cùng đặc tính chống GPU/ASIC.

**Một benchmark phải dùng đúng library/provider, version, input profile và tham số mà production đang sử dụng.** Không lấy số cost của bcrypt để so trực tiếp với m/t của Argon2id hoặc iterations của PBKDF2.

## 4. Mỗi request login tiêu thụ bao nhiêu KDF?

Một luồng login thông thường có thể chỉ chạy một lần verify KDF nếu record hợp lệ và password sai/đúng. Nhưng một số request có thể chạy thêm công việc:

| Luồng | Công việc KDF thường có |
| --- | --- |
| Login password sai | Một verify |
| Login password đúng, hash hiện hành | Một verify |
| Login password đúng, hash cần nâng cấp | Một verify + một lần tạo hash mới |
| Signup | Một lần tạo hash |
| Password change | Xác minh password hiện tại + tạo hash mới |
| Password reset | Thường một lần tạo hash mới sau khi recovery được xác minh |
| Rehash on login | Một lần verify + một lần hash target |
| Account không tồn tại | Có thể không chạy KDF hoặc dùng dummy verifier theo thiết kế chống enumeration |

**Rehash on login có thể gần gấp đôi công việc KDF trong request đó** vì hệ thống vừa verify verifier cũ, vừa tính verifier mới. Thời gian DB/CAS, MFA và session issuance cũng cộng thêm vào login latency.

Không được gửi plaintext password vào background queue để “rehash sau”. Nếu muốn tạo hash mới cho cùng mật khẩu, phải dùng password candidate đã xác minh trong phạm vi request an toàn; không lưu password vào queue, database tạm hay log.

## 5. Mô hình capacity: từ login rate đến CPU cores

Một ước lượng ban đầu cho CPU capacity:

~~~text
CPU cores cần cho KDF
≈ login_verifies_per_second
  × CPU_seconds_per_verify
  ÷ target_CPU_utilization
~~~

Đây là mô hình gần đúng để sizing, không thay thế load test. Cần tính thêm signup, reset, password change, rehash và các tác vụ CPU khác.

### Ví dụ giả định

Giả sử benchmark trên một instance tương đương production cho thấy:

- 60 lần verify mỗi giây ở peak.
- Mỗi verify tiêu thụ trung bình 0,12 CPU-seconds.
- Nhóm vận hành muốn KDF dùng tối đa 65% CPU capacity để dành headroom cho các tác vụ khác.

Ước lượng:

~~~text
CPU demand = 60 × 0.12 = 7.2 CPU-seconds/second

Cores cần gần đúng:
  7.2 / 0.65 ≈ 11.1 cores
~~~

Đây là **CPU capacity cho KDF**, chưa tính web server, DB client, TLS, MFA, logging, runtime overhead và hệ điều hành. Nếu container bị giới hạn 8 vCPU, cấu hình này không đủ headroom theo giả định.

### Cẩn thận với đơn vị

- 1 CPU-second/second tương đương mức sử dụng một core liên tục.
- 8 vCPU không có nghĩa process luôn được chạy trên 8 core vật lý riêng; container/cgroup quota và shared host có thể ảnh hưởng.
- Nếu KDF sử dụng nhiều threads, CPU-seconds có thể lớn hơn wall time.
- Benchmark cần đo CPU time hoặc CPU utilization tương ứng, không chỉ wall latency.

## 6. Capacity của Argon2id/scrypt còn bị giới hạn bởi RAM

Với memory-hard KDF, tính CPU cores thôi chưa đủ.

~~~text
KDF memory budget
= total container memory
  − baseline application memory
  − DB/cache/other workload memory
  − safety margin

Max concurrent KDF by memory
≈ floor(KDF memory budget / measured peak memory per KDF)
~~~

### Ví dụ giả định

- Container có 2 GiB RAM.
- App runtime, connection pools và các workload khác dùng khoảng 700 MiB ở peak.
- Nhóm vận hành dành 300 MiB safety margin.
- KDF budget còn khoảng 1 GiB.
- Một verify Argon2id được cấu hình memory_cost 64 MiB, nhưng measured peak per verify sau overhead là 72 MiB.

Ước lượng theo RAM:

~~~text
floor(1024 MiB / 72 MiB) = 14 concurrent KDF
~~~

Con số 14 chỉ là **trần sơ bộ theo RAM**. CPU cores, memory bandwidth, scheduler và latency SLO có thể buộc concurrency thực tế thấp hơn nhiều. Không mở 14 workers chỉ vì phép chia cho ra 14.

~~~text
KDF concurrency limit
≤ min(
    CPU-based concurrency budget,
    RAM-based concurrency budget,
    latency/SLO budget,
    configured safety cap
)
~~~

Nếu dùng bcrypt/PBKDF2, CPU có thể là giới hạn đầu tiên. Với Argon2id/scrypt, RAM/memory bandwidth cũng có thể là giới hạn. Phải đo trên đúng workload.

## 7. Queueing: khi login đến nhanh hơn khả năng verify

Giả sử một service có thể hoàn tất 40 verify/giây, nhưng trong một đợt traffic tăng đột biến có 100 request/giây cần KDF. Phần request vượt capacity sẽ phải chờ hoặc bị từ chối.

~~~text
Incoming KDF requests: 100/s
Service capacity:        40/s
Difference:              60/s
~~~

Nếu queue không giới hạn, số request chờ có thể tăng liên tục. Điều đó làm:

- Login latency tăng.
- Request timeout và retry tăng.
- Memory được giữ bởi nhiều request chờ.
- Worker pool bị chiếm bởi traffic không hợp lệ.
- Người dùng hợp lệ khó đăng nhập hơn.
- Khi tải giảm, backlog vẫn có thể tiếp tục làm hệ thống chậm.

### Little's Law

Một quan hệ hữu ích trong hệ thống ổn định:

~~~text
L = λ × W
~~~

Trong đó L là số request trung bình trong hệ thống theo phạm vi đo, λ là throughput trung bình (request/second), W là thời gian trung bình request ở trong hệ thống.

Ví dụ, nếu KDF service xử lý 30 request/giây và mỗi request ở trong hệ thống trung bình 0,2 giây:

~~~text
L = 30 × 0.2 = 6 request
~~~

Nếu latency tăng lên 1 giây ở cùng throughput:

~~~text
L = 30 × 1 = 30 request
~~~

Công thức áp dụng khi hệ thống ở trạng thái ổn định và đo đúng boundary. Khi queue đang tăng không giới hạn, không dùng nó để khẳng định capacity ổn định.

### Queue cần có giới hạn

- Đặt max queue length.
- Đặt queue wait timeout.
- Reject/backpressure khi quá tải.
- Không giữ request body hoặc plaintext password lâu hơn cần thiết.
- Giải phóng semaphore và buffer khi request bị hủy.
- Tránh retry tự động dồn dập ở client.

**Một queue vô hạn không tạo thêm capacity.** Nó chỉ biến overload tức thời thành latency kéo dài và resource exhaustion.

## 8. KDF worker pool: giới hạn concurrency rõ ràng

Không để mỗi request HTTP tự tạo một thread/process không giới hạn để chạy password KDF.

~~~text
HTTP request
  → validate size / rate limit
  → acquire KDF slot
  → bounded KDF worker pool
  → verify/hash
  → release slot
  → continue auth flow
~~~

| Thành phần | Vai trò |
| --- | --- |
| **Worker pool** | Giới hạn số phép KDF chạy đồng thời |
| **Semaphore** | Cấp quyền vào KDF theo concurrency cap |
| **Bounded queue** | Giới hạn số request chờ |
| **Timeout** | Không để request chờ vô hạn |
| **Cancellation cleanup** | Giải phóng slot khi client disconnect/timeout |
| **Admission control** | Chặn traffic trước khi vào hàng đợi KDF |
| **Per-tenant quota** | Tránh một tenant chiếm toàn bộ KDF capacity |
| **Metrics** | Theo dõi in-flight, queue depth, wait time và rejection |

Semaphore chỉ có phạm vi process/pod nếu được tạo cục bộ. Nếu có 10 pods, mỗi pod cho phép 8 KDF đồng thời, toàn hệ thống có thể chạy tới 80 phép KDF cùng lúc.

Do đó phải sizing theo **tổng số replicas × per-instance limit**, đồng thời tính autoscaling và scale-in. Không giả định semaphore cục bộ tự tạo ra global limit.

## 9. Rate limiting phải diễn ra trước KDF

Nếu hệ thống chỉ tăng counter sau khi password verify thất bại, attacker vẫn có thể gửi hàng nghìn request đồng thời và buộc server chạy hàng nghìn phép KDF trước khi bị chặn.

~~~mermaid
flowchart TD
    A["POST /login"] --> B["Validate request size"]
    B --> C["Source/global admission"]
    C --> D["Resolve account identity"]
    D --> E["Atomic account/tenant attempt budget"]
    E --> F{"Allowed?"}
    F -->|No| X["Throttle / generic rejection"]
    F -->|Yes| G["Validate verifier scheme and cost bounds"]
    G --> H["Acquire bounded KDF slot"]
    H --> I["Run password KDF verify"]
    I --> J{"Password matches?"}
    J -->|No| Y["Generic failure + telemetry"]
    J -->|Yes| K["MFA, account and risk policy"]
    K --> L["Issue session only if current state is valid"]
~~~

Các tầng limit nên gồm:

- Source/IP/device signals.
- Account-level attempt budget.
- Global KDF admission.
- Tenant/client budget trong hệ multi-tenant.
- Risk-based step-up và phát hiện bot.

Không chỉ dùng per-account lockout cứng: attacker có thể cố ý khóa tài khoản nạn nhân. Rate limit nên cân bằng online guessing với lockout denial of service.

**Rate limit không ngăn offline guessing.** Database dump cho phép attacker thử password trên máy riêng. KDF cost không thay thế online admission control; hai lớp này giải quyết hai mô hình tấn công khác nhau.

## 10. Account không tồn tại và dummy KDF

Một số ứng dụng chạy một phép KDF giả cho username không tồn tại để giảm khác biệt timing giữa account tồn tại nhưng password sai và account không tồn tại. Đây là kỹ thuật chống account enumeration có thể hữu ích, nhưng cũng làm mỗi request với identifier ngẫu nhiên tiêu thụ CPU/RAM.

Cân nhắc trước khi áp dụng:

1. Chỉ dùng dummy verifier được tạo sẵn bằng KDF policy hợp lệ, không tạo mới cho mỗi request.
2. Không đưa dummy verifier hoặc password vào log.
3. Áp dụng source/global admission trước khi chạy dummy KDF.
4. Giới hạn concurrency và queue như mọi phép verify khác.
5. Đánh giá timing trên toàn flow; dummy KDF không tự bảo đảm timing giống nhau.
6. Nếu backend/KMS/DB lỗi, không fallback sang đường xác thực yếu.
7. Đảm bảo dummy verifier không thể được sử dụng như credential của account thật.

Có thể chọn không chạy dummy KDF nếu threat/capacity không phù hợp, nhưng cần đánh giá response timing, message và rate limiting để giảm enumeration.

**Không chạy một KDF đắt vô hạn cho mọi username ngẫu nhiên chỉ để làm timing giống nhau.**

## 11. Validate cost metadata trước khi gọi KDF

Encoded verifier mang metadata cần thiết để verify:

- Argon2id: variant, version, m/t/p.
- bcrypt: prefix và cost.
- scrypt: N/r/p.
- PBKDF2: PRF và iterations.

Nếu record bị hỏng hoặc bị sửa, metadata có thể yêu cầu lượng tài nguyên quá lớn. Một request login có thể kích hoạt KDF DoS trước cả khi password mismatch được xác định.

Trước verify:

1. Giới hạn kích thước encoded verifier.
2. Parse format bằng library/adapter đã được review.
3. Chỉ cho phép scheme/variant/version thuộc allowlist.
4. Kiểm tra cost nằm trong approved range/tuple cho từng legacy profile.
5. Tính hoặc ước lượng resource bounds phù hợp với provider.
6. Chỉ sau đó mới gọi KDF.
7. Nếu record vượt giới hạn, fail closed và log error code đã kiểm soát.

Không sửa m/t/p, bcrypt cost, scrypt N/r/p hoặc PBKDF2 iterations trong chuỗi đã lưu rồi tiếp tục verify. Digest được tạo theo tham số gốc; thay metadata không tính lại verifier.

Tách hai tập chính sách:

~~~text
VERIFY ALLOWLIST:
  scheme/cost legacy được phép và nằm trong resource cap

CREATE POLICY:
  scheme + cost hiện hành đã benchmark
~~~

Một bcrypt hash cũ có thể cần verify trong thời gian migration, nhưng signup mới chỉ tạo Argon2id. Không cho node cũ tạo hash theo policy lỗi thời sau khi target đã được nâng.

## 12. Rehash on login làm tăng tải như thế nào?

Giả sử một account đang dùng bcrypt cost cũ và được nâng lên Argon2id policy hiện hành.

~~~text
Một login cần nâng cấp:
  1 × verify old bcrypt
  1 × hash new Argon2id
  1 × CAS update credential
~~~

Trong khi account đã current chỉ cần một verify. Khi nhiều account legacy đăng nhập cùng lúc, **rehash traffic tạo tải bổ sung** đúng lúc hệ thống đã phải xử lý login.

Tác động:

- CPU work tăng vì vừa verify vừa tạo hash.
- Argon2id/scrypt có thể cần thêm RAM khi hash mới.
- DB ghi tăng do cập nhật verifier/revision.
- CAS conflicts có thể khiến công việc KDF đã tính xong không được commit.
- Rehash loop giữa các nodes dùng policy khác nhau có thể làm một account liên tục tạo hash.
- Latency p95/p99 tăng so với login không cần upgrade.

Kiểm soát:

- Chỉ rehash sau khi password verify thành công và policy được đáp ứng.
- Dùng target policy thống nhất giữa các nodes.
- Giới hạn rehash cùng KDF worker budget.
- Theo dõi tỷ lệ legacy và rehash success/conflict.
- Có thể giới hạn rehash trong rollout/canary theo policy.
- Dùng CAS để không ghi đè password change/reset mới.
- Không gửi plaintext password vào background queue.

**Không thể nâng verifier một chiều của mọi account bằng batch job chỉ có hash cũ.** Cần password candidate đã được xác minh hoặc một quy trình đặt password mới.

## 13. Signup, reset và password change cũng tiêu thụ KDF capacity

Capacity planning chỉ dựa trên login rate sẽ thiếu tải.

~~~text
Total KDF demand =
  login verify
  + signup hash
  + password change verify/hash
  + password reset hash
  + opportunistic rehash
  + approved recovery flows
~~~

| Request | KDF work | Đặc điểm |
| --- | --- | --- |
| Login password sai | Verify | Có thể bị attacker tạo nhiều |
| Login password đúng, current | Verify | Traffic hợp lệ |
| Login password đúng, legacy | Verify + hash | Tải rehash bổ sung |
| Signup | Hash | Có thể tăng theo campaign |
| Password change | Verify cũ + hash mới | Cần xác thực và transaction |
| Password reset | Hash mới | Có thể tăng khi có incident |
| Recovery có password mới | Hash mới sau recovery validation | Cần bảo vệ flow |

Có thể dành budget/priority khác nhau cho interactive login, password change/reset, signup và opportunistic rehash. Không để background rehash chiếm hết worker và làm người dùng không thể login. Cũng không bỏ qua security-critical reset chỉ vì login queue đông; cần policy ưu tiên và admission rõ.

## 14. Benchmark work factor trên đúng môi trường

Không chọn cost chỉ dựa laptop developer, tài liệu cũ hoặc một con số phổ biến trên Internet.

Môi trường benchmark cần tương đương production:

- CPU architecture/model và số vCPU.
- Container/cgroup CPU quota và memory limit.
- RAM khả dụng và memory bandwidth.
- Runtime, OS, native library và version.
- KDF parameters thực tế.
- Số worker và concurrency.
- DB/network/MFA overhead nếu đo full login.
- Traffic nền và mức cạnh tranh CPU.
- Các region/node classes nếu hạ tầng không đồng nhất.

Bộ chỉ số cần đo:

| Chỉ số | Mục đích |
| --- | --- |
| Verify wall latency p50/p95/p99 | Trải nghiệm login |
| Hash wall latency p50/p95/p99 | Signup/reset/rehash |
| CPU-seconds per verify/hash | Sizing cores |
| Peak RSS/working set | Giới hạn RAM |
| Memory bandwidth/cache pressure nếu đo được | Hiểu memory-hard bottleneck |
| Throughput KDF/s | Capacity thực tế |
| Queue wait time | Phát hiện worker pool nghẽn |
| KDF in-flight | Concurrency |
| CPU throttling | Container quota bị ép |
| Timeout/error rate | Khả năng phục vụ |
| Full login latency | Đo cả DB/MFA/session |

Test nhiều mức tải:

1. Warm-up thư viện và runtime.
2. Đo single-request baseline.
3. Đo concurrency 2, 4, 8 và các mức phù hợp hạ tầng.
4. Đo sustained load trong khoảng đủ dài.
5. Đo burst ngắn và queue recovery.
6. Đo mixed traffic: verify current, legacy verify, rehash, signup/reset.
7. Thử CPU throttling và memory pressure.
8. Thử node/region có cấu hình thấp hơn.
9. Đo p95/p99, không chỉ mean.
10. Ghi config, hardware, library version và ngày benchmark.

Dùng synthetic accounts/passwords trong môi trường được phép. Không chạy load test gây gián đoạn production nếu chưa có authorization và kế hoạch.

## 15. Chọn work factor dựa trên security target và capacity budget

Quy trình chọn cost:

1. Chọn scheme phù hợp policy, thường ưu tiên Argon2id khi môi trường hỗ trợ.
2. Xác định security guidance hiện hành và threat model.
3. Chọn các tuple tham số ứng viên.
4. Benchmark CPU/RAM/latency trên production-like hardware.
5. Xác định concurrency cap và global capacity.
6. Kiểm tra burst, p95/p99 và KDF DoS.
7. Chọn cấu hình đáp ứng security requirement và SLO.
8. Ghi target policy version rõ ràng.
9. Rollout verify capability trước, create policy sau.
10. Định kỳ benchmark lại khi hạ tầng và threat model thay đổi.

Không tự giảm cost khi CPU cao:

~~~text
if cpu_usage > threshold:
    lower_argon2_memory_and_time_cost()
~~~

Đây là anti-pattern vì làm security posture yếu đi đúng lúc attacker có thể đang tạo tải. Khi CPU cao, ưu tiên rate limit/admission control, giới hạn concurrency/queue, scale capacity theo policy, phân tích traffic bất thường và tối ưu query/network/runtime.

**Không biến overload thành cơ chế tự động hạ chuẩn password hashing.**

## 16. Autoscaling: mở rộng capacity mà không tạo rehash loop

KDF service hoặc auth service có thể scale out khi CPU/queue tăng. Nhưng autoscaling cần hiểu bản chất workload:

- Argon2id/scrypt có thể chạm RAM trước CPU.
- CPU utilization có thể tăng do traffic hợp lệ hoặc tấn công.
- Node mới phải dùng cùng target policy.
- Scale-out không xóa replication lag, KMS outage hoặc DB bottleneck.
- Scale-in có thể làm worker pool đang xử lý KDF bị drain/cancel.

Autoscaling signals có thể kết hợp:

- CPU utilization và throttling.
- KDF queue depth/wait time.
- In-flight KDF.
- Memory pressure/RSS.
- Login throughput và error rate.
- p95/p99 latency.
- Admission rejection rate.

Không scale chỉ dựa vào một metric trung bình. Cần cooldown, min/max replicas, warm-up và protection khỏi flapping.

Autoscaling không thay rate limiting. Attacker có thể gửi traffic đủ lớn để kích hoạt scale-out liên tục, làm tăng chi phí cloud mà vẫn không giải quyết password guessing. Admission control phải hoạt động trước KDF.

### Scale-in an toàn

- Ngừng nhận KDF mới trên node chuẩn bị drain.
- Cho request đang chạy hoàn tất trong deadline.
- Không giữ password candidate trong durable queue.
- Xử lý timeout/cancellation và giải phóng worker.
- Đảm bảo node bị loại không tiếp tục ghi password hash theo policy cũ.
- Theo dõi in-flight và queue trước khi terminate.

## 17. Multi-tenant fairness và noisy neighbor

Trong hệ multi-tenant, một tenant có thể tạo nhiều login attempts và chiếm phần lớn KDF capacity.

Các cơ chế hữu ích:

- Per-tenant rate budgets.
- Per-account/source limits.
- Global KDF concurrency cap.
- Fair queueing hoặc weighted scheduling.
- Tenant-level usage/alert.
- Quota cho signup/reset campaigns.
- Admission theo risk signals.

Client hoặc tenant configuration không được tùy ý gửi m/t/p, bcrypt cost, scrypt N/r/p hoặc PBKDF2 iterations cho mỗi login. Cost lấy từ stored verifier đã validate; policy tạo mới do server quản lý.

Nếu tenant được phép chọn profile bảo mật khác nhau, các profile phải được phê duyệt và benchmark. Không cho một tenant yêu cầu cost cực lớn để làm cạn tài nguyên dùng chung.

Fairness không được hạ bảo mật một tenant. Điều chỉnh quota/admission hoặc capacity theo mô hình dịch vụ, giữ KDF policy trong phạm vi được duyệt.

## 18. Graceful degradation khi KDF capacity bị nghẽn

Khi queue đầy hoặc worker pool không còn slot, ứng dụng phải có hành vi rõ ràng.

| Trạng thái | Hành vi gợi ý |
| --- | --- |
| KDF slot còn, request hợp lệ | Chạy verify |
| Queue còn trong giới hạn | Chờ tối đa deadline đã định |
| Queue đầy | Backpressure/reject có kiểm soát |
| CPU/RAM vượt budget | Tạm thời từ chối hoặc throttle |
| KMS/pepper unavailable | Fail closed; không bỏ pepper |
| Verifier cost vượt cap | Chặn trước KDF, recovery/manual handling |
| DB authoritative unavailable | Không xác thực bằng stale record nếu freshness không chứng minh |
| MFA provider unavailable | Không cấp full session chỉ vì password đúng |
| Rehash target unavailable | Có thể hoãn rehash theo policy, nhưng không đổi sang KDF yếu |

Nếu service từ chối do quá tải, telemetry nội bộ cần phân biệt PASSWORD_MISMATCH, THROTTLED, KDF_CAPACITY_EXHAUSTED, KDF_BACKEND_ERROR, PEPPER_UNAVAILABLE và INVALID_VERIFIER_FORMAT. Public response có thể generic để giảm enumeration, nhưng không log mọi tình huống thành sai password.

Nếu Argon2id backend lỗi hoặc queue đầy, không xác minh bằng SHA-256(password) một vòng hoặc bỏ pepper. Đây là authentication downgrade. Phản hồi tạm thời không khả dụng an toàn hơn mở đường xác thực yếu.

## 19. Rehash budget: tránh để migration chiếm toàn bộ CPU

Khi phần lớn tài khoản còn legacy, opportunistic rehash có thể tạo burst workload.

Theo dõi:

- Số verifier theo scheme/cost bucket.
- Tỷ lệ login legacy.
- Rehash attempt/success/conflict.
- CPU-seconds của rehash riêng.
- Queue wait của login thường so với rehash.
- Số account bị rehash lặp do policy drift.

Một lựa chọn là tách admission classes:

~~~text
Interactive verify:
  priority cao, capacity được bảo vệ

Interactive password change/reset:
  priority theo security policy

Opportunistic rehash:
  chỉ chạy sau verify đúng, giới hạn theo budget
~~~

Nếu hoãn, chỉ hoãn việc tạo verifier mới theo quy trình được phê duyệt; không lưu password candidate để xử lý sau. Nếu rehash tính xong nhưng credential revision đã thay đổi, CAS thất bại. Đừng chạy thêm KDF hoặc ghi UPDATE không điều kiện chỉ để “hoàn tất migration”.

## 20. Python: bounded KDF executor (mẫu kiến trúc)

Đoạn dưới minh họa cách đặt giới hạn worker và queue cho một tác vụ KDF. Đây là **mẫu kiến trúc**, không phải login service hoàn chỉnh. Cần điều chỉnh theo runtime, thư viện KDF, framework và cancellation semantics thực tế.

~~~python
import asyncio
from concurrent.futures import ThreadPoolExecutor

KDF_WORKERS = 6
KDF_QUEUE_LIMIT = 12

executor = ThreadPoolExecutor(max_workers=KDF_WORKERS)
admission = asyncio.Semaphore(KDF_WORKERS + KDF_QUEUE_LIMIT)

class KdfBusy(Exception):
    pass

async def run_kdf_bounded(kdf_function, *args):
    try:
        await asyncio.wait_for(admission.acquire(), timeout=0.05)
    except asyncio.TimeoutError:
        raise KdfBusy("KDF capacity is busy")

    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(
            executor,
            lambda: kdf_function(*args),
        )
    finally:
        admission.release()
~~~

### Giới hạn cần hiểu

- Semaphore trên chỉ giới hạn một process.
- Với 8 pods và 6 worker/pod, tổng worker tối đa có thể tới 48, chưa tính autoscaling.
- ThreadPoolExecutor có queue nội bộ; admission phải giới hạn tổng request đang chạy và chờ.
- Cancellation của coroutine không nhất thiết dừng native KDF đang chạy trong thread. Production cần theo dõi completion để không giải phóng slot quá sớm khi worker vẫn chạy.
- Mỗi KDF cần memory budget riêng; không chỉ đặt số threads.
- Không giữ plaintext password trong durable queue, database hoặc log.
- Exception phải được map thành error code; không in password/hash.

Rate limit và metadata bounds phải chạy trước executor. Nếu KDF slot bị từ chối, không ghi thành password mismatch.

## 21. Node.js: không chặn event loop bằng KDF nặng

Trong Node.js, tác vụ CPU-intensive hoặc native KDF có thể ảnh hưởng event loop nếu được gọi theo cách blocking. Tùy package, native addon có thể sử dụng libuv thread pool hoặc cơ chế riêng; cần đọc tài liệu thư viện đang dùng và benchmark thực tế.

Nguyên tắc:

- Dùng API asynchronous khi provider hỗ trợ và hiểu thread pool mà nó dùng.
- Nếu cần worker threads/process pool, giới hạn số worker.
- Không tạo một Worker mới cho mọi request mà không có cap.
- Giới hạn queue và timeout.
- Đo event loop lag, worker utilization, CPU và RSS.
- Tránh để một pool dùng chung cho nhiều tác vụ nặng làm starvation các I/O task khác.

~~~javascript
// Pseudocode: KdfPool là thành phần bounded do ứng dụng quản lý.
async function login(request, services) {
  await services.admission.checkSourceAndAccount(request);

  const credential =
    await services.securityStore.readAuthoritativeCredential(request.accountId);

  services.verifierPolicy.validateFormatAndCost(credential);

  const matched = await services.kdfPool.run(
    () => services.passwordVerifier.verify(
      credential,
      request.password
    )
  );

  if (!matched) {
    return services.responses.genericFailure();
  }

  // MFA, account status, version check và session policy tiếp tục ở đây.
  return services.auth.completeAccordingToPolicy(request, credential);
}
~~~

Pseudocode không định nghĩa API thật của Node.js hay thư viện KDF. Không log request, password, credential object hoặc raw exception.

## 22. Distributed scaling: local semaphore không phải global capacity

Một cụm có nhiều instances:

~~~text
Load balancer
  ├─ Auth pod A: 6 KDF workers
  ├─ Auth pod B: 6 KDF workers
  ├─ Auth pod C: 6 KDF workers
  └─ Auth pod D: 6 KDF workers

Tổng khả năng chạy đồng thời xấp xỉ 24 workers
nếu tất cả pods đều hoạt động đủ tải.
~~~

Nếu autoscaler tăng từ 4 lên 12 pods, KDF concurrency có thể tăng gấp ba. Điều này giúp throughput nhưng cũng tăng áp lực lên DB, KMS, CPU quota và memory của cluster.

Cần quản lý:

- Per-pod concurrency.
- Tổng replicas tối đa.
- Tenant/global rate budgets.
- KDF CPU/RAM budgets toàn cluster.
- KMS request limits nếu pepper lookup gọi KMS.
- DB read/write capacity.
- Region routing và failover.
- Policy version đồng nhất.
- Deployment/scale-in drain behavior.

Một global distributed semaphore có thể thêm latency và dependency trung tâm. Có thể dùng quota theo shard/tenant, per-pod cap và autoscaling có giới hạn. Chọn thiết kế dựa trên threat model và topology. Điều không được làm là giả định semaphore cục bộ đã giới hạn toàn hệ thống.

## 23. Consistency và CPU cost: không dùng replica stale để tiết kiệm CPU

Một cách tối ưu sai là cache credential verifier hoặc đọc từ replica eventual chỉ vì primary quá tải.

Điều đó có thể khiến password cũ vẫn được xác minh sau khi user đổi/reset mật khẩu. KDF chạy đúng trên verifier cũ nhưng hệ thống cấp session dựa trên security state stale.

Tách hai câu hỏi:

- **Capacity:** server có đủ tài nguyên để chạy KDF không?
- **Consistency:** verifier và account security state có phải bản hiện hành không?

Tối ưu CPU không được làm suy yếu nguồn dữ liệu xác thực. Nếu authoritative store không khả dụng hoặc freshness không chứng minh được, áp dụng degraded mode an toàn thay vì tự dùng replica cũ.

Nếu cache encoded verifiers:

- Cache thêm bản sao credential material cần ACL/retention.
- Cache invalidation phải có versioning.
- TTL không bảo đảm password cũ không được dùng trong cửa sổ stale.
- Không log cache key/value chứa verifier.
- Session issuance cần kiểm tra secret/session versions theo policy.

Capacity có thể được cải thiện bằng query/index/network optimization và worker sizing mà không cần bỏ freshness guarantee.

## 24. Telemetry cho CPU cost và login scaling

Đo tài nguyên nhưng không ghi secrets.

| Metric | Ý nghĩa |
| --- | --- |
| auth_kdf_cpu_seconds_total | Tổng CPU time của KDF |
| auth_kdf_verify_duration_seconds | Wall latency của verify |
| auth_kdf_hash_duration_seconds | Latency tạo verifier mới |
| auth_kdf_inflight | Số phép KDF đang chạy |
| auth_kdf_queue_depth | Số request chờ |
| auth_kdf_queue_wait_seconds | Thời gian chờ worker |
| auth_kdf_rejected_total | Admission/capacity rejection |
| auth_kdf_memory_pressure | Mức áp lực RAM |
| auth_kdf_worker_utilization | Mức dùng worker pool |
| auth_login_attempts_total | Login theo outcome |
| auth_password_rehash_total | Rehash attempts/success/conflict |
| auth_policy_drift_total | Nodes có target policy khác |
| auth_rate_limit_denied_total | Request bị chặn trước KDF |
| auth_kdf_backend_errors_total | Lỗi provider/library |
| auth_session_issuance_total | Session được cấp/từ chối theo policy |

Các tên là ví dụ; cần tuân naming conventions và metric type của nền tảng thực tế.

Có thể dùng nhãn scheme, policy version, outcome, region và cost bucket hữu hạn. Không dùng password, encoded hash, salt, pepper, raw email, account ID hoặc token làm metric label.

Alert hữu ích:

- KDF queue tăng liên tục.
- p95/p99 verify latency vượt SLO.
- CPU throttling hoặc RAM pressure cao.
- KDF rejection tăng bất thường.
- Một tenant chiếm tỷ lệ lớn capacity.
- Rehash rate tăng đột ngột sau rollout.
- Một số node dùng policy version cũ.
- KMS/pepper latency hoặc error tăng.
- Login failure tăng đồng thời với DB/replica lag.

Không gộp throttled/backend error thành password mismatch. Public response có thể generic; telemetry nội bộ cần phân loại đúng.

## 25. Load testing: thử cả tải hợp lệ và tải tấn công mô phỏng

Một benchmark đơn lẻ không cho biết hệ thống xử lý login peak thế nào.

| Kịch bản | Mục tiêu |
| --- | --- |
| Login current hash, steady load | Baseline verify throughput |
| Login legacy hash | Đo chi phí verifier cũ |
| Login có rehash | Đo verify + create + DB CAS |
| Signup burst | Đo hash creation capacity |
| Password reset campaign | Đo tải hash mới và recovery |
| Password spraying mô phỏng | Kiểm tra source/global limiter |
| Một account bị thử liên tục | Kiểm tra account budget và lockout policy |
| Nhiều account từ một nguồn | Kiểm tra source limit |
| Một tenant burst | Kiểm tra fairness |
| Cost metadata vượt bounds | Xác nhận reject trước KDF |
| KDF pool full | Queue bounded và backpressure |
| CPU throttled | p95/p99 và graceful degradation |
| Memory pressure | Không OOM khi Argon2id/scrypt concurrency cao |
| KMS chậm | Pepper failure không downgrade |
| DB primary chậm | Auth-critical read behavior |
| Pod scale-out | Tổng concurrency và policy đồng nhất |
| Pod scale-in | Worker drain và cancellation |
| Client disconnect | Slot cleanup, không rò task |
| Region failover | Consistency và KDF capacity sau chuyển vùng |

Các kết quả cần ghi:

- Request rate offered/accepted/rejected.
- Verify/hash throughput.
- CPU time per operation.
- p50/p95/p99 full login latency.
- Queue depth/wait time.
- In-flight KDF.
- RSS/working set.
- CPU throttling.
- Error/timeout rate.
- KDF policy distribution.
- Rehash/CAS outcomes.

Dùng synthetic accounts và passwords giả, không dùng credential dump production. Chạy trên môi trường được phép, có giới hạn để không gây gián đoạn hệ thống thật.

## 26. Kế hoạch rollout work factor mới

Một thay đổi KDF cost có thể làm tăng tài nguyên ngay lập tức cho signup/reset, và dần dần cho login khi hash được nâng cấp.

### Pha A — Benchmark và chuẩn bị

- Chọn target scheme/parameters.
- Benchmark trên instance classes production.
- Tính CPU/RAM budget và concurrency.
- Kiểm thử peak traffic và KDF DoS.
- Đảm bảo mọi auth nodes cần thiết verify được format mới.
- Thêm metrics và alert.

### Pha B — Create new verifiers

- Signup/password change/reset bắt đầu tạo theo target policy.
- Không cho node cũ ghi hash theo policy cũ.
- Theo dõi error rate, latency và resource pressure.
- Giữ verify legacy trong allowlist có giới hạn.

### Pha C — Rehash on successful login

- Bật canary theo tỷ lệ hoặc nhóm account phù hợp.
- Chỉ rehash sau verify thành công.
- Giới hạn rehash capacity.
- CAS update theo verifier revision.
- Theo dõi rehash success/conflict và loop.

### Pha D — Hoàn tất

- Theo dõi legacy verifier còn lại.
- Có quy trình cho tài khoản dormant.
- Sunset legacy scheme khi có recovery plan.
- Cập nhật benchmark định kỳ.
- Ghi policy version thống nhất cho tất cả nodes.

Nếu node A tạo Argon2id m=65536,t=3 và node B tạo m=32768,t=3, hai node có thể liên tục đánh dấu hash của nhau cần nâng cấp. Điều đó vừa tiêu thụ CPU vừa tạo write churn. **Verify-first, create-later** và một target policy thống nhất giúp tránh rehash loop.

## 27. Cost cao không đồng nghĩa login an toàn nếu thiếu các lớp khác

KDF cost bảo vệ chủ yếu trước offline guessing từ verifier bị lộ. Login online còn có các rủi ro:

- Password spraying.
- Credential stuffing với mật khẩu đã bị lộ.
- Phishing.
- Session theft.
- MFA fatigue hoặc recovery abuse.
- Account enumeration.
- KDF resource exhaustion.
- Stale credential reads.
- Reset-token replay.

Cần kết hợp password policy/blocklist, MFA/passkey, rate limit, abuse detection, session issuance/revocation, TLS, KDF concurrency/resource bounds, credential DB access controls và backup security.

Không dùng Argon2id cost cao để tuyên bố đã giải quyết credential stuffing. Nếu attacker biết password đúng, một lần verify vẫn thành công; MFA/risk controls mới quyết định thêm.

## 28. Những anti-pattern khi scale CPU cost

| Anti-pattern | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chọn cost chỉ dựa laptop developer | Production latency/CPU khác | Benchmark production-like hardware |
| Chỉ đo mean latency | Che p95/p99 và queue | Đo phân phối latency |
| Để mỗi request tạo thread không giới hạn | CPU/RAM exhaustion | Bounded worker pool |
| Queue vô hạn | Backlog và latency tăng liên tục | Queue cap + timeout |
| Rate limit sau KDF | Attacker vẫn tiêu tốn KDF trước khi bị chặn | Admission trước KDF |
| Chỉ limit theo account | Password spraying diện rộng | Source/global/tenant limits |
| Semaphore cục bộ được coi global | Tổng concurrency nhân theo số pods | Tính toàn cluster |
| Chỉ tính CPU, bỏ qua RAM | Argon2id/scrypt gây OOM | CPU + memory budget |
| Tăng Argon2id p để “mạnh hơn” | Có thể contention, không tăng bảo mật tuyến tính | Benchmark tuple m/t/p |
| So bcrypt cost với PBKDF2 iterations | Sai ý nghĩa tham số | So resource cost thực tế |
| Rehash mọi account đồng loạt không có password | Không thể tạo verifier từ hash cũ | Rehash on login/reset |
| Queue plaintext password để rehash sau | Credential exposure kéo dài | Không lưu password; rehash trong flow đã xác minh |
| Rehash trước khi verify | Có thể thay verifier bằng input attacker | Verify trước |
| Rehash không CAS | Ghi đè password change/reset | Compare-and-swap |
| Node dùng policy khác nhau | Rehash loop | Target policy thống nhất |
| CPU cao thì tự hạ KDF cost | Security downgrade | Admission, scale, backpressure |
| Dummy KDF cho mọi username không limit | Enumeration mitigation thành DoS | Admission trước dummy verify |
| Metadata cost không validate | Record ép KDF cấp tài nguyên lớn | Bounds trước verify |
| Fallback SHA-256 khi KDF bận | Authentication downgrade | Fail closed/throttle |
| Autoscale vô hạn theo CPU | Chi phí tăng, vẫn bị DoS | Max replicas + admission |
| Không drain KDF workers khi scale-in | Task bị cắt hoặc leak slot | Graceful drain/cancellation |
| Ghi hash vào metrics/logs | Offline guessing và data exposure | Metadata allowlist |

## 29. Bài tập tình huống

Một auth service có 8 vCPU và 4 GiB RAM mỗi pod. KDF policy hiện hành dùng Argon2id. Peak traffic là 90 login requests/second trên toàn cụm; một phần tài khoản còn bcrypt legacy. Khi login legacy thành công, service rehash sang Argon2id.

Một đợt password spraying làm login traffic tăng gấp ba trong 30 giây. p99 latency tăng, CPU throttling xuất hiện và queue KDF bắt đầu dài ra.

### Câu hỏi 1. Vì sao không thể chỉ nhìn 8 vCPU và kết luận một pod có thể xử lý bao nhiêu login?

**Gợi ý:** Cần CPU-seconds per verify, RAM per KDF, memory bandwidth, concurrency, worker pool, request mix và latency target.

### Câu hỏi 2. Vì sao rehash traffic làm tải cao hơn login current hash?

**Gợi ý:** Legacy login thường chạy một verify bcrypt rồi tạo thêm một Argon2id hash và ghi CAS. Đây là hai phép KDF cộng DB write.

### Câu hỏi 3. Nên làm gì trước khi request vào KDF queue?

**Gợi ý:** Validate input, source/global/account/tenant admission, validate stored verifier cost bounds, sau đó mới acquire KDF slot.

### Câu hỏi 4. Queue vô hạn có giúp hấp thụ burst không?

**Gợi ý:** Không. Nó chỉ làm latency và memory backlog tăng; cần bounded queue, timeout và backpressure.

### Câu hỏi 5. Có nên tự hạ Argon2id m/t khi CPU đạt 90%?

**Gợi ý:** Không. Giữ security policy, throttle traffic, giới hạn concurrency, scale capacity trong giới hạn và điều tra abuse.

### Câu hỏi 6. Semaphore 6 ở mỗi pod có nghĩa toàn cụm tối đa 6 KDF không?

**Gợi ý:** Không. Với 8 pods, tổng concurrency lý thuyết có thể lên tới 48, nếu mỗi pod có 6 slot.

### Câu hỏi 7. Có thể gửi password candidate vào queue để rehash sau khi load giảm?

**Gợi ý:** Không. Không lưu plaintext password trong durable queue. Nếu chưa rehash trong request an toàn, hoãn cho một lần xác thực thích hợp sau.

### Câu hỏi 8. Dummy KDF cho account không tồn tại có cần rate limit không?

**Gợi ý:** Có. Dummy KDF vẫn tốn CPU/RAM; admission phải diễn ra trước khi chạy.

### Câu hỏi 9. Nếu KMS/pepper unavailable, có thể verify bỏ pepper để login tiếp tục?

**Gợi ý:** Không. Fail closed, ghi backend error code và xử lý outage.

### Câu hỏi 10. Một node mới tạo hash policy khác node cũ có thể gây gì?

**Gợi ý:** Rehash loop, write churn và login không tương thích. Verify-first/create-later với target policy chung.

### Câu hỏi 11. CPU thấp nhưng memory pressure cao có thể do đâu?

**Gợi ý:** Argon2id/scrypt concurrency, memory bandwidth, allocation/GC, container limits hoặc workload khác.

### Câu hỏi 12. Sau đợt spraying, cần đánh giá chỉ số nào?

**Gợi ý:** Offered/accepted/rejected rate, source/account/global limit, KDF in-flight/queue, p95/p99, CPU/RAM, throttling, backend errors và rehash volume.

## 30. Câu hỏi tự kiểm tra

**1. Vì sao password KDF tiêu tốn CPU khi login?**  
Vì server phải thực hiện cùng phép tính có chủ đích tốn kém để kiểm tra candidate password.

**2. CPU time và wall-clock latency có giống nhau không?**  
Không. CPU time đo lượng CPU thực thi; wall time còn gồm scheduling, queue, I/O và chờ tài nguyên.

**3. Argon2id có thể bị giới hạn bởi tài nguyên nào?**  
CPU, RAM, memory bandwidth, threads và concurrency.

**4. Bcrypt cost tăng có đặc điểm gì?**  
Work lõi thường tăng gần theo lũy thừa hai khi cost tăng một đơn vị.

**5. PBKDF2 tăng chi phí chủ yếu bằng cách nào?**  
Tăng iterations với PRF cụ thể.

**6. Vì sao cần tính signup/reset vào capacity?**  
Các luồng đó cũng tạo password hash và tiêu thụ KDF resources.

**7. Vì sao queue phải có giới hạn?**  
Queue vô hạn biến overload thành backlog, latency và memory exhaustion.

**8. Rate limit nên nằm trước hay sau KDF?**  
Admission/rate limit phải chạy trước KDF để request bị chặn không tiêu tốn phép verify đắt.

**9. Semaphore cục bộ giới hạn gì?**  
Chỉ process/pod đó; tổng concurrency toàn cụm phụ thuộc số replicas.

**10. Rehash on login thường chạy bao nhiêu phép KDF?**  
Ít nhất một verify old verifier và một lần hash mới nếu cần upgrade.

**11. Có thể nâng mọi hash cũ chỉ từ encoded hash không?**  
Không. Cần password candidate đã xác minh hoặc luồng đặt password mới.

**12. Có thể hạ cost tự động khi CPU cao không?**  
Không nên; đó là security downgrade. Dùng admission, capacity, backpressure và scale.

**13. Vì sao dummy KDF cũng cần rate limit?**  
Vì username ngẫu nhiên có thể ép server thực hiện phép KDF tốn CPU/RAM.

**14. Khi nào phải validate cost metadata?**  
Trước khi gọi KDF để chặn record yêu cầu tài nguyên vượt giới hạn.

**15. Tại sao cần đo p95/p99?**  
Vì queueing và contention ảnh hưởng nhóm request chậm nhất dù mean còn thấp.

**16. Autoscaling có thay thế rate limiting không?**  
Không. Attacker có thể kích hoạt scale vô hạn; cần max replicas và admission control.

**17. Vì sao không gửi plaintext password vào background queue?**  
Nó tạo thêm nơi lưu/di chuyển secret và kéo dài thời gian exposure.

**18. CPU cost có chống credential stuffing bằng password đúng không?**  
Không đủ. Cần MFA/passkey, risk checks và session controls.

## Ghi nhớ cốt lõi

**CPU cost khi đăng nhập là một phần của security và capacity planning cùng lúc.** Argon2id/scrypt tiêu thụ cả CPU lẫn bộ nhớ; bcrypt và PBKDF2 chủ yếu tạo CPU work theo cost/iterations. Hãy benchmark **CPU-seconds, p50/p95/p99 latency, throughput, RAM, queue và concurrency** trên hạ tầng tương đương production. Giới hạn KDF bằng **bounded worker pool, queue có giới hạn, semaphore, backpressure và rate limiting trước KDF**; tính tổng tải từ login, signup, reset, password change và rehash. Không tự hạ work factor khi CPU cao, không dùng stale verifier để giảm tải, không fallback sang fast hash và không lưu plaintext password vào queue. Duy trì một target policy thống nhất, verify legacy có kiểm soát, rehash sau xác minh bằng salt mới và CAS. Kết hợp **MFA, rate limits, account/session consistency, monitoring và backup protection** để hệ thống vừa khó bị dò đoán ngoại tuyến vừa có khả năng phục vụ login an toàn khi tải tăng.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn Argon2id, scrypt, bcrypt, PBKDF2; salt và work factor.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — rate limiting, MFA, account enumeration và login flows.
- [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) — kiểm soát resource consumption và DoS.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — password spraying, credential stuffing và kiểm soát online abuse.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id, memory/time cost và parallelism.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt N/r/p và đặc tính memory-hard.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC, iterations và PRF.
- [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — API hash, verify và check_needs_rehash.
- [Python asyncio — Synchronization primitives](https://docs.python.org/3/library/asyncio-sync.html) — Semaphore và giới hạn concurrency trong async code.
- [Python concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html) — thread/process executor và worker pools.
- [Node.js Worker Threads](https://nodejs.org/api/worker_threads.html) — chạy công việc CPU-intensive ngoài event loop.
- [Node.js Don't Block the Event Loop](https://nodejs.org/en/learn/asynchronous-work/dont-block-the-event-loop) — ảnh hưởng của blocking work lên khả năng phục vụ.
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/) — quan sát latency, throughput và resource metrics.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/) — overload control, queueing và graceful degradation.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets và yêu cầu xác thực.
