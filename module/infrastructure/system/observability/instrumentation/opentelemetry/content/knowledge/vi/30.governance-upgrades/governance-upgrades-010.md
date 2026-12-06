# Quy trình quay lui SDK, agent hoặc Collector

Rollback observability là việc đưa một thành phần telemetry về phiên bản và cấu hình đã biết hoạt động ổn định khi bản nâng cấp gây lỗi. Thành phần cần quay lui có thể là OpenTelemetry Java SDK/exporter trong ứng dụng, Java agent được nạp cùng JVM, hoặc OpenTelemetry Collector ở tầng gateway/agent. Mỗi thành phần có vòng đời, cách phát hành và trạng thái lưu trữ khác nhau; vì vậy rollback cần đi theo đúng ranh giới và giữ nguyên bằng chứng để xác định nguyên nhân.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot gửi traces, metrics và logs qua OTLP đến Collector rồi đến backend. Bài này xây dựng runbook quay lui SDK, Java agent và Collector: xác định trigger, chuẩn bị artifact/configuration, khôi phục dependency hoặc image, xử lý queue/checkpoint state, canary/rollout, kiểm tra schema và xác minh telemetry sau rollback.

## 1. Khi nào cần rollback?

Rollback nên dựa trên dấu hiệu đo được và tác động đến hệ thống. Một thay đổi observability có thể ảnh hưởng đến request latency, CPU, memory, application startup hoặc độ tin cậy của telemetry dù nghiệp vụ vẫn chạy.

Các trigger thường gặp:

- Ứng dụng không khởi động sau khi nâng SDK, starter hoặc Java agent.
- Xuất hiện lỗi linkage như `NoSuchMethodError`, `NoClassDefFoundError` hoặc `UnsupportedClassVersionError`.
- Request latency, CPU, allocation rate hoặc GC pause tăng vượt ngưỡng đã thống nhất.
- Spans bị duplicate, mất parent context hoặc sai span kind sau khi thay agent/instrumentation.
- Metrics reader/callback không chạy, metric names/temporality thay đổi ngoài dự kiến.
- Logs không còn export, bị duplicate hoặc trace correlation bị mất.
- Collector không nạp được config, thiếu component hoặc restart loop.
- Receiver refused, exporter failures, queue saturation hoặc telemetry loss tăng liên tục.
- Backend ingest/query bị lỗi do OTLP payload, schema hoặc semantic convention thay đổi.
- TLS/authentication hoặc protocol mismatch làm exporter retry kéo dài.

Không rollback chỉ vì một dashboard trống nếu chưa kiểm tra tenant, time range, query và ingest delay. Xác định boundary cuối cùng còn hoạt động trước khi chọn thành phần cần quay lui.

### 1.1. Định nghĩa decision gate trước rollout

Trước mỗi lần nâng cấp, ghi rõ ngưỡng dừng. Ví dụ minh họa:

| Tín hiệu | Điều kiện dừng rollout ví dụ |
|---|---|
| Application startup | Pod không Ready hoặc restart loop tăng so với baseline |
| Request latency | p95/p99 tăng vượt ngưỡng regression đã thống nhất |
| JVM overhead | CPU, heap, allocation hoặc GC vượt budget |
| Trace export | Export failures/refused tăng liên tục hoặc spans bị duplicate |
| Metrics | Reader/callback không thu thập hoặc datapoints mất trên một signal |
| Logs | OTLP/filelog pipeline ngừng ingest hoặc phát sinh duplicate |
| Collector | Config invalid, component missing, OOM hoặc exporter queue tăng không drain |
| Backend | Ingest rejects, schema errors hoặc query regression có ảnh hưởng vận hành |

Các ngưỡng cụ thể phải dựa trên baseline của service và SLO nội bộ. Không dùng một con số cố định cho mọi ứng dụng.

## 2. Xác định đúng thành phần cần quay lui

