# Kết hợp điều kiện AND, OR và NOT đúng ý nghĩa

## 1. Vì sao một dấu ngoặc có thể làm sai cả pipeline?

Trong **DATA_PROCESSING**, sau khi đọc và chuẩn hóa dữ liệu, pipeline thường phải **lọc** bản ghi đủ điều kiện, **định tuyến** chúng tới những nhánh xử lý khác nhau, rồi mới biến đổi, join, gom nhóm hoặc tổng hợp. Java Collections và Stream API hỗ trợ những thao tác này rất thuận tiện, nhưng kết quả chỉ đúng khi biểu thức điều kiện phản ánh chính xác quy tắc nghiệp vụ.

Giả sử hệ thống giao hàng có yêu cầu:

> Đưa đơn đang hoạt động, thuộc khu vực nội địa, **có mức ưu tiên cao hoặc là khách VIP**, và **không bị nghi ngờ gian lận** vào luồng xử lý nhanh.

Biểu thức sau dễ xuất hiện khi viết vội:

~~~java
boolean fast = isVip || priority >= 8 && !suspectedFraud;
~~~

Java ưu tiên `&&` trước `||`, vì vậy chương trình hiểu đây là:

~~~java
boolean fast = isVip || (priority >= 8 && !suspectedFraud);
~~~

Một đơn VIP bị đánh dấu nghi ngờ gian lận vẫn nhận `fast = true`. Trong khi đó, yêu cầu nghiệp vụ thực tế cần:

~~~java
boolean fast = (isVip || priority >= 8) && !suspectedFraud;
~~~

Đây là **lỗi ý nghĩa**, dù mã vẫn biên dịch và chạy bình thường. Trước khi triển khai, phải xác định từng điều kiện có nghĩa gì, các nhóm được kết hợp ra sao và trường hợp thiếu/không hợp lệ được xử lý thế nào.

Trong chương **Lọc và định tuyến**, mục tiêu của bài này là chuyển điều kiện nghiệp vụ thành biểu thức AND, OR, NOT có thể kiểm thử, rồi đưa chúng vào pipeline mà không làm rơi bản ghi hoặc định tuyến sai.

## 2. Hiểu đúng ba phép toán logic

Giả sử A và B là hai điều kiện đã được xác định, đều trả về kiểu `boolean` (chỉ có `true` hoặc `false`).

| A | B | A AND B (`A && B`) | A OR B (`A \|\| B`) | NOT A (`!A`) |
| --- | --- | --- | --- | --- |
| false | false | false | false | true |
| false | true | false | true | true |
| true | false | false | true | false |
| true | true | true | true | false |

- **AND (`&&`)**: tất cả điều kiện bắt buộc phải đúng. Ví dụ đơn phải *đang hoạt động* **và** *có khu vực hợp lệ*.
- **OR (`||`)**: ít nhất một điều kiện đúng. Ví dụ được ưu tiên nếu *VIP* **hoặc** *điểm ưu tiên từ 8 trở lên*. OR trong lập trình mặc định là **OR bao hàm**: cả hai điều kiện cùng đúng vẫn cho true.
- **NOT (`!`)**: đảo kết quả của **một điều kiện đã được xác định**. Ví dụ `!suspectedFraud` là “không bị gắn cờ nghi ngờ gian lận” nếu `suspectedFraud` là boolean đáng tin cậy. Nó không tự chứng minh đơn an toàn khi dữ liệu nghi ngờ gian lận bị thiếu.

Câu “chọn khách VIP **hoặc** khách ưu tiên cao” đôi khi được người viết yêu cầu hiểu theo nghĩa “chỉ một trong hai”. Đó là **XOR**, khác OR bao hàm. Với boolean, XOR được biểu diễn bằng `A ^ B` hoặc `A != B`, nhưng chỉ dùng khi nghiệp vụ thực sự yêu cầu **đúng một** điều kiện.

### 2.1. Chuyển lời nói thành nhóm điều kiện

Cần phân biệt các phát biểu:

| Yêu cầu | Biểu thức | Điểm cần chú ý |
| --- | --- | --- |
| Có A và B | `A && B` | Cả hai là bắt buộc |
| Có A hoặc B | `A \|\| B` | Cả hai cùng đúng vẫn được chấp nhận |
| Không có A | `!A` | A phải có ngữ nghĩa boolean xác định |
| A, đồng thời có B hoặc C | `A && (B \|\| C)` | A bắt buộc cho cả nhánh B và C |
| A hoặc B, nhưng không có C | `(A \|\| B) && !C` | C chặn **cả** A lẫn B |
| Không có cả A lẫn B | `!A && !B` | Tương đương `!(A \|\| B)` |
| Không đồng thời có A và B | `!(A && B)` | Vẫn có thể có riêng A hoặc riêng B |

