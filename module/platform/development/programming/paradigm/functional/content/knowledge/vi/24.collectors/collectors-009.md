# counting, summing, averaging và thống kê tổng hợp

## 1. Từ danh sách dữ liệu đến những con số có ý nghĩa

Trong ứng dụng Java, dữ liệu thường đến dưới dạng một tập bản ghi: các dòng hóa đơn, đơn hàng, lượt truy cập, kết quả đo hoặc giao dịch. Sau khi lọc dữ liệu, ta muốn trả lời những câu hỏi như:

- Có bao nhiêu bản ghi?
- Tổng số sản phẩm hoặc doanh thu là bao nhiêu?
- Giá trị trung bình là bao nhiêu?
- Giá trị nhỏ nhất, lớn nhất, tổng, trung bình và số lượng có thể được thu thập **trong cùng một lần** không?
- Thống kê theo từng nhóm như danh mục sản phẩm hoặc trạng thái thanh toán ra sao?

Java Stream API cung cấp những collector chuẩn cho các phép toán này: `Collectors.counting`, `summingInt`, `summingLong`, `summingDouble`, `averagingInt`, `averagingLong`, `averagingDouble`, `summarizingInt`, `summarizingLong` và `summarizingDouble`.

Một ví dụ nhỏ:

```java
import java.util.List;
import java.util.stream.Collectors;

record Sale(String category, int quantity, long amountVnd) {}

List<Sale> sales = List.of(
    new Sale("book", 2, 200_000),
    new Sale("pen", 3, 30_000),
    new Sale("book", 1, 120_000)
);

long rows = sales.stream()
    .collect(Collectors.counting());       // 3

long units = sales.stream()
    .collect(Collectors.summingLong(Sale::quantity)); // 6

double averageVnd = sales.stream()
    .collect(Collectors.averagingLong(Sale::amountVnd)); // 116666.666...
```

Cả ba phép tổng hợp đều được diễn đạt như **một phép thu thập giá trị** thay vì phải viết một vòng lặp với biến đếm hoặc biến tổng ở nơi gọi.

Bài thuộc chương **Collector**, trong module **FUNCTIONAL_PROGRAMMING**, phục vụ tư duy lập trình hàm: hàm thuần, bất biến dữ liệu, hàm bậc cao, hợp thành, suy luận về tác dụng phụ, Functor/Monad và đánh đổi khi áp dụng phong cách hàm vào Java. Ta sử dụng **Java 17** cho các ví dụ, đồng thời giải thích những API xuất hiện từ Java 9 và Java 12.

**Thông điệp xuyên suốt:** Collector giúp *mô tả phép tổng hợp* và có thể giấu trạng thái tích lũy trong cấu trúc được Stream quản lý, nhưng không tự giải quyết bài toán **dữ liệu không hợp lệ, tràn số, độ chính xác tiền tệ, bất biến sâu hoặc giao dịch I/O**.

### Mục tiêu học tập

Sau bài này, bạn cần:

1. Chọn đúng collector đếm, tổng, trung bình, thống kê theo miền kiểu.
2. Biết chính xác **kiểu kết quả** và **giá trị khi Stream rỗng**.
3. Sử dụng `summarizingInt/Long/Double` và đọc `*SummaryStatistics` an toàn.
4. Đặt các collector vào `groupingBy`, `partitioningBy`, `mapping`, `filtering` và `teeing`.
5. Phân biệt phép thống kê trên các phần tử với thống kê theo nhóm và theo quy tắc nghiệp vụ.
6. Nhận diện tràn số nguyên, sai số số thực, `NaN`, giá trị null và vấn đề tiền tệ.
7. Giải thích vai trò supplier, accumulator, combiner, finisher khi chạy song song.
8. Thiết kế báo cáo đầy đủ, có bất biến và test được, không phụ thuộc trạng thái toàn cục.

## 2. Collector là gì: một phép gấp có khả năng kết hợp kết quả từng phần

Một collector mô tả cách biến nhiều phần tử đầu vào thành **một kết quả tổng hợp**. Với `Stream<T>`, cú pháp thường là:

```java
R result = stream.collect(collector);
```

Về mặt khái niệm, collector có bốn thành phần:

| Thành phần | Chức năng |
| --- | --- |
| **Supplier** | Tạo accumulator mới |
| **Accumulator** | Nhận một phần tử và cập nhật accumulator |
| **Combiner** | Gộp hai accumulator, quan trọng với parallel stream |
| **Finisher** | Chuyển accumulator thành kết quả công khai |

Ngoài ra collector có một tập **characteristics** mô tả những đặc tính như `CONCURRENT`, `UNORDERED` hoặc `IDENTITY_FINISH`. Không được suy những đặc tính này từ tên collector nếu chưa biết hợp đồng.

```text
Các phần tử của Stream
          │
          ▼
     Supplier tạo A
          │
          ▼
 Accumulator cập nhật A   (có thể là trạng thái mutable nội bộ)
          │
          ▼
Combiner gộp các A        (khi cần)
          │
          ▼
Finisher chuyển A → R
          │
          ▼
       Kết quả R
```

Trong **functional design**, một accumulator mutable được tạo riêng và kiểm soát trong quá trình tính toán không nhất thiết làm API ngoài trở thành một thao tác sửa trạng thái của người gọi. Tuy nhiên, khi chính kết quả collector là một đối tượng mutable, **quyền sở hữu và hợp đồng sử dụng kết quả** vẫn cần được xác định.

### 2.1. `collect` khác `forEach` cập nhật biến dùng chung

```java
// Cách có trạng thái nằm bên ngoài pipeline:
final long[] count = {0};
sales.forEach(sale -> count[0]++);

// Cách mô tả phép tổng hợp:
long countByCollector = sales.stream()
    .collect(Collectors.counting());
```

Cả hai có thể đếm đúng trong một luồng với danh sách nhỏ. Nhưng phiên bản `forEach` sửa state bên ngoài callback, dễ gây nhầm khi chuyển sang parallel stream. Collector chuẩn cho phép Stream điều phối accumulation/combination theo hợp đồng riêng.

Điều đó **không có nghĩa** mọi collector đều an toàn khi người dùng thay đổi dữ liệu nguồn đồng thời hoặc mọi kết quả trả ra đều immutable. Ta vẫn phải bảo vệ đầu vào ổn định và kiểu dữ liệu kết quả.

## 3. Bảng tổng quan các collector thống kê chuẩn

| Collector | Mapper | Kiểu kết quả | Stream rỗng |
| --- | --- | --- | --- |
| `counting()` | Không cần | `Long` | `0L` |
| `summingInt(ToIntFunction<T>)` | `T → int` | `Integer` | `0` |
| `summingLong(ToLongFunction<T>)` | `T → long` | `Long` | `0L` |
| `summingDouble(ToDoubleFunction<T>)` | `T → double` | `Double` | `0.0` |
| `averagingInt(ToIntFunction<T>)` | `T → int` | `Double` | `0.0` |
| `averagingLong(ToLongFunction<T>)` | `T → long` | `Double` | `0.0` |
| `averagingDouble(ToDoubleFunction<T>)` | `T → double` | `Double` | `0.0` |
| `summarizingInt(ToIntFunction<T>)` | `T → int` | `IntSummaryStatistics` | count 0, sum 0, average 0.0 |
| `summarizingLong(ToLongFunction<T>)` | `T → long` | `LongSummaryStatistics` | count 0, sum 0L, average 0.0 |
| `summarizingDouble(ToDoubleFunction<T>)` | `T → double` | `DoubleSummaryStatistics` | count 0, sum 0.0, average 0.0 |

**Cảnh báo về min/max trên tập rỗng:** `IntSummaryStatistics.getMin()` trả `Integer.MAX_VALUE` và `getMax()` trả `Integer.MIN_VALUE` khi chưa có phần tử. Tương tự với Long; Double thường trả `Double.POSITIVE_INFINITY` cho min và `Double.NEGATIVE_INFINITY` cho max. Đây là **giá trị khởi tạo**, không phải cực trị có ý nghĩa của dữ liệu rỗng. Luôn kiểm tra `getCount() > 0` trước khi diễn giải min/max.

### 3.1. `counting` trả `Long`, không phải `Integer`

```java
Long count = sales.stream()
    .collect(Collectors.counting());
```

Java có thể unbox sang `long`:

```java
long count = sales.stream()
    .collect(Collectors.counting());
```

Khi đưa vào `groupingBy`, mỗi nhóm được map tới `Long`. Không nên khai báo `Map<String,Integer>` cho `groupingBy(..., counting())`.

### 3.2. `summingInt` và `summingLong` khác ở miền số

```java
int totalInt = sales.stream()
    .collect(Collectors.summingInt(Sale::quantity));

long totalLong = sales.stream()
    .collect(Collectors.summingLong(Sale::quantity));
```

Dùng `summingLong` cho số lượng lớn hơn nếu tổng có thể vượt `int`. Tuy nhiên, **`long` vẫn hữu hạn**: kết quả có thể tràn khi cộng quá giới hạn và các collector chuẩn không cam kết ném lỗi tràn số. Với tiền hoặc miền số nghiêm ngặt, phải thiết kế thêm chính sách.

## 4. `Collectors.counting()`: đếm phần tử đã đi qua pipeline

Cú pháp:

```java
import java.util.stream.Collectors;

long count = sales.stream()
    .collect(Collectors.counting());
```

Nó đếm **số phần tử Stream đưa tới collector**, không phải số object phân biệt theo identity, không phải số giao dịch duy nhất và cũng không phải tổng của một trường số.

Ví dụ:

```java
long bookLines = sales.stream()
    .filter(line -> line.category().equals("book"))
    .collect(Collectors.counting());

// bookLines = 2.
```

Sau `filter`, collector chỉ thấy những dòng qua predicate. Nếu nghiệp vụ muốn **số sản phẩm**, dùng tổng `quantity`; nếu muốn **số đơn hàng duy nhất**, cần định nghĩa sự trùng theo `orderId` rồi xử lý distinct hoặc nhóm.

### 4.1. `Stream.count()` thường ngắn hơn khi chỉ cần đếm

```java
long first = sales.stream().count();

long second = sales.stream()
    .collect(Collectors.counting());
```

Hai cách cho cùng số lượng trên cùng một snapshot dữ liệu, nhưng `Stream.count()` là **terminal operation chuyên đếm** và thường dễ đọc hơn khi không cần lồng downstream collector.

