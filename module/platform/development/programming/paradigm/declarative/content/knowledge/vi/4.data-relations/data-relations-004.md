# Chọn hàng, chiếu cột và biến đổi giá trị

Trong **Declarative Programming (lập trình khai báo)**, dữ liệu thường được xử lý bằng cách mô tả tập phần tử cần giữ lại, những thuộc tính cần quan sát và giá trị mới cần tính. Ba thao tác nền tảng là **chọn hàng (selection)**, **chiếu cột (projection)** và **biến đổi giá trị (transformation)**. Chúng xuất hiện trong đại số quan hệ, SQL, Java Stream, ngôn ngữ logic, DSL truy vấn và cả các cấu hình điều khiển tài nguyên.

Hãy hình dung một bảng `orders` có nhiều cột: mã đơn, khách hàng, trạng thái, ngày tạo, số lượng, đơn giá và mức giảm giá. Nếu chỉ quan tâm đến đơn đã thanh toán trong năm nay, ta chọn những hàng thỏa điều kiện. Nếu báo cáo chỉ cần mã khách hàng và số tiền, ta chiếu ra những cột đó. Nếu số tiền chưa có sẵn mà phải tính từ số lượng, đơn giá và mức giảm giá, ta biến đổi các giá trị để tạo thuộc tính mới.

```mermaid
flowchart LR
    A[Quan hệ / tập bản ghi đầu vào] --> B[Chọn hàng<br/>Selection: giữ dòng thỏa điều kiện]
    B --> C[Chiếu cột<br/>Projection: giữ thuộc tính cần dùng]
    C --> D[Biến đổi giá trị<br/>Transformation: tính thuộc tính mới]
    D --> E[Kết quả cho bước tiếp theo]
```

Ba thao tác này trả lời ba câu hỏi khác nhau: **giữ bản ghi nào, giữ thông tin nào và tính thông tin đó ra sao**. Tách chúng rõ ràng giúp đặc tả dễ đọc, dễ kiểm thử và tạo cơ hội cho engine tối ưu việc đọc dữ liệu.

## 1. Chọn hàng: giữ những bản ghi thỏa điều kiện

**Chọn hàng (selection)** lọc một tập bản ghi theo một điều kiện logic. Trong đại số quan hệ, phép chọn thường được ký hiệu là `σ` (sigma). Nếu `R` là quan hệ và `p` là điều kiện, ta viết:

\[
\sigma_{p}(R) = \{r \in R \mid p(r) = true\}
\]

Kết quả chứa các hàng của `R` thỏa điều kiện `p`. Phép chọn không có mục tiêu loại bớt cột; nó quyết định hàng nào được giữ lại.

Ví dụ, với quan hệ `Orders`, ta chỉ giữ đơn đã thanh toán:

\[
\sigma_{status = 'PAID'}(Orders)
\]

Điều kiện chọn có thể kết hợp nhiều biểu thức:

\[
\sigma_{status = 'PAID' \land totalAmount > 1000000}(Orders)
\]

Trong SQL, phép chọn thường được biểu diễn bằng `WHERE`:

```sql
SELECT *
FROM orders
WHERE status = 'PAID'
  AND total_amount > 1000000;
```

Các điều kiện thường gặp gồm so sánh (`=`, `>`, `<=`), khoảng giá trị (`BETWEEN`), tập giá trị (`IN`), mẫu chuỗi (`LIKE`), kiểm tra rỗng (`IS NULL`) và kết hợp logic (`AND`, `OR`, `NOT`). Điều kiện càng rõ ràng thì càng dễ đánh giá dữ liệu nào được giữ lại.

### Chọn hàng khác với lọc nhóm

`WHERE` lọc từng hàng trước khi nhóm và tổng hợp. `HAVING` lọc các nhóm sau khi `GROUP BY` đã hình thành nhóm. Hai câu lệnh có thể cùng xuất hiện nhưng giải quyết hai mức dữ liệu khác nhau:

```sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'                 -- Chọn từng đơn hàng
GROUP BY customer_id
HAVING SUM(total_amount) > 5000000;   -- Chọn nhóm khách hàng
```

