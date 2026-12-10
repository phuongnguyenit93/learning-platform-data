# Race condition, lost update và thao tác kiểm tra rồi cập nhật

Khi nhiều luồng hoặc nhiều request cùng đọc và thay đổi một dữ liệu, kết quả có thể phụ thuộc vào thứ tự các thao tác được thực thi. Một đoạn code chạy đúng khi chỉ có một người dùng vẫn có thể làm mất dữ liệu, cấp phát vượt số lượng hoặc tạo một tài nguyên hai lần khi có nhiều yêu cầu đồng thời. Những lỗi này thường khó tái hiện vì lịch thực thi giữa các luồng thay đổi theo tải máy, bộ lập lịch và thời điểm I/O hoàn tất.

**Race condition** xảy ra khi tính đúng của kết quả phụ thuộc vào thứ tự hoặc thời điểm tương đối giữa các thao tác đồng thời. **Lost update** là trường hợp một cập nhật ghi đè cập nhật khác do nhiều bên cùng đọc một giá trị cũ rồi ghi kết quả dựa trên giá trị đó. **Check-then-act** là mẫu kiểm tra một điều kiện rồi mới thực hiện hành động; nếu trạng thái có thể thay đổi giữa hai bước, quyết định dựa trên lần kiểm tra có thể đã lỗi thời.

Trong thiết kế test, không thể chỉ khởi chạy hai thread cùng lúc rồi hy vọng lỗi xuất hiện. Cần mô tả bất biến nghiệp vụ, xác định điểm đọc/ghi hoặc kiểm tra/thực hiện, chủ động điều khiển interleaving để tái hiện lịch gây lỗi và xác minh trạng thái cuối. Với database, cần test bằng nhiều transaction/connection thật khi muốn chứng minh khóa, isolation hoặc câu lệnh cập nhật nguyên tử.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này trình bày cách phân biệt race condition, lost update và TOCTOU; xây dựng test đồng thời có thể tái hiện; kiểm tra cập nhật số dư, tồn kho và đặt chỗ; đồng thời lựa chọn đồng bộ hóa, optimistic locking, pessimistic locking hoặc thao tác nguyên tử phù hợp với quy tắc.

## 1. Vì sao kiểm thử đồng thời cần một cách tiếp cận riêng?

Test tuần tự thường thực hiện một thao tác rồi kiểm tra kết quả trước khi bắt đầu thao tác tiếp theo. Cách đó phù hợp với quy tắc đơn lẻ nhưng không chứng minh được hệ thống giữ đúng bất biến khi hai thao tác chồng lấn.

Ví dụ, một tài khoản có số dư 100.000 đồng. Hai request đồng thời rút 10.000 đồng. Nếu cả hai cùng đọc số dư 100.000, cùng tính ra 90.000 rồi ghi lại, số dư cuối có thể là 90.000 thay vì 80.000. Mỗi request riêng lẻ đều có thể trả thành công, nhưng một lần rút đã bị mất khỏi trạng thái lưu trữ.

Một ví dụ khác: kho chỉ còn một sản phẩm. Hai request cùng kiểm tra available lớn hơn 0, cả hai đều nhận kết quả đúng rồi cùng giảm tồn kho. Hệ thống có thể tạo hai đơn cho một sản phẩm hoặc làm tồn kho âm.

Các lỗi này có ba đặc điểm:

- Mỗi thao tác có thể đúng khi chạy riêng.
- Lỗi chỉ xuất hiện ở một số thứ tự thực thi.
- Test không kiểm soát thứ tự thường pass nhiều lần rồi mới fail ngẫu nhiên.

Do đó, test đồng thời cần kiểm tra **bất biến của toàn bộ thao tác**, không chỉ giá trị trả về của từng lời gọi.

## 2. Race condition, data race và TOCTOU

Các thuật ngữ liên quan nhưng không đồng nghĩa.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Race condition | Kết quả đúng phụ thuộc vào thứ tự thực thi đồng thời | Hai request cùng đặt chỗ cuối cùng |
| Data race | Nhiều thread truy cập cùng vùng nhớ, có ít nhất một lần ghi, mà không có đồng bộ phù hợp theo memory model | Một thread ghi field thường, thread khác đọc field đó không có happens-before |
| Lost update | Một cập nhật bị ghi đè bởi cập nhật khác dựa trên dữ liệu cũ | Hai lần rút tiền cùng ghi số dư 90.000 |
| Check-then-act | Kiểm tra điều kiện rồi hành động sau; trạng thái có thể đổi ở giữa | Kiểm tra file chưa tồn tại rồi tạo file |
| TOCTOU | Time Of Check To Time Of Use: khoảng thời gian từ kiểm tra tới lúc sử dụng khiến kết quả kiểm tra không còn đúng | Kiểm tra quyền truy cập rồi tài nguyên bị thay thế trước khi mở |

Một race condition có thể xảy ra dù không có data race ở mức bộ nhớ. Ví dụ, hai transaction database có thể đọc các hàng dữ liệu hợp lệ trên hai connection riêng, sau đó ghi đè nhau. Ngược lại, data race là dấu hiệu truy cập bộ nhớ không được đồng bộ, nhưng không phải mọi lỗi đồng thời đều bắt nguồn từ data race.

### TOCTOU là một dạng check-then-act nguy hiểm

TOCTOU mô tả rõ khoảng cách giữa thời điểm kiểm tra (check) và thời điểm hành động/sử dụng (use). Nếu trạng thái có thể thay đổi trong khoảng đó, hành động có thể được thực hiện dựa trên một điều kiện đã cũ.

Ví dụ:

1. Tiến trình A kiểm tra tệp report.csv tồn tại và có quyền ghi.
2. Tiến trình B thay thế tệp hoặc thay đổi quyền.
3. Tiến trình A mở tệp theo đường dẫn cũ.

Kết quả của bước kiểm tra không bảo đảm điều kiện vẫn đúng ở bước mở. Với dữ liệu nhạy cảm, lỗi TOCTOU có thể dẫn đến truy cập sai tài nguyên hoặc ghi dữ liệu ngoài dự kiến.

### Phân biệt race condition với lỗi logic tuần tự

Nếu một request đơn lẻ luôn tính sai tổng tiền, đó có thể là lỗi logic tuần tự. Nếu mỗi request tính đúng khi chạy riêng nhưng hai request đồng thời làm tổng tiền sai, cần xem xét race condition. Thiết kế test nên giữ cùng đầu vào và so sánh:

- Một thao tác chạy riêng.
- Hai thao tác chạy tuần tự.
- Hai thao tác được điều khiển để chồng lấn tại điểm nhạy cảm.

## 3. Lost update hình thành như thế nào?

Giả sử số dư ban đầu là 100.000 đồng và hai thread cùng rút 10.000 đồng. Mỗi thread thực hiện:

1. Đọc số dư.
2. Kiểm tra số dư đủ.
3. Tính số dư mới.
4. Ghi số dư mới.

Một lịch thực thi gây mất cập nhật:

| Thứ tự | Thread A | Thread B | Số dư lưu |
|---:|---|---|---:|
| 1 | Đọc 100.000 | | 100.000 |
| 2 | | Đọc 100.000 | 100.000 |
| 3 | Tính 90.000 | | 100.000 |
| 4 | | Tính 90.000 | 100.000 |
| 5 | Ghi 90.000 | | 90.000 |
| 6 | | Ghi 90.000 | 90.000 |

Hai lần rút đều có thể báo thành công, nhưng trạng thái cuối chỉ phản ánh một lần rút. Đây là lost update.

