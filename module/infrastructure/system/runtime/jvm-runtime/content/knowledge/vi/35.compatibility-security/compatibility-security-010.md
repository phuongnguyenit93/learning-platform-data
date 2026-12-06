# Thử nghiệm hồi quy chức năng, hiệu năng và tài nguyên trước nâng cấp

## 1. Vì sao phải kiểm thử hồi quy trước khi nâng cấp?

Nâng cấp JDK, JVM, framework, native library hoặc image runtime có thể làm thay đổi hành vi ứng dụng dù source code không đổi. Một bản nâng cấp có thể sửa lỗi bảo mật hoặc cải thiện GC nhưng đồng thời thay đổi API, thuật toán mặc định, TLS provider, serialization, class loading, JIT compilation, thread scheduling hoặc mức tiêu thụ tài nguyên.

Kiểm thử hồi quy trước nâng cấp cần chứng minh ba điều:

1. **Chức năng:** ứng dụng vẫn thực hiện đúng hợp đồng API và nghiệp vụ.
2. **Hiệu năng:** latency, throughput và error rate vẫn đạt SLO ở cùng tải.
3. **Tài nguyên:** heap, native memory, CPU, thread, file descriptor và container footprint nằm trong ngân sách.

Kiểm thử phải so sánh baseline đang chạy ổn định với candidate dự kiến triển khai trong điều kiện có thể lặp lại. Kết quả cần có raw evidence, timestamp, cấu hình runtime và tiêu chí go/no-go được định nghĩa trước.

Không thể kết luận nâng cấp an toàn chỉ vì unit test pass hoặc ứng dụng khởi động thành công. Một số vấn đề chỉ xuất hiện khi chạy tải cao, sau warmup, khi redeploy, khi kết nối TLS được tái tạo hoặc khi resource lifecycle lặp lại.

## 2. Xác định phạm vi nâng cấp và ma trận tương thích

### 2.1. Ghi chính xác những thành phần thay đổi

Trước khi thử nghiệm, ghi:
- JDK vendor, version, build và JVM implementation.
- Java release source/target hoặc toolchain mà ứng dụng dùng để biên dịch.
- GC collector và JVM flags.
- Framework, application server và agent.
- JDBC/HTTP client, serialization library và logging framework.
- JNI/native library, driver, compression/crypto provider.
- OS, kernel, architecture và container base image.
- CPU quota, memory limit, PID limit và file descriptor limit.
- Application revision, dependency lockfile và image digest.

Phân biệt runtime dùng để build với runtime dùng để chạy. Một ứng dụng biên dịch bằng JDK mới nhưng vẫn chạy trên JRE cũ có ma trận tương thích khác ứng dụng vừa build vừa run bằng JDK mới.

### 2.2. Lập ma trận baseline/candidate

Ví dụ:

| Thành phần | Baseline | Candidate |
|---|---|---|
| JDK | JDK đang production | JDK dự kiến nâng cấp |
| JVM flags | Cấu hình hiện tại | Cấu hình đã review |
| Collector | Collector hiện tại | Collector giữ nguyên hoặc thay đổi có chủ đích |
| Framework | Version hiện tại | Version tương thích mới |
| Native library | Build hiện tại | Build tương thích ABI |
| OS/image | Image production | Image candidate |
| Resource limit | CPU/memory hiện tại | Cùng limit hoặc thay đổi được ghi rõ |

Nếu cùng lúc thay JDK, framework, collector và native library, một regression khó quy về nguyên nhân. Ưu tiên tách thành các lượt thử: trước hết thay runtime, sau đó thay dependency hoặc cấu hình liên quan.

### 2.3. Ma trận nền tảng cần hỗ trợ

Nếu ứng dụng hỗ trợ nhiều môi trường, kiểm thử các tổ hợp có rủi ro cao:

| Trục tương thích | Ví dụ tổ hợp cần xác minh |
|---|---|
| JDK | Vendor A/B, LTS hiện tại và LTS mục tiêu |
| OS | Linux distribution, Windows Server nếu hỗ trợ |
| Architecture | x86_64, AArch64 nếu triển khai |
| Runtime packaging | VM, container, serverless nếu có |
| Native ABI | glibc/musl, compiler/runtime tương ứng |
| TLS/crypto | Provider và truststore thực tế |
| Dependency | Framework, agent, JDBC và JNI versions |

Không cần kiểm thử mọi tổ hợp Cartesian nếu quá lớn. Chọn tổ hợp theo production footprint, support matrix của vendor và các đường code nhạy cảm.

## 3. Xác lập baseline đáng tin cậy

### 3.1. Baseline phải đại diện cho production

Chạy baseline bằng đúng build đang triển khai hoặc một artifact đã xác nhận tương đương. Ghi:
- Image digest và application revision.
- JDK version/build và command line.
- JVM flags, environment và system properties.
- OS/kernel, CPU model, memory và container limits.
- Dependency version và external service configuration.
- Dataset, cache state và migration state.

Không lấy baseline từ laptop developer rồi so với candidate trên container production. Khác biệt CPU, memory, storage, DNS, TLS, kernel và cgroup có thể lớn hơn tác động của bản nâng cấp.

### 3.2. Chạy process riêng

Chạy baseline và candidate trong process/container riêng. Restart giữa hai phiên bản để loại bỏ class metadata, JIT code, cache, connection pool và allocator state của lượt trước.

Trong mỗi phiên bản, giữ process sống qua các chu kỳ workload nếu cần kiểm tra leak tích lũy hoặc resource lifecycle. Tách rõ cold-start test và steady-state test.

### 3.3. Ghi baseline nhiều lần

Một lần đo có thể bị nhiễu bởi noisy neighbor, GC timing hoặc downstream latency. Chạy nhiều lượt độc lập với cùng protocol. Ghi median, percentile và độ biến động; không chọn riêng lần chạy tốt nhất.

Nếu baseline vốn không ổn định hoặc không đạt SLO, chưa thể dùng nó làm chuẩn chứng minh candidate tốt. Trước hết phải hiểu nguồn biến động.

## 4. Chuẩn hóa workload và cách đo

### 4.1. Mô tả workload bằng thông số

Ghi:
- Request mix và tỷ lệ từng endpoint.
- Payload size và phân bố dữ liệu.
- Dataset, seed và trạng thái database.
- Offered arrival rate hoặc concurrency.
- Ramp-up, warmup, measurement duration.
- Think time, retry policy và timeout.
- Batch size, queue depth và số worker.
- Dependency latency và connection pool size.

Tên gọi như “tải trung bình” hoặc “stress test” không đủ để tái lập. Người khác phải có thể chạy lại cùng workload từ thông số đã lưu.

### 4.2. Phân biệt offered load và achieved throughput

Offered load là lượng request mà load generator cố gửi. Achieved throughput là lượng request ứng dụng hoàn tất. Khi candidate chậm, achieved throughput có thể giảm dù offered load không đổi.

Ghi cả hai cùng p50/p95/p99 latency, error/timeout rate và queue depth. Dùng load generator có arrival-rate control khi cần tránh coordinated omission; nếu generator chỉ gửi request mới sau khi request cũ hoàn tất, latency có thể bị đánh giá thấp khi hệ thống bão hòa.

### 4.3. Cố định measurement window

Giữ cùng:
- Warmup duration.
- Thời lượng tải ổn định.
- Sampling interval.
- Số lần lặp.
- Thời gian drain và quiescence.
- Dashboard query và cách tính percentile.

Đồng bộ timestamp của load generator, APM, application log, GC log, JFR và OS metrics. Mọi artifact phải gắn với cùng experiment ID.

## 5. Kiểm thử hồi quy chức năng

### 5.1. Unit và integration tests

