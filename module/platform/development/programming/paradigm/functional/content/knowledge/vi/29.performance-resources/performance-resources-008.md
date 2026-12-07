# Tính lười gây giữ tham chiếu và tính toán bị lặp lại

**Lazy evaluation** (*đánh giá lười*) có nghĩa là **chưa thực hiện phép tính cho đến khi thật sự cần kết quả**. Tư duy này giúp tránh việc không cần thiết, hỗ trợ làm việc với nguồn lớn và tạo pipeline dễ hợp thành. Nhưng tính lười **không đồng nghĩa luôn nhanh hơn hoặc tốn ít bộ nhớ hơn**.

Hai chi phí thường bị bỏ sót:

1. **Giữ tham chiếu lâu hơn (*reference retention*):** một phép tính bị trì hoãn vẫn cần dữ liệu để chạy sau này. `Supplier`, lambda, Stream, iterator hoặc tác vụ được xếp hàng có thể còn tham chiếu tới nguồn lớn, khiến garbage collector (GC) chưa thể thu hồi nguồn đó.
2. **Tính toán bị lặp lại (*repeated computation*):** một phép tính lười nhưng **không có cache** có thể chạy lại mỗi lần được yêu cầu. Ví dụ, hai lần gọi `supplier.get()` thường là hai lần chạy, không phải một lần tính rồi dùng lại.

Bài thuộc chương **Hiệu năng và tài nguyên** của module **FUNCTIONAL_PROGRAMMING**. Nó kết nối **pure function, dữ liệu bất biến, hàm bậc cao, hợp thành và lazy evaluation** với các quyết định thực tiễn trong Java: thời gian sống của đối tượng, GC reachability, Stream pipeline, `Supplier`, memoization, bộ đệm và tài nguyên I/O. Ta cũng sẽ phân biệt **trì hoãn tác vụ** với **ghi nhớ kết quả**, **tham chiếu sống** với **memory leak**, và **chi phí một lần gọi** với **chi phí cả vòng đời hệ thống**.

**Phạm vi:** ví dụ cơ bản dùng Java 8+. Các API mới hơn sẽ nêu phiên bản: `Stream.takeWhile`/`dropWhile` và `Optional.or` từ Java 9; `Stream.toList()` từ Java 16. Các đoạn minh họa độc lập có thể dùng import gần đoạn mã; ví dụ “chương trình hoàn chỉnh” cung cấp toàn bộ import cần thiết.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **eager evaluation**, **lazy evaluation**, **memoization** và **caching có chính sách**.
2. Giải thích vì sao một closure hoặc Stream còn sống có thể giữ dữ liệu nguồn **reachable**, làm tăng thời gian sống của bộ nhớ.
3. Vẽ được đồ thị tham chiếu giữa một object dài hạn, một `Supplier` và một tập dữ liệu lớn.
4. Chỉ ra khi nào `Stream` thực sự thực thi thao tác trung gian và vì sao không nên dùng side effect trong `map`/`peek` làm thước đo bắt buộc.
5. Giải thích vì sao gọi `Supplier.get()` hai lần có thể tính hai lần, và vì sao một **Stream đã terminal** không dùng lại được.
6. Tách riêng **chi phí CPU, số lần gọi, lượng cấp phát, lượng giữ lại và peak heap**.
7. Dùng **eager snapshot**, **lazy supplier**, **memoized supplier** hoặc **bounded cache** theo đúng nhu cầu.
8. Tự viết một `MemoizedSupplier<T>` đơn giản có kiểm soát đồng thời, hiểu rõ chính sách đối với `null` và exception.
9. Nhận diện nguy cơ giữ resource khi dùng `Files.lines`, `Stream` và iterator trên nguồn có vòng đời.
10. Phân tích chi phí buffering của `sorted`, `distinct`, `limit` và nguồn vô hạn, không cho rằng mọi pipeline lười đều streaming với bộ nhớ hằng số.
11. Chọn cách đo bằng benchmark/profiler để phân biệt **tính toán lặp lại** và **giữ tham chiếu**.
12. Thiết kế API biểu diễn thời điểm tính, ownership và vòng đời tài nguyên rõ ràng.

