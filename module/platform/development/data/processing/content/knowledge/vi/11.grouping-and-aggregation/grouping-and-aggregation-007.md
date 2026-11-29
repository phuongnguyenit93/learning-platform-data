# Chia dữ liệu thành các tập theo điều kiện

> **Chương:** Nhóm và tổng hợp  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; mở rộng từ batch sang streaming, xử lý phân tán, trạng thái, cửa sổ thời gian, điều tiết tải, xử lý lỗi và kiểm chứng kết quả.

Một hệ thống bán hàng nhận hàng triệu sự kiện mỗi ngày. Bộ phận vận hành cần chia chúng thành các nhóm: giao dịch **đã thanh toán** và **chưa thanh toán**, giao dịch theo **khu vực**, theo **cửa sổ thời gian 5 phút**, hoặc theo **đồng thời nhiều tiêu chí** như khu vực và trạng thái. Từ các nhóm ấy, hệ thống tính số lượng, doanh thu, khoản hoàn tiền và tỷ lệ lỗi.

Cụm từ “chia dữ liệu thành các tập theo điều kiện” nghe đơn giản, nhưng mỗi cách chia mang một hợp đồng khác nhau. Một giao dịch có thể thuộc **duy nhất một nhóm**, **nhiều nhóm đồng thời**, hoặc **không thuộc nhóm nào**. Nếu không xác định hợp đồng đó, cùng một tập dữ liệu có thể bị đếm trùng, bỏ sót hoặc tổng hợp sai, đặc biệt khi pipeline có lọc, join, khử trùng lặp và xử lý song song.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt lọc dữ liệu, phân hoạch hai nhánh, nhóm theo khóa và phân loại bằng nhiều điều kiện.
2. Xác định lúc nào các nhóm phải **loại trừ nhau** và **bao phủ toàn bộ** dữ liệu; lúc nào một bản ghi được phép thuộc nhiều nhóm.
3. Sử dụng `filter`, `Collectors.partitioningBy`, `Collectors.groupingBy`, `Collectors.mapping`, `Collectors.counting` và `Collectors.reducing` trong Java.
4. Thiết kế khóa nhóm nhất quán sau các bước parse, chuẩn hóa, khử trùng lặp và join.
5. Tổng hợp đúng số đếm, doanh thu và hoàn tiền, tránh mất dữ liệu do `null`, điều kiện chồng lấp hoặc cộng nhiều lần.
6. Phân nhóm theo event time/window và giải thích trạng thái, xử lý late event, backpressure, tái xử lý trong batch/streaming/phân tán.
7. Kiểm thử tính đầy đủ của phép chia, tính xác định của phép gộp và khả năng đối soát kết quả.

## 2. Bốn khái niệm cần phân biệt

Giả sử đầu vào là một tập hoặc dãy bản ghi `D`, và `P(x)` là một điều kiện đúng/sai cho bản ghi `x`.

| Phép xử lý | Ý nghĩa | Mỗi bản ghi có thể xuất hiện trong kết quả thế nào? |
| --- | --- | --- |
| **Lọc** (*filter*) | Giữ riêng những bản ghi thỏa `P` | 0 hoặc 1 lần trong luồng đã lọc |
| **Phân hoạch theo một điều kiện** (*partition*) | Tách `D` thành hai nhánh `P` và `¬P` | Đúng 1 nhánh nếu điều kiện luôn có kết quả Boolean hợp lệ |
| **Nhóm theo khóa** (*group by*) | Phân mỗi bản ghi vào nhóm mang khóa `key(x)` | Đúng 1 nhóm nếu mỗi bản ghi tạo đúng một khóa hợp lệ |
| **Gắn nhiều nhãn / nhiều tập** (*multi-label grouping*) | Kiểm tra nhiều predicate độc lập `P₁, P₂, ...` | 0, 1 hoặc nhiều nhóm, theo chính sách |

Với một điều kiện Boolean xác định cho mọi bản ghi:

\[
D_{\mathrm{true}}=\{x\in D\mid P(x)\}, \quad
D_{\mathrm{false}}=\{x\in D\mid \neg P(x)\}.
\]

Hai tập phải **rời nhau** và hợp lại thành toàn bộ `D`. Nếu đếm theo số lần xuất hiện của bản ghi (kể cả khi cùng nội dung xuất hiện nhiều lần):

\[
N_{\mathrm{true}}+N_{\mathrm{false}}=N_{\mathrm{input}}.
\]

Công thức này chỉ đúng khi mỗi bản ghi được xét một lần, predicate xác định và chưa có bước khác sinh thêm/xóa bớt bản ghi. Trong pipeline có `flatMap`, join một-nhiều, khử trùng lặp hoặc quarantine, cần xác định **ranh giới** áp dụng công thức, thay vì so số dòng ở hai giai đoạn khác nhau.

### Nhóm là khóa, không nhất thiết là một bước sắp xếp

`groupingBy` đưa các bản ghi có cùng khóa vào chung một nhóm; nó **không mặc nhiên sắp xếp các nhóm**. Với `HashMap`, thứ tự duyệt khóa không có cam kết. Nếu báo cáo cần các khu vực theo doanh thu giảm dần, hãy tính tổng trước rồi sắp kết quả theo comparator rõ ràng.

### “Đủ điều kiện” không phải luôn là “hợp lệ”

Một bản ghi không thỏa điều kiện `amount >= 100` có thể vẫn **hoàn toàn hợp lệ**. Nó chỉ không thuộc tập giao dịch giá trị cao. Ngược lại, `amount = null` hoặc chuỗi `"1,250"` không có thông tin locale có thể là **thiếu** hoặc **sai định dạng**, cần được xử lý theo hợp đồng chất lượng trước khi so ngưỡng. Không nên cho `INVALID` vào nhánh “dưới 100” chỉ vì parse thất bại.

## 3. Phân hoạch loại trừ nhau, tập chồng lấp và dữ liệu không được gán nhóm

Xét sáu giao dịch minh họa:

| ID | Khu vực | Trạng thái | Số tiền |
| --- | --- | --- | ---: |
| o1 | HCM | PAID | 100.00 |
| o2 | HN | PAID | 50.00 |
| o3 | HCM | CANCELLED | 70.00 |
| o4 | HCM | REFUNDED | 20.00 |
| o5 | HN | PAID | 40.00 |
| o6 | HCM | PAID | 60.00 |

### 3.1. Phân hoạch hai nhánh

Điều kiện `status == PAID` tạo hai nhánh:

- `true`: o1, o2, o5, o6 (4 giao dịch).
- `false`: o3, o4 (2 giao dịch).

