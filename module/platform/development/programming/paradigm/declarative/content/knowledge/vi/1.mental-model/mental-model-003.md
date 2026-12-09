# Ví dụ đối chiếu cùng một yêu cầu bằng mệnh lệnh và khai báo

Lập trình mệnh lệnh và lập trình khai báo có thể giải quyết cùng một bài toán, nhưng chúng đặt trọng tâm vào hai câu hỏi khác nhau. Cách mệnh lệnh mô tả các bước chương trình phải thực hiện và trạng thái cần thay đổi. Cách khai báo mô tả điều kiện mà kết quả phải thỏa mãn, rồi giao cho thư viện hoặc engine chọn cách thực thi phù hợp.

Để nhìn rõ khác biệt, ta giữ nguyên dữ liệu và yêu cầu nghiệp vụ trong các ví dụ dưới đây. Chỉ cách diễn đạt thay đổi.

## 1. Chốt một yêu cầu duy nhất

Một hệ thống bán hàng cần tạo danh sách tóm tắt gồm tối đa năm đơn hàng thỏa mãn tất cả điều kiện sau:

1. Đơn hàng đã thanh toán.
2. Tổng tiền từ 1.000.000 đồng trở lên.
3. Đơn hàng mới được xếp trước, dựa trên thời điểm tạo giảm dần.
4. Nếu hai đơn có cùng thời điểm tạo, mã đơn lớn hơn được xếp trước để kết quả có thứ tự xác định.
5. Kết quả chỉ chứa mã đơn và tổng tiền.

Có thể biểu diễn dữ liệu bằng các kiểu Java sau. Giả sử `total` và `createdAt` luôn có giá trị; nếu hệ thống cho phép chúng rỗng, quy tắc xử lý giá trị rỗng phải được bổ sung rõ ràng.

```java
enum OrderStatus {
    PAID, PENDING, CANCELLED
}

record Order(
    String id,
    OrderStatus status,
    BigDecimal total,
    Instant createdAt
) {}

record OrderSummary(String id, BigDecimal total) {}
```

Điều quan trọng là năm điều kiện trên định nghĩa kết quả đúng. Chúng chưa quy định phải duyệt danh sách bằng vòng lặp, phải tạo danh sách trung gian hay phải dùng chỉ mục cơ sở dữ liệu.

## 2. Diễn đạt theo kiểu mệnh lệnh

Với cách mệnh lệnh, người viết chỉ rõ chương trình phải làm gì trước, làm gì sau và lưu dữ liệu trung gian ở đâu:

```java
BigDecimal minTotal = new BigDecimal("1000000");

// Bước 1: duyệt và giữ lại các đơn thỏa điều kiện.
List<Order> eligible = new ArrayList<>();
for (Order order : orders) {
    if (order.status() == OrderStatus.PAID
            && order.total().compareTo(minTotal) >= 0) {
        eligible.add(order);
    }
}

// Bước 2: sắp xếp đơn mới trước; nếu trùng thời điểm thì so mã đơn.
eligible.sort(
    Comparator.comparing(Order::createdAt)
        .reversed()
        .thenComparing(Order::id, Comparator.reverseOrder())
);

// Bước 3: lấy tối đa năm đơn và chuyển thành dữ liệu tóm tắt.
List<OrderSummary> result = new ArrayList<>();
for (int i = 0; i < Math.min(5, eligible.size()); i++) {
    Order order = eligible.get(i);
    result.add(new OrderSummary(order.id(), order.total()));
}
```

Đoạn mã cho thấy rõ quy trình: tạo danh sách nhận, duyệt từng phần tử, kiểm tra điều kiện, sắp xếp danh sách, duyệt một phần danh sách rồi tạo kết quả. Người đọc có thể lần theo từng lệnh và quan sát trạng thái thay đổi sau mỗi bước.

Cách viết này hữu ích khi từng bước cần điều khiển chi tiết, chẳng hạn phải ghi log cho mỗi đơn bị loại, cập nhật bộ đếm, xử lý lỗi riêng hoặc dừng ngay khi gặp một điều kiện đặc biệt. Đổi lại, người viết chịu trách nhiệm giữ cho các bước ghép lại đúng với yêu cầu ban đầu. Nếu bỏ sót bước sắp xếp hoặc lấy năm phần tử trước khi sắp xếp, kết quả sẽ sai dù từng đoạn mã riêng lẻ vẫn hợp lệ.

