# Vai trò của AbstractQueuedSynchronizer trong công cụ đồng bộ

## 1. AQS là gì?

`AbstractQueuedSynchronizer` (AQS) là framework nền trong package `java.util.concurrent.locks` để xây dựng các công cụ đồng bộ dựa trên trạng thái chia sẻ và hàng đợi các luồng đang chờ. AQS được giới thiệu từ Java 5 và vẫn là nền tảng của nhiều synchronizer trong Java hiện đại.

Thay vì tự viết toàn bộ cơ chế tranh chấp, xếp hàng, chặn và đánh thức thread, lớp đồng bộ tùy chỉnh kế thừa AQS rồi định nghĩa quy tắc cấp và nhả quyền truy cập. AQS cung cấp khung thực thi các thao tác acquire/release và phối hợp những thread không thể lấy quyền ngay lập tức.

Các công cụ chuẩn như `ReentrantLock`, `Semaphore` và `CountDownLatch` dựa trên AQS. `ReentrantReadWriteLock` cũng dùng AQS để quản lý quyền đọc/ghi. Điều này giúp AQS trở thành một phần quan trọng của kiến trúc đồng thời trong JDK.

Trong ứng dụng thông thường, nên dùng trực tiếp các abstraction cấp cao như `Lock`, `Semaphore`, `CountDownLatch` hoặc `BlockingQueue`. Kế thừa AQS phù hợp hơn với người xây dựng thư viện hoặc primitive đồng bộ chuyên biệt, khi các abstraction có sẵn không đáp ứng được semantics cần thiết.

Sau bài học, bạn có thể:

- Giải thích vai trò của AQS trong framework đồng bộ của Java.
- Hiểu state, acquire/release và hàng đợi chờ.
- Phân biệt chế độ độc quyền (exclusive) với chế độ chia sẻ (shared).
- Mô tả cách AQS phối hợp với `LockSupport.park()` và `unpark()`.
- Nhận biết vị trí của `ConditionObject` trong synchronizer độc quyền.
- Đọc một synchronizer dựa trên AQS ở mức thiết kế mà không phụ thuộc chi tiết triển khai của từng phiên bản JDK.

## 2. AQS đứng ở đâu trong kiến trúc đồng bộ?

Một synchronizer thường cần giải quyết các việc:

1. Lưu trạng thái hiện tại, ví dụ khóa đang rảnh hay đang bị giữ, số permit còn lại hoặc số lượt hoàn tất còn thiếu.
2. Quyết định thread hiện tại có được lấy quyền hay không.
3. Nếu chưa được, đưa thread vào hàng đợi chờ.
4. Khi trạng thái thay đổi, quyết định có thể đánh thức thread đang chờ hay không.
5. Bảo đảm các thay đổi trạng thái được công bố đúng thứ tự giữa các thread.

AQS cung cấp cơ chế chung cho các bước xếp hàng và phối hợp acquire/release. Lớp con định nghĩa ý nghĩa của state và quy tắc thành công/thất bại khi lấy hoặc nhả quyền.

```text
        API công khai của synchronizer
      Lock / Semaphore / CountDownLatch
                    |
                    v
       Lớp đồng bộ cụ thể trong JDK
       định nghĩa state và chính sách
                    |
                    v
       AbstractQueuedSynchronizer
       acquire / release / wait queue
                    |
                    v
          LockSupport.park/unpark
       chặn và đánh thức thread
```

Sơ đồ thể hiện quan hệ kiến trúc ở mức khái niệm. Không phải mọi synchronizer trong JDK đều phải dùng AQS; một số cấu trúc dùng cơ chế riêng phù hợp với semantics của chúng.

## 3. State: trạng thái mà synchronizer quản lý

AQS cung cấp một trường trạng thái số nguyên thông qua các phương thức được bảo vệ:

- `getState()`: đọc state hiện tại.
- `setState(int)`: ghi state.
- `compareAndSetState(expected, update)`: cập nhật state nếu nó vẫn bằng giá trị kỳ vọng.

