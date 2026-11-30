# Benchmark theo phần cứng: chọn password KDF phù hợp với máy chủ thực tế

**Chương:** Benchmark  
**Chủ đề:** Benchmark theo phần cứng  
**Phạm vi module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt và PBKDF2; dùng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao cùng một password KDF có hiệu năng khác nhau trên CPU, RAM, kiến trúc và môi trường triển khai khác nhau.
2. Nhận biết các yếu tố phần cứng ảnh hưởng đến Argon2id, bcrypt, scrypt và PBKDF2: CPU microarchitecture, instruction set, cache, RAM bandwidth, NUMA và giới hạn năng lượng/nhiệt.
3. Thiết kế benchmark công bằng giữa các KDF mà không nhầm lẫn tham số cost hoặc làm suy yếu security profile để đạt tốc độ.
4. Phân biệt thời gian hash, verify, wall-clock latency, CPU time, throughput, memory footprint và p95/p99.
5. Benchmark trên máy vật lý, VM, container và cloud instance có cấu hình gần production.
6. Đo riêng hiệu năng đơn request, tải đồng thời, mixed workload và peak traffic.
7. Tạo báo cáo benchmark có thể tái lập với cấu hình phần cứng, OS, runtime, thư viện, KDF parameters và ngày đo.
8. Đọc kết quả để chọn work factor đáp ứng security policy, latency SLO, CPU/RAM budget và khả năng chống KDF DoS.
9. Xác định khi nào cần benchmark lại sau khi thay CPU, RAM, runtime, container quota, thư viện hoặc cloud instance family.
10. Sử dụng ví dụ Python để đo hash/verify của Argon2id, bcrypt, scrypt và PBKDF2 mà không in password hoặc verifier.

## 1. Vì sao phải benchmark theo phần cứng?

Password KDF được thiết kế để tiêu tốn tài nguyên có chủ đích. Khi lưu password, server tạo verifier bằng một thuật toán và work factor đã chọn. Khi login, server phải chạy lại phép tính tương ứng để kiểm tra password người dùng nhập.

Một cấu hình có thể chạy nhanh trên laptop developer nhưng chậm trên container production vì:

- Laptop có CPU desktop xung cao, trong khi container chạy trên CPU cloud chia sẻ.
- Máy developer có RAM nhiều kênh và băng thông cao; VM production có giới hạn memory bandwidth.
- Container bị CPU quota hoặc memory limit.
- Cloud instance có CPU generation khác nhau dù cùng số vCPU.
- Native library được biên dịch với compiler flags hoặc instruction set khác.
- Runtime, kernel, hypervisor và scheduler tạo overhead khác nhau.
- CPU bị thermal throttling hoặc giới hạn năng lượng trong sustained load.
- Nhiều request KDF đồng thời cạnh tranh cache, RAM và CPU.

Do đó, **tốc độ của KDF không phải một hằng số của thuật toán**. Nó là kết quả của thuật toán, parameters, implementation, input profile, hardware và workload cụ thể.

### Hai quyết định khác nhau

Benchmark hỗ trợ hai quyết định:

1. **Security profile:** chọn thuật toán và parameters đáp ứng chính sách chống offline guessing.
2. **Deployment capacity:** xác định phần cứng, concurrency và số instance cần để phục vụ login trong SLO.

Không đảo thứ tự bằng cách chọn cost thấp nhất để vừa với một máy chủ hiện có. Nếu phần cứng không đáp ứng security profile, cần thay đổi capacity hoặc kiến trúc phục vụ, không tự động làm yếu password verifier.

## 2. Phần cứng tác động đến KDF như thế nào?

### CPU architecture và microarchitecture

Các CPU khác nhau về:

- Số core vật lý và số hardware threads.
- Instruction pipeline, execution ports và cache hierarchy.
- SIMD/vector instructions.
- Tập lệnh hỗ trợ tăng tốc cryptographic primitives.
- Tần số base/turbo và giới hạn điện năng.
- Hiệu quả khi chạy nhiều tác vụ đồng thời.
- Hiệu năng mỗi core và khả năng duy trì tải dài.

Hai instance đều quảng cáo 8 vCPU không nhất thiết có cùng throughput KDF. vCPU là đơn vị cấp phát của nền tảng; nó không luôn tương đương một core vật lý độc lập.

### RAM và memory subsystem

Với Argon2id và scrypt, RAM là thành phần thiết kế quan trọng. Kết quả có thể phụ thuộc:

- Dung lượng RAM khả dụng.
- Số memory channels.
- Memory bandwidth.
- Memory latency.
- Cache size và cache miss rate.
- NUMA topology và vị trí cấp phát memory.
- Memory pressure do workload khác.
- Page faults, swapping và cgroup memory limits.

Một máy có CPU mạnh nhưng memory bandwidth thấp có thể không tăng throughput Argon2id tương ứng với số core.

### CPU cache

KDF memory-hard có working set lớn hơn cache. Cache vẫn có vai trò, nhưng không thể giả định toàn bộ memory cost nằm trong L1/L2/L3. Khi nhiều verify đồng thời, working sets có thể cạnh tranh cache và memory controller.

### NUMA

Trên server nhiều socket hoặc NUMA nodes, memory truy cập từ node khác có thể chậm hơn local memory. Thread placement, process affinity và allocator behavior có thể làm latency khác nhau giữa các lần benchmark.

### Nhiệt độ và power management

Turbo boost có thể giúp benchmark ngắn, nhưng sustained workload làm CPU nóng và giảm xung. Máy laptop có thể đạt kết quả tốt trong warm-up ngắn rồi chậm rõ rệt khi đo vài phút. Server cũng có thể bị giới hạn điện năng hoặc thermal policy.

**Benchmark chỉ kéo dài vài giây không đại diện cho tải login kéo dài.**

## 3. Bốn KDF phản ứng khác nhau với phần cứng

Không có một loại CPU duy nhất tối ưu cho tất cả password KDF. Hãy đo từng thuật toán trên hardware và implementation mục tiêu.

| KDF | Công việc chính | Phần cứng ảnh hưởng đáng chú ý | Điều cần đo |
| --- | --- | --- | --- |
| **Argon2id** | Memory-hard, nhiều pass trên memory blocks | RAM bandwidth/latency, CPU, cache, NUMA, parallelism | Wall latency, CPU time, peak memory, concurrency |
| **scrypt** | Memory-hard ROMix với Salsa20/8 | RAM capacity/bandwidth, cache, CPU | Peak memory, memory pressure, throughput |
| **bcrypt** | EksBlowfish key setup lặp nhiều vòng | Hiệu năng CPU/core, compiler/library implementation | Verify/hash latency, CPU utilization |
| **PBKDF2-HMAC** | Lặp PRF/HMAC theo số iterations | CPU, implementation HMAC, instruction acceleration | CPU time, throughput, latency distribution |

### Argon2id

Argon2id kết hợp đặc tính của Argon2i và Argon2d để cân bằng khả năng chống side-channel và chống tấn công song song trên GPU. Các tham số thường gặp:

- m: memory cost.
- t: time cost/số pass.
- p: parallelism.
- Salt và output length.

