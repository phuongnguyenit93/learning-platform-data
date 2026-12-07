# partitioningBy để tách dữ liệu theo điều kiện

Trong một chương trình xử lý dữ liệu, ta thường phải chia một danh sách thành **hai nhóm dựa trên cùng một câu hỏi đúng/sai**: đơn hàng đã thanh toán và chưa thanh toán, giao dịch vượt hạn mức và không vượt hạn mức, bài kiểm tra đạt và chưa đạt, hoặc bản ghi có thể xử lý và cần xem xét. Ta có thể viết hai phép `filter` riêng biệt, nhưng cách đó làm người đọc phải liên hệ hai điều kiện với nhau và có thể phải duyệt lại nguồn dữ liệu.

Java Stream API cung cấp `Collectors.partitioningBy` để diễn đạt trực tiếp thao tác này. Nó nhận một `Predicate<T>` và thu các phần tử thành một `Map<Boolean, ...>`: khóa `true` chứa những phần tử thỏa điều kiện, khóa `false` chứa những phần tử không thỏa. Khi truyền thêm một **downstream collector**, mỗi nhóm không nhất thiết là danh sách mà còn có thể là số lượng, tổng tiền, tập mã, thống kê hoặc một cấu trúc tổng hợp khác.

Bài thuộc chương **Collector** trong module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là hiểu `partitioningBy` như một phép **phân hoạch nhị phân**, liên hệ với hàm bậc cao, `Predicate`, hàm thuần, phép gấp (*fold/reduce*) và đánh đổi bộ nhớ. Bạn sẽ biết chọn giữa `partitioningBy`, `filter` và `groupingBy`, hiểu bảo đảm về hai khóa Boolean, thiết kế downstream đúng nghĩa nghiệp vụ và tránh phụ thuộc vào tác dụng phụ hoặc thứ tự thực thi callback.

> **Ý chính:** `partitioningBy(predicate)` chia mọi phần tử thành hai phía của **cùng một điều kiện**, trả về một Map có **cả khóa `true` và `false`** ngay cả khi một phía rỗng. `partitioningBy(predicate, downstream)` giữ cách phân chia đó, nhưng thay đổi **cách tổng hợp dữ liệu bên trong mỗi phía**.

## 1. Bài toán: một tập dữ liệu, hai nhóm loại trừ nhau

Giả sử hệ thống bán hàng cần xử lý các đơn hàng theo trạng thái thanh toán. Ta dùng một mô hình dữ liệu đơn giản, với số tiền được lưu bằng `long` theo đơn vị nhỏ nhất để tránh dùng số thực dấu phẩy động cho tiền.

~~~java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

record Order(
        String id,
        String customerId,
        long amountCents,
        boolean paid
) {
    Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(customerId, "customerId");
        if (id.isBlank() || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "Mã đơn và mã khách không được rỗng");
        }
        if (amountCents < 0) {
            throw new IllegalArgumentException(
                    "Số tiền không được âm");
        }
    }
}

List<Order> orders = List.of(
        new Order("O-101", "C-A", 120_000L, true),
        new Order("O-102", "C-B",  80_000L, false),
        new Order("O-103", "C-A",  50_000L, true),
        new Order("O-104", "C-C",       0L, false),
        new Order("O-105", "C-A", 200_000L, false)
);
~~~

Đây là danh sách mẫu sẽ được tái sử dụng trong các ví dụ tiếp theo. Các đoạn sau giả định đã có khai báo `Order`, biến `orders` và các import cần thiết; có thể đặt các đoạn thực thi trong `main` hoặc một phương thức Java 17+.

Bài toán: tạo **một kết quả** chứa cả đơn đã thanh toán và chưa thanh toán.

~~~java
Map<Boolean, List<Order>> byPayment = orders.stream()
        .collect(Collectors.partitioningBy(Order::paid));

System.out.println(
        byPayment.get(true).stream().map(Order::id).toList()
);
// [O-101, O-103]

System.out.println(
        byPayment.get(false).stream().map(Order::id).toList()
);
// [O-102, O-104, O-105]
~~~

`Order::paid` là một *method reference*, tương đương với `order -> order.paid()`. Cả hai có kiểu phù hợp với `Predicate<Order>`: nhận một `Order` và trả `boolean`.

Ta không phải viết `if` trong một vòng lặp để tự duy trì hai danh sách. Ý định được đặt ngay trong biểu thức: **phân nhóm theo đúng/sai của điều kiện đã thanh toán**.

## 2. Định nghĩa và hai overload quan trọng

Trong `java.util.stream.Collectors`, có hai overload chính:

~~~java
static <T> Collector<T, ?, Map<Boolean, List<T>>>
partitioningBy(Predicate<? super T> predicate);

static <T, D, A> Collector<T, ?, Map<Boolean, D>>
partitioningBy(
        Predicate<? super T> predicate,
        Collector<? super T, A, D> downstream
);
~~~

Đây là **chữ ký khái quát** để giải thích kiểu; khi dùng, gọi `Collectors.partitioningBy(...)` chứ không tự cài lại hai phương thức này.

Tham số:

- `T`: kiểu phần tử nguồn, chẳng hạn `Order`.
- `Predicate<? super T>`: điều kiện phân loại, trả `true` hoặc `false` cho từng phần tử.
- `D`: kiểu kết quả của **mỗi phân vùng** khi dùng downstream collector.
- `A`: kiểu tích lũy nội bộ của downstream collector; thường không cần khai báo tại nơi gọi.
- Kết quả: `Map<Boolean, List<T>>` khi không có downstream, hoặc `Map<Boolean, D>` khi có downstream.

Phép thu thập được kích hoạt bởi **terminal operation** `collect(...)`. `partitioningBy` tạo một đối tượng Collector mô tả cách tổng hợp; không phải một phép trung gian trả `Stream` mới.

~~~java
import java.util.function.Predicate;
import java.util.stream.Collectors;

Predicate<Order> isPaid = Order::paid;

Map<Boolean, List<Order>> result = orders.stream()
        .collect(Collectors.partitioningBy(isPaid));
~~~

Nếu trước `collect` có các bước `filter`, `map` hay `flatMap`, `partitioningBy` chỉ nhìn thấy **những phần tử đi tới collector** và áp dụng predicate trên kiểu phần tử tại thời điểm đó.