Khi một yêu cầu dùng từ “**và**”, “**hoặc**”, “**ngoại trừ**”, “**miễn là**”, “**nếu**”, “**trừ khi**”, người triển khai nên xác nhận **phạm vi** của từng mệnh đề, tránh ghép toán tử theo cảm giác.

## 3. Thứ tự ưu tiên, dấu ngoặc và short-circuit trong Java

### 3.1. Thứ tự ưu tiên

Trong các toán tử logic đang xét, Java đánh giá độ ưu tiên cú pháp theo thứ tự:

1. `!` — NOT.
2. `&&` — AND.
3. `||` — OR.

Ví dụ:

~~~java
boolean result = a || b && !c;
// Tương đương: a || (b && (!c))
// Không tương đương: (a || b) && (!c)
~~~

Với `a = true`, `b = false` và `c = true`, biểu thức đầu trả true, còn biểu thức có ngoặc `(a || b) && !c` trả false. Một phép kiểm thử chỉ dùng các giá trị mà cả hai biểu thức cùng cho kết quả có thể không phát hiện lỗi; cần chủ động chọn ca **phân biệt hai cách hiểu**.

**Quy ước nên áp dụng:** dùng dấu ngoặc để thể hiện nhóm nghiệp vụ ngay cả khi đã nhớ thứ tự ưu tiên. Người đọc mã sẽ kiểm chứng được hợp đồng mà không cần tính nhẩm độ ưu tiên.

### 3.2. Short-circuit là hành vi đánh giá biểu thức, không phải quy tắc nghiệp vụ

Trong Java:

- Với `A && B`, nếu A là false thì B **không được gọi**.
- Với `A || B`, nếu A là true thì B **không được gọi**.
- `!A` lấy phủ định của A sau khi A được đánh giá.

Điều này có ích để kiểm tra null trước khi truy cập giá trị:

~~~java
boolean hasRegion = order != null
        && order.region() != null
        && !order.region().isBlank();
~~~

Nếu `order == null`, các biểu thức ở phía sau không chạy. Cách viết theo thứ tự ngược lại có thể gây `NullPointerException`.

Tuy nhiên, **không được dựa vào việc filter có gọi một hàm hay không để thực hiện hiệu ứng phụ**. Ví dụ `isVip || sendAuditEvent(order)` có thể bỏ qua việc audit khi đơn VIP. Nếu audit bắt buộc cho mọi bản ghi, hãy đặt nó thành một bước riêng, không giấu trong predicate.

Toán tử `&` và `|` cũng có thể áp dụng cho boolean trong Java nhưng **đánh giá cả hai vế**, khác hành vi short-circuit của `&&` và `||`. Tránh thay thế tùy tiện, nhất là khi một vế có thể null hoặc tốn chi phí truy vấn.

## 4. Phủ định đúng phạm vi: quy tắc De Morgan

Hai quy tắc logic cổ điển giúp đọc và kiểm tra biểu thức phức tạp:

\[
\neg(A\lor B)=(\neg A)\land(\neg B)
\]

\[
\neg(A\land B)=(\neg A)\lor(\neg B)
\]

Trong Java boolean:

~~~java
!(isVip || priority >= 8)
// Tương đương:
!isVip && priority < 8

!(isVip && priority >= 8)
// Tương đương:
!isVip || priority < 8
~~~

Các phép thay thế trên giả định `priority` là số hợp lệ và không có trường hợp không xác định cần xử lý riêng.

Phân biệt:

- **Không phải (VIP hoặc ưu tiên cao):** phải vừa *không VIP* **và** *không ưu tiên cao*.
- **Không phải (VIP và ưu tiên cao):** chỉ cần *không VIP* **hoặc** *không ưu tiên cao*.

Nếu viết sai `!(A || B)` thành `!A || !B`, một đơn có A = true và B = false sẽ bị nhận sai: vế trái false, vế phải true.

**NOT cần một phạm vi rõ ràng.** Ví dụ “không có khách VIP **hoặc** ưu tiên cao” có thể bị hiểu thành `!isVip || high` hoặc `!(isVip || high)`. Hãy viết lại yêu cầu thành câu không mơ hồ trước khi áp vào code.

## 5. Null, thiếu trường và dữ liệu không hợp lệ có thể đổi ý nghĩa NOT

Boolean Java nguyên thủy có hai giá trị, nhưng dữ liệu đi vào từ JSON, SQL, CSV hoặc sự kiện streaming có thể là **thiếu trường**, `null`, chuỗi rỗng, sai kiểu hoặc một trạng thái “chưa xác minh”. Không được ép chúng thành false chỉ để biểu thức NOT trả về true.

Giả sử `suspectedFraud` có nghĩa “đã được bộ kiểm tra gian lận đánh dấu nghi ngờ”. Có ba trạng thái nghiệp vụ cần phân biệt:

| Trạng thái nguồn | Ý nghĩa | Có thể suy ra `!suspectedFraud` an toàn? |
| --- | --- | --- |
| `true` | Đã gắn cờ nghi ngờ | Không, phải chuyển nhánh xem xét |
| `false` đã được kiểm tra hợp lệ | Đã được kiểm tra và không gắn cờ | Có thể tiếp tục theo các điều kiện còn lại |
| Thiếu/null/chưa có kết quả kiểm tra | Chưa biết hoặc lỗi đầu vào | **Không**; chuyển chờ kiểm tra/quarantine theo hợp đồng |

Ví dụ Java dưới đây bảo vệ điều kiện khi dùng `Boolean` có thể null:

~~~java
Boolean fraudFlag = null; // Chưa có kết quả xác minh.
boolean verifiedNotFraud = Boolean.FALSE.equals(fraudFlag);
// false khi fraudFlag == null; không cho qua bằng phép !.
~~~

`Boolean.FALSE.equals(flag)` chỉ phù hợp nếu hợp đồng cho rằng **chỉ false tường minh** được tính là “đã xác minh không nghi ngờ”. Với JSON thiếu khóa, muốn phân biệt missing và explicit null cần giữ presence từ parser; một `Boolean` nullable đơn lẻ có thể không đủ.

### 5.1. SQL có logic ba giá trị

Trong SQL, một phép so sánh với `NULL` thường trả về **UNKNOWN**, khác với false. Ví dụ:

~~~sql
SELECT order_id
FROM orders
WHERE NOT (region = 'HCM');
~~~

Bản ghi có `region IS NULL` thường **không** xuất hiện, vì `NOT UNKNOWN` vẫn là UNKNOWN và `WHERE` chỉ giữ các dòng có điều kiện là TRUE. Trong Java, biểu thức:

~~~java
boolean notHcm = !"HCM".equals(region);
~~~

lại trả true khi `region == null`. Do đó, cùng một câu chữ “không phải HCM” có thể có kết quả khác nếu chưa có chính sách cho null.

Nếu nghiệp vụ muốn **bao gồm rõ** các bản ghi chưa có vùng, SQL có thể viết `region IS NULL OR region <> 'HCM'`; còn nếu dữ liệu thiếu vùng cần cách ly, hãy lọc/định tuyến lỗi trước thay vì lặng lẽ đưa vào một nhánh “không HCM”.

Các biểu thức điều kiện phải được kiểm tra ở **ngữ nghĩa của từng công nghệ**. SQL `AND`, `OR`, `NOT` chịu logic ba giá trị đối với null; Java `&&`, `||`, `!` áp dụng cho boolean. Việc chuyển predicate giữa các tầng cần có test cùng dữ liệu biên.

## 6. Thiết kế quy tắc lọc và định tuyến từ hợp đồng nghiệp vụ

Bài toán minh họa tiếp tục với đơn giao hàng đã được chuẩn hóa. Mỗi đơn có:

- `orderId`: mã đơn duy nhất.
- `region`: mã khu vực (HCM, HN, DN là khu vực nội địa trong **ví dụ**; SG là một khu vực khác vẫn được phép đi tuyến tiêu chuẩn).
- `status`: `ACTIVE` hoặc `PAUSED`.
- `vip`: đã xác định khách VIP hay không.
- `priority`: số nguyên từ 0 đến 10.
- `suspectedFraud`: trạng thái nghi ngờ gian lận đã được nguồn kiểm tra, có giá trị boolean hợp lệ.

Chọn **một và chỉ một** tuyến cho mỗi bản ghi:

| Tuyến | Điều kiện theo thứ tự ưu tiên | Hành động ví dụ |
| --- | --- | --- |
| **QUARANTINE** | Bản ghi sai schema, thiếu dữ liệu bắt buộc hoặc giá trị ngoài miền | Cách ly với lý do, không đưa vào xử lý nghiệp vụ |
| **REVIEW** | Bản ghi hợp lệ nhưng có cờ nghi ngờ gian lận | Chuyển tới luồng xem xét |
| **HOLD** | Không nghi ngờ nhưng đơn không còn trạng thái ACTIVE | Tạm giữ, chưa tiến hành giao |
| **EXPRESS** | Đơn ACTIVE, không nghi ngờ, thuộc nội địa, **VIP hoặc ưu tiên ≥ 8** | Xử lý nhanh |
| **STANDARD** | Bản ghi hợp lệ còn lại | Xử lý tiêu chuẩn |

Thứ tự kiểm tra là **một phần của hợp đồng**: một đơn VIP có cờ gian lận phải đi REVIEW; một đơn thiếu region phải đi QUARANTINE dù có điểm ưu tiên rất cao. Cách phân nhánh “điều kiện đầu tiên khớp” (**first-match**) đảm bảo mỗi đơn chỉ tới một tuyến.

