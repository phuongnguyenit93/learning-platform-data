# Hành động tại barrier và hoàn tất một chặng

## 1. Vì sao cần hành động khi các luồng cùng đến barrier?

Trong một quy trình chia thành nhiều chặng, các worker có thể xử lý dữ liệu độc lập rồi phải đồng bộ trước khi chuyển sang chặng tiếp theo. Ví dụ, mỗi worker tính một phần của báo cáo; khi tất cả hoàn tất, hệ thống cần gộp kết quả, kiểm tra điều kiện và công bố trạng thái chung.

`CyclicBarrier` hỗ trợ điểm đồng bộ có thể tái sử dụng giữa các nhóm luồng. Nó còn cho phép đăng ký một **barrier action**: hành động được thực hiện một lần khi tất cả party đã đến barrier, trước khi các luồng được giải phóng để tiếp tục.

`Phaser` (bổ sung từ Java 7) mở rộng mô hình đồng bộ theo phase, hỗ trợ số party thay đổi và một hook `onAdvance` để xử lý lúc một phase sắp hoàn tất. Đây là API chuẩn vẫn được sử dụng; phần này được phân biệt rõ với các API Java 5.

Bài thuộc chương **Phối hợp tác vụ** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào thời điểm chạy barrier action, cách xử lý kết quả của một chặng, vòng đời phase, lỗi khi barrier bị phá vỡ, và cách thiết kế hành động hoàn tất ngắn, an toàn khi nhiều luồng cùng tham gia.

## 2. Barrier action của CyclicBarrier

`CyclicBarrier` được tạo với số party cố định và có thể nhận một `Runnable` làm hành động tại barrier:

~~~java
import java.util.concurrent.CyclicBarrier;

Runnable action = new Runnable() {
    public void run() {
        combineResults();
    }
};

CyclicBarrier barrier = new CyclicBarrier(4, action);
~~~

Mỗi party gọi `await()` khi hoàn tất phần việc của mình. Khi party cuối cùng đến:

1. Barrier nhận đủ số lần arrival của generation hiện tại.
2. Barrier action được chạy đúng một lần cho generation đó.
3. Khi action hoàn tất bình thường, các party đang chờ được giải phóng.
4. Barrier chuyển sang generation tiếp theo và có thể được dùng lại.

Barrier action chạy trong luồng làm cho barrier đủ party, tức luồng đến cuối cùng. Nó không chạy trên một executor riêng và cũng không mặc định chạy trên một thread chuyên dụng.

Vì thế, nếu action mất nhiều thời gian, luồng cuối cùng đến barrier phải thực hiện toàn bộ thời gian đó; các party còn lại vẫn chờ. Hãy giữ action ngắn, có giới hạn thời gian và tránh I/O hoặc thao tác có thể chờ lâu.

## 3. Ví dụ: gộp kết quả sau mỗi vòng tính toán

Giả sử bốn worker tính bốn phần của cùng một báo cáo. Sau khi tất cả hoàn tất, barrier action cộng các phần lại:

~~~java
import java.util.concurrent.CyclicBarrier;

public class BarrierActionDemo {

    private static final int WORKERS = 4;
    private static final int[] partials = new int[WORKERS];
    private static int total;

    public static void main(String[] args) {
        Runnable mergeAction = new Runnable() {
            public void run() {
                int sum = 0;
                for (int i = 0; i < partials.length; i++) {
                    sum += partials[i];
                }
                total = sum;
                System.out.println("Tổng chặng: " + total);
            }
        };

        final CyclicBarrier barrier =
            new CyclicBarrier(WORKERS, mergeAction);

        for (int i = 0; i < WORKERS; i++) {
            final int workerId = i;

            Thread worker = new Thread(new Runnable() {
                public void run() {
                    try {
                        partials[workerId] = calculate(workerId);
                        barrier.await();
                        System.out.println(
                            "Worker " + workerId + " tiếp tục"
                        );
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    } catch (Exception e) {
                        reportFailure(workerId, e);
                    }
                }
            });

            worker.start();
        }
    }

    private static int calculate(int workerId) {
        return (workerId + 1) * 10;
    }

    private static void reportFailure(int workerId, Exception error) {
        System.err.println("Worker " + workerId + " thất bại: " + error);
    }
}
~~~

