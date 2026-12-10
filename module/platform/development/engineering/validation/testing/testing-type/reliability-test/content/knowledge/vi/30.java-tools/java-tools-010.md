# Lưu cấu hình và phiên bản công cụ phục vụ tái lập

Một reliability test chỉ có giá trị so sánh khi nhóm biết chính xác môi trường và công cụ đã tạo ra kết quả. Cùng một bài test có thể cho latency, GC pause, thread behavior hoặc recovery time khác nhau khi đổi JDK patch, JVM flags, GC algorithm, load generator, fault injector, dependency version hay cấu hình container. Nếu chỉ lưu kết quả PASS/FAIL mà không lưu cấu hình và phiên bản, nhóm khó xác định regression đến từ ứng dụng hay từ toolchain.

Tái lập không có nghĩa mọi lần chạy phải tạo ra từng byte telemetry giống nhau. Với hệ thống phân tán, lịch thread, network delay và thời điểm fault có tính biến thiên. Mục tiêu là giữ đủ provenance để dựng lại điều kiện thử nghiệm, hiểu các sai khác có chủ đích và so sánh kết quả trong cùng một hợp đồng đo lường.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào việc lưu cấu hình và phiên bản công cụ phục vụ tái lập. Nội dung kết nối toolchain Java với SLI/SLO, chạy dài hạn, fault injection, failover và bằng chứng phục hồi theo RTO/RPO.

## 1. Vì sao phải lưu cấu hình và phiên bản công cụ

Kết quả đo chịu ảnh hưởng của nhiều lớp:

- **Ứng dụng:** commit, build artifact, dependency và cấu hình runtime.
- **Java runtime:** vendor, JDK/JRE version, build number, JVM flags, GC và JIT.
- **Công cụ chẩn đoán:** `jcmd`, JFR, `jfr`, `jstack`, `jstat`, profiler và exporter.
- **Công cụ tạo tải:** phiên bản load generator, workload model, request mix, concurrency và seed.
- **Công cụ fault injection:** phiên bản injector, target, fault parameters, duration và lịch kích hoạt.
- **Nền tảng:** container image, CPU architecture, kernel, memory/CPU limits, runtime và orchestration config.
- **Dependency:** database, broker, cache, service giả lập, DNS, proxy và network policy.
- **Dữ liệu:** fixture, dataset version, seed tạo dữ liệu và trạng thái ban đầu.
- **Đo lường:** metric definitions, sampling interval, histogram buckets, trace sampling và clock source.

Nếu một lần chạy dùng JDK khác hoặc load generator khác, p99 latency có thể thay đổi dù code ứng dụng không đổi. Nếu fault injector thay đổi semantics, cùng tên kịch bản có thể gây mức lỗi khác. Nếu GC logging hoặc profiler được bật ở một lần nhưng tắt ở lần khác, overhead quan sát cũng khác.

Một run manifest đầy đủ giúp trả lời: chạy code nào, trên runtime nào, với flags nào, dùng tool nào, dữ liệu nào, fault nào, workload nào và kết quả được đo theo định nghĩa nào.

## 2. Phân biệt cấu hình, phiên bản và kết quả

Ba loại dữ liệu cần được quản lý riêng nhưng liên kết bằng cùng `test_run_id`:

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| Configuration | JVM flags, heap size, GC, timeout, retry policy, fault duration | Mô tả điều kiện chạy |
| Version/provenance | JDK build, tool version, container digest, app commit, dependency lockfile | Xác định chính xác thành phần đã dùng |
| Result/evidence | p99, GC pause, thread dump, fault timeline, RTO/RPO, final status | Mô tả điều đã xảy ra |

Không ghi cấu hình sau khi đã chạy bằng cách suy đoán từ default hiện tại. Hãy snapshot giá trị thực tế được truyền vào process và xác minh giá trị runtime đang áp dụng. Cấu hình khai báo có thể khác cấu hình hiệu lực do environment variable, command-line override, config server hoặc default của framework.

Nên lưu cả:

- Cấu hình dự kiến (declared configuration).
- Cấu hình đã resolve sau khi áp dụng biến môi trường và override (effective configuration).
- Runtime facts thu từ process hoặc platform.
- Các giá trị không thể lấy được và lý do thiếu.

