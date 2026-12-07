# Nhận diện lambda gây tác dụng phụ, chuỗi map giả và lạm dụng Optional

Một đoạn Java có nhiều `lambda`, `map`, `flatMap` hoặc `Optional` trông có vẻ “theo phong cách hàm”, nhưng **cú pháp chức năng không tự bảo đảm tính thuần, khả năng đọc hay tính đúng**. Nếu callback viết vào biến dùng chung, `map` chỉ chuyển tiếp để ghi log, hoặc mọi lỗi đều bị ép thành `Optional.empty()`, thiết kế có thể vừa khó kiểm thử vừa làm mất thông tin nghiệp vụ.

Bài này thuộc chương **Đánh giá thiết kế** của module **`FUNCTIONAL_PROGRAMMING`**. Ta áp dụng tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và quản lý hiệu ứng để **đọc, phản biện và cải tiến mã Java 17**. Mục tiêu không phải cấm lambda, cấm `Optional` hay bắt mọi chương trình dùng vòng lặp. Mục tiêu là **chọn đúng công cụ cho đúng hợp đồng**, nhận ra ranh giới hiệu ứng và bảo vệ hành vi khi refactor.

Ba nhóm dấu hiệu cần phân tích:

1. **Lambda gây tác dụng phụ:** callback đụng vào trạng thái ngoài hoặc I/O mà người đọc chỉ kỳ vọng phép biến đổi giá trị.
2. **Chuỗi `map` giả:** nhiều bước `map` không thực sự chuyển đổi dữ liệu, hoặc mượn `map` làm cơ chế điều phối/ghi trạng thái.
3. **Lạm dụng `Optional`:** dùng Optional để che lỗi, che trạng thái chưa nắm rõ, tạo lớp lồng vô nghĩa hoặc thay thế một mô hình miền có nhiều trạng thái.

Chúng ta sẽ phân biệt **mùi thiết kế** với **lỗi ngữ nghĩa**. Một `map(x -> x)` đôi khi chỉ thừa, trong khi `map(x -> { mutable.add(x); return x; })` bên trong parallel stream có thể gây lỗi đồng thời. Một `Optional.empty()` có thể là kết quả hoàn toàn đúng nếu “không tìm thấy” là trạng thái hợp lệ; cũng có thể là sai nghiêm trọng nếu nó được dùng để che timeout cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định những **observable side effects** trong lambda: ghi log, thay trạng thái dùng chung, cập nhật collection ngoài, gọi network/database và truy cập clock/random.
- Phân biệt **mapper thuần**, **predicate thuần**, **consumer gây hiệu ứng có chủ đích** và callback có hành vi ẩn.
- Giải thích vì sao `Stream` có intermediate operation lazy, và vì sao tác dụng phụ trong `map`/`peek` **không có số lần hoặc thứ tự chạy đáng tin cậy** để xây business rule.
- Nhận diện chuỗi `map` identity, `map` để log/ghi, nested `Optional` và các lớp chuyển tiếp không có ý nghĩa.
- Sử dụng `map`, `flatMap`, `filter`, `ifPresent`, `orElse`, `orElseGet` và `orElseThrow` theo **hợp đồng và kiểu dữ liệu**.
- Phân biệt **vắng mặt bình thường**, **dữ liệu không hợp lệ**, **lỗi nghiệp vụ**, **lỗi hạ tầng** và **kết quả có thể xuất hiện muộn**.
- Refactor phần lõi thuần và shell có hiệu ứng, giữ lại error semantics, thứ tự và chính sách fallback.
- Xây checklist đánh giá, kiểm thử JUnit 5 và thực hành sửa mã có smell một cách có căn cứ.

## 2. Phương pháp đọc mã: xem hành vi trước, cú pháp sau

Khi đọc một pipeline:

```java
result = source.stream()
        .map(this::a)
        .map(this::b)
        .filter(this::c)
        .map(this::d)
        .toList();
```

đừng kết luận “rất functional” trước khi trả lời:

- `a`, `b`, `c`, `d` có chỉ phụ thuộc **giá trị đầu vào** không?
- Có thay đổi biến ngoài hoặc gọi adapter có I/O không?
- Mỗi `map` thật sự chuyển `T` thành `U` hay chỉ trả nguyên đối tượng?
- Có lỗi bị nuốt hoặc phần tử bị loại ngoài chủ đích không?
- Nguồn có encounter order và stable snapshot không?
- Kết quả có được sử dụng, hay code dựa vào side effect trong pipeline?
- Có bao nhiêu nơi phải mở thêm file để hiểu một quy tắc nghiệp vụ?

Một bảng chẩn đoán ban đầu:

| Dấu hiệu | Mức độ quan ngại | Cần kiểm tra |
| --- | --- | --- |
| `map(x -> x)` | Có thể thừa | Có hợp đồng chung hoặc kiểu chuyển đổi nào cần giữ? |
| `map(x -> { log(x); return x; })` | Hiệu ứng bị ẩn | Logging có thật sự phải gắn vào từng phần tử không? |
| `parallelStream().map(x -> { list.add(x); return x; })` | Nguy cơ race | Collection có chia sẻ, callback có stateful không? |
| `filter(x -> { count++; return ...; })` | Nguy cơ phụ thuộc thứ tự | Predicate có còn thuần không? |
| `Optional.ofNullable(x)` | Bình thường theo ngữ cảnh | `null` đang đại diện điều gì? |
| `Optional<Optional<T>>` | Dễ khó đọc | Hai mức vắng mặt có ý nghĩa độc lập không? |
| `exceptionally(e -> Optional.empty())` | Dễ che lỗi | Lỗi hạ tầng có bị coi như “not found” không? |
| `ifPresent(consumer)` | Có thể phù hợp tại shell | Hiệu ứng có chủ đích, quyền sở hữu và đường lỗi rõ không? |

**Một dấu hiệu không phải bản án.** Ta cần hỏi “hợp đồng nào bị phá?” hoặc “chi phí nào phát sinh?” trước khi yêu cầu refactor.

## 3. Lambda không đồng nghĩa hàm thuần

Lambda chỉ là cách khai báo hành vi có thể truyền như giá trị. Nó **có thể** thuần hoặc có tác dụng phụ.

Lambda thuần:

```java
java.util.function.Function<Integer, Integer> doubleValue =
        value -> value * 2;
```

Lambda gây hiệu ứng:

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

java.util.function.Function<Integer, Integer> countAndDouble =
        value -> {
            counter.incrementAndGet();
            return value * 2;
        };
```

Cả hai có kiểu `Function<Integer, Integer>`. Kiểu Java không cho biết callback có ghi log, sửa trạng thái hay gọi mạng hay không. Người review phải **xem implementation và dependency**.

### 3.1. Side effect điển hình

```java
// Side effect: sửa list thuộc caller.
item -> {
    externalResults.add(item);
    return item;
}

// Side effect: I/O.
item -> {
    repository.save(item);
    return item;
}

// Phụ thuộc ẩn: clock.
item -> item.isDueBefore(java.time.Instant.now())

// Phụ thuộc ẩn và trạng thái tiến triển: random.
item -> random.nextBoolean() ? item : fallback

// Side effect: ghi metric.
item -> {
    metrics.increment("processed");
    return normalize(item);
}
```

Đây là những đoạn phác họa với `item`, `externalResults`, `repository`, `random`, `metrics` và `fallback` do ứng dụng định nghĩa. Chúng nhấn mạnh việc **kiểu callback không thể chứng minh tính thuần**.

Có thể vẫn cần I/O, metric hay log trong ứng dụng. Nhưng hãy thể hiện nó như **một bước hiệu ứng** chứ không lén gắn vào phép biến đổi dữ liệu mà người khác có thể dùng lại.

### 3.2. Mutation cục bộ có phải luôn sai?

Không. Ví dụ:

```java
static long sumAmounts(List<Long> amounts) {
    long total = 0L;

    for (Long amount : amounts) {
        total = Math.addExact(total, amount);
    }

    return total;
}
```

`total` là biến cục bộ, không bị lộ ra ngoài. Với nguồn dữ liệu ổn định và các phần tử không null, đây là phép tính theo giá trị và không sửa dữ liệu bên ngoài. **Không nên đánh đồng mọi phép gán với side effect gây mất tính thuần**.

Ngược lại, một lambda cập nhật `AtomicInteger` dùng chung là **thread-safe ở thao tác tăng**, nhưng vẫn có hiệu ứng. Thread-safety không bằng purity.

## 4. Tác dụng phụ trong `Stream.map` đặc biệt dễ gây hiểu nhầm

`Stream.map` được thiết kế để **biến đổi phần tử** từ `T` sang `R`:

```java
List<String> source = List.of(" a ", " b ");

List<String> cleaned = source.stream()
        .map(String::strip)
        .toList();

// ["a", "b"]
```

Một anti-pattern:

```java
List<String> output = source.stream()
        .map(value -> {
            auditLog.add(value);
            return value.strip();
        })
        .toList();
```

`auditLog` là một collection ngoài được cập nhật. `map` đang làm hai việc không liên quan: chuyển chuỗi thành giá trị mới **và** thêm phần tử vào log.

Các hệ quả:

- Thứ tự/số lần gọi mapper không nên trở thành hợp đồng của nghiệp vụ.
- Nếu chuyển sang `parallel()`, cập nhật một `ArrayList` chia sẻ có thể race.
- Nếu pipeline ngừng sớm hoặc runtime có thể suy ra kết quả mà không duyệt như dự kiến, callback có thể không chạy đầy đủ.
- Test đơn thuần so sánh `output` có thể pass dù audit sai.

### 4.1. Tách data transformation và effect

Giữ mapper thuần:

```java
List<String> cleaned = source.stream()
        .map(String::strip)
        .toList();
