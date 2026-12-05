# Tính tái nhập của khóa đọc và khóa ghi

## 1. Tái nhập (reentrancy) là gì?

Một lock có tính **tái nhập** khi thread đang sở hữu lock có thể lấy lại chính lock đó nhiều lần mà không tự chặn chính mình. Mỗi lần lấy thành công làm tăng số lần giữ lock (hold count); mỗi lần unlock giảm số đếm. Lock chỉ thực sự được giải phóng khi số lần giữ trở về 0.

`ReentrantReadWriteLock` cung cấp hai lock có vai trò khác nhau:

- **Read lock:** nhiều thread có thể cùng giữ để đọc; không thread nào được lấy write lock trong lúc còn reader khác.
- **Write lock:** chỉ một thread được giữ; khi write lock được giữ, thread khác không thể lấy read lock hoặc write lock.
- **Reentrancy:** cùng một thread có thể lấy lại read lock mà nó đang giữ, hoặc lấy lại write lock mà nó đang giữ.

Tính tái nhập hữu ích khi một phương thức đang giữ lock gọi tiếp phương thức khác cũng dùng cùng lock. Nếu lock không tái nhập, lời gọi lồng nhau có thể khiến thread tự chờ chính nó.

`ReentrantReadWriteLock` và framework `java.util.concurrent.locks` được đưa vào từ Java 5 và vẫn áp dụng trong Java hiện đại. Bài này tập trung vào số lần giữ lock, tái nhập giữa các phương thức, quan hệ giữa read/write lock, downgrade và giới hạn nâng cấp từ read sang write.

## 2. Khởi tạo ReentrantReadWriteLock

Một `ReentrantReadWriteLock` cung cấp hai đối tượng Lock:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final ReentrantReadWriteLock rw =
        new ReentrantReadWriteLock();

final Lock readLock = rw.readLock();
final Lock writeLock = rw.writeLock();
```

Có thể tạo lock với chính sách fairness:

```java
ReentrantReadWriteLock fairLock =
        new ReentrantReadWriteLock(true);

ReentrantReadWriteLock nonFairLock =
        new ReentrantReadWriteLock(false);
```

Mặc định là non-fair. Fairness ảnh hưởng thứ tự các thread cạnh tranh lấy lock và có thể ảnh hưởng throughput/độ trễ. Nó không thay đổi quy tắc tái nhập và không làm cho read-to-write upgrade trở nên hợp lệ.

Luôn dùng `try/finally` để bảo đảm unlock đúng số lần:

```java
readLock.lock();
try {
    readData();
} finally {
    readLock.unlock();
}
```

Read lock và write lock có hold count riêng. Một lần lấy lock phải được cân bằng bằng đúng một lần unlock trên cùng thread.

## 3. Read lock tái nhập: cùng thread có thể lấy nhiều lần

Nếu một thread đang giữ read lock, nó có thể lấy lại read lock. Số lần giữ read lock của thread tăng lên theo từng lần gọi `lock()`.

```java
readLock.lock();       // Hold count: 1
try {
    readLock.lock();   // Cùng thread lấy lại: hold count 2
    try {
        readData();
    } finally {
        readLock.unlock(); // Hold count: 1
    }
} finally {
    readLock.unlock();     // Hold count: 0, nhả read lock
}
```

Việc lấy lại read lock không làm thread tự chặn. Tuy nhiên, thread phải unlock đủ số lần. Nếu quên một lần unlock, read lock vẫn còn được giữ và writer có thể phải chờ vô thời hạn.

Các read lock vẫn là shared: nhiều thread khác nhau cũng có thể giữ read lock cùng lúc khi không có writer đang sở hữu write lock.

## 4. Read lock tái nhập trong lời gọi phương thức lồng nhau

Tái nhập giúp các phương thức có thể tự bảo vệ khi được gọi độc lập, đồng thời vẫn hoạt động khi một phương thức gọi phương thức khác đã lấy cùng lock.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class Catalog {
    private final ReentrantReadWriteLock rw =
            new ReentrantReadWriteLock();

    private final Map<String, String> values =
            new HashMap<String, String>();

    public String get(String key) {
        rw.readLock().lock();
        try {
            return values.get(key);
        } finally {
            rw.readLock().unlock();
        }
    }

    public boolean containsValueFor(String key) {
        rw.readLock().lock();
        try {
            // get() lấy lại read lock trên cùng thread.
            return get(key) != null;
        } finally {
            rw.readLock().unlock();
        }
    }
}
```

