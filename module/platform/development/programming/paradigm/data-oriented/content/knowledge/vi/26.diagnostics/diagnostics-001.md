# Xác định thời gian CPU, thời gian chờ và thời gian thu gom rác

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thời gian thực trôi qua (*wall-clock/elapsed time*)**, **thời gian CPU**, **thời gian không được CPU thực thi (*off-CPU*)**, **thời gian chờ I/O/lock/queue** và **thời gian thu gom rác (GC)**.
2. Hiểu vì sao một request 300 ms không nhất thiết dùng 300 ms CPU; đồng thời tổng CPU của nhiều thread có thể lớn hơn elapsed time.
3. Lập timeline của một request hoặc batch job, xác định **critical path**, tránh cộng trùng thời gian giữa các giai đoạn chạy song song.
4. Dùng `System.nanoTime()`, `ThreadMXBean` và `GarbageCollectorMXBean` của Java 17 để quan sát những chỉ số cơ bản, đồng thời nhận ra **những gì các API đó không đo được**.
5. Phân biệt **GC pause** ảnh hưởng độ trễ với **GC work** có thể diễn ra đồng thời, allocation rate, heap occupancy và các loại safepoint khác.
6. Biết khi nào nên dùng **Java Flight Recorder (JFR)**, GC logging, Java Mission Control (JMC), thread dumps, CPU/off-CPU profiler và các số liệu hệ điều hành.
7. Nhận diện CPU-bound, I/O-bound, lock contention, queueing, CPU throttling và GC pressure bằng **nhiều nguồn bằng chứng nhất quán**, thay vì kết luận từ một metric đơn lẻ.
8. Đo hiệu năng một cách tái hiện được: xác định workload, warm-up, cùng input, cùng correctness, p50/p95/p99, concurrency và môi trường JVM.
9. Giải thích chẩn đoán theo tư duy Data-Oriented Programming (DOP) và Data-Oriented Design (DOD): giảm object allocations, cải thiện locality, batch/SoA/SIMD **khi chúng thực sự tác động nút thắt đã đo**.
10. Thiết kế kế hoạch điều tra và kiểm chứng cải thiện, có ngưỡng chấp nhận, rollback và báo cáo dữ liệu đủ để người khác tái hiện.

---

## 1. Vấn đề đầu tiên: “chậm” có nhiều nguyên nhân khác nhau

Một service nhận 1.000 request/s. Dashboard cho thấy:

- Độ trễ p95: **420 ms**, vượt mục tiêu 200 ms.
- CPU process trung bình: **35%** theo thước đo vận hành hiện có.
- Bộ nhớ heap lúc cao lúc thấp.
- GC có chạy, database cũng có query chậm.

Nên chuyển từ object graph sang `double[]`? Tăng thread pool? Tăng heap? Tối ưu SQL? Bật SIMD?

**Chưa thể chọn**. Những quan sát trên chưa chỉ ra request mất thời gian ở đâu. Nếu 300 ms nằm ở chờ database, một vòng cộng SIMD nhanh hơn 10 lần có thể chỉ làm response cải thiện vài millisecond. Ngược lại, nếu phần lớn CPU bị dùng để cấp phát/giải mã hàng triệu object và GC thường xuyên, thay representation hoặc batch processing có thể đáng thử.

Bài **“Xác định thời gian CPU, thời gian chờ và thời gian thu gom rác”** thuộc chương **Chẩn đoán** của module **DATA_ORIENTED_PROGRAMMING**. Trong DOP, chúng ta ưu tiên dữ liệu có hợp đồng rõ, tách xử lý khỏi cấu trúc lưu trữ và quản lý trạng thái tường minh; DOD giúp cân nhắc bố cục bộ nhớ, locality, ECS, batch và SIMD. Nhưng mọi tối ưu hiệu năng cần bắt đầu bằng **đo lường và phân loại thời gian đúng**.

### 1.1. Ví dụ hai request có cùng elapsed time

| Request | Elapsed | CPU trong xử lý | Chờ |
|---|---:|---:|---:|
| A — Tính số liệu lớn | 200 ms | ~185 ms | ~15 ms |
| B — Gọi dịch vụ ngoài | 200 ms | ~12 ms | ~188 ms |

Hai request có **cùng độ trễ** nhưng giải pháp khác hẳn:

- Với A, hãy kiểm tra CPU hot path, allocation, cache miss, vectorization hoặc thuật toán.
- Với B, hãy điều tra network, dependency, timeout/retry, connection pool, queueing và khả năng chờ lock.

Con số chỉ là ví dụ minh họa; CPU time không luôn bằng elapsed trừ wait vì có scheduling, preemption, async và CPU của các thread khác.

### 1.2. Giả thuyết phải có phép đo bác bỏ được

Thay vì:

> “Hệ thống chậm vì GC.”

Viết:

> “Trong khoảng 15 phút p99 tăng, các lần dừng GC có tương quan thời gian với những request trễ; allocation rate tăng gấp đôi và JFR ghi nhận những điểm cấp phát lớn tại đường biến đổi DTO. Chúng tôi dự định giảm allocation và so sánh pause, CPU, p99 ở cùng workload.”

Bất kỳ kết luận nào cũng cần phân biệt:

- **Sự kiện quan sát**: chỉ số, log, trace, profile.
- **Suy luận nhân quả**: tại sao thời gian tăng.
- **Thay đổi dự kiến**: tối ưu gì.
- **Kiểm chứng**: điều gì phải giảm mà không phá hợp đồng tính đúng.

## 2. Bộ từ vựng thời gian cần phân biệt

### 2.1. Wall-clock / elapsed time

*Elapsed time* là khoảng thời gian trôi qua từ lúc bắt đầu đến lúc kết thúc một thao tác, đo bằng đồng hồ **đơn điệu (*monotonic*)** phù hợp.

Ví dụ Java:

```java
long start = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - start;
double elapsedMillis = elapsedNanos / 1_000_000.0;
```

`System.nanoTime()` hữu ích để tính **chênh lệch**, không phải timestamp tuyệt đối hoặc thời gian theo múi giờ. Không gán giá trị trả về vào log như một UNIX timestamp. `System.currentTimeMillis()` có thể dùng ghi thời điểm lịch, nhưng đồng hồ hệ thống có thể bị điều chỉnh nên không phải lựa chọn mặc định để đo duration chính xác.

### 2.2. CPU time

*CPU time* là thời gian bộ xử lý **thực sự thực thi** công việc trên một thread hoặc process theo định nghĩa của nguồn metric.

Một thread Java:

- Có thể mất 100 ms elapsed.
- Trong đó được CPU thực thi khoảng 20 ms.
- Phần còn lại chờ sleep, I/O, lock, scheduling hoặc điều kiện khác.

Trên JVM, `ThreadMXBean.getCurrentThreadCpuTime()` có thể cung cấp CPU time cho **thread hiện tại** nếu JVM hỗ trợ và đã bật đo. Đây là metric khác với elapsed time của thao tác.

### 2.3. On-CPU, off-CPU và wall time

```text
Timeline một thread (minh họa):

0 ms       20        70       90         150
|==========|.........|========|..........|
    CPU       WAIT      CPU      WAIT

Wall elapsed: 150 ms
On-CPU:        40 ms
Off-CPU:      110 ms
```

Các đoạn dấu `=` là thread đang chạy trên CPU; dấu `.` là thread không được CPU thực thi. Nhưng **off-CPU không đồng nghĩa hoàn toàn với chờ database**. Nó có thể gồm:

- Ngủ có chủ đích.
- Chờ I/O hoặc network.
- Chờ monitor/lock hoặc condition.
- Chờ một future, latch, queue.
- Runnable nhưng chưa được scheduler cấp CPU.
- Bị giới hạn quota CPU của container, tùy cơ chế đo.

**Không gọi `elapsed - threadCpu` là “thời gian I/O”** nếu chưa có bằng chứng bổ sung.

### 2.4. User CPU, system CPU

Trên hệ điều hành và công cụ phù hợp, CPU time có thể được chia thành:

- **User CPU**: thời gian chạy code ở user mode.
- **System/kernel CPU**: thời gian CPU làm việc trong kernel thay cho process/thread, ví dụ system calls.

Metric CPU ở mỗi công cụ có thể tính kernel, GC threads hoặc các thành phần khác theo các cách khác nhau. Luôn ghi rõ **đơn vị, phạm vi và định nghĩa** của source.

### 2.5. GC time

“Thời gian GC” có nhiều nghĩa:

1. **GC pause elapsed time**: khoảng dừng/safepoint ảnh hưởng application threads, có thể tác động trực tiếp tail latency.
2. **CPU time của GC threads**: CPU thực sự dùng cho thu gom rác, gồm một số pha chạy đồng thời tùy collector.
3. **Collection time của GC MXBeans**: chỉ số tích lũy theo MBean/collector với ngữ nghĩa do JVM/collector báo cáo; **không mặc định là tổng STW pause của request**.
4. **GC wall-clock interval**: thời gian từ đầu đến cuối một GC cycle, có thể chứa cả hoạt động concurrent.

Một cycle concurrent chạy 500 ms **không đồng nghĩa** ứng dụng bị dừng 500 ms. Ngược lại, một khoảng pause 30 ms có thể làm p99 tăng đáng kể nếu trùng critical path của request.

### 2.6. Thời gian chờ queue khác chờ I/O

Một request có thể đợi:

- **Queue trước worker thread**: đã đến service nhưng chưa được xử lý.
- **Connection pool**: chờ mượn kết nối, chưa chạy SQL.
- **Database query execution**: query thực thi trên DB, ứng dụng có thể không dùng CPU.
- **Network transfer**: chờ truyền bytes hoặc phản hồi.
- **Lock**: chờ owner thả monitor/mutex.
- **Scheduler**: runnable nhưng chưa được CPU cấp thời gian.

Nếu chỉ đo một span tên `dbCall` từ lúc mượn connection đến lúc trả result, span đó có thể gồm **pool wait + network + DB + decode**, không phải toàn bộ là “DB CPU”.

## 3. Phân loại metric theo phạm vi: thread, process, host, request

Một lỗi đo lường phổ biến là ghép các số thuộc **những phạm vi khác nhau** rồi cộng trực tiếp.

| Metric | Phạm vi thường gặp | Giá trị cho điều tra |
|---|---|---|
| `System.nanoTime` diff | Đoạn code đang bao | Elapsed của đoạn cụ thể |
| `ThreadMXBean` CPU | Một platform thread | CPU được thread tiêu thụ |
| `OperatingSystemMXBean` / OS process CPU | Process Java | Tổng CPU của nhiều thread, tùy API |
| `top/ps` CPU% | Process/host | CPU capacity đang dùng |
| cgroup/container CPU usage | Container | CPU tiêu thụ trong quota |
| CPU throttling | Container/scheduler | Bị giới hạn CPU |
| GC pauses | JVM, các application threads liên quan | Các khoảng dừng gây latency |
| JFR allocation samples | JVM/thread allocation sites | Tìm nơi tạo object |
| Trace span latency | Request/operation | Critical path ở mức nghiệp vụ |
| DB server CPU | Database process/host | Nút thắt phía DB |
| DB pool waiting | Pool trong ứng dụng | Chờ tài nguyên connection |
| Queue depth/age | Một stage pipeline | Backpressure và backlog |

**Câu hỏi trước khi đối chiếu hai con số:**

1. Cùng khoảng thời gian đo không?
2. Cùng process, container, host hay request không?
3. Cùng đơn vị ms, ns, CPU-seconds, percent hoặc bytes/s không?
4. Là tổng (*counter*) hay giá trị hiện tại (*gauge*)?
5. Là cumulative time hay duration của một event?
6. Có bị lấy mẫu hoặc trễ khi xuất metric không?
7. Có chồng lấn do concurrency không?

## 4. Cộng thời gian đúng: critical path quan trọng hơn tổng thời gian các thread

### 4.1. Một request tuần tự

Ví dụ:

```text
[HTTP decode 8 ms] -> [CPU calculate 40 ms]
                    -> [DB wait 100 ms]
                    -> [serialize 12 ms]

Elapsed xấp xỉ 160 ms nếu không có overhead khác.
```

Khi các giai đoạn tuần tự và đo bao trọn đúng ranh giới không chồng lấn, elapsed xấp xỉ tổng duration các giai đoạn.

### 4.2. Một request có hai nhánh song song

```text
              +--> Service A: 100 ms --+
Request  ---> |                        +--> merge 10 ms
              +--> Service B: 150 ms --+
```

Elapsed khoảng:

\[
T_{\mathrm{request}}\approx
\max(100,150)+10=160\ \text{ms},
\]

không phải `100+150+10=260 ms`.

Trace spans có thể **lồng nhau hoặc chồng lấn**. Tổng duration mọi span không phải elapsed request.

### 4.3. Tổng CPU nhiều thread có thể lớn hơn wall time

Giả sử bốn worker tính toán trong 100 ms cùng lúc trên bốn core, mỗi worker tiêu thụ khoảng 95 ms CPU:

\[
\sum T_{\mathrm{threadCPU}}
\approx4\times95=380\ \text{ms}.
\]

Elapsed của bước song song có thể khoảng 100 ms. Không có mâu thuẫn: **CPU time cộng qua nhiều core**, wall time là khoảng lịch thực.