```

Nếu cần ghi audit **một lần cho mỗi giá trị đã được xác định**, gọi consumer tại shell:

```java
for (String value : cleaned) {
    audit(value);
}
```

`audit` là một hàm hiệu ứng do application shell cung cấp. Với hai giai đoạn rõ ràng, người đọc biết **dữ liệu được tính trước**, **I/O thực hiện sau**, và có chỗ đặt chính sách lỗi/transaction.

Tuy nhiên, **refactor này có thể thay đổi thứ tự hiệu ứng** so với implementation cũ nếu code cũ cố ý ghi từng giá trị khi đang biến đổi. Trước khi tách, phải xác định hợp đồng: khi phần tử sau lỗi, những phần tử trước đã được audit có được phép tồn tại không? Có yêu cầu atomicity hoặc outbox không?

Không nên biến một refactor “giữ thuần” thành thay đổi nghiệp vụ âm thầm.

## 5. Lazy evaluation: callback có thể không chạy lúc ta tưởng

Intermediate operations như `map`, `filter` và `peek` của `Stream` thường **lazy**: chúng dựng pipeline, chưa ngay lập tức duyệt phần tử.

```java
List<Integer> input = List.of(1, 2, 3);

java.util.stream.Stream<Integer> pending =
        input.stream().map(n -> {
            System.out.println("mapping " + n);
            return n * 2;
        });

// Tới đây, chưa có terminal operation.
// Không nên trông chờ log đã xuất hiện.

List<Integer> doubled = pending.toList();
```

`toList()` tiêu thụ pipeline một lần. Một `Stream` đã tiêu thụ **không được tái sử dụng** cho một terminal operation khác.

### 5.1. `count()` có thể bỏ qua mapper

```java
List<String> names = List.of("A", "B", "C");

long count = names.stream()
        .map(value -> {
            System.out.println("AUDIT " + value);
            return value;
        })
        .count();

System.out.println(count); // 3
```

Khi nguồn có kích thước đã biết và pipeline không làm thay đổi số phần tử, implementation được phép tính `count` mà **không duyệt qua mọi mapper** nếu điều đó giữ đúng kết quả terminal. Vì vậy những dòng `AUDIT` có thể không xuất hiện.

**Đây là lỗi thiết kế nghiêm trọng nếu `map` được dùng để ghi dữ liệu quan trọng**. Số dòng log không phải bằng chứng số lần xử lý trong mọi pipeline.

### 5.2. `peek` không phải cơ chế thực thi nghiệp vụ

```java
long count = names.stream()
        .peek(this::sendNotification)
        .count();
```

Đây là phác họa với `sendNotification` do ứng dụng cung cấp. `peek` chủ yếu phục vụ quan sát quá trình duyệt; callback có thể bị bỏ qua trong một số pipeline tối ưu và không bảo đảm được dùng như bước gửi thông báo.

Nếu bắt buộc gửi một thông báo cho từng item, hãy làm điều đó **ở một terminal-effect boundary có chủ đích**, quản lý lỗi và thứ tự, hoặc ghi command/outbox rồi để worker xử lý.

### 5.3. Short-circuit thay đổi số phần tử được đi qua

```java
Optional<Integer> first = List.of(1, 2, 3, 4).stream()
        .map(n -> {
            System.out.println("visited " + n);
            return n;
        })
        .filter(n -> n % 2 == 0)
        .findFirst();
```

`findFirst()` không cần duyệt mọi phần tử sau khi đã tìm thấy giá trị phù hợp. Nếu `map` có hiệu ứng quan trọng, một số phần tử có thể không được xử lý. Một phép tính **giá trị** hợp lệ không tạo ra hợp đồng “callback chạy đúng một lần cho mọi phần tử”.

## 6. Parallel Stream làm smell dễ lộ thành lỗi

`Stream.parallel()` có thể thực thi callback trên nhiều worker và **thứ tự thực tế khác encounter order**.

Anti-pattern:

```java
List<Integer> shared = new ArrayList<>();

List<Integer> values = List.of(1, 2, 3, 4, 5);

values.parallelStream()
        .map(n -> n * 2)
        .forEach(shared::add);
```

`ArrayList` không an toàn khi bị cập nhật đồng thời như vậy. Kết quả có thể sai, thiếu phần tử hoặc gặp lỗi do race. Ngoài ra, `forEach` trên parallel stream không bảo đảm thứ tự của các hành động theo encounter order.

Cách phù hợp khi chỉ cần dữ liệu kết quả:

```java
List<Integer> doubled = values.parallelStream()
        .map(n -> n * 2)
        .toList();
```

Với nguồn `List` có encounter order, `Stream.toList()` giữ thứ tự phần tử theo encounter order của stream, dù mapper có thể chạy trên các thread khác nhau.

### 6.1. `forEachOrdered` giải quyết điều gì?

`forEachOrdered` yêu cầu **thứ tự action của terminal operation** phù hợp encounter order trên một stream có thứ tự.

```java
values.parallelStream()
        .map(n -> n * 2)
        .forEachOrdered(System.out::println);
```

Điều này không có nghĩa mọi intermediate callback chạy theo thứ tự ấy, cũng không nghĩa một tác vụ bất đồng bộ được kích hoạt trong consumer sẽ **hoàn tất** đúng thứ tự.

Với I/O cần độ tin cậy, tốt hơn là **xác định contract về thứ tự, retry, idempotency và failure** tại adapter thay vì dùng `forEachOrdered` làm lớp bảo đảm chung.

### 6.2. `AtomicInteger` không làm lambda thuần

```java
AtomicInteger seen = new AtomicInteger();

List<Integer> output = values.parallelStream()
        .map(value -> {
            seen.incrementAndGet();
            return value * 2;
        })
        .toList();
```

`seen.incrementAndGet()` là thread-safe, nhưng callback vẫn có side effect. Hãy cân nhắc:

```java
List<Integer> output = values.parallelStream()
        .map(value -> value * 2)
        .toList();

int processed = output.size();
```

Nếu “số item đã duyệt” là một chỉ số vận hành khác với “số giá trị kết quả”, phải định nghĩa sự khác biệt ấy và ghi metric ở ranh giới phù hợp, không dựa trên giả định số lần gọi mapper trong mọi Stream.

## 7. Chuỗi `map` giả: ngắn nhưng không chuyển đổi giá trị

Một pipeline có thể trông như sau:

```java
return source.stream()
        .map(x -> x)
        .map(x -> {
            logger.info("x={}", x);
            return x;
        })
        .map(x -> {
            repository.save(x);
            return x;
        })
        .map(this::normalize)
        .toList();
```

Đây là mã phác họa với các dependency do ứng dụng cung cấp. Chỉ `normalize` là phép biến đổi giá trị thật sự trong các bước được hiển thị; các bước trước là **identity/transit hoặc side effect**.

Những câu hỏi review:

1. `map(x -> x)` có đang giúp biểu diễn luật identity trong framework tổng quát không, hay chỉ tạo một tầng thừa?
2. Log có phải tiêu chí bắt buộc để kết quả được coi là thành công không?
3. `repository.save` thuộc transaction nào, và nếu bản ghi thứ ba lỗi thì hai bản trước ở trạng thái gì?
4. Nếu bỏ terminal `toList()` hoặc đổi thành `count()`, thao tác lưu có còn chạy theo dự kiến không?
5. Khi chuyển sang parallel stream, hai effect có đồng thời an toàn không?
6. Khi lỗi xảy ra, có thể phân biệt lỗi normalize với lỗi database không?

### 7.1. Refactor theo trách nhiệm, không theo sở thích cú pháp

Một thiết kế có thể chia rõ:

```java
List<Item> normalized = source.stream()
        .map(this::normalize)
        .toList();