Chạy bộ unit test và integration test trên candidate JDK. Bao phủ các phần phụ thuộc runtime:
- Date/time, locale và timezone.
- Charset, Unicode và file encoding.
- Reflection, annotation và dynamic proxy.
- Class loading, resource lookup và service provider.
- Concurrency, executor và interruption.
- File, socket và process APIs.
- Serialization/deserialization.
- JDBC, HTTP client và TLS.

Không chỉ kiểm tra số lượng test pass. Giữ assertion về output, side effect, exception type, ordering và resource cleanup.

### 5.2. Contract/API tests

Kiểm tra:
- HTTP status, headers và response schema.
- JSON/XML serialization và field compatibility.
- Null/default handling và enum mapping.
- Error response và exception mapping.
- Pagination, ordering và idempotency.
- Timeout, retry và cancellation semantics.
- Backward compatibility với client cũ.

Một runtime upgrade có thể thay đổi thứ tự iteration, exception message hoặc behavior của thư viện. Chỉ coi output là contract nếu ứng dụng hoặc client thực sự phụ thuộc vào nó; tránh khóa test vào chi tiết implementation không được cam kết.

### 5.3. Golden data và deterministic tests

Với parser, serializer hoặc tính toán quan trọng, giữ input/output fixture đã được review. Chạy cùng fixture trên baseline và candidate, so sánh kết quả có ý nghĩa.

Nếu output có timestamp, random ID hoặc thứ tự không đảm bảo, chuẩn hóa các phần không xác định trước khi so sánh. Không bỏ qua khác biệt có thể ảnh hưởng nghiệp vụ như rounding, timezone hoặc encoding.

### 5.4. Database và persistence compatibility

Kiểm tra JDBC driver, transaction, isolation level, connection pool, generated key, batch update và timeout. Với serialization lưu lâu dài, xác minh dữ liệu ghi bởi baseline vẫn đọc được bởi candidate và ngược lại nếu rollback yêu cầu.

Nâng cấp runtime không tự động bảo đảm tương thích schema hoặc migration. Tách kiểm thử runtime với migration test và ghi rõ thứ tự deploy/rollback.

## 6. Kiểm tra API, module và class loading sau nâng cấp JDK

### 6.1. API bị loại bỏ hoặc thay đổi

JDK mới có thể loại bỏ API deprecated lâu năm, thay đổi module access hoặc siết quyền truy cập internal API. Kiểm tra compile warnings, runtime warnings và thư viện dùng reflection vào JDK internals.

Có thể dùng jdeps:

~~~bash
jdeps --jdk-internals app.jar
~~~

Lệnh giúp phát hiện dependency vào JDK internal APIs. Kết quả cần được phân loại theo thư viện, đường code và mức độ thực sự được thực thi.

Có thể dùng jdeprscan để quét API deprecated:

~~~bash
jdeprscan --release 21 app.jar
~~~

Thay 21 bằng release mục tiêu. Hãy kiểm tra help của JDK cụ thể vì option và khả năng quét phụ thuộc version.

### 6.2. Module encapsulation và reflection

Kiểm tra các thư viện dùng setAccessible, reflection vào package JDK hoặc cơ chế instrumentation. Một số truy cập có thể phát warning trên runtime cũ rồi bị chặn trên runtime mới.

Ưu tiên nâng cấp thư viện hoặc dùng API được hỗ trợ. Các option mở module như --add-opens có thể là giải pháp chuyển tiếp, nhưng phải ghi rõ package, module, lý do và thời hạn loại bỏ.

### 6.3. ServiceLoader và classpath/module path

Xác minh service provider được tìm thấy đúng, resource path không đổi, class loader không nạp nhầm version và ứng dụng hoạt động đúng khi chạy từ executable JAR hoặc container image thực tế.

Kiểm tra duplicate class, split package và khác biệt giữa classpath với module path nếu ứng dụng sử dụng JPMS.

## 7. Kiểm thử hồi quy bảo mật

### 7.1. TLS, certificate và crypto provider