**Khi nào `counting()` phát huy tác dụng?** Khi cần dùng làm downstream của `groupingBy`, `partitioningBy` hoặc là một nhánh của `teeing`:

```java
Map<String, Long> countsByCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.counting()
    ));
```

### 4.2. Đếm phần tử trùng như thế nào?

```java
List<String> statuses = List.of("paid", "paid", "pending");

long rows = statuses.stream()
    .collect(Collectors.counting()); // 3

long uniqueStatuses = statuses.stream()
    .distinct()
    .count(); // 2
```

`distinct` sử dụng quy tắc equality của phần tử, không phải một phép đếm riêng của Collector. Nếu cần đếm `orderId` duy nhất, nên chỉ rõ **ID nào được dùng và quy tắc chuẩn hóa** trước khi distinct.

### 4.3. Nguồn rỗng trả 0

```java
long emptyCount = java.util.stream.Stream.<Sale>empty()
    .collect(Collectors.counting());

// 0L
```

Kết quả đếm 0 không tự cho biết **nguồn không có dữ liệu vì hợp lệ** hay **truy vấn DB thất bại**. Lỗi nguồn nằm ở một lớp xử lý khác, không được che bằng cách mặc định về count 0.

## 5. `summingInt`: tổng trường có kiểu `int`

Định nghĩa kiểu:

```java
static <T> Collector<T, ?, Integer> summingInt(
    java.util.function.ToIntFunction<? super T> mapper
)
```

Đây là mô tả chữ ký; khi dùng cần `import java.util.stream.Collector;` và gọi qua `Collectors.summingInt`.

Ví dụ:

```java
int totalUnits = sales.stream()
    .collect(Collectors.summingInt(Sale::quantity));

// 2 + 3 + 1 = 6.
```

Mapper có thể là lambda phức tạp hơn:

```java
record Task(String team, int estimatedHours, boolean done) {}

List<Task> tasks = List.of(
    new Task("alpha", 2, true),
    new Task("beta", 3, false),
    new Task("alpha", 5, true)
);

int finishedHours = tasks.stream()
    .filter(Task::done)
    .collect(Collectors.summingInt(Task::estimatedHours));

// 7.
```

`filter` định nghĩa **tập phần tử được tính**, còn `summingInt` định nghĩa **đại lượng cộng**. Tách hai việc giúp đọc quy tắc rõ.

### 5.1. Tổng trên Stream rỗng là 0

```java
int sum = List.<Task>of().stream()
    .collect(Collectors.summingInt(Task::estimatedHours));

// sum == 0
```

Về đại số, 0 là **phần tử đơn vị của phép cộng** trong miền số được chọn. Điều này giải thích vì sao phép tổng của tập rỗng là 0, nhưng không có nghĩa một báo cáo nghiệp vụ rỗng luôn nên hiển thị “0 giờ làm việc” thay vì “không có dữ liệu”.

### 5.2. Tràn `int` không biến thành lỗi tự động

```java
int overflowed = List.of(
    Integer.MAX_VALUE,
    1
).stream().collect(Collectors.summingInt(n -> n));

// Kết quả int tràn theo quy tắc Java; không nên dùng làm tổng an toàn.
```

Đây là vấn đề **miền biểu diễn**, không phải vấn đề cú pháp. Nếu tổng có thể lớn, chọn `summingLong` bằng cách chuyển mapper sang `long`, hoặc dùng phép cộng có kiểm tra tràn nếu cả Long có thể vượt giới hạn.

## 6. `summingLong`: số lượng lớn, tiền nguyên đơn vị và giới hạn

```java
long quantityTotal = sales.stream()
    .collect(Collectors.summingLong(
        line -> (long) line.quantity()
    ));
```

`summingLong` trả `Long`, được unbox thành `long` ở đây. Nó phù hợp với những đại lượng nguyên có miền đủ lớn.

### 6.1. Khi lưu tiền bằng VND nguyên số

Trong ví dụ, `amountVnd` đã là thành tiền của một dòng:

```java
long revenueVnd = sales.stream()
    .collect(Collectors.summingLong(Sale::amountVnd));

// 200000 + 30000 + 120000 = 350000.
```

Việc dùng `long` cho VND thường hữu ích vì tránh sai số nhị phân của số thực đối với phép cộng đơn vị nguyên trong phạm vi `long`. Nhưng điều đó **không bảo đảm tránh tràn số**; phải xác định số lớn nhất ứng dụng cho phép.

### 6.2. Cẩn thận nhân trước khi cộng

Giả sử dữ liệu chỉ có **đơn giá và số lượng**:

```java
record Line(int quantity, long unitPriceVnd) {}

long revenue = lines.stream()
    .collect(Collectors.summingLong(line ->
        (long) line.quantity() * line.unitPriceVnd()
    ));
```

Phép nhân có thể tràn `long` trước khi collector nhận được giá trị. Để bắt lỗi tràn số ở cấp dòng:

```java
long revenueCheckedLines = lines.stream()
    .collect(Collectors.summingLong(line ->
        Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceVnd()
        )
    ));
```

Nhưng **tổng vẫn có thể tràn long** bên trong `summingLong`. Cần kiểm tra cả hai bước nếu tiền là dữ liệu có yêu cầu chính xác nghiêm ngặt. Ta sẽ xây phương án với `Math.addExact` hoặc `BigDecimal` ở các phần sau.

### 6.3. Khác nhau giữa `summingLong` và `mapToLong(...).sum()`

```java
long usingCollector = sales.stream()
    .collect(Collectors.summingLong(Sale::amountVnd));

long usingPrimitive = sales.stream()
    .mapToLong(Sale::amountVnd)
    .sum();
```

Cả hai trả tổng theo miền `long` trên dữ liệu mẫu. `mapToLong(...).sum()` thường rất rõ khi **chỉ cần tổng**, còn `summingLong` thuận tiện khi **lồng downstream**. Tránh suy rằng một cách luôn nhanh hơn mà không đo trên tải thực.

## 7. `summingDouble`: cộng số thực và giới hạn độ chính xác

```java
record Measurement(String sensor, double value) {}

List<Measurement> measurements = List.of(
    new Measurement("S-1", 1.25),
    new Measurement("S-1", 2.50),
    new Measurement("S-2", 0.75)
);

double total = measurements.stream()
    .collect(Collectors.summingDouble(Measurement::value));

// Với dữ liệu này: 4.5.
```

`summingDouble` trả `Double`. Nó cần thiết khi trường cần cộng là `double`, chẳng hạn giá trị đo, tỷ lệ hoặc khối lượng.

### 7.1. Phép cộng floating-point không kết hợp tuyệt đối

Trong số thực toán học:

```text
(a + b) + c = a + (b + c)
```

Nhưng trong `double`, sai số làm tròn có thể khiến hai cách nhóm cho kết quả khác nhau:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0 (thường thấy với IEEE 754)
```

Khi collector gộp các phần dữ liệu theo một thứ tự khác (đặc biệt trong parallel), **bit pattern của tổng số thực có thể thay đổi**. `Collectors.summingDouble` có thể áp dụng bù sai số trong cách triển khai, nhưng không biến phép cộng double thành số học chính xác tuyệt đối.

### 7.2. Sắp theo độ lớn có thể cải thiện sai số, nhưng không phải mọi lúc

Khi cộng số có độ lớn rất khác nhau, thứ tự cộng ảnh hưởng độ chính xác. JavaDoc lưu ý rằng các giá trị được sắp theo độ lớn tăng dần thường có thể cho tổng chính xác hơn. Tuy vậy:

- Sắp xếp có chi phí và có thể ảnh hưởng yêu cầu thứ tự nghiệp vụ.
- Có `NaN`/vô cực sẽ cần chính sách riêng.
- Không thể dùng sorting để biến double thành số nguyên chính xác hay thay thế decimal cho tiền.

### 7.3. `NaN` và vô cực cần được xác thực

```java
List<Double> values = List.of(
    1.0,
    Double.NaN,
    2.0
);

double sum = values.stream()
    .collect(Collectors.summingDouble(x -> x));

// sum là NaN với nguồn này.
```

Một giá trị `NaN` không phải “không có dữ liệu” và không nên âm thầm xem như zero. Nếu miền nghiệp vụ cấm những số này, kiểm tra:

```java
static boolean finite(double x) {
    return Double.isFinite(x);
}
```

Sau đó quyết định trả lỗi validation hay lọc bỏ theo đúng hợp đồng. Chỉ `filter(Double::isFinite)` khi **cho phép bỏ bản ghi không hợp lệ**; nhiều bài toán cần từ chối cả lô hoặc ghi lỗi cụ thể.

## 8. `averagingInt`: trung bình của các giá trị `int`

```java
double meanUnits = sales.stream()
    .collect(Collectors.averagingInt(Sale::quantity));

// (2 + 3 + 1) / 3 = 2.0
```

Mặc dù mapper trả `int`, collector trả **`Double`**, vì trung bình có thể là số không nguyên.

```java
double mean = List.of(1, 2).stream()
    .collect(Collectors.averagingInt(n -> n));

// 1.5
```

### 8.1. Stream rỗng trả `0.0`

```java
double emptyAverage = java.util.stream.Stream.<Integer>empty()
    .collect(Collectors.averagingInt(n -> n));

// 0.0
```

Giá trị này là **hợp đồng của collector**, không phải tuyên bố toán học rằng trung bình một tập rỗng là 0. Trong toán học, trung bình thường **không được định nghĩa** nếu không có phần tử.

Nếu UI phải phân biệt “trung bình thực sự bằng 0” với “không có dữ liệu”, chỉ dựa vào `averagingInt` là không đủ. Hãy giữ thêm `count` hoặc dùng `summarizingInt`.

### 8.2. Trung bình tính theo bản ghi, không tự theo trọng số

Giả sử ba dòng có số lượng `2, 3, 1`. `averagingInt(Sale::quantity)` cho **số sản phẩm trung bình mỗi dòng**, không phải số sản phẩm trung bình mỗi đơn hàng nếu một đơn có nhiều dòng.

Tương tự, trung bình đơn giá đơn thuần không phải **đơn giá bình quân theo lượng bán**. Muốn weighted average cần tổng trọng số và tổng giá trị có trọng số.

## 9. `averagingLong`: trung bình từ trường `long`

```java
double averageRevenuePerLine = sales.stream()
    .collect(Collectors.averagingLong(Sale::amountVnd));

