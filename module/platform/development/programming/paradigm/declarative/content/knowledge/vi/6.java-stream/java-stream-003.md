# filter, map và flatMap để biểu đạt các bước biến đổi

Trong **Declarative Programming (lập trình khai báo)**, Java Stream cho phép mô tả một pipeline xử lý dữ liệu bằng các phép toán như lọc phần tử, biến đổi giá trị và mở rộng hoặc làm phẳng kết quả. Ba thao tác nền tảng là **`filter`**, **`map`** và **`flatMap`**. Chúng giúp diễn đạt dữ liệu nào cần giữ, mỗi phần tử trở thành giá trị gì và cách kết hợp các kết quả con thành một luồng thống nhất.

Hãy hình dung một danh sách đơn hàng. Ta chỉ muốn giữ đơn đã thanh toán (`filter`), chuyển mỗi đơn thành thông tin báo cáo gồm mã khách hàng và số tiền (`map`), rồi từ mỗi đơn lấy ra tất cả sản phẩm bên trong (`flatMap`). Mỗi thao tác nói rõ điều cần đạt ở một bước; Stream API đảm nhiệm việc duyệt nguồn và phối hợp pipeline khi có thao tác kết thúc.

```mermaid
flowchart LR
    A[Stream đầu vào] --> B[filter<br/>Giữ phần tử thỏa điều kiện]
    B --> C[map<br/>Biến mỗi phần tử thành một giá trị]
    C --> D[flatMap<br/>Biến mỗi phần tử thành 0..n giá trị rồi làm phẳng]
    D --> E[Terminal operation<br/>collect, toList, count...]
    E --> F[Kết quả]
```

Ba thao tác đều là **intermediate operations** (thao tác trung gian), trả về một Stream mới và thường được đánh giá lười. Chúng không tự tạo collection kết quả ngay khi được gọi. Một terminal operation như `toList()`, `collect()`, `count()` hoặc `forEach()` mới kích hoạt việc duyệt nguồn và thực hiện pipeline.

## 1. Nhìn nhanh sự khác nhau

| Thao tác | Hàm nhận vào | Vai trò | Kiểu kết quả |
|---|---|---|---|
| `filter` | `Predicate<T>` | Quyết định giữ hay bỏ từng phần tử | Vẫn là `Stream<T>` |
| `map` | `Function<T, R>` | Biến mỗi phần tử thành một giá trị | `Stream<R>` |
| `flatMap` | `Function<T, Stream<R>>` | Biến mỗi phần tử thành một Stream con rồi nối các Stream con thành một luồng | `Stream<R>` |

Có thể nhớ bằng ba câu hỏi:

- `filter`: **Phần tử nào được giữ lại?**
- `map`: **Mỗi phần tử cần trở thành giá trị gì?**
- `flatMap`: **Mỗi phần tử tạo ra những phần tử con nào, và làm sao ghép chúng thành một luồng?**

## 2. filter: chọn những phần tử thỏa điều kiện

`filter` nhận một hàm điều kiện (predicate). Với mỗi phần tử, predicate trả về `true` thì phần tử được giữ; trả về `false` thì phần tử bị loại.

```java
List<Order> paidOrders = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .toList();
```

Trong ví dụ, pipeline chỉ giữ những đơn có trạng thái `PAID`. Kiểu phần tử không thay đổi: đầu vào là `Order`, đầu ra vẫn là `Order`.

Về kiểu hàm, `filter` có dạng:

```java
Stream<T> filter(Predicate<? super T> predicate)
```

`Predicate<T>` biểu diễn một điều kiện nhận `T` và trả về `boolean`. Một predicate có thể được đặt tên riêng để làm rõ quy tắc nghiệp vụ:

```java
Predicate<Order> isPaid = order -> "PAID".equals(order.status());
Predicate<Order> isHighValue = order ->
    order.totalAmount().compareTo(new BigDecimal("1000000")) > 0;

List<Order> eligibleOrders = orders.stream()
    .filter(isPaid)
    .filter(isHighValue)
    .toList();
```

