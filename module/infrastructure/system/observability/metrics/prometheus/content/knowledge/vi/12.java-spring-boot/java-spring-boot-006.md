# Đọc metric JVM, bộ nhớ, GC, luồng và tiến trình

## 1. Tại sao cần đọc đúng metric JVM của ứng dụng Spring Boot?

Trong chương **Java và Spring Boot** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bạn đã có ứng dụng chạy trên JVM và muốn biết: bộ nhớ heap còn đủ không, Garbage Collector (GC) có gây gián đoạn, số luồng có tăng bất thường, CPU tiến trình có bị bão hòa và liệu container đang thiếu tài nguyên hay không. **Micrometer** cùng **Spring Boot Actuator** giúp ứng dụng công bố các đại lượng này để **Prometheus** scrape và lưu chuỗi thời gian. Từ đó, bạn dùng **PromQL**, recording/alerting rules và Grafana để theo dõi và xử lý sự cố.

Nhưng tên metric xuất hiện không đồng nghĩa với việc phép đo đã được hiểu đúng. Ba ví dụ:

- `jvm_memory_used_bytes` tăng mạnh trong vài phút **có thể là chu kỳ cấp phát bình thường** trước GC, chưa chứng minh memory leak.
- `jvm_gc_pause_seconds_sum` là tổng thời gian pause tích lũy; **không thể đọc trực tiếp như số giây pause “hiện tại”**.
- `process_cpu_usage` và `rate(process_cpu_time_seconds_total[5m])` biểu diễn CPU theo **các quy ước khác nhau**; chỉ nhìn số 0,7 rồi gắn nhãn “70% CPU limit” là thiếu cơ sở.

**Thông điệp trung tâm:** phải biết **meter đo cái gì, đơn vị nào, nhãn nào, thuộc JVM/process/container nào, kiểu Counter hay Gauge và có điều kiện hỗ trợ gì** trước khi biến nó thành dashboard hoặc ngưỡng cảnh báo.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xuất metrics từ Spring Boot Actuator bằng Micrometer Prometheus registry và scrape đúng endpoint.
2. Phân biệt **JVM meter name** và **Prometheus metric name** sau chuẩn hóa.
3. Đọc đúng các vùng **heap, non-heap, memory pools, committed, max, RSS/working set**.
4. Tính GC pause frequency, average pause và đánh giá xu hướng memory after GC, không suy diễn p95 khi thiếu histogram buckets.
5. Quan sát thread live/daemon/peak, thread states và giới hạn khi phân tích thread pool hay virtual threads.
6. Phân biệt CPU usage của JVM process, số CPU time tích lũy, uptime và số liệu của host/container.
7. Xây dựng PromQL, recording/alerting rules, dashboard và runbook theo quy tắc nhãn, cardinality và no-data.

## 2. Kiến trúc đường đi của metric

```mermaid
flowchart LR
    JVM["JVM: MemoryMXBean<br/>GC MXBeans, Threads, OS MXBean"] --> M["Micrometer MeterRegistry<br/>JVM + system binders"]
    M --> A["Spring Boot Actuator<br/>/actuator/prometheus"]
    A -->|"HTTP scrape"| P["Prometheus<br/>TSDB"]
    P --> Q["PromQL / recording rules"]
    Q --> G["Grafana"]
    P --> R["Alerting rules"]
    R --> AM["Alertmanager"]
    C["Container / cgroup metrics<br/>cAdvisor / kubelet"] --> P
    N["Host metrics<br/>node_exporter"] --> P
```

Spring Boot tự cấu hình nhiều **Micrometer meter binders** nếu các dependency thích hợp có trên classpath, trong đó có JVM memory, GC, thread, class loader, process/system. Registry Prometheus chuyển dữ liệu của các meters này sang định dạng có thể scrape.

### Ba cách nhìn cùng một đại lượng

| Vị trí | Tên ví dụ | Ý nghĩa |
| --- | --- | --- |
| Micrometer meter | `jvm.memory.used` | Tên meter trong application/Actuator; dấu chấm và đơn vị theo mô hình Micrometer |
| Prometheus exposition | `jvm_memory_used_bytes{area="heap",id="G1 Old Gen"}` | Series sau khi registry chuẩn hóa tên, gắn suffix đơn vị và labels |
| PromQL/Grafana | `sum by(job,instance)(jvm_memory_used_bytes{area="heap"})` | Biểu thức tổng hợp nhiều memory pools theo từng target |

**Không** truy vấn `jvm.memory.used` trong PromQL rồi kết luận metric thiếu. Ngược lại, khi truy cập `/actuator/metrics/jvm.memory.used`, phải dùng **tên meter Micrometer**, không phải tên `jvm_memory_used_bytes` đã chuẩn hóa cho Prometheus.

Các metric families và label keys có thể khác theo phiên bản Spring Boot, Micrometer, JDK, kiểu GC và meter filters. Trong tài liệu này, các tên Prometheus là những tên **thường gặp khi dùng conventions mặc định**, không phải lời hứa mọi hệ thống đều có đủ mọi series.

## 3. Lab: bật Actuator và Prometheus registry cho Spring Boot

### 3.1. Điều kiện chuẩn bị

- JDK và build tool Maven hoặc Gradle tương thích với **phiên bản Spring Boot được chọn**.
- Một ứng dụng Spring Boot có Spring Web hoặc ứng dụng khác hỗ trợ HTTP Actuator.
- Docker/Prometheus hoặc Prometheus server đã có quyền truy cập đến application.
- Quyền thay đổi cấu hình tại **môi trường lab**, không công bố management endpoint ra Internet.

