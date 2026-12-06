# So sánh phương án bảo vệ dữ liệu bằng Lock, Atomic và collection đồng thời

Khi nhiều thread cùng đọc và cập nhật dữ liệu, cần chọn cơ chế đồng bộ dựa trên **invariant mà ứng dụng phải giữ**. `Atomic` phù hợp với một biến hoặc một trạng thái bất biến được thay thế bằng CAS; `Lock` phù hợp khi nhiều bước hoặc nhiều trường phải thay đổi như một giao dịch trong bộ nhớ; concurrent collection bảo vệ cấu trúc và các operation được API cam kết. Không cơ chế nào tự động làm cho mọi object nằm bên trong trở nên thread-safe.

Bài thuộc chương **Thực hành tổng hợp** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 còn thiết thực trong Java hiện đại, gồm `Lock`, atomic variables và concurrent collections. Nội dung dùng bài toán kho hàng để so sánh tính đúng đắn, khả năng mở rộng, chi phí tranh chấp và cách kiểm thử. Chỉ sử dụng API còn áp dụng hiện nay; tiện ích được bổ sung ở phiên bản Java sau sẽ được ghi rõ.

## 1. Bắt đầu từ invariant, không bắt đầu từ API

Invariant là điều kiện phải luôn đúng đối với trạng thái nghiệp vụ. Ví dụ một mặt hàng trong kho có:

- `available`: số lượng còn có thể bán.
- `reserved`: số lượng đã giữ chỗ cho đơn hàng.
- `total`: tổng số lượng đang được quản lý.

Nếu không có nhập kho hoặc xuất kho, invariant có thể là:

\[
available \ge 0,\quad reserved \ge 0,\quad available + reserved = total
\]

Giả sử hai request đồng thời cùng đặt giữ 7 đơn vị trong khi kho chỉ còn 10. Kết quả hợp lệ là chỉ một request thành công; request còn lại phải thất bại. Nếu hai thread cùng đọc 10 rồi cùng ghi 3, ứng dụng có thể báo thành công cả hai lần dù chỉ còn 3 đơn vị. Đây là lost update và làm sai invariant.

Trước khi chọn công cụ, hãy trả lời:

1. Có bao nhiêu biến phải được đọc/cập nhật cùng nhau?
2. Một thao tác có cần nguyên tử trên một key hay trên nhiều key?
3. Có cần giữ invariant giữa nhiều object hoặc nhiều collection không?
4. Tải chủ yếu là đọc hay ghi? Mức tranh chấp dự kiến ra sao?
5. Có cần chờ, timeout, hủy hoặc phối hợp nhiều điều kiện không?

## 2. Ba nhóm công cụ giải quyết ba phạm vi khác nhau

| Cơ chế | Phạm vi bảo vệ chính | Phù hợp khi | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| `AtomicInteger`, `AtomicLong`, `AtomicReference` | Một giá trị hoặc một tham chiếu trạng thái được cập nhật bằng CAS | Counter, sequence, flag, state immutable | Không tự bảo vệ invariant trải trên nhiều biến độc lập |
| `Lock`, `ReentrantLock`, `ReadWriteLock` | Một critical section có thể gồm nhiều thao tác | Nhiều trường phải đổi cùng nhau, thao tác cần điều kiện chờ | Phải unlock đúng cách; có thể contention hoặc deadlock |
| `ConcurrentHashMap`, `ConcurrentLinkedQueue`, `BlockingQueue` và collection đồng thời khác | Cấu trúc collection và các operation được API bảo đảm | Registry, cache, queue, map được nhiều thread truy cập | Không làm object mutable bên trong tự thread-safe; nhiều operation rời nhau không thành transaction |

Các API trong `java.util.concurrent` được đưa vào từ Java 5 và tiếp tục là nền tảng concurrency của Java hiện đại. Một số tiện ích được bổ sung ở các phiên bản sau, ví dụ `LongAdder` và các method `compute` của `ConcurrentHashMap` từ Java 8.

## 3. Atomic: cập nhật một giá trị bằng CAS

CAS (compare-and-set) kiểm tra giá trị hiện tại có còn bằng giá trị thread đã đọc hay không. Nếu đúng, nó thay giá trị bằng giá trị mới như một thao tác nguyên tử; nếu thread khác đã cập nhật trước, CAS thất bại và caller cần đọc lại rồi thử lại.

`AtomicInteger` phù hợp với số lượng đơn lẻ:

```java
private final AtomicInteger available = new AtomicInteger(10);

public boolean reserveOne() {
    for (;;) {
        int current = available.get();
        if (current <= 0) {
            return false;
        }
        if (available.compareAndSet(current, current - 1)) {
            return true;
        }
        // CAS thất bại: thread khác đã thay đổi số lượng.
        // Đọc lại và thử với trạng thái mới.
    }
}
```

