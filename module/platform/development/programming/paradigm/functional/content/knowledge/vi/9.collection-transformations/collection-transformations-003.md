# Làm phẳng (flatten) và flatMap trên dữ liệu lồng nhau

Trong dữ liệu thực tế, một tập hợp thường chứa những **tập hợp con**: đơn hàng có nhiều dòng hàng, phòng học có danh sách học viên, bài viết có nhiều thẻ, một cuộc gọi API trả về nhiều trang, một cây có nhiều nhánh. Khi cần xử lý tất cả phần tử bên trong, ta gặp thao tác **làm phẳng** (*flatten*): biến các nhóm lồng nhau thành một luồng hoặc danh sách phần tử của cấp bên trong.

Giả sử:

```text
Các nhóm:
[
  [1, 2],
  [],
  [3],
  [4, 5]
]
```

Làm phẳng **một tầng**:

```text
[1, 2, 3, 4, 5]
```

Trong Java 8:

```java
List<List<Integer>> groups = Arrays.asList(
    Arrays.asList(1, 2),
    Collections.emptyList(),
    Collections.singletonList(3),
    Arrays.asList(4, 5)
);

List<Integer> flattened = groups.stream()
    .flatMap(List::stream)
    .collect(Collectors.toList());

System.out.println(flattened); // [1, 2, 3, 4, 5]
```

Đây là ví dụ dùng `java.util.List`, `Arrays`, `Collections` và `java.util.stream.Collectors`. `flatMap` đưa một phần tử nguồn tới một **stream con**, rồi nối các stream con theo thứ tự gặp phần tử của nguồn khi có encounter order.

So sánh:

```java
groups.stream().map(List::stream);
```

thì kết quả vẫn là `Stream<Stream<Integer>>`: mỗi nhóm trở thành một stream, **chưa được làm phẳng**. Chữ `flat` trong `flatMap` là sự khác biệt có ý nghĩa về **cấu trúc kiểu dữ liệu**, không chỉ về cách viết ngắn hơn.

Bài này thuộc chương **Biến đổi tập hợp** của module **FUNCTIONAL_PROGRAMMING**. Nó đặt `flatten` và `flatMap` trong tư duy FP: **pure function**, dữ liệu bất biến, hàm bậc cao, hợp thành, xử lý phần tử thiếu, suy luận về tác dụng phụ, và những nguyên tắc tương tự Functor/Monad. Trọng tâm là hiểu **tập nào được làm phẳng, đến mức nào, giữ/mất thông tin gì và cái giá của lựa chọn đó**.

**Phạm vi:** minh họa chính sử dụng **Java 8+**, không yêu cầu thư viện bên ngoài. `Stream.flatMap` xuất hiện từ Java 8; `Optional.stream()` chỉ có từ Java 9, nên bài sẽ chỉ rõ cách tương thích Java 8. Java Stream **không phải collection lưu trữ**, đa số phép biến đổi trung gian là **lazy** và một stream thường chỉ được tiêu thụ một lần. Bài có chương trình Java 8 tự chứa với các phép kiểm tra trên dữ liệu có nhóm rỗng, phần tử thiếu, quan hệ cha–con và thứ tự kết quả.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả **flatten một tầng** trên `List<List<T>>`.
2. Phân biệt kiểu kết quả của `map`, `flatten` và `flatMap`.
3. Giải thích phương trình `flatMap(f, xs) = flatten(map(f, xs))`.
4. Đọc và viết `Stream.flatMap` trong Java 8 với lambda trả `Stream`.
5. Biết khi nào dùng `map` thay vì `flatMap` để tránh vô tình mất ranh giới nhóm.
6. Dự đoán thứ tự phần tử và các nhóm rỗng trong kết quả.
7. Bảo toàn thông tin cha (*provenance*) bằng kiểu dữ liệu có chứa khóa/id.
8. Phân biệt **làm phẳng một tầng** và **làm phẳng đệ quy**.
9. Kết hợp `flatMap` với `filter`, `map`, `collect`, `groupingBy` một cách có chủ đích.
10. Chuyển đổi `Optional<Optional<T>>` và hiểu `Optional.flatMap`.
11. Hiểu khác biệt `Stream.flatMap` và `Optional.flatMap`: kiểu hàm, ngữ nghĩa, số phần tử.
12. Giải thích tại sao `Optional.stream()` không chạy trên Java 8 và đưa ra giải pháp tương thích.
13. Nhận diện `null` tại nguồn hoặc kết quả callback và thiết kế policy rõ.
14. Hiểu tác động của lazy evaluation, thứ tự side effect và terminal operations.
15. Không dùng `flatMap` để lén mở file/tài nguyên rồi bỏ ownership.
16. Phân tích thời gian, allocation, lượng dữ liệu đầu ra, rủi ro bùng nổ tổ hợp.
17. Hiểu ba luật trực giác của `flatMap`/`bind` trên List với hàm thuần.
18. Viết kiểm thử ví dụ và property tests cho thứ tự, kết hợp, rỗng và bất biến dữ liệu nguồn.
19. Chọn collection loop hay stream phù hợp với tính dễ đọc và yêu cầu hệ thống.
20. Áp dụng `flatMap` vào bài toán đơn hàng, lựa chọn dữ liệu và xây pipeline có thể review được.

## 1. Flatten là phép biến đổi cấu trúc, không phải phép tính số

Một danh sách các danh sách có thể biểu diễn:

```text
List<List<A>>
```

`flatten` **một tầng** bỏ **một lớp vỏ List**:

```text
flatten : List<List<A>> -> List<A>
```

Ví dụ:

```text
input  = [[10,20], [30], [], [40,50]]
output = [10,20,30,40,50]
```

**Không phải**:

- Cộng tổng `10+20+...`.
- Biến mỗi phần tử thành một phần tử khác.
- Sắp xếp lại các số.
- Loại bỏ trùng lặp.
- Đệ quy xóa mọi cấp lồng nhau bất kể dữ liệu.

Flatten làm thay đổi **hình dạng container**. Giá trị phần tử có thể được giữ nguyên nếu thao tác chỉ là flatten, còn ranh giới nhóm được bỏ đi.

### Hai câu hỏi về contract

Trước khi làm phẳng, hãy hỏi:

1. **Có cần giữ biết phần tử đến từ nhóm nào không?**
2. **Thứ tự nhóm và thứ tự bên trong nhóm có thuộc kết quả mong muốn không?**

Nếu câu trả lời (1) là “có”, không nên làm phẳng thành `List<Item>` thuần mà bỏ khóa cha; hãy **gắn metadata** cho từng item trước hoặc trong lúc flatMap.

Nếu câu trả lời (2) là “có”, phải dùng nguồn có encounter order và tránh những thao tác trả thứ tự không được cam kết.

## 2. `map` giữ cấu trúc nhóm bên ngoài

Với:

```text
groups = [[1,2], [3]]
```

`map(f)` trên tập hợp ngoài chạy `f` **một lần trên mỗi group**:

```text
map(sum, groups) = [3, 3]
```

Kết quả còn một phần tử cho mỗi nhóm. Một map chỉ đổi **giá trị** của phần tử nguồn, không tự nối các nhóm con mà mapper có thể trả về.

Ví dụ `map` khiến mỗi nhóm trở thành danh sách các số nhân đôi:

```java
List<List<Integer>> doubledGroups = groups.stream()
    .map(group -> group.stream()
        .map(n -> n * 2)
        .collect(Collectors.toList()))
    .collect(Collectors.toList());
```

Kết quả:

```text
[[2,4], [6]]
```

**Vẫn là `List<List<Integer>>`**. Điều này có thể hoàn toàn đúng khi client muốn báo cáo tổng theo nhóm, hiển thị từng phần hoặc giữ phân vùng.

### `map` rồi `flatMap` không phải thao tác giống nhau

```text
map       : List<A> -> List<B>
flatMap   : List<A> -> List<B>, khi f : A -> List<B>
```

Chữ ký rút gọn ở trên mô tả kết quả ngoài cùng, nhưng `flatMap` có điều kiện quan trọng: **callback trả nhiều hoặc không phần tử**. Với `map`, mỗi `A` đóng góp **một `B`**; với `flatMap`, một `A` có thể đóng góp **0, 1 hoặc nhiều `B`**.

Trong Java Stream, hình dạng kiểu chính xác:

```text
map     : Stream<A> × (A -> B)         -> Stream<B>
flatMap : Stream<A> × (A -> Stream<B>) -> Stream<B>
```

Đây là phép biến đổi **một-tới-nhiều**.

## 3. Tách `map` và `flatten` để hiểu `flatMap`

Hãy có:

```text
f : Integer -> List<Integer>
f(n) = [n, -n]
```

Với `xs = [1,2,3]`:

```text
map(f, xs)
  = [[1,-1], [2,-2], [3,-3]]

flatten(map(f,xs))
  = [1,-1,2,-2,3,-3]
```

Nên:

\[
flatMap(f,xs)=flatten(map(f,xs))
\]

Hình dung:

```mermaid
flowchart LR
    A["[1,2,3]"] -->|map n -> [n,-n]| B["[[1,-1],[2,-2],[3,-3]]"]
    B -->|flatten 1 tầng| C["[1,-1,2,-2,3,-3]"]
    A -->|flatMap cùng f| C
```

Đây là **đẳng thức về kết quả cấu trúc** trong mô hình List và các callback phù hợp. Một implementation lazy bằng Stream có thể **không materialize** list lồng trung gian như vế `map` rồi `flatten` minh họa.

### Java

```java
Stream<Integer> result = Stream.of(1, 2, 3)
    .flatMap(n -> Stream.of(n, -n));
```

Kết quả khi terminal duyệt hết:

```text
[1, -1, 2, -2, 3, -3]
```

`flatMap` không phải “map có tốc độ cao hơn”, mà là **map rồi nối cấp lồng mà mapper tạo ra**.

## 4. Zero, one, many: cardinality đầu ra

Một mapper cho `flatMap` có thể trả:

```text
f(a) = []           -> 0 phần tử
f(a) = [b]          -> 1 phần tử
f(a) = [b1,b2,b3]   -> 3 phần tử
```

Ví dụ:

```java
List<String> words = Arrays.asList(
    "functional programming",
    "",
    "map flatMap"
);

List<String> tokens = words.stream()
    .flatMap(line -> Arrays.stream(line.split(" ")))
    .filter(token -> !token.isEmpty())
    .collect(Collectors.toList());
```

Kết quả:

```text
["functional", "programming", "map", "flatMap"]
```

Ở đây `filter` loại bỏ token rỗng; không nên suy rằng riêng `flatMap` luôn có nhiệm vụ bỏ chuỗi rỗng.

**Lưu ý về `split` của Java:** quy tắc dùng regex và cách xử lý chuỗi trắng/phân tách rỗng có chi tiết riêng. Nếu xây tokenizer production, cần định nghĩa khoảng trắng Unicode, nhiều dấu cách, dấu câu và trường hợp rỗng. Mục tiêu ví dụ này chỉ là minh họa một dòng tạo nhiều token.

### Số phần tử đầu ra

Nếu nguồn có `n` phần tử và mỗi mapper trả stream có kích thước \(k_i\), thì khi các stream con đều hữu hạn:

\[
|\text{output}|=\sum_{i=1}^{n}k_i
\]

Đó là lý do `flatMap` có thể **rút ngắn**, **giữ nguyên** hoặc **khuếch đại** số phần tử so với đầu vào. Không có bảo đảm kích thước đầu ra bằng kích thước nguồn.

## 5. Làm phẳng danh sách các danh sách trong Java 8

Một ví dụ đầy đủ cho thao tác cơ bản:

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

public class FlattenListsExample {
    public static void main(String[] args) {
        List<List<String>> teams = Arrays.asList(
            Arrays.asList("An", "Bình"),
            Collections.emptyList(),
            Arrays.asList("Chi", "Dũng")
        );

        List<String> members = teams.stream()
            .flatMap(List::stream)
            .collect(Collectors.toList());

        System.out.println(members);
        // [An, Bình, Chi, Dũng]
    }
}
```

**Điểm cần đọc đúng:**

- `teams.stream()` là `Stream<List<String>>`.
- `List::stream` biến **từng** `List<String>` thành `Stream<String>`.
- `flatMap` tạo luồng `Stream<String>`.
- `collect(toList())` materialize kết quả `List<String>`.
- Nhóm rỗng đóng góp **0** phần tử.
- Nguồn `List` có encounter order, `flatMap` tuần tự cùng collector giữ thứ tự phần tử theo ví dụ này.
- `toList()` collector Java 8 **không hứa** trả `List` bất biến; nếu cần bảo vệ kết quả, hãy copy/đóng gói theo contract.

### Không tự sửa danh sách nguồn

Các phép trên chỉ đọc dữ liệu của `teams` trong ví dụ. Tuy nhiên, `List` của Java **có thể mutable**. Stream API không tự biến danh sách nguồn hoặc phần tử thành bất biến sâu. Trong một luồng có thread khác sửa nguồn, cần đánh giá concurrent modification và visibility riêng.

## 6. Lưu ý: làm phẳng một tầng không xóa mọi cấp lồng

Với:

```text
[
  [[1,2], [3]],
  [[4]]
]
```

kiểu:

```text
List<List<List<Integer>>>
```

Flatten **một lần**:

```text
[[1,2], [3], [4]]
```

vẫn có kiểu:

```text
List<List<Integer>>
```

Flatten **hai lần**:

```text
[1,2,3,4]
```

kiểu:

```text
List<Integer>
```

Java:

```java
List<Integer> result = nested3.stream()
    .flatMap(List::stream)
    .flatMap(List::stream)
    .collect(Collectors.toList());
