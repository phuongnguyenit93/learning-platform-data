# Nâng cấp và triển khai

## Triển khai từng bước, quan sát và chuẩn bị quay lui

Nâng JDK trên môi trường production là một thay đổi vận hành, không chỉ là thay đường dẫn cài đặt Java. Một bản JDK mới có thể làm thay đổi hành vi thư viện, TLS/provider, locale, GC, JIT, container sizing, logging và cách các agent quan sát JVM. Cách triển khai an toàn là **đo baseline, thay một chiều thay đổi mỗi lần, rollout theo từng nhóm nhỏ, quan sát bằng cùng bộ tín hiệu và giữ sẵn artifact cũ để quay lui**.

Trong phạm vi JDK 27, dùng các công cụ hiện hành như Java Flight Recorder (JFR), `jcmd`, JVM Unified Logging (`-Xlog`), `jdeps` và Migration Guide. JFR và `jcmd` là công cụ chẩn đoán tích hợp trong JDK; Unified Logging là cơ chế log JVM hiện hành. Không dựa vào các cờ GC/logging cũ đã được thay thế bởi `-Xlog`.

### 1. Nguyên tắc triển khai nâng JDK

Một rollout tốt cần trả lời được bốn câu hỏi trước khi đưa traffic vào bản mới:

1. **Đang thay đổi chính xác điều gì?** JDK runtime, compiler/toolchain, thư viện, GC flags, container base image, OS hay application code?
2. **Làm sao biết bản mới khỏe?** Chỉ số nghiệp vụ, latency, lỗi, tài nguyên JVM, GC, thread và log có baseline so sánh.
3. **Khi nào dừng hoặc quay lui?** Có ngưỡng định lượng, người chịu trách nhiệm và thao tác rollback đã được diễn tập.
4. **Artifact nào đang chạy?** Có digest, source commit, JDK build, dependency, cấu hình build và provenance để xác định chính xác binary đã triển khai.

Các nguyên tắc nên áp dụng:

- Giữ nguyên một artifact đã build và promote artifact đó qua staging, canary rồi production; không build lại một binary khác ở mỗi môi trường.
- Khi cần cô lập ảnh hưởng runtime, chạy cùng artifact trên JDK cũ và JDK mới. Nếu đồng thời đổi JDK, source, dependency và GC flags, sẽ khó xác định nguyên nhân khi có regression.
- Không tune GC chỉ vì JDK mới có collector hoặc mặc định khác. Đo trước bằng workload đại diện, sau đó mới thay một nhóm cờ có giả thuyết rõ ràng.
- Chia rollout theo instance, zone, region hoặc phần trăm traffic. Luôn có nhóm baseline dùng JDK cũ để so sánh trong cùng thời gian.
- Chỉ mở rộng khi canary đã nhận đủ traffic đại diện và đi qua các chu kỳ quan trọng như peak hours, batch jobs hoặc scheduled tasks.
- Chuẩn bị rollback cả binary/runtime image, cấu hình và routing; kiểm tra khả năng tương thích ngược của dữ liệu trước khi bắt đầu.

### 2. Không thay nhiều chiều cùng lúc

Một bản nâng cấp thường chứa nhiều thành phần có thể thay đổi độc lập. Hãy ghi rõ từng chiều và thứ tự dự kiến:

| Chiều thay đổi | Ví dụ | Cách cô lập ảnh hưởng |
|---|---|---|
| JDK runtime | JDK 23 lên JDK 27, hoặc đổi vendor/build | Chạy cùng artifact trên runtime mới; giữ nguyên app config, GC flags và container base image nếu có thể. |
| Compiler/toolchain | Chuyển compiler JDK hoặc `--release` | Thực hiện trong một change riêng; so sánh bytecode, tests và artifact digest. |
| Dependency/framework | Nâng framework, JDBC driver, agent, logging library | Nâng riêng theo dependency group; đọc compatibility matrix của vendor. |
| GC/heap flags | Đổi collector, `-Xms`, `-Xmx`, pause goal | Giữ runtime/app cố định; đo allocation, pause, throughput và RSS trước/sau. |
| Container/OS | Base image, libc, architecture, cgroup limit | Giữ JDK và application artifact cố định khi kiểm tra image/OS. |
| Application code/config | Refactor, feature flag, timeout, pool size | Không ghép với JDK migration nếu không bắt buộc; nếu phải ghép, tách rollout bằng feature flag hoặc release riêng. |