Trước khi rollback, phân biệt ba vùng:

| Thành phần | Nơi thay đổi | Artifact cần khôi phục | Rủi ro chính |
|---|---|---|---|
| Java SDK/exporter/starter | Application dependency graph và code/config | BOM, lockfile, JARs, application image | API/SDK mismatch hoặc code dùng API mới |
| Java agent | JVM startup args, container image hoặc mounted agent JAR | Agent JAR, checksum, JVM args/config | Instrumentation behavior và classloader |
| Collector | Agent/gateway deployment | Collector image/digest, config, extensions | Component/schema incompatibility và persistent state |

Nếu chỉ một service mất metrics sau SDK upgrade trong khi các service khác vẫn gửi bình thường, bắt đầu ở application SDK/reader. Nếu nhiều service cùng mất telemetry sau Collector rollout, điều tra Collector trước. Nếu traces duplicate chỉ xuất hiện sau khi thêm agent, kiểm tra agent và manual/starter instrumentation ownership.

Không rollback cả ba lớp cùng lúc trừ khi incident yêu cầu khẩn cấp và đã có một bộ version/config được kiểm chứng. Thay đổi một lớp mỗi lần giúp giữ khả năng xác định nguyên nhân.

## 3. Chuẩn bị rollback trước khi nâng cấp

Rollback nhanh chỉ khả thi khi artifact và cấu hình cũ đã được lưu, có thể truy xuất và đã được kiểm tra.

Trước rollout, lưu:

- JDK vendor/version và application image digest.
- Spring Boot version và resolved dependency tree.
- OpenTelemetry BOM, SDK, exporter, starter và instrumentation library versions.
- Java agent JAR version, checksum và JVM startup arguments.
- Collector distribution, version, image digest và component inventory.
- Collector config đã render sau khi áp dụng Helm/Kustomize/templating.
- Environment variables, OTLP endpoint/protocol, TLS/auth reference và resource attributes.
- Persistent volume identity, queue/checkpoint state và retention.
- Smoke-test outputs cho traces, metrics và logs.
- Dashboard/query version nếu semantic conventions hoặc metric names có thay đổi.

Giữ ít nhất hai bộ artifact rõ ràng:

1. **Current stable:** bộ version/config đã chạy ổn định trước nâng cấp.
2. **Candidate:** bộ version/config đang được đánh giá.

Không dùng tag container có thể thay đổi như `latest` làm rollback reference. Dùng version tag bất biến và image digest; với agent JAR, lưu checksum để xác nhận file được khôi phục đúng.

## 4. Ghi nhận baseline trước khi triển khai

Baseline giúp xác định regression do bản nâng cấp hay do tải hệ thống thay đổi.

Thu thập:

- Application startup success, readiness và restart counts.
- Request rate, error rate và latency p50/p95/p99.
- JVM CPU, heap, non-heap, allocation, GC count/time và thread count.
- SDK export failures, queue/drop signals nếu có.
- Collector receiver accepted/refused, processor drops, exporter sent/failed.
- Exporter queue size/capacity, retry rate và send latency.
- Backend ingest rate, rejected records và indexing delay.
- Trace structure, service/resource attributes và propagation.
- Metrics names, units, temporality và cardinality.
- Log body, severity, timestamp và trace/span correlation fields.

Lưu một marker synthetic cho mỗi signal để có thể so sánh trước/sau. Không dùng trace ID hoặc request ID làm metric label.

## 5. Rollback Java SDK, exporter hoặc starter

SDK rollback thường đi cùng dependency management của ứng dụng. Nếu code đã dùng API mới chỉ có ở version vừa nâng, cần rollback code tương ứng hoặc giữ một compatibility layer; chỉ hạ SDK JAR có thể gây lỗi linkage.

### 5.1. Khôi phục BOM/dependency versions

Với Maven, đưa BOM về version stable đã ghi trong baseline:

