# Theo dõi JVM, heap, thu gom rác và số luồng

> **Chương:** Quan sát hệ thống. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — vận hành Nexus Repository để quản lý và phân phối artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, retention, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## 1. Bài toán: Nexus chậm nhưng CPU chưa chắc là nguyên nhân

Người dùng báo Nexus tải package chậm, UI phản hồi trễ và CI thường timeout. Dashboard host cho thấy CPU chưa chạm ngưỡng, dung lượng ổ còn đủ. Nhóm vận hành nhìn thấy Java process dùng gần hết heap và quyết định tăng Xmx. Sau thay đổi, GC pause dài hơn, container bị OOMKill và Nexus khởi động lại.

Để xử lý đúng, cần quan sát nhiều phần của JVM và host cùng lúc:

- Heap: object Java đang chiếm bao nhiêu bộ nhớ và sau GC còn lại bao nhiêu.
- Garbage collection (GC): tần suất, thời gian pause, loại collection và lượng memory thu hồi.
- Direct/off-heap memory: vùng native memory nằm ngoài Java heap, thường dùng cho I/O và buffer.
- Thread: số luồng, trạng thái WAITING/BLOCKED/RUNNABLE, stack trace và pool saturation.
- Host/container: RAM thực, memory limit, CPU throttling, file descriptors, network, storage latency và OOM events.
- Nexus workload: request rate/latency, task bảo trì, database/blob store và remote proxy.

Không có một con số heap đơn lẻ nào kết luận được Nexus đang khỏe hay thiếu RAM. Phải đặt heap/GC/thread vào cùng timeline với request và tài nguyên của node.

Sau bài này, người học có thể:

1. Phân biệt heap, direct memory, native memory và RAM của host/container.
2. Theo dõi heap occupancy trước/sau GC và nhận diện xu hướng retained memory tăng.
3. Đọc GC log để đánh giá pause, collection frequency và allocation pressure.
4. Theo dõi thread count, thread states, pool saturation và phát hiện deadlock/blocked threads.
5. Thu thập metrics, GC log, thread dump và heap dump đúng thời điểm.
6. Điều tra OOM, Full GC liên tục, thread exhaustion và Nexus không phản hồi.
7. Thiết lập dashboard, cảnh báo và runbook dựa trên baseline của workload.

## 2. Các vùng bộ nhớ của một Nexus JVM

JVM không chỉ dùng Java heap. Một tiến trình Nexus còn cần direct memory, metaspace, code cache, thread stacks, native library, TLS/network buffers, JVM runtime và bộ nhớ của hệ điều hành/container.

```mermaid
flowchart TD
    H["Host / Container RAM limit"] --> J["Nexus Java process"]
    H --> O["OS, page cache, agents and sidecars"]
    J --> HEAP["Java Heap (-Xms / -Xmx)"]
    J --> DIRECT["Direct / Off-heap buffers"]
    J --> META["Metaspace + Code Cache"]
    J --> STACK["Thread stacks"]
    J --> NATIVE["JVM + native libraries"]
    HEAP --> GC["Garbage Collector"]
    GC --> LIVE["Live objects retained"]
    GC --> FREE["Reclaimed heap regions"]
```

### 2.1. Heap

Heap là vùng JVM cấp phát cho object Java. Garbage collector tìm object không còn được tham chiếu và thu hồi vùng nhớ có thể tái sử dụng. Heap có giới hạn tối đa theo Xmx; việc heap đang dùng cao chưa tự chứng minh memory leak.

Hai số cần quan sát:

- **Used heap:** dung lượng object đang dùng tại thời điểm đo.
- **Post-GC live set:** lượng heap còn lại sau một chu kỳ GC phù hợp.

Nếu heap tăng trong thời gian tải cao rồi giảm sau GC, đó có thể là allocation bình thường. Nếu mức post-GC tăng dần qua nhiều chu kỳ và không trở về baseline, cần điều tra retained objects, cache tăng không kiểm soát hoặc workload thay đổi.

### 2.2. Direct memory và native memory

