# Tổ chức panel JVM, heap, GC và luồng có ngữ cảnh

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mối quan hệ giữa JVM process, heap, non-heap memory, garbage collection (GC), thread và hiệu năng ứng dụng Java.
- Thiết kế dashboard Grafana theo luồng đọc từ **sức khỏe process → bộ nhớ → GC → threads → tín hiệu ứng dụng**, có service, environment, instance và phiên bản runtime làm ngữ cảnh.
- Phân biệt heap used, committed, max; non-heap memory; memory pools; direct buffers và container memory.
- Chọn đúng panel, đơn vị, aggregation và PromQL cho memory usage, GC frequency/pause, thread count/state và CPU.
- Nhận diện xu hướng heap sau GC, GC pause tăng, thread pool bất thường, blocked threads và nguy cơ cạn tài nguyên.
- Phân biệt metric naming của Micrometer với JMX Exporter và xác minh schema thực tế trước khi sao chép query.
- Tổ chức variables, repeated panels, transformations và data links để chuyển từ service overview sang instance cụ thể.
- Kết hợp JVM metrics với logs, GC logs, traces và Kubernetes/container metrics để điều tra nguyên nhân.
- Thiết kế cảnh báo theo baseline và thời gian duy trì, tránh đặt ngưỡng chung cho mọi ứng dụng.
- Ghi kết luận có ngữ cảnh, nêu rõ instance, workload, time range, metric semantics và giới hạn của dữ liệu.

## 1. Vì sao dashboard JVM cần có ngữ cảnh?

Một biểu đồ heap tăng không tự chứng minh memory leak. Thread count cao không tự chứng minh thread bị kẹt. GC pause dài có thể là triệu chứng của heap pressure, allocation burst, object retention hoặc workload thay đổi. Người vận hành cần xem các tín hiệu cùng nhau và biết **đang xem JVM nào, service nào, môi trường nào, workload nào và trong khoảng thời gian nào**.

Dashboard JVM tốt trả lời được những câu hỏi:

- Process có đang chạy và scrape có hoạt động không?
- Heap đang dùng bao nhiêu, đã commit bao nhiêu và giới hạn tối đa là bao nhiêu?
- Sau mỗi GC, heap có giảm về mức nền hay tiếp tục tăng?
- GC có chạy thường xuyên hơn hoặc pause lâu hơn bình thường không?
- Số threads và phân bố trạng thái có thay đổi không?
- CPU, container memory và request latency có cùng tăng không?
- Một instance cụ thể có khác biệt so với các replicas còn lại không?

Một dashboard chỉ có panel “Heap Used” thường thiếu ngữ cảnh. Người xem cần biết heap max, committed, GC activity, process uptime, instance và mức tải để diễn giải con số.

## 2. Mô hình quan sát JVM

JVM chạy bên trong một process của hệ điều hành hoặc container. Heap là vùng bộ nhớ dùng để cấp phát object; non-heap gồm các vùng như Metaspace và Code Cache. JVM còn quản lý threads, class loading, buffers và hoạt động runtime khác.

~~~mermaid
flowchart TD
    A["Java application process"] --> B["Heap memory"]
    A --> C["Non-heap memory"]
    A --> D["Threads"]
    A --> E["GC activity"]
    A --> F["CPU / uptime"]
    B --> G["Grafana JVM dashboard"]
    C --> G
    D --> G
    E --> G
    F --> G
    G --> H["Prometheus metrics"]
    G --> I["Loki logs / GC logs"]
    G --> J["Tempo traces"]
    G --> K["Container / host metrics"]
~~~

Metrics thường được thu thập qua Micrometer, JMX Exporter, OpenTelemetry hoặc exporter tương thích. Tên metric, labels và mức chi tiết phụ thuộc cách instrument.

### 2.1. Các nhóm tín hiệu

| Nhóm | Câu hỏi | Metric/nguồn thường gặp |
| --- | --- | --- |
| Process | JVM có sống và scrape được không? | up, process uptime, start time |
| Heap | Bộ nhớ heap đang dùng và còn khả dụng bao nhiêu? | used, committed, max theo area/pool |
| Non-heap | Metaspace/Code Cache có tăng bất thường không? | memory pools |
| GC | GC chạy bao nhiêu lần, pause bao lâu? | pause count/sum, collector metrics |
| Threads | Có bao nhiêu threads và trạng thái ra sao? | live, daemon, peak, state |
| CPU | Process có tiêu thụ CPU cao không? | process/system CPU |
| Buffers | Direct/mapped buffers có tăng không? | buffer memory/capacity |
| Runtime | JVM/JDK và instance nào đang chạy? | JVM info, version, labels |

Không phải mọi exporter đều cung cấp tất cả nhóm. Dashboard cần thể hiện rõ panel nào không có metric hoặc chưa được instrument.

## 3. Xác định nguồn metric trước khi viết PromQL

Một lỗi phổ biến là lấy query của Micrometer rồi áp dụng cho JMX Exporter, hoặc ngược lại. Hai nguồn có thể mô tả cùng một khái niệm nhưng tên metric và labels khác nhau.

### 3.1. Ví dụ Micrometer

Micrometer với Prometheus registry thường xuất các metric JVM như:

| Khái niệm | Tên thường gặp | Labels có thể gặp |
| --- | --- | --- |
| Heap/non-heap used | jvm_memory_used_bytes | area, id |
| Heap/non-heap committed | jvm_memory_committed_bytes | area, id |
| Heap/non-heap max | jvm_memory_max_bytes | area, id |
| GC pause timer | jvm_gc_pause_seconds_count, jvm_gc_pause_seconds_sum | action, cause |
| Live threads | jvm_threads_live_threads | thường không có pool label |
| Daemon threads | jvm_threads_daemon_threads | thường không có pool label |
| Peak threads | jvm_threads_peak_threads | thường không có pool label |
| Threads theo state | jvm_threads_states_threads | state |
| Buffer memory | jvm_buffer_memory_used_bytes | id |
| Buffer capacity | jvm_buffer_total_capacity_bytes | id |

Tên chính xác có thể thay đổi theo Micrometer version, registry và instrumentation. Kiểm tra Prometheus target/series thực tế.

### 3.2. Ví dụ JMX Exporter