```

Đoạn `nested3` giả định là `List<List<List<Integer>>>` đã khai báo. Mỗi `flatMap(List::stream)` gỡ đúng **một lớp List**.

**Tránh dùng từ “flatten toàn bộ” nếu thực tế chỉ định một độ sâu.** Với các cấp lồng cố định, chữ ký kiểu generic đã cho biết số lớp còn lại. Với dữ liệu có độ sâu tùy ý (như JSON), cần thuật toán duyệt đệ quy hoặc cấu trúc tổng hợp khác và định nghĩa rõ phần tử nào được coi là lá.

## 7. Dữ liệu lồng nhau chứa nhiều loại đối tượng không phải `List<List<T>>`

Một model nghiệp vụ:

```text
Customer
  -> Orders
       -> OrderLines
```

Không có `List<List<OrderLine>>` trực tiếp nếu mỗi `Order` còn mang `orderId`, `status`, `createdAt`.

Ta có:

```java
List<Customer> customers;
```

và các kiểu quan hệ:

```text
Customer.orders : List<Order>
Order.lines     : List<OrderLine>
```

Muốn lấy mọi dòng hàng:

```java
List<OrderLine> allLines = customers.stream()
    .flatMap(customer -> customer.orders().stream())
    .flatMap(order -> order.lines().stream())
    .collect(Collectors.toList());
```

Đoạn là **pseudocode Java** với các domain type và accessor chưa khai báo ở đây. Điểm quan trọng: một lần flatMap chuyển từ `Customer` sang `Order`; lần tiếp theo từ `Order` sang `OrderLine`.

**Thông tin thuộc khách hàng và đơn hàng có thể bị mất** nếu chỉ giữ `OrderLine` mà nó không mang khóa cha. Ví dụ thực hành sẽ minh họa cách **gắn `orderId`** khi làm phẳng.

## 8. Mất ranh giới nhóm và cách giữ provenance

Giả sử:

```text
Order O-1 -> [Line A, Line B]
Order O-2 -> []
Order O-3 -> [Line C]
```

Làm phẳng:

```text
[Line A, Line B, Line C]
```

Từ danh sách trên **không thể tự suy** rằng `Line C` thuộc `O-3` nếu `Line` không có thông tin đó. Một projection bảo toàn parent key:

```text
[
  (O-1, Line A),
  (O-1, Line B),
  (O-3, Line C)
]
```

Java concept:

```java
List<LineRef> refs = orders.stream()
    .flatMap(order -> order.lines().stream()
        .map(line -> new LineRef(order.id(), line)))
    .collect(Collectors.toList());
```

`LineRef` là một value object của ứng dụng, mang `orderId` và dòng hàng.

### Không phải lúc nào cần giữ parent key

Nếu mục tiêu chỉ là **tổng số lượng đơn vị bán ra**, parent key có thể không cần ở từng phần tử. Nhưng với báo cáo hoàn tiền, truy vết nguồn dữ liệu, audit hoặc phân quyền theo khách hàng, provenance **có thể là điều kiện nghiệp vụ bắt buộc**.

Lựa chọn đúng là **giữ đúng thông tin cần để xử lý tiếp**, thay vì flatten mù quáng rồi thử khôi phục group từ thứ tự của kết quả.

## 9. Flatten có giữ thứ tự và phần tử trùng không?

Với một **List lồng trong List** và một pipeline tuần tự giữ encounter order:

```text
[[1,2], [2], [], [3,1]]
```

cho:

```text
[1,2,2,3,1]
```

**Trùng lặp được giữ**: cả hai số `2` tồn tại, `flatMap` không tự gọi `distinct()`.

**Thứ tự được giữ** theo thứ tự các nhóm nguồn và thứ tự phần tử trong từng nhóm, khi các nguồn/stream con đều có encounter order và pipeline không loại bỏ ràng buộc ordering.

### Với `HashSet` thì sao?

Nếu nguồn là `HashSet`, thứ tự duyệt **không được cam kết** như List. `flatMap` không tạo ra một encounter order ổn định từ nguồn vốn không có nó. Nếu thứ tự là contract, chọn cấu trúc duy trì thứ tự hoặc sắp xếp **có chủ đích**.

### Khi gọi `distinct`

```java
List<Integer> unique = groups.stream()
    .flatMap(List::stream)
    .distinct()
    .collect(Collectors.toList());
```

`distinct()` thêm một quy tắc **loại trùng theo `equals`**, làm thay đổi số phần tử và có chi phí lưu trạng thái. Đây là một phép biến đổi **bổ sung**, không phải thuộc tính của flatMap.

## 10. Kết hợp `filter` với `flatMap`: vị trí lọc thể hiện ý định

Hai cách:

```java
List<Line> lines = orders.stream()
    .filter(order -> order.active())
    .flatMap(order -> order.lines().stream())
    .collect(Collectors.toList());
```

và:

```java
List<Line> lines = orders.stream()
    .flatMap(order -> order.lines().stream())
    .filter(line -> line.quantity() > 0)
    .collect(Collectors.toList());
```

Khác nhau về **cấp được lọc**:

- Lọc **đơn hàng** trước khi flatten: chỉ lấy lines của đơn hàng đang active.
- Lọc **dòng hàng** sau flatten: chỉ lấy các lines có quantity > 0, bất kể order active nếu không có lọc khác.

Nếu cần cả hai:

```java
List<Line> lines = orders.stream()
    .filter(Order::active)
    .flatMap(order -> order.lines().stream())
    .filter(line -> line.quantity() > 0)
    .collect(Collectors.toList());
```

Các đoạn này là snippet với `Order` và `Line` minh họa; chương trình Java 8 đầy đủ sẽ dùng các field/accessor cụ thể.

**Không thể tự đảo việc lọc cha và lọc con** nếu predicate dùng những dữ liệu khác nhau. Đặt `filter` ở đúng **tầng cấu trúc** là một phần của thiết kế, không chỉ tối ưu tốc độ.

## 11. `flatMap` không phải `filter`: loại bỏ hay mở rộng?

Có thể dùng `flatMap` để **chọn và nhân bản phần tử**, ví dụ:

```java
Stream<String> normalized = Stream.of(
        "ok",
        "",
        "review"
    )
    .flatMap(text -> text.isEmpty()
        ? Stream.empty()
        : Stream.of(text, text.toUpperCase(Locale.ROOT)));
```

Kết quả:

```text
["ok", "OK", "review", "REVIEW"]
```

Đây là phép một-tới-nhiều: chuỗi rỗng đóng góp 0, chuỗi khác đóng góp 2.

Nếu mục đích chỉ **loại bỏ phần tử không hợp lệ** mà không cần mở rộng, `filter` thường dễ đọc hơn:

```java
Stream<String> valid = values.stream()
    .filter(s -> !s.isEmpty());
```

Nếu mục đích biến đổi **một phần tử thành một phần tử**, `map` thường đúng ý định hơn:

```java
Stream<String> upper = values.stream()
    .map(s -> s.toUpperCase(Locale.ROOT));
```

**Không cần lạm dụng `flatMap`** để mô phỏng mọi `map` hoặc `filter`; chọn operator phản ánh cardinality thật của phép biến đổi.

## 12. `flatMap` khác một phép nhân Descartes như thế nào?

Khi lồng các lời gọi `flatMap`, một phần tử nguồn có thể kết hợp với **nhiều lựa chọn** khác. Ví dụ:

```java
List<String> colors = Arrays.asList("Red", "Blue");
List<String> sizes = Arrays.asList("S", "M");

List<String> variants = colors.stream()
    .flatMap(color -> sizes.stream()
        .map(size -> color + "-" + size))
    .collect(Collectors.toList());
```

Kết quả:

```text
["Red-S", "Red-M", "Blue-S", "Blue-M"]
```

Đây là **tích Descartes** của hai danh sách được biểu diễn qua `flatMap` và `map`:

\[
|Colors \times Sizes|=|Colors|\cdot|Sizes|
\]

Nếu có `k` danh sách lựa chọn với kích thước \(n_1,\ldots,n_k\), số tổ hợp có thể là:

\[
N=\prod_{i=1}^{k}n_i
\]

Không nên nhầm với flatten đơn thuần có số kết quả bằng **tổng kích thước các nhóm**.

### Bùng nổ tổ hợp

Ba danh sách, mỗi danh sách có 1.000 lựa chọn, có thể tạo **một tỷ tổ hợp**. Một pipeline lazy không materialize tất cả ngay, nhưng một terminal `collect(toList())` vẫn cố giữ kết quả và có thể hết bộ nhớ.

Hãy giới hạn độ lớn, áp dụng bộ lọc sớm khi logic cho phép, phân trang/streaming hoặc chọn thuật toán khác. `flatMap` là công cụ biểu diễn, không làm chi phí số lượng đầu ra biến mất.

## 13. Làm phẳng nhưng giữ cặp khóa cha–con

Một mẫu rất quan trọng với dữ liệu nghiệp vụ:

```java
List<LineRef> flattened = customers.stream()
    .flatMap(customer -> customer.orders().stream()
        .flatMap(order -> order.lines().stream()
            .map(line -> new LineRef(
                customer.id(),
                order.id(),
                line
            ))))
    .collect(Collectors.toList());
```

`LineRef` chứa `customerId`, `orderId` và `line`; các domain type ở đây là pseudocode có accessor. Việc tạo `LineRef` là một **projection có ngữ cảnh**.

Một cách đọc theo cấp:

```text
Customer
  -> mỗi Customer mở ra các Order
  -> mỗi Order mở ra các Line
  -> mỗi Line được gắn CustomerId, OrderId
  -> nối các LineRef thành một danh sách
```

Nhờ vậy caller có thể:

- Tổng hợp theo `customerId`.
- Kiểm toán dòng thuộc đơn nào.
- Trả lỗi đúng `orderId` và dòng lỗi.
- Nhóm lại theo đơn hàng nếu cần.
- Không nhầm một mã SKU xuất hiện ở hai đơn khác nhau.

### Metadata có thể lồng trong mapper hay không?

Một mapper ngoài có quyền truy cập `customer`, mapper trong có quyền truy cập `order`, nên closure trong cùng biểu thức giữ được context:

```java
customer -> customer.orders().stream()
    .flatMap(order -> order.lines().stream()
        .map(line -> new LineRef(
            customer.id(),
            order.id(),
            line
        )))
```

Đây là ví dụ **closure có chủ đích** để gắn parent key. Nếu `customer` là object đồ sộ hoặc Stream bị giữ lâu, cần xem tuổi thọ reference. Không tự kết luận mọi capture là xấu; thay vào đó quản lý lifecycle và chỉ giữ thông tin cần thiết.

## 14. Đảo chiều: `groupingBy` không hoàn tác mọi thông tin đã mất

Nếu có `List<LineRef>` đã mang `orderId`, ta có thể nhóm:

```java
Map<String, List<LineRef>> byOrder = refs.stream()
    .collect(Collectors.groupingBy(
        ref -> ref.orderId
    ));
```

Nhưng đây **không phải phép nghịch đảo hoàn hảo** của flatten:

- Đơn hàng rỗng **không có LineRef**, nên biến mất khỏi kết quả nhóm.
- Thứ tự các nhóm trong `HashMap` không được cam kết.
- Hai đơn hàng có cùng ID vì dữ liệu lỗi có thể bị gộp.
- Metadata không được lưu trong `LineRef` không thể tự suy ra.
- Không có bảo đảm giữ *đúng vị trí ranh giới gốc* của từng nhóm.

Nếu cần thứ tự khóa khi duyệt, có thể chọn:

```java
Map<String, List<LineRef>> byOrder = refs.stream()
    .collect(Collectors.groupingBy(
        ref -> ref.orderId,
        LinkedHashMap::new,
        Collectors.toList()
    ));
