# Đồng bộ lịch thực thi bằng latch hoặc barrier

## Mục tiêu học tập

Sau bài học, bạn có thể giải thích vì sao test đồng thời cần điều phối lịch thực thi; phân biệt CountDownLatch và CyclicBarrier; chọn primitive phù hợp để chờ các worker sẵn sàng, mở cổng bắt đầu hoặc đồng bộ nhiều pha; thiết kế test tái hiện race condition mà không phụ thuộc vào sleep; xử lý timeout, interruption và barrier bị phá vỡ; và xác minh kết quả cuối cùng bằng invariant cùng trạng thái có thể quan sát.

## 1. Vì sao cần đồng bộ lịch thực thi trong test đồng thời?

Một lỗi đồng thời (concurrency defect) thường chỉ xuất hiện khi nhiều luồng hoặc tiến trình tương tác theo một thứ tự cụ thể. Nếu test chỉ khởi chạy hai thread rồi chờ kết quả, hệ điều hành có thể lập lịch để thread thứ nhất hoàn tất trước khi thread thứ hai bắt đầu. Test vẫn pass dù hệ thống có race condition.

Ví dụ, tài khoản có số dư 100. Hai request đồng thời muốn rút 80. Quy tắc nghiệp vụ yêu cầu không cho phép số dư âm. Nếu cả hai request cùng đọc số dư 100 trước khi request nào cập nhật, cả hai có thể cùng kết luận số dư đủ. Nếu bước ghi không có kiểm soát nguyên tử, hệ thống có thể chấp nhận cả hai lần rút.

Một test đáng tin cậy cần chủ động tạo ra thứ tự thực thi có liên quan:
1. Cho các worker cùng đi tới một điểm đã xác định.
2. Chờ đến khi tất cả worker cần thiết đều sẵn sàng.
3. Mở cổng hoặc đồng bộ các worker tại một pha.
4. Cho phép chúng tiếp tục để cạnh tranh trên thao tác cần kiểm tra.
5. Thu kết quả và xác minh invariant của hệ thống.

**Latch** và **barrier** là các công cụ đồng bộ giúp điều khiển những điểm này. Chúng cho phép test kiểm soát quan hệ giữa các bước thay vì phỏng đoán thời gian bằng cách chờ một khoảng cố định.

## 2. Lịch thực thi và race condition

Lịch thực thi (execution schedule) là thứ tự các thao tác của nhiều thread hoặc process được xen kẽ trong lúc chạy. Cùng một chương trình có thể tạo ra nhiều lịch thực thi khác nhau.

Ví dụ, hai thao tác rút tiền có các bước:

- Đọc số dư.
- Kiểm tra số dư có đủ không.
- Trừ số dư.
- Ghi kết quả.

Một lịch có thể là:

| Thứ tự | Thread A | Thread B |
|---|---|---|
| 1 | Đọc số dư = 100 | |
| 2 | Kiểm tra 100 đủ 80 | |
| 3 | | Đọc số dư = 100 |
| 4 | | Kiểm tra 100 đủ 80 |
| 5 | Trừ 80 | |
| 6 | | Trừ 80 |

Nếu việc kiểm tra và cập nhật không được bảo vệ bởi transaction, khóa hoặc thao tác nguyên tử, lịch này có thể làm vi phạm invariant.

Một lịch khác có thể chạy tuần tự: A rút 80 trước, sau đó B đọc số dư 20 và bị từ chối. Test chỉ tình cờ gặp lịch tuần tự sẽ không phát hiện lỗi.

### 2.1. Đồng bộ có chủ đích

Test có thể dùng latch hoặc barrier để buộc hai worker cùng đến một điểm trước khi được tiếp tục. Ví dụ:
- Worker A và B cùng báo đã sẵn sàng.
- Test chờ cả hai báo sẵn sàng.
- Test mở cổng để cả hai bắt đầu request.
- Hoặc mỗi worker đọc snapshot rồi chờ tại barrier trước bước cập nhật.

Cách này làm cho một lịch quan trọng có thể tái hiện nhiều lần. Nó không bảo đảm kiểm tra mọi lịch có thể xảy ra; nó tạo ra một tình huống cụ thể để xác minh một rủi ro đã biết.

### 2.2. Không dùng sleep để đồng bộ

Một test kiểu:

~~~java
Thread.sleep(100);
~~~

