# Join, group by, window function và tổng hợp nhiều chiều

Một luồng xử lý dữ liệu thường cần nối đơn hàng với khách hàng, tính tổng theo khu vực, thêm chỉ tiêu lũy kế cho từng đơn và tạo subtotal phục vụ báo cáo. Spark có các API cho từng nhu cầu, nhưng tính đúng phụ thuộc vào grain, khóa nối, cách xử lý null và cấp tổng hợp được giữ ở đầu ra.

Bài học nối bốn nhóm thao tác thành một luồng tự chứa trong phạm vi kỹ thuật dữ liệu: chuẩn bị fact, join dimension, tổng hợp, tính window và tạo báo cáo nhiều cấp. Các ví dụ dùng DataFrame và Spark SQL, có số liệu để người học đối chiếu độc lập.

Môi trường tham chiếu là Spark/PySpark 3.5.10, Python 3.10, JDK 17, chế độ xử lý theo lô. Môi trường đã được cài và có SparkSession hoạt động. Mã và kết quả dưới đây là hướng dẫn cùng kỳ vọng; bài không khẳng định đã chạy Spark hoặc đo hiệu năng.

Sau bài học, người học có thể:

- Chọn join phù hợp và kiểm tra việc nhân hàng hoặc mất hàng.
- Tính count, sum, average và chỉ tiêu có điều kiện ở đúng grain.
- Dùng window để giữ chi tiết, xếp hạng, lấy hàng trước và tính lũy kế.
- Phân biệt ROWS với RANGE, số dòng với thời gian lịch.
- Tạo rollup, cube, grouping sets và pivot, đồng thời nhận biết subtotal bằng grouping metadata.
- Đối soát và đọc physical plan trước khi tối ưu.

## 1. Chọn phép xử lý theo hình dạng đầu ra

| Nhu cầu | Phép xử lý phù hợp | Grain đầu ra |
|---|---|---|
| Thêm region cho đơn hàng | Join với dimension | Có thể giữ một hàng mỗi đơn nếu dimension unique theo key |
| Tổng tiền mỗi region/channel | Group by | Một hàng mỗi tổ hợp region/channel |
| Tổng của khách hàng lặp trên từng đơn | Aggregate window | Vẫn một hàng mỗi đơn |
| Đơn lớn nhất mỗi region | Ranking window rồi lọc | Theo quy tắc top-k đã chọn |
| Chi tiết, subtotal region và toàn bộ | Rollup/grouping sets | Nhiều cấp grain trong cùng bảng |
| Mỗi channel thành một cột | Pivot kèm aggregate | Một hàng mỗi nhóm còn lại |

**Grain** là ý nghĩa của một hàng, chẳng hạn một hàng mỗi đơn hoặc một hàng mỗi ngày-khu vực-kênh. Ghi grain trước khi viết phép tính giúp xác định khóa cần unique và những cột được cộng.

Group by thường thu gọn số hàng. Window thường thêm kết quả vào các hàng hiện có. Join có thể giữ, giảm hoặc tăng số hàng tùy loại join và số lượng khớp ở hai phía. Đừng suy ra “join chỉ thêm cột” khi chưa kiểm tra cardinality.

## 2. Dữ kiện lab và quy tắc nghiệp vụ

Bộ dữ liệu tự tạo có chín đơn:

| order_id | customer_id | ngày | giờ UTC | channel | status | gross | refund |
|---|---|---|---|---|---|---:|---:|
| O1001 | C01 | 2026-12-01 | 09:00 | web | paid | 100.00 | 0.00 |
| O1002 | C01 | 2026-12-01 | 09:00 | web | paid | 110.00 | 10.00 |
| O1003 | C02 | 2026-12-01 | 10:00 | store | paid | 80.00 | 0.00 |
| O1004 | C02 | 2026-12-02 | 10:00 | web | paid | 120.00 | 20.00 |
| O1005 | C03 | 2026-12-02 | 11:00 | store | pending | 40.00 | 0.00 |
| O1006 | C04 | 2026-12-05 | 08:00 | web | paid | 70.00 | 0.00 |
| O1007 | C99 | 2026-12-05 | 09:00 | store | paid | 30.00 | 0.00 |
| O1008 | null | 2026-12-05 | 10:00 | web | paid | 20.00 | null |
| O1009 | C03 | 2026-12-05 | 11:00 | store | paid | 50.00 | 0.00 |

Dimension khách hàng:

| customer_id | region |
|---|---|
| C01 | North |
| C02 | South |
| C03 | North |
| C04 | null |

C99 không có trong dimension. C04 có bản ghi dimension nhưng region chưa biết. Hai trường hợp này khác nhau và cần giữ dấu vết sau join.

Quy tắc:

- Fact đơn có grain một hàng mỗi order_id.
- Chỉ đơn paid được xét cho chỉ tiêu tiền thuần.
- Net = gross - refund.
- Refund null nghĩa là **chưa biết**, không được mặc định bằng 0.
- Đơn paid chưa tính được net được tách sang tập kiểm tra chất lượng.
- Đơn có net xác định nhưng thiếu dimension vẫn được giữ trong báo cáo đối soát, với trạng thái mapping rõ.
- Báo cáo theo region dùng dimension hiện tại của fixture; không mô phỏng lịch sử thay đổi region.

Dữ liệu cố ý có timestamp bằng nhau và khoảng trống ngày 3–4 để quan sát window.

## 3. Tạo DataFrame với schema và kiểu tiền rõ ràng

Trong một phiên PySpark riêng:

```python
from decimal import Decimal
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import (
    StructType, StructField, StringType, DecimalType
)

spark.conf.set("spark.sql.session.timeZone", "UTC")
spark.conf.set("spark.sql.ansi.enabled", "true")
spark.conf.set("spark.sql.shuffle.partitions", "4")

order_schema = StructType([
    StructField("order_id", StringType(), False),
    StructField("customer_id", StringType(), True),
    StructField("event_ts_raw", StringType(), False),
    StructField("channel", StringType(), False),
    StructField("status", StringType(), False),
    StructField("gross_amount", DecimalType(12, 2), False),
    StructField("refund_amount", DecimalType(12, 2), True),
])

D = Decimal

order_rows = [
    ("O1001", "C01", "2026-12-01 09:00:00", "web", "paid", D("100.00"), D("0.00")),
    ("O1002", "C01", "2026-12-01 09:00:00", "web", "paid", D("110.00"), D("10.00")),
    ("O1003", "C02", "2026-12-01 10:00:00", "store", "paid", D("80.00"), D("0.00")),
    ("O1004", "C02", "2026-12-02 10:00:00", "web", "paid", D("120.00"), D("20.00")),
    ("O1005", "C03", "2026-12-02 11:00:00", "store", "pending", D("40.00"), D("0.00")),
    ("O1006", "C04", "2026-12-05 08:00:00", "web", "paid", D("70.00"), D("0.00")),
    ("O1007", "C99", "2026-12-05 09:00:00", "store", "paid", D("30.00"), D("0.00")),
    ("O1008", None, "2026-12-05 10:00:00", "web", "paid", D("20.00"), None),
    ("O1009", "C03", "2026-12-05 11:00:00", "store", "paid", D("50.00"), D("0.00")),
]

orders = (
    spark.createDataFrame(order_rows, order_schema)
    .withColumn(
        "event_ts",
        F.to_timestamp("event_ts_raw", "yyyy-MM-dd HH:mm:ss")
    )
    .withColumn("order_date", F.to_date("event_ts"))
    .drop("event_ts_raw")
)

customer_schema = StructType([
    StructField("customer_id", StringType(), False),
    StructField("region", StringType(), True),
])

customers = spark.createDataFrame(
    [("C01", "North"), ("C02", "South"),
     ("C03", "North"), ("C04", None)],
    customer_schema
)

orders.printSchema()
orders.orderBy("order_id").show(truncate=False)
```