Để bài có tính tái lập, có thể tạo một ứng dụng bằng **Spring Initializr** (https://start.spring.io/) với Java, build tool phù hợp, phiên bản Spring Boot **được tổ chức hỗ trợ** và các dependency: **Spring Web**, **Spring Boot Actuator**, **Prometheus**. Lựa chọn phiên bản được kiểm chứng trước khi chạy thay vì sao chép một số version “latest” không rõ tại thời điểm đọc.

Nếu đã có ứng dụng, chỉ cần bổ sung các dependencies thiếu. Với Maven:

```xml
<!-- Đặt trong <dependencies> của pom.xml Spring Boot hiện có. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Với Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Các đoạn trên là **phần bổ sung cho dự án Boot đã cấu hình BOM/dependency management**, không phải một `pom.xml`/`build.gradle` độc lập hoàn chỉnh. Dùng hệ thống quản lý phiên bản dependency của Spring Boot để tránh trộn những bản Micrometer không tương thích.

### 3.2. Cấu hình Actuator endpoint

Tạo hoặc sửa `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: orders-api
```

Ở đây:

- `health` dùng để kiểm tra trạng thái ứng dụng, không thay thế metrics.
- `metrics` giúp **chẩn đoán meter names và tags** bằng JSON.
- `prometheus` là **endpoint dành cho Prometheus scrape**, thường ở `/actuator/prometheus`.
- `application: orders-api` là **common tag** để nhận diện ứng dụng trong các series. Nó phải có giá trị ổn định giữa các replicas, không lấy từ request ID hoặc UUID tự sinh mỗi lần scrape.

Không cần viết code thủ công để kích hoạt các JVM binders thông dụng khi Spring Boot đã tự cấu hình chúng. Tuy nhiên, một số meter có thể không xuất hiện vì runtime/OS không cung cấp thuộc tính tương ứng, tính năng bị tắt, hoặc quá trình chưa phát sinh sự kiện cần đo.

**Bảo mật:** cấu hình exposure trên chỉ phù hợp khi mạng/ứng dụng có kiểm soát truy cập. Nếu tích hợp Spring Security, quyền truy cập còn phụ thuộc SecurityFilterChain, phiên bản Boot và cấu hình tổ chức. Production nên giới hạn endpoint management qua network policy, TLS, authentication hoặc management port riêng; không mở `metrics` và `prometheus` công khai chỉ để dashboard dễ kết nối.

### 3.3. Chạy ứng dụng và kiểm tra endpoint

Với Maven wrapper do Spring Initializr tạo:

```bash
./mvnw spring-boot:run
```

Với Gradle wrapper:

```bash
./gradlew bootRun
```

Từ host nơi port 8080 được phép truy cập:

```bash
curl -fsS http://127.0.0.1:8080/actuator/health
curl -fsS http://127.0.0.1:8080/actuator/metrics
curl -fsS http://127.0.0.1:8080/actuator/prometheus
```

Nếu ứng dụng dùng `server.port` hoặc `management.server.port` khác, cần điều chỉnh URL. Không mặc định cổng 8080 ở mọi dịch vụ. Nếu nhận `404`, kiểm tra registry Prometheus có trên classpath và endpoint đã được exposure; nếu nhận `401/403`, kiểm tra SecurityFilterChain; nếu nhận lỗi kết nối, kiểm tra process, port và network.

## 4. Đọc Actuator metrics và Prometheus exposition khác nhau thế nào?

### 4.1. Khám phá meter names bằng Actuator

```bash
# Danh mục meter names theo conventions Micrometer.
curl -fsS 'http://127.0.0.1:8080/actuator/metrics'

# Chi tiết jvm.memory.used, bao gồm availableTags.
curl -fsS 'http://127.0.0.1:8080/actuator/metrics/jvm.memory.used'

# Chỉ xem memory heap. Dùng URL encoding nếu shell có ký tự đặc biệt.
curl -fsS 'http://127.0.0.1:8080/actuator/metrics/jvm.memory.used?tag=area:heap'
```

Một response JSON chi tiết có thể có `measurements` và `availableTags`. Endpoint này hữu ích khi cần xác định một meter **đang tồn tại** với những tags nào. Nó là công cụ chẩn đoán, **không** phải backend để Prometheus scrape trong production.

Khi một tên meter có nhiều tag combinations, response `/actuator/metrics/jvm.memory.used` có thể tổng hợp các measurements phù hợp bộ lọc, không cho thấy toàn bộ series theo cách Prometheus thể hiện. Dùng `tag=area:heap` hoặc `tag=id:...` để khoanh vùng và đối chiếu exposition.

### 4.2. Exposition dùng tên Prometheus

```text
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{application="orders-api",area="heap",id="G1 Old Gen"} 6.0e+07
jvm_memory_used_bytes{application="orders-api",area="nonheap",id="Metaspace"} 5.0e+07
```

Đây là dữ liệu **minh họa**, không phải output chắc chắn của GC/JDK bạn đang chạy. Tên pool `G1 Old Gen` chỉ là ví dụ khi JVM dùng G1; nếu dùng ZGC, Shenandoah hoặc GC khác, tên `id` và số pools có thể khác.

Khi trong Prometheus có target labels `job`, `instance`, `service`, `env` được gắn từ scrape/discovery, series cuối cùng có thể chứa **nhiều nhãn hơn** so với exposition HTTP ban đầu. Hãy nhìn nhãn sau ingest khi thiết kế query.

## 5. Scrape ứng dụng Spring Boot từ Prometheus

Ví dụ `prometheus.yml` khi Prometheus và Spring Boot chạy **cùng máy host**, không bị tách vào các container khác nhau:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: spring-jvm
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets: ["127.0.0.1:8080"]
        labels:
          service: orders-api
          env: lab
```

Nếu Prometheus chạy **bên trong Docker container**, `127.0.0.1` của nó là **chính container Prometheus**, không phải host chạy Spring Boot. Khi hai service cùng một Docker Compose network, target thường là `orders-api:8080` (tên service + port nội bộ); nếu Spring Boot trên host, cần một đường truy cập host được Docker/platform hỗ trợ. Đừng sửa path `/actuator/prometheus` thành `/actuator/metrics`: chúng có mục đích/định dạng khác.

Trước khi nạp một file cấu hình mới, kiểm tra bằng `promtool check config prometheus.yml` ở môi trường có file đó, sau đó reload/restart theo quy trình; đối với hệ thống đã chạy không tự áp dụng file mới chỉ vì nó được chỉnh trên disk.

Kiểm tra PromQL:

```promql
up{job="spring-jvm"}
```

```promql
jvm_memory_used_bytes{job="spring-jvm",area="heap"}
```

```promql
jvm_threads_live_threads{job="spring-jvm"}
```

Sau khi scrape thành công, `up=1`. Nhưng `up=1` chỉ chứng minh endpoint được scrape thành công; **không** chứng minh mọi metric GC, thread hay process đều xuất hiện đúng và đủ nhãn.

## 6. Bản đồ các nhóm metric JVM, luồng và tiến trình

| Nhóm | Tên Prometheus thường gặp | Kiểu | Đơn vị và cách đọc |
| --- | --- | --- | --- |
| Heap/non-heap | `jvm_memory_used_bytes` | Gauge | Byte đang dùng, theo `area` và `id` |
| Bộ nhớ đã cấp cho JVM | `jvm_memory_committed_bytes` | Gauge | Byte committed theo pool |
| Giới hạn của memory pool | `jvm_memory_max_bytes` | Gauge | Max byte; có thể **-1** khi không xác định |
| Memory sau GC | `jvm_memory_used_after_last_gc_bytes` | Gauge | Byte sau GC được quan sát, có thể chỉ một số pools |
| Buffer pools | `jvm_buffer_memory_used_bytes` | Gauge | Byte trong direct/mapped buffer pools nếu được hỗ trợ |
| Buffer capacity | `jvm_buffer_total_capacity_bytes` | Gauge | Tổng capacity theo buffer pool |
| GC pause | `jvm_gc_pause_seconds_count` | Counter | Số GC pauses được ghi nhận |
| GC pause | `jvm_gc_pause_seconds_sum` | Counter | Tổng thời gian các pauses, giây |
| GC allocation | `jvm_gc_memory_allocated_bytes_total` | Counter | Ước lượng byte được cấp phát giữa các lần GC, khi binder hỗ trợ |
| GC promotion | `jvm_gc_memory_promoted_bytes_total` | Counter | Ước lượng byte promoted trong GC |
| Live data / max data | `jvm_gc_live_data_size_bytes`, `jvm_gc_max_data_size_bytes` | Gauge | Dữ liệu sống sau GC và max liên quan, có thể thiếu |
| Threads | `jvm_threads_live_threads` | Gauge | Số threads còn sống |
| Thread states | `jvm_threads_states_threads` | Gauge | Số threads theo `state` |
| Daemon/peak threads | `jvm_threads_daemon_threads`, `jvm_threads_peak_threads` | Gauge | Số daemon threads và số thread đỉnh kể từ khi JVM chạy/được reset |
| Class loading | `jvm_classes_loaded_classes` | Gauge | Số classes hiện đang loaded |
| Classes unloaded | `jvm_classes_unloaded_classes_total` | Counter | Số classes unloaded tích lũy |
| CPU process | `process_cpu_usage` | Gauge | Mức CPU usage chuẩn hóa do JVM/OS bean báo cáo |
| CPU time process | `process_cpu_time_seconds_total` | Counter | CPU time tiến trình tích lũy, giây, nếu runtime hỗ trợ |
| CPU hệ thống | `system_cpu_usage` | Gauge | Mức CPU usage hệ thống theo góc nhìn JVM/OS |
| Số CPU được báo | `system_cpu_count` | Gauge | Số processor được runtime nhìn thấy |
| Tuổi tiến trình | `process_uptime_seconds` | Gauge | Thời gian process đã chạy, giây |
| Mốc start process | `process_start_time_seconds` | Gauge | Unix timestamp của thời điểm bắt đầu |

Danh sách phản ánh những **meter phổ biến**, không phải hợp đồng bắt buộc cho mọi version. Một số binders, meter conventions hoặc cấu hình mới có thể thay names/tags. Sự vắng mặt của một family cần được chẩn đoán tại nguồn trước khi viết truy vấn `or vector(0)`.

## 7. Bộ nhớ JVM: phân biệt heap, non-heap và memory pools

### Heap là gì?

**Heap** chứa nhiều đối tượng Java được quản lý bởi GC. Trong nhiều cấu hình thế hệ, có các vùng như Eden, Survivor và Old Generation, nhưng tên và cách chia phụ thuộc GC/JDK. Không phải JVM nào cũng có cấu trúc pool `G1 Eden Space`, `G1 Survivor Space`, `G1 Old Gen`.

**Non-heap** gồm các vùng JVM khác như Metaspace, Code Cache và các memory pools ngoài heap tùy runtime. Ngoài ra tiến trình còn có bộ nhớ **native**, thread stacks, direct buffers, mapped memory và một số vùng không thể suy ra chỉ từ `jvm_memory_used_bytes`.

### Bộ ba Used – Committed – Max

| Meter | Diễn giải | Không nên diễn giải thành |
| --- | --- | --- |
| `jvm.memory.used` | Bộ nhớ đang được sử dụng trong pool | Tổng resident memory (RSS) toàn process |
| `jvm.memory.committed` | Bộ nhớ JVM đã đảm bảo sẵn có cho pool | Dung lượng đĩa hoặc lượng RAM vật lý đã chiếm chính xác |
| `jvm.memory.max` | Kích thước tối đa có thể được JVM báo cáo cho pool | Luôn là giá trị hữu hạn hoặc luôn bằng `-Xmx` |

Một pool có thể có `max=-1`: nghĩa là **giá trị tối đa không được xác định** cho pool đó. Các giá trị max của các pools cũng không nhất thiết cộng lại thành chính xác heap max do collector có thể dịch chuyển dung lượng giữa các generations. Nếu tính tỷ lệ sử dụng/max từ nhiều pools, bắt buộc kiểm tra semantics và các giá trị không xác định trước.

### PromQL đọc từng pool

```promql
# Series theo pool, gồm nhãn area/id.
jvm_memory_used_bytes{job="spring-jvm"}
```

```promql
# Chỉ các memory pools thuộc heap.
jvm_memory_used_bytes{job="spring-jvm",area="heap"}
```

```promql
# Chỉ non-heap, ví dụ Metaspace/Code Cache theo JDK cụ thể.
jvm_memory_used_bytes{job="spring-jvm",area="nonheap"}
```

```promql
# Mỗi JVM target: tổng heap used trên các pools đang được xuất.
sum by (job, instance, application) (
  jvm_memory_used_bytes{job="spring-jvm",area="heap"}
)
```

```promql
# So sánh memory đã được committed theo cùng nhóm.
sum by (job, instance, application) (
  jvm_memory_committed_bytes{job="spring-jvm",area="heap"}
)
```

**Điều kiện cần kiểm tra:** mỗi series `area="heap"` ứng với memory pool phù hợp, không bị duplicate scrape jobs hoặc gắn nhãn `id` sai. Trong một JVM thông thường, tổng used theo pools heap hữu ích để quan sát xu hướng, nhưng không nên cộng các metrics cấp JVM với pool-level metrics nếu chúng là hai phép đo bao hàm nhau.

### Tỷ lệ heap used/committed khác used/max

\[
\text{heap used / committed}
=
\frac{\sum \text{used pool bytes}}{\sum \text{committed pool bytes}}
\]

```promql
sum by (job, instance, application) (
  jvm_memory_used_bytes{job="spring-jvm",area="heap"}
)
/
sum by (job, instance, application) (
  jvm_memory_committed_bytes{job="spring-jvm",area="heap"} > 0
)
```

Tỷ số này so used với **committed hiện có**, không phải heap max. Một JVM đang mở rộng committed heap có thể có tỷ lệ lớn nhưng vẫn còn khả năng tăng; ngược lại một tỷ số thấp không chứng minh container không có memory pressure. Nếu mẫu số rỗng hoặc bằng 0, kết quả không có ý nghĩa; cần kiểm tra trực tiếp values và labels.

**Không lấy `sum(jvm_memory_max_bytes{area="heap"})` làm mẫu số mặc định** rồi viết alert 90% cho mọi collector: có pool báo `-1` hoặc max phụ thuộc phân chia vùng. Muốn tỷ lệ theo **giới hạn heap JVM chính thức**, cần chọn nguồn giới hạn phù hợp (JMX HeapMemoryUsage.max hoặc cấu hình runtime) và kiểm tra nó là hữu hạn; với memory limit container lại là bài toán khác.

## 8. Điều tra heap tăng: allocation churn hay memory leak?

Một chu kỳ bình thường:

```text
Tạo objects liên tục
      |
Heap used tăng (đôi khi tăng nhanh)
      |
GC thu hồi objects không còn tham chiếu
      |
Heap used giảm
      |
Lặp lại với biên độ/nhịp tùy workload và collector
```

Không kết luận memory leak từ việc `jvm_memory_used_bytes` tăng trong một cửa sổ ngắn. Hãy phân tích:

1. **Xu hướng nhiều chu kỳ GC**: mức used **sau GC** có tăng qua nhiều lần GC trong điều kiện tải tương đương không?
2. **Old/live data**: nếu collector cung cấp `jvm_gc_live_data_size_bytes` hoặc pool-level `jvm_memory_used_after_last_gc_bytes`, xem xu hướng phần còn sống.
3. **Throughput và allocation rate**: tải request tăng có thể giải thích allocation rate tăng.
4. **GC behavior**: GC hoạt động thường xuyên hơn, pause tăng, heap headroom giảm?
5. **Container memory và OOM**: một process có thể tăng native memory trong khi heap không tăng tương ứng.
6. **Bằng chứng ở cấp ứng dụng**: heap dump, allocation profiler, thread leak, cache, static maps, retained references khi được phép.

### Sau lần GC gần nhất

Một số phiên bản Micrometer cung cấp:

```promql
jvm_memory_used_after_last_gc_bytes{job="spring-jvm",area="heap"}
```

Không mặc định mọi pool đều báo “used after last GC” hoặc mỗi dòng đều được cập nhật sau mọi loại GC. Collector khác nhau có thể không hỗ trợ các beans phù hợp; kiểm tra timestamp, pool ID và nhịp cập nhật. Không dùng một giá trị đã lâu không cập nhật để kết luận memory leak đã biến mất.

### Giá trị thực tế khi đọc memory pool

| Dạng biểu đồ | Cách giải thích hợp lý | Điều cần xác minh thêm |
| --- | --- | --- |
| Heap used tăng rồi giảm thành răng cưa | Allocation + GC thu hồi bình thường | GC pause count/rate, latency |
| Heap sau GC tăng liên tục qua nhiều giờ | Có thể tích lũy live objects/cache | Workload, heap max, profiler/dump |
| Non-heap Metaspace tăng sau deploy | Class loading, proxies/dynamic class generation | Class count, plugin/classloader churn |
| Heap ổn nhưng container OOMKilled | Có thể do native memory, direct buffers, thread stacks, page cache hoặc giới hạn container | Kubelet/container events, RSS/cgroup stats |
| Heap used gần max ở một pool | Có thể là cách pool được phân vùng, max sentinel/GC tự điều chỉnh | Tổng heap, collector, pool semantics |

## 9. Garbage Collection: đọc duration, count và tốc độ sự kiện

GC nhằm quản lý memory; **GC xảy ra không tự nó là một sự cố**. Vấn đề thường nằm ở pause ảnh hưởng latency, lượng CPU dành cho collector, hoặc không thu hồi đủ bộ nhớ dưới tải.

Micrometer `JvmGcMetrics` có thể phát một Timer có tên meter `jvm.gc.pause`. Khi xuất qua Prometheus, các series thường gặp:

```text
# Trích đoạn minh họa: labels và values thay đổi theo GC/JDK/phiên bản.
jvm_gc_pause_seconds_count{action="end of minor GC",cause="G1 Evacuation Pause"} 42
jvm_gc_pause_seconds_sum{action="end of minor GC",cause="G1 Evacuation Pause"} 0.85
```

Với `Timer`:

- `_count` là **số lần pause được ghi nhận** đến thời điểm đo (Counter).
- `_sum` là **tổng thời gian các pause đã ghi nhận**, đơn vị giây (Counter).
- `_max` có thể xuất tùy loại registry/convention, thường phản ánh max của time window hay đặc tính meter, **không** nên lấy làm max tuyệt đối của cả thời gian chạy khi chưa biết cách registry tính.
- `_bucket` **không được bảo đảm có theo mặc định**. Chỉ dùng `histogram_quantile` khi endpoint thực sự có histogram buckets phù hợp.

### Tần suất GC pauses

```promql
# Lần pause/giây, theo từng combination nhãn action/cause.
rate(jvm_gc_pause_seconds_count{job="spring-jvm"}[5m])
```

```promql
# Số pauses mỗi phút trên từng JVM.
60 * sum by (job, instance, application) (
  rate(jvm_gc_pause_seconds_count{job="spring-jvm"}[5m])
)
```

Số pause/giây không bằng tổng số GC events của mọi loại collector. Một số GC phases concurrent hoặc các loại events có cách instrument khác. Cần xem `action` và `cause`, đồng thời so các metrics của JDK/JFR khi cần phân tích collector sâu hơn.

### Tổng thời gian pause trên mỗi giây đồng hồ

```promql
sum by (job, instance, application) (
  rate(jvm_gc_pause_seconds_sum{job="spring-jvm"}[5m])
)
```

Đơn vị của kết quả là **seconds of recorded pause per second** trong cửa sổ. Một giá trị 0,02 có thể được hiểu là khoảng 0,02 giây pause ghi nhận trên mỗi giây đồng hồ (xấp xỉ 2% quỹ thời gian) nếu các events không bị đếm chồng và semantics Timer phù hợp. Với concurrent GC hoặc các event overlap, không tự quy đổi một cách tuyệt đối thành “2% ứng dụng bị dừng hoàn toàn”.

### Average pause duration

\[
\text{Average pause (s)} =
\frac{\text{rate}(jvm\_gc\_pause\_seconds\_sum[5m])}
{\text{rate}(jvm\_gc\_pause\_seconds\_count[5m])}
\]

```promql
sum by (job, instance, application) (
  rate(jvm_gc_pause_seconds_sum{job="spring-jvm"}[5m])
)
/
sum by (job, instance, application) (
  rate(jvm_gc_pause_seconds_count{job="spring-jvm"}[5m])
)
```

Đây là **average của các pause đã xảy ra**, không phải p95/p99. Nếu cửa sổ không có GC event, mẫu số bằng 0 thì phép chia có thể tạo NaN/Inf hoặc không có giá trị hữu ích; dashboard nên hiển thị “không đủ sự kiện” thay vì coi đó là lỗi. Trước khi gửi vào SLO alert, cân nhắc lượng sự kiện tối thiểu và ảnh hưởng thực tế lên request latency.

**Tính `rate` trước rồi mới `sum`** để xử lý Counter reset độc lập giữa các instance. Sau đó mới lấy tỷ số. Không lấy `rate(sum(...[5m]))` vì sai kiểu range/aggregation và làm mất khả năng phát hiện reset từng instance.

## 10. GC pause p95: khi nào dùng `histogram_quantile`?

Một nhầm lẫn phổ biến là thấy `jvm_gc_pause_seconds_count` và `_sum` rồi giả định có thể tính p95. Hai đại lượng này **chỉ xác định số sự kiện và tổng duration**, không cho biết phân bố để tính quantile.

Chỉ khi endpoint **thực sự xuất classic histogram buckets**, ví dụ:

```text
jvm_gc_pause_seconds_bucket{le="0.01",action="...",cause="..."} ...
jvm_gc_pause_seconds_bucket{le="0.1",action="...",cause="..."} ...
jvm_gc_pause_seconds_bucket{le="+Inf",action="...",cause="..."} ...
```

bạn mới có thể viết:

```promql
histogram_quantile(
  0.95,
  sum by (job, instance, application, le) (
    rate(jvm_gc_pause_seconds_bucket{job="spring-jvm"}[5m])
  )
)
```

**Điều kiện bắt buộc:**

1. Series `_bucket` có tồn tại và cùng định nghĩa thời lượng, đơn vị giây.
2. Có nhãn `le` cho classic histogram và cần **giữ `le`** khi aggregation.
3. Các bộ histogram được gộp phải có bucket boundaries và semantics tương thích.
4. Có đủ mẫu/sự kiện trong cửa sổ, không dùng p95 của tập vài events để phán xét chắc chắn.
5. Cần phân biệt classic histogram với native histograms nếu dự án đang dùng kiểu mới; truy vấn và cấu hình xuất có thể khác.

Với Spring Boot/Micrometer, việc bật histogram/SLO buckets là **cấu hình bổ sung**, không nên giả định nó tự bật cho mọi `Timer`. Một cấu hình phân phối quá rộng có thể tăng số series, bucket cardinality và chi phí TSDB. Cần cân nhắc có thật sự cần quantile của GC pause hay chỉ cần count, average, max và quan sát bằng JFR.

**Không lấy average pause làm p95**, và không tính p95 toàn service bằng cách lấy trung bình p95 từng instance.

## 11. GC allocation, promotion và live data: đo áp lực thu gom

Một số binders có các metrics:

```promql
# Tốc độ allocation được ước lượng qua các lần GC, byte/s.
rate(jvm_gc_memory_allocated_bytes_total{job="spring-jvm"}[5m])
```

```promql
# Tốc độ promotion, byte/s.
rate(jvm_gc_memory_promoted_bytes_total{job="spring-jvm"}[5m])
```

```promql
# Live data size sau GC, nếu collector hỗ trợ.
jvm_gc_live_data_size_bytes{job="spring-jvm"}
```

```promql
# Max data size của GC pool, nếu có.
jvm_gc_max_data_size_bytes{job="spring-jvm"}
```

**Cẩn thận với semantics:**

- `jvm_gc_memory_allocated_bytes_total` là **ước lượng từ các sự kiện GC/binder**, không phải phép đo từng allocation instruction của ứng dụng theo thời gian thực. Nó có thể được cập nhật theo sự kiện và không có mẫu ở collector không hỗ trợ.
- Promotion cho biết dữ liệu di chuyển giữa các thế hệ trong mô hình generational; collector khác có thể không cung cấp cùng phép đo.
- Live data size sau GC có thể chỉ cập nhật sau một số loại GC. Nếu chưa có full/major GC liên quan, không nên suy luận từ giá trị 0 hoặc giá trị cũ.
- `jvm_gc_max_data_size_bytes` không phải một phép đo container memory limit và không mặc định bằng `-Xmx`.

### Một cách nhận diện áp lực memory

Nếu allocation rate tăng tương ứng với request rate trong khi used-after-GC giữ ổn định, đây có thể là hành vi bình thường của workload. Nếu live data/after-GC tăng theo thời gian, GC pause tăng và container tiến sát limit, cần xem xét retained objects, cache growth, memory pressure và thiết kế GC. Không chốt root cause chỉ từ một panel GC.

## 12. Thread metrics: live, daemon, peak và states

Java dùng threads cho HTTP server, executor pools, database workers, GC và các tác vụ nền. Micrometer JVM thread binder thường phát:

```promql
jvm_threads_live_threads{job="spring-jvm"}
```

```promql
jvm_threads_daemon_threads{job="spring-jvm"}
```

```promql
jvm_threads_peak_threads{job="spring-jvm"}
```

```promql
jvm_threads_states_threads{job="spring-jvm"}
```

**Ý nghĩa:**

| Metric | Cách đọc | Điều không thể kết luận trực tiếp |
| --- | --- | --- |
| Live threads | Số thread đang sống trong JVM | Số HTTP requests đang xử lý |
| Daemon threads | Số live daemon threads | Số luồng ứng dụng tự tạo |
| Peak threads | Đỉnh live threads từ mốc JVM/binder báo | Tổng số threads từng được tạo |
| States | Số threads theo Java thread state | CPU usage của mỗi thread hoặc thread đang bị deadlock |

**Thread state không đồng nghĩa nguyên nhân sự cố**:

- `RUNNABLE` trong Java có thể bao gồm threads sẵn sàng/chạy và một số hoạt động I/O native, không bảo đảm 100% đang chiếm CPU.
- `BLOCKED` biểu thị chờ lấy monitor lock, không phải tất cả dạng “bị chặn” của ứng dụng.
- `WAITING` và `TIMED_WAITING` thường bình thường đối với worker pools khi nhàn rỗi.
- Một số thread trạng thái `NEW`/`TERMINATED` có thể không hiện nếu chỉ đo live threads.

Nhãn `state` trong exposition thường được chuẩn hóa thành các chuỗi trạng thái, nhưng **không đoán giá trị nhãn** trước khi xem `jvm_threads_states_threads` thô trên hệ thống.

### Đọc số blocked threads khi nhãn đã được xác minh

Nếu dữ liệu thực tế có nhãn `state="blocked"`:

```promql
jvm_threads_states_threads{
  job="spring-jvm",
  state="blocked"
}
```

Khi tăng bất thường, kiểm tra `threaddump`, thread dump từ `jcmd Thread.print`, profiling và các locks có thể liên quan. **Không đặt alert cứ thấy 1 blocked thread là lỗi**: trạng thái có thể thoáng qua và hợp lệ. Đánh giá xu hướng nhiều lần scrape, bối cảnh load và latency request.

### Số thread tăng không nhất thiết là thread leak

Thread pools có thể scale theo tải, web server có thread pool cấu hình sẵn, scheduler có threads ngủ chờ, JVM có GC/compiler threads. Dấu hiệu đáng điều tra hơn là **live threads tăng bền vững, không giảm sau khi tải giảm**, đi kèm latency, memory hoặc OS thread count tăng và xác minh bằng thread dump.

## 13. Executor pools và virtual threads không tự suy ra từ JVM totals

`jvm_threads_live_threads` là **tổng về JVM threads theo binder**, không biết mỗi thread thuộc HTTP pool, scheduled executor hay một thư viện cụ thể. Khi muốn chẩn đoán starvation ở thread pool:

1. Dùng số threads live/states để phát hiện triệu chứng chung.
2. Instrument riêng executor bằng Micrometer executor binders hoặc Spring/actuator metrics được cấu hình.
3. Theo dõi `active`, `queued`, `pool.size`, `pool.max`/queue capacity theo **tên executor**.
4. Kiểm tra rejection, latency, timeout và backlog ở ứng dụng.

Tên metric executor tùy binder/framework nên phải đối chiếu với `/actuator/metrics` và `/actuator/prometheus` của ứng dụng. Đừng giả định mặc định Spring Boot tự instrument mọi executor bạn tạo bằng `new ThreadPoolExecutor(...)`.

### Java 21+ virtual threads

Virtual threads có mô hình khác platform threads. **Số platform threads live** không tự cho biết toàn bộ số virtual threads còn tồn tại hay đang chờ scheduler. Micrometer cung cấp hỗ trợ virtual-thread metrics qua dependency/binder riêng (ví dụ `micrometer-java21`), và một số scheduler metrics chỉ khả dụng trên các JDK mới cùng MXBean tương ứng.

Do đó:

- Không nhân `jvm_threads_live_threads` với một công thức để suy số virtual threads.
- Không mặc định các virtual-thread metrics xuất hiện chỉ vì runtime là Java 21.
- Kiểm tra dependency và binder được bật, phiên bản JDK và khả năng hỗ trợ.
- Nếu điều tra pinning, stalled carrier threads hoặc scheduling, kết hợp JFR, thread dumps và metrics chuyên biệt chứ không chỉ JVM thread gauges cơ bản.

## 14. Process metrics: CPU, uptime và giới hạn scope

JVM chạy dưới dạng **một OS process** (hoặc tập process tùy topology). Process metrics thường được lấy từ OS/JMX beans, có thể thiếu hoặc khác semantics giữa JDK, container và OS.

### 14.1. Process CPU usage

```promql
process_cpu_usage{job="spring-jvm"}
```

Đây thường là **tỷ lệ CPU usage đã chuẩn hóa** do runtime cung cấp, không phải CPU cores theo cách đo Counter. Nếu kết quả là 0,6, đừng lập tức gán “60% CPU limit container”: JVM có thể chuẩn hóa dựa trên **available processors** theo cgroup/JVM options/OS view. Phải kiểm tra JDK, MXBean và cách metrics được phát khi container có CPU quota.

Các metric liên quan:

```promql
system_cpu_usage{job="spring-jvm"}
```

```promql
system_cpu_count{job="spring-jvm"}
```

Số CPU count thường phản ánh góc nhìn của JVM/OS bean, có thể khác số lõi vật lý của host. Nếu nhiều JVM instances cùng báo system CPU, đó có thể là các phép đo **cùng một host/cgroup scope**, không nên sum rồi gọi là CPU toàn cluster.

### 14.2. Process CPU time Counter

Nếu JVM/OS hỗ trợ:

```promql
process_cpu_time_seconds_total{job="spring-jvm"}
```

```promql
# CPU-seconds/second ~ CPU cores được tiến trình tiêu thụ.
rate(process_cpu_time_seconds_total{job="spring-jvm"}[5m])
```

Khác với `process_cpu_usage` đã chuẩn hóa, `rate(process_cpu_time_seconds_total[5m])` có thể biểu diễn **số core tương đương**. Nếu process dùng 1,6 CPU core trung bình, kết quả khoảng 1,6. Để so với quota container hay CPU requests, cần nguồn limit riêng đã kiểm chứng, không gắn nhãn “%” ngay vào kết quả rate.

### 14.3. Uptime và start time

```promql
process_uptime_seconds{job="spring-jvm"}
```

```promql
process_start_time_seconds{job="spring-jvm"}
```

Uptime là số giây tiến trình đã chạy; start time thường là Unix timestamp. Khi ứng dụng restart, uptime có thể giảm về mức nhỏ và start timestamp đổi. Dùng hai metric này để giải thích **Counter reset, GC meter bắt đầu lại, classes loaded hay peak threads thay đổi**.

### Alert về restart cần thận trọng

```promql
# Minh họa kiểm tra có thay đổi mốc start trong một cửa sổ,
# chỉ hữu ích khi series liên tục tồn tại với nhãn target ổn định.
changes(process_start_time_seconds{job="spring-jvm"}[30m]) > 0
```

Khi rollout thay Pod/instance và nhãn `instance` đổi, một **series mới** được tạo thay vì timestamp cũ thay đổi trong cùng series; biểu thức trên có thể **không phát hiện mọi lần restart**. Với Kubernetes, dùng resource status/counters từ kube-state-metrics hoặc event stream để theo dõi container restart và đối chiếu với JVM uptime.

## 15. Class loading, Metaspace và direct buffers

Không phải mọi vấn đề “process memory tăng” đều là heap leak.

### Classes và Metaspace

```promql
jvm_classes_loaded_classes{job="spring-jvm"}
```

```promql
rate(jvm_classes_unloaded_classes_total{job="spring-jvm"}[5m])
```

```promql
# Chọn pool theo regex sau khi xác minh id thực tế.
jvm_memory_used_bytes{
  job="spring-jvm",
  area="nonheap",
  id=~".*Metaspace.*"
}
```

`jvm_classes_loaded_classes` là Gauge; `jvm_classes_unloaded_classes_total` là Counter. Nếu số classes loaded và Metaspace tăng liên tục, cân nhắc classloader retention, dynamic proxies, hot reload, plugin lifecycle; nhưng chỉ số classes tăng **không chứng minh** classloader leak. Một ứng dụng có thể lazy-load nhiều classes khi traffic/routes mới được gọi.

### Direct và mapped buffers

```promql
jvm_buffer_memory_used_bytes{job="spring-jvm"}
```

```promql
jvm_buffer_total_capacity_bytes{job="spring-jvm"}
```

```promql
jvm_buffer_count_buffers{job="spring-jvm"}
```

Với JDK hỗ trợ, `id` có thể phân biệt direct hoặc mapped buffer pools. Các phép đo này giúp điều tra native/off-heap memory, nhưng **không bao trùm mọi native allocation**, code cache, thread stacks hoặc allocator của thư viện JNI. Nếu container memory tăng mà heap ổn, đối chiếu cgroup metrics, container OOM events, native memory tracking (khi bật và được phép), OS process statistics và application profiling.

## 16. PromQL dashboard: một bộ panel tối thiểu nhưng có ngữ nghĩa

Một dashboard cho ứng dụng orders-api nên có các panel **theo từng JVM instance**, kèm thông tin application, service, environment và thời điểm deployment. Các biểu thức dưới đây giả định Prometheus có `job="spring-jvm"` và common tag `application` như lab.

| Panel | Truy vấn minh họa | Đơn vị / lưu ý |
| --- | --- | --- |
| Scrape health | `up{job="spring-jvm"}` | 0/1; không thay metric presence |
| Heap used | `sum by(job,instance,application)(jvm_memory_used_bytes{area="heap"})` | bytes; thêm job filter phù hợp |
| Heap committed | `sum by(job,instance,application)(jvm_memory_committed_bytes{area="heap"})` | bytes |
| Non-heap used | `sum by(job,instance,application)(jvm_memory_used_bytes{area="nonheap"})` | bytes |
| GC pauses / min | `60 * sum by(job,instance,application)(rate(jvm_gc_pause_seconds_count[5m]))` | pauses/min |
| GC pause time / s | `sum by(job,instance,application)(rate(jvm_gc_pause_seconds_sum[5m]))` | seconds/s |
| JVM live threads | `jvm_threads_live_threads{job="spring-jvm"}` | threads |
| Process CPU time rate | `rate(process_cpu_time_seconds_total{job="spring-jvm"}[5m])` | CPU cores, nếu metric có |
| Process uptime | `process_uptime_seconds{job="spring-jvm"}` | seconds |

**Đọc lại đúng query trước khi copy:** trong bảng, một số expressions rút gọn không có `job="spring-jvm"` bên trong metric selector. Khi dự án có nhiều jobs/registries, hãy đặt selector chính xác để tránh cộng cả dữ liệu từ hệ thống khác.

### Dạng query chi tiết cho từng instance

```promql
sum by (job, instance, application) (
  jvm_memory_used_bytes{job="spring-jvm",area="heap"}
)
```

```promql
sum by (job, instance, application) (
  jvm_memory_used_bytes{job="spring-jvm",area="nonheap"}
)
```

```promql
sum by (job, instance, application) (
  rate(jvm_gc_pause_seconds_sum{job="spring-jvm"}[5m])
)
```

```promql
sum by (job, instance, application) (
  jvm_threads_live_threads{job="spring-jvm"}
)
```

Nếu dùng Grafana variables, các filters phải dựa trên labels thực tế như `application`/`service`, `env`, `cluster`/`namespace`/`pod`. Không trộn `instance` của các jobs có scrape path khác nhau rồi giả định mỗi đường biểu diễn cùng một JVM.

### Ba quy tắc dashboard

1. **Đơn vị rõ ràng**: heap là byte/MiB, CPU time rate là cores, GC pause là giây, count là sự kiện.
2. **Không ẩn dữ liệu thiếu**: nếu metric không có, hiển thị no-data hoặc trạng thái không hỗ trợ; không ép 0 thành “ổn”.
3. **Đủ ngữ cảnh**: đặt request rate, error rate, p95 latency và deploy markers bên cạnh JVM metrics để đánh giá tác động người dùng.

## 17. Recording rules và alerting rules: ví dụ có giới hạn

### 17.1. Recording rule dùng lại

Tạo file `jvm.rules.yml` trong môi trường lab:

```yaml
groups:
  - name: spring-jvm-recordings
    interval: 30s
    rules:
      - record: app_jvm:heap_used_bytes
        expr: |
          sum by (job, instance, application, service, env) (
            jvm_memory_used_bytes{job="spring-jvm",area="heap"}
          )

      - record: app_jvm:gc_pause_seconds:rate5m
        expr: |
          sum by (job, instance, application, service, env) (
            rate(jvm_gc_pause_seconds_sum{job="spring-jvm"}[5m])
          )

      - record: app_jvm:gc_pause_events:rate5m
        expr: |
          sum by (job, instance, application, service, env) (
            rate(jvm_gc_pause_seconds_count{job="spring-jvm"}[5m])
          )
```

Chúng tạo các series mới **cấp instance**, không phải một aggregate toàn dịch vụ. Nếu bạn sum `jvm_memory_used_bytes` theo `service` mà bỏ `instance`, kết quả là **tổng heap của nhiều JVMs** và không còn thể hiện áp lực heap của từng process, dễ làm sai ngưỡng.

Recording rules cũng là một phần hợp đồng metric: tên, đơn vị và bộ nhãn output cần nhất quán qua các lần thay đổi Spring Boot/Micrometer.

### 17.2. Alert thiếu metrics dù scrape thành công

```yaml
groups:
  - name: spring-jvm-telemetry
    rules:
      - alert: SpringJvmScrapeDown
        expr: up{job="spring-jvm"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không scrape được Spring Boot JVM"

      - alert: SpringJvmMemoryMetricMissing
        expr: |
          (up{job="spring-jvm"} == 1)
          unless on (job, instance)
          jvm_memory_used_bytes{job="spring-jvm",area="heap"}
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Spring Boot target UP nhưng thiếu heap memory metric"
```

Rule `unless` chỉ phù hợp khi mỗi target Spring Boot **bắt buộc phải xuất ít nhất một heap metric**, và hai phía khớp `job`/`instance`. Nếu target scrape thành công nhưng instrument JVM bị disable hoặc endpoint khác loại application, alert có thể phản ánh vi phạm contract đúng như thiết kế; nếu job chứa nhiều loại targets, cần tách/selectors phù hợp.

### 17.3. Alert GC pause time cao

Một ví dụ **ngưỡng lab**:

```yaml
groups:
  - name: spring-jvm-gc
    rules:
      - alert: SpringJvmHighGcPauseFractionLab
        expr: |
          sum by (job, instance, application) (
            rate(jvm_gc_pause_seconds_sum{job="spring-jvm"}[5m])
          ) > 0.1
        for: 10m
        labels:
          severity: info
        annotations:
          summary: "GC pause time ghi nhận cao liên tục"
```

Giá trị `0.1` trong ví dụ tương ứng khoảng 0,1 giây GC pause được ghi nhận trên mỗi giây trong cửa sổ, **không phải chuẩn SLO production**. Cần xem kiểu GC, cách đo các phases, ảnh hưởng latency, traffic và điều kiện overload trước khi đặt severity.

### 17.4. Vì sao không viết alert “heap > 90%” bừa bãi?

Nếu denominator là `jvm_memory_max_bytes` pool có `-1` hoặc không đại diện max heap toàn JVM, ratio có thể sai. Nếu denominator là `jvm_memory_committed_bytes`, nó đo một câu hỏi khác. Nếu container có memory limit nhỏ hơn tổng nhu cầu native+heap, JVM có thể OOMKilled trước khi heap sử dụng đạt 90% `-Xmx`.

Một alert memory production tốt cần có **định nghĩa nguồn giới hạn hữu hạn và đúng phạm vi**, điều kiện kéo dài đủ lâu, kết hợp GC/live data và container OOM/restart signals. Với memory leak nghi ngờ, tăng bền vững **sau nhiều chu kỳ GC** thường hữu ích hơn một mẫu heap tức thời.

## 18. Lab có kiểm soát: quan sát GC, thread và process khi có tải nhẹ

### 18.1. Tạo endpoint demo nhỏ

Nếu dự án dùng Spring Web, thêm một controller trong package được Spring Boot quét component:

```java
package com.example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoController {

    @GetMapping("/demo/allocate")
    public String allocateSmallBuffer() {
        // Chỉ cấp phát khoảng 128 KiB trong một request.
        // Không giữ tham chiếu tĩnh, không cố ý tạo memory leak.
        byte[] payload = new byte[128 * 1024];
        int checksum = 0;
        for (int i = 0; i < payload.length; i += 4096) {
            payload[i] = (byte) (i & 0x7f);
            checksum += payload[i];
        }
        return "allocatedBytes=" + payload.length + ",checksum=" + checksum;
    }
}
```

Đoạn code là **ví dụ cho lab an toàn**, không khuyến khích tạo endpoint cấp phát tùy ý trong production. Lượng cấp phát được cố định và nhỏ; GC có thể xảy ra hoặc không tùy heap, collector và tần suất request. Đừng gọi `System.gc()` trong một vòng lặp để ép kết quả, và không thêm một endpoint không giới hạn allocation.

### 18.2. Chạy một số request giới hạn

Ở terminal thứ hai, khi application đã ready:

```bash
for i in 1 2 3 4 5 6 7 8 9 10; do
  curl -fsS 'http://127.0.0.1:8080/demo/allocate'
done
```

Nếu bạn dùng PowerShell, chạy các request bằng cú pháp vòng lặp tương ứng thay vì sao chép `for/do/done` của Bash.

Sau đó theo dõi Prometheus:

```promql
jvm_memory_used_bytes{job="spring-jvm",area="heap"}
```

```promql
jvm_gc_pause_seconds_count{job="spring-jvm"}
```

```promql
jvm_threads_live_threads{job="spring-jvm"}
```

```promql
process_uptime_seconds{job="spring-jvm"}
```

Kỳ vọng chắc chắn hơn là **các JVM/process meters đang xuất hiện** khi runtime hỗ trợ. Không bảo đảm 10 requests sẽ phát sinh GC event mới hoặc làm tăng số threads: JVM có thể đã có đủ heap/thread pool, JIT/compiler và runtime điều phối hoạt động độc lập.

### 18.3. Lab quan sát process restart

Trong môi trường lab có thể dừng ứng dụng bằng `Ctrl+C`, khởi chạy lại rồi so:

```promql
process_start_time_seconds{job="spring-jvm"}
```

```promql
process_uptime_seconds{job="spring-jvm"}
```

Nếu cùng target labels và scrape vẫn truy cập được, start time mới và uptime nhỏ hơn sẽ cho biết process mới đã chạy. Một khoảng `up=0` có thể xảy ra trong khi ứng dụng dừng; nếu target thay đổi `instance` thì series mới/series cũ cần đọc theo nhãn.

### 18.4. Không dùng GC lab để kết luận production tuning

Những request nhỏ và một JVM lab gần như rảnh không đại diện allocation profile, thread pool, heap sizing hoặc pause distribution của production. Muốn GC tuning, cần workload tương đương, đủ thời gian quan sát, GC logs/JFR, application latency và giới hạn container thật.

## 19. Java process và container: ba giới hạn bộ nhớ phải phân biệt

Một container chạy Java có thể có:

1. **JVM heap max** từ `-Xmx` hoặc ergonomic JVM options.
2. **Native/process memory** ngoài heap: direct buffers, Metaspace, code cache, thread stacks, JNI/native allocations.
3. **Container/cgroup memory limit** do Docker/Kubernetes áp đặt, ảnh hưởng tổng memory được tính cho cgroup.

`jvm_memory_used_bytes{area="heap"}` chỉ mô tả **heap**, không phải tổng container memory. Ngay cả khi heap còn khoảng trống, container vẫn có thể bị hệ điều hành/OOM killer kết thúc nếu memory của cgroup vượt limit.

### Sơ đồ phạm vi bộ nhớ

```mermaid
flowchart TD
    C["Container / cgroup memory accounting"] --> P["Java process"]
    C --> O["Page cache / các thành phần cgroup khác"]
    P --> H["Java heap<br/>jvm_memory_* area=heap"]
    P --> NH["Metaspace / Code Cache / native memory"]
    P --> T["Thread stacks"]
    P --> B["Direct/mapped buffers"]
    H --> GC["GC thu hồi Java objects"]
```

Khi điều tra “heap chỉ 60% nhưng Pod bị OOMKilled”, hãy kiểm tra:

- `container_memory_working_set_bytes` hoặc nguồn cgroup phù hợp trên kubelet/cAdvisor, **theo Pod/container đúng**.
- Kubernetes resource limit và termination reason (kube-state-metrics/API/events).
- Direct buffer / non-heap metrics, native memory tracking hoặc JFR khi có quyền.
- `-Xmx`, `-XX:MaxRAMPercentage`, giới hạn memory container và số lượng threads.
- Các sidecar trong Pod (nếu limit được áp ở cấp Pod/cgroup đặc thù) và nguồn đo memory phù hợp.

### CPU process và CPU container cũng không giống nhau hoàn toàn

`process_cpu_usage` mô tả **JVM process** theo beans mà Micrometer sử dụng. `container_cpu_usage_seconds_total` từ cAdvisor/kubelet mô tả **cgroup/container**. Chúng có thể khác do phạm vi, normalization, các process khác cùng cgroup, GC/compiler/native work và thời điểm scrape. Khi so sánh, phải chuẩn hóa đơn vị (ratio vs cores), nhãn và identity. Không cộng hai nguồn đo cùng CPU rồi gọi đó là tổng CPU của ứng dụng.

## 20. Nhãn, cardinality và tương thích qua phiên bản JVM/Micrometer

### Nhãn thường gặp

| Nhãn | Vai trò | Ghi chú |
| --- | --- | --- |
| `job` | Nhóm scrape Prometheus | Không đổi tùy tiện nếu dashboard/rules đang lọc |
| `instance` | Phân biệt target/replica | Có thể đổi khi Pod IP thay đổi |
| `application` | Common tag của Micrometer | Đặt tên ổn định, ví dụ `orders-api` |
| `service`, `env`, `cluster` | Nhãn do pipeline scrape gắn | Định nghĩa một nguồn sở hữu, chuẩn hóa giá trị |
| `area` | `heap` hoặc `nonheap` | Xuất hiện trên một số metric memory |
| `id` | Tên memory/buffer pool | Phụ thuộc GC/JDK, không xem là ID nghiệp vụ ổn định |
| `action`, `cause` | Phân nhóm GC pause | Tên/miền giá trị có thể khác theo GC |
| `state` | Java thread state | Chỉ dùng khi label thực sự có trên series |

**Tránh gắn giá trị request_id, user_id, session_id, trace_id hoặc error string** lên JVM metrics. Một metric process-level không cần nhãn từng request; các nhãn động có thể tăng cardinality và TSDB churn rất nhanh.

### Tác động khi chạy nhiều replicas

Giả sử có 40 instances ứng dụng, mỗi instance phát:

```text
30 memory pool series
10 GC pause series
15 thread + process + buffer series
------------------------------
55 series/instance × 40 instances = khoảng 2.200 series
```

Đây chỉ là **ước lượng minh họa**. Số thực tế phụ thuộc GC/JDK, labels, histogram buckets, GC event tags, meter filters và số series có xuất hiện. Nếu bật histogram GC pause với nhiều buckets, số series có thể tăng đáng kể. Nếu Micrometer common tag `version` thay đổi sau mỗi release, toàn bộ series của bản mới có nhãn khác, tăng churn và thay đổi selectors.

### Giữ tên và nghĩa metric qua nâng cấp

Khi nâng Spring Boot, Micrometer, Java hoặc đổi garbage collector:

1. So danh mục `/actuator/metrics` trước/sau.
2. So exposition `/actuator/prometheus`, bao gồm `TYPE`, tên metric, nhãn `area/id/action/cause/state` và sự hiện diện của `_bucket`.
3. Kiểm tra các recording/alerting rules có selectors gắn cứng `id="G1 Old Gen"` hay không.
4. Phân biệt metric mới **khác schema** với metric không còn được hỗ trợ do runtime/JDK.
5. Test query, no-data và cardinality trên nhiều JVM versions/GC algorithms trước production rollout.

Tránh giữ cùng một tên metric nhưng đổi ngữ nghĩa một cách lặng lẽ. Với dashboard cần tương thích lâu dài, ưu tiên các aggregate có ý nghĩa ổn định như `area="heap"` và có rule về giới hạn được xác nhận thay vì phụ thuộc vĩnh viễn vào một tên pool riêng của G1.

## 21. Runbook khi không thấy metric hoặc biểu đồ gây hiểu lầm

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `/actuator/prometheus` trả 404 | Thiếu registry dependency, endpoint chưa exposed, base path/port khác | Xem dependencies, `management.endpoints.web.exposure.include`, management port |
| HTTP 401/403 | SecurityFilterChain hoặc mạng bảo vệ management | Xác thực được phép, quyền scrape, TLS/auth |
| Prometheus target `DOWN` | Sai `metrics_path`, DNS/network/port/timeout | Trang Targets và `lastError` |
| `up=1` nhưng `jvm_memory_used_bytes` rỗng | JVM binder bị tắt, meter filter, query/labels sai | So raw endpoint và `/actuator/metrics/jvm.memory.used` |
| `jvm_memory_max_bytes` âm | Pool không có max xác định | Xem `area/id`, không dùng làm mẫu số ratio |
| Heap used tăng như răng cưa | Allocation/GC bình thường | So sau GC, pause count và workload |
| Heap ổn nhưng OOMKilled | Native memory/container limit | K8s events, cgroup memory, buffers, thread stacks |
| `jvm_gc_pause_seconds_count` không tăng | Không có GC mới trong cửa sổ, binder/collector khác | Xem raw metric, process uptime, GC logs/JFR |
| Không có `jvm_gc_pause_seconds_bucket` | Histogram chưa bật hoặc registry không xuất buckets | Không dùng `histogram_quantile`, cấu hình có kiểm soát |
| Avg GC pause hiển thị NaN | Chia cho `rate(count) = 0` | Kiểm tra sự kiện tối thiểu, xử lý no-events rõ ràng |
| `jvm_threads_live_threads` tăng liên tục | Tăng tải, pool scaling hoặc thread leak | Tải, states, thread dump/executor metrics |
| Thread BLOCKED có vài mẫu | Lock contention tạm thời hoặc có chủ đích | Xem thời gian kéo dài và latency |
| `process_cpu_usage` có vẻ “không khớp” cAdvisor | Scope/normalization/limits khác | So CPU time rate, cgroup quota, JDK container awareness |
| `process_uptime_seconds` reset | JVM restart | Xem start time, deploy markers, container restarts |
| Query theo `id="G1 Old Gen"` rỗng sau đổi GC | Pool names thay đổi | Query raw `id`, review GC/JDK |
| Grafana “No data” sau nâng Micrometer | Metric name/tag conventions đổi hoặc job labels thay | Exposition diff, raw selector, config/relabel |
| TSDB series tăng mạnh | Histograms, common tags động, duplicate scrape | `count by(__name__)`, target count, scrape samples |

### Trình tự chẩn đoán theo tầng

**Bước 1 — Process và config:** ứng dụng có chạy, Spring Boot version/Actuator/registry dependencies đúng không?

**Bước 2 — HTTP:** `/actuator/health`, `/actuator/metrics` và `/actuator/prometheus` có trả dữ liệu hợp lệ? Security/management port được cấu hình đúng?

**Bước 3 — Scrape:** `up{job="spring-jvm"}`, `scrapeUrl`, nhãn `job/instance`, lỗi scrape và relabeling có đúng?

**Bước 4 — Metric presence:** xem **raw** `jvm_memory_used_bytes`, `jvm_gc_pause_seconds_count`, `jvm_threads_live_threads` và `process_cpu_usage` trước khi dùng aggregate/labels hẹp.

**Bước 5 — Semantics:** xác nhận area/id của memory, GC collector, event count/sum/buckets, thread state labels, đơn vị CPU.

**Bước 6 — Container:** nếu JVM metrics không giải thích OOM/CPU, đối chiếu cgroup, runtime, kubelet/cAdvisor, host và resource limits.

**Bước 7 — Người dùng:** đối chiếu latency, error ratio, throughput và deployment timeline. Một metric bất thường không tự chứng minh SLO bị vi phạm.

**Bước 8 — Khắc phục và regression:** sửa config/instrumentation, kiểm tra lại PromQL/alerts/Grafana, lưu bài test kiểm tra sự hiện diện và nhãn của JVM metrics.

## 22. Bài tập thực hành có đáp án gợi ý

### Bài 1 — Meter name hay Prometheus name?

Bạn muốn xem heap used trong Actuator và Prometheus. Hai tên nào phù hợp?

**Đáp án:** dùng `/actuator/metrics/jvm.memory.used?tag=area:heap` với Actuator; dùng `jvm_memory_used_bytes{area="heap"}` tại Prometheus. Không hoán đổi dấu chấm và dấu gạch dưới/đơn vị giữa hai API.

### Bài 2 — Used, committed và max

Một memory pool báo `used=100 MiB`, `committed=128 MiB`, `max=-1`. Có thể kết luận pool đang dùng bao nhiêu phần trăm max?

**Đáp án:** không tính được tỷ lệ max hữu hạn vì `max=-1` nghĩa là không xác định. Có thể tính used/committed = 100/128 ≈ 78,1%, nhưng đây **không phải phần trăm heap max**, càng không phải phần trăm container memory limit.

### Bài 3 — Tính average GC pause

Trong 5 phút, `increase(jvm_gc_pause_seconds_count[5m])` là 20 và `increase(jvm_gc_pause_seconds_sum[5m])` là 0,6 giây (cùng tập nhãn sau aggregate). Average pause?

**Đáp án:** 0,6 / 20 = 0,03 giây = 30 ms/event. Không thể suy ra p95/p99 từ hai giá trị này; cần histogram buckets hoặc nguồn phân bố chuyên biệt.

### Bài 4 — GC pause rate vs GC frequency

Hai JVM cùng có 10 pauses/phút. JVM A tổng pause 0,1 giây/phút; JVM B tổng pause 8 giây/phút. Hệ thống nào có áp lực latency cao hơn?

**Đáp án:** JVM B có tổng thời gian pause cao hơn rõ rệt, nhưng vẫn cần so độ lớn từng pause, collector semantics, request latency và ảnh hưởng SLO. Chỉ đếm số GC events bỏ qua duration có thể gây hiểu nhầm.

### Bài 5 — CPU process và CPU cores

Một PromQL trả:

```promql
rate(process_cpu_time_seconds_total{job="spring-jvm"}[5m]) = 1.5
```

Có nghĩa process đang dùng “150% CPU limit”?

**Đáp án:** không. Đây là khoảng **1,5 CPU cores**. Muốn tính so quota, cần limit cores hữu hạn và đúng process/container, sau đó chia 1,5 cho limit; không nhầm với `process_cpu_usage`.

### Bài 6 — Thread states

`jvm_threads_states_threads{state="waiting"}` tăng nhưng p95 request không đổi, CPU thấp. Có nên kết luận deadlock?

**Đáp án:** không. Worker pool nhàn rỗi cũng có thể ở WAITING. Cần thread dump, lock/deadlock detection, executor queue và tình trạng ứng dụng. Số threads theo state là dấu hiệu, không phải chẩn đoán cuối cùng.

### Bài 7 — Heap tốt nhưng container OOM

Heap used ~55% mức heap max đã xác nhận, nhưng Kubernetes báo `OOMKilled`. Hãy đề xuất tối thiểu bốn hướng điều tra.

**Đáp án:** (1) xác minh resource memory limit cgroup, (2) native/off-heap, direct buffers, Metaspace, (3) thread stacks/number of threads, (4) page cache/other processes theo đúng cgroup, (5) container events/OS logs và điều kiện spike giữa các lần scrape, (6) JVM heap sizing/`-XX:MaxRAMPercentage`.

### Bài 8 — Không có histogram buckets

Application chỉ phát `jvm_gc_pause_seconds_count` và `_sum`. Một người đề xuất:

```promql
histogram_quantile(0.99, rate(jvm_gc_pause_seconds_sum[5m]))
```

**Đáp án:** sai: `histogram_quantile` cần phân bố histogram (classic buckets có `le` hoặc native histogram phù hợp). `_sum` đơn lẻ không cho p99. Có thể tính average pause từ `_sum / _count` sau rate, hoặc instrument histogram có chủ đích nếu thật sự cần quantile.

### Bài 9 — Đổi GC collector

Sau khi đổi từ G1 sang một collector khác, dashboard lọc `id="G1 Old Gen"` trả rỗng, nhưng `up=1`. Lỗi ở đâu?

**Đáp án:** pool ID là chi tiết JVM/collector, có thể không còn tên `G1 Old Gen`. Xem raw series `jvm_memory_used_bytes{area="heap"}` và giá trị `id`; điều chỉnh dashboard/recording rule theo contract ổn định. Không bù số 0.

### Bài 10 — Tỷ lệ CPU throttling và GC

Ứng dụng có GC pauses tăng và container CPU throttling cao. Có thể kết luận GC đang gây toàn bộ throttling?

**Đáp án:** chưa đủ cơ sở. GC dùng CPU nhưng ứng dụng, JIT/compiler và các threads khác cũng chia CPU quota. Cần CPU profile, GC logs/JFR, container throttling, app throughput và quota để xác định mối quan hệ thời gian.

### Bài 11 — Phân biệt mất target và mất metric

`up{job="spring-jvm"}=1`, nhưng `jvm_memory_used_bytes{area="heap"}` rỗng. Bạn nên kiểm tra đâu trước?

**Đáp án:** raw `/actuator/prometheus`, `/actuator/metrics/jvm.memory.used`, Micrometer binders/meter filters, nhãn `area` sau ingest và `metric_relabel_configs`. Không kết luận JVM process không có heap.

### Bài 12 — Thiết kế dashboard có ý nghĩa

Hãy đề xuất năm panel cho Spring Boot service có nhiều replicas.

**Đáp án gợi ý:** (1) heap used và committed **theo instance**, (2) GC pause time rate/average cùng event count, (3) live/blocked threads, (4) process CPU cores/uptime theo instance, (5) request latency/error rate theo service; thêm scrape health, deployment annotation và no-data checks. Không cộng heap của mọi JVM rồi gắn nhãn “heap % của một Pod”.

## 23. Checklist tổng kết và nguồn tham khảo

### Checklist trước khi đưa JVM metrics vào production

- [ ] Spring Boot Actuator và Micrometer Prometheus registry được cấu hình đúng dependency/version.
- [ ] `/actuator/prometheus` được expose qua kênh an toàn; `/actuator/metrics` chỉ dùng chẩn đoán khi được cấp quyền.
- [ ] Prometheus scrape đúng `metrics_path`/network/port; `up=1` và raw JVM series có mặt.
- [ ] Đã xác minh **Micrometer meter name vs Prometheus metric name** và labels thực tế.
- [ ] Heap/nonheap, pool `id`, used/committed/max được giải thích đúng; không dùng max `-1` làm denominator.
- [ ] Working set/used-after-GC và live data được đặt trong ngữ cảnh GC collector/JDK.
- [ ] GC `_count` và `_sum` được xử lý bằng `rate`/`increase`; không gọi average là p95.
- [ ] Chỉ dùng `histogram_quantile` khi có buckets/native histogram phù hợp.
- [ ] Thread live/states không bị đồng nhất với executor backlog hoặc deadlock.
- [ ] CPU time rate (cores), normalized CPU usage (ratio) và container CPU limit được phân biệt.
- [ ] Process uptime/start time, deployment markers và Counter resets được đọc đúng.
- [ ] Đã đối chiếu container memory/CPU với JVM metrics khi điều tra OOM/throttling.
- [ ] Các dashboard/recording/alerting rules có nhãn `job/instance/application/service/env` ổn định.
- [ ] Không có labels high-cardinality hoặc thông tin nhạy cảm; histogram buckets nằm trong ngân sách TSDB.
- [ ] Có runbook khi một JVM metric family không xuất hiện hoặc thay đổi do JDK/Micrometer upgrade.
- [ ] JVM metrics được đọc **cùng application latency/errors/throughput**, không thay thế tín hiệu SLO.

### Tài liệu kỹ thuật tham khảo

- **Spring Boot Actuator — Metrics:** https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- **Spring Boot Actuator — Endpoints:** https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- **Micrometer — JVM metrics:** https://docs.micrometer.io/micrometer/reference/reference/jvm.html
- **Micrometer — Histograms and Percentiles:** https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html
- **Prometheus — Query functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus — Metric and label naming:** https://prometheus.io/docs/practices/naming/

Các tên metric, bộ nhãn và tính năng được mô tả ở đây cần được đối chiếu với **JDK, collector, Spring Boot, Micrometer và Prometheus versions đang chạy**. Khi một tính năng không được hỗ trợ, tài liệu/link tham khảo giúp xác minh cấu hình cụ thể; không tự bịa series để một Grafana panel luôn có đường biểu diễn.

**Kết luận:** Micrometer và Spring Boot Actuator giúp đưa những tín hiệu quan trọng của JVM vào Prometheus: **heap/non-heap, GC pauses, allocation, threads, classes, buffers, CPU và tuổi tiến trình**. Muốn biến các tín hiệu ấy thành quan sát đáng tin cậy, bạn phải dùng đúng đơn vị và kiểu metric, chọn đúng cấp pool/process/container, xác minh sự hiện diện trước khi tính tỷ lệ, và hiểu GC/JDK có thể thay đổi các nhãn. Kết hợp JVM metrics với cgroup/host metrics, ứng dụng PromQL và recording/alerting rules có kiểm chứng sẽ giúp Grafana phục vụ chẩn đoán thực chất thay vì những đồ thị dễ gây kết luận sai.