JMX Exporter ánh xạ MBeans sang Prometheus metrics qua rules. Tên metric do cấu hình rules quyết định; ví dụ có thể thấy:

- jvm_memory_bytes_used
- jvm_memory_bytes_committed
- jvm_memory_bytes_max
- jvm_gc_collection_seconds_count
- jvm_gc_collection_seconds_sum
- jvm_threads_current
- jvm_threads_daemon

Đây chỉ là những tên thường gặp trong các cấu hình exporter mẫu, không phải schema bắt buộc. Rule tùy chỉnh có thể đổi tên, label và cách tổng hợp.

### 3.3. Kiểm tra metric thật trong Prometheus

Trước khi xây dashboard:

1. Mở Prometheus expression browser hoặc Grafana Explore với Prometheus.
2. Tìm prefix jvm_.
3. Mở một series và xem toàn bộ labels.
4. Xác nhận đơn vị, kiểu metric (counter, gauge, histogram/timer).
5. Kiểm tra metric có xuất hiện trên mọi instance không.
6. Ghi lại mapping labels cho service, environment, cluster, namespace và instance.

Không viết panel dựa trên một metric name giả định rồi để No data trong production. Hãy kiểm tra schema trước.

## 4. Tổ chức dashboard theo câu hỏi vận hành

Một bố cục dễ đọc nên đưa tín hiệu tổng quan lên trước, sau đó mới tới chi tiết memory, GC và threads.

~~~text
JVM / Java Runtime – Service Overview
  Environment | Cluster | Namespace | Service | Instance | JDK

  Row 1 – Process health
    [Targets up] [JVM uptime] [Process CPU] [Container memory]

  Row 2 – Memory
    [Heap used / committed / max]
    [Heap usage %]
    [Non-heap by pool]
    [Direct / mapped buffers]

  Row 3 – Garbage collection
    [GC pause count rate]
    [Average pause duration]
    [Total pause time]
    [GC pause distribution, if histogram exists]

  Row 4 – Threads
    [Live / daemon / peak threads]
    [Threads by state]
    [Blocked / waiting trend]

  Row 5 – Investigation
    [Selected instance details]
    [GC / application logs]
    [Related traces and deployment context]
~~~

### 4.1. Đọc từ tổng quan tới chi tiết

Người trực nên biết trước service nào bất thường, sau đó xác định instance cụ thể và mở các panel liên quan. Không đặt hàng chục memory pools và thread states lên đầu dashboard nếu người xem chưa biết service đang khỏe hay không.

### 4.2. Mỗi row nên trả lời một câu hỏi

| Row | Câu hỏi |
| --- | --- |
| Process health | JVM còn chạy và có scrape được không? |
| Memory | Heap/non-heap/buffers đang thay đổi thế nào? |
| GC | JVM đang phải thu gom thường xuyên hay pause lâu không? |
| Threads | Có tăng threads, blocked threads hoặc mất cân bằng state không? |
| Investigation | Log/trace/deployment nào giải thích tín hiệu? |

### 4.3. Luôn hiển thị phạm vi đang xem

Đặt variables ở đầu dashboard: environment, cluster, namespace, service và instance. Nếu dashboard đang aggregate toàn service, tiêu đề phải nói rõ điều đó. Nếu lọc một instance, panel cần hiển thị instance tương ứng.

Không để người xem nhầm “heap used của một JVM” với “tổng heap của 6 replicas”.

## 5. Variables và labels cho JVM dashboard

Các variables thường hữu ích:

| Variable | Mục đích | Ví dụ |
| --- | --- | --- |
| environment | Môi trường | production |
| cluster | Cụm chạy ứng dụng | prod-ap-southeast |
| namespace | Namespace | commerce |
| service | Tên ứng dụng/service | checkout |
| instance | Một JVM target | 10.0.2.15:8080 |
| pod | Pod Kubernetes nếu có | checkout-7f9c... |
| jdk_version | Phiên bản runtime nếu có label | 21 |

### 5.1. Thứ tự lựa chọn

Một dashboard nhiều replicas nên cho người dùng chọn environment → cluster → namespace → service → instance. Variables phụ thuộc cần refresh theo lựa chọn phía trước để danh sách instance không trộn các môi trường.

### 5.2. Multi-value và All

Nếu variable instance cho phép chọn nhiều JVM, PromQL selector thường dùng regex matcher:

~~~promql
jvm_memory_used_bytes{
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
~~~

All value phải được cấu hình phù hợp với regex được phép. Không dùng exact matcher khi biến có nhiều giá trị và kỳ vọng nó tự thành OR.

### 5.3. Giữ labels trong aggregation

Query:

~~~promql
sum by (service) (jvm_memory_used_bytes{area="heap"})
~~~

chỉ còn dimension service. Query này có thể hữu ích cho tổng quan, nhưng không thể dùng để so sánh từng instance nếu labels đã bị loại. Đối với dashboard JVM, thường nên giữ service và instance ở panel chi tiết.

### 5.4. Không dùng request ID hoặc thread ID làm labels

Labels cardinality cao như request ID, trace ID, thread name có thể làm Prometheus tăng số series rất lớn. Không thêm chúng vào labels chỉ để drilldown. Giữ trace ID trong logs/traces và dùng exemplar/data links khi được hỗ trợ.

## 6. Hiểu heap: used, committed và max

Heap là vùng bộ nhớ dùng để cấp phát object. Garbage collector thu hồi những object không còn reachable theo mô hình quản lý bộ nhớ của JVM.

Ba khái niệm cần phân biệt:

- **Used:** lượng heap hiện đang được sử dụng.
- **Committed:** lượng bộ nhớ JVM đã cam kết có thể dùng cho heap.
- **Max:** giới hạn tối đa mà JVM có thể dùng cho heap theo cấu hình/runtime.

Thông thường:

~~~text
Used ≤ Committed ≤ Max
~~~

Đây là quan hệ thường gặp trong cách diễn giải heap; giá trị metric có thể vắng mặt hoặc không xác định ở một số memory pools.

### 6.1. Ví dụ

| Đại lượng | Giá trị |
| --- | ---: |
| Heap used | 3,2 GiB |
| Heap committed | 4,0 GiB |
| Heap max | 6,0 GiB |
| Used / max | 53,3% |
| Used / committed | 80% |

Used/max cho biết tỷ lệ so với giới hạn tối đa. Used/committed cho biết mức lấp đầy vùng đã commit. Hai tỷ lệ trả lời hai câu hỏi khác nhau.

### 6.2. Heap used tăng không tự chứng minh memory leak

Heap used có thể tăng trong lúc workload tạo nhiều objects rồi giảm sau GC. Một xu hướng đáng quan tâm hơn là **mức heap sau GC** tăng dần qua nhiều chu kỳ trong workload tương tự và không trở về baseline.

Muốn kết luận leak cần xem:

- Heap sau GC qua nhiều chu kỳ.
- Allocation rate và object retention.
- GC logs hoặc heap dump khi cần.
- Workload, traffic và cache behavior.
- Thời gian sống của ứng dụng và thay đổi release.

### 6.3. Max không phải lúc nào cũng có giá trị hợp lệ

Một số memory pools có thể không cung cấp giới hạn max rõ ràng; exporter có thể không xuất series hoặc trả giá trị đặc biệt. Không chia cho 0, giá trị âm hoặc một max không có ý nghĩa. Đối với non-heap, không mặc định max luôn xác định.

## 7. Heap panels: cách tổ chức và đơn vị

### 7.1. Panel Used / Committed / Max

Một Time series panel có thể vẽ ba series:

~~~promql
sum by (service, instance) (
  jvm_memory_used_bytes{area="heap"}
)
~~~

~~~promql
sum by (service, instance) (
  jvm_memory_committed_bytes{area="heap"}
)
~~~

~~~promql
sum by (service, instance) (
  jvm_memory_max_bytes{area="heap"}
)
~~~

Các query giả định metric Micrometer và labels area, service, instance. Nếu exporter dùng tên khác, thay theo schema thực tế.

### 7.2. Panel Heap Used %

Khi metric max có giá trị dương và tổng hợp đúng theo pool:

~~~promql
100 *
sum by (service, instance) (
  jvm_memory_used_bytes{area="heap"}
)
/
sum by (service, instance) (
  jvm_memory_max_bytes{area="heap"} > 0
)
~~~

Query này minh họa tỷ lệ used/max từ các pool có max dương. Trước khi dùng, xác minh các memory pool được export có max hợp lệ và tổng max phản ánh giới hạn heap. Nếu không, dùng panel used/committed/max riêng hoặc metric heap tổng hợp từ nguồn đáng tin cậy.

Đơn vị panel là **percent (0–100)** vì query đã nhân 100. Nếu query trả ratio 0–1, chọn unit tương ứng và không nhân 100 lần nữa.

### 7.3. Không cộng mọi instance rồi chia

Một panel tổng heap của service có thể tính:

~~~promql
sum by (service) (
  jvm_memory_used_bytes{area="heap"}
)
~~~

Tổng này hữu ích để biết tổng memory đang dùng của fleet. Nhưng không thể phát hiện một instance gần đầy nếu các instance khác còn thấp. Luôn có panel theo instance hoặc min/max/quantile thích hợp bên cạnh tổng.

### 7.4. Dùng panel Table để so replicas

Một Table có thể hiển thị service, instance/pod, heap used, committed, max, heap used % và JVM uptime. Sort theo heap used % giảm dần để nhìn instance có áp lực cao. Đừng chỉ hiển thị tổng service.

## 8. Non-heap, Metaspace và Code Cache

Non-heap memory chứa các vùng runtime không thuộc Java object heap. Những pool thường được quan sát:

- **Metaspace:** metadata của classes.
- **Compressed Class Space:** metadata liên quan compressed class pointers khi JVM sử dụng.
- **Code Cache:** mã native được JIT compiler tạo ra.

### 8.1. Panel non-heap theo area và pool

Với Micrometer:

~~~promql
sum by (service, instance, id) (
  jvm_memory_used_bytes{area="nonheap"}
)
~~~

Dùng id để phân biệt pool như Metaspace hoặc Code Cache. Tên pool phụ thuộc JVM vendor/version và GC/runtime.

### 8.2. Metaspace tăng

Metaspace tăng có thể liên quan:

- Nhiều classes được load.
- Dynamic class generation/proxy.
- Classloader giữ references và không được unload.
- Framework/plugin hoặc redeploy behavior.

Không kết luận classloader leak chỉ từ một đường biểu đồ tăng. Đối chiếu class loading/unloading metrics, deployment, heap/classloader analysis và logs.

### 8.3. Code Cache

Code Cache chứa compiled code. Khi vùng này có áp lực, JIT compilation có thể chịu ảnh hưởng. Metric cụ thể tùy exporter; nếu không có, dùng JMX/runtime diagnostics thay vì tự tạo panel với metric không tồn tại.

### 8.4. Không áp dụng Heap Max cho non-heap

Non-heap pools có thể không có max hoặc có semantics khác. Không hiển thị “Non-heap used %” bằng phép chia cho max nếu denominator không hợp lệ. Dùng used và committed, hoặc một giới hạn đã được xác định rõ từ cấu hình JVM.

## 9. Direct và mapped buffers

Java NIO có thể sử dụng direct buffers nằm ngoài heap. Heap usage ổn định không có nghĩa process không tăng memory. Direct/mapped buffers có thể tiêu thụ native memory và ảnh hưởng container limit.

Với Micrometer, metric thường gặp:

~~~promql
sum by (service, instance, id) (
  jvm_buffer_memory_used_bytes
)
~~~

Capacity:

~~~promql
sum by (service, instance, id) (
  jvm_buffer_total_capacity_bytes
)
~~~

Theo dõi id như direct hoặc mapped nếu exporter có cung cấp. Buffer memory/capacity không giống heap used/committed.

### 9.1. Heap ổn định nhưng container memory tăng

Có thể cần xem direct buffers, thread stacks, Metaspace/Code Cache, native libraries, memory-mapped files, JVM native memory overhead và sidecar/container processes nếu metric cgroup bao gồm chúng.

Không quy toàn bộ chênh lệch container memory trừ heap cho một nguồn duy nhất nếu chưa đo.

## 10. Garbage collection: đếm, thời gian và pause

GC thu hồi bộ nhớ của các objects không còn reachable. Tùy collector (G1, ZGC, Shenandoah, Parallel, Serial), đặc tính pause và concurrent work khác nhau. Dashboard nên theo dõi **tần suất**, **thời gian pause** và **xu hướng heap sau GC**.

### 10.1. GC pause count rate

Với Micrometer timer:

~~~promql
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
~~~

Đây là tốc độ số lần pause/second theo cửa sổ 5 phút. Tên metric/labels phụ thuộc Micrometer và runtime. Một số exporters cung cấp GC collection count với tên khác.

### 10.2. Average GC pause duration

~~~promql
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_sum[5m])
)
/
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
~~~

