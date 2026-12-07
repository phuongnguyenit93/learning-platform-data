# Tránh join hoặc get chặn tiến độ trong cùng nhóm luồng

CompletableFuture cho phép mô tả công việc bất đồng bộ như một đồ thị các stage phụ thuộc nhau. Mỗi stage có thể tiếp tục khi dữ liệu đầu vào sẵn sàng, thay vì giữ một thread để chờ kết quả của stage khác. Tuy nhiên, nếu gọi join() hoặc get() bên trong một worker đang thuộc chính nhóm luồng cần chạy công việc được chờ, worker đó sẽ bị chiếm dụng trong lúc task phụ thuộc vẫn nằm trong hàng đợi. Với executor có số worker hữu hạn, tình huống này có thể làm cả nhóm luồng ngừng tiến triển.

Lỗi này thường được gọi là thread starvation hoặc thread-starvation deadlock. Nó không chỉ xuất hiện khi một thread chờ chính nó. Nhiều worker có thể cùng chờ các task đang xếp hàng trong cùng executor; khi không còn worker rảnh để chạy các task đó, hệ thống không thể tự tiến lên. Dùng get(timeout) chỉ giới hạn thời gian chờ của caller, không tự giải phóng worker ngay và cũng không dừng công việc nền.

Bài thuộc chương **CompletableFuture** của module DATAFLOW_PROGRAMMING. Nội dung tập trung vào cách nhận diện blocking wait trong cùng thread pool, thay join/get bằng composition, chọn executor theo loại công việc, phối hợp nhánh bằng thenCombine/allOf, kiểm soát timeout/cancellation và quan sát thread starvation trong Java 17.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao join() và get() chặn thread khi future chưa hoàn tất.
2. Nhận diện thread starvation và deadlock do worker chờ task trong cùng executor.
3. Phân biệt blocking ở boundary của ứng dụng với blocking bên trong worker.
4. Thay nested join/get bằng thenCompose, thenCombine và các stage composition.
5. Dùng allOf làm barrier rồi đọc kết quả đã hoàn tất an toàn.
6. Hiểu callback không Async có thể chạy trên thread hoàn tất stage.
7. Chọn executor riêng cho CPU work và blocking I/O.
8. Giới hạn concurrency, queue và tài nguyên khi tách executor.
9. Phân biệt timeout của future với việc hủy request hoặc task thực tế.
10. Thiết kế test tái hiện starvation và metric để phát hiện sớm.

## 2. Vì sao join() và get() có thể chặn tiến độ?

join() và get() đều chờ cho tới khi future hoàn tất nếu kết quả chưa sẵn sàng. Thread gọi chúng không thể tiếp tục thực hiện công việc khác trong thời gian chờ.

Ví dụ đơn giản:

~~~java
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(this::loadRemoteData);

String value = future.join();
~~~

Nếu lời gọi này chạy trên thread request chuyên dụng và số request đồng thời được kiểm soát, blocking có thể là một quyết định ở boundary đồng bộ. Nhưng nếu nó chạy bên trong một worker của executor mà loadRemoteData hoặc một stage phụ thuộc cần dùng lại executor đó, worker bị giữ lại có thể làm chậm chính công việc đang chờ.

### 2.1. Blocking không chỉ tốn thời gian CPU

Trong lúc chờ, thread không thực hiện công việc hữu ích. Nó vẫn chiếm một slot worker của pool, có thể giữ stack, context và các tài nguyên khác. Khi nhiều worker cùng chờ, executor không còn worker để lấy task tiếp theo từ queue.

Vì vậy, vấn đề chính không đơn thuần là một lời gọi chờ lâu. Vấn đề là worker bị giữ trong khi tiến độ của graph lại phụ thuộc vào công việc cần chính pool đó chạy.

## 3. Thread starvation trong executor có số worker hữu hạn

Giả sử một executor chỉ có một worker:

1. Task A chạy trên worker duy nhất.
2. A tạo task B và submit B vào cùng executor.
3. A gọi B.join().
4. B đang nằm trong queue vì worker đang bận chạy A.
5. A không kết thúc vì đang chờ B; B không thể bắt đầu vì A chưa nhường worker.

