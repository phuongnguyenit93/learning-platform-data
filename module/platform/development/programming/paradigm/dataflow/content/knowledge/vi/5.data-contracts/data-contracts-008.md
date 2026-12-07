# Biểu diễn lỗi như tín hiệu riêng hoặc dữ liệu có kiểu

## Mục tiêu bài học

Trong **Dataflow Programming**, dữ liệu di chuyển giữa các nút theo những hợp đồng xác định: kiểu giá trị, điều kiện đầu vào, kết quả đầu ra và quy tắc thực thi. Nhưng không phải mọi dữ liệu đến nút đều hợp lệ; một nút cũng có thể gặp lỗi I/O, timeout hoặc lỗi lập trình. Thiết kế tốt phải trả lời câu hỏi: **khi một bước không thể tạo kết quả bình thường, lỗi đi đâu và downstream phải hiểu nó như thế nào?**

Bài học thuộc chương **Dữ liệu và hợp đồng** tập trung vào hai cách thể hiện phổ biến:

1. **Lỗi là tín hiệu riêng (error signal):** kênh thực thi thông báo một tác vụ hoặc luồng đã thất bại, thường kết thúc đường xử lý hiện tại.
2. **Lỗi là dữ liệu có kiểu (typed error as data):** nút tạo một giá trị kết quả tường minh, chẳng hạn `Result<Success, Failure>` hoặc `Either<Error, Value>`; downstream có thể phân nhánh và tiếp tục xử lý các phần tử khác.

Hai cách không loại trừ nhau. Một hệ thống thường dùng **dữ liệu có kiểu** cho bản ghi bị từ chối theo nghiệp vụ và **tín hiệu lỗi** cho tình huống không thể vận hành an toàn. Ngoài ra, lỗi có thể được định tuyến vào **cạnh/nhánh lỗi riêng** như một luồng dữ liệu phục vụ giám sát hoặc cách ly.

Sau bài này, người học có thể:

- Phân biệt **bản ghi không hợp lệ**, **lỗi kỹ thuật có thể phục hồi** và **lỗi nghiêm trọng**.
- Mô tả chính xác ngữ nghĩa `onNext`, `onError`, `onComplete` của Reactive Streams và exceptional completion của `CompletableFuture`.
- Thiết kế hợp đồng `Result`/`Either` hoặc luồng đầu ra phụ cho bản ghi bị từ chối, giữ đầy đủ định danh và nguyên nhân.
- Chọn điểm retry, timeout, dead-letter sink và chính sách backpressure cho từng nhánh.
- Bảo toàn tương quan giữa dữ liệu thành công và dữ liệu lỗi khi fan-out/fan-in, xử lý song song hoặc phân tán.
- Viết mã Java 17+ thể hiện hai cách báo lỗi và tránh các lỗi thường gặp khi chuyển exception thành dữ liệu.

## 1. Vì sao lỗi phải nằm trong hợp đồng dữ liệu?

Xét pipeline xử lý đơn hàng:

~~~mermaid
flowchart LR
    S["Source: nhận đơn hàng"] --> P["Parse JSON"]
    P --> V["Validate"]
    V --> E["Enrich: tra cứu thông tin"]
    E --> K["Sink: lưu đơn hợp lệ"]
~~~

Trong thực tế:

- Một bản tin đến với trường `amount` là chuỗi `"abc"` nên không chuyển được thành số.
- Một bản tin hợp lệ về kiểu nhưng `amountCents` âm, trái quy tắc nghiệp vụ.
- Dịch vụ tra cứu khách hàng trả HTTP 503 tạm thời.
- Database ghi đơn hàng hết kết nối.
- Trong mã nguồn xảy ra `NullPointerException` vì một nhánh chưa xử lý trường hợp `null`.

Nếu mọi tình huống đều ném cùng một exception rồi làm hỏng toàn bộ luồng, một bản ghi bẩn có thể ngăn hàng nghìn bản ghi tốt phía sau. Nếu mọi exception đều bị bắt và biến thành “dữ liệu lỗi” rồi tiếp tục vô điều kiện, ta có thể che giấu lỗi cấu hình, lỗi logic, mất dữ liệu hoặc hỏng tính nhất quán.

Vì thế **ngữ nghĩa của lỗi** là một phần của hợp đồng cạnh/nút, tương tự schema và định dạng dữ liệu.

### Phân loại trước khi chọn đường đi

| Tình huống | Bản chất | Chính sách thường phù hợp |
|---|---|---|
| Thiếu trường bắt buộc, sai định dạng, vi phạm rule nghiệp vụ | **Dữ liệu bị từ chối**; pipeline vẫn có thể xử lý bản ghi khác | Kết quả `Rejected` có kiểu, nhánh lỗi hoặc quarantine |
| HTTP 429, timeout có giới hạn, kết nối tạm thời mất | **Lỗi kỹ thuật có thể phục hồi** | Retry/backoff có giới hạn; nếu hết retry, chuyển theo chính sách |
| Sai schema giữa hai dịch vụ, lỗi cấu hình, mất checkpoint bắt buộc | **Lỗi hệ thống cần can thiệp** | Đánh tín hiệu lỗi, dừng/phục hồi pipeline, cảnh báo |
| Lỗi lập trình, vi phạm invariant, state không nhất quán | **Lỗi nghiêm trọng hoặc bug** | Để failure hiện rõ, không tự ý gắn nhãn “bản ghi sai” |
| Người dùng hủy thao tác, hết hạn subscription, pipeline kết thúc bình thường | **Điều khiển vòng đời** | Hủy/hoàn tất theo contract; không mặc định là lỗi nghiệp vụ |

Phân loại mang tính **ngữ cảnh**: ví dụ, “không tìm thấy khách hàng” có thể là bản ghi bị từ chối ở hệ thống A, nhưng là trạng thái bình thường `NotFound` ở hệ thống B. Hợp đồng phải mô tả rõ quy tắc thay vì suy đoán từ tên exception.

## 2. Cách 1: lỗi là tín hiệu riêng

**Error signal** là một thông báo thuộc **giao thức thực thi**: bước xử lý không thể hoàn tất thành công. Nó thường đi trên đường điều khiển, khác với token dữ liệu nghiệp vụ.

