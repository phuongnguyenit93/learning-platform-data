# Giới hạn tải khi upgrade tham số password hashing

## 1. Vì sao nâng tham số KDF lại có thể làm quá tải hệ thống?

Trong chương **Parameter upgrade**, bài **“Giới hạn tải khi upgrade”** tập trung vào một nghịch lý vận hành: **cấu hình password hashing mạnh hơn làm đối thủ tốn công dò đoán ngoại tuyến hơn, nhưng cũng khiến mỗi lần tạo hoặc xác minh mật khẩu trên máy chủ cần nhiều CPU, RAM hoặc thời gian hơn**.

Một hệ thống có thể đang dùng bcrypt cost thấp, PBKDF2 iterations cũ hoặc Argon2id với memory/time cost nhỏ. Khi tăng cost để cải thiện phòng thủ, nhóm kỹ thuật phải trả lời:

- Một phép verify tốn bao nhiêu CPU/RAM trên phần cứng đang triển khai?
- Khi **100–1.000 yêu cầu đăng nhập cùng tới**, có bao nhiêu phép KDF có thể chạy đồng thời?
- Một login cần **verify hash cũ và rehash theo profile mới** có gây tải đột biến không?
- Khi queue KDF đã đầy, có được phép bỏ qua hash, giảm cost tự động hoặc cấp session không?
- Làm thế nào giới hạn tải mà **không mở thêm đường đoán password**, không khóa nhầm quá nhiều người dùng và không làm mất khả năng recovery?

Bài học thuộc module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, nơi người học cần nắm cách lưu/xác minh password an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, sử dụng salt, chọn work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

**Định nghĩa ngắn:** *giới hạn tải khi upgrade* là áp dụng một **ngân sách có thể đo** cho CPU, RAM, tác vụ KDF đồng thời, thời gian chờ và tốc độ chuyển đổi credential, nhằm nâng cấu hình an toàn mà vẫn giữ được tính sẵn sàng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **chi phí một phép KDF** với **tổng chi phí khi nhiều phép chạy song song**.
2. Xác định tham số của Argon2id, scrypt, bcrypt, PBKDF2 tác động đến CPU/RAM thế nào.
3. Tính **cận trên sơ bộ cho số tác vụ KDF đồng thời** từ RAM budget và giới hạn CPU thực tế.
4. Phân biệt **verify**, **create hash**, **rehash-on-login**, **password reset** và **dummy verify** trong mô hình tải.
5. Thiết kế **bounded concurrency, bounded queue, timeout, backpressure, rate limiting** và chính sách ưu tiên.
6. Ngăn kẻ tấn công lợi dụng login/recovery endpoint để tạo **KDF denial-of-service**.
7. Giải thích những gì cần làm khi verify thành công nhưng **không đủ tài nguyên rehash ngay**.
8. Tránh các sai lầm nguy hiểm như **dynamic downgrade**, lưu plaintext để rehash qua message broker hoặc bỏ kiểm tra password khi lỗi.
9. Lập kế hoạch canary/rollout/rollback, đo p95/p99, OOM, throughput và tiến độ upgrade theo account.
10. Viết pseudocode và tiêu chí kiểm thử cho một luồng nâng cost an toàn trong môi trường nhiều node.

## 2. Nhắc lại: parameter upgrade khác algorithm migration

**Algorithm migration** đổi cách dẫn xuất password verifier, ví dụ chuyển từ hash nhanh cũ sang Argon2id. **Parameter upgrade** có thể giữ cùng thuật toán nhưng nâng profile:

| Thuật toán | Tham số chính | Ví dụ nâng cấp | Tài nguyên cần chú ý |
|---|---|---|---|
| **Argon2id** | Memory cost `m`, time cost `t`, parallelism `p`, version | Tăng `m` hoặc `t` theo benchmark | RAM, memory bandwidth, CPU, worker threads |
| **scrypt** | `N`, `r`, `p`, giới hạn maxmem của API | Điều chỉnh bộ nhớ/CPU theo chính sách | RAM của mỗi phép, CPU, native allocator |
| **bcrypt** | Cost và variant/format | Tăng cost theo lộ trình | CPU và thời gian xử lý, giới hạn input |
| **PBKDF2-HMAC** | PRF/HMAC, iterations, output length | Tăng số vòng hoặc đổi profile theo chính sách | CPU, latency, khả năng tương thích |

Không được so sánh trực tiếp `Argon2id m=65536 KiB`, `bcrypt cost=12` và `PBKDF2 600000 iterations` bằng giá trị số học. Chúng đo **những loại chi phí khác nhau** và phải được benchmark trên thư viện/phần cứng thực tế.

Các con số xuất hiện trong bài là **giả định phục vụ tính toán**, không phải khuyến nghị cố định cho mọi hệ thống. Cấu hình production phải dựa trên chính sách được phê duyệt, hướng dẫn thư viện và phép đo tải.

### 2.1. Parameter upgrade không phải đổi mật khẩu

Khi **rehash** một password đã verify thành công, mật khẩu gốc có thể **giữ nguyên**, nhưng stored hash được tạo lại với **salt mới và tham số mới**. Đây là một lần nâng verifier, không phải bằng chứng người dùng đã chọn mật khẩu khác.

Khi **password change/reset**, mật khẩu mới phải được kiểm tra policy, sàng lọc mật khẩu đã lộ khi phù hợp và tạo hash mới với salt/cost hiện hành. Thao tác này thường có chính sách session revocation khác với một lần rehash trong suốt.

### 2.2. Tham số cũ vẫn cần cho verify

Một hash tự mô tả có thể ghi lại scheme, version, salt, cost và digest. Ví dụ chuỗi PHC Argon2id hoặc định dạng bcrypt chứa thông tin cần cho phép verify. Server phải xác minh password ứng viên **bằng đúng tham số đã tạo record đó**, sau đó quyết định có cần rehash theo profile mới hay không.

**Không lấy tham số hiện hành để verify một hash cũ**, vì phép dẫn xuất có thể không khớp. Không sửa riêng trường `cost` trong chuỗi hash rồi coi verifier đã mạnh hơn.

## 3. Nguồn tải: không phải tất cả KDF đều đến từ login thành công

Một capacity plan đúng cần phân loại **mọi điểm có thể kích hoạt password KDF**:

| Luồng | Công việc KDF | Có thể bị lạm dụng thế nào? |
|---|---|---|
| Login password đúng | Verify; có thể thêm rehash khi cost cũ | Login spike; nhiều account cần migrate cùng lúc |
| Login password sai | Verify với hash có sẵn | Brute force, credential stuffing |
| Login account không tồn tại | Có thể có dummy/decoy KDF để giảm enumeration | Bot yêu cầu nhiều username ngẫu nhiên |
| Đăng ký account | Tạo hash mới sau kiểm tra input/policy | Tạo hàng loạt account |
| Đổi password | Verify password hiện tại + hash password mới | Account/session bị lạm dụng hoặc request flood |
| Reset sau recovery | Hash password mới khi token hợp lệ | Abuse recovery endpoint và issuance |
| Đổi profile tại login | Verify scheme cũ + create hash scheme mới | Đỉnh tải khi bật rollout |
| Migration khi account được kích hoạt lại | Verify/rehash hoặc yêu cầu reset | Spike theo chiến dịch hoặc sau sự cố |
| Reauth/step-up bằng password | Verify thêm một lần | Tác vụ nhạy cảm bị lặp |
| Health check hoặc synthetic test | KDF của credential giả | Nếu chạy quá dày có thể tự gây tải |

**Đừng thiết kế queue chỉ dành cho rehash** rồi quên rằng verify sai hàng loạt cũng tiêu thụ CPU/RAM. Nếu một request login có thể khởi chạy 2 phép KDF, việc đếm “số request đang xử lý” không còn tương đương “số phép KDF đồng thời”.

### 3.1. Xác minh và rehash có mức ưu tiên khác nhau

Xác minh password là bước **cần thiết** để quyết định có cho phép xác thực tiếp hay không. Rehash opportunistic là bước **nâng an toàn khi có cơ hội** và có thể tạm hoãn nếu chính sách cho phép legacy verifier vẫn hoạt động.

Nếu dùng chung một queue, rehash nặng có thể chiếm tài nguyên và làm login mới bị chậm hoặc timeout. Vì vậy nhiều hệ thống ưu tiên **bảo toàn năng lực verify trước, phân bổ phần dung lượng còn lại cho rehash**.

Tuy nhiên, nếu legacy scheme quá yếu hoặc đã đến deadline cấm sử dụng, không thể tạm hoãn vô thời hạn. Khi thiếu năng lực nâng, giải pháp có thể là **throttle rollout, tăng tài nguyên, giới hạn đăng nhập legacy hoặc yêu cầu recovery an toàn**, chứ không cấp login trái policy.

### 3.2. Không dùng stored hash làm “password ứng viên”

Dù nâng tham số, server không thể tạo `Argon2id_new(password)` từ một `bcrypt_old(password)` nếu không có password gốc. Băm thêm stored hash thành một lớp mới không tương đương nâng verifier thật và có thể giữ legacy semantics.