~~~mermaid
sequenceDiagram
    participant Q as Executor queue
    participant W as Worker duy nhất
    W->>Q: Submit task B
    Q-->>W: B đang chờ trong queue
    W->>W: Task A gọi B.join()
    Note over W: Worker bị block trong A
    Note over Q: B không có worker để chạy
    Note over W,Q: Không có tiến triển
~~~

Đây là starvation deadlock: task đang chạy giữ worker cần thiết để chạy task mà nó đang chờ.

### 3.1. Ví dụ lỗi với single-thread executor

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

CompletableFuture<String> outer =
    CompletableFuture.supplyAsync(() -> {
        CompletableFuture<String> inner =
            CompletableFuture.supplyAsync(
                () -> "completed",
                pool
            );

        return inner.join();
    }, pool);
~~~

Task outer chạy trên worker duy nhất. Nó submit inner vào cùng pool rồi chờ inner. Inner không thể chạy cho tới khi outer kết thúc, nhưng outer chỉ kết thúc khi inner hoàn tất.

Đoạn code trên minh họa cấu trúc lỗi; không dùng join trong worker theo cách này. Nếu cần thử nghiệm, hãy chạy trong tiến trình test có timeout và dọn executor riêng, tránh để task mắc kẹt tồn tại ngoài test.

### 3.2. Nhiều worker vẫn có thể bị starvation

Tăng pool từ một lên tám worker không loại bỏ nguyên nhân. Nếu tám task cha cùng chiếm tám worker và mỗi task chờ một task con trong cùng pool, tất cả task con vẫn có thể bị kẹt trong queue.

Số worker lớn hơn chỉ làm thay đổi ngưỡng xảy ra lỗi. Nó không sửa dependency sai giữa blocking wait và executor.

## 4. Dùng composition để worker được giải phóng

Thay vì chờ inner bằng join(), hãy trả stage đó cho graph bằng thenCompose:

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

CompletableFuture<String> result =
    CompletableFuture.supplyAsync(() -> "start", pool)
        .thenCompose(value ->
            CompletableFuture.supplyAsync(
                () -> value + "-completed",
                pool
            )
        );
~~~

Stage đầu tiên hoàn tất và trả kết quả. thenCompose nối stage kế tiếp mà không bắt worker giữ chỗ để đợi. Task đầu kết thúc, worker có thể lấy task tiếp theo từ queue. Kết quả cuối chỉ hoàn tất khi stage con hoàn tất.

### 4.1. Chọn đúng combinator

| Quan hệ dữ liệu | Combinator |
| --- | --- |
| Biến đổi giá trị đồng bộ | thenApply |
| Bước kế tiếp trả về một CompletionStage | thenCompose |
| Hai nhánh độc lập cần cả hai kết quả | thenCombine |
| Chờ hai nhánh hoàn tất nhưng không cần giá trị | runAfterBoth |
| Chờ nhiều nhánh hoàn tất | allOf |
| Chọn outcome của nhánh hoàn tất đầu tiên | anyOf |

Nếu function trả về CompletionStage, thenCompose thường là lựa chọn đúng. thenApply sẽ tạo future lồng nhau; gọi join bên trong thenApply để lấy stage con lại đưa blocking vào graph.

## 5. thenCompose thay cho nested get/join

Giả sử cần đọc đơn hàng rồi dùng customerId để đọc hồ sơ khách hàng.

Cách chặn:

~~~java
CompletableFuture<Customer> customer =
    CompletableFuture.supplyAsync(() -> loadOrder("O-42"), ioExecutor)
        .thenApply(order ->
            CompletableFuture.supplyAsync(
                () -> loadCustomer(order.customerId()),
                ioExecutor
            ).join()
        );
~~~

Callback thenApply phải giữ thread để chờ loadCustomer. Nếu các callback hoặc I/O task khác cũng cần ioExecutor, queue có thể bị nghẽn.

Cách composition:

~~~java
CompletableFuture<Customer> customer =
    CompletableFuture.supplyAsync(() -> loadOrder("O-42"), ioExecutor)
        .thenCompose(order ->
            CompletableFuture.supplyAsync(
                () -> loadCustomer(order.customerId()),
                ioExecutor
            )
        );
~~~