chỉ làm thread hiện tại tạm dừng trong khoảng thời gian gần đúng. Nó không chứng minh thread khác đã đến điểm cần thiết. Máy nhanh, máy chậm, tải CI hoặc thay đổi runtime đều có thể làm timing khác đi.

Dùng sleep để chờ thường dẫn tới:
- Test chậm vì phải chờ lâu hơn cần thiết.
- Test flaky khi thời gian chờ không đủ.
- Race condition bị bỏ sót vì lịch không được điều khiển.
- Khó xác định worker nào đã tới giai đoạn nào.

Hãy dùng latch hoặc barrier để chờ một điều kiện đồng bộ cụ thể. Timeout vẫn cần thiết, nhưng timeout dùng để phát hiện deadlock hoặc worker không đến được điểm chờ, không phải để đoán khi nào thread khác sẽ sẵn sàng.

## 3. Latch và barrier là gì?

**Latch** là một chốt đồng bộ có bộ đếm. Thread có thể giảm bộ đếm bằng countDown và các thread khác chờ bằng await. Khi bộ đếm về 0, các thread đang chờ được tiếp tục.

**Barrier** là điểm hẹn đồng bộ cho một số lượng participant đã xác định. Mỗi participant gọi await và chờ cho đến khi đủ số participant cùng tới. Khi đủ, tất cả được giải phóng để sang pha tiếp theo.

Hai primitive thường dùng trong Java:
- CountDownLatch: latch một lần (one-shot).
- CyclicBarrier: barrier có thể tái sử dụng theo nhiều vòng (generation).

Chúng đều giúp thiết lập thứ tự tương đối giữa các thao tác. Chúng không tự khóa dữ liệu nghiệp vụ, không thay thế transaction database và không tự bảo đảm kết quả đúng.

## 4. CountDownLatch: chờ sự kiện hoặc mở cổng bắt đầu

CountDownLatch khởi tạo với một số đếm cố định. Mỗi lần gọi countDown, số đếm giảm một đơn vị. Khi về 0, mọi thread đang await được giải phóng; các lần await sau đó cũng trở về ngay.

Đặc điểm:
- Số đếm chỉ giảm, không tăng lại.
- Không thể reset latch để dùng cho vòng tiếp theo.
- Một latch có thể được nhiều thread chờ.
- countDown không chờ các thread khác.
- await có thể chờ vô hạn hoặc chờ với timeout.
- Khi số đếm đã bằng 0, gọi countDown thêm không làm thay đổi trạng thái.

### 4.1. Chờ nhiều worker sẵn sàng

Giả sử test cần hai worker. Mỗi worker giảm latch ready khi đã chuẩn bị xong và trước khi bắt đầu thao tác cạnh tranh. Thread test chờ đến khi cả hai đã sẵn sàng.

### 4.2. Mở cổng bắt đầu đồng thời

Có thể dùng một latch khác có count bằng 1 làm start gate. Worker gọi await trên start gate. Khi test gọi countDown, tất cả worker đang chờ được tiếp tục.

Sơ đồ:

~~~text
Worker A: chuẩn bị -> ready.countDown() -> chờ start
Worker B: chuẩn bị -> ready.countDown() -> chờ start
Test:     chờ ready về 0 -> start.countDown()
Worker A: tiếp tục thực thi
Worker B: tiếp tục thực thi
~~~

Ví dụ Java:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<Result> task = () -> {
    prepareRequest();

    ready.countDown();

    if (!start.await(5, TimeUnit.SECONDS)) {
        throw new TimeoutException("Start gate was not opened");
    }

    return performOperation();
};

Future<Result> first = executor.submit(task);
Future<Result> second = executor.submit(task);

boolean bothReady = ready.await(5, TimeUnit.SECONDS);

// Mở cổng kể cả khi readiness timeout để worker không bị giữ lại.
start.countDown();

if (!bothReady) {
    throw new AssertionError("Workers did not become ready in time");
}

Result firstResult = first.get(5, TimeUnit.SECONDS);
Result secondResult = second.get(5, TimeUnit.SECONDS);
~~~

Đây là mẫu minh họa. Trong test hoàn chỉnh, executor cần có ít nhất hai thread để cả hai worker có thể chạy tới latch ready. Cần shutdown executor trong finally và dùng timeout cho Future.get để test không treo vô hạn.

### 4.3. Latch phù hợp với tình huống nào?

