# Truyền lỗi qua đồ thị bằng exceptionally, handle và whenComplete

## 1. Vì sao cần thiết kế đường đi của lỗi?

Trong **DATAFLOW_PROGRAMMING**, một pipeline bất đồng bộ thường gồm nhiều stage nối với nhau bằng dependency graph. Một stage có thể đọc dữ liệu, xác thực, gọi dịch vụ ngoài, ghi database hoặc tạo kết quả tổng hợp. Khi một stage thất bại, các stage phụ thuộc phải biết lỗi đó để dừng, chuyển sang nhánh dự phòng hoặc trả kết quả có trạng thái rõ ràng.

Với Java **CompletableFuture**, lỗi không được truyền bằng cách ném exception trực tiếp qua các thread như trong một lời gọi đồng bộ. Thay vào đó, một future có thể hoàn tất bình thường hoặc hoàn tất exceptional. Các stage phụ thuộc quan sát trạng thái đó và quyết định tiếp tục, phục hồi hay giữ lỗi.

Ba phương thức thường gặp có vai trò khác nhau:

- **exceptionally:** xử lý completion exceptional và có thể thay lỗi bằng một giá trị fallback cùng kiểu.
- **handle:** nhận cả kết quả lẫn lỗi, rồi tạo ra một kết quả mới; phù hợp khi cần chuyển cả hai trường hợp thành một kiểu outcome thống nhất.
- **whenComplete:** quan sát kết quả hoặc lỗi để log, đo metric hay audit; thường dùng khi muốn giữ nguyên outcome ban đầu.

Chọn sai phương thức có thể làm lỗi bị nuốt, fallback che mất dữ liệu sai, hoặc lỗi trong callback giám sát vô tình làm stage phía sau thất bại.

```mermaid
flowchart TD
    A["supplyAsync / source"] --> B["thenApply: validate"]
    B --> C["thenCompose: async lookup"]
    C --> D["thenApply: transform"]
    D --> E{"Completion"}
    E -->|Normal| F["Value"]
    E -->|Exceptional| G["exceptionally: fallback"]
    E -->|Either| H["handle: map outcome"]
    E -->|Either| I["whenComplete: observe"]
```

Bài học thuộc chương **CompletableFuture** của module **DATAFLOW_PROGRAMMING**. Module học mô hình dataflow, thiết kế pipeline, quan hệ phụ thuộc, lập lịch, backpressure và cách hiện thực bất đồng bộ bằng CompletableFuture hoặc Reactive Streams. Bài này tập trung vào cách truyền, quan sát và phục hồi lỗi trong đồ thị CompletableFuture.

Sau bài học, bạn có thể:

- Giải thích trạng thái normal và exceptional completion của CompletableFuture.
- Nhận diện các nguyên nhân làm stage hoàn tất exceptional.
- Phân biệt chính xác semantics của exceptionally, handle và whenComplete.
- Chọn vị trí phục hồi lỗi để không che giấu lỗi hệ thống hoặc lỗi dữ liệu.
- Hiểu cách lỗi lan qua thenApply, thenCompose, allOf và anyOf.
- Bóc tách CompletionException/ExecutionException mà vẫn giữ nguyên cause.
- Xử lý lỗi trong callback async, cancellation và executor rejection.
- Viết và kiểm thử pipeline có fallback, outcome và observability bằng Java 17.

## 2. Mô hình hoàn tất của CompletableFuture

Một CompletableFuture chỉ có một kết quả cuối cùng. Kết quả đó có thể là:

1. **Normal completion:** hoàn tất với một giá trị, hoặc với null nếu kiểu kết quả cho phép.
2. **Exceptional completion:** hoàn tất với một lỗi.
3. **Cancellation:** một dạng exceptional completion được đánh dấu cancelled.

Khi future đã hoàn tất, nó không chuyển lại trạng thái pending để chạy lại stage. Nếu cần thử lại, chương trình phải tạo một computation/stage mới hoặc gọi lại một hàm tạo future mới.

### 2.1. Các nguồn lỗi thường gặp

Một stage có thể thất bại khi:

- supplier của supplyAsync ném exception;
- function trong thenApply/thenCompose/thenAccept ném exception;
- future được trả về từ thenCompose hoàn tất exceptional;
- code gọi completeExceptionally;
- một stage upstream bị cancel;
- executor từ chối tác vụ async;
- timeout hoặc client I/O hoàn tất future bằng exception.

Ví dụ:

```java
CompletableFuture<Integer> result =
        CompletableFuture.supplyAsync(() -> {
            throw new IllegalStateException("source failed");
        });

System.out.println(result.isCompletedExceptionally()); // true
```

Exception phát sinh bên trong supplier được lưu vào trạng thái future. Nó không nhất thiết được ném ngay tại dòng gọi supplyAsync.

### 2.2. Lỗi lan qua dependency

Nếu một stage upstream hoàn tất exceptional, các stage phụ thuộc thông thường như thenApply, thenAccept hoặc thenCompose sẽ không chạy function xử lý giá trị của chúng. Stage phụ thuộc cũng hoàn tất exceptional với nguyên nhân được truyền tiếp.

