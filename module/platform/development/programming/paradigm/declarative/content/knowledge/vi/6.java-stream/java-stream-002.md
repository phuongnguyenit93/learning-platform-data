# Nguồn dữ liệu, thao tác trung gian và thao tác kết thúc

Java Stream biểu diễn một phép xử lý dữ liệu dưới dạng pipeline: lấy dữ liệu từ một nguồn, áp dụng không hoặc nhiều thao tác trung gian, rồi dùng một thao tác kết thúc để tạo kết quả hoặc thực hiện tác động cần thiết. Cách tổ chức này phù hợp với tư duy khai báo vì người viết mô tả chuỗi biến đổi cần có, còn thư viện Stream điều phối việc duyệt và kết hợp các phép toán.

Một pipeline thường có hình dạng:

```text
Nguồn dữ liệu
     |
     v
Các thao tác trung gian
filter -> map -> distinct -> sorted -> ...
     |
     v
Thao tác kết thúc
collect / toList / reduce / count / findFirst / ...
     |
     v
Kết quả hoặc tác động
```

Ba thành phần này có vai trò khác nhau. Nguồn xác định dữ liệu đầu vào và một số đặc tính như thứ tự gặp. Thao tác trung gian mô tả cách lọc hoặc biến đổi dữ liệu và thường trả về một Stream mới. Thao tác kết thúc kích hoạt pipeline và xác định cách tiêu thụ kết quả.

## 1. Nguồn dữ liệu: pipeline bắt đầu từ đâu?

Nguồn dữ liệu (*source*) cung cấp các phần tử cho Stream. Nguồn có thể là một Collection, mảng, hàm sinh phần tử, dải số nguyên, luồng I/O hoặc một nguồn tùy chỉnh thông qua `Spliterator`.

### 1.1. Tạo Stream từ Collection

Đây là cách phổ biến khi dữ liệu đã nằm trong một danh sách hoặc tập hợp:

```java
List<String> names = List.of("An", "Bình", "Chi");

Stream<String> stream = names.stream();
```

`stream()` tạo một Stream tuần tự từ Collection. Nếu Collection có thứ tự gặp, như `List`, Stream thường giữ thứ tự phần tử đó. Với một nguồn không có thứ tự như `HashSet`, không nên giả định thứ tự duyệt cụ thể.

Có thể tạo Stream song song từ Collection:

```java
Stream<String> parallel = names.parallelStream();
```

Lựa chọn tuần tự hay song song là một đặc tính thực thi của pipeline. Nó không tự thay đổi mục tiêu nghiệp vụ, nhưng có thể ảnh hưởng thứ tự xử lý, chi phí điều phối và cách các tác vụ được phân chia.

### 1.2. Tạo Stream từ mảng và các giá trị có sẵn

```java
String[] tags = {"java", "sql", "stream"};
Stream<String> tagStream = Arrays.stream(tags);

Stream<Integer> values = Stream.of(10, 20, 30);
```

Các phần tử được cung cấp sẵn và Stream lần lượt đưa chúng vào pipeline. Với mảng, thứ tự gặp theo chỉ số của mảng.

### 1.3. Nguồn số nguyên và số thực chuyên biệt

Java có các kiểu Stream chuyên biệt cho kiểu nguyên thủy:

```java
IntStream.range(1, 5);       // 1, 2, 3, 4
IntStream.rangeClosed(1, 5); // 1, 2, 3, 4, 5
LongStream.of(100L, 200L);
DoubleStream.of(1.5, 2.5);
```

`IntStream`, `LongStream` và `DoubleStream` cung cấp các phép toán phù hợp với kiểu nguyên thủy, chẳng hạn `sum`, `average`, `min` và `max`. Chúng giúp tránh một số thao tác boxing/unboxing khi xử lý số lượng lớn giá trị.

### 1.4. Nguồn được sinh theo yêu cầu

Stream có thể tạo phần tử bằng hàm sinh:

