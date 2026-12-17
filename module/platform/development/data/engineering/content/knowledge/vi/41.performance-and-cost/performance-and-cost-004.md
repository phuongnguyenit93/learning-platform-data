# Giảm dữ liệu đọc bằng pruning, pushdown và projection

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **partition pruning**, **file/row-group pruning (data skipping)**, **predicate pushdown** và **column projection**; giải thích dữ liệu được bỏ qua ở tầng nào.
2. Viết điều kiện lọc và phép chọn cột để các engine SQL, Spark, Parquet và hệ thống lưu trữ tận dụng được metadata và khả năng đọc chọn lọc.
3. Đọc kế hoạch thực thi, đặc biệt các dấu hiệu **PartitionFilters**, **PushedFilters**, **DataFilters**, **ReadSchema**, cùng metric scan thực tế.
4. Đề xuất cách phân vùng, sắp xếp, gom file và tổ chức bảng trong warehouse/lakehouse nhằm giảm I/O mà không tạo quá nhiều file nhỏ.
5. Tính một **ước lượng chi phí dựa trên các giả định được công bố**, phân biệt dữ liệu logic, byte đọc thực tế và đơn vị bị nhà cung cấp tính phí.
6. Kiểm chứng tối ưu hóa bằng thử nghiệm có đối chứng, giữ nguyên kết quả nghiệp vụ, chất lượng, độ tươi và khả năng chạy lại pipeline.

## 1. Vì sao byte đọc quan trọng với hiệu năng và chi phí?

Trong Data Engineering, một truy vấn tính tổng doanh thu ngày hôm qua không nên phải quét nhiều năm dữ liệu giao dịch nếu chỉ vài phân vùng, hàng hoặc cột liên quan. Lượng dữ liệu phải truy xuất ảnh hưởng tới:

- **I/O và độ trễ:** đọc file từ object storage hoặc hệ thống nguồn, truyền byte qua mạng, giải nén và giải mã cột.
- **CPU và bộ nhớ:** xử lý nhiều hàng/cột hơn, phát sinh shuffle, spill hoặc số task lớn.
- **Chi phí:** mức sử dụng compute, số byte được dịch vụ tính phí quét, yêu cầu API storage và truyền dữ liệu; cơ chế tính phí khác nhau theo engine/nền tảng.
- **Khả năng đáp ứng SLO:** pipeline batch có thể bỏ lỡ hạn công bố, pipeline streaming tăng backlog và dashboard chậm trả kết quả.

Tuy nhiên, **ít byte đọc không tự động đồng nghĩa truy vấn nhanh nhất hoặc rẻ nhất**. Có thể mất thêm CPU để lọc, nhiều request metadata vì file nhỏ, hoặc tăng chi phí ghi/bảo trì khi tổ chức lại dữ liệu. Cần so sánh **kết quả đúng + thời gian + tài nguyên + chi phí thực đo**, không chỉ nhìn một con số trong EXPLAIN.

Ba cơ chế chính bổ sung nhau:

| Cơ chế | Bỏ qua cái gì? | Xảy ra ở đâu? | Ví dụ |
|---|---|---|---|
| **Pruning** | Phân vùng, file hoặc row group chắc chắn không phù hợp | Bộ lập kế hoạch, metadata/catalog, file reader | Chỉ xem thư mục business_date=2026-12-10 |
| **Predicate pushdown** | Đưa điều kiện lọc xuống nguồn/scan để loại dữ liệu càng sớm càng tốt | JDBC source, columnar reader, scan operator | Đẩy payment_status = 'SUCCEEDED' vào Parquet scan khi được hỗ trợ |
| **Projection / column pruning** | Cột không cần cho kết quả và các biểu thức liên quan | Optimizer và file/column reader | Chỉ đọc tenant_id, payment_status, business_date, amount_vnd thay vì cả email, JSON, ghi chú |

**Cần tách cơ chế ra khỏi kết quả đo:** engine có thể ghi nhận một predicate là pushed nhưng reader vẫn phải đọc row group vì mọi row group có thể chứa giá trị phù hợp. Ngược lại, partition pruning có thể bỏ cả file mà không cần đọc dữ liệu hàng/cột.

## 2. Pruning: không đọc phần dữ liệu chắc chắn không cần

### 2.1. Partition pruning

Giả sử bảng **silver.order_items** lưu Parquet và được chia theo **business_date**:

~~~text
silver/order_items/
  business_date=2026-12-09/
    part-00001.parquet
    part-00002.parquet
  business_date=2026-12-10/
    part-00001.parquet
    part-00002.parquet
  business_date=2026-12-11/
    part-00001.parquet
    part-00002.parquet
~~~

Với truy vấn chỉ lấy ngày **2026-12-10**, engine có thể đọc metadata phân vùng và **chỉ mở các file trong phân vùng ngày đó**. Đây là **partition pruning**. Giá trị partition có thể được lưu trong đường dẫn, catalog hoặc metadata bảng; cách hiện thực tùy định dạng lưu trữ và engine.

~~~sql
SELECT tenant_id, SUM(amount_vnd) AS gmv_vnd
FROM silver.order_items
WHERE business_date = DATE '2026-12-10'
  AND payment_status = 'SUCCEEDED'
GROUP BY tenant_id;
~~~

Để tận dụng cơ chế này:

1. Cột **business_date** phải thực sự là cột phân vùng (hoặc có quan hệ phân vùng mà optimizer hiểu), không chỉ là một cột DATE trong schema.
2. Điều kiện lọc phải đủ rõ để engine suy ra phạm vi phân vùng.
3. Kiểu dữ liệu và múi giờ của điều kiện phải đúng với định nghĩa ngày nghiệp vụ.
4. Phải xác minh engine thực sự bỏ qua phân vùng trong plan/metric; không suy từ việc truy vấn có WHERE.

**Chú ý:** nếu dữ liệu được phân vùng theo **ingestion_date**, nhưng truy vấn lọc **business_date**, không tự nhiên có pruning theo business_date. Sự kiện ngày 10/12 có thể đến lúc 11/12; tự ép thêm ingestion_date = 10/12 để giảm scan sẽ **làm mất dữ liệu đến muộn**. Chỉ bổ sung điều kiện phân vùng khác khi chứng minh nó không làm thay đổi tập kết quả theo hợp đồng dữ liệu.

### 2.2. Data skipping ở cấp file/row group

Ngay trong một phân vùng ngày, có thể có nhiều file Parquet. Metadata cột thường cho phép engine biết các thống kê như **minimum, maximum, null count** theo row group hoặc theo file nếu định dạng/bảng có lưu.

Ví dụ, các row group đã được tổ chức theo **tenant_id**:

| Row group | Min tenant_id | Max tenant_id | Có thể bỏ qua khi lọc T_A? |
|---|---|---|---|
| RG-01 | T_A | T_A | Không; có thể chứa T_A |
| RG-02 | T_B | T_B | **Có**, nếu thống kê đáng tin |
| RG-03 | T_A | T_C | Không kết luận được |