Không bản ghi nào ở cả hai nhánh; tổng số bản ghi vẫn là 6. Nhưng nhánh `false` gồm **hai loại khác nhau**: hủy và hoàn tiền. Nếu cần biết chính xác mỗi loại, dùng nhóm theo `status` hoặc một bộ phân loại có nhiều nhãn riêng.

### 3.2. Nhóm theo khóa duy nhất

`key(order) = region` tạo hai nhóm:

- `HCM`: o1, o3, o4, o6 (4 bản ghi).
- `HN`: o2, o5 (2 bản ghi).

Mỗi bản ghi được gán vào đúng một vùng **với điều kiện region đã hợp lệ và có một giá trị xác định**. Nếu region thiếu, hệ thống phải quyết định: giữ nhóm `UNASSIGNED` riêng, quarantine, hay không đưa vào phép nhóm theo vùng; không được đoán `HCM` chỉ để đủ số lượng.

### 3.3. Điều kiện chồng lấp

Nếu định nghĩa hai nhãn độc lập:

- `isHcm(order)`: giao dịch thuộc HCM.
- `isPaid(order)`: giao dịch đã thanh toán.

Giao dịch o1 và o6 thỏa **cả hai**. Nếu cộng số lượng của nhãn HCM với nhãn PAID, hai bản ghi đó bị đếm hai lần; phép cộng này không thể dùng làm tổng số giao dịch duy nhất.

Ví dụ thực tế tương tự: một khách hàng có thể đồng thời thuộc nhóm `VIP`, `newCustomer` và `highRisk`. Đây là bài toán **nhiều nhãn**, không phải phân hoạch. Nếu doanh nghiệp yêu cầu “mỗi khách hàng chỉ thuộc một phân khúc”, phải định nghĩa **thứ tự ưu tiên hoặc quy tắc loại trừ**.

### 3.4. Không phân vào nhóm nào

Với ba điều kiện `amount > 100`, `region == HN`, `status == REFUNDED`, giao dịch o3 (HCM, CANCELLED, 70) không thuộc nhóm nào. Khi dùng multi-label grouping, “không nhóm nào” có thể hợp lệ. Khi dùng phân hoạch yêu cầu đầy đủ, đây là lỗi thiết kế hoặc một nhóm `OTHER` cần được định nghĩa.

## 4. Chuẩn bị dữ liệu trước khi chia nhóm

Phép chia nhóm thường là stage sau validate, parse, normalize và đôi khi sau dedup. Hợp đồng của stage nhóm cần nêu rõ:

| Vấn đề | Câu hỏi phải giải quyết | Lý do |
| --- | --- | --- |
| Khóa nhóm | `" hcm "` và `"HCM"` có cùng khu vực không? | Nếu có, chuẩn hóa trước `groupingBy` |
| Giá trị thiếu | `region=null` nên bị cách ly hay vào `UNASSIGNED`? | `groupingBy` không nhận classifier trả `null` |
| Trạng thái nguồn | `PAID`, `CANCELLED`, `REFUNDED` có nghĩa gì? | Không đồng nhất hủy, trả lại và chưa thanh toán |
| Trùng lặp | Retry có cùng `eventId` đã được khử trùng chưa? | Cộng cả hai lần sẽ nhân số đếm và doanh thu |
| Đơn vị | Amount đã cùng đơn vị tiền tệ và scale chưa? | Không cộng USD và VND dưới cùng con số |
| Join | Một giao dịch có thể khớp nhiều dòng tham chiếu không? | Join một-nhiều có thể nhân số bản ghi trước khi group |
| Thời gian | Group theo event time hay processing time? | Đổi thời điểm sẽ đổi cửa sổ và số liệu |
| Đầu ra | Giữ từng dòng hay chỉ tính số đếm/tổng? | Ảnh hưởng bộ nhớ, khả năng đối soát và tái xử lý |

**Một quy tắc quan trọng:** chuẩn hóa không đồng nghĩa điền giá trị thiếu bằng phỏng đoán. Nếu `customerRegion` chỉ được suy ra từ hồ sơ khách hàng, hãy giữ nhãn `INFERRED` và cho phép báo cáo phân biệt số liệu theo khu vực quan sát với số liệu gán bằng ước lượng.

## 5. Dùng Java Collections và Stream API

### 5.1. `filter`: lấy một tập con

```java
List<Order> paidOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
```

`filter` chỉ trả về những bản ghi thỏa điều kiện. Nếu cần thống kê cả nhánh không thỏa, sử dụng thêm một phép lọc có thể duyệt dữ liệu hai lần; `partitioningBy` chia trong **một phép collect**.

### 5.2. `partitioningBy`: chia thành hai tập

```java
Map<Boolean, List<Order>> paidVsOther = orders.stream()
    .collect(Collectors.partitioningBy(
        order -> order.status() == Status.PAID
    ));

List<Order> paid = paidVsOther.get(true);
List<Order> other = paidVsOther.get(false);
```

`partitioningBy` tạo map có hai khóa Boolean `true` và `false`, kể cả khi một nhánh không có bản ghi. Điều kiện phải thật sự biểu diễn hai phía của **cùng một quyết định**. Nếu cần ba trạng thái nghiệp vụ, Boolean thường là quá nghèo thông tin.

### 5.3. `groupingBy`: nhiều nhóm theo khóa

```java
Map<String, List<Order>> byRegion = orders.stream()
    .collect(Collectors.groupingBy(Order::region));
```

Mặc định `groupingBy` gom các phần tử vào `List` theo khóa classifier, nhưng không bảo đảm loại map hoặc thứ tự duyệt các khóa. Với `region` đã chuẩn hóa và khác `null`, mỗi giao dịch thuộc đúng một nhóm.

Nếu muốn đếm số dòng của từng khu vực mà không giữ cả danh sách:

```java
Map<String, Long> counts = orders.stream()
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.counting()
    ));
```

`groupingBy` còn có thể nhận *downstream collector* như `mapping`, `reducing`, `summarizingInt`, `toSet` hoặc một collector tùy biến để tổng hợp trực tiếp.

### 5.4. `mapping`: chỉ giữ thông tin cần thiết

```java
Map<String, List<String>> idsByRegion = orders.stream()
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.mapping(Order::id, Collectors.toList())
    ));
```

Không nên giữ toàn bộ object nếu kết quả chỉ cần danh sách ID; ngược lại, nếu cần giải trình số tiền sau này, chỉ lưu ID có thể chưa đủ nếu nguồn gốc không còn truy cập được. Chọn cấu trúc đầu ra dựa trên yêu cầu lưu trữ, kiểm toán và quyền sở hữu.

### 5.5. `groupingBy` đa chiều bằng khóa tổng hợp

```java
record RegionStatus(String region, Status status) {}

Map<RegionStatus, Long> counts = orders.stream()
    .collect(Collectors.groupingBy(
        order -> new RegionStatus(order.region(), order.status()),
        Collectors.counting()
    ));
```