```java
Stream<Integer> generated = Stream.generate(() -> 7);
Stream<Integer> sequence = Stream.iterate(0, n -> n + 1);
```

Hai nguồn trên có thể sinh vô hạn phần tử. Chúng chỉ phù hợp với pipeline có cách giới hạn hoặc kết thúc ngắn mạch khi cần kết quả hữu hạn.

```java
List<Integer> firstFive = Stream.iterate(0, n -> n + 1)
    .limit(5)
    .toList();
```

`limit(5)` giới hạn pipeline còn năm phần tử đầu tiên. `toList()` tiêu thụ pipeline và tạo danh sách kết quả. `Stream.toList()` có từ Java 16; với phiên bản cũ hơn có thể dùng `collect(Collectors.toList())`.

### 1.5. Nguồn từ I/O và tài nguyên cần đóng

Một số API trả về Stream gắn với tài nguyên bên ngoài. Ví dụ `Files.lines` đọc nội dung tệp theo từng dòng:

```java
try (Stream<String> lines = Files.lines(Path.of("orders.txt"))) {
    long count = lines
        .filter(line -> !line.isBlank())
        .count();
}
```

Stream từ `Files.lines` cần được đóng để giải phóng tài nguyên tệp. Dùng `try-with-resources` giúp bảo đảm `close()` được gọi kể cả khi xử lý phát sinh lỗi. Một thao tác kết thúc như `count()` không tự động đóng mọi Stream; trách nhiệm đóng thuộc về API và người sử dụng Stream có quản lý tài nguyên.

### 1.6. Đặc tính của nguồn ảnh hưởng đến kết quả

Khi chọn nguồn, hãy quan tâm đến các đặc tính sau:

- **Có thứ tự hay không:** nguồn có encounter order ổn định không?
- **Hữu hạn hay vô hạn:** pipeline có thể tiêu thụ hết nguồn không?
- **Có thể thay đổi hay không:** dữ liệu có bị sửa trong lúc Stream đang xử lý không?
- **Có thể chia nhỏ hay không:** nguồn hỗ trợ phân tách hiệu quả cho xử lý song song không?
- **Có quản lý tài nguyên hay không:** Stream có cần đóng sau khi dùng không?

Những đặc tính này là một phần ngữ cảnh của pipeline. Cùng một chuỗi thao tác có thể có hành vi quan sát khác nhau nếu nguồn thay đổi hoặc không cung cấp cùng bảo đảm.

## 2. Thao tác trung gian: mô tả cách biến đổi dữ liệu

Thao tác trung gian (*intermediate operation*) nhận một Stream và trả về một Stream khác. Nó có thể lọc phần tử, biến đổi giá trị, giới hạn số phần tử, loại trùng hoặc thay đổi thứ tự.

Điểm quan trọng là các thao tác trung gian thường được đánh giá lười (*lazy*). Khi gọi `filter()` hoặc `map()`, chương trình chủ yếu xây dựng pipeline; việc duyệt nguồn thường chỉ bắt đầu khi có thao tác kết thúc.

### 2.1. filter: giữ phần tử thỏa điều kiện

`filter` nhận một predicate, tức hàm trả về `true` hoặc `false` cho mỗi phần tử:

```java
List<Order> paidOrders = orders.stream()
    .filter(Order::isPaid)
    .toList();
```

Pipeline giữ lại các đơn hàng có `isPaid()` trả về `true`. Điều kiện nghiệp vụ được biểu đạt trực tiếp bằng predicate, còn thư viện đảm nhiệm việc áp dụng predicate cho các phần tử của nguồn.

### 2.2. map: biến đổi mỗi phần tử

`map` ánh xạ một phần tử đầu vào thành một giá trị đầu ra:

```java
List<String> customerNames = orders.stream()
    .map(Order::customerName)
    .toList();
```

Mỗi `Order` được chuyển thành tên khách hàng. Số phần tử thường được giữ nguyên qua `map`, dù giá trị và kiểu phần tử có thể thay đổi.

