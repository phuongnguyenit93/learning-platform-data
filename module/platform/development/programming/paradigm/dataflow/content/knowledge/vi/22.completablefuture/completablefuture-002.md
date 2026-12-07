# CompletableFuture và hợp đồng CompletionStage

Trong Java, xử lý bất đồng bộ thường được mô hình hóa như một đồ thị các công việc phụ thuộc nhau. Một công việc có thể bắt đầu ngay, hoàn tất sau khi I/O trả về, thất bại hoặc bị hủy. Những công việc phía sau chỉ nên chạy khi điều kiện phụ thuộc của chúng được đáp ứng.

CompletionStage cung cấp hợp đồng để mô tả một bước tính toán sẽ hoàn tất trong tương lai và các bước phụ thuộc vào kết quả đó. CompletableFuture là một implementation có thể được hoàn tất tường minh, kết hợp với Executor, xử lý lỗi và tích hợp với Future. Khi nối nhiều stage, chương trình tạo thành một dataflow graph: kết quả của stage trước trở thành dữ liệu đầu vào cho stage tiếp theo.

Hiểu đúng hợp đồng CompletionStage giúp tránh các lỗi như tạo nested future, chặn thread không cần thiết, dùng sai executor, nuốt exception hoặc tưởng rằng hủy một future sẽ dừng toàn bộ công việc nền. Bài thuộc chương **CompletableFuture** của module DATAFLOW_PROGRAMMING, tập trung vào composition, completion semantics, execution policy, exception, cancellation, timeout và ví dụ Java 17.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Future, CompletionStage và CompletableFuture.
2. Giải thích trạng thái hoàn tất bình thường, hoàn tất exceptional và cancellation.
3. Mô hình hóa các công việc phụ thuộc bằng đồ thị stage.
4. Chọn đúng giữa thenApply, thenCompose, thenCombine và các nhóm method tương ứng.
5. Phân biệt callback đồng bộ với callback có hậu tố Async.
6. Chọn Executor phù hợp và tránh chặn common ForkJoinPool.
7. Xử lý lỗi bằng exceptionally, handle, whenComplete và exceptionallyCompose.
8. Ghép nhiều công việc bằng allOf và anyOf.
9. Hiểu giới hạn của cancellation và cách truyền yêu cầu hủy tới task thực tế.
10. Dùng timeout, minimalCompletionStage và copy để kiểm soát API bất đồng bộ.
11. Thiết kế, kiểm thử và quan sát một pipeline CompletableFuture có thể vận hành an toàn.

## 2. Future, CompletionStage và CompletableFuture

Ba kiểu này có vai trò khác nhau:

| Kiểu | Vai trò | Khả năng chính |
| --- | --- | --- |
| Future | Đại diện kết quả có thể có trong tương lai | get, kiểm tra done, cancel |
| CompletionStage | Hợp đồng của một bước có thể nối với bước tiếp theo | thenApply, thenCompose, thenCombine, xử lý lỗi |
| CompletableFuture | Implementation của cả Future và CompletionStage | Tạo stage, hoàn tất tường minh, ghép stage, timeout và completion control |

Future chủ yếu cho phép caller chờ kết quả hoặc yêu cầu hủy. CompletionStage mô tả quan hệ phụ thuộc mà không buộc caller phải chặn để lấy kết quả. CompletableFuture kết hợp cả hai và cung cấp nhiều cách tạo, kết thúc và kết nối các stage.

Một API có thể trả về CompletionStage để người gọi chỉ quan tâm tới hợp đồng bất đồng bộ. Bên trong implementation, hệ thống giữ CompletableFuture để điều phối việc hoàn tất.

### 2.1. Một stage biểu diễn điều gì?

Một stage đại diện cho kết quả của một hành động có thể hoàn tất sau này. Ví dụ:
- Đọc đơn hàng từ cache.
- Gọi dịch vụ khách hàng.
- Tính thuế từ dữ liệu đã nhận.
- Ghi kết quả vào database.

Stage có thể:
- Chưa hoàn tất.
- Hoàn tất bình thường với một giá trị hoặc void.
- Hoàn tất exceptional với một lỗi.
- Bị hủy nếu implementation hỗ trợ cancellation.

Stage không nhất thiết tạo một thread riêng. Nó chỉ biểu diễn một completion dependency; việc thực thi phụ thuộc vào API tạo stage, executor và cách callback được nối.

## 3. Completion contract

CompletionStage quy định hành vi của các stage phụ thuộc vào stage trước.

~~~mermaid
stateDiagram-v2
    [*] --> Incomplete
    Incomplete --> Normal: complete(value)
    Incomplete --> Exceptional: completeExceptionally(error)
    Incomplete --> Cancelled: cancel
    Normal --> [*]
    Exceptional --> [*]
    Cancelled --> [*]
~~~

### 3.1. Hoàn tất bình thường

Một stage hoàn tất bình thường khi hành động tạo ra kết quả thành công. Stage phụ thuộc có thể nhận giá trị đó:

~~~java
CompletableFuture<String> name =
    CompletableFuture.completedFuture("Lan");

