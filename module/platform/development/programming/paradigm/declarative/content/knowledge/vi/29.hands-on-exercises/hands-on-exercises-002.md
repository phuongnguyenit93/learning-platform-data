# Đối chiếu SQL, Java Stream và kết quả tham chiếu trên cùng bộ dữ liệu

Trong bài thực hành này, bạn sẽ mô tả cùng một yêu cầu lọc và tổng hợp đơn hàng bằng SQL và Java Stream, sau đó đối chiếu cả hai với một kết quả tham chiếu được tính độc lập. Mục tiêu là kiểm tra xem hai executor có giữ cùng semantics hay không khi gặp ngưỡng so sánh, giá trị null, trạng thái không phù hợp, thứ tự và số học tiền tệ.

Đây là bài thực hành về lập trình khai báo: SQL và Java Stream mô tả phép lọc/biến đổi trên dữ liệu, còn database engine và Java runtime thực hiện chúng theo cơ chế riêng. Ta cố định một dataset và một contract, rồi kiểm tra kết quả ở cả hai phía. Không thay đổi điều kiện chỉ để làm cho output trùng nhau.

## 1. Mục tiêu và kết quả cần đạt

Sau bài tập, bạn có thể:

- Viết một predicate nghiệp vụ duy nhất và biểu diễn nó trong SQL lẫn Java Stream.
- Dùng cùng một snapshot dữ liệu cho hai executor.
- Xử lý ngưỡng nghiêm ngặt lớn hơn và giá trị null nhất quán.
- Dùng DECIMAL và BigDecimal để tránh sai số tiền tệ.
- Xác định rõ khi nào thứ tự kết quả có ý nghĩa.
- Đối chiếu cả danh sách đơn hàng và tổng hợp theo khách hàng.
- Phân biệt lỗi semantics với lỗi do dữ liệu, mapping hoặc môi trường.

## 2. Đề bài nghiệp vụ

Một hệ thống thương mại cần lấy các đơn hàng đã thanh toán có tổng tiền lớn hơn 500.000 VND. Kết quả chi tiết được sắp xếp theo tổng tiền giảm dần; nếu hai đơn có cùng tổng tiền, sắp xếp theo mã đơn tăng dần.

Từ tập đơn hàng đủ điều kiện, hệ thống tiếp tục tổng hợp theo khách hàng:

- order_count: số đơn đủ điều kiện.
- total_amount: tổng tiền của các đơn đủ điều kiện.

Contract của bài thực hành:

1. status phải bằng PAID.
2. total phải lớn hơn nghiêm ngặt 500000.00 VND; bằng ngưỡng thì bị loại.
3. total = NULL không thỏa predicate và bị loại.
4. Tiền được tính bằng decimal chính xác, không dùng floating-point.
5. Danh sách chi tiết có thứ tự total DESC, id ASC.
6. Kết quả tổng hợp được sắp xếp theo customer_id ASC.
7. Mỗi order đủ điều kiện được tính đúng một lần; không dùng DISTINCT để che duplicate ngoài ý muốn.

## 3. Tạo cùng một bộ dữ liệu

Dùng schema đơn giản:

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| id | VARCHAR | Mã đơn hàng |
| customer_id | VARCHAR | Mã khách hàng |
| status | VARCHAR | Trạng thái đơn |
| total | DECIMAL(12,2) | Tổng tiền VND, có thể NULL |

Các bản ghi cố ý bao gồm trường hợp bằng ngưỡng, thấp hơn ngưỡng, null, trạng thái khác và hai đơn có cùng tổng tiền.

~~~sql
CREATE TABLE orders (
    id          VARCHAR(10) PRIMARY KEY,
    customer_id VARCHAR(10) NOT NULL,
    status      VARCHAR(20) NOT NULL,
    total       DECIMAL(12, 2)
);