### 2.3. flatMap: biến mỗi phần tử thành nhiều phần tử

Khi một đối tượng chứa một tập con phần tử, `flatMap` giúp chuyển các Stream con thành một Stream phẳng:

```java
List<String> allItems = orders.stream()
    .flatMap(order -> order.items().stream())
    .map(Item::name)
    .toList();
```

Mỗi đơn hàng cung cấp một Stream các mặt hàng. `flatMap` nối các Stream con thành một dòng phần tử chung, sau đó `map` lấy tên từng mặt hàng. Đây là cách biểu đạt việc mở rộng một phần tử thành không, một hoặc nhiều phần tử.

### 2.4. distinct: loại phần tử trùng

```java
List<String> uniqueNames = orders.stream()
    .map(Order::customerName)
    .distinct()
    .toList();
```

`distinct()` giữ các giá trị phân biệt theo quy tắc `equals()` và `hashCode()` của phần tử. Với Stream có thứ tự, phần tử xuất hiện đầu tiên trong encounter order được giữ lại. Với đối tượng tùy chỉnh, cần cài đặt quy tắc bằng nhau phù hợp với khái niệm “trùng” của nghiệp vụ.

### 2.5. sorted: sắp xếp phần tử

```java
List<Order> byAmount = orders.stream()
    .sorted(Comparator.comparing(Order::amount))
    .toList();
```

`sorted()` không tham số dùng thứ tự tự nhiên nếu kiểu phần tử hỗ trợ `Comparable`. Có thể truyền `Comparator` để nêu tiêu chí sắp xếp. Với nhiều tiêu chí:

```java
List<Order> sortedOrders = orders.stream()
    .sorted(Comparator.comparing(Order::amount)
        .thenComparing(Order::createdAt))
    .toList();
```

`sorted` là thao tác trung gian có trạng thái (*stateful*): thường cần thu thập đủ phần tử đầu vào trước khi có thể phát ra thứ tự hoàn chỉnh. Vì thế, nó có thể cần nhiều bộ nhớ và không thể hoàn tất trên một nguồn vô hạn không được giới hạn.

### 2.6. limit và skip: giới hạn hoặc bỏ qua phần đầu

```java
List<Order> page = orders.stream()
    .skip(20)
    .limit(10)
    .toList();
```

Pipeline bỏ qua 20 phần tử đầu tiên rồi lấy tối đa 10 phần tử tiếp theo theo encounter order. Nếu nguồn không có thứ tự, không nên coi đây là phân trang ổn định.

### 2.7. peek: quan sát phần tử trong pipeline

`peek` thường được dùng để quan sát hoặc ghi log trong lúc phần tử đi qua pipeline:

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .peek(user -> logger.debug("Active user: {}", user.id()))
    .map(User::name)
    .toList();
```

Không nên dùng `peek` để chứa logic nghiệp vụ quan trọng hoặc tác dụng phụ mà chương trình phụ thuộc vào. Tối ưu hóa của Stream có thể bỏ qua một số giai đoạn hoặc lời gọi behavioral parameter nếu việc đó không ảnh hưởng đến kết quả theo hợp đồng. Hãy dùng thao tác kết thúc phù hợp khi cần thực hiện tác động có chủ đích.

## 3. Thao tác trung gian không trạng thái và có trạng thái

Các thao tác trung gian thường được chia thành hai nhóm để hiểu chi phí và cách xử lý.

### 3.1. Stateless operations

Thao tác không trạng thái xử lý mỗi phần tử mà không cần ghi nhớ các phần tử trước đó. Ví dụ điển hình là `filter` và `map`.

```java
List<Integer> squared = values.stream()
    .filter(value -> value > 0)
    .map(value -> value * value)
    .toList();