Với **tenant_id = 'T_A'**, row group RG-02 được loại mà không cần đọc dữ liệu hàng của nó. RG-03 có thể chứa hoặc không chứa T_A; thống kê min/max không đủ để khẳng định nên vẫn có thể phải đọc.

Điều kiện để file/row-group skipping hiệu quả:

- Dữ liệu có phân bố thuận lợi: các giá trị được **gom hoặc sắp xếp** tương đối theo khóa lọc.
- Metadata thống kê tồn tại, đúng kiểu dữ liệu, được engine đọc và đáng tin.
- Điều kiện phù hợp với khả năng phân tích thống kê của reader.

Nếu mỗi row group đều trộn hàng của hàng nghìn tenant, **min/max phủ gần toàn bộ dải giá trị** và hầu như không bỏ qua được row group nào. Việc sắp xếp hoặc clustering giúp tạo các phạm vi hẹp hơn nhưng tốn công ghi lại/bảo trì dữ liệu.

Trong lakehouse, các cơ chế như **file-level statistics, data skipping, clustering hoặc Z-order** có thể giúp cùng mục tiêu; khả năng hỗ trợ và cú pháp tùy phiên bản Delta/Iceberg/Hudi, catalog và engine. Không mặc định một tính năng được mọi reader thực thi chỉ vì bảng có metadata đó.

### 2.3. Dynamic partition pruning

Ở một số engine, phạm vi phân vùng cần đọc có thể được suy từ **kết quả phía bên kia phép JOIN**. Ví dụ tập tenant được phép trong một bảng dimension nhỏ xác định các partition cần quét ở bảng giao dịch lớn.

~~~sql
SELECT f.tenant_id, SUM(f.amount_vnd) AS gmv_vnd
FROM silver.order_items AS f
JOIN control.active_tenants AS t
  ON f.tenant_id = t.tenant_id
WHERE t.region = 'VN'
  AND f.business_date = DATE '2026-12-10'
  AND f.payment_status = 'SUCCEEDED'
GROUP BY f.tenant_id;
~~~

**Dynamic partition pruning** chỉ hữu ích nếu phía bảng lớn được partition phù hợp, optimizer hỗ trợ và chiến lược JOIN cho phép dùng tập khóa để loại phân vùng. Nếu bảng chỉ partition theo business_date, JOIN tenant_id không tự biến thành pruning theo tenant. Đừng tạo hàng trăm nghìn partition theo tenant chỉ để hy vọng tối ưu JOIN; phải cân nhắc cardinality, kích thước file và nhu cầu truy vấn thực tế.

## 3. Predicate pushdown: lọc càng gần nguồn càng tốt

**Predicate pushdown** là tối ưu cho phép một filter được thực thi bởi thành phần nằm gần dữ liệu thay vì đợi toàn bộ hàng được đưa lên một operator ở tầng trên.

Ví dụ:

~~~sql
SELECT SUM(amount_vnd) AS gmv_vnd
FROM silver.order_items
WHERE business_date = DATE '2026-12-10'
  AND tenant_id = 'T_A'
  AND payment_status = 'SUCCEEDED';
~~~

Filter **tenant_id** và **payment_status** có thể được đưa xuống Parquet reader. Tùy dữ liệu và reader, điều này có thể:

- Dùng thống kê để loại file/row group không phù hợp.
- Đọc hoặc giải mã ít dữ liệu hơn trong các phần reader hỗ trợ lọc sớm.
- Giảm số hàng truyền lên Spark operator, JOIN hoặc aggregate.

**Không phải mọi filter pushed đều làm giảm số byte trên object storage.** Nếu mọi row group đều có cả trạng thái SUCCEEDED và FAILED, Parquet reader có thể vẫn phải đọc các page/column chunk chứa chúng. Khi đó pushdown giúp giảm xử lý ở tầng trên nhưng không thể giả định scan byte giảm tương ứng tỷ lệ hàng bị lọc.

### 3.1. Pushdown về hệ thống bên ngoài

Với nguồn JDBC như PostgreSQL, connector có thể đẩy **WHERE**, danh sách cột hoặc thậm chí aggregate/limit xuống SQL server tùy hỗ trợ. Nếu được push xuống:

~~~sql
-- Điều kiện minh họa được thực thi trên PostgreSQL.
SELECT tenant_id, amount_vnd
FROM orders
WHERE business_date = DATE '2026-12-10'
  AND payment_status = 'SUCCEEDED';
~~~

Lợi ích có thể là **ít hàng/cột đi qua mạng** và tận dụng index tại nguồn. Nhưng cần kiểm tra:

- Predicate có thực sự được connector chuyển thành query nguồn không?
- Nguồn có index/plan tốt cho filter đó không?
- Truy vấn có tạo quá tải lên database giao dịch hay lock/tải đột biến không?
- Kiểu dữ liệu, null và cách chuyển timezone giữa engine có giữ nguyên ngữ nghĩa không?

Pushdown không phải lý do để chuyển toàn bộ workload phân tích nặng sang OLTP. Có khi ingest đủ dữ liệu vào lakehouse rồi xử lý theo lô sẽ tốt hơn cho độ ổn định tổng thể.

### 3.2. Điều kiện dễ hay khó tối ưu

| Kiểu biểu thức | Ví dụ | Nhận xét |
|---|---|---|
| **Lọc trực tiếp cột** | business_date = DATE '2026-12-10' | Dễ nhận biết phạm vi partition |
| **Lọc khoảng nửa mở** | event_time_utc >= t0 AND event_time_utc < t1 | Thường thuận lợi cho thống kê/range scan |
| **Biến đổi cột trong WHERE** | DATE_FORMAT(event_time_utc, 'yyyy-MM-dd') = '...' | Có thể khó pushdown hoặc skipping; tùy optimizer |
| **UDF phức tạp** | custom_normalize(status) = 'SUCCEEDED' | Connector thường không hiểu logic hàm |
| **OR trên nhiều cột** | tenant_id = 'T_A' OR amount_vnd > 0 | Có thể phải giữ nhiều file/row group |
| **Ép kiểu không nhất quán** | CAST(business_date AS STRING) = '2026-12-10' | Có thể làm giảm hiệu quả; optimizer đôi khi khôi phục được |

Đây là **khuynh hướng**, không phải quy tắc tuyệt đối. Một optimizer có thể đơn giản hóa biểu thức và vẫn prune được. Phải kiểm tra **physical plan và scan metrics** trên engine/phiên bản đang dùng.

Với ngày theo giờ Việt Nam nhưng **event_time_utc** lưu timestamp UTC, phạm vi của ngày **2026-12-10** là:

~~~sql
-- Ví dụ khi session timezone đã đặt UTC và cột có đúng
-- ngữ nghĩa timestamp UTC; cú pháp timestamp tùy engine.
WHERE event_time_utc >= TIMESTAMP '2026-12-09 17:00:00'
  AND event_time_utc < TIMESTAMP '2026-12-10 17:00:00'
~~~

Việc đổi điều kiện **DATE(event_time_utc)** sang khoảng thời gian có thể tăng khả năng pushdown, nhưng phải **giữ đúng timezone nghiệp vụ**. Với engine có kiểu timestamp có/không có múi giờ, cần kiểm tra hành vi session và test các mốc sát nửa đêm.

