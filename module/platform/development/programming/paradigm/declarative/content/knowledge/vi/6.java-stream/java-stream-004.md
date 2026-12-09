# Tổng hợp bằng reduce hoặc collect theo hợp đồng kết quả

Java Stream cho phép mô tả cách biến đổi dữ liệu thành một kết quả tổng hợp. Sau khi lọc, ánh xạ hoặc sắp xếp phần tử, ta thường cần tính tổng, đếm số lượng, tìm giá trị lớn nhất, nhóm phần tử hoặc tạo một cấu trúc dữ liệu mới. Hai thao tác quan trọng cho công việc này là `reduce()` và `collect()`.

Chọn giữa chúng không chỉ là chọn một API ngắn gọn. Cần xác định **hợp đồng của kết quả**: kết quả là một giá trị tổng hợp hay một vùng chứa nhiều phần tử; phép kết hợp có tính kết hợp hay không; có giữ thứ tự gặp hay không; dữ liệu trùng được xử lý thế nào; và kết quả có cần an toàn khi chạy song song hay không.

`reduce()` phù hợp khi có thể kết hợp các phần tử thành một giá trị theo một phép toán có tính chất đại số phù hợp. `collect()` phù hợp khi cần tích lũy phần tử vào một vùng chứa có thể thay đổi như `List`, `Set`, `Map` hoặc cấu trúc nhóm. Hiểu rõ hợp đồng giúp pipeline vừa đúng ngữ nghĩa vừa cho runtime cơ hội chia việc và kết hợp kết quả.

## 1. Bắt đầu từ hợp đồng kết quả

Giả sử có danh sách đơn hàng đã thanh toán. Từ cùng một nguồn, ứng dụng có thể yêu cầu nhiều kết quả khác nhau:

- Tổng doanh thu: một giá trị số.
- Số đơn hàng: một giá trị đếm.
- Đơn hàng có giá trị lớn nhất: một phần tử hoặc `Optional`.
- Danh sách đơn hàng: một `List` giữ thứ tự gặp.
- Tập mã khách hàng duy nhất: một `Set` loại bỏ trùng.
- Bản đồ tổng doanh thu theo khách hàng: một `Map` từ khóa đến giá trị tổng hợp.

Ví dụ nguồn dữ liệu:

```java
List<Order> paidOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
```

Các phép tổng hợp sau đó có thể dùng cùng điều kiện lọc:

```java
long totalAmount = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .mapToLong(Order::amount)
    .sum();

List<Order> orderedOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
```

Đầu tiên là một giá trị tổng hợp; thứ hai là một vùng chứa nhiều phần tử. Hai loại kết quả này dẫn đến lựa chọn API khác nhau.

## 2. reduce: kết hợp nhiều phần tử thành một giá trị

`reduce()` nhận các phần tử của stream và kết hợp chúng bằng một phép toán. Với phép cộng, mỗi bước lấy kết quả hiện tại cộng với phần tử tiếp theo:

\[
(((0 + x_1) + x_2) + x_3) + \cdots + x_n
\]

Trong Java:

```java
int total = values.stream()
    .reduce(0, Integer::sum);
```

Ở đây, `0` là identity của phép cộng: cộng 0 không làm thay đổi giá trị. `Integer::sum` là accumulator kết hợp giá trị đang có với phần tử kế tiếp.

### Ba dạng reduce

**Không có identity:**

```java
Optional<Integer> maximum = values.stream()
    .reduce(Integer::max);
```

Nếu stream rỗng, không có giá trị để trả về nên kết quả là `Optional.empty()`. Nếu có phần tử, `Optional` chứa giá trị lớn nhất.

**Có identity:**

```java
int total = values.stream()
    .reduce(0, Integer::sum);
```

Identity được trả về khi stream rỗng. Vì vậy, giá trị identity phải thật sự trung hòa đối với phép toán.

**Có accumulator và combiner:**

```java
int total = values.parallelStream()
    .reduce(
        0,
        (subtotal, value) -> subtotal + value,
        Integer::sum
    );
```

Accumulator kết hợp một kết quả từng phần với một phần tử nguồn. Combiner kết hợp hai kết quả từng phần. Dạng này hữu ích khi stream có thể được chia thành nhiều phần để xử lý song song.

## 3. Identity và tính kết hợp là điều kiện quan trọng

Để một phép reduction hoạt động đúng khi runtime thay đổi cách chia nhóm, phép toán cần có các tính chất phù hợp.

### Identity phải trung hòa

Với phép cộng, identity là 0:

\[
0 + x = x + 0 = x
\]