Direct memory nằm ngoài heap, thường dùng cho buffer I/O. Nó không xuất hiện đầy đủ trong chỉ số Java heap. Một tiến trình có thể có heap còn trống nhưng vẫn chạm giới hạn container do direct buffers, thread stacks, metaspace, native libraries hoặc page cache.

Khi điều tra OOM, phân biệt:

| Dấu hiệu | Ý nghĩa có thể |
| --- | --- |
| Java heap space | Không cấp phát được object trong heap |
| GC overhead limit exceeded | JVM dành quá nhiều thời gian GC nhưng thu hồi quá ít |
| Direct buffer memory | Không cấp phát được direct buffer |
| Metaspace | Class metadata vượt giới hạn/không thể cấp phát |
| Native thread creation failed | Không tạo thêm OS thread, có thể do RAM/PID/ulimit |
| Container OOMKilled nhưng không có Java heap OOM | Kernel/container memory limit bị vượt bởi tổng RSS/native memory |

### 2.3. Thread stacks

Mỗi Java thread cần stack riêng. Số thread tăng có thể tiêu thụ đáng kể native memory, PID và scheduler capacity. Không nên tùy tiện tăng thread pool hoặc stack size vì có thể làm tổng memory tăng và khiến vấn đề nặng hơn.

## 3. Nguyên tắc cấu hình memory cho Nexus

Tài liệu Sonatype Memory Overview hiện hành (cập nhật 20/11/2026) nêu:

- Phải đặt minimum heap và maximum heap; Xms và Xmx nên bằng nhau.
- Không tăng heap vượt khuyến nghị hoặc đặt Xms/Xmx khác nhau tùy tiện.
- Mức heap tối thiểu được tài liệu nêu là 2703M.
- Nếu heap lớn hơn 8 GB, cần đủ RAM và bật G1GC theo hướng dẫn của Sonatype.
- Host RAM cần tối thiểu 8 GB; nên giữ ít nhất một phần ba RAM host chưa phân bổ để phục vụ hệ điều hành và nhu cầu khác.
- Tổng max heap + max direct memory không vượt khoảng hai phần ba RAM host theo hướng dẫn của Sonatype.

Các khuyến nghị cụ thể còn tùy database. Với PostgreSQL/H2, Sonatype hướng dẫn Xmx theo tỷ lệ RAM host và MaxDirectMemorySize riêng; cấu hình legacy OrientDB có cách tính khác. Dùng bảng memory overview theo đúng database/version, không áp một công thức chung cho mọi instance.

### 3.1. Ví dụ cách phân bổ theo tài liệu

Ví dụ minh họa cho host RAM 16 GB dùng PostgreSQL/H2 trong bảng Sonatype:

```text
-Xms8G -Xmx8G
-XX:MaxDirectMemorySize=4g
```

Đây là ví dụ tối đa theo bảng tài liệu, không phải đề xuất tự động cho mọi server 16 GB. Phải còn dung lượng cho OS, page cache, database nếu chạy cùng host, agent/sidecar, thread stack và các thành phần native. Nếu Nexus chạy trong container, kiểm tra cả cgroup memory limit và RAM node; container có thể bị OOM dù host còn RAM.

### 3.2. Heap cao không đồng nghĩa cần tăng Xmx

Trước khi tăng heap, xác định:

1. Used heap trước và sau Full/Major GC.
2. Tốc độ tăng post-GC live set theo giờ/ngày.
3. GC pause time và tỷ lệ thời gian JVM dành cho GC.
4. Allocation rate và workload tại thời điểm tăng.
5. Direct memory, RSS, container limit, metaspace và thread count.
6. Database/blob store latency, task chạy đồng thời và request volume.

Nếu post-GC live set thấp và ổn định nhưng heap thường đầy trong peak, có thể là workload allocation bình thường. Nếu live set tăng liên tục hoặc native memory chạm limit, tăng Xmx có thể chỉ trì hoãn lỗi hoặc làm thiếu memory cho OS.

## 4. Garbage collection: đọc xu hướng thay vì một lần pause

