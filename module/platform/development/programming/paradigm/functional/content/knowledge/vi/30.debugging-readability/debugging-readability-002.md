# Quan sát giá trị trung gian mà không làm thay đổi ý nghĩa pipeline

## 1. Khi pipeline trả kết quả sai, nên quan sát ở đâu?

Trong Java, một pipeline Functional Programming thường diễn đạt ý định khá gọn:

```java
long total = orders.stream()
    .filter(Order::paid)
    .mapToLong(Order::amountVnd)
    .sum();
```

Đầu ra không đúng có thể đến từ nhiều chỗ: dữ liệu nguồn, điều kiện lọc, hàm ánh xạ, chính sách về giá trị rỗng, overflow hay một bước tổng hợp. Thêm log vào giữa pipeline có vẻ đơn giản, nhưng đôi khi **cách quan sát lại thay đổi những gì đang được quan sát**.

Các ví dụ lỗi hay gặp:

- Chèn một `map` có sửa trực tiếp object rồi nghĩ đó chỉ là “in giá trị”.
- Đặt `peek` và kết luận “không có phần tử đi qua” chỉ vì không thấy log.
- Gọi `toList()` để kiểm tra trung gian rồi tiếp tục dùng Stream đã bị tiêu thụ.
- Đổi `findFirst` thành `toList().get(0)` để thấy các giá trị, vô tình đánh giá thêm phần tử hoặc thay đổi thời điểm exception.
- Dùng biến `ArrayList` chung để ghi trace khi pipeline chạy song song và tạo data race.
- In toàn bộ object qua `toString()`, kích hoạt lazy loading, lộ thông tin nhạy cảm hoặc gây exception.
- Ghi log từ callback rồi coi chính xác số lần callback chạy là hợp đồng của Stream.

Bài học thuộc chương **Gỡ lỗi và khả năng đọc**, module **FUNCTIONAL_PROGRAMMING**. Mục tiêu module là nắm mô hình lập trình hàm: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, Functor/Monad và đánh đổi khi đưa phong cách hàm vào phần mềm. Ở đây, ta kết nối những nền tảng đó với **khả năng quan sát giá trị trung gian** mà vẫn bảo vệ những quy tắc nghiệp vụ quan trọng.

Các ví dụ dùng **Java 17**, `java.util.stream`, `Optional` và JUnit 5. Những API như `Stream.peek` có từ Java 8, `Optional.stream` từ Java 9 và `Stream.toList` từ Java 16.

### Mục tiêu sau bài

1. Mô tả đúng pipeline được đánh giá lúc nào, giai đoạn nào có thể không chạy.
2. Phân biệt **ý nghĩa dữ liệu**, **trace hiệu ứng** và **chi phí vận hành**.
3. Dùng `peek`, log ở biên, hàm bọc mapper/predicate và snapshot trong đúng ngữ cảnh.
4. Giữ nguyên giá trị, thứ tự, lỗi và chính sách dừng sớm khi gỡ lỗi.
5. Không làm chương trình phụ thuộc vào callback quan sát của Stream.
6. Tránh tiêu thụ lại Stream, kéo dài vòng đời tài nguyên và làm thay đổi thứ tự tính toán.
7. Quan sát an toàn khi có `Optional`, `Result`, `CompletableFuture` hoặc parallel Stream.
8. Tạo test chứng minh instrumented pipeline vẫn giữ hợp đồng về kết quả; biết giới hạn của bằng chứng đó.
9. Nhận diện khi nào nên dùng debugger, profiler, structured logging hay phân tách thành hàm thuần.
10. Viết báo cáo gỡ lỗi dựa trên bằng chứng mà không công bố dữ liệu nhạy cảm.

## 2. “Không thay đổi ý nghĩa” phải định nghĩa trước

Một pipeline có thể có nhiều loại hành vi quan sát được:

| Loại hành vi | Ví dụ | Quan sát thêm có thể tác động? |
| --- | --- | --- |
| **Giá trị trả về** | Danh sách, tổng, Optional | Có, nếu callback sửa dữ liệu |
| **Lỗi** | Exception, Result.Err | Có, nếu logger ném lỗi hoặc code bắt lỗi khác |
| **Thứ tự** | Giao dịch đầu tiên, danh sách đã sắp | Có, nếu đổi operator hoặc chạy song song |
| **Tác dụng phụ** | Ghi DB, gửi event, mutation | Có, nếu làm lại hoặc kích hoạt thêm bước |
| **Thời điểm** | Khi nào đọc nguồn, khi nào lỗi xuất hiện | Có, nếu materialize hoặc mở nguồn trước |
| **Tài nguyên** | File descriptor, bộ nhớ, connection | Có, nếu giữ Stream/closure lâu hơn |
| **Thông tin** | Payload, ID, dữ liệu cá nhân trong log | Có, nếu log quá nhiều |

Chèn một dòng log **tự nó là tác dụng phụ**: ít nhất nó ghi dữ liệu và tốn thời gian. Vì thế, nếu hiểu “tương đương” theo *mọi* dấu vết bên ngoài, pipeline có logging không hoàn toàn giống pipeline không logging.

Trong bài này, khi nói một điểm quan sát “không đổi ý nghĩa pipeline”, ta thường muốn nói: **giữ nguyên giá trị kết quả, nhánh lỗi đã quy định, thứ tự nghiệp vụ, nội dung input và các hiệu ứng nghiệp vụ**, dưới giả định observer chỉ đọc, không ném lỗi và không gây tương tác ẩn. Các chi phí log/timing được xem là phần bổ sung phải quản lý riêng. Nếu hệ thống có deadline hoặc race nhạy cảm thời gian, ngay cả quan sát “chỉ đọc” cũng có thể thay đổi thời điểm thực thi và làm bộc lộ khác biệt.

### 2.1. Sơ đồ về ranh giới

```text
Input ── filter ── map ── group/reduce ──> Result
           │        │           │
           ▼        ▼           ▼
       checkpoint checkpoint checkpoint
           │        │           │
           └────────┴───────────┘
                    │
             Diagnostic sink
             (ngoài core)
```

**Diagnostic sink** không nên là nơi quyết định có chấp nhận đơn hàng, sửa object, tạo dữ liệu mặc định hay bù lỗi. Những quyết định đó thuộc thuật toán và hợp đồng nghiệp vụ.

## 3. Pipeline nhìn theo kiểu dữ liệu: điểm quan sát phải khớp giai đoạn

Ví dụ:

```java
record Sale(String id, boolean paid, long amountVnd) {}

List<Sale> sales = List.of(
    new Sale("A", true, 100L),
    new Sale("B", false, 300L),
    new Sale("C", true, 25L)
);

long paidTotal = sales.stream()
    .filter(Sale::paid)
    .mapToLong(Sale::amountVnd)
    .sum();

// paidTotal == 125L
```

Kiểu phần tử thay đổi theo giai đoạn:

```text
List<Sale>
   │ stream
   ▼
Stream<Sale>
   │ filter(Sale::paid)
   ▼
Stream<Sale>
   │ mapToLong(Sale::amountVnd)
   ▼
LongStream
   │ sum
   ▼
long
```

Muốn quan sát **Sale trước filter**, đặt checkpoint trước `filter`. Muốn quan sát Sale đã lọc, đặt sau `filter`. Muốn xem **long** sau map, dùng `LongStream.peek(LongConsumer)` chứ không phải `Stream.peek(Consumer<Sale>)`.

**Nên đặt tên cho giai đoạn theo ý nghĩa miền**, như `raw`, `eligible`, `amountVnd`, `grouped`. Tên kiểu dữ liệu thường cho biết checkpoint cần quan sát điều gì rõ hơn một hàng dài log vô danh.

## 4. Stream là lazy: khai báo pipeline chưa có nghĩa callback đã chạy

```java
Stream<Integer> pipeline = List.of(1, 2, 3).stream()
    .filter(value -> value > 1)
    .map(value -> value * 10);

// Chưa có terminal operation ở đoạn trên.
List<Integer> result = pipeline.toList();
// [20, 30]
```

Với Stream, `filter` và `map` là **intermediate operations**. Chúng thường được đánh giá khi terminal operation tiêu thụ pipeline. Trong Java, `Optional.map` lại đánh giá callback **ngay** khi gọi nếu Optional có giá trị; đừng suy rằng mọi API có tên `map` đều lazy.

### 4.1. Điều quan trọng khi đặt breakpoint

Nếu đặt breakpoint trong `filter` nhưng chưa chạy terminal operation, breakpoint không xuất hiện **không chứng minh** rằng nguồn không có dữ liệu. Có thể chương trình mới tạo pipeline.

Nếu terminal có cơ hội suy kết quả mà không duyệt phần tử, một số callback còn có thể không được gọi dù terminal đã chạy. Do đó, gỡ lỗi phải bắt đầu từ **toàn bộ expression và terminal**, không chỉ vị trí lambda.

## 5. `peek`: công cụ quan sát tiện lợi nhưng không phải bước nghiệp vụ

`Stream.peek` nhận một `Consumer`, trả lại một Stream chứa **cùng kiểu phần tử** để tiếp tục pipeline.

```java
long paidTotal = sales.stream()
    .peek(sale ->
        System.out.println("source id=" + sale.id())
    )
    .filter(Sale::paid)
    .peek(sale ->
        System.out.println("paid id=" + sale.id())
    )
    .mapToLong(Sale::amountVnd)
    .peek(amount ->
        System.out.println("amount=" + amount)
    )
    .sum();
```

