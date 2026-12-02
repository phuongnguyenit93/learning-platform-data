# Triển khai từng bước, theo dõi chỉ số và chuẩn bị rollback

> **Chương:** Nâng cấp ứng dụng lên Java 24 · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> **Mục tiêu:** thiết kế một kế hoạch nâng cấp JVM có thể thực hiện và đảo ngược an toàn: **kiểm kê → baseline → thử runtime mới → kiểm thử tương thích → triển khai canary/blue-green → theo dõi SLO và JVM metrics → quyết định mở rộng hoặc rollback**. Dùng Java 24 như mốc kỹ thuật vì nhiều cải tiến quan trọng bắt đầu ở release này; với **dịch vụ sản xuất mới cuối 2026**, ưu tiên **JDK còn được cập nhật**, chẳng hạn **JDK 25 LTS**, hoặc bản đích đã được tổ chức phê duyệt. **JDK 24 non-LTS không nên được chọn như đích vận hành lâu dài** chỉ để dùng các khả năng của Java 24.

## 1. Tư duy migration: triển khai có điều kiện, không chỉ đổi `JAVA_HOME`

Đổi từ JDK 17/21 sang JDK 24 hoặc cao hơn có thể không yêu cầu sửa nhiều mã nguồn, nhưng hành vi runtime và lớp phụ thuộc có thể thay đổi:

- **JVM startup và options:** GC flags đã bị xóa/obsolete, `java.security.manager` không còn được bật, các lựa chọn AOT/CDS/JIT có thể cần tạo lại artifact.
- **Thư viện và framework:** bytecode instrumentation, agents, ORM, JSON libraries, JNI/FFM, native artifacts và TLS providers có thể khác tương thích.
- **Ứng dụng:** định dạng thời gian, số, locale, serialization, reflection, đồng thời, startup hoặc thứ tự xử lý event có thể đổi.
- **Hạ tầng:** image JVM, OS/libc/arch, CPU quota, cgroup memory limit, health checks, certificate/truststore và môi trường deploy.
- **Dữ liệu:** nếu cùng release thay DB schema, message format hoặc ký/mã hóa dữ liệu, **hạ runtime không đồng nghĩa quay lại được trạng thái dữ liệu**.

**Oracle Migration Guide khuyến nghị thử chạy ứng dụng bằng runtime mới trước khi biên dịch lại**, rồi lặp vòng cập nhật dependencies, biên dịch khi cần và phân tích bằng `jdeps`. Từ đó hình thành một nguyên tắc triển khai có thể rollback:

> **Tách nâng cấp runtime khỏi thay đổi ngôn ngữ/API, DB schema và nghiệp vụ** trong các giai đoạn đầu. Giảm số biến thay đổi giúp biết lỗi đến từ đâu và giữ tùy chọn quay lại bản đã biết ổn định.

Nguồn: [Oracle JDK 24 — Preparing for Migration](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html), [Oracle JDK 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html).

### 1.1. Chọn target release dựa trên vòng đời thực

| Mốc | Ý nghĩa cuối 11/2026 | Cách áp dụng |
| --- | --- | --- |
| **JDK 21 LTS** | Có thể đang là baseline ổn định của ứng dụng | Giữ image/artifact cũ để fallback, nếu vẫn được bảo trì |
| **JDK 24** (03/2025) | Mốc xuất hiện JEP 491, 484, 485, 483, 472, 486 và ML-KEM/ML-DSA; **non-LTS** | Dùng để hiểu compatibility/feature origin; không mặc định chọn làm đích production mới |
| **JDK 25 LTS** (09/2025) | Đích LTS sau Java 24, có API chuẩn từ 24 và các bổ sung mới | Lựa chọn mạnh cho dịch vụ cần cập nhật dài hạn |
| **JDK 26** (03/2026) | Non-LTS, thêm các cảnh báo liên quan final-field mutation | Cần kiểm thử riêng nếu nằm trên upgrade path |
| **JDK 27** (09/2026) | Release mới nhất đã GA vào 29/11/2026, **non-LTS** | Đánh giá nếu cần tính năng mới, chấp nhận cadence nâng cấp ngắn hơn |
| **JDK 28** | Chưa GA tính đến 29/11/2026 | Không mô tả các thay đổi tương lai là đã có trong JDK 27 |

**LTS không đồng nghĩa “cập nhật mãi mãi”.** Chính sách hỗ trợ và bản vá phụ thuộc vendor, gói dịch vụ, bản update và kỳ hạn. Mỗi release plan phải ghi **JDK vendor/build/update chính xác** và cách nhận security fixes. Không lập rollback về một **runtime đã hết cập nhật** như phương án lâu dài; nếu bắt buộc quay lại tạm thời, phải có hạn đóng rủi ro và kế hoạch vá tiến.

Nguồn: [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html).

## 2. Tách hai trục: đổi runtime và đổi code/feature

Phần lớn khó khăn rollback xuất phát từ việc thay **quá nhiều trục trong cùng một deploy**. Hãy phân biệt:

| Trục | Thay đổi ví dụ | Có thể rollback đơn giản? |
| --- | --- | --- |
| **A — JVM runtime only** | Chạy **cùng application artifact bytecode** trên JDK 25 thay JDK 21 | **Có điều kiện**: artifact cũ vẫn tương thích, behavior/configs/state chưa thay |
| **B — Dependencies** | Nâng framework, JDBC/Netty/serialization lib hoặc Java agent | **Có điều kiện**: artifact và protocol backward-compatible |
| **C — Java language/API** | Bắt đầu dùng Stream Gatherers/Class-File API của JDK 24 trong mã build | **Không** tự chạy được trên JDK 21; cần build cũ hoặc rollback profile riêng |
| **D — JVM performance options** | Bật AOT cache, compact object headers, đổi GC | Có thể đảo flags/image, nhưng **cần đo riêng** |
| **E — Persistent state** | DB migration, queue event schema, data encryption key format | Có thể **không đảo được**, phải có kế hoạch expand/contract hoặc khôi phục dữ liệu an toàn |
| **F — Hạ tầng/network** | TLS policies, base image, libc, CPU/memory requests, service routing | Tùy hệ thống, cần duy trì cấu hình cũ có thể khởi động lại |

### 2.1. Ba giai đoạn để giữ rollback dễ nhất

**Giai đoạn 1 — “runtime swap”**: giữ nguyên application bytecode và phần lớn dependencies, thay chỉ JVM image/update, khởi chạy với cấu hình tương đương. Chỉ thay các JVM flags đã không còn hợp lệ. **Không đổi schema hay sử dụng API mới**.

**Giai đoạn 2 — “dependency modernization”**: nâng những libraries gây lỗi hoặc chưa hỗ trợ JDK mới, vẫn hạn chế thay đổi nghiệp vụ, hoàn thiện test coverage và quan sát.

**Giai đoạn 3 — “feature adoption”**: sau khi vận hành ổn định, lần lượt đưa các tính năng Java 24+ vào mã và benchmark. Mỗi tính năng có rollout riêng; khi đưa classfile/API mới vào, **hạ JVM xuống 21 có thể không còn chạy được cùng artifact**.

```mermaid
flowchart LR
    A["Baseline: JDK cũ + app v1 + schema S1"] --> B["Canary: JDK mới + app v1 + S1"]
    B --> C{"SLO & compatibility PASS?"}
    C -- "Không" --> R["Rollback runtime/image cũ"]
    C -- "Có" --> D["Nâng dependencies có test"]
    D --> E["Áp dụng Java 24+ APIs"]
    E --> F["Migrations dữ liệu/protocol độc lập"]
    F --> G["Mỗi bước có gate + rollback riêng"]
```

**Không lấy cùng một nhãn “rollback” cho cả sáu trục.** Cần biết rollback **traffic**, **application image**, **JVM flags**, **database schema**, **message contracts** hay **feature flag** — mỗi thứ có phương pháp và tính khả nghịch khác nhau.

## 3. Lập inventory và hồ sơ thay đổi trước khi deploy

Tối thiểu phải có một **migration record** như sau:

| Trường | Cần ghi | Mẫu minh họa |
| --- | --- | --- |
| Service, owner, on-call | Tên dịch vụ và người chịu quyết định go/no-go | `orders-api / platform + product SRE` |
| Source build | Commit/tag, JAR digest, SBOM/dependency lock | `git sha-... / sha256:...` |
| Runtime **before/after** | Vendor, exact `java -version` output, base image digest | `JDK 21.0.x → 25.0.x` |
| Java compile target | `--release`, classfile level, library bytecode minimum | `--release 21` trong bước runtime-only |
| Runtime launch | `java` path, flags, GC, Xmx/Xms, TLS policies, agents | `-XX:+UseG1GC`, `-Xmx1g` |
| Platform | OS/arch, libc, container, CPU/RAM quota | `linux/amd64 2 vCPU 2GiB` |
| State dependencies | DB schema, broker consumers/producers, Redis cache, file formats | `schema S1; messages v2` |
| Baseline metrics | Throughput, errors, p95/p99, GC, CPU, RSS, startup | Bản báo cáo có timestamp |
| Canary gate | Tập điều kiện số và số mẫu tối thiểu | `p99 <= 1.2 × baseline`, giới hạn tuyệt đối |
| Rollback artifact | Image cũ/digest, manifests, configs, cache policies | Image có thể pull lại và start được |
| Decision rights | Ai phê duyệt rollout, ai được pause/rollback | `on-call + release owner` |
| Evidence | CI, JFR, GC logs, traces, DB checks, dashboard links | Lưu trong hệ thống có quyền truy cập |

