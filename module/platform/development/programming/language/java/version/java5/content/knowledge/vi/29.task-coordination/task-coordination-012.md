# Lựa chọn công cụ phối hợp theo quan hệ giữa các tác vụ

## 1. Bắt đầu từ quan hệ giữa các tác vụ

Trong một ứng dụng đa luồng, câu hỏi quan trọng không chỉ là có bao nhiêu luồng mà là các tác vụ liên hệ với nhau như thế nào. Có tác vụ chạy độc lập, có tác vụ phải chờ kết quả của tác vụ khác, có nhóm tác vụ cùng hoàn thành một pha, có producer tạo dữ liệu cho consumer, và có nhiều tác vụ tranh nhau một tài nguyên hữu hạn.

Mỗi quan hệ cần một cơ chế phối hợp khác nhau. Dùng sai công cụ thường dẫn đến chờ không cần thiết, khó hủy tác vụ, deadlock, giới hạn tài nguyên không chính xác hoặc code khó kiểm chứng.

Các API nền tảng từ Java 5 như ExecutorService, Future, CountDownLatch, CyclicBarrier, Semaphore, BlockingQueue và các lock vẫn được dùng trong Java hiện đại. Những API bổ sung sau đó như Phaser (Java 7) và CompletableFuture (Java 8) mở rộng cách biểu đạt phối hợp nhiều pha và chuỗi phụ thuộc bất đồng bộ.

Sau bài học, bạn có thể:

- Nhận diện quan hệ độc lập, phụ thuộc, hội tụ, đồng bộ theo pha, producer-consumer và tranh chấp tài nguyên.
- Phân biệt công cụ thực thi tác vụ với công cụ phối hợp giữa các tác vụ.
- Chọn giữa Future, CompletableFuture, CompletionService, CountDownLatch, CyclicBarrier, Phaser, Semaphore và BlockingQueue.
- Thiết kế timeout, interruption, cancellation và lifecycle của executor.
- Tránh dùng một primitive đồng bộ để giải quyết một quan hệ mà nó không mô hình hóa tốt.

## 2. Bản đồ lựa chọn nhanh

| Quan hệ giữa tác vụ | Câu hỏi cần giải quyết | Công cụ thường phù hợp |
| --- | --- | --- |
| Độc lập | Chạy nhiều công việc và thu kết quả | ExecutorService + Future |
| Nhiều nhánh cùng bắt đầu, chờ tất cả hoàn tất | Khi nào có thể tổng hợp kết quả? | invokeAll, CountDownLatch, CompletableFuture.allOf |
| Một tác vụ phụ thuộc kết quả tác vụ khác | Làm sao nối bước mà không chặn luồng gọi? | CompletableFuture |
| Lấy tác vụ nào xong trước | Xử lý kết quả theo thứ tự hoàn thành | CompletionService |
| Các luồng cùng tới một điểm rồi đi tiếp | Đồng bộ một nhóm có số thành viên cố định | CyclicBarrier |
| Nhóm tham gia qua nhiều pha | Làm sao chờ từng pha, có thể thêm/bớt participant? | Phaser |
| Một tín hiệu hoàn tất một lần | Nhiều luồng chờ một sự kiện xảy ra | CountDownLatch |
| Producer tạo dữ liệu cho consumer | Truyền dữ liệu và chặn khi rỗng/đầy | BlockingQueue |
| Giới hạn số tác vụ dùng tài nguyên đồng thời | Chỉ cho tối đa N tác vụ đi vào | Semaphore |
| Bảo vệ trạng thái dùng chung | Đọc/ghi invariant trong vùng tới hạn | synchronized hoặc Lock |

Không có một primitive đa năng phù hợp với mọi quan hệ. Hãy mô tả điều kiện tiến triển của từng tác vụ trước, rồi chọn API thể hiện trực tiếp điều kiện đó.

## 3. Phân biệt thực thi và phối hợp

ExecutorService nhận tác vụ và quyết định nơi/thời điểm thực thi chúng. Nó không tự mô tả đầy đủ quan hệ nghiệp vụ giữa các tác vụ.

Future đại diện cho kết quả của một tác vụ đã được submit. Caller có thể kiểm tra trạng thái, chờ kết quả, đặt timeout hoặc yêu cầu hủy.

Các primitive như CountDownLatch, CyclicBarrier, Phaser, Semaphore và BlockingQueue giải quyết những dạng phối hợp cụ thể giữa các luồng.

```text
ExecutorService
    |
    +-- submit(task A) --> Future A
    |
    +-- submit(task B) --> Future B
    |
    +-- phối hợp kết quả:
          Future.get()
          CompletionService
          CompletableFuture
          CountDownLatch / Barrier / Phaser
          BlockingQueue / Semaphore
```

Một chương trình thường kết hợp nhiều lớp công cụ: executor quản lý việc thực thi, còn primitive phù hợp quản lý quan hệ giữa các tác vụ.