GC thu hồi object không còn sống và có thể tạo ra application pause tùy collector/phase. Với G1GC, các sự kiện thường gồm young/mixed collection và concurrent marking; Full GC thường là dấu hiệu cần chú ý, nhưng phải đọc lý do/cause trong log để hiểu ngữ cảnh.

### 4.1. Các chỉ số nên theo dõi

| Metric/đặc điểm | Điều cần quan sát | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Heap used before GC | Mức allocation trước collection | Tăng nhanh bất thường so với baseline |
| Heap used after GC | Live set còn lại | Tăng dần qua nhiều chu kỳ |
| GC pause duration | Thời gian app bị dừng tại pause | p95/p99 tăng, pause dài hơn SLO |
| GC frequency | Số lần young/mixed/full GC | GC quá dày, thời gian giữa các lần giảm |
| Full GC count | Số lần Full GC | Lặp lại hoặc tăng đột biến |
| Allocation rate | Bytes allocated mỗi giây | Spike theo request/task hoặc loop |
| Promotion/old-gen occupancy | Object tồn tại lâu | Old gen tăng và không giảm |
| Concurrent GC duration | Thời gian collector hoạt động nền | Tăng CPU hoặc không kịp theo allocation |
| Safepoint time | Thời gian JVM dừng tại safepoint | Tổng pause cao hơn phần GC thực tế |

Các dashboard có thể lấy metric từ JMX/Prometheus exporter hoặc endpoint metrics của Nexus. Tên metric và loại collector phụ thuộc JVM/Nexus version; không copy tên metric từ exporter khác mà không kiểm tra.

### 4.2. Ví dụ đọc GC timeline

| Thời điểm | Heap trước GC | Heap sau GC | Pause | Nhận định |
| --- | ---: | ---: | ---: | --- |
| 10:00 | 5.8 GB | 2.1 GB | 90 ms | Allocation cao nhưng thu hồi tốt |
| 10:10 | 6.4 GB | 2.2 GB | 110 ms | Gần baseline |
| 10:20 | 6.8 GB | 3.5 GB | 480 ms | Live set tăng, cần đối chiếu workload |
| 10:30 | 7.1 GB | 4.9 GB | 1.8 s | Retained heap tăng, pause kéo dài |
| 10:40 | 7.8 GB | 6.7 GB | 4.2 s | Áp lực cao; điều tra trước khi tăng heap |

Bảng giả định minh họa. Muốn kết luận leak, cần nhiều chu kỳ và điều kiện workload tương đương; một spike có thể do indexing, cache warmup, import lớn hoặc task bảo trì.

## 5. Bật và quản lý GC logging

Sonatype khuyến nghị GC log được ghi vào file riêng, có timestamp và rotation để có thể đối chiếu với nexus.log/request.log. Với Java 11/17, ví dụ Sonatype đưa ra:

```text
-Xlog:gc*,classhisto*=trace:file=/nexus-data/log/gc.%t.log:time,uptime:filecount=10,filesize=200M
```

Đường dẫn /nexus-data chỉ là ví dụ. Thay bằng data/log directory thực tế và xác nhận filesystem có dung lượng cho tối đa 10 file, mỗi file khoảng 200 MB (tổng khoảng 2 GB). Class histogram trace hữu ích khi điều tra memory retention nhưng có thể kéo dài Full GC thêm vài giây; bật khi cần phân tích sâu, không mặc định vì đây là diagnostic nặng hơn GC logging cơ bản.

### 5.1. Bật GC log qua jcmd khi JVM hỗ trợ

Sonatype nêu Nexus 3.79+ có thể bundle jcmd. Nếu công cụ có sẵn và runtime/JDK hỗ trợ, có thể bật logging trong lúc chạy:

```bash
jcmd "$PID" VM.log \
  output="file=/nexus-data/log/gc.%t.log" \
  output_options="filecount=10,filesize=200M" \
  what="gc*" \
  decorators="time,uptime"
```

Nếu cần class histogram, thêm tag classhisto theo hướng dẫn Sonatype và cân nhắc overhead. Kiểm tra PID đúng Nexus JVM và đường dẫn có quyền ghi. Không chạy jcmd với PID không xác minh hoặc ghi log vào volume sắp đầy.