```

Mỗi giá trị có thể được kiểm tra và biến đổi độc lập. Đặc tính này thường thuận lợi cho xử lý song song và giảm nhu cầu lưu trạng thái trung gian.

### 3.2. Stateful operations

Thao tác có trạng thái cần quan sát hoặc ghi nhớ dữ liệu giữa các phần tử. Ví dụ gồm `distinct`, `sorted`, `skip` và một số phép toán khác tùy ngữ cảnh.

`distinct` cần biết giá trị nào đã xuất hiện; `sorted` cần xác định thứ tự tương đối của các phần tử. Các thao tác này có thể cần bộ nhớ bổ sung và làm giảm khả năng xử lý từng phần tử ngay khi nhận được.

Khi pipeline có nhiều thao tác có trạng thái, hãy xem xét kích thước dữ liệu, khả năng dùng bộ nhớ và việc nguồn có hữu hạn hay không. Một pipeline ngắn về mặt cú pháp vẫn có thể cần xử lý lượng dữ liệu lớn trước khi tạo kết quả.

## 4. Thao tác kết thúc: kích hoạt pipeline và tiêu thụ kết quả

Thao tác kết thúc (*terminal operation*) là bước tiêu thụ Stream. Sau khi thao tác kết thúc được thực hiện, Stream được xem là đã dùng; không nên tiếp tục sử dụng lại cùng đối tượng Stream cho một pipeline khác.

Thao tác kết thúc có thể trả về một giá trị, một cấu trúc dữ liệu, một `Optional`, hoặc thực hiện tác động như duyệt từng phần tử.

### 4.1. collect và toList: thu kết quả thành cấu trúc dữ liệu

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .collect(Collectors.toList());
```

`collect` dùng một `Collector` để tích lũy phần tử thành kết quả, chẳng hạn danh sách, tập hợp hoặc bản đồ.

Với Java 16 trở lên, có thể viết:

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .toList();
```

Danh sách do `Stream.toList()` trả về không sửa đổi được (*unmodifiable*). Nếu cần danh sách có thể thêm hoặc xóa phần tử, có thể dùng `collect(Collectors.toCollection(ArrayList::new))`.

### 4.2. count, min, max và các phép tổng hợp

```java
long paidCount = orders.stream()
    .filter(Order::isPaid)
    .count();

Optional<BigDecimal> highestAmount = orders.stream()
    .map(Order::amount)
    .max(BigDecimal::compareTo);
```

`count()` trả về số phần tử. `min()` và `max()` trả về `Optional` vì Stream có thể rỗng. Cách dùng `Optional` giúp thể hiện rõ khả năng không có giá trị thay vì giả định luôn tồn tại phần tử.

Với `IntStream`, `LongStream` hoặc `DoubleStream`, các phép tổng hợp chuyên biệt như `sum()` và `average()` có sẵn:

```java
IntSummaryStatistics stats = values.stream()
    .mapToInt(Integer::intValue)
    .summaryStatistics();
```

### 4.3. reduce: kết hợp các phần tử thành một giá trị

`reduce` kết hợp nhiều phần tử theo một phép toán để tạo một kết quả tổng hợp:

```java
int total = values.stream()
    .reduce(0, Integer::sum);
```

Giá trị `0` là identity của phép cộng: kết hợp với một số bất kỳ vẫn cho chính số đó. Phép kết hợp nên có tính kết hợp (*associative*) để kết quả đúng khi engine chia nhỏ và kết hợp các phần dữ liệu, đặc biệt trong xử lý song song.

Với phép tổng hợp mutable như gom phần tử vào `ArrayList`, nên dùng `collect` thay vì dùng `reduce` để sửa một đối tượng tích lũy dùng chung. `collect` được thiết kế cho việc tạo và kết hợp các container kết quả.

### 4.4. anyMatch, allMatch và noneMatch

Các thao tác này kiểm tra predicate trên các phần tử và có thể kết thúc sớm khi đã đủ thông tin:

```java
boolean hasOverdue = invoices.stream()
    .anyMatch(Invoice::isOverdue);

