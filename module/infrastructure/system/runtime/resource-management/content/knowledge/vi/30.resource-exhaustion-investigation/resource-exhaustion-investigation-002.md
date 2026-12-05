# Thu thập bằng chứng với chi phí phù hợp khi hệ thống đang quá tải

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải; theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Khi service quá tải, việc điều tra cũng tiêu thụ CPU, memory, disk, I/O và thời gian của thread đang cần phục vụ request. Một lệnh chẩn đoán nặng có thể làm pause JVM, tăng disk pressure, tạo thêm allocation hoặc khiến process đang yếu mất khả năng phản hồi.

Vì vậy, thu thập bằng chứng cần có **ngân sách chi phí**. Bắt đầu từ telemetry đã tồn tại và snapshot nhẹ; chỉ nâng mức chẩn đoán khi một câu hỏi cụ thể chưa được trả lời. Mỗi lần thu thập phải có phạm vi, thời lượng, output cap, owner và điều kiện dừng. Mục tiêu là xác định resource nào cạn, workload nào tạo áp lực, và thao tác nào có thể khôi phục capacity mà không làm incident trầm trọng hơn.

## 1. Điều tra overload khác với điều tra trên hệ thống khỏe

Khi hệ thống khỏe, có thể chạy profiler hoặc lấy heap dump để phân tích sâu. Khi hệ thống đang quá tải, các thao tác đó cạnh tranh cùng CPU, memory, disk và safepoint với workload production. Cần ưu tiên bằng chứng đủ để đưa ra quyết định vận hành ngay, sau đó mới thu thập sâu nếu còn headroom.

Ví dụ:

- CPU container bị throttling: cần biết quota, throttled time, runnable threads và latency trước khi chạy profiler toàn thời gian.
- Heap gần max: không nên lập tức tạo heap dump lớn nếu container memory/disk không còn headroom.
- FD cạn: đếm descriptor và nhóm socket trước; chạy `lsof` toàn process có thể tạo output lớn.
- Thread pool nghẽn: lấy vài thread dump có khoảng cách để phân biệt thread đang tiến triển với thread mắc kẹt.
- Connection pool pending cao: lấy metric pool và downstream latency trước khi bật debug log cho mọi request.

## 2. Nguyên tắc thu thập bằng chứng

1. **Dùng dữ liệu đã có trước:** metrics, logs, traces, GC logs, JFR recording đang chạy và deployment events.
2. **Đặt câu hỏi cụ thể:** ví dụ heap live set tăng hay chỉ allocation churn; CPU bị throttling hay thread đang chờ I/O?
3. **Chọn phép đo rẻ nhất có thể phân biệt giả thuyết:** không lấy heap dump nếu RSS/cgroup evidence đã chỉ ra sidecar hoặc file cache.
4. **Giới hạn thời gian và kích thước:** duration, file size, số dòng, số process và sampling rate.
5. **Lấy mẫu có thể so sánh:** ghi timestamp, PID/container, JDK, workload và khoảng thời gian.
6. **Không làm thay đổi hệ thống ngoài ý muốn:** tránh restart, force GC, tăng log level toàn cục hoặc thay limit trong lúc chưa rõ nguyên nhân.
7. **Giữ dữ liệu nhạy cảm an toàn:** thread dump, heap dump, system properties và packet capture có thể chứa token, query, URL hoặc dữ liệu người dùng.
8. **Dừng khi đã đủ bằng chứng để quyết định:** chẩn đoán thêm không phải lúc nào cũng làm giảm rủi ro.

## 3. Xây ngân sách chi phí cho diagnostics

Mỗi thao tác nên được đánh giá trên nhiều chiều:

| Chi phí | Câu hỏi cần trả lời | Ví dụ tác động |
|---|---|---|
| CPU | Có thêm sampling, parsing hoặc stack walking không? | Profiler, heap histogram, `strace` |
| Safepoint/pause | JVM có thể dừng hoặc đồng bộ thread không? | Một số heap/class diagnostics, thread dump |
| Memory | Có tạo buffer, object hoặc bản sao dữ liệu không? | Heap dump generation, exporter backlog |
| Disk/I/O | Output lớn đến đâu, disk còn bao nhiêu? | Heap dump, JFR file, verbose logs |
| Network | Có gửi nhiều telemetry hoặc capture packet không? | Trace export, packet capture |
| Cardinality | Có tạo quá nhiều time series hoặc log events không? | Per-request labels, debug logging |
| Security | Artifact có chứa dữ liệu nhạy cảm không? | Heap dump, thread dump, system properties |

Đặt budget cụ thể trước khi chạy: tối đa bao lâu, output tối đa bao nhiêu MiB, ghi ở filesystem nào, ai được truy cập và khi nào xóa. Nếu không thể trả lời các câu hỏi này, chưa nên chạy diagnostics nặng.