Hai lần `filter` tương ứng với việc giữ các đơn vừa được thanh toán vừa có giá trị lớn hơn một triệu. Khi predicate thuần và độc lập, có thể gộp điều kiện bằng `and`, `or` hoặc `negate`:

```java
Predicate<Order> eligible = isPaid.and(isHighValue);
List<Order> eligibleOrders = orders.stream()
    .filter(eligible)
    .toList();
```

### filter không thay đổi phần tử

`filter` quyết định sự tồn tại của phần tử trong luồng kết quả. Nó không chuyển đổi đối tượng. Nếu cần đổi `Order` thành `OrderSummary`, hãy dùng `map` sau khi lọc.

### Lọc sớm có thể giảm công việc phía sau

Nếu điều kiện lọc chỉ dựa trên dữ liệu sẵn có và không làm thay đổi ý nghĩa, đặt `filter` trước phép biến đổi tốn kém thường giúp giảm số lần phải biến đổi:

```java
List<OrderSummary> summaries = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .map(this::buildSummary)
    .toList();
```

Ở đây, `buildSummary` chỉ được gọi cho đơn đã thanh toán. Không nên đổi thứ tự máy móc: nếu predicate cần giá trị do `map` tạo ra, hoặc hàm có tác dụng phụ/lỗi có thể quan sát, hai cách sắp xếp có thể mang ý nghĩa khác nhau.

## 3. map: biến đổi mỗi phần tử thành một giá trị

`map` nhận một hàm ánh xạ (mapper) và áp dụng hàm đó cho từng phần tử. Mỗi phần tử đầu vào tạo ra đúng một giá trị đầu ra theo lời gọi mapper.

```java
List<String> customerNames = customers.stream()
    .map(Customer::name)
    .toList();
```

Đầu vào là `Customer`; đầu ra là `String`. Stream không còn mang các đối tượng khách hàng mà mang tên của họ.

`Stream.toList()` có từ Java 16 và trả về danh sách không sửa đổi được. Với dự án dùng Java 8–15, có thể thay bằng `.collect(Collectors.toList())`, nhưng collector này không cam kết cụ thể về kiểu hay khả năng sửa đổi của danh sách. Nếu cần chắc chắn có danh sách sửa đổi được, dùng `.collect(Collectors.toCollection(ArrayList::new))`.

Các khai báo `record` trong những ví dụ bên dưới cũng dùng cú pháp được hoàn thiện từ Java 16. Với Java 8–15, có thể thay bằng lớp thông thường có constructor, field và accessor tương ứng.

Về kiểu hàm, `map` có dạng:

```java
<R> Stream<R> map(Function<? super T, ? extends R> mapper)
```

`Function<T, R>` nhận một giá trị kiểu `T` và trả về một giá trị kiểu `R`. Vì thế, `map` có thể đổi kiểu, lấy một thuộc tính, chuẩn hóa dữ liệu hoặc tạo một object mới.

### Lấy thuộc tính

```java
List<String> orderIds = orders.stream()
    .map(Order::id)
    .toList();
```

Mỗi đơn hàng được ánh xạ thành mã đơn. Đây là dạng chiếu một thuộc tính từ đối tượng.

### Tạo object mới

```java
record OrderSummary(String orderId, String customerId, BigDecimal amount) {}

List<OrderSummary> summaries = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .map(order -> new OrderSummary(
        order.id(),
        order.customerId(),
        order.totalAmount()
    ))
    .toList();
```

`map` tạo một mô hình dữ liệu phù hợp cho báo cáo. Những bước sau có thể làm việc với `OrderSummary` mà không cần phụ thuộc toàn bộ cấu trúc `Order`.

### Tính giá trị mới

```java
List<BigDecimal> netAmounts = orders.stream()
    .map(order -> order.unitPrice()
        .multiply(BigDecimal.valueOf(order.quantity()))
        .multiply(BigDecimal.ONE.subtract(order.discountRate())))
    .toList();
```

