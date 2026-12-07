# anyOf và ý nghĩa kết quả hoàn thành trước

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích chính xác cách CompletableFuture.anyOf chọn kết quả khi một trong nhiều future hoàn tất.
- Phân biệt hoàn tất bình thường, hoàn tất exceptional và cancellation trong một cuộc đua.
- Hiểu kiểu trả về CompletableFuture<Object> và cách chuyển về kiểu cụ thể an toàn.
- Phân biệt anyOf với allOf, thenCombine và applyToEither.
- Xử lý trường hợp danh sách đầu vào rỗng và nhiều future hoàn tất gần như đồng thời.
- Thiết kế race giữa cache, replica, dịch vụ chính và dịch vụ dự phòng.
- Phân biệt chiến lược first-completed với first-successful.
- Quản lý timeout, loser task, cancellation và tài nguyên sau khi cuộc đua kết thúc.
- Kiểm soát exception và quan sát nguồn đã thắng trong pipeline bất đồng bộ.
- Hiện thực ví dụ Java 17 về anyOf, first-success và fallback.

Trong **Dataflow Programming**, một bước có thể có nhiều nguồn kết quả thay thế nhau. Ví dụ, dữ liệu có thể đến từ cache hoặc database replica; một request có thể được gửi đến hai dịch vụ dự phòng; một tác vụ có thể cạnh tranh với một deadline. Khi chỉ cần phản hồi đầu tiên, chờ tất cả các nhánh sẽ làm tăng latency không cần thiết.

CompletableFuture.anyOf cung cấp một phép kết hợp theo kiểu race: future kết hợp hoàn tất khi một trong các future đầu vào hoàn tất. Nhưng từ “hoàn tất” có ý nghĩa rộng hơn “thành công”. Một future có thể hoàn tất bình thường, exceptional hoặc bị cancel. Nếu future đầu tiên hoàn tất bằng exception, kết quả anyOf cũng có thể exceptional ngay cả khi một future khác sẽ thành công sau đó.

Vì vậy, cần chọn đúng semantics trước khi dùng API:

- **First completed:** nhận trạng thái hoàn tất đầu tiên, dù thành công hay thất bại.
- **First successful:** bỏ qua các thất bại tạm thời và chờ một kết quả thành công; chỉ thất bại khi tất cả ứng viên đều thất bại.
- **All completed:** chờ tất cả ứng viên hoàn tất để tổng hợp kết quả.

anyOf thực hiện trường hợp đầu tiên. Hai trường hợp còn lại cần cách phối hợp khác.

## 1. anyOf là cuộc đua giữa các future

anyOf là phương thức static nhận một hoặc nhiều CompletableFuture và trả về một CompletableFuture<Object>:

```java
CompletableFuture<Object> winner =
    CompletableFuture.anyOf(first, second, third);
```

Khi một future đầu vào hoàn tất, future kết hợp được hoàn tất theo kết quả của future đó:

- Nếu future thắng hoàn tất bình thường, anyOf hoàn tất bình thường với cùng giá trị.
- Nếu future thắng hoàn tất exceptional, anyOf hoàn tất exceptional.
- Nếu future thắng bị cancel, anyOf hoàn tất exceptional với cancellation outcome.

Các future còn lại không cần hoàn tất để anyOf trả kết quả.

### 1.1. Ví dụ hai nguồn dữ liệu

Giả sử có hai nguồn trả cùng kiểu String:

```java
CompletableFuture<String> cacheResult = readFromCacheAsync();
CompletableFuture<String> replicaResult = readFromReplicaAsync();

CompletableFuture<Object> first =
    CompletableFuture.anyOf(cacheResult, replicaResult);

CompletableFuture<String> value =
    first.thenApply(String.class::cast);
```

Nếu cache hoàn tất trước, value nhận dữ liệu từ cache. Nếu replica hoàn tất trước, value nhận dữ liệu từ replica.

Việc ép kiểu ở đây an toàn chỉ khi tất cả future truyền vào anyOf đều có kết quả tương thích với String. Nếu các future trả những kiểu khác nhau, nên dùng một kiểu kết quả chung có phân biệt nguồn, chẳng hạn record hoặc sealed interface.

### 1.2. Kết quả đầu tiên không nhất thiết là kết quả tốt nhất

Giả sử:

- Cache trả dữ liệu sau 5 ms nhưng dữ liệu có thể cũ.
- Replica trả dữ liệu sau 20 ms nhưng đã đồng bộ mới hơn.
- Primary database trả dữ liệu sau 50 ms và là nguồn có thẩm quyền.

