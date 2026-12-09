# Stream API dưới góc nhìn đặc tả phép biến đổi dữ liệu

Java Stream API cung cấp cách mô tả một chuỗi phép biến đổi và phép tổng hợp trên nguồn dữ liệu. Thay vì tự viết vòng lặp, tạo từng danh sách trung gian và quản lý chỉ số, người viết ghép các thao tác như lọc, ánh xạ, sắp xếp, nhóm và đếm thành một pipeline. Pipeline diễn đạt dữ liệu nào cần đi qua và kết quả cần được tạo ra; thư viện Stream điều phối việc thực thi theo hợp đồng của các thao tác đó.

Stream thường được xem là một ví dụ của phong cách khai báo trong Java. Điều này không có nghĩa mọi chi tiết đều tự động được suy ra: thứ tự các thao tác vẫn có ý nghĩa, các lambda vẫn do người viết cung cấp và tác dụng phụ vẫn có thể làm chương trình khó hiểu. Muốn dùng Stream tốt, cần nắm được pipeline mô tả điều gì, lúc nào nó chạy, nguồn dữ liệu có thứ tự ra sao và phép toán nào có thể làm thay đổi cách thực thi.

## 1. Bắt đầu từ yêu cầu dữ liệu

Giả sử hệ thống có danh sách đơn hàng và cần tạo danh sách tóm tắt gồm các đơn đã thanh toán, có tổng tiền từ một triệu đồng trở lên. Kết quả cần sắp xếp theo thời điểm tạo mới nhất trước, sau đó theo mã đơn tăng dần để phá hòa, và chỉ giữ tối đa năm đơn.

Ta có thể biểu diễn dữ liệu bằng các kiểu đơn giản:

```java
enum OrderStatus {
    PAID, PENDING, CANCELLED
}

record Order(
    String id,
    OrderStatus status,
    BigDecimal total,
    Instant createdAt
) {}

record OrderSummary(String id, BigDecimal total) {}
```

Các kiểu `record` trong ví dụ cần Java 16 trở lên. Stream API có từ Java 8; những ví dụ dùng `Collectors` có thể áp dụng với Java 8 nếu thay kiểu dữ liệu minh họa bằng class thông thường và bổ sung các import tương ứng.

Giả sử `orders` là `List<Order>`, `total` và `createdAt` không null. Yêu cầu nghiệp vụ có thể viết thành các điều kiện:

1. Giữ lại đơn có `status == PAID`.
2. Giữ lại đơn có `total >= 1_000_000`.
3. Sắp xếp `createdAt` giảm dần.
4. Nếu trùng thời điểm, sắp xếp `id` tăng dần.
5. Lấy tối đa năm đơn và chỉ trả về `id`, `total`.

Đây là hợp đồng của kết quả. Ta chưa cần quyết định phải tạo danh sách tạm nào, duyệt bằng chỉ số ra sao hoặc quản lý vòng lặp như thế nào.

## 2. Pipeline gồm nguồn, thao tác trung gian và thao tác kết thúc

Một pipeline Stream thường có ba phần:

```text
Nguồn dữ liệu
    |
    v
Các thao tác trung gian
filter -> sorted -> limit -> map
    |
    v
Thao tác kết thúc
collect -> List<OrderSummary>
```

- **Nguồn (source):** nơi cung cấp phần tử, ví dụ `Collection`, mảng, một hàm tạo stream hoặc một nguồn I/O.
- **Thao tác trung gian (intermediate operation):** mô tả phép biến đổi tiếp theo và trả về một Stream mới, ví dụ `filter`, `map`, `sorted`, `distinct`.
- **Thao tác kết thúc (terminal operation):** yêu cầu tạo kết quả hoặc tác dụng cuối cùng, ví dụ `collect`, `count`, `reduce`, `forEach`, `findFirst`.

Ví dụ cùng yêu cầu ở trên:

```java
BigDecimal minimum = new BigDecimal("1000000");

List<OrderSummary> summaries = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .sorted(
        Comparator.comparing(Order::createdAt)
            .reversed()
            .thenComparing(Order::id)
    )
    .limit(5)
    .map(order -> new OrderSummary(order.id(), order.total()))
    .collect(Collectors.toList());
```

Đọc từ trên xuống, pipeline nói rõ điều kiện giữ phần tử, thứ tự kết quả, giới hạn số phần tử và hình dạng dữ liệu đầu ra. Người đọc tập trung vào ý định biến đổi thay vì cách quản lý biến trung gian.

Stream không phải là một collection mới dùng để lưu dữ liệu. Nó là một cách nhìn và xử lý các phần tử từ nguồn. Nếu cần giữ kết quả để dùng lại, hãy kết thúc pipeline bằng một thao tác thu thập như `collect`.

## 3. Các thao tác trung gian thường gặp

### Lọc và ánh xạ

`filter` giữ lại phần tử thỏa điều kiện. `map` biến mỗi phần tử thành một giá trị khác, thường là phép biến đổi một-một.

```java
List<String> paidOrderIds = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .map(Order::id)
    .collect(Collectors.toList());
```

`flatMap` dùng khi mỗi phần tử có thể tạo ra một stream con, rồi các stream con được nối thành một luồng phẳng. Ví dụ, lấy tất cả sản phẩm từ danh sách đơn hàng:

```java
List<Product> products = orders.stream()
    .flatMap(order -> order.items().stream())
    .collect(Collectors.toList());
```

Khác biệt cốt lõi: `map` có thể biến một đơn thành một danh sách sản phẩm, tạo ra `Stream<List<Product>>`; `flatMap` biến danh sách đó thành một `Stream<Product>` gồm các sản phẩm riêng lẻ.

### Loại trùng, sắp xếp và giới hạn

- `distinct()` giữ các phần tử duy nhất theo `equals()` và `hashCode()`.
- `sorted()` sắp xếp theo thứ tự tự nhiên nếu kiểu phần tử hỗ trợ; `sorted(comparator)` dùng quy tắc so sánh được cung cấp.
- `limit(n)` giữ tối đa `n` phần tử đầu theo encounter order hiện có.
- `skip(n)` bỏ qua tối đa `n` phần tử đầu theo encounter order.

Ví dụ, `sorted(...).limit(5)` có nghĩa sắp xếp tập phần tử theo comparator rồi chọn năm phần tử đầu. Đổi thành `limit(5).sorted(...)` có nghĩa chọn năm phần tử đầu theo thứ tự gặp từ nguồn rồi mới sắp xếp năm phần tử đó. Hai pipeline không tương đương.

### Kiểm tra và quan sát

`peek()` cho phép quan sát phần tử đi qua pipeline, thường hữu ích khi gỡ lỗi:

```java
long paidCount = orders.stream()
    .peek(order -> logger.debug("Reading order {}", order.id()))
    .filter(order -> order.status() == OrderStatus.PAID)
    .count();
```

Không nên dùng `peek()` để thực hiện nghiệp vụ quan trọng. Pipeline có thể dừng sớm hoặc runtime có thể tối ưu cách thực thi; do đó không nên dựa vào side effect trong `peek()` để bảo đảm một hành động được thực hiện cho mọi phần tử. Nếu cần hành động có tác dụng phụ, hãy thiết kế nó thành một bước rõ ràng và chọn thao tác kết thúc có hợp đồng phù hợp.

## 4. Các thao tác kết thúc và cách tạo kết quả

Một số thao tác kết thúc phổ biến:

| Thao tác | Ý nghĩa | Kiểu kết quả thường gặp |
|---|---|---|
| `collect(...)` | Thu thập hoặc tổng hợp phần tử | Collection, Map hoặc đối tượng tổng hợp |
| `count()` | Đếm phần tử | `long` |
| `reduce(...)` | Kết hợp các phần tử thành một giá trị | Giá trị hoặc `Optional` |
| `forEach(...)` | Thực hiện hành động với từng phần tử | `void` |
| `findFirst()` | Lấy phần tử đầu theo encounter order nếu có | `Optional<T>` |
| `findAny()` | Lấy một phần tử bất kỳ | `Optional<T>` |
| `anyMatch`, `allMatch`, `noneMatch` | Kiểm tra điều kiện trên các phần tử | `boolean` |

Mỗi Stream chỉ được dùng cho một thao tác kết thúc. Sau khi đã gọi terminal operation, không được tiếp tục dùng lại chính stream đó; cần tạo một stream mới từ nguồn nếu muốn thực hiện pipeline khác.

### collect: thu thập vào collection

`collect` thường dùng khi muốn tạo danh sách, tập hợp hoặc map:

```java
Set<String> customerIds = orders.stream()
    .map(Order::customerId)
    .collect(Collectors.toSet());
```

`Collectors.toSet()` không cam kết một loại `Set` cụ thể hay thứ tự lặp. Nếu cần loại collection hoặc đặc tính thứ tự cụ thể, hãy chọn collector tường minh, ví dụ `Collectors.toCollection(LinkedHashSet::new)`.

`Collectors.toList()` cũng không cam kết kiểu triển khai hoặc khả năng sửa đổi cụ thể của danh sách được trả về. Nếu cần một `ArrayList` có thể thay đổi, dùng `Collectors.toCollection(ArrayList::new)`. Trong Java 16 trở lên, `Stream.toList()` trả về danh sách không thể sửa đổi; đừng nhầm nó với một danh sách luôn mutable.

### reduce: kết hợp thành một giá trị

`reduce` phù hợp với phép kết hợp có tính kết hợp (associative), ví dụ cộng các số:

```java
BigDecimal total = orders.stream()
    .map(Order::total)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

`BigDecimal.ZERO` là identity của phép cộng: cộng nó vào một giá trị không làm thay đổi giá trị đó. Với phiên bản `reduce` không có identity, kết quả là `Optional<T>` vì stream có thể rỗng:

```java
Optional<BigDecimal> totalIfPresent = orders.stream()
    .map(Order::total)
    .reduce(BigDecimal::add);
```

Identity và phép kết hợp phải đúng. Không nên chọn một giá trị identity tùy tiện hoặc dùng phép kết hợp không có tính kết hợp khi muốn xử lý song song, vì runtime có thể chia dữ liệu thành nhiều phần và kết hợp các kết quả con theo cách khác nhau.

### collect và reduce giải quyết hai kiểu công việc khác nhau

`reduce` thường tạo một giá trị bất biến bằng phép kết hợp. `collect` phù hợp với việc thu thập vào một vùng chứa có thể thay đổi, ví dụ `ArrayList`, `Map` hoặc collector tùy chỉnh. Không nên dùng `reduce` với một accumulator có tác dụng phụ sửa một collection dùng chung; hãy dùng `collect` với collector thích hợp.

## 5. Nhóm và phân vùng dữ liệu

`Collectors.groupingBy` gom phần tử theo một khóa và có thể áp dụng collector khác cho từng nhóm:

```java
Map<String, Long> paidCountByCustomer = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.counting()
    ));
```

Map kết quả có một khóa cho mỗi khách hàng xuất hiện trong dữ liệu đã lọc. Khách hàng không có đơn đã thanh toán sẽ không tự xuất hiện với giá trị 0. Nếu báo cáo cần mọi khách hàng, hãy kết hợp kết quả này với danh mục khách hàng và quy định giá trị mặc định rõ ràng.

`partitioningBy` chia phần tử thành hai nhóm theo một điều kiện boolean:

```java
Map<Boolean, List<Order>> paidAndOthers = orders.stream()
    .collect(Collectors.partitioningBy(
        order -> order.status() == OrderStatus.PAID
    ));