Nếu không có lỗi quan sát và source ổn định, kết quả nghiệp vụ vẫn là `125L`. Tuy nhiên, các dòng in ra là side effect và không phải cơ sở để thuật toán hoạt động.

### 5.1. `peek` không có cơ chế “dừng tại đây và trả snapshot”

Nó không tự tạo List, không chép một bản dữ liệu và không làm pipeline trở thành eager. Callback của nó chỉ được gọi cho những phần tử thực sự được đưa qua điểm quan sát trong quá trình thực thi.

### 5.2. Một quy tắc kỹ thuật

```java
// Debug tạm thời, chỉ đọc dữ liệu.
.peek(item -> logger.fine("item received"))
```

khác hoàn toàn với:

```java
// Sai nếu mutating được ngụy trang là quan sát.
.peek(item -> item.setStatus("PROCESSED"))
```

Trong đoạn thứ hai, giá trị/side effect nghiệp vụ phụ thuộc việc callback `peek` có chạy hay không; theo hợp đồng Stream, điều đó không phù hợp làm nền tảng cho logic bắt buộc.

**Không dùng `peek` để sửa object, ghi DB, cập nhật bộ đếm nghiệp vụ hoặc tạo event bắt buộc.**

## 6. `peek` có thể không chạy: terminal `count()` là phản ví dụ kinh điển

Xem:

```java
long count = List.of("A", "B", "C").stream()
    .peek(value -> System.out.println(value))
    .count();
```

Với một nguồn mà kích thước đã biết và các intermediate operations không làm thay đổi số phần tử, Stream implementation **có thể suy ngay `count = 3` mà không duyệt các phần tử**. Theo hợp đồng Java Stream, khi biết cách tính đúng kết quả mà không thực hiện mọi giai đoạn, implementation được phép bỏ qua việc gọi callback có side effect.

Vì vậy, khi chạy trên một JDK cụ thể, có thể thấy **không in dòng nào**, nhưng `count` vẫn bằng 3. Không nên viết test khẳng định luôn in đúng ba dòng, cũng không nên chẩn đoán “không có input” chỉ từ log vắng mặt.

### 6.1. Kể cả `map` quan sát bằng log cũng có thể bị bỏ qua

```java
long count = List.of(1, 2, 3).stream()
    .map(value -> {
        System.out.println("mapping " + value);
        return value * 2;
    })
    .count();
```

Nếu kết quả của `map` không ảnh hưởng đến số phần tử và optimizer biết kích thước, callback mapper có thể không chạy. **Không được đưa side effect bắt buộc vào mapper rồi giả định `count()` sẽ kích hoạt nó.**

### 6.2. Khi cần đếm để quan sát thật sự

Nếu mục tiêu chỉ là biết bao nhiêu phần tử cuối pipeline, lấy **giá trị count** trực tiếp. Nếu mục tiêu là biết **cụ thể những phần tử nào đã tham gia phép tính**, cần chọn một terminal thực sự cần kết quả đó, hoặc chạy diagnostic pass có hợp đồng riêng. Không thay terminal nghiệp vụ chỉ để bắt log trong production, vì thay terminal có thể đổi thời điểm, lượng công việc và lỗi phát sinh.

## 7. `peek` và short-circuit: không có bảo đảm “thăm hết tất cả”

Các terminal có thể dừng sớm gồm `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch`. Các intermediate operations như `limit` và `takeWhile` cũng có thể thu hẹp phần nguồn cần tiêu thụ.

```java
Optional<Integer> firstEven = List.of(
    1, 3, 4, 6, 8
).stream()
    .peek(value -> System.out.println("seen " + value))
    .filter(value -> value % 2 == 0)
    .findFirst();

// Optional[4]
```

Với pipeline tuần tự có thứ tự này, phép tìm kiếm có thể dừng khi thấy `4`. Không nhất thiết phải đi qua `6` và `8`.

### 7.1. Vì sao chèn `toList()` có thể đổi nghĩa thực thi?

```java
// Gốc: trả phần tử phù hợp đầu tiên.
Optional<Integer> original = source.stream()
    .filter(predicate)
    .findFirst();

// Chẩn đoán bằng materialization:
List<Integer> debugList = source.stream()
    .filter(predicate)
    .toList();

Optional<Integer> after =
    debugList.stream().findFirst();
```

Hai biểu thức có thể trả **cùng giá trị** khi nguồn là List hữu hạn, ổn định, predicate thuần và không ném lỗi. Nhưng `toList()` tiêu thụ **toàn bộ** các phần tử phù hợp thay vì có thể dừng sớm. Nếu phần tử sau gây lỗi, truy cập I/O đắt hoặc có side effect, bản thay thế có thể đổi hành vi.

**Snapshot trung gian chỉ là phương án quan sát an toàn tương đối khi đầu vào hữu hạn, thuần và được phép đánh giá hết.** Không coi nó là một phép đổi tương đương vô điều kiện.

## 8. Một Stream chỉ được tiêu thụ một lần

```java
Stream<String> values = List.of("A", "B").stream();

List<String> debugSnapshot = values.toList();

// Không tiếp tục dùng lại values:
// long count = values.count();
```

Sau terminal operation, Stream đã tiêu thụ; dùng lại có thể ném `IllegalStateException`. `peek` không làm thay điều này.

### 8.1. Muốn xem intermediate rồi tiếp tục, nên làm gì?

Ba lựa chọn tùy nhu cầu:

- Với dữ liệu đã ở trong List và phép biến đổi thuần: tạo Stream **mới** từ List nguồn để chạy diagnostic pass, biết rõ đó là **một lần tính thêm**.
- Nếu thật sự cần nhiều consumer đọc **cùng snapshot**: materialize một lần và dùng kết quả đã tính.
- Nếu pipeline là one-shot I/O, event stream hoặc nguồn có tác dụng phụ: không tự duyệt lại; thêm instrumentation ở ranh giới phù hợp hoặc dùng bản sao dữ liệu trong môi trường cách ly.

Đừng lấy việc “có thể tạo Stream mới” làm lý do thực thi lại những hành động như thanh toán, gửi thư hoặc ghi dữ liệu.

## 9. Quan sát ở đúng hai phía của một phép biến đổi

Một chiến thuật chẩn đoán hiệu quả là đặt log **trước và sau** phép biến đổi đang bị nghi ngờ:

```java
List<Integer> result = List.of(2, 4, 6).stream()
    .peek(value ->
        System.out.println("before=" + value)
    )
    .map(value -> value / 2)
    .peek(value ->
        System.out.println("after=" + value)
    )
    .toList();

// [1, 2, 3]
```

Giai đoạn trước `map` có kiểu `Integer` đại diện input. Giai đoạn sau `map` có cùng kiểu nhưng mang **ý nghĩa khác** (giá trị sau chia). Với những phép đổi kiểu, checkpoint còn dễ phân biệt hơn.

Tuy nhiên, log liên tục trong production có thể tốn CPU/I/O, làm rối output và tiết lộ dữ liệu. Nên **bật có điều kiện**, lọc theo một correlation ID hoặc sử dụng dữ liệu mẫu đã được làm sạch.

### 9.1. Ghi rõ đơn vị và giai đoạn

```text
[trace-17] stage=raw, amountVnd=200
[trace-17] stage=discounted, amountVnd=180
[trace-17] stage=output, totalVnd=180
```

Một log `value=180` không có stage và đơn vị dễ gây hiểu nhầm. Với dữ liệu tiền, byte, phần trăm hoặc thời gian, nhãn đơn vị là một phần giúp con người gỡ lỗi đúng.

## 10. Bọc mapper để quan sát input/output của đúng hàm

Đôi khi `peek` trước/sau bị lặp lại ở nhiều chỗ. Một wrapper tổng quát có thể gói phép biến đổi và điểm quan sát thành một callback.

```java
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Function;

static <A, B> Function<A, B> tracedMap(
    Function<? super A, ? extends B> mapper,
    Consumer<? super B> observer
) {
    Objects.requireNonNull(mapper, "mapper");
    Objects.requireNonNull(observer, "observer");

    return input -> {
        B output = mapper.apply(input);
        observer.accept(output);
        return output;
    };
}
```

Dùng:

```java
List<String> names = users.stream()
    .map(tracedMap(
        User::displayName,
        name -> logger.fine("name prepared")
    ))
    .toList();
```

Đoạn này quan sát **đầu ra** của mapper trước khi trả cho pipeline. Hợp đồng của wrapper vẫn có một giới hạn quan trọng:

- Nếu observer **thay đổi output mutable**, giá trị tiếp theo không còn như trước.
- Nếu observer **ném exception**, pipeline sẽ thất bại ở điểm mới.
- Nếu observer có side effect, số lần gọi phụ thuộc cách pipeline được tiêu thụ; optimizer có thể bỏ qua callback khi hợp đồng terminal cho phép.
- Không được xem wrapper này như một phần bảo đảm bắt buộc của hệ thống audit.

### 10.1. Muốn quan sát cả input và output

```java
import java.util.function.BiConsumer;

static <A, B> Function<A, B> tracedMap(
    Function<? super A, ? extends B> mapper,
    BiConsumer<? super A, ? super B> observer
) {
    return input -> {
        B output = mapper.apply(input);
        observer.accept(input, output);
        return output;
    };
}
```

Biểu diễn kiểu:

```text
mapper:       A → B
observer:     (A, B) → Unit
tracedMap:    A → B + diagnostic side effect
```

