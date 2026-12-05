# Giới hạn nâng cấp từ khóa đọc sang khóa ghi

`ReadWriteLock` cho phép nhiều thread cùng đọc trạng thái nhưng chỉ một thread được ghi tại một thời điểm. Cách tổ chức này hữu ích khi dữ liệu được đọc thường xuyên và cập nhật ít. Tuy nhiên, một điểm rất dễ gây deadlock là **cố lấy write lock trong khi thread vẫn đang giữ read lock**.

Với `ReentrantReadWriteLock`, một thread có thể hạ cấp từ write lock xuống read lock, nhưng không thể nâng cấp trực tiếp từ read lock lên write lock. Mẫu an toàn là nhả toàn bộ read hold, lấy write lock rồi kiểm tra lại điều kiện trước khi cập nhật. Khoảng thời gian giữa hai lần giữ lock cho phép thread khác thay đổi dữ liệu, nên bước kiểm tra lại là bắt buộc.

Bài thuộc chương **ReadWriteLock** của module `JAVA_VERSION_JAVA5`. Nội dung chỉ tập trung vào API đồng bộ còn áp dụng trong Java hiện đại: `ReentrantReadWriteLock`, `Lock`, `Condition` ở mức liên quan và `StampedLock` như một lựa chọn có cơ chế chuyển đổi stamp khác.

## 1. Vì sao cần phân biệt nâng cấp và hạ cấp lock?

Một `ReadWriteLock` cung cấp hai lock:

- **Read lock:** nhiều thread có thể cùng giữ nếu không có writer đang giữ lock.
- **Write lock:** chỉ một thread được giữ; khi writer sở hữu lock, reader và writer khác phải chờ.

Hai chuyển đổi có ý nghĩa khác nhau:

| Chuyển đổi | Ý nghĩa |
| --- | --- |
| Read → Write (upgrade) | Thread đang đọc muốn trở thành writer mà không nhả quyền đọc |
| Write → Read (downgrade) | Writer lấy thêm read lock rồi nhả write lock, tiếp tục đọc dưới read lock |

Hạ cấp có thể hữu ích khi cập nhật xong nhưng cần đọc hoặc sử dụng trạng thái mới trong khi vẫn ngăn writer khác thay đổi nó. Nâng cấp trực tiếp lại tạo ra vấn đề vòng chờ: writer cần tất cả read hold được giải phóng, trong đó có read hold do chính thread đang chờ write lock giữ.

## 2. `ReentrantReadWriteLock` không hỗ trợ nâng cấp read → write

Giả sử thread A và B cùng giữ read lock. Cả hai cùng phát hiện cần cập nhật và thử lấy write lock:

```text
Thread A                         Thread B
   |                                |
   | giữ read lock                  | giữ read lock
   | yêu cầu write lock             | yêu cầu write lock
   | chờ mọi read lock được nhả     | chờ mọi read lock được nhả
   |                                |
   +--------- cùng giữ read --------+

Không thread nào nhả read lock vì đang chờ write lock.
=> Deadlock.
```

Write lock chỉ có thể được cấp khi không còn reader. Một thread giữ read lock không thể đợi write lock rồi hy vọng chính nó sẽ nhả read lock sau khi lấy được write lock; hai việc đó tạo thành vòng chờ không thể tự phá vỡ.

Ngay cả khi chỉ có một thread giữ read lock, thread đó vẫn không thể lấy write lock theo cách này. Việc reentrant của `ReentrantReadWriteLock` không có nghĩa read hold tự chuyển thành write hold.

## 3. Vì sao `writeLock().lock()` có thể treo vô hạn?

Ví dụ sau có lỗi thiết kế:

```java
ReentrantReadWriteLock rw = new ReentrantReadWriteLock();

rw.readLock().lock();
try {
    if (needsUpdate()) {
        rw.writeLock().lock(); // Có thể chờ mãi vì vẫn giữ read lock.
        try {
            update();
        } finally {
            rw.writeLock().unlock();
        }
    }
} finally {
    rw.readLock().unlock();
}
```

Thread đang giữ read lock đi vào `writeLock().lock()`. Write lock chờ tất cả reader rời khỏi lock, nhưng read hold của chính thread chỉ được nhả trong `finally` bên ngoài, sau khi `lock()` trả về. `lock()` không thể trả về vì read hold vẫn còn.

Đây là deadlock do thứ tự lấy lock. Nó không được giải quyết bằng cách tăng số thread, tăng timeout ở nơi gọi hoặc đổi fair policy.