Đối với tuyến EXPRESS, điều kiện đầy đủ là:

\[
E=V\land \neg F\land A\land D\land (P\lor H)
\]

Trong đó V = bản ghi hợp lệ; F = nghi ngờ gian lận; A = trạng thái ACTIVE; D = nội địa; P = VIP; H = ưu tiên ≥ 8. Cách đặt ngoặc thể hiện rõ “VIP **hoặc** ưu tiên cao” nằm trong nhóm điều kiện bắt buộc còn lại.

### 6.1. Ví dụ có đủ tình huống phân biệt

| Đơn | Status | Khu vực | VIP | Điểm | Nghi ngờ | Tuyến kỳ vọng | Lý do |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| DH01 | ACTIVE | HCM | false | 9 | false | EXPRESS | Nội địa, ưu tiên cao |
| DH02 | ACTIVE | HN | true | 2 | false | EXPRESS | Nội địa, VIP |
| DH03 | ACTIVE | SG | false | 9 | false | STANDARD | Không thuộc nhóm nội địa được chọn |
| DH04 | PAUSED | HCM | true | 10 | false | HOLD | Không ACTIVE dù đủ điều kiện ưu tiên |
| DH05 | ACTIVE | HCM | true | 9 | true | REVIEW | Cờ gian lận chặn cả VIP lẫn ưu tiên cao |
| DH06 | ACTIVE | *thiếu* | false | 8 | false | QUARANTINE | Thiếu trường bắt buộc |
| DH07 | ACTIVE | DN | false | 3 | false | STANDARD | Nội địa nhưng không VIP hoặc ưu tiên cao |
| DH08 | ACTIVE | HCM | false | 8 | false | EXPRESS | Điểm đúng ngưỡng 8 |
| DH09 | ACTIVE | HCM | false | 7 | false | STANDARD | Điểm dưới ngưỡng 8 |

Các bản ghi trên có **9 đơn**: EXPRESS 3, STANDARD 3, HOLD 1, REVIEW 1, QUARANTINE 1. Một hệ thống chỉ lọc `express = true` rồi bỏ hết phần còn lại sẽ không còn đủ thông tin để đối soát những đơn phải chờ, rà soát hoặc cách ly.

## 7. Java 17: xây predicate có ý nghĩa và route toàn phần

Đoạn mã sau dùng Java Collections và Stream API. Dữ liệu đã qua parse kiểu; kiểm tra `valid` bảo vệ các trường bắt buộc trước khi gọi những phép so sánh ở các nhánh khác. Mỗi tuyến trả về một giá trị `Route` duy nhất, không phát sinh hiệu ứng phụ trong predicate.

~~~java
import java.util.*;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public final class FilteringAndRouting {
    private FilteringAndRouting() {}

    enum Status { ACTIVE, PAUSED }
    enum Route { QUARANTINE, REVIEW, HOLD, EXPRESS, STANDARD }

    record Order(
            String orderId,
            String region,
            Status status,
            boolean vip,
            int priority,
            boolean suspectedFraud) {}

    private static final Set<String> DOMESTIC = Set.of("HCM", "HN", "DN");

    static boolean valid(Order o) {
        return o != null
                && o.orderId() != null
                && !o.orderId().isBlank()
                && o.region() != null
                && !o.region().isBlank()
                && o.status() != null
                && o.priority() >= 0
                && o.priority() <= 10;
    }

    static boolean express(Order o) {
        return valid(o)
                && o.status() == Status.ACTIVE
                && !o.suspectedFraud()
                && DOMESTIC.contains(o.region())
                && (o.vip() || o.priority() >= 8);
    }

    // First-match routing: chỉ một Route trên mỗi Order.
    static Route route(Order o) {
        if (!valid(o)) return Route.QUARANTINE;
        if (o.suspectedFraud()) return Route.REVIEW;
        if (o.status() != Status.ACTIVE) return Route.HOLD;
        if (express(o)) return Route.EXPRESS;
        return Route.STANDARD;
    }

    static Map<Route, Long> countByRoute(List<Order> input) {
        return input.stream()
                .collect(Collectors.groupingBy(
                        FilteringAndRouting::route,
                        () -> new EnumMap<>(Route.class),
                        Collectors.counting()));
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("DH01", "HCM", Status.ACTIVE, false, 9, false),
                new Order("DH02", "HN",  Status.ACTIVE, true,  2, false),
                new Order("DH03", "SG",  Status.ACTIVE, false, 9, false),
                new Order("DH04", "HCM", Status.PAUSED, true, 10, false),
                new Order("DH05", "HCM", Status.ACTIVE, true,  9, true),
                new Order("DH06", null,  Status.ACTIVE, false, 8, false),
                new Order("DH07", "DN",  Status.ACTIVE, false, 3, false),
                new Order("DH08", "HCM", Status.ACTIVE, false, 8, false),
                new Order("DH09", "HCM", Status.ACTIVE, false, 7, false));

        Map<Route, Long> counts = countByRoute(orders);
        for (Route route : Route.values()) {
            System.out.println(route + ": "
                    + counts.getOrDefault(route, 0L));
        }

        // Lọc riêng tuyến EXPRESS khi cần chuyển tiếp tới sink tương ứng.
        Predicate<Order> isExpress = FilteringAndRouting::express;
        List<Order> expressOrders = orders.stream()
                .filter(isExpress)
                .toList();
        System.out.println("EXPRESS order count: " + expressOrders.size());
    }
}
~~~