```java
CompletableFuture<String> source =
        CompletableFuture.failedFuture(
                new IllegalArgumentException("invalid input"));

CompletableFuture<Integer> length =
        source.thenApply(String::length);

System.out.println(length.isCompletedExceptionally()); // true
```

Lỗi có thể đi theo nhiều nhánh từ cùng một future. Một nhánh có thể phục hồi bằng fallback, trong khi nhánh khác vẫn giữ lỗi. Việc gắn handler vào một nhánh không tự sửa trạng thái của future gốc hoặc các nhánh khác.

## 3. Exception được bọc như thế nào?

Khi computation bất đồng bộ ném exception, CompletableFuture thường lưu lỗi trong trạng thái exceptional. Khi quan sát kết quả:

- join() ném CompletionException nếu future thất bại;
- get() ném ExecutionException nếu future thất bại;
- cancellation có thể được biểu diễn bằng CancellationException;
- CompletionException/ExecutionException thường bọc lỗi gốc trong getCause().

Ví dụ:

```java
CompletableFuture<String> failed =
        CompletableFuture.supplyAsync(() -> {
            throw new IllegalStateException("database unavailable");
        });

try {
    failed.join();
} catch (CompletionException wrapper) {
    Throwable rootCause = wrapper.getCause();
    System.out.println(rootCause.getMessage());
}
```

Không nên chỉ log wrapper rồi bỏ qua cause. Log stage, correlation ID và loại lỗi gốc để biết lỗi xuất phát từ validation, database, network hay code ứng dụng.

### 3.1. Không giả định mọi lỗi đều có cùng số lớp wrapper

Một lỗi có thể đã là CompletionException trước khi đi vào một stage khác. Khi viết helper unwrap, hãy bóc các wrapper đã biết một cách có điều kiện, không duyệt cause chain vô hạn hoặc xóa mất một exception có ý nghĩa nghiệp vụ.

```java
static Throwable unwrapCompletion(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

Helper này chỉ bóc CompletionException và ExecutionException. Nó không tự bóc mọi RuntimeException và không thay đổi exception gốc.

### 3.2. Giữ lại context khi chuyển lỗi

Nếu cần thêm thông tin stage, hãy bọc cause trong một exception có ý nghĩa và giữ cause gốc:

```java
throw new CompletionException(
        new OrderEnrichmentException(
                "enrich failed for order " + orderId,
                originalFailure));
```

Không tạo một IllegalStateException mới chỉ chứa message của lỗi cũ; cách đó làm mất stack trace và kiểu lỗi gốc.

## 4. exceptionally: phục hồi bằng giá trị thay thế

exceptionally được gọi khi future trước đó hoàn tất exceptional. Handler nhận Throwable và trả về một giá trị cùng kiểu với future gốc:

```java
CompletableFuture<UserProfile> profile =
        loadProfile(userId)
                .exceptionally(error -> cachedProfile(userId));
```

Nếu loadProfile thành công, exceptionally không chạy và giá trị gốc được chuyển tiếp. Nếu loadProfile thất bại, handler chạy và giá trị trả về trở thành kết quả bình thường của stage mới.

### 4.1. Chữ ký và semantics

```java
CompletableFuture<T> exceptionally(
        Function<Throwable, ? extends T> fn)
```

- Chỉ chạy handler khi stage trước exceptional.
- Handler trả về T để phục hồi thành normal completion.
- Nếu handler ném exception, stage mới vẫn exceptional.
- Future gốc không bị thay đổi; exceptionally tạo dependent stage mới.
- Trong Java 17, exceptionally là biến thể xử lý đồng bộ theo cơ chế thực thi completion của CompletableFuture; không có tham số Executor.

### 4.2. Chỉ fallback khi lỗi phù hợp

Không nên trả một giá trị mặc định cho mọi Throwable. Ví dụ không được biến lỗi database thành danh sách rỗng nếu danh sách rỗng có nghĩa là “không có bản ghi”. Điều đó làm người gọi không phân biệt được dữ liệu thực sự rỗng với dữ liệu không đọc được.

```java
CompletableFuture<List<Order>> orders =
        loadOrders(customerId)
                .exceptionally(error -> {
                    Throwable cause = unwrapCompletion(error);
                    if (cause instanceof CatalogUnavailableException) {
                        return cachedOrders(customerId);
                    }
                    throw new CompletionException(cause);
                });
