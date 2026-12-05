# CyclicBarrier và điểm hội tụ có thể tái sử dụng

## 1. CyclicBarrier dùng để làm gì?

Trong một số thuật toán song song, nhiều worker thực hiện phần công việc độc lập rồi cần dừng tại cùng một điểm để chờ các worker còn lại. Chỉ khi tất cả đã hoàn thành pha hiện tại, chúng mới được tiếp tục pha kế tiếp. Điểm đồng bộ đó thường được gọi là *barrier* (điểm hội tụ).

`CyclicBarrier` trong package `java.util.concurrent` cung cấp cơ chế này. Một số lượng party cố định cùng gọi `await()`. Mỗi party được giữ lại cho tới khi đủ số lần đến điểm hội tụ. Khi party cuối cùng đến, barrier được mở và các party tiếp tục. Sau khi một generation hoàn tất, barrier tự chuyển sang generation tiếp theo và có thể được sử dụng lại.

`CyclicBarrier` có từ Java 5 và vẫn là API chuẩn hiện nay. Nó phù hợp với thuật toán lặp theo pha, mô phỏng, xử lý ma trận, tính toán song song và các tác vụ cần mọi worker hoàn thành một bước trước khi bắt đầu bước kế tiếp.

Sau bài học, bạn có thể:

- Tạo barrier với số party cố định và dùng lại qua nhiều generation.
- Phân biệt `CyclicBarrier` với `CountDownLatch`.
- Dùng barrier action để tổng hợp kết quả tại điểm hội tụ.
- Hiểu arrival index và memory consistency effect.
- Xử lý timeout, interrupt và trạng thái broken.
- Thiết kế vòng lặp nhiều pha mà không để một worker bỏ qua barrier.

## 2. Cách barrier hoạt động

Giả sử có ba worker A, B và C. Mỗi worker thực hiện một phần việc rồi gọi `await()`:

```text
Pha 1:
Worker A: làm việc ---- await() ------------------- tiếp tục
Worker B: làm việc ----------- await() ------------ tiếp tục
Worker C: làm việc ---------------- await() ------- tiếp tục
                                      |
                         party cuối cùng đến
                                      |
                         barrier mở generation 1

Pha 2:
Worker A: làm việc ---- await() ------------------- tiếp tục
Worker B: làm việc ----------- await() ------------ tiếp tục
Worker C: làm việc ---------------- await() ------- tiếp tục
                                      |
                         barrier mở generation 2
```

Mỗi lần tất cả party đến barrier được gọi là một *generation*. Khi generation hiện tại mở thành công, barrier tự chuẩn bị cho generation tiếp theo. Vì vậy, trong vòng lặp, mỗi worker thường gọi `await()` đúng một lần cho mỗi pha.

Barrier không thực hiện công việc thay cho worker và cũng không phân phối task. Nó chỉ đồng bộ các party tại điểm hội tụ. Các worker vẫn phải được khởi chạy và quản lý bởi `Thread`, `ExecutorService` hoặc cơ chế thực thi khác.

### 2.1. Số party phải phù hợp với số worker tham gia

Khởi tạo barrier với số party là số lần đến cần thiết để mở một generation:

```java
import java.util.concurrent.CyclicBarrier;

int workerCount = 3;
CyclicBarrier barrier = new CyclicBarrier(workerCount);
```

Trong thiết kế thông thường, mỗi worker là một party và gọi `await()` một lần trong mỗi generation. `CyclicBarrier` không đăng ký danh tính thread; nó đếm số party đến. Ứng dụng phải bảo đảm đúng số worker tham gia giao thức.

Nếu một party không bao giờ đến, các party còn lại sẽ chờ. Không cấu hình barrier với số party lớn hơn số task có thể thực thi đồng thời trong pool: nếu mọi worker đang chạy đều chờ ở barrier trong khi các task còn lại chưa được scheduler chạy, hệ thống có thể deadlock. Với mô hình một task cho mỗi party, kích thước pool phải đủ để các party cùng có cơ hội chạy.

## 3. Tạo và sử dụng CyclicBarrier

Hai constructor chính:

```java
new CyclicBarrier(int parties)
new CyclicBarrier(int parties, Runnable barrierAction)
```

