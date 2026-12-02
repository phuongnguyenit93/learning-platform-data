# Kiểm thử thất bại một phần, hủy và rò rỉ tác vụ

Khi một công việc được chia thành nhiều tác vụ chạy đồng thời, lỗi ở một tác vụ có thể khiến kết quả của cả nhóm không còn hợp lệ. Nếu những tác vụ còn lại tiếp tục chạy sau khi caller đã trả lỗi hoặc trả kết quả, chúng có thể giữ tài nguyên, ghi dữ liệu muộn hoặc tiếp tục sử dụng context đã hết vòng đời.

Structured Concurrency giải quyết nhóm vấn đề này bằng cách coi các tác vụ con là một đơn vị công việc có chủ sở hữu và vòng đời rõ ràng. Tuy nhiên, cần phân biệt trạng thái API theo JDK: **JDK 27 là bản GA mới nhất và StructuredTaskScope vẫn là preview lần thứ bảy theo JEP 533**. JEP 543 đã được tích hợp vào nhánh JDK 28 để chuẩn hóa API, nhưng JDK 28 hiện vẫn là Early Access, chưa phải bản GA. JDK 25 vẫn là bản LTS mới nhất.

Bài này dùng API của JDK 27 để minh họa các chính sách lỗi, kết quả một phần, hủy và timeout; các ví dụ đó cần bật preview trên JDK 27. Phần cuối có lựa chọn ổn định cho JDK GA hiện tại bằng ExecutorService và virtual threads.

Các đoạn mã là ví dụ độc lập để đặt trong một lớp Java; những kiểu như User, Order, Permissions và các hàm fetch... là thành phần do ứng dụng định nghĩa. Các import dùng chung cho những ví dụ dưới đây:

    import java.io.IOException;
    import java.time.Duration;
    import java.util.ArrayList;
    import java.util.Collections;
    import java.util.List;
    import java.util.concurrent.Callable;
    import java.util.concurrent.CompletionService;
    import java.util.concurrent.CountDownLatch;
    import java.util.concurrent.ExecutionException;
    import java.util.concurrent.ExecutorCompletionService;
    import java.util.concurrent.ExecutorService;
    import java.util.concurrent.Executors;
    import java.util.concurrent.Future;
    import java.util.concurrent.StructuredTaskScope;
    import java.util.concurrent.StructuredTaskScope.Subtask;
    import java.util.concurrent.atomic.AtomicBoolean;
    import static java.util.concurrent.StructuredTaskScope.Subtask.State;

Các import StructuredTaskScope và Subtask ở trên chỉ dành cho những ví dụ preview trên JDK 27. Khi chỉ biên dịch ví dụ ExecutorService ở mục 10 trên JDK GA, hãy bỏ các import preview này; phần còn lại của danh sách import là API ổn định.

## 1. Vì sao lỗi một tác vụ có thể làm rò rỉ các tác vụ còn lại?

Giả sử một request cần gọi ba dịch vụ độc lập:

    Request
       |
       +---- Task A: lấy thông tin người dùng
       |
       +---- Task B: lấy danh sách đơn hàng
       |
       +---- Task C: lấy quyền truy cập
       |
       v
    Ghép kết quả thành Profile

Nếu Task A thất bại, kết quả tổng hợp có thể không còn dùng được. Nhưng Task B và Task C có thể vẫn đang:

- Chờ phản hồi mạng hoặc chờ connection pool.
- Giữ socket, file handle, buffer hoặc transaction.
- Tính toán trên dữ liệu mà caller đã bỏ.
- Ghi log, cập nhật cache hoặc ghi database sau khi request đã kết thúc.
- Giữ tham chiếu tới request context, dữ liệu lớn hoặc tài nguyên đã được đóng.

Đây là dạng **orphan task**: tác vụ được khởi chạy bởi một công việc nhưng tiếp tục tồn tại sau khi công việc cha đã kết thúc hoặc đã quyết định bỏ kết quả của nó.

Một cách triển khai dùng thread hoặc executor không quản lý vòng đời có thể trông như sau:

    void handleRequest() {
        executor.submit(this::fetchUser);
        executor.submit(this::fetchOrders);
        executor.submit(this::fetchPermissions);

        // Phương thức có thể trả về khi các tác vụ vẫn đang chạy.
    }