Ví dụ kế hoạch hai bước:

1. **Bước A – runtime-only:** giữ nguyên JAR/container application layer, dependency, GC flags và cấu hình nghiệp vụ; chỉ đổi JDK runtime. So sánh với nhóm cũ.
2. **Bước B – build/toolchain:** sau khi runtime-only ổn định, chuyển compiler/build tool hoặc nâng dependency cần thiết; tạo artifact mới và chạy một rollout riêng.

Nếu JDK mới bắt buộc một dependency mới để khởi động, ghi rõ dependency đó là điều kiện tiên quyết và đưa nó thành một thay đổi có thể kiểm tra độc lập. Không gộp thêm các thay đổi không liên quan vào cùng đợt.

### 3. Lập baseline trước khi nâng cấp

Baseline là dữ liệu của phiên bản hiện tại trong điều kiện tải đại diện. Thu thập ít nhất:

| Nhóm | Tín hiệu cần lưu | Cách so sánh |
|---|---|---|
| Nghiệp vụ | Request/s, job throughput, số giao dịch thành công, queue lag, thời gian hoàn tất batch | Chuẩn hóa theo lượng traffic hoặc số bản ghi xử lý. |
| Độ tin cậy | HTTP 5xx, exception, timeout, retry, failed jobs, restart/OOM | So sánh tỷ lệ trên cùng loại request và cùng cửa sổ thời gian. |
| Độ trễ | p50, p95, p99, maximum; latency theo endpoint hoặc job type | So sánh percentile, không chỉ average. |
| CPU | CPU process/container, throttling, run queue | Chuẩn hóa theo request/s và giới hạn CPU. |
| Bộ nhớ | Heap used/committed/max, RSS/container memory, direct/native memory, allocation rate | Theo dõi xu hướng và headroom, không chỉ giá trị tức thời. |
| GC | Pause count/time, pause percentile, allocation pressure, Full GC, concurrent cycle | So sánh theo workload và collector đang dùng. |
| Thread/concurrency | Live/daemon/virtual thread count, blocked threads, pool queue, rejected tasks | Kiểm tra saturation và thay đổi hành vi đồng thời. |
| JVM/startup | Startup time, class loading, JIT warmup, warnings, agent initialization | So sánh cold start và steady state riêng. |

Ghi lại thời gian, build version, JDK vendor/version/build, OS/architecture, CPU/memory limit, container image digest, flags, dependency set và traffic profile của baseline. Nếu không ghi các yếu tố này, một thay đổi môi trường khác có thể bị hiểu nhầm là ảnh hưởng của JDK.

Baseline nên bao gồm cả thời gian bình thường và tải cao. Với dịch vụ có batch ban đêm, tác vụ định kỳ, báo cáo hoặc consumer queue, phải đo các chu kỳ đó trước khi kết luận rollout thành công.

### 4. Kiểm tra tương thích trước canary

JDK 27 Migration Guide khuyến nghị thử chạy ứng dụng trên JDK mới trước khi recompiling, cập nhật third-party libraries, compile khi cần và chạy `jdeps` để tìm phụ thuộc vào API nội bộ. Đây là quy trình lặp: chạy được chưa có nghĩa mọi hành vi đã giống phiên bản cũ.

Checklist tương thích:

- **Application và bytecode:** chạy test unit, integration, contract, serialization/deserialization, reflection, module access và class loading.
- **Thư viện bên thứ ba:** xác nhận phiên bản hỗ trợ JDK đích; chú ý framework, ORM, JDBC driver, HTTP client, logging, metrics, tracing, bytecode enhancer, agent và application server.
- **JDK internals/deprecation:** chạy `jdeps -jdkinternals` trên JAR/class cần kiểm tra; xử lý API nội bộ và cảnh báo deprecated/for-removal.
- **JVM options:** rà soát cờ GC, JIT, module access, security, logging và options đã obsolete/removed. Không giữ các cờ cũ chỉ vì JVM trước đây bỏ qua warning.
- **Security/network:** kiểm tra TLS handshake, cipher/protocol, truststore/keystore, certificate chain, provider, proxy và DNS.
- **Locale/time:** kiểm tra định dạng ngày, tiền tệ, timezone, charset, collation và dữ liệu i18n; kết quả có thể thay đổi theo dữ liệu locale của JDK.
- **Native integration:** kiểm tra JNI/JNA, native library, profiler/monitoring agent, architecture và libc của image.
- **Container:** xác minh JVM nhìn thấy đúng CPU/memory limits; kiểm tra RSS và native memory chứ không chỉ heap.
- **Build và deployment:** xác minh toolchain, runtime, test runner, startup scripts, health probes và image entrypoint dùng đúng JDK.

Ví dụ tìm phụ thuộc JDK internal API:

```bash
jdeps -jdkinternals build/libs/application.jar
```

Không xem `--add-exports` hoặc `--add-opens` là giải pháp lâu dài mặc định. Nếu cần dùng tạm, ghi rõ module/package, lý do, owner và thời hạn loại bỏ; ưu tiên API công khai được hỗ trợ.

### 5. Chuẩn bị quan sát JVM trên JDK 27

Nên dùng một bộ tín hiệu thống nhất giữa bản cũ và bản mới. JFR giúp ghi sự kiện JVM theo thời gian, bao gồm thread samples, lock profiles và GC details. `jcmd` gửi diagnostic command đến JVM đang chạy. Unified Logging cung cấp một cơ chế chung cho GC và các thành phần JVM.

#### 5.1 JVM Unified Logging và GC

Trên JDK hiện đại, dùng `-Xlog` để cấu hình log GC. Ví dụ cấu hình có rotation:

```bash
java \
  -Xlog:gc*=info:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar application.jar
```

Khi điều tra chi tiết G1, có thể tăng mức log trong một khoảng thời gian kiểm soát:

```bash
-Xlog:gc*=debug
```

Không bật mức chi tiết cao vô thời hạn nếu chưa đánh giá dung lượng log và overhead. Các cờ cũ như `-XX:+PrintGCDetails` và `-XX:+PrintGC` đã được thay bằng Unified Logging; không đưa chúng vào cấu hình mới.

Các tín hiệu GC cần so sánh:

- Pause time và phân phối pause (p50/p95/p99 nếu công cụ tổng hợp được).
- Tổng thời gian ứng dụng dừng và số lần pause trên một lượng request nhất định.
- Allocation rate, promotion/old-generation occupancy và tốc độ tăng heap.
- Concurrent cycle có theo kịp allocation hay không.
- Full GC, evacuation failure, humongous allocation và dấu hiệu heap không đủ headroom.
- RSS/container memory so với heap committed; native memory có thể tăng dù heap không đổi.

Không suy ra GC tốt hơn chỉ từ số lần collection. Một collector có thể chạy nhiều collection ngắn hơn nhưng cải thiện latency; collector khác có thể có throughput tốt hơn nhưng pause dài hơn. Đánh giá theo SLO và workload thật.

#### 5.2 Dùng `jcmd` kiểm tra tiến trình

`jcmd` là công cụ diagnostic được Oracle khuyến nghị dùng thay cho các utility cũ như `jstack`, `jinfo` và `jmap` trong nhiều tình huống. Chạy trên cùng máy với JVM và cùng effective user/group đã khởi chạy JVM.

```bash
# Xác định tiến trình Java
jcmd -l

# Xem phiên bản JVM, command line và flags
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags

# Xem thông tin heap và thread
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print
```