anyOf chỉ quan tâm future nào hoàn tất trước. Nó không hiểu freshness, độ tin cậy, tính ưu tiên hay chất lượng dữ liệu. Nếu cần chọn dữ liệu mới nhất hoặc nguồn có thẩm quyền, phải đưa version/timestamp vào kết quả và xây dựng policy phù hợp.

### 1.3. Không bảo đảm thứ tự theo mảng đầu vào

Thứ tự future trong danh sách tham số không phải thứ tự ưu tiên. Nếu nhiều future hoàn tất gần như đồng thời, không nên dựa vào vị trí đầu tiên trong mảng để quyết định future nào thắng. Kết quả phụ thuộc vào cuộc đua hoàn tất thực tế và cách runtime xử lý các completion.

Nếu nghiệp vụ có priority, hãy biểu diễn priority rõ ràng thay vì trông chờ anyOf.

## 2. Hoàn tất bình thường, exceptional và cancellation

CompletableFuture có ba trạng thái kết thúc quan trọng:

| Trạng thái | Ví dụ | Kết quả anyOf |
| --- | --- | --- |
| Normal completion | complete("value") | Hoàn tất bình thường với "value" |
| Exceptional completion | completeExceptionally(error) | Hoàn tất exceptional |
| Cancellation | cancel(true) | Hoàn tất exceptional với cancellation outcome |

### 2.1. Future lỗi đầu tiên có thể thắng

Ví dụ:

```java
CompletableFuture<String> primary =
    CompletableFuture.failedFuture(
        new IllegalStateException("Primary unavailable")
    );

CompletableFuture<String> fallback = new CompletableFuture<>();

CompletableFuture<Object> race =
    CompletableFuture.anyOf(primary, fallback);

try {
    System.out.println(race.join());
} catch (java.util.concurrent.CompletionException error) {
    System.out.println("Race failed: " + error.getCause());
}
```

primary đã exceptional trước khi anyOf được tạo, nên race hoàn tất exceptional. Việc fallback có thể thành công sau đó không làm race quay lại trạng thái pending hoặc thay thế kết quả đã chốt.

Đây là điểm dễ gây lỗi khi dùng anyOf để triển khai failover. Nếu yêu cầu là “chọn kết quả thành công đầu tiên”, không được để một lỗi đơn lẻ kết thúc cuộc đua.

### 2.2. Cancellation cũng là một dạng hoàn tất

Nếu một input future bị cancel trước khi các future khác hoàn tất, cancellation có thể trở thành kết quả của anyOf. Caller cần phân biệt:

- Có một tác vụ bị hủy.
- Toàn bộ race bị hủy.
- Caller chỉ ngừng chờ nhưng các tác vụ nguồn vẫn chạy.

Ba tình huống này không đồng nghĩa. anyOf không tự thiết kế policy cancellation cho ứng dụng.

### 2.3. Quan sát kết quả bằng handle

handle nhận cả value và error, nên phù hợp khi muốn chuyển normal/exceptional outcome thành một kiểu dữ liệu thống nhất:

```java
record Attempt<T>(T value, Throwable error) {
    boolean succeeded() {
        return error == null;
    }
}

CompletableFuture<Attempt<String>> observed =
    requestFuture.handle(Attempt::new);
```

Sau khi chuyển lỗi thành dữ liệu bình thường, các bước downstream có thể ghi nhận nguồn nào lỗi, phân loại retryable/permanent và quyết định tiếp tục.

## 3. Vì sao kiểu trả về là CompletableFuture<Object>?

anyOf nhận CompletableFuture<?>... nên các input có thể mang kiểu khác nhau. Không có một kiểu T duy nhất mà compiler có thể suy ra cho mọi kết quả.

Ví dụ:

```java
CompletableFuture<String> cache = readCache();
CompletableFuture<Integer> replicaVersion = readVersion();

CompletableFuture<Object> first =
    CompletableFuture.anyOf(cache, replicaVersion);
```

Kết quả có thể là String hoặc Integer. Kiểu Object phản ánh đúng điều đó.

### 3.1. Không ép kiểu mù quáng

Đoạn code sau có thể ném ClassCastException:

```java
String value = (String) first.join();
```

Nếu future thắng là replicaVersion, giá trị là Integer. Hãy dùng một trong các cách:

- Tất cả future trả cùng một kiểu kết quả.
- Bọc kết quả trong một record/sealed interface chung.
- Dùng instanceof để phân nhánh theo kiểu.