Đây là trung bình thời gian pause trên mỗi event trong cửa sổ, với điều kiện timer count/sum cùng schema. Panel unit là seconds hoặc milliseconds tùy cấu hình hiển thị. Để hiển thị ms, nhân kết quả với 1000.

### 10.3. Total pause time rate

~~~promql
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_sum[5m])
)
~~~

Kết quả là số giây pause tích lũy trên mỗi giây thời gian thực trong cửa sổ. Có thể dùng để quan sát xu hướng thời gian bị pause; không gọi đây là CPU utilization. Cách diễn giải phần trăm wall-clock chỉ hợp lý khi semantics timer và các pause không bị cộng chồng theo cách làm sai tỷ lệ.

### 10.4. Percentile chỉ khi có histogram buckets

Nếu exporter được cấu hình xuất histogram buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, instance, le) (
    rate(jvm_gc_pause_seconds_bucket[5m])
  )
)
~~~

Không thể tính p95 chính xác chỉ từ _sum và _count. Nếu metric _bucket không tồn tại, hãy dùng average và total pause time hoặc cấu hình histogram phù hợp; không tự đặt tên metric.

### 10.5. Phân biệt collector và cause

GC metric có thể gắn labels action/cause hoặc collector name. Giữ labels đó nếu hữu ích để phân tích young/mixed/full GC, nhưng không giả định tên/nhãn giống nhau giữa các JDK và exporters. Đặt legend rõ để người xem biết đang so event loại nào.

## 11. Đọc GC cùng heap

Một panel GC đơn lẻ không giải thích memory pressure. Đặt GC pause count/time cạnh heap used/committed/max để thấy mối liên hệ.

### 11.1. Mẫu thường gặp

| Quan sát | Có thể gợi ý | Cần kiểm tra thêm |
| --- | --- | --- |
| Heap used tăng rồi giảm sau GC | Allocation bình thường | Workload và baseline |
| Heap sau GC tăng qua nhiều chu kỳ | Retained objects hoặc workload tăng | Heap dump, object histogram, release |
| GC pause count tăng | Nhiều GC events hơn | Allocation rate, collector, traffic |
| Average pause tăng | Mỗi pause lâu hơn | Heap size, live set, collector logs |
| Full GC xuất hiện thường xuyên | Memory pressure hoặc cấu hình bất thường | GC logs, heap dump, JVM flags |
| Heap ổn định, direct buffer tăng | Native/direct memory pressure | Buffer pools, container memory |

Các mẫu trên là gợi ý điều tra, không phải chẩn đoán tự động.

### 11.2. Quan sát sau GC

Nếu cần phân biệt allocation burst với retained heap, quan sát điểm thấp của heap sau mỗi GC. Metrics scrape định kỳ có thể không bắt được đúng thời điểm sau GC; GC logs hoặc event-level telemetry cung cấp chi tiết hơn.

### 11.3. Young GC và Full/Major GC

Tên và semantics các loại GC phụ thuộc collector/JDK. Không gán mọi event có tên major thành Full GC cho mọi runtime. Dùng collector/cause attributes hoặc GC logs của JVM thực tế.

## 12. Threads: số lượng và trạng thái

JVM quản lý platform threads và có thể có virtual threads tùy JDK/runtime. Metric thread truyền thống không nhất thiết phản ánh đầy đủ virtual threads trong mọi instrumentation.

### 12.1. Live, daemon và peak

Micrometer thường cung cấp:

~~~promql
jvm_threads_live_threads
~~~

~~~promql
jvm_threads_daemon_threads
~~~

~~~promql
jvm_threads_peak_threads
~~~

Các gauge này giúp theo dõi số threads đang sống, daemon threads và peak từ khi JVM khởi động hoặc reset theo semantics exporter. Nếu có nhiều JVM, giữ service và instance.

### 12.2. Threads theo state

~~~promql
sum by (service, instance, state) (
  jvm_threads_states_threads
)
~~~

Các state thường gặp:

- **RUNNABLE:** thread có thể đang chạy hoặc sẵn sàng chạy; không có nghĩa chắc chắn đang dùng CPU.
- **BLOCKED:** thread đang chờ monitor lock.
- **WAITING:** thread chờ vô thời hạn một điều kiện/tín hiệu.
- **TIMED_WAITING:** thread chờ với timeout, ví dụ sleep hoặc timed wait.
- **NEW/TERMINATED:** trạng thái vòng đời có thể được exporter thể hiện tùy instrumentation.

Không phải mọi exporter đều xuất đủ states hoặc dùng cùng chữ thường/hoa trong label.

### 12.3. Blocked threads

~~~promql
sum by (service, instance) (
  jvm_threads_states_threads{state="blocked"}
)
~~~

Một số blocked threads trong thời gian ngắn có thể bình thường. Xu hướng tăng kéo dài, đi cùng latency và thread pool saturation, đáng để điều tra lock contention.

### 12.4. WAITING không đồng nghĩa bị kẹt

Worker thread chờ queue, connection pool hoặc executor có thể ở WAITING/TIMED_WAITING khi không có việc. Một lượng lớn WAITING có thể là hành vi bình thường của thread pool. Cần xem state theo thời gian, pool configuration, queue size, task rate và request latency.

### 12.5. Deadlock cần chẩn đoán riêng

Không phải mọi Micrometer/JMX metric set đều có gauge deadlock mặc định. Nếu cần theo dõi deadlocks:

- Xác minh JMX bean hoặc exporter rule có expose deadlocked thread count không.
- Dùng thread dump hoặc JMX diagnostic khi sự cố xảy ra.
- Đối chiếu thread IDs, lock owners và stack traces.
- Ghi rõ metric custom nếu tổ chức tự instrument.