Không chạy heap dump hoặc class histogram liên tục trên canary chỉ để thu thập baseline. Đây là thao tác chẩn đoán có thể tốn tài nguyên và có thể chứa dữ liệu nhạy cảm; chỉ thực hiện khi có mục tiêu điều tra, quyền truy cập và dung lượng lưu trữ phù hợp.

#### 5.3 Ghi JFR

JFR được tích hợp trong JVM. Template `default.jfc` thu thập bộ dữ liệu cơ bản với overhead thấp; `profile.jfc` thu thập chi tiết hơn và có thể tác động hiệu năng lớn hơn. Bắt đầu với default cho quan sát thông thường; dùng profile trong cửa sổ điều tra ngắn khi cần phân tích sâu.

Ví dụ ghi profile trong hai phút:

```bash
jcmd <pid> JFR.start name=JdkCanary settings=profile duration=2m filename=/var/log/app/jdk-canary.jfr
```

Kiểm tra recording:

```bash
jcmd <pid> JFR.check
```

Có thể xem file bằng JDK Mission Control (JMC) hoặc dùng `jfr` command-line tool để in event. JMC là công cụ riêng, không nằm trong cài đặt JDK tiêu chuẩn. Kiểm soát quyền truy cập, retention và việc chia sẻ file JFR vì recording có thể chứa thông tin vận hành nhạy cảm.

### 6. Xây dựng health signals và ngưỡng quyết định

Không đặt một ngưỡng latency, CPU hoặc GC chung cho mọi dịch vụ. Ngưỡng phải lấy từ SLO, error budget, baseline và năng lực phục vụ đã kiểm chứng. Trước canary, viết rõ điều kiện **GO**, **HOLD** và **ROLLBACK**.

| Tín hiệu | GO – tiếp tục | HOLD – tạm dừng mở rộng | ROLLBACK – quay về bản cũ |
|---|---|---|---|
| Error rate/5xx | Nằm trong SLO và không xấu hơn baseline ngoài biên cho phép | Có tăng bất thường nhưng chưa vượt ngưỡng rollback; cần phân tích | Vượt ngưỡng đã định trước hoặc làm cạn error budget nhanh. |
| Latency p95/p99 | Ổn định theo workload và nằm trong SLO | Tăng dai dẳng ở một endpoint/nhóm request | Vượt SLO hoặc làm timeout/cascade failure. |
| Throughput | Đáp ứng tải tương đương với bản cũ | Giảm nhẹ hoặc chưa đủ mẫu traffic | Không đáp ứng tải dự kiến, backlog tăng liên tục. |
| CPU/memory | Có headroom và không tăng theo xu hướng bất thường | Throttling/RSS/heap tăng cần xác minh | OOM, restart loop, saturation hoặc vượt giới hạn an toàn. |
| GC/JFR | Pause, allocation và Full GC phù hợp baseline/SLO | GC pressure hoặc lock contention tăng cần điều tra | Pause/Full GC làm gián đoạn service hoặc gây lỗi theo ngưỡng. |
| Business correctness | Số liệu, dữ liệu và kết quả nghiệp vụ khớp | Có sai lệch chưa xác định phạm vi | Sai dữ liệu, duplicate/lost transaction hoặc lỗi tính toán nghiêm trọng. |
| Compatibility | Không có lỗi mới về TLS, provider, class loading, agent | Có warning/lỗi phụ cần xác định ảnh hưởng | Startup failure, linkage/security regression hoặc mất tích hợp thiết yếu. |

Mỗi ngưỡng cần có cửa sổ đo và yêu cầu số lượng mẫu tối thiểu. Ví dụ, một endpoint ít traffic không nên bị rollback chỉ vì một request chậm; ngược lại, lỗi nghiêm trọng về dữ liệu hoặc bảo mật không cần chờ đủ cửa sổ thống kê mới dừng rollout.

Phân biệt lỗi canary với lỗi toàn hệ thống bằng nhóm đối chứng. Nếu cả nhóm cũ và mới cùng xấu đi, có thể nguyên nhân là dependency, traffic hoặc hạ tầng chung; nếu chỉ nhóm mới xấu, nghi ngờ thay đổi JDK/runtime tăng lên.