Với một biến `available`, CAS giữ invariant `available >= 0`: chỉ thread thắng CAS mới trừ số lượng. Không cần khóa một critical section rộng quanh thao tác này.

## 4. CAS loop phải có điều kiện dừng và phép tính an toàn

CAS loop có thể thử nhiều lần khi tranh chấp cao. Phần tính toán phải dựa trên giá trị vừa đọc, không dựa trên snapshot cũ. Nếu nghiệp vụ có thể không thành công, kiểm tra điều kiện trước khi CAS.

CAS retry không bảo đảm một thread cụ thể sẽ thắng sau một số lần thử hữu hạn. Dưới contention cao, nhiều thread có thể lặp lại phép đọc và CAS thất bại, tiêu tốn CPU. Nếu thao tác có critical section lớn hoặc cần khả năng chờ có kiểm soát, lock có thể đơn giản và hiệu quả hơn.

Không dùng phép cộng/trừ có thể overflow mà không xác định chính sách. Với số lượng kho, từ chối số lượng âm hoặc bằng zero và bảo đảm miền giá trị hợp lệ:

```java
public boolean reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    for (;;) {
        int current = available.get();
        if (current < quantity) {
            return false;
        }
        int updated = current - quantity;
        if (available.compareAndSet(current, updated)) {
            return true;
        }
    }
}
```

CAS giải quyết tính nguyên tử của biến được cập nhật. Nó không tự ghi nhận lịch sử giao dịch, không bảo đảm request chỉ được xử lý một lần qua network retry và không thay thế idempotency key ở tầng nghiệp vụ.

## 5. Khi nào Atomic không đủ?

Giả sử kho cần cập nhật đồng thời hai trường:

```java
available -= quantity;
reserved += quantity;
```

Nếu hai trường là hai atomic variable riêng biệt, mỗi lần cập nhật đều nguyên tử nhưng cả cặp không nguyên tử. Một thread đọc xen giữa có thể thấy `available` đã giảm nhưng `reserved` chưa tăng, làm invariant tạm thời bị vi phạm.

Không giải quyết được vấn đề chỉ bằng cách thay từng `int` thành `AtomicInteger`. Phải bảo vệ cả thao tác nhiều trường bằng một cơ chế chung, hoặc đóng gói trạng thái vào một object bất biến và thay thế một tham chiếu duy nhất.

## 6. AtomicReference cho một trạng thái bất biến

`AtomicReference<T>` có thể quản lý một tham chiếu đến object bất biến. Nếu toàn bộ trường cần cập nhật nằm trong cùng object, CAS thay tham chiếu một cách nguyên tử:

```java
final class StockState {
    final int available;
    final int reserved;

    StockState(int available, int reserved) {
        this.available = available;
        this.reserved = reserved;
    }
}

private final AtomicReference<StockState> state =
    new AtomicReference<StockState>(new StockState(10, 0));

public boolean reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    for (;;) {
        StockState current = state.get();
        if (current.available < quantity) {
            return false;
        }

        StockState updated = new StockState(
            current.available - quantity,
            current.reserved + quantity
        );

        if (state.compareAndSet(current, updated)) {
            return true;
        }
    }
}
```

Hai trường được thay đổi cùng lúc dưới góc nhìn của thread đọc `state`: nó thấy object cũ hoặc object mới, không thấy object đang cập nhật dở. Điều kiện quan trọng là `StockState` phải bất biến sau khi công bố. Nếu các field trỏ tới mutable object bị sửa bên ngoài, bảo vệ bằng `AtomicReference` không còn đủ.

Đổi lại, mỗi lần cập nhật thành công tạo object trạng thái mới; khi contention cao, nhiều object tạm có thể được tạo bởi các lần CAS thất bại. Cần đo allocation và retry trước khi chọn cách này cho workload ghi dày.

## 7. AtomicReference và ABA

CAS thường so sánh giá trị tham chiếu hiện tại với tham chiếu kỳ vọng. Nếu trạng thái đổi từ A sang B rồi trở lại A, CAS có thể thấy lại A và thành công dù đã có thay đổi trung gian. Đây là vấn đề ABA.

Với trạng thái có ý nghĩa phụ thuộc lịch sử hoặc phiên bản, có thể gắn version vào trạng thái hoặc dùng `AtomicStampedReference` để so sánh cả tham chiếu và stamp. Không phải mọi CAS loop đều gặp ABA; chỉ thêm cơ chế version khi invariant cần phát hiện thay đổi trung gian.

## 8. Atomic update function có thể được gọi nhiều lần

Các method như `updateAndGet`, `getAndUpdate` và `accumulateAndGet` tiện cho phép cập nhật dựa trên CAS. Khi contention khiến phép CAS thất bại, function có thể được gọi lại.

Vì vậy, function cập nhật phải không có side effect bên ngoài:

```java
AtomicInteger count = new AtomicInteger();
int newValue = count.updateAndGet(current -> current + 1);
```