Khóa `record` dùng các thành phần bất biến nên có `equals` và `hashCode` phù hợp cho `HashMap`. Không nên dùng object khóa khả biến rồi sửa trường dùng trong `hashCode` sau khi thêm vào map.

## 6. Java 17: ví dụ hoàn chỉnh phân nhóm và tổng hợp

Mục tiêu ví dụ:

1. Dữ liệu đã được parse, chuẩn hóa khu vực và kiểm tra số tiền/`eventTime`.
2. Chia giao dịch thành hai nhánh `PAID` và **không PAID**.
3. Nhóm theo khu vực và tổng hợp **số bản ghi**, **số giao dịch thanh toán**, **tiền đã thanh toán** và **tiền hoàn**.
4. Tính **doanh thu ròng** bằng `paidAmount - refundedAmount`. Số tiền giao dịch hủy chỉ có ý nghĩa kiểm toán; không cộng doanh thu.
5. Nhóm thêm theo khu vực và cửa sổ 5 phút dựa trên **event time**.
6. Kiểm tra kết quả theo khóa, không dựa vào thứ tự của map.

Đoạn mã có thể lưu thành `ConditionalGroupingDemo.java` và chạy bằng Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class ConditionalGroupingDemo {
    enum Status { PAID, CANCELLED, REFUNDED }

    record Order(
        String id,
        String region,
        Status status,
        BigDecimal amount,
        Instant eventTime
    ) {
        Order {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(status, "status");
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(eventTime, "eventTime");
            if (id.isBlank() || region.isBlank()
                    || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record WindowKey(String region, Instant start) {}

    record Summary(
        long totalCount,
        long paidCount,
        BigDecimal paidAmount,
        BigDecimal refundedAmount
    ) {
        Summary {
            Objects.requireNonNull(paidAmount, "paidAmount");
            Objects.requireNonNull(refundedAmount, "refundedAmount");
        }

        static Summary empty() {
            return new Summary(
                0, 0, BigDecimal.ZERO, BigDecimal.ZERO
            );
        }

        static Summary of(Order order) {
            return switch (order.status()) {
                case PAID -> new Summary(
                    1, 1, order.amount(), BigDecimal.ZERO
                );
                case REFUNDED -> new Summary(
                    1, 0, BigDecimal.ZERO, order.amount()
                );
                case CANCELLED -> new Summary(
                    1, 0, BigDecimal.ZERO, BigDecimal.ZERO
                );
            };
        }

        Summary plus(Summary other) {
            return new Summary(
                totalCount + other.totalCount,
                paidCount + other.paidCount,
                paidAmount.add(other.paidAmount),
                refundedAmount.add(other.refundedAmount)
            );
        }

        BigDecimal netAmount() {
            return paidAmount.subtract(refundedAmount);
        }
    }

    static WindowKey fiveMinuteWindow(Order order) {
        long seconds = order.eventTime().getEpochSecond();
        long start = Math.floorDiv(seconds, 300L) * 300L;
        return new WindowKey(
            order.region(), Instant.ofEpochSecond(start)
        );
    }

    static Map<String, Summary> summarizeByRegion(
        List<Order> orders
    ) {
        Map<String, Summary> working = orders.stream()
            .collect(Collectors.groupingBy(
                Order::region,
                Collectors.reducing(
                    Summary.empty(),
                    Summary::of,
                    Summary::plus
                )
            ));
        return Map.copyOf(working);
    }

    static Map<WindowKey, Summary> summarizeByWindow(
        List<Order> orders
    ) {
        Map<WindowKey, Summary> working = orders.stream()
            .collect(Collectors.groupingBy(
                ConditionalGroupingDemo::fiveMinuteWindow,
                Collectors.reducing(
                    Summary.empty(),
                    Summary::of,
                    Summary::plus
                )
            ));
        return Map.copyOf(working);
    }

    static void requireAmount(
        Summary summary, String expected
    ) {
        if (summary == null
                || summary.netAmount().compareTo(
                    new BigDecimal(expected)) != 0) {
            throw new AssertionError(
                "Expected net=" + expected + ", got=" + summary
            );
        }
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("o1", "HCM", Status.PAID,
                new BigDecimal("100.00"),
                Instant.parse("2026-11-29T01:01:00Z")),
            new Order("o2", "HN", Status.PAID,
                new BigDecimal("50.00"),
                Instant.parse("2026-11-29T01:03:00Z")),
            new Order("o3", "HCM", Status.CANCELLED,
                new BigDecimal("70.00"),
                Instant.parse("2026-11-29T01:04:00Z")),
            new Order("o4", "HCM", Status.REFUNDED,
                new BigDecimal("20.00"),
                Instant.parse("2026-11-29T01:06:00Z")),
            new Order("o5", "HN", Status.PAID,
                new BigDecimal("40.00"),
                Instant.parse("2026-11-29T01:07:00Z")),
            new Order("o6", "HCM", Status.PAID,
                new BigDecimal("60.00"),
                Instant.parse("2026-11-29T01:08:00Z"))
        );

        Map<Boolean, List<Order>> partition = orders.stream()
            .collect(Collectors.partitioningBy(
                order -> order.status() == Status.PAID
            ));

        if (partition.get(true).size() != 4
                || partition.get(false).size() != 2
                || partition.get(true).size()
                    + partition.get(false).size() != orders.size()) {
            throw new AssertionError("Invalid partition");
        }

        Map<String, List<Order>> grouped = orders.stream()
            .collect(Collectors.groupingBy(Order::region));
        if (grouped.get("HCM").size() != 4
                || grouped.get("HN").size() != 2) {
            throw new AssertionError("Invalid region groups");
        }

        Map<String, Summary> regions = summarizeByRegion(orders);
        Summary hcm = regions.get("HCM");
        Summary hn = regions.get("HN");

        requireAmount(hcm, "140.00");
        requireAmount(hn, "90.00");
        if (hcm.totalCount() != 4 || hcm.paidCount() != 2
                || hn.totalCount() != 2 || hn.paidCount() != 2) {
            throw new AssertionError("Wrong summary counts");
        }

        Map<WindowKey, Summary> windows =
            summarizeByWindow(orders);

        requireAmount(windows.get(new WindowKey(
            "HCM", Instant.parse("2026-11-29T01:00:00Z"))),
            "100.00");

        requireAmount(windows.get(new WindowKey(
            "HCM", Instant.parse("2026-11-29T01:05:00Z"))),
            "40.00");

        requireAmount(windows.get(new WindowKey(
            "HN", Instant.parse("2026-11-29T01:00:00Z"))),
            "50.00");

        requireAmount(windows.get(new WindowKey(
            "HN", Instant.parse("2026-11-29T01:05:00Z"))),
            "40.00");

        System.out.println("PAID: " + partition.get(true).size());
        System.out.println("OTHER: " + partition.get(false).size());
        System.out.println("HCM net: " + hcm.netAmount());
        System.out.println("HN net: " + hn.netAmount());
    }
}
```

Kết quả mong đợi:

```text
PAID: 4
OTHER: 2
HCM net: 140.00
HN net: 90.00
```

### Giải thích các quyết định thiết kế

- `Order` là một `record` có thành phần bất biến: `String`, `enum`, `BigDecimal` và `Instant`. Danh sách đầu vào được tạo bằng `List.of` nên không bị đổi cấu trúc trong ví dụ.
- `partitioningBy` trả hai nhóm theo Boolean `status == PAID`. Nhóm `false` có cả `CANCELLED` và `REFUNDED`; **không nên đặt tên nhánh đó là “hủy”**.
- `groupingBy(Order::region)` giữ danh sách theo vùng để minh họa việc chia tập, còn `groupingBy(..., reducing(...))` tính tổng trực tiếp để không phải giữ toàn bộ các list trong kết quả.
- `Summary.of` tạo phần đóng góp của một bản ghi. `CANCELLED` tăng `totalCount` nhưng không tăng doanh thu; `REFUNDED` tăng khoản hoàn để trừ khi tính `netAmount`.
- `Summary.plus` gộp hai kết quả trung gian bằng phép cộng số đếm và `BigDecimal`. Đây là phép toán phù hợp để gộp các phần dữ liệu; các số tiền **đã cùng đơn vị tiền tệ** theo giả định của ví dụ.
- `fiveMinuteWindow` dựa vào epoch seconds và `Math.floorDiv` để xác định cửa sổ bắt đầu ở bội số 300 giây, kể cả timestamp trước epoch. Mỗi bản ghi đi vào đúng một cửa sổ **tumbling 5 phút**.
- `Map.copyOf` giúp công đoạn tiếp theo không sửa map kết quả; bản thân `Summary` cũng bất biến. Không phụ thuộc thứ tự duyệt các khóa của map.
- Các kiểm tra so sánh giá trị `BigDecimal` bằng `compareTo`, vì `equals` còn phân biệt scale (ví dụ `1.0` và `1.00`).

**Giới hạn của ví dụ:** không giải quyết khử trùng lặp event ID, tỷ giá nhiều tiền tệ, hoàn tiền một phần liên kết với giao dịch gốc hay rollback khi phát lại. Các yếu tố ấy phải được định nghĩa ở stage đầu vào/sink nếu nghiệp vụ yêu cầu. Việc coi `REFUNDED` là một sự kiện giảm doanh thu và `CANCELLED` không phát sinh doanh thu là hợp đồng **cụ thể của ví dụ**; hệ thống thực tế có thể chọn hạch toán khác.

## 7. Phân loại theo nhiều điều kiện bằng thứ tự ưu tiên

Khi các điều kiện có thể chồng lấp nhưng đầu ra phải là **một nhóm duy nhất**, hãy tạo classifier có thứ tự ưu tiên.

Ví dụ phân loại giao dịch theo mức cần xử lý:

```java
enum ReviewBucket { INVALID, HIGH_VALUE, REFUND, NORMAL }

static ReviewBucket classify(Order order) {
    // Trong hệ thống thực, INVALID được phát hiện ở validate.
    if (order == null) return ReviewBucket.INVALID;

    if (order.status() == Status.REFUNDED) {
        return ReviewBucket.REFUND;
    }
    if (order.status() == Status.PAID
            && order.amount().compareTo(
                new BigDecimal("100.00")) >= 0) {
        return ReviewBucket.HIGH_VALUE;
    }
    return ReviewBucket.NORMAL;
}
```

`if/else` hoặc `switch` có nhánh ưu tiên tạo **phân hoạch loại trừ nhau**. Với quy tắc trên, giao dịch hoàn tiền trị giá 150 vẫn vào `REFUND` vì chính sách đặt hoàn tiền trước giá trị lớn. Nếu đổi thứ tự kiểm tra, có thể đổi nhóm; thứ tự phải được xem là quy tắc nghiệp vụ, không phải chi tiết “tối ưu code”.

Có thể nhóm theo classifier ấy:

```java
Map<ReviewBucket, Long> bucketCounts = orders.stream()
    .collect(Collectors.groupingBy(
        ConditionalGroupingDemo::classify,
        Collectors.counting()
    ));
```

Với `groupingBy`, nhóm không xuất hiện trong dữ liệu thường **không có khóa trong map**. Nếu báo cáo yêu cầu luôn có cả bốn nhóm, hãy khởi tạo kết quả `0` cho các `ReviewBucket.values()` rồi điền các số đếm; đừng hiểu `map.get(bucket) == null` là số lượng bằng 0 mà không nêu quy ước.

### Một điểm khác biệt: ba trạng thái đúng/sai/chưa biết

Predicate Boolean chỉ có hai trạng thái. Trong dữ liệu nghiệp vụ, “không biết” thường **khác** với `false`. Nếu `amount` thiếu, kết quả `amount >= 100` phải là một quyết định ba nhánh như `HIGH_VALUE`, `LOW_VALUE`, `UNKNOWN`, hoặc bản ghi được đưa qua luồng lỗi trước khi phân nhóm. Không tự đưa missing vào `LOW_VALUE`.

## 8. Các tập chồng lấp: một bản ghi có nhiều nhãn

Nếu mục tiêu là phân tích nhiều chiều độc lập, gắn nhiều nhãn có thể đúng:

```java
// Sử dụng Order và Status ở ví dụ Java 17.
record Labeled(String label, Order order) {}

List<Labeled> labels = orders.stream()
    .flatMap(order -> {
        List<String> chosen = new java.util.ArrayList<>();
        if ("HCM".equals(order.region())) {
            chosen.add("IN_HCM");
        }
        if (order.status() == Status.PAID) {
            chosen.add("PAID");
        }
        if (order.amount().compareTo(
                new BigDecimal("100.00")) >= 0) {
            chosen.add("AMOUNT_AT_LEAST_100");
        }
        return chosen.stream()
            .map(label -> new Labeled(label, order));
    })
    .toList();

Map<String, Long> labelCounts = labels.stream()
    .collect(Collectors.groupingBy(
        Labeled::label,
        Collectors.counting()
    ));
```

Giao dịch o1 thuộc ba nhãn: `IN_HCM`, `PAID`, `AMOUNT_AT_LEAST_100`. Kết quả `labelCounts` là **số lần thuộc mỗi tập**, không thể cộng lại để tìm số giao dịch duy nhất.

Nếu cần số giao dịch duy nhất thỏa ít nhất một nhãn, hãy tính theo identity của bản ghi sau dedup hoặc theo predicate OR trên tập nguồn. Nếu cần số bản ghi thỏa **cả ba nhãn**, hãy dùng predicate AND. Đừng nhầm “tổng số lượt gắn nhãn” với “tổng số bản ghi”.

### Chống nhân dòng khi mở rộng thành nhiều nhãn

`flatMap` có thể tạo 0–N dòng từ một đầu vào; join một-nhiều cũng có hiệu ứng tương tự. Vì vậy mọi đối soát phải ghi cả:

- `inputCount`: số dòng nguồn sau các bước đã được quy định;
- `assignedUniqueCount`: số identity xuất hiện trong ít nhất một nhóm;
- `assignmentCount`: tổng số lần gán nhãn;
- `unassignedCount`: số identity không thuộc nhãn nào;
- `overlapCount`: số identity thuộc hai nhãn trở lên.

Không thể dùng công thức `sum(groupCounts) == inputCount` cho multi-label; thay vào đó `assignmentCount >= assignedUniqueCount`, và `assignedUniqueCount + unassignedCount == inputCount` khi input không chứa identity trùng và mọi dòng được đánh giá đúng một lần.

## 9. Phân nhóm lồng nhau và khóa tổng hợp

Có hai cách biểu diễn nhóm nhiều chiều:

**Map lồng nhau:**

```java
Map<String, Map<Status, Long>> byRegionAndStatus =
    orders.stream().collect(Collectors.groupingBy(
        Order::region,
        Collectors.groupingBy(
            Order::status,
            Collectors.counting()
        )
    ));
```

**Khóa tổng hợp:**

```java
record RegionStatus(String region, Status status) {}

Map<RegionStatus, Long> flat =
    orders.stream().collect(Collectors.groupingBy(
        order -> new RegionStatus(
            order.region(), order.status()),
        Collectors.counting()
    ));
```

Hai cách giữ **cùng thông tin nhóm theo cặp** `(region, status)` nếu dùng cùng nguồn và điều kiện. Map lồng nhau thuận tiện khi duyệt “mỗi vùng, rồi mỗi trạng thái”; khóa tổng hợp đơn giản hơn khi xây bảng kết quả phẳng, dùng trong `join` hoặc xuất key/value cho distributed state.

Chọn representation theo consumer. Nếu sink cần sắp thứ tự vùng và trạng thái, hãy viết comparator/tạo `LinkedHashMap` theo quy tắc, không dựa vào thứ tự ngẫu nhiên của `HashMap`.

### `groupingBy` khác `toMap`

`groupingBy(keyExtractor, downstream)` cho phép **nhiều phần tử** có cùng key và gom chúng. `Collectors.toMap(key, value)` nếu không cung cấp hàm merge sẽ ném `IllegalStateException` khi hai phần tử tạo cùng key. Với dữ liệu giao dịch, có nhiều đơn hàng trong cùng vùng là điều bình thường; `groupingBy` phù hợp hơn nếu muốn số đếm/tổng tiền.

Nếu chỉ muốn `Map<String, BigDecimal>` doanh thu theo vùng, cũng có thể dùng:

```java
Map<String, BigDecimal> paidTotals = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.toMap(
        Order::region,
        Order::amount,
        BigDecimal::add
    ));
```

Hàm gộp `BigDecimal::add` làm rõ cách xử lý khóa trùng. Tuy nhiên, kết quả không chứa nhóm chỉ có giao dịch `CANCELLED`/`REFUNDED`; nếu báo cáo yêu cầu mọi vùng và số tiền 0, phải khởi tạo đủ nhóm hoặc tổng hợp theo một cấu trúc chứa số đếm của tất cả trạng thái.

## 10. Giữ tính đúng đắn của phép tổng hợp

Khi chia dữ liệu thành các nhóm rồi gộp song song, phép tổng hợp cần có **phần tử đơn vị**, **phép kết hợp** và **chính sách thứ tự** phù hợp.

Ví dụ với `Summary`:

\[
S=(n,\ n_{\mathrm{paid}},\ \mathrm{paidAmount},\ \mathrm{refundedAmount}).
\]

Tổng hợp hai phần `S₁` và `S₂` bằng cộng từng thành phần:

\[
S_1 \oplus S_2 =
(n_1+n_2,\ p_1+p_2,\ a_1+a_2,\ r_1+r_2).
\]

Với số nguyên không tràn và số thập phân chính xác, phép cộng thành phần mang tính kết hợp; có thể gộp từng partition rồi hợp nhất. `Summary.empty()` là phần tử đơn vị. Nếu dùng `double`, thứ tự cộng dấu phẩy động có thể gây chênh lệch nhỏ do làm tròn nhị phân. Với `BigDecimal`, phải có chính sách scale/rounding rõ trước khi so sánh kết quả tài chính.

### Trung bình không được lấy trung bình của các trung bình tùy tiện

Giả sử nhóm A có 2 giá trị `[10,20]` (trung bình 15), nhóm B có 1 giá trị `[100]` (trung bình 100). Lấy `(15+100)/2 = 57,5` là sai nếu cần trung bình của **3 bản ghi**.

Tổng đúng: `(10+20+100)/3 = 43,333...`.

Accumulator phải giữ `sum` và `count`, sau đó tính `sum / count` ở bước kết thúc với chính sách chia/scale. Đây là yêu cầu đặc biệt quan trọng khi tổng hợp trên nhiều partition hoặc streaming state.

### Nhóm có số tiền khác đơn vị

Nếu đầu vào gồm `100 USD` và `100 VND`, phép tổng `200` không có ý nghĩa. Có thể nhóm theo khóa tổng hợp `(region, currency)` hoặc chuyển đổi bằng tỷ giá có thời điểm/nguồn rõ ràng trước khi cộng; quyết định quy đổi phải có thể giải thích, tái lập và kiểm toán.

### Khóa trạng thái phải phản ánh ý nghĩa

Nếu một sự kiện `REFUNDED` chỉ là trạng thái hiện tại của **cùng đơn đã thanh toán**, không được cộng `PAID` cũ và trừ `REFUNDED` mới như hai sự kiện độc lập trừ khi mô hình là sổ cái có delta được định nghĩa. Trước khi aggregate, cần biết đầu vào là **event log** hay **current state snapshots** và cách dedup/correction.

## 11. Phân nhóm trong pipeline: khi nào đặt trước hoặc sau filter, join và dedup?

Một thứ tự điển hình:

```mermaid
flowchart TD
    A["Nguồn sự kiện / batch"] --> B["Validate & parse"]
    B -->|Sai| E["Quarantine + metric lỗi"]
    B -->|Hợp lệ| C["Normalize khóa, đơn vị, thời gian"]
    C --> D["Dedup / resolve revision"]
    D --> F["Enrich / join đúng thời điểm"]
    F --> G["Classify / group key / partition"]
    G --> H["Aggregate hoặc giữ danh sách"]
    H --> I["Snapshot kết quả + metric"]
    I --> J["Sink / dashboard / API"]
```

Đây là **thứ tự tham khảo**; có thể đẩy filter sớm nếu predicate độc lập với các phép bị vượt qua và không làm mất số liệu audit. Nhưng một số phép không thể hoán đổi:

- **Chuẩn hóa khóa trước nhóm:** nếu `" hcm "` và `"HCM"` là một vùng, group trước chuẩn hóa tạo hai khóa sai.
- **Dedup trước tổng hợp:** retry event thanh toán không được tăng doanh thu hai lần.
- **Join phải xét quan hệ một-nhiều:** một `orderId` join với nhiều dòng sản phẩm có thể hợp lý nếu tổng theo dòng; lại sai nếu chỉ muốn đếm số đơn duy nhất.
- **Biến đổi số tiền trước filter theo tiền ròng:** một đơn 105 giảm 10% còn 94,50 không thuộc nhóm `net >= 100` dù tiền gốc 105.
- **Gán window theo event time trước khi aggregate theo cửa sổ:** dùng processing time hoặc gán cửa sổ sau khi đã mất timestamp chi tiết sẽ làm sai nhóm.
- **Quarantine trước nhóm nghiệp vụ:** lỗi schema không được tự rơi vào một nhóm hợp lệ chỉ do fallback ngầm.

Mỗi stage tạo một loại dữ liệu nên nếu được hãy dùng `record` trung gian khác nhau (`RawOrder`, `ParsedOrder`, `CanonicalOrder`, `GroupedSummary`) để compiler hỗ trợ ngăn lẫn lộn dữ liệu thô với dữ liệu đã xử lý.

## 12. Batch: kiểm soát bộ nhớ và đối soát

Trong batch hữu hạn, `groupingBy(key)` với downstream `toList` giữ mọi phần tử theo nhóm; chi phí bộ nhớ có thể tiến tới `O(N)` theo số bản ghi. Nếu chỉ cần tổng tiền, giữ accumulator theo nhóm sẽ thường cần bộ nhớ tỷ lệ với **số khóa nhóm** thay vì số sự kiện.

| Nhu cầu | Cách xử lý | Bộ nhớ/đặc điểm |
| --- | --- | --- |
| Giữ toàn bộ giao dịch mỗi vùng | `groupingBy(region)` | Giữ các list của phần tử; thuận tiện drill-down |
| Chỉ đếm bản ghi | `groupingBy(region, counting())` | Duy trì số đếm theo key |
| Chỉ tính tổng tiền | `groupingBy(region, reducing(...))` hoặc `toMap` có merge | Duy trì accumulator theo key |
| Thống kê nhiều chỉ số | Collector/`Summary` tự định nghĩa | Tính một lượt, giữ trạng thái có cấu trúc |
| Báo cáo cần mọi nhóm kể cả nhóm rỗng | Khởi tạo miền khóa và điền giá trị đơn vị | Tránh hiểu khóa thiếu là nhóm bằng 0 |
| Số nhóm rất lớn không vừa RAM | Hash partition/external aggregation/DB | Cần cơ chế merge trạng thái theo key |

Nếu số lượng key quá lớn, ví dụ group theo ID người dùng hàng chục triệu giá trị, ngay cả accumulator theo key cũng có thể tiêu thụ nhiều bộ nhớ. Khi đó cần phân vùng, spill ra đĩa hoặc dùng engine xử lý phân tán.

### Đối soát số lượng

Với phân hoạch loại trừ trên `N` bản ghi hợp lệ:

\[
\sum_{\text{group }g}\operatorname{count}(g)=N.
\]

Nếu áp dụng filter, `N` phải là **số dòng sau filter**, không phải tổng số dòng đọc từ nguồn. Nếu có invalid/quarantine, lập đối soát rõ:

```text
rawReceived
  = validAccepted
  + invalidQuarantined
  + rejectedByContract

validAccepted
  = classifiedIntoExactlyOneBucket
  + explicitlyUnassigned
```

Công thức tùy ranh giới và hệ thống có thể tái xử lý cùng bản ghi; khi kiểm toán phải định nghĩa số lượng là **lượt thông điệp**, **bản ghi sau dedup**, hay **định danh nghiệp vụ duy nhất**. Không cộng các metric có mẫu số hoặc đơn vị khác nhau.

## 13. Streaming: phân nhóm theo khóa và cửa sổ thời gian

Trong streaming, `groupingBy` của Java trên một luồng **vô hạn** không thể đợi đến khi kết thúc để trả một `Map` hoàn chỉnh; thao tác terminal sẽ không hoàn thành nếu nguồn liên tục phát. Các hệ thống streaming dùng **keyed state**, cửa sổ và cơ chế phát cập nhật.

Một mô hình khái niệm:

```text
Event bất biến
  -> validate / normalize / deduplicate
  -> keyBy(region, status)
  -> assign event-time window (5 phút)
  -> update Summary trong state(key, window)
  -> watermark / trigger
  -> emit snapshot hoặc delta/retraction có version
```

### Event time và processing time

- **Event time:** lúc sự kiện thực sự xảy ra, theo dữ liệu nguồn đã parse đúng timezone.
- **Processing time:** lúc hệ thống xử lý. Backpressure và retry có thể làm thời điểm này cách xa event time.
- **Window:** ví dụ `[01:00, 01:05)` chứa sự kiện có event time từ 01:00:00.000 đến trước 01:05:00.000; sự kiện chính xác 01:05:00 thuộc cửa sổ kế tiếp.

Việc một sự kiện đến lúc 01:07 không khiến nó tự thuộc cửa sổ 01:05 nếu event time của nó là 01:03. Quy tắc cửa sổ phải dựa trên đồng hồ được chọn và được công bố.

### Sự kiện đến muộn và điều chỉnh nhóm

Ví dụ một sự kiện bán hàng `o7` có event time 01:04 nhưng đến sau khi hệ thống đã phát kết quả cửa sổ 01:00. Cần chính sách:

1. Bỏ hoặc quarantine nếu đã quá ngưỡng lateness, đồng thời đếm sự kiện bị loại.
2. Chấp nhận và **cập nhật** cửa sổ cũ, phát `upsert` có phiên bản mới.
3. Phát `retraction/delta` để consumer điều chỉnh kết quả đã công bố.

Nếu một bản cập nhật sửa cả `region` hoặc `eventTime` của một giao dịch trước đó, phải **trừ đóng góp ở nhóm/cửa sổ cũ** và **cộng đóng góp ở nhóm/cửa sổ mới**. Chỉ cộng giá trị mới sẽ dẫn tới double count.

### Tính duy nhất và state TTL

Khử trùng lặp theo `eventId` cần xác định phạm vi thời gian. Sau khi TTL xóa khóa khỏi state, cùng event phát lại có thể đi qua lần nữa; không được hứa chống trùng vĩnh viễn nếu thực tế state chỉ lưu trong một khoảng thời gian. Việc chọn TTL liên hệ trực tiếp với retry, độ trễ, watermark và giới hạn bộ nhớ.

### Điều tiết tải

Một số nhóm có thể xuất hiện thường xuyên hơn nhiều so với các nhóm khác, chẳng hạn mọi sự kiện đều rơi vào khu vực HCM. Đây là **key skew**: một partition phải xử lý nhiều tải và giữ state nóng. Có thể cân nhắc chia nhỏ cục bộ để tổng hợp trước rồi merge, miễn phép gộp kết hợp đúng và trạng thái được cập nhật chính xác.

Backpressure có thể kéo dài thời gian lưu state của cửa sổ, tăng độ trễ công bố và độ trễ lookup tham chiếu. Cần theo dõi số key đang hoạt động, state bytes, số cửa sổ mở, event-time lag, processing lag và tỷ lệ lỗi/quarantine.

## 14. Xử lý phân tán và stream song song

### Java `parallelStream`

Java Stream API có thể gom theo `groupingBy` trong parallel stream nếu collector tuân theo hợp đồng; runtime có thể tạo accumulator riêng rồi kết hợp kết quả. Không tự cập nhật `HashMap` dùng chung bên trong `forEach`:

```java
// Không an toàn: nhiều luồng cùng sửa một HashMap thường.
Map<String, Long> shared = new java.util.HashMap<>();
orders.parallelStream().forEach(order ->
    shared.merge(order.region(), 1L, Long::sum)
);
```

Cách phù hợp hơn là:

```java
Map<String, Long> counts = orders.parallelStream()
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.counting()
    ));