Tăng memory cost có thể làm giảm số verify chạy đồng thời trong một giới hạn RAM nhất định. Tăng time cost thường làm tăng công việc xử lý. Parallelism ảnh hưởng cách thuật toán phân chia lanes/threads; hiệu quả thực tế tùy CPU và thư viện.

Không kết luận p càng cao thì càng nhanh hoặc càng an toàn tuyến tính. Benchmark đầy đủ tuple m/t/p và concurrency.

### scrypt

scrypt dùng memory-hard ROMix và có các tham số N, r, p. Ước lượng memory lõi thường được biểu diễn gần đúng là 128 × N × r bytes, nhưng implementation còn có overhead. N, r, p phải được kiểm tra trước khi verify để encoded verifier bất thường không buộc ứng dụng cấp phát RAM quá mức.

Một máy có RAM bandwidth tốt có thể xử lý scrypt khác đáng kể so với VM bị giới hạn memory bandwidth.

### bcrypt

bcrypt có cost factor thường lưu trong encoded hash. Work lõi tăng gần theo cấp số nhân khi cost tăng một đơn vị. Nó chủ yếu gây tải CPU; số core, hiệu năng mỗi core và cách thư viện native được build có ảnh hưởng rõ.

Các triển khai bcrypt truyền thống có giới hạn input 72 bytes. Benchmark phải dùng cùng input profile với production và ghi nhận behavior của thư viện; tăng cost không khắc phục truncation.

### PBKDF2-HMAC

PBKDF2 lặp PRF như HMAC-SHA-256 theo số iterations. Nó thường chủ yếu tiêu thụ CPU. Thư viện native có thể được hưởng lợi từ tối ưu HMAC và instruction set trên một số CPU, nên hai thế hệ CPU có thể cho kết quả khác nhau dù cùng số core.

PBKDF2 không memory-hard như Argon2id/scrypt. Một kết quả PBKDF2 nhanh hơn trên một CPU không chứng minh nó có cùng khả năng chống GPU/ASIC.

## 4. Không so sánh trực tiếp các con số cost

Các tham số của KDF có ý nghĩa khác nhau:

| KDF | Ví dụ tham số | Không thể diễn giải như |
| --- | --- | --- |
| Argon2id | m=65536 KiB, t=3, p=1 | “Cost 3” tương đương bcrypt cost 3 |
| bcrypt | cost=12 | “12” tương đương 12 iterations |
| scrypt | N=32768, r=8, p=1 | “N=32768” tương đương 32768 PBKDF2 rounds |
| PBKDF2-HMAC | 600000 iterations | “600000” tương đương một mức Argon2 memory cost |

Các số trên chỉ minh họa cách biểu diễn tham số, **không phải một bảng cấu hình bảo mật tương đương**.

Một benchmark hợp lý phải:

1. Xác định security guidance/policy cho từng scheme.
2. Chọn một hoặc nhiều profile hợp lệ theo policy.
3. Benchmark từng profile trên hardware mục tiêu.
4. So sánh latency, CPU, RAM và throughput của các profile đó.
5. Loại bỏ cấu hình không đạt yêu cầu bảo mật, dù nó nhanh hơn.
6. Chọn phần cứng/capacity đáp ứng cả security và availability.

Không giảm iterations/memory/cost để làm bảng so sánh đẹp hơn. Không gọi hai cấu hình “tương đương bảo mật” chỉ vì chúng có cùng latency.

## 5. Xác định câu hỏi benchmark trước khi đo

Trước khi chạy benchmark, cần xác định mục tiêu cụ thể.

| Câu hỏi | Phép đo phù hợp |
| --- | --- |
| Một verify mất bao lâu trên một core? | Single-operation latency và CPU time |
| Một instance xử lý được bao nhiêu login? | Sustained throughput dưới concurrency |
| Argon2id có gây OOM không? | Peak RSS, memory pressure, concurrency |
| KDF có bị CPU throttling? | CPU quota/throttled time |
| Người dùng thấy chậm ở đâu? | Full login p50/p95/p99 |
| Rehash có tạo spike? | Mixed verify + new hash workload |
| Cloud instance A hay B tốt hơn? | Cùng profile, cùng harness, cùng tải |
| Có thể scale số replicas ra sao? | Per-instance capacity × replica budget, có headroom |
| Nâng library có thay hiệu năng không? | A/B benchmark cùng hardware và parameters |
| CPU mới có tăng tốc PBKDF2 không? | Cùng implementation/profile trên CPU khác |

Không chạy benchmark mà không biết kết quả sẽ được dùng để quyết định điều gì. Nếu chỉ cần latency đơn request, đừng suy ra throughput production từ một phép đo tuần tự.

## 6. Phân biệt hash time và verify time

Khi đăng ký hoặc đặt password mới, ứng dụng tạo verifier. Khi login, ứng dụng xác minh password candidate với verifier đã lưu.

| Operation | Nội dung | Cần benchmark? |
| --- | --- | --- |
| Hash/create | Tạo salt và derived verifier | Có |
| Verify | Tính lại KDF và so sánh kết quả | Có |
| Parse encoded verifier | Parse scheme, version và parameters | Có trong production path |
| Rehash decision | Kiểm tra verifier có cần upgrade không | Có thể đo riêng, thường rất nhỏ |
| CAS/database update | Ghi verifier mới và revision | Đo ở integration/full-flow |
| Full login | Lookup + verify + MFA/risk/session | Bắt buộc cho SLO sản phẩm |

Với nhiều KDF, hash và verify có lượng công việc KDF gần nhau khi dùng cùng parameters, nhưng API wrapper, parsing, random salt generation và comparison có thể tạo overhead khác. Không giả định hai operation hoàn toàn bằng nhau.

### Benchmark cả high-level API production dùng

Một low-level function có thể đo phần KDF thuần. Nhưng production thường dùng high-level API có encoded format, parser, validation, exception mapping và policy checks. Nên có cả:

- Microbenchmark low-level để hiểu cost của primitive.
- Benchmark API thực tế để đo code path production.
- End-to-end test để đo DB, network, MFA và session overhead.

## 7. Môi trường benchmark phải được mô tả đầy đủ

Một kết quả chỉ có ý nghĩa khi biết nó được đo ở đâu.

### CPU

Ghi lại:

- Vendor/model/family nếu có thể.
- Số socket, core vật lý và logical processors.
- vCPU quota và CPU affinity.
- Base/turbo frequency hoặc power policy nếu quan sát được.
- Instruction set flags liên quan.
- CPU generation và virtualization platform.

Không chỉ ghi “8 cores” nếu thực tế là 8 vCPU trên cloud VM.

### RAM

Ghi lại:

- Tổng RAM.
- RAM available cho process/container.
- Memory limit và memory reservation.
- Memory channels/speed nếu có thông tin.
- NUMA nodes.
- Swap policy.
- Peak RSS và memory pressure trong test.

### Runtime và software

Ghi lại:

- OS và kernel version.
- Container image/base image.
- Language runtime và version.
- KDF package/library version.
- Native crypto provider và build options.
- Compiler/build flags nếu tự build.
- Container CPU/memory quota.
- Benchmark harness commit/version.

### Cloud/VM

