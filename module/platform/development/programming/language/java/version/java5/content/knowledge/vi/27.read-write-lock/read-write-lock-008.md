# Condition gắn với khóa ghi

## 1. Vì sao Condition chỉ gắn với khóa ghi?

ReadWriteLock cho phép nhiều luồng đọc đồng thời, nhưng chỉ một luồng ghi được giữ quyền truy cập độc quyền. Với ReentrantReadWriteLock, hai khóa được cung cấp là ReadLock và WriteLock. Cả hai đều triển khai hợp đồng Lock, nhưng khả năng tạo điều kiện chờ không giống nhau:

- writeLock().newCondition() tạo được một Condition.
- readLock().newCondition() ném UnsupportedOperationException.

Điểm này phản ánh vai trò khác nhau của hai loại khóa. Condition cần một lock độc quyền để waiter kiểm tra predicate, tạm nhả quyền bảo vệ trạng thái khi chờ, rồi lấy lại quyền đó trước khi tiếp tục. Read lock cho phép nhiều luồng cùng sở hữu đồng thời nên không cung cấp giao thức chờ/nhả/đánh thức độc quyền mà Condition yêu cầu.

Trong ứng dụng, condition gắn với write lock thường dùng để chờ trạng thái thay đổi: phiên bản dữ liệu mới được công bố, công việc đã sẵn sàng, hệ thống chuyển sang trạng thái đóng hoặc một điều kiện nghiệp vụ đã đạt ngưỡng.

ReadWriteLock, ReentrantReadWriteLock và Condition đều là API chuẩn vẫn áp dụng trong Java hiện đại. Bài này tập trung vào hợp đồng của khóa ghi, cách chờ và đánh thức đúng, cùng các lỗi dễ gây deadlock.

## 2. ReadWriteLock gồm khóa đọc và khóa ghi

ReadWriteLock là interface cung cấp hai đối tượng Lock:

| Khóa | Quyền truy cập | Mục đích |
| --- | --- | --- |
| readLock() | Nhiều reader có thể giữ đồng thời; xung đột với writer | Đọc trạng thái dùng chung |
| writeLock() | Độc quyền; xung đột với reader và writer khác | Thay đổi trạng thái và bảo vệ invariant |

