# Quản lý chủ sở hữu khi xây dựng bộ đồng bộ độc quyền

## 1. Vì sao synchronizer độc quyền cần biết owner?

Một bộ đồng bộ độc quyền (exclusive synchronizer) chỉ cho phép một thread nắm quyền tại một thời điểm. Ngoài trạng thái cho biết quyền đang rảnh hay đang bị giữ, nhiều synchronizer còn cần biết **thread nào đang sở hữu quyền đó**.

AbstractQueuedSynchronizer (AQS) kế thừa AbstractOwnableSynchronizer, lớp cung cấp metadata về exclusive owner thông qua hai phương thức được bảo vệ:

- `setExclusiveOwnerThread(Thread)`: ghi nhận thread đang sở hữu quyền độc quyền.
- `getExclusiveOwnerThread()`: lấy thread được ghi nhận là owner, hoặc null nếu chưa được thiết lập.

Metadata này hỗ trợ lớp con kiểm tra quyền nhả khóa, xác định thread hiện tại có đang giữ synchronizer hay không và triển khai ConditionObject. Nó không thay thế state của AQS. State quyết định việc acquire có thành công hay không; owner ghi nhận thread được phép thực hiện thao tác độc quyền.

Chủ đề này thuộc nền tảng đồng thời từ Java 5 và vẫn có ý nghĩa trong Java hiện đại. Khi dùng ứng dụng thông thường, hãy ưu tiên ReentrantLock và các synchronizer có sẵn. Quản lý owner trực tiếp chỉ cần thiết khi xây dựng primitive đồng bộ chuyên biệt.

Sau bài học, bạn có thể:

- Phân biệt state của AQS với metadata exclusive owner.
- Ghi nhận owner sau khi acquire thành công và xóa owner khi release hoàn toàn.
- Kiểm tra thread gọi unlock có phải owner hay không.
- Quản lý hold count của khóa tái nhập.
- Hiểu vai trò của isHeldExclusively() đối với ConditionObject.
- Tránh dùng owner metadata như một cơ chế đồng bộ độc lập.

## 2. State và owner biểu diễn hai khía cạnh khác nhau

AQS cung cấp state số nguyên cùng các thao tác đọc, ghi và CAS. Lớp con quyết định state có ý nghĩa gì. Với mutex đơn giản, state thường biểu diễn:

| State | Ý nghĩa |
| --- | --- |
| 0 | Khóa chưa được giữ |
| 1 | Khóa đang được giữ |

Owner trả lời câu hỏi khác: thread nào đã lấy quyền độc quyền? Khi khóa đang được giữ, owner thường là một thread cụ thể. Khi khóa được nhả hoàn toàn, owner được đặt về null.

| Thành phần | Vai trò | Câu hỏi được trả lời |
| --- | --- | --- |
| AQS state | Trạng thái đồng bộ hóa, được dùng trong thuật toán acquire/release | Khóa có đang được giữ không? |
| Exclusive owner | Metadata thread sở hữu quyền độc quyền | Thread nào được phép nhả khóa? |
| Wait queue | Các thread đang chờ lấy quyền | Thread nào cần được thử acquire lại? |

Không được suy ra owner chỉ từ một giá trị state nếu lớp con chưa định nghĩa quy tắc đó. Ngược lại, chỉ kiểm tra owner cũng không thay thế được CAS trên state: hai thread có thể cùng quan sát owner là null nếu không có thao tác chuyển state nguyên tử bảo vệ việc acquire.

## 3. Các phương thức quản lý owner trong AQS

Các phương thức liên quan được kế thừa từ AbstractOwnableSynchronizer:

| Phương thức | Phạm vi | Mục đích |
| --- | --- | --- |
| `setExclusiveOwnerThread(Thread)` | protected final | Ghi nhận exclusive owner |
| `getExclusiveOwnerThread()` | protected final | Đọc exclusive owner đã ghi nhận |