## 4. Projection: chỉ đọc những cột cần thiết

Trong file columnar như Parquet hoặc ORC, dữ liệu được lưu theo cột trong từng row group. **Column projection** cho phép reader bỏ các column chunk không cần dùng, thay vì giải nén/giải mã toàn bộ bản ghi.

Ví dụ bảng nguồn có 20 cột, trong đó **customer_email**, **shipping_address** và **raw_payment_payload** lớn và nhạy cảm. Để tính GMV theo tenant/ngày, chỉ cần:

- **business_date** để giới hạn ngày;
- **tenant_id** để lọc hoặc nhóm;
- **payment_status** để chọn trạng thái hợp lệ;
- **amount_vnd** để tính tổng.

~~~sql
SELECT tenant_id, SUM(amount_vnd) AS gmv_vnd
FROM silver.order_items
WHERE business_date = DATE '2026-12-10'
  AND payment_status = 'SUCCEEDED'
GROUP BY tenant_id;
~~~

Query không cần đọc email, địa chỉ, JSON gốc hay ghi chú. **Cột dùng trong WHERE/JOIN/GROUP BY vẫn có thể cần được scan dù không xuất hiện ở SELECT**. Tùy bảng, cột partition có thể được lấy từ metadata đường dẫn chứ không từ column chunk của file.

So sánh với:

~~~sql
SELECT *
FROM silver.order_items
WHERE business_date = DATE '2026-12-10';
~~~

Truy vấn thứ hai **trả về mọi cột** nên khó hưởng lợi từ projection và có nguy cơ truyền/hiển thị cả PII không cần thiết. Tuy nhiên, **SELECT * ở CTE trung gian chưa chắc gây full scan** nếu optimizer chứng minh các cột không được sử dụng về sau và thực hiện column pruning. Không đánh giá chi phí chỉ dựa trên câu chữ SQL; hãy xem **ReadSchema** hoặc thông tin tương đương trong plan.

### 4.1. Projection với JOIN

Nếu phép JOIN chỉ cần khóa liên kết và một thuộc tính nhóm, giảm cột ngay ở nguồn giúp giảm số byte đi qua JOIN/shuffle:

~~~sql
SELECT p.category_id, SUM(o.amount_vnd) AS gmv_vnd
FROM silver.order_items AS o
JOIN silver.products AS p
  ON o.product_id = p.product_id
WHERE o.business_date = DATE '2026-12-10'
  AND o.payment_status = 'SUCCEEDED'
GROUP BY p.category_id;
~~~

Về logic, phía **o** cần **business_date, payment_status, product_id, amount_vnd**; phía **p** cần **product_id, category_id**. Engine có thể prune cột không dùng của cả hai nguồn, làm giảm dữ liệu đọc lẫn dữ liệu tham gia shuffle. Muốn truy vấn ra đúng, phải xác minh **products.product_id** không tạo nhiều hàng JOIN không mong đợi, nhất là với dimension SCD Type 2 có nhiều phiên bản mỗi khóa.

### 4.2. Projection ở lớp output cũng là quyết định bảo mật

Khi tạo bảng Gold bằng dbt hoặc Spark, **đừng giữ cả bản raw_payload và customer_email chỉ vì tiện**. Chỉ công bố các cột đúng hợp đồng consumer; kiểm tra quyền đối với bảng nguồn và output. Column pruning cải thiện hiệu năng, nhưng **không thay thế RBAC/ABAC hoặc column policy**: dữ liệu nhạy cảm vẫn phải được bảo vệ ở mọi đường truy cập.

## 5. Một query, ba tầng tối ưu

Giả sử consumer chỉ cần **GMV ngày 2026-12-10 của tenant T_A**. Quy tắc nghiệp vụ của ví dụ: chỉ tính các dòng có payment_status = SUCCEEDED, không có hoàn tiền hay thuế/phí; **amount_vnd** là số tiền của từng dòng hàng, khóa dòng là **line_id**.

### 5.1. Dữ liệu thực hành

| line_id | tenant_id | business_date | payment_status | amount_vnd | customer_email |
|---|---|---|---|---:|---|
| L001 | T_A | 2026-12-10 | SUCCEEDED | 200.000 | a@example.test |
| L002 | T_A | 2026-12-10 | SUCCEEDED | 100.000 | b@example.test |
| L003 | T_A | 2026-12-10 | FAILED | 50.000 | c@example.test |
| L004 | T_B | 2026-12-10 | SUCCEEDED | 400.000 | d@example.test |
| L005 | T_A | 2026-12-11 | SUCCEEDED | 50.000 | e@example.test |

**Kết quả đúng:** T_A, 2026-12-10 = **300.000 VND**; L003 bị loại do FAILED, L004 khác tenant, L005 khác ngày. Email đều là dữ liệu giả lập.

### 5.2. Query mục tiêu

~~~sql
SELECT
    tenant_id,
    SUM(amount_vnd) AS gmv_vnd
FROM silver.order_items
WHERE business_date = DATE '2026-12-10'
  AND tenant_id = 'T_A'
  AND payment_status = 'SUCCEEDED'
GROUP BY tenant_id;
~~~

Với dữ liệu được partition theo ngày, Parquet có thống kê theo row group và engine hỗ trợ các tối ưu tương ứng, query **có cơ hội**:

1. **Partition prune:** bỏ các ngày khác 10/12.
2. **Predicate pushdown / data skipping:** dùng tenant_id và payment_status để lọc sớm và có thể bỏ một số row group.
3. **Projection:** không đọc line_id, customer_email và các cột khác không tham gia phép tính.

Không thể suy từ câu SQL rằng chắc chắn cả ba đều có hiệu lực ở mức byte đọc. Cần xem kế hoạch và số liệu scan.

### 5.3. Ví dụ đo bằng PySpark và Parquet

Đoạn Python sau **tự tạo fixture trong thư mục tạm**, ghi Parquet partition theo business_date, truy vấn bằng Spark SQL và xác nhận kết quả. Chạy trong môi trường đã cài **PySpark/JDK tương thích**; đây là bài lab độc lập, không kết nối dữ liệu production.

~~~python
import os
import tempfile
from datetime import date
from decimal import Decimal

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    DateType, DecimalType, StringType, StructField, StructType,
)

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("pruning-pushdown-projection-lab")
    .config("spark.sql.session.timeZone", "UTC")
    .getOrCreate()
)

schema = StructType([
    StructField("line_id", StringType(), False),
    StructField("tenant_id", StringType(), False),
    StructField("business_date", DateType(), False),
    StructField("payment_status", StringType(), False),
    StructField("amount_vnd", DecimalType(18, 0), False),
    StructField("customer_email", StringType(), True),
])

rows = [
    ("L001", "T_A", date(2026, 12, 10), "SUCCEEDED", Decimal("200000"), "a@example.test"),
    ("L002", "T_A", date(2026, 12, 10), "SUCCEEDED", Decimal("100000"), "b@example.test"),
    ("L003", "T_A", date(2026, 12, 10), "FAILED", Decimal("50000"), "c@example.test"),
    ("L004", "T_B", date(2026, 12, 10), "SUCCEEDED", Decimal("400000"), "d@example.test"),
    ("L005", "T_A", date(2026, 12, 11), "SUCCEEDED", Decimal("50000"), "e@example.test"),
]

