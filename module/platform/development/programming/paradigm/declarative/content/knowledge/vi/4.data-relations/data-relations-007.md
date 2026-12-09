# Nhóm dữ liệu, tổng hợp và ý nghĩa của tập rỗng

Nhiều yêu cầu dữ liệu không dừng ở việc lọc từng bản ghi. Ta thường cần nhóm các bản ghi theo một khóa, tính số lượng hoặc tổng tiền cho từng nhóm, rồi lọc hay sắp xếp các nhóm đã tạo. Khi dữ liệu đầu vào rỗng, những phép toán đó đặt ra một câu hỏi quan trọng: kết quả phải là không có nhóm nào, hay vẫn có một kết quả tổng hợp với giá trị 0?

Câu trả lời phụ thuộc vào ngữ nghĩa của phép toán và hợp đồng mà ứng dụng muốn biểu đạt. Một tập rỗng, một tổng bằng 0, một giá trị không xác định (`NULL`) và một trường bị bỏ qua là những trạng thái khác nhau. Nếu gộp chúng thành một khái niệm, chương trình có thể hiển thị sai số liệu, bỏ mất nhóm cần báo cáo hoặc đưa ra quyết định nghiệp vụ sai.

## 1. Từ bản ghi riêng lẻ đến nhóm dữ liệu

Giả sử hệ thống bán hàng lưu các đơn hàng. Mỗi đơn có mã khách hàng, trạng thái và tổng tiền. Yêu cầu là tính số đơn đã thanh toán và tổng tiền theo từng khách hàng.

```text
Order(orderId, customerId, status, total)

Ví dụ dữ liệu:
orderId  customerId  status  total
O-01     C-10        PAID    120
O-02     C-10        PAID     80
O-03     C-20        PENDING  50
O-04     C-30        PAID    200
```

Sau khi lọc các đơn đã thanh toán, ta có ba bản ghi thuộc hai nhóm:

| Khách hàng | Số đơn đã thanh toán | Tổng tiền |
|---|---:|---:|
| C-10 | 2 | 200 |
| C-30 | 1 | 200 |

Phép nhóm xác định những bản ghi nào thuộc cùng một nhóm. Phép tổng hợp tính một giá trị đại diện cho nhóm, ví dụ `COUNT`, `SUM`, `AVG`, `MIN` hoặc `MAX`. Hai thao tác có liên hệ nhưng không giống nhau: nhóm tạo ra các đơn vị xử lý mới; tổng hợp tính thuộc tính cho mỗi đơn vị đó.

Khóa nhóm có thể gồm một cột hoặc nhiều cột. Ví dụ, báo cáo theo tháng và khách hàng dùng khóa `(month, customerId)`. Mỗi tổ hợp khóa phân biệt một nhóm. Nếu khóa có giá trị thiếu, cách công cụ xử lý nhóm đó cũng cần được hiểu rõ.

## 2. SQL: WHERE, GROUP BY, HAVING và ORDER BY

SQL diễn đạt việc lọc bản ghi, nhóm và tổng hợp bằng các mệnh đề riêng:

```sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(total) AS paid_total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 1
ORDER BY paid_total DESC, customer_id;
```

Mỗi mệnh đề có một vai trò:

- `WHERE` loại các dòng trước khi nhóm. Ở ví dụ này, chỉ đơn đã thanh toán đi vào phép nhóm.
- `GROUP BY` gom các dòng có cùng `customer_id` thành một nhóm.
- `COUNT` và `SUM` tính giá trị cho từng nhóm.
- `HAVING` lọc các nhóm sau khi đã tính tổng hợp. Nó phù hợp với điều kiện như “chỉ giữ khách hàng có ít nhất hai đơn”.
- `ORDER BY` sắp xếp kết quả cuối cùng. `GROUP BY` tự nó không cam kết thứ tự các nhóm.

Trong ví dụ dữ liệu phía trên, `HAVING COUNT(*) >= 1` giữ cả nhóm C-10 và C-30; nếu đổi thành `HAVING COUNT(*) >= 2`, nhóm C-30 sẽ bị loại. Không thể thay điều kiện này bằng `WHERE COUNT(*) >= 2`, vì tại giai đoạn `WHERE`, các nhóm và giá trị tổng hợp chưa được tạo.

