# Phân tích deadlock bằng thread dump và đồ thị phụ thuộc

Deadlock xảy ra khi một nhóm thread hoặc tác vụ chờ lẫn nhau theo một chu trình mà không thành phần nào có thể tiếp tục để giải phóng tài nguyên. Trong Java, nguyên nhân thường thấy là thứ tự lấy lock không nhất quán, nhưng chu trình chờ cũng có thể đi qua ReentrantLock, semaphore, connection pool, Future, executor hoặc tài nguyên do thư viện quản lý.

Thread dump cho biết thread đang chạy hay chờ, lock nào đang được giữ và thread nào đang chờ. Wait-for graph chuyển thông tin đó thành đồ thị phụ thuộc để nhìn thấy chu trình. Phân tích cần kết hợp nhiều snapshot theo thời gian, trạng thái ứng dụng và giới hạn tài nguyên; một thread ở trạng thái WAITING hoặc BLOCKED riêng lẻ chưa đủ để kết luận deadlock.

## 1. Deadlock là gì?

Deadlock là trạng thái một nhóm thread không thể tiến triển vì mỗi thread đang chờ một điều kiện hoặc tài nguyên chỉ có thể được giải phóng bởi thread khác trong chính nhóm đó. Không thread nào trong chu trình có thể tiếp tục để phá vỡ sự chờ đợi.

Ví dụ kinh điển có hai lock:

- Thread A giữ lock X và chờ lock Y.
- Thread B giữ lock Y và chờ lock X.

A không thể lấy Y cho đến khi B nhả Y. B không thể lấy X cho đến khi A nhả X. Cả hai đều không thể đi đến đoạn code nhả lock.

~~~text
Thread A                 Thread B
--------                 --------
holds Lock X             holds Lock Y
waits for Lock Y  ---->  waits for Lock X
       ^                       |
       |_______________________|
              cycle
~~~

Deadlock có thể giữ một phần thread của ứng dụng bất động trong thời gian dài hoặc vô hạn. Nếu các thread đó phục vụ request, lấy connection hoặc chạy tác vụ nền quan trọng, throughput giảm và queue có thể tăng cho đến khi hệ thống cạn tài nguyên khác.

## 2. Bốn điều kiện cần để deadlock xảy ra

Mô hình kinh điển xác định bốn điều kiện cần. Nếu hệ thống phá vỡ được ít nhất một điều kiện trong mọi đường thực thi liên quan, deadlock theo mô hình đó sẽ không hình thành.

1. **Mutual exclusion:** một tài nguyên chỉ được một thread sử dụng độc quyền tại một thời điểm, ví dụ intrinsic monitor hoặc lock độc quyền.
2. **Hold and wait:** thread đang giữ ít nhất một tài nguyên nhưng tiếp tục chờ tài nguyên khác.
3. **No preemption:** tài nguyên không bị cưỡng chế lấy khỏi owner; owner phải tự nhả.
4. **Circular wait:** tồn tại chu trình thread A chờ tài nguyên của B, B chờ tài nguyên của C, và cuối cùng một thread chờ tài nguyên của A.

Không phải mọi ứng dụng cần chứng minh bốn điều kiện trong mọi tình huống, nhưng đây là khung hữu ích để xem xét cách deadlock hình thành.

### 2.1. Ví dụ thứ tự lock ngược nhau

~~~java
final Object accountLock = new Object();
final Object ledgerLock = new Object();

void updateAccount() {
    synchronized (accountLock) {
        synchronized (ledgerLock) {
            updateBalanceAndLedger();
        }
    }
}

void reconcileLedger() {
    synchronized (ledgerLock) {
        synchronized (accountLock) {
            reconcile();
        }
    }
}
~~~

Nếu hai method chạy đồng thời, thread đầu có thể giữ accountLock và chờ ledgerLock; thread thứ hai giữ ledgerLock và chờ accountLock. Thứ tự lấy lock không thống nhất tạo circular wait.

### 2.2. Deadlock không nhất thiết chỉ có hai thread

Một chu trình có thể gồm nhiều thread:

~~~text
T1 giữ A, chờ B
T2 giữ B, chờ C
T3 giữ C, chờ A

T1 -> T2 -> T3 -> T1
~~~

Khi phân tích production, không nên chỉ tìm cặp thread có stack trace giống nhau. Chu trình có thể đi qua nhiều component, nhiều lock hoặc nhiều loại tài nguyên.