- `parties`: số party phải gọi `await()` để mở barrier.
- `barrierAction`: hành động tùy chọn được chạy một lần khi party cuối cùng đến, trước khi các party được giải phóng.

`parties` phải lớn hơn 0; giá trị không hợp lệ sẽ gây `IllegalArgumentException`.

Ví dụ tối giản với ba thread:

```java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;

public class BasicBarrierDemo {
    public static void main(String[] args) {
        final CyclicBarrier barrier = new CyclicBarrier(3);

        for (int i = 0; i < 3; i++) {
            final int workerId = i;
            new Thread(new Runnable() {
                public void run() {
                    doWork(workerId);
                    try {
                        int arrivalIndex = barrier.await();
                        System.out.println("Worker " + workerId
                                + " passed barrier, index=" + arrivalIndex);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    } catch (BrokenBarrierException ex) {
                        System.err.println("Barrier was broken");
                    }
                }
            }).start();
        }
    }

    private static void doWork(int workerId) {
        System.out.println("Worker " + workerId + " finished its phase");
    }
}
```

Mỗi worker in thông báo hoàn tất phần việc rồi chờ tại barrier. Chỉ khi đủ ba party đến, các lời gọi `await()` mới có thể trả về thành công.

`await()` có thể ném `InterruptedException` hoặc `BrokenBarrierException`. Code phải xác định chính sách dừng khi một party bị interrupt hoặc generation bị phá vỡ; không nên bỏ qua exception rồi tiếp tục vòng lặp như thể barrier vẫn bình thường.

## 4. Barrier có thể tái sử dụng qua nhiều generation

Điểm khác biệt quan trọng của `CyclicBarrier` là sau khi một generation hoàn tất, barrier tự động trở về trạng thái sẵn sàng cho lần hội tụ tiếp theo. Không cần gọi `reset()` sau mỗi pha bình thường.

Ví dụ, mỗi worker thực hiện bốn vòng:

```java
for (int round = 1; round <= 4; round++) {
    calculateRound(round);
    barrier.await();
    continueNextRound(round);
}
```

Ở mỗi vòng, tất cả party phải đi tới cùng một barrier. Khi generation mở, mỗi worker tiếp tục và có thể bắt đầu vòng kế tiếp. Nếu một worker thoát vòng lặp sớm hoặc bỏ qua `await()` ở một nhánh điều kiện, các worker khác có thể bị kẹt tại generation đó.

### 4.1. Mỗi generation phải có cùng giao thức tham gia

Một barrier được tạo với số party cố định. Với mỗi generation, cần bảo đảm:

- Tất cả party dự kiến đều đến barrier.
- Mỗi party chỉ đến một lần trong generation đó.
- Các party cùng hiểu generation hiện tại đại diện cho pha công việc nào.
- Không có nhánh lỗi âm thầm bỏ qua barrier trong khi các party khác vẫn chờ.

Nếu số participant thay đổi theo từng pha, `CyclicBarrier` có thể không phải lựa chọn phù hợp; API `Phaser` được giới thiệu ở phiên bản Java sau cung cấp đăng ký/hủy đăng ký party linh hoạt hơn.

## 5. Barrier action: công việc chạy khi party cuối cùng đến

Constructor thứ hai cho phép cung cấp một `Runnable` làm barrier action. Action được thực thi bởi party cuối cùng đến barrier, trước khi các party đang chờ được giải phóng.

Ứng dụng có thể dùng action để:

- Tổng hợp kết quả do các worker tạo ra trong pha vừa kết thúc.
- Tính dữ liệu chung cho pha tiếp theo.
- Ghi nhận trạng thái hoàn tất của một vòng mô phỏng.
- Cập nhật một snapshot kết quả trước khi tất cả worker tiếp tục.

Ví dụ:

```java
import java.util.concurrent.CyclicBarrier;

public class BarrierActionDemo {
    public static void main(String[] args) {
        final int[] partialResults = new int[3];

        Runnable combine = new Runnable() {
            public void run() {
                int total = 0;
                for (int value : partialResults) {
                    total += value;
                }
                System.out.println("Combined result: " + total);
            }
        };

        final CyclicBarrier barrier = new CyclicBarrier(3, combine);

        // Mỗi worker ghi vào một ô riêng trước khi gọi await().
        // Barrier action đọc các ô sau khi cả ba worker đã đến.
    }
}
```