Ví dụ minh họa rằng barrier action có thể tổng hợp dữ liệu do các worker tạo ra trước khi chúng tiếp tục. Trong ứng dụng thật, cần xử lý interruption và lỗi tác vụ theo chính sách riêng; không nên chỉ log lỗi rồi để các worker còn lại chờ vô hạn tại barrier. Hãy phối hợp hủy nhóm hoặc đặt timeout cho chặng.

### Vì sao barrier action nhìn thấy dữ liệu worker đã ghi?

Hợp đồng memory consistency của `CyclicBarrier` quy định: các hành động trước khi một party gọi `await()` xảy ra trước hành động barrier action; barrier action lại xảy ra trước các hành động sau khi `await()` trả về thành công ở các party khác.

Quan hệ happens-before này cho phép barrier action đọc các phần kết quả mà worker đã ghi trước khi đến barrier, và worker sau barrier quan sát được dữ liệu được công bố bởi action. Tất cả các party phải tuân thủ cùng giao thức; không ghi dữ liệu sau khi đã gọi `await()` rồi kỳ vọng action sẽ chờ phần ghi đó.

## 4. Barrier action chạy ở luồng nào và lúc nào?

Barrier action chạy bởi party cuối cùng làm số arrival đạt ngưỡng. Nó chạy đồng bộ bên trong lần gọi `await()` của party đó.

Hệ quả:

- Party cuối cùng không thoát khỏi `await()` cho đến khi action hoàn tất.
- Các party khác vẫn chờ action hoàn tất.
- Action có thể truy cập kết quả đã được các party công bố trước `await()`.
- Action không được giả định rằng nó đang chạy trên main thread hoặc một executor cụ thể.
- Nếu action ném exception, generation hiện tại bị đánh dấu broken.

Không dùng barrier action để khởi chạy một tác vụ rồi chờ tác vụ đó cần chính barrier mở mới có thể tiếp tục. Ví dụ, action không nên submit worker vào một pool đã cạn worker rồi gọi `Future.get()` nếu những task được submit cần party hiện tại thoát khỏi barrier. Đây là một dạng chờ vòng có thể làm toàn bộ tiến trình bị treo.

## 5. Barrier action nên làm gì?

Barrier action phù hợp với công việc ngắn, chỉ xảy ra một lần khi một generation hoàn tất:

- Gộp các kết quả partial đã được chuẩn bị trước.
- Kiểm tra invariant giữa các phần kết quả.
- Cập nhật một trạng thái tổng hợp cho chặng tiếp theo.
- Tăng bộ đếm số chặng đã hoàn tất.
- Chọn nhánh xử lý tiếp theo dựa trên kết quả chung.
- Ghi nhận một metric nhẹ về thời gian hoặc trạng thái hoàn tất.

Nên tránh:

- Gọi network hoặc database đồng bộ.
- Chờ `Future`, `CountDownLatch` hoặc một barrier khác nếu các worker liên quan còn bị chặn.
- Thực hiện vòng lặp không giới hạn hoặc tính toán không có giới hạn.
- Gọi `await()` đệ quy trên chính barrier đó.
- Ném exception như một cách báo trạng thái nghiệp vụ thông thường.

Nếu công việc hoàn tất cần I/O, có thể ghi nhận trạng thái hoặc tạo một snapshot ngắn tại barrier, sau đó để một thành phần khác xử lý I/O theo cơ chế có giới hạn. Cần bảo đảm dữ liệu snapshot bất biến hoặc được bảo vệ đúng cách sau khi rời barrier.

## 6. Barrier action thất bại: BrokenBarrierException

Một `CyclicBarrier` có thể đi vào trạng thái broken nếu một party rời khỏi lần chờ theo cách làm generation không thể hoàn tất, ví dụ:

- Một party đang chờ bị interrupt.
- Một party gọi `await()` với timeout rồi hết thời gian.
- Barrier action ném exception.
- Barrier bị `reset()` trong khi có party đang chờ.

Khi action ném exception, luồng đang thực thi action nhận exception đó; các party còn chờ nhận `BrokenBarrierException`. Barrier không giải phóng các party như một generation thành công.

Ví dụ xử lý:

~~~java
try {
    barrier.await();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    handleCancellation();
} catch (BrokenBarrierException e) {
    handleBrokenGeneration();
}
~~~

Nếu dùng `await(timeout, unit)`, cần xử lý thêm `TimeoutException`.