## 3. Deadlock và các trạng thái chờ dễ nhầm

Không phải mọi thread chờ đều bị deadlock. Thread pool worker chờ queue khi không có task, thread chờ socket hoặc thread chờ condition có thể là trạng thái bình thường.

| Hiện tượng | Đặc điểm | Cách phân biệt |
| --- | --- | --- |
| Deadlock | Chu trình phụ thuộc không thể tự phá vỡ | Wait-for graph có cycle với quan hệ owner/waiter thực tế |
| Starvation | Một thread liên tục không lấy được tài nguyên vì thread khác được ưu tiên hoặc chiếm tài nguyên | Không nhất thiết có cycle; một thread có thể vẫn tiến triển |
| Livelock | Các thread vẫn hoạt động nhưng liên tục nhường/đổi trạng thái khiến không có tiến triển hữu ích | CPU có thể vẫn hoạt động, log cho thấy retry hoặc nhường liên tục |
| Thread pool starvation | Task chờ task khác cần worker trong cùng pool, nhưng mọi worker đều bị chiếm | Có thể tạo deadlock logic dù không có monitor lock cycle |
| Slow operation | Một thread chờ I/O hoặc dependency chậm | Owner/dependency có thể tiếp tục sau khi I/O hoàn tất |
| Long lock contention | Nhiều thread chờ cùng lock, owner vẫn chạy và cuối cùng nhả | Không có chu trình chờ khép kín |

### 3.1. BLOCKED, WAITING và TIMED_WAITING

Các trạng thái trong thread dump là manh mối, không phải kết luận:

- **BLOCKED:** thread đang chờ lấy intrinsic monitor, thường là monitor của synchronized block/method.
- **WAITING:** thread đang chờ vô thời hạn một hành động khác, ví dụ Object.wait, Thread.join, LockSupport.park hoặc một số lock/condition.
- **TIMED_WAITING:** thread đang chờ có thời hạn, ví dụ sleep, timed wait, timed join hoặc parkNanos.
- **RUNNABLE:** thread có thể đang chạy hoặc sẵn sàng chạy; trong JVM, một số thao tác native/I/O cũng có thể được báo RUNNABLE.

Một thread ở WAITING có thể là worker idle bình thường. Một thread ở BLOCKED có thể chỉ chờ một lock lâu vì owner đang thực hiện công việc hợp lệ. Hãy kiểm tra lock owner, stack trace, các thread liên quan và sự thay đổi qua các snapshot.

### 3.2. Object.wait khác với chờ monitor

Khi thread gọi Object.wait trong khi đang sở hữu monitor, nó nhả monitor đó và chờ notification/timeout/interruption. Vì vậy, một thread đang WAITING tại Object.wait không tiếp tục giữ chính monitor mà nó đã nhả. Tuy nhiên, nó có thể vẫn giữ các lock khác đã lấy trước đó.

Điều này quan trọng khi xây đồ thị phụ thuộc: không được coi mọi lock xuất hiện gần một lệnh wait là tài nguyên thread vẫn đang giữ. Phải đọc thông tin locked monitors và semantics của API đang chờ.

## 4. Thread dump cung cấp bằng chứng gì?

Thread dump là snapshot của các thread trong JVM tại một thời điểm. Nó thường bao gồm:

- Tên và ID thread.
- Trạng thái thread.
- Stack trace tại thời điểm lấy dump.
- Monitor mà thread đang chờ hoặc đang sở hữu.
- Một số ownable synchronizer đang được giữ.
- Quan hệ chờ/owner mà JVM có thể xác định.
- Thông tin deadlock được JVM phát hiện nếu có.

Thread dump không tự giải thích nguyên nhân nghiệp vụ. Nó cho biết thread đang ở đâu và đang chờ gì; người phân tích cần liên hệ stack trace với code path, lock ordering, resource ownership và trạng thái dependency.

### 4.1. Lấy thread dump bằng jcmd

Trên HotSpot/OpenJDK, có thể dùng:

~~~text
jcmd <pid> Thread.print -l
~~~

Tùy phiên bản JDK, tùy chọn -l bổ sung thông tin lock. Lệnh cần chạy với quyền truy cập phù hợp đến process. Nếu ứng dụng chạy trong container, cần chạy trong đúng namespace hoặc môi trường có thể nhìn thấy PID của JVM.

Một lựa chọn khác:

~~~text
jstack -l <pid>
~~~