thenCompose trả ngay stage con cho graph. Worker hoàn tất callback sau khi đăng ký công việc tiếp theo, thay vì chờ kết quả của nó.

### 5.1. Không bọc stage bằng join để ép kiểu

Nếu một hàm đã trả CompletionStage, hãy giữ kiểu đó qua pipeline. Không chuyển thành giá trị đồng bộ giữa chừng chỉ để code trông giống lời gọi hàm thông thường.

Việc nối stage giúp runtime biết dependency, cho phép worker xử lý task khác trong lúc chờ I/O và giúp caller quan sát completion/error ở một boundary rõ ràng.

## 6. thenCombine cho hai nhánh độc lập

Nếu hai tác vụ không phụ thuộc nhau, hãy khởi chạy cả hai rồi ghép kết quả:

~~~java
CompletableFuture<Customer> customer =
    loadCustomerAsync(customerId);

CompletableFuture<Inventory> inventory =
    loadInventoryAsync(productId);

CompletableFuture<Decision> decision =
    customer.thenCombine(inventory, (loadedCustomer, stock) ->
        decide(loadedCustomer, stock)
    );
~~~

Không cần một worker chờ customer.join() rồi mới gọi inventory.join(). Hai nhánh có thể tiến triển độc lập; thenCombine chỉ tạo dependency ở bước cần cả hai kết quả.

Nếu một nhánh hoàn tất exceptional, hàm kết hợp bình thường không chạy và stage kết quả sẽ mang trạng thái exceptional theo contract.

## 7. allOf là barrier; join sau barrier có thể an toàn

allOf tạo một stage hoàn tất khi tất cả future đầu vào đã hoàn tất. Khi barrier hoàn tất bình thường, mỗi future thành phần đã sẵn sàng; gọi join để lấy kết quả trong continuation lúc này không còn phải đợi.

~~~java
CompletableFuture<User> user = loadUserAsync(userId);
CompletableFuture<List<Order>> orders = loadOrdersAsync(userId);
CompletableFuture<Preferences> preferences =
    loadPreferencesAsync(userId);

CompletableFuture<Dashboard> dashboard =
    CompletableFuture.allOf(user, orders, preferences)
        .thenApply(ignored ->
            new Dashboard(
                user.join(),
                orders.join(),
                preferences.join()
            )
        );
~~~

Các join bên trong thenApply ở đây là thao tác đọc kết quả đã hoàn tất, không phải chờ một công việc còn pending. Nếu allOf hoàn tất exceptional, thenApply không được gọi.

### 7.1. allOf không làm cho mọi join đều an toàn

Mẫu trên chỉ an toàn vì barrier bảo đảm các stage thành phần đã hoàn tất trước khi continuation chạy. Không áp dụng cách suy luận này cho future chưa được đưa vào barrier hoặc stage con được tạo sau barrier.

Nếu chỉ cần kết hợp hai giá trị, thenCombine thường biểu đạt dependency trực tiếp và có kiểu rõ hơn.

## 8. Blocking ở boundary và blocking trong worker

Không phải mọi lời gọi get hoặc join đều là lỗi. Điều quan trọng là thread nào đang chờ và công việc được chờ cần tài nguyên nào.

| Vị trí gọi | Đánh giá |
| --- | --- |
| Main thread chờ kết quả ở cuối chương trình mẫu | Có thể chấp nhận |
| Adapter đồng bộ chờ một stage, với giới hạn request rõ ràng | Có thể chấp nhận nếu capacity được tính |
| Worker của pool chờ task cần chạy trong cùng pool | Nguy cơ starvation/deadlock cao |
| Callback trong common pool chờ blocking I/O khác | Có thể làm cạn worker |
| Event loop của web server chờ future | Rất nguy hiểm vì có thể chặn nhiều request |
| Test thread chờ future với timeout | Thường phù hợp nếu cleanup được thực hiện |

Một API server nên trả CompletionStage/CompletableFuture cho framework nếu framework hỗ trợ asynchronous response. Nếu phải chuyển sang API đồng bộ, thực hiện việc chờ ở boundary được quản lý riêng, không chặn event loop hoặc worker xử lý completion.

## 9. Callback không Async có thể chạy trên thread hoàn tất stage

