# BrokenBarrierException, ngắt luồng và hết hạn chờ

`CyclicBarrier` phối hợp một nhóm thread theo từng phase: mỗi thread hoàn tất phần việc của mình rồi gọi `await()`, và cả nhóm chỉ đi tiếp khi đủ số party đã đến barrier. Nếu một party bị interrupt, hết thời hạn chờ hoặc barrier action thất bại, phase hiện tại không thể hoàn tất bình thường. Barrier chuyển sang trạng thái **broken**; thread gây ra sự cố nhận exception tương ứng, còn các thread đang chờ khác nhận `BrokenBarrierException`.

Hiểu đúng ba kết quả `InterruptedException`, `TimeoutException` và `BrokenBarrierException` giúp tránh việc một nhóm worker tiếp tục xử lý như thể mọi dữ liệu của phase đã sẵn sàng. Bài thuộc chương **Phối hợp tác vụ** của module `JAVA_VERSION_JAVA5`, tập trung vào `CyclicBarrier` và các API phối hợp thread vẫn còn dùng trong Java hiện đại.

## 1. `CyclicBarrier` phối hợp một phase như thế nào?

Một barrier được tạo với số party cố định. Mỗi party phải gọi `await()` một lần trong phase hiện tại. Khi party cuối cùng đến, barrier được mở và các thread đang chờ được tiếp tục.

```java
int parties = 3;
CyclicBarrier barrier = new CyclicBarrier(parties);
```

Mô hình:

```text
Phase N

Worker A ---- hoàn tất phần A ---- await() --+
Worker B ---- hoàn tất phần B ---- await() --+--> đủ 3 party
Worker C ---- hoàn tất phần C ---- await() --+        |
                                                      v
                                                mở barrier
                                                      |
                                                      v
Phase N + 1: cả nhóm tiếp tục
```

`CyclicBarrier` có thể tái sử dụng cho phase tiếp theo. Sau khi một generation được mở thành công, barrier trở về trạng thái sẵn sàng cho nhóm gọi `await()` tiếp theo.

## 2. Ba loại kết quả khi chờ barrier

Hai overload thường dùng:

```java
int await() throws InterruptedException, BrokenBarrierException;

int await(long timeout, TimeUnit unit)
    throws InterruptedException, BrokenBarrierException, TimeoutException;
```

| Kết quả | Ý nghĩa |
| --- | --- |
| Trả về bình thường | Đủ party đến và barrier mở thành công |
| `InterruptedException` | Thread hiện tại bị interrupt trong lúc chờ |
| `TimeoutException` | Thread hiện tại hết thời hạn chờ trước khi barrier mở |
| `BrokenBarrierException` | Barrier đã bị phá vỡ bởi sự cố ở phase hiện tại hoặc đã ở trạng thái broken từ trước |

`BrokenBarrierException` không có nghĩa nhất thiết thread hiện tại bị interrupt hoặc chính nó hết timeout. Một party khác có thể đã gây ra sự cố khiến toàn bộ phase bị hủy.

## 3. Barrier chuyển sang trạng thái broken khi nào?

Với `CyclicBarrier`, các tình huống chính làm barrier bị broken gồm:

1. Một thread đang chờ bị interrupt.
2. Một thread chờ có timeout và hết thời hạn trước khi barrier mở.
3. Barrier action ném exception hoặc error khi party cuối cùng đến.
4. Một thread gọi `reset()` trong khi các party khác đang chờ; các waiter của generation cũ được giải phóng với `BrokenBarrierException`.

Khi barrier đã broken, những thread khác gọi `await()` trong generation đó cũng nhận `BrokenBarrierException`. Không thể coi một vài thread đã trở về bình thường là đủ để tiếp tục phase nếu phase đã bị phá vỡ.

## 4. Thread bị interrupt khi đang chờ

Nếu một thread đang ở trong `await()` và bị interrupt:

- Thread đó nhận `InterruptedException`.
- Cờ interrupt của thread bị xóa khi exception được ném.
- Barrier chuyển sang trạng thái broken.
- Các party khác đang chờ barrier nhận `BrokenBarrierException`.

Ví dụ:

```java
try {
    barrier.await();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
} catch (BrokenBarrierException e) {
    handleAbortedPhase(e);
    return;
}
```

Trong ví dụ, thread không thể tiếp tục phase sau khi bị interrupt. Nó khôi phục cờ interrupt trước khi kết thúc vì đã bắt exception và không truyền nó tiếp cho caller.