### 4.4. GC cũng có thể chồng lấn với chờ

Một request đang chờ network 120 ms trong lúc JVM có một GC pause 20 ms. Không thể cộng ngay `120+20` rồi tuyên bố request chậm 140 ms; nếu request chưa có tác vụ Java sẵn sàng chạy trong khoảng pause, tác động trực tiếp có thể nhỏ.

Ngược lại, GC pause trùng lúc request sắp ghi response có thể kéo dài critical path. Cần **căn timestamp theo cùng timebase** hoặc dựa vào trace/JFR để kiểm tra tương quan.

### 4.5. Nguyên tắc decomposition

Với một thread trong khoảng đo:

\[
T_\mathrm{elapsed}
\approx T_\mathrm{onCPU}+T_\mathrm{offCPU}.
\]

Đây là cách phân chia trạng thái thread về mặt khái niệm, nhưng phép tính bằng các API khác nhau có overhead, độ hạt, điều kiện support và timestamp khác nhau. Không suy ra từ đó:

\[
T_\mathrm{elapsed}
= T_\mathrm{businessCPU}+T_\mathrm{DBwait}
+ T_\mathrm{GCpause}
\]

trong mọi ứng dụng: có concurrency, khác thread, pause chồng lấn và những phần chưa được instrument.

---

## 5. CPU-bound: chậm vì thực thi lệnh

Một đoạn code **CPU-bound** khi thời gian chủ yếu bị giới hạn bởi tốc độ thực thi tính toán/thuật toán, chứ không phải chờ I/O.

Dấu hiệu thường gặp:

- Thread CPU time lớn so với elapsed trong một đoạn tuần tự.
- Process/container CPU usage cao so với CPU capacity được cấp.
- On-CPU profile có stack nóng tập trung vào vòng lặp, parsing, hashing, serialization hoặc object transformation.
- Cải thiện thuật toán/vectorization/locality giúp giảm CPU time/op khi so cùng input.
- Thêm worker sau một mức có thể không giúp vì đã bão hòa core hoặc băng thông bộ nhớ.

### 5.1. CPU usage cao không chỉ có một nguyên nhân

CPU có thể bị tiêu thụ bởi:

- Business loop tính toán.
- JSON parse/serialize.
- Compression/decompression.
- Hashing/group-by/sorting.
- Garbage collector (một phần công việc GC).
- JIT compilation.
- TLS/network processing.
- Kernel/system calls.
- Logging quá nhiều.
- Spin loop/lock contention dạng busy-wait.

**CPU process 100% không có nghĩa business code chạy 100%.** Phải dùng CPU profiling để biết stack/công việc.

### 5.2. Ví dụ DOP/DOD khi CPU thực sự là nút thắt

Một hệ thống xử lý 10 triệu entity:

```java
// AoS / object graph (minh họa):
for (Entity entity : entities) {
    if (entity.enabled()) {
        total += entity.position().x();
    }
}
```

Nếu profile xác nhận dereference, allocation hoặc cache locality là phần nóng, có thể thử:

```java
// SoA primitive arrays (minh họa):
for (int i = 0; i < x.length; i++) {
    if (enabled[i]) {
        total += x[i];
    }
}
```

Nhưng thay layout phải giữ:

- Cùng entity và trạng thái enabled.
- Cùng semantics sum, overflow, null/absent.
- Cùng snapshot/ownership khi có writer.
- Cùng kết quả chuẩn từ reference tests.
- Cùng workload trong benchmark.

Không kết luận SoA nhanh hơn chỉ vì cú pháp vòng lặp trông ngắn hơn.

## 6. Wait-bound: chậm vì chờ một điều kiện hoặc tài nguyên

Một request có elapsed lớn nhưng CPU thread thấp **có thể** đang chờ. Các loại chờ có cách xử lý khác nhau.

### 6.1. I/O wait

Ví dụ:

- Đọc file qua network storage.
- SQL query qua JDBC.
- HTTP request tới dịch vụ khác.
- Ghi log đồng bộ xuống disk.
- Chờ response message queue.

Cần đo **duration tại boundary**, không chỉ CPU time. Một lệnh `socket.read` có thể tiêu tốn rất ít CPU nhưng lâu vì network/peer.

### 6.2. Lock contention

Nếu nhiều thread tranh cùng monitor để thay đổi một shared `Map`:

```java
synchronized (sharedState) {
    updateManyFields();
}
```

Request có thể chờ lâu trước khi vào critical section. JFR có thể ghi nhận monitor-enter contention tùy cấu hình sự kiện; thread dumps có thể gợi ý nơi `BLOCKED`. Nhưng một stack snapshot đơn lẻ không nói chắc tổng thời gian lock wait.

Kỹ thuật cân nhắc nếu profile cho thấy lock là nút thắt:

- Thu hẹp critical section **sau khi bảo vệ bất biến**.
- Giảm state dùng chung bằng owner/chunk partition.
- Batch writes để giảm tần suất lấy lock.
- Dùng immutable snapshot cho readers.
- Hạn chế gọi I/O chậm trong vùng giữ lock.
- Xét lock-free/atomics khi có bằng chứng và kiểm thử concurrency nghiêm ngặt.

**Không bỏ lock chỉ vì elapsed cao**: có thể phá all-or-nothing, visibility và ownership.

### 6.3. Queueing

Khi tốc độ đến gần hoặc vượt năng lực xử lý, thời gian chờ queue có thể tăng mạnh dù mỗi request xử lý không chậm hơn.

Ví dụ:

```text
Arrival: 1000 requests/s
Service capacity: 900 requests/s
Backlog: +100 requests/s khi duy trì mức tải.

Nếu không backpressure/limit:
  queue age và memory tiếp tục tăng.
```

Tăng số worker có ích nếu còn tài nguyên; nhưng nếu server CPU đã bão hòa hoặc DB pool có số connection cố định, thêm worker có thể chỉ làm contention và queue lớn hơn.

### 6.4. CPU starvation và throttling

Thread có thể ở trạng thái **RUNNABLE** của Java nhưng không được OS thực thi ngay vì:

- Quá nhiều runnable threads so với cores.
- CPU quota cgroup bị giới hạn.
- Host bị tranh chấp với workloads khác.
- CPU affinity hoặc scheduling priority.

Khi đó thread CPU time thấp hơn elapsed, nhưng nguyên nhân không phải network/I/O. Cần xem **run queue, CPU pressure, cgroup throttling**, và thông tin scheduler nếu môi trường có hỗ trợ.

### 6.5. Không gọi mọi chờ là “blocked”

Trên Java, `Thread.State.BLOCKED` có nghĩa rất cụ thể: thread chờ vào một monitor lock. Chờ I/O hoặc `LockSupport.park` thường hiện ở những trạng thái khác, và RUNNABLE cũng không khẳng định đang chạy CPU tại thời điểm lấy mẫu. Cần xem phần trạng thái thread ở mục sau.

## 7. GC: công việc thu gom rác và khoảng dừng ứng dụng là hai câu hỏi khác nhau

Java quản lý bộ nhớ heap qua garbage collector, nhưng các collector có chiến lược khác nhau. Không thể chỉ nhìn một con số “GC time” rồi tuyên bố đó là nguyên nhân của mọi request chậm.

### 7.1. Ba câu hỏi cần tách

1. **GC có đang tiêu tốn nhiều CPU không?** Có thể làm giảm CPU dành cho business threads.
2. **GC có dừng application threads lâu không?** Có thể góp vào p95/p99 latency.
3. **Vì sao GC phải hoạt động nhiều?** Có thể do allocation rate cao, heap/live set lớn, promotion, churn, reference processing hoặc áp lực môi trường.

Một collector concurrent có thể dành CPU để thu gom khi ứng dụng vẫn chạy. Một collector stop-the-world có thể dừng application threads trong khoảng thời gian nhất định. Nhiều collector có pha hỗn hợp; chi tiết tùy JDK, GC implementation và cấu hình.

### 7.2. Hình dung một GC cycle

```text
Application threads:  [run][pause][run.............][pause][run]
GC threads:                |    concurrent work   |
                             GC cycle elapsed
```

Không suy rằng `GC cycle elapsed` là `stop-the-world pause`. Để biết pause, cần xem event/log thống kê **pha dừng** phù hợp.

### 7.3. Allocation rate và live set

- **Allocation rate (B/s):** số bytes ứng dụng tạo ra theo thời gian, tùy cách metric/profiler đếm.
- **Live set:** các object còn được tham chiếu/giữ sống sau GC.
- **Heap occupancy:** bộ nhớ heap đang sử dụng, không phải nhất thiết toàn bộ object vừa được tạo.
- **GC frequency:** số lần hoặc chu kỳ collection trên khoảng thời gian.
- **GC pause distribution:** median, p95, p99, max của những pause quan sát được.

Một hệ thống có allocation rate cao nhưng các object rất ngắn hạn và heap phù hợp có thể vẫn đạt SLA. Một hệ thống khác allocation thấp nhưng live set lớn và collector/cấu hình không hợp lý vẫn có pause đáng kể.

### 7.4. GC frequency tăng không tự chứng minh leak

Nếu số request/s tăng gấp đôi, allocation/s cũng có thể tăng và GC chạy thường xuyên hơn **dù không có leak**. Leak cần bằng chứng về **đối tượng được giữ lại không mong muốn**, chẳng hạn old/live heap tăng liên tục qua các giai đoạn đủ tương đương khi đã xét cache warm-up, tải và GC cycle.

Ngược lại, một cache cố ý tăng trong giai đoạn warm-up cũng không tự là leak.

### 7.5. GC pause và tail latency

Một số request có thể không trùng pause, số khác trùng. Nếu pause xảy ra giữa quá trình response, nó có thể tạo đuôi phân phối độ trễ.

Ví dụ minh họa:

```text
Request A: start ---- CPU 10ms ---- GC pause 40ms ---- CPU 10ms -> end
Request B: start ---- HTTP remote wait 200ms -------------- -> end
```

Không được nói “mỗi request tăng 40 ms” chỉ vì JVM có GC pause 40 ms. Phải xem **sự trùng lặp trong timeline** và request critical path.

### 7.6. Young GC, old GC, mixed GC, concurrent phases

Các tên như young/old/mixed, concurrent mark, remark và evacuation có nghĩa theo từng collector. Số lần “young collections” không tương đương số lần full heap bị dừng.

Khi diễn giải GC log/JFR, ghi rõ:

- JDK và bản cập nhật.
- Collector đang sử dụng.
- Heap size/configuration.
- Container memory/CPU limits.
- Nhãn loại event/phase.
- Phạm vi đo và thời điểm ứng dụng đang có tải.

Không áp một ngưỡng “GC phải dưới X%” cho mọi JVM/workload mà không biết SLA và collector.

## 8. Các số đo JVM có sẵn: dùng đúng khả năng và giới hạn

### 8.1. Java timing APIs

| API | Thước đo | Điều cần lưu ý |
|---|---|---|
| `System.nanoTime()` | Elapsed theo đồng hồ đơn điệu | Dùng hiệu số; không phải epoch timestamp |
| `System.currentTimeMillis()` | Thời điểm lịch | Không dùng làm timing mặc định khi hệ thống chỉnh đồng hồ |
| `ThreadMXBean.getCurrentThreadCpuTime()` | CPU time của thread hiện tại | Chỉ khi JVM hỗ trợ/bật; có thể trả −1 |
| `ThreadMXBean.getThreadCpuTime(id)` | CPU time thread theo ID | Hỗ trợ/bật và trạng thái thread ảnh hưởng kết quả |
| `ThreadMXBean.getThreadUserTime(id)` | User-mode CPU time thread | Không bao gồm mọi định nghĩa system CPU |
| `ThreadMXBean.getThreadInfo(...)` | Thread state, một số wait/block stats | Snapshot, không tự là profiler liên tục |
| `GarbageCollectorMXBean` | Count/time do collector báo cáo | Cumulative, có thể −1, không phải request GC pause |
| `MemoryMXBean` | Heap/non-heap memory usage | Heap used không phải toàn bộ RSS |
| `OperatingSystemMXBean` | OS-level stats theo implementation | Platform/VM-specific fields và đơn vị |

Đặc biệt, `ThreadMXBean` của Java Management API đo **CPU của thread**, không tự đo duration của “SQL query” nếu SQL chạy ở process khác.

### 8.2. Đơn vị

- `System.nanoTime()` trả số `long` theo **nanosecond unit** để so chênh lệch.
- `ThreadMXBean` CPU time trả **nanoseconds** theo tài liệu API hoặc −1 nếu không thể lấy.
- `GarbageCollectorMXBean.getCollectionTime()` trả giá trị thường quy đổi theo **milliseconds** do MXBean báo cáo hoặc −1 nếu không xác định.
- `getCollectionCount()` trả **số lần** hoặc −1.
- CPU utilization thường là **tỷ lệ**, không phải milliseconds.

Đổi từ ns sang ms bằng `/1_000_000.0`. Tránh nhầm `/1000` rồi viết nhãn “ms”, và không cộng `cpu_ns` trực tiếp với `gc_ms`.

### 8.3. Cumulative counters phải dùng delta