boolean allValid = invoices.stream()
    .allMatch(Invoice::isValid);

boolean noneBlocked = invoices.stream()
    .noneMatch(Invoice::isBlocked);
```

`anyMatch` trả `true` khi tìm được phần tử phù hợp; `allMatch` trả `false` khi tìm được phần tử không phù hợp; `noneMatch` trả `false` khi tìm được phần tử phù hợp. Các phép toán có thể dừng trước khi duyệt hết nguồn.

Với Stream rỗng, `anyMatch` trả `false`, còn `allMatch` và `noneMatch` trả `true`. Đây là ngữ nghĩa logic của các phép lượng từ trên tập rỗng và có thể gây bất ngờ nếu người viết không xét trường hợp nguồn rỗng.

### 4.5. findFirst và findAny

```java
Optional<User> firstAdmin = users.stream()
    .filter(User::isAdmin)
    .findFirst();
```

`findFirst()` tìm phần tử đầu tiên theo encounter order nếu nguồn có thứ tự. `findAny()` cho phép trả về bất kỳ phần tử phù hợp nào và hữu ích khi thứ tự không quan trọng, nhất là trong xử lý song song.

Hai thao tác trả về `Optional` vì có thể không có phần tử phù hợp. Không nên gọi `get()` mà không kiểm tra trạng thái hiện diện của Optional.

### 4.6. forEach và forEachOrdered

```java
users.stream()
    .filter(User::isActive)
    .forEach(user -> sendReminder(user));
```

`forEach` thực hiện hành động với từng phần tử. Trong pipeline song song, thứ tự gọi hành động không được bảo đảm theo encounter order. Nếu cần hành động theo thứ tự gặp, có thể dùng `forEachOrdered`, nhưng việc giữ thứ tự có thể hạn chế lợi ích song song.

Các thao tác này có tác dụng phụ rõ ràng. Cần bảo đảm hành động an toàn khi được gọi nhiều lần, xử lý lỗi phù hợp và không phụ thuộc vào thứ tự nếu API không cam kết thứ tự đó.

## 5. Tính lười: khi nào pipeline thực sự chạy?

Các thao tác trung gian thường lười. Chúng mô tả cách xử lý nhưng chưa tiêu thụ dữ liệu. Chỉ khi có thao tác kết thúc, pipeline mới được thực thi.

```java
Stream<String> pipeline = names.stream()
    .filter(name -> {
        System.out.println("filter: " + name);
        return name.startsWith("A");
    })
    .map(name -> {
        System.out.println("map: " + name);
        return name.toUpperCase();
    });

System.out.println("Pipeline đã được tạo");
List<String> result = pipeline.toList();
```

Khi gọi `stream()`, `filter()` và `map()`, dữ liệu chưa nhất thiết được duyệt. Các thông báo trong lambda xuất hiện khi `toList()` kích hoạt pipeline.

Tính lười có một số hệ quả:

- Có thể xây dựng pipeline trước rồi chỉ thực thi khi cần kết quả.
- Engine có thể kết hợp nhiều phép toán trong một lần duyệt nguồn.
- Thao tác kết thúc ngắn mạch có thể dừng xử lý sớm.
- Nếu không có thao tác kết thúc, các phép toán trung gian có thể không được thực hiện.
- Không nên đặt tác dụng phụ quan trọng vào lambda trung gian và giả định nó chắc chắn chạy một số lần cụ thể.

## 6. Short-circuit: kết thúc sớm khi đã đủ kết quả

Một số thao tác có thể kết thúc mà không cần tiêu thụ toàn bộ nguồn. Chúng được gọi là thao tác ngắn mạch (*short-circuiting operations*).

Các thao tác thường gặp gồm:

- Trung gian: `limit` và `takeWhile` trong các phiên bản Java hỗ trợ.
- Kết thúc: `anyMatch`, `allMatch`, `noneMatch`, `findFirst` và `findAny`.

Ví dụ với nguồn có thể sinh vô hạn:

```java
Optional<Integer> firstEven = Stream.iterate(1, n -> n + 1)
    .filter(n -> n % 2 == 0)
    .findFirst();
