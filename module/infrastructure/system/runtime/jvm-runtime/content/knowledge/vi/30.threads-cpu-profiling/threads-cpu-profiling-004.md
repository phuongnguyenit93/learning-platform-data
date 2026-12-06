# Nhận diện BLOCKED, park, wait và tranh chấp khóa

Một thread chưa hoàn tất công việc có thể đang chờ vào một synchronized block, đợi điều kiện bằng Object.wait(), được park bởi LockSupport/AQS, hoặc đang chờ một tài nguyên bên ngoài. Các trạng thái này có thể trông giống nhau ở mức request latency, nhưng khác nhau về cơ chế, lock ownership và cách đánh thức thread.

Trong Java, BLOCKED có nghĩa hẹp: thread đang chờ lấy intrinsic monitor để vào hoặc tiếp tục một synchronized region. WAITING và TIMED_WAITING mô tả những dạng chờ khác như Object.wait(), Thread.join(), LockSupport.park() hoặc sleep. Các lock explicit như ReentrantLock thường dùng AQS và LockSupport.park() để đưa thread vào trạng thái chờ; do đó thread chờ ReentrantLock thường xuất hiện là WAITING/TIMED_WAITING thay vì BLOCKED.

Phân biệt chính xác giúp tìm đúng lock owner, hiểu khi nào monitor được nhả và lấy lại, phát hiện lock contention/deadlock, đồng thời tránh nhầm park/wait với I/O. Cần kết hợp thread dump, CPU time, JFR events và metrics ứng dụng trong cùng khoảng thời gian.

Bài học thuộc chương **Phân tích luồng và CPU** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cơ chế monitor, wait/notify, park/unpark, explicit locks, tranh chấp khóa, các dạng đình trệ và quy trình điều tra bằng công cụ JVM.

## 1. Phân biệt các trạng thái chờ

### 1.1 BLOCKED

Thread ở trạng thái BLOCKED khi đang chờ lấy intrinsic monitor lock để vào một synchronized method/block, hoặc phải lấy lại monitor sau khi được đánh thức từ Object.wait().

Ví dụ:

~~~java
private final Object lock = new Object();

void update() {
    synchronized (lock) {
        updateSharedState();
    }
}
~~~

Nếu thread A đang giữ monitor lock và thread B gọi update(), B phải đợi monitor. Thread B có thể xuất hiện là BLOCKED. Khi A thoát synchronized region hoặc nhả monitor, một thread đang chờ có thể lấy được monitor.

BLOCKED không có nghĩa thread đang bị chặn bởi mọi loại I/O hay mọi lock implementation. Đây là trạng thái Java gắn với intrinsic monitor.

### 1.2 WAITING

Thread ở WAITING khi chờ một hành động khác mà không có timeout. Các trường hợp thường gặp:

- Object.wait() không timeout.
- Thread.join() không timeout.
- LockSupport.park() không timeout.

Thread ở WAITING không nhất thiết giữ CPU. Với Object.wait(), thread đã nhả monitor mà nó gọi wait trên đó. Với LockSupport.park(), thread được park cho tới khi có permit, interrupt hoặc một tình huống khiến park trả về.

### 1.3 TIMED_WAITING

Thread ở TIMED_WAITING khi chờ có thời hạn. Ví dụ:

- Thread.sleep(duration).
- Object.wait(timeout).
- Thread.join(timeout).
- LockSupport.parkNanos() hoặc parkUntil().
- Một số thao tác timed acquire trong concurrent utilities.

Khi hết timeout, thread đủ điều kiện chạy tiếp nhưng vẫn cần scheduler cấp CPU và có thể phải lấy lại lock trước khi tiếp tục.

### 1.4 RUNNABLE không đồng nghĩa đang chạy

RUNNABLE có thể gồm thread đang thực thi hoặc sẵn sàng chạy. Một số native I/O path cũng có thể được biểu diễn là RUNNABLE. Vì vậy, không suy ra CPU utilization từ Thread.State một cách độc lập.

### 1.5 Bảng đối chiếu

| Trạng thái/cơ chế | Vì sao thread dừng tiến triển? | Có giữ monitor đang chờ không? | Cách tiếp tục |
|---|---|---|---|
| BLOCKED | Chờ intrinsic monitor | Không sở hữu monitor đang tranh chấp | Lấy được monitor sau khi owner nhả |
| Object.wait | Chờ notify/notifyAll, interrupt hoặc timeout | Nhả monitor đã gọi wait | Được đánh thức rồi phải reacquire monitor |
| LockSupport.park | Chờ permit, interrupt hoặc return condition | Không tự động nhả monitor khác | unpark cấp permit; sau đó thread được schedule |
| Thread.sleep | Chờ hết thời gian hoặc interrupt | Giữ các monitor đang sở hữu | Hết thời gian hoặc interrupt |
| I/O blocking | Chờ hệ điều hành/peer/device | Không tự nhả các monitor Java đang giữ | I/O hoàn tất, timeout hoặc lỗi |

Một thread đang chờ I/O bên trong synchronized block vẫn có thể giữ monitor và khiến thread khác BLOCKED. Đây là nguyên nhân phổ biến khiến một thao tác chậm bên ngoài làm lan truyền contention trong ứng dụng.

## 2. Intrinsic monitor và synchronized

### 2.1 Mỗi object có monitor

Từ góc nhìn ngôn ngữ Java, mỗi object có thể được dùng làm monitor cho synchronized. Khi thread vào synchronized block trên object, nó phải sở hữu monitor đó. Cùng một monitor chỉ có một owner tại một thời điểm.

~~~java
private final Object stateLock = new Object();
private int count;

void increment() {
    synchronized (stateLock) {
        count++;
    }
}
~~~