Implementation thường dùng là ReentrantReadWriteLock:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReentrantReadWriteLock rwLock = new ReentrantReadWriteLock();
Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();
```

Read lock có thể được nhiều luồng cùng giữ, nhưng writer chỉ lấy được write lock khi không còn reader hoặc writer khác đang giữ khóa xung đột. Khi một luồng giữ write lock, nó có thể lấy thêm read lock rồi nhả write lock để thực hiện lock downgrading. Chiều nâng cấp từ read lock sang write lock không được hỗ trợ trực tiếp.

## 3. Tạo Condition từ WriteLock

ReadWriteLock không có phương thức newCondition() trực tiếp. Ta gọi phương thức này trên Lock trả về từ writeLock():

```java
ReentrantReadWriteLock rwLock = new ReentrantReadWriteLock();
Lock writeLock = rwLock.writeLock();
Condition changed = writeLock.newCondition();
```

Condition được gắn với chính write lock đã tạo ra nó. Mọi thao tác await, signal và signalAll trên condition phải được thực hiện khi luồng đang sở hữu write lock tương ứng.

Có thể tạo nhiều condition từ cùng write lock:

```java
Condition dataAvailable = writeLock.newCondition();
Condition closed = writeLock.newCondition();
Condition versionAdvanced = writeLock.newCondition();
```

Các condition có wait set riêng, nhưng cùng dựa trên một write lock bảo vệ trạng thái. Tách condition theo predicate giúp đánh thức đúng nhóm waiter, như mô hình notEmpty/notFull của bounded buffer.

### 3.1. ReadLock không hỗ trợ Condition

Đoạn mã sau biên dịch được nhưng ném UnsupportedOperationException khi chạy:

```java
Condition condition = rwLock.readLock().newCondition();
```

Đây là giới hạn được ghi rõ trong API ReentrantReadWriteLock.ReadLock. Không nên cố dùng read lock để tạo condition hoặc giả định rằng vì ReadLock triển khai Lock nên mọi phương thức của Lock đều được hỗ trợ như nhau.

## 4. Vì sao Condition không phù hợp với ReadLock?

Một condition chờ predicate cần phối hợp ba thao tác:

1. Kiểm tra predicate trong khi đang giữ quyền bảo vệ trạng thái.
2. Nếu predicate chưa đúng, đăng ký waiter và nhả quyền bảo vệ một cách nguyên tử khi chuyển sang chờ.
3. Khi được đánh thức, lấy lại quyền bảo vệ trước khi kiểm tra predicate lần nữa.

Với write lock, chỉ một writer sở hữu quyền độc quyền. await() có thể nhả quyền ghi, cho writer khác lấy khóa và thay đổi predicate; sau đó waiter được signal và lấy lại write lock trước khi tiếp tục.

Read lock lại là khóa chia sẻ: nhiều reader cùng sở hữu nó. Nếu một reader có thể gọi await() để nhả quyền đọc theo semantics tương tự, API phải định nghĩa việc giải phóng và khôi phục một tập quyền chia sẻ trong khi những reader khác vẫn đang giữ khóa. ReadLock không cung cấp giao thức Condition đó. Vì vậy, implementation quy định newCondition() của read lock ném UnsupportedOperationException.

Khi cần chờ một trạng thái được bảo vệ bởi read-write lock, hãy dùng condition của write lock. Luồng chờ phải lấy write lock để kiểm tra predicate và gọi await; sau khi condition thỏa, nó có thể nhả write lock rồi lấy read lock để đọc snapshot.

## 5. Quy tắc await, signal và signalAll

Ví dụ mẫu:

```java
writeLock.lock();
try {
    while (!conditionIsSatisfied()) {
        changed.await();
    }
    useUpdatedState();
} finally {
    writeLock.unlock();
}
```

Luồng cập nhật trạng thái:

```java
writeLock.lock();
try {
    updateState();
    changed.signalAll();
} finally {
    writeLock.unlock();
}
```

Các quy tắc cần nhớ:

- Gọi await() khi đang giữ đúng write lock gắn với condition.
- Gọi signal() hoặc signalAll() khi đang giữ write lock đó.
- Cập nhật predicate trước khi signal, trong cùng vùng khóa.
- Luôn kiểm tra predicate trong while, không dùng if.
- Waiter chỉ tiếp tục sau khi được đánh thức và lấy lại write lock.
- signal() đánh thức một waiter; signalAll() đánh thức tất cả waiter trên condition.

### 5.1. Vì sao cần while?

await() có thể trở về do spurious wakeup. Ngoài ra, sau khi một waiter được signal, writer khác có thể thay đổi trạng thái trước khi waiter lấy lại write lock. Vì thế, tín hiệu chỉ có nghĩa là predicate có thể đã thay đổi; waiter phải kiểm tra lại điều kiện thực tế.

### 5.2. Chọn signal hay signalAll?

| Tình huống | Lựa chọn thường phù hợp |
| --- | --- |
| Chỉ một waiter có thể tiến triển sau một cập nhật | signal() |
| Nhiều waiter có predicate khác nhau và cùng có thể thỏa | signalAll() |
| Hệ thống đóng và tất cả waiter cần thức dậy để thoát | signalAll() |
| Một cập nhật làm nhiều waiter cùng đủ điều kiện | signalAll() hoặc signal đủ số lần theo giao thức |

signalAll() có thể làm nhiều waiter thức dậy rồi tranh chấp cùng write lock. Họ phải kiểm tra lại predicate; những luồng chưa thể tiến triển sẽ tiếp tục chờ. Dùng nó khi cần bảo đảm mọi waiter có khả năng tiến triển đều được đánh thức, không dùng máy móc sau mọi cập nhật.

## 6. await nhả write lock và lấy lại trước khi trả về

Khi waiter gọi condition.await():

1. Luồng phải đang sở hữu write lock.
2. Condition đưa luồng vào wait set và nhả write lock trong quá trình chuyển sang chờ.
3. Một writer khác có thể lấy write lock, cập nhật trạng thái và gọi signal.
4. Waiter được đánh thức, nhưng chưa chạy tiếp ngay; nó phải cạnh tranh lấy lại write lock.
5. await() chỉ trả về sau khi waiter lấy lại write lock.

ReentrantReadWriteLock.WriteLock cung cấp semantics condition tương tự ReentrantLock. Nếu luồng đang giữ write lock nhiều lần do tính tái nhập, thao tác chờ nhả quyền ghi và khôi phục số lần giữ khóa khi waiter tiếp tục.

Do đó, cấu trúc chuẩn vẫn là lấy lock, try/finally, chờ trong while, rồi nhả khóa trong finally. Nếu await() ném InterruptedException, luồng cũng đã lấy lại write lock trước khi exception được truyền ra, vì vậy finally vẫn phải chạy unlock().

## 7. Ví dụ: chờ phiên bản dữ liệu được cập nhật

Giả sử một thành phần công bố cấu hình có số phiên bản tăng dần. Reader có thể yêu cầu chờ đến khi cấu hình đạt một phiên bản tối thiểu. Trạng thái được bảo vệ bằng ReentrantReadWriteLock:

- publish() dùng write lock để cập nhật giá trị và phiên bản, sau đó đánh thức waiter.
- awaitVersion() dùng write lock và condition gắn với write lock để chờ predicate version >= target.
- read() dùng read lock để lấy snapshot bất biến.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class VersionedConfig {
    private final ReentrantReadWriteLock rwLock =
            new ReentrantReadWriteLock();
    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();
    private final Condition versionAdvanced = writeLock.newCondition();

    private long version;
    private String value;

    public VersionedConfig(String initialValue) {
        this.version = 0L;
        this.value = initialValue;
    }

    public void publish(String newValue) {
        writeLock.lock();
        try {
            value = newValue;
            version++;
            versionAdvanced.signalAll();
        } finally {
            writeLock.unlock();
        }
    }

    public boolean awaitVersion(long target, long timeout, TimeUnit unit)
            throws InterruptedException {
        long remaining = unit.toNanos(timeout);
        writeLock.lockInterruptibly();
        try {
            while (version < target) {
                if (remaining <= 0L) {
                    return false;
                }
                remaining = versionAdvanced.awaitNanos(remaining);
            }
            return true;
        } finally {
            writeLock.unlock();
        }
    }

    public Snapshot read() {
        readLock.lock();
        try {
            return new Snapshot(version, value);
        } finally {
            readLock.unlock();
        }
    }

    public static final class Snapshot {
        private final long version;
        private final String value;

        private Snapshot(long version, String value) {
            this.version = version;
            this.value = value;
        }

        public long getVersion() {
            return version;
        }

        public String getValue() {
            return value;
        }
    }
}
```