## 1. Bốn khái niệm tưởng giống nhau nhưng khác nhau

| Cơ chế | Khi nào chạy? | Có ghi nhớ kết quả không? | Rủi ro điển hình |
| --- | --- | --- | --- |
| Eager | Khi tạo/đánh giá biểu thức | Kết quả được tạo ngay; giữ hay không tùy caller | Tính thứ không dùng, cấp phát sớm |
| Lazy không cache | Khi có yêu cầu dùng | **Không mặc định** | Tính lại nhiều lần; giữ input đến lúc chạy |
| Memoization | Lần đầu được yêu cầu, lần sau dùng kết quả | **Có**, theo phạm vi và khóa | Giữ kết quả, sai khi dữ liệu thay đổi |
| Cache có giới hạn | Khi cần, có hit/miss/eviction | Có nhưng bị giới hạn/chính sách làm mới | Staleness, memory, đồng bộ, key explosion |

Một ví dụ eager:

```java
long total = expensiveCalculation(); // Chạy ngay.
```

Một ví dụ lazy:

```java
Supplier<Long> deferred =
    () -> expensiveCalculation();    // Chưa chạy.

long first = deferred.get();          // Chạy.
long second = deferred.get();         // Thường chạy lại.
```

`expensiveCalculation()` là hàm giả định trả `long`. Tính lười ở đây đơn giản là **bọc hành động trong một hàm không tham số**. Việc tạo `Supplier` **không tự biến nó thành memoized**.

Ngược lại:

```java
long result = expensiveCalculation();

Supplier<Long> alreadyComputed = () -> result;
```

Đây không phải lazy computation của chính `expensiveCalculation`: phép tính đã chạy **trước** khi `Supplier` được tạo; supplier chỉ trả một giá trị có sẵn.

**Mấu chốt:** cần hỏi riêng hai câu: *khi nào thực hiện?* và *khi nào/bao lâu giữ kết quả?*

## 2. Phân biệt bộ nhớ được cấp phát với bộ nhớ còn được giữ

Khi nói “lazy gây tốn bộ nhớ”, cần phân biệt:

- **Allocation:** bao nhiêu object/byte được tạo trong một khoảng xử lý.
- **Live/reachable objects:** những object vẫn có đường tham chiếu mạnh từ các GC root theo mô hình runtime.
- **Retained size:** lượng bộ nhớ có thể được giải phóng nếu một object hoặc nhóm tham chiếu được giải phóng, theo cách phân tích đồ thị giữ tham chiếu của công cụ.
- **Peak heap:** mức bộ nhớ đỉnh lúc pipeline đang chạy.
- **GC pressure:** tác động tới cấp phát/thu gom, pause và throughput.

Một pipeline lười có thể **giảm allocation** nếu một nhánh không bao giờ được dùng, nhưng lại **tăng thời gian sống của nguồn** nếu nó được giữ trong một object lâu dài. Một cache có thể giảm số lần chạy CPU nhưng **tăng retained heap** vì giữ kết quả.

Không phải mọi tham chiếu còn sống đều là memory leak. **Leak** thường chỉ tình huống bộ nhớ không còn cần cho mục đích chương trình nhưng vẫn reachable do chính sách giữ tham chiếu sai. Có những tham chiếu còn sống hoàn toàn hợp lệ vì kết quả lười **sẽ được dùng sau**.

## 3. Vì sao phép tính chưa chạy vẫn cần giữ dữ liệu?

Giả sử tạo một báo cáo dựa trên nhiều bản ghi:

```java
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Collectors;

final class ReportRequest {
    private final Supplier<List<String>> deferredLines;

    ReportRequest(List<Invoice> invoices) {
        this.deferredLines = () -> invoices.stream()
            .map(Invoice::summary)
            .collect(Collectors.toList());
    }

    List<String> lines() {
        return deferredLines.get();
    }
}
```

`Invoice` là kiểu nghiệp vụ giả định có `summary()` trả `String`.

Nếu `ReportRequest` được đưa vào một queue hoặc cache có vòng đời dài, supplier của nó có thể **capture tham chiếu tới `invoices`**. Mặc dù `lines()` chưa được gọi, hệ thống vẫn cần dữ liệu nguồn để có thể chạy sau này.

Đồ thị tham chiếu điển hình:

```mermaid
flowchart LR
    A["Long-lived queue / registry"] --> B["ReportRequest"]
    B --> C["Supplier lambda"]
    C --> D["List<Invoice>"]
    D --> E["Invoice và dữ liệu liên quan"]
```

Nếu có đường tham chiếu mạnh từ GC root tới `ReportRequest`, rồi tới `Supplier`, rồi tới `invoices`, các object tương ứng **có thể chưa được thu gom**. Việc chúng được giữ ở đâu và trong bao lâu còn phụ thuộc **implementation, liveness và tối ưu JVM**, nhưng lập luận thiết kế là: **hành động trì hoãn phải giữ đủ đầu vào để chạy khi được yêu cầu**.

### Không nhầm giữ *list* với copy dữ liệu

Lambda trên không tự tạo bản sao `invoices`. Nó có thể giữ **cùng tham chiếu** tới list do caller đưa vào.

Nếu caller sửa list trước khi `lines()` chạy, nội dung báo cáo có thể phản ánh dữ liệu **ở lúc gọi**, không phải **ở lúc tạo request**. Đó vừa là vấn đề bộ nhớ vừa là vấn đề **ngữ nghĩa snapshot/tính xác định**.

**Bài học:** khi tạo công việc lười, cần nêu rõ input là **snapshot** hay **tham chiếu tới trạng thái sống**.

## 4. Capture có thể giữ cả object `this`

Một lambda dùng instance method có thể capture `this`:

```java
final class ReportService {
    private final LargeCatalog catalog;

    ReportService(LargeCatalog catalog) {
        this.catalog = catalog;
    }

    Supplier<String> deferredName(String sku) {
        return () -> lookupName(sku);
    }

    private String lookupName(String sku) {
        return catalog.nameOf(sku);
    }
}
```

`LargeCatalog` là kiểu giả định giữ dữ liệu lớn.

Ở đây lambda gọi `lookupName` trên instance hiện tại, nên giữ tham chiếu tới đối tượng `ReportService`; thông qua field `catalog`, một lượng dữ liệu lớn có thể còn reachable.

Một biến thể khi logic chỉ cần một giá trị nhỏ:

```java
String resolvedName = catalog.nameOf(sku);

Supplier<String> answer =
    () -> resolvedName;
```

Biến thể này **đã tính tên trước**; supplier chỉ giữ chuỗi tên, thường nhỏ hơn nhiều, nhưng đánh đổi là **không còn trì hoãn truy vấn catalog**.

Nếu thật sự muốn trì hoãn, phải quyết định cái gì cần giữ cho tương lai: **cả catalog, một key có thể truy vấn lại, hay snapshot nhỏ đã chuẩn bị**. Không có cách thay đổi cú pháp lambda nào xóa được nhu cầu giữ dữ liệu mà tính toán tương lai thật sự cần.

### Đừng nghĩ mọi closure đều giữ mọi local variable

Java lambda capture **các giá trị được sử dụng**, không mặc định capture toàn bộ stack frame của nơi tạo. Ví dụ:

```java
int smallNumber = 7;
Supplier<Integer> s = () -> smallNumber * 2;
```

