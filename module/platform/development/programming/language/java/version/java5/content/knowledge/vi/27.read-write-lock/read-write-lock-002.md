# ReentrantReadWriteLock và khả năng đọc đồng thời

`ReentrantReadWriteLock` là một triển khai `ReadWriteLock` cho phép nhiều thread cùng giữ read lock, trong khi write lock luôn độc quyền. Cơ chế này hữu ích với trạng thái được đọc thường xuyên và cập nhật ít hơn: nhiều reader có thể truy cập đồng thời, còn writer phải chờ cho đến khi không còn reader hoặc writer khác giữ lock.

Khả năng đọc đồng thời không có nghĩa mọi workload đều chạy nhanh hơn. Read lock vẫn có chi phí điều phối; writer có thể phải chờ các reader đang hoạt động; và nếu ứng dụng giữ read lock quá lâu, cập nhật có thể bị trì hoãn. Cần chọn read-write lock khi thời gian đọc đủ đáng kể, số lần đọc cao và các vùng đọc/ghi có thể được phân chia rõ ràng.

Một điểm quan trọng của `ReentrantReadWriteLock` là **downgrade được nhưng không upgrade trực tiếp an toàn**: writer có thể lấy thêm read lock rồi nhả write lock để chuyển sang trạng thái chỉ đọc; reader không thể giữ read lock rồi chờ lấy write lock vì chính read lock của nó ngăn writer được cấp quyền.

## 1. ReadWriteLock giải quyết vấn đề gì?

Với một lock độc quyền như `synchronized` hoặc `ReentrantLock`, mỗi lần chỉ một thread vào vùng được bảo vệ, kể cả khi các thread chỉ đọc dữ liệu. Với dữ liệu đọc nhiều, việc tuần tự hóa mọi reader có thể giới hạn khả năng xử lý đồng thời.

`ReadWriteLock` cung cấp hai lock:

- **Read lock:** nhiều thread có thể giữ cùng lúc, miễn là không có writer giữ write lock.
- **Write lock:** chỉ một thread được giữ; khi write lock được giữ, không thread nào khác có thể lấy read lock hoặc write lock.

`ReentrantReadWriteLock` triển khai hợp đồng đó:

```text
                 ReentrantReadWriteLock
                    /           \
                   /             \
             ReadLock           WriteLock
                 |                  |
       Nhiều reader cùng giữ   Một writer độc quyền
                 |                  |
       Không có writer đang giữ write lock

Read lock đang được giữ:
  - Reader khác có thể vào.
  - Writer phải chờ.

Write lock đang được giữ:
  - Reader mới phải chờ.
  - Writer khác phải chờ.
```

Ví dụ, một cache cấu hình được nhiều request đọc và thỉnh thoảng được làm mới. Các request có thể đọc cache cùng lúc; thao tác thay đổi cache cần write lock để không bị reader quan sát trạng thái đang cập nhật.

## 2. Tạo ReentrantReadWriteLock và lấy hai loại lock

