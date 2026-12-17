# Tối ưu join, tổng hợp và xử lý dữ liệu lệch

## Mục tiêu học tập

Trong pipeline dữ liệu, một câu SQL đúng cú pháp và cho kết quả đúng trên vài nghìn dòng có thể trở nên rất chậm khi chạy trên hàng trăm triệu bản ghi. Các nguyên nhân thường không nằm ở tốc độ CPU thuần túy mà ở **khối lượng dữ liệu phải đọc, dữ liệu trao đổi giữa các worker (shuffle), số dòng phát sinh sau join và mức phân bố không đều của khóa**.

Bài này thuộc chương **Hiệu năng và chi phí** của module **DATA_ENGINEERING**. Trong bối cảnh thiết kế warehouse/lakehouse, thu thập và biến đổi batch hoặc thời gian thực, điều phối job, kiểm tra chất lượng, lineage và vận hành với dbt, Spark cùng các công cụ DataOps, mục tiêu tối ưu không chỉ là chạy nhanh mà còn **giữ đúng kết quả nghiệp vụ, đáp ứng SLA và giảm chi phí vận hành đo được**.

Sau bài học, người học có thể:

1. Đọc kế hoạch thực thi và các chỉ số runtime để phân biệt nghẽn I/O, shuffle, join cardinality, skew và spill.
2. Chọn hướng tối ưu join: lọc/chọn cột sớm, kiểm soát tính duy nhất, broadcast khi phù hợp, sử dụng thống kê và điều chỉnh bố cục dữ liệu.
3. Tối ưu phép tổng hợp bằng pre-aggregation, partial aggregation và phân rã biểu thức nhưng không làm sai `COUNT DISTINCT`, `AVG` hay các quy tắc nghiệp vụ.
4. Phát hiện **data skew**, xử lý hot key bằng Adaptive Query Execution (AQE), tách nhánh hoặc salting có kiểm chứng.
5. So sánh phương án theo runtime, shuffle, tài nguyên, kết quả, SLA và chi phí trên cùng điều kiện thử.
6. Thiết kế kiểm thử đúng đắn và quy trình triển khai an toàn cho dbt, Spark batch và luồng streaming.

## 1. Tình huống xuyên suốt: doanh thu theo ngày và vùng

Giả định một nền tảng thương mại điện tử có:

- `silver.orders`: **12 triệu đơn đã thanh toán** trong một tháng, mỗi `order_id` duy nhất; gồm `order_id`, `customer_id`, `order_date` đã chuẩn hóa theo múi giờ nghiệp vụ, `amount_cents` là số nguyên theo đơn vị nhỏ nhất của một đồng tiền.
- `silver.dim_customer_current`: khoảng **2 triệu dòng**, có **tối đa một dòng trên mỗi `customer_id`**; chứa `customer_id` và `region`. Khóa `GUEST` được ánh xạ sang vùng `UNKNOWN`.
- Trong 12 triệu đơn, **3 triệu đơn (25%)** có `customer_id = 'GUEST'`; các đơn còn lại phân tán trên nhiều customer.
- Sản phẩm cần xuất là `gold.daily_revenue_by_region`: một dòng trên mỗi cặp `(order_date, region)`, gồm `order_count` và `daily_revenue` ở đơn vị tiền chính.

Các số liệu trên là **dữ kiện minh họa cho bài học**, không phải thống kê thực tế. Ta giả định bảng dimension đã kiểm chứng tính duy nhất và bài toán không có nhiều đồng tiền, hoàn tiền hay lịch sử đổi vùng. Khi các giả định này không còn đúng, thuật toán và phép đối soát phải được điều chỉnh.

Luồng dữ liệu:

```mermaid
flowchart LR
    O["silver.orders<br/>12 triệu dòng"] --> J["JOIN theo customer_id"]
    C["dim_customer_current<br/>~2 triệu dòng"] --> J
    J --> A["GROUP BY order_date, region"]
    A --> G["gold.daily_revenue_by_region"]
    G --> B["BI / consumer"]
```

Một phép join/tổng hợp không được tối ưu có thể gặp ba vấn đề cùng lúc:

1. Quét quá nhiều file/partition hoặc kéo nhiều cột không cần.
2. Shuffle hàng triệu dòng để join rồi tiếp tục shuffle để tổng hợp.
3. Khóa `GUEST` dồn hàng triệu dòng vào ít task, khiến một vài task chạy lâu trong khi các worker khác nhàn rỗi.

Mục tiêu là cải thiện runtime và chi phí mà vẫn giữ tổng số đơn, tổng tiền, nhóm vùng và dữ liệu của consumer chính xác.

## 2. Mô hình tư duy: tối ưu công việc, không chỉ câu lệnh

Thời gian một job phân tán phụ thuộc vào các thành phần:

\[
T_{\text{job}} \approx T_{\text{read}} + T_{\text{compute}} +
T_{\text{shuffle}} + T_{\text{write}} + T_{\text{wait/retry}}.
\]

Đây là **mô hình định tính**, không phải công thức cộng chính xác trên hệ thống có pipeline và thực thi chồng lấn. Nếu tối ưu CPU nhưng shuffle, spill ra đĩa hoặc dữ liệu lệch vẫn lớn, tổng thời gian có thể không đổi.

| Hiện tượng | Triệu chứng thường thấy | Giả thuyết cần kiểm tra |
| --- | --- | --- |
| Đọc nhiều hơn cần thiết | Bytes scanned cao, phần lớn thời gian ở scan | Thiếu partition pruning, predicate pushdown, column pruning |
| Shuffle quá lớn | Network/shuffle read-write lớn, task chờ | Join hoặc groupBy đổi partition không cần thiết |
| Join làm nhân dòng | Số dòng sau join lớn bất thường | Join key không duy nhất; quan hệ một-nhiều hoặc nhiều-nhiều |
| Một số task cực chậm | Max task duration vượt xa median, spill tập trung | Hot key, file/partition lệch, executor khác cấu hình |
| Spill ra disk | Memory spill/disk spill và GC cao | Hash aggregate/join lớn, thiếu bộ nhớ hoặc partition quá to |
| Nhiều task cực ngắn | Scheduler overhead và số file output lớn | Quá nhiều partition hoặc small files |
| Chi phí không giảm dù job nhanh | Tài nguyên/dịch vụ bị cấp phát lớn, retry hoặc egress cao | Đo chi phí thực tế khác thời gian elapsed |

**Đo trước khi sửa:** lấy Spark UI, SQL query profile, số dòng đầu vào/đầu ra, bytes scanned, shuffle read/write, spill, skewed tasks, kích thước file và chi phí theo lần chạy. Không thể kết luận “join chậm vì skew” chỉ từ việc job mất lâu.

## 3. Bước đầu tiên: xác minh join cardinality và kết quả

### 3.1. Hiểu quan hệ giữa hai phía

Các loại quan hệ:

| Quan hệ join | Dấu hiệu | Nguy cơ |
| --- | --- | --- |
| Một-một | Khóa duy nhất ở cả hai phía | Thường không nhân dòng, nhưng có thể thiếu match |
| Nhiều-một | Fact có nhiều dòng/khóa; dimension có một dòng/khóa | Phù hợp lookup thuộc tính, nếu dimension thật sự unique |
| Một-nhiều | Fact một dòng/khóa; bảng phụ nhiều dòng/khóa | Có thể nhân doanh thu nếu tổng hợp sau join |
| Nhiều-nhiều | Cả hai phía có nhiều dòng/khóa | Có thể tăng số dòng theo tích số match |
| Join với SCD Type 2 | Dimension giữ nhiều phiên bản lịch sử | Cần điều kiện hiệu lực theo thời gian và tránh overlap |