```

`LinkedHashMap` ghi nhớ thứ tự **lần đầu xuất hiện của từng khóa** trong pipeline tuần tự có thứ tự, nhưng nó vẫn không thể khôi phục nhóm rỗng đã mất.

**Bài học:** flatten là phép mất thông tin về **phân vùng ngoài** nếu không giữ metadata riêng. Muốn dựng lại cấu trúc ban đầu chính xác, thường phải mang thêm dữ liệu như danh sách nhóm rỗng, id nhóm và vị trí nguồn.

## 15. `Optional.map` trả `Optional` lồng nhau khi mapper trả `Optional`

Với Java 8:

```java
Optional<String> text = Optional.of("42");

Optional<Optional<Integer>> nested = text.map(
    raw -> parsePositiveInt(raw)
);
```

`parsePositiveInt` được giả định trả `Optional<Integer>`.

Type tracing:

```text
text                         : Optional<String>
parsePositiveInt             : String -> Optional<Integer>
text.map(parsePositiveInt)   : Optional<Optional<Integer>>
```

Nếu chỉ muốn “có giá trị nguyên sau khi parse, nếu thành công”, ta thường muốn:

```text
Optional<Integer>
```

và đó là bài toán của `flatMap`.

### `Optional.flatMap`

```java
Optional<Integer> parsed = text.flatMap(
    raw -> parsePositiveInt(raw)
);
```

Kiểu:

```text
flatMap : Optional<A> × (A -> Optional<B>)
       -> Optional<B>
```

Đọc như sau:

- Nếu nguồn `Optional.empty()`, không chạy mapper và trả `empty`.
- Nếu nguồn có `A`, gọi mapper với `A`.
- Mapper trả `Optional<B>`; kết quả **không được bọc thêm một lớp Optional**.

### Khác biệt `Optional.map` và `Optional.flatMap` về null callback

Trong Java 8:

```java
Optional.of("x").map(s -> null)
```

trả `Optional.empty()` vì `map` dùng kết quả theo ngữ nghĩa của `ofNullable`. Trong khi:

```java
Optional.of("x").flatMap(s -> null)
```

**ném `NullPointerException`**: mapper của `flatMap` được kỳ vọng trả một `Optional` khác null.

Đây là chi tiết API cụ thể, không được đánh đồng với `Stream.flatMap` hoặc một khái niệm toán học chung.

## 16. `List<Optional<T>>` có thể được làm phẳng thành `List<T>`

Giả sử một loạt phép tìm kiếm đã cho kết quả:

```java
List<Optional<String>> results = Arrays.asList(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("B")
);
```

Mục tiêu:

```text
[Some("A"), None, Some("B")]
       ->
["A", "B"]
```

### Cách làm tương thích Java 8

```java
List<String> values = results.stream()
    .flatMap(opt ->
        opt.map(Stream::of)
            .orElseGet(Stream::empty))
    .collect(Collectors.toList());
```

Type tracing:

```text
opt                 : Optional<String>
opt.map(Stream::of) : Optional<Stream<String>>
orElseGet(...)      : Stream<String>
flatMap             : Stream<String>
```

Dòng `orElseGet(Stream::empty)` tạo stream rỗng khi Optional thiếu. Cách này giữ thứ tự các Optional có giá trị khi nguồn là List.

### Java 9 trở lên

Từ Java 9, `Optional<T>` có method `stream()`:

```java
List<String> values = results.stream()
    .flatMap(Optional::stream)
    .collect(Collectors.toList());
```

**Không chạy snippet Java 9 này trên JDK 8.** Chọn API theo phiên bản JDK, không theo tên bài.

### Có nên bỏ `None` như vậy trong mọi bài toán?

Không. Nếu một `Optional.empty()` tương ứng một record dữ liệu thiếu cần báo lỗi, flatten thành `List<T>` có thể làm mất số lượng và vị trí bản ghi thiếu. Khi cần báo cáo đầy đủ, hãy giữ `List<Optional<T>>`, hoặc biến dữ liệu thành `Result<T,Error>` với chỉ số/ID.

## 17. `Result.flatMap` có liên quan gì đến biến đổi tập hợp?

Một `Result<T,E>` theo mô hình:

```text
Result<T,E> = Ok(T) | Err(E)
```

thường có một phép `flatMap`:

```text
Result<A,E> × (A -> Result<B,E>)
  -> Result<B,E>
```

Nó xử lý:

```text
Ok(a).flatMap(f) = f(a)
Err(e).flatMap(f) = Err(e)
```

Về bản chất, `flatMap` cho phép **nối các phép tính có cùng loại ngữ cảnh**, tránh tạo `Result<Result<B,E>,E>`.

Tuy nhiên:

- `Stream.flatMap` có thể cho **nhiều** phần tử.
- `Optional.flatMap` có **0 hoặc 1** phần tử có giá trị.
- `Result.flatMap` cho **một nhánh kết quả** là thành công hoặc lỗi; thường fail-fast.
- Không phải một class Java tên `flatMap` nào cũng tự bảo đảm luật của Monad.

**Cùng ý tưởng gộp lớp ngữ cảnh, nhưng chi tiết về thứ tự, lỗi, null và tài nguyên phụ thuộc từng kiểu.**

## 18. `flatten` sâu đòi cấu trúc dữ liệu và chính sách rõ

Đầu vào:

```text
[
  1,
  [2, [3, 4]],
  [],
  5
]
```

không phải kiểu `List<List<Integer>>` đồng nhất, mà là một cấu trúc có **giá trị lá** và **nhóm con** ở độ sâu tùy ý.

Một kiểu tổng đệ quy có thể biểu diễn:

```text
Nested<A> =
    Value(A)
  | Group(List<Nested<A>>)
```

Định nghĩa thuật toán:

```text
deepFlatten(Value(x))      = [x]

deepFlatten(Group(nodes))  =
    concatenate(deepFlatten(node) for each node in nodes)
```

Lúc này **đệ quy** cần xử lý từng nhánh và nhiều cấp. `flatMap` có thể được dùng **bên trong bước Group**, nhưng một lời gọi `List::stream` không tự động “đào xuyên” mọi lớp.

### Một công thức về đệ quy

\[
deepFlatten(Group([n_1,\ldots,n_k]))
=
deepFlatten(n_1)\mathbin{+\!\!+}\cdots
\mathbin{+\!\!+}deepFlatten(n_k)
\]

Ký hiệu \(+\!\!+\) ở đây là **nối danh sách**, không phải phép cộng số.

**Chú ý:** dữ liệu deep nesting không đáng tin có thể quá sâu, có chu trình hoặc tạo đầu ra khổng lồ. Cần giới hạn độ sâu/kích thước và xem xét stack tường minh, visited set hay streaming parser theo hợp đồng. “Deep flatten” không đồng nghĩa có thể dùng recursion không giới hạn trong Java.

## 19. Cây và graph không giống danh sách lồng nhiều tầng

Một cây:

```text
Node("A", [
  Node("B", []),
  Node("C", [
    Node("D", [])
  ])
])
```

có thể được duyệt depth-first rồi flatMap các kết quả con. Nhưng nếu dữ liệu thực tế có **shared nodes** hoặc cycle, phải phân biệt:

- Đếm **mỗi lần xuất hiện trên đường đi**.
- Đếm **các node duy nhất theo identity/ID**.
- Có cho phép duyệt lại một node đã gặp không?
- Có dùng visited set, và chính sách duyệt là gì?

`flatMap` trên một graph có cycle không tự dừng. Một hàm chạy trên `List<List<T>>` hữu hạn không cho phép suy ra một graph tùy ý cũng hữu hạn sau flatten.

### Không nhầm depth-first với breadth-first

Flatten nhiều tầng bằng một DFS đệ quy thường có thứ tự lá **theo depth-first**. BFS dùng hàng đợi có thể trả thứ tự khác. Nếu thứ tự xử lý là một phần contract, cần ghi chiến lược traversal chứ không chỉ nói “flatten tree”.

## 20. `flatMap` không phải công cụ tự động xử lý dữ liệu bất thường

Có hai trường hợp null khác nhau:

```java
List<List<Integer>> groups = Arrays.asList(
    Arrays.asList(1, 2),
    null,
    Arrays.asList(3)
);
```

Với:

```java
groups.stream().flatMap(List::stream)
```

một nhóm `null` gây lỗi khi gọi `List::stream` vì receiver null.

Nếu **nhóm null được định nghĩa là nhóm rỗng**, hãy nêu policy:

```java
List<Integer> values = groups.stream()
    .flatMap(group ->
        group == null
            ? Stream.<Integer>empty()
            : group.stream())
    .collect(Collectors.toList());
```

Tuy nhiên, **biến null thành nhóm rỗng** có thể che dữ liệu lỗi. Với API chất lượng, thường tốt hơn chuẩn hóa/validate tại boundary và dùng collection không null.

### Mapper trả `null` Stream

Với `Stream.flatMap`, JDK quy định nếu **mapped stream là `null`** thì nó được xử lý như **stream rỗng**. Nhưng không nên sử dụng `null` như một tín hiệu nghiệp vụ “không có kết quả”, bởi:

- Người đọc code khó biết đó là chủ đích hay bug.
- `Optional.flatMap` lại có ngữ nghĩa khác khi mapper trả null.
- Caller có thể cần lý do mất dữ liệu.
- Tooling/static analysis và refactor khó hơn.

Hãy trả `Stream.empty()` **một cách tường minh** khi không muốn phát sinh phần tử.

### Null phần tử bên trong khác null nhóm

`Stream` có thể chứa `null` nếu nguồn chứa `null`. `flatMap(List::stream)` không tự loại `null` phần tử. Nếu code tiếp theo gọi `line.sku()`, nó sẽ lỗi. Nếu việc lọc `null` hợp lệ, đặt `filter(Objects::nonNull)` với ý định rõ; nếu không, **từ chối input sai**.

## 21. Ba luật trực giác của `flatMap` trên danh sách

Nếu xem `List<A>` như một ngữ cảnh chứa 0 hoặc nhiều phần tử, ta có:

```text
pure(a) = [a]
flatMap : List<A> × (A -> List<B>) -> List<B>
```

`pure` còn được gọi là `unit` hoặc `return` trong mô hình Monad; đó là tên phép toán, **không phải từ khóa `return` của Java**.

Trong mô hình List hữu hạn với các hàm thuần, ba luật là:

**Đơn vị trái (*left identity*):**

\[
flatMap(pure(a),f)\simeq f(a)
\]

Ví dụ:

```text
flatMap([2], n -> [n,n+1])
    = [2,3]

f(2) = [2,3]
```

**Đơn vị phải (*right identity*):**

\[
flatMap(xs,pure)\simeq xs
\]

Ví dụ:

```text
flatMap([2,4], n -> [n])
    = [2,4]
```

**Tính kết hợp (*associativity*):**

\[
flatMap(flatMap(xs,f),g)
\simeq
flatMap(xs,x\mapsto flatMap(f(x),g))
\]

Ví dụ:

```text
xs = [1,2]
f(n) = [n,n+10]
g(n) = [n*2]

flatMap(flatMap(xs,f),g)
  = [2,22,4,24]

flatMap(xs, x -> flatMap(f(x),g))
  = [2,22,4,24]
```

Các luật giả định các List được hiểu như giá trị, callback thuần và có kết quả xác định, không có mutation/exception ngoài hợp đồng. So sánh theo **thứ tự và giá trị**, không chỉ số lượng.

**Không khẳng định mọi API Java có tên `flatMap` tự thỏa luật trên mọi callback.** Đây là tiêu chuẩn suy luận trên ngữ nghĩa List và các hàm hợp lệ.

## 22. `flatten` là trường hợp riêng của `flatMap`

Một phép:

```text
flatten : List<List<A>> -> List<A>
```

có thể viết ở mức List abstract:

```text
flatten(xss) = flatMap(xss, identity)
```

vì mỗi phần tử của `xss` đã là một `List<A>`.

Cần cẩn thận khi dịch sang Java Stream. Với:

```java
List<List<Integer>> xss = ...;
```

`Stream.flatMap` yêu cầu mapper **trả một Stream**, không phải một List. Vì vậy:

```java
List<Integer> actual = xss.stream()
    .flatMap(List::stream)
    .collect(Collectors.toList());
```

là cách đúng. `Function.identity()` trên một `List<Integer>` **không** trả `Stream<Integer>`, nên không thể dùng trực tiếp để thay `List::stream` ở đây.

### Có nên tạo helper `flatten`?

```java
static <T> List<T> flatten(
    List<List<T>> nested
) {
    return nested.stream()
        .flatMap(List::stream)
        .collect(Collectors.toList());
}
```

Một helper có contract rõ cần nói: các nhóm không null; giữ thứ tự của List; giữ duplicate; không tự sort/distinct; trả một List mới theo kết quả collector; không tự đóng tài nguyên gắn trong phần tử.

Nếu cần snapshot không thể sửa qua API, có thể bọc một bản sao bằng `Collections.unmodifiableList` sau khi kiểm tra bất biến sâu của phần tử.

## 23. `Stream.flatMap` là phép trung gian lười

Pipeline:

```java
Stream<Integer> output = Stream.of(1, 2, 3)
    .flatMap(n -> Stream.of(n, -n));