### Vì sao phép cộng/trừ trông đơn giản vẫn có thể sai?

Một biểu thức như:

~~~java
balance = balance - amount;
~~~

không nhất thiết là một thao tác nguyên tử. Nó thường bao gồm đọc giá trị, tính toán và ghi kết quả. Hai thread có thể xen kẽ giữa các bước đó.

Ngay cả khi getter và setter riêng lẻ là thread-safe, chuỗi read, calculate, write vẫn có thể không nguyên tử. Bảo vệ từng phương thức riêng lẻ không tự động bảo vệ toàn bộ quy tắc nghiệp vụ.

## 4. Check-then-act và điều kiện đã lỗi thời

Mẫu check-then-act có dạng:

~~~java
if (condition()) {
    performAction();
}
~~~

Mẫu này an toàn khi điều kiện không thể thay đổi giữa hai bước hoặc khi cả kiểm tra và hành động nằm trong cùng một cơ chế nguyên tử. Nếu không, một thread khác có thể thay đổi trạng thái sau khi điều kiện được kiểm tra.

Ví dụ kiểm tra tồn kho:

~~~java
if (inventory.available(sku) >= quantity) {
    inventory.decrement(sku, quantity);
    return true;
}
return false;
~~~

Nếu available và decrement là hai thao tác độc lập, hai request có thể cùng thấy hàng còn đủ. Khi hành động giảm tồn kho không kiểm tra lại điều kiện một cách nguyên tử, hệ thống có thể bán vượt tồn kho.

### Các tình huống check-then-act thường gặp

- Kiểm tra số dư rồi trừ tiền.
- Kiểm tra tồn kho rồi giữ hàng.
- Kiểm tra coupon chưa được sử dụng rồi đánh dấu đã sử dụng.
- Kiểm tra tên người dùng chưa tồn tại rồi tạo tài khoản.
- Kiểm tra lịch còn chỗ rồi đặt chỗ.
- Kiểm tra job chưa chạy rồi bắt đầu xử lý.
- Kiểm tra file chưa tồn tại rồi tạo file.
- Kiểm tra trạng thái đơn rồi chuyển sang trạng thái tiếp theo.

Với từng tình huống, phải xác định điều kiện có thể bị thay đổi bởi tác nhân nào và hành động nào phải xảy ra cùng với điều kiện.

## 5. Xác định bất biến trước khi thiết kế test

Bất biến (invariant) là điều kiện phải luôn đúng trước và sau các thao tác được cho phép. Đây là oracle quan trọng của test đồng thời.

Ví dụ:

| Nghiệp vụ | Bất biến |
|---|---|
| Rút tiền | Số dư không âm; tổng các lần rút thành công được phản ánh đầy đủ |
| Tồn kho | Số lượng khả dụng không âm và không vượt số lượng đã nhập |
| Đặt chỗ | Một chỗ chỉ được xác nhận cho tối đa một khách |
| Coupon dùng một lần | Một mã chỉ có tối đa một lần đổi thành công |
| Tạo tài khoản | Một định danh duy nhất không tạo hai tài khoản |
| Xử lý message | Một sự kiện nghiệp vụ không tạo tác động trùng ngoài chính sách |
| Chuyển trạng thái | Không có chuyển trạng thái trái phép hoặc bỏ qua bước bắt buộc |

Không chỉ kiểm tra một giá trị cuối. Một test có thể cần xác minh:

- Số thao tác thành công.
- Số thao tác bị từ chối hoặc retry.
- Trạng thái cuối.
- Số bản ghi được tạo.
- Tổng giá trị trước và sau.
- Sự kiện hoặc tác động ngoài được phát đúng số lần.
- Không có bản ghi một phần hoặc trạng thái trung gian bị bỏ sót.

### Bất biến phải phản ánh quy tắc đã duyệt

Ví dụ “một coupon chỉ được đổi một lần” khác với “một coupon chỉ được đổi một lần trên mỗi khách hàng”. Test không nên tự chọn một trong hai chính sách. Hãy liên kết invariant với yêu cầu nghiệp vụ hoặc contract đã được xác nhận.

## 6. Kiểm thử đồng thời cần điều khiển interleaving

Khởi chạy nhiều thread gần như cùng lúc không bảo đảm chúng xen kẽ đúng tại điểm gây lỗi. Một test chỉ tạo hai thread và gọi cùng phương thức có thể chạy tuần tự do scheduler, khiến race không xuất hiện.

Để tái hiện lỗi, hãy chủ động điều khiển các điểm đồng bộ:

- Dùng CountDownLatch để cho các worker bắt đầu sau khi đã sẵn sàng.
- Dùng CyclicBarrier để buộc hai worker cùng đi tới một điểm trước khi tiếp tục.
- Dùng Phaser khi cần điều khiển nhiều pha.
- Dùng test double có thể chặn tại ranh giới đọc/ghi hoặc check/act.
- Dùng transaction và connection riêng để điều khiển thứ tự database.

### Start gate không giống như kiểm soát interleaving

Một start gate giúp các thread bắt đầu gần nhau hơn, nhưng không buộc chúng đọc cùng một giá trị trước khi ghi. Để test lost update có tính xác định, cần một barrier sau lần đọc và trước lần ghi, hoặc một cơ chế tương đương.

Không dùng Thread.sleep() để cố làm một thread chậm lại. Sleep không bảo đảm thread kia đã tới điểm cần thiết và phụ thuộc tải máy.

## 7. Ví dụ Java: điều khiển hai lần đọc cùng một giá trị

Giả sử service rút tiền dùng repository đơn giản:

Các ví dụ Java dưới đây dùng cú pháp Java 17 trở lên; phần import được ghi ở những đoạn minh họa chính.

~~~java
public record AccountSnapshot(long balance) {}

public interface AccountStore {
    AccountSnapshot read(String accountId);
    void write(String accountId, long newBalance);
}

public final class WithdrawalService {
    private final AccountStore store;

    public WithdrawalService(AccountStore store) {
        this.store = store;
    }

    public boolean withdraw(String accountId, long amount) {
        AccountSnapshot snapshot = store.read(accountId);
        if (snapshot.balance() < amount) {
            return false;
        }

        store.write(accountId, snapshot.balance() - amount);
        return true;
    }
}
~~~

Service trên có khoảng trống giữa read và write. Test double sau buộc cả hai lần đọc hoàn tất trước khi cho phép service tiếp tục:

~~~java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicLong;

public final class CoordinatedAccountStore implements AccountStore {
    private final AtomicLong balance;
    private final CyclicBarrier bothReaders;

    public CoordinatedAccountStore(long initialBalance, int readers) {
        this.balance = new AtomicLong(initialBalance);
        this.bothReaders = new CyclicBarrier(readers);
    }

    @Override
    public AccountSnapshot read(String accountId) {
        long observed = balance.get();
        awaitBothReaders();
        return new AccountSnapshot(observed);
    }

    @Override
    public void write(String accountId, long newBalance) {
        balance.set(newBalance);
    }

    public long currentBalance() {
        return balance.get();
    }