Không có lý do để xem một list lớn độc lập khác trong method bị capture chỉ vì nó nằm cùng scope. Ngược lại, **capture `this` hoặc một object lớn** có thể kéo theo cả đồ thị object mà object đó tham chiếu.

## 5. Reachability: GC không biết “tôi không còn muốn dữ liệu này”

GC thu gom object dựa trên **khả năng tiếp cận qua tham chiếu**, không phải việc người viết mã thấy dữ liệu “không còn cần” theo nghiệp vụ.

Ví dụ:

```java
final class PendingJob {
    final Supplier<Integer> calculation;

    PendingJob(List<byte[]> chunks) {
        calculation = () -> chunks.size();
    }
}
```

Nếu `PendingJob` được giữ trong một queue dài hạn, list `chunks` và các mảng byte bên trong có thể vẫn reachable dù phép tính **chỉ cần kích thước**.

Một thiết kế khác:

```java
final class PendingJob {
    final Supplier<Integer> calculation;

    PendingJob(List<byte[]> chunks) {
        int count = chunks.size();
        calculation = () -> count;
    }
}
```

Lúc này closure chỉ cần một `int`. Sau khi constructor kết thúc, **nếu không có tham chiếu khác** tới list, GC có thể thu gom nguồn mà không cần giữ nó cho job.

Đây là ví dụ của **giảm phạm vi capture**: chuyển đúng lượng thông tin cần thiết thành một giá trị nhỏ, bất biến.

### Vì sao “set biến local = null” không phải giải pháp tổng quát?

Nếu một closure hay object vẫn giữ tham chiếu tới nguồn, việc thay đổi một biến local khác **không cắt được đường tham chiếu đó**. Hơn nữa, JVM/JIT có thể tối ưu liveness và việc thu gom theo cách không trùng với phạm vi lexical của biến. Giải pháp thiết kế tốt hơn là **giới hạn ownership và vòng đời của object** thay vì rải `someVariable = null` không có lý do rõ.

## 6. Java Stream là lười, nhưng Stream chỉ dùng một lần

Một pipeline Stream thường **chưa chạy thao tác trung gian** khi mới được tạo:

```java
import java.util.List;
import java.util.stream.Stream;

Stream<String> pipeline = names.stream()
    .map(String::trim)
    .filter(s -> !s.isEmpty());
```

`names` là một `List<String>` có thứ tự.

Khi gọi terminal operation:

```java
long count = pipeline.count();
```

Stream được tiêu thụ. Không được tiếp tục gọi terminal khác trên chính `pipeline`:

```java
// Không hợp lệ sau khi pipeline đã bị tiêu thụ:
// pipeline.findFirst();
```

Theo hợp đồng Stream, một Stream **chỉ được vận hành một lần**; cố dùng lại có thể ném `IllegalStateException`. Không nên kỳ vọng lưu object Stream rồi chạy lại như một collection.

### Một nguồn, nhiều lần tính

Nếu muốn chạy pipeline nhiều lần, phải **tạo Stream mới** từ nguồn (nếu nguồn còn hợp lệ):

```java
Supplier<Stream<String>> streamFactory =
    () -> names.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty());

long count = streamFactory.get().count();

List<String> result = streamFactory.get()
    .collect(Collectors.toList());
```

**Hai lần `get()` tạo hai Stream khác nhau**. Các bước trong pipeline có thể được duyệt/tính **lại**. Supplier không tự giữ kết quả của lần terminal trước.

**Lưu ý:** khi dùng một *stream factory*, caller cần chịu trách nhiệm **đóng Stream** nếu nguồn có tài nguyên cần đóng, và không dùng factory sau khi vòng đời nguồn kết thúc.

## 7. `Supplier<T>` là recipe, không phải cache

Một ví dụ dễ quan sát:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

AtomicInteger calls = new AtomicInteger();

Supplier<Integer> compute = () -> {
    calls.incrementAndGet();
    return 40 + 2;
};