Tùy chọn -l yêu cầu thông tin lock bổ sung trong thread dump. Cú pháp và quyền truy cập phụ thuộc JDK/OS; hãy dùng công cụ đi kèm runtime đang chạy.

### 4.2. SIGQUIT trên Linux/Unix

Với HotSpot trên Unix-like systems, gửi SIGQUIT tới JVM thường yêu cầu JVM ghi thread dump ra standard output/error của process. Cách thu thập log phụ thuộc cách service quản lý stdout/stderr và container logging.

Không gửi tín hiệu tùy tiện khi chưa biết log destination hoặc quy trình vận hành. Dùng jcmd thường dễ kiểm soát và ít gây nhầm lẫn hơn.

### 4.3. Lấy nhiều snapshot

Một snapshot chỉ cho biết trạng thái tại một thời điểm. Để phân biệt deadlock với lock contention hoặc I/O chậm, thường cần lấy nhiều thread dump cách nhau vài giây hoặc theo khoảng phù hợp với thời gian xử lý.

So sánh:
- Thread nào vẫn ở cùng stack frame?
- Thread nào vẫn chờ cùng lock?
- Owner của lock có thay đổi không?
- Có thread nào tiến triển và nhả lock không?
- Queue depth, request latency và dependency metrics thay đổi ra sao?

Nếu một chu trình lock owner/waiter không thay đổi qua nhiều snapshot và JVM báo deadlock, bằng chứng rất mạnh. Nếu owner vẫn chạy và stack tiến triển, có thể chỉ là critical section dài.

Không nên lấy dump liên tục với tần suất cao trong production mà không cân nhắc overhead, dung lượng log và quy trình bảo vệ dữ liệu.

## 5. Đọc một thread dump

Một đoạn thread dump minh họa:

~~~text
"worker-A" #41 prio=5 tid=0x... BLOCKED
   java.lang.Thread.State: BLOCKED (on object monitor)
    at com.example.AccountService.reconcile(AccountService.java:42)
    - waiting to lock <0x00000001> (a java.lang.Object)
    - locked <0x00000002> (a java.lang.Object)

"worker-B" #42 prio=5 tid=0x... BLOCKED
   java.lang.Thread.State: BLOCKED (on object monitor)
    at com.example.LedgerService.update(LedgerService.java:77)
    - waiting to lock <0x00000002> (a java.lang.Object)
    - locked <0x00000001> (a java.lang.Object)
~~~

Cách đọc:

- worker-A đang chờ object monitor 0x00000001 và đang giữ 0x00000002.
- worker-B đang chờ object monitor 0x00000002 và đang giữ 0x00000001.
- Hai quan hệ tạo thành chu trình.

ID object trong thread dump là định danh phục vụ chẩn đoán tại snapshot đó, không phải địa chỉ native pointer ổn định để dùng giữa nhiều lần dump. Không so sánh lock ID giữa các lần chạy như một định danh toàn cục.

### 5.1. Tìm dòng waiting to lock

Với intrinsic monitor, các dòng như waiting to lock và locked giúp xác định monitor đang chờ và monitor thread đang giữ. Tên dòng có thể thay đổi theo phiên bản JDK và định dạng dump.

Đọc đồng thời stack trace để biết thread đang chờ ở method nào và lock được lấy từ code path nào. Stack frame trên cùng thường là điểm đang chờ; các frame bên dưới cho biết call chain dẫn đến đó.

### 5.2. Tìm dòng parking to wait for

Các lock như ReentrantLock thường dựa trên AbstractQueuedSynchronizer và LockSupport.park. Thread dump có thể thể hiện thread WAITING hoặc TIMED_WAITING cùng stack frame trong LockSupport, AQS hoặc ConditionObject.

Trong trường hợp này, cần đọc phần ownable synchronizers để tìm synchronizer đang được thread sở hữu, và xem thread nào đang chờ lấy nó. Không phải mọi parking đều là deadlock: worker idle, semaphore waiter và condition wait cũng có thể park bình thường.

### 5.3. Phân biệt lock owner với thread tạo lock

Thread sở hữu lock tại thời điểm dump là thread đang giữ quyền đồng bộ. Nó có thể không phải thread đã tạo object lock. Việc object được khởi tạo ở đâu không cho biết ai đang giữ nó hiện tại.

Khi điều tra, tập trung vào quan hệ ownership tại thời điểm chờ, sau đó lần ngược stack trace và code để tìm đường lấy lock.

## 6. Xây dựng wait-for graph