### 3.2. Chuẩn hóa kết quả bằng record

Một kiểu kết quả chung giúp giữ nguồn và metadata:

```java
record CandidateResult(
    String source,
    String value,
    long version
) {}

CompletableFuture<CandidateResult> cache =
    readCache().thenApply(value ->
        new CandidateResult("cache", value.text(), value.version())
    );

CompletableFuture<CandidateResult> replica =
    readReplica().thenApply(value ->
        new CandidateResult("replica", value.text(), value.version())
    );

CompletableFuture<Object> rawWinner =
    CompletableFuture.anyOf(cache, replica);

CompletableFuture<CandidateResult> winner =
    rawWinner.thenApply(CandidateResult.class::cast);
```

Giờ đây caller biết nguồn nào thắng và version nào đã được trả về. Trong ứng dụng thực tế, cần kiểm tra freshness trước khi xem kết quả là đủ điều kiện sử dụng.

### 3.3. Giá trị null

Một future có thể hoàn tất bình thường với null. anyOf vẫn xem đó là normal completion. Nếu null không phải kết quả hợp lệ của nghiệp vụ, hãy kiểm tra và chuyển thành lỗi hoặc một kiểu Optional/Result rõ ràng trước khi ghép race.

## 4. anyOf khác allOf như thế nào?

Hai phương thức có mục tiêu trái ngược:

| Đặc điểm | anyOf | allOf |
| --- | --- | --- |
| Điều kiện hoàn tất | Một input hoàn tất | Tất cả input hoàn tất |
| Kiểu trả về | CompletableFuture<Object> | CompletableFuture<Void> |
| Kết quả | Giá trị của future thắng hoặc exceptional outcome | Không tự trả collection kết quả |
| Dùng cho | Race, first-completed, timeout race | Barrier, chờ nhiều nhánh, join tất cả |
| Input còn lại | Không cần chờ | Phải hoàn tất trước khi allOf hoàn tất |

### 4.1. anyOf cho race

```java
CompletableFuture<Object> first =
    CompletableFuture.anyOf(cacheRead, remoteRead);
```

Phù hợp khi chỉ cần một completion đầu tiên.

### 4.2. allOf cho barrier

```java
CompletableFuture<Void> all =
    CompletableFuture.allOf(price, tax, inventory);

CompletableFuture<OrderView> view = all.thenApply(ignored ->
    new OrderView(price.join(), tax.join(), inventory.join())
);
```

thenApply chỉ chạy khi all hoàn tất bình thường. Khi đó các future đầu vào đã hoàn tất và có thể lấy kết quả bằng join mà không phải chờ thêm.

allOf không tự thu thập kết quả. Caller giữ các future riêng để đọc kết quả có kiểu.

### 4.3. allOf không phải fail-fast theo nghĩa dừng tác vụ

allOf hoàn tất khi tất cả future đầu vào hoàn tất; nếu có input exceptional thì kết quả tổng hợp cũng exceptional. Nó không tự hủy các future còn lại khi một future lỗi.

Nếu muốn hủy các công việc còn lại khi một nhánh lỗi, cần triển khai cancellation policy riêng và bảo đảm tác vụ thực sự hỗ trợ dừng.

## 5. So sánh anyOf với applyToEither và thenCombine

Các API này có bề ngoài tương tự nhưng mô tả những kiểu kết hợp khác nhau.

| API | Mục đích | Kiểu kết quả |
| --- | --- | --- |
| anyOf(a, b, ...) | Kết thúc theo completion đầu tiên trong nhiều future | Object |
| applyToEither(other, fn) | Kết hợp hai stage cùng kiểu và áp dụng hàm lên kết quả theo semantics của either-stage | U |
| thenCombine(other, fn) | Đợi cả hai stage có kết quả để kết hợp | U |
| allOf(a, b, ...) | Đợi tất cả stage hoàn tất | Void |

### 5.1. applyToEither

applyToEither phù hợp khi có hai CompletionStage cùng kiểu kết quả và muốn áp dụng một hàm lên kết quả theo semantics either-stage:

```java
CompletableFuture<String> cache = readCache();
CompletableFuture<String> replica = readReplica();

CompletableFuture<Integer> length =
    cache.applyToEither(replica, String::length);
```

Kết quả được giữ kiểu rõ ràng thay vì Object. Tuy nhiên, exception propagation của either-stage cần được hiểu theo hợp đồng CompletionStage/CompletableFuture. Đừng dùng applyToEither như một tiện ích first-success tổng quát nếu policy lỗi của hai nguồn chưa được thiết kế.