Decimal tránh việc dùng số thực nhị phân cho các giá trị tiền của fixture. Khi tổng hợp, Spark có thể mở rộng precision của kiểu decimal; kiểm tra schema đầu ra và quy định làm tròn/overflow cho sản phẩm thật, không chỉ nhìn chuỗi hiển thị.

ANSI mode được bật để những lỗi chuyển đổi không hợp lệ không bị hiểu nhầm là dữ liệu sạch. Fixture dùng giá trị decimal hợp lệ; các chính sách parse, cách ly và xử lý đầu vào lỗi trong hệ thống thật cần được thiết kế riêng.

Ngày được lấy từ timestamp theo timezone UTC của phiên. Nếu ngày nghiệp vụ là timezone khác, đổi quy tắc có chủ đích rồi điều chỉnh kỳ vọng; không ghép các báo cáo có cách xác định ngày khác nhau.

## 4. Tách dữ liệu chưa xác định tiền, không biến null thành số 0

```python
paid = (
    orders.where(F.col("status") == "paid")
    .withColumn(
        "net_amount",
        F.col("gross_amount") - F.col("refund_amount")
    )
)

amount_issues = paid.where(F.col("net_amount").isNull())
eligible = paid.where(F.col("net_amount").isNotNull())

amount_issues.select(
    "order_id", "customer_id", "gross_amount", "refund_amount"
).show()
```

Kỳ vọng amount_issues chỉ có O1008, gross 20.00 và refund null. Không biết refund nên không biết net.

```python
paid.agg(
    F.count("*").alias("paid_rows"),
    F.count("net_amount").alias("known_net_rows"),
    F.sum("net_amount").alias("known_net_sum"),
    F.sum("gross_amount").alias("gross_paid_sum"),
).show()
```

Kỳ vọng:

| paid_rows | known_net_rows | known_net_sum | gross_paid_sum |
|---:|---:|---:|---:|
| 8 | 7 | 530.00 | 580.00 |

