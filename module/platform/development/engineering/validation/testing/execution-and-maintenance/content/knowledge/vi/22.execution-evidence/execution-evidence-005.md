# Thread dump, heap dump và chẩn đoán khi test treo

Khi một test không kết thúc, chỉ tăng timeout hoặc chạy lại thường không cho biết nguyên nhân. Process có thể đang chờ một lock, cạn thread pool, đợi database connection, mắc deadlock, chờ I/O, hoặc vẫn chạy nhưng bị GC liên tục. Muốn tìm nguyên nhân, cần thu thập bằng chứng ngay khi hiện tượng còn xảy ra.

Trong ứng dụng Java, **thread dump** ghi lại trạng thái các thread và stack trace tại một thời điểm. Nó giúp xác định thread đang chạy, chờ monitor, chờ condition, chờ socket hay bị khóa. **Heap dump** ghi lại các object trên Java heap cùng quan hệ tham chiếu giữa chúng. Nó hữu ích khi nghi ngờ memory leak, giữ object ngoài dự kiến hoặc thiếu bộ nhớ làm test chậm và treo.

Hai loại dump trả lời hai nhóm câu hỏi khác nhau. Thread dump thường là bước đầu khi test treo mà chưa rõ nguyên nhân. Heap dump nên được thu khi có dấu hiệu vấn đề bộ nhớ hoặc khi cần kiểm tra object nào đang được giữ lại. Cả hai có thể chứa dữ liệu nhạy cảm và tạo tải đáng kể lên process, vì vậy cần chọn đúng process, đúng thời điểm và lưu trữ có kiểm soát.

## 1. Nhận diện đúng hiện tượng test treo

Một test "treo" có thể biểu hiện theo nhiều cách:

- Test method không kết thúc dù không còn assertion nào chạy.
- Test đang chờ một HTTP response, database query hoặc message.
- Thread ở trạng thái BLOCKED vì chờ monitor lock.
- Thread ở trạng thái WAITING hoặc TIMED_WAITING vì condition, future, queue hoặc sleep.
- Thread pool hết worker nên task mới không được thực thi.
- JVM liên tục chạy garbage collection, CPU cao nhưng tiến độ test rất thấp.
- Process dùng ít CPU nhưng vẫn giữ worker, socket, browser hoặc database connection.
- Test method đã kết thúc nhưng JVM không thoát vì còn non-daemon thread hoặc shutdown hook.
- Build runner chờ forked test JVM hoặc worker process chưa kết thúc.

Phân biệt **test method chưa hoàn tất**, **test runner chưa kết thúc** và **JVM chưa thoát**. Chúng có thể có nguyên nhân khác nhau. Ví dụ, tất cả test đều pass nhưng một executor không được shutdown có thể giữ JVM sống mãi; thread dump khi đó thường cho thấy worker thread đang chờ trong queue.

### 1.1. Xác định process cần điều tra

Một lệnh build có thể tạo nhiều process:

- Maven/Gradle process điều phối build.
- Forked JVM chạy JUnit.
- Một hoặc nhiều Gradle test worker.
- Browser driver, browser process hoặc service phụ trợ.
- JVM của ứng dụng test server.

Thread dump của Maven launcher không nhất thiết chứa thread đang chạy test. Heap dump của Gradle daemon cũng không phản ánh heap của test worker. Trước khi thu dump, hãy xác định process ID (PID), command line, working directory và quan hệ parent-child.

Trên máy có JDK:

```bash
jcmd -l
```

Lệnh liệt kê các JVM mà công cụ có thể attach. Trên Windows PowerShell, có thể kết hợp với:

```powershell
Get-CimInstance Win32_Process |
  Where-Object { $_.Name -match 'java|javaw' } |
  Select-Object ProcessId, ParentProcessId, Name, CommandLine
```

Trên Linux:

```bash
ps -eo pid,ppid,etime,%cpu,%mem,args | grep '[j]ava'
```

Không chọn PID chỉ dựa trên tên java. Đối chiếu command line với test class, module, worker number hoặc thư mục build để tránh dump nhầm JVM.

## 2. Thread dump là gì?

Thread dump là ảnh chụp các thread của một JVM tại một thời điểm, thường gồm:

- Tên và ID của thread.
- Trạng thái thread tại lúc chụp.
- Stack trace, tức chuỗi lời gọi đang hoạt động.
- Monitor lock mà thread đang giữ hoặc đang chờ.
- Thông tin synchronizer/ownable synchronizer nếu công cụ hỗ trợ.
- Dấu hiệu deadlock mà JVM phát hiện được.

Thread dump không phải bản ghi lịch sử đầy đủ. Một dump chỉ cho biết trạng thái tại một thời điểm. Nếu thread đang chờ một condition, dump đơn lẻ có thể chưa cho biết nó đã chờ bao lâu hoặc có tiến triển giữa các lần chụp hay không.

### 2.1. Các trạng thái thread thường gặp