Barrier action được chạy đúng một lần cho mỗi generation mở thành công. Không có bảo đảm party cụ thể nào luôn là party cuối cùng; thread thực thi action phụ thuộc thứ tự đến.

Giữ barrier action ngắn và không chặn. Không gọi `await()` trên chính barrier từ barrier action: action đang chạy như một phần của việc mở generation, việc chờ lại cùng barrier có thể làm các party không bao giờ được giải phóng. Cũng nên tránh gọi code bên ngoài có thể chờ ngược vào một worker đang cần barrier.

Nếu barrier action ném unchecked exception, generation bị đánh dấu broken. Party cuối cùng nhận exception từ action; các party khác đang chờ nhận `BrokenBarrierException`.

## 6. Arrival index

`await()` trả về một số nguyên biểu diễn thứ tự đến của party trong generation:

- Party đến đầu tiên nhận chỉ số `parties - 1`.
- Party đến cuối cùng nhận chỉ số `0`.

Chỉ số này có thể dùng để chọn một party làm việc phụ sau khi barrier mở:

```java
int arrivalIndex = barrier.await();
if (arrivalIndex == 0) {
    // Party cuối cùng đến có thể thực hiện một công việc tiếp theo.
}
```

Nếu công việc phải xảy ra trước khi các party khác tiếp tục, hãy đặt nó trong barrier action. Nếu thực hiện sau khi `await()` trả về, party khác cũng có thể đã bắt đầu chạy tiếp; không được coi arrival index là một cơ chế giữ các party còn lại lại.

## 7. Ví dụ tổng hợp: nhiều worker tính toán theo pha

Ví dụ sau dùng một pool có đúng số worker bằng số party. Mỗi worker tính một phần kết quả cho từng vòng, sau đó hội tụ. Barrier action tổng hợp các phần kết quả đã được ghi. Barrier được dùng lại qua nhiều vòng.

```java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ParallelPhasesDemo {
    public static void main(String[] args) {
        final int workerCount = 3;
        final int rounds = 4;
        final int[] partialResults = new int[workerCount];

        Runnable combine = new Runnable() {
            public void run() {
                int total = 0;
                for (int value : partialResults) {
                    total += value;
                }
                System.out.println("Phase completed; total=" + total);
            }
        };

        final CyclicBarrier barrier =
                new CyclicBarrier(workerCount, combine);
        ExecutorService pool = Executors.newFixedThreadPool(workerCount);

        for (int i = 0; i < workerCount; i++) {
            final int workerId = i;
            pool.execute(new Runnable() {
                public void run() {
                    for (int round = 1; round <= rounds; round++) {
                        partialResults[workerId] =
                                calculate(workerId, round);

                        try {
                            int arrivalIndex =
                                    barrier.await(30, TimeUnit.SECONDS);
                            System.out.println("Worker " + workerId
                                    + " passed round " + round
                                    + ", arrivalIndex=" + arrivalIndex);
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            return;
                        } catch (BrokenBarrierException ex) {
                            System.err.println("Barrier broken for worker "
                                    + workerId);
                            return;
                        } catch (TimeoutException ex) {
                            System.err.println("Worker " + workerId
                                    + " timed out at round " + round);
                            return;
                        }
                    }
                }
            });
        }

        pool.shutdown();
        try {
            if (!pool.awaitTermination(2, TimeUnit.MINUTES)) {
                pool.shutdownNow();
                if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                    System.err.println("Worker pool did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private static int calculate(int workerId, int round) {
        return (workerId + 1) * round;
    }
}
```

Trong ví dụ:

1. Mỗi worker ghi kết quả vào một phần tử riêng của `partialResults`.
2. Mỗi worker gọi timed `await()` và chờ các worker khác.
3. Khi party cuối cùng đến, `combine` đọc các phần tử và tính tổng.
4. Barrier mở, các worker tiếp tục vòng kế tiếp.
5. Quá trình lặp lại cho đến khi đủ bốn generation.