Lớp con quyết định state biểu diễn điều gì. Một số mô hình thường gặp:

| Synchronizer | Ý nghĩa state ở mức khái niệm |
| --- | --- |
| Mutex độc quyền | 0 là chưa bị giữ, 1 là đang bị giữ |
| Khóa tái nhập | Số lần thread sở hữu khóa đã lấy khóa |
| Semaphore | Số permit còn có thể cấp |
| CountDownLatch | Số lượt hoàn tất còn phải chờ |
| Read/write lock | Trạng thái tổng hợp quyền đọc và quyền ghi |

Đây là các ý nghĩa khái niệm. Cách mã hóa state cụ thể là quyết định của lớp con và có thể khác nhau giữa các implementation.

State của AQS được thiết kế cho truy cập đồng thời. Lớp con thường dùng CAS để chuyển trạng thái mà không tạo một khoảng trống giữa kiểm tra và cập nhật. Không nên truy cập hoặc thay đổi state bằng cách bỏ qua các phương thức đồng bộ mà AQS cung cấp.

### 3.1. State không tự định nghĩa toàn bộ semantics

Một giá trị state chỉ có ý nghĩa khi đi cùng quy tắc sở hữu và chuyển trạng thái. Ví dụ, state bằng 1 có thể có nghĩa một mutex đang bị giữ. Nhưng lớp con còn phải xác định:

- Thread nào được phép nhả mutex?
- Có cho phép cùng thread lấy lại khóa không?
- Thread khác phải chờ hay thao tác lấy trả về thất bại ngay?
- Khi state trở về 0, waiter nào có thể tiếp tục?

AQS không tự suy luận các quy tắc nghiệp vụ này. Lớp con phải định nghĩa chúng nhất quán.

## 4. Acquire và release là hai nửa của giao thức

Ở chế độ độc quyền, AQS cung cấp các thao tác acquire/release như:

- `acquire(int)`: lấy quyền không interruptible; nếu chưa lấy được thì thread được xếp hàng và chờ.
- `acquireInterruptibly(int)`: lấy quyền nhưng cho phép hủy việc chờ bằng interrupt.
- `tryAcquireNanos(int, long)`: thử lấy quyền trong một khoảng thời gian.
- `release(int)`: nhả quyền; nếu trạng thái sau khi nhả có thể cho waiter tiến triển, AQS phối hợp đánh thức waiter.

Lớp con cài đặt các hook:

- `tryAcquire(int)`: thử lấy quyền độc quyền.
- `tryRelease(int)`: thử nhả quyền độc quyền.

Các phương thức acquire/release của AQS điều phối thuật toán chung; hook của lớp con quyết định trạng thái có cho phép thao tác hay không.

Luồng xử lý khái niệm:

```text
Thread gọi acquire
       |
       v
Lớp con thử tryAcquire
       |
  +----+----+
  |         |
thành công  thất bại
  |         |
tiếp tục    vào hàng đợi chờ
            |
            v
        park thread
            |
     có tín hiệu / interrupt
            |
            v
       thử lấy lại quyền
```

Khi một thread gọi release, lớp con thay đổi state theo quy tắc của synchronizer. Nếu việc nhả quyền cho phép waiter tiến triển, AQS đánh thức thread phù hợp để nó thử acquire lại. Được đánh thức không đồng nghĩa chắc chắn lấy được quyền; thread vẫn phải kiểm tra trạng thái.

## 5. Exclusive mode và shared mode

AQS hỗ trợ hai kiểu acquire:

**Exclusive mode**: một thread lấy quyền tại một thời điểm. Đây là mô hình phù hợp với mutex hoặc write lock.

**Shared mode**: nhiều thread có thể cùng lấy quyền nếu trạng thái cho phép. Đây là mô hình phù hợp với semaphore hoặc read lock.

Lớp con định nghĩa các hook tương ứng:

| Chế độ | Hook lấy quyền | Hook nhả quyền |
| --- | --- | --- |
| Exclusive | `tryAcquire(int)` | `tryRelease(int)` |
| Shared | `tryAcquireShared(int)` | `tryReleaseShared(int)` |

Trong shared mode, `tryAcquireShared(int)` có quy ước kết quả:

- Giá trị âm: không lấy được quyền.
- Giá trị bằng 0: lấy được quyền, nhưng không báo hiệu rằng một shared acquire tiếp theo chắc chắn có thể thành công.
- Giá trị dương: lấy được quyền và có thể còn cho phép shared acquire khác.

Giá trị trả về giúp AQS xác định liệu việc tiếp tục đánh thức các waiter shared kế tiếp có thể hữu ích hay không. `tryReleaseShared(int)` trả về boolean để cho biết việc nhả quyền có thể cho phép waiter tiến triển.

Không nên hiểu shared mode là “không có giới hạn”. Ví dụ semaphore vẫn giới hạn số permit; nhiều thread chỉ được vào đồng thời khi số permit còn đủ.

## 6. Hàng đợi chờ và vai trò của AQS

Khi một thread không lấy được quyền ngay, AQS có thể đưa nó vào hàng đợi đồng bộ để chờ. Khi trạng thái thay đổi, waiter được đánh thức và thử acquire lại.

Hàng đợi giúp tránh việc mỗi thread liên tục kiểm tra trạng thái trong một vòng lặp bận (busy waiting). Thay vì đốt CPU để polling, thread có thể được park cho tới khi có lý do để chạy tiếp.

Một số điểm cần hiểu:

- Hàng đợi lưu các thread đang chờ acquire, không phải hàng đợi công việc nghiệp vụ.
- Thread được đánh thức phải thử acquire lại; trạng thái có thể đã bị thread khác lấy trước.
- Có thể có cạnh tranh sau khi unpark; không phải mọi waiter đều được chạy ngay.
- AQS hỗ trợ chính sách FIFO ở cấu trúc hàng đợi, nhưng điều đó không tự buộc mọi synchronizer phải cấp quyền theo thứ tự FIFO.

Ví dụ, `ReentrantLock` có chế độ fair và non-fair. Chế độ fair cân nhắc các thread đã chờ trước đó; chế độ non-fair có thể cho thread mới đến lấy khóa trước waiter cũ trong một số tình huống. Chính sách công bằng là quyết định của synchronizer, không phải hệ quả tự động chỉ vì AQS có hàng đợi.

### 6.1. Queue đồng bộ không phải queue dữ liệu

Không dùng AQS như một `BlockingQueue` để lưu task hoặc message. Queue nội bộ của AQS phục vụ điều phối thread đang chờ lấy quyền đồng bộ. Nếu cần truyền công việc giữa producer và consumer, dùng `BlockingQueue` hoặc abstraction phù hợp.

## 7. Quan hệ với LockSupport

`LockSupport` cung cấp hai primitive mức thấp:

- `park()`: chặn thread hiện tại cho tới khi có lý do để tiếp tục.
- `unpark(thread)`: cấp permit cho thread được chỉ định để một lần park có thể trở về.

AQS dùng cơ chế park/unpark để đưa thread chờ vào trạng thái ngủ và đánh thức chúng khi cần thử acquire lại. Nhờ đó, AQS không cần tự xây dựng cơ chế chặn thread ở mức thấp.

Một số đặc điểm quan trọng của LockSupport:

- Permit có tính chất tích lũy tối đa một đơn vị; nhiều lần `unpark(thread)` trước khi thread park không tạo thành nhiều permit.
- Gọi `unpark(thread)` trước `park()` có thể làm lần park tiếp theo trở về ngay nhờ permit đã được cấp.
- `park()` có thể trở về do interrupt hoặc spurious return, không chỉ do unpark.
- `park()` không xóa cờ interrupt; code phải tự kiểm tra và xử lý trạng thái interrupt.
- Sau khi được unpark, thread vẫn phải kiểm tra predicate hoặc thử acquire lại; không được giả định điều kiện nghiệp vụ chắc chắn đã đúng.