Ghi lại:

- Instance family/size.
- Dedicated/shared/burstable class nếu biết.
- CPU credit state với burstable instances.
- Region/zone.
- Hypervisor/host class nếu provider công bố.
- Autoscaling/placement behavior.
- Noisy-neighbor signals nếu có thể quan sát.

Không đưa secret, password, salt, verifier hoặc token vào benchmark report.

## 8. Benchmark laptop, VM, container và cloud không giống nhau

| Môi trường | Điểm cần chú ý |
| --- | --- |
| Laptop developer | Turbo ngắn hạn, thermal throttling, power saver, tác vụ nền |
| Workstation/server vật lý | NUMA, memory channels, BIOS power profile, CPU affinity |
| VM tự quản lý | vCPU scheduling, hypervisor, noisy neighbors |
| Container | CPU quota, throttling, memory limit, cgroup version |
| Cloud general purpose | Thế hệ CPU, shared host, instance family |
| Cloud burstable | CPU credits và hiệu năng suy giảm sau khi hết credits |
| Serverless | Cold start, runtime lifecycle, concurrency model, memory/CPU coupling |

### Container CPU quota

Một container được cấp 4 vCPU có thể bị throttle khi dùng hết quota trong period, dù host còn CPU rảnh. Điều này làm latency dao động và throughput thấp hơn kỳ vọng.

### Burst workloads

Cloud instance burstable có thể chạy nhanh trong thời gian ngắn nhờ CPU credits. Benchmark ngắn dễ tạo kết quả quá lạc quan. Hãy chạy sustained workload đủ lâu để quan sát khi credits giảm hoặc hết.

### Noisy neighbors

VM có thể chia sẻ host với workloads khác. Nếu kết quả thay đổi lớn giữa lần chạy, kiểm tra CPU steal time, throttling, host contention và scheduling. Không lấy một lần chạy bất thường làm baseline duy nhất.

## 9. Chuẩn hóa input và salt trong benchmark

Để so sánh công bằng:

- Dùng cùng một password fixture giả cho mọi scheme.
- Dùng input profile tương đương production, bao gồm encoding/normalization.
- Dùng salt đúng độ dài theo scheme/library và tạo salt mới khi benchmark hash.
- Với verify, tạo verifier một lần rồi đo nhiều lần xác minh cùng record.
- Không đưa password thật hoặc verifier production vào harness.
- Không dùng một salt rỗng hoặc salt cố định như cấu hình production.
- Không in password, salt hay derived digest trong output.

Một số điểm cần chú ý:

### Hash benchmark

Mỗi lần hash nên dùng salt ngẫu nhiên mới để phản ánh đường tạo verifier thực tế. Salt generation thường rất rẻ so với KDF, nhưng nếu production API tạo salt bên trong, hãy benchmark cả API đó.

### Verify benchmark

Để đo verify, tạo một verifier fixture hợp lệ trước. Sau đó đo nhiều lần verify candidate đúng. Nếu cần đo mismatch, tạo riêng benchmark với candidate sai; không trộn hai kết quả mà không ghi rõ.

### Input length

Password có độ dài khác nhau có thể ảnh hưởng một số implementation, đặc biệt bcrypt và input preprocessing. Ghi lại length bucket của fixture nhưng không ghi plaintext. Không dùng password quá ngắn làm benchmark duy nhất nếu production hỗ trợ passphrase dài.

## 10. Warm-up, repetitions và phân phối latency

Một lần đo không đủ để kết luận.

### Warm-up

Warm-up giúp loại bớt chi phí khởi tạo runtime, dynamic library, allocator, cache lạnh và JIT nếu có. Tuy nhiên không warm-up quá lâu đến mức vô tình che giấu cold-start behavior cần đo.

### Repetitions

Chạy đủ số lần để có phân phối. Báo cáo:

- Minimum: chỉ để tham khảo.
- p50/median: trải nghiệm điển hình.
- p95: tail latency quan trọng.
- p99: tail latency nghiêm trọng hơn.
- Mean: hữu ích cho tổng CPU demand, nhưng nhạy với outliers.
- Standard deviation hoặc spread: độ ổn định.

### Vì sao minimum không đại diện production?

Minimum thường xảy ra khi máy ít tải, cache nóng và CPU ở trạng thái thuận lợi. Người dùng thật trải nghiệm queue, scheduler, contention và network. Không chọn cost chỉ dựa trên best-case minimum.

### Repetitions không được làm máy quá nóng rồi dừng sớm

Ghi thời lượng test và quan sát thermal/power state. Một benchmark dài hơn có thể cho thấy CPU giảm xung hoặc memory pressure tăng; đó là dữ liệu có giá trị, không phải nhiễu cần xóa bỏ.

## 11. Single-thread và concurrent benchmark

Hai kiểu benchmark trả lời hai câu hỏi khác nhau.

### Single-thread/single-operation

- Đo latency của một phép hash/verify.
- Hữu ích để hiểu cost cơ bản và UX tối thiểu.
- Không phản ánh throughput toàn instance.
- Không cho biết RAM và CPU cạnh tranh ở peak.

### Concurrent/sustained

- Chạy nhiều phép KDF đồng thời.
- Đo throughput, queue, p95/p99, CPU và RAM.
- Phản ánh tốt hơn login peak.
- Phát hiện memory bandwidth bottleneck, CPU throttling và OOM.

### Không tăng concurrency vô hạn

Một phép KDF memory-hard có thể dùng hàng chục MiB hoặc hơn tùy policy. Tăng số workers có thể tăng throughput ban đầu rồi làm latency tăng mạnh, RAM bão hòa và hệ thống swap/OOM.

Tìm concurrency cap bằng load test theo SLO và resource budget, không bằng cách tăng threads tới khi máy không còn phản hồi.

## 12. CPU time, wall latency và throughput

Ba đại lượng không thể thay thế cho nhau:

| Chỉ số | Cách hiểu |
| --- | --- |
| CPU time | Tổng thời gian CPU thực thi cho operation |
| Wall-clock latency | Thời gian người gọi phải chờ |
| Throughput | Số operation hoàn tất trên giây |
| CPU utilization | Tỷ lệ CPU capacity đang dùng |
| Queue wait | Thời gian chờ worker trước KDF |
| In-flight | Số KDF đang chạy cùng lúc |

Một KDF có wall latency 200 ms không có nghĩa tiêu thụ chính xác 0,2 CPU-seconds. Nếu thư viện dùng nhiều threads, CPU time tổng có thể lớn hơn. Nếu process bị throttle hoặc chờ memory bandwidth, wall time có thể lớn hơn dù lượng CPU work không tăng tương ứng.

### Ví dụ capacity

Nếu benchmark đo một verify trung bình dùng 0,10 CPU-seconds và peak traffic là 50 verify/giây:

~~~text
CPU demand ≈ 50 × 0.10
           = 5 CPU-seconds/second
~~~

Đó là khoảng 5 core-equivalents dành cho KDF nếu workload ổn định và phép đo CPU time đúng. Nếu muốn giữ utilization dưới 65%, cần capacity lớn hơn 5 cores và còn phải tính web runtime, DB, TLS, MFA, telemetry cùng headroom.