```

`Collectors.groupingByConcurrent` có thể giảm một số chi phí gộp trong trường hợp thích hợp và dùng concurrent map, nhưng kết quả có thể **không bảo toàn encounter order trong các list downstream**. Chọn nó khi thứ tự không phải hợp đồng đầu ra, sau khi kiểm tra hiệu năng và tính đúng đắn.

### Hợp nhất giữa các partition

Nếu mỗi worker tính `Summary` cho một phần dữ liệu, việc merge đúng có dạng:

```text
Partition A: HCM -> (count=3, paid=2, refunded=20)
Partition B: HCM -> (count=2, paid=1, refunded=0)

Merge HCM:
  count = 3 + 2 = 5
  paidCount = 2 + 1 = 3
  refundedAmount = 20 + 0 = 20
  paidAmount được cộng tương tự
```

Đừng merge chỉ những giá trị hiển thị cuối như trung bình hoặc tỷ lệ mà không giữ mẫu số. Với nhiều đơn vị tiền, cần giữ currency trong khóa hoặc đổi đơn vị theo chính sách có thời điểm và version cụ thể.

**Tính xác định:** số nhóm và tổng tiền có thể ổn định dù thứ tự trả map thay đổi. Khi xuất báo cáo, nếu cần thứ tự, sắp danh sách kết quả theo `region`, `windowStart` hoặc `netAmount DESC` kèm tie-break xác định. Không dùng thứ tự hoàn thành task hay thứ tự duyệt `HashMap` làm nghiệp vụ.

### Đảm bảo kết quả sau sự cố

Trong xử lý phân tán, keyed state, checkpoint, source offset và sink cần phối hợp với nhau. Nếu kết quả đã được ghi nhưng checkpoint chưa hoàn thành, replay có thể phát lại. Sink dùng khóa như `(region, windowStart, ruleVersion)` để `upsert` hoặc event hiệu chỉnh có ID rõ ràng sẽ giúp tránh nhân tổng; nhưng **exactly-once end-to-end** phụ thuộc toàn bộ hệ thống, không chỉ `groupBy`.

## 15. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng hai `filter` độc lập rồi cộng số dòng | Dòng thỏa cả hai điều kiện bị đếm hai lần | Phân biệt multi-label với partition loại trừ |
| Dùng một Boolean `isPaid` để đại diện mọi trạng thái | Mất khác biệt giữa CANCELLED, REFUNDED và PENDING | Dùng enum classifier hoặc nhiều nhánh có nghĩa |
| `groupingBy` trả `null` key | Exception khi collect | Chính sách `UNASSIGNED`/quarantine trước group |
| Group trước normalize key | `" hcm "` và `"HCM"` bị tách nhóm | Canonicalize theo schema trước |
| Dùng `amount == 0` để nhận diện missing | Làm mất giao dịch giá trị 0 thực | Phân biệt missing, invalid và zero |
| Group sau join một-nhiều rồi đếm đơn hàng | Số lượng đơn tăng theo số bản ghi khớp join | Đếm distinct identity hoặc chỉnh cardinality join |
| Aggregate tất cả retry của event | Doanh thu bị nhân đôi | Dedup/idempotency/correction trước aggregate |
| `toMap(key, value)` không có merge khi key trùng | Exception với dữ liệu bình thường | `groupingBy` hoặc `toMap` có merge đúng |
| Dựa vào thứ tự `HashMap` khi xuất báo cáo | Thứ tự hiển thị không xác định | Sort kết quả và tie-break |
| Dùng danh sách nhóm lớn trong streaming vô hạn | State và bộ nhớ tăng không kiểm soát | Window/TTL và accumulator có kích thước giới hạn |
| Cộng trung bình nhóm để ra trung bình toàn cục | Sai trọng số | Merge `sum` và `count` |
| Phát bảng tổng rồi tiếp tục sửa cùng object | Consumer quan sát kết quả thay đổi ngầm | Xuất snapshot bất biến với version |

## 16. Kiểm thử việc chia tập và tổng hợp

Một phép thử tốt phải kiểm tra **tập nào chứa những ID nào**, rồi mới kiểm tra số tiền/tổng.

| Tình huống | Đầu vào | Điều phải đúng |
| --- | --- | --- |
| Hai nhánh Boolean | PAID và không PAID | Mỗi bản ghi ở một nhánh; tổng hai count bằng input |
| Ba trạng thái | PAID/CANCELLED/REFUNDED | Không nhầm REFUNDED với CANCELLED |
| Nhóm rỗng | Không có giao dịch REFUNDED | Có quy ước rõ cho nhóm không tồn tại / 0 |
| Khóa alias | `" hcm "` và `"HCM"` | Cùng nhóm sau chuẩn hóa hợp lệ |
| Khóa thiếu | `region=null` | Không exception ngoài ý muốn hoặc gán nhầm vùng |
| Nhóm chồng lấp | Một PAID tại HCM | Được đếm trong hai nhãn nếu multi-label; không cộng để ra unique count |
| Số 0 | PAID amount 0 | Vẫn là PAID hợp lệ, không bị xem là missing |
| Bản lặp | Hai event cùng eventId | Theo hợp đồng dedup, không tự nhân tổng |
| Ranh giới window | 01:04:59.999Z và 01:05:00Z | Nằm ở hai cửa sổ liên tiếp |
| Dữ liệu đến muộn | Event 01:03 đến khi đã phát window 01:00 | Upsert/retraction/drop theo policy có thể kiểm chứng |
| Thay khóa nhóm | Rev mới chuyển HCM sang HN | Trừ nhóm cũ, cộng nhóm mới đúng một lần |
| Parallel/replay | Cùng multiset sau dedup | Cùng count/amount theo khóa dù thứ tự duyệt map khác |
| Join một-nhiều | Một đơn khớp hai dòng sản phẩm | Không vô tình đếm hai đơn nếu metric là số đơn |
| Số tiền khác currency | USD và VND | Không tổng trực tiếp khi chưa xử lý đơn vị |

### Kiểm tra bất biến đối soát

Với ví dụ `ConditionalGroupingDemo`, có thể xác minh thêm:

```java
long partitionCount = partition.values().stream()
    .mapToLong(List::size)
    .sum();