| Trạng thái | Ý nghĩa trong Java | Điều cần kiểm tra |
|---|---|---|
| RUNNABLE | Thread đang chạy hoặc sẵn sàng chạy; có thể đang thực hiện native I/O | CPU, stack lặp lại, syscall và tiến độ |
| BLOCKED | Đang chờ lấy intrinsic monitor lock | Thread nào giữ lock, lock được giữ ở đâu |
| WAITING | Chờ vô thời hạn một điều kiện hoặc tín hiệu | Ai sẽ notify/unpark, task nào cần hoàn tất |
| TIMED_WAITING | Chờ có thời hạn, ví dụ sleep, timed wait hoặc park | Deadline, retry/backoff và điều kiện kết thúc |
| TERMINATED | Thread đã kết thúc; thường không còn xuất hiện trong dump hiện tại | Kết quả task và thread lifecycle |

RUNNABLE không đồng nghĩa chắc chắn đang dùng CPU. Thread có thể nằm trong native call hoặc chờ I/O mà JVM vẫn báo RUNNABLE. Cần đọc stack trace và đối chiếu CPU/process metrics.

WAITING cũng không tự động là lỗi. Thread pool worker chờ task mới, scheduler chờ timer hoặc test framework chờ event đều có thể là hành vi bình thường. Vấn đề xuất hiện khi thread cần đánh thức không còn hoạt động, condition không thể xảy ra hoặc deadline đã bị vượt.

### 2.2. Đọc stack trace theo hướng từ trên xuống

Stack trace thường được đọc từ frame trên cùng (nơi thread đang dừng) xuống các caller. Tìm các frame thuộc:

- java.util.concurrent: Future.get, CountDownLatch.await, CompletableFuture, executor và queue.
- java.lang.Object: wait, monitorenter hoặc synchronized code.
- JDBC/connection pool: lấy connection, chờ query hoặc chờ lock.
- HTTP client/socket: chờ response, connect hoặc read.
- Selenium/Playwright bridge: chờ browser command hoặc driver response.
- JUnit/TestNG: lifecycle callback, extension, test execution hoặc teardown.
- Mã ứng dụng: service, repository, fixture, cleanup và retry wrapper.

Đừng dừng ở frame thư viện. Lần theo các frame phía dưới để tìm test method hoặc thành phần ứng dụng đã tạo ra lời gọi đang chờ. Tên thread thường cung cấp ngữ cảnh như pool-3-thread-1, ForkJoinPool, http-nio, Test worker hoặc tên custom executor.

## 3. Thu thập thread dump

### 3.1. Dùng jcmd

jcmd là công cụ JDK thường được ưu tiên để gửi diagnostic command tới JVM đang chạy:

```bash
jcmd PID Thread.print -l
```

Thay PID bằng process ID đã xác minh. Tùy JDK và quyền truy cập, kết quả được in ra terminal. Có thể chuyển hướng output thành file:

```bash
jcmd PID Thread.print -l > thread-dump-01.txt
```

Trên PowerShell:

```powershell
jcmd PID Thread.print -l |
  Out-File -Encoding utf8 thread-dump-01.txt
```

Thực hiện lệnh từ tài khoản có quyền attach vào JVM. JDK/JRE khác user, container boundary hoặc quyền hệ điều hành có thể khiến attach thất bại. Nếu attach không được, kiểm tra user chạy JVM, phiên bản JDK, namespace/container và các tùy chọn disable attach.

### 3.2. Dùng jstack

jstack cũng có thể lấy thread stack của JVM:

```bash
jstack -l PID > thread-dump.txt
```

Tùy môi trường, jstack có thể không attach được hoặc bị giới hạn bởi phiên bản runtime. Dùng công cụ tương thích với JDK đang chạy và ghi lại phiên bản công cụ trong evidence.

### 3.3. Dùng kill -3 trên Linux/Unix

Trên Linux/Unix, gửi signal SIGQUIT cho JVM:

```bash
kill -3 PID
```

Với HotSpot JVM, signal này thường yêu cầu JVM in thread dump vào standard error hoặc nơi log JVM được cấu hình. Nó không phải lệnh kill process. Tuy nhiên, vị trí output phụ thuộc cách process được khởi chạy và redirect log. Kiểm tra console log, container log hoặc file stderr tương ứng.

Không dùng lệnh này theo thói quen trên mọi hệ điều hành. Trên Windows, dùng jcmd/jstack hoặc cơ chế dump được nền tảng hỗ trợ.

### 3.4. Chụp nhiều lần thay vì chỉ một lần

Một thread dump là ảnh chụp tức thời. Khi test bị treo, nên lấy 3 dump cách nhau một khoảng ngắn, ví dụ 5–10 giây, nếu tình huống và chi phí cho phép:

```bash
jcmd PID Thread.print -l > thread-dump-01.txt
```

Đợi một khoảng thời gian quan sát phù hợp rồi chạy lại:

```bash
jcmd PID Thread.print -l > thread-dump-02.txt
jcmd PID Thread.print -l > thread-dump-03.txt
```

So sánh các dump:

- Stack của thread có thay đổi không?
- Thread có chuyển trạng thái không?
- Số thread có tăng liên tục không?
- Cùng một lock owner có giữ lock trong mọi dump không?
- Thread pool có task đang tiến triển không?
- Có nhiều thread bị block trên cùng một dependency không?