```

Ví dụ chỉ dùng cache khi dependency có lỗi tạm thời thuộc loại được cho phép. Validation failure, authorization failure hoặc lỗi invariant vẫn được giữ lại.

### 4.3. Fallback có thể mang ý nghĩa khác dữ liệu thật

Nếu fallback là stale cache, kết quả nên thể hiện rõ trạng thái stale hoặc timestamp của dữ liệu. Nếu fallback là empty list, cần chắc chắn empty list có nghĩa nghiệp vụ phù hợp. Có thể dùng kiểu kết quả như Result, Either hoặc một record có status thay vì giả vờ fallback là kết quả thật.

### 4.4. exceptionally không dùng để quan sát thành công

Nếu cần chạy logic cho cả thành công và thất bại, exceptionally không phù hợp vì nó chỉ chạy ở nhánh lỗi. Dùng handle nếu cần chuyển đổi cả hai kết quả, hoặc whenComplete nếu chỉ cần quan sát.

## 5. handle: chuyển đổi cả kết quả và lỗi

handle nhận hai tham số: giá trị nếu thành công và Throwable nếu thất bại. Nó luôn chạy khi stage trước hoàn tất, rồi tạo ra một stage có kiểu kết quả mới:

```java
CompletableFuture<ApiOutcome> outcome =
        callApi()
                .handle((value, error) -> {
                    if (error != null) {
                        return ApiOutcome.failure(
                                unwrapCompletion(error));
                    }
                    return ApiOutcome.success(value);
                });
```

Ở đây, lỗi được chuyển thành một giá trị ApiOutcome.failure. Vì handler trả về bình thường, stage mới hoàn tất bình thường với outcome, dù stage gốc thất bại.

### 5.1. Chữ ký và semantics

```java
CompletableFuture<U> handle(
        BiFunction<? super T, Throwable, ? extends U> fn)
```

- Handler chạy khi upstream hoàn tất bình thường hoặc exceptional.
- Khi thành công, error là null và value chứa kết quả.
- Khi thất bại, value thường là null và error chứa nguyên nhân exceptional.
- Handler có thể trả về kiểu U khác kiểu T.
- Handler ném exception thì stage mới hoàn tất exceptional.
- Handler trả null thì stage mới hoàn tất bình thường với null.

### 5.2. handle phù hợp cho outcome thống nhất

Các trường hợp thường dùng:

- chuyển kết quả thành Success/Failure;
- biến lỗi dependency thành trạng thái hiển thị;
- đo kết quả theo một record outcome;
- gom các kết quả độc lập, trong đó mỗi kết quả có thể thành công hoặc thất bại;
- chuyển API exception-based thành một mô hình kết quả tường minh.

### 5.3. Đừng vô tình nuốt lỗi

Đoạn sau luôn hoàn tất bình thường với chuỗi "done", kể cả khi upstream thất bại:

```java
CompletableFuture<String> hiddenFailure =
        loadData().handle((value, error) -> "done");
```

Nếu caller cần biết lỗi để retry, cảnh báo hoặc rollback, cách này làm mất tín hiệu quan trọng. Khi chỉ muốn quan sát lỗi, dùng whenComplete. Khi muốn phục hồi, hãy tạo fallback có semantics rõ ràng.

## 6. whenComplete: quan sát nhưng giữ outcome

whenComplete nhận kết quả và lỗi qua một BiConsumer. Nó phù hợp cho logging, metrics, tracing hoặc audit khi cần biết stage đã hoàn tất ra sao nhưng không muốn thay đổi giá trị nghiệp vụ.

```java
CompletableFuture<Report> report =
        buildReport()
                .whenComplete((value, error) -> {
                    if (error == null) {
                        metrics.recordSuccess();
                    } else {
                        metrics.recordFailure(
                                unwrapCompletion(error));
                    }
                });
```

Nếu callback whenComplete chạy bình thường:

- upstream thành công: stage mới giữ nguyên giá trị thành công;
- upstream thất bại: stage mới giữ nguyên trạng thái exceptional.

### 6.1. Chữ ký và semantics

```java
CompletableFuture<T> whenComplete(
        BiConsumer<? super T, ? super Throwable> action)
```

- Action chạy cho cả normal và exceptional completion.
- Action không tạo giá trị thay thế; stage mới giữ kiểu T.
- Nếu action hoàn tất bình thường, outcome upstream được giữ nguyên.
- Nếu upstream thành công nhưng action ném exception, stage mới thất bại bằng exception từ action.
- Nếu upstream đã thất bại và action cũng ném exception, lỗi upstream vẫn là lỗi được dùng để hoàn tất stage mới theo contract của CompletableFuture.

### 6.2. Callback quan sát phải tránh ném lỗi

Logging hoặc metrics đôi khi cũng có thể thất bại, ví dụ exporter bị đóng hoặc logger wrapper ném runtime exception. Nếu upstream thành công, lỗi từ callback có thể làm stage whenComplete thất bại. Vì vậy, callback quan sát nên ngắn, không blocking và không ném exception ra ngoài.

```java
CompletableFuture<Data> observed =
        loadData().whenComplete((value, error) -> {
            try {
                auditCompletion(value, error);
            } catch (RuntimeException auditFailure) {
                safeLog(auditFailure);
            }
        });
