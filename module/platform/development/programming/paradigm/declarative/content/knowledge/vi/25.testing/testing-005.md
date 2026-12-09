# So sánh với cách tính tham chiếu đơn giản trên cùng đầu vào

Một cách kiểm thử mạnh cho chương trình khai báo là chạy hai cách tính trên cùng một đầu vào rồi so sánh kết quả. Cách thứ nhất là implementation thật: SQL query, Java Stream pipeline, DSL engine, rule engine hoặc query plan đã tối ưu. Cách thứ hai là một phép tính tham chiếu nhỏ, trực tiếp và dễ đọc, được viết để thể hiện rõ quy tắc nghiệp vụ.

Cách tính tham chiếu thường được gọi là reference implementation hoặc oracle. Nó không cần nhanh hay tổng quát. Nhiệm vụ của nó là làm rõ kết quả đúng theo đặc tả. Khi hai cách tính cho kết quả khác nhau, test phát hiện được lỗi trong implementation, trong giả định về semantics hoặc đôi khi trong chính đặc tả.

Kỹ thuật chạy nhiều implementation trên cùng dữ liệu để tìm khác biệt thường được gọi là differential testing. Nó đặc biệt hữu ích khi engine có tối ưu hóa phức tạp và khó viết expected output thủ công cho mọi trường hợp.

## 1. Ý tưởng của phép so sánh tham chiếu

Giả sử một hệ thống cần chọn các đơn hàng đủ điều kiện miễn phí vận chuyển:

- Đơn hàng đã thanh toán.
- Đơn hàng chưa bị hủy.
- Khách hàng tồn tại và đang hoạt động.
- Tổng tiền đạt ngưỡng hoặc khách hàng thuộc hạng ưu tiên.
- Phương thức giao hàng được hỗ trợ.

Ta có thể triển khai quy tắc bằng SQL, Java Stream hoặc một DSL. Để kiểm tra, viết thêm một hàm tham chiếu dùng vòng lặp đơn giản, mỗi điều kiện được thể hiện trực tiếp.

~~~text
                 Cùng một snapshot đầu vào
                            |
                 +----------+----------+
                 |                     |
                 v                     v
        Implementation thật      Reference calculation
          SQL / DSL / Stream        vòng lặp đơn giản
                 |                     |
                 v                     v
             Kết quả A              Kết quả B
                 |                     |
                 +----------+----------+
                            |
                            v
                   Chuẩn hóa kết quả
                            |
                            v
                      So sánh A và B
                            |
                  +---------+---------+
                  |                   |
                  v                   v
                Khớp              Có khác biệt
                  |                   |
                  v                   v
                PASS            Phân tích lỗi
~~~

Điểm cốt lõi là cả hai cách tính phải nhận cùng dữ liệu, cùng tham số và cùng hợp đồng semantics. Nếu một bên đọc snapshot mới hơn, dùng timezone khác hoặc xử lý NULL khác, phép so sánh không còn công bằng.

## 2. Reference implementation là gì?

Reference implementation là một cách triển khai độc lập, đơn giản và có thể kiểm tra để biểu diễn hành vi được mong đợi.

Một reference implementation tốt thường có các đặc điểm:

- Dùng cấu trúc điều khiển trực tiếp như vòng lặp và điều kiện.
- Ưu tiên dễ đọc hơn hiệu năng.
- Không gọi lại cùng optimizer hoặc execution engine đang được kiểm thử.
- Thể hiện rõ từng điều kiện nghiệp vụ.
- Có phạm vi nhỏ và đầu vào dễ kiểm soát.
- Có thể chạy trên tập dữ liệu nhỏ nhưng chứa nhiều trường hợp biên.
- Có kết quả xác định khi đầu vào và tham số không đổi.

Ví dụ, nếu implementation thật dùng SQL với nhiều join, subquery và index, reference có thể duyệt từng đơn hàng trong bộ nhớ, tìm khách hàng bằng map và kiểm tra từng điều kiện.

### Reference implementation không phải bản sao thứ hai

Nếu chép nguyên SQL query sang một query builder khác, cả hai có thể mắc cùng một lỗi về join hoặc NULL. Nếu reference gọi chính DSL evaluator đang được kiểm thử, nó không tạo ra một oracle độc lập.

Hãy triển khai cùng quy tắc bằng một cách biểu đạt khác, đơn giản hơn. Mục đích là giảm khả năng hai implementation có cùng một lỗi do cùng cấu trúc hoặc cùng giả định kỹ thuật.

### Reference có thể chậm

Reference có thể dùng thuật toán vét cạn, vòng lặp lồng nhau hoặc cấu trúc dữ liệu đơn giản. Với vài trăm bản ghi, một cách tính O(n²) có thể chấp nhận được nếu nó rõ ràng và chạy nhanh trong test.

Implementation production có thể dùng index, hash join, parallel execution hoặc incremental computation. Hai bên khác nhau về cách làm nhưng phải tương đương về kết quả theo hợp đồng.

## 3. Bắt đầu bằng hợp đồng đầu vào và đầu ra

Trước khi viết reference, cần ghi rõ phép tính nhận gì và trả gì.