Nếu GC MXBean báo count=500 ở trước và count=507 sau:

\[
\Delta count = 507-500 = 7.
\]

Không diễn giải “507 lần GC đã xảy ra trong request”. Số 507 là tổng kể từ điểm khởi tạo liên quan đến metric.

Tương tự, nếu process CPU counter là 10.000 CPU-seconds ở đầu và 10.025 CPU-seconds ở cuối 10 giây wall time, mức CPU trung bình khoảng **2,5 CPU cores** trong khoảng đó. Cách quy đổi sang phần trăm phải ghi rõ mẫu số CPU capacity/quota đang dùng.

### 8.4. GC MXBean không tự chỉ ra GC gây trễ request

`getCollectionTime()` là một thông tin JVM-level, có thể:

- Bao gồm công việc GC không do request hiện tại gây ra.
- Chồng lấn với các thread khác.
- Có cách đếm khác giữa collector/bean.
- Không phản ánh đầy đủ các pause hoặc concurrent phases theo đúng cách bạn mong muốn.

Do đó `GC_collection_ms_delta` lấy quanh một request là **tín hiệu JVM tổng thể trong khoảng đo**, không phải “GC millis riêng của request”.

### 8.5. Sampling có overhead và hiệu ứng quan sát

Lấy thread CPU time hoặc query MXBeans một lần mỗi record trong vòng nóng có thể tự làm chậm hot path. Nên:

- Instrument ở ranh giới có ý nghĩa: request, batch, stage.
- Lấy mẫu/thực hiện profiling có kiểm soát.
- So baseline trước và sau khi bật instrumentation.
- Không log đồng bộ từng entity trong một scan hàng triệu phần tử.

## 9. Ví dụ Java 17: cùng đo elapsed, thread CPU và GC counters

Ví dụ dưới đây tự chứa trong **một file `RuntimeTimeDemo.java`**, không cần thư viện ngoài JDK 17. Nó chạy ba công đoạn minh họa:

1. Tính toán CPU trên một platform thread.
2. Chờ `Thread.sleep` (mô phỏng thời gian chờ, **không phải I/O thật**).
3. Cấp phát một số mảng (minh họa allocation; **không bảo đảm GC sẽ xảy ra**).

Mục tiêu là học cách đọc số đo, **không phải benchmark định lượng CPU/GC của phần cứng**.

### 9.1. Các import và kiểu snapshot

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public final class RuntimeTimeDemo {
    private RuntimeTimeDemo() {}

    // Buộc một kết quả tính được quan sát sau khi thực thi.
    private static volatile long sink;

    private static final ThreadMXBean THREADS =
        ManagementFactory.getThreadMXBean();

    private record GcCounters(
        long collections,
        long collectorTimeMillis,
        boolean available
    ) {}

    @FunctionalInterface
    private interface MeasuredTask {
        void run() throws Exception;
    }

    private static long currentThreadCpuNanos() {
        if (!THREADS.isCurrentThreadCpuTimeSupported()
            || !THREADS.isThreadCpuTimeEnabled()) {
            return -1L;
        }
        return THREADS.getCurrentThreadCpuTime();
    }
```

**Hợp đồng:** nếu CPU time không hỗ trợ hoặc bị tắt, helper trả `-1`, và báo cáo phải ghi **N/A** chứ không biến thành `0 ms`.

### 9.2. Lấy GC counters theo toàn JVM

```java
    private static GcCounters gcCounters() {
        long count = 0L;
        long millis = 0L;
        boolean known = true;

        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long c = gc.getCollectionCount();
            long t = gc.getCollectionTime();

            if (c < 0 || t < 0) {
                known = false;
                continue;
            }

            count = Math.addExact(count, c);
            millis = Math.addExact(millis, t);
        }

        return new GcCounters(count, millis, known);
    }
```

**Cảnh báo quan trọng:** cộng chỉ số từ nhiều GC beans là cách quan sát thô toàn JVM, không nhất thiết có ngữ nghĩa “tổng thời gian STW chính xác” khi pha/collector khác nhau. Một số JVM có thể không hỗ trợ đầy đủ và trả giá trị âm. Không lấy nó làm bằng chứng GC chiếm trực tiếp bao nhiêu milliseconds của một request.

### 9.3. Đo một công đoạn

```java
    private static void measure(
        String label,
        MeasuredTask task
    ) throws Exception {
        long cpuBefore = currentThreadCpuNanos();
        GcCounters gcBefore = gcCounters();
        long startNanos = System.nanoTime();

        try {
            task.run();
        } finally {
            long elapsedNanos =
                System.nanoTime() - startNanos;
            long cpuAfter = currentThreadCpuNanos();
            GcCounters gcAfter = gcCounters();

            String cpuText =
                cpuBefore >= 0 && cpuAfter >= cpuBefore
                    ? String.format(
                        Locale.ROOT,
                        "%.3f ms",
                        (cpuAfter - cpuBefore) / 1_000_000.0
                    )
                    : "N/A";

            String gcCountText =
                gcBefore.available() && gcAfter.available()
                    ? Long.toString(
                        gcAfter.collections()
                        - gcBefore.collections()
                    )
                    : "N/A";

            String gcMillisText =
                gcBefore.available() && gcAfter.available()
                    ? Long.toString(
                        gcAfter.collectorTimeMillis()
                        - gcBefore.collectorTimeMillis()
                    ) + " ms"
                    : "N/A";

            System.out.printf(
                Locale.ROOT,
                "%-12s elapsed=%8.3f ms"
                    + " threadCPU=%s"
                    + " gcCountDelta=%s"
                    + " gcCollectionTimeDelta=%s%n",
                label,
                elapsedNanos / 1_000_000.0,
                cpuText,
                gcCountText,
                gcMillisText
            );
        }
    }
```

Ở đây:

- `elapsed` là wall duration của `task.run()`.
- `threadCPU` là CPU của **thread gọi `measure`**, không tự cộng CPU của các worker mà task tạo thêm.
- Các số GC là **delta toàn JVM** quanh khoảng đo, có thể do hoạt động khác gây ra.
- `finally` giúp in số khi tác vụ ném exception; nhưng nếu có lỗi, con số đo được là **đến thời điểm lỗi**, không phải một operation hoàn tất thành công.
- Việc gọi MXBeans và formatting cũng có overhead; metric ở ranh giới rộng giúp giảm tỷ lệ chi phí đo.

### 9.4. Ba công đoạn và `main`

```java
    private static void cpuWork() {
        long value = 0x1234_5678_9ABCL;

        for (int i = 0; i < 12_000_000; i++) {
            value = Long.rotateLeft(value ^ i, 7)
                * 6_364_136_223_846_793_005L;
        }

        sink = value;
    }

    private static void allocationWork() {
        List<byte[]> retained = new ArrayList<>(512);
        long checksum = 0L;

        for (int i = 0; i < 512; i++) {
            byte[] bytes = new byte[8192];
            bytes[0] = (byte) i;
            retained.add(bytes);
        }

        for (byte[] bytes : retained) {
            checksum += bytes[0] & 0xFF;
        }

        // Sử dụng dữ liệu để tránh ví dụ chỉ cấp phát
        // rồi không hề quan sát kết quả.
        sink = checksum;
    }

    public static void main(String[] args)
        throws Exception {
        System.out.println(
            "CPU supported: "
                + THREADS.isCurrentThreadCpuTimeSupported()
        );
        System.out.println(
            "CPU enabled: "
                + THREADS.isThreadCpuTimeEnabled()
        );

        // Không coi lần đo đầu tiên là benchmark ổn định:
        // JVM/JIT có warm-up và nhiều yếu tố biến thiên.
        measure("cpu", RuntimeTimeDemo::cpuWork);

        measure("sleep", () -> Thread.sleep(100L));

        measure(
            "allocation",
            RuntimeTimeDemo::allocationWork
        );

        System.out.println("sink=" + sink);
    }
}
```

Đặt bốn đoạn `9.1–9.4` theo thứ tự vào file `RuntimeTimeDemo.java` rồi tự thử trên JDK 17+:

```bash
javac --release 17 RuntimeTimeDemo.java
java RuntimeTimeDemo
```

Đây là mã minh họa, **không phải kết quả biên dịch hoặc chạy thực tế được tác giả bài học xác nhận**. Những con số đầu ra phụ thuộc CPU/JVM/OS/heap, JIT warm-up, mức tải hệ thống và GC.

### 9.5. Đọc kết quả thế nào?

Giả sử đầu ra **hoàn toàn giả định**:

```text
cpu          elapsed= 22.0 ms threadCPU= 21.2 ms gcCountDelta=0 ...
sleep        elapsed=102.1 ms threadCPU=  0.2 ms gcCountDelta=0 ...
allocation   elapsed=  6.4 ms threadCPU=  5.7 ms gcCountDelta=0 ...
```

Cách diễn giải:

- `cpu`: on-CPU chiếm phần lớn, phù hợp một CPU-heavy stage.
- `sleep`: elapsed cao nhưng thread CPU thấp; ta **biết trước** mã gọi `Thread.sleep`, nên có thể gọi đó là chờ sleep. Nếu không biết nguyên nhân, chênh lệch này không tự xác định DB/network.
- `allocation`: GC count có thể bằng 0; **không phải bằng chứng allocation không xảy ra**. Công đoạn đã tạo mảng nhưng GC có thể chưa cần chạy.

### 9.6. Cái gì demo không đo?

- CPU của GC threads hoặc các worker khác tách riêng.
- Queue wait của request trước khi method được gọi.
- GC pause gây trễ request theo timeline cụ thể.
- Network latency hay DB execution time.
- Allocation bytes chính xác.
- CPU throttling của container.
- Cache misses/branch misses hoặc vectorization.
- Overhead của framework/HTTP serialization.

Muốn chẩn đoán production phải dùng thêm traces, JFR, GC logs, OS/container metrics và profiling.

### 9.7. Vì sao không dùng `System.gc()` để “bảo đảm GC xuất hiện”?

`System.gc()` là yêu cầu/hint theo môi trường và cấu hình, không phải phép đo allocation rate hoặc cơ chế tạo một GC pause đại diện. Ép GC trong bài thử có thể làm benchmark mất tính thực tế.

Khi muốn đo ảnh hưởng GC, tạo workload đại diện theo lưu lượng, heap size và collector mục tiêu; ghi nhận events/pauses thực thay vì ép một lần GC rồi suy diễn production.

## 10. Khi nhiều thread tham gia, đo CPU phải nói rõ thread nào

Giả sử API nhận request trên thread A, sau đó đưa phần tính toán sang thread pool B và tiếp tục chờ `Future`.

Nếu chỉ đo:

```java
long startCpu = threadMxBean.getCurrentThreadCpuTime();

CompletableFuture<Result> future =
    CompletableFuture.supplyAsync(this::compute, pool);

Result result = future.join();

long threadCpu =
    threadMxBean.getCurrentThreadCpuTime() - startCpu;
