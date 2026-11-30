# Benchmark mobile và server

**Benchmark mobile và server** là quá trình đo thời gian, mức tiêu thụ CPU/RAM, năng lượng và khả năng chịu tải của các thuật toán password KDF trên thiết bị di động lẫn hạ tầng xác thực phía server. Mục tiêu là chọn tham số đủ mạnh để chống dò đoán ngoại tuyến, đồng thời giữ trải nghiệm đăng nhập và khả năng phục vụ ổn định. Benchmark phải đo **đúng nơi KDF thực sự chạy**: password login thông thường được xác minh ở server; KDF trên mobile chỉ xuất hiện trong những use case riêng như mở local vault hoặc mã hóa dữ liệu cục bộ.

Bài thuộc chương **Benchmark** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module hướng dẫn lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing một chiều với mã hóa có thể giải mã, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt riêng, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Benchmark là cầu nối giữa lựa chọn thuật toán trên giấy và cấu hình có thể vận hành trong môi trường thật.

> **Nguyên tắc:** không hạ password KDF xuống mức yếu chỉ vì một điện thoại cũ chạy chậm. Với đăng nhập, client gửi password qua TLS và server verify bằng password KDF theo policy; mobile benchmark giúp đánh giá UI, network và các chức năng KDF cục bộ nếu có. Nếu sản phẩm thật sự cần derive key trên mobile, đó là một use case khác, cần policy và benchmark riêng.

## 1. Vì sao phải benchmark cả mobile và server?

Một hệ thống có thể có Android/iOS app, API gateway, auth service và database. Người dùng cảm nhận thời gian từ lúc nhấn Login đến khi vào ứng dụng; đội vận hành phải đảm bảo server xử lý được nhiều request đồng thời. Hai góc nhìn này liên quan nhưng không giống nhau.

```mermaid
flowchart LR
    M["Mobile app"] -->|HTTPS password + request| G["API gateway"]
    G --> A["Authentication service"]
    A --> R["Read password record"]
    R --> K["Server-side KDF verify"]
    K --> S["MFA / session policy"]
    S -->|session/token| M
    M --> V["UI render / navigation"]
    subgraph Optional local use
      L["Local encrypted vault"] --> D["KDF derive key on device"]
      D --> E["Decrypt local data"]
    end
```

**Mobile benchmark** thường quan tâm:

- App có bị đứng khi người dùng nhập password hoặc mở màn hình không?
- Một tác vụ KDF cục bộ có làm tăng thời gian mở local vault quá mức?
- RAM peak có làm app bị hệ điều hành kill không?
- CPU, pin, nhiệt độ và throttling thay đổi ra sao sau nhiều lần chạy?
- Các thiết bị cấu hình thấp có đáp ứng UX/SLO không?

**Server benchmark** thường quan tâm:

- Một lần verify/hash mất bao lâu trên instance/container thực tế?
- Throughput và p95/p99 thay đổi thế nào khi concurrency tăng?
- Argon2id/scrypt có làm cạn RAM khi nhiều login đồng thời?
- CPU throttling, memory bandwidth và DB/session dependencies ảnh hưởng ra sao?
- Có thể scale số replica mà vẫn giữ chi phí và độ ổn định không?

### Không lấy một con số để đại diện cả hai

Điện thoại có CPU, RAM, thermal envelope và power management khác server. Server có thể có nhiều core và RAM nhưng bị giới hạn bởi cgroup/container hoặc chia sẻ với workload khác. Kết quả benchmark trên mobile không thể dùng làm throughput dự đoán của server; ngược lại, kết quả server không chứng minh KDF trên điện thoại có UX tốt.

## 2. Xác định nơi password KDF chạy

Trước khi benchmark, hãy vẽ lại luồng credential và xác định KDF được gọi ở đâu.

### Luồng đăng nhập thông thường

1. Người dùng nhập password trong app;
2. App gửi password qua TLS tới auth endpoint;
3. Server đọc password record gồm scheme, salt, cost và encoded hash;
4. Server chạy verifier tương ứng;
5. Server kiểm tra account/MFA/risk/session policy;
6. Server phát session/token theo policy.

Trong kiến trúc này, **password KDF dùng để lưu và verify password chạy ở server**. App không cần tự hash password bằng Argon2id rồi gửi chuỗi hash đó như một “mật khẩu đã bảo vệ”.

### KDF trên mobile có thể dùng cho việc gì?

- Derive encryption key để mở một local vault được mã hóa bằng password;
- Bảo vệ dữ liệu offline do ứng dụng lưu cục bộ;
- Một giao thức xác thực đặc biệt đã được thiết kế/đánh giá rõ (ví dụ PAKE), trong đó client/server có vai trò mật mã được quy định;
- Benchmark thư viện KDF native trên thiết bị để chọn thông số cho local data protection.

Đây là các use case khác với password verifier lưu trong database. Khi app dùng KDF cho local vault, phải lưu salt và tham số cần thiết cùng ciphertext/metadata, đồng thời bảo đảm thay đổi policy vẫn mở được dữ liệu cũ theo quy trình migration.

### Không tự tạo “client-side password hash” để thay password

Nếu app gửi `KDF(password, salt)` lên server và server dùng chính giá trị đó làm credential, chuỗi dẫn xuất trở thành **password-equivalent**: ai lấy được nó có thể replay đăng nhập nếu protocol không có challenge/PAKE đúng nghĩa. Việc hash một lần trên client không loại bỏ nhu cầu server-side password hashing; cũng không tự chống phishing, replay hay database compromise.

Nếu cần xác thực không tiết lộ password cho server hoặc chống một số dạng replay, dùng giao thức chuẩn đã được đánh giá như PAKE theo kiến trúc phù hợp; không tự thiết kế giao thức bằng cách nối thêm hash, salt hoặc nonce.

## 3. Câu hỏi benchmark cần trả lời

Trước khi chạy phép đo, viết rõ câu hỏi và tiêu chí quyết định.

| Câu hỏi | Đo ở đâu? | Kết quả cần có |
| --- | --- | --- |
| Local vault mở trong bao lâu? | Android/iOS | p50/p95/p99, cold/warm |
| App có bị jank/ANR khi derive key? | Mobile UI/runtime | frame delay, ANR, main-thread blocking |
| Thiết bị thấp nhất có đủ RAM? | Mobile | peak RSS, memory pressure, app termination |
| KDF verify server mất bao lâu? | Auth service | latency theo scheme/profile |
| Bao nhiêu login đồng thời trước khi p99 vượt SLO? | Server/container | throughput, queue wait, CPU/RAM |
| Server có OOM/throttle khi peak traffic? | Container/cluster | RSS, cgroup memory, CPU throttling |
| KDF cost mới có vận hành được không? | Cả server và migration flow | capacity, rollout, legacy compatibility |
| KDF nào phù hợp policy? | Security + performance | threat model, cost, library support, SLO |