### 5.2. thenCombine

thenCombine không đua để lấy một kết quả. Nó cần kết quả của cả hai:

```java
CompletableFuture<OrderView> view =
    customerFuture.thenCombine(
        pricingFuture,
        (customer, pricing) -> new OrderView(customer, pricing)
    );
```

Dùng thenCombine khi hai nhánh đều cần thiết để tạo output cuối.

### 5.3. Chọn API theo câu hỏi nghiệp vụ

- “Nguồn nào hoàn tất đầu tiên?” → anyOf.
- “Cả hai kết quả cần để tạo một view?” → thenCombine.
- “Tất cả các nhánh phải kết thúc trước khi tiếp tục?” → allOf.
- “Hai stage cùng kiểu và cần either-stage composition?” → applyToEither.
- “Chờ kết quả thành công đầu tiên, bỏ qua lỗi tạm thời?” → xây dựng first-success policy tường minh.

## 6. Trường hợp đầu vào rỗng

anyOf nhận varargs. Khi gọi không có future:

```java
CompletableFuture<Object> never =
    CompletableFuture.anyOf();
```

Kết quả là một CompletableFuture chưa hoàn tất. Nó không tự trả null, không ném lỗi ngay và cũng không có input nào có thể hoàn tất nó.

Điều này thường không hữu ích cho ứng dụng. Nếu danh sách ứng viên có thể rỗng, hãy kiểm tra trước:

```java
static CompletableFuture<Object> race(
    CompletableFuture<?>... candidates
) {
    if (candidates.length == 0) {
        return CompletableFuture.failedFuture(
            new IllegalArgumentException("At least one candidate is required")
        );
    }
    return CompletableFuture.anyOf(candidates);
}
```

allOf với danh sách rỗng có semantics khác: nó trả về future đã hoàn tất bình thường. Không nên giả định anyOf và allOf xử lý tập rỗng giống nhau.

## 7. First-completed và first-successful là hai policy khác nhau

### 7.1. First-completed

First-completed dừng khi bất kỳ ứng viên nào kết thúc:

- Thành công → dùng giá trị.
- Thất bại → race thất bại.
- Bị cancel → race có cancellation outcome.

Đây là semantics của anyOf.

### 7.2. First-successful

First-successful tiếp tục chờ sau một thất bại, vì một ứng viên khác có thể thành công sau đó:

1. Gắn callback cho từng candidate.
2. Nếu candidate thành công, cố hoàn tất kết quả chung bằng giá trị đó.
3. Nếu candidate lỗi, ghi nhận lỗi và giảm số candidate còn lại.
4. Chỉ khi tất cả candidate đều lỗi, hoàn tất kết quả chung exceptional.
5. Nếu danh sách rỗng, trả lỗi đầu vào ngay.

Một cách hiện thực:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.atomic.AtomicInteger;

static <T> CompletableFuture<T> firstSuccessful(
    List<CompletableFuture<T>> candidates
) {
    List<CompletableFuture<T>> inputs = List.copyOf(candidates);
    if (inputs.isEmpty()) {
        return CompletableFuture.failedFuture(
            new IllegalArgumentException("No candidates")
        );
    }

    CompletableFuture<T> result = new CompletableFuture<>();
    AtomicInteger failuresRemaining = new AtomicInteger(inputs.size());
    ConcurrentLinkedQueue<Throwable> failures = new ConcurrentLinkedQueue<>();

    for (CompletableFuture<T> candidate : inputs) {
        candidate.whenComplete((value, error) -> {
            if (error == null) {
                result.complete(value);
                return;
            }

            failures.add(unwrap(error));
            if (failuresRemaining.decrementAndGet() == 0) {
                List<Throwable> errors = new ArrayList<>(failures);
                Throwable first = errors.get(0);
                CompletionException aggregate =
                    new CompletionException("All candidates failed", first);

                for (int i = 1; i < errors.size(); i++) {
                    if (errors.get(i) != first) {
                        aggregate.addSuppressed(errors.get(i));
                    }
                }
                result.completeExceptionally(aggregate);
            }
        });
    }
    return result;
}