```

Pipeline tìm thấy số chẵn đầu tiên sau hữu hạn phần tử, nên `findFirst()` có thể kết thúc dù nguồn về lý thuyết là vô hạn.

Ngược lại:

```java
Optional<Integer> noNegative = Stream.generate(() -> 1)
    .filter(n -> n < 0)
    .findFirst();
```

Nguồn liên tục tạo số `1`, predicate không bao giờ đúng, nên `findFirst()` không thể tìm được kết quả và pipeline tiếp tục tìm kiếm. Một thao tác ngắn mạch chỉ có thể kết thúc sớm khi điều kiện dừng thực sự đạt được.

Các thao tác cần tiêu thụ toàn bộ nguồn, như sắp xếp hoặc thu thập toàn bộ phần tử vào danh sách, không thể hoàn thành trên nguồn vô hạn không có giới hạn.

## 7. Một pipeline hoàn chỉnh từ yêu cầu nghiệp vụ

Giả sử cần lấy tên khách hàng duy nhất của các đơn đã thanh toán, sắp xếp theo thứ tự chữ cái:

```java
List<String> customerNames = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .filter(Objects::nonNull)
    .distinct()
    .sorted()
    .toList();
```

Có thể diễn giải pipeline như sau:

| Thành phần | Vai trò | Ý nghĩa |
| --- | --- | --- |
| `orders.stream()` | Nguồn | Lấy các đơn hàng từ danh sách. |
| `filter(Order::isPaid)` | Trung gian | Chỉ giữ đơn đã thanh toán. |
| `map(Order::customerName)` | Trung gian | Chuyển mỗi đơn thành tên khách hàng. |
| `filter(Objects::nonNull)` | Trung gian | Bỏ tên chưa có giá trị. |
| `distinct()` | Trung gian | Loại tên trùng theo `equals()`. |
| `sorted()` | Trung gian | Sắp xếp tên theo thứ tự tự nhiên. |
| `toList()` | Kết thúc | Tiêu thụ pipeline và tạo danh sách. |

Pipeline này làm rõ quy tắc biến đổi theo từng bước. Tuy nhiên, thứ tự sắp xếp chuỗi có thể phụ thuộc quy tắc so sánh tự nhiên của kiểu và không tương đương với mọi quy tắc ngôn ngữ tự nhiên. Nếu cần sắp xếp theo locale cụ thể, cần dùng `Collator` hoặc Comparator phù hợp với yêu cầu.

## 8. Quy tắc quan trọng khi xây dựng pipeline

### 8.1. Stream chỉ dùng một lần

Sau thao tác kết thúc, không nên dùng lại Stream cũ:

```java
Stream<String> stream = names.stream();
long count = stream.count();

// Không sử dụng lại stream cho pipeline thứ hai.
// stream.forEach(System.out::println);
```

Nếu cần thực hiện hai phép xử lý độc lập, hãy tạo Stream mới từ nguồn có thể cung cấp Stream mới, hoặc lưu kết quả trung gian vào cấu trúc dữ liệu phù hợp.

### 8.2. Behavioral parameter nên không trạng thái và không can thiệp nguồn

Các hàm truyền vào `filter`, `map`, `reduce` hoặc `forEach` được gọi là behavioral parameters. Để pipeline dễ suy luận, chúng nên:

- Không sửa đổi nguồn dữ liệu trong lúc pipeline đang chạy (*non-interference*).
- Tránh phụ thuộc vào trạng thái thay đổi giữa các lần gọi (*statelessness*).
- Không dựa vào thứ tự gọi hàm nếu pipeline không bảo đảm thứ tự.

Ví dụ không nên làm:

```java
List<Integer> results = new ArrayList<>();