Trong ví dụ, kỳ vọng là **nhiều orders → một dimension customer**. Nếu dimension có hai dòng cho `customer_id='C2'`, mỗi đơn C2 có thể thành hai dòng sau join, khiến `SUM(amount_cents)` bị đếm hai lần. Tối ưu runtime bằng broadcast không sửa được lỗi logic này.

Kiểm tra khóa dimension:

```sql
SELECT
    customer_id,
    COUNT(*) AS rows_per_key
FROM silver.dim_customer_current
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

Kiểm tra khóa fact theo hợp đồng:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_order_count,
    SUM(CASE WHEN customer_id IS NULL THEN 1 ELSE 0 END) AS null_customer_count
FROM silver.orders
WHERE order_date >= DATE '2026-10-01'
  AND order_date < DATE '2026-11-01';
```

Trong ví dụ, giả định không có `customer_id` NULL. Với dữ liệu thực tế, NULL cần chính sách: giữ nhóm chưa gán, loại khỏi báo cáo theo quy định, hay mapping riêng. Không được tùy tiện `COALESCE(customer_id, 'GUEST')` nếu việc đó nhập hai khái niệm khác nhau hoặc đụng giá trị ID hợp lệ.

### 3.2. Sai số khi join với payment hoặc SCD2

Ví dụ một đơn `O-01` có hai payment records. Nếu join `orders JOIN payments ON order_id` rồi `SUM(orders.amount_cents)`, giá trị đơn bị tính hai lần. Cần xác định mục đích:

- Nếu chỉ cần biết đơn **có payment hợp lệ**, cân nhắc `EXISTS` hoặc **semi join** thay vì lấy toàn bộ payment rows.
- Nếu cần tổng số tiền đã thu thực tế, có thể phải **tổng hợp payment records theo order trước** và xử lý capture/refund/partial payment theo nghiệp vụ.
- Nếu cần thuộc tính dimension theo thời điểm phát sinh, join SCD2 phải có điều kiện khoảng hiệu lực và xử lý overlap, không chỉ join bằng customer ID.

**Không dùng `DISTINCT` bừa bãi sau join để chữa số dòng tăng.** Nó có thể che dữ liệu sai, tiêu tốn thêm shuffle và loại mất các dòng hợp lệ tình cờ giống nhau.

## 4. Tối ưu join theo thứ tự tác động

### 4.1. Lọc dữ liệu và chọn cột trước join

Một nguyên tắc quan trọng là giảm **số dòng × kích thước mỗi dòng** trước những phép đổi partition.

Không tối ưu:

```sql
SELECT
    o.order_date,
    c.region,
    SUM(o.amount_cents) AS revenue_cents
FROM silver.orders AS o
LEFT JOIN silver.dim_customer_current AS c
    ON o.customer_id = c.customer_id
GROUP BY o.order_date, c.region;
```

Truy vấn này thiếu giới hạn khoảng ngày nếu bài toán chỉ cần một tháng; khi dimension nhiều cột hay bảng rất rộng, cần đảm bảo engine pruning những cột không dùng, nhưng không nên phụ thuộc vào điều đó khi viết pipeline đa công cụ.

Phiên bản xác định rõ phạm vi:

```sql
WITH paid_orders_in_scope AS (
    SELECT
        order_id,
        customer_id,
        order_date,
        amount_cents
    FROM silver.orders
    WHERE order_date >= DATE '2026-10-01'
      AND order_date < DATE '2026-11-01'
),
customer_region AS (
    SELECT
        customer_id,
        region
    FROM silver.dim_customer_current
)
SELECT
    o.order_date,
    COALESCE(c.region, 'UNMAPPED') AS region,
    COUNT(*) AS order_count,
    CAST(SUM(CAST(o.amount_cents AS DECIMAL(20, 0))) / 100
         AS DECIMAL(22, 2)) AS daily_revenue
FROM paid_orders_in_scope AS o
LEFT JOIN customer_region AS c
    ON o.customer_id = c.customer_id
GROUP BY o.order_date, COALESCE(c.region, 'UNMAPPED');
```

Đây là **SQL minh họa**, không phải truy vấn chạy nguyên xi trên mọi SQL dialect: cách chia DECIMAL, hàm `COALESCE`, cú pháp ép kiểu và precision cần xác minh với engine thực tế. `'UNMAPPED'` phải là giá trị được data contract cho phép; không đồng nhất với `GUEST → UNKNOWN`. Nếu customer dimension thiếu một khóa, `LEFT JOIN` giúp giữ order nhưng biến lỗi mapping thành vùng `UNMAPPED`; cần alert chất lượng dữ liệu cho trường hợp này.

Lợi ích có thể có:

- **Partition pruning:** bỏ các partition theo `order_date` nằm ngoài phạm vi nếu bố cục bảng/engine hỗ trợ.
- **Column pruning:** chỉ đọc các cột cần thiết.
- **Predicate pushdown:** đẩy filter xuống scan khi storage/connector hỗ trợ.
- **Giảm shuffle:** payload đi qua mạng nhỏ hơn.

Nếu dataset không được partition theo `order_date` hoặc metadata không hỗ trợ pruning, filter vẫn làm giảm dòng downstream nhưng không bảo đảm giảm tương ứng bytes đọc từ storage. Phải xem kế hoạch thực thi thật.

### 4.2. Phân biệt các chiến lược join

| Chiến lược | Phù hợp khi | Chi phí/giới hạn |
| --- | --- | --- |
| **Broadcast hash join** | Một phía đủ nhỏ sau filter/projection, có thể nhân bản tới executor | Tránh shuffle một phía lớn nhưng tốn bộ nhớ, mạng phân phát và thời gian build |
| **Sort-merge join** | Hai phía lớn, cùng khóa join, có thể shuffle/sort | Chi phí đọc/ghi shuffle và sort, dễ gặp skew |
| **Shuffle hash join** | Các partition có kích thước phù hợp với bộ nhớ và khả năng engine | Cần shuffle và đủ bộ nhớ cho bảng hash cục bộ |
| **Bucket/co-partitioned join** | Dữ liệu được chuẩn bị bố cục tương thích và engine tận dụng được | Việc sắp/bucket trước có chi phí, nhiều hệ thống không bảo đảm bỏ shuffle |
| **Semi/anti join** | Chỉ cần tồn tại/không tồn tại match, không cần nhân bản record | Semantics khác inner join; phải xác nhận mục đích |
| **Cross join / nested loop** | Mục đích thật sự cần mọi tổ hợp hoặc một tập rất nhỏ | Có nguy cơ bùng nổ số cặp |

Spark SQL có thể tự chọn join strategy từ thống kê, hint, kích thước ước lượng và AQE; các phiên bản khác nhau có ngưỡng/mức hỗ trợ khác nhau. **Không cố định “broadcast luôn nhanh nhất” hoặc “sort-merge luôn chậm”**.

Ví dụ PySpark khi phía dimension **được đo đủ nhỏ**:

```python
from pyspark.sql import functions as F

orders = (
    spark.table("silver.orders")
    .where(
        (F.col("order_date") >= F.lit("2026-10-01"))
        & (F.col("order_date") < F.lit("2026-11-01"))
    )
    .select("order_id", "customer_id", "order_date", "amount_cents")
)

customer_lookup = (
    spark.table("silver.dim_customer_current")
    .select("customer_id", "region")
)

# Chỉ dùng broadcast khi size thực tế sau filter/projection
# và memory của executor đáp ứng; 2 triệu customer KHÔNG tự nhỏ.
joined = orders.join(F.broadcast(customer_lookup), "customer_id", "left")
joined.explain("formatted")
```

Trong tình huống này dimension có khoảng 2 triệu dòng; **không được suy từ số dòng rằng broadcast an toàn**. Phải đo bytes/kiểu dữ liệu, memory headroom và plan, hoặc chọn chiến lược khác. Hint có thể bị hạn chế bởi kiểu join, điều kiện hoặc engine; xác minh physical plan thay vì giả định hint đã được áp dụng.

### 4.3. Thống kê và bố cục bảng

Với Spark/warehouse, ước lượng cardinality và bytes phụ thuộc catalog statistics, partition metadata, row count, table sizes và/hoặc column statistics. Thống kê lỗi thời có thể khiến optimizer chọn plan không phù hợp. Các thao tác thu thập statistics như `ANALYZE TABLE` phải theo cú pháp và quyền của nền tảng; không mặc định cùng một lệnh chạy được với Delta, Iceberg, catalog và engine khác nhau.

Các biện pháp dữ liệu vật lý:

- **Partition pruning:** chia partition theo trường thường lọc và có cardinality hợp lý; partition theo khóa khách hàng hàng triệu giá trị thường gây rất nhiều thư mục/file nhỏ.
- **Clustering, sorting hoặc file layout optimization:** cải thiện khả năng bỏ qua file và locality trên hệ thống có hỗ trợ.
- **Kích thước file:** quá nhiều file nhỏ gây metadata/listing/task overhead; file quá lớn hoặc phân bố lệch gây task nặng. Compact có chi phí I/O và cần phối hợp concurrency.
- **Bucket hoặc colocated layout:** chỉ có ích khi cả kế hoạch và connector tận dụng; không mặc định sẽ loại shuffle.

Tối ưu lưu trữ nên đánh giá bằng scan bytes, số file, thời gian đọc, tần suất query và chi phí bảo trì, không chỉ nhìn số partition hoặc tổng dung lượng.

## 5. Tối ưu tổng hợp: giảm dòng trước khi shuffle

### 5.1. Pre-aggregation trước dimension join

Khi thuộc tính dimension chỉ phụ thuộc vào khóa và **dimension thực sự một dòng mỗi customer**, có thể tổng hợp fact theo `(order_date, customer_id)` trước khi join lấy region.

```mermaid
flowchart LR
    O["12 triệu orders"] --> A["GROUP BY<br/>order_date, customer_id"]
    A --> J["JOIN với customer region"]
    C["dim_customer_current"] --> J
    J --> G["GROUP BY<br/>order_date, region"]
    G --> R["daily_revenue"]
```

Ví dụ:

```sql
WITH orders_by_customer_day AS (
    SELECT
        order_date,
        customer_id,
        COUNT(*) AS order_count,
        SUM(CAST(amount_cents AS DECIMAL(20, 0))) AS amount_cents
    FROM silver.orders
    WHERE order_date >= DATE '2026-10-01'
      AND order_date < DATE '2026-11-01'
    GROUP BY order_date, customer_id
)
SELECT
    o.order_date,
    COALESCE(c.region, 'UNMAPPED') AS region,
    SUM(o.order_count) AS order_count,
    CAST(SUM(o.amount_cents) / 100 AS DECIMAL(22, 2)) AS daily_revenue
FROM orders_by_customer_day AS o
LEFT JOIN silver.dim_customer_current AS c
    ON o.customer_id = c.customer_id
GROUP BY o.order_date, COALESCE(c.region, 'UNMAPPED');
```

Pre-aggregation có thể biến hàng triệu đơn `GUEST` thành tối đa một dòng trên mỗi ngày ở giai đoạn join. Tuy nhiên:

- **Nếu gần như mỗi order thuộc một customer khác nhau**, số dòng giảm rất ít; thêm một GROUP BY có thể làm job chậm hơn.
- Nếu region thay đổi theo thời gian (SCD2) hoặc giá trị dimension phụ thuộc từng giao dịch, gom trước join có thể **làm sai semantics**. Phải nhóm theo khóa và yếu tố thời gian phù hợp hoặc join trước với bản dimension đúng thời điểm.
- Nếu cần metric ở mức đơn hàng sau join (đếm distinct có điều kiện, phân nhóm payment status, hành vi theo item), không phải lúc nào có thể gom sớm.
- Tổng tiền phải cùng đơn vị và quy tắc làm tròn. Cộng cents dạng DECIMAL rồi đổi sang đơn vị tiền ở cuối có thể khác với làm tròn từng đơn khi chính sách yêu cầu làm tròn per-order.

**Tối ưu chỉ hợp lệ khi chứng minh được sự tương đương về kết quả.**

### 5.2. Partial aggregation, map-side combine và phép toán kết hợp

Một số phép toán có thể tổng hợp từng partition rồi hợp nhất:

\[
\operatorname{SUM}(X) = \sum_p \operatorname{SUM}(X_p),
\qquad
\operatorname{COUNT}(X) = \sum_p \operatorname{COUNT}(X_p).
\]

Ví dụ số lượng và tổng cents có thể được giảm trước khi shuffle. Nhưng:

- **AVG:** không lấy trung bình các AVG partition nếu partition có số dòng khác nhau. Phải giữ **tổng và số lượng**, sau đó tính `global_sum / global_count`.
- **COUNT DISTINCT:** không cộng các distinct count nếu một khóa xuất hiện ở nhiều partition; cần thuật toán distinct toàn cục hoặc cấu trúc dữ liệu phù hợp.
- **MIN/MAX:** có thể kết hợp từng phần khi quy tắc NULL và kiểu dữ liệu được giữ đúng.
- **Percentile/median:** không thể lấy trung bình percentile từ các partition để ra percentile toàn cục; có thể dùng thuật toán exact hoặc approximate với sai số đã được chấp nhận.
- **Floating point:** thứ tự cộng có thể gây sai khác do số chấm động; với tiền ưu tiên DECIMAL và kiểm soát overflow/rounding.

Spark thường có partial aggregation trong physical plan với một số hàm, nhưng hiệu quả tùy số khóa, cardinality, memory và engine. Một GROUP BY có quá nhiều khóa có thể không giảm được bao nhiêu dòng trước shuffle.

### 5.3. Cân nhắc materialized aggregate và incremental update

Với bảng gold được truy vấn liên tục theo cùng nhóm, có thể duy trì một bảng tổng hợp/mart thay vì chạy lại truy vấn nặng cho từng dashboard. Điều kiện:

- Chốt grain, primary key và định nghĩa metric.
- Quy định cửa sổ late-arriving data, cập nhật/xóa CDC và backfill.
- Dùng cách ghi idempotent (MERGE hoặc replace partition có giới hạn).
- Cập nhật lineage, freshness, DQ và SLA.
- Tính cả chi phí lưu trữ, refresh, maintenance và cảnh báo.