```xml
<properties>
    <otel.version>1.x.y-stable</otel.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Giá trị `1.x.y-stable` chỉ là placeholder cho version đã pin trong repository của service. Không thay bằng một version phỏng đoán. Nếu starter hoặc bridge import BOM khác, kiểm tra precedence và resolved dependency tree sau khi build.

Với Gradle, khôi phục platform/constraints và lockfile:

```kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:1.x.y-stable"))
    implementation("io.opentelemetry:opentelemetry-api")
    runtimeOnly("io.opentelemetry:opentelemetry-sdk")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

Ví dụ dùng placeholder. Khôi phục đúng version từ baseline và regenerate lock state theo quy trình build của dự án. Không ép riêng một artifact về version cũ nếu các artifacts API, SDK, exporter và instrumentation library vẫn ở release line mới.

### 5.2. Khôi phục starter và bridge

Nếu lỗi xuất hiện sau khi nâng Spring Boot starter hoặc Micrometer/OpenTelemetry bridge:

1. Khôi phục starter version đã kiểm chứng cùng Spring Boot line hiện tại.
2. Khôi phục BOM/constraints theo compatibility matrix.
3. Kiểm tra auto-configuration condition report.
4. Xác nhận MeterProvider, TracerProvider, MetricReader và exporter beans chỉ được tạo theo kiến trúc dự kiến.
5. Kiểm tra không còn hai registry/exporters gửi cùng một metric.
6. Chạy lại HTTP, messaging, metrics và logs smoke tests.

Không giữ starter mới nhưng chỉ downgrade một dependency bắc cầu bằng cách override tùy tiện nếu chưa kiểm tra compatibility. Starter có thể dựa vào API hoặc bean contracts của phiên bản mới.

### 5.3. Build lại application image

Sau khi khôi phục dependency graph:

- Build artifact từ source/commit đã xác định.
- Kiểm tra resolved dependency tree không còn phiên bản ngoài dự kiến.
- Chạy unit/integration tests.
- Tạo application image mới với digest bất biến.
- Ghi lại build provenance và SBOM nếu quy trình dự án có.
- Triển khai canary trước khi rollout rộng.

Không thay JAR trong container đang chạy bằng thao tác thủ công. Dùng pipeline build/deploy để image và dependency graph có thể tái tạo.

### 5.4. Kiểm tra SDK shutdown và export

Sau rollback, xác nhận reader/exporter được khởi tạo và đóng theo lifecycle. Kiểm tra:

- PeriodicMetricReader có collection/export interval đúng.
- BatchSpanProcessor có export spans sau khi kết thúc.
- Logs appender/bridge có hoạt động.
- `forceFlush()` chỉ được dùng trong test/shutdown có kiểm soát, không gọi trên từng request.
- `SdkMeterProvider`/`SdkTracerProvider` không bị tạo trùng hoặc shutdown quá sớm.

SDK rollback không khôi phục telemetry đã bị drop trước đó. Nó chỉ khôi phục hành vi từ thời điểm process chạy lại với artifact mới.

## 6. Rollback Java agent

Java agent được nạp cùng JVM bằng `-javaagent`; version của nó độc lập với Maven/Gradle BOM của application dependencies. Rollback agent cần khôi phục đúng JAR và startup configuration.

### 6.1. Khôi phục JAR và checksum

Chuẩn bị JAR stable trong artifact repository hoặc image đã pin. Xác nhận checksum của file trước khi deploy. Không tải agent từ URL không pin version hoặc dùng `latest`.

Ví dụ JVM args:

```bash
java \
  -javaagent:/opt/otel/agent-stable.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar app.jar
```

Đường dẫn, version và endpoint là ví dụ. Khôi phục JVM args cùng agent JAR, kể cả extension JARs, system properties, environment variables và instrumentation include/exclude settings đã thay đổi trong đợt nâng cấp.

### 6.2. Kiểm tra custom extensions