Nâng cấp JDK có thể thay đổi TLS protocol mặc định, cipher suite, thuật toán bị disable, certificate validation hoặc provider order.

Kiểm tra:
- TLS handshake với các peer production.
- Certificate chain, hostname verification và truststore.
- Expired/revoked certificate behavior theo chính sách.
- Mutual TLS nếu dùng.
- Cipher/protocol được phép và bị từ chối.
- Crypto provider và thuật toán ứng dụng sử dụng.
- Kết nối tới proxy, database và message broker.

Không khắc phục handshake failure bằng cách tắt hostname verification hoặc chấp nhận mọi certificate. Xác định nguyên nhân trust chain, protocol, cipher hoặc provider trước khi điều chỉnh.

### 7.2. Serialization và deserialization

Nếu ứng dụng nhận serialized data từ nguồn không tin cậy, kiểm tra filter, allowlist class và giới hạn kích thước/depth. Nâng cấp JDK hoặc library có thể thay đổi default filter hoặc behavior.

Test cả dữ liệu hợp lệ và payload cần bị từ chối. Đảm bảo candidate không mở rộng tập class được deserialize ngoài dự kiến.

### 7.3. Security Manager và permission model

Security Manager đã bị deprecated từ các JDK mới và bị loại bỏ trong các release mới hơn. Ứng dụng còn phụ thuộc vào policy file hoặc SecurityManager API cần có kế hoạch thay thế bằng process/container isolation, OS permissions và các cơ chế bảo mật hiện hành.

Không giả định policy cũ tiếp tục bảo vệ ứng dụng chỉ vì JVM khởi động được. Xác minh behavior thực tế của runtime mục tiêu.

### 7.4. Dependency và native library security

Quét dependency theo quy trình của tổ chức, kiểm tra CVE, license và provenance. Xác minh native library được load từ path mong muốn, đúng version và không bị shadow bởi file cùng tên trong thư mục không tin cậy.

Giữ SBOM hoặc dependency manifest của baseline/candidate nếu quy trình release yêu cầu.

## 8. Kiểm thử hiệu năng

### 8.1. Các chỉ số cần so sánh

| Nhóm | Metric | Câu hỏi |
|---|---|---|
| Latency | p50, p95, p99 | Request tail có xấu đi không? |
| Throughput | Completed requests/s | Ứng dụng xử lý được bao nhiêu? |
| Errors | Error/timeout rate | Có regression chức năng hoặc timeout? |
| CPU | Process CPU, CPU/request | Runtime mới có tốn CPU hơn? |
| Allocation | Allocation rate, bytes/request | Có tạo object nhiều hơn? |
| GC | Pause, frequency, concurrent duration | Collector có thay đổi behavior? |
| Queue | Queue depth, wait time | Có nghẽn worker/dependency? |
| Threads | Live/peak thread count | Có tạo thêm thread hoặc starvation? |
| I/O | Socket/file latency | Có thay đổi behavior I/O? |

Không dùng một metric đơn lẻ. Candidate có thể tăng throughput nhưng p99 xấu hơn, hoặc giảm CPU bằng cách queue nhiều request hơn.

### 8.2. Chuẩn hóa theo công việc

Nếu candidate xử lý số request khác baseline, so sánh thêm CPU/request, allocation/request và bytes/batch. Ghi offered load và achieved throughput để phát hiện candidate đang từ chối hoặc xếp hàng request.

Đảm bảo payload và request mix giống nhau. Nếu dữ liệu thay đổi, memory footprint và cache hit rate có thể khác đáng kể.

### 8.3. Warmup và JIT

JIT compilation, class loading và profile-guided optimization khiến giai đoạn đầu khác steady state. Đo cold start riêng, sau đó warmup theo protocol cố định trước khi đo steady-state.

Không loại bỏ warmup nếu mục tiêu nâng cấp là startup latency hoặc serverless cold start. Trong trường hợp đó, startup là metric chính và phải có test riêng.

### 8.4. Kiểm tra GC và safepoint