## 3. Mô hình toán học: phân hoạch theo một mệnh đề

Với tập hoặc dãy đầu vào \(X\) và mệnh đề \(p:X\rightarrow\{\text{false},\text{true}\}\), ta có:

\[
X_{\text{true}}=\{x\in X\mid p(x)\},\qquad
X_{\text{false}}=\{x\in X\mid \neg p(x)\}.
\]

Hai nhóm có tính chất:

\[
X_{\text{true}}\cap X_{\text{false}}=\varnothing,\qquad
X_{\text{true}}\cup X_{\text{false}}=X.
\]

Hiểu theo **số lần xuất hiện** trong một dãy hoặc danh sách, mỗi phần tử đầu vào được đặt vào đúng một phía theo kết quả predicate. Nếu danh sách có hai đối tượng bằng nhau về giá trị, `partitioningBy(...)` với downstream `toList()` vẫn giữ **hai lượt xuất hiện**, không tự loại trùng.

~~~text
orders
   |
   | paid(order)?
   |
   +---- true  ----> [O-101, O-103]
   |
   +---- false ----> [O-102, O-104, O-105]
                           |
                           v
                 Map<Boolean, List<Order>>
~~~

Về **encounter order**, trên Stream tuần tự có thứ tự như `List.stream()`, các kết quả `toList` thông thường giữ thứ tự gặp phần tử trong từng phân vùng. Tuy nhiên, **thứ tự lặp qua hai khóa Map** không được bảo đảm: không viết logic dựa vào giả định `false` luôn được lặp trước `true`, hoặc ngược lại.

Mô hình phân hoạch đòi hỏi predicate thực sự diễn đạt một câu hỏi xác định cho phần tử. Nếu predicate đọc trạng thái toàn cục luôn thay đổi, thì “tập thỏa điều kiện” không còn là một định nghĩa ổn định, và khả năng suy luận bằng luật tập hợp suy yếu.

## 4. Bảo đảm quan trọng: luôn có cả `true` và `false`

Khác biệt dễ bỏ qua nhất của `partitioningBy` là **Map kết quả luôn có hai ánh xạ cho hai khóa Boolean**, kể cả khi một nhóm không chứa phần tử.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, List<Integer>> onlyPositive = List.of(2, 4, 6)
        .stream()
        .collect(Collectors.partitioningBy(n -> n > 0));

System.out.println(onlyPositive.containsKey(true));  // true
System.out.println(onlyPositive.containsKey(false)); // true
System.out.println(onlyPositive.get(false));         // []
~~~

Ngay cả với Stream rỗng:

~~~java
Map<Boolean, List<String>> empty = List.<String>of()
        .stream()
        .collect(Collectors.partitioningBy(
                s -> s.length() > 3
        ));

System.out.println(empty.keySet().size()); // 2
System.out.println(empty.get(true));       // []
System.out.println(empty.get(false));      // []
~~~

Điều này cho phép biểu diễn trực tiếp hai phía mà không phải tự chèn khóa thiếu sau khi thu thập.

Tuy nhiên, cần phân biệt **hai khóa luôn hiện diện** với **tính thay đổi được của Map**. Tài liệu `Collectors` không cam kết một loại Map cụ thể, khả năng sửa, khả năng tuần tự hóa hoặc tính an toàn luồng của Map kết quả. Đừng xây logic sản phẩm dựa trên lớp triển khai nội bộ của JDK.

### Khi downstream trả kết quả khác danh sách

Sự bảo đảm hai khóa vẫn có hiệu lực khi dùng overload có downstream. Nhưng kết quả của một nhóm rỗng phụ thuộc **downstream collector**: `counting()` cho `0L`; `toList()` cho danh sách rỗng; `maxBy(...)` cho `Optional.empty()`; `summarizingLong(...)` cho thống kê có `count = 0`.

Vì thế, “hai khóa có mặt” **không đồng nghĩa** mọi downstream sẽ trả cùng một giá trị mặc định.

## 5. So sánh với hai lần `filter`

Một cách khác để tách dữ liệu là:

~~~java
List<Order> paidOrders = orders.stream()
        .filter(Order::paid)
        .toList();

List<Order> unpaidOrders = orders.stream()
        .filter(order -> !order.paid())
        .toList();
~~~

Cách này hợp lệ khi nguồn có thể tạo Stream mới. Tuy nhiên, nó có hai ý cần cân nhắc:

1. Với nguồn `List`, có **hai pipeline**, và thông thường phải duyệt dữ liệu cho mỗi phép lọc.
2. Với nguồn chỉ duyệt một lần, như một Stream đọc tệp, không thể gọi hai terminal operations trên **cùng đối tượng Stream**.

`partitioningBy` diễn đạt hai phía trong **một phép thu thập**:

~~~java
Map<Boolean, List<Order>> both = orders.stream()
        .collect(Collectors.partitioningBy(Order::paid));
~~~

| Nhu cầu | `filter` | `partitioningBy` |
| --- | --- | --- |
| Chỉ cần nhóm thỏa điều kiện | Phù hợp và trực tiếp | Có thể tạo dư nhóm còn lại |
| Cần cả hai nhóm | Viết hai phép lọc hoặc vòng lặp riêng | Diễn đạt trong một collector |
| Có nguồn chỉ dùng một lần | Một pipeline lọc tiêu thụ nguồn | Một pipeline tạo cả hai kết quả |
| Cần giữ mọi phần tử vào đúng một nhóm | Phải bảo đảm hai điều kiện là phủ định của nhau | Có sẵn hai nhánh từ cùng predicate |
| Chỉ cần một kết quả sớm | `filter(...).findFirst()` có thể dừng sớm | `partitioningBy` với `toList` thu thập toàn bộ phần tử đến collector |
| Cần đếm/tổng hợp cho cả hai nhóm | Hai lần xử lý hoặc thiết kế khác | Truyền downstream collector |

Nếu chỉ cần **một nhóm** và có thể dừng sớm, `filter` thường đơn giản và tiết kiệm hơn. `partitioningBy` không phải cách thay thế máy móc mọi phép `filter`.

## 6. So sánh với `groupingBy`

`Collectors.groupingBy` dùng một hàm phân loại, còn `partitioningBy` là trường hợp chuyên biệt của phân nhóm **theo điều kiện Boolean**.