// 350000.0 / 3 ≈ 116666.666666...
```

Mapper trả `long`, kết quả là `Double`. Đây là phép thống kê để hiển thị hoặc phân tích thô, **không tự phù hợp làm khoản tiền có thể ghi sổ**.

### 9.1. Trung bình `long` có thể mất độ chính xác

`double` không biểu diễn chính xác mọi số nguyên `long` lớn. Vì thế ngay cả khi đầu vào là tiền nguyên chính xác trong `long`, **trung bình trả Double** có thể bị làm tròn.

Khi cần giá trị tiền tính toán theo quy tắc kế toán, dùng decimal và quy tắc làm tròn được chỉ định:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal total = new BigDecimal("350000");
BigDecimal avg = total.divide(
    BigDecimal.valueOf(3),
    2,
    RoundingMode.HALF_UP
);

// avg = 116666.67 theo chính sách 2 chữ số thập phân.
```

Trong ví dụ giá trị VND nguyên, việc hiển thị hai số lẻ chỉ là **minh họa quy tắc chia**; ứng dụng có thể cần làm tròn đến một đồng hoặc lưu tỷ lệ theo chính sách khác.

## 10. `averagingDouble`: trung bình số thực và ý nghĩa số liệu

```java
double mean = measurements.stream()
    .collect(Collectors.averagingDouble(Measurement::value));

// (1.25 + 2.50 + 0.75) / 3 = 1.5
```

`averagingDouble` chịu những vấn đề của `double`: thứ tự cộng, sai số, `NaN`, vô cực, dữ liệu thiếu và số lượng lớn.

### 10.1. Không trộn lẫn “không có kết quả” với “trung bình 0”

```java
double meanEmpty = List.<Measurement>of().stream()
    .collect(Collectors.averagingDouble(Measurement::value));

// 0.0
```

Nếu một sensor không có mẫu đo, giá trị `0.0` có thể bị hiểu nhầm thành sensor đo chính xác zero. Hãy ghép count và average rồi trả một kiểu có thể mô tả `None`/`OptionalDouble` cho trung bình khi count = 0.

### 10.2. Không tự suy trung bình có trọng số

Với cảm biến ghi ở tần suất khác nhau, trung bình các giá trị đo không phải trung bình theo **thời gian** nếu mỗi mẫu đại diện một khoảng thời gian khác nhau. Cần xác định trọng số và khoảng bao phủ đúng với yêu cầu nghiệp vụ.

## 11. `summarizingInt`: đếm, tổng, cực trị và trung bình cùng một phép thu thập

Khi báo cáo cần nhiều đại lượng của **cùng một mapper**, dùng `summarizingInt`:

```java
import java.util.IntSummaryStatistics;
import java.util.stream.Collectors;

IntSummaryStatistics statistics = sales.stream()
    .collect(Collectors.summarizingInt(Sale::quantity));

System.out.println(statistics.getCount());   // 3
System.out.println(statistics.getSum());     // 6
System.out.println(statistics.getMin());     // 1
System.out.println(statistics.getMax());     // 3
System.out.println(statistics.getAverage()); // 2.0
```

Đối tượng `IntSummaryStatistics` chứa các đại lượng:

| Phương thức | Kiểu kết quả | Ý nghĩa |
| --- | --- | --- |
| `getCount()` | `long` | Số giá trị đã thu |
| `getSum()` | `long` | Tổng của giá trị `int` đã thu |
| `getMin()` | `int` | Giá trị nhỏ nhất nếu có dữ liệu |
| `getMax()` | `int` | Giá trị lớn nhất nếu có dữ liệu |
| `getAverage()` | `double` | Trung bình, trả 0.0 khi count = 0 |

**Điểm quan trọng:** `IntSummaryStatistics.getSum()` là `long`, không phải `int`. Điều này có thể tránh tràn số tổng khi số lượng phần tử và giá trị trong miền phù hợp, nhưng tổng vẫn có thể tràn `long` nếu đủ lớn.

### 11.1. Vì sao dùng một lần `summarizingInt`?

So với gọi riêng `counting`, `summingInt`, `minBy`, `maxBy` và `averagingInt` trên năm Stream khác nhau, một collector thống kê có thể gom tất cả đại lượng cần thiết **trong một lần pipeline tiêu thụ**.

Điều này đặc biệt hữu ích khi dữ liệu chỉ đọc được một lần hoặc phép lọc/map trước đó có chi phí cao. Tuy vậy, khi chỉ cần tổng, `summingInt` hoặc `mapToInt(...).sum()` đơn giản hơn.

### 11.2. `IntSummaryStatistics` là đối tượng mutable

`IntSummaryStatistics` có phương thức `accept(int)` và `combine(IntSummaryStatistics)`. Nó **không phải record bất biến**:

```java
IntSummaryStatistics statistics = new IntSummaryStatistics();

statistics.accept(3);
statistics.accept(7);

// Bây giờ count = 2, sum = 10.
```

Nếu trả thẳng `statistics` từ một API mà người gọi kỳ vọng dữ liệu bất biến, người gọi có thể tiếp tục gọi `accept` làm thay đổi kết quả báo cáo. Khi cần dữ liệu ổn định, hãy **chuyển số liệu sang record snapshot mới** trước khi trả.

## 12. `summarizingLong`: thống kê trường `long`

```java
import java.util.LongSummaryStatistics;

LongSummaryStatistics summary = sales.stream()
    .collect(Collectors.summarizingLong(Sale::amountVnd));

System.out.println(summary.getCount());   // 3
System.out.println(summary.getSum());     // 350000
System.out.println(summary.getMin());     // 30000
System.out.println(summary.getMax());     // 200000
System.out.println(summary.getAverage()); // ≈ 116666.666...
```

`LongSummaryStatistics.getSum()` trả `long`; nếu tổng vượt giới hạn long thì không được giả định collector tự ném exception. `getAverage()` trả `double`, có sai số biểu diễn đối với tổng/số lượng lớn.

### 12.1. Khi nào dùng `summarizingLong`?

- Giá trị thời gian đo bằng millis/nanos trong miền long phù hợp.
- Số lượng truy cập, số byte, số lượng lớn.
- Tiền **chỉ khi** ứng dụng đã có chính sách giới hạn giá trị và tràn số.
- Báo cáo cần đồng thời count/sum/min/max/average trên cùng đại lượng.

Nếu cần **tổng VND chính xác không giới hạn trong `long`**, cân nhắc `BigInteger` hoặc `BigDecimal` cùng chiến lược làm tròn/chuyển đổi phù hợp.

## 13. `summarizingDouble`: thống kê giá trị thực

```java
import java.util.DoubleSummaryStatistics;

DoubleSummaryStatistics summary = measurements.stream()
    .collect(Collectors.summarizingDouble(Measurement::value));

System.out.println(summary.getCount());   // 3
System.out.println(summary.getSum());     // 4.5
System.out.println(summary.getMin());     // 0.75
System.out.println(summary.getMax());     // 2.5
System.out.println(summary.getAverage()); // 1.5
```

`DoubleSummaryStatistics` còn có `accept(double)` và `combine(DoubleSummaryStatistics)`, nên cũng là một accumulator **có thể thay đổi trạng thái**.

### 13.1. `NaN` ảnh hưởng thống kê

Nếu nhận một `Double.NaN`, min/max/sum/average có thể trở thành `NaN` theo hợp đồng xử lý double. Không nên coi một thống kê `NaN` là “không có dữ liệu”; count vẫn có thể lớn hơn zero.

### 13.2. Độ chính xác của `getAverage()`

Giá trị average được tính bằng số học floating-point, có thể bị làm tròn. Không dùng `==` để so sánh tất cả kết quả từ dữ liệu thực tùy ý; với các phép kiểm thử số thực, nên định nghĩa **sai số chấp nhận được theo đơn vị đo**, ngoại trừ các trường hợp dễ tính chính xác.

### 13.3. Không thể suy min/max có ý nghĩa nếu count = 0

`DoubleSummaryStatistics` rỗng có các giá trị khởi tạo vô cực để hỗ trợ phép gộp. Hãy ưu tiên một wrapper có trường `count` và `OptionalDouble` cho cực trị khi báo cáo ra UI hoặc API.

## 14. Một record thống kê bất biến cho ranh giới ứng dụng

Nếu không muốn trả `IntSummaryStatistics` mutable ra bên ngoài, chuyển nó thành record snapshot:

```java
import java.util.IntSummaryStatistics;
import java.util.OptionalInt;

record UnitStatistics(
    long count,
    long sum,
    double average,
    OptionalInt minimum,
    OptionalInt maximum
) {
    UnitStatistics {
        if (count < 0) {
            throw new IllegalArgumentException("negative count");
        }
    }
}

static UnitStatistics freeze(IntSummaryStatistics stats) {
    long count = stats.getCount();

    return new UnitStatistics(
        count,
        stats.getSum(),
        stats.getAverage(),
        count == 0
            ? OptionalInt.empty()
            : OptionalInt.of(stats.getMin()),
        count == 0
            ? OptionalInt.empty()
            : OptionalInt.of(stats.getMax())
    );
}
```

Sử dụng:

```java
UnitStatistics report = sales.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.summarizingInt(Sale::quantity),
        StreamReport::freeze
    ));
```

Ở đây `StreamReport` là lớp chứa phương thức static `freeze`. Nếu đang viết trong cùng lớp, có thể thay method reference bằng `stats -> freeze(stats)`.

**Ưu điểm:** Dữ liệu kết quả ở dạng record chỉ chứa primitive và `OptionalInt` (bất biến), nên không lộ accumulator mutable. Trường min/max có thể **rỗng** thay vì lộ các giá trị sentinel khi không có bản ghi.

### 14.1. `collectingAndThen` làm gì?

`Collectors.collectingAndThen(downstream, finisher)` nhận kết quả của một collector khác rồi áp dụng một hàm chuyển cuối:

```text
Stream<Sale>
    │ summarizingInt(Sale::quantity)
    ▼
IntSummaryStatistics (mutable accumulator/result)
    │ freeze
    ▼
UnitStatistics (snapshot)
```

Hàm finisher phải không làm lộ các tham chiếu mutable nếu hợp đồng của API là bất biến.

### 14.2. Những giới hạn khác vẫn cần giữ