Không gửi email, ghi database, tăng một counter khác hoặc phát message bên trong lambda cập nhật. Nếu CAS retry, side effect có thể xảy ra nhiều lần dù chỉ một lần cập nhật trạng thái được commit.

## 9. LongAdder cho metric có nhiều writer

`LongAdder` được thiết kế cho counter thống kê có nhiều thread cập nhật đồng thời. Nó phân tán contention trên nhiều cell và tổng hợp khi gọi `sum()`:

```java
private final LongAdder requests = new LongAdder();

public void recordRequest() {
    requests.increment();
}

public long requestCountSnapshot() {
    return requests.sum();
}
```

Đây là lựa chọn phù hợp cho số liệu throughput, số request hoặc số event. `sum()` trong lúc cập nhật đồng thời không phải snapshot nguyên tử tuyến tính hóa như `AtomicLong.get()`. Không dùng `LongAdder` để quản lý số dư, số lượng kho cần kiểm tra chính xác hoặc bất kỳ invariant nghiệp vụ nào yêu cầu giá trị nhất quán tức thời.

## 10. Lock bảo vệ nhiều thao tác như một critical section

Khi nhiều trường phải được đọc và cập nhật cùng nhau, `Lock` cho phép gom thao tác vào critical section:

```java
private final Lock lock = new ReentrantLock();
private int available = 10;
private int reserved = 0;

public boolean reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    lock.lock();
    try {
        if (available < quantity) {
            return false;
        }
        available -= quantity;
        reserved += quantity;
        return true;
    } finally {
        lock.unlock();
    }
}
```

Khi giữ lock, thread khác dùng cùng lock không thể xen vào giữa hai phép cập nhật. Invariant `available + reserved` được giữ qua toàn bộ critical section đối với các thread tuân thủ cùng lock.

## 11. Vì sao unlock phải nằm trong finally?

Nếu code ném exception hoặc return sớm trước khi unlock, lock có thể bị giữ mãi và các thread khác không tiến triển. Mẫu chuẩn là:

```java
lock.lock();
try {
    // Đọc và cập nhật trạng thái được bảo vệ.
} finally {
    lock.unlock();
}
```

Chỉ thread đã acquire lock mới được unlock. Không gọi `unlock()` khi chưa giữ lock. Giữ critical section ngắn; tránh gọi network, database, callback không kiểm soát hoặc chờ tác vụ bên ngoài trong lúc đang giữ lock.

## 12. Lock, synchronized và lựa chọn phù hợp

`synchronized` vẫn là cơ chế đồng bộ hiện hành của Java. Nó phù hợp với critical section đơn giản, có phạm vi lexical rõ và tự giải phóng monitor khi thoát block/method, kể cả khi có exception.

`Lock` như `ReentrantLock` hữu ích khi cần khả năng bổ sung:

- `tryLock()` để thử lấy lock mà không chờ vô hạn.
- `tryLock(timeout, unit)` để giới hạn thời gian chờ.
- `lockInterruptibly()` để cho phép hủy khi thread bị interrupt.
- `Condition` để quản lý nhiều condition queue trên cùng lock.
- Tùy chọn fairness trong một số implementation.

Không chuyển mọi `synchronized` thành `ReentrantLock` theo thói quen. Chọn API đơn giản nhất đáp ứng yêu cầu đồng bộ.

## 13. tryLock và timeout

Nếu một thao tác không được phép chờ vô hạn, `tryLock` giúp áp dụng deadline:

```java
if (lock.tryLock(200, TimeUnit.MILLISECONDS)) {
    try {
        updateState();
    } finally {
        lock.unlock();
    }
} else {
    handleBusyResource();
}
```

Method có timeout có thể ném `InterruptedException`; caller cần giữ đúng chính sách interrupt, thường là truyền tiếp exception hoặc khôi phục interrupt status khi bắt exception mà không thể truyền tiếp. Timeout lock không tự bảo đảm toàn bộ request kết thúc trong deadline nếu phần code sau khi lấy lock còn chờ tài nguyên khác.

## 14. ReentrantReadWriteLock cho workload đọc nhiều

`ReentrantReadWriteLock` có read lock cho phép nhiều reader đồng thời và write lock loại trừ reader/writer khác. Nó có thể hữu ích khi:

- Đọc thường xuyên hơn ghi.
- Critical section đọc đủ dài để chi phí lock đáng kể.
- Dữ liệu đọc có thể chia sẻ và writer hiếm hơn.

Không mặc định read-write lock luôn nhanh hơn một `ReentrantLock`. Với critical section rất ngắn, chi phí quản lý read/write lock có thể lớn hơn lợi ích. Cần benchmark bằng workload đại diện và theo dõi writer starvation/fairness theo cấu hình.

## 15. Condition cho phối hợp trạng thái