Nếu phương thức hiện tại có thể khai báo `throws InterruptedException`, thường nên truyền exception lên để tầng quản lý vòng đời quyết định dừng hoặc hủy các task liên quan. Không bắt rồi bỏ qua interrupt và tiếp tục gọi `await()` như không có gì xảy ra.

## 5. Phân biệt `InterruptedException` và `BrokenBarrierException`

Hai exception thể hiện hai góc nhìn khác nhau:

| Thread nhận exception | Exception | Diễn giải |
| --- | --- | --- |
| Party bị interrupt khi đang chờ | `InterruptedException` | Chính thread này nhận tín hiệu hủy trong lúc chờ |
| Party khác đang chờ | `BrokenBarrierException` | Barrier bị phá vỡ do party khác bị interrupt |
| Party hết timeout | `TimeoutException` | Chính thread này đã hết ngân sách chờ |
| Party khác đang chờ | `BrokenBarrierException` | Barrier bị phá vỡ do party khác timeout |
| Party chờ ở barrier đã broken | `BrokenBarrierException` | Generation hiện tại không thể mở bình thường |

Không nên chỉ bắt `BrokenBarrierException` rồi tự động retry `await()` trên cùng barrier. Nếu barrier vẫn broken, lần chờ tiếp theo cũng thất bại. Trước khi thử lại, cần có quyết định phục hồi ở cấp phase hoặc tạo/reset barrier đúng thời điểm.

## 6. Hết thời hạn chờ với `await(timeout, unit)`

Khi dùng overload timed, mỗi party có thể đặt ngân sách chờ:

```java
try {
    barrier.await(2, TimeUnit.SECONDS);
} catch (TimeoutException e) {
    handlePhaseTimeout();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
} catch (BrokenBarrierException e) {
    handleAbortedPhase(e);
}
```

Nếu thread hết thời hạn khi vẫn đang chờ, nó nhận `TimeoutException` và barrier bị broken. Các thread còn chờ khác nhận `BrokenBarrierException`.

Timeout của `await(timeout, unit)` chỉ giới hạn thời gian chờ tại barrier. Nó không bao gồm thời gian thread thực hiện phần tính toán trước khi gọi `await()`, và cũng không giới hạn thời gian xử lý phase sau khi barrier mở.

Nếu yêu cầu là toàn bộ phase phải hoàn tất trước một deadline, cần tính deadline chung ở cấp phase và phân bổ ngân sách thời gian cho từng bước. Không cộng timeout mới không giới hạn ở mỗi lần retry.

## 7. Ví dụ ba worker có timeout

Ví dụ sau dùng ba task cùng tính toán một phần dữ liệu rồi chờ tại barrier:

```java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class BarrierPhase {
    public static void main(String[] args) {
        int parties = 3;
        CyclicBarrier barrier = new CyclicBarrier(parties);
        ExecutorService pool = Executors.newFixedThreadPool(parties);

        for (int i = 0; i < parties; i++) {
            final int workerId = i;
            pool.submit(() -> {
                try {
                    preparePartition(workerId);
                    int arrivalIndex =
                        barrier.await(5, TimeUnit.SECONDS);

                    if (arrivalIndex == 0) {
                        System.out.println("Tất cả partition đã sẵn sàng");
                    }

                    processNextPhase(workerId);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    System.out.println("Worker bị interrupt: " + workerId);
                } catch (TimeoutException e) {
                    System.out.println("Worker timeout: " + workerId);
                } catch (BrokenBarrierException e) {
                    System.out.println("Phase bị hủy: " + workerId);
                } finally {
                    // Cleanup tài nguyên riêng của worker nếu cần.
                }
            });
        }

        pool.shutdown();
    }

    private static void preparePartition(int workerId) {
        // Đọc hoặc tính dữ liệu riêng cho partition.
    }

    private static void processNextPhase(int workerId) {
        // Chỉ chạy sau khi barrier mở thành công.
    }
}
```

Pool có ít nhất `parties` worker để cả ba task có cơ hội chạy đồng thời. Nếu pool nhỏ hơn số party, một số task có thể nằm trong executor queue trong khi các worker đang chạy bị block tại barrier; khi đó barrier không bao giờ nhận đủ party.

Ví dụ minh họa xử lý exception tại từng worker. Ứng dụng thật cần có một nơi tổng hợp kết quả phase và quyết định hủy, retry hoặc báo lỗi cho caller; log riêng lẻ không đủ để xác định toàn bộ phase thành công.

## 8. Arrival index trả về từ `await()`

`await()` trả về một arrival index:

- Party đến đầu tiên nhận index lớn nhất, `parties - 1`.
- Party đến cuối cùng nhận index `0`.