Nếu agent mới được triển khai cùng extension:

- Xác định extension nào cần thiết ở stable agent version.
- Kiểm tra extension API compatibility.
- Khôi phục extension version đã pin.
- Loại extension chỉ dành cho agent version mới nếu không tương thích.
- Kiểm tra classloader và startup logs.

Một extension không tương thích có thể làm agent khởi động lỗi dù JAR agent đã được quay lui.

### 6.3. Phát hiện duplicate instrumentation

Sau rollback, xác minh agent không còn tạo duplicate spans cùng starter/manual instrumentation. Kiểm tra một request HTTP và một DB/RPC call:

- Có một server span cho inbound request.
- Có một client span cho outbound call tương ứng.
- Parent/child IDs đúng.
- Span names/kinds/attributes phù hợp baseline.
- Không có hai exporter độc lập gửi cùng một signal ngoài dự kiến.

Nếu trước rollback đã thay đổi ownership giữa agent và manual instrumentation, khôi phục cả cấu hình bật/tắt module tương ứng.

### 6.4. Canary agent rollback

Triển khai một instance hoặc một nhóm nhỏ workload với agent stable:

1. Xác nhận JVM startup và readiness.
2. Gửi request có thể tái tạo.
3. Kiểm tra trace structure, metrics và logs.
4. So sánh latency/CPU/GC với baseline.
5. Kiểm tra exporter failures và Collector accepted counts.
6. Mở rộng rollout khi canary đạt decision gates.

Agent được nạp lúc JVM startup; đổi JAR/args thường yêu cầu restart process/pod. Không kỳ vọng thay file agent đang mount sẽ thay đổi instrumentation của JVM đã chạy.

## 7. Rollback OpenTelemetry Collector

Collector rollback cần khôi phục cả binary/distribution lẫn cấu hình tương thích. Một config mới có thể sử dụng field hoặc component không tồn tại ở bản Collector cũ.

### 7.1. Khôi phục image digest

Ghi nhận trước:

- Distribution (core, contrib, custom hoặc vendor).
- Version và image digest.
- Component inventory/build manifest.
- Config đã validate với image đó.
- Extensions và storage paths.

Khi rollback, deploy image digest stable đã kiểm chứng. Không chỉ thay tag YAML nếu tag đó có thể trỏ sang image khác.

### 7.2. Khôi phục config cùng version

Khôi phục config snapshot tương ứng với Collector stable:

- Receiver protocols/endpoints.
- Processor order và processor fields.
- Exporter endpoints, retry và queue settings.
- Extensions và storage paths.
- Signal pipelines.
- TLS/auth references và environment substitutions.

Không dùng config mới với binary cũ nếu config chứa field/component mới. Ngược lại, config cũ có thể thiếu processor hoặc field cần thiết trong binary mới. Quản lý image và config như một cặp release.

Ví dụ cấu hình tối giản minh họa:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1400
    spike_limit_mib: 300
  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Đây chỉ là ví dụ pipeline, không phải config rollback chung. Dùng config stable thực tế của môi trường và validate bằng đúng binary trước khi deploy.

### 7.3. Validate trước khi rollout

Chạy lệnh validate bằng đúng Collector distribution/version sẽ khôi phục. Tên binary có thể khác nhau giữa core, contrib và custom builds.

Validation cần xác nhận:

- Component IDs tồn tại trong binary.
- Field/schema được version đó hỗ trợ.
- Receiver, processor và exporter được nối đúng pipeline.
- Extension được khai báo và bật đúng.
- Config substitutions/TLS references được resolve.

Sau validate, khởi động một Collector canary và kiểm tra startup logs, health extension, receiver accepted, exporter sent và backend ingest. Config validate không chứng minh endpoint backend có thể kết nối.

## 8. Queue, checkpoint và state khi Collector quay lui