Rehash-on-login là lúc server vừa nhận **password ứng viên qua TLS** và đã verify thành công. Không đưa password ứng viên vào queue bền vững, log hoặc cron job chạy nhiều giờ sau để làm migration.

## 4. Chi phí một phép KDF và chi phí của nhiều phép cùng lúc

### 4.1. Chi phí theo thư viện và profile

Một benchmark cần đo ít nhất:

- **Thời gian thực thi KDF**: p50/p95/p99 trong trạng thái nhàn rỗi và khi có cạnh tranh.
- **Bộ nhớ gia tăng** của phép chạy: không chỉ tham số `m`, còn native buffers, stack, runtime.
- **Số thread/CPU** thực sự dùng mỗi phép, đặc biệt với cấu hình parallelism.
- **Memory bandwidth** và cache pressure.
- **Khác biệt verify/hash**: verify có thể có chi phí tương tự hoặc khác tùy thư viện, format và bước phụ.
- **Độ trễ queue**: khoảng thời gian yêu cầu đợi slot.
- **Khả năng hủy**: client disconnect không nhất thiết chấm dứt tác vụ native đã chạy.

Nếu một phép trên máy nhàn rỗi mất 150 ms, không thể suy rằng 20 phép song song cũng hoàn tất trong 150 ms. Cạnh tranh CPU, RAM và memory bandwidth có thể làm p99 tăng mạnh.

### 4.2. Ước lượng ngân sách RAM

Đối với một pod/instance, đặt:

```text
M_limit       = giới hạn bộ nhớ toàn pod/instance
M_baseline    = RAM ứng dụng khi không chạy KDF
M_reserve     = headroom cho GC, spike, libraries, OS và buffers
M_per_KDF     = bộ nhớ gia tăng ước lượng mỗi KDF ở profile đích

C_memory = floor(
    (M_limit - M_baseline - M_reserve) / M_per_KDF
)
```

Đây là **cận trên sơ bộ theo bộ nhớ**, không phải lời bảo đảm có thể chạy được `C_memory` phép. Muốn tìm số slot phù hợp còn phải benchmark CPU, bandwidth, request latency và hiệu ứng allocator/GC.

Giả sử một pod có giới hạn **2 GiB = 2048 MiB**, baseline **640 MiB**, headroom **384 MiB**, mỗi Argon2id verify dùng khoảng **80 MiB gia tăng** (bao gồm phần overhead ước lượng):

```text
M_available = 2048 - 640 - 384 = 1024 MiB

C_memory = floor(1024 / 80) = 12 phép đồng thời
```

Nhưng nếu pod chỉ có **2 vCPU** và benchmark cho thấy p95 latency chỉ đạt SLO khi có **3 phép KDF đồng thời**, thì **3 slot** là điểm bắt đầu thận trọng hơn 12. Giá trị thực cần đo, không lấy `min(12, vCPU)` làm quy luật cứng; loại KDF và scheduler có thể khác.

### 4.3. Từ giới hạn pod đến ngân sách toàn cluster

Nếu 10 pod đều cho phép 3 KDF đồng thời, tổng cộng có thể có **30 phép KDF** đang chạy. Nhưng các pod có thể cùng nằm trên một node, chia sẻ CPU/memory bandwidth, hoặc cùng chịu CPU quota của namespace.

Cần đo cả:

- **Per process:** số phép native/worker thread đồng thời.
- **Per pod:** bộ nhớ/cpu limit và RSS.
- **Per node:** nhiều pod tranh CPU/bandwidth.
- **Per region:** lượng yêu cầu được load balancer phân phối.
- **Toàn hệ thống:** tổng lưu lượng login, reset, rehash và attack traffic.

Một semaphore trong **một process** không phải giới hạn toàn cluster. Nếu policy cần quota toàn region, phải thiết kế admission/load shedding và số replica có kiểm soát; cơ chế phối hợp phân tán cần đủ tin cậy trước lỗi mạng.

## 5. Queueing: vì sao chỉ tăng worker không giải quyết được quá tải?

### 5.1. Nguyên lý hàng đợi

Giả sử mỗi slot KDF xử lý trung bình `μ` phép/giây và có `C` slot. Khả năng xử lý danh nghĩa xấp xỉ `C × μ` nếu bỏ qua cạnh tranh; thực tế throughput có thể thấp hơn.

Nếu tốc độ yêu cầu vào `λ` vượt khả năng phục vụ trong thời gian dài, **queue sẽ liên tục tăng**, không có cách nào giảm độ trễ bằng cách “chờ thêm một chút”. Queue dài còn giữ request context (có thể chứa plaintext password), tăng RAM và tạo rủi ro secret trong memory.

Một công thức quan sát hữu ích là **Little's law** ở trạng thái tương đối ổn định:

```text
L ≈ λ × W

L = số công việc trung bình trong hệ thống
λ = throughput trung bình của công việc đã hoàn thành/giây
W = thời gian trung bình một công việc ở trong hệ thống
```

Đây là quan hệ về hệ thống hàng đợi, **không chứng minh** rằng một SLO sẽ đạt nếu chỉ tăng queue. Khi tải gần bão hòa, tail latency có thể tăng rất nhanh và hệ thống không còn ổn định để dùng ước lượng đơn giản.

### 5.2. Bounded queue và backpressure

Một thiết kế thực tế cần tối thiểu:

- **Số slot KDF hữu hạn** theo benchmark.
- **Số job đang chờ hữu hạn**, không tích tụ request và password vô hạn.
- **Deadline chờ slot**, sau đó xử lý quá tải theo chính sách.
- **Request timeout** nhất quán giữa gateway, app, KDF worker và DB.
- **Rate limits** ở đầu vào để giảm số tác vụ tốn kém.
- **Telemetry** phân biệt queue wait, KDF runtime, DB wait và session issuance.

```mermaid
flowchart TD
    A["Login / change / reset request"]
    B["Kiểm tra input, auth state, anti-abuse"]
    C{"Có slot KDF theo budget?"}
    D["Chạy verify hoặc hash trong worker giới hạn"]
    E["Tiếp tục MFA/account/session policy"]
    F["Queue nhỏ với deadline"]
    G{"Đến hạn vẫn chưa có slot?"}
    H["Phản hồi overload an toàn, không cấp phiên"]
    A --> B --> C
    C -- "Có" --> D --> E
    C -- "Chưa" --> F --> G
    G -- "Có slot" --> D
    G -- "Hết hạn" --> H
```

Với yêu cầu vượt giới hạn, hệ thống có thể trả **429 hoặc 503** (và `Retry-After` khi phù hợp) mà không tiết lộ trạng thái tài khoản. Chọn mã và chính sách retry theo API/rate-limit semantics, không dùng một status code để khẳng định bảo mật đã được đảm bảo.

### 5.3. Admission trước khi dùng nhiều RAM

Không nên đợi KDF bắt đầu cấp phát 64–256 MiB rồi mới kiểm tra “quá tải”. Phải **giữ được slot/admission trước khi gọi thư viện KDF**. Nếu không thể giữ slot trong deadline, request phải được xử lý như overload.

Cần lưu ý nếu KDF chạy trong thread pool: hủy `Future`/promise ở ứng dụng **không nhất thiết dừng tác vụ native** đang thực thi. Vì vậy slot chỉ được giải phóng khi công việc thực tế hoàn tất, tránh bắt đầu thêm job khi một job cũ vẫn đang tiêu thụ RAM.

## 6. Thiết kế hai ngân sách: verify bắt buộc và rehash có thể trì hoãn

Một cách tổ chức hiệu quả khi nâng tham số là **tách ngân sách phục vụ login khỏi ngân sách upgrade**.

| Loại công việc | Mục tiêu | Điều kiện chạy | Khi hết slot |
|---|---|---|---|
| **Verify password** | Xác nhận ứng viên khớp credential | Sau kiểm tra input/policy và admission | Chờ giới hạn hoặc trả overload; **không bỏ verify** |
| **Tạo hash cho đăng ký/đổi/reset** | Lưu credential mới với profile hiện hành | Sau bằng chứng flow và policy cần thiết | Chờ giới hạn hoặc thất bại an toàn; **không dùng cost yếu** |
| **Rehash opportunistic** | Nâng credential sau verify thành công | Record cần nâng và vẫn đủ điều kiện | Có thể **bỏ qua cơ hội này** nếu policy cho phép legacy tạm thời |
| **Rehash bắt buộc theo deadline** | Không cho tiếp tục sử dụng legacy ngoài policy | Account legacy đủ điều kiện và còn khả năng nâng | Throttle/step-up/reset/retry theo policy; **không bypass** |
| **Synthetic/dummy verify** | Giảm sai khác quan sát user enumeration | Theo threat model và ngân sách | Không tạo kênh bypass; giới hạn abuse và timing side channel |

**Rehash nên có quota nhỏ hơn hoặc ưu tiên thấp hơn verify** nếu tải cao, nhằm tránh làm mất khả năng đăng nhập của tất cả người dùng khi triển khai profile mới.

### 6.1. Ví dụ phân chia slot

Giả định một pod đã benchmark an toàn ở mức **4 phép KDF đồng thời**. Một chính sách có thể dự trữ:

- **3 slot** cho verify và tạo password bắt buộc.
- **1 slot** cho rehash opportunistic.
- Giới hạn tổng tối đa **4**, kể cả khi nhiều request chạy song song.

Đây là **một phương án minh họa**, không phải lời khuyên số slot cố định. Nếu rehash không có request, có thể cho verify mượn slot theo scheduler phù hợp. Nếu có queue ưu tiên, cần bảo đảm tác vụ rehash không bị đói tài nguyên vô thời hạn.

### 6.2. Bảo vệ fairness

Một bot có thể liên tục gửi username/password sai; nếu verify job chiếm hết capacity, rehash của user thật sẽ không tiến triển. Ngược lại, nếu rehash chiếm hết slot, login hợp lệ bị timeout.

Biện pháp có thể kết hợp:

- Rate limiting theo IP, account, thiết bị/tín hiệu rủi ro và tenant.
- Weighted fair queuing theo loại công việc, nếu cần.
- Quota rehash riêng với giới hạn cứng tổng thể.
- Ưu tiên những credential legacy rủi ro cao hoặc gần deadline.
- Monitoring cả **login success** lẫn **rehash throughput**.

Không nên chỉ giới hạn **mỗi user**: kẻ tấn công có thể đưa hàng triệu username khác nhau để tạo dummy KDF, khiến tài nguyên chung hết sạch.

## 7. Cost upgrade làm thay đổi độ trễ như thế nào?

### 7.1. Phân rã latency

Một yêu cầu login có thể đi qua nhiều bước:

```text
T_login =
  T_gateway_admission
+ T_DB_lookup
+ T_queue_wait_legacy_verify
+ T_legacy_verify
+ T_queue_wait_new_hash            (chỉ khi rehash)
+ T_current_hash                   (chỉ khi rehash)
+ T_credential_CAS                 (chỉ khi rehash)
+ T_MFA_or_risk
+ T_session_issuance
+ T_network
```

Không phải mọi bước đều chạy tuần tự trong tất cả kiến trúc, nhưng đây là khung hữu ích để **đo từng phần**. Nếu p99 tăng, nguyên nhân có thể nằm ở **queue wait**, DB saturation hoặc sự cạnh tranh bộ nhớ chứ không nhất thiết mỗi phép KDF mới vốn quá chậm.

### 7.2. Không so tổng độ trễ login mới với benchmark một KDF

Một benchmark Argon2id chạy riêng trên máy nhàn rỗi có thể đạt 100–200 ms. Nhưng khi bật rehash trên 50% login, endpoint có thể chạy thêm KDF; cộng queue wait và DB CAS, tổng latency có thể vượt SLO.

Benchmark phải có nhiều profile:

1. Verify hash **cũ** không rehash.
2. Verify hash **mới** sau nâng.
3. Verify cũ **kèm** rehash và update CAS.
4. Password change: verify cũ + hash password mới.
5. Registration/reset: hash mới.
6. Mismatch traffic và account không tồn tại theo chính sách anti-enumeration.

**Không lấy trung bình** để che p99 và các nhóm account legacy. Nếu đa số traffic đã dùng hash mới, độ trễ trung bình đẹp có thể che nhóm ít sử dụng vẫn cần verify + rehash.

### 7.3. Timeouts là một phần của chính sách bảo mật

Thời gian chờ của gateway, app, worker và DB cần được phối hợp. Nếu gateway trả timeout rồi native KDF vẫn chạy, một đợt retry của client có thể **chồng thêm job mới lên job chưa kết thúc**, làm sụp toàn pool.

Cần kiểm tra:

- Deadline theo yêu cầu, không retry vô hạn.
- Việc cancel có thực sự dừng job hay chỉ ngừng chờ kết quả.
- Rehash/CAS có commit sau khi response timeout không; có ảnh hưởng session state không.
- Client có retry với backoff/jitter theo chính sách, không tạo retry storm.
- Số slot được giải phóng theo **hoàn tất công việc thật**, không chỉ theo HTTP disconnect.

**Nguyên tắc:** tắc nghẽn phải được **từ chối hoặc xử lý có giới hạn**, không chuyển thành việc cấp session khi chưa verify hay hạ cost đột xuất.

## 8. Lộ trình điều chỉnh tham số theo dữ liệu benchmark

### 8.1. Chọn profile mục tiêu và profile hiện hành

Một kế hoạch nâng cost cần có **định danh phiên bản ổn định**:

```yaml
# Ví dụ cấu hình KHÁI NIỆM — không phải giá trị production đề xuất.
password_kdf:
  scheme: argon2id
  current_profile: argon2id-v3
  profiles:
    argon2id-v2:
      memory_kib: 32768
      time_cost: 2
      parallelism: 1
      verify_only: true
    argon2id-v3:
      memory_kib: 65536
      time_cost: 3
      parallelism: 1
      verify_only: false
  migration:
    opportunistic_rehash_enabled: true
    rehash_max_concurrent_per_pod: 1
    global_kdf_max_concurrent_per_pod: 4
    max_wait_ms: 100
```

Mỗi con số trong ví dụ chỉ làm rõ **cách version hóa**. Một pod khác CPU/RAM, runtime hoặc nhu cầu login có thể chọn profile hoàn toàn khác. Đừng copy trực tiếp cấu hình này mà không đo.

Các bất biến quan trọng:

- Mọi hash **mới** được tạo bằng **profile hiện hành** đã phê duyệt.
- Verifier vẫn biết thông số của hash **cũ** để xác minh hợp lệ trong giai đoạn cho phép.
- Đường upgrade tạo **salt ngẫu nhiên mới** và encoded hash mới.
- Quá trình tính hash bị giới hạn bởi một scheduler resource-aware.
- Policy có thể **tắt rehash opportunistic** để cứu tải mà **không hạ cost của credential mới**.
- Không cho client tự chọn profile hoặc cost thấp hơn.

### 8.2. Quy trình benchmark đáng tin

1. **Xác định phần cứng:** loại CPU, RAM, memory limit, CPU quota, số replica, library/runtime version.
2. **Đo baseline:** CPU/RSS ở idle và dưới tải không có KDF, kết hợp throughput DB/API.
3. **Benchmark từng profile:** Argon2id/scrypt/bcrypt/PBKDF2 với salt và password test giả.
4. **Tăng concurrency từng bước:** 1, 2, 4, 8 slot hoặc giá trị phù hợp máy.
5. **Đo verify + rehash:** không chỉ phép hash độc lập.
6. **Đo tail latency:** p95/p99/p99.9 nếu traffic đủ, queue wait và timeout.
7. **Thử resource contention:** nhiều pod cùng node, CPU throttling và GC.
8. **Kiểm thử hoạt động dưới tấn công:** sai password, identifier giả, retry burst.
9. **Tính headroom:** để chịu sự biến động, thay node, deployment spike và failover.
10. **Chốt budget + SLO + rollback criteria** trước khi rollout.

**Lưu ý:** một bài benchmark trong laptop developer chỉ phù hợp kiểm thử chức năng/khảo sát sơ bộ. Không suy ra cost production từ thiết bị khác hẳn CPU, memory bandwidth và CPU quota.

### 8.3. Khả năng bảo vệ khi có hai profile

Khi nâng tham số, credential đang ở **profile cũ** vẫn có thể bị đoán ngoại tuyến với chi phí của chính profile cũ nếu DB bị lộ. Tăng cost cho những hash mới không retroactively bảo vệ mọi bản ghi cũ.

Vì vậy một rollout tốt đo cả:

- **Tỷ lệ credential đã nâng** ở account-level.
- **Số credential legacy còn được đăng nhập**.
- **Tốc độ tạo hash legacy mới** (cần về 0 sau cutover).
- **Thời hạn legacy verifier còn được chấp nhận** theo threat model.

Nếu không thể tăng tỷ lệ migrate vì tải, cần quyết định rõ **tradeoff của risk exposure và availability**, không âm thầm cho legacy tồn tại mãi.

## 9. Admission control: chặn quá tải trước khi cấp phát KDF

### 9.1. Một semaphore đơn giản chưa đủ cho production

Một semaphore giới hạn số job đang chạy là thành phần nền tảng, nhưng hệ thống thật còn cần:

- Giới hạn **queue depth và wait deadline**.
- Quota riêng cho rehash, xác minh và thao tác thay đổi credential.
- Phân biệt **reservation** trước job với **thực thi** trong worker pool.
- Bảo đảm slot chỉ được trả khi native job đã hoàn tất.
- Phân bổ trên nhiều process/pod, không chỉ một object trong memory.
- Graceful handling khi process restart, KDF timeout, DB failure.
- Giám sát số slot đang dùng, job bị reject và thời gian đợi.

Nếu API dùng framework asynchronous, không chạy CPU-heavy KDF trực tiếp trên **event loop**. Semaphore của `asyncio` hoặc Promise không làm một hàm native synchronous tự trở thành nonblocking.

### 9.2. Python minh họa giới hạn đồng thời bằng worker pool