Nếu stack và trạng thái không đổi qua nhiều lần chụp, đó là dấu hiệu mạnh của việc không tiến triển, nhưng vẫn cần kiểm tra điều kiện chờ và timeout. Một số thao tác hợp lệ có thể chờ lâu, chẳng hạn test đang đợi service khởi động.

## 4. Phân tích deadlock và lock contention

Deadlock xảy ra khi hai hoặc nhiều thread giữ tài nguyên mà thread khác cần, tạo thành vòng chờ không thể tự phá vỡ.

```mermaid
flowchart LR
    A[Thread A giữ Lock 1] --> B[Thread A chờ Lock 2]
    C[Thread B giữ Lock 2] --> D[Thread B chờ Lock 1]
    B --> C
    D --> A
```

Trong thread dump, có thể thấy thread A đang chờ monitor do thread B sở hữu, trong khi thread B chờ monitor do thread A sở hữu. HotSpot có thể in phần Found one Java-level deadlock cùng thông tin lock và thread liên quan.

### 4.1. Quy trình kiểm tra deadlock

1. Tìm phần deadlock summary ở cuối dump nếu có.
2. Ghi lại tên thread và monitor/lock identity.
3. Xác định thread đang sở hữu lock và thread đang chờ lock.
4. Theo stack trace đến synchronized block hoặc đoạn code lấy lock.
5. Kiểm tra thứ tự lấy nhiều lock giữa các code path.
6. Đối chiếu dump tiếp theo để xác minh quan hệ chờ vẫn tồn tại.
7. Liên hệ test method, fixture hoặc service tạo ra hai luồng.

Nếu JVM không báo deadlock, vẫn có thể có lock contention kéo dài hoặc deadlock qua cơ chế native/distributed lock mà JVM không nhận diện được. Hãy kiểm tra database lock, file lock, distributed lock, semaphore và connection pool riêng.

### 4.2. Lock contention không nhất thiết là deadlock

Nhiều thread có thể chờ cùng một lock nhưng cuối cùng vẫn tiến triển khi owner nhả lock. Đây là contention. Nếu critical section quá dài, lock bị giữ trong lúc gọi network hoặc thực hiện I/O, thời gian chờ có thể làm test vượt timeout.

Tìm:

- Một lock owner xuất hiện trong nhiều dump.
- Nhiều thread BLOCKED cùng chờ một monitor.
- Owner có stack nằm trong query, network call hoặc sleep.
- Số lượng thread chờ tăng theo concurrency.
- Thời gian test tăng mạnh khi chạy nhiều worker.

Giải pháp có thể là rút ngắn critical section, tránh gọi dependency chậm khi đang giữ lock, giảm chia sẻ mutable state hoặc dùng cơ chế đồng bộ phù hợp.

## 5. Các mẫu thread dump thường gặp khi test treo

### 5.1. Future.get hoặc CountDownLatch.await không được hoàn tất

Test thread có thể chờ một task bất đồng bộ:

```java
Future<Result> future = executor.submit(this::runOperation);
Result result = future.get();
```

Nếu task không chạy vì executor đã hết thread, hoặc task chờ một resource do chính test thread giữ, Future.get có thể chờ vô hạn nếu không có timeout. Trong dump, test thread thường nằm ở FutureTask.get/LockSupport.park, còn worker thread có thể bị block ở database, lock hoặc HTTP call.

Kiểm tra:

- Task có thực sự được submit không?
- Executor có worker còn hoạt động không?
- Có task nào chờ kết quả của task khác trong cùng pool nhỏ không?
- Future có timeout và cancellation policy không?
- Exception của worker có bị nuốt khiến latch không được count down không?

### 5.2. Thread pool starvation

Thread pool starvation xảy ra khi mọi worker đều bận với task đang chờ, khiến task cần thiết để giải phóng chúng không thể chạy.

Ví dụ một pool có hai thread. Hai task cha đều chờ task con được submit vào cùng pool. Vì không còn worker rảnh, task con không thể bắt đầu; task cha không bao giờ nhận kết quả.

Giải pháp:

- Tránh blocking wait trong cùng pool nhỏ nếu task con cần pool đó.
- Tách executor cho loại công việc khác nhau.
- Dùng composition bất đồng bộ thay vì block nếu phù hợp.
- Đặt timeout và quan sát queue length/active count.
- Không tăng pool size một cách mù quáng nếu dependency bên dưới đã quá tải.

### 5.3. Chờ database connection

Thread có thể đang chờ lấy connection từ pool. Trong dump, stack thường đi qua connection pool implementation rồi đến code repository/service.

Đối chiếu với metric:

- Active, idle và pending connection.
- Connection acquisition timeout.
- Transaction đang mở quá lâu.
- Connection bị giữ trong lúc gọi remote service.
- Test không đóng connection/result set/transaction.

Nếu tất cả connection đều được giữ bởi thread đang chờ một thao tác khác, pool có thể bị cạn. Kiểm tra cả thread owner và transaction; chỉ tăng pool size có thể làm database quá tải hơn.

### 5.4. Chờ HTTP/socket hoặc dependency bên ngoài

Stack có thể đi qua HTTP client, socket read hoặc TLS handshake. Một test có thể chờ server không phản hồi, DNS, proxy hoặc service sandbox.