**Benchmark không tự quyết định mức an toàn.** Kết quả cần được đọc cùng threat model, password population, policy bảo mật và khả năng vận hành.

## 4. Định nghĩa workload và môi trường thử nghiệm

Một phép benchmark có thể tái lập cần ghi đầy đủ:

- Thuật toán, version, tham số, salt length, tag/digest length;
- Thư viện, version, native backend và compiler/runtime;
- Hệ điều hành, CPU model, core count/quota, RAM/VRAM;
- Thiết bị, OS version, battery/thermal state;
- Container/cgroup limits, autoscaling và node class;
- Kích thước input/byte length, Unicode/text profile;
- Số lần warm-up, số mẫu, concurrency và thời gian chạy;
- Database/cache/network dependency nếu đo end-to-end;
- Tool version, commit/config ID và ngày chạy.

### Tạo fixture giống nhau về mặt có ý nghĩa

Khi so KDF, dùng cùng tập password giả lập, nhưng mỗi record có salt riêng và được tạo bằng thư viện thật. Không so encoded hash output giữa các thuật toán hoặc giữa hai lần tạo hash với salt khác nhau.

Fixture nên bao gồm:

- Password giả lập ngắn/dài theo policy;
- Unicode tiếng Việt có dấu và dạng composed/decomposed;
- Input gần giới hạn byte của legacy bcrypt;
- Hash mới và một số hash legacy để đo migration/verify;
- Cost profile được ghi version rõ ràng.

Không dùng password production, dump khách hàng, pepper production hoặc token thật trong benchmark.

## 5. Các chỉ số cần đo

### Latency

- **KDF duration:** thời gian riêng của hàm hash/verify;
- **Queue wait:** thời gian chờ slot/worker trước khi KDF bắt đầu;
- **Authentication duration:** từ lúc auth service nhận request tới khi trả kết quả;
- **End-to-end login duration:** từ thao tác người dùng đến lúc app nhận kết quả và render màn hình tiếp theo.

Không gộp các loại latency vào một con số. Nếu login chậm do network/DB, tăng tốc KDF sẽ không giải quyết nguyên nhân.

### Resource và trải nghiệm

| Chỉ số | Mobile | Server |
| --- | --- | --- |
| CPU time/utilization | Mức dùng CPU, thời gian tác vụ | Core utilization, throttling |
| RAM | Peak RSS, memory pressure, app kill | RSS, cgroup memory, OOM |
| Latency | Cold/warm, p50/p95/p99 | p50/p95/p99, queue wait |
| Concurrency | Tác vụ local đồng thời, UI responsiveness | KDF inflight, throughput |
| Năng lượng | Battery drain, energy impact | Điện năng/chi phí instance nếu đo được |
| Nhiệt | Thermal state, throttling sau lặp | CPU temperature/frequency nếu hạ tầng cung cấp |
| Ổn định | Crash, ANR, jank, background suspension | Error, timeout, restart, OOM |

### Percentile quan trọng hơn average

Average có thể che giấu một nhóm thiết bị rất chậm hoặc một đợt queueing. Luôn xem p50, p95 và p99; mobile cần phân nhóm theo thiết bị/OS, server cần phân nhóm theo node class và concurrency.

## 6. So sánh Argon2id, bcrypt, scrypt và PBKDF2

| KDF | Đặc tính chính | Tham số cần benchmark | Mobile | Server |
| --- | --- | --- | --- | --- |
| **Argon2id** | Memory-hard, hybrid mode | Version, memory cost, time cost, parallelism | Đo RAM, thermal và latency trên máy thấp cấu hình | Đo RAM/concurrency và memory bandwidth |
| **bcrypt** | CPU-hard, cost tăng theo cấp số nhân | Prefix/variant, cost, salt, input behavior | Đo CPU/battery, kiểm tra giới hạn byte | Đo CPU throughput và p99 |
| **scrypt** | Memory-hard | N, r, p, dkLen, salt | Đo peak RAM và app memory pressure | Đo memory budget theo worker |
| **PBKDF2-HMAC** | CPU-hard, lặp PRF | PRF, iterations, dkLen, salt | Đo thời gian CPU/energy | Đo CPU saturation và throughput |

### Argon2id

Thường là lựa chọn ưu tiên cho hệ thống mới khi thư viện đáng tin cậy và môi trường hỗ trợ. Memory cost làm tăng bộ nhớ cần cho mỗi candidate; time cost tăng công việc; parallelism điều chỉnh lane xử lý. Trên mobile, memory cost lớn có thể tạo memory pressure; trên server, nhiều phép chạy đồng thời nhân tổng RAM.

### bcrypt

Phổ biến và có encoded format lâu đời. Cost cao làm CPU work tăng. Khi benchmark phải kiểm tra behavior của thư viện với password dài hơn **72 byte**, vì nhiều implementation bcrypt có giới hạn lịch sử này. Không để benchmark vô tình đo chuỗi đã bị truncate mà không biết.

### scrypt

Memory-hard, thường dùng được cho local key derivation hoặc password storage theo policy phù hợp. N/r ảnh hưởng memory/work, p ảnh hưởng parallelization. Đặt giới hạn tham số và max memory; không để encoded record tùy ý buộc thiết bị/server cấp phát vượt ngân sách.

### PBKDF2

Được hỗ trợ rộng trong nhiều nền tảng và môi trường tiêu chuẩn hóa. Iterations tăng CPU work; không memory-hard như Argon2id/scrypt. Khi benchmark phải ghi PRF (ví dụ HMAC-SHA-256), iteration count và dkLen.

**Không so cost number trực tiếp giữa thuật toán.** Argon2id `m=65536,t=3,p=1`, bcrypt `cost=12`, scrypt `N=32768,r=8,p=1` và PBKDF2 `600000 iterations` không phải các mức tương đương. So bằng benchmark cùng môi trường, cùng threat model và các profile đã được chọn theo policy.

## 7. Chọn policy bảo mật trước khi tối ưu hiệu năng

Benchmark nên bắt đầu từ một **security baseline**:

1. Chọn KDF được chấp nhận cho hệ thống mới;
2. Chọn tham số dựa trên hướng dẫn hiện hành và benchmark server;
3. Đặt salt ngẫu nhiên riêng bằng CSPRNG;
4. Xác định text encoding/normalization profile;
5. Xác định pepper có dùng không và quản lý ở đâu;
6. Đặt allowlist cho legacy verification;
7. Định nghĩa trần tham số để chống record gây DoS;
8. Định nghĩa version/policy ID và cách nâng cấp.

### Security baseline không phải “latency thấp nhất”

Nếu một profile chạy nhanh hơn vì memory/time cost thấp hơn, điều đó không tự làm nó thành lựa chọn tốt hơn. Chọn tham số đáp ứng threat model và khả năng vận hành; sau đó điều chỉnh concurrency, worker pool, queue, autoscaling và phần cứng để phục vụ tải.

### Mỗi nơi tạo hash phải dùng policy đã duyệt

Signup, change password, reset, admin reset và rehash phải dùng current creation policy. Verifier vẫn cần hỗ trợ legacy record theo allowlist. Không để mobile app hoặc một node cũ tự chọn cost thấp hơn.

## 8. Benchmark trên Android

Thiết bị Android rất đa dạng về SoC, core, RAM, OS, thermal design và thư viện native. Không thể chỉ test một flagship rồi suy ra tất cả thiết bị.

### Chọn device matrix

| Nhóm | Mục tiêu |
| --- | --- |
| Thiết bị thấp cấu hình/đời cũ còn được hỗ trợ | Tìm memory pressure, CPU chậm, app kill |
| Thiết bị tầm trung phổ biến | Đại diện trải nghiệm số đông |
| Flagship Android | Đánh giá thiết bị mạnh và upper bound |
| Thiết bị RAM thấp | Kiểm tra KDF local memory-hard |
| Các kiến trúc SoC khác nhau | Kiểm tra native implementation/ABI |
| OS version thấp nhất và mới nhất được hỗ trợ | Phát hiện khác biệt runtime/API |

Ghi model, SoC, ABI, Android version, RAM, app build, battery state và thermal state. Không chỉ ghi “Android phone”.

### Công cụ đo Android

- **AndroidX Benchmark** phù hợp với microbenchmark các đoạn code/library nhỏ; giữ fixture và điều kiện chạy ổn định.
- **Jetpack Macrobenchmark** phù hợp đo hành trình app từ góc nhìn người dùng, chẳng hạn mở vault hoặc đi qua màn hình login.
- **Android Studio Profiler** giúp quan sát CPU, memory allocation và thread activity.
- **Perfetto/system trace** giúp phân tích scheduling, frame timeline, CPU frequency và các đoạn bị block.
- Công cụ power/energy profiler của thiết bị và OS có thể hỗ trợ đo năng lượng; ghi rõ model/OS và giới hạn đo.

Không trộn kết quả microbenchmark với Macrobenchmark: chúng đo các tầng khác nhau. Luôn ghi phiên bản tool và build variant.

### Điều kiện chạy

- Tắt workload nền không liên quan hoặc ghi rõ baseline;
- Pin đủ và không vừa sạc nóng nếu đang đo thermal;
- Giữ độ sáng/network/app state nhất quán khi đo end-to-end;
- Chạy cold start và warm run riêng;
- Có khoảng nghỉ để thiết bị trở về thermal baseline;
- Lặp lại ở trạng thái pin/thermal khác nếu sản phẩm có use case dài;
- Không chạy benchmark khi app đang debug/profile nặng trừ khi mục tiêu là profiling.

### Đo UI đúng cách

KDF không được chạy trên main/UI thread. Đo riêng:

- Thời gian KDF ở worker/background dispatcher;
- Thời gian UI phản hồi;
- Frame jank/ANR;
- Thời gian chờ network;
- Tổng thời gian user-perceived.

Một KDF mất 300 ms nhưng chạy background và có progress/loading state có thể tạo UX tốt hơn một KDF 150 ms chạy trên UI thread gây đứng màn hình.

### Pseudocode Kotlin: chạy local KDF ngoài main thread

```kotlin
// PSEUDOCODE: thay LocalKeyDeriver bằng thư viện đã được kiểm duyệt.
class VaultKeyRepository(
    private val deriver: LocalKeyDeriver,
    private val dispatcher: CoroutineDispatcher
) {
    suspend fun deriveVaultKey(
        password: CharArray,
        salt: ByteArray,
        profile: KdfProfile
    ): ByteArray = withContext(dispatcher) {
        try {
            deriver.derive(
                password = password,
                salt = salt,
                profile = profile
            )
        } finally {
            password.fill('\u0000')
        }
    }
}
```

Đây là pseudocode minh họa; `LocalKeyDeriver`, `KdfProfile` và dispatcher cần được triển khai bằng thư viện đã đánh giá. Xóa buffer best-effort không bảo đảm mọi bản sao password trong managed runtime đã bị xóa. Không ghi password/salt/key vào log hoặc crash report. Với login thông thường, app gửi password qua TLS để server verify; không derive rồi gửi output này thay password.

## 9. Benchmark trên iOS

iPhone/iPad có ít biến thể phần cứng hơn Android nhưng vẫn khác nhau theo chip, RAM, OS version, thermal state và power mode.

### Device matrix

- Thiết bị cũ nhất còn được hỗ trợ;
- Thiết bị phổ biến hiện tại;
- Thiết bị chip mới nhất;
- iPhone và iPad nếu cả hai có local vault;
- iOS version thấp nhất và mới nhất được hỗ trợ;
- Low Power Mode bật/tắt nếu use case liên quan.

### Điều kiện đo

- Dùng build Release/TestFlight-like; tránh lấy số Debug làm production benchmark;
- Dùng clock monotonic phù hợp để đo duration;
- Chạy tác vụ nặng ngoài main actor;
- Đo cold/warm, peak memory và thermal behavior;
- Kiểm tra app chuyển background/foreground trong lúc derive;
- Đo năng lượng bằng Instruments/MetricKit khi phù hợp;
- Lặp lại đủ mẫu và ghi thiết bị/OS/build.

### Công cụ đo iOS

- **XCTest performance metrics** có thể đo các đoạn benchmark có kiểm soát trong test target;
- **Instruments** giúp quan sát Time Profiler, Allocations, VM Tracker, Energy Log và hành vi thread;
- **MetricKit** cung cấp dữ liệu hiệu năng/diagnostic tổng hợp từ thiết bị thực tế theo điều kiện nền tảng;
- Dùng build gần production và ghi rõ thiết bị, OS, power mode cùng cấu hình thu thập.

Không xem một kết quả Instruments trên simulator là đại diện cho thiết bị thật; simulator hữu ích cho kiểm tra logic, còn performance/thermal cần đo trên hardware mục tiêu.

