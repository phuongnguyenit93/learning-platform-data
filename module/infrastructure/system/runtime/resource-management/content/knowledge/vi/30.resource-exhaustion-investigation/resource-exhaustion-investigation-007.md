# Nhận diện phân biệt CPU cao, GC cao và I/O chậm

## Mục tiêu

Khi request chậm, CPU tăng hoặc throughput giảm, ba nhóm nguyên nhân thường bị quy về cùng một vấn đề: CPU thực thi ứng dụng, garbage collection (GC) và I/O. Chúng có thể xuất hiện cùng lúc nhưng cần cách đo khác nhau.

- **CPU cao**: process hoặc một nhóm thread tiêu thụ nhiều CPU time để thực thi application code, runtime, JIT, kernel work hoặc GC.
- **GC cao**: collector chạy thường xuyên, tiêu thụ CPU đáng kể, tạo pause dài hoặc không theo kịp allocation.
- **I/O chậm**: công việc tiến triển chậm vì chờ disk, network, database, remote service, connection pool hoặc một tầng queue liên quan.

Không thể phân loại nguyên nhân chỉ từ một chỉ số. CPU cao có thể do GC; GC dài có thể là hệ quả của allocation burst; request chậm có thể do connection pool wait dù disk và network chưa có vấn đề. Cần đối chiếu request latency, process/thread CPU, GC events, thread states, I/O metrics và downstream timing trên cùng timeline.

Sau bài học, người học có thể:

- Phân biệt CPU utilization, CPU time, wall-clock latency và I/O wait.
- Xác định thread hoặc process đang tiêu thụ CPU.
- Nhận diện GC CPU, GC pause, allocation pressure và heap pressure.
- Phân biệt chờ connection pool với chờ network hoặc disk.
- Dùng thread dump, JFR, GC log và OS tools để thu thập bằng chứng.
- Chẩn đoán trong container có CPU quota hoặc memory limit.
- Xây dựng decision tree và runbook từ triệu chứng đến nguyên nhân.
- Tránh các kết luận sai khi chỉ nhìn CPU, GC count hoặc thread state.

Các ví dụ dùng Linux và HotSpot/OpenJDK. Tên metric, quyền truy cập và cú pháp log có thể khác theo kernel, JDK, container runtime và monitoring stack; kiểm tra phiên bản trước khi áp dụng.

## 1. Bắt đầu từ triệu chứng người dùng

Trước khi mở profiler, xác định điều gì đang xấu:

- Request rate giảm hay latency tăng?
- Chỉ p99/p999 tăng hay cả p50 cũng tăng?
- Error, timeout, retry hoặc rejection có tăng không?
- Tất cả endpoint chậm hay chỉ endpoint gọi một dependency?
- Sự cố bắt đầu sau deploy, traffic spike, thay đổi dữ liệu hay thay đổi hạ tầng?
- Một Pod bị ảnh hưởng hay tất cả replica?

Ghi lại khoảng thời gian chính xác và so sánh với baseline bình thường. Một CPU spike ngắn khi startup có ý nghĩa khác CPU cao kéo dài trong giờ cao điểm.

## 2. Ba loại thời gian cần phân biệt

| Đại lượng | Đo điều gì? | Ví dụ |
| --- | --- | --- |
| Wall-clock time | Thời gian trôi qua từ đầu đến cuối operation | Request mất 800 ms |
| CPU time | Thời gian thread/process thực sự được CPU thực thi | Request thread dùng 40 ms CPU |
| Wait time | Thời gian operation không tiến triển vì chờ tài nguyên/sự kiện | Chờ pool 300 ms, network 400 ms |

Một request có thể mất 800 ms nhưng chỉ tiêu thụ 40 ms CPU. Phần còn lại có thể là queueing, lock, I/O hoặc scheduler delay.

CPU time thấp không tự chứng minh I/O chậm: thread cũng có thể chờ lock, semaphore, executor queue hoặc bị descheduled. Cần phân rã từng khoảng thời gian.

## 3. Ma trận dấu hiệu ban đầu

| Quan sát | Giả thuyết cần kiểm tra đầu tiên |
| --- | --- |
| CPU process cao, throughput không tăng | Hot loop, CPU contention, GC, retry hoặc quá nhiều worker |
| CPU cao cùng GC CPU/pause tăng | Allocation pressure hoặc GC work |
| CPU thấp, request latency cao | I/O wait, pool wait, lock, queue hoặc scheduler delay |
| Disk latency tăng và I/O pressure tăng | Storage bottleneck |
| Network RTT/downstream latency tăng | Network hoặc remote dependency |
| Connection pool pending tăng | Pool exhaustion hoặc connection acquisition chậm |
| Heap sau GC tăng qua nhiều chu kỳ | Retention/leak hoặc live set tăng |
| GC count tăng nhưng pause ngắn và latency ổn định | Có thể là GC bình thường; cần xem tổng chi phí |