Thu thập thêm:

- Request ID/correlation ID.
- Host, endpoint và timeout cấu hình.
- Connect timeout, read timeout và tổng deadline.
- Network trace hoặc server-side log.
- Số request đang in-flight và retry count.

Không ghi authorization header, cookie, token hoặc body nhạy cảm vào evidence. Nếu cần payload, dùng dữ liệu test đã làm sạch.

### 5.5. Test method xong nhưng JVM không thoát

Thread dump có thể cho thấy các thread còn sống như:

- Executor worker không được shutdown.
- Scheduler/timer thread còn chờ task.
- Browser driver service chưa được đóng.
- Message consumer hoặc HTTP server chưa dừng.
- Non-daemon thread do thư viện tạo.
- Shutdown hook bị block trong teardown.

Kiểm tra lifecycle setup/teardown và ownership của tài nguyên. Đóng executor bằng shutdown, chờ kết thúc có giới hạn, rồi dùng shutdownNow khi cần theo chính sách. Đóng browser, client, server và listener trong teardown ngay cả khi assertion fail.

## 6. Heap dump là gì?

Heap dump là snapshot của object graph trên Java heap tại thời điểm thu thập. Nó thường chứa:

- Class và instance của object.
- Kích thước shallow size và retained heap do công cụ phân tích tính toán.
- Quan hệ reference giữa object.
- Thread object và một số thông tin liên quan.
- GC roots và đường tham chiếu giữ object sống.
- Mảng, collection, map, cache và object graph lớn.

Heap dump giúp trả lời:

- Object nào chiếm nhiều bộ nhớ?
- Collection nào tăng không giới hạn?
- Vì sao một object không được garbage collector thu hồi?
- Cache hoặc static field nào giữ reference?
- Test fixture nào còn sống sau khi test kết thúc?
- Có quá nhiều object được tạo bởi test data factory không?

Heap dump không phải thread dump và không mô tả đầy đủ native memory, direct buffer ngoài heap, metaspace, stack của thread hay mọi allocation đã từng xảy ra. Nó cho biết object đang được giữ tại snapshot, không tự động chỉ ra thời điểm object được tạo. Muốn biết allocation theo thời gian, có thể cần Java Flight Recorder (JFR), profiler hoặc allocation tracing.

## 7. Khi nào nên thu heap dump?

Heap dump hữu ích khi có bằng chứng về vấn đề bộ nhớ:

- JVM báo OutOfMemoryError: Java heap space.
- Heap usage tăng liên tục sau mỗi test suite.
- Full GC xảy ra dày nhưng heap sau GC vẫn cao.
- Test chậm bất thường cùng với GC pause dài.
- Số lượng object/collection tăng theo số test run.
- Fixture, static cache hoặc listener giữ object sau teardown.
- Cần xác định retained object và GC root.

Không nên mặc định thu heap dump cho mọi test timeout. Heap dump có thể lớn bằng phần đáng kể của heap, cần disk trống và có thể gây pause đáng kể. Khi test chỉ bị chờ lock hoặc socket, thread dump thường cung cấp bằng chứng trực tiếp hơn.

### 7.1. Phân biệt heap pressure với CPU hoặc I/O bottleneck

| Dấu hiệu | Giả thuyết | Bằng chứng tiếp theo |
|---|---|---|
| Heap sau GC tăng qua nhiều run | Object bị giữ lại hoặc workload tăng | Heap dump ở các thời điểm so sánh |
| Full GC liên tục, CPU cao | Allocation pressure hoặc heap quá nhỏ | GC log, JFR, heap occupancy |
| CPU thấp, thread WAITING/BLOCKED | Chờ lock, future hoặc I/O | Thread dump nhiều lần |
| RSS cao nhưng Java heap thấp | Native memory, direct buffer, thread stack hoặc library | NMT, OS memory map, direct buffer metrics |
| Số thread tăng không giảm | Thread leak hoặc executor không đóng | Thread dump và thread count |
| Heap tăng trong một test cụ thể | Fixture/object graph của test giữ reference | Heap dump và test ID/retained path |

RSS (resident set size) không bằng Java heap. Không kết luận memory leak chỉ vì process dùng nhiều RAM; cần tách heap, metaspace, direct/native memory, thread stack và memory-mapped file.

## 8. Thu thập heap dump bằng jcmd

Trước tiên xác định PID và dung lượng disk có thể sử dụng. Sau đó:

```bash
jcmd PID GC.heap_info
jcmd PID GC.heap_dump /path/to/test-worker.hprof
```

Trên Windows, dùng đường dẫn hợp lệ cho máy đang chạy JVM:

```powershell
jcmd PID GC.heap_info
jcmd PID GC.heap_dump D:\test-diagnostics\test-worker.hprof
```

GC.heap_dump có thể gây pause và thường yêu cầu GC để dump các object còn sống theo mặc định; hành vi cụ thể phụ thuộc tùy chọn và JDK. Đọc trợ giúp của đúng runtime:

```bash
jcmd PID help GC.heap_dump
```

Một số JDK hỗ trợ tùy chọn -all để bao gồm cả object không còn reachable tại thời điểm dump. Chỉ dùng khi có lý do phân tích cụ thể vì file có thể lớn hơn. Ghi rõ dump dùng chế độ live hay all để người phân tích hiểu đúng nội dung.