~~~java
import java.util.Map;
import java.util.List;
import java.util.stream.Collectors;

Map<Boolean, List<Order>> grouped = orders.stream()
        .collect(Collectors.groupingBy(Order::paid));

Map<Boolean, List<Order>> partitioned = orders.stream()
        .collect(Collectors.partitioningBy(Order::paid));
~~~

Với danh sách `orders` có cả đơn đã trả và chưa trả, hai kết quả chứa những nhóm phần tử tương ứng. Nhưng **khi thiếu một phía**, sự khác biệt rất quan trọng.

~~~java
List<Order> allPaid = List.of(
        new Order("O-201", "C-X", 100L, true)
);

var groupedPaid = allPaid.stream()
        .collect(Collectors.groupingBy(Order::paid));

var partitionedPaid = allPaid.stream()
        .collect(Collectors.partitioningBy(Order::paid));

System.out.println(groupedPaid.containsKey(false));     // false
System.out.println(partitionedPaid.containsKey(false)); // true
System.out.println(partitionedPaid.get(false));         // []
~~~

`groupingBy` chỉ tạo nhóm cho các khóa **thực sự xuất hiện** trong nguồn, còn `partitioningBy` luôn tạo cả hai ánh xạ Boolean.

| Tiêu chí | `groupingBy(classifier)` | `partitioningBy(predicate)` |
| --- | --- | --- |
| Hàm đầu vào | `T -> K` | `T -> boolean` |
| Số khóa | Phụ thuộc dữ liệu/phân loại | Chính xác hai khóa Boolean |
| Nhóm rỗng | Không tự tạo khóa chưa xuất hiện | Luôn có nhóm rỗng nếu cần |
| Tách hơn hai trạng thái | Phù hợp | Không phù hợp trực tiếp |
| Downstream collector | Có | Có |
| Bảo đảm loại Map/khả năng sửa | Không mặc định cam kết | Không mặc định cam kết |

Nếu một đơn hàng có các trạng thái `NEW`, `PAID`, `CANCELLED` và `REFUNDED`, đừng ép tất cả vào một predicate `paid` nếu nghiệp vụ cần phân biệt bốn trạng thái. Hãy dùng `groupingBy(Order::status)` với một kiểu trạng thái phù hợp.

## 7. Dùng `counting()` để đếm từng nhóm mà không lưu mọi phần tử

Overload có downstream cho phép thay `List<Order>` bằng số lượng:

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, Long> counts = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.counting()
        ));

System.out.println(counts.get(true));  // 2
System.out.println(counts.get(false)); // 3
~~~

Kết quả:

~~~text
true  -> 2L  (đã thanh toán)
false -> 3L  (chưa thanh toán)
~~~

Với nguồn rỗng, `counting()` cho `0L` ở cả hai phía:

~~~java
var zeroCounts = List.<Order>of().stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.counting()
        ));

System.out.println(zeroCounts.get(true));  // 0
System.out.println(zeroCounts.get(false)); // 0
~~~

Đây là một thay đổi quan trọng về **bộ nhớ**: nếu chỉ cần hai số đếm, ta không cần lưu một danh sách tất cả đơn hàng của mỗi phía.

Có thể xem logic tổng hợp là một phép gấp:

\[
c_{\text{true}}=\sum_{x\in X}[p(x)],\qquad
c_{\text{false}}=\sum_{x\in X}[\,\neg p(x)\,].
\]

Trong đó \([P]\) bằng \(1\) khi mệnh đề \(P\) đúng và bằng \(0\) khi sai. Với đầu vào gồm \(N\) phần tử và không có phần tử bị loại trước collector:

\[
c_{\text{true}}+c_{\text{false}}=N.
\]

Đây là một **bất biến tốt để kiểm thử** khi sử dụng `partitioningBy`.

## 8. `summingLong`: tổng hợp tiền theo điều kiện

Nếu cần tổng doanh thu của đơn đã thanh toán và giá trị các đơn chưa thanh toán, ta có thể dùng downstream `summingLong`.

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, Long> amounts = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.summingLong(Order::amountCents)
        ));

System.out.println(amounts.get(true));  // 170000
System.out.println(amounts.get(false)); // 280000
~~~

Với dữ liệu mẫu:

~~~text
Đã thanh toán:     120000 + 50000 = 170000
Chưa thanh toán:    80000 + 0 + 200000 = 280000
Tổng hai phía:                         450000
~~~

`summingLong` dùng phép cộng `long`; nếu tổng vượt miền `long`, có thể xảy ra tràn số. Với hệ thống tiền lớn hoặc cần đảm bảo số học chính xác, cân nhắc `BigInteger`, `BigDecimal` theo đơn vị/hợp đồng miền và một collector có phép gộp phù hợp.

**Không gọi tổng đơn chưa thanh toán là doanh thu đã thu.** Cách phân hoạch tách hai ngữ nghĩa, nhưng việc đặt tên báo cáo và diễn giải số liệu vẫn là trách nhiệm nghiệp vụ.

### Đầu vào rỗng trong phép tổng

Downstream `summingLong` dùng giá trị tổng ban đầu bằng `0`. Do đó, khi một phía rỗng, tổng trả về `0L`. Điều này hợp lý cho phép cộng, nhưng với các nghiệp vụ cần phân biệt “không có dữ liệu” và “có các giao dịch tổng bằng 0”, phải đi kèm **số lượng** hoặc một kiểu `Optional` thích hợp.

## 9. `summarizingLong`: nhiều thống kê trong một nhóm

Khi cần đồng thời số lượng, tổng, nhỏ nhất, lớn nhất và trung bình, downstream `summarizingLong` trả `LongSummaryStatistics`.

~~~java
import java.util.LongSummaryStatistics;
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, LongSummaryStatistics> stats = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.summarizingLong(Order::amountCents)
        ));

LongSummaryStatistics paidStats = stats.get(true);

System.out.println(paidStats.getCount());   // 2
System.out.println(paidStats.getSum());     // 170000
System.out.println(paidStats.getMin());     // 50000
System.out.println(paidStats.getMax());     // 120000
System.out.println(paidStats.getAverage()); // 85000.0
~~~

Bảng kết quả mẫu:

| Phân vùng | Số đơn | Tổng (cents) | Nhỏ nhất | Lớn nhất |
| --- | ---: | ---: | ---: | ---: |
| `true` | 2 | 170.000 | 50.000 | 120.000 |
| `false` | 3 | 280.000 | 0 | 200.000 |