Không coi `BrokenBarrierException` là dấu hiệu “đã đến barrier bình thường”. Nó cho biết generation không hoàn tất theo giao thức. Ứng dụng cần quyết định hủy cả chặng, khởi tạo generation mới hoặc phục hồi dữ liệu một cách có kiểm soát.

### Exception trong barrier action

Barrier action thường là `Runnable`, không khai báo checked exception. Nếu action gặp lỗi nghiệp vụ, hãy chọn chính sách rõ ràng:

- Chuyển lỗi thành trạng thái thất bại được lưu ở nơi chia sẻ an toàn.
- Ném unchecked exception nếu generation không thể tiếp tục.
- Ghi metric/log phù hợp nhưng tránh để logging đồng bộ kéo dài thời gian chờ tại barrier.

Đừng nuốt exception rồi để worker tiếp tục với dữ liệu tổng hợp chưa hoàn chỉnh.

## 7. Timeout và interruption tại barrier

Có thể chờ barrier với timeout:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    int arrivalIndex = barrier.await(5, TimeUnit.SECONDS);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    cancelCurrentWork();
} catch (TimeoutException e) {
    handleMissingParty();
} catch (BrokenBarrierException e) {
    recoverGeneration();
}
~~~

Nếu timeout xảy ra, barrier bị broken cho generation hiện tại và các party đang chờ khác cũng nhận `BrokenBarrierException`. Một party bị interrupt trong lúc chờ cũng có thể làm generation bị broken.

Timeout phải phản ánh deadline của chặng. Nếu mỗi worker tự đặt timeout dài khác nhau, worker có timeout ngắn hơn có thể phá generation trước khi các worker còn lại đến. Hãy thống nhất chính sách timeout và xử lý hủy cho toàn nhóm.

Nếu cần tính deadline tổng thể qua nhiều thao tác, dùng `System.nanoTime()` để đo thời gian trôi qua, rồi truyền thời gian còn lại vào lần `await(timeout, unit)`; không cấp lại toàn bộ ngân sách thời gian sau mỗi lần retry.

## 8. Arrival index: nhận biết party cuối cùng

`await()` trả về một số nguyên arrival index. Party đến đầu tiên nhận index `getParties() - 1`; party đến cuối cùng nhận index `0`.

Ví dụ:

~~~java
int arrivalIndex = barrier.await();

if (arrivalIndex == 0) {
    // Party này là party cuối cùng đến barrier.
}
~~~

Có thể dùng index để chạy một thao tác chỉ do party cuối thực hiện, nhưng khi đã có barrier action thì thường nên đặt phần xử lý chung trong action. Nếu tự kiểm tra index, cần bảo đảm code không vô tình chạy một thao tác tổng hợp khác nhau hoặc nhiều lần.

Không nhầm arrival index với ID worker, thứ tự tạo thread hay thứ tự hoàn tất công việc. Nó chỉ mô tả vị trí đến của party trong generation đó.

## 9. CyclicBarrier có thể tái sử dụng qua nhiều chặng

Sau khi barrier action chạy thành công và các party được giải phóng, `CyclicBarrier` tự động chuyển sang generation mới. Cùng một barrier có thể dùng trong vòng lặp:

~~~java
final CyclicBarrier barrier =
    new CyclicBarrier(workerCount, mergeCurrentRound);

for (int round = 0; round < rounds; round++) {
    calculateRound(round);
    barrier.await();
}
~~~

Mỗi vòng phải có đúng số party đến barrier. Nếu một worker bỏ qua một vòng hoặc gọi `await()` nhiều lần hơn các worker khác, các party có thể bị ghép nhầm generation hoặc chờ mãi ở một generation không đủ arrival.

Barrier không tự gắn nhãn chặng nghiệp vụ. Nếu worker xử lý nhiều vòng, ứng dụng cần quản lý số vòng và dữ liệu partial tương ứng để không trộn kết quả của hai generation.

### Không tự reset để che lỗi phối hợp

`reset()` đưa barrier về trạng thái ban đầu và làm các party đang chờ trong generation cũ nhận `BrokenBarrierException`. Dùng reset như thao tác phục hồi có chủ đích, không gọi định kỳ để tránh timeout hoặc party bị thiếu. Trước khi tái sử dụng sau reset, cần điều phối để không còn worker cũ tiếp tục gửi arrival cho chặng trước.

## 10. Phaser: phối hợp các phase có số party thay đổi