## 3. Ghi nhận JDK/JRE chính xác

Chỉ ghi “Java 17” hoặc “Java 21” là chưa đủ. Các bản build, vendor và patch release có thể khác nhau về GC fix, JIT, TLS, container awareness hoặc diagnostic command.

Thông tin Java cần lưu:

- Java vendor/distribution.
- Runtime version đầy đủ và build number.
- JDK version dùng để compile và JDK/JRE dùng để chạy.
- `java.home`, executable path và architecture.
- JVM implementation, VM name/version và supported feature set.
- Các JVM flags hiệu lực, gồm heap, GC, JIT, thread stack và diagnostic options.
- Container awareness và resource limits mà JVM nhìn thấy.
- Module/agent được load và phiên bản của chúng.

Ví dụ thu thập phiên bản:

```bash
java -version
javac -version
```

Hai lệnh này cho biết Java executable và compiler được phân giải từ `PATH`. Trong CI, cần lưu cả đường dẫn executable hoặc image/toolchain reference để tránh trường hợp `java` và `javac` đến từ hai cài đặt khác nhau.

Với process đang chạy, dùng `jcmd` thuộc JDK tương thích và có quyền attach phù hợp:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
```

Các lệnh này giúp đối chiếu runtime version, flags và command line thực tế. Kết quả có thể chứa đường dẫn hoặc tham số nhạy cảm; cần lọc/redact trước khi đưa vào artifact. Không dump toàn bộ system properties một cách tự động nếu chưa kiểm tra khả năng lộ secret.

## 4. Lưu JVM flags và cấu hình runtime hiệu lực

Các flags có thể ảnh hưởng trực tiếp đến reliability test:

- `-Xms`, `-Xmx`: heap ban đầu và tối đa.
- `-Xss`: kích thước stack cho thread.
- GC selection và GC tuning flags.
- `-XX:MaxRAMPercentage` hoặc giới hạn liên quan container.
- JFR recording settings và thời gian lưu.
- GC logging, log rotation và safepoint logging.
- JIT/compiler flags.
- `-D` system properties và cấu hình framework.
- Agent/profiler, Java native agent và instrumentation.
- Timeout, retry, connection pool, worker pool và queue limits.

Lưu command line sau khi redaction và lưu danh sách flags hiệu lực từ JVM. Đối với flags không được nhận diện, deprecated hoặc ignored, ghi cảnh báo khởi động nếu có. Một flag xuất hiện trong script không có nghĩa JVM đã áp dụng nó.

Đừng chỉ lưu file `JAVA_OPTS` hoặc manifest của deployment. Các giá trị có thể bị wrapper, entrypoint hoặc platform inject thêm. Nên kết hợp cấu hình khai báo với `jcmd VM.flags` và thông tin runtime để phát hiện drift.

## 5. Phiên bản và cấu hình của công cụ Java

Reliability testing thường sử dụng nhiều công cụ Java. Cần lưu version, nguồn cài đặt, checksum hoặc image digest, và khả năng tương thích với JDK mục tiêu.

| Công cụ | Thông tin cần lưu | Lưu ý khi tái lập |
|---|---|---|
| `jcmd` | JDK build, executable path, command used | Nên dùng tool tương thích với JVM được attach |
| Java Flight Recorder | JDK/JFR version, recording profile, event settings, max age/size | Recording profile khác nhau tạo overhead và dữ liệu khác nhau |
| `jfr` CLI | JDK build, export/print options | Cùng recording có thể được trình bày khác theo tool version/options |
| `jstack` | JDK build, flags và thời điểm snapshot | Thread dump là snapshot; thời điểm lấy rất quan trọng |
| `jstat` | JDK build, sampling interval và options | Không so sánh trực tiếp nếu interval/counter semantics khác |
| Async profiler hoặc profiler khác | Tool version, native library, event mode, sampling rate | Có thể thay đổi CPU/memory overhead và cách lấy mẫu |
| GC log parser | Parser version, format support và command options | Parser cũ có thể bỏ sót tag hoặc diễn giải sai format mới |
| Load generator | Version, plugin/module, runtime và workload file | Throughput/latency phụ thuộc generator và scheduling model |

Nếu công cụ được đóng gói cùng JDK, ghi JDK build và đường dẫn binary. Nếu cài độc lập, lưu version riêng. Không giả định tool version bằng app version.

## 6. Phiên bản build tool và dependency

Build tool và dependency ảnh hưởng đến artifact được test. Ghi:

- Maven/Gradle version và wrapper version.
- Plugin version, compiler plugin và test framework version.
- Dependency lockfile hoặc resolved dependency tree.
- Repository/mirror reference và checksum của artifact quan trọng.
- Build profile, compiler options, annotation processor và generated code version.
- Build JDK và target bytecode version.
- Application artifact checksum hoặc container image digest.

Dùng Maven Wrapper hoặc Gradle Wrapper để pin build tool. Với dependency, bật cơ chế lock/verification phù hợp và lưu file lock/checksum. Tránh dynamic version như `latest`, version range hoặc plugin không pin nếu mục tiêu là so sánh có thể tái lập.

Ví dụ lưu phiên bản build tool:

```bash
./mvnw --version
./gradlew --version
```

Chỉ chạy lệnh tương ứng với dự án. Wrapper file và distribution URL cần được quản lý trong source control; nếu distribution được tải về, xác minh checksum theo policy của tổ chức.

## 7. Container, host và resource limits

JVM có thể hành xử khác nhau theo CPU architecture, kernel, container runtime và resource limit. Lưu ít nhất:

- OS distribution/version, kernel version và architecture.
- Container runtime/orchestrator version.
- Container image digest, không chỉ tag có thể thay đổi.
- CPU request/limit, memory request/limit và quota.
- CPU throttling, NUMA/CPU set nếu có ảnh hưởng.
- Filesystem/storage class, disk throughput và dung lượng tạm.
- Network mode, DNS configuration, proxy và network policy.
- Pod/node placement, zone/region và failure domain.
- JVM container support flags hoặc runtime detection.

Nếu chạy trong Kubernetes hoặc nền tảng tương tự, lưu manifest đã resolve và thông tin pod/node tại thời điểm test. Pod spec trong repository không đủ nếu admission controller, autoscaler hoặc platform inject giá trị khác.

Không đưa node name, IP hoặc metadata nội bộ nhạy cảm ra ngoài phạm vi artifact được phép. Có thể thay bằng identifier ổn định đã được phê duyệt, miễn vẫn liên kết được topology của lần chạy.

## 8. Pin phiên bản dependency và topology

Dependency cần được định danh chính xác, không chỉ bằng tên service:

- Database engine/version, configuration profile và replication topology.
- Broker version, protocol, partition count và consumer configuration.
- Cache engine/version, cluster/shard topology và eviction policy.
- Service giả lập/stub version và response profile.
- Proxy, service mesh, DNS resolver và network emulator version.
- TLS/library version và certificate profile không chứa private key.
- Schema version, migration revision và event contract version.

Ghi cả phiên bản lẫn cấu hình có thể ảnh hưởng đến failure mode: timeout, retry, pool size, replication mode, persistence, durability, quorum, partition assignment và retention.

Nếu dependency là managed service không cho biết build cụ thể, lưu provider/service tier, region, API version, maintenance window nếu được công bố và snapshot cấu hình quan sát được. Ghi rõ phần version không thể biết; không tự suy đoán.

## 9. Lưu workload, seed và dữ liệu đầu vào

Một lần chạy không thể tái lập nếu không biết tải được tạo như thế nào. Lưu:

- Workload definition và checksum.
- Open-loop/closed-loop model.
- Offered arrival rate, concurrency, ramp-up, steady-state và ramp-down.
- Request mix, payload size, key distribution và tenant distribution.
- Think time, pacing, timeout và retry policy.
- Test data fixture version, dataset size và schema revision.
- Random seed cho dữ liệu, thứ tự request hoặc fault scheduling nếu công cụ hỗ trợ.
- Generator host/resource limit và số worker.
- Achieved throughput, scheduling delay và generator saturation.

Seed giúp tái tạo chuỗi lựa chọn giả ngẫu nhiên, nhưng không bảo đảm toàn bộ hệ thống phân tán chạy lại cùng thứ tự. Thread scheduling, network timing và external dependency vẫn có thể khác. Lưu cả seed lẫn observed event timeline.

Không lưu dữ liệu production nhạy cảm làm fixture nếu không có phê duyệt và kiểm soát. Dùng synthetic hoặc sanitized dataset có schema và phân bố đại diện. Lưu checksum/version để biết dataset có thay đổi giữa các run hay không.

## 10. Lưu fault injection plan và kết quả thực tế

Để tái lập failure mode, manifest phải mô tả cả kế hoạch lẫn fault thực sự đã xảy ra:

- Fault type: process kill, network delay/loss, dependency error, CPU/memory pressure hoặc failover.
- Target identity/scope: service, instance, zone, dependency hoặc test namespace.
- Injector name/version và configuration checksum.
- Start condition, trigger, duration, intensity và stop condition.
- Random seed nếu có.
- Thời điểm bắt đầu/kết thúc thực tế và event ID.
- Kết quả xác minh fault: packet loss quan sát được, process exit, dependency status hoặc leader change.
- Recovery action và thời điểm fault được loại bỏ.

Không chỉ lưu “fault=network partition”. Cần lưu mức độ và phạm vi partition, đường nào bị chặn, chiều traffic nào bị ảnh hưởng và cách xác minh. Một injector báo success không tự chứng minh target đã trải qua fault.

Nếu fault được điều chỉnh trong lúc chạy, ghi lại thay đổi theo timestamp và người/automation thực hiện. Không ghi đè cấu hình gốc; giữ cả planned config và event log của thay đổi runtime.

## 11. Định nghĩa measurement contract ổn định

Khi so sánh nhiều lần chạy, phải dùng cùng định nghĩa SLI/SLO hoặc ghi rõ phiên bản định nghĩa đã thay đổi.

Measurement contract nên nêu:

- Metric name, type, unit và label set.
- Histogram buckets hoặc percentile calculation method.
- Sampling interval và scrape/export interval.
- Request population, denominator và exclusion rules.
- Error classification và timeout semantics.
- Latency boundaries: client-side, server-side hay end-to-end.
- Clock source, timestamp precision và clock skew tolerance.
- Trace sampling rate và log filtering policy.
- SLO window, target và burn-rate calculation nếu áp dụng.
- RTO/RPO start/end predicates và data reconciliation rule.

Nếu một phiên bản load generator dùng HDR histogram khác hoặc thay đổi cách tính percentile, p99 giữa hai run có thể không so sánh trực tiếp. Ghi rõ measurement tool và algorithm để tránh kết luận regression sai.

## 12. Tạo run manifest bất biến

Mỗi lần chạy nên tạo manifest ngay trước khi workload bắt đầu. Manifest chứa run ID, timestamp, app revision, toolchain, effective configuration, dependency topology, workload, fault plan và measurement contract.

Sau khi bắt đầu test, không sửa manifest gốc. Nếu có thay đổi runtime, ghi thành event/override riêng với timestamp, source và lý do. Khi hoàn tất, thêm reference tới final status và artifact index hoặc tạo một manifest kết thúc có liên kết hash tới manifest ban đầu.

Một cấu trúc artifact gợi ý:

```text
reliability-run-20261210-0042/
  manifest.json
  effective-config.json
  tool-versions.json
  dependency-topology.json
  workload/
    profile.yaml
    dataset-manifest.json
  faults/
    planned-faults.yaml
    fault-events.jsonl
  measurements/
    measurement-contract.yaml
    slo-summary.json
    raw-metrics.ndjson
  evidence/
    jfr/
    gc/
    thread-dumps/
    logs/
  final-status.json
  artifact-index.json
  checksums.sha256