Ví dụ:

~~~text
Input:
  orders: danh sách đơn hàng của một snapshot
  customers: map khách hàng theo customerId
  threshold: ngưỡng tiền tệ VND

Output:
  danh sách orderId đủ điều kiện miễn phí vận chuyển

Semantics:
  status NULL không đủ điều kiện
  customer không tồn tại không đủ điều kiện
  total NULL không đủ điều kiện
  threshold bắt buộc và dùng currency VND
  total bằng threshold được xem là đạt
  priority customer được miễn ngưỡng tiền
  chỉ HOME và STORE_PICKUP được hỗ trợ
  kết quả không phụ thuộc thứ tự input
~~~

Hợp đồng này quan trọng hơn cú pháp SQL hay Java. Nếu chưa thống nhất semantics của dữ liệu thiếu, tiền tệ, thứ tự hoặc duplicate, hai implementation có thể khác nhau mà không thể kết luận bên nào sai.

### Phân biệt dữ liệu đầu vào và môi trường thực thi

Đầu vào của phép tính có thể bao gồm:

- Bản ghi nghiệp vụ.
- Tham số như ngưỡng, timezone hoặc khoảng thời gian.
- Version policy hoặc DSL.
- Snapshot/version của nguồn dữ liệu.
- Clock cố định nếu quy tắc dùng thời gian hiện tại.

Môi trường thực thi gồm database, driver, engine, cấu hình optimizer và runtime. Test cần cố định hoặc ghi lại các yếu tố có thể làm thay đổi kết quả.

## 4. Dùng cùng một snapshot thật sự

“Cùng đầu vào” không có nghĩa là hai implementation cùng nhận một câu mô tả đầu vào. Chúng phải đọc cùng một tập dữ liệu logic.

Một lỗi thường gặp:

1. Chạy SQL trên database.
2. Một lúc sau đọc dữ liệu bằng Java để tính reference.
3. Trong khoảng thời gian đó có đơn hàng mới hoặc trạng thái khách hàng thay đổi.
4. Hai kết quả khác nhau dù cả hai implementation đều đúng tại thời điểm đọc của mình.

### Cách cố định đầu vào

Với test nhỏ:

- Tạo fixture bất biến trong bộ nhớ.
- Đưa cùng fixture vào reference và test engine.
- Không sửa fixture giữa hai lần chạy.

Với database:

- Nạp dữ liệu vào database test riêng.
- Chạy hai cách tính trên cùng snapshot hoặc transaction snapshot nếu hệ quản trị hỗ trợ.
- Hoặc export một tập dữ liệu có version rồi dùng nó cho reference.
- Cố định các tham số và timestamp.

Với stream:

- Dùng cùng event trace, cùng event IDs và timestamps.
- Cố định thứ tự phát event vào nguồn.
- Kiểm soát watermark, processing clock và checkpoint.

Với desired-state controller:

- Dùng cùng desired state và cùng observed-state fixture.
- So sánh kế hoạch thay đổi được tính ra.
- Dùng fake actuator để kiểm tra ý định trước khi thực hiện side effect.

### Snapshot và transaction isolation

Một truy vấn SQL có thể nhìn thấy dữ liệu theo transaction isolation. Reference đọc từ một bản export khác có thể không cùng snapshot. Nếu cần so sánh chính xác, hãy ghi lại transaction boundary hoặc snapshot identifier.

Không nên chạy hai phép tính đồng thời trên dữ liệu đang thay đổi rồi giả định chúng thấy cùng một trạng thái.

## 5. Ví dụ: SQL so với vòng lặp Java đơn giản

Giả sử mô hình dữ liệu có các trường:

~~~text
Order:
  id
  customerId
  paymentStatus
  orderStatus
  total
  deliveryMethod

Customer:
  id
  active
  priorityMember
~~~

Hợp đồng đã quy định các giá trị NULL không đủ điều kiện. Ngưỡng bắt buộc và total đều là Money VND; ví dụ giả định mọi total trong bảng đã dùng cùng currency VND, customer.id là duy nhất, customerId tham chiếu tối đa một khách hàng, còn active và priority_member là NOT NULL.

### Implementation SQL

~~~sql
SELECT o.id
FROM orders o
JOIN customers c
  ON c.id = o.customer_id
WHERE o.payment_status = 'PAID'
  AND o.order_status IS NOT NULL
  AND o.order_status <> 'CANCELLED'
  AND c.active = TRUE
  AND o.total_amount IS NOT NULL
  AND (
      o.total_amount >= :threshold
      OR c.priority_member = TRUE
  )
  AND o.delivery_method IN ('HOME', 'STORE_PICKUP')
ORDER BY o.id;
~~~

Query mô tả tập đơn hàng thỏa điều kiện. Database có thể chọn join algorithm, index và execution plan riêng.

### Reference implementation Java

