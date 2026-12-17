# Xử lý dữ liệu lớn bằng Spark và tối ưu join bị lệch

## 1. Mục tiêu của bài thực hành

Trong dự án tổng hợp này, bạn xây dựng một luồng batch thuộc phạm vi **DATA_ENGINEERING**: đọc sự kiện, làm giàu bằng bảng khách hàng, kiểm tra tính đúng đắn, tạo bảng tổng hợp và thu thập bằng chứng vận hành. Trọng tâm là một phép join có khóa xuất hiện quá nhiều, khiến một số task xử lý lâu hơn phần còn lại.

Sau bài học, bạn cần làm được các việc sau:

- Phân biệt dữ liệu đầu vào lớn, phân bố khóa lệch và kết quả join tăng nổ.
- Đọc kế hoạch thực thi cùng số liệu task để tìm đúng nút thắt.
- So sánh baseline với broadcast join, Adaptive Query Execution (AQE) và salting có chọn lọc.
- Chứng minh tối ưu không làm mất sự kiện, tăng bản ghi hoặc thay đổi doanh thu.
- Đề xuất cách đưa tác vụ vào pipeline có điều phối, kiểm tra chất lượng và truy vết nguồn gốc.

Bài dùng dữ liệu tổng hợp, chạy trong môi trường Spark cục bộ đã chuẩn bị sẵn. Không cần tài khoản đám mây, dữ liệu khách hàng thật hoặc dịch vụ trả phí. Các đoạn Python là nội dung để người học thực hành, không phải kết quả benchmark đã được chạy sẵn.

## 2. Đề bài và hợp đồng dữ liệu

### 2.1. Bối cảnh

Một nền tảng thương mại ghi nhận sự kiện thanh toán. Nhiều lượt mua không đăng nhập được gán `customer_id = 0`. Pipeline cần nối sự kiện với bảng phân khúc khách hàng rồi tổng hợp số sự kiện và giá trị giao dịch theo ngày, phân khúc.

Trong bản mô phỏng:

| Thuộc tính | Quy ước |
|---|---|
| Bảng sự kiện | Một dòng cho mỗi `event_id` |
| Bảng khách hàng | Một dòng duy nhất cho mỗi `customer_id` |
| Khóa khách vãng lai | `0`, có dòng tương ứng trong bảng khách hàng |
| Khóa thiếu | `NULL`, không được đổi ngầm thành `0` |
| Khóa không tồn tại | Được giữ lại khi làm giàu |
| Loại join | Left equi-join từ sự kiện sang khách hàng |
| Đơn vị tiền | Đồng Việt Nam, số nguyên `long` |
| Phân khúc chưa ánh xạ | `unmapped` |
| Ngày dữ liệu mẫu | `2025-01-15` |

Hai giá trị `NULL` và `0` có ý nghĩa khác nhau. Gộp chúng chỉ để giảm số khóa sẽ làm thay đổi nghiệp vụ. Bảng khách hàng ở đây là snapshot có khóa duy nhất, không phải bảng SCD Type 2 cần nối thêm khoảng hiệu lực.

### 2.2. Yêu cầu bàn giao

1. Một baseline thực sự thực hiện shuffle join.
2. Bằng chứng xác định khóa nóng và stage bị lệch.
3. Ba phương án so sánh: broadcast, AQE, salting.
4. Kết quả kiểm tra toàn vẹn đầu ra.
5. Bảng đo có thông tin môi trường, cấu hình và chi phí bổ sung.
6. Quyết định lựa chọn phương án, kèm điều kiện cần xem xét lại.

Không đặt trước kết luận “salting luôn nhanh nhất”. Với bảng khách hàng nhỏ trong bài, broadcast là ứng viên đơn giản đáng thử trước. Salting phục vụ tình huống phía còn lại không thể broadcast an toàn hoặc chỉ một nhóm khóa cần xử lý riêng.

## 3. Vì sao join có thể bị lệch?

Giả sử Spark phân phối dòng bằng hàm băm của khóa join. Những dòng cùng `customer_id` cần gặp nhau ở cùng vùng xử lý của một shuffle join. Nếu 60% sự kiện mang khóa `0`, tăng số shuffle partition không tự chia các dòng của khóa này sang nhiều partition.

Ba vấn đề cần phân biệt:

