# Quản lý khóa theo đường dẫn hoặc khóa đối tượng

Khi nhiều thread trong cùng một JVM cùng truy cập dữ liệu tệp, ứng dụng cần một quy tắc phối hợp để tránh hai thao tác xung đột. Một cách phổ biến là khóa theo **đường dẫn tệp**: mọi thao tác đọc/ghi cùng một đường dẫn dùng chung một khóa. Một cách khác là khóa theo **đối tượng nghiệp vụ**: các thao tác trên cùng một customer, order hoặc record ID dùng chung một khóa, dù dữ liệu của đối tượng nằm ở một hay nhiều tệp.

Hai cách khóa giải quyết những ranh giới khác nhau. Khóa theo đường dẫn bảo vệ tài nguyên tệp cụ thể. Khóa theo đối tượng bảo vệ trạng thái logic và các thao tác nhiều bước của một đối tượng nghiệp vụ. Chọn sai phạm vi khóa có thể dẫn đến mất cập nhật, dữ liệu không nhất quán, deadlock hoặc giảm khả năng chạy song song.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, nơi ứng dụng Java dùng `Path`, `Files`, định dạng bản ghi và cấu trúc thư mục để lưu trữ dữ liệu bền vững. Các ví dụ dùng Java 11 trở lên. Nội dung tập trung vào phối hợp thread trong một tiến trình; khóa trong JVM không tự phối hợp với một JVM hoặc tiến trình khác.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt khóa theo đường dẫn, khóa theo ID đối tượng và monitor của một object instance.
- Chọn khóa đủ rộng để bảo vệ toàn bộ thao tác đọc-sửa-ghi.
- Dùng `synchronized`, `ReentrantLock` và `ReentrantReadWriteLock` phù hợp.
- Tạo registry khóa an toàn bằng `ConcurrentHashMap` hoặc dùng striped locks.
- Chuẩn hóa khóa đường dẫn và nhận diện alias do relative path, symbolic link hoặc khác biệt filesystem.
- Tránh rò rỉ bộ nhớ trong lock registry, race condition khi thu hồi khóa và deadlock.
- Kiểm thử tính đúng đắn khi nhiều thread cùng truy cập một tệp hoặc một đối tượng.
- Phân biệt khóa trong JVM với `FileLock` dùng cho phối hợp liên tiến trình.

## 1. Vì sao cần khóa trong một tiến trình?

Giả sử một ứng dụng có hai thread cùng cập nhật số dư trong tệp `accounts/A-1001.dat`. Cả hai cùng đọc giá trị `100`, thread thứ nhất cộng `20`, thread thứ hai trừ `10`. Nếu không có phối hợp, hai thread có thể lần lượt ghi `120` và `90`; kết quả cuối cùng mất một cập nhật.

Đây là lỗi read-modify-write. Từng lời gọi `Files.readString`, `Files.writeString` hoặc `FileChannel.write` có thể hoàn tất bình thường, nhưng chuỗi thao tác nghiệp vụ không được thực hiện như một đơn vị phối hợp.

Một khóa tạo ra critical section (vùng tới hạn): tại một thời điểm chỉ thread nắm khóa mới được thực hiện phần thao tác được bảo vệ. Các thread khác phải chờ hoặc xử lý timeout/cancellation theo chính sách.

```text
Thread A                  Thread B
   |                         |
   | acquire lock            | acquire lock -> wait
   v                         |
 read current value          |
 calculate new value         |
 write / publish             |
   |                         |
 release lock                |
                             v
                       acquire lock
                       read latest value
                       calculate new value
                       write / publish
                       release lock
```

Khóa chỉ có tác dụng nếu tất cả đường code có thể xung đột đều tuân theo cùng một quy ước. Một thread bỏ qua khóa vẫn có thể làm hỏng giả định của thread khác.

## 2. Chọn phạm vi khóa: đường dẫn hay đối tượng?