Nhìn từ **giá trị dữ liệu**, wrapper trả đúng B do mapper tạo nếu observer chỉ đọc và hoàn tất bình thường. Nhưng vì có side effect, nó **không còn là pure function** theo nghĩa nghiêm ngặt.

## 11. Bọc predicate để biết vì sao phần tử được giữ hoặc bị loại

`filter` chỉ giữ phần tử khi predicate đúng. Log sau filter không nói được lý do phần tử mất đi. Có thể đặt checkpoint ở chính predicate:

```java
import java.util.function.BiConsumer;
import java.util.function.Predicate;

static <T> Predicate<T> tracedPredicate(
    Predicate<? super T> predicate,
    BiConsumer<? super T, Boolean> observer
) {
    return item -> {
        boolean accepted = predicate.test(item);
        observer.accept(item, accepted);
        return accepted;
    };
}
```

Dùng:

```java
List<Sale> paid = sales.stream()
    .filter(tracedPredicate(
        Sale::paid,
        (sale, accepted) ->
            logger.fine(
                "paid decision=" + accepted
            )
    ))
    .toList();
```

**Không được để observer quyết định lại kết quả lọc.** Nó chỉ báo kết quả đã tính. Nếu callback thay đổi `sale` (khi Sale là mutable), một phép lọc kế tiếp có thể hoạt động khác.

### 11.1. Quan sát “tại sao” không chỉ log cả object

```text
stage=eligible, reason=STATUS_NOT_PAID, id=masked-17
```

Một mô hình tốt hơn có thể là hàm thuần trả **quyết định có cấu trúc** như `EligibilityDecision(accepted, reason)`, rồi phần điều phối ghi reason tại ranh giới phù hợp. Khi lý do là dữ liệu nghiệp vụ cần hiển thị hoặc audit, nó không nên chỉ tồn tại trong log tạm.

## 12. Gắn nhãn checkpoint: tránh 20 dòng `peek` không tên

Với một pipeline dài, đặt tên giai đoạn và trích hàm miền giúp người đọc hiểu ý định:

```java
static boolean isPaid(Sale sale) {
    return sale.paid();
}

static long amount(Sale sale) {
    return sale.amountVnd();
}

long result = sales.stream()
    .filter(Pricing::isPaid)
    .mapToLong(Pricing::amount)
    .sum();
```

`Pricing` là lớp minh họa chứa những helper. Việc chia hàm thuần giúp đặt breakpoint/test riêng khi cần, không đòi chèn log vĩnh viễn vào mọi phép biến đổi.

Công cụ tốt nhất cho khả năng đọc thường là **tên rõ, kiểu rõ, bước nhỏ và test có ví dụ**, chứ không phải càng nhiều log càng tốt.

## 13. Đừng biến checkpoint thành nơi mutation

Một anti-pattern thường gặp:

```java
orders.stream()
    .peek(order -> order.setDiscount(10))
    .mapToLong(Order::total)
    .sum();
```

Giả sử `Order` là entity mutable. Phép `peek` giờ sửa trạng thái của caller; việc thay terminal, dùng pipeline nhiều lần, dừng sớm hoặc tối ưu có thể khiến chỉ một phần đơn hàng được sửa.

Nếu nghiệp vụ thật sự cần cập nhật trạng thái, hãy diễn đạt nó như một **bước effect ở ranh giới** hoặc tạo **giá trị mới** trong map:

```java
record PricedOrder(String id, long totalVnd) {}

List<PricedOrder> priced = orders.stream()
    .map(order ->
        new PricedOrder(
            order.id(),
            calculateTotal(order)
        )
    )
    .toList();
```

`calculateTotal` ở đây là hàm miền giả định, chỉ tính dữ liệu, không làm I/O hoặc mutation bên ngoài. Dùng một giá trị mới có tên rõ giúp kiểm thử hành vi. Nếu ứng dụng OOP cũ có hợp đồng **phải sửa entity tại chỗ**, cần giữ hành vi ấy ở adapter tương ứng, không lén chuyển thành bất biến như một refactor vô hại.

## 14. Breakpoint và “Evaluate Expression” cũng có thể gây hiệu ứng

Một debugger cho phép xem biến hoặc đánh giá biểu thức. Nhưng biểu thức:

```java
order.getCustomer().getAddress().toString()
```

không nhất thiết là phép đọc field thuần. Getter qua ORM proxy có thể kích hoạt lazy loading, `toString()` có thể tính toán tốn thời gian, gọi method khác hoặc ném exception.

Các rủi ro khi dùng debugger:

- **Đánh giá method** làm thay trạng thái hoặc truy cập DB.
- **Tạm dừng thread** làm thay timing của race, timeout, lock.
- **Xem object graph lớn** làm tăng memory/CPU của quá trình debug.
- **Watch expression** bị đánh giá nhiều lần tùy trình debug.
- **In object** có thể kích hoạt `toString` tùy chỉnh.

### 14.1. Cách kiểm tra ít can thiệp hơn

Ưu tiên xem field/primitive có sẵn, record snapshot nhỏ và biểu thức thuần. Nếu cần đi qua getter có side effect, hãy biết rõ hành động đang thực hiện. Đừng kết luận “bug biến mất khi debug” là bằng chứng bug đã sửa; một breakpoint có thể làm race condition ít xuất hiện hơn.

## 15. Thứ tự evaluate và thời điểm exception là một phần ý nghĩa

Xem:

```java
Optional<Integer> first = numbers.stream()
    .map(Parser::parse)
    .findFirst();
```

`Parser.parse` ở đây là phép biến đổi minh họa trả `int`, có thể ném lỗi khi gặp input hỏng. Vì `findFirst` có thể dừng sớm, phần tử đứng sau kết quả đầu tiên **có thể chưa được parse**.

Nếu ta đổi thành:

```java
List<Integer> parsedAll = numbers.stream()
    .map(Parser::parse)
    .toList();

Optional<Integer> first =
    parsedAll.stream().findFirst();
```

một phần tử hỏng **ở phía sau** có thể làm chương trình ném lỗi trước khi trả kết quả, dù bản gốc không cần chạm tới nó. Vậy bản “xem toàn bộ giá trị trung gian” **không bảo toàn error semantics**.

Nếu chỉ muốn gỡ lỗi các bước parse, có thể thử trên **dữ liệu fixture nhỏ, hữu hạn và không có hiệu ứng** trong test, hoặc quan sát các lần parse thực sự diễn ra bằng instrumentation có kiểm soát.

## 16. Lỗi từ chính observer cũng làm đổi kết quả

Một observer tưởng chỉ ghi log:

```java
.peek(sale ->
    externalLoggingService.send(sale)
)
```

có thể làm pipeline thất bại vì network timeout, serialization lỗi hoặc rate limit. Khi `send` ném exception, terminal có thể ném exception đó thay vì trả kết quả nghiệp vụ.

### 16.1. Có nên bắt và bỏ exception của logging?

Điều này là **chính sách vận hành**, không phải luật chung. Với diagnostic log best-effort, ứng dụng có thể chọn cô lập lỗi logger để kết quả nghiệp vụ không bị tác động. Với audit bắt buộc theo pháp luật hoặc yêu cầu nghiệp vụ, việc bỏ lỗi audit có thể sai.

Dù có bắt exception, logging vẫn có thể:

- Gây chậm.
- Gây áp lực memory.
- Kích hoạt việc đánh giá String/DTO không thuần.
- Làm thay thứ tự thread quan sát được.
- Tiết lộ thông tin nếu không lọc.

Vì vậy “observer không ném exception” là một **tiền điều kiện cần**, không phải bảo đảm quan sát hoàn toàn không xâm lấn.

## 17. Dùng logging lazy để tránh format không cần thiết

Khi log bị tắt theo level, tạo message sớm vẫn có chi phí:

```java
logger.fine(
    "full value=" + expensiveDescribe(value)
);
```

Biểu thức nối chuỗi và `expensiveDescribe(value)` được đánh giá **trước khi gọi `fine`**, ngay cả khi mức FINE đang tắt.

Với `java.util.logging.Logger`:

```java
logger.fine(() ->
    "stage=normalized, size=" + value.size()
);
```

Overload nhận `Supplier<String>` trì hoãn tạo message cho đến khi log record thực sự cần đánh giá theo level. Nhưng việc tạo lambda vẫn có thể capture `value`; với một logger bất đồng bộ hoặc queue dài hạn, cần kiểm tra vòng đời và cách triển khai cụ thể.

### 17.1. Chỉ log metadata cần thiết

Thay vì:

```java
logger.fine(() -> "record=" + rawEvent);
```

ưu tiên:

```java
logger.fine(() ->
    "stage=validated, accepted=" + accepted
);
```

Nếu hệ thống cần một ID để tương quan, sử dụng ID được phép ghi log, đã ẩn danh/giảm nhạy cảm theo chính sách. Không tự tin rằng `toString()` của entity chắc chắn đã lọc mật khẩu, token, dữ liệu sức khỏe hoặc nội dung khách hàng.

## 18. Logging có thể giữ tham chiếu tới object lớn

Một deferred logger hoặc một `Supplier<String>` lưu trong queue có thể giữ reference tới object được capture, dù cuối cùng chỉ muốn in vài ký tự.

```java
Supplier<String> message =
    () -> "size=" + hugePayload.length();
```

Nếu supplier được giữ dài hạn, object `hugePayload` có thể còn reachable. Khi chỉ cần một snapshot độ dài, tính ra primitive trước:

```java
int sizeSnapshot = hugePayload.length();

Supplier<String> message =
    () -> "size=" + sizeSnapshot;
```

Việc đổi thời điểm đọc từ lúc log sang lúc tạo snapshot có thể thay nghĩa nếu dữ liệu mutable. Vì vậy cần xác định **thông tin log muốn phản ánh thời điểm nào**.

Một phép quan sát có thể làm giảm hiệu năng không chỉ vì ghi đĩa, mà còn vì **kéo dài vòng đời đồ thị đối tượng**.

## 19. Quan sát trên parallel Stream: thứ tự log không phải thứ tự nghiệp vụ

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

List<Integer> doubled = values.parallelStream()
    .peek(value ->
        System.out.println(
            Thread.currentThread().getName()
                + ":" + value
        )
    )
    .map(value -> value * 2)
    .toList();
```

Nếu nguồn có encounter order và `toList()` duy trì thứ tự kết quả, `doubled` vẫn theo thứ tự `[2,4,6,8,10]`. Nhưng các dòng log từ worker thread có thể xuất hiện **khác thứ tự**.

Đừng xem thứ tự log là bằng chứng rằng pipeline sắp xếp dữ liệu sai. Hãy kiểm tra **kết quả và cam kết order** của pipeline.

### 19.1. Không ghi trace vào ArrayList dùng chung

```java
List<Integer> seen = new ArrayList<>();

values.parallelStream()
    .peek(seen::add)
    .forEach(value -> {});
```

`ArrayList` không an toàn cho các lần `add` đồng thời. Kết quả có thể thiếu, hỏng cấu trúc hoặc sinh hành vi bất định. Thay bằng collection thread-safe có thể ngăn data race, nhưng **vẫn không tạo ra thứ tự nghiệp vụ có ý nghĩa**.

### 19.2. Phân biệt thứ tự ba loại

1. **Encounter order** của nguồn/pipeline.
2. **Execution order** của các callback thực sự chạy.
3. **Emission/log order** của hệ thống logging.

Trong parallel Stream, ba thứ tự này có thể không trùng. Khi nghiệp vụ cần kết quả có thứ tự, assert **dữ liệu đầu ra**. Khi debug concurrency, ghi một ID, stage, thread và timestamp thích hợp, không suy từ log tuyến tính rằng có quan hệ happens-before giữa mọi event.

## 20. `forEachOrdered` không phải cách “sửa log” miễn phí

`forEachOrdered` giữ thứ tự thực hiện action theo encounter order của Stream có thứ tự trong những điều kiện được định nghĩa. Nhưng thay:

```java
values.parallelStream().forEach(action);
```

bằng:

```java
values.parallelStream().forEachOrdered(action);
```

có thể thay throughput, thứ tự action và các quan hệ đồng bộ. Nếu `action` ghi DB hoặc log nghiệp vụ, đó có thể là **thay đổi hành vi có chủ đích**, không chỉ thêm điểm quan sát.

Khi debug, **không đổi `unordered()` thành ordered hoặc ngược lại** chỉ để log nhìn đẹp hơn mà không xét contract.

## 21. `peek` không phải công cụ audit hoặc thu metric chính xác

Giả sử hệ thống cần tính số dòng đã xử lý:

```java
AtomicInteger processed = new AtomicInteger();

long count = rows.stream()
    .peek(row -> processed.incrementAndGet())
    .count();
```

Đây là phép đo không đáng tin của “số dòng đã thực thi logic”: Stream có thể tối ưu `count` mà không duyệt từng row. Tương tự, terminal short-circuit/parallel có thể thay số lượt callback.

### 21.1. Đếm dữ liệu theo hợp đồng bằng kết quả cuối

Nếu chỉ cần số phần tử hợp lệ:

```java
long acceptedCount = rows.stream()
    .filter(this::isAccepted)
    .count();
```

Kết quả `acceptedCount` là thứ cần dùng; không cần bộ đếm side effect trong `peek`. Nếu cần vừa List hợp lệ vừa count, có thể materialize kết quả nếu workload cho phép:

```java
List<Row> accepted = rows.stream()
    .filter(this::isAccepted)
    .toList();

long acceptedCount = accepted.size();
```

Nhưng materialization thay bộ nhớ và độ lười. Nếu cần metric production có ý nghĩa **số lần gọi thật của dependency**, đo tại boundary dependency đó với instrumentation chuyên dụng, không ước tính từ `peek`.

## 22. Một pipeline có bước stateless và stateful cần chiến thuật quan sát khác

Những phép như `map` và `filter` thường xử lý từng phần tử. Các phép như `sorted` và `distinct` có thể cần trạng thái để sắp/xác định phần tử đã thấy.

```java
List<Integer> values = List.of(3, 1, 3, 2);

List<Integer> uniqueSorted = values.stream()
    .distinct()
    .sorted()
    .toList();

// [1, 2, 3]
```

Nếu thêm checkpoint:

```java
values.stream()
    .peek(v -> trace("input", v))
    .distinct()
    .peek(v -> trace("distinct", v))
    .sorted()
    .peek(v -> trace("sorted", v))
    .toList();
```

các callback có thể chạy theo những thời điểm khác nhau, và điểm sau `sorted` nhìn thấy thứ tự sắp xếp. **Không suy ra nội bộ của thuật toán sort từ thứ tự các log ở những giai đoạn khác nhau**.

### 22.1. `distinct` và equality

Nếu object có `equals`/`hashCode` mutable hoặc sai, kết quả `distinct` có thể bất thường. Log toàn bộ `toString` chưa chắc giải thích được; hãy kiểm tra **khóa so sánh**, quy tắc equality và bất biến dữ liệu trước khi đổ lỗi cho Stream.

## 23. Phân tách các giai đoạn bằng biến có tên: rõ hơn nhưng không luôn tương đương

Trong một hàm thuần trên List hữu hạn, có thể viết:

```java
List<Sale> paid = sales.stream()
    .filter(Sale::paid)
    .toList();

List<Long> amounts = paid.stream()
    .map(Sale::amountVnd)
    .toList();

long total = amounts.stream()
    .reduce(0L, Math::addExact);
```

Ưu điểm: dễ xem `paid` và `amounts`, dễ đặt breakpoint, dễ viết test cho từng giai đoạn.

Nhược điểm:

- Materialize hai List trung gian, dùng thêm bộ nhớ.
- Tính toán được tách thành nhiều lượt thay vì một lượt fused.
- Các bước sau chỉ chạy khi bước trước đã hoàn tất toàn bộ.
- Thời điểm lỗi và điểm dừng sớm có thể khác pipeline đơn.
- `Stream.toList()` cho List unmodifiable, có thể khác contract cũ nếu List được trả cho caller.
- Dữ liệu mutable có thể thay đổi giữa các lượt nếu không bảo đảm snapshot.

**Khuyến nghị:** Tách giai đoạn để gỡ lỗi **trong test hoặc trên dữ liệu thuần**; nếu định đưa cách mới vào production, phải đánh giá nó như một refactor thực sự và chạy test/benchmark tương ứng.

## 24. Chọn checkpoint ngoài pipeline: ít xâm lấn nhất khi có thể

Nếu mục tiêu là quan sát **đầu vào và kết quả cuối**, thường không cần đưa observer vào pipeline:

```java
logger.fine(() -> "sales count=" + sales.size());

long paidTotal = calculatePaidTotal(sales);

logger.fine(() -> "paid total=" + paidTotal);
```

Đây là cách làm đơn giản và ít ảnh hưởng đến các giai đoạn lazy bên trong. Nó không cung cấp từng giá trị trung gian, nhưng đôi khi **đủ bằng chứng** để xác định lỗi nằm ở dữ liệu nguồn hay phép tính.

Khi cần đi sâu hơn, bắt đầu bằng **một checkpoint có chủ đích** thay vì thêm log ở mọi dòng.

### 24.1. Ghi chép “câu hỏi” trước khi thêm log

Ví dụ câu hỏi tốt:

- “Sau khi lọc `paid` còn bao nhiêu bản ghi?”
- “Mã nào bị loại vì status không hợp lệ?”
- “Giá trị trước và sau chuẩn hóa của **một request cụ thể** là gì?”
- “Total bị tràn ở phép nhân hay phép cộng?”
- “Có callback nào không chạy khi `findFirst` trả sớm?”

Log có ích khi nó được thiết kế để trả lời **một câu hỏi có thể kiểm chứng**, không chỉ vì “muốn thấy nhiều giá trị hơn”.

## 25. Một chương trình Java 17 đầy đủ: quan sát doanh thu đơn hàng

Chương trình sau tự chứa, không cần framework. Nó định nghĩa mô hình đơn giản, phép tính và phiên bản có checkpoint chỉ đọc.

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;

public final class PipelineObservationDemo {

    record Sale(
        String id,
        boolean paid,
        long amountVnd
    ) {}

    static long paidTotal(List<Sale> sales) {
        Objects.requireNonNull(sales, "sales");

        return sales.stream()
            .filter(Sale::paid)
            .mapToLong(PipelineObservationDemo::amount)
            .reduce(0L, Math::addExact);
    }

    private static long amount(Sale sale) {
        if (sale.amountVnd() < 0) {
            throw new IllegalArgumentException(
                "negative paid amount"
            );
        }

        return sale.amountVnd();
    }

    static long tracedPaidTotal(
        List<Sale> sales,
        Consumer<String> observer
    ) {
        Objects.requireNonNull(sales, "sales");
        Objects.requireNonNull(observer, "observer");

        return sales.stream()
            .peek(sale ->
                observer.accept("raw:" + sale.id())
            )
            .filter(Sale::paid)
            .peek(sale ->
                observer.accept("paid:" + sale.id())
            )
            .mapToLong(PipelineObservationDemo::amount)
            .peek(value ->
                observer.accept("amount:" + value)
            )
            .reduce(0L, Math::addExact);
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale("A", true, 100L),
            new Sale("B", false, 300L),
            new Sale("C", true, 25L)
        );

        long ordinary = paidTotal(sales);
        long observed = tracedPaidTotal(
            sales,
            System.out::println
        );

        System.out.println("ordinary=" + ordinary);
        System.out.println("observed=" + observed);
    }
}
```