Do đó, code dùng LockSupport trực tiếp thường phải đặt park trong vòng lặp kiểm tra điều kiện. AQS đóng gói phần điều phối phức tạp hơn để lớp con tập trung vào quy tắc đồng bộ.

## 8. ConditionObject và hàng đợi chờ theo điều kiện

AQS cung cấp `ConditionObject` cho synchronizer độc quyền muốn hỗ trợ `Condition`. Nó cho phép thread đang giữ quyền độc quyền chờ một predicate, nhường quyền trong lúc chờ và lấy lại quyền trước khi tiếp tục.

Một lớp đồng bộ có thể cung cấp condition cho các nhóm waiter có mục tiêu khác nhau. Ví dụ, một lock bảo vệ bounded buffer có thể có:

- `notEmpty`: consumer chờ khi buffer rỗng.
- `notFull`: producer chờ khi buffer đầy.

`ConditionObject` liên kết với synchronizer AQS. Các thao tác `await()`, `signal()` và `signalAll()` phải tuân thủ quy tắc sở hữu của synchronizer. Predicate vẫn phải được kiểm tra trong vòng `while`, vì một waiter được đánh thức không đồng nghĩa điều kiện vẫn đúng khi nó lấy lại quyền.

Không phải mọi synchronizer AQS đều cung cấp condition. Condition phù hợp với chế độ độc quyền; shared synchronizer như semaphore không tự có ngữ nghĩa condition kiểu lock.

## 9. Ví dụ tối giản: mutex độc quyền dựa trên AQS

Ví dụ dưới đây minh họa cách lớp con định nghĩa state và hook `tryAcquire/tryRelease`. Nó là mutex không tái nhập, chỉ có một thread sở hữu tại một thời điểm.

```java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

public final class SimpleMutex {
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
                throw new IllegalMonitorStateException();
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
    }
}
```

Trong ví dụ:

1. State bằng 0 nghĩa mutex đang rảnh; state bằng 1 nghĩa mutex đang bị giữ.
2. `tryAcquire(1)` dùng CAS để chuyển 0 thành 1. Chỉ một thread có thể thành công.
3. Thread lấy được quyền được ghi nhận là exclusive owner.
4. `tryRelease(1)` chỉ cho owner hiện tại nhả khóa, rồi chuyển state về 0.
5. `acquire(1)` và `release(1)` của AQS đảm nhiệm phần điều phối waiter khi lấy/nhả quyền.

Đây là ví dụ học thuật để thấy ranh giới giữa cơ chế chung của AQS và chính sách do lớp con định nghĩa. Nó không thay thế `ReentrantLock`: ví dụ không tái nhập, không có condition, không có chế độ fair và chưa xây dựng đầy đủ các API của `Lock`. Trong ứng dụng thực tế, hãy ưu tiên synchronizer chuẩn của JDK.

## 10. Ví dụ khái niệm về shared mode

`Semaphore` là ví dụ điển hình của shared acquisition. Nếu semaphore có ba permit, tối đa ba lần acquire có thể thành công đồng thời; lần acquire tiếp theo phải chờ cho đến khi có permit được release.

Ở mức AQS, một shared synchronizer định nghĩa:

```java
protected int tryAcquireShared(int acquires) {
    // Đọc số permit hiện tại.
    // Nếu không đủ permit, trả giá trị âm.
    // Nếu đủ, CAS giảm số permit và trả 0 hoặc số dương
    // theo việc còn có thể cấp shared access tiếp hay không.
}

protected boolean tryReleaseShared(int releases) {
    // Tăng số permit bằng thao tác nguyên tử.
    // Trả true nếu việc release có thể cho waiter tiến triển.
}
```

