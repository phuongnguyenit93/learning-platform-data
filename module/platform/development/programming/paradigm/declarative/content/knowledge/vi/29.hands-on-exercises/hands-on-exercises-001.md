# Chuyển bài toán lọc, sắp xếp và tổng hợp từ vòng lặp sang đặc tả

Bài thực hành này bắt đầu từ một chương trình imperative quen thuộc: duyệt danh sách, kiểm tra từng điều kiện, thêm phần tử phù hợp vào danh sách kết quả, tự sắp xếp và tự cộng dồn. Sau đó, ta chuyển cùng bài toán sang SQL, Java Stream và một DSL truy vấn minh họa.

Mục tiêu không phải thay mọi vòng lặp bằng một API mới. Mục tiêu là học cách tách **kết quả cần đạt** khỏi **các bước máy móc để tạo ra kết quả**, chọn abstraction phù hợp và giữ nguyên semantics khi chuyển đổi.

Sau bài này, bạn có thể:

- Nhận diện filter, sort, projection, grouping và aggregation trong mã imperative.
- Viết cùng một yêu cầu bằng SQL và Java Stream.
- Đọc một đặc tả DSL và hiểu engine cần thực hiện điều gì.
- Kiểm tra kết quả bằng dữ liệu nhỏ, xác định tie-breaker và xử lý NULL.
- Nhận biết trường hợp vòng lặp imperative vẫn là lựa chọn rõ ràng hơn.

## 1. Bài toán xuyên suốt

Một cửa hàng lưu đơn hàng với các thuộc tính:

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| orderId | String | Mã đơn hàng |
| customer | String | Khách hàng |
| region | String | Khu vực |
| status | Enum/String | Trạng thái đơn |
| total | Decimal | Tổng tiền |
| orderedAt | Date | Ngày đặt |

Ta dùng cùng một tập dữ liệu trong mọi bài tập:

| orderId | customer | region | status | total | orderedAt |
|---|---|---|---|---:|---|
| O-101 | An | HCM | PAID | 1.500 | 2026-04-01 |
| O-102 | Bình | HN | PENDING | 800 | 2026-04-02 |
| O-103 | Chi | HCM | PAID | 1.000 | 2026-04-02 |
| O-104 | Dũng | DN | CANCELLED | 2.200 | 2026-04-03 |
| O-105 | An | HCM | PAID | 700 | 2026-04-04 |
| O-106 | Hà | HN | PAID | 3.000 | 2026-04-05 |
| O-107 | Chi | HCM | REFUNDED | 1.200 | 2026-04-06 |
| O-108 | Bình | HN | PAID | 1.500 | 2026-04-07 |

Quy ước: số tiền trong bảng dùng dấu chấm phân tách hàng nghìn; trong code, ta dùng decimal chính xác, ví dụ `1500.00`. Không dùng floating-point để cộng tiền.

## 2. Bài toán imperative ban đầu

Yêu cầu: lấy các đơn đã thanh toán có tổng tiền từ 1.000 trở lên, sắp xếp tổng tiền giảm dần; nếu bằng tiền thì mã đơn tăng dần.

Một cách viết bằng vòng lặp:

~~~java
List<Order> selected = new ArrayList<>();

for (Order order : orders) {
    if (order.status() == Status.PAID
            && order.total().compareTo(new BigDecimal("1000")) >= 0) {
        selected.add(order);
    }
}

selected.sort(
    Comparator.comparing(Order::total)
        .reversed()
        .thenComparing(Order::orderId)
);
~~~

Mã này đúng, dễ đọc và hoàn toàn hợp lệ. Nhưng người đọc phải tự nhận diện các ý định:

- Điều kiện chọn dòng: status là PAID.
- Điều kiện ngưỡng: total >= 1.000.
- Thứ tự: total giảm dần.
- Tie-breaker: orderId tăng dần.

Khi bài toán có thêm grouping, distinct, projection hoặc nhiều điều kiện, các vòng lặp lồng nhau và biến accumulator có thể làm ý định bị chìm trong chi tiết cập nhật state.

## 3. Tách các bước imperative thành phép biến đổi dữ liệu

Hãy đánh dấu từng phần của đoạn mã:

| Mã imperative | Ý nghĩa dữ liệu | Abstraction thường dùng |
|---|---|---|
| `if (predicate)` | Chọn các dòng thỏa điều kiện | Filter / WHERE |
| `selected.add(value)` | Thu các dòng phù hợp | Collect |
| Tạo object mới từ field | Chọn cột hoặc biến đổi bản ghi | Projection / SELECT / map |
| `sort(...)` | Định nghĩa thứ tự kết quả | ORDER BY / sorted |
| `sum += amount` | Tính tổng | SUM / reduce |
| Map theo key rồi cộng | Chia nhóm và tổng hợp | GROUP BY / groupingBy |
| Đếm trong vòng lặp | Đếm phần tử | COUNT / counting |

Đây là bước quan trọng nhất khi chuyển đổi: mô tả đúng semantics trước, rồi mới chọn cú pháp của SQL, Stream hay DSL.

Không phải mọi vòng lặp đều có thể thay bằng một phép map/filter. Vòng lặp có trạng thái phụ thuộc thứ tự, I/O, retry hoặc dừng sớm theo điều kiện động có thể cần imperative control flow.

## 4. Chuẩn bị model Java

Ví dụ dùng Java record, enum và BigDecimal:

~~~java
enum Status {
    PAID, PENDING, CANCELLED, REFUNDED
}

record Order(
    String orderId,
    String customer,
    String region,
    Status status,
    BigDecimal total,
    LocalDate orderedAt
) {}
~~~

Tạo dữ liệu:

~~~java
List<Order> orders = List.of(
    new Order("O-101", "An", "HCM", Status.PAID,
        new BigDecimal("1500"), LocalDate.parse("2026-04-01")),
    new Order("O-102", "Bình", "HN", Status.PENDING,
        new BigDecimal("800"), LocalDate.parse("2026-04-02")),
    new Order("O-103", "Chi", "HCM", Status.PAID,
        new BigDecimal("1000"), LocalDate.parse("2026-04-02")),
    new Order("O-104", "Dũng", "DN", Status.CANCELLED,
        new BigDecimal("2200"), LocalDate.parse("2026-04-03")),
    new Order("O-105", "An", "HCM", Status.PAID,
        new BigDecimal("700"), LocalDate.parse("2026-04-04")),
    new Order("O-106", "Hà", "HN", Status.PAID,
        new BigDecimal("3000"), LocalDate.parse("2026-04-05")),
    new Order("O-107", "Chi", "HCM", Status.REFUNDED,
        new BigDecimal("1200"), LocalDate.parse("2026-04-06")),
    new Order("O-108", "Bình", "HN", Status.PAID,
        new BigDecimal("1500"), LocalDate.parse("2026-04-07"))
);
~~~

Các ví dụ Java phía sau dùng các import tương ứng từ `java.util`, `java.util.stream`, `java.math` và `java.time`. Code dùng record và Stream.toList(), vì vậy giả định Java 16 trở lên; với Java cũ hơn, thay record bằng class và dùng Collectors.toList().

## 5. Chuyển filter và sort sang Java Stream

Pipeline khai báo:

~~~java
BigDecimal minimum = new BigDecimal("1000");

List<Order> result = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .sorted(
        Comparator.comparing(Order::total)
            .reversed()
            .thenComparing(Order::orderId)
    )
    .toList();
~~~

Đọc pipeline từ trên xuống:

1. Lấy stream từ orders.
2. Chỉ giữ đơn PAID.
3. Chỉ giữ đơn có total >= minimum.
4. Sắp xếp total giảm dần, rồi orderId tăng dần.
5. Thu kết quả thành List.

Kết quả:

| Thứ tự | orderId | customer | total |
|---:|---|---|---:|
| 1 | O-106 | Hà | 3.000 |
| 2 | O-101 | An | 1.500 |
| 3 | O-108 | Bình | 1.500 |
| 4 | O-103 | Chi | 1.000 |

Có 4 đơn. Tổng tiền của tập kết quả là 7.000.

Lưu ý: Stream pipeline là lazy cho đến terminal operation như `toList()`, `collect()` hoặc `reduce()`. Các intermediate operation mô tả phép biến đổi; terminal operation kích hoạt việc duyệt dữ liệu.