| Kiểu khóa | Khóa đại diện cho | Dùng khi | Rủi ro nếu chọn sai |
|---|---|---|---|
| Theo đường dẫn | Một vị trí tệp cụ thể | Nhiều thao tác truy cập cùng tệp, bất kể thread gọi từ service nào | Hai đường dẫn khác nhau nhưng cùng trỏ đến một tệp có thể dùng hai khóa khác nhau. |
| Theo ID đối tượng | Một thực thể nghiệp vụ ổn định | Một đối tượng có nhiều tệp hoặc nhiều bước cập nhật cần nhất quán | Các bản sao object cùng ID nhưng dùng monitor riêng sẽ không phối hợp. |
| Theo object instance | Một đối tượng Java cụ thể | Nhiều thread chia sẻ cùng một aggregate instance | Hai instance đại diện cùng record không dùng chung monitor. |
| Theo bucket/stripe | Một nhóm khóa được ánh xạ vào số khóa cố định | Cần giới hạn bộ nhớ của lock registry | Các đối tượng khác nhau có thể bị khóa chung, làm giảm concurrency. |

### Ví dụ chọn theo đường dẫn

Nếu mỗi customer được lưu trong một tệp riêng và thao tác cập nhật chỉ tác động đến đúng một tệp, khóa theo path có thể là lựa chọn tự nhiên:

```text
data/customers/C-1001.json  -> lock của C-1001.json
data/customers/C-1002.json  -> lock của C-1002.json
```

Hai thread cập nhật hai customer khác nhau có thể chạy song song; hai thread cập nhật cùng customer phải tuần tự.

### Ví dụ chọn theo đối tượng nghiệp vụ

Nếu một order được lưu thành `orders/<id>.json`, `orders/<id>.index` và một tệp attachment metadata, thao tác cập nhật order có thể phải thay đổi nhiều đường dẫn. Khóa theo order ID bảo vệ toàn bộ trạng thái logic của order trong một critical section.

Nếu chỉ khóa từng tệp riêng lẻ, một reader có thể quan sát JSON mới nhưng index cũ. Khóa theo đối tượng cho phép phối hợp chuỗi cập nhật liên quan, miễn là mọi reader/writer cùng tuân thủ quy ước và trạng thái công bố được thiết kế phù hợp.

## 3. `synchronized`: khóa theo object monitor

Trong Java, mỗi object có một monitor. Khối `synchronized (object)` chỉ cho một thread tại một thời điểm đi vào khối đồng bộ trên cùng object monitor. Monitor có tính reentrant: thread đang giữ monitor có thể vào lại một khối synchronized trên chính object đó.

```java
final class CustomerCache {
    private final Object monitor = new Object();
    private CustomerState state;

    CustomerState read() {
        synchronized (monitor) {
            return state;
        }
    }

    void update(CustomerState next) {
        synchronized (monitor) {
            state = next;
        }
    }
}
```

Ở đây, `monitor` là một object riêng, không được thay thế trong suốt vòng đời của `CustomerCache`. Các phương thức dùng cùng monitor để phối hợp.

### Vì sao không nên `synchronized(path)`?

`Path` có thể có `equals()` để so sánh hai giá trị đường dẫn, nhưng monitor của Java dựa trên **identity của object**, không dựa trên `equals()`. Hai thread có thể tạo hai object `Path` khác nhau nhưng biểu diễn cùng đường dẫn:

```java
Path first = Path.of("data", "records", "A-1.dat");
Path second = Path.of("data/records/A-1.dat");

System.out.println(first.equals(second)); // Có thể true với cùng provider
System.out.println(first == second);      // false: hai object khác nhau
```

`synchronized(first)` và `synchronized(second)` khóa hai monitor khác nhau dù hai path có thể bằng nhau theo `equals()`. Tương tự, không dùng `synchronized(new Object())` bên trong mỗi lần gọi vì mỗi thread sẽ tạo một monitor riêng.

### Khi nào dùng synchronized?

- Trạng thái được sở hữu bởi một object instance duy nhất.
- Critical section ngắn và không cần timeout hoặc khả năng chờ có thể ngắt.
- Muốn cú pháp đơn giản, tự động nhả monitor khi thoát khối.

Không giữ monitor trong lúc thực hiện I/O chậm nếu có thể tránh. I/O có thể chờ thiết bị hoặc filesystem lâu, khiến các thread khác bị chặn. Tuy nhiên, nếu cần bảo vệ toàn bộ read-modify-write, không được nhả khóa giữa chừng rồi tiếp tục ghi dựa trên dữ liệu cũ; hãy thiết kế lại ranh giới giao dịch hoặc dùng cơ chế commit/version phù hợp.

## 4. `ReentrantLock`: khóa tường minh

`ReentrantLock` cung cấp thao tác khóa và mở khóa tường minh. So với `synchronized`, nó hỗ trợ:

- `lockInterruptibly()` để chờ khóa nhưng có thể phản hồi interrupt.
- `tryLock()` để thử lấy khóa ngay hoặc với timeout.
- Tùy chọn fairness khi khởi tạo.
- Nhiều `Condition` để thread chờ các điều kiện khác nhau.

Ví dụ:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class RecordUpdater {
    private final Lock lock = new ReentrantLock();

    void update() {
        lock.lock();
        try {
            readModifyAndWrite();
        } finally {
            lock.unlock();
        }
    }
}
```

`unlock()` phải nằm trong `finally`; nếu code ném exception trước khi nhả khóa, thread khác có thể chờ vô hạn. Chỉ thread đã lấy khóa mới được gọi `unlock()`.

### Chờ có thể bị ngắt

```java
void updateInterruptibly() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        readModifyAndWrite();
    } finally {
        lock.unlock();
    }
}
```

Nếu thread bị interrupt trong lúc chờ, `lockInterruptibly()` ném `InterruptedException` và thread không sở hữu khóa. Không đặt `unlock()` cho một lần lấy khóa chưa thành công.

### Timeout khi chờ khóa

```java
boolean updateWithTimeout() throws InterruptedException {
    if (!lock.tryLock(500, java.util.concurrent.TimeUnit.MILLISECONDS)) {
        return false;
    }

    try {
        readModifyAndWrite();
        return true;
    } finally {
        lock.unlock();
    }
}
```

Timeout giúp ứng dụng không chờ vô hạn khi contention tăng. Khi trả về `false`, caller cần có chính sách rõ: retry có backoff, trả lỗi bận, hoặc đưa yêu cầu vào hàng đợi. Không tự động thực hiện thao tác ngoài khóa sau khi timeout.

### Fairness

`new ReentrantLock(true)` yêu cầu chế độ fair, ưu tiên thread đã chờ lâu hơn theo hàng đợi khóa. Fairness có thể giảm nguy cơ một thread bị đói nhưng thường làm giảm throughput. Chế độ mặc định không fair có thể hiệu quả hơn khi contention thấp. Hãy đo theo workload; fairness không phải bảo đảm thứ tự hoàn tất nghiệp vụ tuyệt đối.

## 5. Khóa đọc/ghi với ReentrantReadWriteLock

Nếu dữ liệu được đọc thường xuyên và cập nhật ít hơn, `ReentrantReadWriteLock` cho phép nhiều reader cùng giữ read lock, trong khi writer cần write lock độc quyền.

```java
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class CustomerRecord {
    private final ReadWriteLock lock = new ReentrantReadWriteLock();
    private CustomerState state;

    CustomerState read() {
        lock.readLock().lock();
        try {
            return state.copy();
        } finally {
            lock.readLock().unlock();
        }
    }

    void update(CustomerState next) {
        lock.writeLock().lock();
        try {
            state = next;
        } finally {
            lock.writeLock().unlock();
        }
    }
}
```

Nhiều reader có thể chạy đồng thời khi không có writer giữ write lock. Writer phải chờ reader hiện tại nhả read lock và ngăn reader mới đi vào trong thời gian giữ write lock.

Ví dụ trả về `state.copy()` để caller không giữ một tham chiếu mutable rồi thay đổi trạng thái sau khi read lock đã được nhả. Nếu `CustomerState` là immutable, có thể trả trực tiếp instance bất biến.

### Quy tắc nâng cấp khóa

Không giữ read lock rồi cố lấy write lock trên cùng `ReentrantReadWriteLock` để nâng cấp. Một thread có thể tiếp tục giữ read lock trong khi chờ write lock, nhưng write lock phải chờ mọi read lock được nhả; kết quả có thể deadlock.

Nếu cần cập nhật sau khi đọc:

1. Lấy read lock và đọc dữ liệu cần thiết.
2. Nhả read lock.
3. Lấy write lock.
4. Đọc lại hoặc xác minh version hiện hành.
5. Cập nhật và nhả write lock.

Việc xác minh lại rất quan trọng vì trạng thái có thể đã thay đổi giữa lúc nhả read lock và lúc lấy write lock.

### Khi nào read-write lock không có lợi?

Nếu thời gian đọc ngắn, contention thấp hoặc ghi diễn ra thường xuyên, chi phí quản lý read/write lock có thể lớn hơn lợi ích. Nếu thao tác đọc cần mở/parse tệp lâu, nhiều reader đồng thời có thể vẫn bị giới hạn bởi filesystem và thiết bị. Đo trước khi thay `ReentrantLock` bằng read-write lock.

## 6. Registry khóa theo đường dẫn

Một service có thể được gọi từ nhiều object instance. Khi đó, trường `private final Lock lock` trong từng service instance không bảo vệ được cùng một tệp nếu mỗi service có lock riêng. Có thể dùng registry trung tâm ánh xạ một khóa đường dẫn sang một lock.

```java
import java.nio.file.Path;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class PathLockRegistry {
    private final ConcurrentMap<Path, ReentrantReadWriteLock> locks =
            new ConcurrentHashMap<>();

    Lock readLock(Path path) {
        return lockFor(path).readLock();
    }

    Lock writeLock(Path path) {
        return lockFor(path).writeLock();
    }

    private ReentrantReadWriteLock lockFor(Path path) {
        Path key = path.toAbsolutePath().normalize();
        return locks.computeIfAbsent(key,
                ignored -> new ReentrantReadWriteLock());
    }
}
```

`ConcurrentHashMap.computeIfAbsent` bảo đảm việc tạo mapping cho cùng một key được phối hợp an toàn. Mọi caller dùng cùng registry và cùng key sẽ nhận về cùng một `ReentrantReadWriteLock`.

Ví dụ sử dụng khóa khi thay thế tệp:

```java
void replace(Path target, byte[] content) throws IOException {
    Lock lock = pathLocks.writeLock(target);
    lock.lock();
    try {
        // Toàn bộ read-modify-write và publication nằm trong critical section.
        byte[] current = readCurrentIfPresent(target);
        byte[] next = applyBusinessUpdate(current, content);
        writeTempAndPublish(target, next);
    } finally {
        lock.unlock();
    }
}
```

Các hàm `readCurrentIfPresent`, `applyBusinessUpdate` và `writeTempAndPublish` đại diện cho logic ứng dụng. Ví dụ cho thấy khóa bao trùm cả đọc trạng thái cũ, tính trạng thái mới và công bố. Nếu chỉ khóa quanh `Files.move`, hai writer vẫn có thể cùng đọc một phiên bản cũ, tính hai kết quả rồi lần lượt ghi đè nhau.

### Giới hạn của registry không thu hồi khóa

Ví dụ registry ở trên giữ một lock cho mỗi path từng được truy cập. Nếu số path là hữu hạn và bị giới hạn, cách này đơn giản. Nếu ứng dụng xử lý hàng triệu ID/path mới liên tục, map có thể tăng không giới hạn và giữ lock không còn dùng.

Không giải quyết bằng cách gọi `locks.remove(key)` ngay sau `unlock()`. Có thể có thread khác đã lấy tham chiếu đến lock cũ và đang chờ; sau khi entry bị xóa, thread mới tạo lock khác cho cùng key. Khi đó hai thread có thể cùng đi vào critical section dưới hai lock khác nhau.

Các lựa chọn an toàn hơn:

- Giữ registry sống lâu nếu tập key có giới hạn và kích thước đã được dự toán.
- Dùng striped locks với số lượng cố định để giới hạn bộ nhớ.
- Dùng registry có reference counting được đồng bộ đúng, chỉ thu hồi khi không có holder và waiter; cách này phức tạp hơn và cần kiểm thử kỹ.
- Dùng object/aggregate được quản lý trong cache có lifecycle rõ, miễn là không tạo hai lock độc lập cho cùng logical key.

## 7. Striped locks để giới hạn bộ nhớ

Striped locks tạo trước một số lượng khóa cố định. Mỗi key được ánh xạ vào một stripe dựa trên hash. Hai key khác nhau có thể rơi vào cùng stripe và phải chờ nhau, nhưng cùng một key luôn ánh xạ đến cùng stripe trong cùng registry.

```java
import java.nio.file.Path;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class StripedPathLocks {
    private final ReentrantReadWriteLock[] stripes;

    StripedPathLocks(int stripeCount) {
        if (stripeCount <= 0) {
            throw new IllegalArgumentException("stripeCount must be positive");
        }
        stripes = new ReentrantReadWriteLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            stripes[i] = new ReentrantReadWriteLock();
        }
    }

    Lock readLock(Path path) {
        return stripeFor(path).readLock();
    }

    Lock writeLock(Path path) {
        return stripeFor(path).writeLock();
    }

    private ReentrantReadWriteLock stripeFor(Path path) {
        Path key = path.toAbsolutePath().normalize();
        int index = Math.floorMod(key.hashCode(), stripes.length);
        return stripes[index];
    }
}
```

Với số stripe càng lớn, xác suất hai path độc lập dùng chung khóa càng thấp, nhưng vẫn có thể xảy ra collision. Collision chỉ làm giảm concurrency; nó không làm sai dữ liệu nếu mọi caller tính key nhất quán.

Chọn số stripe dựa trên số thread đồng thời và phân bố key. Quá ít stripe làm nhiều thao tác không liên quan phải chờ nhau; quá nhiều stripe tăng bộ nhớ nhưng vẫn là lượng cố định. Hãy benchmark trên workload thực tế.

## 8. Chuẩn hóa đường dẫn trước khi khóa

Một registry chỉ hoạt động nếu cùng một tài nguyên luôn tạo ra cùng một key. Những chuỗi sau có thể biểu diễn cùng vị trí theo cú pháp:

```text
data/records/A-1.dat
./data/records/A-1.dat
/app/data/records/A-1.dat
```

Nếu working directory là `/app`, `toAbsolutePath().normalize()` có thể đưa các dạng tương đối về cùng một dạng tuyệt đối. Nhưng chuẩn hóa từ vựng không xử lý mọi alias vật lý.

### `normalize()` không giải quyết symbolic link

Hai đường dẫn có thể khác nhau nhưng đi qua symbolic link đến cùng một tệp:

```text
/app/data/records/A-1.dat
/app/data-alias/records/A-1.dat  -> symlink đến /app/data
```

`normalize()` không phân giải symbolic link, vì vậy hai key có thể khác nhau. Nếu ứng dụng cho phép alias, hai thread có thể khóa hai key khác nhau trong khi cùng sửa một đối tượng.

### `toRealPath()` có điều kiện

Với tệp đã tồn tại, `toRealPath()` có thể phân giải đường dẫn thực tế và symbolic link theo mặc định. Nhưng nó yêu cầu đường dẫn có thể được phân giải tại thời điểm gọi, có thể thất bại với tệp chưa tồn tại, và không loại bỏ race condition nếu cây thư mục thay đổi sau đó.

Với tệp mới, một chiến lược có thể là lấy `toRealPath()` của thư mục cha đã tồn tại rồi ghép tên file đã được xác thực. Tuy nhiên, vẫn cần bảo vệ thư mục cha khỏi việc thay đổi symbolic link và bảo đảm mọi caller tuân theo cùng quy ước.

### Ưu tiên logical key khi có thể

Nếu ứng dụng biết record ID ổn định, khóa theo ID thường đáng tin cậy hơn việc suy ra danh tính từ đường dẫn vật lý:

```text
customer-id = 6f... -> lock key "customer:6f..."
```

Đường dẫn có thể thay đổi khi di chuyển thư mục, đổi partition hoặc thay storage root; logical ID vẫn giữ nguyên. Một lớp layout duy nhất chịu trách nhiệm ánh xạ ID sang path giúp tránh nhiều cách biểu diễn cùng dữ liệu.

### Khác biệt filesystem

`Path.equals()` và `hashCode()` tuân theo provider. Một số filesystem không phân biệt hoa thường, một số phân biệt; quy tắc Unicode và dấu phân cách cũng có thể khác. Không tự lowercase mọi đường dẫn vì điều đó có thể làm thay đổi ý nghĩa trên filesystem phân biệt hoa thường. Hãy dùng một root, một provider và một quy ước tên nhất quán cho toàn bộ registry.

Ngoài symbolic link, hard link cũng có thể khiến hai tên khác nhau tham chiếu cùng dữ liệu tệp. `toRealPath()` xử lý symbolic link nhưng không nhất thiết hợp nhất các tên hard link thành một key. Nếu ứng dụng cho phép hard link hoặc nhiều alias vật lý, khóa theo logical record ID thường dễ kiểm soát hơn khóa theo path.

## 9. Khóa theo ID hoặc object nghiệp vụ

Nếu một logical object có nhiều tệp hoặc nhiều thao tác cần nhất quán, registry có thể dùng ID thay cho `Path`:

```java
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