```

Tên và định dạng có thể điều chỉnh theo CI/provider. Điều quan trọng là các file cùng trỏ về một `test_run_id` và manifest ghi rõ file nào bắt buộc cho scenario.

## 13. Hash, checksum và provenance

Hash giúp xác minh một artifact/configuration có bị thay đổi giữa các lần lưu hoặc chuyển giao hay không. Nên tạo checksum cho:

- Application binary/container image reference.
- Tool binary hoặc container image.
- Workload/fault configuration.
- Dataset manifest hoặc sanitized fixture.
- Dependency lockfile và measurement contract.
- Raw evidence bundle và final manifest.

Ví dụ:

```bash
sha256sum workload/profile.yaml
sha256sum faults/planned-faults.yaml
sha256sum checksums.sha256
```

Lệnh hash cụ thể phụ thuộc OS; trên Windows có thể dùng `Get-FileHash`. Lưu algorithm và checksum trong artifact index. Checksum phát hiện thay đổi bytes, nhưng không tự chứng minh nguồn tạo ra file. Nếu cần provenance mạnh hơn, dùng chữ ký manifest, CI identity/attestation hoặc storage có versioning/immutability theo policy.

Không dùng checksum của một file manifest chứa chính checksum của nó theo cách tạo vòng lặp. Có thể tách payload manifest và signature/checksum envelope hoặc bỏ trường tự tham chiếu.

## 14. Phân biệt tái lập chính xác và tái lập theo semantics

Trong test Java thuần hoặc benchmark có input cố định, có thể tái lập chính xác một số đầu vào và cấu hình. Trong hệ thống phân tán, kết quả thời gian thường có biến thiên do scheduler, network, garbage collection, host contention và dependency.

Nên xác định cấp độ tái lập:

| Cấp độ | Mục tiêu | Ví dụ |
|---|---|---|
| Exact input | Cùng binary, config, data fixture và seed | Dựng lại cùng test input |
| Environment pinned | Cùng JDK/tool/dependency/container digest và resource limits | So sánh run trên toolchain đã pin |
| Scenario reproducible | Cùng workload/fault semantics và acceptance criteria | Lặp lại network delay trong cùng phạm vi |
| Statistical reproducibility | Phân bố kết quả nằm trong khoảng tương đương qua nhiều lần chạy | So sánh p95/p99 và error rate qua nhiều sample |

Không hứa rằng một distributed run sẽ có cùng từng timestamp. Thay vào đó, định nghĩa tolerance, số lần lặp, confidence/quantile và điều kiện môi trường đủ tương đương.

## 15. Phát hiện configuration drift giữa các run

Trước khi so sánh hai run, tạo diff có cấu trúc giữa manifest:

- JDK vendor/build và JVM flags.
- App commit/image digest và dependency lockfile.
- Tool version và profiler/collector settings.
- Container CPU/memory limits và host class.
- Dependency version/topology/configuration.
- Workload rate, request mix, data size và random seed.
- Fault target, intensity, duration và injector version.
- Metric definitions, sampling interval và histogram buckets.

Phân loại khác biệt:

- **Expected change:** biến độc lập của experiment, ví dụ một JVM flag được thử nghiệm có chủ đích.
- **Controlled environment change:** nâng JDK hoặc database theo kế hoạch; cần baseline mới hoặc phân tích riêng.
- **Unintended drift:** runner dùng JDK khác, container tag trỏ sang image mới hoặc dependency tự cập nhật.
- **Unknown:** không có đủ metadata để xác định khác biệt.

Không gộp kết quả có drift quan trọng vào cùng một trend mà không ghi chú. Nếu JDK patch hoặc GC config thay đổi, một biến động GC pause có thể không phải regression của application code.

## 16. Tích hợp vào CI/CD

Pipeline nên tạo provenance tự động để giảm phụ thuộc vào ghi chép thủ công:

1. Resolve source commit, build artifact digest và dependency lockfile.
2. Resolve JDK/toolchain và in version vào log.
3. Snapshot declared/effective configuration đã redaction.
4. Ghi container image digest, resource limits và dependency topology.
5. Snapshot workload, data fixture và fault plan.
6. Tạo `test_run_id` và manifest trước khi chạy.
7. Chạy baseline, fault và recovery theo scenario.
8. Thu JFR/GC/thread/log/metric theo policy.
9. Ghi các runtime override và fault event theo timeline.
10. Tạo final status, artifact index và checksums.
11. Upload bundle lên storage bền vững và xác minh readback.

Build tool nên được pin bằng wrapper; container nên tham chiếu digest; dependency nên được khóa; script test nên version control. Nếu pipeline dùng runner image thay đổi thường xuyên, lưu runner image/build identity vào manifest.

Ví dụ pseudocode pipeline:

```yaml
steps:
  - name: Capture toolchain
    run: capture-java-tool-versions
  - name: Resolve effective config
    run: export-redacted-runtime-config
  - name: Create run manifest
    run: create-manifest-with-run-id
  - name: Run reliability experiment
    run: execute-workload-and-fault-plan
  - name: Collect evidence
    run: export-jfr-gc-logs-metrics-and-status
    when: always
  - name: Verify artifact bundle
    run: validate-index-and-checksums
    when: always
  - name: Upload evidence
    run: upload-immutable-run-bundle
    when: always