Khi dữ liệu được cập nhật hồi tố, chỉ append số liệu mới vào aggregate cũ có thể cộng trùng hoặc không điều chỉnh kết quả cũ; đây là lỗi nghiệp vụ, không phải tối ưu.

## 6. Phát hiện data skew bằng dữ liệu và runtime

### 6.1. Skew là gì?

**Data skew** là sự phân bố công việc không đều giữa các partition hoặc task. Một vài task nắm quá nhiều dòng/bytes so với phần còn lại; stage phải chờ các task đó kết thúc. Skew có thể đến từ:

- Một **hot key** có tần suất rất lớn, như `customer_id='GUEST'`.
- Partition theo ngày/tenant không đồng đều, ví dụ sale event.
- Dữ liệu bị lỗi được gán cùng khóa mặc định `UNKNOWN` hoặc `NULL`.
- Join làm tăng số dòng không đều (một customer có nhiều events hoặc dimension trùng khóa).
- File hoặc shuffle partitions có kích thước mất cân đối.

Trong ví dụ, riêng `GUEST` có 3 triệu/12 triệu đơn, tức **25%** dữ liệu. Nếu lý tưởng hóa 128 partition, trung bình là:

\[
\frac{12\,000\,000}{128}=93\,750\text{ dòng/partition}.
\]

Một reducer buộc xử lý 3 triệu bản ghi của một khóa có thể gánh **32 lần** mức trung bình lý tưởng: `3.000.000 / 93.750 = 32`. Đây chỉ là phép minh họa **mức tập trung theo khóa**, không phải dự báo runtime 32 lần vì engine có partial aggregation, broadcast, AQE, locality và các ràng buộc khác.

### 6.2. Tìm hot key bằng SQL

```sql
SELECT
    customer_id,
    COUNT(*) AS orders_per_customer
FROM silver.orders
WHERE order_date >= DATE '2026-10-01'
  AND order_date < DATE '2026-11-01'
GROUP BY customer_id
ORDER BY orders_per_customer DESC
LIMIT 20;
```

Chạy trên snapshot và partition phù hợp; truy vấn phân bố khóa cũng có chi phí scan/shuffle, nên dùng sampling đáng tin, thống kê thu thập sẵn hoặc lịch kiểm tra được cấp phép khi bảng rất lớn. **Sampling có thể bỏ sót khóa hiếm nhưng rất nặng theo bytes hoặc key mới xuất hiện**, vì vậy không nên chỉ dựa vào một lần sample.

### 6.3. Đọc dấu hiệu trong Spark UI / query profile

Tìm stage join/aggregation và đối chiếu:

| Chỉ số | Dấu hiệu đáng kiểm tra |
| --- | --- |
| Task duration: median, p95, max | Một số task kéo dài hơn phần lớn task |
| Shuffle read bytes/records từng task | Một vài task đọc vượt trội |
| Memory/disk spill | Spill tập trung vào một vài partition |
| GC time / executor OOM | Phân vùng quá nặng hoặc cấu trúc hash lớn |
| Input records/bytes theo task | Nguồn đầu vào hoặc file không đều |
| Skewed partition splitting, AQE final plan | Engine có thực sự nhận diện và chia một số partition không |
| Stage scheduling và retries | Task chậm do skew hay do speculative retry/executor lỗi? |

Để chẩn đoán, cần kết hợp **phân bố khóa** với **runtime metrics**. Một task chậm do node lỗi, contention hay I/O throttling không có nghĩa khóa dữ liệu bị lệch.

## 7. Xử lý skew khi JOIN

### 7.1. Thử lựa chọn ít can thiệp trước

Thứ tự thường nên thử:

1. Kiểm tra đúng khóa join và uniqueness ở phía dimension.
2. Lọc phạm vi và bỏ cột thừa; tối ưu partition/file layout.
3. Thu thập statistics phù hợp và xem plan.
4. Đánh giá **broadcast phía nhỏ** nếu thực sự vừa bộ nhớ.
5. Bật/tinh chỉnh **AQE** nếu phiên bản Spark hỗ trợ, kiểm tra final adaptive plan và số task skew.
6. Chỉ khi vẫn còn bottleneck mới cân nhắc tách hot key hoặc salting join.

Ví dụ cấu hình Spark SQL minh họa:

```python
spark.conf.set("spark.sql.adaptive.enabled", "true")
spark.conf.set("spark.sql.adaptive.skewJoin.enabled", "true")
spark.conf.set("spark.sql.adaptive.coalescePartitions.enabled", "true")

# Giữ cấu hình threshold/partition size theo bằng chứng.
# Không hardcode mọi con số từ một ví dụ sang production.
```

AQE có thể điều chỉnh một số quyết định join và xử lý skew từ thống kê runtime, nhưng **không tự đảm bảo mọi phép GROUP BY hoặc mọi hot key được cân bằng**. Khả năng split skew phụ thuộc kiểu join, engine, phiên bản, điều kiện query, adaptive config và kích thước shuffle. So sánh **final physical plan** cùng metric chứ không chỉ đọc giá trị config.

### 7.2. Tách hot key thành nhánh riêng

Với khóa `GUEST` chiếm 25%, có thể xử lý:

- Các đơn **khác GUEST** bằng join thông thường.
- Các đơn **GUEST** qua dimension nhỏ chỉ chứa đúng bản ghi `GUEST`, hoặc gán region theo contract nếu được phép.
- `UNION ALL` hai nhánh rồi groupBy ở grain đầu ra.

PySpark minh họa:

```python
from pyspark.sql import functions as F

orders = (
    spark.table("silver.orders")
    .where(
        (F.col("order_date") >= F.lit("2026-10-01"))
        & (F.col("order_date") < F.lit("2026-11-01"))
    )
    .select("order_id", "customer_id", "order_date", "amount_cents")
)

customer_region = spark.table("silver.dim_customer_current").select(
    "customer_id", "region"
)

# Giả định đã kiểm tra customer_id NOT NULL và unique key
# ở dimension; hai nhánh sau phủ hết dữ liệu đầu vào.
hot_orders = orders.where(F.col("customer_id") == "GUEST")
normal_orders = orders.where(F.col("customer_id") != "GUEST")

guest_dim = F.broadcast(
    customer_region.where(F.col("customer_id") == "GUEST")
)
normal_dim = customer_region.where(F.col("customer_id") != "GUEST")

joined_hot = hot_orders.join(guest_dim, "customer_id", "left")
joined_normal = normal_orders.join(normal_dim, "customer_id", "left")
joined = joined_normal.unionByName(joined_hot)
```

Nhánh GUEST broadcast một dimension rất nhỏ nhưng còn **3 triệu fact rows**; việc chia nhánh không tự làm mọi phép downstream cân bằng. Đặc biệt, nếu GROUP BY `customer_id` phía sau, khóa GUEST vẫn có thể skew. Có thể kết hợp **pre-aggregation** hoặc salting aggregate ở bước tiếp theo.

Cẩn thận semantics:

- Nếu `customer_id` có NULL, bộ lọc `!= 'GUEST'` trong SQL ba giá trị sẽ **không giữ NULL**; phải tạo nhánh NULL riêng hoặc dùng điều kiện bao gồm NULL theo hợp đồng. Ví dụ chủ ý giả định không NULL.
- Cần đảm bảo hai nhánh **không chồng lấn, không bỏ sót**, kiểm tra row count và tập khóa trước/sau.
- Không dùng `UNION` nếu muốn giữ các bản ghi hợp lệ trùng giá trị giữa các cột; `UNION` có thể deduplicate và làm sai count. `unionByName` của Spark là phép nối tất cả dòng (*UNION ALL semantics*).
- Nếu dimension có lịch sử (SCD2), phải join theo khoảng hiệu lực; nhánh guest không được âm thầm chọn một dòng bất kỳ.