Mỗi đơn được chuyển thành số tiền sau giảm giá. Với dữ liệu tiền tệ, cần chọn `BigDecimal`, quy tắc scale và rounding phù hợp. Biểu thức trên minh họa phép tính; trong ứng dụng thực tế nên xác định rõ nơi làm tròn và cách xử lý `discountRate` bị thiếu.

### map không tự loại giá trị null

Nếu mapper trả về `null`, `map` không tự động bỏ phần tử đó. Nếu cần loại giá trị null, có thể lọc rõ ràng:

```java
List<String> names = customers.stream()
    .map(Customer::optionalDisplayName)
    .filter(Objects::nonNull)
    .toList();
```

Tuy nhiên, nếu việc thiếu giá trị có ý nghĩa nghiệp vụ, hãy cân nhắc biểu diễn bằng `Optional` hoặc một kiểu kết quả rõ ràng thay vì âm thầm bỏ qua.

## 4. flatMap: tạo các luồng con rồi làm phẳng

`flatMap` dùng khi một phần tử đầu vào có thể tạo ra **không phần tử nào, một phần tử hoặc nhiều phần tử**. Mapper trả về một Stream con; `flatMap` nối các Stream con thành một Stream duy nhất.

Kiểu tổng quát:

```java
<R> Stream<R> flatMap(
    Function<? super T, ? extends Stream<? extends R>> mapper
)
```

Điểm khác biệt cốt lõi là kiểu kết quả của mapper:

- `map`: `T -> R`, tạo một giá trị `R` cho mỗi `T`.
- `flatMap`: `T -> Stream<R>`, tạo một luồng con chứa 0..n giá trị `R` cho mỗi `T`, rồi làm phẳng các luồng con.

### Ví dụ: đơn hàng chứa nhiều mặt hàng

Giả sử mỗi `Order` có danh sách `items`. Ta muốn lấy tất cả mặt hàng từ tất cả đơn hàng:

```java
List<OrderItem> allItems = orders.stream()
    .flatMap(order -> order.items().stream())
    .toList();
```

Với `map`, kết quả sẽ là `Stream<List<OrderItem>>`: mỗi đơn tạo ra một danh sách mặt hàng. Với `flatMap`, các danh sách con được chuyển thành những luồng con và ghép lại thành `Stream<OrderItem>`.

```mermaid
flowchart TD
    A[Order A] --> A1[Item A1]
    A --> A2[Item A2]
    B[Order B] --> B1[Item B1]
    C[Order C] --> C1[Item C1]
    C --> C2[Item C2]
    C --> C3[Item C3]
    A1 --> F[flatMap: một Stream chung]
    A2 --> F
    B1 --> F
    C1 --> F
    C2 --> F
    C3 --> F
```

Nếu một đơn không có mặt hàng, Stream con của đơn đó rỗng và không đóng góp phần tử nào vào luồng kết quả.

`flatMap` đóng từng Stream con sau khi đã chuyển các phần tử của nó vào luồng kết quả. Nếu `items` có thể là `null`, biểu thức `order.items().stream()` sẽ ném `NullPointerException`; hãy chuẩn hóa mô hình để collection luôn không null hoặc xử lý trường hợp thiếu một cách tường minh, ví dụ:

```java
List<OrderItem> allItems = orders.stream()
    .flatMap(order -> Stream.ofNullable(order.items())
        .flatMap(Collection::stream))
    .toList();
```

`Stream.ofNullable` có từ Java 9 và tạo Stream rỗng nếu đối số là `null`. Ví dụ trên coi danh sách mặt hàng thiếu như danh sách rỗng; chỉ dùng quy tắc này nếu đó là ý nghĩa nghiệp vụ mong muốn.

### Lọc rồi làm phẳng

```java
List<OrderItem> paidItems = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .flatMap(order -> order.items().stream())
    .toList();
```