Ví dụ:

```java
int index = barrier.await();
if (index == 0) {
    // Party cuối cùng đến barrier.
}
```

Điều này hữu ích nếu muốn chọn một party thực hiện công việc hậu barrier. Tuy nhiên, nếu công việc đó là một bước phối hợp chung của phase, barrier action thường diễn đạt ý định rõ hơn.

Không nhầm arrival index với thứ tự worker hoàn tất phase sau barrier. Sau khi barrier mở, lịch CPU quyết định thread nào thực sự tiếp tục trước.

## 9. Barrier action và lỗi trong action

Có thể truyền một `Runnable` làm barrier action:

```java
CyclicBarrier barrier = new CyclicBarrier(3, () -> {
    mergePhaseResults();
});
```

Barrier action được thực thi bởi party cuối cùng đến barrier, trước khi các party đang chờ được giải phóng. Đây là vị trí phù hợp cho bước tổng hợp ngắn mà mọi party đều cần chờ.

Nếu barrier action ném exception hoặc error:

- Party đang thực thi action nhận exception/error đó.
- Barrier bị broken.
- Các party còn chờ nhận `BrokenBarrierException`.

Giữ barrier action ngắn, có thể dự đoán và không thực hiện I/O chậm. Nếu action phụ thuộc tài nguyên bên ngoài hoặc có thể thất bại, hãy xác định rõ cách báo lỗi cho toàn bộ phase. Đừng để một action ném lỗi ngoài dự kiến rồi các worker khác tiếp tục dùng dữ liệu chưa được tổng hợp.

## 10. `isBroken()`, `getNumberWaiting()` và `reset()`

Một số method hữu ích để quan sát và quản lý barrier:

| Method | Ý nghĩa |
| --- | --- |
| `isBroken()` | Kiểm tra barrier hiện đang broken hay không |
| `getNumberWaiting()` | Ước lượng số party đang chờ tại barrier |
| `getParties()` | Số party cần cho mỗi generation |
| `reset()` | Đưa barrier về trạng thái ban đầu cho generation mới |

`getNumberWaiting()` chỉ là ảnh chụp tại thời điểm gọi. Số waiter có thể thay đổi ngay sau đó; không dùng giá trị này làm điều kiện đồng bộ hoặc bằng chứng phase chắc chắn sắp mở.

`isBroken()` hữu ích cho chẩn đoán và luồng điều phối phục hồi, nhưng không thay thế việc xử lý exception ở mỗi party. Một thread có thể quan sát trạng thái trước khi thread khác làm barrier broken.

## 11. `reset()` không cứu generation đang chờ

`reset()` đưa barrier về trạng thái ban đầu. Nếu có thread đang chờ ở generation cũ, các thread đó được giải phóng với `BrokenBarrierException`. Những lần `await()` tiếp theo có thể tham gia generation mới.

Ví dụ:

```java
if (barrier.isBroken()) {
    barrier.reset();
}
```

Đoạn này chỉ minh họa thao tác; trong ứng dụng nhiều worker, không nên để từng worker tự ý gọi `reset()` khi phát hiện exception. Nhiều thread có thể cùng reset hoặc reset đúng lúc một nhóm khác đang tham gia barrier.

Một quy trình phục hồi có kiểm soát nên:

1. Đánh dấu phase hiện tại thất bại.
2. Ngừng hoặc hủy các task còn liên quan đến generation cũ.
3. Thu nhận kết quả lỗi và dọn tài nguyên của phase.
4. Chỉ reset hoặc tạo barrier mới khi coordinator xác nhận nhóm cũ đã được xử lý.
5. Khởi chạy lại một generation mới với đủ party.

Nếu vòng đời barrier phức tạp, tạo một `CyclicBarrier` mới cho phase/retry mới thường dễ kiểm soát hơn việc reset một barrier vẫn có worker cũ đang chạy.

## 12. Một party không bao giờ đến barrier

Nếu barrier cần ba party nhưng chỉ hai task được submit, hai task có thể chờ mãi ở `await()` nếu không có timeout:

```text
Barrier cần 3 party

Worker A ---- await() ---- chờ
Worker B ---- await() ---- chờ
Worker C ---- không được submit

Không đủ party => barrier không mở
```

Nguyên nhân thường gặp:

- Một task không được submit do lỗi trước đó.
- Một task kết thúc sớm mà không tham gia barrier.
- Executor không có đủ worker để chạy đồng thời các task.
- Một task bị block ở tài nguyên khác trước khi đến barrier.
- Một nhánh logic gọi `await()` ít lần hơn các nhánh khác.