Executor cũng có hàng đợi nhận task. Giới hạn số worker không đồng nghĩa giới hạn số task đang chờ: `Executors.newFixedThreadPool` dùng hàng đợi không giới hạn. Với tải submit lớn hoặc không ổn định, cân nhắc cấu hình `ThreadPoolExecutor` cùng bounded queue và chính sách từ chối phù hợp để tạo backpressure ở ranh giới nhận task.

Ví dụ cấu hình một pool có bốn worker, hàng đợi tối đa 100 task và chính sách CallerRunsPolicy:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService executor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.CallerRunsPolicy());
```

Khi pool và queue đều đầy, CallerRunsPolicy yêu cầu thread gọi submit thực thi task, qua đó làm chậm tốc độ gửi task. Đây là một dạng backpressure; cần cân nhắc vì thread nhận request có thể phải chạy công việc thay vì tiếp tục xử lý request khác. Với ứng dụng cần từ chối rõ ràng, có thể chọn AbortPolicy và xử lý RejectedExecutionException ở tầng submit.

## 4. Tác vụ độc lập: ExecutorService và Future

Nếu các tác vụ không phụ thuộc lẫn nhau, có thể gửi chúng vào một executor rồi lấy từng kết quả qua Future.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class IndependentTasks {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            Future<Integer> price = executor.submit(() -> loadPrice());
            Future<Integer> tax = executor.submit(() -> loadTax());
            Future<Integer> shipping = executor.submit(() -> loadShipping());

            int total = price.get() + tax.get() + shipping.get();
            System.out.println(total);
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }

    static int loadPrice() { return 100; }
    static int loadTax() { return 10; }
    static int loadShipping() { return 5; }
}
```

Ba tác vụ có thể chạy đồng thời. Tuy nhiên, các lời gọi get() trong ví dụ được thực hiện tuần tự; nếu tác vụ đầu tiên chậm, caller chưa xử lý kết quả của các tác vụ đã hoàn thành sau nó.

### 4.1. Future.get và các trạng thái lỗi

Future.get() chờ cho đến khi tác vụ hoàn tất. Nó có thể:

- Trả về kết quả nếu tác vụ thành công.
- Ném ExecutionException nếu tác vụ ném exception.
- Ném CancellationException nếu Future đã bị hủy.
- Ném InterruptedException nếu luồng caller bị interrupt trong lúc chờ.

Overload get(timeout, unit) giới hạn thời gian chờ của caller. Timeout không tự hủy tác vụ; nếu muốn dừng, caller cần gọi cancel(true) và tác vụ phải hợp tác với interruption.

### 4.2. Khi nào Future là đủ?

Dùng Future khi:

- Mỗi tác vụ trả một kết quả riêng.
- Caller có thể chờ kết quả tại một điểm xác định.
- Không cần nối chuỗi callback bất đồng bộ phức tạp.
- Có thể quản lý lỗi và cancellation ở caller.

Nếu nhiều bước phụ thuộc nhau và không muốn chặn luồng gọi bằng các lần get(), cân nhắc CompletableFuture.

## 5. Fan-out / fan-in: chia nhiều nhánh rồi tổng hợp

Một yêu cầu có thể chia thành nhiều truy vấn độc lập: lấy hồ sơ, lấy quyền, lấy cấu hình; sau đó ghép các kết quả thành response. Đây là quan hệ fan-out/fan-in.

### 5.1. invokeAll khi cần tất cả Future

ExecutorService.invokeAll() nhận một collection Callable và trả danh sách Future sau khi tất cả tác vụ hoàn tất hoặc bị hủy do timeout:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

List<Callable<String>> tasks = List.of(
        () -> loadProfile(),
        () -> loadPermissions(),
        () -> loadPreferences());

List<Future<String>> results =
        executor.invokeAll(tasks, 2, TimeUnit.SECONDS);

for (Future<String> result : results) {
    if (!result.isCancelled()) {
        try {
            consume(result.get());
        } catch (ExecutionException e) {
            handleFailure(e.getCause());
        }
    }
}
```

Thứ tự Future trong danh sách kết quả tương ứng thứ tự các tác vụ đầu vào, không phải thứ tự hoàn thành. Khi timeout, các tác vụ chưa hoàn tất bị hủy theo hợp đồng của invokeAll có timeout. Ví dụ cần định nghĩa handleFailure; nếu không muốn một lỗi ngăn thu thập kết quả khác, xử lý ExecutionException riêng cho từng Future.

### 5.2. CountDownLatch khi nhiều worker cùng báo hoàn tất

Nếu caller chỉ cần biết tất cả N tác vụ đã kết thúc, không nhất thiết cần lấy kết quả qua latch. Mỗi worker gọi countDown() trong finally; caller chờ await():

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

CountDownLatch done = new CountDownLatch(3);

for (int i = 0; i < 3; i++) {
    executor.submit(() -> {
        try {
            performIndependentWork();
        } finally {
            done.countDown();
        }
    });
}

if (done.await(2, TimeUnit.SECONDS)) {
    continueWorkflow();
} else {
    handleTimeout();
}
```