Pipeline chỉ lấy mặt hàng từ các đơn đã thanh toán. Sau `flatMap`, các thao tác tiếp theo làm việc trực tiếp với từng `OrderItem`, không cần xử lý từng danh sách con.

### Làm phẳng danh sách lồng nhau

```java
List<List<String>> teams = List.of(
    List.of("An", "Bình"),
    List.of("Chi"),
    List.of("Dũng", "Hà")
);

List<String> members = teams.stream()
    .flatMap(List::stream)
    .toList();
```

Kết quả là một danh sách tên liên tục: `An`, `Bình`, `Chi`, `Dũng`, `Hà`. `flatMap(List::stream)` làm phẳng đúng một cấp lồng nhau. Nếu dữ liệu lồng sâu nhiều cấp, cần lặp lại thao tác hoặc dùng hàm đệ quy phù hợp với cấu trúc dữ liệu.

## 5. So sánh map và flatMap qua kiểu dữ liệu

Sự khác biệt dễ thấy nhất khi nhìn vào kiểu Stream sau mỗi bước:

```java
Stream<List<OrderItem>> groupedItems = orders.stream()
    .map(Order::items);

Stream<OrderItem> flattenedItems = orders.stream()
    .flatMap(order -> order.items().stream());
```

| Biểu thức | Kiểu đầu ra | Ý nghĩa |
|---|---|---|
| `orders.stream()` | `Stream<Order>` | Một phần tử cho mỗi đơn |
| `.map(Order::items)` | `Stream<List<OrderItem>>` | Một danh sách mặt hàng cho mỗi đơn |
| `.flatMap(o -> o.items().stream())` | `Stream<OrderItem>` | Một luồng phẳng gồm từng mặt hàng |

Nếu bước sau cần xử lý từng mặt hàng, dùng `flatMap`. Nếu cần giữ ranh giới từng đơn và danh sách mặt hàng của nó, dùng `map`.

Một quy tắc thực tế: khi mapper trả về một collection/Stream và ta muốn xử lý từng phần tử bên trong collection đó như phần tử của pipeline chính, `flatMap` thường là lựa chọn phù hợp.

## 6. flatMap với Optional: biểu diễn kết quả có thể vắng mặt

`Optional` cũng có phương thức `flatMap`, nhưng phương thức này khác với `Stream.flatMap` ở kiểu dữ liệu: `Optional.flatMap` nhận hàm trả về `Optional<R>` và tránh tạo cấu trúc lồng `Optional<Optional<R>>`.

```java
Optional<Customer> customer = findCustomer(order.customerId());
Optional<Address> address = customer.flatMap(Customer::primaryAddress);
```

Nếu dùng `map` ở bước thứ hai, kết quả có thể là `Optional<Optional<Address>>`. `flatMap` nối hai lớp biểu diễn khả năng vắng mặt thành một `Optional<Address>`.

Với Stream, có thể chuyển một Optional thành Stream có 0 hoặc 1 phần tử bằng `Optional.stream()` (Java 9 trở lên):

```java
List<Address> addresses = customers.stream()
    .flatMap(customer -> customer.primaryAddress().stream())
    .toList();
```

Khách hàng không có địa chỉ chính không đóng góp phần tử nào; khách hàng có địa chỉ đóng góp đúng một địa chỉ.

## 7. Kết hợp filter, map và flatMap trong một pipeline

Ví dụ sau tìm tên các sản phẩm có trong những đơn đã thanh toán, chỉ giữ sản phẩm còn hàng và chuyển tên về chữ hoa:

```java
List<String> availableProductNames = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .flatMap(order -> order.items().stream())
    .filter(OrderItem::isAvailable)
    .map(item -> item.productName().trim().toUpperCase(Locale.ROOT))
    .distinct()
    .sorted()
    .toList();
```

Đọc pipeline theo từng câu hỏi:

1. `filter` đầu tiên giữ các đơn đã thanh toán.
2. `flatMap` lấy từng mặt hàng từ những đơn đó và làm phẳng các danh sách con.
3. `filter` thứ hai giữ mặt hàng còn hàng.
4. `map` chuẩn hóa tên sản phẩm thành chữ hoa và bỏ khoảng trắng ở hai đầu.
5. `distinct` loại tên trùng theo quy tắc bằng nhau của chuỗi.
6. `sorted` sắp xếp tên.
7. `toList` kích hoạt pipeline và tạo danh sách kết quả.

Thứ tự các bước thể hiện yêu cầu nghiệp vụ. Nếu cần giữ nguyên thứ tự xuất hiện, hãy cân nhắc `distinct` và `sorted`: `distinct` giữ lần xuất hiện đầu tiên theo encounter order của Stream có thứ tự; `sorted` thay đổi thứ tự thành thứ tự sắp xếp.

## 8. Đánh giá lười và thời điểm thực thi

`filter`, `map` và `flatMap` đều là intermediate operations. Việc gọi chúng thường chỉ xây dựng pipeline:

```java
Stream<String> names = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::name);

// Chưa duyệt customers chỉ vì biến names được tạo.
List<String> result = names.toList(); // Terminal operation kích hoạt pipeline
```

Khi có terminal operation, Stream duyệt nguồn và thực hiện các bước cần thiết. Pipeline có thể phối hợp nhiều phép biến đổi trong quá trình duyệt thay vì tạo một collection trung gian sau mỗi bước.

Một số terminal operation có thể dừng sớm:

```java
boolean hasLargePaidOrder = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .anyMatch(order -> order.totalAmount().compareTo(new BigDecimal("5000000")) > 0);
```

`anyMatch` dừng khi tìm thấy phần tử phù hợp. Vì thế, mapper hoặc predicate phía sau có thể không được gọi cho mọi phần tử nguồn. Không nên đặt tác dụng phụ bắt buộc vào các bước có thể bị bỏ qua do short-circuiting.

Stream là one-shot: sau khi đã thực hiện terminal operation hoặc đóng, không thể tái sử dụng cùng đối tượng Stream. Nếu cần xử lý lại dữ liệu, hãy tạo Stream mới từ nguồn có thể duyệt lại, hoặc vật chất hóa kết quả thành collection nếu phù hợp.

## 9. Thiết kế hàm cho filter, map và flatMap

Các hàm truyền vào pipeline nên càng dễ dự đoán càng tốt. Một hàm thuần (pure function) có cùng đầu vào thì luôn cho cùng đầu ra và không thay đổi trạng thái bên ngoài. Điều này giúp kiểm thử đơn giản và giảm rủi ro khi Stream xử lý song song hoặc tối ưu cách duyệt.

Ví dụ hàm biến đổi thuần:

```java
BigDecimal netAmount(Order order) {
    return order.unitPrice()
        .multiply(BigDecimal.valueOf(order.quantity()))
        .multiply(BigDecimal.ONE.subtract(order.discountRate()));
}

List<BigDecimal> amounts = orders.stream()
    .map(this::netAmount)
    .toList();
```

Hàm có tác dụng phụ cần được cân nhắc kỹ:

```java
// Không nên dùng mapper để thực hiện hành động nghiệp vụ bắt buộc.
orders.stream()
    .map(order -> {
        auditService.write(order);
        return order.totalAmount();
    })
    .toList();
```

Pipeline này trộn phép biến đổi với ghi dữ liệu. Nếu sau đó thay terminal operation, thêm short-circuit hoặc chuyển sang xử lý song song, số lần và thứ tự ghi có thể thay đổi. Hãy tách hành động ghi thành bước có chủ đích, chẳng hạn một vòng xử lý rõ ràng hoặc một thao tác kết thúc phù hợp.

### Không giả định thứ tự chạy của parallel stream