Với dữ liệu ví dụ, **hai kết quả về doanh thu đều là 125**. Log hiển thị những bước được thực thi trong lần chạy cụ thể, nhưng không phải là hợp đồng về mọi terminal operation/JDK.

### 25.1. Điểm đáng chú ý

- `Sale` là record chứa primitive, không có mutation bên trong.
- `amount` từ chối số tiền âm của **dòng paid**, giữ nguyên chính sách trong cả hai pipeline.
- Hai pipeline cùng dùng `Math.addExact`; không có đổi chính sách overflow.
- Observer chỉ nhận chuỗi diagnostic (không nhận object để sửa).
- Nếu observer ném exception, `tracedPaidTotal` vẫn có thể thất bại khác `paidTotal`.
- Cách viết song song hai hàm có nguy cơ **drift** khi nghiệp vụ được sửa ở một hàm mà quên hàm kia. Trong sản phẩm thật nên tách phần tính thuần và tổ chức instrumentation có lifecycle rõ, hoặc để diagnostic riêng trong test.

Không cần biến `tracedPaidTotal` thành API public lâu dài chỉ để thuận tiện nhìn log.

## 26. Test hành vi: so sánh kết quả thay vì so mọi dòng log

Với JUnit Jupiter 5, test dữ liệu:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class PipelineObservationDemoTest {

    @Test
    void observedAndOrdinaryAgreeForValidData() {
        List<PipelineObservationDemo.Sale> sales =
            List.of(
                new PipelineObservationDemo.Sale(
                    "A", true, 100L
                ),
                new PipelineObservationDemo.Sale(
                    "B", false, 300L
                ),
                new PipelineObservationDemo.Sale(
                    "C", true, 25L
                )
            );

        long expected =
            PipelineObservationDemo.paidTotal(sales);

        long actual =
            PipelineObservationDemo.tracedPaidTotal(
                sales,
                ignored -> {}
            );

        assertEquals(125L, expected);
        assertEquals(expected, actual);
    }

    @Test
    void emptyInputHasZeroRevenue() {
        assertEquals(
            0L,
            PipelineObservationDemo.tracedPaidTotal(
                List.of(),
                ignored -> {}
            )
        );
    }
}
```

Ở test này, observer không tạo side effect để **so kết quả dữ liệu**. Một test khác có thể quan sát trace theo **implementation tuần tự đã chọn** nếu đó chính là mục tiêu gỡ lỗi, nhưng đừng trói logic nghiệp vụ vào số lần `peek` chạy trong mọi hoàn cảnh.

### 26.1. Negative test

```java
@Test
void negativePaidAmountIsRejected() {
    var invalid = List.of(
        new PipelineObservationDemo.Sale(
            "X", true, -1L
        )
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> PipelineObservationDemo.paidTotal(invalid)
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> PipelineObservationDemo.tracedPaidTotal(
            invalid,
            ignored -> {}
        )
    );
}
```

Chúng ta kiểm tra loại lỗi nghiệp vụ chứ không đòi số log xuất hiện trước exception. Khi muốn chứng minh thời điểm effect, cần một test chuyên cho behavior đó.

## 27. Phân hoạch các trường hợp trước khi kết luận “observer không làm sai”

Bộ case tối thiểu nên gồm:

| Dữ liệu | Hợp đồng | Điều cần bảo vệ |
| --- | --- | --- |
| List rỗng | Total = 0 | Không giả định ít nhất một phần tử |
| Một paid | Tổng chính xác | Cơ sở |
| Một unpaid | Tổng = 0 | Filter |
| Nhiều paid/unpaid | Tổng chỉ paid | Lọc và cộng |
| Paid amount = 0 | Total không đổi | Biên zero |
| Paid amount âm | Ném lỗi | Không nuốt lỗi |
| Unpaid amount âm | Theo policy: không tính nên không lỗi tại `amount` | Giữ thứ tự filter trước amount |
| Tổng vượt long | Ném `ArithmeticException` | Không đổi phép cộng |
| Observer lỗi | Diagnostic có thể làm fail | Nhận diện giới hạn của instrumented pipeline |
| Dữ liệu mutable/đồng thời | Hợp đồng phải riêng | Không tuyên bố thuần khi snapshot bất ổn |

### 27.1. Một thay đổi thứ tự có thể gây bug

```java
// Ban đầu: chỉ kiểm tra amount của dòng paid.
sales.stream()
    .filter(Sale::paid)
    .mapToLong(PipelineObservationDemo::amount);
```

Nếu đổi thành:

```java
// Khác hành vi với dòng unpaid có amount âm.
sales.stream()
    .mapToLong(PipelineObservationDemo::amount)
    .filter(amount -> amount > 0L);
```

`filter` ở LongStream giờ lọc **theo số tiền**, không theo `Sale::paid`; đó không phải refactor hay instrumentation tương đương.

Ngay cả việc đổi vị trí **validation** trước/sau `filter` cũng có thể làm exception xuất hiện ở những dòng vốn được bỏ qua.

## 28. Quan sát lỗi mà không che lỗi

Một anti-pattern:

```java
.map(value -> {
    try {
        return parse(value);
    } catch (Exception ex) {
        logger.warning("bad value");
        return 0;
    }
})
```

Đoạn này không chỉ thêm log; nó còn **thay exception bằng số 0**. Nếu số 0 là dữ liệu hợp lệ, người dùng không còn biết bản ghi nào thất bại.

Một lựa chọn để bảo toàn lỗi trong pipeline đang có exception semantics là log rồi **ném lại đúng exception**:

```java
.map(value -> {
    try {
        return parse(value);
    } catch (IllegalArgumentException ex) {
        logger.fine(() -> "parse failed");
        throw ex;
    }
})
```

Ở đây `parse` là hàm minh họa có thể ném `IllegalArgumentException`. Cách này vẫn có rủi ro logger ném lỗi/ảnh hưởng timing, nên không nên thêm bừa vào production. Khi ứng dụng cần lỗi có cấu trúc, tốt hơn là cho parser trả kiểu `Result<T,ParseError>` và xử lý log ở ranh giới nơi biết mã lỗi chính xác.

### 28.1. Không ghi input nhạy cảm vào thông điệp lỗi

Một lỗi parse có thể chứa số tài khoản, token hoặc nội dung người dùng. Log chỉ nên chứa mã lỗi, loại trường, index, correlation ID hợp lệ và những thông tin tối thiểu theo chính sách bảo mật.

## 29. Dùng kiểu `Result` để làm trạng thái trung gian có thể quan sát

Với một pipeline thất bại có kiểu:

```text
RawInput
   │ parse
   ▼
Result<Parsed, ParseError>
   │ validate
   ▼
Result<Validated, ValidationError>
   │ transform
   ▼
Result<Output, Error>
```

Thay vì log từ mỗi `flatMap`, một thiết kế có thể:

1. Định nghĩa `ParseError`/`ValidationError` là dữ liệu.
2. Ghi lại loại lỗi tại một ranh giới xử lý kết quả.
3. Cho test so `Ok`/`Err` và payload lỗi.

Ví dụ một kiểu đơn giản:

```java
sealed interface ParseResult<T>
    permits ParseResult.Ok, ParseResult.Err {

    record Ok<T>(T value) implements ParseResult<T> {}

    record Err<T>(String code)
        implements ParseResult<T> {}
}
```

Nếu `parseValue` trả `ParseResult<Integer>`, code điều phối có thể quan sát **phần tử đang là Ok hay Err** mà không cần gắn side effect vào toàn bộ quá trình tính. Với các thư viện Result/Validation thực tế, API `fold`, `match` hoặc `peekError` có thể khác nhau; không nên tự giả định chúng có hành vi tương đương Java Stream.

### 29.1. Error là dữ liệu hay effect?

Bản thân `Err("INVALID_AMOUNT")` là **giá trị** có thể so sánh và kiểm thử thuần. Hành động ghi log Err mới là **tác dụng phụ**. Tách hai việc này giúp phần core dễ suy luận và observer ít tác động tới kết quả.

## 30. Optional: `map` có điều kiện nhưng không trì hoãn toàn bộ pipeline

```java
Optional<String> maybeText = Optional.of("  A ");

Optional<String> normalized = maybeText
    .map(String::trim)
    .map(String::toLowerCase);
```

Hai callback chạy trong lúc đánh giá expression nếu Optional có giá trị. Với `Optional.empty()` chúng không chạy.

Nếu chỉ cần xem kết quả:

```java
Optional<String> normalized = maybeText
    .map(String::trim)
    .map(String::toLowerCase);