for (Item item : normalized) {
    repository.save(item);
    logger.info("saved={}", item.id());
}
```

Đoạn này cũng là phác họa. Nếu quy tắc nghiệp vụ yêu cầu tính **toàn bộ** trước khi ghi, nó dễ hiểu hơn. Nếu yêu cầu streaming từng item để tiết kiệm RAM, một vòng lặp đọc/biến đổi/lưu từng item tại shell có thể phù hợp hơn.

**Đừng đổi hành vi một cách vô thức.** Tách phases làm thay đổi thời điểm effect xảy ra; phải so sánh với hợp đồng transaction và xử lý lỗi trước khi áp dụng.

### 7.2. `map` hợp lệ không bắt buộc đổi kiểu

Một `map` từ `String` sang `String` vẫn có thể là phép biến đổi thật:

```java
.map(String::strip)
.map(value -> value.toUpperCase(Locale.ROOT))
```

Dù kiểu không đổi, **giá trị đã được chuẩn hóa**. Không được gọi mọi `map<T,T>` là giả. Dấu hiệu cần xét là **bước có chuyển đổi dữ liệu có nghĩa hay có mục đích ngữ nghĩa khác được đặt tên rõ không**.

### 7.3. Identity có thể được dùng có chủ đích

`Function.identity()` hoặc `map(x -> x)` có thể hợp lệ trong minh họa định luật Functor, cấu hình collector hoặc một phép hợp thành cần placeholder. Với business pipeline bình thường, nên xóa tầng thừa nếu không mang nghĩa riêng.

## 8. `Optional<T>` giải quyết đúng một loại vấn đề

`Optional<T>` biểu diễn **có hoặc không có một giá trị**:

```java
Optional<String> findDisplayName(String customerId);
```

Nếu “khách hàng này có thể không có tên hiển thị” là tình huống bình thường, Optional giúp API làm rõ khả năng vắng mặt.

Nó **không** tự phân biệt:

- Không tồn tại khách hàng.
- Dữ liệu sai định dạng.
- Hết hạn phiên đăng nhập.
- Database timeout.
- Không đủ quyền.
- Hệ thống không thể tính kết quả.

Mọi tình huống trên có thể đều bị ép thành `Optional.empty()`, nhưng khi đó bên gọi mất nguyên nhân và có thể đưa ra quyết định sai.

### 8.1. Vắng mặt khác lỗi

Ví dụ một port tra giá:

```java
OptionalLong findUnitPriceVnd(String sku);
```

Hợp đồng có thể quy định:

- `OptionalLong.of(price)`: SKU tồn tại và có giá.
- `OptionalLong.empty()`: SKU không tồn tại.
- Ngoại lệ/kiểu kết quả lỗi khác: catalog không sẵn sàng, quyền truy cập bị từ chối.

Đừng bắt `IOException` rồi trả empty như thể SKU không có thật. Một giỏ có SKU đúng có thể bị tính thiếu tiền hoặc tạo ra phản hồi “hết hàng” sai.

### 8.2. Khi cần nhiều trạng thái, dùng kiểu miền

```java
sealed interface CustomerLookup
        permits CustomerFound, CustomerMissing, LookupFailed {}

record CustomerFound(Customer value)
        implements CustomerLookup {}

record CustomerMissing(String requestedId)
        implements CustomerLookup {}

record LookupFailed(String code)
        implements CustomerLookup {}
```

Ví dụ có kiểu `Customer` do ứng dụng định nghĩa. Những record này giúp phân biệt rõ **tìm thấy**, **không tìm thấy** và **lỗi**. Không nhất thiết mỗi use case phải có sealed hierarchy; dùng khi các trạng thái thực sự là một phần hợp đồng.

`Optional` không sai, nhưng **không nên biến nó thành chỗ cất mọi lỗi có ý nghĩa khác nhau**.

## 9. Những cách dùng Optional dễ gây vấn đề

### 9.1. `isPresent()` rồi `get()` khắp nơi

```java
Optional<String> possible = findName(id);

if (possible.isPresent()) {
    return possible.get();
} else {
    return "UNKNOWN";
}
```

Đoạn này không sai nếu cần phân nhánh rõ. Nhưng nếu một use case chỉ cần giá trị mặc định thuần, có thể viết:

```java
return findName(id).orElse("UNKNOWN");
```

**Không ép mọi nhánh `isPresent/get` thành chain**. Với nhiều điều kiện nghiệp vụ hoặc effect khác nhau, phân nhánh tường minh có thể dễ đọc hơn.

Điểm nguy hiểm thực sự là:

```java
return findName(id).get();
```

mà không có bảo đảm sẽ có giá trị. Khi empty, `get()` ném `NoSuchElementException`, thường không biểu diễn đúng lý do nghiệp vụ. Nếu giá trị bắt buộc, chọn `orElseThrow` với ngoại lệ có tên và hợp đồng rõ:

```java
return findName(id).orElseThrow(
        () -> new CustomerNotFoundException(id)
);
```

`CustomerNotFoundException` là kiểu ứng dụng tự định nghĩa.

### 9.2. `orElse` tính đối số mặc định một cách eager

```java
String name = optionalName.orElse(expensiveFallback());
```

Trong Java, đối số của method được tính trước khi gọi `orElse`. Vì thế `expensiveFallback()` **được gọi ngay cả khi Optional có giá trị**.

Nếu fallback đắt hoặc có side effect chỉ nên thực hiện khi empty:

```java
String name = optionalName.orElseGet(
        () -> expensiveFallback()
);
```

`orElseGet` chỉ gọi supplier nếu Optional empty. Điều này giúp **kiểm soát thời điểm thực thi**, nhưng supplier gọi I/O vẫn là effect; nó không biến toàn bộ biểu thức thành pure.

| Cách dùng | Khi Optional có giá trị | Khi Optional empty |
| --- | --- | --- |
| `orElse(value)` | Đối số `value` đã được tính trước; trả giá trị present | Trả `value` |
| `orElseGet(supplier)` | Không gọi supplier | Gọi supplier để lấy fallback |
| `orElseThrow(supplier)` | Trả giá trị | Gọi supplier tạo exception rồi ném |
| `ifPresent(consumer)` | Gọi consumer; trả `void` | Không gọi consumer |

**Cẩn trọng:** Nếu fallback là một hằng số rẻ, `orElse("UNKNOWN")` thường rõ hơn. Không dùng supplier lồng nhau chỉ để code “functional” hơn.

### 9.3. Dùng Optional cho một danh sách luôn tồn tại

```java
Optional<List<Order>> loadOrders();
```

Điều này có thể tạo hai tình huống:

- `Optional.empty()`: không có cả kết quả danh sách.
- `Optional.of(List.of())`: có kết quả danh sách nhưng rỗng.

Nếu nghiệp vụ **không phân biệt hai trạng thái**, `List<Order>` rỗng thường đơn giản hơn. Nếu “chưa tải” khác “đã tải và rỗng”, giữ một trạng thái có tên rõ hoặc Optional có tài liệu.

Không có luật phổ quát “cấm Optional của collection”; phải xét điều kiện nghiệp vụ.

### 9.4. Dùng Optional làm field/parameter ở mọi lớp

Một record:

```java
record CustomerCommand(
        Optional<String> name,
        Optional<String> email,
        Optional<String> phone
) {}
```

có thể khiến builder, JSON serialization, JPA mapping và validation rườm rà nếu codebase không có quy ước xử lý Optional ở các ranh giới ấy. `Optional` được dùng hiệu quả nhất khi biểu diễn **kết quả có thể thiếu**, còn field/parameter cần cân nhắc:

- Có thật sự tồn tại ba trạng thái **không cung cấp / cung cấp null / cung cấp giá trị**?
- Cần mô hình partial update như PATCH không?
- Adapter serialization hỗ trợ Optional như thế nào?
- Các thuộc tính có invariant độc lập hoặc nên gom thành một kiểu miền có tên?

Không phải mọi field Optional là sai. Vấn đề là **đừng để cấu trúc Optional thay thế suy nghĩ về hợp đồng input và sự hiện diện của giá trị**.

### 9.5. Optional lồng nhau

```java
Optional<String> id = Optional.of("C1");

Optional<Optional<String>> nested =
        id.map(this::findName);

Optional<String> flat =
        id.flatMap(this::findName);
```

Khi `findName` trả `Optional<String>`, `map` tạo hai mức, còn `flatMap` giữ một mức có/không.

| Phép | Kiểu callback | Kiểu kết quả |
| --- | --- | --- |
| `optional.map(f)` | `T → U` | `Optional<U>` |
| `optional.flatMap(f)` | `T → Optional<U>` | `Optional<U>` |

**Giữ hai mức khi chúng thật sự biểu diễn hai khả năng vắng mặt khác nhau**, nhưng nên cân nhắc một kiểu miền có tên để người đọc không phải nhớ “empty bên ngoài” và “empty bên trong” khác nhau thế nào.

### 9.6. `Optional.map` gặp null

`Optional.map` chuyển kết quả mapper `null` thành `Optional.empty()`:

```java
Optional<String> value = Optional.of("A");

Optional<String> missing = value.map(v -> null);

System.out.println(missing); // Optional.empty
```

Điều này có thể giúp tương thích với API cũ trả nullable, nhưng nếu mapper **không được phép trả null**, hành vi ấy cũng có thể vô tình che bug. Đừng dùng map để coi mọi null bất ngờ là “không tìm thấy” khi hợp đồng không cho phép.

`Optional.flatMap` yêu cầu mapper trả **một Optional không null**; trả null không tương đương trả `Optional.empty()`.

## 10. `Optional.map` và `Stream.map` có điểm khác về thời điểm chạy

Đây là một nguồn nhầm lẫn khi refactor:

**`Optional.map` chạy ngay** nếu có giá trị, còn intermediate `Stream.map` thường **lazy**.

```java
AtomicInteger calls = new AtomicInteger();

Optional<String> one = Optional.of("A")
        .map(value -> {
            calls.incrementAndGet();
            return value + "!";
        });

System.out.println(calls.get()); // 1
```

Trong khi:

```java
AtomicInteger calls = new AtomicInteger();

Stream<String> pending = Stream.of("A")
        .map(value -> {
            calls.incrementAndGet();
            return value + "!";
        });

System.out.println(calls.get()); // 0