Đây chỉ là ước lượng ban đầu. Dùng concurrent load test để xác nhận.

## 13. Memory benchmark cho Argon2id và scrypt

Đối với memory-hard KDF, peak memory per operation ảnh hưởng trực tiếp đến concurrency.

~~~text
KDF memory budget
= container memory limit
  − application baseline
  − other workloads
  − safety margin

Memory-based concurrency ceiling
≈ floor(KDF memory budget / measured peak memory per KDF)
~~~

Đây là trần sơ bộ; CPU, bandwidth, latency SLO và allocator overhead có thể buộc cap thấp hơn.

### Đo memory như thế nào?

- Peak RSS/working set của process.
- Container memory usage.
- cgroup memory.current/memory.peak nếu có.
- Major/minor page faults.
- Swap-in/swap-out.
- OOM kills và memory pressure.
- Memory bandwidth/cache counters nếu phần cứng và tooling hỗ trợ.

Không dùng tổng RAM của host làm memory budget cho một container. Container có thể có limit thấp hơn nhiều.

### Argon2id memory cost và observed RSS

Memory cost trong KDF là tham số thuật toán, không đồng nghĩa toàn bộ process RSS tăng đúng một con số duy nhất. Có runtime overhead, allocator, native library, thread stacks và các request khác. Hãy đo peak memory trong workload thực tế.

### scrypt memory

Ước lượng bộ nhớ lõi thường là 128 × N × r bytes cho một instance ROMix, nhưng implementation và p/concurrency có thể làm footprint tổng cao hơn. Kiểm tra semantics của thư viện và đo thật; đừng chỉ dựa vào công thức.

## 14. CPU counters và profiling

Nếu có quyền trên môi trường benchmark, hardware performance counters giúp hiểu vì sao một KDF chậm:

- Cycles và instructions.
- Instructions per cycle (IPC).
- Cache references/misses.
- Branch misses.
- Context switches.
- CPU migrations.
- Page faults.
- CPU steal/throttled time.
- Memory bandwidth hoặc uncore counters nếu được hỗ trợ.

### Công cụ theo nền tảng

- Linux: perf, time, pidstat, vmstat và cgroup metrics.
- Windows: Performance Monitor, ETW/WPA và công cụ profiling phù hợp.
- macOS: Instruments và Activity Monitor cho quan sát cơ bản.
- Cloud: provider metrics cho CPU credits, throttling, memory và instance health.

Ví dụ Linux minh họa:

~~~bash
/usr/bin/time -v python benchmark_password_kdf.py
perf stat -e cycles,instructions,cache-misses,context-switches \
  python benchmark_password_kdf.py
~~~

Các counter và quyền truy cập phụ thuộc kernel, CPU và cấu hình hệ thống. Không phải mọi môi trường cloud/container đều cho phép perf counters. Không chạy profiling nặng trên production nếu chưa có kế hoạch.

## 15. Tách benchmark primitive và benchmark full login

Microbenchmark KDF đo phần mật mã, nhưng login thật có thêm:

~~~text
HTTP parsing
  → rate limit/admission
  → DB lookup
  → parse verifier
  → KDF verify
  → optional rehash
  → MFA/risk check
  → session issuance
  → response
~~~

Nếu chỉ đo KDF, không thể suy ra full login latency. Nếu full login chậm, cũng không nên kết luận KDF là bottleneck mà chưa tách span/timing.

Nên có ba tầng:

1. **KDF microbenchmark:** hash/verify và resource cost thuần.
2. **Auth service benchmark:** DB lookup, policy checks, worker pool, rehash và KDF.
3. **End-to-end benchmark:** client, network, gateway, MFA, session store và toàn bộ latency.

Đảm bảo tracing không thu password, reset token hoặc encoded verifier.

## 16. Benchmark theo production request mix

Traffic thực tế không phải mọi request đều là một Argon2id verify giống nhau.

Một mix có thể gồm:

- Login current Argon2id.
- Login legacy bcrypt/scrypt/PBKDF2.
- Login thành công cần rehash.
- Login sai password.
- Signup.
- Password reset.
- Password change.
- Account không tồn tại nếu dùng dummy verifier.
- MFA challenge và session issuance.

### Vì sao mix quan trọng?

Một request legacy thành công có thể chạy verify cũ và tạo hash mới. Signup/reset tạo hash mới. Một burst reset sau incident có thể gây tải khác hẳn login bình thường.

Benchmark chỉ có verify current hash có thể đánh giá thấp CPU/RAM demand khi migration hoặc recovery campaign diễn ra.

### Báo cáo request mix

Ghi tỷ lệ từng loại operation trong test. Dùng synthetic accounts đại diện scheme/cost buckets; không lấy credential dump production làm dataset benchmark.

## 17. Chọn hardware: không chỉ nhìn số core

Một bảng so sánh phần cứng nên có:

| Thuộc tính | Instance A | Instance B | Instance C |
| --- | --- | --- | --- |
| CPU generation/model | Ghi thực tế | Ghi thực tế | Ghi thực tế |
| vCPU / physical cores | Ghi rõ loại | Ghi rõ loại | Ghi rõ loại |
| RAM | Dung lượng | Dung lượng | Dung lượng |
| Memory bandwidth | Nếu đo được | Nếu đo được | Nếu đo được |
| NUMA | Topology | Topology | Topology |
| CPU quota/throttle | Quan sát | Quan sát | Quan sát |
| Runtime/library | Cùng version | Cùng version | Cùng version |
| Argon2id profile | Cùng tuple | Cùng tuple | Cùng tuple |
| bcrypt profile | Cùng cost | Cùng cost | Cùng cost |
| scrypt profile | Cùng N/r/p | Cùng N/r/p | Cùng N/r/p |
| PBKDF2 profile | Cùng PRF/iterations | Cùng PRF/iterations | Cùng PRF/iterations |
| p95 verify latency | Đo | Đo | Đo |
| Verify throughput | Đo | Đo | Đo |
| Peak RSS | Đo | Đo | Đo |
| CPU-seconds/op | Đo | Đo | Đo |

Chỉ thay đổi hardware trong phép so sánh A/B; giữ nguyên KDF parameters, library version, runtime, input profile, repetitions và concurrency. Nếu thay nhiều biến cùng lúc, không biết nguyên nhân cải thiện.

## 18. Benchmark cloud instances và CPU credits

Cloud instance cùng số vCPU có thể khác CPU generation, memory bandwidth, dedicated/shared characteristics và quota. Burstable instance có thể dùng CPU credits để tăng tốc trong một khoảng thời gian.

### Test burstable đúng cách

1. Ghi trạng thái CPU credits trước test.
2. Chạy warm-up và sustained workload.
3. Theo dõi credits trong khi test.
4. Ghi CPU throttling/credit exhaustion.
5. Đo latency và throughput trước/sau khi credits giảm.
6. Lặp lại trong điều kiện tương đương.

Nếu benchmark chạy lúc credits đầy và dừng trước khi credits giảm, kết quả không đại diện sustained peak.

### Region và placement