`ReentrantReadWriteLock` cung cấp hai đối tượng lock thông qua `readLock()` và `writeLock()`:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public class SettingsStore {
    private final ReentrantReadWriteLock rwLock =
            new ReentrantReadWriteLock();
    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

    private String endpoint;

    public String getEndpoint() {
        readLock.lock();
        try {
            return endpoint;
        } finally {
            readLock.unlock();
        }
    }

    public void setEndpoint(String value) {
        writeLock.lock();
        try {
            endpoint = value;
        } finally {
            writeLock.unlock();
        }
    }
}
```

`getEndpoint()` dùng read lock vì chỉ đọc trạng thái. `setEndpoint()` dùng write lock vì thay đổi trạng thái. Nếu mọi đường truy cập `endpoint` đều tuân thủ cùng giao thức, nhiều reader có thể đọc đồng thời nhưng không thể đọc trong lúc writer đang thay đổi giá trị.

Luôn nhả lock trong `finally`. Cả read lock và write lock đều là lock tường minh; nếu exception thoát ra trước `unlock()`, thread khác có thể bị chặn.

## 3. Quy tắc tương thích giữa reader và writer

Các quy tắc cấp lock có thể tóm tắt như sau:

| Lock đang được giữ | Thread mới muốn read lock | Thread mới muốn write lock |
| --- | --- | --- |
| Không có lock | Được cấp | Được cấp |
| Một hoặc nhiều read lock | Được cấp thêm | Phải chờ |
| Một write lock | Phải chờ | Phải chờ |

Write lock là độc quyền. Read lock được chia sẻ nhưng chỉ trong lúc không có writer giữ write lock.

### 3.1. Reader không đọc xuyên qua lần cập nhật

Giả sử writer thay một cấu hình gồm nhiều trường:

```java
writeLock.lock();
try {
    host = newHost;
    port = newPort;
    enabled = true;
} finally {
    writeLock.unlock();
}
```

Reader lấy read lock phải chờ writer nhả write lock. Khi reader lấy được read lock, nó quan sát trạng thái sau lần cập nhật đã hoàn tất theo memory consistency contract. Reader không thể chen vào giữa ba phép gán nếu nó cũng tuân thủ read lock.

Nếu một getter bỏ qua read lock hoặc writer cập nhật không dùng write lock, giao thức bị phá vỡ. Read-write lock chỉ bảo vệ các đường truy cập cùng tuân thủ lock.

### 3.2. Không dùng read lock cho thao tác ghi

Read lock cho phép nhiều reader cùng giữ. Vì vậy không được dùng nó để bảo vệ thao tác sửa dữ liệu chung:

```java
readLock.lock();
try {
    counter++; // Sai: nhiều thread có thể cùng thực hiện.
} finally {
    readLock.unlock();
}
```

Các thread cùng giữ read lock không loại trừ lẫn nhau. Mọi mutation cần write lock hoặc một cơ chế đồng bộ riêng có hợp đồng rõ ràng.

## 4. Ví dụ cache đọc nhiều, ghi ít

Một cache đơn giản có thể dùng `HashMap` bên trong read-write lock:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class ConfigCache {
    private final Map<String, String> values =
            new HashMap<String, String>();
    private final ReentrantReadWriteLock rwLock =
            new ReentrantReadWriteLock();
    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

    public String get(String key) {
        readLock.lock();
        try {
            return values.get(key);
        } finally {
            readLock.unlock();
        }
    }

    public void put(String key, String value) {
        writeLock.lock();
        try {
            values.put(key, value);
        } finally {
            writeLock.unlock();
        }
    }

    public void remove(String key) {
        writeLock.lock();
        try {
            values.remove(key);
        } finally {
            writeLock.unlock();
        }
    }
}
```

Các lần `get()` có thể chạy đồng thời. `put()` và `remove()` phải đợi mọi reader đang hoạt động hoàn tất và ngăn reader mới vào trong thời gian cập nhật.

### 4.1. Duyệt collection cần giữ read lock trong lúc duyệt

Nếu trả iterator hoặc view của `HashMap` ra ngoài rồi nhả read lock, caller có thể duyệt trong lúc writer sửa map. Thay vào đó, tạo snapshot khi đang giữ read lock:

```java
public Map<String, String> snapshot() {
    readLock.lock();
    try {
        return new HashMap<String, String>(values);
    } finally {
        readLock.unlock();
    }
}
```

Caller nhận một bản sao độc lập về cấu trúc map. Đây là shallow copy: nếu value là object mutable, các tham chiếu value vẫn được chia sẻ. Muốn snapshot sâu, cần sao chép hoặc dùng value immutable theo thiết kế dữ liệu.

### 4.2. Không gọi code bên ngoài khi giữ read lock quá lâu

Một phương thức đọc có thể gọi serializer, network client hoặc callback. Nếu giữ read lock trong suốt lời gọi đó, writer phải chờ cho tới khi tất cả hoạt động bên ngoài kết thúc. Một request chậm có thể kéo dài thời gian cập nhật cache.

Nếu có thể, hãy lấy dữ liệu cần thiết hoặc snapshot trong vùng read lock ngắn, nhả lock rồi thực hiện công việc chậm bên ngoài. Chỉ làm vậy khi snapshot chứa đủ dữ liệu và không cần bảo vệ invariant trong suốt toàn bộ thao tác.

## 5. Tính tái nhập của ReentrantReadWriteLock

`ReentrantReadWriteLock` hỗ trợ tái nhập:

- Thread đang giữ write lock có thể lấy lại write lock.
- Thread đang giữ read lock có thể lấy lại read lock.
- Thread đang giữ write lock có thể lấy read lock.
- Thread đang giữ read lock không thể lấy write lock theo cách nâng cấp trực tiếp.

Hold count được quản lý theo thread. Mỗi lần lấy lock thành công cần một lần unlock tương ứng.

### 5.1. Writer gọi lại phương thức cần write lock

Ví dụ:

```java
final class Registry {
    private final ReentrantReadWriteLock rw =
            new ReentrantReadWriteLock();
    private final Lock write = rw.writeLock();
    private int version;

    public void update() {
        write.lock();
        try {
            version++;
            validate();
        } finally {
            write.unlock();
        }
    }

    private void validate() {
        write.lock();
        try {
            if (version < 0) {
                throw new IllegalStateException("invalid version");
            }
        } finally {
            write.unlock();
        }
    }
}
```

`update()` đang giữ write lock khi gọi `validate()`. Cùng thread lấy lại write lock thành công; khi `validate()` nhả một cấp, `update()` vẫn giữ lock cho đến `finally` bên ngoài.

### 5.2. Reader gọi lại phương thức cần read lock

Một thread có thể lấy read lock lồng nhau:

```java
readLock.lock();
try {
    readPartA();
    readPartB(); // Có thể lấy lại cùng read lock.
} finally {
    readLock.unlock();
}
```

Mỗi lần lấy read lock phải được cân bằng bằng một lần nhả. Không để một lần nhả thiếu khiến reader vẫn giữ lock và writer phải chờ ngoài ý muốn.

## 6. Downgrade: từ write lock sang read lock

Downgrade là chuyển từ quyền ghi độc quyền sang trạng thái chỉ đọc mà vẫn giữ liên tục quyền bảo vệ dữ liệu. `ReentrantReadWriteLock` hỗ trợ mẫu này vì writer được phép lấy read lock trong khi đang giữ write lock.

Trình tự đúng:

1. Lấy write lock.
2. Cập nhật trạng thái.
3. Lấy read lock trước khi nhả write lock.
4. Nhả write lock.
5. Tiếp tục đọc khi vẫn giữ read lock.
6. Cuối cùng nhả read lock.

Ví dụ:

```java
private final ReentrantReadWriteLock rw =
        new ReentrantReadWriteLock();
private final Lock read = rw.readLock();
private final Lock write = rw.writeLock();
private boolean valid;
private String cachedValue;

public String refreshAndRead() {
    write.lock();
    try {
        if (!valid) {
            cachedValue = loadValue();
            valid = true;
        }
        // Downgrade: lấy read trước khi nhả write.
        read.lock();
    } finally {
        write.unlock();
    }

    try {
        return cachedValue;
    } finally {
        read.unlock();
    }
}
```

Sau khi lấy read lock, thread nhả write lock. Các writer khác vẫn phải chờ vì read lock đang được giữ; reader khác có thể vào. Thread hiện tại đọc dữ liệu đã làm mới mà không tạo khoảng trống giữa cập nhật và chuyển sang chế độ đọc.

Nếu nhả write lock trước rồi mới lấy read lock, một writer khác có thể cập nhật trạng thái ở giữa hai thao tác. Khi đó thread đầu tiên không còn giữ được snapshot mà nó vừa tạo.

## 7. Upgrade: không nâng read lock lên write lock trực tiếp

`ReentrantReadWriteLock` không hỗ trợ nâng cấp trực tiếp từ read lock sang write lock. Nếu thread giữ read lock rồi gọi `writeLock().lock()`, nó sẽ chờ writer được cấp quyền; nhưng writer phải đợi mọi read lock được nhả, trong đó có read lock của chính thread đang chờ. Thread tự chặn chính mình.

Mẫu nguy hiểm:

```java
read.lock();
try {
    if (needsUpdate()) {
        write.lock(); // Có thể deadlock: vẫn đang giữ read lock.
        try {
            update();
        } finally {
            write.unlock();
        }
    }
} finally {
    read.unlock();
}
```

Nếu cần cập nhật khi phát hiện dữ liệu cũ, dùng quy trình:

1. Lấy read lock để kiểm tra.
2. Nếu cần cập nhật, nhả read lock.
3. Lấy write lock.
4. Kiểm tra lại điều kiện vì thread khác có thể đã cập nhật trong khoảng trống.
5. Cập nhật nếu vẫn cần.
6. Nhả write lock.

Ví dụ:

```java
public String getOrRefresh() {
    read.lock();
    try {
        if (valid) {
            return cachedValue;
        }
    } finally {
        read.unlock();
    }

    write.lock();
    try {
        // Bắt buộc kiểm tra lại sau khi lấy write lock.
        if (!valid) {
            cachedValue = loadValue();
            valid = true;
        }
        return cachedValue;
    } finally {
        write.unlock();
    }
}
```

Việc kiểm tra lại là cần thiết: trong lúc thread này nhả read lock và chờ write lock, một thread khác có thể đã làm mới cache. Nếu bỏ kiểm tra thứ hai, hệ thống có thể tải lại dữ liệu không cần thiết hoặc ghi đè kết quả mới hơn.

### 7.1. Khi nào có thể dùng StampedLock?

Từ Java 8, `StampedLock` có cơ chế optimistic read và một số khả năng chuyển đổi stamp giữa read/write. Đây là API khác với `ReentrantReadWriteLock`: nó không tái nhập và cách quản lý stamp khác hẳn. Chỉ cân nhắc khi đã đo được read-write lock là điểm nghẽn và workload phù hợp; không thay thế máy móc hai loại lock.

Với code cần tái nhập, condition hoặc quy tắc ownership quen thuộc của `Lock`, `ReentrantReadWriteLock` vẫn là lựa chọn rõ ràng. Phần này chỉ nhắc đến `StampedLock` như một lựa chọn hiện đại riêng biệt, không dùng nó trong các ví dụ chính.

## 8. Fairness và nguy cơ writer starvation

`ReentrantReadWriteLock` hỗ trợ chế độ non-fair mặc định và chế độ fair:

```java
ReentrantReadWriteLock nonFair =
        new ReentrantReadWriteLock();

ReentrantReadWriteLock fair =
        new ReentrantReadWriteLock(true);
```

- **Non-fair:** throughput thường cao hơn vì không phải luôn ưu tiên thread chờ lâu nhất. Reader mới có thể vượt qua writer đang chờ trong một số tình huống, làm writer bị trì hoãn lâu nếu reader đến liên tục.
- **Fair:** các thread chờ được phục vụ theo chính sách gần với thứ tự đến. Khi writer đã chờ, reader mới thường không được vượt qua writer đó. Cách này giảm nguy cơ writer starvation nhưng có thể giảm throughput.

Fairness là chính sách điều phối lock, không phải cam kết thời gian thực. Thread được cấp quyền vẫn phụ thuộc scheduler của hệ điều hành và tải JVM.

### 8.1. tryLock không tham số có thể bỏ qua fairness

Các overload `readLock().tryLock()` và `writeLock().tryLock()` không tham số có thể lấy lock ngay nếu trạng thái cho phép, kể cả khi có thread khác đang chờ. Hành vi này không tuân theo hàng đợi fairness.

Nếu cần một lần thử có xét fairness, dùng overload có timeout (có thể dùng thời gian bằng 0) và xử lý `InterruptedException`:

```java
boolean acquired = false;
try {
    acquired = write.tryLock(0, TimeUnit.SECONDS);
    if (!acquired) {
        return;
    }
    update();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
} finally {
    if (acquired) {
        write.unlock();
    }
}
```

Đừng chọn fair lock chỉ dựa vào giả định “công bằng luôn tốt hơn”. Hãy đo throughput, thời gian chờ của writer và reader trong tải đại diện.

## 9. Condition chỉ được hỗ trợ trên write lock

`ReadWriteLock` không khai báo `newCondition()`. Với `ReentrantReadWriteLock`, write lock hỗ trợ condition:

```java
Condition changed = rw.writeLock().newCondition();
```

Read lock không hỗ trợ condition; gọi `newCondition()` trên read lock sẽ ném `UnsupportedOperationException`.

Lý do về mặt mô hình: `Condition.await()` phải nhả lock độc quyền để thread khác thay đổi predicate rồi signal. Read lock có thể được nhiều thread giữ cùng lúc nên không có một thao tác nhả/khôi phục quyền đọc tương ứng để bảo đảm predicate theo giao thức condition.