| Vấn đề | Dấu hiệu cần tìm | Hướng xử lý ban đầu |
|---|---|---|
| Scan lệch | Một số task đọc file rất lớn hoặc chậm ngay trước join | Xem kích thước file, khả năng chia file, bộ lọc và định dạng |
| Join lệch theo khóa | Một số task shuffle đọc nhiều hơn và kết thúc rất muộn | Kiểm tra khóa nóng, chiến lược join, AQE hoặc salting |
| Nổ số dòng | Kết quả tăng mạnh do nhiều dòng trùng khóa ở cả hai phía | Xác định lại quan hệ và hợp đồng khóa |

Với một khóa `k`, nếu phía trái có `L(k)` dòng và phía phải có `R(k)` dòng khớp, phần kết quả khớp có `L(k) × R(k)` dòng. Một triệu sự kiện nối với ba dòng khách hàng cùng khóa tạo ba triệu dòng. Salting không sửa được lỗi nhân bản nghiệp vụ này.

Một task chậm chưa đủ chứng minh skew. Máy thực thi gặp lỗi đĩa, thu gom bộ nhớ kéo dài, retry hoặc tài nguyên dùng chung cũng có thể tạo đuôi thời gian dài. Cần đối chiếu lượng dữ liệu task xử lý với thời gian của nó.

## 4. Chuẩn bị dữ liệu tái lập được

Dùng PySpark 3.5.x trong một môi trường thực hành đã được cài đặt tương thích. Bản tài liệu tham chiếu cho cấu hình trong bài là Spark 3.5.4. Ghi lại phiên bản thực tế, số lõi, bộ nhớ và số executor của môi trường bạn dùng.

Chạy các khối Python trong cùng một phiên theo thứ tự. Mặc định chỉ tạo 200.000 dòng để kiểm tra chức năng. Đó không phải quy mô đủ để mô phỏng đáng tin cậy mọi giới hạn của một cụm lớn.

### 4.1. Tạo SparkSession và dữ liệu

```python
import os
from time import perf_counter
from pyspark.sql import SparkSession, functions as F

spark = (
    SparkSession.builder
    .appName("capstone-spark-skew-join")
    .master("local[4]")
    .config("spark.sql.shuffle.partitions", "64")
    .getOrCreate()
)

# Chỉ giữ master local khi chạy bài trên một máy.
# Khi chuyển sang cụm được cấp phép, để cơ chế triển khai cấp master.
N = int(os.environ.get("N_EVENTS", "200000"))
M = 10000
S = 16

# Ràng buộc để các tỷ lệ và tổng tiền mẫu có kết quả chính xác.
assert 1000 <= N <= 1_000_000_000 and N % 1000 == 0

events = (
    spark.range(N)
    .withColumnRenamed("id", "event_id")
    .withColumn(
        "customer_id",
        F.when(F.col("event_id") % 100 < 60, F.lit(0))
        .when(
            F.col("event_id") % 100 < 65,
            F.lit(None).cast("long")
        )
        .when(F.col("event_id") % 100 < 67, F.lit(M + 99))
        .otherwise(F.pmod(F.col("event_id"), F.lit(M)) + 1)
        .cast("long")
    )
    .withColumn("event_date", F.lit("2025-01-15").cast("date"))
    .withColumn(
        "amount_vnd",
        ((F.col("event_id") % 1000 + 1) * 1000).cast("long")
    )
    .select("event_id", "event_date", "customer_id", "amount_vnd")
)

customers = (
    spark.range(M + 1)
    .withColumnRenamed("id", "customer_id")
    .withColumn(
        "segment",
        F.when(F.col("customer_id") == 0, F.lit("guest"))
        .when(F.col("customer_id") % 3 == 0, F.lit("business"))
        .otherwise(F.lit("retail"))
    )
)

print("Spark:", spark.version)
events.printSchema()
customers.printSchema()
```

Không dùng danh sách Python chứa toàn bộ sự kiện rồi đưa lên driver. `spark.range` cho phép sinh các dòng bằng tác vụ phân tán. Trong dữ liệu thật, thay phần sinh dữ liệu bằng đọc Parquet hoặc bảng lakehouse theo snapshot và ngày xử lý xác định.

### 4.2. Kiểm tra hợp đồng đầu vào