CompletableFuture<Integer> length =
    name.thenApply(String::length);
~~~

length sẽ hoàn tất với giá trị 3. Không cần gọi get hoặc join để nối hai bước.

### 3.2. Hoàn tất exceptional

Nếu hành động tạo stage ném exception hoặc stage được hoàn tất bằng completeExceptionally, stage đó hoàn tất exceptional. Những callback chỉ xử lý kết quả bình thường như thenApply sẽ không được gọi với giá trị thành công giả định.

Lỗi có thể được xử lý ở một stage phía sau bằng exceptionally, handle hoặc exceptionallyCompose.

### 3.3. Một lần hoàn tất thắng

CompletableFuture cho phép nhiều thành phần cạnh tranh gọi complete hoặc completeExceptionally. Chỉ một thao tác hoàn tất đầu tiên thành công; các lần gọi complete sau trả về false và không thay đổi kết quả đã chốt.

~~~java
CompletableFuture<String> future = new CompletableFuture<>();

boolean first = future.complete("ready");
boolean second = future.complete("late");

System.out.println(first);  // true
System.out.println(second); // false
~~~

Đây là cơ chế hữu ích khi kết quả có thể đến từ nhiều callback, nhưng caller cần xác định ai là owner của việc hoàn tất và cách xử lý những nguồn kết quả đến muộn.

## 4. Nối các stage thành dataflow graph

Mỗi dependent stage là một node mới trong đồ thị. Edge thể hiện quan hệ: stage sau cần kết quả hoặc trạng thái hoàn tất của stage trước.

~~~mermaid
flowchart TD
    A["Load order"] --> B["Load customer"]
    A --> C["Calculate subtotal"]
    B --> D["Calculate discount"]
    C --> E["Calculate tax"]
    D --> F["Build quote"]
    E --> F
    F --> G["Persist quote"]
~~~

Trong graph này, load customer và calculate subtotal có thể chạy độc lập sau khi order được tải. Build quote cần cả discount và tax. Persist quote chỉ chạy sau khi quote đã được tạo.

CompletionStage cho phép mô tả những quan hệ này trực tiếp bằng các combinator, thay vì tạo thread, chờ từng kết quả rồi tự điều phối.

### 4.1. Tạo stage từ công việc đồng bộ

~~~java
CompletableFuture<String> ready =
    CompletableFuture.completedFuture("order-42");
~~~

completedFuture tạo stage đã hoàn tất. Nó hữu ích khi một nhánh có kết quả sẵn nhưng vẫn cần tham gia chung một API bất đồng bộ.

### 4.2. Tạo stage từ công việc bất đồng bộ

~~~java
CompletableFuture<String> loaded =
    CompletableFuture.supplyAsync(() -> loadOrder("order-42"));
~~~

supplyAsync nhận Supplier trả về giá trị. runAsync phù hợp khi công việc không cần phát giá trị, kết quả là Void.

Có thể truyền Executor riêng:

~~~java
CompletableFuture<String> loaded =
    CompletableFuture.supplyAsync(
        () -> loadOrder("order-42"),
        ioExecutor
    );
~~~

Không nên mặc định rằng mọi lời gọi supplyAsync đều tạo thread mới. Nếu không truyền Executor, CompletableFuture dùng cơ chế async mặc định, thường là ForkJoinPool.commonPool trong môi trường thông thường.

## 5. thenApply: biến đổi kết quả đồng bộ

thenApply nhận kết quả của stage trước và biến đổi thành một giá trị mới:

~~~java
CompletableFuture<Integer> amount =
    CompletableFuture.completedFuture(1200);

CompletableFuture<Integer> withTax =
    amount.thenApply(value -> value + value / 10);
~~~

Nếu stage nguồn hoàn tất bình thường, function được gọi và giá trị trả về trở thành kết quả của stage mới. Nếu stage nguồn hoàn tất exceptional, function không được gọi và lỗi được truyền tiếp theo completion semantics.

Dùng thenApply khi bước kế tiếp trả về giá trị trực tiếp, không trả về một CompletionStage khác.

Ví dụ:
- Chuyển JSON thành object.
- Chuẩn hóa một chuỗi.
- Tính tổng từ kết quả truy vấn.
- Chọn một field từ response.

Không dùng thenApply để bọc một lời gọi bất đồng bộ khác rồi tạo nested future nếu mục tiêu là nối phẳng pipeline.

## 6. thenCompose: nối một stage bất đồng bộ khác

Nếu function của bước tiếp theo tự trả về CompletionStage, thenApply tạo ra một future lồng nhau:

~~~java
CompletableFuture<CompletableFuture<Customer>> nested =
    findOrder("O-42")
        .thenApply(order -> findCustomer(order.customerId()));
~~~

Kiểu kết quả là CompletableFuture chứa một CompletableFuture khác. thenCompose nối stage bên trong vào graph và làm phẳng kết quả:

~~~java
CompletableFuture<Customer> customer =
    findOrder("O-42")
        .thenCompose(order -> findCustomer(order.customerId()));
~~~

### 6.1. Quy tắc lựa chọn