Nếu cấu hình qua JVM startup options thay vì jcmd, thay đổi thường cần restart Nexus; lập change window và giữ bản cấu hình cũ để rollback. Không thêm cấu hình startup mới nếu instance đã có Xlog options, hãy hợp nhất theo runtime configuration của deployment.

### 5.2. Vì sao phải xoay vòng log?

- GC log không rotation có thể lấp đầy data disk.
- Không có timestamp thì khó liên kết pause với request/task.
- Log histogram có thể tăng dung lượng và thời gian Full GC.
- Giữ file có giới hạn count/size giúp duy trì evidence mà không chiếm storage vô hạn.

GC log là dữ liệu chẩn đoán, không thay metrics time-series. Giữ retention đủ dài để so sánh baseline và thời điểm incident.

## 6. Heap dump: chỉ tạo khi đã chuẩn bị nơi lưu

Heap dump chứa snapshot object graph trong heap và có thể lớn gần bằng dung lượng heap đang dùng. File có thể chứa nội dung nhạy cảm trong memory như URL, package metadata, credential tạm hoặc dữ liệu request. Cần kiểm soát quyền truy cập và retention.

Sonatype hướng dẫn dùng jcmd để bật dump khi OutOfMemoryError:

```bash
jcmd "$PID" VM.set_flag HeapDumpPath /some/very/large/space/
jcmd "$PID" VM.set_flag HeapDumpOnOutOfMemoryError true

# Verify runtime flags
jcmd "$PID" VM.flags -all | grep -E 'HeapDumpOnOutOfMemoryError|HeapDumpPath'
```

Thay đường dẫn bằng filesystem riêng có đủ chỗ; heap dump không nên ghi vào volume blob store nhỏ. Xác minh quyền file, disk capacity và quy trình mã hóa/chuyển giao trước khi bật. Không gửi heap dump qua kênh công khai hoặc đính kèm ticket không có kiểm soát.

Phân biệt:

- Heap dump: phân tích object nào đang giữ heap và đường dẫn tham chiếu.
- Thread dump: phân tích luồng đang chạy/chờ/bị block và stack hiện tại.
- GC log: phân tích hoạt động collector theo thời gian.

Một heap dump đơn lẻ thường khó chứng minh leak. So sánh nhiều dump hoặc histogram ở điều kiện workload tương đồng để tìm object count/retained size tăng.

## 7. Thread count và thread dump

Thread là đơn vị thực thi; một số thread chờ I/O hoặc queue là bình thường. Số thread cao không tự chứng minh leak. Hãy quan sát số lượng theo thời gian, trạng thái, stack trace, CPU và pool usage.

### 7.1. Trạng thái thread

| State | Ý nghĩa | Dấu hiệu cần xem |
| --- | --- | --- |
| RUNNABLE | Đang chạy hoặc sẵn sàng chạy; có thể đang thực hiện native I/O | CPU cao, cùng stack lặp lại |
| BLOCKED | Chờ monitor lock | Nhiều thread cùng chờ một lock |
| WAITING | Chờ tín hiệu vô thời hạn | Queue/condition chưa được signal hoặc thread pool idle |
| TIMED_WAITING | Chờ có timeout | Sleep, wait hoặc socket timeout |
| TERMINATED | Thread đã kết thúc | Bình thường nếu không có thread creation churn bất thường |

Tên state chỉ là một phần. Đọc stack trace và nhóm thread theo tên/pool để thấy thread nào đang xử lý HTTP, database, blob store, scheduler hoặc remote proxy.

### 7.2. Thu thập thread dump qua Metrics API

Với Nexus Repository 3.81.0 trở lên:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_MONITOR_USER:$NEXUS_MONITOR_PASSWORD" \
  "$NEXUS_URL/service/rest/metrics/threads" \
  -o thread-dump-$(date -u +%Y%m%dT%H%M%SZ).txt