CountDownLatch hữu ích khi:
- Thread test chờ một nhóm worker khởi động xong.
- Một worker cần chờ tín hiệu bắt đầu.
- Test chờ một số callback hoàn thành.
- Nhiều tác vụ cần hoàn tất trước khi assertion.
- Một luồng điều phối cần chờ các bước chuẩn bị độc lập.

Không dùng cùng một CountDownLatch cho nhiều vòng kiểm thử cần reset. Tạo latch mới cho mỗi lần chạy hoặc mỗi test case.

## 5. CyclicBarrier: đồng bộ nhiều participant tại một điểm hẹn

CyclicBarrier được khởi tạo với số participant cố định. Mỗi participant gọi await. Khi đủ số participant tới barrier, tất cả được giải phóng và có thể chuyển sang pha tiếp theo.

Đặc điểm:
- Có số lượng party cố định.
- Có thể dùng lại cho nhiều pha đồng bộ.
- Có thể khai báo barrier action chạy khi participant cuối cùng tới.
- await có thể dùng timeout.
- Nếu một participant bị interrupt, timeout hoặc barrier action lỗi, barrier có thể chuyển sang trạng thái broken.
- Những participant đang chờ khác có thể nhận BrokenBarrierException.

Ví dụ hai worker cần cùng đọc dữ liệu trước khi tiếp tục:

~~~java
CyclicBarrier afterRead = new CyclicBarrier(2);

Callable<Value> task = () -> {
    Value snapshot = readCurrentValue();

    afterRead.await(5, TimeUnit.SECONDS);

    return updateUsing(snapshot);
};

Future<Value> first = executor.submit(task);
Future<Value> second = executor.submit(task);
~~~

Barrier buộc cả hai worker hoàn tất bước đọc trước khi một worker được phép đi tiếp. Nếu một worker không đến được barrier, timeout giúp test kết thúc với lỗi rõ ràng thay vì treo.

### 5.1. Barrier có thể đồng bộ nhiều pha

Một CyclicBarrier có thể được tái sử dụng sau khi một vòng hoàn tất. Ví dụ:

~~~text
Pha 1: tất cả worker đọc trạng thái
       -> barrier giải phóng

Pha 2: tất cả worker tính kết quả
       -> barrier giải phóng

Pha 3: tất cả worker ghi hoặc kiểm tra kết quả
~~~

Mỗi participant phải tham gia đúng số lần và đúng thứ tự. Nếu một worker bỏ qua một pha hoặc kết thúc sớm, các worker khác có thể chờ đến timeout hoặc nhận lỗi barrier broken.

### 5.2. Barrier action

CyclicBarrier có thể nhận một Runnable làm barrier action. Action này chạy một lần khi participant cuối cùng tới barrier, trước khi các participant được giải phóng.

Barrier action phù hợp với thao tác ngắn, xác định, chẳng hạn:
- Tăng bộ đếm số pha.
- Ghi dấu mốc điều phối trong test.
- Chuẩn bị một tín hiệu dùng chung.

Không nên đặt I/O chậm, chờ một barrier khác hoặc thao tác có khả năng block trong barrier action. Nếu action không hoàn tất, toàn bộ participant có thể bị giữ lại.

### 5.3. Barrier broken và reset

Khi một participant timeout hoặc bị interrupt trong lúc chờ, barrier thường bị đánh dấu broken để các participant còn lại không tiếp tục như thể pha đồng bộ đã hoàn tất.

Có thể gọi reset để đưa barrier về trạng thái ban đầu, nhưng reset không phải cách chữa mọi lỗi điều phối. Cần hiểu participant nào đã tới, participant nào đã rời và liệu công việc cũ còn đang chạy hay không. Trong test, thường dễ kiểm soát hơn khi tạo barrier mới cho mỗi kịch bản.

## 6. So sánh CountDownLatch và CyclicBarrier

| Tiêu chí | CountDownLatch | CyclicBarrier |
|---|---|---|
| Mô hình | Chờ bộ đếm về 0 | Chờ đủ participant tới điểm hẹn |
| Số đếm/party | Bộ đếm được giảm dần | Số party cố định |
| Tái sử dụng | Không | Có, theo từng generation |
| Ai làm giảm bộ đếm | Thread gọi countDown | Participant gọi await |
| Mục đích phổ biến | Chờ sẵn sàng, mở cổng, chờ hoàn tất | Đồng bộ nhiều worker ở cùng pha |
| Hành vi khi timeout | await trả false nếu dùng timeout | await ném TimeoutException và barrier bị broken |
| Hành vi khi interrupt | Thread bị interrupt rời await | Barrier có thể bị broken |
| Barrier action | Không có | Có thể khai báo |
| Phù hợp | Một tín hiệu hoặc nhóm sự kiện một lần | Nhiều pha có số participant cố định |