### 7. Rollout theo từng giai đoạn

Một rollout mẫu có thể dùng các giai đoạn sau. Tỷ lệ traffic chỉ mang tính minh họa; chọn theo khả năng cô lập, quy mô hệ thống và lượng request cần để có kết luận thống kê.

| Giai đoạn | Phạm vi | Việc cần làm | Điều kiện chuyển tiếp |
|---|---|---|---|
| 0. Chuẩn bị | Không có production traffic | Chốt baseline, compatibility matrix, artifact digest, provenance, rollback package và runbook. | Test và kiểm tra artifact đạt; rollback đã diễn tập. |
| 1. Lab/staging | Môi trường cô lập | Chạy smoke, integration, load, soak, batch và security tests bằng đúng JDK/image dự kiến. | Không có blocker; số liệu trong ngưỡng. |
| 2. Shadow/dark launch | Một instance hoặc traffic sao chép không ghi dữ liệu | So sánh response/metrics; tránh side effect kép khi replay request. | Không có sai khác nghiệp vụ không giải thích được. |
| 3. Canary nhỏ | Một instance/zone hoặc khoảng 1% traffic | Giữ nhóm cũ làm đối chứng; theo dõi startup, error, latency, GC, JFR và logs. | Đủ mẫu, không vượt ngưỡng và qua cửa sổ tải đại diện. |
| 4. Mở rộng | Ví dụ 5% → 25% → 50% | Mỗi lần chỉ tăng một bậc; giữ thời gian quan sát và so sánh control group. | Mỗi bậc đạt GO trước khi tăng tiếp. |
| 5. Hoàn tất | 100% traffic | Theo dõi sau rollout, xác nhận batch/scheduled jobs, xóa canary controls theo change plan. | Không còn dirty alert; có bằng chứng ổn định sau peak cycle. |

Nếu có thể, triển khai canary theo zone hoặc instance để nhanh chóng chuyển traffic về nhóm cũ. Không xóa nhóm cũ hoặc artifact cũ ngay khi vừa đạt 100%; giữ chúng trong thời hạn rollback đã được thống nhất.

### 8. Shadow traffic và kiểm tra correctness

Shadow traffic có thể giúp so sánh hành vi mà không đưa response từ bản mới đến người dùng. Tuy nhiên, không gửi request có side effect đến cả hai bản một cách mù quáng.

- Với request chỉ đọc, so sánh status, response shape, kết quả nghiệp vụ và latency.
- Với request ghi, dùng bản sao dữ liệu, sandbox hoặc cơ chế chặn side effect; không tạo giao dịch, email, payment hay message trùng.
- Loại bỏ hoặc che dữ liệu nhạy cảm trước khi lưu request/response để so sánh.
- Xác định trước trường nào được phép khác, ví dụ timestamp, generated ID hoặc thứ tự không ổn định.
- Kiểm tra cả dữ liệu đầu ra và tác động phụ như event phát đi, message queue, cache invalidation và audit log.

Với ứng dụng xử lý tiền, số lượng, thời gian hoặc dữ liệu quan trọng, correctness là điều kiện chặn rollout độc lập với latency. Một bản mới nhanh hơn nhưng tạo sai dữ liệu phải được dừng.

### 9. Chuẩn bị rollback trước khi triển khai

Rollback chỉ khả thi nếu artifact cũ, cấu hình và đường routing còn sẵn. Trước canary, chuẩn bị:

1. **Artifact cũ bất biến:** lưu image/JAR theo digest, không ghi đè tag hoặc version đã phát hành.
2. **Runtime cũ sẵn sàng:** giữ image JDK cũ và cách khởi chạy đã biết hoạt động.
3. **Configuration version:** lưu flags, environment variables, secrets references, JVM options, pool sizes và feature flags theo release.
4. **Routing:** có thể rút traffic khỏi canary hoặc chuyển deployment về revision trước.
5. **Database compatibility:** schema change phải theo hướng expand/contract; bản ứng dụng cũ phải đọc/ghi được schema trong cửa sổ rollback.
6. **Data recovery:** backup/restore, replay hoặc compensating action nếu migration dữ liệu không tương thích.
7. **Người quyết định:** xác định incident commander, người vận hành rollback, người xác minh sức khỏe sau rollback và kênh thông báo.
8. **Diễn tập:** chạy rollback trên staging, đo thời gian phục hồi và xác minh phiên bản cũ thực sự phục vụ được request.