Nếu cần chờ trạng thái thay đổi, thiết kế condition quanh write lock và bảo vệ predicate bằng write lock:

```java
private final ReentrantReadWriteLock rw =
        new ReentrantReadWriteLock();
private final Lock write = rw.writeLock();
private final Condition dataAvailable = write.newCondition();
private boolean available;

public void awaitData() throws InterruptedException {
    write.lock();
    try {
        while (!available) {
            dataAvailable.await();
        }
    } finally {
        write.unlock();
    }
}

public void publishData() {
    write.lock();
    try {
        available = true;
        dataAvailable.signalAll();
    } finally {
        write.unlock();
    }
}
```

Luôn kiểm tra predicate trong `while`, vì có thể thức dậy giả hoặc trạng thái thay đổi trước khi thread được đánh thức lấy lại lock. Sau khi `await()` trả về, thread đã lấy lại write lock.

## 10. Memory consistency và visibility

Read-write lock thiết lập quan hệ đồng bộ bộ nhớ. Một lần nhả write lock công bố các cập nhật trước đó cho thread lấy read lock hoặc write lock thành công sau đó trên cùng lock. Vì vậy reader có thể quan sát trạng thái đã được writer cập nhật khi reader tuân thủ giao thức lock.

```text
Writer thread                         Reader thread
-------------                         -------------
write.lock()
update shared fields
write.unlock()
       |
       | happens-before
       v
                                      read.lock()
                                      read shared fields
                                      read.unlock()
```

Ví dụ:

```java
final class VersionedConfig {
    private final ReentrantReadWriteLock rw =
            new ReentrantReadWriteLock();
    private final Lock read = rw.readLock();
    private final Lock write = rw.writeLock();

    private int version;
    private String endpoint;

    public void replace(int newVersion, String newEndpoint) {
        write.lock();
        try {
            version = newVersion;
            endpoint = newEndpoint;
        } finally {
            write.unlock();
        }
    }

    public String describe() {
        read.lock();
        try {
            return version + ":" + endpoint;
        } finally {
            read.unlock();
        }
    }
}
```

Reader không thấy trạng thái cập nhật một nửa nếu writer và reader đều tuân thủ cùng lock. Không cần khai báo từng trường là `volatile` chỉ để công bố các cập nhật được bảo vệ bởi write lock cho reader lấy read lock sau đó.

Nếu một đường code đọc hoặc ghi trường mà không lấy lock, nó nằm ngoài giao thức visibility này. Không trộn truy cập có khóa và không khóa trừ khi có một cơ chế đồng bộ khác được thiết kế rõ ràng.

## 11. ReadWriteLock có luôn nhanh hơn ReentrantLock không?

Không. Read-write lock phù hợp nhất khi:

- Số lần đọc lớn hơn nhiều so với số lần ghi.
- Vùng đọc đủ dài để chi phí lock được chia sẻ giữa nhiều reader có ý nghĩa.
- Reader thực sự có thể chạy độc lập.
- Writer không cần cập nhật quá thường xuyên hoặc giữ lock quá lâu.

`ReentrantLock` hoặc `synchronized` thường phù hợp hơn khi:

- Critical section rất ngắn.
- Tần suất đọc và ghi gần nhau.
- Có nhiều writer cạnh tranh.
- Chi phí quản lý read/write state lớn hơn lợi ích đọc song song.
- Logic thường xuyên cần phối hợp nhiều trạng thái và lock.

| Tiêu chí | `ReentrantLock` | `ReentrantReadWriteLock` |
| --- | --- | --- |
| Reader đồng thời | Không; lock độc quyền | Có nhiều reader khi không có writer |
| Writer | Độc quyền | Độc quyền và chặn reader |
| Phù hợp | Critical section ngắn, đọc/ghi hỗn hợp | Workload đọc nhiều, vùng đọc đủ dài |
| Độ phức tạp | Một lock và một quy tắc ownership | Phải phân loại đúng read/write và quản lý hai lock |
| Nguy cơ cần chú ý | Contention giữa mọi thread | Writer chờ reader lâu; upgrade trực tiếp không hỗ trợ |