`parallelStream()` có thể chia công việc thành nhiều phần. Nếu mapper hoặc predicate cập nhật biến dùng chung, gọi dịch vụ có giới hạn hoặc phụ thuộc thứ tự, kết quả có thể khó dự đoán. Dùng collector an toàn cho xử lý song song và tránh chia sẻ mutable state không cần thiết.

```java
Map<String, List<Order>> ordersByCustomer = orders.parallelStream()
    .filter(order -> "PAID".equals(order.status()))
    .collect(Collectors.groupingBy(Order::customerId));
```

`groupingBy` là collector tạo map kết quả. Nếu cần collector đồng thời, có thể cân nhắc `groupingByConcurrent` khi ngữ nghĩa và thứ tự cho phép. Không nên mặc định parallel nhanh hơn; chi phí chia việc, kết hợp kết quả và tranh chấp tài nguyên có thể làm chậm pipeline nhỏ.

## 10. Hiệu năng và cách tổ chức pipeline

Một vài nguyên tắc giúp pipeline dễ hiểu và có hiệu năng hợp lý:

- Đặt phép lọc rẻ và có thể giảm nhiều phần tử trước phép biến đổi tốn kém, nếu thứ tự đó bảo toàn ý nghĩa.
- Tránh tạo collection trung gian chỉ để duyệt lại ngay trong bước kế tiếp; pipeline Stream có thể kết hợp các phép toán trung gian.
- Chỉ dùng `flatMap` khi thực sự cần làm phẳng các kết quả con. Nếu cần giữ nhóm, hãy dùng `map` và giữ collection lồng nhau.
- Với dữ liệu số nguyên hoặc số thực nguyên thủy, cân nhắc `mapToInt`, `mapToLong`, `mapToDouble` để tránh boxing không cần thiết.
- Không thêm `distinct` hoặc `sorted` nếu yêu cầu không cần; chúng có thể cần lưu trạng thái hoặc buffer nhiều phần tử.
- Đo hiệu năng trên dữ liệu đại diện thay vì suy đoán từ số lượng dòng mã.

Ví dụ dùng primitive stream:

```java
long totalUnits = orderItems.stream()
    .filter(OrderItem::isAvailable)
    .mapToLong(OrderItem::quantity)
    .sum();
```

`mapToLong` chuyển sang `LongStream`, sau đó `sum()` tính tổng mà không phải đóng gói mỗi số lượng thành `Long`.

Java Stream trên collection trong bộ nhớ không tự động đẩy `filter` hoặc `map` xuống cơ sở dữ liệu. Nếu nguồn là database, một truy vấn SQL hoặc query DSL có khả năng dịch biểu thức thường phù hợp hơn để lọc và chiếu ở phía nguồn trước khi tải dữ liệu về ứng dụng.

## 11. Lỗi thường gặp khi dùng ba phép toán

| Lỗi hoặc nhầm lẫn | Cách hiểu đúng |
|---|---|
| Dùng `map` để lọc phần tử bằng cách trả `null` | `map` không loại phần tử null; dùng `filter` cho điều kiện giữ/bỏ. |
| Dùng `map` khi cần lấy từng phần tử trong danh sách con | `map` tạo `Stream<List<T>>`; dùng `flatMap` để tạo `Stream<T>`. |
| Dùng `flatMap` và quên rằng nó làm mất ranh giới nhóm | Nếu cần biết phần tử thuộc nhóm nào, hãy giữ khóa nhóm trong object kết quả hoặc dùng cấu trúc nhóm. |
| Nghĩ pipeline chạy ngay khi gọi `filter` hoặc `map` | Các thao tác này lazy; terminal operation mới kích hoạt đánh giá. |
| Dùng side effect trong mapper để ghi dữ liệu | Việc gọi mapper có thể bị trì hoãn, bỏ qua hoặc chạy song song; tách hành động bắt buộc ra bước rõ ràng. |
| Tái sử dụng một Stream sau terminal operation | Stream chỉ được tiêu thụ một lần; tạo Stream mới từ nguồn hoặc lưu kết quả. |
| Cho rằng đổi thứ tự `filter` và `map` luôn tương đương | Chỉ đổi khi điều kiện và mapper cho phép bảo toàn kết quả, lỗi và tác dụng phụ. |
| Cho rằng `parallelStream` luôn nhanh hơn | Hiệu quả phụ thuộc kích thước dữ liệu, chi phí từng bước, nguồn và cách kết hợp kết quả. |