## 4. Các tầng thu thập bằng chứng

| Tier | Nguồn | Chi phí tương đối | Mục đích |
|---|---|---|---|
| 0 – Existing telemetry | Dashboard, counters, traces, logs đã có | Rất thấp | Xác định thời điểm, phạm vi và resource nghi ngờ |
| 1 – Snapshot nhẹ | `/proc`, cgroup counters, pool metrics, `ss -s`, JVM gauges | Thấp | Kiểm tra saturation và headroom |
| 2 – Snapshot có chọn lọc | 2–3 thread dumps, `jcmd` summary, JFR ngắn, `lsof` có lọc | Trung bình | Phân biệt giả thuyết cụ thể |
| 3 – Diagnostics nặng | Heap dump, full histogram, long profiler, `strace`, packet capture | Cao/không dự đoán hoàn toàn | Điều tra sâu khi đã có lý do và đủ headroom |

Tier không phải thang đo tuyệt đối. Tác động tùy JDK, collector, số thread, heap size, kernel, container quota và trạng thái process. Kiểm tra tài liệu của runtime/version và thử nghiệm trước trên staging.

## 5. Bắt đầu bằng incident timeline

Trước khi chạy command, ghi lại:

- Thời điểm bắt đầu symptom và thời điểm alert đầu tiên.
- Service, replica, pod/container, host và PID hiện tại.
- JDK version, GC, heap flags và resource limits đang áp dụng.
- Deployment/config change gần nhất.
- Request rate, workload mix, tenant/route class và downstream status.
- SLO/latency/error rate trước, trong và sau incident.
- Các hành động mitigation đã thực hiện và timestamp của chúng.

Phân biệt wall-clock timestamp dùng để ghép log giữa hệ thống với monotonic elapsed time dùng trong một process. Ghi timezone rõ ràng, ưu tiên UTC trong artifact vận hành. PID có thể thay đổi sau restart; gắn artifact với container/pod identity và process start time.

## 6. Tier 0: dùng telemetry đã có

Đây thường là bước có chi phí thấp nhất vì dữ liệu đã được thu thập trước khi incident:

- CPU process/container, CPU throttling và runnable thread.
- Heap used/committed/max, post-GC occupancy, GC pause và allocation rate.
- RSS, cgroup memory usage/events, direct buffer và NMT nếu đã bật.
- Queue depth/bytes/oldest age, executor active/queued/rejected.
- Connection pool active/idle/pending/acquire wait.
- FD count, socket state, thread count và disk headroom.
- Request rate, throughput, p95/p99, timeout, retry và rejection.
- Trace span theo downstream và deploy/config event.

Không bật thêm mọi metric cùng lúc chỉ vì dashboard đang thiếu một đường biểu diễn. Trước tiên xác định metric nào có thể trả lời giả thuyết và có sẵn từ exporter hiện tại.

## 7. So sánh baseline, incident và recovery

Một snapshot hiện tại khó có ý nghĩa nếu không có baseline cùng workload. So sánh ít nhất ba giai đoạn:

| Giai đoạn | Câu hỏi |
|---|---|
| Baseline khỏe | Mức sử dụng bình thường theo traffic và workload tương tự là bao nhiêu? |
| Incident | Resource nào thay đổi đầu tiên và thay đổi theo tốc độ nào? |
| Recovery | Sau mitigation, metric nào giảm và metric nào vẫn bị giữ? |

Ví dụ heap used tăng trong incident nhưng post-GC occupancy vẫn như baseline có thể là allocation churn. RSS tăng trong khi heap ổn định có thể là direct/native memory, thread stack hoặc file-backed pages. Connection pool pending tăng trước timeout có thể chỉ ra downstream saturation.

## 8. Tier 1: snapshot process và container trên Linux

Thu thập một nhóm thông tin nhỏ, tránh đọc toàn bộ `/proc` hoặc `smaps` nhiều lần:

```bash
PID=<java-pid>

date -u
cat /proc/$PID/status
cat /proc/$PID/limits
cat /proc/$PID/io
cat /proc/$PID/cgroup
```

`/proc/<pid>/status` cho biết RSS snapshot, số thread và một số memory fields; `limits` cho thấy soft/hard limits; `io` có counters I/O; `cgroup` chỉ ra hierarchy/path mà process tham gia. Đọc các file này thường nhẹ hơn heap dump hoặc full process scan.

Không giả định `/sys/fs/cgroup/` root của shell chính là cgroup của process nếu đang ở host, container lồng nhau hoặc namespace khác. Dùng thông tin `/proc/<pid>/cgroup` để tìm đúng cgroup path trong mount namespace có quyền truy cập.

## 9. Snapshot cgroup CPU và memory