Read-write lock là lựa chọn tối ưu theo workload, không phải phiên bản thay thế mặc định cho lock độc quyền.

Read lock không loại bỏ contention hoàn toàn. Các reader vẫn cập nhật metadata đồng bộ của lock; trên workload ngắn hoặc số core ít, overhead có thể lớn hơn lợi ích.

### 11.1. Writer phải đợi reader

Một writer chỉ được cấp write lock khi không còn reader hoặc writer khác giữ lock. Một reader gọi I/O chậm hoặc xử lý lâu trong vùng read lock có thể kéo dài thời gian writer phải chờ.

Giữ read lock ngắn, chỉ quanh thao tác truy cập dữ liệu cần bảo vệ. Nếu cần xử lý lâu, tạo snapshot phù hợp rồi nhả lock trước khi thực hiện phần việc nặng.

### 11.2. Đừng giữ read lock khi chờ một tác vụ khác cần write lock

Nếu reader giữ read lock rồi chờ `Future.get()` của một task cần write lock trên cùng cấu trúc, có thể tạo chu trình chờ: reader không nhả read lock cho đến khi task xong; task không lấy được write lock cho đến khi reader nhả. Tránh chờ I/O, Future hoặc callback có thể cần cùng lock trong critical section.

## 12. Phương thức quan sát và giới hạn

`ReentrantReadWriteLock` cung cấp các phương thức phục vụ giám sát/chẩn đoán:

- `getReadLockCount()`: số lượng read lock đang được giữ trên toàn lock tại thời điểm quan sát.
- `getReadHoldCount()`: số lần thread hiện tại giữ read lock.
- `isWriteLocked()`: có thread đang giữ write lock hay không.
- `isWriteLockedByCurrentThread()`: thread hiện tại có đang giữ write lock hay không.
- `getWriteHoldCount()`: số lần thread hiện tại giữ write lock.
- `isFair()`: lock có được cấu hình fair hay không.
- `getQueueLength()`: ước lượng số thread đang chờ lấy lock.

Các giá trị này chỉ là snapshot quan sát; trạng thái có thể thay đổi ngay sau khi đọc. Không dùng `getReadLockCount()` để quyết định có thể ghi, cũng không dùng `getQueueLength()` để điều phối tính đúng. Hãy gọi `writeLock().lock()` hoặc `tryLock()` để thực hiện thao tác đồng bộ thực sự.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng read lock để cập nhật dữ liệu | Nhiều reader có thể ghi cùng lúc | Dùng write lock |
| Cho rằng write lock chỉ chặn writer khác | Reader cũng phải chờ write lock | Tách rõ vùng đọc và vùng ghi |
| Giữ read lock rồi lấy write lock | Thread có thể tự chờ chính read lock của mình | Nhả read, lấy write, kiểm tra lại predicate |
| Nhả write rồi mới lấy read khi downgrade | Writer khác có thể chen vào khoảng trống | Lấy read trước khi nhả write |
| Quên unlock trong finally | Reader/writer khác có thể chờ mãi | Cân bằng lock/unlock trên mọi đường thoát |
| Trả iterator/view nội bộ sau khi nhả read lock | Caller có thể duyệt đồng thời với writer | Tạo snapshot trong read lock hoặc cung cấp API truy cập có khóa |
| Cho rằng read-write lock luôn nhanh hơn | Overhead và contention có thể lớn hơn lợi ích | Đo workload đọc/ghi thực tế |
| Bỏ qua fairness và writer starvation | Writer có thể bị trì hoãn lâu trong workload reader liên tục | Cân nhắc fair mode và đo latency |
| Nghĩ tryLock không tham số tuân theo fairness | Nó có thể vượt thread đang chờ | Dùng timed tryLock nếu cần xét fairness |
| Gọi newCondition trên read lock | Ném UnsupportedOperationException | Tạo Condition từ write lock |
| Dùng size/count chẩn đoán như điều kiện đồng bộ | Snapshot có thể cũ ngay sau khi đọc | Dùng thao tác lock thực tế |
| Chờ Future hoặc I/O trong lúc giữ lock | Có thể chặn writer hoặc tạo deadlock liên tầng | Thu snapshot rồi nhả lock trước khi chờ |

## 14. Bài tập thực hành

