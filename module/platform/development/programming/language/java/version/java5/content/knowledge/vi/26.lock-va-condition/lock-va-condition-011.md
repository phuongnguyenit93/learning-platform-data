# Nhiều Condition dùng chung một Lock

## 1. Vì sao một Lock cần nhiều Condition?

Trong chương trình đồng thời, nhiều luồng có thể phải chờ những điều kiện khác nhau trước khi tiếp tục. Với một buffer có giới hạn:

- Producer chỉ được thêm phần tử khi buffer **chưa đầy**.
- Consumer chỉ được lấy phần tử khi buffer **không rỗng**.

Cả hai nhóm cùng thao tác trên một trạng thái chung là buffer, vì vậy cần một lock để bảo vệ trạng thái đó. Nhưng hai nhóm chờ hai điều kiện khác nhau. Nếu tất cả cùng chờ trên một condition, thao tác đánh thức một waiter có thể chọn nhầm nhóm.

Condition trong java.util.concurrent.locks giải quyết việc này: từ một Lock, có thể tạo nhiều condition queue độc lập. Mỗi condition đại diện cho một điều kiện trạng thái hoặc một nhóm waiter. Khi trạng thái thay đổi, code đánh thức đúng nhóm có khả năng tiến triển.

Đây là API chuẩn từ Java 5 và vẫn áp dụng trong Java hiện đại. Condition hữu ích khi một cấu trúc dữ liệu có nhiều trạng thái chờ khác nhau, chẳng hạn buffer bounded, bộ điều phối tài nguyên hoặc hàng đợi có nhiều pha xử lý.

Sau bài học, bạn có thể:

- Tạo nhiều Condition từ cùng một Lock.
- Phân biệt lock bảo vệ trạng thái với condition đại diện cho điều kiện chờ.
- Thiết kế notEmpty và notFull cho producer-consumer.
- Hiểu vì sao một condition dùng chung có thể đánh thức nhầm waiter.
- Dùng await, signal, signalAll đúng hợp đồng.
- Xử lý spurious wakeup, interruption, timeout và nhiều waiter cùng đủ điều kiện.

## 2. Lock và Condition giữ hai vai trò khác nhau

Một Lock bảo vệ vùng trạng thái dùng chung. Một Condition quản lý các luồng đang chờ một predicate liên quan đến trạng thái đó.

Ví dụ:

```java
Lock lock = new ReentrantLock();
Condition notEmpty = lock.newCondition();
Condition notFull = lock.newCondition();
```

| Thành phần | Vai trò |
| --- | --- |
| lock | Bảo vệ buffer và các biến trạng thái liên quan |
| notEmpty | Nhóm consumer chờ cho đến khi buffer có phần tử |
| notFull | Nhóm producer chờ cho đến khi buffer còn chỗ |

Hai condition không phải hai lock độc lập. Chúng chia sẻ cùng một lock, do đó mọi lần kiểm tra hoặc thay đổi predicate phải diễn ra khi đang giữ lock này.

Condition không tự kiểm tra predicate và cũng không tự bảo đảm điều kiện vẫn đúng khi waiter thức dậy. Nó chỉ cung cấp cơ chế chờ và đánh thức. Code ứng dụng phải kiểm tra trạng thái thực tế trong vòng while.

## 3. Một Condition dùng chung có thể đánh thức nhầm waiter

Giả sử một cấu trúc có nhiều producer đang chờ vì không còn chỗ và nhiều consumer đang chờ vì chưa có dữ liệu. Nếu producer và consumer cùng chờ trên một condition:

1. Consumer lấy một phần tử, làm buffer có chỗ trống.
2. Consumer gọi signal trên condition dùng chung.
3. Condition có thể đánh thức một consumer khác thay vì producer đang cần chỗ trống.
4. Consumer được đánh thức lấy lại lock, kiểm tra thấy buffer vẫn rỗng và quay lại chờ.
5. Producer phù hợp vẫn ngủ dù buffer đang có chỗ.

Nếu không có một thay đổi trạng thái tiếp theo để phát tín hiệu, hệ thống có thể bị đình trệ. Đây là lý do nên tách condition theo nhóm predicate.