List<String> ready = pending.toList();
System.out.println(calls.get()); // 1
```

Hai đoạn giả định import `AtomicInteger`, `Optional`, `Stream` và `List` phù hợp.

Vì vậy, không nên nói chung chung “tất cả `map` đều lazy”. Điều đúng là **phải xem ngữ nghĩa của cấu trúc chứa giá trị**.

### 10.1. `map` không phải tên gọi cho “làm một việc”

- `Function.map` theo kiểu ngữ cảnh có nghĩa **biến đổi giá trị trong ngữ cảnh**.
- `Stream.map` biến đổi mỗi phần tử khi được tiêu thụ.
- `Optional.map` biến đổi giá trị present, giữ empty.
- `CompletableFuture.thenApply` biến đổi kết quả khi future hoàn tất.
- `forEach`/`ifPresent` dùng consumer để thực hiện action, thường ở boundary.

Nếu một bước chỉ gửi email rồi trả lại đối tượng, `map` không phải tên/abstraction phù hợp để giải thích ý nghĩa của bước ấy.

## 11. Khi nào `ifPresent` hay `forEach` là phù hợp?

Bài này **không** kết luận mọi consumer có side effect đều sai. Ứng dụng thật phải gửi thông báo, ghi file hoặc lưu bản ghi.

Nếu một `Optional<Quote>` ở **application shell**, việc in quote nếu tồn tại là hợp lý:

```java
Optional<Quote> possible = lookupQuote(requestId);

possible.ifPresent(quote -> {
    System.out.println("Quote total=" + quote.totalVnd());
});
```

Đây là phác họa với `lookupQuote`, `requestId` và `Quote` do ứng dụng định nghĩa. `ifPresent` trả `void`, nên diễn đạt rằng đây là **một action có chủ đích**, không phải phép biến đổi giá trị.

Với danh sách:

```java
List<NotificationCommand> commands =
        prepareNotifications(validatedOrders); // pure core

for (NotificationCommand command : commands) {
    notificationGateway.send(command); // imperative shell
}
```

Đây cũng là phác họa. Một vòng lặp rõ ràng cho phép đặt chính sách:

- Gửi theo thứ tự hay có thể song song?
- Có retry không?
- Nếu gửi thứ ba thất bại thì hai cái trước được xử lý thế nào?
- Có idempotency key/outbox không?
- Có được gửi khi transaction chưa commit không?

**Đặt tác dụng phụ ở boundary không làm mất nhu cầu thiết kế lỗi và transaction; nó làm các yêu cầu ấy có chỗ biểu diễn rõ hơn.**

## 12. Một tình huống dễ gây sai: báo giá theo SKU

Giả sử một service nhận đơn hàng gồm SKU và số lượng, tra đơn giá từ catalog rồi tính báo giá.

Yêu cầu:

- Dòng hàng có `sku` không rỗng, `quantity > 0`.
- Catalog có thể trả **không có SKU**, khác với **lỗi hạ tầng**.
- Tổng từng dòng = `unitPriceVnd × quantity`.
- Miễn phí vận chuyển nếu subtotal đạt một ngưỡng.
- Phát hiện tràn số `long`.
- Không bỏ qua SKU không có giá.
- Phần tính tiền không ghi log, không gọi catalog và không sửa danh sách nguồn.

### 12.1. Bản thiết kế có mùi

```java
// Phác họa: code có lỗi thiết kế, KHÔNG phải mẫu sản xuất.
Optional<Long> maybeTotal = requestLines.stream()
        .map(line -> catalog.findPrice(line.sku())
                .stream()
                .mapToObj(price -> price * line.quantity())
                .findFirst())
        .flatMap(Optional::stream)
        .map(amount -> {
            auditCounter.incrementAndGet();
            return amount;
        })
        .reduce(Long::sum);
```

Nhiều vấn đề cùng tồn tại:

1. `findPrice` không phải phép biến đổi thuần nếu catalog đọc nguồn ngoài.
2. `Optional.empty()` từ catalog bị **loại khỏi pipeline**, khiến SKU thiếu bị bỏ qua.
3. `price * quantity` có thể tràn `long`.
4. `auditCounter` thay đổi trạng thái ngoài trong `map`.
5. `reduce(Long::sum)` với overload không có identity trả `Optional<Long>`; `empty` có thể là **nguồn không có dòng**, chứ không nói được một dòng thất bại.
6. Kết quả trông có vẻ là một tổng hợp hợp lệ ngay cả khi đã **mất dữ liệu**.

Cú pháp `flatMap(Optional::stream)` tự nó không sai. Nếu nghiệp vụ thật sự cần **lấy tất cả giá trị tìm thấy và bỏ qua những giá trị không có**, nó là phép biến đổi đúng. Nhưng với **tính tiền đơn hàng**, bỏ SKU thiếu có thể vi phạm hợp đồng.

## 13. Refactor theo ba trách nhiệm

Một hướng thiết kế:

```mermaid
flowchart TD
    A["OrderRequest bất biến"] --> B["Shell: tra giá qua CatalogPort"]
    B --> C{"SKU tồn tại?"}
    C -->|Không| D["Rejected: UNKNOWN_SKU"]
    C -->|Có| E["List<PricedLine>"]
    E --> F["Pure core: calculateQuote"]
    F --> G{"Có overflow?"}
    G -->|Có| H["Rejected: AMOUNT_OVERFLOW"]
    G -->|Không| I["Accepted: Quote bất biến"]
    I --> J["Shell: log/audit/persist theo chính sách"]
    B -. "Lỗi kết nối" .-> K["Lỗi hạ tầng không được giả thành missing"]
```

Phân công:

| Thành phần | Trách nhiệm | Tính thuần |
| --- | --- | --- |
| `OrderRequest`, `PricedLine`, `ShippingPolicy` | Bảo vệ dữ liệu miền | Giá trị bất biến |
| `CatalogPort.findPrice` | Đọc giá ngoài hệ thống | **Không mặc nhiên thuần** |
| `resolveAndQuote` | Điều phối tra cứu và phân loại lỗi | Use case có dependency I/O |
| `calculateQuote` | Tính subtotal, fee, total | **Thuần theo dữ liệu ổn định** |
| `main`/adapter | In log, lưu, gửi phản hồi | **Có hiệu ứng có chủ đích** |

Điểm đánh giá quan trọng: **không cần ép tất cả vào `Stream.map` hoặc tạo một `Result/Monad` framework** mới đạt được thiết kế theo tư duy hàm. Một vòng lặp ở shell có thể làm nguyên nhân thất bại hiển thị rõ hơn một chuỗi generic dài.

## 14. Chương trình Java 17 chạy độc lập: thiết kế sau đánh giá

Lưu toàn bộ ví dụ sau thành `DesignEvaluationDemo.java`. Chương trình tự chứa, không cần Spring, database hay thư viện ngoài.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.OptionalLong;

public final class DesignEvaluationDemo {

    private DesignEvaluationDemo() {}

    // ========================================================
    // 1. Giá trị miền: bất biến và được kiểm tra.
    // ========================================================

    public record OrderLine(String sku, int quantity) {
        public OrderLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid order line"
                );
            }
        }
    }

    public record OrderRequest(List<OrderLine> lines) {
        public OrderRequest {
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);
        }
    }

    public record PricedLine(
            String sku,
            int quantity,
            long unitPriceVnd
    ) {
        public PricedLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    quantity <= 0 ||
                    unitPriceVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid priced line"
                );
            }
        }
    }

    public record ShippingPolicy(
            long freeFromVnd,
            long standardFeeVnd
    ) {
        public ShippingPolicy {
            if (freeFromVnd < 0L || standardFeeVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid policy"
                );
            }
        }
    }

    public record Quote(
            long subtotalVnd,
            long shippingFeeVnd,
            long totalVnd
    ) {}

    public enum RejectionCode {
        EMPTY_ORDER,
        UNKNOWN_SKU,
        AMOUNT_OVERFLOW
    }

    // ========================================================
    // 2. Kết quả miền: thành công và từ chối có tên.
    // ========================================================

    public sealed interface QuoteDecision
            permits Accepted, Rejected {}

    public record Accepted(Quote quote)
            implements QuoteDecision {
        public Accepted {
            Objects.requireNonNull(quote, "quote");
        }
    }

    public record Rejected(
            RejectionCode code,
            String detail
    ) implements QuoteDecision {
        public Rejected {
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(detail, "detail");
        }
    }

    // ========================================================
    // 3. Catalog port: vắng SKU KHÁC lỗi adapter.
    // ========================================================

    @FunctionalInterface
    public interface CatalogPort {
        OptionalLong findPrice(String sku);
    }

    // ========================================================
    // 4. Pure core: phép tính không đọc Catalog.
    // ========================================================

    public static Quote calculateQuote(
            List<PricedLine> source,
            ShippingPolicy policy
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        List<PricedLine> lines = List.copyOf(source);

        if (lines.isEmpty()) {
            throw new IllegalArgumentException(
                    "Priced lines must not be empty"
            );
        }

        long subtotal = lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceVnd(),
                        (long) line.quantity()
                ))
                .reduce(0L, Math::addExact);

        long fee = subtotal >= policy.freeFromVnd()
                ? 0L
                : policy.standardFeeVnd();

        long total = Math.addExact(subtotal, fee);
        return new Quote(subtotal, fee, total);
    }

    // ========================================================
    // 5. Application shell: tra cứu và phân loại lỗi.
    // ========================================================

    public static QuoteDecision resolveAndQuote(
            OrderRequest request,
            CatalogPort catalog,
            ShippingPolicy policy
    ) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(catalog, "catalog");
        Objects.requireNonNull(policy, "policy");

        if (request.lines().isEmpty()) {
            return new Rejected(
                    RejectionCode.EMPTY_ORDER,
                    "Order contains no lines"
            );
        }

        List<PricedLine> priced = new ArrayList<>();

        // Cố ý dùng vòng lặp:
        // - giữ SKU gây lỗi
        // - không silently skip Optional.empty()
        // - để I/O ở shell thay vì trong Stream.map
        for (OrderLine line : request.lines()) {
            OptionalLong possible =
                    catalog.findPrice(line.sku());

            if (possible.isEmpty()) {
                return new Rejected(
                        RejectionCode.UNKNOWN_SKU,
                        line.sku()
                );
            }

            priced.add(new PricedLine(
                    line.sku(),
                    line.quantity(),
                    possible.getAsLong()
            ));
        }

        // Chỉ phân loại lỗi số học của pure core.
        // Không catch mọi lỗi catalog thành UNKNOWN_SKU.
        try {
            return new Accepted(
                    calculateQuote(priced, policy)
            );
        } catch (ArithmeticException overflow) {
            return new Rejected(
                    RejectionCode.AMOUNT_OVERFLOW,
                    "Total cannot fit in long"
            );
        }
    }

    // ========================================================
    // 6. Boundary thực thi hiệu ứng có chủ đích.
    // ========================================================

    public static void main(String[] args) {
        CatalogPort catalog = sku -> switch (sku) {
            case "BOOK" -> OptionalLong.of(100_000L);
            case "PEN" -> OptionalLong.of(40_000L);
            default -> OptionalLong.empty();
        };

        OrderRequest request = new OrderRequest(List.of(
                new OrderLine("BOOK", 2),
                new OrderLine("PEN", 1)
        ));

        ShippingPolicy policy =
                new ShippingPolicy(300_000L, 20_000L);

        QuoteDecision decision =
                resolveAndQuote(request, catalog, policy);

        if (decision instanceof Accepted accepted) {
            // Audit/notification/HTTP response thuộc shell.
            System.out.println(
                    "QUOTE totalVnd=" +
                    accepted.quote().totalVnd()
            );
            // QUOTE totalVnd=260000
        } else if (decision instanceof Rejected rejected) {
            System.err.println(
                    "REJECTED " + rejected.code() +
                    ": " + rejected.detail()
            );
        }
    }
}
```