Ví dụ gọi:

```java
VersionedConfig config = new VersionedConfig("v1");

// Một luồng khác có thể gọi config.publish("v2").
boolean ready = config.awaitVersion(1L, 2, TimeUnit.SECONDS);
if (ready) {
    VersionedConfig.Snapshot snapshot = config.read();
    System.out.println(snapshot.getVersion());
    System.out.println(snapshot.getValue());
}
```

Trong ứng dụng thực tế, luồng gọi awaitVersion thường chạy song song với luồng publish; nếu gọi tuần tự như đoạn minh họa mà không có luồng nào publish, phương thức sẽ chờ đến timeout.

### 7.1. Vì sao awaitVersion dùng write lock dù chỉ chờ?

Condition được tạo từ write lock nên waiter phải sở hữu write lock để gọi await. Predicate version < target cũng được đọc dưới cùng write lock. Khi awaitNanos nhả write lock, publisher có thể lấy khóa, tăng version và signal. Waiter sau đó lấy lại write lock, kiểm tra predicate trong while và chỉ trả về khi đạt target hoặc hết timeout.

Sau khi awaitVersion trả về, finally đã nhả write lock. Caller gọi read() để lấy snapshot dưới read lock; nhiều reader có thể cùng đọc snapshot mà không cần giữ write lock.