Nếu đưa điều kiện tổng doanh thu vào `WHERE`, truy vấn sẽ sai vì tổng theo khách hàng chưa được tính ở thời điểm lọc hàng. Cần xác định điều kiện áp dụng lên bản ghi riêng lẻ hay lên kết quả tổng hợp.

## 2. Chiếu cột: chỉ giữ những thuộc tính cần thiết

**Chiếu cột (projection)** lấy một tập thuộc tính từ mỗi hàng. Trong đại số quan hệ, phép chiếu thường được ký hiệu là `π` (pi):

\[
\pi_{customerId, status}(Orders)
\]

Phép chiếu trên chỉ giữ hai thuộc tính `customerId` và `status`. Nó không yêu cầu giữ các trường khác như địa chỉ giao hàng, ghi chú hay thông tin thanh toán nếu chúng không cần cho kết quả.

Trong SQL, danh sách biểu thức sau `SELECT` xác định các cột được trả về:

```sql
SELECT customer_id, status
FROM orders;
```

Chiếu cột có ích vì:

- Giảm lượng dữ liệu cần truyền giữa các thành phần.
- Giảm bộ nhớ khi tạo đối tượng hoặc bảng kết quả.
- Giúp người đọc thấy rõ phần thông tin mà bước xử lý tiếp theo phụ thuộc vào.
- Có thể cho phép engine dùng chỉ mục bao phủ (covering index) hoặc tránh đọc các cột lớn không cần thiết.
- Hạn chế vô tình đưa dữ liệu nhạy cảm vào log, báo cáo hoặc tầng ứng dụng.

### Chiếu cột không đồng nghĩa với loại dòng trùng trong SQL

Trong đại số quan hệ cổ điển, quan hệ là tập hợp nên kết quả phép chiếu không chứa các bộ trùng nhau. SQL thường dùng ngữ nghĩa đa tập (bag/multiset): `SELECT` mặc định vẫn giữ các dòng trùng. Muốn loại trùng, phải ghi rõ `DISTINCT`:

```sql
SELECT status
FROM orders;

SELECT DISTINCT status
FROM orders;
```

Hai truy vấn trên có thể trả số dòng khác nhau. `DISTINCT` có thể cần thêm chi phí sắp xếp hoặc băm để nhận diện giá trị trùng. Không nên thêm `DISTINCT` chỉ để “làm sạch” kết quả nếu yêu cầu nghiệp vụ không cần loại trùng.

Chiếu cột cũng không cam kết thứ tự dòng. Nếu cần sắp xếp, hãy mô tả bằng `ORDER BY`:

```sql
SELECT customer_id, total_amount
FROM orders
ORDER BY total_amount DESC, customer_id ASC;
```

## 3. Biến đổi giá trị: tạo thuộc tính từ dữ liệu hiện có

**Biến đổi giá trị (transformation)** áp dụng một biểu thức hoặc hàm lên dữ liệu để tạo giá trị mới. Biến đổi có thể đổi kiểu, chuẩn hóa định dạng, tính toán, kết hợp nhiều trường hoặc tạo nhãn phân loại.

Ví dụ, số tiền sau giảm giá có thể được tính từ số lượng, đơn giá và tỷ lệ giảm:

\[
netAmount = quantity \times unitPrice \times (1 - discountRate)
\]

Trong SQL, biểu thức có thể được đặt trong danh sách `SELECT` và đặt bí danh bằng `AS`:

```sql
SELECT
    order_id,
    customer_id,
    ROUND(quantity * unit_price * (1 - discount_rate), 2) AS net_amount
FROM orders
WHERE status = 'PAID';
```

Kết quả có ba cột được yêu cầu; `net_amount` là giá trị tính toán từ các cột đầu vào. Cột mới không nhất thiết phải tồn tại vật lý trong bảng.

Các kiểu biến đổi thường gặp:

- **Số học:** cộng, trừ, nhân, chia, làm tròn, tính thuế hoặc quy đổi đơn vị.
- **Chuỗi:** chuẩn hóa chữ hoa/thường, cắt khoảng trắng, nối chuỗi, trích xuất một phần.
- **Thời gian:** chuyển múi giờ, lấy ngày/tháng, tính khoảng thời gian hoặc phân nhóm theo kỳ.
- **Kiểu dữ liệu:** chuyển chuỗi thành số, chuyển số sang kiểu có độ chính xác phù hợp.
- **Phân loại:** ánh xạ giá trị thành nhãn như `LOW`, `MEDIUM`, `HIGH` theo các ngưỡng.
- **Kết hợp trường:** tạo tên đầy đủ từ họ và tên, hoặc tạo khóa tổng hợp từ nhiều thuộc tính.

Biến đổi cần nêu rõ cách xử lý giá trị thiếu, sai kiểu, tràn số, độ chính xác và quy tắc làm tròn. Ví dụ, nếu `discount_rate` có thể là `NULL`, phép nhân có thể tạo `NULL`; nếu `unit_price` là số thực dấu phẩy động, kết quả tiền tệ có thể có sai số biểu diễn. Với dữ liệu tài chính, nên chọn kiểu số thập phân phù hợp và quy định rõ thời điểm làm tròn.

### Biến đổi có thể tạo lỗi hoặc tác dụng phụ

Biểu thức chia cho 0, chuyển chuỗi sai định dạng hoặc truy cập trường không hợp lệ có thể làm phép tính lỗi. Hàm gọi dịch vụ bên ngoài, ghi log hoặc cập nhật trạng thái còn tạo tác dụng phụ. Khi muốn engine tối ưu hoặc chạy song song, các hàm thuần (pure functions) thường dễ xử lý hơn vì cùng đầu vào cho cùng đầu ra và không thay đổi trạng thái bên ngoài.

## 4. Kết hợp chọn hàng, chiếu cột và biến đổi

Một yêu cầu thực tế thường kết hợp cả ba thao tác. Ví dụ: “Lấy các đơn đã thanh toán trong năm 2026, chỉ trả mã khách hàng và số tiền sau giảm giá, sắp xếp theo số tiền giảm dần.”

```sql
SELECT
    customer_id,
    ROUND(quantity * unit_price * (1 - discount_rate), 2) AS net_amount
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01'
  AND created_at < DATE '2027-01-01'
ORDER BY net_amount DESC, customer_id ASC;
```

Ta có thể phân tích truy vấn như sau:

| Thành phần | Vai trò trong truy vấn |
|---|---|
| `FROM orders` | Chỉ ra quan hệ nguồn |
| `WHERE ...` | Chọn các hàng thỏa trạng thái và khoảng thời gian |
| `SELECT customer_id, ...` | Chiếu ra mã khách hàng và biểu thức cần trả về |
| `ROUND(...) AS net_amount` | Biến đổi các cột đầu vào thành giá trị mới |
| `ORDER BY ...` | Quy định thứ tự quan sát của kết quả |

Về mặt tư duy, ta có thể mô tả luồng xử lý là chọn hàng phù hợp, giữ các thuộc tính cần thiết, tính giá trị mới và sắp xếp đầu ra. Thứ tự viết các mệnh đề SQL không phải lúc nào cũng là thứ tự engine thực hiện vật lý. Optimizer có thể thay đổi kế hoạch nếu vẫn giữ nguyên ngữ nghĩa.

## 5. Đại số quan hệ và các phép biến đổi tương đương

Đại số quan hệ cung cấp một cách diễn đạt toán học cho nhiều thao tác trên dữ liệu. Ngoài selection (`σ`) và projection (`π`), còn có phép nối (`⋈`), hợp (`∪`), hiệu (`−`), tích Descartes (`×`) và đổi tên thuộc tính (`ρ`). Một truy vấn có thể được biểu diễn thành cây toán tử, từ đó engine tìm cách biến đổi cây để giảm chi phí.

Ví dụ, nếu chỉ cần tên khách hàng từ những đơn đã thanh toán:

\[
\pi_{customerName}(Customers \bowtie_{Customers.id = Orders.customerId}
  \sigma_{status = 'PAID'}(Orders))
\]

Biểu thức này lọc đơn hàng đã thanh toán, nối với khách hàng theo khóa, rồi chỉ giữ tên khách hàng. Trong hệ quản trị cơ sở dữ liệu, truy vấn tương ứng có thể được viết:

```sql
SELECT c.name
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id
WHERE o.status = 'PAID';
```