```

thì `threadCpu` đo CPU của **thread A**, có thể rất thấp, dù worker B đã tính toán nặng. Vì thế:

- Đo elapsed của request bằng monotonic clock.
- Đo CPU của worker theo đúng thread/task khi cần.
- Dùng profiler process-wide để thấy tất cả worker/GC/JIT.
- Gắn trace context qua async boundaries.
- Không coi “request CPU = CPU của thread khởi tạo request” trong pipeline async.

### 10.1. Thread pools và worker reuse

Một worker thread có thể xử lý nhiều request theo thời gian. CPU counter của nó là tích lũy trong vòng đời thread, **không tự phân chia theo request**. Nếu muốn gán CPU một task, phải đo delta đúng lúc task bắt đầu/kết thúc trên cùng thread và xét các callback/reentrant work; nhiều hệ thống phức tạp cần profiler/sampling hay instrumentation bổ sung.

### 10.2. CPU time không phải chi phí năng lượng

1 CPU-second không có nghĩa tiêu thụ một mức joule cố định: tần số, turbo, core architecture, memory stalls và điện năng còn phụ thuộc phần cứng. Khi tối ưu năng lượng hoặc chi phí cloud, cần đo các chỉ số phù hợp, không chỉ CPU milliseconds.

### 10.3. CPU của các thread GC/JIT

Ở một JVM, ngoài application threads còn có GC worker, JIT/compiler threads và runtime background threads. Process CPU có thể tăng ngay cả khi một request thread đang chờ.

Kết hợp CPU profiler, JFR và GC logs để xác định phần CPU đi vào đâu thay vì áp dụng công thức “process CPU = business CPU”.

## 11. Thread states: nhìn một snapshot chưa phải đo thời gian chờ

Java cung cấp `Thread.State`, nhưng trạng thái chỉ cho biết vị trí của thread tại một thời điểm, không phải tổng duration trong cả request.

### 11.1. Bảng trạng thái Java cơ bản

| `Thread.State` | Ý nghĩa khái quát | Điều không nên suy |
|---|---|---|
| `NEW` | Thread chưa bắt đầu chạy | Không liên quan ngay đến CPU bottleneck |
| `RUNNABLE` | Đủ điều kiện chạy / có thể đang thực thi trên JVM | Không chắc thread đang chiếm CPU ngay lúc lấy mẫu |
| `BLOCKED` | Chờ lấy monitor lock | Không đồng nghĩa mọi dạng I/O wait |
| `WAITING` | Chờ không có timeout cố định trong một API đồng bộ | Không đủ biết đang chờ pool, task hay lock nếu thiếu stack |
| `TIMED_WAITING` | Chờ có timeout như sleep/wait/park | Không chắc thực sự đã chờ tới timeout |
| `TERMINATED` | Thread đã kết thúc | Không cho biết CPU trước đó |

`RUNNABLE` trong Java không trùng hoàn toàn với trạng thái “currently running on a core” của OS scheduler. Một thread được hệ điều hành đưa vào run queue vẫn có thể chưa được CPU chạy.

### 11.2. Thread dump có ích khi nào?

Khi p99 tăng và nhiều thread bị kẹt, thread dump có thể cho biết:

- Các thread đang chờ cùng monitor.
- Nhiều thread đang đợi `Future.get`, `CompletableFuture.join`.
- Worker bị kẹt ở cùng một hàm I/O.
- Thread pools ở tình trạng chờ/đang bận.
- Deadlock monitor mà JVM có thể phát hiện.

Ví dụ thao tác chẩn đoán trong môi trường JDK phù hợp:

```bash
jcmd <PID> Thread.print
```

`<PID>` chỉ là placeholder: thay bằng PID process Java được phép chẩn đoán. Thread dump có thể chứa stack traces, tên threads, class/method và dữ liệu nhạy cảm gián tiếp; lưu trữ/an toàn truy cập theo chính sách vận hành.

### 11.3. Một dump có thể đánh lừa

Nếu lấy dump đúng lúc mọi thread đang idle, bạn không thể kết luận service luôn idle trong 15 phút trước đó. Nếu thấy một thread RUNNABLE ở `HashMap.get`, bạn cũng chưa chứng minh `HashMap.get` chiếm 80% CPU.

Muốn định lượng:

- Lấy nhiều mẫu theo thời gian có tải.
- Sử dụng CPU/lock/I/O profiler hoặc JFR events.
- Liên kết với request traces và concurrency metrics.
- Không tạo hàng nghìn thread dumps tần suất cao trên production mà không xét overhead.

### 11.4. Deadlock khác contention

- **Contention:** nhiều thread chờ cùng một lock nhưng có tiến triển, latency tăng.
- **Deadlock:** các thread chờ lẫn nhau theo vòng phụ thuộc, không tiến triển nếu không can thiệp.
- **Starvation:** một số thread lâu không được phục vụ dù hệ thống có tiến triển.
- **Livelock:** threads vẫn hoạt động nhưng không tiến triển hữu ích.

Các vấn đề này có dấu hiệu và phương pháp xử lý khác nhau. Không sửa deadlock bằng “thêm thread”.

## 12. Java Flight Recorder: nhìn CPU, allocation, locks và GC trong cùng bối cảnh

**Java Flight Recorder (JFR)** là công cụ ghi sự kiện của JVM, có trong các JDK phù hợp, trong đó có JDK 17. Nó có thể ghi các lớp sự kiện tùy cấu hình:

- CPU execution samples.
- Thread scheduling, parks và monitor contention.
- Garbage collection, pauses/phases và allocation samples.
- Một số event về file/socket I/O.
- Class loading, compilation, safepoints và VM-level activity.
- Custom events nếu ứng dụng tự instrument.

**Không phải mọi loại event luôn được bật** hoặc có cùng tần suất lấy mẫu trong mọi profile settings/JDK; luôn kiểm tra recording settings và event availability.

### 12.1. Ghi một khoảng JFR có kiểm soát

Ví dụ command line dùng cho môi trường có quyền attach vào process Java:

```bash
jcmd <PID> JFR.start name=diag settings=profile duration=60s filename=diag.jfr
```

Ý nghĩa:

- `name=diag` đặt tên recording để quản lý.
- `settings=profile` chọn cấu hình hướng profiling của JFR, có overhead cao hơn cấu hình mặc định trong một số tình huống.
- `duration=60s` giới hạn thời gian.
- `filename=diag.jfr` là nơi lưu recording khi kết thúc theo cấu hình hỗ trợ.

Tùy JDK và cách chạy, có thể dùng:

```bash
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=diag filename=diag-snapshot.jfr
jcmd <PID> JFR.stop name=diag
```

Các lệnh dump/stop chỉ hợp lệ khi recording vẫn tồn tại/đang chạy và quyền attach phù hợp. Không nên chạy đồng thời một cách máy móc nếu `duration` đã kết thúc. Đọc thông báo trả về của `jcmd` thay vì suy mọi lệnh thành công.

### 12.2. Xem recording

Có thể mở file `.jfr` bằng **Java Mission Control (JMC)** hoặc công cụ JFR đi kèm JDK:

```bash
jfr summary diag.jfr
jfr print --events jdk.CPULoad,jdk.GarbageCollection,jdk.GCPhasePause diag.jfr
```

Tập tên event và cấu hình có thể khác theo JDK, collector và profile. Nếu event không được ghi trong recording, việc nó không xuất hiện **không chứng minh sự kiện không từng xảy ra**.

### 12.3. CPU method profiling qua sampling

Execution samples cho biết những stack frames xuất hiện thường xuyên khi JVM lấy mẫu. Nếu hàm `decodeEvent` chiếm phần lớn samples on-CPU, nó là ứng viên điều tra.

Nhưng:

- Sampling là ước lượng, không phải số instruction chính xác.
- Stack inlining/compilation có thể ảnh hưởng cách biểu diễn.
- Một hàm xuất hiện trên stack không chắc là nơi CPU tự nó tiêu tốn nhiều nhất; cần phân biệt **inclusive** và **self/exclusive**.
- Không thể kết luận “hàm chiếm 30% CPU” chỉ từ “30% wall time” trong một trace.
- Sampling intervals và overhead cần cân nhắc.

### 12.4. Allocation profiling

Nếu chương trình dùng DTO object mỗi record, JFR allocation events có thể chỉ ra:

- Class/type nào được tạo nhiều.
- Stack/call site nơi allocations phát sinh.
- Tần suất kích thước được cấp phát theo phương pháp lấy mẫu.
- Đường xử lý nào làm GC pressure tăng.

Đây là nơi DOP/DOD có thể hữu ích: dùng typed projection, SoA, batching, tránh tạo object tạm không cần hoặc streaming selective decode. Nhưng hãy **đo kết quả tính đúng và CPU/GC sau thay đổi**, không chỉ giảm allocation count.

### 12.5. Monitor contention và thread park

JFR có các event như `jdk.JavaMonitorEnter` và `jdk.ThreadPark` (tùy được bật và threshold) để giúp định vị thời gian chờ khóa/park. Gắn chúng với:

- Stack trace.
- Thread name/ID.
- Duration.
- Timestamp.
- Request/operation nếu có correlation context.

**Không phải mọi I/O wait đều được ghi dưới một nhãn park**, và không phải mọi monitor wait đều được ghi nếu event bị tắt hoặc dưới threshold.

### 12.6. JFR overhead và bảo mật

- Chạy recording có chủ đích, đo overhead khi bật settings nặng.
- Giới hạn kích thước/duration theo môi trường.
- File JFR có thể chứa class names, stack traces, thread names, URLs, path hoặc thông tin ứng dụng khác. Không chia sẻ công khai mà chưa kiểm tra bảo mật.
- Lưu phiên bản JDK/config cùng recording để tái hiện.
- Trên production có traffic cao, bắt đầu với cấu hình low-overhead phù hợp và tăng độ chi tiết khi cần.

## 13. GC logs: timeline của collector thay vì một số tổng mơ hồ

Unified JVM logging trong JDK 17 có thể ghi các sự kiện GC và safepoint tùy cấu hình. Ví dụ minh họa:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

Lệnh này **khởi động một process Java mới** với logging; trong hệ thống production, cần kiểm tra cấu hình thực tế, vị trí file, quyền ghi, rotation, dung lượng và overhead trước khi áp dụng.

### 13.1. Điều nên đọc từ log

- GC collector/type và phase.
- Uptime/timestamp tương ứng với request spike.
- Pause elapsed duration.
- Heap usage before/after nếu log chứa.
- Frequency/interval giữa các lần GC.
- Concurrent phases và safepoints.
- Các event bất thường như evacuation failure hoặc full GC nếu collector ghi nhận.

Không mặc định mọi dòng chứa từ `GC` là một pause; phân loại theo event/phase.

### 13.2. GC pauses không đồng nghĩa mọi safepoint

JVM có thể vào safepoint vì nhiều lý do ngoài GC. Nếu một response bị trễ do safepoint, metric “GC pause total” có thể không bao phủ sự kiện đó. Khi cần, xem log/JFR safepoint event và thời gian tới safepoint.

Đây là lý do một chẩn đoán sâu cần kiểm tra **GC và JVM runtime**, không dùng một metric duy nhất.

### 13.3. GC log không tự chứng minh allocation site

GC log có thể cho biết heap từ 1 GB xuống 400 MB sau một collection, nhưng không chỉ ra chính xác ứng dụng cấp phát object nào gây áp lực. Kết hợp allocation profiling, heap analysis và workload traces.

### 13.4. Heap size lớn hơn không luôn là tối ưu

Tăng heap có thể giảm tần suất một số loại GC nhưng:

- Có thể tăng live set cần scan.
- Tăng chi phí bộ nhớ/RSS và giới hạn container.
- Thay pause characteristics theo collector.
- Không sửa memory leak hoặc queue unbounded.
- Có thể chuyển vấn đề sang OOM killer nếu vượt memory limit.

Quyết định cấu hình heap phải dựa trên **allocation/live set/collector/latency SLA**, không chọn theo cảm giác “GC nhiều thì tăng RAM”.

### 13.5. Metric collector-specific

G1, Parallel, ZGC, Shenandoah hoặc collector khác có hành vi và báo cáo không giống nhau. Những chi tiết threshold/tuning có thể thay đổi theo phiên bản JDK và flags. Ghi lại **JDK vendor/version, GC flags, heap settings và OS/container constraints** khi so before/after.

## 14. Quan sát hệ điều hành và container: CPU đã dùng, CPU muốn dùng và CPU bị chặn

### 14.1. “CPU 100%” thiếu mẫu số

Một process chạy trên host có 16 core nhưng container chỉ được quota tương đương 2 core. Tool A có thể hiển thị 200% (trên thang một core = 100%), tool B hiển thị 100% của quota, tool C hiển thị 12,5% của toàn host.

Để so, cần ghi rõ:

- CPU cores thực/logic được phép dùng.
- Affinity/cpuset/quota.
- CPU usage theo **core-seconds/s**.
- Số runnable tasks/threads.
- Process vs container vs host.
- Khoảng lấy mẫu.

### 14.2. CPU time counter và core usage

Nếu trong 10 giây elapsed, process dùng 18 CPU-seconds:

\[
\mathrm{averageCoresUsed}
=\frac{18\ \mathrm{CPU\,s}}{10\ \mathrm{wall\,s}}
=1{,}8\ \mathrm{cores}.
\]

Nếu quota cho phép tương đương 2 core, trung bình đã dùng khoảng 90% quota (theo đơn giản hóa không xét burst/scheduling). Trên host 16 core, đây chỉ khoảng 11,25% tổng core capacity.

**Không so trực tiếp “90% container” với “11% host” rồi kết luận hai nguồn metric mâu thuẫn.**

### 14.3. Cgroup throttling

Trong container, nếu process muốn dùng nhiều CPU hơn quota, kernel có thể throttle (giới hạn chạy trong một phần thời gian). Khi đó:

- Elapsed của request tăng.
- Thread CPU có thể không tăng tương ứng.
- CPU usage theo quota có thể gần mức bão hòa.
- Throttle counters/time tăng.

Metric cụ thể phụ thuộc cgroup version/runtime/monitoring stack. Trong Kubernetes hoặc môi trường tương tự, có thể quan sát CPU usage và throttling cùng p99, run queue/pressure khi hạ tầng cung cấp.

Nếu nguyên nhân là throttling, đổi AoS→SoA có thể giảm CPU demand và giúp; nhưng tăng thread count không tự tạo thêm CPU quota.

### 14.4. Memory pressure, paging và RSS

Một tác vụ có elapsed cao, CPU thấp có thể bị I/O do paging, remote storage hoặc memory pressure. Phân biệt:

- **JVM heap used**: bộ nhớ heap ứng dụng/GC theo JVM.
- **RSS/working set**: bộ nhớ cư trú của process/container, gồm nhiều thành phần ngoài heap.
- **Direct/off-heap buffers**.
- **Thread stacks, JIT/code cache, metaspace**.
- **Page faults/paging và kernel reclaim**.

Nếu heap used thấp nhưng RSS cao, không tự quy toàn bộ cho “GC leak”. Cần quan sát native memory/direct buffers/threads và memory pressure.

### 14.5. Steal time và noisy neighbors

Trong môi trường ảo hóa, host contention có thể ảnh hưởng khả năng CPU được cấp. Metric CPU steal (nếu có) hoặc scheduling delay có thể giải thích latency tăng dù application code không thay đổi.

So benchmark giữa hai ngày/máy cần ghi rõ tenancy/capacity và điều kiện tải, không suy performance regression từ một lần đo trên host nhiễu.

## 15. Distributed tracing và stage timing: wall time gắn với hành động nào?

Một request chậm có thể gồm nhiều process. JFR trên service A không đo CPU trong database B hoặc service C. **Distributed tracing** giúp biết sự phụ thuộc nào nằm trên critical path.

### 15.1. Trình tự có thể quan sát

```mermaid
flowchart TD
    A["Ingress<br/>request received"] --> B["Queue / admission"]
    B --> C["HTTP decode + validation"]
    C --> D["Business compute"]
    D --> E["Connection pool acquisition"]
    E --> F["SQL request / database"]
    F --> G["Response transform"]
    G --> H["Serialize + network write"]