Thread dump có thể lớn và chứa thông tin nhạy cảm; lưu trữ/chia sẻ theo chính sách vận hành.

## 13. Process CPU, uptime và JVM identity

CPU giúp phân biệt thread contention với CPU saturation. Ví dụ Micrometer có thể cung cấp:

~~~promql
process_cpu_usage
~~~

Giá trị thường là ratio 0–1; nhân 100 nếu muốn hiển thị percent:

~~~promql
100 * process_cpu_usage
~~~

system_cpu_usage có thể biểu diễn mức sử dụng CPU của hệ thống theo semantics instrumentation. Không nhầm process CPU với host CPU hoặc container CPU limit.

### 13.1. JVM uptime

~~~promql
process_uptime_seconds
~~~

Uptime giảm về thấp có thể báo hiệu process vừa restart. Nếu metric này không tồn tại, dùng process_start_time_seconds hoặc metric runtime tương đương.

### 13.2. Phân biệt restart với memory recovery

Heap used giảm đột ngột về thấp có thể do GC, nhưng cũng có thể do JVM restart. Đối chiếu uptime/start time, pod/container restart count, process labels và instance identity, up và scrape gaps.

Không kết luận GC vừa giải phóng heap nếu process đã khởi động lại.

### 13.3. JVM version và collector

Nếu metric jvm_info hoặc resource labels có JDK/vendor/version, dùng chúng làm context hoặc annotation. So sánh hai instances chạy collector/JDK khác nhau có thể dẫn tới kết luận sai nếu không ghi rõ runtime.

## 14. Panel types, units và legends

Chọn visualization theo câu hỏi:

| Dữ liệu | Visualization | Unit gợi ý |
| --- | --- | --- |
| Heap used/committed/max | Time series | bytes (IEC) |
| Heap used/max ratio | Time series hoặc Gauge | percent (0–100) |
| Memory pool theo ID | Bar chart/Table | bytes (IEC) |
| GC pause count rate | Time series | events/s |
| Average pause | Time series | milliseconds |
| GC pause total time rate | Time series | seconds/s |
| Live/peak threads | Time series/Stat | short |
| Threads theo state | Time series/Bar chart | short |
| Process CPU ratio | Time series/Gauge | percent |
| JVM uptime | Stat/Time series | seconds hoặc duration |

### 14.1. Legend có ngữ cảnh

Một legend hữu ích có thể hiển thị:

~~~text
service / instance / area
service / instance / id
service / instance / state
~~~

Tên label syntax trong legend phụ thuộc Grafana/Prometheus query format. Chọn labels thật từ query. Tránh legend chỉ là Value A hoặc Series 1 trong dashboard vận hành.

### 14.2. Unit phải khớp query

- Bytes: chọn bytes IEC để hiển thị KiB/MiB/GiB.
- Ratio 0–1: unit percent (0.0–1.0) hoặc nhân 100 rồi chọn percent (0–100).
- Seconds: dùng seconds/milliseconds theo nhu cầu.
- Count: dùng short hoặc integer.
- Rate: ghi rõ events/s hoặc seconds/s.

Không chọn unit percent cho một query trả bytes hoặc milliseconds.

### 14.3. Trục và stacking

Không stack used, committed và max như ba đại lượng cộng được. Chúng là ba mức khác nhau của cùng vùng nhớ. Với threads state, có thể dùng stacked area nếu các states là partition không chồng lấn và metric thực sự đo số threads theo state; xác minh semantics trước.

## 15. PromQL patterns cho dashboard JVM

Các query sau minh họa metric naming của Micrometer. Trước khi sử dụng, xác nhận labels service, instance, area, id và metric tồn tại.

### 15.1. Heap used theo instance

~~~promql
sum by (service, instance) (
  jvm_memory_used_bytes{area="heap"}
)
~~~

### 15.2. Heap committed theo instance

~~~promql
sum by (service, instance) (
  jvm_memory_committed_bytes{area="heap"}
)
~~~

### 15.3. Non-heap used theo pool

~~~promql
sum by (service, instance, id) (
  jvm_memory_used_bytes{area="nonheap"}
)
~~~

### 15.4. GC pause events per second

~~~promql
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
~~~

### 15.5. Average pause milliseconds

~~~promql
1000 *
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_sum[5m])
)
/
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
~~~

### 15.6. Thread count theo state

~~~promql
sum by (service, instance, state) (
  jvm_threads_states_threads
)
~~~

### 15.7. Process CPU percent

~~~promql
100 *
process_cpu_usage
~~~

### 15.8. Scrape health

~~~promql
up{job=~".*java.*"}
~~~

Job selector chỉ là ví dụ. Trong dashboard thật, lọc theo job/service labels đã xác minh.

### 15.9. So sánh instance với fleet

Một panel có thể hiển thị heap used từng instance và một panel khác hiển thị trung bình/quantile của fleet. Không chỉ dùng average vì một JVM đơn lẻ có thể bị pressure dù fleet average thấp.

## 16. Transformations và data frames

Grafana transformations có thể giúp ghép hoặc đổi hình dạng kết quả cho Table, nhưng không nên che mất semantics của metric.

Các thao tác thường gặp:

- **Labels to fields:** đưa labels thành cột trong Table.
- **Organize fields:** đổi tên, sắp xếp và ẩn các cột không cần.
- **Join by field:** ghép heap, GC và thread query theo khóa service/instance.
- **Merge:** hợp nhất data frames khi schema tương thích.
- **Reduce:** lấy last/mean/max theo một series.
- **Add field from calculation:** tính tỷ lệ nếu query chưa tính ở PromQL.

### 16.1. Chọn join key đúng

Nếu ghép heap với threads, dùng service + instance làm khóa khi mỗi instance có một giá trị tương ứng. Nếu chỉ join theo service, nhiều instances có thể ghép chéo hoặc tạo kết quả mơ hồ.

### 16.2. Không join theo field không duy nhất

Tên memory pool id có thể lặp giữa instances. Nếu join chỉ theo id, dữ liệu có thể bị ghép sai. Thêm instance/service vào key.

### 16.3. Tính toán ở PromQL hay transformation?