Đặt countDown() trong finally để lỗi trong worker không khiến latch chờ mãi. Nhưng latch chỉ báo số lần hoàn tất; nếu cần biết worker nào thất bại và nguyên nhân, hãy lưu kết quả/lỗi riêng hoặc dùng Future/CompletionService.

### 5.3. CompletableFuture.allOf

CompletableFuture phù hợp khi muốn nối các bước bất đồng bộ:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Profile> profile =
        CompletableFuture.supplyAsync(this::loadProfile, executor);
CompletableFuture<Permissions> permissions =
        CompletableFuture.supplyAsync(this::loadPermissions, executor);
CompletableFuture<Preferences> preferences =
        CompletableFuture.supplyAsync(this::loadPreferences, executor);

CompletableFuture<Response> response =
        CompletableFuture.allOf(profile, permissions, preferences)
                .thenApply(ignored -> new Response(
                        profile.join(),
                        permissions.join(),
                        preferences.join()));
```

allOf trả về CompletableFuture<Void> hoàn tất khi tất cả future đầu vào hoàn tất. Nó không tự tạo danh sách kết quả; caller lấy kết quả từ từng future sau khi allOf hoàn tất.

Nếu một nhánh thất bại, future tổng hợp cũng hoàn tất exceptional. Dùng handle, exceptionally hoặc whenComplete để xác định chính sách lỗi phù hợp. Không biến lỗi thành giá trị mặc định một cách âm thầm nếu nghiệp vụ cần biết dữ liệu bị thiếu.

### 5.4. invokeAny khi chỉ cần một kết quả thành công

Nếu nhiều tác vụ có thể thay thế nhau, ví dụ hỏi nhiều replica và chỉ cần một replica trả kết quả hợp lệ, ExecutorService.invokeAny() có thể phù hợp:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;

List<Callable<String>> replicas = List.of(
        () -> queryReplica("replica-A"),
        () -> queryReplica("replica-B"),
        () -> queryReplica("replica-C"));

String firstSuccessful = executor.invokeAny(
        replicas, 500, TimeUnit.MILLISECONDS);
```

invokeAny trả kết quả của một tác vụ hoàn tất thành công; các tác vụ chưa hoàn tất bị hủy khi một kết quả thành công được chọn. Nếu tất cả tác vụ đều thất bại, phương thức ném ExecutionException. Overload có timeout có thể ném TimeoutException. Cần bảo đảm mỗi tác vụ có timeout I/O riêng và phản hồi interruption để cancellation có hiệu lực.

## 6. Quan hệ phụ thuộc: CompletableFuture

Nếu tác vụ B cần kết quả A, mô hình hóa dependency trực tiếp:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<User> user =
        CompletableFuture.supplyAsync(() -> loadUser(userId), executor);

CompletableFuture<Account> account =
        user.thenCompose(u ->
                CompletableFuture.supplyAsync(
                        () -> loadAccount(u.accountId()), executor));

CompletableFuture<String> summary =
        account.thenApply(a -> formatSummary(a));
```

Các phương thức thường dùng:

| Phương thức | Quan hệ |
| --- | --- |
| thenApply | Biến đổi kết quả đồng bộ từ bước trước |
| thenCompose | Nối bước tiếp theo trả về một CompletionStage, tránh lồng future |
| thenCombine | Kết hợp hai future độc lập khi cả hai có kết quả |
| allOf | Chờ tất cả future hoàn tất |
| anyOf | Hoàn tất khi một trong các future đầu vào hoàn tất |
| handle | Xử lý cả kết quả thành công và lỗi |
| exceptionally | Chuyển lỗi thành kết quả thay thế |
| whenComplete | Quan sát kết quả/lỗi mà không chủ ý biến đổi nó |

Lưu ý: anyOf phản ánh future hoàn tất đầu tiên, kể cả khi future đó hoàn tất exceptional. Nếu yêu cầu nghiệp vụ là kết quả thành công đầu tiên, cần tự xử lý lỗi từng nhánh và chọn nhánh hợp lệ; không coi anyOf là tương đương invokeAny.

### 6.1. thenApply hay thenCompose?

Nếu phép biến đổi trả về giá trị thường, dùng thenApply:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> name =
        user.thenApply(User::name);
```

Nếu phép biến đổi trả về một future khác, dùng thenCompose:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Account> account =
        user.thenCompose(u -> loadAccountAsync(u.accountId()));