Instance family giống nhau ở region khác nhau có thể được đặt trên hardware generation khác nhau theo thời điểm. Ghi region/zone và quan sát thông tin CPU thực tế khi provider cho phép.

Không đưa thông tin instance nội bộ nhạy cảm hoặc account IDs vào public benchmark report.

## 19. Benchmark container và orchestration

Trong Kubernetes/container runtime:

- CPU request là mức scheduler dùng để đặt workload, không nhất thiết là hard cap.
- CPU limit có thể tạo throttling khi process vượt quota.
- Memory limit có thể khiến container bị OOMKilled.
- Pod density và noisy neighbors ảnh hưởng kết quả.
- Node autoscaling và scheduling có thể thay đổi hardware giữa các lần chạy.
- Sidecars/telemetry agents tiêu thụ resource chung.
- CPU pinning/Guaranteed QoS có thể làm kết quả khác BestEffort/Burstable QoS.

### Ghi lại

- Pod CPU request/limit.
- Pod memory request/limit.
- Node instance type và CPU model.
- Container runtime/kernel/cgroup version.
- Number of replicas và worker cap.
- Sidecar resource usage.
- CPU throttled periods/time.
- Pod restart/OOM events.
- Placement/NUMA nếu quan sát được.

Benchmark trên máy host rồi áp kết quả trực tiếp cho container có quota thấp hơn là một lỗi phổ biến.

## 20. Python benchmark harness: Argon2id, bcrypt, scrypt và PBKDF2

Ví dụ dưới đây đo riêng hash và verify latency bằng thư viện thực tế. Nó dùng password fixture giả, salt ngẫu nhiên mới cho mỗi lần hash và không in password, salt, digest hoặc encoded verifier.

Cài các dependency ngoài standard library:

~~~bash
python -m pip install argon2-cffi bcrypt
~~~

### Script

~~~python
import argparse
import hashlib
import hmac
import json
import math
import platform
import secrets
import statistics
import sys
import time

import bcrypt
from argon2.low_level import Type, hash_secret_raw


def percentile_ms(values, percentile):
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index] / 1_000_000


def measure(operation, warmups, repetitions):
    for _ in range(warmups):
        operation()

    samples_ns = []
    for _ in range(repetitions):
        start = time.perf_counter_ns()
        operation()
        samples_ns.append(time.perf_counter_ns() - start)

    total_seconds = sum(samples_ns) / 1_000_000_000
    return {
        "samples": len(samples_ns),
        "p50_ms": percentile_ms(samples_ns, 0.50),
        "p95_ms": percentile_ms(samples_ns, 0.95),
        "p99_ms": percentile_ms(samples_ns, 0.99),
        "mean_ms": statistics.mean(samples_ns) / 1_000_000,
        "throughput_ops_s": len(samples_ns) / total_seconds,
    }


def build_argon2id(args, password):
    def create():
        salt = secrets.token_bytes(16)
        digest = hash_secret_raw(
            secret=password,
            salt=salt,
            time_cost=args.argon_time,
            memory_cost=args.argon_memory_kib,
            parallelism=args.argon_parallelism,
            hash_len=32,
            type=Type.ID,
        )
        return salt, digest

    record = create()

    def verify():
        salt, expected = record
        actual = hash_secret_raw(
            secret=password,
            salt=salt,
            time_cost=args.argon_time,
            memory_cost=args.argon_memory_kib,
            parallelism=args.argon_parallelism,
            hash_len=32,
            type=Type.ID,
        )
        if not hmac.compare_digest(actual, expected):
            raise RuntimeError("Argon2id fixture verification failed")

    return create, verify


def build_bcrypt(args, password):
    def create():
        return bcrypt.hashpw(
            password,
            bcrypt.gensalt(rounds=args.bcrypt_cost),
        )

    record = create()

    def verify():
        if not bcrypt.checkpw(password, record):
            raise RuntimeError("bcrypt fixture verification failed")

    return create, verify


def build_scrypt(args, password):
    def derive(salt):
        return hashlib.scrypt(
            password,
            salt=salt,
            n=args.scrypt_n,
            r=args.scrypt_r,
            p=args.scrypt_p,
            dklen=32,
            maxmem=args.scrypt_maxmem,
        )

    def create():
        salt = secrets.token_bytes(16)
        return salt, derive(salt)

    record = create()

    def verify():
        salt, expected = record
        actual = derive(salt)
        if not hmac.compare_digest(actual, expected):
            raise RuntimeError("scrypt fixture verification failed")

    return create, verify


def build_pbkdf2(args, password):
    def derive(salt):
        return hashlib.pbkdf2_hmac(
            "sha256",
            password,
            salt,
            args.pbkdf2_iterations,
            dklen=32,
        )

    def create():
        salt = secrets.token_bytes(16)
        return salt, derive(salt)

    record = create()

    def verify():
        salt, expected = record
        actual = derive(salt)
        if not hmac.compare_digest(actual, expected):
            raise RuntimeError("PBKDF2 fixture verification failed")

    return create, verify


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--warmups", type=int, default=3)
    parser.add_argument("--repetitions", type=int, default=30)

    # These are sample benchmark settings only, not universal policy.
    parser.add_argument("--argon-memory-kib", type=int, default=65536)
    parser.add_argument("--argon-time", type=int, default=3)
    parser.add_argument("--argon-parallelism", type=int, default=1)
    parser.add_argument("--bcrypt-cost", type=int, default=12)
    parser.add_argument("--scrypt-n", type=int, default=2**15)
    parser.add_argument("--scrypt-r", type=int, default=8)
    parser.add_argument("--scrypt-p", type=int, default=1)
    parser.add_argument("--scrypt-maxmem", type=int, default=256 * 1024 * 1024)
    parser.add_argument("--pbkdf2-iterations", type=int, default=600000)
    args = parser.parse_args()

    if args.warmups < 0 or args.repetitions < 10:
        parser.error("Use non-negative warmups and at least 10 repetitions")

    # Synthetic fixture only. Never replace this with a real user password.
    password = b"benchmark-only-password-fixture"

    cases = {
        "argon2id": build_argon2id(args, password),
        "bcrypt": build_bcrypt(args, password),
        "scrypt": build_scrypt(args, password),
        "pbkdf2_hmac_sha256": build_pbkdf2(args, password),
    }

    report = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "warmups": args.warmups,
        "repetitions": args.repetitions,
        "parameters": {
            "argon2id": {
                "memory_kib": args.argon_memory_kib,
                "time_cost": args.argon_time,
                "parallelism": args.argon_parallelism,
            },
            "bcrypt": {"cost": args.bcrypt_cost},
            "scrypt": {
                "n": args.scrypt_n,
                "r": args.scrypt_r,
                "p": args.scrypt_p,
            },
            "pbkdf2_hmac_sha256": {
                "iterations": args.pbkdf2_iterations
            },
        },
        "results": {},
    }

    for name, (create, verify) in cases.items():
        report["results"][name] = {
            "hash": measure(create, args.warmups, args.repetitions),
            "verify": measure(verify, args.warmups, args.repetitions),
        }

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
~~~

### Cách đọc kết quả