`Condition` cho phép thread chờ một điều kiện gắn với lock. Ví dụ consumer chờ kho có hàng:

```java
private final Lock lock = new ReentrantLock();
private final Condition stockAvailable = lock.newCondition();
private int available;

public void awaitStock() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        while (available == 0) {
            stockAvailable.await();
        }
        available--;
    } finally {
        lock.unlock();
    }
}

public void addStock(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }
    lock.lock();
    try {
        available += quantity;
        stockAvailable.signalAll();
    } finally {
        lock.unlock();
    }
}
```

Luôn kiểm tra điều kiện trong vòng `while`, không dùng `if`, vì thread có thể thức dậy giả (spurious wakeup) hoặc điều kiện đã thay đổi trước khi thread lấy lại lock. Gọi `signal()`/`signalAll()` khi trạng thái liên quan đã được cập nhật dưới cùng lock.

## 16. ConcurrentHashMap bảo vệ cấu trúc map

`ConcurrentHashMap` cho phép nhiều thread truy cập map đồng thời mà không cần bọc toàn bộ map bằng một lock bên ngoài cho mỗi thao tác cơ bản:

```java
private final ConcurrentMap<String, String> sessions =
    new ConcurrentHashMap<String, String>();

public void register(String sessionId, String userId) {
    sessions.put(sessionId, userId);
}

public String findUser(String sessionId) {
    return sessions.get(sessionId);
}
```

Các thao tác như `get`, `put`, `remove` và `putIfAbsent` có hợp đồng concurrency của map. `ConcurrentHashMap` không cho phép key hoặc value là `null`; điều này giúp `null` có thể biểu thị không có mapping trong các thao tác truy vấn.

## 17. Dùng putIfAbsent thay cho check-then-act

Mẫu sau không an toàn khi nhiều thread cùng chạy:

```java
if (!sessions.containsKey(sessionId)) {
    sessions.put(sessionId, userId);
}
```

Hai thread có thể cùng thấy key chưa tồn tại rồi cùng put, khiến kết quả phụ thuộc thứ tự ghi. Dùng một operation nguyên tử:

```java
String existing = sessions.putIfAbsent(sessionId, userId);
if (existing == null) {
    // Thread này đã thêm mapping.
} else {
    // Mapping đã tồn tại.
}
```

`putIfAbsent` làm cho quyết định kiểm tra-và-thêm trở thành một thao tác map. Nếu cần thay đổi nhiều key hoặc phối hợp map với trạng thái bên ngoài, operation này không tạo transaction xuyên các tài nguyên đó.

## 18. compute và computeIfAbsent theo từng key

Java 8 bổ sung các method như `compute`, `computeIfAbsent`, `computeIfPresent` và `merge` vào `ConcurrentMap`/`ConcurrentHashMap`. Chúng hữu ích khi muốn cập nhật mapping theo key:

```java
ConcurrentMap<String, AtomicInteger> stockBySku =
    new ConcurrentHashMap<String, AtomicInteger>();

AtomicInteger stock = stockBySku.computeIfAbsent(
    "SKU-100",
    sku -> new AtomicInteger(10)
);
```

`computeIfAbsent` bảo đảm việc cài đặt mapping cho key theo hợp đồng của map. Mapping function nên ngắn, đơn giản và không thực hiện thao tác cập nhật đệ quy lên chính map. Không đặt I/O chậm hoặc side effect nghiệp vụ vào function này.

## 19. Collection đồng thời không bảo vệ object mutable bên trong

Map sau đây có cấu trúc thread-safe, nhưng object `ArrayList` được lưu làm value vẫn mutable và không thread-safe:

```java
ConcurrentMap<String, List<String>> tags =
    new ConcurrentHashMap<String, List<String>>();
```

Hai thread cùng lấy list của một key rồi gọi `add()` có thể gây race condition. Các lựa chọn:

- Dùng collection đồng thời làm value nếu thao tác phù hợp, ví dụ `CopyOnWriteArrayList` cho workload đọc nhiều, ghi ít.
- Dùng lock riêng cho từng value hoặc cho thao tác cập nhật.
- Thay value bằng object bất biến và cập nhật qua `compute`.
- Thiết kế dữ liệu theo hướng một owner thread quản lý mutable state.

Thread-safety của container và thread-safety của phần tử là hai vấn đề riêng.

## 20. Compound operation trên nhiều key

Ngay cả khi mỗi operation của `ConcurrentHashMap` là thread-safe, chuỗi operation vẫn có thể không nguyên tử:

```java
int from = balances.get(source).get();
int to = balances.get(target).get();
balances.get(source).set(from - amount);
balances.get(target).set(to + amount);
```

Đoạn code không bảo vệ invariant tổng số dư giữa hai tài khoản. Thread khác có thể đọc hoặc cập nhật xen giữa; việc dùng concurrent map và atomic value không biến chuyển tiền thành một transaction.