Đoạn mã trên không giữ Future, không có điểm chờ chung và không có quy tắc hủy khi một tác vụ thất bại. Caller cũng không biết khi nào các tác vụ con thực sự dừng.

## 2. Vòng đời của một StructuredTaskScope

StructuredTaskScope gom các tác vụ liên quan vào một phạm vi:

1. Thread chủ sở hữu mở scope.
2. Chủ sở hữu gọi fork(...) để bắt đầu các tác vụ con.
3. Các tác vụ chạy đồng thời, mặc định trên virtual thread.
4. Chủ sở hữu gọi join() để nhận kết quả hoặc lỗi theo chính sách Joiner.
5. Scope bị đóng; các tác vụ còn chạy được hủy và thread chủ sở hữu chờ chúng kết thúc.

    Owner thread
        |
        | open()
        v
    StructuredTaskScope
        |
        +---- fork(Task A)
        |
        +---- fork(Task B)
        |
        +---- fork(Task C)
        |
        v
       join()
        |
        +---- tất cả thành công -> xử lý kết quả
        |
        +---- lỗi/điều kiện hủy -> hủy tác vụ còn chạy
        |
        v
       close()
        |
        +---- chờ mọi thread con thực sự kết thúc
        v
    Owner tiếp tục bên ngoài scope

Ranh giới quan trọng là **close() không chỉ gửi tín hiệu hủy rồi trả về ngay**. Nó chờ các thread do scope tạo ra kết thúc. Vì vậy, tác vụ con phải phản hồi interruption; nếu tác vụ bị kẹt trong lời gọi không thể ngắt hoặc bỏ qua interruption, close() có thể chờ vô hạn.

Các thao tác quản lý scope tuân theo cấu trúc và owner:

- Chỉ thread đã mở scope mới được gọi fork(), join() và close().
- Không gọi fork() sau khi đã gọi join().
- Sau khi fork ít nhất một tác vụ, owner phải gọi join() để lấy outcome. Nếu join() bị interrupt, có thể gọi lại; nếu rời khối try mà chưa từng gọi join(), scope sẽ bị hủy và close() chờ các tác vụ dừng trước khi báo lỗi sử dụng sai cấu trúc.
- Scope lồng nhau phải được đóng theo thứ tự ngược với thứ tự mở; tác vụ con không được giữ scope sau khi phạm vi cha kết thúc.

Đặt scope trong try-with-resources giúp bảo đảm close() luôn được gọi khi có exception hoặc return sớm.

## 3. Trạng thái API: JDK 27 preview và JDK 28 đang hoàn thiện

| JDK | JEP | Trạng thái |
|---|---|---|
| Java 19 | JEP 428 | Incubator lần đầu |
| Java 20 | JEP 437 | Incubator lần hai |
| Java 21 | JEP 453 | Preview lần đầu |
| Java 22 | JEP 462 | Preview lần hai |
| Java 23 | JEP 480 | Preview lần ba |
| Java 24 | JEP 499 | Preview lần bốn |
| Java 25 | JEP 505 | Preview lần năm |
| Java 26 | JEP 525 | Preview lần sáu |
| Java 27 | JEP 533 | Preview lần bảy, bản GA mới nhất |
| Java 28 | JEP 543 | API đã được tích hợp để chuẩn hóa; JDK 28 vẫn là Early Access tại thời điểm viết bài |

JEP 543 hoàn thiện API dựa trên preview thứ bảy mà không thay đổi hợp đồng API. JDK 28 được lên lịch GA vào tháng 3/2027; khi bản GA phát hành, mã tương ứng sẽ không cần preview flag. Không nên xem JDK 28 Early Access là bản phát hành GA hoặc dùng nó làm chuẩn triển khai production trước khi quy trình phát hành của tổ chức chấp thuận.

JDK 27 yêu cầu bật preview khi biên dịch và chạy:

    javac --enable-preview --release 27 -d out src/Main.java
    java --enable-preview -cp out Main

Với JDK 28 Early Access đã tích hợp JEP 543, API được chuẩn hóa và không cần --enable-preview. Với ứng dụng chỉ dùng JDK GA hiện tại, hãy dùng API đồng thời ổn định như ExecutorService cho đến khi phiên bản JDK mục tiêu phát hành StructuredTaskScope chính thức.