INSERT INTO orders (id, customer_id, status, total) VALUES
    ('O-101', 'C-01', 'PAID',       750000.00),
    ('O-102', 'C-01', 'PAID',       500000.00),
    ('O-103', 'C-02', 'PENDING',    900000.00),
    ('O-104', 'C-02', 'PAID',      1200000.00),
    ('O-105', 'C-01', 'PAID',       500000.01),
    ('O-106', 'C-03', 'PAID',            NULL),
    ('O-107', 'C-03', 'CANCELLED', 1600000.00),
    ('O-108', 'C-04', 'PAID',            0.00),
    ('O-109', 'C-02', 'PAID',       750000.00);
~~~

Nếu database của bạn dùng cú pháp khác cho kiểu decimal hoặc insert nhiều dòng, điều chỉnh cú pháp nhưng giữ nguyên giá trị và kiểu số chính xác. Không chuyển total sang FLOAT hoặc DOUBLE.

## 4. Tạo kết quả tham chiếu trước khi viết hai executor

Đọc từng dòng và áp dụng contract bằng tay. Đây là oracle nhỏ để bạn không phải tin một trong hai implementation khi đối chiếu.

| ID | Status | Total (VND) | Quyết định | Lý do |
|---|---|---:|---|---|
| O-101 | PAID | 750.000,00 | Giữ | Đã thanh toán và lớn hơn ngưỡng |
| O-102 | PAID | 500.000,00 | Loại | Bằng ngưỡng, không lớn hơn |
| O-103 | PENDING | 900.000,00 | Loại | Trạng thái không phải PAID |
| O-104 | PAID | 1.200.000,00 | Giữ | Đủ điều kiện |
| O-105 | PAID | 500.000,01 | Giữ | Lớn hơn ngưỡng 0,01 |
| O-106 | PAID | NULL | Loại | Không có giá trị để so sánh |
| O-107 | CANCELLED | 1.600.000,00 | Loại | Trạng thái không phải PAID |
| O-108 | PAID | 0,00 | Loại | Thấp hơn ngưỡng |
| O-109 | PAID | 750.000,00 | Giữ | Đủ điều kiện |

Danh sách chi tiết sau khi sắp xếp:

| Thứ tự | ID | Customer | Total (VND) |
|---:|---|---|---:|
| 1 | O-104 | C-02 | 1.200.000,00 |
| 2 | O-101 | C-01 | 750.000,00 |
| 3 | O-109 | C-02 | 750.000,00 |
| 4 | O-105 | C-01 | 500.000,01 |

Hai đơn O-101 và O-109 có cùng tổng tiền nên tie-break bằng id tăng dần đặt O-101 trước O-109.

Kết quả tổng hợp tham chiếu:

| Customer | Order count | Total amount (VND) |
|---|---:|---:|
| C-01 | 2 | 1.250.000,01 |
| C-02 | 2 | 1.950.000,00 |

Khách hàng C-03 và C-04 không xuất hiện vì không có đơn nào đủ điều kiện. Không tạo group có tổng bằng 0 cho khách hàng không có đơn phù hợp.

## 5. Thực hiện bằng SQL

Đầu tiên lấy danh sách chi tiết:

~~~sql
SELECT id, customer_id, total
FROM orders
WHERE status = 'PAID'
  AND total > CAST(500000.00 AS DECIMAL(12, 2))
ORDER BY total DESC, id ASC;
~~~

Điều kiện total lớn hơn ngưỡng với total IS NULL cho kết quả UNKNOWN theo logic ba giá trị của SQL. Mệnh đề WHERE chỉ giữ hàng có điều kiện TRUE, nên O-106 bị loại. Việc này khớp contract của bài.

Tiếp theo, tổng hợp trên cùng predicate:

~~~sql
WITH qualifying_orders AS (
    SELECT customer_id, total
    FROM orders
    WHERE status = 'PAID'
      AND total > CAST(500000.00 AS DECIMAL(12, 2))
)
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total) AS total_amount
FROM qualifying_orders
GROUP BY customer_id
ORDER BY customer_id ASC;
~~~

Không thêm DISTINCT: mỗi dòng order đủ điều kiện đóng góp một lần vào COUNT và SUM. Nếu dữ liệu bị nhân bản do join ở một phiên bản bài tập mở rộng, hãy xử lý nguyên nhân nhân bản theo quan hệ và grain của dữ liệu, không dùng DISTINCT tùy tiện.