Nếu nghiệp vụ yêu cầu cập nhật hai tài khoản cùng lúc, cần một chiến lược đồng bộ chung, chẳng hạn lock theo cặp tài khoản với thứ tự khóa xác định, một lock quản lý ledger, hoặc transaction tại data store. Không dùng concurrent collection như thay thế transaction.

## 21. ConcurrentLinkedQueue và BlockingQueue

Chọn collection theo semantics của bài toán:

| Collection | Đặc điểm | Ví dụ |
| --- | --- | --- |
| `ConcurrentLinkedQueue` | Queue không khóa (non-blocking), không giới hạn dung lượng, thao tác thread-safe | Hàng đợi event khi producer/consumer không cần chờ vì full/empty |
| `ArrayBlockingQueue` | Queue bounded, thao tác put/take có thể block | Giới hạn backlog và tạo backpressure |
| `LinkedBlockingQueue` | Queue có thể bounded hoặc mặc định dung lượng lớn theo constructor | Pipeline producer/consumer |
| `CopyOnWriteArrayList` | Mỗi lần ghi tạo bản sao mảng; iterator đọc snapshot | Danh sách listener đọc nhiều, thay đổi hiếm |

Không dùng queue không giới hạn cho luồng producer nhanh hơn consumer trong thời gian dài nếu hệ thống cần giới hạn memory. `BlockingQueue` giúp biểu đạt chờ khi đầy/rỗng và backpressure rõ ràng.

## 22. Weakly consistent iterator và snapshot

Iterator của nhiều concurrent collection là weakly consistent: nó không ném `ConcurrentModificationException` chỉ vì map thay đổi đồng thời và có thể phản ánh một phần thay đổi xảy ra trong lúc duyệt. Nó không nhất thiết đại diện snapshot tại một thời điểm duy nhất.

Nếu cần báo cáo nhất quán theo một mốc, phải tạo snapshot theo chiến lược đồng bộ phù hợp hoặc dùng nguồn dữ liệu có snapshot semantics. Không dùng vòng lặp qua `ConcurrentHashMap` để kiểm tra invariant toàn cục trong khi writer vẫn cập nhật.

## 23. Memory visibility và happens-before

Đồng bộ hóa không chỉ ngăn hai thread ghi cùng lúc; nó còn bảo đảm visibility và thứ tự quan sát dữ liệu.

- Unlock một `Lock` và lần lock thành công tiếp theo trên cùng lock có quan hệ happens-before.
- Ghi volatile và lần đọc volatile tương ứng bảo đảm visibility theo Java Memory Model.
- Atomic variable có các memory effects được định nghĩa bởi API; CAS vừa cập nhật nguyên tử vừa tạo các bảo đảm visibility tương ứng.
- Các operation concurrent collection có memory consistency effects được mô tả trong API; hành động trước khi đưa object vào collection có thể được nhìn thấy bởi thread lấy object đó ra.

Không dựa vào thời điểm chạy thread hoặc thứ tự log để suy ra visibility. Dùng đúng cơ chế publication và synchronization.

## 24. Chọn granularity của lock

Một lock toàn cục đơn giản nhưng có thể làm các key độc lập chặn nhau. Lock quá nhỏ làm tăng độ phức tạp và nguy cơ deadlock.

| Thiết kế | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Một lock cho toàn bộ service | Dễ giữ invariant rộng | Contention cao, throughput bị giới hạn |
| Một lock cho mỗi SKU | Các SKU độc lập có thể tiến triển song song | Phải quản lý lifecycle lock và thao tác nhiều SKU |
| Striped locks | Giới hạn số lock, giảm contention so với global lock | Hai key khác nhau có thể va vào cùng stripe |
| Atomic per value | Không cần lock cho cập nhật độc lập | Khó giữ invariant xuyên nhiều value |
| Concurrent map + immutable value | Tra cứu đồng thời và cập nhật mapping rõ | Cập nhật nhiều key vẫn cần coordination |

Chọn granularity theo phạm vi invariant. Không tối ưu contention trước khi xác định đúng phạm vi dữ liệu cần nhất quán.

## 25. Deadlock khi phối hợp nhiều lock

Deadlock có thể xảy ra nếu thread A giữ lock X rồi chờ Y, trong khi thread B giữ Y rồi chờ X. Khi cần khóa nhiều tài nguyên, định nghĩa thứ tự toàn cục, ví dụ luôn khóa theo thứ tự account ID tăng dần.

Một số biện pháp:

- Giữ lock trong thời gian ngắn.
- Không gọi callback hoặc code bên ngoài khi đang giữ lock.
- Dùng thứ tự khóa nhất quán.
- Dùng `tryLock` với timeout khi phù hợp và có cách rollback rõ.
- Theo dõi thread dump và lock contention khi vận hành.

Timeout không tự giải quyết deadlock nếu code không xử lý đúng trạng thái đã acquire một phần lock.