Cách chọn nhanh:
- Dùng CountDownLatch khi cần chờ N tín hiệu hoặc mở một cổng cho nhiều worker.
- Dùng CyclicBarrier khi các worker phải cùng đến một điểm trước khi tất cả chuyển sang pha tiếp theo.
- Có thể kết hợp hai loại trong một test: latch để chờ khởi động và barrier để đồng bộ tại điểm đọc/ghi.

## 7. Điều phối một test đồng thời theo từng pha

Trước khi chọn primitive, hãy mô tả lịch cần kiểm tra bằng các mốc rõ ràng.

Ví dụ hai request cùng rút tiền:

| Pha | Worker A | Worker B | Điều phối |
|---|---|---|---|
| 0 | Chuẩn bị | Chuẩn bị | Test chờ cả hai ready |
| 1 | Đọc số dư | Đọc số dư | Barrier sau khi đọc |
| 2 | Kiểm tra điều kiện | Kiểm tra điều kiện | Cả hai đã quan sát cùng snapshot |
| 3 | Thử cập nhật nguyên tử | Thử cập nhật nguyên tử | Cạnh tranh trên repository |
| 4 | Nhận kết quả | Nhận kết quả | Test thu hai Future |
| 5 | Kết thúc | Kết thúc | Test kiểm tra invariant |

Mỗi điểm chờ cần có lý do. Không thêm barrier vào mọi dòng code vì đồng bộ quá mức có thể làm thay đổi hành vi cần kiểm tra hoặc tạo deadlock mới.

### 7.1. Chọn đúng điểm đồng bộ

Đặt barrier ở điểm mà cả hai worker có thể đạt tới độc lập. Ví dụ, sau một lần đọc không khóa và trước thao tác cập nhật nguyên tử.

Không đặt barrier sau khi worker A đã giữ khóa mà worker B cần để tới barrier. Khi đó A chờ B ở barrier, còn B chờ khóa do A giữ. Hai worker không thể tiến triển và test deadlock.

Đây là lỗi phổ biến khi thêm barrier vào code đang dùng SELECT FOR UPDATE, synchronized block hoặc lock độc quyền.

### 7.2. Không giữ tài nguyên độc quyền khi chờ participant khác

Trước khi chờ tại latch hoặc barrier, kiểm tra worker có đang giữ:
- Database row lock.
- Mutex hoặc monitor.
- Connection pool slot mà worker khác cần.
- Semaphore permit.
- File lock.
- Tài nguyên có số lượng giới hạn.

Nếu worker đang giữ tài nguyên cần thiết cho participant khác, điểm đồng bộ có thể tự tạo deadlock mà không phải race condition mục tiêu.

## 8. Ví dụ xuyên suốt: hai request rút tiền đồng thời

Giả sử tài khoản A có 100.00. Hai request cùng rút 80.00. Quy tắc nghiệp vụ yêu cầu:
- Chỉ cho phép rút nếu số dư khả dụng đủ.
- Số dư không được âm.
- Mỗi request thành công tạo đúng một debit.
- Request còn lại phải bị từ chối nếu số dư sau lần rút đầu tiên không đủ.
- Tổng số tiền đã rút không vượt quá số dư ban đầu.

### 8.1. Lỗi khi chỉ đọc rồi ghi

Mã minh họa có race condition:

~~~java
boolean withdraw(String accountId, BigDecimal amount) {
    BigDecimal balance = repository.findBalance(accountId);

    if (balance.compareTo(amount) < 0) {
        return false;
    }

    repository.updateBalance(
        accountId,
        balance.subtract(amount)
    );

    return true;
}
~~~

Nếu hai thread cùng đọc 100, cả hai đều tính số dư mới là 20 và ghi lại 20. Kết quả có thể trông như chỉ rút một lần, trong khi hai request đều trả thành công. Hoặc tùy cách cập nhật, hệ thống có thể ghi nhận hai lần debit nhưng số dư không phản ánh đúng. Cả hai đều vi phạm hợp đồng.

### 8.2. Cập nhật có điều kiện nguyên tử

