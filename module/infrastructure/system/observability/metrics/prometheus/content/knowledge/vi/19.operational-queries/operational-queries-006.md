# Phân tích bộ nhớ JVM, hoạt động GC và áp lực nhóm luồng

Một ứng dụng Java có thể đáp ứng HTTP chậm dù CPU trung bình chưa cao. Có những trường hợp **heap gần đầy**, Garbage Collector (GC) chạy dày, các worker threads bị chặn bởi lock, hoặc hàng đợi của executor tăng trong khi thread pool đã đạt giới hạn. Từng tín hiệu đứng riêng thường không đủ chẩn đoán: bộ nhớ heap đã sử dụng cao **chưa chắc** là memory leak; nhiều thread ở trạng thái `WAITING` **chưa chắc** là deadlock; tổng thời gian GC tăng **chưa chắc** là pause hiện tại đang tăng.

Trong chương **Truy vấn vận hành** của module `OBSERVABILITY_METRICS_PROMETHEUS`, bài này tập trung xây dựng các truy vấn PromQL có thể sử dụng để **phân tích đồng thời bộ nhớ JVM, hoạt động GC và áp lực nhóm luồng**. Từ dữ liệu scrape qua Prometheus/Micrometer, bạn sẽ biết cách đọc đúng Gauge và Counter, tổng hợp theo `job`/`instance`, thiết kế bảng điều khiển Grafana và nhận diện thời điểm cần điều tra sâu bằng JFR, thread dump hoặc heap dump.

**Mục tiêu không phải biến một con số thành “nguyên nhân gốc”.** Mục tiêu là dùng các chuỗi thời gian để phân loại giả thuyết, tìm đúng JVM/pool/thread group đang chịu áp lực và kết nối tín hiệu với latency, throughput, lỗi request, các sự kiện deploy và cấu hình JVM.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Xác minh các metric JVM được exporter/Micrometer thực sự công bố thay vì dựa vào tên phỏng đoán.
2. Giải thích sự khác nhau giữa **heap used, committed và max**; biết vì sao không nên cộng mọi `jvm_memory_max_bytes` một cách mù quáng.
3. Dùng PromQL để theo dõi **heap utilization**, các memory pools, non-heap và direct buffers.
4. Tính **GC pause events/s**, **GC pause mean**, **tỷ phần thời gian pause** trong một cửa sổ và phân biệt chúng với p95 pause.
5. Phân tích allocation rate, promotion và live data khi collector và instrumentation hỗ trợ.
6. Theo dõi **live/daemon/peak threads**, các trạng thái JVM thread và mức bão hòa của executor/Tomcat thread pools.
7. Phân biệt **áp lực tài nguyên** với **mất dữ liệu scrape**, các vấn đề labeling, Counter reset và thiếu samples cho `rate()`.
8. Viết recording/alerting rules và một runbook có điều kiện về heap, GC, thread pressure.
9. Chọn công cụ kiểm chứng khi Prometheus chỉ cho thấy **triệu chứng**, không đủ bằng chứng xác định nguyên nhân.

## 2. Ba nhóm tín hiệu cần xem cùng nhau

| Nhóm | Câu hỏi vận hành | Metrics thường gặp |
|---|---|---|
| **Memory** | Heap có tiến gần vùng đã cấp phát? Pool nào tăng? Non-heap và direct buffers ra sao? | `jvm_memory_used_bytes`, `jvm_memory_committed_bytes`, `jvm_memory_max_bytes`, `jvm_buffer_memory_used_bytes` |
| **GC** | GC xảy ra bao nhiêu lần/giây, pause kéo dài bao lâu, có tăng cùng áp lực allocation không? | `jvm_gc_pause_seconds_count`, `jvm_gc_pause_seconds_sum`, `jvm_gc_memory_allocated_bytes_total`, `jvm_gc_memory_promoted_bytes_total` |
| **Threads/pools** | Có bao nhiêu threads, có nhiều `BLOCKED`, executor có hết worker và hàng đợi tăng không? | `jvm_threads_live_threads`, `jvm_threads_states_threads`, các metrics `executor_*` hoặc `tomcat_threads_*` |

Các tên trên là **những tên thường gặp trong hệ Micrometer/Spring Boot**; không có cam kết mọi ứng dụng đều xuất đầy đủ. Tên, nhãn `id`/`area`/`action`/`cause`/`name`, đơn vị, cách đánh dấu Counter và khả năng xuất histogram phụ thuộc **phiên bản Micrometer, Prometheus registry, Java/JDK, collector và cấu hình ứng dụng**.

**Quy tắc kiểm tra:** bắt đầu từ endpoint exporter và bảng Prometheus thật, sau đó mới triển khai query. Một dashboard “no data” do metric không tồn tại không được hiểu là hệ thống không có GC hay không có thread contention.

## 3. Bối cảnh thu thập: từ JVM đến TSDB

```mermaid
flowchart LR
    JVM["JVM MXBeans / GC / Executor"] --> MIC["Micrometer / JVM binders"]
    MIC --> ACT["/actuator/prometheus"]
    ACT --> SCR["Prometheus scrape"]
    SCR --> REL["Target & metric relabeling"]
    REL --> TSDB["TSDB: series theo job/instance/labels"]
    TSDB --> PQL["PromQL: rate, sum, ratio, trend"]
    PQL --> DASH["Grafana & alerts"]
    PQL --> INVEST["JFR / jcmd / profiling"]
```

Trên Spring Boot, một cấu hình minh họa:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  metrics:
    tags:
      application: checkout
```

Ứng dụng cần có Spring Boot Actuator và **Prometheus registry** (ví dụ dependency `micrometer-registry-prometheus`) tương thích. Tên property và mức auto-configuration có thể thay đổi theo phiên bản. Bật endpoint Prometheus **không có nghĩa mở công khai trên Internet**: giới hạn truy cập qua mạng riêng, chính sách xác thực hoặc proxy phù hợp.

Ví dụ một scrape job:

```yaml
scrape_configs:
  - job_name: spring-boot-jvm
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          environment: production
```

Đây là cấu hình **dùng cho lab**, không chứa cơ chế discovery/TLS/auth production. Với Kubernetes/Service Discovery, lựa chọn targets và các nhãn cần được xử lý qua discovery/relabeling. Một Java process phải có danh tính `job` + `instance` rõ để phép tổng hợp không vô tình trộn nhiều JVM.

### 3.1. Kiểm tra endpoint và loại metric

```bash
# Đổi host, port và đường dẫn theo deployment thực tế.
curl -fsS http://localhost:8080/actuator/prometheus
```

Tìm các mẫu tương tự:

```text
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{area="heap",id="G1 Old Gen"} 1.23456789e+08
# TYPE jvm_gc_pause_seconds summary
jvm_gc_pause_seconds_count{action="end of minor GC",cause="G1 Evacuation Pause"} 100
jvm_gc_pause_seconds_sum{action="end of minor GC",cause="G1 Evacuation Pause"} 1.45
# TYPE jvm_threads_live_threads gauge
jvm_threads_live_threads 84
```

Đây là **mẫu minh họa**, không phải output chuẩn duy nhất. Ngay cả `jvm_gc_pause_seconds` có thể thay đổi cách công bố `# TYPE`, có hay không quantiles hoặc buckets tùy cấu hình. Để phân tích GC pause bằng `_sum`/`_count`, chỉ cần các series tương ứng thực sự tồn tại và có ngữ nghĩa Counter phù hợp.

### 3.2. Bước preflight trên Prometheus

```promql
# Prometheus scrape target có thành công ở mốc hiện tại?
up{job="spring-boot-jvm"}
```

```promql
# Có những bộ nhớ/nhãn nào đang được xuất?
jvm_memory_used_bytes{job="spring-boot-jvm"}
```

```promql
# Có những nguyên nhân GC pause nào?
jvm_gc_pause_seconds_count{job="spring-boot-jvm"}
```

```promql
# Các giá trị nhãn state thực sự trong hệ thống?
jvm_threads_states_threads{job="spring-boot-jvm"}
```

Nếu `up=1` nhưng một metric vắng, **chưa thể kết luận “không có vấn đề”**. Có thể binder chưa được bật, phiên bản tên metric khác, thư viện chưa tương thích, hoặc sample bị `metric_relabel_configs` drop. Kiểm tra endpoint gốc, Targets, nhãn và loại metric trước.

## 4. JVM memory: heap, non-heap và native memory khác nhau

JVM quản lý nhiều vùng nhớ. Ba giá trị phổ biến theo memory pool:

| Metric | Loại | Ý nghĩa |
|---|---|---|
| `jvm_memory_used_bytes{area="heap",id="..."}` | Gauge | Bytes **đã sử dụng** trong pool tại thời điểm scrape |
| `jvm_memory_committed_bytes{area="heap",id="..."}` | Gauge | Bytes JVM **đã cam kết/cấp phát** cho pool |
| `jvm_memory_max_bytes{area="heap",id="..."}` | Gauge | Giới hạn tối đa theo pool **nếu JVM biết**, có thể là `-1` khi không xác định |
| `jvm_memory_used_bytes{area="nonheap",id="..."}` | Gauge | Các non-heap pools như Metaspace, Code Cache, tùy JVM |
| `jvm_buffer_memory_used_bytes{id="direct"}` | Gauge | Bộ nhớ ước lượng của direct buffer pool, nếu binder và pool hỗ trợ |