## 26. Lock fairness và throughput

`ReentrantLock` có thể được tạo với fairness policy:

```java
Lock fairLock = new ReentrantLock(true);
Lock throughputLock = new ReentrantLock(false);
```

Fair lock cố gắng ưu tiên thread chờ lâu hơn theo cơ chế hàng đợi của implementation, nhưng có thể giảm throughput và không bảo đảm lịch chạy của OS. Non-fair lock thường cho phép thread mới lấy lock trước thread đang chờ, có thể tăng throughput nhưng một số thread có thể chờ lâu.

Không bật fairness chỉ vì muốn “công bằng” theo cảm giác. Đo throughput và tail latency dưới tải cạnh tranh đại diện.

## 27. CopyOnWriteArrayList cho danh sách đọc nhiều

`CopyOnWriteArrayList` tạo bản sao mảng nội bộ khi cập nhật. Iterator nhìn snapshot tại thời điểm tạo và không cần khóa ngoài khi duyệt:

```java
private final CopyOnWriteArrayList<Runnable> listeners =
    new CopyOnWriteArrayList<Runnable>();

public void addListener(Runnable listener) {
    listeners.add(listener);
}

public void notifyListeners() {
    for (Runnable listener : listeners) {
        listener.run();
    }
}
```

Phù hợp với registry listener có nhiều lần đọc/duyệt nhưng ít thay đổi. Không phù hợp với list lớn bị ghi liên tục vì mỗi lần ghi phải sao chép mảng. Callback listener cũng cần có chính sách lỗi và thời gian chạy riêng; collection thread-safe không làm callback an toàn.

## 28. Thiết kế minh họa: kho hàng với một lock

Khi invariant bao gồm `available` và `reserved`, một `ReentrantLock` đơn giản và dễ kiểm chứng:

```java
public final class InventoryItem {
    private final Lock lock = new ReentrantLock();
    private int available;
    private int reserved;

    public InventoryItem(int initialStock) {
        if (initialStock < 0) {
            throw new IllegalArgumentException("negative stock");
        }
        this.available = initialStock;
        this.reserved = 0;
    }

    public boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        lock.lock();
        try {
            if (available < quantity) {
                return false;
            }
            available -= quantity;
            reserved += quantity;
            return true;
        } finally {
            lock.unlock();
        }
    }

    public int[] snapshot() {
        lock.lock();
        try {
            return new int[] { available, reserved };
        } finally {
            lock.unlock();
        }
    }
}
```

Snapshot cũng dùng cùng lock để không đọc hai trường ở hai thời điểm khác nhau. Mảng trả về là bản sao chứa hai giá trị primitive, caller không thể thay đổi trạng thái nội bộ.

## 29. Thiết kế minh họa: map SKU tới atomic counter

Nếu mỗi SKU chỉ có một số lượng độc lập và invariant không trải qua SKU khác, map đồng thời kết hợp atomic value là lựa chọn phù hợp:

```java
public final class StockRegistry {
    private final ConcurrentMap<String, AtomicInteger> stockBySku =
        new ConcurrentHashMap<String, AtomicInteger>();

    public AtomicInteger registerIfAbsent(String sku, int initialStock) {
        if (initialStock < 0) {
            throw new IllegalArgumentException("negative stock");
        }

        AtomicInteger candidate = new AtomicInteger(initialStock);
        AtomicInteger existing = stockBySku.putIfAbsent(sku, candidate);
        return existing == null ? candidate : existing;
    }

    public boolean reserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        AtomicInteger stock = stockBySku.get(sku);
        if (stock == null) {
            return false;
        }

        for (;;) {
            int current = stock.get();
            if (current < quantity) {
                return false;
            }
            if (stock.compareAndSet(current, current - quantity)) {
                return true;
            }
        }
    }
}
```

Ví dụ trả `AtomicInteger` từ `registerIfAbsent` để minh họa; API production nên cân nhắc không để caller sửa counter tùy ý. Có thể trả một facade chỉ cung cấp `reserve`, `getAvailable` và các operation được phép. Việc `putIfAbsent` giải quyết race khi đăng ký cùng SKU, còn CAS bảo vệ số lượng của SKU đó.

## 30. Khi nào cần phối hợp nhiều SKU?

Một đơn hàng gồm nhiều SKU cần giữ tất cả hoặc không giữ SKU nào. Nếu chỉ gọi `reserve()` lần lượt, có thể giữ thành công SKU thứ nhất rồi thất bại ở SKU thứ hai; ứng dụng phải rollback phần đã giữ. Trong lúc rollback, thread khác có thể quan sát trạng thái trung gian nếu không có coordination chung.

Các hướng thiết kế:

- Dùng một lock quản lý transaction đơn hàng và cập nhật toàn bộ SKU trong critical section.
- Dùng lock theo SKU theo thứ tự cố định, kiểm tra đủ tồn kho rồi cập nhật; rollback khi cần.
- Đưa reservation vào database transaction nếu dữ liệu là nguồn sự thật bền vững và có nhiều process.
- Dùng reservation state machine/idempotency để xử lý retry và lỗi mạng.

Atomic và concurrent map bảo vệ từng operation trong JVM; chúng không tạo transaction phân tán hay transaction bền vững qua process restart.

## 31. Kiểm thử race condition và invariant

Test concurrency phải kiểm tra kết quả nghiệp vụ và invariant sau khi nhiều thread cùng hoạt động:

1. Khởi tạo kho với số lượng biết trước.
2. Tạo nhiều worker đồng thời gọi reserve với tổng nhu cầu lớn hơn tồn kho.
3. Đếm số request thành công.
4. Xác nhận tổng số lượng thành công không vượt số ban đầu.
5. Kiểm tra `available` không âm và `available + reserved` không đổi.
6. Lặp lại với nhiều mức contention và nhiều lần chạy.

Dùng `CountDownLatch` hoặc barrier để các thread bắt đầu gần cùng thời điểm; tránh test chỉ chạy tuần tự do scheduler.

## 32. Kiểm thử nhiều phương án bằng cùng workload

So sánh ba implementation với cùng contract:

| Implementation | Contract cần test |
| --- | --- |
| CAS trên `AtomicInteger` | Không bao giờ reserve quá số lượng; counter cuối chính xác |
| `ReentrantLock` bảo vệ hai trường | Invariant `available + reserved = total` luôn được giữ khi snapshot qua lock |
| `ConcurrentHashMap` + atomic per SKU | Không âm từng SKU; tổng theo từng SKU chính xác; không tuyên bố atomic xuyên SKU |

Test nên bao gồm:

- Nhiều thread cùng cập nhật một key.
- Nhiều thread cập nhật các key độc lập.
- Đăng ký cùng key đồng thời.
- Snapshot trong lúc writer chạy.
- Quantity bằng zero, âm hoặc lớn hơn tồn kho.
- Exception trong critical section và khả năng thread khác tiếp tục lấy lock.
- Timeout/interrupt khi chờ lock.

Không dùng `Thread.sleep()` để giả lập thứ tự race mong muốn; dùng latch/barrier và assertion về invariant.

## 33. Đo hiệu năng sau khi đúng về mặt dữ liệu

Benchmark phải giữ cùng workload, dữ liệu, số thread và tỷ lệ đọc/ghi. Đo throughput cùng latency phân vị; theo dõi allocation, CPU và contention. Một phương án có throughput cao nhưng tail latency xấu hoặc không giữ invariant không phải lựa chọn hợp lệ.

JMH phù hợp để so sánh operation nhỏ trong JVM; benchmark service end-to-end cần load test và quan sát runtime thực. Chạy nhiều fork và tránh các phép đo đồng thời tranh CPU trên cùng host.

Không kết luận concurrent collection luôn nhanh hơn lock hoặc atomic luôn nhanh hơn mọi phương án. Kết quả phụ thuộc mức contention, critical section, số key, workload và implementation JVM.

## 34. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng Atomic cho nhiều biến độc lập nhưng cần invariant chung | Thread khác thấy trạng thái cập nhật dở | Dùng lock chung hoặc immutable state qua AtomicReference |
| Dùng `ConcurrentHashMap` rồi sửa value mutable không đồng bộ | Race bên trong value | Dùng value thread-safe, immutable hoặc lock |
| Dùng check-then-act với `containsKey` rồi `put` | Hai thread cùng vượt qua kiểm tra | Dùng `putIfAbsent` hoặc `computeIfAbsent` |
| Nghĩ iterator concurrent là snapshot | Báo cáo có thể trộn các thời điểm | Tạo snapshot theo chiến lược nhất quán |
| Dùng LongAdder cho số dư nghiệp vụ | `sum()` không phải snapshot tuyến tính hóa khi có update đồng thời | Dùng AtomicLong hoặc lock theo invariant |
| Có side effect trong CAS update lambda | Side effect có thể chạy nhiều lần | Giữ function thuần, thực hiện side effect sau commit |
| Quên unlock trong finally | Thread khác có thể bị chặn vô hạn | Dùng try/finally |
| Gọi I/O khi giữ lock | Critical section dài, contention tăng | Tách I/O khỏi vùng đồng bộ |
| Khóa nhiều tài nguyên không theo thứ tự | Deadlock | Định nghĩa thứ tự lock toàn cục |
| Dùng lock quá rộng | Giảm throughput | Chia sẻ theo phạm vi invariant, đo trước khi tối ưu |
| Dùng lock quá nhỏ | Khó giữ invariant xuyên object | Xác định transaction boundary trước |
| Nhầm atomicity trong JVM với transaction database | Mất dữ liệu khi process lỗi hoặc nhiều instance | Dùng transaction bền vững/idempotency ở tầng lưu trữ |