Đối với phân vùng **không có phần tử**, `LongSummaryStatistics.getCount()` trả `0`, `getAverage()` trả `0.0`, nhưng `getMin()` và `getMax()` mang **giá trị khởi tạo đặc biệt** của kiểu thống kê, không phải quan sát thực tế. Hãy kiểm tra `getCount() > 0` trước khi hiển thị min/max như một giá trị có nghĩa.

Ngoài ra, `LongSummaryStatistics` là một đối tượng tích lũy có thể thay đổi được thông qua các phương thức của nó. Nếu cần snapshot bất biến để chia sẻ, hãy chuyển số liệu sang `record` hoặc giá trị báo cáo riêng.

## 10. `mapping`: lấy đúng trường cần thu thập

Đôi khi mục tiêu không phải giữ toàn bộ `Order`, mà chỉ cần mã đơn hàng của mỗi phía. Ta có thể kết hợp `partitioningBy` với `Collectors.mapping`.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, List<String>> ids = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.mapping(
                        Order::id,
                        Collectors.toList()
                )
        ));

System.out.println(ids.get(true));  // [O-101, O-103]
System.out.println(ids.get(false)); // [O-102, O-104, O-105]
~~~

Dạng tổng quát:

\[
\operatorname{partitioningBy}(p,\operatorname{mapping}(f,d))
\]

nghĩa là **chia theo predicate `p` trước, rồi biến đổi các phần tử ở mỗi phân vùng bằng `f` và thu bằng downstream `d`**.

Nếu dùng `toSet()` thay vì `toList()`:

~~~java
import java.util.Set;

Map<Boolean, Set<String>> customerIds = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.mapping(
                        Order::customerId,
                        Collectors.toSet()
                )
        ));
~~~

Thì kết quả giữ **mã khách hàng duy nhất** trong từng phía. Với `toSet`, không nên dựa vào thứ tự lặp; kiểu Set và tính thay đổi được của kết quả cũng không có bảo đảm chung từ `Collectors.toSet`.

## 11. `filtering` downstream khác `filter` upstream

Java 9 bổ sung `Collectors.filtering(predicate, downstream)`, giúp lọc **bên trong từng nhóm**. Sự khác biệt so với `Stream.filter` trước collector rất quan trọng.

### Lọc trước khi phân vùng

~~~java
Map<Boolean, List<Order>> nonZeroOnly = orders.stream()
        .filter(order -> order.amountCents() > 0)
        .collect(Collectors.partitioningBy(Order::paid));
~~~

Đơn `O-104` có số tiền bằng `0` bị loại **trước khi** chia nhóm. Hai phía vẫn tồn tại, nhưng không còn chứa mọi đơn gốc.

### Chia nhóm trước, lọc bên trong mỗi nhóm

~~~java
Map<Boolean, List<Order>> positiveInPartitions = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.filtering(
                        order -> order.amountCents() > 0,
                        Collectors.toList()
                )
        ));
~~~

Trong trường hợp `partitioningBy` với cùng tập dữ liệu và cùng điều kiện lọc, kết quả phần tử có thể giống cách lọc upstream. Nhưng **mô hình xử lý khác nhau**:

~~~text
filter upstream
  nguồn -> loại phần tử -> partitioningBy -> hai nhóm

filtering downstream
  nguồn -> partitioningBy -> từng nhóm áp dụng lọc -> kết quả hai nhóm
~~~

Sự khác biệt càng quan trọng khi downstream dùng `groupingBy`: lọc upstream có thể làm **mất hẳn khóa phân nhóm**, trong khi `Collectors.filtering` bên trong `groupingBy` có thể giữ khóa đã gặp với **nhóm kết quả rỗng**. Với `partitioningBy` hai khóa được tạo sẵn, nên lợi ích chính thường là **mô tả chính sách xử lý trong mỗi phân vùng** và kết hợp với downstream khác.

**Đừng nhầm `filtering` với predicate phân vùng.** Predicate `Order::paid` quyết định phía `true` hay `false`; predicate trong `filtering` quyết định phần tử nào được giữ trong **kết quả downstream của phía đó**.

## 12. `groupingBy` lồng bên trong `partitioningBy`

Nếu cần hai lớp phân loại, ví dụ trước tiên chia đơn đã/chưa thanh toán, sau đó nhóm theo mã khách hàng, ta có thể dùng downstream `groupingBy`.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, Map<String, List<Order>>> byPaymentAndCustomer =
        orders.stream()
              .collect(Collectors.partitioningBy(
                      Order::paid,
                      Collectors.groupingBy(Order::customerId)
              ));
~~~

Kết quả theo ý nghĩa:

~~~text
true:
  C-A -> [O-101, O-103]

false:
  C-B -> [O-102]
  C-C -> [O-104]
  C-A -> [O-105]
~~~

Có thể lấy danh sách đơn của khách `C-A` đã thanh toán:

~~~java
List<Order> paidByA = byPaymentAndCustomer.get(true)
        .getOrDefault("C-A", List.of());
~~~

Lưu ý: **Map ngoài** luôn có hai khóa `true`/`false`, nhưng **Map trong** do `groupingBy` chỉ có các mã khách thực sự xuất hiện ở phía đó. Nếu không có đơn đã thanh toán, `byPaymentAndCustomer.get(true)` là một Map rỗng.

Một câu hỏi thiết kế cần đặt ra: **có thật sự cần hai cấp Map không?** Nếu chỉ cần `Map<CustomerId, List<Order>>`, một `groupingBy` duy nhất có thể đơn giản hơn. Cấu trúc lồng nhau hữu ích khi UI/báo cáo thực sự trình bày theo hai tầng.

## 13. `maxBy` và ý nghĩa của phân vùng rỗng

Để tìm đơn có giá trị lớn nhất ở mỗi phía, dùng `Collectors.maxBy`.

~~~java
import java.util.Comparator;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;

Map<Boolean, Optional<Order>> highest = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.maxBy(
                        Comparator.comparingLong(Order::amountCents)
                )
        ));

System.out.println(highest.get(true).map(Order::id));
// Optional[O-101]

System.out.println(highest.get(false).map(Order::id));
// Optional[O-105]
~~~

Trong ví dụ:

- Phân vùng đã thanh toán có `O-101` trị giá 120.000, lớn hơn `O-103` trị giá 50.000.
- Phân vùng chưa thanh toán có `O-105` trị giá 200.000, lớn hơn hai đơn còn lại.

Với đầu vào rỗng:

~~~java
var emptyMax = List.<Order>of().stream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.maxBy(
                        Comparator.comparingLong(Order::amountCents)
                )
        ));

System.out.println(emptyMax.get(true));  // Optional.empty
System.out.println(emptyMax.get(false)); // Optional.empty
~~~

Đây là cách biểu diễn chính xác hơn một “đơn hàng mặc định” không có thực. **Không được gọi `get()` trên Optional rỗng** nếu chưa kiểm tra. Có thể dùng `map`, `ifPresent`, `orElse` hoặc `orElseGet` theo hợp đồng nghiệp vụ.

Nếu nhiều đơn bằng nhau về số tiền, comparator chưa định nghĩa một lựa chọn duy nhất theo ID. Muốn kết quả có quy tắc rõ, hãy bổ sung tiêu chí phụ:

~~~java
Comparator<Order> byAmountThenId =
        Comparator.comparingLong(Order::amountCents)
                  .thenComparing(Order::id);
~~~

Đối với pipeline có thứ tự hay chạy song song, quy tắc tie-break tường minh giúp kết quả không phụ thuộc một cách chọn ngầm mà nghiệp vụ chưa xác định.

## 14. Tính bất biến của Map và các danh sách kết quả

Một hiểu nhầm phổ biến là mặc định Map do `partitioningBy` trả về phải có thể sửa được. **Tài liệu Collector không bảo đảm kiểu Map cụ thể hoặc khả năng sửa của kết quả**, và downstream `Collectors.toList()` cũng không hứa một loại List cụ thể với đặc tính thay đổi được cố định.

Vì vậy, không thiết kế dựa trên thao tác:

~~~java
// Không dựa vào việc này được bảo đảm trên mọi triển khai:
// byPayment.get(true).add(new Order(...));
// byPayment.put(true, otherList);
~~~

Khi cần một snapshot không sửa được để chuyển giữa các tầng ứng dụng, hãy tạo một kết quả bất biến tường minh:

~~~java
import java.util.List;
import java.util.Map;

Map<Boolean, List<Order>> snapshot = Map.of(
        true,  List.copyOf(byPayment.get(true)),
        false, List.copyOf(byPayment.get(false))
);
~~~

Ở đây:

- `Map.of` tạo Map không sửa được qua API.
- `List.copyOf` tạo danh sách không sửa được qua API.
- `Order` là `record` chỉ chứa `String`, `long` và `boolean`, nên dữ liệu mẫu không có object lồng nhau mutable.

Nếu phần tử thực tế chứa `List` hoặc đối tượng có thể sửa được, **`List.copyOf` không sao chép sâu phần tử**. Phải kiểm soát tham chiếu, dùng bản sao phòng vệ hoặc mô hình bất biến sâu phù hợp.

`Map.of` và `List.copyOf` cũng từ chối `null`; nếu một miền cho phép phần tử `null`, cần chính sách dữ liệu khác. Với `Order` đã kiểm tra từ constructor, cách tạo snapshot trên là hợp lý.

## 15. Khi Stream có nguồn tài nguyên: collect không tự close

`partitioningBy` là downstream của `Stream.collect`, nhưng **terminal operation không tự cam kết đóng Stream có nguồn file hoặc thư mục**. Nếu đọc bản ghi từ một tệp, hãy đóng Stream bằng `try-with-resources`.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

static Map<Boolean, List<String>> partitionLines(
        Path path
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.collect(
                Collectors.partitioningBy(String::isBlank)
        );
    }
}
~~~

Map kết quả có hai khóa:

~~~text
true  -> các dòng trống hoặc chỉ chứa khoảng trắng
false -> các dòng không trống
~~~

Khi rời `try`, Stream tệp được đóng. Một lỗi I/O lúc mở có thể là checked `IOException`; lỗi khi duyệt dòng lười có thể xuất hiện dưới dạng `UncheckedIOException`. Cần xử lý hai giai đoạn lỗi ở ranh giới phù hợp.

Cũng cần nhớ `Stream` là **one-shot**: sau khi đã `collect`, không thể gọi `collect` một lần nữa trên cùng đối tượng. Nếu cần thực hiện phân hoạch khác, hãy mở Stream mới hoặc thu dữ liệu vào List khi hợp lý về bộ nhớ.

### Lựa chọn nhãn cho Map<Boolean, ...>

Ở ranh giới UI, bạn có thể chuyển dữ liệu thành một `record` có tên trường `matched`/`unmatched`, `paid`/`unpaid` hoặc `passed`/`failed`. Việc đó thường rõ hơn việc đưa thẳng khóa `true`/`false` qua mọi tầng hệ thống.

## 16. Hàm thuần và tác dụng phụ trong predicate

Một `Predicate<T>` có kiểu `T -> boolean` theo mô hình chức năng, nhưng Java **không tự kiểm tra** callback có thuần hay không. Predicate vẫn có thể ghi log, tăng counter, đọc đồng hồ hoặc sửa trạng thái chung.

Ví dụ **không nên dùng** để quyết định phân vùng nghiệp vụ:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

Map<Boolean, List<Order>> unstable = orders.stream()
        .collect(Collectors.partitioningBy(order ->
                calls.incrementAndGet() % 2 == 0
        ));
~~~

Predicate trên không dựa vào dữ liệu đơn hàng, mà chia nhóm theo **số lần callback được gọi**. Kết quả phụ thuộc lịch thực thi; nếu dùng parallel stream, ngữ nghĩa càng khó kiểm soát. Nó không diễn đạt một điều kiện miền ổn định.

Nên viết:

~~~java
Map<Boolean, List<Order>> stable = orders.stream()
        .collect(Collectors.partitioningBy(
                order -> order.amountCents() >= 100_000L
        ));
~~~

Điều kiện đọc trường bất biến của `Order` và so sánh với một ngưỡng cố định. Cùng `Order` sẽ luôn nhận cùng kết quả đối với ngưỡng ấy.