```

Khác với `groupingBy`, khóa của partition là `true` và `false`; collector phân vùng tạo hai nhóm tương ứng, kể cả khi một nhóm không có phần tử. Đây là lựa chọn phù hợp khi yêu cầu thực sự là chia thành hai phía đúng/sai.

Có thể lồng collector để tạo nhiều chỉ số cho mỗi nhóm:

```java
Map<String, OrderStats> statsByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.collectingAndThen(
            Collectors.toList(),
            group -> new OrderStats(
                group.size(),
                group.stream()
                    .map(Order::total)
                    .reduce(BigDecimal.ZERO, BigDecimal::add)
            )
        )
    ));
```

Trong hệ thống thực tế, có thể dùng `counting`, `summing`, `averaging`, `mapping`, `reducing` hoặc collector tùy chỉnh để tránh giữ toàn bộ danh sách nhóm nếu chỉ cần các giá trị tổng hợp.

## 6. Lazy evaluation: pipeline chỉ chạy khi có yêu cầu kết quả

Các thao tác trung gian của Stream thường không xử lý dữ liệu ngay khi được gọi. Chúng xây dựng pipeline mô tả công việc. Khi terminal operation chạy, pipeline mới được đánh giá.

```java
Stream<String> names = customers.stream()
    .filter(customer -> customer.active())
    .map(Customer::name);

// Chưa có terminal operation nên pipeline chưa được tiêu thụ.
long activeCount = names.count();
```

Lazy evaluation giúp thư viện có cơ hội kết hợp các phép toán, chỉ xử lý khi cần và dừng sớm với thao tác short-circuit. Ví dụ:

```java
boolean hasOverdue = invoices.stream()
    .filter(Invoice::isOverdue)
    .anyMatch(invoice -> invoice.amount().signum() > 0);