Khi gọi `containsValueFor`:

1. Phương thức lấy read lock lần thứ nhất.
2. Nó gọi `get`, và `get` lấy lại cùng read lock.
3. `get` trả về rồi unlock một lần; hold count giảm nhưng lock vẫn được giữ.
4. `containsValueFor` hoàn tất và unlock lần cuối.

Nếu read lock không tái nhập, lời gọi `get()` có thể chờ lock mà chính thread đang giữ. Tái nhập loại bỏ kiểu tự deadlock này.

## 5. Write lock tái nhập: cùng thread có thể lấy lại write lock

Write lock cũng tái nhập. Thread đang sở hữu write lock có thể lấy lại write lock nhiều lần; mỗi lần lấy tăng write hold count.

```java
writeLock.lock();       // Write hold count: 1
try {
    writeLock.lock();   // Write hold count: 2
    try {
        updateData();
    } finally {
        writeLock.unlock(); // Write hold count: 1
    }
} finally {
    writeLock.unlock();     // Write hold count: 0
}
```

Trong suốt thời gian write hold count lớn hơn 0, thread vẫn là writer sở hữu lock. Các thread khác không thể lấy read lock hoặc write lock.

Tái nhập đặc biệt hữu ích khi một phương thức cập nhật gọi helper cũng cần bảo vệ dữ liệu bằng cùng write lock:

```java
public void reload() {
    writeLock.lock();
    try {
        validateAndReplace();
    } finally {
        writeLock.unlock();
    }
}

private void validateAndReplace() {
    writeLock.lock(); // Reentrant: không tự deadlock.
    try {
        validate();
        replaceState();
    } finally {
        writeLock.unlock();
    }
}
```

Một helper có thể an toàn khi được gọi độc lập hoặc từ vùng write lock đã được giữ. Dù vậy, cần cân nhắc cấu trúc để không tạo các tầng lock lồng nhau khó theo dõi.

## 6. Hold count: mỗi lần lock cần một lần unlock

Tái nhập không có nghĩa một lần unlock sẽ giải phóng toàn bộ lock. Hold count hoạt động như bộ đếm:

| Thao tác trên cùng thread | Write/read hold count |
|---|---:|
| Lấy lock lần đầu | 1 |
| Lấy lại lock | 2 |
| Lấy lại thêm lần nữa | 3 |
| Unlock một lần | 2 |
| Unlock lần nữa | 1 |
| Unlock lần cuối | 0, lock mới được giải phóng |

Ví dụ lỗi:

```java
writeLock.lock();
writeLock.lock();

try {
    updateData();
} finally {
    writeLock.unlock(); // Chỉ giảm từ 2 xuống 1.
}

// Thread vẫn giữ write lock; writer khác chưa thể vào.
```

Đoạn trên thiếu một lần unlock. Cách an toàn là lồng `try/finally` tương ứng từng lần lấy, hoặc thiết kế một phương thức duy nhất sở hữu toàn bộ vòng đời lock.

Không gọi unlock nhiều hơn số lần đã lock; nếu thread không sở hữu lock hoặc hold count đã bằng 0, implementation ném `IllegalMonitorStateException`.

## 7. Read lock và write lock là hai chế độ khác nhau

Read lock cho phép nhiều reader cùng truy cập, còn write lock yêu cầu độc quyền:

| Trạng thái hiện tại | Thread khác lấy read lock | Thread khác lấy write lock |
|---|---|---|
| Không có lock | Có thể | Có thể |
| Có reader | Có thể | Phải chờ |
| Có writer | Phải chờ | Phải chờ |
| Cùng thread đang giữ write lock | Writer đó có thể lấy read lock | Writer đó có thể lấy lại write lock |
| Cùng thread chỉ đang giữ read lock | Có thể lấy lại read lock | Không thể nâng cấp trực tiếp |

Tái nhập không xóa quy tắc tương thích giữa read và write. Một thread đang giữ read lock chỉ có thể tái nhập read lock; nó không thể chuyển thẳng sang write lock bằng cách gọi `writeLock.lock()`.

## 8. Writer có thể lấy read lock: lock downgrading

Một đặc điểm quan trọng của `ReentrantReadWriteLock` là thread đang giữ write lock có thể lấy read lock. Điều này cho phép **downgrade** từ write sang read:

1. Lấy write lock.
2. Cập nhật dữ liệu.
3. Lấy read lock trong khi vẫn đang giữ write lock.
4. Nhả write lock.
5. Tiếp tục đọc dưới read lock.
6. Nhả read lock khi đọc xong.

```java
writeLock.lock();
try {
    updateState();

    // Writer được phép lấy read lock trước khi nhả write lock.
    readLock.lock();
} finally {
    writeLock.unlock();
}

try {
    inspectUpdatedState();
} finally {
    readLock.unlock();
}
```

Sau khi write lock được nhả, read lock vẫn còn được thread giữ. Reader khác có thể lấy read lock; writer khác vẫn phải chờ cho đến khi read lock cuối cùng được nhả.

Nếu nhả write lock trước rồi mới lấy read lock, một writer khác có thể chen vào và thay đổi state giữa hai thao tác. Lấy read lock trước khi nhả write lock tránh khoảng trống đó.

## 9. Ví dụ downgrade trong cache

