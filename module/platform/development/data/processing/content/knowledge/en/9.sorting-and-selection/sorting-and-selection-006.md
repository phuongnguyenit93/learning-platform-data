# Tìm phần tử nhỏ nhất hoặc lớn nhất

> **Sắp xếp và lựa chọn · DATA_PROCESSING** — Trong một pipeline chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp, đôi khi ta không cần sắp xếp toàn bộ dữ liệu: chỉ cần tìm **phần tử nhỏ nhất** hoặc **phần tử lớn nhất** theo một tiêu chí. Java Collections và Stream API có các phương thức `min`, `max` và `Comparator` để làm việc đó. Nhưng trong hệ thống dữ liệu thực tế, kết quả chỉ đúng khi làm rõ **đang so sánh thuộc tính nào, tập bản ghi nào được tham gia, cách xử lý hòa, dữ liệu thiếu và cách khôi phục khi sự kiện thay đổi**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giá trị cực trị** (`MIN(amount)`) với **bản ghi đạt cực trị** (*argmin/argmax*: bản ghi nào có số tiền nhỏ/lớn nhất).
2. Viết phép tìm cực tiểu, cực đại bằng Java `Stream.min`, `Stream.max` và `Comparator` có quy tắc xử lý hòa xác định.
3. Xử lý đúng tập rỗng, dữ liệu `null`/sai kiểu, số tiền `BigDecimal`, thời gian `Instant` và thứ tự so sánh nhiều tiêu chí.
4. Tìm cực trị **toàn tập** hoặc **theo nhóm** mà không cần `sorted()` toàn bộ tập dữ liệu.
5. Hiểu tác động của thứ tự **chuẩn hóa → lọc → join → nhóm → chọn cực trị** đối với tính đúng của báo cáo.
6. Áp dụng quy tắc cực trị trong batch, streaming và xử lý phân tán, bao gồm state, window, dữ liệu đến muộn, cập nhật/hủy, backpressure và kiểm chứng kết quả.

## 2. Cực trị của giá trị hay cực trị của bản ghi?

Giả sử danh sách đơn hàng đã thanh toán gồm:

| orderId | region | amount (VND) |
|---|---|---:|
| O-101 | Bắc | 150000 |
| O-102 | Nam | 90000 |
| O-104 | Bắc | 150000 |
| O-105 | Nam | 250000 |
| O-106 | Nam | 10000 |
| O-107 | Bắc | 70000 |
| O-108 | Nam | 10000 |

**Giá trị nhỏ nhất** là `10000`; **giá trị lớn nhất** là `250000`. Nhưng **bản ghi có số tiền nhỏ nhất** có tới hai ứng viên: `O-106` và `O-108`. Muốn trả về **một bản ghi**, hệ thống phải có quy tắc hòa, ví dụ “nếu cùng số tiền thì chọn `orderId` nhỏ nhất theo thứ tự chữ”.

Các câu hỏi sau là khác nhau:

- **`min(amount)`:** giá trị nhỏ nhất là bao nhiêu? → `10000`.
- **`argmin(amount)`:** đơn nào có số tiền nhỏ nhất? → phụ thuộc quy tắc hòa; ở đây chọn `O-106`.
- **`argmax(amount)`:** đơn nào có số tiền lớn nhất? → `O-105`.
- **Mọi bản ghi đồng hạng nhỏ nhất:** những đơn nào có giá trị `10000`? → `O-106` và `O-108`.
- **Nhỏ nhất theo từng khu vực:** ở Bắc là `O-107` (`70000`), ở Nam là `O-106` (`10000`).

Một phép lựa chọn không thể được mô tả đầy đủ chỉ bằng từ “min” hoặc “max”; cần nêu **tập ứng viên**, **thuộc tính so sánh**, **thứ tự** và **chính sách hòa**.

### Kết quả trước và sau lọc có thể khác nhau

Giả sử thêm đơn `O-103` có `status=CANCELLED` và `amount=300000`. Nếu lấy `max` trước khi lọc trạng thái, kết quả là đơn **đã hủy** `O-103`. Nếu nghiệp vụ hỏi “đơn **đã thanh toán** lớn nhất”, phải lọc `PAID` trước, khi đó kết quả là `O-105` với `250000`.

```mermaid
flowchart LR
    A["Đơn hàng nguồn"] --> B["Chuẩn hóa / validate"]
    B --> C["Lọc status = PAID"]
    C --> D{"Tập ứng viên rỗng?"}
    D -->|Không| E["min / max theo Comparator"]
    D -->|Có| N["Kết quả: không có ứng viên"]
    E --> F["Bản ghi cực trị + khóa + quy tắc hòa"]
    F --> G["Đối soát và xuất kết quả"]
```

## 3. `Comparator` là hợp đồng lựa chọn

Trong Java, `Comparator<T>` so sánh hai đối tượng:

- Kết quả **âm** nếu đối tượng thứ nhất đứng **trước** đối tượng thứ hai.
- Kết quả **0** nếu hai đối tượng bằng nhau **theo tiêu chí so sánh**.
- Kết quả **dương** nếu đối tượng thứ nhất đứng **sau** đối tượng thứ hai.

`Stream.min(comparator)` chọn phần tử nhỏ nhất **theo comparator**; `Stream.max(comparator)` chọn phần tử lớn nhất **theo comparator**. Đặc tính quan trọng là comparator phải nhất quán, đặc biệt về tính phản đối xứng và tính bắc cầu. Không viết comparator bằng cách trừ hai số lớn vì phép trừ có thể tràn:

```java
// Không nên: có thể tràn int, cho thứ tự sai.
Comparator<Integer> unsafe = (a, b) -> a - b;

// Nên dùng:
Comparator<Integer> safe = Integer::compare;
```

### 3.1. So sánh một thuộc tính

```java
Comparator<Order> byAmount =
    Comparator.comparing(Order::amount);

Optional<Order> cheapest = orders.stream().min(byAmount);
Optional<Order> mostExpensive = orders.stream().max(byAmount);
```

`BigDecimal` triển khai `Comparable`; `Comparator.comparing` dùng so sánh giá trị thông qua `compareTo`. Cần phân biệt `BigDecimal.compareTo` và `equals`: `new BigDecimal("1.0")` và `new BigDecimal("1.00")` so sánh bằng nhau về giá trị nhưng `equals` có thể trả `false` vì scale khác nhau.

Nếu có nhiều bản ghi cùng `amount`, comparator trên **mỗi số tiền** không quyết định ứng viên nào sẽ được chọn. Trên một stream có thứ tự, bạn có thể quan sát một ứng viên nhất định ở dữ liệu mẫu, nhưng không nên dùng thứ tự gặp dữ liệu như hợp đồng khi chạy song song hoặc phân tán.

### 3.2. Quy tắc hòa phải tường minh

Trong bài này, quy tắc nghiệp vụ là:

- **Nhỏ nhất**: chọn `amount` nhỏ nhất; nếu cùng giá trị, chọn `orderId` nhỏ nhất.
- **Lớn nhất**: chọn `amount` lớn nhất; nếu cùng giá trị, **vẫn** chọn `orderId` nhỏ nhất.

Như vậy, muốn dùng `max` với quy tắc “ID nhỏ nhất thắng khi hòa”, tiêu chí ID phải được **đảo chiều** trong comparator dùng cho `max`:

```java
Comparator<Order> MIN_ORDER = Comparator
    .comparing(Order::amount)
    .thenComparing(Order::orderId);

Comparator<Order> MAX_ORDER = Comparator
    .comparing(Order::amount)
    .thenComparing(Order::orderId, Comparator.reverseOrder());
```

Với số tiền bằng nhau, `min(MIN_ORDER)` chọn ID nhỏ; `max(MAX_ORDER)` cũng chọn ID nhỏ. Nếu chỉ dùng một comparator `comparing(amount).thenComparing(orderId)` cho cả hai, `max` sẽ chọn **ID lớn nhất** khi cùng amount — một chính sách khác.

**Lưu ý về khóa duy nhất:** để kết quả là một **bản ghi** xác định, `orderId` phải duy nhất trong tập ứng viên. Nếu có nhiều phiên bản cùng `orderId` nhưng khác thuộc tính, comparator vẫn có thể trả `0` cho hai bản ghi khác nhau; phải xử lý trùng/phiên bản hoặc thêm khóa hòa khác có thứ tự ổn định trước khi lấy cực trị.

### 3.3. `reversed()` đảo toàn bộ tiêu chí

`comparator.reversed()` đảo **toàn bộ thứ tự**, bao gồm cả tiêu chí hòa. Ví dụ `MIN_ORDER.reversed()` làm giá trị lớn thắng và trong trường hợp hòa **ID lớn hơn thắng**. Không dùng `reversed()` tùy tiện nếu yêu cầu là “max amount nhưng ID nhỏ nhất”.

### 3.4. Một bản ghi hay tất cả bản ghi đồng hạng?

Nếu hợp đồng yêu cầu **liệt kê tất cả các đơn có số tiền nhỏ nhất**, tìm giá trị nhỏ nhất rồi lọc lại trên **cùng snapshot**:

```java
Optional<BigDecimal> minimum = paid.stream()
    .map(Order::amount)
    .min(BigDecimal::compareTo);

List<Order> allCheapest = minimum
    .map(value -> paid.stream()
        .filter(order -> order.amount().compareTo(value) == 0)
        .toList())
    .orElseGet(List::of);
```

Cách này thường cần **hai lượt duyệt** trên một tập có thể duyệt lại. Đối với luồng đầu vào chỉ đọc một lần, cần giữ các ứng viên tối ưu trong state hoặc sử dụng thuật toán một lượt. Việc giữ **tất cả** bản ghi đồng hạng có thể tốn nhiều bộ nhớ nếu hàng triệu bản ghi có cùng giá trị.

## 4. Java Stream `min`/`max` và kết quả rỗng

`Stream.min` và `Stream.max` trả về `Optional<T>`:

```java
Optional<Integer> minimum = List.of(9, 3, 7).stream()
    .min(Integer::compareTo); // Optional chứa 3

Optional<Integer> none = Stream.<Integer>empty()
    .min(Integer::compareTo); // Optional.empty()
```

Lý do là một tập rỗng **không có phần tử nhỏ nhất/lớn nhất**. Không nên tự chọn số `0`, `Long.MAX_VALUE` hoặc một đơn hàng giả làm câu trả lời nghiệp vụ nếu hợp đồng không cho phép. Những giá trị đó có thể khiến downstream hiểu nhầm rằng một giao dịch thật đã tồn tại.

Các cách xử lý:

| Ngữ cảnh | Cách dùng | Ý nghĩa |
|---|---|---|
| Kết quả có thể không tồn tại | Giữ `Optional<Order>` | Caller quyết định hiển thị “không có dữ liệu” |
| Tập bắt buộc có dữ liệu | `orElseThrow(...)` | Vi phạm hợp đồng nếu rỗng |
| API cần giá trị có/không | `isPresent()` / `ifPresent(...)` | Không tạo phần tử giả |
| Báo cáo theo nhóm | Nhóm chỉ tồn tại khi có ứng viên hợp lệ | Có thể phải bổ sung nhóm rỗng từ danh mục ngoài |

Với giá trị `null`, `Stream.min/max` và các comparator thường **không chấp nhận dữ liệu tùy tiện**: comparator có thể ném lỗi; kết quả được chọn cũng không nên là `null`. Hãy **validate hoặc loại/cách ly theo hợp đồng** trước. `Comparator.nullsFirst`/`nullsLast` là công cụ đặt thứ tự cho giá trị thiếu nhưng **không tự quyết định** có nên chấp nhận một bản ghi thiếu giá hay không.

### Khi nào dùng `Collections.min` và `Collections.max`?

Nếu đã có `Collection<T>` không rỗng:

```java
Integer min = Collections.min(List.of(9, 3, 7));
Integer max = Collections.max(List.of(9, 3, 7));
```

`Collections.min/max` trả giá trị trực tiếp và **ném `NoSuchElementException`** khi collection rỗng. Stream API trả `Optional`, thuận tiện khi luồng sau `filter` có thể hết ứng viên. Cả hai cách đều chọn cực trị theo thứ tự so sánh đã định; khác biệt ở API, nguồn dữ liệu và chính sách rỗng.

## 5. Cần sắp xếp toàn bộ để tìm cực trị không?

Không. Nếu chỉ cần một phần tử nhỏ nhất hoặc lớn nhất:

- Một lượt duyệt `min` hoặc `max` có **thời gian O(n)** và chỉ cần giữ một ứng viên (bỏ qua chi phí nguồn, comparator và tạo đối tượng).
- `sorted().findFirst()` thường yêu cầu sắp xếp các phần tử; sắp xếp tổng quát trên n phần tử có chi phí **O(n log n)** và có thể giữ nhiều dữ liệu trung gian.
- Nếu cần **cả min và max**, có thể duyệt hai lần trên collection hoặc dùng một accumulator kết hợp hai ứng viên trong một lượt.
- Nếu cần **Top-K** (ví dụ 10 giao dịch lớn nhất), đây là bài toán lựa chọn **nhiều phần tử**, thường dùng heap hoặc `sorted().limit(k)` tùy quy mô, yêu cầu ổn định và nguồn dữ liệu. Đừng nhầm Top-K với một phép `max` đơn lẻ.

Để hiển thị toàn bộ danh sách đã sắp theo tiền, `sorted` phù hợp; để chỉ ghi nhận “đơn lớn nhất trong ngày”, việc sắp toàn bộ thường không cần thiết.

## 6. Ví dụ Java 17: cực trị toàn tập và theo từng khu vực