Đây là pseudocode mô tả hợp đồng, không phải implementation hoàn chỉnh. Trong thực tế, phải xử lý tràn số, giá trị releases không hợp lệ, retry khi CAS thất bại và invariant của semaphore. Nếu cần semaphore, hãy dùng `java.util.concurrent.Semaphore` thay vì tự viết lại.

## 11. Memory consistency và acquire/release

AQS được thiết kế để hỗ trợ đồng bộ hóa giữa các thread. Khi một thread nhả synchronizer và một thread khác lấy thành công cùng synchronizer, các thao tác trước khi nhả có thể được công bố cho các thao tác sau khi lấy theo hợp đồng memory consistency của abstraction cụ thể.

Ví dụ, với `Lock`, thao tác unlock thành công có quan hệ đồng bộ hóa với lần lock thành công tiếp theo trên cùng lock. Với `Semaphore`, thao tác release có quan hệ happens-before với acquire thành công tiếp theo theo hợp đồng API.

Điểm cần phân biệt:

- AQS cung cấp nền tảng để triển khai acquire/release.
- Lớp đồng bộ cụ thể định nghĩa ý nghĩa và quy tắc chuyển trạng thái.
- Người dùng nên dựa vào hợp đồng của `Lock`, `Semaphore` hoặc synchronizer công khai đang sử dụng, không dựa vào chi tiết field/queue nội bộ của AQS.

Không xem `park()` hoặc `unpark()` riêng lẻ như một transaction bảo vệ dữ liệu nghiệp vụ. Dùng primitive cấp cao có semantics đồng bộ được đặc tả rõ ràng.

## 12. Những công cụ JDK dựa trên AQS

| Công cụ | Mô hình đồng bộ | Vai trò AQS ở mức khái niệm |
| --- | --- | --- |
| `ReentrantLock` | Exclusive, tái nhập | Quản lý quyền sở hữu, số lần giữ và waiter |
| `Semaphore` | Shared, số permit giới hạn | Quản lý số permit có thể cấp |
| `CountDownLatch` | Shared theo ngưỡng hoàn tất | Chặn waiter cho tới khi count về 0 |
| `ReentrantReadWriteLock` | Read shared, write exclusive | Quản lý phối hợp reader và writer |

Các lớp trên là API ứng dụng nên ưu tiên. AQS là nền tảng mở rộng ở mức thấp hơn; không cần biết chi tiết AQS để dùng đúng các lớp này.

Không nên khẳng định mọi công cụ đồng bộ trong JDK đều dùng AQS. Ví dụ `CyclicBarrier` dùng lock/condition trong implementation truyền thống, còn các cấu trúc khác có thể dùng thuật toán riêng. Hãy xem tài liệu API công khai là hợp đồng; implementation có thể thay đổi giữa các bản JDK.

## 13. Khi nào nên kế thừa AQS?

Chỉ cân nhắc AQS khi đang xây dựng một synchronizer có semantics rõ ràng mà các abstraction chuẩn không đáp ứng. Trước khi kế thừa, cần xác định:

- State biểu diễn điều gì và miền giá trị hợp lệ là gì?
- Ai được phép acquire và release?
- Synchronizer là exclusive hay shared?
- Có hỗ trợ reentrancy không?
- Có cần interruptible acquire hoặc timed acquire không?
- Có cần condition wait set không?
- Fairness có phải một yêu cầu nghiệp vụ không?
- Invariant nào phải luôn đúng khi nhiều thread cùng thao tác?

Nếu chưa thể trả lời các câu hỏi này, chưa nên tự xây dựng synchronizer. Một lỗi nhỏ trong `tryAcquire`, `tryRelease` hoặc memory ordering có thể gây deadlock, starvation, mất cập nhật hoặc vi phạm quyền sở hữu.

## 14. Những lỗi thường gặp