Chúng không phải API để code nghiệp vụ bên ngoài tùy ý đọc hoặc sửa owner. Lớp con của AQS dùng chúng để thực hiện chính sách sở hữu của synchronizer.

Một trình tự điển hình khi acquire:

1. Đọc state.
2. Nếu state cho phép lấy quyền, dùng CAS hoặc cơ chế nguyên tử tương đương để giành quyền.
3. Chỉ sau khi giành quyền thành công mới ghi nhận thread hiện tại làm owner.
4. Trả về thành công cho thao tác acquire.

Một trình tự điển hình khi release hoàn toàn:

1. Kiểm tra thread hiện tại có phải owner không.
2. Tính trạng thái sau khi nhả.
3. Nếu quyền được nhả hoàn toàn, xóa owner.
4. Công bố state đã nhả.
5. Trả về true để AQS biết việc release có thể cho waiter tiếp tục.

Với khóa tái nhập, release một phần không xóa owner và không đánh thức waiter như thể khóa đã rảnh.

## 4. Vì sao owner chỉ được ghi sau khi acquire thành công?

Giả sử hai thread A và B cùng thử lấy một mutex đang rảnh. Nếu cả hai chỉ ghi owner mà không giành state bằng thao tác nguyên tử, cả hai có thể cùng nghĩ mình đã lấy được quyền.

Mẫu sai về ý tưởng:

```java
// Không dùng cách này để acquire độc quyền.
if (getExclusiveOwnerThread() == null) {
    setExclusiveOwnerThread(Thread.currentThread());
}
```

Kiểm tra owner và ghi owner là hai thao tác riêng. Không có CAS trên state nên chúng không tạo thành một lần acquire nguyên tử.

Mẫu đúng là dùng state làm cơ chế giành quyền:

```java
if (compareAndSetState(0, 1)) {
    setExclusiveOwnerThread(Thread.currentThread());
    return true;
}
return false;
```

Chỉ thread thắng CAS mới được ghi nhận là owner. Thread thua CAS phải chờ hoặc trả về thất bại theo API mà synchronizer cung cấp.

Trong khoảng ngắn giữa CAS thành công và lúc ghi owner, state đã thể hiện khóa đang bị giữ. Thread khác không thể acquire bằng cách CAS từ 0 sang 1. Vì vậy, state vẫn là căn cứ cho quyền độc quyền; owner là thông tin bổ sung để kiểm tra danh tính thread.

## 5. Ví dụ mutex không tái nhập

Ví dụ sau xây dựng một mutex độc quyền không tái nhập. Thread đã giữ khóa gọi lock() lần nữa sẽ không được acquire lại; nếu dùng lock() lặp lại trên cùng thread, nó sẽ chờ chính khóa của mình. Vì vậy, API này chỉ minh họa ownership cơ bản và không nên dùng thay ReentrantLock.

```java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

public final class OwnedMutex {
    private final Sync sync = new Sync();

    public void lock() {
        sync.acquire(1);
    }

    public boolean tryLock() {
        return sync.tryAcquireOnce();
    }

    public void unlock() {
        sync.release(1);
    }

    public boolean isLocked() {
        return sync.isLocked();
    }

    public boolean isHeldByCurrentThread() {
        return sync.isHeldByCurrentThread();
    }

    private static final class Sync
            extends AbstractQueuedSynchronizer {

        protected boolean tryAcquire(int acquires) {
            if (acquires != 1) {
                throw new IllegalArgumentException("acquires must be 1");
            }

            if (compareAndSetState(0, 1)) {
                setExclusiveOwnerThread(Thread.currentThread());
                return true;
            }
            return false;
        }

        protected boolean tryRelease(int releases) {
            if (releases != 1) {
                throw new IllegalArgumentException("releases must be 1");
            }
            if (getState() == 0
                    || getExclusiveOwnerThread() != Thread.currentThread()) {
                throw new IllegalMonitorStateException(
                        "Current thread does not own the mutex");
            }

            setExclusiveOwnerThread(null);
            setState(0);
            return true;
        }

        protected boolean isHeldExclusively() {
            return getState() == 1
                    && getExclusiveOwnerThread() == Thread.currentThread();
        }

        boolean tryAcquireOnce() {
            return tryAcquire(1);
        }

        boolean isLocked() {
            return getState() != 0;
        }

        boolean isHeldByCurrentThread() {
            return isHeldExclusively();
        }
    }
}
```