`Phaser` được bổ sung từ Java 7. Nó mở rộng mô hình barrier bằng cách chia tiến trình thành các phase và cho phép đăng ký hoặc deregister party trong quá trình chạy.

Các phương thức chính:

| Phương thức | Ý nghĩa |
|---|---|
| `register()` | Đăng ký thêm một party |
| `bulkRegister(n)` | Đăng ký nhiều party |
| `arrive()` | Báo party đã đến phase hiện tại, không chờ phase advance |
| `arriveAndAwaitAdvance()` | Báo đến và chờ phase tiếp theo |
| `arriveAndDeregister()` | Báo đến rồi rời khỏi các phase sau |
| `awaitAdvance(phase)` | Chờ phase đã chỉ định tiến lên |
| `awaitAdvanceInterruptibly(phase)` | Chờ có thể bị interrupt hoặc timeout |
| `onAdvance(phase, registeredParties)` | Hook tùy biến khi phase sắp tiến lên |

Phaser phù hợp khi số worker thay đổi giữa các chặng, hoặc khi một tiến trình có nhiều bước mà mỗi bước cần tất cả party đang đăng ký hoàn tất trước khi tiếp tục.

Khác với `CyclicBarrier`, `Phaser` không yêu cầu số party cố định cho toàn bộ vòng đời. Party có thể đăng ký thêm hoặc deregister khi không còn tham gia phase sau.

## 11. onAdvance: hành động khi một phase hoàn tất

`Phaser` có phương thức bảo vệ `onAdvance(int phase, int registeredParties)` để lớp con tùy biến hành vi khi phase hiện tại sắp chuyển sang phase tiếp theo.

Phương thức được gọi bởi party làm phase đủ arrival. Hai tham số:

- `phase`: số phase hiện tại, bắt đầu từ 0.
- `registeredParties`: số party còn đăng ký tại thời điểm advance.

Nếu `onAdvance` trả về `true`, phaser kết thúc sau lần advance đó. Nếu trả `false`, phaser tiếp tục phase kế tiếp. Cài đặt mặc định kết thúc khi số registered parties bằng 0.

Ví dụ dừng sau ba phase:

~~~java
import java.util.concurrent.Phaser;

final class WorkPhaser extends Phaser {
    private final int maxPhases;

    WorkPhaser(int parties, int maxPhases) {
        super(parties);
        this.maxPhases = maxPhases;
    }

    protected boolean onAdvance(
            int phase,
            int registeredParties) {

        System.out.println(
            "Hoàn tất phase " + phase
            + ", parties=" + registeredParties
        );

        return registeredParties == 0
            || phase + 1 >= maxPhases;
    }
}
~~~

Với `maxPhases = 3`, các phase 0, 1 và 2 được hoàn tất; khi phase 2 advance, hook trả `true` và phaser đi vào trạng thái terminated.

`onAdvance` là hook đồng bộ trong luồng kích hoạt advance. Hãy giữ nó ngắn và không chờ một party khác phải đến phase hiện tại; tất cả party đã cần đến để hook được gọi. Không dùng hook để chạy một công việc dài hoặc I/O.

## 12. Ví dụ Phaser với các worker chạy nhiều phase

~~~java
import java.util.concurrent.Phaser;

public class PhaserDemo {

    static final class Worker implements Runnable {
        private final int id;
        private final Phaser phaser;

        Worker(int id, Phaser phaser) {
            this.id = id;
            this.phaser = phaser;
        }

        public void run() {
            try {
                for (int phase = 0; phase < 3; phase++) {
                    doPhaseWork(id, phase);
                    int nextPhase = phaser.arriveAndAwaitAdvance();

                    if (nextPhase < 0) {
                        return;
                    }
                }
            } finally {
                phaser.arriveAndDeregister();
            }
        }
    }

    public static void main(String[] args) {
        final int workers = 3;
        Phaser phaser = new Phaser(workers);

        for (int i = 0; i < workers; i++) {
            new Thread(new Worker(i, phaser)).start();
        }
    }

    private static void doPhaseWork(int workerId, int phase) {
        System.out.println(
            "Worker " + workerId + " xử lý phase " + phase
        );
    }
}
~~~

Ví dụ minh họa vòng đời worker. Vì `Phaser` được khởi tạo với đúng ba party, mỗi worker là một party đã đăng ký. Trong ví dụ này worker chạy ba phase rồi `finally` gọi `arriveAndDeregister()` để rời phaser.