## 6. Cùng yêu cầu bằng SQL

Giả sử dữ liệu nằm trong bảng orders:

~~~sql
SELECT order_id, customer, region, status, total, ordered_at
FROM orders
WHERE status = 'PAID'
  AND total >= 1000
ORDER BY total DESC, order_id ASC;
~~~

SQL mô tả tập dòng và thứ tự cần trả về. Optimizer của database chọn cách đọc bảng, dùng index, join hoặc sort dựa trên schema, statistics và cost model.

Nếu ngưỡng tiền đến từ request, hãy bind parameter:

~~~sql
SELECT order_id, customer, total
FROM orders
WHERE status = ?
  AND total >= ?
ORDER BY total DESC, order_id ASC;
~~~

Giá trị status và minimum được truyền riêng bằng prepared statement. Không ghép chuỗi đầu vào vào SQL.

SQL và Java Stream có thể cho cùng kết quả trên cùng dữ liệu, nhưng engine thực thi khác nhau. SQL thường có thể đẩy filter/sort xuống database; Java Stream xử lý các object đã có trong JVM. Chọn nơi xử lý dựa trên vị trí dữ liệu, kích thước và chi phí truyền dữ liệu.

## 7. Bài tập 1 — Lọc và sắp xếp

**Mục tiêu cơ bản**

Từ dataset đã cho, hãy lấy các đơn PAID có total >= 1.000 và sắp xếp:

1. total giảm dần.
2. Nếu bằng total, orderId tăng dần.

**Yêu cầu thực hành**

- Viết phiên bản vòng lặp.
- Viết phiên bản Java Stream.
- Viết phiên bản SQL.
- Ghi lại số dòng và thứ tự kết quả.

**Đáp án kiểm tra**

Kết quả có đúng bốn đơn theo thứ tự O-106, O-101, O-108, O-103. Tổng tiền là 7.000.

Các lỗi thường gặp:

- Dùng `>` thay cho `>=`, làm mất O-103.
- Quên điều kiện status, khiến O-104 hoặc O-107 lọt vào.
- Chỉ sort theo total mà không có tie-breaker, khiến thứ tự hai đơn 1.500 không được bảo đảm.
- Dùng `double` cho tiền, có thể tạo sai số khi tổng hợp dữ liệu lớn.

## 8. Bài tập 2 — Lấy ba đơn hàng đầu tiên

Mở rộng bài tập 1: chỉ lấy ba đơn có ưu tiên cao nhất theo cùng thứ tự.

Java Stream:

~~~java
List<Order> topThree = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .sorted(
        Comparator.comparing(Order::total)
            .reversed()
            .thenComparing(Order::orderId)
    )
    .limit(3)
    .toList();
~~~

SQL:

~~~sql
SELECT order_id, customer, total
FROM orders
WHERE status = 'PAID'
  AND total >= 1000
ORDER BY total DESC, order_id ASC
FETCH FIRST 3 ROWS ONLY;
~~~

Một số database dùng `LIMIT 3` thay cho `FETCH FIRST`. Cú pháp phụ thuộc dialect.

Kết quả là O-106, O-101 và O-108. Tie-breaker rất quan trọng: nếu không có thứ tự phụ, tập top 3 có thể thay đổi giữa các lần chạy khi nhiều dòng bằng điểm.

## 9. Bài tập 3 — Tổng hợp theo khu vực

Yêu cầu: chỉ lấy đơn PAID, sau đó nhóm theo region và tính:

- Số đơn trong mỗi khu vực.
- Tổng tiền của các đơn trong khu vực.

SQL:

~~~sql
SELECT
    region,
    COUNT(*) AS order_count,
    SUM(total) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY region
ORDER BY total_amount DESC, region ASC;
~~~

Kết quả:

| region | order_count | total_amount |
|---|---:|---:|
| HN | 2 | 4.500 |
| HCM | 3 | 3.200 |

Khu vực DN không xuất hiện vì không có đơn PAID. Nếu cần hiển thị cả khu vực không có đơn, phải có bảng regions và LEFT JOIN với tập đã tổng hợp, sau đó COALESCE các giá trị thiếu về 0.

Java Stream:

~~~java
Map<String, List<Order>> groups = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(Order::region));