```text
Một Lock bảo vệ buffer
          |
          +---- Condition notEmpty
          |          |
          |          +---- Consumer 1 chờ
          |          +---- Consumer 2 chờ
          |
          +---- Condition notFull
                     |
                     +---- Producer 1 chờ
                     +---- Producer 2 chờ

Producer thêm phần tử  ---> signal(notEmpty)
Consumer lấy phần tử    ---> signal(notFull)
```

Khi thêm một phần tử, producer đánh thức waiter thuộc nhóm notEmpty. Khi lấy một phần tử, consumer đánh thức waiter thuộc nhóm notFull. Việc phân nhóm làm cho tín hiệu hướng đến các luồng có khả năng tiếp tục.

## 4. Quy tắc sử dụng nhiều Condition

Một quy trình chuẩn:

1. Lấy lock.
2. Kiểm tra predicate bảo vệ bởi lock.
3. Nếu predicate chưa đúng, gọi await trên condition tương ứng.
4. Khi được đánh thức, await lấy lại lock trước khi trả về.
5. Kiểm tra lại predicate trong while.
6. Thay đổi trạng thái.
7. Gọi signal hoặc signalAll trên condition của nhóm có thể tiến triển.
8. Nhả lock trong finally.

Ví dụ producer:

```java
lock.lock();
try {
    while (bufferIsFull()) {
        notFull.await();
    }

    addItem(item);
    notEmpty.signal();
} finally {
    lock.unlock();
}
```

Ví dụ consumer:

```java
lock.lock();
try {
    while (bufferIsEmpty()) {
        notEmpty.await();
    }

    Item item = removeItem();
    notFull.signal();
    return item;
} finally {
    lock.unlock();
}
```

Điểm quan trọng là cập nhật predicate và gửi tín hiệu nằm trong cùng vùng được bảo vệ bởi lock. Nhờ vậy, luồng khác không thể chen vào giữa lần kiểm tra predicate và thao tác chuyển sang chờ theo cách làm mất tín hiệu.

## 5. await nhả lock và lấy lại lock

Khi một luồng gọi condition.await():

- Luồng phải đang sở hữu lock gắn với condition.
- await đăng ký luồng vào condition wait set và nhả lock trong thao tác chờ.
- Luồng khác có thể lấy lock để thay đổi trạng thái và gọi signal.
- Khi được signal, timeout hoặc interruption, waiter phải cạnh tranh lấy lại lock.
- await chỉ tiếp tục sau khi waiter đã lấy lại lock; khi đó caller kiểm tra lại predicate.

signal không chuyển quyền sở hữu lock ngay lập tức. Luồng gọi signal vẫn giữ lock cho đến khi rời vùng tới hạn hoặc tự nhả lock. Waiter được đánh thức phải chờ lock trở nên khả dụng.

Với ReentrantLock, await giải phóng lock trong lúc chờ và khôi phục trạng thái giữ khóa khi tiếp tục. Vì vậy, caller vẫn phải có unlock tương ứng trong finally.

## 6. Vì sao phải kiểm tra predicate trong while?

Không nên dùng:

```java
lock.lock();
try {
    if (buffer.isEmpty()) {
        notEmpty.await();
    }
    return buffer.remove();
} finally {
    lock.unlock();
}
```

Mẫu đúng:

```java
lock.lock();
try {
    while (buffer.isEmpty()) {
        notEmpty.await();
    }
    return buffer.remove();
} finally {
    lock.unlock();
}
```

Có ba lý do:

1. **Spurious wakeup:** await được phép trở về mà không có signal tương ứng.
2. **Cạnh tranh sau signal:** waiter đã được đánh thức nhưng một consumer khác có thể lấy phần tử trước khi waiter lấy lại lock.
3. **Predicate có thể thay đổi:** một tín hiệu cho biết trạng thái có thể đã thay đổi, không khẳng định điều kiện vẫn đúng khi waiter chạy tiếp.

Quy tắc này áp dụng cho mọi condition: đặt await trong vòng while kiểm tra predicate được bảo vệ bởi lock tương ứng.