Giải pháp:

- Bảo đảm số party đúng với số task thực sự tham gia mỗi phase.
- Dùng timeout để tránh chờ vô hạn.
- Khi một task thất bại trước barrier, báo coordinator và hủy phase thay vì để các task còn lại chờ.
- Chọn executor có đủ năng lực chạy đồng thời số party cần thiết.
- Nếu số participant thay đổi theo từng phase, cân nhắc `Phaser`.

## 13. Không được bỏ qua barrier khi một nhánh lỗi

Một lỗi logic phổ biến:

```java
if (prepareSucceeded) {
    barrier.await();
}
```

Nếu chỉ một worker bỏ qua `await()` vì `prepareSucceeded` là false, các worker khác có thể chờ vô hạn. Tất cả party phải có giao thức thống nhất khi một phần việc thất bại.

Một cách tổ chức tốt hơn là để mỗi worker báo kết quả chuẩn bị cho coordinator, và coordinator quyết định phase có đủ điều kiện đi tiếp hay phải hủy. Nếu vẫn dùng barrier, mọi đường lỗi cần kích hoạt cancellation/interrupt hoặc một cơ chế phá phase có kiểm soát để giải phóng các waiter còn lại.

Không gọi `await()` trong `finally` chỉ để “đủ số party”. Nếu phần chuẩn bị thất bại, việc giả vờ đã sẵn sàng có thể làm phase tiếp theo nhận dữ liệu không hợp lệ.

## 14. Chọn giữa `CyclicBarrier`, `CountDownLatch` và `Phaser`

Các công cụ này đều hỗ trợ phối hợp thread nhưng có hợp đồng khác nhau:

| Công cụ | Mô hình | Tái sử dụng | Participant |
| --- | --- | --- | --- |
| `CyclicBarrier` | Các party cùng chờ nhau tại một điểm | Có, theo generation | Số party cố định khi tạo |
| `CountDownLatch` | Một hoặc nhiều thread chờ bộ đếm về 0 | Không; one-shot | Số count cố định khi tạo |
| `Phaser` | Nhiều party phối hợp theo phase | Có | Có thể đăng ký/hủy đăng ký động |

`CountDownLatch.await()` cũng có thể bị interrupt hoặc timeout, nhưng không có trạng thái broken và không ném `BrokenBarrierException`. `Phaser` có các API như `awaitAdvanceInterruptibly()` để chờ phase với interrupt/timeout; mô hình participant linh hoạt hơn.

Chọn `CyclicBarrier` khi một nhóm cố định cần cùng đến một điểm đồng bộ trước khi tiếp tục. Chọn `CountDownLatch` khi một sự kiện một lần cần mở cổng cho các thread khác. Chọn `Phaser` khi số party thay đổi hoặc có nhiều phase với đăng ký/hủy đăng ký participant.

## 15. Kết hợp timeout, interrupt và cancellation

Timeout và interrupt là hai cách khác nhau để kết thúc việc chờ:

- **Timeout:** giới hạn thời gian chờ theo ngân sách đã đặt.
- **Interrupt:** tín hiệu từ bên ngoài yêu cầu thread dừng chờ hoặc hủy công việc.
- **Cancellation:** quyết định ở cấp task/future/executor để không tiếp tục công việc.

Một hệ thống phối hợp phase nên có chính sách thống nhất:

1. Khi một worker timeout, coordinator đánh dấu phase thất bại.
2. Coordinator hủy hoặc interrupt các worker còn lại nếu không thể tiếp tục.
3. Mỗi worker dọn tài nguyên và giữ đúng trạng thái interrupt.
4. Kết quả phase chỉ được publish nếu barrier mở thành công và mọi bước tổng hợp hoàn tất.

Không dùng timeout rất lớn như một cách che giấu participant bị thiếu. Hãy đặt timeout theo SLA của phase và phát metric/log khi timeout xảy ra.