Record không tự validate rằng count, sum, average và min/max **nhất quán** nếu một người khác gọi constructor với dữ liệu không phù hợp. Trong ví dụ, `freeze` lấy các trường từ một thống kê đồng nhất; với API công khai có thể cần private factory/constructor kiểm tra thêm bất biến.

## 15. `IntStream.summaryStatistics()` và `Collectors.summarizingInt()`

Java có các primitive streams hỗ trợ lấy thống kê trực tiếp:

```java
IntSummaryStatistics first = sales.stream()
    .mapToInt(Sale::quantity)
    .summaryStatistics();

IntSummaryStatistics second = sales.stream()
    .collect(Collectors.summarizingInt(Sale::quantity));
```

Hai cách cho cùng các chỉ số thống kê trên tập dữ liệu mẫu. Chọn theo ngữ cảnh:

- Đã có `IntStream`: `summaryStatistics()` trực tiếp.
- Đang dùng `Stream<T>` và muốn mapper từ `T`: `Collectors.summarizingInt` thuận tiện.
- Cần lồng trong `groupingBy` hoặc `teeing`: `Collectors.summarizingInt` hợp nhất vào downstream dễ hơn.

Tương tự:

```java
LongSummaryStatistics longStats = sales.stream()
    .mapToLong(Sale::amountVnd)
    .summaryStatistics();

DoubleSummaryStatistics doubleStats = measurements.stream()
    .mapToDouble(Measurement::value)
    .summaryStatistics();
```

Không cần biến mọi phép tổng đơn giản thành một Collector tổng quát mới nếu API primitive đã diễn đạt đủ.

## 16. `groupingBy` + `counting`: thống kê số bản ghi theo khóa

`Collectors.groupingBy(classifier, downstream)` cho phép nhóm dữ liệu theo một hàm phân loại và áp dụng collector riêng cho mỗi nhóm.

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Long> linesByCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.counting()
    ));

// "book" -> 2L, "pen" -> 1L.
```

`Sale::category` là **classifier**; `Collectors.counting()` là **downstream collector**.

### 16.1. Kết quả không mặc định có thứ tự

`groupingBy` mặc định trả một Map mà **không cam kết implementation hoặc thứ tự lặp**. Nếu kết quả dùng để xuất báo cáo theo thứ tự danh mục, phải chọn cách bảo đảm thứ tự:

```java
Map<String, Long> sortedCategoryCounts = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        java.util.TreeMap::new,
        Collectors.counting()
    ));
```

`TreeMap` sắp theo khóa tự nhiên với `String`. Nếu nhu cầu chỉ là giữ thứ tự gặp lần đầu, có thể dùng `LinkedHashMap::new` trong overload ba tham số:

```java
Map<String, Long> insertionOrderCounts = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        java.util.LinkedHashMap::new,
        Collectors.counting()
    ));
```

**Lưu ý khi parallel:** Không dựa vào một kết quả lặp quan sát được để suy toàn bộ bảo đảm thứ tự hoặc hiệu năng của việc merge nhóm. Khi thứ tự là hợp đồng nghiệp vụ, xác định nó rõ và kiểm thử.

### 16.2. Classifier trả `null` không được tự xem như một nhóm hợp lệ

Trong các bản Java Stream thường dùng, `groupingBy` không chấp nhận classifier trả `null` và có thể ném `NullPointerException`. Nếu danh mục thiếu là trạng thái nghiệp vụ hợp lệ, chuẩn hóa trước thành một giá trị có tên (ví dụ `"UNKNOWN"`) hoặc dùng một kiểu miền không-null; không tự giả định Map kết quả sẽ chứa nhóm null.

## 17. `groupingBy` + `summingLong`: tổng theo danh mục

```java
Map<String, Long> revenueByCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountVnd)
    ));

// "book" -> 320000L
// "pen"  -> 30000L
```

Khi đọc tên, tránh nhầm:

- `counting()`: số **dòng** trong danh mục.
- `summingInt(Sale::quantity)`: số **đơn vị sản phẩm**.
- `summingLong(Sale::amountVnd)`: **tổng thành tiền**.

Một report có thể cần cả ba, nhưng nên đặt tên riêng và chứng minh từng con số tương ứng với câu hỏi nghiệp vụ.

### 17.1. Lọc trước khi nhóm

```java
Map<String, Long> largeRevenueByCategory = sales.stream()
    .filter(sale -> sale.amountVnd() >= 100_000)
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountVnd)
    ));
```

Những category không có dòng nào qua filter **không xuất hiện** trong Map kết quả. Nếu UI cần hiển thị cả nhóm có tổng bằng 0, xem `Collectors.filtering` ở downstream hoặc kết hợp với danh mục tham chiếu.

## 18. `groupingBy` + `averagingInt`: trung bình trên từng nhóm

```java
Map<String, Double> averageUnitsByCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.averagingInt(Sale::quantity)
    ));

// "book" -> 1.5
// "pen"  -> 3.0
```

Mỗi giá trị là **trung bình số lượng trên một dòng** thuộc danh mục đó. Không tự đồng nhất với “số lượng trung bình trên một đơn hàng”, vì một đơn có thể có nhiều dòng.

### 18.1. Các nhóm tồn tại đều có ít nhất một phần tử nếu group trực tiếp

Với `groupingBy(classifier, averagingInt(...))` không có downstream filtering, mỗi khóa xuất hiện vì có ít nhất một phần tử đã được phân loại. Không có nhóm rỗng trong Map kết quả của pipeline bình thường.

Nhưng nếu dùng **`Collectors.filtering` ở downstream**, một khóa có thể vẫn tồn tại với collector nhận **zero phần tử**, và khi đó average trả `0.0`. Điều này quan trọng khi diễn giải báo cáo.

## 19. `groupingBy` + `summarizingLong`: mỗi nhóm có đủ năm chỉ số

```java
Map<String, LongSummaryStatistics> statsByCategory =
    sales.stream()
        .collect(Collectors.groupingBy(
            Sale::category,
            Collectors.summarizingLong(Sale::amountVnd)
        ));

LongSummaryStatistics bookStats = statsByCategory.get("book");

System.out.println(bookStats.getCount());   // 2
System.out.println(bookStats.getSum());     // 320000
System.out.println(bookStats.getMin());     // 120000
System.out.println(bookStats.getMax());     // 200000
System.out.println(bookStats.getAverage()); // 160000.0
```

Đây là cách súc tích để tạo báo cáo tổng hợp theo nhóm. Nhưng `LongSummaryStatistics` có thể thay đổi bằng `accept`/`combine`; nếu Map được trả qua API và cần bất biến, nên chuyển thành record snapshot:

```java
record RevenueStats(
    long count,
    long sumVnd,
    long minVnd,
    long maxVnd,
    double averageVnd
) {}

Map<String, RevenueStats> snapshotByCategory =
    sales.stream().collect(Collectors.groupingBy(
        Sale::category,
        Collectors.collectingAndThen(
            Collectors.summarizingLong(Sale::amountVnd),
            s -> new RevenueStats(
                s.getCount(),
                s.getSum(),
                s.getMin(),
                s.getMax(),
                s.getAverage()
            )
        )
    ));
```

Trong ví dụ này, mỗi nhóm được tạo trực tiếp từ dòng có category nên count lớn hơn 0. Nếu đổi sang nhóm có downstream filtering, **min/max khi count=0** cần được biểu diễn bằng Optional thay vì sentinel.

## 20. `partitioningBy` + collector thống kê: đúng hai nhánh boolean

`Collectors.partitioningBy(predicate, downstream)` chia nguồn thành hai nhóm theo kết quả boolean của predicate.

```java
record Ticket(String id, boolean resolved, int hours) {}

List<Ticket> tickets = List.of(
    new Ticket("T-1", true, 2),
    new Ticket("T-2", false, 5),
    new Ticket("T-3", true, 3)
);

Map<Boolean, Long> counts = tickets.stream()
    .collect(Collectors.partitioningBy(
        Ticket::resolved,
        Collectors.counting()
    ));

// true -> 2L; false -> 1L.
```

Khác `groupingBy`, `partitioningBy` cung cấp cả hai khóa boolean trong kết quả theo hợp đồng của collector, kể cả khi một nhánh không có phần tử.

```java
Map<Boolean, Double> averages = tickets.stream()
    .collect(Collectors.partitioningBy(
        Ticket::resolved,
        Collectors.averagingInt(Ticket::hours)
    ));
```

Nếu nhánh false rỗng, average của nó là `0.0`. Khi tạo UI, cần xem count kèm average để biết đó là trung bình zero hay không có phiếu.

### 20.1. `partitioningBy` thích hợp khi câu hỏi là hai lớp loại trừ nhau

Ví dụ đã xử lý/chưa xử lý, hợp lệ/không hợp lệ, đã thanh toán/chưa thanh toán. Nếu có ba trạng thái nghiệp vụ trở lên, dùng enum và `groupingBy` thường tự nhiên hơn.

## 21. `mapping`: biến đổi phần tử trước khi đưa vào downstream collector

`Collectors.mapping(mapper, downstream)` đổi loại dữ liệu mà collector con nhận:

```java
Map<String, Long> quantityByCategory =
    sales.stream().collect(Collectors.groupingBy(
        Sale::category,
        Collectors.mapping(
            Sale::quantity,
            Collectors.summingLong(Integer::longValue)
        )
    ));
```

Ở đây:

1. `groupingBy` chọn nhóm theo category.
2. `mapping` chuyển `Sale` thành `Integer` quantity.
3. `summingLong` chuyển `Integer` thành long và cộng.

Trường hợp này có cách ngắn hơn:

```java
Map<String, Long> simpler = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::quantity)
    ));
```

Cả hai cho tổng số lượng theo nhóm. **Không cần thêm `mapping` khi downstream đã nhận một mapper**. `mapping` hữu ích hơn với downstream như `toSet`, `toList` hoặc phép gom nhận dữ liệu kiểu khác.

### 21.1. Một trường hợp `mapping` thật sự rõ ràng

```java
Map<String, java.util.Set<Integer>> quantitiesByCategory =
    sales.stream().collect(Collectors.groupingBy(
        Sale::category,
        Collectors.mapping(
            Sale::quantity,
            Collectors.toSet()
        )
    ));