Đây là phần cần thận trọng nhất khi rollback Collector. Không phải mọi trạng thái telemetry đều có cùng khả năng tương thích giữa các phiên bản.

| State | Nơi lưu | Tác động khi rollback |
|---|---|---|
| Exporter sending queue trong RAM | Process memory | Mất khi process dừng/restart |
| Persistent exporter queue | Storage extension/volume | Cần xác nhận format và compatibility giữa versions |
| Filelog checkpoint | Storage extension/volume | Cần xác nhận checkpoint schema và file identity |
| Tail-sampling state | Thường là RAM của Collector instance | Có thể mất khi restart; trace đang chờ quyết định có thể bị drop |
| Batch processor buffer | RAM | Mất khi process dừng |
| Backend data | Backend storage | Thường không bị rollback Collector làm thay đổi, nhưng schema/query có thể khác |

### 8.1. Persistent queue compatibility

Không giả định Collector version cũ đọc được queue state do version mới ghi. Trước rollback:

1. Kiểm tra release notes và tài liệu storage extension/component về backward compatibility.
2. Nếu có thể, để exporter drain queue trước khi thay image.
3. Ghi nhận queue size, backlog, failed exports và storage volume.
4. Giữ nguyên volume và snapshot theo chính sách storage nếu cần điều tra.
5. Không xóa hoặc format lại queue directory chỉ để Collector cũ khởi động.
6. Nếu state format không tương thích, dùng quy trình recovery được hỗ trợ cho component/version; xác định rõ batch nào có thể mất.

Nếu không thể xác nhận compatibility, không mount trực tiếp state mới vào binary cũ theo phỏng đoán. Giữ bản sao an toàn và chọn phương án phục hồi được vendor/component hỗ trợ.

### 8.2. Filelog checkpoints và source files

Filelog checkpoint giúp receiver nhớ offset đã đọc, nhưng không giữ source log file. Khi rollback:

- Giữ storage/checkpoint volume nếu format tương thích.
- Kiểm tra file hiện tại và rotated files vẫn còn theo retention policy.
- Xác minh quyền đọc, inode/file identity và rotation behavior.
- Kiểm tra receiver không đọc lại toàn bộ file gây duplicate hoặc bỏ qua phần chưa đọc.
- Đối chiếu marker log trước/sau rollback.

Không xóa checkpoint để “bắt đầu lại” nếu chưa xác định hậu quả. Làm vậy có thể gây duplicate hoặc mất log tùy `start_at`, file rotation và operator configuration.

### 8.3. Tail-sampling state

Tail sampler cần giữ spans trong bộ nhớ cho đến khi đủ thông tin hoặc hết decision wait. Restart/rollback có thể làm mất traces đang chờ quyết định. Với trace-aware routing, cần xác minh topology sau rollback vẫn đưa cùng trace ID đến cùng tail-sampling instance.

Đừng kỳ vọng Collector cũ có thể phục hồi in-memory sampling state của process mới đã dừng. Ghi nhận khoảng thời gian có thể bị ảnh hưởng và kiểm tra trace completeness sau khi hệ thống ổn định.

## 9. Rollback Collector trong Kubernetes

Collector có thể chạy dạng Deployment gateway, DaemonSet agent hoặc sidecar. Cách rollout/rollback khác nhau theo topology.

### 9.1. Deployment gateway

Với Deployment, rollback image và config về một revision đã biết:

- Dùng immutable image digest.
- Khôi phục ConfigMap/Secret reference và config version tương ứng.
- Xem rollout history trước khi undo.
- Canary một replica hoặc dùng một gateway pool riêng nếu kiến trúc hỗ trợ.
- Kiểm tra Service endpoints, readiness và exporter queue sau khi rollout.

Các lệnh như `kubectl rollout undo deployment/<name>` hoặc `helm rollback <release> <revision>` có thể phù hợp với cách deploy của tổ chức. Xác nhận revision mục tiêu và config/secret references trước khi thực hiện; lệnh undo chỉ khôi phục deployment revision, không tự động bảo đảm persistent state tương thích.