Mã sau chỉ minh họa **chặn trước khi submit** và giữ slot cho tới khi công việc thật kết thúc. Nó dùng một hàm test giả lập, **không phải KDF/password verifier production**.

```python
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import BoundedSemaphore
import time

class KdfOverloaded(Exception):
    pass

class KdfPool:
    def __init__(self, max_running: int):
        if max_running < 1:
            raise ValueError("max_running must be positive")
        self.slots = BoundedSemaphore(max_running)
        self.executor = ThreadPoolExecutor(max_workers=max_running)

    def run(self, fn, *args, wait_for_slot=0.05, result_timeout=2.0):
        # Admission trước khi tạo Future: không để queue executor
        # tăng không giới hạn và giữ vô số secret qua args.
        if not self.slots.acquire(timeout=wait_for_slot):
            raise KdfOverloaded("KDF capacity exhausted")

        def guarded():
            try:
                return fn(*args)
            finally:
                # Slot được trả khi job THẬT kết thúc, không phải
                # khi HTTP client ngừng chờ kết quả.
                self.slots.release()

        try:
            future = self.executor.submit(guarded)
        except BaseException:
            self.slots.release()
            raise

        try:
            return future.result(timeout=result_timeout)
        except TimeoutError as exc:
            # Worker có thể VẪN ĐANG CHẠY sau timeout.
            # Không giải phóng slot lần nữa ở đây.
            raise KdfOverloaded("KDF result deadline exceeded") from exc

    def shutdown(self):
        self.executor.shutdown(wait=True)

def fake_kdf_for_test(value: str) -> str:
    time.sleep(0.01)
    return "test-result"

pool = KdfPool(max_running=2)
try:
    assert pool.run(fake_kdf_for_test, "SYNTHETIC-ONLY") == "test-result"
finally:
    pool.shutdown()
```

**Những giới hạn của ví dụ:**

- `fake_kdf_for_test` không dẫn xuất password hash thật.
- Thread pool thích hợp hay không còn phụ thuộc thư viện KDF native, cách GIL được xử lý và resource isolation; nhiều hệ thống dùng process/worker riêng.
- `result_timeout` chỉ giới hạn thời gian **caller đợi**, không bảo đảm chấm dứt native KDF. Future có thể tiếp tục sống trong pool; muốn hủy bắt buộc cần thiết kế worker/cancellation ở mức phù hợp.
- Đoạn mã không có quota theo IP/account, retry policy, queue deadline riêng, MFA, DB hay session.
- Đoạn mẫu không tách rehash và verify; production cần scheduler/quota để không cho rehash chiếm hết slot.
- Khi một Future đã được submit nhưng chưa bắt đầu, nó vẫn giữ reservation; với `max_workers=max_running` và admission một slot/job, queue nội bộ sẽ không được nạp vô hạn từ đường code này. Nhưng **những nơi khác dùng cùng executor** phải tuân thủ hợp đồng.
- Không thu password, args hoặc full traceback/locals vào error telemetry.

### 9.3. Tại sao không tự gọi `semaphore.release()` khi HTTP timeout?

Hãy tưởng tượng 4 native KDF đang chạy, client đầu tiên timeout. Nếu API tự trả slot ngay lập tức, một request mới chiếm slot “rảnh” và bắt đầu KDF thứ 5, dù job đầu vẫn dùng RAM/CPU. Khi lặp lại với nhiều client disconnect, **giới hạn 4 trở thành vô hiệu**.

Chỉ hoàn trả slot khi công việc thực sự dừng hoặc đã hoàn tất. Nếu cần kill job native, phải có worker isolation, cleanup, timeout và kiểm tra đúng tính nhất quán của trạng thái credential.

## 10. Rehash-on-login có quota riêng và có thể hoãn an toàn

### 10.1. Luồng đúng

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Auth service
    participant S as KDF scheduler
    participant V as KDF worker
    participant DB as Credential DB
    C->>A: Password candidate qua TLS
    A->>DB: Đọc hash + cost/version
    DB-->>A: Credential version cũ
    A->>S: Reserve verify slot
    S->>V: Verify theo salt/cost đã lưu
    V-->>S: MATCH/MISMATCH
    S-->>A: Verify outcome
    alt Không khớp
        A-->>C: Authentication failed
    else Khớp, đủ account/MFA policy
        A->>A: Kiểm tra needs_rehash
        alt Có rehash quota
            A->>S: Reserve rehash slot
            S->>V: Hash candidate với cost mới + salt mới
            V-->>S: Encoded hash mới
            S-->>A: Kết quả
            A->>DB: CAS update bằng credential_version
            DB-->>A: Updated hoặc conflict
        else Không đủ quota, policy cho phép hoãn
            A->>A: Ghi metric MIGRATION_DEFERRED không chứa secret
        end
        A-->>C: Session chỉ khi auth policy đạt
    end
```

Sơ đồ minh họa một quyết định **đã xác minh đầy đủ**. Trong sản phẩm thật, cần thiết kế cách kiểm tra MFA, account status, auth epoch, transaction và session issuance trước khi cho phép login. **Rehash không thay thế việc xác minh mọi yếu tố bắt buộc**.

### 10.2. Pseudocode scheduler cho upgrade

```text
function try_rehash_after_successful_verify(record, plaintext_candidate):
    require password_verified_against(record)
    require account_auth_policy_satisfied()

    if not needs_rehash(record):
        return ALREADY_CURRENT

    if not migration_policy.allows_temporary_legacy(record):
        return UPGRADE_MANDATORY_OR_RESET_REQUIRED

    reservation = kdf_scheduler.try_reserve(
        job_type=REHASH,
        profile=current_profile,
        max_wait=short_deadline
    )
    if reservation == NO_CAPACITY:
        increment_metric("REHASH_DEFERRED_CAPACITY")
        return DEFERRED

    try:
        new_hash = KDF.hash(plaintext_candidate, fresh_random_salt,
                            current_profile)
        outcome = credential_store.compare_and_swap(
            user_id=record.user_id,
            expected_credential_version=record.version,
            new_hash=new_hash,
            new_profile=current_profile
        )
        if outcome == CONFLICT:
            reload_account_and_credential_state()
            # Không ghi đè mật khẩu đã đổi đồng thời.
        return outcome
    finally:
        reservation.release_only_after_real_job_finished()
```

Pseudocode này thể hiện **nguyên tắc**, không phải một API mật mã chạy được: các kiểu, transaction và resource budget phải được triển khai cụ thể. Trong giai đoạn **mandatory upgrade**, xử lý khi thiếu quota không được mặc nhiên trả DEFERRED rồi cấp login ngoài chính sách; cần retry/step-up/reset có kiểm soát.

### 10.3. Tại sao không để worker nền rehash khi người dùng đã rời trang?

Nếu password chỉ hiện diện trong request đăng nhập, gửi plaintext vào message broker hoặc database để worker xử lý sau là một **đường rò rỉ mới**. Hàng đợi bền vững có backup, log, retry, DLQ, quyền đọc và retention; bí mật có thể bị sao chép nhiều lần.

Các phương án an toàn hơn:

1. Rehash **trong request có reservation** và commit CAS.
2. Nếu không có quota, **hoãn tới lần verify hợp lệ tiếp theo** khi policy cho phép.
3. Với record quá yếu hoặc có incident, chuyển sang **RESET_REQUIRED** và một flow recovery đã xác minh.
4. Nếu thực sự tách process, dữ liệu phải đi qua kênh ngắn hạn có bảo vệ, lifetime nhỏ và scheduler theo tài nguyên; **không biến raw password thành dữ liệu bền vững**.

### 10.4. Rehash thành công không đồng nghĩa password mạnh

Một mật khẩu phổ biến đã bị lộ vẫn có thể được rehash với Argon2id cost cao. KDF nâng chi phí đoán ngoại tuyến, nhưng không ngăn người đã biết plaintext đăng nhập. Khi có tín hiệu password bị lộ, cần chính sách **đổi password/step-up/MFA/passkey**, không coi `rehash_success` là sự cố đã được xử lý hoàn toàn.

## 11. Race condition khi upgrade và password change

### 11.1. Ví dụ ghi đè password mới

Giả sử account có credential version `v5`:

1. Request A verify password cũ thành công, bắt đầu rehash cost mới.
2. Request B đổi password và cập nhật hash mới lên `v6`.
3. Request A hoàn tất sau, ghi thẳng `UPDATE ... WHERE user_id=...`.
4. Password cũ **bị ghi trở lại** và password mới mất hiệu lực.

Vì rehash có thể mất nhiều thời gian hơn verify, nâng cost có thể **tăng cửa sổ race** nếu thiết kế DB thiếu kiểm soát.

### 11.2. Compare-and-swap (CAS)

```sql
-- SQL minh họa. Các giá trị :... là parameterized bindings.
UPDATE account_credentials
SET encoded_hash = :new_hash,
    scheme = :new_scheme,
    profile_version = :new_profile_version,
    credential_version = credential_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND credential_version = :expected_credential_version
  AND credential_state = 'ACTIVE';