Giữ cùng GC logging configuration cho baseline/candidate. Với JDK 9 trở lên, có thể dùng unified logging:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

Đối chiếu heap before/after, pause duration, concurrent cycle, promotion, old occupancy và safepoint. Đọc cả thời gian GC lẫn CPU do concurrent work tiêu thụ.

Nếu candidate đổi collector hoặc default GC, ghi rõ đó là một biến thay đổi. Không quy toàn bộ performance delta cho JDK nếu collector cũng đổi.

### 8.5. Java Flight Recorder

JFR có thể giúp giải thích CPU, allocation, lock contention, thread park, GC và I/O. Ví dụ ghi recording có thời lượng giới hạn:

~~~bash
jcmd <pid> JFR.start name=upgrade settings=profile duration=120s filename=upgrade.jfr
jfr summary upgrade.jfr
~~~

Dùng cùng JDK-compatible settings và duration ở baseline/candidate. Profile settings có overhead và event coverage phụ thuộc JDK; ghi lại cấu hình recording.

## 9. Kiểm thử ngân sách bộ nhớ

### 9.1. Java heap

Ghi:
- Heap used, committed và max.
- After-GC/live-set occupancy.
- Allocation rate và promotion.
- GC pause/frequency.
- Retained size của nhóm object nghi ngờ nếu cần.

Một candidate có heap committed lớn hơn không nhất thiết có leak; JVM có thể điều chỉnh commitment theo collector. Cần xem used/after-GC, max, GC behavior và process/container headroom.

### 9.2. Metaspace và code cache

Ghi MemoryPoolMXBean cho Metaspace, Compressed Class Space và Code Cache nếu runtime cung cấp. Theo dõi class loaded/unloaded, class loader count và compilation activity.

Tăng ban đầu sau warmup có thể bình thường. Tăng liên tục qua các chu kỳ tương đương có thể chỉ ra class loader retention hoặc generated code growth.

### 9.3. Direct buffer và native memory

Dùng BufferPoolMXBean cho direct/mapped buffer count, total capacity và memory used. Nếu NMT được bật, lấy baseline và diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
~~~

NMT không bao phủ mọi native allocation của thư viện bên thứ ba. Đối chiếu RSS/PSS và native library behavior nếu heap ổn định nhưng process memory tăng.

### 9.4. Thread, stack và file descriptor

Ghi ThreadMXBean live/peak thread count, OS thread count, thread dump, open file descriptors/handles và connection pool. Candidate có thể thay đổi thread scheduling hoặc executor behavior.

Linux:

~~~bash
ps -p <pid> -o pid,nlwp,rss,vsz,%cpu
cat /proc/<pid>/limits
ls /proc/<pid>/fd | wc -l
~~~

Windows có thể dùng Process Explorer hoặc Performance Monitor để ghi handle/thread count và private bytes. Không so sánh metric Windows với Linux nếu định nghĩa không tương đương.

### 9.5. Container memory và CPU

Với cgroup v2, lấy:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Đường dẫn có thể nằm trong subdirectory của cgroup mount. Ghi OOM events, CPU throttling và PID headroom. Container memory không đồng nghĩa heap; nó có thể bao gồm native memory, page cache và kernel charges.

## 10. Kiểm thử resource lifecycle và độ bền

Ngoài benchmark ngắn, chạy soak test đủ lâu để phát hiện:
- Heap/live set tăng theo chu kỳ.
- Direct buffer hoặc mapped memory không được release.
- Thread, executor hoặc scheduler tăng liên tục.
- File descriptor/socket không đóng.
- Connection pool không trả connection.
- Metaspace tăng sau redeploy hoặc dynamic class loading.
- Queue tăng khi downstream chậm.
- GC pause hoặc latency drift theo thời gian.

Thiết kế nhiều chu kỳ load, drain và quiescence. Giữ process sống qua các chu kỳ nếu cần kiểm tra tích lũy. Ghi metric ở cùng mốc lifecycle và tính growth slope theo thời gian hoặc số request.