Ở một pipeline tương tự Reactive Streams:

~~~mermaid
flowchart LR
    S["Publisher"] --> T["Transform"]
    T -->|"onNext(value)"| K["Subscriber"]
    T -.->|"onError(cause)"| X["Báo lỗi và kết thúc subscription"]
    T -.->|"onComplete()"| D["Hoàn tất bình thường"]
~~~

### Hợp đồng của Reactive Streams

Một `Subscriber` có thể nhận:

- `onSubscribe(subscription)`: nhận đối tượng điều khiển subscription.
- `onNext(value)`: nhận một phần tử dữ liệu, trong phạm vi demand đã yêu cầu.
- `onError(throwable)`: nhận **tín hiệu kết thúc bất thường**.
- `onComplete()`: nhận **tín hiệu kết thúc bình thường**.

Với một subscription, sau khi nhận `onError` hoặc `onComplete`, subscriber **không được nhận thêm `onNext` hay một terminal signal nữa** từ subscription đó. `onError` không có nghĩa “một bản ghi vừa sai rồi luồng cứ tiếp tục bình thường”.

~~~text
Hợp lệ:   onNext(A) -> onNext(B) -> onComplete()
Hợp lệ:   onNext(A) -> onError(timeout)
Không hợp lệ trên cùng subscription:
          onNext(A) -> onError(timeout) -> onNext(B)
~~~

Thông tin lỗi có thể được dùng để ghi log, phát cảnh báo, kích hoạt restart/re-subscription hoặc chọn một nguồn thay thế. Tuy nhiên, **bản thân một tín hiệu `onError` là terminal**; không thể biến nó thành “notification có thể bỏ qua” bằng cách để subscriber tiếp tục nhận trên cùng subscription đã lỗi.

### CompletableFuture thể hiện lỗi bằng trạng thái hoàn tất

`CompletableFuture<T>` có thể:

- Hoàn tất thành công với một giá trị `T`.
- Hoàn tất bất thường (exceptionally completed) với nguyên nhân lỗi.
- Bị hủy theo cơ chế cancellation.

Ví dụ:

~~~java
CompletableFuture<Long> amount =
    CompletableFuture.supplyAsync(() -> loadAmountCents());

CompletableFuture<Long> doubled =
    amount.thenApply(value -> value * 2);

// Nếu loadAmountCents() ném exception,
// thenApply không chạy và doubled cũng hoàn tất bất thường.
doubled.join(); // Có thể ném CompletionException.
~~~

`thenApply` chỉ chạy bình thường khi stage trước thành công. Nếu upstream thất bại, các stage phụ thuộc sẽ thường chuyển trạng thái bất thường và không thực thi phép tính bình thường. Không vì thế mà tất cả các nhánh độc lập khác tự động bị hủy.

| API `CompletableFuture` | Tác dụng | Điểm cần nhớ |
|---|---|---|
| `thenApply` / `thenCompose` | Tiếp tục đường thành công | Bỏ qua phép biến đổi thường nếu upstream thất bại |
| `whenComplete` | Quan sát kết quả hoặc exception | **Không tự phục hồi** exception gốc |
| `exceptionally` | Trả giá trị thay thế khi lỗi | Biến future thất bại thành future thành công nếu handler trả bình thường |
| `handle` | Chuyển đổi cả kết quả lẫn lỗi | Có thể ánh xạ sang kiểu `Outcome<T>` |
| `allOf` | Chờ nhiều future | Nếu có future thất bại, future tổng cũng hoàn tất bất thường; không phải giao dịch |
| `join` | Chờ kết quả | Có thể ném `CompletionException`; chú ý khi log nguyên nhân |

**Ưu điểm của error signal:** làm rõ sự cố có thể ảnh hưởng toàn pipeline; tương thích trực tiếp với API async, exception handling và circuit breaker; tránh tạo kết quả nghiệp vụ giả sau thất bại.

**Giới hạn:** nếu dùng terminal error cho lỗi dữ liệu ở từng bản ghi, cả luồng có thể dừng vì một phần tử bẩn, và các phần tử tốt chưa xử lý có thể mất cơ hội được xử lý trong subscription hiện tại.

## 3. Cách 2: lỗi là dữ liệu có kiểu

Thay vì “hoặc trả về `Order`, hoặc ném exception”, một nút có thể trả về **một trong những biến thể được khai báo trong kiểu kết quả**:

~~~text
parseAndValidate : RawOrder -> Outcome<Order>

Outcome<Order> =
    Accepted(order)
  | Rejected(eventId, errorCode, reason)
~~~

Hai biến thể đều là **giá trị dữ liệu hợp lệ** của pipeline. Một bản ghi bị từ chối không buộc toàn bộ stream phải nhận `onError`.

~~~mermaid
flowchart LR
    S["Source: RawOrder"] --> V["Validate: Outcome<Order>"]
    V -->|"Accepted"| P["Transform: xử lý đơn"]
    V -->|"Rejected"| R["Sink: lưu bản ghi bị từ chối"]
    P --> K["Sink: lưu đơn hợp lệ"]
~~~

Ở đây, nhánh `Rejected` có thể là **cạnh lỗi riêng**, nhưng nội dung truyền trên cạnh đó vẫn là **dữ liệu có kiểu**, không phải terminal `onError` của giao thức Reactive Streams.

### Chọn kiểu kết quả

Một số mô hình thường dùng:

| Mô hình | Hình dạng | Khi hữu ích |
|---|---|---|
| `Result<T, E>` hoặc `Either<E, T>` | Thành công **hoặc** lỗi | Các phép biến đổi có thể thất bại có kiểm soát |
| `Option<T>` / `Optional<T>` | Có hoặc không có kết quả | Thiếu dữ liệu là trạng thái bình thường; không cần nguyên nhân lỗi |
| `Validation<T, E>` | Hợp lệ hoặc một/tập lỗi | Muốn trả nhiều lỗi validation trên cùng bản ghi |
| `Outcome<T>` với nhiều biến thể | Accepted, Rejected, RetryableFailure… | Cần quyết định đường đi theo mã lỗi/khả năng phục hồi |
| **Side output** | Luồng chính và luồng bị từ chối | Cần sink/retention/metric khác nhau cho từng nhánh |