Một cache có thể cập nhật dữ liệu rồi tiếp tục đọc phiên bản vừa cập nhật. Downgrade cho phép bảo đảm không có writer khác thay đổi dữ liệu giữa giai đoạn cập nhật và giai đoạn đọc tiếp theo.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class VersionedCache {
    private final ReentrantReadWriteLock rw =
            new ReentrantReadWriteLock();

    private Map<String, String> data =
            new HashMap<String, String>();

    public String refreshAndRead(String key) {
        rw.writeLock().lock();
        try {
            Map<String, String> replacement =
                    loadReplacement();
            data = replacement;

            // Chuyển sang giữ read lock trước khi nhả write lock.
            rw.readLock().lock();
        } finally {
            rw.writeLock().unlock();
        }

        try {
            return data.get(key);
        } finally {
            rw.readLock().unlock();
        }
    }

    private Map<String, String> loadReplacement() {
        Map<String, String> replacement =
                new HashMap<String, String>();
        replacement.put("status", "ready");
        return replacement;
    }
}
```

Ví dụ này minh họa downgrade. Trong ứng dụng thật, cần xem xét thời gian gọi `loadReplacement()`: nếu tải dữ liệu chậm từ mạng hoặc database, giữ write lock trong suốt I/O có thể chặn mọi reader và writer. Có thể tải dữ liệu bên ngoài lock rồi lấy write lock để kiểm tra phiên bản và công bố state mới.

## 10. Không thể nâng cấp trực tiếp từ read lock lên write lock

`ReentrantReadWriteLock` hỗ trợ downgrade (write → read), nhưng **không hỗ trợ upgrade trực tiếp** (read → write).

Ví dụ có thể deadlock:

```java
readLock.lock();
try {
    if (needsUpdate()) {
        // Không làm như vậy: thread vẫn giữ read lock
        // trong khi chờ write lock.
        writeLock.lock();
        try {
            updateData();
        } finally {
            writeLock.unlock();
        }
    }
} finally {
    readLock.unlock();
}
```

Lý do:

- Thread A giữ read lock.
- A yêu cầu write lock, nhưng write lock chỉ cấp khi không còn reader.
- A không thể nhả read lock vì đang bị chặn bên trong `writeLock.lock()`.
- Vì vậy A tự ngăn điều kiện để chính nó lấy được write lock.

Nếu có hai reader cùng thử nâng cấp, mỗi reader cũng giữ read lock và chờ writer; không thread nào có thể tiến triển.

Không có fairness policy nào biến thao tác upgrade này thành hợp lệ. Dùng `tryLock()` cho write lock trong khi vẫn giữ read lock cũng không giải quyết việc chuyển chế độ; nó sẽ không lấy được write lock khi read hold còn tồn tại.

## 11. Cách thay thế: nhả read, lấy write, kiểm tra lại predicate

Nếu ban đầu chỉ cần đọc để quyết định có cập nhật hay không, hãy:

1. Lấy read lock và kiểm tra điều kiện.
2. Nhả read lock.
3. Nếu cần cập nhật, lấy write lock.
4. **Kiểm tra lại điều kiện dưới write lock** vì thread khác có thể đã cập nhật trong khoảng giữa.
5. Chỉ cập nhật nếu predicate vẫn đúng.

```java
public void refreshIfNeeded() {
    boolean shouldRefresh;

    rw.readLock().lock();
    try {
        shouldRefresh = isExpired();
    } finally {
        rw.readLock().unlock();
    }

    if (!shouldRefresh) {
        return;
    }

    rw.writeLock().lock();
    try {
        // Bắt buộc kiểm tra lại sau khi lấy write lock.
        if (isExpired()) {
            refreshData();
        }
    } finally {
        rw.writeLock().unlock();
    }
}
```

Khoảng giữa unlock read và lock write cho phép thread khác thay đổi state. Kiểm tra lại dưới write lock tránh ghi đè hoặc thực hiện công việc không còn cần thiết.

Nếu nghiệp vụ đòi hỏi quyết định và cập nhật phải là một thao tác không có khoảng hở, hãy lấy write lock ngay từ đầu. Đừng giữ read lock rồi chờ write lock.

## 12. Khi nào nên lấy write lock ngay từ đầu?

Nếu một thao tác có thể thay đổi state và việc đọc ban đầu quyết định cách cập nhật, đôi khi đơn giản nhất là lấy write lock cho toàn bộ thao tác:

```java
public void createIfAbsent(String key, String value) {
    rw.writeLock().lock();
    try {
        if (!data.containsKey(key)) {
            data.put(key, value);
        }
    } finally {
        rw.writeLock().unlock();
    }
}
```

Cách này giảm concurrency vì ngay cả giai đoạn kiểm tra cũng độc quyền, nhưng logic dễ chứng minh đúng và không có upgrade deadlock.

Có thể chọn read-then-write với kiểm tra lại nếu phần lớn trường hợp chỉ đọc và không cần cập nhật. Quyết định phụ thuộc tỷ lệ đọc/ghi, chi phí lock và yêu cầu consistency.

## 13. Tái nhập read khi thread đang giữ write lock

Một writer có thể lấy read lock trước khi nhả write lock. Khi đó cùng thread giữ cả hai loại lock:

```java
writeLock.lock();
try {
    updateData();
    readLock.lock();
    try {
        // Vẫn đang giữ write và read lock.
        verifyUpdatedData();
    } finally {
        readLock.unlock();
    }
} finally {
    writeLock.unlock();
}
```

Trong ví dụ này, read lock được lấy bởi thread đã sở hữu write lock. Nó không làm mất tính độc quyền của write lock; thread khác vẫn không thể vào read hoặc write cho tới khi writer nhả write lock.

Nếu read lock được giữ sau khi write lock nhả, đó là downgrade. Nếu read lock chỉ cần trong vùng write lock, có thể unlock read trước khi unlock write như ví dụ trên.

## 14. Có thể lấy write lock khi đang giữ write lock và read lock không?

Nếu thread đã sở hữu write lock, nó có thể tái nhập write lock ngay cả khi cũng đang giữ read lock do downgrade. Write lock vẫn thuộc cùng thread.

```java
writeLock.lock();
try {
    readLock.lock();
    try {
        writeLock.lock(); // Tái nhập write lock của cùng thread.
        try {
            updateAgain();
        } finally {
            writeLock.unlock();
        }
    } finally {
        readLock.unlock();
    }
} finally {
    writeLock.unlock();
}
```

Điều này khác hoàn toàn với trường hợp thread chỉ giữ read lock rồi cố lấy write lock. Quyền sở hữu write lock hiện có là yếu tố quyết định.

Dù hợp lệ, việc trộn nhiều tầng read/write hold count làm code khó kiểm tra. Chỉ dùng khi có lý do rõ ràng và luôn cân bằng từng lần lock/unlock.

## 15. Quan sát hold count để gỡ lỗi

`ReentrantReadWriteLock` cung cấp các phương thức quan sát:

```java
int currentThreadReadHolds = rw.getReadHoldCount();
int currentThreadWriteHolds = rw.getWriteHoldCount();