~~~java
List<Long> referenceEligibleOrderIds(
    List<Order> orders,
    Map<Long, Customer> customers,
    BigDecimal threshold
) {
    List<Long> result = new ArrayList<>();

    for (Order order : orders) {
        if (order.paymentStatus() != PaymentStatus.PAID) {
            continue;
        }

        if (order.orderStatus() == null
                || order.orderStatus() == OrderStatus.CANCELLED) {
            continue;
        }

        Customer customer = customers.get(order.customerId());
        if (customer == null || !customer.active()) {
            continue;
        }

        if (order.total() == null) {
            continue;
        }

        boolean meetsThreshold =
            order.total().compareTo(threshold) >= 0;

        if (!meetsThreshold && !customer.priorityMember()) {
            continue;
        }

        boolean supportedDelivery =
            order.deliveryMethod() == DeliveryMethod.HOME
            || order.deliveryMethod() == DeliveryMethod.STORE_PICKUP;

        if (!supportedDelivery) {
            continue;
        }

        result.add(order.id());
    }

    result.sort(Long::compareTo);
    return result;
}
~~~

Reference cố ý dùng vòng lặp và continue. Mỗi điều kiện được kiểm tra theo đúng hợp đồng. Nó không cần tối ưu join hay dùng cùng query planner với SQL.

### So sánh kết quả

~~~java
List<Long> expected =
    referenceEligibleOrderIds(fixture.orders(),
                              fixture.customers(),
                              threshold);

List<Long> actual =
    repository.findEligibleOrderIds(threshold);

assertEquals(expected, actual);
~~~

Trong test thực tế, repository và reference phải đọc cùng fixture/snapshot. Nếu SQL không có ORDER BY, cần chuẩn hóa thứ tự trước khi so sánh vì quan hệ không bảo đảm thứ tự hàng nếu không yêu cầu rõ.

## 6. So sánh đúng cấu trúc kết quả

Không phải mọi kết quả đều nên so sánh bằng equals trực tiếp.

### Sequence: thứ tự có ý nghĩa

Nếu đầu ra là danh sách đã sắp xếp, thứ tự là một phần hợp đồng. So sánh từng phần tử theo vị trí.

Ví dụ, kết quả tìm đường đi hoặc danh sách xếp hạng cần giữ thứ tự.

### Set: thứ tự không có ý nghĩa, phần tử không lặp

Nếu đặc tả nói chỉ cần tập ID duy nhất, có thể so sánh set. Tuy nhiên, set sẽ che giấu lỗi trả trùng.

### Multiset: thứ tự không có ý nghĩa nhưng số lần xuất hiện có ý nghĩa

Một query join có thể vô tình trả cùng orderId nhiều lần. Nếu chuyển cả hai kết quả thành Set, test có thể bỏ qua lỗi này.

Với truy vấn dự kiến trả một hàng cho mỗi đơn hàng, có thể sort danh sách nhưng giữ nguyên duplicate rồi so sánh:

~~~java
expected.sort(Long::compareTo);
actual.sort(Long::compareTo);
assertEquals(expected, actual);
~~~

Nếu hợp đồng yêu cầu uniqueness, hãy kiểm tra thêm:

~~~java
assertEquals(actual.size(), new HashSet<>(actual).size());
~~~

### Map hoặc bảng

Với kết quả tổng hợp theo key, so sánh key và value. Nếu thứ tự cột hoặc tên alias là một phần API, kiểm tra chúng riêng.

### So sánh cấu trúc có thứ tự

Với AST, plan hoặc cây constraint, có thể không cần so sánh object identity. Hãy chuẩn hóa thành cấu trúc ngữ nghĩa rồi so sánh node, operator, type và tham số quan trọng.

Không chuẩn hóa quá mạnh đến mức xóa mất khác biệt cần phát hiện. Ví dụ, sort một danh sách có thứ tự nghiệp vụ sẽ che giấu lỗi.

## 7. Chuẩn hóa dữ liệu trước khi so sánh

Hai kết quả có thể biểu diễn cùng một giá trị theo định dạng khác nhau. Chuẩn hóa giúp so sánh phần semantics thực sự quan trọng.

Những yếu tố thường cần chuẩn hóa:

- Thứ tự hàng khi hợp đồng không quy định thứ tự.
- Kiểu số và precision.
- Timestamp và timezone.
- Tên field/alias nếu API cho phép tương đương.
- Biểu diễn enum.
- Null và giá trị vắng mặt.
- Thứ tự key trong map hoặc object.

### Không chuẩn hóa để che lỗi

Chỉ chuẩn hóa những khác biệt không thuộc hợp đồng.

Nếu output yêu cầu giữ nguyên currency, không được bỏ currency khi so sánh. Nếu output yêu cầu thứ tự ổn định, không được sort để làm hai kết quả khớp. Nếu duplicate là lỗi, không được chuyển về Set.

### Tiền tệ và số thập phân

Java BigDecimal có thể biểu diễn 10.0 và 10.00. Phương thức equals phân biệt scale; compareTo xem chúng có cùng giá trị số.

~~~java
new BigDecimal("10.0").equals(new BigDecimal("10.00"));    // false
new BigDecimal("10.0").compareTo(new BigDecimal("10.00")); // 0
~~~

Nếu hợp đồng chỉ quan tâm giá trị tiền, hãy chuẩn hóa scale/currency hoặc so sánh bằng compareTo. Nếu scale là một phần của định dạng đầu ra, cần kiểm tra riêng.