### 7.3. Salting join khi cần: cả hai phía phải tương thích

**Salting** bổ sung khóa phụ để chia một hot key ra nhiều nhóm. Nếu fact có 3 triệu dòng cùng `customer_id='GUEST'`, thêm `salt = hash(order_id) mod 16` có thể phân tán thành nhiều nhóm khoảng 187.500 dòng **nếu hàm băm phân bố đều**.

Nhưng với join, chỉ thêm salt vào phía fact rồi join trực tiếp dimension qua `(customer_id, salt)` sẽ làm mất match vì dimension chưa có salt tương ứng. Cần thiết kế khác tùy hai phía:

- **Dimension ít dòng cho hot key:** tạo đủ bản sao logic của dòng dimension với các salt từ 0 đến 15, rồi join trên `(customer_id, salt)`. Chỉ nhân bản **hot-key dimension**, không nhân bản toàn bảng.
- **Cả hai phía đều có nhiều dòng/hot key:** replication có thể làm nổ dữ liệu. Phải phân tích cardinality, yêu cầu từng cặp match, tính đúng đắn và chi phí trước khi quyết định.
- **Nếu broadcast phù hợp:** thường đơn giản hơn tự salting join.

Không áp dụng salting chỉ để che một lỗi cardinality: nếu một khóa dimension có hai dòng không hợp lệ, salting vẫn có thể tạo hai match cho mỗi fact row.

## 8. Xử lý skew trong GROUP BY bằng tổng hợp hai tầng

Với `GROUP BY customer_id`, một hot key có thể làm ít reducer gánh nhiều dữ liệu. Ta có thể chia bước tổng hợp cho hot key thành nhiều bucket, rồi cộng lại; chỉ áp dụng khi metric có thể phân rã an toàn.

### 8.1. Ví dụ salting aggregate trong PySpark

Giả định mỗi `order_id` duy nhất và `amount_cents` là số nguyên, không NULL. Ta cần tính số đơn và tổng cents theo `(order_date, customer_id)`. Dùng salt **ổn định theo order_id** thay vì số ngẫu nhiên thay đổi qua retry:

```python
from pyspark.sql import functions as F

base = (
    spark.table("silver.orders")
    .where(
        (F.col("order_date") >= F.lit("2026-10-01"))
        & (F.col("order_date") < F.lit("2026-11-01"))
    )
    .select("order_id", "order_date", "customer_id", "amount_cents")
    .withColumn("amount_cents", F.col("amount_cents").cast("decimal(20,0)"))
)

hot = (
    base.where(F.col("customer_id") == "GUEST")
    .withColumn("salt", F.pmod(F.xxhash64("order_id"), F.lit(16)))
)
normal = base.where(F.col("customer_id") != "GUEST")

partial_hot = hot.groupBy("order_date", "customer_id", "salt").agg(
    F.sum("amount_cents").alias("partial_cents"),
    F.count("*").alias("partial_orders"),
)

final_hot = partial_hot.groupBy("order_date", "customer_id").agg(
    F.sum("partial_cents").alias("total_cents"),
    F.sum("partial_orders").alias("order_count"),
)

final_normal = normal.groupBy("order_date", "customer_id").agg(
    F.sum("amount_cents").alias("total_cents"),
    F.count("*").alias("order_count"),
)

by_customer_day = final_normal.unionByName(final_hot)
```

Giải thích:

1. Với khóa GUEST, hàm `xxhash64(order_id)` tạo bucket 0–15; đó là giá trị định tuyến, không phải phương pháp mã hóa hoặc ẩn danh.
2. Tầng đầu tổng hợp theo `(date, customer, salt)`, giúp mỗi bucket xử lý một phần dữ liệu.
3. Tầng hai **cộng các partial SUM và COUNT**, trả lại grain `(date, customer)`.
4. Các khóa khác chạy aggregate bình thường, tránh thêm salt và công việc dư thừa cho toàn bộ 9 triệu bản ghi còn lại.

Đây là ví dụ logic, chưa phải cấu hình production: cần kiểm chứng hash distribution, mức song song thực tế, số task, shuffle và nguy cơ overflow. Nếu `amount_cents` không cast được hoặc có NULL, phải xử lý theo data contract trước. Giả định `customer_id` NOT NULL bảo đảm hai nhánh bao phủ hết dữ liệu.

**Quan trọng:** Spark đã có partial aggregation cho nhiều hàm; salting hai tầng **không tự động nhanh hơn**. Với `SUM` trên hot key, engine có thể giảm dữ liệu rất hiệu quả ở phía mapper, khiến một reducer không thật sự xử lý 3 triệu raw rows. Chỉ áp dụng salting sau khi xem runtime và benchmark cho thấy nó giải quyết bottleneck còn tồn tại. Salting thêm shuffle, CPU và độ phức tạp vận hành.

### 8.2. Những biểu thức không được cộng phần một cách tùy ý

| Metric | Có thể hợp nhất partial như thế nào? | Cảnh báo |
| --- | --- | --- |
| SUM cents | `SUM(partial_sum)` | Cần kiểu số/precision đủ lớn |
| COUNT orders | `SUM(partial_count)` | Chỉ đúng nếu bản ghi không bị nhân đôi giữa các bucket |
| AVG order amount | `SUM(partial_sum) / SUM(partial_count)` | Không lấy AVG của AVG không trọng số |
| MIN/MAX | `MIN(partial_min)` / `MAX(partial_max)` | Giữ quy tắc NULL/kiểu dữ liệu |
| COUNT DISTINCT customer | Phải dedup/merge sketch hợp lệ | Không cộng distinct counts nếu ID có mặt ở nhiều salt |
| Median/percentile | Cần thuật toán hợp nhất phù hợp | Trung bình percentile các bucket là sai |
| Tỷ lệ hoàn hàng | `SUM(return_count) / SUM(total_count)` | Không lấy trung bình tỷ lệ từng bucket |

Nếu chỉ cần doanh thu theo **region** và có thể tính theo `customer_id` trước join, pre-aggregation ở mục 5 có thể giải quyết phần lớn vấn đề mà không cần salting. Đây thường là cách đơn giản hơn cần thử trước.

## 9. Tối ưu tương đương trong dbt và warehouse SQL

Với dbt, tối ưu không nằm ở macro đặc biệt mà ở **SQL logic, vật lý của bảng và materialization** được biên dịch thành câu lệnh chạy ở warehouse/engine.

Ví dụ một model có chủ đích tổng hợp trước join:

```sql
-- models/marts/daily_revenue_by_region.sql
WITH customer_day AS (
    SELECT
        order_date,
        customer_id,
        COUNT(*) AS order_count,
        SUM(CAST(amount_cents AS DECIMAL(20, 0))) AS cents
    FROM {{ ref('stg_paid_orders') }}
    GROUP BY order_date, customer_id
),
customer_region AS (
    SELECT
        customer_id,
        region
    FROM {{ ref('dim_customer_current') }}
)
SELECT
    c.order_date,
    COALESCE(d.region, 'UNMAPPED') AS region,
    SUM(c.order_count) AS order_count,
    CAST(SUM(c.cents) / 100 AS DECIMAL(22, 2)) AS daily_revenue
FROM customer_day AS c
LEFT JOIN customer_region AS d
    ON c.customer_id = d.customer_id
GROUP BY c.order_date, COALESCE(d.region, 'UNMAPPED')
```