    private void awaitBothReaders() {
        try {
            bothReaders.await(2, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting for readers", e);
        } catch (BrokenBarrierException | TimeoutException e) {
            throw new IllegalStateException("Readers did not rendezvous", e);
        }
    }
}
~~~

Vì cả hai thread chụp snapshot trước khi barrier được mở, mỗi thread nhận số dư 100.000. Cả hai cùng ghi 90.000. Test có thể xác nhận lỗi một cách ổn định:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void twoConcurrentWithdrawalsMustNotLoseAnUpdate()
        throws Exception {
    var store = new CoordinatedAccountStore(100_000, 2);
    var service = new WithdrawalService(store);
    var pool = Executors.newFixedThreadPool(2);

    try {
        Future<Boolean> first =
            pool.submit(() -> service.withdraw("A-1", 10_000));
        Future<Boolean> second =
            pool.submit(() -> service.withdraw("A-1", 10_000));

        assertTrue(first.get(3, TimeUnit.SECONDS));
        assertTrue(second.get(3, TimeUnit.SECONDS));
        assertEquals(80_000, store.currentBalance());
    } finally {
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(3, TimeUnit.SECONDS));
    }
}
~~~

Ví dụ này giả định contract yêu cầu service tự retry khi phát hiện conflict để cả hai lần rút hợp lệ đều hoàn tất. Với WithdrawalService đang đọc rồi ghi không đồng bộ như ví dụ, test sẽ fail vì số dư thực tế là 90.000 đồng. Nếu contract chọn trả conflict cho một caller thay vì retry nội bộ, hãy viết expected result tương ứng: một lần rút thành công, một conflict và số dư 90.000 đồng; kiểm tra retry của client ở test riêng.

Test double này dùng để bộc lộ lịch đọc/ghi lỗi. Khi sửa bằng lock hoặc thao tác nguyên tử, hãy đặt điểm điều khiển tại ranh giới phù hợp với implementation mới; không giữ barrier bên trong critical section nếu điều đó khiến thread giữ lock chờ thread khác.

### Vì sao barrier đặt sau snapshot?

Nếu barrier được đặt trước khi đọc, hai thread có thể lần lượt đọc ở hai thời điểm khác nhau sau khi một thread đã ghi. Khi đó test không còn bảo đảm cùng đọc giá trị cũ. Điểm chặn phải nằm đúng giữa bước cần kiểm soát.

### Dùng test double để bộc lộ lỗi, không để che lỗi

Test double chỉ mô phỏng một lịch thực thi cụ thể. Nó không chứng minh mọi lịch đều an toàn. Sau khi sửa implementation, hãy có test xác minh invariant trên cách đồng bộ thực tế và bổ sung stress/integration test phù hợp.

## 8. Thiết kế test cho thao tác kiểm tra rồi cập nhật tồn kho

Với tồn kho ban đầu bằng 1 và hai request cùng đặt một sản phẩm, invariant là tối đa một request được cấp hàng.

Test cần kiểm tra:

- Hai request cùng bắt đầu.
- Cả hai cùng quan sát điều kiện tồn kho trước khi hành động, nếu đang tái hiện lỗi check-then-act.
- Kết quả cuối có đúng một reservation thành công.
- Tồn kho khả dụng bằng 0, không âm.
- Chỉ có một reservation/đơn được xác nhận.

### Test double điều khiển check-then-act

Một fake có thể chụp tồn kho trước barrier và sau đó giảm tồn kho:

~~~java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public final class CoordinatedInventory {
    private final AtomicInteger available;
    private final CyclicBarrier bothChecks;

    public CoordinatedInventory(int initial, int readers) {
        available = new AtomicInteger(initial);
        bothChecks = new CyclicBarrier(readers);
    }

    public int available(String sku) {
        int observed = available.get();
        awaitBothChecks();
        return observed;
    }

    public void decrement(String sku, int quantity) {
        available.addAndGet(-quantity);
    }

    public int currentAvailable() {
        return available.get();
    }

    private void awaitBothChecks() {
        try {
            bothChecks.await(2, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting for checks", e);
        } catch (BrokenBarrierException | TimeoutException e) {
            throw new IllegalStateException("Checks did not rendezvous", e);
        }
    }
}
~~~

Nếu hai service cùng chạy available(), cả hai đều có thể nhận 1 trước khi giảm. Sau hai lần decrement, giá trị có thể là -1. Test này giúp xác định chính xác khoảng check/act đang bị hở.

### Expected result theo nghiệp vụ

| Thuộc tính | Kỳ vọng |
|---|---|
| Số request thành công | Chính xác 1 |
| Số request bị từ chối hoặc không giữ được hàng | Chính xác 1 |
| Tồn kho cuối | 0 |
| Số reservation được xác nhận | 1 |
| Tồn kho âm | Không xảy ra |
| Tác động thanh toán | Chỉ phát sinh cho reservation thành công theo quy trình |

Test không nên chỉ kiểm tra available bằng 0. Một implementation có thể để tồn kho bằng 0 nhưng vẫn xác nhận hai đơn. Cần kiểm tra cả số reservation và số thao tác thành công.

## 9. Cách sửa: biến check và act thành một thao tác nguyên tử

Mục tiêu là để điều kiện và thay đổi trạng thái được thực hiện như một đơn vị không thể bị xen giữa bởi thao tác cạnh tranh.

Các lựa chọn thường gặp:

- Một câu lệnh cập nhật có điều kiện trong database.
- Compare-and-set (CAS) trên atomic variable.
- Lock bao quanh toàn bộ đoạn đọc/kiểm tra/ghi.
- Optimistic locking bằng version.
- Pessimistic locking bằng khóa hàng hoặc khóa tài nguyên.
- Constraint/unique index ở tầng lưu trữ.

Chọn giải pháp theo nơi lưu trạng thái và phạm vi cạnh tranh. synchronized trong một JVM không bảo vệ dữ liệu được nhiều instance ứng dụng hoặc nhiều node cùng truy cập.

## 10. Compare-and-set (CAS) và AtomicInteger

CAS cập nhật giá trị chỉ khi nó vẫn bằng giá trị đã quan sát. Nếu thread khác thay đổi trước, CAS thất bại và caller có thể đọc lại, thử lại hoặc trả conflict.

Ví dụ giữ một đơn vị tồn kho:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

boolean tryReserveOne(AtomicInteger available) {
    while (true) {
        int observed = available.get();
        if (observed <= 0) {
            return false;
        }
        if (available.compareAndSet(observed, observed - 1)) {
            return true;
        }
    }
}
~~~

Với tồn kho bằng 1, hai thread có thể cùng đọc 1, nhưng chỉ một CAS từ 1 xuống 0 thành công. Thread còn lại đọc lại 0 và trả false.

### Test đồng thời cho CAS

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

@Test
void onlyOneThreadCanReserveTheLastUnit() throws Exception {
    AtomicInteger available = new AtomicInteger(1);
    var pool = Executors.newFixedThreadPool(2);
    var start = new CountDownLatch(1);

    try {
        Callable<Boolean> reserve = () -> {
            start.await();
            return tryReserveOne(available);
        };

        Future<Boolean> first = pool.submit(reserve);
        Future<Boolean> second = pool.submit(reserve);
        start.countDown();

        int successes =
            (first.get(3, TimeUnit.SECONDS) ? 1 : 0)
            + (second.get(3, TimeUnit.SECONDS) ? 1 : 0);

        assertEquals(1, successes);
        assertEquals(0, available.get());
    } finally {
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(3, TimeUnit.SECONDS));
    }
}
~~~

Start gate tạo cơ hội cạnh tranh; tính đúng của CAS bảo vệ invariant dù scheduler chọn thứ tự nào. Test này kiểm tra kết quả của implementation an toàn. Để tái hiện chính xác lost update trong implementation lỗi, dùng barrier ở vị trí đọc/ghi như ví dụ trước.

### CAS không tự giải quyết mọi invariant