Tên lớp chỉ là quy ước; điều thiết yếu là **hợp đồng có thể phân biệt trường hợp bằng kiểu hoặc discriminator rõ ràng**. Không nên sử dụng `null`, chuỗi `"ERROR"` hoặc số âm đặc biệt để mã hóa lỗi khi giá trị đó có thể xung đột dữ liệu hợp lệ.

### Hợp đồng cho một bản ghi lỗi

Ví dụ biểu diễn lỗi dưới dạng dữ liệu JSON:

~~~json
{
  "schemaVersion": 1,
  "eventId": "order-42",
  "source": "orders-api",
  "stage": "validate",
  "category": "VALIDATION",
  "code": "INVALID_AMOUNT",
  "message": "amountCents must be positive",
  "retryable": false,
  "attempt": 1,
  "occurredAt": "2026-12-06T10:30:00Z",
  "inputRef": "orders/raw/order-42"
}
~~~

Các trường đáng cân nhắc:

- **`eventId` và `inputRef`**: xác định nguồn dữ liệu để đối soát hoặc xử lý lại.
- **`stage` và `code`**: chỉ ra nút nào và loại lỗi nào tạo kết quả; mã lỗi ổn định cho xử lý tự động.
- **`category`, `retryable`, `attempt`**: giúp downstream phân loại retry, cách ly hoặc cảnh báo.
- **`schemaVersion`**: cho phép thay đổi hợp đồng lỗi có kiểm soát.
- **`occurredAt`, `traceId`, `correlationId`, `partition/offset`** (khi có): dùng để truy vết và liên hệ bản ghi nguồn.

Đây là **minh họa schema**, không phải một đặc tả bắt buộc. Chỉ lưu thông tin cần cho việc xử lý lỗi; không tự đưa toàn bộ payload, password, token truy cập, dữ liệu định danh nhạy cảm hoặc stack trace nội bộ ra kênh lỗi. Có thể dùng mã tham chiếu `inputRef` để lấy dữ liệu gốc từ kho có kiểm soát quyền truy cập.

### Khi nào nên dùng giá trị có kiểu?

Giả sử 100.000 bản ghi chứa 25 bản ghi sai `amountCents`. Nếu validation trả về `Accepted` hoặc `Rejected` cho từng bản ghi, downstream có thể xử lý **99.975 bản ghi hợp lệ** và đưa **25 bản ghi bị từ chối** vào kho quarantine để sửa sau. Dấu hiệu “bị từ chối” là **kết quả nghiệp vụ bình thường của phép validation**, không nhất thiết là sự cố khiến scheduler phải hủy toàn bộ job.

Ngược lại, nếu toàn bộ schema của source đột nhiên thay đổi ngoài hợp đồng, tỷ lệ lỗi tăng vọt, đó có thể là **sự cố tương thích hệ thống** cần cảnh báo và dừng/giới hạn nguồn theo ngưỡng đã đặt.

## 4. Java 17+: kết quả có kiểu cho validation từng bản ghi

Ví dụ dưới đây dùng `sealed interface` và `record` có sẵn trong Java 17. Mỗi lần gọi `validate` luôn trả về một giá trị thuộc kiểu `Outcome<Order>`. Exception từ chuyển đổi chuỗi được xử lý thành `Rejected` vì đó là một **lỗi dữ liệu được dự kiến trước**.

~~~java
import java.util.List;

public class TypedErrorDemo {
    record RawOrder(String eventId, String amountCents) {}
    record Order(String eventId, long amountCents) {}

    sealed interface Outcome<T>
        permits Accepted, Rejected, TechnicalFailure {}

    record Accepted<T>(String eventId, T value)
        implements Outcome<T> {}

    record Rejected<T>(String eventId, String code, String reason)
        implements Outcome<T> {}

    record TechnicalFailure<T>(
        String eventId, String code, boolean retryable
    ) implements Outcome<T> {}

    static Outcome<Order> validate(RawOrder raw) {
        if (raw.eventId() == null || raw.eventId().isBlank()) {
            return new Rejected<>(
                raw.eventId(), "MISSING_ID", "eventId is required");
        }

        final long amount;
        try {
            amount = Long.parseLong(raw.amountCents());
        } catch (NumberFormatException ex) {
            return new Rejected<>(
                raw.eventId(), "INVALID_AMOUNT", "amount must be an integer");
        }

        if (amount <= 0) {
            return new Rejected<>(
                raw.eventId(), "INVALID_AMOUNT", "amount must be positive");
        }
        return new Accepted<>(
            raw.eventId(), new Order(raw.eventId(), amount));
    }

    public static void main(String[] args) {
        List<RawOrder> source = List.of(
            new RawOrder("o-01", "12000"),
            new RawOrder("o-02", "abc"),
            new RawOrder("o-03", "-50"),
            new RawOrder("o-04", "8000")
        );

        for (RawOrder raw : source) {
            Outcome<Order> outcome = validate(raw);

            if (outcome instanceof Accepted<?> success) {
                // Sink thành công: demo bằng console.
                System.out.println("ACCEPTED " + success.value());
            } else if (outcome instanceof Rejected<?> rejected) {
                // Sink lỗi dữ liệu: demo bằng console.
                System.out.printf("REJECTED %s %s%n",
                    rejected.eventId(), rejected.code());
            }
        }
    }
}
~~~

Chạy:

~~~text
javac TypedErrorDemo.java
java TypedErrorDemo
~~~

Kết quả mong đợi:

~~~text
ACCEPTED Order[eventId=o-01, amountCents=12000]
REJECTED o-02 INVALID_AMOUNT
REJECTED o-03 INVALID_AMOUNT
ACCEPTED Order[eventId=o-04, amountCents=8000]
~~~

**Vì sao đây là dữ liệu có kiểu?** Cả thành công và thất bại validation đều là giá trị của `Outcome<Order>`. Đồ thị có thể đếm, gắn nhãn, ghi và phân tích từng trường hợp. Mã gọi không cần bắt exception cho các dữ liệu sai đã được nhận diện bằng contract.