Ví dụ tạo tám đơn, trong đó một đơn `CANCELLED`. Các số tiền được biểu diễn bằng `BigDecimal` để tránh sai số `double`; dữ liệu đã có kiểu và mã khu vực. Đây là tập mẫu cố định: ứng dụng thực tế phải validate, chuẩn hóa và chống trùng trước khi tính.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class MinMaxOrderDemo {
    record Order(
        String orderId,
        String region,
        String status,
        BigDecimal amount,
        Instant occurredAt
    ) {
        Order {
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(region);
            Objects.requireNonNull(status);
            Objects.requireNonNull(amount);
            Objects.requireNonNull(occurredAt);
            if (orderId.isBlank() || region.isBlank()
                    || amount.signum() <= 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record Extremes(Order minOrder, Order maxOrder) {}

    static final Comparator<Order> MIN_ORDER = Comparator
        .comparing(Order::amount)
        .thenComparing(Order::orderId);

    static final Comparator<Order> MAX_ORDER = Comparator
        .comparing(Order::amount)
        .thenComparing(Order::orderId, Comparator.reverseOrder());

    static Order chooseMin(Order a, Order b) {
        return MIN_ORDER.compare(a, b) <= 0 ? a : b;
    }

    static Order chooseMax(Order a, Order b) {
        return MAX_ORDER.compare(a, b) >= 0 ? a : b;
    }

    static Extremes combine(Extremes a, Extremes b) {
        return new Extremes(
            chooseMin(a.minOrder(), b.minOrder()),
            chooseMax(a.maxOrder(), b.maxOrder())
        );
    }

    static Order order(
        String id, String region, String status,
        String amount, String occurredAt
    ) {
        return new Order(id, region, status,
            new BigDecimal(amount), Instant.parse(occurredAt));
    }

    public static void main(String[] args) {
        List<Order> input = List.of(
            order("O-101", "Bắc", "PAID", "150000", "2026-11-01T02:01:00Z"),
            order("O-102", "Nam", "PAID", "90000", "2026-11-01T02:02:00Z"),
            order("O-103", "Bắc", "CANCELLED", "300000", "2026-11-01T02:03:00Z"),
            order("O-104", "Bắc", "PAID", "150000", "2026-11-01T02:04:00Z"),
            order("O-105", "Nam", "PAID", "250000", "2026-11-01T02:05:00Z"),
            order("O-106", "Nam", "PAID", "10000", "2026-11-01T02:06:00Z"),
            order("O-107", "Bắc", "PAID", "70000", "2026-11-01T02:07:00Z"),
            order("O-108", "Nam", "PAID", "10000", "2026-11-01T02:08:00Z")
        );

        List<Order> paid = input.stream()
            .filter(order -> "PAID".equals(order.status()))
            .toList();

        // Tìm cực trị trên toàn bộ tập PAID.
        Optional<Order> globalMin = paid.stream().min(MIN_ORDER);
        Optional<Order> globalMax = paid.stream().max(MAX_ORDER);

        // Cùng lúc tìm min và max theo region.
        // toMap dùng giá trị Extremes bất biến và merge thuần túy.
        Map<String, Extremes> byRegion = paid.stream().collect(
            Collectors.toMap(
                Order::region,
                order -> new Extremes(order, order),
                MinMaxOrderDemo::combine
            )
        );

        System.out.printf("input=%d paid=%d regions=%d%n",
            input.size(), paid.size(), byRegion.size());

        globalMin.ifPresent(o -> System.out.printf(
            "GLOBAL_MIN %s %s%n",
            o.orderId(), o.amount().toPlainString()));

        globalMax.ifPresent(o -> System.out.printf(
            "GLOBAL_MAX %s %s%n",
            o.orderId(), o.amount().toPlainString()));

        byRegion.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(entry -> System.out.printf(
                "REGION %s | min=%s:%s | max=%s:%s%n",
                entry.getKey(),
                entry.getValue().minOrder().orderId(),
                entry.getValue().minOrder().amount().toPlainString(),
                entry.getValue().maxOrder().orderId(),
                entry.getValue().maxOrder().amount().toPlainString()
            ));
    }
}
```

**Kết quả dự kiến:**

```text
input=8 paid=7 regions=2
GLOBAL_MIN O-106 10000
GLOBAL_MAX O-105 250000
REGION Bắc | min=O-107:70000 | max=O-101:150000
REGION Nam | min=O-106:10000 | max=O-105:250000
```

Hai quy tắc hòa được kiểm tra ngay trong dữ liệu:

- `O-106` và `O-108` cùng `10000` nên **global min** và min Nam là `O-106` vì ID nhỏ hơn.
- `O-101` và `O-104` cùng `150000` nên **max Bắc** là `O-101` vì quy tắc khi hòa vẫn chọn ID nhỏ.
- `O-103` có `300000` nhưng `CANCELLED`, vì vậy không được tính là max của tập `PAID`.

### Vì sao `combine` hợp với phép tổng hợp theo nhóm?

`Extremes` giữ **hai bản ghi ứng viên**: nhỏ nhất và lớn nhất. Hai tập dữ liệu con có thể được kết hợp bằng cách so sánh các ứng viên tương ứng. Nếu comparator xác định một thứ tự nhất quán với khóa hòa duy nhất thì kết quả **không phụ thuộc cách chia tập hoặc thứ tự gộp**. Đây là thuộc tính quan trọng khi xử lý song song và phân tán.

Bảng `byRegion` chỉ giữ một giá trị `Extremes` cho mỗi khu vực, nên phần trạng thái tổng hợp tăng theo **số khu vực**, không phải số bản ghi. `paid.toList()` trong ví dụ vẫn lưu các bản ghi do mục đích minh họa. Với nguồn lớn, có thể vừa đọc cuốn chiếu vừa cập nhật accumulator theo nhóm, tránh nạp toàn bộ các đơn vào `List`.

Hàm `chooseMin/chooseMax` trả lại tham chiếu một bản ghi không bị thay đổi. `Order` là Java `record` với các trường bất biến như `String`, `BigDecimal`, `Instant` nên phù hợp cho ví dụ; nếu dữ liệu chứa đối tượng mutable, cần đảm bảo không bị sửa trong khi so sánh hoặc sau khi đã chọn.

## 7. Các lựa chọn khác trong Java Collections và Stream API

### 7.1. Tìm giá trị cực trị, không cần bản ghi

```java
Optional<BigDecimal> smallestAmount = paid.stream()
    .map(Order::amount)
    .min(BigDecimal::compareTo);

Optional<BigDecimal> largestAmount = paid.stream()
    .map(Order::amount)
    .max(BigDecimal::compareTo);
```

Cách này trả **số tiền** chứ không trả `orderId` hay khu vực. Nếu phải hiển thị bản ghi gốc, dùng `min/max` trực tiếp trên `Order` hoặc giữ khóa và metadata cần thiết.

### 7.2. Dùng `Collectors.minBy/maxBy` theo nhóm

```java
Map<String, Optional<Order>> minPerRegion = paid.stream().collect(
    Collectors.groupingBy(
        Order::region,
        Collectors.minBy(MIN_ORDER)
    )
);
```

Kết quả mỗi nhóm là một `Optional<Order>`. Với `groupingBy` từ các phần tử đã có, các nhóm được tạo chỉ khi có ít nhất một phần tử, nhưng kiểu `Optional` vẫn thể hiện trường hợp collector có thể không nhận phần tử. Nếu nghiệp vụ cần cả min/max, có thể tính hai map riêng hoặc dùng accumulator `Extremes` như ví dụ chính.

### 7.3. Có thể dùng `reduce`

```java
Optional<Order> min = paid.stream().reduce(
    MinMaxOrderDemo::chooseMin
);
```

`reduce(BinaryOperator<T>)` cũng trả `Optional` khi rỗng. Để kết quả nhất quán khi chia dữ liệu, phép chọn phải thỏa tính kết hợp theo comparator xác định. Tránh dùng một object mutable chia sẻ giữa nhiều lần gộp.

### 7.4. Không dùng sai `findFirst` hoặc `findAny`

`findFirst` trả phần tử đầu tiên theo **encounter order** khi nguồn có thứ tự, chứ không phải phần tử nhỏ nhất. `findAny` có thể trả bất kỳ phần tử nào, đặc biệt khi xử lý song song. Chỉ dùng `sorted(comparator).findFirst()` nếu đã **cố ý sắp xếp** và chấp nhận chi phí. Khi chỉ cần một cực trị, `min`/`max` diễn đạt mục đích tốt hơn.

## 8. Chọn cực trị theo thời gian và theo nhiều thuộc tính

Không phải lúc nào cũng chọn theo tiền. Một số yêu cầu khác:

| Yêu cầu | Tiêu chí | Khóa hòa gợi ý |
|---|---|---|
| Đơn đến sớm nhất | `occurredAt` nhỏ nhất | `orderId` nhỏ nhất |
| Đơn đến muộn nhất | `occurredAt` lớn nhất | `orderId` nhỏ nhất |
| Đơn lớn nhất theo tiền | `amount` lớn nhất | `orderId` nhỏ nhất |
| Bản ghi có số lượng sản phẩm ít nhất | `itemCount` nhỏ nhất | `orderId` nhỏ nhất |
| Khách hàng có tổng chi tiêu lớn nhất | **Tổng tiền theo khách** trước, sau đó `max` | `customerId` nhỏ nhất |

Ví dụ chọn sự kiện **sớm nhất** trong tập:

```java
Comparator<Order> byEventTimeThenId = Comparator
    .comparing(Order::occurredAt)
    .thenComparing(Order::orderId);

Optional<Order> earliest = paid.stream()
    .min(byEventTimeThenId);
```

Với yêu cầu “khách hàng chi tiêu cao nhất”, không được `max` trực tiếp một đơn. Phải **gom nhóm theo khách, cộng `amount`**, sau đó tìm cực đại trên kết quả nhóm. Điều này thay đổi ý nghĩa phần tử: từ `Order` thành `CustomerTotal`.

### So sánh chuỗi và locale

`String.compareTo` so sánh theo thứ tự từ vựng dựa trên giá trị ký tự, không phải lúc nào cũng trùng cách sắp xếp của người dùng theo ngôn ngữ tự nhiên. Trong bài học, ID như `O-101` có định dạng nhất quán nên dùng `compareTo` để hòa là phù hợp. Nếu muốn sắp tên người hoặc địa danh theo tiếng Việt, cần quy tắc collation/`Collator` được cố định và kiểm thử theo yêu cầu sản phẩm.

### Thiếu giá trị, `NaN` và giới hạn số

- Với tiền, nên dùng `BigDecimal` và từ chối dữ liệu không hợp lệ trước khi so sánh; không tự thay tiền thiếu bằng `0`.
- Nếu dùng `double`, phải quy định cách xử lý `NaN`, vô cực và dấu `-0.0`. `Double.compare` có thứ tự xác định nhưng thứ tự đó chưa chắc là ý nghĩa nghiệp vụ mong muốn.
- Khi so sánh các bản ghi có `Instant`, phân biệt **event time** với thời điểm hệ thống xử lý. Bản ghi đến muộn có thể có event time rất sớm.
- Nếu có đơn vị tiền khác nhau, phải quy đổi có hợp đồng tỷ giá/thời điểm hoặc phân nhóm theo `currency`. Không chọn đơn `amount=100` USD và `amount=200` VND chỉ bằng so sánh số trần rồi gọi đó là đơn lớn hơn về giá trị tài chính.

## 9. Batch: cực trị theo snapshot và khả năng chạy lại

Trong xử lý batch, hệ thống thường có tập bản ghi hữu hạn. Lựa chọn đúng phụ thuộc vào **snapshot dữ liệu và bảng tham chiếu**:

1. Chốt `sourceSnapshotId`, phạm vi ngày và phiên bản hợp đồng dữ liệu.
2. Chuẩn hóa/validate các thuộc tính dùng để so sánh.
3. Chống trùng theo khóa nghiệp vụ và quy tắc phiên bản được công bố.
4. Lọc và join theo đúng định nghĩa báo cáo.
5. Tìm min/max toàn tập hoặc theo nhóm với comparator và tie-break cố định.
6. Ghi kết quả cùng khóa nhóm, source version, timestamp kết quả và bằng chứng đối soát.

Nếu job chạy lại trên **cùng snapshot** và cùng quy tắc, kết quả cực trị cần giống nhau. Nếu dữ liệu nguồn bị cập nhật trong lúc đọc, hoặc comparator chỉ xét tiền và có nhiều bản hòa, kết quả có thể không ổn định. Vì vậy, không dùng `List` “thứ tự đến đầu tiên” làm quy tắc hòa ngầm khi công bố số liệu quan trọng.

**Đầu ra phải có thể ghi lại an toàn**: ví dụ khóa duy nhất `(snapshotId, region, metricName)` và thao tác `UPSERT` hoặc thay thế có kiểm soát, thay vì cứ `INSERT` thêm bản ghi min/max mỗi lần retry.

### Đối chiếu với SQL

Trong SQL, `MIN(amount)` và `MAX(amount)` trả **giá trị**. Chúng không tự chọn đủ cột của **bản ghi đạt cực trị**. Nếu cần chọn đúng một bản ghi theo quy tắc hòa, có thể dùng `ROW_NUMBER() OVER (PARTITION BY region ORDER BY amount ASC, order_id ASC)` rồi lọc `row_number=1` cho min; muốn max với ID nhỏ nhất thì `ORDER BY amount DESC, order_id ASC`.

Dù SQL hay Java, cần dùng cùng bộ lọc `PAID`, cùng dữ liệu tham chiếu và cùng quy tắc xử lý hòa thì mới đối soát được kết quả.

## 10. Streaming: min/max trên luồng sự kiện liên tục

Trên một danh sách hữu hạn, `min/max` có kết quả sau khi duyệt xong. Trong streaming, sự kiện có thể **tiếp tục đến không có điểm kết thúc**, nên “min/max của toàn bộ luồng” không thể xem là kết quả cuối cùng nếu chưa định nghĩa phạm vi.

Các phạm vi thường gặp:

- **Min/max lũy kế:** từ khi ứng dụng bắt đầu hoặc từ mốc có thể khôi phục, cập nhật mỗi khi thấy ứng viên tốt hơn.
- **Min/max theo cửa sổ tumbling:** ví dụ mỗi năm phút, tính trên các sự kiện có event time thuộc `[09:00,09:05)`.
- **Min/max theo sliding window:** cửa sổ dài mười phút trượt mỗi phút; một sự kiện có thể góp vào nhiều cửa sổ.
- **Min/max theo khóa:** ví dụ mỗi `(region, windowStart)` giữ một cặp ứng viên min/max.

```mermaid
flowchart LR
    S[("Event log")] --> P["Chuẩn hóa / validate"]
    P --> F["Lọc PAID"]
    F --> T["Gắn event time và window"]
    T --> K["keyBy(region, windowStart)"]
    K --> M[("State: minOrder, maxOrder")]
    M --> O["Cập nhật / công bố kết quả"]
    O --> D[("Bảng báo cáo hoặc topic")]
```

### 10.1. Event time, watermark và sự kiện đến muộn

Sự kiện xảy ra lúc `08:59` nhưng đến hệ thống lúc `09:07` thuộc cửa sổ `[08:55,09:00)` nếu nghiệp vụ dùng **event time**. **Watermark** giúp hệ thống đánh giá tiến triển của event time, còn chính sách late events quyết định có nhận sự kiện, cập nhật kết quả đã phát hay cách ly. Watermark không phải lời bảo đảm rằng không bao giờ có sự kiện cũ hơn đến sau.

Nếu sự kiện muộn có số tiền nhỏ hơn min trước đó, hệ thống có thể phải phát **một phiên bản kết quả mới**. Sink nên hỗ trợ cập nhật theo khóa `(region, windowStart)` và phân biệt phiên bản để không tạo nhiều bản báo cáo “chính thức” ngoài ý muốn.

### 10.2. Min/max dễ cập nhật khi thêm, khó cập nhật khi xóa

Với **chỉ thêm sự kiện**, state cực trị theo nhóm có thể cập nhật bằng cách so sánh ứng viên cũ và mới:

```text
newMin = minByComparator(currentMin, arrivingOrder)
newMax = maxByComparator(currentMax, arrivingOrder)
```

Nhưng nếu một đơn đạt min bị **hủy hoặc bị sửa tăng số tiền**, chỉ giữ một giá trị min là **không đủ** để biết ứng viên nhỏ nhất tiếp theo. Ví dụ min hiện là `10000`, các ứng viên còn lại `20000` và `30000`: sau khi xóa bản `10000` phải chọn `20000`, nhưng state chỉ giữ `10000` sẽ không biết `20000`.

Để hỗ trợ cập nhật/xóa, hệ thống có thể giữ nhiều ứng viên với số lần xuất hiện, một cây hoặc multiset có thứ tự, bảng trạng thái chi tiết theo ID, hoặc tính lại từ log/snapshot. Cách nào phù hợp phụ thuộc quy mô khóa, số bản cập nhật, TTL và khả năng lưu trữ của engine.

**Điểm khác so với `SUM`:** phép cộng thường có phép bù trực tiếp khi biết số cần trừ. Với `MIN/MAX`, không có công thức chung để tìm ứng viên kế tiếp từ **chỉ một giá trị cực trị đã lưu**. Đây là nguyên nhân chọn loại state rất quan trọng.

### 10.3. Replay, idempotency và state

Một sự kiện có thể được đọc lại khi consumer khôi phục sau sự cố. Nếu chỉ làm phép `min/max` trên các bản ghi được coi là bất biến, replay cùng bản ghi thường không thay đổi giá trị cực trị; nhưng **không được suy ra** toàn pipeline an toàn vì:

- Nếu một sự kiện có nhiều phiên bản hoặc bị hủy, cập nhật state phải xử lý đúng version và xóa ứng viên cũ.
- Nếu cùng ID có payload xung đột, comparator và chính sách chọn bản hợp lệ phải quyết định rõ.
- Nếu ghi một thông báo “max thay đổi” cho mỗi lần đọc lại, sink có thể nhận thông báo trùng dù giá trị min/max cuối vẫn giống nhau.
- State, offset, checkpoint và đầu ra phải được quản lý nhất quán theo bảo đảm cụ thể của hệ thống.

`java.util.stream.Stream` không tự tạo checkpoint, watermark, replay hay durable state. Chúng thuộc trách nhiệm của streaming engine, broker và adapter lưu/ghi kết quả.

## 11. Xử lý phân tán và khả năng kết hợp kết quả

Giả sử một tập đơn hàng được chia thành nhiều partition. Mỗi worker tính min và max cục bộ theo **cùng comparator**. Ta có thể gộp các kết quả:

\[
\min(A \cup B) = \min(\min(A), \min(B))
\]

\[
\max(A \cup B) = \max(\max(A), \max(B))
\]

Trong biểu thức trên, `min`/`max` phải dùng cùng thứ tự so sánh và cùng quy tắc hòa. **Phép lựa chọn ứng viên** có tính kết hợp nếu comparator xác định thứ tự đầy đủ, ổn định đối với các bản ghi hợp lệ. Đây là lý do các hàm `chooseMin`/`chooseMax` trong ví dụ có thể dùng để gộp các kết quả cục bộ.

| Thiết kế | Lợi ích | Điều cần kiểm soát |
|---|---|---|
| Local min/max rồi merge | Tránh chuyển toàn bộ bản ghi tới một nút | Comparator và tie-break phải đồng nhất |
| Group theo `region` | Tính cực trị riêng từng khu vực | Khóa phân vùng, skew và số nhóm |
| Min/max theo window | State nhỏ cho luồng chỉ thêm | Late events, TTL, cập nhật/xóa, checkpoint |
| Giữ toàn bộ ứng viên đồng hạng | Liệt kê đủ tất cả bản ghi cực trị | Bộ nhớ tăng nếu nhiều bản đồng hạng |
| Cập nhật kết quả vào sink | Báo cáo gần thời gian thực | Upsert, idempotency, version kết quả |

**Không nhầm song song với phân tán:** `parallelStream()` xử lý nhiều phần tử bằng các thread trong một JVM; hệ thống phân tán còn cần phân phối dữ liệu, khôi phục worker, checkpoint, xử lý mạng và điều tiết tải.

Khi dữ liệu đến nhanh hơn khả năng xử lý, hệ thống cần **backpressure**, batching có giới hạn, kiểm soát queue lag và số khóa trạng thái. Đối với min/max theo số lượng nhóm lớn, bộ nhớ có thể tăng theo số `(region, windowStart)`; trạng thái của các cửa sổ đã đóng cần được dọn theo chính sách late events và retention.

## 12. Kiểm chứng kết quả: từ dữ liệu mẫu tới môi trường thực

Chọn min/max là phép tính đơn giản nhưng dễ sai nếu chưa rõ tập ứng viên hoặc quy tắc so sánh. Bộ kiểm chứng nên bao gồm:

1. **Phạm vi ứng viên:** đếm đầu vào, số bản ghi hợp lệ, số bản sau lọc, số bản bị loại bởi join và số ứng viên thực sự đưa vào min/max.
2. **Tập rỗng và một phần tử:** rỗng trả `Optional.empty()`; một phần tử phải đồng thời là min và max.
3. **Ràng buộc cực trị:** với ứng viên được chọn là `minOrder`, không có bản hợp lệ nào có `MIN_ORDER.compare(candidate, minOrder) < 0`. Tương tự max không có bản có `MAX_ORDER.compare(candidate, maxOrder) > 0`.
4. **Trường hợp hòa:** hai bản cùng số tiền phải chọn đúng `orderId` theo chính sách; kiểm tra cả min và max.
5. **Tính ổn định khi đổi thứ tự:** đảo thứ tự `List` hoặc chia tập thành nhiều partition rồi merge vẫn phải cho cùng bản cực trị.
6. **Dữ liệu thiếu/sai:** null amount, tiền âm hoặc không parse được phải bị từ chối/quarantine theo hợp đồng trước phép so sánh.
7. **Đơn vị tiền:** không so trực tiếp các loại tiền khác nhau nếu chưa có quy tắc quy đổi.
8. **Thời gian:** kiểm tra ranh giới cửa sổ event time, sự kiện muộn và cập nhật kết quả cực trị đã công bố.
9. **Trùng và cập nhật:** bản ghi cùng ID không được chọn ngẫu nhiên giữa các phiên bản; sự kiện hủy ứng viên min/max phải kích hoạt tính lại đúng.
10. **Đầu ra:** lưu khóa nhóm, ID bản ghi cực trị, giá trị so sánh, version/snapshot và trạng thái công bố.

### Đối soát dữ liệu của ví dụ

```text
input_count = 8
status_PAID_count = 7
status_CANCELLED_count = 1

input_count = status_PAID_count + status_CANCELLED_count
            = 7 + 1 = 8

group_Bắc_count = 3
group_Nam_count = 4
SUM(group_counts) = 3 + 4 = 7 = status_PAID_count

global_min = 10000 (O-106; O-108 đồng giá nhưng ID lớn hơn)
global_max = 250000 (O-105)

group_Bắc: min 70000 (O-107), max 150000 (O-101)
group_Nam: min 10000 (O-106), max 250000 (O-105)
```

**Bất biến số học:** `globalMin.amount ≤ order.amount ≤ globalMax.amount` với mọi đơn thuộc tập `PAID`. Nhưng bất biến này **không kiểm chứng quy tắc hòa**; phải kiểm tra thêm ID tương ứng.

### Kiểm tra bằng cách tính độc lập

Với tập nhỏ, có thể đối chiếu hai cách:

- Dùng `stream().min(MIN_ORDER)` và `stream().max(MAX_ORDER)`.
- Sắp xếp bản sao theo comparator tương ứng rồi so phần tử đầu/cuối.
- Với nhóm, tính min/max bằng `Collectors.minBy/maxBy` rồi so với accumulator `Extremes`.

Cách kiểm tra độc lập giúp phát hiện comparator sai chiều hoặc chọn nhầm bản hòa. Trên dữ liệu lớn, cần so sánh thống kê đại diện và theo dõi độ trễ, số bản ghi xử lý, memory và khả năng checkpoint.

## 13. Những lỗi thường gặp

- **Dùng `findFirst` tưởng là min:** phần tử đầu không nhất thiết nhỏ nhất.
- **Dùng `sorted()` cho một cực trị:** tốn công sắp xếp toàn bộ khi chỉ cần quét một lần.
- **Lấy max trước khi lọc:** bản `CANCELLED` hoặc bản lỗi được chọn.
- **So sánh chuỗi tiền:** `"900"` và `"1000"` có thứ tự từ vựng khác thứ tự số học; phải parse đúng kiểu.
- **Dùng `double` cho tiền:** nhiều số thập phân không biểu diễn chính xác; kiểm soát `NaN` nếu vẫn phải dùng.
- **Quên tập rỗng:** `Optional.empty()` không phải lỗi nội tại của Stream API.
- **Tie-break tùy tiện:** kết quả khác nhau khi đổi thứ tự input hoặc chạy phân tán.
- **Đảo toàn bộ comparator khi chỉ muốn đảo tiêu chí chính:** làm thay đổi quy tắc hòa.
- **Đếm các dòng sau join một-nhiều mà không kiểm tra:** số bản ghi ứng viên bị nhân bản, có thể ảnh hưởng số liệu khác.
- **Nhầm `MIN/MAX` với `TOP-K` hoặc `COUNT(DISTINCT)`:** yêu cầu đầu ra và state khác nhau.
- **Giữ duy nhất min khi dữ liệu có xóa/cập nhật:** không biết ứng viên nhỏ thứ hai để thay thế.
- **Không version hóa kết quả streaming:** late event có thể đổi max nhưng sink vẫn hiển thị bản cũ.
- **Lấy tên thay vì ID làm khóa hòa:** collation hoặc dữ liệu cập nhật có thể làm lựa chọn không tái lập.

## 14. Câu hỏi và bài tập thực hành

1. Trên `List<Integer>` gồm `[8, 2, 9, 2, 5]`, dùng `min` và `max` để lấy giá trị cực trị. Điều gì xảy ra nếu list rỗng?
2. Viết comparator cho `Product(code, price, updatedAt)` sao cho chọn sản phẩm **giá thấp nhất**, hòa thì **mã nhỏ nhất**.
3. Đổi quy tắc cực đại của ví dụ thành “nếu tiền hòa, chọn ID **lớn nhất**”. Hãy sửa comparator và dự đoán `max Bắc`.
4. Vì sao `max` theo `amount` trên từng đơn không trả lời đúng câu hỏi “khách hàng có **tổng chi tiêu** cao nhất”? Hãy đề xuất bước `groupingBy` cần bổ sung.
5. Nếu một phần tử có `amount=null`, bạn sẽ đưa nó vào thứ tự so sánh hay cách ly? Hãy viết hợp đồng và lý do.
6. Hãy chứng minh bằng một ví dụ hai partition rằng min/max cục bộ có thể kết hợp thành min/max toàn tập nếu tie-break xác định.
7. Một cửa sổ có các giá trị `[10, 20, 30]`; nếu sự kiện có giá trị `10` bị hủy, chỉ lưu `min=10` có đủ để biết min mới không? Cần giữ thêm gì?
8. Sự kiện xảy ra trước 09:00 nhưng đến sau 09:05. Làm sao chọn đúng min của cửa sổ theo **event time**, và chính sách late events ảnh hưởng đến kết quả đã công bố?
9. Nêu sự khác nhau giữa **một bản ghi nhỏ nhất** và **toàn bộ bản ghi đồng hạng nhỏ nhất** về API, bộ nhớ và cách hiển thị.
10. Viết một kiểm tra tự động để hoán đổi thứ tự danh sách đầu vào 100 lần và xác nhận ID min/max không đổi khi comparator có khóa hòa duy nhất.

**Ghi nhớ:** `min` và `max` giúp chọn **một phần tử cực trị** mà không cần sắp xếp toàn bộ dữ liệu. Hãy xác định rõ **tập ứng viên, kiểu và đơn vị so sánh, comparator, quy tắc hòa, xử lý rỗng và lỗi**. Khi mở rộng từ Java Collections/Stream API sang batch, streaming hoặc xử lý phân tán, cần bổ sung snapshot, key/window state, checkpoint, late events, backpressure, cập nhật/hủy và kiểm chứng để kết quả lựa chọn vẫn đúng, ổn định và có thể giải thích.