static Throwable unwrap(Throwable error) {
    if ((error instanceof CompletionException
            || error instanceof java.util.concurrent.ExecutionException)
            && error.getCause() != null) {
        return error.getCause();
    }
    return error;
}
```

Đây là ví dụ orchestration tối giản. Callback chỉ cập nhật queue/atomic counter và hoàn tất future; không thực hiện blocking I/O. Nếu một candidate thành công, các candidate còn lại vẫn tiếp tục chạy trừ khi ứng dụng có policy cancellation riêng.

### 7.3. Hủy các candidate thua cuộc

Sau khi có winner, ứng dụng có thể muốn tiết kiệm tài nguyên bằng cách dừng các candidate còn lại. Nhưng cần hiểu:

- anyOf không tự hủy loser futures.
- Hủy future kết hợp không đồng nghĩa hủy các future đầu vào.
- CompletableFuture.cancel(true) không bảo đảm interrupt hoặc dừng công việc nền đã bắt đầu.
- HTTP request hoặc database query có thể vẫn tiếp tục ở server.

Muốn dừng thật, adapter phải hỗ trợ cancellation token, request abort hoặc API hủy riêng. Không được giả định cancel future là rollback side effect.

## 8. Timeout và fallback trong cuộc đua

Timeout có thể được xem như một ứng viên hoàn tất bằng lỗi hoặc giá trị fallback.

### 8.1. orTimeout trên kết quả race

```java
CompletableFuture<Object> race =
    CompletableFuture.anyOf(primary, replica)
        .orTimeout(800, java.util.concurrent.TimeUnit.MILLISECONDS);
```

Nếu không candidate nào hoàn tất trước deadline, future race hoàn tất exceptional bằng TimeoutException.

orTimeout tác động lên CompletableFuture mà nó được gọi và trả lại chính future đó. Nếu future đang được chia sẻ ở nơi khác, việc thêm timeout có thể làm thay đổi kết quả mà caller khác quan sát. Khi cần timeout trên một nhánh riêng, có thể tạo copy trước:

```java
CompletableFuture<String> timedView =
    original.copy().orTimeout(
        800,
        java.util.concurrent.TimeUnit.MILLISECONDS
    );
```

Timeout của race không tự dừng primary hoặc replica. Chúng có thể hoàn tất sau khi caller đã nhận TimeoutException.

### 8.2. completeOnTimeout

Nếu muốn deadline tạo giá trị fallback bình thường:

```java
CompletableFuture<String> response =
    primary.copy().completeOnTimeout(
        "cached-default",
        800,
        java.util.concurrent.TimeUnit.MILLISECONDS
    );
```

Giá trị fallback phải được phân biệt với dữ liệu thật. Nên dùng record có source/status thay vì một chuỗi đặc biệt dễ nhầm với kết quả nghiệp vụ.

### 8.3. Timeout không chứng minh request thất bại

Nếu request đã gửi đến dịch vụ ngoài, timeout chỉ nói caller chưa nhận được completion đúng hạn. Server có thể đã thực hiện thao tác. Với effect ghi dữ liệu, retry cần cùng idempotency key hoặc bước query/reconciliation.

## 9. Các tình huống ứng dụng

### 9.1. Cache race

Đọc hai cache replica để giảm tail latency. Cả hai phải trả cùng kiểu và cùng semantics freshness. Nếu cache có thể stale, cần kiểm tra version trước khi trả kết quả.

### 9.2. Replica race

Đọc nhiều replica database có thể giảm latency, nhưng cần cân nhắc consistency. Replica nhanh hơn có thể chưa nhận write mới nhất. “Nhanh nhất” không luôn đồng nghĩa “đúng nhất”.

### 9.3. Service fallback

Nếu primary thất bại nhanh, fallback chậm hơn có thể vẫn thành công. Dùng anyOf trực tiếp có thể kết thúc bằng exception của primary. Với failover, cần first-success policy hoặc tuần tự thử fallback theo retry/fallback chain.

### 9.4. Hedged request

Một request được gửi đến primary trước. Nếu chưa có phản hồi sau một khoảng ngắn, gửi thêm request đến replica. Kết quả đầu tiên được chọn để giảm tail latency.

Hedging có thể tăng tải vì nhiều request được gửi cho cùng một ý định. Chỉ dùng khi:

- Operation đọc hoặc idempotent.
- Có giới hạn số hedge.
- Có deadline tổng.
- Có cách hủy/giảm tải request thua cuộc.
- Có metric theo dõi số request nhân bản.

Không gửi hedge cho payment/charge hoặc effect không idempotent nếu chưa có giao thức chống duplicate.

### 9.5. Deadline race

Có thể đưa một future đại diện deadline vào race. Nếu deadline hoàn tất trước các công việc, caller nhận timeout. Các công việc nguồn vẫn cần được quản lý riêng.

## 10. Exception và xử lý kết quả

### 10.1. join và get

join:

- Không khai báo checked exception.
- Khi future exceptional, thường ném CompletionException bọc cause.

get:

- Có checked InterruptedException và ExecutionException.
- Phù hợp khi code cần xử lý interrupt theo blocking API.

Trong pipeline bất đồng bộ, ưu tiên composition như exceptionally, handle, whenComplete thay vì join/get giữa các stage, vì blocking có thể chiếm worker và tạo deadlock khi executor nhỏ.

### 10.2. exceptionally

exceptionally chuyển exceptional completion thành giá trị thay thế:

```java
CompletableFuture<String> safe =
    CompletableFuture.anyOf(cache, replica)
        .thenApply(String.class::cast)
        .exceptionally(error -> "temporary-unavailable");