Kết quả truy vấn SQL thường có ngữ nghĩa đa tập (bag/multiset): một dòng nguồn xuất hiện hai lần thì có thể đóng góp hai lần vào `COUNT` và `SUM`. Nếu nghiệp vụ muốn loại trùng, phải nêu quy tắc `DISTINCT` phù hợp. Chẳng hạn `COUNT(DISTINCT customer_id)` đếm số khách hàng khác nhau; nó khác với `COUNT(*)`, vốn đếm số dòng.

## 3. COUNT, SUM và NULL không có cùng ý nghĩa

Các hàm tổng hợp SQL có quy tắc riêng với dòng rỗng và giá trị `NULL`:

| Biểu thức | Ý nghĩa | Khi không có giá trị đầu vào |
|---|---|---|
| `COUNT(*)` | Đếm số dòng | `0` |
| `COUNT(column)` | Đếm số dòng có `column` khác `NULL` | `0` |
| `COUNT(DISTINCT column)` | Đếm số giá trị khác nhau và khác `NULL` | `0` |
| `SUM(column)` | Cộng các giá trị khác `NULL` | `NULL` nếu không có giá trị để cộng |
| `AVG(column)` | Trung bình các giá trị khác `NULL` | `NULL` nếu không có giá trị để tính |
| `MIN(column)`, `MAX(column)` | Giá trị nhỏ nhất/lớn nhất khác `NULL` | `NULL` nếu không có giá trị để so sánh |

Điểm dễ nhầm là `SUM` không tự trả về 0 khi đầu vào rỗng. Ví dụ:

```sql
SELECT
    COUNT(*) AS row_count,
    SUM(amount) AS amount_sum,
    AVG(amount) AS amount_average
FROM payments
WHERE status = 'SETTLED'
  AND 1 = 0;
```

Truy vấn trên vẫn trả về đúng một dòng vì đây là phép tổng hợp toàn cục không có `GROUP BY`. Trong dòng đó, `row_count` bằng `0`, còn `amount_sum` và `amount_average` là `NULL`.

`NULL` không có nghĩa là số 0. Nó thể hiện không có giá trị xác định cho phép tính đó. Nếu báo cáo nghiệp vụ muốn hiển thị 0 thay cho `NULL`, hãy chuyển đổi một cách có chủ đích:

```sql
SELECT COALESCE(SUM(amount), 0) AS amount_sum
FROM payments
WHERE status = 'SETTLED';
```

`COALESCE` chọn giá trị khác `NULL` đầu tiên. Việc dùng nó là một quyết định về cách biểu diễn kết quả; cần chắc chắn rằng “không có dữ liệu để cộng” thực sự nên được hiển thị giống “tổng bằng 0”.

Ngoài ra, `COUNT(*)` đếm mọi dòng, còn `COUNT(column)` bỏ qua dòng có cột đó là `NULL`. Một nhóm có 5 dòng nhưng chỉ 3 dòng có `amount` sẽ có `COUNT(*) = 5`, `COUNT(amount) = 3`. `SUM(amount)` chỉ cộng ba giá trị có mặt. Khi mô tả số lượng giao dịch và số lượng giá trị đã nhập, cần chọn đúng biểu thức.

## 4. Tập rỗng có thể tạo ra không nhóm nào hoặc một dòng tổng hợp

Đây là khác biệt quan trọng nhất khi học phép nhóm.