Map<String, RegionSummary> summaries = new TreeMap<>();

groups.forEach((region, group) -> {
    BigDecimal sum = group.stream()
        .map(Order::total)
        .reduce(BigDecimal.ZERO, BigDecimal::add);

    summaries.put(region, new RegionSummary(group.size(), sum));
});

List<Map.Entry<String, RegionSummary>> sortedSummaries =
    summaries.entrySet().stream()
        .sorted(
            Comparator.<Map.Entry<String, RegionSummary>, BigDecimal>
                comparing(entry -> entry.getValue().totalAmount())
                .reversed()
                .thenComparing(Map.Entry.comparingByKey())
        )
        .toList();
~~~

Với model:

~~~java
record RegionSummary(long orderCount, BigDecimal totalAmount) {}
~~~

Đoạn code dùng groupingBy để diễn đạt việc chia nhóm. Vòng lặp cuối chỉ định dạng/đưa kết quả nhóm vào map; nếu muốn pipeline thuần hơn, có thể dùng collector tùy chỉnh hoặc `collectingAndThen`.

## 10. Bài tập 4 — Tổng tiền theo khách hàng và HAVING

Yêu cầu:

1. Chỉ tính đơn PAID.
2. Nhóm theo customer.
3. Tính tổng tiền mỗi khách.
4. Chỉ giữ khách có tổng tiền từ 2.000 trở lên.
5. Sắp xếp tổng tiền giảm dần, nếu bằng nhau thì tên khách tăng dần.

SQL:

~~~sql
SELECT
    customer,
    SUM(total) AS paid_total
FROM orders
WHERE status = 'PAID'
GROUP BY customer
HAVING SUM(total) >= 2000
ORDER BY paid_total DESC, customer ASC;
~~~

Kết quả grouping trước HAVING, sau khi sắp xếp:

| customer | paid_total |
|---|---:|
| Hà | 3.000 |
| An | 2.200 |
| Bình | 1.500 |
| Chi | 1.000 |

Sau HAVING:

| Thứ tự | customer | paid_total |
|---:|---|---:|
| 1 | Hà | 3.000 |
| 2 | An | 2.200 |

Java Stream:

~~~java
Map<String, BigDecimal> paidTotals = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Order::customer,
        Collectors.mapping(
            Order::total,
            Collectors.reducing(BigDecimal.ZERO, BigDecimal::add)
        )
    ));

List<Map.Entry<String, BigDecimal>> qualifyingCustomers =
    paidTotals.entrySet().stream()
        .filter(entry ->
            entry.getValue().compareTo(new BigDecimal("2000")) >= 0
        )
        .sorted(
            Map.Entry.<String, BigDecimal>comparingByValue()
                .reversed()
                .thenComparing(Map.Entry.comparingByKey())
        )
        .toList();
~~~

Phân biệt WHERE và HAVING:

- WHERE lọc từng dòng trước khi grouping.
- HAVING lọc từng nhóm sau khi aggregate.

Nếu đặt điều kiện tổng tiền nhóm vào WHERE, truy vấn không còn cùng ý nghĩa.

## 11. Bài tập 5 — Viết đặc tả DSL

Giả sử ứng dụng có DSL minh họa:

~~~text
FROM orders
WHERE status == "PAID" AND total >= 1000
SELECT orderId, customer, total
ORDER BY total DESC, orderId ASC
LIMIT 3
~~~

Đặc tả này mô tả:

- Nguồn dữ liệu orders.
- Predicate cần thỏa.
- Các field cần trả về.
- Thứ tự kết quả.
- Số dòng tối đa.

Đây là cú pháp giả định để học cách biểu đạt; không phải cú pháp chuẩn của SQL, Java hoặc một DSL có sẵn.

**Thực hành**

1. Đánh dấu phần nào là structure: FROM, WHERE, SELECT, ORDER BY, LIMIT.
2. Đánh dấu phần nào là value: PAID, 1000 và 3.
3. Xác định field/operator nào phải được schema registry cho phép.
4. Viết AST tương ứng.
5. Nêu các bước engine cần làm trước khi thực thi.

AST khái niệm:

~~~text
Query
├── Source(orders)
├── Filter
│   └── And
│       ├── Equal(Field(status), String("PAID"))
│       └── GreaterOrEqual(Field(total), Number(1000))
├── Project(orderId, customer, total)
├── Sort(total DESC, orderId ASC)
└── Limit(3)
~~~

Engine cần xác thực source và field, type-check literal/operator, kiểm tra quyền đọc, tạo plan, bind các value và thực thi trong resource budget. Không nên biến toàn bộ source text thành SQL bằng nối chuỗi.

## 12. Bài tập 6 — Chọn phép biến đổi đúng

Với mỗi đoạn imperative, hãy xác định abstraction tương ứng:

**A.**

~~~java
if (order.status() == Status.PAID) {
    selected.add(order);
}
~~~

Đáp án: filter/WHERE.

**B.**

~~~java
sum = sum.add(order.total());
~~~

Đáp án: SUM/reduce, nhưng cần xác định phạm vi dữ liệu được cộng.

**C.**

~~~java
totalsByCustomer.merge(
    order.customer(),
    order.total(),
    BigDecimal::add
);
~~~

Đáp án: GROUP BY customer kết hợp SUM(total).

**D.**

~~~java
Comparator.comparing(Order::total).reversed()
~~~

Đáp án: ORDER BY total DESC.

**E.**

~~~java
if (total.compareTo(threshold) >= 0) { ... }
~~~

Đáp án: predicate total >= threshold; có thể là filter/WHERE hoặc HAVING tùy total là giá trị từng dòng hay kết quả aggregate.

## 13. Tự xây phiên bản imperative cho bài tổng hợp

Hãy viết vòng lặp tính tổng tiền PAID theo khách hàng:

~~~java
Map<String, BigDecimal> totals = new HashMap<>();

for (Order order : orders) {
    if (order.status() == Status.PAID) {
        totals.merge(
            order.customer(),
            order.total(),
            BigDecimal::add
        );
    }
}
~~~

Sau đó so sánh với phiên bản Stream ở bài tập 4.

Hãy trả lời:

- Phiên bản nào làm rõ điều kiện lọc hơn?
- Phiên bản nào dễ thêm một phép biến đổi tiếp theo?
- Phiên bản nào dễ debug từng bước?
- Có cần bảo toàn thứ tự key trong map không?
- Nếu dữ liệu rất lớn và đang ở database, nên aggregate ở đâu?

Không có câu trả lời tuyệt đối. Stream giúp mô tả pipeline trong JVM; vòng lặp có thể dễ theo dõi khi có stateful logic; SQL thường phù hợp khi dữ liệu đang nằm trong database và có thể aggregate gần nơi lưu trữ.

## 14. Một pipeline không đồng nghĩa với mọi thao tác đều lazy

Java Stream thường lazy ở intermediate operations, nhưng các operation như sorted cần nhìn toàn bộ input trước khi phát kết quả cuối cùng. `limit` sau `sorted` không có nghĩa chỉ đọc ba dòng đầu.

Ví dụ:

~~~java
orders.stream()
    .filter(predicate)
    .sorted(comparator)
    .limit(3)
    .toList();
~~~

Để biết top 3 theo comparator tổng quát, sorted thường cần sắp xếp toàn bộ tập đã lọc. Database optimizer có thể dùng top-N sort hoặc index phù hợp; Java Stream không tự có cùng khả năng tối ưu.

Khi chỉ cần min/max hoặc top-k lớn trên dữ liệu rất lớn, hãy cân nhắc thuật toán phù hợp thay vì mặc định sort toàn bộ.

## 15. Null, missing và dữ liệu không hợp lệ

Dataset mẫu không có total null, nhưng hệ thống thực tế có thể gặp:

- total = NULL trong database.
- customer bị thiếu.
- status có giá trị ngoài enum hiện tại.
- total âm do hoàn tiền hoặc điều chỉnh.

SQL so sánh `NULL >= 1000` cho kết quả UNKNOWN; WHERE chỉ giữ dòng có predicate TRUE. Java gọi `compareTo` trên null sẽ ném NullPointerException nếu không xử lý.

Hãy quyết định semantics trước:

- Từ chối bản ghi thiếu total?
- Bỏ qua bản ghi đó?
- Coi null như 0?
- Tách nhóm “chưa có giá trị”?