```

thenApply trong trường hợp thứ hai tạo kiểu lồng CompletableFuture<CompletableFuture<Account>>, còn thenCompose làm phẳng chuỗi thành CompletableFuture<Account>.

### 6.2. Async callback chạy ở đâu?

Các callback không có hậu tố Async có thể chạy trên luồng hoàn tất stage trước đó hoặc luồng gọi callback nếu stage đã hoàn tất. Các callback có hậu tố Async thường được gửi tới executor mặc định hoặc executor được chỉ định.

Với công việc chặn I/O hoặc CPU nặng, hãy chọn executor rõ ràng:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Result> result =
        source.thenApplyAsync(this::expensiveTransform, cpuExecutor);
```

Không mặc định dùng common pool cho mọi workload. Tránh chạy I/O chặn lâu trên pool dùng chung nếu có thể làm cạn worker và trì hoãn các tác vụ khác.

## 7. Xử lý tác vụ hoàn thành theo thứ tự bất kỳ: CompletionService

Nếu có nhiều tác vụ độc lập và muốn xử lý ngay kết quả nào xong trước, ExecutorCompletionService phù hợp hơn việc gọi get() tuần tự theo thứ tự submit.

```java
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

ExecutorCompletionService<String> completion =
        new ExecutorCompletionService<>(executor);

completion.submit(() -> queryReplica("replica-A"));
completion.submit(() -> queryReplica("replica-B"));
completion.submit(() -> queryReplica("replica-C"));

for (int i = 0; i < 3; i++) {
    Future<String> finished = completion.take();
    try {
        consume(finished.get());
    } catch (ExecutionException e) {
        handleFailure(e.getCause());
    }
}
```

take() chờ một tác vụ hoàn tất; poll() lấy ngay nếu đã có kết quả; poll(timeout, unit) chờ tối đa thời gian. Future trả về theo thứ tự hoàn thành, không phải thứ tự submit. Ví dụ cần import ExecutionException và định nghĩa handleFailure; xử lý lỗi riêng cho từng future để một tác vụ lỗi không ngăn việc thu kết quả các tác vụ còn lại.

Nếu chỉ cần kết quả đầu tiên thành công, phải định nghĩa rõ cách xử lý lỗi và hủy các tác vụ còn lại. Tác vụ đầu tiên hoàn tất không đồng nghĩa tác vụ đầu tiên thành công; một replica có thể thất bại trước replica trả dữ liệu.

## 8. Một tín hiệu hoàn tất một lần: CountDownLatch

CountDownLatch biểu diễn một sự kiện một chiều: bộ đếm giảm về 0 thì các luồng đang chờ được tiếp tục. Latch không thể reset để dùng cho chu kỳ kế tiếp.

Hai mẫu phổ biến:

- Một luồng chờ nhiều worker hoàn thành: khởi tạo latch bằng số worker, mỗi worker countDown().
- Nhiều worker chờ một tín hiệu bắt đầu: khởi tạo latch bằng 1, caller gọi countDown() để mở cổng.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

CountDownLatch start = new CountDownLatch(1);
CountDownLatch finished = new CountDownLatch(workerCount);

for (int i = 0; i < workerCount; i++) {
    executor.submit(() -> {
        try {
            start.await();
            performWork();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            finished.countDown();
        }
    });
}

start.countDown();
if (!finished.await(10, TimeUnit.SECONDS)) {
    reportIncompleteWork();
}
```

Không dùng CountDownLatch nếu số participant phải thay đổi động hoặc cần lặp lại nhiều pha; cân nhắc Phaser.

## 9. Đồng bộ nhóm cố định tại một điểm: CyclicBarrier

CyclicBarrier cho một nhóm có số participant cố định chờ nhau tại một barrier. Khi đủ số luồng đến, barrier mở và tất cả tiếp tục. Barrier có thể tái sử dụng cho vòng tiếp theo.

Ví dụ mô phỏng nhiều worker cùng xử lý từng batch:

```java
import java.util.concurrent.CyclicBarrier;

int workers = 4;
CyclicBarrier barrier = new CyclicBarrier(workers, () -> {
    mergePartialResults();
});