Ở đây:

- compareAndSetState(0, 1) chọn đúng một thread giành được mutex.
- setExclusiveOwnerThread() chỉ được gọi sau khi CAS thành công.
- tryRelease() từ chối nhả khóa nếu state đang rảnh hoặc caller không phải owner.
- Owner được xóa trước khi state chuyển về 0, sau đó AQS có thể đánh thức waiter để chúng thử acquire.
- isHeldExclusively() mô tả chính xác thread hiện tại có đang sở hữu mutex hay không.

tryRelease() trả true vì mutex chỉ có một mức giữ và mỗi lần release hợp lệ đưa state từ 1 về 0. AQS dùng kết quả này để thực hiện phần điều phối waiter.

## 6. Khóa tái nhập: owner giữ nguyên qua nhiều lần acquire

Với khóa tái nhập, cùng một thread được phép acquire lại khóa mà nó đang sở hữu. State thường biểu diễn số lần giữ khóa (hold count), thay vì chỉ 0 hoặc 1:

| State | Ý nghĩa |
| --- | --- |
| 0 | Không có owner |
| 1 | Owner đã acquire một lần |
| 2 | Cùng owner đã acquire hai lần |
| n | Owner hiện tại có n lần giữ chưa release |

Khi owner hiện tại acquire thêm:

- State tăng lên.
- Owner không đổi.
- Không cần đưa thread vào wait queue.

Khi owner release:

- State giảm theo số lần release.
- Nếu state vẫn lớn hơn 0, owner tiếp tục sở hữu khóa.
- Chỉ khi state về 0, owner mới được xóa và waiter mới có thể giành quyền.

### 6.1. Hook acquire cho khóa tái nhập

Mẫu rút gọn:

```java
protected boolean tryAcquire(int acquires) {
    if (acquires <= 0) {
        throw new IllegalArgumentException("acquires must be positive");
    }

    Thread current = Thread.currentThread();
    int state = getState();

    if (state == 0) {
        if (compareAndSetState(0, acquires)) {
            setExclusiveOwnerThread(current);
            return true;
        }
        return false;
    }

    if (current == getExclusiveOwnerThread()) {
        int nextState = state + acquires;
        if (nextState < 0) {
            throw new Error("Maximum hold count exceeded");
        }
        setState(nextState);
        return true;
    }

    return false;
}
```

Đoạn này thể hiện hai trường hợp:

1. State bằng 0: thread phải thắng CAS trước khi trở thành owner.
2. State khác 0: chỉ owner hiện tại được tăng hold count.

Thread khác không thể tăng hold count của owner. Nó trả về false để cơ chế acquire của AQS xếp hàng và chờ.

### 6.2. Hook release cho khóa tái nhập

```java
protected boolean tryRelease(int releases) {
    if (releases <= 0) {
        throw new IllegalArgumentException("releases must be positive");
    }
    if (getExclusiveOwnerThread() != Thread.currentThread()) {
        throw new IllegalMonitorStateException();
    }

    int nextState = getState() - releases;
    if (nextState < 0) {
        throw new IllegalMonitorStateException(
                "Release count exceeds hold count");
    }

    boolean fullyReleased = nextState == 0;
    if (fullyReleased) {
        setExclusiveOwnerThread(null);
    }
    setState(nextState);
    return fullyReleased;
}
```

Giá trị trả về rất quan trọng:

- false: khóa vẫn còn hold; chưa thể cho waiter khác acquire.
- true: khóa đã được nhả hoàn toàn; AQS có thể đánh thức waiter.