## 12. Kiểm thử pipeline

Kiểm thử nên xác nhận cả kết quả lẫn những trường hợp biên:

1. **Kiểm thử `filter`:** có phần tử thỏa, không thỏa, đúng ngưỡng, giá trị null và nguồn rỗng.
2. **Kiểm thử `map`:** xác nhận kiểu và giá trị đầu ra, công thức, làm tròn, chuẩn hóa chuỗi và xử lý lỗi.
3. **Kiểm thử `flatMap`:** một phần tử tạo 0, 1 hoặc nhiều phần tử; danh sách con rỗng; thứ tự các phần tử con.
4. **Kiểm thử pipeline kết hợp:** xác nhận mỗi bước dùng đúng loại phần tử và kết quả cuối giữ đúng thứ tự nếu có yêu cầu.
5. **Kiểm thử short-circuit:** xác nhận `findFirst`, `anyMatch` hoặc `limit` có thể dừng sớm mà không làm thay đổi kết quả cần thiết.
6. **Kiểm thử tác dụng phụ:** đảm bảo hành động ghi hoặc gọi mạng không bị thực hiện ngoài dự kiến hoặc phụ thuộc vào thứ tự không được cam kết.
7. **Đo hiệu năng:** dùng dữ liệu đại diện để so sánh lọc sớm, biến đổi, làm phẳng, boxing và xử lý song song.

Ví dụ kiểm thử kết quả làm phẳng:

```java
List<List<Integer>> input = List.of(
    List.of(1, 2),
    List.of(),
    List.of(3)
);

List<Integer> flattened = input.stream()
    .flatMap(List::stream)
    .toList();

assertEquals(List.of(1, 2, 3), flattened);
```

Kiểm thử này xác nhận danh sách rỗng không tạo phần tử và các phần tử còn lại được nối thành một luồng phẳng theo thứ tự gặp.

## 13. Câu hỏi tự kiểm tra

Giả sử có danh sách `orders`, mỗi đơn có `status` và `items`, mỗi mặt hàng có `productName`, `quantity` và `available`. Hãy viết một pipeline để:

- Chỉ giữ đơn đã thanh toán.
- Lấy tất cả mặt hàng từ các đơn đó.
- Chỉ giữ mặt hàng còn hàng.
- Chuyển mỗi mặt hàng thành chuỗi chứa tên sản phẩm và số lượng.
- Loại chuỗi trùng và sắp xếp kết quả.

Sau đó tự giải thích:

- Vì sao bước lấy `items` cần `flatMap` thay vì `map`?
- Nếu một đơn không có mặt hàng, nó đóng góp gì vào kết quả?
- Nếu mapper trả về `null`, `map` xử lý ra sao?
- Tại sao các thao tác trung gian chưa chạy cho đến khi có terminal operation?
- Nếu `map` gọi dịch vụ bên ngoài, điều gì có thể xảy ra khi pipeline chạy song song hoặc dừng sớm?

Khi phân biệt được `filter` để chọn phần tử, `map` để biến đổi từng phần tử và `flatMap` để mở rộng rồi làm phẳng kết quả con, ta có thể xây dựng pipeline Java Stream ngắn gọn, dễ đọc và giữ đúng ý nghĩa dữ liệu. Đây là cách biểu đạt khai báo hữu ích cho các bước xử lý trong bộ nhớ, đồng thời giúp nhận ra lúc nào cần chuyển việc lọc và biến đổi xuống nguồn dữ liệu phù hợp hơn.