| Lỗi hoặc giả định | Cách hiểu đúng |
| --- | --- |
| AQS là hàng đợi lưu task | Queue của AQS lưu waiter đang chờ quyền đồng bộ |
| Chỉ cần khai báo state là đủ | Phải định nghĩa chính xác hook acquire/release và invariant |
| AQS tự cấp khóa FIFO trong mọi trường hợp | Chính sách fair/non-fair phụ thuộc synchronizer cụ thể |
| Thread được unpark chắc chắn lấy được khóa | Nó phải thử acquire lại; thread khác có thể thắng |
| Shared mode không có giới hạn | Synchronizer vẫn có thể giới hạn số shared permit |
| `park()` chỉ trở về sau `unpark()` | Có thể trở về do interrupt hoặc spurious return |
| Một lần `unpark()` tạo nhiều permit | Permit của LockSupport chỉ tích lũy tối đa một đơn vị |
| Dùng AQS trực tiếp luôn tốt hơn Lock | AQS là framework mức thấp; API chuẩn thường an toàn và dễ bảo trì hơn |
| Chi tiết queue nội bộ là hợp đồng ổn định | Chỉ dựa vào API công khai và đặc tả của JDK |

## 15. Bài tập tự kiểm tra

1. Giải thích vì sao AQS tách state và hook `tryAcquire/tryRelease` khỏi cơ chế xếp hàng waiter.
2. Với mutex độc quyền, state 0 và 1 biểu diễn điều gì? CAS giúp tránh lỗi nào khi hai thread cùng acquire?
3. Phân biệt exclusive mode với shared mode. Cho ví dụ một synchronizer phù hợp cho mỗi mode.
4. `tryAcquireShared()` trả số âm, 0 và số dương có ý nghĩa gì?
5. Vì sao waiter được unpark vẫn phải thử acquire lại?
6. Một AQS-based synchronizer dùng fair policy. Điều gì trong lớp con quyết định có cho thread mới đến vượt waiter cũ hay không?
7. Mô tả vai trò của `LockSupport.park()` và `unpark()` trong cơ chế chờ mức thấp.
8. Vì sao code gọi `park()` trực tiếp phải kiểm tra predicate trong vòng lặp?
9. `ConditionObject` liên hệ với synchronizer độc quyền như thế nào? Vì sao shared synchronizer không tự có semantics condition tương tự?
10. Khi nào nên dùng `Semaphore` có sẵn thay vì tự kế thừa AQS?

## 16. Nguyên tắc áp dụng trong Java hiện đại

- Hiểu AQS như framework nền để xây dựng synchronizer, không phải queue công việc.
- Dùng các abstraction JDK như `ReentrantLock`, `Semaphore`, `CountDownLatch` và `ReentrantReadWriteLock` trong ứng dụng thông thường.
- Chỉ kế thừa AQS khi cần một primitive đồng bộ chuyên biệt và đã định nghĩa rõ state, ownership, fairness cùng các invariant.
- Phân biệt exclusive acquisition với shared acquisition.
- Coi kết quả acquire là điểm quyết định quyền truy cập; unpark chỉ đánh thức để thử lại.
- Khi dùng `LockSupport` trực tiếp, luôn kiểm tra predicate và xử lý interrupt/spurious return.
- Không dựa vào chi tiết implementation nội bộ của AQS giữa các phiên bản JDK.
- Dùng memory consistency contract của API đồng bộ công khai để thiết kế visibility giữa các thread.

## Tài liệu tham khảo

- [Java SE 25 API – AbstractQueuedSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html) — state, acquire/release, exclusive/shared mode và ConditionObject.
- [Java SE 25 API – LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html) — park/unpark và permit của thread.
- [Java SE 25 API – ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html) — lock độc quyền tái nhập.
- [Java SE 25 API – Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html) — đồng bộ bằng permit chia sẻ.
- [Java SE 25 API – CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html) — đồng bộ theo bộ đếm hoàn tất.
- [Java SE 25 API – ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html) — phối hợp quyền đọc chia sẻ và quyền ghi độc quyền.