**Truy vấn có `GROUP BY` trên đầu vào rỗng:** không có khóa nào xuất hiện, do đó không có nhóm nào để trả về.

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
WHERE 1 = 0
GROUP BY customer_id;
```

Kết quả là bảng có 0 dòng.

**Tổng hợp toàn cục không có `GROUP BY`:** SQL xem toàn bộ đầu vào như một nhóm tổng thể. Nhóm này vẫn tồn tại ngay cả khi không có dòng nguồn, vì vậy truy vấn trả về một dòng tổng hợp:

```sql
SELECT COUNT(*) AS order_count, SUM(total) AS total_amount
FROM orders
WHERE 1 = 0;
```

Kết quả là một dòng với `order_count = 0` và `total_amount = NULL`. Nếu cần tổng thể hiện 0, có thể dùng `COALESCE(SUM(total), 0)`.

Có thể ghi nhớ bằng cách hỏi: “Tôi đang cần một kết quả cho mỗi nhóm có mặt trong dữ liệu, hay tôi đang cần một kết quả tổng thể kể cả khi không có dữ liệu?” Hai câu hỏi tạo ra hai hợp đồng khác nhau.

Một cách biểu diễn tương đương với tổng thể tường minh trong một số hệ quản trị là grouping set rỗng `GROUP BY ()`. Đây là nhóm tổng thể không có khóa phân nhóm. Cú pháp và hỗ trợ grouping sets phụ thuộc hệ quản trị; khi dùng cú pháp này, hãy kiểm tra khả năng tương thích của database.

## 5. NULL trong khóa nhóm và phép nối ngoài

Trong SQL, các dòng có khóa nhóm `NULL` được gom vào cùng một nhóm `NULL`. Điều này không có nghĩa `NULL = NULL` trở thành đúng trong phép so sánh thông thường; đó là quy tắc riêng của việc phân nhóm. Vì vậy, một nhóm có `customer_id IS NULL` vẫn có thể tồn tại nếu có các dòng nguồn mang khóa thiếu.

Một tình huống thực tế khác là báo cáo cần hiển thị mọi khách hàng, kể cả khách hàng chưa có đơn thanh toán. Nếu chỉ nhóm bảng `orders`, khách hàng không có dòng nào sẽ không xuất hiện. Cần bắt đầu từ danh mục khách hàng và nối ngoài sang đơn hàng:

```sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS paid_order_count,
    COALESCE(SUM(o.total), 0) AS paid_total
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Điều kiện trạng thái nằm trong `ON` để giữ lại khách hàng không có đơn phù hợp. Với khách hàng không có đơn, phép nối ngoài vẫn tạo một dòng kết quả có các cột `o.*` là `NULL`. Vì vậy, `COUNT(o.order_id)` bằng 0 nếu `order_id` là khóa không rỗng của đơn hàng. `COUNT(*)` lại đếm dòng được giữ từ phía `customers`, nên cho kết quả 1 trong trường hợp này. Đây là lý do cần chọn đúng cột khi đếm sau `LEFT JOIN`.

Nếu đặt `o.status = 'PAID'` trong `WHERE`, dòng mở rộng có `o.status = NULL` bị loại, khiến phép nối ngoài hoạt động như phép nối trong đối với điều kiện đó. Vị trí điều kiện `ON` hay `WHERE` vì vậy có thể thay đổi nhóm nào còn xuất hiện.

## 6. Java Stream: groupingBy tạo nhóm từ phần tử thực sự có mặt

Java Stream có thể nhóm dữ liệu bằng `Collectors.groupingBy` và tổng hợp mỗi nhóm bằng collector lồng nhau. Ví dụ, tính tổng tiền đơn đã thanh toán theo khách hàng:

```java
Map<String, BigDecimal> paidTotalByCustomer = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            Order::total,
            BigDecimal::add
        )
    ));
```

`groupingBy` chỉ tạo khóa cho những nhóm có ít nhất một phần tử đi vào collector. Nếu `orders` rỗng hoặc không có đơn nào đã thanh toán, map kết quả rỗng; không có sẵn một mục cho mọi khách hàng trong danh mục.

Ví dụ giả định `customerId` và `total` đều khác `null`. `Collectors.groupingBy` không nhận khóa phân nhóm `null`, còn phép cộng `BigDecimal` không thể cộng một giá trị `null`. Nếu dữ liệu cho phép thiếu, cần quyết định trước có loại bỏ bản ghi, gom khóa thiếu vào một nhóm riêng (chẳng hạn dùng `Optional.ofNullable(customerId)` làm khóa), hay xử lý tổng tiền thiếu theo một quy tắc riêng. Map do `groupingBy` tạo cũng không nên được xem là đã có thứ tự hiển thị nghiệp vụ; nếu cần sắp xếp khách hàng, hãy sắp xếp rõ ràng ở bước tạo kết quả.

Nếu yêu cầu là hiển thị mọi khách hàng, kể cả người chưa có đơn thanh toán, cần bổ sung miền khách hàng từ nguồn riêng:

```java
List<CustomerSummary> summaries = customers.stream()
    .map(customer -> new CustomerSummary(
        customer.id(),
        paidTotalByCustomer.getOrDefault(
            customer.id(), BigDecimal.ZERO
        )
    ))
    .toList();
```