Không để SQL và Java vô tình có hành vi khác nhau. Nếu null có ý nghĩa nghiệp vụ, hãy mô hình hóa và test rõ.

## 16. Thứ tự, tie-breaker và tính tái lập

Một tập kết quả không có ORDER BY không có thứ tự được bảo đảm trong SQL. Một stream có thể giữ encounter order với một số nguồn và operation, nhưng không nên dựa vào thứ tự ngẫu nhiên của HashMap.

Để kết quả top-N có thể tái lập:

- Định nghĩa sort key chính.
- Thêm tie-breaker duy nhất, ví dụ orderId.
- Xác định collation/case sensitivity cho chuỗi.
- Nếu phân trang, dùng thứ tự ổn định và cân nhắc keyset pagination.

Một bài toán khai báo tốt phải mô tả đủ các điều kiện ảnh hưởng đến kết quả mà người dùng quan sát.

## 17. Khi nào nên dùng SQL, Java Stream hoặc vòng lặp?

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Dữ liệu đang ở relational database | SQL | Filter, join và aggregate gần nơi lưu dữ liệu |
| Dữ liệu đã ở trong JVM | Java Stream hoặc loop | Không cần round-trip database |
| Pipeline map/filter/reduce thuần | Java Stream | Ý định biến đổi rõ ràng |
| Logic có state phức tạp, break/continue hoặc nhiều side effect | Vòng lặp | Điều khiển luồng tường minh, dễ quản lý state |
| Người dùng cần tự mô tả điều kiện | DSL có grammar giới hạn | Có thể validate và kiểm soát capability |
| Cần tổng hợp theo nhóm trong database lớn | SQL GROUP BY | Database có thể dùng index, parallelism và optimizer |

Không nên tải toàn bộ bảng lớn về JVM chỉ để dùng Stream filter nếu database có thể lọc và aggregate hiệu quả. Ngược lại, không cần đưa một danh sách nhỏ đã có trong bộ nhớ trở lại database chỉ để sort.

## 18. Tác dụng phụ trong pipeline

Tránh dùng shared mutable state trong Stream:

~~~java
List<Order> selected = new ArrayList<>();

orders.parallelStream().forEach(order -> {
    if (order.status() == Status.PAID) {
        selected.add(order);
    }
});
~~~

Đoạn này không an toàn vì nhiều thread có thể cùng sửa ArrayList. Dùng filter/collect:

~~~java
List<Order> selected = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
~~~

Ngay cả khi dùng Stream sequential, side effect trong map/filter làm pipeline khó kiểm thử và có thể bị ảnh hưởng khi thay đổi cách thực thi. Hãy ưu tiên function thuần; thực hiện ghi database, gửi event hoặc gọi service ở ranh giới rõ ràng.

## 19. Kiểm tra kết quả bằng test nhỏ

Viết test cho các invariants:

- Mọi kết quả đều có status PAID.
- Mọi kết quả đều có total >= 1.000.
- Kết quả đã được sort đúng.
- orderId không bị duplicate nếu đầu vào không duplicate.
- Tổng tiền kết quả bằng 7.000.
- Số kết quả bằng 4.

Ví dụ:

~~~java
assertEquals(4, result.size());
assertEquals(
    List.of("O-106", "O-101", "O-108", "O-103"),
    result.stream().map(Order::orderId).toList()
);
assertEquals(
    new BigDecimal("7000"),
    result.stream()
        .map(Order::total)
        .reduce(BigDecimal.ZERO, BigDecimal::add)
);
~~~

Test theo invariants thường bền hơn việc chỉ kiểm tra một chuỗi debug hoặc một implementation detail.

## 20. Bài tổng hợp cuối

Hãy thiết kế báo cáo doanh thu cho từng khách hàng trong tháng 4/2026:

1. Chỉ lấy đơn PAID.
2. Chỉ lấy ngày từ 2026-04-01 đến trước 2026-05-01.
3. Nhóm theo customer.
4. Tính số đơn và tổng tiền.
5. Chỉ giữ khách có ít nhất hai đơn.
6. Sắp xếp tổng tiền giảm dần, rồi tên khách tăng dần.

**Gợi ý SQL**

