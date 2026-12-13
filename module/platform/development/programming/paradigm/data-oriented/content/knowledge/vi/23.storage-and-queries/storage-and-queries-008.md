# Ranh giới giữa tính toán tại cơ sở dữ liệu và trong ứng dụng

> **Chương:** Lưu trữ và truy vấn  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Chủ đề:** Quyết định phép tính nào nên đặt trong cơ sở dữ liệu, phép tính nào nên chạy trong ứng dụng và khi nào cần một pipeline kết hợp; tối ưu trên cơ sở hợp đồng dữ liệu, tính đúng đắn, quyền sở hữu, băng thông, tải hệ thống và phép đo thực tế.

Một API thống kê cần tổng doanh thu của những đơn đã thanh toán trong một khoảng thời gian. Có hai cách rất khác nhau để làm việc ấy:

- **Cách A:** truy vấn hàng triệu dòng giao dịch, chuyển mọi dòng qua mạng, dựng thành object trong ứng dụng, rồi lặp để lọc và cộng.
- **Cách B:** để hệ quản trị cơ sở dữ liệu (DBMS) lọc, nối bảng và tổng hợp, rồi trả về vài dòng kết quả.

Cách B có vẻ hiển nhiên nhanh hơn. Nhưng nếu quy tắc nghiệp vụ cần một bộ máy đánh giá chương trình khuyến mãi, một model ML, hoặc dữ liệu từ hai nguồn mà DBMS không quản lý, chuyển toàn bộ logic vào SQL có thể trở thành một kiến trúc khó kiểm thử, khó mở rộng hoặc tốn tài nguyên chung của database.

**Câu hỏi quan trọng không phải “SQL hay code ứng dụng tốt hơn?” mà là “đặt từng phép toán ở đâu để bảo toàn ý nghĩa dữ liệu, giảm lượng dữ liệu phải chuyển, sử dụng đúng nguồn lực và giữ một hợp đồng có thể kiểm thử?”**

Đây là bài toán **Data-Oriented Programming (DOP)**: nhìn vào hình dạng dữ liệu, lượng dữ liệu, bất biến, luồng biến đổi, quyền sở hữu và pattern truy cập trước khi chọn object graph, SQL operator, SoA, batch hay SIMD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **query execution**, **pushdown** (đẩy phép toán về nguồn lưu trữ), **application processing** và **hybrid pipeline**.
2. Phân loại filter, projection, join, group, aggregation, sort và window function theo khả năng xử lý ở DB hoặc ứng dụng.
3. Ước lượng chi phí bằng số bản ghi, kích thước hàng, network round-trip, CPU, bộ nhớ, chỉ mục và mức cạnh tranh.
4. Giải thích vì sao **giảm số dòng qua mạng** thường có ích, nhưng không đồng nghĩa mọi phép tính nên chạy ở DB.
5. Tránh lỗi N+1 queries và các truy vấn join làm nhân bản số dòng.
6. Bảo toàn semantics của `NULL`, SQL three-valued logic, numeric precision, thời gian, collation và thứ tự kết quả khi đổi nơi tính toán.
7. Viết ví dụ **PostgreSQL SQL và TypeScript** có tham số hóa, validation và phép tính nguyên chính xác.
8. Thiết kế truy vấn có khả năng dùng index, biết đọc kế hoạch `EXPLAIN` một cách thận trọng.
9. Xác định yêu cầu transaction, isolation và snapshot khi truy vấn nhiều lần để tạo một kết quả logic.
10. Thiết kế batch/streaming và biểu diễn SoA ở tầng ứng dụng mà không làm mất ID, state version hoặc quyền sở hữu.
11. Cân nhắc materialized view, incremental aggregation, caching và precomputation với khả năng dữ liệu bị cũ.
12. Kiểm thử hai cách thực hiện tương đương trước khi benchmark end-to-end.

## 2. Hai miền tính toán và ranh giới dữ liệu

Cơ sở dữ liệu và ứng dụng thường nắm **hai tập trách nhiệm khác nhau**.

### 2.1. Cơ sở dữ liệu có lợi thế gì?

DBMS có thể:

- Duy trì cấu trúc lưu trữ, chỉ mục và thống kê.
- Lọc dữ liệu gần nơi lưu, tránh chuyển các hàng không cần thiết.
- Kết hợp bảng và tính tổng hợp bằng execution engine được tối ưu.
- Thực thi một số ràng buộc toàn vẹn, giao dịch và isolation.
- Cấp phát tài nguyên query theo cơ chế của hệ quản trị.
- Khai thác parallel query, partition pruning hoặc columnar scan nếu hệ/phiên bản hỗ trợ.

Đó là **khả năng**, không phải bảo đảm rằng mọi SQL query đều tối ưu hoặc mọi database đều hỗ trợ cùng mức.

### 2.2. Ứng dụng có lợi thế gì?

Ứng dụng có thể:

- Thực hiện logic domain phức tạp bằng code dễ chia module, unit-test và version.
- Kết hợp dữ liệu từ nhiều nguồn hoặc gọi các thuật toán ngoài SQL.
- Kiểm soát cấu trúc trong RAM, batch size, buffer ownership và cache cục bộ.
- Xử lý các phép biến đổi CPU chuyên dụng, ví dụ lập lịch, graph algorithms, ECS hoặc model inference.
- Dùng domain types, state machines và validation đặc thù.
- Giới hạn side effects tại một boundary được kiểm soát.

Tuy nhiên, tải hàng triệu records vào ứng dụng có thể tạo **chi phí network, object allocation, GC và memory pressure**.

### 2.3. Boundary không luôn chỉ có một lần

Một request có thể có pipeline:

```mermaid
flowchart LR
    A["Client request"] --> B["Validate/authorize"]
    B --> C["DB: filter + join + aggregate"]
    C --> D["App: domain rule trên tập nhỏ"]
    D --> E["DB: conditional commit nếu cần"]
    E --> F["Project DTO / serialize"]
```

Đặt SQL ở nhiều bước và code ứng dụng ở nhiều bước **không phải mâu thuẫn**. Điều quan trọng là mỗi chuyển giao có dữ liệu, ý nghĩa, version và ràng buộc được nêu rõ.

## 3. Quyết định dựa trên chi phí toàn đường đi

Một mô hình chi phí sơ bộ:

\[
T_{\mathrm{total}}
\approx
T_{\mathrm{roundtrip}}
+
T_{\mathrm{DB\ work}}
+
T_{\mathrm{transfer}}
+
T_{\mathrm{decode}}
+
T_{\mathrm{app\ work}}
+
T_{\mathrm{publish}}.
\]

Trong đó:

- \(T_{\mathrm{roundtrip}}\): độ trễ mạng/driver cho những lần gọi DB.
- \(T_{\mathrm{DB\ work}}\): scan, join, aggregate, sort, I/O, locking và các bước khác ở DB.
- \(T_{\mathrm{transfer}}\): gửi kết quả từ DB tới ứng dụng.
- \(T_{\mathrm{decode}}\): driver parse giá trị và tạo cấu trúc trong RAM.
- \(T_{\mathrm{app\ work}}\): chuyển đổi, validation, tính toán, memory allocation/GC.
- \(T_{\mathrm{publish}}\): tạo response hoặc cập nhật state khác.

Đây là **mô hình lý luận**, không phải công thức thời gian cố định. Các bước có thể overlap qua streaming/pipeline; DB cache và contention làm thời gian không cộng tuyến tính tuyệt đối.

### 3.1. Số byte chuyển qua mạng

Giả sử một triệu rows, mỗi row sau encoding khoảng 200 byte:

\[
B_{\mathrm{raw}}=1{,}000{,}000\times200
=200{,}000{,}000\text{ byte}.
\]

Nếu filter + aggregate ở DB chỉ trả 10 groups và mỗi group khoảng 100 byte, payload khoảng 1.000 byte trong giả định.

Giảm dữ liệu truyền từ khoảng **200 MB xuống 1 KB** là thay đổi rất lớn về payload. Nhưng **không suy ra thời gian sẽ giảm đúng 200.000 lần**: database vẫn có thể phải đọc/scan rất nhiều row, và các thành phần latency khác còn tồn tại.

### 3.2. Một phép tổng hợp đắt ở DB cũng có chi phí cơ hội

Nếu database là shared bottleneck của hàng trăm request, query scan lớn có thể làm giảm throughput toàn dịch vụ dù API riêng lẻ gửi rất ít bytes.

Cần xem:

- Query CPU và I/O ở DB.
- Lock/transaction contention.
- Buffer cache pressure và temp sort/hash spill.
- Khả năng dùng read replica hoặc engine phân tích.
- Mức độ lặp lại và có thể cache kết quả.
- Việc chuyển phép toán sang worker ở ứng dụng có thật sự giảm tổng chi phí hay chỉ tăng data transfer.

**Tối ưu một request nhưng làm mọi request khác chậm hơn không phải tối ưu hệ thống.**

## 4. Bản đồ các phép toán: DB, ứng dụng hay kết hợp?

| Phép toán | DB thường phù hợp khi | Ứng dụng thường phù hợp khi | Điểm kiểm tra |
| --- | --- | --- | --- |
| **Filter** | Điều kiện dựa trên cột/index, có selectivity tốt | Điều kiện dùng service/model ngoài DB | SQL NULL/collation và security |
| **Projection** | Chỉ cần vài cột | Cần xây domain DTO sau khi đã rút gọn | Không `SELECT *` tùy tiện |
| **Join** | Quan hệ nằm cùng DB, có keys/index thích hợp | Nguồn nằm ở nhiều hệ hoặc thuật toán join chuyên biệt | Cardinality và duplicates |
| **GROUP BY** | Nhiều hàng → ít nhóm | Số nhóm rất lớn hoặc logic reduction đặc thù | NULL, kiểu số, snapshot |
| **Aggregate** | SUM/COUNT/MIN/MAX rõ kiểu và đơn vị | State reduction phức tạp hoặc library chuyên dụng | Numeric precision, overflow |
| **Sort/Top-K** | Có ORDER BY/index/limit phù hợp | Sort sau rule domain không biểu diễn bằng SQL | Tie-breaker, stability |
| **Window** | Ranking/running total gần storage | Cross-system windows, semantics khác SQL | Partition/order/ties |
| **Validation** | Check/unique/foreign key của dữ liệu lưu | Domain validation và lỗi có ngữ cảnh | Cần cả hai lớp |
| **Authorization** | Row-level policy/lọc theo tenant ở nguồn | Policy nghiệp vụ theo caller/session | Không để app filter sau khi đã lộ dữ liệu |
| **Graph/ML** | DB engine hỗ trợ và đáng đo | Thuật toán specialized, vectorization/SoA | Chi phí chuyển tập dữ liệu |
| **Format/DTO** | DB JSON construction khi phù hợp | API contract, nhiều phiên bản, validation | Coupling schema |
| **Incremental state** | Materialized view/index | Cache/domain projection | Staleness/invalidation |

Không dùng bảng như luật cứng. Với một workload cụ thể, **đo cả kế hoạch truy vấn và pipeline end-to-end**.

## 5. Hiểu SQL theo semantics quan hệ trước khi tối ưu

SQL truy vấn không chỉ là “một vòng `for` chạy trong database”. SQL có những quy tắc về tập/bag, `NULL`, joins và aggregation.

Ví dụ:

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY order_count DESC, customer_id ASC;
```

Các khái niệm logic cần hiểu:

1. `FROM` xác định nguồn và quan hệ join.
2. `WHERE` lọc rows trước khi nhóm.
3. `GROUP BY` gom rows theo key.
4. Aggregation tính các giá trị theo nhóm.
5. `HAVING` lọc nhóm sau aggregate.
6. `SELECT` project output.
7. `ORDER BY` xác định thứ tự trả về.
8. `LIMIT/OFFSET` nếu có ảnh hưởng số rows trả về.

Đây là **mô hình xử lý logic để giải thích semantics**, không phải khẳng định DB thực thi vật lý theo đúng thứ tự ấy. Query optimizer có thể đổi thứ tự join, push predicates và chọn những operator tương đương theo quy tắc SQL.

### 5.1. SQL là bag semantics trong nhiều ngữ cảnh

Một bảng hoặc kết quả query có thể chứa nhiều rows có giá trị giống nhau. `SELECT` không tự loại duplicates; `SELECT DISTINCT` mới làm điều đó cho các cột được chọn.

Do vậy, viết application code dùng `Set` thay rows có thể âm thầm thay semantics. Với phép đếm/tổng, mất duplicates là **sai số nghiệp vụ**.

### 5.2. ORDER BY không thể bỏ khi thứ tự quan trọng

Không có `ORDER BY`, người gọi không nên coi thứ tự kết quả là bền vững. Một index, một `GROUP BY` hoặc một query plan từng trả rows theo thứ tự nào đó **không làm thứ tự ấy thành hợp đồng**.

## 6. Ví dụ xuyên suốt: báo cáo doanh thu đã thanh toán

Giả sử dùng PostgreSQL làm dialect minh họa, với schema:

```sql
CREATE TABLE orders (
    order_id         text PRIMARY KEY,
    customer_id      text NOT NULL,
    tenant_id        text NOT NULL,
    status           text NOT NULL
                     CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    paid_at          timestamptz,
    revision         bigint NOT NULL DEFAULT 0
                     CHECK (revision >= 0)
);

