# Tối ưu predicate pushdown, projection và partition pruning

Một truy vấn trả về vài dòng vẫn có thể đọc hàng terabyte nếu nguồn dữ liệu không được cắt giảm trước khi quét. Trong kho dữ liệu hoặc lakehouse, tối ưu tốt thường bắt đầu bằng câu hỏi: **Spark thật sự cần mở những file nào, đọc những cột nào và kiểm tra những hàng nào?**

Predicate pushdown, projection và partition pruning cùng giảm công việc ở đầu luồng, nhưng tác động lên những phần khác nhau. Hiểu đúng ranh giới giúp người làm Data Engineering thiết kế layout lưu trữ, viết biến đổi có thể tối ưu và kiểm chứng lợi ích trước khi đưa vào tác vụ định kỳ.

Bài dùng **Spark/PySpark 3.5.6**, nguồn Parquet phân vùng theo thư mục làm ví dụ chính. Mọi mã, kế hoạch phác thảo và kết quả kỳ vọng là **ví dụ giảng dạy chưa được thực thi**. Không có số đo benchmark thực tế trong bài. Dữ liệu S132 được dựng riêng; số tiền dùng đơn vị giả định **training_amount_unit**, không phải doanh thu kế toán.

## 1. Ba cơ chế và ba câu hỏi khác nhau

| Cơ chế | Câu hỏi chính | Ví dụ | Bằng chứng thường xem |
|---|---|---|---|
| Partition pruning | Có thể loại những partition lưu trữ nào? | Chỉ lấy ngày 2026-11-02, vùng north | PartitionFilters và các partition/file được chọn |
| Projection, hay column pruning | Cần đọc những cột vật lý nào? | Bỏ payload và note khi không dùng | ReadSchema ở nút scan |
| Predicate pushdown | Điều kiện nào có thể giao cho nguồn/reader? | status = 'COMPLETED', gross_amount >= 100 | PushedFilters, phần lọc còn lại và số liệu thực thi |

Predicate là biểu thức dùng để quyết định một hàng có đáp ứng điều kiện hay không. Projection là việc chọn các biểu thức/cột đầu ra; trong tối ưu đọc dữ liệu, điều quan trọng là Spark có rút gọn schema mà reader phải đọc được hay không.

Một cách hình dung đối với Parquet phân vùng:

~~~mermaid
flowchart TD
    A[Toàn bộ snapshot] --> B[Pruning theo metadata partition]
    B --> C[Các file còn được xét]
    C --> D[Chọn các column chunk cần đọc]
    D --> E[Reader áp dụng điều kiện hỗ trợ]
    E --> F[Spark kiểm tra điều kiện còn lại]
    F --> G[Biến đổi và đầu ra]
~~~

Sơ đồ diễn tả vai trò, không phải cam kết mọi reader thực hiện các bước theo một thứ tự vật lý giống nhau. Metadata và I/O có thể được xử lý kết hợp.

Cần phân biệt:

- **Partition lưu trữ**: nhóm dữ liệu theo giá trị khóa, chẳng hạn thư mục event_date=2026-11-02/region=north.
- **Partition thực thi**: phần công việc mà Spark giao cho task, chịu ảnh hưởng kích thước file, cách chia file, shuffle và các tối ưu khác.
- **Row group Parquet**: nhóm hàng trong một file, bên trong có dữ liệu theo từng cột.

repartition(100) sau khi đọc không tạo ra điều kiện chọn partition thư mục cho lần đọc trước đó. Nó thay đổi phân bố dữ liệu thực thi và thường cần shuffle. Ngược lại, loại năm thư mục không đồng nghĩa Spark luôn chỉ chạy đúng một task.

## 2. Tình huống S132: một truy vấn chọn ngày, vùng và trạng thái

Snapshot có ba ngày, hai vùng, mỗi tổ hợp ngày–vùng có hai đơn hàng. Đây là toàn bộ dữ liệu nghiệp vụ cần để giải các ví dụ và bài tập:

| order_id | event_date | region | status | gross_amount | discount_amount |
|---|---|---|---|---:|---:|
| A01 | 2026-11-01 | north | COMPLETED | 120.00 | 20.00 |
| A02 | 2026-11-01 | north | CANCELLED | 80.00 | 0.00 |
| A03 | 2026-11-01 | south | COMPLETED | 200.00 | 10.00 |
| A04 | 2026-11-01 | south | OPEN | 50.00 | 0.00 |
| A05 | 2026-11-02 | north | COMPLETED | 150.00 | 15.00 |
| A06 | 2026-11-02 | north | CANCELLED | 180.00 | 0.00 |
| A07 | 2026-11-02 | south | COMPLETED | 90.00 | 5.00 |
| A08 | 2026-11-02 | south | COMPLETED | 220.00 | 20.00 |
| A09 | 2026-11-03 | north | COMPLETED | 130.00 | 10.00 |
| A10 | 2026-11-03 | north | OPEN | 70.00 | 0.00 |
| A11 | 2026-11-03 | south | CANCELLED | 300.00 | 0.00 |
| A12 | 2026-11-03 | south | COMPLETED | 110.00 | 10.00 |

Mỗi hàng còn có note và payload là hai cột mô phỏng dữ liệu văn bản không cần cho truy vấn. Mã tạo dữ liệu ở mục 3 quy định cụ thể chúng.

Yêu cầu:

- event_date thuộc khoảng [2026-11-02, 2026-11-03).
- region bằng north.
- status bằng COMPLETED.
- gross_amount lớn hơn hoặc bằng 100.00.
- Đầu ra chỉ gồm order_id và net_amount = gross_amount - discount_amount.

Kết quả đúng duy nhất:

| order_id | net_amount |
|---|---:|
| A05 | 135.00 |

Nếu chỉ xét hai điều kiện trên khóa partition, còn hai hàng A05 và A06 trong một tổ hợp ngày–vùng. Điều kiện status loại A06. Hai hàng trong cùng partition này đều có gross_amount >= 100, nên chỉ riêng điều kiện số tiền không loại thêm hàng nào ở ca cụ thể.

Điều đó không nói reader đã đọc chính xác bao nhiêu byte hoặc bỏ được row group nào. Fixture nhỏ dùng để kiểm tra kết quả và quan sát kế hoạch; nó không đại diện hiệu năng của snapshot lớn.

## 3. Dựng snapshot có schema và layout rõ ràng

Giả định spark là SparkSession do môi trường chạy cấp. Các đoạn mã không tạo hoặc dừng session. Người học chỉ dùng một đường dẫn thử nghiệm mới, thuộc quyền sở hữu của bài thực hành.

~~~python
from datetime import date
from decimal import Decimal

from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, DateType, DecimalType,
)

schema = StructType([
    StructField("order_id", StringType(), True),
    StructField("event_date", DateType(), True),
    StructField("region", StringType(), True),
    StructField("status", StringType(), True),
    StructField("gross_amount", DecimalType(12, 2), True),
    StructField("discount_amount", DecimalType(12, 2), True),
    StructField("note", StringType(), True),
    StructField("payload", StringType(), True),
])