Wait-for graph biểu diễn quan hệ phụ thuộc. Cách đơn giản nhất là dùng thread làm node và vẽ cạnh từ thread đang chờ đến thread sở hữu tài nguyên mà nó cần.

~~~text
T1 --waits for lock owned by--> T2
T2 --waits for lock owned by--> T3
T3 --waits for lock owned by--> T1
~~~

Chu trình T1 -> T2 -> T3 -> T1 cho thấy circular wait. Nếu quan hệ chờ và ownership chính xác, không có thread nào trong chu trình có thể tiếp tục để giải phóng lock.

### 6.1. Resource allocation graph

Có thể dùng đồ thị hai loại node:
- Thread/task node.
- Resource/lock node.

Cạnh request đi từ thread đến resource. Cạnh assignment đi từ resource đến owner thread.

~~~text
T1 --> Lock B --> T2 --> Lock C --> T3 --> Lock A --> T1
       request    owner  request    owner  request    owner
~~~

Với resource có nhiều instance, chẳng hạn connection pool có 20 connection, cần mô hình số instance và số owner. Một chu trình trong đồ thị đơn giản không phải lúc nào cũng đủ chứng minh deadlock nếu resource có nhiều instance hoặc có cơ chế preemption/timeout. Phải xét semantics của resource.

### 6.2. Ví dụ bảng phụ thuộc

| Thread | Đang giữ | Đang chờ | Chờ owner |
| --- | --- | --- | --- |
| T1 | AccountLock | LedgerLock | T2 |
| T2 | LedgerLock | AuditLock | T3 |
| T3 | AuditLock | AccountLock | T1 |

Đồ thị:

~~~text
T1 -> T2 -> T3 -> T1
~~~

Khi đã có chu trình, hãy tìm code path tạo ra thứ tự lấy lock đó. Không chỉ thay timeout để làm chu trình biến mất khỏi dashboard; cần loại bỏ hoặc kiểm soát nguyên nhân.

### 6.3. Đồ thị phụ thuộc rộng hơn monitor

Trong hệ thống thực tế, dependency có thể gồm:
- Intrinsic monitor.
- ReentrantLock hoặc ReadWriteLock.
- Semaphore permit.
- Connection pool slot.
- Executor worker.
- Future/CompletionStage.
- Latch, barrier hoặc condition.
- Native lock hoặc resource do thư viện quản lý.

Một thread có thể chờ connection trong khi giữ lock; thread giữ connection lại chờ một Future cần worker; worker đó chờ lock đầu tiên. Chu trình có thể đi qua nhiều loại resource, không chỉ monitor.

## 7. Deadlock qua ReentrantLock và ownable synchronizer

ReentrantLock cung cấp lock độc quyền có thể kiểm soát bằng try/finally và hỗ trợ timed/interruptible acquisition. Nó không tự ngăn deadlock nếu code lấy nhiều lock theo thứ tự không nhất quán.

~~~java
final ReentrantLock accountLock = new ReentrantLock();
final ReentrantLock ledgerLock = new ReentrantLock();

void updateAccount() {
    accountLock.lock();
    try {
        ledgerLock.lock();
        try {
            updateBalanceAndLedger();
        } finally {
            ledgerLock.unlock();
        }
    } finally {
        accountLock.unlock();
    }
}

void reconcileLedger() {
    ledgerLock.lock();
    try {
        accountLock.lock();
        try {
            reconcile();
        } finally {
            accountLock.unlock();
        }
    } finally {
        ledgerLock.unlock();
    }
}
~~~

Ví dụ vẫn có lock ordering ngược. Việc unlock trong finally bảo đảm release khi method kết thúc bằng exception, nhưng không phá được deadlock trong lúc hai thread đang chờ nhau.

### 7.1. Thread dump với ownable synchronizer

ReentrantLock và một số synchronizer khác được JVM nhận diện là ownable synchronizers. Thread dump có thể liệt kê synchronizer mà thread đang sở hữu và thread đang chờ.

Khi phân tích:
1. Tìm thread WAITING/TIMED_WAITING trong AQS hoặc LockSupport.
2. Tìm phần locked ownable synchronizers.
3. Ghép synchronizer đang chờ với owner thread.
4. Dựng cạnh trong wait-for graph.
5. Kiểm tra chu trình và đối chiếu snapshot kế tiếp.

Không kết luận rằng mọi thread WAITING trong LockSupport đều deadlock. Semaphore, queue, executor và condition cũng sử dụng parking.