Một cách bảo vệ là để database kiểm tra điều kiện và cập nhật trong cùng một câu lệnh:

~~~sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
~~~

Nếu số dòng được cập nhật là 1, thao tác rút thành công. Nếu số dòng là 0, tài khoản không tồn tại hoặc số dư không đủ theo điều kiện đã kiểm tra; service phân biệt nguyên nhân nếu hợp đồng yêu cầu.

Điều kiện và phép trừ được thực hiện nguyên tử tại database. Một request có thể cập nhật trước; request còn lại đánh giá điều kiện trên trạng thái mới và bị từ chối.

Cơ chế thực tế có thể dùng optimistic locking, version column, row lock hoặc transaction isolation phù hợp. Test cần xác minh cơ chế mà hệ thống thực sự sử dụng.

## 9. Dùng CyclicBarrier để tái hiện stale read

Để test race condition trên, cần làm cho cả hai worker đọc số dư ban đầu trước khi bất kỳ worker nào cập nhật. Có thể tiêm một test hook ngay sau lần đọc và trước câu lệnh cập nhật có điều kiện.

Mã minh họa của service:

~~~java
interface AfterBalanceRead {
    void reached();
}

final class WithdrawalService {
    private final BalanceRepository repository;
    private final AfterBalanceRead afterRead;

    WithdrawalService(
        BalanceRepository repository,
        AfterBalanceRead afterRead
    ) {
        this.repository = repository;
        this.afterRead = afterRead;
    }

    boolean withdraw(String accountId, BigDecimal amount) {
        BigDecimal observed = repository.findBalance(accountId);

        // Test hook: cả hai worker phải đọc xong trước khi cập nhật.
        afterRead.reached();

        if (observed.compareTo(amount) < 0) {
            return false;
        }

        // Câu lệnh cập nhật này phải kiểm tra số dư một cách nguyên tử.
        return repository.debitIfBalanceAtLeast(accountId, amount) == 1;
    }
}
~~~

Trong production, hook có thể là no-op hoặc được cung cấp bởi một abstraction nội bộ. Chỉ bật barrier trong test. Không để test hook tạo một điểm chờ tùy ý trong đường xử lý production.

Test cấu hình barrier với hai party:

~~~java
CyclicBarrier bothHaveRead = new CyclicBarrier(2);

AfterBalanceRead probe = () -> {
    try {
        bothHaveRead.await(5, TimeUnit.SECONDS);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Interrupted at read barrier", e);
    } catch (BrokenBarrierException | TimeoutException e) {
        throw new IllegalStateException("Read barrier failed", e);
    }
};
~~~

Khi hai worker cùng đến hook, barrier mới giải phóng. Vì vậy, cả hai đã đọc cùng trạng thái ban đầu trước khi tranh chấp trên câu lệnh cập nhật nguyên tử.

### 9.1. Test hoàn chỉnh với ExecutorService

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.concurrent.*;

import org.junit.jupiter.api.Test;

class WithdrawalConcurrencyTest {

    @Test
    void onlyOneWithdrawalSucceedsWhenBothReadTheSameBalance()
            throws Exception {

        BalanceRepository repository = createRepositoryWithBalance(
            "A",
            new BigDecimal("100.00")
        );

        CyclicBarrier bothHaveRead = new CyclicBarrier(2);

        AfterBalanceRead probe = () -> {
            try {
                bothHaveRead.await(5, TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(e);
            } catch (BrokenBarrierException | TimeoutException e) {
                throw new IllegalStateException(e);
            }
        };

        WithdrawalService service =
            new WithdrawalService(repository, probe);

        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<Boolean> first = executor.submit(
                () -> service.withdraw("A", new BigDecimal("80.00"))
            );

            Future<Boolean> second = executor.submit(
                () -> service.withdraw("A", new BigDecimal("80.00"))
            );

            boolean firstSucceeded = first.get(8, TimeUnit.SECONDS);
            boolean secondSucceeded = second.get(8, TimeUnit.SECONDS);

            // Không giả định worker nào sẽ thắng.
            assertNotEquals(firstSucceeded, secondSucceeded);

            assertEquals(
                new BigDecimal("20.00"),
                repository.findBalance("A")
            );

            assertEquals(1, repository.countSuccessfulDebits("A"));
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
        }
    }
}
~~~

Các hàm tạo repository và truy vấn debit trong ví dụ là fixture/helper của test suite. Khi triển khai, cần dùng database hoặc repository có transaction thật nếu mục tiêu là kiểm tra tính nguyên tử của câu lệnh cập nhật.