int first = compute.get();
int second = compute.get();

System.out.println(first);       // 42
System.out.println(second);      // 42
System.out.println(calls.get()); // 2
```

Ví dụ cố ý dùng bộ đếm để **quan sát số lần chạy**, không khuyến khích đưa shared mutable state vào hàm thuần nghiệp vụ.

Đầu ra giống nhau **không chứng minh chỉ tính một lần**. Nếu phép tính tốn 200 ms hoặc cấp phát mảng lớn, việc gọi lại sẽ có chi phí.

### Gọi lười tại nhiều nơi

```java
Supplier<Summary> summary =
    () -> summarize(source);

reportA(summary.get());
reportB(summary.get());
```

`Summary`, `summarize`, `reportA`, `reportB`, `source` là thành phần giả định. Nếu hai nơi gọi `.get()`, phép `summarize(source)` có thể chạy **hai lần**.

Có ba lựa chọn có chủ đích:

1. **Tính một lần rồi truyền giá trị** nếu chắc chắn cả hai nơi cần kết quả.
2. **Memoize** nếu có thể không dùng và muốn tính tối đa một lần.
3. **Giữ lazy không cache** nếu mỗi lần gọi **cần dữ liệu mới nhất** hoặc phép tính rẻ.

Không nên mặc định “lazy luôn tốt” hay “cache luôn tốt”.

## 8. `orElseGet` trì hoãn fallback, nhưng mỗi lần gọi vẫn là một lần quyết định

Ví dụ Java 8:

```java
Optional<String> username = Optional.empty();

Supplier<String> fallback =
    () -> expensiveLookup();

String first = username.orElseGet(fallback);
String second = username.orElseGet(fallback);
```

`expensiveLookup()` là hàm giả định có thể tốn kém. Vì Optional rỗng cả hai lần, `fallback` có thể được gọi **hai lần**. `orElseGet` không cache kết quả giữa hai lời gọi.

So sánh với:

```java
String first = username.orElse(expensiveLookup());
```

`orElse` đánh giá đối số **ngay trước lời gọi**, kể cả khi Optional **có giá trị**. Vì thế dùng `orElseGet` khi cần trì hoãn fallback là đúng, nhưng **lười** và **memoized** vẫn là hai hợp đồng khác nhau.

Nếu fallback có I/O, cả `orElse` và `orElseGet` đều **có thể tạo hiệu ứng**. Cách trì hoãn không biến I/O thành hàm thuần.

## 9. Lazy evaluation và short-circuit: tiết kiệm khi không cần phần còn lại

Một ưu điểm thật của laziness là có thể dừng sớm:

```java
int firstEvenSquare = IntStream.rangeClosed(1, 1000)
    .map(n -> n * n)
    .filter(n -> n % 2 == 0)
    .findFirst()
    .orElse(-1);
```

Với pipeline tuần tự có encounter order, phép tìm đầu tiên không cần vật hóa toàn bộ kết quả. Giá trị đầu tiên thỏa điều kiện là `4`.

Một ví dụ khác:

```java
List<Integer> firstTen = IntStream.iterate(0, n -> n + 1)
    .limit(10)
    .boxed()
    .collect(Collectors.toList());
```

Nguồn `iterate` ở đây có thể sinh vô hạn, nhưng `limit(10)` khiến pipeline hữu hạn ở phần tử đầu được lấy.

**Giới hạn:**

- Các thao tác stateful như `sorted` có thể cần buffering nhiều phần tử trước khi tạo giá trị đầu tiên.
- `distinct` cần giữ thông tin những phần tử đã gặp, tùy loại Stream và yêu cầu thứ tự.
- `filter` phải duyệt tới khi tìm đủ phần tử đạt điều kiện; nếu không có, nguồn vô hạn có thể **không kết thúc**.
- `findFirst` trên parallel ordered pipeline có thể có chi phí phối hợp để giữ đúng encounter order.
- Một số terminal operation có thể tận dụng kích thước nguồn và bỏ qua stage không cần thiết để tính kết quả; **side effect trong `map`/`peek` không có bảo đảm chạy như một phép đếm**.

**Kết luận:** laziness giúp **không thực hiện phần không cần**, nhưng không tự bảo đảm **mọi phần được thực hiện đều rẻ**.

## 10. Vì sao không dùng `peek` để “đo số lần map chắc chắn chạy”?

Một thử nghiệm:

```java
List<Integer> values = Arrays.asList(1, 2, 3, 4);