### 8.1. Dùng jmap

Với JDK có jmap, có thể thu dump theo cú pháp:

```bash
jmap -dump:live,format=b,file=heap-live.hprof PID
```

Tùy JDK, live có thể yêu cầu full GC trước khi dump. Lệnh và tùy chọn hỗ trợ thay đổi theo phiên bản. Ưu tiên kiểm tra jmap -h của JDK đang chạy và cân nhắc tác động pause trước khi thực hiện.

### 8.2. Tự động dump khi OutOfMemoryError

Có thể cấu hình JVM để tạo heap dump khi xảy ra OutOfMemoryError:

```bash
java -XX:+HeapDumpOnOutOfMemoryError \
     -XX:HeapDumpPath=./diagnostics \
     -jar test-runner.jar
```

Đối với Maven/Gradle, cần truyền JVM argument đến đúng forked test process hoặc test worker. Đặt option ở JVM khởi chạy build không có nghĩa nó tự động áp dụng cho mọi JVM con.

Kiểm tra:

- Test runner có fork process hay chạy trong daemon?
- JVM argument có được truyền vào forked test JVM không?
- Đường dẫn dump có writable và đủ disk không?
- Nhiều worker có thể cùng OOM và ghi file trùng tên không?
- Artifact upload có chạy được sau khi process OOM không?

Nên dùng tên file duy nhất có run ID, worker ID và timestamp. Đảm bảo storage đủ lớn; heap dump không được tạo ra nếu disk đã cạn.

## 9. Phân tích heap dump

Các công cụ thường dùng:

- **Eclipse Memory Analyzer (MAT):** mở file HPROF, xem histogram, dominator tree, retained heap và paths to GC roots.
- **VisualVM:** quan sát heap/process và hỗ trợ một số luồng phân tích memory.
- **JDK Mission Control (JMC):** phân tích JFR và dữ liệu runtime; JFR hữu ích để hiểu allocation/GC theo thời gian.
- Công cụ profiler/APM nội bộ có khả năng ingest HPROF hoặc liên kết heap telemetry.

### 9.1. Bắt đầu bằng histogram

Histogram cho biết số instance và tổng shallow size theo class. Tìm class có số lượng bất thường:

- byte[], char[] hoặc String tăng mạnh.
- HashMap, ArrayList, queue hoặc cache có quá nhiều entry.
- Object domain như Order, User, TestFixture hoặc Response.
- Class của framework giữ listener, callback hoặc test context.
- Buffer, JSON tree hoặc DOM node lớn.

Shallow size chỉ là kích thước của chính object. Một object nhỏ có thể giữ một graph lớn. Để tìm tác động thật, xem retained heap và dominator tree.

### 9.2. Dominator tree và retained heap

Dominator tree nhóm object theo quan hệ giữ reference. Một object A dominator của object B nếu mọi đường đi từ GC roots đến B đều đi qua A. Nếu loại bỏ A và các reference của nó, B cũng có thể trở thành unreachable.

Retained heap ước lượng lượng heap sẽ được giải phóng nếu object và phần graph chỉ được nó giữ bị thu hồi. Giá trị này hữu ích hơn shallow size khi tìm object giữ một collection lớn.

Ví dụ:

- Một static map giữ 50.000 test fixture.
- Một listener registry giữ reference đến các test context đã hoàn tất.
- Một ThreadLocal giữ object của worker sau khi test kết thúc.
- Một cache không có giới hạn giữ toàn bộ response.

Không xóa object chỉ vì nó đứng đầu dominator tree. Một cache lớn có thể là chủ đích. Cần kiểm tra owner, retention policy, giới hạn và vòng đời mong muốn.

### 9.3. Paths to GC roots

Khi chọn object đáng ngờ, xem đường tham chiếu từ object đến GC root. Các root phổ biến:

- Static field của class.
- Local reference trên stack thread đang sống.
- JNI/global reference.
- Active thread hoặc classloader.
- Reference được giữ bởi framework/runtime.

Ví dụ đường giữ object:

```text
GC Root
  -> static TestRegistry
  -> Map entries
  -> TestExecutionContext
  -> large response body
  -> byte[]
```

Đường này gợi ý registry không loại bỏ context sau khi test hoàn tất. Hãy xác minh lifecycle và owner trước khi sửa. Nếu object được giữ bởi thread stack, kiểm tra thread đó có bị treo hoặc còn chạy sau teardown không.

## 10. Phân biệt heap leak, allocation pressure và native memory

**Memory leak** là object không còn cần cho nghiệp vụ nhưng vẫn reachable nên GC không thể thu hồi. **Allocation pressure** là ứng dụng tạo object nhanh, có thể là hợp lệ nhưng làm GC hoạt động nhiều. **Native memory growth** xảy ra ngoài Java heap, ví dụ direct buffer, native library, thread stack hoặc metaspace.