```

Trong ví dụ, safeLog cần là thao tác best-effort không ném exception trở lại callback. Nếu logger/exporter có thể ném lỗi, hãy cô lập cả lỗi đó theo chính sách observability của ứng dụng.

Không nên catch Throwable một cách tùy tiện. Các lỗi nghiêm trọng của JVM như VirtualMachineError không phải lỗi nghiệp vụ để nuốt. Nếu cần bảo vệ observer, chỉ bắt nhóm exception mà observer có thể phát sinh và có chính sách xử lý.

### 6.3. whenComplete không phải finally đồng bộ

whenComplete tạo một dependent stage trong completion graph; callback không mặc định chạy trên một thread riêng. Nó được thực thi theo completion policy của CompletableFuture và có thể chạy trên thread hoàn tất upstream. Nếu dùng whenComplete để đóng resource, cần xác định ownership, thứ tự phụ thuộc và việc callback có thể chạy trên thread nào.

## 7. So sánh ba phương thức

| Tiêu chí | exceptionally | handle | whenComplete |
|---|---|---|---|
| Chạy khi upstream thành công | Không | Có | Có |
| Chạy khi upstream lỗi | Có | Có | Có |
| Nhận giá trị | Không | Có | Có |
| Nhận Throwable | Có | Có | Có |
| Trả giá trị thay thế | Có, cùng kiểu T | Có, kiểu U | Không |
| Có thể phục hồi lỗi | Có | Có | Không nên dùng cho mục tiêu này |
| Có thể biến success thành failure do callback ném lỗi | Không áp dụng nếu handler không chạy | Có | Có |
| Mục đích chính | Fallback/recovery | Transform outcome | Observe/log/metrics |

### 7.1. Cách chọn nhanh

- Chỉ cần fallback khi lỗi và muốn giữ kiểu dữ liệu: chọn exceptionally.
- Cần ánh xạ cả thành công lẫn thất bại sang một kiểu kết quả: chọn handle.
- Cần ghi log/metric rồi giữ nguyên kết quả hoặc lỗi: chọn whenComplete.
- Cần xử lý lỗi theo kiểu side effect nhưng giữ lỗi cho stage sau: whenComplete thường rõ ý hơn exceptionally.
- Cần gọi một thao tác bất đồng bộ khác để phục hồi: dùng exceptionally kết hợp tạo future mới, hoặc thiết kế nhánh recovery bằng handle/thenCompose.

### 7.2. Mỗi handler tạo một stage mới

Các phương thức này không sửa future nguồn tại chỗ. Hãy giữ reference tới dependent stage nếu muốn quan sát kết quả sau khi handler chạy:

```java
CompletableFuture<String> source = loadValue();
CompletableFuture<String> recovered =
        source.exceptionally(error -> "fallback");

// source vẫn giữ trạng thái gốc.
// recovered là stage có thể đã được phục hồi.
```

Nếu bỏ qua giá trị trả về của exceptionally/handle/whenComplete, handler có thể chạy nhưng code phía sau vẫn tiếp tục dùng future cũ.

## 8. Đặt ranh giới phục hồi trong đồ thị

Một graph có thể có nhiều loại lỗi và nhiều nhánh. Không nên gắn một exceptionally cuối graph để biến mọi lỗi thành một giá trị chung nếu các lỗi có semantics khác nhau.

Ví dụ:

```mermaid
flowchart TD
    S["Load order"] --> V["Validate"]
    V --> P["Persist order"]
    P --> N["Send notification"]
    P --> A["Update analytics"]
    N --> NR["Notification fallback"]
    A --> AR["Analytics retry / DLQ"]
    V --> F["Validation failure"]
```

- Lỗi validation thường là lỗi permanent và nên trả về cho caller.
- Lỗi notification có thể cho phép retry hoặc ghi outbox để gửi sau.
- Lỗi analytics có thể được chuyển vào retry topic/DLQ mà không rollback order đã commit.
- Lỗi persist có thể làm toàn bộ operation thất bại vì dữ liệu chính chưa được lưu.

### 8.1. Phục hồi gần nơi có đủ ngữ cảnh

Đặt handler gần stage có đủ thông tin để quyết định lỗi có thể phục hồi không. Ví dụ HTTP enrichment biết status code, endpoint và retry-after; handler cuối graph có thể không còn đủ context để phân loại chính xác.

Tuy nhiên, không đặt handler quá sớm nếu nó làm upstream coi lỗi đã được xử lý trong khi downstream vẫn cần biết thất bại. Ranh giới recovery phải khớp với hợp đồng nghiệp vụ.

### 8.2. Nhánh độc lập có thể có kết quả khác nhau

Nếu hai nhánh là độc lập, một nhánh thất bại không nhất thiết phải làm mất kết quả của nhánh kia. Dùng handle trên từng nhánh để chuyển thành Outcome nếu cần tổng hợp kết quả một phần. Nếu nghiệp vụ yêu cầu tất cả nhánh thành công, giữ exceptional propagation và chỉ xử lý ở điểm điều phối.

## 9. Lỗi trong allOf và anyOf

allOf tạo một future hoàn tất khi tất cả future đầu vào hoàn tất. Nếu một future đầu vào exceptional, allOf cũng hoàn tất exceptional. Nó không tự trả danh sách kết quả và không tự thu thập lỗi của từng nhánh thành một collection.

```java
CompletableFuture<Void> all =
        CompletableFuture.allOf(profileFuture, ordersFuture);

CompletableFuture<Dashboard> dashboard =
        all.thenApply(ignored -> new Dashboard(
                profileFuture.join(),
                ordersFuture.join()));