## 3. Diễn đạt bằng pipeline khai báo trong Java Stream

Vẫn dùng Java và cùng dữ liệu đó, ta có thể mô tả trực tiếp các điều kiện của kết quả:

```java
BigDecimal minTotal = new BigDecimal("1000000");

List<OrderSummary> result = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .filter(order -> order.total().compareTo(minTotal) >= 0)
    .sorted(
        Comparator.comparing(Order::createdAt)
            .reversed()
            .thenComparing(Order::id, Comparator.reverseOrder())
    )
    .limit(5)
    .map(order -> new OrderSummary(order.id(), order.total()))
    .toList();
```

Pipeline nói rõ một phần tử được giữ lại khi thỏa hai điều kiện lọc, kết quả được sắp xếp theo hai khóa, chỉ tối đa năm phần tử được chọn và mỗi phần tử được chuyển thành `OrderSummary`. Người đọc tập trung vào quy tắc biến đổi dữ liệu thay vì cách quản lý danh sách nhận và chỉ số vòng lặp.

Java Stream là một ví dụ về phong cách khai báo, nhưng không có nghĩa mọi chi tiết thực thi đều biến mất. Thứ tự các phép toán trong pipeline vẫn có ý nghĩa:

- `filter` phải giữ đúng các điều kiện nghiệp vụ.
- `sorted` phải đứng trước `limit`, vì yêu cầu là lấy năm đơn mới nhất trong toàn bộ tập đơn hợp lệ.
- `map` chỉ chuyển đổi những phần tử đã được chọn; nó không thay đổi điều kiện chọn.
- `toList()` là thao tác kết thúc pipeline và kích hoạt việc xử lý. Các phép toán trung gian như `filter`, `sorted` và `map` được ghép thành pipeline trước khi có kết quả cuối cùng.

Ví dụ, đổi thành `.limit(5).sorted(...)` sẽ tạo ra ý nghĩa khác: lấy năm đơn đầu tiên theo thứ tự gặp trong nguồn rồi mới sắp xếp năm đơn đó. Nó không còn bảo đảm lấy năm đơn mới nhất trong toàn bộ dữ liệu.

## 4. Diễn đạt cùng yêu cầu bằng SQL

Nếu dữ liệu nằm trong cơ sở dữ liệu quan hệ, SQL cho phép nêu điều kiện và hình dạng kết quả trực tiếp:

```sql
SELECT order_id, total
FROM orders
WHERE status = 'PAID'
  AND total >= 1000000
ORDER BY created_at DESC, order_id DESC
LIMIT 5;
```

`WHERE` mô tả tập đơn hợp lệ, `ORDER BY` quy định thứ tự, `LIMIT` giới hạn số dòng và `SELECT` xác định các cột cần trả về. Cú pháp giới hạn dòng có thể khác theo hệ quản trị cơ sở dữ liệu; một số hệ thống dùng `FETCH FIRST 5 ROWS ONLY` thay cho `LIMIT 5`.

Một bảng quan hệ không có thứ tự dòng mặc định. Vì vậy, nếu kết quả cần thứ tự ổn định, truy vấn phải có `ORDER BY`. Khóa phụ `order_id DESC` xử lý trường hợp nhiều đơn có cùng `created_at`; nếu bỏ khóa này, thứ tự giữa các đơn đồng thời có thể thay đổi giữa các lần chạy.

SQL cho thấy rõ đặc trưng khai báo: câu truy vấn nói dữ liệu nào cần được trả về và theo quy tắc nào. Nó không yêu cầu người viết chỉ định phải quét bảng từ đầu đến cuối, dùng chỉ mục nào, tạo bảng tạm ra sao hoặc sắp xếp bằng thuật toán cụ thể.

## 5. Điều gì giống nhau và điều gì khác nhau?