```

Đây là pseudocode trung lập CI provider, không phải file cấu hình chạy trực tiếp. Cần ánh xạ `when: always` và upload semantics theo nền tảng đang dùng, đồng thời kiểm tra cancellation/crash behavior.

## 17. Bảo mật cấu hình và artifact

Configuration snapshot có thể chứa secret: database password, API token, private endpoint, certificate path hoặc credential được inject qua environment. Không lưu nguyên trạng mọi biến môi trường.

Thực hành an toàn:

- Dùng allowlist các biến cần thiết thay vì dump toàn bộ environment.
- Redact secret/token/password/cookie/private key trước khi ghi artifact.
- Giữ tên biến và metadata cần thiết nhưng thay giá trị nhạy cảm bằng marker ổn định.
- Không đưa credential vào command line nếu process listing/log có thể lộ; dùng secret manager hoặc file/descriptor an toàn theo platform.
- Hạn chế quyền đọc manifest và raw diagnostics theo project/role.
- Mã hóa khi truyền và khi lưu theo policy.
- Đặt retention cho raw config và evidence; xóa theo lịch được phê duyệt.
- Audit việc tải xuống/chia sẻ artifact nhạy cảm.

Redaction không được phá khả năng so sánh. Ví dụ, thay secret bằng `REDACTED` và ghi secret version/reference không nhạy cảm để biết hai run dùng cùng secret revision hay không, nếu policy cho phép.

## 18. Ví dụ thực hành: so sánh GC behavior sau khi nâng JDK

Một service Java chạy reliability soak test trước và sau khi nâng JDK patch. Nhóm muốn biết p99 latency và GC pause có thay đổi không.

**Trước khi chạy:** lưu app commit/image digest, JDK vendor/build, heap/GC flags, container limits, workload profile, dataset seed, JFR settings, GC logging flags, load generator version và measurement contract. Ghi dependency versions/topology.

**Baseline:** chạy cùng workload đủ thời gian warm-up và steady-state. Thu JFR, GC log, CPU/heap, p95/p99, throughput, error rate và generator scheduling delay. Lưu manifest cùng checksums.

**Run sau nâng cấp:** chỉ thay JDK build đã định. Giữ các biến khác như workload, app binary, flags, dependency, resource limits và tool version giống nhau nếu tương thích. Nếu bắt buộc đổi flag hoặc profiler do JDK mới, ghi rõ đây là biến bổ sung.

**So sánh:** diff manifest trước khi đọc kết quả. So sánh GC pause distribution, allocation rate, CPU, p99, throughput và error budget. Lặp nhiều lần nếu variance lớn; không kết luận từ một run đơn lẻ.

Nếu load generator version khác hoặc histogram bucket thay đổi, hai p99 không thể so sánh trực tiếp nếu chưa chuẩn hóa measurement. Nếu container CPU limit khác, throughput và GC scheduling có thể thay đổi độc lập với JDK.

## 19. Mẫu run manifest

```yaml
reliability_run:
  test_run_id: reliability-run-20261210-0042
  source:
    commit: approved_commit_sha
    application_image_digest: sha256:approved_digest
    dependency_lockfile_sha256: approved_checksum
  java:
    vendor: approved_distribution
    runtime_version: full_runtime_build
    compiler_version: full_compiler_build
    executable_reference: pinned_toolchain_path_or_image
    jvm_flags_sha256: approved_checksum
    gc_configuration: approved_gc_profile
  tools:
    jcmd_version: same_jdk_build_or_recorded_version
    jfr_settings: approved_recording_profile
    profiler_version: pinned_version_or_not_used
    load_generator_version: pinned_version
    fault_injector_version: pinned_version
  platform:
    os_kernel: recorded_kernel
    architecture: recorded_architecture
    container_image_digest: sha256:approved_digest
    cpu_limit: approved_cpu_limit
    memory_limit: approved_memory_limit
  dependencies:
    database_version: recorded_version
    broker_version: recorded_version
    cache_version: recorded_version
    topology_revision: approved_revision
  workload:
    profile_sha256: approved_checksum
    dataset_revision: approved_fixture_revision
    random_seed: recorded_seed
    offered_rate: approved_rate
  fault:
    plan_sha256: approved_checksum
    injector_profile: approved_profile
    actual_fault_events: artifact_reference
  measurement:
    contract_version: approved_version
    histogram_definition: approved_definition
    sampling_interval: approved_interval
  evidence:
    artifact_index: artifact-index.json
    checksums: checksums.sha256