### 7.2. Dùng tryLock có timeout

Nếu không thể thiết kế thứ tự lock đơn giản, timed acquisition có thể giúp tránh chờ vô hạn:

~~~java
boolean acquired = accountLock.tryLock(100, TimeUnit.MILLISECONDS);
if (!acquired) {
    return false;
}
try {
    // Thực hiện phần cần accountLock.
} finally {
    accountLock.unlock();
}
~~~

Timeout biến chờ vô hạn thành một kết quả có thể xử lý, nhưng không tự sửa race hoặc logic nghiệp vụ. Khi acquisition thất bại, ứng dụng cần rollback phần đã thực hiện, trả các resource đã lấy và quyết định retry có backoff hay báo lỗi. Không retry ngay lập tức trong vòng lặp bận.

### 7.3. lockInterruptibly

ReentrantLock.lockInterruptibly cho phép thread bị interrupt trong lúc chờ lock. Đây là một lựa chọn khi lifecycle có cơ chế cancellation.

~~~java
try {
    accountLock.lockInterruptibly();
    try {
        updateAccount();
    } finally {
        accountLock.unlock();
    }
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    cancelOperation();
}
~~~

Interruption chỉ có tác dụng nếu code và API chờ hỗ trợ nó. Không giả định interrupt sẽ cưỡng chế lấy lock khỏi owner hoặc dừng native call không phản hồi.

## 8. Deadlock qua executor và Future

Không cần monitor cycle mới có thể khiến hệ thống không tiến triển. Thread pool starvation xảy ra khi các worker đang chạy chờ task khác được submit vào cùng pool, trong khi không còn worker rảnh để chạy task con.

Ví dụ pool có một worker:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(1);

Future<Integer> parent = executor.submit(() -> {
    Future<Integer> child = executor.submit(() -> 42);
    return child.get();
});
~~~

Task cha chiếm worker duy nhất rồi chờ Future con. Task con nằm trong queue và không thể chạy vì worker đang bị task cha giữ. Đây là deadlock logic do worker dependency.

### 8.1. Nhận diện trong thread dump

Thread dump có thể cho thấy worker đang chờ Future.get hoặc CompletableFuture.join trong khi queue có task chưa chạy. Thread dump không phải lúc nào cũng thể hiện đầy đủ cạnh từ Future đến task đang nằm trong queue; cần bổ sung executor metrics, task submission logs và quan hệ parent/child.

Dấu hiệu:
- Active worker bằng maximum.
- Worker stack dừng ở Future.get, join hoặc blocking wait.
- Queue có task cần hoàn tất để Future được resolve.
- Không có worker rảnh để xử lý task con.
- Completion rate giảm về 0 trong khi queue còn task.

### 8.2. Cách phòng tránh

- Tránh blocking wait cho task con trong cùng bounded pool.
- Dùng composition bất đồng bộ thay vì gọi get/join bên trong worker.
- Tách executor cho dependency hoặc loại task khác nhau.
- Đảm bảo worker capacity đủ cho cấu trúc dependency nếu vẫn phải blocking.
- Không để task cha giữ lock hoặc connection trong lúc chờ task con.
- Theo dõi active worker, queue depth, task age và completion rate.

Tăng pool size có thể che triệu chứng trong một cấu hình, nhưng nếu task lồng nhau không giới hạn hoặc mọi worker đều có thể chờ nhau, deadlock có thể xuất hiện lại.

## 9. Deadlock qua connection pool và semaphore

Một request có thể giữ connection DB rồi chờ một permit khác; request khác giữ permit đó nhưng chờ connection DB. Đây là circular wait giữa hai pool tài nguyên.

Ví dụ:
- T1 lấy DB connection, sau đó chờ semaphore S.
- T2 lấy semaphore S, sau đó chờ DB connection.
- Pool DB hết connection vì T1/T2 hoặc các thread tương tự đang giữ chúng.
- Không thread nào tiến triển để trả resource.

### 9.1. Phân tích thứ tự acquire

Với mỗi request path, liệt kê thứ tự:
1. Acquire permit.
2. Lấy connection.
3. Lấy lock.
4. Gọi downstream.
5. Chờ Future/callback.
6. Release từng tài nguyên.

So sánh thứ tự giữa các path có thể chạy đồng thời. Nếu path A lấy resource X rồi Y, path B lấy Y rồi X, có nguy cơ circular wait.

### 9.2. Không giữ resource khi chờ I/O không liên quan