thenApply, thenCompose và các method không có hậu tố Async có thể chạy callback trên thread hoàn tất stage nguồn hoặc thread đăng ký callback nếu stage đã hoàn tất. Vì vậy, callback dài hoặc blocking có thể giữ thread đang hoàn tất một nhánh.

~~~java
source.thenApply(value -> expensiveBlockingCall(value));
~~~

Nếu expensiveBlockingCall thực hiện I/O hoặc tính toán dài, hãy chuyển nó sang executor thích hợp:

~~~java
source.thenApplyAsync(
    value -> expensiveBlockingCall(value),
    blockingIoExecutor
);
~~~

Async không có nghĩa là tự động có thread riêng cho từng stage. Nó có nghĩa action được lên lịch qua async execution facility. Nếu không truyền executor, các method Async thường dùng ForkJoinPool.commonPool trong cấu hình mặc định.

### 9.1. Callback đồng bộ nên ngắn

Các phép biến đổi nhỏ, thuần và không blocking thường phù hợp với thenApply. Công việc CPU nặng hoặc I/O blocking nên được phân loại và đưa tới executor riêng. Đừng biến thread hoàn tất source thành nơi chạy một chuỗi xử lý dài.

## 10. Common ForkJoinPool không phải giải pháp cho mọi kiểu blocking

Các method CompletableFuture Async không chỉ định executor thường dùng common ForkJoinPool. Pool này được thiết kế cho kiểu công việc fork/join và work-stealing, thường là các tác vụ có thể chia nhỏ và không chặn lâu.

Một số cơ chế trong ForkJoinPool có thể bù worker cho những dạng blocking được nhận diện hoặc được khai báo qua ManagedBlocker. Tuy nhiên, không nên dựa vào compensation để xây capacity cho các lời gọi I/O tùy ý. Compensation không biến một graph có dependency blocking sai thành graph an toàn.

### 10.1. Không để blocking I/O chiếm common pool

Nếu mỗi stage gọi database hoặc HTTP client theo kiểu blocking, hãy:
- Dùng API bất đồng bộ native nếu có.
- Hoặc dùng executor I/O riêng có giới hạn.
- Đặt timeout cho từng lời gọi.
- Giới hạn số request đang bay tới dịch vụ ngoài.
- Xử lý queue saturation và rejection.
- Đo thời gian chờ trong executor.

Không tạo pool vô hạn chỉ để tránh starvation. Tăng số thread mà không giới hạn concurrency có thể làm quá tải database, socket hoặc dịch vụ downstream.

## 11. Tách executor CPU và I/O

Một pipeline có thể có cả bước I/O và CPU:

- I/O: truy vấn database, gọi HTTP, đọc file.
- CPU: parse, validate, tính toán, mã hóa.
- Persist: ghi database hoặc gửi message.

Có thể dùng executor riêng để giới hạn và quan sát từng nhóm công việc:

~~~mermaid
flowchart LR
    A["Start stage"] --> I["Bounded I/O executor"]
    I --> C["CPU executor"]
    C --> W["Bounded I/O executor"]
    W --> R["Completion"]
~~~

Ví dụ:
- I/O executor có concurrency phù hợp với connection pool và giới hạn downstream.
- CPU executor có số worker gần số core khả dụng, điều chỉnh theo workload.
- Queue có giới hạn để hệ thống có điểm từ chối hoặc backpressure rõ ràng.

### 11.1. Bounded queue và rejection

Executors.newFixedThreadPool dùng số worker cố định nhưng queue mặc định không giới hạn. Nếu producer submit nhanh hơn worker xử lý, queue có thể tăng liên tục và tiêu thụ bộ nhớ.

Với service production, cân nhắc ThreadPoolExecutor có bounded queue và rejection policy. Khi bị reject, stage cần hoàn tất exceptional hoặc caller phải xử lý admission failure. Không âm thầm bỏ task cần thiết.

### 11.2. Giới hạn tài nguyên downstream

Executor I/O có 50 worker không có nghĩa database chịu được 50 truy vấn đồng thời. Cần giới hạn theo connection pool, quota API và năng lực dịch vụ.