Test không giả định worker thứ nhất hay thứ hai sẽ thắng. Nó chỉ xác minh invariant: đúng một lần rút thành công, số dư còn 20 và chỉ có một debit.

### 9.2. Vì sao cần test hook đúng vị trí?

Nếu service dùng SELECT FOR UPDATE để khóa hàng ngay khi đọc, worker đầu tiên có thể giữ khóa rồi chờ barrier. Worker thứ hai không đọc được hàng để tới barrier. Test bị deadlock do chính cách đặt hook.

Trong trường hợp đó:
- Đặt hook trước khi lấy khóa, nếu phù hợp với lịch cần kiểm tra.
- Dùng một seam khác để đồng bộ hai request trước khi vào transaction.
- Hoặc thiết kế test tích hợp dựa trên cơ chế khóa thực tế mà không giữ barrier bên trong vùng khóa.

Không được loại bỏ khóa production chỉ để test dễ chạy. Test cần mô phỏng đúng ranh giới đồng bộ của hệ thống.

## 10. Kết hợp CountDownLatch và CyclicBarrier

Một test có thể dùng hai primitive cho hai mục đích khác nhau:
- CountDownLatch để chờ worker khởi tạo xong và mở cổng bắt đầu.
- CyclicBarrier để buộc worker cùng hoàn tất một pha bên trong thao tác.

Ví dụ luồng:

~~~text
Test thread:
    tạo ready latch và start gate
    tạo barrier sau khi đọc
    submit worker A và B
    chờ ready latch
    mở start gate
    chờ Future kết thúc
    kiểm tra invariant

Worker A/B:
    chuẩn bị
    báo ready
    chờ start gate
    gọi service
    đọc trạng thái
    chờ barrier
    thử cập nhật
    trả kết quả
~~~

Dùng nhiều primitive làm test dễ điều khiển hơn nhưng cũng tăng nguy cơ deadlock. Mỗi primitive phải có:
- Số party hoặc count đúng.
- Một vai trò rõ ràng.
- Timeout.
- Cách xử lý khi worker thất bại trước điểm chờ.
- Cleanup và giải phóng tài nguyên.

Không tạo nhiều latch/barrier chỉ để làm test trông có vẻ đồng thời. Hãy bắt đầu từ lịch thực thi cần tái hiện.

## 11. Xử lý timeout, interruption và worker thất bại

Mọi điểm chờ trong test đồng thời nên có timeout hữu hạn. Một test treo vô hạn có thể chiếm worker CI và làm cả pipeline không kết thúc.

### 11.1. Timeout của CountDownLatch

Với CountDownLatch, phương thức await(timeout, unit) trả về boolean:
- true: bộ đếm đã về 0 trong thời hạn.
- false: hết thời gian mà bộ đếm chưa về 0.

Test phải kiểm tra giá trị trả về. Gọi await(timeout) rồi bỏ qua boolean có thể khiến test tiếp tục khi worker chưa sẵn sàng.

### 11.2. Timeout của CyclicBarrier

Với CyclicBarrier, await(timeout, unit) có thể ném:
- TimeoutException khi hết thời gian.
- BrokenBarrierException khi barrier đã bị phá vỡ.
- InterruptedException khi thread bị interrupt.

Không bắt các lỗi này rồi tiếp tục như thể pha đồng bộ thành công. Hãy làm test thất bại với thông tin về barrier và worker.

### 11.3. Bảo toàn trạng thái interrupt

Nếu bắt InterruptedException trong code worker, cần:
- Truyền exception lên nếu chữ ký cho phép; hoặc
- Khôi phục interrupt flag bằng Thread.currentThread().interrupt() trước khi chuyển thành lỗi phù hợp.

Nuốt interrupt có thể làm executor shutdown hoặc cancellation hoạt động sai.

### 11.4. Worker lỗi trước barrier

Nếu một worker ném exception trước khi tới barrier, worker còn lại có thể chờ. Timeout hoặc broken barrier sẽ làm test kết thúc. Khi lấy Future, kiểm tra ExecutionException và nguyên nhân gốc để biết worker nào thất bại.

Không nên bỏ qua Future hoặc chỉ đợi latch. Nếu worker lỗi, test phải thu nhận lỗi thay vì chỉ nhìn thấy test thread đã chờ đủ thời gian.