Cả ba đoạn mã cùng biểu đạt một hợp đồng kết quả. Khác biệt nằm ở mức độ chi tiết mà người viết phải mô tả và phần việc được giao cho môi trường thực thi.

| Khía cạnh | Mệnh lệnh | Java Stream và SQL |
|---|---|---|
| Trọng tâm | Chuỗi thao tác và trạng thái trung gian | Điều kiện, thứ tự và hình dạng kết quả |
| Cách chọn dữ liệu | Viết vòng lặp và nhánh điều kiện | Dùng `filter` hoặc `WHERE` |
| Cách sắp xếp | Gọi thao tác sắp xếp trên danh sách | Khai báo `sorted` hoặc `ORDER BY` |
| Giới hạn kết quả | Tính chỉ số và dừng vòng lặp | Dùng `limit` hoặc `LIMIT` |
| Trách nhiệm thực thi | Người viết mô tả nhiều bước cụ thể | Runtime hoặc database thực hiện các quy tắc đã khai báo |

Khai báo không có nghĩa là chương trình không thực hiện thuật toán. Vẫn có một engine hoặc thư viện đọc mô tả, chọn chiến lược thực thi và tạo kết quả. Điểm khác biệt là người viết không nhất thiết phải quyết định toàn bộ chi tiết đó trong mã nguồn.

## 6. Engine thực thi và tối ưu ở đâu?

Với Java Stream, thư viện Stream điều phối pipeline trên nguồn dữ liệu. Các phép toán trung gian thường được thực hiện khi có thao tác kết thúc. Tuy vậy, không phải mọi phép toán đều có thể xử lý từng phần tử độc lập: `filter` và `map` có thể xử lý từng phần tử, trong khi `sorted` cần xét tập dữ liệu để xác định thứ tự toàn cục. Vì thế, đặt `limit(5)` sau `sorted` vẫn có thể cần xử lý nhiều hoặc toàn bộ phần tử đầu vào.

Với SQL, hệ quản trị cơ sở dữ liệu phân tích truy vấn và xây dựng kế hoạch thực thi. Tùy cấu trúc bảng, chỉ mục, thống kê và dữ liệu thực tế, engine có thể chọn quét bảng, quét chỉ mục, lọc trước, sắp xếp hoặc kết hợp các chiến lược khác. Nếu có chỉ mục phù hợp với điều kiện và thứ tự truy vấn, engine có thể tránh một phần công việc quét hoặc sắp xếp.

Đây là lợi ích quan trọng của cách khai báo: engine có cơ hội chọn cách thực hiện phù hợp với môi trường. Tuy nhiên, khai báo không tự động đồng nghĩa với nhanh hơn. Một truy vấn thiếu chỉ mục phù hợp vẫn có thể quét lượng dữ liệu lớn; một pipeline Stream có thể tạo chi phí sắp xếp và cấp phát đáng kể. Muốn kết luận về hiệu năng, cần xem kế hoạch thực thi và đo trên dữ liệu đại diện.

Có thể hình dung mối quan hệ giữa yêu cầu và thực thi như sau:

```text
Yêu cầu nghiệp vụ
       |
       v
Điều kiện lọc + thứ tự + giới hạn + cấu trúc kết quả
       |
       v
Thư viện hoặc query planner đọc mô tả
       |
       v
Chọn kế hoạch thực thi phù hợp
       |
       v
Tạo kết quả thỏa mãn yêu cầu
```

Ở SQL, query planner là thành phần cụ thể trong database. Ở Java Stream, thư viện Stream điều phối các thao tác theo hợp đồng của API. Những môi trường logic, constraint, DSL hoặc desired state cũng đi theo ý tưởng rộng hơn này: người dùng nêu quan hệ, ràng buộc hoặc trạng thái mong muốn, còn engine hay controller diễn giải chúng để tìm lời giải hoặc đưa hệ thống về trạng thái đích. Cơ chế thực thi của từng loại công cụ khác nhau, nên không nên xem chúng là cùng một API.

## 7. Các hình thức khai báo khác cùng chung ý tưởng