Với phép nhân, identity là 1:

\[
1 \times x = x \times 1 = x
\]

Nếu chọn sai identity, kết quả có thể sai ngay cả khi stream không chạy song song. Ví dụ, dùng 1 làm identity cho phép cộng sẽ làm tổng tăng thêm 1.

### Phép toán cần tính kết hợp

Tính kết hợp có nghĩa là thay đổi cách đặt ngoặc không làm thay đổi kết quả:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Tính chất này cho phép runtime chia dữ liệu thành các phần, tính từng phần rồi kết hợp lại theo thứ tự hoặc cấu trúc khác.

Phép cộng số nguyên trong phạm vi không tràn là ví dụ trực quan. Phép trừ không có tính kết hợp:

\[
(10 - 3) - 2 = 5
\]

nhưng:

\[
10 - (3 - 2) = 9
\]

Vì vậy, không nên dùng phép trừ như một phép kết hợp tùy ý trong parallel reduction.

Số thực dấu phẩy động cũng cần chú ý. Do sai số làm tròn, phép cộng số thực có thể cho kết quả hơi khác khi thứ tự kết hợp thay đổi. Nếu yêu cầu tái lập chính xác, hãy cân nhắc kiểu số nguyên theo đơn vị nhỏ nhất, `BigDecimal` với quy tắc scale/rounding rõ ràng hoặc thuật toán cộng có kiểm soát.

### Accumulator và combiner phải tương thích

Với dạng ba tham số, combiner phải tương thích với accumulator. Về trực giác, kết quả khi xử lý toàn bộ dữ liệu tuần tự phải tương đương với kết quả khi chia dữ liệu thành nhiều phần, xử lý từng phần rồi kết hợp các kết quả đó.

Ví dụ phép cộng:

```java
int total = values.parallelStream().reduce(
    0,
    Integer::sum,
    Integer::sum
);
```

Accumulator và combiner cùng dùng phép cộng nên cách chia nhóm không làm thay đổi ý nghĩa (giả sử không xảy ra tràn số và không xét sai số dấu phẩy động).

Nếu combiner dùng một quy tắc khác accumulator, kết quả có thể phụ thuộc vào cách runtime phân chia dữ liệu. Khi viết reduction tùy chỉnh, hãy kiểm tra identity, tính kết hợp và tính tương thích thay vì chỉ thử một ví dụ tuần tự.

## 4. reduce không phải công cụ để sửa đổi vùng chứa dùng chung

`reduce()` được thiết kế cho reduction theo giá trị. Không nên dùng một đối tượng mutable làm identity rồi sửa đổi nó trong accumulator:

```java
// Không nên dùng mẫu này để gom danh sách
List<String> names = stream.reduce(
    new ArrayList<>(),
    (list, value) -> {
        list.add(value);
        return list;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
```

Identity của reduction không được thiết kế như một vùng chứa riêng cho mỗi nhánh. Khi chạy song song, việc tái sử dụng hoặc sửa đổi cùng đối tượng có thể làm các nhánh tác động lên trạng thái chung và gây kết quả sai hoặc lỗi đồng thời.

Nếu cần tích lũy vào một vùng chứa mutable, dùng `collect()`. API này có supplier để tạo vùng chứa mới cho các phần xử lý, accumulator để thêm phần tử và combiner để hợp nhất vùng chứa từng phần.

## 5. collect: tích lũy vào một vùng chứa

Ví dụ gom các tên khách hàng vào danh sách:

```java
List<String> names = orders.stream()
    .map(Order::customerName)
    .collect(Collectors.toList());
```

`collect()` cho phép cập nhật một container trong quá trình duyệt stream. Với `Collector`, quá trình được mô tả bằng các thành phần:

1. **Supplier:** tạo một container mới.
2. **Accumulator:** thêm một phần tử stream vào container.
3. **Combiner:** hợp nhất hai container từng phần.
4. **Finisher:** chuyển container tích lũy thành kết quả cuối nếu cần.
5. **Characteristics:** khai báo một số đặc tính về cách collector có thể được thực thi.

Mô hình này cho phép runtime tạo nhiều container độc lập, tích lũy trên các phần dữ liệu khác nhau rồi kết hợp chúng. Đây là lý do `collect()` phù hợp với mutable reduction và parallel stream.

### Dạng collect ba hàm

Có thể biểu đạt việc gom vào `ArrayList` trực tiếp:

```java
List<String> names = orders.stream()
    .map(Order::customerName)
    .collect(
        ArrayList::new,
        ArrayList::add,
        ArrayList::addAll
    );
```