## 12. Tránh deadlock do cấu hình sai

Một số nguyên nhân deadlock phổ biến:

- Barrier có 3 party nhưng chỉ submit 2 worker.
- Thread pool chỉ có một thread trong khi task đầu tiên chờ task thứ hai.
- Worker thoát trước khi gọi await.
- Worker bị exception nhưng không báo lỗi cho test thread.
- Một thread giữ lock mà thread khác cần để tới barrier.
- Barrier action chờ một participant khác.
- Test thread chờ Future trước khi mở start gate.
- Latch không bao giờ countDown do nhánh code không được chạy.

Checklist chẩn đoán:
1. Đếm số participant thực sự được submit.
2. Kiểm tra thread pool có đủ worker đồng thời không.
3. Xác định mỗi worker có thể tới điểm chờ không.
4. Kiểm tra lock, permit và connection đang bị giữ.
5. Xem worker có exception trước điểm chờ không.
6. Kiểm tra test thread có mở gate trước khi chờ kết quả không.
7. Dùng timeout để thu được stack trace hoặc lỗi rõ ràng.
8. Shutdown executor trong finally.

## 13. Lưu ý về memory visibility

Latch và barrier không chỉ là điểm chờ về thời gian. Các primitive này còn có memory consistency guarantee theo Java concurrency API.

Với CountDownLatch, các thao tác trong một thread trước countDown có quan hệ happens-before với các thao tác sau khi một thread khác await thành công.

Với CyclicBarrier, thao tác trước await của các thread có quan hệ happens-before với barrier action, và barrier action có quan hệ happens-before với thao tác sau await ở các thread khác trong cùng generation.

Điều này giúp dữ liệu được ghi trước điểm đồng bộ có thể được quan sát sau điểm đồng bộ theo bảo đảm của primitive. Tuy vậy:
- Không biến một object mutable không thread-safe thành thread-safe.
- Không thay thế synchronized, lock hoặc atomic variable cho cập nhật cạnh tranh.
- Không bảo đảm database transaction được commit.
- Không bảo đảm dữ liệu từ process hoặc máy khác được đồng bộ chỉ vì có barrier cục bộ trong JVM.

Hãy dùng primitive đồng bộ cùng với cơ chế bảo vệ dữ liệu phù hợp.

## 14. Đồng bộ trong test nhiều process hoặc nhiều service

CountDownLatch và CyclicBarrier của Java chỉ điều phối các thread trong cùng JVM. Chúng không tự đồng bộ:
- Hai JVM khác nhau.
- Nhiều container.
- Nhiều service instance.
- Worker trên các máy khác nhau.

Với test phân tán, cần một điểm đồng bộ mà các participant cùng truy cập, ví dụ:
- Test coordinator qua HTTP hoặc RPC.
- Barrier service trong môi trường test.
- Database row hoặc coordination record có cơ chế khóa.
- Message broker với acknowledgment và correlation ID.
- Một test server giữ các request cho đến khi đủ số participant.

Không dùng biến static hoặc barrier trong một process để kết luận rằng nhiều instance đã tới cùng một pha.

Test phân tán cần timeout, cleanup và định danh riêng cho từng test run để tránh participant của lần chạy trước ghép nhầm với lần chạy sau.

## 15. Các mẫu test thường dùng

| Mục tiêu | Primitive phù hợp | Cách điều phối |
|---|---|---|
| Chờ tất cả worker khởi động | CountDownLatch | Mỗi worker countDown; test await |
| Bắt đầu nhiều request gần cùng thời điểm | CountDownLatch | Worker chờ start gate; test mở gate |
| Buộc hai worker đọc xong trước khi ghi | CyclicBarrier | Barrier đặt sau bước đọc |
| Đồng bộ nhiều pha xử lý | CyclicBarrier | Mỗi worker await tại từng pha |
| Chờ nhiều callback hoàn tất | CountDownLatch | Mỗi callback countDown khi hoàn tất |
| Phối hợp worker theo vòng lặp nhiều generation | CyclicBarrier | Dùng lại barrier khi mọi party tham gia đủ vòng |
| Điều phối nhiều service instance | Coordinator dùng chung | Barrier hoặc gate phân tán |

## 16. Các sai lầm thường gặp