```

Với Nexus 3.80.0 trở xuống, endpoint tương ứng nằm tại /service/metrics/threads. Các metrics endpoints yêu cầu xác thực và quyền metrics phù hợp. Tài liệu API hỗ trợ mô tả administrator hoặc nx-metrics-all; tài liệu Service Metrics hiện hành dùng nexus:metrics:read. Tên privilege phụ thuộc phiên bản/role model của instance, vì vậy hãy kiểm tra tài liệu và privilege có trong chính instance. Dùng account giám sát riêng; không cấp quyền admin rộng cho dashboard.

Thu thập nhiều dump cách nhau 10–30 giây trong lúc sự cố để phân biệt thread đang tiến triển với thread bị kẹt. Một dump tại một thời điểm chỉ là ảnh chụp trạng thái.

### 7.3. Chụp thread dump từ Linux khi endpoint không khả dụng

Sonatype cũng hướng dẫn lấy dump từ JVM process trên Linux. Tùy runtime, có thể dùng jcmd:

```bash
jcmd "$PID" Thread.print -l > /secure-diagnostics/threads-01.txt
sleep 15
jcmd "$PID" Thread.print -l > /secure-diagnostics/threads-02.txt
sleep 15
jcmd "$PID" Thread.print -l > /secure-diagnostics/threads-03.txt
```

Trước khi chạy, xác minh PID, quyền thực thi, filesystem diagnostics và dung lượng. Đừng để dump file vào public repository hoặc vị trí có quyền đọc rộng. Nếu Nexus không phản hồi, thu thập diagnostics trước khi restart vì restart có thể làm mất evidence của thread bị kẹt.

### 7.4. Cách đọc thread dump

1. Đếm tổng thread và nhóm theo tên/pool.
2. Tìm nhiều thread BLOCKED cùng monitor/lock.
3. Tìm stack giống nhau lặp lại trên nhiều dump.
4. Đối chiếu thread RUNNABLE với CPU; RUNNABLE không nhất thiết đang tiêu thụ CPU liên tục nếu ở native call.
5. Xem stack database/HTTP/blob store để tìm I/O chậm.
6. Kiểm tra deadlock section nếu JVM phát hiện.
7. So sánh dump theo thời gian; thread đổi stack/tiến triển có thể chỉ là workload chậm.

Đừng tăng thread pool ngay khi thấy queue dài. Nếu database hoặc remote storage chậm, thêm thread có thể làm nhiều request cùng chờ I/O, tăng memory và gây quá tải upstream.

## 8. Metrics API và trạng thái hệ thống

### 8.1. Endpoint theo phiên bản

Sonatype công bố các endpoint như sau:

| Endpoint | Có từ | Ý nghĩa | Quyền |
| --- | --- | --- | --- |
| /service/rest/v1/status | 3.16.0 | Sẵn sàng cho read operations | Không |
| /service/rest/v1/status/writable | 3.16.0 | Sẵn sàng cho write operations | Không |
| /service/rest/v1/status/check | 3.20.0 | System checks chi tiết | Admin hoặc quyền metrics tương ứng |
| /service/rest/metrics/data | 3.81.0 | Metrics JSON | Admin hoặc quyền metrics tương ứng |
| /service/rest/metrics/ping | 3.81.0 | HTTP connector ping | Admin hoặc quyền metrics tương ứng |
| /service/rest/metrics/threads | 3.81.0 | Thread dump | Admin hoặc quyền metrics tương ứng |
| /service/rest/metrics/prometheus | 3.81.0 | Metrics Prometheus | Admin hoặc quyền metrics tương ứng |

Trước 3.81.0, metrics endpoints dùng prefix /service/metrics/ thay cho /service/rest/metrics/. Kiểm tra Nexus version trước khi cấu hình collector. /status và /status/writable trả 200 khi thành công, 503 khi không sẵn sàng. /status/check có thể trả HTTP 200 dù một hoặc nhiều check fail; phải đọc body chi tiết thay vì chỉ kiểm tra status code. Xem [System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository).

### 8.2. Truy vấn metrics JSON

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_MONITOR_USER:$NEXUS_MONITOR_PASSWORD" \
  -H "Accept: application/json" \
  "$NEXUS_URL/service/rest/metrics/data" \
  -o nexus-metrics.json
```