```

Lúc này mỗi nhóm chứa các số lượng **phân biệt**, khác với tổng số lượng. Đừng nhầm `toSet` với `counting`: nó loại bỏ trùng theo equality của phần tử.

## 22. `filtering` downstream: giữ nhóm nhưng bỏ phần tử khỏi thống kê

Java 9 bổ sung `Collectors.filtering`. Điều này khác việc dùng `stream.filter(...)` **trước** khi phân nhóm.

```java
record Payment(
    String category,
    boolean paid,
    long amountVnd
) {}

List<Payment> payments = List.of(
    new Payment("book", false, 100_000),
    new Payment("book", false, 200_000),
    new Payment("pen", true, 30_000)
);
```

### 22.1. Lọc trước `groupingBy`

```java
Map<String, Long> paidOnly = payments.stream()
    .filter(Payment::paid)
    .collect(Collectors.groupingBy(
        Payment::category,
        Collectors.summingLong(Payment::amountVnd)
    ));

// Chỉ có "pen" -> 30000.
// "book" không tồn tại trong Map.
```

### 22.2. Lọc ở downstream

```java
Map<String, Long> paidWithinEveryCategory =
    payments.stream().collect(Collectors.groupingBy(
        Payment::category,
        Collectors.filtering(
            Payment::paid,
            Collectors.summingLong(Payment::amountVnd)
        )
    ));

// "book" -> 0L
// "pen"  -> 30000L
```

Cả hai cách đều đúng theo hợp đồng riêng:

- Lọc **trước khi nhóm**: loại hoàn toàn nhóm không có phần tử phù hợp.
- Lọc **sau classifier** bằng downstream `filtering`: nhóm vẫn có thể xuất hiện, nhưng downstream xử lý zero phần tử và trả giá trị đơn vị, ví dụ `0L`.

### 22.3. Trung bình sau downstream filtering

```java
Map<String, Double> paidAverage =
    payments.stream().collect(Collectors.groupingBy(
        Payment::category,
        Collectors.filtering(
            Payment::paid,
            Collectors.averagingLong(Payment::amountVnd)
        )
    ));

// "book" -> 0.0 dù không có giao dịch paid.
// "pen"  -> 30000.0
```

Nếu đây là dữ liệu cho báo cáo, cần có count paid song hành để phân biệt **không có dữ liệu** với **trung bình bằng 0**. Một cách là dùng `teeing`.

## 23. `teeing` (Java 12+): kết hợp hai collector thành một kết quả

`Collectors.teeing(downstream1, downstream2, merger)` chuyển **cùng các phần tử** cho hai collector con, sau đó gộp hai kết quả bằng một hàm merger.

```text
                         Stream<T>
                             │
              ┌──────────────┴─────────────┐
              ▼                            ▼
       downstream 1                 downstream 2
       counting()                 summingLong(...)
              │                            │
              ▼                            ▼
             Long                         Long
              └──────────────┬─────────────┘
                             ▼
                       merger(a,b)
                             │
                             ▼
                        Report
```

Ví dụ:

```java
record CountAndRevenue(
    long lineCount,
    long totalVnd
) {}

CountAndRevenue report = sales.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        CountAndRevenue::new
    ));

// CountAndRevenue[lineCount=3, totalVnd=350000]
```

Hai downstream cùng nhận các phần tử `Sale`. `CountAndRevenue::new` là merger nhận `Long` count và `Long` total, được unbox sang long của record.

### 23.1. `teeing` giúp diễn đạt sự đồng nhất của tập dữ liệu

Nếu gọi riêng `counting()` và `summingLong()` trên hai pipeline dựng lại, có thể vô tình dùng bộ lọc khác nhau. `teeing` thể hiện rõ rằng **cùng tập phần tử** tham gia cả count lẫn sum.

### 23.2. Kết hợp count với average để biết khi nào trung bình rỗng

```java
import java.util.OptionalDouble;

record AverageReport(
    long count,
    OptionalDouble average
) {}

AverageReport averageReport = measurements.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.averagingDouble(Measurement::value),
        (count, mean) -> new AverageReport(
            count,
            count == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of(mean)
        )
    ));
```

Khi count = 0, `average` là `OptionalDouble.empty()` thay vì một số 0 dễ gây hiểu nhầm. Lưu ý: nếu dữ liệu chứa NaN, count có thể > 0 nhưng average là `NaN`; phải xử lý theo chính sách dữ liệu.

### 23.3. Khi nào `teeing` không cần thiết?

Nếu muốn count/sum/min/max/average của **một mapper duy nhất**, `summarizingInt/Long/Double` đơn giản và thường phù hợp hơn viết nhiều lớp `teeing`.

## 24. Nested downstream collector: đừng làm mất khả năng đọc

Có thể ghép `groupingBy` với `teeing`:

```java
Map<String, CountAndRevenue> byCategory =
    sales.stream().collect(Collectors.groupingBy(
        Sale::category,
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Sale::amountVnd),
            CountAndRevenue::new
        )
    ));
```

Đây là abstraction khá rõ: mỗi danh mục cho số dòng và doanh thu. Nếu muốn thêm bảy chỉ số, nhiều lớp `teeing` lồng nhau có thể trở nên khó debug.

**Quy tắc thiết kế:** Khi collector lồng ghép khó đọc, trích một helper có tên và hợp đồng rõ, hoặc dùng một custom Collector/accumulator riêng thay vì tạo một biểu thức hàng chục dấu ngoặc.

Ví dụ helper:

```java
static java.util.stream.Collector<
    Sale, ?, CountAndRevenue
> countAndSumRevenue() {
    return Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        CountAndRevenue::new
    );
}
```

Nơi sử dụng, hãy **gọi hàm tạo collector** để nhận một giá trị `Collector` truyền vào `groupingBy`:

```java
Map<String, CountAndRevenue> byCategory =
    sales.stream().collect(Collectors.groupingBy(
        Sale::category,
        Reports.countAndSumRevenue()
    ));
```

Điểm cần nhớ: `groupingBy` nhận **một giá trị Collector**, không phải method reference tới phương thức trả Collector. Vì vậy `Reports.countAndSumRevenue()` là đúng, còn `Reports::countAndSumRevenue` không khớp với tham số downstream của `groupingBy`.

## 25. Bài toán tổng hợp: báo cáo bán hàng theo danh mục

Ta thiết kế một pipeline trả:

- Số dòng bán.
- Tổng số lượng.
- Tổng doanh thu nguyên VND.
- Theo từng danh mục.
- Không sửa dữ liệu đầu vào.
- Không mất thông tin khi số học vượt giới hạn mà không có cảnh báo.

Đầu vào:

```java
record SaleLine(
    String orderId,
    String category,
    int quantity,
    long unitPriceVnd
) {}

List<SaleLine> lines = List.of(
    new SaleLine("O-01", "book", 2, 100_000),
    new SaleLine("O-02", "pen", 3, 10_000),
    new SaleLine("O-03", "book", 1, 120_000)
);
```

Giả sử dữ liệu được xác thực trước khi tính:

- `orderId` và `category` không null, không rỗng.
- `quantity` là số nguyên dương.
- `unitPriceVnd` không âm.
- Tất cả dữ liệu là snapshot ổn định, không có một thread khác sửa giữa chừng.

### 25.1. Bản đầu dùng các collector chuẩn

```java
Map<String, Long> countByCategory =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Collectors.counting()
    ));

Map<String, Long> unitsByCategory =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Collectors.summingLong(SaleLine::quantity)
    ));

Map<String, Long> revenueByCategory =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Collectors.summingLong(line ->
            Math.multiplyExact(
                line.unitPriceVnd(),
                (long) line.quantity()
            )
        )
    ));
```

Kết quả:

| Danh mục | Số dòng | Đơn vị | Doanh thu VND |
| --- | ---: | ---: | ---: |
| book | 2 | 3 | 320000 |
| pen | 1 | 3 | 30000 |

Cách viết đơn giản, nhưng có **ba lượt đọc** và phép cộng tổng long vẫn có thể tràn. Nếu dữ liệu lớn và ba thống kê thuộc cùng một quyết định nghiệp vụ, có thể dùng record và một phép gộp.

### 25.2. Record kết quả có tên

```java
record CategoryMetrics(
    long lineCount,
    long units,
    long revenueVnd
) {}
```

Record chỉ chứa ba primitive long, dễ kiểm tra equality theo nội dung và không có tham chiếu mutable lồng bên trong. Nhưng constructor này không tự kiểm tra các trường có âm hay không; cần giữ invariant ở tầng tạo và xác thực hoặc thêm constructor hợp đồng.

### 25.3. Các hàm thuần biến đổi/gộp thống kê có kiểm tra tràn

```java
static CategoryMetrics metricsOf(SaleLine line) {
    return new CategoryMetrics(
        1,
        line.quantity(),
        Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceVnd()
        )
    );
}

static CategoryMetrics combineMetrics(
    CategoryMetrics left,
    CategoryMetrics right
) {
    return new CategoryMetrics(
        Math.addExact(left.lineCount(), right.lineCount()),
        Math.addExact(left.units(), right.units()),
        Math.addExact(left.revenueVnd(), right.revenueVnd())
    );
}
```

Hai hàm không sửa input, trả record mới và thể hiện chính sách **báo lỗi bằng ArithmeticException khi có tràn số**. Nếu lỗi này là trường hợp nghiệp vụ thường xuyên, tầng ứng dụng nên chọn một kiểu lỗi có cấu trúc hoặc dùng BigInteger/BigDecimal để tránh tràn theo miền đã định.

### 25.4. Dùng `reducing` với phép gộp có tên

```java
static java.util.stream.Collector<
    SaleLine, ?, CategoryMetrics
> categoryMetricsCollector() {
    return Collectors.reducing(
        new CategoryMetrics(0, 0, 0),
        Reports::metricsOf,
        Reports::combineMetrics
    );
}

Map<String, CategoryMetrics> report =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Reports.categoryMetricsCollector()
    ));
```

Ở đây `Reports` là lớp chứa các phương thức static minh họa. `Collectors.reducing(identity, mapper, op)` dùng:

1. `identity` là thống kê rỗng.
2. `mapper` đổi mỗi `SaleLine` thành `CategoryMetrics` của một dòng.
3. `op` gộp hai thống kê với kiểm tra tràn.

Bất biến tổng thể với dữ liệu mẫu:

```text
book:
  lineCount  = 2
  units      = 3
  revenueVnd = 320000

pen:
  lineCount  = 1
  units      = 3
  revenueVnd = 30000