logger.fine(() ->
    "normalized present=" + normalized.isPresent()
);
```

Đây là quan sát ngoài pipeline, không làm callback `map` chạy thêm.

### 30.1. `ifPresent` cũng có tác dụng phụ được gọi ngay

```java
normalized.ifPresent(value ->
    logger.fine("normalized ready")
);
```

`ifPresent` không tạo một bước lazy nối vào Stream. Nó chạy consumer ngay khi Optional có giá trị. Vì thế số lần gọi và thời điểm khác `Stream.peek`.

### 30.2. Giữ phân biệt Some và None

`Optional.empty()` khác `Optional.of("")`. Nếu log chỉ `orElse("")`, cả hai có thể bị in giống nhau và che một bug. Hãy quan sát **trạng thái present** riêng với nội dung đã được phép log.

## 31. `orElse` và `orElseGet`: thêm log dễ thay tính lười

```java
String chosen = primary.orElseGet(
    () -> loadFallback()
);
```

Fallback chỉ được gọi khi primary rỗng. Đổi sang:

```java
String chosen = primary.orElse(
    loadFallback()
);
```

làm `loadFallback()` được đánh giá **trước lời gọi `orElse`**, ngay cả khi primary đã có giá trị. Nếu fallback là I/O hoặc tốn CPU, đây là thay đổi behavior và chi phí đáng kể.

Muốn quan sát fallback:

```java
String chosen = primary.orElseGet(() -> {
    logger.fine("fallback requested");

    return loadFallback();
});
```

Vị trí log cho biết fallback thực sự được yêu cầu trong lần gọi đó, nhưng không chứng minh nó chỉ xảy ra đúng một lần qua mọi request. `orElseGet` **không tự memoize** kết quả.

## 32. Quan sát `flatMap` không được làm lộ dependency không tồn tại

Với một chuỗi:

```java
Optional<Address> address =
    findCustomer(customerId)
        .flatMap(customer ->
            findAddress(customer)
        );
```

Không thể quan sát Address nếu `findCustomer` trả empty; callback sau không chạy. Nếu thêm log với giả định Address luôn có, ta có thể ném `NoSuchElementException` khi gọi `get()`.

Hợp đồng đúng:

```text
None at Customer
    → skip findAddress
    → None at Address

Some(Customer)
    → call findAddress(Customer)
    → Some(Address) or None
```

Nếu cần biết **thiếu Customer hay thiếu Address**, kiểu `Optional<Address>` không giữ nguyên nhân; dùng Result có mã lỗi khi nghiệp vụ cần. Không cố sửa bằng log rồi để caller phải suy ngược nguyên nhân từ file log.

## 33. Resource-backed Stream: checkpoint không được kéo dài thời gian mở file

Với `Files.lines(path)`, Stream giữ tài nguyên file:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

static Optional<String> findLine(
    Path path,
    String prefix
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines
            .filter(line -> line.startsWith(prefix))
            .findFirst();
    }
}
```

Nếu thêm `peek`, nó phải nằm **bên trong** scope try-with-resources. `findFirst` có thể short-circuit nhưng không tự thay nhiệm vụ đóng file bằng `close()`.

### 33.1. Bẫy trả Stream để debugger xem sau

```java
static Stream<String> badOpen(Path path)
    throws IOException {

    try (Stream<String> lines = Files.lines(path)) {
        return lines.peek(System.out::println);
    }
}
```

Stream được trả sau khi `try` kết thúc và resource đã đóng; caller có thể gặp lỗi khi tiêu thụ. Nếu API cần trả resource-backed Stream, phải chuyển **quyền sở hữu và trách nhiệm close** rõ cho caller, không đóng trước khi dùng.

### 33.2. Materialization có chi phí

```java
List<String> allLines;

try (Stream<String> lines = Files.lines(path)) {
    allLines = lines.toList();
}
```

Cách này cho snapshot sau khi file đã đóng, nhưng đọc hết file và giữ toàn bộ dòng trong bộ nhớ. Phù hợp file nhỏ/cần dùng lại; không thích hợp mặc định với file nhiều GB chỉ để xem ba dòng đầu.

## 34. Bất đồng bộ: quan sát future cũng có thể tạo một stage mới

Với `CompletableFuture`:

```java
CompletableFuture<Integer> future =
    loadAsync();

CompletableFuture<Integer> observed =
    future.whenComplete((value, error) -> {
        if (error != null) {
            logger.warning("load failed");
        } else {
            logger.fine("load finished");
        }
    });
```

`loadAsync` là API minh họa trả `CompletableFuture<Integer>`. `whenComplete` có mục đích quan sát kết quả hoàn tất và tạo **một CompletableFuture mới**. Khi observer hoàn tất bình thường, stage mới thường truyền lại cùng kết quả/lỗi nguồn theo hợp đồng. **Nếu observer ném exception**, trạng thái exceptional của stage mới có thể khác trường hợp thành công của nguồn; không được coi `whenComplete` là “trong suốt tuyệt đối”.

### 34.1. `handle` và `thenApply` có ý nghĩa khác

- `thenApply` biến đổi kết quả thành công.
- `handle` có thể phục hồi/chuyển lỗi thành giá trị khác.
- `whenComplete` chủ yếu quan sát kết quả nhưng vẫn thêm stage và có thể phát sinh lỗi.

Nếu chỉ muốn trace, không tự thay `whenComplete` bằng `handle` trả giá trị mặc định vì nó sẽ thay chính sách lỗi.

### 34.2. Timing khác nhau

`CompletableFuture.supplyAsync` có thể lên lịch công việc ngay khi được gọi; `join()` đợi hoặc nhận kết quả, không phải luôn là “bắt đầu lazy computation”. `whenCompleteAsync` thêm điều phối executor khác, có thể ảnh hưởng thread/timing. Test async nên chờ completion qua future với timeout thay vì `Thread.sleep` rồi đoán công việc đã xong.

## 35. Tracing theo request: tương quan đúng hơn log mọi dữ liệu

Trong một hệ thống nhiều request, các dòng log từ những pipeline khác nhau có thể xen kẽ. Nếu log:

```text
source
filtered
mapped
source
filtered
mapped
```

ta không biết các dòng nào thuộc cùng request. Nên mang **correlation ID** qua ranh giới điều phối, rồi ghi event tối thiểu:

```text
trace=a71  stage=input     count=20
trace=a71  stage=eligible  count=12
trace=a71  stage=completed outcome=ok
trace=b82  stage=input     count=9
trace=b82  stage=completed outcome=invalid
```

Khi dùng parallel Stream hoặc async, đừng giả định context dựa trên `ThreadLocal` tự truyền chính xác sang mọi worker thread; cần cơ chế context propagation phù hợp và an toàn. Với ví dụ học tập, passing explicit `traceId` vào helper là cách đơn giản để hiểu mô hình.

### 35.1. Metadata chưa chắc vô hại

ID khách hàng, địa chỉ IP, email và đường dẫn file có thể là dữ liệu nhạy cảm. Trước khi log, xác định nhu cầu, giảm độ chi tiết, kiểm soát quyền truy cập/retention và tuân thủ quy định của hệ thống. Không log raw payment token, mật khẩu hoặc payload bí mật để phục vụ gỡ lỗi thông thường.

## 36. Khi nào nên dùng structured logging thay `System.out.println`?

`System.out.println` thuận tiện cho ví dụ nhỏ nhưng có giới hạn:

- Khó bật/tắt theo level cho một module.
- Thiếu correlation ID tự động.
- Dễ xen kẽ giữa các thread.
- Có chi phí I/O không được kiểm soát ở mức ứng dụng.
- Không có chính sách lọc/masking dữ liệu.
- Không cung cấp rõ log retention/access control.

Trong ứng dụng thực, ưu tiên một logging/telemetry framework đang được hệ thống quản lý, với **level**, **sampling**, **redaction** và **context**. Nhưng thêm framework cũng không tự bảo đảm observer không gây hiệu ứng phụ; cần cấu hình và kiểm thử thích hợp.

## 37. Instrumentation có thể làm sai phép đo hiệu năng

Khi đo một pipeline, việc chèn log từng phần tử có thể làm pipeline **chậm hơn nhiều** và thay lượng allocation:

```java
List<String> output = input.stream()
    .peek(value -> logger.fine(
        "value=" + expensiveDescribe(value)
    ))
    .map(this::transform)
    .toList();
```

Ngay cả khi level tắt, đoạn trên vẫn tạo message của lời gọi `logger.fine(String)` khi callback được thực hiện; `expensiveDescribe` cũng chạy. Một benchmark có log như vậy đang đo **pipeline + formatting + logging**, không còn là pipeline gốc.

### 37.1. Tách mục đích quan sát

| Mục tiêu | Cách ưu tiên |
| --- | --- |
| Xem đúng một giá trị sai | Breakpoint/diagnostic fixture nhỏ |
| Thống kê tổng hợp qua nhiều request | Metrics ở boundary, sampling |
| Xem luồng lỗi | Structured error/result + trace ID |
| Tìm đoạn tốn CPU | CPU profiler/JFR, benchmark chuẩn |
| Tìm allocation/retention | Allocation profile/heap dump |
| Kiểm tra race | Concurrency test + trace theo correlation |
| Kiểm tra logic nghiệp vụ | Unit/property tests cho pure functions |

Với JVM, Java Flight Recorder và profiler có thể quan sát CPU/allocation mà không cần đưa `peek` khắp pipeline. Tuy nhiên, mọi công cụ đo đều có overhead; lựa chọn theo quy mô và mục tiêu đo.