### 14.1. Vì sao đoạn code này ít “hàm giả” hơn?

Trong `calculateQuote`, `mapToLong` thật sự biến `PricedLine` thành số tiền của từng dòng. `reduce` thật sự tổng hợp các số tiền.

Trong `resolveAndQuote`, vòng lặp có nghĩa nghiệp vụ: **tra cứu từng SKU và dừng với một lỗi có tên khi thiếu giá**. Không dùng `map` để giấu I/O và không dùng `flatMap(OptionalLong::stream)` để làm biến mất dòng hàng.

Trong `main`, `System.out.println` là **hiệu ứng đầu ra** ở ranh giới. Nó không nằm trong phép tính thuần nên có thể được thay bằng adapter HTTP/audit mà không sửa `calculateQuote`.

### 14.2. Tại sao vẫn dùng OptionalLong?

`OptionalLong` ở `CatalogPort` có một ý nghĩa duy nhất: **SKU có hoặc không có giá**. Nó tránh boxing `Long` và không cho phép truyền một `null` làm giá.

Nếu catalog mất kết nối, implementation thật phải báo **lỗi nguồn** khác vắng SKU. Trong demo, `resolveAndQuote` không bắt chung `RuntimeException` quanh lookup. Một hệ thống production có thể dùng một `Result/LookupFailure` có tên, nhưng không cần tăng độ phức tạp ví dụ chỉ để chứng minh rằng mọi API đều phải có nhiều wrapper.

### 14.3. Những giới hạn cần ghi rõ

- `CatalogPort` chưa bảo đảm giá của nhiều SKU được đọc trong cùng một snapshot hoặc transaction; ứng dụng thực tế cần chính sách khóa giá.
- Demo chưa xử lý thuế, khuyến mãi, tiền đa đơn vị hoặc làm tròn.
- `OrderRequest` sao chép list; `OrderLine` chỉ chứa `String` và primitive nên phần tử là giá trị ổn định. Nếu chứa array/list mutable thì cần defensive copy sâu hơn.
- `Math.multiplyExact` và `Math.addExact` chỉ xử lý **overflow số nguyên**, không thay thế kiểm tra hợp đồng nghiệp vụ.
- Nếu audit phải là một phần giao dịch bắt buộc, cần transaction/outbox ở shell thay vì tin việc in stdout thành công là đã lưu bền vững.
- Catalog có thể có side effect dù API chỉ trả `OptionalLong`; ta không gọi `resolveAndQuote` là pure.

## 15. JUnit 5: kiểm thử đúng thứ cần bảo vệ khi refactor

Khi chuyển từ pipeline có nhiều `map` sang core/shell, điều quan trọng nhất là **không làm mất lỗi và không thay đổi giá trị**.

Giả sử `DesignEvaluationDemo.java` ở cùng package với tệp test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.OptionalLong;
import org.junit.jupiter.api.Test;

class DesignEvaluationDemoTest {

    private static final DesignEvaluationDemo.ShippingPolicy POLICY =
            new DesignEvaluationDemo.ShippingPolicy(
                    300_000L, 20_000L
            );

    @Test
    void quoteHasExpectedAmount() {
        var request = new DesignEvaluationDemo.OrderRequest(
                List.of(
                        new DesignEvaluationDemo.OrderLine(
                                "BOOK", 2
                        ),
                        new DesignEvaluationDemo.OrderLine(
                                "PEN", 1
                        )
                )
        );

        DesignEvaluationDemo.CatalogPort catalog =
                sku -> switch (sku) {
                    case "BOOK" -> OptionalLong.of(100_000L);
                    case "PEN" -> OptionalLong.of(40_000L);
                    default -> OptionalLong.empty();
                };

        assertEquals(
                new DesignEvaluationDemo.Accepted(
                        new DesignEvaluationDemo.Quote(
                                240_000L,
                                20_000L,
                                260_000L
                        )
                ),
                DesignEvaluationDemo.resolveAndQuote(
                        request, catalog, POLICY
                )
        );
    }

    @Test
    void unknownSkuIsNotSilentlyDropped() {
        var request = new DesignEvaluationDemo.OrderRequest(
                List.of(
                        new DesignEvaluationDemo.OrderLine(
                                "MISSING", 1
                        ),
                        new DesignEvaluationDemo.OrderLine(
                                "BOOK", 1
                        )
                )
        );

        DesignEvaluationDemo.CatalogPort catalog =
                sku -> OptionalLong.empty();

        assertEquals(
                new DesignEvaluationDemo.Rejected(
                        DesignEvaluationDemo.RejectionCode.UNKNOWN_SKU,
                        "MISSING"
                ),
                DesignEvaluationDemo.resolveAndQuote(
                        request, catalog, POLICY
                )
        );
    }

    @Test
    void emptyOrderHasDistinctOutcome() {
        var request = new DesignEvaluationDemo.OrderRequest(
                List.of()
        );

        DesignEvaluationDemo.CatalogPort catalog =
                sku -> OptionalLong.of(100L);

        assertEquals(
                new DesignEvaluationDemo.Rejected(
                        DesignEvaluationDemo.RejectionCode.EMPTY_ORDER,
                        "Order contains no lines"
                ),
                DesignEvaluationDemo.resolveAndQuote(
                        request, catalog, POLICY
                )
        );
    }

    @Test
    void arithmeticOverflowIsNotWrapped() {
        var request = new DesignEvaluationDemo.OrderRequest(
                List.of(
                        new DesignEvaluationDemo.OrderLine(
                                "BIG", 2
                        )
                )
        );

        DesignEvaluationDemo.CatalogPort expensive =
                sku -> OptionalLong.of(Long.MAX_VALUE);

        assertEquals(
                new DesignEvaluationDemo.Rejected(
                        DesignEvaluationDemo.RejectionCode.AMOUNT_OVERFLOW,
                        "Total cannot fit in long"
                ),
                DesignEvaluationDemo.resolveAndQuote(
                        request, expensive, POLICY
                )
        );
    }

    @Test
    void infrastructureFailureIsNotUnknownSku() {
        var request = new DesignEvaluationDemo.OrderRequest(
                List.of(
                        new DesignEvaluationDemo.OrderLine(
                                "BOOK", 1
                        )
                )
        );

        DesignEvaluationDemo.CatalogPort failing =
                sku -> {
                    throw new IllegalStateException(
                            "Catalog unavailable"
                    );
                };

        assertThrows(
                IllegalStateException.class,
                () -> DesignEvaluationDemo.resolveAndQuote(
                        request, failing, POLICY
                )
        );
    }

    @Test
    void pureCoreCannotMutateTheCallerList() {
        var source = new java.util.ArrayList<>(
                List.of(
                        new DesignEvaluationDemo.PricedLine(
                                "BOOK", 2, 100_000L
                        )
                )
        );

        var before = List.copyOf(source);

        var first = DesignEvaluationDemo.calculateQuote(
                source, POLICY
        );

        var second = DesignEvaluationDemo.calculateQuote(
                source, POLICY
        );

        assertEquals(before, source);
        assertEquals(first, second);
        assertEquals(220_000L, first.totalVnd());
    }