- p50/p95/p99 là latency của operation trong lần chạy tuần tự.
- throughput ở script là số operation hoàn tất chia tổng thời gian đo; nó không phải throughput production dưới concurrency.
- Hash dùng salt mới mỗi lần.
- Verify dùng một verifier fixture đã tạo trước.
- Script không đo peak RSS, CPU throttling, memory bandwidth hoặc full login.
- Processor string có thể trống hoặc không đủ mô tả CPU; bổ sung hardware inventory từ hệ điều hành/cloud.
- Script là baseline để so sánh cùng máy và cùng cấu hình; cần bổ sung load generator cho concurrent benchmark.

**Không dùng sample parameters trong script làm khuyến nghị bảo mật cho production.** Xác định profile theo guidance hiện hành, policy tổ chức và threat model trước khi benchmark.

## 21. Cách chạy benchmark công bằng

Một lần chạy đơn giản:

~~~bash
python benchmark_password_kdf.py --warmups 5 --repetitions 100
~~~

Chạy từng hardware class với:

- Cùng source/harness version.
- Cùng Python/runtime version.
- Cùng versions của argon2-cffi và bcrypt.
- Cùng KDF parameters.
- Cùng input fixture và input profile.
- Cùng số warmups/repetitions.
- Cùng concurrency cho mỗi phép so sánh.
- Cùng container limits hoặc ghi rõ khác biệt.
- Cùng thời lượng sustained load.
- Cùng điều kiện power/thermal nếu có thể.

### Chạy lặp lại

Nên chạy nhiều lượt độc lập, lưu timestamp và điều kiện máy. Nếu kết quả giữa các lượt dao động mạnh, điều tra CPU contention, thermal, credits, garbage collection, scheduler hoặc background workloads trước khi lấy trung bình.

Không xóa các lần chạy chậm chỉ vì chúng làm kết quả kém đẹp. Ghi outlier và lý do loại trừ nếu có bằng chứng.

## 22. Benchmark concurrent bằng load generator

Harness tuần tự không trả lời instance phục vụ được bao nhiêu verify/giây khi nhiều request đồng thời.

Một load test concurrency nên:

1. Tạo pool account fixtures cho từng scheme/cost bucket.
2. Sinh candidate password giả tương ứng.
3. Gửi verify requests qua cùng API/worker path production.
4. Giới hạn offered rate và concurrency.
5. Ghi latency histogram, accepted/rejected rate và throughput.
6. Theo dõi CPU/RAM/throttling/queue.
7. Tăng tải theo các bước có kiểm soát.
8. Dừng trước ngưỡng gây OOM hoặc làm hỏng môi trường.
9. Kiểm tra hệ thống phục hồi queue sau burst.
10. Lặp lại với request mix có rehash/signup/reset.

### Không chỉ đo throughput tối đa

Throughput tối đa có thể đạt được khi p99 đã vượt xa SLO và hệ thống gần OOM. Capacity vận hành nên là throughput đạt được **trong giới hạn latency, error rate, CPU/RAM headroom và security policy**.

### Offered load và achieved throughput

- Offered load: số request load generator gửi.
- Accepted load: số request được admission cho chạy.
- Completed throughput: số operation hoàn tất.
- Rejected/throttled: số bị chặn trước KDF.
- Queue depth: backlog đang chờ.

Nếu chỉ báo completed throughput mà không báo offered/rejected, một hệ thống từ chối phần lớn traffic có thể trông như đang hoạt động ổn định.

## 23. Thiết kế ma trận benchmark

Một ma trận nên thay đổi từng yếu tố có kiểm soát.

| Trục | Các biến thể |
| --- | --- |
| Hardware | CPU generation A/B, instance family A/B |
| Memory | RAM size, bandwidth class, NUMA layout |
| Deployment | Bare metal, VM, container |
| KDF | Argon2id, bcrypt, scrypt, PBKDF2 |
| Parameters | Các profile đã được security policy phê duyệt |
| Operation | Hash, verify, full login |
| Concurrency | 1, 2, 4, 8, 16 hoặc theo capacity |
| Load shape | Steady, burst, mixed workload |
| Runtime | Version được hỗ trợ và version ứng viên |
| Library | Current và candidate upgrade |
| Resource cap | CPU quota/memory limit production |
| Duration | Short baseline và sustained run |

Không chạy tất cả tổ hợp nếu chi phí quá lớn. Chọn ma trận theo câu hỏi cụ thể, giữ nguyên các biến không cần thay đổi và lưu cấu hình chính xác.

## 24. Đọc kết quả: latency, throughput và resource cost

Một báo cáo benchmark nên có bảng riêng cho từng scheme/profile.

| Hardware | Scheme/profile | Hash p95 | Verify p95 | Verify p99 | Verify/s | CPU/op | Peak RSS |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Instance A | Argon2id profile A | Đo | Đo | Đo | Đo | Đo | Đo |
| Instance A | bcrypt profile B | Đo | Đo | Đo | Đo | Đo | Đo |
| Instance A | scrypt profile C | Đo | Đo | Đo | Đo | Đo | Đo |
| Instance A | PBKDF2 profile D | Đo | Đo | Đo | Đo | Đo | Đo |
| Instance B | Cùng các profile | Đo | Đo | Đo | Đo | Đo | Đo |

Đây là template, không phải kết quả benchmark giả định.

### Đọc các dấu hiệu

- **Latency tăng, CPU gần bão hòa:** có thể thiếu CPU capacity hoặc contention.
- **Latency tăng, CPU thấp, RAM pressure cao:** kiểm tra memory bandwidth, swapping, NUMA và KDF concurrency.
- **Throughput plateau khi concurrency tăng:** có thể chạm CPU, RAM, memory bandwidth hoặc pool limit.
- **p99 tăng nhanh hơn p50:** queueing, contention hoặc noisy neighbors.
- **KDF latency ổn nhưng full login chậm:** xem DB, network, MFA, session store và rate-limit service.
- **Hash nhanh nhưng verify chậm:** kiểm tra API path, parsing, comparison và input profile; không giả định điều này là behavior của KDF.
- **Lượt chạy đầu chậm hơn:** có thể do cold-start, library initialization hoặc cache/CPU state.

Không suy ra nguyên nhân chỉ từ một metric; dùng profile/counters và benchmark A/B.

## 25. Chọn phần cứng dựa trên security profile và SLO

Một quy trình quyết định:

1. Xác định security profile được phê duyệt cho password verifier mới.
2. Benchmark profile đó trên từng hardware candidate.
3. Đo verify và hash latency, throughput, CPU-seconds và peak memory.
4. Đo concurrency ở mức latency SLO.
5. Tính capacity theo peak login, signup, reset, change và rehash traffic.
6. Dành headroom cho burst, failure và autoscaling.
7. So sánh chi phí mỗi instance với số replicas cần thiết.
8. Kiểm tra instance behavior khi sustained load, credits và thermal state.
9. Chọn hardware đáp ứng SLO mà không hạ KDF policy.
10. Lưu baseline để benchmark lại sau thay đổi.

### Cost per login

Có thể ước lượng chi phí hạ tầng:

~~~text
KDF CPU cost per login
≈ CPU-seconds per verify
  × CPU price per second

Monthly KDF CPU demand
≈ average verifies per second
  × CPU-seconds per verify
  × seconds per month