## 8. Cảnh báo quan trọng: không giữ ReadLock khi await Condition của WriteLock

Đây là lỗi dễ bỏ sót khi dùng ReentrantReadWriteLock.

await() trên condition của write lock nhả write lock, nhưng không tự nhả một read lock mà cùng luồng đang giữ. Nếu luồng giữ read lock rồi chờ condition của write lock, nó có thể chặn mọi writer cần cập nhật predicate và signal:

```text
Thread A:
  lấy write lock
  lấy read lock trước khi nhả write lock (bước downgrade)
  gọi condition.await() khi đang giữ cả hai
  -> write lock được nhả, read lock vẫn còn

Thread B:
  cần write lock để cập nhật predicate và signal
  -> không lấy được vì Thread A vẫn giữ read lock

Thread A:
  đang chờ signal từ Thread B
  -> có thể deadlock
```

Một luồng không thể nâng cấp từ read lock sang write lock khi vẫn giữ read lock. Tình huống nguy hiểm cụ thể xảy ra trong bước chuyển downgrade: writer lấy read lock trước khi nhả write lock, nên trong một khoảng ngắn luồng giữ cả hai. Nếu gọi await() trên write-lock condition trong khoảng này, await nhả quyền ghi nhưng giữ nguyên read lock. Writer khác vì vậy không thể lấy write lock để cập nhật predicate và signal; ngay cả khi waiter được đánh thức bằng một đường khác, nó cũng không thể lấy lại write lock khi vẫn giữ read lock. Trước khi gọi await() trên write-lock condition, phải bảo đảm luồng không còn giữ read lock.

Không gọi await() trong khi đang giữ read lock. Nếu cần chờ predicate, thiết kế phương thức chờ chỉ lấy write lock; sau khi chờ xong và nhả write lock, mới lấy read lock để đọc dữ liệu.

## 9. Lock downgrading và Condition

ReentrantReadWriteLock cho phép writer lấy read lock trước khi nhả write lock. Cách này giúp chuyển từ pha cập nhật độc quyền sang pha đọc ổn định mà không tạo khoảng hở giữa hai quyền sở hữu:

```java
readWriteLock.writeLock().lock();
try {
    updateSharedState();
    readWriteLock.readLock().lock();
} finally {
    readWriteLock.writeLock().unlock();
}

try {
    readStableState();
} finally {
    readWriteLock.readLock().unlock();
}
```

Đây là lock downgrading. Trong giai đoạn sau, luồng chỉ giữ read lock. Nếu cần chờ một condition gắn với write lock, phải kết thúc pha đọc và nhả read lock trước; không giữ read lock trong lúc await().

Chiều ngược lại, nâng cấp từ read lock sang write lock không được hỗ trợ như một thao tác nguyên tử. Nếu cần cập nhật sau khi đọc, thường phải nhả read lock, lấy write lock rồi kiểm tra lại predicate vì trạng thái có thể đã đổi.

## 10. Interruption và timeout

Condition.await() và awaitNanos() có thể ném InterruptedException. Với writeLock.lockInterruptibly(), luồng cũng có thể hủy việc chờ lấy write lock. Hãy chọn semantics phù hợp với lifecycle của tác vụ:

- Nếu caller có thể truyền InterruptedException, truyền tiếp để tầng trên quyết định.
- Nếu không thể truyền, khôi phục trạng thái interrupt bằng Thread.currentThread().interrupt() rồi kết thúc hoặc xử lý theo hợp đồng.
- Không nuốt interruption và tiếp tục chờ vô hạn.
- Với timeout, dùng thời gian còn lại từ awaitNanos() để không đặt lại toàn bộ thời hạn sau mỗi lần thức dậy.

Ví dụ khung xử lý:

```java
boolean awaitChange(long timeout, TimeUnit unit)
        throws InterruptedException {
    long remaining = unit.toNanos(timeout);
    writeLock.lockInterruptibly();
    try {
        while (!changedPredicate()) {
            if (remaining <= 0L) {
                return false;
            }
            remaining = condition.awaitNanos(remaining);
        }
        return true;
    } finally {
        writeLock.unlock();
    }
}
```