CREATE TABLE order_lines (
    order_id         text NOT NULL REFERENCES orders(order_id),
    line_no          integer NOT NULL CHECK (line_no >= 1),
    sku              text NOT NULL,
    quantity         integer NOT NULL CHECK (quantity > 0),
    unit_price_minor numeric(20,0) NOT NULL
                     CHECK (unit_price_minor >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**Giả định nghiệp vụ rất quan trọng:**

- Toàn bộ `unit_price_minor` là số nguyên theo **một đơn vị tiền được hợp đồng xác định** cho phạm vi báo cáo. Nếu dữ liệu có nhiều currency, **bắt buộc** thêm `currency` và group/convert theo quy tắc riêng.
- `paid_at` được dùng cho đơn `PAID`; một ràng buộc khác có thể bảo đảm cặp `status/paid_at` nhất quán, tùy mô hình.
- Trong ví dụ, tổng tiền là \( \sum_{\text{lines}} quantity\times unit\_price\_minor \), bỏ qua tax/shipping/discount/refund vì những khoản đó **chưa thuộc schema**.
- Giá nguyên `numeric(20,0)` được chọn để tránh giới hạn của `float`; cần còn kiểm tra trần của **tích quantity × price** và tổng.

### 6.1. Vì sao định nghĩa nghiệp vụ trước query?

Nếu một hệ thống có hoàn tiền nhưng chỉ lọc `orders.status='PAID'`, báo cáo có thể không phải **doanh thu ròng**. Một query chạy 10 ms vẫn sai nếu bỏ qua refunds hoặc dùng currency khác đơn vị.

**Hiệu năng là tối ưu hóa một phép tính đúng, không phải định nghĩa thay thế cho phép tính ấy.**

### 6.2. Cấu trúc dữ liệu ứng dụng có thể khác

Một service có thể lưu tạm:

```typescript
type ReportLine = Readonly<{
  orderId: string;
  quantity: number;
  unitPriceMinor: bigint;
}>;

type ReportSummary = Readonly<{
  customerId: string;
  totalMinor: bigint;
  lineCount: number;
}>;
```

Đây là domain values cho thuật toán, không cần giống layout SQL hoặc response JSON. Chữ số tiền có thể được nhận từ driver dưới dạng string rồi parse sang `bigint`.

## 7. Predicate pushdown: lọc ở nơi dữ liệu sống

Nếu báo cáo chỉ cần đơn đã thanh toán trong tháng và thuộc tenant được phép, lọc ngay tại DB:

```sql
SELECT order_id, customer_id, paid_at
FROM orders
WHERE tenant_id = $1
  AND status = 'PAID'
  AND paid_at >= $2
  AND paid_at < $3;
```

Ở đây `$1, $2, $3` là placeholders theo cú pháp PostgreSQL; driver gửi **bound parameters** riêng khỏi SQL text.

### 7.1. Vì sao dùng khoảng nửa mở?

Khoảng:

\[
[start, end)
\]

với `paid_at >= start` và `paid_at < end` tránh phải đoán “23:59:59.999...” và hỗ trợ các độ chính xác timestamp khác nhau. `start/end` phải được tính theo timezone/ngữ nghĩa báo cáo đã được định nghĩa, không tùy ý dùng local time của server.

### 7.2. Một filter không nên bị chuyển sang app vô cớ

Ví dụ kém hiệu quả:

```typescript
// Pseudocode cố ý mô tả anti-pattern.
const everyOrder = await db.query("SELECT * FROM orders");

const paidForTenant = everyOrder.rows.filter(
  row =>
    row.tenant_id === tenantId &&
    row.status === "PAID"
);
```

Vấn đề:

- Chuyển nhiều rows không cần thiết.
- Cấp object/parse dữ liệu của rows rồi mới bỏ.
- Có nguy cơ **lộ dữ liệu tenant khác** sang tầng ứng dụng không cần nhận.
- Làm DB và network chịu tải không cần thiết.
- Có thể tạo timeout/GC khi dữ liệu tăng.

**Không vì thế kết luận mọi filter phải ở DB.** Điều kiện dùng model ML, luật external service hoặc dữ liệu không tồn tại trong DB cần một ranh giới khác, thường là **DB lọc thô an toàn → app xử lý tập nhỏ**.

## 8. Projection pushdown: không lấy cột không cần

Nếu chỉ cần `order_id`, `status` và `paid_at`:

```sql
SELECT order_id, status, paid_at
FROM orders
WHERE tenant_id = $1;
```

khác với:

```sql
SELECT *
FROM orders
WHERE tenant_id = $1;
```

Sự khác biệt có thể bao gồm:

- Số byte trả qua driver và network.
- Số field cần decode thành object.
- Truy cập dữ liệu lớn kiểu JSON/text/blob không cần thiết.
- Khả năng dùng covering/index-only access, tùy index và visibility/engine.
- Khả năng tránh truy xuất các cột lạnh trong columnar engine.

Không bảo đảm DB luôn chỉ đọc đúng những cột được `SELECT` trong mọi kiểu storage/plan, nhưng **projection vẫn là một contract rõ và thường giảm payload trả về**.

### 8.1. Đừng làm mất cột bắt buộc cho kiểm tra

Giảm projection không được làm thiếu các field cần cho:

- Authorization/tenant scope.
- Đối soát source revision.
- Business invariant.
- Mapping output về stable ID.
- Sorting/pagination đúng thứ tự.

Ví dụ nếu ghép nhiều kết quả ứng dụng theo `orderId`, projection phải giữ khóa đó ngay cả khi kernel chỉ tính amount.

## 9. Tránh N+1: đổi nhiều round trips thành truy vấn có kế hoạch

Một anti-pattern ORM phổ biến:

```text
1 query: SELECT 1000 orders
1000 queries: SELECT lines WHERE order_id = ?
---------------------------------------------
1001 round trips/query executions
```

Nếu mỗi round trip có overhead, tổng thời gian có thể lớn dù mỗi truy vấn con rất nhanh.

### 9.1. Batch lookup hoặc join

```sql
SELECT
    o.order_id,
    o.customer_id,
    l.line_no,
    l.quantity,
    l.unit_price_minor
FROM orders AS o
JOIN order_lines AS l
  ON l.order_id = o.order_id
WHERE o.tenant_id = $1
  AND o.order_id = ANY($2::text[])
ORDER BY o.order_id, l.line_no;
```

Đây là cú pháp PostgreSQL; `$2` là array parameter, phải có giới hạn batch size.

Một lựa chọn khác là query riêng cho tất cả `order_lines` của những order IDs đã chọn. Chọn join hay hai batch queries phụ thuộc:

- Số rows và cardinality.
- Kích thước dữ liệu order/line.
- Dữ liệu cần giữ order không có lines hay không.
- Điều kiện consistency giữa các lần query.
- Khả năng phân trang và network driver.

### 9.2. Bỏ N+1 không có nghĩa phải JOIN mọi quan hệ

Nếu một order có 1000 lines và 1000 events, join cả hai bảng 1:N độc lập:

```text
1 order × 1000 lines × 1000 events
= 1.000.000 output rows cho một order
```

Dữ liệu **bị nhân theo phép join**, không chỉ “rất nhiều rows”. Có thể phải:

- Aggregate mỗi quan hệ trong subquery trước.
- Lấy hai tập con bằng hai batch queries.
- Dùng JSON aggregate khi schema và memory budget phù hợp.
- Tạo view/projection phục vụ đúng use case.

## 10. JOIN làm thay đổi multiplicity: kiểm tra trước SUM

Xét một order có:

```text
Lines:
  L1: 2 × 100 = 200
  L2: 1 × 300 = 300

Payments:
  P1: 250
  P2: 250
```

Tổng lines đúng là 500; tổng payments đúng là 500.

Query sai:

```sql
SELECT
    o.order_id,
    SUM(l.quantity * l.unit_price_minor) AS gross_minor
FROM orders AS o
JOIN order_lines AS l ON l.order_id = o.order_id
JOIN payments AS p ON p.order_id = o.order_id
WHERE o.order_id = $1
GROUP BY o.order_id;
```

Vì có **2 lines × 2 payments**, mỗi line được lặp hai lần, `gross_minor` có thể thành 1000. Ở đây `payments` là bảng giả định dùng để minh họa; DDL của nó không thuộc schema phần 6.

### 10.1. Đúng hơn: aggregate riêng từng phía

```sql
WITH line_totals AS (
    SELECT order_id,
           SUM(quantity * unit_price_minor) AS gross_minor
    FROM order_lines
    GROUP BY order_id
),
payment_totals AS (
    SELECT order_id,
           SUM(amount_minor) AS paid_minor
    FROM payments
    GROUP BY order_id
)
SELECT o.order_id, lt.gross_minor, pt.paid_minor
FROM orders AS o
LEFT JOIN line_totals AS lt ON lt.order_id = o.order_id
LEFT JOIN payment_totals AS pt ON pt.order_id = o.order_id
WHERE o.order_id = $1;
```

Đây là **phác thảo logic đúng cardinality** cho quan hệ có các khóa như đã mô tả; query optimizer có thể materialize hoặc inline CTE tùy DB/version/plan. Với lượng dữ liệu lớn, nên **đẩy filter order IDs vào phạm vi các aggregates** hoặc dùng subquery/derived tables để tránh aggregate cả bảng rồi lấy một order.

### 10.2. Đừng “sửa” bằng SUM(DISTINCT amount)

`SUM(DISTINCT l.quantity * l.unit_price_minor)` không sửa đúng nguyên tắc: hai lines khác nhau có cùng amount sẽ bị gộp thành một giá trị. `DISTINCT` loại **giá trị trùng**, không bảo toàn **dòng nghiệp vụ khác ID**.

Cần hiểu quan hệ và group đúng theo key, không dùng `DISTINCT` để che cardinality bug.

## 11. Aggregation pushdown: giảm từ nhiều dòng xuống vài kết quả

Tổng amount cho những đơn đã thanh toán trong một khoảng:

```sql
SELECT
    o.customer_id,
    SUM(l.quantity * l.unit_price_minor) AS total_minor,
    COUNT(*) AS line_count
FROM orders AS o
JOIN order_lines AS l
  ON l.order_id = o.order_id
WHERE o.tenant_id = $1
  AND o.status = 'PAID'
  AND o.paid_at >= $2
  AND o.paid_at < $3
GROUP BY o.customer_id
ORDER BY o.customer_id;
```

Đây là **group theo customer**, không phải group theo đơn. Nếu một customer có nhiều đơn, nó gom tất cả lines thuộc những đơn đã lọc.

### 11.1. SQL aggregates có quy tắc NULL

Trong SQL:

- `COUNT(*)` đếm rows.
- `COUNT(column)` đếm **giá trị non-NULL** của column.
- `SUM(column)` bỏ qua NULL inputs và có thể trả **NULL khi không có giá trị để cộng**.
- `COALESCE(SUM(column), 0)` tạo zero theo một hợp đồng cụ thể khi không có giá trị.

Trong schema minh họa, `quantity` và `unit_price_minor` là `NOT NULL`, nên `SUM(l.quantity * l.unit_price_minor)` không bị NULL do những cột này; nhưng left join/aggregate rỗng vẫn cần cân nhắc.

### 11.2. COUNT(*) sau join đếm cái gì?

`COUNT(*)` trong query trên đếm **joined line rows**, không phải số orders. Muốn đếm orders có lines:

```sql
COUNT(DISTINCT o.order_id)
```

có thể phù hợp; tuy nhiên nếu cần bao gồm orders không có lines, inner join đã loại chúng. Query phải được thiết kế đúng **đơn vị đếm**: orders, lines hay customers.

### 11.3. Kiểu số kết quả

Trong PostgreSQL, `numeric(20,0)` phù hợp với giá trị nguyên chính xác theo thang đã định; phép nhân/tổng dùng ngữ nghĩa numeric, không dùng `float`. Driver Node.js thường có thể trả kiểu `numeric` dưới dạng **string** để tránh mất precision; cần kiểm tra driver config thật, không suy rằng JSON number luôn an toàn.

## 12. Hai cách tính trong ứng dụng: một đúng hợp đồng, một dễ sai

Giả sử DB chỉ trả rows line đã lọc và app phải aggregate theo customer.

### 12.1. Cách dễ sai: ép Decimal về JavaScript Number

```typescript
// Không dùng cho tiền nguyên lớn:
const amount = Number(row.unit_price_minor);
total += row.quantity * amount;
```

Nếu một giá trị vượt `Number.MAX_SAFE_INTEGER` hoặc tổng cộng vượt miền chính xác, `Number` có thể làm tròn mà không báo lỗi.

### 12.2. Giữ amount chính xác qua string và bigint

```typescript
type LineRow = Readonly<{
  customer_id: string;
  quantity: number;
  unit_price_minor: string;
}>;

type Total = Readonly<{
  customerId: string;
  totalMinor: bigint;
  lineCount: number;
}>;

const NON_NEGATIVE_DECIMAL = /^(0|[1-9][0-9]*)$/;

function parseMinor(
  text: string,
  path: string
): bigint {
  if (
    typeof text !== "string" ||
    text.length > 40 ||
    !NON_NEGATIVE_DECIMAL.test(text)
  ) {
    throw new Error(path + ": không phải integer string hợp lệ");
  }
  return BigInt(text);
}

function aggregateRows(
  rows: readonly LineRow[]
): readonly Total[] {
  const groups = new Map<string, {
    totalMinor: bigint;
    lineCount: number;
  }>();

  for (const [index, row] of rows.entries()) {
    if (
      !Number.isSafeInteger(row.quantity) ||
      row.quantity <= 0 ||
      !row.customer_id
    ) {
      throw new Error("Invalid row at index " + index);
    }

    const lineAmount =
      BigInt(row.quantity) *
      parseMinor(
        row.unit_price_minor,
        "rows[" + index + "].unit_price_minor"
      );

    const state = groups.get(row.customer_id)
      ?? { totalMinor: 0n, lineCount: 0 };

    state.totalMinor += lineAmount;
    state.lineCount += 1;
    groups.set(row.customer_id, state);
  }

  return [...groups]
    .map(([customerId, value]) => ({
      customerId,
      totalMinor: value.totalMinor,
      lineCount: value.lineCount,
    }))
    .sort((a, b) =>
      a.customerId < b.customerId ? -1 :
      a.customerId > b.customerId ? 1 : 0
    );
}
```

`aggregateRows` là một hàm xử lý data trong RAM; nó hữu ích khi rows đã được rút gọn và có lý do để tính trong ứng dụng. Nhưng với 50 triệu lines chỉ để trả 100 totals, fetch 50 triệu rows chỉ để chạy hàm này thường là **một lựa chọn cần chứng minh bằng số đo**, không phải mặc định.

### 12.3. BigInt chỉ giải quyết một phần hợp đồng

- `bigint` là số nguyên chính xác, nhưng **không mang đơn vị tiền**.
- Không được cộng các currency khác nhau nếu chưa định nghĩa conversion.
- `JSON.stringify` không trực tiếp stringify `bigint` như JSON number; DTO nên dùng decimal string hoặc encoding được quy định.
- Giới hạn số chữ số và tài nguyên phải được kiểm tra trước parse.
- Nếu tax/discount tính theo tỷ lệ, cần quy tắc làm tròn, scale và thời điểm áp dụng.

## 13. Phần nào nên đặt trong ứng dụng?

Một phép toán không nhất thiết tốt khi viết thành SQL, dù dữ liệu nguồn ở DB.

Ví dụ quy tắc chiết khấu yêu cầu:

- Một bản chính sách có phiên bản được phát hành riêng.
- Một bộ máy rule evaluation đã được kiểm thử.
- Một mô hình dự báo ngoài database.
- Một dịch vụ tỷ giá, với snapshot/version và quy tắc làm tròn rõ.
- Một graph algorithm có trạng thái trung gian lớn và chiến lược tối ưu riêng.

Có thể:

1. Lọc ở DB theo tenant, trạng thái, khoảng thời gian và chỉ lấy cột cần.
2. Batch/stream một tập **đã giới hạn** sang ứng dụng.
3. Chuẩn hóa thành domain data hoặc SoA theo kernel.
4. Áp các quy tắc domain thuần, với policy version đã biết.
5. Chỉ trả DTO kết quả hoặc ghi kết quả có điều kiện.

### 13.1. Đừng đưa side effects vào UDF mà không kiểm soát

Một SQL UDF hoặc stored procedure có thể là công cụ tốt để tính gần dữ liệu, nhưng nếu nó gọi service bên ngoài hoặc phát email trong một transaction, retry/rollback có thể tạo side effects không thể hoàn tác. Hãy tách việc tính từ việc công bố/điều phối tác động ngoài, ví dụ transactional outbox khi phù hợp.

### 13.2. Domain rules cần độc lập storage layout

Một hàm tính giá thuần không nên phụ thuộc row offset, con trỏ, ID database surrogate chưa ổn định hoặc thứ tự tùy tiện của query. Nhận **giá trị đã validate**, trả **kết quả theo hợp đồng** sẽ dễ unit-test, thay DB vendor và thay representation.

## 14. Hybrid pipeline: đẩy thao tác có lợi trước, giữ domain ở app

Một giải pháp kết hợp có thể:

```text
DB storage (10.000.000 order lines)
  |
  | tenant + status + time predicates
  v
DB join/filter (400.000 matching lines)
  |
  | GROUP BY customer (2.000 customers)
  v
2.000 aggregate rows qua network
  |
  | App: business ranking/rules cần policy version
  v
100 kết quả cần công bố
```

Các số là **minh họa**, không phải profile thực tế.

Lợi ích:

- DB chịu phần lọc/join/group có khả năng tối ưu bằng index/query planner.
- Network chỉ chuyển aggregate results.
- Ứng dụng vẫn kiểm soát logic domain khó chuyển sang SQL.
- Các giá trị trung gian có contract riêng: `customerId`, `totalMinor`, `lineCount`, source snapshot/version.

### 14.1. Khi nào preaggregate gây mất dữ liệu cần thiết?

Nếu rule ứng dụng cần xem **thứ tự từng giao dịch** hoặc phân loại theo SKU cụ thể, một tổng per-customer có thể không đủ thông tin. Khi tổng hợp đã mất chi tiết, app không thể khôi phục.

Vì thế, trước khi push aggregation, phải hỏi:

> **Những phép toán phía sau có thể được tính chỉ từ dữ liệu đã tổng hợp không?**

Nếu không, chọn nhóm chi tiết hơn, nhiều aggregate fields hơn hoặc giữ một phần rows được lọc.

### 14.2. Tổng hợp có thể đổi semantics với các phép toán không kết hợp

Với số nguyên chính xác và phép cộng không overflow theo miền được định nghĩa, partitioned sum thường giữ giá trị. Nhưng với float, order-dependent reduction có thể cho kết quả khác ở mức bit. Với median, distinct-count, top-K hoặc một số business rule, **không thể cộng các partial bằng cách cộng tổng đơn giản**.

Muốn preaggregate an toàn phải có **hợp đồng merge** cho từng kiểu summary.

## 15. Index và predicate: query nhanh không chỉ nhờ ít bytes trả về

Xét filter:

```sql
SELECT order_id
FROM orders
WHERE tenant_id = $1
  AND status = 'PAID'
  AND paid_at >= $2
  AND paid_at < $3;
```

Một index có thể đáng thử, tùy phân bố dữ liệu và workload:

```sql
CREATE INDEX idx_orders_tenant_status_paidat
ON orders (tenant_id, status, paid_at);
```

**Đây là đề xuất để thử nghiệm, không phải chỉ dẫn tạo index production vô điều kiện**. Index làm tăng storage, chi phí update/insert và có thể ảnh hưởng locking/replication. Query planner có thể chọn scan khác khi selectivity kém.

### 15.1. Predicate có thể khai thác index hay không?

So sánh:

```sql
-- Thường thuận lợi cho range access:
WHERE paid_at >= $1
  AND paid_at < $2
```

với:

```sql
-- Cần xem functional index/expression strategy:
WHERE DATE(paid_at) = $1
```

Bọc một cột trong hàm có thể làm khó việc dùng **index thường trên chính cột đó**, tùy DB và index expression support. Ngoài ra `DATE(timestamptz)` có thể chịu timezone/session semantics. Với báo cáo theo ngày địa phương, hãy chuyển **ranh giới ngày** thành instant đúng timezone rồi lọc khoảng; cần xử lý DST và vùng lịch nếu dùng timezone có DST.

### 15.2. Thống kê quyết định plan, không phải tên index

Cùng SQL, planner có thể chọn:

- Index scan.
- Bitmap index/heap access.
- Sequential/table scan.
- Partition pruning.
- Parallel scan/aggregate.

Các lựa chọn phụ thuộc thống kê, data distribution, table size, index correlation, cache và costs. Không thể kết luận “tạo index thì query luôn dùng index”.

## 16. Đọc EXPLAIN như một giả thuyết cần kiểm chứng

Với PostgreSQL, có thể bắt đầu bằng:

```sql
EXPLAIN
SELECT customer_id, COUNT(*)
FROM orders
WHERE tenant_id = 'TENANT-01'
  AND status = 'PAID'
GROUP BY customer_id;
```

Để đo query thực thi ở môi trường test cho phép:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, COUNT(*)
FROM orders
WHERE tenant_id = 'TENANT-01'
  AND status = 'PAID'
GROUP BY customer_id;
```

### 16.1. Đọc các dấu hiệu

| Dấu hiệu | Câu hỏi |
| --- | --- |
| Estimated rows vs actual rows | Cardinality estimate có sai lệch lớn không? |
| Seq Scan / Index Scan | Lượng dữ liệu và selectivity có phù hợp cách đọc không? |
| Hash Join / Merge Join / Nested Loop | Phép join và lượng rows hai phía có hợp lý? |
| Sort/HashAggregate | Có spill sang disk hay dùng nhiều memory? |
| Buffers/hit/read | Truy cập storage/cache nặng ở đâu? |
| Execution time | Query đang mất thời gian ở operator nào? |
| Loops | Một operator có đang lặp quá nhiều lần? |
| Parallel workers | Parallel plan có thật sự hiệu quả? |

**`EXPLAIN ANALYZE` có thể thực thi truy vấn thật.** Với `UPDATE/DELETE/INSERT`, không chạy tùy tiện trên production để “xem cho biết”. Cần read-only/test environment, transaction rollback phù hợp và xác nhận tác dụng phụ. Ngay cả `SELECT` có thể tiêu tốn đáng kể I/O/CPU, gọi UDF có side effects hoặc chịu locking khác nhau theo hệ thống.

### 16.2. Không đoán cost từ một plan duy nhất

Kế hoạch sau cache warm khác cache cold. Prepared statements có thể có kế hoạch generic/custom khác nhau theo database, driver và tham số. Dữ liệu tenant nhỏ với 100 rows khác tenant lớn có 50 triệu rows. Benchmark cần đại diện cho **phân bố thật**, không chỉ một ID ngẫu nhiên.

## 17. Tính đúng đắn dưới transaction và concurrency

Một phép tính chạy tại DB có thể hưởng lợi từ transactional snapshot, nhưng **không phải mọi câu SQL nối nhau tự đọc cùng một snapshot**.

Ví dụ app thực hiện:

```text
Query A: SELECT orders WHERE status='PAID'
...một request khác cập nhật đơn...
Query B: SELECT order_lines WHERE order_id IN (...)
App: tính tổng
```

Nếu hai query đọc dữ liệu ở hai thời điểm khác nhau, kết quả có thể ghép **order status mới/cũ với line version khác**.

### 17.1. Một query và hai query có thể có consistency khác

Một câu SQL join+aggregate thường được đánh giá theo semantics snapshot/statement của DB và isolation đang dùng. Hai câu trong hai transaction khác nhau có thể không chia sẻ snapshot. Thậm chí khi ở cùng transaction, **isolation level** quyết định nhiều khía cạnh quan sát.

Với PostgreSQL, `READ COMMITTED` và `REPEATABLE READ` có hành vi snapshot khác nhau; không suy áp cho mọi DBMS. Cần xem chính sách transaction thực tế khi yêu cầu output nhất quán qua nhiều bảng.

### 17.2. Ranh giới đọc và ranh giới ghi là hai vấn đề

Nếu API chỉ đọc báo cáo, ta cần snapshot/query consistency. Nếu API **đọc số dư rồi cập nhật số dư**, cần đảm bảo bất biến **check-then-act** trong transaction/conditional update, không chỉ có một snapshot đẹp.

```sql
-- Minh họa update có điều kiện cho một tài khoản,
-- còn concurrency semantics chính xác phụ thuộc DB/schema.
UPDATE accounts
SET balance_minor = balance_minor - $1
WHERE account_id = $2
  AND balance_minor >= $1;
```

Kiểm tra số rows được cập nhật. Nếu còn ghi lịch sử giao dịch, cần phối hợp trong transaction phù hợp. `accounts` là bảng minh họa khác, không có trong DDL orders phần 6.

### 17.3. Snapshot quá dài cũng có giá

Một transaction đọc dữ liệu hàng giờ có thể ảnh hưởng version retention/vacuum, sử dụng connection pool và độ trễ của các tác vụ khác tùy database. Với báo cáo rất lớn, cân nhắc snapshot/export, read replica, warehouse hoặc batch với watermark/CDC, không tự giữ một transaction vô hạn.

## 18. SQL và TypeScript có thể cho kết quả khác dù “cùng biểu thức”

Chuyển phép tính giữa DB và ứng dụng **không chỉ** đổi chỗ chạy. Nó có thể đổi semantics.

### 18.1. NULL và ba giá trị logic

SQL thường phân biệt `TRUE`, `FALSE` và `UNKNOWN`. Ví dụ `col = NULL` không phải cách kiểm tra null đúng; dùng `IS NULL`.

```sql
SELECT *
FROM orders
WHERE paid_at IS NULL;
```

Trong TypeScript:

```typescript
if (row.paid_at === null) {
  // Giá trị null sau khi driver decode.
}
```

Không tự đưa các biểu thức SQL có `NULL` sang JavaScript `undefined`/`null` và giả định cùng truth table. `WHERE` chỉ giữ rows mà điều kiện là TRUE; UNKNOWN không được giữ.

### 18.2. Collation, casing và string equality

SQL `ORDER BY name` hoặc `name = $1` có thể phụ thuộc collation/case sensitivity/cấu hình DB. JavaScript so sánh chuỗi bằng `<` hoặc `===` có semantics khác với locale-aware comparison. Một phép grouping theo tên có thể đổi số nhóm nếu collation hoặc normalization khác.

**Business ID thường cần hợp đồng ký tự và normalization rõ.** Không coi locale của máy chủ, database và trình duyệt đương nhiên giống nhau.

### 18.3. Numeric, overflow và rounding

- PostgreSQL `numeric` có thể giữ decimal exact theo precision/scale đã định; JavaScript `number` là floating point double.
- SQL integer overflow và phép chia số nguyên có semantics phụ thuộc kiểu/dialect.
- `SUM` trên loại dữ liệu khác nhau có kiểu trả về/giới hạn khác nhau.
- `bigint` trong JavaScript giữ integer chính xác nhưng không biểu diễn số thập phân tùy ý.
- Các quy tắc làm tròn tiền phải được đặc tả riêng, không lấy `Math.round` như chuẩn toàn hệ thống.

### 18.4. Timestamp và timezone

`timestamptz` trong PostgreSQL biểu diễn thời điểm có ngữ nghĩa timezone; cách hiển thị có thể chịu session timezone. JavaScript `Date` có millisecond precision; database có thể có precision cao hơn. Khi project, cần thống nhất instant, precision, timezone và điều kiện biên ngày.

### 18.5. Thứ tự tổng hợp float và tính xác định

SQL parallel aggregate có thể kết hợp partial floats theo thứ tự khác code ứng dụng tuần tự. Phép cộng floating-point không kết hợp tuyệt đối:

\[
(a+b)+c\ne a+(b+c)
\]

ở mức bit.

Nếu yêu cầu bit-for-bit reproducibility, cần quy tắc reduction nghiêm ngặt; nếu chấp nhận sai số, cần tolerance có ý nghĩa domain. Với tiền, nên dùng decimal/integer theo hợp đồng thay vì aggregate float tùy tiện.

### 18.6. Không được bỏ qua dữ liệu sai khi chuyển chỗ xử lý

Một query dùng `WHERE total IS NOT NULL` có thể loại rows lỗi mà application validator lẽ ra phải báo. Nếu bản ghi thiếu dữ liệu mang ý nghĩa “lỗi cần quarantine”, filter nó đi không tương đương với kiểm tra và từ chối.

**Tối ưu hóa hợp lệ phải giữ đúng tập dữ liệu và chính sách lỗi của bài toán**, không chỉ giữ một con số tổng tình cờ giống nhau.

## 19. Xác thực kết quả aggregate từ DB tại biên ứng dụng

Khi query chạy trong DB, ứng dụng nhận **một DTO do driver tạo**, không nên mặc định mọi kiểu đã được giữ chính xác.

Ví dụ kết quả SQL của phần 11 có thể được driver trả dưới dạng:

```json
{
  "customer_id": "CUS-017",
  "total_minor": "262500",
  "line_count": "5"
}
```

Trong một số cấu hình PostgreSQL driver, `numeric` và `bigint` được biểu diễn bằng string để tránh làm tròn trong JavaScript. **Đây là convention có thể cấu hình**, không phải API chuẩn chung cho mọi driver. Chọn hợp đồng decoder theo đúng driver/settings và kiểm thử bằng số ở biên.

### 19.1. Tách query result khỏi domain value

```typescript
type RawAggregateRow = Readonly<{
  customer_id: unknown;
  total_minor: unknown;
  line_count: unknown;
}>;

type CustomerTotal = Readonly<{
  customerId: string;
  totalMinor: bigint;
  lineCount: bigint;
}>;

const WHOLE_NONNEGATIVE = /^(0|[1-9][0-9]*)$/;

function exactNonnegativeInteger(
  input: unknown,
  field: string
): bigint {
  if (
    typeof input !== "string" ||
    input.length > 80 ||
    !WHOLE_NONNEGATIVE.test(input)
  ) {
    throw new Error(field + ": expected nonnegative integer string");
  }
  return BigInt(input);
}

function decodeAggregateRow(
  row: RawAggregateRow
): CustomerTotal {
  if (
    typeof row.customer_id !== "string" ||
    row.customer_id.length < 1 ||
    row.customer_id.length > 128
  ) {
    throw new Error("customer_id không hợp lệ");
  }

  return Object.freeze({
    customerId: row.customer_id,
    totalMinor: exactNonnegativeInteger(
      row.total_minor,
      "total_minor"
    ),
    lineCount: exactNonnegativeInteger(
      row.line_count,
      "line_count"
    ),
  });
}
```

**Giả định của decoder:** câu SQL đảm bảo amount/quantity nonnegative và driver trả numeric, count như chuỗi thập phân nguyên. Nếu driver trả `bigint` native, hoặc query `SUM` có thể âm do refunds, decoder cần **hợp đồng khác**. Đừng sửa bằng cách ép mọi thứ thành `Number(...)`.

### 19.2. Adapter truy vấn có tham số

```typescript
interface QueryClient {
  query<Row>(
    sql: string,
    params: readonly unknown[]
  ): Promise<Readonly<{ rows: readonly Row[] }>>;
}

async function loadCustomerTotals(
  db: QueryClient,
  tenantId: string,
  startUtc: string,
  endUtc: string
): Promise<readonly CustomerTotal[]> {
  if (!tenantId || tenantId.length > 128) {
    throw new Error("tenantId không hợp lệ");
  }

  const start = Date.parse(startUtc);
  const end = Date.parse(endUtc);
  if (
    !Number.isFinite(start) ||
    !Number.isFinite(end) ||
    start >= end
  ) {
    throw new Error("Khoảng thời gian không hợp lệ");
  }

  const sql = [
    "SELECT o.customer_id,",
    "       SUM(l.quantity * l.unit_price_minor) AS total_minor,",
    "       COUNT(*) AS line_count",
    "FROM orders AS o",
    "JOIN order_lines AS l ON l.order_id = o.order_id",
    "WHERE o.tenant_id = $1",
    "  AND o.status = 'PAID'",
    "  AND o.paid_at >= $2",
    "  AND o.paid_at < $3",
    "GROUP BY o.customer_id",
    "ORDER BY o.customer_id",
  ].join(" ");

  const response = await db.query<RawAggregateRow>(
    sql,
    [tenantId, new Date(start).toISOString(), new Date(end).toISOString()]
  );

  return response.rows.map(decodeAggregateRow);
}
```

`QueryClient` là **interface minh họa**, không tự kết nối một database. Một adapter thật phải bảo đảm parameters được binding an toàn, trả đúng kiểu query result, xử lý lỗi và timeout, gắn quyền truy cập phù hợp, có giới hạn bộ nhớ cho số nhóm trả về.

### 19.3. Chú ý khi dùng `Date.parse` tại API

Ví dụ trên xác thực start/end là thời điểm parse được và so khoảng. Một API production cần quy định **định dạng bắt buộc** (ví dụ ISO 8601 UTC với `Z`), precision, timezone và upper bound của khoảng. `Date.parse` chấp nhận nhiều biểu diễn theo runtime, nên **không thay thế schema validator**.

### 19.4. Lưu ý về array size của GROUP BY

Truy vấn aggregate không đảm bảo trả ít rows nếu `customer_id` có cardinality rất lớn. 100 triệu orders với 50 triệu customers có thể trả hàng chục triệu groups; `response.rows.map(...)` vẫn gây memory pressure.

Cần biết **cardinality của output**, đặt limits/pagination/streaming hoặc chuyển sang một report store phù hợp. “Có GROUP BY” không tự nghĩa payload nhỏ.

## 20. Streaming kết quả lớn với bộ nhớ bị chặn

Khi query trả quá nhiều rows để giữ toàn bộ trong RAM, có thể dùng cursor/server-side streaming hoặc cơ chế tương đương của driver.

### 20.1. Mô hình đọc theo lô

```text
DB cursor / result set
    |
    | fetch batch <= 1000 rows
    v
Ứng dụng validate + transform
    |
    | write output có backpressure
    v
Network/file/next stage
    |
    | chỉ sau khi batch được xử lý
    v
Fetch batch kế tiếp
```

Mục tiêu:

- Peak memory tỷ lệ với **batch size + state tổng hợp cần giữ**, không phải tổng số rows.
- Consumer chậm làm producer giảm tốc độ (backpressure).
- Có thể dừng hẳn khi client hủy.
- Giữ transaction/snapshot phù hợp trong thời gian stream còn hoạt động.

### 20.2. Một vòng lặp TypeScript dùng nguồn stream trừu tượng

```typescript
type Source = AsyncIterable<LineRow>;

async function countValidLines(
  source: Source,
  onProgress: (count: bigint) => Promise<void>
): Promise<bigint> {
  let count = 0n;
  for await (const row of source) {
    if (
      typeof row.customer_id !== "string" ||
      !Number.isSafeInteger(row.quantity) ||
      row.quantity <= 0
    ) {
      throw new Error("Dữ liệu line không hợp lệ");
    }

    parseMinor(
      row.unit_price_minor,
      "row.unit_price_minor"
    );

    count++;

    if (count % 1000n === 0n) {
      await onProgress(count);
    }
  }
  return count;
}
```

Code trên chỉ mô tả một pipeline đọc theo stream. `Source` phải được adapter driver triển khai theo cơ chế cursor/stream được hỗ trợ. **Không được giả định** gọi `db.query("SELECT ...")` rồi dựng `AsyncIterable` từ mảng đã tải hết là streaming thật.

### 20.3. Có thể cần lưu state theo group

Một aggregation theo customer mà dữ liệu đến theo thứ tự tùy ý có thể cần `Map<customerId,partialSum>` cho mọi customer. Dù đọc cursor chỉ một hàng mỗi lần, bộ nhớ state có thể là \(O(G)\), với \(G\) số groups.

Có những hướng khác:

- Aggregate/group ở DB rồi stream groups.
- `ORDER BY customer_id`, thực hiện reduction liên tục từng nhóm và flush khi key đổi.
- Partition sang disk theo key, xử lý từng partition.
- Dùng bounded external sort/aggregation nếu cần.

**Streaming dữ liệu nguồn không đảm bảo O(1) memory cho mọi thuật toán.** Phải xét cả working set của phép tính.

### 20.4. Cursor giữ tài nguyên DB

Một cursor lớn có thể giữ transaction/session, ảnh hưởng pool connections hoặc giữ snapshot lâu. Khi client bỏ kết nối, phải hủy/đóng cursor và giải phóng resources. Nếu ứng dụng consumer chậm kéo dài nhiều phút, một phương án export/async job có thể phù hợp hơn truy vấn online.

## 21. Top-K, sắp xếp và window functions

Câu hỏi “10 khách hàng có tổng lớn nhất tháng” thường nên cân nhắc tính ngay trong DB:

```sql
SELECT
    o.customer_id,
    SUM(l.quantity * l.unit_price_minor) AS total_minor
FROM orders AS o
JOIN order_lines AS l
  ON l.order_id = o.order_id
WHERE o.tenant_id = $1
  AND o.status = 'PAID'
  AND o.paid_at >= $2
  AND o.paid_at < $3
GROUP BY o.customer_id
ORDER BY total_minor DESC, o.customer_id ASC
LIMIT 10;
```

Điểm đáng lưu ý:

- `ORDER BY total_minor DESC` thể hiện tiêu chí xếp hạng.
- `customer_id ASC` tạo tie-breaker xác định cho cùng tổng.
- `LIMIT 10` giảm output, nhưng DB có thể vẫn cần xét tất cả nhóm phù hợp.
- Nếu một customer có không có lines, inner join loại customer đó khỏi thống kê.
- Nếu tổng có currency hỗn hợp, query này sai nghiệp vụ; cần group theo currency hoặc conversion có contract.

### 21.1. Window function không thay thế mọi GROUP BY

Một yêu cầu khác: “Cho mỗi customer, lấy ba đơn thanh toán gần nhất”:

```sql
WITH ranked AS (
  SELECT
      o.order_id,
      o.customer_id,
      o.paid_at,
      ROW_NUMBER() OVER (
        PARTITION BY o.customer_id
        ORDER BY o.paid_at DESC, o.order_id DESC
      ) AS rank_no
  FROM orders AS o
  WHERE o.tenant_id = $1
    AND o.status = 'PAID'
)
SELECT order_id, customer_id, paid_at
FROM ranked
WHERE rank_no <= 3
ORDER BY customer_id, paid_at DESC, order_id DESC;
```

Window function bảo toàn các hàng để rank chúng, trong khi `GROUP BY` thường gộp thành một row per group. Cần kiểm tra query plan/index, vì xếp hạng theo nhiều partitions có thể tốn sort/memory.

### 21.2. Đừng dời cả triệu rows sang app chỉ để lấy Top 10

Nếu ranking chỉ dùng dữ liệu đã lưu và SQL biểu diễn đúng, DB có thể giảm network và object allocations đáng kể. Nếu ranking cần một policy phức tạp không có trong DB, có thể pushdown một **candidate filter** an toàn rồi rank trong app, miễn filter không loại những ứng viên có thể vào Top-K.

## 22. Pagination: OFFSET, keyset và sự thay đổi dữ liệu

Với kết quả lớn, API thường trả từng trang.

### 22.1. OFFSET có tradeoff

```sql
SELECT order_id, paid_at
FROM orders
WHERE tenant_id = $1
  AND status = 'PAID'
ORDER BY paid_at DESC, order_id DESC
LIMIT 50 OFFSET 100000;
```

Offset lớn có thể buộc database bỏ qua rất nhiều rows trước khi trả 50 rows, tùy plan. Khi dữ liệu được thêm/xóa giữa các page requests, offset cũng có thể gây trùng hoặc thiếu rows.

### 22.2. Keyset với composite ordering

Trang đầu:

```sql
SELECT order_id, paid_at
FROM orders
WHERE tenant_id = $1
  AND status = 'PAID'
  AND paid_at IS NOT NULL
ORDER BY paid_at DESC, order_id DESC
LIMIT 50;
```

Giả sử phần tử cuối có khóa `(lastPaidAt,lastOrderId)`. Trang tiếp:

```sql
SELECT order_id, paid_at
FROM orders
WHERE tenant_id = $1
  AND status = 'PAID'
  AND paid_at IS NOT NULL
  AND (paid_at, order_id) < ($2, $3)
ORDER BY paid_at DESC, order_id DESC
LIMIT 50;
```

Tuple comparison ở đây là cú pháp PostgreSQL; semantics đúng nhờ dùng **cùng thứ tự giảm dần** và so từ key cuối. Cần đảm bảo `order_id` duy nhất, `paid_at` non-NULL trong scope và có thể cân nhắc index phù hợp.

### 22.3. Keyset cũng không tự tạo snapshot lịch sử

Nếu `paid_at` hoặc `status` bị cập nhật giữa các request, rows có thể di chuyển qua ranh giới key. Muốn báo cáo tại **một phiên bản nhất quán**, phải dùng snapshot/temporal version hoặc một export job. Keyset pagination giảm vấn đề hiệu năng và một số kiểu skip/duplicate so với OFFSET, nhưng **không biến dữ liệu mutable thành bất biến**.

### 22.4. Cursor/token phải được kiểm tra

Nếu API gửi continuation token, token cần chứa/suy ra scope: tenant, filter, sort, last key, snapshot version và expiry theo policy. Không được tin token client tự gửi rằng nó có quyền đọc tenant khác. Khi token có tính nhạy cảm, cần ký hoặc bảo vệ tính toàn vẹn/xác thực theo mô hình bảo mật.

## 23. Materialized view và precomputation

Một báo cáo giống nhau được gọi hàng nghìn lần/giờ có thể không nên group toàn bộ dữ liệu gốc mỗi lần.

Có thể dùng:

- **Materialized view:** kết quả truy vấn được lưu, refresh theo policy.
- **Summary table:** dữ liệu tổng hợp được duy trì bởi jobs, triggers hoặc event consumers.
- **Cache theo key:** lưu kết quả trong thời gian nhất định với invalidation/TTL.
- **Warehouse/read replica:** tách workload phân tích khỏi OLTP primary.

### 23.1. Ví dụ bảng tổng hợp theo ngày

```sql
CREATE TABLE daily_customer_totals (
    tenant_id       text NOT NULL,
    report_day      date NOT NULL,
    customer_id     text NOT NULL,
    total_minor     numeric(30,0) NOT NULL
                    CHECK (total_minor >= 0),
    order_count     bigint NOT NULL
                    CHECK (order_count >= 0),
    source_revision bigint NOT NULL,
    PRIMARY KEY (tenant_id, report_day, customer_id)
);
```

**Đây là ví dụ schema của một read model**, chưa có logic cập nhật. Giá trị `total_minor` đúng chỉ khi producer xử lý đầy đủ orders, payment/reversal/refund theo định nghĩa thống kê và chọn đúng timezone của `report_day`.

### 23.2. Incremental update có rủi ro double count

Nếu event `OrderPaid` bị nhận hai lần mà consumer cộng hai lần, tổng bị nhân đôi.

Có thể yêu cầu:

- Event ID và deduplication.
- Revision sequence theo aggregate.
- Transaction hoặc outbox/inbox pattern.
- Rebuild-from-source và reconciliation định kỳ.
- Policy với late events, refunds và corrections.

**Một materialized result nhanh nhưng sai vẫn là một lỗi dữ liệu.**

### 23.3. Freshness là một phần của API contract

Report có thể là:

```text
asOfUtc:      2026-12-13T06:00:00Z
sourceOffset: 000012345
generatedAt:  2026-12-13T06:00:05Z
```

Những giá trị này minh họa metadata. Consumer cần biết báo cáo đang phản ánh **đến thời điểm hoặc offset nào**, không chỉ có amount.

Một use case yêu cầu số dư real-time không thể tự dùng cache cập nhật mỗi giờ mà không thay đổi hợp đồng.

### 23.4. Materialized view khác ordinary view

Một ordinary SQL view có thể là biểu diễn logic của query; một materialized view lưu dữ liệu kết quả. Cơ chế refresh, tính nhất quán, cách phục vụ reads và khả năng cập nhật đồng thời phụ thuộc DB/version. Không suy từ việc cùng tên “view” rằng chúng có cùng chi phí.

## 24. Caching kết quả và giới hạn nhất quán

Caching thường diễn ra **sau** khi DB đã tính hoặc sau app transformation.

### 24.1. Một cache key phải phản ánh semantics

Một báo cáo có thể phụ thuộc:

```text
tenantId
filterStartUtc
filterEndUtc
currency
reportPolicyVersion
authorizationScope
dataSnapshotVersion
```

Nếu cache key chỉ là `"revenue:today"`, rất dễ:

- Trả nhầm dữ liệu tenant.
- Trả kết quả theo timezone sai.
- Trả số tiền theo đơn vị khác.
- Trả kết quả trước khi chính sách thống kê thay đổi.
- Trả kết quả không còn hợp lệ sau corrections.

### 24.2. Cache invalidation phải có chiến lược

Có thể chọn:

- TTL với thỏa thuận độ trễ dữ liệu.
- Invalidation theo event/write.
- Versioned keys theo source revision/watermark.
- Explicit refresh.
- Materialization theo batch với phiên bản công bố.

Mỗi cách có failure modes. TTL không đảm bảo dữ liệu “mới nhất”; event invalidation có thể bị mất hoặc đến trễ; versioned keys cần dọn keys cũ.

### 24.3. Không cache data chưa kiểm tra authorization

Một service có thể cache **data theo tenant**, nhưng trước khi trả vẫn phải xác nhận caller hiện tại được phép truy cập tenant/scope đó. Ranh giới bảo mật không được bị tối ưu hóa mất đi.

## 25. CQRS và read models: thay vì lặp một join khổng lồ

Một ứng dụng có đường ghi phức tạp nhưng cần nhiều báo cáo đọc có thể tạo **read model** tối ưu cho truy vấn.

```mermaid
flowchart TD
    A["Domain command"] --> B["Transactional write model"]
    B --> C["Outbox / change stream"]
    C --> D["Idempotent projection"]
    D --> E["Read model / summary tables"]
    E --> F["Fast API queries"]
    B --> G["Rebuild/reconciliation path"]
    G --> E
```

Trong thiết kế này:

- **Write model** bảo vệ invariants của các giao dịch.
- **Read model** chuẩn bị projection theo nhu cầu truy vấn.
- **Projection** dùng event/CDC, có version, có thể tái dựng khi schema đổi.
- **Consumer** được thông báo hoặc chấp nhận **độ trễ cập nhật** giữa hai phía.

### 25.1. Không dùng CQRS chỉ vì một truy vấn chậm

Một index phù hợp hoặc sửa join fanout có thể giải quyết đơn giản hơn nhiều. CQRS thêm complexity về event ordering, idempotency, offsets, migrations, dual read và reconciliation.

Cần có bằng chứng workload thật sự đòi read model riêng, ví dụ aggregate đắt lặp lại nhiều lần, read-heavy và freshness policy cho phép.

### 25.2. Event projection không phải một phép SUM vô điều kiện

Nếu `OrderPaid` và `OrderRefunded` có semantics khác nhau, projector phải dùng state transition và idempotency. Nếu event đến trễ hoặc sai thứ tự, tổng phải được điều chỉnh đúng. Một câu `total += event.amount` không tự giải quyết mọi trường hợp.

## 26. Bảo mật tại ranh giới DB–ứng dụng

Quyết định “filter ở DB hay app?” đồng thời là quyết định về **phạm vi dữ liệu được phép rời storage**.

### 26.1. Parameterization không tùy chọn

Không làm:

```typescript
// Không an toàn: nối input vào SQL text.
const sql =
  "SELECT * FROM orders WHERE tenant_id = '" +
  tenantId +
  "'";
```

Nên:

```typescript
const sql =
  "SELECT order_id, status FROM orders WHERE tenant_id = $1";

const result = await db.query(sql, [tenantId]);
```

Bound parameters giúp tách dữ liệu khỏi cấu trúc câu lệnh. Nếu cần xây **dynamic column names, sort directions hoặc identifiers**, placeholders thông thường không dùng thay identifiers; phải dùng allowlist và quoting API phù hợp, không nối input tùy ý.

### 26.2. Tenant filtering và row-level security

Ở ứng dụng nhiều tenant, chỉ lọc `tenant_id` sau khi đã fetch rows là rủi ro lộ dữ liệu. Có thể dùng:

- Predicate `tenant_id = $1` trong mọi query có scope.
- DB role/privileges hạn chế.
- Row-level security khi DB hỗ trợ và triển khai đúng.
- Security tests với nhiều tenant.
- Audit để phát hiện query thiếu tenant scope.

**RLS không thay toàn bộ authorization**, và predicate trong SQL cũng không tự chứng minh user có quyền với tenantId do họ gửi. Policy auth phải ràng buộc caller với scope từ nguồn tin cậy.

### 26.3. Aggregation vẫn có thể lộ dữ liệu nhạy cảm

Trả tổng doanh thu theo một nhóm chỉ có một khách hàng có thể làm lộ chi tiết gián tiếp. Reporting cần xem privacy/minimum group size, masking, disclosure controls và rate limits khi phù hợp. Một query chỉ trả số không có nghĩa tự an toàn.

### 26.4. Logs và query plans

Không log toàn bộ SQL parameter values chứa PII hoặc secret vào hệ thống theo dõi không được phép. `EXPLAIN ANALYZE` và logs có thể chứa bảng, tên cột, giá trị hoặc metadata nhạy cảm; dùng môi trường/quyền phù hợp.

## 27. Chuyển tải CPU khỏi DB có phải luôn là tối ưu?

Không. Đặt một phép xử lý ở app có thể tiết kiệm DB CPU, nhưng khiến app tải hàng trăm MB qua network, cấp object và tính lại mỗi request.

### 27.1. Tài nguyên DB là tài nguyên dùng chung

DB thường có các giới hạn:

- Số connection/worker.
- Memory cho hash joins/sorts.
- Storage IOPS và buffer cache.
- Log/WAL/replication lag.
- Khả năng xử lý concurrent transactions.
- CPU/NUMA/bandwidth.

Đẩy toàn bộ phân tích nặng vào DB OLTP có thể làm write latency tăng, ảnh hưởng các đường quan trọng khác. **Có thể tốt hơn** khi đưa phân tích sang replica, warehouse hoặc batch service, nhưng mỗi lựa chọn thêm latency/staleness/cost.

### 27.2. Một số phép toán rẻ trong app nhưng đắt trong DB

Ví dụ data đã nằm trong app (được nhận từ API khác) và chỉ cần tính trung bình của 100 values; gửi chúng xuống DB rồi hỏi `AVG` tạo thêm round trip không đáng.

Mặt khác, data chỉ có trong DB và tổng hợp thành 1 row thì chuyển tất cả lên app chỉ để `reduce` thường không hợp lý.

**Đặt phép tính gần dữ liệu đang ở đâu**, nếu làm vậy không phá contract, bảo mật hoặc năng lực xử lý.

### 27.3. Hạn chế connection pool

Một app dùng quá nhiều concurrent small queries có thể làm DB pool cạn, tạo queue latency. Batch query và giới hạn concurrency ở app giúp giảm round trips, nhưng không được tạo một query khổng lồ vượt memory/timeout.

## 28. DOP ở tầng ứng dụng: object graph, SoA và xử lý batch

Nếu sau khi pushdown hợp lý vẫn cần xử lý một tập lớn trong ứng dụng, cách bố trí dữ liệu trong RAM trở nên quan trọng.

### 28.1. Object rows

```typescript
type PositionRow = Readonly<{
  entityId: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const positions: readonly PositionRow[] = [];
```

Thuận tiện cho code domain/DTO và từng record. Nhưng với kernel liên tục cập nhật hàng triệu positions, các object có thể gây overhead và truy cập nhiều field không cần.

### 28.2. SoA để quét các trường nóng

```typescript
type PositionColumns = Readonly<{
  ids: Int32Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function moveColumns(
  data: PositionColumns,
  dt: number
): void {
  const n = data.ids.length;
  if (
    data.x.length !== n ||
    data.y.length !== n ||
    data.vx.length !== n ||
    data.vy.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Invalid columns/dt");
  }

  // Mutation nội bộ: caller phải giữ owner độc quyền.
  for (let i = 0; i < n; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

Với SoA, mỗi cột dữ liệu nóng được duyệt theo chỉ số đều; kernel có thể dễ tận dụng cache/prefetch và một số môi trường có cơ hội vectorize. **Không khẳng định JavaScript JIT luôn tạo SIMD**. Vấn đề quan trọng là quyền sở hữu và mapping `ids[i]` ↔ `x[i]`/`vx[i]`.

### 28.3. Khi nào chuyển đổi representation đáng giá?

Nếu data đã được fetch thành objects, pack sang SoA có chi phí:

\[
T_{\mathrm{total}} =
T_{\mathrm{fetch}} + T_{\mathrm{decode}} +
T_{\mathrm{pack}} + F\cdot T_{\mathrm{kernel}} +
T_{\mathrm{project}}.
\]

SoA thường đáng cân nhắc nếu:

- Cùng batch được xử lý nhiều lượt.
- Kernel nóng chỉ dùng vài cột.
- Số phần tử đủ lớn.
- Có thể giữ packed layout làm nguồn sự thật trong một pha.
- Đo cho thấy locality/allocations là nút thắt.

Nếu chỉ tạo hai tổng số đơn giản một lần, có thể **để DB aggregate** thay vì fetch+pack+vectorize trong app.

### 28.4. Không dùng float để tối ưu phép tính tiền

`Float64Array` không biểu diễn mọi integer lớn chính xác. Các cột tiền có thể cần `BigInt64Array` **nếu** dữ liệu thuộc miền signed 64-bit và mọi phép toán kiểm soát overflow, hoặc giữ decimal strings/bigint/decimal library; không ép một dữ liệu tiền vô hạn miền vào float chỉ vì dễ SIMD.

### 28.5. ECS và stable ID

Nếu domain là simulation/ECS, query có thể đưa data vào archetype chunks. Thay đổi layout/compact làm dense row thay đổi; output DB/wire cần stable entity ID và version, không dùng `rowIndex` như khóa bền vững. Nếu serialize trong lúc ECS workers đang ghi/chuyển archetype, phải có barrier/snapshot để không trộn nhiều trạng thái.

## 29. Xử lý song song trong ứng dụng và quyền sở hữu dữ liệu

Một pipeline được tách theo batch có thể chuyển work sang nhiều worker:

```text
DB fetch → validate row/batch
      |
      v
Read-only snapshot
      |
      +→ Worker A xử lý IDs 0..999
      +→ Worker B xử lý IDs 1000..1999
      +→ Worker C xử lý IDs 2000..2999
      |
      v
Join/barrier → merge/projection → publish
```

Điều kiện cần:

- Input không bị ghi khi workers đang đọc.
- Output buffers có **dải ghi độc quyền**.
- Không worker nào tự sửa index/mapping chung không đồng bộ.
- Partial reductions được merge theo hợp đồng số học và thứ tự.
- Không publish kết quả một phần khi worker thất bại.

### 29.1. Một SQL query nhiều workers khác một batch nhiều app workers

DBMS cũng có parallel execution engine của riêng nó. Khi cùng một aggregate có thể chạy parallel ở DB, chuyển nó sang app không tự có thêm lợi ích. So sánh toàn chi phí, CPU contention của cả hai bên và băng thông.

### 29.2. Tách compute khỏi I/O/side effects

Nếu mỗi worker gọi thêm một API để tính discount, các worker có thể bị rate limit hoặc tạo thứ tự side effect khó kiểm soát. Nên:

- Lấy những external facts có version/consistency trước pha tính nếu hợp lý.
- Chạy kernel thuần trên snapshot.
- Commit/publish kết quả tại coordinator.
- Tách retry/idempotency của side effects khỏi phép tính.

### 29.3. False sharing không giống data race

Hai workers ghi hai ô khác nhau có thể đúng về logic nhưng cùng cache line, tạo coherence traffic (false sharing). Nếu ghi cùng ô mà không đồng bộ phù hợp, đó lại là lỗi race. Không dùng padding thay thế thiết kế owner/synchronization.

## 30. Khi dữ liệu đến từ nhiều cơ sở dữ liệu hoặc dịch vụ

Một database có thể có dữ liệu đơn hàng; một service khác có tỷ giá, một hệ thống thứ ba có phân loại khách hàng.

Một query SQL ở một DB **không nhất thiết** có thể join ba nguồn với consistency như một transaction. Có thể dùng:

- Đồng bộ dữ liệu về một read model/warehouse theo version.
- Federated query engine, nếu hệ có hỗ trợ và phù hợp.
- Batch lookup theo ID để tránh N+1 cross-service.
- App orchestrator giữ snapshot/version/timing cho các nguồn.
- Event-driven materialization với eventual consistency rõ.

### 30.1. Mỗi nguồn cần mốc thời gian

Một report có thể mang metadata:

```text
ordersSnapshot:   revision 11235
fxRatesVersion:   rate-set-2026-12-13
customerSegment:  segment-model-v7
generatedAtUtc:   2026-12-13T07:30:00Z
```

Các giá trị chỉ là minh họa. Nếu không ghi policy version và “as of” của nhiều nguồn, hai lần chạy báo cáo có thể cho kết quả khác nhưng khó giải thích tại sao.

### 30.2. Join ngoài DB cần kiểm tra cardinality

Một hash join trong ứng dụng:

```text
customerId → segment
orderId → orders
```

phải xác định key uniqueness, missing matches, nullability và số output rows. Nếu API trả hai segment records cùng customerId, một join one-to-one tưởng tượng có thể nhân đôi tổng doanh thu giống SQL join fanout.

### 30.3. Snapshot giữa các nguồn thường không tự có

Hai service không chia sẻ transaction nên không tự đảm bảo “cùng thời điểm”. Cần một consistency contract được người dùng chấp nhận, watermark/coordinated snapshot, hoặc output ghi rõ độ trễ/staleness.

## 31. Kiểm thử tính tương đương giữa SQL và ứng dụng

Trước khi tuyên bố “đẩy SUM vào DB không đổi nghĩa”, hãy lập **correctness oracle** độc lập với benchmark.

### 31.1. Fixture nhỏ, kết quả tính tay

Giả sử một tenant có:

```text
Orders:
  O1, C1, PAID
  O2, C1, PAID
  O3, C2, PENDING
  O4, C2, PAID

Lines:
  O1: 2 × 100 = 200
  O1: 1 × 300 = 300
  O2: 1 × 200 = 200
  O3: 9 × 999 = 8991  (PENDING, loại)
  O4: 3 × 50  = 150
```

Kết quả theo công thức gross paid lines:

```text
C1 total = 700; line_count = 3
C2 total = 150; line_count = 1
```

`line_count` đếm ba **line rows** của C1, không phải số lượng unit bán (2+1+1=4), cũng không phải số orders (2). Cần kiểm thử rằng SQL và `aggregateRows` trả **cùng ý nghĩa**.

### 31.2. Các trường hợp góc cần thử

- Tenant không có orders → output rỗng hay tổng 0? Hợp đồng phải nêu rõ.
- Order không có lines → inner join loại khỏi thống kê; có chấp nhận không?
- Hai lines có cùng amount → không được dùng `SUM(DISTINCT ...)`.
- Nhiều payments/events → không được nhân join rows.
- `NULL` hoặc status không hỗ trợ → reject, exclude hay quarantine?
- Start/end biên đúng `[start,end)`.
- Timestamp có offset khác nhưng cùng instant.
- Customer ID có Unicode/case khác.
- Giá trị tiền vượt giới hạn số nguyên an toàn của JavaScript.
- Cùng customer có nhiều orders, nhiều tenants.
- Updates đồng thời trong khi app chạy hai queries.
- Ties trong ranking, pagination keyset.
- Result streaming bị hủy hoặc lỗi giữa chừng.
- Dữ liệu nhiều currency, refunds/corrections nếu domain hỗ trợ.

### 31.3. Test SQL bằng database thật, không chỉ mock

Mock `QueryClient` giúp unit-test decoder và application policy, nhưng không chứng minh SQL join/NULL/isolation/index behavior đúng. Với các tính năng phụ thuộc PostgreSQL như `numeric`, `timestamptz` và tuple comparisons, nên có integration tests trên một PostgreSQL tương thích với môi trường đích.

Không chạy integration test làm thay đổi production data.

### 31.4. Một test TypeScript cho phép tổng trong ứng dụng

```typescript
import { strict as assert } from "node:assert";

const lines: readonly LineRow[] = [
  { customer_id: "C1", quantity: 2, unit_price_minor: "100" },
  { customer_id: "C1", quantity: 1, unit_price_minor: "300" },
  { customer_id: "C1", quantity: 1, unit_price_minor: "200" },
  { customer_id: "C2", quantity: 3, unit_price_minor: "50" },
];

const totals = aggregateRows(lines);

assert.deepEqual(totals, [
  { customerId: "C1", totalMinor: 700n, lineCount: 3 },
  { customerId: "C2", totalMinor: 150n, lineCount: 1 },
]);

assert.throws(
  () => aggregateRows([
    { customer_id: "C1", quantity: 1, unit_price_minor: "1.5" },
  ]),
  /unit_price_minor/
);
```

Test sử dụng `LineRow`/`aggregateRows` của phần 12. Đặt các đoạn ví dụ cùng module TypeScript sẽ tạo được bộ test cho application reducer, nhưng vẫn cần integration test riêng cho DB.

## 32. Benchmark có đối chứng và không giấu phần chi phí khó chịu

### 32.1. Những phương án cần so

A. **DB aggregate:** SQL filter+join+group, trả 10–1000 rows, app chỉ validate/format.

B. **App aggregate:** SQL trả line rows đã filter/join, app decode và aggregate bằng `bigint`.

C. **Hybrid:** DB filter/projection hoặc preaggregate theo nhóm phù hợp; app chạy domain rules và result projection.

D. **Precomputed read model:** query summary đã materialize với freshness contract được công bố.

### 32.2. Đặt cùng yêu cầu đúng đắn

Không được so:

- A có tenant filter, B không.
- A cộng numeric chính xác, B cộng Number có thể làm tròn.
- A query chỉ 10 khách, B query 1.000 khách.
- A lấy snapshot, B ghép hai queries ở hai thời điểm.
- A tính doanh thu gross, B trừ refund.
- A có cache nóng, B chạy cold không ghi nhận.

Mọi phương án phải trả **cùng kết quả nghiệp vụ** hoặc ghi rõ chất lượng/freshness khác nhau.

### 32.3. Bộ chỉ số

| Chỉ số | Giúp trả lời |
| --- | --- |
| End-to-end p50/p95/p99 | Người dùng phải chờ bao lâu? |
| DB execution time | Bao nhiêu thời gian thật sự chạy query? |
| DB CPU/IO/locks | Có ảnh hưởng writers/requests khác không? |
| Rows read / rows returned | Selectivity, fanout và aggregation |
| Wire bytes | Network payload thực |
| Network round trips | N+1 hoặc request overhead |
| App allocations / GC | Decode objects có gây pressure không? |
| App CPU / peak heap | App đang chịu bao nhiêu công việc? |
| DB temp spill/hash memory | Group/sort có vượt memory không? |
| Pool wait / concurrent QPS | Bottleneck connection và throughput |
| Correctness mismatches | Tối ưu có đổi ngữ nghĩa không? |
| Report freshness | Data đang cũ đến mức nào? |

### 32.4. Chạy nhiều workload và phân bố dữ liệu

Nên thử:

- 1.000 / 100.000 / 10.000.000 line rows.
- 1 / 100 / 100.000 customers (khác cardinality output).
- Một tenant lớn và nhiều tenant nhỏ.
- Filter selectivity 0,01% / 10% / 90%.
- Data gần cache vs data lớn hơn cache.
- Đường request đơn và nhiều request đồng thời.
- Line count lệch mạnh ở một vài orders.
- Memory budget khác nhau.
- Vùng thời gian báo cáo dài/ngắn.

**Không tự kết luận một benchmark microsecond có thể thay cho tải production**. Sự lựa chọn cần dựa trên workload đại diện.

### 32.5. Cách thiết kế phép đo

1. Chuẩn bị fixture/golden results được duyệt.
2. Warm-up và chạy nhiều lượt với các params có cardinality khác nhau.
3. Ghi SQL/params đã được redact và JDK/Node/DB version/config phù hợp.
4. Thu database plans ở môi trường thử nghiệm cho phép.
5. Ghi network bytes, rows, app allocations và wall-clock.
6. Đổi thứ tự A/B qua các lượt để giảm bias cache warming.
7. So các percentile và độ phân tán, không chỉ một thời gian.
8. Kiểm tra tác động lên **hệ thống khác cùng dùng DB**.
9. Chọn phương án đạt correctness, security, SLO và ngân sách tài nguyên.

## 33. Tính điểm hòa vốn bằng ví dụ giả định

Giả sử:

- DB aggregate tốn **40 ms** ở database, trả ít dữ liệu, app decode **2 ms**.
- App aggregate yêu cầu DB đọc/filter trả rows mất **18 ms**, transfer **40 ms**, decode+compute **25 ms**.
- Cả hai cùng có fixed round-trip **5 ms** trong môi trường minh họa.

Khi đó:

\[
T_{\mathrm{DB}}=5+40+2=47\text{ ms}.
\]

\[
T_{\mathrm{app}}=5+18+40+25=88\text{ ms}.
\]

Trong mô hình, DB pushdown nhanh hơn 41 ms/request.

Nhưng nếu DBA báo query aggregate đó tiêu tốn nhiều CPU/temporary disk, làm OLTP queue latency tăng ở tải cao, có thể phải xét lại phương án: đọc từ replica/warehouse, materialized view, incremental aggregation hoặc phân tải.

### 33.1. Tính toán byte để tránh kết luận dựa vào cảm giác

Giả sử sau filter còn 100.000 rows, mỗi row encoded 80 byte:

\[
100{,}000\times80
=8{,}000{,}000\text{ byte}\approx8\text{ MB (thập phân)}.
\]

Với đường truyền hữu dụng lý tưởng 100 MB/s và bỏ qua overhead:

\[
T_{\mathrm{transfer,min}}\approx 8/100
=0.08\text{ s}=80\text{ ms}.
\]

Thời gian thực phụ thuộc protocol, latency, contention, encoding, compression và connection behavior. Con số **80 ms chỉ là phép chia theo giả định**, không phải đo đạc.

Nếu DB giảm output xuống 100 rows × 80 bytes = 8 KB, thời gian network phần payload có thể giảm mạnh. Nhưng query runtime và các round trips vẫn còn.

### 33.2. Cần tính cả repeated queries

Một query rất đắt chạy 10.000 lần/giờ có thể đáng làm materialized/incremental read model hơn chạy lại mỗi lần. Nếu đầu ra thay đổi sau từng write và cần real-time, precomputation cần update/invalidation cost; không thể coi caching là miễn phí.

## 34. Chọn ranh giới bằng một quy trình có thứ tự

Trước khi tối ưu code, có thể đi theo trình tự:

1. **Định nghĩa đúng kết quả:** entity nào, đơn vị, thời gian, status, refunds, currency, null behavior?
2. **Xác định nguồn dữ liệu authoritative:** DB nào, phiên bản nào, cập nhật theo transaction nào?
3. **Xác định lượng dữ liệu:** rows đọc, rows trả, bytes, số nhóm, joins cardinality.
4. **Giữ bảo mật gần nguồn:** tenant predicates/row policy, không fetch dữ liệu không được phép.
5. **Đẩy filter và projection an toàn:** giảm sớm bytes, nhưng giữ cột cần cho bất biến.
6. **Đẩy join/aggregation khi semantics phù hợp:** không làm mất thông tin mà app còn cần.
7. **Để domain rules chuyên dụng ở app:** nhận values đã validate và có version, không kéo cả bảng vô cớ.
8. **Xử lý consistency:** một query, một transaction, watermark, read model hay export snapshot?
9. **Chọn representation trong RAM:** objects cho domain nhỏ; SoA/chunks nếu kernel nóng có bằng chứng.
10. **Đặt giới hạn tài nguyên:** max rows, batch size, query timeouts, app memory, DB QPS.
11. **Đối soát kết quả và benchmark:** cùng fixture/contract, đo end-to-end và ảnh hưởng hệ thống.
12. **Quan sát sau triển khai:** query plans thay đổi theo data growth; đo lại khi volume/tenant distribution thay đổi.

Đây là một **quy trình ra quyết định**, không phải một khẳng định SQL luôn nên thắng app code.

## 35. Những ngộ nhận thường gặp

**“Cơ sở dữ liệu luôn tính nhanh hơn ứng dụng.”** Không. Logic specialized, dữ liệu đã ở app, tải DB hoặc UDF có thể làm hướng khác tốt hơn.

**“Ứng dụng luôn linh hoạt hơn nên cứ SELECT * rồi tính.”** Không. Network, decoding/GC và rủi ro lộ dữ liệu có thể rất lớn.

**“GROUP BY sẽ luôn trả ít rows.”** Không. Nếu grouping key gần như unique, số groups vẫn gần số rows.

**“Có index thì query chắc chắn dùng index.”** Không. Optimizer chọn plan theo thống kê/cost, và index có maintenance overhead.

**“ORDER BY không cần vì có primary key.”** Không. Query output order cần explicit ORDER BY khi người dùng phụ thuộc thứ tự.

**“JOIN giúp tránh N+1 nên JOIN càng nhiều bảng càng tốt.”** Không. Hai quan hệ 1:N có thể nhân bản số dòng theo tích cardinality.

**“SUM(DISTINCT amount) sửa được mọi lỗi double-count.”** Không. Nó còn loại các dòng khác ID nhưng có amount bằng nhau.

**“COUNT(*) sau join là số orders.”** Không. Nó đếm joined rows; đơn vị đếm phải được định nghĩa.

**“SQL NULL giống JavaScript null.”** Không hoàn toàn; SQL có three-valued logic và aggregation semantics khác.

**“JavaScript Number cộng tiền từ NUMERIC là luôn chính xác.”** Không. Cần decimal/integer string và kiểu tính phù hợp.

**“Chuyển SQL sang app không đổi kết quả vì biểu thức toán giống nhau.”** Không khi có collation, timezone, null, precision, overflow, float order hoặc error policy.

**“Một câu SELECT và hai câu SELECT trả cùng snapshot.”** Không mặc định; phụ thuộc transaction/isolation và thời điểm.

**“Streaming cursor luôn O(1) memory.”** Không nếu phép tính phải giữ state của hàng triệu groups hoặc driver đã materialize toàn bộ.

**“Keyset pagination tạo snapshot bất biến.”** Không. Nó không chặn rows bị cập nhật và di chuyển giữa các trang.

**“Materialized view luôn real-time.”** Không. Phải nêu refresh/freshness semantics và update/reconciliation.

**“Cache với TTL tự an toàn giữa tenants.”** Không. Key và authorization phải chứa đúng scope.

**“Chạy aggregate trên DB không thể lộ dữ liệu riêng tư vì chỉ trả một số.”** Không. Aggregate nhóm quá nhỏ có thể tiết lộ gián tiếp.

**“Đưa dữ liệu từ DB vào SoA sẽ tự vectorize và nhanh hơn.”** Không. Pack/copy và workload còn quyết định, JIT không bảo đảm SIMD.

**“Thêm nhiều app workers giảm mọi nghẽn.”** Không. DB, network, DRAM bandwidth và scheduler có thể đã bão hòa.

**“Tối ưu chỉ cần EXPLAIN một lần.”** Không. Cần benchmark nhiều workload và kiểm tra kết quả đúng, độ phân tán và ảnh hưởng lên workload khác.

## 36. Checklist thực tế

| Câu hỏi | Điều cần kiểm tra |
| --- | --- |
| **Ý nghĩa** | Tổng nào, đơn vị nào, currency, refunds, null, timezone? |
| **Scope** | Tenant/authorization đã kiểm tra trước query? |
| **Nguồn sự thật** | DB table, read model hay external service? |
| **Snapshot** | Query/transaction/version nào đảm bảo consistency? |
| **Predicate** | Filter có pushdown được và dùng index hợp lý? |
| **Projection** | Chỉ cột cần thiết, có giữ ID/revision cho mapping? |
| **Join** | Cardinality, one-to-many và fanout đã tính? |
| **Aggregate** | Đơn vị đếm, SUM/COUNT/NULL và kiểu số đã đúng? |
| **Ordering** | Có ORDER BY và tie-breaker khi cần? |
| **Pagination** | Keyset/offset, snapshot version, token scope rõ? |
| **Driver** | Numeric, bigint, timestamp đang decode thành kiểu nào? |
| **Biên app** | DTO validation, exact money, ownership, error policy? |
| **Streaming** | Driver thật có cursor; có backpressure/cancel/cleanup? |
| **Bảo mật** | Parameters, least privilege, tenant isolation, privacy? |
| **Tải DB** | Query CPU/IO/index/locks/pool, ảnh hưởng OLTP khác? |
| **Bộ nhớ app** | Rows returned, allocation/GC, group cardinality, peak heap? |
| **Cache/read model** | Freshness, invalidation, idempotency, reconciliation? |
| **Kiểm thử** | Golden results, duplicates, NULL, huge numbers và concurrency? |
| **Benchmark** | Plans, transfer bytes, p95/p99, QPS, end-to-end? |
| **Vận hành** | Timeout, resource budget, rollback và observability? |

## 37. Bài tập thực hành

### Bài tập 1: Xác định nơi nên tính

Một bảng có 20 triệu orders, API chỉ cần số orders `PAID` của một tenant trong ngày.

**Yêu cầu:** Đề xuất query/pipeline và giải thích vì sao không nên chuyển 20 triệu orders sang app chỉ để đếm.

**Gợi ý:** DB `WHERE tenant_id/status/time` rồi `COUNT(*)`. Định nghĩa timezone của ngày, snapshot và điều kiện index.

### Bài tập 2: Projection

Một bảng có cột `metadata_json` lớn, nhưng API chỉ trả order ID và trạng thái.

**Yêu cầu:** So `SELECT *` với `SELECT order_id,status` về payload và khả năng đọc; nêu trường nào vẫn cần cho tenant authorization.

**Gợi ý:** Filter tenant ở DB, project tối thiểu dữ liệu cần thiết.

### Bài tập 3: N+1

Một danh sách 500 orders, mỗi order được truy vấn lines riêng.

**Yêu cầu:** Tính số query nếu có một query lấy orders và một query/đơn; đề xuất batch query.

**Gợi ý:** 501 queries; dùng join hoặc `WHERE order_id = ANY($1::text[])` theo batch có giới hạn.

### Bài tập 4: Join fanout

Một order có 2 lines và 3 payments.

**Yêu cầu:** Nếu join thẳng cả hai bảng, có thể có bao nhiêu joined rows và tổng lines bị nhân mấy lần? Viết hướng sửa.

**Gợi ý:** 6 joined rows; mỗi line lặp 3 lần. Aggregate các quan hệ riêng theo order ID rồi join summaries.

### Bài tập 5: COUNT semantics

Một customer có 3 lines thuộc 2 orders; tổng quantity là 7.

**Yêu cầu:** Phân biệt `COUNT(*)`, `COUNT(DISTINCT order_id)` và `SUM(quantity)` trong joined line rows.

**Gợi ý:** Lần lượt 3, 2, 7 trong dữ liệu đã nêu.

### Bài tập 6: NULL

Một bảng có các giá trị `[10, NULL, 20]`.

**Yêu cầu:** So `COUNT(*)`, `COUNT(amount)`, `SUM(amount)` và `COALESCE(SUM(amount),0)`. Nếu tập rỗng thì sao?

**Gợi ý:** 3, 2, 30, 30; trên tập rỗng COUNT=0, SUM=NULL và COALESCE=0.

### Bài tập 7: Tiền và JSON number

DB có `numeric` chính xác lớn hơn `Number.MAX_SAFE_INTEGER`.

**Yêu cầu:** Viết đường chuyển từ SQL result tới DTO JSON không mất độ chính xác. Vì sao không parse bằng `Number`?

**Gợi ý:** Driver string → validate decimal → `bigint` hoặc decimal library → DTO decimal string.

### Bài tập 8: Timestamp biên

API báo cáo doanh thu theo ngày địa phương ở một múi giờ có DST.

**Yêu cầu:** Vì sao không nên lọc `paid_at::date = 'YYYY-MM-DD'` một cách không kiểm soát? Thiết kế ranh giới UTC `[start,end)`.

**Gợi ý:** Chuyển ngày địa phương thành hai instant tương ứng theo timezone cụ thể; ngày có thể không dài đúng 24 giờ ở khu vực có DST.

### Bài tập 9: Top-K

Cần top 10 customers có doanh thu cao nhất.

**Yêu cầu:** Viết cấu trúc SQL group/order/limit với tie-breaker. Khi nào có thể phải giữ rows ở app?

**Gợi ý:** `GROUP BY customer_id ORDER BY SUM(...) DESC, customer_id ASC LIMIT 10`; nếu ranking dựa vào policy ngoài DB, giữ dữ liệu đầu vào cần thiết.

### Bài tập 10: Materialized report

Một report có 1.000 request/giờ nhưng dữ liệu chỉ cần chính xác đến cuối giờ trước.

**Yêu cầu:** Đề xuất materialized/summary table, metadata freshness và cách tránh double count events.

**Gợi ý:** Source offset, asOf timestamp, idempotent projector, reconciliation và policy late events.

### Bài tập 11: Consistency của hai queries

Query A lấy orders, query B lấy lines, giữa hai query một order bị sửa.

**Yêu cầu:** Nêu một tình huống kết quả bị pha trộn và phương án bảo đảm snapshot hợp lệ.

**Gợi ý:** Dùng một query phù hợp hoặc transaction/snapshot theo isolation đúng; cần xem database-specific semantics.

### Bài tập 12: Keyset

Kết quả order theo `paid_at DESC, order_id DESC`. Bạn đã thấy key cuối của trang là `(T, O42)`.

**Yêu cầu:** Viết predicate lấy trang sau và giải thích việc rows bị cập nhật làm snapshot sai ra sao.

**Gợi ý:** PostgreSQL tuple `(paid_at,order_id) < ($T,$O42)`, kèm cùng ORDER BY; nếu cần consistency, dùng mốc phiên bản.

### Bài tập 13: Streaming và số groups

Một stream có 10 triệu lines thuộc 8 triệu customers khác nhau.

**Yêu cầu:** Tại sao `AsyncIterable` không làm application aggregation tự O(1) memory? Đề xuất xử lý khác.

**Gợi ý:** Map partial per customer lên đến 8 triệu entries. Có thể push aggregation xuống DB hoặc sort/partition để flush groups.

### Bài tập 14: Bảo mật nhiều tenant

Một endpoint nhận `tenantId` từ query string, chạy `SELECT *` không filter rồi loại rows trong JavaScript.

**Yêu cầu:** Chỉ ra hai lỗi lớn; thiết kế đường query/authorization tốt hơn.

**Gợi ý:** Query có tenant predicate và parameter binding; caller phải được authorize cho tenant ấy.

### Bài tập 15: SoA sau query

Một worker nhận 100.000 position rows rồi chạy 500 frame cập nhật vị trí.

**Yêu cầu:** Khi nào pack SoA có thể đáng giá? Những ánh xạ và nguyên tắc ownership nào phải giữ?

**Gợi ý:** Tái sử dụng layout nhiều lượt, giữ `id[i]` với các cột; update theo chunk disjoint, publish snapshot ở barrier.

### Bài tập 16: Đo hòa vốn

DB aggregate + decode tốn 47 ms. App aggregate theo đường query/fetch/compute tốn 88 ms.

**Yêu cầu:** Chênh lệch thời gian request là bao nhiêu? Vì sao vẫn phải xem DB utilization dưới concurrency?

**Gợi ý:** 41 ms/request ở mô hình; DB có thể là shared bottleneck khiến throughput/p99 của toàn hệ tệ đi.

### Bài tập 17: Kiểm tra exact sum

Fixture có C1 với lines `2×100`, `1×300`, `1×200` và C2 với `3×50`.

**Yêu cầu:** Tính per-customer totals và số lines; viết unit test trên reducer rồi integration test cho SQL.

**Gợi ý:** C1 = 700, 3 lines; C2 = 150, 1 line. Không nhầm sum quantity với line count.

### Bài tập 18: Caching có version

Một cache dùng key `"revenue:today"` cho tất cả users.

**Yêu cầu:** Thiết kế cache key tốt hơn, đề xuất freshness policy và quyền truy cập tối thiểu.

**Gợi ý:** Tenant, time range, currency, report policy version, authorization scope và snapshot/watermark.

### Bài tập 19: Truy vấn nhiều nguồn

Orders ở PostgreSQL, FX rates ở service khác, customer segments được tính theo model V3.

**Yêu cầu:** Thiết kế pipeline và metadata source version cần kèm theo; giải thích vì sao không thể gọi nó là một DB transaction duy nhất.

**Gợi ý:** Đưa dữ liệu về versioned read model hoặc orchestrate theo snapshots/watermarks của từng nguồn, công bố consistency contract.

### Bài tập 20: Lựa chọn tối ưu theo mục tiêu

Hai phương án:
- A trả report trong 50 ms nhưng tăng DB CPU 70% khi QPS cao.
- B trả report trong 65 ms nhưng chuyển 60% công việc sang read replica/warehouse mà freshness chấp nhận được.

**Yêu cầu:** Chọn cách đánh giá, không chỉ nhìn thời gian một request. Cần đo thêm gì?

**Gợi ý:** DB contention, QPS, p95/p99 của các workload quan trọng, replication lag, chi phí vận hành và freshness SLO.

## 38. Ghi nhớ

**Ranh giới tính toán giữa DB và ứng dụng là quyết định về dữ liệu, đúng đắn và phân bổ tài nguyên**, không phải cuộc thi xem viết SQL hay viết vòng lặp tiện hơn.

Những nguyên tắc cần ghi nhớ:

1. **Định nghĩa nghĩa dữ liệu trước:** đơn vị tiền, trạng thái, thời gian, tenant, NULL và identity quyết định phép tính nào là đúng.
2. **Lọc và chọn cột sớm khi an toàn:** predicate/projection pushdown thường giảm network và allocation, đồng thời giúp bảo vệ data scope.
3. **Kiểm soát cardinality:** JOIN 1:N có thể nhân rows; COUNT/SUM phải tính đúng đơn vị nghiệp vụ.
4. **Để DB làm việc nó được thiết kế để làm tốt:** join/aggregate/sort/rank gần storage, khi plan và workload xác nhận có lợi.
5. **Để ứng dụng xử lý domain chuyên dụng:** nhận tập dữ liệu đã giới hạn/validate, dùng transformations rõ contract và test.
6. **Giữ precision:** SQL numeric và JavaScript Number khác nhau; tiền cần decimal/integer exact, time/collation/NULL phải được so semantics.
7. **Đảm bảo snapshot phù hợp:** một query, nhiều queries, streaming và read model có guarantees khác nhau.
8. **Giới hạn tài nguyên:** streaming, batch, cache, indexes và materialization đều có chi phí và cách thất bại riêng.
9. **Không quên bảo mật:** tenant filter/authorization và parameter binding là yêu cầu correctness và security, không phải tối ưu phụ.
10. **Đo toàn đường đi:** DB CPU/IO, wire bytes, app allocations/GC, p95/p99, concurrency và freshness mới cho biết phương án tốt hơn.

Trong **DATA_ORIENTED_PROGRAMMING**, SQL operator, domain objects, SoA, ECS chunks, batch và SIMD chỉ là **những công cụ biểu diễn và xử lý**. Thiết kế mạnh nhất thường đặt phép tính **gần dữ liệu cần thiết**, chuyển **ít dữ liệu đủ nghĩa**, giới hạn trạng thái mutable, giữ định danh và những bất biến quan trọng, rồi xác minh bằng kiểm thử và benchmark trên workload thực tế. Nhờ vậy, ta có thể thay query plan, ngôn ngữ hay memory layout mà không đánh đổi tính đúng đắn của dữ liệu được công bố.