```

Nếu all thất bại, thenApply không chạy. Nếu cần giữ kết quả thành công của các nhánh còn lại, hãy chuyển từng nhánh thành một Outcome trước khi gọi allOf.

### 9.1. Thu thập partial result

```java
CompletableFuture<Outcome<Profile>> safeProfile =
        profileFuture.handle(Outcome::from);
CompletableFuture<Outcome<List<Order>>> safeOrders =
        ordersFuture.handle(Outcome::from);

CompletableFuture<DashboardOutcome> combined =
        CompletableFuture.allOf(safeProfile, safeOrders)
                .thenApply(ignored -> new DashboardOutcome(
                        safeProfile.join(),
                        safeOrders.join()));
```

Ở đây, mỗi future safeProfile/safeOrders hoàn tất bình thường với một Outcome, kể cả khi future gốc lỗi. allOf có thể chờ cả hai và tạo một kết quả tổng hợp có cả success lẫn failure.

### 9.2. anyOf

anyOf hoàn tất khi một trong các future đầu vào hoàn tất. Future thắng cuộc có thể hoàn tất bình thường hoặc exceptional. Nếu future đầu tiên hoàn tất là lỗi, anyOf có thể thất bại ngay cả khi một future khác sau đó thành công.

Nếu yêu cầu là “lấy kết quả thành công đầu tiên”, anyOf thuần túy chưa đủ. Cần biến lỗi thành trạng thái không thắng hoặc xây dựng chiến lược race-success có xử lý trường hợp tất cả nhánh đều lỗi.

## 10. Phân loại lỗi và giữ nguyên cause

Một handler nên phân loại lỗi theo semantics thay vì chỉ kiểm tra message:

| Nhóm lỗi | Hành động thường phù hợp |
|---|---|
| Validation/business rejection | Giữ lỗi, trả thông tin phù hợp cho caller |
| Authentication/authorization | Không fallback dữ liệu giả; sửa credential/quyền |
| Transient network/service error | Retry có giới hạn, backoff và deadline |
| Rate limit | Tôn trọng Retry-After, giới hạn concurrency |
| Not found | Chỉ dùng fallback nếu nghiệp vụ định nghĩa rõ |
| Data corruption/invariant violation | Fail fast, giữ context và cảnh báo |
| Cancellation | Truyền cancellation, không đổi thành fallback thành công |
| Programming defect | Giữ stack trace, không nuốt lỗi |

### 10.1. Dùng exception type

Tạo exception theo loại lỗi hoặc dùng type rõ ràng từ client. Tránh phân loại bằng chuỗi message vì message có thể thay đổi theo phiên bản, ngôn ngữ hoặc thư viện.

### 10.2. Không nuốt CancellationException

Cancellation thường biểu thị caller không còn cần kết quả hoặc pipeline đang shutdown. Nếu exceptionally trả fallback cho CancellationException, stage sau có thể tiếp tục thực hiện side effect dù caller đã yêu cầu dừng.

```java
CompletableFuture<Result> safe =
        operation.exceptionally(error -> {
            Throwable cause = unwrapCompletion(error);
            if (cause instanceof CancellationException) {
                throw (CancellationException) cause;
            }
            return fallbackResult();
        });
```

### 10.3. Giữ stack trace

Nếu cần chuyển lỗi sang domain exception:

```java
throw new CompletionException(
        new PaymentProcessingException(
                "payment stage failed",
                unwrapCompletion(error)));
```

Không chỉ lưu error.getMessage(). Cause chain là một phần quan trọng của khả năng điều tra.

## 11. Exception trong stage async và executor

Các biến thể Async như thenApplyAsync hoặc handleAsync lên lịch callback trên executor. Nếu không truyền executor, CompletableFuture thường dùng ForkJoinPool.commonPool() cho các tác vụ async mặc định (trừ trường hợp runtime chọn cơ chế khác, chẳng hạn khi common pool không hỗ trợ parallelism phù hợp).

### 11.1. Lỗi trong callback async

Nếu callback ném exception, dependent future hoàn tất exceptional. Handler ở stage sau có thể xử lý lỗi đó:

```java
CompletableFuture<String> result =
        loadData()
                .thenApplyAsync(data -> transform(data), cpuExecutor)
                .exceptionally(error -> "temporary-result");