Giải phóng connection sau query trước khi gọi HTTP nếu transaction semantics cho phép. Không giữ lock trong lúc chờ remote service. Không giữ permit CPU trong khi chờ network. Giảm thời gian giữ resource giúp giảm khả năng hình thành chu trình và tăng capacity.

### 9.3. Timeout của pool không phải giải pháp đầy đủ

Connection acquisition timeout hoặc semaphore timeout có thể giúp thread thoát khỏi một số trạng thái chờ. Nhưng nếu timeout dẫn đến retry ngay lập tức hoặc resource không được trả trong finally, hệ thống vẫn có thể quá tải hoặc deadlock theo cách khác.

Timeout cần được phối hợp với deadline tổng, retry limit, backoff và cleanup. Khi acquisition thất bại, release mọi resource đã lấy trước đó theo đúng ownership.

## 10. Dùng ThreadMXBean để phát hiện deadlock

Java Management API cung cấp ThreadMXBean để tìm deadlock trong các thread mà JVM quản lý.

~~~java
ThreadMXBean threadMXBean =
        ManagementFactory.getThreadMXBean();

long[] deadlockedIds = threadMXBean.findDeadlockedThreads();

if (deadlockedIds != null) {
    ThreadInfo[] infos =
            threadMXBean.getThreadInfo(deadlockedIds, true, true);

    for (ThreadInfo info : infos) {
        logDeadlockedThread(info);
    }
}
~~~

findDeadlockedThreads tìm chu trình deadlock liên quan đến object monitors và ownable synchronizers mà JVM có thể theo dõi. findMonitorDeadlockedThreads chỉ tập trung vào object monitor. Phương thức có thể trả null nếu không tìm thấy deadlock tại thời điểm kiểm tra.

ThreadMXBean là snapshot, không thay thế thread dump và không phát hiện mọi dạng phụ thuộc nghiệp vụ hoặc deadlock ở hệ thống ngoài JVM. Nó có thể không biết một request đang chờ quota của dịch vụ bên ngoài hoặc một task trong queue sẽ không bao giờ được schedule.

### 10.1. Bật kiểm tra định kỳ

Có thể chạy kiểm tra định kỳ với tần suất vừa phải và phát cảnh báo khi tìm thấy deadlock. Không cần poll quá dày; deadlock monitor và thread dump đều có chi phí. Nên ghi thread ID, tên, trạng thái, lock owner và stack trace, đồng thời gắn với timestamp và instance ID.

Nếu phát hiện deadlock:
- Chụp thread dump đầy đủ.
- Ghi lại metrics của executor, connection pool và dependency.
- Giữ snapshot để phân tích sau sự cố.
- Không tự động restart mọi instance nếu chưa có policy phục hồi và bảo toàn dữ liệu.

### 10.2. Giới hạn với virtual threads

Hỗ trợ giám sát virtual thread và cách các công cụ hiển thị chúng thay đổi theo phiên bản JDK. Một số API quản lý thread truyền thống được thiết kế quanh platform thread; không giả định mọi virtual thread đều xuất hiện đầy đủ trong cùng một giao diện ThreadMXBean hoặc dump cũ.

Với workload virtual thread, dùng công cụ hỗ trợ đúng phiên bản JDK, JFR và các metric của executor/ứng dụng. Phân tích dependency vẫn cần bổ sung thông tin semaphore, connection pool, queue và task lifecycle.

## 11. Quy trình điều tra deadlock trong production

Một quy trình có thể lặp lại:

1. **Xác định triệu chứng:** request timeout, throughput giảm, pool cạn, queue tăng hoặc health check không phản hồi.
2. **Ghi nhận phạm vi:** instance, endpoint, tenant, thời điểm bắt đầu và mức ảnh hưởng.
3. **Thu thập metrics:** thread count/state, active pool, queue depth, connection pending, CPU, RSS và latency.
4. **Lấy thread dump:** dùng jcmd hoặc công cụ tương ứng trên đúng JVM.
5. **Lấy snapshot tiếp theo:** xác định thread/lock nào đứng yên và owner có thay đổi không.
6. **Tìm lock owner/waiter:** đọc waiting-to-lock, locked monitors và ownable synchronizers.
7. **Dựng wait-for graph:** nối thread đang chờ đến owner hoặc resource cần thiết.
8. **Tìm cycle:** xác minh chu trình có thể khép kín và không có thread nào trong cycle tiến triển.
9. **Mở rộng dependency graph:** bổ sung Future, executor queue, semaphore, connection pool và native resource.
10. **Liên kết với code:** lần stack trace về call site và thứ tự acquire resource.
11. **Chọn biện pháp phục hồi:** rollback/retry có giới hạn, dừng nhận task, restart có kiểm soát hoặc failover theo runbook.
12. **Sửa nguyên nhân:** lock ordering, resource lifecycle, task composition hoặc concurrency limit.
13. **Tái hiện và kiểm thử:** tạo tải cạnh tranh có kiểm soát, xác nhận cycle không còn.
14. **Theo dõi sau deploy:** xác nhận latency, queue, pool và deadlock alert trở về baseline.