Metrics JSON chứa các gauge/counter phụ thuộc version. Kiểm tra schema/key thực tế trước khi viết dashboard. Không giả định metric tên heap, thread hoặc GC luôn tồn tại hoặc có cùng đơn vị qua mọi phiên bản.

### 8.3. Prometheus scrape

```yaml
scrape_configs:
  - job_name: nexus-repository
    metrics_path: /service/rest/metrics/prometheus
    scheme: https
    static_configs:
      - targets:
          - nexus.example.internal
    basic_auth:
      username: $NEXUS_METRICS_USER
      password: $NEXUS_METRICS_PASSWORD
```

Đây là ví dụ cấu hình khái quát; Prometheus không tự thay environment placeholder trong mọi kiểu config. Dùng secret injection mechanism của môi trường, bảo vệ file cấu hình và xác minh TLS. Không đưa password plaintext vào Git. Nếu triển khai Nexus version cũ, đổi metrics_path theo endpoint legacy.

## 9. Dashboard JVM/Nexus cần những panel nào?

Tạo dashboard có một timeline chung giữa JVM, host và request:

| Nhóm | Panel | Vì sao cần |
| --- | --- | --- |
| JVM heap | Used/max, post-GC used, old-gen occupancy | Phân biệt allocation peak với retained memory |
| GC | Pause p50/p95/max, count, full GC, time spent | Định lượng ảnh hưởng tới latency |
| Allocation | Allocation rate, promotion rate nếu có | Tìm workload tạo nhiều object |
| Direct/native | Direct buffer used, process RSS, container working set | Phát hiện memory ngoài heap |
| Threads | Live thread count, state count, pool active/queue | Nhận diện thread growth và saturation |
| CPU | Process CPU, host CPU, container throttling | Tách CPU pressure với GC/blocked wait |
| Nexus requests | Request rate, status, latency, bytes | Liên kết JVM pressure với workload |
| Storage/DB | Blob store I/O/latency, DB connections/latency | Phát hiện bottleneck ngoài JVM |
| Host/container | RAM limit, free memory, OOM events, PID count | Bảo đảm process còn headroom |

### 9.1. Correlation quan trọng hơn một dashboard riêng

Ví dụ:

- GC pause tăng đồng thời request p99 tăng: JVM pause có thể góp phần vào latency.
- Heap ổn định nhưng RSS tăng: xem direct/native memory, thread stacks hoặc mmap.
- Thread count tăng cùng DB connection wait: kiểm tra pool/DB latency, không chỉ tăng thread.
- CPU cao nhưng GC pause thấp: xem hot loop, compression, indexing hoặc request handler.
- CPU thấp, thread BLOCKED nhiều: tìm lock contention hoặc I/O wait.
- Heap post-GC tăng qua nhiều giờ và histogram cho thấy loại object tăng: điều tra cache/retention hoặc leak.

## 10. Cảnh báo theo baseline

Không dùng một ngưỡng heap 80% làm cảnh báo duy nhất cho mọi Nexus. Dùng baseline theo workload, version, database và thời gian cao điểm.

| Tín hiệu | Alert gợi ý | Việc điều tra |
| --- | --- | --- |
| Post-GC heap tăng liên tục | Slope tăng qua nhiều chu kỳ/giờ | Heap histogram/dump, cache, workload |
| GC pause kéo dài | p95/max vượt SLO hoặc tăng nhiều lần baseline | GC log, allocation, Full GC, safepoint |
| Full GC lặp lại | Nhiều lần trong cửa sổ ngắn | Live set, direct memory, heap sizing |
| Live threads tăng bất thường | Vượt baseline theo thời gian | Thread dump, pool config, queue |
| BLOCKED threads tăng | Nhiều thread cùng lock | Monitor owner và deadlock |
| Container memory gần limit | RSS/working set chạm limit | Heap + direct + native + sidecars |
| OOMKilled / Java OOM | Bất kỳ lần nào | JVM error, kernel/container event, dump |
| Nexus write status 503 | Writable check fail | Server frozen, DB/storage/system status |
| Request latency tăng cùng GC | p95/p99 tăng đồng thời | Correlate request.log với GC timeline |