Không nên bắt `Exception` hoặc `Throwable` bao quanh toàn bộ `validate` rồi trả `Rejected` cho mọi lỗi: làm vậy có thể biến bug, lỗi bộ nhớ và lỗi hệ thống thành “bản ghi không hợp lệ” giả. Phạm vi `try/catch` ở ví dụ chỉ bao trùm phép chuyển chuỗi với lỗi đã biết.

### Khi một bản ghi có nhiều lỗi

Nếu mỗi trường có thể vi phạm nhiều quy tắc, `Rejected` có thể chứa `List<ValidationIssue>` thay cho một `reason`:

~~~java
record ValidationIssue(String field, String code, String message) {}
record RejectedOrder(String eventId, List<ValidationIssue> issues) {}
~~~

Chẳng hạn một đơn vừa thiếu `customerId` vừa có `amountCents` âm sẽ có hai issue. Cần quy định rõ validation muốn **tích lũy tất cả lỗi** hay **dừng ở lỗi đầu tiên**; lựa chọn này ảnh hưởng UX, số lần sửa lại dữ liệu và chi phí kiểm tra.

## 5. CompletableFuture: chuyển exceptional completion thành kết quả có kiểu

`CompletableFuture` mang hai kênh kết quả về mặt ngữ nghĩa: **giá trị thành công** và **lý do hoàn tất bất thường**. Khi muốn một bước bất đồng bộ phát ra `Outcome<T>` cho **những lỗi kỹ thuật đã được phân loại**, có thể dùng `handle`:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeoutException;

// Giả sử các record và validate(...) ở TypedErrorDemo.
CompletableFuture<TypedErrorDemo.Outcome<TypedErrorDemo.Order>> result =
    CompletableFuture.supplyAsync(
        () -> new TypedErrorDemo.RawOrder("o-05", "9000"))
    .<TypedErrorDemo.Outcome<TypedErrorDemo.Order>>handle((raw, error) -> {
        if (error != null) {
            Throwable cause = error instanceof CompletionException
                && error.getCause() != null ? error.getCause() : error;
            if (cause instanceof TimeoutException) {
                // Timeout đã được chính sách chấp nhận làm dữ liệu lỗi.
                return new TypedErrorDemo.TechnicalFailure<>(
                    "o-05", "SOURCE_TIMEOUT", true);
            }
            // Bug/lỗi không dự kiến vẫn làm future thất bại.
            throw new CompletionException(cause);
        }
        return TypedErrorDemo.validate(raw);
    });
~~~

Trong ví dụ, `TechnicalFailure` là biến thể đã được khai báo trong `TypedErrorDemo`, tách biệt với `Rejected` cho lỗi dữ liệu. Chỉ timeout đã được quy định trong chính sách mới trở thành **dữ liệu lỗi có kiểu**; ngoại lệ khác vẫn làm future hoàn tất bất thường. Nhánh `supplyAsync` hiện trả dữ liệu mẫu để minh họa cách nối API; khi thay bằng source I/O thực tế, lỗi timeout có thể xuất hiện trong `handle`. Nếu `handle` tự ném exception, future kết quả cũng hoàn tất bất thường.

### Phân biệt quan sát lỗi với phục hồi lỗi

~~~java
// Quan sát lỗi; vẫn giữ exceptional completion của future ban đầu.
CompletableFuture<Order> observed =
    loadOrderAsync().whenComplete((value, error) -> {
        if (error != null) logFailure(error);
    });

// Phục hồi bằng giá trị thay thế (nếu chính sách cho phép).
CompletableFuture<Order> fallback =
    loadOrderAsync().exceptionally(error -> cachedOrder());
~~~

Ở đây `loadOrderAsync`, `logFailure` và `cachedOrder` là các hàm minh họa, không phải API có sẵn của JDK. Không dùng `exceptionally` để âm thầm trả một đơn hàng rỗng, tổng tiền bằng 0 hoặc dữ liệu cũ mà không thể hiện cho downstream biết rằng kết quả là fallback.

Nếu hai nhánh chạy song song và một nhánh thất bại, `CompletableFuture.allOf(a, b)` có thể hoàn tất bất thường nhưng **không tự rollback side effect** đã xảy ra ở nhánh còn lại. Cần thiết kế transaction, hành động bù hoặc hợp đồng kết quả từng nhánh khi nghiệp vụ yêu cầu nhất quán.

## 6. Reactive Streams: `onError` và lỗi ở từng phần tử

Trong Reactive Streams, `onError` là một **terminal signal**. Nếu một phép `map` ném exception làm publisher phát `onError`, subscription hiện tại sẽ kết thúc; các phần tử tiếp theo không tiếp tục đi qua luồng đó theo cách thông thường.

