# Phối hợp thread dump, JFR và unified logging để tìm nút thắt

> **Chương:** Công cụ và quan sát runtime · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Bài học xây dựng một **quy trình điều tra sự cố hiệu năng trên JVM đang chạy** bằng ba nguồn dữ liệu bổ trợ nhau: **thread dump** để thấy thread đang ở đâu, **Java Flight Recorder (JFR)** để xem các sự kiện diễn ra trong một khoảng thời gian, và **JVM Unified Logging (`-Xlog`)** để xác định GC, safepoint, class loading hoặc hoạt động nội bộ. Cách làm áp dụng trên **JDK 24–27** và đặc biệt lưu ý virtual threads, do **JEP 491** thay đổi cách `synchronized` tương tác với carrier threads từ JDK 24. Nội dung ưu tiên các công cụ còn được duy trì và cách tránh kết luận sai từ một lần chụp.

## 1. Vì sao phải phối hợp ba nguồn dữ liệu?

Khi API p99 latency tăng, CPU đạt 100% hoặc hàng nghìn request không hoàn thành, ba câu hỏi cần bằng chứng **khác nhau**:

1. **Đang mắc ở đâu?** Thread dump hiển thị stack traces, thread state, lock/monitor và tên thread **tại thời điểm thu thập**. Đó là ảnh chụp, chưa phải lịch sử.
2. **Đã mất bao lâu và thường xuyên ra sao?** JFR ghi các **sự kiện có timestamp/duration**, mẫu CPU và các hoạt động như monitor contention, I/O, GC, thread parking — tùy cấu hình ghi.
3. **JVM đang làm gì trong khoảng đó?** `-Xlog` ghi các pha GC, safepoint, hoạt động class/threads/compilation và các quyết định runtime theo **tags và levels**.

| Nguồn | Thế mạnh | Không thể tự kết luận | Chi phí chính |
| --- | --- | --- | --- |
| **`jcmd Thread.print`** | Nhìn platform threads, mounted virtual threads, stack/locks nhanh | Không cho biết **mọi** virtual threads đã unmount; một stack `RUNNABLE` không chứng minh đang dùng CPU | Phụ thuộc số threads/lock info; có thể ảnh hưởng ứng dụng |
| **`jcmd Thread.dump_to_file`** | Danh sách platform **và virtual threads**, JSON để phân tích, phù hợp hệ thống nhiều virtual threads | **Không phải snapshot đồng nhất/stop-the-world**, không tự deadlock detection, thiếu một số thông tin VM truyền thống | Dump lớn theo thread count, I/O/metadata |
| **JFR** | Phân phối sự kiện theo thời gian, CPU samples, monitor/park/I/O/GC và virtual-thread events | Events bị tắt/threshold cao **không có nghĩa hoạt động không xảy ra**; sample không phải phép đo CPU tuyệt đối | Buffer/disk/CPU overhead tùy settings |
| **Unified Logging** | JVM lifecycle, GC/safepoint, tags, timestamps, GC IDs, nguyên nhân VM | Không có business request context hoặc mọi Java stack | I/O, log volume, CPU; `debug/trace` có thể đắt |
| **Ứng dụng/OS metrics** | Request throughput/error/p99, process CPU, cgroup memory, I/O, DB waits | Không tự chỉ ra stack Java/VM phase gây chậm | Phụ thuộc instrumentation và hệ thống đo |

**Mô hình chẩn đoán:** **triệu chứng ứng dụng** → **khoảng thời gian cụ thể** → **thread state/stack** → **JFR event liên quan** → **JVM log/OS metrics xác nhận hoặc bác bỏ giả thuyết**.

```mermaid
flowchart TD
    A["p99 cao / CPU cao / throughput giảm"] --> B["Chọn PID, JDK build và cửa sổ sự cố"]
    B --> C["Thread dump: thread nào, stack nào, trạng thái nào?"]
    B --> D["JFR: CPU sample, monitor, park, I/O, GC timeline"]
    B --> E["Unified log: GC, safepoint, runtime events"]
    C --> F["Ghép timestamp, thread ID, GC ID, stack và ứng dụng"]
    D --> F
    E --> F
    F --> G{"Giả thuyết được nhiều nguồn hỗ trợ?"}
    G -- "Có" --> H["Sửa nguyên nhân, A/B và xác nhận SLO"]
    G -- "Chưa" --> I["Mở rộng cửa sổ / bật thêm events đúng mục tiêu"]
```

**Tránh** tối ưu dựa trên một dòng `BLOCKED`, một ảnh flame graph hoặc một `Pause Young`. Ba nguồn cùng kể một câu chuyện thống nhất mới đủ căn cứ triển khai thay đổi.