Mảng `partialResults` được dùng chung nhưng mỗi worker chỉ ghi vào ô riêng trong một pha. Các thao tác ghi trước `await()` xảy ra trước barrier action theo memory consistency effect của `CyclicBarrier`. Barrier action chạy trước khi các worker tiếp tục sau `await()`. Vì thế action có thể đọc kết quả của tất cả worker trong pha tương ứng mà không cần thêm một lock chỉ để công bố các phần tử mảng trong ví dụ này.

Thứ tự các dòng log sau `await()` không cố định. Barrier chỉ bảo đảm các party đã hội tụ và barrier action đã hoàn tất trước khi chúng tiếp tục; nó không sắp xếp thứ tự thực thi sau barrier.

Timeout 30 giây ở ví dụ là giới hạn minh họa. Ứng dụng thực tế cần chọn timeout theo thời gian xử lý dự kiến và chính sách phục hồi. Nếu một worker lỗi trước khi đến barrier, timeout giúp các worker còn lại không phải chờ vô hạn.

## 8. Timeout và trạng thái broken

`await()` không có timeout có thể chờ vô hạn nếu thiếu party. Overload có timeout:

```java
int arrivalIndex = barrier.await(5, TimeUnit.SECONDS);
```

Nếu thời hạn hết trước khi đủ party đến:

- Party hết hạn nhận `TimeoutException`.
- Generation hiện tại bị đánh dấu broken.
- Các party khác đang chờ ở generation đó nhận `BrokenBarrierException`.
- Các lời gọi `await()` tiếp theo cũng nhận `BrokenBarrierException` cho đến khi barrier được reset.

Timeout không tự tạo lại worker đã chết và cũng không tự xử lý công việc dang dở. Nó chỉ giúp phát hiện generation không thể hội tụ trong thời hạn.

### 8.1. Một party thất bại trước khi gọi await

Nếu một worker ném exception hoặc return trước khi gọi `await()`, bản thân việc worker kết thúc không tự động phá barrier. Các party khác có thể vẫn chờ cho tới khi:

- Một party khác bị interrupt khi chờ.
- Một party hết timeout.
- Ứng dụng gọi `reset()`.

Vì vậy, nếu worker có thể thất bại trước barrier, cần có timeout hoặc cơ chế giám sát và hủy các party liên quan. Không để exception bị nuốt rồi tiếp tục chờ vô hạn.

## 9. Interrupt và BrokenBarrierException

`await()` là thao tác interruptible. Nếu một party bị interrupt khi đang chờ:

- Party đó nhận `InterruptedException`.
- Generation hiện tại bị phá vỡ.
- Các party khác đang chờ nhận `BrokenBarrierException`.

Điều này ngăn các worker khác tiếp tục như thể mọi party đã hoàn thành pha. Khi bắt `InterruptedException` trong worker, thường cần khôi phục cờ interrupt rồi thoát:

```java
try {
    barrier.await();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
} catch (BrokenBarrierException ex) {
    return;
}
```

Không nên chỉ bắt `BrokenBarrierException` rồi gọi `await()` lại trên cùng barrier đang broken. Trước khi dùng lại, ứng dụng cần phối hợp phục hồi generation hoặc tạo barrier mới theo trạng thái của các worker.

## 10. reset(), isBroken() và thông tin chẩn đoán

Một số phương thức quản lý trạng thái:

| Phương thức | Ý nghĩa |
| --- | --- |
| `reset()` | Phá generation hiện tại nếu cần và đưa barrier về trạng thái sẵn sàng cho generation mới |
| `isBroken()` | Cho biết generation hiện tại đang ở trạng thái broken |
| `getParties()` | Trả số party cấu hình ban đầu |
| `getNumberWaiting()` | Trả số party hiện đang chờ tại barrier |

`reset()` không phải cách khôi phục an toàn cho mọi thuật toán. Nếu party vẫn đang chờ, chúng sẽ được giải phóng bằng `BrokenBarrierException`; các worker cần biết generation cũ đã bị hủy và cùng bắt đầu giao thức mới. Nếu chỉ một thread tự ý reset trong khi các thread khác vẫn đang làm việc, ứng dụng có thể tạo ra các pha không đồng bộ về mặt nghiệp vụ.

`isBroken()` và `getNumberWaiting()` hữu ích cho log, metric hoặc chẩn đoán. Không dùng kết quả `getNumberWaiting()` để quyết định correctness vì số waiter có thể thay đổi ngay sau khi đọc.