sql = """
SELECT tenant_id, SUM(amount_vnd) AS gmv_vnd
FROM lab_order_items
WHERE business_date = DATE '2026-12-10'
  AND tenant_id = 'T_A'
  AND payment_status = 'SUCCEEDED'
GROUP BY tenant_id
"""

with tempfile.TemporaryDirectory(prefix="scan_lab_") as workspace:
    path = os.path.join(workspace, "order_items")
    spark.createDataFrame(rows, schema=schema) \
         .write.mode("overwrite") \
         .partitionBy("business_date") \
         .parquet(path)

    spark.read.parquet(path).createOrReplaceTempView("lab_order_items")
    result = spark.sql(sql)
    result.explain(mode="formatted")
    output = result.collect()
    assert len(output) == 1
    assert output[0]["tenant_id"] == "T_A"
    assert output[0]["gmv_vnd"] == Decimal("300000")
    print("PASS:", output)
~~~

Với chỉ **5 dòng và 2 phân vùng**, đây là bài **quan sát logic plan và kiểm tra kết quả**, không phải benchmark I/O đáng tin. Các file nhỏ không có đủ row group để thấy hiệu ứng bỏ qua khối rõ ràng; muốn đo cần dataset lớn, kích thước file hợp lý, nhiều phân vùng và các trường hợp phân bố giá trị khác nhau.

### 5.4. Đọc Spark physical plan

Trong Spark, **EXPLAIN FORMATTED** hoặc **DataFrame.explain(mode="formatted")** có thể hiển thị một scan Parquet tương tự dạng sau (rút gọn để giải thích, **không phải output bảo đảm giống mọi phiên bản**):

~~~text
FileScan parquet ...
  PartitionFilters: [isnotnull(business_date), business_date = 2026-12-10]
  DataFilters: [isnotnull(tenant_id), tenant_id = T_A, ...]
  PushedFilters: [IsNotNull(tenant_id), EqualTo(tenant_id,T_A), ...]
  ReadSchema: struct<tenant_id:string,payment_status:string,amount_vnd:decimal(18,0)>
~~~

Đọc các trường theo thứ tự:

- **PartitionFilters:** điều kiện ở mức partition; bằng chứng optimizer nhận diện filter partition, sau đó cần đối chiếu số partition/file thực quét.
- **PushedFilters:** các điều kiện được đẩy tới reader/nguồn, **không phải** cam kết row group chắc chắn bị loại.
- **DataFilters:** filter đánh giá trên dữ liệu sau hoặc trong scan; cùng một điều kiện có thể xuất hiện ở nhiều vị trí và không phải bộ đếm byte.
- **ReadSchema:** các cột vật lý cần lấy từ file. Cột partition có thể không xuất hiện ở đây vì được suy từ metadata đường dẫn.
- **Exchange/Aggregate** nếu có: mức shuffle và tổng hợp sau scan, không phải phần pruning trực tiếp.

Với Spark có Adaptive Query Execution (AQE), plan ban đầu có thể khác plan cuối; khi đo cần xem **SQL UI và scan metrics sau action**, không chỉ EXPLAIN lúc chưa thực thi.

### 5.5. Cần đo những metric nào?

| Metric | Đơn vị/ý nghĩa | Giải thích |
|---|---|---|
| **Số partition/file được scan** | partition, file | Có loại được vùng dữ liệu không liên quan không? |
| **Bytes read / scan bytes** | byte thực đọc theo định nghĩa engine | Có tiết kiệm I/O không? |
| **Input rows / output rows** | bản ghi | Phân biệt filter sớm với số hàng sau aggregate |
| **File listing / metadata time** | ms, request | Phát hiện overhead khi có nhiều file nhỏ |
| **CPU time, task time** | ms hoặc core-seconds | Scan ít hơn nhưng giải mã/filter có tốn CPU hơn không? |
| **Shuffle read/write, spill** | byte | Projection/filter có làm giảm dữ liệu shuffle không? |
| **End-to-end latency** | giây | Query/dashboard hoặc job có đáp ứng SLO không? |
| **Billed bytes/compute usage** | đơn vị hóa đơn của nhà cung cấp | Tiết kiệm hạ tầng có chuyển thành giảm tiền không? |

Tên metric cụ thể có thể khác giữa Spark UI, warehouse và nền tảng đo chi phí. **Output rows sau GROUP BY không nói được số hàng phải đọc ban đầu**. Cache có thể làm bytes từ storage thấp hơn, nên phải ghi rõ thử nghiệm lạnh/ấm và chính sách cache khi so sánh.

## 6. Ước lượng lượng dữ liệu đọc và chi phí

Giả sử một bảng Parquet có **365 phân vùng ngày**, mỗi phân vùng lưu khoảng **8 GiB dữ liệu nén**. Tổng dữ liệu trong bảng:

**365 × 8 GiB = 2.920 GiB ≈ 2,852 TiB** (quy ước 1 TiB = 1.024 GiB).

Để phân tích đơn giản, giả định các tầng tối ưu mang lại hiệu ứng sau khi chạy **cùng một truy vấn nghiệp vụ** trên hai thiết kế lưu trữ khác nhau:

| Bước | Giả định về byte scan | Byte ước tính còn lại |
|---|---|---:|
| Thiết kế không có khả năng bỏ vùng, phải scan cả bảng | 365 × 8 GiB | **2.920 GiB** |
| **Partition pruning** trên ngày D | Chỉ còn một phân vùng 8 GiB | **8 GiB** |
| **Projection** | Các column chunk cần thiết chiếm **25% byte nén** của ngày đó | **2 GiB** |
| **Data skipping/pushdown** | Một nửa column chunk/row group liên quan được bỏ qua bằng metadata hoặc cơ chế reader | **1 GiB** |

Đây là **mô hình giả định**, không phải thông số bảo đảm: 25% không được suy từ “dùng 4 trên 20 cột” vì cột có kích thước và độ nén khác nhau; tỷ lệ 50% skipping còn phụ thuộc cách sắp xếp và thống kê. Phép nhân các tỷ lệ cũng chỉ dùng được khi phạm vi đo được định nghĩa nhất quán, không đếm hai lần cùng một lượng byte đã được loại.

Trong mô hình đó:

- Tỷ lệ dữ liệu phải đọc sau tối ưu so với mốc toàn bảng: **1 / 2.920 ≈ 0,03425%**.
- Mức giảm byte ước tính: **(2.920 − 1) / 2.920 ≈ 99,96575%**.
- Nhưng **đây không phải tỷ lệ giảm tổng chi phí 99,96575%**: compute khởi tạo, metadata requests, lưu trữ, phí truyền dữ liệu, cache và cách tính phí scan có thể khác.

Nếu nhà cung cấp có đơn giá giả định **r** cho mỗi GiB *bị tính phí quét*, thì:

~~~text
scan_cost_before = billed_scan_GiB_before * r
scan_cost_after  = billed_scan_GiB_after  * r
estimated_saving = scan_cost_before - scan_cost_after

total_cost = scan_cost + compute_cost + storage_requests
             + data_transfer + maintenance_and_rewrite_cost
~~~

**Billed scan bytes không nhất thiết bằng compressed bytes trên object storage.** Có dịch vụ tính theo byte logic trước nén, có dịch vụ tính theo compute-time hoặc mô hình giá khác. Hãy lấy số liệu billing thực tế/contract của nền tảng thay vì áp trực tiếp 2.920 GiB và 1 GiB vào hóa đơn nếu nhà cung cấp đo theo cách khác.

### 6.1. Không tối ưu chi phí bằng cách thay đổi kết quả

Để phép so sánh có ý nghĩa, hai phương án phải trả **cùng tập kết quả** theo cùng business_date, timezone, cutoff, trạng thái thanh toán và quy tắc khử trùng lặp. Nếu query mới đọc ít hơn vì vô tình loại các giao dịch đến muộn thì kết quả giảm byte **không phải thành công**.

Một phương án nhanh hơn nhưng vượt ngân sách do duy trì hàng chục nghìn partition, chạy compact thường xuyên hoặc tốn tài nguyên shuffle cũng chưa chắc rẻ hơn trên toàn bộ vòng đời.

## 7. Thiết kế layout dữ liệu để pruning và pushdown phát huy tác dụng

Tối ưu query không chỉ là sửa WHERE. Với lakehouse, **định dạng file, partition key, kích thước file, thứ tự dữ liệu và metadata** quyết định có thể bỏ qua bao nhiêu dữ liệu trước khi giải mã.

### 7.1. Chọn khóa partition theo workload, không theo thói quen

| Phương án | Phù hợp khi | Đánh đổi |
|---|---|---|
| **Partition theo business_date** | Phần lớn truy vấn/filter và backfill theo ngày | Nếu mỗi ngày quá ít dữ liệu sẽ sinh partition/file nhỏ |
| **Partition theo tháng** | Khối lượng ít hơn hoặc truy vấn thường theo tháng | Query một ngày có thể quét phần lớn dữ liệu tháng |
| **Partition theo ingestion_date** | Vận hành ingest/replay theo thời điểm nhận | Truy vấn theo ngày nghiệp vụ có thể không prune đúng |
| **Partition theo tenant_id** | Số tenant ít, mỗi tenant có lượng dữ liệu đủ lớn và thường đọc riêng | Số tenant cao dễ tạo rất nhiều partition nhỏ |
| **Kết hợp ngày + tenant** | Cả hai chiều có cardinality được kiểm soát và dữ liệu lớn | Số tổ hợp partition tăng nhanh, chi phí metadata/ghi tăng |
| **Partition theo giá trị băm/bucket** | Một số engine hỗ trợ phân phối dữ liệu theo khóa | Không tương đương partition theo tenant; cần xác minh optimizer tận dụng được |

Ví dụ **365 ngày × 2.000 tenant = 730.000 tổ hợp partition tiềm năng** nếu mỗi tenant/ngày đều có dữ liệu. Một thiết kế như vậy dễ phát sinh hàng trăm nghìn đường dẫn và file nhỏ. Thường hợp lý hơn là partition theo **ngày**, sau đó **cluster/sort theo tenant_id** nếu workload hay lọc tenant.

Khi đổi partition scheme, không chỉ sửa câu SQL; phải đánh giá tác động tới **write path, incremental MERGE, compaction, retention, backfill, schema evolution, quyền truy cập và job downstream**.

### 7.2. File size và số lượng file

Một partition 8 GiB được chia thành vài chục file Parquet có thể thuận lợi hơn hàng chục nghìn file vài KB vì:

- ít thao tác listing/open file hơn;
- ít overhead metadata và scheduler hơn;
- reader có cơ hội đọc tuần tự hơn;
- việc lưu trữ thống kê theo file/row group dễ khai thác hơn.

Ngược lại, một file đơn quá lớn có thể hạn chế song song hoặc làm thay đổi hành vi phục hồi. Một số hệ thống nhắm tới cỡ file **vài trăm MiB** như điểm khởi đầu, nhưng **không tồn tại kích thước tối ưu phổ quát**. Kiểm tra kích thước nén, số row group, khả năng split, cấu hình engine, độ biến thiên dữ liệu và chi phí rewrite.

**Compaction** có thể giảm file nhỏ sau nhiều micro-batch; nó tạo thêm công việc đọc/ghi và có thể gây xung đột với job ghi đồng thời nếu không dùng cơ chế transaction phù hợp. Nên chạy theo chính sách có điều kiện, đo lượng file được gom và chi phí phát sinh.

### 7.3. Sort/clustering và thống kê

Nếu một partition chứa nhiều tenant trộn đều, thống kê min/max của mỗi row group có thể trải rộng từ T_A đến T_Z. Một lần sắp xếp theo **tenant_id, payment_status** có thể đặt các hàng gần nhau, khiến nhiều row group không chứa tenant cần đọc và bị skip.

Tuy nhiên:

- Sắp xếp **không tự động** khiến mọi query nhanh hơn; workload lọc theo product_id thay vì tenant_id có thể không hưởng lợi.
- Nếu **payment_status** chỉ có vài giá trị nhưng rải đều, thống kê min/max đơn lẻ có thể không phân biệt tốt. Kỹ thuật encoding, dictionary hoặc bloom filter chỉ hữu ích khi reader hỗ trợ.
- Thống kê **min/max** có giới hạn với chuỗi dài, NULL, NaN hoặc kiểu dữ liệu phức tạp.
- Trạng thái clustering có thể suy giảm sau nhiều lần append/update; cần kế hoạch bảo trì và chi phí ghi lại.

Các lệnh bảo trì như **OPTIMIZE, clustering, ZORDER, rewrite data files** tùy sản phẩm và phiên bản bảng. Không sao chép một câu lệnh của một engine sang hệ thống khác rồi mặc định semantics giống nhau.

### 7.4. Layout nào dành cho truy vấn nào?

~~~mermaid
flowchart TD
    W["Truy vấn thường lọc theo gì?"] --> D{"Lọc theo ngày/kỳ dữ liệu?"}
    D -- "Có" --> P["Chọn partition ngày hoặc tháng tùy kích thước"]
    D -- "Không" --> O["Xem xét layout dựa trên workload thực"]
    P --> T{"Có lọc tenant / product thường xuyên?"}
    T -- "Có" --> C["Cân nhắc sort hoặc clustering trong partition"]
    T -- "Không" --> F["Giữ layout đơn giản, file cân đối"]
    C --> M["Đo số file/row group bỏ qua, chi phí rewrite"]
    F --> M
    O --> M
    M --> V["Đối chiếu kết quả, latency và tổng chi phí"]
~~~

Sơ đồ chỉ là **quy trình quyết định**, không phải công thức tự động chọn partition. Phải đo trên workload đại diện, kể cả truy vấn dashboard, tính toán định kỳ, truy vấn ad hoc và quy trình ghi/chạy bù.

## 8. Viết SQL dễ tối ưu mà không đổi nghiệp vụ