AtomicInteger bảo vệ một giá trị. Nếu quy tắc yêu cầu cập nhật đồng thời số lượng, tổng tiền, trạng thái đơn và lịch sử giao dịch, một CAS trên một field không đủ. Cần một transaction hoặc cơ chế nguyên tử bao trùm toàn bộ invariant.

Vòng lặp CAS cũng cần tránh:

- Retry vô hạn khi contention cao.
- Tác dụng phụ lặp lại bên trong vòng lặp.
- Tính toán có overflow.
- ABA nếu logic phụ thuộc việc nhận biết giá trị đã đổi rồi quay lại cùng giá trị.

Không đặt gọi payment, gửi email hoặc publish event bên trong vòng lặp CAS vì callback có thể chạy nhiều lần khi CAS thất bại.

## 11. synchronized và Lock trong Java

Với dữ liệu chỉ được chia sẻ trong một JVM, có thể dùng synchronized hoặc Lock để bảo vệ critical section.

~~~java
public final class InMemoryInventory {
    private int available;

    public synchronized boolean tryReserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            return false;
        }
        available -= quantity;
        return true;
    }
}
~~~

Việc kiểm tra và giảm tồn kho nằm trong cùng critical section. Hai thread gọi trên cùng instance sẽ không đồng thời đi qua phần thân phương thức.

### Test cần xác minh điều gì?

- Với tồn kho 1 và hai request, chỉ một request thành công.
- Tồn kho không âm.
- Nhiều request với số lượng khác nhau vẫn giữ invariant.
- Trường hợp quantity bằng 0 hoặc âm được xử lý theo contract.
- Nếu có nhiều instance, test xác định phạm vi lock có đủ không.

### Giới hạn của synchronized

synchronized chỉ phối hợp các thread dùng cùng monitor trong cùng JVM. Nếu ứng dụng chạy nhiều pod hoặc nhiều process, mỗi instance có monitor riêng. Dữ liệu chung ở database vẫn có thể bị cập nhật cạnh tranh giữa các instance.

Vì vậy, không thể dùng một unit test trên synchronized object để chứng minh hệ thống phân tán đã được bảo vệ. Cần test ở đúng nơi trạng thái được chia sẻ.

### ReentrantLock

ReentrantLock cung cấp các khả năng như tryLock, timeout khi chờ và điều kiện Condition. Khi dùng, test cần kiểm tra:

- Lock được giải phóng trong finally.
- Timeout khi không lấy được lock.
- Cancellation hoặc interruption được xử lý đúng.
- Không có deadlock do thứ tự lấy nhiều lock.
- Các nhánh lỗi không để lại lock bị giữ.

Chỉ chọn Lock khi các khả năng đó cần thiết; nếu critical section đơn giản, synchronized thường dễ đọc hơn.

## 12. Optimistic locking và lost update ở database

Optimistic locking cho phép nhiều transaction đọc cùng một bản ghi, nhưng khi ghi sẽ xác minh phiên bản chưa bị thay đổi. Mỗi lần cập nhật thành công tăng version.

Ví dụ bảng tài khoản có balance và version. Câu lệnh cập nhật:

~~~sql
UPDATE account
SET balance = :new_balance,
    version = version + 1
WHERE account_id = :account_id
  AND version = :expected_version;
~~~

Nếu số hàng cập nhật là 1, transaction đã cập nhật phiên bản mình đọc. Nếu số hàng là 0, bản ghi đã được một transaction khác cập nhật hoặc không còn tồn tại. Ứng dụng phải tải lại, retry theo chính sách hoặc trả conflict.

### Lịch cạnh tranh

1. Transaction A đọc balance 100.000, version 7.
2. Transaction B đọc balance 100.000, version 7.
3. A cập nhật balance 90.000 với expected version 7; thành công, version thành 8.
4. B cập nhật balance 90.000 với expected version 7; không có hàng nào được cập nhật.
5. B nhận conflict, tải lại version 8 rồi tính lại nếu chính sách cho phép.

Kết quả là B không âm thầm ghi đè thay đổi của A.

### Test case optimistic locking

| ID | Tình huống | Expected result |
|---|---|---|
| OPT-01 | Chỉ một transaction cập nhật version hiện tại | Một hàng được cập nhật, version tăng |
| OPT-02 | Hai transaction cùng dùng version cũ | Một lần cập nhật thành công; lần còn lại conflict |
| OPT-03 | Conflict được retry | Giá trị được tính lại từ dữ liệu mới, không dùng snapshot cũ |
| OPT-04 | Retry hết giới hạn | Trả lỗi/conflict theo contract, không ghi sai dữ liệu |
| OPT-05 | Bản ghi không tồn tại | Phân biệt not found với version conflict theo API/repository contract |

### Test phải dùng database thật khi cần chứng minh version check

Fake repository có thể mô phỏng số lần cập nhật bằng 0, nhưng không chứng minh database thực thi điều kiện version trong câu SQL hoặc transaction đúng. Dùng hai connection độc lập, hai transaction và điều khiển commit/rollback để xác minh hành vi tích hợp.

## 13. Pessimistic locking và khóa hàng

Pessimistic locking ngăn transaction khác sửa hoặc lấy khóa xung đột trong lúc transaction hiện tại giữ khóa. Với database hỗ trợ, có thể dùng SELECT ... FOR UPDATE trong transaction.

Một quy trình điển hình:

1. Mở transaction.
2. Đọc hàng cần thay đổi với khóa phù hợp.
3. Kiểm tra invariant.
4. Cập nhật trạng thái.
5. Commit hoặc rollback.
6. Khóa được giải phóng khi transaction kết thúc.

### Test case cho khóa hàng

- Transaction A lấy khóa hàng; transaction B phải chờ hoặc nhận lỗi theo cấu hình.
- A commit; B đọc trạng thái mới rồi quyết định.
- A rollback; B có thể tiếp tục trên trạng thái chưa thay đổi.
- Transaction bị timeout hoặc bị hủy giải phóng khóa.
- Hai transaction khóa nhiều hàng theo thứ tự khác nhau không gây deadlock ngoài chính sách.
- Thời gian giữ lock không vượt giới hạn vận hành.

### Vì sao không chỉ test bằng mock?

Khóa hàng phụ thuộc database engine, isolation level, index, query plan và cấu hình timeout. Mock repository.lock() chỉ chứng minh service gọi phương thức; nó không chứng minh database thực sự khóa bản ghi.

### Pessimistic và optimistic locking

| Tiêu chí | Optimistic | Pessimistic |
|---|---|---|
| Cách xử lý cạnh tranh | Phát hiện xung đột khi ghi | Ngăn hoặc trì hoãn thao tác xung đột |
| Khi phù hợp | Xung đột ít, retry có thể chấp nhận | Xung đột thường xuyên hoặc cần tuần tự hóa |
| Chi phí | Có thể phải retry | Có thể phải chờ lock |
| Rủi ro | Retry storm, conflict lặp | Deadlock, lock contention, transaction dài |
| Bằng chứng test | Version/row count và retry | Lock, wait, commit/rollback |

Chọn theo mức cạnh tranh và khả năng phục hồi của nghiệp vụ, không chỉ theo sự tiện lợi của framework.

## 14. Câu lệnh cập nhật có điều kiện trong database

Một cách xử lý check-then-act là gộp điều kiện và thay đổi vào một câu lệnh database nguyên tử.

Ví dụ giữ hàng:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

Nếu số hàng cập nhật là 1, thao tác giữ hàng thành công. Nếu là 0, không đủ tồn kho hoặc SKU không tồn tại; cần truy vấn bổ sung nếu hợp đồng phải phân biệt hai trường hợp.