### 9.2. DaemonSet agent

DaemonSet thường chạy trên mỗi node. Rollback cần quan sát rollout theo node và tránh tạo khoảng trống ingest:

- Khôi phục image/config version đã kiểm chứng.
- Theo dõi updated/ready/available pods trên từng node.
- Kiểm tra host mounts, filelog paths và permissions.
- Kiểm tra checkpoint volume lifecycle.
- Xác nhận mỗi node tiếp tục gửi logs/host metrics.

Nếu daemonset agent đọc log files, thay đổi volume/checkpoint hoặc file identity có thể ảnh hưởng việc đọc bù và duplicate.

### 9.3. Sidecar Collector

Sidecar thường được nâng cấp cùng application pod. Rollback sidecar image/config có thể kéo theo rollout ứng dụng. Kiểm tra:

- App và sidecar cùng chia sẻ đúng OTLP endpoint/port.
- Readiness/startup probes không tạo vòng restart.
- Pod termination grace period đủ cho shutdown theo policy.
- App SDK không tiếp tục gửi đến endpoint sidecar đã đổi port.
- Sidecar exporter queue và backend connectivity sau khi app pod khởi động lại.

Không giả định rollback sidecar độc lập nếu deployment template gắn version của nó vào application release.

## 10. Canary, rolling rollback và blue-green

Canary giúp giới hạn phạm vi ảnh hưởng khi xác nhận bản rollback. Với gateway Collector, có thể đưa một phần workload đến pool stable; với Java agent/SDK, triển khai một nhóm application instances trước.

```mermaid
flowchart TD
    A[Detect regression] --> B[Freeze further rollout]
    B --> C[Identify failing component]
    C --> D[Restore pinned stable artifact + config]
    D --> E[Deploy canary]
    E --> F{Decision gates pass?}
    F -->|No| G[Stop rollout and investigate]
    F -->|Yes| H[Expand rollout gradually]
    H --> I[Verify signals and backend]
    I --> J[Close rollback incident]
```

Trong canary:

- Dùng cùng synthetic marker cho cả stable và candidate.
- So sánh accepted/refused/exported counts.
- So sánh span structure, metric names/units và log fields.
- Theo dõi request latency, CPU, memory, GC và queue.
- Xác nhận backend query theo đúng service version và Resource attributes.

Nếu có thể, blue-green Collector pools giúp chuyển traffic về pool stable nhanh hơn. Tuy nhiên, cần tính đến duplicate ingest khi app gửi đồng thời đến cả hai pools và tail-sampling state không được chia sẻ giữa pools.

## 11. Thứ tự rollback theo loại sự cố

| Sự cố quan sát được | Thứ tự điều tra/rollback ưu tiên |
|---|---|
| Chỉ một ứng dụng lỗi sau SDK dependency upgrade | Application dependency graph/code → app image → canary |
| JVM startup lỗi ngay sau agent upgrade | Agent JAR/extension/JVM args → app restart → canary |
| Nhiều service mất dữ liệu sau Collector rollout | Collector config/image → receiver/pipeline/exporter → canary gateway |
| Chỉ metrics mất sau starter upgrade | Starter/registry/MetricReader → dependency alignment → metrics smoke test |
| Traces duplicate sau agent rollout | Agent instrumentation modules và manual/starter ownership |
| Collector queue không drain sau upgrade | Backend endpoint/auth/compatibility trước; đánh giá queue state trước restart |
| Filelog mất/duplicate sau Collector rollback | Checkpoint, file identity, rotation và source retention |
| Backend query lỗi sau semantic convention change | Instrumentation/schema/query compatibility; không nhất thiết rollback Collector |

Đây là thứ tự ưu tiên để khoanh vùng. Nếu nhiều thành phần được thay cùng lúc, cần dùng deployment timeline và bằng chứng telemetry để xác định thay đổi liên quan.