Supplier `ArrayList::new` tạo container; accumulator `ArrayList::add` thêm phần tử; combiner `ArrayList::addAll` ghép container phải vào container trái. Với stream có encounter order và collector được dùng đúng hợp đồng, kết quả giữ thứ tự gặp theo ngữ nghĩa của pipeline.

## 6. Chọn collector theo cấu trúc kết quả

Thư viện `Collectors` cung cấp nhiều collector phổ biến. Chọn theo cấu trúc mà bước sau cần dùng.

### List và Set

```java
List<Order> orderList = orders.stream()
    .collect(Collectors.toList());

Set<String> customerIds = orders.stream()
    .map(Order::customerId)
    .collect(Collectors.toSet());
```

`toList()` từ `Collectors` không cam kết một kiểu List cụ thể hoặc khả năng sửa đổi. `Stream.toList()` (từ Java 16) trả về danh sách không thể sửa đổi. `toSet()` không cam kết kiểu Set hoặc thứ tự lặp. Nếu cần loại Set cụ thể, hãy chỉ định supplier:

```java
Set<String> customerIdsInEncounterOrder = orders.stream()
    .map(Order::customerId)
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

`LinkedHashSet` giữ thứ tự chèn của phần tử duy nhất đầu tiên. Dùng nó khi cả tính duy nhất và thứ tự gặp đều thuộc hợp đồng.

### Map và xử lý khóa trùng

`toMap()` chuyển mỗi phần tử thành cặp khóa-giá trị:

```java
Map<String, Order> orderById = orders.stream()
    .collect(Collectors.toMap(
        Order::id,
        Function.identity()
    ));
```

Nếu hai phần tử tạo ra cùng một khóa, overload này ném `IllegalStateException`. Đó là cách API buộc người viết xác định ý nghĩa của khóa trùng. Nếu trùng khóa là hợp lệ, cần cung cấp merge function:

```java
Map<String, Long> amountByCustomer = orders.stream()
    .collect(Collectors.toMap(
        Order::customerId,
        Order::amount,
        Long::sum
    ));
```

Merge function `Long::sum` cộng các giá trị cùng khóa. Nếu cần giữ đơn hàng mới nhất, có thể dùng comparator hoặc quy tắc lựa chọn rõ ràng thay vì chọn phần tử đầu tiên một cách ngầm định.

Muốn chỉ định kiểu Map, dùng overload có map supplier:

```java
Map<String, Long> amountByCustomer = orders.stream()
    .collect(Collectors.toMap(
        Order::customerId,
        Order::amount,
        Long::sum,
        LinkedHashMap::new
    ));
```

Nếu thứ tự duyệt Map là một phần của hợp đồng, cần chọn kiểu Map có quy tắc thứ tự phù hợp và xem xét encounter order của stream cũng như cách collector chạy song song.

## 7. groupingBy và các collector lồng nhau

`groupingBy()` nhóm các phần tử theo khóa phân loại. Ví dụ, nhóm đơn hàng theo khách hàng:

```java
Map<String, List<Order>> ordersByCustomer = orders.stream()
    .collect(Collectors.groupingBy(Order::customerId));
```

Mỗi khóa ánh xạ tới danh sách đơn hàng tương ứng. Mặc định, không nên giả định kiểu Map hoặc thứ tự duyệt khóa cụ thể. Nếu cần loại Map, có thể truyền map supplier:

```java
Map<String, List<Order>> ordersByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        LinkedHashMap::new,
        Collectors.toList()
    ));
```

### Tổng hợp ngay trong từng nhóm

Không nhất thiết phải tạo `List<Order>` cho mỗi nhóm rồi duyệt lần nữa. Có thể dùng downstream collector:

```java
Map<String, Long> revenueByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.summingLong(Order::amount)
    ));
```

Kết quả là tổng tiền theo khách hàng. Một số downstream collector hữu ích:

- `counting()`: đếm số phần tử trong nhóm.
- `summingInt()`, `summingLong()`, `summingDouble()`: tính tổng.
- `averagingInt()`, `averagingLong()`, `averagingDouble()`: tính trung bình.
- `maxBy()` và `minBy()`: tìm phần tử lớn nhất hoặc nhỏ nhất theo comparator.
- `mapping()`: biến đổi phần tử trước khi chuyển cho downstream collector.
- `toSet()` hoặc `toList()`: gom các phần tử của từng nhóm.

Ví dụ, lấy tập mã sản phẩm theo khách hàng:

```java
Map<String, Set<String>> productsByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.mapping(
            Order::productId,
            Collectors.toSet()
        )
    ));