```

**Kiểm tra số dòng được cập nhật**. Nếu 0, có thể account đã đổi password, bị khóa, chuyển passkey-only hoặc một request khác đã rehash. Không chạy lại `UPDATE` không điều kiện chỉ để “bảo đảm thành công”.

CAS là một biện pháp chống lost update. Một hệ thống nhiều kho DB có thể cần transaction/locking và auth epoch tách biệt; không giả định một câu SQL đơn lẻ giải quyết mọi yếu tố xác thực.

### 11.3. Credential version và auth epoch

- **Credential version** giúp phân biệt record đã được thay giữa lúc verify, rehash hoặc password change.
- **Auth epoch/session version** dùng để kiểm soát hiệu lực token/session nếu chính sách yêu cầu thu hồi sau password change, recovery hoặc incident.

Rehash cùng password **không tự động** có nghĩa phải logout mọi session. Nếu mỗi lần upgrade tăng auth epoch vô điều kiện, người dùng có thể bị logout hàng loạt khi rollout. Ngược lại, password change cần revocation theo policy, không được bị lược bỏ chỉ vì có CAS thành công.

### 11.4. Kết quả CAS conflict có thể cần kiểm tra lại trước khi cấp phiên

Nếu record đã đổi **do password change hoặc account bị vô hiệu** trong lúc login đang chạy, session issuance không thể mặc định dùng kết quả verify trên credential cũ. Backend phải tải lại account/credential state, đánh giá version/epoch và chính sách đăng nhập.

Cần phân biệt conflict giữa **hai lần rehash cùng password** (có thể an toàn để tiếp tục sau kiểm tra) với **password change/recovery/revocation** (có thể phải yêu cầu xác minh lại).

## 12. Chống KDF denial-of-service trong giai đoạn upgrade

### 12.1. Tấn công không cần biết mật khẩu

Đối thủ không cần password đúng để làm Auth service tốn nhiều CPU:

- Gửi hàng loạt password sai tới account có verifier KDF đắt.
- Thử username không tồn tại nếu server chạy dummy KDF cho mỗi lần.
- Flood endpoint đăng ký hoặc reset, để server tạo KDF mới.
- Tạo nhiều account với profile cũ rồi khiến server rehash qua các lần login hợp lệ nếu kiểm soát được tài khoản.
- Lạm dụng retry/client reconnect để tạo nhiều KDF cùng lúc.

Vì vậy **rate limiting chỉ sau khi verify** đã quá muộn đối với nhiều yêu cầu. Cần admission/anti-abuse **trước công việc tốn kém**, nhưng tránh biến kiểm tra account existence thành một kênh user enumeration.

### 12.2. Chiến lược phòng thủ nhiều tầng

1. **Edge/gateway limits** theo nguồn với IP reputation và các yếu tố phù hợp.
2. **Per-account/identifier throttling** nhưng không để attacker khóa hàng loạt account nạn nhân.
3. **Global KDF budget** theo pod và khả năng hạ tầng.
4. **Bounded wait/queue** để không giữ request/secret vô hạn.
5. **Risk-based challenge/step-up** khi có dấu hiệu abuse.
6. **Account eligibility** trước khi cấp session; không bỏ qua MFA.
7. **Dummy verification** được thiết kế theo threat model chống enumeration, có cùng ngân sách để không thành cửa DoS.
8. **Observability** về request rate, overload, cost profile, queue depth và p99.
9. **Recovery/rate-limit reset** cho người dùng bị false positive, không tạo đường bypass password.

### 12.3. Bẫy “hash giả để làm đều thời gian”

Một giải pháp chống user enumeration có thể chạy dummy password KDF cho account không tồn tại. Điều này giảm một số khác biệt timing nhưng cũng khiến kẻ tấn công gọi bất kỳ username nào để đốt tài nguyên.

Giải pháp cần kết hợp **rate limiting, admission, phân loại lỗi, thông báo không tiết lộ account và kiểm thử timing**, không chỉ thêm một dummy Argon2id cực đắt cho mọi yêu cầu không tồn tại.

### 12.4. Malformed hash có thể kích hoạt tài nguyên vượt budget

Nếu stored hash hoặc metadata có các tham số `m`, `t`, iterations hoặc `N` quá lớn, một verifier thiếu giới hạn có thể cấp phát vượt RAM hoặc chạy quá lâu. Cần **whitelist scheme, version, cost bounds, salt/digest length và format** trước khi gọi KDF.

Không được “sửa” record hỏng bằng cách tùy tiện cắt cost rồi verify, vì kết quả sẽ không còn tương ứng với stored verifier. Với record bất hợp lệ, fail an toàn, ghi lỗi kỹ thuật không có secret và kích hoạt quy trình sửa/recovery nếu cần.

## 13. Degraded mode: cái gì có thể tắt và cái gì không?

Khi rollout profile mới gặp quá tải, hệ thống cần các **công tắc vận hành** đã được thiết kế trước:

| Hành động khi quá tải | Có thể thực hiện? | Điều kiện |
|---|---|---|
| Tạm **tắt rehash opportunistic** | Có thể | Policy vẫn cho legacy verify tạm thời, có hạn và giám sát |
| Giảm phần trăm cohort upgrade | Có thể | Không phát sinh thêm hash yếu cho credential mới |
| Tăng replica/kdf worker hoặc tối ưu admission | Có thể | Đo CPU/RAM node và tác động chia sẻ |
| Trả 429/503 với retry có giới hạn | Có thể | Không tạo enumeration và không cấp session khi chưa verify |
| Chuyển account legacy quá yếu sang RESET_REQUIRED | Có thể | Có recovery đủ mạnh và thông báo hợp lý |
| Dùng **profile KDF yếu hơn** cho password mới khi CPU cao | **Không** | Đây là dynamic downgrade làm yếu credential |
| Bỏ qua password verification nếu queue dài | **Không** | Cho phép truy cập trái phép |
| Coi KDF timeout là password khớp | **Không** | Fail-open nghiêm trọng |
| Lưu password plaintext vào DB/broker để rehash sau | **Không** | Tạo kho bí mật mới |
| Tăng queue vô hạn để “không từ chối ai” | **Không** | Tăng latency, RAM và rủi ro sập dịch vụ |
| Đổi cost stored hash trong DB mà không rehash | **Không** | Verifier không còn đúng với password |

### 13.1. Fail closed và tính sẵn sàng

“Fail closed” đối với xác thực nghĩa là **không cấp quyền khi chưa xác minh đủ**. Điều này không có nghĩa phải vô hiệu mọi đường recovery hoặc giữ thông báo lỗi mơ hồ mãi. Thiết kế tốt có lựa chọn retry, queue deadline, thông báo sự cố và kênh hỗ trợ được bảo vệ.

Với **rehash tùy cơ hội**, tạm hoãn nâng cost khi có tải có thể là quyết định hợp lý **nếu legacy vẫn được policy cho phép**. Nhưng cần ghi nhận `DEFERRED`, đặt deadline xử lý và bảo đảm không biến “tạm thời” thành ngoại lệ vô hạn.

### 13.2. Không rollback bằng cách hạ credential đã nâng

Nếu có sự cố hạ tầng, rollback phần mềm phải vẫn **verify được hash mới**; không ghi lại password hash cost thấp để tương thích. Với ứng dụng nhiều phiên bản, cần đảm bảo parser/verifier của node cũ đã hỗ trợ profile mới **trước khi rollout nâng hash**.

Nếu không thể bảo đảm compatibility, phải trì hoãn nâng hoặc deploy lớp hỗ trợ forward compatibility; không dùng mật khẩu nguyên văn hay stored hash cũ làm đường vòng.

## 14. Đặc thù của từng thuật toán khi giới hạn tải

### 14.1. Argon2id

- `m` thường biểu diễn lượng bộ nhớ trong KiB ở nhiều API, nhưng cần kiểm tra tài liệu thư viện; RSS thực tế có overhead.
- `t` điều chỉnh số lượt xử lý, ảnh hưởng thời gian/CPU và bandwidth.
- `p` có thể ảnh hưởng cách sử dụng lane/thread, tùy implementation, nên benchmark cả CPU và memory.
- Số phép song song nhân với memory per operation có thể gây OOM.
- Không tự động thay `m/t/p` theo tải hệ thống để tạo hash mới; profile phải ổn định và có version.

### 14.2. scrypt

- `N` là một tham số chi phí, còn `r` và `p` ảnh hưởng công việc/bộ nhớ theo đặc tính thuật toán.
- Bộ nhớ thường liên quan tới `N` và `r`; công thức ước lượng quen thuộc phụ thuộc implementation và overhead, không chỉ tham số `p`.
- API có thể đặt `maxmem`, giới hạn một phép, nhưng **không thay global concurrency limit**.
- Tăng `N` đột ngột có thể làm latency và RAM vượt trần của pod.

### 14.3. bcrypt

- Cost thể hiện logarit công việc; **tăng cost một đơn vị thường làm công việc xấp xỉ gấp đôi** trong mô hình bcrypt cơ bản.
- Bài toán chủ yếu là CPU và thời gian; không có memory-hardness như Argon2id/scrypt.
- Kiểm tra legacy input limit, thường liên quan **72 byte**, tránh cắt ngầm khi nâng thư viện.
- Cần đo mức cạnh tranh giữa job bcrypt và các tác vụ khác.

### 14.4. PBKDF2

- Số iterations ảnh hưởng gần tuyến tính tới số phép PRF/HMAC, nhưng tổng latency còn tùy implementation/hardware.
- PBKDF2 thường chủ yếu tiêu thụ CPU, nên giới hạn concurrency và CPU quotas quan trọng.
- Cần lưu rõ PRF, iteration count, salt, digest length và profile/version.
- Nếu có yêu cầu chính sách/tuân thủ riêng, benchmark profile được phê duyệt thay vì tự thay thuật toán không được hỗ trợ.

### 14.5. Không có một policy load-limit cho mọi KDF

Một hệ thống đang migrate có thể chạy **bcrypt verify và Argon2id rehash** trong cùng request. Với tài khoản khác, nó chỉ chạy **Argon2id verify**. Vì mỗi nhóm có chi phí khác nhau, cần theo dõi **profile-specific concurrency/memory demand** và tải toàn máy, không chỉ đếm số HTTP request.

Đặc biệt nếu hỗ trợ profile legacy chi phí rất lớn hoặc bị lỗi format, cần **giới hạn tham số đọc từ stored hash** để tránh một record bất thường chiếm toàn bộ worker pool.

## 15. Load test: mô phỏng cả tải thật lẫn tải tấn công

### 15.1. Không load test chỉ bằng password đúng

Một benchmark “100 login thành công/giây” có thể bỏ qua:

- Password sai và identifier không tồn tại.
- MFA flow hoặc account bị khóa.
- Lượt login cần rehash từ profile cũ.
- Đăng ký/reset/đổi password.
- Retry storm khi gateway timeout.
- Spike theo giờ hoặc rollout toàn bộ client.
- Một node/region bị lỗi và traffic bị đẩy sang nơi khác.

Cần xây **workload mix** dựa trên số liệu có thể công bố nội bộ, nhưng dùng credential **synthetic** và môi trường được phê duyệt.

### 15.2. Bảng kịch bản kiểm thử

| Kịch bản | Điều cần xác minh |
|---|---|
| Verify profile hiện hành dưới tải ổn định | p95/p99 và CPU/RAM trong SLO |
| 30–50% login cần rehash (giả định) | Rehash quota không làm nghẽn verify |
| Mismatch/username không tồn tại tăng đột biến | Anti-abuse và dummy-KDF budget không gây OOM |
| Đăng ký/reset đồng thời với login | Hash mới theo profile hiện hành, có admission |
| KDF queue đầy | Từ chối an toàn 429/503; không có session bypass |
| Client disconnect/timeout | Native job được tính tới khi thực sự hoàn tất |
| Một pod chết/region failover | Các pod còn lại không vượt resource headroom |
| Password change và login rehash race | CAS ngăn password cũ ghi đè mới |
| Credential record có cost quá lớn | Parser từ chối trước khi cấp phát KDF |
| Node cũ trong lúc rolling deploy | Vẫn đọc được profile hash mới |
| Rehash tạm dừng do quá tải | Login hợp lệ hoạt động theo policy, metric DEFERRED tăng đúng |
| Tất cả job rehash bị dồn quá lâu | Có deadline và kế hoạch giải quyết legacy |
| Đường reset khi KDF quá tải | Không hạ cost và không cấp credential lỗi |
| APM/crash reporter | Không lưu password, token, full hash hoặc stack locals |

### 15.3. SLO và guardrails

Một tổ chức có thể đặt các guardrail đo được cho:

- Tỷ lệ login hợp lệ thành công.
- p95/p99 end-to-end và riêng KDF queue wait.
- KDF job reject/timeout theo loại công việc.
- Memory RSS/working set và OOM count.
- CPU saturation/steal time, memory bandwidth nếu đo được.
- Rehash throughput và số credential legacy còn lại.
- Kết quả CSRF/rate limiting/anti-enumeration, false positives.
- Không có secret trong log/APM/crash reports.

Không đưa ra ngưỡng % hoặc ms chung cho mọi ứng dụng. Guardrails phải dựa trên workload, mức bảo đảm, yêu cầu trải nghiệm và khả năng hạ tầng đã được phê duyệt.

## 16. Rollout nâng tham số: tăng cost theo giai đoạn, không tạo đỉnh tải đồng loạt

```mermaid
flowchart TD
    A["Kiểm kê profile cũ và traffic KDF"]
    B["Benchmark profile mục tiêu"]
    C["Chốt slot/queue/deadline/SLO/rollback"]
    D["Deploy verifier đọc được profile mới tới mọi node"]
    E["Bật tạo hash mới theo profile đích"]
    F["Canary rehash-on-login quota nhỏ"]
    G["Đo RAM/CPU, p99, login success, upgrade"]
    H{"Guardrails đạt?"}
    I["Giảm/đóng rehash opportunistic; điều tra"]
    J["Mở rộng cohort có kiểm soát"]
    K["Xử lý dormant account và deadline legacy"]
    L["Đóng profile cũ sau khi xác nhận trạng thái"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -- "Chưa" --> I --> C
    H -- "Đạt" --> J --> K --> L
```

### 16.1. Giai đoạn chuẩn bị

Trước rollout, đội phát triển cần:

1. Kiểm kê tỷ lệ credential theo **scheme, profile, cost, version** mà không xuất full hash.
2. Tách nhóm login normal, login cần rehash, signup/reset/change, dummy verify.
3. Chốt target profile phù hợp policy và capacity plan.
4. Test việc đọc hash mới trên **mọi phiên bản server** còn được deploy.
5. Đưa scheduler, rate limits và bounded queue vào production **trước** khi bật profile đắt hơn.
6. Kiểm tra account enumeration, lỗi KDF và xử lý outage không tạo bypass.
7. Thiết lập dashboard cho cả security, SRE và product.
8. Có rollback policy không yêu cầu hạ cấp hash đã nâng.

### 16.2. Canary theo cohort thay vì “migrate tất cả lúc nửa đêm”

Nếu server bật rehash đồng loạt, rất nhiều tài khoản có profile cũ có thể login trong cùng một khoảng thời gian sau deploy, tạo thêm công việc KDF ngay khi hệ thống đang có tải rollout.

Một canary tốt:

- Áp dụng rehash cho tỷ lệ account/tenant nhỏ có điều kiện và ổn định.
- **Giữ quota rehash** riêng với tài nguyên xác minh bắt buộc.
- Quan sát ít nhất một số chu kỳ tải đại diện, không chỉ vài phút nhàn rỗi.
- Đo retry, login timeout, error tại account legacy.
- Mở rộng khi guardrails đạt; giảm quota khi vượt giới hạn.

Không phải mọi nhóm account đều có cùng rủi ro. Có thể ưu tiên credential legacy yếu hoặc account nhạy cảm, nhưng không được đưa phần lớn tài khoản đặc quyền vào một thử nghiệm chưa đủ kiểm chứng.

### 16.3. Triển khai nhiều vùng và rolling upgrades

Nếu server cũ **không biết profile mới**, login với hash đã nâng có thể thất bại sau một lần load balancing sang node cũ. Vì vậy thứ tự an toàn thường là:

1. Deploy code có khả năng **verify profile mới** trên tất cả node.
2. Xác minh compatibility bằng synthetic credential.
3. Sau đó mới bật **tạo hash profile mới** và rehash-on-login.
4. Duy trì parser/verifier tương thích trong cửa sổ rollback.
5. Kiểm tra feature flags và policy theo từng region.

Cần đánh giá failover: khi một region chết, lượng login được dồn sang region còn lại có thể khiến số job KDF vượt ngân sách, dù bình thường mỗi region đều đạt benchmark.

### 16.4. Xác định đường quay lui an toàn

Khi p99/OOM vượt guardrails, rollback có thể là:

- Tạm dừng rehash-on-login và giữ verify theo stored profile đã được chấp nhận.
- Giảm phần trăm rollout hoặc quota rehash.
- Tăng capacity có kiểm soát nếu benchmark và ngân sách cho phép.
- Sửa parser, worker scheduler, queue hoặc framework.
- Yêu cầu người dùng legacy rủi ro cao đi qua recovery nếu không còn cho phép verifier cũ.

**Rollback không phải:** ghi lại hash mới thành bcrypt cost thấp hoặc cho phép KDF timeout trả true. Hash mới đã tạo phải tiếp tục được xác minh theo chính tham số được lưu, kể cả khi một phần rollout bị tạm dừng.

## 17. Quan sát hệ thống: tách KPI an toàn khỏi KPI vận hành

### 17.1. Những chỉ số cần có

| Chỉ số | Nguồn đo | Cần dùng thế nào? |
|---|---|---|
| `kdf_running` theo profile và loại job | Worker scheduler | Xem có vượt slot và tài nguyên không |
| `kdf_queue_depth` | Bounded queue | Phát hiện backlog và attack spike |
| `kdf_wait_seconds` p95/p99 | Scheduler | Đo thời gian đợi slot, không lẫn với KDF runtime |
| `kdf_runtime_seconds` p50/p95/p99 | KDF worker | Benchmark thực tế dưới concurrency |
| `rehash_deferred_total` | Migration service | Xem backlog nâng cost và nguyên nhân |
| `rehash_cas_conflict_total` | Credential DB | Phát hiện race giữa rehash, password change và session changes |
| `login_result_total` | Auth service | Phân biệt mismatch, overload, internal error, policy/step-up |
| `resource_rss_bytes` / CPU throttling | Pod/node | Đo memory/cpu thực, không chỉ tham số `m` |
| `oom_events_total` | Runtime/container | Một OOM có thể là lỗi nghiêm trọng và nguy cơ sinh dump |
| `legacy_credential_remaining` | Aggregate credential metadata | Đo hiệu quả upgrade theo account thực |
| `new_hash_profile_total` | Credential create path | Chứng minh không còn tạo hash bằng profile yếu |
| `token_revocation_checks` | Resource server | Khi change/recovery, xác nhận revocation policy hoạt động |

**Không lưu password ứng viên, full encoded hash, salt/digest, token, OTP hoặc pepper trong metric tag.** Những dữ liệu high-cardinality và nhạy cảm vừa tốn chi phí vừa tạo đường rò rỉ mới.

### 17.2. Mẫu số của tỷ lệ upgrade

Nếu đo:

```text
rehash_success_rate =
  số credential CAS update thành công
  -----------------------------------
  số cơ hội rehash hợp lệ đã có reservation
```

thì tỷ lệ này không phản ánh những cơ hội bị bỏ qua vì thiếu quota. Cần đo thêm:

```text
rehash_admission_rate =
  số cơ hội rehash được nhận vào scheduler
  --------------------------------------
  tổng cơ hội rehash hợp lệ
```

và:

```text
current_profile_coverage =
  số account có credential profile hiện hành
  ------------------------------------------
  tổng account được phép đăng nhập bằng password
```

Các mẫu số khác nhau trả lời **câu hỏi khác nhau**. Một account có thể login hàng nghìn lần; không được dùng số lượt login profile mới làm tỷ lệ account đã nâng.

### 17.3. Tách queue wait, runtime và toàn request

Giả sử độ trễ login p99 tăng từ 500 ms lên 1.800 ms. Điều đó có thể vì:

- KDF profile đắt hơn.
- Queue đợi slot lâu hơn.
- DB CAS hoặc credential read chậm.
- CPU throttling sau scale down.
- Bật thêm MFA/risk check.
- Retry burst từ client.
- Runtime GC hoặc contention native.

Đừng tự kết luận “Argon2id không phù hợp” chỉ từ end-to-end latency. Đo các thành phần riêng và định vị bottleneck trước khi đổi profile hoặc capacity.

### 17.4. Dashboard cần phân biệt sự cố security và availability

Mục tiêu giảm hash legacy không được làm lu mờ:

- Tỷ lệ login hợp lệ hoàn tất.
- False-positive throttling/lockout.
- Khả năng recovery khi tài khoản không thể migrate.
- Kết quả MFA/step-up.
- Lạm dụng login/recovery.
- Thời gian xảy ra OOM hoặc crash, nhất là vì core dump có thể chứa secret.

Nếu một đợt rollout nâng được 90% hash nhưng khiến 20% người dùng hợp lệ không đăng nhập được, kế hoạch vẫn **chưa thành công về vận hành**.

## 18. Chính sách với tài khoản ít hoạt động và legacy tồn tại quá lâu

Rehash-on-login chỉ có cơ hội khi người dùng **cung cấp password thật và verify thành công**. Tài khoản không hoạt động nhiều tháng có thể giữ hash cost cũ vô thời hạn nếu hệ thống chỉ chờ login.

### 18.1. Ba hướng xử lý

1. **Giữ legacy tạm thời có deadline:** cho verify profile cũ trong khoảng được phê duyệt, dùng quota rehash khi login. Theo dõi risk và số record còn lại.
2. **Chuyển sang RESET_REQUIRED:** nếu scheme quá yếu, rủi ro cao hoặc đã hết deadline, không tiếp tục login bằng verifier cũ; dùng recovery đủ mạnh để đặt password mới.
3. **Disable password authentication** với account đã chuyển sang passkey/SSO mà policy/recovery bảo đảm không cần password fallback.

Không nên chạy một batch job tạo hash từ **stored hash cũ** rồi gọi đó là upgrade hoàn toàn. Password KDF là một chiều; backend không thể lấy password gốc từ hash chuẩn.

### 18.2. Khi có bằng chứng DB đã bị lộ

Nếu đối thủ có một snapshot hash **trước upgrade**, rehash bản ghi hiện tại không xóa snapshot ở phía đối thủ. Người đó vẫn có thể dò đoán password cũ, sau đó thử đăng nhập nếu password vẫn dùng được.

Vì vậy với incident, có thể cần **forced password change, MFA/passkey, session revocation và thông báo** theo threat model, không chỉ nâng tham số. Nếu mở quá nhiều slot KDF để chạy migration nhanh ngay sau incident, hệ thống có thể tự gây OOM; kết hợp kế hoạch bảo vệ tài khoản và capacity management.

### 18.3. Deadline cho legacy cần cân nhắc trải nghiệm

Account dormant có thể là người dùng hợp lệ ít truy cập. Một quy tắc “ngày mai tất cả phải reset” có thể gây tải lớn cho email recovery/helpdesk và tạo đường social engineering nếu hỗ trợ xử lý quá dễ.

Nên phân nhóm theo rủi ro, thông báo hợp lý, kiểm thử kênh recovery và đo support demand. Nhưng không vì lo support mà giữ một verifier đã bị cấm mãi mãi.

## 19. Case study: tăng Argon2id cost gây OOM khi rehash dồn dập

Một ứng dụng giả định có:

- 800.000 tài khoản, phần lớn password hash dùng profile Argon2id cũ.
- Auth service chạy **6 pod**, mỗi pod giới hạn **2 GiB RAM**.
- Baseline khoảng **700 MiB/pod** khi không chạy KDF.
- Profile mới dùng bộ nhớ lớn hơn profile cũ và kéo dài thời gian xử lý.
- Mỗi pod để mặc định tối đa **20 worker KDF** và không có quota riêng cho rehash.
- Bật `needs_rehash` cho toàn bộ account ngay sau deploy.
- Client thường retry login khi đợi quá lâu; gateway timeout ngắn hơn thời gian rehash.
- Crash collector được cấu hình tự thu heap/core dump để debug OOM.

### 19.1. Vì sao lỗi xảy ra?

Ở thời điểm nhiều user login, một request có thể cần **verify profile cũ + hash profile mới**. Nếu 20 worker cùng thực hiện profile mới, tổng RAM cho KDF có thể vượt hạn mức còn lại sau baseline và overhead.

Khi CPU/memory bandwidth nghẽn, thời gian mỗi KDF tăng. Gateway timeout khiến client retry, nhưng những job native đang chạy có thể vẫn chưa dừng. Điều này tạo **vòng lặp tải tăng → timeout → retry → tải tăng**.

Cùng lúc, core dump/heap snapshot nếu được thu từ Auth service có thể chứa raw password, token hoặc key material. Bảo vệ password trong DB bằng Argon2id **không ngăn việc lộ secret đang nằm trong RAM**.

### 19.2. Kế hoạch khắc phục

1. **Tạm dừng rehash opportunistic** nếu policy vẫn cho legacy trong khoảng có kiểm soát; không hạ cost credential mới.
2. Đánh giá RAM limit, baseline, native memory và memory overhead thực.
3. Benchmark số phép Argon2id đồng thời an toàn, từ nhỏ tăng dần; không giữ mặc định 20 worker.
4. Đưa **scheduler admission** trước KDF, queue nhỏ và deadline rõ ràng.
5. Tách quota rehash khỏi verify, ưu tiên tính sẵn sàng đăng nhập hợp lệ.
6. Điều chỉnh gateway/client retry tránh storm; hiểu cancellation của native job.
7. Giới hạn attack traffic và dummy KDF với cùng budget.
8. Tắt/hạn chế **automatic raw memory dumps** trên Auth service hoặc đưa vào quy trình ngoại lệ được kiểm soát.
9. Bật lại rollout theo cohort, đo p95/p99 queue wait, KDF runtime, OOM và rehash throughput.
10. Xử lý account dormant/high-risk theo deadline, có kế hoạch recovery.
11. Kiểm tra CAS chống rehash ghi đè password vừa đổi.
12. Chứng minh stored hash mới vẫn verify được ở tất cả node và sau rollback.

### 19.3. Cách kết luận đúng

Không nên kết luận “Argon2id quá chậm nên chuyển về SHA-256” hoặc “chỉ cần thêm RAM sẽ giải quyết hoàn toàn”. Tình huống này chủ yếu bộc lộ **cấu hình đồng thời, headroom, timeouts và rollout** chưa phù hợp.

Bài học là **KDF mạnh cần điều khiển tải mạnh tương ứng**. Một profile đúng cryptography có thể thất bại về availability nếu triển khai sai scheduler.

## 20. Các nhầm lẫn thường gặp

| Nhầm lẫn | Điều đúng |
|---|---|
| “Tăng work factor chỉ ảnh hưởng đối thủ” | Server cũng phải trả chi phí khi verify/hash |
| “Một Argon2id dùng 64 MiB thì pod 2 GiB chạy được 32 KDF” | Còn baseline, headroom, native buffers, CPU/bandwidth và quota |
| “Cứ tăng worker là xử lý nhanh hơn” | Có thể tăng contention, RSS, OOM và p99 |
| “Semaphore không cần queue/deadline” | Queue vô hạn giữ request/secret và tăng latency |
| “HTTP timeout làm native KDF ngừng” | Job có thể tiếp tục, slot chỉ trả khi công việc thật kết thúc |
| “Rehash và verify có cùng mức ưu tiên” | Verify là điều kiện bắt buộc; rehash có thể là tác vụ nâng cấp tùy cơ hội |
| “Không đủ quota thì bỏ qua kiểm tra password” | Fail-open xác thực nghiêm trọng |
| “Tải cao thì giảm cost KDF mới tạm thời” | Tạo credential yếu do dynamic downgrade |
| “Rehash thất bại thì lưu plaintext để làm sau” | Tạo kho credential dễ lộ |
| “Một lần login luôn chỉ chạy một KDF” | Verify + rehash có thể chạy hai KDF và thêm CAS |
| “Dummy hash cho mọi account không tồn tại không tốn tài nguyên” | Có thể bị abuse để gây KDF DoS |
| “Rate limit theo IP là đủ” | Shared IP/NAT, botnets và đa account đòi phòng thủ nhiều tầng |
| “Stored hash tự quyết định cost bất kỳ” | Cần parse và giới hạn scheme/cost để tránh resource abuse |
| “Nâng cost trong DB mà không tạo hash mới là được” | Verifier không khớp password |
| “Rehash có thể ghi đè record mới” | Cần CAS/version và xử lý conflict |
| “Rehash đồng nghĩa password change nên logout tất cả” | Session policy cần phân biệt nâng verifier và thay mật khẩu |
| “Rollback thì quay về cost cũ” | Không downgrade hash đã tạo, vẫn verify đúng profile mới |
| “Nhiều lượt login mới nghĩa là nhiều account đã migrate” | Cần account-level coverage, không dùng request-level |
| “Dùng passkey thì không có KDF load” | Password fallback/recovery hoặc verifier legacy có thể còn |
| “Không OOM trong test 1 KDF là production an toàn” | Cần concurrency, failover, retries và attack traffic |

## 21. Checklist triển khai giới hạn tải khi upgrade

### 21.1. Chuẩn bị

- [ ] Đã xác định target Argon2id/scrypt/bcrypt/PBKDF2 profile và lý do bảo mật.
- [ ] Có benchmark CPU/RAM/p95/p99 theo phần cứng và concurrency production.
- [ ] Biết baseline RSS, memory limit, reserve và memory per KDF thực tế.
- [ ] Đã xác định budget ở process, pod, node và region.
- [ ] Phân loại verify, create hash, rehash, reset, dummy KDF và step-up.
- [ ] Có version/scheme/cost trong stored hash và whitelist parser.
- [ ] Mọi node verify được profile mới trước khi bắt đầu tạo hash mới.
- [ ] Thiết kế quota rehash riêng để không làm nghẽn verify.
- [ ] Có bounded queue, deadline, retry policy và admission trước khi cấp phát RAM.
- [ ] Có rate limiting và chống enumeration mà không tạo dummy KDF DoS.
- [ ] Có test vector cho semantics của hash cũ, nhất là bcrypt byte limit/Unicode.
- [ ] Có CAS/transaction chống rehash ghi đè password change.

### 21.2. Triển khai

- [ ] Mọi hash mới dùng salt mới và profile hiện hành, không dynamic downgrade khi tải cao.
- [ ] Chỉ rehash password đã verify thành công; không lưu plaintext trong queue bền vững.
- [ ] Slot KDF chỉ được trả khi native job thật sự hoàn tất.
- [ ] Không block event loop bằng KDF synchronous trong async server.
- [ ] Nếu hết quota, xử lý overload an toàn; không cấp session khi verify chưa đạt.
- [ ] Nếu legacy được phép, có metric DEFERRED và deadline rõ; không hoãn mãi.
- [ ] Nếu legacy không được phép, có reset/recovery đủ mạnh hoặc xử lý bảo mật tương đương.
- [ ] Login, MFA, account policy và session issuance vẫn được kiểm tra đầy đủ.
- [ ] Monitoring tách queue wait, KDF runtime, DB wait và total request.
- [ ] Load tests bao gồm burst, retry storm, pod failure, mismatch, reset và concurrent password change.
- [ ] Crash reports/APM không chứa password, full hash, token hoặc secret phía server.
- [ ] Canary theo cohort, có kill switch cho rehash và guardrails p99/OOM.
- [ ] Rollback không khiến verifier cũ không đọc được hash đã nâng.

### 21.3. Xác nhận hoàn thành

- [ ] Không còn đường tạo hash bằng profile yếu ở signup/reset/change.
- [ ] Biết tỷ lệ account có profile hiện hành, số legacy usable và account RESET_REQUIRED.
- [ ] Có kế hoạch xử lý account dormant/rủi ro cao.
- [ ] KDF queue không tăng không giới hạn khi có tải đột biến.
- [ ] Memory/CPU headroom đạt yêu cầu ở số replica và chế độ failover thực tế.
- [ ] Có runbook cho overload, malformed hash, migration CAS conflict và lỗi KDF.
- [ ] Recovery và session revocation hoạt động theo chính sách, không bypass MFA.
- [ ] Có lịch benchmark lại khi đổi phần cứng, runtime hoặc threat model.

## 22. Câu hỏi tự kiểm tra

1. Vì sao tăng cost Argon2id có thể giảm tốc độ đoán password offline nhưng tăng nguy cơ OOM trên Auth server?
2. Parameter upgrade khác algorithm migration và password change như thế nào?
3. Vì sao verify hash cũ phải dùng salt và cost đã lưu, không lấy cost hiện hành?
4. Những luồng nào ngoài login thành công cũng có thể chạy KDF?
5. Nếu pod có 2048 MiB RAM, baseline 640 MiB, headroom 384 MiB và mỗi KDF dùng 80 MiB, cận trên sơ bộ theo RAM là bao nhiêu?
6. Tại sao cận trên theo RAM chưa chắc là số slot KDF nên dùng thật?
7. Vì sao tăng số worker có thể làm throughput giảm thay vì tăng?
8. Bounded queue khác gì queue vô hạn trong việc bảo vệ RAM và secret?
9. Little's law `L≈λ×W` giúp hiểu điều gì về request chờ?
10. Vì sao một HTTP timeout không đảm bảo native KDF đã dừng?
11. Nên ưu tiên capacity cho verify hay rehash opportunistic khi tải cao? Vì sao?
12. Khi rehash không có slot, những điều kiện nào cho phép hoãn đến lần login sau?
13. Tại sao không được lưu plaintext password vào message broker để nâng cost trong background?
14. Vì sao dummy KDF cho username không tồn tại có thể biến thành nguồn DoS?
15. Malformed cost parameter có thể gây vấn đề gì trước khi kiểm tra chữ ký hoặc password?
16. Một request login cần verify + rehash có thể ảnh hưởng p99 như thế nào?
17. CAS ngăn lỗi gì khi password change và rehash chạy đồng thời?
18. Tại sao credential version và auth epoch cần được phân biệt?
19. Trong rollout multi-region, vì sao node cũ phải hiểu hash profile mới trước khi tạo hash mới?
20. Nếu vượt SLO, có thể tắt rehash opportunistic không? Có thể hạ cost hash mới không?
21. Vì sao `rehash_success_rate` không thay thế được `current_profile_coverage`?
22. Tài khoản dormant còn hash cost thấp cần xử lý thế nào khi hết hạn legacy?
23. Nếu database snapshot cũ đã lộ, việc nâng cost hash hiện tại có loại bỏ nguy cơ password cũ bị crack không?
24. Tình huống nào khiến một công cụ crash collector của Auth service trở thành nguồn rò rỉ password?
25. Những chỉ số nào dùng để kết luận một lần parameter upgrade vừa tăng an toàn vừa giữ được tính sẵn sàng?

**Ghi nhớ:** **Nâng work factor không chỉ là tăng một tham số mật mã, mà còn là bài toán quản lý tải.** Hãy benchmark Argon2id, scrypt, bcrypt hoặc PBKDF2 trên hạ tầng thực, tính RAM/CPU headroom, giới hạn đồng thời và queue trước khi gọi KDF, phân biệt verify bắt buộc với rehash opportunistic, chống abuse/timeout/retry storm, chỉ rehash từ password vừa verify với salt mới và cập nhật bằng CAS. Khi quá tải, có thể giới hạn cohort hoặc hoãn upgrade nếu policy cho phép; **không hạ cấp hash mới, không bỏ verify và không lưu plaintext để xử lý sau**. Theo dõi p99, OOM, login success và số credential legacy còn được sử dụng để chứng minh quá trình nâng tham số vừa an toàn vừa vận hành được.