```

Điều này có thể phù hợp cho fallback hiển thị, nhưng không nên biến mọi lỗi thành giá trị mặc định nếu downstream cần phân biệt timeout, cancellation, lỗi dữ liệu và lỗi hệ thống.

### 10.3. handle

handle nhận cả giá trị và lỗi:

```java
CompletableFuture<String> description =
    race.handle((value, error) -> {
        if (error != null) {
            return "Race failed: " + unwrap(error).getClass().getSimpleName();
        }
        return String.valueOf(value);
    });
```

handle hữu ích để chuyển kết quả thành một outcome type thống nhất. Tránh đưa thông tin nhạy cảm từ exception vào output/log.

### 10.4. whenComplete

whenComplete quan sát kết quả để ghi metric/log hoặc audit mà không chủ đích đổi giá trị kết quả:

```java
race.whenComplete((value, error) -> {
    if (error == null) {
        metrics.recordWinner();
    } else {
        metrics.recordRaceFailure(unwrap(error));
    }
});
```

Callback whenComplete vẫn có thể ném exception; khi đó stage được trả về từ whenComplete có thể exceptional. Không nên bỏ qua future trả về nếu callback có khả năng lỗi.

## 11. Java 17: mô phỏng anyOf với cache và replica

Ví dụ sau chủ động hoàn tất hai future theo thứ tự để thấy race winner:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public class AnyOfDemo {
    record Candidate(String source, String value, long version) {}

    public static void main(String[] args) {
        CompletableFuture<Candidate> cache = new CompletableFuture<>();
        CompletableFuture<Candidate> replica = new CompletableFuture<>();

        CompletableFuture<Object> raw =
            CompletableFuture.anyOf(cache, replica);

        CompletableFuture<Candidate> winner =
            raw.thenApply(Candidate.class::cast);

        winner.whenComplete((candidate, error) -> {
            if (error == null) {
                System.out.println(
                    "Winner=" + candidate.source()
                        + ", value=" + candidate.value()
                        + ", version=" + candidate.version()
                );
            } else {
                System.out.println(
                    "Race failed: " + error.getCause()
                );
            }
        });

        // Simulate the cache response arriving first.
        cache.complete(new Candidate("cache", "order-482", 7));

        // This response arrives later and does not replace the winner.
        replica.complete(new Candidate("replica", "order-482", 8));

        System.out.println("Cache done = " + cache.isDone());
        System.out.println("Replica done = " + replica.isDone());
        System.out.println("Winner done = " + winner.isDone());
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac AnyOfDemo.java
java AnyOfDemo
```

Kết quả chính:

```text
Winner=cache, value=order-482, version=7
Cache done = true
Replica done = true
Winner done = true
```