**Heap** là vùng chính cho Java objects do GC quản lý. **Non-heap** có thể gồm Metaspace, code cache, compressed class space; **native memory** còn có thread stacks, JNI allocations, malloc, direct buffers, JVM internals... Những phần native này **không nhất thiết đều được phản ánh trong `jvm_memory_used_bytes{area="nonheap"}`**.

Một tiến trình có heap used thấp nhưng RSS (resident set size) rất cao có thể đang tiêu thụ native memory, direct buffers hoặc memory do container runtime/allocator giữ. Không có cơ sở kết luận memory leak chỉ bằng một panel heap.

### 4.1. Vì sao không lấy `used/max` của mọi memory pools rồi cộng vô điều kiện?

Tên pool `id` thay đổi theo GC/JDK: ví dụ G1 có `G1 Eden Space`, `G1 Survivor Space`, `G1 Old Gen`; collectors khác có bố trí khác. Một số pools công bố `max=-1` vì **không có giới hạn riêng xác định**. Nếu:

```promql
# DỄ SAI: tổng max có thể chứa giá trị -1 hoặc không biểu diễn Xmx.
sum by (job, instance) (
  jvm_memory_max_bytes{area="heap"}
)
```

thì tổng `max` không nhất thiết chính là JVM `-Xmx`. Tương tự, nếu chỉ giữ những pool có `max>0` nhưng vẫn cộng **used của tất cả pools**, hai vế không còn cùng phạm vi.

**Nguyên tắc:** ưu tiên dùng `used/committed` để đo mức chiếm dụng **vùng đã được JVM commit** và dùng **heap max đáng tin cậy ở cấp JVM** (từ cấu hình `-Xmx`/container-aware MXBean hoặc metric chuyên biệt đã xác nhận) để đo sử dụng theo heap ceiling. Không coi hai tỷ lệ là một.

## 5. PromQL cho heap used và committed

### 5.1. Tổng heap used theo JVM

```promql
sum by (job, instance) (
  jvm_memory_used_bytes{
    job="spring-boot-jvm",
    area="heap"
  }
)
```

Metric ở **mỗi memory pool** được cộng lên tổng used của một JVM. Đơn vị là **bytes**. Nếu cùng JVM bị scrape qua nhiều job hoặc cùng pool bị duplicate do instrumentation, tổng có thể bị đếm hai lần; kiểm tra labelsets trước.

### 5.2. Tổng heap committed

```promql
sum by (job, instance) (
  jvm_memory_committed_bytes{
    job="spring-boot-jvm",
    area="heap"
  }
)
```

`committed` phản ánh tài nguyên JVM đã reserve/commit cho heap pools theo cách MemoryPoolMXBean báo cáo; **không đồng nghĩa toàn bộ bytes đang chứa objects sống**.

### 5.3. Heap used / committed (%)

```promql
100 *
sum by (job, instance) (
  jvm_memory_used_bytes{
    job="spring-boot-jvm",
    area="heap"
  }
)
/
sum by (job, instance) (
  jvm_memory_committed_bytes{
    job="spring-boot-jvm",
    area="heap"
  }
)
```

Giả sử một JVM dùng 2.4 GiB trong 3 GiB đã committed, kết quả là **80% used/committed**. Chỉ số này trả lời “vùng heap đã committed có bao nhiêu phần đang dùng?”, **không** trả lời “JVM đã dùng 80% `-Xmx`?”. JVM còn có thể commit thêm heap khi workload tăng.

**Lưu ý:** nếu denominator bằng 0 hoặc series thiếu, kết quả có thể `NaN`/`Inf` hoặc empty vector. Đừng tự biến chúng thành zero rồi gắn nhãn khỏe mạnh.

### 5.4. Phân tích từng memory pool

```promql
topk(
  10,
  jvm_memory_used_bytes{
    job="spring-boot-jvm",
    area="heap"
  }
)
```

Trên Grafana, legend gợi ý `job / instance / id` để phân biệt từng pool. Phải nhớ rằng **Eden tăng nhanh rồi giảm sau young GC là hiện tượng bình thường**; Old Gen tăng liên tục qua các chu kỳ reclaim mới đáng xem xét thêm. Không so các pools có chức năng rất khác nhau bằng cùng một ngưỡng bytes nếu không biết vai trò của chúng.

### 5.5. Xem max của pool có ý nghĩa khi nào?

```promql
# Chỉ xem những pools có max được báo cáo là giá trị dương.
jvm_memory_max_bytes{
  job="spring-boot-jvm",
  area="heap"
} > 0
```

Giá trị `-1` nghĩa là **không xác định**, không phải “JVM còn dư 1 byte” hay một Counter reset. Khi có nguồn xác nhận heap max của cả JVM, hãy dùng nó để đánh giá **used / Xmx**, và ghi rõ nguồn max/limit trên dashboard. Nếu chỉ có pool-level max không đáng tin, tránh công thức nhìn hợp lý nhưng sai mẫu số.

## 6. Đọc hình dạng đồ thị heap: allocation, reclaim và leak

### 6.1. Dạng sawtooth thường gặp

```text
heap used
  ^
  |          /|         /|         /|
  |         / |        / |        / |
  |        /  |       /  |       /  |
  |_______/   |______/   |______/   |______> time
       allocate  GC   allocate GC   allocate GC
```

Trong nhiều workload, objects được tạo liên tục khiến used tăng; sau GC, objects không còn tham chiếu được giải phóng khiến heap used giảm. Dạng **răng cưa** không tự chứng minh GC bất thường.

### 6.2. Đường nền sau GC tăng theo thời gian

Nếu mức heap used **sau các đợt thu gom tương đương** cứ tăng, có thể có:

- Cache giữ tham chiếu quá lâu hoặc không có chính sách eviction.
- Hàng đợi nội bộ tăng và giữ objects trong memory.
- ThreadLocal hoặc session map giữ dữ liệu theo request.
- Batch processing giữ dữ liệu trung gian.
- Tăng workload hợp lệ hoặc scale chậm, chứ **không nhất thiết** là leak.

Các tín hiệu hỗ trợ:

```promql
# Ví dụ: Old Gen pool của G1, CHỈ chạy khi nhãn id thực sự tồn tại.
jvm_memory_used_bytes{
  job="spring-boot-jvm",
  area="heap",
  id="G1 Old Gen"
}
```

```promql
# Live data size đo sau hoạt động GC phù hợp, nếu binder xuất metric này.
jvm_gc_live_data_size_bytes{job="spring-boot-jvm"}
```

`jvm_gc_live_data_size_bytes` có thể chỉ được cập nhật sau **một số loại GC/chu kỳ nhất định**; không mặc định có sample mới mỗi 15 giây và không xem `deriv` từ một vài điểm là bằng chứng leak.

### 6.3. Gauge không dùng `rate()` theo nghĩa Counter

`jvm_memory_used_bytes` là Gauge, có thể tăng **và giảm**. Không dùng:

```promql
# KHÔNG dùng cho "tốc độ cấp phát mới": đây là Gauge.
rate(jvm_memory_used_bytes{area="heap"}[5m])
```

`rate` xử lý Counter reset; với Gauge giảm do GC, nó có thể diễn giải mức giảm không đúng. Nếu muốn nhìn xu hướng tuyến tính có giới hạn:

```promql
deriv(
  jvm_memory_used_bytes{
    job="spring-boot-jvm",
    area="heap",
    id="G1 Old Gen"
  }[1h]
)
```

`deriv` ước lượng **slope bytes/giây** của Gauge trong một giờ. Với heap used răng cưa hoặc GC cycles chồng lấp, slope không phải allocation rate; nó chỉ hỗ trợ khám phá xu hướng. Muốn đo cấp phát theo byte/s hãy dùng **Counter allocation** được instrumentation xuất riêng.

## 7. GC pause: ba đại lượng khác nhau

Trong Micrometer, `jvm_gc_pause_seconds` thường là một **Timer**. Với registry Prometheus, các series thường gặp:

```text
jvm_gc_pause_seconds_count{job="spring-boot-jvm",instance="checkout-1",action="end of minor GC",cause="G1 Evacuation Pause"} ...
jvm_gc_pause_seconds_sum{job="spring-boot-jvm",instance="checkout-1",action="end of minor GC",cause="G1 Evacuation Pause"} ...
```

Nhãn `action`, `cause` có thể xuất các giá trị khác hoặc thiếu tùy collector/JDK/version. Từng `_count` là Counter đếm **số GC pause observations**; `_sum` là Counter cộng **thời lượng pause tính bằng giây** của những observations đó.

| Câu hỏi | Mẫu PromQL | Đơn vị |
|---|---|---|
| Bao nhiêu GC pause events mỗi giây? | `rate(jvm_gc_pause_seconds_count[5m])` | events/s |
| Bao nhiêu giây pause được tích lũy mỗi giây tường? | `rate(jvm_gc_pause_seconds_sum[5m])` | seconds/second |
| Trung bình một GC pause kéo dài bao lâu? | `rate(_sum[5m]) / rate(_count[5m])` | seconds/event |
| Có bao nhiêu pause events trong 30 phút? | `increase(_count[30m])` | events (ước lượng/extrapolation) |
| Thời gian pause tổng trong 30 phút? | `increase(_sum[30m])` | seconds (ước lượng/extrapolation) |