long regionCount = regions.values().stream()
    .mapToLong(Summary::totalCount)
    .sum();

long windowCount = windows.values().stream()
    .mapToLong(Summary::totalCount)
    .sum();

if (partitionCount != orders.size()
        || regionCount != orders.size()
        || windowCount != orders.size()) {
    throw new AssertionError("Lost or duplicated rows");
}
```

Ba phép đối soát có ý nghĩa ở đây vì mỗi `Order` được đưa đúng một lần vào mỗi cách phân hoạch, và không có bản ghi không hợp lệ hoặc chưa gán khóa. Chúng không thể được áp dụng nguyên xi khi một sự kiện được mở rộng thành nhiều nhãn hoặc nhiều cửa sổ trượt.

### Kiểm tra tính kết hợp của `Summary.plus`

```java
Summary a = Summary.of(orders.get(0));
Summary b = Summary.of(orders.get(1));
Summary c = Summary.of(orders.get(3));

Summary left = a.plus(b).plus(c);
Summary right = a.plus(b.plus(c));

if (!left.equals(right)) {
    throw new AssertionError("Summary merge is not associative");
}
```

Đây là một tình huống minh họa; để dùng với tập dữ liệu thực, kiểm thử thêm nhiều tổ hợp, số lượng lớn, giới hạn kiểu `long` và quy tắc scale của `BigDecimal`. Với hệ thống tài chính, xác định cách xử lý tràn số đếm hoặc dữ liệu tiền tệ vượt miền hợp lệ trước khi triển khai.

## 17. Bài tập vận dụng

Một nền tảng thương mại điện tử nhận các sự kiện `OrderEvent` gồm `eventId`, `orderId`, `customerId`, `region`, `status`, `amount`, `currency`, `eventTime` và `revision`. Nguồn có thể gửi lại event, cập nhật revision và thay đổi trạng thái từ `PAID` sang `REFUNDED`. Dashboard cần số đơn, doanh thu ròng theo khu vực, trạng thái và cửa sổ 5 phút; nhóm marketing cần các nhãn `VIP`, `NEW` và `HIGH_VALUE`.

Yêu cầu:

1. Vẽ sơ đồ `ingest → parse → normalize → dedup/resolve → classify → group → aggregate → sink`. Xác định stage nào có thể tạo thêm hoặc loại bản ghi.
2. Thiết kế classifier tạo **một bucket** trong các nhóm `PAID`, `CANCELLED`, `REFUNDED`, `UNKNOWN`. Xác định điều kiện nào bắt buộc và cách xử lý `status=null`.
3. Viết Java `partitioningBy` cho điều kiện “đã thanh toán”, `groupingBy` theo `(region, status)` và downstream collector tính `count`, `paidAmount`, `refundedAmount`.
4. Thiết kế phép gắn nhiều nhãn marketing. Giải thích vì sao không được cộng số lượng `VIP + NEW + HIGH_VALUE` để suy ra số khách hàng duy nhất.
5. Với một đơn ở HCM có rev 1 PAID amount 100 và rev 2 REFUNDED amount 20, đề xuất chính sách cập nhật aggregate tùy cách nguồn biểu diễn trạng thái hay delta; ghi rõ trường hợp nào cần trừ phần đóng góp cũ.
6. Mô tả cách phân nhóm cửa sổ 5 phút theo event time, handling late event, watermark, TTL và sink hỗ trợ cập nhật kết quả.
7. Thiết kế kiểm thử tính đầy đủ của phân hoạch, bảo toàn số lượng theo group, thay đổi alias, retry, duplicate event, nhiều partition và currency khác nhau.
8. Đề xuất metric cho độ phủ nhóm, số giao dịch chưa gán vùng, tỷ lệ lỗi parse, số nhãn trung bình trên bản ghi và độ trễ xử lý.

**Tiêu chí hoàn thành:** một người đọc hợp đồng biết một bản ghi có thể xuất hiện ở bao nhiêu tập, điều kiện nào có quyền ưu tiên, tổng từng nhóm được tính theo mẫu số nào, trường hợp nào bị quarantine, và làm sao đối soát được tổng cuối cùng với đầu vào.

## Ghi nhớ

**Chia dữ liệu thành các tập theo điều kiện** là một quyết định về ngữ nghĩa, không chỉ là thao tác gọi `filter` hoặc `groupingBy`. Cần xác định các tập có loại trừ nhau hay chồng lấp, liệu chúng bao phủ toàn bộ dữ liệu, nguồn nào cung cấp khóa và bản ghi thiếu/sai được xử lý ở đâu.

Trong DATA_PROCESSING, hãy chuẩn hóa khóa trước group, giải quyết retry/revision trước tính tổng, dùng `partitioningBy` cho hai nhánh Boolean, `groupingBy` cho các nhóm theo khóa, `flatMap` khi thật sự cần nhiều nhãn, và accumulator có phép gộp đúng khi làm việc theo batch, streaming hoặc phân tán. Kết quả phải đi kèm các bất biến đối soát, chính sách cửa sổ/late event và ranh giới trạng thái rõ ràng để có thể kiểm chứng và tái lập.