```

chưa materialize `[1,-1,2,-2,3,-3]` lúc gán `output`. Các intermediate operations của Stream nói chung được **đánh giá lười**; một terminal như `collect` sẽ yêu cầu duyệt nội dung:

```java
List<Integer> list = output.collect(Collectors.toList());
```

Với `findFirst`:

```java
Optional<Integer> first = Stream.of(1, 2, 3)
    .flatMap(n -> Stream.of(n, -n))
    .findFirst();
```

kết quả là `Optional.of(1)` cho nguồn có thứ tự này. Terminal short-circuit không cần thu toàn bộ kết quả để tìm phần tử đầu.

Tuy nhiên, số lần/timing callback có side effect chạy **không nên được xem là hợp đồng nghiệp vụ của pipeline**: tối ưu và short-circuit có thể tránh một số phép gọi trung gian khi được phép. Đừng đặt audit bắt buộc vào một mapper.

### Một Stream chỉ nên tiêu thụ một lần

```java
Stream<String> s = Stream.of("a", "b");
long count = s.count();

// Không thể dựa vào khả năng dùng lại chính s:
s.collect(Collectors.toList());
```

Sử dụng lại một Stream đã chạy terminal có thể ném `IllegalStateException`. Muốn chạy hai truy vấn, nên lưu nguồn có thể tái duyệt (`List`) hoặc tạo pipeline mới.

## 24. Side effect trong mapper làm phép hợp thành khó suy luận

Anti-pattern với `audit` là dependency giả định:

```java
List<String> ids = orders.stream()
    .flatMap(order -> {
        audit.record("visit:" + order.id());
        return order.lines().stream();
    })
    .map(line -> {
        audit.record("line:" + line.sku());
        return line.sku();
    })
    .collect(Collectors.toList());
```

Khi chuyển `collect` sang terminal khác, đổi thứ tự nguồn, dùng parallel hoặc lỗi giữa chừng, trace audit có thể khác. Một terminal short-circuit chỉ cần một phần nguồn; một optimizer có thể bỏ những phép đánh giá trung gian khi được phép. `flatMap` **không bảo đảm side effect đúng một lần**.

Một ranh giới thiết kế rõ:

```text
Pure core:
  flatten + transform immutable values -> computedResult

Imperative shell:
  validate authorization
  persist/audit according to contract
  publish events with error/idempotency policy