```

Mỗi span có start/end, trace ID và thuộc tính đủ để correlation. Nhưng hãy **tránh tạo span cho từng entity** trong vòng lặp nóng nếu overhead/log cardinality quá lớn.

### 15.2. Chờ pool không phải thời gian SQL

Một span JDBC rộng 200 ms có thể gồm:

```text
Pool acquire wait: 120 ms
Network + DB execution:  65 ms
Decode result:           15 ms
------------------------------
Tổng wall:              200 ms
```

Nếu chỉ tối ưu SQL từ 65 xuống 30 ms, tổng vẫn khoảng 165 ms nếu các phần khác không đổi. Nếu pool wait chiếm phần lớn, điều tra pool saturation, transaction duration, kết nối bị giữ lâu và concurrency.

### 15.3. Trace không đo CPU

Một span 400 ms cho biết duration, nhưng không tự nói thread đó có dùng 400 ms CPU. Cần ghép:

- JFR/CPU profiles trên service.
- OS/container CPU/throttling.
- Dependency metrics.
- Queue/lock events.
- GC timeline.

Chú ý sampling của tracing: một số slow requests có thể không được lấy mẫu nếu policy không phù hợp. Không dùng tần suất span mẫu để suy tỷ lệ lỗi nếu sampling không đại diện.

### 15.4. Async và spans chồng lấn

Một request fan-out gọi hai backend đồng thời:

```text
A:     |----------- 100 ms ------------|
B:     |---------------- 150 ms ----------------|
merge:                                      |--10--|
```

Tổng child durations 250 ms, nhưng fan-out elapsed khoảng 150 ms. Dùng **critical path** hoặc phép union các interval khi cần phân chia wall time, không cộng đơn giản mọi span.

### 15.5. Correlate GC pause với trace bằng thời gian

Khi p99 tăng cùng thời điểm GC, cần kiểm tra:

- JVM thực sự có pause và duration nào?
- Request spans nào bị ảnh hưởng, tại stage nào?
- Có cùng lúc CPU throttling, deployment hoặc dependency outage không?
- Những request chậm có đặc điểm input/size/tenant khác?
- Sau khi giảm allocation, pause và p99 có cùng giảm dưới tải tương đương không?

**Correlation không tự chứng minh causation.** Phải loại các giả thuyết cạnh tranh và đo trước/sau.

## 16. Metric design: đặt tên để không tự gây nhầm lẫn

Một dashboard tốt nên cho biết **mỗi metric đo gì**, thay vì đặt tên chung `time`.

### 16.1. Ví dụ metric taxonomy

| Tên khái niệm | Loại | Đơn vị | Phạm vi |
|---|---|---|---|
| `http_request_duration_seconds` | Histogram | giây | Request ingress→response |
| `app_compute_duration_seconds` | Histogram | giây | Elapsed của một stage tính toán |
| `db_pool_acquire_seconds` | Histogram | giây | Chờ connection |
| `db_query_duration_seconds` | Histogram | giây | Span DB theo instrumented boundary |
| `process_cpu_seconds_total` | Counter | CPU-seconds | Process |
| `jvm_gc_pause_seconds` | Histogram/event | giây | Các GC pauses theo exporter/collector |
| `jvm_gc_collection_seconds_total` | Counter | giây | Theo định nghĩa instrumentation, nếu có |
| `jvm_gc_allocated_bytes_total` | Counter | bytes | Allocation theo source |
| `work_queue_depth` | Gauge | phần tử | Queue/stage |
| `work_queue_wait_seconds` | Histogram | giây | Thời gian vào queue→bắt đầu xử lý |
| `container_cpu_throttling_seconds_total` | Counter | giây | Container (tên tùy exporter) |
| `heap_used_bytes` | Gauge | bytes | JVM heap |

Đây là **tên minh họa**; metric thực trong Micrometer/OpenTelemetry/Prometheus/cAdvisor/JMX exporters có thể đặt tên, nhãn và semantic khác. Không copy tên ví dụ rồi mặc định endpoint metrics đã xuất ra nó.

### 16.2. Counter, gauge, histogram

- **Counter:** tích lũy, thường xem tốc độ tăng với `rate(...)` trong một khoảng thời gian.
- **Gauge:** giá trị hiện tại, ví dụ queue depth/heap used.
- **Histogram:** phân bố mẫu, giúp tính percentiles/quantiles nếu instrumentation và aggregation hỗ trợ.
- **Trace event:** timestamp/duration của trường hợp cụ thể.

Không lấy một gauge CPU% đơn lẻ rồi suy cả khoảng 1 giờ. Không cộng các p95 của stage để tính p95 của request: **percentiles không cộng như các đại lượng tuyến tính**.

### 16.3. Đúng time window và cardinality

So p99 5 phút với GC tổng 24 giờ là dễ sai. Chọn cùng time range và label filters, đồng thời:

- Tách theo endpoint/workload nếu có ý nghĩa.
- Tránh labels có cardinality vô hạn như raw request ID/user ID trong metrics.
- Giữ trace ID ở tracing, không biến thành label trên mọi metric.
- Ghi release version, region/instance và config khi điều tra.
- Không log input khách hàng nguyên văn chỉ để tìm request chậm.

### 16.4. Histogram percentile và sample size

p99 trên 20 request không mang ý nghĩa ổn định như p99 trên hàng triệu request ở lưu lượng tương đương. Với histogram buckets, p99 có sai số xấp xỉ/độ phân giải theo bucket và quy tắc aggregation.

Báo cáo luôn nên ghi **số request, thời gian đo, error rate, load profile, bucket/sampling configuration** và cách tính percentile, thay vì một con số p99 không có bối cảnh.

## 17. Hàng đợi và định luật Little: chậm dù xử lý từng request không đổi

Nhiều trường hợp p99 tăng không phải vì một hàm đột ngột chạy chậm hơn, mà vì **cùng năng lực phục vụ phải nhận quá nhiều công việc**.

### 17.1. Little's Law

Trong một hệ thống ổn định với điều kiện áp dụng phù hợp:

\[
L = \lambda W,
\]

trong đó:

- \(L\): số công việc trung bình đang ở trong hệ thống.
- \(\lambda\): throughput/arrival rate ổn định, đơn vị jobs/s.
- \(W\): thời gian trung bình mỗi job ở trong hệ thống, đơn vị giây.

Ví dụ: hệ thống hoàn tất trung bình 800 request/s và có trung bình 160 request đang chờ/được xử lý:

\[
W=\frac{L}{\lambda}=\frac{160}{800}=0{,}2\text{ s}.
\]

Đây là **mean response time xấp xỉ 200 ms** theo điều kiện áp dụng, **không phải p95/p99**.

### 17.2. Dùng Little's Law đúng ranh giới

Phải xác định “hệ thống” bắt đầu và kết thúc ở đâu:

- Nếu \(L\) chỉ đếm queue depth, \(W\) tương ứng **queue waiting time**.
- Nếu \(L\) đếm in-flight requests (queue + processing), \(W\) tương ứng **end-to-end time trong ranh giới đó**.
- Không lấy queue length từ pool A và throughput từ backend B rồi áp công thức tùy tiện.
- Khi backlog đang tăng liên tục và chưa ở trạng thái ổn định, không áp trực tiếp số trung bình như một kết quả steady-state.

### 17.3. Utilization và tail latency

Khi một tài nguyên ở gần capacity, queueing delay có thể tăng mạnh và phân phối tail trở nên xấu. Nhưng không có quy tắc phổ quát “CPU usage 70% thì p99 sẽ là X” vì còn:

- Service time distribution.
- Số worker/servers.
- Arrival burstiness.
- Độ dài critical section.
- Memory bandwidth/cache/GC.
- Throttle/quota và context switching.
- Chính sách timeout, retry và admission.

Cần đo **queue wait histogram** riêng, thay vì đo queue length một thời điểm rồi suy latency.

### 17.4. Tăng worker có thể làm tình hình xấu hơn

Giả sử 100 worker cùng tranh một connection pool 20 kết nối. Tăng thành 300 worker không làm database có thêm năng lực xử lý. Nó có thể:

- Tăng queue bên trong pool.
- Tăng heap/stack và scheduler overhead.
- Tăng timeout/retry storm.
- Làm p99 xấu hơn vì contention.

Giải pháp có thể là giới hạn concurrency có chủ đích, backpressure, tối ưu query/transaction duration, cache hoặc mở rộng dependency **sau khi đo**.

## 18. Một mô hình chẩn đoán theo bằng chứng: CPU, wait hay GC?

Không thể phân loại mọi latency bằng một metric, nhưng có thể dùng một **bộ giả thuyết kiểm tra được**.

| Quan sát | Giả thuyết ban đầu | Bằng chứng cần thêm |
|---|---|---|
| Request elapsed cao, thread CPU gần elapsed | On-CPU bottleneck | JFR CPU stack samples, profiler, load |
| Request elapsed cao, thread CPU rất thấp | Off-CPU | Trace I/O, lock/park, queue, throttling |
| Process CPU cao nhưng request thread CPU thấp | Worker khác/GC/JIT/threads | Process-wide profiling, GC/JIT events |
| CPU usage gần quota, throttled time tăng | CPU throttling | Cgroup counters, run queue, p99 theo instance |
| Pool acquire p99 tăng, DB query time bình thường | Pool contention | Active/idle connections, leak/long transactions |
| JFR lock wait lớn | Contention | Monitor owner, critical-section duration, thread dumps |
| GC pause events trùng latency spikes | GC pause góp phần tail | Timestamp correlation, pause duration, request critical path |
| Allocation rate tăng, GC cycles thường xuyên hơn | Allocation pressure | Allocation stacks, heap/live-set trend |
| Heap used tăng liên tục sau GC | Có thể retention/leak | Heap histogram/dump, load, GC phase, object graph |
| CPU thấp, IO wait cao phía DB | Storage/database bottleneck | DB metrics, query plan, IO counters |
| p99 tăng nhưng p50 gần như giữ nguyên | Tail outliers | GC pauses, queue bursts, retries, lock waits |
| Mọi requests chậm đồng loạt sau deploy | Regression hoặc hạ tầng | Version diff, JIT/warm-up, dependency and quota metrics |

Đây là **ma trận gợi ý**, không phải quy tắc phân loại chắc chắn. Ví dụ CPU time cao gần elapsed vẫn có thể là vòng spin vì chờ lock; CPU cao không tự có nghĩa có ích.

### 18.1. Hỏi “tác vụ nào chậm?” trước “điều gì gây chậm?”

- Một API hay toàn bộ service?
- Một tenant/partition hay tất cả?
- Một data size hay mọi data size?
- Chỉ giờ cao điểm hay cả khi không tải?
- Sau deploy, thay JVM flags hay đổi database plan?
- Thời gian chờ ở queue trước CPU hay trong một dependency?

Nếu chỉ một endpoint có metadata JSON khổng lồ bị chậm, điều tra parsing/serialization có thể hiệu quả hơn tối ưu mọi module ECS.

### 18.2. Hỏi “số liệu có cùng khoảng thời gian không?”

Một spike p99 lúc 10:03 và GC log từ 10:45 không thể chứng minh quan hệ. Đồng bộ timestamp/traces, lưu timezone/time offsets và dùng khoảng time window phù hợp.

Nếu các máy có clock skew, căn chỉnh thời gian giữa hosts bằng giải pháp tracing/monitoring đáng tin; trong cùng process, elapsed dùng monotonic clock để tránh lịch hệ thống thay đổi.

### 18.3. Hỏi “đo được critical path chưa?”

Nếu request fan-out song song, tối ưu nhánh nhanh nhất ít tác động latency hơn tối ưu nhánh chậm nhất, trừ khi nhánh nhanh gây contention/bộ nhớ. Trước khi sửa, xác định nhánh nào quyết định thời điểm response kết thúc.

## 19. Quy trình điều tra trong tám bước

### Bước 1 — Định nghĩa triệu chứng, workload và tiêu chí

Ghi:

- API/job và phiên bản code.
- p50/p95/p99 latency, throughput, error rate.
- Data size/distribution, concurrency và payload size.
- JDK/GC/heap/CPU quota/host.
- SLA/SLO cần đạt.
- Những thay đổi gần đây.

Ví dụ:

> “Endpoint `/report` với 500 request/s, payload 2 MB, p99 750 ms trong 10 phút; trước deploy p99 300 ms, error rate 0,2%. CPU quota 2 cores/container, heap 1 GiB.”

Không kết luận từ số liệu của một request cá biệt.

### Bước 2 — Dựng timeline wall-clock của request

Instrument các stage có ranh giới rõ:

```text
Ingress -> queue -> parse -> business transform
        -> pool wait -> database -> serialize -> response