Đây là hướng điều tra, không phải kết luận tự động. Nhiều hàng có thể đúng cùng lúc.

## 4. CPU utilization không đồng nghĩa CPU time của request

CPU utilization thường là tỷ lệ CPU time trong một cửa sổ đo. Nó có thể được tổng hợp theo host, container, process hoặc core.

Phân biệt:

- Host CPU: mức sử dụng toàn node.
- Container CPU: CPU time được charge cho cgroup.
- Process CPU: CPU của JVM process.
- Thread CPU: CPU của từng thread.
- CPU quota/throttling: thời gian task bị giới hạn bởi cgroup.

Host còn CPU rảnh không bảo đảm container có thể dùng thêm nếu quota đã cạn. Process CPU cao cũng không cho biết thread nào hoặc code path nào đang tiêu thụ CPU.

## 5. Xác định JVM process trên Linux

Các lệnh cơ bản:

~~~bash
ps -eo pid,ppid,comm,%cpu,%mem,etime,args --sort=-%cpu | head
~~~

Tìm PID Java của service rồi dùng PID đó cho các bước tiếp theo. Trong container, PID hiển thị bên trong namespace có thể khác PID trên host.

Không gửi heap dump hoặc command output chứa credential, request body hay dữ liệu cá nhân vào nơi không được phép.

## 6. Xem CPU theo thread

~~~bash
top -H -p <pid>
~~~

Hoặc:

~~~bash
pidstat -t -p <pid> 1
~~~

Các công cụ này giúp nhận diện thread tiêu thụ CPU cao trong cửa sổ quan sát. Thread có CPU cao có thể là:

- Application worker.
- GC worker.
- JIT compiler thread.
- JVM service thread.
- Event loop.
- Thread xử lý serialization, compression hoặc crypto.

Đừng kết luận từ một sample duy nhất. Lấy nhiều sample trong lúc triệu chứng đang xảy ra.

## 7. Ghép OS thread với Java thread

Trong HotSpot, thread dump có thể hiển thị native thread ID ở dạng hex (nid). Có thể chuyển TID từ top -H sang hex:

~~~bash
printf '%x\n' <tid>
~~~

Tìm nid=0x... tương ứng trong thread dump để xem tên thread và stack trace.

Việc ghép này hữu ích khi một thread CPU-bound. Tuy nhiên, TID/PID mapping và cách hiển thị có thể khác trong container hoặc JVM implementation; xác minh bằng thread dump của chính process.

## 8. Profiling CPU bằng JFR

Java Flight Recorder (JFR) thu thập event và execution samples với overhead thường thấp hơn nhiều phương pháp tracing toàn bộ, nhưng overhead vẫn phụ thuộc cấu hình và workload.

Có thể bắt đầu recording bằng công cụ phù hợp JDK:

~~~bash
jcmd <pid> JFR.start name=cpu-investigation settings=profile duration=120s filename=/tmp/cpu-investigation.jfr
~~~

Kiểm tra cú pháp jcmd và quyền attach theo JDK/runtime. File recording có thể chứa thông tin nhạy cảm như class names, stack traces, URL hoặc metadata; bảo vệ file và giới hạn thời gian lưu.

Trong JFR, xem:

- Execution samples và hot methods.
- Thread CPU load nếu event được bật/hỗ trợ.
- Allocation events.
- GC events và pause.
- Monitor contention.
- Socket/file I/O events nếu cấu hình và JDK cung cấp.

JFR sample là bằng chứng thống kê, không phải trace đầy đủ từng instruction.

## 9. Profiling CPU bằng async-profiler hoặc perf

async-profiler có thể tạo CPU flame graph và phân biệt Java/native frames tùy cấu hình. perf có thể quan sát CPU samples ở mức Linux khi quyền kernel cho phép.

Ví dụ lệnh async-profiler phụ thuộc phiên bản và cách cài đặt:

~~~bash
asprof -d 30 -e cpu -f /tmp/cpu.html <pid>
~~~

Nếu không có async-profiler, có thể dùng perf top hoặc perf record theo policy của host. Container có thể thiếu perf event permissions.

Đọc flame graph:

- Width thể hiện tỷ trọng samples.
- Stack cao thể hiện call path, không phải thời gian wall-clock tuyệt đối.
- Hot method có thể nằm trong application, JDK, native library hoặc GC.
- Nếu phần lớn samples ở GC frames, cần đối chiếu GC logs và allocation.

## 10. Phân biệt CPU application với CPU GC

CPU process là tổng của nhiều hoạt động:

\[
CPU_{\text{process}} \approx
CPU_{\text{application}} +
CPU_{\text{GC}} +
CPU_{\text{JIT}} +
CPU_{\text{runtime/native}}
\]

Đây là mô hình phân loại, không phải phép cộng các metric có thể đo chính xác trong mọi JVM.

Nếu CPU cao:

1. Xem thread CPU ranking.
2. Xác định GC worker/JIT/compiler thread có nằm trong nhóm top không.
3. Đối chiếu JFR execution samples.
4. Đối chiếu GC log trong cùng cửa sổ.
5. Xem allocation rate và heap occupancy.

Không gọi mọi CPU spike trong JVM là application hot path.

## 11. GC count không đủ để kết luận GC cao

GC count tăng không tự chứng minh GC đang gây sự cố. Một collector có thể chạy nhiều young collections ngắn nhưng tổng pause nhỏ và throughput tốt.

Theo dõi:

- Số lần GC theo loại.
- Tổng thời gian GC.
- Pause p50/p95/p99 và maximum.
- Concurrent cycle duration.
- Allocation rate.
- Promotion/tenuring và old-generation occupancy.
- Heap occupancy sau GC.
- CPU time của GC worker nếu có thể đo.

Một metric count không có duration hoặc impact không đủ để đánh giá GC overhead.

## 12. GC pause và GC CPU là hai đại lượng khác nhau

GC pause là wall-clock time ứng dụng bị dừng trong một phase stop-the-world. GC CPU là CPU time collector dùng.

Ví dụ:

- GC worker dùng 40 ms CPU nhưng bị CPU throttling, phase có thể mất 200 ms wall time.
- Concurrent GC có thể dùng nhiều CPU mà không tạo pause tương ứng.
- Một pause có thể dài vì safepoint coordination hoặc page fault, không chỉ vì GC worker thiếu CPU.

Đọc cả pause duration, phase duration, safepoint duration, GC CPU và cgroup throttling nếu chạy container.

## 13. Bật GC logging trên JDK hiện đại

Với JDK dùng unified logging:

~~~text
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
~~~

Đảm bảo thư mục có quyền ghi và cấu hình rotation/retention. Logging quá chi tiết có thể tạo lượng log lớn.

Với JDK 8, cú pháp thường gặp:

~~~text
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
-Xloggc:/var/log/app/gc.log
~~~

Flag và format phụ thuộc vendor/build. Không trộn parser của GC log JDK 8 với unified log JDK mới mà không kiểm tra format.

## 14. Đọc GC log theo timeline

Khi xem GC log, xác định:

- Khi nào collection bắt đầu và kết thúc.
- Pause bao lâu.
- Heap trước/sau collection.
- Young/old/full/concurrent phase nào chạy.
- Có allocation failure, promotion failure hoặc evacuation failure không.
- Concurrent cycle có hoàn thành trước khi allocation pressure tăng không.
- Safepoint có kéo dài ngoài phần GC không.

Đặt GC events cạnh request latency và CPU chart. Nếu p99 tăng đúng lúc stop-the-world pause, GC có thể trực tiếp tác động request. Nếu latency tăng ngoài GC window, tìm thêm nguyên nhân.

## 15. Allocation rate và object churn

Allocation rate cao có thể làm GC chạy thường xuyên dù live set không lớn.

Ví dụ:

- Mỗi request tạo nhiều String/byte array.
- Serialization tạo buffer trung gian.
- Logging format tạo object dù log bị drop.
- Retry tạo lại request/response object.
- Copy payload nhiều lần.

Đo allocation bytes/second, allocation hot classes và allocation stack traces bằng JFR/profiler. Phân biệt allocation rate với retained heap: object được allocate nhiều có thể chết nhanh, còn object được giữ lâu tạo live set.

## 16. Live set và heap sau GC

Heap used trước GC gồm object sống và object chưa được thu hồi. Heap occupancy sau một collection thích hợp gần hơn với live set, nhưng phụ thuộc collector, concurrent phase và thời điểm đo.

Dấu hiệu cần điều tra:

- Heap sau GC tăng qua nhiều chu kỳ ở tải tương tự.
- Old-generation occupancy không trở về baseline.
- Promotion tăng bất thường.
- Cache/queue/in-flight object tăng.
- GC phải chạy thường xuyên hơn để duy trì free space.

Heap sau GC tăng có thể là workload đang giữ dữ liệu hợp lệ, không nhất thiết leak. Dùng heap dump/dominator tree để tìm owner.

## 17. GC pressure và các collector

Collector khác nhau có trade-off khác nhau:

- G1 chia heap thành region và cân bằng pause goal với throughput.
- ZGC và Shenandoah hướng tới pause ngắn bằng nhiều concurrent work hơn.
- Parallel GC ưu tiên throughput với parallel stop-the-world phases.
- Serial GC phù hợp một số workload nhỏ, đơn giản.

Không có collector nào miễn nhiễm CPU starvation, memory pressure hoặc allocation burst. Concurrent work vẫn cần CPU; stop-the-world work vẫn chịu scheduler và cgroup constraints.

## 18. GC worker và CPU quota

Nếu container có CPU limit thấp:

- GC worker có thể tranh quota với application threads.
- Quota có thể cạn sớm trong một period.
- Concurrent cycle kéo dài.
- Pause wall-clock có thể tăng.
- Application tiếp tục allocate trong lúc concurrent GC tiến triển chậm.

Tăng số GC worker có thể tăng parallelism khi CPU headroom còn, nhưng có thể làm quota cạn nhanh hơn khi quota chặt. Giảm worker có thể giảm contention hoặc kéo dài phase. Đo trước/sau thay đổi bằng cùng workload.

## 19. Safepoint không đồng nghĩa GC

JVM có thể dừng application threads để thực hiện nhiều thao tác ngoài GC, ví dụ một số deoptimization, thread dump, class redefinition hoặc runtime coordination.

Safepoint time gồm thời gian đưa thread tới safepoint và thời gian ở safepoint tùy log/event. Một request pause dài quanh safepoint không nhất thiết do heap pressure.

Đọc safepoint logs và JFR events để phân biệt:

- Time to reach safepoint.
- Time spent at safepoint.
- GC pause.
- Operation thực hiện tại safepoint.

## 20. I/O chậm không nhất thiết làm CPU cao

Khi thread chờ disk hoặc network, CPU của thread thường thấp trong lúc chờ. Nhưng service vẫn có thể bão hòa vì worker bị chiếm, queue tăng và in-flight request giữ memory.

Ví dụ:

- 100 worker cùng chờ một HTTP dependency.
- CPU chỉ 15%.
- Executor active 100/100.
- Queue depth tăng.
- Request latency p99 vượt SLO.

Đây là I/O/dependency saturation, không phải thiếu CPU trực tiếp. Thêm worker có thể làm downstream overload nặng hơn.

## 21. Phân loại I/O wait

Từ "I/O chậm" có thể chỉ nhiều tầng:

| Tầng chờ | Ví dụ | Metric cần xem |
| --- | --- | --- |
| Connection pool | Chờ lấy JDBC/HTTP connection | Pending, acquisition wait |
| Application queue | Chờ executor hoặc bounded queue | Queue depth/age |
| Disk | File read/write, fsync | Device latency, IOPS, await |
| Network | TCP connect/read/write | RTT, retransmit, socket state |
| Remote service | API/database/search | Dependency latency, error, quota |
| Lock/coordination | Monitor, semaphore, future | Thread dump, contention |

Chỉ điều tra tầng vật lý sau khi xác định thread thực sự chờ ở đâu.

## 22. Connection pool wait khác với network wait

Một request JDBC có thể trải qua:

~~~text
Request
  -> wait for connection pool
  -> acquire connection
  -> send query
  -> wait for database
  -> read result
  -> return connection
~~~

Nếu acquisition wait chiếm 300 ms và query chỉ mất 20 ms, bottleneck là pool capacity/connection lifecycle hoặc concurrency, không phải query execution.

Theo dõi:

- Active/idle connection.
- Pending borrowers.
- Acquisition latency.
- Connection usage duration.
- Validation/creation time.
- Query execution time.
- Timeout count.

Đo riêng từng phase nếu driver/pool instrumentation hỗ trợ.

## 23. Đo disk I/O trên Linux

Các lệnh thường dùng:

~~~bash
iostat -xz 1
pidstat -d -p <pid> 1
vmstat 1
~~~

`iostat` giúp xem device throughput, queue và latency-related fields; `pidstat -d` xem I/O theo process; `vmstat` cung cấp thêm trạng thái hệ thống.

Diễn giải cẩn thận:

- `await` có semantics phụ thuộc thiết bị và kernel.
- `%util` không phải lúc nào cũng thể hiện saturation chính xác trên SSD/NVMe hoặc thiết bị xử lý song song.
- Throughput cao không nhất thiết là latency cao.
- Một device chậm có thể bị che bởi cache hoặc nhiều mount/device khác nhau.

Đối chiếu device metrics với application file operation latency và container I/O limits.

## 24. Xem I/O theo process

`/proc/<pid>/io` có thể cung cấp các counter như:

- rchar/wchar: byte process đọc/ghi qua system calls.
- read_bytes/write_bytes: byte thực sự được storage layer ghi nhận theo semantics kernel.
- cancelled_write_bytes: một số write đã bị hủy/truncate.

Các counter này không thay thế latency histogram và không nhất thiết map một-một với physical device I/O. Buffered I/O, page cache, mmap và shared pages làm cách diễn giải phức tạp hơn.

Lấy delta theo thời gian thay vì chỉ xem tổng từ lúc process khởi động.

## 25. File I/O và page cache

Read từ file có thể được phục vụ từ page cache nên không tạo disk I/O tương ứng. Khi cache miss, page fault có thể phải chờ storage.

Write có thể được buffer và flush sau đó. Một `write()` hoàn tất không nhất thiết nghĩa dữ liệu đã được persist vật lý; `fsync()` có semantics khác và có thể tốn thời gian đáng kể.