compact_rows = [
    ("A01", "2026-11-01", "north", "COMPLETED", "120.00", "20.00"),
    ("A02", "2026-11-01", "north", "CANCELLED", "80.00", "0.00"),
    ("A03", "2026-11-01", "south", "COMPLETED", "200.00", "10.00"),
    ("A04", "2026-11-01", "south", "OPEN", "50.00", "0.00"),
    ("A05", "2026-11-02", "north", "COMPLETED", "150.00", "15.00"),
    ("A06", "2026-11-02", "north", "CANCELLED", "180.00", "0.00"),
    ("A07", "2026-11-02", "south", "COMPLETED", "90.00", "5.00"),
    ("A08", "2026-11-02", "south", "COMPLETED", "220.00", "20.00"),
    ("A09", "2026-11-03", "north", "COMPLETED", "130.00", "10.00"),
    ("A10", "2026-11-03", "north", "OPEN", "70.00", "0.00"),
    ("A11", "2026-11-03", "south", "CANCELLED", "300.00", "0.00"),
    ("A12", "2026-11-03", "south", "COMPLETED", "110.00", "10.00"),
]

rows = [
    (
        order_id, date.fromisoformat(day), region, status,
        Decimal(gross), Decimal(discount),
        "training-note-" + order_id,
        "training-payload-" + order_id,
    )
    for order_id, day, region, status, gross, discount in compact_rows
]

source_df = spark.createDataFrame(rows, schema)

# Thay placeholder bằng URI thử nghiệm mới; không dùng bảng production.
root = "<new-owned-training-uri>/S132/orders"

(
    source_df.write
    .mode("errorifexists")
    .partitionBy("event_date", "region")
    .parquet(root)
)

orders = spark.read.schema(schema).parquet(root)
~~~

schema(schema) giữ rõ hợp đồng kiểu, đặc biệt event_date và Decimal. Đọc Parquet không cần infer kiểu từ nội dung chuỗi như CSV; thông tin schema và partition vẫn cần được Spark giải quyết khi lập nguồn dữ liệu.

Layout logic mong muốn:

~~~text
orders/
├── event_date=2026-11-01/
│   ├── region=north/part-....parquet
│   └── region=south/part-....parquet
├── event_date=2026-11-02/
│   ├── region=north/part-....parquet
│   └── region=south/part-....parquet
└── event_date=2026-11-03/
    ├── region=north/part-....parquet
    └── region=south/part-....parquet
~~~

Có sáu tổ hợp partition logic. Tên và số file thực tế trong mỗi thư mục phụ thuộc quá trình ghi; hình trên không khẳng định mỗi thư mục chỉ có đúng một file.