### Bài 1 — Reader có thể chạy đồng thời không?

Hai thread cùng gọi getter dùng `readLock().lock()` trên một `ReentrantReadWriteLock`, không có writer đang giữ lock. Chúng có thể cùng ở trong vùng đọc không?

**Đáp án:** có. Read lock được chia sẻ giữa nhiều reader khi không có writer giữ write lock.

### Bài 2 — Writer có thể vào khi còn reader không?

Một thread đang giữ read lock. Thread khác gọi `writeLock().lock()`. Writer được cấp ngay không?

**Đáp án:** không. Writer phải chờ tất cả read lock được nhả và không có writer khác giữ lock.

### Bài 3 — Vì sao upgrade trực tiếp bị deadlock?

Một thread giữ read lock rồi gọi `writeLock().lock()`. Vì sao nó có thể chờ mãi?

**Đáp án:** write lock cần độc quyền và phải đợi read lock hiện tại được nhả. Thread đang chờ write vẫn giữ read lock của chính nó, nên không thể thỏa điều kiện cấp write. Nhả read trước, lấy write rồi kiểm tra lại điều kiện.

### Bài 4 — Trình tự downgrade đúng

Sau khi cập nhật dữ liệu dưới write lock, cần tiếp tục đọc snapshot mà không cho writer khác chen vào. Phải lấy lock theo thứ tự nào?

**Đáp án:** lấy read lock trong lúc vẫn giữ write lock, sau đó nhả write lock và tiếp tục đọc dưới read lock. Cuối cùng nhả read lock.

### Bài 5 — Fair lock và tryLock

Một lock được tạo với `new ReentrantReadWriteLock(true)`. Thread mới gọi `readLock().tryLock()` không tham số trong lúc writer đang chờ. Có chắc thread mới phải xếp sau writer không?

**Đáp án:** không. `tryLock()` không tham số có thể bỏ qua fairness nếu read lock hiện có thể lấy. Dùng overload timed `tryLock(0, unit)` nếu cần tôn trọng chính sách fairness và xử lý interrupt.

### Bài 6 — Condition được tạo từ lock nào?

Một ứng dụng gọi `rw.readLock().newCondition()`. Hành vi thế nào?

**Đáp án:** read lock của `ReentrantReadWriteLock` không hỗ trợ Condition; lời gọi ném `UnsupportedOperationException`. Tạo Condition từ `rw.writeLock().newCondition()` và bảo vệ predicate bằng write lock.

### Bài 7 — Có nên dùng read-write lock cho mọi cache?

Một cache có getter chỉ đọc một trường rất ngắn và cập nhật gần như thường xuyên. Có chắc `ReentrantReadWriteLock` nhanh hơn `ReentrantLock` không?

**Đáp án:** không. Chi phí quản lý read/write lock có thể lớn hơn lợi ích của reader song song, nhất là vùng đọc rất ngắn và writer cạnh tranh nhiều. Đo workload đại diện trước khi chọn.

## Ghi nhớ

- `ReentrantReadWriteLock` cho phép nhiều reader cùng giữ read lock; write lock luôn độc quyền và chặn cả reader lẫn writer khác.
- Dùng read lock cho thao tác chỉ đọc, write lock cho mọi mutation; mọi đường truy cập cần tuân thủ cùng giao thức.
- Lock có tính tái nhập; mỗi lần lấy thành công phải được cân bằng bằng một lần unlock trong `finally`.
- Downgrade được: lấy read lock trước khi nhả write lock để giữ liên tục quyền bảo vệ dữ liệu.
- Không upgrade trực tiếp từ read lock sang write lock; nhả read, lấy write và kiểm tra lại điều kiện.
- Fair mode có thể giảm nguy cơ writer bị reader mới vượt qua nhưng thường có chi phí throughput; untimed `tryLock()` có thể bỏ qua fairness.
- `Condition` chỉ được tạo từ write lock; luôn chờ predicate trong `while`.
- Read-write lock không luôn nhanh hơn lock độc quyền. Đo tỷ lệ đọc/ghi, thời gian critical section và thời gian chờ writer.
- Tạo snapshot khi đang giữ read lock nếu cần đưa dữ liệu ra ngoài; tránh trả iterator/view mutable rồi nhả lock.