```

Ghi phần nào chạy song song, phần nào tuần tự. Tách time trong queue khỏi time thực thi task.

### Bước 3 — Quan sát CPU process/container và JVM

- CPU core-seconds/s theo process/container.
- CPU throttling, run queue/pressure nếu có.
- Heap, allocation rate và GC pauses.
- Threads đang chạy/chờ.
- Input/output bytes, dependency metrics.

Đừng chỉ nhìn CPU% theo host khi process có CPU quota thấp.

### Bước 4 — Lấy profile đúng loại

- Nghi CPU-bound → on-CPU sampling.
- Nghi lock/park → JFR wait/monitor events.
- Nghi I/O → traced durations + socket/file/DB metrics.
- Nghi GC → GC logs/JFR pauses + allocation profiling.
- Nghi memory leak → heap/live-set analysis và object retention.

Không bật mọi profiler nặng đồng thời mà không đánh giá overhead/production safety.

### Bước 5 — Phân biệt nguyên nhân gốc và triệu chứng

Ví dụ:

```text
Full object binding tạo nhiều DTO
       |
       v
Allocation rate cao
       |
       v
GC work/pause tăng
       |
       v
CPU capacity bị dùng thêm, request p99 tăng
```

Tăng heap có thể giảm một phần GC nhưng **không loại allocation thừa**. Nếu profiler xác nhận, cải thiện parsing projection/batch có thể tác động nguồn gốc.

Trường hợp khác:

```text
Pool wait cao
       ^
       |
Connections bị giữ khi chạy SQL chậm
       ^
       |