Ví dụ hoàn tất cache trước một cách tường minh nên kết quả xác định. Trong hệ thống thật, response nào đến trước phụ thuộc network, server load và scheduler. Replica version 8 đến sau không tự thay thế kết quả đã được chọn. Nếu freshness quan trọng, cần policy so sánh version thay vì chỉ chọn first-completed.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Hiểu anyOf là first-success | Exception đầu tiên kết thúc race | Dùng first-success orchestration |
| Cho rằng input đầu tiên trong mảng thắng | Kết quả phụ thuộc giả định sai | Xem race theo completion thực tế |
| Ép Object về một kiểu mà không kiểm tra | ClassCastException | Chuẩn hóa cùng kiểu hoặc dùng tagged result |
| Quên trường hợp input rỗng | Future không bao giờ hoàn tất | Validate danh sách trước khi gọi |
| Nghĩ anyOf hủy loser | Request còn chạy và tiêu tốn tài nguyên | Quản lý cancellation riêng |
| Cancel aggregate và nghĩ source bị cancel | Công việc nguồn vẫn tiếp tục | Dùng cancellation token/API của adapter |
| Xem timeout là request chưa được xử lý | Effect có thể bị thực hiện hai lần | Idempotency và reconciliation |
| Dùng cache race mà bỏ qua freshness | Trả dữ liệu stale | Kiểm tra version/consistency |
| Dùng race cho payment không idempotent | Có thể charge nhiều lần | Không hedge hoặc dùng idempotency bền vững |
| Chặn worker bằng join giữa các stage | Starvation/deadlock trong pool nhỏ | Dùng composition bất đồng bộ |
| Nuốt mọi exception bằng giá trị mặc định | Che lỗi hệ thống và dữ liệu | Phân loại lỗi, giữ error context |
| Không đo loser work | Tải nhân bản tăng nhưng không thấy | Đo request count, cancellation và waste |

## 13. Quan sát và vận hành race

Nên đo:

| Metric | Ý nghĩa |
| --- | --- |
| race_started_total | Số cuộc đua được tạo |
| race_completed_total | Số cuộc đua có kết quả |
| race_winner_total | Số lần mỗi nguồn thắng |
| race_exception_total | Số cuộc đua kết thúc exceptional |
| race_timeout_total | Số cuộc đua hết deadline |
| candidate_latency_seconds | Latency từng candidate |
| loser_still_running | Số candidate tiếp tục chạy sau khi có winner |
| hedged_requests_total | Số request phụ được gửi |
| cancel_requested_total | Số lần yêu cầu cancel loser |
| cancel_effective_total | Số tác vụ thực sự dừng được theo adapter |
| fallback_success_total | Số fallback thành công |

Không đưa request ID, user ID hoặc cache key có cardinality cao vào metric label. Dùng trace/correlation ID để xem một race cụ thể và ghi nguồn thắng, thời gian từng candidate, outcome và số request còn chạy.

### 13.1. Kiểm tra tính đúng đắn

- Xác minh candidate exceptional trước candidate normal.
- Xác minh candidate bị cancel.
- Xác minh nhiều candidate hoàn tất gần như đồng thời.
- Xác minh input rỗng.
- Xác minh candidate loser vẫn chạy sau winner.
- Xác minh timeout không làm mất khả năng reconciliation.
- Xác minh freshness/version policy khi nguồn trả dữ liệu khác nhau.

## 14. Quy trình chọn và triển khai anyOf

1. **Xác định mục tiêu:** cần first-completed, first-successful hay all-completed?
2. **Kiểm tra semantics lỗi:** exception/cancellation có được phép thắng race không?
3. **Chuẩn hóa kiểu:** mọi candidate có cùng type hay cần tagged result?
4. **Kiểm tra tập đầu vào:** danh sách có thể rỗng không?
5. **Xác định policy freshness/priority:** nguồn nhanh nhất có luôn đủ tin cậy?
6. **Đặt deadline:** timeout tổng và timeout riêng từng candidate.
7. **Quản lý loser:** tiếp tục, cancel, abort request hoặc giảm tải như thế nào?
8. **Bảo vệ side effect:** operation có idempotent không, có cần deduplication?
9. **Chọn executor:** tránh blocking continuation và giới hạn concurrency.
10. **Thiết kế error handling:** handle, exceptionally, whenComplete và error aggregation.
11. **Kiểm thử race:** success, exception, cancellation, empty input và simultaneous completion.
12. **Đo production:** winner distribution, tail latency, timeout và wasted work.

## 15. Bài tập thực hành

### Bài 1: first-completed

Có hai future:

- A hoàn tất exceptional sau 10 ms.
- B hoàn tất bình thường sau 30 ms.

1. anyOf hoàn tất ở thời điểm nào?
2. Kết quả của anyOf là normal hay exceptional?
3. B có tiếp tục chạy không?

### Bài 2: kiểu trả về

Một future trả String, future còn lại trả Integer.

1. Kiểu trả về của anyOf là gì?
2. Vì sao ép kết quả sang String không an toàn?
3. Đề xuất một record chung để giữ nguồn và kết quả.

### Bài 3: empty input

Một hàm nhận danh sách candidate có thể rỗng.

1. anyOf với zero input có kết quả gì?
2. Vì sao future này có thể làm pipeline chờ mãi?
3. Thiết kế hành vi phù hợp cho danh sách rỗng.