## 4. Chính sách mặc định: một tác vụ lỗi thì hủy các tác vụ còn lại

Trong JDK 27, mở scope bằng **StructuredTaskScope.open()** sẽ dùng chính sách mặc định: chờ các tác vụ thành công hoặc dừng khi có tác vụ thất bại. Khi một tác vụ lỗi, scope bị hủy và join() ném **ExecutionException** với lỗi của tác vụ thất bại làm cause.

Ví dụ:

    record Profile(User user, List<Order> orders, Permissions permissions) {}

    static Profile loadProfile(String userId)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var user = scope.fork(() -> fetchUser(userId));
            var orders = scope.fork(() -> fetchOrders(userId));
            var permissions = scope.fork(() -> fetchPermissions(userId));

            scope.join();

            return new Profile(
                    user.get(),
                    orders.get(),
                    permissions.get());
        }
    }

Nếu một tác vụ thất bại:

- Scope chuyển sang trạng thái hủy.
- Những tác vụ chưa hoàn thành bị interrupt.
- join() kết thúc bằng ExecutionException.
- close() chờ các thread con thực sự kết thúc trước khi caller rời khối try.

Không gọi get() để đọc kết quả trước khi join() hoàn tất. Sau join(), get() chỉ hợp lệ cho subtask ở trạng thái SUCCESS. Với subtask FAILED, đọc exception(); với UNAVAILABLE, không đọc kết quả hoặc exception.

### Xử lý exception ở ranh giới request

Lỗi từ join() được bọc trong ExecutionException. Ứng dụng thường nên phân loại cause tại ranh giới nghiệp vụ:

    try {
        return loadProfile(userId);
    } catch (ExecutionException e) {
        Throwable cause = e.getCause();
        throw new ProfileLoadException("Cannot load profile", cause);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new RequestCancelledException(e);
    }

Khi thread chủ sở hữu bị interrupt trong lúc join(), hãy giữ nguyên ý nghĩa hủy bằng cách khôi phục interrupt flag nếu exception không được truyền tiếp. Không bắt InterruptedException rồi tiếp tục xử lý như thể request vẫn bình thường.

JDK 27 dùng ExecutionException cho các Joiner dựng sẵn. Đừng sao chép ví dụ từ preview cũ đang bắt FailedException; kiểu exception và chữ ký Joiner đã thay đổi trong các vòng preview sau.

## 5. Giữ kết quả thành công một phần khi một tác vụ thất bại

Không phải công việc nào cũng yêu cầu tất cả tác vụ thành công. Ví dụ, màn hình tổng quan có thể hiển thị dữ liệu từ hai dịch vụ đã phản hồi, đồng thời đánh dấu dịch vụ thứ ba bị lỗi.

JDK 27 có **Joiner.allUntil(predicate)**. Joiner này trả về danh sách Subtask khi tất cả tác vụ hoàn thành hoặc khi predicate đúng với một subtask đã hoàn thành. Nếu predicate phát hiện lỗi, scope bị hủy; các tác vụ chưa kịp hoàn thành có thể có trạng thái UNAVAILABLE.

    static List<Subtask<String>> fetchPartialResults()
            throws InterruptedException {
        var joiner = StructuredTaskScope.Joiner.<String>allUntil(
                subtask -> subtask.state() == State.FAILED);

        try (var scope = StructuredTaskScope.open(joiner)) {
            scope.fork(() -> fetchServiceA());
            scope.fork(() -> fetchServiceB());
            scope.fork(() -> fetchServiceC());

            return scope.join();
        }
    }

Sau khi join(), xử lý từng trạng thái:

    for (var subtask : subtasks) {
        if (subtask.state() == State.SUCCESS) {
            displayResult(subtask.get());
        } else if (subtask.state() == State.FAILED) {
            recordFailure(subtask.exception());
        } else {
            markAsCancelledOrUnavailable();
        }
    }

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| SUCCESS | Tác vụ hoàn tất và có kết quả | Đọc bằng get() |
| FAILED | Tác vụ kết thúc bằng exception hoặc error | Đọc bằng exception() |
| UNAVAILABLE | Kết quả chưa có, hoặc tác vụ hoàn tất sau khi scope đã hủy | Không gọi get() hoặc exception() |