Nguồn: [Oracle JDK 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html), [Oracle JDK 27 — jcmd](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [Oracle JDK 27 — java/-Xlog](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 2. Điều kiện trước khi thu thập: đúng PID, JDK, clock và quyền

### 2.1. Xác định tiến trình JVM thật

```bash
java -version
jcmd -l

# Sau khi chọn PID của service thật (thay <PID> bằng số):
jcmd <PID> VM.version
jcmd <PID> VM.command_line
jcmd <PID> VM.flags -all
jcmd <PID> GC.heap_info
```

`jcmd` phải kết nối tới JVM **trên cùng máy**, với **effective user/group thích hợp**; attach có thể bị hạn chế bởi container namespaces, OS ACL hoặc cấu hình JVM. Nếu JVM đích là container, `jcmd -l` chạy từ host **không chắc** thấy nó; thực hiện chẩn đoán **trong đúng container/namespace** hoặc theo công cụ được phê duyệt.

Lưu tối thiểu: **PID, process start time, JDK version/vendor/build, `java.home`, OS/arch, GC, heap limits, CPU quota, JVM flags, ứng dụng commit và deployment ID**. PID có thể được **tái sử dụng** sau restart; không dùng PID làm định danh duy nhất trên dashboard lịch sử.

```text
Investigation ID: case-2026-11-29-001
JVM:              JDK 25.0.x / vendor / linux-amd64
Process:          PID 12345 / started at 2026-11-29T09:00:00+07:00
Service:          orders-api / deployment sha-...
Window:           2026-11-29T09:25:00+07:00 -> 09:30:00+07:00
Symptom:          HTTP p99 tăng 40ms -> 900ms (số minh họa)
Workload:         1000 rps target; actual completed rps + error rate
Evidence:         three dumps, JFR window, VM logs, CPU/cgroup/DB metrics
```

Thông tin trên **hoàn toàn là mẫu**, không phải kết quả điều tra một hệ thống cụ thể.

### 2.2. Đồng bộ thời gian để ghép nhiều nguồn

- **JFR**: events có timestamp và duration; có thể export JSON qua `jfr print --json`.
- **Unified Logging**: nên bật cả `time` (wall clock) và `uptime` (khoảng thời gian sau khởi động JVM), cùng `pid`/`level`/`tags`.
- **Thread dump**: ghi rõ **wall time của mỗi lần lấy dump**. Trên JDK 27, `Thread.dump_to_file` còn ghi timestamp của từng thread.
- **Application logs/traces**: dùng timestamp có timezone rõ, UTC hoặc offset, cộng request/trace IDs.
- **CPU, container, DB, network**: xác nhận các metrics dùng cùng timezone và window/bucket.

Không so dòng `[45.200s]` trong GC log với `14:25:32.741` trong JFR mà chưa chuyển chúng về **một timeline của cùng process**. Trên JVM đã restart, `uptime` đặt lại 0, nên phải phân tách theo process start time.

**Lưu ý riêng JDK 24:** virtual threads đã có từ Java 21 (JEP 444), nhưng **JDK 24 (JEP 491)** đã thay đổi cơ chế pinning dưới `synchronized`; các quy tắc debug cũ trước JDK 24 không được tái sử dụng nguyên trạng.

## 3. Thread dump: chọn đúng hai loại công cụ

### 3.1. HotSpot dump truyền thống: `Thread.print`

```text
jcmd <PID> Thread.print
jcmd <PID> Thread.print -l
jcmd <PID> Thread.print -e -l
```

`Thread.print` giúp xem **platform threads** và các **virtual threads đang mounted**. Tùy tùy chọn, nó hiển thị:

- Tên thread, Java thread ID, OS/native ID, priority và trạng thái.
- Java stack traces, native/VM stack annotations trong một số trường hợp.
- `-l`: thông tin các `java.util.concurrent` locks được hỗ trợ.
- `-e`: thêm extended thread information.
- Một số dấu `locked` / `waiting to lock`, monitor owner hoặc trình tự stack để tìm contention.

**Hạn chế quan trọng:** `Thread.print` **không liệt kê toàn bộ virtual threads unmounted/parked**. Nó là HotSpot dump mang chi phí và semantics khác loại dump dưới đây. Nếu thread pool logic có hàng trăm nghìn virtual threads đang chờ socket, **không thể lấy `Thread.print` làm danh sách đầy đủ**.

### 3.2. Dump hiện đại gồm virtual threads: `Thread.dump_to_file`

Tài liệu lệnh **JDK 27**:

```text
jcmd <PID> Thread.dump_to_file -format=json /var/tmp/threads-01.json
jcmd <PID> Thread.dump_to_file -format=plain /var/tmp/threads-02.txt

# Nếu cần ghi đè file đã có, phải cho phép rõ ràng:
jcmd <PID> Thread.dump_to_file -overwrite -format=json /var/tmp/threads-current.json
```

**Hai giá trị hợp lệ theo `jcmd` JDK 27 là `plain` hoặc `json`**; mặc định `plain`. Một số trang hướng dẫn virtual threads viết `-format=text`, nhưng khi tự động hóa nên ưu tiên **`jcmd <PID> help Thread.dump_to_file` của JVM đích** và dùng **`json`** để tránh khác biệt về nhãn format giữa tài liệu; không cố áp `text` nếu CLI cụ thể chỉ nhận `plain`.

Điểm khác biệt mà [Oracle JDK 27 Virtual Threads Guide](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) nhấn mạnh:

- Dump **không dừng toàn JVM**, **không phải một snapshot nhất quán của tất cả thread cùng một thời điểm**.
- Có **timestamp của mỗi thread**, Java stack, state và một số thông tin `java.util.concurrent` locks.
- **Không tự phát hiện deadlock** và không chứa object addresses, JNI stats, heap stats như HotSpot traditional dump.
- Ghi ra file trên **filesystem của tiến trình JVM đích**, nơi JVM có quyền ghi. Đường dẫn phải được quản lý theo chính sách của hệ thống.

**Trường hợp cần JSON:** dùng công cụ thống kê số lượng virtual threads theo top Java stack, state hoặc request labels; JSON lý tưởng hơn parse các định dạng text bằng regex cố định. Cần kiểm tra schema JSON theo JDK thực dùng, không tự giả định các keys/độ sâu stack bất biến giữa release.

### 3.3. Lấy nhiều dump thay vì một

Với lỗi “ứng dụng đứng”, lấy **3–5 thread dumps cách nhau vài giây** trong cùng cửa sổ sự cố (tùy số threads và overhead), kèm **JFR** và **VM logs**.

```text
T1: 09:25:01 — threads-01.json
T2: 09:25:06 — threads-02.json
T3: 09:25:11 — threads-03.json
JFR: 09:23:00 -> 09:28:00
VM log: cùng cửa sổ 09:23 -> 09:28
```

Với một thread `RUNNABLE` ở cùng Java method trong cả 3 dumps, đó là dấu hiệu **đáng điều tra CPU loop**, chưa phải chứng minh. Xem tiếp JFR `ExecutionSample`/`ThreadCPULoad` hoặc OS CPU counters. Một thread ở `WAITING` trong 3 lần có thể đang hoạt động hoàn toàn bình thường nếu đang chờ queue không có công việc.

### 3.4. Không coi thread state là nguyên nhân

| State hoặc stack | Giả thuyết có thể | Cần dữ liệu gì để xác minh? |
| --- | --- | --- |
| `RUNNABLE` + cùng Java frame | CPU hot loop, spin, JIT work; cũng có thể native I/O | JFR CPU samples, OS per-thread CPU, profiler |
| `BLOCKED` tại monitor | Lock contention | Lock owner/duration, JFR `JavaMonitorEnter`, số request đồng thời |
| `WAITING` tại `LockSupport.park` | Đợi queue/condition; có thể bình thường | JFR `ThreadPark`, producer/consumer counters, queue depth |
| `TIMED_WAITING` tại `Thread.sleep` | Backoff/idle/timer, không nhất thiết lỗi | Business latency, frequency và stack context |
| `SocketInputStream` hoặc network read | Chờ DB/HTTP downstream | JFR `SocketRead`, connection pool, network/DB metrics |
| Nhiều virtual threads unmounted | Có thể đang chờ I/O đúng thiết kế | Scheduler/pollers + request traces, carrier CPU |
| Một thread giữ monitor lâu | Lock owner có CPU loop hoặc blocking I/O | JFR monitor duration + stack của **owner** và waiters |
| Nhiều `ForkJoinPool` carriers bận | Có thể scheduler quá tải hoặc Java code CPU-bound | JFR samples + `Thread.vthread_scheduler` + CPU quota |

**Không xóa `synchronized` hàng loạt** chỉ vì thấy `BLOCKED`. Cần biết liệu lock contention có thực sự gây vượt SLO, object lock nào đang nóng và liệu thay đổi concurrency có làm sai tính đúng.

## 4. JFR: dữ liệu diễn biến theo thời gian

JFR được tích hợp vào JDK, hỗ trợ thu thập **CPU samples, GC, monitor contention, thread parking, socket/file I/O, allocation** và nhiều runtime events. Không cần bật `-XX:+FlightRecorder` cũ; flag này đã không còn cần thiết từ lâu. Dùng **cấu hình `default.jfc`** cho recording dài, có overhead thấp; **`profile.jfc`** khi cần điều tra ngắn với nhiều events hơn và chi phí cao hơn.

### 4.1. Khởi động JFR ngay cùng ứng dụng

```bash
java \
  -XX:StartFlightRecording=filename=service.jfr,settings=default,dumponexit=true,maxsize=256M \
  -Xlog:gc*=info,safepoint=info:file=service-vm.log:time,uptime,pid,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Đây là **mẫu startup JDK 24–27**, thay `app.jar` và đường dẫn theo deployment thật. `settings=default` phù hợp quan sát dài hơn; khi gặp vấn đề trong test/staging, chuyển `settings=profile` có thể tăng dữ liệu CPU/allocations/I/O.

**Ghi nhớ:** `dumponexit=true` chỉ ghi file khi ứng dụng **thoát theo cơ chế JVM có thể thực hiện**, không bảo đảm thu được file nếu process bị `SIGKILL`, host crash hoặc container bị OOMKilled. Với service chạy lâu, dùng `JFR.dump` **khi sự cố đang xảy ra**, không phụ thuộc duy nhất vào shutdown.

### 4.2. Bật JFR trên JVM đang chạy

```text
jcmd <PID> JFR.check

# Bắt đầu một recording 2 phút, mức profile:
jcmd <PID> JFR.start name=incident settings=profile duration=2m filename=/var/tmp/incident.jfr

# Xem tên/ID và settings của recording:
jcmd <PID> JFR.check verbose=true

# Nếu đã có một recording chạy liên tục:
jcmd <PID> JFR.dump name=incident filename=/var/tmp/incident-snapshot.jfr

# Nếu cần kết thúc một recording còn chạy:
jcmd <PID> JFR.stop name=incident
```

**Không chạy `JFR.stop` sau một recording đã tự hết `duration`** rồi coi lỗi “không thấy recording” là mất dữ liệu. Với một recording đã được đặt `filename`, JFR ghi file khi recording kết thúc bình thường. `JFR.dump` **không kết thúc** recording và đặc biệt hữu ích khi cần cứu dữ liệu sự cố đang diễn ra.

Nếu muốn để sẵn buffer lịch sử, có thể chọn `JFR.start name=continuous settings=default maxage=1h maxsize=256M`, sau đó dump khi có cảnh báo, với điều kiện đã đánh giá I/O/disk quota. Đặt `maxage/maxsize` giúp **giới hạn retention**, không phải cơ chế bảo vệ dữ liệu nhạy cảm.

### 4.3. Đọc file `.jfr` bằng công cụ đi kèm JDK

```text
jfr summary incident.jfr

# Chỉ hiện một số nhóm event liên quan đến giả thuyết:
jfr print --events jdk.ExecutionSample,jdk.ThreadCPULoad incident.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.ThreadPark incident.jfr
jfr print --events jdk.SocketRead,jdk.FileRead incident.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause incident.jfr

# Tăng số stack frames hiển thị và xuất JSON:
jfr print --json --stack-depth 64 --events jdk.JavaMonitorEnter incident.jfr

# Các "views" thống kê đã được hỗ trợ trên JDK mới:
jfr view types incident.jfr
jfr view all-views incident.jfr

# Tra metadata để biết event names và fields có trong recording:
jfr metadata incident.jfr
```

Các event chỉ xuất hiện khi **được bật theo `.jfc`, đạt threshold, workload thực sự tạo ra và recording còn giữ dữ liệu**. Việc không thấy `SocketRead` không có nghĩa service chưa từng thực hiện I/O; recording có thể đặt threshold cao, event bị tắt, buffer quá ngắn hoặc request không chạy vào nhánh đó.

Để duyệt sâu hơn, dùng **JDK Mission Control (JMC)** hoặc các viewer hỗ trợ đúng JFR version. `jfr print` phù hợp kiểm tra nhanh/raw evidence, còn JMC hữu ích xem event distribution, flame graphs, threads và timeline.

Nguồn: [Oracle JDK 27 — jcmd JFR commands](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [Oracle JDK 27 — jfr command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html), [Oracle JDK 27 — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html).

## 5. JFR event nào trả lời câu hỏi gì?

| Nhóm nút thắt | Events nên kiểm tra | Cách đọc đúng |
| --- | --- | --- |
| **CPU hotspot** | `jdk.ExecutionSample`, `jdk.NativeMethodSample` (nếu bật), `jdk.ThreadCPULoad`, `jdk.CPULoad` | Stack samples nhiều chỉ là **tín hiệu thống kê**, đối chiếu OS CPU và tốc độ công việc |
| **Monitor contention** | `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait` | Duration và stack của contender, thông tin monitor; không suy từ count đơn thuần |
| **Thread parking** | `jdk.ThreadPark`, `jdk.ThreadSleep` | Chờ queue, futures, semaphores hoặc timer; thời gian chờ không nhất thiết “CPU wasted” |
| **Socket/file I/O** | `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.FileRead`, `jdk.FileWrite` | Duration + peer/path nếu có; kiểm tra connection pool/downstream |
| **GC pauses** | `jdk.GarbageCollection`, `jdk.GCPhasePause`, `jdk.GCHeapSummary` | `GarbageCollection` là cycle event, **không đồng nghĩa một STW pause** |
| **Allocation pressure** | `jdk.ObjectAllocationSample`, `jdk.AllocationRequiringGC`, TLAB allocation events khi bật | Sampling/truncation không phải số byte cấp phát tuyệt đối của mọi object |
| **Virtual thread pinning** | `jdk.VirtualThreadPinned` | Carrier không được giải phóng trong blocking operation; xác định `pinnedReason`/stack |
| **Virtual thread scheduling** | `jdk.VirtualThreadSubmitFailed`; `VirtualThreadStart/End` khi bật tường minh | Failures gợi ý thiếu tài nguyên; Start/End có overhead nếu nhiều triệu VT |
| **JVM safepoints** | `jdk.SafepointBegin/End` (tùy config), `jdk.GCPhasePause` | Đối chiếu VM `-Xlog:safepoint` để tách nguyên nhân dừng JVM |
| **Container throttling** | JFR container/CPU metrics **nếu có trên build**, OS/cgroup telemetry | CPU quota có thể là nút thắt dù thread đang RUNNABLE |

**Không mặc định mọi event đều có trong `default.jfc` hoặc `profile.jfc`**. Kiểm tra `jcmd <PID> JFR.check verbose=true`, `jfr metadata` và settings trên JDK đích. Với môi trường cần stack sâu hoặc tần suất đo cao, tạo **custom `.jfc` bằng JMC hoặc `jfr configure`** (từ mẫu cung cấp), thay vì bật toàn bộ events indiscriminately.

### 5.1. CPU sample không phải CPU usage của request

Một Java method thường xuyên xuất hiện trong `ExecutionSample` có thể là:

- Hotspot CPU thật cần profiling sâu.
- Hàm được gọi ở nhiều request nhưng đang chạy rất ngắn.
- Bị lấy mẫu trong pha warmup/JIT, khác steady-state.
- Một phần stack gây chi phí native không hiện đầy đủ trong Java stack.

Do đó cần ghép **event thread**, khoảng thời gian, `ThreadCPULoad`, process/system CPU, actual throughput và OS-native profiling nếu cần. Không cộng “thời lượng các stack samples” như thể mỗi sample là một operation duration đo chính xác.

### 5.2. Monitor contention có thể nằm ở ứng dụng khác lời gọi blocking

`JavaMonitorEnter` mô tả thời gian thread phải chờ lock. Nếu stack top tại `synchronized(cache)`, nguyên nhân thật có thể là **lock owner** đang thực hiện I/O hoặc CPU work trong critical section. Dùng thread dump lặp để tìm owner, JFR sự kiện lock duration và request traces; sửa bằng **rút ngắn critical section**, không đơn thuần tăng số threads.

### 5.3. GC và safepoint phải đọc theo semantics collector

- **`jdk.GCPhasePause`** hoặc VM log có **Pause ...** đại diện STW phase tương ứng.
- **Concurrent phases** của ZGC/Shenandoah có thể kéo dài và dùng CPU **nhưng không phải STW pause toàn bộ**.
- `GarbageCollection` / `GC(n)` có thể gom nhiều subphase; không cộng cycle duration và các subphase để tính tổng pause.
- `safepoint` log có thể ghi **thời gian đến safepoint và thời gian ở safepoint**; không quy toàn bộ số đó cho GC nếu lý do là thread dump, deoptimization, class redefinition, v.v.
- Request p99 có thể tăng do **GC CPU cạnh tranh**, OS throttling, locks hoặc downstream I/O ngay cả khi GC STW p99 thấp.

## 6. Unified Logging: đối chiếu GC, safepoint và JVM internals

### 6.1. Cú pháp và cách chọn tags

`-Xlog` là cơ chế logging JVM tiêu chuẩn trên các JDK hiện hành:

```text
-Xlog:[tag-selection]:[output]:[decorators]:[output-options]
```

Ví dụ khi khởi chạy service:

```bash
java \
  -Xlog:gc*=info,safepoint=info:file=service-vm.log:time,uptime,pid,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

- `gc*=info` lấy các tag sets chứa `gc`; dấu `*` quan trọng vì chỉ `gc` không nhất thiết lấy các tag combinations như `gc,heap`.
- `safepoint=info` lấy các thông điệp mang **đúng** tag `safepoint` ở mức info (không có `*`). Nếu cần cả sub-tags, kiểm tra `safepoint*=info` theo tài liệu `-Xlog:help`.
- `file=...` hướng tới log file, `time,uptime,pid,level,tags` cho biết wall clock, uptime, PID, log level và tag list.
- `filecount=5,filesize=20M` là **rotation**; phải thu đủ các file để không mất đầu/cuối sự cố.
- Các mức `info/debug/trace` có mức dữ liệu/overhead khác nhau. Không để `trace` toàn JVM lâu dài.

```text
java -Xlog:help
```

Dùng lệnh này để biết **available tags/levels** trên đúng JDK vendor/build. Các tags trong một bản Java không được giả định giống hệt ở mọi release.

### 6.2. Chọn mức log theo câu hỏi

| Triệu chứng | Gợi ý tags | Điều cần xem |
| --- | --- | --- |
| **Pause GC tăng** | `gc*=info`; điều tra sâu với `gc+phases=debug` nếu hỗ trợ | GC IDs, pause times, allocation/heap occupancy |
| **Safepoint đột biến** | `safepoint=info`; `safepoint*=debug` khi cần | Operation/cause, time to reach, time at safepoint |
| **Class-loading/startup chậm** | `class+load=info`, `class+init=info` nếu hỗ trợ | Class load/init bursts, classloader paths, thời điểm startup |
| **JIT/code cache** | `compilation=info`, `codecache=debug` nếu build hỗ trợ | Compilation backlog, code cache pressure, JIT events |
| **Monitor inflation** | `monitorinflation=debug` khi điều tra | Hot monitors/lock inflation; không tự bằng lock contention duration |
| **OS threads** | `os+thread=info` nếu hỗ trợ | Thread creation/failure context |
| **JFR infrastructure** | `jfr*=info` (cẩn trọng log volume) | Recording/repository/write warnings |
| **Native/FFM diagnostics** | Tags theo `java -Xlog:help` và JFR; native crashes riêng | Không tự coi native logs là Java thread blocking |

Các ví dụ **tag bổ sung** phải được xác nhận bằng `java -Xlog:help`. Nếu JVM từ chối tag/combination, bỏ nó hoặc dùng tag được hỗ trợ trên build, **không** bật `all=trace` làm workaround.

**Tránh cờ legacy** `-XX:+PrintGCDetails`, `-XX:+PrintGCApplicationStoppedTime`, `-Xloggc` như lựa chọn mặc định mới. Chúng đã được thay/ánh xạ bởi `-Xlog` và nhiều cờ bị xóa hoặc deprecated trên các bản JDK gần đây.

### 6.3. Bật logging trong lúc JVM đang chạy

Khi không có quyền restart để thêm `-Xlog`, dùng `jcmd VM.log` **nếu build và quyền attach cho phép**:

```text
jcmd <PID> help VM.log
jcmd <PID> VM.log list

# Ví dụ thay đổi logging tạm trong môi trường test:
jcmd <PID> VM.log output=/var/tmp/diagnostic-vm.log what=gc*=info,safepoint=info decorators=time,uptime,level,tags
```

Cú pháp `VM.log` khác `-Xlog` startup và mỗi output có cấu hình riêng. **Luôn lấy `jcmd <PID> help VM.log`** của JVM đích trước, ghi lại cấu hình cũ và **khôi phục sau điều tra**. Không dùng `VM.log disable` bừa bãi vì có thể vô hiệu logging cảnh báo/lỗi quan trọng của JVM.

Nguồn: [Oracle JDK 27 — java command, Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), [Oracle JDK 27 — jcmd VM.log](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html).

## 7. Timeline: cách ghép thread dump + JFR + unified log

### 7.1. Một ví dụ giả định có ba bằng chứng

Một service xử lý request đột nhiên có p99 tăng trong 20 giây. Dữ liệu dưới đây là **minh họa**, **không phải log đo trên JVM ở bài này**:

```text
APP metrics:
09:25:00.000 +07:00 — p99 850ms, actual rps giảm

THREAD DUMP #1 (09:25:02.000):
"payment-worker-17" WAITING at java.util.concurrent.locks.LockSupport.park
"payment-worker-18" BLOCKED at com.example.PaymentCache.get(PaymentCache.java:82)
"payment-updater" RUNNABLE at com.example.PaymentCache.refresh(PaymentCache.java:119)

JFR events:
09:25:01.820 — JavaMonitorEnter, duration=420ms,
               class=com.example.PaymentCache, contender=payment-worker-18
09:25:01.900 — ThreadPark, duration=600ms,
               eventThread=payment-worker-17
09:25:02.050 — ExecutionSample in PaymentCache.refresh

UNIFIED LOG:
[2026-11-29T09:25:02.050+0700][...][info][gc] GC(51) Pause Young ... 2.1ms
[2026-11-29T09:25:02.080+0700][...][info][safepoint] ... Total: 2.8ms
```

**Phân tích:** GC pause 2,1 ms **không giải thích trực tiếp** p99 850 ms; JFR monitor enter 420 ms và thread dump đang đợi lock tạo giả thuyết tốt hơn rằng `PaymentCache.refresh` giữ monitor quá lâu. JFR CPU sample tại refresh **bổ sung** khả năng owner đang chạy CPU; tiếp theo cần đo critical section và kiểm tra stack owner lặp lại. **Chưa đủ chứng cứ** để khẳng định chính xác 100% request đều chậm vì cache lock.

### 7.2. Quy trình ghép dữ liệu có thể tái hiện

1. **Đánh dấu cửa sổ incident**: wall start/end, timezone, request IDs, deployment và process start time.
2. **Lấy 3 thread dumps** trong cửa sổ; đánh dấu wall timestamp của từng dump.
3. **Dump JFR** bao gồm cả trước và sau sự cố (để thấy cause/effect), không chỉ đúng giây p99 peak.
4. **Tìm GC/safepoint/other VM events** trong log với wall timestamp gần đó.
5. **Nhóm theo Java thread ID và event thread** khi có; mapping virtual-to-carrier **có thể thay đổi** theo thời gian, không cố gán một carrier cố định.
6. **So stack/monitor/park/CPU** giữa các dumps và JFR; đối chiếu với throughput, queue depth, DB pool, cgroup throttling.
7. **Phân biệt correlation với causation**: GC xuất hiện gần spike không chứng minh GC là nguyên nhân nếu pause nhỏ và lock wait lớn.
8. **Viết giả thuyết có thể bác bỏ**: “nếu giảm thời gian refresh bên trong lock, `JavaMonitorEnter` p95 và request p99 phải giảm”.
9. **Sửa trên staging/branch**, so A/B cùng JDK/workload, rồi canary có rollback.

**Lưu ý:** Khi một event có `startTime + duration`, cần xem **khoảng thời gian nó phủ** thay vì chỉ so các `startTime` đúng tới mili-giây. JFR timestamp, GC log timestamp và các request metrics thường có độ phân giải và phương pháp tổng hợp khác nhau.

## 8. Demo tự chứa: tạo CPU hotspot, monitor contention và allocation

Ví dụ sau tạo **một CPU worker**, **một platform thread giữ monitor**, nhiều **virtual threads chờ monitor**, một thread park và allocation churn. Mục tiêu là có **ba loại bằng chứng** để người học luyện điều tra; đây **không phải benchmark throughput** và không phải khuyến nghị tạo nghẽn trên production.

Tạo `ObservabilityLab.java` (Java 24 trở lên):

```java
import java.lang.management.ManagementFactory;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.LockSupport;

public final class ObservabilityLab {
    private static final Object MONITOR = new Object();
    private static volatile byte[][] retainedBatch;
    private static volatile long sink;

    private static void marker(String phase) {
        long uptime = ManagementFactory.getRuntimeMXBean().getUptime();
        System.out.println("MARK " + phase + " time=" + Instant.now()
                + " uptimeMs=" + uptime
                + " thread=" + Thread.currentThread().getName());
    }

    public static void main(String[] args) throws Exception {
        int seconds = args.length == 0 ? 90 : Integer.parseInt(args[0]);
        if (seconds < 30) {
            throw new IllegalArgumentException("Chạy ít nhất 30 giây");
        }
        AtomicBoolean running = new AtomicBoolean(true);

        Thread cpu = Thread.ofPlatform().name("lab-cpu-hotspot").start(() -> {
            long x = 7;
            while (running.get()) {
                for (int i = 0; i < 100_000; i++) {
                    x = x * 1_664_525L + 1_013_904_223L;
                }
                sink = x;
            }
        });

        Thread lockOwner = Thread.ofPlatform().name("lab-lock-owner").start(() -> {
            synchronized (MONITOR) {
                marker("monitor-held");
                try {
                    Thread.sleep(12_000);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
                marker("monitor-release");
            }
        });

        Thread allocator = Thread.ofPlatform().name("lab-allocator").start(() -> {
            while (running.get()) {
                byte[][] batch = new byte[128][];
                for (int i = 0; i < batch.length; i++) {
                    batch[i] = new byte[2048];
                    batch[i][0] = (byte) i;
                }
                // Một root mạnh để allocation không hoàn toàn bị JIT loại bỏ.
                retainedBatch = batch;
                try {
                    Thread.sleep(10);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        });

        Thread parker = Thread.ofPlatform().name("lab-parker").start(() -> {
            while (running.get()) {
                LockSupport.parkNanos(TimeUnit.MILLISECONDS.toNanos(500));
            }
        });

        // VThreads sẽ tranh monitor do platform thread giữ khoảng 12 giây.
        try (ExecutorService tasks = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<?>> futures = new ArrayList<>();
            for (int i = 0; i < 200; i++) {
                futures.add(tasks.submit(() -> {
                    synchronized (MONITOR) {
                        sink += 1;
                    }
                    LockSupport.parkNanos(TimeUnit.MILLISECONDS.toNanos(30));
                }));
            }
            marker("ready-to-observe");
            System.out.println("PID=" + ProcessHandle.current().pid());
            TimeUnit.SECONDS.sleep(seconds);
            running.set(false);
            for (Future<?> future : futures) {
                future.get();
            }
        }

        cpu.join();
        lockOwner.join();
        allocator.join();
        parker.join();
        marker("finished");
        System.out.println("sink=" + sink);
    }
}
```

**Ý nghĩa của ví dụ:** `lab-cpu-hotspot` được thiết kế tạo CPU samples, `lab-lock-owner` giữ `MONITOR` khi các virtual threads tranh chấp và `lab-allocator` gây GC activity. Vì JDK 24 đã cải thiện pinning dưới `synchronized`, việc thấy virtual threads **chờ monitor không đồng nghĩa chúng pin carrier threads**. Cần đọc JFR `VirtualThreadPinned` thực sự trước khi quy lỗi cho pinning.

### 8.1. Chạy demo có JFR và VM logs

Trong terminal A trên Linux/macOS:

```bash
javac ObservabilityLab.java

java \
  -Xms256m -Xmx256m \
  -XX:StartFlightRecording=filename=lab.jfr,settings=profile,dumponexit=true \
  -Xlog:gc*=info,safepoint=info:file=lab-vm.log:time,uptime,pid,level,tags:filecount=3,filesize=20M \
  ObservabilityLab 90
```

Trong **Windows PowerShell**, gom các JVM flags vào **một dòng** hoặc dùng backtick PowerShell để nối dòng, **không** dùng dấu `\` cuối dòng của bash.

### 8.2. Lấy bằng chứng khi chương trình đang chạy

Trong terminal B, thay `<PID>` bằng PID do demo in:

```text
jcmd <PID> Thread.print -l
jcmd <PID> Thread.dump_to_file -format=json lab-threads-01.json

# Sau vài giây, chụp lại để xem trạng thái có lặp lại không:
jcmd <PID> Thread.dump_to_file -format=json lab-threads-02.json

jcmd <PID> Thread.vthread_scheduler
jcmd <PID> JFR.check
jcmd <PID> JFR.dump filename=lab-snapshot.jfr
jcmd <PID> VM.log list
```

**Đảm bảo JVM đích có quyền ghi vào directory chứa các dump** và chưa có file trùng tên. Nếu không thấy các virtual threads tranh monitor, có thể đã qua giai đoạn 12 giây; chạy lại demo trong môi trường test và thu dump ngay khi marker `monitor-held` xuất hiện.

### 8.3. Sau khi demo kết thúc: đọc ba bằng chứng

```text
jfr summary lab.jfr
jfr print --events jdk.ExecutionSample,jdk.JavaMonitorEnter,jdk.ThreadPark lab.jfr
jfr print --events jdk.GCPhasePause,jdk.GarbageCollection lab.jfr

# Dùng jfr view types để biết views nào có thể phân tích.
jfr view types lab.jfr
```

Quan sát kỳ vọng **không phải kết quả được đo ở đây**:

- `Thread.print` có thể thấy `lab-cpu-hotspot` đang RUNNABLE, `lab-lock-owner` ngủ trong synchronized, virtual threads bị chờ monitor hoặc đã hoàn thành.
- JSON thread dump có thể chứa cả các virtual threads không mounted, nhưng **thứ tự và số lượng phụ thuộc thời điểm**.
- JFR có thể ghi `JavaMonitorEnter` lâu hơn ngưỡng profile, samples của `lab-cpu-hotspot`, các `ThreadPark` của `lab-parker` và GC events do allocator.
- Unified logging có thể ghi GC/safepoint xảy ra trong cửa sổ đang đo.

**Không kỳ vọng** tất cả event chắc chắn xuất hiện: sampling, thresholds, JIT optimizations, CPU load và thời điểm thu sẽ làm dữ liệu thay đổi. Demo để học cách **ghép bằng chứng**, không đo benchmark hay SLO sản xuất.

## 9. Virtual threads: những sai lầm đặc biệt sau JEP 491

JDK 24 đưa **JEP 491 — Synchronize Virtual Threads without Pinning**, loại bỏ một nguyên nhân phổ biến của carrier pinning khi virtual threads chạy `synchronized` và gặp blocking operations. Đây là thay đổi **đã chuẩn hóa trong JVM**, không cần flag preview.

**Nhưng không được suy “pinning biến mất hoàn toàn”.** Trên JDK 25–27, pinning vẫn có thể xảy ra khi virtual thread bị chặn với **native/foreign/VM frames** trên stack, hoặc những điều kiện VM khác. JFR `jdk.VirtualThreadPinned` có event khi carrier không được giải phóng lâu hơn ngưỡng (thường **20 ms**, theo hướng dẫn Oracle). Event có thể cho biết `blockingOperation`, `pinnedReason`, carrier và event thread.

```text
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed recording.jfr
```

Các events `VirtualThreadStart` và `VirtualThreadEnd` thường **tắt theo mặc định** vì có thể tạo lượng dữ liệu rất lớn khi workload tạo nhiều virtual threads. Nếu cần đo lifecycle, bật có chủ đích trong `.jfc`, giới hạn thời gian và theo dõi overhead.

### 9.1. Đừng gán một virtual thread vào một carrier cố định

Virtual thread có thể **mount/unmount** nhiều lần và sau đó chạy trên **carrier thread khác**. Một thread dump truyền thống có thể thấy virtual thread mounted vào `ForkJoinPool` carrier lúc T1; JFR I/O event của cùng virtual thread tại T2 không nhất thiết gắn cùng carrier. **Ghép theo virtual thread ID/event thread** và timeline, không theo một tên carrier duy nhất.

### 9.2. Bộ công cụ bổ trợ scheduler

Trên **JDK 27**, `jcmd` cung cấp:

```text
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
```

`Thread.vthread_scheduler` giúp xem thông tin scheduler, parallelism và task queues; `Thread.vthread_pollers` phản ánh pollers và tình trạng virtual threads bị chặn ở network I/O. JMX `jdk.management.VirtualThreadSchedulerMXBean` là lựa chọn khác khi cần quan sát liên tục qua hệ thống monitoring.

Số virtual threads đang chờ I/O lớn **chưa phải lỗi**; chúng được thiết kế để park/unmount và không giữ OS thread riêng. Khi throughput thấp, kiểm tra **tắc nghẽn ở scheduler queue, carrier CPU saturation, native pinning, DB connection pool, downstream latency và request backlog** trước khi tăng số virtual threads.

### 9.3. Không dùng giả định pinning cũ từ JDK 21–23

Trên JDK trước 24, virtual thread block trong `synchronized` có thể pin carrier. Sau JEP 491, **không nên khuyên thay mọi `synchronized` bằng `ReentrantLock` chỉ để tránh pinning**. Vẫn cần phân tích contention/performance và tính đúng của khóa; nếu có JFR `VirtualThreadPinned`, đọc **`pinnedReason` và stack thực** để xác định nguồn.

Nguồn: [JEP 491](https://openjdk.org/jeps/491), [Oracle JDK 27 — Virtual Threads, Debugging and JFR](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html).

## 10. Ma trận chẩn đoán: từ triệu chứng đến bằng chứng cần thu

| Triệu chứng | Thread dump | JFR cần xem | Unified log / metrics | Quyết định tiếp |
| --- | --- | --- | --- | --- |
| **CPU cao, throughput giảm** | Nhiều `RUNNABLE` cùng hot stack | `ExecutionSample`, `ThreadCPULoad` | `compilation`/`codecache` nếu nghi JIT, OS CPU/throttling | Xác nhận CPU hotspot trước khi tối ưu |
| **Request treo vì lock** | `BLOCKED`, owner monitor, stack giữ lock | `JavaMonitorEnter` duration/stack | Safepoint ít nhưng p99 cao | Rút ngắn critical section, so trước/sau |
| **Hàng nghìn WAITING** | `LockSupport.park`/queue | `ThreadPark`, vthread scheduler | Queue depth, actual rps | Xác định đang idle hay backlog thật |
| **DB/HTTP chậm** | Socket read / futures waiting | `SocketRead/Write`, `ThreadPark` | DB p95/p99, pool connections, network errors | Điều tra downstream/pool trước JVM tuning |
| **GC pauses tăng** | Threads tạm đứng, không rõ tại một dump | `GCPhasePause`, `GCHeapSummary` | `gc*=info,safepoint=info` | Đánh giá occupancy/GC causes, allocation |
| **GC concurrent chiếm CPU** | Carriers/GC workers RUNNABLE | `CPULoad`, execution samples, GC cycles | GC logs, OS CPU | Không nhầm concurrent duration với STW |
| **Startup chậm** | Stack trong class initialization/reflection | JFR ClassLoading/ExecutionSample | `class+load`, `class+init`, `compilation` | Kiểm tra class-init/JIT/CDS/AOT |
| **Virtual threads thiếu tiến triển** | JSON dump, VT parked, carriers | `VirtualThreadPinned` / `SubmitFailed` | Scheduler/pollers, CPU quota | Tách pinning/native khỏi I/O bình thường |
| **Native memory / RSS tăng** | Thread count/stack native | `NativeMemoryUsage` nếu bật NMT, allocation events | NMT, RSS/cgroup, `GC.heap_info` | Không kết luận heap leak từ RSS |
| **OOMKilled container** | Có thể không lấy kịp dump | JFR liên tục nếu còn data | cgroup memory/GC logs/kernel events | Phân biệt OS OOM kill và Java OOME |
| **Deadlock** | Lặp dump, monitor owner/wait cycle | Contention/park events | SLO và thread count | Xác minh cycle/owners; JSON dump không tự phát hiện |
| **Latency p99 cao nhưng GC pause thấp** | I/O/locks/park | Monitor, I/O, CPU samples | GC pause nhỏ, DB/cgroup metrics | Không đổ lỗi GC khi bằng chứng không khớp |

### 10.1. Một ví dụ giả thuyết có thể kiểm chứng

> “Trong khoảng 09:25–09:30, hơn 60% request chậm ở `PaymentCache` vì monitor contention, không phải GC. Nếu chuyển tác vụ nạp dữ liệu ra ngoài synchronized, JFR `JavaMonitorEnter` p95 phải giảm và HTTP p99 thấp hơn khi tải giữ nguyên.”

**Bước xác minh:** so 3 thread dumps + JFR monitor durations + GC log + HTTP traces; thử thay đổi ở staging **cùng JDK/vendor/CPU quota/workload**, đo nhiều lượt thay vì chọn một phép đo thuận lợi. Nếu JFR cho thấy lock wait đã hết nhưng p99 vẫn cao, điều chỉnh giả thuyết sang DB/CPU/scheduler, không tiếp tục tuyên bố fix đã giải quyết.

## 11. Nguyên tắc đo lường: tương quan không phải nguyên nhân

### 11.1. Ba loại thời gian khác nhau

| Đại lượng | Đọc từ đâu | Không nên đồng nhất với |
| --- | --- | --- |
| **GC STW pause** | `GCPhasePause`/`Pause` trong VM log | Tổng thời lượng concurrent GC |
| **Thread waiting/blocking duration** | JFR `ThreadPark`/`JavaMonitorEnter`/I/O | CPU tiêu thụ bởi thread |
| **Application request latency** | Tracing/load tester | Một event JFR hoặc một Java stack frame |

Một thread đang `WAITING` 100 ms không có nghĩa nó **đốt 100 ms CPU**. Một concurrent GC phase kéo dài 100 ms không có nghĩa JVM **dừng 100 ms**. Một GC pause 5 ms gần request p99 400 ms chưa đủ để kết luận GC là thủ phạm.

### 11.2. Cửa sổ và mẫu thống kê

- Không lấy **1–2 dumps** để suy biến động trong nhiều giờ; lấy nhiều điểm khi có sự cố.
- JFR `ExecutionSample` là sampling; đừng tính “method được lấy 20 mẫu = 20 ms” nếu không xét sampling period/missing events.
- JFR event thresholds khiến short waits **không được ghi**; “0 events” chỉ là **0 events đạt điều kiện recording**.
- Percentile của vài chục GC/lock events **không ổn định**; báo **count, window, min/max, p50/p95/p99** và threshold.
- Khi làm A/B, giữ **cùng JDK build, GC, `-Xmx`, virtual-thread scheduling config, CPU/cgroup quota, load level và JFR/Xlog settings**.
- Tách **warmup/JIT compilation/CDS startup** khỏi steady state nếu tối ưu service throughput.
- Theo dõi **actual completed rps, error rate, request p95/p99, CPU và memory**; không lấy dấu hiệu kỹ thuật làm mục tiêu cuối thay người dùng.

### 11.3. Cẩn trọng với sự khác biệt giữa JDK 24 và JDK 27

| Mảng | Điểm cần nhớ |
| --- | --- |
| **Virtual threads** | JDK 24 đưa JEP 491; hiểu pinning khác JDK 21–23 |
| **Thread dump** | `Thread.dump_to_file` hỗ trợ JSON/vthreads; schema/option phải kiểm tra `jcmd help` đúng release |
| **JFR events** | Tên event, settings, thresholds có thể thay theo JDK/vendor; xác minh `jfr metadata`/`JFR.check verbose` |
| **JDK 24 → 25 → 27** | GC/JIT/runtime image/AOT/compact object headers có thể thay đổi hành vi; không quy mọi chênh lệch cho một API |
| **Unified logging** | `-Xlog` là cơ chế đang hỗ trợ; các tag sets/levels phải xem `java -Xlog:help` |
| **Production choice** | JDK 24 non-LTS không còn phù hợp production mới; JDK 25 LTS/JDK được hỗ trợ thích hợp hơn |

Không sử dụng `-XX:+PrintGCDetails` hay parser GC cũ như nền tảng; không dùng `Thread.getAllStackTraces()` để kết luận rằng JVM có “ít virtual threads”, vì API truyền thống không bao quát mọi vthreads unmounted.

## 12. An toàn và overhead khi chụp bằng chứng production

Chẩn đoán runtime có thể tác động đến hiệu năng hoặc rò rỉ dữ liệu nhạy cảm.

### 12.1. Phân cấp can thiệp

| Thao tác | Mức tác động điển hình | Cảnh báo |
| --- | --- | --- |
| `jcmd VM.version`, `JFR.check`, `VM.log list` | Thấp | Vẫn cần quyền attach và audit |
| `jcmd Thread.print` | Phụ thuộc thread count, lock flags | Có thể tạm dừng/ảnh hưởng ứng dụng |
| `Thread.dump_to_file` | Trung bình; tỉ lệ với số threads | JSON rất lớn trên JVM có nhiều virtual threads |
| `JFR.start settings=default` | Thường thấp với cấu hình mặc định | Disk retention, stack/metadata có thể nhạy cảm |
| `JFR.start settings=profile` | Cao hơn `default`, nên có thời hạn | Số events/sampling có thể ảnh hưởng workload |
| `-Xlog:gc*,safepoint` | Thường phù hợp kiểm thử/quan sát có rotation | Log volume và parse overhead |
| `-Xlog:all=trace` | Có thể rất cao | Không dùng làm lựa chọn đầu tiên trên production |
| `GC.class_histogram` / `GC.heap_dump` | **Có thể rất cao**, kể cả GC và pause | Chỉ dùng khi điều tra heap và đã đánh giá rủi ro |
| `JFR.dump path-to-gc-roots=true` | Có thể gây pause | Không bật mặc định trong incident latency nhạy cảm |

**Không liên tục chạy heap dump** cho sự cố p99 khi chưa có bằng chứng về memory leak. Heap dumps có thể chứa dữ liệu khách hàng, tokens, PII và secrets.

### 12.2. Quyền và dữ liệu nhạy cảm

Thread stack traces, JFR events và JVM logs có thể tiết lộ **tên endpoint, đường dẫn file, class names, hostnames, JDBC URLs, cấu hình, thread names hoặc arguments chứa dữ liệu nhạy cảm**. Cần:

- Chỉ thu thập ở hệ thống/process có quyền vận hành; không cố bypass attach security.
- Ghi file trên volume có quyền chỉ cho nhóm chẩn đoán, giới hạn retention và mã hóa phù hợp.
- Dùng artifact names có PID/time/deployment ID nhưng không chứa access tokens.
- Không chuyển thẳng `.jfr`, stack dumps hoặc VM logs lên public tracker/CI artifacts.
- Có quy trình **redaction** trước khi chia sẻ và xóa dữ liệu đúng thời hạn.
- Khi container disk gần đầy, ưu tiên **rotation + maxsize**, tránh ghi log liên tục tới hết volume.
- Xác nhận clocks/IDs nhất quán để tránh tạo sai liên hệ giữa dữ liệu của các pod khác nhau.

## 13. Runbook 10 phút khi p99 đột ngột tăng

**Mục tiêu:** thu đủ bằng chứng **trước khi restart hoặc thay JVM flags**, nhưng không làm sự cố nặng thêm.

| Mốc tương đối | Việc thực hiện | Bằng chứng |
| --- | --- | --- |
| **T0** | Xác nhận lỗi thật: p95/p99, rps, errors, CPU, RSS/cgroup, DB/network | Incident window + deployment |
| **T0+1m** | Xác định PID/JDK/GC/flags và đồng bộ thời gian | `VM.version`, `VM.command_line` |
| **T0+2m** | `Thread.print -l` + JSON dump lần 1 | Snapshot #1 |
| **T0+3m** | JSON dump thêm 1–2 lần, ưu tiên khi peak | Snapshot #2/#3 |
| **T0+4m** | `JFR.check` rồi `JFR.dump`, hoặc `JFR.start` 2 phút nếu chưa có | `incident.jfr` |
| **T0+5m** | Thu `-Xlog` GC/safepoint và JVM logs (cả file rotated) | VM timeline |
| **T0+7m** | Kiểm tra JFR monitor/park/CPU/I/O/GC, ghép app spans | Bảng giả thuyết |
| **T0+9m** | Chọn can thiệp ít rủi ro, lưu artifact/decision | Kế hoạch và rollback |

Đây là **lịch minh họa**, không phải yêu cầu cứng hoặc cam kết thu thập đủ trong chính xác 10 phút. Nếu hệ thống đang có nguy cơ mất dữ liệu hoặc OOM, ưu tiên bảo vệ dịch vụ và lưu các bằng chứng có chi phí thấp.

### Câu hỏi để kết thúc một incident có căn cứ

1. **Trong khoảng thời gian cụ thể** nào, metric nào vượt SLO?
2. Thread stacks nào lặp lại và có **owner/waiter** tương ứng không?
3. JFR ghi event có **duration và thread** trùng stack nào?
4. GC/safepoint log có pause **đủ lớn** để giải thích spike không?
5. Có **CPU throttling, DB/network latency hoặc queue backlog** hỗ trợ giả thuyết khác không?
6. Biện pháp sửa có được A/B trên **cùng JDK và workload** và cải thiện SLO hay không?
7. Từ nay cần luôn bật low-overhead evidence nào để không bỏ lỡ incident tái diễn?

## 14. Các lỗi thao tác và cách khắc phục

| Lỗi quan sát | Nguyên nhân hợp lý | Cách xử lý |
| --- | --- | --- |
| `jcmd -l` không thấy JVM | Container PID namespace, quyền, service user hoặc JVM đã thoát | Kiểm tra trong đúng namespace/user, xem `ps`/orchestrator |
| `jcmd <PID> ...` báo attach failed | JVM không cho attach, thiếu quyền, process chết | Không bypass; xác định policy và phương án startup recording |
| `Thread.print` “thiếu” virtual threads | Chỉ thấy platform và mounted virtual threads | Dùng `Thread.dump_to_file -format=json` |
| `Thread.dump_to_file -format=text` bị từ chối | JDK27 `jcmd` manual ghi `plain/json` | Dùng `plain` hoặc `json` theo `jcmd help` |
| JSON dump không phát hiện deadlock | Dump này **không tự làm deadlock detection** | Phân tích owner/wait cycles và thêm bằng chứng |
| File dump không được tạo | Path trong container khác host, quyền, file đã có | Chọn target JVM writable path, dùng tên khác hoặc `-overwrite` được kiểm soát |
| `JFR.check` không thấy recording | Chưa bật hoặc recording đã kết thúc | Start recording nếu được phép; kiểm tra file đã lưu |
| `jfr print --events ...` rỗng | Event disabled, threshold, window, không có hoạt động | `JFR.check verbose`, `jfr metadata`, custom `.jfc` |
| `jfr view` không nhận tên view | View availability thay theo JDK | Dùng `jfr view types <file>` hoặc `jfr --help view` |
| `-Xlog` không nhận tag | Tag không có trên JVM đích hoặc sai tổ hợp | `java -Xlog:help`, chọn tags hợp lệ |
| GC log chỉ hiện một số GC phases | Dùng `gc=info` không có wildcard | Chọn `gc*=info` và kiểm tra level |
| Không thấy JFR `VirtualThreadPinned` | Không có pin trên threshold hoặc event chưa bật | Không suy mọi synchronized đều pin; xem JEP 491 và event settings |
| JFR ghi toàn bộ GC cycle 300ms, log pause 3ms | Concurrent GC chiếm phần lớn cycle | Không coi 300ms là STW; xem GCPhasePause và CPU |
| CPU cao nhưng thread dumps chủ yếu WAITING | Sampling thiếu hot threads, native/JIT/GC workers, cgroup | Thu nhiều dumps, JFR CPU samples và OS counters |
| Dashboard p99 JFR khác HTTP p99 | Đang đo GC/lock events, không phải request latency | Dùng traces/load test đúng request distribution |
| Log/JFR file quá lớn | `debug/trace` hoặc virtual-thread lifecycle events quá nhiều | Giới hạn `maxsize/rotation/threshold`, chỉ bật đúng sự kiện |

## 15. Checklist đưa vào quy trình vận hành

- [ ] Chọn **JDK/vendor/build còn được duy trì**, lưu cùng app version, GC, JVM flags, OS/container limits.
- [ ] Xác định **PID thực, process start time, time zone và cửa sổ sự cố**.
- [ ] Thu ít nhất vài **thread dumps** tại các thời điểm có triệu chứng (cân nhắc overhead).
- [ ] Dùng `Thread.dump_to_file -format=json` khi cần bao quát virtual threads; không coi nó là atomic/STW snapshot.
- [ ] Dùng `Thread.print -l` bổ trợ khi cần stack/lock của platform và mounted virtual threads.
- [ ] Có **JFR `default` recording** phù hợp khả năng lưu trữ; dùng `profile` có thời hạn khi cần nhiều events.
- [ ] `JFR.dump` khi đang có incident; hiểu `dumponexit` có thể không chạy nếu process bị kill.
- [ ] Kiểm tra `JFR.check verbose` / `jfr metadata` trước khi kết luận vắng event.
- [ ] Lọc JFR theo CPU/monitor/park/I/O/GC và **chỉ tính duration đúng semantics**.
- [ ] Bật `-Xlog:gc*=info,safepoint=info` với timestamps, PID, rotation; không dùng legacy GC flags làm hướng dẫn chính.
- [ ] Dùng `java -Xlog:help` để xác nhận tags; `VM.log` cho điều tra runtime khi phù hợp.
- [ ] Tránh nhầm **GC concurrent wall time** với **STW pause** hoặc thread waiting time với CPU time.
- [ ] Không đổ lỗi GC/lock/virtual-thread pinning từ **một** dòng log hay dump.
- [ ] Trên **JDK 24+**, hiểu `synchronized` không còn gây pinning theo mô hình cũ của JDK 21–23; điều tra native/VM frames nếu thấy `VirtualThreadPinned`.
- [ ] Ghép với request trace/p99, actual rps/errors, OS CPU, DB/network, RSS/cgroup và queue metrics.
- [ ] Trên hệ nhiều virtual threads, quan sát scheduler/pollers, không lấy số thread lớn tự nó làm lỗi.
- [ ] Kiểm soát **quyền thu thập, dữ liệu nhạy cảm, log rotation, JFR retention và xóa artifacts**.
- [ ] A/B cùng JDK, workload, heap, CPU quota, JFR/Xlog settings và lặp đủ lần trước khi rollout sửa đổi.
- [ ] Ghi kết luận có **bằng chứng và giả thuyết đã bác bỏ**, không chỉ một screenshot flame graph.

## 16. Câu hỏi ôn tập

**1. Vì sao phải lấy nhiều thread dumps?** Một dump chỉ là thời điểm. Nếu cùng stack/lock wait lặp lại và JFR ghi duration tương ứng, giả thuyết nút thắt mạnh hơn.

**2. `Thread.print` và `Thread.dump_to_file` có giống nhau không?** Không. `Thread.print` là HotSpot dump chủ yếu cho platform và mounted vthreads; `dump_to_file` có thể ghi toàn bộ virtual threads, nhưng là non-STW snapshot và không tự deadlock detection.

**3. Thấy 10.000 virtual threads `WAITING`, có chắc JVM treo?** Không. Nhiều virtual threads chờ I/O/queue đúng thiết kế; kiểm tra request backlog, scheduler, downstream và throughput.

**4. Vì sao JFR `GarbageCollection duration=200ms` không có nghĩa JVM đã dừng 200ms?** Collector có thể có concurrent phases; chỉ những STW `GCPhasePause` tương ứng mới góp vào thời gian dừng ứng dụng.

**5. `ExecutionSample` xuất hiện ở cùng method 100 lần có chứng minh method dùng 100ms CPU?** Không. Sample là dữ liệu thống kê, phụ thuộc tần suất/điều kiện sampling; cần đối chiếu CPU counters.

**6. Vì sao Java 24 thay đổi cách điều tra virtual-thread pinning?** JEP 491 loại nguyên nhân pinning thông thường khi block trong `synchronized`; native/VM frames vẫn có thể pin, nên phải xem `pinnedReason` thực tế.

**7. Không thấy `JavaMonitorEnter` trong JFR nghĩa là không có monitor contention?** Không chắc. Event có thể disabled hoặc duration thấp hơn threshold; kiểm tra settings và thread dumps.

**8. Khi `jcmd Thread.dump_to_file -format=text` không được nhận trên JDK 27, nên làm gì?** Dùng `-format=plain` hoặc `-format=json` theo `jcmd <PID> help Thread.dump_to_file` của JVM đích.

**9. Vì sao `-Xlog:gc` khác `-Xlog:gc*`?** `gc*` bao gồm các tag combinations chứa `gc`, trong khi không có wildcard có thể chỉ lấy tag set khớp chính xác.

**10. Có nên bật `-Xlog:all=trace` liên tục trên production không?** Không. Lượng dữ liệu/overhead rất lớn; thu hẹp theo tags/levels và dùng rotation.

**11. Vì sao một GC pause 3ms ngay trước request mất 600ms không đủ kết luận GC là nguyên nhân?** Chênh lệch duration lớn và có thể còn lock/DB/CPU thắt cổ chai; cần JFR/traces/dumps để tìm nguyên nhân phù hợp.

**12. Bằng chứng nào cần bảo vệ như dữ liệu nhạy cảm?** Thread dump, JFR, VM logs và heap dumps: có thể chứa hostnames, đường dẫn, request context, argument values hoặc secrets; giới hạn quyền và retention.

## 17. Tài liệu tham khảo đang áp dụng

1. [Oracle JDK 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): JFR, thread analysis, JDK Mission Control và chẩn đoán runtime.
2. [Oracle JDK 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `Thread.print`, `Thread.dump_to_file`, `Thread.vthread_scheduler/pollers`, `JFR.start/check/dump/stop`, `VM.log`.
3. [Oracle JDK 27 — The jfr Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html): `summary`, `print`, `view`, `metadata` và JSON export.
4. [Oracle JDK 27 — Virtual Threads, Debugging](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): non-STW virtual-thread dumps, JFR pinned/submission events, scheduler/pollers.
5. [Oracle JDK 24 — Virtual Threads, Debugging](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): hành vi nguồn gốc và công cụ từ Java 24.
6. [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): thay đổi pinning `synchronized` từ JDK 24.
7. [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): nền tảng virtual threads chính thức từ JDK 21.
8. [Oracle JDK 27 — The java Command, Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xlog` syntax, tags/levels, decorators, rotation và legacy flag mapping.
9. [Oracle JDK 27 — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html): `default.jfc`/`profile.jfc` và tác động overhead.
10. [Oracle JDK 27 — JFR API Programmer's Guide](https://docs.oracle.com/en/java/javase/27/jfapi/): JFR settings/event recording, streaming và cách tạo custom recording configurations.
11. [Oracle JDK 27 — Troubleshoot Process Hangs and Loops](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshoot-process-hangs-and-loops.html): phân tích process/thread dump và vòng lặp.
12. [Oracle JDK 27 — JFR Events Documentation](https://docs.oracle.com/en/java/javase/27/troubleshoot/flight-recorder.html): event profiling/GC/I/O và kiểm tra cấu hình ghi.

> **Ghi nhớ:** **Thread dump trả lời “đang ở đâu?”, JFR trả lời “đã diễn ra điều gì, khi nào và bao lâu?”, unified logging trả lời “JVM đang làm gì?”.** Ghép ba nguồn bằng process identity và timestamp với request metrics, rồi dùng **nhiều bằng chứng đồng hướng** để tìm nút thắt CPU, lock, I/O, GC hoặc virtual-thread scheduling. Trên **JDK 24–27**, hãy dùng `jcmd`, JFR và `-Xlog` hiện hành; không áp nguyên xi kết luận pinning trước JEP 491, không nhầm concurrent GC với STW và không biến một ảnh chụp thành kết luận nhân quả.