Owner chỉ được xóa khi hold count về 0. Nếu xóa owner ở lần release đầu tiên trong khi state vẫn còn lớn hơn 0, metadata sẽ không còn phản ánh thread đang giữ khóa.

## 7. Owner và ConditionObject

AQS cung cấp ConditionObject cho synchronizer độc quyền. Khi thread gọi await() trên condition, synchronizer phải nhả hoàn toàn quyền độc quyền để thread khác có thể thay đổi predicate. Khi được báo hiệu, thread chờ lấy lại quyền trước khi await() trả về.

ConditionObject dựa vào hook isHeldExclusively() để kiểm tra caller có đang sở hữu synchronizer hay không. Nó dùng quy tắc release/acquire của AQS để nhả và khôi phục trạng thái giữ khóa.

Một khóa tái nhập cần hỗ trợ đúng hold count khi chờ:

1. Thread có hold count là 2 gọi await().
2. Condition nhả toàn bộ hai lần giữ để thread khác có thể lấy khóa.
3. Sau khi được signal, thread chờ acquire lại với hold count đã lưu.
4. await() chỉ trả về sau khi thread đã lấy lại khóa.

Ví dụ cách dùng ở phía API:

```java
lock.lock();
try {
    while (!ready) {
        readyCondition.await();
    }
    useReadyResource();
} finally {
    lock.unlock();
}
```

Phần triển khai synchronizer phải bảo đảm:

- isHeldExclusively() trả true chỉ khi thread hiện tại sở hữu khóa.
- tryRelease() có thể nhả toàn bộ hold count được truyền vào bởi quá trình chờ.
- tryAcquire() có thể khôi phục số lần giữ đã lưu.
- Caller gọi signal() hoặc signalAll() khi đang giữ đúng synchronizer.

Không tự tạo ConditionObject nếu synchronizer chưa có semantics exclusive ownership và release/reacquire chính xác.

## 8. Owner metadata không thay thế state hoặc memory ordering

Owner thread được lưu để hỗ trợ chính sách sở hữu. Nó không phải cơ chế giành khóa nguyên tử và cũng không nên được dùng như một cờ đồng bộ độc lập.

Các nguyên tắc quan trọng:

- Dùng state và CAS để quyết định thread nào giành được quyền.
- Chỉ cập nhật owner sau khi acquire thành công.
- Chỉ xóa owner khi quyền được release hoàn toàn.
- Dùng cùng quy tắc state/owner trong mọi đường acquire và release.
- Dựa vào hợp đồng memory consistency của synchronizer công khai để công bố dữ liệu được bảo vệ.

Với Lock, thao tác unlock thành công có quan hệ happens-before với lần lock thành công tiếp theo trên cùng lock. Bảo đảm này đến từ hợp đồng của Lock và implementation đồng bộ, không phải vì một thread khác đọc được trường owner.

Các phương thức owner là protected và phục vụ lớp con. Không dùng chúng làm API quan sát trạng thái chính xác từ code bên ngoài. Một giá trị owner đọc được chỉ là metadata tại thời điểm đọc; trạng thái khóa phải được đánh giá theo API công khai và quy tắc đồng bộ tương ứng.

## 9. Exclusive owner và shared synchronizer

Owner thread có ý nghĩa tự nhiên với synchronizer độc quyền: tại một thời điểm chỉ có một thread được phép giữ quyền. Ví dụ:

- Mutex.
- ReentrantLock.
- Write lock của ReentrantReadWriteLock.

Shared synchronizer có thể cho nhiều thread acquire đồng thời. Ví dụ semaphore cấp permit cho nhiều thread. Một permit không nhất thiết gắn với thread đã acquire; thread khác có thể release permit theo hợp đồng của Semaphore. Vì vậy, không thể mô hình hóa toàn bộ shared ownership bằng một exclusive owner duy nhất.

Khi xây dựng shared synchronizer, hãy thiết kế state để biểu diễn số lượng quyền hoặc giới hạn chia sẻ. Không dùng setExclusiveOwnerThread() như thể nó là danh sách các reader.