- **Dùng sleep thay latch/barrier:** thời gian chờ không chứng minh worker đã tới điểm cần thiết. Hãy đồng bộ theo sự kiện.
- **Nhầm latch với barrier:** latch chờ bộ đếm về 0 và không reset; barrier chờ đủ participant và có thể tái sử dụng. Chọn theo mục đích.
- **Barrier thiếu participant:** các worker chờ mãi. Khớp số party với số worker thực sự tham gia.
- **Thread pool quá nhỏ:** task đầu tiên chờ task chưa được chạy. Cấp đủ thread cho các participant đang chờ nhau.
- **Không đặt timeout:** deadlock làm CI treo. Dùng timeout hữu hạn cho await và Future.get.
- **Bỏ qua kết quả await:** test tiếp tục dù worker chưa sẵn sàng. Kiểm tra boolean hoặc exception theo API.
- **Nuốt InterruptedException:** làm cancellation và shutdown không hoạt động đúng. Khôi phục interrupt hoặc truyền exception.
- **Chờ barrier khi đang giữ lock:** participant khác không thể tới barrier. Đặt điểm hẹn ngoài vùng giữ tài nguyên độc quyền.
- **Giả định thread nào thắng:** kết quả phụ thuộc scheduler. Kiểm tra invariant thay vì thứ tự thắng cố định.
- **Không đọc Future:** exception trong worker bị bỏ sót. Thu kết quả và lỗi từ mọi Future.
- **Tái sử dụng latch:** latch đã về 0 sẽ không chờ ở vòng sau. Tạo latch mới cho từng test hoặc đợt chạy.
- **Dùng barrier cục bộ cho test phân tán:** các JVM khác không tham gia cùng barrier. Dùng coordinator hoặc primitive dùng chung.
- **Đồng bộ quá nhiều điểm:** test trở nên giòn và có thể tạo lịch không đại diện. Chỉ đặt điểm chờ tại các ranh giới cần kiểm tra.
- **Cho rằng barrier bảo vệ dữ liệu:** barrier chỉ điều phối thread. Dùng transaction, lock, atomic update hoặc optimistic concurrency để bảo vệ trạng thái nghiệp vụ.
- **Chỉ chạy một lịch:** barrier kiểm tra lịch đã thiết kế, không bao phủ mọi interleaving. Kết hợp thêm test invariant, stress hoặc công cụ khám phá lịch khi rủi ro yêu cầu.

## 17. Checklist thiết kế test dùng latch hoặc barrier

### Trước khi viết test
- Race condition hoặc lịch thực thi mục tiêu đã được mô tả.
- Các worker và số participant đã được xác định.
- Điểm đồng bộ nằm ở ranh giới có thể đạt tới độc lập.
- Không có lock hoặc tài nguyên bị giữ khiến worker khác không thể tới.
- Primitive được chọn đúng vai trò: latch hay barrier.

### Khi triển khai
- Thread pool có đủ worker.
- Mỗi await có timeout hữu hạn.
- Kết quả boolean của latch được kiểm tra.
- Exception từ barrier được xử lý đúng.
- Interrupt được bảo toàn.
- Future của mọi worker được thu nhận.
- Executor được shutdown trong finally.
- Barrier/latch không bị dùng chung giữa các test độc lập.

### Khi xác minh
- Không giả định thread nào thắng.
- Assertion kiểm tra invariant và trạng thái cuối.
- Test chứng minh đúng điểm xen kẽ cần kiểm tra.
- Integration test dùng database hoặc dependency thật khi cần xác minh tính nguyên tử.
- Test có thể chạy lặp lại trong CI.
- Failure cung cấp thông tin về worker và điểm chờ.

## 18. Nguyên tắc thực hành

Hãy bắt đầu từ lịch thực thi mà bạn muốn kiểm tra. Nếu cần đợi nhiều worker sẵn sàng rồi mở cổng một lần, CountDownLatch thường phù hợp. Nếu các worker phải cùng đến một điểm trước khi chuyển qua pha tiếp theo, CyclicBarrier thường phù hợp.

Dùng timeout để phát hiện worker không tới được điểm hẹn, đọc kết quả từ mọi Future và luôn giải phóng executor. Đặt barrier ở vị trí không giữ khóa mà participant khác cần. Cuối cùng, kiểm tra invariant của hệ thống như số dư không âm, chỉ một giao dịch được commit hoặc không có tác động phụ trùng. Latch và barrier giúp tái hiện một lịch cụ thể; tính đúng của hệ thống vẫn phải được chứng minh bằng trạng thái và hợp đồng nghiệp vụ có thể quan sát.