Trong layout thư mục Parquet kiểu này, khóa partition được lấy từ đường dẫn; cột đó không nhất thiết là column chunk trong mỗi file dữ liệu. Spark có cơ chế khám phá partition và basePath khi đọc nhánh con; xem [Partition Discovery trong tài liệu Spark 3.5.6](https://spark.apache.org/docs/3.5.6/sql-data-sources-parquet.html#partition-discovery).

## 4. Viết truy vấn có điều kiện trực tiếp và projection đủ dùng

~~~python
start_day = F.lit(date(2026, 11, 2))
end_day = F.lit(date(2026, 11, 3))
minimum_gross = F.lit(Decimal("100.00")).cast("decimal(12,2)")

result = (
    orders
    .where(
        (F.col("event_date") >= start_day)
        & (F.col("event_date") < end_day)
        & (F.col("region") == "north")
        & (F.col("status") == "COMPLETED")
        & (F.col("gross_amount") >= minimum_gross)
    )
    .select(
        "order_id",
        (
            F.col("gross_amount") - F.col("discount_amount")
        ).cast("decimal(12,2)").alias("net_amount"),
    )
)
~~~

Trong ca này:

- event_date và region là ứng viên partition pruning.
- status và gross_amount là ứng viên predicate pushdown vào reader Parquet.
- order_id, status, gross_amount và discount_amount là các cột dữ liệu cần cho đầu ra hoặc việc lọc còn lại.
- note và payload không cần đọc cho kết quả.
- event_date và region vẫn cần cho quyết định partition, dù không có trong projection cuối.

Tập cột đầu ra không phải luôn chính là tập cột reader cần. Nếu Spark còn phải kiểm tra status sau scan, nó phải có giá trị status dù người dùng không muốn xuất cột đó.

Có thể viết filter bằng SQL, với cùng giả định orders là view của snapshot trên:

~~~sql
SELECT
    order_id,
    CAST(gross_amount - discount_amount AS DECIMAL(12, 2)) AS net_amount
FROM orders_s132
WHERE event_date >= DATE '2026-11-02'
  AND event_date < DATE '2026-11-03'
  AND region = 'north'
  AND status = 'COMPLETED'
  AND gross_amount >= CAST(100.00 AS DECIMAL(12, 2));
~~~

DataFrame API và SQL đều đi qua bộ tối ưu Spark SQL trong tình huống này. Chọn cách diễn đạt rõ và kiểm tra kế hoạch thực tế; không mặc định SQL nhanh hơn hoặc API nhanh hơn chỉ vì cú pháp.

## 5. Predicate pushdown: giao điều kiện cho nguồn, không tự nhận công đã giảm I/O

### 5.1. Pushdown khác việc Spark lọc sau khi đọc

Giả sử file chứa một triệu hàng và chỉ mười hàng đạt status='COMPLETED'. Có ít nhất hai khả năng:

- Reader vẫn phải đọc phần dữ liệu cần thiết của hầu hết các row group rồi Spark loại các hàng không đạt.
- Reader có đủ metadata để chứng minh nhiều row group không thể chứa kết quả và bỏ qua chúng.

Cả hai có thể cho cùng mười hàng đầu ra. Tỷ lệ đầu ra nhỏ không chứng minh có nhiều I/O được bỏ qua.

Parquet tổ chức dữ liệu thành column chunk trong các row group, với metadata giúp reader xác định vùng cần đọc. Đây là nền tảng cho đọc chọn cột và các dạng bỏ qua dữ liệu mà reader hỗ trợ. Xem [cấu trúc file Parquet](https://parquet.apache.org/docs/file-format/). Không suy rằng mọi khả năng của định dạng đều được mọi phiên bản reader sử dụng.

Một mô hình minh họa độc lập với S132, chỉ xét predicate gross_amount >= 100.00:

| Row group giả định | Min gross | Max gross | Kết luận theo khoảng min–max |
|---|---:|---:|---|
| G1 | 10.00 | 90.00 | Có thể loại vì không hàng nào đạt |
| G2 | 95.00 | 160.00 | Phải giữ làm ứng viên |
| G3 | 170.00 | 240.00 | Không bị loại bởi điều kiện này |

Bảng giả định thống kê min–max có mặt, đáng tin cho kiểu dữ liệu đang xét và reader hỗ trợ dùng nó. G2 có thể chứa cả hàng đạt lẫn không đạt. Vì vậy “row group được giữ” chưa có nghĩa mọi hàng bên trong đều được đưa ra kết quả.

Không có thống kê hữu ích, hoặc khoảng min–max của hầu hết nhóm đều bao phủ ngưỡng, thì pushdown có thể mang lại ít lợi ích. Sắp xếp hoặc clustering phù hợp có thể tạo khoảng giá trị hẹp hơn, nhưng phải tính cả chi phí ghi và vận hành layout; không thêm một bước sort lớn chỉ vì một truy vấn mẫu.

### 5.2. Ưu tiên predicate có kiểu rõ và biểu thức nguồn nhìn thấy được

| Biểu thức | Điểm cần xem xét |
|---|---|
| gross_amount >= giá trị Decimal | So sánh trực tiếp, kiểu tương thích, thuận lợi để reader nhận |
| status = 'COMPLETED' | Dễ biểu diễn thành điều kiện nguồn nếu connector hỗ trợ |
| upper(status) = 'COMPLETED' | Hàm trên cột có thể cần Spark xử lý; không mặc định được đẩy |
| my_python_udf(status) = True | Reader Parquet thông thường không thực thi mã Python tùy ý |
| cast(raw_amount AS DECIMAL) >= 100 | Phải xử lý parse/cast và lỗi; có thể không chuyển thành filter nguồn đơn giản |
| gross_amount - discount_amount >= 100 | Điều kiện trên biểu thức, không phải tự động là filter trực tiếp trên một cột |
| status IN (...) | Khả năng chuyển đổi và ngưỡng xử lý phụ thuộc nguồn, reader và phiên bản |

Một số hàm hoặc cast có thể được Catalyst đơn giản hóa. Vì thế không kết luận “có hàm là luôn mất tối ưu”. Cách làm chắc hơn là dùng hợp đồng dữ liệu đúng kiểu, viết điều kiện trực tiếp khi tương đương, rồi xem nút scan.

Nếu nguồn lưu status nhất quán ở chữ hoa theo hợp đồng, dùng so sánh trực tiếp. Nếu nguồn còn 'completed', ' COMPLETED ' và null, bỏ upper/trim sẽ thay đổi kết quả. Khi đó cần chuẩn hóa tại lớp ingest hoặc giữ logic xử lý đúng, thay vì đổi nghĩa truy vấn để làm PushedFilters đẹp hơn.

### 5.3. AND và OR không thể chia tùy ý

Với A AND B, đẩy phần A mà nguồn hiểu có thể giảm ứng viên trước khi Spark kiểm tra đầy đủ B. Ví dụ:

~~~python
# logical_condition mô tả phần nghiệp vụ phức tạp cần giữ nguyên.
candidate = orders.where(
    (F.col("gross_amount") >= minimum_gross)
    & logical_condition
)
~~~

Đây là phác thảo, không phải đoạn mã hoàn chỉnh: logical_condition phải được định nghĩa theo nghiệp vụ.

Với A OR B, chỉ lọc A ở nguồn có thể làm mất các hàng chỉ đạt B. Chẳng hạn:

~~~text
gross_amount >= 100 OR một_quy_tắc_khác(status)
~~~

Không được bỏ các hàng gross_amount < 100 nếu chúng có thể đạt vế thứ hai. Connector và Spark chỉ được cắt giảm bằng điều kiện bảo thủ không loại nhầm kết quả. Không tự tách OR thành hai luồng rồi union mà không xét hàng trùng và cách xử lý null.

### 5.4. Null vẫn thuộc ngữ nghĩa cần bảo vệ

status='COMPLETED' không chọn hàng có status null. Thay điều kiện bằng status!='CANCELLED' cũng không tương đương: nó có thể giữ OPEN, và phép so sánh với null không tự trở thành true.

Spark SQL dùng ngữ nghĩa ba trạng thái cho nhiều phép so sánh; WHERE giữ hàng có điều kiện true. Khi cần kiểm tra thiếu giá trị, dùng IS NULL/isNull; khi cần so sánh bằng có tính đến null, xác định rõ hợp đồng rồi cân nhắc toán tử null-safe. Xem [NULL Semantics của Spark 3.5.6](https://spark.apache.org/docs/3.5.6/sql-ref-null-semantics.html).

### 5.5. Cờ bật không chứng minh hiệu quả

Có thể ghi nhận cấu hình đang có bằng:

~~~python
print(spark.conf.get("spark.sql.parquet.filterPushdown"))
print(spark.conf.get("spark.sql.parquet.enableVectorizedReader"))
print(spark.conf.get("spark.sql.parquet.recordLevelFilter.enabled"))
~~~

Trong Spark 3.5.6, filter pushdown Parquet bật mặc định; lọc native ở mức record là cấu hình riêng và có điều kiện tương tác với vectorized reader. Xem [cấu hình Parquet của Spark 3.5.6](https://spark.apache.org/docs/3.5.6/sql-data-sources-parquet.html#configuration). Không tắt vectorized reader chỉ để “tăng pushdown” nếu chưa đo toàn bộ truy vấn.

Quan trọng hơn việc một cờ là true: nguồn nào đang được dùng, predicate nào được chuyển đổi, dữ liệu có phân bố giúp bỏ qua vùng đọc hay không và cuối cùng I/O/CPU có giảm không.

## 6. Projection: chỉ đọc các cột cần cho cả kết quả lẫn điều kiện

### 6.1. Bỏ cột không dùng phải đến được reader

Với S132, đầu ra có hai cột nhưng phép tính cần hai số tiền; việc lọc còn cần status. ReadSchema của scan Parquet cần được kiểm tra để xác nhận note và payload không còn nằm trong yêu cầu đọc.

Một projection ở cuối chuỗi DataFrame vẫn có thể được Catalyst đẩy xuống nếu an toàn. Hai cách viết có thể cho cùng kế hoạch:

~~~python
# Cùng điều kiện đã định nghĩa ở mục 4.
narrow_first = orders.select(
    "order_id", "event_date", "region", "status",
    "gross_amount", "discount_amount",
)
# Tiếp tục where(...) rồi select(...) trên narrow_first.
~~~

Chọn cột sớm giúp giao diện giữa các bước rõ ràng, nhưng không tự bảo đảm nhanh hơn nếu kế hoạch tối ưu cuối giống nhau. Không bỏ status trước khi dùng nó để lọc; không bỏ khóa join trước khi join.

Đặc biệt, gọi select("*") ở một bước trung gian không luôn buộc reader đọc mọi cột: nếu không có action hoặc ranh giới ngăn tối ưu và các cột sau đó không được dùng, chúng có thể bị loại. Cần đánh giá kế hoạch cuối, không đếm số lần select trong mã.

### 6.2. Ranh giới làm Spark khó loại cột

Một số mẫu nên xem lại:

- Truyền struct chứa toàn bộ hàng vào một Python UDF, dù UDF chỉ dùng một field bên trong.
- Chuyển sang RDD hoặc xử lý đối tượng tùy ý rồi quay lại DataFrame.
- Ghi một lớp trung gian chứa mọi cột rồi mới lọc/chọn cột ở job sau.
- Materialize cache toàn bộ nguồn trước khi các truy vấn chọn cột hẹp.
- Xuất toàn bộ hàng ra JSON cho một thao tác chỉ cần vài thuộc tính.

Ví dụ my_udf(F.struct(*orders.columns)) khai báo phụ thuộc vào toàn bộ cột. Reader không thể nhìn vào Python tùy ý để chứng minh payload không cần. Nếu hàm chỉ cần status, truyền status; nếu có biểu thức Spark SQL tương đương và đúng nghĩa, cân nhắc dùng nó.

Các bước ghi trung gian và cache có thể hợp lý để tái sử dụng. Quyết định cần dựa vào nhiều truy vấn và chi phí tổng thể, không chỉ một lần scan.

### 6.3. Field lồng nhau

Nếu nguồn có struct customer chứa id, email và địa chỉ lớn, truy vấn chỉ cần customer.id nên chọn field cụ thể thay vì toàn bộ customer.

~~~python
# Ví dụ độc lập; S132 không có cột customer dạng struct.
thin_customer = another_df.select(
    "order_id",
    F.col("customer.id").alias("customer_id"),
)
~~~

Khả năng prune field lồng nhau phụ thuộc định dạng, reader và cấu hình. Spark 3.5.6 có cơ chế nested schema pruning cho Parquet/ORC; xem [SQLConf 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/catalyst/src/main/scala/org/apache/spark/sql/internal/SQLConf.scala). Xác nhận bằng schema của scan; việc bỏ field ở đầu ra chưa tự chứng minh field đó không bị đọc.

### 6.4. Chọn ít cột không có cùng lợi ích trên mọi định dạng

Parquet có lưu trữ theo cột nên việc bỏ column chunk có thể giảm đọc và giải mã dữ liệu tương ứng. Với CSV hoặc JSON dạng văn bản, parser có thể giảm một phần công việc xử lý nhưng thường vẫn cần đi qua nội dung bản ghi; không lấy tỷ lệ cột được chọn để suy ra tỷ lệ byte tiết kiệm giống nhau.

Nếu bỏ một payload lớn khỏi Parquet, lợi ích có thể đáng kể hơn bỏ nhiều cột số nhỏ. Dung lượng nén, cách mã hóa và phân bố dữ liệu đều ảnh hưởng; “đọc 4 trong 8 cột” không đồng nghĩa I/O giảm đúng 50%.

## 7. Partition pruning: thiết kế layout khớp với điều kiện truy vấn

### 7.1. Điều kiện trên khóa partition giúp loại nhóm lưu trữ

Với layout S132, điều kiện ngày chọn một nhánh trong ba ngày; điều kiện region chọn một vùng trong ngày đó. Còn một trong sáu partition logic làm ứng viên. Không cần giả định status cũng là khóa partition.

Nếu chỉ lọc status='COMPLETED' mà không lọc event_date hoặc region, các điều kiện ấy không tự biến thành partition pruning theo hai khóa hiện có. Predicate pushdown bên trong các file vẫn có thể giúp, nhưng không thay thế điều kiện chọn thư mục.

Ngược lại, nếu event_date chỉ là một cột dữ liệu trong file và nguồn không có layout/metadata partition tương ứng, gọi filter(event_date=...) không tự tạo partition pruning. Nó có thể trở thành điều kiện dữ liệu cho reader.

### 7.2. Khoảng nửa mở và kiểu dữ liệu

Đối với DateType trong S132:

~~~python
date_condition = (
    (F.col("event_date") >= F.lit(date(2026, 11, 2)))
    & (F.col("event_date") < F.lit(date(2026, 11, 3)))
)
~~~

Khoảng [đầu, cuối) dễ ghép các batch liền nhau mà không trùng ngày biên. Với TimestampType, nó còn tránh cách viết “đến 23:59:59” có thể bỏ sót phần nhỏ hơn giây.

Không tùy tiện thay một khoảng ngày bằng dayofmonth(event_date)==2: điều kiện mới còn chọn ngày 2 của các tháng khác. Tương tự, month(event_date)==11 không ràng buộc năm.

Các biểu thức như date_format(event_date, ...) hoặc cast sang chuỗi có thể khiến việc biểu diễn điều kiện kém trực tiếp; một số trường hợp vẫn được Spark tối ưu hoặc dùng để đánh giá partition. So sánh trực tiếp theo đúng kiểu là điểm bắt đầu rõ ràng, không phải quy tắc “mọi hàm đều làm mất pruning”.

Nếu event_date được suy ra từ event_ts, cần biết múi giờ dùng để tạo partition. Điều kiện timestamp và điều kiện ngày partition chỉ tương đương trong phạm vi hợp đồng đó.

Ví dụ: bảng partition theo ingestion_date nhưng yêu cầu lọc event_ts theo ngày sự kiện. Sự kiện đến muộn có thể nằm ở ingestion_date khác. Chỉ thêm ingestion_date bằng ngày sự kiện để giảm scan có thể làm mất dữ liệu. Muốn dùng một khoảng partition bổ sung, phải có bảo đảm về độ trễ hoặc một phạm vi bao phủ đủ theo nghiệp vụ.

### 7.3. Đọc nhánh con và basePath

Khi người vận hành đã biết chính xác nhánh nguồn cần đọc, có thể chỉ định đường dẫn con, đồng thời giữ mốc khám phá partition:

~~~python
selected_branch = (
    spark.read
    .schema(schema)
    .option("basePath", root)
    .parquet(root + "/event_date=2026-11-02/region=north")
)
~~~

basePath giúp Spark nhận biết phần partition nằm phía trên đường dẫn đọc. Xem [hướng dẫn đọc partition bằng basePath](https://spark.apache.org/docs/3.5.6/sql-data-sources-parquet.html#partition-discovery). Vẫn cần kiểm tra schema và bộ dữ liệu được chọn, không xem đường dẫn là sự thay thế cho hợp đồng kiểu.

Việc tự liệt kê nhánh có những đánh đổi: phải xử lý nhánh thiếu, nguồn thay đổi, và khả năng bỏ sót dữ liệu. Với bảng lakehouse có snapshot/transaction log, dùng API bảng để tôn trọng trạng thái snapshot; không tự đọc tất cả file vật lý hoặc tự ghép đường dẫn rồi coi đó là trạng thái bảng.

Tùy cách đọc nguồn, Spark vẫn có thể phải tốn công listing, lấy metadata hoặc lập chỉ mục file trước khi loại partition. Pruning không đồng nghĩa mọi chi phí khám phá nguồn đều bằng 0.

### 7.4. Layout quá chi tiết gây vấn đề khác

Chọn khóa partition phải theo mẫu truy vấn và kích thước dữ liệu:

| Lựa chọn | Có thể phù hợp khi | Điểm phải kiểm chứng |
|---|---|---|
| Theo ngày | Phần lớn truy vấn giới hạn ngày | Mỗi ngày đủ lớn, thời gian giữ dữ liệu và tải ghi |
| Theo ngày và vùng | Thường lọc cả hai, số vùng có kiểm soát | Số partition, độ lệch kích thước giữa vùng |
| Theo giờ | Dữ liệu lớn và thường truy vấn hẹp theo giờ | Không tạo quá nhiều file nhỏ |
| Theo order_id | Hiếm khi phù hợp cho fact lớn | Cardinality rất cao, metadata và file nhỏ tăng mạnh |

Đừng partition theo mọi cột trong WHERE. Trong S132, thêm status tạo nhiều tổ hợp hơn nhưng lợi ích thực tế phải được đo với tải và kích thước thật.

Compaction xử lý nhiều file nhỏ trong các nhóm dữ liệu, còn partition pruning giảm nhóm cần đọc. Hai công việc có thể bổ sung nhau nhưng không đồng nhất. Điều chỉnh spark.sql.files.maxPartitionBytes liên quan cách gom/chia công việc đọc, không thay thế layout partition; tài liệu [Performance Tuning 3.5.6](https://spark.apache.org/docs/3.5.6/sql-performance-tuning.html#other-configuration-options) mô tả các cấu hình đọc file và listing.

### 7.5. Static và dynamic partition pruning

S132 dùng **static pruning**: giá trị ngày và vùng đã biết từ literal khi lập kế hoạch.

Một tình huống khác là fact phân vùng theo region được join với bảng vùng đã lọc. Tập region cần giữ có thể chỉ biết sau khi chạy phía nhỏ của join. **Dynamic partition pruning** có thể dùng tập khóa đó để giảm partition cần quét.

~~~sql
-- Ví dụ riêng, giả định dim_region là bảng có thật và khóa region duy nhất.
SELECT f.order_id
FROM fact_orders f
JOIN dim_region d ON f.region = d.region
WHERE d.is_active = true;
~~~

Spark 3.5.6 có cấu hình spark.sql.optimizer.dynamicPartitionPruning.enabled bật mặc định. Việc áp dụng còn phụ thuộc cấu trúc join, nguồn và lựa chọn tối ưu; xem [định nghĩa cấu hình DPP của Spark 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/catalyst/src/main/scala/org/apache/spark/sql/internal/SQLConf.scala). Không hứa mọi join có bảng nhỏ sẽ tạo dynamic pruning.

Dấu hiệu có thể gặp trong kế hoạch là biểu thức dynamicpruningexpression hoặc một subquery liên quan; phải kiểm tra kế hoạch và số liệu sau thực thi. Broadcast join, AQE và DPP giải quyết những phần việc khác nhau; thấy broadcast không tự chứng minh fact đã được prune.

## 8. Đọc explain để biết Spark đang yêu cầu gì

### 8.1. Dùng cả kế hoạch tối ưu và chi tiết scan

~~~python
result.explain(mode="extended")
result.explain(mode="formatted")
~~~

extended giúp xem các giai đoạn kế hoạch; formatted tách sơ đồ vật lý và chi tiết nút. API explain được dùng để quan sát kế hoạch, không phải số đo thời gian chạy; xem [DataFrame.explain 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.explain.html).

Một phác thảo có thể dùng để tập đọc, **không phải output thu được từ lần chạy**:

~~~text
Project: order_id, gross_amount - discount_amount AS net_amount
  Filter: status = COMPLETED AND gross_amount >= 100.00
    Scan parquet
      PartitionFilters:
        event_date >= 2026-11-02
        event_date < 2026-11-03
        region = north
      DataFilters:
        status = COMPLETED
        gross_amount >= 100.00
      PushedFilters:
        EqualTo(status, COMPLETED)
        GreaterThanOrEqual(gross_amount, 100.00)
      ReadSchema:
        order_id: string
        status: string
        gross_amount: decimal(12,2)
        discount_amount: decimal(12,2)
~~~

Kế hoạch thật có thể thêm IsNotNull, dùng tên node khác, đổi thứ tự điều kiện, có ColumnarToRow hoặc in biểu thức cast theo cách khác. Data Source V1/V2 và runtime có thể hiển thị khác nhau. Không so khớp cả chuỗi explain với phác thảo để kết luận đúng/sai.

### 8.2. Ý nghĩa và giới hạn của từng mục

| Dấu hiệu | Diễn giải hợp lý | Không được suy ra ngay |
|---|---|---|
| PartitionFilters có ngày/vùng | Scan nhận điều kiện theo khóa partition | Chính xác đã đọc ít hơn bao nhiêu byte |
| PushedFilters có status/gross | Điều kiện đã được chuyển xuống ranh giới nguồn/reader ở mức kế hoạch | Reader loại mọi hàng sai hoặc bỏ rất nhiều dữ liệu |
| DataFilters có điều kiện | Có điều kiện dữ liệu liên quan đến scan | Tất cả điều kiện đều đã được nguồn xử lý trọn vẹn |
| ReadSchema không có payload | Reader không được yêu cầu cột payload trong scan này | Không còn metadata/I/O phụ trợ nào |
| Filter còn phía trên scan | Spark vẫn cần thực hiện kiểm tra sau scan | Pushdown thất bại |
| PartitionFilters rỗng | Chưa thấy điều kiện partition tại nút đang xem | Toàn bộ truy vấn luôn quét mọi file trong mọi cách đọc |

Một đường dẫn đầu vào đã giới hạn vào một nhánh có thể không cần cùng bộ PartitionFilters như đọc từ root. Tương tự, node đang xem có thể là scan từ cache thay vì từ file.

Trong chiến lược scan file V1, Spark tách điều kiện partition, xác định cột dữ liệu cần đọc, truyền điều kiện xuống reader và giữ phần kiểm tra sau scan khi cần. Xem [FileSourceStrategy của Spark 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/datasources/FileSourceStrategy.scala). Điều này giải thích vì sao một predicate vừa xuất hiện ở PushedFilters vừa vẫn có Filter phía trên.

### 8.3. Không chẩn đoán chỉ bằng một từ khóa

Ví dụ PushedFilters=[] có thể do:

- Đang xem một nguồn không hỗ trợ loại predicate đó.
- Điều kiện chỉ liên quan khóa partition và đã được xử lý bằng pruning.
- Biểu thức vẫn cần tính trong Spark.
- Kế hoạch được in theo cách khác ở connector hoặc Data Source V2.
- Truy vấn hiện tại đọc dữ liệu đã materialize từ một bước trước.

Hãy xác nhận nguồn, schema, cấu hình, biểu thức và toàn bộ cây kế hoạch trước khi sửa.

ReadSchema rộng cũng cần truy ngược: payload có thể được một UDF, phép xuất toàn hàng hoặc điều kiện downstream sử dụng thật. Không xóa cột khỏi mã chỉ để thu hẹp scan nếu nó vẫn cần cho kết quả đúng.

## 9. Đo lợi ích bằng một thí nghiệm giữ nguyên ý nghĩa truy vấn

### 9.1. Trước hết kiểm tra kết quả nhỏ

Với S132, có thể dùng assertion sau để người học tự chạy:

~~~python
from pyspark.sql.types import DecimalType

assert result.columns == ["order_id", "net_amount"]
assert result.schema["net_amount"].dataType == DecimalType(12, 2)

actual = sorted(
    (row.order_id, row.net_amount)
    for row in result.collect()
)
assert actual == [("A05", Decimal("135.00"))]
~~~

collect chỉ hợp lý ở đây vì kết quả fixture rất nhỏ. Expected được tính từ bảng S132, không lấy từ một truy vấn khác dùng cùng implementation.

Phép đối chiếu này giữ thông tin hàng trùng vì dùng list, không chuyển sang set. Nếu truy vấn bất ngờ nhân đôi A05, test phải thất bại.

Có thể bổ sung ca null, kiểu ngày sai, trạng thái chưa chuẩn hóa và giá trị tại biên 100.00 trước khi thay predicate trong ứng dụng thật. Mục tiêu là chứng minh biến thể tối ưu vẫn giữ cùng hợp đồng.

### 9.2. Dùng cùng công việc cuối khi so sánh

Thời gian tạo DataFrame hoặc gọi explain không phải thời gian thực thi toàn bộ truy vấn. Cần một action tiêu thụ đầu ra liên quan.

Các phép đo không tương đương:

- Một phía chỉ count(), phía kia tính và ghi net_amount.
- Một phía show(20), phía kia xử lý toàn bộ kết quả.
- Một phía nguồn chưa được đọc, phía kia tận dụng cache hoặc filesystem cache.
- Một phía đọc snapshot cũ, phía kia đọc snapshot đã compact.
- Một phía chỉ đọc một cột, phía kia xuất cả payload vì yêu cầu khác.

count() có thể khiến Spark bỏ việc tính các biểu thức đầu ra không cần cho đếm; các tối ưu metadata/aggregate còn có thể thay đổi công việc đọc. Muốn đánh giá truy vấn xuất order_id và net_amount, cần terminal action thực sự tiêu thụ những cột đó, chẳng hạn ghi cùng định dạng đầu ra vào các namespace thử nghiệm riêng.

Với dataset lớn, không thu toàn bộ về driver để benchmark. Nếu dùng phép tổng kiểm soát, phải hiểu nó buộc Spark tính những phần nào và nó có đại diện công việc production không.

### 9.3. Quy trình thí nghiệm

1. Chốt một snapshot bất biến và hai truy vấn cho cùng kết quả nghiệp vụ.
2. Ghi lại Spark/runtime, connector, schema, layout, số file và các cấu hình liên quan.
3. Chỉ thay một yếu tố cần kiểm tra: biểu thức predicate, tập cột cần thật sự, layout thử nghiệm hoặc cấu hình pushdown.
4. Tạo lại DataFrame và xem kế hoạch của từng biến thể; không dùng lại một kế hoạch đã tạo trước khi đổi cấu hình rồi cho rằng cấu hình mới chắc chắn đã áp dụng.
5. Kiểm tra tính đúng bằng fixture và điều kiện đối chiếu phù hợp với snapshot thử nghiệm.
6. Thực thi cùng terminal action, lưu query/job ID, kế hoạch và metrics.
7. Lặp với thứ tự chạy được kiểm soát, phân biệt trạng thái nóng/lạnh và ghi nhận dao động.
8. Chỉ kết luận trong phạm vi tải, dữ liệu và môi trường đã đo.

Nếu tắt/bật spark.sql.parquet.filterPushdown để nghiên cứu, làm trong môi trường thử nghiệm riêng và khôi phục cấu hình ban đầu. Giữ nguyên partition filter, projection và vectorized reader nếu mục tiêu là tách ảnh hưởng của pushdown. Nếu đồng thời thay tất cả, sẽ khó biết yếu tố nào tạo chênh lệch.

Không coi lần chạy sau nhanh hơn là bằng chứng nhân quả. JVM warm-up, tài nguyên cấp động, nguồn ngoài và cache của hệ thống lưu trữ đều có thể làm kết quả thay đổi.

### 9.4. Xem cả kế hoạch lẫn số liệu thực thi

Spark UI có thông tin SQL operator và stage, bao gồm số hàng đầu ra và các chỉ số scan/shuffle tùy node. Xem [Web UI và SQL metrics 3.5.6](https://spark.apache.org/docs/3.5.6/web-ui.html#sql-metrics). Tên metric hiện diện cụ thể tùy nguồn và phiên bản; lưu cả đơn vị, node và query ID khi so sánh.

| Câu hỏi | Bằng chứng cần thu |
|---|---|
| Có ít partition/file ứng viên hơn không? | Metadata scan, số partition/file được chọn nếu nguồn cung cấp |
| Có ít cột cần đọc hơn không? | ReadSchema trước/sau |
| Có ít byte thực đọc hơn không? | Input bytes/I/O ở đúng stage hoặc metric reader thích hợp |
| Reader có giảm công việc không? | Scan time, hàng/batch đầu ra, CPU và dữ liệu bỏ qua nếu có |
| Toàn bộ tác vụ có nhanh hơn không? | Thời gian hoàn tất cùng terminal action |
| Có chuyển chi phí sang nơi khác không? | Shuffle, spill, CPU, chi phí nguồn và bước ghi |

Tổng dung lượng các file được chọn không đồng nhất với số byte thực đọc: projection, compression, metadata, cách reader đọc và cache đều ảnh hưởng. Đừng trộn “kích thước file ứng viên” với “input bytes” trong cùng cột báo cáo.

DataFrame.inputFiles() là thông tin về các file của quan hệ ở mức API, không phải chứng cứ chắc chắn các file đó đều đã được đọc bởi action cụ thể. Tương tự, input_file_name() chỉ gắn tên file cho các hàng quan sát được; file đã được đọc nhưng không sinh hàng kết quả có thể không xuất hiện trong tập tên đó.

Một mẫu báo cáo trung thực cho S132:

| Mục | Kỳ vọng theo dữ liệu/thiết kế | Quan sát thực tế |
|---|---|---|
| Kết quả | A05, net 135.00 | Chưa chạy |
| Partition logic phù hợp | 1 trong 6 | Chưa quan sát reader |
| Cột không cần | note, payload | Chưa kiểm tra ReadSchema thực |
| Điều kiện dữ liệu ứng viên | status và gross_amount | Chưa kiểm tra PushedFilters thực |
| Byte đọc, scan time, thời gian job | Không suy ra từ fixture | Chưa đo |

Một trong sáu partition tương ứng khoảng 16,67% **số partition logic**, không phải 16,67% byte. Một trong mười hai hàng là khoảng 8,33% **số hàng kết quả**, không phải tỷ lệ công việc reader còn lại. Không nhân các tỷ lệ đó để dự đoán tốc độ.

## 10. Giữ đúng ngữ nghĩa khi đưa filter “lên sớm”

Tối ưu không chỉ là di chuyển dòng code. Catalyst chỉ có thể chuyển filter qua các phép biến đổi khi điều đó bảo toàn ngữ nghĩa theo các quy tắc hỗ trợ.

### 10.1. Sau aggregate

~~~sql
SELECT region, SUM(gross_amount) AS total_gross
FROM orders_s132
GROUP BY region
HAVING SUM(gross_amount) >= 500;
~~~

Không thể thay bằng WHERE gross_amount >= 500 trước GROUP BY. Một vùng có nhiều đơn nhỏ có thể đạt tổng 500 dù không đơn nào đạt riêng lẻ. Điều kiện trên khóa nhóm, ví dụ region='north', là loại điều kiện khác với điều kiện trên tổng.

### 10.2. Sau outer join

Giả sử cần giữ mọi đơn hàng và bổ sung thông tin khách hàng nếu khớp:

~~~sql
SELECT o.order_id, c.segment
FROM orders o
LEFT JOIN customers c
  ON o.customer_id = c.customer_id
WHERE c.segment = 'VIP';
~~~

WHERE này loại các hàng có phía khách hàng không khớp. Đưa điều kiện segment='VIP' vào ON rồi bỏ WHERE sẽ giữ lại các đơn không khớp, nên kết quả thay đổi. Có thể một phép viết lại khác là tương đương, nhưng phải bắt đầu từ kết quả nghiệp vụ cần giữ.

### 10.3. Sau window hoặc limit

Lọc trước khi tính thứ hạng có thể đổi tập hàng được xếp hạng. Lọc trước LIMIT cũng có thể khác với lấy LIMIT rồi lọc. Không dời filter chỉ để nó gần scan hơn nếu thay đổi câu hỏi truy vấn.

Với các biến đổi đơn giản và an toàn, Spark có thể tự đẩy filter qua projection hoặc các bước phù hợp. Nếu hai phiên bản code cho cùng optimized/physical plan, việc đổi thứ tự viết có thể chỉ cải thiện khả năng đọc mã; không tuyên bố cải thiện hiệu năng nếu chưa có bằng chứng.

## 11. Mở rộng sang nguồn khác và vận hành lakehouse

### 11.1. JDBC

Với JDBC, predicate pushdown có thể đưa điều kiện vào truy vấn của cơ sở dữ liệu và giảm dữ liệu truyền về Spark. Spark 3.5.6 có tùy chọn pushDownPredicate, nhưng khả năng dịch biểu thức phụ thuộc nguồn và dialect; xem [JDBC Data Source Options](https://spark.apache.org/docs/3.5.6/sql-data-sources-jdbc.html#data-source-option).

Cần kiểm tra cả truy vấn/plan phía cơ sở dữ liệu và tải lên nguồn. Một predicate được chuyển xuống không bảo đảm nguồn có index phù hợp hoặc chạy nhanh hơn. Cũng không lấy JDBC partitionColumn làm đồng nghĩa với thư mục partition Parquet; đó là cơ chế chia công việc đọc khác.

### 11.2. Bảng có metadata riêng

Trong lakehouse, API bảng có thể dùng metadata và thống kê riêng để chọn file, thực hiện partition pruning hoặc data skipping. Không áp nguyên tên node và hành vi Parquet thư mục cho mọi connector.

Ba câu hỏi vẫn giữ nguyên:

1. Tập file/snapshot nào là nguồn đúng?
2. Những cột và vùng dữ liệu nào có thể không đọc?
3. Phần logic nào vẫn cần xử lý sau scan?

Không sửa tay thư mục hoặc đọc file bỏ qua metadata bảng để “tối ưu” nếu làm mất nghĩa snapshot, trạng thái xóa hay quy tắc công bố.

### 11.3. Cache và công việc lặp

Nếu đã materialize orders.cache() cho toàn nguồn, truy vấn sau có thể đọc InMemoryTableScan. Lọc/chọn cột trên cache vẫn có giá trị, nhưng chi phí đọc đĩa của lần nạp cache đã xảy ra.

Để đánh giá tối ưu nguồn, phân biệt:

- Chi phí lần đầu nạp từ storage.
- Chi phí các truy vấn đọc lại cache.
- Chi phí giữ bộ nhớ và nguy cơ phải tính lại dữ liệu.

Chỉ unpersist cache do bài thử sở hữu; không dọn cache toàn cục của môi trường dùng chung để làm benchmark. Nếu nhiều truy vấn dùng các vùng dữ liệu khác nhau, quyết định cache phải dựa trên tổng tải.

### 11.4. Gắn với DataOps

Trong tác vụ batch hoặc nguồn đầu vào cho biến đổi thời gian thực, nên lưu tham số khoảng xử lý, snapshot nguồn và phiên bản logic. Nhờ đó có thể giải thích vì sao một batch đọc rộng hơn kỳ vọng: thay đổi phạm vi ngày, dữ liệu đến muộn, schema, layout hoặc connector.

Có thể theo dõi tăng bất thường của số file, byte đọc hoặc thời gian scan cho cùng loại batch. Ngưỡng cảnh báo phải xét dung lượng đầu vào thực tế; chỉ so thời gian hôm nay với hôm qua có thể nhầm tăng dữ liệu hợp lệ với regression.

Không tự động sửa predicate để cắt bớt dữ liệu khi vượt ngưỡng. Đầu tiên xác minh phạm vi nghiệp vụ và tính đầy đủ; tối ưu phải giữ cùng dữ liệu cần xử lý.

## 12. Bài tập thực hành

Các bài dưới đây độc lập, dùng S132 trừ khi nêu khác. Không chạy mã tối ưu trên nguồn production và không dùng fixture 12 hàng để kết luận tốc độ.

### Bài 1 — Mở rộng khoảng ngày

Đổi yêu cầu thành:

- event_date thuộc [2026-11-02, 2026-11-04).
- region='north'.
- status='COMPLETED'.
- gross_amount >= 100.00.
- Đầu ra order_id và net_amount.

Hãy xác định:

1. Bao nhiêu partition logic phù hợp trên sáu partition ban đầu?
2. Bao nhiêu hàng nằm trong các partition đó trước lọc dữ liệu?
3. Kết quả cuối và tổng net?
4. Vì sao không thể suy byte đọc từ tỷ lệ partition?

### Bài 2 — Chỉ xuất order_id

Giữ điều kiện truy vấn chính nhưng đầu ra chỉ còn order_id. Liệt kê:

- Các khóa cần cho partition pruning.
- Các cột dữ liệu cần cho việc lọc còn lại hoặc đầu ra.
- Các cột có thể loại khỏi ReadSchema trong scan Parquet thông thường.

Nêu điều cần thay đổi trong phương pháp đo nếu trước đó terminal action chỉ count().

### Bài 3 — Không có điều kiện partition

Chỉ lọc status='COMPLETED' và gross_amount>=100.00 trên toàn S132, vẫn xuất order_id và net_amount.

Tính số hàng và tổng net. Giải thích vì sao kết quả nhỏ không chứng minh Spark chỉ mở các file có hàng được trả về.

### Bài 4 — Đọc một kế hoạch giả định

Quan sát sau là giả định:

~~~text
PartitionFilters: [event_date = 2026-11-02]
PushedFilters: [EqualTo(status,COMPLETED)]
ReadSchema: struct<
  order_id:string,
  status:string,
  gross_amount:decimal(12,2),
  discount_amount:decimal(12,2),
  payload:string
>
Filter phía trên scan: status = COMPLETED
~~~

Trả lời:

1. Có thể kết luận pushdown thất bại vì còn Filter phía trên không?
2. Chưa có điều kiện nào của truy vấn chính trong PartitionFilters?
3. Việc payload có trong ReadSchema gợi ý phải kiểm tra gì?
4. Cần số liệu nào để biết truy vấn có đọc ít hơn không?

Không giả định đây là kế hoạch thật của mã trong bài.

### Bài 5 — Điều kiện dễ đẩy hơn nhưng đổi nghĩa

Một người sửa:

~~~text
upper(trim(status)) = 'COMPLETED'
~~~

thành:

~~~text
status = 'COMPLETED'
~~~

Hãy tạo một dataset độc lập tối thiểu có ba giá trị status: 'COMPLETED', 'completed', null. So sánh tập hàng được chọn. Nêu điều kiện hợp đồng nào cho phép dùng bản thứ hai mà không mất dữ liệu cần thiết.

### Bài 6 — Thiết kế một phép đo có thể giải thích

Một báo cáo nói: “Truy vấn B nhanh hơn 90% vì dùng select sớm.” Biết rằng:

- A ghi toàn bộ đầu ra vào storage.
- B chỉ chạy count().
- B chạy sau A trên cùng cluster.
- Không lưu explain hay metrics.
- Không có xác nhận hai truy vấn cùng kết quả.

Hãy nêu những việc cần làm lại để có kết luận hợp lệ. Không bịa số benchmark thay thế.

## 13. Đáp án và cách tự đối chiếu

### Bài 1

Có hai partition logic: ngày 2026-11-02/vùng north và ngày 2026-11-03/vùng north. Tỷ lệ theo số partition là 2/6 = 1/3.

Bốn hàng ứng viên là A05, A06, A09, A10. Hai hàng cuối cùng thỏa cả status và ngưỡng tiền:

| order_id | net_amount |
|---|---:|
| A05 | 135.00 |
| A09 | 120.00 |

Tổng net là 255.00. Hai partition có thể khác kích thước file, số cột nén, metadata hoặc phân bố row group so với bốn partition khác. Do đó 1/3 số partition không đồng nghĩa đọc 1/3 byte hoặc nhanh gấp ba.

### Bài 2

Khóa pruning là event_date và region. Với nguồn Parquet thông thường vẫn cần Spark kiểm tra predicate sau scan, dữ liệu vật lý cần order_id, status và gross_amount. discount_amount không còn dùng để tính net nên có thể loại, cùng note và payload.

Nếu connector xử lý đầy đủ một điều kiện tại nguồn và không cần trả cột lọc, schema có thể khác; phải đọc kế hoạch thay vì coi danh sách trên là quy tắc cho mọi nguồn.

count() không đại diện chính xác việc xuất order_id. Để đánh giá đầu ra một cột, dùng cùng công việc tiêu thụ cột ấy ở cả hai phía, kiểm tra schema scan thực tế và giữ điều kiện nguồn nhất quán.

### Bài 3

Có sáu hàng:

| order_id | net_amount |
|---|---:|
| A01 | 100.00 |
| A03 | 190.00 |
| A05 | 135.00 |
| A08 | 200.00 |
| A09 | 120.00 |
| A12 | 100.00 |

Tổng net = 845.00. A07 là COMPLETED nhưng gross=90.00 nên không đạt ngưỡng.

Không có predicate trực tiếp trên event_date và region, nên static pruning theo hai khóa đó không có cơ sở chọn riêng một số ngày/vùng. Reader vẫn có thể dùng thống kê dữ liệu để bỏ qua vùng đọc trong các file, nhưng mức giảm phải được quan sát. Một file được đọc mà không tạo hàng đầu ra cũng không xuất hiện khi chỉ xem tên file gắn vào hàng kết quả.

### Bài 4

1. Không. Reader có thể dùng predicate để loại vùng ứng viên, còn Spark kiểm tra chính xác các hàng sau scan.
2. Chưa thấy region='north'. Cũng phải kiểm tra giới hạn ngày giả định có tương đương khoảng ngày cần lấy không; với DateType, một ngày bằng 2026-11-02 tương đương khoảng chính, nhưng điều này không áp tùy tiện cho timestamp.
3. Truy ngược xem payload có bị UDF, phép xuất toàn hàng hoặc một bước downstream tham chiếu không. Nếu thật sự không dùng, tìm ranh giới nào ngăn column pruning.
4. Cần kế hoạch cùng query ID và metric của scan/stage thích hợp: các file/partition được chọn nếu có, byte đọc, scan time, và thời gian cùng terminal action. Kết hợp kiểm tra kết quả đúng.

Kế hoạch giả định chưa cho biết gross_amount>=100.00 đã được xử lý ở đâu. Không chỉ nhìn một vài dòng được trích rồi giả định điều kiện đã được áp dụng đầy đủ.

### Bài 5

Với ba hàng mang các khóa riêng:

| status | upper(trim(status))='COMPLETED' | status='COMPLETED' |
|---|---|---|
| COMPLETED | true | true |
| completed | true | false |
| null | unknown | unknown |

WHERE giữ hai hàng đầu cho bản chuẩn hóa nhưng chỉ giữ hàng đầu cho bản so sánh trực tiếp. Cả hai không giữ hàng null.

Chỉ dùng bản trực tiếp như phép thay thế tương đương khi hợp đồng nguồn bảo đảm các trạng thái có ý nghĩa COMPLETED đều đã được chuẩn hóa đúng, và hợp đồng được kiểm tra tại ingest hoặc một cổng chất lượng phù hợp. Nếu chưa có bảo đảm, giữ logic đúng rồi tìm hướng tối ưu khác.

### Bài 6

Phải xác nhận hai truy vấn cùng yêu cầu và cùng kết quả, chọn cùng snapshot và cùng terminal action tiêu thụ dữ liệu cần thiết, lưu kế hoạch trước/sau, tách ảnh hưởng cache và thứ tự chạy, giữ tài nguyên/cấu hình có thể so sánh, rồi đo lại nhiều lần.

Nếu hai cách viết chỉ khác vị trí select nhưng cho cùng kế hoạch tối ưu, không có cơ sở gán chênh lệch thời gian cho vị trí dòng code. Báo cáo cần nêu giá trị đo, đơn vị, số lần chạy, độ dao động và phạm vi môi trường; khi chưa đo lại, kết luận 90% chưa được chứng minh.

## 14. Quy trình xử lý một truy vấn quét quá rộng

Khi một tác vụ Data Engineering đọc nhiều hơn dự kiến, dùng trình tự sau:

1. **Chốt tính đúng:** snapshot, khoảng thời gian, múi giờ, dữ liệu đến muộn và các điều kiện nghiệp vụ.
2. **Xác định nguồn thật:** file, bảng, cache hay connector; biết layout và schema đang được dùng.
3. **Xem partition pruning:** điều kiện có khớp khóa lưu trữ không, có cast/hàm hay OR cần xem xét không, metadata có đúng snapshot không?
4. **Xem projection:** ReadSchema chứa cột nào, chúng được tham chiếu ở đâu, có UDF hoặc materialization kéo theo cột thừa không?
5. **Xem predicate pushdown:** nguồn nhận điều kiện nào, phần nào vẫn lọc trong Spark, thống kê dữ liệu có khả năng giúp bỏ vùng đọc không?
6. **Đo cùng công việc:** đối chiếu kết quả, I/O, scan time và thời gian toàn truy vấn.
7. **Cân nhắc layout nếu cần:** compaction, partitioning hoặc clustering phải xét tải ghi, truy vấn phổ biến và tổng chi phí.
8. **Đưa vào vận hành có bằng chứng:** lưu phiên bản, phạm vi xử lý và các metric đủ để phát hiện regression.

Đích của tối ưu là giảm công việc thừa trong khi giữ đúng dữ liệu và kết quả cần công bố. Một explain đẹp là dấu hiệu để điều tra tiếp; bằng chứng hoàn chỉnh còn cần kết quả đúng và số liệu thực thi phù hợp với câu hỏi đang đo.