Timeout ở condition giới hạn thời gian chờ predicate. Nó không tự giới hạn thời gian xử lý sau khi predicate thỏa, cũng không bảo đảm phương thức trả về chính xác tại deadline nếu thread bị trì hoãn khi lấy lại lock.

## 11. Memory visibility và happens-before

Lock quy định một lần unlock() thành công xảy ra trước một lần lock() thành công tiếp theo trên cùng lock. Với condition gắn với write lock:

- Writer cập nhật predicate và dữ liệu dưới write lock.
- Writer gọi signal hoặc signalAll khi vẫn giữ write lock.
- Waiter được đánh thức và phải lấy lại cùng write lock.
- Waiter nhìn thấy các thay đổi được công bố trước khi writer nhả lock.

Reader dùng read lock cũng phối hợp với writer qua semantics của ReadWriteLock: reader không truy cập vùng trạng thái xung đột trong khi writer đang giữ write lock. Tuy nhiên, mọi truy cập tới trạng thái dùng chung vẫn phải tuân thủ cùng giao thức khóa; không đọc field mutable tùy tiện ngoài lock rồi kỳ vọng condition sẽ làm nó an toàn.

## 12. Khi nào nên dùng Condition trên WriteLock?

Phù hợp khi:

- Trạng thái được bảo vệ bởi ReentrantReadWriteLock.
- Có waiter cần chờ một predicate được writer cập nhật.
- Việc chờ cần timeout hoặc interruption.
- Cần nhiều nhóm waiter trên cùng trạng thái và muốn tách bằng nhiều condition.
- Writer có thể cập nhật trạng thái rồi đánh thức các waiter một cách rõ ràng.

Không nên dùng chỉ vì lớp đang có ReadWriteLock. Nếu chỉ cần reader đọc và writer cập nhật mà không có luồng phải chờ predicate, hai lock có thể đã đủ. Nếu cần một queue producer-consumer, BlockingQueue thường đơn giản và ít rủi ro hơn tự viết condition.

### 12.1. Nếu reader cần chờ một sự kiện thì sao?

Reader không thể gọi newCondition() từ read lock. Có hai hướng thiết kế:

1. Phương thức chờ lấy write lock, kiểm tra predicate, gọi condition await, rồi nhả write lock. Sau đó caller lấy read lock để đọc snapshot.
2. Dùng một ReentrantLock riêng với Condition để quản lý sự kiện chờ. Khi chọn cách này, phải xác định rõ lock nào bảo vệ predicate và cách phối hợp với read-write lock; không kiểm tra predicate dưới một lock nhưng lại chờ/signal dưới lock khác mà không có giao thức đồng bộ.

Không nên để reader giữ read lock trong lúc chờ condition trên write lock, vì writer có thể cần quyền độc quyền để thay đổi trạng thái và đánh thức waiter.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi readLock().newCondition() | Ném UnsupportedOperationException | Tạo condition từ writeLock() |
| Gọi await() mà không giữ write lock | Vi phạm hợp đồng condition | Lấy đúng write lock trước khi chờ |
| Gọi signal() ngoài write lock | Vi phạm hợp đồng condition | Cập nhật và signal trong cùng vùng write lock |
| Dùng if quanh await() | Spurious wakeup hoặc predicate đã đổi | Kiểm tra lại trong while |
| Nghĩ signal chuyển lock ngay | Waiter chưa thể tiếp tục trước khi lấy lại write lock | Hiểu signal chỉ đánh thức waiter |
| Giữ read lock khi await write condition | Writer có thể không lấy được write lock để signal | Nhả toàn bộ read hold trước khi chờ |
| Đọc predicate ngoài lock | Có thể thấy trạng thái không nhất quán | Kiểm tra predicate dưới cùng write lock |
| Gọi I/O chậm trong khi giữ write lock | Chặn reader và writer khác | Giữ vùng write lock ngắn |
| Dùng signal khi nhiều predicate waiter cùng thỏa | Một waiter được đánh thức có thể không phải waiter phù hợp | Tách condition hoặc dùng signalAll |
| Coi timeout là deadline toàn request | Công việc sau khi lấy lock vẫn có thể kéo dài | Quản lý deadline ở tầng request |