Không dùng epsilon tùy tiện cho tiền. Với phép tính tiền tệ, hãy quy định precision, rounding mode và thời điểm làm tròn.

### Số thực dấu phẩy động

Với float/double, thứ tự cộng có thể làm kết quả khác nhau do sai số biểu diễn và tính không kết hợp của phép cộng dấu phẩy động.

Nếu hợp đồng cho phép sai số, định nghĩa rõ absolute tolerance và relative tolerance:

~~~text
abs(actual - expected)
    <= max(absTolerance,
           relativeTolerance * abs(expected))
~~~

Nếu hợp đồng yêu cầu kết quả chính xác, hãy dùng kiểu số phù hợp và phép tính xác định thay vì nới tolerance để test qua.

### Thời gian

Chuẩn hóa timestamp về cùng instant và timezone trước khi so sánh. Phân biệt:

- Instant trên timeline.
- Local date/time chưa có timezone.
- Ngày lịch theo timezone nghiệp vụ.
- Timestamp có precision giây, mili giây hoặc micro giây.

Không cắt bỏ milliseconds hoặc timezone nếu chúng có ý nghĩa với hợp đồng.

## 8. NULL, missing và semantics khác nhau giữa engine

Đây là một trong những nguồn sai khác quan trọng nhất khi so sánh SQL với Java hoặc DSL.

SQL có logic ba giá trị: TRUE, FALSE và UNKNOWN. So sánh với NULL thường tạo UNKNOWN; WHERE chỉ giữ hàng có kết quả TRUE.

Java primitive boolean có hai giá trị. Java Boolean có thể null; unboxing null có thể gây NullPointerException. Một phép so sánh enum bằng != có thể trả true khi một phía là null, tùy biểu thức.

Ví dụ:

~~~sql
WHERE status <> 'CANCELLED'
~~~

Hàng có status NULL không qua WHERE vì biểu thức là UNKNOWN.

Trong Java:

~~~java
status != OrderStatus.CANCELLED
~~~

nếu status là null, biểu thức trả true. Nếu muốn cùng semantics với SQL trong trường hợp này, phải viết guard rõ ràng:

~~~java
status != null && status != OrderStatus.CANCELLED
~~~

### Lập bảng semantics trước khi so sánh

| Trường hợp | SQL WHERE | Java theo hợp đồng ví dụ |
|---|---|---|
| status = PAID | TRUE | true |
| status = CANCELLED | FALSE | false |
| status = NULL | UNKNOWN, bị loại | false theo guard |
| customer không tồn tại | Phụ thuộc JOIN | false theo reference |
| total = NULL | So sánh UNKNOWN | false theo guard |

Không nên mặc định Java, SQL và DSL tự có cùng semantics. Hợp đồng miền cần quyết định cách xử lý missing/unknown; từng implementation phải thực hiện đúng hợp đồng đó.

### Missing khác NULL

Trong JSON hoặc DSL, field không xuất hiện có thể khác với field xuất hiện nhưng mang null. Với cấu hình patch, “không khai báo” có thể nghĩa là giữ nguyên giá trị; null có thể nghĩa là xóa giá trị.

Reference cần biểu diễn được cả hai nếu chúng khác nhau trong nghiệp vụ.

## 9. So sánh phép tổng hợp và dữ liệu rỗng

Các engine có thể khác nhau ở trường hợp không có hàng.

Ví dụ, SQL:

~~~sql
SELECT SUM(amount)
FROM payments
WHERE status = 'SUCCESS';
~~~

Khi không có hàng phù hợp, SUM thường trả NULL theo semantics SQL. Java reduce với identity bằng zero trả BigDecimal.ZERO:

~~~java
BigDecimal total = payments.stream()
    .filter(Payment::successful)
    .map(Payment::amount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Hai kết quả khác nhau dù cả hai có thể được xem là hợp lý. Nếu hợp đồng muốn tổng rỗng là 0, SQL có thể dùng:

~~~sql
SELECT COALESCE(SUM(amount), 0)
FROM payments
WHERE status = 'SUCCESS';
~~~

Nếu nghiệp vụ muốn “chưa có dữ liệu” khác với “tổng bằng 0”, reference phải giữ sự phân biệt đó.

Các trường hợp cần kiểm tra:

- Collection rỗng.
- Không có group nào.
- Group có nhưng tất cả value đều null.
- Count trên tập rỗng.
- Min/max khi không có giá trị.
- Join không tìm thấy bản ghi.

## 10. Reference cho SQL, Java Stream và DSL engine

Mỗi implementation có thể được đối chiếu với một reference khác.

### SQL so với tính toán trong bộ nhớ

SQL xử lý dữ liệu trong database; reference tải fixture nhỏ về bộ nhớ và tính bằng vòng lặp. Đây là cách tốt để kiểm tra query, join, group by, aggregate và null handling.

Không dùng reference in-memory cho dataset quá lớn trong mọi test. Nó có thể là oracle cho dữ liệu nhỏ và kiểm thử tích hợp có kiểm soát.

### Java Stream so với vòng lặp imperative

Implementation:

~~~java
long count = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .filter(order -> order.total() != null)
    .filter(order -> order.total().signum() > 0)
    .count();
~~~

Reference:

~~~java
long referenceCount(List<Order> orders) {
    long count = 0;
    for (Order order : orders) {
        if (order.status() == OrderStatus.PAID
                && order.total() != null
                && order.total().signum() > 0) {
            count++;
        }
    }
    return count;
}
~~~

Hai cách khác nhau về cấu trúc nhưng kiểm tra cùng điều kiện. Reference phải phản ánh đúng semantics của null và trạng thái.

### DSL engine so với interpreter đơn giản

Một DSL có thể biên dịch sang SQL hoặc IR tối ưu. Có thể xây một interpreter tham chiếu trực tiếp trên AST:

~~~text
evaluateReference(expression, row):
  match expression:
    Equals(path, value):
      return compare(resolve(path, row), value)
    And(left, right):
      return andWithDeclaredNullSemantics(
          evaluateReference(left, row),
          evaluateReference(right, row))
    Or(left, right):
      return orWithDeclaredNullSemantics(
          evaluateReference(left, row),
          evaluateReference(right, row))
    Not(inner):
      return negateWithDeclaredNullSemantics(
          evaluateReference(inner, row))
~~~

Interpreter có thể chậm nhưng dễ kiểm tra. Nó giúp so sánh:

- AST interpreter chưa tối ưu.
- IR đã tối ưu.
- SQL được sinh.
- Kết quả thực thi trong database.

Nếu interpreter và SQL khác nhau, có thể lỗi nằm trong lowering, optimizer, SQL generation hoặc semantics của adapter.

## 11. Dùng brute force làm reference cho constraint solver

Constraint solver có thể dùng thuật toán tối ưu hóa, propagation hoặc search phức tạp. Với miền giá trị nhỏ, reference đơn giản có thể liệt kê mọi tổ hợp và lọc những tổ hợp thỏa ràng buộc.

Ví dụ bài toán phân công:

- Ba nhân viên.
- Ba ca làm.
- Mỗi ca cần một người.
- Mỗi người tối đa một ca.
- Một số người không đủ điều kiện cho một số ca.

Reference có thể liệt kê tất cả hoán vị, kiểm tra constraint và thu tập nghiệm hợp lệ.

Implementation solver có thể trả một nghiệm hoặc nhiều nghiệm tùy API. Vì vậy cần so sánh theo hợp đồng:

- Nếu yêu cầu tìm một nghiệm bất kỳ: kiểm tra nghiệm trả về thỏa tất cả constraint.
- Nếu yêu cầu tối ưu: kiểm tra tính hợp lệ và giá trị objective tối ưu trên miền nhỏ.
- Nếu yêu cầu liệt kê mọi nghiệm: so sánh tập nghiệm đầy đủ.
- Nếu yêu cầu kết luận unsatisfiable: xác nhận reference cũng không tìm thấy nghiệm.

Không so sánh trực tiếp thứ tự nghiệm nếu solver không cam kết thứ tự đó.

## 12. Dùng reference cho stream processing

Stream engine có thể phân tán, xử lý song song và duy trì state. Reference có thể xử lý event trace nhỏ theo một vòng lặp tuần tự, dễ hiểu.

Ví dụ, tính tổng payment theo tumbling window năm phút dựa trên event time:

~~~text
reference:
  for event in eventTrace:
    if event is a valid payment:
      windowStart = floorToFiveMinuteBoundary(event.eventTime)
      totals[event.merchantId, windowStart] += event.amount
  return totals
~~~

Implementation thật có thể dùng partition, watermark, checkpoint và state backend. Reference dùng map đơn giản.

Để so sánh công bằng, phải xác định:

- Event trace có cùng IDs và timestamps.
- Duplicate có được loại theo event ID không?
- Window dựa trên event time hay processing time?
- Biên window là [start, end) hay quy ước khác?
- Late event có được chấp nhận không?
- Kết quả được so sánh sau khi watermark đến mốc nào?
- Output là append, upsert hay retract?

Reference không nên giả định mọi event đến đúng thứ tự nếu test đang kiểm tra out-of-order.

### Mô phỏng watermark đơn giản

Reference có thể giữ một tập event nhỏ, sắp xếp theo event time và áp dụng một quy tắc watermark được đặc tả. Khi test late event, đưa event đến sau khi watermark đã vượt qua timestamp của nó rồi kiểm tra chính sách correction/drop.

Không dùng một reference chỉ sort toàn bộ event trước khi tính nếu engine production được yêu cầu xử lý online và phát kết quả provisional. Cách sort có thể cho kết quả cuối đúng nhưng không kiểm tra được thời điểm phát và changelog.

## 13. Reference cho desired-state reconciliation

Với desired-state controller, kết quả không chỉ là một giá trị. Nó có thể là kế hoạch hành động để đưa observed state về desired state.

Ví dụ:

~~~text
desired:
  replicas = 3

observed:
  replicas = 2
~~~

Reference đơn giản:

~~~text
if observed.replicas < desired.replicas:
    expectedAction = CREATE_REPLICAS(
        desired.replicas - observed.replicas)
else if observed.replicas > desired.replicas:
    expectedAction = REMOVE_REPLICAS(
        observed.replicas - desired.replicas)
else:
    expectedAction = NO_OP
~~~

Implementation controller có thể có logic phức tạp hơn do quota, rollout, health check và dependency. Reference giúp kiểm tra phần quyết định thuần: từ desired/observed state ra action plan.

Không chạy cả reference lẫn controller trên môi trường thật để so sánh side effect. Dùng fake actuator hoặc dry-run để so sánh kế hoạch, sau đó có test tích hợp riêng cho việc áp dụng hành động.

## 14. Tạo dữ liệu kiểm thử có chủ đích

Reference testing mạnh hơn khi dữ liệu có nhiều trường hợp biên thay vì chỉ vài bản ghi bình thường.

Với ví dụ đơn hàng, hãy tạo các trường hợp:

| Trường hợp | Kỳ vọng |
|---|---|
| Đã thanh toán, hoạt động, đủ ngưỡng, giao HOME | Được chọn |
| Đúng bằng ngưỡng | Được chọn |
| Thấp hơn ngưỡng một đơn vị tiền | Bị loại nếu không ưu tiên |
| Khách hàng ưu tiên nhưng tổng thấp | Được chọn |
| Chưa thanh toán | Bị loại |
| Đã hủy | Bị loại |
| Trạng thái NULL | Bị loại theo hợp đồng |
| Customer không tồn tại | Bị loại |
| Customer inactive | Bị loại |
| Total NULL | Bị loại |
| Delivery method không hỗ trợ | Bị loại |
| Input rỗng | Kết quả rỗng |
| Nhiều đơn hàng cùng khách hàng | Đánh giá độc lập từng đơn |

### Test boundary

Với ngưỡng 500.000 VND, kiểm tra:

- 499.999.
- 500.000.
- 500.001.

Nếu dùng decimal có phần lẻ, kiểm tra precision và rounding theo hợp đồng. Nếu tiền lưu theo minor unit, dùng số nguyên tương ứng.

### Test combination

Không chỉ kiểm tra từng điều kiện riêng. Cần tổ hợp điều kiện:

- Khách hàng ưu tiên nhưng đơn hàng bị hủy.
- Đơn hàng đã thanh toán nhưng customer inactive.
- Tổng đủ ngưỡng nhưng delivery method không hỗ trợ.
- Nhiều điều kiện cùng sai.

Các test này phát hiện lỗi ngoặc AND/OR và precedence.

## 15. Property-based testing: sinh nhiều đầu vào và so sánh

Viết tay fixture giúp hiểu các ví dụ quan trọng. Nhưng số tổ hợp tăng nhanh khi có nhiều field, enum và giá trị biên.

Property-based testing dùng generator tạo nhiều input hợp lệ hoặc có chủ đích, chạy implementation và reference, rồi so sánh.

~~~text
for seed in deterministicSeeds:
    input = generateOrders(seed)
    expected = reference(input, parameters)
    actual = productionImplementation(input, parameters)
    assert equivalent(expected, actual)
~~~

### Generator nên tạo dữ liệu có ý nghĩa

Không nên chỉ sinh số ngẫu nhiên đồng đều. Generator nên tăng tần suất:

- NULL hoặc missing nếu schema cho phép.
- Giá trị ngay dưới/trên boundary.
- Enum ở mọi trạng thái.
- Collection rỗng và collection lớn.
- Duplicate key hoặc duplicate event.
- Timestamp sát biên window.
- Unicode và chuỗi có độ dài khác nhau nếu string semantics liên quan.
- Tổ hợp nhiều điều kiện cùng sai.

### Shrinking để tìm ví dụ nhỏ nhất

Khi một input lớn làm hai implementation khác nhau, property-testing framework có thể rút gọn:

- Bớt đơn hàng.
- Bớt khách hàng.
- Đơn giản hóa trạng thái.
- Đưa số tiền gần boundary.
- Bỏ field không liên quan.

Một ví dụ thất bại nhỏ dễ hiểu hơn một fixture gồm hàng nghìn bản ghi. Lưu input đã shrink thành regression test để lỗi không quay lại.

### Seed phải được ghi lại

Khi test dùng random generator, lưu seed và input thất bại. Không để lỗi chỉ xuất hiện một lần rồi không thể tái hiện.

## 16. Metamorphic testing: kiểm tra quan hệ giữa nhiều lần chạy

Đôi khi khó biết expected output chính xác cho một input lớn. Metamorphic testing kiểm tra quan hệ phải đúng khi biến đổi input hoặc tham số.

Với policy miễn phí vận chuyển:

### Thêm một đơn hàng không đủ điều kiện

Nếu thêm một đơn hàng đã bị hủy, tập ID đủ điều kiện không được thay đổi.

### Thêm một đơn hàng đủ điều kiện với ID mới

Kết quả phải có thêm đúng ID đó, các ID khác giữ nguyên.

### Hoán vị đầu vào

Nếu đặc tả không quy định thứ tự theo input, hoán vị danh sách đơn hàng không được thay đổi kết quả ngữ nghĩa.

### Tăng ngưỡng

Với khách hàng không ưu tiên, tăng ngưỡng không thể làm một đơn hàng trước đó không đủ điều kiện trở thành đủ điều kiện. Điều kiện này phải được giới hạn đúng phạm vi; khách hàng ưu tiên được miễn ngưỡng nên không nhất thiết thay đổi.

### Thêm dữ liệu không liên quan

Thêm một khách hàng không được tham chiếu không nên làm thay đổi kết quả.

Metamorphic relation cần xuất phát từ đặc tả. Một quan hệ có vẻ hiển nhiên có thể sai nếu nghiệp vụ có ranking, quota hoặc giới hạn toàn cục.

## 17. Differential testing giữa nhiều implementation

Khi một đặc tả có nhiều engine, có thể chạy cùng fixture qua tất cả:

~~~text
                 Shared input + parameters
                    /       |       \
                   /        |        \
                  v         v         v
              SQL engine  Java API  DSL interpreter
                  \         |        /
                   \        |       /
                    v       v      v
                    Normalize outputs
                             |
                             v
                     Compare semantics
~~~

Các cặp hữu ích:

- SQL query so với reference in-memory.
- Java Stream so với imperative loop.
- DSL interpreter so với optimized IR.
- DSL query so với SQL generated.
- Constraint solver so với brute-force enumerator trên miền nhỏ.
- Stream engine so với sequential event simulator.
- Desired-state controller so với pure action planner.

### Đừng so sánh những implementation có hợp đồng khác nhau

Ví dụ, một engine dùng processing time và engine khác dùng event time có thể cho kết quả khác khi event đến muộn. Trước khi so sánh, phải cấu hình cùng time semantics hoặc chủ ý test sự khác biệt đó.

Nếu một engine dùng decimal chính xác và engine khác dùng double, cần thống nhất precision hoặc định nghĩa tolerance hợp lệ.

### Dùng nhiều reference khi rủi ro cao

Với quyết định ảnh hưởng đến tiền hoặc quyền truy cập, có thể dùng:

- Reference đơn giản trong bộ nhớ.
- Bộ ví dụ expected output được chuyên gia nghiệp vụ duyệt.
- Một implementation độc lập thứ ba hoặc kiểm tra invariant.

Nhiều oracle độc lập giúp giảm nguy cơ một reference bị sai mà mọi test vẫn xanh.

## 18. Kiểm thử chính reference implementation

Reference cũng là code và có thể có bug. Không được coi nó đúng chỉ vì nó đơn giản.

Hãy kiểm tra reference bằng:

- Ví dụ tính tay có expected output rõ.
- Bảng quyết định cho các nhánh quan trọng.
- Unit test cho từng predicate.
- Kiểm tra boundary và NULL.
- Review độc lập với người viết implementation production.
- Invariant hoặc metamorphic relation.

### Tránh common-mode failure

Common-mode failure xảy ra khi hai implementation mắc cùng lỗi do dùng chung logic, giả định hoặc dữ liệu sai.

Ví dụ:

- Cả hai dùng cùng một hàm parse currency bị lỗi.
- Cả hai cùng hiểu nhầm “đã thanh toán” là “đã gửi yêu cầu thanh toán”.
- Reference gọi cùng DSL evaluator.
- Cả hai lấy dữ liệu từ cùng một fixture đã được tạo sai.

Có thể giảm rủi ro bằng cách viết reference độc lập, kiểm tra dữ liệu fixture, review semantics và dùng một số expected result được tính thủ công.

## 19. Phân tích khác biệt khi test thất bại

Một test tốt không chỉ báo “expected != actual”. Nó cần cho biết khác biệt nằm ở đâu.

Ví dụ:

~~~text
DIFFERENTIAL TEST FAILED
Case: order-policy-seed-1842
Input:
  orderId: 42
  paymentStatus: PAID
  orderStatus: NULL
  customerActive: true
  total: 700000 VND

Reference:
  order 42 excluded

SQL implementation:
  order 42 included

Possible cause:
  NULL orderStatus was treated as not-cancelled in one implementation.
~~~

Thông báo nên có:

- Seed hoặc case ID.
- Input đã được shrink.
- Tham số và version policy.
- Kết quả của mỗi implementation.
- Phần tử thừa hoặc thiếu.
- Trường khác biệt.
- Snapshot/version đầu vào.
- Engine/version/configuration liên quan.

### Phân loại lỗi

- Reference sai.
- Implementation production sai.
- Hai bên dùng semantics khác nhau.
- Input fixture không nhất quán.
- Chuẩn hóa kết quả quá mạnh hoặc quá yếu.
- Lỗi không xác định do concurrency hoặc thời gian.
- Đặc tả chưa đủ rõ để xác định expected behavior.

Không nên sửa test để làm nó xanh trước khi hiểu nguyên nhân. Nếu phát hiện hợp đồng thiếu, cập nhật đặc tả và thêm test thể hiện quyết định mới.

## 20. Khi nào không nên chỉ dựa vào reference comparison?

Reference comparison rất hữu ích nhưng không thay thế mọi loại test.

### Không chứng minh hiệu năng production

Reference thường chạy trên dữ liệu nhỏ và thuật toán đơn giản. Nó không chứng minh query plan, throughput, latency hoặc memory usage của engine production.

### Không kiểm tra đầy đủ transaction semantics

Một vòng lặp trong bộ nhớ không tái hiện được isolation, locking, deadlock, race condition hoặc commit behavior của database. Cần integration test trên database phù hợp.

### Không xác minh external side effects

Reference action plan không chứng minh API bên ngoài nhận request đúng một lần. Cần contract test và integration test với sink/actuator giả lập hoặc môi trường kiểm thử.

### Không kiểm tra hết hành vi phân tán

Reference tuần tự không tái hiện partition failure, network partition, clock skew, checkpoint recovery hoặc rebalancing. Cần failure-injection và test phân tán.

### Không thay thế review đặc tả

Hai implementation có thể khớp hoàn toàn nhưng cùng thực hiện sai yêu cầu nghiệp vụ. Cần người có trách nhiệm xác nhận contract và các ví dụ chuẩn.

## 21. Quy trình xây dựng bộ kiểm thử tham chiếu

1. Viết hợp đồng đầu vào, đầu ra và semantics.
2. Xác định snapshot/version, tham số, clock và timezone.
3. Chọn implementation production cần kiểm tra.
4. Viết reference độc lập bằng thuật toán đơn giản.
5. Kiểm thử reference bằng ví dụ tính tay và boundary cases.
6. Tạo fixture bao phủ điều kiện đúng, sai, NULL và tổ hợp.
7. Chạy cả hai trên cùng input bất biến.
8. Chuẩn hóa kết quả chỉ ở những điểm hợp đồng cho phép.
9. So sánh sequence, set, multiset hoặc map đúng loại.
10. Thêm generator và property-based tests.
11. Thêm metamorphic relations xuất phát từ đặc tả.
12. Lưu seed/input đã shrink khi có lỗi.
13. Thêm regression test cho mỗi khác biệt đã sửa.
14. Bổ sung integration, concurrency, recovery và performance tests khi cần.

### Mẫu test harness

~~~java
void assertEquivalent(InputSnapshot snapshot,
                      Parameters parameters) {
    Result expected =
        referenceCalculator.calculate(snapshot, parameters);

    Result actual =
        productionEngine.execute(snapshot, parameters);

    NormalizedResult normalizedExpected =
        normalizer.normalize(expected);

    NormalizedResult normalizedActual =
        normalizer.normalize(actual);

    assertEquals(
        normalizedExpected,
        normalizedActual,
        () -> describeDifference(
            snapshot,
            parameters,
            normalizedExpected,
            normalizedActual));
}
~~~

Đây là pseudocode minh họa. Trong hệ thống thật, snapshot cần bất biến hoặc có version; normalizer phải giữ duplicate và các thuộc tính có ý nghĩa; phần mô tả khác biệt nên tránh in dữ liệu nhạy cảm.

## 22. Checklist review

Trước khi tin vào bộ kiểm thử so sánh, hãy kiểm tra:

- Đặc tả nghiệp vụ có định nghĩa rõ input, output và semantics không?
- Reference có độc lập với implementation production không?
- Reference có đủ đơn giản để review không?
- Cả hai dùng cùng snapshot, tham số, clock và timezone không?
- Null, missing, enum và trạng thái pending đã rõ chưa?
- Cấu trúc kết quả được so sánh đúng kiểu sequence/set/multiset/map chưa?
- Duplicate có bị chuẩn hóa mất không?
- Precision, rounding và timestamp có cùng hợp đồng không?
- Fixture có boundary, empty input và tổ hợp điều kiện không?
- Có property-based tests và seed tái hiện không?
- Có metamorphic relations được suy ra từ đặc tả không?
- Reference đã được kiểm thử độc lập chưa?
- Có nguy cơ common-mode failure không?
- Diagnostics có giúp tìm input và phần tử khác biệt không?
- Có integration tests cho transaction, concurrency, recovery và side effects không?
- Có regression test sau mỗi lỗi được sửa không?

## Kết luận

So sánh với cách tính tham chiếu đơn giản trên cùng đầu vào là một cách kiểm thử hiệu quả cho chương trình khai báo. Implementation thật có thể dùng SQL optimizer, Java Stream, DSL engine, constraint solver hoặc runtime phân tán; reference có thể chỉ là vòng lặp, interpreter nhỏ hay brute-force enumerator. Để kết quả so sánh có ý nghĩa, hai bên phải dùng cùng snapshot, tham số và hợp đồng semantics; chuẩn hóa đúng những khác biệt không quan trọng nhưng vẫn giữ duplicate, thứ tự và precision khi chúng thuộc yêu cầu. Kết hợp ví dụ tính tay, boundary cases, property-based testing, metamorphic testing và differential testing giúp phát hiện lỗi sâu hơn so với chỉ kiểm tra một số output cố định. Reference không thay thế integration, concurrency, recovery hay performance tests, và bản thân nó cũng phải được kiểm chứng độc lập. Khi xây dựng đúng cách, nó trở thành một oracle dễ hiểu để đánh giá engine có thực hiện đúng đặc tả hay không.