```

Vì các record là immutable và phép gộp không sửa đối số, ta không cần chia sẻ một `HashMap` bên ngoài Stream. Dù vậy, **`Math.addExact` có thể ném exception**, và kết quả sau overflow không phải một báo cáo thành công; cần hợp đồng lỗi.

### 25.5. Lưu ý khi dùng `reducing` và song song

Để phép gộp lành mạnh trong parallel stream, nó phải có **phần tử đơn vị** và **tính kết hợp** trong miền dữ liệu hợp lệ. Cộng số nguyên toán học có tính kết hợp, nhưng với `Math.addExact`, nếu kết quả tổng hợp đi qua vùng tràn ở một cách nhóm nhất định, phép xử lý có thể ném exception. Với dữ liệu doanh thu/số lượng **không âm** và tổng cuối không vượt long, mọi tổng từng phần cũng không vượt tổng cuối, nên có thể tránh tình huống này; với dữ liệu có giá trị âm và dương lớn bù trừ, thứ tự nhóm có thể ảnh hưởng việc có bị ném overflow ở trung gian.

Nếu yêu cầu tổng chính xác, có âm/dương lớn hoặc tổng có thể vượt long, dùng `BigInteger`/`BigDecimal` thay vì dựa vào `Math.addExact` trong một phép gộp song song không kiểm soát thứ tự.

## 26. Viết custom Collector khi có nhiều đại lượng và cần một accumulator hiệu quả

Khi nhiều trường thống kê không diễn đạt gọn bằng `summarizing`/`teeing`, có thể tạo collector riêng. Cần hiểu rõ hợp đồng accumulator và combiner.

Ví dụ dưới đây tạo accumulator mutable **chỉ bên trong collector**, sau đó chuyển sang record kết quả:

```java
import java.util.stream.Collector;

final class MetricsAccumulator {
    private long lineCount;
    private long units;
    private long revenueVnd;

    void accept(SaleLine line) {
        long lineRevenue = Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceVnd()
        );

        lineCount = Math.addExact(lineCount, 1L);
        units = Math.addExact(units, (long) line.quantity());
        revenueVnd = Math.addExact(revenueVnd, lineRevenue);
    }

    MetricsAccumulator merge(MetricsAccumulator other) {
        lineCount = Math.addExact(lineCount, other.lineCount);
        units = Math.addExact(units, other.units);
        revenueVnd = Math.addExact(
            revenueVnd,
            other.revenueVnd
        );

        return this;
    }

    CategoryMetrics finish() {
        return new CategoryMetrics(
            lineCount,
            units,
            revenueVnd
        );
    }
}

static Collector<
    SaleLine, MetricsAccumulator, CategoryMetrics
> metricsCollector() {
    return Collector.of(
        MetricsAccumulator::new,
        MetricsAccumulator::accept,
        MetricsAccumulator::merge,
        MetricsAccumulator::finish
    );
}
```

Sử dụng:

```java
Map<String, CategoryMetrics> report =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Reports.metricsCollector()
    ));
```

**Quan trọng về đồng thời:** Không đánh dấu collector này là `CONCURRENT`, vì một `MetricsAccumulator` không được thiết kế để nhiều luồng cùng cập nhật **cùng một instance**. Khi parallel, Stream có thể dùng nhiều accumulator riêng rồi gọi combiner để gộp theo hợp đồng của collector.

### 26.1. Vì sao phải trả accumulator từ combiner?

`Collector.of` dạng có finisher cần `BinaryOperator<A>`, tức là hai accumulator vào và **trả một accumulator kết quả**. `merge` ở đây sửa `this` để cộng các số liệu của `other` rồi trả `this`. Ta không trả `other` hoặc `null`.

### 26.2. Không tự khai báo `IDENTITY_FINISH`

Finisher ở đây chuyển `MetricsAccumulator` thành `CategoryMetrics`, là **hai kiểu khác nhau**. Không được đánh dấu `IDENTITY_FINISH`. Cờ này chỉ có ý nghĩa khi kết quả cuối chính là accumulator theo hợp đồng và có thể bỏ qua finisher.

### 26.3. So sánh với `Collectors.reducing`

| Tiêu chí | `reducing` record bất biến | Custom collector mutable nội bộ |
| --- | --- | --- |
| Accumulator | Kết hợp tạo record mới | Sửa object được collector sở hữu |
| Độ rõ | Ít mã nếu có hàm gộp đơn giản | Nhiều mã boilerplate hơn |
| Bộ nhớ/cấp phát | Có thể tạo nhiều record trung gian | Có thể giảm cấp phát ở một số tải |
| Rủi ro | Dễ kiểm soát tính thuần của `op` | Phải implement combiner/ownership đúng |
| Khả năng song song | Phụ thuộc phép gộp hợp lệ | Phụ thuộc tính đúng của merge và characteristics |
| Kết quả public | Record bất biến | Record bất biến sau finisher |

Không tạo custom Collector chỉ vì “phong cách tối ưu”; hãy đo tải thực tế và ưu tiên collector chuẩn khi đủ khả năng biểu đạt.

## 27. Tổng tiền chính xác: `BigDecimal` và `reducing`

Khi cần tiền có phần thập phân hoặc tổng vượt giới hạn primitive, `BigDecimal` là một lựa chọn phù hợp. Nó biểu diễn số thập phân chính xác theo cách tạo giá trị, nhưng **chính sách scale và làm tròn** vẫn cần rõ.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Collectors;

record InvoiceLine(BigDecimal amount) {}

List<InvoiceLine> invoice = List.of(
    new InvoiceLine(new BigDecimal("100.10")),
    new InvoiceLine(new BigDecimal("0.20")),
    new InvoiceLine(new BigDecimal("20.00"))
);

BigDecimal total = invoice.stream()
    .collect(Collectors.reducing(
        BigDecimal.ZERO,
        InvoiceLine::amount,
        BigDecimal::add
    ));

// total.compareTo(new BigDecimal("120.30")) == 0
```

`BigDecimal.add` trả giá trị mới; không sửa `left` hoặc `right`. Dùng `new BigDecimal("0.1")` hoặc `BigDecimal.valueOf(0.1)` với chính sách phù hợp; tránh `new BigDecimal(0.1)` nếu bạn kỳ vọng chính xác thập phân `0.1`, vì constructor nhận double mang giá trị nhị phân xấp xỉ.

### 27.1. Khi chia để lấy trung bình

```java
import java.math.RoundingMode;

BigDecimal average = total.divide(
    BigDecimal.valueOf(invoice.size()),
    2,
    RoundingMode.HALF_UP
);
```

Phải kiểm tra `invoice.size() > 0` trước khi chia. Quy tắc `HALF_UP` và scale 2 chỉ là ví dụ; nghiệp vụ có thể yêu cầu `HALF_EVEN`, làm tròn tới 0 chữ số hoặc lưu một tỷ lệ chưa làm tròn.

### 27.2. Weighted average không phải averagingLong của đơn giá

Giả sử một dòng có 100 sản phẩm giá 1 và một dòng có 1 sản phẩm giá 100. Trung bình **theo dòng** là `(1+100)/2=50.5`, còn giá bình quân **theo số lượng** là `(100×1 + 1×100)/101≈1.9802`.

Ta cần:

```text
weightedAverage =
    sum(quantity * unitPrice)
    -------------------------
          sum(quantity)
```

Với tiền, dùng `BigDecimal`/`BigInteger` và chính sách chia rõ. Không thay bằng `averagingLong(Line::unitPrice)`.

## 28. Nguồn dữ liệu rỗng, giá trị thiếu và thống kê có ý nghĩa

Khi tổng hợp dữ liệu, ba trạng thái thường bị nhầm:

1. **Không có bản ghi.**
2. **Có bản ghi, nhưng các giá trị đều bằng 0.**
3. **Có bản ghi, nhưng có giá trị không hợp lệ hoặc bị thiếu.**

`averaging*` trả `0.0` cho trường hợp (1) và cũng có thể trả `0.0` cho (2). Nếu các bản ghi bị lọc bỏ trước khi tổng hợp, trường hợp (3) có thể bị ẩn.

### 28.1. Thiết kế kiểu báo cáo bảo toàn trạng thái rỗng

```java
import java.util.OptionalDouble;

record MeanReport(
    long count,
    OptionalDouble average
) {}

static MeanReport measure(List<Measurement> input) {
    return input.stream().collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.averagingDouble(Measurement::value),
        (count, mean) -> new MeanReport(
            count,
            count == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of(mean)
        )
    ));
}
```

`MeanReport` giúp UI thể hiện “chưa có số liệu” mà không phải suy đoán từ số 0.

### 28.2. Không dùng `filter(Objects::nonNull)` khi cần báo lỗi dữ liệu

Có thể lọc null để bỏ qua nếu hợp đồng cho phép:

```java
List<Integer> withNull = java.util.Arrays.asList(
    2, null, 5
);

long sumIgnoringMissing = withNull.stream()
    .filter(java.util.Objects::nonNull)
    .collect(Collectors.summingLong(Integer::longValue));

// 7
```

Nhưng điều này đã **đổi ý nghĩa tập dữ liệu** từ 3 bản ghi thành 2 giá trị. Nếu null là lỗi nhập liệu, cần báo lỗi/đếm thiếu hoặc từ chối batch thay vì âm thầm tính tiếp.

### 28.3. Mapper có tác dụng phụ có thể gây sai số liệu

```java
// Không nên đưa I/O hoặc sửa state chia sẻ vào mapper:
long total = sales.parallelStream()
    .collect(Collectors.summingLong(line -> {
        audit(line); // Ví dụ minh họa rủi ro.
        return line.amountVnd();
    }));
```

Với pipeline song song, side effect có thể xảy ra theo thứ tự không xác định, và khi lỗi giữa chừng, một phần hiệu ứng đã xảy ra. **Tách audit khỏi hàm biến đổi số liệu** để các phép thống kê có ngữ nghĩa dễ kiểm chứng.

## 29. Collector, tính kết hợp và dữ liệu song song

Một phép tổng hợp được chia nhỏ thường cần:

```text
gộp(gộp(A, B), C)
      =
gộp(A, gộp(B, C))
```

Đây là **tính kết hợp** (*associativity*). Với collector có combiner tự tạo, nó là một điều kiện nền để kết quả không phụ thuộc cách Stream chia tác vụ.

### 29.1. Ví dụ phép gộp số nguyên

Tổng số nguyên toán học có phần tử đơn vị là 0:

```text
0 + x = x
x + 0 = x
(a + b) + c = a + (b + c)
```