## 12. Backend và semantic conventions sau rollback

Rollback producer/Collector không xóa dữ liệu đã được backend nhận từ phiên bản mới. Trong một khoảng thời gian, backend có thể chứa hai schema/attribute sets:

- Metric names hoặc units trước/sau upgrade khác nhau.
- Resource attributes hoặc service version khác nhau.
- HTTP/database/messaging semantic attributes thay đổi.
- Logs body/severity mapping thay đổi.
- Trace span names hoặc instrumentation scope khác nhau.

Vì vậy:

1. Giữ query/dashboard tương thích với cả hai schema nếu rollout có overlap.
2. Phân biệt dữ liệu theo service version hoặc Resource attributes ổn định.
3. Không xóa dữ liệu backend chỉ để làm dashboard giống baseline.
4. Kiểm tra retention và indexing delay trước khi kết luận dữ liệu cũ/mới bị mất.
5. Ghi lại khoảng thời gian có schema mixed-version.

Nếu rollback SDK/agent làm thay đổi metric name hoặc semantic conventions, cập nhật query theo schema stable hoặc duy trì query tương thích trong thời gian chuyển tiếp.

## 13. Xác minh sau rollback

Không kết thúc rollback chỉ vì deployment đã Ready. Xác nhận telemetry end-to-end:

### 13.1. Application

- JVM khởi động bằng JDK và agent/dependencies stable.
- Spring context khởi động, auto-configuration đúng.
- Không còn linkage errors hoặc instrumentation warnings nghiêm trọng.
- HTTP/RPC/messaging spans được tạo đúng và propagation không bị đứt.
- Metrics instruments/readers/callbacks hoạt động.
- Logs appender/bridge xuất đúng một lần.
- Request latency và JVM overhead trở về baseline trong phạm vi chấp nhận.

### 13.2. Collector

- Binary/distribution và config đúng stable pair.
- Receivers bind đúng protocol/port.
- Từng signal pipeline có receiver, processor và exporter đúng.
- Receiver accepted/refused và processor dropped ổn định.
- Exporter send failures/retries không tăng bất thường.
- Queue backlog drain và không tăng liên tục.
- Persistent queue/checkpoint state được đọc theo cách được hỗ trợ.
- Pod readiness, restart count, CPU/memory ổn định.

### 13.3. Backend

- Có trace mới cho request synthetic.
- Metrics có datapoints mới và query đúng temporality/name.
- Logs có marker mới, timestamp/severity/resource đúng.
- Trace/log correlation hoạt động nếu đã bật.
- Không có duplicate ingest ngoài dự kiến.
- Dashboard/alerts truy vấn đúng schema stable.

## 14. Runbook rollback tổng quát

Thực hiện theo thứ tự:

1. Ghi nhận incident, thời điểm bắt đầu, signal và service bị ảnh hưởng.
2. Dừng rollout candidate để tránh mở rộng phạm vi.
3. Xác định thay đổi gần nhất: SDK/starter, Java agent hay Collector.
4. So sánh bằng chứng app → OTLP → Collector → backend để chọn boundary.
5. Lấy stable artifact/config/digest đã lưu trước rollout.
6. Kiểm tra compatibility giữa stable code, JDK, agent, SDK, Collector và backend.
7. Kiểm tra queue/checkpoint/storage state trước khi restart Collector.
8. Khôi phục đúng một thành phần và config tương ứng.
9. Triển khai canary và gửi synthetic marker cho traces, metrics, logs.
10. Kiểm tra latency, JVM overhead, receiver/exporter metrics và backend ingest.
11. Nếu decision gates đạt, mở rộng rollback theo rollout strategy.
12. Nếu không đạt, dừng mở rộng, giữ bằng chứng và điều tra boundary tiếp theo.
13. Ghi nhận telemetry gap/duplicate, queue loss và schema overlap.
14. Cập nhật compatibility matrix, artifact pinning và rollback procedure sau incident.