Có thể dùng semaphore hoặc bulkhead để giới hạn số lời gọi đồng thời. Khi hết permit, chọn chờ có timeout, từ chối sớm hoặc đưa vào queue có giới hạn theo SLA.

## 12. get(timeout) chỉ giới hạn thời gian chờ

get(timeout, unit) giúp caller không chờ vô hạn:

~~~java
try {
    Result result = future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    // Caller hết thời gian chờ.
}
~~~

TimeoutException cho biết caller đã hết thời gian chờ. Nó không tự hủy future, không interrupt supplier và không dừng HTTP/database request đang chạy.

Nếu caller bắt TimeoutException rồi bỏ qua future, công việc nền vẫn có thể tiếp tục và giữ tài nguyên.

### 12.1. orTimeout và completeOnTimeout

orTimeout làm CompletableFuture hoàn tất exceptional bằng TimeoutException khi hết thời hạn. completeOnTimeout hoàn tất future bằng giá trị fallback. Cả hai điều khiển outcome của future; không nên xem chúng là cancellation API của tài nguyên bên dưới.

Nếu cần dừng lời gọi HTTP, phải dùng cancellation handle của HTTP client. Nếu cần interrupt task Java, cần giữ Future/FutureTask thực thi hoặc cancellation token mà task chủ động kiểm tra.

## 13. get() và join() khác nhau khi bị interrupt

| Method | Khi chờ | Xử lý interruption |
| --- | --- | --- |
| get() | Blocking tới khi hoàn tất | Ném InterruptedException |
| get(timeout, unit) | Blocking tối đa thời hạn | Ném InterruptedException hoặc TimeoutException |
| join() | Blocking tới khi hoàn tất | Không khai báo InterruptedException; không dùng nó như cơ chế hủy chờ |
| getNow(value) | Không chờ | Trả fallback nếu chưa hoàn tất bình thường |

Nếu bắt InterruptedException, thường cần dừng hoặc cleanup phù hợp rồi khôi phục interrupt status khi không truyền exception lên caller:

~~~java
try {
    return future.get();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Waiting was interrupted", interrupted);
}
~~~

Đừng bắt InterruptedException rồi tiếp tục chờ hoặc tiếp tục vòng lặp như không có gì xảy ra. Với join, caller không nhận InterruptedException; vì thế không nên dùng join trong worker cần phản ứng nhanh với shutdown/interruption.

## 14. Không polling future bằng isDone()

Một anti-pattern là lặp liên tục:

~~~java
while (!future.isDone()) {
    // wait
}
~~~

Đây là busy waiting: thread tiêu tốn CPU để kiểm tra trạng thái thay vì làm công việc khác. Nó cũng không tạo dependency graph rõ ràng.

Hãy nối callback:

~~~java
future.thenAccept(this::processResult);
~~~

Hoặc dùng allOf/thenCombine nếu cần nhiều kết quả. Nếu thật sự cần chờ ở boundary đồng bộ, dùng get có timeout thay vì vòng lặp polling.

## 15. Cancellation phải tới được task thực tế

Khi caller hủy CompletableFuture, không nên mặc định supplier chạy trong executor đã dừng. CompletableFuture.cancel(true) không dùng tham số mayInterruptIfRunning để điều khiển computation đang chạy.

Một cancellation design tốt cần:
- Gắn cancellation scope với request hoặc graph.
- Giữ handle của HTTP request, database query hoặc FutureTask.
- Truyền cancellation token tới bước CPU dài để kiểm tra tại điểm an toàn.
- Đặt timeout ở client I/O.
- Cleanup resource và release semaphore trong finally.
- Ghi nhận task đã nhận cancellation và task đã thực sự dừng.

Hủy stage downstream không tự động hủy sibling hoặc mọi stage upstream. Nếu một graph có nhiều nhánh, coordinator cần xác định nhánh nào thuộc cùng cancellation scope.

## 16. Java 17: pipeline không chặn worker để chờ dependency

Ví dụ dưới đây:
- Đọc đơn hàng qua I/O executor.
- Sau khi biết customerId, tải khách hàng và giá sản phẩm độc lập.
- Dùng thenCombine để ghép hai nhánh.
- Chuyển phép tính CPU sang CPU executor.
- Ghi báo giá qua I/O executor.
- Trả CompletableFuture cho caller để caller tự composition.