### 11.1. Không chỉ restart mà bỏ qua bằng chứng

Restart có thể giải phóng các thread bị deadlock và khôi phục service tạm thời. Nhưng nó làm mất thread state và có thể xóa bằng chứng quan trọng. Nếu vận hành cho phép, hãy thu thập dump, metrics và log trước khi restart.

Với deadlock ảnh hưởng availability nghiêm trọng, runbook có thể ưu tiên phục hồi nhanh. Tuy vậy, nên tự động thu thập diagnostic artifact trước hoặc song song nếu không làm chậm phục hồi.

## 12. Biện pháp phòng ngừa deadlock

### 12.1. Thứ tự lock toàn cục

Định nghĩa thứ tự lấy lock thống nhất. Ví dụ, mọi đường code phải lấy AccountLock trước LedgerLock. Không có method nào được phép đảo thứ tự.

Có thể gán thứ hạng cho lock:
- Lock rank 10: account.
- Lock rank 20: ledger.
- Lock rank 30: audit.

Code chỉ được lấy lock có rank cao hơn lock đang giữ. Quy ước này dễ review và có thể được kiểm tra bằng assertion trong môi trường test/debug.

### 12.2. Giảm số lock lồng nhau

Nếu có thể, chỉ giữ một lock tại một thời điểm. Chia nhỏ critical section, copy dữ liệu cần thiết dưới lock rồi thực hiện I/O ngoài lock. Không gọi callback hoặc code bên ngoài khi đang giữ lock nếu không kiểm soát được hành vi của callback.

### 12.3. Dùng tryLock và timeout có kiểm soát

Timed tryLock có thể tránh chờ vô hạn. Khi thất bại, code cần rollback phần đã làm và trả resource đã lấy. Dùng backoff/jitter nếu retry; tránh vòng lặp spin liên tục làm CPU tăng.

### 12.4. Giảm hold-and-wait

Nếu cần nhiều resource, cân nhắc:
- Acquire tất cả theo thứ tự cố định.
- Kiểm tra capacity trước rồi acquire theo một transaction có rollback.
- Giải phóng resource hiện có trước khi chờ resource tiếp theo.
- Chuyển công việc sang state machine hoặc async composition để không giữ worker/lock trong lúc chờ.

Không thể áp dụng một cách chung cho mọi resource; cần tuân thủ transaction semantics và ownership.

### 12.5. Dùng timeout ở ranh giới tài nguyên

Đặt timeout cho lock, connection acquisition, semaphore, Future và I/O. Timeout làm failure hữu hạn và giúp hệ thống thoát khỏi một số chu trình, nhưng phải có xử lý lỗi, cleanup và deadline tổng. Một timeout không đúng có thể biến deadlock thành retry storm.

## 13. Kiểm thử deadlock và lock ordering

Unit test đơn luồng thường không phát hiện deadlock. Cần test cạnh tranh có kiểm soát:

- Dùng CountDownLatch hoặc CyclicBarrier để đưa hai thread đến điểm trước khi lấy lock thứ hai.
- Khởi chạy các đường code có thứ tự acquire ngược nhau.
- Dùng timeout cho test để test suite không treo vô hạn.
- Khi timeout, lấy thread dump để lưu bằng chứng.
- Kiểm tra thứ tự lock mới bằng nhiều lần chạy và tải song song.
- Kiểm thử exception để xác nhận lock luôn được release trong finally.
- Kiểm thử cancellation và shutdown khi thread đang chờ lock hoặc resource.

Ví dụ minh họa test có chủ đích tạo thứ tự đảo ngược:

~~~java
CountDownLatch bothHaveFirstLock = new CountDownLatch(2);

Runnable pathA = () -> {
    synchronized (lockA) {
        bothHaveFirstLock.countDown();
        await(bothHaveFirstLock);
        synchronized (lockB) {
            workA();
        }
    }
};