Ở đây, `getOrDefault` quy định rằng khách hàng không có nhóm trong map sẽ được biểu diễn với tổng tiền bằng 0. Đây là quy tắc nghiệp vụ của báo cáo, không phải hành vi tự động của `groupingBy`.

Một số collector tiện dụng khác:

```java
Map<String, Long> orderCountByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.counting()
    ));

Optional<BigDecimal> totalIfPresent = orders.stream()
    .map(Order::total)
    .reduce(BigDecimal::add);

BigDecimal totalWithIdentity = orders.stream()
    .map(Order::total)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

`counting()` tạo số đếm cho từng nhóm đã có. `reduce` không có giá trị đồng nhất trả về `Optional.empty()` nếu stream rỗng. Phiên bản có identity trả về identity khi stream rỗng; với phép cộng tiền, identity là `BigDecimal.ZERO`.

## 7. Identity và phép tổng hợp: vì sao tổng rỗng thường bằng 0?

Trong đại số, một phép toán kết hợp (associative) có phần tử đơn vị (identity) tạo thành cấu trúc monoid. Identity là giá trị khi kết hợp với phần tử bất kỳ không làm thay đổi phần tử đó.

Ví dụ:

| Phép toán | Identity | Kết quả trên danh sách rỗng |
|---|---|---|
| Cộng số | `0` | `0` |
| Nhân số | `1` | `1` |
| Nối chuỗi | `""` | Chuỗi rỗng |
| Hợp tập hợp | Tập rỗng | Tập rỗng |
| Tìm giá trị nhỏ nhất/lớn nhất | Không có identity tự nhiên trong miền số thông thường | Không có giá trị; cần biểu diễn vắng mặt |

Đó là lý do phép cộng có thể định nghĩa tổng của không phần tử là 0: không có số hạng nào đóng góp, và 0 là identity của phép cộng. Tương tự, tích rỗng theo quy ước toán học là 1.

Tuy nhiên, SQL chọn ngữ nghĩa riêng cho `SUM` trên đầu vào không có giá trị: trả `NULL`. Điều này nhấn mạnh rằng “quy tắc toán học” và “hợp đồng API/database” không phải lúc nào cũng giống nhau. Khi chuyển một phép tổng hợp từ SQL sang Java, hoặc ngược lại, cần chủ động ánh xạ trường hợp rỗng.

Identity còn quan trọng với xử lý song song. Runtime có thể chia dữ liệu thành nhiều phần, tổng hợp từng phần rồi kết hợp kết quả. Phép kết hợp cần có tính kết hợp để việc thay đổi cách nhóm phần tử không làm thay đổi kết quả về mặt ngữ nghĩa. Với số thực dấu phẩy động, phép cộng có thể lệch nhẹ do làm tròn khi đổi thứ tự kết hợp; nếu yêu cầu độ chính xác tài chính, hãy chọn kiểu số và quy tắc làm tròn phù hợp.

## 8. Optional, null và giá trị mặc định là ba cách biểu diễn khác nhau

Trong Java, các phép toán như `min()`, `max()` và `average()` của stream số nguyên thủy trả về `OptionalInt`, `OptionalLong` hoặc `OptionalDouble`. Khi không có phần tử, kết quả là `Optional.empty()`. Đây là cách biểu diễn rõ ràng rằng không có giá trị để trả về.

Ngược lại, `reduce(identity, accumulator)` trả về identity trên stream rỗng. Hai lựa chọn có ý nghĩa khác nhau:

```java
Optional<BigDecimal> observedSum = amounts.stream()
    .reduce(BigDecimal::add);

BigDecimal businessTotal = amounts.stream()
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

`observedSum` cho biết có hay không có giá trị được tổng hợp. `businessTotal` luôn có một số, trong đó trường hợp rỗng được quy ước là 0. Nếu nghiệp vụ cần phân biệt “không có giao dịch” với “có giao dịch nhưng tổng bằng 0” thì chỉ giữ `businessTotal` là chưa đủ; cần thêm số lượng bản ghi hoặc một cờ hiện diện.

Trong SQL, `NULL` thường truyền qua các biểu thức và phép so sánh theo logic ba giá trị: đúng, sai và chưa biết. `NULL` không phải giá trị mặc định cho mọi trường hợp. `COALESCE` có thể thay thế nó, nhưng thay thế quá sớm có thể làm mất thông tin rằng dữ liệu ban đầu không có.

## 9. Logic và constraint: lượng từ trên tập rỗng