```python
assert customers.filter(F.col("customer_id").isNull()).count() == 0
assert (
    customers.groupBy("customer_id").count()
    .filter(F.col("count") != 1).limit(1).count()
) == 0

source_stats = events.agg(
    F.count("*").alias("rows"),
    F.countDistinct("event_id").alias("unique_events"),
    F.sum("amount_vnd").alias("amount_vnd"),
    F.sum(
        F.when(F.col("customer_id").isNull(), 1).otherwise(0)
    ).alias("null_keys")
).first()

expected_total = (N // 1000) * 500_500_000
assert source_stats["rows"] == N
assert source_stats["unique_events"] == N
assert source_stats["amount_vnd"] == expected_total
assert source_stats["null_keys"] == N * 5 // 100

events.groupBy("customer_id").count().orderBy(
    F.desc("count")
).show(10, truncate=False)
```

Với mặc định `N = 200000`, đối chiếu các giá trị sau:

- 120.000 sự kiện có khóa `0`, tương ứng 60%.
- 10.000 sự kiện có khóa `NULL`, tương ứng 5%.
- 4.000 sự kiện có khóa `10099`, tương ứng 2%, không có trong bảng khách hàng.
- 66.000 sự kiện còn lại có khóa hợp lệ từ 1 đến 10.000.
- Tổng giá trị giao dịch là 100.100.000.000 đồng.
- Left join phải giữ 200.000 sự kiện; 14.000 sự kiện thuộc `unmapped`.

Phép `groupBy` dùng để lập hồ sơ dữ liệu cũng có chi phí. Trên dữ liệu lớn, có thể lấy mẫu để tìm ứng viên khóa nóng rồi đếm chính xác các khóa được chọn. Mẫu không thay thế được kiểm tra tính duy nhất hay đối soát tài chính.

## 5. Xây dựng baseline đúng nghiệp vụ

### 5.1. Chuẩn hóa đầu ra và tạo bảng Gold

```python
OUTPUT_COLUMNS = [
    "event_id", "event_date", "customer_id",
    "amount_vnd", "segment", "is_matched"
]

def finalize(joined):
    return joined.select(
        "event_id",
        "event_date",
        "customer_id",
        "amount_vnd",
        F.coalesce(F.col("segment"), F.lit("unmapped")).alias("segment"),
        F.col("segment").isNotNull().alias("is_matched")
    )

def build_plain(strategy="merge"):
    left = events
    right = customers
    if strategy == "merge":
        left = left.hint("merge")
        right = right.hint("merge")
    elif strategy == "broadcast":
        right = F.broadcast(right)
    else:
        raise ValueError("Unknown strategy")
    return finalize(left.join(right, on="customer_id", how="left"))

def gold(enriched):
    return enriched.groupBy("event_date", "segment").agg(
        F.count("*").alias("event_count"),
        F.sum("amount_vnd").alias("amount_vnd"),
        F.sum(
            F.when(~F.col("is_matched"), 1).otherwise(0)
        ).alias("unmatched_events")
    )
```

Trước baseline, tắt AQE và tự động broadcast để không vô tình đo một chiến lược khác:

```python
spark.conf.set("spark.sql.adaptive.enabled", "false")
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
spark.conf.set("spark.sql.adaptive.autoBroadcastJoinThreshold", "-1")

baseline = build_plain("merge")
baseline.explain("formatted")
baseline_gold = gold(baseline)
baseline_gold.orderBy("event_date", "segment").show(truncate=False)
```