int totalReadHolds = rw.getReadLockCount();
boolean writeLocked = rw.isWriteLocked();
boolean currentThreadIsWriter =
        rw.isWriteLockedByCurrentThread();
```

Ý nghĩa:

| Phương thức | Thông tin |
|---|---|
| `getReadHoldCount()` | Số lần thread hiện tại giữ read lock |
| `getWriteHoldCount()` | Số lần thread hiện tại giữ write lock |
| `getReadLockCount()` | Tổng số read holds hiện tại trong lock |
| `isWriteLocked()` | Có thread đang sở hữu write lock hay không |
| `isWriteLockedByCurrentThread()` | Thread hiện tại có sở hữu write lock hay không |

Các phương thức này hữu ích cho logging, chẩn đoán và assertion trong phát triển. Không dùng chúng như phép kiểm tra rồi mới lock; trạng thái có thể thay đổi ngay sau khi đọc và các getter không thay thế thao tác đồng bộ.

## 16. Condition chỉ được hỗ trợ trên write lock

`ReentrantReadWriteLock.WriteLock` hỗ trợ tạo `Condition` bằng `newCondition()`. Read lock không hỗ trợ Condition:

```java
Condition changed = rw.writeLock().newCondition();

// Không hỗ trợ:
// rw.readLock().newCondition();
```

Gọi `newCondition()` trên read lock ném `UnsupportedOperationException`. Một Condition cần cơ chế nhả và reacquire lock phù hợp; read lock có semantics shared nên không cung cấp giao thức condition wait như write lock.

Nếu cần chờ trạng thái thay đổi, thường dùng write lock và Condition, hoặc một cơ chế phối hợp khác như `CountDownLatch`, `Semaphore` hay `BlockingQueue`, tùy bài toán.

## 17. Fairness và tái nhập

Có thể chọn fair hoặc non-fair mode khi tạo `ReentrantReadWriteLock`. Fair mode cố gắng ưu tiên thread chờ lâu hơn theo thứ tự gần FIFO; non-fair mode thường cho throughput cao hơn nhưng có thể khiến một nhóm thread bị trì hoãn lâu.

```java
ReentrantReadWriteLock fair =
        new ReentrantReadWriteLock(true);

ReentrantReadWriteLock nonFair =
        new ReentrantReadWriteLock(false);