### Bài 4: anyOf hay allOf?

Một báo cáo cần cả giá, thuế và tồn kho. Một API khác chỉ cần cache hoặc replica trả trước.

1. Chọn API cho báo cáo.
2. Chọn API cho race cache/replica.
3. Vì sao allOf không tự trả list kết quả?

### Bài 5: first-successful

Primary service lỗi sau 5 ms, replica thành công sau 40 ms.

1. anyOf trực tiếp có đáp ứng yêu cầu lấy thành công đầu tiên không?
2. Cần thay đổi policy như thế nào?
3. Khi nào tổng hợp exception và kết thúc thất bại?

### Bài 6: timeout và loser

Race primary/replica bị timeout sau 500 ms. Primary hoàn tất sau 700 ms.

1. Caller nhận outcome nào ở mốc 500 ms?
2. Primary có tự dừng không?
3. Nếu primary là write effect, cần bảo vệ gì?

### Bài 7: freshness

Cache trả version 10 sau 5 ms, replica trả version 12 sau 25 ms.

1. anyOf chọn kết quả nào?
2. Nếu cần version mới nhất, first-completed có phù hợp không?
3. Đề xuất một policy thay thế.

### Bài 8: cancellation

Caller cancel future được trả về từ anyOf.

1. Điều đó có bảo đảm hai input future bị cancel không?
2. Vì sao cancel(true) chưa chắc dừng HTTP request?
3. Adapter cần hỗ trợ cơ chế gì?

### Đáp án tham khảo

- **Bài 1:** anyOf hoàn tất sau khoảng 10 ms với exceptional outcome của A. B vẫn tiếp tục chạy nếu không có policy hủy riêng.
- **Bài 2:** Kiểu là CompletableFuture<Object>. Kết quả có thể là String hoặc Integer. Dùng một tagged record như CandidateResult(source, value, version), hoặc một sealed result hierarchy.
- **Bài 3:** anyOf không có input trả về future chưa hoàn tất. Nếu không có ai hoàn tất nó, pipeline chờ mãi. Validate trước và trả failedFuture với IllegalArgumentException hoặc xử lý empty case theo nghiệp vụ.
- **Bài 4:** Dùng allOf rồi đọc từng future để tạo báo cáo; dùng anyOf cho first-completed cache/replica. allOf chỉ là barrier nên kiểu trả về là Void, caller giữ reference từng future.
- **Bài 5:** Không. Exception đầu tiên có thể thắng anyOf. Dùng first-success policy: ghi nhận lỗi, chờ các candidate còn lại và hoàn tất thành công khi có một candidate normal; chỉ exceptional khi tất cả đều lỗi.
- **Bài 6:** Caller nhận TimeoutException. Primary không tự dừng vì timeout của aggregate không cancel input. Với write effect, dùng idempotency key ổn định, query/reconcile outcome và cancellation API nếu provider hỗ trợ.
- **Bài 7:** anyOf chọn cache version 10 vì hoàn tất trước. Nếu cần version mới nhất, phải chờ các nguồn cần thiết hoặc áp dụng freshness/consistency policy có deadline; có thể lấy nhiều kết quả rồi chọn version cao nhất.
- **Bài 8:** Không. Cancel aggregate không tự lan sang input. CompletableFuture cancellation không bảo đảm interrupt công việc nền hoặc abort request server. Adapter cần cancellation token/request handle và semantics hủy riêng; vẫn phải xử lý unknown outcome.

## Tổng kết

CompletableFuture.anyOf tạo một future kết hợp hoàn tất khi một input future hoàn tất đầu tiên. Kết quả đó có thể là giá trị bình thường, exception hoặc cancellation; API không chờ first-success, không chọn dữ liệu mới nhất và không tự hủy các candidate thua cuộc. Kiểu trả về là CompletableFuture<Object> vì các input có thể khác kiểu; hãy chuẩn hóa kết quả hoặc dùng tagged record để tránh ép kiểu mù quáng. anyOf khác allOf: một bên chờ một completion, bên kia chờ tất cả. applyToEither và thenCombine có semantics kết hợp riêng. Tập input rỗng cần được xử lý trước vì anyOf không có candidate trả về future chưa hoàn tất. Khi triển khai timeout, fallback hoặc hedged request, phải quản lý loser work, freshness, idempotency và unknown outcome. Chọn đúng giữa first-completed, first-successful và all-completed mới giúp graph vừa giảm latency vừa giữ correctness.
