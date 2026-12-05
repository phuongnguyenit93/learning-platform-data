# Phạm vi lock và thời gian giữ tài nguyên dùng chung

Lock là cơ chế phối hợp để nhiều thread truy cập trạng thái dùng chung mà không làm dữ liệu rơi vào trạng thái không nhất quán. Tuy nhiên, một lock chỉ hữu ích khi phạm vi code được bảo vệ đủ chính xác và thời gian giữ lock đủ ngắn. Lock bao quanh quá nhiều thao tác sẽ khiến các thread không liên quan phải chờ nhau; lock quá hẹp hoặc bảo vệ sai dữ liệu lại có thể để lọt race condition.

Trong ứng dụng runtime, lock thường bảo vệ cấu trúc dữ liệu, trạng thái phiên, cache, registry, bộ đếm, pool hoặc metadata của tài nguyên. Khi giữ lock trong lúc gọi database, network, file system, chờ connection pool hoặc xử lý một tác vụ CPU dài, thread khác có thể bị chặn dù chúng chỉ cần cập nhật một phần trạng thái nhỏ. Thời gian giữ lock vì thế có thể biến thành độ trễ request, queue backlog, CPU lãng phí và nghẽn tài nguyên.

Bài học này tập trung vào việc chọn đúng phạm vi lock, giảm thời gian giữ lock, phân biệt thời gian chờ lấy lock với thời gian giữ lock, bảo vệ invariant của dữ liệu dùng chung và chẩn đoán contention trong JVM.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích critical section, lock scope, lock wait time và lock hold time.
- Xác định dữ liệu/invariant nào thực sự cần được bảo vệ cùng nhau.
- Phân biệt lock của instance, lock cấp class và lock trên object tùy ý.
- Hiểu cách **synchronized**, **wait**, **sleep**, **Lock** và **Condition** tác động đến việc giữ lock.
- Thu hẹp critical section bằng snapshot, immutable value và tách I/O khỏi vùng khóa.
- Chọn coarse-grained lock, fine-grained lock, read/write lock hoặc atomic/concurrent structure phù hợp.
- Tránh deadlock do lock ordering và tránh giữ lock khi chờ tài nguyên ngoài.
- Đo lock wait/hold time và nhận diện contention bằng thread dump, JFR và metrics.
- Thiết kế xử lý timeout, cancellation và cleanup mà không làm hỏng invariant.

## 1. Lock scope và critical section