Runnable pathB = () -> {
    synchronized (lockB) {
        bothHaveFirstLock.countDown();
        await(bothHaveFirstLock);
        synchronized (lockA) {
            workB();
        }
    }
};
~~~

Đây là ví dụ minh họa lỗi, không phải code production. Hai thread cùng giữ lock đầu rồi chờ lock còn lại. Test thực tế nên chạy trong process test riêng hoặc có watchdog và thu thập dump khi timeout, vì thread bị deadlock không thể tự kết thúc.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| Thread ở BLOCKED chắc chắn deadlock | Có thể chỉ chờ owner đang làm việc; cần tìm cycle |
| Thread ở WAITING là bị kẹt | Worker idle hoặc condition wait có thể bình thường |
| Chỉ synchronized mới deadlock | ReentrantLock, semaphore, pool, Future và resource ngoài JVM cũng có thể tạo cycle |
| Thread dump một lần đủ kết luận | Nhiều snapshot giúp phân biệt chờ tạm thời và trạng thái không tiến triển |
| try/finally ngăn deadlock | Nó bảo đảm unlock khi thoát scope, không phá cycle trong lúc chờ |
| Tăng thread pool size luôn giải quyết | Có thể chỉ che starvation và tăng memory/CPU contention |
| Timeout tự sửa deadlock | Timeout cần rollback, cleanup và retry có giới hạn |
| Restart là root-cause fix | Restart thường chỉ phục hồi tạm thời và làm mất bằng chứng |
| Không có monitor deadlock nghĩa là hệ thống không deadlock | Deadlock qua Future, pool, semaphore hoặc dependency nghiệp vụ có thể không được monitor phát hiện |

## 15. Checklist vận hành

- [ ] Ghi nhận thời điểm bắt đầu, instance và request bị ảnh hưởng.
- [ ] Thu thập thread count, thread state, executor queue và connection pool metrics.
- [ ] Lấy thread dump bằng jcmd hoặc công cụ đúng runtime.
- [ ] Lấy snapshot tiếp theo để xác định thread và lock có tiến triển không.
- [ ] Tìm waiting-to-lock, locked monitors và ownable synchronizers.
- [ ] Dựng wait-for graph từ owner/waiter, không suy luận chỉ từ tên method.
- [ ] Kiểm tra chu trình và semantics của từng resource.
- [ ] Mở rộng đồ thị sang Future, executor queue, semaphore và connection pool.
- [ ] Bảo toàn diagnostic artifact trước khi restart nếu có thể.
- [ ] Sửa lock ordering hoặc resource dependency và thêm test cạnh tranh.
- [ ] Đo lại latency, queue depth, pool wait và deadlock detection sau deploy.

## 16. Nguyên tắc thực hành

- Đọc thread dump cùng trạng thái lock owner/waiter và stack trace.
- Dùng nhiều snapshot để xác nhận trạng thái không tiến triển.
- Dựng wait-for graph cho cả lock và tài nguyên hữu hạn khác.
- Tìm chu trình thay vì chỉ đếm thread BLOCKED hoặc WAITING.
- Phân biệt deadlock với starvation, livelock, pool starvation và I/O chậm.
- Duy trì thứ tự lấy lock nhất quán trên mọi code path.
- Không giữ lock, connection hoặc permit khi chờ công việc không liên quan.
- Dùng tryLock/timeout/interruption khi semantics cho phép và luôn rollback/cleanup.
- Tránh blocking wait cho task con trong cùng bounded executor.
- Dùng ThreadMXBean và JFR như nguồn chẩn đoán bổ sung, không thay phân tích dependency.
- Thu thập dump và metrics trước khi restart nếu tình huống vận hành cho phép.
- Kiểm thử cạnh tranh, exception, cancellation và shutdown để xác nhận không tạo lại cycle.

Deadlock được chẩn đoán bằng cách nối trạng thái chờ với tài nguyên và owner thực tế. Thread dump cung cấp snapshot của stack, trạng thái và lock; wait-for graph làm rõ chu trình; metrics và nhiều snapshot xác nhận hệ thống có tiến triển hay không. Khi đã tìm thấy cycle, sửa thứ tự acquire hoặc thiết kế dependency, giảm thời gian giữ resource và kiểm thử lại dưới tải sẽ xử lý nguyên nhân bền vững hơn việc chỉ tăng thread hoặc restart process.