| Hiện tượng | Cách nhận biết | Công cụ phù hợp |
|---|---|---|
| Object bị giữ lại | Heap sau GC tăng qua các lần chạy; retained path bất thường | Heap dump, MAT |
| Allocation rate cao | Nhiều allocation và GC dù live set ổn định | JFR, GC log, profiler |
| Metaspace tăng | Class/classloader tăng hoặc không được unload | jcmd VM.classloader_stats, NMT |
| Direct buffer tăng | Heap không cao nhưng direct memory/RSS cao | BufferPoolMXBean, NMT |
| Thread stack tăng | Thread count tăng, native memory tăng | Thread dump, OS process metrics |
| Native library leak | RSS tăng nhưng heap không giải thích được | NMT, native profiler, OS tools |

Nếu JVM được khởi động với Native Memory Tracking (NMT), có thể truy vấn:

```bash
jcmd PID VM.native_memory summary
```

NMT phải được bật lúc khởi động JVM, ví dụ bằng -XX:NativeMemoryTracking=summary hoặc detail. Không thể bật hồi tố cho một process đang chạy. NMT có overhead và không theo dõi mọi loại native allocation do thư viện bên ngoài thực hiện.

## 11. Kết hợp thread dump, heap dump và GC log

Một loại dump đơn lẻ thường không đủ để giải thích toàn bộ hiện tượng. Ghép chúng theo cùng timeline:

| Bằng chứng | Câu hỏi trả lời |
|---|---|
| Thread dump | Thread nào đang chạy/chờ và đang ở stack nào? |
| Heap dump | Object nào đang được giữ và ai giữ reference? |
| GC log | GC xảy ra khi nào, pause bao lâu, heap trước/sau GC thế nào? |
| JFR | Allocation, lock contention, thread scheduling và runtime event diễn ra ra sao? |
| OS/process metrics | CPU, RSS, disk, network và thread count thay đổi thế nào? |
| Test report | Test nào đang chạy, attempt nào, assertion cuối cùng là gì? |
| Application/service log | Request nào đang chờ, correlation ID và dependency status? |

Ví dụ: test treo, CPU cao, Full GC lặp lại và heap sau GC tăng liên tục. Thread dump cho thấy test worker vẫn tạo object qua vòng retry. Heap dump cho thấy retry history giữ toàn bộ response body trong một static list. Khi ghép các bằng chứng, nguyên nhân có thể là dữ liệu chẩn đoán tích lũy không giới hạn, thay vì test bị deadlock.

Một ví dụ khác: heap ổn định, CPU thấp, nhiều thread WAITING trong Future.get, còn worker pool không có task tiến triển. Khi đó heap dump có thể không cần thiết; cần điều tra task dependency và executor starvation.

## 12. Thu dump từ test worker trong Maven và Gradle

### 12.1. Maven Surefire/Failsafe

Maven có thể chạy test trong forked JVM. Khi test treo, cần tìm PID của forked JVM, không mặc định dùng PID Maven.

Một số thuộc tính cấu hình fork có thể giúp giữ process và phân biệt worker:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <forkCount>2</forkCount>
        <reuseForks>true</reuseForks>
    </configuration>