Trong Java, phải nhớ `int`/`long` có giới hạn. Với phép cộng có tràn kiểu nguyên theo mô-đun, kết quả máy vẫn có những tính chất đại số nhất định nhưng **không còn là tổng nghiệp vụ chính xác**. Với `Math.addExact`, một thứ tự kết hợp có thể ném lỗi do tràn trung gian, nên phải giới hạn miền hoặc chọn kiểu chính xác hơn.

### 29.2. Ví dụ `double`

Phép cộng double không kết hợp tuyệt đối về mặt bitwise. Kết quả của `summingDouble` hoặc `averagingDouble` có thể thay đổi chút ít theo thứ tự gộp trong parallel stream. Điều này không nhất thiết là bug, nhưng cần có **tolerance** khi kiểm thử số liệu đo.

### 29.3. Không tự chia sẻ accumulator giữa worker

```java
// Không nên:
java.util.Map<String, Long> totals =
    new java.util.HashMap<>();

sales.parallelStream().forEach(line ->
    totals.merge(
        line.category(),
        line.amountVnd(),
        Long::sum
    )
);
```

`HashMap` thường không an toàn cho cập nhật đồng thời. Cách dùng `Collectors.groupingBy`/`groupingByConcurrent` theo đúng contract thường phù hợp hơn. Nhưng `groupingByConcurrent` có các đặc tính và yêu cầu riêng; nó không tự biến mọi downstream collector hoặc dữ liệu mutable thành bất biến.

### 29.4. `groupingByConcurrent` và `groupingBy` khác nhau

`groupingByConcurrent` tạo một `ConcurrentMap` và là collector concurrent, unordered theo hợp đồng phù hợp. Nó có thể giúp một số bài toán parallel có nhiều nhóm, nhưng:

- Không bảo đảm thứ tự gặp như một `LinkedHashMap` tuần tự.
- Overhead đồng bộ và phân tán khóa ảnh hưởng hiệu năng.
- Downstream collector và merge phải được Stream quản lý theo hợp đồng; đừng tự cập nhật một accumulator lấy từ Map ở ngoài quá trình collect.
- Có nhiều cạnh tranh trên ít khóa (hot keys) có thể làm hiệu năng kém.

Nếu không có nhu cầu parallel hoặc kết quả cần thứ tự ổn định, `groupingBy` thường dễ suy luận hơn.

## 30. Những giá trị trung bình khác nhau trong cùng một báo cáo

Từ các dòng `SaleLine`, có ít nhất bốn đại lượng dễ bị gọi chung là “trung bình”:

| Tên chính xác | Công thức | Ý nghĩa |
| --- | --- | --- |
| Số lượng trung bình mỗi dòng | Tổng quantity / số dòng | Mức hàng mỗi dòng |
| Doanh thu trung bình mỗi dòng | Tổng revenue / số dòng | Giá trị dòng |
| Số lượng trung bình mỗi đơn | Tổng quantity / số đơn duy nhất | Mức hàng mỗi order |
| Đơn giá bình quân theo số lượng | Tổng quantity × price / tổng quantity | Giá thực bình quân mỗi đơn vị |

`averagingInt(Line::quantity)` chỉ làm **loại đầu**. Nó không biết “mỗi order” là gì và không tự tính weighted average.

### 30.1. Một phép thống kê phải khai báo đơn vị mẫu

Nếu đơn hàng gồm nhiều dòng, `counting()` sau `groupingBy(Line::category)` cho **số dòng**, không cho số đơn. Để đếm đơn duy nhất theo category:

```java
Map<String, Long> distinctOrdersPerCategory =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Collectors.mapping(
            SaleLine::orderId,
            Collectors.collectingAndThen(
                Collectors.toSet(),
                set -> (long) set.size()
            )
        )
    ));
```

`toSet` loại trùng theo `String.equals` của ID, rồi đếm kích thước Set. Cần bảo đảm `orderId` đã được chuẩn hóa và không null theo hợp đồng. Nếu dữ liệu cực lớn, cách lưu Set các ID có thể tốn bộ nhớ; cần cân nhắc cách truy vấn/aggregation ở tầng lưu trữ.

## 31. Kiểm thử collector theo bất biến thay vì theo thứ tự Map ngẫu nhiên

Kiểm thử nên bảo vệ **hợp đồng số liệu** trước khi bảo vệ cách implementation duyệt Stream.

### 31.1. Tổng count theo nhóm bằng số dòng

Nếu mỗi dòng thuộc đúng một nhóm:

```java
Map<String, Long> counts = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.counting()
    ));

long groupedTotal = counts.values().stream()
    .mapToLong(Long::longValue)
    .sum();

// groupedTotal == sales.size().
```

Với số liệu quá lớn, phép tổng long có thể tràn; trong test miền nhỏ, bất biến trên có ý nghĩa rõ.

### 31.2. Tổng revenue theo nhóm bằng tổng revenue toàn nguồn

```java
Map<String, Long> revenue = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountVnd)
    ));

long groupedRevenue = revenue.values().stream()
    .mapToLong(Long::longValue)
    .sum();

long directRevenue = sales.stream()
    .mapToLong(Sale::amountVnd)
    .sum();

// groupedRevenue == directRevenue trong dữ liệu mẫu.
```

Nếu có overflow, hai số có thể cùng sai; một bất biến đúng trong miền số nhỏ **không chứng minh** tổng đã an toàn với mọi đầu vào.

### 31.3. `summarizingInt` có các quan hệ nội bộ

Với một thống kê không rỗng:

```text
count ≥ 1

min ≤ max

sum = tổng giá trị của nguồn theo miền số đã chọn

average ≈ sum / count
```

Dấu gần đúng quan trọng khi average được trả bằng double. Nếu mọi giá trị nguyên nhỏ, nhiều phép thử có thể chính xác; với số lớn nên dùng sai số phù hợp.

### 31.4. Test nguồn rỗng

```java
var emptyStats = List.<Sale>of().stream()
    .collect(Collectors.summarizingInt(Sale::quantity));

// count = 0
// sum = 0
// average = 0.0
// min/max là giá trị sentinel, không hiển thị như số liệu hợp lệ.
```

### 31.5. Test số thực bằng tolerance

```java
double actual = measurements.stream()
    .collect(Collectors.averagingDouble(Measurement::value));

double expected = 1.5;

boolean closeEnough =
    Math.abs(actual - expected) < 1e-12;

// true trong dữ liệu ví dụ.
```

Nếu actual/expected có thể là `NaN` hoặc vô cực, phép so sánh tolerance cần được thiết kế riêng; không áp dụng mù quáng.

### 31.6. Test nhóm chưa có dữ liệu sau filtering

Dùng dữ liệu `payments` từ phần 22: `"book"` có các dòng chưa paid. Kiểm tra rằng downstream `filtering(..., summingLong(...))` tạo nhóm `"book"` với `0L`, trong khi lọc trước `groupingBy` không tạo nhóm đó.

## 32. Những sai lầm phổ biến

### Sai lầm 1 — Nghĩ `counting` là đếm giá trị phân biệt

`counting` đếm mọi phần tử đi qua pipeline; muốn distinct phải có định nghĩa bằng nhau và phép toán thích hợp.

### Sai lầm 2 — Tưởng `summingLong` không thể tràn

`long` lớn hơn `int` nhưng không vô hạn. Tính tiền hoặc đếm khổng lồ cần miền, kiểm tra hoặc kiểu số chính xác hơn.

### Sai lầm 3 — Dùng `summingDouble` cho tiền vì dễ chia

Floating-point nhị phân không bảo đảm mọi giá trị thập phân được biểu diễn chính xác. Dùng giá trị nguyên đơn vị/BigDecimal theo chính sách kế toán.

### Sai lầm 4 — Xem average rỗng bằng 0 là “có số liệu 0”

`averaging*` trả 0.0 khi không có phần tử. Nếu trạng thái rỗng quan trọng, giữ count/Optional.

### Sai lầm 5 — Xem min/max sentinel là dữ liệu thật

`IntSummaryStatistics` rỗng có min/max khởi tạo đặc biệt. Luôn kiểm tra count.

### Sai lầm 6 — Nhầm số dòng với tổng số lượng

`counting()` và `summingInt(Line::quantity)` trả hai đại lượng khác nhau. Tên metric phải ghi rõ đơn vị.

### Sai lầm 7 — Trung bình đơn giá theo dòng thành giá bình quân theo sản lượng

Weighted average cần tổng trọng số và tổng giá trị có trọng số, không phải trung bình số học của các mức giá.

### Sai lầm 8 — Giả định kết quả `groupingBy` luôn đúng thứ tự nhập

Map mặc định không cam kết thứ tự duyệt; chọn Map factory hoặc sort đầu ra theo hợp đồng.

### Sai lầm 9 — Lọc trước nhóm rồi hỏi vì sao nhóm 0 biến mất

`stream.filter` có thể loại bỏ hoàn toàn category. Downstream `Collectors.filtering` giữ category nhưng downstream có thể nhận zero phần tử.

### Sai lầm 10 — Coi `IntSummaryStatistics` là immutable

Nó có `accept`/`combine`. Nếu API cần snapshot, chuyển sang record mới không chứa tham chiếu mutable.

### Sai lầm 11 — Dùng `teeing` cho mọi thứ

`summarizingInt/Long/Double` thường dễ đọc hơn khi chỉ thống kê một mapper; nhiều lớp teeing lồng nhau làm tăng độ phức tạp.

### Sai lầm 12 — Dùng custom collector không có combiner đúng

Collector dùng trong Stream song song phải gộp các accumulator mà không làm mất hoặc nhân đôi dữ liệu. Đừng đánh dấu `CONCURRENT` hoặc `IDENTITY_FINISH` khi implementation không thỏa điều kiện.

### Sai lầm 13 — Mapper ghi log/DB rồi dựa vào số lần gọi

Tác dụng phụ trong callback dễ bị ảnh hưởng bởi song song, exception hoặc thay đổi pipeline. Tách quyết định thống kê và I/O.

### Sai lầm 14 — Bỏ qua NaN, Infinity và null

Cần validation hoặc chính sách lọc có chủ đích. Sự im lặng của collector không đồng nghĩa dữ liệu hợp lệ.

### Sai lầm 15 — Dùng collect để che lỗi nguồn I/O