~~~java
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class NonBlockingQuotePipeline {
    record Order(String id, String customerId, String productId,
                 BigDecimal quantity) {}
    record Customer(String id, String tier) {}
    record Price(BigDecimal unitPrice, BigDecimal taxRate) {}
    record Inputs(Order order, Customer customer, Price price) {}
    record Quote(String orderId, BigDecimal total) {}

    static CompletableFuture<Quote> createQuote(
            String orderId,
            Executor ioExecutor,
            Executor cpuExecutor) {

        CompletableFuture<Order> orderFuture =
            CompletableFuture.supplyAsync(
                () -> loadOrder(orderId),
                ioExecutor
            );

        return orderFuture.thenCompose(order -> {
            CompletableFuture<Customer> customerFuture =
                CompletableFuture.supplyAsync(
                    () -> loadCustomer(order.customerId()),
                    ioExecutor
                );

            CompletableFuture<Price> priceFuture =
                CompletableFuture.supplyAsync(
                    () -> loadPrice(order.productId()),
                    ioExecutor
                );

            return customerFuture
                .thenCombine(priceFuture,
                    (customer, price) ->
                        new Inputs(order, customer, price)
                )
                .thenApplyAsync(
                    inputs -> calculate(inputs),
                    cpuExecutor
                )
                .thenCompose(quote ->
                    CompletableFuture.supplyAsync(() -> {
                        saveQuote(quote);
                        return quote;
                    }, ioExecutor)
                );
        });
    }

    static Quote calculate(Inputs inputs) {
        BigDecimal subtotal =
            inputs.price().unitPrice()
                .multiply(inputs.order().quantity());

        BigDecimal discountRate =
            discountForTier(inputs.customer().tier());

        BigDecimal discounted =
            subtotal.multiply(BigDecimal.ONE.subtract(discountRate));

        BigDecimal total =
            discounted.multiply(
                BigDecimal.ONE.add(inputs.price().taxRate())
            );

        return new Quote(inputs.order().id(), total);
    }

    static void shutdown(ExecutorService executor)
            throws InterruptedException {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Executor did not terminate"
                    );
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    // Replace these adapters with real repository operations.
    static Order loadOrder(String id) {
        throw new UnsupportedOperationException("Implement repository");
    }

    static Customer loadCustomer(String id) {
        throw new UnsupportedOperationException("Implement repository");
    }

    static Price loadPrice(String productId) {
        throw new UnsupportedOperationException("Implement repository");
    }

    static BigDecimal discountForTier(String tier) {
        throw new UnsupportedOperationException("Implement policy");
    }

    static void saveQuote(Quote quote) {
        throw new UnsupportedOperationException("Implement repository");
    }

    public static void main(String[] args) throws Exception {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(16);
        ExecutorService cpuExecutor = Executors.newFixedThreadPool(
            Math.max(1, Runtime.getRuntime().availableProcessors())
        );

        try {
            CompletableFuture<Quote> result =
                createQuote("O-42", ioExecutor, cpuExecutor);

            // This is the synchronous application boundary, not a pool worker.
            Quote quote = result.get(10, TimeUnit.SECONDS);
            System.out.println(quote);
        } finally {
            try {
                shutdown(ioExecutor);
            } finally {
                shutdown(cpuExecutor);
            }
        }
    }
}
~~~

Trong ứng dụng thực tế, các repository adapter phải có timeout và cancellation riêng. Hai executor trong ví dụ minh họa việc tách loại công việc; production cần cấu hình bounded queue, giới hạn concurrency, rejection policy và metrics. Main thread chỉ chờ ở boundary của chương trình mẫu. Nếu đây là request handler chạy trong event loop hoặc worker pool giới hạn, hãy trả stage về framework thay vì gọi get.

### 16.1. Đặt timeout mà không nhầm với hủy I/O

Caller có thể giới hạn thời gian chờ:

~~~java
CompletableFuture<Quote> bounded =
    createQuote(orderId, ioExecutor, cpuExecutor)
        .orTimeout(3, TimeUnit.SECONDS);
~~~