~~~

Đây chỉ là một phần chi phí. Thêm memory, instance idle capacity, replicas dự phòng, network, database, KMS, observability và peak headroom. Không tối ưu chi phí bằng cách làm yếu work factor mà không có security approval.

## 26. Benchmark rehash và migration

Khi nâng bcrypt/PBKDF2/scrypt legacy sang Argon2id, một login thành công có thể thực hiện:

~~~text
lookup old verifier
  → verify old KDF
  → create new Argon2id verifier
  → CAS update credential revision
~~~

Benchmark riêng:

- Verify legacy theo từng cost bucket.
- Hash target Argon2id.
- Combined verify + rehash.
- CAS/database update.
- Rehash rate khi nhiều account legacy login cùng lúc.
- CPU/RAM/latency khi migration song song với traffic bình thường.

### Không batch rehash bằng hash cũ

Password KDF một chiều không thể chuyển trực tiếp một verifier bcrypt thành verifier Argon2id mà không biết password candidate. Rehash cần password người dùng vừa nhập sau khi verify thành công, hoặc một flow đặt password mới.

Không lưu plaintext password trong queue để đợi CPU rảnh. Giới hạn rehash concurrency và thực hiện trong flow đã xác minh theo policy.

## 27. Reproducibility: lưu benchmark report như một artifact kỹ thuật

Một báo cáo có thể chứa:

~~~yaml
benchmark:
  id: auth-kdf-hw-2026-01
  date_utc: "2026-01-15"
  harness_version: "git-commit-or-release"
  environment:
    provider: "example-cloud"
    region: "example-region"
    instance_type: "example-instance"
    cpu_model: "reported-cpu-model"
    vcpu: 8
    memory_gib: 16
    os: "reported-os-version"
    kernel: "reported-kernel-version"
    runtime: "Python 3.x"
    container_cpu_limit: "8"
    container_memory_limit: "16Gi"
  library_versions:
    argon2_cffi: "record-exact-version"
    bcrypt: "record-exact-version"
    openssl: "record-exact-version"
  workload:
    operation: "verify"
    warmups: 5
    repetitions: 100
    concurrency: 8
    duration_seconds: 300
  policy:
    target_policy_id: "kdf-policy-vN"
    parameters_ref: "approved-profile-reference"
  measurements:
    p50_ms: "measured-value"
    p95_ms: "measured-value"
    p99_ms: "measured-value"
    throughput_per_second: "measured-value"
    cpu_seconds_per_operation: "measured-value"
    peak_rss_mib: "measured-value"
  notes:
    - "record throttling, noisy-neighbor and thermal conditions"
~~~

Các giá trị là placeholder. Dùng số đo thật, không điền dữ liệu giả để làm báo cáo trông hoàn chỉnh.

### Report không được chứa

- Password fixture plaintext.
- Password thật.
- Encoded verifier.
- Salt hoặc digest.
- Pepper, KMS keys hoặc token.
- Account identifiers thật.
- Production database dumps.

Có thể ghi password length bucket hoặc fixture ID không nhạy cảm thay vì plaintext.

## 28. Khi nào cần benchmark lại?

Benchmark lại khi có thay đổi đáng kể:

- CPU generation hoặc cloud instance family.
- vCPU count/quota hoặc container limit.
- RAM, memory channels hoặc NUMA layout.
- OS/kernel/container base image.
- Language runtime.
- Argon2/bcrypt/scrypt/PBKDF2 library version.
- Native crypto provider/compiler flags.
- KDF target parameters.
- Concurrency/worker pool.
- Login request mix hoặc rehash rate.
- Region/placement model.
- CPU power policy hoặc burstable credit model.

Không nhất thiết benchmark toàn bộ mọi tổ hợp sau mỗi bản vá nhỏ. Nhưng cần xác định thay đổi có thể tác động tới KDF path hay resource scheduling không; nếu có, chạy regression benchmark tương ứng.

### Performance regression gate

Có thể đặt ngưỡng nội bộ cho:

- p95/p99 verify latency.
- Throughput ở concurrency mục tiêu.
- Peak memory.
- CPU-seconds per operation.
- Queue wait/rejection rate.
- Full login latency.

Ngưỡng phải dựa baseline production-like và SLO, không sao chép một con số chung từ dự án khác.

## 29. Những sai lầm phổ biến khi benchmark password KDF

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Benchmark trên laptop rồi suy ra production | Hardware/power khác | Đo trên production-like hardware |
| So số cost giữa các KDF | Tham số không cùng ý nghĩa | So profile được security policy phê duyệt |
| Chọn cấu hình nhanh nhất dù cost quá thấp | Làm yếu offline-guessing resistance | Security gate trước performance |
| Chỉ đo một lần | Nhiễu và outlier | Warm-up và repetitions |
| Chỉ báo minimum | Best case không đại diện | Báo p50/p95/p99 và mean |
| Chỉ đo single-thread | Không biết capacity concurrency | Concurrent sustained test |
| Chỉ đo throughput tối đa | Có thể vượt SLO/OOM | Throughput trong resource/SLO budget |
| Bỏ qua RAM | Argon2id/scrypt có thể OOM | Peak RSS và memory budget |
| Bỏ qua CPU quota | Container bị throttling | Ghi cgroup limits/counters |
| Bỏ qua CPU credits | Burstable instance chỉ nhanh ngắn hạn | Sustained test |
| Không ghi library version | Không tái lập được | Pin và report version |
| Dùng salt cố định cho hash benchmark | Không phản ánh salt generation | Salt ngẫu nhiên mỗi lần hash |
| Dùng production passwords | Rò bí mật | Synthetic fixtures |
| In verifier trong output | Tạo thêm credential copy | Chỉ in timing/metadata |
| Không tách hash và verify | Không biết operation nào chậm | Benchmark riêng |
| Chỉ benchmark KDF, kết luận full login | Bỏ DB/MFA/network | End-to-end benchmark |
| Bỏ rehash traffic | Đánh giá thấp peak CPU/RAM | Mixed workload |
| Tăng concurrency tới OOM | Không tìm capacity vận hành | Dừng theo safety thresholds |
| Xóa outlier không giải thích | Che noisy neighbor/throttling | Giữ và ghi nguyên nhân |
| So hardware nhưng đổi library cùng lúc | Không biết biến nào tạo khác biệt | Thay một biến mỗi phép A/B |
| Chạy test quá ngắn | Bỏ qua thermal/CPU credits | Sustained run |
| Không ghi region/instance class | Kết quả khó lặp | Ghi environment metadata |
| Dùng VM replica stale để giảm cost | Sai semantics auth trong load test | Dùng authoritative path tương đương |
| Hạ work factor để đạt SLO | Security downgrade | Tăng capacity/tối ưu vận hành |

## 30. Bài tập tình huống

Một nhóm phát triển đang chọn hardware cho authentication service. Họ benchmark Argon2id trên laptop developer và một cloud VM. Laptop cho kết quả nhanh hơn đáng kể. Cloud VM có 8 vCPU và 16 GiB RAM, nhưng container bị CPU limit 4 vCPU. Một benchmark chạy 20 giây đạt latency tốt; khi sustained load 10 phút, p99 tăng và CPU throttling xuất hiện.