## 4. `tryLock()` không biến nâng cấp thành an toàn

Có thể thử:

```java
rw.readLock().lock();
try {
    if (rw.writeLock().tryLock()) {
        try {
            update();
        } finally {
            rw.writeLock().unlock();
        }
    }
} finally {
    rw.readLock().unlock();
}
```

Khi thread vẫn giữ read lock, write lock không thể được cấp vì read hold đó vẫn tồn tại. `tryLock()` thường trả `false` ngay thay vì chờ; nó tránh treo ở chính lời gọi đó nhưng không thực hiện chuyển đổi read → write.

Overload `tryLock(timeout, unit)` cũng không giải quyết vòng chờ nếu thread vẫn giữ read lock trong suốt thời gian chờ. Nó chỉ giới hạn thời gian chờ rồi trả `false` hoặc ném `InterruptedException`.

Không dùng các biến thể `lock()`, `lockInterruptibly()` hoặc timed `tryLock()` như một cơ chế nâng cấp khi vẫn giữ read lock.

## 5. Mẫu an toàn: nhả read, lấy write, kiểm tra lại

Mẫu thông dụng với `ReentrantReadWriteLock` là:

1. Lấy read lock để kiểm tra nhanh trạng thái.
2. Nếu không cần cập nhật, trả kết quả trong khi vẫn bảo vệ lần đọc.
3. Nếu cần cập nhật, nhả read lock.
4. Lấy write lock.
5. Kiểm tra lại điều kiện dưới write lock.
6. Chỉ cập nhật nếu điều kiện vẫn còn đúng.

Ví dụ:

```java
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class Cache {
    private final ReentrantReadWriteLock lock =
        new ReentrantReadWriteLock();

    private boolean stale = true;
    private Data value;

    private static final class Data {
        // Dữ liệu cache minh họa.
    }

    public Data get() {
        lock.readLock().lock();
        try {
            if (!stale) {
                return value;
            }
        } finally {
            lock.readLock().unlock();
        }

        lock.writeLock().lock();
        try {
            // Bắt buộc kiểm tra lại vì thread khác có thể đã refresh.
            if (stale) {
                value = rebuildFromLocalState();
                stale = false;
            }
            return value;
        } finally {
            lock.writeLock().unlock();
        }
    }

    private Data rebuildFromLocalState() {
        // Tính toán từ trạng thái được bảo vệ bởi lock.
        return new Data();
    }
}
```

Sau khi nhả read lock, thread khác có thể lấy write lock và cập nhật `value`, `stale`. Khi thread hiện tại lấy được write lock, điều kiện `stale` có thể đã thành `false`; kiểm tra lại giúp tránh làm cùng một công việc hai lần hoặc ghi đè kết quả mới hơn.

Trong ví dụ, `rebuildFromLocalState()` chỉ đại diện cho phép tính cục bộ ngắn. Tránh gọi I/O mạng, truy vấn chậm hoặc callback không kiểm soát khi đang giữ write lock. Nếu cần tính toán tốn thời gian, hãy tách phần đọc/chuẩn bị dữ liệu ra ngoài vùng khóa rồi xác thực phiên bản/trạng thái trước khi publish kết quả dưới write lock.

## 6. Vì sao phải kiểm tra lại điều kiện dưới write lock?

Giữa lúc nhả read lock và lấy được write lock có một khoảng trống:

```text
Thread A                         Thread B
   |                                |
   | read: stale = true             |
   | unlock read                    |
   |                                | lấy write lock
   |                                | refresh cache
   |                                | stale = false
   |                                | unlock write
   | lấy write lock                 |
   | kiểm tra lại stale             |
   | thấy false                     |
   | bỏ qua refresh                  |
```

Nếu thread A dùng kết quả kiểm tra cũ mà không kiểm tra lại, nó có thể refresh dư thừa hoặc ghi đè trạng thái thread B vừa tạo. Kiểm tra lại dưới write lock là phần cốt lõi của mẫu này, không phải tối ưu tùy chọn.

Nếu dữ liệu có version hoặc generation, có thể so sánh version đã đọc với version hiện tại để quyết định có publish kết quả chuẩn bị bên ngoài lock hay không.

## 7. Dùng `lockInterruptibly()` khi chờ write lock

Nếu việc chờ write lock phải có khả năng bị hủy khi thread shutdown hoặc request bị cancel, có thể dùng:

```java
rw.writeLock().lockInterruptibly();
try {
    if (needsUpdate()) {
        update();
    }
} finally {
    rw.writeLock().unlock();
}
```