~~~sql
SELECT
    customer,
    COUNT(*) AS order_count,
    SUM(total) AS paid_total
FROM orders
WHERE status = 'PAID'
  AND ordered_at >= DATE '2026-04-01'
  AND ordered_at < DATE '2026-05-01'
GROUP BY customer
HAVING COUNT(*) >= 2
ORDER BY paid_total DESC, customer ASC;
~~~

Các nhóm trước HAVING, sau khi sắp xếp:

| customer | order_count | paid_total |
|---|---:|---:|
| Hà | 1 | 3.000 |
| An | 2 | 2.200 |
| Bình | 1 | 1.500 |
| Chi | 1 | 1.000 |

Sau HAVING COUNT(*) >= 2, kết quả chỉ còn:

| customer | order_count | paid_total |
|---|---:|---:|
| An | 2 | 2.200 |

**Gợi ý Java Stream**

Có thể filter status/date, group theo customer, tạo summary gồm count và sum, filter count >= 2 rồi sort theo sum DESC và customer ASC. Hãy dùng LocalDate để so sánh ngày và BigDecimal để cộng tiền.

## 21. Mẫu lời giải Java cho bài tổng hợp cuối

~~~java
record CustomerSummary(
    long orderCount,
    BigDecimal paidTotal
) {}

Map<String, List<Order>> byCustomer = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> !order.orderedAt().isBefore(
        LocalDate.parse("2026-04-01")
    ))
    .filter(order -> order.orderedAt().isBefore(
        LocalDate.parse("2026-05-01")
    ))
    .collect(Collectors.groupingBy(Order::customer));

List<Map.Entry<String, CustomerSummary>> report =
    byCustomer.entrySet().stream()
        .map(entry -> {
            List<Order> group = entry.getValue();
            BigDecimal sum = group.stream()
                .map(Order::total)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            return Map.entry(
                entry.getKey(),
                new CustomerSummary(group.size(), sum)
            );
        })
        .filter(entry -> entry.getValue().orderCount() >= 2)
        .sorted(
            Comparator.<Map.Entry<String, CustomerSummary>, BigDecimal>
                comparing(entry -> entry.getValue().paidTotal())
                .reversed()
                .thenComparing(Map.Entry.comparingByKey())
        )
        .toList();
~~~

Với dataset mẫu, report chỉ có An. Phần code ưu tiên dễ đọc; trong ứng dụng thực tế có thể đóng gói phép tổng hợp vào collector riêng hoặc query SQL để tránh materialize toàn bộ group trong JVM.

## 22. Tự đánh giá

Trước khi kết thúc, hãy tự trả lời:

1. Filter khác HAVING ở điểm nào?
2. Vì sao top-N cần tie-breaker?
3. Tại sao Java Stream không đồng nghĩa với database query optimizer?
4. Vì sao không nên dùng double để cộng tiền?
5. Khi nào vòng lặp imperative dễ hiểu hơn Stream?
6. Nếu người dùng cung cấp điều kiện lọc, vì sao nên parse DSL thành AST thay vì chạy eval?
7. Khi nào nên thực hiện aggregate trong database thay vì tải dữ liệu về JVM?

Bạn đã hoàn thành bài khi có thể viết cùng một yêu cầu bằng vòng lặp, SQL và Java Stream, giải thích vì sao kết quả giống nhau, và nêu được những giả định cần kiểm tra khi dữ liệu có NULL, thứ tự không ổn định hoặc side effect.

## Ghi nhớ

Chuyển từ vòng lặp sang đặc tả bắt đầu bằng việc nhận diện filter, projection, sort, grouping và aggregation. SQL mô tả kết quả trên dữ liệu trong database; Java Stream mô tả pipeline trên dữ liệu trong JVM; DSL cho phép người dùng biểu đạt cấu trúc trong grammar được kiểm soát. Hãy giữ nguyên semantics về ngưỡng, NULL, tiền tệ, grouping và thứ tự; thêm tie-breaker cho top-N; dùng test nhỏ để xác minh kết quả. Declarative code làm rõ điều cần đạt, còn engine vẫn quyết định cách thực thi. Chọn abstraction theo nơi dữ liệu nằm, quy mô, khả năng tối ưu và độ phức tạp của side effect.