Sum bỏ qua giá trị null, count(cột) chỉ đếm giá trị không null, còn count(*) đếm hàng. Đây không phải bằng chứng tổng tiền thuần của **toàn bộ** tám đơn đã biết. Tổng 530.00 chỉ thuộc bảy đơn có net xác định. [Ngữ nghĩa null và aggregate](https://spark.apache.org/docs/3.5.10/sql-ref-null-semantics.html).

Tự tính bảy net:

```text
100 + 100 + 80 + 100 + 70 + 30 + 50 = 530.00
```

Pending O1005 không được đưa vào tập paid. Thiếu refund, thiếu customer key và thiếu mapping là những kiểm tra có thể chồng lên cùng một hàng; không cộng số lỗi của mọi loại rồi gọi đó là số đơn lỗi duy nhất.

Trong production còn cần quy tắc cho refund âm, refund vượt gross, trạng thái hủy, nhiều đồng tiền và thời điểm ghi nhận. Bài chỉ dùng một đơn vị tiền và các giả định đã nêu.

## 5. Kiểm tra khóa trước join

Mục tiêu nối là một đơn → không quá một customer hiện tại. Vì vậy dimension phải có một hàng mỗi customer_id trong phạm vi áp dụng.

```python
duplicate_orders = (
    orders.groupBy("order_id").count()
    .where(F.col("count") > 1)
)

duplicate_customers = (
    customers.groupBy("customer_id").count()
    .where(F.col("count") > 1)
)

assert duplicate_orders.limit(1).count() == 0
assert duplicate_customers.limit(1).count() == 0
assert customers.where(F.col("customer_id").isNull()).limit(1).count() == 0
assert orders.where(F.col("event_ts").isNull()).limit(1).count() == 0
```

Các assertion có mục đích kiểm tra hợp đồng dữ liệu của bài. Chúng là action Spark; khi dùng dữ liệu lớn, thiết kế chất lượng theo pipeline và lưu kết quả cần thiết để không quét lặp không cần thiết.

Nếu dimension là lịch sử SCD, nhiều hàng cho customer_id có thể hợp lệ. Khi đó cần thêm khóa phiên bản hoặc điều kiện hiệu lực, thường là khoảng thời gian không chồng lấn. Không áp unique customer_id của fixture lên một dimension lịch sử rồi xóa các hàng hợp lệ.

Hai cột cùng tên trong hai bảng cũng cần xử lý rõ. Join bằng danh sách key có thể giữ một cột key chung; join bằng biểu thức thường cần alias và select cột đích để tránh nhập nhằng.

## 6. Chọn join và giữ dấu vết mapping

Spark hỗ trợ inner, left/right/full outer, semi, anti và cross join với ngữ nghĩa khác nhau. Chọn theo hàng cần giữ ở sản phẩm, không chỉ theo phép nối đang chạy nhanh nhất. [Các loại join](https://spark.apache.org/docs/3.5.10/sql-ref-syntax-qry-select-join.html).

```python
dimension = customers.withColumn("dim_found", F.lit(True))

enriched = (
    eligible
    .join(dimension, on=["customer_id"], how="left")
    .withColumn(
        "region_status",
        F.when(F.col("dim_found").isNull(), F.lit("missing_customer"))
         .when(F.col("region").isNull(), F.lit("missing_region"))
         .otherwise(F.lit("mapped"))
    )
)

enriched.select(
    "order_id", "customer_id", "region", "region_status", "net_amount"
).orderBy("order_id").show()
```

Kỳ vọng C04 có missing_region, C99 có missing_customer. Marker dim_found phân biệt một dimension không khớp với một dimension có khớp nhưng thuộc tính region null.

Kiểm tra kết quả join:

```python
assert enriched.count() == 7
assert enriched.select("order_id").distinct().count() == 7
assert enriched.agg(F.sum("net_amount")).first()[0] == D("530.00")
```

So sánh trên chính tập eligible:

| Loại join với customers | Hàng kỳ vọng | Tổng net kỳ vọng |
|---|---:|---:|
| Left | 7 | 530.00 |
| Inner | 6 | 500.00 |
| Left semi | 6 | 500.00 |
| Left anti | 1, O1007 | 30.00 |

Inner/semi vẫn giữ O1006 vì customer C04 có trong dimension dù region null. Semi chỉ trả cột phía trái, dùng khi chỉ cần kiểm tra tồn tại; anti dùng tìm các hàng phía trái không khớp.

```python
matched = eligible.join(customers.select("customer_id"), "customer_id", "left_semi")
unmatched = eligible.join(customers.select("customer_id"), "customer_id", "left_anti")
unmatched.select("order_id", "customer_id", "net_amount").show()
```

Đối với báo cáo đối soát, bài giữ hàng chưa map để tổng không âm thầm giảm. Một sản phẩm khác có thể chỉ phục vụ mapping hoàn chỉnh, nhưng phải báo rõ phần loại ra.

## 7. Các bẫy join: nhân hàng, lọc sau outer join và null key

### Dimension trùng khóa làm tăng tổng

Thí nghiệm đối chứng riêng, không thay biến customers dùng cho luồng chính:

```python
customers_bad = customers.unionByName(
    customers.where(F.col("customer_id") == "C02")
)

bad_join = eligible.join(customers_bad, "customer_id", "left")

bad_join.agg(
    F.count("*").alias("rows"),
    F.countDistinct("order_id").alias("distinct_orders"),
    F.sum("net_amount").alias("net_total"),
).show()
```

Kỳ vọng 9 hàng, 7 order_id phân biệt, tổng 710.00. Hai đơn của C02 có net 80 và 100 bị nhân đôi, cộng thêm 180.

CountDistinct order_id có thể vẫn trả 7 và che việc nhân hàng nếu người đọc chỉ nhìn một cột này. Dùng sumDistinct(net_amount) cũng sai: các đơn hợp lệ có thể cùng số tiền 100.00. Cần sửa quan hệ join hoặc hợp đồng dimension, không xóa trùng theo một giá trị tiền.

### Lọc thuộc tính bên phải có thể làm mất hàng left join

```python
known_regions_only = enriched.where(F.col("region").isNotNull())

known_regions_only.agg(
    F.count("*").alias("rows"),
    F.sum("net_amount").alias("net_total"),
).show()
```

Kỳ vọng 5 hàng, tổng 430.00. Hai đơn O1006/O1007 có region null đã bị loại dù dùng left join.

Nếu mục tiêu là giữ mọi đơn và chỉ nối những dimension đáp ứng một điều kiện, cần đưa điều kiện vào quan hệ/điều kiện join đúng ý nghĩa. Nếu mục tiêu là chỉ phục vụ region đã biết, phép lọc có thể hợp lý nhưng phải công bố phần bị loại. Không coi hai cách viết đó luôn tương đương.

### Null key và null-safe equality

Phép bằng thông thường không làm hai null khớp nhau. Nếu kiểm tra toàn bộ paid với anti join theo customer_id, O1007 và O1008 đều không khớp; với tập eligible ở luồng chính chỉ còn O1007 vì O1008 đã được tách do tiền chưa xác định.

Null-safe equality trong PySpark là `eqNullSafe`, tương ứng `<=>` trong Spark SQL. Chỉ dùng khi hai null có ý nghĩa khớp theo nghiệp vụ. Hai customer_id đều chưa biết không chứng minh chúng là cùng khách hàng; ghép mọi null với nhau có thể tạo quan hệ nhiều-nhiều ngoài ý muốn.

Không thay null key bằng một chuỗi chung rồi join mà chưa định nghĩa thành viên “unknown” và kiểm soát cardinality. Có thể dùng unknown dimension trong mô hình kho, nhưng đó là một quyết định mô hình có quy tắc, không phải mẹo nối chuỗi.

## 8. Group by: thay đổi grain và tạo chỉ tiêu có điều kiện

Luồng chính tiếp tục dùng enriched hợp lệ từ mục 6:

```python
region_channel = (
    enriched
    .groupBy("region", "channel")
    .agg(
        F.count("*").alias("order_count"),
        F.sum("net_amount").alias("net_total"),
        F.countDistinct("customer_id").alias("customer_count"),
    )
)

region_channel.orderBy(
    F.col("region").asc_nulls_last(), "channel"
).show()
```

Kỳ vọng:

| region | channel | order_count | net_total | customer_count |
|---|---|---:|---:|---:|
| North | store | 1 | 50.00 | 1 |
| North | web | 2 | 200.00 | 1 |
| South | store | 1 | 80.00 | 1 |
| South | web | 1 | 100.00 | 1 |
| null | store | 1 | 30.00 | 1 |
| null | web | 1 | 70.00 | 1 |

Null region được group thành một nhóm cho mỗi channel. Trong luồng đối soát, nhóm null chứa cả thiếu thuộc tính và thiếu customer mapping. Khi cần phân biệt nguyên nhân, thêm region_status vào group by:

```python
mapping_audit = enriched.groupBy("region_status").agg(
    F.count("*").alias("order_count"),
    F.sum("net_amount").alias("net_total"),
)

mapping_audit.orderBy("region_status").show()
```

Kỳ vọng mapped = 5 đơn/430.00, missing_region = 1 đơn/70.00, missing_customer = 1 đơn/30.00.

Nếu muốn tính nhiều chỉ tiêu có điều kiện trên một tập:

```python
channel_metrics = enriched.groupBy("region").agg(
    F.count("*").alias("order_count"),
    F.sum("net_amount").alias("net_total"),
    F.sum(
        F.when(F.col("channel") == "web", F.col("net_amount"))
         .otherwise(F.lit(D("0.00")))
    ).alias("web_net"),
    F.sum(
        F.when(F.col("channel") == "store", F.col("net_amount"))
         .otherwise(F.lit(D("0.00")))
    ).alias("store_net"),
)

channel_metrics.orderBy(F.col("region").asc_nulls_last()).show()
```

Kỳ vọng North: tổng 250, web 200, store 50; South: 180, web 100, store 80; region null: 100, web 70, store 30.

Phép otherwise(0) ở đây biểu thị một hàng không thuộc channel đang tính, trên tập đã có net xác định. Nó khác với thay refund chưa biết thành 0.

Group by không bảo đảm thứ tự hiển thị. orderBy được thêm để đọc kết quả, không phải một phần của định nghĩa nhóm.

## 9. Count, average, distinct và khả năng cộng qua cấp

Không phải chỉ tiêu nào cũng cộng được từ các nhóm con:

| Chỉ tiêu | Có thể cộng từ nhóm con? | Điều kiện/lưu ý |
|---|---|---|
| Tổng tiền | Thường có | Cùng đơn vị, các nhóm con không chồng lấn |
| Số hàng | Có | Cùng grain và không trùng giữa nhóm |
| Số khách phân biệt | Không nói chung | Một khách có thể xuất hiện ở nhiều nhóm |
| Trung bình | Không lấy trung bình các trung bình tùy ý | Giữ tổng và mẫu số để tính có trọng số |
| Tỷ lệ | Không cộng trực tiếp | Tính lại từ tử số và mẫu số phù hợp |
| Lũy kế/window total lặp trên mỗi hàng | Không cộng lại như measure gốc | Cùng tổng có thể xuất hiện nhiều lần |

Trong fixture, C02 có cả web và store. Customer distinct theo channel là web = 3, store = 3, nhưng toàn bộ chỉ có 5 customer phân biệt trong eligible. Cộng 3 + 3 sẽ đếm C02 hai lần.

Tính trung bình qua trạng thái tổng và số lượng:

```python
region_state = enriched.groupBy("region").agg(
    F.sum("net_amount").alias("sum_net"),
    F.count("net_amount").alias("known_net_count"),
)

region_average = region_state.withColumn(
    "avg_net",
    F.when(
        F.col("known_net_count") > 0,
        F.col("sum_net") / F.col("known_net_count")
    )
)

region_average.orderBy(F.col("region").asc_nulls_last()).show()

overall_from_state = region_state.agg(
    F.sum("sum_net").alias("sum_net"),
    F.sum("known_net_count").alias("known_net_count"),
).withColumn(
    "avg_net",
    F.col("sum_net") / F.col("known_net_count")
)
```

Trung bình đúng là 530/7, xấp xỉ 75.714286. Trung bình North = 250/3, South = 180/2, null region = 100/2. Lấy trung bình ba giá trị này không cho cùng kết quả vì số đơn trong nhóm khác nhau.

Nếu một group không có giá trị tiền xác định, sum/avg có thể null thay vì 0. Định nghĩa mẫu số rõ: “trung bình các đơn có net xác định” khác “tổng tiền trên mọi đơn đã thanh toán”.

Có thể viết group by tương đương bằng SQL. Đăng ký view của fact đã được kiểm soát:

```python
enriched.createOrReplaceTempView("fact_orders")

spark.sql("""
    SELECT
        region,
        channel,
        COUNT(*) AS order_count,
        SUM(net_amount) AS net_total
    FROM fact_orders
    GROUP BY region, channel
    HAVING SUM(net_amount) >= 80
    ORDER BY region NULLS LAST, channel
""").show()
```

HAVING lọc nhóm sau tổng hợp; WHERE lọc hàng đầu vào. Đổi vị trí điều kiện mà không kiểm tra ý nghĩa có thể đổi kết quả.

## 10. Window: thêm thông tin nhóm mà giữ chi tiết đơn

Window xác định nhóm logic, thứ tự và frame để tính kết quả cho từng hàng. Nó không mặc nhiên thu gọn mỗi nhóm thành một hàng như group by. [Window functions](https://spark.apache.org/docs/3.5.10/sql-ref-syntax-qry-select-window.html).

Ví dụ tổng tiền của khách hàng trên từng đơn:

```python
w_customer_all = Window.partitionBy("customer_id")

with_customer_totals = enriched.withColumn(
    "customer_net_total",
    F.sum("net_amount").over(w_customer_all)
)

with_customer_totals.select(
    "order_id", "customer_id", "net_amount", "customer_net_total"
).orderBy("customer_id", "event_ts", "order_id").show()
```

Kỳ vọng:

- C01: mỗi đơn O1001/O1002 có customer_net_total = 200.00.
- C02: O1003/O1004 có customer_net_total = 180.00.
- C03 = 50.00, C04 = 70.00, C99 = 30.00 trên đơn tương ứng.
- Vẫn có bảy hàng.

Đừng cộng customer_net_total trên bảy hàng để lấy tổng toàn bộ: tổng C01 và C02 đã được lặp cho từng đơn.

Tỷ trọng từng đơn trong tổng khách hàng:

```python
with_shares = with_customer_totals.withColumn(
    "customer_share",
    F.when(
        F.col("customer_net_total") != 0,
        F.col("net_amount") / F.col("customer_net_total")
    )
)
```

Điều kiện mẫu số được nêu rõ. Nếu chính sách cho phép số âm hoặc tổng bằng 0 do điều chỉnh, tỷ trọng cần được giải thích theo nghiệp vụ, không chỉ tránh lỗi chia.

Window partitionBy là nhóm logic cho phép tính; không phải lệnh cam kết một file, một executor hoặc một partition vật lý cho mỗi khách. Spark có thể cần exchange/sort để đáp ứng window trong physical plan.

## 11. Lũy kế: ROWS và RANGE khác nhau khi có peer

Định nghĩa lũy kế theo từng đơn với thứ tự xác định:

```python
w_customer_order = Window.partitionBy("customer_id").orderBy(
    "event_ts", "order_id"
)

w_customer_rows = w_customer_order.rowsBetween(
    Window.unboundedPreceding, Window.currentRow
)

running = enriched.withColumn(
    "running_net",
    F.sum("net_amount").over(w_customer_rows)
)

running.select(
    "order_id", "customer_id", "event_ts", "net_amount", "running_net"
).orderBy("customer_id", "event_ts", "order_id").show()
```

C01 có hai đơn cùng timestamp; order_id phân xử thứ tự. Kỳ vọng running_net O1001 = 100.00, O1002 = 200.00. C02 có O1003 = 80.00, O1004 = 180.00.

Đối chiếu với frame theo giá trị timestamp:

```python
w_customer_range = (
    Window.partitionBy("customer_id")
    .orderBy("event_ts")
    .rangeBetween(Window.unboundedPreceding, Window.currentRow)
)

peer_demo = (
    enriched
    .withColumn("running_rows", F.sum("net_amount").over(w_customer_rows))
    .withColumn("running_range", F.sum("net_amount").over(w_customer_range))
)

peer_demo.where(F.col("customer_id") == "C01").select(
    "order_id", "event_ts", "net_amount", "running_rows", "running_range"
).orderBy("event_ts", "order_id").show()
```

Kỳ vọng:

| order_id | net_amount | running_rows | running_range |
|---|---:|---:|---:|
| O1001 | 100.00 | 100.00 | 200.00 |
| O1002 | 100.00 | 200.00 | 200.00 |

RANGE đến current row theo timestamp bao các peer cùng giá trị timestamp. ROWS đến current row theo thứ tự đã phân xử đi qua từng hàng.

Khi có orderBy mà không khai báo frame, window aggregate dùng growing RANGE frame mặc định trong API tham chiếu. Vì vậy nên viết frame rõ cho lũy kế theo hàng. [Mặc định của Window](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.Window.html).

Không “sửa” peer bằng cách thêm một khóa bất kỳ nếu yêu cầu thực sự là gộp cùng thời điểm. Chọn frame theo câu hỏi nghiệp vụ: lũy kế từng giao dịch hay tổng đến một giá trị thời gian gồm tất cả peer.

## 12. Xếp hạng, top-k và lấy giá trị hàng trước

Trong mỗi region, xếp đơn theo net giảm dần:

```python
w_rank_amount = Window.partitionBy("region").orderBy(
    F.col("net_amount").desc()
)

w_row_number = Window.partitionBy("region").orderBy(
    F.col("net_amount").desc(),
    F.col("order_id").asc()
)

ranked = (
    enriched
    .withColumn("amount_rank", F.rank().over(w_rank_amount))
    .withColumn("amount_dense_rank", F.dense_rank().over(w_rank_amount))
    .withColumn("row_num", F.row_number().over(w_row_number))
)

ranked.select(
    "region", "order_id", "net_amount",
    "amount_rank", "amount_dense_rank", "row_num"
).orderBy(
    F.col("region").asc_nulls_last(), F.col("net_amount").desc(), "order_id"
).show()
```

North có ba đơn:

| order_id | net_amount | rank | dense_rank | row_num |
|---|---:|---:|---:|---:|
| O1001 | 100.00 | 1 | 1 | 1 |
| O1002 | 100.00 | 1 | 1 | 2 |
| O1009 | 50.00 | 3 | 2 | 3 |

- Row_number phân biệt từng hàng; phải có quy tắc phân xử khi cần kết quả ổn định.
- Rank giữ đồng hạng và để khoảng trống sau nhóm hòa.
- Dense_rank giữ đồng hạng và không để khoảng trống.

Không thêm order_id vào window rank nếu mục tiêu là đồng hạng theo net. Khi thêm một key unique vào orderBy, hai đơn cùng net không còn là peer theo toàn bộ thứ tự.

Chọn đúng “top 2”:

| Câu hỏi | Điều kiện | Kết quả North |
|---|---|---|
| Tối đa hai đơn, phân xử theo order_id | row_num <= 2 | O1001, O1002 |
| Các đơn có rank không quá 2 | amount_rank <= 2 | O1001, O1002 |
| Hai mức net lớn nhất, giữ mọi đơn đồng mức | amount_dense_rank <= 2 | Cả ba đơn |

Top-k giữ đồng hạng có thể trả nhiều hơn k hàng. Trong nhóm region null của luồng đối soát, O1006/O1007 cũng được xếp cùng nhóm; đừng gọi đó là một khu vực nghiệp vụ đã xác định.

Lấy net của đơn trước theo khách hàng:

```python
with_previous = (
    enriched
    .withColumn(
        "previous_net",
        F.lag("net_amount", 1).over(w_customer_order)
    )
    .withColumn(
        "net_change",
        F.col("net_amount") - F.col("previous_net")
    )
)

with_previous.select(
    "customer_id", "order_id", "net_amount", "previous_net", "net_change"
).orderBy("customer_id", "event_ts", "order_id").show()
```

C01: O1002 có previous_net = 100 và net_change = 0. C02: O1004 có previous_net = 80 và net_change = 20. Hàng đầu của mỗi khách có previous_net null; không tự coi chênh lệch đó là 0 nếu nghiệp vụ cần phân biệt chưa có lịch sử.

Lag/lead dùng vị trí hàng theo thứ tự window, không tự hiểu “ngày hôm trước”. Với dữ liệu nhiều phiên bản, chọn bản mới nhất bằng row_number cũng cần khóa, thứ tự version và chính sách xung đột rõ; không chọn một hàng ngẫu nhiên để che trùng.

## 13. Cửa sổ theo ngày: hai hàng gần nhất khác hai ngày lịch

Tổng hợp trước về grain một hàng mỗi ngày:

```python
daily = enriched.groupBy("order_date").agg(
    F.count("*").alias("order_count"),
    F.sum("net_amount").alias("daily_net"),
)

daily.orderBy("order_date").show()
```

Kỳ vọng:

| order_date | order_count | daily_net |
|---|---:|---:|
| 2026-12-01 | 3 | 280.00 |
| 2026-12-02 | 1 | 100.00 |
| 2026-12-05 | 3 | 150.00 |

Không có hàng ngày 3–4 trong fixture. So sánh hai frame:

```python
daily_indexed = daily.withColumn(
    "day_index",
    F.datediff(
        F.col("order_date"),
        F.lit("1970-01-01").cast("date")
    ).cast("long")
)

w_two_rows = Window.orderBy("day_index").rowsBetween(-1, 0)
w_two_calendar_days = Window.orderBy("day_index").rangeBetween(-1, 0)

rolling = (
    daily_indexed
    .withColumn(
        "last_two_observed_rows",
        F.sum("daily_net").over(w_two_rows)
    )
    .withColumn(
        "current_and_previous_calendar_day",
        F.sum("daily_net").over(w_two_calendar_days)
    )
)

rolling.orderBy("order_date").show()
```

Kỳ vọng:

| ngày | hai hàng quan sát gần nhất | ngày hiện tại và ngày lịch trước |
|---|---:|---:|
| 2026-12-01 | 280.00 | 280.00 |
| 2026-12-02 | 380.00 | 380.00 |
| 2026-12-05 | 250.00 | 150.00 |

ROWS ở ngày 5 lấy thêm hàng ngày 2 vì đó là hàng trước. RANGE dựa trên day_index lấy ngày 4–5, nên chỉ có 150 của ngày 5.

Offset RANGE hữu hạn trong API PySpark tham chiếu cần một biểu thức order số phù hợp; offset thay giá trị của biểu thức đó. Bài dùng chỉ số ngày để `-1` có nghĩa là một ngày lịch, không phải một giây hoặc một dòng. [API rangeBetween](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.Window.rangeBetween.html).

Nếu cần “trung bình mỗi ngày lịch”, không chỉ avg trên những ngày có hàng: phải định nghĩa ngày thiếu là 0, chưa nạp hay chưa biết. Một date spine rồi left join có thể cần thiết khi ngày vắng thực sự có nghĩa không phát sinh và dữ liệu đã đủ.

Window không partitionBy trong ví dụ hoạt động trên ba hàng tổng hợp toàn kỳ. Trên dữ liệu chi tiết lớn, window toàn cục có thể tạo nút thắt; nếu chỉ tiêu theo vùng/khách, dùng nhóm logic đúng yêu cầu. Không thêm partitionBy chỉ để nhanh hơn nếu nó làm thay câu hỏi nghiệp vụ.

## 14. Rollup và cube: nhiều cấp tổng hợp trong cùng đầu ra

Group by(region, channel) chỉ có mức chi tiết region-channel. Khi cần subtotal, rollup/cube tạo nhiều grouping set từ cùng đầu vào. [Group by và tổng hợp nâng cao](https://spark.apache.org/docs/3.5.10/sql-ref-syntax-qry-select-groupby.html).

Với hai chiều theo thứ tự region, channel:

| Cách làm | Các mức |
|---|---|
| Group by | (region, channel) |
| Rollup(region, channel) | (region, channel), (region), () |
| Cube(region, channel) | (region, channel), (region), (channel), () |

`()` là tổng toàn bộ. Rollup theo thứ tự channel, region tạo subtotal channel thay cho subtotal region; thứ tự các chiều có ý nghĩa.

Tạo rollup và cube, giữ metadata ngay trong aggregate:

```python
rollup_result = enriched.rollup("region", "channel").agg(
    F.count("*").alias("order_count"),
    F.sum("net_amount").alias("net_total"),
    F.grouping("region").alias("g_region"),
    F.grouping("channel").alias("g_channel"),
    F.grouping_id("region", "channel").alias("gid"),
)

cube_result = enriched.cube("region", "channel").agg(
    F.count("*").alias("order_count"),
    F.sum("net_amount").alias("net_total"),
    F.grouping("region").alias("g_region"),
    F.grouping("channel").alias("g_channel"),
    F.grouping_id("region", "channel").alias("gid"),
)

rollup_result.orderBy(
    "gid", F.col("region").asc_nulls_last(),
    F.col("channel").asc_nulls_last()
).show()

cube_result.orderBy(
    "gid", F.col("region").asc_nulls_last(),
    F.col("channel").asc_nulls_last()
).show()
```

Với fixture chính:

- Mức chi tiết có 6 nhóm.
- Subtotal region có 3 nhóm: North, South, region null.
- Subtotal channel có 2 nhóm: store và web.
- Tổng toàn bộ có 1 nhóm.
- Rollup có 10 hàng; cube có 12 hàng.

Đây là số hàng của fixture, không phải công thức chung cho mọi dữ liệu. Số grouping set của cube với n chiều đơn giản là 2^n; số hàng còn phụ thuộc số tổ hợp giá trị thực tế và các tập nhóm được yêu cầu.

Không cộng net_total trên toàn bộ rollup/cube để lấy doanh thu. Mỗi đơn đã đóng góp ở nhiều cấp. Trong fixture, cộng mọi hàng rollup sẽ ra 1590, cube sẽ ra 2120; cả hai đều không phải tổng nghiệp vụ 530.

## 15. Grouping metadata phân biệt subtotal với null dữ liệu

Trong tổng hợp nhiều cấp, null có thể mang hai ý nghĩa:

1. Giá trị region của dữ liệu thật chưa biết.
2. Chiều region được tổng hợp bỏ qua ở một subtotal.

`grouping(column)` bằng 1 khi chiều đó được gom lên, bằng 0 khi chiều còn ở cấp nhóm. `grouping_id` kết hợp các bit theo thứ tự cột. Với region, channel: gid = 2 × g_region + g_channel. Danh sách cột grouping_id cần khớp grouping columns theo API. [API grouping_id](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.functions.grouping_id.html).

| gid | g_region | g_channel | Cấp nhóm |
|---:|---:|---:|---|
| 0 | 0 | 0 | Region-channel chi tiết |
| 1 | 0 | 1 | Subtotal region |
| 2 | 1 | 0 | Subtotal channel |
| 3 | 1 | 1 | Grand total |

Các hàng null dễ nhầm trong cube:

| region | channel | gid | net_total | Ý nghĩa |
|---|---|---:|---:|---|
| null | store | 0 | 30.00 | Chi tiết region chưa biết, store |
| null | web | 0 | 70.00 | Chi tiết region chưa biết, web |
| null | null | 1 | 100.00 | Subtotal của region chưa biết |
| null | store | 2 | 160.00 | Tất cả region, channel store |
| null | web | 2 | 370.00 | Tất cả region, channel web |
| null | null | 3 | 530.00 | Tất cả region và channel |

Hai hàng cùng region=null/channel=null vẫn là hai cấp khác nhau. Nếu xóa gid rồi dropDuplicates theo hai chiều, có thể mất subtotal hoặc grand total hợp lệ.

Tạo nhãn trình bày sau khi giữ metadata:

```python
cube_labeled = (
    cube_result
    .withColumn(
        "region_label",
        F.when(F.col("g_region") == 1, F.lit("ALL_REGIONS"))
         .when(F.col("region").isNull(), F.lit("UNKNOWN_REGION"))
         .otherwise(F.col("region"))
    )
    .withColumn(
        "channel_label",
        F.when(F.col("g_channel") == 1, F.lit("ALL_CHANNELS"))
         .otherwise(F.col("channel"))
    )
)

cube_labeled.select(
    "region_label", "channel_label", "gid", "order_count", "net_total"
).orderBy("gid", "region_label", "channel_label").show()
```

Các nhãn ALL/UNKNOWN là cách hiển thị của lab, không dùng làm khóa thay thế cho metadata. Trong dữ liệu thật, một giá trị nguồn có thể trùng chuỗi nhãn; lưu cấp nhóm/gid hoặc các trường cấu trúc tách biệt.

Lấy grand total đúng:

```python
grand_total = cube_result.where(F.col("gid") == 3)
grand_total.select("order_count", "net_total").show()
```

Kỳ vọng 7 đơn và 530.00. Lấy mức chi tiết dùng gid = 0; subtotal theo region dùng gid = 1.

## 16. Grouping sets: chỉ tính các cấp sản phẩm cần

Cube tạo mọi tổ hợp cấp, có thể không cần thiết khi có nhiều chiều. Grouping sets cho phép khai báo đúng các cấp mong muốn.

Ví dụ sản phẩm chỉ cần chi tiết region-channel, subtotal channel và grand total:

```python
selected_levels = spark.sql("""
    SELECT
        region,
        channel,
        GROUPING_ID(region, channel) AS gid,
        COUNT(*) AS order_count,
        SUM(net_amount) AS net_total
    FROM fact_orders
    GROUP BY GROUPING SETS (
        (region, channel),
        (channel),
        ()
    )
""")

selected_levels.orderBy(
    "gid", F.col("region").asc_nulls_last(),
    F.col("channel").asc_nulls_last()
).show()
```

Kỳ vọng có 9 hàng: 6 chi tiết, 2 subtotal channel và 1 tổng toàn bộ. Gid xuất hiện là 0, 2, 3; không có subtotal region gid 1.

Việc chọn cấp là một phần hợp đồng đầu ra. Consumer phải biết đang đọc chi tiết, subtotal hay grand total; chỉ thêm một cột tiền giống nhau cho mọi mức rồi để công cụ BI cộng mặc định dễ gây đếm nhiều lần.

Grouping sets có ngữ nghĩa tương đương hợp các kết quả tổng hợp theo các tập nhóm được yêu cầu. Không dùng các grouping set lặp nếu không muốn có đầu ra lặp cấp. Với nhiều chiều hoặc biểu thức nhóm, giữ tên và thứ tự metadata nhất quán.

Nếu tạo các cấp bằng nhiều groupBy rồi unionByName, cần thêm một cột level/gid đúng ngay từ từng nhánh. Đặt null vào chiều không dùng mà không có level sẽ làm mất khả năng phân biệt null thật với tổng hợp.

## 17. Pivot: đổi hình dạng bảng, vẫn cần aggregate đúng

Pivot biến các giá trị của một chiều thành cột. Nó không tự tạo subtotal như cube.

```python
pivoted = (
    enriched
    .groupBy("region")
    .pivot("channel", ["web", "store"])
    .agg(F.sum("net_amount"))
)

pivoted.orderBy(F.col("region").asc_nulls_last()).show()
```

Kỳ vọng:

| region | web | store |
|---|---:|---:|
| North | 200.00 | 50.00 |
| South | 100.00 | 80.00 |
| null | 70.00 | 30.00 |

Khai báo danh sách channel giúp schema đầu ra được chốt. Khi bỏ danh sách, Spark cần xác định các giá trị phân biệt để tạo cột, có thể thêm công việc và khiến schema thay đổi theo dữ liệu. [API pivot](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.GroupedData.pivot.html).

Kiểm tra miền giá trị trước khi dùng danh sách cố định:

```python
unexpected_channels = enriched.where(
    F.col("channel").isNull()
    | ~F.col("channel").isin("web", "store")
)

assert unexpected_channels.limit(1).count() == 0
```

Nếu ngày mai có channel partner nhưng bảng pivot chỉ có web/store, cần chính sách thêm cột hoặc phân loại. Không coi bảng không có cột partner là bằng chứng channel đó không phát sinh.

Ô pivot không có dữ liệu có thể null. Trên tập đã có net xác định, có thể trình bày ô vắng là 0 nếu đúng ý nghĩa báo cáo:

```python
pivot_display = (
    pivoted
    .withColumn(
        "web",
        F.coalesce(F.col("web"), F.lit(D("0.00")))
    )
    .withColumn(
        "store",
        F.coalesce(F.col("store"), F.lit(D("0.00")))
    )
)
```

Điều này không hợp thức hóa việc thay refund chưa biết của O1008 thành 0. Một bên là tổ hợp không có hàng trên tập hợp lệ; bên kia là giá trị nguồn chưa được xác định.

Không pivot một chiều có hàng triệu giá trị như order_id để tạo hàng triệu cột. Chọn bảng dạng dài cho các chiều có cardinality cao hoặc biến động mạnh; chỉ xoay sang dạng rộng khi consumer cần một schema hữu hạn có quản lý.

## 18. Đọc physical plan và tối ưu sau khi đúng ngữ nghĩa

Dùng explain để xem các operator thật:

```python
enriched.explain("formatted")
region_channel.explain("formatted")
running.explain("formatted")
cube_result.explain("formatted")
pivoted.explain("formatted")
```

Formatted explain chia sơ đồ physical plan và chi tiết node; extended còn cho các lớp logical plan. Nó là bằng chứng kế hoạch, không phải phép đo thời gian đã chạy. [API explain](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.explain.html).

Những dấu hiệu thường gặp:

| Thao tác | Operator có thể thấy | Câu hỏi cần đọc |
|---|---|---|
| Join | BroadcastHashJoin, SortMergeJoin hoặc chiến lược khác | Phía nào broadcast/shuffle? |
| Group by | Partial/final HashAggregate hoặc aggregate phù hợp | Dữ liệu có được giảm cục bộ trước exchange? |
| Window | Exchange, Sort, Window | Nhóm logic và thứ tự có đúng không? |
| Rollup/cube | Expand, aggregate, grouping id | Có bao nhiêu cấp phải tính? |
| Pivot | Aggregate/PivotFirst hoặc biểu thức tương đương | Miền cột và lượng trạng thái bao nhiêu? |
| AQE | AdaptiveSparkPlan và plan cuối | Kế hoạch sau action có đổi không? |

Một join có thể dùng broadcast nếu dimension đủ nhỏ và chiến lược phù hợp; không phải mọi join đều shuffle cả hai phía. Broadcast cũng tiêu tốn tài nguyên và không sửa trùng khóa. AQE có thể đổi một số chiến lược hoặc số partition sau shuffle. [Tối ưu Spark SQL](https://spark.apache.org/docs/3.5.10/sql-performance-tuning.html).

Ví dụ so sánh kế hoạch, không thay đổi dữ liệu dimension:

```python
broadcast_enriched = eligible.join(
    F.broadcast(dimension),
    on=["customer_id"],
    how="left"
)

broadcast_enriched.explain("formatted")
```

Với dimension nhỏ của lab, broadcast là cách quan sát hợp lý, nhưng fixture chín đơn không đại diện hiệu năng production. Không ghi tỷ lệ nhanh hơn nếu chưa đo trên workload phù hợp.

Các thay đổi thường có ích khi giữ đúng ý nghĩa:

- Lọc trạng thái và kiểm tra phạm vi trước những phép trao đổi lớn.
- Chỉ giữ cột cần thiết qua join/window.
- Kiểm soát dimension theo khóa hoặc hiệu lực trước join fact.
- Tổng hợp về grain cần thiết trước window ngày khi không cần chi tiết từng đơn.
- Chọn grouping sets thay cube nếu sản phẩm chỉ cần một số cấp.
- Khai báo miền pivot hữu hạn.
- Tái sử dụng window specification có cùng nhóm/thứ tự để planner có cơ hội tổ chức công việc hiệu quả.

Những thay đổi cần thận trọng:

- Tổng hợp trước join có thể làm mất key/time cần để nối dimension lịch sử.
- Filter sau outer join có thể đổi tập hàng.
- Thêm tie-breaker vào rank có thể đổi ngữ nghĩa đồng hạng.
- Thêm partitionBy vào window toàn cục có thể đổi kết quả.
- Coalesce về một partition có thể tạo nút thắt, không giải quyết phân bố key.
- Dữ liệu region null lớn có thể tạo một nhóm/window nóng; cần mô hình/chính sách phù hợp, không chia ngẫu nhiên nếu làm sai nhóm.

Mỗi action chẩn đoán như count/show/collect tạo công việc. Dữ liệu lớn cần kế hoạch kiểm tra có mục đích, có thể persist một tập được tái sử dụng nếu lợi ích và bộ nhớ phù hợp, rồi unpersist khi xong. Cache không thay thế kiểm tra grain hoặc chất lượng.

## 19. Đối soát theo từng ranh giới xử lý

Một bảng kỳ vọng giúp nhận biết sai lệch bắt đầu từ đâu:

| Tầng | Grain | Hàng | Tổng net xác định |
|---|---|---:|---:|
| orders | Một hàng mỗi đơn | 9 | Chưa phải tập báo cáo |
| paid | Một hàng mỗi đơn paid | 8 | 530 từ 7 giá trị không null |
| eligible | Một hàng mỗi đơn paid có net | 7 | 530 |
| enriched left join đúng | Giữ grain eligible | 7 | 530 |
| region-channel | Một hàng mỗi region/channel | 6 | 530 khi cộng mức chi tiết |
| daily | Một hàng mỗi ngày có dữ liệu | 3 | 530 |
| running | Một hàng mỗi đơn eligible | 7 | Measure gốc net vẫn 530 |
| rollup | Chi tiết + region + grand | 10 | Chỉ cộng trong một cấp phù hợp |
| cube | Chi tiết + region + channel + grand | 12 | Chỉ cộng trong một cấp phù hợp |
| grouping sets được chọn | Chi tiết + channel + grand | 9 | Chỉ cộng trong một cấp phù hợp |
| pivot | Một hàng mỗi region | 3 | Web 370 + store 160 |

Có thể đối chiếu chính xác các ô region-channel vì fixture nhỏ:

```python
expected_cells = {
    ("North", "store"): (1, D("50.00")),
    ("North", "web"): (2, D("200.00")),
    ("South", "store"): (1, D("80.00")),
    ("South", "web"): (1, D("100.00")),
    (None, "store"): (1, D("30.00")),
    (None, "web"): (1, D("70.00")),
}

observed_cells = {
    (row["region"], row["channel"]):
        (row["order_count"], row["net_total"])
    for row in region_channel.collect()
}

assert observed_cells == expected_cells
```

Kiểm tra các cấp cube riêng:

```python
cube_level_check = (
    cube_result
    .groupBy("gid")
    .agg(
        F.count("*").alias("cells"),
        F.sum("order_count").alias("orders_at_level"),
        F.sum("net_total").alias("net_at_level"),
    )
)

cube_level_check.orderBy("gid").show()
```

Kỳ vọng:

| gid | cells | orders_at_level | net_at_level |
|---:|---:|---:|---:|
| 0 | 6 | 7 | 530.00 |
| 1 | 3 | 7 | 530.00 |
| 2 | 2 | 7 | 530.00 |
| 3 | 1 | 7 | 530.00 |

Mỗi cấp đã bao phủ tập bảy đơn một lần. Cộng dọc qua cả bốn cấp sẽ đếm lại cùng dữ liệu.

Kiểm tra ảnh hưởng null cần được giữ trong báo cáo:

```text
Đơn chưa biết net: O1008, gross 20.00.
Đơn eligible thiếu customer mapping: O1007, net 30.00.
Đơn eligible có customer nhưng thiếu region: O1006, net 70.00.
Tổng báo cáo net xác định: 530.00 từ 7 đơn.
```

Kết luận phù hợp là “530.00 trên tập net xác định, có một đơn paid chưa đủ dữ liệu tiền hoàn”. Không ghi “mọi đơn paid có tổng net 530.00” khi O1008 chưa xác định.

Chẩn đoán nhanh:

| Dấu hiệu | Kiểm tra trước |
|---|---|
| Tổng tăng sau join | Số bản ghi khớp mỗi key và dimension bị trùng/lịch sử |
| Tổng giảm sau left join | Filter sau join, điều kiện bên phải và phần mapping thiếu |
| Cột nhập nhằng | Alias/select sau join, key dùng list hay expression |
| Lũy kế nhảy đồng loạt ở cùng timestamp | RANGE peers và frame mặc định |
| Top-k không ổn định | Thứ tự phân xử row_number và ngữ nghĩa đồng hạng |
| Rolling chứa ngày quá xa | Đang dùng ROWS hay RANGE theo đơn vị đúng |
| Null subtotal bị lẫn null thật | Có giữ grouping()/grouping_id không |
| Tổng cube lớn hơn số gốc | Có đang cộng nhiều cấp vào nhau không |
| Pivot mất một channel mới | Danh sách giá trị pivot và kiểm tra miền đầu vào |
| Average lệch khi gộp nhóm | Đã giữ tổng/mẫu số hay lấy trung bình các trung bình |

Một báo cáo vận hành nên ghi grain, tập đủ điều kiện, phần dữ liệu loại/cách ly, schema kiểu tiền, window order/frame, các grouping level và revision của logic. Đây là thông tin cần để consumer hiểu số liệu khi pipeline tiếp tục được cập nhật.

## 20. Bài tập và phần tự đối chiếu

### Đề bài

1. Tại sao bài không thay refund null của O1008 thành 0? Số paid, số net xác định và tổng net xác định là bao nhiêu?
2. Eligible left join customers cho bảy hàng nhưng inner join chỉ sáu. Hàng nào bị loại và tổng tiền thay đổi ra sao?
3. Nếu customer C02 xuất hiện hai lần trong dimension, hãy tính số hàng và tổng sau left join. CountDistinct order_id có phát hiện đầy đủ vấn đề không?
4. Viết yêu cầu “chỉ lấy các đơn có customer tồn tại nhưng không cần thêm cột dimension” bằng loại join nào?
5. Tính tổng theo region/channel và giải thích vì sao region null có hai nguyên nhân nguồn.
6. Vì sao số khách distinct web cộng store không bằng số khách distinct toàn bộ? Hãy tính cả ba số.
7. C01 có hai đơn cùng timestamp và net 100. So sánh lũy kế ROWS có order_id phân xử với RANGE theo timestamp.
8. Trong nhóm North, top hai hàng, top rank <= 2 và top hai mức giá trị khác nhau có giống nhau không?
9. Vì sao cửa sổ hai hàng quan sát ở ngày 5 cho 250 nhưng cửa sổ ngày hiện tại/ngày lịch trước cho 150?
10. Rollup(region, channel) có subtotal channel không? Đổi thứ tự hai chiều có giữ nguyên các cấp không?
11. Trong cube, region=null/channel=null có thể là hai hàng khác nhau như thế nào? Chỉ ra gid và tổng của chúng.
12. Nếu cộng mọi net_total của cube, fixture cho bao nhiêu? Vì sao không phải tổng nghiệp vụ?
13. Nếu chỉ cần chi tiết và tổng theo channel cùng grand total, cần grouping set nào và số hàng kỳ vọng là bao nhiêu?
14. Nêu hai trường hợp một thay đổi được gọi là “tối ưu” lại làm đổi ngữ nghĩa.
15. Lập báo cáo thực hành, đánh dấu mọi bước chưa thực thi và không dùng kỳ vọng làm số đo.

### Tự đối chiếu

1. Null nghĩa chưa biết tiền hoàn nên net chưa biết. Có 8 đơn paid, 7 net xác định, tổng 530.00; còn O1008 cần làm rõ.
2. O1007 có C99 thiếu dimension, net 30.00. Inner bỏ hàng này nên còn 6 hàng/tổng 500.00. O1006 vẫn khớp C04 dù region null.
3. Hai đơn C02 bị nhân đôi: 9 hàng, tổng 710.00. Distinct order_id vẫn là 7, vì vậy chỉ tiêu này đơn độc có thể che lỗi tổng.
4. Left semi join, với key và phạm vi dimension đã được định nghĩa.
5. North-web 200, North-store 50, South-web 100, South-store 80, null-web 70, null-store 30. Null-web đến từ C04 thiếu region; null-store đến từ C99 thiếu customer mapping.
6. Web có C01/C02/C04 = 3 khách; store có C02/C03/C99 = 3 khách; toàn bộ = 5 vì C02 xuất hiện ở cả hai.
7. ROWS cho O1001 = 100, O1002 = 200 theo order_id. RANGE theo timestamp cho cả hai = 200 vì chúng cùng peer.
8. Row_number <= 2 lấy O1001/O1002 theo quy tắc phân xử. Rank <= 2 cũng lấy hai đơn này trong fixture. Dense_rank <= 2 lấy cả O1009 = 50 vì đó là mức giá trị lớn thứ hai.
9. ROWS lấy hàng trước là ngày 2 với 100, rồi cộng ngày 5 với 150. RANGE theo chỉ số ngày lấy ngày 4–5, chỉ có 150 của ngày 5.
10. Không có subtotal channel khi rollup theo region trước. Đổi thứ tự sẽ đổi subtotal cần tính; chi tiết và grand total có thể còn giống nhưng cấp trung gian khác.
11. Gid 1 là subtotal region chưa biết, 100.00. Gid 3 là grand total, 530.00. Không được bỏ gid rồi gộp/xóa trùng theo hai chiều.
12. 2120.00, tức 4 × 530 vì mỗi đơn đóng góp ở bốn cấp. Chọn gid 3 để lấy một grand total hoặc cộng duy nhất các ô gid 0.
13. (region, channel), (channel), (). Có 6 + 2 + 1 = 9 hàng trong fixture; gid 0/2/3.
14. Ví dụ đổi left join thành inner để giảm hàng; lọc region bên phải sau outer join; tổng hợp trước join làm mất thời gian hiệu lực; thêm key unique vào rank; đổi window toàn cục thành nhiều nhóm.
15. Báo cáo phân biệt kết quả kỳ vọng và quan sát thực tế, ghi rõ số hàng, tổng, null/mapping issues, frame window, cấp nhóm và plan đã đọc.

Mẫu báo cáo:

```text
Runtime va cau hinh timezone/ANSI:
Nguon/fixture va grain:
Tap paid / eligible / amount issues:
Hop dong key dimension va ket qua kiem tra:
Loai join, so hang/tong truoc va sau:
Cac group key va chi tieu:
Window partition/order/frame va tie-break:
Cac grouping set/gid duoc phuc vu:
Chinh sach null va pivot values:
Doi soat so hang, khoa, tong va cac o mau:
Physical plan va so do thuc nghiem neu co:
Phan chua thuc hien hoac chua du du lieu:
Ket luan trong pham vi da kiem tra:
```

Kết quả đáng tin cậy bắt đầu từ việc giữ grain và ý nghĩa giá trị qua từng bước. Join xác định hàng gặp nhau, group by xác định nhóm thu gọn, window xác định ngữ cảnh trên từng hàng, còn tổng hợp nhiều chiều phải giữ rõ cấp của mỗi dòng kết quả.