Alert nên có runbook link, dashboard link, instance/node, version và thời điểm. Tránh alert riêng lẻ gây noise mà không có hành động xác minh.

## 11. Quy trình điều tra sự cố

### 11.1. Nexus chậm hoặc ngừng phản hồi

1. Ghi thời điểm, request ID, triệu chứng người dùng và node bị ảnh hưởng.
2. Thu metrics, thread dump nhiều lần, GC log và system telemetry trước restart.
3. Đọc nexus.log và request.log tại cùng timeline.
4. Kiểm tra CPU, RAM host/container, cgroup OOM, PID/thread count và disk I/O.
5. Xác định blocked threads, lock contention, GC pause hoặc I/O wait.
6. Kiểm tra database/blob store và reverse proxy/load balancer.
7. Chỉ restart khi đã thu thập evidence hoặc khi cần khôi phục dịch vụ theo incident policy.

Sonatype khuyến nghị thu thập thread dump và system diagnostics trước khi restart, sau đó xem nexus.log/request.log, JVM memory settings, system logs và telemetry. Restart quá sớm có thể xóa trạng thái thread/heap cần cho RCA.

### 11.2. Java heap OOM

- Lấy JVM error log và xác định loại OOM.
- Kiểm tra heap dump nếu đã cấu hình và đủ disk.
- Đối chiếu GC log trước OOM; tìm Full GC lặp, post-GC occupancy và allocation.
- Phân tích heap dump bằng công cụ được phê duyệt để tìm dominator/retained size.
- So sánh số object, map/cache, classloader và reference chain.
- Kiểm tra workload/task bất thường tại thời điểm tăng heap.
- Chỉ điều chỉnh Xmx sau khi xác minh host/container headroom và database type.

### 11.3. Direct memory hoặc native OOM

- Kiểm tra process RSS/working set và container memory.current/limit.
- Xem Java error log có Direct buffer memory hoặc native allocation failure.
- Kiểm tra thread count, stack memory, metaspace, code cache và native libraries.
- So sánh heap used với tổng process memory; heap còn trống không có nghĩa process còn RAM.
- Kiểm tra direct memory sizing theo tài liệu Sonatype và phiên bản.

### 11.4. Thread exhaustion hoặc lock contention

- Chụp nhiều thread dump cách nhau 10–30 giây.
- Nhóm thread theo tên và state; tìm stack lặp và monitor lock.
- Kiểm tra deadlock report.
- Đối chiếu request latency, DB pool, outbound HTTP và storage.
- Kiểm tra cgroup PID limit/ulimit nếu JVM không tạo thêm thread.
- Xác định pool nào bị nghẽn trước khi đổi pool size.

## 12. Bài thực hành: chẩn đoán heap tăng và thread count tăng

**Bối cảnh lab:** Nexus self-hosted chạy trên một node có 16 GB RAM và PostgreSQL. Người dùng báo p99 latency tăng trong giờ build cao điểm. Heap sau GC tăng từ 2 GB lên 6 GB trong vài giờ; số live threads tăng 2 lần so với baseline; GC pause tăng. Mục tiêu là thu thập evidence và xác định cần điều tra heap retention, blocked threads hay storage/database.

### Thực hiện