| Câu hỏi | Dùng |
| --- | --- |
| Function trả về giá trị T | thenApply |
| Function trả về CompletionStage<U> | thenCompose |
| Cần chờ hai stage độc lập rồi kết hợp hai giá trị | thenCombine |
| Cần chạy action sau khi cả hai stage hoàn tất nhưng không cần giá trị | runAfterBoth |

thenCompose thường tương ứng với flatMap trong các abstraction xử lý giá trị bất đồng bộ: nó nối tiếp công việc dựa trên kết quả trước mà không tạo thêm một lớp container.

### 6.2. Tránh chặn bằng join bên trong callback

Không nên viết:

~~~java
CompletableFuture<Customer> customer =
    findOrder("O-42")
        .thenApply(order ->
            findCustomer(order.customerId()).join()
        );
~~~

Cách này chặn thread đang chạy callback để đợi một stage khác. Nếu executor có ít worker và các task cần hoàn tất cũng đang chờ worker trong cùng executor, có thể gây starvation hoặc deadlock.

Hãy dùng thenCompose để biểu diễn dependency mà không chặn thread.

## 7. thenCombine: kết hợp hai nhánh độc lập

thenCombine chờ hai stage hoàn tất bình thường, sau đó nhận cả hai kết quả để tạo một giá trị mới.

~~~java
CompletableFuture<Order> order = loadOrderAsync("O-42");
CompletableFuture<ExchangeRate> rate = loadExchangeRateAsync("USD");

CompletableFuture<ConvertedOrder> converted =
    order.thenCombine(rate, (loadedOrder, exchangeRate) ->
        convert(loadedOrder, exchangeRate)
    );
~~~

Hai nhánh order và exchange rate không phụ thuộc nhau nên có thể bắt đầu song song. Stage converted chỉ chạy khi cả hai kết quả đã sẵn sàng.

Các method cùng nhóm:
- thenAcceptBoth: nhận hai kết quả, không trả giá trị mới.
- runAfterBoth: đợi cả hai hoàn tất rồi chạy Runnable.
- thenCombineAsync: thực thi action kết hợp qua async execution facility.
- thenCombineAsync với Executor: dùng executor được chỉ định.

Nếu một trong hai stage hoàn tất exceptional, function kết hợp bình thường không được gọi và stage kết quả hoàn tất exceptional.

## 8. Ghép các nhánh theo kiểu either

Các method như applyToEither và acceptEither biểu diễn trường hợp một trong hai stage hoàn tất bình thường trước để tiếp tục xử lý.

Chúng hữu ích cho:
- Nguồn dự phòng.
- Hai dịch vụ cung cấp cùng một loại dữ liệu.
- Racing giữa hai phương án đọc cache.
- Chọn response đầu tiên đáp ứng hợp đồng.

Cần thiết kế rõ điều gì xảy ra với nhánh còn lại. Hoàn tất stage downstream không tự đảm bảo công việc upstream còn lại bị dừng. Nếu nhánh thua tốn tài nguyên, cần giữ cancellation handle và gửi yêu cầu hủy theo API của tác vụ đó.

Không dùng either để thay thế quorum hoặc majority logic. Nếu cần hai trong ba phản hồi, phải tự xây dựng bộ đếm/kết hợp có semantics phù hợp.

## 9. Callback đồng bộ và callback Async

Các method có hậu tố Async yêu cầu action chạy qua async execution facility. Các method không có hậu tố Async có thể thực thi action bởi thread hoàn tất stage nguồn hoặc thread khác gọi completion method, tùy trạng thái và implementation.

Ví dụ:

~~~java
future.thenApply(this::transform);
future.thenApplyAsync(this::transform);
future.thenApplyAsync(this::transform, cpuExecutor);
~~~

- thenApply: callback có thể chạy ngay trên thread hoàn tất future hoặc thread đang đăng ký callback nếu future đã hoàn tất.
- thenApplyAsync: callback được lên lịch bằng async facility mặc định.
- thenApplyAsync với Executor: callback được giao cho executor đã chỉ định.

Không nên dựa vào tên method để giả định callback luôn chạy trên thread riêng. Điều quan trọng là chọn execution policy phù hợp với loại công việc.

### 9.1. Chọn executor theo loại công việc

| Loại công việc | Executor/policy phù hợp |
| --- | --- |
| Biến đổi nhỏ, không blocking | Callback đồng bộ có thể phù hợp |
| Tính toán CPU-bound | Executor CPU có số worker giới hạn |
| Blocking I/O | Executor I/O riêng với giới hạn concurrency và queue |
| Công việc cần cô lập tenant | Executor hoặc scheduler theo phạm vi |
| Công việc có deadline | Executor kết hợp timeout và cancellation |

Không dùng common pool làm nơi mặc định cho mọi tác vụ blocking. Một tác vụ chờ database lâu có thể chiếm worker cần thiết cho callback khác.

### 9.2. Callback đồng bộ phải ngắn

Nếu callback không có hậu tố Async làm công việc nặng, thread hoàn tất stage nguồn có thể bị giữ lâu. Điều này làm chậm các dependent stage khác hoặc thread đang phục vụ một request.