long count = values.stream()
    .map(n -> {
        System.out.println("map " + n);
        return n * 2;
    })
    .count();
```

Tùy phiên bản/đặc điểm nguồn, `count()` có thể xác định số phần tử từ nguồn `SIZED` mà **không duyệt mapper**, vì `map` không thay đổi số lượng phần tử. Vì vậy **không được coi các dòng log là một phép đo được bảo đảm về đánh giá ngữ nghĩa**.

Thực hành tốt:

- Dùng **benchmark/profiler** để đo CPU, allocation và thời gian.
- Để callback trong `map`/`filter` **stateless, non-interfering**.
- Nếu cần minh họa số lần chạy trong một đoạn học thuật, chọn terminal operation thật sự cần dữ liệu qua phép biến đổi và ghi rõ đó chỉ là **một quan sát của ví dụ**, không phải hợp đồng gọi callback.
- Không dùng `peek` cho audit, thanh toán, thay đổi dữ liệu hay logic phải chạy đúng một lần.

Đây là một liên hệ quan trọng giữa hiệu năng và FP: khi callback **thuần**, runtime có thể tối ưu hoặc thay đổi cách thực hiện mà không đổi kết quả có thể quan sát theo hợp đồng.

## 11. Tính lười không luôn giữ toàn bộ dữ liệu

Không nên biến cảnh báo “lazy giữ tham chiếu” thành khẳng định rằng **mọi Stream luôn giữ cả nguồn**.

Ví dụ:

```java
int value = IntStream.range(0, 10_000)
    .filter(n -> n % 7 == 0)
    .findFirst()
    .orElse(-1);
```

Pipeline được **tạo và tiêu thụ trong một biểu thức ngắn**, không được lưu vào field dài hạn. Các object trung gian có thể nhanh chóng hết reachable khi không còn ai sử dụng; runtime cũng có thể tối ưu.

Cảnh báo giữ tham chiếu thực sự đáng lưu ý khi:

- Một `Supplier`/closure chứa dữ liệu lớn được giữ trong queue hoặc field lâu dài.
- Một Stream/iterator chưa được dùng hết được giữ lại.
- Một công việc async bị chờ trong hàng đợi, với closure capture đối tượng lớn.
- Cache hoặc danh sách listeners giữ một hàm có capture `this`.
- Một lazy node giữ cả nhánh trước để có thể tính lại sau.
- Một nguồn I/O không được đóng dù quá trình dùng đã kết thúc.

**Cần xem đồ thị tham chiếu thực**, không phán đoán chỉ dựa vào từ khóa `stream()` hay `lazy`.

## 12. Giữ một Stream chưa tiêu thụ có thể kéo dài vòng đời nguồn

Ví dụ phác thảo:

```java
final class DeferredSearch {
    private final Stream<Invoice> pending;

    DeferredSearch(List<Invoice> source) {
        this.pending = source.stream()
            .filter(Invoice::isPaid);
    }

    long count() {
        return pending.count();
    }
}
```

`Invoice` là kiểu giả định có `isPaid()`.

Khi object `DeferredSearch` còn sống trước lúc `count()`, các thành phần Stream có thể còn giữ **nguồn và state phục vụ duyệt**. Nếu danh sách lớn, việc giữ pipeline chờ có thể kéo dài vòng đời các object liên quan.

Thiết kế này còn có vấn đề **chỉ dùng một lần**: sau lần `count()` đầu, lần tiếp theo không được phép dùng lại `pending`.

Một API có chủ đích hơn:

```java
final class DeferredSearch {
    private final List<Invoice> source;