Nếu database hoặc file thất bại, collector không thể tự chuyển thành báo cáo “zero”. Lỗi nguồn phải có kênh xử lý riêng và không được làm sai số liệu.

## 33. Bài tập thực hành

### Bài 1 — Phân biệt counting và summing

Cho ba dòng sản phẩm với số lượng `2,3,1`. Viết hai phép:

- Đếm số dòng.
- Tính tổng số lượng.

Giải thích vì sao hai kết quả lần lượt là `3` và `6`.

### Bài 2 — Tính ba loại trung bình

Từ `sales` ở phần 1, tính:

- Trung bình số lượng mỗi dòng.
- Trung bình doanh thu mỗi dòng.
- Trung bình doanh thu theo **danh mục**.

Giải thích tại sao phép thứ ba cần `groupingBy` thay vì chỉ gọi `averagingLong` một lần trên toàn nguồn.

### Bài 3 — Kiểm tra nguồn rỗng

Tạo `Stream.<Sale>empty()` và áp dụng `counting`, `summingLong`, `averagingLong` và `summarizingLong`. Ghi rõ kết quả khi rỗng và lý do không nên hiển thị `getMin()`/`getMax()` nếu count = 0.

### Bài 4 — Thống kê sản lượng với `summarizingInt`

Dùng `Collectors.summarizingInt(Sale::quantity)` và trả count/sum/min/max/average. Sau đó viết phiên bản `IntStream.summaryStatistics()` để so sánh tính dễ đọc.

### Bài 5 — Group bằng `counting`

Tạo `Map<String,Long>` đếm số dòng theo danh mục. Thêm một danh mục mới với hai dòng và kiểm tra số nhóm, số dòng tổng.

### Bài 6 — Group bằng `summingLong`

Tính tổng doanh thu theo category. Kiểm tra bất biến:

```text
sum(revenueByCategory.values())
    =
sum(allLines.amountVnd)
```

Nêu điều kiện miền số để đẳng thức phản ánh **đúng số tiền**.

### Bài 7 — Downstream filtering

Từ `payments` ở phần 22, so sánh:

1. Lọc paid trước `groupingBy`.
2. Dùng `groupingBy(..., filtering(Payment::paid, summingLong(...)))`.

Giải thích vì sao một Map không có khóa `book` nhưng Map kia có `book → 0`.

### Bài 8 — `partitioningBy`

Tạo `Map<Boolean,Long>` đếm ticket đã giải quyết/chưa giải quyết. Thử trường hợp mọi ticket đã giải quyết và chứng minh Map vẫn có khóa false với giá trị zero.

### Bài 9 — Kết hợp `teeing`

Viết record `CountAndSum(long count, long total)`. Thu hai collector `counting` và `summingLong` rồi hợp nhất. Sau đó bọc trong `groupingBy` để có báo cáo theo category.

### Bài 10 — Snapshot bất biến

Biến một `IntSummaryStatistics` thành record có `OptionalInt min/max` như phần 14. Kiểm tra rằng trên danh sách rỗng, hai Optional rỗng và không lộ sentinel.

### Bài 11 — Tràn số nguyên

Viết ví dụ `summingInt` với `Integer.MAX_VALUE` và `1`. Giải thích điều xảy ra. Chọn cách dùng `summingLong` hoặc phép cộng exact cho yêu cầu không được tràn.

### Bài 12 — BigDecimal cho tiền

Tổng ba số thập phân `100.10`, `0.20`, `20.00` bằng `Collectors.reducing`. Sau đó chia cho số dòng và làm tròn 2 chữ số. Giải thích vì sao không dùng `new BigDecimal(0.1)` khi cần giá trị decimal `0.1` chính xác.

### Bài 13 — Weighted average

Có hai loại sản phẩm: 100 đơn vị giá `1` và 1 đơn vị giá `100`. Tính trung bình giá theo **dòng** và **sản lượng**, giải thích vì sao khác nhau.

### Bài 14 — Collector tự tạo

Từ phần 26, viết lại `MetricsAccumulator` với `accept`, `merge` và `finish`. Giải thích vì sao không gắn `CONCURRENT` và vì sao combiner trả accumulator.

### Bài 15 — Sai số floating-point

Dùng các giá trị `1e16`, `-1e16` và `1.0` để quan sát việc thay đổi thứ tự cộng. Nêu những kiểm thử nào phải dùng tolerance, và khi nào cần decimal.

### Bài 16 — Kiểm thử phương án song song

Chạy một phép thống kê nguyên trong miền an toàn ở cả `stream()` và `parallelStream()`. Kiểm tra kết quả theo nội dung. Sau đó giải thích vì sao kiểm thử tương đương bitwise không hợp lý cho mọi phép cộng `double`.

### Bài 17 — Thiết kế báo cáo có dữ liệu thiếu

Một tập cảm biến có giá trị null hoặc NaN. Đề xuất một kiểu `Report` chứa `validCount`, `invalidCount` và `OptionalDouble mean`. Phân biệt chính sách từ chối cả lô với chính sách bỏ qua giá trị lỗi.

### Bài 18 — Chọn thuật toán phù hợp

Một hệ thống chỉ cần tổng doanh thu, không cần count/min/max. Hãy chọn giữa:

- `summingLong`.
- `mapToLong(...).sum()`.
- `summarizingLong`.
- Custom collector.

Giải thích lựa chọn trong trường hợp chỉ cần báo cáo cuối và trong trường hợp phải lồng `groupingBy`.

## 34. Câu hỏi tự đánh giá

1. `Collectors.counting()` trả kiểu gì?
2. `Stream.count()` và `Collectors.counting()` có cùng vai trò ở mọi vị trí sử dụng không?
3. `summingInt` nhận mapper kiểu nào và trả kết quả kiểu nào?
4. Khi nào nên chọn `summingLong` thay `summingInt`?
5. `summingLong` có tự phát hiện tràn không?
6. `summingDouble` có thể cho kết quả khác nhau theo thứ tự cộng vì sao?
7. `NaN` ảnh hưởng phép tổng và trung bình thế nào?
8. Tại sao `averagingInt` trả Double?
9. `averagingLong` trên nguồn rỗng trả giá trị gì?
10. Vì sao kết quả average 0.0 chưa đủ chứng minh có dữ liệu 0?
11. `summarizingInt` cung cấp những đại lượng nào?
12. `IntSummaryStatistics.getSum()` có kiểu gì?
13. `IntSummaryStatistics.getMin()` trên nguồn rỗng có ý nghĩa nghiệp vụ không?
14. `LongSummaryStatistics` có thể bị sửa sau khi collect không?
15. Vì sao cần `collectingAndThen` khi muốn trả snapshot bất biến?
16. `IntStream.summaryStatistics()` khác `Collectors.summarizingInt` về vị trí sử dụng thế nào?
17. `groupingBy(classifier, downstream)` áp dụng downstream cho dữ liệu nào?
18. Vì sao `groupingBy(..., counting())` trả `Map<K,Long>`?
19. Tại sao kết quả Map của `groupingBy` không nên được giả định có thứ tự?
20. `TreeMap::new` và `LinkedHashMap::new` thay đổi điều gì?
21. `partitioningBy` có những khóa nào nếu một nhánh không có phần tử?
22. `mapping` giúp xử lý trường hợp nào, và khi nào dư thừa?
23. `Collectors.filtering` ở downstream khác `Stream.filter` ở upstream ở đâu?
24. `teeing` nhận bao nhiêu collector con và kết quả được hợp nhất thế nào?
25. Tại sao `teeing` count + mean có thể giúp phân biệt rỗng?
26. Khi nào nên dùng `summarizingLong` hơn nhiều tầng `teeing`?
27. Vì sao average theo dòng không đồng nghĩa average theo đơn hàng?
28. Weighted average cần tổng những đại lượng nào?
29. `BigDecimal` giúp gì và vẫn cần chính sách nào khi chia?
30. Tại sao tiền không nên mặc định dùng double?
31. Một custom Collector cần supplier, accumulator, combiner, finisher có vai trò gì?
32. Khi nào được phép khai báo `IDENTITY_FINISH`?
33. Vì sao collector mutable ví dụ không nên khai báo `CONCURRENT`?
34. Tính kết hợp quan trọng như thế nào trong parallel stream?
35. `groupingByConcurrent` đánh đổi điều gì về thứ tự và đồng bộ?
36. Vì sao callback có I/O làm khó tính đúng đắn của phép thống kê?
37. Với dữ liệu thiếu, nên báo count như thế nào?
38. Các bất biến tổng nhóm nào đáng kiểm thử?
39. Vì sao chỉ so sánh average bằng `==` có thể không phù hợp?
40. Khi nào việc tự tạo Collector phức tạp hơn giá trị nó mang lại?

## 35. Tổng kết: một collector đúng phải giữ đúng ý nghĩa đại lượng

Các công cụ cần ghi nhớ:

```text
counting()         → Long
summingInt(f)      → Integer
summingLong(f)     → Long
summingDouble(f)   → Double
averagingInt(f)    → Double
averagingLong(f)   → Double
averagingDouble(f) → Double

summarizingInt(f)    → IntSummaryStatistics
summarizingLong(f)   → LongSummaryStatistics
summarizingDouble(f) → DoubleSummaryStatistics
```

`counting` trả **số phần tử**, `summing` trả **tổng của mapper**, `averaging` trả **trung bình trên các phần tử được nhận**, và `summarizing` gom **count/sum/min/max/average** trong một thống kê. Những collector này có thể làm downstream của `groupingBy`/`partitioningBy`, được biến đổi qua `mapping`/`filtering` hoặc kết hợp bằng `teeing` khi cần nhiều chỉ số.

Về tư duy lập trình hàm, lợi ích lớn của Collector là **tách ý định tổng hợp khỏi cách quản lý accumulator**, cho phép hợp thành các phép biến đổi dữ liệu mà không tự chia sẻ biến tổng mutable ở bên ngoài Stream. Tuy nhiên, vẫn phải xác định **đơn vị mẫu, cách nhóm, thứ tự, giá trị rỗng, quy tắc tràn số, sai số floating-point và giới hạn tác dụng phụ**.

**Năng lực quan trọng nhất:** không chỉ viết đúng `Collectors.summingLong` hay `averagingDouble`, mà còn chứng minh rằng **con số được tính là chính con số nghiệp vụ cần hỏi** — với kiểu kết quả, chính sách dữ liệu thiếu, độ chính xác và bất biến rõ ràng.