    @Test
    void exactShippingThresholdIsIncluded() {
        var lines = List.of(
                new DesignEvaluationDemo.PricedLine(
                        "BOOK", 3, 100_000L
                )
        );

        assertEquals(
                0L,
                DesignEvaluationDemo.calculateQuote(
                        lines, POLICY
                ).shippingFeeVnd()
        );
    }
}
```

### 15.1. Test trên chứng minh gì và chưa chứng minh gì?

**Có kiểm tra:**

- Giá trị báo giá cho dữ liệu đã biết.
- SKU không tìm thấy không bị `flatMap` loại bỏ.
- Giỏ rỗng có kết quả khác SKU thiếu.
- Overflow được phân loại, không tạo giá trị sai.
- Lỗi catalog không bị đổi thành “không tìm thấy”.
- Hàm tính có thể được gọi lặp lại trên cùng dữ liệu.
- Quy tắc biên miễn phí vận chuyển dùng `>=`.

**Chưa chứng minh toàn bộ:**

- Catalog thật có timeout/retry/transaction đúng.
- `main` đã có logging bền vững hoặc exit code production.
- Không có side effect nào được thêm vào code sau này.
- Nhiều request đồng thời được điều phối an toàn trong mọi môi trường.

Vì vậy vẫn cần code review về dependency, integration test cho adapter và kiểm tra hành vi vận hành.

## 16. Kiểm thử riêng tính eager/lazy của Optional fallback

Một unit test có thể làm lộ khác biệt giữa `orElse` và `orElseGet`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class OptionalFallbackTest {

    @Test
    void orElseEvaluatesFallbackEvenWhenPresent() {
        AtomicInteger calls = new AtomicInteger();

        String value = Optional.of("KNOWN").orElse(
                expensiveFallback(calls)
        );

        assertEquals("KNOWN", value);
        assertEquals(1, calls.get());
    }

    @Test
    void orElseGetDoesNotInvokeSupplierWhenPresent() {
        AtomicInteger calls = new AtomicInteger();

        String value = Optional.of("KNOWN").orElseGet(
                () -> expensiveFallback(calls)
        );

        assertEquals("KNOWN", value);
        assertEquals(0, calls.get());
    }

    @Test
    void orElseGetInvokesSupplierForEmpty() {
        AtomicInteger calls = new AtomicInteger();

        String value = Optional.<String>empty().orElseGet(
                () -> expensiveFallback(calls)
        );

        assertEquals("FALLBACK", value);
        assertEquals(1, calls.get());
    }

    private static String expensiveFallback(
            AtomicInteger calls
    ) {
        calls.incrementAndGet();
        return "FALLBACK";
    }
}
```

Đây là bài test **ngữ nghĩa API**, không phải gợi ý để đưa side effect vào mọi supplier. Mục tiêu là biết **khi nào** fallback chạy, đặc biệt khi nó đắt hoặc có I/O.

## 17. Đánh giá theo bốn trục thay vì đếm lambda

Một code review có thể dùng bốn trục:

| Trục | Câu hỏi | Dấu hiệu đạt |
| --- | --- | --- |
| **Ngữ nghĩa giá trị** | Mapper có thực sự biến đổi đầu vào thành kết quả? | Có tên phép biến đổi, kiểu và invariant rõ |
| **Hiệu ứng và ownership** | I/O, mutation, logging xảy ra ở đâu? | Effect ở boundary, có chính sách lỗi/thứ tự |
| **Thông tin lỗi** | Missing, invalid và failure có bị gộp không? | Nhánh lỗi cần thiết được giữ |
| **Khả năng theo dấu** | Có thể giải thích một kết quả và đặt breakpoint? | Các bước miền có tên, không phải chuỗi wrapper mơ hồ |

Đừng biến bảng thành “càng ít lambda càng được điểm cao”. Một stream xử lý dữ liệu thuần với nhiều `map` có thể rất tốt. Một vòng lặp dài trộn network, mutation và phép tính cũng có thể khó hiểu.

### 17.1. Những câu hỏi có ích trong pull request

- Bước nào trong pipeline là **pure transform**?
- Có callback nào ghi trạng thái chia sẻ không?
- Nếu terminal đổi từ `toList` sang `count`, ứng dụng có mất một effect quan trọng không?
- Nếu source được chạy parallel, kết quả giá trị có còn đúng không?
- Optional empty ở đây đại diện cho điều gì?
- Có lỗi nào được ép sang empty hoặc default mà không có lý do?
- Mỗi `map` có thêm giá trị hoặc hợp đồng gì?
- Nếu refactor bằng `flatMap`, có làm mất group/position/reason không?
- Tên method có diễn đạt **khả năng thiếu**, **lỗi** và **thời điểm thực thi** không?
- Các case biên và lỗi hạ tầng đã có regression tests chưa?

## 18. Ví dụ phụ: stateful filter gây lỗi kết quả

Một predicate đếm số phần tử đã nhìn thấy:

```java
AtomicInteger position = new AtomicInteger();

List<Integer> selected = values.parallelStream()
        .filter(value -> position.incrementAndGet() <= 3)
        .toList();
```

Kết quả **không biểu diễn “ba phần tử đầu tiên của nguồn”** một cách đáng tin cậy: thứ tự callback trên parallel stream khác encounter order, còn bộ đếm gắn với lịch thực thi.

Nếu yêu cầu lấy **ba phần tử đầu tiên theo encounter order**:

```java
List<Integer> selected = values.stream()
        .limit(3)
        .toList();
```

Với nguồn có thứ tự, `limit(3)` diễn đạt trực tiếp ngữ nghĩa cần giữ. Trên parallel stream có thứ tự, `limit` vẫn phải tôn trọng encounter order nhưng có thể đắt hơn về hiệu năng; hãy đo nếu cần.

Nếu yêu cầu là “chọn ngẫu nhiên ba phần tử”, đó là một bài toán khác với chính sách random/seed riêng; không được giả lập bằng bộ đếm trong predicate chạy song song.

## 19. Ví dụ phụ: identity mapper và nguồn null

Giả sử:

```java
List<String> output = input.stream()
        .map(java.util.function.Function.identity())
        .toList();
```

Nếu chỉ muốn một list không sửa được từ dữ liệu nguồn, `List.copyOf(input)` có thể trực tiếp hơn, nhưng phải lưu ý **khác biệt về null**:

- `Stream.toList()` có thể tạo một list không cho sửa nhưng chứa `null` nếu stream có null.
- `List.copyOf(input)` **không cho phép phần tử null** và ném `NullPointerException` nếu gặp.

Do đó, **không thay hai biểu thức chỉ dựa trên cảm giác chúng giống nhau**. Mỗi refactor phải bảo toàn miền dữ liệu và chính sách null.

Nếu đầu vào được bảo đảm không null và có quyền sở hữu phù hợp, `List.copyOf` là lựa chọn đơn giản cho snapshot. Nếu null có ý nghĩa nghiệp vụ, tốt hơn nên mô hình hóa rõ thay vì để null luồn qua pipeline.

### 19.1. Identity mapper không nhất thiết tạo bản sao sâu

`toList()` hoặc `List.copyOf` chỉ thao tác ở cấp container; nếu phần tử là object mutable, bên ngoài vẫn có thể sửa nội dung phần tử qua alias. **Một list không cho sửa không biến các phần tử mutable thành bất biến**.

## 20. Trường hợp Optional không nên đổi thành exception

Có những API mà “không tìm thấy” là kết quả bình thường:

```java
Optional<UserPreference> findPreference(
        String userId
);
```

Nếu người dùng chưa thiết lập preference, trả empty có thể đúng và dễ đọc. Đừng mặc nhiên đổi thành `orElseThrow` rồi buộc mọi caller catch exception.

Ngược lại:

```java
UserPreference requirePreference(
        String userId
);
```

có thể biểu diễn nghiệp vụ “phải có” và được phép ném một ngoại lệ có tên hoặc trả một result lỗi. Khác biệt này cần được đặt ở **hợp đồng của method**, không suy ra từ sở thích cú pháp.

### 20.1. Khi nào `Optional<List<T>>` có giá trị?

Ví dụ một response có ba trạng thái:

1. Chưa tải báo cáo.
2. Đã tải và không có dòng.
3. Đã tải và có dòng.

`Optional<List<T>>` có thể giúp phân biệt **không có response** và **response rỗng**. Nhưng nếu ứng dụng còn cần phân biệt **đang tải**, **lỗi** và **không có dữ liệu**, một state machine kiểu miền có tên (`Loading`, `Failed`, `Ready`) thường dễ hiểu hơn.

Tính phù hợp của Optional phụ thuộc **số trạng thái thật cần phân biệt**, không phụ thuộc độ ngắn của type signature.

## 21. Quy trình refactor thiết kế có smell

Một quy trình thực hành nên có các bước sau.

### Bước 1 — Ghi hợp đồng hiện tại

Tạo bảng trường hợp:

| Đầu vào/trạng thái | Hành vi đúng phải giữ |
| --- | --- |
| Có mọi SKU, giá hợp lệ | Báo giá đúng |
| Không có SKU | Từ chối với đúng SKU |
| Catalog lỗi | Báo lỗi hạ tầng, không giả thành empty |
| Số tiền tràn | Báo lỗi tính toán |
| Đơn rỗng | Báo trạng thái riêng |
| Có audit | Chỉ ghi theo policy được mô tả |
| Có yêu cầu thứ tự | Bảo toàn encounter order hoặc thứ tự nghiệp vụ |
| Input mutable | Chụp snapshot ở ranh giới |

Nếu không có bảng này, một `flatMap` hoặc một vòng lặp mới có thể thay đổi behavior mà test đơn giản không thấy.

### Bước 2 — Đánh dấu callback có effect

Tìm:

```text
logger / System.out
repository.save / HTTP
Clock.now / Math.random
AtomicInteger / shared mutable list
cache mutable state
Files / JDBC / transaction
```