Optimizer có thể áp dụng các quy tắc tương đương để giảm lượng dữ liệu trung gian. Một số quy tắc thường gặp:

- **Đẩy phép chọn xuống dưới phép nối:** nếu điều kiện chỉ phụ thuộc vào một phía của phép nối và biến đổi bảo toàn ngữ nghĩa, lọc sớm có thể giảm số dòng phải nối.
- **Đẩy phép chiếu xuống gần nguồn:** chỉ đọc các cột cần cho kết quả, điều kiện lọc, khóa nối và các biểu thức tiếp theo.
- **Kết hợp các phép chọn:** `σ_p(σ_q(R))` có thể gộp thành `σ_(p AND q)(R)` khi biểu thức có cùng ngữ nghĩa.
- **Đổi thứ tự các phép chọn:** hai phép lọc độc lập có thể được đổi thứ tự nếu không có khác biệt về lỗi hoặc tác dụng phụ có thể quan sát.

Các phép biến đổi đại số là nền tảng của tối ưu hóa truy vấn, nhưng cần xét ngữ nghĩa thực tế của SQL, bao gồm `NULL`, dòng trùng, ép kiểu, collation và hàm không thuần.

## 6. Tối ưu hóa: predicate pushdown và projection pushdown

**Predicate pushdown** (đẩy điều kiện lọc xuống nguồn dữ liệu) là kỹ thuật đưa điều kiện chọn đến gần nơi dữ liệu được đọc nhất có thể. Nếu nguồn là cơ sở dữ liệu, engine có thể để cơ sở dữ liệu lọc trước khi gửi kết quả qua mạng. Nếu nguồn là file columnar hoặc hệ thống phân tán, bộ đọc có thể bỏ qua partition, row group hoặc block không thỏa điều kiện khi metadata cho phép.

**Projection pushdown** (đẩy phép chiếu xuống nguồn) là chỉ yêu cầu những cột cần thiết. Với định dạng lưu trữ theo cột, việc này có thể tránh đọc các cột không liên quan. Trong truy vấn phân tán, nó còn giảm lượng dữ liệu phải truyền giữa các node.

Ví dụ, truy vấn:

```sql
SELECT customer_id
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01';
```

chỉ cần `customer_id`, `status` và `created_at` để tạo kết quả. Engine không cần đọc `shipping_address`, `note` hoặc các cột khác nếu không có phụ thuộc ẩn nào yêu cầu chúng.

Hiệu quả của đẩy điều kiện còn phụ thuộc **độ chọn lọc (selectivity)**: tỷ lệ bản ghi được giữ lại sau lọc. Điều kiện giữ lại 1% dữ liệu thường giảm khối lượng xử lý nhiều hơn điều kiện giữ lại 95%, dù chi phí đánh giá điều kiện và cách lưu trữ cũng ảnh hưởng kết quả. Chỉ mục phù hợp có thể giúp lọc nhanh, nhưng không phải chỉ mục nào cũng có lợi; optimizer cân nhắc chi phí truy cập và số dòng dự kiến.

### Khi nào không thể đẩy lọc hoặc chiếu tùy ý?

- Điều kiện phụ thuộc vào giá trị được tính sau tổng hợp thì phải đặt ở mức phù hợp, chẳng hạn dùng `HAVING` thay vì `WHERE`.
- Hàm có tác dụng phụ, không xác định (nondeterministic) hoặc có thể phát sinh lỗi có thể khiến đổi thứ tự đánh giá làm thay đổi hành vi.
- Ép kiểu, collation hoặc quy tắc `NULL` có thể làm hai biểu thức trông tương tự nhưng không tương đương.
- Một cột có thể không xuất hiện ở kết quả cuối nhưng vẫn cần cho `WHERE`, `JOIN`, `GROUP BY`, `ORDER BY` hoặc biểu thức tính toán.
- Với nguồn dữ liệu bên ngoài, connector có thể chỉ hỗ trợ một phần phép toán; phần còn lại phải được thực hiện tại engine phía trên.

## 7. Cùng ý tưởng trong Java Stream

Java Stream biểu diễn các thao tác tương tự bằng `filter` và `map`:

```java
record Order(
    String customerId,
    String status,
    int quantity,
    BigDecimal unitPrice,
    BigDecimal discountRate
) {}

record RevenueLine(String customerId, BigDecimal netAmount) {}

List<RevenueLine> report = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .map(order -> {
        BigDecimal gross = order.unitPrice()
            .multiply(BigDecimal.valueOf(order.quantity()));
        BigDecimal net = gross.multiply(
            BigDecimal.ONE.subtract(order.discountRate())
        ).setScale(2, RoundingMode.HALF_UP);
        return new RevenueLine(order.customerId(), net);
    })
    .toList();
```

Trong ví dụ:

- `filter(...)` chọn những đơn có trạng thái `PAID`.
- `map(...)` biến mỗi đơn thành `RevenueLine`, chỉ mang theo mã khách hàng và số tiền sau giảm giá.
- `toList()` kích hoạt pipeline và vật chất hóa kết quả.

`map` có thể được xem là phép biến đổi và đồng thời tạo một dạng chiếu cấu trúc mới: object kết quả chỉ chứa thuộc tính cần dùng. Nếu cần sắp xếp theo số tiền, có thể thêm `sorted(Comparator.comparing(RevenueLine::netAmount).reversed())` trước `toList()`.

Khác với SQL, Java Stream không tự hiểu schema quan hệ hoặc tự đẩy điều kiện xuống cơ sở dữ liệu. Nếu `orders` được tải toàn bộ vào bộ nhớ trước, `filter` chỉ lọc trong collection đó. Nếu nguồn là một API hoặc query provider hỗ trợ dịch pipeline, cơ chế đẩy lọc/chiếu có thể tồn tại, nhưng phải dựa vào hợp đồng của thư viện cụ thể.

Hãy giữ hàm trong `map` và `filter` thuần khi có thể. Nếu `map` gọi mạng hoặc cập nhật trạng thái, việc chạy song song, dừng sớm hoặc thay đổi cách duyệt có thể làm tác dụng phụ khác với dự kiến.

## 8. Cùng ý tưởng trong logic và constraint

Trong lập trình logic, **chọn hàng** gần với việc truy vấn các fact thỏa điều kiện. Ví dụ, với các fact:

```prolog
order(o1, alice, paid, 1200000).
order(o2, bob, pending, 900000).
order(o3, alice, paid, 700000).
```

Ta có thể định nghĩa quan hệ các đơn đã thanh toán có giá trị trên một triệu:

```prolog
qualified_order(Id, Customer, Amount) :-
    order(Id, Customer, paid, Amount),
    Amount > 1000000.
```

Truy vấn `qualified_order(Id, Customer, Amount)` yêu cầu engine suy ra các bộ giá trị thỏa luật. Việc chỉ yêu cầu các biến `Customer` và `Amount` có nét tương tự chiếu cột, dù cách biểu diễn trong logic là chọn biến truy vấn và luật dẫn xuất.

Với constraint, điều kiện như `quantity > 0`, `price >= 0` hoặc `x + y = 10` thu hẹp miền giá trị hợp lệ. Bộ giải có thể lan truyền ràng buộc trước khi tìm nghiệm. Đây là cách diễn đạt điều kiện trên dữ liệu và biến, nhưng không phải lúc nào cũng tương đương với thao tác lọc một bảng quan hệ.

## 9. DSL và cấu hình desired state

Một DSL truy vấn thường cho phép mô tả selection, projection và transformation bằng API có kiểu:

```java
Query query = query("orders")
    .where(eq("status", "PAID"))
    .select("customer_id")
    .derive("net_amount", multiply("quantity", "unit_price"));
```

Các lời gọi `where`, `select` và `derive` có thể tạo AST hoặc query plan. Engine của DSL quyết định phần nào có thể đẩy xuống nguồn, phần nào phải tính sau khi dữ liệu được tải. Cần kiểm tra kiểu dữ liệu và quy tắc nullability của DSL, vì cú pháp tương tự SQL không đảm bảo ngữ nghĩa giống SQL.