Tìm `Exchange`, khóa phân phối và `SortMergeJoin` trong kế hoạch. Không suy ra chiến lược chỉ từ tên biến `baseline`. Join hint là gợi ý có giới hạn theo loại join; xem [tài liệu chiến lược join của Spark 3.5.4](https://archive.apache.org/dist/spark/docs/3.5.4/sql-performance-tuning.html#join-strategy-hints-for-sql-queries).

### 5.2. Đọc dấu hiệu skew trong thực thi

Mở Spark UI của phiên đang chạy và đi từ SQL execution đến stage thực hiện join. So sánh:

- Median, p95 và maximum thời gian task trong cùng một stage.
- Shuffle read, số dòng xử lý, spill ra đĩa và thời gian GC.
- Số task đã xong khi các task cuối vẫn chạy.
- Task chậm thuộc executor nào, có retry hoặc lỗi phần cứng hay không.

Spark UI và event log giúp lưu bằng chứng thực thi. Nếu cần xem lại sau khi phiên kết thúc, cấu hình event log trước khi tạo SparkContext và dùng nơi lưu phù hợp với môi trường. Không đặt địa chỉ lưu nhạy cảm vào báo cáo công khai. Tham khảo [Monitoring and Instrumentation](https://archive.apache.org/dist/spark/docs/3.5.4/monitoring.html).

Có thể dùng tỷ số chẩn đoán:

```text
tail_ratio = thời gian task lớn nhất / median thời gian task
read_ratio = shuffle read lớn nhất / median shuffle read
```

Chỉ tính khi median lớn hơn 0. Các tỷ số lớn là tín hiệu để điều tra, không phải ngưỡng kết luận chung cho mọi workload. Không trộn task của nhiều stage hoặc lấy thời gian task để thay cho thời gian toàn bộ job.

## 6. Phương án A: broadcast bảng nhỏ

```python
broadcast_result = build_plain("broadcast")
broadcast_result.explain("formatted")
```

Với equi-join này, tìm `BroadcastHashJoin` và `BroadcastExchange`. Kỳ vọng phía sự kiện không cần hash-shuffle theo `customer_id` cho chính phép join đó. Bảng Gold phía sau vẫn có thể cần shuffle để tổng hợp.

Chỉ dùng broadcast khi bản dựng bảng nhỏ vừa ngân sách bộ nhớ của driver và từng executor, kể cả số truy vấn chạy đồng thời. Kích thước Parquet đã nén không phải kích thước cấu trúc hash trong bộ nhớ. Việc ép broadcast có thể gây lỗi thay vì tăng tốc.

Trong bài, bảng khách hàng chỉ có 10.001 dòng và hai cột, nên đây là lựa chọn tự nhiên để thử. Trước dữ liệu thật, chiếu đúng cột cần dùng, lọc snapshot thích hợp và đo kích thước thực tế. Đừng nâng ngưỡng broadcast cho toàn hệ thống chỉ vì một job.

## 7. Phương án B: dùng AQE và xác minh kế hoạch cuối

AQE dùng số liệu lúc chạy để điều chỉnh kế hoạch. Với skew join được hỗ trợ, Spark có thể chia phần shuffle quá lớn và sao chép phần đối ứng khi cần. Điều kiện nhận diện gồm cả ngưỡng dung lượng tuyệt đối và hệ số so với median, không chỉ tỷ lệ số dòng của khóa nóng. Tham khảo [Optimizing Skew Join](https://archive.apache.org/dist/spark/docs/3.5.4/sql-performance-tuning.html#optimizing-skew-join).

Ví dụ cấu hình thí nghiệm:

```python
spark.conf.set("spark.sql.adaptive.enabled", "true")
spark.conf.set("spark.sql.adaptive.skewJoin.enabled", "true")

# Tắt gộp partition để thí nghiệm tập trung hơn vào xử lý skew.
spark.conf.set("spark.sql.adaptive.coalescePartitions.enabled", "false")
spark.conf.set("spark.sql.adaptive.advisoryPartitionSizeInBytes", "4MB")
spark.conf.set("spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes", "8MB")
spark.conf.set("spark.sql.adaptive.skewJoin.skewedPartitionFactor", "3")

# Giữ tắt auto broadcast để không lẫn với phương án A.
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
spark.conf.set("spark.sql.adaptive.autoBroadcastJoinThreshold", "-1")

aqe_query = gold(build_plain("merge"))
aqe_rows = aqe_query.orderBy("event_date", "segment").collect()
```

Các giá trị 4 MB, 8 MB và hệ số 3 là lựa chọn thí nghiệm, không phải mặc định hoặc khuyến nghị production. Ở 200.000 dòng, dữ liệu shuffle có thể quá nhỏ để kích hoạt chia skew, nhất là khi được nén. Không thấy chia partition ở quy mô này không chứng minh AQE vô dụng.

Xem execution đã hoàn tất trong Spark UI để phân biệt kế hoạch ban đầu với kế hoạch thích ứng cuối cùng. Nếu muốn dùng `explain` để đối chiếu kế hoạch cuối, giữ đúng đối tượng query vừa thực hiện action; thêm `orderBy` tạo một query khác. Khi benchmark ở phần sau, action chạy trực tiếp trên query được giải thích.

## 8. Phương án C: salting có chọn lọc

### 8.1. Nguyên lý và tính đúng đắn

Ta thêm khóa phụ `_salt`:

- Mỗi sự kiện của khóa nóng nhận đúng một salt từ 0 đến `S - 1`.
- Dòng khách hàng của khóa nóng được nhân thành `S` bản, mỗi salt một bản.
- Khóa không nóng giữ salt bằng 0 ở cả hai phía.
- Join bằng cặp `(customer_id, _salt)`, sau đó bỏ salt khỏi đầu ra.

Một sự kiện nóng chỉ khớp đúng bản khách hàng có cùng salt. Vì bảng khách hàng duy nhất theo khóa, số dòng sau left join vẫn bằng số sự kiện.

Không lấy hash của riêng `customer_id` để tạo salt: mọi dòng của khóa nóng sẽ có cùng salt và skew vẫn còn. Không gán salt ngẫu nhiên độc lập cho hai phía: các cặp hợp lệ có thể không gặp nhau.

### 8.2. Cài đặt cho khóa nóng 0

```python
def salted_inputs(salts=S):
    assert salts > 0

    left = events.withColumn(
        "_salt",
        F.when(
            F.col("customer_id") == 0,
            F.pmod(F.xxhash64("event_id"), F.lit(salts))
        ).otherwise(F.lit(0)).cast("int")
    )

    salt_values = spark.range(salts).select(
        F.col("id").cast("int").alias("_salt")
    )

    # Chỉ nhân dòng thuộc khóa nóng.
    right_hot = (
        customers.filter(F.col("customer_id") == 0)
        .crossJoin(salt_values)
    )
    right_cold = (
        customers.filter(F.col("customer_id") != 0)
        .withColumn("_salt", F.lit(0).cast("int"))
    )
    right = right_hot.unionByName(right_cold)
    return left, right

def build_salted():
    left, right = salted_inputs()
    joined = left.hint("merge").join(
        right.hint("merge"),
        on=["customer_id", "_salt"],
        how="left"
    )
    return finalize(joined)

spark.conf.set("spark.sql.adaptive.enabled", "false")

salted_result = build_salted()
salted_result.explain("formatted")

left_salted, right_salted = salted_inputs()
left_salted.filter(F.col("customer_id") == 0).groupBy(
    "_salt"
).count().orderBy("_salt").show(S, truncate=False)

assert right_salted.count() == (M + 1) + (S - 1)
```

Với `S = 16`, bảng khách hàng tăng từ 10.001 lên 10.016 dòng. Khóa nóng không nhất thiết phủ 16 partition vật lý khác nhau vì các cặp khóa có thể băm trùng partition. Kiểm tra phân bố salt chỉ xác nhận phân chia logic; số liệu stage mới cho biết tác động thực thi.

Các dòng có khóa `NULL` vẫn không khớp bảng khách hàng theo phép bằng thông thường. Left join giữ chúng lại dưới phân khúc `unmapped`. Không cần biến `NULL` thành một khóa hợp lệ để salting hoạt động.

### 8.3. Chọn số salt

Ước lượng ban đầu:

```text
S ban đầu = ceil(dung lượng phần khóa nóng / dung lượng mục tiêu mỗi phần)
```

Sau đó thử một tập nhỏ như 4, 8, 16, giữ nguyên tài nguyên và số shuffle partition để so sánh. Tăng salt làm tăng số dòng sao chép ở phía còn lại và có thể tăng overhead. Nhiều salt hơn số partition hữu ích không bảo đảm thêm song song.

Nếu có nhiều khóa nóng, có thể quản lý một bảng `hot_keys(customer_id, salt_count)` theo từng snapshot. Cách tạo salt phải ổn định và dùng một định danh sự kiện đủ phân tán. Không nhân toàn bộ bảng chiều khi chỉ vài khóa nóng.

Ví dụ này chỉ áp dụng trực tiếp cho left join với bảng chiều có khóa duy nhất. Không dùng nguyên mẫu cho full outer join: các bản sao phía phải không khớp có thể làm thay đổi số dòng cần giữ lại. Với SCD hoặc quan hệ nhiều-nhiều, phải thiết kế và kiểm tra ngữ nghĩa riêng.

## 9. Chứng minh kết quả không thay đổi

### 9.1. Đối soát số dòng, định danh và tiền

```python
def assert_contract(enriched):
    stat = enriched.agg(
        F.count("*").alias("rows"),
        F.countDistinct("event_id").alias("unique_events"),
        F.sum("amount_vnd").alias("amount_vnd"),
        F.sum(
            F.when(~F.col("is_matched"), 1).otherwise(0)
        ).alias("unmatched")
    ).first()

    assert stat["rows"] == N
    assert stat["unique_events"] == N
    assert stat["amount_vnd"] == expected_total
    assert stat["unmatched"] == N * 7 // 100
    assert enriched.filter(F.col("segment").isNull()).limit(1).count() == 0

assert_contract(build_plain("merge"))
assert_contract(build_plain("broadcast"))
assert_contract(build_salted())
```

Tổng số dòng và tổng tiền cùng đúng vẫn chưa đủ chứng minh mọi dòng đúng. Hai lỗi có thể bù nhau. Với bộ dữ liệu smoke test này, kiểm tra thêm hiệu đa tập hai chiều:

```python
def assert_same_rows(expected, actual):
    left = expected.select(*OUTPUT_COLUMNS)
    right = actual.select(*OUTPUT_COLUMNS)
    assert left.schema == right.schema
    assert left.exceptAll(right).limit(1).count() == 0
    assert right.exceptAll(left).limit(1).count() == 0

assert_same_rows(build_plain("merge"), build_plain("broadcast"))
assert_same_rows(build_plain("merge"), build_salted())
```

`exceptAll` giữ ý nghĩa số lần xuất hiện và đối chiếu cột theo vị trí, nên cần chọn cùng thứ tự cột. Xem [API DataFrame.exceptAll](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.exceptAll.html).

Đối chiếu đầy đủ có thể tạo thêm shuffle lớn. Không đưa chi phí này vào thời gian join cần benchmark. Khi tăng quy mô, vẫn kiểm tra hợp đồng trên toàn bộ đầu ra; dùng đối chiếu dòng đầy đủ trên bộ nhỏ và các phân vùng được chọn, bổ sung đối soát theo ngày, phân khúc và trạng thái ánh xạ. Checksum đơn lẻ không phải bằng chứng tuyệt đối về tính bằng nhau.

### 9.2. Bộ ca biên bắt buộc

Ngoài dữ liệu chính, thiết kế một fixture nhỏ có các trường hợp:

| Trường hợp | Kỳ vọng |
|---|---|
| Khóa nóng có nhiều sự kiện | Mỗi sự kiện xuất hiện một lần |
| Khóa bình thường có khách hàng | Phân khúc đúng |
| `customer_id = NULL` | Giữ sự kiện, `unmapped` |
| Khóa không tồn tại | Giữ sự kiện, `unmapped` |
| Bảng khách hàng có khóa trùng | Chặn trước join, không tự loại trùng tùy tiện |
| Không có khóa nóng | Salting không được đổi kết quả |
| `S = 1` | Tương đương join thường về nội dung |
| Sự kiện trùng `event_id` | Kiểm tra chất lượng đầu vào phải phát hiện |

Nếu dữ liệu thật cho phép hoàn tiền âm hoặc nhiều đơn vị tiền, sửa hợp đồng và quy tắc tổng hợp tương ứng. Đừng áp dụng ngầm giả định số tiền dương của bộ mô phỏng sang toàn bộ nghiệp vụ.

## 10. Đo công bằng thay vì chỉ đo một action nhẹ

Spark thực thi lười: tạo DataFrame hoặc in kế hoạch không thực hiện toàn bộ luồng. Dùng cùng một kết quả cuối cho mọi phương án. Trong bài, kết quả Gold chỉ có vài dòng, nên có thể thu nó về driver an toàn.

```python
def run_case(label, builder, adaptive):
    spark.conf.set("spark.sql.adaptive.enabled", str(adaptive).lower())
    spark.conf.set("spark.sql.adaptive.skewJoin.enabled", "true")
    spark.conf.set("spark.sql.adaptive.coalescePartitions.enabled", "false")
    spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
    spark.conf.set("spark.sql.adaptive.autoBroadcastJoinThreshold", "-1")

    query = gold(builder())
    start = perf_counter()
    rows = query.collect()  # Chỉ kết quả Gold nhỏ, không collect sự kiện.
    seconds = perf_counter() - start

    # Query này chính là query vừa chạy, không thêm orderBy trước action.
    query.explain("formatted")
    normalized = sorted(
        [
            (
                str(r["event_date"]), r["segment"],
                r["event_count"], r["amount_vnd"],
                r["unmatched_events"]
            )
            for r in rows
        ]
    )
    print(label, round(seconds, 3), normalized)
    return normalized, seconds

baseline_rows, baseline_s = run_case(
    "baseline", lambda: build_plain("merge"), False
)
broadcast_rows, broadcast_s = run_case(
    "broadcast", lambda: build_plain("broadcast"), False
)
adaptive_rows, adaptive_s = run_case(
    "aqe", lambda: build_plain("merge"), True
)
salted_rows, salted_s = run_case(
    "salted", build_salted, False
)

assert baseline_rows == broadcast_rows == adaptive_rows == salted_rows
```

Kiểm tra AQE bằng `assert_contract` và `assert_same_rows` khi cấu hình AQE đang bật nếu muốn kiểm chứng cả nội dung dòng của nhánh đó. Việc bằng nhau của các dòng Gold trong benchmark chỉ là một lớp đối soát.

Quy trình đo cần nhất quán:

1. Chạy smoke test trước, chưa kết luận hiệu năng.
2. Tăng dữ liệu từng bước trong giới hạn tài nguyên được cấp.
3. Dùng cùng snapshot, phép chiếu cột, tài nguyên và logic đầu ra.
4. Tách lượt khởi động khỏi các lượt đo ổn định; chạy ít nhất ba lượt.
5. Luân phiên thứ tự phương án để hạn chế lợi thế bộ nhớ đệm và JVM đã nóng.
6. Ghi rõ có cache hay không. Nếu cache, tính và báo riêng chi phí tạo cache.
7. Báo median, phạm vi dao động và số lần chạy, không chỉ chọn lượt tốt nhất.

Thời gian trong hàm bao gồm thực thi join và tổng hợp Gold, không phải riêng thời gian join. Nếu benchmark luồng ghi Silver hoặc Gold ra Parquet, phải đo cùng thao tác ghi và cùng kiểu đầu ra ở mọi phương án. Đừng đo `count()` ở một phương án rồi so với ghi toàn bộ cột ở phương án khác.

Mẫu bảng kết quả do người học điền:

| Phương án | N | Lượt đo | Median giây | Max/median task join | Shuffle read | Spill | Kiểm tra đúng |
|---|---:|---:|---:|---:|---:|---:|---|
| Baseline | | | | | | | |
| Broadcast | | | | | | | |
| AQE | | | | | | | |
| Salting, S = 16 | | | | | | | |

Không điền con số suy đoán. Nếu máy cục bộ không tạo được độ lệch thời gian rõ ràng, ghi nhận hạn chế đó và chứng minh được phân bố khóa, kế hoạch và tính đúng đắn.

## 11. Đưa giải pháp vào pipeline dữ liệu

Sơ đồ trách nhiệm đề xuất:

```text
Snapshot sự kiện + snapshot khách hàng
                  |
       Kiểm tra schema, khóa và ngày
                  |
       Spark làm giàu có cấu hình theo run
                  |
      Đối soát số dòng, tiền, unmapped
                  |
       Ghi đầu ra staging theo run_id
                  |
       Kiểm tra đầu ra và công bố snapshot
                  |
        Bảng Gold / mô hình dbt
                  |
         Theo dõi SLA và phân bố khóa
```

### 11.1. Điều phối và chạy lại

- Tham số hóa `processing_date`, snapshot đầu vào, chiến lược join, số salt và số partition.
- Mỗi lần chạy có `run_id`, phiên bản mã và tập cấu hình cụ thể.
- Ghi vào vùng staging riêng của lần chạy; chỉ công bố khi kiểm tra hoàn tất.
- Chạy lại cùng ngày phải có chính sách thay thế phân vùng hoặc giao dịch của bảng lakehouse, không append mù gây nhân đôi.
- Nếu có tác vụ dbt phía sau, chỉ kích hoạt khi snapshot đầu ra đã được công bố và kiểm tra thành công.

Không giả định ghi Parquet theo thư mục tự có tính giao dịch như một table format. Cơ chế commit, thay thế phân vùng và rollback phải phù hợp hệ thống lưu trữ thực tế.

### 11.2. Chất lượng và truy vết

Lưu trong báo cáo vận hành:

| Nhóm | Dữ liệu cần ghi |
|---|---|
| Đầu vào | Snapshot, ngày, số dòng, schema, tỷ lệ khóa thiếu |
| Ngữ nghĩa | Kiểu join, quy tắc `unmapped`, hợp đồng khóa bảng chiều |
| Thực thi | Spark version, tài nguyên, cấu hình AQE, salt, partition |
| Đầu ra | Số dòng, tổng tiền, số sự kiện chưa ánh xạ |
| Bằng chứng | SQL execution, event log, thời gian và lỗi |
| Nguồn gốc | Đầu ra được tạo từ snapshot nào và phiên bản mã nào |

Có thể dùng dbt để kiểm tra hoặc xây dựng mô hình tiêu thụ Gold nếu nền tảng hỗ trợ. Trong bài này, kiểm tra Spark trước công bố vẫn cần thiết; không đợi tới tầng dashboard mới phát hiện join nhân bản.

### 11.3. Cảnh báo và điều kiện xem xét lại

Không cố định ngưỡng `unmapped = 7%` cho production: đó là dữ kiện cố ý của bộ mô phỏng. Trong thực tế, xác lập ngưỡng theo hợp đồng và hành vi lịch sử.

Những thay đổi đáng cảnh báo gồm:

- Bảng khách hàng mất tính duy nhất hoặc tăng vượt ngân sách broadcast.
- Tỷ trọng khóa nóng tăng mạnh hoặc xuất hiện khóa nóng mới.
- Thời gian task cuối, spill hoặc thời gian toàn job tăng bất thường.
- Số dòng sau left join lệch so với sự kiện đầu vào.
- Tổng tiền hoặc tỷ lệ chưa ánh xạ vượt ngưỡng đã phê duyệt.

Lưu cả nguyên nhân lựa chọn chiến lược, không chỉ tên chiến lược. Ví dụ: “Broadcast được chọn vì bảng chiều nhỏ sau phép chiếu, đầu ra đối soát đúng và tải đồng thời vẫn trong ngân sách bộ nhớ”.

## 12. Tự đối chiếu và tiêu chí hoàn thành

### 12.1. Câu hỏi thiết kế

1. Vì sao `repartition(1000, "customer_id")` không tự chia riêng khóa `0`?
2. Vì sao không đổi toàn bộ khóa `NULL` thành `0`?
3. Nếu bảng khách hàng có hai dòng cùng khóa, salting có làm kết quả trở lại một dòng không?
4. Vì sao một bảng nhỏ khi nén trên đĩa vẫn có thể không an toàn để broadcast?
5. Vì sao bật AQE mà không thấy chia skew ở bộ 200.000 dòng?
6. Tại sao hash của `event_id` hữu ích hơn hash của `customer_id` khi tạo salt cho khóa nóng?
7. Một phương án giảm thời gian nhưng tăng đáng kể dữ liệu sao chép có luôn nên chọn không?

### 12.2. Gợi ý kiểm chứng

- Hash partitioning theo cùng khóa vẫn đưa các dòng cùng khóa về cùng nhóm; cần thay chiến lược hoặc thêm chiều phân chia hợp lệ.
- Khóa thiếu và khách vãng lai là hai trạng thái nghiệp vụ khác nhau.
- Khóa trùng phía chiều tạo thêm cặp khớp; phải xử lý hợp đồng hoặc thiết kế lại phép nối.
- Cần đánh giá cấu trúc trong bộ nhớ và tổng tải đồng thời.
- AQE có điều kiện theo byte và kế hoạch; tỷ lệ dòng nóng không đủ.
- Định danh thay đổi giữa các sự kiện giúp phân tán salt.
- Quyết định phải xét SLA, bộ nhớ, dữ liệu sao chép, chi phí và độ phức tạp vận hành.

### 12.3. Checklist bàn giao

- [ ] Hợp đồng dữ liệu nêu rõ grain, đơn vị tiền, khóa thiếu và kiểu join.
- [ ] Baseline được xác nhận bằng physical plan.
- [ ] Khóa nóng được đếm, stage chậm được đối chiếu bằng số liệu.
- [ ] Broadcast, AQE và salting đều được so sánh có điều kiện áp dụng.
- [ ] Không collect toàn bộ sự kiện về driver.
- [ ] Đối soát số dòng, định danh, tổng tiền và `unmapped` đều đạt.
- [ ] Đối chiếu dòng và ca biên phát hiện được mất hoặc nhân bản dữ liệu.
- [ ] Bảng benchmark phân biệt số đo thật với kết quả kỳ vọng.
- [ ] Đầu ra có phương án chạy lại, công bố và rollback phù hợp.
- [ ] Quyết định cuối có lý do và điều kiện đánh giá lại.

Kết quả của dự án không chỉ là một join nhanh hơn. Đó là một bước xử lý dữ liệu có thể giải thích, đo lường, chạy lại và kiểm tra được khi quy mô hoặc phân bố khóa thay đổi.