Với cgroup v2, các file thường hữu ích:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
```

Counter như `usage_usec`, `nr_throttled`, `throttled_usec` và event counts cần được lấy ít nhất hai mẫu để tính delta. Một snapshot đơn lẻ không cho biết tốc độ tăng.

Trong cgroup lồng nhau, ancestor cũng có thể áp CPU/memory limit. Nếu leaf cgroup không có quota riêng nhưng process vẫn bị throttling, kiểm tra parent cgroup và node-level pressure. Đừng kết luận từ một file path duy nhất.

## 10. Tier 1: CPU và scheduler evidence

Những lệnh ngắn có thể giúp phân biệt CPU-bound với resource wait:

```bash
vmstat 1 5
pidstat -p <pid> 1 5
ps -o pid,pcpu,pmem,nlwp,stat,etime,cmd -p <pid>
top -H -b -n 1 -p <pid>
```

`pidstat`/`vmstat`/`top` tùy thuộc gói sysstat/procps và quyền trên node. Lấy một cửa sổ ngắn, không chạy hàng chục tiến trình monitor đồng thời.

Diễn giải cùng lúc:

- Process CPU cores và cgroup CPU quota/throttling.
- Runnable threads và load average.
- Thread state, CPU time theo thread nếu có.
- Request throughput, service time và queue age.

CPU cao cùng runnable threads và throttling gợi ý CPU saturation. CPU thấp cùng latency cao thường yêu cầu kiểm tra I/O wait, pool pending, lock contention hoặc downstream.

## 11. Tier 1: heap và GC summary

Ưu tiên metrics exporter/JMX đã có. Nếu cần snapshot JVM, có thể dùng lệnh summary phù hợp JDK:

```bash
jcmd <pid> GC.heap_info
```

Lệnh này cho thông tin heap theo collector/runtime; mức chi tiết và impact phụ thuộc JDK. Không chạy lặp liên tục trong tight loop. Ghép với GC logs hiện có và post-GC occupancy.

Không yêu cầu full GC chỉ để xem heap used. Full GC có thể tạo pause lớn, thay đổi trạng thái hệ thống và làm mất bằng chứng về allocation/retention tự nhiên.

## 12. Tier 1: queue, pool và application counters

Trước khi lấy thread dump, xem các metric ít tốn kém:

- Executor pool size, active count, queue size/capacity và rejection count.
- Queue bytes, oldest task age, enqueue/dequeue rate.
- JDBC/HTTP pool active, idle, pending và acquisition timeout.
- Semaphore permits, in-flight operations và per-destination concurrency.
- Request deadline remaining, retry count và cancellation completion.

Đây thường là cách nhanh nhất để nhận biết worker đang bị giữ bởi downstream hay queue chỉ đơn giản có burst ngắn. Không export raw request ID/tenant ID làm metric label để điều tra; dùng workload class hoặc tenant tier có cardinality giới hạn.

## 13. Tier 1: FD và socket summary

Đếm FD trước khi chạy công cụ liệt kê mọi file:

```bash
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
ss -s
```

`ss -s` đưa ra summary socket trên hệ thống. Nếu nghi socket leak hoặc connection churn, tiếp tục với query được giới hạn theo port/state/process khi quyền hỗ trợ. Tránh dump toàn bộ socket table trên node có hàng trăm nghìn connection nếu chưa cần.

Đếm FD cao không tự chứng minh leak. So sánh với baseline, connection pool max, inbound keep-alive và xu hướng theo thời gian. FD count tăng liên tục sau khi traffic giảm là dấu hiệu đáng điều tra.

## 14. Tier 1: disk và filesystem headroom

Diagnostics có thể tạo file lớn, do đó kiểm tra trước:

```bash
df -h <diagnostic-filesystem>
df -i <diagnostic-filesystem>
du -sh <diagnostic-directory>
```

`df -h` cho dung lượng, `df -i` cho inode. `du` có thể quét nhiều file trong thư mục lớn; chỉ chạy trên directory đã biết và giới hạn phạm vi. Kiểm tra ephemeral storage quota của pod/container nếu có.

Không ghi heap dump hoặc JFR vào filesystem đang gần đầy, shared volume của workload quan trọng hoặc thư mục log có retention tự động xóa.

## 15. Tier 2: thread dump có giới hạn

Thread dump hữu ích khi nghi:

- Worker pool starvation hoặc thread bị block.
- Deadlock/lock contention.
- Nhiều thread chờ cùng connection pool/semaphore.
- Thread leak hoặc executor không bounded.
- CPU nóng ở một số thread.

Với HotSpot:

```bash
jcmd <pid> Thread.print -l
```

Lấy 2–3 dump cách nhau khoảng 5–10 giây nếu cần biết thread có tiến triển không. Cùng một stack lặp lại trong nhiều dump là bằng chứng mạnh hơn một snapshot; tuy nhiên, thread chờ bình thường cũng có thể lặp stack. Đối chiếu thread state, lock owner, CPU time và pool metrics.

Thread dump có thể lớn theo số thread và có thể gây safepoint/coordination cost. Không thu thập liên tục mỗi giây trên JVM có hàng chục nghìn threads. Trước khi lưu, xác định output path, kích thước và quyền truy cập.

### Thread dump không phải CPU profile

Thread dump cho biết stack/state tại một thời điểm. Nó không đo chính xác thời gian CPU đã tiêu thụ. Với CPU hotspot, dùng thread CPU time hoặc JFR/CPU profiler có sampling rate bounded.

## 16. Tier 2: JFR recording ngắn

Java Flight Recorder có thể thu thập CPU samples, allocation samples, GC, lock contention, thread scheduling và I/O events. Nếu chưa có recording đang chạy, có thể bắt đầu recording ngắn theo JDK/runtime hỗ trợ:

```bash
jcmd <pid> JFR.start name=incident settings=default duration=90s filename=/secure-diagnostics/incident.jfr
```

`default` thường hướng tới overhead thấp hơn `profile`; event selection phụ thuộc JDK và recording configuration. Nếu câu hỏi cần allocation/CPU detail sâu hơn, cân nhắc profile settings trong cửa sổ ngắn sau khi đánh giá headroom. Không mặc định bật profile recording dài trong lúc CPU đã saturated.

Kiểm tra recording:

```bash
jcmd <pid> JFR.check
```

Giới hạn duration, file size/retention, số recording đồng thời và nơi lưu. JFR có thể chứa class names, stack traces, URLs hoặc custom event fields; bảo vệ artifact như dữ liệu vận hành nhạy cảm.

## 17. Tier 2: NMT khi đã được bật từ lúc JVM khởi động

Native Memory Tracking giúp xem một phần native memory do HotSpot quản lý. Nó phải được bật khi JVM khởi động; không thể bật đầy đủ hồi tố trong incident:

```bash
jcmd <pid> VM.native_memory summary
# Lấy baseline ở thời điểm bắt đầu cửa sổ theo dõi:
jcmd <pid> VM.native_memory baseline
# Chờ workload chạy trong khoảng đã chọn, sau đó lấy delta:
jcmd <pid> VM.native_memory summary.diff
```

`summary.diff` chỉ có ý nghĩa so với baseline đã đặt trước đó; đừng chạy ba lệnh liên tiếp rồi coi chúng là một phép đo tăng trưởng. Baseline/diff hữu ích khi cần xem nhóm memory nào tăng trong một khoảng thời gian. NMT có overhead và không bao gồm mọi allocation từ third-party native libraries hoặc kernel. Nếu NMT chưa bật, không restart production chỉ để bật nó khi incident đang diễn ra; lên kế hoạch bật có kiểm soát ở lần rollout phù hợp.

## 18. Tier 2: FD/socket detail có chọn lọc

Khi FD count cho thấy vấn đề, mới liệt kê descriptor:

```bash
ls -l /proc/<pid>/fd
lsof -nP -p <pid>
ss -tanp
```

Ba lệnh này có thể tạo output lớn hoặc tốn thời gian khi process giữ rất nhiều descriptor/socket. Ưu tiên lọc theo loại, port, state hoặc nhóm resource; capture một lần có timestamp và dừng khi đã xác định nhóm FD tăng.

`lsof` có thể không có sẵn hoặc thiếu quyền; `/proc/<pid>/fd` là nguồn Linux trực tiếp nhưng symlink có thể thay đổi trong lúc đọc. Đừng xem snapshot này là giao dịch nguyên tử.

## 19. Tier 3: heap dump – chỉ khi có câu hỏi cụ thể

Heap dump hữu ích khi cần xác định object graph đang giữ heap, dominator và GC roots. Nhưng đây là thao tác có chi phí cao:

- Có thể gây pause hoặc tăng latency đáng kể.
- Có thể cần disk gần bằng quy mô heap dump, đôi khi lớn hơn tùy format/compression.
- Có thể tạo I/O burst và làm đầy filesystem.
- Artifact chứa dữ liệu nhạy cảm trong object graph.
- Phân tích heap dump cũng tiêu thụ memory/CPU trên máy phân tích.

Chỉ tạo khi:

1. Evidence hiện có cho thấy heap retention/live set tăng và heap dump có thể trả lời owner nào đang giữ object.
2. Container/process còn đủ memory/disk headroom hoặc có quy trình capture an toàn.
3. Có approval/incident owner phù hợp theo runbook tổ chức.
4. Có output path, quota, retention, encryption/access control và cleanup plan.
5. Đã cân nhắc ảnh hưởng tới SLO và khả năng restart/failover.

Với HotSpot, `jcmd <pid> GC.heap_dump <file>` có thể tạo heap dump; command impact có thể cao và hành vi GC phụ thuộc options/JDK. Đọc `jcmd <pid> help GC.heap_dump` trên đúng runtime trước khi dùng. Không chạy lặp hoặc tạo nhiều dump liên tiếp.

## 20. Tier 3: class histogram và heap inspection

`jcmd <pid> GC.class_histogram` có thể cho biết class nào chiếm nhiều instance/bytes. Tuy nhiên, class histogram trên heap lớn có thể tốn CPU và gây pause; một số mode/option có thể yêu cầu GC. Xem command help của đúng JDK và chọn mode ít ảnh hưởng nhất.

Không chạy histogram liên tục để xem object growth. Nếu cần so sánh, lấy tối đa số snapshot đã định trước và chỉ khi process có headroom. Histogram không cho biết đầy đủ object nào đang giữ object nào; heap dump/dominator analysis mới trả lời quan hệ retention sâu hơn.

## 21. Tier 3: profiler, strace và packet capture

Những công cụ này có thể trả lời câu hỏi chuyên biệt nhưng phải dùng thận trọng:

| Công cụ | Câu hỏi | Rủi ro/giới hạn |
|---|---|---|
| CPU profiler | Method/stack nào tiêu thụ CPU? | Sampling overhead, attach/agent impact |
| Allocation profiler | Class/stack nào tạo nhiều object? | Event volume và memory overhead |
| `strace` | Syscall nào bị block/fail? | `ptrace` overhead, syscall timing thay đổi, output lớn |
| `tcpdump` | Có retransmit/reset/handshake issue không? | Packet volume, disk, privacy và capture overhead |
| `perf` | CPU/kernel scheduling/hotspot ở mức OS? | Quyền kernel, sampling overhead, symbol availability |

Không attach đồng thời nhiều profiler/tracer. Chọn một giả thuyết, một công cụ, một process, một cửa sổ ngắn và một output cap. Dừng ngay nếu latency/error rate hoặc resource headroom xấu đi.

## 22. Logs: tăng thông tin mà không tạo log storm

Trong overload, debug logging toàn request có thể làm CPU và disk tăng, lock logger contention và kéo latency lên. Ưu tiên:

- Dùng log đã có với timestamp, severity, component và correlation ID.
- Bật log level cho một package/component cụ thể, trong thời gian ngắn và có auto-revert.
- Rate-limit hoặc sample repetitive error.
- Ghi một summary theo interval thay vì log mỗi request.
- Không log body, authorization header, cookies, token hoặc raw secrets.
- Giới hạn stack trace repetition khi cùng lỗi lặp hàng nghìn lần.

Đừng tắt toàn bộ error logs để giảm tải; giữ counters/summary cho các failure quan trọng. Nếu log pipeline downstream đang nghẽn, dùng local bounded buffer hoặc fallback đã được thiết kế, không chuyển sang file vô hạn.

## 23. Traces: sample theo câu hỏi

Trace hữu ích để thấy thời gian nằm ở queue, pool acquisition hay downstream. Trong overload:

- Ưu tiên tail-based sampling cho trace chậm/lỗi nếu collector có capacity.
- Giới hạn trace size, span count và attribute count.
- Sample theo route/workload class hoặc error class có cardinality kiểm soát.
- Không tạo span cho mọi internal loop/chunk nếu không cần.
- Kiểm tra collector/export queue để telemetry không gây thêm backlog.
- Giữ trace ID cho một số request đại diện để ghép logs/metrics.

Tail sampling cần giữ trace trong buffer trước khi quyết định; collector có thể tự quá tải. Nếu collector saturation, giảm sampling/attribute volume và giữ local metrics/error summaries.

## 24. Sampling interval và số snapshot

Chọn interval theo tốc độ thay đổi của symptom:

- Counter/gauge nhẹ: scrape theo interval metrics đã định, ví dụ 10–30 giây tùy service.
- Thread dump: vài snapshot cách nhau vài giây khi cần phân biệt progress/blocking.
- JFR: một recording ngắn có start/end rõ ràng.
- Heap dump: tối đa một capture theo quyết định có chủ đích, không polling.
- `smaps`, `lsof`, socket detail: chỉ khi snapshot nhẹ chỉ ra cần phân tích sâu.

Không có interval đúng cho mọi service. Điều quan trọng là không tạo vòng polling quá nhanh, không chạy nhiều collector cùng đọc cùng một process, và không giữ artifact vô thời hạn.

## 25. Output cap và nơi lưu artifact

Trước khi thu thập, quy định:

- Directory riêng, quyền truy cập giới hạn.
- Dung lượng trống tối thiểu và filesystem quota.
- Max file size, max count và retention TTL.
- Compression nếu phù hợp và không tạo CPU spike.
- Tên artifact chứa service, instance, timestamp và loại evidence; không chứa user data.
- Checksum/metadata nếu artifact chuyển qua nhiều hệ thống.

Không ghi heap dump vào `/tmp` mặc định nếu đó là tmpfs có thể ăn trực tiếp memory container. Không ghi vào volume dùng chung với dữ liệu quan trọng khi disk headroom thấp.

## 26. Không tạo diagnostic amplification

Diagnostic amplification xảy ra khi thao tác điều tra làm tăng đúng loại tải đang gây incident:

- CPU saturated + profiler/event logging quá dày → CPU càng thiếu.
- Heap gần max + debug object capture/heap dump → memory pressure tăng.
- Disk đầy + verbose logs/heap dump → filesystem cạn nhanh hơn.
- Thread pool cạn + diagnostic endpoint chạy trên cùng pool → endpoint điều tra cũng không phản hồi.
- Network bão hòa + trace export/packet capture → tăng traffic.
- FD cạn + mở thêm file output/socket → khó mở resource cần thiết.

Giải pháp:

1. Dùng control path hoặc diagnostics channel có resource cap riêng.
2. Chạy một phép đo tại một thời điểm.
3. Giới hạn duration, frequency và output.
4. Tạm dừng hoặc giảm các background diagnostics không thiết yếu.
5. Kiểm tra metric sau mỗi capture; dừng nếu symptom xấu đi.
6. Dùng node/replica khác hoặc offline artifact analysis khi phù hợp.

## 27. Thu thập trên một replica hay toàn fleet?

Không phải lúc nào cũng cần dump tất cả replica:

- Bắt đầu bằng fleet-level metrics để xác định một replica hay toàn service.
- Chọn một instance đại diện có symptom rõ nhưng còn headroom.
- Nếu chỉ một replica bất thường, so sánh config, traffic affinity, host/node và age.
- Nếu tất cả replica cùng bị, ưu tiên common dependency, deployment hoặc traffic shift.
- Chỉ mở rộng capture khi có khác biệt có ý nghĩa giữa instance.

Heap dump/thread dump đồng loạt trên toàn fleet có thể tạo CPU/disk spike và làm mất nhiều replica cùng lúc. Tránh fan-out diagnostics không giới hạn.

## 28. Bảo vệ control-plane và diagnostics path

Health/readiness, metrics scrape, cancellation và shutdown cần đủ capacity để vận hành khi data plane overload. Nếu diagnostics endpoint dùng chung executor với request traffic, nó có thể bị queue starvation.

Thiết kế an toàn:

- Dành một pool nhỏ, bounded cho control-plane/management.
- Không cho endpoint diagnostics chạy heap dump tùy ý theo HTTP request.
- Yêu cầu authentication/authorization và audit cho capture nặng.
- Rate-limit diagnostic actions và chỉ cho phép operation đã allowlist.
- Timeout và giới hạn response size.
- Nếu control-plane pool cũng saturation, dùng out-of-process/container runtime/host diagnostics.

## 29. Decision tree theo symptom

| Symptom | Bằng chứng rẻ đầu tiên | Bước tiếp theo nếu chưa rõ |
|---|---|---|
| CPU cao/throttling | Process CPU, `cpu.stat`, runnable threads, latency | Thread CPU/JFR ngắn, CPU profile có cap |
| Heap gần max | Heap pools, GC logs, post-GC occupancy, allocation rate | JFR allocation; heap dump nếu retention cần chứng minh |
| RSS/cgroup memory tăng | RSS, `memory.current`, `memory.stat`, direct buffer, thread count | NMT diff, `smaps_rollup`, allocator metrics |
| `EMFILE`/FD tăng | `/proc/<pid>/limits`, FD count, pool metrics, `ss -s` | Lọc `/proc/<pid>/fd`, `lsof` có giới hạn |
| Không tạo được thread | `/proc/<pid>/status`, pids cgroup, `TasksMax`, thread count | 2–3 thread dumps, NMT/thread stack analysis |
| Request timeout nhưng CPU thấp | Queue/pool wait, downstream trace, thread states | Thread dump, socket state hoặc bounded syscall trace |
| Connection pool pending | Pool metrics, acquire latency, downstream health | Destination-specific traces, limited socket inspection |
| Disk pressure | `df -h`, `df -i`, temp/log size | Xác định file owner và retention trước khi xóa |

## 30. Quy trình điều tra theo từng bước

1. Xác nhận incident scope, owner, timeline và SLO bị ảnh hưởng.
2. Xem dashboard/alerts đã có; xác định resource dimension đầu tiên đổi khác.
3. So sánh baseline với incident và recovery.
4. Chụp process/cgroup snapshot nhẹ và ghi timestamp.
5. Xác định giả thuyết cụ thể: CPU, heap, native memory, FD, threads, pool, disk hay downstream.
6. Chọn một Tier 2 capture ngắn nhất có thể trả lời giả thuyết.
7. Đánh giá lại latency, error rate, headroom và output size sau capture.
8. Chỉ nâng lên Tier 3 nếu evidence trước đó chưa đủ và có headroom/approval.
9. Mitigate bằng cách giảm admission/concurrency, shed best-effort, tăng headroom hợp lệ hoặc fail over theo runbook.
10. Xác minh resource usage và SLO phục hồi; ghi rõ hành động nào làm thay đổi metric.
11. Bảo vệ, chuyển và xóa artifact theo retention policy.
12. Sau incident, bổ sung telemetry/automation để lần sau ít cần diagnostics nặng hơn.

Không trì hoãn mitigation chỉ để hoàn thành bộ sưu tập evidence. Khi hard limit sắp chạm hoặc request critical không còn phục vụ được, ưu tiên hành động bảo vệ service theo runbook.

## 31. Ví dụ: heap pressure và allocation spike

Một JVM có heap used tăng nhanh, p99 latency xấu và GC frequency cao. Quy trình hợp lý:

1. Xem heap used/committed/max, post-GC occupancy và GC pause đã có.
2. Xem allocation rate và request rate theo workload class.
3. Nếu post-GC occupancy ổn định nhưng allocation rate tăng, nghi allocation churn; dùng JFR ngắn để tìm allocation stack.
4. Nếu post-GC live set tăng qua nhiều chu kỳ và cùng workload, xem heap histogram hoặc cân nhắc heap dump nếu đủ disk/memory headroom.
5. Đối chiếu deploy/cache growth/retention và request payload.
6. Giảm concurrency/payload hoặc shed bulk để hạ allocation rate trong lúc điều tra.

Không chạy full GC chỉ để làm heap graph đẹp hơn; thao tác đó thay đổi trạng thái đang cần quan sát và có thể gây pause.

## 32. Ví dụ: native memory hoặc cgroup pressure

Heap used ổn định nhưng container memory.current gần memory.max:

1. Đọc RSS process và cgroup `memory.stat`/`memory.events`.
2. Xem direct buffer metrics, thread count và NMT nếu đã bật.
3. Nếu anonymous memory tăng, điều tra direct/native allocation và thread stacks.
4. Nếu file cache hoặc sidecar tăng, xác định process/volume owner.
5. Dùng `smaps_rollup` một lần nếu cần phân biệt anonymous/file-backed RSS.
6. Giảm streaming concurrency hoặc buffer size nếu direct memory tăng.

Heap dump thường không phải bằng chứng đầu tiên hữu ích cho native/cgroup memory pressure.

## 33. Ví dụ: thread pool và connection pool starvation

Request latency tăng, CPU thấp, executor active count chạm max và JDBC pending tăng:

1. Xem executor queue depth/age, active worker và rejection.
2. Xem JDBC active/idle/pending, acquire wait và query duration.
3. Xem downstream DB latency/error và connection cap.
4. Lấy 2–3 thread dumps cách nhau vài giây để xem worker đang ở JDBC call, lock hay code khác.
5. Không tăng thread pool trước khi xác định DB capacity; thêm worker có thể làm DB overload nặng hơn.
6. Giảm admission/concurrency, đặt query/connection timeout và cancel stale work.

Thread dump trên mọi replica không cần thiết nếu metrics đã xác định một nhóm instance cùng bị ảnh hưởng.

## 34. Evidence manifest và chain of custody

Mỗi artifact nên có metadata tối thiểu:

| Field | Ví dụ |
|---|---|
| Incident ID | `INC-2026-042` |
| Service/instance | Service name, pod UID, container ID |
| Process | PID, process start time, JDK version |
| Capture time | UTC timestamp và duration |
| Tool/config | `jcmd Thread.print -l`, JFR settings, sampling interval |
| Scope | Một PID, một container, một cgroup hoặc một destination |
| Output size | Bytes/MiB và file count |
| Operator/owner | Người hoặc automation chịu trách nhiệm |
| Reason | Giả thuyết/câu hỏi mà artifact trả lời |
| Retention | TTL, access group và cleanup date |

Không đưa credential, token hoặc payload vào tên file/metadata. Với artifact cần chuyển cho nhóm khác, giữ checksum và ghi nhận ai truy cập/chuyển artifact theo quy định bảo mật.

## 35. Những điều không nên làm khi đang overload

- Không chạy heap dump hoặc class histogram hàng loạt trên mọi replica.
- Không bật DEBUG/TRACE cho toàn service vô thời hạn.
- Không chạy `lsof`, `ss -tanp`, `smaps` hoặc `strace` lặp với output không giới hạn.
- Không attach nhiều profiler/tracer đồng thời.
- Không ép Full GC chỉ để xem heap usage.
- Không restart process trước khi lấy bằng chứng cần thiết, trừ khi runbook ưu tiên khôi phục.
- Không tăng `-Xmx`, thread pool hoặc connection pool khi chưa kiểm tra container/dependency headroom.
- Không xóa file log/temp theo pattern rộng khi chưa xác định owner và retention.
- Không gửi heap/thread dump lên nơi lưu trữ công khai hoặc không được bảo vệ.
- Không tiếp tục capture nếu latency, error rate, disk hoặc memory xấu đi.

## 36. Kiểm thử runbook diagnostics

Trước khi dùng trong incident thật, diễn tập trên staging/canary:

1. Đo overhead baseline của metrics, thread dump và JFR default/profile.
2. Xác định thời gian chạy và output size theo heap/thread count thực tế.
3. Thử khi CPU quota thấp, heap pressure và disk headroom hạn chế.
4. Kiểm tra lệnh diagnostics có hoạt động trong container/PID namespace không.
5. Xác minh permission của user chạy `jcmd`/`jstack` và attach policy.
6. Test log/JFR/heap artifact rotation, encryption, access và deletion.
7. Đo impact của `lsof`, `smaps_rollup`, `strace` và packet capture trước khi đưa vào runbook.
8. Định nghĩa stop condition và fallback nếu capture không hoàn tất.
9. Diễn tập escalation approval cho Tier 3.
10. Sau test, xác minh diagnostics không để lại recording, temp file hoặc agent.

Runbook tốt cần nêu cả chi phí và điều kiện dừng, không chỉ liệt kê command.

## 37. Checklist trước mỗi lần capture

1. Câu hỏi cụ thể cần trả lời là gì?
2. Telemetry hiện có đã đủ chưa?
3. Đây là Tier 0, 1, 2 hay 3?
4. Resource nào sẽ chịu chi phí: CPU, pause, memory, disk, I/O hay network?
5. Process/container còn headroom không?
6. Capture scope, duration, sampling rate và output cap là bao nhiêu?
7. Filesystem có đủ space/inode và không phải tmpfs nguy hiểm không?
8. Ai sở hữu capture và ai sẽ dừng nếu impact tăng?
9. Artifact có chứa dữ liệu nhạy cảm không; nơi lưu có được bảo vệ không?
10. Mitigation có cần làm trước hoặc song song với capture không?
11. Khi nào capture được coi là đủ và dừng?
12. Retention/cleanup plan là gì?

## 38. Những điểm cần ghi nhớ

- Diagnostics cũng tiêu thụ CPU, memory, disk, I/O, network và thời gian của process đang quá tải.
- Bắt đầu từ telemetry có sẵn, sau đó lấy snapshot process/cgroup nhẹ.
- Dùng tiered collection: metrics/proc trước, thread dump/JFR ngắn sau, heap dump/profiler/strace/packet capture cuối cùng.
- Mỗi capture cần câu hỏi cụ thể, phạm vi, duration, output cap, owner và stop condition.
- So sánh baseline, incident và recovery; snapshot đơn lẻ thường không đủ để kết luận leak hoặc saturation.
- Không cộng heap, non-heap, direct buffers, RSS và cgroup memory như các đại lượng độc lập.
- Thread dump là snapshot stack/state, không phải CPU profile; lấy vài mẫu cách nhau để quan sát progress.
- JFR có thể hữu ích với recording ngắn; profile settings thường tốn hơn default và cần đánh giá headroom.
- Heap dump/class histogram có thể gây pause, I/O và disk pressure; chỉ chạy khi có giả thuyết và kế hoạch artifact.
- NMT chỉ hữu ích nếu đã bật từ lúc JVM khởi động và không bao phủ mọi native allocation.
- Tránh diagnostic amplification: một công cụ, một process, cửa sổ ngắn, output bounded.
- Không trì hoãn mitigation để thu thập đủ mọi artifact; khôi phục service theo runbook khi hard limit sắp chạm.
- Bảo vệ thread/heap/JFR artifacts vì chúng có thể chứa dữ liệu nhạy cảm.

Thu thập bằng chứng với chi phí phù hợp giúp đội vận hành hiểu resource nào đang cạn mà không biến công việc điều tra thành một nguồn overload mới. Khi bắt đầu từ telemetry, tăng mức chẩn đoán theo giả thuyết, giới hạn capture và dừng đúng lúc, service giữ được headroom để tiếp tục phục vụ trong khi incident được khoanh vùng và xử lý.