Điểm quan trọng là điều kiện available >= quantity và phép giảm cùng nằm trong một câu lệnh. Hai transaction cạnh tranh không thể cùng thành công dựa trên một giá trị tồn kho cũ nếu database thực thi câu lệnh nguyên tử đúng.

### Test case

| ID | Tồn kho đầu | Hai request | Expected result |
|---|---:|---|---|
| INV-01 | 1 | Hai request, mỗi request giữ 1 | Một update thành công, một update 0 hàng |
| INV-02 | 10 | Hai request giữ 4 | Cả hai thành công, tồn kho còn 2 |
| INV-03 | 5 | Hai request giữ 4 | Chỉ một thành công, tồn kho còn 1 |
| INV-04 | 5 | Request giữ 0 hoặc số âm | Từ chối validation, không thay đổi |
| INV-05 | 5 | Request giữ 6 | Không cập nhật, tồn kho giữ nguyên |

Test tích hợp cần xác minh số hàng cập nhật, tồn kho cuối và số reservation được tạo trong cùng transaction. Nếu reservation và inventory nằm ở các bảng khác nhau, cần xác minh rollback khi một bước thất bại.

## 15. Constraint và unique index như một hàng rào cuối

Một số invariant có thể được bảo vệ bằng constraint ở database:

- Unique constraint cho email hoặc username.
- Unique constraint cho một slot được đặt.
- Foreign key cho quan hệ bắt buộc.
- Check constraint cho số lượng không âm.
- Unique key cho idempotency token.

Ví dụ, nếu mỗi slot chỉ được đặt một lần, một unique index trên slot_id của bảng reservation có thể ngăn hai transaction cùng tạo hai reservation hợp lệ cho cùng slot.

### Kiểm thử constraint

- Hai transaction insert cùng khóa nghiệp vụ: chỉ một commit thành công.
- Vi phạm constraint trả lỗi được chuyển thành kết quả nghiệp vụ phù hợp.
- Transaction thất bại không để lại dữ liệu một phần.
- Retry sau unique conflict không tạo bản ghi trùng.
- Constraint được áp dụng trên mọi đường ghi, không chỉ qua một service.

Constraint không thay thế toàn bộ logic nghiệp vụ. Nó bảo vệ một điều kiện dữ liệu cụ thể; ứng dụng vẫn cần trả response đúng, ghi log an toàn và xử lý transaction.

## 16. Kiểm thử TOCTOU ở ranh giới hệ thống

Không phải mọi check-then-act đều nằm trong bộ nhớ hoặc database. Các ranh giới file system, object storage, API và quyền truy cập cũng có thể bị thay đổi giữa hai bước.

### File system

Mẫu rủi ro:

~~~java
if (!Files.exists(target)) {
    Files.createFile(target);
}
~~~

Hai tiến trình có thể cùng thấy file chưa tồn tại; trước khi tiến trình A tạo file, tiến trình B có thể đã tạo xong. Files.createFile dùng semantics tạo mới độc quyền nên chỉ một lời gọi thành công, lời gọi còn lại nhận FileAlreadyExistsException. Lỗi nằm ở việc coi kết quả Files.exists trước đó là bảo đảm rằng bước tạo sau này chắc chắn thành công. Nếu mục tiêu là tạo khi chưa có, hãy gọi thao tác tạo mới trực tiếp và xử lý FileAlreadyExistsException như một kết quả cạnh tranh hợp lệ. Test nên chạy hai tiến trình hoặc hai thread trên filesystem test để xác minh chỉ một lần tạo thành công và caller còn lại xử lý đúng.

### Quyền truy cập

Mẫu rủi ro:

1. Kiểm tra user có quyền với resource ID.
2. Resource mapping hoặc ownership thay đổi.
3. Thực hiện thao tác trên resource được resolve lại.

Thiết kế an toàn thường gắn kiểm tra quyền với đúng resource instance được sử dụng, hoặc thực hiện kiểm tra và thao tác trong transaction/đơn vị nguyên tử phù hợp. Test cần xác minh không thể thay resource giữa hai bước để vượt quyền.

### Tài nguyên từ API ngoài

Nếu service hỏi một hệ thống ngoài “còn chỗ không?” rồi gửi lệnh đặt ở request khác, phản hồi đầu tiên chỉ là snapshot. Hệ thống đích phải cung cấp thao tác reserve/claim nguyên tử hoặc một cơ chế lease/token có hiệu lực. Test contract và integration cần xác minh trạng thái được giữ thực sự, không chỉ xác minh câu hỏi availability.

## 17. Xây dựng test đồng thời có tính xác định

Một test đồng thời tốt có ba phần:

1. **Điểm điều khiển:** nơi test buộc các thread dừng hoặc tiếp tục.
2. **Lịch thực thi mục tiêu:** interleaving cụ thể cần tái hiện.
3. **Oracle bất biến:** kết quả phải đúng bất kể thread nào thắng.

### Dùng CountDownLatch

CountDownLatch phù hợp để:

- Đợi các worker báo sẵn sàng.
- Mở cổng cho nhiều worker bắt đầu.
- Chờ một sự kiện hoặc callback hoàn tất.

Một latch chỉ đếm xuống một lần. Nó không tái sử dụng như CyclicBarrier.

### Dùng CyclicBarrier

CyclicBarrier phù hợp khi một nhóm thread cần gặp nhau tại một pha rồi mới tiếp tục. Ví dụ buộc cả hai thread đọc snapshot trước khi cho phép ghi.

### Dùng Phaser

Phaser phù hợp khi cần nhiều pha hoặc số worker thay đổi. Test có thể điều khiển các giai đoạn “đã đọc”, “đã kiểm tra”, “được phép ghi” và “đã hoàn tất”.

### Dùng Future và timeout

Lấy kết quả qua Future với timeout hữu hạn để test không treo vô hạn khi một barrier không được mở hoặc worker gặp lỗi. Nếu timeout, phải hủy tác vụ và shutdown executor trong finally.

### Không dựa vào thứ tự không được bảo đảm

Không giả định:

- Thread A luôn chạy trước thread B.
- Một thread có priority cao sẽ hoàn tất trước.
- Thời gian sleep nhỏ hơn sẽ tạo thứ tự cố định.
- Test pass nhiều lần đồng nghĩa không có race.

Hãy điều khiển điểm đồng bộ cụ thể và chỉ assert thứ tự mà contract yêu cầu.

## 18. Kiểm thử đồng thời cho dữ liệu trong bộ nhớ

Với cấu trúc dữ liệu trong JVM, cần xác minh cả atomicity và visibility.

### Visibility và happens-before

Java Memory Model định nghĩa quan hệ happens-before để bảo đảm các ghi được nhìn thấy theo thứ tự phù hợp. Các cơ chế như synchronized, volatile, Lock, thread start/join và các lớp concurrency trong thư viện chuẩn tạo ra những quan hệ đồng bộ cụ thể.

Một field volatile bảo đảm visibility và thứ tự đọc/ghi field đó theo quy tắc của volatile, nhưng không biến count++ thành thao tác nguyên tử. Phép tăng vẫn gồm đọc, cộng và ghi.

### Test cần chọn đúng mục tiêu

- Nếu kiểm tra atomic counter, chạy nhiều increment và xác minh tổng.
- Nếu kiểm tra visibility, dùng đồng bộ hóa có chủ đích để đọc sau khi ghi.
- Nếu kiểm tra compound invariant, chạy nhiều thao tác trên nhiều field.
- Nếu kiểm tra collection thread-safe, xác minh không mất phần tử và không tạo trùng theo contract.