Kết quả bộ đếm kỳ vọng: `QUARANTINE: 1`, `REVIEW: 1`, `HOLD: 1`, `EXPRESS: 3` và `STANDARD: 3`. Với quy tắc một tuyến trên mỗi đơn, tổng số đếm phải bằng 9.

Trong thực tế, `region` và các flag nên được chuẩn hóa và xác nhận miền giá trị từ đầu. Ví dụ chọn SG là mã vùng hợp lệ nhưng không thuộc nhóm DOMESTIC; nếu hệ thống thực không hỗ trợ SG, nó phải vào QUARANTINE trước. Một giá trị `suspectedFraud` chưa có kết quả kiểm tra **không nên** được tự đặt thành false chỉ để phù hợp kiểu `boolean` trong mã. Cần thêm trạng thái/chính sách dữ liệu thiếu trước khi dựng `Order`.

### 7.1. Kết hợp bằng Predicate.and(), or(), negate()

Java `Predicate<T>` cho phép ghép những điều kiện nhỏ, có tên và dễ kiểm thử:

~~~java
Predicate<FilteringAndRouting.Order> valid =
        FilteringAndRouting::valid;
Predicate<FilteringAndRouting.Order> active =
        o -> o.status() == FilteringAndRouting.Status.ACTIVE;
Predicate<FilteringAndRouting.Order> notFraud =
        o -> !o.suspectedFraud();
Predicate<FilteringAndRouting.Order> domestic =
        o -> Set.of("HCM", "HN", "DN").contains(o.region());
Predicate<FilteringAndRouting.Order> vip =
        FilteringAndRouting.Order::vip;
Predicate<FilteringAndRouting.Order> highPriority =
        o -> o.priority() >= 8;

Predicate<FilteringAndRouting.Order> expressRule =
        valid.and(active)
             .and(notFraud)
             .and(domestic)
             .and(vip.or(highPriority));

Predicate<FilteringAndRouting.Order> notExpress =
        expressRule.negate();
~~~

Đoạn này minh họa cách **xây** predicate, có thể đặt trong cùng package hoặc bên trong class nếu muốn truy cập các kiểu lồng nhau không public. Các phương thức `and()` và `or()` của `Predicate` thực hiện kết hợp short-circuit; `negate()` phủ định **toàn bộ predicate** được tạo. Quy tắc `valid` ở đầu giúp các phần sau chỉ xử lý đối tượng đủ trường.

**Cẩn thận với `notExpress`:** nó có nghĩa “không thuộc tuyến EXPRESS”, bao gồm cả bản ghi **QUARANTINE**, **REVIEW**, **HOLD** và **STANDARD**. Nó **không** đồng nghĩa “được phép đi tuyến STANDARD”. Vì vậy, để định tuyến an toàn hãy phân loại từng bản ghi bằng `route()`; không dùng phủ định của một điều kiện nghiệp vụ để tự động suy ra tuyến đối lập.

## 8. Lọc khác với định tuyến: làm rõ ngữ nghĩa đầu ra

**Lọc** thường trả lời câu hỏi “bản ghi này có được đi tiếp qua bước hiện tại không?”. Với Stream API:

~~~java
List<FilteringAndRouting.Order> fastLane = orders.stream()
        .filter(FilteringAndRouting::express)
        .toList();
~~~

Dòng bị loại khỏi `fastLane` không nhất thiết là bản ghi lỗi. Nó có thể cần đi tuyến STANDARD, HOLD hoặc REVIEW. Nếu pipeline chỉ có một `filter` mà không ghi nhận số bản ghi rời khỏi luồng, dễ hiểu sai “không xuất hiện” là “không có đơn”.

**Định tuyến độc quyền (exclusive routing)** chọn **đúng một tuyến** theo thứ tự ưu tiên như `route()`. Có thể dùng `groupingBy(FilteringAndRouting::route)` để tạo các nhóm, hoặc đẩy từng tuyến đến sink tương ứng. Những tuyến như QUARANTINE và REVIEW có cơ chế lưu trữ, giám sát và điều kiện retry riêng.