Không kết luận leak chỉ vì RSS không giảm sau tải; allocator có thể giữ vùng nhớ để tái sử dụng. Tìm ownership evidence và kiểm tra usage có tiếp tục tăng hay đạt plateau.

## 11. Kiểm thử startup, shutdown và deployment lifecycle

Nâng cấp runtime có thể thay đổi thời gian startup, class loading, JIT warmup, shutdown hook hoặc cách process phản ứng với SIGTERM.

Kiểm tra:
- Cold-start time và readiness time.
- Health check trước/sau khi nhận traffic.
- Shutdown grace period.
- Đóng connection pool, executor và native resource.
- Flush log/metric và hoàn tất request đang chạy.
- Rolling deployment, restart và rollback.
- Redeploy nhiều lần để phát hiện class loader/thread leak.

Kiểm tra ứng dụng có xử lý SIGTERM đúng và không cần SIGKILL thường xuyên. Container orchestrator có thể chỉ cấp một khoảng thời gian hữu hạn để shutdown; cấu hình termination grace period phải phù hợp.

## 12. Quy trình thực hiện thử nghiệm trước nâng cấp

### 12.1. Giai đoạn 1: inventory và static checks

1. Ghi baseline build, JDK, flags, dependency và native library.
2. Lập ma trận nền tảng hỗ trợ.
3. Quét deprecated/internal JDK API.
4. Kiểm tra release notes và compatibility notes của vendor.
5. Xác định test case chức năng, bảo mật, hiệu năng và tài nguyên.
6. Đặt acceptance threshold và stop condition trước khi chạy.

### 12.2. Giai đoạn 2: chức năng và bảo mật

1. Build bằng toolchain mục tiêu.
2. Chạy unit/integration/contract tests.
3. Chạy persistence và serialization compatibility tests.
4. Kiểm tra TLS, certificate, provider và security configuration.
5. Kiểm tra native library load path và ABI.
6. Lưu test report và lỗi khác biệt giữa baseline/candidate.

Không bỏ qua test thất bại chỉ vì ứng dụng vẫn khởi động. Phân loại lỗi thành blocker, expected change hoặc test cần cập nhật có lý do.

### 12.3. Giai đoạn 3: performance và resource

1. Dựng baseline/candidate trong môi trường tương đương.
2. Warmup theo cùng protocol.
3. Phát cùng offered load và request mix.
4. Ghi APM, GC log, JFR và OS/container metrics.
5. Chạy nhiều lần độc lập.
6. Chạy soak/repeated-cycle test.
7. So sánh latency, throughput, CPU/request, memory growth và resource headroom.

### 12.4. Giai đoạn 4: canary và rollout

Sau khi test staging đạt, triển khai candidate trên một tỷ lệ nhỏ traffic hoặc một nhóm instance. Theo dõi:
- Error/timeout rate.
- p95/p99 latency.
- CPU/memory và throttling.
- GC pause và OOM event.
- Thread/queue/connection pool.
- TLS/connection failures và security alerts.

Tăng traffic theo từng bước nếu guardrail đạt. Không rollout toàn bộ chỉ dựa trên smoke test sau startup.

## 13. Tiêu chí go/no-go và rollback

### 13.1. Định nghĩa acceptance threshold

Đặt ngưỡng theo SLO và ngân sách thực tế. Ví dụ minh họa:
- Không có functional/contract regression chưa được chấp nhận.
- Không có security test critical/high bị fail mà chưa có exception được phê duyệt.
- p99 không vượt SLO và không tăng quá mức regression cho phép.
- Throughput đạt mục tiêu ở cùng offered load.
- Error/timeout rate không tăng đáng kể.
- Heap/native/container memory giữ headroom an toàn.
- Không có xu hướng tăng thread, file descriptor hoặc direct memory qua soak test.
- Startup/readiness/shutdown nằm trong deployment budget.