Mapped file có thể phát sinh major page faults khi cần đọc page từ storage. Minor page faults không cần đọc disk từ backing store theo cùng cách.

Để phân biệt:

- Theo dõi major/minor page faults.
- Đo operation latency ở application.
- Xem device I/O và page cache metrics.
- Kiểm tra fsync/flush behavior.

## 26. Network I/O và TCP

Network delay có thể đến từ:

- DNS resolution.
- TCP connect/handshake.
- TLS handshake.
- RTT cao.
- Packet loss/retransmission.
- Receive/send buffer pressure.
- Remote server queueing.
- Proxy/load balancer.

Đo riêng connect time, TLS time, time to first byte (TTFB), response transfer và total duration nếu client instrumentation hỗ trợ.

Một request chậm do remote service có thể có CPU thấp trong JVM. Đừng tăng CPU limit trước khi xem downstream timing.

## 27. Kiểm tra socket và TCP state

Một số lệnh:

~~~bash
ss -s
ss -tan
ss -ti
~~~

Quan sát:

- ESTABLISHED count.
- TIME_WAIT và CLOSE_WAIT.
- Retransmission và RTT nếu `ss -ti` expose.
- Send/receive queue.
- Socket count theo process nếu có quyền.

CLOSE_WAIT kéo dài có thể gợi ý ứng dụng chưa close socket sau khi peer đóng. TIME_WAIT cao có thể xuất hiện do connection churn. Không kết luận leak chỉ từ một state count; xem tuổi socket, owner và connection lifecycle.

## 28. DNS, connect và TLS timing

Một HTTP request có thể chậm trước khi gửi payload:

1. DNS lookup.
2. TCP connect.
3. TLS handshake.
4. Proxy negotiation.
5. Request write.
6. Wait for response headers.
7. Read response body.

Connection reuse có thể bỏ qua nhiều bước. So sánh request dùng connection mới với request reuse connection.

Nếu DNS chậm, kiểm tra resolver latency/cache. Nếu connect chậm, kiểm tra route, SYN retries, backlog và endpoint health. Nếu TLS chậm, kiểm tra handshake rate, CPU crypto và session reuse.

## 29. Thread dump khi nghi I/O chậm

Lấy thread dump:

~~~bash
jcmd <pid> Thread.print
~~~

Hoặc dùng `jstack` theo JDK. Lấy nhiều dump cách nhau vài giây để xem thread có giữ nguyên stack hay tiến triển.

Quan sát:

- Stack trong socket read/write.
- JDBC driver hoặc HTTP client wait.
- Connection pool acquisition.
- Executor queue hoặc Future.get/join.
- Monitor/lock contention.
- Event loop bị block.

`RUNNABLE` trong Java không có nghĩa chắc chắn đang dùng CPU; thread có thể đang ở native I/O hoặc runnable nhưng chưa được scheduler cấp CPU. `WAITING` và `TIMED_WAITING` cũng không tự chứng minh I/O. Đọc stack frame và kết hợp OS/JFR metrics.

## 30. Phân biệt lock contention với I/O

Thread `BLOCKED` thường đang chờ monitor lock. `WAITING` có thể chờ condition, future, latch hoặc queue. Một thread chờ lock có thể làm request chậm dù disk/network khỏe.

Trong JFR, xem Java Monitor Enter/Wait và Thread Park events nếu có. Dùng thread dump để tìm lock owner và stack trace.

Nếu nhiều thread chờ cùng một lock:

- Xác định critical section.
- Kiểm tra I/O có diễn ra bên trong synchronized block không.
- Kiểm tra lock hold time.
- Kiểm tra contention theo thread và call path.

Không gắn nhãn tất cả thread chờ là I/O-bound.

## 31. Event loop và async I/O

Trong Netty hoặc reactive stack, một event-loop thread có thể quản lý nhiều connection. Khi event loop bị block bởi file I/O, JDBC hoặc CPU-heavy callback, nhiều request cùng chậm.

Dấu hiệu:

- Event loop thread có stack ở blocking call.
- Event loop task queue tăng.
- Nhiều connection có latency tăng cùng lúc.
- CPU có thể thấp nếu event loop đang block.

Không chạy blocking operation trên event loop. Offload sang bounded executor có concurrency/queue limit và giữ backpressure.

## 32. Đo I/O trong JFR

JFR có thể cung cấp socket read/write, file read/write, thread park và monitor contention events tùy JDK và recording settings.

Kiểm tra:

- Event duration và threshold.
- Bytes read/written.
- Host/port hoặc file path nếu event có.
- Thread thực hiện I/O.
- Call stack.
- Tương quan với request trace.

Một số event chỉ ghi khi duration vượt threshold hoặc khi cấu hình bật. Không có event không đồng nghĩa không có I/O; kiểm tra recording configuration.

## 33. Chẩn đoán CPU cao: quy trình