**Định tuyến nhiều nhánh (fan-out routing)** cho phép **một bản ghi đi nhiều nhánh** khi hợp đồng yêu cầu, ví dụ đơn được xử lý nghiệp vụ và đồng thời gửi sang nhánh quan sát chất lượng. Khi đó không thể yêu cầu tổng số bản ghi **qua tất cả các nhánh** bằng số nguồn, vì một đơn có thể xuất hiện nhiều lần ở các nhánh khác nhau. Phải phân biệt **số thực thể duy nhất** với **số lần chuyển tiếp**.

~~~mermaid
flowchart TD
    S["Đơn đã đọc"] --> V{"Hợp lệ?"}
    V -- "Không" --> Q["QUARANTINE"]
    V -- "Có" --> R{"Nghi ngờ gian lận?"}
    R -- "Có" --> F["REVIEW"]
    R -- "Không" --> A{"ACTIVE?"}
    A -- "Không" --> H["HOLD"]
    A -- "Có" --> E{"Nội địa AND (VIP OR ưu tiên >= 8)?"}
    E -- "Có" --> X["EXPRESS"]
    E -- "Không" --> T["STANDARD"]
~~~

Sơ đồ đặt validation và gian lận trước các nhánh khác, giúp người duyệt so sánh trực tiếp thứ tự ưu tiên của code và hợp đồng.

### 8.1. Những biểu thức sai thường gặp

| Ý định | Biểu thức dễ sai | Vì sao sai? | Biểu thức đúng theo ví dụ |
| --- | --- | --- | --- |
| VIP hoặc ưu tiên cao nhưng không gian lận | `vip \|\| high && !fraud` | Cờ gian lận không chặn VIP | `(vip \|\| high) && !fraud` |
| Không thuộc cả hai nhóm | `!vip \|\| !high` | Chấp nhận trường hợp vẫn thuộc một nhóm | `!(vip \|\| high)` |
| Cần ACTIVE và (VIP hoặc high) | `active && vip \|\| high` | High có thể lọt qua dù inactive | `active && (vip \|\| high)` |
| Chỉ các đơn tiêu chuẩn hợp lệ | `!express` | Bao gồm cả REVIEW và QUARANTINE | `route(o) == STANDARD` |
| Loại bỏ bản ghi thiếu khu vực | `!"HCM".equals(region)` | Null bị coi là “không HCM” | Xác thực region trước, sau đó phân loại |
| Giữ mọi đơn để kiểm toán nhưng chỉ xuất EXPRESS | `filter(express)` rồi bỏ dữ liệu còn lại | Mất số liệu các tuyến khác | Route toàn bộ, sau đó xử lý từng tuyến |

## 9. Từ Collection tới batch, streaming và xử lý phân tán

### 9.1. Batch

Với batch, có thể lọc và định tuyến toàn bộ một snapshot đã chốt. Cần lưu `ruleVersion`, phiên bản dữ liệu tham chiếu (ví dụ danh mục vùng), thông số ngưỡng và mốc `asOf` nếu predicate phụ thuộc thời gian. Chạy lại cùng dữ liệu và cùng luật phải phân loại cùng tuyến.

Một lỗi thường gặp là áp `filter` trước phép đếm dùng làm **mẫu số** của KPI. Nếu chỉ số yêu cầu “tỷ lệ đơn EXPRESS trên tổng đơn hợp lệ”, mẫu số phải là tất cả **đơn hợp lệ theo định nghĩa**; không thể lấy số dòng còn lại sau `filter(express)` làm mẫu số. Nếu cách ly dữ liệu lỗi trước tính KPI, phải báo riêng số bản ghi bị cách ly và lý do.

### 9.2. Streaming: thứ tự, cửa sổ và thay đổi trạng thái

Trong streaming, một đơn có thể thay đổi `status`, `priority` hoặc `suspectedFraud` theo sự kiện mới. Hợp đồng phải quyết định định tuyến **mỗi sự kiện** hay **trạng thái hiện hành của đơn**:

- Nếu định tuyến mỗi event, mỗi event có thể nhận route riêng theo nội dung đã chuẩn hóa; retry phải tránh phát cùng event nhiều lần khi sink yêu cầu duy nhất.
- Nếu định tuyến trạng thái đơn, event mới có thể đổi route từ STANDARD sang EXPRESS hoặc từ EXPRESS sang REVIEW. Pipeline phải xử lý cập nhật, thu hồi hoặc đính chính số đếm cũ theo quy tắc, không chỉ cộng một vào nhóm mới.
- Nếu dùng điều kiện thời gian (“trong 15 phút kể từ khi nhận đơn”), phải phân biệt event time và processing time. Dùng đồng hồ hệ thống ngay trong predicate có thể làm cùng sự kiện được phân tuyến khác khi replay; mốc thời gian và ngưỡng cần có định nghĩa có thể tái lập.