Nếu bounded timeout, caller nhận TimeoutException. Các thao tác repository đã bắt đầu vẫn có thể chạy. Cần truyền cancellation scope tới client tương ứng nếu muốn dừng request con và giải phóng tài nguyên.

## 17. Trường hợp allOf và join hợp lệ

Một số code cần chờ nhiều nhánh rồi xử lý kết quả cùng lúc. Dùng allOf làm barrier:

~~~java
CompletableFuture<A> a = loadAAsync();
CompletableFuture<B> b = loadBAsync();
CompletableFuture<C> c = loadCAsync();

CompletableFuture<Result> result =
    CompletableFuture.allOf(a, b, c)
        .thenApply(ignored ->
            combine(a.join(), b.join(), c.join())
        );
~~~

Các join trong continuation này chỉ đọc kết quả đã hoàn tất sau barrier. Đây là một cách dùng có chủ đích, khác với việc worker tự submit task vào cùng pool rồi join task còn pending.

Nếu cần kết hợp hai stage, thenCombine thường gọn hơn. Nếu cần tập hợp số lượng stage động, allOf có ích nhưng cần tự chuyển kết quả thành collection có kiểu.

## 18. Kiểm thử thread starvation một cách xác định

Không nên dùng sleep dài để hy vọng race condition xuất hiện. Có thể kiểm thử bằng single-thread executor và future điều khiển thủ công.

Các test hữu ích:
- Tái hiện outer task submit inner task vào cùng single-thread pool rồi chờ inner.
- Kiểm tra phiên bản thenCompose hoàn tất mà không cần worker bổ sung.
- Kiểm tra thenCombine chỉ chạy sau khi cả hai nhánh hoàn tất.
- Kiểm tra timeout không được hiểu là task nền đã dừng.
- Kiểm tra executor rejection được truyền thành exceptional completion.
- Kiểm tra shutdown không bỏ quên worker và tài nguyên.

Dùng timeout ngắn cho test để tránh treo suite. Sau test, luôn dọn executor; nếu test cố ý tạo task bị kẹt, hãy cô lập trong executor riêng và đảm bảo tiến trình test không để lại non-daemon worker.

## 19. Quan sát starvation trong môi trường chạy

Các dấu hiệu:
- Queue depth tăng trong khi throughput giảm.
- Active worker count luôn bằng maximum.
- Nhiều thread stack đang ở CompletableFuture.join hoặc waitingGet.
- Task con nằm trong queue nhưng không có worker chạy.
- Latency tăng dù CPU utilization thấp.
- Timeout và rejection tăng cùng lúc.
- Callback completion bị trì hoãn vì thread hoàn tất đang chạy công việc blocking.

Thread dump giúp thấy worker đang chờ ở đâu. JFR có thể giúp quan sát thread park, monitor contention và thời gian thực thi. Metric nên phân theo executor, operation và stage name để xác định pool nào bị nghẽn.

### 19.1. Metric nên thu thập

| Metric | Ý nghĩa |
| --- | --- |
| Active worker count | Số worker đang bận |
| Queue depth | Số task đang chờ |
| Task wait time | Thời gian từ submit tới start |
| Task execution time | Thời gian chạy thực tế |
| Rejected task count | Số task bị từ chối |
| Completion latency | Thời gian từ tạo stage tới hoàn tất |
| Timeout/cancellation count | Số request hết hạn hoặc bị hủy |
| Blocking wait count | Số lần worker chờ future nếu instrument được |
| Downstream in-flight | Số lời gọi tới database/API đang chạy |

## 20. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Pool đứng dù task còn trong queue | Worker chờ task con cùng pool | Thay join/get bằng composition |
| Chỉ xảy ra dưới tải cao | Nhiều task cha cùng chiếm hết worker | Kiểm thử với pool nhỏ và bounded concurrency |
| get(timeout) hết hạn nhưng server vẫn bận | Timeout chỉ kết thúc việc chờ của caller | Gửi cancellation tới task/client thực tế |
| Common pool chậm toàn ứng dụng | Blocking I/O chiếm worker dùng chung | Tách I/O executor hoặc dùng API async |
| Callback làm chậm stage khác | Callback không Async thực hiện công việc dài | Dùng Async với executor phù hợp |
| Queue tăng không giới hạn | Fixed thread pool có unbounded queue | Bounded queue, admission control và rejection |
| Tăng thread vẫn không cải thiện | Downstream đã quá tải hoặc dependency vẫn blocking | Giới hạn concurrency và sửa graph |
| Thread bị giữ sau cancellation | Future đổi trạng thái nhưng I/O không dừng | Client cancellation, timeout và cleanup |
| Dùng join để chờ từng nhánh | Không mô hình hóa dependency | thenCombine hoặc allOf |
| Poll isDone tiêu tốn CPU | Busy waiting | Composition hoặc wait có timeout ở boundary |