1. **Inventory:** ghi Nexus version, Java runtime, database, heap Xms/Xmx, MaxDirectMemorySize, host/container memory limit và số CPU.
2. **Baseline:** lấy metrics JSON/Prometheus, process RSS, thread count/state và request latency trong 30 phút bình thường.
3. **Peak observation:** thu cùng metrics trong giờ build cao điểm; đánh dấu thời gian task cleanup/index/backup.
4. **GC logging:** xác nhận GC log có timestamp và rotation; nếu chưa có, bật theo quy trình staging/change control.
5. **Heap trend:** so used heap trước/sau GC qua nhiều chu kỳ; tính post-GC live set và ghi nhận slope.
6. **Thread dumps:** thu ít nhất ba dump cách nhau 15 giây; nhóm theo thread name/state và so stack.
7. **Host checks:** kiểm tra RSS, container memory limit, CPU throttling, PID limit, disk I/O và OOM events.
8. **Nexus correlation:** đối chiếu nexus.log, request.log, status checks và task timeline.
9. **Hypothesis:** phân loại bằng chứng thành allocation pressure, retained heap, direct/native pressure, blocked threads hoặc downstream I/O.
10. **Capacity review:** đối chiếu Xmx/MaxDirectMemorySize với RAM host theo database và Sonatype Memory Overview; không tăng heap khi chưa có headroom.
11. **Mitigation:** xử lý workload/task hoặc bottleneck đã xác định; thay đổi memory/pool chỉ qua test và change review.
12. **Verify:** theo dõi ít nhất một chu kỳ workload tương đương và so p95/p99, GC pause, live set, RSS và thread count.
13. **RCA:** lưu metric snapshot, GC log, thread dumps, error log và quyết định điều chỉnh kèm owner.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| JVM-OBS-01 | Ghi đúng version, Java, database và memory limits | Runtime inventory |
| JVM-OBS-02 | Dashboard phân biệt heap và process/container memory | Dashboard screenshot/query |
| JVM-OBS-03 | Có post-GC heap trend | GC log/metric timeline |
| JVM-OBS-04 | GC log có timestamp và rotation | File config và sample log |
| JVM-OBS-05 | Thu được ít nhất ba thread dumps | Diagnostics bundle |
| JVM-OBS-06 | Phân loại thread state và stack lặp | Thread analysis |
| JVM-OBS-07 | Đối chiếu request latency, GC và task timeline | Correlated timeline |
| JVM-OBS-08 | Xác minh host/container còn memory headroom | RSS/cgroup/host metrics |
| JVM-OBS-09 | Có giả thuyết nguyên nhân kèm bằng chứng | RCA notes |
| JVM-OBS-10 | Thay đổi được test và có rollback | Change record |
| JVM-OBS-11 | Sau xử lý, latency/GC/thread quay về baseline mục tiêu | Before/after metrics |
| JVM-OBS-12 | Có alert và runbook cho incident tái diễn | Alert rules/runbook |

**Câu hỏi tự kiểm tra:** Heap used cao có luôn là memory leak không? Post-GC live set giúp nhận diện điều gì? Vì sao Xmx tăng có thể làm container OOM dù heap còn chỗ? Direct memory khác heap thế nào? GC pause khác tổng thời gian GC ra sao? Khi nào histogram logging có thể gây overhead? Thread RUNNABLE có đồng nghĩa CPU cao không? Vì sao phải lấy nhiều thread dump? Endpoint metrics thay đổi từ Nexus 3.81.0 thế nào? Vì sao cần thu diagnostics trước restart?

Người học đạt yêu cầu khi thu thập được heap/GC/thread evidence, liên kết chúng với request và tài nguyên host, xác định giả thuyết có căn cứ, đồng thời đề xuất thay đổi memory/pool có kiểm soát và có cách xác minh sau triển khai.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html): heap, direct memory, host RAM, Xms/Xmx và khuyến nghị theo database.
- [Sonatype Support — Java Garbage Collection Logging](https://support.sonatype.com/hc/en-us/articles/360000870607-Java-Garbage-Collection-Logging): GC log, histogram, jcmd, heap dump flags, rotation và timestamp.
- [Sonatype Support — System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository): status, metrics JSON, ping, thread dump và Prometheus endpoint theo version.
- [Sonatype — Service Metrics Data API](https://help.sonatype.com/en/service-metrics-data-api.html): metrics JSON và quyền nexus:metrics:read.
- [Sonatype — Logging](https://help.sonatype.com/en/logging.html): nexus.log, request.log, log viewer và log retention.
- [Sonatype Support — Troubleshoot Nexus Repository crash or no response](https://support.sonatype.com/hc/en-us/articles/43632854386963-How-to-troubleshoot-when-Nexus-Repository-suddenly-crashed-or-is-not-responding): diagnostics trước restart, thread dump, system memory và logs.
- [Oracle — Java command reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): unified JVM logging và cấu hình GC log.