**Không lưu passwords, tokens hoặc private keys trong migration record/log**. Dùng reference tới secret manager và ghi **key IDs/certificate metadata không bí mật** nếu cần.

### 3.1. Bốn loại kiểm thử nền phải có

1. **Static/compatibility:** Java bytecode level, deprecated/internal APIs, JNI native paths, removed flags, frameworks.
2. **Functional:** business workflows, JSON/serialization, JDBC transactions, authentication, TLS/certs, message formats.
3. **Nonfunctional:** startup/cold start, steady-state CPU/RSS/GC/latency, load bursts, leaks, container OOM, graceful shutdown.
4. **Operational/rollback:** deploy routing, readiness/liveness, graceful drain, schema coexistence, khôi phục images/configs và loại bỏ canary.

**Đừng để nhóm vận hành tự phát hiện thay đổi mã nguồn Java 24+ vào phút rollback**: compile target và khả năng chạy trên JDK cũ phải được xác nhận từ lúc thiết kế pipeline.

## 4. Những thay đổi Java 24–27 cần đưa vào risk register

Không phải mọi feature đều cần bật; nhưng **các thay đổi mặc định hoặc cảnh báo** có thể tác động dù ứng dụng không chủ ý sử dụng Java 24 APIs.

| Mốc | Thay đổi cần hiểu | Kiểm thử liên quan |
| --- | --- | --- |
| **JDK 24 — JEP 486** | **Security Manager disabled vĩnh viễn**; bật qua `-Djava.security.manager=allow/default` gây lỗi startup | Xóa cờ/policy cũ; kiểm tra sandbox/plugin isolation đã thay bằng OS/process security |
| **JDK 24 — JEP 472** | JNI/FFM **native access warning**, chuẩn bị siết quyền | Quét `jnativescan`; test `--illegal-native-access=deny` và grant hẹp theo module |
| **JDK 24 — JEP 498** | `sun.misc.Unsafe` memory-access methods phát warning; API unsupported | Nâng dependencies, thay bằng VarHandle/FFM khi phù hợp |
| **JDK 24 — JEP 491** | Virtual threads không còn bị pin do chặn ở `synchronized` theo cơ chế cũ | Đo scheduler, JFR `VirtualThreadPinned` (native/VM frames vẫn có thể pin), không đổi locks bừa |
| **JDK 24 — JEP 490** | ZGC **non-generational mode bị loại** | Xóa flags cũ và kiểm tra GC logs |
| **JDK 24 — JEP 450** | Compact object headers **experimental** khi chọn riêng | Không sao chép flag JDK 24 sang mọi release |
| **JDK 25 — JEP 519** | Compact object headers trở thành product feature nhưng chưa là default | A/B heap/RSS theo đúng JDK 25 |
| **JDK 27 — JEP 534** | **Compact object headers mặc định bật** trên HotSpot 64-bit hỗ trợ | Đo footprint, agents/JNI/Unsafe/JOL, giới hạn class count và compatibility |
| **JDK 24 — JEP 483** | AOT Class Loading & Linking giúp startup với archive được xây theo app/runtime | Tạo lại AOT/CDS artifacts theo image/JAR/flags, không dùng cache cũ tùy tiện |
| **JDK 24 — JEP 485, 484** | **Stream Gatherers / Class-File API là chuẩn** | Chỉ dùng mã mới sau khi chính thức nâng minimum runtime |
| **JDK 24 — JEP 478** | KDF API **preview trong JDK 24** | Không chuyển thẳng preview binary JDK 24 sang release khác |
| **JDK 25 — JEP 510** | KDF API **chính thức hóa** | Dùng `javax.crypto.KDF` chuẩn từ JDK 25; test providers |
| **JDK 24 — JEP 496/497** | ML-KEM/ML-DSA thông qua JCA | Kiểm thử provider, trust, handshake/cert/interop nếu sử dụng |
| **JDK 26 — JEP 500** | Cảnh báo deep reflection sửa trường `final`, mặc định `warn` cả JDK 27 | Cập nhật serialization/ORM/agents; test `--illegal-final-field-mutation=deny` |
| **JDK 27 — JEP 536** | JFR hỗ trợ data redaction thêm trước khi dữ liệu thoát JVM | Xác nhận recording settings và policies, **không bỏ các kiểm soát access/retention** |

**Quan trọng:** Đây là ma trận **risk discovery**, không phải đề xuất bật mọi feature cùng lúc. Ví dụ trên JDK 27, compact object headers mặc định và JIT/GC enhancements có thể làm memory footprint khác dù app JAR không đổi; muốn giải thích số liệu, ghi rõ **runtime flags thực tế**, chứ không chỉ so tên JDK.

Các tính năng **preview/incubator** trong JDK 24 có thể khác trạng thái/chữ ký API ở release tiếp theo. Không dùng `--enable-preview` của JDK 24 để chạy một binary preview JDK 24 trên JDK 25/27. Khi cần tính năng chưa chuẩn, tạo **một migration track riêng theo version**, không gộp vào runtime-only canary.