for (int i = 0; i < workers; i++) {
    executor.submit(() -> {
        for (int phase = 0; phase < 3; phase++) {
            processPartition(phase);
            barrier.await();
        }
        return null;
    });
}
```

Ví dụ khung trên cần xử lý InterruptedException và BrokenBarrierException trong tác vụ thực tế. Barrier action chạy khi nhóm đã đủ participant, trước khi các luồng được giải phóng; không đặt công việc chặn lâu vào barrier action.

Executor phải có đủ worker để các participant có thể chạy tới barrier. Nếu submit nhiều participant hơn số worker hoạt động của một pool nhỏ, các worker đầu tiên có thể chờ tại barrier trong khi các task còn lại vẫn nằm trong queue; khi đó không còn worker để chạy đủ participant và nhóm bị deadlock. Nguyên tắc tương tự áp dụng cho Phaser nếu tất cả party đều là task đang chờ trong cùng một pool không đủ worker.

### 9.1. Khi nào CyclicBarrier phù hợp?

- Nhóm participant cố định.
- Mọi participant phải tới cùng một điểm trước khi pha tiếp theo bắt đầu.
- Barrier được dùng lặp lại qua nhiều vòng.
- Có thể định nghĩa rõ cách xử lý nếu một participant bị lỗi hoặc không tới barrier.

Nếu một participant bị interrupt hoặc timeout làm barrier bị phá vỡ, các luồng đang chờ có thể nhận BrokenBarrierException. Ứng dụng cần quyết định dừng cả nhóm, tạo barrier mới hay phục hồi pha.

## 10. Nhiều pha và participant thay đổi: Phaser

Phaser phù hợp khi phối hợp nhiều pha và số participant có thể đăng ký/hủy đăng ký trong quá trình chạy. Nó tổng quát hơn CyclicBarrier trong các kịch bản nhóm động.

Các thao tác thường dùng:

- register() thêm một party.
- arrive() báo party đã đến pha hiện tại nhưng không chờ.
- arriveAndAwaitAdvance() báo đến và chờ các party còn lại.
- arriveAndDeregister() báo đến rồi rời khỏi các pha sau.
- awaitAdvance(phase) chờ pha hiện tại tiến sang pha mới.

```java
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.Phaser;

Phaser phaser = new Phaser(1); // party điều phối ban đầu
AtomicReference<RuntimeException> failure = new AtomicReference<>();

for (int i = 0; i < workerCount; i++) {
    phaser.register();
    executor.submit(() -> {
        try {
            loadPartition();
            phaser.arriveAndAwaitAdvance();

            transformPartition();
            phaser.arriveAndAwaitAdvance();
        } catch (RuntimeException e) {
            failure.compareAndSet(null, e);
        } finally {
            phaser.arriveAndDeregister();
        }
    });
}

phaser.arriveAndAwaitAdvance(); // điều phối chờ pha load hoàn tất
phaser.arriveAndAwaitAdvance(); // điều phối chờ pha transform hoàn tất
phaser.arriveAndDeregister();
if (failure.get() != null) {
    handleFailure(failure.get());
}
```

Ví dụ minh họa cơ chế đăng ký party. Worker ghi nhận lỗi runtime rồi deregister trong finally để không giữ pha ở trạng thái chờ vô hạn; coordinator kiểm tra lỗi sau khi các pha kết thúc và không sử dụng kết quả chưa đầy đủ. Ứng dụng thực tế cần xác định rõ lỗi nào làm hủy cả workflow và lỗi nào cho phép tiếp tục.

### 10.1. Chọn Barrier hay Phaser?

| Nhu cầu | Chọn |
| --- | --- |
| Số participant cố định, barrier lặp lại | CyclicBarrier |
| Số participant thay đổi theo thời gian | Phaser |
| Một lần chờ N tín hiệu hoàn tất | CountDownLatch |
| Một tác vụ phụ thuộc kết quả tác vụ khác | CompletableFuture |

Không chọn Phaser chỉ vì nó có nhiều phương thức hơn. Nếu nhóm cố định và chỉ có một điểm đồng bộ lặp lại, CyclicBarrier thường dễ hiểu hơn.

## 11. Producer-consumer: BlockingQueue

Khi một nhóm tác vụ tạo dữ liệu và nhóm khác xử lý dữ liệu, BlockingQueue vừa truyền dữ liệu vừa phối hợp chờ:

- Consumer gọi take() và chờ khi queue rỗng.
- Producer gọi put() và chờ khi bounded queue đầy.
- Dữ liệu được truyền qua queue theo một giao thức an toàn luồng.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<Job> queue = new ArrayBlockingQueue<>(100);

executor.submit(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        Job job = createJob();
        queue.put(job);
    }
    return null;
});

executor.submit(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        Job job = queue.take();
        process(job);
    }
    return null;
});
```

Ví dụ là khung minh họa; vòng đời producer/consumer thực tế cần quy ước dừng rõ ràng, chẳng hạn poison pill, cờ đóng kết hợp interruption hoặc API quản lý lifecycle của pipeline. Không để consumer chờ vô hạn khi producer đã dừng mà không có tín hiệu kết thúc.

### 11.1. Vì sao bounded queue hữu ích?

Queue có capacity hữu hạn tạo backpressure: khi consumer xử lý chậm, producer bị chặn hoặc phải xử lý trường hợp không thể thêm. Nhờ vậy, hệ thống tránh tích lũy vô hạn các job trong bộ nhớ.

Chọn ArrayBlockingQueue khi cần bounded queue dựa trên mảng và capacity cố định; LinkedBlockingQueue khi cần queue liên kết và cấu hình capacity; SynchronousQueue khi cần handoff trực tiếp mà không lưu phần tử. Chọn theo semantics và workload, không giả định một implementation luôn nhanh nhất.