Các điều kiện đi kèm:

- `stg_paid_orders` và `dim_customer_current` phải có định nghĩa rõ, kiểm tra khóa và dữ liệu. Nếu ref chưa tồn tại, model chỉ là ví dụ.
- Với model incremental, phải quy định xử lý **late-arriving, update/delete, backfill và cửa sổ tính lại**. Chỉ aggregate phần mới rồi append có thể đếm trùng.
- Những tối ưu như partition, clustering, statistics, materialized view và join hints là **theo adapter/warehouse**, không áp dụng một cú pháp cho mọi dbt target.
- `dbt compile` giúp xem SQL thật sau Jinja, nhưng **không thay thế EXPLAIN, profile, test dữ liệu hoặc kiểm chứng physical plan**.

Các test dbt cần phản ánh grain:

```yaml
version: 2
models:
  - name: dim_customer_current
    columns:
      - name: customer_id
        data_tests:
          - not_null
          - unique
  - name: daily_revenue_by_region
    columns:
      - name: order_date
        data_tests:
          - not_null
      - name: region
        data_tests:
          - not_null
```

Test not_null trên từng cột **chưa đủ kiểm tra duy nhất của cặp `(order_date, region)`**. Cần composite uniqueness bằng test phù hợp với package/adapter của dự án hoặc custom SQL test. Không đặt `unique` lên từng cột vì một ngày có nhiều vùng và một vùng có nhiều ngày.

## 10. Chẩn đoán và benchmark trước–sau

### 10.1. Quy trình thí nghiệm công bằng

1. **Đặt giả thuyết cụ thể:** “Tổng hợp theo customer/day trước join sẽ làm giảm shuffle join vì 25% orders thuộc GUEST”.
2. **Chọn cùng tập dữ liệu/snapshot:** cùng cửa sổ, cùng quy tắc đọc, xử lý tương đồng dữ liệu đến trễ, không so ngày thấp điểm với ngày cao điểm.
3. **Giữ tương đương môi trường:** Spark/engine version, cluster/resources, cấu hình AQE, file layout, catalog statistics, concurrency; ghi lại khác biệt không kiểm soát được.
4. **Chạy phiên bản baseline và phương án tối ưu** nhiều lần đủ đại diện; cân nhắc cold/warm cache và thứ tự chạy.
5. **Kiểm tra tính đúng đắn trước tốc độ:** cùng khóa, count, SUM và kết quả theo ngày/vùng.
6. **Thu runtime metrics:** scan bytes, shuffle bytes, stage duration, task p50/p95/max, spill, executor memory/CPU, file count, retry.
7. **Tính chi phí thực:** compute, storage I/O, scan billing, shuffle/egress, job retry, số lần chạy, chi phí duy trì bảng trung gian.
8. **Ghi quyết định:** chấp nhận, từ chối hoặc thử thêm; liên kết commit, query/run IDs, snapshots và kết quả benchmark.

Một kết quả nhanh hơn trong một lần chạy không chứng minh phương án ổn định. Cần xem **phân bố runtime**, biến động kích thước, giờ cao điểm và mức độ tương thích với SLA.

### 10.2. Dùng EXPLAIN và Spark UI

Ví dụ:

```python
optimized_df.explain("formatted")

# Chỉ bật phân tích thêm trong môi trường phù hợp;
# không dựa duy nhất vào estimated plan để khẳng định thành công.
```

Chú ý đọc:

- Scan có filter và các cột cần thiết không?
- Có `Exchange` hoặc `Sort` không cần thiết không?
- Join đang dùng `BroadcastHashJoin`, `SortMergeJoin` hay strategy khác?
- Aggregate có partial/final stage, shuffle key và số reducer như thế nào?
- AQE có đổi plan khi runtime chạy thực tế không?
- Có skewed tasks, spill hoặc task duration dài bất thường không?

**EXPLAIN trên DataFrame chưa thực thi** cho biết kế hoạch trước/dự kiến, không cho biết job đã hoàn thành hay dữ liệu ra đúng. Cần xem SQL UI / event log hoặc final adaptive plan và metrics của run thật. Tên node, chi tiết thống kê và giao diện khác nhau giữa phiên bản Spark.

### 10.3. Chi phí compute theo đơn vị minh họa

Giả sử một job chạy **mỗi ngày**, sử dụng **8 compute units (CU)** với đơn giá **0,50 USD/CU-giờ**, không có thay đổi cấu hình tài nguyên:

| Chỉ số | Baseline | Sau tối ưu |
| --- | ---: | ---: |
| Runtime | 20 phút | 8 phút |
| CU cấp phát | 8 CU | 8 CU |
| Đơn giá giả định | 0,50 USD/CU-giờ | 0,50 USD/CU-giờ |
| Chi phí compute mỗi lần chạy | 1,33 USD | 0,53 USD |
| Chi phí 30 lần chạy | 40,00 USD | 16,00 USD |

Tính toán:

\[
C = \frac{t_{\text{minutes}}}{60}
    \times \text{CU}\times\text{USD/CU-hour}.
\]

Với dữ kiện trên, thời gian và chi phí compute giảm khoảng **60%**, tiết kiệm **24 USD/30 lần chạy**. Đây là **mô hình tính toán giả định**, không đại diện báo giá Spark hoặc warehouse thực tế. Hệ thống trả tiền theo slot, cluster uptime, credits, bytes scanned, serverless hoặc minimum billing có thể cho ra chi phí khác.

Chi phí thực còn gồm:

- Scan/storage requests và thời gian tồn tại dữ liệu trung gian.
- Network/shuffle, egress giữa vùng hoặc dịch vụ.
- Backfill, retry, thất bại do OOM, autoscaling và idle time.
- Chi phí cập nhật thống kê, compact/clustering và materialized aggregates.
- Giám sát, quyền dữ liệu và vận hành pipeline thêm phức tạp.

**Tối ưu tốt nhất không nhất thiết là runtime nhỏ nhất**; nó là phương án đạt chuẩn kết quả/SLA/độ tin cậy với tổng chi phí phù hợp trong vòng đời vận hành.

## 11. Kiểm thử tính đúng đắn của tối ưu

### 11.1. Fixture nhỏ có đáp án rõ ràng

Giả định sáu đơn đã thanh toán, đều cùng một đồng tiền, `order_id` duy nhất:

| `order_id` | `order_date` | `customer_id` | `amount_cents` |
| --- | --- | --- | ---: |
| O1 | 2026-10-01 | GUEST | 10000 |
| O2 | 2026-10-01 | GUEST | 2500 |
| O3 | 2026-10-01 | C1 | 15000 |
| O4 | 2026-10-01 | C2 | 20000 |
| O5 | 2026-10-02 | C2 | 3000 |
| O6 | 2026-10-02 | GUEST | 4000 |

Dimension:

| `customer_id` | `region` |
| --- | --- |
| GUEST | UNKNOWN |
| C1 | NORTH |
| C2 | SOUTH |

Kết quả mong đợi:

| `order_date` | `region` | `order_count` | `daily_revenue` |
| --- | --- | ---: | ---: |
| 2026-10-01 | UNKNOWN | 2 | 125,00 |
| 2026-10-01 | NORTH | 1 | 150,00 |
| 2026-10-01 | SOUTH | 1 | 200,00 |
| 2026-10-02 | SOUTH | 1 | 30,00 |
| 2026-10-02 | UNKNOWN | 1 | 40,00 |

Tổng **6 đơn, 545,00 đơn vị tiền**. Baseline, pre-aggregation và giải pháp salting (nếu áp dụng) phải cho **cùng năm dòng** với cùng khóa và giá trị.

**Kiểm thử fanout:** nếu thêm một dòng dimension thứ hai có cùng `customer_id='C2'`, phép join đơn thuần sẽ nhân O4 và O5, khiến tổng tăng từ **545,00** lên **775,00** nếu mỗi dòng dimension đều match. Đây là tín hiệu **dimension vi phạm tính duy nhất**, không phải lý do để thêm `DISTINCT`. Cần chặn dữ liệu dimension sai hoặc định nghĩa đúng SCD2 join.

### 11.2. Đối soát trên dữ liệu đại diện

Một quy trình kiểm tra:

1. Chạy baseline và phương án tối ưu trên **cùng snapshot dữ liệu** hoặc dataset cô lập.
2. Chuẩn hóa thứ tự/kiểu trước khi so sánh; không so byte serialization nếu decimal precision metadata khác nhưng giá trị theo contract giống nhau.
3. Kiểm tra **tập khóa và số dòng** theo grain, cả hai chiều (tránh chỉ nhìn tổng tiền).
4. Đối soát `order_count`, tổng revenue, NULL/UNMAPPED, ngày đầu/cuối phạm vi và các vùng hiếm.
5. Kiểm tra tình huống hot key, normal key, dimension thiếu key, dimension trùng key, số tiền âm/NULL nếu hợp đồng cho phép, cập nhật đến trễ và rerun.
6. Xác minh idempotency khi job chạy lại; bảng gold không được nhân đôi hoặc mất partition.

Ví dụ SQL kiểm tra sự khác biệt nếu hai phiên bản được ghi ra hai bảng staging với cùng schema:

```sql
-- Một chiều: dòng có trong baseline mà không có trong optimized.
SELECT order_date, region, order_count, daily_revenue
FROM staging.revenue_baseline
EXCEPT
SELECT order_date, region, order_count, daily_revenue
FROM staging.revenue_optimized;
```

Chạy **chiều ngược lại**, đồng thời kiểm tra composite key uniqueness ở từng bảng. `EXCEPT` trong nhiều dialect có semantics theo tập và loại trùng, nên **không thể chỉ dùng EXCEPT để chứng minh không có bản ghi duplicate**. Với phép tính floating point/approximate có sai số, cần chính sách tolerance cụ thể và xác minh nguyên nhân sai lệch, không tùy tiện làm tròn mọi số để test pass.

## 12. Triển khai an toàn cho batch, streaming và DataOps

### 12.1. Đặc điểm riêng của batch

Batch có thể dùng staging table và so sánh A/B trước khi publish. Nếu thay logic nhóm/join trong model incremental, phải xét:

- Cửa sổ xử lý lại khi có **late-arriving events** hoặc CDC updates/deletes.
- Việc thay đổi kết quả của partition lịch sử và chi phí full refresh/backfill.
- Khả năng publish atomically, rollback khi job thất bại hoặc cảnh báo sau deploy.
- Phân quyền và data contract của kết quả mới.

Một câu SQL/df transform tối ưu nhưng thay thời điểm cập nhật hoặc bỏ backfill có thể khiến consumer nhận dữ liệu cũ. Nên so sánh **end-to-end freshness** chứ không chỉ thời gian một stage.

### 12.2. Đặc điểm riêng của streaming

Với Spark Structured Streaming, hot key có thể làm tăng **state store** của window aggregation hoặc stream–stream join. Khi xem xét tối ưu:

- Theo dõi throughput/lag, watermark, state rows/bytes, spill, checkpoint và sink commit.
- Kiểm tra tính tương thích của checkpoint/state khi đổi groupBy key, watermark, event-time window hoặc cách repartition.
- Cân nhắc state TTL/watermark theo nghiệp vụ; bỏ sự kiện muộn không phải giải pháp chấp nhận được nếu data contract yêu cầu xử lý nó.
- Tránh salting stateful operation một cách tùy tiện: cần chứng minh **sự hợp nhất partial state** và kết quả không bị đếm trùng giữa các window.
- Xác minh semantics nguồn–sink khi retry; chỉ gọi “exactly once” nếu toàn đường đi hỗ trợ và được kiểm thử.

Một phương án tối ưu batch có thể không áp dụng được cho stream vì state, ordering và watermark là những phần của logic nghiệp vụ.

### 12.3. Quy trình cải tiến có kiểm soát

```mermaid
flowchart TD
    A["Quan sát SLA/cost và query profile"] --> B["Giả thuyết bottleneck"]
    B --> C["Thay đổi nhỏ có thể review"]
    C --> D["CI: lint, compile, contract tests"]
    D --> E["Benchmark A/B trên cùng snapshot"]
    E --> F{"Đúng kết quả và tốt hơn theo mục tiêu?"}
    F -- Không --> G["Bỏ/thay giả thuyết"]
    G --> B
    F -- Có --> H["Canary / publish có rollback"]
    H --> I["Quan sát runtime, chi phí, DQ và SLA"]
    I --> J["Lưu bằng chứng và cập nhật baseline"]
```

PR tối ưu nên ghi rõ:

- **Giả thuyết:** bottleneck nào? Bằng chứng profile/metric trước thay đổi?
- **Phạm vi:** model, job, bảng, partitions, config AQE và downstream nào bị ảnh hưởng?
- **Tính đúng đắn:** fixture, đối soát, contract, tính duy nhất và semantics tiền/ngày.
- **Hiệu năng:** runtime nhiều lần, shuffle/spill, số task, peak memory, bytes scanned và plan.
- **Chi phí:** compute, storage, retries, maintenance và ước tính tần suất chạy.
- **Rollout:** canary, owner, ngưỡng cảnh báo, phương án rollback mã **và dữ liệu** nếu kết quả bị ảnh hưởng.

Không kết luận tối ưu thành công chỉ vì chạy một lệnh benchmark trên máy phát triển; cần kiểm tra trên dữ liệu và môi trường đại diện với consumer downstream.