**Không tự suy ra “đúng một lần gọi predicate cho mỗi phần tử” như một hợp đồng để kích hoạt tác dụng phụ.** Điều quan trọng của collector là **kết quả phân loại**, không phải số lần hoặc thứ tự callback được chạy theo lịch cụ thể. Java Stream còn có các quy tắc tối ưu hóa, short-circuit và song song khiến phụ thuộc vào tác dụng phụ trong callback đặc biệt dễ sai.

### Predicate có thể nhận một điều kiện cấu hình

~~~java
import java.util.function.Predicate;

long thresholdCents = 100_000L;

Predicate<Order> highValue =
        order -> order.amountCents() >= thresholdCents;

Map<Boolean, List<Order>> highVsLow = orders.stream()
        .collect(Collectors.partitioningBy(highValue));
~~~

`thresholdCents` là biến cục bộ *effectively final* nên có thể được lambda capture. Với cùng giá trị ngưỡng, việc phân loại giữ được tính xác định.

Nếu ngưỡng cần lấy từ database hoặc đồng hồ, hãy **đọc nó ở ranh giới I/O trước**, rồi truyền như dữ liệu tường minh vào hàm phân nhóm. Đừng để predicate tự tra lại cấu hình không ổn định cho từng đơn hàng.

## 17. Parallel Stream và downstream collector

`partitioningBy` có thể được dùng với một parallel stream:

~~~java
Map<Boolean, Long> parallelCounts = orders.parallelStream()
        .collect(Collectors.partitioningBy(
                Order::paid,
                Collectors.counting()
        ));
~~~

Java Stream framework có thể chia nguồn thành các phần nhỏ, thu kết quả cục bộ rồi **kết hợp** chúng theo hợp đồng Collector. Không có nghĩa Map kết quả là một `ConcurrentMap` hoặc callback của predicate được gọi theo thứ tự encounter order.

Một số điểm quan trọng:

1. **Predicate nên không có tác dụng phụ và không phụ thuộc trạng thái mutable chia sẻ.**
2. Với `partitioningBy` dùng downstream tiêu chuẩn phù hợp, việc thu thập song song có thể cho kết quả đúng theo ngữ nghĩa Collector; không cần tự sửa Map kết quả từ nhiều thread.
3. Nếu downstream là một custom Collector, phải bảo đảm `supplier`, `accumulator`, `combiner` và các đặc tính Collector đáp ứng quy tắc kết hợp.
4. Parallel Stream không bảo đảm nhanh hơn với tập dữ liệu nhỏ hoặc phép kiểm tra rẻ.
5. Nếu downstream cần bảo toàn thứ tự danh sách trên Stream có thứ tự, việc phối hợp kết quả có thể tạo thêm chi phí.

**Đừng nhầm `groupingByConcurrent` với `partitioningBy`:** `partitioningBy` không có một overload `partitioningByConcurrent` chuẩn tương ứng. Khi cần cập nhật kết quả đồng thời rất lớn, hãy đo đạc, cân nhắc collector khác hoặc một thuật toán có điều phối riêng, thay vì giả định Map `Boolean` do collector trả về là thread-safe.

### Chi phí thực tế

Với \(N\) phần tử và một predicate có chi phí \(P\) cho mỗi phần tử, phần phân loại có chi phí khái quát \(O(N\cdot P)\). Phần tích lũy phụ thuộc downstream:

| Downstream | Bộ nhớ bổ sung khái quát |
| --- | --- |
| `toList()` | \(O(N)\) để giữ các phần tử được thu |
| `counting()` | \(O(1)\) cho hai bộ đếm, không kể overhead thực thi song song |
| `summingLong()` | \(O(1)\) cho hai tổng, không kể overhead |
| `summarizingLong()` | \(O(1)\) cho hai đối tượng thống kê, không kể overhead |
| `mapping(..., toSet())` | Tỷ lệ với số giá trị phân biệt được giữ |
| `groupingBy(...)` lồng | Tỷ lệ với số nhóm trong từng phía và cấu trúc downstream |

Bảng mô tả chi phí thuật toán cơ bản ở chế độ tuần tự và một kiểu triển khai điển hình; chi phí cấp phát/combiner/parallel còn tùy JVM, collector và đặc tính nguồn.

## 18. Khi bài toán không thật sự là nhị phân

`partitioningBy` chỉ có **hai kết quả Boolean**. Nếu miền có ba trạng thái độc lập, ví dụ đơn hàng `PAID`, `UNPAID`, `REFUNDED`, việc chia theo `paid` có thể làm mất thông tin về hoàn tiền.

Một mô hình rõ ràng hơn:

~~~java
enum PaymentState {
    PAID, UNPAID, REFUNDED
}

record PaymentRecord(
        String id,
        PaymentState state
) {}

List<PaymentRecord> records = List.of(
        new PaymentRecord("P-1", PaymentState.PAID),
        new PaymentRecord("P-2", PaymentState.UNPAID),
        new PaymentRecord("P-3", PaymentState.REFUNDED)
);

Map<PaymentState, List<PaymentRecord>> byState =
        records.stream()
                .collect(Collectors.groupingBy(
                        PaymentRecord::state
                ));
~~~

`groupingBy` phù hợp với biến phân loại có hơn hai giá trị. Nếu muốn **tất cả các trạng thái enum đều hiện diện**, kể cả khi không có bản ghi tương ứng, cần thiết kế riêng bước khởi tạo/phân loại hoặc dùng Map thích hợp; `groupingBy` tự nó chỉ tạo khóa đã xuất hiện.

Một nhu cầu khác là **kiểm tra dữ liệu hợp lệ**, ví dụ vừa có lỗi số lượng vừa có lỗi mã sản phẩm. Việc chia thành hợp lệ/không hợp lệ bằng `partitioningBy` không tự lưu **nguyên nhân không hợp lệ**. Nếu lỗi cần được báo chi tiết, dùng `Result<T,E>`, `Validation` hoặc một cấu trúc có mã lỗi rồi mới quyết định cách phân nhóm.

## 19. Kiểm thử đúng ngữ nghĩa phân hoạch

Kiểm thử `partitioningBy` nên xem xét **mối quan hệ giữa hai nhóm**, không chỉ một danh sách đầu ra.

Với đầu vào hợp lệ và predicate thuần, có thể kiểm tra:

- Map có đúng hai khóa `true` và `false`.
- Mỗi phần tử đầu vào được đặt vào đúng phía tương ứng với predicate.
- Không có phần tử đầu vào bị mất hoặc nhân bản do chính bước phân hoạch bằng `toList()`.
- Tổng kích thước hai danh sách bằng kích thước nguồn.
- Với downstream `counting()`, tổng hai giá trị đếm bằng số phần tử đến collector.
- Với nguồn rỗng hoặc chỉ có một phía, cả hai khóa vẫn xuất hiện.
- Với downstream `maxBy`, phía rỗng trả `Optional.empty()`.
- Không phụ thuộc thứ tự lặp các khóa Map hoặc side effect của predicate.

Ví dụ kiểm thử nhanh:

~~~java
Map<Boolean, List<Order>> groups = orders.stream()
        .collect(Collectors.partitioningBy(Order::paid));

assert groups.containsKey(true);
assert groups.containsKey(false);

assert groups.get(true).size()
        + groups.get(false).size() == orders.size();

assert groups.get(true).stream().allMatch(Order::paid);
assert groups.get(false).stream().noneMatch(Order::paid);
~~~

`assert` trong Java cần bật assertions khi chạy, ví dụ cờ `-ea`. Trong kiểm thử sản phẩm, có thể dùng JUnit và assertion library thích hợp. Kiểm thử thuộc tính trên nhiều danh sách sinh ngẫu nhiên (*property-based testing*) đặc biệt phù hợp để kiểm tra các bất biến phân hoạch.

### Cẩn thận với phần tử trùng nhau

Nếu danh sách nguồn có hai dòng `Order` trùng nội dung, `partitioningBy(..., toList())` giữ cả **hai lần xuất hiện**. Đừng kiểm thử bằng cách ép hai danh sách thành `Set` nếu nghiệp vụ cần bảo toàn số lần xuất hiện.

Nếu thực sự cần loại trùng, hãy chọn `distinct()` hoặc downstream `toSet()` theo **quy tắc bằng nhau của dữ liệu**, và chấp nhận rằng thao tác ấy có thể đổi ngữ nghĩa kết quả.

## 20. Lỗi thiết kế thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “`partitioningBy` tạo nhóm cho mỗi giá trị Boolean gặp được.” | Nó luôn cung cấp **cả hai khóa** `true`/`false`, kể cả phía rỗng. |
| “`partitioningBy` và `groupingBy(Boolean)` hoàn toàn giống nhau.” | `groupingBy` có thể thiếu khóa chưa xuất hiện. |
| “Muốn một nhóm thì luôn nên dùng `partitioningBy`.” | `filter` trực tiếp hơn nếu chỉ cần một phía, nhất là với short-circuit. |
| “Collector trả về List có thể sửa tùy ý.” | Khả năng sửa và kiểu List/Map không có cam kết chung trong API. |
| “Một Map<Boolean,...> có thứ tự khóa false rồi true.” | Không được bảo đảm. |
| “`counting` vẫn lưu mọi phần tử của từng nhóm.” | Không cần; downstream có thể chỉ tích lũy hai bộ đếm. |
| “`maxBy` trên nhóm rỗng trả một phần tử giả.” | Nó trả `Optional.empty()`. |
| “Predicate có thể tùy ý tăng biến đếm toàn cục.” | Điều kiện phân loại cần ổn định, không phụ thuộc side effect/lịch chạy. |
| “`partitioningBy` tự chạy song song.” | Nó là Collector; song song phụ thuộc Stream và runtime. |
| “Bản đồ kết quả tự là `ConcurrentMap`.” | Không có bảo đảm như vậy. |
| “Nhóm false lúc nào cũng có nghĩa dữ liệu lỗi.” | False chỉ là predicate không thỏa; ngữ nghĩa do nghiệp vụ định nghĩa. |
| “Bắt mọi lỗi rồi biến thành false là đúng.” | Làm mất nguyên nhân lỗi; nên dùng kiểu lỗi rõ khi cần. |
| “Gọi `collect` xong có thể dùng lại chính Stream.” | Stream là one-shot; tạo Stream mới nếu cần. |
| “Terminal `collect` tự đóng file.” | Không; nguồn cần đóng phải được quản lý bằng `try-with-resources`. |
| “`partitioningBy` chỉ hợp với dữ liệu trong bộ nhớ.” | Có thể dùng với Stream từ file hay nguồn khác, miễn quản lý vòng đời. |

## 21. Quy trình chọn collector cho bài toán thật

Khi gặp yêu cầu “chia dữ liệu theo điều kiện”, hãy hỏi:

1. **Có đúng hai nhóm đối lập không?** Nếu có, `partitioningBy` là một ứng viên tốt. Nếu nhiều trạng thái, cân nhắc `groupingBy` hoặc kiểu tổng nghiệp vụ.
2. **Có cần cả hai phía không?** Nếu chỉ cần phần tử thỏa điều kiện, `filter` thường đơn giản hơn.
3. **Có cần lưu phần tử không?** Nếu chỉ cần số lượng, tổng hoặc thống kê, dùng `counting`, `summingLong`, `summarizingLong` để tránh danh sách trung gian lớn.
4. **Giá trị ở mỗi phía nên là gì?** Danh sách đối tượng, tập ID, Map theo khách hàng, thống kê hay phần tử lớn nhất? Chọn downstream tương ứng.
5. **Điều kiện phân loại có ổn định không?** Truyền ngưỡng/cấu hình vào một predicate thuần; tránh đọc thời gian hoặc biến chia sẻ ở mỗi lần gọi.
6. **Nguồn có encounter order không?** Nếu UI cần thứ tự trong từng danh sách, kiểm tra hợp đồng nguồn và downstream; đừng dựa thứ tự khóa Map.
7. **Có cần bất biến hoặc dùng qua nhiều tầng không?** Sao chép/đóng gói kết quả theo hợp đồng cụ thể; không tin mặc định Map hay List có thể hoặc không thể sửa.
8. **Nguồn có cần đóng không?** Nếu đến từ file/thư mục/kết nối, sử dụng `try-with-resources` bao toàn bộ terminal operation.
9. **Có rủi ro tràn số, dữ liệu lỗi hoặc đồng thời không?** Xử lý miền số và lỗi nghiệp vụ riêng; không xem collector là cơ chế giao dịch hay đồng bộ.
10. **Đã kiểm tra nhóm rỗng chưa?** Xem kết quả downstream trong từng trường hợp, nhất là thống kê min/max và Optional.