UNAVAILABLE không có nghĩa là tác vụ đã thất bại. Nó có thể chưa hoàn tất khi Joiner quyết định hủy scope, hoặc hoàn tất sau thời điểm hủy. Scope vẫn chờ thread con dừng trong close().

Nếu cần thu thập mọi kết quả thành công và thất bại mà không hủy khi có lỗi, có thể dùng:

    var joiner = StructuredTaskScope.Joiner.<String>allUntil(
            subtask -> false);

Predicate luôn trả false nên Joiner đợi các tác vụ hoàn tất; nếu có timeout được cấu hình, các tác vụ còn lại có thể ở trạng thái UNAVAILABLE. Đây là lựa chọn phù hợp khi các nguồn dữ liệu độc lập và lỗi của một nguồn không cần hủy các nguồn còn lại.

### Chọn Joiner theo yêu cầu nghiệp vụ

| Nhu cầu | Joiner |
|---|---|
| Mọi tác vụ phải thành công; một lỗi thì hủy phần còn lại và ném exception | allSuccessfulOrThrow() |
| Chỉ cần một kết quả thành công đầu tiên; hủy các tác vụ còn lại | anySuccessfulOrThrow() |
| Chờ mọi tác vụ thành công nhưng không cần danh sách kết quả từ join() | awaitAllSuccessfulOrThrow() |
| Tự định nghĩa điều kiện hủy và nhận trạng thái các subtask | allUntil(predicate) |

Joiner là preview API trên JDK 27. Một Joiner tùy biến có thể nhận callback từ nhiều thread khi các subtask hoàn thành, vì vậy các phương thức callback phải thread-safe. Hãy giữ policy đơn giản; xử lý nghiệp vụ và trình bày lỗi ở code gọi join().

Predicate truyền cho allUntil cũng được gọi từ thread hoàn tất subtask và có thể được gọi đồng thời. Nếu điều kiện hủy cần bộ đếm hoặc trạng thái dùng chung, hãy dùng AtomicInteger, cấu trúc concurrent hoặc cơ chế đồng bộ thích hợp; không cập nhật biến mutable thông thường từ predicate.

## 6. Hủy các tác vụ còn lại và phản hồi interruption

Hủy một StructuredTaskScope sẽ interrupt thread đang thực hiện các subtask chưa hoàn thành. Interruption là một tín hiệu yêu cầu tác vụ dừng; JVM không cưỡng bức kết thúc thread.

Một tác vụ hợp tác với hủy nên:

- Dùng API blocking có thể interrupt khi chờ.
- Đưa timeout vào lời gọi I/O hoặc client mạng.
- Dừng vòng lặp khi nhận interrupt.
- Đóng tài nguyên trong finally hoặc try-with-resources.
- Không tiếp tục ghi dữ liệu sau khi biết công việc đã bị hủy.

Ví dụ với thao tác chờ có thể interrupt:

    static String waitForResult(CountDownLatch release)
            throws InterruptedException {
        try {
            release.await();
            return "completed";
        } catch (InterruptedException e) {
            releaseLocalResources();
            throw e;
        }
    }

Để truyền interruption đúng cách, tác vụ ném lại InterruptedException. Nếu một API buộc phải bắt exception này, hãy khôi phục trạng thái interrupt bằng Thread.currentThread().interrupt() rồi thoát khỏi công việc. Không nên nuốt interruption và tiếp tục vòng lặp.

### Kiểm thử một lỗi làm hủy sibling task

Có thể dùng CountDownLatch để bảo đảm tác vụ chờ đã bắt đầu trước khi tác vụ gây lỗi được fork:

    static void testFailureCancelsSibling()
            throws InterruptedException {
        var siblingStarted = new CountDownLatch(1);
        var siblingInterrupted = new AtomicBoolean();

        try (var scope = StructuredTaskScope.open()) {
            scope.fork(() -> {
                siblingStarted.countDown();
                try {
                    new CountDownLatch(1).await();
                    return "unexpected";
                } catch (InterruptedException e) {
                    siblingInterrupted.set(true);
                    throw e;
                }
            });

            siblingStarted.await();

            scope.fork(() -> {
                throw new IOException("simulated failure");
            });

            try {
                scope.join();
                throw new AssertionError("Expected task failure");
            } catch (ExecutionException e) {
                assert e.getCause() instanceof IOException;
            }
        }

        // close() đã chờ sibling kết thúc.
        assert siblingInterrupted.get();
    }