## 35. Bài thực hành

### Bài 1: Chọn Atomic hay Lock

**Câu hỏi:** Một metric chỉ cần tăng một đơn vị mỗi request. Cơ chế nào phù hợp?

**Đáp án:** `AtomicLong` hoặc `LongAdder` tùy yêu cầu snapshot và contention. Nếu cần đọc giá trị tuyến tính hóa tức thời, dùng `AtomicLong`; nếu là metric nhiều writer và chấp nhận snapshot tổng hợp, cân nhắc `LongAdder`.

### Bài 2: Bảo vệ invariant nhiều trường

**Câu hỏi:** Cần cập nhật `available` và `reserved` cùng lúc. Dùng hai `AtomicInteger` riêng có đủ không?

**Đáp án:** Không. Mỗi biến riêng lẻ atomic nhưng cặp cập nhật không nguyên tử. Dùng lock chung hoặc `AtomicReference` trỏ tới state object bất biến.

### Bài 3: Đăng ký key đồng thời

**Câu hỏi:** Vì sao `containsKey()` rồi `put()` không an toàn?

**Đáp án:** Hai thread có thể cùng thấy key chưa tồn tại. Dùng `putIfAbsent()` hoặc `computeIfAbsent()` để thực hiện quyết định trên key theo operation atomic của map.

### Bài 4: Mutable value

**Câu hỏi:** `ConcurrentHashMap<String, ArrayList<String>>` có làm các `ArrayList` thread-safe không?

**Đáp án:** Không. Map bảo vệ cấu trúc và operation của map; list bên trong cần cơ chế đồng bộ riêng hoặc được thay bằng collection/value phù hợp.

### Bài 5: Chuyển tiền giữa hai tài khoản

**Câu hỏi:** Mỗi balance là `AtomicLong` và map là `ConcurrentHashMap`. Có đủ để chuyển tiền nguyên tử không?

**Đáp án:** Không. Hai balance có thể bị quan sát ở trạng thái trung gian. Cần lock chung theo thứ tự xác định hoặc transaction tại data store.

### Bài 6: CAS update function

**Câu hỏi:** Có nên gửi message trong lambda của `updateAndGet()` không?

**Đáp án:** Không. Lambda có thể được gọi lại khi CAS thất bại; side effect có thể lặp. Chỉ tính giá trị mới trong lambda và phát message sau khi cập nhật thành công theo thiết kế idempotent.

### Bài 7: Collection iterator

**Câu hỏi:** Duyệt `ConcurrentHashMap` trong khi writer cập nhật có tạo snapshot chính xác tại một thời điểm không?

**Đáp án:** Không. Iterator weakly consistent; cần snapshot hoặc coordination nếu báo cáo yêu cầu một mốc nhất quán.

## 36. Quy tắc lựa chọn trong Java hiện đại

1. Viết invariant và phạm vi transaction trong bộ nhớ trước khi chọn API.
2. Dùng atomic variable cho một giá trị độc lập hoặc một immutable state được thay bằng CAS.
3. Dùng `AtomicReference` khi nhiều trường có thể được đóng gói thành một object bất biến.
4. Dùng `LongAdder` cho metric nhiều writer khi không cần snapshot tuyến tính hóa.
5. Dùng `Lock` hoặc `synchronized` khi nhiều thao tác phải giữ invariant chung.
6. Dùng `try/finally` để luôn giải phóng lock; cân nhắc timeout/interrupt khi cần hủy.
7. Dùng concurrent collection cho cấu trúc và operation được API bảo vệ.
8. Không giả định object mutable nằm trong concurrent collection tự thread-safe.
9. Dùng `putIfAbsent`, `compute` hoặc operation nguyên tử thay cho check-then-act.
10. Không coi nhiều operation map là transaction nhiều key.
11. Định nghĩa thứ tự khi giữ nhiều lock và giữ critical section ngắn.
12. Kiểm thử invariant dưới contention, rồi benchmark cùng workload trước khi chọn phương án.

`Atomic`, `Lock` và concurrent collection là các công cụ bổ sung cho nhau. Chọn đúng phạm vi bảo vệ giúp dữ liệu không bị race, tránh đồng bộ quá rộng và giữ cho thiết kế có thể kiểm chứng. Với trạng thái nghiệp vụ nhiều trường hoặc nhiều tài nguyên, hãy bảo vệ invariant ở đúng ranh giới giao dịch thay vì chỉ thay từng biến bằng một lớp atomic.

## Tài liệu API tham khảo

- [Lock — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [ReentrantLock — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [AtomicInteger — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
- [AtomicReference — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
- [LongAdder — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
- [ConcurrentHashMap — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [BlockingQueue — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java Concurrency Utilities](https://docs.oracle.com/en/java/javase/25/core/java-concurrency.html)