Không phải API nào cũng phải xóa. Chỉ cần xác định **effect đang nằm ở đâu**, ai quản lý, có phụ thuộc thứ tự và lỗi không.

### Bước 3 — Phân biệt mapper thật với mapper giả

Ghi loại cho mỗi bước:

```text
map(String::strip)                 → data transformation
map(x -> x)                        → identity/pass-through
map(x -> { audit(x); return x; })  → side effect disguised as map
flatMap(Optional::stream)          → drops missing positions
map(x -> Optional.of(x))           → adds Optional layer
```

Sau đó hỏi từng phép có bảo toàn hoặc thay đổi dữ liệu **đúng hợp đồng** không.

### Bước 4 — Chọn kiểu kết quả giữ đủ thông tin

- `Optional<T>` khi chỉ cần có/không.
- `List<T>` rỗng khi “không có phần tử” là kết quả bình thường.
- Sealed result hoặc `Result<T,E>` được định nghĩa rõ khi cần nhiều nhánh lỗi.
- `CompletableFuture<T>` khi kết quả thực sự bất đồng bộ và có ownership rõ.
- Kiểu miền có tên khi nhiều lớp lồng làm người đọc khó phân biệt trạng thái.

**Không** chuyển mọi lỗi thành empty hoặc null để chữ ký ngắn đi.

### Bước 5 — Tách functional core khỏi imperative shell

- Adapter đọc dữ liệu, tra catalog, ghi log và quản lý tài nguyên.
- Pure core nhận giá trị bất biến và trả kết quả giá trị.
- Use case kết nối, phân loại lỗi và quyết định effect xảy ra khi nào.

### Bước 6 — Refactor từng phần với test bảo vệ

Viết test thành công, missing, lỗi hạ tầng, overflow, empty và boundary. Nếu thay Stream từ tuần tự sang parallel, kiểm tra cả order và non-interference. Khi đổi thời điểm audit, cần test transaction/outbox tương ứng.

### Bước 7 — Đánh giá sau refactor

Câu hỏi không phải “đã xóa được mấy dòng?” mà là:

- Người đọc có thể chỉ ra nơi dữ liệu được biến đổi?
- Có thể chỉ ra nơi I/O xảy ra?
- Lỗi nào đến từ nguồn nào?
- Có thể tạo regression test chỉ từ các giá trị?
- Có cần nhảy qua nhiều lambda/wrapper vô nghĩa để hiểu một khoản tiền?

Nếu câu trả lời tốt hơn mà behavior vẫn được giữ, refactor có giá trị.

## 22. Khi nào nên giữ các abstraction?

Không có luật “cấm tất cả wrapper”.

### 22.1. `Optional` có hợp đồng rõ

`Optional<Customer>` là hợp lý khi customer có thể không tồn tại và không có lý do lỗi riêng cần biểu diễn.

### 22.2. Sealed result có nhiều nhánh nghiệp vụ

Một `QuoteDecision` phân biệt `Accepted` và `Rejected(UNKNOWN_SKU)` có thể dài hơn `Optional<Quote>`, nhưng giữ thông tin người dùng và vận hành cần.

### 22.3. Hàm bậc cao tái sử dụng quy tắc thật

`Predicate<Order>` được truyền vào một bộ lọc chung có thể hữu ích khi policy khác nhau theo ngữ cảnh; nhưng predicate phải không phụ thuộc state nếu pipeline cần stateless/parallel.

### 22.4. Effectful method có tên rõ

Một `NotificationGateway.send` tại shell hoàn toàn phù hợp. Vấn đề là không dùng `map` để che rằng thao tác gửi có thể thất bại hoặc bị chạy thiếu.

### 22.5. Generic Result có thể đúng

Trong một codebase có nhiều workflow cùng mô hình `Success/Error`, `Result<T,E>` có thể giảm trùng logic. Nhưng **JDK 17 không có generic `Result` chuẩn**, cần định nghĩa hoặc dùng thư viện với luật xử lý lỗi rõ.

### 22.6. Kiểu bất biến không phải lớp bọc thừa

Một `NonBlankSku`, `MoneyVnd` hoặc `ValidatedOrder` giúp giữ bất biến và giảm lỗi trao đổi tham số; chúng thường đáng giá hơn `String` hoặc `long` trần khi domain có nhiều quy tắc.

## 23. Checklist review cuối cùng

- [ ] Mỗi lambda trong pipeline có **vai trò được xác định**: transform, filter, reduce hay effect.
- [ ] Không có phép ghi I/O, database hoặc trạng thái chia sẻ bị giấu trong `map`/`peek` vì “tiện tay”.
- [ ] Không dựa vào số lần/thứ tự chạy của intermediate Stream callbacks.
- [ ] Không dùng `parallelStream` với mutation ngoài hoặc predicate phụ thuộc bộ đếm.
- [ ] `map` identity hoặc pass-through được giữ vì lý do thực tế, không chỉ để tạo pipeline dài.
- [ ] `Optional.empty()` chỉ biểu diễn **vắng mặt được định nghĩa**, không thay mọi lỗi.
- [ ] `orElse` và `orElseGet` được chọn đúng với chi phí và thời điểm fallback.
- [ ] `isPresent/get` không che một trường hợp empty chưa xử lý; dùng phân nhánh rõ hoặc `orElseThrow` theo contract.
- [ ] Nested Optional, List/Optional và Future được giữ hoặc flatten có căn cứ về **thông tin bị mất**.
- [ ] Không đổi `map` thành `flatMap` chỉ vì muốn ít dấu ngoặc hơn.
- [ ] Nếu có result lỗi, tên lỗi/nhánh lỗi giúp người đọc hành động.
- [ ] Adapter và pure core có ranh giới rõ, đầu vào/đầu ra giá trị ổn định.
- [ ] Record/List/Map không rò mutable aliases gây thay đổi kết quả.
- [ ] Có test cho success, missing, invalid, infrastructure failure, overflow và boundary.
- [ ] Một refactor không làm mất effect bắt buộc hoặc thay đổi thứ tự/transaction mà chưa có thiết kế.
- [ ] Tên method nói rõ đang tính giá trị hay thực hiện effect.
- [ ] Người mới đọc có thể tìm đúng nơi gây lỗi mà không theo dấu qua nhiều wrapper không mang nghĩa.

Checklist là **gợi ý review**, không phải thang điểm trừng phạt. Một thiết kế đúng có thể dùng nhiều lambda hoặc Optional; điều quan trọng là **hợp đồng, khả năng suy luận và xử lý hiệu ứng chính xác**.

## 24. Những hiểu lầm thường gặp

**“Viết lambda thì tự động thuần.”** Không. Lambda có thể ghi I/O, đổi state hoặc đọc clock.

**“Tất cả `map` đều chạy ngay.”** Không. `Optional.map` chạy ngay khi present, còn intermediate `Stream.map` lazy.

**“Có terminal operation thì mọi mapper chắc chắn chạy một lần.”** Không. Short-circuit và tối ưu như `count()` có thể bỏ qua callback.

**“`peek` là nơi thích hợp để gửi email.”** Không. Nó không bảo đảm các tác dụng phụ kinh doanh được thực hiện đầy đủ.

**“`AtomicInteger` làm mapper thuần.”** Không. Nó chỉ cung cấp thao tác cập nhật nguyên tử, còn side effect vẫn tồn tại.

**“`parallelStream` giữ thứ tự các hành động `forEach`.”** Không. `forEachOrdered` có hợp đồng về terminal action order, không bảo đảm thứ tự mọi callback hoặc hiệu ứng bất đồng bộ.

**“`map<T,T>` là giả vì kiểu không đổi.”** Sai. Chuẩn hóa dữ liệu trong cùng một kiểu có thể là phép biến đổi quan trọng.

**“`map(x -> x)` luôn sai.”** Không. Có thể dùng trong luật identity hoặc generic composition, nhưng với business pipeline thường là tầng thừa.

**“`flatMap(Optional::stream)` luôn làm dữ liệu đẹp hơn.”** Không. Nó bỏ vị trí vắng mặt; với báo giá có thể làm mất SKU.

**“`Optional.empty()` nghĩa là truy vấn thành công nhưng không có dữ liệu.”** Chỉ đúng nếu hợp đồng đã định nghĩa vậy. Không dùng để che lỗi hạ tầng.

**“Dùng Optional cho mọi field luôn tránh null tốt nhất.”** Không. Cần xem mô hình patch, serialization, invariant và trạng thái miền.

**“`orElse` chỉ tính default khi empty.”** Không. Đối số được đánh giá trước khi gọi method; `orElseGet` mới là supplier chỉ chạy khi empty.

**“`isPresent/get` luôn anti-pattern.”** Không tuyệt đối. Nhánh tường minh có thể rõ, nhưng `get` không kiểm soát có nguy cơ ném lỗi mơ hồ.

**“Optional không thể đi với collection.”** Không phải lệnh cấm; câu hỏi là có cần phân biệt absent list và empty list không.

**“Nested Optional luôn nên flatten.”** Không nếu có hai loại vắng mặt độc lập; dù vậy kiểu miền có tên có thể dễ đọc hơn.

**“Thay mọi Stream bằng vòng lặp là functional hơn.”** Không. Hãy chọn biểu diễn dễ bảo toàn hợp đồng nhất.

**“Core thuần làm mọi lỗi I/O biến mất.”** Không. I/O vẫn ở shell/adapter và cần test riêng.