```

`anyMatch` có thể dừng ngay khi tìm được phần tử thỏa điều kiện. Pipeline không cần luôn đi hết nguồn nếu kết quả đã xác định.

Một số thao tác kết thúc có tính short-circuit như `anyMatch`, `allMatch`, `noneMatch`, `findFirst`, `findAny`. Một số thao tác trung gian như `limit` cũng giới hạn lượng phần tử cần xử lý. Tuy nhiên, không phải pipeline nào cũng có thể dừng sớm hiệu quả: `sorted()` thường phải xem toàn bộ dữ liệu trước khi xác định phần tử đầu tiên theo thứ tự toàn cục.

### Kết quả trên Stream rỗng

Một số thao tác có kết quả đáng chú ý khi nguồn không có phần tử:

| Thao tác | Kết quả trên Stream rỗng |
|---|---|
| `count()` | `0` |
| `findFirst()`, `findAny()` | `Optional.empty()` |
| `anyMatch(predicate)` | `false` |
| `allMatch(predicate)` | `true` |
| `noneMatch(predicate)` | `true` |
| `reduce(accumulator)` không có identity | `Optional.empty()` |
| `reduce(identity, accumulator)` | `identity` |

`allMatch` trả về `true` trên Stream rỗng vì không có phần tử phản ví dụ nào làm điều kiện sai; đây là đúng hiển nhiên (vacuous truth). Nếu nguồn là `Collection` và nghiệp vụ yêu cầu “có ít nhất một phần tử và tất cả đều hợp lệ”, có thể viết `!orders.isEmpty() && orders.stream().allMatch(...)`. Không thể tiêu thụ cùng một Stream hai lần để vừa đếm vừa kiểm tra; hãy tạo stream mới từ nguồn hoặc thu thập kết quả một lần theo cách phù hợp.

## 7. Stateless và stateful operations

Một số thao tác trung gian có thể xử lý từng phần tử độc lập:

- `filter`: quyết định giữ hay bỏ một phần tử dựa trên phần tử đó.
- `map`: biến đổi từng phần tử độc lập.
- `flatMap`: mở rộng một phần tử thành các phần tử khác.

Những thao tác này thường được gọi là stateless intermediate operations. Chúng không cần ghi nhớ toàn bộ phần tử trước đó để xử lý phần tử hiện tại.

Một số thao tác cần trạng thái hoặc thông tin từ nhiều phần tử:

- `sorted`: cần xác định thứ tự tương đối trên tập phần tử.
- `distinct`: cần biết phần tử đã gặp hay chưa.
- Một số dạng `limit` và `skip` cần theo dõi vị trí hoặc số lượng phần tử đã xử lý.

Đây là stateful intermediate operations. Chúng có thể cần buffer, đồng bộ hoặc phối hợp giữa các phần xử lý. Vì vậy, một pipeline có `sorted` có thể tốn bộ nhớ và công sức nhiều hơn pipeline chỉ có `filter` và `map`.

Phân biệt stateless/stateful giúp dự đoán chi phí, nhưng không phải lời hứa rằng từng phần tử luôn được xử lý đúng một lần hoặc theo một thứ tự gọi hàm cụ thể. Hãy dựa vào hợp đồng API, không dựa vào số lần lambda được gọi trong một lần chạy thử.

## 8. Encounter order và thứ tự kết quả

Encounter order là thứ tự phần tử mà nguồn Stream định nghĩa nếu nguồn có thứ tự. Một `List` có thứ tự theo vị trí phần tử; `HashSet` không cam kết thứ tự lặp ổn định. Các thao tác như `filter` và `map` trên ordered stream thường giữ encounter order. `sorted` thiết lập thứ tự theo comparator. `unordered()` cho phép pipeline bỏ yêu cầu duy trì encounter order khi yêu cầu đó không cần thiết.

Nếu cần kết quả theo thứ tự xác định, hãy nói rõ thứ tự bằng `sorted` hoặc dùng nguồn có thứ tự với hợp đồng phù hợp. Nếu comparator có thể xem hai phần tử khác nhau là bằng nhau, hãy thêm khóa phụ khi muốn thứ tự tái lập. `distinct()` dựa trên `equals()` và với stream có thứ tự sẽ giữ phần tử xuất hiện đầu tiên trong encounter order.

`findFirst()` chọn phần tử đầu theo encounter order nếu có; `findAny()` cho phép chọn bất kỳ phần tử nào. Khi xử lý song song, `findAny()` thường có nhiều tự do hơn cho runtime. Chọn thao tác phù hợp với hợp đồng: nếu ứng dụng chỉ cần một phần tử hợp lệ bất kỳ, đừng vô tình yêu cầu thứ tự đầu tiên.

## 9. Side effects và nguyên tắc non-interference

Các hàm truyền vào `filter`, `map`, `flatMap`, `sorted` hoặc các thao tác khác nên stateless và không can thiệp vào nguồn dữ liệu trong lúc pipeline đang chạy. Hai khái niệm cần nhớ:

- **Non-interference:** không làm thay đổi nguồn dữ liệu trong quá trình xử lý Stream theo cách vi phạm hợp đồng của nguồn.
- **Stateless behavior parameter:** kết quả xử lý một phần tử không phụ thuộc vào trạng thái thay đổi do xử lý các phần tử khác.

Ví dụ không nên làm:

```java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));

List<Integer> doubled = values.stream()
    .map(value -> {
        values.add(value * 2); // Sửa nguồn trong khi đang duyệt
        return value * 2;
    })
    .collect(Collectors.toList());
```

Đoạn mã này can thiệp vào nguồn đang được duyệt và có thể dẫn đến hành vi không xác định theo hợp đồng của Stream. Hãy tạo kết quả mới qua pipeline thay vì sửa collection nguồn.

Một ví dụ khác là dùng biến đếm bên ngoài trong lambda:

```java
int[] counter = {0};
long count = orders.parallelStream()
    .filter(order -> {
        counter[0]++;
        return order.status() == OrderStatus.PAID;
    })
    .count();