Hãy chuyển công việc nặng sang executor phù hợp bằng method Async, và giữ callback đồng bộ cho phép biến đổi ngắn, thuần và ít tài nguyên.

## 10. Xử lý exception trong CompletionStage

Exception là một phần của hợp đồng completion. Một pipeline tốt xác định rõ lỗi được truyền tiếp, được chuyển thành giá trị fallback hay được quan sát để ghi log.

### 10.1. exceptionally: chuyển lỗi thành giá trị dự phòng

~~~java
CompletableFuture<Profile> profile =
    loadProfileAsync(userId)
        .exceptionally(error -> Profile.guest());
~~~

exceptionally được gọi khi stage nguồn hoàn tất exceptional và có thể chuyển lỗi thành một giá trị bình thường. Khi đó downstream nhận Profile.guest() như kết quả thành công.

Không nên dùng fallback chung cho mọi lỗi nếu một số lỗi như authentication, validation hoặc data corruption cần được truyền lên caller.

### 10.2. handle: xử lý cả success và failure

~~~java
CompletableFuture<ApiResult> result =
    loadProfileAsync(userId)
        .handle((value, error) -> {
            if (error != null) {
                return ApiResult.failed(unwrap(error));
            }
            return ApiResult.success(value);
        });
~~~

handle luôn được gọi khi stage nguồn hoàn tất, bất kể thành công hay thất bại. Nó nhận cả giá trị và lỗi, sau đó tạo kết quả mới.

Dùng handle khi muốn chuẩn hóa hai nhánh thành một kiểu kết quả chung.

### 10.3. whenComplete: quan sát completion

~~~java
CompletableFuture<Profile> profile =
    loadProfileAsync(userId)
        .whenComplete((value, error) -> {
            if (error != null) {
                logFailure(error);
            } else {
                recordSuccess(value);
            }
        });
~~~

whenComplete phù hợp với logging, metrics hoặc audit quan sát kết quả. Nó không được thiết kế để chuyển lỗi thành fallback; stage phụ thuộc thường giữ outcome của stage nguồn. Nếu callback itself ném exception, stage phụ thuộc cũng có thể trở thành exceptional theo quy tắc của API.

Không dùng whenComplete để thực hiện recovery mà caller cần dựa vào. Dùng exceptionally hoặc handle cho mục tiêu đó.

### 10.4. exceptionallyCompose: recovery bằng một stage khác

Khi fallback cũng là công việc bất đồng bộ:

~~~java
CompletableFuture<Profile> profile =
    loadProfileAsync(userId)
        .exceptionallyCompose(error ->
            loadProfileFromBackupAsync(userId)
        );
~~~

exceptionallyCompose có từ Java 12. Nó cho phép nối một stage recovery khác và tránh tạo future lồng nhau.

### 10.5. Unwrap CompletionException và ExecutionException

Lỗi từ stage có thể được bọc trong CompletionException khi dùng join hoặc trong ExecutionException khi dùng get. Khi cần phân loại nguyên nhân, có thể đi theo cause chain:

~~~java
static Throwable unwrap(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
~~~

Không nên loại bỏ mọi wrapper một cách mù quáng nếu wrapper có ý nghĩa về boundary hoặc policy. Giữ exception gốc trong log và giữ context của stage gây lỗi.

## 11. get, join và cách chờ kết quả

Cả get và join đều chờ stage hoàn tất, vì vậy chúng là điểm blocking nếu kết quả chưa sẵn sàng.

| Method | Hành vi |
| --- | --- |
| get() | Ném InterruptedException và ExecutionException |
| get(timeout, unit) | Có giới hạn thời gian chờ, ném TimeoutException |
| join() | Ném CompletionException khi hoàn tất exceptional |
| getNow(valueIfAbsent) | Trả kết quả nếu đã hoàn tất bình thường, nếu chưa thì trả giá trị dự phòng |

Trong một pipeline bất đồng bộ, ưu tiên nối stage thay vì gọi get hoặc join ở giữa graph. Chỉ chặn ở boundary thật sự cần kết quả đồng bộ, chẳng hạn main method của ví dụ nhỏ hoặc adapter cho API đồng bộ.

### 11.1. Không dùng join để che giấu dependency

Nếu B cần kết quả A, hãy viết A.thenCompose(...) hoặc A.thenApply(...). Gọi B.join() từ callback khác khiến quan hệ phụ thuộc bị ẩn trong blocking code và làm runtime khó lập lịch hiệu quả.

## 12. allOf và anyOf

### 12.1. allOf: chờ tất cả stage

allOf tạo một CompletableFuture<Void> hoàn tất khi tất cả future đầu vào hoàn tất. Nếu một hoặc nhiều future hoàn tất exceptional, stage tổng hợp cũng hoàn tất exceptional sau khi các future thành phần đã hoàn tất.

allOf không tự tạo danh sách kết quả có kiểu. Sau khi barrier hoàn tất bình thường, đọc kết quả từng future:

~~~java
CompletableFuture<User> user = loadUserAsync("U-1");
CompletableFuture<List<Order>> orders = loadOrdersAsync("U-1");
CompletableFuture<Preferences> preferences = loadPreferencesAsync("U-1");

CompletableFuture<UserDashboard> dashboard =
    CompletableFuture.allOf(user, orders, preferences)
        .thenApply(ignored ->
            new UserDashboard(
                user.join(),
                orders.join(),
                preferences.join()
            )
        );
~~~

Các join bên trong thenApply không block trong trường hợp này vì allOf đã xác nhận tất cả stage hoàn tất bình thường. Nếu allOf hoàn tất exceptional, thenApply không chạy.

### 12.2. anyOf: lấy stage hoàn tất đầu tiên

anyOf hoàn tất khi một trong các stage đầu vào hoàn tất và kết quả có kiểu Object. Stage đầu tiên có thể hoàn tất bình thường hoặc exceptional.

~~~java
CompletableFuture<Object> first =
    CompletableFuture.anyOf(
        readFromRegionA(),
        readFromRegionB()
    );
~~~

Nếu cần kiểu cụ thể, chuyển đổi hoặc kiểm tra kiểu ở stage tiếp theo. Nếu muốn response đầu tiên thành công và bỏ qua lỗi từ replica khác, cần xây policy rõ ràng; anyOf đơn thuần không tự bỏ qua completion exceptional để đợi một kết quả thành công khác.

### 12.3. allOf không phải transaction

allOf chỉ phối hợp completion của các future. Nó không:
- Rollback side effect nếu một nhánh lỗi.
- Hủy các nhánh còn lại ngay khi một nhánh lỗi.
- Đảm bảo kết quả của các nhánh thuộc cùng một snapshot dữ liệu.
- Commit nhiều database như một giao dịch phân tán.

Nếu các nhánh ghi dữ liệu, cần transaction, idempotency hoặc saga/compensation ở tầng nghiệp vụ.

## 13. Cancellation và giới hạn của nó

CompletableFuture hỗ trợ cancel, nhưng cancellation không đồng nghĩa computation nền chắc chắn dừng.

Với CompletableFuture, cancel(boolean mayInterruptIfRunning) hoàn tất future theo trạng thái cancellation. Tham số mayInterruptIfRunning không được dùng để điều khiển computation đang chạy trong implementation này; do đó cancel(true) không bảo đảm supplier chạy trong executor bị interrupt.

~~~java
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(() -> callRemoteService());

future.cancel(true);
~~~

Future có thể báo cancelled trong khi callRemoteService vẫn đang chạy.

### 13.1. Cancellation không tự lan truyền toàn graph

Hủy một dependent stage không nhất thiết hủy stage nguồn, sibling hoặc tác vụ I/O bên ngoài. Cancellation propagation phải được thiết kế riêng.

Một coordinator có thể giữ:
- Future handle của task thực thi.
- Cancellation token.
- Handle của HTTP request hoặc database operation.
- Danh sách child stage thuộc cùng scope.

Khi nhận cancellation, coordinator phát tín hiệu tới đúng child và chờ cleanup theo deadline.

### 13.2. Hợp tác dừng task

Nếu tác vụ chạy trong ExecutorService và cần interrupt, hãy giữ Future từ submit hoặc FutureTask, thay vì chỉ giữ CompletableFuture bọc kết quả. Task cũng cần kiểm tra interruption hoặc cancellation token tại điểm an toàn.

Không nên giả định cancel một stage tổng hợp sẽ tự dừng mọi request đã khởi chạy.

## 14. Timeout và fallback

Java 9 bổ sung các method timeout cho CompletableFuture:

- orTimeout: nếu chưa hoàn tất trước thời hạn, future hoàn tất exceptional bằng TimeoutException.
- completeOnTimeout: nếu chưa hoàn tất trước thời hạn, future hoàn tất bình thường bằng giá trị dự phòng.
- delayedExecutor: tạo Executor trì hoãn việc thực thi task.

Ví dụ:

~~~java
CompletableFuture<Response> response =
    callServiceAsync()
        .orTimeout(2, TimeUnit.SECONDS)
        .exceptionally(error -> Response.unavailable());
~~~

Timeout giới hạn thời gian chờ kết quả của future. Nó không bảo đảm lời gọi mạng bên dưới đã bị hủy. Nếu cần dừng request thật, phải gọi cancellation API của HTTP client hoặc task owner.

### 14.1. Timeout và fallback có ý nghĩa khác nhau

Dùng orTimeout khi quá thời hạn được xem là lỗi của stage. Dùng completeOnTimeout khi giá trị mặc định là một kết quả hợp lệ theo contract. Không biến timeout thành success giả nếu downstream cần biết dữ liệu không có thật.

### 14.2. Deadline xuyên suốt graph

Nếu mỗi stage tự đặt timeout 5 giây, graph có 6 stage nối tiếp có thể kéo dài gần 30 giây. Với request end-to-end, nên truyền một deadline tuyệt đối hoặc remaining budget qua các stage để tổng thời gian được kiểm soát.

## 15. CompletionStage API và quyền sở hữu CompletableFuture

Khi xây thư viện, không phải lúc nào cũng nên trả CompletableFuture cho caller. Caller có thể gọi complete, completeExceptionally hoặc cancel trên object đó, làm ảnh hưởng tới cách implementation quản lý kết quả.

CompletionStage cho phép công bố hợp đồng composition mà không công khai toàn bộ quyền điều khiển của CompletableFuture.

### 15.1. Trả về CompletionStage

~~~java
public CompletionStage<User> findUser(String id) {
    return internalLookup(id).thenApply(this::toUser);
}
~~~

Caller có thể nối thenApply, thenCompose hoặc thenCombine mà không cần biết implementation nội bộ.

### 15.2. minimalCompletionStage

CompletableFuture.minimalCompletionStage() trả về một stage view tối giản, chỉ công khai các thao tác thuộc CompletionStage. Nó hữu ích khi muốn giữ quyền sở hữu completion ở bên trong implementation.

### 15.3. copy

CompletableFuture.copy() tạo một future phụ thuộc vào kết quả của future gốc. Caller có thể hoàn tất hoặc hủy bản copy mà không trực tiếp thay đổi trạng thái của future gốc.

copy không phải deep copy của giá trị. Nếu giá trị là object mutable, hai bên vẫn có thể tham chiếu cùng object đó.

### 15.4. toCompletableFuture

CompletionStage.toCompletableFuture() cung cấp một CompletableFuture tương ứng để tích hợp với API yêu cầu kiểu này. Với một stage do thư viện khác cung cấp, không nên giả định object trả về chính là future nội bộ ban đầu hoặc có cùng quyền điều khiển; tuân theo contract của implementation.

## 16. Các method hoàn tất tường minh

CompletableFuture có thể được hoàn tất từ callback hoặc một thành phần điều phối:

- complete(value): hoàn tất bình thường nếu chưa hoàn tất.
- completeExceptionally(error): hoàn tất exceptional.
- completeAsync(supplier): yêu cầu tính giá trị bằng async facility.
- orTimeout và completeOnTimeout: thiết lập kết quả khi deadline đến.

Các method obtrudeValue và obtrudeException có thể ghi đè outcome quan sát được của future ngay cả sau khi đã hoàn tất. Đây là công cụ đặc biệt để can thiệp trạng thái; dùng tùy tiện có thể khiến các caller đã quan sát kết quả trước đó và caller quan sát sau đó thấy outcome khác nhau. Tránh dùng trong luồng nghiệp vụ thông thường.

## 17. Java 17: xây dựng pipeline bất đồng bộ có kiểu

Ví dụ sau mô hình hóa quy trình tạo báo giá đơn hàng:
- Đọc đơn hàng.
- Tải thông tin khách hàng, sau đó tải bảng giá theo hạng khách hàng.
- Tính báo giá sau khi đã có đơn hàng, khách hàng và bảng giá.
- Ghi báo giá.
- Chuẩn hóa kết quả thành kiểu QuoteResult tại boundary của API.
- Dùng executor riêng cho I/O và đóng executor ở boundary của ứng dụng.

~~~java
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class QuotePipeline {
    record Order(String id, String customerId, BigDecimal subtotal) {}
    record Customer(String id, String tier) {}
    record PricePolicy(BigDecimal discountRate, BigDecimal taxRate) {}
    record Quote(String orderId, String customerId, BigDecimal total) {}
    record QuoteResult(Quote quote, String error) {
        static QuoteResult success(Quote quote) {
            return new QuoteResult(quote, null);
        }

        static QuoteResult failure(Throwable error) {
            return new QuoteResult(null, error.getMessage());
        }
    }

    private final ExecutorService ioExecutor =
        Executors.newFixedThreadPool(8);

    CompletionStage<Order> loadOrder(String orderId) {
        return CompletableFuture.supplyAsync(
            () -> repositoryLoadOrder(orderId),
            ioExecutor
        );
    }

    CompletionStage<Customer> loadCustomer(String customerId) {
        return CompletableFuture.supplyAsync(
            () -> repositoryLoadCustomer(customerId),
            ioExecutor
        );
    }

    CompletionStage<PricePolicy> loadPolicy(Customer customer) {
        return CompletableFuture.supplyAsync(
            () -> repositoryLoadPolicy(customer.tier()),
            ioExecutor
        );
    }

    CompletionStage<Quote> calculate(
            Order order,
            Customer customer,
            PricePolicy policy) {
        BigDecimal discounted =
            order.subtotal().multiply(
                BigDecimal.ONE.subtract(policy.discountRate())
            );

        BigDecimal total =
            discounted.multiply(
                BigDecimal.ONE.add(policy.taxRate())
            );

        return CompletableFuture.completedFuture(
            new Quote(order.id(), customer.id(), total)
        );
    }

    CompletionStage<Quote> saveQuote(Quote quote) {
        return CompletableFuture.supplyAsync(() -> {
            repositorySaveQuote(quote);
            return quote;
        }, ioExecutor);
    }

    CompletionStage<Quote> createQuote(String orderId) {
        return loadOrder(orderId)
            .thenCompose(order ->
                loadCustomer(order.customerId())
                    .thenCompose(customer ->
                        loadPolicy(customer)
                            .thenCompose(policy ->
                                calculate(order, customer, policy)
                            )
                    )
            )
            .thenCompose(this::saveQuote);
    }

    CompletionStage<QuoteResult> createQuoteResult(String orderId) {
        return createQuote(orderId)
            .handle((quote, error) -> {
                if (error != null) {
                    return QuoteResult.failure(unwrap(error));
                }
                return QuoteResult.success(quote);
            });
    }

    static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while ((current instanceof CompletionException
                || current instanceof java.util.concurrent.ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }

    void close() throws InterruptedException {
        ioExecutor.shutdown();
        try {
            if (!ioExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                ioExecutor.shutdownNow();
                if (!ioExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("I/O workers did not stop");
                }
            }
        } catch (InterruptedException interrupted) {
            ioExecutor.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    // Repository methods are placeholders for the application's adapters.
    private Order repositoryLoadOrder(String id) {
        throw new UnsupportedOperationException("Provide repository adapter");
    }

    private Customer repositoryLoadCustomer(String id) {
        throw new UnsupportedOperationException("Provide repository adapter");
    }

    private PricePolicy repositoryLoadPolicy(String tier) {
        throw new UnsupportedOperationException("Provide repository adapter");
    }

    private void repositorySaveQuote(Quote quote) {
        throw new UnsupportedOperationException("Provide repository adapter");
    }
}
~~~

Ví dụ tập trung vào kiểu dữ liệu và quan hệ phụ thuộc. Các repository method là adapter cần được triển khai trong ứng dụng thực tế. Với production, executor nên có queue/concurrency limit, metric, timeout cho từng lời gọi I/O và cancellation handle của client.

### 17.1. Chỗ nào song song, chỗ nào tuần tự?

Trong pipeline trên, customer và price policy phụ thuộc lẫn nhau: policy cần tier của customer. Nếu có một bảng giá độc lập với customer, có thể khởi chạy hai nhánh cùng lúc rồi dùng thenCombine.

Việc chọn thenCompose hay thenCombine phản ánh dependency thật của dữ liệu. Không nên ép mọi bước thành parallel nếu đầu vào của bước sau chưa sẵn sàng.

## 18. Kiểm thử và quan sát stage graph

Một pipeline bất đồng bộ cần kiểm thử cả kết quả lẫn cách nó hoàn tất.

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Stage nguồn hoàn tất bình thường | Dependent action nhận đúng giá trị |
| Stage nguồn lỗi | thenApply không chạy và lỗi được truyền tiếp |
| exceptionally | Lỗi được chuyển thành fallback đúng policy |
| handle | Xử lý được cả success và failure |
| thenCompose | Không tạo nested future |
| thenCombine | Chờ cả hai nhánh bình thường |
| allOf | Chỉ chạy continuation sau khi tất cả hoàn tất |
| anyOf | Nhận outcome của stage hoàn tất đầu tiên |
| cancel | Kiểm tra task thực tế có dừng hay chỉ future đổi trạng thái |
| timeout | Phân biệt timeout của stage và cancellation của I/O |
| executor từ chối task | Lỗi được truyền tới stage/caller |
| shutdown | Không còn worker hoặc resource bị bỏ quên |

### 18.1. Tránh test dựa trên sleep

Dùng CompletableFuture hoàn tất thủ công, CountDownLatch hoặc test executor để kiểm soát thứ tự sự kiện. Điều này giúp kiểm tra race và dependency mà không phụ thuộc thời gian máy.

Ví dụ:
- Tạo hai future chưa hoàn tất.
- Nối thenCombine.
- Hoàn tất future A và xác nhận kết quả chưa có.
- Hoàn tất future B rồi xác nhận kết quả kết hợp.
- Hoàn tất một future exceptional và xác nhận policy lỗi.

### 18.2. Metrics nên có

- Số stage đang chạy và số stage đã hoàn tất.
- Completion latency theo operation.
- Exceptional completion count theo loại lỗi.
- Timeout và cancellation request count.
- Executor queue depth và active worker count.
- Task bị từ chối do quá tải.
- Thời gian chờ giữa các dependency.
- Số stage bị block hoặc callback chạy quá lâu.

Không log toàn bộ payload nhạy cảm. Gắn correlation ID, operation name và stage name để theo dõi graph xuyên suốt.

## 19. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Future lồng nhiều tầng | Dùng thenApply cho function trả CompletionStage | Dùng thenCompose |
| Worker bị block | Gọi join/get giữa pipeline | Nối stage bằng combinator |
| Callback chạy sai thread kỳ vọng | Dùng method không Async và giả định thread riêng | Chọn Async cùng Executor rõ ràng |
| Common pool bị nghẽn | Chạy blocking I/O trên common pool | Tách executor I/O có giới hạn |
| Lỗi bị che thành success | exceptionally trả fallback cho mọi exception | Phân loại lỗi trước khi fallback |
| Không quan sát được lỗi | Chỉ gọi whenComplete để log nhưng không truyền trạng thái nghiệp vụ | Dùng handle/exceptionally khi cần recovery |
| allOf bị hiểu là transaction | Nhầm barrier completion với atomic commit | Transaction hoặc compensation |
| anyOf trả lỗi sớm | Stage đầu tiên hoàn tất exceptional | Xây policy first-success nếu đó là yêu cầu |
| Cancel nhưng request vẫn chạy | CompletableFuture.cancel không dừng supplier hoặc I/O | Gọi cancellation API của task owner |
| Timeout nhưng tài nguyên vẫn bận | Timeout chỉ đổi outcome stage | Hủy request thật và cleanup |
| Deadlock/starvation | Callback chặn worker cần cho stage phụ thuộc | Tránh blocking và phân tách executor |
| Caller can thiệp future nội bộ | Trả CompletableFuture có quyền complete cho caller | Công bố CompletionStage/minimal stage/copy |

## 20. Bài tập thực hành

Một dịch vụ đặt hàng cần:
- Đọc Order từ database.
- Tải Customer profile.
- Tải inventory availability.
- Tính giá cuối sau khi có customer và inventory.
- Ghi reservation.
- Trả kết quả cho API trong tối đa 3 giây.

Yêu cầu:

1. Vẽ stage graph thể hiện các dependency.
2. Chọn bước nào dùng thenApply và bước nào dùng thenCompose.
3. Nếu Customer và Inventory độc lập sau khi có Order, dùng thenCombine để ghép kết quả như thế nào?
4. Nếu reservation cần gọi một API bất đồng bộ khác, vì sao nên dùng thenCompose?
5. Thiết kế executor riêng cho database/network I/O và CPU calculation.
6. Xử lý lỗi khi inventory không có hàng; phân biệt lỗi nghiệp vụ và lỗi hạ tầng.
7. Dùng allOf hoặc thenCombine để chờ các nhánh cần thiết; giải thích khác biệt.
8. Nếu Customer service timeout, xác định fallback nào hợp lệ và fallback nào làm sai nghiệp vụ.
9. Nếu API client hủy request, thiết kế cancellation propagation tới các request con.
10. Nếu hết deadline 3 giây, giải thích vì sao orTimeout chưa chắc đã dừng lời gọi I/O.
11. Thiết kế test xác nhận thenCombine chỉ chạy khi cả hai nhánh hoàn tất.
12. Đề xuất metrics để phát hiện common pool hoặc executor bị nghẽn.

### Gợi ý đối chiếu

- Load Order là stage đầu. Sau khi có Order, có thể khởi chạy Customer và Inventory song song.
- thenCombine phù hợp để kết hợp hai kết quả độc lập; thenCompose phù hợp khi function tạo stage mới.
- Reservation là I/O bất đồng bộ nên nối bằng thenCompose và executor/client có cancellation riêng.
- Inventory thiếu hàng là kết quả nghiệp vụ có thể biểu diễn rõ; database/network timeout là lỗi hạ tầng.
- allOf là barrier cho nhiều stage và trả Void; thenCombine kết hợp trực tiếp hai kết quả có kiểu.
- Timeout cần đi kèm cancellation API của HTTP/database client nếu muốn dừng request.
- API cancellation cần correlation/cancellation scope để gửi tín hiệu tới các child request và chờ cleanup.
- Kiểm thử bằng future hoàn tất thủ công, không dựa vào sleep.
- Theo dõi queue depth, active workers, latency, timeout, rejection và exceptional completion.

## 21. Ghi nhớ

- Future đại diện kết quả tương lai; CompletionStage mô tả dependency; CompletableFuture triển khai cả hai cùng khả năng điều khiển completion.
- Một stage có thể hoàn tất bình thường, exceptional hoặc cancelled.
- thenApply biến đổi giá trị; thenCompose nối stage bất đồng bộ; thenCombine ghép hai nhánh độc lập.
- Method không Async có thể chạy callback trên thread hoàn tất stage; Async dùng executor mặc định hoặc executor được chỉ định.
- Callback nên ngắn; tách CPU work và blocking I/O theo executor phù hợp.
- exceptionally chuyển lỗi thành fallback; handle xử lý cả success/failure; whenComplete quan sát outcome; exceptionallyCompose nối stage recovery.
- allOf là barrier completion, không phải transaction; anyOf nhận outcome của stage đầu tiên hoàn tất.
- get/join là điểm blocking; ưu tiên composition trong pipeline.
- cancel trên CompletableFuture không bảo đảm computation hoặc I/O bên dưới dừng.
- orTimeout/completeOnTimeout thay đổi outcome của future; cần cancellation API để dừng request thật.
- CompletionStage/minimalCompletionStage giúp công bố API với quyền điều khiển phù hợp.
- Deadline, executor, cancellation scope, cleanup và metrics là một phần của thiết kế bất đồng bộ.

Khi thiết kế một pipeline CompletableFuture, hãy xác định **stage nào tạo dữ liệu, stage nào phụ thuộc stage khác, callback chạy trên executor nào, lỗi được xử lý ở đâu và ai sở hữu quyền hủy công việc**. Khi các hợp đồng đó rõ ràng, đồ thị bất đồng bộ dễ kiểm thử, mở rộng và vận hành hơn.