Trong lập trình logic, một quan hệ rỗng là quan hệ không chứa bộ (tuple) nào. Truy vấn quan hệ đó không tìm được kết quả. Tuy nhiên, biểu thức logic có lượng từ trên tập rỗng lại có ngữ nghĩa đáng chú ý:

- Mệnh đề “mọi phần tử đều thỏa P” (`forall x in S: P(x)`) đúng khi `S` rỗng. Không có phần tử phản ví dụ nào làm nó sai. Đây gọi là đúng hiển nhiên (vacuous truth).
- Mệnh đề “tồn tại phần tử thỏa P” (`exists x in S: P(x)`) sai khi `S` rỗng, vì không có phần tử nào làm chứng cho mệnh đề.

Ví dụ, quy tắc “mọi đơn trong danh sách được chọn đều đã thanh toán” vẫn đúng nếu danh sách rỗng. Nhưng quy tắc “phải có ít nhất một đơn đã thanh toán” không đúng khi danh sách rỗng. Nếu nghiệp vụ cần ít nhất một phần tử, phải thêm điều kiện tồn tại hoặc điều kiện số lượng dương; không thể chỉ dựa vào kiểm tra `forall`.

Trong constraint programming, một biến có miền rỗng thường làm mô hình vô nghiệm vì không có giá trị nào để gán cho biến. Điều này khác với một tập lựa chọn tùy chọn có thể hợp lệ khi chứa 0 phần tử. Mô hình cần phân biệt “không có giá trị hợp lệ cho biến bắt buộc” với “một collection được phép rỗng”.

Trong Datalog và các ngôn ngữ logic có phép tổng hợp, cú pháp và ngữ nghĩa nhóm trên tập rỗng có thể phụ thuộc hệ thống. Nhiều phép tổng hợp tạo nhóm từ các khóa xuất hiện trong quan hệ đầu vào; nếu một khóa không có fact tương ứng, nhóm đó có thể không xuất hiện. Muốn báo cáo cả những khóa có số lượng 0, thường cần kết hợp với một quan hệ miền (domain relation) chứa danh sách khóa cần xét. Hãy đọc rõ ngữ nghĩa của engine thay vì giả định mọi hệ logic xử lý tổng hợp giống SQL.

## 10. DSL và desired state: rỗng khác với không khai báo

Một DSL truy vấn có thể biểu diễn nhóm và tổng hợp bằng pipeline:

```text
orders
  .filter(status == PAID)
  .groupBy(customerId)
  .aggregate(
      count = count(),
      total = sum(total)
  )
```

Đây là pseudocode để mô tả ý định; cú pháp và quy tắc trên nhóm rỗng phụ thuộc DSL. Khi chuyển pipeline giữa các engine, cần kiểm tra cách chúng xử lý nhóm không có phần tử, `NULL`, phần tử trùng và identity của phép tổng hợp.

Với cấu hình desired state, cũng cần phân biệt collection được khai báo rõ là rỗng với trường không xuất hiện trong cấu hình. Ví dụ, `members: []` có thể có nghĩa trạng thái đích là không có thành viên; bỏ trường `members` có thể mang nghĩa dùng mặc định, giữ nguyên giá trị hoặc không quản lý trường đó, tùy hợp đồng API. Tương tự, `replicas: 0` khác với không khai báo `replicas`. Không nên tự suy diễn hai trường hợp này tương đương.

## 11. Chọn ngữ nghĩa cho trường hợp không có dữ liệu

Trước khi viết truy vấn hoặc pipeline tổng hợp, hãy xác định người dùng thực sự cần câu trả lời nào:

| Tình huống | Kết quả có thể phù hợp | Câu hỏi nghiệp vụ |
|---|---|---|
| Không có bản ghi đầu vào | Danh sách rỗng | Có nên hiển thị “không có dữ liệu”? |
| Không có nhóm nào | Không có dòng kết quả nhóm | Báo cáo chỉ liệt kê nhóm phát sinh hay mọi đối tượng trong danh mục? |
| Có nhóm nhưng không có giá trị hợp lệ để cộng | `NULL` hoặc 0 theo quy tắc được chọn | Không có số liệu có được xem là tổng bằng 0 không? |
| Có giá trị tổng bằng 0 | Số 0 | Đây là giao dịch triệt tiêu nhau hay không phát sinh giao dịch? |
| Có khóa nhóm thiếu | Nhóm `NULL`, loại bỏ hoặc ánh xạ sang nhãn riêng | Dữ liệu thiếu khóa có cần được báo cáo riêng không? |
| Trường cấu hình bị bỏ qua | Mặc định/không thay đổi/tùy API | Người khai báo muốn xóa hết hay không quản lý trường này? |