Phương thức có thể ném `InterruptedException` khi thread bị interrupt trong lúc chờ. Nếu exception được truyền lên, caller quyết định xử lý. Nếu bắt tại chỗ và không truyền tiếp, khôi phục cờ interrupt khi phù hợp:

```java
try {
    rw.writeLock().lockInterruptibly();
    try {
        updateIfNeeded();
    } finally {
        rw.writeLock().unlock();
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Trong mẫu nâng cấp, read lock đã được nhả trước khi chờ write lock. Vì vậy, khi bị interrupt, thread không mắc kẹt trong tình trạng giữ read lock trong khi chờ writer.

## 8. Chờ write lock có timeout

Nếu caller chỉ có một ngân sách chờ hữu hạn, dùng:

```java
boolean acquired = rw.writeLock()
    .tryLock(200, TimeUnit.MILLISECONDS);

if (!acquired) {
    handleLockTimeout();
    return;
}

try {
    updateIfNeeded();
} finally {
    rw.writeLock().unlock();
}
```

Timeout giới hạn thời gian chờ lấy write lock sau khi read lock đã được nhả. Nó không làm thao tác cập nhật tự động có deadline và không bảo đảm thread sẽ được scheduler chạy đúng thời điểm.

Khi hết timeout, cần một chính sách rõ ràng: trả trạng thái bận, dùng dữ liệu hiện có nếu hợp lệ, thử lại sau hoặc chuyển công việc sang executor. Không giữ read lock trong lúc chờ timed write lock với mục đích nâng cấp.

## 9. Hạ cấp write → read được hỗ trợ

`ReentrantReadWriteLock` cho phép writer lấy read lock trong khi đang giữ write lock. Sau đó writer nhả write lock và tiếp tục giữ read lock:

```java
ReentrantReadWriteLock rw = new ReentrantReadWriteLock();
Lock readLock = rw.readLock();
Lock writeLock = rw.writeLock();

writeLock.lock();
try {
    updateSharedState();
    readLock.lock(); // Lấy read lock trước khi nhả write lock.
} finally {
    writeLock.unlock();
}

try {
    useUpdatedState();
} finally {
    readLock.unlock();
}
```

Thứ tự này quan trọng:

1. Giữ write lock độc quyền.
2. Cập nhật trạng thái.
3. Lấy read lock trong khi vẫn giữ write lock.
4. Nhả write lock.
5. Tiếp tục đọc dưới read lock.

Không nhả write lock trước rồi mới lấy read lock. Nếu làm vậy, writer khác có thể thay đổi dữ liệu trong khoảng trống, khiến thread ban đầu không còn bảo vệ được trạng thái mà nó định đọc.

## 10. Hạ cấp lock dùng trong trường hợp nào?

Hạ cấp hữu ích khi cần cập nhật dữ liệu rồi đọc hoặc phục vụ nhiều thao tác đọc tiếp theo mà không muốn writer khác chen vào giữa bước cập nhật và bước bắt đầu đọc.

Ví dụ:

- Nạp lại cấu hình trong write lock, sau đó đọc snapshot cấu hình dưới read lock.
- Cập nhật metadata rồi tính toán kết quả dựa trên trạng thái mới.
- Thay thế một cấu trúc dữ liệu và tiếp tục duyệt nó trong khi ngăn writer khác thay đổi.

Sau khi nhả write lock, reader khác có thể cùng lấy read lock. Writer khác vẫn phải chờ đến khi tất cả read lock được nhả.

## 11. Đừng nhầm hạ cấp với nâng cấp

| Đặc điểm | Read → Write | Write → Read |
| --- | --- | --- |
| `ReentrantReadWriteLock` hỗ trợ trực tiếp? | Không | Có |
| Cách thực hiện | Nhả read, lấy write, kiểm tra lại | Lấy read khi còn giữ write, sau đó nhả write |
| Có khoảng trống không được bảo vệ? | Có giữa hai lần lấy lock | Không nếu lấy read trước khi nhả write |
| Cần kiểm tra lại trạng thái? | Có, vì thread khác có thể cập nhật trong khoảng trống | Thường không cần kiểm tra lại chỉ vì chuyển lock; write lock đã bảo vệ quá trình chuyển |
| Rủi ro chính | Deadlock nếu giữ read trong lúc chờ write; stale check nếu không recheck | Nhả write trước khi lấy read làm mất tính liên tục bảo vệ |

## 12. `StampedLock` và chuyển đổi stamp best-effort

`StampedLock` cung cấp API khác với `ReentrantReadWriteLock`. Nó có:

- Read lock với stamp.
- Write lock với stamp.
- Optimistic read.
- Các phương thức chuyển đổi như `tryConvertToWriteLock(stamp)`.

`tryConvertToWriteLock(stamp)` thử chuyển stamp hiện tại thành write lock mà không phải luôn nhả rồi lấy lại. Đây là thao tác **best-effort**: nếu điều kiện cho phép, phương thức trả stamp write lock mới; nếu không, nó trả `0L`.

Với stamp read lock, chuyển đổi thường chỉ thành công khi không có writer và không có reader khác đang giữ lock. Nếu còn reader khác, phương thức trả `0L` thay vì chờ họ nhả lock.

Ví dụ:

```java
long stamp = stampedLock.readLock();
try {
    if (needsUpdate()) {
        long writeStamp = stampedLock.tryConvertToWriteLock(stamp);
        if (writeStamp != 0L) {
            stamp = writeStamp;
            update();
        } else {
            // Chuyển đổi thất bại; stamp read ban đầu vẫn còn hiệu lực.
            stampedLock.unlockRead(stamp);
            stamp = 0L;

            long acquiredWrite = stampedLock.writeLock();
            stamp = acquiredWrite;
            if (needsUpdate()) {
                update();
            }
        }
    }
} finally {
    if (stamp != 0L) {
        stampedLock.unlock(stamp);
    }
}
```

Nếu chuyển đổi thất bại, ví dụ trên nhả read stamp, lấy write lock rồi kiểm tra lại `needsUpdate()`. Cần kiểm tra lại vì trạng thái có thể thay đổi trong khoảng trống.

`StampedLock` không phải phiên bản thay thế drop-in cho `ReentrantReadWriteLock`: nó không reentrant, không cung cấp `Condition` và stamp phải được quản lý cẩn thận. Không gọi lồng nhau các thao tác lấy lock theo cách giả định lock có thể reenter.

## 13. Optimistic read không phải read lock

`StampedLock.tryOptimisticRead()` trả một stamp để đọc lạc quan mà không giữ read lock. Sau khi đọc các trường cần thiết, phải gọi `validate(stamp)`:

```java
long stamp = lock.tryOptimisticRead();
long currentValue = value;