Nếu tỷ lệ heap used/max có thể được tính đúng ở PromQL, thường nên làm ở query để kết quả rõ và dễ tái sử dụng. Transformation hữu ích cho bố cục hiển thị, nhưng người xem cần biết phép tính được thực hiện trên frame nào và sau aggregation nào.

### 16.4. Reduce có thể che spikes

Reduce bằng Last hoặc Mean hữu ích cho Stat, nhưng có thể bỏ qua spike GC/heap trong time range. Giữ Time series panel bên cạnh để thấy xu hướng.

## 17. Context: service, instance, deployment và workload

Một dashboard JVM nên hiển thị những thuộc tính giải thích được khác biệt giữa các process:

- Service/application name.
- Environment, cluster, namespace.
- Instance/pod.
- JDK vendor/version.
- GC collector và JVM flags quan trọng nếu có metric/annotation.
- Application version/release.
- Container CPU/memory limits.
- Traffic/request rate.

Không phải mọi context đều nên trở thành Prometheus label. Một số thông tin có thể đặt trong dashboard variables, annotations hoặc deployment metadata.

### 17.1. Annotations cho deploy/restart

Thêm annotations cho deployment, config change, JVM restart hoặc scaling event nếu có nguồn dữ liệu phù hợp. Điều này giúp thấy heap/GC/thread behavior thay đổi sau release.

### 17.2. Workload context

Heap 5 GiB có thể bình thường khi traffic gấp đôi. Đặt request rate, active requests hoặc queue depth cạnh JVM panels để người trực hiểu mức tải.

### 17.3. So sánh replicas

Dùng Table hoặc repeated panels theo instance để tìm outlier. Nếu một pod có heap after-GC cao hơn các pod khác trong workload tương đương, đó là điểm bắt đầu tốt hơn so với fleet average.

## 18. Liên kết JVM metrics với logs và traces

Khi GC pause tăng, người vận hành có thể cần mở application logs quanh thời điểm spike, GC logs để xem collector phase/pause cause/heap occupancy, thread dump khi thread state bất thường, trace chậm và container/host metrics.

### 18.1. Data links từ panel JVM

Một data link có thể truyền service, instance, environment và time range sang logs dashboard. Tên label ở Loki có thể khác Prometheus; ánh xạ rõ trước khi tạo link.

Mẫu URL dashboard đích:

~~~text
/d/java-logs/logs?var-service=${__field.labels.service}&var-instance=${__field.labels.instance}&${__url_time_range}
~~~

Đây là ví dụ minh họa; dùng variable picker và preview link trên Grafana version đang triển khai.

### 18.2. LogQL cho GC logs hoặc application logs

Nếu Loki labels có service/instance:

~~~logql
{service_name="$service",instance="$instance"} |= "GC"
~~~

Hoặc tìm OOM:

~~~logql
{service_name="$service",instance="$instance"} |= "OutOfMemoryError"
~~~

GC logs có thể được ghi vào file riêng hoặc structured stream khác. Selector phải khớp labels thực tế; nội dung và format phụ thuộc JDK/collector.

### 18.3. Từ metric sang trace

Metrics có exemplar trace ID nếu instrumentation và backend hỗ trợ. Khi click exemplar, Grafana có thể mở trace. Trace ID không nên là Prometheus label. Sau khi mở trace, có thể dùng Tempo-to-logs correlation nếu logs chứa cùng trace ID.

### 18.4. Không suy mọi GC pause là nguyên nhân của request chậm

Nếu một request span chậm cùng lúc GC pause tăng, đó là tương quan. Cần kiểm tra timestamp overlap, instance, GC pause duration, trace spans và workload. Một GC pause trên JVM khác hoặc ngoài khoảng request không giải thích được latency của request đang điều tra.

## 19. Cảnh báo cho JVM dashboard

Alert nên gắn với hành vi có ý nghĩa và kéo dài đủ lâu để tránh nhiễu.

### 19.1. Heap pressure

Có thể cảnh báo khi heap used/max vượt ngưỡng trong một khoảng duy trì, nhưng chỉ dùng khi max hợp lệ; chọn ngưỡng theo workload, heap size và GC collector; kết hợp xu hướng heap sau GC; tránh cảnh báo chỉ vì allocation burst ngắn.

### 19.2. GC pause

Có thể cảnh báo khi average pause hoặc tổng pause time tăng cùng latency. Nếu cần tail pause p95/p99, phải có histogram buckets thực tế; không lấy percentile từ sum/count.

### 19.3. Thread pressure

Theo dõi live thread count, blocked thread count và pool saturation nếu metric có. Không cảnh báo chỉ vì WAITING nhiều; thread pools thường có worker chờ công việc.

### 19.4. Process unavailable/restart

Alert khi up = 0 đủ lâu, hoặc khi restart/uptime thay đổi bất thường. Phân biệt scrape failure với process crash bằng target health, pod status và logs.

### 19.5. Ví dụ rule heap usage

~~~promql
100 *
sum by (service, instance) (
  jvm_memory_used_bytes{area="heap"}
)
/
sum by (service, instance) (
  jvm_memory_max_bytes{area="heap"} > 0
)
> 85
~~~

Đây là điều kiện minh họa, không phải ngưỡng khuyến nghị cho mọi JVM. Rule hoàn chỉnh cần for, labels, annotations và kiểm chứng max semantics.