## 12. Giới hạn tài nguyên đồng thời: Semaphore

Semaphore quản lý số permit. Tác vụ phải lấy permit trước khi dùng tài nguyên và trả permit sau khi hoàn tất. Đây là cách biểu diễn giới hạn số hoạt động đồng thời, ví dụ chỉ cho tối đa 10 request dùng một dịch vụ hoặc tối đa 4 tác vụ truy cập một thiết bị.

```java
import java.util.concurrent.Semaphore;

Semaphore permits = new Semaphore(4);

void accessResource() throws InterruptedException {
    permits.acquire();
    try {
        useLimitedResource();
    } finally {
        permits.release();
    }
}
```

Nếu không muốn chờ, dùng tryAcquire(). Nếu chỉ chờ trong thời hạn, dùng tryAcquire(timeout, unit). Luôn trả permit trong finally sau khi đã acquire thành công.

Semaphore khác lock:

- Semaphore có thể cấp nhiều permit cùng lúc.
- Permit không gắn quyền sở hữu với thread; một luồng có thể release permit mà luồng khác đã acquire nếu giao thức ứng dụng cho phép.
- Lock bảo vệ vùng trạng thái độc quyền; Semaphore chủ yếu giới hạn số hoạt động hoặc tài nguyên đang được cấp.

Không dùng Semaphore để bảo vệ invariant nhiều trường nếu không có giao thức đồng bộ bổ sung.

## 13. Bảo vệ trạng thái dùng chung: synchronized và Lock

Nếu các tác vụ cần cập nhật một invariant chung, cần cơ chế loại trừ lẫn nhau hoặc một trạng thái atomic phù hợp. synchronized thường đủ cho vùng tới hạn ngắn:

```java
public synchronized void update() {
    // Đọc và cập nhật nhóm trường phải nhất quán.
}
```

Dùng ReentrantLock khi cần thử lấy khóa, timeout, interruption hoặc nhiều Condition:

```java
import java.util.concurrent.TimeUnit;

if (!lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    return;
}
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

Lock không phải công cụ chờ kết quả task hay thay thế queue. Nó bảo vệ trạng thái và tạo visibility giữa các critical section trên cùng lock.

## 14. Timeout, cancellation và interruption

Một workflow phối hợp tốt phải xác định không chỉ khi nào thành công mà còn cách kết thúc khi tác vụ chậm, lỗi hoặc bị hủy.

### 14.1. Timeout không đồng nghĩa hủy tác vụ

- Future.get(timeout, unit) giới hạn thời gian caller chờ.
- CountDownLatch.await(timeout, unit) giới hạn thời gian chờ latch.
- Semaphore.tryAcquire(timeout, unit) giới hạn thời gian chờ permit.
- Condition.await(timeout, unit) hoặc awaitNanos giới hạn thời gian chờ predicate.
- CompletableFuture.orTimeout hoàn tất future bằng timeout exception sau thời hạn; nó không bảo đảm tác vụ nền thực sự dừng.

Sau timeout, hãy quyết định có hủy tác vụ, trả kết quả dự phòng, retry hay báo lỗi. Không mặc định timeout tự dừng mọi computation.

### 14.2. Cancellation là yêu cầu hợp tác

Future.cancel(true) yêu cầu interrupt luồng thực thi nếu tác vụ đã chạy. Tác vụ phải kiểm tra interrupt hoặc gọi API chặn có thể phản hồi interruption. Nếu code bỏ qua interruption, nó có thể tiếp tục chạy sau khi caller đã nhận kết quả cancel.

Không nuốt InterruptedException. Nếu không thể truyền exception lên, khôi phục cờ interrupt:

```java
import java.util.concurrent.BlockingQueue;