```

Đây là chia sẻ trạng thái có thể gây race condition khi xử lý song song. Ngay cả khi thay bằng bộ đếm thread-safe, side effect trong predicate vẫn khiến pipeline khó tối ưu và khó kiểm thử. Nếu muốn đếm số đơn, hãy dùng `count()` trên pipeline lọc.

Không phải mọi side effect đều bị cấm trong mọi tình huống, nhưng nên tách chúng khỏi phép biến đổi dữ liệu thuần túy. Nếu cần ghi log, lưu audit hoặc gọi dịch vụ, hãy thiết kế bước xử lý riêng, có xử lý lỗi và thứ tự rõ ràng.

## 10. Parallel streams: cùng hợp đồng, cách thực thi khác

Có thể yêu cầu xử lý song song bằng `parallelStream()` hoặc `stream().parallel()`:

```java
long paidCount = orders.parallelStream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .count();
```

Runtime có thể chia nguồn thành các phần, xử lý trên nhiều luồng rồi kết hợp kết quả. Để việc này an toàn, hàm xử lý nên không có side effect phụ thuộc thứ tự, và phép tổng hợp phải có quy tắc kết hợp phù hợp.

Parallel stream không tự động nhanh hơn sequential stream. Chi phí chia công việc, phối hợp luồng, kết hợp kết quả và truy cập dữ liệu có thể lớn hơn lợi ích song song. Các tác vụ nhỏ, I/O blocking, nguồn khó chia hoặc thao tác stateful có thể không phù hợp. Hãy đo trên dữ liệu và môi trường gần thực tế.

Với ordered stream, `forEach` không bảo đảm hành động được gọi theo encounter order; `forEachOrdered` yêu cầu thực hiện hành động theo thứ tự đó. Yêu cầu giữ thứ tự có thể làm giảm khả năng song song. Nếu không cần thứ tự, tránh áp đặt nó.

Không nên sửa collection dùng chung từ lambda trong parallel stream. Hãy dùng collector phù hợp để thư viện quản lý việc thu thập từng phần và kết hợp kết quả. Với `reduce`, identity phải đúng và accumulator/combiner cần tuân thủ các tính chất kết hợp theo hợp đồng.

## 11. Primitive streams và chi phí boxing

Java cung cấp `IntStream`, `LongStream` và `DoubleStream` cho dữ liệu số nguyên thủy. Chúng tránh một phần chi phí boxing/unboxing khi làm việc với `int`, `long`, `double`:

```java
int totalQuantity = orders.stream()
    .flatMapToInt(order -> order.items().stream()
        .mapToInt(OrderItem::quantity))
    .sum();