Các thread gọi increment() lần lượt vào critical section được bảo vệ bởi stateLock. Phần code ngoài synchronized có thể chạy song song; phần critical section trên cùng monitor được tuần tự hóa.

### 2.2 synchronized method

Synchronized instance method khóa monitor của this:

~~~java
public synchronized void refresh() {
    // bảo vệ bởi monitor của this
}
~~~

Synchronized static method khóa đối tượng Class tương ứng:

~~~java
public static synchronized void reload() {
    // bảo vệ bởi monitor của ReloadService.class
}
~~~

Hai loại monitor này khác nhau. Một instance synchronized method không tự động khóa cùng monitor với static synchronized method của class đó.

### 2.3 Reentrant monitor

Intrinsic monitor có tính reentrant: thread đang sở hữu monitor có thể vào lại synchronized region trên cùng monitor mà không tự deadlock. Mỗi lần vào lồng nhau làm tăng mức sở hữu; monitor được nhả khi số lần exit tương ứng hoàn tất.

~~~java
synchronized (stateLock) {
    updateInternal(); // updateInternal cũng có thể synchronized trên stateLock
}
~~~

Reentrancy không cho phép thread khác cùng lúc vào critical section. Nó chỉ cho phép owner hiện tại vào lại monitor.

### 2.4 Monitor được nhả ở đâu?

Monitor được nhả khi thread thoát synchronized method/block tương ứng, dù thoát bình thường hay do exception. Monitor không tự nhả khi thread:

- Gọi Thread.sleep() bên trong synchronized.
- Thực hiện blocking I/O bên trong synchronized.
- Gọi một method chậm không thoát khỏi synchronized region.

Giữ monitor trong lúc sleep hoặc I/O có thể khiến nhiều thread khác bị BLOCKED trong toàn bộ thời gian chờ.

### 2.5 Critical section nên ngắn và có phạm vi rõ

~~~java
Result result;
synchronized (stateLock) {
    Snapshot snapshot = copyState();
    result = calculateSmallResult(snapshot);
}
sendToRemoteService(result);
~~~

Ví dụ này đưa thao tác remote ra ngoài monitor. Cần bảo đảm snapshot đủ nhất quán theo yêu cầu nghiệp vụ; không thể di chuyển code ra ngoài lock một cách máy móc nếu nó phụ thuộc invariant cần được bảo vệ.

## 3. Object.wait(), notify() và notifyAll()

### 3.1 wait phải được gọi khi đang sở hữu monitor

Object.wait() phải được gọi bởi thread đang sở hữu monitor của object. Nếu không, JVM ném IllegalMonitorStateException.

~~~java
synchronized (queue) {
    while (queue.isEmpty()) {
        queue.wait();
    }
    return queue.remove();
}
~~~

Khi gọi wait(), thread thêm mình vào wait set của object và nhả monitor đó. Thread khác có thể lấy monitor, thay đổi điều kiện và gọi notify/notifyAll.

### 3.2 notify không chuyển monitor ownership

~~~java
synchronized (queue) {
    queue.add(item);
    queue.notifyAll();
}
~~~

notify() đánh thức một thread đang chờ trong wait set; notifyAll() đánh thức tất cả thread đang chờ. Thread được đánh thức chưa sở hữu monitor ngay lập tức. Nó phải đợi notifier thoát synchronized region và sau đó cạnh tranh để reacquire monitor.

Vì vậy, notify không phải thao tác trao lock trực tiếp. Nó chỉ làm thread chờ đủ điều kiện tiếp tục tranh lấy monitor.

### 3.3 Luôn kiểm tra điều kiện trong while

Dùng while thay vì if:

~~~java
synchronized (queue) {
    while (queue.isEmpty()) {
        queue.wait();
    }
    Item item = queue.remove();
}
~~~

Có ba lý do:

- Spurious wakeup: wait có thể trả về dù chưa nhận được notification tương ứng.
- notifyAll đánh thức nhiều thread, nhưng chỉ một thread có thể lấy item đầu tiên.
- Điều kiện có thể thay đổi trước khi thread được đánh thức lấy lại monitor.

Thread phải kiểm tra lại predicate sau khi reacquire lock. Đây là quy tắc quan trọng của condition waiting.

### 3.4 Interrupt và timeout

wait() có thể kết thúc do notify/notifyAll, timeout hoặc interrupt. Khi ném InterruptedException, trạng thái interrupt của thread bị clear. Code cần quyết định propagate exception hay khôi phục trạng thái interrupt:

~~~java
try {
    synchronized (queue) {
        while (queue.isEmpty()) {
            queue.wait();
        }
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Ví dụ chỉ minh họa cách khôi phục interrupt; trong code thực tế cần đặt xử lý exception phù hợp với lifecycle của task.

### 3.5 notify hay notifyAll?

notify() có thể giảm số thread cùng thức dậy, nhưng chỉ an toàn khi thiết kế biết chắc một thread phù hợp được đánh thức và các điều kiện chờ không bị trộn lẫn theo cách gây starvation. notifyAll() dễ bảo đảm mọi waiter có cơ hội kiểm tra lại điều kiện, nhưng có thể tạo wakeup contention nếu nhiều thread cùng tranh monitor.

Với nhiều điều kiện chờ hoặc producer/consumer phức tạp, BlockingQueue, ReentrantLock cùng nhiều Condition hoặc abstraction concurrency cấp cao thường dễ kiểm soát hơn.

## 4. LockSupport.park() và unpark()

### 4.1 park đưa thread vào trạng thái chờ

LockSupport.park() làm thread hiện tại chờ cho tới khi có permit, bị interrupt hoặc park trả về vì một lý do khác. Trong thread dump, thread thường xuất hiện ở WAITING. Các overload có timeout thường dẫn tới TIMED_WAITING.

~~~java
LockSupport.park();
~~~

park() không cần monitor ownership và không tự nhả các monitor mà thread đang giữ. Vì vậy, không park trong khi vẫn giữ lock mà thread khác cần để cấp permit hoặc hoàn tất điều kiện.

### 4.2 unpark cấp một permit

~~~java
LockSupport.unpark(worker);
~~~

unpark(thread) cấp permit cho thread đích nếu permit chưa có. Permit có tính nhị phân, không phải bộ đếm không giới hạn: nhiều lần unpark trước khi park không tích lũy thành nhiều lần thức dậy.

Nếu unpark xảy ra trước park, permit vẫn được giữ để lần park tiếp theo có thể trả về ngay. Cơ chế này tránh một số race giữa tín hiệu và thời điểm thread bắt đầu chờ.

### 4.3 park có thể trả về sớm

park() có thể return do permit, interrupt hoặc spurious return. Vì vậy, code phải kiểm tra điều kiện trong vòng lặp:

~~~java
while (!ready) {
    LockSupport.park(this);
}
~~~

Nếu dùng interrupt để hủy, cần xác định cách xử lý interrupt status và không vô tình lặp park liên tục trong khi cờ interrupt vẫn đang bật.

### 4.4 park không tương đương wait

| Đặc điểm | Object.wait() | LockSupport.park() |
|---|---|---|
| Yêu cầu monitor | Phải sở hữu monitor của object | Không yêu cầu monitor |
| Nhả monitor | Nhả monitor đã gọi wait | Không nhả monitor khác |
| Đánh thức | notify/notifyAll trên cùng object, timeout, interrupt | unpark thread, interrupt hoặc spurious return |
| Trạng thái thường gặp | WAITING/TIMED_WAITING | WAITING/TIMED_WAITING |
| Điều kiện | Phải kiểm tra lại sau khi reacquire monitor | Phải kiểm tra lại sau khi park return |

park là primitive nền tảng cho nhiều synchronizer. Nó không tự cung cấp mutual exclusion, ownership hay condition protocol đầy đủ.

## 5. Explicit locks và AQS

### 5.1 ReentrantLock

ReentrantLock cung cấp lock/unlock tường minh:

~~~java
private final ReentrantLock lock = new ReentrantLock();

void update() {
    lock.lock();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
~~~

unlock phải nằm trong finally để lock được nhả kể cả khi code trong critical section ném exception. Nếu quên unlock, thread khác có thể chờ vô thời hạn.

### 5.2 Thread chờ ReentrantLock có thể là WAITING

ReentrantLock dựa trên AbstractQueuedSynchronizer (AQS) trong implementation phổ biến của JDK. Thread không lấy được lock có thể được đưa vào hàng đợi đồng bộ và park bằng LockSupport. Vì vậy thread chờ lock explicit thường hiện WAITING/TIMED_WAITING thay vì BLOCKED.

Điều này giải thích vì sao BLOCKED count thấp không chứng minh ứng dụng không có lock contention. Phải xem cả WAITING/TIMED_WAITING stack và ownable synchronizers trong thread dump.

### 5.3 tryLock và timed acquisition

~~~java
if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    recordContention();
}
~~~

tryLock() không chờ nếu không lấy được lock ngay. Overload tryLock(timeout, unit) chờ tối đa một khoảng và có thể ném InterruptedException. Timed acquisition hữu ích khi cần giới hạn thời gian chờ, nhưng timeout cần được xử lý theo nghiệp vụ; không nên âm thầm bỏ cập nhật quan trọng.

### 5.4 Fair và non-fair lock

ReentrantLock có thể được tạo với fairness policy. Fair lock cố gắng cấp lock theo thứ tự chờ, giảm một số trường hợp thread chờ lâu nhưng có thể giảm throughput. Non-fair lock có thể cho thread mới lấy lock trước thread đang đợi, thường có throughput tốt hơn nhưng không bảo đảm thứ tự FIFO.

Fairness không đồng nghĩa với không có starvation trong toàn bộ hệ thống; scheduler, timeout, cancellation và các lock khác vẫn ảnh hưởng tiến triển.

### 5.5 ReadWriteLock và StampedLock

ReentrantReadWriteLock cho phép nhiều reader cùng giữ read lock trong khi writer cần quyền độc quyền. Nó phù hợp khi đọc nhiều, ghi ít và critical section có thời lượng phù hợp. Writer starvation/fairness phụ thuộc policy.

StampedLock hỗ trợ optimistic read và các mode lock khác, nhưng không reentrant và đòi hỏi dùng stamp đúng cách. Đây là công cụ chuyên biệt; không thay lock đơn giản nếu chưa đo và hiểu memory semantics.

### 5.6 Semaphore không phải lock ownership thông thường

Semaphore quản lý số permit cho tài nguyên giới hạn. Thread acquire permit rồi release sau khi hoàn tất, nhưng semaphore không gắn ownership với thread như ReentrantLock. Dùng semaphore để giới hạn concurrency, không mặc định coi nó là thay thế cho mutual exclusion bảo vệ invariant.

## 6. Tranh chấp khóa (lock contention)

### 6.1 Contention hình thành như thế nào?

Contention xảy ra khi nhiều thread cần cùng một lock tại các thời điểm chồng lấn. Chỉ một thread có thể vào critical section được bảo vệ bởi lock độc quyền; các thread còn lại phải chờ.

~~~text
Thread A:  [ acquire ] [ critical section ] [ release ]
Thread B:       [ wait ................. ] [ acquire ]
Thread C:           [ wait ............. ] [ acquire ]
                         same lock
~~~

Nếu critical section ngắn và contention thấp, chi phí có thể nhỏ. Khi số waiter, thời gian giữ lock hoặc tần suất acquire tăng, throughput có thể bị giới hạn bởi đoạn code tuần tự này.

### 6.2 Dấu hiệu của contention

- Nhiều thread BLOCKED tại cùng monitor.
- Nhiều thread WAITING/TIMED_WAITING với stack trong ReentrantLock/AQS/LockSupport.
- JFR ghi nhận JavaMonitorEnter hoặc ThreadPark duration đáng kể.
- Blocked count/time hoặc waited count/time tăng.
- CPU không nhất thiết cao; thread chờ lock thường không chạy.
- Throughput giảm khi tăng concurrency, trong khi latency và queue tăng.

Một thread dump chỉ là snapshot. Nên chụp nhiều lần và tìm lock identity/owner lặp lại; dùng JFR để biết thời gian chờ trong cả khoảng.

### 6.3 Critical section dài

Các thao tác làm critical section dài:

- I/O mạng, database hoặc file.
- Gọi callback hoặc code không kiểm soát được.
- Tính toán lớn trên dữ liệu.
- Chờ future, queue hoặc semaphore khác.
- Logging đồng bộ hoặc serialize payload lớn.

Nếu có thể, chuẩn bị dữ liệu bên ngoài lock rồi chỉ cập nhật trạng thái tối thiểu bên trong. Giữ invariant là ưu tiên: rút ngắn lock không được làm state bị cập nhật thiếu nhất quán.

### 6.4 Lock convoy

Lock convoy xảy ra khi nhiều thread nối đuôi nhau chờ một lock có critical section tuần tự. Khi owner nhả lock, waiter được đánh thức và tranh lấy lock; scheduler và context switching có thể làm thông lượng giảm.

Một lock convoy thường biểu hiện bằng hàng đợi waiter dài, thời gian chờ tăng và một điểm tuần tự hóa tập trung. Thêm thread thường làm hàng đợi lớn hơn mà không tăng tốc phần critical section.

### 6.5 Granularity quá thô hoặc quá mịn

- Lock quá thô bảo vệ nhiều trạng thái không liên quan, làm thread độc lập phải chờ nhau.
- Lock quá mịn làm tăng số lock, chi phí phối hợp và nguy cơ lock-order deadlock.

Chọn phạm vi lock dựa trên invariant và dữ liệu cần bảo vệ. Có thể cân nhắc partition/sharding theo key, immutable snapshots hoặc concurrent collections nếu phù hợp.

### 6.6 Lock contention và CPU saturation

Contention monitor thường làm waiter ít tiêu thụ CPU, nhưng owner vẫn có thể dùng CPU trong critical section. Nếu critical section có busy loop, contention và CPU saturation có thể xuất hiện đồng thời.

Không kết luận rằng CPU thấp nghĩa là không có lock bottleneck. Ngược lại, CPU cao cũng không chứng minh lock contention; cần tìm owner và stack đang giữ lock.

## 7. Các dạng đình trệ và chờ kéo dài

### 7.1 Deadlock

Deadlock xảy ra khi các thread tạo thành chu trình chờ tài nguyên mà không thread nào có thể tiến triển.

Ví dụ hai lock:

~~~java
// Thread A
synchronized (lockA) {
    synchronized (lockB) {
        updateA();
    }
}

// Thread B
synchronized (lockB) {
    synchronized (lockA) {
        updateB();
    }
}
~~~

Nếu A giữ lockA và chờ lockB trong khi B giữ lockB và chờ lockA, cả hai không thể tiếp tục. Đây là lock-order inversion.

### 7.2 Ngăn deadlock bằng thứ tự lock nhất quán

Nếu nhiều lock phải được lấy cùng nhau, quy định một thứ tự toàn cục và tuân thủ ở mọi code path. Mọi nơi cần cả hai lock đều phải lấy lockA trước lockB. Có thể dùng lock ordering theo ID ổn định để xử lý nhiều đối tượng. Tránh gọi callback hoặc code ngoài không kiểm soát khi đang giữ nhiều lock.

### 7.3 Starvation

Starvation là một thread liên tục không có cơ hội lấy tài nguyên hoặc CPU cần thiết để tiến triển. Nó có thể xảy ra do:

- Lock non-fair liên tục ưu tiên thread mới.
- Một thread giữ lock quá lâu hoặc lặp lại việc reacquire.
- Thread priority/scheduler không phù hợp.
- Một nhóm task chiếm hết worker pool hoặc semaphore permits.

Starvation khác deadlock: các thread khác vẫn có thể tiến triển, nhưng một thread cụ thể bị bỏ đói.

### 7.4 Livelock

Livelock xảy ra khi thread vẫn hoạt động và phản ứng với nhau nhưng không tạo ra tiến triển hữu ích. Ví dụ hai worker liên tục nhường lock cho nhau rồi thử lại cùng lúc, tạo vòng retry không kết thúc.

Livelock có thể dùng CPU đáng kể, khác với deadlock thường là chờ. Randomized backoff, retry budget và phân xử một bên có thể giúp phá nhịp lặp.

### 7.5 Chờ lâu không phải lúc nào là deadlock

Thread có thể chờ lâu vì downstream chậm, queue không có phần tử, timeout lớn hoặc một condition không bao giờ được signal. Để gọi là deadlock, cần xác định chu trình chờ không thể phá vỡ, không chỉ dựa vào một thread WAITING lâu.

## 8. Visibility và happens-before khi phối hợp thread

### 8.1 Lock không chỉ để loại trừ lẫn nhau

Synchronized và các lock có memory semantics còn tạo quan hệ visibility. Một thao tác unlock/release trên lock happens-before một lần lock/acquire thành công tiếp theo trên cùng lock theo contract của cơ chế đó.

Điều này bảo đảm thread lấy lock sau có thể nhìn thấy các cập nhật được công bố trước khi thread trước nhả lock, theo Java Memory Model.

### 8.2 synchronized bảo vệ invariant

~~~java
final class Account {
    private int balance;

    synchronized void deposit(int amount) {
        balance += amount;
    }

    synchronized int balance() {
        return balance;
    }
}
~~~

Cả đọc và ghi balance đều dùng cùng monitor. Ngoài mutual exclusion, monitor release/acquire tạo visibility cho cập nhật giữa các thread.

Nếu một thread đọc balance mà không dùng cùng synchronization hoặc cơ chế visibility khác, code có thể có data race. Việc biến int là atomic ở cấp phần cứng không tự bảo đảm visibility hoặc tính nhất quán nghiệp vụ.

### 8.3 Điều kiện chờ và biến trạng thái

Trong wait/notify, cập nhật predicate và kiểm tra predicate phải được bảo vệ bởi cùng monitor:

~~~java
private final Object monitor = new Object();
private boolean ready;

void signalReady() {
    synchronized (monitor) {
        ready = true;
        monitor.notifyAll();
    }
}

void awaitReady() throws InterruptedException {
    synchronized (monitor) {
        while (!ready) {
            monitor.wait();
        }
    }
}
~~~

Monitor bảo đảm visibility và phối hợp việc kiểm tra điều kiện với thao tác chờ. notify không thay thế cập nhật predicate; waiter luôn kiểm tra lại ready.

### 8.4 LockSupport và publication

park/unpark là cơ chế phối hợp thread, nhưng code vẫn phải thiết kế visibility đúng theo API memory effects và protocol sử dụng. Với state chia sẻ, dùng volatile, Atomic* hoặc lock phù hợp; không dựa vào việc gọi unpark nên mọi field chắc chắn an toàn nếu không chứng minh được quan hệ memory ordering.

### 8.5 Interrupt là tín hiệu, không phải force-stop

Thread.interrupt() đặt interrupt status hoặc làm một số blocking methods kết thúc bằng InterruptedException. Nó không cưỡng bức thread dừng ở bất kỳ instruction nào.

Code phải có cancellation protocol:

- Kiểm tra Thread.currentThread().isInterrupted() ở điểm phù hợp.
- Propagate InterruptedException nếu method có thể khai báo.
- Nếu bắt và không propagate, khôi phục interrupt status khi phù hợp.
- Dọn tài nguyên trong finally/try-with-resources.

Không nuốt InterruptedException rồi tiếp tục chờ vô hạn; điều đó có thể khiến shutdown hoặc cancellation không hoạt động.

## 9. Đo blocked và waited time bằng ThreadMXBean

### 9.1 Thread contention monitoring

ThreadMXBean có thể cung cấp blocked count/time và waited count/time cho thread. Một số runtime yêu cầu bật contention monitoring:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean mx = ManagementFactory.getThreadMXBean();
if (mx.isThreadContentionMonitoringSupported()
        && !mx.isThreadContentionMonitoringEnabled()) {
    mx.setThreadContentionMonitoringEnabled(true);
}

long id = Thread.currentThread().threadId();
ThreadInfo info = mx.getThreadInfo(id);
if (info != null) {
    long blockedCount = info.getBlockedCount();
    long blockedMillis = info.getBlockedTime();
    long waitedCount = info.getWaitedCount();
    long waitedMillis = info.getWaitedTime();
}
~~~

threadId() có từ Java 19; JDK cũ có thể dùng getId(). Các giá trị time có thể là -1 nếu không được hỗ trợ hoặc monitoring không bật. Hãy xác minh behavior trên JDK/vendor đang chạy.

### 9.2 Ý nghĩa của metrics

- blockedCount: số lần thread vào trạng thái BLOCKED kể từ khi thread bắt đầu hoặc từ lần reset dữ liệu tương ứng.
- blockedTime: tổng thời gian thread ở BLOCKED theo đơn vị millisecond khi contention monitoring hỗ trợ.
- waitedCount: số lần thread vào trạng thái WAITING/TIMED_WAITING theo định nghĩa API.
- waitedTime: tổng thời gian ở các trạng thái chờ tương ứng.

waited time không đồng nghĩa lock contention. Nó có thể bao gồm park, sleep, join và wait. Để xác định nguyên nhân, phải xem stack và loại event.

### 9.3 Lấy delta theo cửa sổ đo

Ghi các counter ở đầu và cuối một cửa sổ rồi tính delta. Counter tăng nhanh trong lúc tải cao có thể chỉ ra contention/wait tăng, nhưng cần so với request count và throughput. Một thread daemon chờ queue bình thường có thể có waited time lớn mà không phải bottleneck.

### 9.4 ThreadInfo và lock owner

ThreadInfo có thể cho biết lock name, lock owner name/ID, stack trace và monitor/synchronizer được giữ tùy API và cách lấy snapshot. Đây là cơ sở để nối waiter với owner, nhưng snapshot có thể thay đổi ngay sau khi đọc.

Không dùng một số counter tích lũy từ khi JVM khởi động để kết luận incident vừa xảy ra nếu không lấy delta theo thời gian.

## 10. Đọc thread dump để tìm lock owner

### 10.1 Chụp dump

~~~bash
jcmd <pid> Thread.print -l
~~~

Option -l yêu cầu thông tin lock bổ sung, bao gồm ownable synchronizers theo khả năng của JVM. Lưu file cùng timestamp, PID, JDK version và tình trạng tải.

### 10.2 Dấu hiệu monitor contention

Ví dụ minh họa:

~~~text
"worker-12" #84 ... BLOCKED
   at com.example.Cache.update(Cache.java:42)
   - waiting to lock <0x00000000abc123>

"worker-3" #75 ... RUNNABLE
   at com.example.Cache.rebuild(Cache.java:88)
   - locked <0x00000000abc123>
~~~

worker-12 chờ monitor có identity tương ứng với lock mà worker-3 đang giữ. Cần xem worker-3 đang làm gì trong critical section và vì sao giữ lock lâu.

### 10.3 Dấu hiệu explicit lock/AQS

Thread chờ ReentrantLock có thể hiển thị stack frames như:

~~~text
java.util.concurrent.locks.LockSupport.park
java.util.concurrent.locks.AbstractQueuedSynchronizer.acquire
java.util.concurrent.locks.ReentrantLock.lock
com.example.Cache.update
~~~

Trong dump có thể thấy ownable synchronizer được thread khác giữ. Nếu chỉ lọc trạng thái BLOCKED, các waiter này sẽ bị bỏ sót.

### 10.4 Tìm owner và critical section

1. Chọn một waiter có stack liên quan request chậm.
2. Ghi lock identity và owner nếu dump cung cấp.
3. Tìm thread owner và toàn bộ stack của nó.
4. Xác định owner đang tính toán, gọi I/O, chờ lock khác hay thực thi callback.
5. Kiểm tra có nhiều waiter cùng lock identity không.
6. Lặp dump sau một khoảng để xác nhận owner/waiter kéo dài.

Nếu owner đổi liên tục nhưng waiter queue vẫn dài, có thể là lock convoy hoặc critical section tuần tự quá thường xuyên.

### 10.5 Deadlock report

HotSpot có thể in phần phát hiện Java-level deadlock trong thread dump. Xem các thread, monitor/synchronizer và lock owner trong chu trình. Nếu không có deadlock report, vẫn có thể tồn tại starvation, lock convoy hoặc wait condition không được signal.

Deadlock detector không thay thế phân tích lock lifecycle; nó chỉ phát hiện các dạng chu trình mà runtime hỗ trợ nhận diện.

## 11. Phân tích lock contention bằng Java Flight Recorder

### 11.1 Bắt đầu recording

~~~bash
jcmd <pid> JFR.start name=lock-contention settings=profile duration=5m filename=/var/tmp/lock-contention.jfr
~~~

Kiểm tra recording:

~~~bash
jcmd <pid> JFR.check
jfr summary /var/tmp/lock-contention.jfr
~~~

Recording profile có thể thu thập execution samples, monitor contention, park và các event runtime khác. Event, threshold và stack trace phụ thuộc JDK/settings.

### 11.2 Các event cần xem

| JFR event | Ý nghĩa điều tra |
|---|---|
| jdk.JavaMonitorEnter | Thời gian chờ để enter intrinsic monitor khi contention được ghi nhận. |
| jdk.JavaMonitorWait | Thời gian trong Object.wait() theo event được hỗ trợ. |
| jdk.ThreadPark | Thread park qua LockSupport hoặc synchronizer dùng park. |
| jdk.ExecutionSample | Stack của thread đang thực thi, hữu ích để xem owner làm gì. |
| jdk.ThreadCPULoad | CPU load theo thread trên runtime hỗ trợ. |

Một số event duration có threshold. Nếu thời gian chờ ngắn hơn threshold, event có thể không xuất hiện. Không thấy event không chứng minh không có contention.

### 11.3 In các event liên quan

~~~bash
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark,jdk.ExecutionSample /var/tmp/lock-contention.jfr
~~~

Nếu runtime không nhận diện một event, kiểm tra metadata bằng jfr metadata hoặc mở recording trong JDK Mission Control. Tên event và field có thể khác theo phiên bản/vendor.

### 11.4 Đọc JavaMonitorEnter

JavaMonitorEnter giúp tìm các lần thread chờ intrinsic monitor vượt ngưỡng event. Xem duration, stack trace, thread và class/object monitor nếu recording cung cấp. Nhóm theo call site hoặc monitor để tìm critical section gây contention.

### 11.5 Đọc JavaMonitorWait

JavaMonitorWait phản ánh thread chờ trong Object.wait(). Phân biệt:

- Wait duration dài có thể là condition chưa xảy ra.
- Wait duration ngắn nhưng nhiều lần có thể là polling bằng wait timeout.
- Sau notification, thread còn phải reacquire monitor; thời gian reacquire có thể xuất hiện như monitor contention riêng.

### 11.6 Đọc ThreadPark

ThreadPark giúp quan sát các thread park bởi LockSupport và synchronizer. Nếu stack đi qua AQS/ReentrantLock, đây có thể là explicit lock contention. Nếu stack đi qua executor/queue/future, thread có thể đang chờ task hoặc completion bình thường.

Không kết luận mọi ThreadPark là lock contention. Đọc stack trace, blocker object và application context.

## 12. Kết hợp ThreadMXBean, thread dump và JFR

| Nguồn | Câu hỏi chính |
|---|---|
| Thread.State | Thread đang ở trạng thái nào tại snapshot? |
| ThreadInfo lock owner | Ai giữ monitor hoặc ownable synchronizer? |
| blockedCount/blockedTime | Thread bị BLOCKED bao nhiêu lần và bao lâu? |
| waitedCount/waitedTime | Thread đã WAITING/TIMED_WAITING bao nhiêu lần và bao lâu? |
| JFR JavaMonitorEnter | Intrinsic monitor nào có thời gian enter contention đáng kể? |
| JFR JavaMonitorWait | Condition wait nào kéo dài hoặc lặp lại? |
| JFR ThreadPark | Thread park ở call site nào và trong khoảng bao lâu? |
| JFR ExecutionSample | Owner đang thực thi method nào khi được sample? |
| Application metrics | Request latency, queue, pool và throughput thay đổi thế nào? |

Đặt các nguồn dữ liệu vào cùng incident window. Counter tích lũy, thread dump snapshot và JFR event timeline có đơn vị thời gian khác nhau; cần ghi rõ timestamp và lấy delta thích hợp.

## 13. Ví dụ thực hành: một monitor làm chậm cả request pool

Một service có endpoint cập nhật cache. Trong giờ cao điểm, p99 latency tăng, nhiều worker thread ở BLOCKED. Thread dump cho thấy chúng cùng chờ monitor của CacheRegistry. Owner đang ở synchronized rebuild() và gọi một remote metadata service trước khi thoát monitor.

### 13.1 Giả thuyết

Remote call nằm trong critical section làm owner giữ monitor trong thời gian phụ thuộc network. Các worker khác phải chờ dù chỉ muốn đọc/cập nhật cache.

### 13.2 Thu thập bằng chứng

1. Chụp hai hoặc ba thread dump cách nhau một khoảng ngắn.
2. Xác nhận nhiều waiter cùng lock identity.
3. Tìm owner và stack cho thấy remote call bên trong synchronized.
4. Bật JFR, xem JavaMonitorEnter duration và stack trace.
5. So sánh p95/p99 của remote call với monitor wait duration.
6. Ghi số request, cache update rate và số waiter.

### 13.3 Điều chỉnh

Có thể lấy dữ liệu remote bên ngoài lock, sau đó vào critical section ngắn để kiểm tra version và publish snapshot mới:

~~~java
Metadata fresh = metadataClient.fetch();
CacheSnapshot replacement = buildSnapshot(fresh);

synchronized (cacheLock) {
    if (replacement.version() > current.version()) {
        current = replacement;
    }
}
~~~

Đây là mẫu minh họa. Trong ứng dụng thật cần xử lý concurrent refresh, stale response, failure, version ordering và atomic publication. Mục tiêu là không giữ monitor trong lúc đợi network.

### 13.4 Xác minh

Chạy lại cùng workload và so:

- JavaMonitorEnter duration và số waiter.
- p95/p99 latency.
- Remote call duration.
- Cache version correctness và refresh success rate.
- CPU/context switching và throughput.

Nếu lock wait giảm nhưng lỗi stale data tăng, thay đổi chưa đúng. Tối ưu contention phải giữ nguyên invariant nghiệp vụ.

## 14. Ví dụ deadlock giữa hai ReentrantLock

~~~java
final ReentrantLock accountA = new ReentrantLock();
final ReentrantLock accountB = new ReentrantLock();

void transferAtoB() {
    accountA.lock();
    try {
        accountB.lock();
        try {
            transfer();
        } finally {
            accountB.unlock();
        }
    } finally {
        accountA.unlock();
    }
}
~~~

Nếu một code path khác lấy accountB trước accountA, hai thread có thể tạo chu trình chờ. Dùng cùng một thứ tự lock trong tất cả code path:

~~~java
void transferInStableOrder(ReentrantLock first,
                           ReentrantLock second) {
    first.lock();
    try {
        second.lock();
        try {
            transfer();
        } finally {
            second.unlock();
        }
    } finally {
        first.unlock();
    }
}
~~~

Caller phải sắp xếp first/second theo cùng một khóa thứ tự ổn định, chẳng hạn account ID duy nhất. Không dùng identityHashCode làm thứ tự duy nhất nếu không xử lý trường hợp collision.

## 15. Cách giảm lock contention

### 15.1 Giảm thời gian giữ lock

- Không thực hiện I/O trong critical section nếu có thể.
- Tránh callback hoặc gọi code bên ngoài khi đang giữ lock.
- Chuẩn bị dữ liệu và tính toán độc lập bên ngoài lock.
- Chỉ cập nhật trạng thái cần bảo vệ trong vùng khóa.
- Không giữ lock qua thao tác chờ future/queue.

### 15.2 Giảm số thread cùng tranh một lock

- Partition state theo key hoặc shard.
- Dùng nhiều lock độc lập nếu invariant cho phép.
- Dùng concurrent collection phù hợp thay cho một synchronized map toàn cục.
- Dùng immutable snapshot và atomic reference publication khi phù hợp.
- Batch các cập nhật nhỏ để giảm tần suất acquire/release nếu latency cho phép.

### 15.3 Chọn abstraction phù hợp

- synchronized: phạm vi đơn giản, ownership lexical rõ, bảo vệ invariant ngắn.
- ReentrantLock: cần timed/interruptible acquisition, tryLock hoặc nhiều Condition.
- ReadWriteLock: workload đọc nhiều và ghi ít, đã benchmark.
- Semaphore: giới hạn số tác vụ đồng thời trên tài nguyên.
- BlockingQueue: producer/consumer và handoff dữ liệu.
- Atomic/volatile: trạng thái đơn giản có memory protocol phù hợp; không thay thế lock cho invariant nhiều field.

Không thay mọi synchronized bằng ReentrantLock với kỳ vọng tự động nhanh hơn. Chi phí phụ thuộc JVM, workload, contention và cấu trúc code.

### 15.4 Kiểm soát queue và backpressure

Nếu lock hoặc tài nguyên phía sau là bottleneck, giới hạn số tác vụ đang chờ. Queue không giới hạn có thể biến contention thành tăng memory và latency. Dùng bounded queue, timeout, rejection policy và admission control phù hợp với SLA.

### 15.5 Cẩn trọng với timeout và tryLock

Timeout giúp request không chờ vô hạn, nhưng timeout không tự sửa lock owner hoặc critical section. Xác định hành vi khi không lấy được lock: retry có backoff, trả lỗi có thể retry, fallback hay bỏ tác vụ không thiết yếu.

Retry tức thời trong vòng lặp có thể tạo livelock và CPU spike. Dùng retry budget, backoff và jitter.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| BLOCKED là mọi loại chờ. | BLOCKED là chờ intrinsic monitor; explicit lock thường park thread. |
| WAITING luôn là Object.wait(). | Có thể là park, join hoặc nhiều synchronizer khác. |
| Thread gọi notify lập tức chuyển lock cho waiter. | Waiter phải đợi notifier nhả monitor rồi reacquire. |
| wait() giữ monitor để bảo vệ object. | wait() nhả monitor của object đang chờ. |
| sleep() nhả monitor. | sleep() không nhả monitor đang giữ. |
| park() nhả mọi lock đang giữ. | park() không tự nhả monitor hoặc explicit lock khác. |
| unpark tích lũy nhiều permit. | Permit có tính nhị phân, không phải counter không giới hạn. |
| BLOCKED count thấp nghĩa là không contention. | ReentrantLock/AQS waiter có thể ở WAITING/TIMED_WAITING. |
| Mọi ThreadPark là lock contention. | Có thể chờ queue, future, executor hoặc synchronizer khác. |
| Deadlock và starvation giống nhau. | Deadlock là chu trình không tiến triển; starvation là một thread bị bỏ đói trong khi hệ thống khác vẫn chạy. |
| Lock fair luôn nhanh và công bằng toàn hệ thống. | Fairness có trade-off throughput và không loại mọi dạng starvation. |
| Thêm thread luôn tăng throughput. | Có thể tăng waiter queue, context switching và contention. |

## 17. Quy trình chẩn đoán

1. **Xác định triệu chứng:** latency tăng, worker pool cạn, BLOCKED nhiều hay throughput giảm?
2. **Chọn incident window:** ghi timestamp, workload, request mix và JDK.
3. **Chụp thread dump:** dùng jcmd Thread.print -l nhiều lần trong khoảng có vấn đề.
4. **Phân nhóm waiter:** BLOCKED monitor, WAITING park/wait, TIMED_WAITING hoặc I/O.
5. **Tìm owner:** đối chiếu monitor identity, lock owner và ownable synchronizers.
6. **Đọc stack owner:** xác định critical section có I/O, callback, computation hay chờ lock khác không.
7. **Đo thời gian:** ThreadMXBean blocked/waited deltas và JFR monitor/park events.
8. **Kiểm tra chu trình:** tìm deadlock, lock-order inversion, starvation hoặc condition không được signal.
9. **Đối chiếu ứng dụng:** queue depth, pool pending, request latency, retry và downstream metrics.
10. **Đặt giả thuyết:** xác định lock, call site, owner và invariant bị bảo vệ.
11. **Thay đổi có mục tiêu:** rút ngắn critical section, sửa lock order, chọn primitive hoặc thêm backpressure.
12. **Xác minh:** chạy cùng workload, so lock wait, throughput, latency và correctness.

## 18. Checklist trước khi kết luận

- Thread ở BLOCKED hay WAITING/TIMED_WAITING?
- Stack trace có chỉ ra Object.wait, LockSupport.park, ReentrantLock hay native I/O?
- Thread đang chờ có giữ monitor khác không?
- Lock owner là thread nào và đang thực hiện gì?
- Nhiều waiter có cùng monitor identity/ownable synchronizer không?
- Critical section có gọi network, database, file, callback hoặc chờ future không?
- Có lock-order inversion hoặc chu trình deadlock không?
- Có thread bị starvation dù thread khác vẫn tiến triển không?
- Condition predicate có được bảo vệ và kiểm tra lại trong while không?
- notify/interrupt/unpark có được gửi đúng lifecycle không?
- JFR threshold có làm mất event ngắn không?
- Blocked/waited counters đã được lấy delta trong cùng cửa sổ đo chưa?
- Thay đổi có giữ invariant, visibility và cancellation semantics không?
- Đã benchmark lại với cùng workload và kiểm tra correctness chưa?

## 19. Những điểm cần ghi nhớ

- BLOCKED là chờ intrinsic monitor; WAITING/TIMED_WAITING có thể là Object.wait, park, join, sleep hoặc synchronizer.
- Object.wait() phải được gọi khi sở hữu monitor và sẽ nhả monitor đó; sau notify/timeout/interrupt, thread phải reacquire trước khi tiếp tục.
- notify/notifyAll không chuyển monitor ownership; luôn kiểm tra condition trong while.
- Thread.sleep() và LockSupport.park() không tự nhả các monitor khác mà thread đang giữ.
- LockSupport dùng permit nhị phân; unpark có thể đến trước park và park có thể return spuriously hoặc do interrupt.
- ReentrantLock/AQS thường park waiter, vì vậy lock contention có thể xuất hiện ở WAITING/TIMED_WAITING thay vì BLOCKED.
- Synchronized và lock có memory semantics; release/acquire trên cùng lock tạo visibility theo Java Memory Model.
- Deadlock là chu trình chờ; starvation là một thread không được phục vụ; livelock là hoạt động nhưng không tiến triển.
- ThreadMXBean có thể đo blocked/waited counts và times nếu runtime hỗ trợ; waited time không đồng nghĩa lock contention.
- Thread dump với jcmd Thread.print -l giúp tìm lock identity, owner và ownable synchronizers.
- JFR JavaMonitorEnter, JavaMonitorWait và ThreadPark giúp đo contention/wait duration; event có thể chịu threshold.
- Giảm contention bằng cách rút ngắn critical section, giữ lock ordering nhất quán, phân vùng state và áp dụng backpressure.
- Xác minh thay đổi bằng cùng workload, latency/throughput và correctness của invariant.