final class CustomerLockRegistry {
    private final ConcurrentMap<UUID, ReentrantLock> locks =
            new ConcurrentHashMap<>();

    ReentrantLock lockFor(UUID customerId) {
        return locks.computeIfAbsent(customerId,
                ignored -> new ReentrantLock());
    }
}
```

Caller lấy khóa theo customer ID rồi có thể cập nhật record, index và metadata liên quan trong cùng critical section:

```java
void updateCustomer(UUID customerId, CustomerChange change)
        throws IOException {
    ReentrantLock lock = customerLocks.lockFor(customerId);
    lock.lock();
    try {
        Customer current = loadCustomer(customerId);
        Customer updated = apply(current, change);
        persistCustomer(updated);
        updateCustomerIndex(updated);
    } finally {
        lock.unlock();
    }
}
```

Ví dụ giữ một khóa logic cho cả payload và index. Tuy nhiên, nếu hai thao tác cập nhật hai customer cùng thay đổi một index toàn cục, khóa theo customer ID riêng lẻ chưa bảo vệ được index đó. Cần thêm khóa cho index, khóa cấp dataset hoặc thiết kế index có cơ chế cập nhật riêng.

### Khóa trên chính object instance

Nếu ứng dụng đảm bảo chỉ có một aggregate instance cho mỗi record trong một cache trung tâm, có thể giữ lock ngay trong object:

```java
final class CustomerAggregate {
    private final UUID id;
    private final ReentrantLock lock = new ReentrantLock();
    private CustomerState state;