### Pseudocode Swift: tách công việc khỏi UI

```swift
// PSEUDOCODE: LocalKdfEngine là adapter tới thư viện KDF đã được duyệt.
actor VaultKeyService {
    private let engine: LocalKdfEngine

    init(engine: LocalKdfEngine) {
        self.engine = engine
    }

    func deriveKey(
        password: Data,
        salt: Data,
        profile: KdfProfile
    ) throws -> Data {
        try engine.derive(
            password: password,
            salt: salt,
            profile: profile
        )
    }
}
```

Đoạn code minh họa ranh giới actor; không phải API KDF của Apple. Cần dùng thư viện phù hợp, tránh giữ password/key lâu hơn cần thiết và kiểm tra semantics khi app bị suspend. Không chạy phép KDF đồng bộ trực tiếp trên main thread.

## 10. Mobile benchmark cho local vault và dữ liệu offline

Nếu app dùng password để mở local vault, KDF tạo encryption key; benchmark lúc này là một phần của **key derivation policy**. Cần đo toàn bộ luồng:

1. Đọc salt và KDF profile từ metadata;
2. Validate profile trước khi cấp phát;
3. Derive key;
4. Dùng key giải mã một mẫu dữ liệu có kích thước đại diện;
5. Xác minh authentication tag/integrity;
6. Đo tổng thời gian và peak memory;
7. Xử lý sai password và dọn key/buffer best-effort.

Không chỉ đo hàm KDF rồi bỏ qua thời gian mở file, giải mã và kiểm tra integrity. Local vault có thể bị tấn công offline nếu attacker lấy được ciphertext, salt và metadata; rate limit của API login không bảo vệ vault đó.

### Benchmark cold và warm

- **Cold:** app vừa khởi chạy hoặc key chưa có trong memory/cache.
- **Warm:** thư viện đã load, runtime đã warm, thiết bị chưa bị thermal throttle.
- **Repeated unlock:** mở/khóa nhiều lần như hành vi người dùng.
- **Long idle/resume:** app trở lại từ background sau thời gian dài.
- **Low-memory:** thiết bị gần ngưỡng memory pressure.

Không cache derived key lâu chỉ để benchmark warm nhanh hơn nếu production policy yêu cầu khóa bị xóa khi app khóa hoặc khi session hết hạn. Đo theo lifecycle bảo mật thật.

### Chọn thông số local KDF

Với local vault, có thể cần profile riêng theo capacity class của thiết bị, nhưng mọi profile phải đáp ứng baseline security được phê duyệt. Nếu thiết bị quá yếu để chạy profile tối thiểu an toàn, cân nhắc:

- Yêu cầu thiết bị/OS hỗ trợ cao hơn;
- Chuyển xử lý nhạy cảm sang server-side vault theo kiến trúc đã đánh giá;
- Dùng phương thức bảo vệ local data phù hợp hơn;
- Thông báo rõ giới hạn và không âm thầm giảm cost dưới baseline.

Nếu lưu metadata profile trong vault, phải giữ đủ thông tin để derive key lại; xác thực integrity của metadata và giới hạn cost trước khi chạy để tránh ciphertext bị sửa thành một record ép app cấp phát RAM/CPU quá lớn.

## 11. Benchmark server: môi trường thực tế

Server benchmark phải chạy trên cấu hình gần production nhất có thể:

- Cùng CPU family/instance class;
- Cùng container/cgroup CPU và memory limit;
- Cùng OS, kernel, runtime và thư viện native;
- Cùng Argon2id/bcrypt/scrypt/PBKDF2 profiles;
- Cùng DB/cache/session dependencies hoặc mock được công bố rõ;
- Cùng TLS/reverse proxy khi đo end-to-end;
- Cùng worker pool, queue và rate limiter;
- Cùng autoscaling/replica policy nếu test cluster.

### Đo riêng từng tầng

| Tầng | Phép đo | Mục tiêu |
| --- | --- | --- |
| KDF library | Hash/verify đơn lẻ | Chi phí phép tính thuần |
| Auth service | Request qua handler và KDF | Admission, worker, serialization |
| Database | Read password record | Query/index/cache behavior |
| Session layer | Create/check session | Latency sau verify |
| End-to-end API | HTTPS request tới response | Trải nghiệm server tổng thể |
| Cluster | Nhiều replica và peak traffic | Capacity, scaling, failure behavior |

### Container limit quan trọng hơn host spec

Một node có 32 core nhưng container chỉ được 2 CPU quota; benchmark trên host có thể lạc quan hơn production nhiều lần. Ghi cgroup CPU quota, memory limit, throttling và node contention. Với memory-hard KDF, đo RSS/peak memory ở process/container và số tác vụ inflight.

## 12. Đo hash creation và verify riêng

Hai thao tác có thể có cùng thuật toán/cost nhưng workload ứng dụng khác:

- **Hash creation:** signup, password change, reset, rehash; tạo salt mới và encoded record.
- **Verify:** login; dùng salt/parameters từ stored record để kiểm tra candidate.

Benchmark cả hai. Một login có thể phát sinh thêm hash creation nếu rehash sau verify thành công; tổng công việc có thể gần hai phép KDF.

### Fixture creation

- Tạo password giả lập với encoding đúng;
- Sinh salt ngẫu nhiên riêng bằng CSPRNG;
- Gọi API hash của thư viện;
- Lưu encoded record và policy ID;
- Kiểm tra verify đúng và verify sai;
- Không tái sử dụng salt production hoặc secret production.

### Verify không tạo salt mới

Khi verify, thư viện phải sử dụng salt và cost đã được lưu trong record. Không gọi hàm hash mới rồi so chuỗi encoded output vì salt mới khiến output khác ngay cả khi password đúng.

### Đo mismatch và success

Verify đúng và sai có thể có thời gian khác nhau tùy API/format/implementation. Đo cả hai để kiểm tra behavior, nhưng không dùng timing benchmark đơn lẻ để kết luận constant-time. So sánh tag/digest cần thực hiện an toàn theo thư viện; không tự thay verifier bằng chuỗi so sánh thường.

## 13. Ví dụ Python: benchmark Argon2id trên server

Đoạn sau dùng `argon2-cffi` với password giả lập. Nó đo riêng hash creation và verify, dùng clock monotonic và báo percentile. Đây là ví dụ chạy trong môi trường benchmark được phê duyệt; không dùng password thật hoặc dữ liệu production.