## 6. Thực hiện bằng Java Stream

Dùng BigDecimal cho total. Ví dụ sau dùng record và Stream.toList(), phù hợp Java 16 trở lên.

~~~java
import java.math.BigDecimal;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

enum Status {
    PAID, PENDING, CANCELLED
}

record Order(
    String id,
    String customerId,
    Status status,
    BigDecimal total
) {}

record CustomerSummary(
    String customerId,
    long orderCount,
    BigDecimal totalAmount
) {}

BigDecimal threshold = new BigDecimal("500000.00");

List<Order> qualifyingOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order ->
        order.total() != null
            && order.total().compareTo(threshold) > 0
    )
    .sorted(
        Comparator.comparing(Order::total)
            .reversed()
            .thenComparing(Order::id)
    )
    .toList();

Map<String, List<Order>> byCustomer =
    qualifyingOrders.stream().collect(
        Collectors.groupingBy(
            Order::customerId,
            TreeMap::new,
            Collectors.toList()
        )
    );

List<CustomerSummary> summaries = byCustomer.entrySet().stream()
    .map(entry -> new CustomerSummary(
        entry.getKey(),
        entry.getValue().size(),
        entry.getValue().stream()
            .map(Order::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add)
    ))
    .toList();
~~~

compareTo(threshold) > 0 kiểm tra giá trị số lớn hơn ngưỡng. Không dùng double, và không dùng BigDecimal.equals() để so sánh ngưỡng vì equals() còn xét scale (500000.0 và 500000.00 có thể không bằng nhau theo equals). Null được loại tường minh để không gọi compareTo trên giá trị null.

Với Java 8 hoặc 11, thay record bằng các lớp dữ liệu bất biến (immutable POJO) và thay Stream.toList() bằng collect(Collectors.toList()). Phần comparator vẫn phải giữ tie-break id ASC.

## 7. Đối chiếu kết quả hai executor với oracle

Chạy SQL và Java trên cùng dataset, cùng snapshot và cùng threshold. Kết quả mong đợi phải khớp bảng tham chiếu:

**Danh sách chi tiết**

| Vị trí | Expected ID | Expected total |
|---:|---|---:|
| 1 | O-104 | 1.200.000,00 |
| 2 | O-101 | 750.000,00 |
| 3 | O-109 | 750.000,00 |
| 4 | O-105 | 500.000,01 |

**Tổng hợp**

| Customer | Expected count | Expected total |
|---|---:|---:|
| C-01 | 2 | 1.250.000,01 |
| C-02 | 2 | 1.950.000,00 |

Nếu kết quả chi tiết đúng nhưng tổng hợp sai, kiểm tra bước group/reduce. Nếu cả SQL và Java sai giống nhau, xem lại oracle và contract; differential agreement không chứng minh hai bên đúng.

## 8. Tạo reference evaluator độc lập

Trong bài tập nhỏ này, bảng quyết định ở mục 4 là reference oracle. Nếu muốn tự động hóa oracle, viết một vòng lặp đơn giản, tách khỏi SQL query và Stream pipeline:

~~~java
import java.util.ArrayList;

List<Order> reference = new ArrayList<>();

for (Order order : orders) {
    if (order.status() != Status.PAID) {
        continue;
    }
    if (order.total() == null) {
        continue;
    }
    if (order.total().compareTo(threshold) <= 0) {
        continue;
    }
    reference.add(order);
}

reference.sort(
    Comparator.comparing(Order::total)
        .reversed()
        .thenComparing(Order::id)
);
~~~

Đây là implementation tham chiếu có chủ ý đơn giản. Nó giúp kiểm tra SQL và Stream, nhưng không hoàn toàn độc lập về semantics vì vẫn phải dịch contract sang Java. Vì vậy, giữ bảng kết quả tính tay làm golden fixture và review các boundary case.

## 9. Viết assertion thay vì chỉ nhìn output