if (!lock.validate(stamp)) {
    stamp = lock.readLock();
    try {
        currentValue = value;
    } finally {
        lock.unlockRead(stamp);
    }
}
```

Nếu validation thất bại, dữ liệu đọc lạc quan có thể đã bị writer thay đổi; cần lấy read lock và đọc lại. Không dùng kết quả optimistic read trước khi xác thực.

Optimistic read phù hợp với trạng thái được đọc nhiều, ghi ít và thao tác đọc có thể đọc lại khi validation thất bại. Nó không tạo ra quyền sở hữu read lock nên không thể coi stamp optimistic là một read lock đang giữ để nâng cấp.

## 14. Hạn chế và đánh đổi của `StampedLock`

`StampedLock` có thể hữu ích khi workload phù hợp với optimistic read và chuyển đổi stamp, nhưng cần cân nhắc:

- Không reentrant: thread không được lấy lại cùng lock như với `ReentrantLock`.
- Không có `Condition`; không dùng nó như một lock có condition queue.
- Stamp là token phải giữ và giải phóng đúng loại.
- Optimistic read cần validation và có thể phải đọc lại.
- Không cung cấp chính sách fairness như constructor fair của `ReentrantLock`.
- Chuyển đổi stamp có thể thất bại; caller phải có nhánh fallback.

Chọn `StampedLock` khi đã đo workload và hiểu rõ giao thức stamp. Nếu cần reentrancy, condition hoặc code đơn giản dễ kiểm tra, `ReentrantReadWriteLock` có thể phù hợp hơn.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Giữ read lock rồi gọi `writeLock().lock()` | Thread chờ chính read hold của nó được giải phóng | Nhả read lock trước khi lấy write lock |
| Dùng `writeLock().tryLock()` khi vẫn giữ read lock và cho rằng đã upgrade | Thao tác không chuyển read hold thành write hold | Dùng mẫu release-read/acquire-write/recheck |
| Nhả read rồi lấy write nhưng không kiểm tra lại | Có thể cập nhật dư hoặc ghi đè trạng thái mới | Kiểm tra predicate dưới write lock |
| Lấy write lock trước khi nhả read lock | Có thể deadlock | Không giữ read trong lúc chờ write |
| Nhả write trước khi lấy read trong lúc downgrade | Writer khác có thể chen vào thay đổi dữ liệu | Lấy read lock trước rồi mới nhả write |
| Dùng `StampedLock` như lock reentrant | Có thể tự chặn hoặc dùng stamp sai | Thiết kế luồng lấy/nhả stamp không lồng nhau |
| Bỏ qua `validate()` sau optimistic read | Dùng dữ liệu có thể đã bị writer thay đổi | Validate; nếu thất bại, đọc lại dưới read lock |
| Cho rằng timeout tạo deadline cho cập nhật | Timeout chỉ giới hạn chờ lock | Quản lý deadline và thời lượng công việc riêng |
| Giữ write lock trong lúc I/O chậm | Reader và writer khác bị chặn lâu | Tách I/O khỏi critical section và xác thực trước khi publish |

## 16. Bài thực hành

### Bài 1: Phân tích deadlock

Một thread lấy `readLock().lock()` rồi gọi `writeLock().lock()` trước khi nhả read lock.

**Câu hỏi:** Vì sao thread có thể chờ vô hạn?

**Đáp án:** Write lock yêu cầu không còn read hold. Thread đang chờ write vẫn giữ read hold của chính nó và chỉ nhả trong đoạn code phía sau lời gọi đang bị chặn.

### Bài 2: Chọn mẫu nâng cấp an toàn

Một cache được kiểm tra dưới read lock. Nếu cache stale, cần refresh dưới write lock.

**Đáp án:** Kiểm tra dưới read lock, nhả read lock, lấy write lock, kiểm tra lại stale rồi mới refresh. Không dùng kết quả kiểm tra trước khi nhả read lock như một sự thật còn hiệu lực.

### Bài 3: Chuyển đổi write → read

Sau khi cập nhật cấu hình, thread cần đọc cấu hình mới trong khi writer khác chưa được phép thay đổi.

**Đáp án:** Giữ write lock, cập nhật, lấy read lock, rồi nhả write lock. Tiếp tục đọc dưới read lock và cuối cùng nhả read lock.

### Bài 4: Chuyển đổi `StampedLock` thất bại

`tryConvertToWriteLock(stamp)` trả `0L`.

**Câu hỏi:** Nên làm gì?

**Đáp án:** Nếu stamp ban đầu là read lock, nhả read stamp, lấy write lock theo cách thông thường, kiểm tra lại điều kiện rồi cập nhật. Không dùng stamp `0L` để unlock.

### Bài 5: Chọn loại lock

Một component cần reentrancy và hai condition riêng cho producer/consumer.

**Gợi ý:** `ReentrantLock` hoặc `ReentrantReadWriteLock` tùy mô hình đọc/ghi. `StampedLock` không cung cấp reentrancy hoặc `Condition`, nên không phù hợp với yêu cầu này.

## 17. Quy tắc áp dụng trong Java hiện đại

1. Không cố nâng cấp trực tiếp từ read lock lên write lock của `ReentrantReadWriteLock`.
2. Khi cần ghi sau một lần đọc, nhả read lock, lấy write lock rồi kiểm tra lại điều kiện.
3. Dùng `lockInterruptibly()` hoặc timed `tryLock()` khi thời gian chờ cần phản ứng với interrupt hoặc có giới hạn.
4. Hạ cấp bằng cách lấy read lock trong khi vẫn giữ write lock, rồi mới nhả write lock.
5. Không nhả write trước khi lấy read nếu cần bảo đảm trạng thái không đổi giữa hai giai đoạn.
6. Với `StampedLock`, xem `tryConvertToWriteLock()` là chuyển đổi best-effort và luôn có nhánh fallback khi trả `0L`.
7. Không dùng `StampedLock` như lock reentrant hoặc lock có `Condition`.
8. Validate mọi optimistic read trước khi sử dụng kết quả; nếu validation thất bại, đọc lại dưới read lock.
9. Giữ critical section ngắn và tránh I/O hoặc callback chậm khi đang giữ write lock.
10. Đo contention, tỷ lệ đọc/ghi và latency trước khi chọn `ReentrantReadWriteLock` hay `StampedLock`.

Giới hạn nâng cấp là hệ quả của quy tắc loại trừ giữa reader và writer. Với `ReentrantReadWriteLock`, mẫu release-read/acquire-write/recheck tránh deadlock và bảo đảm quyết định ghi dựa trên trạng thái mới nhất. Khi cần chuyển đổi stamp best-effort và optimistic read, `StampedLock` là một lựa chọn khác, nhưng đi kèm giao thức quản lý lock chặt chẽ hơn.