Khi tính KPI theo cửa sổ thời gian, watermark và chính sách late event giúp xác định khi nào có thể công bố hoặc điều chỉnh. **Watermark không thay thế** việc xác định điều kiện AND/OR/NOT và các trạng thái dữ liệu thiếu.

### 9.3. Xử lý phân tán và điều tiết tải

Mọi worker/partition phải dùng **cùng phiên bản quy tắc, cùng danh mục vùng và chính sách dữ liệu lỗi**. Nếu worker A coi `vip || high` còn worker B dùng `vip && high`, cùng một tập đầu vào có thể tạo phân phối tuyến khác tùy partition.

Predicate nên là hàm thuần trên dữ liệu đã chuẩn hóa và context phiên bản cố định. Tránh gọi API thay đổi theo thời gian trong mỗi `filter`. Nếu việc kiểm tra bên ngoài thực sự cần thiết, tách bước đó thành dữ liệu đầu vào có dấu thời gian/phiên bản, rồi áp quy tắc định tuyến lên trạng thái đã được xác nhận.

Khi sink REVIEW hoặc QUARANTINE chậm, các nhánh khác có thể phải chịu **backpressure**, có hàng đợi riêng hoặc điều chỉnh tốc độ nhận dữ liệu theo chính sách. Không được “giải phóng tải” bằng cách bỏ âm thầm bản ghi không khớp EXPRESS. Sự kiện lỗi phải được ghi vào dead-letter queue (DLQ)/quarantine với khóa, lý do và metadata đủ để kiểm tra lại.

Để khôi phục, checkpoint/offset nguồn cần nhất quán với trạng thái phân loại và kết quả ghi ra. Nếu xử lý lại một event, cơ chế dedup, upsert hoặc sink idempotent phải ngăn nhân đôi side effect. **Predicate đúng không tự đảm bảo ghi đầu ra exactly-once**.

## 10. Kiểm chứng biểu thức, thứ tự ưu tiên và bất biến

Một bộ test cần có **bảng chân trị**, **ca ranh giới** và **kiểm tra định tuyến toàn phần**, không chỉ kiểm tra một vài đơn “hạnh phúc”.

| Trường hợp | Điều kiện đầu vào | Kỳ vọng |
| --- | --- | --- |
| OR trái đúng, OR phải sai | VIP=true, priority=2, không nghi ngờ | EXPRESS nếu ACTIVE, nội địa, hợp lệ |
| OR trái sai, OR phải đúng | VIP=false, priority=9, không nghi ngờ | EXPRESS nếu các điều kiện khác đúng |
| Cả hai OR đúng | VIP=true, priority=9 | Vẫn EXPRESS một lần khi không nghi ngờ |
| Cả hai OR sai | VIP=false, priority=7 | STANDARD khi ACTIVE, hợp lệ, không nghi ngờ |
| NOT áp cả nhóm | VIP=true, suspectedFraud=true | REVIEW dù VIP |
| Điều kiện bắt buộc sai | PAUSED, VIP=true, priority=10 | HOLD, không EXPRESS |
| Phạm vi khu vực | SG hợp lệ, VIP=true, priority=10 | STANDARD theo hợp đồng minh họa |
| Ngưỡng | Priority=8 và priority=7 | Giá trị 8 đạt ngưỡng, 7 không đạt |
| Thiếu trường | region=null, còn lại đủ ưu tiên | QUARANTINE |
| Dữ liệu sai kiểu | JSON priority="cao" | Lỗi parse/validate, không ép tùy ý |
| Null ở cờ gian lận | Chưa có kết quả kiểm tra | Không tự coi là false; nhánh lỗi/chờ |
| Thay thứ tự input | Đảo thứ tự danh sách đơn | Mỗi orderId vẫn nhận cùng route |
| Cùng event được gửi lại | Retry do lỗi mạng | Không làm số đơn duy nhất của từng tuyến tăng |
| Rule version thay đổi | Ngưỡng từ 8 thành 9 | Được tính là bản luật mới, báo tác động |

**Bất biến hữu ích với định tuyến độc quyền:**

1. Mỗi bản ghi đã được khử trùng theo khóa nguồn phải có **đúng một** route hoặc một trạng thái lỗi có dấu vết theo hợp đồng.
2. `N_input = N_quarantine + N_review + N_hold + N_express + N_standard` với cách đếm cùng một đơn vị quan sát và cùng phạm vi nguồn.
3. Không có đơn nghi ngờ gian lận trong EXPRESS; không có đơn không ACTIVE hoặc ngoài vùng nội địa trong EXPRESS.
4. Tất cả các đơn EXPRESS đều hợp lệ và thỏa `(VIP || priority >= 8)`.
5. Định tuyến một đơn không thay đổi theo thứ tự xử lý nếu dữ liệu, rule version và tham số không thay đổi.
6. Khi retry, tổng hợp theo khóa nghiệp vụ và trạng thái sink sau cam kết phải tương đương với một lần xử lý thành công.