**“Refactor thành ít dòng là thành công.”** Không nếu nó đổi error semantics, mất SKU hoặc bỏ effect bắt buộc.

## 25. Bài tập vận dụng

### Bài 1 — Nhận diện side effect trong lambda

Xét:

```java
AtomicInteger count = new AtomicInteger();

List<Integer> output = values.stream()
        .map(value -> {
            count.incrementAndGet();
            return value * 2;
        })
        .toList();
```

Hãy nêu đâu là phép biến đổi giá trị, đâu là effect. Viết lại để mapper thuần và số lượng kết quả được tính từ output. Trường hợp nào đếm đầu ra **không đồng nghĩa** đếm số callback đã thực thi?

### Bài 2 — `count` và callback bị bỏ qua

Giải thích vì sao:

```java
List.of("A", "B", "C").stream()
        .peek(System.out::println)
        .count();
```

có thể trả `3` mà không in gì. Đề xuất nơi đặt audit khi nghiệp vụ cần ghi sự kiện cho cả ba phần tử.

### Bài 3 — Race condition với ArrayList

Một parallel stream gọi `sharedList.add` trong `forEach`. Hãy chỉ ra hai rủi ro: mất/sai dữ liệu và thứ tự không xác định. Viết pipeline bằng `map(...).toList()` để lấy kết quả bất biến theo encounter order khi nguồn là `List`.

### Bài 4 — Stateful predicate

Một predicate chọn “ba phần tử đầu tiên” bằng `AtomicInteger.incrementAndGet() <= 3`. Tại sao nó sai khi chạy song song? Viết lại bằng `limit(3)` trên nguồn có thứ tự và giải thích các tiền đề.

### Bài 5 — Chuỗi map giả

Cho:

```java
items.stream()
        .map(x -> x)
        .map(x -> { logger.info("{}", x); return x; })
        .map(x -> { repository.save(x); return x; })
        .toList();
```

Hãy phân loại từng `map`, nêu rủi ro nếu terminal được đổi thành `count()` và đề xuất thiết kế core/shell có transaction hoặc chính sách xử lý lỗi rõ.

### Bài 6 — Optional và nhiều loại lỗi

Một hàm `lookupProduct` trả empty cho cả SKU không tồn tại, timeout và lỗi quyền. Thiết kế một kiểu kết quả mới phân biệt ba trường hợp. Giải thích hậu quả nếu logic tính tiền âm thầm loại SKU empty.

### Bài 7 — `orElse` vs `orElseGet`

Cho:

```java
String name = Optional.of("KNOWN")
        .orElse(expensiveFallback());
```

Khi nào `expensiveFallback` được gọi? Thay bằng `orElseGet` và viết test dùng `AtomicInteger` để quan sát sự khác nhau. Tại sao phép đổi không tự biến một fallback có I/O thành thuần?

### Bài 8 — `map` hay `flatMap`?

Hàm `findName(String id)` trả `Optional<String>`. Với `Optional<String> id`, hãy xác định kiểu của:

```java
id.map(this::findName)
id.flatMap(this::findName)
```

Nêu một tình huống thực sự cần giữ ba trạng thái của nested Optional, rồi đề xuất sealed interface đặt tên từng trạng thái.

### Bài 9 — List/Optional và mất vị trí

Một batch tra cứu ba mã cần trả kết quả tương ứng ba vị trí. Nếu chuyển `List<Optional<Customer>>` thành `List<Customer>` bằng flatten, dữ liệu nào mất? Đề xuất `LookupItem(requestedId, Optional<Customer>)` hoặc kiểu miền khác có tên.

### Bài 10 — Test phân biệt missing và failure

Viết test cho `DesignEvaluationDemo.resolveAndQuote` khi:

- Tồn tại mọi SKU.
- Có SKU không tồn tại.
- Catalog ném `IllegalStateException`.
- Đơn rỗng.
- Overflow khi nhân giá với quantity.

Lý giải vì sao một test chỉ kiểm tra giá trị tổng không thể phát hiện bug “bỏ SKU thiếu”.

### Bài 11 — Bài toán biên vận chuyển

Với `ShippingPolicy(300_000, 20_000)`, test subtotal `299_999`, `300_000` và `300_001`. Nếu code dùng `>` thay `>=`, trường hợp nào phát hiện lỗi? Vì sao một hàm thuần vẫn có thể sai nghiệp vụ?

### Bài 12 — Chọn Optional hay List

Một API tra báo cáo có “chưa chạy”, “đã chạy nhưng không có giao dịch” và “đã chạy có giao dịch”. So sánh `Optional<List<Transaction>>` với sealed type có ba nhánh. Nếu còn có trạng thái thất bại, nên thay đổi mô hình thế nào?

### Bài 13 — Review hàm bậc cao

Một helper nhận `Function<T,T>`, gọi callback rồi trả nguyên kết quả, nhưng được dùng ở một chỗ duy nhất chỉ để ghi log. Nó có giảm trùng lặp thực sự không? Hãy đổi tên/tổ chức API để effect rõ mà không tạo một framework generic không cần thiết.

### Bài 14 — Phân biệt số học và hợp đồng lỗi

Một pipeline tính `price * quantity` bằng `long`, sau đó dùng `Optional.empty()` khi exception xảy ra. Vì sao việc che overflow thành “không có giá” gây sai? Đề xuất đường lỗi tường minh, ví dụ `AMOUNT_OVERFLOW`, và vị trí bắt ngoại lệ thích hợp.

### Bài 15 — Refactor không thay đổi thứ tự effect

Một hệ thống đang ghi từng đơn sau khi tính xong mỗi đơn. Một refactor tạo `List<Quote>` toàn bộ rồi ghi sau. Trường hợp tính đơn thứ ba thất bại, hai thiết kế có thể để lại trạng thái ngoài khác nhau ra sao? Cần chính sách transaction/outbox nào trước khi kết luận refactor tương đương?

### Bài 16 — Phân tích hai kiểu map khác thời điểm

Viết test cho `Optional.of(1).map(...)` và `Stream.of(1).map(...)` bằng một biến đếm cục bộ được đóng trong `AtomicInteger`. Kiểm tra thời điểm callback chạy. Giải thích vì sao không dùng kết quả quan sát trên một terminal operation để tuyên bố callback Stream **luôn** chạy đủ.

### Bài 17 — Chứng minh một wrapper cần giữ

Chọn một trong các kiểu `Optional<Quote>`, `Result<Quote,QuoteError>` hoặc `CompletableFuture<Quote>`. Viết ba câu giải thích **thông tin nào** wrapper mang theo và điều gì sẽ mất nếu xóa nó. Không giả định `Result` có sẵn trong JDK.

### Bài 18 — Mini code review

Một đồng đội đề xuất:

```java
return source.parallelStream()
        .map(this::lookupPrice)
        .map(this::logPrice)
        .flatMap(Optional::stream)
        .reduce(0L, Long::sum);
```

Hãy soạn một review ngắn gồm:

1. Những **giả định chưa được chứng minh** về `lookupPrice` và `logPrice`.
2. Nguy cơ mất SKU khi flatten.
3. Điều kiện để parallel reduction hợp lệ.
4. Cách giữ lỗi tra cứu, tính tiền và logging ở đúng ranh giới.
5. Test regression cần thêm trước khi refactor.

### Câu hỏi tự kiểm tra

**Một pipeline dùng `map`, `flatMap` và `Optional`, không có vòng lặp nào, có tự động tuân theo lập trình hàm tốt không?**

**Không.** Cú pháp chỉ cho biết cách gọi API. Thiết kế tốt cần callback có hợp đồng rõ, biến đổi giá trị không gây hiệu ứng ẩn, xử lý vắng mặt đúng nghĩa, không che lỗi và bảo toàn thông tin khi hợp thành. Vòng lặp tại shell và một hàm pure core có tên thường dễ đánh giá hơn chuỗi map che tác dụng phụ.

## 26. Tổng kết

Khi đánh giá thiết kế theo phong cách hàm, **đừng thưởng điểm cho việc có nhiều lambda hay ít vòng lặp**. Hãy kiểm tra bản chất:

1. **Lambda có đang biến đổi dữ liệu hay che I/O/mutation?** `map` và `filter` cần callback phù hợp với hợp đồng không can thiệp nguồn; hiệu ứng nghiệp vụ nên có boundary rõ ràng.
2. **Chuỗi `map` có tạo giá trị thật hay chỉ kéo người đọc qua nhiều bước identity và log?** Giữ những phép chuyển đổi có ý nghĩa, loại tầng thừa, và không làm mất chính sách giao dịch khi tách effect.
3. **`Optional` có biểu diễn sự vắng mặt hợp lệ hay đang nuốt lỗi?** Dùng đúng `map`/`flatMap`, hiểu `orElse`/`orElseGet` và đặt tên các trạng thái nghiệp vụ khi một `empty` không đủ thông tin.

Một refactor có giá trị khi **kết quả đúng hơn hoặc dễ chứng minh hơn**, **nguyên nhân lỗi được giữ**, **tác dụng phụ xuất hiện đúng nơi**, và **bộ test bảo vệ hành vi trước/sau**. Đích đến của lập trình hàm trong Java không phải tránh mọi API mệnh lệnh, mà là **làm rõ dòng giá trị, hợp đồng dữ liệu và ranh giới hiệu ứng để phần mềm dễ hiểu, dễ tái sử dụng và đáng tin cậy hơn**.