~~~text
Source    --onNext(A)--> map --onNext(A')--> Sink
Source    --onNext(B)--> map --onError(e)--> Sink (kết thúc)
Source    --onNext(C)--> ... (không còn được xử lý qua subscription đã lỗi)
~~~

### Cách không phù hợp cho lỗi dữ liệu dự kiến

~~~java
Flux<Long> amounts = Flux.just("12000", "abc", "8000")
    .map(Long::parseLong);

// "abc" gây NumberFormatException; luồng kết thúc bằng onError.
~~~

Nếu mục tiêu là **giữ lại bản ghi hợp lệ sau `"abc"`**, hãy cho bước validation trả `Outcome`:

~~~java
import reactor.core.publisher.Flux;

Flux<TypedErrorDemo.Outcome<TypedErrorDemo.Order>> outcomes =
    Flux.just(
        new TypedErrorDemo.RawOrder("o-01", "12000"),
        new TypedErrorDemo.RawOrder("o-02", "abc"),
        new TypedErrorDemo.RawOrder("o-03", "8000")
    ).map(TypedErrorDemo::validate);

outcomes.subscribe(
    item -> System.out.println("DATA: " + item),
    error -> System.err.println("FATAL STREAM ERROR: " + error),
    () -> System.out.println("Completed")
);
~~~

Đoạn này sử dụng **Project Reactor** (`reactor-core` phải có trong dependency) và các kiểu ở ví dụ `TypedErrorDemo`. Cả ba phần tử được phát bằng `onNext(Outcome)`; bản ghi `o-02` mang giá trị `Rejected`. Cuối luồng, nếu không có lỗi kỹ thuật khác, subscriber nhận `onComplete`. Mỗi kết quả vẫn được phân loại trong sink hoặc một bước định tuyến riêng.

### Phục hồi bên trong từng phần tử bất đồng bộ

Một lỗi phát sinh khi xử lý **một** phần tử sẽ dễ được giới hạn phạm vi nếu được bắt bên trong publisher con của phần tử đó:

~~~java
Flux<Outcome<Order>> results = source
    .flatMapSequential(raw ->
        enrichAsync(raw)                // Mono<Order> cho từng RawOrder
            .map(order -> (Outcome<Order>) new Accepted<>(
                raw.eventId(), order))
            .onErrorResume(KnownInvalidDataException.class, error ->
                Mono.just(new Rejected<Order>(
                    raw.eventId(), "INVALID_CUSTOMER", "customer not found"))),
        8 // Giới hạn số publisher con đang xử lý đồng thời.
    );
~~~

Đây là **pseudocode dựa trên API Reactor**: `source`, `enrichAsync`, `KnownInvalidDataException` và các kiểu `Outcome` được giả định đã khai báo trong ứng dụng. Việc lựa chọn `KnownInvalidDataException` phải đúng với contract nghiệp vụ; lỗi timeout, mất kết nối hay lỗi hệ thống vẫn cần chính sách riêng.

**Tại sao đặt `onErrorResume` bên trong `flatMapSequential`?** Khi một publisher con bị lỗi loại đã dự kiến, ta có thể thay thế **kết quả của riêng phần tử đó** bằng `Rejected`; publisher ngoài tiếp tục xử lý các phần tử khác. Nếu đặt `onErrorResume` bên ngoài toàn bộ pipeline, một lỗi terminal của nguồn tổng thường khiến Reactor chuyển sang **publisher thay thế** và kết thúc đường nguồn cũ, chứ không “bỏ qua một phần tử rồi tiếp tục từ chính nguồn đã chết”.

`flatMapSequential` có thể xử lý nhiều phần tử đồng thời nhưng phát kết quả theo thứ tự nguồn. Điều này có thể cần buffer khi phần tử trước chậm. Nếu thứ tự đầu ra không quan trọng, `flatMap` có thể phù hợp hơn; nếu cần xử lý lần lượt, cân nhắc `concatMap`.

### `onErrorResume`, `onErrorContinue` và `materialize`

| Công cụ Reactor | Tác dụng chính | Rủi ro khi hiểu sai |
|---|---|---|
| `doOnError` | Quan sát/log lỗi | Không phục hồi, không tiếp tục sau terminal error |
| `onErrorResume` | Chuyển sang publisher thay thế khi lỗi | Đặt ở ngoài có thể chấm dứt nguồn cũ, bỏ các phần tử còn lại |
| `onErrorReturn` | Phát giá trị thay thế rồi hoàn tất | Dễ che lỗi bằng giá trị giả nếu không kèm metadata |
| `onErrorContinue` | Cho phép một số operator tương thích bỏ phần tử gây lỗi | Hành vi theo operator, dễ khó dự đoán và ảnh hưởng upstream; nên hạn chế |
| `materialize` | Biến `onNext/onError/onComplete` thành các đối tượng `Signal` | Lỗi terminal trở thành **một signal-data cuối**, không tự làm nguồn phục hồi |
| `dematerialize` | Chuyển đối tượng `Signal` về tín hiệu luồng | Khôi phục ngữ nghĩa terminal của tín hiệu lỗi |

Ví dụ, `materialize()` giúp **quan sát hoặc lưu trữ tín hiệu luồng như dữ liệu**:

~~~java
Flux.just("A", "B")
    .concatWith(Mono.error(new IllegalStateException("upstream failed")))
    .materialize()
    .subscribe(signal -> System.out.println(signal.getType()));
~~~

Luồng sau `materialize` có thể phát các đối tượng `Signal` mô tả `onNext(A)`, `onNext(B)` rồi `onError`; sau đó hoàn tất bình thường ở mức luồng materialized. **Dữ liệu từ upstream không tự chạy tiếp sau sự cố terminal.** Vì vậy `materialize` khác hẳn `Result` theo từng bản ghi: một cái biểu diễn **tín hiệu của giao thức**, cái còn lại biểu diễn **trạng thái kết quả từng phép xử lý**.

## 7. Nhánh lỗi riêng: side output, quarantine và dead-letter sink

Một graph có thể tách thành nhiều đường đi:

~~~mermaid
flowchart TD
    S["Source<br/>RawOrder + eventId"] --> P["Parse và validate"]
    P -->|"Accepted<Order>"| E["Enrich"]
    P -->|"Rejected<RawOrder>"| Q["Quarantine sink"]
    E -->|"Accepted<EnrichedOrder>"| K["Business sink"]
    E -->|"Known recoverable failure"| R["Retry có giới hạn"]
    R -->|"Thành công"| K
    R -->|"Hết retry"| D["Dead-letter sink"]
    E -.->|"Lỗi nghiêm trọng / onError"| A["Alert, pause/restart"]
~~~

**Side output** là một cổng/nhánh dữ liệu khác với đầu ra chính. **Dead-letter sink/queue (DLQ)** là đích lưu những bản ghi không thể xử lý theo chính sách hiện tại. “Lỗi từ side output” và “tín hiệu `onError`” không đồng nghĩa: một side output thường tiếp tục hoạt động và phát nhiều bản ghi lỗi như dữ liệu.

Trong hệ hỗ trợ cổng đa đầu ra, một bước parse có thể phát `Accepted` ra cổng chính và `Rejected` ra cổng lỗi. Trong Java/Reactor thông thường, có thể dùng một luồng `Outcome` rồi định tuyến theo kiểu; khi tạo hai subscription riêng, phải xét lại đặc tính hot/cold và khả năng **đọc hoặc gọi nguồn hai lần**. Không tự tiện `filter` rồi `subscribe` hai lần vào một luồng cold mà giả định source chỉ chạy một lần.

### Hợp đồng của nhánh lỗi

| Thuộc tính | Cần xác định |
|---|---|
| **Chủ sở hữu** | Ai xem xét/quản lý bản ghi bị từ chối? |
| **Schema** | Mã lỗi nào ổn định, có version và hướng dẫn sửa thế nào? |
| **Bảo mật** | Payload nào được giữ, mã hóa, ẩn hoặc chỉ tham chiếu? |
| **Độ bền** | Ghi đến đâu mới được xác nhận đã xử lý nguồn? |
| **Retention** | Giữ bản ghi lỗi bao lâu, ai có quyền xem và xóa? |
| **Replay** | Sửa dữ liệu/hợp đồng rồi phát lại bằng eventId nào? |
| **Thứ tự** | Lỗi và thành công có cần đối soát theo eventId/partition/window? |
| **Tải** | Sink lỗi chậm hoặc hỏng thì upstream sẽ làm gì? |

Khi batch cần xử lý đủ mọi bản ghi, có thể lập báo cáo đối soát:

~~~text
received = accepted + rejected + pending + explicitlyDiscarded
~~~

Đẳng thức là một **bất biến thiết kế** cho một tập sự kiện đã định danh, tránh đếm trùng theo attempt. Phải xác định rõ thời điểm chốt snapshot: nếu còn bản ghi đang retry hoặc đang được sink xác nhận, không thể tự cho rằng mọi input đã chuyển sang accepted/rejected.

### Không đánh mất lỗi ở điểm fan-in

Giả sử một nút chờ cả kết quả thanh toán và kết quả kiểm tra gian lận cho cùng `orderId`:

~~~text
order-7 -> Payment: Accepted
order-7 -> Risk: Rejected
~~~

Nếu chỉ lọc các `Accepted` ở từng nhánh rồi dùng `zip` theo vị trí, kết quả `Rejected` có thể làm luồng thiếu phần tử và **ghép sai những bản ghi tiếp theo**. Thiết kế đúng phải giữ `orderId`/`correlationId` và chọn chính sách hợp nhất theo khóa: chờ đủ outcome, reject ngay, timeout hoặc phát trạng thái pending có định nghĩa.

Trong stream có dữ liệu đến muộn, cần thêm window/watermark/TTL để tránh giữ state mãi. Nếu “sai một nhánh nghĩa là sai toàn giao dịch”, phải chỉ rõ bên nào đóng transaction và tác dụng phụ đã xảy ra trước đó được rollback/bù trừ như thế nào.

## 8. Retry là chính sách xử lý lỗi, không phải một kiểu lỗi

**Retry** là quyết định thử lại thao tác sau lỗi được đánh giá có thể phục hồi, không phải phản ứng mặc định cho mọi failure. Hãy phân biệt:

1. **Validation lỗi:** `amountCents = -10` sẽ vẫn sai sau 100 lần chạy; nên chuyển `Rejected` thay vì retry.
2. **Lỗi tạm thời:** HTTP 503 có thể hết sau một khoảng ngắn; retry với backoff và giới hạn số lần có thể hợp lý.
3. **Lỗi không chắc đã thất bại:** lệnh ghi database timeout nhưng có thể đã commit; retry có nguy cơ tạo bản ghi trùng.
4. **Lỗi hệ thống kéo dài:** sai thông tin xác thực hoặc schema không tương thích; retry liên tục chỉ gây tăng tải và che sự cố.

### Quy tắc retry thực tế

- **Giới hạn attempts và thời gian:** có ngân sách retry, không làm pipeline kẹt vô hạn.
- **Backoff và jitter:** tránh hàng nghìn worker retry cùng một thời điểm.
- **Idempotency key:** dùng eventId và định danh thao tác để retry không nhân đôi tác dụng phụ.
- **Phân loại mã lỗi:** không retry mọi lỗi HTTP, mọi exception hoặc mọi kết quả `Rejected`.
- **Ghi attempt, stage và nguyên nhân cuối:** giúp biết lỗi lặp ở bước nào.
- **Giới hạn concurrency:** tránh retry storm làm sink quá tải.
- **Khi hết retry:** đưa vào typed failure/DLQ hoặc phát terminal signal theo contract; không tự ý bỏ sự kiện.

Trong một số mô hình, retry còn có thể **làm thay đổi thứ tự quan sát được**: bản ghi thứ hai thành công trong khi bản ghi thứ nhất đang retry. Nếu downstream đòi thứ tự theo khóa, cần giữ tuần tự cho khóa đó hoặc đặt protocol version/sequence để xử lý out-of-order.

## 9. Backpressure trên cả đường thành công và đường lỗi

Giả sử source phát **1.000 bản ghi/giây**, trong đó **20%** bị từ chối. Nhánh lỗi nhận khoảng **200 bản ghi/giây**, nhưng quarantine sink chỉ lưu được **50 bản ghi/giây**. Nếu không điều tiết hoặc giới hạn bộ đệm, backlog ở nhánh lỗi tăng khoảng:

~~~text
(200 - 50) × 60 = 9.000 bản ghi sau 60 giây
~~~

Một đường thành công vẫn chạy nhanh **không làm cho nhánh lỗi tự động an toàn**. Với fan-out, một nhánh chậm có thể ảnh hưởng toàn pipeline tùy cách broadcast, phân vùng, buffering và chính sách backpressure. Muốn không mất dữ liệu, phải xác định cơ chế lưu bền, dung lượng bộ đệm và cách nguồn giảm tốc khi sink lỗi chậm.

| Tình huống | Lựa chọn thường gặp | Điều cần cân nhắc |
|---|---|---|
| Quarantine sink chậm ngắn hạn | Bounded buffer + backpressure | Latency và lượng dữ liệu đang chờ |
| Tỷ lệ invalid tăng đột biến | Alert, giới hạn nguồn, dừng batch theo ngưỡng | Không tự động tiếp tục như bình thường trước lỗi schema diện rộng |
| DLQ cần chịu tải đột biến | Durable broker/queue có giới hạn và giám sát lag | Chi phí, retention, replay, xác nhận ghi |
| Một nhánh xử lý nhiều sự kiện cùng khóa | Giữ ordering hoặc keyed partition | Hot key gây nghẽn |
| Lỗi kỹ thuật được retry | Retry budget + concurrency limit | Không làm nghẽn các bản ghi thành công |

Trong Reactive Streams, `request(n)` biểu diễn nhu cầu nhận từ upstream, giúp điều tiết số phần tử phát vào subscriber. Nhưng **không đủ** để chứng minh rằng mọi DB call, batch buffer, retry queue và fan-out side sink đều được giới hạn. Cần xét toàn bộ đồ thị và các nơi giữ dữ liệu.

## 10. Bảo đảm giao hàng, checkpoint và hiệu ứng bên ngoài

Xử lý lỗi không chỉ là phân loại exception: một failure có thể xảy ra **giữa lúc ghi sink và lúc xác nhận nguồn**.

~~~text
1. Source gửi event-42
2. Sink lưu event-42 thành công
3. Mất kết nối trước khi có acknowledgment
4. Runtime retry event-42
5. Sink có thể nhận event-42 lần thứ hai
~~~

Các khái niệm cần phân biệt:

- **At-most-once:** có thể mất dữ liệu khi xảy ra lỗi.
- **At-least-once:** cố xử lý lại khi chưa xác nhận; có thể xuất hiện duplicate.
- **Exactly-once effect:** kết quả cuối cùng quan sát được như mỗi event có hiệu lực đúng một lần; cần kết hợp source checkpoint/offset, state và sink transaction/idempotency phù hợp.

Lưu một bản ghi `Rejected` cũng là một **side effect**. Nếu source phát lại sau timeout, quarantine sink có thể nhận lỗi đó hai lần. Nên thiết kế khóa khử trùng lặp chẳng hạn `(eventId, stage, code, schemaVersion)`, cân nhắc nghiệp vụ và lịch sử xử lý; cùng eventId ở nhiều attempt có thể cần ghi lại attempt để chẩn đoán mà không đếm thành hai sự kiện lỗi độc lập.

Một stage có thể thực hiện đồng thời hai sink: một sink chính và một sink audit. Khi một sink ghi thành công và sink kia thất bại, việc chờ cả hai future chỉ cho biết **trạng thái hoàn tất**, không cung cấp giao dịch nguyên tử giữa các hệ thống. Chọn transaction, outbox, saga/bù trừ hoặc mô hình nhất quán phù hợp với nghiệp vụ.

### “Bỏ qua bản ghi lỗi” có thể sai hợp đồng

Trong pipeline thống kê số tiền, việc bỏ những đơn không parse được có thể khiến tổng doanh thu sai mà dashboard vẫn cho thấy job thành công. Nếu nghiệp vụ chấp nhận *best effort*, cần thể hiện:

~~~text
processed = 10.000
accepted  = 9.980
rejected  = 20
status    = completed_with_rejections
~~~

Nếu chính sách yêu cầu **tất cả đơn phải hợp lệ trước khi công bố báo cáo**, batch phải được đánh dấu thất bại/cần phê duyệt dù 9.980 đơn đã xử lý; việc tiếp tục stream và việc “job nghiệp vụ thành công” là hai kết luận khác nhau.

## 11. Observability và hợp đồng xử lý sự cố

Nên theo dõi ít nhất:

| Chỉ số | Ví dụ | Ý nghĩa |
|---|---|---|
| `input_total` | Tổng event nguồn nhận | Mẫu số để đối soát |
| `accepted_total` | Số event hợp lệ | Khối lượng xử lý thành công |
| `rejected_total{code}` | Lỗi validation theo mã | Phát hiện drift/chất lượng dữ liệu |
| `stage_failures_total{stage,category}` | Lỗi kỹ thuật theo stage | Phát hiện dịch vụ bất ổn |
| `retry_total{stage,reason}` | Số lần retry | Phát hiện retry storm |
| `dlq_pending` | Backlog DLQ | Nguy cơ tắc nghẽn |
| `processing_latency` | Thời gian từ nhận đến xác nhận | Ảnh hưởng latency/timeout |
| `oldest_pending_age` | Tuổi sự kiện đang chờ lâu nhất | Phát hiện sự kiện bị kẹt |

Đối với metrics kiểu Prometheus, **không dùng `eventId` hay chuỗi exception nguyên văn làm label**, vì cardinality có thể tăng rất cao. Chỉ dùng các chiều được kiểm soát như stage, code, category; chi tiết eventId giữ trong structured log hoặc tracing theo quyền truy cập phù hợp.

**Structured log** nên có `eventId`, `traceId`, `stage`, `code`, `attempt`, `outcome`; tách message có thể hiển thị cho người vận hành khỏi stack trace chứa thông tin nội bộ. Không phát nguyên payload vào log hàng loạt vì có thể vừa làm lộ dữ liệu vừa gây nghẽn I/O.

### Contract của sự kiện lỗi phải ổn định

Nếu một dịch vụ đổi mã lỗi từ `INVALID_AMOUNT` thành `NEGATIVE_MONEY` mà không thông báo, consumer dùng code cũ có thể bỏ sót trường hợp. Do đó nên:

- Version schema và có chiến lược tương thích khi thêm/bỏ field.
- Quy định danh mục mã lỗi được phép và ý nghĩa ổn định.
- Định nghĩa chính sách cho **mã lỗi chưa biết**: quarantine, alert hoặc failure rõ ràng.
- Có contract test cho đường thành công, rejected, technical failure và completion.
- Tài liệu hóa cách replay, giới hạn retry, quyền truy cập và retention.

## 12. Lỗi thường gặp và cách khắc phục

| Cách làm dễ sai | Hậu quả | Cách xử lý |
|---|---|---|
| `catch (Exception) { return null; }` | Mất phân biệt dữ liệu không có với lỗi | Trả `Outcome` hoặc truyền error signal rõ ràng |
| Ném exception cho mọi bản ghi vi phạm rule | Một phần tử làm chết cả stream | Trả `Rejected` ở bước validation |
| Dùng `onErrorResume` ngoài toàn pipeline để “skip lỗi” | Nguồn cũ có thể bị thay thế và kết thúc | Phục hồi trong phạm vi mỗi phần tử |
| Lạm dụng `onErrorContinue` | Lệ thuộc hành vi từng operator, khó kiểm chứng | Dùng `Outcome` hoặc nhánh con có handler tường minh |
| Chuyển mọi exception thành `Rejected` | Che bug và sự cố hạ tầng | Phân loại và giữ đường terminal cho lỗi nghiêm trọng |
| Ghi exception message vào dữ liệu công khai | Có thể lộ dữ liệu, endpoint, credential | Mã lỗi ổn định và message được làm sạch |
| Tách nhánh bằng nhiều subscription độc lập | Source cold có thể bị chạy nhiều lần | Chia sẻ nguồn có chủ đích và kiểm tra ngữ nghĩa multicast |
| Lọc bỏ `Rejected` trước `zip` theo vị trí | Lệch dữ liệu giữa các nhánh | Join theo correlation key và policy rõ ràng |
| Retry tất cả lỗi | Tốn tài nguyên, nhân đôi side effect | Retry theo phân loại, giới hạn và idempotency |
| Chỉ đo throughput đường thành công | Không phát hiện DLQ/quarantine tắc nghẽn | Quan sát cả hai nhánh, backlog và tuổi sự kiện |
| Coi sink nhận thành công là “đã commit” | Mất dữ liệu hoặc ghi trùng khi crash | Xác định ack/commit boundary |

## 13. Bài tập vận dụng

### Bài 1 — Chọn cách biểu diễn

Một source nhận 5 sự kiện: ba hợp lệ, một thiếu `email` và một gặp HTTP 503 khi tra cứu bên ngoài. Hãy thiết kế outcome cho từng trường hợp và xác định khi nào cần retry, khi nào nên phát terminal error.

**Gợi ý:** thiếu email có thể là `Rejected(MISSING_EMAIL)`; HTTP 503 thường retry có giới hạn. Khi đã hết retry, chuyển `TechnicalFailure` sang DLQ hoặc dừng batch tùy contract; không tự gán lỗi này là `INVALID_EMAIL`.

### Bài 2 — Phân biệt onError với lỗi có kiểu

Cho nguồn:

~~~text
["10", "abc", "20"]
~~~

Hãy so sánh hai cách:

~~~java
Flux.just("10", "abc", "20").map(Integer::parseInt);

Flux.just("10", "abc", "20").map(value -> safeParse(value));
// safeParse trả Accepted<Integer> hoặc Rejected<Integer>.
~~~

**Gợi ý:** cách đầu phát `10` rồi terminal `onError` khi gặp `"abc"`; cách sau có thể phát ba giá trị outcome và hoàn tất bình thường, trong đó `"abc"` là `Rejected`.

### Bài 3 — Thiết kế hợp đồng lỗi

Định nghĩa schema cho lỗi ở bước `enrichCustomer`. Tối thiểu phải có eventId, stage, code, retryable, attempt, occurredAt và một tham chiếu dữ liệu gốc. Hãy nêu thêm trường nào cần để quan sát trong hệ phân tán, trường nào **không nên** đưa vào side output.

**Gợi ý:** traceId/correlationId, partition/offset, schemaVersion; tránh gửi token truy cập và toàn bộ PII/stack trace chưa làm sạch.

### Bài 4 — Retry và idempotency

Pipeline ghi event-42 vào database thành công nhưng không nhận ACK. Runtime phát lại event-42 hai lần. Thiết kế khóa idempotency và thao tác ghi nào để database chỉ có một hiệu ứng nghiệp vụ? Nếu DLQ cũng nhận hai bản ghi error giống nhau, bạn sẽ đối soát thế nào?

**Gợi ý:** unique key theo eventId và loại thao tác, upsert/transaction theo contract; theo dõi attempts riêng, đếm distinct eventId khi đối soát sự kiện.

### Bài 5 — Backpressure trên nhánh lỗi

Source nhận 2.000 event/giây, tỷ lệ rejected là 10%, quarantine sink xử lý 80 event/giây. Tính backlog sau 30 giây nếu không giới hạn và không có thay đổi tốc độ; đề xuất hai chiến lược xử lý.

**Gợi ý:** rejected 200/giây, backlog tăng `(200 − 80) × 30 = 3.600` event. Có thể dùng buffer có giới hạn kèm backpressure hoặc durable queue kèm giám sát lag, đồng thời xử lý nguyên nhân tỷ lệ lỗi cao.

### Bài 6 — Fan-in không ghép sai khóa

Pipeline kiểm tra đồng thời `Payment` và `Risk` cho từng orderId. Payment trả success cho `order-1`, `order-2`, nhưng Risk trả rejected cho `order-1` và accepted cho `order-2`. Nếu lọc rejected rồi dùng `zip`, điều gì sai? Hãy đề xuất cách ghép và khi nào phát `OrderDecision`.

**Gợi ý:** dùng keyed join/correlation theo orderId; chỉ phát decision sau khi đã nhận đủ outcome hoặc timeout theo policy. Không ghép kết quả theo vị trí còn lại sau khi một nhánh đã lọc lỗi.

### Tự kiểm tra trước khi triển khai

1. Đối với mỗi tình huống, lỗi là **dữ liệu bị từ chối**, **sự cố có thể retry**, hay **sự cố khiến pipeline phải dừng**?
2. Nút có trả một kiểu dữ liệu thể hiện được đủ các trạng thái, hay chỉ dùng exception/null khó phân biệt?
3. Khi chuyển lỗi thành `Outcome`, có giữ được eventId, stage, code và thông tin đối soát không?
4. Nếu dùng `onError`, subscription có kết thúc đúng hợp đồng và hệ thống có chính sách retry/restart rõ ràng không?
5. Nếu chia side output, các nhánh có giữ được tương quan, backpressure và điều kiện ACK phù hợp không?
6. Nếu nhiều bước ghi bên ngoài, retry có tạo duplicate hoặc trạng thái lệch giữa các sink không?
7. Có đo được tỷ lệ rejected, lỗi kỹ thuật, retry và backlog của mọi nhánh không?

Một hệ dataflow đáng tin cậy cần **hợp đồng thành công và thất bại rõ ràng tại mỗi ranh giới**. Chọn error signal khi đường thực thi không thể tiếp tục an toàn; chọn lỗi dưới dạng dữ liệu có kiểu khi đó là **kết quả dự kiến có thể xử lý riêng theo từng phần tử**; kết hợp nhánh lỗi, retry, backpressure và idempotency để hệ thống tiếp tục vận hành mà vẫn bảo toàn khả năng đối soát.