Bài kiểm thử không phụ thuộc vào thời gian ngủ cố định. Latch điều phối thứ tự; tác vụ sibling chỉ kết thúc khi nhận interruption từ scope. Sau khối try, close() đã chờ thread con kết thúc nên có thể kiểm tra cờ siblingInterrupted.

## 7. Timeout và giới hạn của việc hủy

JDK 27 preview cho phép cấu hình timeout khi mở scope:

    Duration timeout = Duration.ofSeconds(2);

    try (var scope = StructuredTaskScope.open(
            config -> config
                    .withName("profile-lookup")
                    .withTimeout(timeout))) {
        var user = scope.fork(() -> fetchUser(userId));
        var orders = scope.fork(() -> fetchOrders(userId));

        scope.join();
        return new Profile(user.get(), orders.get());
    } catch (ExecutionException e) {
        if (e.getCause()
                instanceof StructuredTaskScope.CancelledByTimeoutException) {
            throw new ProfileTimeoutException(e);
        }
        throw new ProfileLoadException(e.getCause());
    }

Timeout bắt đầu khi scope được mở, không phải chỉ khi join() bắt đầu. Khi timeout hết hạn, scope bị hủy và join() với chính sách mặc định ném ExecutionException có cause là CancelledByTimeoutException.

Timeout không phải lệnh kill thread. close() vẫn chờ các thread đã fork kết thúc. Nếu một tác vụ đang gọi thư viện native, I/O không hỗ trợ interrupt hoặc đang kẹt trong vòng lặp không kiểm tra trạng thái hủy, thời gian đóng scope có thể dài hơn timeout rất nhiều.

Do đó, cần kết hợp:

- Timeout ở cấp scope để giới hạn thời gian chờ tổng thể.
- Timeout riêng ở HTTP client, JDBC driver, socket hoặc API bên ngoài.
- Interruption hợp tác trong mã xử lý nội bộ.
- Cleanup có thể chạy nhiều lần an toàn và không tạo thêm tác vụ detached.

## 8. Vì sao vẫn có thể rò rỉ công việc dù dùng StructuredTaskScope?

StructuredTaskScope chỉ quản lý các thread mà chính scope tạo ra bằng fork(). Nó không tự động quản lý mọi công việc được khởi chạy gián tiếp.

| Nguyên nhân | Hệ quả | Cách khắc phục |
|---|---|---|
| Subtask tạo raw Thread hoặc virtual thread rồi trả về ngay | Thread đó không thuộc scope và có thể sống lâu hơn parent | Fork công việc vào scope hoặc mở scope lồng nhau |
| Subtask submit tác vụ vào executor dùng chung rồi không giữ Future | Tác vụ có thể tiếp tục sau khi scope đóng | Quản lý Future và cancellation rõ ràng; tránh fire-and-forget |
| Bắt InterruptedException rồi bỏ qua | Tác vụ không phản hồi hủy | Ném lại exception hoặc khôi phục interrupt rồi thoát |
| Gọi API I/O không có timeout và không thể interrupt | close() có thể chờ vô hạn | Đặt timeout tại client/driver và dùng API có cơ chế hủy |
| Không gọi join() sau khi fork | Scope bị đóng trong trạng thái sai quy trình | Luôn join sau khi fork; xử lý InterruptedException có chủ đích |
| Dùng scope từ thread khác thread sở hữu | Vi phạm cấu trúc và có thể ném StructureViolationException | Chỉ owner thread gọi fork, join, close |
| Task đã ghi side effect trước khi nhận hủy | Hủy không thể tự rollback dữ liệu đã ghi | Dùng transaction, idempotency key hoặc cơ chế bù trừ |