Không dùng các con số minh họa làm policy mặc định. Team phải ghi ngưỡng cụ thể trước khi chạy.

### 13.2. No-go

Dừng nâng cấp nếu:
- Functional contract hoặc data compatibility thất bại.
- TLS/certificate validation hoặc security control bị suy yếu.
- p99/throughput/error rate vượt guardrail.
- OOM, container restart hoặc resource exhaustion xảy ra.
- Native crash hoặc unresolved fatal warning xuất hiện.
- Soak test cho thấy memory/thread/FD tăng không đạt plateau.
- Rollback chưa được chứng minh khả thi.

### 13.3. Rollback có thể thực hiện

Trước rollout, lưu:
- Artifact và image digest baseline.
- JVM flags và runtime configuration cũ.
- Dependency lockfile và native library version.
- Database migration compatibility plan.
- Deployment manifest và traffic routing state.
- Quy trình rollback và người chịu trách nhiệm.

Sau rollback, xác minh process chạy đúng JDK/build cũ, health check pass, traffic phục hồi và không còn instance candidate. Nếu database schema đã thay đổi không tương thích ngược, rollback code có thể không đủ; phải có migration plan riêng.

## 14. Ví dụ: nâng JDK nhưng giữ nguyên ứng dụng

Giả sử một service nâng từ JDK LTS hiện tại lên JDK LTS tiếp theo, giữ nguyên source code và framework.

Protocol:
1. Build artifact giống nhau hoặc build riêng bằng toolchain đã ghi rõ.
2. Chạy baseline và candidate trong image tương đương, chỉ thay JDK.
3. Giữ cùng GC collector nếu mục tiêu là cô lập tác động JDK; nếu default collector đổi, đặt explicit collector giống nhau trong lượt đầu.
4. Chạy unit/integration/contract tests.
5. Kiểm tra TLS handshake, certificate chain và crypto provider.
6. Chạy workload 30 phút sau warmup, cùng offered rate.
7. Ghi p99, throughput, CPU/request, allocation, GC pause, RSS, thread và cgroup.
8. Chạy soak test nhiều giờ và lặp redeploy/shutdown.
9. Nếu đạt, chạy canary với traffic nhỏ và so sánh cùng guardrail.

Nếu candidate nhanh hơn nhưng dùng thêm 25% native memory, quyết định phải dựa trên container headroom và capacity budget. Không thể gọi là pass chỉ vì latency cải thiện.

## 15. Mẫu báo cáo nâng cấp

~~~text
Upgrade experiment ID:
Application / service:
Baseline revision / image digest:
Candidate revision / image digest:

Baseline JDK vendor/version/build:
Candidate JDK vendor/version/build:
OS / kernel / architecture:
Collector and JVM flags:
Framework / dependency versions:
Native libraries / ABI:
Container CPU / memory / PID limits:

Functional tests:
  Unit:
  Integration:
  API contract:
  Serialization/persistence:
  Startup/shutdown:

Security tests:
  TLS/protocol/cipher:
  Certificate/truststore:
  Crypto provider:
  Serialization filter:
  Dependency/native library scan:

Workload:
  Request mix / payload:
  Offered load / concurrency:
  Warmup:
  Measurement duration:
  Repeated runs / soak duration:

Performance:
  p50 / p95 / p99:
  Achieved throughput:
  Error/timeout rate:
  CPU/request:
  GC pause / allocation:

Resources:
  Heap after-GC:
  Metaspace / Code Cache:
  Direct/mapped buffer:
  Thread / file descriptor:
  NMT categories:
  RSS/PSS:
  Cgroup memory / CPU throttling:

Acceptance thresholds:
Observed regressions:
Raw artifacts / timestamps / checksums:
Canary result:
Rollback readiness:
Decision: GO / NO-GO / INCONCLUSIVE
Approver / date:
~~~