Nguồn: [Oracle — Significant Changes JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [Oracle — Significant Changes JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html), [Oracle — Significant Changes JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html), [Oracle — Final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html).

## 5. Baseline và metric gates trước canary

**Mọi ngưỡng dưới đây là ví dụ để thiết kế gate, không phải chuẩn SLA bắt buộc**. Thay bằng SLO, tài nguyên, mức tải và thống kê thật của dịch vụ.

### 5.1. Ghi baseline có ngữ cảnh

Nên có ít nhất **một cửa sổ ổn định sau warm-up**, một cửa sổ **tải cao**, và một phép thử **cold start/scale-up**. Với dịch vụ có chu kỳ ngày/đêm, cần baseline ở nhiều mức tải để tránh so “canary 9 giờ sáng” với “production 3 giờ sáng”.

| Nhóm | Metric cần thu | Cách đọc đúng |
| --- | --- | --- |
| **Availability** | Successful requests / total eligible requests; 5xx và timeouts | Phân biệt server errors với client cancellations, giữ mẫu phân loại giống nhau |
| **Latency** | Request p50/p95/p99 và max; p99 theo route quan trọng | Dùng histogram/traces, không lấy **trung bình p99 từng pod** làm p99 toàn service |
| **Throughput** | **Successful completed rps**, offered/requested rps và concurrency | Nếu actual throughput giảm dù load generator gửi đều → có nút thắt |
| **GC** | STW pause p95/p99/max, total STW, GC cycles, allocation rate, Full/Degenerated | Không cộng concurrent GC duration như STW |
| **Memory** | Live heap sau GC, heap committed, process RSS, cgroup memory.current/peak, OOM | Heap used thấp không đồng nghĩa RSS/cgroup thấp |
| **CPU** | Process CPU, node CPU, GC CPU nếu có, cgroup throttling | CPU % phụ thuộc quota/vCPU; ghi denominator |
| **Thread & lock** | Thread count, virtual-thread scheduler backlog, monitor contention, DB connection waits | Nhiều virtual threads `WAITING` chưa phải lỗi |
| **Runtime** | Cold-start-to-ready, restart rate, readiness failures, JIT warm-up | Tách startup SLO khỏi steady state |
| **Dependencies** | DB latency/pool saturation, network errors, external API failures, queue lag | Tách lỗi phụ thuộc khỏi lỗi JVM |
| **Security/correctness** | Failed authz, TLS handshakes, cert chain errors, signature/provider errors, data mismatches | **Không chấp nhận** regression bảo mật dù perf tốt |
| **Cost** | RAM/CPU request per pod, number of replicas needed, storage/log volume | Tối ưu tỷ lệ throughput/SLO/cost, không chỉ tổng RAM |

**Công thức căn bản** (đo cùng cửa sổ):

```text
availability = successful_eligible_requests / eligible_requests
error_rate   = failed_eligible_requests     / eligible_requests
actual_rps   = successful_completions       / wall_window_seconds
STW_fraction = total_nonoverlapping_STW_ms  / window_elapsed_ms
```

`STW_fraction` không phải tổng **GC overhead** vì G1/ZGC/Shenandoah có các hoạt động đồng thời hoặc phần việc không dừng JVM. Khi đo p99 request, phải dùng **đúng histogram buckets hoặc raw spans**; không lấy trung bình toán học của các p99 được tính trên nhiều pod.

### 5.2. Ví dụ gate cho một endpoint quan trọng

| Gate canary | Điều kiện mẫu (có thể thay) | Nếu vi phạm |
| --- | --- | --- |
| **HTTP 5xx/timeout** | Không vượt baseline + **0,2 điểm %** và không vượt hard SLO | **Rollback/pause ngay** nếu đủ dữ liệu hoặc lỗi rõ ràng |
| **HTTP p99** | Không vượt **1,20 × baseline p99**, đồng thời không vượt hard SLO `300ms` | Pause, đối chiếu lượng tải và dependency |
| **Completed rps** | Ở cùng offered load, không giảm quá **5%** | Điều tra CPU/GC/pool, cân nhắc rollback |
| **Memory headroom** | `memory.current` ổn định dưới **80% cgroup limit** ở tải test | Pause; nếu tiến gần OOM, rollback |
| **GC max pause** | Không xuất hiện Full GC gây spike vượt SLO | Kiểm tra heap/GC; rollback theo tác động thực |
| **Restarts/OOM** | **Không có** OOMKilled hoặc restart bất thường vì JVM | **Rollback ngay**, giữ evidence khi an toàn |
| **Data/security** | **Không có** lỗi ghi sai dữ liệu, authz bypass, TLS downgrade | **Dừng tăng traffic / rollback ngay** |
| **Native/Unsafe warnings** | Không có warning mới chưa có owner/mitigation | Block promotion, cập nhật dependency/config |
| **Statistical confidence** | Đủ request count và duration đại diện cho p99 của từng route | Không tự động promote nếu canary quá ít mẫu |

Tất cả số **0,2pp, 1,20×, 5%, 80%, 300ms** là **ví dụ thiết kế**, không phải kết quả đo của bài. Một canary 1% có 30 request trong 5 phút **không đủ** để khẳng định HTTP p99 tốt; kéo dài quan sát, tăng test traffic có kiểm soát hoặc dùng synthetic load và confidence intervals phù hợp.

**Thiết kế tốt phải có hai tầng:** **hard SLO** (không được phá) và **so với control group** (để tránh bị ảnh hưởng bởi downstream/global incident). Đặt thời lượng gate, kích cỡ mẫu, số lần vi phạm liên tiếp, và các **hard-stop không cần chờ thống kê** như data corruption, security bypass hoặc JVM startup failure.

### 5.3. “Canary tốt” phải so đúng cùng loại workload

- So **cùng endpoint/route, query distribution, payload size, authentication path**; không so một pod canary nhận health checks với một pod stable nhận giao dịch nặng.
- Giữ CPU/Memory limits, replica concurrency và GC flags tương đương khi mục tiêu là đo **đúng ảnh hưởng runtime**.
- Traffic có sticky sessions hoặc long-lived gRPC/WebSocket connections có thể khiến **traffic weight ≠ tỷ lệ request thực tế**. Đo actual flow.
- Với async consumers, kiểm tra **queue lag, message redelivery, exactly-once/idempotency assumptions** ngoài HTTP metrics.
- Đừng tăng lưu lượng chỉ vì CPU/RSS tốt nếu **request p99, correctness hoặc dữ liệu ghi** kém.

## 6. Chuẩn bị build và khả năng quay về Java cũ

### 6.1. Runtime trước, compile sau

Oracle khuyên **chạy chương trình với JDK mới trước khi recompile**. Giai đoạn runtime-only nên giữ application JAR cũ nếu nó tương thích với JDK đích; Java code dùng official APIs thường có khả năng tương thích tốt nhưng không được coi là bảo đảm tuyệt đối.

```bash
# Kiểm tra JDK của terminal/build agent:
java -version
javac -version

# Kiểm tra artifact đã đóng gói:
jar --describe-module --file app.jar

# Phân tích sử dụng JDK internals, trên JDK đích:
jdeps --jdk-internals --multi-release 25 --class-path "lib/*" app.jar

# Quét Java SE APIs đang deprecated-for-removal:
jdeprscan --release 25 --for-removal --class-path "lib/*" app.jar

# Kiểm kê JNI/FFM ở code đã biên dịch:
jnativescan --class-path "app.jar:lib/*" --release 25 --print-native-access
```

Các lệnh trên là **mẫu cho Linux/macOS và JDK 25**, yêu cầu JAR/dependencies đúng đường dẫn. **Windows dùng `;` làm separator classpath** và kiểm tra cú pháp của từng công cụ với `--help`. `jar --describe-module` mô tả module, không thể xác minh toàn bộ tương thích. `jdeps` là static dependency analyzer, có thể bỏ các class chỉ được nạp bằng reflection; `jdeprscan` tìm Java SE deprecated APIs; `jnativescan` nhận diện restricted native operations/declarations, không chứng minh **mọi code path đã chạy**.

Thêm runtime smoke/integration tests vì **cảnh báo JNI/Unsafe hoặc lỗi reflection có thể chỉ xuất hiện khi chức năng hiếm được kích hoạt**.

### 6.2. Compilation target không phải runtime JDK

Nếu build bằng JDK 25 nhưng vẫn cần **rollback về JVM 21**, đặt target API/classfile xuống 21 trong giai đoạn đầu:

```bash
# Ví dụ ứng dụng Java thuần có source tương thích Java 21:
javac --release 21 -d out src/com/example/Main.java
```

`--release 21` buộc compiler dùng API công khai và classfile level của **Java 21**; **không** làm runtime Java 21 có những API chỉ xuất hiện ở Java 24/25. Các dependency transitives có thể chứa bytecode hoặc gọi API mới hơn, nên vẫn cần test **trên JVM 21 thật**, không chỉ test bằng JDK 25.

Ví dụ Maven cho giai đoạn **runtime-only**:

```xml
<properties>
    <!-- Mã đầu ra tiếp tục chạy được trên Java 21 nếu dependencies tương thích. -->
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Ví dụ Gradle Kotlin DSL:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
```

Sau khi **runtime mới đã ổn định** và tổ chức chấp nhận bỏ fallback JDK 21, nâng `--release` lên 25 rồi mới dùng các API chỉ có từ 24/25. Nếu giữ source chỉ dùng APIs từ Java 24, có thể chọn `--release 24` nhưng JDK 24 non-LTS **không nên là runtime rollback lâu dài**.

### 6.3. Kiểm tra `UnsupportedClassVersionError` trước khi rollback

Một JAR chứa classfiles biên dịch cho Java 25 có thể **không nạp** trên Java 21 hoặc 24, gây `UnsupportedClassVersionError`. Đây là khác biệt **khả năng thực thi bytecode**, không sửa được bằng cách thêm `-Djava.*` hoặc `--add-opens`.

Các lựa chọn khi muốn rollback về JDK cũ:

- Giữ **artifact cũ đã biết chạy được** trên JDK cũ, cùng SBOM/digest và launch config; khi rollback dùng **bản cũ ấy**, không dùng JAR mới.
- Hoặc duy trì **dual-build** có test bảo đảm code/dependencies tương thích mục tiêu cũ (chỉ khi thực sự cần và có chính sách hỗ trợ).
- Nếu dữ liệu đã thay đổi theo format mới, cả việc chạy JAR cũ cũng **chưa đủ**; cần kế hoạch dữ liệu backward-compatible.

**Preview Java 24** (`--enable-preview` và classfile preview) không phải giải pháp duy trì một binary chạy xuyên các JDK. Preview binary chỉ được dùng theo quy định của release tương ứng; phải cập nhật source và biên dịch lại khi nâng phiên bản.

## 7. Kiểm thử trước production theo từng lớp

### 7.1. Lớp 1 — Launch và compatibility gate

Tạo **cùng application artifact** chạy lần lượt trên baseline JDK và target JDK trong môi trường test:

```bash
java -version
java -Xlog:help

java -Xms512m -Xmx512m \
  -Xlog:gc*=info,safepoint=info:file=vm-migration.log:time,uptime,pid,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

**Các checks bắt buộc:** startup thành công, readiness đúng; không `Unrecognized VM option`, `UnsupportedClassVersionError`, `NoSuchMethodError`, `InaccessibleObjectException`, `IllegalCallerException`, `UnsatisfiedLinkError` hoặc TLS initialization error. Khi gặp lỗi, truy ra **JDK/agent/lib/module/flag cụ thể**, không thêm `--add-opens=ALL-UNNAMED` trên diện rộng để che vấn đề.

### 7.2. Lớp 2 — Functional & integration gate

- **Auth/TLS/crypto:** xác minh truststore/keystore, CA chain, cipher suites, JWT/signature, mTLS, certificate revocation theo chính sách.
- **Database:** transactions, time zones, JDBC driver, connection pool, batch/streaming, rollback transaction và schema compatibility.
- **Serialization:** JSON/CBOR/Protobuf/Java serialization nếu có, thứ tự field, Unicode UTF-8, locale/CLDR, data formats và message consumers.
- **Native/libs:** JNI/FFM/JNA/JavaCPP, OS loader deps, `jnativescan`; chạy cả first-call lazy-loading paths trên từng OS/arch.
- **Concurrency:** virtual threads, locks, deadlocks, memory visibility, thread-local contexts, interrupts/timeouts, graceful cancellation và scheduler pressure.
- **Observability:** Java agents, tracing, metrics exporters, structured logging/JFR, GC parsers, actuator endpoints và error handlers.
- **Failure paths:** DB unavailable, broker backlog, TLS handshake fail, packet loss, OOM pressure, process signal và restart.

Không chỉ chạy unit tests. Nếu ứng dụng phụ thuộc network, certs, DB hoặc native libraries, **integration/E2E trên runtime image cuối** là gate bắt buộc.

### 7.3. Lớp 3 — Future-compatibility gate

Trong **JDK 24–27**, native access chưa được cấp quyền mặc định phát **cảnh báo** nhưng có thể kiểm thử chế độ nghiêm ngặt:

```text
java --illegal-native-access=deny \
     --enable-native-access=com.example.nativebridge \
     -jar app.jar
```

**Lưu ý:** ví dụ dùng `-jar` nên code ứng dụng có thể ở **unnamed module**; `com.example.nativebridge` chỉ có tác dụng nếu module thực đó đã được resolve. Đối với classpath JNI bridge chưa modular hóa, có thể cần `ALL-UNNAMED` trong giai đoạn tạm với review security, hoặc chuyển bridge lên module path. Không sao chép ví dụ này mà không kiểm tra module thực.

Từ **JDK 26**, nếu dùng deep reflection sửa `final` fields:

```text
java --illegal-final-field-mutation=deny -jar app.jar
```

`deny` giúp phát hiện tương thích tương lai; có thể làm ứng dụng **không chạy**, nên dùng trong CI/staging trước. `--illegal-native-access=deny` không thay cho `--illegal-final-field-mutation=deny`; chúng kiểm soát **hai nhóm hành vi độc lập**. Không bật `allow` để xóa cảnh báo rồi coi như đã sẵn sàng nâng cấp.

Nguồn: [Oracle JDK 27 — Native Access Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html), [Oracle JDK 27 — Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html).

## 8. Chọn chiến lược rollout: canary, blue-green hay rolling?

| Chiến lược | Cách hoạt động | Điểm mạnh | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **Canary / weighted routing** | Dẫn 1%, 5%, 25%... traffic đến target JVM, còn baseline phục vụ phần lớn | So **cùng thời điểm** và dừng tăng traffic sớm | Không đại diện nếu user/sticky sessions/request mix khác |
| **Blue-green** | Giữ hai tập pod/VM đầy đủ, chuyển traffic từ blue cũ sang green mới | Chuyển/rollback nhanh ở tầng traffic | Chi phí tài nguyên kép, state/database phải tương thích |
| **Rolling update** | Thay pod/instance từng phần với surge/unavailable budgets | Dễ tích hợp orchestration và ít tốn năng lực dự phòng | Mixed-version lâu; rollback có thể chậm nếu image cũ bị thu hồi |
| **Shadow traffic** | Gửi bản sao request để target xử lý quan sát (không trả cho user) | Kiểm tra đọc/tính toán trước khi phát traffic thật | Tuyệt đối tránh **ghi side effects/double payments** nếu không có cô lập |
| **Feature-flag rollout** | Tách việc enable API/logic mới khỏi runtime deployment | Có thể giảm rủi ro riêng từng tính năng | **Không** đảo lỗi JVM startup, JNI, GC hoặc bytecode mới |
| **Dark launch / synthetic** | Chạy target JVM với load giả lập/chỉ đọc | Thu evidence sớm, ít ảnh hưởng user | Không thay hoàn toàn traffic distribution thực |

**Khuyến nghị cho nâng JVM:** canary hoặc blue-green với **baseline JVM còn hoạt động**, **routing có thể đảo ngay**, và khả năng **so sánh metrics theo revision**. Với batch workers/queue consumers không có HTTP routing, có thể triển khai theo **partition, consumer group hoặc shard** với owner rõ và khả năng requeue/idempotency.

### 8.1. Các giai đoạn triển khai mẫu

| Gate | Traffic đến runtime mới | Mục tiêu | Điều kiện sang bước kế |
| --- | ---: | --- | --- |
| **G0 — preflight** | **0%** | Có image/digest, rollback rehearsal, dashboards, schema compatibility | All critical tests PASS, on-call available |
| **G1 — synthetic/internal** | Chỉ test traffic | Cold startup, TLS/cert, DB, native first use, probes | Không correctness/security error |
| **G2 — initial canary** | **1%** (ví dụ) | Kiểm tra sớm lỗi hiếm/startup/GC/warmup | Đủ requests và latency/error metrics |
| **G3 — expanded canary** | **5% → 25%** | CPU/RSS/GC dưới tải tăng, queue & DB effects | SLO/relative gates PASS ở từng mức |
| **G4 — controlled majority** | **50%** | Test capacity, blast radius và mixed-version coexistence | No resource regression, đủ thời gian quan sát |
| **G5 — full traffic** | **100%** | Rút stable khỏi traffic nhưng giữ sẵn rollback artifact | Theo dõi sau cutover, hard SLO OK |
| **G6 — closeout** | 100% + stability window | Review và kết thúc migration | Có báo cáo, dọn tài nguyên theo thời hạn |

**Các tỷ lệ 1/5/25/50/100% chỉ là minh họa**. Với service nhỏ, 1% quá ít để ước lượng p99; cần kéo dài gate hoặc tăng thử tải. Với dịch vụ có latency SLO nghiêm ngặt, mỗi bước có thể yêu cầu **hàng giờ hoặc nhiều chu kỳ tải**; không nâng tự động theo timer nếu không đủ bằng chứng.

**Không đồng nhất traffic percentage với replica percentage.** Load balancer/session affinity, request duration, gRPC persistent connections và consumer partition assignment có thể khiến lượng công việc thực lệch rất nhiều. Dashboard phải hiển thị **requests/sec thực theo deployment revision**.

## 9. Quan sát JVM và ứng dụng trong từng bước canary

Một canary chỉ an toàn khi dashboard **phân biệt old revision với new revision** và theo dõi cùng cửa sổ thời gian. Không đợi user phàn nàn mới bật metrics.

### 9.1. Ghi JVM identity để tránh nhầm image và build

Log ở lúc startup **thông tin không nhạy cảm**, gồm runtime version/vendor, service build ID, JVM flags quan trọng, GC và container revision. Có thể thêm endpoint nội bộ hoặc startup log:

```java
import java.lang.management.ManagementFactory;
import java.time.Instant;

public final class RuntimeIdentity {
    public static void main(String[] args) {
        System.out.println("startup=" + Instant.now());
        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.vendor=" + System.getProperty("java.vendor"));
        System.out.println("java.vm.name=" + System.getProperty("java.vm.name"));
        System.out.println("runtime.version=" + Runtime.version());
        System.out.println("availableProcessors="
                + Runtime.getRuntime().availableProcessors());
        System.out.println("uptimeMs="
                + ManagementFactory.getRuntimeMXBean().getUptime());
        // Commit, image digest, environment nên được inject từ pipeline
        // bằng metadata được kiểm soát, không lấy từ dữ liệu người dùng.
    }
}
```

**Không log toàn bộ `VM.system_properties` ra public logs:** chúng có thể chứa cấu hình DB, credential hoặc đường dẫn nhạy cảm. Tương tự, JFR và dump files cần được bảo vệ. Thông tin `availableProcessors` có thể phản ánh cgroup quota; nếu muốn so công bằng, ghi cả CPU request/limit bên ngoài JVM.

### 9.2. JVM Unified Logging cho GC và safepoints

Dùng cùng format và retention cho **baseline** và **canary**:

```bash
java \
  -Xms512m -Xmx512m \
  -Xlog:gc*=info,safepoint=info:file=/var/log/app/jvm.log:time,uptime,pid,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Ví dụ là shell POSIX; Windows PowerShell cần dùng một dòng hoặc syntax nối dòng của PowerShell. Xác nhận `java -Xlog:help` trên build đích để biết tags/levels. Đừng mang các flags `-XX:+PrintGCDetails`/`-Xloggc` từ Java 8 như cấu hình mới; Unified Logging là cách được hỗ trợ.

**Đọc và so sánh:**

- **GC pause**: số lượng STW pauses, p95/p99/max, total STW trong cùng duration; không cộng phases con hai lần.
- **Concurrent work**: duration và CPU cost riêng, không quy toàn bộ vào stop-the-world.
- **Heap/live set**: after-GC occupancy, committed heap, allocation rate, Full GC hoặc Degenerated GC.
- **Safepoints**: thời gian đến safepoint và thời gian thực hiện; không coi mọi safepoint là GC.
- **GC algorithm**: xác nhận bằng startup log/`VM.flags`, tránh so G1 baseline với Shenandoah new khi mục tiêu chỉ là JVM version.

**JDK 27 compact object headers mặc định** có thể thay đổi heap occupancy; **đừng giải thích RSS giảm/tăng chỉ từ GC log**. Đo RSS/cgroup và CPU/throughput song song, kể cả ảnh hưởng native memory và metaspace.

### 9.3. JFR để so CPU, locks, allocation và virtual threads

Bật recording có giới hạn:

```bash
java \
  -XX:StartFlightRecording=filename=/var/log/app/runtime.jfr,settings=default,dumponexit=true,maxsize=256M \
  -jar app.jar
```

Khi đang chạy và có quyền attach:

```text
jcmd <PID> VM.version
jcmd <PID> VM.command_line
jcmd <PID> VM.flags -all
jcmd <PID> GC.heap_info
jcmd <PID> Thread.dump_to_file -format=json /var/tmp/canary-threads.json
jcmd <PID> JFR.check
jcmd <PID> JFR.start name=migration-incident settings=profile duration=2m filename=/var/tmp/incident.jfr
jcmd <PID> JFR.dump name=migration-incident filename=/var/tmp/incident-snapshot.jfr
```

`JFR.dump` chỉ hoạt động nếu recording đã tồn tại/chưa bị xóa; nếu dùng `duration=2m`, recording có thể tự kết thúc trước khi gọi `dump`. Nên kiểm tra `JFR.check` và file `incident.jfr`. **Đường dẫn file do process JVM đích ghi**, có thể nằm trong container khác host.

Đọc nhanh:

```text
jfr summary incident.jfr
jfr print --events jdk.GCPhasePause,jdk.GarbageCollection incident.jfr
jfr print --events jdk.ExecutionSample,jdk.ThreadCPULoad incident.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.ThreadPark incident.jfr
jfr print --events jdk.SocketRead,jdk.FileRead incident.jfr
jfr print --events jdk.VirtualThreadPinned incident.jfr
```

Nếu một event không có, kiểm tra `.jfc` settings/thresholds và `jfr metadata`; **không khẳng định lỗi không xảy ra** chỉ vì recording không chứa event đó. JDK 27 còn có tăng cường redaction của JFR (JEP 536), nhưng **vẫn cần ACL, retention và kiểm soát file artifacts**.

### 9.4. Đối chiếu theo một timeline

```text
2026-11-29T09:00:00+07:00  rollout G2 1% bắt đầu
2026-11-29T09:02:10+07:00  canary actual_rps: 80; stable actual_rps: 7,900
2026-11-29T09:03:20+07:00  canary p99=480ms, stable p99=180ms
2026-11-29T09:03:21+07:00  GC pause max 6ms, CPU throttling tăng
2026-11-29T09:03:22+07:00  JFR: ThreadPark + DB pool wait tăng
2026-11-29T09:03:25+07:00  Gate FAIL → dừng nâng traffic, điều tra
```

**Dữ liệu hoàn toàn giả định.** `GC pause 6 ms` không đủ giải thích mọi request mất 480 ms; **CPU throttling và DB pool wait** có thể là nguyên nhân mạnh hơn. Trong postmortem, nêu rõ *observed*, *hypothesis* và *verified* thay vì viết nguyên nhân chỉ dựa vào sự kiện xuất hiện gần nhau.

Nguồn: [Oracle JDK 27 — jcmd](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [Oracle JDK 27 — jfr](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html), [Oracle JDK 27 — Java launcher and Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 10. Gate quyết định: tiếp tục, giữ nguyên hay rollback?

Mọi bước rollout cần một **người/cơ chế có quyền stop và rollback**, thay vì chỉ thông báo dashboard đỏ. Nên định nghĩa ba trạng thái:

- **PASS / Promote:** tất cả hard gates đạt, đủ mẫu, tính đúng, latency, throughput, CPU và memory đạt.
- **HOLD / Investigate:** canary ít requests, một metric bất thường nhưng chưa đủ bằng chứng, hoặc toàn hệ thống/downstream cùng gặp incident. **Không tăng traffic** trong HOLD.
- **FAIL / Rollback:** hard SLO bị phá rõ rệt, restart/OOM, lỗi dữ liệu/bảo mật, lỗi startup/readiness, hoặc regression đủ mẫu/độ tin cậy.

### 10.1. Quy tắc minh họa — không phải định dạng native của Kubernetes

Một nhóm có thể ghi quy tắc ra YAML trong tài liệu release (đây **chỉ là hợp đồng vận hành minh họa**, **không phải CRD để đưa thẳng vào cluster**):

```yaml
migration:
  target: "jdk25-lts-runtime-v1"
  control: "jdk21-stable-runtime-v1"
  service: "orders-api"
  owner: "platform-and-service-oncall"
  baseline_window: "30m, same day/time/load class"
  rollout:
    stages_percent: [0, 1, 5, 25, 50, 100]
    require_actual_request_coverage: true
    require_minimum_observations_for_p99: true
  gates:
    http_5xx_added_percentage_points_max: 0.2
    p99_relative_to_control_max: 1.20
    p99_absolute_ms_max: 300
    throughput_drop_fraction_max: 0.05
    cgroup_memory_limit_fraction_max: 0.80
    oom_killed_max: 0
    data_inconsistency_max: 0
    authz_bypass_max: 0
    startup_failures_max: 0
  insufficient_data: "hold"
  critical_gate_failure: "rollback"
  rollback:
    traffic_target: "jdk21-stable-runtime-v1"
    artifact_digest: "approved-and-verified-image-digest"
    data_contract: "S1-compatible"
```

Con số và tên phiên bản trong YAML là **ví dụ**, không phải một kết quả benchmark. `p99_relative_to_control_max=1.20` phải được hiểu là p99 của **cùng loại request/route** và cửa sổ tương đương; hard SLO vẫn quan trọng hơn tỷ lệ tương đối.

**Thống kê p99 cần đủ mẫu.** Với vài chục requests, một outlier làm p99 biến động mạnh. Cần xác định `minimum_observations` dựa trên khối lượng dịch vụ và yêu cầu độ tin cậy. Đặc biệt đừng tính trung bình các p99 per-instance; sử dụng **histogram sum theo cùng buckets** hoặc raw events theo phương pháp có căn cứ.

### 10.2. Ba cấp lỗi và phản ứng

| Cấp | Ví dụ | Phản ứng |
| --- | --- | --- |
| **STOP ngay** | Data corruption, auth bypass, sai kết quả giao dịch, OOMKilled, restart liên tục, error rate tăng lớn | Cắt traffic mới tới canary, rollback theo kế hoạch, bảo toàn dữ liệu/logs |
| **HOLD và điều tra** | p99 tăng nhẹ nhưng thấp hơn hard SLO, canary traffic ít, CPU tăng có thể do warm-up | Giữ nguyên weight, quan sát thêm, JFR/GC/OS diagnostics |
| **PASS có điều kiện** | Metrics đạt, request mix đại diện, đủ mẫu, không warnings mới chưa xử lý | Tăng traffic một mức và **đánh giá lại** |

**Không cần chờ đủ 10.000 requests khi thấy dữ liệu bị ghi sai hoặc security bypass**. Ngược lại, không rollback một bản JVM tốt chỉ vì **toàn bộ dịch vụ** cùng chịu một outage của database chung; cần phân biệt lỗi của canary với sự kiện độc lập bằng control group, nhưng vẫn thực hiện hard-stop nếu nguy cơ mất an toàn.

## 11. Chuẩn bị rollback trước cả khi canary nhận traffic

**Rollback khả thi là một năng lực đã được kiểm thử**, không phải câu “có thể deploy lại image cũ” trong tài liệu.

### 11.1. Bốn tầng rollback phải định nghĩa riêng

| Tầng | Có thể đảo bằng gì? | Phải chứng minh trước rollout |
| --- | --- | --- |
| **L1 — traffic routing** | Cân bằng tải/service mesh/ingress chuyển requests sang stable revision | Weight có thể đổi nhanh, sticky sessions/long-lived connections được drain |
| **L2 — runtime & artifact** | Redeploy exact **image digest/JAR+JDK+flags** cũ, không kéo `latest` | Image tồn tại, registry truy cập được, startup/readiness thành công |
| **L3 — feature/config** | Tắt feature flag, đổi VM flags, TLS/provider settings, vô hiệu optional path | Flag có tác dụng khi nào? Có cần **restart JVM** không? |
| **L4 — state & protocol** | Expand/contract, readers hỗ trợ hai schema, backfill/compensation | **Không thể** suy DB migration có down migration an toàn |

**Đừng dùng “rollback = chạy lại deployment trước”** nếu schema/payload hoặc crypto format đã thay. Một hệ thống có thể trở lại JDK 21 mà **không thể đọc record do Java 25 service đã ghi** bằng serialized form mới.

### 11.2. Điều kiện trước khi được mở G2 (canary thực)

- **Stable deployment đang hoạt động** hoặc có khả năng rehydrate với image/digest đúng, không bị garbage-collect khỏi registry.
- Đã giữ **application JAR, toolchain/JDK image, configs, env references, cert/truststore, Java agents và launch flags** của bản cũ.
- Đã thử **rollback rehearsal** trong staging với DB/broker schema hiện tại, kể cả cold start.
- Phương án traffic switch có đường đi độc lập với bản canary (đừng để controller hỏng cùng JVM mới).
- Khi dùng databases, có **snapshot/backup chính sách rõ**, nhưng backup không tự thay thế compatibility plan hoặc khôi phục được mọi dữ liệu giao dịch mà không mất.
- **RTO dự kiến và RPO mục tiêu** là yêu cầu của hệ thống, đã được đo diễn tập, **không tự bịa là 0**.
- Có **owner/on-call**, lệnh/cơ chế thực thi và tiêu chí go/no-go được công bố.
- Có đường liên lạc và audit trail cho việc giảm traffic, rollback và đóng incident.

### 11.3. Thứ tự rollback có kiểm soát

```mermaid
flowchart TD
    A["Gate FAIL hoặc rủi ro dữ liệu/bảo mật"] --> B["Freeze rollout, tắt auto-promotion"]
    B --> C["Đưa new traffic về stable revision"]
    C --> D["Drain in-flight, xử lý queues/idempotency"]
    D --> E["Xác minh stable có đủ capacity"]
    E --> F{"Stable đọc/ghi được current schema & messages?"}
    F -- "Có" --> G["Giữ stable, rollback image/config canary"]
    F -- "Không" --> H["Không hạ mù quáng: kích hoạt forward-fix / compatibility plan"]
    G --> I["Kiểm tra SLO, correctness, error queues"]
    H --> I
    I --> J["Lưu chứng cứ và lập postmortem"]
```

**Nguyên tắc:** Lỗi liên quan dữ liệu/bảo mật có thể yêu cầu **ngưng write traffic** hoặc disable một nghiệp vụ, không phải chỉ đảo traffic. Có thể cần data reconciliation, revert một bước schema bằng forward migration hoặc restore từ backup trong một plan có phê duyệt. Không tự động chạy “down migration” nếu nó xóa dữ liệu mới.

### 11.4. Graceful drain quan trọng ngang với traffic switch

Các request đang chạy trên canary có thể vẫn **đang ghi DB hoặc gửi events** khi load balancer ngừng giao request mới. Khi rollback:

1. Tắt nhận **requests mới** trên canary bằng readiness/routing.
2. Cho phép **in-flight requests** kết thúc trong timeout phù hợp, hoặc xử lý retry/idempotency có kiểm soát.
3. Đối với async consumers, ngừng phân công partition, commit offset/ack đúng protocol, tránh “đọc một lần nhưng xử lý hai lần”.
4. Đảm bảo **stable revision** có đủ replicas/capacity; nếu scale xuống trước đó, phải scale lên rồi switch.
5. Theo dõi giao dịch/queues sau cutover, không chỉ dashboard HTTP.

**Không cho rollback xóa hoặc thất lạc một transaction đã xác nhận thành công**. Nếu có side effects ngoài DB (payment, email, file write, external API), phải có cơ chế reconcile/compensate tương ứng.

## 12. Database, messages và persistent state: nút thắt rollback lớn nhất

### 12.1. Expand–migrate–contract thay vì schema destructive cùng JVM upgrade

Ví dụ ứng dụng cũ dùng cột `full_name`, ứng dụng mới dùng `given_name` và `family_name`.

**Không nên** cùng lúc nâng JDK và xóa `full_name`; khi rollback ứng dụng cũ có thể fail SQL.

**Cách an toàn hơn:**

1. **Expand:** thêm cột mới theo schema migration **không phá vỡ** app cũ; giữ field cũ.
2. **Dual compatibility:** nâng application để có thể đọc format cũ và mới; nếu cần dual write, thiết kế idempotent và giải quyết ordering/conflict.
3. **Backfill:** xử lý dữ liệu lịch sử có checkpoints, theo dõi lag và đối chiếu.
4. **Runtime canary:** thử JVM mới khi cả old/new app vẫn đọc/ghi được schema tương thích.
5. **Promote:** chuyển traffic theo gates và xác minh dữ liệu.
6. **Contract:** chỉ xóa cột/schema cũ **sau khi cửa sổ rollback cũ đã đóng** và đã có phê duyệt về dữ liệu.

```text
S1: full_name
  |
  +-- expand: full_name + given_name + family_name
  |                (old and new versions coexist)
  |
  +-- backfill + consistency checks
  |
  +-- target JVM canary, old JVM still compatible
  |
  +-- contract S2 only after rollback window closes
```

Không phải mọi DB migration đều có thể rollback an toàn. `DROP COLUMN`, đổi encoding, dữ liệu được mã hóa bằng khóa/format mới, event schema incompatible hoặc chuyển semantics có thể làm **old binary mất khả năng đọc**. Dự án cần **recovery/forward-fix** rõ cho tình huống này.

### 12.2. Async messages và rolling deployments

Khi bản cũ và bản mới cùng chạy:

- **Producer mới** không được phát messages mà **consumer cũ** không nhận được, trừ khi đã có versioned topic/queue và plan chuyển consumer.
- **Consumer mới** nên xử lý được messages cũ còn trong backlog, bao gồm re-delivery, retries và dead-letter queues.
- Giữ **wire-format versioning**, unknown fields handling, event identifiers và idempotency keys rõ ràng.
- Với Kafka partition assignment hoặc một queue worker pool, **canary % theo replicas** không tương ứng tỷ lệ messages. Phải đo partition ownership/lag và actual processed records.
- Khi rollback, không reset offset về trước chỉ để “chạy lại từ đầu” nếu side effects không idempotent.

### 12.3. Key formats và cryptography

Nếu nâng JDK đồng thời đổi TLS provider, truststore, key derivation, ML-KEM/ML-DSA hoặc encryption formats, rollback có thể gặp **interop mismatch**. Cần chuẩn bị:

- Version của key schedule, cipher, signature algorithm, Key ID và certificate chain.
- Tương thích **decrypt/verify data cũ** và **xử lý data mới** khi stable revision phải phục vụ sau rollback.
- TLS server/client support của cả hai revisions và policy không hạ tiêu chuẩn bảo mật.
- KMS/HSM permissions/certificate validity độc lập với binary rollback.

Một thao tác rollback **không được tự động hạ TLS protection hoặc bỏ xác minh chứng thư** chỉ để khôi phục availability.

## 13. Diễn tập rollback trước ngày phát hành

Một buổi **rollback drill** nên dùng cùng loại hạ tầng với production:

| Case | Kịch bản tạo lỗi trong staging | Kỳ vọng |
| --- | --- | --- |
| **JVM không start** | Một removed VM flag ở target image | Startup gate chặn deploy; stable giữ traffic |
| **Classfile không tương thích** | Đưa artifact mới lên JVM cũ trong drill | Phát hiện `UnsupportedClassVersionError` **trước** khi cần rollback thật |
| **JNI/FFM denied** | Test `--illegal-native-access=deny` mà thiếu grant | CI/integration FAIL, xác định caller module |
| **TLS/provider không tương thích** | Client bị hạn chế cipher/CA tương ứng | Readiness/integration FAIL, stable không bị phá |
| **Memory pressure** | Đặt heap/cgroup limit quá thấp trong staging | Autoscale/restart, gate memory/OOM và rollback |
| **SLO latency** | Synthetic load/latency injection có kiểm soát | Gate HOLD/FAIL và traffic switch hoạt động |
| **DB schema mixed-version** | Hai phiên bản cùng đọc/ghi schema đã expand | Không mất dữ liệu, không lỗi SQL, rollback đọc được |
| **Message replay** | Retry/redelivery sau consumer cutover | Idempotency, offsets và DLQ được kiểm chứng |
| **Traffic drain** | Long-lived sessions hoặc request đang chạy | Không làm mất giao dịch hoặc tạo duplicate side effect |
| **Đã mất registry/image** | Thử pull exact digest của stable trong staging | Có bản lưu và kế hoạch khôi phục artifact |

**Không cố ý làm gián đoạn production** chỉ để thử rollback; tạo các kịch bản trong môi trường có kiểm soát và tận dụng chaos testing đã được phê duyệt. Ghi thời gian **phát hiện → quyết định → ngừng nhận traffic → stable phục hồi → SLO ổn định**, từ đó biết RTO thực tế.

### 13.1. Bản runbook ngắn gọn có thể dùng khi sự cố

```text
MIGRATION INCIDENT — orders-api
1. Ghi timestamp, revision mới/cũ, phạm vi ảnh hưởng.
2. Freeze rollout/auto-promotion; bật incident channel.
3. Xác minh hard-stop (data integrity, security, OOM, restart, SLO).
4. Chuyển new traffic về STABLE; drain connections/consumers.
5. Nếu stable thiếu capacity: scale theo kế hoạch trước/đồng thời switch.
6. Không tự chạy destructive DB down migrations.
7. Kiểm tra old revision đọc được current schema/message formats.
8. Thu JFR/GC/app metrics có giới hạn, bảo vệ dữ liệu nhạy cảm.
9. Quan sát latency, successful rps, errors, OOM, DB/queue lag sau switch.
10. Quyết định giữ rollback hay forward-fix, ghi owner/decision/evidence.
```

Ở trường hợp **stable không còn tương thích với dữ liệu**, dừng ở bước đánh giá và dùng **forward-fix đã chuẩn bị**; không giả định “đã switch traffic” là kết thúc incident.

## 14. Phân biệt rollback, forward-fix và failover

| Hành động | Khi nào dùng | Điểm cần cảnh giác |
| --- | --- | --- |
| **Rollback runtime/application** | JVM mới gây lỗi, binary cũ vẫn tương thích dữ liệu và protocol | Old JDK phải còn security update; exact image cần pull/boot |
| **Rollback traffic only** | Có stable cluster đủ capacity, new release lỗi | Connections và in-flight work phải drain; state không biến mất |
| **Feature flag OFF** | Lỗi một feature riêng, JVM vẫn khỏe | Không sửa bytecode incompatibility hay VM startup issue |
| **Forward-fix** | Dữ liệu/schema đã tiến lên không thể quay lại, có bản vá target kịp thời | Cần kiểm soát risk, test và phê duyệt, không “vá nóng” tùy tiện |
| **Failover sang vùng khác** | Zone/region hoặc hạ tầng gây lỗi | Không giống downgrade JVM; cần xem đồng bộ dữ liệu/consistency |
| **Data restore** | Dữ liệu hỏng cần hồi phục từ backup | RPO có thể khác 0, cần phép đối chiếu và phê duyệt rõ |
| **Suspend writes/read-only mode** | Rủi ro integrity cao | Phải có semantics rõ cho user và downstream jobs |

**Rủi ro bảo mật khi rollback:** một JDK cũ có thể thiếu bản vá đã có trong JDK mới. Khi rollback về runtime đó, đội vận hành phải **đánh giá exposure**, đặt mốc thời gian nâng lại hoặc chọn bản update cũ đã được vendor vá. “Rollback thành công” không đồng nghĩa “mọi rủi ro đã kết thúc”.

## 15. Những bẫy khi đọc số liệu nâng JDK

| Biểu hiện | Diễn giải dễ sai | Cách kiểm chứng |
| --- | --- | --- |
| p99 canary kém khi vừa deploy | “JDK mới luôn chậm” | Tách warm-up/JIT/AOT/CDS, xem cold-start SLO độc lập |
| HTTP p99 canary có 20 request | “Đã đo đủ p99” | Tăng số mẫu, kiểm tra latency histogram và confidence |
| G1 pauses giảm nhưng throughput giảm | “GC chắc tốt hơn tổng thể” | Đo CPU concurrent GC, allocation/heap/RSS, actual completed rps |
| Heap used giảm trên JDK 27 | “Không còn memory problem” | Đo RSS, cgroup memory, metaspace/native allocations; compact headers default |
| RSS tăng khi GC logs trông đẹp | “Heap leak chắc chắn” | Phân biệt heap committed, JIT code cache, thread stacks, native memory |
| 10.000 virtual threads WAITING | “Threads bị treo” | Đối chiếu queue depth, I/O, scheduler, p99 và `VirtualThreadPinned` |
| Canary ít errors nhưng control cao errors | “JDK canary tốt hơn” | So cùng route/load; có thể control gặp downstream incident riêng |
| Log xuất hiện `--illegal-native-access` warning | “Thêm `ALL-UNNAMED` là sửa triệt để” | Kiểm kê native module, cấp least privilege, test `deny` |
| G1 khác ZGC giữa revisions | “Hiệu năng đổi do JDK version” | Giữ GC và flags như nhau hoặc tách benchmark riêng |
| Canary fail một test business | “Chỉ cần thêm memory” | Kiểm tra correctness/protocol, không tuning JVM khi không có bằng chứng |
| Deploy thành công nhưng rollback test fail | “Chỉ cần đổi image” | Kiểm tra schema/messages, key formats và available old artifact |
| JFR recording không có event pinning | “Không còn pinning trong mọi trường hợp” | Kiểm tra thresholds/event settings và code native/VM frames |
| Pod restart sau cutover | “Kubernetes tự chữa xong” | Xem root cause JVM crash, OOM, readiness, data side effects và SLO |
| Blue-green được chuyển trong vài giây | “RTO = vài giây” | Tính cả drain, startup stable, schema compatibility và DB recovery |

**Không so CPU % nếu giới hạn CPU quota khác nhau**, không so memory nếu JDK mới dùng một container limit khác. Người viết báo cáo phải nêu rõ **những yếu tố đã cố định**, những khác biệt không thể tránh và mức độ tự tin của kết luận.

## 16. Đặt cảnh báo liên tục trong cửa sổ sau full cutover

Sau `G5=100%`, chưa nên xóa stable image hoặc dữ liệu giúp rollback ngay. Tạo **stability window** dựa trên vận hành thật — có thể một hoặc nhiều chu kỳ traffic quan trọng — với alerts:

1. **Critical:** data reconciliation mismatch, unauthorized access/security failures, mất transaction, OOMKilled, crash loops, unhandled JVM fatal errors.
2. **SLO:** HTTP p99/p95 theo route, throughput thành công, 5xx/timeouts, queue latency/lag, database availability.
3. **JVM:** GC pause p99/max, total STW, Full/Degenerated events, after-GC heap occupancy, CPU, cgroup RSS, code cache nếu liên quan.
4. **Dependencies:** pool saturation, retry storms, throttling, circuit breaker opens, TLS handshake/cert failures.
5. **Runtime drift:** sai vendor/JDK patch, image digest, missing JVM flags, agent versions, unsupported native library.
6. **Security posture:** `Unsafe`/JNI/final field warnings chưa xử lý, disabled algorithms/provider khác baseline, security patch advisories.

**Một thay đổi thành công cần chứng minh:** request SLO không thoái hóa, tài nguyên đáp ứng ngân sách, correctness đúng và **đường rollback vẫn khả thi trong cửa sổ đã cam kết**. Không nên đóng việc sau đúng một lần health check `200 OK`.

### 16.1. Báo cáo so sánh cuối migration

| Thước đo | Stable JVM | Target JVM | Kết luận |
| --- | --- | --- | --- |
| Java vendor/build/image digest | … | … | Nêu rõ cấu hình |
| Actual successful rps | … | … | Cùng offered load? |
| p95/p99 request latency | … | … | Theo route quan trọng |
| Error/timeout rates | … | … | So đồng thời |
| Cold start to ready | … | … | Tách warm-up |
| GC p99/max STW | … | … | Không cộng concurrent phases |
| Heap after GC / RSS / cgroup peak | … | … | Giới hạn và đầu vào tương đương |
| CPU/throttling | … | … | Cùng quota |
| Restarts/OOM/crashes | … | … | Không phát sinh regression |
| TLS/auth/data integrity tests | … | … | Hard gate |
| JNI/Unsafe/final-field warnings | … | … | Có owner/mitigation |
| Rollback drill RTO/RPO | … | … | Đã đo trong staging |
| Final go/no-go | … | … | Ai duyệt, khi nào |

**Không thay chỗ dấu ba chấm bằng số tự suy đoán.** Dữ liệu phải có timestamp, dashboard/test run, mô tả cấu hình và confidence. Nếu thiếu baseline, kết luận chỉ nên là “không thấy lỗi ở tải đã thử”, **không** khẳng định “nhanh hơn 30%”.

## 17. Checklist từ chuẩn bị đến kết thúc

### Trước khi thay JVM
- [ ] Chọn JDK đích **được vendor cập nhật**, không giữ JDK 24 non-LTS làm đích mặc định cuối 2026.
- [ ] Tách runtime, dependencies, source features, flags, data schema và hạ tầng thành các trục thay đổi.
- [ ] Ghi exact JDK vendor/build/update, image digest, application commit/JAR digest và launch flags.
- [ ] Ghi compile target `--release`, bảo đảm bản stable/canary chạy với artifact phù hợp.
- [ ] Chạy thử **JAR hiện tại trên JVM mới trước khi recompile**; theo Oracle Migration Guide.
- [ ] Cập nhật dependency/agents/native binaries có kiểm thử, quét `jdeps`, `jdeprscan`, `jnativescan`.
- [ ] Rà soát các JEP/runtime warning liên quan: Security Manager, JNI/FFM, `Unsafe`, final fields, GC/compact headers.
- [ ] Kiểm thử TLS/PKIX, database/JDBC, message compatibility, timezones/CLDR, auth, virtual threads và graceful shutdown.
- [ ] Tạo baseline app SLO + JVM/OS/resource metrics với cùng workload.
- [ ] Đặt hard-stop, hold, pass gates và minimum samples **trước khi bắt đầu canary**.
- [ ] Giữ stable deployment/image cùng với rollback procedure đã **diễn tập**.
- [ ] Đảm bảo DB/message schemas dùng được trong **mixed-version window**, hoặc có forward-fix/risk waiver rõ.

### Trong khi rollout
- [ ] Bắt đầu bằng synthetic/internal traffic, sau đó canary nhỏ và tăng từng bước.
- [ ] Dashboard tách theo revision, actual traffic, route và session mix.
- [ ] Quan sát request p99/throughput/error, GC, heap/RSS, CPU/throttling, DB/queue và security.
- [ ] So **control group cùng thời gian** và phân biệt infrastructure outage.
- [ ] Không promote khi ít mẫu hoặc còn warning/mismatch chưa được owner xử lý.
- [ ] Với hard-stop: đóng băng rollout, chuyển traffic, drain và theo dõi kết quả.
- [ ] Không tự chạy destructive DB down migration chỉ vì rollback image.

### Sau full cutover
- [ ] Giữ một stability window đủ chu kỳ tải, có alerts và on-call rõ ràng.
- [ ] Không xóa stable image, backup, thông tin key/schema hoặc các lối fallback trước khi đóng rollback window.
- [ ] Audit JFR/logs/traces theo chính sách dữ liệu nhạy cảm và retention.
- [ ] Chạy hồi quy kết quả business/data reconciliation, không chỉ JVM performance.
- [ ] Đánh giá lợi ích thực tế về **SLO, capacity, cost và an toàn**, không chỉ benchmark đơn lẻ.
- [ ] Chỉ khi runtime ổn định mới bắt đầu áp dụng các APIs/tính năng Java 24+ theo feature rollout riêng.
- [ ] Lập postmortem/decision log: gì đã thay, bằng chứng, gate, quyết định, rollback drill và lessons learned.
- [ ] Lên lịch **các JDK security patch updates tiếp theo** và kiểm tra lại risk register sau mỗi major update.

## 18. Câu hỏi ôn tập

**1. Tại sao nên chạy app cũ trên JDK mới trước khi biên dịch lại?** Vì đây là phép thử ít biến thay đổi nhất, giúp tách tương thích runtime khỏi thay đổi source/bytecode/dependencies; phù hợp hướng dẫn Oracle.

**2. Java 24 có nên là target production lâu dài ở cuối 2026 chỉ vì muốn dùng Stream Gatherers hoặc Class-File API?** Không mặc định. Java 24 non-LTS; các API chuẩn đó còn được hỗ trợ trong JDK 25 LTS, nên nên chọn bản runtime còn được cập nhật.

**3. Nếu biên dịch bằng JDK 25 với `--release 21`, có chắc rollback về Java 21 không?** Chưa chắc. Dependencies, runtime behavior, native libraries và dữ liệu vẫn có thể không tương thích. Phải thử đúng Java 21 runtime/artifact.

**4. Vì sao p99 của từng pod không được lấy trung bình để tính p99 của service?** Percentile không phải đại lượng cộng/trung bình được theo cách đó. Cần histogram tổng với bucket schema tương thích hoặc raw request durations.

**5. Thấy CPU tốt nhưng HTTP p99 vượt hard SLO, có được promote canary không?** Không. SLO/đúng nghiệp vụ quan trọng hơn một metric JVM thuận lợi.

**6. Khi nào rollback ngay mà không đợi đủ samples?** Khi có data corruption, security bypass, JVM crash/restart nghiêm trọng, OOMKilled hoặc sai giao dịch rõ ràng.

**7. Vì sao không rollback bằng cách xóa cột DB mới cho giống schema cũ?** Vì có thể mất dữ liệu được bản mới ghi hoặc khiến các phiên bản khác hỏng. Dùng expand/contract và compatibility plan; destructive changes chỉ sau rollback window.

**8. Một feature flag có thay được rollback JVM nếu startup fail `Unrecognized VM option` không?** Không. Feature flag chỉ điều khiển logic đã khởi chạy; phải khôi phục runtime/image/flags.

**9. Cùng lúc nâng từ JDK 21 lên JDK 27 và bật compact object headers, đổi G1 sang ZGC. Có thể kết luận cải thiện do JDK 27 không?** Không. Có nhiều biến thay đổi; phải A/B riêng GC/flags hoặc ghi rõ giới hạn nguyên nhân.

**10. JNI warning trên JDK 25 có nghĩa app sẽ bị chặn ngay không?** Không mặc định. JDK 24–27 dùng `warn` cho native access trái phép, nhưng chế độ `deny` có thể dùng để chuẩn bị trước quy định tương lai; cấp quyền theo module ít nhất.

**11. Sau khi chuyển 100% traffic, có thể xóa image cũ ngay không?** Không nên trước khi hết stability/rollback window được phê duyệt, và phải bảo đảm artifacts/tính tương thích dữ liệu để rollback.

**12. Vì sao cần đo cả offered rps và completed rps?** Để nhận ra canary có thể phục vụ ít công việc hơn dù latency của các request đã hoàn tất có vẻ tốt hoặc client đang drop/timeout.

**13. JFR và GC log có đủ để khẳng định migration không gây hồi quy nghiệp vụ không?** Không. Cần functional/E2E, data reconciliation, authentication/authorization, message contracts và traces ứng dụng.

**14. Nếu stable JDK cũ đã hết cập nhật bảo mật nhưng canary có lỗi, quyết định nào phù hợp?** Đánh giá rủi ro và lựa chọn rollback tạm có giới hạn/phòng vệ bổ sung hoặc forward-fix/phiên bản cũ đã được vá; không coi runtime không còn được bảo trì là giải pháp vĩnh viễn.

## 19. Tài liệu chính thức đang áp dụng

1. [Oracle JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/index.html): mốc thay đổi khi Java 24 phát hành.
2. [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html): migration guidance mới nhất tại 29/11/2026.
3. [Oracle JDK 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): **run before recompile**, cập nhật third-party libraries, kiểm tra dependencies và vòng lặp sửa lỗi.
4. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): Stream Gatherers, Class-File API, AOT, virtual threads, JNI/FFM restrictions, Security Manager, ZGC, `Unsafe`.
5. [Oracle JDK 26 — Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): cảnh báo final-field mutation, AOT/GC khác biệt.
6. [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): compact object headers mặc định, thay đổi JFR và runtime.
7. [Oracle JDK 27 — Migrating from JDK 8 to Later Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): flags/GC, charset/locale, internal APIs, native code và deprecated mechanisms.
8. [Oracle JDK 27 — Preparing for Final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html): `--illegal-final-field-mutation=deny` và phương pháp kiểm kê.
9. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--release` liên quan compiler và JVM launch flags, `-Xlog`, JFR, CDS/AOT/GC.
10. [Oracle JDK 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): VM identity, heap, thread dumps, JFR commands.
11. [Oracle JDK 27 — The jfr Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html): summary, print, view, metadata của JFR recordings.
12. [Oracle JDK 27 — The jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): phân tích module/dependency/JDK internal APIs.
13. [Oracle JDK 27 — The jdeprscan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): deprecation inventory từ bytecode.
14. [Oracle JDK 27 — The jnativescan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html): quét JNI/FFM và module cần native access.
15. [Oracle JDK 27 — Virtual Threads Guide](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) và [JEP 491](https://openjdk.org/jeps/491): quan sát virtual-thread pinning trên JDK 24+.
16. [JEP 486](https://openjdk.org/jeps/486), [JEP 472](https://openjdk.org/jeps/472), [JEP 498](https://openjdk.org/jeps/498), [JEP 500](https://openjdk.org/jeps/500): thay đổi integrity/compatibility cần kiểm thử.
17. [JEP 450](https://openjdk.org/jeps/450), [JEP 519](https://openjdk.org/jeps/519), [JEP 534](https://openjdk.org/jeps/534): diễn tiến compact object headers JDK 24 → 25 → 27.
18. [JEP 483 — Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483): tác động lên startup và các artifact dùng cho JVM deployment.
19. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): chọn release/vendor support policy phù hợp vòng đời dịch vụ.

> **Ghi nhớ:** Một migration thành công không phải chỉ là ứng dụng chạy được với lệnh `java -version` mới. Hãy **nâng runtime riêng, giữ đường lui tương thích, chạy test trên image cuối, đo SLO và JVM metrics theo revision, tăng traffic từng bước có gate rõ, và diễn tập rollback trước khi nhận traffic thật**. Với Java 24 là mốc xuất hiện các khả năng quan trọng, cuối 2026 nên ưu tiên **JDK còn được cập nhật như Java 25 LTS** cho vận hành ổn định; chỉ áp dụng API/preview/performance flags mới khi đã có phép thử và lối xử lý thất bại độc lập.