SQL và Java Stream biểu đạt phép truy vấn hoặc biến đổi dữ liệu. Lập trình logic và constraint thường biểu đạt quan hệ, vị từ hoặc điều kiện mà một lời giải phải thỏa mãn. Chẳng hạn, có thể mô tả phần điều kiện của bài toán đơn hàng bằng ký hiệu khái niệm sau:

```text
eligible(order) khi:
    paid(order)
    AND total(order) >= 1.000.000
```

Đây là ký hiệu minh họa, không phải cú pháp của một ngôn ngữ cụ thể. Engine logic có thể tìm các đơn thỏa vị từ `eligible`. Tuy nhiên, hai điều kiện trên chưa diễn đạt thứ tự mới nhất hoặc giới hạn năm đơn. Muốn có đúng kết quả của bài toán, mô hình phải bổ sung quan hệ thứ tự hoặc hạng (`rank`) dựa trên `createdAt` và `id`, rồi xác định các phần tử có hạng từ một đến năm. Constraint solver cũng có thể tìm nghiệm thỏa ràng buộc hoặc tối ưu một mục tiêu, nhưng thứ tự và mục tiêu tối ưu phải được nêu trong mô hình.

Một DSL (ngôn ngữ chuyên biệt cho miền bài toán) có thể cung cấp cú pháp gần với nghiệp vụ hơn. Ví dụ giả định sau mô tả cùng yêu cầu đơn hàng:

```text
orders
  .where(status == PAID AND total >= 1_000_000)
  .orderBy(createdAt DESC, id DESC)
  .take(5)
  .select(id, total)
```

Đây là pseudocode để minh họa ý định; API và cú pháp thật phụ thuộc DSL được sử dụng. Bản thân việc một công cụ là DSL không quyết định nó thuộc phong cách khai báo: cần xem người dùng mô tả kết quả hay ra lệnh cho từng bước.

Cấu hình desired state diễn đạt một dạng yêu cầu khác: trạng thái mà hệ thống cần đạt tới. Ví dụ, cấu hình triển khai có thể khai báo `replicas: 3`. Controller đọc trạng thái mong muốn, so sánh với số instance đang chạy rồi tạo hoặc dừng instance để đưa hệ thống về ba bản sao. Cách mệnh lệnh tương ứng có thể gọi thao tác khởi động ba instance, nhưng cách đó chưa tự mô tả điều gì phải xảy ra khi một instance bị lỗi sau đó. Controller liên tục đối soát trạng thái thực tế với cấu hình đích và điều chỉnh khi cần.

| Hình thức | Ý định được mô tả | Vai trò của engine |
|---|---|---|
| SQL | Tập dòng, điều kiện, thứ tự và cột cần trả về | Lập kế hoạch truy vấn và đọc dữ liệu |
| Java Stream | Chuỗi phép lọc, sắp xếp và biến đổi trên nguồn dữ liệu | Điều phối pipeline theo hợp đồng Stream |
| Logic/constraint | Quan hệ và điều kiện mà lời giải phải thỏa mãn | Tìm nghiệm hoặc tối ưu theo mô hình |
| DSL | Quy tắc theo ngôn ngữ của một miền cụ thể | Diễn giải cú pháp theo ngữ nghĩa của DSL |
| Desired state | Trạng thái đích của hệ thống | Controller quan sát và điều chỉnh trạng thái thực tế |

Các hình thức này chia sẻ ý tưởng mô tả ý định, nhưng engine và vòng đời thực thi khác nhau. SQL thường trả kết quả của một truy vấn; solver tìm nghiệm; controller có thể liên tục đối chiếu và điều chỉnh hệ thống. Vì vậy, cần hiểu hợp đồng của từng công cụ trước khi suy ra cách nó thực thi.

## 8. Kiểm tra hai cách viết có thật sự tương đương