## 7. Ví dụ hoàn chỉnh: bounded buffer với notEmpty và notFull

Ví dụ dưới đây dùng một ReentrantLock để bảo vệ ArrayDeque, cùng hai condition riêng cho producer và consumer. Buffer có capacity cố định, từ chối null và hỗ trợ thao tác chờ có timeout.

```java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class ConditionBuffer<E> {
    private final Queue<E> items = new ArrayDeque<>();
    private final int capacity;
    private final Lock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public ConditionBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public void put(E item) throws InterruptedException {
        Objects.requireNonNull(item, "item");
        lock.lockInterruptibly();
        try {
            while (items.size() == capacity) {
                notFull.await();
            }

            items.add(item);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (items.isEmpty()) {
                notEmpty.await();
            }

            E item = items.remove();
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }

    public boolean offer(E item, long timeout, TimeUnit unit)
            throws InterruptedException {
        Objects.requireNonNull(item, "item");
        long remaining = unit.toNanos(timeout);

        lock.lockInterruptibly();
        try {
            while (items.size() == capacity) {
                if (remaining <= 0L) {
                    return false;
                }
                remaining = notFull.awaitNanos(remaining);
            }

            items.add(item);
            notEmpty.signal();
            return true;
        } finally {
            lock.unlock();
        }
    }

    public E poll(long timeout, TimeUnit unit)
            throws InterruptedException {
        long remaining = unit.toNanos(timeout);

        lock.lockInterruptibly();
        try {
            while (items.isEmpty()) {
                if (remaining <= 0L) {
                    return null;
                }
                remaining = notEmpty.awaitNanos(remaining);
            }

            E item = items.remove();
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }

    public int size() {
        lock.lock();
        try {
            return items.size();
        } finally {
            lock.unlock();
        }
    }
}
```

### 7.1. Đọc luồng put

put lấy lock có thể bị interrupt. Nếu buffer đầy, producer chờ trên notFull. Khi consumer lấy phần tử và signal notFull, producer được đưa ra khỏi condition wait set, chờ lấy lại lock rồi kiểm tra lại sức chứa.

Khi có chỗ, producer thêm phần tử và signal notEmpty, tức đánh thức một consumer đang chờ dữ liệu. Lock chỉ được nhả khi thoát try, kể cả khi thao tác ném exception.

### 7.2. Đọc luồng take

take chờ trên notEmpty khi buffer rỗng. Sau khi lấy được lock và thấy buffer có phần tử, consumer lấy một phần tử rồi signal notFull để báo cho một producer rằng có chỗ mới.

Producer và consumer không chờ trên cùng condition, nên một tín hiệu không đánh thức nhầm loại waiter.

### 7.3. Đọc luồng offer và poll có timeout

Hai phương thức có timeout dùng awaitNanos để theo dõi thời gian còn lại. Mỗi lần thức dậy, chúng kiểm tra lại predicate. Nếu hết thời gian mà điều kiện vẫn chưa thỏa, offer trả false, còn poll trả null.

Timeout ở đây giới hạn thời gian chờ condition. Khi waiter được signal nhưng phải chờ lock lâu, thời gian thực tế trước khi phương thức trả về có thể chịu ảnh hưởng của việc tranh chấp lock và lập lịch thread.

## 8. Khi nào signal và khi nào signalAll?

signal đánh thức một waiter trên condition. signalAll đánh thức tất cả waiter đang chờ trên condition đó. Lựa chọn phụ thuộc số lượng waiter có thể tiến triển sau thay đổi trạng thái.

| Thay đổi trạng thái | Gợi ý | Lý do |
| --- | --- | --- |
| Thêm một phần tử vào buffer | notEmpty.signal() | Thường chỉ một consumer có thể lấy phần tử mới |
| Lấy một phần tử khỏi buffer | notFull.signal() | Thường chỉ một producer có thể dùng chỗ trống mới |
| Thêm một batch gồm nhiều phần tử | Có thể signal nhiều lần hoặc signalAll | Nhiều consumer có thể tiếp tục |
| Đóng tài nguyên và mọi waiter phải kết thúc | signalAll trên các condition liên quan | Tất cả nhóm waiter cần thức dậy để kiểm tra trạng thái đóng |
| Thay đổi cấu hình làm nhiều waiter cùng đủ điều kiện | Cân nhắc signalAll | Không nên để các waiter đủ điều kiện ngủ mãi |