Khi dùng subclass `WorkPhaser` ở phần trước, hook có thể kết thúc phaser sau số phase cấu hình. Khi phaser terminated, `arriveAndAwaitAdvance()` có thể trả về phase âm; worker nên kiểm tra kết quả nếu việc tiếp tục phase sau phụ thuộc trạng thái phaser.

Không gọi `arriveAndDeregister()` trong `finally` sau khi worker đã deregister trước đó ở một nhánh khác; mỗi party chỉ được deregister theo đúng vòng đời đã đăng ký. Hãy thiết kế một đường kết thúc duy nhất hoặc theo dõi trạng thái đăng ký rõ ràng.

## 13. Khác nhau giữa barrier action và onAdvance

Hai hook đều chạy khi nhóm đã đến điểm đồng bộ, nhưng thuộc hai abstraction khác nhau:

| Tiêu chí | `CyclicBarrier` barrier action | `Phaser.onAdvance` |
|---|---|---|
| API | Java 5 | Java 7 |
| Mô hình | Barrier có số party cố định | Phaser với party có thể đăng ký/deregister |
| Thời điểm | Khi party cuối cùng gọi `await()` | Khi party cuối cùng làm phase advance |
| Cách khai báo | Truyền `Runnable` vào constructor | Override phương thức protected |
| Giá trị trả về | Không có | `true` để terminate, `false` để tiếp tục |
| Tái sử dụng | Tự chuyển generation sau khi action thành công | Tự chuyển phase nếu hook không terminate |
| Thích hợp | Nhóm cố định, mỗi vòng có một thao tác gộp | Quy trình nhiều phase, số party thay đổi hoặc có điều kiện dừng |

Không coi `onAdvance` là một bản sao có tên khác của barrier action. Nó còn quyết định vòng đời phaser và nhận số phase/registered parties để đưa ra quyết định kết thúc.

Nếu số party cố định và mỗi vòng chỉ cần gộp kết quả, `CyclicBarrier` thường đơn giản hơn. Nếu số party thay đổi, có nhiều phase và cần hook quyết định kết thúc, `Phaser` phù hợp hơn.

## 14. Visibility và công bố kết quả giữa các phase

Các cơ chế đồng bộ không chỉ làm cho luồng chờ đúng thời điểm; chúng còn tạo quan hệ memory consistency theo hợp đồng API.

Với `CyclicBarrier`, hành động trước `await()` của một party xảy ra trước barrier action; barrier action xảy ra trước hành động sau khi `await()` trả về thành công ở các party khác.

Với `Phaser`, các hành động trước khi arrive xảy ra trước phase advance; phase advance xảy ra trước các hành động sau khi một party khác hoàn tất chờ advance tương ứng.

Ví dụ, worker ghi kết quả riêng trước khi arrive; hook tổng hợp có thể đọc kết quả đó; worker ở phase tiếp theo có thể sử dụng kết quả đã công bố. Tuy nhiên, mọi dữ liệu phải được truy cập theo đúng giao thức đồng bộ. Một luồng không được ghi dữ liệu liên quan sau arrival rồi kỳ vọng hook hiện tại sẽ thấy phần ghi đó.

Nếu kết quả là object mutable được chia sẻ qua nhiều phase, hãy xác định rõ phase nào được phép sửa và phase nào chỉ đọc. Barrier không tự biến object mutable thành immutable.

## 15. Xử lý lỗi của một party trong cả chặng

Barrier chỉ biết party đã đến, bị interrupt hoặc timeout; nó không biết một worker có tính đúng kết quả hay không. Nếu worker gặp lỗi trước khi đến barrier, các party còn lại có thể chờ mãi nếu không có timeout hoặc giao thức hủy.

Một thiết kế cần có:

- Deadline cho mỗi chặng hoặc một deadline tổng thể.
- Cách báo lỗi worker tới coordinator.
- Cách hủy hoặc đánh dấu chặng thất bại.
- Cách xử lý các worker đang chờ barrier.
- Cách dọn dẹp tài nguyên và dữ liệu partial.
- Chính sách retry hoặc khởi tạo generation/phase mới.

Không để một worker chỉ log lỗi rồi thoát, trong khi các worker khác vẫn chờ đủ party. Hãy bảo đảm mọi đường lỗi đều có tín hiệu phối hợp, ví dụ interrupt các worker còn lại, timeout barrier hoặc dùng một trạng thái thất bại được công bố an toàn.