## 11. Memory consistency của CyclicBarrier

`CyclicBarrier` quy định quan hệ bộ nhớ giữa các party trong cùng generation:

1. Các hành động của một thread trước khi gọi `await()` xảy ra trước barrier action.
2. Các hành động trong barrier action xảy ra trước các hành động sau khi `await()` trả về thành công ở các thread khác.

Quan hệ này giúp barrier vừa là điểm đồng bộ điều khiển vừa là điểm công bố dữ liệu giữa các pha. Worker có thể ghi phần kết quả của mình trước `await()`, barrier action tổng hợp chúng, rồi mọi worker đọc kết quả tổng hợp sau khi barrier mở.

Bảo đảm này chỉ áp dụng cho các thao tác nằm đúng trước/sau điểm đồng bộ. Nếu một thread tiếp tục sửa dữ liệu sau khi đã qua barrier trong lúc thread khác đọc, cần đồng bộ bổ sung. Barrier cũng không làm object mutable trở thành immutable.

## 12. So sánh CyclicBarrier với CountDownLatch

Hai API đều hỗ trợ phối hợp giữa các thread nhưng mô hình sử dụng khác nhau:

| Tiêu chí | `CyclicBarrier` | `CountDownLatch` |
| --- | --- | --- |
| Mục đích | Nhiều party hội tụ trước khi cùng tiếp tục | Một hoặc nhiều thread chờ một bộ đếm về 0 |
| Tái sử dụng | Có, qua nhiều generation | Không; sau khi về 0 không thể tăng lại |
| Ai làm giảm bộ đếm? | Party đến bằng cách gọi `await()` | Thread bất kỳ gọi `countDown()` |
| Thread báo hiệu có phải chờ không? | Có; party gọi `await()` chờ barrier mở | Không; `countDown()` trả về ngay |
| Số participant | Cố định khi tạo barrier | Count khởi tạo cố định, nhưng các thread gọi countDown có thể khác nhau |
| Hành động khi đủ điều kiện | Có thể chạy barrier action | Không có barrier action tích hợp |
| Tình huống điển hình | Nhiều worker lặp theo các pha | Main thread chờ các tác vụ hoàn tất một lần |

Ví dụ, dùng `CountDownLatch` khi main thread chờ năm tác vụ độc lập hoàn tất một lần. Dùng `CyclicBarrier` khi năm worker cần hoàn thành pha 1, cùng hội tụ, rồi tiếp tục pha 2 và lặp lại.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Cấu hình nhiều party hơn số worker có thể chạy đồng thời | Các worker chiếm hết pool rồi chờ, party còn lại không được chạy | Bảo đảm pool có đủ worker cho các party hoặc tổ chức lịch chạy khác |
| Một worker bỏ qua `await()` trong một pha | Các worker khác chờ mãi hoặc timeout | Bảo đảm mọi party đi qua cùng barrier trong mỗi generation |
| Dùng `await()` không timeout khi worker có thể lỗi | Các worker khác có thể chờ vô hạn | Chọn timeout và chính sách hủy/khôi phục |
| Nghĩ worker ném exception trước `await()` tự phá barrier | Các party khác vẫn có thể chờ | Báo lỗi, interrupt party liên quan hoặc dùng timeout |
| Dùng `reset()` như thao tác thông thường sau mỗi pha | Có thể phá generation đang hoạt động | Để barrier tự chuyển generation khi hội tụ thành công |
| Gọi `await()` từ barrier action | Có thể chờ chính generation chưa được mở | Không chờ lại trên cùng barrier trong action |
| Barrier action chạy quá lâu | Tất cả party bị giữ lại lâu hơn | Giữ action ngắn hoặc chuyển xử lý nặng sang pha khác |
| Cho rằng arrival index 0 chạy trước mọi worker khác | Các party khác cũng được giải phóng sau action | Dùng barrier action nếu công việc phải xong trước khi mở barrier |
| Bắt exception rồi tiếp tục như barrier bình thường | Các worker có thể lệch generation | Dừng hoặc phối hợp reset/tạo barrier mới |
| Dùng `getNumberWaiting()` làm điều kiện đồng bộ | Kết quả có thể lỗi thời ngay sau khi đọc | Dùng chính `await()` để đồng bộ |