Ví dụ assertion với JUnit:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

List<String> actualIds = qualifyingOrders.stream()
    .map(Order::id)
    .toList();

assertEquals(
    List.of("O-104", "O-101", "O-109", "O-105"),
    actualIds
);

assertEquals(2, summaries.size());
assertEquals("C-01", summaries.get(0).customerId());
assertEquals(2L, summaries.get(0).orderCount());
assertEquals(
    0,
    new BigDecimal("1250000.01")
        .compareTo(summaries.get(0).totalAmount())
);
assertEquals("C-02", summaries.get(1).customerId());
assertEquals(2L, summaries.get(1).orderCount());
assertEquals(
    0,
    new BigDecimal("1950000.00")
        .compareTo(summaries.get(1).totalAmount())
);
~~~

Đây là ví dụ JUnit 5; cần đưa code vào test method và fixture của project. So sánh tiền bằng compareTo() nếu contract là numeric equality. Với SQL integration test, đọc result set rồi chuyển sang cùng canonical result model trước khi assert.

## 10. Những test case biên bắt buộc

| Case | Input thay đổi | Kết quả cần kiểm tra |
|---|---|---|
| Đúng ngưỡng | O-102 = 500000.00 | Bị loại do dùng lớn hơn |
| Vượt ngưỡng nhỏ nhất | O-105 = 500000.01 | Được giữ |
| Null | O-106 total = NULL | Bị loại ở cả SQL và Java |
| Sai trạng thái | O-103 PENDING | Bị loại dù total lớn |
| Cancelled | O-107 CANCELLED | Bị loại dù total lớn |
| Hai tổng bằng nhau | O-101 và O-109 | O-101 đứng trước theo ID |
| Tổng bằng 0 | O-108 | Bị loại |
| Khách không có đơn đạt | C-03, C-04 | Không xuất hiện trong aggregate |

Mở rộng thêm các case:

- Thêm order đủ điều kiện cho C-01 và kiểm tra count/sum tăng đúng.
- Thêm order có total rất lớn gần precision tối đa của DECIMAL.
- Dùng total có scale khác nhưng cùng giá trị số, ví dụ 750000.0.
- Chạy lại cùng query với dataset snapshot không đổi và xác nhận kết quả deterministic.
- Bỏ ORDER BY khỏi SQL, rồi chỉ so sánh bag/multiset thay vì sequence; không giả định database giữ thứ tự ngẫu nhiên.

## 11. Kiểm tra semantics NULL

SQL biểu diễn phép so sánh với NULL bằng UNKNOWN. Ví dụ:

~~~sql
SELECT NULL > 500000.00;
~~~

Kết quả là UNKNOWN, không phải TRUE hay FALSE. Trong WHERE, hàng chỉ được giữ khi predicate là TRUE.

Java không có Boolean ba giá trị trong Predicate<Order>. Bài này chọn semantics null không thỏa điều kiện, nên dùng guard order.total() != null. Nếu DSL của bạn yêu cầu giữ UNKNOWN riêng để dùng trong NOT/OR hoặc projection, cần kiểu kết quả TRUE/FALSE/UNKNOWN thay vì ép null thành false ở mọi biểu thức.

## 12. Kiểm tra bag semantics và duplicate

SQL mặc định có bag semantics: nếu join hoặc source tạo hai hàng giống nhau về các cột được select, cả hai có thể xuất hiện. Java Stream trên List cũng giữ mỗi phần tử đầu vào; grouping và reduce sẽ tính từng phần tử.

Trong dataset này, id là primary key và mỗi order xuất hiện một lần. Để kiểm tra duplicate, hãy tạo một fixture riêng có hai dòng kết quả giống nhau về các cột được select nhưng là hai order hợp lệ khác nhau. Nếu contract yêu cầu bag, cả hai phải được giữ. Chỉ dùng DISTINCT hoặc Set khi đặc tả yêu cầu loại duplicate.

## 13. Kiểm tra tính nhất quán của snapshot