## 38. Test “observational equivalence” cần cả kết quả và giới hạn

Hai pipeline có thể được xem là tương đương **về dữ liệu** khi:

- Cùng giá trị trả về.
- Cùng tập lỗi theo hợp đồng.
- Cùng thứ tự phần tử nếu contract yêu cầu.
- Không sửa input.
- Không tạo side effect nghiệp vụ mới.

Không nên tuyên bố tương đương hoàn toàn chỉ vì một test happy-path pass.

### 38.1. Một số case cần so

```text
Input rỗng           → kết quả rỗng/zero đúng
Chỉ phần tử bị loại   → giữ chính sách rỗng
Một phần tử          → biến đổi đúng
Nhiều phần tử        → đúng thứ tự/tổng
Phần tử invalid      → lỗi đúng, không bị che
Phần tử sai ở phía sau khi findFirst có thể dừng
                     → không vô tình đánh giá thêm
Overflow             → cùng chính sách
Parallel             → kiểm tra kết quả, không đóng băng log order
Logger ném lỗi       → xác định rõ giới hạn instrumentation
```

Nếu ý định của dự án là **không cho observer ảnh hưởng business outcome**, thiết kế phải cô lập observer và kiểm thử những tình huống logger lỗi/slow một cách phù hợp. Đừng đơn giản giả định nó không bao giờ thất bại.

### 38.2. Differential test không phải oracle duy nhất

Nếu pipeline gốc cũng sai, pipeline có log giống kết quả vẫn sai. Cần test nghiệp vụ độc lập với expected tính tay/đặc tả, không chỉ so phiên bản có/không có log.

## 39. Những anti-pattern đáng nhận diện

### 39.1. “Log từng phần tử = mỗi phần tử chắc chắn được xử lý”

Sai với short-circuit hoặc optimizer có thể bỏ thao tác trung gian. Dùng kết quả/metrics phù hợp hơn.

### 39.2. “Dùng `peek` sửa entity vì nó nhìn đẹp”

Thêm mutation vào debug stage làm pipeline có hiệu ứng phụ không kiểm soát. Mutation nghiệp vụ cần được diễn đạt tại đúng boundary.

### 39.3. “Đổi terminal để debug rồi không cần test lại”

`findFirst` và `toList` có khác biệt về lượng công việc, exception và resource. Phải xem đây là thay đổi cần chứng minh tương đương nếu đưa vào production.

### 39.4. “Tạo hai Stream giống nhau là một lần tính”

Hai Stream từ cùng nguồn có thể thực hiện lại mapper/validator; nếu nguồn I/O thì còn đọc lại resource. Không có memoization tự động.

### 39.5. “`toList()` luôn chỉ giúp xem giá trị”

Nó materialize, có thể tốn heap lớn, đánh giá thêm phần tử và tạo List unmodifiable. Cân nhắc chỉ dùng trong môi trường debug giới hạn.

### 39.6. “Log exception rồi trả giá trị mặc định là chỉ quan sát”

Đây là chính sách phục hồi lỗi mới. Nếu không được đặc tả, nó làm mất lỗi và có thể gây dữ liệu sai.

### 39.7. “Thứ tự log parallel là thứ tự dữ liệu”

Không có bảo đảm. Kiểm tra encounter order và kết quả đầu ra theo contract.

### 39.8. “In `toString()` luôn là chỉ đọc”

Getter/`toString` có thể kích hoạt lazy-load, I/O, side effect hoặc lộ dữ liệu. Xác định phép đọc an toàn.

### 39.9. “Chỉ cần bỏ log là mọi thứ lại như trước”

Việc thêm log có thể che race/đổi timing; bỏ log có thể làm bug xuất hiện lại. Cần điều tra trạng thái/đồng bộ thật, không dùng timing của log làm cơ chế sửa lỗi.

### 39.10. “`Optional.map` luôn lazy như Stream.map”

Không đúng. `Optional.map` thực thi callback ngay trên Some; Stream.map là intermediate pipeline.

### 39.11. “Ghi metric trong `peek` là chính xác”

Không bảo đảm đối với tối ưu terminal hoặc dừng sớm. Đo ở boundary của sự kiện thực sự hoặc dùng kết quả tính toán.

### 39.12. “Một test có log đúng số lần là đủ”

Nó có thể phụ thuộc môi trường/JDK/parallelism. Test hành vi nghiệp vụ phải dựa vào contract; test chi tiết chỉ nên dùng cho một instrumentation component có hợp đồng riêng.

## 40. Checklist khi chuẩn bị quan sát một pipeline

| Câu hỏi | Hành động |
| --- | --- |
| Pipeline chạy lúc nào? | Tìm terminal operation hoặc stage completion |
| Source có thể dùng lại không? | Phân biệt List, I/O và one-shot Stream |
| Điểm quan sát có đúng kiểu? | Gắn checkpoint trước/sau giai đoạn mong muốn |
| Có `findFirst`/`limit`/`anyMatch` không? | Không kỳ vọng mọi phần tử được thăm |
| Terminal có thể tối ưu bỏ callback không? | Không dùng `peek` làm audit/metric bắt buộc |
| Observer có sửa data không? | Bắt buộc chỉ đọc nếu đang debug |
| Observer có thể ném lỗi hoặc block không? | Cô lập theo chính sách logging |
| Có parallel/async không? | Không suy order từ log |
| Có file/connection không? | Xác định scope close |
| Có dữ liệu cá nhân không? | Redact/minimize theo chính sách |
| Có tăng memory khi snapshot không? | Chọn fixture nhỏ/sampling |
| Có thay thời điểm lỗi không? | So sánh behavior trước/sau |
| Có thể kiểm thử bằng dữ liệu thuần? | Ưu tiên unit/property test |
| Có thể bỏ instrumentation sau khi chẩn đoán? | Giữ functional core gọn |

Checklist này không yêu cầu chèn trace ở mọi nơi. Mỗi điểm quan sát nên phục vụ một **câu hỏi gỡ lỗi rõ** và có kế hoạch gỡ bỏ hoặc giảm mức log sau khi tìm được nguyên nhân.

## 41. Quy trình gỡ lỗi từng bước, có bằng chứng

Một quy trình thực dụng:

1. **Tái hiện** với một đầu vào cụ thể hoặc một fixture ẩn danh.
2. **Ghi hợp đồng**: giá trị đúng phải là gì, lỗi nào được phép, có hiệu ứng nào?
3. **Khoanh vùng**: nguồn, filter, map, reduce, short-circuit hay boundary I/O?
4. **Xác nhận thời điểm tính**: pipeline có terminal chưa, có parallel/optimizer không?
5. **Chọn một quan sát phù hợp**: breakpoint, log stage, wrapper, dữ liệu snapshot hoặc test core.
6. **Đối chiếu loại dữ liệu**: một record, tổng, Optional, Result, hay tài nguyên bên ngoài?
7. **Kiểm tra observer**: chỉ đọc, không làm thất bại và không kéo dài vòng đời ngoài mục tiêu.
8. **So sánh output/error/effect** trước/sau bằng test thích hợp.
9. **Tìm nguyên nhân gốc**: dữ liệu sai, policy sai, state mutable, race, overflow, laziness?
10. **Loại bỏ hoặc giảm instrumentation** và thêm regression test từ hành vi đã xác nhận.

```text
Symptom
   │
   ▼
Reproducible input
   │
   ▼
Contract + expected
   │
   ▼
Locate stage & evaluation time
   │
   ▼
Minimal observation
   │
   ▼
Independent verification
   │
   ▼
Fix root cause
   │
   ▼
Regression test
```

### 41.1. Không biến debug session thành refactor lớn

Trong lúc tìm lỗi, không cần đồng thời đổi vòng lặp sang parallel Stream, thêm cache, thay exception bằng Optional và đổi thứ tự sort. Tách **thay đổi chẩn đoán** khỏi **thay đổi thuật toán** sẽ giúp phát hiện nguyên nhân chính xác hơn.

## 42. Bài tập thực hành

### Bài 1 — Xác định giai đoạn và kiểu

Với pipeline `Stream<Order> → filter → mapToLong → sum`, vẽ kiểu phần tử tại từng stage. Chỉ ra điểm đặt `peek` để quan sát `Order` bị loại, `Order` được giữ và giá trị `long`.

### Bài 2 — `peek` với `count()`

Viết một Stream từ `List.of("A","B","C")`, thêm `peek` và gọi `count()`. Giải thích vì sao không được assert callback đã được gọi ba lần theo hợp đồng Stream, kể cả khi JVM hiện tại có in ba dòng.

### Bài 3 — Short-circuit

Dùng `List.of(1,3,4,6,8)` và `findFirst` tìm số chẵn. Đặt checkpoint. Dự đoán **kết quả** chắc chắn và phân biệt với những callback không có cam kết phải chạy ở các context khác nhau.

### Bài 4 — Đổi terminal gây khác lỗi

Thiết kế `parse` ném lỗi với chuỗi `"bad"` ở sau một chuỗi hợp lệ. So `findFirst` sau `map` với `toList().stream().findFirst()`. Chỉ rõ trường hợp nào có thể ném lỗi sớm hơn.

### Bài 5 — Stream chỉ dùng một lần

Tạo Stream rồi gọi `toList()` và `count()` trên cùng instance. Giải thích lỗi; sửa theo hai hướng snapshot và tạo Stream mới từ List ổn định.