So sánh phong cách chỉ có ý nghĩa khi hai chương trình giữ nguyên ngữ nghĩa. Với ví dụ này, có thể lập bộ kiểm thử dùng chung cho cả phiên bản mệnh lệnh và phiên bản khai báo:

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Đơn đã thanh toán, tổng tiền đúng 1.000.000 đồng | Được giữ lại vì ngưỡng là lớn hơn hoặc bằng |
| Đơn có tổng tiền thấp hơn ngưỡng một đơn vị | Bị loại |
| Đơn chưa thanh toán nhưng tổng tiền cao | Bị loại |
| Không có đơn nào thỏa điều kiện | Trả về danh sách rỗng |
| Có ít hơn năm đơn hợp lệ | Trả về tất cả đơn hợp lệ |
| Có hơn năm đơn hợp lệ | Chỉ trả về năm đơn đứng đầu theo thứ tự đã quy định |
| Nhiều đơn cùng thời điểm tạo | Mã đơn giảm dần quyết định thứ tự giữa chúng |

Một cách kiểm tra trực tiếp là tạo cùng một tập dữ liệu đầu vào, chạy cả hai cách cài đặt và so sánh danh sách kết quả theo đúng thứ tự. Nếu hai kết quả khác nhau, hãy kiểm tra trước các ranh giới như `>=` so với `>`, vị trí của `limit`, khóa phụ khi sắp xếp và cách xử lý giá trị rỗng.

Các giả định về dữ liệu cũng cần thống nhất. Java có thể ném lỗi nếu gọi `compareTo` trên `total` rỗng, trong khi SQL thường không xem phép so sánh với `NULL` là đúng. Nếu dữ liệu có thể thiếu, hãy định nghĩa rõ có loại bỏ bản ghi đó hay áp dụng một giá trị thay thế; đồng thời thể hiện cùng quy tắc trong cả hai cách viết.

## 9. Đừng để tác dụng phụ làm mờ ý định

Các biểu thức trong `filter` và `map` nên tập trung vào kiểm tra hoặc chuyển đổi dữ liệu. Nếu chúng ghi log, cập nhật biến dùng chung hoặc gọi dịch vụ bên ngoài, hành vi của pipeline sẽ khó suy luận hơn, đặc biệt khi thay đổi cách thực thi hoặc dùng xử lý song song.

Ví dụ, một `filter` vừa kiểm tra trạng thái vừa ghi dữ liệu vào hệ thống audit đã trộn hai trách nhiệm. Nên tách việc chọn dữ liệu khỏi hành động ghi audit, hoặc thiết kế một bước xử lý có chủ đích và kiểm thử riêng tác dụng phụ đó. Cách khai báo giúp nêu ý định rõ hơn, nhưng không tự loại bỏ tác dụng phụ nằm trong hàm được gọi.

Tương tự, câu SQL có thể gọi hàm do người dùng định nghĩa hoặc kích hoạt cơ chế khác tùy hệ quản trị. Khi truy vấn có những hành vi như vậy, cần hiểu rõ hợp đồng của chúng thay vì chỉ nhìn vào hình thức khai báo của câu lệnh.

## 10. Chọn cách diễn đạt theo bản chất công việc

Ưu tiên cách khai báo khi công việc chủ yếu là mô tả tập dữ liệu cần chọn, các ràng buộc phải thỏa mãn, phép biến đổi hoặc trạng thái đích. SQL, Java Stream và các DSL thường làm tốt việc này vì quy tắc nghiệp vụ hiện rõ trong mã.

Ưu tiên cách mệnh lệnh khi quy trình cần điều khiển từng bước, có nhiều nhánh phụ thuộc trạng thái trước đó, cần dừng sớm, quản lý tài nguyên hoặc phối hợp các tác dụng phụ theo thứ tự cụ thể.

Hai cách có thể kết hợp trong cùng một chương trình. Một đoạn mã mệnh lệnh có thể điều phối giao dịch, gọi dịch vụ và xử lý lỗi; bên trong nó, truy vấn SQL hoặc pipeline Stream vẫn khai báo cách chọn và biến đổi dữ liệu. Điều cần giữ nhất quán là ranh giới trách nhiệm: quy tắc kết quả phải rõ ràng, còn các tác dụng phụ và bước điều phối phải có chủ đích.

Khi đọc một đoạn mã, hãy thử hỏi: “Đoạn này đang mô tả kết quả cần có, hay đang chỉ dẫn từng thao tác để tạo ra kết quả?” Câu trả lời giúp nhận ra phong cách chủ đạo, hiểu phần việc engine đảm nhận và chọn cách kiểm thử phù hợp.