```

Các primitive stream có phép toán chuyên biệt như `sum`, `average`, `min`, `max` và `summaryStatistics`. Khi cần chuyển về object stream, có thể dùng `boxed()`; khi cần chuyển từ object sang primitive, dùng `mapToInt`, `mapToLong` hoặc `mapToDouble`.

## 12. Nguồn I/O và vòng đời tài nguyên

Một số nguồn Stream gắn với tài nguyên bên ngoài, chẳng hạn `Files.lines(path)` mở file để đọc. Các stream kiểu này cần được đóng sau khi sử dụng:

```java
try (Stream<String> lines = Files.lines(path)) {
    long errorCount = lines
        .filter(line -> line.contains("ERROR"))
        .count();
}
```

`try-with-resources` bảo đảm stream được đóng kể cả khi xử lý gặp lỗi. Không phải mọi Stream đều cần đóng: stream từ collection thông thường không giữ tài nguyên cần giải phóng. Hãy xem hợp đồng của nguồn cụ thể.

## 13. Tư duy kiểm thử pipeline

Kiểm thử Stream nên xác nhận ngữ nghĩa đầu vào-đầu ra, các trường hợp biên và các giả định về thứ tự:

| Trường hợp | Điều cần kiểm tra |
|---|---|
| Nguồn rỗng | Danh sách kết quả rỗng, số đếm bằng 0, `Optional.empty()` hoặc identity đúng theo thao tác |
| Không phần tử qua `filter` | Kết quả không có phần tử và thao tác kết thúc xử lý đúng trường hợp rỗng |
| Phần tử trùng | `distinct()` dựa trên `equals()` và `hashCode()` như mong đợi |
| Khóa sắp xếp bằng nhau | Khóa phụ có tạo thứ tự ổn định nếu nghiệp vụ cần không |
| `limit` và `skip` | Vị trí đặt chúng có đúng với yêu cầu không |
| Nguồn không có encounter order | Không dựa vào thứ tự lặp tình cờ |
| Parallel stream | Không có race condition và kết quả thỏa cùng hợp đồng |
| Dữ liệu null | Lambda và collector xử lý đúng theo giả định hoặc quy tắc đã định nghĩa |

Một cách kiểm thử hữu ích là tạo một tập dữ liệu nhỏ có kết quả tính tay được, chạy pipeline và so sánh toàn bộ kết quả. Với phép tổng hợp, kiểm tra cả số phần tử lẫn giá trị tổng để phân biệt “không có dữ liệu” với “tổng bằng 0”. Với pipeline có sắp xếp, tạo dữ liệu trùng khóa để xác nhận quy tắc phá hòa.

## 14. Khi nào nên dùng Stream?

Stream phù hợp khi công việc chủ yếu là lọc, biến đổi, nhóm, sắp xếp, tổng hợp hoặc kiểm tra một tập dữ liệu. Pipeline giúp các quy tắc này hiện rõ và dễ kết hợp.

Vòng lặp mệnh lệnh có thể phù hợp hơn khi quy trình có nhiều nhánh điều khiển phức tạp, cần dừng và tiếp tục theo trạng thái, cần quản lý tài nguyên thủ công hoặc có tác dụng phụ phụ thuộc thứ tự. Không cần ép mọi đoạn mã thành Stream nếu pipeline khiến ý định khó đọc hơn.

Hai phong cách có thể cùng tồn tại: một phương thức mệnh lệnh điều phối giao dịch và xử lý lỗi, còn một pipeline Stream bên trong mô tả phép biến đổi dữ liệu. Điều quan trọng là giữ cho các lambda rõ ràng, tránh tác dụng phụ không cần thiết và kiểm tra đúng hợp đồng của từng thao tác.

## 15. Cách đọc một pipeline như đặc tả

Khi đọc hoặc thiết kế pipeline, hãy đi theo các câu hỏi sau:

1. **Nguồn là gì?** Collection, mảng, dữ liệu sinh ra, hay tài nguyên I/O?
2. **Phần tử nào được giữ lại?** Điều kiện trong `filter` có thể diễn đạt rõ bằng ngôn ngữ nghiệp vụ không?
3. **Dữ liệu được biến đổi thế nào?** `map` là một-một hay cần `flatMap` để mở rộng/nối phẳng?
4. **Có nhóm hoặc tổng hợp không?** Collector có đúng với tập hợp, đa tập và trường hợp rỗng không?
5. **Thứ tự có ý nghĩa không?** Có cần `sorted`, khóa phụ, `findFirst` hoặc `forEachOrdered` không?
6. **Kết quả được tiêu thụ thế nào?** Danh sách, map, số đếm, một giá trị tùy chọn hay một tác dụng cuối cùng?
7. **Có side effect hoặc xử lý song song không?** Các hàm có stateless, non-interfering và an toàn với cách thực thi được chọn không?

Java Stream giúp mô tả các phép biến đổi dữ liệu theo cách ghép nối được. Khi xem pipeline là một đặc tả, người viết cần làm rõ nguồn, điều kiện, phép biến đổi, thứ tự và kết quả; thư viện chịu trách nhiệm điều phối các bước theo hợp đồng API. Nắm vững ranh giới đó giúp chương trình dễ đọc, dễ kiểm thử và có thể tận dụng lazy evaluation hoặc xử lý song song khi phù hợp.