Query plan không dùng index
```

Tăng connection pool không sửa plan; còn có thể làm database nặng hơn.

### Bước 6 — Đặt một thay đổi có phạm vi và test tính đúng

Nếu dự định chuyển AoS→SoA:

- Giữ typed API và hợp đồng domain.
- Tạo golden/reference results.
- Đối chiếu lookup/scan/update/version/snapshot.
- Thử N=0,1,chunk/SIMD tails.
- Kiểm tra overflow và đồng thời.
- Không đổi semantics mà không version hóa.

Chỉ sau correctness PASS mới đánh giá hiệu năng.

### Bước 7 — Đo trước/sau trong điều kiện tương đương

So:

- Latency distribution (p50/p95/p99).
- Throughput/error rate.
- CPU time/op và core usage.
- Allocation rate/GC pauses.
- Heap/RSS/bandwidth.
- Dependency time, queue wait, lock time.
- Resource cost và regression ở các endpoint khác.

Giữ input, load, JDK/GC flags và environment tương đương hoặc công bố khác biệt.

### Bước 8 — Quyết định triển khai và giám sát

- Tạo acceptance criteria rõ.
- Canary/feature flag khi phù hợp.
- Giám sát correctness và metric mục tiêu.
- Có rollback khi p99 hoặc error rate xấu.
- Lưu trace/recording/reproducer theo chính sách bảo mật.
- Sau rollout, đo lại vì production workload có thể khác benchmark.

## 20. Đánh đổi tối ưu: Amdahl và trần cải thiện

Nếu một phần rất nhỏ request là CPU work, tối ưu mạnh phần đó vẫn có mức cải thiện end-to-end bị giới hạn.

### 20.1. Ví dụ Amdahl cho request tuần tự

Giả sử tổng request 200 ms, trong đó:

- CPU transform 30 ms.
- Các phần còn lại 170 ms.

Nếu transform nhanh hơn 3 lần:

\[
T_{\mathrm{new}}
=170+\frac{30}{3}
=180\ \mathrm{ms}.
\]

Cải thiện:

\[
\frac{200-180}{200}=10\%.
\]

Giải pháp giảm CPU transform xuống 10 ms rất có ích cho **CPU capacity/throughput**, nhưng ở một request đơn lẻ elapsed chỉ giảm 20 ms theo mô hình này.

### 20.2. Công thức tỷ lệ

Nếu tỷ lệ thời gian có thể tối ưu là \(p\) và phần đó nhanh hơn hệ số \(s\), tốc độ tổng theo mô hình tuần tự đơn giản bị giới hạn bởi:

\[
S = \frac{1}{(1-p)+p/s}.
\]

Với \(p=0{,}15\), \(s=3\):

\[
S=\frac{1}{0{,}85+0{,}05}\approx1{,}111.
\]

Tức tốc độ tổng tăng khoảng 11,1%, tương đương latency giảm 10% nếu mọi giả định giữ nguyên.

### 20.3. Giới hạn mô hình

Không áp công thức Amdahl trực tiếp cho hệ thống queueing/phân tán có:

- Các nhánh song song/chồng lấn.
- Thay đổi concurrency/CPU utilization.
- Garbage collection và allocation tương tác.
- Cache/warm-up effects.
- Retries và timeouts.
- Lock contention và queue wait biến đổi theo load.

Giảm CPU 20 ms/op có thể giảm queue wait **hơn 20 ms** nếu trước đó CPU bão hòa; ngược lại có thể không giảm latency nếu request chủ yếu đợi network mà CPU không nằm trên critical path.

### 20.4. Tối ưu cho đúng mục tiêu

- Nếu mục tiêu là **p99 latency**, ưu tiên critical path và tail contributors.
- Nếu mục tiêu là **CPU cost/request**, giảm CPU-seconds/op có thể đáng giá dù elapsed ít đổi.
- Nếu mục tiêu là **throughput**, đo capacity trước bão hòa và backpressure.
- Nếu mục tiêu là **memory quota/GC**, xem allocation/live set/heap/RSS.
- Nếu mục tiêu là **battery/energy**, thêm power measurement phù hợp.

Không đánh đồng một metric cải thiện với toàn bộ chất lượng hệ thống.

## 21. Benchmark JVM: chẩn đoán và đo không phải cùng một việc

**Chẩn đoán** trả lời “thời gian hiện tại đi đâu?”. **Benchmark** trả lời “trong điều kiện đo được kiểm soát, một phương án tốn bao nhiêu tài nguyên và chạy bao nhanh?”.

### 21.1. Vì sao đo một lần bằng `System.nanoTime` không đủ?

JVM có:

- JIT compilation và warm-up.
- Inlining/escape analysis.
- Class loading.
- Garbage collection.
- Scheduler preemption.
- CPU frequency scaling.
- Cache cold/warm.
- Thay đổi background activity.

Một phép đo 3 ms của một vòng loop ngắn có thể bị chi phối bởi noise. Dùng **JMH** cho microbenchmark JVM khi phù hợp, cùng forks/iterations/warm-up và consumption of results. Đừng tự tạo benchmark mà JVM có thể loại bỏ toàn bộ công việc do không quan sát output.

### 21.2. JMH không thay thế load test

JMH có thể đo throughput của `sumSequential`, `sumRowObjects` hoặc `parseProjected`. Nhưng request production còn:

- Network/DB.
- Thread pools và queues.
- Serialization.
- GC khi nhiều request chạy đồng thời.
- CPU quota/p99.
- Data skew và schema variation.

Một microbenchmark nhanh hơn 40% không đồng nghĩa p99 API giảm 40%.

### 21.3. Benchmark allocation có thể làm thay đổi GC

Nếu hai implementation có allocation/op khác nhau, chạy chúng ở cùng throughput có thể tạo GC dynamics khác nhau. Nếu benchmark giữ concurrency/rate khác nhau, số lần GC không so trực tiếp được.

Nên quan sát:

- Allocation bytes/op và allocation bytes/s.
- GC count/pauses theo thời gian.
- Heap size và GC flags.
- Throughput ổn định.
- Memory peak/RSS.

### 21.4. Closed-loop load test và coordinated omission

Một load generator **closed-loop** chỉ gửi request mới sau khi request trước xong có thể giảm tốc độ phát tải khi server chậm, làm tình trạng latency spike ít được phản ánh trong đo lường.

Nếu muốn đánh giá SLA dưới một arrival rate mục tiêu, cân nhắc **open-loop hoặc fixed-rate load generation** có khả năng ghi nhận deadline và coordinated omission, theo công cụ/phương pháp phù hợp.

Điều này không biến mọi closed-loop test thành vô ích: closed-loop hữu ích cho một số mô hình người dùng/concurrency. Quan trọng là **biết mô hình tải đang mô phỏng điều gì**.

### 21.5. Phân phối và confidence

Khi so hai kết quả:

- Đo nhiều samples/runs.
- Có bootstrap/confidence interval hoặc phương pháp thống kê phù hợp khi cần.
- Giữ warm-up riêng khỏi measurement.
- Báo số lượng request/op, tỷ lệ lỗi và thời gian thử.
- Không tuyên bố cải thiện 1% có ý nghĩa khi biến động tự nhiên 10%.
- Dùng cùng cấu hình hardware/VM/quota, hoặc tính rõ sai khác.

### 21.6. Cẩn thận với tối ưu làm sai kết quả

DOP/DOD có thể chuyển từ object graph sang primitive arrays hoặc ECS chunks. Trước khi báo kết quả:

- So cùng input và cùng behavior.
- Kiểm tra overflow/rounding/NaN/NULL.
- Bảo vệ thứ tự output khi hợp đồng hứa.
- Kiểm tra batch success/failure và snapshots.
- Không bỏ validation, authorization hoặc logging quan trọng rồi coi đó là speedup.

Một phép xử lý bỏ bớt công việc **không phải phép tối ưu tương đương** trừ khi hợp đồng đã thay có chủ đích.

## 22. Phân tích quan hệ CPU/wall khi có nhiều mức song song

### 22.1. Các trường hợp điển hình

| Mẫu đo | Có thể xảy ra | Không tự chứng minh |
|---|---|---|
| Thread CPU ≈ elapsed | Thread chạy CPU phần lớn khoảng đo | Thuật toán hữu ích hoặc đã tối ưu |
| Thread CPU ≪ elapsed | Thread chờ hoặc không được scheduled | Toàn bộ là I/O |
| Tổng worker CPU > elapsed | Nhiều core cùng làm việc | Timer đo sai |
| Process CPU > request thread CPU | GC/JIT/other tasks | Request không gây tải |
| GC cycle wall cao, pause thấp | Concurrent GC work | Request bị STW toàn cycle |
| p99 cao, CPU% thấp | Chờ/queue/scheduling hoặc resource khác | Thêm CPU không có ích trong mọi trường hợp |
| CPU usage cao, throughput thấp | Spin, GC, locks, low work efficiency | Chắc chắn cần thêm cores |

### 22.2. Đo cùng cửa sổ thời gian

Giả sử request A thực hiện từ 10:00:00.000 đến 10:00:00.200, còn process CPU metric là mức trung bình từ 10:00:00 đến 10:00:30. Hai số khác phạm vi/thời gian; không đủ để quy CPU trung bình 30 giây cho request A.

Để gán tác động, cần:

- Span data hoặc task-level instrument.
- Samples/timestamps phù hợp.
- Correlation với request ID khi được phép.
- So nhiều request representative cùng loại.
- Cân nhắc sampling bias.

### 22.3. Overhead của context switching

Tạo quá nhiều thread nhỏ có thể tăng context switches, kernel time và scheduler delay. Đôi khi batch processing và worker partition giúp giảm overhead. Nhưng nếu nhiệm vụ I/O-bound, concurrency hợp lý vẫn cần để che latency.

Không đặt công thức cố định “workers = cores” cho mọi tác vụ: hãy phân biệt CPU-bound và I/O-bound, đo queue wait, quota và dependency limits.

## 23. Case study: dịch vụ báo cáo chậm sau thay đổi dữ liệu

Giả sử một ứng dụng Java chạy endpoint tính tổng số liệu từ một bộ dữ liệu lớn. Có hai lần triển khai:

- Phiên bản cũ parse JSON rồi dựng nhiều `Event` objects và chuyển thành DTO khác.
- Phiên bản mới có kế hoạch dùng **streaming selective decode**, giữ cột primitive theo batch và tính aggregate.

Dashboard sau một đợt tăng tải cho thấy p99 tăng từ 250 ms lên 600 ms. Đội muốn “chuyển ngay sang SoA”.

### 23.1. Bước đầu: timeline giả định của một request chậm

Các mốc **minh họa, không phải số đo production**:

| Stage tuần tự | Wall duration |
|---|---:|
| Admission/queue | 40 ms |
| Decode JSON | 65 ms |
| Transform và aggregate | 80 ms |
| Connection pool wait | 110 ms |
| DB call | 155 ms |
| Serialize response | 25 ms |
| **Tổng stage wall minh họa** | **475 ms** |

Để đối chiếu, một request này có thread CPU đo được khoảng 105 ms, process/GC metrics ở cùng khoảng cho thấy một GC pause 20 ms. **Không tự cộng thêm 20 ms vào 475 ms**, vì pause có thể trùng một stage đã tính elapsed hoặc xảy ra khi request đang chờ.

p99 600 ms là percentile của **nhiều request**, không thể tính từ một request 475 ms.

### 23.2. Đo thêm để biết nút thắt

Cần kiểm tra:

1. JFR CPU samples có bao nhiêu tập trung tại JSON decode/aggregate?
2. Allocation stacks có cho thấy `Event`/DTO churn cao không?
3. GC pause 20 ms có thực sự trùng critical path, hay trùng DB wait?
4. Pool acquisition 110 ms có do thiếu connection hay DB transactions giữ quá lâu?
5. DB call 155 ms là network, query execution hay server contention?
6. Queue 40 ms có tăng theo arrival rate hay CPU quota?
7. Process/container có bị CPU throttling khi peak không?
8. Các request chậm có cùng payload size/data distribution không?

Nếu 110+155 ms ở database-related stages là chủ yếu, chỉ tối ưu aggregate 80 ms không giải quyết toàn bộ.

### 23.3. Hai hướng cải thiện độc lập

**Hướng A — compute/allocation:**

- Parse theo luồng và chỉ materialize field cần dùng.
- Dùng typed projection, giảm số bản sao DTO.
- Dùng primitive arrays hoặc chunked aggregates khi số đo cho thấy có lợi.
- Đo allocation/op, CPU/op, GC pauses và output correctness.

**Hướng B — chờ dependency:**

- Đo pool acquire riêng.
- Xem transactions kéo dài/connection leak.
- Profile SQL và query plan.
- Tối ưu index, batch query, caching hoặc concurrency policy khi phù hợp.
- Đo pool wait, DB latency, error rate và request p99.

Cả hai có thể cần làm, nhưng nên chọn thứ tự theo **hiệu quả dự kiến, rủi ro và critical path**.

### 23.4. Một thí nghiệm giả định có kiểm soát

Giả sử sau tối ưu decoder:

- Decode từ 65 xuống 35 ms.
- Transform từ 80 xuống 55 ms.
- Các stage khác không đổi trong phép tính đơn giản.

Tổng stage wall dự kiến từ 475 xuống:

\[
40+35+55+110+155+25=420\ \text{ms}.
\]

Tiết kiệm 55 ms, khoảng 11,6% của 475 ms. **Đây là dự báo theo giả định**, không phải p99 giảm 11,6%: concurrency và queueing có thể thay đổi.

Nếu đồng thời tối ưu pool wait từ 110 xuống 30 ms và DB call từ 155 xuống 100 ms, tổng mới khoảng:

\[
40+35+55+30+100+25=285\ \text{ms}.
\]

Nhưng các cải thiện có thể tương tác; không được cộng cứng phần trăm từ nhiều phép đo riêng.

### 23.5. Kết luận của case study

Không có lựa chọn duy nhất “GC” hay “CPU” hay “I/O”. Một request có thể có nhiều nút thắt. DOP/DOD chỉ nên được áp dụng như **giả thuyết tối ưu có đo trước/sau**, cùng với điều tra dependency, queueing và GC; tất cả thay đổi phải giữ **hợp đồng dữ liệu**.

## 24. Những sai lầm thường gặp khi chẩn đoán CPU, wait và GC

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng `currentTimeMillis` để benchmark duration nhỏ | Clock có thể bị điều chỉnh; độ phân giải không phù hợp | Dùng `nanoTime` cho elapsed diff |
| Coi `nanoTime()` là Unix timestamp | Log sai thời điểm | Tách monotonic duration và wall timestamp |
| Coi elapsed 200 ms là CPU 200 ms | Tối ưu sai bottleneck | Đo thread/process CPU và waits |
| Coi `elapsed − CPU` là DB wait | Gộp sleep, lock, scheduler, throttling | Instrument các loại chờ |
| Cộng CPU của nhiều thread và so với request elapsed | “CPU vượt wall” bị hiểu là bug | Ghi phạm vi multi-core/parallel |
| Cộng mọi child span durations | Double-count các nhánh song song | Tính critical path/union intervals |
| Cộng GC pause thêm vào elapsed đã đo | Double-count một phần độ trễ | Căn timeline GC với request |
| Coi GC cycle elapsed là STW pause | Tuyên bố request dừng quá lâu | Xem GC pause events/phases |
| Coi GC count tăng là memory leak | Nhầm allocation rate với retained objects | Xem live set/heap trend/profiler |
| Coi `GC MXBean time` là “GC của request” | Gán sai nguồn CPU/latency | Diễn giải là JVM-level delta |
| Coi CPU% một core = CPU% toàn host | So sánh metric khác mẫu số | Ghi core/quota/host |
| Bỏ qua CPU throttling cgroup | Nhầm scheduler wait thành network wait | Đo throttling, quota/run queue |
| Chỉ nhìn `Thread.State.RUNNABLE` | Tưởng thread chắc chắn đang chạy CPU | Dùng CPU profiler và OS sampling |
| Chỉ lấy một thread dump | Kết luận quá mức từ snapshot | Nhiều samples/JFR/trace correlation |
| Thêm worker khi DB pool đã nghẽn | Queue và contention tăng | Đo pool acquire, dependency capacity |
| Tăng heap ngay khi GC nhiều | Che allocation/leak hoặc OOM ngoài heap | Profile allocation/live set |
| Bỏ lock để “giảm thời gian chờ” | Data races, partial commit | Bảo vệ bất biến/ownership |
| Đo JFR trong giờ khác với spike | Không có correlation | Cùng time window và load |
| Lấy p99 của một đoạn rồi cộng p99 các đoạn | Percentiles không cộng tuyến tính | Đo end-to-end distribution |
| Dùng CPU microbenchmark quyết định p99 HTTP | Bỏ qua I/O/queue/GC | Load test end-to-end |
| Đo một lần không warm-up | JIT/GC/scheduling nhiễu | JMH/multiple runs |
| Chạy bản “nhanh” bỏ validation | Tốc độ tăng do làm thiếu việc | Golden/contract tests trước |
| Kết luận SIMD từ một vòng `for` primitive | JVM không bảo đảm auto-vectorize | Profile/đo trên JDK/CPU đích |
| Giảm allocation nhưng tăng tail do lock | Tối ưu sai tiêu chí | Đo CPU, GC, p99 và contention |
| Log raw payload để tìm request chậm | Lộ dữ liệu, thêm overhead | Redacted traces và sampling |
| Bật quá nhiều events/profilers | Đo lường làm thay đổi hệ thống | Benchmark instrumentation overhead |
| Chọn sample chỉ từ requests thành công | Survivorship bias | Ghi errors/timeouts/cancelled |
| Đặt một ngưỡng GC% cho mọi collector | So sai JVM/workload | Theo JDK, GC, SLA và pauses |
| Không kiểm tra DB query plan | Tối ưu cache trong khi SQL chậm | Trace→DB metrics→EXPLAIN/profile |
| Chỉ xem p50 | Bỏ qua outlier/GC pauses | Xem p95/p99/max, error rate |
| Thay đổi nhiều thứ cùng lúc | Không biết cái gì tạo cải thiện | Thí nghiệm có kiểm soát, rollback |

### 24.1. Tín hiệu cảnh báo về số liệu không đáng tin

Tạm dừng suy luận khi gặp các dấu hiệu:

- Thời gian được ghi ở đơn vị giây nhưng dashboard đặt nhãn milliseconds.
- Một metric có nhãn CPU% mà không biết mẫu số quota/host.
- Một request span “500 ms” nhưng tổng child spans 2 giây mà không xét chồng lấn.
- Không có request count/sampling rate khi xem p99.
- GC log và trace từ các máy có clock skew không được xử lý.
- Một JVM mới deploy chưa warm-up nhưng so trực tiếp với JVM đã chạy nhiều giờ.
- Chênh lệch trước/sau nhỏ hơn noise giữa các lần chạy.
- CPU process cao do một nhiệm vụ nền khác nhưng lại quy cho endpoint.
- Số GC count/time tăng **trên toàn JVM** được gán cho một request duy nhất.

**Sửa chất lượng đo trước khi sửa chương trình.** Một quyết định đúng dựa trên số đo sai vẫn có thể gây regression.

## 25. Bài tập thực hành

### Bài 1 — phân biệt hai đồng hồ

Một method mất 250 ms theo `nanoTime` nhưng `ThreadMXBean` của thread hiện tại chỉ tăng 18 ms.

**Yêu cầu:** có thể kết luận 232 ms là DB wait không? Nêu ít nhất bốn khả năng khác nhau.

**Gợi ý:** sleep, lock/park, queue/scheduler, CPU throttling; nếu có I/O cũng cần trace để quy định.

### Bài 2 — thread CPU lớn hơn elapsed

Bốn worker chạy đồng thời trong 100 ms, mỗi worker dùng 90 ms CPU.

**Yêu cầu:** tính tổng CPU và giải thích vì sao lớn hơn elapsed.

**Gợi ý:** 360 CPU-ms trên nhiều cores, elapsed khoảng 100 ms.

### Bài 3 — cộng spans sai

Request fan-out sang A=100 ms và B=150 ms đồng thời, merge=10 ms.

**Yêu cầu:** tìm elapsed lý tưởng; giải thích tại sao không phải 260 ms.

**Gợi ý:** khoảng 160 ms; critical path đi qua B.

### Bài 4 — GC pause vs cycle

GC cycle elapsed=800 ms, trong đó các pha dừng ứng dụng có tổng khoảng 12 ms.

**Yêu cầu:** có thể nói request bị dừng 800 ms không? Phải đo thêm gì nếu p99 tăng?

**Gợi ý:** không; xem pause timestamps và correlation với request.

### Bài 5 — GC trong khoảng đo

Một request chờ network 120 ms trong lúc JVM có một GC pause 20 ms.

**Yêu cầu:** có được cộng thành request=140 ms không? Nêu hai timeline khác nhau.

**Gợi ý:** pause có thể nằm hoàn toàn trong network wait, hoặc kéo dài xử lý sau khi response bytes về.

### Bài 6 — CPU quota

Trong 10 giây, container dùng 18 CPU-seconds và quota tương đương 2 cores.

**Yêu cầu:** tính cores đã dùng trung bình và tỷ lệ xấp xỉ trên quota. Nếu host 16 cores, tỷ lệ trên toàn host là bao nhiêu?

**Gợi ý:** 1,8 cores; khoảng 90% quota và 11,25% host capacity theo mô hình đơn giản.

### Bài 7 — nhận diện CPU-bound

Một service có 75% on-CPU samples tại JSON parsing và hash aggregation, p95 cao khi data size tăng. GC pauses nhỏ, DB latency ổn định.

**Yêu cầu:** đặt giả thuyết cải thiện, chỉ ra cách đo và những sai khác tính đúng có thể xảy ra khi selective decoding/batch.

**Gợi ý:** profile allocation/cpu, cùng schema/filter/aggregation, đo bytes/op, cpu/op, p95 và GC.

### Bài 8 — nhận diện pool wait

Một span JDBC 190 ms, trong đó acquire pool 130 ms, execute/fetch 60 ms.

**Yêu cầu:** tối ưu SQL để 60→20 ms thì elapsed nhỏ nhất trong mô hình tuần tự còn bao nhiêu nếu pool wait không đổi? Nên điều tra pool wait ra sao?

**Gợi ý:** 150 ms; xem long transactions, active connections, leak, queue và capacity.

### Bài 9 — GC count không phải leak

Sau khi traffic tăng gấp ba, GC count/min tăng gấp đôi nhưng live heap sau GC giữ ổn định.

**Yêu cầu:** có đủ bằng chứng memory leak không? Vì sao?

**Gợi ý:** không; throughput/allocation rate tăng có thể giải thích GC nhiều hơn.

### Bài 10 — heap và RSS

JVM heap used=700 MB, container RSS=1,6 GB.

**Yêu cầu:** nêu ít nhất năm thành phần ngoài heap có thể góp vào RSS và những công cụ cần xem.

**Gợi ý:** direct buffers, thread stacks, metaspace, code cache/JIT, native allocations, mapped pages.

### Bài 11 — Java Thread.State

Một thread đang `RUNNABLE` trong thread dump.

**Yêu cầu:** có thể kết luận thread đó vừa dùng 100% CPU trong phút qua không? Cần dùng công cụ nào?

**Gợi ý:** không; JFR/on-CPU profile/OS scheduler metrics theo thời gian.

### Bài 12 — JFR sampling

CPU JFR profile ghi nhiều samples ở `transformEvent`.

**Yêu cầu:** giải thích self vs inclusive time và vì sao không suy “một sample = 1 ms CPU” cho mọi cấu hình.

**Gợi ý:** sampling có rate/overhead, stack depth, inlining; cần xem event settings.

### Bài 13 — GC MXBean

Trước request, `collectionCount=300` và `collectionTime=4500 ms`; sau request, hai số là 302 và 4535 ms.

**Yêu cầu:** delta là bao nhiêu? Có thể gán trực tiếp 35 ms GC này cho request không?

**Gợi ý:** 2 collections, 35 ms theo metric; đó là JVM-wide interval, không phải attribution.

### Bài 14 — CPU throttling

Một endpoint có thread CPU=20 ms, elapsed=150 ms, cgroup throttling tăng rất mạnh ở peak.

**Yêu cầu:** nêu điều tra tiếp theo; tại sao không mặc định 130 ms là remote I/O?

**Gợi ý:** runnable nhưng không có CPU do quota, xem scheduler/run queue và dependency spans.

### Bài 15 — queue tăng

Producer đến 1.000 jobs/s, hệ thống chỉ hoàn tất 900 jobs/s.

**Yêu cầu:** backlog tăng bao nhiêu sau 60 giây nếu không drop/backpressure? Tăng worker có luôn giải quyết không?

**Gợi ý:** 6.000 jobs; không nếu CPU/DB đã bão hòa.

### Bài 16 — Little's Law

Hệ thống ổn định xử lý 800 req/s, trung bình 160 req đang chờ/được xử lý.

**Yêu cầu:** tính mean response time. Có suy p99 được không?

**Gợi ý:** 200 ms; không biết p99 nếu chỉ có trung bình.

### Bài 17 — Amdahl

Request 200 ms, trong đó transform CPU 30 ms, phần khác 170 ms. Transform được tăng tốc ba lần.

**Yêu cầu:** tổng mới, tỷ lệ giảm latency và speedup tổng.

**Gợi ý:** 180 ms; giảm 10%, speedup 1,111× trong mô hình.

### Bài 18 — p99 không cộng tuyến tính

Stage A p99=50 ms, stage B p99=70 ms.

**Yêu cầu:** có được tuyên bố request p99=120 ms không? Tại sao?

**Gợi ý:** không; tương quan giữa hai phân phối và concurrency quyết định tail tổng.

### Bài 19 — benchmark không cùng công việc

Bản AoS kiểm tra overflow, version và null; bản SoA bỏ qua chúng rồi nhanh hơn.

**Yêu cầu:** phép so có hợp lệ không? Thiết kế correctness gate.

**Gợi ý:** phải có cùng golden outputs, error semantics, snapshot/ownership, concurrency contract trước khi đo.

### Bài 20 — SIMD không cứu DB-bound

Request 250 ms, CPU transform 5 ms, còn lại chủ yếu DB/queue. SIMD làm transform nhanh hơn năm lần.

**Yêu cầu:** latency tối thiểu theo mô hình tuần tự còn bao nhiêu? Phần trăm cải thiện?

**Gợi ý:** CPU còn 1 ms, tổng 246 ms; giảm 1,6%.

### Bài 21 — allocation churn

Một pipeline mỗi record tạo ba DTO tạm; JFR allocation samples tập trung ở mapper, GC pause tăng khi tải cao.

**Yêu cầu:** đề xuất hai thay đổi DOP/DOD, test tính đúng và metrics theo dõi.

**Gợi ý:** typed projection hoặc batch primitives; so schema/validation/identity, allocation/op, GC, CPU và p99.

### Bài 22 — đọc kết quả demo Java

Demo `RuntimeTimeDemo` cho `sleep` elapsed khoảng 100 ms nhưng thread CPU gần 0.

**Yêu cầu:** tại sao với đoạn code này biết nguyên nhân là sleep, nhưng với một API production không thể suy từ chênh lệch hai đồng hồ?

**Gợi ý:** demo biết implementation; production còn lock/I/O/scheduling/async.

### Bài 23 — bảo mật profiling

Một recording JFR chứa stack traces, đường dẫn file và tên thread. Đội định gửi ra nhóm công khai.

**Yêu cầu:** đề xuất quy trình kiểm tra, tối giản dữ liệu và phân quyền trước khi chia sẻ.

**Gợi ý:** record ở phạm vi tối thiểu, kiểm tra sensitive fields, lưu nơi được phép.

### Bài 24 — phối hợp nhiều thread

Thread A gửi tác vụ CPU nặng sang thread pool B rồi gọi `join`. Chỉ đo `ThreadMXBean` của A.

**Yêu cầu:** số CPU đó đã bao gồm B chưa? Thiết kế phép đo đúng phạm vi.

**Gợi ý:** chưa; dùng process-wide profiling hoặc CPU của worker/task.

### Bài 25 — case study tổng hợp

Service có p99=600 ms, trên một request tiêu biểu:

```text
queue:       40 ms
decode:      65 ms
transform:   80 ms
pool wait:  110 ms
DB call:   155 ms
serialize:  25 ms
```

**Yêu cầu:** tính tổng stage wall của request đó; nếu giảm decode 30 ms và transform 25 ms, dự báo tổng mới là bao nhiêu khi các stage khác không đổi? Có kết luận p99 mới không?

**Gợi ý:** 475 ms → 420 ms; p99 phải được đo trên phân phối request sau thay đổi.

### Bài 26 — phản biện một đề xuất

Đội muốn tăng heap từ 1 GiB lên 4 GiB chỉ vì một biểu đồ GC count tăng.

**Yêu cầu:** liệt kê những số liệu cần trước khi thay heap và các rủi ro trong container có memory limit.

**Gợi ý:** allocation, live set, pauses, RSS, collector, cgroup OOM, latency, throughput.

### Bài 27 — thử nghiệm tối ưu SoA

Một cuộc thử cho thấy CPU time/op giảm 25%, GC pauses gần như không đổi, p99 tăng 10%.

**Yêu cầu:** có nên triển khai ngay không? Nêu các giả thuyết khiến p99 xấu đi.

**Gợi ý:** lock contention, queueing, conversion cost, memory pressure, output creation, workload skew hoặc sampling noise.

### Bài 28 — tránh coordinated omission

Load test closed-loop phát 100 request đồng thời, request chậm khiến rate gửi giảm.

**Yêu cầu:** vì sao phép thử có thể đánh giá thấp latency dưới arrival-rate cố định? Đề xuất cách đo khác.

**Gợi ý:** giữ mô hình gửi tải đúng user behavior/SLO, có thể dùng open-loop fixed-rate và theo dõi missed deadlines.

## 26. Checklist chẩn đoán và kiểm chứng hiệu năng

### 26.1. Hợp đồng phép đo

- [ ] Đã định nghĩa rõ vấn đề: endpoint/job, latency SLO, throughput, error rate.
- [ ] Đã phân biệt **wall elapsed, thread CPU, process CPU, off-CPU, GC pause**.
- [ ] Mỗi metric có đơn vị và phạm vi: thread/process/container/host/request.
- [ ] Đã phân biệt cumulative counter, gauge, histogram và events.
- [ ] Đã ghi time window và correlation IDs/timestamps phù hợp.
- [ ] Không cộng child spans chồng lấn hoặc p99 của từng stage.
- [ ] Không gọi `elapsed - CPU` là thời gian I/O nếu chưa chứng minh.

### 26.2. Nguồn bằng chứng

- [ ] Có stage timings cho queue, parse, compute, pool, DB, serialize.
- [ ] Có CPU process/container và core quota/throttling nếu chạy trong container.
- [ ] Có allocation rate, heap occupancy, GC pause distribution/GC logs khi cần.
- [ ] Có JFR/on-CPU profiles cho các điểm CPU nóng.
- [ ] Có JFR wait/monitor/thread dump khi nghi lock/park.
- [ ] Có dependency/DB metrics khi nghi I/O.
- [ ] Có queue depth/age và số worker/connection/in-flight.
- [ ] Có data size/distribution và phiên bản JDK/collector/flags.

### 26.3. Kiểm tra giả thuyết

- [ ] Đã xác định ít nhất một critical path và giả thuyết có thể bác bỏ.
- [ ] Đã loại trừ nguyên nhân cạnh tranh như GC, DB, CPU quota hoặc deployment.
- [ ] Đã xác định thay đổi dự kiến tác động stage nào, không tối ưu vô mục đích.
- [ ] Với SoA/ECS/SIMD/batch, đã có golden/reference tests và invariant.
- [ ] Đã kiểm tra null, overflow, ordering, snapshot, version và concurrency semantics.
- [ ] Đã giữ workload/validation/input tương đương giữa before/after.
- [ ] Đã đo cả build/conversion, CPU, memory, GC, throughput và p99 khi phù hợp.
- [ ] Đã xem noise/confidence và sample count đủ để kết luận.
- [ ] Đã đánh giá overhead của profiling/instrumentation.

### 26.4. Vận hành

- [ ] Recording/log không chứa hoặc làm lộ dữ liệu nhạy cảm ngoài chính sách.
- [ ] Có giới hạn CPU/heap/disk cho profiling và logs.
- [ ] Có dashboard đo tiếp sau rollout và tiêu chí dừng khi regression.
- [ ] Có rollback/feature flag hoặc phương án khôi phục phù hợp.
- [ ] Có báo cáo ghi rõ kết luận, chứng cứ, điều kiện và giới hạn.

## 27. Bảng thuật ngữ tóm tắt

| Thuật ngữ | Diễn giải ngắn |
|---|---|
| **Elapsed/wall time** | Khoảng thời gian thực giữa đầu/cuối thao tác |
| **On-CPU time** | Khoảng thực thi trên CPU theo nguồn đo |
| **Off-CPU time** | Khoảng không chạy CPU; nhiều nguyên nhân |
| **Thread CPU time** | CPU tích lũy cho một thread |
| **Process CPU time** | Tổng CPU process (nhiều thread/cores) |
| **CPU utilization** | Tỷ lệ CPU dùng theo một mẫu số năng lực xác định |
| **CPU throttling** | Bị giới hạn CPU vì quota/scheduler policy |
| **GC pause** | Khoảng dừng application threads theo collector event |
| **GC cycle elapsed** | Thời gian một chu kỳ GC, có thể gồm pha concurrent |
| **Allocation rate** | Bytes được cấp phát mỗi đơn vị thời gian |
| **Live set** | Những object vẫn được giữ sống ở một thời điểm/pha GC |
| **Heap occupancy** | Bộ nhớ heap đang dùng |
| **Safepoint** | Điểm JVM phối hợp threads cho một số runtime operations |
| **CPU profile** | Lấy mẫu nơi CPU đang thực thi |
| **Off-CPU profile** | Lấy mẫu/đo nơi thread không chạy CPU |
| **JFR** | Java Flight Recorder, ghi JVM events |
| **JMC** | Java Mission Control, giao diện phân tích JFR |
| **Thread dump** | Ảnh chụp stack/trạng thái threads một thời điểm |
| **Trace span** | Khoảng thời gian một operation trong trace |
| **Critical path** | Chuỗi phụ thuộc quyết định elapsed kết quả |
| **Queue wait** | Thời gian công việc chờ được phục vụ |
| **Backpressure** | Điều tiết nguồn khi downstream không theo kịp |
| **p95/p99 latency** | Percentile của phân phối độ trễ được quan sát |
| **Amdahl's Law** | Cận cải thiện khi chỉ tối ưu một phần chương trình |
| **Little's Law** | Quan hệ \(L=\lambda W\) trong điều kiện ổn định phù hợp |
| **JMH** | Java Microbenchmark Harness |
| **AoS/SoA** | Hai cách bố trí record và các cột primitive |
| **ECS** | Entity–Component–System, phân tách entity/component/system |
| **SIMD** | Một lệnh xử lý nhiều phần tử dữ liệu trong các lane |

## 28. Ghi nhớ

- **Elapsed không phải CPU**. Một request chậm có thể do tính toán, network, lock, queue, scheduler hoặc CPU throttling.
- **Off-CPU không tự là I/O**. Cần instrument cụ thể để phân biệt pool wait, thread park, socket read và thời gian không được scheduled.
- **Tổng CPU của nhiều thread có thể vượt wall elapsed** vì chạy song song trên nhiều cores.
- **GC collection time/cycle elapsed không tự là GC pause**. Xem events/phases thực và tương quan với critical path.
- **GC nhiều chưa đủ chứng minh leak**. Cần allocation rate, live set, heap trend và retention analysis.
- **JFR, GC logs, thread dumps và OS/container metrics bổ sung cho nhau**, không nguồn nào tự giải thích toàn hệ thống.
- **Percentiles và các span chồng lấn không cộng tuyến tính**. Đo end-to-end p95/p99 và critical path thực.
- **CPU% cần mẫu số**: host, container quota, process hoặc số cores.
- **Tối ưu theo nút thắt đã đo**. DOP/DOD với SoA, ECS, batch, selective decoding và SIMD hữu ích khi tác động CPU/allocation/locality đáng kể mà vẫn giữ hợp đồng.
- **Correctness là điều kiện đầu tiên**. Một implementation nhanh nhưng sai ID, overflow, state/snapshot hoặc kết quả số không phải một cải thiện.
- **Benchmark phải cùng nhiệm vụ và cùng điều kiện**; báo latency distribution, throughput, CPU, GC, memory và nhiễu.
- **Đặt ngưỡng chấp nhận và rollback**, đo lại sau triển khai vì workload production có thể thay đổi.

Khi chẩn đoán hiệu năng của hệ thống lập trình định hướng dữ liệu, hãy bắt đầu từ **“thời gian thực sự đi đâu, đo ở phạm vi nào và có nằm trên critical path hay không?”**, chứ không bắt đầu từ **“nên thay cấu trúc mảng hay tăng heap?”**. Việc tách đúng thời gian CPU, thời gian chờ và hoạt động thu gom rác sẽ giúp bạn chọn tối ưu phù hợp — từ truy vấn/chờ tài nguyên, kiểm soát concurrency đến bố cục bộ nhớ và xử lý theo lô — rồi **xác minh hiệu quả mà không đánh đổi tính đúng của dữ liệu**.