Không có một giá trị mặc định đúng cho mọi bài toán. Ví dụ, báo cáo tài chính có thể muốn hiển thị 0 cho tổng doanh thu trong tháng không có giao dịch, nhưng báo cáo chất lượng dữ liệu cần giữ `NULL` để cho biết không có quan sát. Hai màn hình có thể dùng cùng nguồn nhưng cần hai hợp đồng trình bày khác nhau.

## 12. Kiểm thử tập rỗng và các trường hợp biên

Các trường hợp sau nên có mặt trong bộ kiểm thử cho phép nhóm và tổng hợp:

1. **Nguồn rỗng hoàn toàn:** xác nhận truy vấn nhóm trả 0 dòng, tổng hợp toàn cục trả 1 dòng, và từng collector Java trả đúng identity hoặc giá trị vắng mặt theo API.
2. **Nguồn có dòng nhưng mọi giá trị tổng hợp là `NULL`:** phân biệt `COUNT(*)`, `COUNT(column)` và `SUM(column)`.
3. **Có nhóm khóa `NULL`:** xác nhận các dòng khóa thiếu được xử lý theo đúng quy tắc.
4. **Có đối tượng không có dòng con:** dùng danh mục gốc và phép nối ngoài để xác nhận đối tượng vẫn xuất hiện với số lượng 0 nếu đó là yêu cầu.
5. **Có dòng trùng:** xác nhận `COUNT`, `SUM` và `DISTINCT` phản ánh đúng số lần xuất hiện.
6. **Tổng bằng 0 nhưng có bản ghi:** phân biệt với trường hợp không có bản ghi bằng cách kiểm tra thêm số lượng.
7. **Nhóm bị loại bởi HAVING:** xác nhận điều kiện được áp dụng sau tổng hợp.
8. **Thứ tự nhóm:** nếu người dùng cần thứ tự hiển thị, xác nhận có sắp xếp tường minh ở đầu ra.

Với Java, hãy kiểm tra riêng `groupingBy` trên stream rỗng, `reduce` có và không có identity, `min`/`max` trên stream rỗng và cách khởi tạo các khóa cần xuất hiện dù không có phần tử. Với SQL, kiểm tra cả truy vấn có `GROUP BY` và tổng hợp toàn cục không có `GROUP BY`; hai trường hợp không tạo cùng số dòng.

## 13. Một số nguyên tắc khi thiết kế phép tổng hợp

- Xác định rõ đơn vị nhóm và khóa nhóm trước khi chọn hàm tổng hợp.
- Phân biệt tập hợp với đa tập để biết bản ghi trùng có được tính nhiều lần không.
- Tách điều kiện lọc bản ghi (`WHERE`) khỏi điều kiện lọc nhóm (`HAVING`).
- Quy định rõ trường hợp đầu vào rỗng, toàn `NULL`, khóa thiếu và nhóm không phát sinh.
- Chọn identity, `Optional`, `NULL` hoặc giá trị mặc định theo ý nghĩa nghiệp vụ.
- Nếu cần hiển thị cả đối tượng không có dữ liệu con, bắt đầu từ quan hệ miền đầy đủ rồi nối với dữ liệu phát sinh.
- Đừng dựa vào thứ tự tình cờ của nhóm; sắp xếp rõ ràng ở ranh giới kết quả.
- Với xử lý song song, dùng phép kết hợp có tính kết hợp và identity phù hợp; lưu ý sai số làm tròn của số thực.

Nhóm dữ liệu và tổng hợp là những phép biến đổi khai báo: ta mô tả cách phân loại dữ liệu và đại lượng cần tính, để engine thực hiện trên các bản ghi phù hợp. Muốn kết quả đáng tin cậy, đặc tả cần bao gồm cả những gì xảy ra khi không có bản ghi, không có nhóm hoặc không có giá trị để tổng hợp. Chính những trường hợp biên này làm rõ ý nghĩa thật sự của truy vấn và giúp các cách triển khai khác nhau giữ cùng một hợp đồng.