</plugin>
```

Đây là cấu hình minh họa cho hai fork. Khi điều tra, ghi PID và mapping fork/test class. reuseForks ảnh hưởng vòng đời JVM và khả năng một worker chạy nhiều test class. Đừng thay cấu hình concurrency trong lúc đang thu bằng chứng nếu việc đó làm hiện tượng biến mất.

### 12.2. Gradle Test worker

Gradle thường dùng process worker riêng cho task Test. Có thể xem process tree để tìm Gradle Test Executor và PID tương ứng. Thread dump phải lấy từ test worker đang giữ test bị treo.

Các JVM argument cho test worker cần được đặt trong cấu hình Test task, ví dụ:

```groovy
tasks.withType(Test).configureEach {
    jvmArgs(
        '-XX:+HeapDumpOnOutOfMemoryError',
        '-XX:HeapDumpPath=build/diagnostics'
    )
}
```

Trong dự án thật, dùng thư mục riêng cho từng worker/run để tránh trùng file. Xác minh task đã áp dụng cấu hình và process worker thực sự nhận JVM arguments.

### 12.3. Giữ process khi cần điều tra

Nếu CI tự động kill process sau timeout, có thể cấu hình bước diagnostic chạy trước bước terminate:

1. Khi test vượt ngưỡng, đánh dấu execution là hung.
2. Thu process metadata và thread dump nhiều lần.
3. Nếu nghi memory, thu heap info/GC log trước khi quyết định heap dump.
4. Upload evidence theo run/worker ID.
5. Sau khi thu xong hoặc hết deadline, terminate process và cleanup.

Không để process treo vô hạn chỉ để giữ bằng chứng. Đặt giới hạn tổng thời gian thu thập và lưu lại lỗi nếu lệnh dump thất bại.

## 13. Quy trình chẩn đoán một test bị treo

1. **Ghi nhận triệu chứng.** Test ID, thời điểm bắt đầu, timeout dự kiến, thời gian đã chờ và trạng thái CI.
2. **Xác định process.** Tìm đúng test JVM/worker PID và command line.
3. **Thu baseline.** CPU, RSS, heap usage, GC activity, thread count và log gần nhất.
4. **Lấy thread dump đầu tiên.** Dùng jcmd PID Thread.print -l hoặc công cụ tương đương.
5. **Lấy thêm dump.** Chụp lại sau vài giây để xác định thread có tiến triển không.
6. **Phân loại trạng thái.** RUNNABLE, BLOCKED, WAITING, TIMED_WAITING, deadlock hoặc JVM chưa thoát.
7. **Đối chiếu dependency.** Database pool, HTTP, browser, message broker, executor và lock.
8. **Kiểm tra memory.** Xem heap/GC; chỉ thu heap dump khi có dấu hiệu memory pressure hoặc retention bất thường.
9. **Phân tích object graph.** Histogram, dominator tree, retained heap và paths to GC roots.
10. **Ghép timeline.** Liên kết dump với test report, logs, JFR và process metrics.
11. **Đề xuất nguyên nhân có bằng chứng.** Phân biệt nguyên nhân đã xác nhận với giả thuyết.
12. **Tạo regression test.** Sau khi sửa, xác minh test kết thúc, resource được giải phóng và không tái diễn.

## 14. Ví dụ điều tra theo tình huống

### 14.1. Test chờ vô hạn ở Future.get

**Triệu chứng:** Một test integration bắt đầu nhưng không có kết quả. CPU thấp.

**Bằng chứng:** Thread dump cho thấy JUnit test thread đang ở FutureTask.get. Hai worker thread trong executor cùng chờ một latch. Log cho thấy callback cần count down latch không được gọi sau khi dependency trả lỗi.

**Hướng xử lý:** Đảm bảo mọi nhánh thành công/thất bại đều hoàn tất future hoặc latch; dùng timeout có ý nghĩa; truyền exception về test thread; bổ sung test cho failure path. Không tăng timeout chỉ để che callback bị bỏ quên.

### 14.2. Nhiều thread BLOCKED trên một monitor

**Triệu chứng:** Suite chạy nhanh với một worker nhưng treo khi tăng concurrency.

**Bằng chứng:** Nhiều test worker BLOCKED trên cùng monitor; một thread giữ lock trong lúc gọi service ngoài. Dump tiếp theo cho thấy owner và stack không thay đổi.

**Hướng xử lý:** Rút network call khỏi critical section, tách state theo test hoặc dùng cấu trúc concurrency an toàn. Thêm test stress có barrier để tái tạo contention.

### 14.3. Heap tăng sau mỗi test class

**Triệu chứng:** Các test đầu chạy bình thường; về cuối worker chậm, Full GC thường xuyên hoặc OOM.

**Bằng chứng:** GC log cho thấy live heap sau GC tăng qua các đợt. Heap dump MAT cho thấy static registry giữ test context và response payload của các class đã hoàn tất.

**Hướng xử lý:** Xóa registry entry khi teardown, giới hạn retention, không giữ response lớn trong lịch sử toàn cục; thêm test chạy lặp nhiều class và kiểm tra heap trend.

### 14.4. Test pass nhưng JVM không kết thúc

**Triệu chứng:** Report ghi tất cả test pass, nhưng Maven/Gradle vẫn chờ.

**Bằng chứng:** Thread dump có non-daemon scheduler và executor worker đang chờ queue; chúng được tạo trong setup nhưng không shutdown.

**Hướng xử lý:** Quản lý executor theo lifecycle của fixture, shutdown trong teardown, chờ termination với timeout và xác minh process thoát sau test.

### 14.5. Heap thấp nhưng process dùng nhiều RAM

**Triệu chứng:** Java heap usage không cao nhưng container gần memory limit.

**Bằng chứng:** RSS lớn, thread count cao hoặc direct buffer/native allocation tăng; heap dump không giải thích được phần RAM.

**Hướng xử lý:** Kiểm tra NMT nếu đã bật, direct buffer pool, thread stack, native library, memory mapping và giới hạn container. Không chỉ tăng Xmx, vì heap lớn hơn có thể khiến tổng RSS vượt giới hạn nhanh hơn.

## 15. Chất lượng và an toàn của evidence

Thread dump có thể để lộ tên thread, class/method nội bộ, URL hoặc định danh được nhúng trong tên thread và stack. Heap dump nhạy cảm hơn vì có thể chứa trực tiếp:

- Tên người dùng, email hoặc dữ liệu test.
- Request/response body và nội dung cache.
- SQL parameter, URL hoặc path nội bộ.
- Session, token hoặc secret nếu ứng dụng lưu chúng trong memory.
- Dữ liệu khách hàng trong object graph.

Heap dump đặc biệt nhạy cảm vì có thể chứa nội dung object ở dạng có thể khôi phục. Không đính kèm dump thô vào ticket công khai hoặc artifact có quyền truy cập rộng.

### 15.1. Quy tắc lưu trữ

- Lưu vào thư mục diagnostic riêng theo test run và worker.
- Đặt quyền truy cập theo nhóm cần điều tra.
- Mã hóa khi lưu và truyền nếu nền tảng hỗ trợ.
- Đặt retention ngắn, có thời hạn xóa.
- Không ghi dump vào repository hoặc commit vào Git.
- Không dùng tên file có dữ liệu cá nhân.
- Ghi kích thước, checksum, timestamp, PID và JDK version.
- Nếu cần chia sẻ bên ngoài, dùng bản đã được xử lý theo quy trình bảo mật; không tự ý chỉnh sửa dump rồi coi đó là bản gốc.

### 15.2. Không để diagnostic làm thay đổi hiện tượng quá nhiều

Thu dump có thể gây pause, GC, I/O và tăng dung lượng disk. Trình tự nên ưu tiên:

1. Thu metadata/process metrics và log.
2. Thu thread dump (thường nhẹ hơn heap dump).
3. Kiểm tra heap info và GC behavior.
4. Chỉ thu heap dump nếu câu hỏi cần phân tích object retention hoặc OOM.

Nếu process đang gần hết disk hoặc memory, heap dump có thể làm tình hình xấu hơn hoặc thất bại giữa chừng. Ghi lại lý do không thu được thay vì tiếp tục gây tải.

## 16. Checklist trước, trong và sau khi thu dump

**Trước khi thu**

- [ ] Đã xác định test ID, Test Run ID, worker và thời điểm bắt đầu treo.
- [ ] Đã xác định đúng PID của forked test JVM hoặc test worker.
- [ ] Đã ghi JDK/JVM version, command line và hệ điều hành.
- [ ] Đã kiểm tra quyền attach và dung lượng disk.
- [ ] Đã ghi CPU, RSS, heap, GC và thread count ban đầu.
- [ ] Đã xác định dump sẽ được lưu ở đâu và ai có quyền truy cập.

**Thread dump**

- [ ] Đã thu ít nhất một thread dump có timestamp.
- [ ] Nếu phù hợp, đã thu nhiều dump cách nhau vài giây.
- [ ] Đã đọc thread state, stack trace, lock owner và deadlock summary.
- [ ] Đã kiểm tra executor, Future, database pool, HTTP/socket và teardown.
- [ ] Đã phân biệt thread chờ hợp lệ với thread không còn tiến triển.

**Heap dump và memory**

- [ ] Có dấu hiệu memory pressure/retention trước khi thu heap dump.
- [ ] Đã cân nhắc pause, full GC, dung lượng file và ảnh hưởng đến test.
- [ ] Đã ghi chế độ live/all, JDK version và thời điểm dump.
- [ ] Đã kiểm tra histogram, dominator tree, retained heap và GC roots.
- [ ] Đã phân biệt heap với native memory, metaspace, direct buffer và thread stack.

**Sau khi thu**

- [ ] Evidence được liên kết với run, worker, PID và test execution.
- [ ] Có checksum/kích thước/timestamp và log về lệnh thu dump.
- [ ] Dump được lưu trong vùng hạn chế quyền và có retention.
- [ ] Timeline được đối chiếu với GC log, JFR, application log và test report.
- [ ] Kết luận phân biệt nguyên nhân xác nhận với giả thuyết.
- [ ] Có regression test hoặc bước xác minh sau khi sửa.

## 17. Quy trình báo cáo chẩn đoán

Một báo cáo ngắn nhưng có thể truy vết nên có:

| Trường | Nội dung |
|---|---|
| Test Run ID | Định danh lần chạy CI |
| Test Execution ID | Test method/invocation bị treo |
| Worker/PID | Worker và process được dump |
| Environment | OS, container, JDK, heap settings |
| Symptom | Test method treo, JVM chưa thoát, CPU cao hoặc OOM |
| Timeline | Mốc bắt đầu, timeout, thời điểm chụp từng dump |
| Thread evidence | Thread name/state, stack frame và lock owner |
| Memory evidence | Heap usage, GC trend, dump size và retained path |
| Other evidence | GC log, JFR, service log, database metrics |
| Finding | Nguyên nhân đã xác nhận và bằng chứng |
| Hypothesis | Giả thuyết chưa xác nhận và cách kiểm tra |
| Follow-up | Fix, owner, regression test và tiêu chí đóng |

Ví dụ kết luận tốt: "Test OrderRepositoryTest#locksDuringCleanup vượt deadline. Ba thread dump cách nhau 5 giây đều cho thấy hai worker BLOCKED trên cùng monitor; owner giữ lock trong lúc chờ HTTP response. Heap sau GC ổn định, nên chưa có bằng chứng memory leak. Cần rút network call khỏi critical section và thêm test chạy song song."

Kết luận như vậy cho biết điều đã quan sát, bằng chứng hỗ trợ và phần chưa được chứng minh. Tránh ghi "JVM bị treo do memory leak" nếu chỉ có một thread dump hoặc chỉ thấy RSS cao.

Chẩn đoán test treo hiệu quả bắt đầu bằng việc xác định đúng process và thu thread dump có timestamp. So sánh nhiều snapshot giúp phát hiện deadlock, lock contention, thread pool starvation và chờ dependency. Khi có dấu hiệu heap pressure hoặc object bị giữ lại, heap dump cùng GC log/JFR cho biết object graph và đường tham chiếu đến GC roots. Gắn mọi bằng chứng với Test Run, worker, PID và test execution, đồng thời kiểm soát quyền truy cập vì dump có thể chứa dữ liệu nhạy cảm. Sau khi sửa, xác minh bằng regression test và kiểm tra lifecycle để process kết thúc đúng cách.