```

Fairness không thay đổi những quy tắc sau:

- Read lock vẫn tái nhập đối với thread đang giữ read lock.
- Write lock vẫn tái nhập đối với writer hiện tại.
- Writer vẫn có thể lấy read lock để downgrade.
- Reader vẫn không thể nâng cấp trực tiếp lên write lock.

Không chọn fairness chỉ để “sửa” upgrade deadlock; phải sửa giao thức lock. Chỉ bật fair mode khi đặc tính độ trễ/công bằng quan trọng hơn chi phí throughput, và nên benchmark với workload thật.

## 18. Visibility và happens-before

Read/write lock không chỉ điều phối quyền truy cập mà còn tạo bảo đảm visibility. Một lần unlock lock và lần lock thành công tiếp theo trên cùng lock tạo quan hệ happens-before theo hợp đồng của framework locks.

Ví dụ writer cập nhật dữ liệu dưới write lock:

```java
rw.writeLock().lock();
try {
    state = newState;
} finally {
    rw.writeLock().unlock();
}
```

Reader lấy read lock trước khi đọc:

```java
rw.readLock().lock();
try {
    State observed = state;
    use(observed);
} finally {
    rw.readLock().unlock();
}
```

Khi reader lấy được read lock sau khi writer đã unlock, reader có thể nhìn thấy cập nhật được công bố qua giao thức lock. Không cần đánh dấu `state` là volatile chỉ để thay thế visibility đã được lock cung cấp, miễn mọi truy cập liên quan tuân thủ đúng lock.

Nếu có thread đọc/ghi `state` ngoài lock, bảo đảm này không bao phủ các truy cập ngoài giao thức.

## 19. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Nghĩ một lần unlock giải phóng mọi hold | Reentrant lock dùng hold count | Cân bằng từng lần lock/unlock |
| Quên unlock ở helper lồng nhau | Writer/reader khác có thể chờ mãi | Dùng try/finally ở từng tầng sở hữu lock |
| Reader gọi writeLock.lock khi còn giữ read | Read-to-write upgrade không được hỗ trợ | Nhả read, lấy write, kiểm tra lại |
| Dùng tryLock để upgrade khi còn read | Read hold vẫn ngăn lấy write lock | Thiết kế lại giao thức |
| Nhả write rồi mới lấy read khi downgrade | Writer khác có thể chen vào khoảng trống | Lấy read trước khi nhả write |
| Nhầm writer lấy read là upgrade | Đây là downgrade hợp lệ vì thread đã có write ownership | Giữ đúng thứ tự write → read → unlock write |
| Giả định fair mode ngăn mọi starvation | Fairness là chính sách xấp xỉ và có chi phí | Đo workload và thiết kế timeout/throughput |
| Dùng getter hold count để quyết định quyền truy cập | Giá trị có thể thay đổi sau khi đọc | Dùng lock thực sự để bảo vệ state |
| Dùng read lock cho thao tác sửa dữ liệu | Nhiều reader có thể cùng giữ lock | Dùng write lock cho mutation |
| Nghĩ read lock bảo vệ mutable object bên trong tự động | Lock chỉ bảo vệ truy cập tuân thủ giao thức | Giữ lock khi truy cập state hoặc dùng immutable object |

## 20. Quy trình chọn và sử dụng read/write lock

Khi thiết kế một thành phần dùng `ReentrantReadWriteLock`, có thể kiểm tra theo trình tự:

1. Xác định state nào được bảo vệ bởi lock.
2. Dùng read lock cho thao tác chỉ đọc và write lock cho thao tác thay đổi.
3. Xác định phương thức nào có thể gọi lồng nhau; tận dụng reentrancy nhưng giữ cấu trúc đơn giản.
4. Bảo đảm mỗi lần lock có một lần unlock trong finally.
5. Không nâng cấp read lock trực tiếp sang write lock.
6. Nếu cần chuyển từ ghi sang đọc, lấy read lock trước khi nhả write lock.
7. Nếu nhả read rồi lấy write, kiểm tra lại predicate sau khi lấy write.
8. Chọn fairness dựa trên đo đạc, không dùng nó để chữa lỗi giao thức.
9. Đo thời gian giữ lock, thời gian chờ và mức tranh chấp.
10. Xem xét `StampedLock` hoặc cấu trúc concurrent khác chỉ khi workload cần semantics khác; lưu ý `StampedLock` không tái nhập.

## 21. Bài thực hành

**Bối cảnh:** Một cache có nhiều thread đọc thường xuyên và một số thread cập nhật dữ liệu. Một thao tác refresh cần ghi state mới rồi đọc ngay phiên bản đó.

### Bài A — Tái nhập read lock

1. Tạo class có phương thức `get()` lấy read lock.
2. Tạo phương thức `contains()` cũng lấy read lock rồi gọi `get()`.
3. Gọi `contains()` và quan sát không có self-deadlock.
4. Dùng `getReadHoldCount()` trong lúc debug để quan sát số lần giữ.
5. Bảo đảm cả hai lần lấy đều được unlock.

### Bài B — Tái nhập write lock

1. Tạo `update()` lấy write lock.
2. Gọi helper `validateAndUpdate()` cũng lấy cùng write lock.
3. Quan sát hold count tăng rồi giảm.
4. Cố ý bỏ một lần unlock trong môi trường thử nghiệm và quan sát writer khác bị chặn.
5. Khôi phục code và dùng finally cho từng lần lấy.

### Bài C — Downgrade

1. Lấy write lock và cập nhật map.
2. Lấy read lock trước khi nhả write lock.
3. Nhả write lock rồi đọc map dưới read lock.
4. Chạy một writer khác và quan sát nó phải chờ đến khi read lock được nhả.
5. Chuyển read acquisition xuống sau write unlock và giải thích race có thể xuất hiện.

### Bài D — Minh họa upgrade deadlock

1. Một thread lấy read lock rồi thử lấy write lock.
2. Dùng timeout ở thread điều phối để phát hiện nó không tiến triển.
3. Thử hai reader cùng yêu cầu write lock.
4. Không để test treo vô hạn; dọn executor/thread trong finally.
5. Sửa bằng release-read/acquire-write và double-check predicate.

### Bài E — Fairness và workload

1. Tạo fair và non-fair ReentrantReadWriteLock.
2. Chạy nhiều reader và một writer.
3. Đo throughput, thời gian chờ p95/p99 và thời gian writer phải đợi.
4. So sánh kết quả dưới tải đọc cao.
5. Giải thích fairness không thay đổi reentrancy hay quy tắc upgrade.

**Tiêu chí hoàn thành:** giải thích đúng hold count, tái nhập read/write, downgrade hợp lệ, upgrade không được hỗ trợ, double-check sau khi chuyển lock và bảo đảm visibility.

## 22. Ghi nhớ trọng tâm

- Reentrant nghĩa là thread đang giữ lock có thể lấy lại cùng lock; mỗi lần lấy tăng hold count và cần một lần unlock tương ứng.
- Read lock tái nhập: một thread có thể lấy read lock nhiều lần; nhiều thread khác nhau cũng có thể cùng giữ read lock.
- Write lock tái nhập: writer hiện tại có thể gọi lồng nhau và lấy lại write lock; writer khác vẫn bị chặn.
- Writer có thể lấy read lock trước khi nhả write lock, tạo lock downgrading.
- Reader không thể nâng cấp trực tiếp từ read lock sang write lock; giữ read rồi chờ write có thể tự deadlock.
- Khi cần chuyển read sang write, nhả read trước, lấy write rồi kiểm tra lại predicate.
- Khi downgrade, lấy read trước khi nhả write để tránh khoảng trống cho writer khác.
- Fairness ảnh hưởng thứ tự cạnh tranh, không thay đổi quy tắc reentrancy hoặc upgrade.
- Dùng hold-count getters để chẩn đoán, không dùng chúng thay thao tác lock.
- Mọi lần lock/unlock cần cân bằng bằng try/finally; không giữ lock lâu trong I/O hoặc công việc không cần bảo vệ.
- Lock cung cấp visibility khi mọi thread truy cập state tuân thủ cùng giao thức.
- `StampedLock` có optimistic read/convert nhưng không tái nhập; không thay thế trực tiếp ReentrantReadWriteLock.

### Tài liệu tham khảo chuẩn

- [Java SE API — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html)
- [Java SE API — ReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html)
- [Java SE API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html)
- [Java SE API — StampedLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/StampedLock.html)
- [Java Language Specification — mục 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