Không giả định đổi container image về JDK cũ là đủ. Nếu rollout đã chạy database migration phá tương thích, ghi dữ liệu theo format mới hoặc phát message không tương thích, binary cũ có thể không hoạt động. Tránh destructive schema migration trong cùng cửa sổ nâng JDK; dùng expand/contract qua các release độc lập.

### 10. Tiêu chí rollback và cách thực hiện

Rollback ngay khi có lỗi nghiêm trọng đã định trước, ví dụ:

- Data corruption, mất giao dịch, duplicate side effect hoặc vi phạm bảo mật.
- Startup/readiness thất bại trên nhóm mới hoặc restart/OOM loop.
- Error rate, latency hoặc throughput vượt ngưỡng rollback đã phê duyệt.
- GC pause/Full GC, RSS hoặc CPU saturation làm service mất khả năng đáp ứng SLO.
- Dependency/agent/TLS/provider không tương thích khiến chức năng thiết yếu không hoạt động.
- Không thể xác định artifact/configuration đang chạy hoặc mất khả năng quan sát đủ để ra quyết định.

Runbook rollback:

1. Dừng tăng traffic và khóa bước promotion tiếp theo.
2. Ghi nhận thời điểm, release ID, artifact digest, JDK build, config version và metric/log liên quan.
3. Chuyển traffic khỏi canary; nếu lỗi lan rộng, dừng toàn bộ deployment mới.
4. Triển khai lại artifact/image đã biết tốt cùng configuration version tương ứng.
5. Xác minh runtime thực tế, readiness, error rate, latency, queue lag và business correctness.
6. Kiểm tra dữ liệu/side effect đã phát sinh trong lúc canary; chạy reconciliation hoặc compensating action nếu cần.
7. Giữ log, JFR, GC log, deployment events và provenance để điều tra sau sự cố.
8. Không thử lại rollout cho đến khi có nguyên nhân, biện pháp khắc phục và kế hoạch kiểm chứng mới.

Nếu chỉ có tín hiệu chưa rõ nguyên nhân, dùng HOLD: giữ nguyên tỷ lệ traffic hiện tại, thu thêm dữ liệu và không tiếp tục promotion. Không biến HOLD thành tiếp tục rollout chỉ vì chưa có alert đỏ.

### 11. Artifact provenance: biết chính xác binary được build từ đâu

Mỗi artifact triển khai cần gắn với bằng chứng nguồn gốc build. Provenance giúp xác minh artifact được tạo từ source, dependency và builder nào; cũng giúp tái tạo hoặc điều tra khi có sự cố.

Tối thiểu lưu các thông tin sau:

| Trường | Ví dụ thông tin |
|---|---|
| Source identity | Repository URI, commit SHA, tag/release và trạng thái working tree. |
| Artifact identity | SHA-256 của JAR/image, registry/repository, immutable version hoặc digest. |
| Builder identity | CI system, runner image, workflow/pipeline revision, build invocation ID. |
| JDK build | Vendor, `java -version`, `javac -version`, build number, architecture. |
| Build configuration | Maven/Gradle version, wrapper checksum, compiler `--release`, JVM/build flags, environment. |
| Dependencies | Lockfile, resolved dependency coordinates và checksum; SBOM nếu pipeline tạo. |
| Output | Artifact digest, container image digest, generated SBOM/attestation. |
| Deployment | Environment, rollout revision, config digest, thời điểm và người/phê duyệt triển khai. |

Không chỉ lưu tag như `app:latest` hoặc `jdk:27`. Tag có thể được trỏ sang image khác; dùng digest bất biến để xác định chính xác image đã chạy. Khi promote từ staging sang production, dùng cùng artifact digest đã kiểm thử.