    CustomerAggregate(UUID id, CustomerState initial) {
        this.id = id;
        this.state = initial;
    }

    CustomerState snapshot() {
        lock.lock();
        try {
            return state.copy();
        } finally {
            lock.unlock();
        }
    }

    void change(CustomerChange change) {
        lock.lock();
        try {
            state = state.apply(change);
        } finally {
            lock.unlock();
        }
    }
}
```

`CustomerState.copy()` và `apply()` đại diện cho logic bất biến của ứng dụng. Cách này đơn giản khi tất cả caller chia sẻ đúng cùng instance. Nếu hai repository load hai `CustomerAggregate` riêng cho cùng UUID, mỗi object có lock riêng và chúng không phối hợp. Trong trường hợp đó, dùng registry theo ID hoặc đảm bảo identity map chỉ có một instance.

## 10. Khóa theo path và khóa theo object có thể cần phối hợp

Hai lớp khóa có thể bảo vệ hai phạm vi khác nhau:

- Object lock bảo vệ một thao tác nghiệp vụ trên customer/order.
- Path lock bảo vệ một tệp vật lý được nhiều service dùng chung.

Ví dụ, hai thao tác khác nhau cùng cập nhật `global-index.dat`, dù mỗi thao tác đang khóa một customer ID khác nhau. Path lock cho index có thể ngăn hai lần ghi xung đột. Ngược lại, chỉ khóa index không bảo vệ tính nhất quán giữa index và payload của từng customer.

Nếu một thao tác cần nhiều khóa, phải định nghĩa thứ tự lấy khóa nhất quán. Ví dụ:

1. Lấy khóa object theo ID.
2. Lấy khóa index theo tên cố định.
3. Thực hiện đọc-sửa-ghi và publication.
4. Nhả khóa theo thứ tự ngược.

Mọi code path phải dùng cùng thứ tự. Nếu thread A lấy khóa object rồi chờ khóa index, trong khi thread B lấy khóa index rồi chờ khóa object, cả hai có thể deadlock.

Với nhiều object ID, hãy sắp xếp ID theo một thứ tự ổn định trước khi lấy khóa. Với nhiều path, chuẩn hóa key rồi sắp xếp theo cùng comparator. Không dựa vào thứ tự của `HashMap` hoặc thứ tự request đầu vào.

## 11. Giữ critical section đủ rộng nhưng không quá rộng

Khóa phải bao trùm toàn bộ chuỗi thao tác mà tính đúng đắn phụ thuộc vào nhau. Với read-modify-write, phạm vi thường gồm:

1. Đọc phiên bản hiện hành.
2. Kiểm tra version hoặc điều kiện nghiệp vụ.
3. Tính nội dung mới.
4. Ghi tệp tạm và xác minh.
5. Công bố phiên bản mới.

Nếu chỉ khóa bước cuối, hai writer có thể cùng tính trên một snapshot cũ và ghi đè lẫn nhau. Tuy nhiên, giữ khóa trong thời gian parse payload rất lớn hoặc chờ I/O lâu có thể làm tăng contention. Có thể tối ưu bằng optimistic concurrency:

- Đọc dữ liệu và version mà không giữ khóa lâu.
- Tính kết quả mới ngoài critical section.
- Lấy write lock.
- Đọc lại version hiện hành.
- Nếu version đã đổi, bỏ kết quả và tính lại; nếu chưa đổi, commit.

Optimistic concurrency giảm thời gian giữ khóa nhưng phức tạp hơn và cần version/compare-and-set logic. Không dùng nó nếu thao tác có side effect không thể lặp an toàn.

## 12. Không nhầm khóa JVM với FileLock

`synchronized`, `ReentrantLock`, `ReadWriteLock` và registry khóa chỉ phối hợp thread trong cùng tiến trình khi các thread dùng chung cùng đối tượng khóa. Một tiến trình Java khác có registry riêng và không biết khóa của JVM hiện tại.

`FileLock` của `FileChannel` là cơ chế khóa trên tệp để phối hợp giữa các tiến trình theo khả năng của provider và hệ điều hành. Nó có quy tắc và giới hạn riêng:

- Khóa có thể là advisory; mọi tiến trình phải tuân thủ giao thức.
- Hành vi trên filesystem mạng phụ thuộc provider và server.
- Các vùng khóa chồng lấn trong cùng JVM có thể gây `OverlappingFileLockException` thay vì chờ như một `ReentrantLock`.
- Khóa file không tự bảo vệ trạng thái object trong heap.
- Khóa file không thay thế checksum, commit marker hoặc recovery.

Nếu ứng dụng có nhiều thread trong một JVM và nhiều JVM cùng mở kho dữ liệu, thường cần cả hai lớp: khóa trong JVM để điều phối thread, và `FileLock` hoặc một cơ chế phối hợp liên tiến trình để bảo vệ kho dùng chung. Phải thiết kế thứ tự lấy hai loại khóa nhất quán để tránh deadlock.

## 13. Các lỗi thiết kế thường gặp

### Dùng một lock mới cho mỗi lần gọi

Mỗi thread tạo `new ReentrantLock()` riêng sẽ không phối hợp với thread khác. Khóa phải được chia sẻ qua object, registry hoặc stripe.

### Khóa trên Path object thay vì key tương đương

Monitor của `synchronized` dựa trên object identity. Với `ReentrantLock`, cần registry dùng key có `equals/hashCode` nhất quán và chuẩn hóa path.

### Chỉ khóa quanh lệnh move

Hai writer vẫn có thể đọc cùng trạng thái cũ và tạo hai kết quả; move tuần tự chỉ quyết định ai ghi cuối. Khóa cần bao trùm read-modify-write hoặc dùng version check.

### Thu hồi lock map không an toàn

Xóa entry ngay sau unlock có thể tạo hai lock cho cùng key khi thread khác đang chờ lock cũ. Dùng stripes hoặc cơ chế reference counting được thiết kế đúng.

### Khóa object instance trong khi có nhiều instance cùng ID

Hai object đại diện cùng record có monitor riêng. Dùng identity map hoặc registry theo logical ID.

### Giữ khóa quá lâu

Network call, user callback hoặc thao tác I/O không giới hạn có thể giữ khóa và làm tắc các thread khác. Giữ khóa cho đúng invariant, đặt timeout/backpressure và tách công việc ngoài critical section khi có thể.

### Lấy nhiều khóa không theo thứ tự

Hai thread có thể lấy khóa theo thứ tự ngược và deadlock. Quy định thứ tự toàn cục và áp dụng ở mọi code path.

### Cho rằng khóa trong JVM bảo vệ nhiều tiến trình

Mỗi JVM có bộ nhớ và registry riêng. Cần FileLock hoặc cơ chế phân tán/liên tiến trình phù hợp nếu nhiều tiến trình truy cập cùng kho.

## 14. Kiểm thử khóa và tính đúng đắn

Kiểm thử concurrency nên dùng `CountDownLatch`, `CyclicBarrier` hoặc `ExecutorService` để tạo sự cạnh tranh có kiểm soát. Không dựa vào `Thread.sleep()` để hy vọng hai thread chạy xen kẽ đúng thời điểm.

Các tình huống nên kiểm thử:

1. Nhiều thread tăng cùng một counter hoặc cập nhật cùng một record; kết quả cuối phải đúng số lần cập nhật.
2. Hai thread khóa cùng path nhưng tạo `Path` bằng hai cách biểu diễn tương đương; xác minh chúng dùng cùng key theo quy ước của ứng dụng.
3. Hai path khác nhau được cập nhật đồng thời; xác minh chúng không bị tuần tự hóa ngoài ý muốn nếu dùng map theo path.
4. Hai object instance cùng logical ID; xác minh registry theo ID phối hợp chúng.
5. Một thread ném exception trong critical section; xác minh lock vẫn được nhả.
6. Thread bị interrupt khi chờ `lockInterruptibly`; xác minh nó không gọi `unlock()` khi chưa sở hữu khóa.
7. `tryLock` timeout; xác minh thao tác không chạy ngoài khóa.
8. Hai thread lấy nhiều khóa; xác minh thứ tự thống nhất tránh deadlock.
9. Nhiều key khác nhau cùng rơi vào một stripe; xác minh dữ liệu đúng dù contention tăng.
10. Kiểm thử lock registry tăng trưởng theo số path và xác minh chính sách giới hạn bộ nhớ.

Ví dụ khung test dùng latch:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

void verifyConcurrentUpdates() throws InterruptedException {
    int workers = 8;
    int updatesPerWorker = 10_000;
    AtomicInteger value = new AtomicInteger();
    CountDownLatch ready = new CountDownLatch(workers);
    CountDownLatch start = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(workers);

    for (int i = 0; i < workers; i++) {
        pool.submit(() -> {
            ready.countDown();
            try {
                start.await();
                for (int n = 0; n < updatesPerWorker; n++) {
                    value.incrementAndGet();
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        });
    }

    ready.await();
    start.countDown();
    pool.shutdown();
    if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
        pool.shutdownNow();
        throw new IllegalStateException("Workers did not finish");
    }

    int expected = workers * updatesPerWorker;
    if (value.get() != expected) {
        throw new AssertionError("Expected " + expected + " but got " + value.get());
    }
}
```