Báo cáo phải phân biệt số đo thực tế với ngưỡng mục tiêu. Lưu raw data, test report, JFR, GC log và manifest artifact theo chính sách truy cập.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ chạy unit test | Bỏ sót TLS, performance và resource regression | Kết hợp integration, load, soak và security tests |
| So sánh trên hai môi trường khác nhau | Nhiễu che hoặc tạo regression giả | Chuẩn hóa OS, CPU, limits và dependency |
| Thay JDK và framework cùng lúc | Không xác định nguyên nhân | Tách biến thay đổi theo từng lượt |
| Chỉ so CPU hoặc heap | Bỏ sót native, thread, FD và container | Đo ngân sách tài nguyên toàn process |
| Dùng achieved throughput làm offered load | Không thấy hệ thống từ chối/queue request | Ghi cả hai cùng queue và timeout |
| Bỏ qua warmup | JIT/class loading làm số đo lệch | Tách cold start và steady state |
| Chỉ benchmark ngắn | Leak chậm hoặc lifecycle issue không lộ | Thêm soak và repeated-cycle test |
| Tắt TLS validation để test pass | Tạo lỗ hổng bảo mật | Sửa trust chain/protocol/provider đúng cách |
| Dùng --add-opens vô thời hạn | Giữ phụ thuộc internal API | Ghi phạm vi, lý do và kế hoạch loại bỏ |
| Không test rollback | Không thể phục hồi an toàn | Diễn tập rollback trước rollout |
| Chỉ giữ ảnh dashboard | Không tái phân tích được | Lưu raw data và artifact có timestamp |
| Chấp nhận regression không có owner | Rủi ro bị quên sau release | Ghi exception, người phê duyệt và thời hạn |

## 17. Checklist trước khi phê duyệt nâng cấp

- [ ] Ghi baseline/candidate JDK, build, flags và dependency.
- [ ] Xác định OS, architecture, native ABI và container limits.
- [ ] Lập ma trận tổ hợp nền tảng cần hỗ trợ.
- [ ] Kiểm tra deprecated/internal API và module access.
- [ ] Chạy unit, integration, contract và persistence tests.
- [ ] Kiểm tra TLS, certificate, provider và serialization security.
- [ ] Xác minh native library path, version và ABI.
- [ ] Cố định workload, offered load, warmup và sampling interval.
- [ ] So sánh p95/p99, throughput, errors và CPU/request.
- [ ] So sánh heap, GC, Metaspace, code cache, direct buffer và thread.
- [ ] Đo RSS/PSS, file descriptors và cgroup headroom.
- [ ] Chạy soak/repeated-cycle và startup/shutdown tests.
- [ ] Lưu GC log, JFR, test report, raw metrics và checksums.
- [ ] Định nghĩa go/no-go, stop conditions và rollback.
- [ ] Chạy canary và theo dõi guardrails trước rollout toàn bộ.

## 18. Ghi nhớ

Một nâng cấp JVM/runtime chỉ nên được phê duyệt khi chức năng, bảo mật, hiệu năng và tài nguyên đều được kiểm chứng trên môi trường đại diện. Bắt đầu bằng inventory và ma trận tương thích; tạo baseline đáng tin cậy; chạy candidate với cùng workload, cùng measurement window và cùng giới hạn tài nguyên.

Kiểm tra cả contract/API, serialization, module/reflection, TLS/provider/certificate, JNI/native ABI và lifecycle. Đo p95/p99, offered load, achieved throughput, error rate, CPU/request, GC, heap/native memory, thread, file descriptor và cgroup. Dùng JFR/GC log để giải thích khác biệt, thêm soak test để phát hiện drift và leak chậm.

Đặt acceptance threshold và điều kiện dừng trước khi chạy. Giữ artifact, timestamp, raw data và cấu hình để có thể tái lập. Chỉ rollout theo canary khi candidate đạt guardrail; chuẩn bị rollback gồm cả code, runtime, dependency và database compatibility. Nếu môi trường không tương đương hoặc bằng chứng chưa đủ, kết luận là inconclusive thay vì phê duyệt theo cảm tính.