Có thể dùng SLSA Build Provenance/in-toto attestation để chuẩn hóa thông tin build. Trong mô hình này, `subject` xác định artifact đầu ra; `buildDefinition` mô tả loại build và tham số; `resolvedDependencies` ghi dependency đã resolve; `runDetails.builder` định danh builder và metadata của lần chạy. Attestation nên được ký và xác minh theo builder identity được tin cậy trước khi deploy.

Ví dụ manifest triển khai nội bộ (rút gọn, không thay thế attestation đã ký):

```yaml
release: orders-api-2026.11.29.3
source:
  repository: https://git.example.invalid/platform/orders-api
  commit: 7f2c9a4d...
artifact:
  image: registry.example.invalid/orders-api@sha256:abc123...
  jarSha256: 9d8e7f...
builder:
  pipeline: java27-production-build
  invocationId: build-184291
  jdkVendor: Example JDK Distribution
  jdkVersion: 27.0.1+4
  buildTool: Gradle 9.x
  compilerRelease: 27
dependencies:
  lockfileSha256: 51b0...
  sbom: artifacts/orders-api.cdx.json
runtime:
  jdkImage: registry.example.invalid/jdk-runtime@sha256:def456...
  jvmOptionsDigest: 12ac...
deployment:
  configRevision: orders-api-prod-142
  rollout: canary
```

Các giá trị trên chỉ minh họa cấu trúc; thay bằng URI, digest và version thực tế của hệ thống. Không đưa secret, token hoặc credential vào manifest/provenance. Giữ attestation cùng artifact và xác minh digest trước khi rollout.

### 12. Theo dõi JDK và runtime thực tế trong mỗi instance

Một rollout có thể vô tình trộn nhiều JDK build nếu node, container hoặc launcher không đồng nhất. Khi instance khởi động, ghi metadata không nhạy cảm vào startup log/metric:

- `Runtime.version()` hoặc output `java -version`.
- Vendor/build/runtime image digest.
- Artifact version và commit SHA.
- JVM input arguments và cấu hình GC/heap đã được cho phép ghi nhận.
- Host/architecture/container resource limits.

Có thể dùng `jcmd <pid> VM.version`, `VM.command_line` và `VM.flags` để kiểm tra tiến trình thực tế. Không log secrets được truyền nhầm qua JVM arguments hoặc environment. Dashboard phải phân nhóm theo JDK build và artifact digest để không trộn canary với baseline.

### 13. Không tune GC theo cảm tính khi đổi JDK

JDK mới có thể thay đổi collector implementation, ergonomics hoặc mặc định. Nếu đang dùng G1, tài liệu JDK 27 khuyến nghị bắt đầu với cấu hình mặc định, sau đó chỉ thay pause-time goal hoặc heap size nếu số liệu cho thấy cần thiết. Khi chuyển collector, nên bỏ các cờ ảnh hưởng GC cũ trước và đo lại.

Quy trình điều tra:

1. Thu GC log và JFR ở baseline và canary với cùng workload.
2. Kiểm tra allocation rate, heap occupancy, pause distribution, Full GC và RSS.
3. Phân biệt áp lực do allocation/application với cấu hình heap/collector.
4. Đưa ra một giả thuyết cụ thể, ví dụ heap headroom thiếu hoặc object allocation tăng.
5. Thay một nhóm cấu hình nhỏ trong một canary riêng; so sánh với baseline.
6. Giữ thay đổi nếu cải thiện SLO mà không làm xấu throughput, memory headroom hoặc chi phí.

Không thêm đồng thời `-Xms`, `-Xmx`, pause goal, young generation size và collector mới rồi đánh giá một lần. Nếu kết quả xấu, sẽ không biết tham số nào gây ra.

### 14. Lưu bằng chứng sau mỗi giai đoạn

Mỗi lần chuyển giai đoạn rollout nên tạo một record gồm:

- Release ID, artifact digest, JDK build và configuration revision.
- Phạm vi traffic/instance, thời điểm bắt đầu-kết thúc và số request/job đã quan sát.
- Baseline/canary dashboard snapshot, SLO/error budget và quyết định GO/HOLD/ROLLBACK.
- Log ứng dụng/JVM, GC log, JFR recording nếu đã thu, deployment event và incident ticket.
- Người ra quyết định, người thực thi và ghi chú khác biệt môi trường.

Giữ dữ liệu theo retention policy và bảo vệ file JFR/log khỏi truy cập trái phép. Chỉ lưu đủ để điều tra, tuân thủ chính sách dữ liệu và không đưa payload/secret vào metric label.

### 15. Ví dụ runbook nâng runtime JDK 27

Runbook rút gọn cho dịch vụ đã chạy ổn định trên JDK cũ:

**Trước ngày rollout**

1. Chốt baseline trong ít nhất một chu kỳ tải đại diện.
2. Chạy compatibility checks, `jdeps -jdkinternals`, tests và load/soak trên JDK 27.
3. Build artifact một lần; lưu digest, SBOM và provenance; xác minh image/runtime JDK.
4. Chuẩn bị deployment revision cũ, config cũ, route rollback và xác nhận schema tương thích ngược.
5. Diễn tập rollback và xác nhận dashboard/alert hoạt động.

**Trong rollout**

1. Đưa một instance/zone vào canary; giữ nhóm cũ làm đối chứng.
2. Kiểm tra startup metadata, readiness, 5xx, latency, throughput, CPU, RSS, heap, GC và queue lag.
3. Dùng JFR/JMC khi có latency hoặc contention bất thường; không bật profile recording lâu hơn cần thiết.
4. Chờ đủ request và chu kỳ batch; quyết định GO/HOLD/ROLLBACK theo ngưỡng đã ký duyệt.
5. Mở rộng traffic từng bậc; lưu evidence và artifact/config revision tại mỗi bậc.

**Sau rollout**

1. Theo dõi sau khi đạt 100% và qua các scheduled jobs/peak cycles.
2. Xác nhận không có drift về JDK build, image digest hoặc config giữa các instance.
3. Giữ artifact cũ và đường rollback hết thời hạn rollback.
4. Tổng kết số liệu, warnings, GC/JFR findings và các thay đổi tiếp theo thành change riêng.

### 16. Checklist vận hành

- [ ] Có baseline định lượng cho cùng workload và nhóm đối chứng.
- [ ] Đã kiểm tra API nội bộ, deprecated/removed API, dependency, agent, TLS, locale, native integration và container.
- [ ] Đã tách runtime upgrade khỏi compiler, dependency, GC tuning và application changes.
- [ ] Artifact được build một lần, bất biến và định danh bằng digest.
- [ ] Có SBOM/provenance hoặc manifest đủ để truy ngược source, builder, JDK và dependency.
- [ ] Có Unified Logging, JFR strategy, `jcmd` access và dashboards phù hợp.
- [ ] Đã định nghĩa GO/HOLD/ROLLBACK theo SLO, baseline, sample window và owner.
- [ ] Canary có traffic đại diện, nhóm cũ làm đối chứng và thời gian quan sát đủ dài.
- [ ] Database/schema/message compatibility cho phép quay lui.
- [ ] Artifact/runtime/config cũ còn sẵn; rollback đã diễn tập.
- [ ] Mỗi lần mở rộng có record về artifact digest, JDK build, metrics và quyết định.
- [ ] Chỉ đóng rollout sau khi qua peak/batch cycle và không còn regression chưa giải thích.

### Tài liệu tham khảo chính thức

- [Oracle JDK Migration Guide, Release 27](https://docs.oracle.com/en/java/javase/27/migrate/index.html)
- [Preparing for Migration — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html)
- [Diagnostic Tools — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [The java Command and Unified Logging — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Garbage-First Garbage Collector Tuning — Java SE 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html)
- [SLSA Build Provenance v1.2](https://slsa.dev/spec/v1.2/build-provenance)
- [SLSA Verifying Artifacts v1.2](https://slsa.dev/spec/v1.2/verifying-artifacts)