```python
from statistics import median
from time import perf_counter
from argon2 import PasswordHasher, Type


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

password = "Synthetic-Lab-Password-Only-2030!"

# Warm-up để tách chi phí khởi tạo thư viện/runtime.
for _ in range(3):
    hasher.hash(password)

hash_times = []
verify_times = []
for _ in range(100):
    start = perf_counter()
    encoded = hasher.hash(password)
    hash_times.append(perf_counter() - start)

    start = perf_counter()
    hasher.verify(encoded, password)
    verify_times.append(perf_counter() - start)


def percentile(values, fraction):
    ordered = sorted(values)
    index = round((len(ordered) - 1) * fraction)
    return ordered[index] * 1000


print({
    "samples": len(hash_times),
    "hash_p50_ms": round(median(hash_times) * 1000, 2),
    "hash_p95_ms": round(percentile(hash_times, 0.95), 2),
    "verify_p50_ms": round(median(verify_times) * 1000, 2),
    "verify_p95_ms": round(percentile(verify_times, 0.95), 2),
})
```

Ví dụ này là benchmark tuần tự một phép một lần, **chưa** đo concurrency, queue, CPU throttling, peak RSS hoặc p99 ổn định. Để đánh giá server, chạy load test riêng trên container có giới hạn tương tự production và đo resource ở cấp process/container. Không in encoded hash hoặc password vào log.

## 14. Benchmark các KDF khác

Khi benchmark bcrypt, scrypt và PBKDF2, dùng API thư viện chính thức tương ứng. Không tự cài thuật toán trong benchmark để tránh đo một implementation khác production.

| KDF | Ví dụ API/metadata cần ghi | Phép đo |
| --- | --- | --- |
| Argon2id | PHC string, m/t/p, version | Hash, verify, peak memory |
| bcrypt | Encoded string, variant, cost | Hash, verify, input byte behavior |
| scrypt | N/r/p/dkLen, salt | Derive time, max memory, peak RSS |
| PBKDF2 | PRF, iterations, dkLen, salt | Derive time, CPU usage |

### Chuẩn hóa phép đo

- Dùng cùng password fixture và text profile;
- Dùng salt riêng cho từng record;
- Dùng tham số được chọn theo policy cho từng KDF;
- Chạy warm-up nhất quán;
- Đo hash creation và verify riêng;
- Ghi version thư viện/native backend;
- Không so trực tiếp cost number giữa các thuật toán;
- Chạy concurrency profile giống nhau khi so capacity server.

### Lưu ý bcrypt 72 byte

Nhiều implementation bcrypt giới hạn input ở 72 byte. Benchmark phải ghi byte length (không chỉ ký tự), version thư viện và behavior truncate/reject. Với legacy record có semantics không rõ, không âm thầm rehash candidate dài sang KDF mới; cần xử lý theo migration policy.

## 15. Server concurrency và ngân sách RAM

Một phép verify Argon2id có memory cost 64 MiB không có nghĩa auth service chỉ cần 64 MiB RAM. Khi nhiều request chạy đồng thời, vùng memory chính tăng theo concurrency, cộng thêm runtime, allocator, HTTP buffers, DB pool và các tác vụ khác.

Ước lượng sơ bộ:

\[
M_{\text{KDF,total}} \approx C \times M_{\text{per KDF}}
\]

Ví dụ 6 phép chạy đồng thời với memory cost 64 MiB:

\[
6 \times 64\ \mathrm{MiB} = 384\ \mathrm{MiB}
\]

Đây chưa phải peak RSS dự đoán; cần cộng overhead và đo thực tế.

### Đặt concurrency theo nhiều giới hạn

```text
C_KDF <= min(
    C_RAM,
    C_CPU,
    C_worker_pool,
    C_SLO
)
```

- `C_RAM`: giới hạn theo RAM khả dụng sau khi chừa headroom;
- `C_CPU`: concurrency phù hợp CPU quota và parallelism;
- `C_worker_pool`: số worker/executor slot thực tế;
- `C_SLO`: concurrency mà p95/p99 vẫn đạt mục tiêu dịch vụ.

Không chọn số worker chỉ từ số core hoặc chỉ từ RAM. Với Argon2id/scrypt, RAM và memory bandwidth có thể là giới hạn trước CPU; với bcrypt/PBKDF2, CPU có thể bão hòa trước.

### Queue phải hữu hạn

Khi worker bận, queue không được tăng vô hạn. Đo:

- KDF inflight;
- Queue depth;
- Queue wait p50/p95/p99;
- Rejection/timeout;
- Request deadline và cancellation;
- CPU/RAM peak khi queue đầy.

Nếu arrival rate vượt service rate trong thời gian dài, queue sẽ tăng và latency xấu dần. Từ chối sớm bằng 429/503 theo API contract tốt hơn nhận request không thể xử lý đúng deadline.

### Verify và rehash cùng tiêu thụ ngân sách

Một login thành công với record legacy có thể thực hiện:

1. Verify password bằng KDF cũ;
2. Tạo hash mới bằng KDF hiện hành;
3. CAS cập nhật password record.

Do đó benchmark load phải có tỷ lệ login cần rehash thực tế. Background migration/batch rehash nên có quota riêng, có thể pause khi interactive login gần chạm SLO. Không lưu plaintext password để rehash sau.

## 16. Benchmark server dưới tải hỗn hợp

Benchmark KDF đơn lẻ không đủ để quyết định capacity. Auth service còn xử lý DB lookup, rate limiter, TLS, MFA, session write, audit và response serialization.

### Kịch bản tải nên có

| Kịch bản | Mô tả | Điều cần quan sát |
| --- | --- | --- |
| Baseline | Một login tại một thời điểm | Chi phí thuần và cold/warm |
| Normal load | Arrival rate gần tải thường ngày | p50/p95, throughput |
| Peak load | Tải đỉnh dự kiến | p95/p99, RAM, CPU |
| Burst | Traffic tăng nhanh trong thời gian ngắn | Queue, rejection, recovery |
| Invalid password | Phần lớn verify mismatch | KDF capacity và rate limit |
| Legacy cohort | Một phần record dùng cost cũ | Mixed-profile latency |
| Rehash load | Một tỷ lệ login cần hash mới | Verify + create cost |
| Multi-tenant | Nhiều tenant với phân bố traffic khác nhau | Fairness/starvation |
| Dependency degradation | DB/cache/KMS chậm hoặc unavailable | Timeout và fail-closed behavior |
| Rolling deployment | Pod mới/cũ cùng tồn tại | Peak slot và resource headroom |

### Đo load theo concurrency và arrival rate

Hai kiểu thử bổ sung cho nhau:

- **Closed-loop/concurrency test:** giữ số client đồng thời cố định, đo throughput và latency.
- **Open-loop/arrival-rate test:** phát request theo tốc độ mục tiêu độc lập với thời gian response, giúp thấy queueing khi service không theo kịp.

Chỉ dùng closed-loop có thể che giấu overload vì client chậm sẽ tự giảm tốc độ gửi request. Với login service, nên có cả hai kiểu và ghi rõ test harness.

### Kiểm tra tail latency

Một service có average 250 ms nhưng p99 4 giây có thể làm nhiều người dùng nghĩ login bị treo và retry. Đặt ngưỡng p95/p99 theo SLO sản phẩm; đo riêng queue wait, KDF duration và dependency time để tìm đúng nguyên nhân.

## 17. Thermal throttling, battery và năng lượng trên mobile

Điện thoại có thể chạy nhanh ở lần đầu nhưng chậm hơn sau nhiều lần KDF do thermal throttling. Đây là điểm dễ bỏ sót nếu chỉ chạy một phép rồi ghi kết quả.

### Thermal test

1. Ghi nhiệt/thermal state ban đầu;
2. Chạy một phép KDF và ghi duration;
3. Lặp theo pattern người dùng thực tế;
4. Ghi duration từng lần, CPU frequency/utilization và thermal state nếu nền tảng cung cấp;
5. Nghỉ cho thiết bị hồi nhiệt;
6. Lặp lại để xác định variance;
7. Chạy cùng test ở trạng thái pin/Low Power Mode khác nếu có ý nghĩa.

Không cố tình ép thiết bị quá nhiệt vượt giới hạn an toàn. Dừng test nếu hệ điều hành cảnh báo hoặc thiết bị có biểu hiện bất thường.

### Battery/energy

Đo energy impact bằng công cụ nền tảng khi có thể. Không suy ra battery drain chỉ từ CPU time; năng lượng còn phụ thuộc SoC, memory access, màn hình, network và background activity. Với local vault, đo một lần mở khóa và pattern mở/khóa trong ngày giả lập.

### Không benchmark bằng Debug build rồi áp kết quả production

Instrumentation, logging và debugger có thể thay đổi thời gian thực thi. Dùng release-like build, giữ profiler chỉ khi mục tiêu là phân tích bottleneck và ghi rõ overhead của công cụ.

### Memory pressure và app lifecycle

Với Argon2id/scrypt local, đo peak RSS và hành vi khi:

- App đang ở foreground;
- App chuyển background trong lúc derive;
- Có nhiều dữ liệu local đang mở;
- Hệ điều hành gửi memory warning;
- Thiết bị gần ngưỡng RAM thấp;
- Người dùng hủy thao tác.

Không giải phóng memory slot trước khi native KDF thực sự dừng. Nếu cancellation không dừng được thư viện, giữ accounting cho tới khi job kết thúc.

## 18. Tách KDF latency khỏi network và UI latency

End-to-end login time có thể được mô tả gần đúng:

\[
T_{\text{login}} =
T_{\text{UI}} + T_{\text{network}} + T_{\text{gateway}}
+ T_{\text{DB}} + T_{\text{KDF}} + T_{\text{MFA/session}}
\]

Các bước có thể chồng lấp hoặc chạy song song tùy kiến trúc; biểu thức chỉ giúp phân rã nguyên nhân, không phải công thức chính xác cho mọi flow.

### Ba phép đo riêng

**KDF microbenchmark:** gọi trực tiếp library với fixture, không network/DB.

**Server authentication benchmark:** request qua auth service với DB/cache/session dependency.

**Mobile end-to-end benchmark:** thao tác trên app qua mạng thật hoặc network lab có độ trễ được kiểm soát, đo tới khi UI hoàn tất.

### Network condition matrix

| Điều kiện | Mục tiêu |
| --- | --- |
| Wi-Fi ổn định, latency thấp | Baseline |
| 4G/5G latency thay đổi | Mạng di động thường gặp |
| RTT cao/packet loss nhẹ | Kiểm tra timeout/retry |
| Chuyển Wi-Fi sang cellular | Kiểm tra request lifecycle |
| Offline hoặc server timeout | Xác nhận app không tự fallback sang client-side password hashing |

Không cộng network delay vào kết quả KDF benchmark. Nếu login chậm do network, cải thiện KDF cost có thể không giúp UX; nếu KDF server quá chậm, tối ưu UI không sửa được capacity.

### Correlation ID và trace

Có thể dùng trace ID để nối mobile request với gateway/auth spans. Không ghi password, token hoặc encoded hash vào trace. Các span nên tách db_read, kdf_verify, rehash, mfa, session_issue, network_wait để phân tích.

## 19. Chọn thông số KDF từ kết quả benchmark

Chọn policy theo hai ràng buộc đồng thời:

1. **Security floor:** tham số đáp ứng threat model và hướng dẫn bảo mật được phê duyệt;
2. **Operational ceiling:** server vẫn đạt SLO, có RAM/CPU headroom và chịu được peak/burst.

Nếu hai ràng buộc xung đột, ưu tiên tìm giải pháp capacity/architecture trước khi xem xét thay đổi policy bảo mật. Có thể scale auth worker, tách KDF pool, tối ưu database, giảm rehash background hoặc điều chỉnh queue.

### Ví dụ decision table

| Kết quả benchmark | Quyết định có thể cân nhắc |
| --- | --- |
| p95 tốt, RAM headroom lớn, p99 đạt SLO | Có thể giữ profile và kiểm thử peak |
| p50 tốt nhưng p99 tăng nhanh ở concurrency cao | Giảm concurrency/queue, tăng capacity hoặc phân bổ worker |
| Argon2id memory làm pod OOM | Tính lại slot/pod và memory limit; không tự giảm cost |
| Mobile local vault quá chậm trên thiết bị thấp | Xem lại use case, UX, support floor và local data architecture |
| Network chiếm phần lớn end-to-end | Tối ưu network/request flow, không hạ KDF |
| Rehash làm login peak tăng mạnh | Hoãn rehash opportunistic hoặc quota nền |
| Một legacy scheme quá nhanh | Ưu tiên migration/reset; không giữ làm current creation policy |

### Không chọn cost dựa trên thiết bị mobile yếu nếu KDF chạy server

Nếu login KDF chạy trên server, hiệu năng điện thoại không phải giới hạn trực tiếp cho cost server. Mobile vẫn cần UX tốt, nhưng phần client chủ yếu là TLS, network và UI. **Không hạ cost server-side vì một Android đời cũ** trừ khi kiến trúc thực sự chạy KDF trên thiết bị cho một use case riêng.

## 20. Migration và tương thích khi nâng policy