    DeferredSearch(List<Invoice> source) {
        this.source = source;
    }

    long count() {
        return source.stream()
            .filter(Invoice::isPaid)
            .count();
    }
}
```

Đổi thiết kế trên giúp mỗi lời gọi có một Stream mới, **nhưng vẫn giữ nguồn** trong field và vẫn có thể tính lại ở mọi lần gọi. Nó **không** giải quyết bài toán giữ tham chiếu nếu `DeferredSearch` sống lâu; chỉ làm rõ một phần hợp đồng.

Nếu không cần tái truy vấn nguồn, có thể tạo **snapshot nhỏ hoặc kết quả eager** và bỏ tham chiếu nguồn lớn sau bước xử lý.

## 13. Snapshot nhỏ để tránh capture một object graph lớn

Giả sử một job chỉ cần tổng số phần tử hoặc một khóa cấu hình:

```java
List<LargeRecord> hugeSource = loadRecords();
```

`LargeRecord` và `loadRecords` là thành phần giả định.

Không cần:

```java
Supplier<Integer> work = () -> hugeSource.size();
```

nếu job sống lâu và toàn bộ dữ liệu chỉ phục vụ số lượng.

Thay bằng:

```java
int sizeAtScheduling = hugeSource.size();
Supplier<Integer> work = () -> sizeAtScheduling;
```

**Đánh đổi đã được công bố:**

- Biến thể đầu đọc **kích thước ở thời điểm thực hiện** và có thể giữ nguồn.
- Biến thể sau dùng **snapshot ở thời điểm lập lịch** và có thể không cần giữ nguồn.
- Hai cách **khác ngữ nghĩa** nếu nguồn thay đổi giữa hai thời điểm.

Khi chuyển sang eager/snapshot, đừng chỉ nhìn “ít memory hơn”. Phải xác nhận nghiệp vụ cần **ảnh chụp thời điểm nào**.

## 14. Đánh giá lười và lỗi xuất hiện muộn

Một phép tính được trì hoãn cũng trì hoãn **exception và việc truy cập tài nguyên**:

```java
Supplier<Long> later = () -> {
    return Math.divideExact(100L, 0L);
};
```

*Lưu ý cú pháp:* Java không có `Math.divideExact`. Nếu muốn minh họa phép chia thất bại, dùng phép toán `/` và bắt lỗi `ArithmeticException` khi mẫu số là `0`:

```java
Supplier<Long> later = () -> 100L / 0L;
```

Tạo `later` không ném lỗi khi thân chưa chạy. `later.get()` mới ném `ArithmeticException`. Nhưng literal `0L` có thể khiến biểu thức dễ bị nhận xét ngay trong review; ví dụ thực tế nên lấy mẫu số từ dữ liệu đầu vào hợp lệ/được kiểm tra.

Một ví dụ thực dụng hơn:

```java
Supplier<Long> deferredDivision =
    () -> divide(numerator, denominator);
```

Trong đó `divide` là hàm giả định kiểm tra `denominator != 0`; lỗi xuất hiện **lúc gọi `get`**.

**Hệ quả thiết kế:**

- Stack trace/error có thể xuất hiện ở nơi sử dụng sau, không phải nơi tạo job.
- Input có thể không còn hợp lệ, context bảo mật có thể thay đổi, connection có thể đã đóng.
- Nhiều lời gọi `get()` có thể ném cùng exception **nhiều lần**, nếu không cache lỗi.
- Cần quy định ai bắt lỗi, ai retry, và vòng đời tài nguyên.

Tính lười không xóa lỗi; nó **dịch thời điểm lỗi xuất hiện**.