## 16. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Bắt `InterruptedException` rồi bỏ qua | Worker tiếp tục chạy dù đã nhận tín hiệu dừng | Truyền exception hoặc khôi phục cờ interrupt và thoát |
| Coi `BrokenBarrierException` là thread hiện tại bị interrupt | Chẩn đoán sai nguyên nhân | Kiểm tra lỗi của phase và party gây break |
| Retry `await()` ngay trên barrier đang broken | Tiếp tục nhận `BrokenBarrierException` | Phục hồi generation hoặc tạo barrier mới |
| Không đặt timeout khi participant có thể biến mất | Các worker còn lại có thể chờ vô hạn | Dùng timed await và cancellation |
| Executor có ít worker hơn số party | Worker đang chạy chờ barrier, task còn lại không có worker để chạy | Bảo đảm đủ worker hoặc dùng mô hình điều phối khác |
| Barrier action thực hiện I/O chậm | Tất cả party bị giữ tại điểm đồng bộ | Để action ngắn; chuyển I/O sang bước riêng |
| Barrier action ném exception | Barrier broken, các waiter nhận exception | Xác thực dữ liệu trước action và xử lý lỗi cho cả phase |
| Gọi `reset()` từ nhiều worker | Generation cũ/mới khó phối hợp | Chỉ coordinator quản lý reset sau khi dừng generation cũ |
| Một nhánh bỏ qua `await()` | Các party khác không đủ điều kiện mở barrier | Thiết kế giao thức lỗi/cancellation thống nhất |
| Dùng `getNumberWaiting()` để quyết định phase đã đủ party | Snapshot có thể lỗi thời ngay lập tức | Dựa vào kết quả `await()` và hợp đồng barrier |

## 17. Bài thực hành

### Bài 1: Party bị interrupt

Barrier có ba party. Hai worker đã gọi `await()`. Worker thứ ba bị interrupt trong lúc chờ.

**Câu hỏi:** Hai worker còn lại nhận exception gì?

**Đáp án:** Worker bị interrupt nhận `InterruptedException`; barrier bị broken và hai worker còn lại đang chờ nhận `BrokenBarrierException`.

### Bài 2: Party hết timeout

Hai worker gọi `await(1, SECONDS)`, party còn lại chưa đến khi hết thời hạn.

**Đáp án:** Worker hết thời hạn nhận `TimeoutException`; barrier bị broken và waiter còn lại nhận `BrokenBarrierException`.

### Bài 3: Barrier action thất bại

Party cuối cùng đến barrier, nhưng barrier action ném `IllegalStateException`.

**Đáp án:** Party chạy action nhận exception đó; barrier bị broken và các party đang chờ khác nhận `BrokenBarrierException`.

### Bài 4: Pool thiếu worker

Barrier cần bốn party nhưng executor chỉ có hai worker. Hai task đang chạy đều chờ ở barrier; hai task còn lại đang nằm trong queue của executor.

**Đáp án:** Không đủ worker để chạy hai task còn lại, nên barrier không nhận đủ party. Tăng năng lực chạy đồng thời hoặc đổi mô hình phối hợp; đồng thời đặt timeout để tránh chờ vô hạn.

### Bài 5: Chọn công cụ phối hợp

Một pipeline có số worker thay đổi giữa các phase và participant có thể đăng ký/hủy đăng ký.

**Gợi ý:** `Phaser` phù hợp hơn `CyclicBarrier` vì hỗ trợ participant động và nhiều phase.

## 18. Quy tắc áp dụng trong Java hiện đại

1. Dùng `CyclicBarrier` khi một nhóm party cố định phải cùng đến điểm đồng bộ trong mỗi phase.
2. Phân biệt `InterruptedException` của party bị interrupt, `TimeoutException` của party hết hạn và `BrokenBarrierException` của waiter còn lại khi barrier bị phá vỡ.
3. Xem interrupt, timeout và lỗi barrier action là lỗi của generation hiện tại; không tiếp tục phase bằng dữ liệu chưa đồng bộ.
4. Dùng timed `await()` nếu participant có thể không đến; timeout phải phản ánh ngân sách chờ thực tế.
5. Khi bắt `InterruptedException` mà không truyền tiếp, khôi phục cờ interrupt và kết thúc hoặc hủy công việc phù hợp.
6. Giữ barrier action ngắn, không chặn I/O và có chính sách lỗi rõ ràng.
7. Không gọi `reset()` tùy tiện từ worker; coordinator cần quản lý generation cũ và mới.
8. Bảo đảm executor có đủ worker cho số party cần chạy đồng thời.
9. Không dùng `getNumberWaiting()` hoặc `isBroken()` thay cho xử lý exception và giao thức phối hợp.
10. Chọn `CountDownLatch` cho tín hiệu one-shot, `Phaser` cho participant động và `CyclicBarrier` cho nhóm cố định đồng bộ theo phase.

`BrokenBarrierException` là tín hiệu cho biết phase của `CyclicBarrier` đã không thể hoàn tất bình thường. Khi kết hợp đúng timeout, interrupt, cancellation và quy trình phục hồi generation, hệ thống có thể giải phóng worker đang chờ, báo lỗi nhất quán và tránh sử dụng kết quả chưa được tất cả party chuẩn bị.