## 22. Bài tập vận dụng

**Bài 1 — hai nhóm cơ bản.** Với `List.of(1,2,3,4,5,6)`, dùng `partitioningBy(n -> n % 2 == 0)`. Hãy viết kết quả tại `true` và `false`, giữ đúng số lần xuất hiện.

**Bài 2 — nguồn rỗng.** Dùng `partitioningBy` với một `Stream<String>` rỗng. Kết quả có bao nhiêu khóa? Mỗi giá trị là gì nếu downstream mặc định là `toList`?

**Bài 3 — đếm số đơn.** Dùng `Order::paid` với `Collectors.counting()` để tính số đơn đã thanh toán và chưa thanh toán từ danh sách mẫu. Kiểm tra tổng hai số đếm bằng tổng số đơn.

**Bài 4 — tổng tiền.** Dùng `Collectors.summingLong(Order::amountCents)` dưới `partitioningBy`. Tính tổng tiền ở hai phía và giải thích vì sao tổng đơn chưa thanh toán chưa thể gọi là doanh thu đã thu.

**Bài 5 — hai lần filter hay một partition?** Nếu chỉ cần đơn đã thanh toán đầu tiên, `filter(Order::paid).findFirst()` hay `partitioningBy(Order::paid)` phù hợp hơn? Vì sao?

**Bài 6 — so với groupingBy.** Tạo một List chỉ gồm các đơn `paid = true`. So sánh `groupingBy(Order::paid)` và `partitioningBy(Order::paid)` về sự tồn tại của khóa `false`.

**Bài 7 — chỉ thu mã.** Viết `partitioningBy(Order::paid, mapping(Order::id, toList()))`. Kiểu kết quả là gì? Nếu thay `toList()` bằng `toSet()`, điều gì thay đổi?

**Bài 8 — thống kê rỗng.** Dùng `summarizingLong` cho một phân vùng không có đơn. Giá trị `count`, `average` thế nào? Vì sao không nên hiển thị `min`/`max` nếu `count = 0`?

**Bài 9 — kết quả lớn nhất.** Dùng `maxBy(Comparator.comparingLong(Order::amountCents))` để lấy đơn có số tiền cao nhất mỗi phía. Kiểu downstream là gì? Nhóm rỗng được biểu diễn ra sao?

**Bài 10 — phân loại hai tầng.** Chia đơn theo `paid`, rồi nhóm theo `customerId`. Viết kiểu của Map lồng nhau và giải thích khi nào cấu trúc hai tầng đáng dùng.

**Bài 11 — predicate có side effect.** Một predicate dùng `AtomicInteger.incrementAndGet() % 2 == 0`. Vì sao nó không mô tả đúng nhóm nghiệp vụ ổn định? Nếu chạy song song, điều gì khó dự đoán hơn?

**Bài 12 — kết quả bất biến.** Sau khi có `Map<Boolean,List<Order>>`, hãy tạo một snapshot mà người gọi không thể sửa Map hoặc cấu trúc List qua API. Nêu giới hạn của `List.copyOf` với phần tử mutable.

**Bài 13 — nguồn tệp.** Viết hàm tách các dòng trống/không trống từ `Files.lines(path)` bằng `partitioningBy(String::isBlank)`, và dùng `try-with-resources`. Vì sao `collect` không đủ để bảo đảm tệp đã đóng?

**Bài 14 — đa trạng thái.** Một `PaymentState` có `PAID`, `UNPAID`, `REFUNDED`. Nên dùng `partitioningBy` hay `groupingBy` nếu báo cáo cần giữ đủ ba trạng thái? Nếu phải có cả khóa enum không xuất hiện, cần thêm quy tắc gì?

**Bài 15 — kiểm tra bất biến.** Viết kiểm thử cho phân hoạch số nguyên theo tính chẵn. Xác minh mọi phần tử ở `true` đều chẵn, mọi phần tử ở `false` đều lẻ và tổng độ dài hai danh sách bằng độ dài nguồn. Điều gì thay đổi nếu trước collector có `filter(n -> n > 0)`?

**Gợi ý đối chiếu:** Bài 1: `true=[2,4,6]`, `false=[1,3,5]`. Bài 2: luôn hai khóa và hai danh sách rỗng. Bài 3: `2` và `3`. Bài 4: `170000` và `280000` cents. Bài 5: `filter().findFirst()` vì chỉ cần một phía và có thể dừng sớm. Bài 6: `groupingBy` có thể thiếu `false`, `partitioningBy` luôn có. Bài 7: `Map<Boolean,List<String>>`; Set bỏ trùng và không bảo đảm thứ tự. Bài 8: `count=0`, `average=0.0`; min/max không có quan sát hợp lệ. Bài 9: `Map<Boolean,Optional<Order>>`. Bài 10: `Map<Boolean,Map<String,List<Order>>>`. Bài 11: phụ thuộc số lần/lịch chạy; không thuần. Bài 12: `Map.of(true,List.copyOf(...),false,List.copyOf(...))`; không tự sao chép sâu. Bài 13: đóng Stream nguồn bằng `try`. Bài 14: `groupingBy(PaymentRecord::state)`, bổ sung bước khởi tạo khóa còn thiếu nếu cần. Bài 15: tổng bằng số phần tử thực sự **đi tới collector**, không nhất thiết bằng số phần tử nguồn trước `filter`.

---

**Ghi nhớ:** `Collectors.partitioningBy` là công cụ Java Stream để **phân hoạch theo một predicate Boolean**. Nó đưa mỗi phần tử vào phía `true` hoặc `false` và **luôn cung cấp cả hai khóa**, kể cả khi một phía rỗng. Với downstream, bạn có thể thay danh sách bằng bộ đếm, tổng, thống kê, tập mã hoặc cấu trúc nhóm lồng nhau. Hãy dùng `filter` nếu chỉ cần một phía, dùng `groupingBy` nếu miền có nhiều loại và luôn giữ predicate ổn định, không tạo tác dụng phụ. `partitioningBy` là một phép thu thập, **không tự bảo đảm bất biến sâu, khả năng sửa kết quả, quản lý tài nguyên hay thực thi song song**; các hợp đồng đó cần được thiết kế rõ ở ranh giới hệ thống.