### Bài 6 — Observer không được thay dữ liệu

Một pipeline dùng `peek(item -> item.setPrice(0))`. Viết lại bằng mapping tạo record giá trị mới **nếu yêu cầu thật là biến đổi giá**, hoặc bỏ mutation **nếu chỉ muốn debug**.

### Bài 7 — Mapper wrapper

Viết `tracedMap` nhận `Function<A,B>` và `Consumer<B>`. Test kết quả đúng như mapper gốc khi observer không thay dữ liệu/không ném lỗi; thêm test observer ném exception để thấy giới hạn.

### Bài 8 — Predicate wrapper

Viết `tracedPredicate` trả lại đúng boolean do predicate tính. Dùng một nhóm dữ liệu có cả đạt và không đạt. Không cho callback đổi quyết định lọc.

### Bài 9 — Optional không phải Stream

Dùng `Optional.of(" A ")` và `Optional.empty()` với `map(String::trim)`. So thời điểm thực thi với `Stream.map` và giải thích trường hợp callback không chạy.

### Bài 10 — Fallback lười

So `orElse(loadFallback())` và `orElseGet(() -> loadFallback())` với Optional có giá trị. Đặt một fake đếm gọi fallback để chứng minh hành vi theo hợp đồng.

### Bài 11 — Logger có thể che lỗi nghiệp vụ

Tạo observer ném `IllegalStateException` và xem nó ảnh hưởng terminal thế nào. Đề xuất chính sách best-effort logger, phân biệt với audit bắt buộc.

### Bài 12 — Log không được chứa bí mật

Một `Sale` chứa ID, token thanh toán và ghi chú riêng tư. Thiết kế log chỉ chứa thông tin giai đoạn và một trace ID hợp lệ. Giải thích vì sao `sale.toString()` không đủ an toàn.

### Bài 13 — Parallel trace

Chạy pipeline song song trên List với `peek` ghi tên thread. Giải thích vì sao log không theo thứ tự List nhưng kết quả `toList` của ordered Stream vẫn có encounter order.

### Bài 14 — Data race trong observer

Thêm `seen.add(value)` vào `peek` trên parallel Stream với `ArrayList` dùng chung. Phân tích data race và thiết kế phương án đo/trace không sửa trạng thái dùng chung.

### Bài 15 — File stream

Dùng `Files.lines`, `filter` và `findFirst` trong try-with-resources. Giải thích vì sao không thể chỉ dựa vào `findFirst` để đóng file.

### Bài 16 — Result lỗi có kiểu

Thiết kế `ParseResult.Ok` và `ParseResult.Err`. So cách log lỗi từ một `fold` ở boundary với việc bắt exception trả `0` ở trong `map`. Cách nào bảo toàn lỗi tốt hơn?

### Bài 17 — Test behavior với trace

Lấy chương trình `PipelineObservationDemo`, tạo test với empty, paid, unpaid, paid amount âm và overflow. So output/error, không assert chính xác mọi dòng log là contract chung.

### Bài 18 — Chẩn đoán metric

Một pipeline `peek(counter++) .count()` cho số đếm khác kỳ vọng trên JDK. Giải thích nguyên nhân có thể và đổi sang phép đếm giá trị đúng thay vì side-effect callback.

### Bài 19 — Debugger kích hoạt lazy loading

Một JPA entity có getter có thể truy vấn DB. Giải thích vì sao Evaluate Expression trong debugger có thể thay thời điểm I/O. Đề xuất snapshot nhỏ an toàn để chẩn đoán.

### Bài 20 — Tóm tắt điều tra

Viết báo cáo gỡ lỗi cho một tổng doanh thu sai: đầu vào tái hiện, expected tính tay, stage nghi ngờ, checkpoint sử dụng, hạn chế ảnh hưởng, kết quả quan sát, nguyên nhân và regression test. Không chèn thông tin nhạy cảm.

## 43. Câu hỏi tự đánh giá

1. Vì sao thêm log không phải một phép biến đổi thuần theo nghĩa nghiêm ngặt?
2. Khi nói “giữ ý nghĩa pipeline”, những loại hợp đồng nào cần xem xét?
3. `peek` nhận callback kiểu gì và có đổi phần tử được truyền đi không?
4. `Stream.map` có thể chưa chạy sau khi pipeline được tạo vì sao?
5. `Optional.map` có cùng tính lười với `Stream.map` không?
6. Tại sao `peek` có thể không in gì khi terminal là `count()`?
7. Có nên dùng `peek` để ghi audit bắt buộc không?
8. Có thể suy ra số phần tử nguồn bằng số dòng log `peek` không?
9. `findFirst` có thể bỏ qua những phần tử nào?
10. Vì sao thay `findFirst` bằng `toList().get(0)` có thể đổi error semantics?
11. Stream có thể bị tiêu thụ hai lần không?
12. Khi nào snapshot List trung gian là lựa chọn hợp lý để debug?
13. `Stream.toList()` thay đổi điều gì về memory và mutability?
14. Observer ném exception có thể ảnh hưởng kết quả pipeline thế nào?
15. Tại sao không nên dùng `peek` để sửa entity?
16. Thời điểm đánh giá callback có thể tác động exception như thế nào?
17. Wrapper `tracedMap` trả lại giá trị nào?
18. Wrapper `tracedPredicate` cần giữ điều kiện gì?
19. Vì sao log trước filter và sau filter có ý nghĩa khác nhau?
20. Phải phân biệt đơn vị nào khi log số tiền, byte hoặc thời gian?
21. Tại sao getter/`toString` không nhất thiết thuần?
22. Breakpoint có thể làm race condition biến mất tạm thời không?
23. `logger.fine("x=" + expensive())` có thể tốn chi phí khi level tắt không?
24. `Logger.fine(Supplier<String>)` giúp trì hoãn phần nào?
25. Supplier log có thể giữ tham chiếu tới dữ liệu lớn ra sao?
26. Có nên log toàn bộ payload để debug mặc định không?
27. Encounter order, callback execution order và log order khác nhau thế nào?
28. `forEachOrdered` có thể đổi hiệu năng/behavior so với `forEach` không?
29. Tại sao ArrayList dùng chung nguy hiểm trong parallel callback?
30. Một collection thread-safe có tự bảo đảm log theo encounter order không?
31. Vì sao `distinct` hoặc `sorted` có thể ảnh hưởng thời điểm callback?
32. `Err` của Result khác tác dụng phụ ghi log lỗi ở đâu?
33. `Optional.empty()` khác `Optional.of("")` ra sao khi quan sát trạng thái?
34. `orElse` và `orElseGet` có giữ cùng lazy behavior không?
35. `Files.lines` cần được giải phóng bằng cơ chế nào?
36. `CompletableFuture.whenComplete` có luôn trong suốt nếu observer ném exception không?
37. `thenApply` và `handle` khác `whenComplete` về ý định gì?
38. Vì sao `Thread.sleep` không phải công cụ tốt để test async?
39. JFR/profiler giúp trả lời câu hỏi nào khác `peek`?
40. Điều gì làm một checkpoint trở thành một công cụ gỡ lỗi **có thể tin cậy**?

## 44. Kết luận: nhìn thấy đúng mà không phá điều đang được nhìn

Quan sát dữ liệu trung gian là nhu cầu rất thực tế khi viết pipeline Functional Programming. Nhưng một điểm quan sát phải được đặt trong **mô hình đánh giá** của từng API: Stream có intermediate operations lazy và terminal có thể tối ưu hoặc dừng sớm; Optional thường thực thi callback ngay; Result giữ lỗi như dữ liệu; CompletableFuture có thể thực thi bất đồng bộ và việc gắn callback tạo thêm stage.

Hãy nhớ bảng định hướng:

| Muốn biết gì? | Bước ưu tiên |
| --- | --- |
| Kết quả cuối có đúng không? | Unit test với expected độc lập |
| Giai đoạn nào làm mất dữ liệu? | Checkpoint theo stage, trên fixture nhỏ |
| Vì sao filter loại một dòng? | Predicate có reason hoặc wrapper diagnostic |
| Vì sao không thấy `peek`? | Xem terminal, short-circuit và optimization |
| Vì sao exception khác khi debug? | Xem lượng dữ liệu đã đánh giá và observer error |
| Vì sao log parallel đảo thứ tự? | Phân biệt encounter/execution/log order |
| Vì sao memory tăng khi log? | Xem capture/retention và materialization |
| Vì sao source I/O lỗi sau khi debug? | Xem ownership và `close` |
| Cần biết production latency/CPU? | Profiling/metrics ở boundary |
| Cần lỗi có cấu trúc? | Mô hình Result/Validation, quan sát tại boundary |

```text
Pure transformations
       │
       ├──── Value tests
       │
       └──── Minimal diagnostic observation
                     │
                     ▼
              Non-authoritative trace
                     │
                     ▼
               Root-cause fix
                     │
                     ▼
                Regression test
```

**Nguyên tắc cuối cùng:** Một checkpoint tốt trả lời một câu hỏi gỡ lỗi cụ thể, không sửa dữ liệu, không trở thành điều kiện để nghiệp vụ chạy đúng, không lộ thông tin và không làm mất khả năng kiểm thử hợp đồng. Khi cần kết quả có thể tin cậy lâu dài, hãy biến **quy tắc nghiệp vụ thành dữ liệu và test**, còn log/trace là công cụ hỗ trợ quan sát — không phải nguồn chân lý duy nhất của pipeline.