signalAll có thể làm nhiều luồng thức dậy cùng lúc. Chúng vẫn phải lấy lock từng luồng một, rồi kiểm tra lại predicate. Nếu chỉ một luồng có thể tiến triển, các luồng còn lại sẽ quay lại chờ. Đây là chi phí thường được gọi là thundering herd.

### 8.1. Tín hiệu không phải là quyền sở hữu tài nguyên

Không diễn giải signal theo nghĩa “waiter chắc chắn nhận được một phần tử” hoặc “waiter được chuyển lock ngay”. Signal chỉ làm một waiter đủ điều kiện cạnh tranh lấy lock. Khi waiter chạy, nó phải kiểm tra lại trạng thái.

### 8.2. Khi có nhiều phần tử hoặc nhiều slot được giải phóng

Nếu consumer lấy một batch 10 phần tử khỏi buffer, có thể có tối đa 10 slot mới. Chỉ gọi một notFull.signal() có thể khiến một producer thức dậy, thêm một phần tử rồi quay lại chờ, trong khi các producer khác vẫn ngủ dù buffer còn chỗ.

Có hai cách thường dùng:

- Gọi signal nhiều lần tương ứng số waiter có thể tiến triển, khi số slot được giải phóng đã biết và giao thức rõ ràng.
- Gọi signalAll để tất cả waiter kiểm tra lại predicate; cách này đơn giản hơn nhưng có thể gây contention.

Không chọn signalAll một cách máy móc cho mọi thay đổi; cân nhắc số waiter, chi phí thức dậy và khả năng tiến triển thực tế.

## 9. Một Condition hay nhiều Condition?

| Thiết kế | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Một condition cho mọi waiter | Cấu trúc đơn giản khi chỉ có một predicate/nhóm chờ | signal có thể đánh thức waiter không phù hợp |
| Nhiều condition trên cùng lock | Tách waiter theo predicate; tín hiệu có mục tiêu | Phải quản lý đúng condition tương ứng với từng predicate |
| Nhiều lock riêng | Có thể giảm tranh chấp giữa trạng thái độc lập | Phức tạp hơn; có thể cần nhiều khóa và quy tắc thứ tự khóa |

Nên dùng nhiều condition khi:

- Các nhóm luồng chờ những predicate khác nhau trên cùng trạng thái.
- Việc đánh thức nhầm waiter có thể làm giảm tiến triển hoặc gây đình trệ.
- Một thay đổi trạng thái chỉ có ý nghĩa với một nhóm waiter cụ thể.

Không cần tạo condition riêng cho mọi biến. Condition nên đại diện cho một điều kiện chờ có ý nghĩa trong giao thức đồng thời, ví dụ “có dữ liệu”, “còn capacity”, “đã đóng”, “đã đạt ngưỡng”.

## 10. Trạng thái đóng và đánh thức nhiều nhóm waiter

Một buffer thực tế có thể cần hỗ trợ đóng. Khi buffer đóng:

- Producer đang chờ notFull phải được đánh thức để biết không thể thêm nữa.
- Consumer đang chờ notEmpty phải được đánh thức để biết không còn dữ liệu mới.
- Consumer có thể tiếp tục lấy dữ liệu còn lại trước khi nhận trạng thái kết thúc, tùy hợp đồng của buffer.

Vì waiter nằm trên hai condition khác nhau, thao tác đóng cần signal cả hai nhóm:

```java
lock.lock();
try {
    closed = true;
    notFull.signalAll();
    notEmpty.signalAll();
} finally {
    lock.unlock();
}
```

Sau khi thức dậy, producer/consumer phải kiểm tra closed cùng predicate của mình trong vòng while hoặc một vòng kiểm tra trạng thái tương đương. Ví dụ:

```java
while (items.size() == capacity && !closed) {
    notFull.await();
}
if (closed) {
    throw new IllegalStateException("buffer is closed");
}
```

Đoạn mã trên chỉ minh họa điều kiện producer. Hợp đồng consumer cần quyết định rõ: nếu đã đóng nhưng vẫn còn item thì tiếp tục trả item; nếu đã đóng và buffer rỗng thì trả sentinel/kết quả kết thúc hoặc ném exception. Trạng thái đóng phải được đọc và ghi dưới cùng lock.

## 11. Interruption và timeout trong Condition

await và awaitNanos có thể ném InterruptedException. Khi exception được ném, luồng đã lấy lại lock trước khi rời lời gọi await. Vì thế, cấu trúc try/finally bên ngoài vẫn phải nhả lock:

```java
lock.lock();
try {
    while (!conditionIsSatisfied()) {
        condition.await();
    }
    useResource();
} finally {
    lock.unlock();
}
```

Nếu phương thức gọi có thể khai báo throws InterruptedException, truyền tiếp exception thường là lựa chọn rõ ràng. Nếu không thể truyền, khôi phục cờ interrupt sau khi bắt exception:

```java
try {
    condition.await();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Không nuốt interruption rồi tiếp tục như thể luồng chưa nhận yêu cầu dừng. Với timeout, dùng thời gian còn lại trả về từ awaitNanos thay vì bắt đầu lại toàn bộ timeout sau mỗi lần wakeup.

## 12. Memory visibility và happens-before

Condition phối hợp với Lock để bảo đảm visibility:

- Luồng cập nhật predicate trong khi giữ lock.
- Luồng đó gọi signal hoặc signalAll khi vẫn giữ lock.
- Waiter thức dậy và lấy lại cùng lock trước khi tiếp tục.
- Các thay đổi được thực hiện trước khi nhả lock được waiter nhìn thấy sau khi lấy lock.

Signal không thay thế lock và không tự công bố dữ liệu nếu code cập nhật trạng thái nằm ngoài giao thức khóa. Tất cả thao tác đọc/ghi predicate cần dùng cùng lock để có quan hệ happens-before đúng.

Ví dụ, nếu producer thêm item vào queue mà không giữ lock trong khi consumer kiểm tra queue.isEmpty() dưới lock, việc tách đồng bộ như vậy phá vỡ giao thức. Condition chỉ đúng khi predicate và thao tác chờ được phối hợp qua cùng lock.

## 13. Những lỗi thường gặp khi dùng nhiều Condition

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Producer và consumer chờ cùng condition rồi dùng signal | Có thể đánh thức nhầm nhóm waiter | Tách notFull và notEmpty |
| Dùng if quanh await | Spurious wakeup hoặc tranh chấp làm predicate vẫn sai | Dùng while |
| Gọi signal trước khi cập nhật predicate | Waiter thức dậy nhưng trạng thái chưa sẵn sàng | Cập nhật trạng thái trước, signal trong cùng vùng lock |
| Gọi signal mà không giữ lock | Vi phạm hợp đồng của Condition | Lấy đúng lock trước khi signal |
| Nghĩ signal chuyển lock ngay | Waiter vẫn phải cạnh tranh lấy lại lock | Giữ logic sau await dựa trên điều kiện |
| Chỉ signal một waiter sau khi giải phóng nhiều slot | Một số producer đủ điều kiện vẫn ngủ | Signal đủ số lần hoặc signalAll |
| Quên đánh thức một condition khi đóng | Một nhóm waiter có thể chờ mãi | Đánh thức tất cả nhóm waiter chịu ảnh hưởng |
| Dùng condition với lock khác | Không bảo vệ cùng predicate, có thể ném exception | Dùng đúng lock đã tạo condition |
| Giữ lock khi gọi I/O chậm | Tăng contention và có thể gây deadlock | Chỉ giữ lock quanh thao tác trạng thái ngắn |
| Tạo condition nhưng không xác định predicate | Khó biết lúc nào cần signal | Đặt tên theo điều kiện như notEmpty, notFull |

## 14. Bài tập tự kiểm tra

### Bài 1: Vì sao cần hai Condition?

Một bounded buffer có producer chờ khi đầy và consumer chờ khi rỗng. Vì sao notFull và notEmpty nên là hai condition riêng?

**Đáp án:** Hai nhóm chờ predicate khác nhau. Tách condition cho phép producer đánh thức consumer khi có dữ liệu và consumer đánh thức producer khi có chỗ, tránh signal chọn nhầm loại waiter.

### Bài 2: signal có nhả lock không?

Producer gọi notEmpty.signal() trong khi đang giữ lock. Consumer được đánh thức có thể chạy ngay bên trong vùng tới hạn của producer không?

**Đáp án:** Không. Producer vẫn giữ lock cho đến khi nhả. Consumer được đánh thức phải cạnh tranh lấy lại lock trước khi await trả về.

### Bài 3: Vì sao cần while?

Consumer được signal trên notEmpty, nhưng khi lấy lại lock thì queue đã rỗng. Điều gì có thể xảy ra?

**Đáp án:** Consumer khác có thể đã lấy phần tử trước, hoặc có spurious wakeup. Vòng while kiểm tra lại predicate và tiếp tục chờ nếu queue vẫn rỗng.

### Bài 4: Thêm một batch

Một thao tác thêm 5 phần tử làm 5 consumer có thể tiếp tục. Chỉ gọi signal một lần có đủ không?

**Đáp án:** Có thể chưa đủ; chỉ một waiter được đánh thức. Có thể signal nhiều lần theo số waiter có thể tiến triển hoặc dùng signalAll rồi để từng consumer kiểm tra lại predicate.

### Bài 5: Đóng buffer

Một buffer có producer chờ trên notFull và consumer chờ trên notEmpty. Khi đóng buffer, cần đánh thức condition nào?

**Đáp án:** Cả hai. Producer cần biết không thể thêm nữa; consumer cần biết buffer đã đóng và có thể kết thúc khi dữ liệu còn lại đã được lấy hết.

### Bài 6: Condition và lock

Có thể gọi notEmpty.await() khi đang giữ một ReentrantLock khác với lock đã tạo condition không?

**Đáp án:** Không. Phải giữ đúng lock gắn với condition. Với ReentrantLock, gọi sai sẽ ném IllegalMonitorStateException.

### Bài 7: Nhiều Condition có nghĩa nhiều lock?

Một ReentrantLock tạo ra ba condition. Có phải ba condition này bảo vệ ba vùng trạng thái độc lập không?

**Đáp án:** Không. Chúng là các wait set khác nhau cùng gắn với một lock. Lock vẫn bảo vệ trạng thái dùng chung; condition chỉ phân nhóm luồng chờ theo predicate.

### Bài 8: signal hay signalAll?

Khi một phần tử được thêm vào buffer có 20 consumer đang chờ, lựa chọn mặc định hợp lý là gì?

**Đáp án:** signal thường đủ vì chỉ một consumer có thể lấy phần tử mới. Nếu thao tác thêm nhiều phần tử hoặc thay đổi trạng thái làm nhiều consumer đủ điều kiện, cân nhắc signal nhiều lần hoặc signalAll.

## 15. Tài liệu đối chiếu

- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): hợp đồng await, signal, signalAll, timeout và interruption.
- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): quan hệ đồng bộ bộ nhớ và hợp đồng khóa.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): tạo condition và cách triển khai lock tái nhập.
- [Java SE 25 API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): ví dụ queue bounded đã triển khai sẵn phối hợp producer-consumer.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): hợp đồng producer-consumer và memory consistency.

**Ghi nhớ:** Một Lock có thể tạo nhiều Condition để chia các luồng chờ theo predicate. Với bounded buffer, producer chờ notFull, consumer chờ notEmpty; mỗi bên signal condition của nhóm còn lại sau khi cập nhật trạng thái. Luôn giữ đúng lock, kiểm tra predicate trong while, và chọn signal/signalAll theo số waiter thực sự có thể tiến triển.