### 8.1. Ưu tiên điều kiện trên cột gốc khi có thể

Một filter có hàm bao quanh cột có thể khiến nguồn khó sử dụng index hoặc thống kê:

~~~sql
-- Dạng có thể khó tận dụng range statistics.
WHERE DATE_FORMAT(event_time_utc, 'yyyy-MM-dd') = '2026-12-10'
~~~

Nếu muốn xét một ngày theo UTC, biểu thức khoảng nửa mở phù hợp hơn:

~~~sql
WHERE event_time_utc >= TIMESTAMP '2026-12-10 00:00:00'
  AND event_time_utc < TIMESTAMP '2026-12-11 00:00:00'
~~~

**Hai truy vấn trên chỉ tương đương khi DATE_FORMAT và TIMESTAMP được đánh giá theo cùng timezone UTC** và dữ liệu có cùng kiểu/ngữ nghĩa. Nếu ngày nghiệp vụ theo Việt Nam, phải dùng mốc UTC tương ứng như mục 3.2. Nếu event timestamp không có timezone nhưng đại diện cho thời gian địa phương, tuyệt đối không đổi filter sang UTC nếu chưa chuyển đổi dữ liệu đúng.

Tránh lọc bằng **MONTH(date_col) = 12** hoặc **YEAR(date_col) = 2026** khi mục tiêu là một khoảng ngày cụ thể; ngoài nguy cơ quét rộng còn có thể vô tình bao gồm nhiều ngày không thuộc kỳ cần phân tích. Với nhiều ngày liên tục, dùng **>= đầu kỳ** và **< đầu kỳ tiếp theo**, trong đó cả hai mốc được tính từ lịch nghiệp vụ đã thống nhất.

### 8.2. Lọc sớm không có nghĩa chuyển điều kiện tùy ý qua JOIN

Ví dụ:

~~~sql
-- Giữ cả các đơn không tìm thấy bản ghi sản phẩm.
SELECT o.line_id, p.category_id
FROM silver.order_items AS o
LEFT JOIN silver.products AS p
  ON o.product_id = p.product_id
WHERE o.business_date = DATE '2026-12-10';
~~~

Thêm điều kiện **p.category_id = 'BOOKS'** vào WHERE sẽ loại cả các hàng có sản phẩm không khớp (NULL phía phải), khiến LEFT JOIN trở thành hành vi giống INNER JOIN đối với điều kiện đó. Chuyển điều kiện vào ON lại có ngữ nghĩa khác: vẫn giữ mọi hàng phía trái. Do đó, **predicate pushdown chỉ được tối ưu trong phạm vi bảo toàn kết quả SQL**, không phải mẹo đẩy mọi filter xuống càng thấp càng tốt bằng tay.

Tương tự, đặt filter trước bước **dedup** có thể làm mất bản ghi quyết định trạng thái cuối nếu filter loại mất sự kiện update/delete mà quy tắc nghiệp vụ cần giữ. Phải định nghĩa đúng phạm vi CDC và thứ tự áp dụng quy tắc, rồi mới thay đổi kế hoạch xử lý.

### 8.3. dbt model và ranh giới vật lý

Trong dbt, một model trung gian có thể được materialize thành **view, table hoặc incremental table**. Optimizer có thể gộp một view vào query downstream và prune các cột không dùng, nhưng **một bảng đã materialize vật lý với SELECT *** sẽ thực sự lưu thêm cột, khiến tốn chi phí lưu trữ/ghi và có thể gây rủi ro phân quyền.

Mẫu SQL cho một model **chỉ tái tính các ngày trong cửa sổ**:

~~~sql
-- Mẫu dbt SQL minh họa; yêu cầu truyền start_date/end_date
-- là chuỗi ngày ISO đã kiểm tra hợp lệ.
SELECT
    tenant_id,
    business_date,
    SUM(amount_vnd) AS gmv_vnd
FROM {{ ref('stg_order_items') }}
WHERE business_date >= DATE '{{ var("start_date") }}'
  AND business_date < DATE '{{ var("end_date") }}'
  AND payment_status = 'SUCCEEDED'
GROUP BY tenant_id, business_date
~~~

**Điều kiện trên cột partition** mở cơ hội cho pruning trong một model dbt, nhưng chỉ hiệu quả nếu bảng nguồn và adapter/engine thực sự hỗ trợ. Khi chuyển thành model incremental:

1. Chọn **unique_key** phù hợp grain, ví dụ (tenant_id, business_date).
2. Dùng chiến lược MERGE/overwrite tương thích với adapter và partition.
3. Cửa sổ **start_date → end_date** phải bao phủ dữ liệu đến muộn và các ngày bị sửa; không mặc định chỉ xử lý ngày hôm qua.
4. Phân biệt **pruning nguồn** với **pruning đích của MERGE**: filter tốt trên SELECT nguồn không bảo đảm engine chỉ đọc ít file đích.
5. Khi chạy full-refresh hoặc backfill lịch sử, phải truyền phạm vi đúng; một cửa sổ ngắn cố định có thể làm tái tạo thiếu toàn bộ dữ liệu.

Nếu dùng biến Jinja trong SQL, phải kiểm tra định dạng và nguồn giá trị để tránh câu SQL không hợp lệ hoặc thao tác trên sai ngày. Các macro/cấu hình để tối ưu incremental tùy adapter, không có một câu lệnh duy nhất đúng cho mọi warehouse.

### 8.4. Spark DataFrame: dùng projection và filter rõ ràng

~~~python
from pyspark.sql import functions as F

source = spark.table("silver.order_items")

scoped = (
    source
    .where(F.col("business_date") == F.lit("2026-12-10").cast("date"))
    .where(F.col("tenant_id") == F.lit("T_A"))
    .where(F.col("payment_status") == F.lit("SUCCEEDED"))
    .select("tenant_id", "amount_vnd")
)

scoped.explain(mode="formatted")
~~~

Đoạn này giả định SparkSession **spark** đã tồn tại và bảng đã được đăng ký. Vì DataFrame thực thi lười (lazy), **explain** kiểm tra kế hoạch; phải chạy action hoặc job thực để đo lượng byte và thời gian. **select** trước hay sau **where** trong mã nguồn không nhất thiết quyết định thứ tự vật lý vì optimizer có thể sắp xếp lại khi bảo toàn semantics.

Nếu cần theo dõi order_id để kiểm tra trùng, không được loại cột đó khỏi **bước kiểm thử** chỉ vì phép tính GMV cuối không cần. Projection phải phù hợp yêu cầu của **từng tác vụ**, không làm mất thông tin cần thiết cho chất lượng, audit hoặc lineage.

## 9. Tối ưu khác nhau giữa batch, streaming và warehouse