values.parallelStream()
    .filter(value -> value > 0)
    .forEach(value -> results.add(value));
```

`ArrayList` không an toàn cho nhiều luồng cùng sửa đổi. Hơn nữa, thứ tự thêm phần tử không được bảo đảm. Nên dùng phép thu thập thích hợp:

```java
List<Integer> results = values.parallelStream()
    .filter(value -> value > 0)
    .toList();
```

Nếu cần danh sách có thể sửa đổi:

```java
List<Integer> results = values.parallelStream()
    .filter(value -> value > 0)
    .collect(Collectors.toCollection(ArrayList::new));
```

### 8.3. Chọn reduce hay collect đúng mục đích

`reduce` phù hợp để kết hợp giá trị theo một phép toán có tính kết hợp, chẳng hạn cộng số hoặc tìm giá trị lớn nhất. `collect` phù hợp để tích lũy phần tử vào cấu trúc dữ liệu mutable như List, Set hoặc Map.

Không nên dùng `reduce` với một `ArrayList` mutable rồi sửa danh sách trong accumulator. Việc chia nhỏ và kết hợp các phần xử lý song song có thể khiến cách dùng đó sai ngữ nghĩa hoặc không an toàn.

### 8.4. Tránh pipeline dài khó đọc

Một pipeline có thể ngắn nhưng biểu đạt nhiều quy tắc. Hãy đặt tên cho predicate hoặc hàm biến đổi khi chúng chứa logic nghiệp vụ phức tạp:

```java
Predicate<Order> eligibleForSettlement = order ->
    order.isPaid() && !order.isRefunded() && order.amount().signum() > 0;

List<Order> eligibleOrders = orders.stream()
    .filter(eligibleForSettlement)
    .toList();