1. Xác định process/container và cửa sổ CPU spike.
2. Xem process CPU và host/container CPU.
3. Kiểm tra cgroup quota/throttling và CPU pressure.
4. Xem top thread bằng `top -H` hoặc `pidstat -t`.
5. Ghép native TID với Java thread dump.
6. Thu JFR CPU profile hoặc flame graph.
7. Phân loại hot stack: application, GC, JIT, runtime/native.
8. Kiểm tra retry, request rate và concurrency.
9. Đo lại sau thay đổi trên workload tương đương.

Nếu CPU cao chủ yếu ở application method, tối ưu algorithm, serialization, compression hoặc duplicate work. Nếu GC/JIT chiếm tỷ trọng lớn, chuyển sang nhánh tương ứng.

## 34. Chẩn đoán GC cao: quy trình

1. Xác định GC count, total duration và pause percentiles.
2. Đọc GC/safepoint logs trên cùng timeline với latency.
3. Đo allocation rate và top allocating classes.
4. Xem heap occupancy sau GC và old-generation trend.
5. Kiểm tra promotion, humongous allocation hoặc evacuation failure tùy collector.
6. Kiểm tra GC worker CPU và CPU throttling.
7. Nếu live set tăng, dùng heap dump/dominator tree tìm retention.
8. Nếu churn cao, tối ưu allocation hot paths.
9. Thay đổi collector/worker/heap chỉ sau khi có baseline và test.

Nếu GC pause thấp nhưng CPU cao, collector có thể không phải nguyên nhân chính. Nếu GC time cao nhưng heap sau GC ổn định, allocation churn có thể là yếu tố cần xử lý.

## 35. Chẩn đoán I/O chậm: quy trình

1. Phân rã request thành pool wait, connect, TLS, server wait, transfer và processing.
2. Xem thread dump/JFR để xác định stack đang chờ.
3. Nếu chờ connection pool, xem pending/active/acquisition time.
4. Nếu disk, xem `iostat`, `pidstat`, page faults và I/O pressure.
5. Nếu network, xem RTT, retransmit, socket queues và connect timing.
6. Nếu remote service/database, xem latency/error/quota ở dependency.
7. Kiểm tra event loop hoặc executor có bị block không.
8. Giới hạn concurrency, queue và deadline.
9. Đo lại từng phase sau khi thay đổi.

Không tăng thread pool trước khi biết resource nào đang được chờ. Nhiều thread hơn có thể chỉ tạo nhiều waiter hơn.

## 36. Decision tree tổng quát

~~~text
Request latency tăng?
       |
       v
CPU process/container có tăng?
       |
   +---+---+
   |       |
  Yes      No
   |       |
   v       v
Top thread?  Thread/trace đang chờ ở đâu?
   |                 |
   v                 +-- Pool/queue -> acquisition/queue metrics
GC/JIT/app?           +-- Disk -> iostat/page faults/PSI
   |                  +-- Network -> RTT/retransmit/dependency timing
   +-- GC -> GC log/JFR/allocation/heap
   +-- App -> CPU profile/hot methods
   +-- JIT/runtime -> compiler/runtime events
~~~

Nếu CPU tăng và I/O wait tăng cùng lúc, service có thể đang chịu nhiều bottleneck đồng thời. Tiếp tục tách theo request class hoặc dependency.

## 37. Đọc CPU và I/O trong container

Trong container, cần kiểm tra:

- CPU quota/period và cpu.stat.
- nr_throttled/throttled time theo delta.
- CPU pressure nếu có.
- Cgroup memory pressure và OOM events.
- Cgroup I/O stats/limits nếu runtime expose.
- Namespace PID và mount.

CPU usage thấp trong container có thể do thread chờ I/O hoặc do quota accounting/measurement window. CPU cao trên host không nhất thiết là CPU của container.

Khi container bị throttled, wall-clock latency tăng dù thread cần ít CPU time. Đối chiếu cgroup metrics với thread CPU và request latency.

## 38. I/O pressure và cgroup v2

Linux PSI có thể cung cấp /proc/pressure/io hoặc io.pressure trong cgroup v2 nếu kernel/configuration expose.

PSI phản ánh thời gian task bị stall do thiếu I/O resource theo semantics kernel. Nó bổ sung device-level metrics nhưng không xác định endpoint hoặc code path gây wait.

Đọc cùng:

- io.stat theo device.
- iostat -xz.
- Application file/database/network latency.
- Queue depth và worker wait.

Không suy ra network wait từ I/O PSI; network socket wait thường cần telemetry ở network/client layer.

## 39. Một ví dụ: CPU cao do allocation churn

Triệu chứng:

- CPU process 90%.
- Request p99 tăng.
- Young GC count tăng mạnh.
- Heap sau GC vẫn thấp.
- JFR cho thấy nhiều allocation ở serializer.

Diễn giải:

Live set chưa tăng đáng kể, nhưng application tạo object nhanh và collector phải thu hồi liên tục. GC tiêu thụ một phần CPU, còn serializer tiêu thụ phần còn lại.