## 21. Bài tập thực hành

Một dịch vụ xử lý đơn hàng dùng fixed thread pool có 4 worker. Mỗi request tạo một task cha trên pool này. Task cha:
1. Đọc order.
2. Submit hai task con để đọc customer và inventory vào cùng pool.
3. Gọi join() trên cả hai task con.
4. Tính quyết định và trả kết quả.

Khi có bốn request đồng thời, cả bốn worker đều có thể đang chạy task cha và chờ task con.

Yêu cầu:

1. Vẽ dependency graph và chỉ ra worker nào giữ slot.
2. Giải thích vì sao task con không thể bắt đầu dù chúng đã được submit.
3. Viết lại bằng thenCompose để đọc order rồi khởi chạy customer và inventory.
4. Dùng thenCombine để ghép customer và inventory.
5. Chuyển tính toán CPU sang executor riêng.
6. Xác định vị trí get() có thể chấp nhận ở application boundary.
7. Giải thích vì sao get(timeout) không sửa starvation trong pool.
8. Đề xuất bounded queue, rejection policy và giới hạn request downstream.
9. Thiết kế cancellation khi client HTTP ngắt kết nối.
10. Nêu metric và thread dump evidence giúp xác nhận thread starvation.

### Gợi ý đối chiếu

- Bốn task cha chiếm cả bốn worker; task con nằm trong queue cùng executor.
- Không có worker rảnh để chạy task con, nên task cha không thể hoàn tất.
- thenCompose trả stage con cho graph và giải phóng worker sau callback.
- thenCombine ghép hai kết quả độc lập mà không chặn thread.
- get(timeout) chỉ giới hạn thời gian chờ của caller; worker vẫn bị giữ tới khi chờ kết thúc.
- API server nên trả CompletionStage nếu framework hỗ trợ; không block event loop.
- Cancellation cần scope, handle HTTP request, timeout và cleanup.
- Theo dõi active workers, queue depth, task wait time, completion latency, rejection và stack đang chờ join/get.

## 22. Ghi nhớ

- join() và get() chặn thread nếu future chưa hoàn tất.
- Chờ task cần chạy trong cùng executor có thể tạo thread starvation hoặc deadlock.
- Tăng số worker chỉ thay đổi ngưỡng; không sửa dependency blocking sai.
- thenCompose nối stage bất đồng bộ mà không giữ worker để chờ.
- thenCombine ghép hai nhánh độc lập; allOf tạo barrier cho nhiều nhánh.
- join sau allOf có thể an toàn khi barrier đã hoàn tất bình thường và tất cả future thành phần đã sẵn sàng.
- Callback không Async có thể chạy trên thread hoàn tất stage; giữ callback ngắn và không blocking.
- Tách CPU và I/O executor, giới hạn queue và concurrency downstream.
- Common ForkJoinPool hỗ trợ work-stealing; không dựa vào nó để hấp thụ mọi blocking I/O.
- get(timeout), orTimeout và completeOnTimeout giới hạn outcome/wait nhưng không tự dừng công việc nền.
- Cancellation phải được truyền tới task hoặc client sở hữu tài nguyên.
- Dùng thread dump, queue metrics và task wait time để phát hiện starvation.

Khi thiết kế pipeline CompletableFuture, hãy xác định **thread nào đang chạy callback, task được chờ có cần chính executor đó không, và có thể biểu diễn dependency bằng stage thay vì giữ worker để chờ hay không**. Cách tổ chức này giúp graph tiếp tục tiến triển ngay cả khi một nhánh đang chờ I/O.