Trong hệ thống desired state, khái niệm chọn có thể xuất hiện ở phạm vi tài nguyên. Ví dụ, một controller dùng label selector để xác định những Pod thuộc một nhóm, sau đó áp dụng chính sách hoặc trạng thái mong muốn cho nhóm đó. Các trường cấu hình có thể được biến đổi hoặc chuẩn hóa trước khi controller thực hiện. Tuy nhiên, thao tác chọn tài nguyên theo label không phải phép chiếu cột quan hệ; nó là cách xác định phạm vi đối tượng mà controller quản lý.

## 10. Giá trị NULL, kiểu dữ liệu và quy tắc biến đổi

Một đặc tả lọc hoặc biến đổi cần làm rõ các trường hợp dữ liệu không đầy đủ:

- Trong SQL, `NULL` biểu thị giá trị chưa biết hoặc không có; `column = NULL` không phải cách kiểm tra đúng, cần dùng `IS NULL` hoặc `IS NOT NULL`.
- Điều kiện `WHERE` chỉ giữ hàng có kết quả `TRUE`; `FALSE` và `UNKNOWN` đều bị loại.
- Các phép toán số học với `NULL` thường tạo `NULL`; có thể dùng `COALESCE` khi quy tắc nghiệp vụ cho phép thay thế giá trị thiếu.
- Phép ép kiểu có thể làm mất độ chính xác hoặc phát sinh lỗi nếu chuỗi không hợp lệ.
- So sánh chuỗi có thể phụ thuộc collation, phân biệt hoa thường và quy tắc dấu.
- Ngày giờ có thể phụ thuộc múi giờ và cách diễn giải thời điểm.

Ví dụ, nếu quy tắc nghiệp vụ xác nhận rằng mức giảm thiếu được hiểu là 0, có thể viết:

```sql
SELECT
    order_id,
    quantity * unit_price * (1 - COALESCE(discount_rate, 0)) AS net_amount
FROM orders;
```

Không nên tự động thay mọi `NULL` bằng 0. Giá trị thiếu có thể mang ý nghĩa khác với số 0; quy tắc thay thế phải đến từ nghiệp vụ và được kiểm thử.

## 11. Bảo toàn ngữ nghĩa và bảo vệ dữ liệu

Chọn hàng và chiếu cột là thao tác xử lý dữ liệu, nhưng không tự thay thế cơ chế phân quyền. Ví dụ, truy vấn `WHERE owner_id = current_user_id` có thể giới hạn kết quả theo người dùng, nhưng nếu người dùng có thể sửa truy vấn hoặc gọi một endpoint khác bỏ qua điều kiện đó, dữ liệu vẫn có thể bị lộ. Quyền truy cập cần được thực thi ở lớp đáng tin cậy như database row-level security, service authorization hoặc policy engine.

Chiếu cột giúp giảm dữ liệu truyền đi và hạn chế lộ thông tin không cần thiết, nhưng cần đảm bảo các trường nhạy cảm không xuất hiện trong log, lỗi, cache hoặc đối tượng trung gian. Tương tự, phép biến đổi ẩn danh hóa hoặc che dữ liệu cần được đánh giá theo khả năng khôi phục danh tính, không chỉ theo hình thức chuỗi đã bị thay đổi.

Mọi tối ưu hóa đều phải bảo toàn ngữ nghĩa. Một predicate pushdown đúng phải cho cùng tập hàng theo quy tắc của nguồn dữ liệu; projection pushdown phải giữ lại mọi cột còn cần cho điều kiện, phép nối và biểu thức; biến đổi giá trị phải giữ đúng kiểu, độ chính xác, quy tắc null và thứ tự thao tác có ý nghĩa.

## 12. Kiểm thử chọn, chiếu và biến đổi

Có thể kiểm tra một pipeline dữ liệu theo các lớp sau:

1. **Kiểm thử điều kiện chọn:** bao gồm hàng thỏa, không thỏa, đúng ngưỡng, `NULL`, giá trị sai định dạng và tập đầu vào rỗng.
2. **Kiểm thử tập cột:** xác nhận kết quả chỉ có các thuộc tính được yêu cầu, tên cột/alias đúng và không vô tình loại cột còn cần cho bước sau.
3. **Kiểm thử biến đổi:** dùng giá trị biết trước để kiểm tra công thức, kiểu dữ liệu, độ chính xác, làm tròn, múi giờ và trường hợp biên.
4. **Kiểm thử số lượng và dòng trùng:** xác định có cần giữ multiplicity hay loại trùng bằng `DISTINCT`/`distinct()`.
5. **Kiểm thử tương đương:** so sánh kết quả trước và sau khi đẩy điều kiện hoặc phép chiếu xuống nguồn trên dữ liệu có trường hợp biên.
6. **Kiểm thử tác dụng phụ:** xác nhận hàm biến đổi không ghi dữ liệu, gọi mạng hoặc thay đổi trạng thái ngoài dự kiến.
7. **Đo hiệu năng:** xem execution plan, lượng dữ liệu đọc/truyền, số dòng sau lọc, bộ nhớ và thời gian trên dữ liệu đại diện.

Với SQL, `EXPLAIN` hoặc công cụ tương đương giúp xem kế hoạch và xác nhận điều kiện có được đẩy xuống nguồn hay không. Với Java Stream, có thể dùng unit test để kiểm tra đầu ra và profiler để quan sát cấp phát, nhưng tránh viết test phụ thuộc vào số lần gọi nội bộ nếu API không cam kết số lần đó. Với hệ phân tán, cần đo lượng dữ liệu truyền giữa các node và xác nhận kết quả sau tối ưu vẫn đúng.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chọn hàng và chiếu cột là cùng một việc | Chọn hàng quyết định bản ghi nào được giữ; chiếu cột quyết định thuộc tính nào được giữ. |
| `SELECT` luôn loại dòng trùng | SQL giữ dòng trùng theo mặc định; cần `DISTINCT` để loại trùng. |
| Chỉ cần chiếu cột ở bước cuối | Chiếu sớm có thể giảm dữ liệu đọc và truyền, nhưng phải giữ các cột cần cho lọc, nối và biến đổi. |
| Có thể đẩy mọi điều kiện xuống nguồn | Chỉ đẩy khi nguồn hỗ trợ và phép biến đổi bảo toàn ngữ nghĩa, kiểu, NULL, lỗi và tác dụng phụ. |
| `WHERE` và `HAVING` thay thế cho nhau | `WHERE` lọc hàng; `HAVING` lọc nhóm sau tổng hợp. |
| `NULL` tương đương 0 hoặc chuỗi rỗng | `NULL` biểu thị giá trị thiếu/không biết và có quy tắc so sánh, tính toán riêng. |
| Lọc dữ liệu trong truy vấn là đủ để phân quyền | Phân quyền phải được thực thi ở lớp đáng tin cậy; điều kiện truy vấn chỉ là một phần của thiết kế bảo vệ dữ liệu. |

## 14. Câu hỏi tự kiểm tra

Giả sử bảng `orders` có các cột `order_id`, `customer_id`, `status`, `quantity`, `unit_price`, `discount_rate` và `created_at`. Hãy viết truy vấn để:

- Chỉ giữ các đơn đã thanh toán trong quý đầu năm 2026.
- Chỉ trả `customer_id` và số tiền sau giảm giá.
- Làm tròn số tiền đến hai chữ số thập phân.
- Sắp xếp theo số tiền giảm dần.

Sau đó tự giải thích:

- Điều kiện nào là phép chọn hàng? Danh sách cột nào là phép chiếu?
- Biểu thức nào là phép biến đổi giá trị?
- Nếu `discount_rate` là `NULL`, kết quả cần theo quy tắc nghiệp vụ nào?
- Engine có thể đẩy điều kiện và phép chiếu xuống nguồn trong trường hợp nào?
- Nếu chuyển truy vấn thành Java Stream, thao tác `filter` và `map` tương ứng với phần nào? Nếu nguồn nằm trong database, làm sao tránh tải toàn bộ dữ liệu về bộ nhớ trước khi lọc?

Khi tách rõ chọn hàng, chiếu cột và biến đổi giá trị, ta có thể mô tả yêu cầu dữ liệu chính xác hơn, nhận ra các cơ hội tối ưu và kiểm tra được rằng kết quả vẫn giữ đúng ý nghĩa ban đầu. Đây là nền tảng chung để làm việc với SQL, Java Stream, logic/constraint, DSL và những hệ thống khai báo trạng thái.