Hướng xử lý:

- Giảm buffer/object copy.
- Reuse object chỉ khi ownership/lifecycle an toàn.
- Stream payload thay vì materialize nhiều bản sao.
- Giảm allocation trong hot path.
- So sánh allocation rate, GC CPU và p99 sau tối ưu.

## 40. Một ví dụ: GC pause cao do live set tăng

Triệu chứng:

- Heap occupancy sau GC tăng qua nhiều giờ.
- Old-generation collection mất lâu hơn.
- Cache weight và retained object graph tăng.
- CPU GC tăng khi heap gần ngưỡng.

Diễn giải:

Live set tăng khiến collector phải scan/retain nhiều object hơn. Nếu cache không bounded hoặc object bị giữ ngoài dự kiến, GC không thể thu hồi.

Hướng xử lý:

- Xác định dominator và GC root.
- Kiểm tra cache weight/eviction.
- Kiểm tra queue và in-flight ownership.
- Giảm retained data hoặc sửa lifecycle.
- Không chỉ tăng heap nếu container memory budget không đủ.

## 41. Một ví dụ: I/O chậm do connection pool exhaustion

Triệu chứng:

- CPU 25%.
- Request p99 1,5 giây.
- JDBC pool active đạt maximum.
- Pending borrowers tăng.
- Query execution time ở database vẫn khoảng 30 ms.

Diễn giải:

Request chờ connection trước khi query. Bottleneck có thể là connection usage duration dài, transaction giữ connection quá lâu, pool cap thấp hoặc burst concurrency.

Hướng xử lý:

- Đo acquisition wait và connection hold duration.
- Kiểm tra connection leak và transaction scope.
- Giảm concurrency hoặc tối ưu thời gian giữ connection.
- Kiểm tra database global connection budget.
- Chỉ tăng pool size khi database còn headroom.

## 42. Một ví dụ: network/downstream chậm

Triệu chứng:

- CPU JVM thấp.
- Nhiều thread trong socket read hoặc async completion chờ lâu.
- HTTP client pending/in-flight tăng.
- TTFB của dependency tăng.
- Local disk và GC bình thường.

Diễn giải:

Ứng dụng chờ remote dependency. Thêm worker không làm dependency phản hồi nhanh hơn và có thể làm in-flight request tăng.

Hướng xử lý:

- Phân tách DNS/connect/TLS/TTFB/body time.
- Kiểm tra RTT, retransmit và proxy.
- Kiểm tra downstream saturation/quota.
- Giới hạn in-flight calls bằng bulkhead.
- Dùng deadline, retry budget và circuit breaker.

## 43. Correlation không chứng minh causation

CPU và GC có thể cùng tăng vì traffic tăng. GC pause và latency có thể cùng tăng vì memory pressure. Disk I/O và CPU có thể cùng tăng do serialization/compression trước hoặc sau I/O.

Để kiểm tra nhân quả:

- Đồng bộ clock và timeline giữa telemetry.
- Tách theo Pod, endpoint, workload class.
- So sánh baseline và incident window.
- Thay đổi một biến trong canary/load test.
- Kiểm tra liệu tín hiệu dự đoán có xuất hiện trước triệu chứng không.

Không kết luận "GC gây latency" chỉ vì hai biểu đồ cùng tăng trong một phút.

## 44. Sampling window và metric aggregation

Metric CPU 1 phút có thể che spike 100 ms. GC pause histogram có thể cho thấy tail mà average che mất. Network latency average có thể che một số request timeout.

Chọn:

- Counter delta cho CPU time, GC count, I/O bytes.
- Rate theo cửa sổ đủ ngắn để thấy sự cố nhưng không quá nhiễu.
- Histogram cho latency/pause/acquisition time.
- Gauge cho active, queue, heap và connection state.
- Event trace/sample để gắn metric với call path.

Giữ đơn vị nhất quán: bytes, milliseconds/seconds, CPU cores hoặc ratio. Tránh so sánh counter tích lũy với gauge instantaneous.

## 45. Công cụ và bằng chứng theo giả thuyết

| Giả thuyết | Công cụ/bằng chứng |
| --- | --- |
| CPU hot path | top -H, pidstat -t, JFR CPU, async-profiler, perf |
| GC CPU/pause | GC log, JFR GC events, heap occupancy, allocation profile |
| Lock contention | Thread dump, JFR monitor/park events |
| Disk I/O | iostat, pidstat -d, /proc/<pid>/io, page faults |
| Network | Client phase timing, ss -ti, RTT/retransmit, downstream metrics |
| Pool exhaustion | Pool active/idle/pending/acquisition histogram |
| CPU throttling | cgroup cpu.stat, CPU pressure, container metrics |
| Memory pressure | Heap/direct/native, RSS, cgroup memory events/PSI |