StructuredTaskScope chỉ bảo đảm vòng đời cho các thread do scope trực tiếp tạo ra. Nó không tự động quản lý thread hoặc executor được tạo bên trong một subtask. Nếu subtask cần tạo công việc con, hãy dùng scope lồng nhau để vòng đời được lồng theo thứ tự; scope con phải đóng trước khi subtask cha kết thúc.

Không được hiểu bảo đảm của scope là mọi side effect sẽ tự biến mất khi cancellation xảy ra. Một tác vụ có thể hoàn tất ghi database ngay trước khi nhận interrupt; kết quả của nó có thể không còn được dùng nhưng dữ liệu bên ngoài đã thay đổi.

## 9. ScopedValue và context của tác vụ con

StructuredTaskScope có thể truyền binding ScopedValue từ owner sang các subtask được fork trong scope. Scope chụp các binding khi được mở; việc fork kiểm tra rằng binding hiện tại vẫn khớp với binding đã chụp. Cơ chế này ngăn parent khôi phục context trong khi subtask còn sử dụng nó.

Điều này hữu ích cho request ID, tenant hoặc principal bất biến:

    static Profile loadProfileWithContext(String requestId) throws Exception {
        return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var a = scope.fork(() -> fetchAUsingRequestContext());
                var b = scope.fork(() -> fetchBUsingRequestContext());
                scope.join();
                return combine(a.get(), b.get());
            }
        });
    }

Nếu value được chia sẻ giữa các thread, object đó phải immutable hoặc mọi truy cập mutable phải được đồng bộ. ScopedValue bảo vệ vòng đời binding, không biến object mutable bên trong thành thread-safe.

## 10. Lựa chọn ổn định khi chưa dùng được StructuredTaskScope

Trên các JDK GA hiện tại trước khi JDK 28 phát hành, có thể dùng **ExecutorService** cùng **Future**. Virtual threads đã ổn định từ Java 21; ExecutorService hỗ trợ try-with-resources từ Java 19.

Ví dụ sau phát hiện lỗi theo thứ tự hoàn thành, hủy các Future còn lại rồi đóng executor:

    record IndexedResult<T>(int index, T value) {}

    static <T> List<T> invokeFailFast(List<? extends Callable<T>> tasks)
            throws InterruptedException, ExecutionException {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            CompletionService<IndexedResult<T>> completed =
                    new ExecutorCompletionService<>(executor);
            List<Future<IndexedResult<T>>> futures = new ArrayList<>();

            for (int i = 0; i < tasks.size(); i++) {
                int index = i;
                Callable<T> task = tasks.get(i);
                futures.add(completed.submit(
                        () -> new IndexedResult<>(index, task.call())));
            }

            List<T> results =
                    new ArrayList<>(Collections.nCopies(tasks.size(), null));

            try {
                for (int i = 0; i < tasks.size(); i++) {
                    IndexedResult<T> result = completed.take().get();
                    results.set(result.index(), result.value());
                }
                return Collections.unmodifiableList(new ArrayList<>(results));
            } catch (ExecutionException | InterruptedException failure) {
                futures.forEach(future -> future.cancel(true));
                throw failure;
            }
        }
    }

CompletionService giúp nhận kết quả theo thứ tự tác vụ hoàn thành, thay vì chờ Future đầu tiên trong danh sách. Khi một Future thất bại hoặc caller bị interrupt, mã gọi cancel(true) cho các Future còn lại.

ExecutorService.close() chờ các tác vụ kết thúc. cancel(true) gửi interruption đến tác vụ đang chạy nhưng không buộc chúng dừng. Nếu một Callable bỏ qua interrupt, close() vẫn có thể chờ lâu. Đây là phần trách nhiệm mà StructuredTaskScope cũng không thể loại bỏ: tác vụ phải hợp tác với cancellation.

Ví dụ này dùng virtual-thread-per-task executor đã ổn định, nhưng caller vẫn phải tự quản lý danh sách Future, chính sách hủy và kết quả một phần. StructuredTaskScope gom các trách nhiệm đó vào một phạm vi có owner và Joiner.

## 11. Kiểm thử để phát hiện tác vụ sót

Không chỉ kiểm tra kết quả trả về. Hãy kiểm tra cả trạng thái và vòng đời:

| Kịch bản | Điều cần xác nhận |
|---|---|
| Tất cả tác vụ thành công | Kết quả đầy đủ và đúng thứ tự theo logic nghiệp vụ |
| Một tác vụ thất bại | join() hoặc Joiner trả đúng outcome; sibling nhận tín hiệu hủy |
| Hai tác vụ thất bại gần đồng thời | Không giả định thứ tự exception; ghi nhận lỗi theo chính sách |
| Lỗi một phần được chấp nhận | SUCCESS được dùng; FAILED được ghi nhận; UNAVAILABLE không bị đọc như kết quả |
| Timeout | Scope bị hủy, các tác vụ phản hồi interruption và không còn thread chạy sót |
| Owner bị interrupt | Scope được đóng, caller giữ đúng interrupt semantics |
| Task tạo công việc con | Công việc con nằm trong scope lồng nhau hoặc được quản lý riêng |
| Task bị lỗi sau khi tạo side effect | Transaction hoặc cơ chế bù trừ giữ dữ liệu nhất quán |

Ưu tiên CountDownLatch, Phaser hoặc các điểm đồng bộ rõ ràng để điều khiển thứ tự trong test. Tránh dùng Thread.sleep để phỏng đoán tác vụ nào đã chạy trước. Đặt timeout cho bài kiểm thử để phát hiện trường hợp close() chờ quá lâu, nhưng không dùng timeout test làm cách che giấu một task không hợp tác.

Khi cần điều tra trong môi trường chạy, có thể đặt tên scope bằng cấu hình JDK 27 preview và quan sát thread dump. Scope hierarchy giúp xác định tác vụ nào thuộc request nào; nếu thread tiếp tục chạy sau khi owner đã thoát, hãy kiểm tra thread hoặc executor được tạo ngoài scope.

## 12. Quy tắc thiết kế

- Mở scope bằng try-with-resources và chỉ để owner thread gọi fork, join, close.
- Fork các tác vụ có cùng vòng đời nghiệp vụ vào một scope.
- Chọn Joiner theo chính sách thực tế: tất cả thành công, một kết quả thành công, hay giữ kết quả một phần.
- Sau join(), chỉ đọc get() với SUCCESS và exception() với FAILED.
- Xem UNAVAILABLE là kết quả không sẵn sàng, không phải exception.
- Đặt timeout tổng thể và timeout ở từng I/O boundary.
- Cho tác vụ phản hồi interruption; cleanup rồi thoát nhanh.
- Không tạo thread hoặc executor detached bên trong subtask.
- Không dựa vào cancellation để rollback side effect đã xảy ra.
- Kiểm thử cả kết quả lẫn việc các tác vụ thực sự kết thúc.

## 13. Tài liệu tham khảo

1. [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — API preview mới nhất trong JDK 27.
2. [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — chuẩn hóa Structured Concurrency trong JDK 28.
3. [OpenJDK review: Implement JEP 543](https://www.mail-archive.com/core-libs-dev%40openjdk.org/msg75715.html) — bỏ preview annotation và cập nhật since cho JDK 28.
4. [Oracle Java SE 27 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — open, fork, join, close, Joiner, timeout và cancellation.
5. [Oracle Java SE 27 — StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — allSuccessfulOrThrow, anySuccessfulOrThrow, allUntil và custom policy.
6. [Oracle Java SE 27 — StructuredTaskScope.Subtask](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html) — trạng thái SUCCESS, FAILED, UNAVAILABLE, get và exception.
7. [Oracle JDK 27 — Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — vòng đời scope, Joiner và cấu trúc tác vụ lồng nhau.
8. [JEP 428](https://openjdk.org/jeps/428), [JEP 437](https://openjdk.org/jeps/437), [JEP 453](https://openjdk.org/jeps/453), [JEP 462](https://openjdk.org/jeps/462), [JEP 480](https://openjdk.org/jeps/480), [JEP 499](https://openjdk.org/jeps/499), [JEP 505](https://openjdk.org/jeps/505), [JEP 525](https://openjdk.org/jeps/525) — lịch sử incubator và preview.
9. [Oracle Java SE 27 — ExecutorService API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html) — lifecycle và AutoCloseable của executor.
10. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — mốc GA dự kiến của JDK 28 và trạng thái LTS.