| Kiểu hệ thống | Cơ hội tối ưu | Ràng buộc cần bảo toàn |
|---|---|---|
| **Batch lakehouse** | Filter ngày, partition/file pruning, projection, compact/clustering | Chạy bù, dữ liệu đến muộn, snapshot và quality gate |
| **Spark Structured Streaming** | Lọc/cắt cột trước shuffle hoặc sink; tối ưu trạng thái và micro-batch | Event-time semantics, watermark, stateful operation, checkpoint/replay |
| **Warehouse SQL** | Partition elimination, clustering, column pruning, materialized result/cache | Billed bytes/compute, quyền, tính đúng metric và freshness |
| **JDBC ingestion** | Đẩy WHERE/SELECT xuống nguồn khi connector hỗ trợ | Không làm quá tải OLTP, không bỏ sót CDC updates/deletes |
| **API/external file ingestion** | Chọn trường, thời gian, page hoặc partition được API hỗ trợ | Contract, phân trang, nhất quán snapshot, giới hạn rate |

### 9.1. Với batch

Pipeline tính GMV ngày D thường có thể đọc một hoặc vài partition liên quan, thay vì quét toàn bảng lịch sử. Nhưng nếu ngày D còn nhận sự kiện thanh toán muộn tới D+7, lịch xử lý incremental cần **cửa sổ sửa dữ liệu** và ghi version của bản sửa.

Nếu đọc chỉ một partition rồi công bố như thể mọi bản ghi đã đầy đủ, pipeline có thể nhanh hơn nhưng sai. **I/O tiết kiệm không được đánh đổi tính đầy đủ theo hợp đồng**.

### 9.2. Với streaming

Streaming thường xử lý các event mới, không phải chạy SELECT trên toàn lakehouse mỗi lần. Có thể giảm tài nguyên bằng cách chỉ parse các trường dùng thực sự, áp dụng filter hợp lệ trước phép JOIN/shuffle, và tránh ghi payload không cần vào sink.

Tuy nhiên:

- Không lọc mất các sự kiện xóa, hủy hoặc điều chỉnh mà một stateful processor cần.
- Lọc event trước watermark/dedup có thể thay đổi trạng thái hoặc kết quả so với lọc sau, tùy quy tắc.
- Pushdown với nguồn streaming phụ thuộc connector; Kafka consumer thường nhận bytes của message từ topic/partition trước khi Spark có thể filter payload. Vì thế filter ở Spark **không mặc nhiên giảm số byte lấy từ Kafka**, dù có thể giảm downstream compute.
- Cần đo **end-to-end latency**, backlog và state store, không chỉ bytes output.

### 9.3. Với warehouse có cache

Khi một truy vấn được trả từ **result cache**, thời gian và billed bytes có thể rất thấp dù physical layout chưa tối ưu. Khi benchmark, ghi rõ trạng thái cache và chính sách engine. Không nên dùng kết quả cached để kết luận một chiến lược partition tốt hơn, cũng không nên vô hiệu cache của production một cách tùy tiện chỉ để đo thử.

Một truy vấn BI chạy lặp nhiều lần có thể hưởng lợi từ **bảng tổng hợp Gold** phù hợp hơn so với mỗi lần cố pruning Silver. Materialization tăng chi phí storage và cập nhật, nên đánh giá **tổng chi phí của chu trình tạo bảng + các lần đọc của consumer**.

## 10. Quy trình đo trước–sau có đối chứng

Để xác minh một thay đổi thực sự giảm dữ liệu đọc, nên chạy thử nghiệm theo một quy trình có thể lặp lại.

### Bước 1: Đặt baseline và bảo toàn kết quả

Lưu **Git commit, engine/adapter version, cấu hình, snapshot đầu vào, business_date, tham số, quyền chạy và câu SQL**. Có một tập kết quả hoặc đối soát được chấp nhận làm chuẩn. Tránh so sánh query trên hai snapshot nguồn khác nhau.

### Bước 2: Tách các giả thuyết

Ví dụ:

1. **H1:** partition theo business_date loại được file của ngày khác.
2. **H2:** projection bỏ được các column chunk của trường không cần.
3. **H3:** clustering theo tenant_id làm tăng tỷ lệ row group được skip.

Thử từng thay đổi trước khi kết hợp, nếu khả thi. Nếu thay đồng thời schema, query và cluster size, khó biết yếu tố nào gây cải thiện hoặc hồi quy.

### Bước 3: Chạy trên workload đại diện

Đo cả ngày có dữ liệu ít và ngày đột biến, tenant lớn và nhỏ, truy vấn một ngày và một tháng, truy vấn có JOIN, và tác vụ backfill. Với Spark, kiểm tra SQL UI/physical plan sau khi job chạy; với warehouse, dùng query profile và billing/usage metrics theo engine.

### Bước 4: Ghi đúng đơn vị và điều kiện

| Trường đo | Baseline | Candidate | Câu hỏi |
|---|---|---|---|
| Input snapshot | snapshot-X | snapshot-X | Có cùng dữ liệu không? |
| Kết quả kiểm thử GMV | PASS | PASS | Có giữ nguyên nghiệp vụ? |
| Partition/file đã scan | Đo thực tế | Đo thực tế | Pruning có hiệu lực không? |
| ReadSchema/cột đọc | Đo từ plan | Đo từ plan | Projection có hiệu lực không? |
| Compressed bytes / scan bytes | Đo thực tế | Đo thực tế | I/O có giảm không? |
| Shuffle/spill/CPU | Đo thực tế | Đo thực tế | Có chuyển chi phí sang tầng khác không? |
| Thời gian chạy p50/p95 | Nhiều lần chạy | Nhiều lần chạy | Có cải thiện ổn định không? |
| Billed bytes/compute | Theo billing | Theo billing | Tiền có giảm không? |
| Chi phí maintenance/write | Theo quy trình | Theo quy trình | Tối ưu có đáng giá toàn vòng đời? |

Không cần cố điền số giả vào bảng đo. Giá trị đáng tin phải đến từ **môi trường và lần chạy thực tế**; mô hình ở mục 6 chỉ giúp dự kiến quy mô hiệu quả và đặt giả thuyết.

### Bước 5: Xem xét yếu tố gây nhiễu

- **Cache:** chạy lạnh/ấm hoặc ghi rõ thứ tự và chính sách cache.
- **Tài nguyên:** cùng cấu hình cluster, concurrency và giới hạn tài nguyên; tránh so sánh lúc hệ thống bị tải khác nhau.
- **File stats và layout:** cùng snapshot logic nhưng vật lý có thể khác; ghi version và số file.
- **Thời gian:** đo nhiều lần; phân tách startup/compilation time khỏi scan time.
- **Dữ liệu:** cùng cutoff, timezone, snapshot và quality state.
- **Chi phí:** kiểm tra cả compute, yêu cầu storage, compaction và phí truyền dữ liệu.

### Bước 6: Triển khai có kiểm soát

Trước khi đổi partition scheme hoặc tái tổ chức dữ liệu production:

1. Chạy **shadow/canary** trên dữ liệu và truy vấn đại diện.
2. So sánh số hàng, tổng tiền, tính duy nhất, cột bảo mật và consumer schema.
3. Xác nhận hiệu năng và chi phí sau tối ưu; không chỉ nhìn kế hoạch ban đầu.
4. Chuẩn bị **rollback/forward fix** cho layout và bảng dẫn xuất, nhất là khi đã ghi lại nhiều partition.
5. Đặt giám sát SLO, cảnh báo dữ liệu thiếu hoặc job chậm, lưu metadata của bản phát hành và snapshot.