## 10. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Ghi owner trước khi giành state | Nhiều thread có thể cùng nghĩ mình sở hữu khóa | CAS state trước, ghi owner sau khi thành công |
| Chỉ kiểm tra owner để acquire | Kiểm tra và ghi owner không nguyên tử | Dùng state cùng CAS hoặc cơ chế nguyên tử |
| Cho thread khác gọi release | Phá quyền sở hữu và invariant của khóa | Kiểm tra current thread với owner |
| Xóa owner ở release chưa hoàn toàn | Metadata sai trong khi state vẫn đang bị giữ | Chỉ xóa owner khi state về 0 |
| Trả true khi release tái nhập một phần | AQS có thể đánh thức waiter quá sớm | Chỉ trả true khi quyền được nhả hoàn toàn |
| Không kiểm tra hold count âm | State có thể đi vào miền không hợp lệ | Kiểm tra số release không vượt số lần giữ |
| Quên isHeldExclusively() | ConditionObject không thể xác minh ownership đúng | Cài đặt hook dựa trên owner và state |
| Dùng owner metadata cho shared mode | Một owner không thể đại diện nhiều reader/permit holder | Mã hóa số quyền chia sẻ trong state |
| Coi owner field là cơ chế visibility | Có thể đọc metadata không đúng thời điểm hoặc bỏ qua đồng bộ | Dựa vào acquire/release và memory contract |

## 11. Bài tập tự kiểm tra

1. Phân biệt vai trò của getState() và getExclusiveOwnerThread() trong một mutex.
2. Vì sao phải dùng compareAndSetState(0, 1) trước khi ghi owner?
3. Nếu thread A đang sở hữu mutex, thread B gọi unlock(), synchronizer nên phản ứng thế nào?
4. Với khóa tái nhập, state bằng 3 biểu diễn điều gì? Sau một lần release, owner có bị xóa không?
5. Vì sao tryRelease() chỉ trả true khi hold count về 0?
6. Mô tả cách ConditionObject.await() nhả và lấy lại toàn bộ hold count.
7. isHeldExclusively() được dùng để bảo vệ những thao tác nào của condition?
8. Vì sao owner metadata không thể thay thế CAS trên state?
9. Tại sao semaphore không nên dùng một exclusive owner để biểu diễn các thread đang giữ permit?
10. Một synchronizer cho phép thread khác release permit. Quy tắc ownership của nó khác mutex ở điểm nào?

## 12. Nguyên tắc áp dụng trong Java hiện đại

- Xem exclusive owner là metadata hỗ trợ kiểm tra quyền sở hữu, còn state là nền tảng của thuật toán acquire/release.
- Chỉ ghi owner sau khi thread đã giành state thành công.
- Kiểm tra owner trước khi release quyền độc quyền.
- Với khóa tái nhập, giữ owner cho tới khi hold count về 0.
- Trả true từ tryRelease() chỉ khi synchronizer đã được nhả hoàn toàn.
- Cài đặt isHeldExclusively() chính xác nếu synchronizer hỗ trợ ConditionObject.
- Không dùng owner metadata để thay thế CAS, lock hoặc memory ordering.
- Không áp dụng exclusive owner cho shared synchronizer có nhiều permit holder.
- Trong ứng dụng thông thường, ưu tiên ReentrantLock, Semaphore và synchronizer chuẩn của JDK thay vì tự xây dựng AQS.

## Tài liệu tham khảo

- [Java SE 25 API – AbstractOwnableSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractOwnableSynchronizer.html) — metadata về thread sở hữu quyền độc quyền.
- [Java SE 25 API – AbstractQueuedSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html) — state, acquire/release, ownership hook và ConditionObject.
- [Java SE 25 API – ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html) — ví dụ synchronizer độc quyền tái nhập được JDK cung cấp.
- [Java SE 25 API – Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html) — hợp đồng chờ và báo hiệu gắn với lock.
- [Java SE 25 API – Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html) — shared synchronizer dựa trên permit.