Benchmark giúp xác định current creation profile và khả năng verify các record cũ. Mỗi record nên mang đủ scheme/version/parameters hoặc encoded format để verifier biết cách xử lý.

### Quy trình nâng cấp

1. Chọn policy mới dựa trên security baseline và benchmark;
2. Triển khai verifier hiểu cả current và allowlisted legacy profiles;
3. Tạo hash mới theo policy mới cho signup/change/reset;
4. Sau login thành công, kiểm tra nhu cầu rehash;
5. Nếu đủ capacity, tạo hash mới với salt CSPRNG riêng;
6. CAS update theo password record version/hash cũ;
7. Nếu conflict với password reset/change, bỏ output mới;
8. Theo dõi tỷ lệ record legacy còn lại;
9. Đặt thời hạn và recovery plan cho cohort không còn verify được.

### Mobile local vault migration

Với vault cục bộ, không thể rehash password đã mất hoặc không còn hiện diện. Có thể derive key mới khi user mở vault thành công rồi re-encrypt data/key wrapping theo policy mới. Cần thiết kế crash-safe:

- Giữ bản dữ liệu cũ cho tới khi ciphertext mới được xác minh;
- Ghi version/metadata mới nguyên tử hoặc có journal;
- Không xóa key cũ trước khi xác nhận dữ liệu mới mở được;
- Nếu app bị kill giữa chừng, có thể resume hoặc rollback;
- Không đưa plaintext vault/password vào log/cache lâu dài.

### Không lưu plaintext để migration

Benchmark/migration không phải lý do để lưu password người dùng nhằm rehash sau. Rehash server-side chỉ thực hiện sau khi password candidate vừa được xác minh thành công; local vault chỉ derive/re-encrypt khi người dùng cung cấp secret để mở vault.

## 21. Các sai lầm thường gặp khi benchmark

**Chỉ đo một lần trên flagship.** Không phản ánh thiết bị cũ, thermal throttling hoặc biến thể Android.

**Dùng Debug build.** Debugger và instrumentation làm thay đổi latency/CPU; production-like build cần được đo riêng.

**Chỉ đo average.** p95/p99 có thể xấu dù average tốt.

**Đo end-to-end rồi gọi toàn bộ thời gian là KDF.** Network, DB, queue và UI có thể là phần lớn thời gian.

**Chạy Argon2id trên UI thread.** Có thể làm app đứng dù tổng thời gian không quá dài.

**Không đo peak RAM.** Memory-hard KDF có thể OOM khi nhiều phép chạy đồng thời.

**So cost number giữa các KDF.** Các tham số không cùng đơn vị.

**So server host với production container.** CPU quota/memory limit khác nhau làm kết quả sai lệch.

**Chỉ benchmark verify đúng.** Cần kiểm tra verify mismatch, hash creation, rehash và mixed legacy profile.

**Không tính rehash vào login capacity.** Một login có thể chạy verify và create hash.

**Hạ cost để cải thiện UX.** Nếu KDF chạy server, mobile benchmark không phải lý do để hạ cost; nếu local vault, phải giữ security floor và xem lại kiến trúc khi thiết bị không đáp ứng.

**Hash password ở client rồi gửi output như credential.** Output có thể trở thành password-equivalent và replay được.

**Bỏ qua Unicode/byte length.** Hai runtime có thể dẫn xuất khác nhau nếu text profile không nhất quán.

**Benchmark bằng dữ liệu production.** Có thể làm lộ credential và tạo thêm bản sao nhạy cảm.

## 22. Tình huống thực hành: Android chậm nhưng server còn nhiều headroom

**Bối cảnh giả định:** một sản phẩm có Android/iOS app, login API và local encrypted vault. Password login được verify bằng Argon2id trên auth server. Local vault cũng dùng Argon2id để derive encryption key từ passphrase. Một số Android đời cũ mở vault rất chậm; đội sản phẩm đề xuất giảm cost cho toàn bộ hệ thống.

### Kết quả benchmark giả định

| Đường chạy | p50 | p95 | Peak resource | Nhận xét |
| --- | ---: | ---: | --- | --- |
| Android cũ, local vault KDF | 1.8 s | 3.4 s | RAM gần ngưỡng app | Thermal/memory pressure |
| Android tầm trung, local vault KDF | 0.8 s | 1.2 s | Ổn định | UX chấp nhận được |
| iPhone đời gần đây, local vault KDF | 0.5 s | 0.8 s | Ổn định | Ít throttling |
| Server auth KDF, một request | 0.22 s | 0.28 s | RAM headroom lớn | Đạt baseline |
| Server auth KDF, peak concurrency | 0.35 s | 0.62 s | CPU cao nhưng không OOM | Còn khả năng tối ưu worker |

**Số liệu hoàn toàn giả định**, chỉ minh họa cách phân tích.

### Chẩn đoán

1. Login KDF chạy ở server, không chạy trên Android;
2. Thời gian local vault là một phép đo riêng;
3. Server vẫn đáp ứng security baseline và SLO;
4. Hạ cost chung sẽ làm yếu password verifier mà không giải quyết đúng nguyên nhân local vault;
5. Cần đánh giá local vault profile, device support floor và UX riêng.

### Hướng xử lý

**Bước 1:** giữ server password KDF theo policy hiện hành, tối ưu worker/concurrency nếu cần capacity.

**Bước 2:** kiểm tra local vault memory cost, app background execution và peak RSS trên Android cũ.

**Bước 3:** xác định thiết bị thấp nhất còn hỗ trợ và security floor cho local data; không giảm dưới baseline đã duyệt.

**Bước 4:** cân nhắc UX (loading/progress, chỉ derive khi người dùng mở vault), giảm công việc không cần thiết quanh KDF và tránh chạy trên main thread.

**Bước 5:** nếu thiết bị không đáp ứng security floor, đánh giá lại hỗ trợ thiết bị hoặc kiến trúc local vault; không âm thầm hạ cost.

**Bước 6:** retest cold/warm, thermal, low-memory, crash recovery và migration.

### Câu hỏi thảo luận

1. Vì sao Android local vault chậm không chứng minh server password KDF cần giảm cost?
2. Những phép đo nào cần tách khỏi end-to-end login?
3. Vì sao phải benchmark thiết bị Android cũ và thermal state?
4. Nếu local vault không đáp ứng security floor trên thiết bị cũ, có những lựa chọn kiến trúc nào?
5. Khi nào rehash server-side có thể làm login capacity tăng đáng kể?
6. Những metric nào chứng minh server vẫn còn headroom?

## 23. Báo cáo benchmark và retest