Không dùng một test stress đơn giản để kết luận mọi memory ordering đều đúng. Với code concurrent phức tạp, có thể cần công cụ chuyên biệt như JCStress hoặc Lincheck, bên cạnh unit và integration test.

## 19. Kiểm thử lost update trong database bằng hai transaction

Để kiểm tra lost update ở tầng database, cần tạo hai transaction độc lập. Một kịch bản có thể:

1. Tạo bản ghi với balance và version đã biết.
2. Mở connection A và connection B.
3. Cả hai transaction đọc cùng bản ghi.
4. Dùng latch ở test harness để xác nhận cả hai đã đọc xong.
5. Cho A cập nhật và commit.
6. Cho B cập nhật theo cách implementation đang dùng.
7. Đọc lại bằng connection thứ ba.
8. Kiểm tra invariant, version và số hàng cập nhật.

Nếu đang tái hiện lost update của câu lệnh ghi đè không có version, B có thể ghi lên dữ liệu của A tùy isolation level và database. Nếu đã dùng optimistic locking, B phải nhận conflict hoặc retry.

### Các chi tiết cần kiểm soát

- Mỗi transaction phải dùng connection riêng.
- Không vô tình dùng cùng một transaction hoặc cùng connection trong test.
- Xác minh isolation level của môi trường.
- Đặt timeout cho lock wait và barrier.
- Commit/rollback rõ ràng.
- Dọn dữ liệu test ngay cả khi một worker thất bại.
- Đọc trạng thái cuối sau khi cả hai transaction đã kết thúc.

### Vì sao test với fake không đủ?

Fake repository hữu ích để tạo interleaving ở tầng service. Nó không tái hiện MVCC, row lock, deadlock detection, unique constraint hoặc transaction isolation của database thật. Dùng integration test với đúng loại database hoặc môi trường tương đương để chứng minh các thuộc tính đó.

## 20. Transaction isolation và anomaly

Isolation level ảnh hưởng cách transaction nhìn thấy cập nhật từ transaction khác. Các anomaly thường được nhắc tới:

- Dirty read: đọc dữ liệu chưa commit.
- Non-repeatable read: cùng một hàng được đọc hai lần nhưng giá trị thay đổi do transaction khác commit.
- Phantom read: cùng một truy vấn điều kiện trả về tập hàng khác nhau giữa các lần đọc.
- Lost update: cập nhật dựa trên snapshot cũ làm mất thay đổi của transaction khác; cách ngăn phụ thuộc database, isolation và câu lệnh.

Tên isolation level trong chuẩn SQL không bảo đảm mọi database triển khai hoàn toàn giống nhau. Test phải chạy trên engine và cấu hình thực tế được hỗ trợ.

### Ma trận test isolation

| Anomaly cần xem xét | Cách điều khiển | Expected result |
|---|---|---|
| Dirty read | A cập nhật chưa commit; B đọc | B không thấy dữ liệu chưa commit ở mức isolation yêu cầu |
| Non-repeatable read | B đọc; A cập nhật và commit; B đọc lại | Theo isolation contract, giá trị có thể giữ snapshot hoặc phản ánh thay đổi |
| Phantom read | B truy vấn; A insert hàng thỏa điều kiện; B truy vấn lại | Theo isolation contract, tập kết quả được kiểm soát |
| Lost update | A và B đọc cùng version rồi cùng ghi | Một cập nhật conflict hoặc kết quả tuần tự hóa đúng |

Không viết expected result chung cho mọi isolation level. Hãy ghi rõ mức isolation, database engine và anomaly mà hệ thống phải ngăn.

## 21. Deadlock và lock contention

Deadlock xảy ra khi các transaction hoặc thread giữ tài nguyên và chờ tài nguyên do nhau giữ, tạo thành chu trình chờ. Lock contention là tình trạng nhiều thao tác phải chờ cùng một khóa, dù không tạo deadlock.

Ví dụ:

- Transaction A khóa hàng 1 rồi chờ hàng 2.
- Transaction B khóa hàng 2 rồi chờ hàng 1.

### Test deadlock

- Điều khiển A và B lấy khóa theo thứ tự ngược nhau.
- Đặt timeout có giới hạn để tránh test treo.
- Xác minh một transaction được chọn làm nạn nhân hoặc lỗi deadlock được trả theo contract.
- Xác minh transaction thất bại rollback hoàn toàn.
- Xác minh transaction còn lại có thể hoàn tất.
- Xác minh ứng dụng có retry hay không và retry không tạo side effect trùng.

### Test contention

- Đo thời gian chờ ở mức integration/performance test phù hợp.
- Xác minh timeout lock.
- Xác minh request bị từ chối hoặc retry khi vượt thời gian chờ.
- Xác minh lock được giải phóng sau exception và cancellation.

Unit test với fake lock không đủ để đo contention của database. Dùng test tích hợp và tải có kiểm soát cho câu hỏi này.

## 22. Kiểm thử idempotency và xử lý message trùng

Trong hệ thống phân tán, client hoặc broker có thể gửi lại cùng một yêu cầu/sự kiện. Nếu hai worker cùng kiểm tra “message chưa xử lý” rồi cùng xử lý, tác động có thể xảy ra hai lần.

Một quy trình không an toàn:

1. Kiểm tra idempotency key chưa có trong bảng processed.
2. Thực hiện thanh toán hoặc cập nhật nghiệp vụ.
3. Ghi key vào bảng processed.

Hai worker có thể cùng vượt qua bước kiểm tra trước khi một worker ghi key.

### Test case

- Hai request cùng idempotency key đến đồng thời.
- Cùng key và cùng payload.
- Cùng key nhưng payload khác.
- Worker A xử lý xong tác động nhưng lỗi trước khi ghi dấu hoàn tất.
- Worker A ghi dấu hoàn tất nhưng response bị mất.
- Worker B nhận message lặp sau khi A commit.
- Retry sau timeout hoặc sau restart.

Expected result cần xác minh số tác động nghiệp vụ, số bản ghi processed và response theo contract. Unique constraint trên idempotency key hoặc transaction/outbox có thể giúp bảo vệ, nhưng phải test bằng database thật.

### Exactly-once cần được định nghĩa cẩn thận

Hệ thống message thường có semantics giao nhận như at-most-once hoặc at-least-once. “Exactly once” ở cấp broker không tự bảo đảm tác động nghiệp vụ bên ngoài chỉ xảy ra một lần. Cần xác định phạm vi exactly-once: publish, consume, ghi database hay toàn bộ side effect.

## 23. Kiểm thử nhiều bước trong một nghiệp vụ

Một nghiệp vụ có thể gồm nhiều thao tác và nhiều invariant. Ví dụ đặt vé:

1. Kiểm tra chỗ còn trống.
2. Giữ chỗ.
3. Thu tiền.
4. Xác nhận vé.
5. Gửi sự kiện.

Nếu hai request cùng tranh chỗ cuối, test cần xác minh chỉ một request được giữ chỗ. Nếu thanh toán thất bại, chỗ được giải phóng theo chính sách. Nếu publish event thất bại sau commit, hệ thống có cơ chế outbox hoặc retry mà không tạo vé trùng.

### Ma trận tình huống