## 20. Lỗi thường gặp khi thiết kế JVM dashboard

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng metric name Micrometer cho JMX Exporter | Panel No data | Xác minh schema/labels thực tế |
| Chỉ hiển thị heap used | Không biết còn bao nhiêu headroom | Hiển thị committed/max và tỷ lệ |
| Chia cho max không hợp lệ | NaN/Inf hoặc tỷ lệ sai | Lọc max dương và xác minh semantics |
| Coi heap used tăng là memory leak | Chẩn đoán sai allocation bình thường | Theo dõi heap sau GC qua nhiều chu kỳ |
| Gộp tất cả instances thành một số | Bỏ qua một JVM outlier | Giữ instance-level panels/table |
| Coi non-heap max luôn có | Tỷ lệ không có nghĩa | Hiển thị used/committed theo pool |
| Nhầm direct buffer với heap | Bỏ qua native memory pressure | Theo dõi buffer metrics và container memory |
| Cộng GC pause sum thành CPU usage | Diễn giải sai đơn vị | Ghi rõ seconds/s và semantics |
| Tính p95 từ sum/count | Percentile không chính xác | Dùng histogram buckets nếu có |
| Chỉ nhìn GC average | Bỏ qua pause tail | Histogram/GC logs nếu được instrument |
| Coi WAITING là thread bị kẹt | False positive | Xem pool, queue, state trend và stack |
| Coi RUNNABLE luôn dùng CPU | Sai về scheduling | Đối chiếu process CPU và thread dump |
| Không theo dõi restart/uptime | Nhầm restart thành GC recovery | Hiển thị uptime/start time và pod restarts |
| Dùng thread name/request ID làm labels | Cardinality tăng mạnh | Giữ chi tiết trong logs/diagnostics |
| Join transformations chỉ theo pool ID | Ghép chéo instances | Join theo service + instance + pool |
| Reduce Last thay cho Time series | Che spikes | Giữ cả Stat và trend panel |
| Không hiển thị JDK/collector context | So sánh runtime khác nhau sai | Thêm version/collector metadata |
| Coi metric correlation là root cause | Kết luận vội | Đối chiếu GC logs, traces, workload |
| Dùng một ngưỡng heap cho mọi service | Alert noise hoặc bỏ sót | Baseline theo ứng dụng/runtime |
| Không kiểm tra scrape gaps | Diễn giải thiếu dữ liệu thành zero | Panel up, No data và scrape health |

## 21. Tình huống điều tra: heap cao, GC tăng và request chậm

**Bối cảnh giả định:** checkout service có ba replicas. Một instance có heap used tăng, GC pause rate tăng và p95 request latency tăng.

### Bước 1 — Xác định phạm vi

Chọn production, service checkout và xem từng instance. Xác nhận up, uptime, JDK version và container memory limit.

### Bước 2 — Đọc heap

So used, committed và max. Xem heap used có giảm sau GC không. Nếu một instance có heap sau GC tăng dần còn hai instance khác ổn định, ghi lại outlier.

### Bước 3 — Đọc GC

So pause count rate, average pause và total pause time. Nếu chỉ count tăng nhưng average thấp, có thể allocation rate tăng; nếu average/tail tăng, kiểm tra collector và heap pressure.

### Bước 4 — Đọc threads và CPU

Kiểm tra live/peak threads, BLOCKED, RUNNABLE, WAITING và process CPU. Nếu blocked tăng cùng latency, xem thread dump/lock contention. Nếu CPU cao và runnable tăng, kiểm tra CPU limit/scheduling.

### Bước 5 — Mở logs

Dùng data link với đúng instance/time range. Tìm GC logs, OOM warnings, class loading errors, timeout hoặc application retries. Xác minh logs không đến muộn và selector không trộn các replicas.

### Bước 6 — Đối chiếu traces

Mở traces của request chậm nếu có exemplar hoặc trace ID trong logs. Kiểm tra span nào kéo dài và có overlap với GC pause trên đúng instance hay không.

### Bước 7 — Ghi kết luận

Ví dụ kết luận có căn cứ:

“Trong khoảng quan sát, instance checkout-2 có heap after-GC tăng qua nhiều chu kỳ, GC pause time tăng và p95 request latency cùng tăng. Hai replicas còn lại ổn định. Đây là bằng chứng về memory/GC pressure tập trung ở một instance; cần heap dump và GC logs để xác định object retention hoặc allocation source.”

Không kết luận memory leak chỉ từ ba biểu đồ; cần heap analysis hoặc bằng chứng object retention.

## 22. Bài thực hành có hướng dẫn

**Điều kiện:** Grafana có Prometheus data source và ứng dụng Java lab đã expose JVM metrics qua Micrometer hoặc JMX Exporter. Người học có quyền Explore và sửa dashboard lab. Nếu không có metric thật, dùng sample data được cấp và ghi rõ phần chưa kiểm chứng.

### Phần A — Khám phá schema

1. Tìm các series bắt đầu bằng jvm_.
2. Xác định exporter là Micrometer hay JMX Exporter.
3. Ghi tên metric cho heap used/committed/max.
4. Ghi labels service, instance, area, id.
5. Tìm GC count/sum hoặc metric tương đương.
6. Tìm thread live/peak/state.
7. Ghi các metric không có trong môi trường.

### Phần B — Tạo dashboard

8. Tạo variables environment, cluster, namespace, service và instance.
9. Tạo row Process health với up, uptime và CPU.
10. Tạo row Memory với heap used/committed/max.
11. Tạo panel heap used % chỉ khi max hợp lệ.
12. Tạo panel non-heap theo memory pool.
13. Tạo panel direct buffer nếu metric tồn tại.
14. Tạo row GC với pause rate, average pause và total pause time.
15. Tạo row Threads với live/peak/state.
16. Đặt units và legends có service/instance/pool/state.

### Phần C — Kiểm tra hành vi

17. Quan sát heap trong workload bình thường và sau một đợt allocation.
18. Ghi heap trước/sau GC; không kết luận leak từ một spike.
19. So GC pause count rate và average pause.
20. So thread states với process CPU và request latency.
21. Thử lọc một instance và so với fleet.
22. Kiểm tra restart/uptime để tránh nhầm process restart với GC.

### Phần D — Drilldown

23. Tạo data link từ instance/panel sang logs dashboard.
24. Truyền service, instance và time range.
25. Query GC logs hoặc OOM messages trong Loki nếu có.
26. Mở trace tương ứng khi trace ID/exemplar tồn tại.
27. Ghi rõ metric/log/trace có cùng instance và time range hay không.

### Bảng nghiệm thu