```

### 11.2. Executor rejection

Nếu executor đã shutdown hoặc không nhận thêm task, thao tác async có thể thất bại do RejectedExecutionException. Đừng giả định callback luôn được chạy chỉ vì future nguồn đã hoàn tất. Lifecycle cần bảo đảm executor còn sống trong thời gian graph cần callback.

### 11.3. Không blocking trong completion callback

Callback đồng bộ có thể chạy trên thread hoàn tất upstream. Nếu callback gọi get(), join(), chờ lock hoặc I/O blocking, nó có thể làm chậm các completion khác hoặc gây deadlock khi phụ thuộc vòng. Dùng thenCompose để nối computation bất đồng bộ thay vì block chờ future khác.

### 11.4. Chọn executor theo loại công việc

- CPU-bound transform: executor có kích thước phù hợp với core và mức parallelism.
- Blocking I/O: pool riêng có giới hạn thread, queue và concurrency.
- Callback nhẹ để ghi metric: thực hiện nhanh, không chặn completion thread.
- Không dùng commonPool như một nơi chứa mọi loại blocking task.

## 12. Timeout và cancellation trong đường lỗi

orTimeout(timeout, unit) làm future hoàn tất exceptional bằng TimeoutException nếu chưa hoàn tất trong thời hạn. completeOnTimeout(value, timeout, unit) hoàn tất bình thường bằng giá trị mặc định khi hết thời gian. Cả hai tác động lên chính CompletableFuture được gọi, vì vậy cần hiểu future nào đang được chia sẻ giữa các nhánh.

```java
CompletableFuture<Response> response =
        callRemoteService()
                .orTimeout(2, TimeUnit.SECONDS)
                .exceptionally(error -> {
                    Throwable cause = unwrapCompletion(error);
                    if (cause instanceof TimeoutException) {
                        return cachedResponse();
                    }
                    throw new CompletionException(cause);
                });
```

Timeout không nhất thiết dừng I/O hoặc interrupt thread đang thực hiện request. Hãy dùng timeout/cancel API của HTTP client và idempotency key nếu request có side effect.

### 12.1. completeOnTimeout và fallback

completeOnTimeout có thể phù hợp với dữ liệu có fallback mặc định rõ ràng, như cache hoặc giá trị stale được đánh dấu. Không dùng nó để biến mọi request timeout thành thành công giả nếu nghiệp vụ cần phân biệt timeout với dữ liệu thật.

### 12.2. Cancellation cũng là lỗi

CompletableFuture.cancel làm future hoàn tất theo cancellation semantics. exceptionally/handle/whenComplete có thể quan sát trạng thái này như một exceptional completion. Cần phân biệt cancellation có chủ đích với lỗi dependency và tránh tự động retry một thao tác đã bị caller hủy.

## 13. Ví dụ Java 17: pipeline có fallback và quan sát lỗi

Ví dụ dưới đây mô phỏng pipeline xử lý đơn hàng:

1. Đọc đơn hàng bất đồng bộ.
2. Xác thực dữ liệu.
3. Enrich bằng dịch vụ catalog.
4. Lưu kết quả.
5. Chỉ fallback catalog khi dependency tạm thời không khả dụng.
6. Quan sát kết quả cuối bằng whenComplete.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;

record Order(String id, String sku, int quantity) {}
record Product(String sku, String name) {}
record EnrichedOrder(Order order, Product product) {}
record Receipt(String orderId, String productName, boolean stale) {}

class CatalogUnavailableException extends RuntimeException {
    CatalogUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

class OrderPipeline {
    private final Executor ioExecutor;
    private final OrderRepository orders;
    private final CatalogClient catalog;
    private final ReceiptRepository receipts;
    private final Metrics metrics;

    OrderPipeline(
            Executor ioExecutor,
            OrderRepository orders,
            CatalogClient catalog,
            ReceiptRepository receipts,
            Metrics metrics) {
        this.ioExecutor = ioExecutor;
        this.orders = orders;
        this.catalog = catalog;
        this.receipts = receipts;
        this.metrics = metrics;
    }

    CompletableFuture<Receipt> process(String orderId) {
        return CompletableFuture
                .supplyAsync(() -> orders.load(orderId), ioExecutor)
                .thenApply(this::validate)
                .thenCompose(order ->
                        catalog.lookup(order.sku())
                                .handle((product, error) -> {
                                    if (error == null) {
                                        return new EnrichedOrder(
                                                order, product);
                                    }

                                    Throwable cause =
                                            unwrapCompletion(error);
                                    if (cause instanceof
                                            CatalogUnavailableException) {
                                        Product cached =
                                                catalog.cached(order.sku());
                                        return new EnrichedOrder(
                                                order, cached);
                                    }
                                    if (cause instanceof
                                            java.util.concurrent.CancellationException) {
                                        throw (java.util.concurrent.CancellationException)
                                                cause;
                                    }
                                    throw new CompletionException(cause);
                                }))
                .thenCompose(enriched ->
                        receipts.saveAsync(enriched))
                .whenComplete((receipt, error) -> {
                    try {
                        if (error == null) {
                            metrics.success();
                        } else {
                            metrics.failure(
                                    unwrapCompletion(error));
                        }
                    } catch (RuntimeException metricsFailure) {
                        // Best-effort reporting must not escape this callback.
                        try {
                            metrics.safeReport(metricsFailure);
                        } catch (RuntimeException ignored) {
                            // The original pipeline outcome remains authoritative.
                        }
                    }
                });
    }

    private Order validate(Order order) {
        if (order == null || order.quantity() <= 0) {
            throw new IllegalArgumentException("invalid order");
        }
        return order;
    }

    private static Throwable unwrapCompletion(Throwable error) {
        Throwable current = error;
        while ((current instanceof CompletionException
                || current instanceof java.util.concurrent.ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}
```