| Tình huống | Invariant/expected result |
|---|---|
| Hai khách cùng đặt chỗ cuối | Chỉ một booking được xác nhận |
| Một booking thanh toán thất bại | Không có vé ở trạng thái PAID |
| Retry cùng request | Không tạo booking hoặc payment trùng |
| Worker dừng giữa các bước | Có thể phục hồi theo trạng thái đã commit |
| Event được gửi lại | Consumer không lặp tác động nghiệp vụ |
| Hủy và xác nhận diễn ra đồng thời | Chỉ một chuyển trạng thái hợp lệ thắng theo quy tắc |

Các test ở cấp service có thể dùng fake để điều khiển luồng. Test transaction, outbox và constraint cần môi trường tích hợp.

## 24. Thiết kế test cho chuyển trạng thái cạnh tranh

Race condition không chỉ ảnh hưởng số đếm. Hai lệnh hợp lệ khi chạy riêng có thể cạnh tranh trên cùng một trạng thái.

Ví dụ một đơn hàng chỉ được chuyển từ PENDING sang PAID hoặc CANCELLED. Hai request cùng đến:

- Request A: xác nhận thanh toán.
- Request B: hủy đơn.

Nếu cả hai cùng đọc PENDING rồi ghi trạng thái mới, kết quả cuối có thể phụ thuộc vào lần ghi cuối, trong khi cả hai side effect đã xảy ra.

### Invariant

- Chỉ một chuyển trạng thái được chấp nhận nếu hai chuyển đổi loại trừ nhau.
- Không vừa thu tiền vừa hoàn tất hủy theo cách mâu thuẫn.
- Event phát ra phải tương ứng với chuyển trạng thái đã commit.
- Retry không phát event trùng.

### Test case

| ID | Hai thao tác cạnh tranh | Expected result |
|---|---|---|
| STATE-RACE-01 | PAID và CANCELLED cùng từ PENDING | Một chuyển đổi thành công theo chính sách |
| STATE-RACE-02 | Hai request PAID giống nhau | Idempotent hoặc conflict theo contract, không charge trùng |
| STATE-RACE-03 | CANCELLED lặp lại | Không phát tác động trùng |
| STATE-RACE-04 | Chuyển từ trạng thái terminal | Từ chối chuyển đổi trái phép |
| STATE-RACE-05 | Event publish sau commit | Không phát event cho transaction rollback |

Có thể bảo vệ bằng compare-and-set trạng thái, version, conditional update hoặc transaction lock. Test phải xác minh cả trạng thái lẫn side effect.

## 25. Chọn loại test theo ranh giới

Không phải mọi race condition đều được kiểm tra tốt nhất ở cùng một tầng.

| Mức test | Mục tiêu | Ví dụ |
|---|---|---|
| Unit | Kiểm tra hàm/đối tượng có đồng bộ trong phạm vi JVM | Atomic counter hoặc policy dùng lock |
| Component | Kiểm tra phối hợp service và repository fake | Hai request cùng reserve qua service |
| Integration | Kiểm tra transaction, row lock, version và constraint | Hai DB connection cập nhật cùng hàng |
| Contract | Kiểm tra conflict/retry/status giữa consumer và provider | API trả 409/412 theo contract |
| End-to-end | Kiểm tra hành trình có nhiều service cạnh tranh | Hai người dùng đặt chỗ cuối |
| Stress/soak | Tìm lỗi theo tải và nhiều lịch thực thi | Nhiều worker cùng cập nhật tài nguyên |

Một test unit có thể chứng minh CAS trên AtomicInteger. Nó không chứng minh optimistic locking của database. Một test end-to-end có thể phát hiện lỗi tích hợp nhưng khó tái hiện đúng interleaving. Dùng nhiều mức để bổ sung bằng chứng.

## 26. Stress test và kiểm thử nhiều lịch thực thi

Stress test chạy nhiều thao tác lặp lại để tăng khả năng bắt lỗi hiếm. Nó hữu ích sau khi đã có test deterministic.

Ví dụ:

- 20 thread cùng tăng một counter 10.000 lần.
- 50 request cùng đặt số lượng hữu hạn.
- Nhiều worker cùng xử lý một message key.
- Nhiều transaction cùng cập nhật một bản ghi.

### Oracle cho stress test

Nếu có N lần increment thành công, counter cuối phải tăng đúng N. Nếu có Q đơn vị tồn kho và tổng nhu cầu vượt Q, số reservation thành công không vượt Q và tồn kho không âm.

Không chỉ ghi “test không exception”. Lỗi mất cập nhật có thể không gây exception nhưng vẫn làm sai kết quả.

### Stress test không thay thế test deterministic

- Stress test phụ thuộc xác suất và có thể không tái hiện lỗi trong mỗi lần chạy.
- Test deterministic xác minh một interleaving cụ thể.
- Integration test xác minh semantics của database hoặc hệ thống ngoài.

Kết hợp các loại test giúp tăng độ tin cậy. Nếu stress test tìm thấy lỗi, lưu seed, input, số worker và trace để tạo một kịch bản tái hiện ổn định.

## 27. Tránh test đồng thời chập chờn

Các nguyên nhân phổ biến:

- Dùng sleep để đoán thread đã tới một điểm.
- Không đặt timeout cho latch/barrier/future.
- Dùng dữ liệu hoặc static state chung giữa test.
- Không shutdown executor.
- Không chờ tất cả worker hoàn tất trước khi assert.
- Assertion phụ thuộc thứ tự hoàn tất không được contract bảo đảm.
- Test dùng cùng database row và chạy song song với test khác.
- Không rollback hoặc dọn dữ liệu khi test fail.
- Tạo quá nhiều thread so với tài nguyên CI.

### Quy tắc thực hành

- Mỗi test sở hữu executor, barrier và dữ liệu riêng.
- Dùng latch/barrier tại đúng điểm cần điều khiển.
- Đặt timeout hữu hạn và thông báo lỗi có ngữ cảnh.
- Thu thập tất cả Future để lỗi trong worker không bị bỏ qua.
- Shutdown executor trong finally.
- Chờ termination sau shutdown.
- Nếu test timeout, hủy worker và giải phóng barrier đang chờ.
- Không để tác vụ nền tiếp tục ghi dữ liệu sau khi test kết thúc.
- Dùng namespace/ID riêng cho dữ liệu tích hợp.

## 28. Ví dụ thiết kế test theo Given/When/Then

### Lost update trên số dư

**Given**

- Tài khoản A-1 có số dư 100.000 đồng.
- Hai request hợp lệ, mỗi request rút 10.000 đồng.
- Hai thread được điều khiển để cùng đọc snapshot trước khi một thread ghi.

**When**

- Cả hai request thực hiện rút tiền.

**Then**

- Nếu nghiệp vụ cho phép cả hai rút, cả hai thao tác thành công.
- Số dư cuối bằng 80.000 đồng.
- Hai giao dịch rút được ghi nhận.
- Không có giao dịch bị mất hoặc ghi trùng.

### Check-then-act trên tồn kho

**Given**

- SKU-01 còn đúng một đơn vị.
- Hai khách cùng yêu cầu giữ một đơn vị.
- Hai lần kiểm tra availability được điều khiển để quan sát cùng snapshot.

**When**

- Hai yêu cầu cùng thực hiện reserve.

**Then**

- Chính xác một reserve thành công.
- Tồn kho còn 0.
- Chỉ một reservation được xác nhận.
- Không có tồn kho âm hoặc đơn vượt số lượng.

### Chuyển trạng thái đơn

**Given**

- Đơn ORD-01 đang ở trạng thái PENDING.
- Hai request đồng thời yêu cầu PAID và CANCELLED.

**When**

- Hai chuyển đổi được xử lý chồng lấn.

**Then**