Với `Phaser`, party kết thúc sớm có thể gọi `arriveAndDeregister()` để giảm số party của các phase sau. Nếu party vẫn còn cần báo arrival của phase hiện tại trước khi rời, dùng đúng thao tác kết hợp theo hợp đồng; không deregister tùy tiện khi những party khác đang phụ thuộc vào số lượng đăng ký.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Barrier action thực hiện I/O lâu | Party cuối và các party khác cùng bị giữ tại barrier | Giữ action ngắn; chuyển I/O sang bước riêng |
| Nghĩ action chạy trên executor riêng | Dùng sai giả định về thread và context | Nhớ action chạy trên party cuối đến barrier |
| Action ném exception nhưng worker vẫn tiếp tục như thành công | Dữ liệu chặng có thể không hoàn chỉnh | Xử lý broken generation và hủy/khôi phục rõ ràng |
| Một party bỏ qua `await()` | Các party khác có thể chờ mãi | Timeout và giao thức hủy toàn nhóm |
| Gọi `await()` đệ quy trong barrier action | Tự chờ barrier chưa thể mở | Không chờ lại chính barrier trong action |
| Dùng arrival index như worker ID | Nhầm thứ tự đến với danh tính worker | Chỉ dùng index để nhận biết thứ tự arrival |
| Reset barrier để che party bị thiếu | Generation cũ bị phá vỡ và lỗi khó truy vết | Reset như thao tác phục hồi có điều phối |
| Trộn dữ liệu của hai generation | Kết quả tổng hợp sai | Gắn dữ liệu với số vòng/chặng và quản lý vòng đời |
| `onAdvance` thực hiện tác vụ dài | Party cuối giữ tiến trình advance lâu | Hook chỉ làm việc ngắn và không blocking |
| Quên kiểm tra phase âm sau termination | Worker có thể tiếp tục sai sau khi phaser kết thúc | Kiểm tra kết quả advance và `isTerminated()` |
| Deregister một party nhiều lần | Sai số party hoặc lỗi trạng thái | Quản lý rõ vòng đời đăng ký/deregister |
| Nghĩ barrier bảo vệ object mutable ở mọi thời điểm | Có thể có race sau khi qua barrier | Tuân thủ ownership theo phase hoặc đồng bộ riêng |

## 17. Ví dụ thực hành: nhiều chặng có bước tổng hợp

Một pipeline có ba worker, mỗi worker tính một phần cho từng chặng. Barrier action tổng hợp kết quả sau mỗi chặng và chuẩn bị trạng thái cho chặng tiếp theo:

~~~java
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.TimeoutException;

public class MultiStageBarrier {

    private static final int PARTIES = 3;
    private static final int STAGES = 4;
    private static final int[] partial = new int[PARTIES];
    private static volatile int stageTotal;