Ví dụ dùng `AtomicInteger` để minh họa test điều phối thread; nó không kiểm thử trực tiếp `PathLockRegistry`. Khi kiểm thử registry, thay counter bằng một thao tác read-modify-write trên tệp tạm và xác minh record/version/checksum cuối cùng. Với test thực tế, nên thu thập exception từ `Future` thay vì bỏ qua lỗi trong task.

## 15. Quy trình chọn và triển khai khóa

1. Xác định invariant cần bảo vệ: một tệp, một object, nhiều tệp liên quan hay index dùng chung.
2. Chọn key ổn định: canonical path, UUID/record ID hoặc object instance duy nhất.
3. Chọn primitive: `synchronized` cho monitor đơn giản; `ReentrantLock` cho timeout/interrupt; `ReadWriteLock` khi read concurrency có lợi.
4. Tạo một nguồn khóa dùng chung: field trong aggregate, registry trung tâm hoặc striped locks.
5. Chuẩn hóa key và quy định cách xử lý alias, symlink, filesystem provider và case sensitivity.
6. Bao trùm toàn bộ read-modify-write hoặc dùng optimistic version check.
7. Quy định thứ tự lấy nhiều khóa và timeout/backpressure.
8. Xác định vòng đời lock registry và tránh thu hồi entry khi còn waiter.
9. Bổ sung `FileLock`/cơ chế liên tiến trình nếu có nhiều JVM hoặc process.
10. Kiểm thử cạnh tranh, exception, interruption, deadlock và dung lượng registry.

## Bài tập thực hành

Xây dựng `PathLockRegistry` cho kho customer, dùng `ConcurrentHashMap<Path, ReentrantReadWriteLock>`. Chuẩn hóa mọi key bằng root tuyệt đối đã cấu hình và `normalize()`. Viết service cập nhật customer với write lock bao trùm đọc, sửa, ghi tệp tạm và atomic move. Tạo nhiều thread cập nhật cùng một customer và xác minh không mất cập nhật.

Tiếp theo, tạo phiên bản `StripedPathLocks` với số stripe cố định. Chạy cùng workload, so sánh throughput, latency và số lần hai path độc lập bị tuần tự hóa do collision. Ghi nhận cách chọn số stripe.

Cuối cùng, thay khóa path bằng khóa theo customer UUID để cập nhật record cùng index. Tạo hai object instance cùng UUID và xác minh registry theo ID vẫn phối hợp. Thêm một bài test hai khóa lấy ngược thứ tự để tái hiện deadlock, rồi sửa bằng thứ tự khóa toàn cục. Kết thúc bằng giải thích rõ giới hạn của các khóa JVM khi một tiến trình Java thứ hai truy cập cùng thư mục dữ liệu.