**Lock scope** là phạm vi mà một thread sở hữu lock. Với **synchronized**, phạm vi này được xác định bởi method hoặc block. Với **ReentrantLock**, phạm vi bắt đầu tại **lock()**/**tryLock()** thành công và kết thúc tại **unlock()**.

**Critical section** là đoạn code truy cập hoặc thay đổi trạng thái dùng chung mà cần được thực hiện theo một quy tắc đồng bộ. Các thread khác phải tuân thủ cùng quy tắc nếu chúng đọc hoặc ghi cùng trạng thái.

Ví dụ:

~~~java
private final Object stateLock = new Object();
private int activeRequests;

void requestStarted() {
    synchronized (stateLock) {
        activeRequests++;
    }
}
~~~

Ở đây, critical section chỉ gồm một phép tăng bộ đếm. Các thread khác dùng cùng stateLock khi đọc/ghi activeRequests sẽ không quan sát một phép cập nhật bị xen kẽ với cập nhật khác.

Lock scope không nhất thiết phải bao trùm toàn bộ method. Nếu method còn thực hiện logging, I/O, gọi service khác hoặc tính toán độc lập, những phần đó thường không cần nằm trong critical section.

### Lock scope cần bảo vệ invariant, không chỉ một dòng code

Giả sử một cache giữ cả map và biến tổng trọng lượng:

~~~java
private final Object cacheLock = new Object();
private final Map<String, Entry> entries = new HashMap<>();
private long totalWeight;
~~~

Invariant là totalWeight phải bằng tổng weight của các entry trong map. Khi thêm hoặc xóa entry, hai cấu trúc phải được cập nhật như một thao tác logic thống nhất. Chỉ khóa riêng entries.put() nhưng không khóa cập nhật totalWeight sẽ làm invariant bị phá.

Vì vậy, phạm vi lock nên bao trùm toàn bộ thay đổi cần nguyên tử về mặt nghiệp vụ:

~~~java
void put(String key, Entry entry) {
    synchronized (cacheLock) {
        Entry previous = entries.put(key, entry);
        if (previous != null) {
            totalWeight -= previous.weight();
        }
        totalWeight += entry.weight();
    }
}
~~~

Điểm quan trọng là xác định đơn vị nhất quán của dữ liệu. Nếu nhiều field cùng tạo thành một invariant, chúng thường phải được đọc/ghi dưới cùng một cơ chế đồng bộ.

## 2. Thời gian chờ lock và thời gian giữ lock

Hai đại lượng này phản ánh hai vấn đề khác nhau:

- **Lock wait time:** thời gian thread phải chờ trước khi lấy được lock.
- **Lock hold time:** thời gian thread sở hữu lock trước khi nhả nó.

Ví dụ, Thread A lấy lock và giữ 200 ms. Thread B đến sau, chờ 180 ms rồi lấy lock. Thời gian chờ của B gần 180 ms; thời gian giữ lock của A là 200 ms. Nếu critical section của A chứa I/O mất 200 ms, B bị chặn trong toàn bộ thời gian đó.

Một cách nhìn đơn giản:

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant L as Shared lock
    participant B as Thread B
    A->>L: acquire
    Note over A,L: A giữ lock 200 ms
    B->>L: acquire request
    Note over B,L: B chờ 180 ms
    A->>L: release
    B->>L: acquire thành công
    B->>L: release
~~~

Lock wait tăng thường là dấu hiệu nhiều thread cạnh tranh hoặc một owner giữ lock quá lâu. Lock hold time tăng thường chỉ ra critical section đang làm quá nhiều việc, gọi code bên ngoài hoặc xử lý dữ liệu lớn.

Một lock có hold time ngắn nhưng contention cao vẫn có thể gây chờ nếu rất nhiều thread đến cùng lúc. Ngược lại, một lock có hold time dài nhưng chỉ một thread dùng có thể chưa tạo contention, nhưng vẫn là rủi ro nếu tải tăng.

### Thời gian giữ lock không bằng thời gian chạy method

Một method có thể chạy 500 ms nhưng chỉ giữ lock 2 ms nếu phần I/O và tính toán nằm ngoài vùng khóa. Ngược lại, method chạy 20 ms nhưng giữ lock toàn bộ thời gian có thể gây contention nghiêm trọng khi có nhiều thread gọi đồng thời.

Hãy đo thời gian trong phạm vi acquire/release thực tế, không suy luận từ latency tổng của method.

## 3. Chọn đúng lock object

Với **synchronized**, object được khóa quyết định phạm vi cạnh tranh.

### Instance synchronized method

~~~java
public synchronized void update() {
    state = calculateNextState(state);
}
~~~

Instance synchronized method lấy monitor của **this**. Các synchronized instance method khác trên cùng object dùng chung monitor này. Hai instance khác nhau có monitor khác nhau nên có thể chạy đồng thời.

### Static synchronized method

~~~java
public static synchronized void refreshGlobalConfig() {
    // ...
}
~~~

Static synchronized method lấy monitor của object **Class** tương ứng. Nó tạo lock ở phạm vi class, có thể khiến các thao tác static synchronized khác trên cùng class phải chờ nhau.

### Synchronized block với private lock

~~~java
private final Object stateLock = new Object();

void update() {
    synchronized (stateLock) {
        state = calculateNextState(state);
    }
}
~~~

Private lock object làm rõ ownership và tránh code bên ngoài vô tình lấy cùng monitor. Không nên đồng bộ trên String literal, boxed primitive, public object, **this** khi object bị chia sẻ rộng hoặc **Class** object nếu không có chủ đích. Code khác có thể dùng cùng object để khóa và gây contention ngoài dự kiến.

### Một lock cho mọi thứ hay nhiều lock?

Một lock chung đơn giản giúp bảo vệ invariant dễ hiểu, nhưng có thể làm các thao tác độc lập chặn nhau. Nhiều lock giảm contention giữa các vùng dữ liệu độc lập, nhưng làm tăng độ phức tạp và nguy cơ deadlock. Chọn theo quan hệ invariant và dữ liệu được chia sẻ, không chỉ theo mong muốn tăng song song.

## 4. Phạm vi method thường quá rộng

Synchronized method có thể giữ lock lâu hơn người viết nghĩ, vì monitor được giữ trong toàn bộ method, kể cả khi method gọi method khác.

Ví dụ:

~~~java
public synchronized Report generateReport() {
    List<Row> rows = repository.loadRows();
    return renderer.render(rows);
}
~~~

Method giữ monitor của **this** trong khi truy cập repository và render report. Nếu database hoặc renderer chậm, mọi thread cần monitor này đều phải chờ. Nếu repository gọi callback quay lại object này và cần lock, còn có thể phát sinh lock ordering phức tạp.

Có thể thu hẹp critical section bằng cách lấy snapshot trạng thái cần thiết rồi làm việc bên ngoài lock:

~~~java
public Report generateReport() {
    List<Row> snapshot;

    synchronized (stateLock) {
        snapshot = List.copyOf(rows);
    }

    List<Row> loaded = repository.enrich(snapshot);
    return renderer.render(loaded);
}
~~~

Ví dụ giả định rows được bảo vệ bởi stateLock và Row là immutable. **List.copyOf** tạo danh sách bất biến mới nhưng là shallow copy; nếu phần tử Row mutable, snapshot vẫn tham chiếu cùng object. Khi cần snapshot độc lập, hãy dùng immutable value hoặc copy sâu đúng các field cần thiết.

Quy tắc chung: khóa để lấy hoặc cập nhật trạng thái tối thiểu; thực hiện tính toán, I/O và xử lý độc lập sau khi đã nhả lock.

## 5. Không giữ lock khi gọi I/O hoặc chờ tài nguyên bên ngoài

Các thao tác sau thường có thời gian biến động và không nên nằm trong critical section nếu không có lý do đồng bộ bắt buộc:

- Gọi database hoặc chờ lấy connection.
- Gửi HTTP request, đọc socket hoặc chờ response.
- Đọc/ghi file.
- Chờ semaphore, queue, latch hoặc future.
- Gọi service khác hoặc callback do bên ngoài cung cấp.
- Thực hiện logging có thể block.
- Chạy tác vụ CPU dài hoặc xử lý payload lớn.
- Chờ user input hoặc thao tác thiết bị.

Ví dụ có rủi ro:

~~~java
synchronized (stateLock) {
    state = State.PROCESSING;
    Connection connection = dataSource.getConnection();
    callRemoteService(connection);
    state = State.DONE;
}
~~~

Trong khi chờ connection hoặc remote service, mọi thread cần stateLock đều bị chặn. Nếu remote service gọi ngược vào component và cần lock này, có thể tạo deadlock.

Một cách tổ chức tốt hơn là tách bước cập nhật trạng thái khỏi thao tác bên ngoài:

~~~java
long operationId;

synchronized (stateLock) {
    operationId = beginOperation();
}

Result result;
try (Connection connection = dataSource.getConnection()) {
    result = callRemoteService(connection);
}

synchronized (stateLock) {
    completeOperation(operationId, result);
}
~~~

Đây là phác thảo; hệ thống thực tế cần xử lý lỗi, cancellation và trường hợp trạng thái đã thay đổi giữa hai lần lấy lock. Có thể dùng operation ID hoặc version để xác nhận kết quả vẫn áp dụng cho đúng operation.

### Khi nào cần giữ lock qua một thao tác bên ngoài?

Chỉ khi invariant yêu cầu thao tác bên ngoài phải diễn ra trong một vùng độc quyền không thể tách, và hợp đồng API đảm bảo không tạo vòng chờ. Trường hợp này cần được chứng minh bằng thiết kế, có timeout/giới hạn và được đo hold time. Không nên giữ lock qua I/O chỉ để code dễ viết.

## 6. Synchronized giải phóng monitor như thế nào?

Với **synchronized**, JVM tự giải phóng monitor khi thread thoát khỏi block hoặc method, kể cả khi thoát do exception. Đây là một ưu điểm về an toàn lifecycle.

~~~java
synchronized (stateLock) {
    updateState();
    validateState(); // Nếu ném exception, monitor vẫn được nhả.
}
~~~

Monitor là reentrant: thread đã sở hữu monitor có thể vào lại synchronized block/method dùng cùng monitor mà không tự deadlock. Tuy nhiên, reentrancy không có nghĩa là nên gọi sâu nhiều method synchronized; call chain có thể kéo dài hold time và tạo lock ordering khó hiểu.

### wait() nhả monitor; sleep() không nhả monitor

Đây là khác biệt rất quan trọng:

- **Object.wait()** yêu cầu thread đang sở hữu monitor gọi nó; thread nhả monitor trong khi chờ và phải lấy lại monitor trước khi wait() trả về.
- **Thread.sleep()** không nhả bất kỳ monitor nào mà thread đang giữ.

Ví dụ:

~~~java
synchronized (stateLock) {
    while (!ready) {
        stateLock.wait();
    }
    consumeReadyValue();
}
~~~

Trong lúc wait, monitor được nhả để thread khác có thể cập nhật ready và gọi notify/notifyAll. Khi được đánh thức, thread phải lấy lại monitor trước khi tiếp tục.

wait() chỉ nhả monitor của object mà nó được gọi trên đó. Nếu thread đang giữ những lock khác, các lock đó vẫn được giữ trong lúc chờ; vì vậy không gọi wait() khi đang giữ thêm lock mà thread đánh thức cần lấy.

Không dùng:

~~~java
synchronized (stateLock) {
    while (!ready) {
        Thread.sleep(100);
    }
}
~~~

Thread ngủ nhưng vẫn giữ monitor, vì vậy thread khác có thể không vào được vùng khóa để đặt ready = true. Đây là lỗi thiết kế có thể làm hệ thống chờ đến timeout hoặc không tiến triển.

### Luôn kiểm tra điều kiện trong vòng lặp

wait() có thể thức dậy giả (spurious wakeup), hoặc một thread khác có thể thay đổi điều kiện trước khi thread đang chờ lấy lại monitor. Vì vậy, dùng **while**, không dùng **if**.

notify() chỉ đánh thức một waiter bất kỳ; notifyAll() đánh thức tất cả waiter trên monitor để chúng cạnh tranh lấy lock và tự kiểm tra điều kiện. Chọn API dựa trên số loại điều kiện chờ và cấu trúc đồng bộ.

Thread gọi notify/notifyAll vẫn giữ monitor cho đến khi rời synchronized block/method. Thread được đánh thức chỉ tiếp tục sau khi lấy lại được monitor.

## 7. Lock và Condition

**ReentrantLock** cung cấp API tường minh hơn monitor, gồm **tryLock**, **lockInterruptibly**, fairness tùy chọn và nhiều **Condition**.

~~~java
private final ReentrantLock lock = new ReentrantLock();
private final Condition hasItems = lock.newCondition();
private final Queue<Task> queue = new ArrayDeque<>();

Task take() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        while (queue.isEmpty()) {
            hasItems.await();
        }
        return queue.remove();
    } finally {
        lock.unlock();
    }
}

void submit(Task task) {
    lock.lock();
    try {
        queue.add(task);
        hasItems.signal();
    } finally {
        lock.unlock();
    }
}
~~~

**Condition.await()** nhả lock trong khi chờ và reacquire trước khi trả về. Giống wait(), điều kiện phải được kiểm tra trong vòng lặp. unlock() phải được đặt trong finally để bảo đảm lock được nhả khi có exception.

Khác với synchronized, ReentrantLock không tự nhả khi scope kết thúc. Bỏ quên unlock có thể khiến các thread khác chờ vô hạn.

### tryLock và timeout lấy lock

~~~java
void updateWithTimeout() throws InterruptedException {
    if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
        throw new BusyException("State is busy");
    }
    try {
        updateState();
    } finally {
        lock.unlock();
    }
}
~~~

Timeout ở đây giới hạn thời gian chờ lấy lock. Nó không tự giới hạn thời gian thread giữ lock sau khi acquire thành công. Nếu updateState() chạy 10 giây, thread vẫn giữ lock 10 giây trừ khi code tự thiết kế điểm dừng hoặc cấu trúc lại critical section.

Đây là phân biệt quan trọng khi thiết kế SLA: lock acquisition timeout kiểm soát wait time; giảm hold time cần thiết kế phạm vi công việc.

## 8. Thu hẹp lock bằng snapshot và immutable state

Một kỹ thuật hữu ích là giữ trạng thái dùng chung dưới dạng object immutable. Writer tạo state mới rồi thay reference trong critical section ngắn; reader lấy snapshot rồi xử lý ngoài lock.

~~~java
record ConfigSnapshot(String endpoint, int maxBatch, Duration timeout) {}

private final Object configLock = new Object();
private ConfigSnapshot config;

ConfigSnapshot currentConfig() {
    synchronized (configLock) {
        return config;
    }
}

void updateConfig(ConfigSnapshot next) {
    synchronized (configLock) {
        config = next;
    }
}
~~~

Vì ConfigSnapshot immutable, reader có thể dùng object sau khi nhả lock mà không lo field bên trong bị thay đổi. Nếu snapshot chứa collection, hãy dùng collection immutable hoặc copy dữ liệu cần thiết.

Ví dụ dùng record, được hỗ trợ từ Java 16. List.copyOf và Map.copyOf có từ Java 10; với JDK cũ hơn, dùng lớp immutable tự định nghĩa và tạo bản sao phù hợp.

Với một reference được công bố an toàn qua synchronized, thao tác acquire/release tạo quan hệ happens-before: ghi trước khi nhả monitor sẽ hiển thị với thread lấy cùng monitor sau đó. Có thể dùng volatile hoặc atomic reference cho một số cấu trúc thay thế, nhưng phải bảo đảm mọi field liên quan được công bố và invariant vẫn nhất quán.

Không nên chỉ copy một list nhưng giữ lại các element mutable rồi coi snapshot là độc lập. Shallow copy bảo vệ cấu trúc collection, không tự bảo vệ trạng thái bên trong element.

## 9. Lock granularity: coarse-grained và fine-grained

**Coarse-grained lock** dùng một lock bảo vệ nhiều dữ liệu hoặc nhiều thao tác. Ưu điểm là đơn giản, dễ bảo đảm invariant; nhược điểm là nhiều thao tác độc lập phải chờ nhau.

**Fine-grained lock** chia dữ liệu thành nhiều vùng có lock riêng. Ưu điểm là tăng khả năng chạy song song; nhược điểm là phải quản lý nhiều lock và thứ tự lấy lock.

Ví dụ, một cache toàn cục có thể dùng một lock cho toàn map. Nếu các key độc lập, có thể chia thành các shard hoặc dùng ConcurrentHashMap. Nhưng nếu có invariant tổng dung lượng toàn cache, việc chia lock phải tính đến cách cập nhật tổng.

### Chia lock theo tài nguyên

Có thể chọn lock theo:

- Một object/aggregate nghiệp vụ.
- Một partition hoặc shard dữ liệu.
- Một connection/session.
- Một nhóm key.
- Một cấu trúc dữ liệu có invariant riêng.

Không nên tạo một lock cho mỗi request nếu dữ liệu không cần cô lập theo request; cũng không nên dùng một global lock cho mọi request nếu các trạng thái hoàn toàn độc lập.

### Lock striping

Lock striping ánh xạ nhiều key vào một số lock cố định. Nó giảm số lock object và cho phép các key khác nhau hoạt động song song khi rơi vào stripe khác nhau. Hai key cùng stripe vẫn phải chờ nhau; collision là trade-off cần chấp nhận và đo.

## 10. Khi nào dùng concurrent collection hoặc atomic?

Nếu nhu cầu chỉ là thao tác độc lập trên một phần tử, cấu trúc dữ liệu đồng thời có thể giảm nhu cầu tự quản lý lock:

- **ConcurrentHashMap** cho map truy cập đồng thời.
- **AtomicInteger** hoặc **LongAdder** cho một số bộ đếm.
- **BlockingQueue** cho producer-consumer.
- **CopyOnWriteArrayList** cho danh sách đọc nhiều, ghi ít.
- **ConcurrentLinkedQueue** cho queue không blocking trong một số trường hợp.

Tuy nhiên, concurrent collection không tự làm mọi chuỗi thao tác trở thành nguyên tử.

Ví dụ:

~~~java
if (!map.containsKey(key)) {
    map.put(key, value);
}
~~~

Hai thread có thể cùng thấy key chưa tồn tại và cùng đi vào nhánh. Dùng API atomic phù hợp:

~~~java
map.putIfAbsent(key, value);
~~~

Với invariant nhiều field hoặc nhiều collection, vẫn cần transaction logic hoặc lock chung. Không nên ghép nhiều thao tác thread-safe rồi giả định toàn bộ chuỗi đã atomic.

ConcurrentHashMap.computeIfAbsent có thể hữu ích, nhưng mapping function nên ngắn và không thực hiện I/O dài hoặc cập nhật đệ quy cùng map. Nếu function block lâu, các cập nhật liên quan có thể bị ảnh hưởng tùy implementation và key/bin contention.

## 11. ReadWriteLock và StampedLock

Nếu workload đọc nhiều và ghi ít, **ReadWriteLock** có thể cho phép nhiều reader cùng giữ read lock trong khi writer cần exclusive write lock.

~~~java
private final ReentrantReadWriteLock rw =
    new ReentrantReadWriteLock();

Value read(String key) {
    rw.readLock().lock();
    try {
        return values.get(key);
    } finally {
        rw.readLock().unlock();
    }
}

void write(String key, Value value) {
    rw.writeLock().lock();
    try {
        values.put(key, value);
    } finally {
        rw.writeLock().unlock();
    }
}
~~~

ReadWriteLock có overhead điều phối và không phải lúc nào cũng nhanh hơn synchronized/ReentrantLock. Nhiều reader có thể làm writer chờ lâu nếu fairness không phù hợp. Cần benchmark theo tỷ lệ đọc/ghi, thời gian critical section và mức contention.

Nếu Value mutable, không trả trực tiếp reference rồi cho caller sửa sau khi read lock đã được nhả. Hãy trả immutable value hoặc bản sao để trạng thái không bị thay đổi ngoài cơ chế đồng bộ.

**StampedLock** hỗ trợ optimistic read, cho phép reader đọc mà chưa lấy read lock rồi xác thực stamp. Nếu có writer xen vào, reader phải đọc lại dưới read lock:

~~~java
long stamp = stampedLock.tryOptimisticRead();
long current = value;

if (!stampedLock.validate(stamp)) {
    stamp = stampedLock.readLock();
    try {
        current = value;
    } finally {
        stampedLock.unlockRead(stamp);
    }
}
~~~

Optimistic read không phải quyền đọc một object graph mutable tùy ý mà không đồng bộ. Dữ liệu được đọc phải có thể kiểm tra và đọc lại an toàn; không dereference cấu trúc có thể bị writer thay đổi theo cách gây lỗi trước khi validate. StampedLock không reentrant, không có đầy đủ semantics giống ReentrantLock và cần quản lý stamp cẩn thận. Chỉ dùng khi mô hình dữ liệu và benchmark chứng minh lợi ích.

## 12. Tránh giữ lock khi chờ pool, semaphore hoặc queue

Một dạng nghẽn phổ biến là giữ application lock trong lúc chờ tài nguyên khác:

~~~java
synchronized (stateLock) {
    Connection connection = dataSource.getConnection();
    // ...
}
~~~

Nếu pool hết connection, thread giữ stateLock trong toàn bộ thời gian chờ. Một thread khác cần stateLock để trả trạng thái hoặc giải phóng điều kiện có thể bị chặn, làm tình hình tệ hơn.

Tương tự, không nên giữ lock khi gọi **Semaphore.acquire()**, **BlockingQueue.take()**, **Future.get()** hoặc chờ network nếu không có yêu cầu đồng bộ rất cụ thể.

Một cách tổ chức thường tốt hơn:

1. Kiểm tra và ghi nhận ý định trong vùng khóa ngắn.
2. Nhả lock.
3. Chờ/acquire tài nguyên bên ngoài với timeout.
4. Thực hiện công việc.
5. Lấy lock lại để cập nhật kết quả nếu trạng thái/version vẫn hợp lệ.
6. Cleanup resource theo ownership.

Khi tách như vậy, cần xử lý race: component có thể đã chuyển sang CLOSING trong lúc thread chờ resource. Dùng state machine, operation token hoặc version để xác nhận thao tác còn được phép hoàn tất.

## 13. Lock ordering và deadlock

Deadlock có thể xảy ra khi các thread giữ lock theo thứ tự ngược nhau.

Ví dụ:

- Thread A lấy lock X rồi chờ lock Y.
- Thread B lấy lock Y rồi chờ lock X.

Cả hai không thể tiến triển.

~~~mermaid
flowchart TD
    A[Thread A giữ Lock X] --> B[Chờ Lock Y]
    C[Thread B giữ Lock Y] --> D[Chờ Lock X]
    B --> E[Deadlock]
    D --> E
~~~

Một quy tắc phổ biến là định nghĩa thứ tự toàn cục cho lock và luôn lấy theo thứ tự đó. Nếu cần khóa nhiều account, hãy sắp xếp theo ID ổn định trước khi lấy lock. Với nhiều resource type, quy định thứ tự giữa các loại.

Các cách giảm rủi ro:

- Không gọi callback bên ngoài trong khi giữ lock.
- Tránh lock lồng nhau nếu có thể.
- Giữ critical section ngắn.
- Dùng tryLock(timeout) khi phù hợp để thoát khỏi chờ vô hạn.
- Dùng thread dump để tìm chu trình chờ.
- Thiết kế API sao cho owner của lock không bị gọi ngược từ dependency.

Timeout lấy lock có thể giúp phát hiện hoặc tránh chờ vô hạn, nhưng không tự giải quyết invariant nếu một thao tác bị từ chối giữa chừng. Phải có rollback hoặc trạng thái lỗi phù hợp.

## 14. Lock fairness và throughput

Một số lock cho phép cấu hình fairness. Fair lock cố gắng cấp lock theo thứ tự waiter đã chờ lâu hơn; non-fair lock có thể cho thread mới lấy lock trước waiter cũ.

Fairness có thể giảm starvation trong một số workload nhưng thường tăng overhead và giảm throughput. Non-fair lock có thể throughput cao hơn nhưng tail latency của waiter có thể xấu hơn.

Không chọn fair chỉ vì nghe có vẻ công bằng. Hãy đo:

- Throughput.
- p95/p99 lock wait.
- Max wait.
- Số waiter.
- Tỷ lệ timeout/rejection.
- CPU và context switch.

Fairness cũng không bảo đảm thời gian chờ tối đa; scheduler, thời gian critical section và các lock khác vẫn ảnh hưởng.

## 15. Đo lock wait time và hold time

Một hệ thống cần quan sát cả thời gian chờ và thời gian giữ lock. Có thể instrument ở tầng ứng dụng:

~~~java
long waitStart = System.nanoTime();
lock.lock();
long acquiredAt = System.nanoTime();

try {
    updateSharedState();
} finally {
    long holdNanos = System.nanoTime() - acquiredAt;
    lock.unlock();
    recordLockWaitNanos(acquiredAt - waitStart);
    recordLockHoldNanos(holdNanos);
}
~~~

Ví dụ đo bằng **System.nanoTime()** vì đây là đồng hồ đơn điệu phù hợp để đo khoảng thời gian. Metrics cần được aggregate theo lock name/component; không tạo một time series riêng cho mỗi request hoặc thread.

Với synchronized, không có hook trực tiếp để đo thời điểm acquire/release trong Java code. Có thể instrument ở tầng method/block bằng profiler, JFR hoặc thay đổi thiết kế sang lock API tường minh nếu thực sự cần số đo chính xác.

Không nên gọi metrics backend hoặc logging có thể block ngay khi đang giữ lock. Ghi timestamp trong critical section rồi publish metric sau khi nhả lock, hoặc dùng recorder nhẹ, thread-safe và không blocking.

### Metrics hữu ích

- Lock acquisition count.
- Lock wait time: average, p95, p99, max.
- Lock hold time: average, p95, p99, max.
- Số lần tryLock timeout hoặc acquisition bị từ chối.
- Số waiter/queue length nếu API cung cấp; đây thường là estimate.
- Số thread BLOCKED và stack trace liên quan.
- JFR monitor contention events.
- Request latency và throughput chịu ảnh hưởng.

## 16. Chẩn đoán bằng thread dump và JFR

Thread dump:

~~~bash
jcmd <PID> Thread.print -l
~~~

Với intrinsic monitor, thread dump có thể hiển thị thread BLOCKED cùng lock owner. Với ReentrantLock/AQS, waiter thường xuất hiện trong WAITING hoặc TIMED_WAITING ở stack trace park. Không chỉ đếm BLOCKED; hãy xem stack trace và lock owner.

Lấy nhiều thread dump cách nhau vài giây để xem nhóm thread có tiếp tục chờ cùng lock hay không. Nếu owner thay đổi và hệ thống tiến triển, đó có thể là contention tạm thời. Nếu cùng owner giữ lock trong nhiều snapshot, cần xem owner đang làm gì.

JFR có thể ghi nhận các sự kiện liên quan monitor contention như **jdk.JavaMonitorEnter** và **jdk.JavaMonitorWait**, tùy cấu hình và threshold. Mở recording bằng Java Mission Control để xem thời gian chờ, stack trace và thread liên quan. Lock dùng ReentrantLock không nhất thiết được thể hiện như intrinsic monitor event; cần kết hợp application instrumentation và thread dump.

ThreadMXBean có thể cung cấp ThreadInfo, lock owner và một số thống kê contention khi JVM hỗ trợ và contention monitoring được bật. Bật monitoring có thể có overhead; cân nhắc khi dùng lâu dài.

## 17. Ví dụ: giảm lock hold time trong quản lý tài nguyên

Giả sử một registry theo dõi trạng thái các worker và có thao tác health check. Phiên bản giữ lock trong lúc ping worker:

~~~java
synchronized (registryLock) {
    for (Worker worker : workers) {
        worker.ping(); // Có thể chờ network.
        worker.updateHealth();
    }
}
~~~

Nếu ping chậm, toàn bộ registry bị khóa. Thread muốn đăng ký worker mới, xóa worker cũ hoặc đọc trạng thái phải chờ.

Có thể lấy snapshot danh sách worker trong lock rồi ping bên ngoài:

~~~java
Map<WorkerId, Worker> snapshot;

synchronized (registryLock) {
    snapshot = Map.copyOf(workersById);
}

for (Map.Entry<WorkerId, Worker> entry : snapshot.entrySet()) {
    WorkerId workerId = entry.getKey();
    Worker worker = entry.getValue();
    HealthResult result = worker.pingWithTimeout();
    synchronized (registryLock) {
        if (workersById.get(workerId) == worker) {
            healthById.put(workerId, result);
        }
    }
}
~~~

Cách này giảm thời gian giữ registryLock, nhưng vẫn cần xem:

- Worker có thể bị close sau khi snapshot được tạo không?
- pingWithTimeout() có thể bị hủy khi worker đóng không?
- workersById và healthById có luôn được truy cập dưới cùng registryLock không?
- Nếu worker bị remove và thêm lại cùng identity, cần version/token để tránh cập nhật nhầm generation.

Có thể cải tiến bằng map theo ID, generation number hoặc trạng thái lifecycle. Ví dụ trên cập nhật một health snapshot đơn giản dưới lock; nếu update còn gọi code bên ngoài hoặc thực hiện I/O, hãy tách phần đó ra. Mục tiêu là bảo vệ invariant ngắn gọn trong khi tác vụ bên ngoài diễn ra độc lập.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Synchronized toàn method | Giữ lock qua I/O hoặc xử lý dài | Chuyển sang synchronized block nhỏ |
| Khóa this hoặc object public | Code bên ngoài có thể tranh cùng monitor | Dùng private final lock |
| Giữ lock khi lấy connection | Thread khác bị chặn khi pool chậm | Acquire ngoài lock, cập nhật state theo token |
| Gọi callback khi đang giữ lock | Callback có thể lấy lock khác hoặc gọi ngược | Copy callback list rồi gọi ngoài lock |
| Dùng sleep trong synchronized | Ngủ nhưng vẫn giữ monitor | Dùng wait/Condition hoặc scheduler |
| Dùng if quanh wait | Wakeup giả hoặc race làm sai điều kiện | Dùng while |
| ReentrantLock thiếu finally | Lock không được nhả khi exception | Unlock trong finally |
| tryLock timeout bị hiểu là hold-time timeout | Critical section vẫn có thể giữ lock lâu | Đo và thu hẹp hold time riêng |
| Fine-grained lock không có thứ tự | Deadlock do lock inversion | Quy định lock order |
| Concurrent collection được coi là transaction | Chuỗi nhiều thao tác không atomic | Dùng atomic API hoặc lock bảo vệ invariant |
| Metrics/logging khi giữ lock | Critical section dài thêm | Ghi số liệu nhẹ, publish sau khi unlock |
| Snapshot shallow copy mutable object | Reader vẫn thấy dữ liệu bị thay đổi | Dùng immutable value hoặc copy sâu phù hợp |

## 19. Checklist rà soát lock scope

- [ ] Đã xác định invariant nào cần được bảo vệ.
- [ ] Mọi reader/writer liên quan đều tuân theo cùng cơ chế đồng bộ.
- [ ] Lock object có owner rõ ràng và không bị chia sẻ ngoài ý muốn.
- [ ] Critical section chỉ chứa thao tác cần thiết để bảo vệ invariant.
- [ ] Không gọi database, HTTP, file, socket hoặc callback khi giữ lock nếu có thể tách.
- [ ] Không chờ connection pool, semaphore, queue hoặc Future trong critical section.
- [ ] Snapshot dùng immutable data hoặc copy sâu khi cần.
- [ ] Đã phân biệt lock wait time với lock hold time.
- [ ] wait()/Condition.await() dùng vòng lặp kiểm tra điều kiện.
- [ ] Không nhầm sleep() với thao tác nhả lock.
- [ ] ReentrantLock luôn unlock trong finally.
- [ ] Lock ordering được xác định khi cần nhiều lock.
- [ ] Coarse/fine-grained lock được chọn theo invariant và benchmark.
- [ ] Concurrent collection không bị hiểu nhầm là atomic cho chuỗi thao tác.
- [ ] Có metrics wait/hold và timeout/rejection.
- [ ] Có thread dump/JFR khi contention tăng.
- [ ] Lock shutdown và resource cleanup theo đúng ownership.

## Kết luận

Lock cần bảo vệ đúng invariant với phạm vi nhỏ nhất có thể. Thời gian giữ lock nên chỉ bao gồm việc đọc hoặc cập nhật trạng thái dùng chung cần tính nhất quán. Database, network, file I/O, chờ pool, callback và xử lý CPU dài thường nên diễn ra sau khi nhả lock, với state/version hoặc token để xác nhận kết quả vẫn hợp lệ.

Hãy phân biệt lock wait time với lock hold time: wait time cho biết thread phải chờ bao lâu; hold time cho biết owner giữ tài nguyên đồng bộ bao lâu. Dùng snapshot immutable, lock granularity phù hợp, API concurrent/atomic và thứ tự lấy lock nhất quán để giảm contention mà vẫn bảo vệ dữ liệu.

Thread dump, JFR và metrics wait/hold giúp xác định lock nào đang làm chậm hệ thống. Đo theo workload thực tế, sửa critical section dài và kiểm tra lại throughput cùng tail latency sẽ giúp giữ tiến triển của tác vụ mà không tạo nghẽn trên tài nguyên dùng chung.