```

Kết quả đã loại bỏ mã sản phẩm trùng trong mỗi nhóm. Nếu cần đếm số lần mua từng sản phẩm, cần một cấu trúc giữ multiplicity, chẳng hạn `Map<String, Long>` bên trong mỗi khách hàng, thay vì `Set`.

### partitioningBy

Nếu chỉ chia thành hai nhóm theo một điều kiện boolean, `partitioningBy()` diễn đạt trực tiếp:

```java
Map<Boolean, List<Order>> paidPartition = orders.stream()
    .collect(Collectors.partitioningBy(
        order -> order.status() == Status.PAID
    ));
```

Map kết quả có hai khóa `true` và `false`, tương ứng với phần tử thỏa và không thỏa điều kiện. Có thể kết hợp downstream collector để đếm hoặc tính tổng trong mỗi phần:

```java
Map<Boolean, Long> countByPaidStatus = orders.stream()
    .collect(Collectors.partitioningBy(
        order -> order.status() == Status.PAID,
        Collectors.counting()
    ));
```

## 8. Collector characteristics và xử lý song song

`Collector` có thể khai báo một số characteristics để runtime hiểu cách sử dụng kết quả tích lũy.

| Characteristic | Ý nghĩa |
|---|---|
| `CONCURRENT` | Accumulator có thể được gọi đồng thời trên cùng một container kết quả |
| `UNORDERED` | Collector không yêu cầu bảo toàn encounter order |
| `IDENTITY_FINISH` | Container tích lũy có thể được dùng trực tiếp làm kết quả cuối, không cần chuyển đổi ở finisher |

Với parallel stream, runtime có thể tạo nhiều container rồi hợp nhất bằng combiner. Nếu collector có `CONCURRENT` và điều kiện về thứ tự cho phép, runtime có thể tích lũy đồng thời trên một container. Không nên tự khai báo `CONCURRENT` nếu container hoặc accumulator không thực sự an toàn khi được nhiều luồng sửa đổi cùng lúc.

### Vì sao thứ tự có thể làm thay đổi chiến lược

Nếu kết quả cần encounter order, runtime phải bảo toàn thứ tự theo hợp đồng. Điều này có thể cần ghép các phần kết quả theo vị trí ban đầu. Nếu kết quả không quan tâm thứ tự, collector có thể khai báo `UNORDERED`, cho runtime nhiều tự do hơn.

Ví dụ, nếu chỉ cần đếm số đơn đã thanh toán, thứ tự các đơn không có ý nghĩa:

```java
long paidCount = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .count();
```

Ngược lại, nếu cần danh sách theo thứ tự gặp, hãy dùng collector và pipeline giữ encounter order. Đừng bỏ ràng buộc thứ tự chỉ để tăng hiệu năng nếu người gọi thực sự dựa vào nó.

## 9. Những lỗi thiết kế thường gặp

### Dùng reduce cho mutable container

Đưa `ArrayList`, `HashMap` hoặc đối tượng mutable khác vào identity của `reduce()` rồi sửa đổi trực tiếp dễ phá vỡ hợp đồng reduction. Hãy dùng `collect()` với supplier, accumulator và combiner.

### Dùng identity không trung hòa

Identity sai khiến kết quả sai, đặc biệt dễ bị phát hiện khi stream rỗng hoặc chạy song song. Kiểm thử với nguồn rỗng và nhiều cách chia dữ liệu.

### Dùng phép toán không kết hợp

Phép trừ, phép chia hoặc phép ghép chuỗi có dấu phân cách không được thiết kế đúng có thể cho kết quả phụ thuộc cách nhóm. Xác định tính chất đại số trước khi dùng parallel reduction.

### Quên xử lý khóa trùng trong toMap

Nếu khóa trùng có thể xảy ra, overload `toMap(keyMapper, valueMapper)` sẽ ném lỗi. Chọn merge function thể hiện đúng nghiệp vụ: cộng dồn, lấy min/max, hợp nhất tập hợp hoặc báo lỗi có chủ đích.

### Giả định kiểu và thứ tự của collector

`toSet()` không cam kết thứ tự lặp; `toList()` không cam kết kiểu triển khai cụ thể; `groupingBy()` không nên được dùng với giả định Map mặc định luôn có thứ tự. Nếu kiểu container hoặc thứ tự là yêu cầu, hãy chỉ định rõ.

### Tác dụng phụ bên ngoài pipeline

Không nên cập nhật một `ArrayList` hoặc `HashMap` dùng chung từ lambda của `forEach()` hay `map()` trong parallel stream. Hãy để collector quản lý vùng chứa hoặc dùng cấu trúc đồng thời có hợp đồng rõ ràng. Tốt nhất, các phép biến đổi trung gian nên không có tác dụng phụ để dễ kiểm thử và tái lập.

## 10. Kiểm thử theo hợp đồng kết quả

Kiểm thử không nên chỉ xác nhận một ví dụ chạy thành công. Cần xác định loại kết quả và thuộc tính cần giữ:

| Hợp đồng | Điều cần kiểm tra |
|---|---|
| Tổng hoặc số đếm | Identity, giá trị với nguồn rỗng, tràn số và độ chính xác |
| Optional min/max | Nguồn rỗng, một phần tử, nhiều phần tử bằng nhau |
| List | Số phần tử, multiplicity và encounter order nếu được yêu cầu |
| Set | Tính duy nhất, quy tắc `equals()`/`hashCode()` và thứ tự nếu kiểu Set cam kết |
| Map | Khóa trùng, merge function, giá trị thiếu và kiểu Map |
| Grouping | Khóa phân nhóm, số lượng từng nhóm và downstream collector |
| Parallel reduction | Kết quả tương đương giữa chạy tuần tự và song song theo hợp đồng |

Các ca kiểm thử hữu ích:

- Stream rỗng.
- Stream chỉ có một phần tử.
- Nhiều phần tử có cùng khóa hoặc cùng giá trị.
- Khóa trùng trong `toMap()`.
- Số lớn có thể gây tràn kiểu số nguyên.
- Số thực có sai số làm tròn.
- Nguồn có encounter order và nguồn không có encounter order.
- Chạy cùng pipeline tuần tự và song song.

Với reduction tùy chỉnh, có thể kiểm tra tính chất bằng cách chia cùng một dữ liệu thành nhiều phân vùng khác nhau, tổng hợp từng phần rồi kết hợp. Kết quả cần tương đương theo hợp đồng đã chọn. Với `BigDecimal`, kiểm thử cả scale và rounding mode nếu chúng ảnh hưởng đến kết quả nghiệp vụ.

## 11. Quy trình chọn reduce hay collect

Hãy đi theo các bước:

1. **Xác định kiểu kết quả:** cần một giá trị hay một container?
2. **Xác định phép kết hợp:** nếu là một giá trị, phép toán có identity và tính kết hợp không?
3. **Xác định multiplicity:** có cần giữ phần tử trùng, loại trùng hay đếm số lần xuất hiện?
4. **Xác định thứ tự:** encounter order có thuộc hợp đồng kết quả không?
5. **Xác định khả năng song song:** accumulator và combiner có thể chia việc an toàn không?
6. **Chọn API:** dùng `reduce()` cho reduction theo giá trị; dùng `collect()` cho mutable container và collector có sẵn.
7. **Kiểm thử hợp đồng:** xác nhận kết quả với dữ liệu rỗng, trùng, đồng hạng và chạy song song.

Một số lựa chọn điển hình:

| Mục tiêu | API phù hợp |
|---|---|
| Tổng các số nguyên hoặc số dài | `mapToInt().sum()`, `mapToLong().sum()` hoặc `reduce()` |
| Min/max | `min()`, `max()` hoặc `reduce()` với phép chọn phù hợp |
| Ghép chuỗi | `Collectors.joining()` |
| Gom vào List/Set | `collect()` với collector tương ứng |
| Map từ khóa đến giá trị | `toMap()` và merge function khi cần |
| Nhóm và tổng hợp | `groupingBy()` với downstream collector |
| Chia thành hai nhóm theo điều kiện | `partitioningBy()` |

Ưu tiên collector chuyên biệt khi thư viện đã cung cấp đúng phép tổng hợp. Các collector chuẩn thường thể hiện rõ ý định và giúp runtime tối ưu tốt hơn so với một reduction tự viết không cần thiết.

## Kết luận

`reduce()` kết hợp các phần tử thành một giá trị và cần identity, accumulator, combiner tuân thủ các tính chất phù hợp, đặc biệt khi chạy song song. `collect()` tích lũy vào vùng chứa mutable bằng supplier, accumulator, combiner và có thể có finisher. Chọn API theo kiểu kết quả, multiplicity, thứ tự và yêu cầu đồng thời; xử lý rõ khóa trùng, identity và tính kết hợp. Khi hợp đồng kết quả được mô tả chính xác, Java Stream có thể thực hiện tổng hợp dễ đọc, kiểm thử được và tận dụng song song một cách an toàn.