- Một trạng thái cuối hợp lệ được chọn theo chính sách.
- Chỉ side effect của chuyển đổi thắng được commit.
- Không có event mâu thuẫn hoặc tác động thanh toán/hủy trùng.

## 29. Mẫu bảng test case đồng thời

Một test case đồng thời nên ghi thêm các thông tin mà test tuần tự không cần:

| Trường | Nội dung |
|---|---|
| Test ID | Mã test duy nhất |
| Requirement/Invariant ID | Quy tắc hoặc bất biến cần bảo vệ |
| Shared resource | Tài khoản, SKU, slot, coupon, bản ghi hoặc message key |
| Initial state | Trạng thái ban đầu |
| Actors | Số thread, request, transaction hoặc worker |
| Operations | Thao tác mỗi actor thực hiện |
| Interleaving | Điểm đồng bộ và thứ tự cần tái hiện |
| Isolation/lock | Cơ chế đồng bộ hoặc isolation level |
| Expected outcomes | Kết quả từng actor |
| Final invariant | Điều kiện phải đúng sau khi tất cả hoàn tất |
| Side effects | Bản ghi, event, payment hoặc reservation |
| Timeout/cleanup | Timeout, cancel, rollback và dọn worker |
| Evidence | Log có correlation ID, version, row count, trạng thái cuối |

### Ví dụ truy vết

| Requirement ID | Bất biến | Test ID | Bằng chứng |
|---|---|---|---|
| ACCOUNT-WD-01 | Không mất lần rút tiền thành công | ACCOUNT-RACE-01 | Số dư cuối và số giao dịch |
| INVENTORY-01 | Tồn kho không âm | INVENTORY-RACE-01 | Một reserve thành công, available = 0 |
| BOOKING-01 | Một slot chỉ có một booking | BOOKING-RACE-01 | Unique reservation và trạng thái slot |
| COUPON-ONCE-01 | Coupon dùng một lần | COUPON-RACE-01 | Số lần redeem bằng 1 |
| ORDER-STATE-01 | Chỉ một chuyển trạng thái xung đột được commit | ORDER-RACE-01 | Trạng thái cuối và event |
| IDEMPOTENCY-01 | Request lặp không lặp side effect | IDEMPOTENCY-RACE-01 | Một tác động nghiệp vụ |

## 30. Sai lầm thường gặp

- **Chỉ chạy hai thread rồi kết luận đã test race.** Không kiểm soát interleaving nên lỗi có thể không xuất hiện.
- **Dùng Thread.sleep để tạo race.** Không bảo đảm thứ tự và làm test chập chờn.
- **Chỉ assert response thành công.** Có thể cả hai request thành công nhưng trạng thái cuối sai.
- **Chỉ assert giá trị cuối.** Có thể side effect hoặc bản ghi trùng đã xảy ra.
- **Nhầm thread-safe method với thread-safe operation.** Read và write riêng lẻ an toàn không có nghĩa chuỗi read-modify-write an toàn.
- **Dùng volatile để sửa lost update.** Volatile không làm phép tăng hoặc check-then-act thành nguyên tử.
- **Dùng synchronized trong một pod để bảo vệ database nhiều pod.** Monitor không chia sẻ giữa các JVM.
- **Mock database lock rồi kết luận transaction đúng.** Fake không chứng minh semantics của engine thật.
- **Không xác minh số hàng cập nhật.** Conditional update có thể thất bại nhưng service vẫn báo thành công.
- **Retry mà không tính lại dữ liệu.** Retry với snapshot cũ có thể lặp lại lost update.
- **Đặt side effect trong vòng lặp CAS.** CAS thất bại có thể làm side effect chạy nhiều lần.
- **Không kiểm tra rollback.** Một bước lỗi có thể để lại trạng thái một phần.
- **Không đặt timeout và cleanup.** Test có thể treo hoặc để worker chạy sau khi kết thúc.
- **Stress test không có oracle.** Chạy nhiều vòng nhưng không phát hiện kết quả sai.
- **Không truy vết tới invariant.** Không biết test bảo vệ quy tắc nghiệp vụ nào.

## 31. Quy trình thiết kế test cho race condition

1. **Đọc quy tắc nghiệp vụ.** Xác định thao tác nào có thể xảy ra đồng thời.
2. **Viết invariant.** Ghi trạng thái và side effect phải luôn đúng.
3. **Xác định shared resource.** Tài khoản, hàng tồn kho, slot, coupon, file, bản ghi hoặc key.
4. **Tách các bước.** Xác định read, check, calculate, write, commit và publish.
5. **Tìm cửa sổ cạnh tranh.** Đánh dấu khoảng giữa check và act hoặc giữa read và write.
6. **Chọn interleaving.** Mô tả thứ tự gây lỗi, ví dụ cả hai đọc trước khi một bên ghi.
7. **Chọn công cụ điều khiển.** Latch, barrier, phaser, test double hoặc transaction riêng.
8. **Chọn ranh giới test.** Unit/component cho logic; integration cho database và distributed boundary.
9. **Viết expected result.** Kiểm tra từng actor, trạng thái cuối, invariant và side effect.
10. **Kiểm tra cơ chế bảo vệ.** CAS, lock, version, conditional update hoặc constraint.
11. **Thử lỗi và retry.** Bao gồm timeout, rollback, conflict và tác vụ lặp.
12. **Bổ sung stress test.** Chạy nhiều lịch và tải để tìm interleaving chưa dự kiến.
13. **Thu thập bằng chứng.** Ghi actor, correlation ID, version, row count và trạng thái cuối.
14. **Dọn tài nguyên.** Hủy worker, shutdown executor, rollback và xóa dữ liệu test.
15. **Liên kết yêu cầu.** Gắn test ID với invariant hoặc requirement ID.

## 32. Checklist trước khi chấp nhận test đồng thời

- Hành vi cạnh tranh và shared resource được xác định rõ.
- Bất biến nghiệp vụ có thể kiểm tra được.
- Test phân biệt kết quả của từng actor và trạng thái cuối.
- Interleaving gây lỗi được điều khiển tại đúng điểm.
- Không dùng sleep để giả định thứ tự thread.
- Start gate không bị nhầm là bằng chứng đã tạo đúng interleaving.
- Có timeout cho barrier, latch và Future.
- Worker được thu thập kết quả và lỗi không bị bỏ qua.
- Executor được shutdown và termination được xác minh.
- Test không chia sẻ mutable fixture với test khác.
- Side effect và số bản ghi được kiểm tra cùng trạng thái dữ liệu.
- CAS/lock/version/conditional update được xác minh theo hợp đồng.
- Database test dùng connection và transaction độc lập khi cần.
- Isolation level và database engine được ghi rõ.
- Rollback, conflict, retry và cancellation được kiểm tra.
- Không dùng unit fake để kết luận row lock hoặc transaction thật hoạt động.
- Có stress test bổ sung khi rủi ro và chi phí lỗi đủ cao.
- Mọi test có ID và liên kết tới invariant/requirement.

Race condition, lost update và check-then-act đều bắt nguồn từ việc nhiều thao tác cùng cạnh tranh trên một trạng thái hoặc tài nguyên. Khi test bắt đầu từ bất biến, điều khiển được interleaving và xác minh cả kết quả lẫn side effect, lỗi đồng thời có thể được tái hiện và chẩn đoán. Giải pháp nguyên tử, khóa hoặc version chỉ được coi là bảo vệ đúng khi test chứng minh nó giữ được invariant tại đúng ranh giới nơi dữ liệu được chia sẻ.