    public static void main(String[] args) {
        final CyclicBarrier barrier = new CyclicBarrier(
            PARTIES,
            new Runnable() {
                public void run() {
                    int sum = 0;
                    for (int i = 0; i < partial.length; i++) {
                        sum += partial[i];
                    }
                    stageTotal = sum;
                    System.out.println(
                        "Stage hoàn tất, total=" + stageTotal
                    );
                }
            }
        );

        for (int i = 0; i < PARTIES; i++) {
            final int id = i;
            new Thread(new Runnable() {
                public void run() {
                    try {
                        for (int stage = 0; stage < STAGES; stage++) {
                            partial[id] = calculate(id, stage);
                            barrier.await(10, TimeUnit.SECONDS);
                            consumeStageTotal(stageTotal);
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    } catch (BrokenBarrierException e) {
                        reportBrokenStage(id);
                    } catch (TimeoutException e) {
                        reportTimeout(id);
                    }
                }
            }).start();
        }
    }

    private static int calculate(int worker, int stage) {
        return (worker + 1) * (stage + 1);
    }

    private static void consumeStageTotal(int total) {
        // Dùng kết quả đã được barrier action công bố.
    }

    private static void reportBrokenStage(int worker) {
        // Báo coordinator rằng generation đã bị phá vỡ.
    }

    private static void reportTimeout(int worker) {
        // Báo coordinator và hủy/khôi phục chặng.
    }
}
~~~

Ví dụ cho thấy barrier có thể tái sử dụng nhiều lần và action chạy một lần sau mỗi chặng. Mảng `partial` có một slot riêng cho mỗi worker; mỗi worker chỉ ghi slot của mình trước khi await. Barrier action chỉ đọc các slot sau khi tất cả party đã đến.

Trong ứng dụng thật, cần thiết kế hủy toàn nhóm khi một worker gặp lỗi, tránh để worker còn lại chờ hết timeout không cần thiết. `stageTotal` được khai báo volatile để ví dụ nhấn mạnh việc công bố kết quả, dù quan hệ happens-before của barrier đã hỗ trợ các party sau khi await thành công. Cũng cần bảo đảm mỗi worker chỉ chạy một lần cho mỗi stage và không ghi đè slot khi action đang tổng hợp.

## 18. Bài tập tự kiểm tra

### Bài 1 — Thời điểm barrier action

Một `CyclicBarrier` có bốn party và một barrier action. Action chạy bao nhiêu lần khi cả bốn party gọi `await()` thành công một lần?

**Đáp án:** Một lần cho generation đó. Action chạy bởi party cuối cùng đến barrier, trước khi các party được giải phóng.

### Bài 2 — Luồng thực thi action

Barrier action có chạy trên một thread riêng do `CyclicBarrier` tạo ra không?

**Đáp án:** Không. Nó chạy đồng bộ trong luồng làm party cuối cùng đến barrier.

### Bài 3 — Exception trong action

Nếu barrier action ném unchecked exception, các party còn chờ nhận gì?

**Đáp án:** Generation bị broken; party chạy action nhận exception, các party còn chờ nhận `BrokenBarrierException`.

### Bài 4 — Arrival index

Party cuối cùng đến barrier nhận arrival index nào?

**Đáp án:** `0`. Party đến đầu tiên nhận `getParties() - 1`.

### Bài 5 — Tái sử dụng

Sau một generation thành công, có cần tạo `CyclicBarrier` mới cho vòng tiếp theo không?

**Đáp án:** Không. `CyclicBarrier` tự chuyển sang generation mới và có thể được dùng lại nếu các party tiếp tục tuân thủ cùng giao thức.

### Bài 6 — Phaser hook

`Phaser.onAdvance(phase, registeredParties)` trả `true` có ý nghĩa gì?

**Đáp án:** Phaser kết thúc sau lần advance đó. Những thao tác chờ phase cần kiểm tra trạng thái terminated.

### Bài 7 — Party rời sớm

Một worker không tham gia các phase tiếp theo của `Phaser`. Nên làm gì để số party được điều chỉnh?

**Đáp án:** Gọi `arriveAndDeregister()` theo đúng vòng đời party, để báo đến phase hiện tại và rời khỏi các phase sau.

### Bài 8 — Chọn abstraction

Một nhóm có số worker cố định và cần gộp kết quả sau mỗi vòng. Nên bắt đầu với `CyclicBarrier` hay `Phaser`?

**Đáp án:** `CyclicBarrier` thường đơn giản hơn. Dùng `Phaser` khi cần party đăng ký/deregister động hoặc hook phase có điều kiện kết thúc.

## 19. Ghi nhớ khi áp dụng trong Java hiện đại

**Barrier action là bước hoàn tất một generation của `CyclicBarrier`; `Phaser.onAdvance` là hook xử lý khi một phase tiến lên.** Barrier action chạy đúng một lần bởi party cuối cùng đến, trước khi các party được giải phóng. Nếu action ném exception, generation bị broken; các party cần xử lý lỗi và phục hồi theo một giao thức chung.

Giữ action và `onAdvance` ngắn, không thực hiện I/O lâu, không chờ một party khác cần chính barrier/phase mở để tiếp tục. Dùng timeout, interruption và cơ chế báo lỗi để tránh một worker thoát âm thầm khiến cả nhóm chờ mãi. Gắn dữ liệu với generation hoặc phase để không trộn kết quả giữa các chặng.

`CyclicBarrier` phù hợp với nhóm party cố định và có thể tái sử dụng. `Phaser` (Java 7+) phù hợp với số party thay đổi và quy trình nhiều phase; trả `true` từ `onAdvance` để kết thúc phaser. Cả hai cung cấp quan hệ memory consistency qua điểm đồng bộ, nhưng không thay thế việc thiết kế ownership, trạng thái lỗi và vòng đời dữ liệu dùng chung.