Không nên chạy SQL trước khi cập nhật dataset, rồi chạy Java sau khi dữ liệu đã đổi và kết luận hai executor khác nhau. Hai bên phải nhận cùng input snapshot:

~~~text
Dataset snapshot S1
       |
       +----> SQL executor ----> SQL result
       |
       +----> Java evaluator --> Java result
       |
       +----> Reference oracle -> Expected result
~~~

Trong database integration test, có thể dùng transaction/fixture cô lập hoặc database riêng cho test. Với Java, nạp cùng các giá trị từ fixture. Ghi rõ threshold, schema version và input snapshot để có thể tái lập lỗi.

## 14. Phân biệt lỗi semantics với lỗi môi trường

Khi hai kết quả khác nhau, kiểm tra theo thứ tự:

1. Dataset và threshold có giống nhau không?
2. SQL có chạy trên đúng schema và đúng database không?
3. total có thực sự là DECIMAL, không phải FLOAT/DOUBLE?
4. Predicate có dùng toán tử lớn hơn ở cả hai bên không?
5. Null có bị map thành zero hoặc bị bỏ qua ở adapter không?
6. Java có dùng BigDecimal.compareTo() không?
7. SQL và Java có cùng tie-break ordering không?
8. Có join làm nhân bản hàng hoặc Java collection bị thiếu phần tử không?
9. Có transaction hoặc cache làm hai bên đọc snapshot khác nhau không?
10. Aggregate có được tính trên cùng tập qualifying orders không?

Ghi failing input nhỏ nhất và expected/actual cạnh nhau. Không sửa expected output để làm test pass nếu chưa xác định contract hoặc dữ liệu gốc sai.

## 15. Bài tập mở rộng

Sau khi hai executor khớp, thử các thay đổi sau:

**A. Đổi predicate**

Thay điều kiện total lớn hơn 500000.00 bằng total lớn hơn hoặc bằng 500000.00. Dự đoán order nào được thêm vào trước khi chạy. Cập nhật oracle rồi chạy lại cả SQL và Java.

**B. Thêm điều kiện thời gian**

Chỉ lấy đơn tạo trong một khoảng thời gian. Dùng Instant/timestamp có timezone rõ ràng; xác định khoảng nửa mở [start, end) để hai backend xử lý boundary nhất quán.

**C. Thêm discount**

Lọc theo netTotal = total - discount. Xác định null policy, scale và rounding trước khi viết code. Không để SQL và Java tự dùng rounding mặc định khác nhau.

**D. Chạy song song**

Thử Java parallel stream. Predicate và accumulator phải thuần/thread-safe; kết quả vẫn phải khớp contract. Nếu thứ tự là một phần contract, sort cuối cùng theo cùng comparator.

**E. Thử nhiều backend database**

Chạy cùng SQL trên dialect production khác nhau. Xác minh DECIMAL, NULL, collation và ORDER BY behavior bằng integration tests; không suy ra tương đương chỉ từ SQL string.

## 16. Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi:

- SQL trả đúng bốn order theo đúng thứ tự.
- Java Stream trả đúng bốn order theo đúng thứ tự.
- Cả hai loại O-102, O-103, O-106, O-107 và O-108.
- Aggregate C-01 là 2 đơn, tổng 1.250.000,01 VND.
- Aggregate C-02 là 2 đơn, tổng 1.950.000,00 VND.
- Không xuất hiện group rỗng cho C-03 hoặc C-04.
- Tiền được tính bằng DECIMAL/BigDecimal.
- Boundary, null và tie-break tests đều pass.
- Kết quả được đối chiếu trên cùng dataset snapshot.

Khi hoàn tất, bạn đã kiểm tra được một đặc tả khai báo qua hai executor khác nhau và một oracle tham chiếu. Bài học quan trọng không chỉ là viết SQL và Stream cho ra cùng danh sách, mà còn là định nghĩa trước semantics về ngưỡng, null, decimal, duplicate, thứ tự và snapshot. Những quy tắc ấy mới là hợp đồng giúp có thể thay executor mà không âm thầm thay đổi kết quả nghiệp vụ.