## 15. Các lỗi rollback thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Hạ SDK nhưng app không khởi động | Code vẫn gọi API mới hoặc API/SDK lệch version | Khôi phục code tương ứng và BOM đồng bộ |
| Hạ agent nhưng duplicate spans còn | Starter/manual instrumentation vẫn tạo spans trùng | Xác định owner từng boundary và khôi phục config bật/tắt |
| Agent stable không nạp được | JVM args hoặc extension JAR vẫn thuộc version mới | Khôi phục cả agent, extension và startup config |
| Collector stable không parse config | Config dùng field/component của version mới | Khôi phục config snapshot tương ứng stable binary |
| Collector cũ không đọc queue | Persistent state format không tương thích | Dùng recovery path được hỗ trợ; giữ volume snapshot |
| Filelog đọc lại hoặc bỏ sót log | Checkpoint/file identity/rotation thay đổi | Kiểm tra checkpoint và source retention |
| Tail sampling thiếu trace sau restart | In-memory decision state mất hoặc routing đổi | Xác định sampling window bị ảnh hưởng và kiểm tra trace affinity |
| Backend query vẫn trống | Tenant/time range/schema/query chưa khớp | Kiểm tra ingest và Resource attributes |
| Dữ liệu bị duplicate trong thời gian rollback | Stable/candidate pools cùng export hoặc scrape hai lần | Xác định fan-out và tách đường ingest |
| Rollback pod xong nhưng app vẫn gửi sai endpoint | Environment/ConfigMap/Secret chưa quay lui cùng image | Khôi phục config reference cùng release |
| Queue tiếp tục tăng | Backend hoặc network issue chưa được giải quyết | Sửa downstream bottleneck trước khi mở rộng rollout |

## 16. Bằng chứng cần lưu sau incident

Ghi lại:

- Trigger và decision gate đã bị vượt.
- Stable và candidate versions/digests.
- Commit/config revision trước và sau.
- Thời điểm bắt đầu/kết thúc rollout và rollback.
- Signal/service/instance bị ảnh hưởng.
- Queue/checkpoint state và ước lượng telemetry loss.
- Ảnh hưởng đến request latency, CPU, memory và GC.
- Kết quả synthetic marker trước/sau.
- Backend schema/query changes.
- Root cause, biện pháp ngăn tái diễn và owner cập nhật compatibility matrix.

Không đưa credentials, token hoặc raw PII vào incident record. Dùng version, digest, metric snapshots và trace IDs được phép để liên kết bằng chứng.

## 17. Những điểm cần ghi nhớ

- Rollback cần dựa trên trigger đo được và xác định đúng thành phần gây regression.
- Lưu stable artifact, config, dependency tree, image digest và smoke-test evidence trước khi nâng cấp.
- SDK rollback cần đồng bộ API/SDK/exporter/starter dependencies và code dùng API mới.
- Java agent rollback cần khôi phục JAR, checksum, JVM args, extensions và instrumentation settings.
- Collector rollback cần khôi phục image và config như một cặp version tương thích.
- Không giả định persistent queue/checkpoint state của Collector mới đọc được bởi version cũ.
- Queue RAM, batch buffers và tail-sampling state có thể mất khi restart; filelog checkpoint không giữ source files.
- Dùng canary/rolling/blue-green theo topology và tránh duplicate ingest trong thời gian chuyển tiếp.
- Backend có thể chứa dữ liệu từ hai semantic schemas; query/dashboard cần xử lý overlap.
- Sau rollback, xác minh application, Collector và backend cho cả traces, metrics và logs.
- Không xóa queue/checkpoint hoặc restart lặp lại khi chưa hiểu trạng thái dữ liệu.
- Cập nhật compatibility matrix và rollback runbook bằng bằng chứng của incident vừa xử lý.