```

Nếu mỗi dòng phải phát event theo thứ tự và đúng một lần, shell phải quản lý lỗi, retry, transaction và audit semantics tường minh. **Một lambda nằm trong `flatMap` không tự trở thành pure**, và không tự quản lý exactly-once.

## 25. `Stream.flatMap` và vòng đời stream con

`Stream.flatMap` trong Java quy định: một mapped stream được đóng sau khi nội dung của nó được đưa vào stream đầu ra. Vì vậy, khi mapper tạo stream gắn với tài nguyên, cần hiểu thêm **lifecycle**, không chỉ kiểu phần tử.

Ví dụ với file I/O:

```java
Stream<String> lines = paths.stream()
    .flatMap(path -> {
        try {
            return Files.lines(
                path,
                StandardCharsets.UTF_8
            );
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    });
```

`paths` là `List<Path>` giả định; cần các import từ `java.nio.file`, `java.io` và `java.util.stream.Stream`.

**Những vấn đề phải giải quyết:**

- Tạo pipeline **chưa đọc hết file**: lỗi mở file có thể xuất hiện khi terminal được gọi.
- Mapper tạo stream con từ file; cần bảo đảm tài nguyên được đóng theo lifecycle của pipeline và trường hợp lỗi.
- Outer Stream cũng có thể mang resource hoặc handler đóng; owner cần xử lý đúng.
- Không trả một stream gắn file ra khỏi khối đã đóng source nếu caller không có cách quản lý ownership.
- Nếu đọc nhiều file và file thứ ba lỗi, phải quyết định xử lý **dữ liệu từ hai file trước** thế nào.
- `collect(toList())` có thể giữ toàn bộ các dòng trong bộ nhớ.

Một cách dễ kiểm tra ownership khi bài toán nhỏ:

```java
static List<String> readAllLines(
    List<Path> paths
) throws IOException {
    List<String> all = new ArrayList<>();

    for (Path path : paths) {
        try (Stream<String> oneFile =
                 Files.lines(path, StandardCharsets.UTF_8)) {
            oneFile.forEach(all::add);
        }
    }

    return Collections.unmodifiableList(all);
}
```

Với danh sách rất lớn, ngay cả cách này cũng cần streaming sink/consumer có lỗi và cancellation rõ thay vì materialize toàn bộ. Việc dùng accumulator mutable **cục bộ** không nhất thiết là side effect quan sát được từ API nếu đầu vào và đầu ra không bị mutate/chia sẻ.

## 26. Hiệu năng phụ thuộc tổng số phần tử và mapper

Với `n` nhóm và `m` phần tử nằm trong các nhóm, flatten một tầng thông thường cần xem mỗi nhóm và mỗi phần tử:

\[
T_{\mathrm{flatten}}=O(n+m)
\]

với giả định chi phí phát một phần tử là \(O(1)\).

Nếu materialize `List` kết quả:

\[
M_{\mathrm{result}}=O(m)
\]

tính theo số reference cần giữ, chưa tính object mới do mapper tạo.

Một pipeline Stream lười có thể tránh giữ toàn bộ `m` phần tử khi terminal tiêu thụ từ từ, nhưng overhead cụ thể phụ thuộc mapper, nguồn, terminal và collector.

### Chi phí ẩn

- Mỗi lời gọi `flatMap` có thể tạo một Stream con hoặc object trung gian.
- `LineRef` thêm một object cho mỗi dòng được giữ.
- `collect(toList())` cần cấp phát và mở rộng danh sách.
- `distinct`, `sorted`, `groupingBy` có chi phí trạng thái.
- Nếu mapper deep-copy một collection lớn, độ phức tạp có thể vượt \(O(n+m)\).
- Một bước `split` dùng regex có thể tốn nhiều chi phí hơn chính việc nối stream.

**Đừng mặc định Stream nhanh hơn vòng `for`**. Khi hiệu năng quan trọng, benchmark trên workload và JVM thật, đồng thời đo allocation, latency và peak heap.

## 27. Parallel Stream, ordering và an toàn callback

Ví dụ:

```java
List<Integer> flattened = groups.parallelStream()
    .flatMap(List::stream)
    .collect(Collectors.toList());
```

Khi nguồn List và nhóm con có encounter order, collector giữ encounter order, danh sách kết quả được xây theo **thứ tự logic của nguồn**, nhưng việc gọi mapper trên các worker có thể diễn ra xen kẽ.

Không nên viết:

```java
List<Integer> output = new ArrayList<>();

groups.parallelStream()
    .flatMap(List::stream)
    .forEach(output::add);
```

`ArrayList` không an toàn cho nhiều thread thêm đồng thời, còn `forEach` không cam kết thứ tự. Dùng collector/reduction phù hợp; hoặc giữ tuần tự khi thứ tự và trace cần rõ ràng.

### `forEachOrdered` không bảo đảm nghiệp vụ tự động đúng

`forEachOrdered` phục vụ encounter order của stream có thứ tự, nhưng callback ghi DB, gửi event hoặc mutate trạng thái chia sẻ vẫn cần quản lý concurrency, retry và failure policy riêng.

### Khi nào không song song?

Với nhóm nhỏ, mapper rẻ, thứ tự quan trọng hoặc tác vụ có contention mạnh, chi phí chia task có thể vượt lợi ích. Đừng thêm `.parallel()` chỉ vì nhiều phần tử: yêu cầu có bằng chứng hiệu năng và thread-safety.

## 28. Những lỗi hay gặp khi flatten dữ liệu quan hệ

Giả sử mỗi khách hàng có nhiều đơn và mỗi đơn có nhiều dòng. Một phép flatten không kiểm soát dễ gây:

| Lỗi | Triệu chứng | Hướng sửa |
| --- | --- | --- |
| Mất khóa cha | Không biết dòng thuộc đơn nào | `LineRef(customerId,orderId,line)` |
| Quên nhóm rỗng | Không còn đơn rỗng trong báo cáo | Giữ danh sách nhóm riêng/metadata |
| Bỏ lọc trạng thái | Cộng cả đơn đã hủy | Lọc tại cấp order |
| Bỏ dòng thiếu dữ liệu | Tổng sai nhưng không rõ nguyên nhân | Validate và báo lỗi có kiểu |
| Xóa trùng không chủ đích | Mất dòng cùng SKU hợp lệ | Không gọi `distinct` nếu chưa có policy |
| Thứ tự không ổn định | Kết quả thay giữa lần chạy | Chọn source có order/sort có chủ đích |
| Dùng `map` thay `flatMap` | Kết quả còn lồng nhiều lớp | Kiểm tra chữ ký |
| Dùng `flatMap` thay `map` | Mất nhóm đáng giữ | Xác định output contract |
| Null group/element | NPE hoặc bị bỏ âm thầm | Chính sách boundary rõ |
| Tích Descartes quá lớn | CPU/RAM tăng mạnh | Ước lượng số tổ hợp/giới hạn |
| Stream gắn I/O | Resource sai lifecycle | `try-with-resources`/ownership |
| Callback side effect | Thứ tự/số lần gọi khác kỳ vọng | Pure core, shell điều phối |

Flatten là một **quyết định về semantics của cấu trúc dữ liệu**, không chỉ là xóa một lớp `List` cho ngắn code.

## 29. Chương trình Java 8 tự chứa: `FlattenFlatMapDemo.java`

Chương trình thực hành sau gồm **ba lớp dữ liệu lồng nhau**:

```text
Customer
  └── List<Order>
        ├── status: ACTIVE | CANCELLED
        ├── Optional<String> coupon
        └── List<LineItem>
              ├── sku
              ├── quantity
              └── unitPriceCents
```

Nó minh họa:

- `flatten` danh sách lồng một tầng và hai tầng.
- `flatMapList` với mapper trả `List` để thấy rõ phép nối.
- `Stream.flatMap` để lấy các đơn hàng từ nhiều khách hàng.
- `filter` tại cấp đơn hàng trước khi lấy các dòng.
- Gắn thông tin nguồn bằng `LineRef(customerId,orderId,line)`.
- Làm phẳng `List<Optional<String>>` bằng API tương thích Java 8.
- Dùng `Optional.flatMap` để tránh `Optional<Optional<Integer>>`.
- `groupingBy` trên khóa cha và lý do nhóm không có dòng bị biến mất.
- Tổng tiền dùng `Math.multiplyExact` và `Math.addExact` để định nghĩa policy overflow.
- So kết quả Stream với vòng lặp ở cùng thứ tự logic.
- Ba luật `flatMap` trên List và các trường hợp rỗng.

### Dữ liệu thử

```text
C-1:
  O-101 ACTIVE
    BOOK x2 @1200
    PEN  x3 @250
    coupon VIP10
  O-102 CANCELLED
    BOOK x1 @1200
    coupon OLD

C-2:
  O-201 ACTIVE
    không có dòng
    không có coupon
  O-202 ACTIVE
    PEN  x1 @250
    NOTE x2 @500
    coupon FREESHIP

C-3:
  không có đơn hàng
```

Các quy tắc tính tổng trong demo **chỉ dùng đơn ACTIVE**, không giảm giá theo coupon (coupon là dữ liệu được làm phẳng, không phải công thức giá). Tổng tiền:

\[
2\cdot1200+3\cdot250+1\cdot250+2\cdot500=4400
\]

Việc lược bỏ đơn CANCELLED, giữ dòng trùng SKU ở các đơn khác nhau và không tạo `LineRef` cho đơn rỗng đều là **quyết định rõ của bài lab**.

Lưu thành `FlattenFlatMapDemo.java`, chạy với **JDK 8+**:

```text
javac FlattenFlatMapDemo.java
java FlattenFlatMapDemo
```

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class FlattenFlatMapDemo {

    private FlattenFlatMapDemo() { }

    enum OrderStatus {
        ACTIVE,
        CANCELLED
    }

    // Value object: không có mutable field.
    static final class LineItem {
        final String sku;
        final int quantity;
        final long unitPriceCents;

        LineItem(
            String sku,
            int quantity,
            long unitPriceCents
        ) {
            this.sku = Objects.requireNonNull(
                sku, "sku"
            );

            if (sku.isEmpty()
                    || quantity <= 0
                    || unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                    "Invalid LineItem"
                );
            }

            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }

        long subtotalCents() {
            return Math.multiplyExact(
                unitPriceCents,
                (long) quantity
            );
        }
    }

    static final class Order {
        final String id;
        final OrderStatus status;
        final List<LineItem> lines;
        final Optional<String> coupon;

        Order(
            String id,
            OrderStatus status,
            List<LineItem> lines,
            Optional<String> coupon
        ) {
            this.id = Objects.requireNonNull(id, "id");
            this.status = Objects.requireNonNull(
                status, "status"
            );
            Objects.requireNonNull(lines, "lines");
            this.coupon = Objects.requireNonNull(
                coupon, "coupon"
            );

            if (id.isEmpty()) {
                throw new IllegalArgumentException(
                    "Order id is empty"
                );
            }

            for (LineItem line : lines) {
                Objects.requireNonNull(
                    line, "line item"
                );
            }

            this.lines =
                Collections.unmodifiableList(
                    new ArrayList<>(lines)
                );
        }
    }

    static final class Customer {
        final String id;
        final List<Order> orders;

        Customer(
            String id,
            List<Order> orders
        ) {
            this.id = Objects.requireNonNull(id, "id");
            Objects.requireNonNull(orders, "orders");

            if (id.isEmpty()) {
                throw new IllegalArgumentException(
                    "Customer id is empty"
                );
            }

            for (Order order : orders) {
                Objects.requireNonNull(
                    order, "order"
                );
            }

            this.orders =
                Collections.unmodifiableList(
                    new ArrayList<>(orders)
                );
        }
    }

    // Khi flatten, giữ dữ liệu nguồn cần để báo cáo.
    static final class LineRef {
        final String customerId;
        final String orderId;
        final LineItem line;

        LineRef(
            String customerId,
            String orderId,
            LineItem line
        ) {
            this.customerId = Objects.requireNonNull(
                customerId, "customerId"
            );
            this.orderId = Objects.requireNonNull(
                orderId, "orderId"
            );
            this.line = Objects.requireNonNull(
                line, "line"
            );
        }

        String key() {
            return customerId
                + "/" + orderId
                + "/" + line.sku;
        }
    }

    // Flatten 1 cấp: List<List<A>> -> List<A>.
    static <A> List<A> flatten(
        List<List<A>> nested
    ) {
        Objects.requireNonNull(nested, "nested");

        return nested.stream()
            .flatMap(List::stream)
            .collect(Collectors.toList());
    }

    // Phiên bản List-based của flatMap:
    // mỗi source item mở ra một List<B>.
    static <A, B> List<B> flatMapList(
        List<A> source,
        Function<A, List<B>> mapper
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(mapper, "mapper");

        List<B> result = new ArrayList<>();

        for (A value : source) {
            List<B> generated = Objects.requireNonNull(
                mapper.apply(value),
                "mapper returned null List"
            );

            result.addAll(generated);
        }

        return result;
    }

    static List<Order> allOrders(
        List<Customer> customers
    ) {
        return customers.stream()
            .flatMap(customer ->
                customer.orders.stream())
            .collect(Collectors.toList());
    }

    // 3 cấp: Customer -> active Order -> LineItem.
    static List<LineRef> activeRefs(
        List<Customer> customers
    ) {
        return customers.stream()
            .flatMap(customer ->
                customer.orders.stream()
                    .filter(order ->
                        order.status == OrderStatus.ACTIVE)
                    .flatMap(order ->
                        order.lines.stream()
                            .map(line ->
                                new LineRef(
                                    customer.id,
                                    order.id,
                                    line
                                )
                            )
                    )
            )
            .collect(Collectors.toList());
    }

    // Phiên bản imperative để đối chiếu semantics.
    static List<LineRef> activeRefsLoop(
        List<Customer> customers
    ) {
        List<LineRef> result = new ArrayList<>();

        for (Customer customer : customers) {
            for (Order order : customer.orders) {
                if (order.status != OrderStatus.ACTIVE) {
                    continue;
                }

                for (LineItem line : order.lines) {
                    result.add(new LineRef(
                        customer.id,
                        order.id,
                        line
                    ));
                }
            }
        }

        return result;
    }

    static List<String> refKeys(
        List<LineRef> refs
    ) {
        return refs.stream()
            .map(LineRef::key)
            .collect(Collectors.toList());
    }

    // Flatten Optional ở Java 8:
    // Optional.of(v) -> Stream.of(v)
    // Optional.empty() -> Stream.empty()
    static Stream<String> optionalStream(
        Optional<String> value
    ) {
        Objects.requireNonNull(value, "value");

        return value
            .map(Stream::of)
            .orElseGet(Stream::empty);
    }

    static List<String> activeCoupons(
        List<Customer> customers
    ) {
        return customers.stream()
            .flatMap(customer ->
                customer.orders.stream())
            .filter(order ->
                order.status == OrderStatus.ACTIVE)
            .flatMap(order ->
                optionalStream(order.coupon))
            .collect(Collectors.toList());
    }

    static Map<String, List<LineRef>> byOrder(
        List<LineRef> refs
    ) {
        return refs.stream()
            .collect(Collectors.groupingBy(
                ref -> ref.orderId,
                LinkedHashMap::new,
                Collectors.toList()
            ));
    }

    static long totalCents(List<LineRef> refs) {
        return refs.stream()
            .mapToLong(ref ->
                ref.line.subtotalCents())
            .reduce(0L, Math::addExact);
    }

    // Một parse không có side effect, báo không có
    // kết quả bằng Optional.empty thay vì null.
    static Optional<Integer> parsePositiveInt(
        String raw
    ) {
        if (raw == null) {
            return Optional.empty();
        }

        try {
            int value = Integer.parseInt(raw.trim());

            return value > 0
                ? Optional.of(value)
                : Optional.empty();
        } catch (NumberFormatException ex) {
            return Optional.empty();
        }
    }

    static int checks;

    static void check(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
        checks++;
    }

    static void checkEqual(
        Object expected,
        Object actual,
        String message
    ) {
        check(Objects.equals(expected, actual),
            message + ": expected=" + expected
                + ", actual=" + actual);
    }

    public static void main(String[] args) {

        // 1. FlatMap một tầng.
        List<List<Integer>> groups = Arrays.asList(
            Arrays.asList(1, 2),
            Collections.<Integer>emptyList(),
            Collections.singletonList(3),
            Arrays.asList(4, 5)
        );

        checkEqual(
            Arrays.asList(1, 2, 3, 4, 5),
            flatten(groups),
            "flatten one level"
        );

        checkEqual(
            Arrays.asList(1, -1, 2, -2, 3, -3),
            flatMapList(
                Arrays.asList(1, 2, 3),
                n -> Arrays.asList(n, -n)
            ),
            "flatMapList expands"
        );

        checkEqual(
            Arrays.asList(1, 2),
            groups.get(0),
            "source group unchanged"
        );

        checkEqual(
            Collections.emptyList(),
            flatten(Collections.<List<Integer>>emptyList()),
            "empty outer list"
        );

        // 2. Hai cấp lồng ngoài.
        List<List<List<Integer>>> triple =
            Arrays.asList(
                Arrays.asList(
                    Arrays.asList(1, 2),
                    Collections.singletonList(3)
                ),
                Collections.singletonList(
                    Collections.singletonList(4)
                )
            );

        List<List<Integer>> oneLevel = triple.stream()
            .flatMap(List::stream)
            .collect(Collectors.toList());

        checkEqual(
            Arrays.asList(
                Arrays.asList(1, 2),
                Collections.singletonList(3),
                Collections.singletonList(4)
            ),
            oneLevel,
            "one level still nested"
        );

        checkEqual(
            Arrays.asList(1, 2, 3, 4),
            flatten(oneLevel),
            "two levels flattened"
        );

        // 3. Dữ liệu có context cha và đơn rỗng.
        LineItem book2 = new LineItem(
            "BOOK", 2, 1_200L
        );
        LineItem pen3 = new LineItem(
            "PEN", 3, 250L
        );
        LineItem book1 = new LineItem(
            "BOOK", 1, 1_200L
        );
        LineItem pen1 = new LineItem(
            "PEN", 1, 250L
        );
        LineItem note2 = new LineItem(
            "NOTE", 2, 500L
        );

        List<LineItem> callerOwned =
            new ArrayList<>(Arrays.asList(book2, pen3));

        Order first = new Order(
            "O-101",
            OrderStatus.ACTIVE,
            callerOwned,
            Optional.of("VIP10")
        );

        // Đổi List caller sau khi tạo Order:
        // Order phải còn hai dòng vì đã copy.
        callerOwned.clear();

        Order cancelled = new Order(
            "O-102",
            OrderStatus.CANCELLED,
            Collections.singletonList(book1),
            Optional.of("OLD")
        );

        Order empty = new Order(
            "O-201",
            OrderStatus.ACTIVE,
            Collections.<LineItem>emptyList(),
            Optional.<String>empty()
        );

        Order last = new Order(
            "O-202",
            OrderStatus.ACTIVE,
            Arrays.asList(pen1, note2),
            Optional.of("FREESHIP")
        );

        List<Customer> customers = Arrays.asList(
            new Customer(
                "C-1",
                Arrays.asList(first, cancelled)
            ),
            new Customer(
                "C-2",
                Arrays.asList(empty, last)
            ),
            new Customer(
                "C-3",
                Collections.<Order>emptyList()
            )
        );

        check(first.lines.size() == 2,
            "defensive copy of lines");

        check(customers.size() == 3,
            "three customers");

        check(allOrders(customers).size() == 4,
            "four orders including empty order");

        long activeOrderCount = allOrders(customers)
            .stream()
            .filter(o ->
                o.status == OrderStatus.ACTIVE)
            .count();

        check(activeOrderCount == 3L,
            "three active orders");

        long allLineCount = allOrders(customers)
            .stream()
            .flatMap(o -> o.lines.stream())
            .count();

        check(allLineCount == 5L,
            "five lines including cancelled");

        List<LineRef> refs = activeRefs(customers);
        List<LineRef> viaLoop =
            activeRefsLoop(customers);

        check(refs.size() == 4,
            "four active lines");

        checkEqual(
            Arrays.asList(
                "C-1/O-101/BOOK",
                "C-1/O-101/PEN",
                "C-2/O-202/PEN",
                "C-2/O-202/NOTE"
            ),
            refKeys(refs),
            "parent provenance and encounter order"
        );

        checkEqual(
            refKeys(refs),
            refKeys(viaLoop),
            "loop and Stream observational result"
        );

        check(totalCents(refs) == 4_400L,
            "total revenue on active orders");

        int totalQuantity = refs.stream()
            .mapToInt(ref -> ref.line.quantity)
            .sum();

        check(totalQuantity == 8,
            "total quantity on active orders");

        checkEqual(
            Arrays.asList("VIP10", "FREESHIP"),
            activeCoupons(customers),
            "flatten active optional coupons"
        );

        Map<String, List<LineRef>> grouped =
            byOrder(refs);

        checkEqual(
            Arrays.asList("O-101", "O-202"),
            new ArrayList<>(grouped.keySet()),
            "stable first-seen group order"
        );

        check(grouped.get("O-101").size() == 2,
            "first active order has two refs");

        check(grouped.get("O-202").size() == 2,
            "last active order has two refs");

        check(!grouped.containsKey("O-201"),
            "empty order not reconstructible");

        check(!grouped.containsKey("O-102"),
            "cancelled order filtered out");

        // 4. Optional.map vs Optional.flatMap.
        Optional<Optional<Integer>> nested =
            Optional.of(" 7 ")
                .map(FlattenFlatMapDemo::parsePositiveInt);

        Optional<Integer> plain =
            Optional.of(" 7 ")
                .flatMap(FlattenFlatMapDemo::parsePositiveInt);

        checkEqual(
            Optional.of(Optional.of(7)),
            nested,
            "map retains Optional nesting"
        );

        checkEqual(
            Optional.of(7),
            plain,
            "flatMap removes Optional nesting"
        );

        checkEqual(
            Optional.empty(),
            parsePositiveInt("bad"),
            "invalid number yields empty"
        );

        checkEqual(
            Optional.empty(),
            parsePositiveInt("0"),
            "nonpositive yields empty"
        );

        List<Optional<String>> options = Arrays.asList(
            Optional.of("A"),
            Optional.<String>empty(),
            Optional.of("B")
        );

        checkEqual(
            Arrays.asList("A", "B"),
            options.stream()
                .flatMap(FlattenFlatMapDemo::optionalStream)
                .collect(Collectors.toList()),
            "flatten a list of Optionals in Java 8"
        );

        // 5. Tích Descartes bằng flatMap + map.
        List<String> variants =
            Arrays.asList("RED", "BLUE").stream()
                .flatMap(color ->
                    Arrays.asList("S", "M").stream()
                        .map(size -> color + "-" + size))
                .collect(Collectors.toList());

        checkEqual(
            Arrays.asList(
                "RED-S", "RED-M", "BLUE-S", "BLUE-M"
            ),
            variants,
            "Cartesian product"
        );

        // 6. Các luật flatMap ở mức List giá trị.
        Function<Integer, List<Integer>> f =
            n -> Arrays.asList(n, n + 10);

        Function<Integer, List<Integer>> g =
            n -> Collections.singletonList(n * 2);

        List<Integer> seed = Arrays.asList(1, 2);

        checkEqual(
            f.apply(3),
            flatMapList(
                Collections.singletonList(3), f
            ),
            "left identity"
        );

        checkEqual(
            seed,
            flatMapList(
                seed,
                n -> Collections.singletonList(n)
            ),
            "right identity"
        );

        checkEqual(
            flatMapList(
                flatMapList(seed, f), g
            ),
            flatMapList(
                seed,
                n -> flatMapList(f.apply(n), g)
            ),
            "associativity"
        );

        // 7. Mapper null không âm thầm được bỏ qua
        // trong helper List-based của chương trình.
        boolean rejectedNullList = false;

        try {
            flatMapList(
                Collections.singletonList(1),
                n -> (List<Integer>) null
            );
        } catch (NullPointerException expected) {
            rejectedNullList = true;
        }

        check(rejectedNullList,
            "reject null mapper result");

        // 8. Overflow có policy tường minh.
        boolean overflowDetected = false;

        try {
            new LineItem(
                "OVERFLOW", 2, Long.MAX_VALUE
            ).subtotalCents();
        } catch (ArithmeticException expected) {
            overflowDetected = true;
        }

        check(overflowDetected,
            "overflow detected");

        System.out.println(
            "Flattened: " + flatten(groups)
        );
        System.out.println(
            "Active refs: " + refKeys(refs)
        );
        System.out.println(
            "Active amount (cents): "
                + totalCents(refs)
        );
        System.out.println(
            "Active coupons: "
                + activeCoupons(customers)
        );
        System.out.println(
            "All flatMap checks passed: "
                + checks
        );
    }
}
```

### Kết quả dự kiến (phần nội dung)

```text
Flattened: [1, 2, 3, 4, 5]
Active refs: [C-1/O-101/BOOK, C-1/O-101/PEN, C-2/O-202/PEN, C-2/O-202/NOTE]
Active amount (cents): 4400
Active coupons: [VIP10, FREESHIP]
All flatMap checks passed: 33
```

Dòng cuối hiển thị **33 phép kiểm tra** trong `main`, mỗi lời gọi `check` hoặc `checkEqual` làm tăng bộ đếm đúng một lần. Số lượng này được đối chiếu tĩnh với các lời gọi assertion trong chương trình, không phải kết quả chạy compiler/JVM.

### Những kết luận từ ví dụ

- `allOrders` làm phẳng cấp **Customer → Order**.
- `activeRefs` làm phẳng thêm cấp **Order → LineItem**, gắn ID ở mỗi dòng.
- `OrderStatus.CANCELLED` được lọc **trước** khi lấy lines; vì thế không tính tiền dòng BOOK của O-102.
- `O-201` là một đơn ACTIVE nhưng **không có dòng**. Nó không xuất hiện trong `byOrder(refs)`, minh họa rằng flatten không giữ các nhóm rỗng.
- Dòng `PEN` xuất hiện ở cả O-101 và O-202, được **giữ hai lần**.
- `VIP10` và `FREESHIP` được lấy từ `Optional` ở Java 8 mà không cần `Optional.stream()` của Java 9.
- Giá trị `4400` là tổng các dòng đã giữ; **chưa áp dụng coupon**, chưa ghi DB và chưa thay số lượng tồn kho.
- `flatMapList` làm rõ cơ chế nối danh sách, khác với `Stream.flatMap` ở chữ ký mapper và đặc tính lazy.

### Bất biến và ranh giới pure

`Order` và `Customer` copy các danh sách đầu vào rồi bọc thành `unmodifiableList`. `LineItem` giữ các trường nguyên thủy và `String` bất biến. Vì thế, trong mô hình được xây **với các constructor này**, các hàm flatten và tính tiền không sửa nguồn hay đọc biến global mutable.

`main` có `checks` static mutable để đếm test và có console output, nên **không phải toàn bộ chương trình đều thuần**. Điều quan trọng là những hàm xử lý dữ liệu (`activeRefs`, `activeCoupons`, `totalCents`, `flatMapList`) có thể được suy luận như biến đổi giá trị trên input ổn định.

## 30. Đọc pipeline bằng cách theo dấu kiểu dữ liệu

Một cách kiểm tra `flatMap` hiệu quả là viết **kiểu sau mỗi stage**.

Xét:

```java
List<Customer> customers = ...;

List<String> ids = customers.stream()
    .flatMap(c -> c.orders.stream())
    .filter(o -> o.status == OrderStatus.ACTIVE)
    .flatMap(o -> o.lines.stream())
    .map(line -> line.sku)
    .collect(Collectors.toList());
```

Bảng kiểu:

| Stage | Kiểu |
| --- | --- |
| `customers` | `List<Customer>` |
| `.stream()` | `Stream<Customer>` |
| `.flatMap(c -> c.orders.stream())` | `Stream<Order>` |
| `.filter(active)` | `Stream<Order>` |
| `.flatMap(o -> o.lines.stream())` | `Stream<LineItem>` |
| `.map(line -> line.sku)` | `Stream<String>` |
| `.collect(toList())` | `List<String>` |

Dữ liệu từng cấp được bỏ theo thứ tự **Customer → Order → LineItem → String**.

### Tại sao `map` ở cuối là hợp lý?

`line -> line.sku` trả **một** `String` cho mỗi `LineItem`, nên `map` diễn tả phép một-tới-một. Dùng `flatMap(line -> Stream.of(line.sku))` cũng tạo một phần tử, nhưng dài hơn và che mất thông tin rằng mỗi dòng có đúng một SKU theo model.

### Khi cần cả parent key

Sau stage:

```text
Stream<Order> -> Stream<LineItem>
```

nếu `LineItem` không mang `orderId`, ta không còn biết đơn nào sở hữu dòng. Đó là lý do chương trình demo **gắn `LineRef` trước khi rời khỏi phạm vi lambda có `order` và `customer`**.

Đọc kiểu và kiểm tra dữ liệu còn giữ là hai thao tác bổ sung: **generic type đúng không đồng nghĩa context nghiệp vụ được bảo toàn**.

## 31. Khi nào `flatMap` “bỏ mất lỗi” một cách nguy hiểm?

Một số lập trình viên biến validation thành:

```java
List<Integer> quantities = rawValues.stream()
    .map(FlattenFlatMapDemo::parsePositiveInt)
    .flatMap(FlattenFlatMapDemo::optionalStreamForInt)
    .collect(Collectors.toList());
```

Đây là **pseudocode**; chương trình demo chỉ định nghĩa `optionalStream` cho `Optional<String>`, còn `optionalStreamForInt` minh họa helper tương tự với `Optional<Integer>`.

Nếu đầu vào:

```text
["2", "abc", "3"]
```

cho:

```text
[2, 3]
```

thì `"abc"` **biến mất khỏi kết quả**. Điều đó có thể phù hợp nếu contract nói “lấy những số dương parse được, bỏ số sai”. Nhưng nếu người dùng cần thông báo lỗi ở vị trí thứ hai, flatten đã che mất vấn đề.

### Thiết kế dựa trên hợp đồng lỗi

Ba yêu cầu khác nhau:

| Yêu cầu | Kiểu dữ liệu có thể phù hợp |
| --- | --- |
| Bỏ giá trị vắng/sai và chỉ lấy phần hợp lệ | `List<Optional<T>>` rồi flatten |
| Giữ vị trí những phần tử thất bại | `List<Result<T,Error>>` với chỉ số/ID |
| Toàn lô phải thành công, hoặc trả toàn bộ lỗi | `Validation`/traverse tùy chính sách |
| Dừng ở lỗi đầu tiên | `Result<List<T>,Error>` fail-fast |
| Chỉ muốn đếm số lỗi | Giữ kết quả parse từng phần tử rồi tổng hợp |

**Không được suy rằng `Optional.empty` tương đương lỗi nghiệp vụ**, hay rằng `flatMap` được phép bỏ mọi thông tin lỗi. Hãy bảo đảm kiểu đầu ra giữ được đúng quan sát mà caller cần.

## 32. Ba bước refactor từ vòng lặp sang `flatMap`

Mã mệnh lệnh dễ hiểu:

```java
List<LineRef> output = new ArrayList<>();

for (Customer customer : customers) {
    for (Order order : customer.orders) {
        if (order.status != OrderStatus.ACTIVE) {
            continue;
        }

        for (LineItem line : order.lines) {
            output.add(new LineRef(
                customer.id, order.id, line
            ));
        }
    }
}
```

Đổi sang Stream nên thực hiện theo từng bước có bằng chứng.

**Bước 1 — Xác định contract.**

```text
Input: List<Customer> ổn định
Output: List<LineRef>
Thứ tự: customer -> order -> line
Bỏ: order CANCELLED
Giữ: ID customer, ID order, số dòng trùng
Không làm: ghi I/O, loại trùng, sort, thay trạng thái gốc
```

**Bước 2 — Đổi từng tầng.**

```java
List<LineRef> refs = customers.stream()
    .flatMap(customer ->
        customer.orders.stream()
            .filter(order ->
                order.status == OrderStatus.ACTIVE)
            .flatMap(order ->
                order.lines.stream()
                    .map(line -> new LineRef(
                        customer.id,
                        order.id,
                        line
                    ))
            )
    )
    .collect(Collectors.toList());
```

**Bước 3 — So kết quả bằng test.**

Không chỉ so kích thước. So:

- Khóa `customerId/orderId`.
- Thứ tự các dòng.
- Số lần xuất hiện cùng SKU.
- Không có dòng từ đơn CANCELLED.
- Không bỏ dòng hợp lệ.
- Không mutate các List đầu vào.
- Thời điểm lỗi, exception hoặc audit nếu code cũ có hiệu ứng.

Trong demo, `activeRefsLoop` và `activeRefs` trả danh sách `LineRef`; chương trình so **danh sách chuỗi khóa theo thứ tự**, một tập con của contract cần có. Ứng dụng thật còn phải so **toàn bộ payload** nếu đó là dữ liệu người dùng quan sát.

### Khi không nên thay vòng lặp

Nếu code cũ interleave audit, transaction, retry hoặc resource acquisition theo từng dòng, một pipeline `flatMap` gom dữ liệu trước rồi mới làm I/O **có thể thay đổi hành vi quan sát**. Chọn giữ vòng lặp ở shell và dùng các pure helper cho từng dòng nếu nó mô tả nghiệp vụ rõ hơn.

## 33. Thiết kế thử nghiệm property-based cho `flatten`

Dùng một generator tạo các nhóm hữu hạn, không null và không mutate trong khi test.

### Thuộc tính về số phần tử

\[
length(flatten(xss))
=
\sum_{xs\in xss}length(xs)
\]

Ví dụ:

```text
xss = [[1,2], [], [3,4,5]]
length(flatten(xss)) = 5
sum of group lengths  = 2+0+3 = 5
```

### Thuộc tính về thứ tự

Với `xss = [a,b,c]`:

\[
flatten([a,b,c]) \simeq a \mathbin{+\!\!+} b \mathbin{+\!\!+} c
\]

ký hiệu nối danh sách ở đây giữ toàn bộ phần tử theo **thứ tự của từng List**.

### Thuộc tính về rỗng

```text
flatten([])            = []
flatten([[],[],[]])    = []
flatten([[x]])         = [x]
flatten([xs,[]])       = xs
flatten([[],xs])       = xs
```

### Thuộc tính đơn vị và kết hợp

Với `flatMapList` và hàm thuần `f`, `g`, kiểm tra left/right identity và associativity như mục 21. Generator phải tránh các input khiến hàm ném exception nếu mục tiêu là kiểm tra luật trên miền **đã hứa**.

### Thuộc tính bất biến nguồn

Tạo snapshot sâu đủ cho kiểu nguồn rồi chạy flatten. Sau đó xác minh:

```text
source after == source before (theo value semantics)
```

Nếu source chứa object mutable, **so `List.equals` đơn thuần có thể không đủ** để phát hiện mutation ẩn hoặc aliasing. Bổ sung kiểm tra các trường có ý nghĩa.

### Khi property thất bại

Lưu seed và rút gọn phản ví dụ (*shrinking*): giảm số nhóm, bỏ phần tử không cần thiết, thu giá trị về số nhỏ, giữ nhóm gây lỗi. Một lỗi thường thu về:

```text
[[1], [], [1]]
```

nếu một implementation đã gọi `distinct()` không chủ đích và làm mất số `1` xuất hiện lần thứ hai.

## 34. Bài tập thực hành có lời giải

### Bài 1. Đọc kết quả flatten

Cho:

```text
[[1,2], [], [3,4], [5]]
```

**Lời giải:** `[1,2,3,4,5]`. Nhóm rỗng đóng góp 0 phần tử, thứ tự và giá trị trùng được giữ nếu có.

### Bài 2. Flatten danh sách rỗng

`flatten([])` bằng gì?

**Lời giải:** `[]`, vì không có nhóm nào đóng góp phần tử.

### Bài 3. Flatten ba nhóm đều rỗng

`flatten([[],[],[]])` bằng gì?

**Lời giải:** `[]`. Kết quả không cho biết ban đầu có ba nhóm rỗng nếu không giữ metadata.

### Bài 4. `map` hay `flatMap`?

Một mapper `n -> n * 10` trả đúng một số cho mỗi số.

**Lời giải:** Dùng `map`, vì phép biến đổi một-tới-một.

### Bài 5. Mapper trả nhiều số

Một số `n` biến thành `[n,-n]` rồi nối tất cả kết quả.

**Lời giải:** Dùng `flatMap`; với Stream:

```java
List<Integer> result = Stream.of(1, 2)
    .flatMap(n -> Stream.of(n, -n))
    .collect(Collectors.toList());
```

Kết quả `[1,-1,2,-2]`.

### Bài 6. Mapper không trả số nào

Muốn bỏ mọi số âm bằng `flatMap`.

**Lời giải:**

```java
Stream<Integer> nonnegative = Stream.of(-1, 0, 2)
    .flatMap(n -> n >= 0
        ? Stream.of(n)
        : Stream.<Integer>empty());
```

Kết quả `[0,2]`. Tuy nhiên dùng `filter(n -> n >= 0)` là lựa chọn đơn giản hơn khi chỉ cần lọc.

### Bài 7. Xác định kiểu sau `map`

Với `Stream<Integer>`, mapper trả `List<String>`.

**Lời giải:** Kết quả `map` có kiểu `Stream<List<String>>`, không tự thành `Stream<String>`.

### Bài 8. Xác định kiểu sau `flatMap`

Với `Stream<Integer>`, mapper trả `Stream<String>`.

**Lời giải:** Kết quả `Stream<String>`. Mỗi số nguồn có thể đóng góp nhiều chuỗi.

### Bài 9. Vì sao `flatMap(Function.identity())` không phù hợp?

Trên `Stream<List<Integer>>`, `Function.identity()` trả `List<Integer>`.

**Lời giải:** `Stream.flatMap` yêu cầu callback trả `Stream<Integer>`. Dùng `flatMap(List::stream)`.

### Bài 10. Phân biệt hai tầng và ba tầng

Cho `List<List<List<Integer>>>`. Một lần `.flatMap(List::stream)` trả gì?

**Lời giải:** `Stream<List<Integer>>`. Muốn `Stream<Integer>` cần thêm một lần `.flatMap(List::stream)`, với các nhóm con hợp lệ.

### Bài 11. Giữ trùng lặp

```text
[[1,2], [2], [1]]
```

**Lời giải:** `[1,2,2,1]`, không tự gọi `distinct`.

### Bài 12. Thứ tự nguồn là `HashSet`

Có thể khẳng định kết quả luôn theo thứ tự chèn không?

**Lời giải:** Không. `HashSet` không có encounter order được cam kết; cần nguồn có thứ tự hoặc sắp xếp theo contract.

### Bài 13. `flatMap` có tự sort không?

**Lời giải:** Không. Nếu yêu cầu tăng dần, thêm `sorted` có chủ đích và chấp nhận chi phí/order semantics mới.

### Bài 14. `List` có nhóm null

```java
List<List<Integer>> groups = Arrays.asList(
    Arrays.asList(1,2),
    null
);
```

**Lời giải:** `flatMap(List::stream)` không xử lý được null receiver. Validate/chặn tại boundary; chỉ biến null thành empty nếu chính sách cho phép.

### Bài 15. `Stream.flatMap` mapper trả null

Nó có giống `Optional.flatMap` không?

**Lời giải:** Không. `Stream.flatMap` xử lý mapped stream null như empty; `Optional.flatMap` ném `NullPointerException`. Nên trả `Stream.empty()` tường minh.

### Bài 16. `Optional.map` tạo kiểu gì?

```text
source: Optional<String>
parse: String -> Optional<Integer>
```

**Lời giải:** `source.map(parse)` có kiểu `Optional<Optional<Integer>>`.

### Bài 17. `Optional.flatMap` tạo kiểu gì?

Với cùng source và mapper ở bài 16.

**Lời giải:** `Optional<Integer>`, không có lớp Optional thừa.

### Bài 18. `Optional.empty().flatMap(f)` có gọi `f` không?

**Lời giải:** Không. Khi không có giá trị, callback không được gọi và kết quả vẫn empty.

### Bài 19. Java 8 có `Optional.stream()` chưa?

**Lời giải:** Chưa; method xuất hiện ở Java 9. Java 8 dùng:

```java
opt.map(Stream::of).orElseGet(Stream::empty)
```

với `opt : Optional<T>` hợp lệ.

### Bài 20. Flatten `List<Optional<String>>`

```text
[Some("A"), None, Some("B")]
```

**Lời giải:** `["A","B"]` nếu contract muốn bỏ absence; nếu cần lưu vị trí thiếu thì không nên flatten mất `None`.

### Bài 21. Lỗi parse bị mất

Dữ liệu `["2","bad","3"]` parse bằng Optional rồi flatten.

**Lời giải:** Có thể chỉ còn `[2,3]`, không có vị trí/mã lỗi của `"bad"`. Dùng kết quả có kiểu và chỉ số dòng nếu cần báo lỗi.

### Bài 22. Flatten quan hệ hai tầng

`Customer.orders` là `List<Order>`. Muốn mọi Order:

**Lời giải:**

```java
List<Order> all = customers.stream()
    .flatMap(c -> c.orders.stream())
    .collect(Collectors.toList());
```

Đúng với model Java 8 trong bài lab.

### Bài 23. Flatten quan hệ ba tầng

`Customer -> Orders -> Lines`.

**Lời giải:**

```java
Stream<LineItem> lines = customers.stream()
    .flatMap(c -> c.orders.stream())
    .flatMap(o -> o.lines.stream());
```

Mỗi `flatMap` bỏ một cấp quan hệ.

### Bài 24. Vì sao mất `orderId`?

Pipeline chỉ giữ `LineItem` mà không có field orderId.

**Lời giải:** Cấu trúc nhóm `Order` đã bị bỏ; `LineItem` không tự chứa khóa cha. Tạo `LineRef(orderId,line)` khi còn nằm trong phạm vi lambda có `order`.

### Bài 25. Làm phẳng mà giữ cả customerId

**Lời giải:** Dùng `LineRef(customer.id,order.id,line)` bên trong mapper lồng; xem method `activeRefs` của demo.

### Bài 26. Một đơn ACTIVE rỗng xuất hiện ở kết quả `LineRef` không?

**Lời giải:** Không, vì không có Line để tạo `LineRef`. Giữ danh sách order riêng/metadata nếu báo cáo cần hiện đơn rỗng.

### Bài 27. Có thể dựng lại đầy đủ các đơn từ `LineRef` không?

**Lời giải:** Không nói chung. Đơn không có dòng biến mất; field không lưu trong `LineRef` không thể suy ra. `groupingBy(orderId)` chỉ khôi phục một phần quan hệ.

### Bài 28. Vì sao cần lọc cấp cha?

Muốn bỏ mọi dòng của đơn CANCELLED.

**Lời giải:** Lọc `OrderStatus.ACTIVE` trước khi flatMap các dòng, vì `LineItem` không chứa trạng thái đơn.

### Bài 29. Cùng SKU có phải cùng dòng không?

Hai Order đều có dòng `PEN`.

**Lời giải:** Không. SKU giống nhau không có nghĩa chúng là một bản ghi nghiệp vụ. Không tự `distinct` theo SKU khi cần giữ cả hai.

### Bài 30. Tổng tiền từ bài lab

Đơn O-101 có BOOK x2 @1200, PEN x3 @250; O-202 có PEN x1 @250, NOTE x2 @500.

**Lời giải:** `2400 + 750 + 250 + 1000 = 4400` cent. O-102 đã hủy không tính.

### Bài 31. Đơn rỗng ảnh hưởng thế nào đến `count()`?

Demo có ba Order ACTIVE nhưng chỉ hai đơn có Line.

**Lời giải:** Đếm Order ACTIVE trả 3; `byOrder(activeRefs)` có hai khóa vì O-201 không đóng góp LineRef. Chọn phép đếm theo đúng tầng dữ liệu.

### Bài 32. Tích Descartes

`colors=["RED","BLUE"]`, `sizes=["S","M"]`.

**Lời giải:** `["RED-S","RED-M","BLUE-S","BLUE-M"]`; số phần tử bằng `2 × 2 = 4`.

### Bài 33. Tổ hợp quá nhiều

Ba danh sách có 1000 lựa chọn mỗi danh sách.

**Lời giải:** Có thể tạo \(1000^3=1\,000\,000\,000\) tổ hợp. `collect(toList())` tiêu thụ tài nguyên lớn; cần giới hạn, lọc hoặc thuật toán khác.

### Bài 34. `flatMap` có đọc file ngay khi dựng pipeline không?

**Lời giải:** Không mặc định. Intermediate operation là lazy, nên mở/đọc file có thể xảy ra khi terminal chạy. Phải quản lý tài nguyên.

### Bài 35. Stream có tái sử dụng được không?

Một Stream đã chạy `count()`, có thể `collect()` trên chính đối tượng đó?

**Lời giải:** Không nên và có thể ném `IllegalStateException`. Dùng nguồn List để tạo stream mới.

### Bài 36. `parallelStream().forEach(output::add)` với `ArrayList`

**Lời giải:** Có race/mất dữ liệu/đảo thứ tự, vì `ArrayList` không thread-safe và `forEach` không bảo đảm encounter order. Dùng collector hoặc giữ tuần tự.

### Bài 37. Luật đơn vị trái

Với `pure(a)=[a]` và `f(n)=[n,n+10]`, tính `flatMap([2],f)`.

**Lời giải:** `[2,12]`, bằng `f(2)`.

### Bài 38. Luật đơn vị phải

`flatMap([1,2,3], n -> [n])` cho gì?

**Lời giải:** `[1,2,3]`, giữ thứ tự và giá trị.

### Bài 39. Tính kết hợp

Với `xs=[1,2]`, `f(n)=[n,n+10]`, `g(n)=[2n]`, hai cách nhóm có cùng kết quả gì?

**Lời giải:** `[2,22,4,24]` nếu các callback thuần và nguồn ổn định.

### Bài 40. Khi nào nên giữ vòng `for`?

Một giao dịch phải ghi audit từng dòng theo thứ tự, dừng ở lỗi đầu và đóng resource tương ứng.

**Lời giải:** Vòng điều phối imperative với pure helper có thể giữ lifecycle và thứ tự hiệu ứng rõ hơn pipeline lazy. Không áp dụng `flatMap` bằng mọi giá; bảo toàn contract là ưu tiên.

## 35. Ma trận kiểm thử chấp nhận

Với chương trình `FlattenFlatMapDemo` và dữ liệu được mô tả ở mục 29, nên đối chiếu các trường hợp sau:

| ID | Loại | Input hoặc tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| T01 | List | `[[1,2],[],[3],[4,5]]` | `[1,2,3,4,5]` |
| T02 | List | `[]` | `[]` |
| T03 | List | `[[],[]]` | `[]` |
| T04 | List | `[[1],[1]]` | `[1,1]` |
| T05 | List | `flatMap(n->[n,-n])` trên `[1,2,3]` | `[1,-1,2,-2,3,-3]` |
| T06 | Depth | `List<List<List<Integer>>>` | 1 lần còn 2 lớp, 2 lần còn 1 lớp |
| T07 | Input | Danh sách con null | Reject hoặc policy xử lý rõ |
| T08 | Input | Phần tử null trong một List | Không tự biến mất |
| T09 | Order | 3 khách hàng | Giữ cả khách không có order |
| T10 | Order | 4 đơn gồm 1 đơn CANCELLED | `allOrders` có 4 |
| T11 | Order | Chỉ đếm ACTIVE | Có 3 đơn |
| T12 | Order | Flatten line của mọi đơn | Có 5 dòng gồm CANCELLED |
| T13 | Order | Chỉ lấy line của ACTIVE | Có 4 dòng |
| T14 | Order | `O-201` ACTIVE nhưng rỗng | Không sinh `LineRef` |
| T15 | Order | `O-102` CANCELLED | Không xuất hiện trong `activeRefs` |
| T16 | Order | 2 dòng SKU `PEN` ở 2 đơn | Giữ cả hai |
| T17 | Provenance | `activeRefs` | Giữ đúng C-1/O-101, C-2/O-202 |
| T18 | Order | Tổng số lượng ACTIVE | 8 |
| T19 | Order | Tổng tiền ACTIVE | 4400 cent |
| T20 | Order | Sửa List truyền vào `Order` | Không đổi lines của Order |
| T21 | Grouping | `byOrder(activeRefs)` | Hai khóa O-101, O-202 |
| T22 | Grouping | Đơn rỗng O-201 | Không tự khôi phục từ refs |
| T23 | Optional | `Some("A"),None,Some("B")` | `["A","B"]` khi flatten |
| T24 | Optional | `Optional.of(" 7 ").map(parse)` | `Optional<Optional<Integer>>` |
| T25 | Optional | `Optional.of(" 7 ").flatMap(parse)` | `Optional.of(7)` |
| T26 | Optional | `"bad"` hoặc `"0"` | `Optional.empty()` |
| T27 | Optional | Mã ưu đãi ACTIVE | `["VIP10","FREESHIP"]` |
| T28 | Cartesian | 2 màu × 2 size | 4 biến thể có thứ tự |
| T29 | Monad law | Left identity | `flatMap([a],f) = f(a)` theo giá trị |
| T30 | Monad law | Right identity | `flatMap(xs,pure) = xs` theo giá trị |
| T31 | Monad law | Associativity | Hai cách nhóm tạo cùng List |
| T32 | Error | `flatMapList` mapper trả null List | `NullPointerException` theo policy helper |
| T33 | Error | Tổng dòng vượt `long` | `ArithmeticException` |
| T34 | Stream | Dùng lại stream đã chạy terminal | Không được dựa vào việc reuse |
| T35 | Stream | Pipeline có `findFirst` | Không cần materialize mọi kết quả |
| T36 | Resource | `Files.lines` trong mapper | Quản lý close và lỗi terminal rõ |
| T37 | Concurrent | Shared mutable ArrayList trong parallel `forEach` | Không được dùng như collector |
| T38 | Property | Flatten có nhóm rỗng | Độ dài bằng tổng độ dài các nhóm |
| T39 | Property | Hai nhóm cùng có giá trị | Duplicate được giữ |
| T40 | Behavior | Đổi vòng loop có audit sang Stream | So thứ tự và số lần audit, không chỉ output |

T01–T06 và một phần T09–T33 được chương trình demo kiểm tra trực tiếp. T07–T08, T34–T40 là những **kiểm thử bổ sung hoặc kiểm tra thực hành**, không được tuyên bố đã chạy trong demo. Điều này tách **kịch bản cần có** khỏi **assertion đã hiện diện**.

### Property test về kích thước

Cho generator tạo `List<List<Integer>>` bất kỳ hữu hạn, không null:

```java
int expectedLength = nested.stream()
    .mapToInt(List::size)
    .sum();

int actualLength = flatten(nested).size();

if (expectedLength != actualLength) {
    throw new AssertionError("flatten changed element count");
}
```

Snippet này giả định `flatten` được định nghĩa như trong `FlattenFlatMapDemo`. Với tập dữ liệu thực có số phần tử rất lớn, dùng `long` cho tổng để tránh overflow `int`; đây là đoạn test nhỏ, không phải công thức đếm production không giới hạn.

### Property test về bảo toàn thứ tự

Với `nested = [a,b,c]`, xây expected bằng **vòng lặp nối từng nhóm**:

```java
List<Integer> expected = new ArrayList<>();

for (List<Integer> group : nested) {
    expected.addAll(group);
}

List<Integer> actual = flatten(nested);

if (!expected.equals(actual)) {
    throw new AssertionError("wrong flatten order");
}
```

Phép so sánh `List.equals` kiểm tra **cả nội dung và thứ tự**, không chỉ count. Để test không circular, dùng cách xây expected **khác đường thuật toán** đang kiểm tra, tránh dùng lại chính `flatMap` để tạo expected.

### Test không mất dữ liệu nguồn

Với dữ liệu bất biến lồng, ta có thể so nội dung trước/sau phép flatten. Với dữ liệu mutable, cần kiểm tra sâu và tách khỏi alias; không được mặc định `Collections.unmodifiableList` là deep immutable.

### Nếu test thất bại

1. Ghi input, seed và phiên bản Java.
2. Thu nhỏ phản ví dụ.
3. Xác định sai ở cấp `Customer`, `Order` hay `Line`.
4. Kiểm tra `filter` ở trước hay sau `flatMap`.
5. Kiểm tra phần tử trùng, nhóm rỗng và thứ tự.
6. Kiểm tra null policy và vị trí lỗi.
7. Xác minh có callback gây side effect hoặc source bị mutate không.
8. Sửa một thay đổi và bổ sung regression test.

## 36. Anti-pattern và checklist trước khi đưa `flatMap` vào hệ thống

### Những anti-pattern đáng lưu ý

| Anti-pattern | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| `map` trả `List` nhưng caller cần các phần tử con | Kết quả còn lồng | Dùng `flatMap` với đúng mapper |
| Dùng `flatMap` để thay mọi `map` | Mất ý định một-tới-một | Chọn operator theo cardinality |
| Flatten dữ liệu có khóa cha rồi bỏ khóa | Mất provenance | Map sang `LineRef` trước |
| Dùng `distinct` trong quá trình flatten mà không có policy | Mất duplicate hợp lệ | Giữ trùng, xử lý riêng khi cần |
| Tự đổi order thành HashSet | Mất encounter order | Chọn cấu trúc phù hợp |
| Bỏ `Optional.empty` khi cần báo lỗi | Mất trace lỗi/vị trí | `Result` hoặc metadata |
| `null` được hiểu tùy tiện là nhóm rỗng | Che lỗi dữ liệu | Validate boundary |
| Cố flatten mọi cấp bằng một `flatMap` | Kiểu vẫn lồng | Xem độ sâu và kiểu |
| Dùng recursion trên input cực sâu không giới hạn | Stack overflow | Giới hạn/explicit stack |
| Xây tích Descartes rồi collect không giới hạn | Bùng nổ số kết quả | Ước lượng, phân trang, giới hạn |
| Dùng `peek` cho audit bắt buộc | Lazy/short-circuit đổi số lần gọi | Shell điều phối |
| `parallel().forEach(sharedList::add)` | Race và thứ tự không đảm bảo | Collector đúng contract |
| Dùng Stream đã tiêu thụ | Lỗi lifecycle | Tạo pipeline mới |
| Trả Stream gắn file sau khi đóng file | Resource use-after-close | Ownership rõ |
| Không đóng Stream có nguồn tài nguyên | Rò rỉ tài nguyên | `try-with-resources` |
| Thay vòng `for` có I/O bằng một pipeline dài | Đổi timing/lỗi/audit | Differential tests |
| `collect(toList())` với dữ liệu vô hạn | Không kết thúc/không đủ RAM | Terminal/algorithm thích hợp |
| `flatMap` lồng quá sâu trong lambda khó đọc | Mất khả năng review | Tách function có tên hoặc giữ vòng lặp |
| Gộp từ `groupingBy` rồi tin là đã phục hồi data | Mất nhóm rỗng/metadata | Giữ group keys riêng |
| Benchmark chỉ trên 5 phần tử | Không đại diện tải thực | Đo CPU, GC, heap, latency |

### Checklist chi tiết

1. **Nguồn và kết quả có kiểu gì** trước/sau mỗi stage?
2. Mapper có trả **đúng kiểu ngữ cảnh** mà `flatMap` yêu cầu không?
3. Phép biến đổi là **0/1/n** hay thật ra chỉ **1/1**?
4. Có đang làm phẳng đúng **một tầng** theo ý định không?
5. Nếu dữ liệu sâu tùy ý, có mô hình đệ quy và giới hạn độ sâu không?
6. Có cần biết phần tử đến từ **nhóm cha nào** không?
7. Có gắn ID/metadata trước khi rời scope của parent không?
8. Có cần giữ thông tin **nhóm rỗng** không?
9. Có giữ duplicate khi nhiều nguồn cùng có giá trị không?
10. Thứ tự nhóm và phần tử có thuộc contract không?
11. Nguồn `List`, `Set`, `Map`, DB cursor có order như thế nào?
12. Có phép `sorted`/`distinct` bổ sung đổi semantics không?
13. `filter` đang ở cấp parent hay child?
14. `filter` có vô tình loại mọi dòng của một parent không?
15. Có kiểm tra null **group** và null **element** riêng không?
16. Callback trả `null` có được xử lý nhất quán theo API cụ thể không?
17. `Optional.flatMap` và `Stream.flatMap` có bị nhầm chính sách null không?
18. Có dùng `Optional.stream()` trên JDK 8 sai phiên bản không?
19. `Optional.empty` có thực sự được phép bỏ qua không?
20. Khi parse thất bại, có cần giữ **lý do và vị trí lỗi** không?
21. Có phân biệt `List<Option<T>>` và `Option<List<T>>` không?
22. Kết quả `flatten` có thể chứa bao nhiêu phần tử?
23. Nếu mapper tạo tổ hợp, có ước lượng **tích số lựa chọn** không?
24. Có nhu cầu streaming thay vì `collect(toList())` không?
25. Có giới hạn RAM/peak heap của terminal không?
26. Có bao nhiêu Stream con, allocation và boxing không cần thiết?
27. Có phụ thuộc vào một Stream bị tiêu thụ nhiều lần không?
28. Có biết thời điểm thực thi callback do tính **lazy** không?
29. Có side effect nằm trong `map`/`flatMap`/`peek` không?
30. Nếu có I/O, ai sở hữu **kết nối, file, transaction và close**?
31. Có dùng `try-with-resources` cho Stream gắn file không?
32. Cancellation/short-circuit có làm mất audit bắt buộc không?
33. `parallel()` có làm callback tranh chấp mutable state không?
34. Collector có giữ encounter order và dữ liệu trùng không?
35. Có kiểm tra `reduce`/`sum` và overflow policy khi cộng tổng không?
36. Có test các nhóm rỗng, một phần tử, nhiều phần tử và trùng không?
37. Có test kết quả có **đúng khóa cha** theo từng phần tử không?
38. Có đối chiếu với vòng lặp nguồn đáng tin trong migration không?
39. Có property tests cho số lượng, thứ tự và ba luật `flatMap` không?
40. Một vòng `for`/helper có tên có dễ đọc hơn pipeline hiện tại không?

## 37. Tổng kết: làm phẳng đúng tầng, giữ đúng thông tin

Hình dung cơ bản:

```text
flatten : List<List<A>> -> List<A>

map     : List<A> × (A -> B) -> List<B>

flatMap : List<A> × (A -> List<B>) -> List<B>
```

Trong Java 8 với Stream:

```java
List<Integer> result = groups.stream()
    .flatMap(List::stream)
    .collect(Collectors.toList());
```

và:

```java
List<String> lineIds = customers.stream()
    .flatMap(customer -> customer.orders.stream()
        .flatMap(order -> order.lines.stream()
            .map(line -> customer.id
                + "/" + order.id
                + "/" + line.sku)))
    .collect(Collectors.toList());
```

`map` là một-tới-một. `flatMap` cho phép một phần tử nguồn tạo **0, 1 hoặc nhiều phần tử**, rồi ghép những ngữ cảnh được tạo ra. Vì vậy, nó rất phù hợp với dữ liệu lồng và là một phần quan trọng trong mô hình Functor/Monad cùng với `Optional.flatMap`, `Result.flatMap` và những phép hợp thành khác.

**Nhưng flatten không phải phép “làm mọi thứ phẳng” vô hại.** Nó bỏ một lớp phân nhóm. Nhóm rỗng có thể biến mất khỏi output, parent key có thể mất, thứ tự và duplicate phải được quản lý rõ, còn optional absence/lỗi có thể bị bỏ không để lại dấu vết. Trước khi dùng, hãy viết rõ **kiểu kết quả, phạm vi flatten, chính sách giữ ngữ cảnh, thứ tự và lỗi**.

**Trong Java, ngữ nghĩa thực thi cũng quan trọng.** Stream lười, thường chỉ dùng một lần và không tự làm callback thuần. Khi có resource, I/O, parallelism hoặc dữ liệu rất lớn, cần ownership, bộ nhớ và retry policy tường minh. Nếu một vòng lặp làm ranh giới hiệu ứng dễ hiểu hơn, nó có thể là lựa chọn thiết kế tốt.

**Kết luận:** `flatMap` là công cụ hợp thành mạnh khi đúng bài toán **một nguồn mở ra nhiều giá trị**. Hãy kết hợp nó với dữ liệu bất biến, kiểu trả rõ ràng, phép lọc đúng cấp, metadata nguồn khi cần và kiểm thử bằng kết quả quan sát. Mục tiêu là **biến đổi tập hợp có ý nghĩa, có thể suy luận và không làm mất thông tin mà nghiệp vụ còn cần**.