```

Tên có ý nghĩa giúp đặc tả dễ đọc, kiểm thử và tái sử dụng.

## 9. Kiểm thử nguồn và pipeline

Kiểm thử Stream nên xác nhận cả ý nghĩa phép biến đổi lẫn đặc tính của nguồn.

### 9.1. Kiểm thử các trường hợp đầu vào

- Nguồn rỗng: `count`, `findFirst`, `allMatch` và `anyMatch` có kết quả như mong đợi không?
- Có phần tử trùng: `distinct` có dùng đúng quy tắc bằng nhau không?
- Có giá trị `null`: pipeline có xử lý rõ ràng hay phát sinh `NullPointerException`?
- Không có phần tử phù hợp: `Optional` và các phép match có kết quả đúng không?
- Nguồn lớn: thao tác `sorted`, `distinct` hoặc `collect` có chi phí phù hợp không?
- Nguồn vô hạn: pipeline có giới hạn hoặc thao tác kết thúc ngắn mạch đạt được không?

### 9.2. Kiểm thử thứ tự

Nếu kết quả phải theo thứ tự nguồn, dùng nguồn có encounter order và kiểm tra thao tác không làm mất thứ tự. Với xử lý song song, phân biệt thứ tự xử lý với thứ tự kết quả được API bảo đảm. `forEachOrdered` có thể cần thiết cho tác động theo thứ tự, còn `findAny` không phù hợp nếu nghiệp vụ yêu cầu phần tử đầu tiên.

### 9.3. Kiểm thử tác dụng phụ

Kiểm tra lambda có thay đổi trạng thái dùng chung, ghi tệp, gửi thông báo hoặc gọi dịch vụ bên ngoài không. Nếu có, cần xác định thứ tự, số lần gọi, hành vi khi lỗi và khả năng chạy song song. Không dựa vào side effect bên trong một phép toán trung gian để xác nhận pipeline đã duyệt đủ phần tử.

### 9.4. Đo hiệu năng bằng dữ liệu thực tế

Pipeline khai báo không tự động nhanh hơn vòng lặp. Đánh giá hiệu năng cần đo trên dữ liệu đại diện, xét chi phí boxing, thao tác có trạng thái, cấp phát đối tượng, khả năng chia nguồn và chi phí điều phối song song. Dùng parallel stream chỉ khi công việc đủ lớn, có thể chia nhỏ hiệu quả và các phép toán an toàn với cách thực thi đó.

## 10. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Gọi `filter` hoặc `map` là dữ liệu chạy ngay. | Thao tác trung gian thường chỉ xây dựng pipeline; thao tác kết thúc mới kích hoạt việc tiêu thụ. |
| Mọi Stream đều có thứ tự. | Encounter order phụ thuộc nguồn và các thao tác của pipeline. |
| `distinct` so sánh theo một trường nghiệp vụ bất kỳ. | Nó dùng quy tắc `equals()`/`hashCode()` của phần tử. |
| `forEach` luôn giữ thứ tự danh sách. | Trong xử lý song song, thứ tự gọi hành động không được bảo đảm; dùng `forEachOrdered` khi cần. |
| Stream có thể dùng lại sau `count()` hoặc `toList()`. | Stream là đối tượng dùng một lần; cần tạo pipeline mới cho lần xử lý khác. |
| Terminal operation tự đóng mọi Stream. | Stream gắn với tài nguyên như `Files.lines` cần được đóng theo hợp đồng, thường bằng try-with-resources. |
| Dùng `parallelStream()` luôn nhanh hơn. | Chi phí chia việc, kết hợp và đồng bộ có thể lớn hơn lợi ích song song. |
| Có thể dùng `peek` để thực hiện nghiệp vụ. | Không nên dựa vào side effect trong thao tác trung gian; dùng thao tác kết thúc có chủ đích. |
| Nguồn vô hạn luôn không thể xử lý. | Có thể xử lý nếu pipeline giới hạn nguồn hoặc tìm được kết quả qua thao tác ngắn mạch. |

## 11. Quy trình đọc một pipeline Java Stream

Khi gặp một biểu thức Stream, hãy lần lượt trả lời:

1. **Nguồn là gì?** Collection, mảng, generator, I/O hay nguồn tùy chỉnh?
2. **Nguồn có đặc tính nào?** Có thứ tự, hữu hạn, ổn định và có thể chia nhỏ không?
3. **Các thao tác trung gian làm gì?** Lọc, ánh xạ, mở rộng, loại trùng, sắp xếp hay giới hạn?
4. **Có thao tác có trạng thái không?** Pipeline có cần lưu phần tử hoặc đợi đủ dữ liệu không?
5. **Thao tác kết thúc là gì?** Thu thập, tổng hợp, tìm kiếm, kiểm tra hay thực hiện tác động?
6. **Có thể kết thúc sớm không?** Điều kiện ngắn mạch có đạt được trên nguồn đang dùng không?
7. **Thứ tự và tác dụng phụ được bảo đảm ra sao?** Có phụ thuộc vào parallelism hoặc trạng thái dùng chung không?
8. **Có cần đóng tài nguyên không?** Nguồn có gắn với tệp, kết nối hoặc tài nguyên bên ngoài không?

## Kết luận

Java Stream tổ chức việc xử lý thành ba phần: nguồn cung cấp dữ liệu, thao tác trung gian mô tả phép biến đổi và thao tác kết thúc kích hoạt pipeline để tạo kết quả hoặc thực hiện tác động. Tính lười cho phép xây dựng pipeline trước khi tiêu thụ dữ liệu, còn thao tác ngắn mạch giúp dừng sớm khi đã đủ thông tin.

Để dùng Stream đúng, cần hiểu đặc tính nguồn, encounter order, thao tác có trạng thái, quy tắc dùng một lần, xử lý song song và quản lý tài nguyên. Khi các hàm biến đổi ít tác dụng phụ và đặc tả kết quả được diễn đạt rõ, pipeline trở nên dễ đọc, dễ kiểm thử và phù hợp với cách tư duy khai báo.