Một báo cáo đủ để ra quyết định nên có:

### Executive summary

- Mục tiêu và câu hỏi benchmark;
- Phạm vi mobile/server và nơi KDF chạy;
- Kết luận về security baseline và SLO;
- Finding quan trọng, rủi ro và quyết định đề xuất.

### Environment

- Mobile device matrix, OS, build, battery/thermal;
- Server instance/node/container, CPU quota, RAM limit;
- Library/native backend/runtime version;
- Network condition, DB/cache/session dependencies;
- KDF profiles, cost, salt/tag length, text profile.

### Methodology

- Fixture tổng hợp và cách sinh;
- Cold/warm/warm-up và số samples;
- Concurrency/arrival rate/queue configuration;
- Hash creation/verify/rehash mix;
- Kịch bản network/thermal/load;
- Tool version và ngày chạy.

### Results

- p50/p95/p99 cho KDF, auth service và end-to-end;
- Throughput và KDF inflight;
- CPU/RAM/peak RSS/CPU throttling;
- Mobile energy/thermal/memory pressure;
- Queue wait, timeout, rejection, OOM/crash/ANR;
- Phân tích theo device class và server node class.

### Decision và follow-up

- Security baseline có đạt không;
- SLO/capacity có đạt không;
- Worker/queue/autoscaling thay đổi gì;
- Legacy migration và rollout;
- Owner, due date, rollback và retest criteria.

### Retest sau khi thay đổi

1. Giữ nguyên fixture subset và environment để so sánh;
2. Tạo profile/version mới cho cost hoặc library change;
3. Chạy lại mobile device matrix và server load matrix;
4. So p95/p99, RAM, CPU, thermal và energy;
5. Kiểm tra cross-version verify/migration;
6. Xác nhận không có fallback sang hash nhanh hoặc client-side prehash;
7. Ghi khác biệt phần cứng/OS nếu không thể giữ nguyên môi trường.

Không chỉ báo “nhanh hơn 20%”; cần nói rõ thay đổi do thuật toán, cost, phần cứng, queue hay network.

## 24. Checklist và câu hỏi tự đánh giá

### Checklist benchmark mobile và server

- [ ] Đã xác định password login KDF chạy ở server hay có use case local KDF riêng?
- [ ] Không hash password ở mobile rồi gửi output làm credential thay cho giao thức xác thực chuẩn?
- [ ] Có security baseline trước khi tối ưu latency?
- [ ] Đã benchmark Argon2id, bcrypt, scrypt, PBKDF2 theo profile và thư viện được ghi version?
- [ ] Không so cost number giữa các KDF như cùng đơn vị?
- [ ] Có fixture tổng hợp, salt CSPRNG riêng và không dùng password/pepper production?
- [ ] Mobile device matrix gồm thiết bị thấp cấu hình, phổ biến, flagship và OS versions?
- [ ] Đã đo cold/warm, thermal throttling, battery/energy và memory pressure?
- [ ] KDF local chạy ngoài UI/main thread và có cancellation/lifecycle policy?
- [ ] Đã benchmark server trên container/cgroup gần production?
- [ ] Có đo hash creation, verify đúng/sai và rehash?
- [ ] Đã tính concurrency theo RAM, CPU, parallelism và SLO?
- [ ] Queue hữu hạn, admission control trước KDF và backpressure khi quá tải?
- [ ] Có load test open-loop và closed-loop, normal/peak/burst/mixed legacy?
- [ ] Có tách KDF duration, queue wait, DB, network, MFA/session và end-to-end?
- [ ] Có p50/p95/p99, throughput, CPU/RAM/peak RSS, throttling, OOM/ANR?
- [ ] Có kiểm tra Unicode, byte length và bcrypt 72-byte legacy behavior?
- [ ] Cost metadata được validate trước KDF; không fallback sang hash nhanh?
- [ ] Rehash/batch migration có quota và CAS, không lưu plaintext?
- [ ] Rollout/autoscaling tính cả peak replicas và rolling deployment?
- [ ] Report ghi đầy đủ device/server/library/profile/environment và limitation?
- [ ] Retest giữ fixture/environment tương đương và xác nhận security baseline không giảm?

### Câu hỏi tự kiểm tra

1. Vì sao benchmark mobile và server cần hai bộ tiêu chí khác nhau?
2. Trong login thông thường, password KDF nên chạy ở đâu và vì sao?
3. KDF trên mobile có use case nào ngoài password verifier của tài khoản?
4. Vì sao client-side prehash có thể trở thành password-equivalent?
5. KDF duration khác end-to-end login duration như thế nào?
6. Vì sao p95/p99 quan trọng hơn average trong UX và server SLO?
7. Argon2id memory cost ảnh hưởng RAM mobile và server ra sao?
8. bcrypt 72 byte cần được benchmark theo byte length như thế nào?
9. Vì sao không so Argon2id m/t/p với bcrypt cost hoặc PBKDF2 iterations trực tiếp?
10. Thermal throttling làm kết quả mobile thay đổi ra sao?
11. Vì sao cần device matrix gồm máy thấp cấu hình?
12. CPU quota/cgroup có thể làm benchmark server khác host spec thế nào?
13. Tại sao cần đo hash creation, verify và rehash riêng?
14. Một login có thể chạy bao nhiêu phép KDF khi rehash?
15. Queue vô hạn gây hậu quả gì dù số KDF inflight có giới hạn?
16. Open-loop load test phát hiện điều gì mà closed-loop có thể che giấu?
17. Nếu Android local vault chậm nhưng server còn headroom, nên điều chỉnh phần nào?
18. Khi nào cần cân nhắc thay đổi kiến trúc local vault thay vì hạ cost?
19. Những dữ liệu nào phải ghi trong report để tái lập benchmark?
20. Làm sao chứng minh một policy mới vẫn đáp ứng cả security baseline và operational SLO?

**Ghi nhớ:** benchmark mobile và server giúp chọn cấu hình password KDF có thể vận hành mà vẫn đáp ứng mục tiêu bảo mật. **Login password hashing thông thường chạy ở server**; mobile benchmark tập trung vào UI, network và các KDF cục bộ như local vault nếu sản phẩm có use case đó. Đo đúng từng tầng, dùng fixture tổng hợp, ghi device/server/library profile, so p50/p95/p99, CPU/RAM/energy/thermal và concurrency. Chọn cost theo security baseline, sau đó điều chỉnh worker, queue, capacity và UX; không hạ cost server chỉ vì điện thoại chậm, không dùng client-side prehash làm credential và không bỏ qua migration/legacy compatibility.