## 14. Bài tập tự kiểm tra

### Bài 1: Tạo Condition

Với ReentrantReadWriteLock rw, biểu thức nào tạo condition hợp lệ?

**Đáp án:** rw.writeLock().newCondition(). Gọi rw.readLock().newCondition() ném UnsupportedOperationException.

### Bài 2: Predicate được bảo vệ bởi khóa nào?

Một luồng chờ version >= target. Nó nên kiểm tra predicate dưới read lock hay write lock khi dùng condition được tạo từ write lock?

**Đáp án:** Dưới write lock. Waiter phải giữ đúng lock gắn với condition để gọi await; writer cập nhật version cũng dùng write lock.

### Bài 3: Vì sao cần while?

Waiter được signal nhưng khi lấy lại write lock, predicate đã trở thành false. Điều gì có thể xảy ra?

**Đáp án:** Một writer khác có thể thay đổi trạng thái trước waiter, hoặc có spurious wakeup. Vòng while kiểm tra lại predicate và tiếp tục chờ nếu chưa thỏa.

### Bài 4: signal hay signalAll?

Nhiều waiter đang chờ các ngưỡng version khác nhau. Một lần publish tăng version qua nhiều ngưỡng. Nên cân nhắc tín hiệu nào?

**Đáp án:** signalAll() thường phù hợp để tất cả waiter kiểm tra lại predicate. Chỉ signal() có thể đánh thức waiter có ngưỡng chưa đạt trong khi waiter đủ điều kiện vẫn ngủ.

### Bài 5: Giữ read lock khi await

Một luồng đang giữ read lock rồi gọi await() trên condition của write lock. Rủi ro là gì?

**Đáp án:** await nhả write lock nhưng không tự nhả read lock. Writer cần cập nhật predicate và signal có thể bị chặn bởi read lock còn giữ, gây deadlock.

### Bài 6: Reader cần chờ

Một reader cần chờ phiên bản mới rồi mới đọc snapshot. Cách thiết kế nào phù hợp?

**Đáp án:** Chờ predicate bằng condition của write lock, nhả write lock khi phương thức chờ kết thúc, rồi lấy read lock để đọc snapshot. Không tạo condition từ read lock.

### Bài 7: Lock downgrading

Sau khi writer cập nhật dữ liệu, vì sao có thể lấy read lock trước khi nhả write lock?

**Đáp án:** Điều đó cho phép chuyển từ quyền ghi độc quyền sang quyền đọc mà không có khoảng hở giữa hai quyền sở hữu. Nhưng sau khi đã giữ read lock, không được gọi await trên write-lock condition nếu chưa nhả read lock.

### Bài 8: Chọn công cụ

Một pipeline chỉ cần producer chờ khi queue đầy và consumer chờ khi queue rỗng. Có nên tự xây Condition trên ReadWriteLock không?

**Đáp án:** Thường không. ArrayBlockingQueue hoặc LinkedBlockingQueue đã triển khai producer-consumer an toàn và đơn giản hơn. Condition trên write lock phù hợp khi cần chờ predicate của một trạng thái đọc/ghi phức tạp.

## 15. Tài liệu đối chiếu

- [Java SE 25 API — ReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html): hợp đồng read lock và write lock.
- [Java SE 25 API — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): hỗ trợ Condition của write lock và giới hạn của read lock.
- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal, timeout và interruption.
- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): hợp đồng khóa và memory synchronization.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): lựa chọn có sẵn cho mô hình producer-consumer.

**Ghi nhớ:** Với ReentrantReadWriteLock, chỉ WriteLock hỗ trợ newCondition(). Condition dùng write lock để bảo vệ predicate, chờ và đánh thức; waiter phải kiểm tra predicate trong while, và await() sẽ nhả rồi lấy lại write lock trước khi tiếp tục. Không giữ read lock trong lúc chờ condition của write lock, vì điều đó có thể ngăn writer cập nhật trạng thái và gây deadlock.