### 10.1. Kiểm thử theo tính chất và ví dụ Java

Kiểm thử theo tính chất có thể tạo toàn bộ các tổ hợp `vip`, `suspectedFraud`, `status`, `domestic`, điểm ưu tiên ở hai phía ngưỡng và trạng thái dữ liệu thiếu. Khi so sánh với bảng quyết định đã duyệt, nó sẽ bắt được các trường hợp `&&`/`||` đặt sai ngoặc.

~~~java
// Đặt trong cùng class FilteringAndRouting hoặc môi trường test phù hợp.
Order vipFraud = new Order(
        "T01", "HCM", Status.ACTIVE, true, 2, true);
assert route(vipFraud) == Route.REVIEW;
assert !express(vipFraud);

Order highInactive = new Order(
        "T02", "HN", Status.PAUSED, false, 10, false);
assert route(highInactive) == Route.HOLD;

Order threshold = new Order(
        "T03", "DN", Status.ACTIVE, false, 8, false);
assert route(threshold) == Route.EXPRESS;

Order missingRegion = new Order(
        "T04", null, Status.ACTIVE, true, 10, false);
assert route(missingRegion) == Route.QUARANTINE;
~~~

Trong test chạy bằng JUnit nên dùng assertion của framework; `assert` Java thông thường có thể bị tắt nếu JVM không bật chế độ assertion. Đoạn trên chủ yếu cho thấy cần kiểm tra trực tiếp **quy tắc ưu tiên** bằng các giá trị dễ làm lộ lỗi.

## 11. Bài tập tự kiểm tra: biểu thức nào đúng?

Giả sử quy tắc: “Chỉ chấp nhận đơn ACTIVE thuộc HCM hoặc HN, và có VIP hoặc priority từ 8, nhưng không nghi ngờ gian lận”. Cho các biến boolean hợp lệ: `active`, `hcm`, `hn`, `vip`, `high`, `fraud`.

**Câu hỏi 1.** Hãy chọn biểu thức:

~~~java
// A
active && hcm || hn && (vip || high) && !fraud

// B
active && (hcm || hn) && (vip || high) && !fraud

// C
(active && (hcm || hn) && vip) || (high && !fraud)
~~~

**Đáp án: B.** A có thể cho đơn HCM ACTIVE vào mà bỏ qua VIP/điểm cao và gian lận; C có thể cho đơn ưu tiên cao không ACTIVE hoặc ngoài vùng vào. B áp **mọi điều kiện bắt buộc** cho cả hai khả năng trong từng nhóm OR.

**Câu hỏi 2.** Biểu thức `!(vip || high)` có phải `!vip || !high` không? — **Không.** Theo De Morgan, nó bằng `!vip && !high`.

**Câu hỏi 3.** Nếu `suspectedFraud` là null trong bản ghi nguồn, `!suspectedFraud` có thể dùng trực tiếp không? — **Không.** Với `Boolean` nullable có thể gây unboxing và `NullPointerException`; nếu tự đặt mặc định false thì có nguy cơ cho đơn chưa được kiểm tra đi EXPRESS. Phải xác định quy tắc xử lý trạng thái chưa biết.

**Câu hỏi 4.** Khi chỉ lọc những đơn EXPRESS, có được xem mọi đơn không qua filter là STANDARD không? — **Không.** Có thể có đơn REVIEW, HOLD và QUARANTINE. Cần phân loại toàn bộ theo các nhánh đã ký kết.

**Câu hỏi 5.** Nếu sau khử trùng, đầu vào có 100 đơn nhưng tổng các tuyến độc quyền chỉ là 97, cần điều tra gì? — Kiểm tra 3 đơn bị rơi ở bước parse/filter, nhánh exception hoặc sink, cũng như việc đếm ở cùng một phạm vi nguồn. **Không tự điền vào STANDARD** để làm khớp số lượng.

Một pipeline lọc và định tuyến đúng cần quy định rõ **đối tượng nào phải thỏa tất cả điều kiện, đối tượng nào chỉ cần thỏa một trong các lựa chọn, phủ định áp vào nhóm nào, dữ liệu thiếu đi đâu và mỗi bản ghi phải xuất hiện ở những tuyến nào**. Khi đặt ngoặc theo ngữ nghĩa nghiệp vụ, kiểm chứng bằng bảng chân trị và đối soát đầu ra, các bước lọc bằng Java Stream hay hệ thống xử lý batch, streaming, phân tán sẽ đưa dữ liệu tới đúng nơi mà không âm thầm làm sai kết quả.