## 11. Những lỗi dễ gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Hướng kiểm tra hoặc sửa |
|---|---|---|
| WHERE theo business_date nhưng scan mọi file | Bảng partition theo ingestion_date, kiểu dữ liệu không khớp hoặc optimizer không nhận diện filter | Đọc metadata và **PartitionFilters**, xác minh partition key thực |
| Có PushedFilters nhưng bytes read không giảm | Row group đều chứa giá trị phù hợp, stats không đủ phân biệt hoặc reader vẫn đọc page | Kiểm tra skipping metrics, phân bố khóa và file stats |
| SELECT ít cột nhưng vẫn đọc payload lớn | View/UDF yêu cầu payload, output vật lý SELECT * hoặc định dạng row-oriented | Xem **ReadSchema**, lineage expression và materialization boundary |
| Partition ngày tạo hàng triệu file | Batch nhỏ, phân vùng quá chi tiết, append liên tục | Xem phân bố file, giảm cardinality, compaction có kiểm soát |
| Query một ngày nhanh nhưng backfill tháng rất chậm | Quá nhiều file/partition, listing và task overhead lớn | Đo cả workload dài hạn, metadata time và tổng chi phí |
| Query giảm byte nhưng latency không giảm | CPU UDF/JOIN/shuffle mới là bottleneck hoặc startup time chi phối | Xem stage metrics, CPU, shuffle, skew và p95 |
| Kết quả giảm sau khi thêm filter partition | Lọc theo ingestion_date bỏ mất event đến muộn; timezone bị lệch | So sánh ID hàng nguồn/đích, hợp đồng D/D+1 và cutoff |
| MERGE incremental vẫn scan nhiều file đích | Điều kiện update không cho prune bảng đích, layout không phù hợp | Xem plan của MERGE, khóa và predicate tương thích adapter |
| Tối ưu số byte nhưng hóa đơn không giảm | Dịch vụ tính phí theo compute, có ngưỡng tối thiểu, compaction/rewrite tốn thêm | Đo billing và total cost theo kỳ đủ dài |
| Dashboard chậm dù Gold chỉ vài hàng | Semantic layer/cache, network, IAM hoặc truy vấn nguồn khác | Đo end-to-end consumer probe, không chỉ scan Gold |

## 12. Bài thực hành: chọn pruning, pushdown và projection

### Dữ kiện

Giả sử một bảng Parquet chứa **120 phân vùng ngày**, mỗi phân vùng khoảng **6 GiB nén**, cùng cấu trúc **silver.order_items** như mục 5. Dashboard chỉ cần GMV của tenant **T_A** trong ngày **2026-12-10**.

Đội vận hành đưa ra mô hình ước lượng:

- Trước tối ưu, thiết kế không cho phép bỏ vùng nên scan toàn bộ **120 × 6 GiB**.
- Sau khi thay layout, partition pruning chỉ còn **một ngày**.
- Projection giữ các column chunk chiếm **40% byte nén** của ngày đó (giả định đã đo).
- Row-group skipping tiếp tục loại được **25% byte còn lại** (giả định độc lập).

Một plan hiện tại lại cho thấy:

~~~text
PartitionFilters: []
PushedFilters: [EqualTo(payment_status,SUCCEEDED)]
ReadSchema: struct<tenant_id:string,business_date:date,
                   payment_status:string,amount_vnd:decimal(18,0),
                   customer_email:string>
~~~

**Yêu cầu:**

1. Giải thích vai trò riêng của **pruning**, **pushdown** và **projection** trong truy vấn GMV.
2. Tính số GiB theo từng bước, tỷ lệ byte còn lại và tỷ lệ giảm byte ước tính so với baseline.
3. Từ plan trên, nêu **hai vấn đề** về khả năng tối ưu và loại bằng chứng cần xem thêm trước khi kết luận.
4. Nếu bảng hiện được partition theo **ingestion_date** còn dashboard lọc business_date, có được tự thêm **ingestion_date = business_date** để giảm scan không? Giải thích trường hợp giao dịch đến muộn.
5. Đề xuất kế hoạch thử nghiệm A/B có thể chứng minh thay đổi vừa **đúng GMV** vừa **giảm tài nguyên thực**.

### Gợi ý tự đối chiếu

1. **Partition pruning:** chỉ đọc ngày D. **Predicate pushdown/data skipping:** đẩy lọc trạng thái/tenant tới reader, có thể bỏ row group hoặc giảm dữ liệu đưa lên tầng trên. **Projection:** không đọc email, line_id và các trường không cần; cột dùng để lọc vẫn cần ở scan.
2. Baseline **720 GiB**. Partition pruning còn **6 GiB**. Projection còn **6 × 40% = 2,4 GiB**. Skipping thêm 25% còn **2,4 × 75% = 1,8 GiB**. Phần byte còn lại = **1,8/720 = 0,25%**; mức giảm ước tính = **99,75%**. Đây không phải cam kết giảm hóa đơn 99,75%.
3. **PartitionFilters rỗng**: chưa có bằng chứng pruning theo ngày; cần kiểm tra partition key, kiểu và số file thực đọc. **ReadSchema còn customer_email**: có thể đọc cột không cần; kiểm lại query, view hoặc bước materialize. **PushedFilters** chỉ cho biết một predicate được đẩy, không khẳng định row-group skipping hay byte scan đã giảm. Xem Spark SQL UI/engine scan metrics.
4. **Không được tự thêm.** Một order có business_date=10/12 có thể chỉ được ingest ngày 11/12; điều kiện bằng nhau sẽ loại nó và làm sai dữ liệu. Cần thiết kế lại layout theo ngày nghiệp vụ hoặc dùng phạm vi ingest được chứng minh bao phủ dữ liệu đến muộn, có cutoff/window đã thỏa thuận.
5. Dùng cùng snapshot, cùng business_date/tenant, cùng SQL logic và phiên bản engine; đối soát kết quả **300.000 VND** trên fixture, các kỳ thực tế trên nguồn đáng tin; đo file/partition/column scan, bytes, CPU, shuffle, latency p50/p95, chi phí compute/storage/compaction. Lặp lại dưới điều kiện cache và tải được ghi nhận, chỉ chuyển production khi quality/SLO không hồi quy.

## Ghi nhớ

**Pruning bỏ qua những phần dữ liệu không cần mở; predicate pushdown đưa phép lọc xuống gần nguồn; projection chỉ đọc những cột cần cho phép tính.** Cả ba giúp giảm lượng I/O nhưng hiệu quả phụ thuộc **layout, metadata, connector, engine và workload**. Hãy viết điều kiện lọc đúng theo partition/timezone, xem physical plan, đo scan bytes và chi phí thực tế, đồng thời giữ **nguyên vẹn kết quả nghiệp vụ, late data, quality gates và quyền truy cập**. Trong lakehouse/warehouse, tối ưu tốt nhất là tối ưu **toàn chu trình đọc–ghi–bảo trì–phục vụ consumer**, không chỉ một truy vấn chạy nhanh trên dữ liệu thử.