Các interface OrderRepository, CatalogClient, ReceiptRepository và Metrics được lược bỏ phần triển khai để tập trung vào đường đi lỗi. Trong ứng dụng thật, catalog.cached phải có chính sách stale/expiry rõ ràng; nếu không có cache, handler phải giữ lỗi thay vì trả một Product giả. Việc lưu receipt cần idempotency/transaction nếu stage có thể được chạy lại.

## 14. Ví dụ handle để gom nhiều nhánh thành Outcome

Khi dashboard cần hiển thị dữ liệu từng phần, một nhánh profile lỗi không nhất thiết làm mất nhánh orders. Có thể chuyển từng future thành một Outcome:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletableFuture;

record Outcome<T>(T value, Throwable error) {
    static <T> Outcome<T> from(T value, Throwable error) {
        return new Outcome<>(value,
                error == null ? null : unwrap(error));
    }

    boolean succeeded() {
        return error == null;
    }

    private static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while ((current instanceof CompletionException
                || current instanceof java.util.concurrent.ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}

record Dashboard(Outcome<Profile> profile,
                 Outcome<List<Order>> orders) {}

CompletableFuture<Dashboard> dashboard(
        CompletableFuture<Profile> profileFuture,
        CompletableFuture<List<Order>> ordersFuture) {
    CompletableFuture<Outcome<Profile>> profile =
            profileFuture.handle(Outcome::from);
    CompletableFuture<Outcome<List<Order>>> orders =
            ordersFuture.handle(Outcome::from);

    return CompletableFuture.allOf(profile, orders)
            .thenApply(ignored ->
                    new Dashboard(profile.join(), orders.join()));
}
```

Vì từng nhánh đã chuyển exceptional completion thành Outcome bình thường, allOf có thể đợi cả hai nhánh. Caller quyết định hiển thị phần thành công và thông báo phần lỗi. Nếu lỗi là CancellationException, Outcome cũng cần giữ nguyên loại lỗi để tầng giao diện hoặc điều phối phân biệt cancellation với dependency failure.

## 15. Những lỗi thiết kế thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Dùng exceptionally cho cả success và failure | Handler không chạy khi success | Dùng handle hoặc whenComplete |
| Dùng handle chỉ để log | Dễ biến lỗi thành kết quả bình thường ngoài ý muốn | Dùng whenComplete |
| Dùng whenComplete để fallback | Callback không thay giá trị kết quả | Dùng exceptionally hoặc handle |
| Trả empty/null cho mọi lỗi | Che giấu lỗi thật và tạo dữ liệu sai nghĩa | Phân loại lỗi, dùng Outcome hoặc giữ exceptional |
| Bỏ qua future trả về từ handler | Code sau vẫn dùng future gốc | Nối dependent stage vào graph |
| Nuốt CancellationException | Pipeline tiếp tục khi caller đã hủy | Giữ cancellation và dừng side effect |
| Log chỉ wrapper exception | Mất loại lỗi gốc và context | Unwrap có kiểm soát, giữ cause |
| whenComplete callback ném lỗi | Có thể làm stage thành exceptional | Bảo vệ observer, không blocking |
| join/get trong callback | Block thread completion và có thể deadlock | Dùng thenCompose/async composition |
| allOf được hiểu là trả danh sách kết quả | Không có aggregate value tự động | Lưu reference từng future và ghép sau |
| Nghĩ anyOf lấy thành công đầu tiên | Nhánh lỗi về trước có thể làm anyOf exceptional | Thiết kế race-success có xử lý all-fail |
| Retry mọi exception | Retry lỗi permanent hoặc cancellation | Phân loại exception và giới hạn retry |

## 16. Kiểm thử đường đi lỗi

Một bài kiểm thử tốt phải kiểm tra cả trạng thái của future nguồn và dependent stage.

1. Supplier thành công: thenApply chạy và kết quả đúng.
2. Supplier ném exception: stage sau bỏ qua function giá trị và giữ exceptional.
3. exceptionally: handler chỉ chạy khi upstream lỗi và fallback tạo normal completion.
4. exceptionally: handler ném lỗi mới thì stage mới vẫn exceptional.
5. handle: handler chạy cả success và failure.
6. handle: trả Outcome.failure thì stage mới hoàn tất bình thường.
7. whenComplete: quan sát success nhưng giữ nguyên value.
8. whenComplete: quan sát failure nhưng giữ nguyên lỗi upstream.
9. whenComplete: action ném lỗi khi upstream success thì stage mới exceptional.
10. whenComplete: action ném lỗi khi upstream đã exceptional thì lỗi upstream vẫn được giữ.
11. thenCompose: future bên trong lỗi thì lỗi truyền tới stage phụ thuộc.
12. allOf: một nhánh lỗi làm allOf exceptional.
13. Partial result: từng nhánh handle thành Outcome giúp allOf tổng hợp được.
14. anyOf: nhánh exceptional hoàn tất trước có thể làm anyOf exceptional.
15. Executor rejection: callback async không được giả định sẽ chạy thành công.
16. Timeout/cancel: kiểm tra side effect và request I/O có thực sự dừng hay không.

### 16.1. Kiểm tra exception type và cause

Không chỉ assert rằng join ném CompletionException. Hãy kiểm tra cause có đúng kiểu domain exception và context cần thiết được giữ:

```java
try {
    result.join();
    throw new AssertionError("expected failure");
} catch (CompletionException wrapper) {
    Throwable cause = unwrapCompletion(wrapper);
    if (!(cause instanceof OrderEnrichmentException)) {
        throw new AssertionError("unexpected cause", cause);
    }
}
```

### 16.2. Tránh test phụ thuộc thread timing

Dùng controllable CompletableFuture, executor test hoặc latch để quyết định thời điểm stage hoàn tất. Không dùng Thread.sleep dài để đoán callback đã chạy. Test cần chờ stage cụ thể hoàn tất và kiểm tra kết quả của dependent future.

## 17. Bài tập tự thực hành

**Bài 1 — Chọn handler.** Một future tải profile. Nếu lỗi thì dùng cache, nếu thành công giữ nguyên profile. Phương thức nào phù hợp? Vì sao?

**Bài 2 — Chọn handler.** Một API cần ghi metric ở cả success và failure nhưng không đổi kết quả. Nên dùng phương thức nào? Nêu rủi ro nếu callback ném exception.

**Bài 3 — Chọn handler.** Một future cần chuyển cả giá trị User và lỗi thành record UserResult. Nên dùng phương thức nào?

**Bài 4 — Lỗi lan truyền.** Stage A lỗi, sau đó nối thenApply B và thenCompose C. Function của B/C có chạy không? Trạng thái cuối của C là gì?

**Bài 5 — Wrapper.** join() ném CompletionException có cause là SQLException. Cần log hoặc phân loại exception nào? Vì sao không nên chỉ log wrapper?

**Bài 6 — whenComplete.** Upstream thành công nhưng callback whenComplete ném IllegalStateException. Dependent future hoàn tất thế nào?

**Bài 7 — allOf.** Hai future độc lập, profile thành công nhưng orders lỗi. Làm thế nào để dashboard vẫn nhận được cả profile và lỗi orders?

**Bài 8 — anyOf.** Future A lỗi sau 50 ms, future B thành công sau 100 ms. anyOf hoàn tất thế nào? Nếu muốn lấy thành công đầu tiên cần thay đổi thiết kế ra sao?

**Bài 9 — Cancellation.** Caller hủy future nhưng HTTP request vẫn đang chạy. Cần phối hợp những cơ chế nào để dừng side effect và giải phóng tài nguyên?

### Gợi ý đáp án

- **Bài 1:** exceptionally phù hợp vì chỉ cần thay lỗi bằng cache và giữ nguyên kết quả khi thành công. Handler phải chỉ fallback cho loại lỗi được cho phép.
- **Bài 2:** whenComplete. Callback phải ngắn và không ném lỗi; nếu upstream success mà observer ném lỗi, dependent stage có thể chuyển thành exceptional.
- **Bài 3:** handle vì nhận cả value và error rồi tạo kiểu UserResult mới.
- **Bài 4:** Function của thenApply và thenCompose không chạy khi upstream exceptional; C tiếp tục exceptional với lỗi được truyền qua.
- **Bài 5:** Log SQLException hoặc domain cause sau khi unwrap CompletionException. Wrapper chỉ mô tả cơ chế hoàn tất bất đồng bộ và có thể che loại lỗi gốc.
- **Bài 6:** Dependent future hoàn tất exceptional bằng lỗi từ callback whenComplete vì upstream trước đó thành công.
- **Bài 7:** Gọi handle trên từng future để tạo Outcome<Profile> và Outcome<Orders>, rồi dùng allOf trên hai future outcome và ghép dashboard.
- **Bài 8:** anyOf có thể hoàn tất exceptional ngay khi A lỗi trước. Muốn lấy thành công đầu tiên, cần biến lỗi thành trạng thái không thắng và đếm/nhận biết khi mọi nhánh đều thất bại.
- **Bài 9:** Dùng cancellation API của HTTP client, cancellation token/deadline, giữ Future thực thi nếu cần interrupt worker và bảo đảm cleanup resource. cancel trên CompletableFuture một mình không bảo đảm dừng I/O.

## 18. Tổng kết

CompletableFuture truyền lỗi bằng trạng thái exceptional completion qua các dependency. Các stage xử lý giá trị thông thường sẽ bị bỏ qua khi upstream lỗi; lỗi tiếp tục lan tới dependent stage cho tới khi có handler chuyển đổi hoặc phục hồi.

Trong **DATAFLOW_PROGRAMMING**, hãy dùng exceptionally khi cần fallback có điều kiện, handle khi cần biến cả success và failure thành một outcome mới, và whenComplete khi cần quan sát mà vẫn giữ kết quả gốc. Giữ cause và context, không nuốt cancellation, không dùng fallback để che lỗi dữ liệu, và hiểu lỗi của từng nhánh trong allOf/anyOf. Đặt recovery tại ranh giới có đủ ngữ cảnh, kiểm thử cả đường thành công/lỗi/cancel/timeout và giữ callback quan sát ngắn, an toàn để graph tiếp tục đúng semantics.