## 14. Khi nào nên dùng CyclicBarrier?

`CyclicBarrier` phù hợp khi số worker ổn định và công việc có các pha lặp lại:

- Mô phỏng nhiều tác nhân qua từng bước thời gian.
- Tính toán song song, mỗi worker xử lý một vùng dữ liệu rồi hội tụ để tổng hợp.
- Pipeline theo vòng, trong đó mỗi giai đoạn cần kết quả của tất cả worker ở giai đoạn trước.
- Kiểm thử đồng thời, cần cho nhiều thread bắt đầu một bước sau khi tất cả đã sẵn sàng.

Không dùng barrier chỉ để chờ một task hoàn tất một lần; `Future.get()` hoặc `CountDownLatch` thường diễn đạt mục đích rõ hơn. Nếu số party cần đăng ký hoặc rời đi động qua từng pha, cân nhắc `Phaser` (API được bổ sung sau Java 5) thay vì cố điều chỉnh số party của `CyclicBarrier`.

## 15. Bài tập tự kiểm tra

1. Tạo `CyclicBarrier(4)` và bốn worker. Mô tả điều gì xảy ra khi ba worker đã gọi `await()` nhưng worker cuối chưa đến.
2. Cho mỗi worker chạy ba vòng và gọi `await()` ở cuối mỗi vòng. Có cần gọi `reset()` giữa các vòng không? Giải thích generation.
3. Viết barrier action tính tổng kết quả của bốn worker. Dữ liệu được ghi trước `await()` có thể được action nhìn thấy nhờ quan hệ nào?
4. `await()` trả về arrival index. Party cuối cùng nhận giá trị nào và vì sao không nên dùng nó thay barrier action cho công việc phải hoàn tất trước khi các party khác tiếp tục?
5. Một party hết timeout. Party đó và các party còn lại nhận exception nào?
6. Một worker bị interrupt khi đang chờ. Mô tả trạng thái barrier và phản ứng của các waiter khác.
7. Một worker ném exception trước khi gọi `await()`. Vì sao các worker còn lại có thể vẫn chờ?
8. Giải thích vì sao pool có hai thread không phù hợp với ba task cùng phải chờ ở `CyclicBarrier(3)` nếu hai task đầu đã chiếm hết worker.
9. So sánh `CyclicBarrier` với `CountDownLatch` trong bài toán chờ các task khởi tạo service hoàn tất một lần.
10. Khi participant thay đổi theo từng generation, vì sao `Phaser` có thể phù hợp hơn?

## 16. Nguyên tắc áp dụng trong Java hiện đại

- Dùng `CyclicBarrier` khi một nhóm party cố định cần hội tụ ở cuối mỗi pha và tiếp tục qua nhiều pha.
- Bảo đảm tất cả party đi qua barrier đúng một lần trong mỗi generation.
- Cấu hình executor đủ khả năng chạy đồng thời các party cần hội tụ.
- Dùng barrier action cho công việc ngắn cần hoàn tất trước khi các party tiếp tục.
- Chọn timeout nếu worker có thể thất bại hoặc không đến barrier.
- Xử lý `InterruptedException`, `TimeoutException` và `BrokenBarrierException` như các nhánh điều khiển thực sự.
- Chỉ gọi `reset()` khi các party đã phối hợp chuyển sang generation mới.
- Dùng memory consistency effect để công bố kết quả giữa các pha, nhưng vẫn đồng bộ các thay đổi diễn ra ngoài điểm barrier.
- Chọn `CountDownLatch` cho sự kiện chờ một lần; cân nhắc `Phaser` khi số party thay đổi động.

## Tài liệu tham khảo

- [Java SE 25 API – CyclicBarrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CyclicBarrier.html) — constructor, await, barrier action, generation, reset và memory consistency effect.
- [Java SE 25 API – CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html) — phối hợp chờ một lần giữa các thread.
- [Java SE 25 API – ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) — quản lý thực thi và vòng đời worker pool.
- [Java SE 25 API – Phaser](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Phaser.html) — đồng bộ nhiều pha với khả năng đăng ký/hủy đăng ký party động.