```

Các giá trị `approved_*` là chỗ điền giá trị thực tế, không phải default. Không lưu secret vào manifest. Nếu một trường không có sẵn, ghi `unknown` hoặc `not_exposed` kèm lý do thay vì tự suy đoán.

## 20. PASS, FAIL và INCONCLUSIVE

**PASS** khi:

- Manifest được tạo trước run và gắn với đúng `test_run_id`.
- JDK, toolchain, app artifact, dependency và platform được định danh đủ theo yêu cầu scenario.
- Effective config và runtime facts được snapshot, redaction đúng.
- Workload, data fixture, seed, fault plan và measurement contract có version/checksum.
- Fault event và runtime override được ghi theo timeline.
- Artifact index/checksum hợp lệ và bundle có thể đọc lại.
- Khác biệt giữa các run được phát hiện và phân loại trước khi so sánh.

**FAIL** khi có bằng chứng vi phạm yêu cầu kiểm thử, ví dụ tool version drift ngoài policy, config hiệu lực khác cấu hình được duyệt, fault không đúng mức đã định, hoặc kết quả reliability vượt SLO. Nếu mục tiêu của test là xác minh provenance, thiếu manifest hoặc checksum bắt buộc cũng là FAIL.

**INCONCLUSIVE** khi không thể xác định toolchain/runtime thực tế, thiếu nguồn dữ liệu độc lập, collector không hoạt động hoặc môi trường thay đổi ngoài kiểm soát khiến phép so sánh không còn hợp lệ; chưa có vi phạm khác được xác minh.

Không kết luận PASS chỉ vì file manifest tồn tại. Cần xác minh giá trị trong manifest phản ánh runtime thực tế và artifact tương ứng có thể truy xuất.

## 21. Những sai lầm thường gặp

- **Chỉ ghi major JDK version.** Bỏ qua vendor, patch, build và compiler/runtime mismatch.
- **Dùng tag container có thể thay đổi.** Cùng tag nhưng image digest khác.
- **Không pin build tool/plugin/dependency.** Build có thể resolve artifact khác ở lần chạy sau.
- **Lưu script thay cho effective config.** Runtime có thể nhận override từ platform hoặc environment.
- **Không ghi tool version.** JFR/parser/load generator thay đổi cách thu hoặc tính metric.
- **Không lưu workload và seed.** Không tái tạo được request mix hoặc fault schedule.
- **Không xác minh fault thực tế.** Injector báo thành công nhưng target không chịu fault.
- **Không lưu measurement contract.** p99, error rate hoặc SLO giữa các run có thể dùng định nghĩa khác.
- **Dump toàn bộ environment.** Artifact vô tình chứa secret.
- **Sửa manifest sau khi chạy.** Mất dấu thay đổi runtime và provenance ban đầu.
- **Đòi hỏi kết quả distributed run giống từng byte.** Bỏ qua tính biến thiên vốn có; cần so sánh thống kê và semantics.
- **So sánh hai run có drift mà không ghi nhận.** Kết luận sai về regression hoặc cải thiện.

Lưu cấu hình và phiên bản công cụ phục vụ tái lập biến kết quả reliability test thành bằng chứng có thể giải thích và so sánh. Pin JDK/toolchain/dependency, snapshot cấu hình hiệu lực, version workload/fault plan, định nghĩa measurement và checksum artifact giúp nhóm phân biệt thay đổi của ứng dụng với thay đổi môi trường. Với hệ thống phân tán, tái lập tốt còn cần ghi timeline và chấp nhận biến thiên có kiểm soát; điều quan trọng là cùng một hợp đồng thử nghiệm, cùng nguồn dữ liệu và đủ provenance để kiểm tra lại kết luận SLI/SLO, failover và phục hồi.