### Câu hỏi 1. Có thể kết luận laptop là lựa chọn production tốt hơn không?

**Gợi ý:** Không. Cần so sánh hardware, CPU quota, runtime, library, parameters, concurrency và môi trường tương đương production.

### Câu hỏi 2. Vì sao ghi 8 vCPU là chưa đủ?

**Gợi ý:** Container chỉ được cấp 4 vCPU theo limit. Cần ghi cả host/VM vCPU và effective container quota.

### Câu hỏi 3. Vì sao benchmark 20 giây có thể quá lạc quan?

**Gợi ý:** Chưa phản ánh thermal state, sustained CPU throttling, memory pressure hoặc CPU credits.

### Câu hỏi 4. Có nên giảm Argon2id memory/time cost để p99 trở lại thấp?

**Gợi ý:** Không tự ý. Giữ security profile, đo bottleneck, giới hạn concurrency và tăng capacity hoặc chọn hardware phù hợp.

### Câu hỏi 5. Nếu Argon2id p95 tốt nhưng peak RSS tăng mạnh khi 16 workers, điều gì cần làm?

**Gợi ý:** Xác định memory-based concurrency ceiling, test các mức concurrency thấp hơn và đặt KDF worker cap theo cả RAM lẫn CPU.

### Câu hỏi 6. Có thể so bcrypt cost 12 với PBKDF2 600000 iterations bằng cách nhìn con số không?

**Gợi ý:** Không. Các tham số có ý nghĩa khác nhau; benchmark từng profile đã được phê duyệt.

### Câu hỏi 7. Tại sao phải đo rehash?

**Gợi ý:** Legacy login có thể verify old KDF rồi tạo verifier mới, làm tăng CPU/RAM và DB writes.

### Câu hỏi 8. Một kết quả benchmark nên ghi những metadata nào?

**Gợi ý:** CPU model/vCPU quota, RAM, OS/kernel, runtime, library versions, parameters, input profile, warmups/repetitions, concurrency, duration, latency, throughput, CPU và peak memory.

### Câu hỏi 9. Nếu kết quả hai lượt benchmark dao động 30%, có nên lấy lượt nhanh hơn?

**Gợi ý:** Không. Điều tra noisy neighbors, throttling, thermal, CPU credits, scheduling và workload nền; giữ lại cả dữ liệu/outlier có giải thích.

### Câu hỏi 10. Một benchmark KDF tốt có thay thế full login load test không?

**Gợi ý:** Không. Full login còn DB, rate limit, MFA, network, session issuance và side effects.

## 31. Câu hỏi tự kiểm tra

**1. Vì sao cùng một KDF chạy khác tốc độ trên hai máy?**  
Do CPU microarchitecture, RAM, cache, NUMA, quota, runtime, library và workload khác nhau.

**2. Argon2id và scrypt cần đo ngoài CPU điều gì?**  
Peak RAM, memory bandwidth/pressure và concurrency.

**3. Vì sao không so trực tiếp bcrypt cost với PBKDF2 iterations?**  
Các tham số biểu diễn lượng công việc khác nhau và không tạo equivalence bảo mật.

**4. Vì sao benchmark laptop không đại diện cloud container?**  
Cloud có CPU generation, vCPU scheduling, quota, memory limits và noisy neighbors khác.

**5. Warm-up có tác dụng gì?**  
Giảm ảnh hưởng khởi tạo runtime/library và một số cold-start effects, nhưng không được che sustained behavior.

**6. Vì sao phải đo p95/p99?**  
Tail latency cho thấy queueing, contention và request chậm mà mean/minimum có thể che khuất.

**7. Hash và verify có cần benchmark riêng không?**  
Có. API path, salt generation, parsing và comparison có thể tạo overhead khác nhau.

**8. Throughput tối đa có phải capacity production không?**  
Không nếu nó đạt được khi p99 vượt SLO hoặc CPU/RAM gần cạn.

**9. Vì sao container CPU limit quan trọng?**  
Process bị throttle khi vượt quota, dù host còn CPU.

**10. CPU credits ảnh hưởng benchmark burstable instance thế nào?**  
Test ngắn có thể nhanh khi credits đầy; sustained test cho thấy hiệu năng sau khi credits giảm.

**11. Tại sao benchmark cần ghi library version?**  
Implementation và native optimization thay đổi theo version, ảnh hưởng kết quả.

**12. Có nên dùng production password trong benchmark không?**  
Không. Dùng synthetic fixture, không in password/hash/salt.

**13. Vì sao cần concurrent benchmark?**  
Để thấy throughput, queue, memory pressure và tail latency khi nhiều login chạy cùng lúc.

**14. Vì sao phải benchmark rehash?**  
Một request legacy có thể chạy verify và tạo hash mới, gần gấp đôi công việc KDF.

**15. Khi nào cần benchmark lại?**  
Khi thay hardware, quota, RAM, runtime, library, KDF parameters, concurrency hoặc request mix có ảnh hưởng.

**16. Nếu hardware không đạt SLO với security profile đã duyệt, nên làm gì?**  
Tăng capacity, điều chỉnh worker/queue hoặc chọn hardware khác; không tự hạ work factor.

## Ghi nhớ cốt lõi

**Benchmark password KDF phải gắn với phần cứng và môi trường triển khai thật.** Argon2id/scrypt nhạy với RAM, memory bandwidth và concurrency; bcrypt/PBKDF2 thường thể hiện rõ chi phí CPU, nhưng mọi scheme đều phụ thuộc implementation và CPU generation. Trước khi so sánh, cố định **security profile, parameters, input, library/runtime và workload**; đo riêng hash/verify, sau đó đo concurrent và full login. Ghi **p50/p95/p99, throughput, CPU-seconds, peak RSS, queue, throttling và thời lượng sustained run**. Với cloud/container, phải ghi vCPU quota, instance family, CPU credits, region và memory limits. Không chọn cấu hình nhanh nhất nếu nó không đáp ứng security policy; hãy chọn phần cứng và concurrency đáp ứng cả **offline-guessing resistance, login SLO và resource budget**. Lưu báo cáo có thể tái lập, không chứa password/hash/salt/pepper, và benchmark lại khi hardware, runtime, thư viện hoặc traffic thay đổi.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn KDF, work factor, salt và migration.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id, memory/time cost và parallelism.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt N/r/p và memory-hard design.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC và iterations.
- [OpenBSD bcrypt manual](https://man.openbsd.org/crypt) — bcrypt password hashing interface và cost format.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — scrypt và PBKDF2-HMAC APIs.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/en/stable/) — Python Argon2 API và parameter handling.
- [bcrypt Python package documentation](https://bcrypt.readthedocs.io/en/stable/) — hash/checkpw API và implementation details.
- [Linux perf documentation](https://perf.wiki.kernel.org/index.php/Main_Page) — CPU performance counters và profiling.
- [Linux cgroup v2 documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html) — CPU/memory controller và resource limits.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/) — capacity, overload và latency.
- [OpenTelemetry Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/) — latency, throughput và resource observability.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets và xác thực.