## 13. Sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Broadcast mọi dimension | Executor OOM hoặc overhead phân phát cao | Đo bytes sau filter, memory và final plan |
| Tăng `spark.sql.shuffle.partitions` không có đo lường | Tạo quá nhiều task hoặc không xử lý hot key | Xem bytes/task, task distribution, AQE |
| Thấy một task chậm rồi kết luận skew | Bỏ qua network, GC, executor lỗi | Đối chiếu task metrics và key distribution |
| Thêm `DISTINCT` sau join nhân dòng | Che lỗi cardinality, tăng shuffle | Chốt grain/key và dimension uniqueness trước |
| Pre-aggregate trước SCD2 join không xét thời điểm | Ánh xạ sai region lịch sử | Join theo valid-time hoặc thay grain |
| Salting chỉ ở một phía join | Mất match hoặc dữ liệu bị nhân | Thiết kế đủ hai phía, kiểm thử row preservation |
| Tính AVG bằng trung bình các AVG partition | Sai do trọng số số dòng | Mang partial SUM và COUNT |
| Cộng partial COUNT DISTINCT | Đếm trùng khóa giữa các bucket | Dùng distinct toàn cục/sketch có kiểm soát |
| Tối ưu scan nhưng bỏ qua nhỏ file | Metadata/task overhead lớn | Kiểm tra layout và compact theo nhu cầu |
| Chỉ so runtime, bỏ qua correctness | Job nhanh nhưng dữ liệu sai | Fixture, contract tests, parity theo khóa |
| Tối ưu theo một snapshot/cluster nhỏ | Kết quả không ổn định trên production | Benchmark điều kiện đại diện và nhiều lần |
| Materialize mọi aggregate | Tăng lưu trữ, refresh và vận hành | Tính cost tổng thể/tần suất truy vấn |
| Chỉ sửa batch mà quên late data | Sai số lịch sử hoặc aggregate cũ | Backfill/reconcile có giới hạn |
| Đổi stateful streaming và dùng lại checkpoint tùy tiện | Job lỗi, trùng/mất output | Thiết kế state migration và test retry |

## 14. Bài tập thực hành

### 14.1. Đề bài

Một nhóm DataOps có số liệu sau trong một tháng:

- `silver.orders` có **12.000.000** dòng; `customer_id='GUEST'` xuất hiện **3.000.000** lần.
- `silver.dim_customer_current` có khoảng **2.000.000** dòng và được kỳ vọng unique theo `customer_id`.
- Pipeline tính số đơn và doanh thu theo ngày/vùng. Khoản tiền được lưu ở **cents**, báo cáo dùng **đơn vị tiền chính**, với tỷ lệ 100 cents = 1 đơn vị.
- Spark stage join có 128 shuffle partitions, một số task spill và chạy chậm hơn nhiều task khác.
- Baseline theo ví dụ tính phí: runtime **20 phút**, **8 CU**, đơn giá **0,50 USD/CU-giờ**, chạy 30 lần/tháng.
- Một phương án pre-aggregation chạy **8 phút** trên cùng 8 CU; kiểm thử trên fixture ở mục 11 đã đạt, nhưng chưa có benchmark trên đầy đủ snapshot thực tế.

Hãy:

1. Tính tỷ lệ đơn GUEST và số dòng trung bình/partition giả định 128 partitions; giải thích giới hạn khi dùng hai con số để kết luận skew.
2. Nêu ít nhất **ba nguyên nhân khác skew** có thể làm join/groupBy chậm và tín hiệu cần đo.
3. Đề xuất thứ tự tối ưu join và tổng hợp sao cho tránh phức tạp hóa sớm.
4. Nêu trường hợp pre-aggregation theo customer/day **không còn đúng semantics**.
5. Tính chi phí compute cho baseline và phương án mới trong 30 lần chạy; nêu những khoản phí chưa được tính.
6. Viết kế hoạch kiểm chứng trước khi áp dụng lên production, gồm test kết quả, benchmark và phương án rollback.

### 14.2. Gợi ý tự đối chiếu

1. Tỷ lệ GUEST = **3/12 = 25%**; mức trung bình lý tưởng = **12.000.000/128 = 93.750 dòng/partition**. Một hot key có 3 triệu đơn gấp khoảng **32 lần** trung bình đó, nhưng task runtime còn phụ thuộc partial aggregation, bytes, skew handling, layout và engine.
2. Các khả năng khác: quét nhiều partition (scan bytes cao), join fanout do dimension không unique (rows output tăng), shuffle/sort lớn (shuffle read/write), small files (rất nhiều task ngắn), hoặc executor GC/OOM (spill, GC metrics).
3. Bắt đầu bằng cardinality/contract; lọc và chọn cột; kiểm tra statistics/plan; thử broadcast khi phía nhỏ thực sự vừa bộ nhớ hoặc AQE; dùng pre-aggregation nếu bảo toàn grain; chỉ thử tách hot key/salting sau khi benchmark cho thấy còn bottleneck.
4. Nếu dimension là SCD2 có region đổi theo thời gian, hoặc metric phụ thuộc vào từng bản ghi sau join, gom trước theo customer/day có thể sai. Cần xử lý time-aware mapping hoặc thay grain.
5. Baseline: `20/60 × 8 × 0,50 = 1,33 USD/lần`, tức **40,00 USD/30 lần**. Phương án mới: `8/60 × 8 × 0,50 = 0,53 USD/lần`, tức **16,00 USD/30 lần**. Tiết kiệm compute giả định khoảng **24 USD/tháng (60%)**; chưa tính scans, egress, lưu trữ, retry, autoscaling và maintenance.
6. Dùng cùng input snapshot, môi trường/resource và số lần chạy đại diện; kiểm tra đủ khóa và revenue theo ngày/vùng, null, dimension missing/duplicate, hot key, rerun; ghi Spark UI/shuffle/spill/cost trước–sau. Chỉ publish khi đạt điều kiện DQ/SLA, lưu artifact và có đường phục hồi bảng gold nếu thay đổi tạo dữ liệu sai.

## 15. Checklist áp dụng

- [ ] Xác định grain và uniqueness của hai phía join trước khi tối ưu.
- [ ] Kiểm tra join fanout, NULL key, data contract và điều kiện SCD2/time-valid.
- [ ] Thu baseline về runtime, bytes scanned, shuffle, spill, task p95/max và chi phí.
- [ ] Áp partition pruning, predicate/column pruning theo khả năng engine.
- [ ] Đo kích thước thật trước khi chọn broadcast; kiểm tra physical plan.
- [ ] Kiểm tra statistics, AQE và bố cục file/partition thay vì chỉ điều chỉnh cấu hình.
- [ ] Chứng minh pre-aggregation giữ nguyên kết quả; xử lý AVG, distinct và precision đúng.
- [ ] Xác định hot key từ dữ liệu và xác nhận skew trong runtime metrics.
- [ ] Chỉ dùng hot-key split/salting khi lợi ích đo được lớn hơn chi phí/độ phức tạp.
- [ ] Đối soát phiên bản baseline/optimized theo composite key, COUNT, SUM và NULL.
- [ ] Kiểm chứng late data, retry, incremental và streaming state khi liên quan.
- [ ] So sánh chi phí compute, scan, storage và vận hành trên cùng điều kiện đại diện.
- [ ] Ghi rõ giả thuyết, bằng chứng A/B, owner, rollout, alert và rollback.

## Kết luận

**Tối ưu join, tổng hợp và dữ liệu lệch là bài toán đồng thời về tính đúng đắn, phân bố công việc và chi phí.** Việc lọc dữ liệu sớm, kiểm tra cardinality, chọn join strategy thích hợp và tổng hợp trước join có thể tạo cải thiện lớn trước khi cần tới kỹ thuật khó như salting. Khi xuất hiện hot key, phải kết hợp phân bố khóa với Spark runtime metrics, AQE và thử nghiệm thực tế để chọn cách xử lý có lợi.

Trong warehouse/lakehouse vận hành theo DataOps, một tối ưu chỉ nên được chấp nhận khi **kết quả dữ liệu không đổi theo hợp đồng, hiệu năng cải thiện trên benchmark có thể tái hiện, tổng chi phí phù hợp và đường triển khai/khôi phục được kiểm soát**. Như vậy đội Data Engineering vừa đáp ứng SLA cho consumer vừa tránh đẩy rủi ro nghiệp vụ sang phía downstream.