try {
    queue.take();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

### 14.3. Shutdown executor đúng vòng đời

Sau khi không submit thêm tác vụ, gọi shutdown() để từ chối task mới và cho task đã nhận hoàn tất. Dùng awaitTermination để chờ trong thời hạn; nếu cần dừng mạnh hơn, gọi shutdownNow() và xử lý các tác vụ chưa bắt đầu được trả về.

Không tạo executor mới cho từng tác vụ ngắn. Executor nên có lifecycle rõ ràng, giới hạn tài nguyên và được đóng ở đúng tầng sở hữu.

## 15. Memory consistency giữa các tác vụ

Các primitive đồng thời không chỉ điều phối thời điểm chạy; chúng còn xác định quan hệ công bố dữ liệu:

- Hành động trước khi submit một tác vụ vào ExecutorService xảy ra trước các hành động của tác vụ đó.
- Hành động trong tác vụ xảy ra trước khi caller lấy kết quả thành công qua Future.get().
- Hành động trước CountDownLatch.countDown() xảy ra trước hành động sau khi một luồng khác await() thành công trên latch tương ứng.
- Hành động trước khi một tác vụ đưa object vào concurrent collection xảy ra trước hành động sau khi luồng khác truy cập hoặc gỡ object đó theo memory consistency contract của collection.
- Lock có quan hệ unlock/lock trên cùng lock; semaphore, barrier và phaser cũng có memory consistency effects được quy định trong API.

Những bảo đảm này chỉ áp dụng theo đúng giao thức API. Không thể thay thế đồng bộ bằng một biến cờ thường rồi giả định mọi luồng sẽ thấy thay đổi đúng lúc.

## 16. Anti-pattern khi phối hợp tác vụ

| Anti-pattern | Vì sao có vấn đề | Hướng xử lý |
| --- | --- | --- |
| Gọi Future.get() tuần tự theo thứ tự submit khi muốn xử lý kết quả sớm nhất | Tác vụ đầu tiên chậm có thể chặn việc xử lý kết quả đã xong | Dùng CompletionService |
| Dùng CountDownLatch cho nhiều vòng lặp | Latch chỉ mở một lần, không reset | Dùng CyclicBarrier hoặc Phaser |
| Dùng CyclicBarrier khi số participant thay đổi | Barrier yêu cầu số party cố định | Dùng Phaser |
| Dùng Semaphore như lock bảo vệ nhiều trường | Permit không tự tạo invariant/visibility cho mọi đường truy cập nếu giao thức sai | Dùng lock chung hoặc immutable atomic state |
| Dùng queue không giới hạn cho pipeline có tốc độ producer cao | Bộ nhớ có thể tăng không kiểm soát | Dùng bounded queue và chính sách backpressure |
| Chờ Future trong chính pool đã cạn worker | Có thể deadlock do mọi worker chờ task chưa có worker để chạy | Tránh dependency chặn trong cùng pool hoặc tách executor |
| Bỏ qua exception của Future | Workflow có thể coi tác vụ thất bại là thành công | Đọc kết quả và xử lý ExecutionException |
| Cho rằng cancel(true) dừng ngay task | Interrupt là yêu cầu hợp tác | Thiết kế tác vụ phản hồi interruption |
| Để worker không đến barrier nhưng các worker khác vẫn chờ | Cả nhóm có thể bị kẹt hoặc barrier bị broken | Định nghĩa timeout, failure policy và cleanup |
| Gọi I/O chậm trong critical section | Tăng contention, có thể gây deadlock | Giữ vùng khóa ngắn, I/O ngoài lock |
| Dùng common pool cho mọi tác vụ chặn | Có thể làm cạn pool dùng chung | Chọn executor phù hợp workload |

## 17. Quy trình chọn công cụ trong thực tế

Khi thiết kế một workflow, đi theo các bước:

1. **Liệt kê tác vụ:** đầu vào, đầu ra, thời gian chạy, tài nguyên cần dùng.
2. **Vẽ dependency:** tác vụ nào độc lập, tác vụ nào cần kết quả của tác vụ khác.
3. **Xác định điểm hội tụ:** cần tất cả kết quả, kết quả đầu tiên hay kết quả hoàn tất theo thứ tự nào.
4. **Xác định nhóm chờ:** nhóm cố định hay động, một lần hay nhiều pha.
5. **Xác định tài nguyên giới hạn:** database connection, API quota, file handle, thiết bị hoặc worker.
6. **Định nghĩa lỗi và dừng:** timeout, interruption, cancellation, retry và cleanup.
7. **Chọn primitive nhỏ nhất mô tả đúng quan hệ:** không dùng barrier nếu chỉ cần Future; không dùng lock để truyền dữ liệu nếu BlockingQueue thể hiện rõ hơn.
8. **Kiểm tra memory visibility và invariant:** mọi dữ liệu dùng chung phải được công bố qua API đồng bộ phù hợp.

### 17.1. Ví dụ chọn công cụ cho một API tổng hợp

Một endpoint cần gọi ba dịch vụ độc lập rồi ghép response:

- Dùng ExecutorService hoặc CompletableFuture.supplyAsync để chạy ba lời gọi.
- Dùng CompletableFuture.allOf và thenApply để ghép kết quả khi cả ba hoàn tất.
- Đặt timeout ở từng lời gọi hoặc ở workflow; xác định nhánh nào bắt buộc, nhánh nào có thể dùng dữ liệu dự phòng.
- Dùng executor phù hợp cho I/O chặn; không chạy callback chặn lâu trên common pool.
- Khi workflow hết hạn, yêu cầu hủy các tác vụ còn chạy và bảo đảm client HTTP/database có timeout riêng.

Nếu endpoint chỉ cần kết quả replica đầu tiên thành công, dùng CompletionService hoặc mô hình future race có chính sách lỗi rõ ràng, rồi hủy phần việc còn lại khi đã đủ kết quả hợp lệ.

## 18. Bài tập tự kiểm tra

### Bài 1: Tác vụ độc lập

Ba tác vụ không phụ thuộc nhau và caller cần lấy kết quả từng tác vụ. Bắt đầu với công cụ nào?

**Đáp án:** ExecutorService kết hợp Callable và Future. Nếu cần xử lý theo thứ tự hoàn thành, dùng CompletionService.

### Bài 2: Chờ một lần

Một luồng điều phối phải chờ 5 worker hoàn tất đúng một lần. Dùng gì?

**Đáp án:** CountDownLatch(5), mỗi worker gọi countDown() trong finally, luồng điều phối gọi await() hoặc await(timeout, unit).

### Bài 3: Đồng bộ nhiều vòng

Bốn worker phải hoàn tất pha 1 trước khi bắt đầu pha 2, rồi lặp lại ba vòng. Nhóm cố định. Chọn gì?

**Đáp án:** CyclicBarrier(4). Nếu số participant thay đổi động, cân nhắc Phaser.

### Bài 4: Chuỗi phụ thuộc

Tác vụ B cần dữ liệu trả về từ A và tác vụ C cần kết quả B. Không muốn chặn thread gọi bằng get(). Chọn gì?

**Đáp án:** CompletableFuture với thenCompose để nối các bước bất đồng bộ.

### Bài 5: Kết quả hoàn thành đầu tiên

Gửi truy vấn tới ba replica và muốn xử lý replica trả lời trước. Chọn gì?

**Đáp án:** ExecutorCompletionService để lấy Future theo thứ tự hoàn thành. Nếu chỉ chấp nhận thành công đầu tiên, cần bỏ qua lỗi và hủy các truy vấn còn lại khi đã có kết quả hợp lệ.

### Bài 6: Giới hạn truy cập

Một dịch vụ chỉ cho phép tối đa 8 tác vụ gọi đồng thời. Chọn gì?

**Đáp án:** Semaphore(8), acquire trước khi gọi và release trong finally. Có thể dùng tryAcquire hoặc timeout để từ chối sớm.

### Bài 7: Pipeline dữ liệu

Producer tạo job nhanh hơn consumer xử lý. Muốn giới hạn lượng job chờ trong RAM. Chọn gì?

**Đáp án:** BlockingQueue có capacity hữu hạn. Producer dùng put hoặc offer có timeout để tạo backpressure.

### Bài 8: Tác vụ bị treo

Caller gọi Future.get(1, SECONDS) rồi nhận TimeoutException. Tác vụ nền chắc chắn đã dừng chưa?

**Đáp án:** Chưa. Timeout chỉ kết thúc việc chờ của caller. Cần quyết định cancel(true) và thiết kế tác vụ phản hồi interruption; các lời gọi I/O cần timeout riêng.

### Bài 9: Chọn CountDownLatch hay CyclicBarrier

Một sự kiện chỉ xảy ra một lần và mở cổng cho nhiều worker. Dùng gì?

**Đáp án:** CountDownLatch(1). Latch mở một chiều và không tái sử dụng; barrier phù hợp khi nhóm cần hội tụ tại các vòng lặp.

### Bài 10: Phối hợp hay bảo vệ dữ liệu?

Một nhóm worker cập nhật hai trường phải luôn nhất quán. CountDownLatch có bảo vệ invariant đó không?

**Đáp án:** Không. Latch chỉ điều phối chờ/đếm tín hiệu. Dùng synchronized, Lock hoặc immutable state trong AtomicReference để bảo vệ invariant; có thể kết hợp latch nếu workflow còn cần chờ hoàn tất.

## 19. Tài liệu đối chiếu

- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): thực thi tác vụ, submit, invokeAll và lifecycle.
- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): cấu hình worker, bounded queue và rejection policy.
- [Java SE 25 API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): lấy kết quả, timeout và cancellation.
- [Java SE 25 API — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): chuỗi phụ thuộc và phối hợp stage bất đồng bộ.
- [Java SE 25 API — CompletionService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionService.html): lấy tác vụ theo thứ tự hoàn thành.
- [Java SE 25 API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): phối hợp sự kiện hoàn tất một lần.
- [Java SE 25 API — CyclicBarrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): đồng bộ nhóm cố định qua nhiều vòng.
- [Java SE 25 API — Phaser](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Phaser.html): đồng bộ nhiều pha với participant động.
- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): giới hạn số permit/tác vụ đồng thời.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): phối hợp producer-consumer.

**Ghi nhớ:** Hãy chọn công cụ theo quan hệ giữa tác vụ: Future cho kết quả của từng task, CompletableFuture cho dependency bất đồng bộ, CompletionService cho thứ tự hoàn thành, CountDownLatch cho một sự kiện một lần, CyclicBarrier/Phaser cho đồng bộ theo pha, BlockingQueue cho luồng dữ liệu và Semaphore cho giới hạn tài nguyên. Executor quản lý thực thi; primitive phối hợp quản lý điều kiện tiến triển.