Chọn công cụ ít xâm lấn trước. Heap dump, tracing toàn bộ, strace hoặc profiler nặng có thể gây overhead và cần đánh giá trên production.

## 46. Những lệnh chẩn đoán mẫu

~~~bash
# Process CPU and memory
ps -eo pid,comm,%cpu,%mem,etime,args --sort=-%cpu | head

# Per-thread CPU
top -H -p <pid>
pidstat -t -p <pid> 1

# Disk and process I/O
iostat -xz 1
pidstat -d -p <pid> 1
cat /proc/<pid>/io

# Socket state and TCP details
ss -s
ss -tan
ss -ti

# JVM thread dump and command-line flags
jcmd <pid> Thread.print
jcmd <pid> VM.flags

# JFR recording (check syntax for the installed JDK)
jcmd <pid> JFR.start name=incident settings=profile duration=120s filename=/tmp/incident.jfr
~~~

Các lệnh chỉ là điểm bắt đầu. Cần PID đúng namespace, quyền attach, công cụ đã cài và quyền truy cập kernel. Không chạy nhiều profiler nặng cùng lúc trong sự cố.

## 47. Tránh làm sự cố nặng hơn khi điều tra

- Không tạo heap dump lớn trên filesystem gần đầy.
- Không bật verbose logging không giới hạn.
- Không restart liên tục trước khi thu thập baseline và evidence.
- Không tăng thread pool khi chưa biết bottleneck.
- Không tăng connection pool vượt database budget.
- Không force full GC như một cách chữa mặc định.
- Không retry đồng loạt sau timeout.
- Không chạy strace/perf với cấu hình nặng mà không đánh giá overhead.
- Bảo vệ JFR, heap dump và thread dump vì có thể chứa dữ liệu nhạy cảm.

Ưu tiên thu thập snapshot nhẹ, ghi timestamp, rồi thực hiện một thay đổi có kiểm soát.

## 48. Runbook tổng quát khi request chậm

1. Ghi lại thời điểm, endpoint, Pod và latency percentile.
2. So sánh throughput, error, timeout và retry.
3. Xem CPU process/container và cgroup throttling.
4. Xem top thread và thread dump.
5. Đối chiếu GC pause, GC CPU, allocation và heap after GC.
6. Phân rã I/O: pool wait, disk, network, downstream.
7. Kiểm tra queue, lock và in-flight concurrency.
8. Xác định giả thuyết có bằng chứng mạnh nhất.
9. Áp dụng mitigation nhỏ nhất có thể rollback.
10. Đo lại các metric và xác nhận triệu chứng phục hồi.
11. Ghi lại nguyên nhân gốc và guardrail cần bổ sung.

## 49. Checklist phân biệt CPU cao, GC cao và I/O chậm

- [ ] Đã ghi rõ triệu chứng và incident time window.
- [ ] Phân biệt wall-clock latency với CPU time.
- [ ] Xác định CPU scope: host, cgroup, process hay thread.
- [ ] Kiểm tra CPU quota/throttling khi chạy container.
- [ ] Lấy nhiều sample thread CPU trong incident window.
- [ ] Ghép native TID với Java thread khi cần.
- [ ] Dùng JFR/flame graph để phân loại hot stack.
- [ ] Đo GC count, total duration, pause percentiles và concurrent cycle.
- [ ] Đọc GC/safepoint logs cùng timeline request.
- [ ] Đo allocation rate và heap occupancy sau GC.
- [ ] Phân biệt GC CPU với application/JIT/runtime CPU.
- [ ] Tách connection-pool wait khỏi query/network time.
- [ ] Kiểm tra disk bằng device metrics và process I/O.
- [ ] Kiểm tra network bằng connect/TTFB/RTT/retransmission.
- [ ] Đọc thread dump nhiều lần và không diễn giải state đơn lẻ.
- [ ] Kiểm tra lock contention và event-loop blocking.
- [ ] Theo dõi queue depth/age và in-flight concurrency.
- [ ] Dùng nhiều nguồn bằng chứng, không kết luận từ một chart.
- [ ] Đánh giá overhead và bảo vệ file diagnostic.
- [ ] Xác nhận mitigation bằng cùng metric và workload window.

Phân biệt CPU cao, GC cao và I/O chậm bằng cách tách wall-clock latency thành thời gian CPU, thời gian chờ và các phase runtime. CPU profile cho biết code path tiêu thụ CPU; GC log/JFR cho biết collector đang dùng bao nhiêu thời gian và heap có chịu allocation pressure hay không; thread dump cùng pool, disk, network và downstream metrics cho biết request đang chờ ở đâu. Luôn đối chiếu các nguồn trên cùng timeline, tính đến cgroup throttling và tránh đếm mọi thread RUNNABLE là CPU-bound hoặc mọi pause là GC. Chọn mitigation theo bottleneck đã xác minh, rồi đo lại latency, throughput, CPU, GC và wait time để chứng minh hệ thống đã phục hồi.