| Kiểm tra | Bằng chứng cần có | Kết quả |
| --- | --- | --- |
| Metric schema | Micrometer/JMX names và labels đã xác minh | PASS / FAIL / NOT TESTED |
| Dashboard context | Environment/service/instance được chọn đúng | PASS / FAIL / NOT TESTED |
| Heap | Used/committed/max và unit đúng | PASS / FAIL / NOT TESTED |
| Heap percentage | Max hợp lệ, phép chia đúng | PASS / FAIL / NOT TESTED |
| Non-heap | Metaspace/Code Cache theo pool nếu có | PASS / FAIL / NOT TESTED |
| Direct buffers | Được phân biệt với heap nếu metric có | PASS / FAIL / NOT TESTED |
| GC | Count, average pause, total pause có đúng unit | PASS / FAIL / NOT TESTED |
| GC percentile | Chỉ dùng khi histogram buckets tồn tại | PASS / FAIL / NOT TESTED |
| Threads | Live/peak/state được phân biệt | PASS / FAIL / NOT TESTED |
| Process | CPU, uptime, scrape health có context | PASS / FAIL / NOT TESTED |
| Instance comparison | Outlier không bị che bởi fleet average | PASS / FAIL / NOT TESTED |
| Drilldown | Logs mở đúng service/instance/time range | PASS / FAIL / NOT TESTED |
| Interpretation | Không kết luận leak/deadlock khi thiếu bằng chứng | PASS / FAIL / NOT TESTED |

## 23. Câu hỏi tự đánh giá

### Câu 1

Heap used tăng từ 2 GiB lên 4 GiB trong một giờ. Có thể kết luận memory leak không?

**Gợi ý:** Chưa. Xem heap sau GC qua nhiều chu kỳ, workload, allocation và object retention.

### Câu 2

Heap used là 3 GiB, committed 4 GiB, max 8 GiB. Used/max và used/committed khác nhau thế nào?

**Gợi ý:** 37,5% so với max; 75% so với committed. Hai tỷ lệ trả lời hai câu hỏi khác nhau.

### Câu 3

Có thể tính p95 GC pause từ metric sum và count không?

**Gợi ý:** Không. Sum/count chỉ cho average; p95 cần histogram buckets hoặc dữ liệu phân phối tương đương.

### Câu 4

Nhiều threads ở WAITING có nghĩa ứng dụng bị deadlock không?

**Gợi ý:** Không. Worker pools thường chờ công việc. Cần thread dump và lock ownership để xác định deadlock.

### Câu 5

Heap ổn định nhưng container memory tăng. Những vùng nào cần xem?

**Gợi ý:** Direct buffers, thread stacks, Metaspace, Code Cache, native libraries và memory-mapped files.

### Câu 6

Vì sao cần panel theo instance bên cạnh tổng heap service?

**Gợi ý:** Tổng/average có thể che một JVM outlier đang gần hết heap.

### Câu 7

Metric jvm_gc_pause_seconds_sum tăng có nghĩa CPU utilization tăng cùng mức không?

**Gợi ý:** Không. Đây là thời gian pause tích lũy; không đồng nghĩa CPU usage.

### Câu 8

Heap used giảm đột ngột về thấp. Làm sao phân biệt GC với JVM restart?

**Gợi ý:** Đối chiếu uptime/start time, pod restart count, scrape gaps và instance identity.

## 24. Checklist vận hành dashboard JVM

- [ ] Dashboard hiển thị environment, cluster, namespace, service và instance.
- [ ] Đã xác minh metric names/labels theo Micrometer hoặc JMX Exporter.
- [ ] Process health, uptime và scrape health được đặt ở phần đầu.
- [ ] Heap used/committed/max có unit và legend rõ.
- [ ] Heap percentage chỉ tính khi max hợp lệ.
- [ ] Heap after-GC được xem qua nhiều chu kỳ trước khi kết luận leak.
- [ ] Non-heap pools được phân biệt với heap.
- [ ] Direct/mapped buffers được theo dõi riêng nếu metric có.
- [ ] GC count, average pause và total pause có semantics/units đúng.
- [ ] Percentile GC chỉ dùng khi histogram buckets thực sự tồn tại.
- [ ] Thread live/daemon/peak/state được phân biệt.
- [ ] WAITING không bị gọi nhầm là deadlock.
- [ ] CPU, container limits và workload có ngữ cảnh.
- [ ] Restart được phân biệt với GC recovery.
- [ ] Dashboard có panel theo instance để tìm outlier.
- [ ] Legends, units, axes và transformations không làm sai ý nghĩa.
- [ ] Join key bao gồm service/instance khi cần.
- [ ] Data links giữ đúng service/instance/time range.
- [ ] Logs, GC logs và traces được đối chiếu khi có.
- [ ] Alert threshold dựa trên baseline và thời gian duy trì.
- [ ] No data/scrape gaps không bị hiển thị như zero.
- [ ] Những metric chưa có được đánh dấu NOT TESTED hoặc không khả dụng.

## 25. Tài liệu tham khảo

- [Micrometer: JVM metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html) — các meter JVM và ý nghĩa memory/thread/GC.
- [Micrometer: Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html) — cách export metrics sang Prometheus.
- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — selectors, labels, range vectors và PromQL.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — rate, increase và histogram_quantile.
- [Grafana: Dashboards](https://grafana.com/docs/grafana/latest/dashboards/) — dashboard, variables, panels và annotations.
- [Grafana: Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — join, merge, organize và reduce transformations.
- [JMX Exporter](https://github.com/prometheus/jmx_exporter) — exporter và cấu hình ánh xạ JMX MBeans sang Prometheus metrics.

Metric names, labels, JVM memory pool semantics và UI options có thể khác theo JDK, exporter, Micrometer và Grafana version. Hãy xác minh trên target và trace dữ liệu thực tế trước khi triển khai dashboard production.

## 26. Ghi nhớ

**Một dashboard JVM phải đặt heap, GC và threads trong cùng ngữ cảnh service, instance, runtime và workload.** Heap used cần được đọc cùng committed/max và xu hướng sau GC; non-heap và direct buffers có semantics riêng. GC nên có panel về tần suất và pause duration; sum/count chỉ cho average, còn percentile cần histogram buckets. Thread states phải được đọc theo hành vi thread pool, không gán WAITING thành deadlock.

Hãy bắt đầu bằng process health, sau đó đọc memory, GC, threads và CPU; giữ panel theo instance để tìm outlier, thêm logs/traces để kiểm tra giả thuyết và đặt alert theo baseline của ứng dụng. Luôn xác minh metric schema của Micrometer/JMX Exporter, đơn vị và labels. **Biểu đồ cho thấy triệu chứng; muốn xác định leak, deadlock hay nguyên nhân request chậm cần thêm GC logs, thread dump, heap analysis, traces và workload context.**