**Không nhầm tổng thời gian GC pause với thời gian CPU mà collector tiêu thụ.** Các phép `rate(_sum)` tính từ **pause durations**. GC có thể thực hiện một phần công việc concurrent, và metric có thể chỉ đo các pha pause được instrumentation ghi lại.

## 8. Truy vấn GC pause events/s, thời gian pause và mean

### 8.1. Tần suất GC pause theo JVM

```promql
sum by (job, instance) (
  rate(
    jvm_gc_pause_seconds_count{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

Giả sử kết quả là `0.2` events/s, tương đương trung bình khoảng **một pause mỗi năm giây** trong cửa sổ. Điều này **không chứng minh mọi pause đều dài**: số lần chỉ là frequency.

### 8.2. Tỷ phần thời gian pause ước lượng

```promql
100 *
sum by (job, instance) (
  rate(
    jvm_gc_pause_seconds_sum{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

Nếu tổng thời lượng pause tăng `0.08` giây trên mỗi giây theo `rate(_sum)`, phép nhân 100 cho **8% wall-clock time tương đương pause** trong cửa sổ. Với nhiều GC pauses được instrumentation ghi nhận và không chồng lấp thời gian, đây là **ước lượng pause duty cycle của một JVM**, không phải “GC dùng 8% CPU”. Nếu instrument bao gồm nhiều loại sự kiện có thể chồng lấp, cần kiểm tra cách đo trước khi diễn giải là tỷ lệ thời gian bị stop-the-world thực.

**Không cộng tỷ lệ qua nhiều instances rồi gọi là phần trăm thời gian một service bị pause**: các JVM chạy song song, và tổng có thể vượt 100%. Query trên chỉ tổng hợp qua `action`/`cause` **bên trong mỗi `job,instance`**.

### 8.3. Mean GC pause (seconds/event)

```promql
sum by (job, instance) (
  rate(
    jvm_gc_pause_seconds_sum{
      job="spring-boot-jvm"
    }[5m]
  )
)
/
sum by (job, instance) (
  rate(
    jvm_gc_pause_seconds_count{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

Nếu trong một khoảng có tổng 5 giây pause và 100 pause events, mean = 0.05 giây/event = **50 ms/pause**. Mỗi event là một observation; việc cộng hai vế trước khi chia giúp tính **mean có trọng số theo số sự kiện**, thay vì `avg()` các mean riêng theo GC cause có tần suất khác nhau.

Khi không có pause nào trong cửa sổ, count rate có thể là **0** hoặc **không có series**; kết quả chia tương ứng có thể `NaN` hoặc empty vector. **Không ghi 0 ms/pause** khi chưa có một pause để tính mean.

### 8.4. Chỉ giữ kết quả mean khi count rate dương

```promql
(
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_sum{job="spring-boot-jvm"}[5m])
  )
  /
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_count{job="spring-boot-jvm"}[5m])
  )
)
and on (job, instance)
(
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_count{job="spring-boot-jvm"}[5m])
  ) > 0
)
```

`and` ở đây kiểm tra **sự hiện diện** của các group có GC frequency dương (vế so sánh `>0` mặc định lọc). Query không tạo mean cho những JVM chưa có pause hoặc chưa có dữ liệu. Đây là cách thể hiện “**N/A** khi không có sự kiện”, thay vì che trạng thái thiếu dữ liệu.

## 9. GC pause p95: khi nào tính được, khi nào không?

Từ `jvm_gc_pause_seconds_sum` và `_count` ta tính được **mean pause**. Nhưng không thể suy ra **p95 pause** chỉ từ hai totals đó.

**Không đúng nghĩa p95:**

```promql
# Đây là p95 giữa các giá trị mean của series, KHÔNG phải p95 các GC pause events.
quantile by (job) (
  0.95,
  rate(jvm_gc_pause_seconds_sum[5m])
  /
  rate(jvm_gc_pause_seconds_count[5m])
)
```

Muốn p95 trên **các GC pause observations** phải có histogram:

```promql
# Chỉ hợp lệ nếu exporter thật sự xuất _bucket cho jvm_gc_pause_seconds.
histogram_quantile(
  0.95,
  sum by (job, instance, le) (
    rate(
      jvm_gc_pause_seconds_bucket{
        job="spring-boot-jvm"
      }[5m]
    )
  )
)
```

Với classic histogram, `le` là bắt buộc để `histogram_quantile` nội suy buckets. Khi Spring/Micrometer chỉ công bố `jvm_gc_pause_seconds_count` và `_sum` **mà không có `_bucket`**, query histogram p95 sẽ rỗng; không thể sửa bằng cách dùng hàm `quantile` trên means rồi đổi tên panel thành p95.

Nếu metric được cấu hình thành **native histogram counter**, công thức phù hợp là dạng:

```promql
# Chỉ chạy khi tên gốc này thật sự chứa native histogram samples.
histogram_quantile(
  0.95,
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds{job="spring-boot-jvm"}[5m])
  )
)
```

Muốn so pause p95 **giữa GC causes**, giữ `cause` trong grouping và kiểm tra labels/histogram compatibility. Tách theo quá nhiều nhãn có thể làm số observations mỗi nhóm rất nhỏ và p95 nhiễu.

## 10. GC allocation và promotion: xem áp lực tạo objects

Một số Micrometer JVM binders công bố các Counter:

```text
jvm_gc_memory_allocated_bytes_total
jvm_gc_memory_promoted_bytes_total
```

Tên trên là **ví dụ phụ thuộc Micrometer/JVM**. Không mặc định mọi collector công bố cả hai; thông số allocation/promoted có thể ước lượng từ thông tin GC và khác tổng allocations chính xác của mọi thread.

### 10.1. Allocation rate

```promql
sum by (job, instance) (
  rate(
    jvm_gc_memory_allocated_bytes_total{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

Đơn vị là **bytes/second**. Dùng giá trị này cùng `jvm_gc_pause_seconds_count` và đồ thị Eden occupancy: allocation tăng nhanh → young GC thường có thể tăng tần suất. Nhưng allocation rate cao **không tự khẳng định** có memory leak; nhiều ứng dụng Java cấp phát nhiều objects ngắn hạn và GC thu hồi hiệu quả.

### 10.2. Promotion rate

```promql
sum by (job, instance) (
  rate(
    jvm_gc_memory_promoted_bytes_total{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

Đơn vị bytes/second. Promotion tăng có thể cho thấy nhiều objects sống qua young collections và chuyển tới old generation, nhưng tùy collector. Theo dõi chung với **Old Gen used**, live data size và full/mixed GC behavior. Đừng mặc định tất cả JVM đều có metric “promoted bytes” đáng tin khi GC khác nhau.

### 10.3. Tách nguyên nhân GC qua `cause`/`action`

```promql
sum by (job, instance, cause) (
  rate(
    jvm_gc_pause_seconds_count{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

```promql
sum by (job, instance, action) (
  rate(
    jvm_gc_pause_seconds_sum{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

Cần xem **giá trị nhãn có thật** chứ không tạo regex cố định để suy “minor”/“major” áp dụng cho mọi JDK. Một GC cause không đồng nghĩa trực tiếp một nguyên nhân gốc từ application code. Khi nghi ngờ GC pressure, kết hợp GC logs/JFR để biết collector và nguyên nhân pause.

## 11. Memory ngoài heap: Metaspace, Code Cache và Direct Buffers

### 11.1. Non-heap pools

```promql
sum by (job, instance) (
  jvm_memory_used_bytes{
    job="spring-boot-jvm",
    area="nonheap"
  }
)
```

```promql
# Đọc từng non-heap pool để biết phần nào tăng.
jvm_memory_used_bytes{
  job="spring-boot-jvm",
  area="nonheap"
}
```

Nếu Metaspace tăng sau nhiều lần hot deploy/classloader reload, có thể cần điều tra **classloader retention**. Nhưng tăng Metaspace một giai đoạn khi khởi động ứng dụng cũng có thể bình thường.

### 11.2. Direct buffer memory

```promql
jvm_buffer_memory_used_bytes{
  job="spring-boot-jvm",
  id="direct"
}
```

```promql
jvm_buffer_count_buffers{
  job="spring-boot-jvm",
  id="direct"
}
```

Đây là các metrics từ buffer pools nếu JVM/binder hỗ trợ. Chúng **không phủ toàn bộ native allocations**. Để tìm nguyên nhân container RSS tăng trong khi heap used thấp, cần kiểm tra thêm RSS/process metrics, `-XX:MaxDirectMemorySize` nếu có và công cụ JVM Native Memory Tracking (NMT) khi được bật.

### 11.3. So heap với RSS mà không kết luận quá sớm

```text
Process RSS / container memory
  ├─ Java heap (used/committed)
  ├─ Metaspace + Code Cache
  ├─ Direct / mapped buffers
  ├─ Thread stacks
  ├─ JVM internal/native allocations
  └─ Những phần memory do runtime/allocator khác quản lý
```

`process_resident_memory_bytes` hoặc container memory metrics có thể **không tồn tại** trong cùng exporter Spring Boot; phải kiểm tra data source hiện có. Container RSS cũng chịu tác động memory accounting theo hệ điều hành/cgroup; không cộng các metrics heap và nonheap rồi kỳ vọng bằng RSS chính xác.

## 12. JVM thread metrics: số lượng và trạng thái

Micrometer thường có các Gauge tương tự:

| Metric | Ý nghĩa |
|---|---|
| `jvm_threads_live_threads` | Số JVM threads đang sống tại thời điểm scrape |
| `jvm_threads_daemon_threads` | Số daemon threads |
| `jvm_threads_peak_threads` | Đỉnh số threads live kể từ khi JVM theo dõi chỉ số, tùy MXBean |
| `jvm_threads_states_threads{state="..."}` | Số threads hiện ở mỗi trạng thái JVM |

Chúng đo **toàn bộ JVM threads**, bao gồm runtime/GC/background threads; không chỉ các HTTP request workers hoặc thread pool nghiệp vụ. Để đánh giá **áp lực của một nhóm luồng**, cần metrics riêng của executor hoặc server connector nếu có.

### 12.1. Live và peak threads

```promql
jvm_threads_live_threads{job="spring-boot-jvm"}
```

```promql
jvm_threads_peak_threads{job="spring-boot-jvm"}
```

Nếu live tăng ổn định nhiều giờ và peak cũng liên tục lập mức mới, có thể có **thread creation không kiểm soát**, executor bị xây lại liên tục hoặc workload tăng hợp lệ. Peak cao **không** có nghĩa peak đang xảy ra tại thời điểm query: một số chỉ số peak được duy trì cho vòng đời JVM.

### 12.2. Trạng thái JVM threads

```promql
sum by (job, instance, state) (
  jvm_threads_states_threads{job="spring-boot-jvm"}
)
```

Các giá trị có thể biểu diễn `runnable`, `blocked`, `waiting`, `timed-waiting` hoặc cách ghi tên khác theo binder. **Đừng đoán giá trị `state`**; xem metric thực tế trước khi viết selector.

Ví dụ khi thực sự có `state="blocked"`:

```promql
jvm_threads_states_threads{
  job="spring-boot-jvm",
  state="blocked"
}
```

Tỷ lệ JVM threads `BLOCKED`:

```promql
100 *
sum by (job, instance) (
  jvm_threads_states_threads{
    job="spring-boot-jvm",
    state="blocked"
  }
)
/
on (job, instance)
jvm_threads_live_threads{job="spring-boot-jvm"}
```

Nên xem **count tuyệt đối** và ratio cùng nhau. Một JVM có 2 threads blocked trên tổng 20 có ratio 10%, nhưng một JVM có 2 trên 1000 chỉ 0.2%; mức ảnh hưởng còn phụ thuộc **chúng là thread nào, đang giữ lock nào và có trên critical path không**.

## 13. Hiểu đúng BLOCKED, WAITING, TIMED_WAITING và RUNNABLE

JVM ThreadMXBean phân loại trạng thái theo `Thread.State`:

| Trạng thái | Diễn giải thông thường | Điều *không* được tự suy |
|---|---|---|
| `RUNNABLE` | Thread có thể chạy / có thể đang chạy native code | Không tương đương đang dùng 100% CPU |
| `BLOCKED` | Đang chờ monitor lock để vào synchronized block/method | Không tự xác định deadlock hay lock owner |
| `WAITING` | Đợi không có timeout xác định như `Object.wait`/`LockSupport.park` | Không nhất thiết là hỏng; workers chờ việc thường ở đây |
| `TIMED_WAITING` | Đợi có timeout như sleep/parkNanos/timed wait | Không nhất thiết đang “quá tải” |
| `NEW` / `TERMINATED` | Chưa start / đã kết thúc | Phụ thuộc cách MXBean/binder có đếm vào metrics hay không |

**Số `WAITING` lớn không phải bằng chứng deadlock.** Thread pools có thể cố ý park idle workers. **Số `RUNNABLE` lớn cũng không phải chỉ báo CPU saturation duy nhất**: cần xem process CPU, CPU throttling và runnable queue của hệ điều hành.

Nếu `BLOCKED` tăng bền vững cùng latency cao, thu thập **thread dumps/JFR** để xem stack traces, locks, owner và chờ đợi. Aggregated metric theo trạng thái chỉ mô tả **bao nhiêu threads**, không mô tả **đang chờ ai**.

### 13.1. Tỷ lệ blocked cao hay một spike?

```promql
max_over_time(
  jvm_threads_states_threads{
    job="spring-boot-jvm",
    state="blocked"
  }[30m]
)
```

Đây là **đỉnh số blocked threads được scrape** trong 30 phút cho từng series; không cho biết một thread cụ thể bị blocked bao lâu. Các spike ngắn hơn scrape interval có thể không được thấy.

```promql
avg_over_time(
  jvm_threads_states_threads{
    job="spring-boot-jvm",
    state="blocked"
  }[30m]
)
```

Đây là trung bình **theo các samples** có mặt, không phải giá trị tích phân thời gian chính xác khi scrape gaps hoặc nhịp lấy mẫu không đều. Vì vậy nên xem cả độ dài sự cố qua logs/JFR khi cần bằng chứng về lock contention.

## 14. Áp lực **nhóm luồng**: JVM thread count chưa đủ

`jvm_threads_live_threads` cho biết tổng JVM threads, **không biết riêng** executor `checkoutWorkerPool` đang dùng 20/20 workers và có 10.000 tasks chờ. Để đo saturation, cần metrics riêng từ executor/thread pool.

### 14.1. ExecutorService được instrument bởi Micrometer

Khi ứng dụng đã gắn `ExecutorServiceMetrics` hoặc cấu hình instrumentation tương đương, có thể có:

```text
executor_active_threads{job="api",name="checkoutWorkerPool"} 20
executor_pool_size_threads{job="api",name="checkoutWorkerPool"} 20
executor_pool_max_threads{job="api",name="checkoutWorkerPool"} 20
executor_queued_tasks{job="api",name="checkoutWorkerPool"} 350
executor_completed_tasks_total{job="api",name="checkoutWorkerPool"} 50000
```

Các tên và ý nghĩa `max`/queue metrics phụ thuộc binder và loại executor; không phải mọi ExecutorService đều có kích thước hàng đợi đo được. Một số executor không hỗ trợ metric hoặc metric là Gauge biến động.

### 14.2. Mức sử dụng capacity của một pool

```promql
100 *
executor_active_threads{
  job="api",
  name="checkoutWorkerPool"
}
/
on (job, instance, name)
executor_pool_max_threads{
  job="api",
  name="checkoutWorkerPool"
}
```

Ví dụ `20/20=100%` nghĩa là **toàn bộ capacity workers được báo cáo đang active**. Nhưng nếu executor cho phép thay đổi max threads động hoặc metrics có label không khớp, cần xem cấu hình thực tế. Khi denominator thiếu hoặc bằng 0, không gán mặc định mức sử dụng 0%.

Nếu một process có nhiều executors cùng tên `name` nhưng label `application`/`pool` khác nhau, cần thêm labels đó vào `on(...)` hoặc lọc cụ thể; không dùng `on(name)` toàn hệ thống rồi ghép nhầm hai instances.

### 14.3. Queue tăng khi active đạt max

```promql
executor_queued_tasks{
  job="api",
  name="checkoutWorkerPool"
}
```

```promql
deriv(
  executor_queued_tasks{
    job="api",
    name="checkoutWorkerPool"
  }[10m]
)
```

`executor_queued_tasks` là Gauge; `deriv` cho **xu hướng số tasks chờ/giây** trong cửa sổ, không phải thông lượng enqueue/dequeue chính xác. Nếu tasks active luôn gần max, queue tăng và request latency cũng tăng, khả năng saturation của pool cao hơn nhiều so với việc chỉ nhìn `jvm_threads_live_threads`.

**Không dùng `rate(executor_queued_tasks[5m])`** như với Counter. Để tính throughput đã hoàn thành:

```promql
rate(
  executor_completed_tasks_total{
    job="api",
    name="checkoutWorkerPool"
  }[5m]
)
```

Đơn vị tasks/s nếu metric đó thực sự là Counter. So tốc độ hoàn thành với arrival rate (nếu có) để đánh giá vì sao queue tăng; chỉ có completed rate mà không có arrival rate thì chưa xác định đầy đủ.

## 15. Tomcat request threads và các pool phụ thuộc

Khi Spring Boot dùng embedded Tomcat và connector metrics được bật, có thể xuất:

```text
tomcat_threads_busy_threads
tomcat_threads_current_threads
tomcat_threads_config_max_threads
```

Trong một số phiên bản/cấu hình, các metrics Tomcat cần MBean registry được bật; kiểm tra `server.tomcat.mbeanregistry.enabled` và output thực tế thay vì giả định tồn tại.

### 15.1. Busy / max thread ratio

```promql
100 *
tomcat_threads_busy_threads{
  job="api"
}
/
on (job, instance, name)
tomcat_threads_config_max_threads{
  job="api"
}
```

Thay nhãn `name`/`connector` theo **labels thực tế**; nếu một version không có `name` ở cả hai phía, cần chỉnh khóa ghép phù hợp. Đừng vô ý gộp nhiều connectors rồi ghép many-to-many.

Nếu busy/max cao trong một khoảng dài **cùng HTTP latency cao**, có thể nghi thread-pool pressure. Nhưng nguyên nhân thật có thể là downstream HTTP timeouts, JDBC pool exhaustion, file I/O, locks hoặc GC pause — cần kết hợp nhiều tín hiệu.

### 15.2. Kết hợp với HikariCP khi dùng JDBC

Nếu ứng dụng dùng HikariCP có thể xuất:

```promql
hikaricp_connections_active{job="api"}
```

```promql
hikaricp_connections_pending{job="api"}
```

```promql
hikaricp_connections_max{job="api"}
```

Kịch bản **Tomcat busy cao + Hikari pending tăng + Hikari active gần max** gợi ý bottleneck connection pool; không nên vội tăng Tomcat threads vì có thể khiến nhiều requests cùng chờ database hơn. Xem cả database latency, query plans, connection timeout và sizing theo workload.

### 15.3. Virtual threads và các mô hình không dùng fixed thread pools

Với Java virtual threads hoặc reactive event loops, `jvm_threads_live_threads` không đủ để đánh giá mọi đơn vị công việc đang chờ. Virtual thread lifecycle, pinning, carrier threads và scheduler metrics cần nguồn đo bổ sung thích hợp; reactive applications thường phải xem **event loop queue/blocking operations**.

Không lấy ngưỡng `tomcat_busy/max > 80%` từ một ứng dụng blocking synchronous rồi áp y nguyên cho ứng dụng dùng virtual threads/reactive stack. Chọn metrics theo **concurrency model** đang chạy.

## 16. Phối hợp ba nhóm tín hiệu để phân loại tình huống

Một bảng điều tra nhanh:

| Heap | GC | Threads/pool | Latency | Giả thuyết ưu tiên |
|---|---|---|---|---|
| Used cao, sau GC giảm mạnh | Pause tần suất tăng, mean vẫn thấp | Pool ổn định | Có thể tăng nhẹ | Allocation cao nhưng reclaim hoạt động; xem allocation/capacity |
| Old Gen/live data tăng qua nhiều chu kỳ | Pause time và frequency tăng | Threads có thể bình thường | Tăng | Retained objects, cache/backlog, heap pressure; cần JFR/heap analysis |
| Heap ổn định | GC thấp | Active/max gần 100%, queued tăng | Tăng mạnh | Executor saturation, blocking I/O hoặc downstream bottleneck |
| Heap ổn định | GC thấp | BLOCKED threads tăng rõ | Tăng | Lock contention; cần thread dump/JFR |
| Heap không cao | GC bình thường | Tomcat busy cao, Hikari pending cao | Tăng | JDBC pool bottleneck hoặc DB chậm |
| Heap thấp nhưng RSS/container memory tăng | GC bình thường | Thread count tăng | Có thể tăng | Thread stacks, direct/native memory, leak ngoài heap |
| Heap/GC/pool đồng loạt biến mất | Không có metric | Không có metric | Dashboard rỗng | Scrape/target/staleness/missing metrics, **không mặc định khỏe** |

Bảng là **bản đồ giả thuyết**, không phải chẩn đoán chắc chắn. Ví dụ “GC cao + latency cao” có thể là **hệ quả** của traffic tăng, nhưng cũng có thể pause trực tiếp ảnh hưởng request. Cần đặt cùng timestamp, instance, quy mô traffic và sự kiện deployment để tìm quan hệ nhân quả.

### 16.1. Bắt đầu từ một JVM cụ thể, không trộn toàn cụm

```promql
# RSS/heap/GC/thread signals cùng một instance khi có metric tương ứng.
jvm_memory_used_bytes{job="spring-boot-jvm",instance="checkout-1:8080",area="heap"}
```

```promql
jvm_gc_pause_seconds_count{job="spring-boot-jvm",instance="checkout-1:8080"}
```

```promql
jvm_threads_live_threads{job="spring-boot-jvm",instance="checkout-1:8080"}
```

**Đừng cộng số thread của nhiều JVM rồi kết luận một pool bão hòa.** Với nhiều JVM, nên tính áp lực **theo instance** trước, sau đó dùng `topk`/`max by(job)` để chọn JVM tệ nhất hoặc xem phân phối giữa replicas.

## 17. Chiều thời gian: sampling, lookback và Counter reset

### 17.1. Các Gauge phản ánh trạng thái tại lúc scrape

`jvm_memory_used_bytes`, `jvm_threads_live_threads`, `executor_queued_tasks` và `tomcat_threads_busy_threads` là Gauge. Chúng có thể lên xuống giữa các lần scrape, và spike ngắn hơn `scrape_interval` có thể bị bỏ lỡ.

```promql
# Đỉnh số threads live được quan sát qua các lần scrape trong một giờ.
max_over_time(
  jvm_threads_live_threads{job="spring-boot-jvm"}[1h]
)
```

```promql
# Đỉnh queue depth của một executor trong 30 phút.
max_over_time(
  executor_queued_tasks{job="api",name="checkoutWorkerPool"}[30m]
)
```

Đây là **max của những samples đã được scrape**, không bảo đảm bắt mọi spike. Đừng dùng `increase()` để “tính số threads đã tạo” từ Gauge live threads: metric có thể giảm khi threads kết thúc.

### 17.2. GC Counter phải tính rate/increase trước khi tổng hợp

```promql
# Đúng: xử lý reset riêng theo từng cause/action series.
sum by (job, instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
```

Nếu nhiều JVM restart, Counter reset ở thời điểm khác nhau. Không cộng Counter raw trước rồi dùng `rate` lên tổng qua một subquery: có thể che resets riêng lẻ.

### 17.3. Dữ liệu vắng khác giá trị 0

```promql
up{job="spring-boot-jvm"} == 0
```

Chỉ phát hiện targets **được Prometheus scrape nhưng lần scrape thất bại**. Nếu target bị remove khỏi service discovery hoặc label drop, `up` có thể **không còn series**; muốn phát hiện thiếu một trong nhiều replicas phải có **expected inventory**.

```promql
absent(up{job="spring-boot-jvm"})
```

Biểu thức trên chỉ phát hiện khi **không còn bất kỳ `up` series** của job; không phát hiện mất một replica nếu job vẫn có target khác.

Với `rate(jvm_gc_pause_seconds_count[5m])`, một JVM mới khởi động hoặc metric chỉ xuất khi có GC pause có thể **chưa có đủ mẫu** để tính. Empty vector không phải “0 GC/s”. Khi làm dashboard/alerting, phân biệt:

- `0`: Counter rate có sample, nhưng không tăng.
- **Empty vector**: không có series đủ dữ liệu hoặc selector không khớp.
- **NaN/Inf**: phép toán float không hữu hạn, thường do chia 0.

Không đặt `or vector(0)` lên mọi query để lấp “no data”: làm vậy có thể che scrape failure hoặc tạo một series **không có `job`/`instance`**.

## 18. Cardinality và chi phí PromQL của hệ JVM

Một số metrics JVM có nhãn `id` (memory pool), `action` và `cause` (GC pause), `state` (thread state), `name` (executor/connector). Chúng thường có cardinality thấp hơn nhãn như `request_id`, nhưng vẫn cần kiểm soát:

| Nhãn | Thường ổn định? | Lưu ý |
|---|---|---|
| `job`, `instance` | Có, theo scrape target | Instance churn khi pods thay, nên đặt tên nhất quán |
| `area` | Ít giá trị | Heap vs non-heap |
| `id` memory pool | Một số giá trị theo JVM/GC | Khác JVM/collector; không hardcode cho mọi service |
| `action`/`cause` GC | Một số giá trị theo collector | Không dùng giá trị từ một JDK để áp máy khác |
| `state` JVM thread | Tập hữu hạn | Đọc tên thực trước khi lọc |
| `name` executor | Tùy số pool | Tránh tên động theo request/customer |
| `route`/`uri` HTTP | Có thể lớn nếu không chuẩn hóa | Dùng route template, không dùng raw URL |

### 18.1. Chọn nhóm trước khi tính alert

**Tốt:**

```promql
sum by (job, instance) (
  rate(jvm_gc_pause_seconds_sum{job="spring-boot-jvm"}[5m])
)
```

Tạo một giá trị pause duty per JVM, cộng qua `cause` và `action`. Nếu không chỉ định `by(job,instance)`, một tổng chung cho toàn cụm sẽ khó diễn giải và có thể vượt 100% khi nhân phần trăm.

### 18.2. Thận trọng với query rộng

```promql
# Không nên dùng làm panel refresh liên tục trên mọi metric.
{__name__=~"jvm_.*"}
```

Chọn mọi metric family JVM có thể trả nhiều loại sample/units và nhiều series, không phải một chỉ số thống nhất. Hãy truy vấn **mỗi metric name cần thiết** và giữ đúng labels sau aggregation.

### 18.3. Recording rules giảm lặp lại phép tính

Nếu 20 dashboards đều tính cùng GC pause duty mỗi 15 giây, có thể ghi sẵn query bằng recording rule theo chu kỳ một phút; nhưng recording rule tạo thêm series được lưu vào TSDB, có chi phí RAM/retention và độ trễ theo evaluation cadence.

## 19. Recording rules dùng lại cho JVM operations

Một cấu hình minh họa với ba rules:

```yaml
groups:
  - name: jvm-operational-signals
    interval: 1m
    rules:
      - record: instance:jvm_heap_used_committed:ratio
        expr: |
          sum by (job, instance) (
            jvm_memory_used_bytes{area="heap"}
          )
          /
          sum by (job, instance) (
            jvm_memory_committed_bytes{area="heap"}
          )

      - record: instance:jvm_gc_pause:seconds_per_second5m
        expr: |
          sum by (job, instance) (
            rate(jvm_gc_pause_seconds_sum[5m])
          )

      - record: instance:jvm_gc_pause:events_per_second5m
        expr: |
          sum by (job, instance) (
            rate(jvm_gc_pause_seconds_count[5m])
          )
```

**Giải thích các rules:**

- `instance:jvm_heap_used_committed:ratio` là tỷ lệ used/committed **0–1**, không phải used/Xmx.
- `instance:jvm_gc_pause:seconds_per_second5m` là tổng pause seconds trong một giây theo cửa sổ 5m, không phải GC CPU%.
- `instance:jvm_gc_pause:events_per_second5m` là số events/s.

**Trước khi dùng production:** lọc theo `job`/`environment` thích hợp, tránh recording rule vô tình tạo series cho mọi namespace hoặc duplicate targets. Kiểm tra quy ước tên nội bộ và labels đã được giữ/bỏ; đặt thứ tự rule evaluation khi có rules phụ thuộc.

## 20. Alerting rules có điều kiện và giới hạn

Các thresholds sau **chỉ minh họa**. Không có một ngưỡng heap/GC/thread duy nhất phù hợp cho mọi JDK, GC, workload, Xmx hay mô hình thread pool.

### 20.1. GC pause duty cao kéo dài

```yaml
groups:
  - name: jvm-gc-alerts
    interval: 1m
    rules:
      - alert: JvmGcPauseDutyHigh
        expr: |
          instance:jvm_gc_pause:seconds_per_second5m{
            job="spring-boot-jvm"
          } > 0.15
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "GC pause time cao trên {{ $labels.instance }}"
          description: "Tổng thời gian GC pause > 15% khoảng quan sát trong 15 phút."
```

Nếu 0.15 nghĩa là 15% wall time theo metric đang dùng, **đừng đổi thành “GC CPU >15%”** trong annotation. Phải kiểm tra mức tải/latency cùng JVM và GC implementation trước khi paging.

### 20.2. Heap used/committed cao không phải leak

```yaml
groups:
  - name: jvm-heap-alerts
    rules:
      - alert: JvmHeapCommittedPressureHigh
        expr: |
          instance:jvm_heap_used_committed:ratio{
            job="spring-boot-jvm"
          } > 0.90
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Heap used/committed cao trên {{ $labels.instance }}"
          description: "Heap đã dùng >90% heap đã committed trong 15 phút; không đồng nghĩa >90% Xmx."
```

Tỷ lệ used/committed cao có thể bình thường khi JVM commit heap linh hoạt hoặc workload tạo objects nhanh, nhất là khi GC giải phóng đủ. Nên **kết hợp** mức used/Xmx có nguồn max tin cậy, GC pause duty, after-GC occupancy và OOM/restart signals trước khi quyết định sự cố memory.

### 20.3. Executor gần saturation và queue tăng

Nếu có metric của executor thực:

```yaml
groups:
  - name: executor-alerts
    rules:
      - alert: ExecutorQueuePressure
        expr: |
          (
            executor_active_threads{
              job="api",
              name="checkoutWorkerPool"
            }
            /
            on (job, instance, name)
            executor_pool_max_threads{
              job="api",
              name="checkoutWorkerPool"
            }
          ) > 0.90
          and on (job, instance, name)
          (
            executor_queued_tasks{
              job="api",
              name="checkoutWorkerPool"
            } > 100
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Executor {{ $labels.name }} chịu áp lực trên {{ $labels.instance }}"
          description: "Worker utilization >90% và queue >100 trong 10 phút."
```

Alert này chỉ có ý nghĩa khi `active_threads` và `max_threads` được đo đúng theo pool, denominator dương và labels đủ để ghép một-một. Với unbounded queues hoặc executor không có capacity “max” rõ ràng, cần thiết kế ngưỡng khác. Ngưỡng 100 queued tasks phải đặt theo **thời gian xử lý kỳ vọng** và SLO, không sao chép nguyên.

### 20.4. Missing data phải có đường cảnh báo riêng

Một số rules chỉ đánh giá khi có series. Nếu toàn bộ JVM metrics biến mất, alert `heap_ratio > 0.9` cũng **không còn phần tử** và có thể không fire.

```yaml
groups:
  - name: jvm-coverage-alerts
    rules:
      - alert: JvmTargetScrapeDown
        expr: up{job="spring-boot-jvm"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus scrape thất bại: {{ $labels.instance }}"

      - alert: JvmJobCompletelyMissing
        expr: absent(up{job="spring-boot-jvm"})
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Không còn up series nào của JVM job"
```

`absent(...)` chỉ phát hiện **cả job biến mất**, không phát hiện thiếu một trong nhiều replicas. Muốn alert theo expected replicas, cần so Service Discovery/Deployment inventory với `up`. Đồng thời, `up=1` chưa chứng minh tất cả JVM metrics đều xuất; metric binder có thể bị tắt hoặc metric relabeling drop.

## 21. Grafana dashboard đề xuất: cùng một JVM, nhiều chiều bằng chứng

**Không thiết kế dashboard chỉ gồm một gauge heap%.** Để phân loại hiện tượng, bố trí các nhóm panel theo luồng điều tra:

| Panel | Query hoặc đại lượng | Đơn vị / điểm cần chú ý |
|---|---|---|
| Target coverage | `up{job="spring-boot-jvm"}` | 0/1 và đối chiếu số replicas kỳ vọng |
| Heap used | `sum by(job,instance)(jvm_memory_used_bytes{area="heap"})` | Bytes, hiển thị MiB/GiB |
| Heap committed | `sum by(job,instance)(jvm_memory_committed_bytes{area="heap"})` | Bytes |
| Heap used / committed | Rule `instance:jvm_heap_used_committed:ratio` | Ratio 0–1, panel format percent |
| Heap pools | `jvm_memory_used_bytes{area="heap"}` | Theo `id`, xem Eden/Survivor/Old Gen |
| Non-heap | `jvm_memory_used_bytes{area="nonheap"}` | Theo `id` |
| Direct buffers | `jvm_buffer_memory_used_bytes{id="direct"}` | Bytes, có thể thiếu |
| GC pause duty | `100 * sum by(job,instance)(rate(jvm_gc_pause_seconds_sum[5m]))` | Percent theo nghĩa pause time |
| GC frequency | `sum by(job,instance)(rate(jvm_gc_pause_seconds_count[5m]))` | Events/s |
| GC mean pause | `sum(rate(_sum))/sum(rate(_count))` theo JVM | Seconds/pause, chỉ khi count rate dương |
| Allocation/promotion | `rate(jvm_gc_memory_allocated_bytes_total[5m])` / `rate(...promoted...` | Bytes/s |
| JVM thread counts | `jvm_threads_live_threads`, `jvm_threads_peak_threads` | Threads |
| Thread states | `jvm_threads_states_threads` | Threads theo state |
| Executor pressure | `executor_active_threads`, `executor_queued_tasks` | Workers/tasks |
| HTTP latency/errors | p95 histogram, error ratio, request rate | So cùng job/instance/time range |

**Nhóm labels đề xuất:** dùng variables `job`, `instance` và `environment`, nhưng chỉ thêm `environment` vào query nếu nhãn thực sự được ingest. Đảm bảo mỗi panel dùng cùng datasource và cùng time range. Với values lớn, dùng units Grafana phù hợp; không nhân `100` trong PromQL rồi lại format kết quả 0–1 thành percent.

### 21.1. Đồng bộ thời điểm khi điều tra

Ví dụ một sự kiện:

```text
12:00 deploy version mới
12:03 allocation rate tăng
12:04 GC frequency tăng
12:05 HTTP p95 latency tăng
12:07 executor queue tăng
12:10 CPU throttling/requests timeout
```

Đây là **kịch bản minh họa**, không đủ chứng minh GC là nguyên nhân của mọi latency. Một thay đổi downstream có thể làm threads đợi lâu, tăng object retention rồi kéo theo GC. Cần xem thứ tự thời gian, GC logs, traces và thread dumps.

## 22. Runbook: từ triệu chứng tới công cụ kiểm chứng

### Tình huống A — Heap used tăng, GC dày

1. Chọn đúng `instance` có heap tăng, xác nhận `up` và các pool metrics vẫn scrape tốt.
2. So `heap used` và `committed`, kiểm tra dữ liệu max/Xmx thật; chú ý `max=-1` của pools.
3. Xem `jvm_gc_pause_seconds_count`/`_sum` theo instance và cause/action; tính GC frequency và pause duty.
4. Nếu có allocation/promoted/live data metrics, xem chúng có cùng xu hướng và có đủ samples.
5. Xem GC logs/JFR để biết collection types, allocation hotspots và post-GC occupancy.
6. Nếu nghi giữ objects, cân nhắc heap histogram hoặc heap dump **trong môi trường/quy trình an toàn**: heap dump có thể lớn, nhạy cảm và tạo tải/pauses.
7. Không tăng `-Xmx` như “cách chữa” mặc định trước khi xác định vấn đề; có thể chỉ chuyển áp lực sang RAM container.

### Tình huống B — Latency tăng nhưng heap/GC bình thường

1. Xem `jvm_threads_live_threads`, `jvm_threads_states_threads` và các pool metrics có tồn tại.
2. Với executor/Tomcat, kiểm tra active/max, busy/max và queue depth.
3. So throughput, HTTP latency, Hikari pending, DB/network timeouts, CPU saturation và thread states.
4. Nếu `BLOCKED` tăng, thu thập **thread dump** hoặc JFR; xác định lock owner và stack trace.
5. Nếu `WAITING` cao nhưng queue nhỏ và latency bình thường, có thể các workers chỉ idle.
6. Không vội tăng max threads: tăng concurrency có thể làm database, remote service hoặc JVM heap chịu áp lực lớn hơn.

### Tình huống C — Container gần OOM nhưng heap used thấp

1. Kiểm tra cgroup/container memory, RSS/process memory và limit.
2. Xem non-heap pools, direct buffer metrics, thread count và stack size.
3. Nếu đã bật JVM Native Memory Tracking (NMT) từ trước, dùng `jcmd` phù hợp để xem nhóm native allocations.
4. Kiểm tra heap dump/live sets chỉ khi phù hợp; một heap dump không thể giải thích toàn bộ native memory.
5. So restart/OOM events với JVM memory chart để xác định liệu tiến trình bị kill trước khi GC có cơ hội hoạt động.

### Công cụ ngoài Prometheus

```bash
# Ví dụ lệnh điều tra trên host/container nơi JVM chạy.
# Chỉ thực hiện khi có quyền và hiểu tác động hiệu năng, bảo mật.
jcmd <PID> Thread.print
jcmd <PID> GC.heap_info
```

`jcmd Thread.print` giúp xem stack/thread state ở một thời điểm; `GC.heap_info` cung cấp thông tin heap theo JVM/JDK cụ thể. Java Flight Recorder (JFR) cho phép xem allocation/GC/lock events theo thời gian; GC logs có chi tiết GC pauses. **Đừng tự động chạy heap dump/class histogram trong production giờ cao điểm** vì có thể gây pause, tiêu disk/RAM và chứa dữ liệu nhạy cảm.

## 23. Lỗi truy vấn và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Heap max ratio âm/vượt 100% | `jvm_memory_max_bytes=-1` hoặc cộng pools không đồng nhất | Kiểm tra pool max, dùng nguồn Xmx đáng tin, phân biệt used/committed |
| `rate(jvm_memory_used_bytes[5m])` cho kết quả khó hiểu | Đang áp Counter rate lên Gauge | Xem Gauge trực tiếp, dùng `deriv`/`delta` cho xu hướng nếu cần |
| GC event rate = empty | Counter chưa xuất, không đủ samples, scrape gap | Kiểm tra endpoint, `up`, tên metric và timestamp |
| GC mean = NaN | `_count` rate 0 và `_sum` rate 0 | Hiển thị N/A, lọc count rate dương |
| GC mean rất cao sau reset | Cửa sổ thiếu mẫu, labels thay, dữ liệu không nhất quán | So raw Counter samples và windows |
| GC “CPU%” rất cao | Đang cộng pause seconds/s của nhiều JVM | Group theo `job,instance`; gọi là pause duty, không phải CPU |
| Histogram pause p95 rỗng | Exporter không có `_bucket`/native histogram | Kiểm tra `# TYPE` và cấu hình Timer |
| Allocation rate không tồn tại | Binder/GC implementation không xuất Counter đó | Kiểm tra metric list, không đoán tên |
| Old Gen id selector rỗng | JVM không dùng G1 hoặc pool label khác | Query toàn `jvm_memory_used_bytes{area="heap"}` |
| Hikari pending cao, Tomcat threads bận | JDBC pool bị chặn/downstream | Điều tra DB, không chỉ tăng Tomcat max |
| `WAITING` threads tăng | Workers chờ việc hoặc chờ resource | Phân biệt idle với blocked bằng thread dumps/queue/latency |
| BLOCKED count = empty | Label `state` sai hoặc metric chưa xuất | Xem các giá trị nhãn `state` thực |
| `executor_*` vắng | Executor chưa được bind hoặc tên metric khác | Instrument pool, kiểm tra Micrometer binder |
| `executor_active/max` empty | Nhãn pool hai phía không ghép | So labelsets, chọn `on(job,instance,name)` đúng |
| Dashboard khỏe khi JVM mất | Alert chỉ so ngưỡng, không có coverage | Thêm `up`/inventory, không fill mọi null bằng 0 |
| Metric duplicates/cardinality cao | Nhiều scrape jobs hoặc dynamic tags | Kiểm tra targets, relabeling, labels và nguồn instrumentation |

### 23.1. Checklist debug từng tầng

1. **Target:** `up` có 1/0/không có series? Có bao nhiêu targets mong đợi?
2. **Source:** metric có xuất ở `/actuator/prometheus` không? `# TYPE` và units?
3. **Labels:** `job`, `instance`, `area`, `id`, `action`, `cause`, `state`, `name` có đúng?
4. **Type:** Gauge xem giá trị/xu hướng; Counter dùng `rate`/`increase`; histogram tính đúng loại.
5. **Group:** xem từng instance/pool rồi mới sum, đừng trộn JVMs trong một phần trăm.
6. **Time:** scrape interval có đủ samples trong `[5m]`? Target mới restart hay stale?
7. **Correlate:** GC pressure có đi cùng heap/latency? Thread pressure có đi cùng queue/backlog?
8. **Verify:** dùng JFR/GC logs/thread dumps khi PromQL mới cho giả thuyết.
9. **Alert:** ngưỡng có baseline, `for`, expected inventory và missing-data path không?

## 24. Bài thực hành A — kiểm kê JVM metrics và loại mẫu

### Môi trường

Cần một Prometheus Server có scrape ứng dụng Java/Spring Boot, hoặc một hệ thống lab tương đương. Có thể thay `job="spring-boot-jvm"` bằng job có thật và chỉ dùng những metrics đang xuất. Không cần thay production instrumentation chỉ để thực hành.

1. Chạy `up{job="spring-boot-jvm"}`, ghi lại số instances có dữ liệu.
2. Mở exporter endpoint, xác nhận `# TYPE` của `jvm_memory_used_bytes`, `jvm_gc_pause_seconds` và `jvm_threads_live_threads`.
3. Truy vấn `jvm_memory_used_bytes{area="heap"}`, ghi lại tất cả `id` thực tế.
4. Truy vấn `jvm_memory_max_bytes{area="heap"}` và tìm các pools trả `-1` nếu có.
5. Truy vấn `jvm_gc_pause_seconds_count`; ghi lại `action` và `cause`, kiểm tra Counter có tăng qua vài lần scrape.
6. Truy vấn `jvm_threads_states_threads` để biết **tên nhãn state**, không đoán.
7. Ghi lại metrics nào không tồn tại và giả thuyết nguyên nhân; **không coi không có metric = không có hoạt động**.

### Mẫu kết quả cần ghi

| Nhóm | Metric có thật? | Đơn vị | Labels quan sát | Kiểu |
|---|---|---|---|---|
| Heap | `jvm_memory_used_bytes` | bytes | `job,instance,area,id` | Gauge |
| GC pause | `jvm_gc_pause_seconds_count` | events | `job,instance,action,cause` | Counter |
| GC pause sum | `jvm_gc_pause_seconds_sum` | seconds | `job,instance,action,cause` | Counter-like sum |
| Threads | `jvm_threads_live_threads` | threads | `job,instance` | Gauge |
| Thread states | `jvm_threads_states_threads` | threads | `job,instance,state` | Gauge |
| Executor | `executor_active_threads` | threads | `job,instance,name` | Gauge nếu được bind |

## 25. Bài thực hành B — tính tay heap và GC

### Phần 1: heap committed ratio

JVM A có:

```text
Heap used = 2.4 GiB
Heap committed = 3.0 GiB
JVM -Xmx = 4.0 GiB (đã được xác minh độc lập)
```

Hãy tính:

- Used/committed = `2.4/3.0 = 0.80`, tức **80%**.
- Used/Xmx = `2.4/4.0 = 0.60`, tức **60%**.
- Nếu một MemoryPoolMXBean báo max = `-1`, tại sao không được cộng -1 vào mẫu số?

**Đáp án:** 80% phản ánh vùng committed đang dùng; 60% phản ánh heap limit được xác minh. Hai thông số có mục đích khác nhau, và `max=-1` nghĩa là **không xác định**, không phải số byte có thể cộng.

### Phần 2: GC events, mean pause và pause duty

Trong 5 phút quan sát, một JVM có:

```text
GC pause count tăng 120 events
GC pause sum tăng 18 giây
Elapsed wall time = 5 phút = 300 giây
```

Tính:

| Đại lượng | Phép tính | Kết quả |
|---|---|---|
| GC events/s | 120 / 300 | 0.4 events/s |
| Mean GC pause | 18 / 120 | 0.15 s = 150 ms |
| Pause duty ước lượng | 18 / 300 | 0.06 = 6% |

**Giải thích:** mean 150ms không có nghĩa p95 là 150ms. Nếu không có `_bucket`/native histogram hoặc raw GC event durations, không thể tính p95 từ mỗi `_sum`/`_count`. Pause duty 6% không đồng nghĩa GC tiêu thụ đúng 6% CPU.

## 26. Bài thực hành C — phân biệt vấn đề GC và thread pool

### Kịch bản 1: áp lực GC

```text
checkout-1:
  heap used/committed: từ 60% → 94%
  GC pause duty: từ 2% → 22%
  GC pause events/s: từ 0.1 → 0.8
  Tomcat busy/max: ổn định khoảng 45%
  HTTP p95: tăng từ 120ms → 650ms
```

**Câu hỏi:** tín hiệu nào củng cố giả thuyết GC pressure? Bạn cần thêm metric nào trước khi nghi memory leak? Cần công cụ gì để xác nhận collectors/cause/allocation?

**Định hướng:** heap pressure **đi cùng** pause duty/frequency và latency tăng là lý do hợp lý để xem GC logs/JFR, Old Gen/live data, allocation/promotion và heap max. Không kết luận memory leak chỉ vì used/committed 94%.

### Kịch bản 2: pool saturation

```text
checkout-2:
  heap used/committed: ổn định 55%
  GC pause duty: ổn định 1%
  executor active/max: 20/20
  executor queued tasks: từ 10 → 1.200
  Hikari pending: tăng
  HTTP p95: từ 150ms → 1.800ms
```

**Câu hỏi:** vì sao tăng `-Xmx` chưa chắc giúp? Bạn cần kiểm tra loại thread đang blocked/waiting và connection pool ra sao?

**Định hướng:** ưu tiên tìm bottleneck downstream/DB hoặc mức concurrency không tương thích; kiểm tra active/max, pool queue, thread dumps, Hikari pending và tracing. Tăng heap đơn thuần không giải quyết hàng đợi đang tăng.

### Kịch bản 3: RSS tăng, heap ổn định

```text
checkout-3:
  heap used: gần như không đổi
  GC frequency: bình thường
  process RSS: tăng nhiều giờ
  direct buffer used: tăng
  JVM live threads: tăng chậm
```

**Định hướng:** ưu tiên điều tra native/direct allocations và thread stacks, có thể dùng NMT/JFR khi được bật. Không kết luận JVM heap leak từ RSS đơn thuần.

## 27. Bài thực hành D — dựng bốn truy vấn phục vụ runbook

Từ Prometheus đang chạy, viết và lưu lại **bốn biểu thức**:

**1. Heap used/committed theo instance**

```promql
sum by (job, instance) (
  jvm_memory_used_bytes{area="heap"}
)
/
sum by (job, instance) (
  jvm_memory_committed_bytes{area="heap"}
)
```

**2. GC pause mean chỉ khi có events**

```promql
(
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_sum[5m])
  )
  /
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_count[5m])
  )
)
and on (job, instance)
(
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_count[5m])
  ) > 0
)
```

**3. Blocked threads theo instance**

```promql
jvm_threads_states_threads{state="blocked"}
```

**4. Executor queue pressure (nếu exporter có metric)**

```promql
executor_queued_tasks{name="checkoutWorkerPool"}
```

Với mỗi query, hãy ghi: **đơn vị**, nhóm nhãn kết quả, điều kiện để query có dữ liệu, một giả thuyết có thể kiểm tra và ít nhất một nguyên nhân kết quả **không đủ chứng minh** giả thuyết ấy. Nếu một metric không xuất, chọn nguồn thay thế có ý nghĩa hoặc ghi rõ “không có instrumentation”, đừng đặt một giá trị giả bằng zero.

## 28. Câu hỏi kiểm tra

1. **Heap used/committed = 90% có nghĩa used/Xmx = 90% không?** Không; committed có thể nhỏ hơn Xmx.
2. **`jvm_memory_max_bytes=-1` nghĩa là còn 1 byte memory không?** Không; nghĩa là max không xác định ở pool đó.
3. **Có dùng `rate(jvm_memory_used_bytes[5m])` để đo allocation rate không?** Không; đó là Gauge, không phải Counter.
4. **`rate(jvm_gc_pause_seconds_count[5m])` cho đơn vị gì?** Pause events/s.
5. **`rate(jvm_gc_pause_seconds_sum[5m])` đo GC CPU hay pause time?** Tốc độ cộng pause seconds, không phải CPU time.
6. **Mean GC pause tính thế nào?** `sum(rate(_sum)) / sum(rate(_count))` trên cùng phạm vi labels, khi count rate > 0.
7. **Có thể suy p95 pause chỉ từ `_sum`/`_count` không?** Không; cần dữ liệu phân phối/histogram.
8. **Nhiều JVM threads ở WAITING có phải deadlock không?** Không; idle workers thường đợi.
9. **`jvm_threads_live_threads` có cho biết riêng pool checkoutWorkerPool bão hòa không?** Không; cần executor/pool metrics.
10. **Bộ nhớ process RSS tăng nhưng heap used ổn định cần nghi gì?** Non-heap/native/direct buffers, stacks hoặc memory ngoài heap; cần điều tra nguồn khác.
11. **`up=0` có phát hiện một target đã biến mất hoàn toàn khỏi discovery không?** Không; phải đối chiếu inventory/Service Discovery.
12. **Đâu là quan hệ nguyên nhân–kết quả chắc chắn từ “GC pause duty tăng cùng HTTP p95”?** Chưa thể kết luận chắc chắn; cần GC logs/JFR/traces, cùng timestamps và workload.

## 29. Checklist trước khi đưa giám sát JVM lên production

| Hạng mục | Tiêu chí đạt |
|---|---|
| Instrumentation | Có Actuator/Micrometer Prometheus registry và đúng binder/metric type |
| Kết nối scrape | Endpoint an toàn, `up` và Targets được giám sát |
| Labels | `job`/`instance` đủ phân biệt JVM, môi trường không bị trộn |
| Metric names | Đã xác nhận `# TYPE`, các suffix và tag values từ exporter |
| Heap | Phân biệt used/committed/max; xử lý pool max không xác định |
| Non-heap | Có Metaspace/Code Cache/direct buffers hoặc ghi rõ thiếu dữ liệu |
| Memory limit | Có nguồn Xmx/container limit tin cậy khi muốn đánh giá ceiling |
| GC | `rate`/`increase` trên `_sum`/`_count`, đúng đơn vị seconds/events |
| GC mean | Chỉ chia khi count rate dương, tránh hiểu NaN là 0 |
| GC p95 | Chỉ dùng histogram buckets/native samples có thật, không suy từ mean |
| Allocation/promotion | Xác nhận metric do collector/JDK hỗ trợ và cách đo |
| Thread states | Đọc nhãn `state` thực tế, không coi mọi WAITING là lỗi |
| Thread pools | Có active/max/queue/throughput riêng của executor hoặc connector |
| Cross-signals | Có HTTP p95, request rate, errors, downstream/DB metrics cùng timestamp |
| Missing data | Có scrape và expected inventory alerts, không fill null bằng zero |
| Alerting | Baseline/ngưỡng phù hợp workload, `for` và runbook xác minh |
| Performance | Cửa sổ rate đủ samples, cardinality được kiểm soát, recording rules khi cần |
| Diagnostics | Có quy trình JFR/GC log/thread dump/heap dump an toàn |
| Validation | Đã diễn tập cả GC-pressure, pool-pressure và memory ngoài heap |

## 30. Tài liệu tham khảo

- [Micrometer — JVM metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html): các binder bộ nhớ, GC, threads và metrics JVM; kiểm tra tên/khả năng theo phiên bản.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): cách Timer xuất count, total time và histogram/percentiles.
- [Micrometer — Monitoring ExecutorService](https://docs.micrometer.io/micrometer/reference/reference/jvm.html): các binder/metrics executor trong hệ Micrometer.
- [Micrometer — Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): output Prometheus, registry/client/version.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, JVM metrics, Tomcat/Hikari/executor instrumentation, cấu hình distribution.
- [Spring Boot — Exposing Prometheus metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.prometheus): Actuator endpoint và tích hợp Prometheus.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `deriv`, `max_over_time`, `histogram_quantile`.
- [Prometheus — Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): `sum by(job,instance)`, `topk` và grouping.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, staleness, lookback và selectors.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tiền tính các biểu thức tốn tài nguyên.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels, annotations và semantics của alert.
- [OpenJDK — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder.html): thu thập/sử dụng JFR events để điều tra.
- [OpenJDK — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): các lệnh kiểm tra JVM với lưu ý quyền và overhead.

**Ghi nhớ:** Bộ nhớ JVM cần được đọc qua **used, committed, max có ý nghĩa, heap/non-heap/native**. GC cần ít nhất hai tín hiệu **`_count` và `_sum`** để tách frequency, pause duty và mean pause; muốn p95 phải có histogram. Threads cần tách **JVM thread states** với **executor/Tomcat pool saturation**, và không xem WAITING là deadlock. Mọi phép đo phải giữ đúng `job`/`instance`, đúng loại Gauge/Counter, theo dõi missing data và được đặt cạnh throughput/latency/errors. PromQL là công cụ khoanh vùng; GC logs, JFR, thread dumps và dữ liệu downstream mới giúp kiểm chứng nguyên nhân gốc.
