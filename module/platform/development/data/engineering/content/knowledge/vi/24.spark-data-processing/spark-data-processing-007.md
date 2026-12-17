# Đọc ghi partition và kiểm soát chế độ append hoặc overwrite

Ghi dữ liệu Spark vào một thư mục phân vùng không chỉ là chọn định dạng và đường dẫn. Người vận hành cần biết đang thêm bản ghi, thay toàn bộ tập hay thay một số partition; tập dữ liệu đầu vào là delta hay snapshot đầy đủ; và những partition nào phải giữ nguyên.

Bài học dùng Parquet theo đường dẫn để làm rõ cơ chế cơ bản trước khi chuyển sang bảng có catalog hoặc định dạng lakehouse. Ví dụ phục vụ các luồng dữ liệu theo lô trong kho dữ liệu/lakehouse và quy trình DataOps có đối soát trước–sau.

Các lệnh và số liệu là hướng dẫn cùng kỳ vọng, chưa được khẳng định đã chạy. Những phép overwrite trong lab chỉ tác động các thư mục mới do chính lab tạo. Không thay đường dẫn mẫu bằng vị trí dữ liệu đang được phục vụ.

Sau bài học, người học có thể:

- Phân biệt partition lưu trữ, partition thực thi và số tệp đầu ra.
- Đọc dữ liệu phân vùng đúng gốc, dùng basePath và kiểm tra partition pruning.
- Giải thích append, static overwrite và dynamic overwrite trong phạm vi writer được chọn.
- Chặn việc ghi nhầm partition, dùng delta để thay snapshot hoặc bỏ sót partition cần xóa.
- Thiết kế lượt ghi có nguồn đầu vào ổn định, phạm vi rõ và kết quả đọc lại có bằng chứng.

## 1. Ba nghĩa của partition cần tách biệt

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Partition lưu trữ | Chia dữ liệu thành vùng theo giá trị cột trên filesystem/catalog | business_date=2026-11-02 |
| Partition thực thi | Chia công việc cho task Spark | DataFrame có 8 partition thực thi |
| Tệp dữ liệu | Kết quả vật lý do các task ghi | part-...snappy.parquet |

`DataFrameWriter.partitionBy("business_date")` bố trí đầu ra theo cột trên filesystem, theo cách tương tự thư mục partition của Hive. Nó không hứa mỗi ngày có đúng một tệp hoặc một task. [API partitionBy](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameWriter.partitionBy.html).

```text
dataset_root/
├── business_date=2026-11-01/
│   ├── part-....parquet
│   └── part-....parquet
├── business_date=2026-11-02/
│   └── part-....parquet
└── business_date=2026-11-03/
    └── part-....parquet
```

Một task có thể viết nhiều tệp nếu nó gặp nhiều giá trị partition hoặc đạt giới hạn kích thước/số hàng theo cơ chế writer. Một partition lưu trữ cũng có thể nhận tệp từ nhiều task hoặc nhiều lần append.

`repartition` thay cách phân phối tính toán. `partitionBy` của writer quy định bố trí lưu trữ. Hai bước liên quan đến hiệu năng nhưng không thay thế nhau.

## 2. Append, overwrite, ignore và errorifexists

| Save mode | Ý nghĩa cơ bản khi đích đã có dữ liệu | Không tự bảo đảm |
|---|---|---|
| append | Thêm nội dung mới vào đích | Khử trùng, upsert, chống replay |
| overwrite | Thay nội dung theo phạm vi writer/partition mode | Tự hiểu phạm vi nghiệp vụ hoặc transaction toàn cục |
| ignore | Bỏ qua lượt ghi khi đích đã tồn tại theo cơ chế writer | Dữ liệu mới đã được áp dụng |
| errorifexists | Báo lỗi thay vì ghi vào đích đã có | Khóa phân tán chống mọi writer đồng thời |

Với generic file save modes, tài liệu Spark lưu ý không có locking/atomicity chung chỉ nhờ chọn mode, và overwrite có thể xóa dữ liệu cũ trước khi ghi mới. [Save modes](https://spark.apache.org/docs/3.5.10/sql-data-sources-load-save-functions.html#save-modes).

Không đồng nhất “lệnh không báo lỗi” với “sản phẩm đã được cập nhật”. Ignore có thể không ghi gì; append có thể ghi trùng; overwrite có thể thay quá rộng.

Cần xác định bốn yếu tố trước khi dự đoán hành vi:

```text
API writer + format/provider + đường dẫn/table đích + chế độ/phạm vi ghi
```

Bài chính dùng DataFrameWriter V1, Parquet, đường dẫn local và cột partition business_date. Không suy mọi lệnh với chữ overwrite ở một connector/table khác có cùng cách xử lý.

## 3. Delta hàng và snapshot partition là hai loại đầu vào khác nhau

| Loại đầu vào | Nội dung | Phép ghi thường cần |
|---|---|---|
| Batch thêm mới | Những hàng mới chưa từng áp dụng | Append với cơ chế chống replay phù hợp |
| Delta cập nhật | Một số hàng thay đổi theo khóa | Merge/upsert hoặc dựng lại snapshot partition |
| Snapshot partition | Toàn bộ trạng thái đúng của partition trong phạm vi | Thay partition đó |
| Snapshot toàn bộ | Toàn bộ trạng thái đúng của dataset | Thay toàn tập theo quy trình công bố phù hợp |

Dynamic overwrite có thể thay toàn bộ partition chạm tới. Nó không merge hàng cũ và hàng mới theo record_id.

Ví dụ ngày 2 cũ có R201 và R202. Nếu chỉ gửi R201 đã sửa bằng dynamic overwrite, R202 có thể bị mất dù nó chưa bị hủy theo nghiệp vụ. Muốn thay partition ngày 2, đầu vào phải là trạng thái đầy đủ của ngày 2 hoặc được dựng đầy đủ từ nguồn có kiểm soát.

Ngược lại, append một snapshot đầy đủ của ngày 2 sẽ giữ cả bản cũ lẫn mới. Cùng một batch có thể đúng về nội dung nhưng sai về phép áp dụng.

## 4. Phạm vi lab và thư mục được phép ghi

Môi trường tham chiếu:

- Spark/PySpark 3.5.10, Python 3.10, JDK 17, SparkSession đã hoạt động.
- Local mode trên một máy hoặc VM riêng, không dùng Spark Connect cho helper filesystem local.
- Parquet V1 theo đường dẫn; không dùng catalog hoặc transaction log.
- Không có writer/reader khác dùng thư mục lab.
- Chạy các đoạn Python tuần tự trong cùng phiên.

Không có dữ liệu sản xuất trong lab. Mỗi ca có một bản nền riêng được tạo từ DataFrame trong bộ nhớ, nên ca overwrite rộng không làm ảnh hưởng ca đọc/append khác.

```python
from pathlib import Path
from datetime import date
from decimal import Decimal

from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, DateType, DecimalType
)

if spark.version != "3.5.10":
    raise RuntimeError("Lab tham chieu Spark 3.5.10")

spark.conf.set("spark.sql.session.timeZone", "UTC")
spark.conf.set("spark.sql.ansi.enabled", "true")
spark.conf.set("spark.sql.shuffle.partitions", "2")
spark.conf.set("spark.sql.sources.useV1SourceList", "parquet")
spark.conf.set("spark.sql.sources.partitionColumnTypeInference.enabled", "true")

ROOT = (Path.cwd() / "work" / "partition-write-lab" / "run-001").resolve()
if ROOT.exists():
    raise RuntimeError("run-001 da ton tai; chon run moi, khong ghi de")
ROOT.mkdir(parents=True, exist_ok=False)

CASE_NAMES = {
    "baseline",
    "append_demo",
    "static_demo",
    "dynamic_demo",
    "partial_demo",
    "empty_demo",
    "staging_r2",
}

def case_path(name):
    if name not in CASE_NAMES:
        raise ValueError("Ten ca nam ngoai danh sach")
    target = (ROOT / name).resolve()
    if target.parent != ROOT:
        raise ValueError("Duong dan nam ngoai goc lab")
    return target

def uri(name):
    return case_path(name).as_uri()

print("LAB_ROOT:", str(ROOT))
```

Nếu chạy lại toàn bài, chọn run-002 hoặc tên run mới trước khi tạo ROOT. Không thêm lệnh xóa đệ quy để vượt điều kiện tồn tại.

Path.as_uri tạo URI file tuyệt đối phù hợp filesystem local. Với cluster nhiều máy, file URI không tự là lưu trữ dùng chung; cần storage/connector đã được cấu hình và một phương án kiểm soát đường dẫn tương đương.

Helper kiểm tra phạm vi chỉ dành cho lab local; nó không thay cơ chế authorization, policy, catalog và kiểm soát writer của một nền tảng production.

## 5. Dữ liệu tự tạo và kỳ vọng độc lập

Bản nền có sáu bản ghi, grain một hàng mỗi record_id:

| record_id | business_date | amount |
|---|---|---:|
| R101 | 2026-11-01 | 100.00 |
| R102 | 2026-11-01 | 50.00 |
| R201 | 2026-11-02 | 80.00 |
| R202 | 2026-11-02 | 20.00 |
| R301 | 2026-11-03 | 40.00 |
| R302 | 2026-11-03 | 60.00 |

Batch thêm ngày 4: R401 = 70.00, R402 = 30.00.

Snapshot thay ngày 2: R201 được sửa thành 90.00, R202 được loại khỏi trạng thái mới, R203 được thêm với 30.00. Snapshot này là toàn bộ ngày 2 theo giả định bài.

```python
D = Decimal

schema = StructType([
    StructField("record_id", StringType(), False),
    StructField("business_date", DateType(), False),
    StructField("amount", DecimalType(12, 2), False),
])

base = spark.createDataFrame([
    ("R101", date(2026, 11, 1), D("100.00")),
    ("R102", date(2026, 11, 1), D("50.00")),
    ("R201", date(2026, 11, 2), D("80.00")),
    ("R202", date(2026, 11, 2), D("20.00")),
    ("R301", date(2026, 11, 3), D("40.00")),
    ("R302", date(2026, 11, 3), D("60.00")),
], schema)

new_day = spark.createDataFrame([
    ("R401", date(2026, 11, 4), D("70.00")),
    ("R402", date(2026, 11, 4), D("30.00")),
], schema)

corrected_day = spark.createDataFrame([
    ("R201", date(2026, 11, 2), D("90.00")),
    ("R203", date(2026, 11, 2), D("30.00")),
], schema)
```

Kỳ vọng:

| Trạng thái | Số hàng | Số ngày | Tổng |
|---|---:|---:|---:|
| Bản nền | 6 | 3 | 350.00 |
| Nền + ngày 4 một lần | 8 | 4 | 450.00 |
| Nền + ngày 4 hai lần | 10 | 4 | 550.00 |
| Thay đúng toàn ngày 2 | 6 | 3 | 370.00 |
| Chỉ còn snapshot ngày 2 | 2 | 1 | 120.00 |

Ngày 1 giữ 150.00; ngày 3 giữ 100.00. Tổng ngày 2 cũ là 100.00, mới là 120.00. Chênh lệch khi thay đúng phạm vi là +20.00.

## 6. Ghi bản nền và đọc lại thư mục partition

Helper tạo từng ca từ base độc lập:

```python
def initialize_case(name):
    target = case_path(name)
    if target.exists():
        raise RuntimeError("Ca da ton tai, khong khoi tao de len")
    (
        base.write
        .mode("errorifexists")
        .partitionBy("business_date")
        .parquet(target.as_uri())
    )

def read_case(name):
    return (
        spark.read
        .option("basePath", uri(name))
        .parquet(uri(name))
    )

def daily_summary(frame):
    return (
        frame.groupBy("business_date")
        .agg(
            F.count("*").alias("rows"),
            F.countDistinct("record_id").alias("distinct_ids"),
            F.sum("amount").alias("amount_total"),
        )
        .orderBy("business_date")
    )

initialize_case("baseline")
baseline_read = read_case("baseline")
baseline_read.printSchema()
daily_summary(baseline_read).show()
```

Kỳ vọng:

| business_date | rows | distinct_ids | amount_total |
|---|---:|---:|---:|
| 2026-11-01 | 2 | 2 | 150.00 |
| 2026-11-02 | 2 | 2 | 100.00 |
| 2026-11-03 | 2 | 2 | 100.00 |

Kiểm tra các thư mục ngày trên filesystem local:

```python
print(sorted(
    entry.name
    for entry in case_path("baseline").iterdir()
    if entry.is_dir() and entry.name.startswith("business_date=")
))
```

Kỳ vọng ba thư mục ngày. Tên part file không phải một phần đáp án; không hard-code chúng vào bài đọc tiếp theo.

Spark đọc Parquet từ root có thể tái tạo cột partition từ đường dẫn. Schema đọc lại có thể đổi nullability so với schema lúc tạo để tương thích; kiểm tra kiểu dữ liệu và giá trị theo hợp đồng, không chỉ so một chuỗi schema nguyên văn. [Đọc Parquet và partition discovery](https://spark.apache.org/docs/3.5.10/sql-data-sources-parquet.html).

## 7. Đọc một partition con và vai trò của basePath

Đọc cả root là cách giữ bối cảnh partition đầy đủ. Khi chỉ truyền một thư mục con, Spark bắt đầu discovery từ vị trí đó; giá trị đã nằm trong đường dẫn được truyền có thể không được tái tạo thành cột như mong đợi.

```python
day_two_path = (
    case_path("baseline") / "business_date=2026-11-02"
).as_uri()

day_two_without_base = spark.read.parquet(day_two_path)
print(day_two_without_base.columns)

day_two_with_base = (
    spark.read
    .option("basePath", uri("baseline"))
    .parquet(day_two_path)
)

day_two_with_base.printSchema()
day_two_with_base.orderBy("record_id").show()
```

Với bố trí của lab, bản đọc có basePath phải giữ business_date và trả hai hàng R201/R202, tổng 100.00. BasePath chỉ gốc discovery, không tự mở rộng dữ liệu để đọc mọi ngày khi đường đầu vào chỉ là ngày 2.

Không tự thêm một cột business_date bằng literal mà không kiểm tra đúng đường dẫn. Nếu danh sách path vô tình gồm hai ngày, gán cùng literal sẽ làm sai dữ liệu.

Một số trường hợp cần chú ý:

- Bật/tắt partition column type inference có thể làm ngày được đọc thành DateType hoặc string. Kiểm tra kiểu trước khi lọc/so sánh.
- Đổi tên cột partition hoặc trộn hai bố trí thư mục dưới cùng root có thể gây discovery lỗi/không nhất quán.
- Đọc một part file cụ thể khác với đọc dataset root; nó có thể không cung cấp đủ ngữ cảnh partition.
- Recursive file lookup là một lựa chọn đọc có ngữ nghĩa riêng, không phải sửa lỗi partition discovery mặc định. Theo tài liệu generic options, recursive lookup tắt partition inference. [Generic file source options](https://spark.apache.org/docs/3.5.10/sql-data-sources-generic-options.html).

Giữ root của **một dataset**, không đọc ROOT của cả lab: ROOT chứa nhiều ca độc lập với dữ liệu lặp để so sánh, không phải một bảng dữ liệu chung.

## 8. Lọc partition và kiểm tra partition pruning

Đọc root rồi lọc theo cột partition:

```python
pruned = (
    read_case("baseline")
    .where(F.col("business_date") == F.lit(date(2026, 11, 2)))
)

pruned.explain("formatted")
pruned.orderBy("record_id").show()
```

Trong file scan, tìm PartitionFilters hoặc chi tiết tương ứng cho business_date. Kỳ vọng chỉ trả hai hàng ngày 2.

Phân biệt:

| Cơ chế | Giảm gì? | Ví dụ |
|---|---|---|
| Partition pruning | Vùng thư mục/partition cần xét để đọc dữ liệu | Lọc business_date |
| Data filtering/pushdown | Hàng hoặc vùng dữ liệu trong file theo khả năng format | Lọc amount |
| Projection pruning | Cột cần đọc | Chỉ chọn record_id, amount |

Một filter đúng không có nghĩa mọi file đã được tránh đọc. Kiểm tra plan và metric scan của đúng action nếu mục tiêu là đánh giá I/O.

```python
pruned.select(
    "record_id", "business_date", "amount",
    F.input_file_name().alias("source_file")
).show(truncate=False)
```

Input_file_name giúp truy vết hàng trả về nằm ở tệp nào. Nó không tự liệt kê đầy đủ mọi tệp đã được mở/đọc rồi không trả hàng.

Tương tự, DataFrame.inputFiles() phản ánh danh sách file theo relation/snapshot mà API cung cấp; không dùng một mình như bằng chứng chính xác rằng query đã scan bao nhiêu byte sau filter.

Ưu tiên filter trực tiếp trên cột partition với kiểu phù hợp. Biểu thức phức tạp, UDF hoặc chuyển kiểu không cần thiết quanh cột có thể ảnh hưởng khả năng suy ra phạm vi. Khi yêu cầu là một khoảng ngày, viết điều kiện biên rõ và kiểm tra timezone nếu cột được sinh từ timestamp.

## 9. Append một lần và replay cùng batch

Tạo ca append độc lập từ bản nền:

```python
initialize_case("append_demo")

(
    new_day.write
    .mode("append")
    .partitionBy("business_date")
    .parquet(uri("append_demo"))
)

after_append = read_case("append_demo")
daily_summary(after_append).show()

after_append.agg(
    F.count("*").alias("rows"),
    F.countDistinct("record_id").alias("distinct_ids"),
    F.sum("amount").alias("amount_total"),
).show()
```

Kỳ vọng 8 hàng, 8 record_id phân biệt, bốn ngày, tổng 450.00. Ngày 4 có hai hàng/tổng 100.00; các ngày cũ giữ nguyên.

Bây giờ **chủ động append lại cùng batch** vào chính ca append_demo để quan sát replay:

```python
(
    new_day.write
    .mode("append")
    .partitionBy("business_date")
    .parquet(uri("append_demo"))
)

after_replay = read_case("append_demo")

after_replay.agg(
    F.count("*").alias("rows"),
    F.countDistinct("record_id").alias("distinct_ids"),
    F.sum("amount").alias("amount_total"),
).show()

after_replay.groupBy("record_id").count().where(
    F.col("count") > 1
).orderBy("record_id").show()
```

Kỳ vọng 10 hàng, 8 record_id phân biệt, tổng 550.00. R401 và R402 mỗi key có hai hàng; ngày 4 có bốn hàng/tổng 200.00.

Tên file được tạo mới không phải khóa nghiệp vụ. Spark không tự đọc toàn bộ dữ liệu cũ để kiểm tra record_id trước khi append.

Dùng ignore cũng không phải cơ chế bỏ qua đúng batch: nếu dataset root đã tồn tại từ bản nền, ignore có thể bỏ cả batch ngày 4 dù nó chưa được áp dụng. Errorifexists là cổng phát hiện đích đã có cho một lượt tạo mới, không phải cơ chế merge/dedup theo record.

Trong pipeline thật, cần một phương án idempotency phù hợp: giao thức transaction của sink, batch identity được commit cùng dữ liệu, hoặc công bố các snapshot theo phiên bản. Một file đánh dấu “đã chạy” ghi rời dữ liệu vẫn có cửa sổ lỗi giữa hai lần ghi.

Phân biệt retry task trong một lượt ghi với chạy lại toàn job append. Committer có thể xử lý output của attempt theo cơ chế riêng; điều đó không tự nhận biết một application mới đang append lại cùng các record nghiệp vụ.

## 10. Static overwrite theo root: đầu vào một ngày không tự giới hạn ngày bị thay

Tạo ca riêng, không dùng baseline/append_demo:

```python
initialize_case("static_demo")

print("WRITE_TARGET:", uri("static_demo"))
print("WRITER: Parquet V1, overwrite, partitionOverwriteMode=static")
corrected_day.select("business_date").distinct().show()

(
    corrected_day.write
    .mode("overwrite")
    .option("partitionOverwriteMode", "static")
    .partitionBy("business_date")
    .parquet(uri("static_demo"))
)
```

Đọc lại:

```python
static_after = read_case("static_demo")
daily_summary(static_after).show()

static_after.agg(
    F.count("*").alias("rows"),
    F.sum("amount").alias("amount_total"),
).show()
```

Với writer/path của lab, kỳ vọng chỉ còn ngày 2026-11-02, hai hàng, tổng 120.00. Ngày 1 và ngày 3 không được tự giữ chỉ vì incoming DataFrame không chứa chúng.

Nguyên nhân: lượt ghi theo root không đưa một static partition specification giới hạn ngày. Ở đường ghi V1 tham chiếu, static specification rỗng khiến phạm vi overwrite bao toàn đích. [Phạm vi ghi V1 trong Spark 3.5.10](https://raw.githubusercontent.com/apache/spark/v3.5.10/sql/core/src/main/scala/org/apache/spark/sql/execution/datasources/InsertIntoHadoopFsRelationCommand.scala).

Đừng suy rằng:

```text
DataFrame chỉ có ngày 2
⇒ overwrite chắc chỉ xóa ngày 2
```

Điều đó phụ thuộc writer và partition mode. Một filter ở DataFrame đầu vào giới hạn **hàng mới**, không tự tạo giới hạn an toàn cho mọi dữ liệu cũ.

Phần này cố tình tạo trạng thái thay quá rộng trong ca static_demo riêng để quan sát. Không dùng nó như lệnh sửa ngày 2 ở một dataset production.

Static partition trong SQL INSERT OVERWRITE có thể có phạm vi khác khi được khai báo rõ; không suy từ ca path root sang mọi câu SQL. Khi dùng table, kiểm tra loại table/provider và cú pháp partition cụ thể.

## 11. Dynamic overwrite: thay các partition có dữ liệu mới

Tạo ca dynamic độc lập:

```python
initialize_case("dynamic_demo")

expected_days = {date(2026, 11, 2)}
actual_days = {
    row["business_date"]
    for row in corrected_day.select("business_date").distinct().collect()
}

if actual_days != expected_days:
    raise RuntimeError("Incoming partition set differs from intended set")

if corrected_day.where(
    F.col("business_date").isNull()
    | F.col("record_id").isNull()
    | F.col("amount").isNull()
).limit(1).count() != 0:
    raise RuntimeError("Null trong cot bat buoc")

if corrected_day.groupBy("record_id").count().where(
    F.col("count") > 1
).limit(1).count() != 0:
    raise RuntimeError("Snapshot co record_id trung")
```

Ghi rõ mode trên lượt ghi:

```python
print("WRITE_TARGET:", uri("dynamic_demo"))
print("EXPECTED_PARTITIONS:", sorted(expected_days))

(
    corrected_day.write
    .mode("overwrite")
    .option("partitionOverwriteMode", "dynamic")
    .partitionBy("business_date")
    .parquet(uri("dynamic_demo"))
)

dynamic_after = read_case("dynamic_demo")
daily_summary(dynamic_after).show()
```

Kỳ vọng:

| business_date | rows | distinct_ids | amount_total |
|---|---:|---:|---:|
| 2026-11-01 | 2 | 2 | 150.00 |
| 2026-11-02 | 2 | 2 | 120.00 |
| 2026-11-03 | 2 | 2 | 100.00 |

Tổng sáu hàng/370.00. Ngày 2 được thay bằng R201 = 90 và R203 = 30; R202 không còn vì snapshot mới cố ý không chứa nó.

Cấu hình partitionOverwriteMode của Spark phân biệt static/dynamic; option trên writer có thể ưu tiên hơn giá trị session. Phạm vi này không áp dụng đồng nhất cho mọi table/provider. [Cấu hình partition overwrite](https://spark.apache.org/docs/3.5.10/configuration.html).

Đối chiếu chính xác toàn bộ hàng theo fixture, chỉ collect vì tập nhỏ:

```python
expected_after = {
    ("R101", date(2026, 11, 1), D("100.00")),
    ("R102", date(2026, 11, 1), D("50.00")),
    ("R201", date(2026, 11, 2), D("90.00")),
    ("R203", date(2026, 11, 2), D("30.00")),
    ("R301", date(2026, 11, 3), D("40.00")),
    ("R302", date(2026, 11, 3), D("60.00")),
}

observed_after = [
    (row["record_id"], row["business_date"], row["amount"])
    for row in dynamic_after.select(
        "record_id", "business_date", "amount"
    ).collect()
]

assert len(observed_after) == 6
assert set(observed_after) == expected_after
```

Chỉ so tổng có thể không phát hiện một hàng mất và một hàng thừa bù giá trị cho nhau. So theo key/ngày/giá trị chứng minh rõ ngày ngoài phạm vi vẫn được giữ đúng trong lab.

## 12. Dynamic overwrite không phải upsert: snapshot thiếu hàng sẽ làm mất hàng cũ

Tạo ca partial_demo riêng:

```python
initialize_case("partial_demo")

partial_delta = corrected_day.where(F.col("record_id") == "R201")

(
    partial_delta.write
    .mode("overwrite")
    .option("partitionOverwriteMode", "dynamic")
    .partitionBy("business_date")
    .parquet(uri("partial_demo"))
)

partial_after = read_case("partial_demo")
daily_summary(partial_after).show()
```

Kỳ vọng:

| business_date | rows | amount_total |
|---|---:|---:|
| 2026-11-01 | 2 | 150.00 |
| 2026-11-02 | 1 | 90.00 |
| 2026-11-03 | 2 | 100.00 |

Tổng còn 5 hàng/340.00. Ngày 2 chỉ còn R201, vì toàn partition chạm tới được thay bằng đúng nội dung incoming. Không có thao tác “giữ R202 hoặc tự thêm R203 từ nguồn khác”.

Kiểm tra danh sách ngày đúng không đủ: partial_delta vẫn chỉ có ngày 2 nên vượt được một cổng chỉ kiểm tra partition set. Cần thêm bằng chứng snapshot **đầy đủ**.

Bằng chứng có thể gồm:

- Manifest hoặc control total của nguồn cho đúng partition/snapshot.
- Watermark và điều kiện đóng batch.
- Số bản ghi, tập khóa hoặc checksum phù hợp theo khả năng nguồn.
- Trạng thái hoàn tất của tất cả tệp/partition đầu vào.
- Quy tắc xóa record được thể hiện rõ trong snapshot.

Một số lượng đúng cũng chưa chắc đủ nếu hai khóa bị thay nhầm mà số hàng không đổi. Chọn kiểm tra theo hợp đồng nguồn, không áp một chỉ tiêu đơn độc cho mọi dữ liệu.

Nếu đầu vào là delta theo record_id, cần dựng snapshot đầy đủ từ nền và delta hoặc dùng sink có upsert/merge phù hợp. Việc dựng snapshot phải xử lý sửa/xóa/chuyển partition và concurrency, không chỉ union hai tập rồi dropDuplicates tùy ý.

## 13. Partition rỗng và ý định xóa phải được biểu diễn riêng

Giả sử yêu cầu mới muốn ngày 3 không còn bản ghi. Một DataFrame rỗng không chứa giá trị business_date để dynamic writer biết ngày nào phải được xóa.

Thí nghiệm riêng:

```python
initialize_case("empty_demo")

empty_snapshot = spark.createDataFrame([], schema)

(
    empty_snapshot.write
    .mode("overwrite")
    .option("partitionOverwriteMode", "dynamic")
    .partitionBy("business_date")
    .parquet(uri("empty_demo"))
)

empty_after = read_case("empty_demo")
daily_summary(empty_after).show()
```

Với Parquet V1 local của lab, kỳ vọng dữ liệu vẫn là bản nền: sáu hàng/350.00, ngày 3 vẫn có hai hàng/100.00. Lượt ghi không có partition dữ liệu chạm tới để thay bằng rỗng; một số file đánh dấu/metadata có thể được cập nhật mà không đổi các hàng.

Phân biệt ba ý nghĩa của “không có hàng”:

| Trạng thái | Có được hiểu là xóa dữ liệu cũ không? |
|---|---|
| Nguồn chưa đến hoặc lỗi lọc | Không |
| Partition không thuộc phạm vi lần xử lý | Không |
| Snapshot hoàn tất xác nhận partition đúng là rỗng | Chỉ khi quy trình xóa/thay rỗng được định nghĩa rõ |

Nếu cần xóa sạch một partition, giữ một manifest **phạm vi dự định** độc lập với tập hàng, ví dụ `intended_partitions = {ngày 3}` cùng trạng thái snapshot hoàn tất/rỗng. Sau đó dùng thao tác xóa/thay theo phạm vi mà provider hỗ trợ trong một quy trình được kiểm soát.

Không chuyển cả root sang static overwrite với DataFrame rỗng để “xóa đúng ngày 3”. Với phạm vi root rộng, đó có thể xóa cả dataset. Cũng không dùng một hàng giả amount=0 chỉ để làm partition xuất hiện; nó thay đổi dữ liệu và grain.

Trong pipeline production, một kết quả rỗng ngoài dự kiến thường nên dừng công bố và điều tra. Một partition hợp lệ rỗng cần được phân biệt với lỗi nguồn/SQL bằng tín hiệu hoàn tất và control metadata.

## 14. Nguồn phải ổn định: staging tách khỏi đường đích

Một mẫu nguy hiểm:

```text
đọc dataset đích
→ biến đổi/lọc
→ overwrite chính dataset đó
```

DataFrame được tính lười. Việc gán biến hoặc gọi show/count trước đó không bảo đảm toàn bộ dữ liệu cần ghi đã được giữ tách khỏi các file sắp bị thay. Tùy API/kế hoạch, Spark có thể chặn overwrite nguồn đang đọc hoặc gặp lỗi do file nguồn bị thay/xóa khi task cần đọc.

Cache cũng không phải bản backup bền vững: có thể chưa materialize hết, bị mất và cần tính lại từ nguồn đã đổi.

Cách học tập rõ ràng là materialize snapshot vào một đường staging mới nằm ngoài dataset đích, đọc lại và xác minh rồi mới áp dụng:

```python
stage_target = case_path("staging_r2")
if stage_target.exists():
    raise RuntimeError("Staging da ton tai; chon ma snapshot moi")

(
    corrected_day.write
    .mode("errorifexists")
    .partitionBy("business_date")
    .parquet(stage_target.as_uri())
)

staged_corrected = (
    spark.read
    .option("basePath", stage_target.as_uri())
    .parquet(stage_target.as_uri())
)

staged_rows = {
    (row["record_id"], row["business_date"], row["amount"])
    for row in staged_corrected.select(
        "record_id", "business_date", "amount"
    ).collect()
}

assert staged_rows == {
    ("R201", date(2026, 11, 2), D("90.00")),
    ("R203", date(2026, 11, 2), D("30.00")),
}
```

Staging là sibling của dynamic_demo, không phải một thư mục con lẫn trong root mà consumer đọc như cùng dataset.

Nếu dynamic_demo đã được cập nhật đúng ở mục 11, có thể replay snapshot đã chốt vào cùng phạm vi để kiểm tra tính lặp lại về dữ liệu:

```python
(
    staged_corrected.write
    .mode("overwrite")
    .option("partitionOverwriteMode", "dynamic")
    .partitionBy("business_date")
    .parquet(uri("dynamic_demo"))
)

replayed_snapshot = read_case("dynamic_demo")
daily_summary(replayed_snapshot).show()
```

Kỳ vọng vẫn sáu hàng/370.00, ngày 2 chỉ có R201/R203. Tên file vật lý có thể thay đổi; điều đối soát là nội dung logic, không yêu cầu file name giống lần trước.

Replay này chỉ chứng minh trong điều kiện snapshot cố định, cùng phạm vi, writer phù hợp và không có tác vụ đồng thời. Nó không tạo transaction snapshot isolation cho Parquet path.

Giữ staging, revision, watermark và mã lần ghi trong báo cáo để có thể xác định dữ liệu nào đã được áp dụng. Không chỉ giữ tên thư mục “latest” mà nội dung bị thay liên tục.

## 15. Path writer, catalog table và Writer V2 không phải cùng giao diện

Bài dùng `.write.parquet(path)`. Khi đổi sang table, phải xác định provider, catalog và thao tác cụ thể.

| Giao diện | Điểm cần xác nhận |
|---|---|
| write.parquet(path) | Đường root, partitionBy, option writer và filesystem |
| write.saveAsTable(name) | Table có tồn tại không, provider/location/schema, mode |
| write.insertInto(name) | Schema/column position và partition semantics của table |
| writeTo(name) qua Writer V2 | Catalog/table hỗ trợ capability nào |
| SQL INSERT OVERWRITE | Static partition spec, provider và session config liên quan |
| Lakehouse transaction API | Phạm vi predicate/partition/merge và cơ chế commit riêng |

Với API tham chiếu, insertInto phân giải cột theo vị trí, trong khi saveAsTable append dùng tên cột để tìm vị trí. Vì vậy đổi hai API mà không kiểm tra thứ tự/schema có thể ghi sai dữ liệu dù tên cột nhìn quen. [insertInto](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameWriter.insertInto.html), [saveAsTable](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameWriter.saveAsTable.html).

Writer V2 có `overwritePartitions()`, được mô tả là thay các partition có ít nhất một hàng trong DataFrame. Đây là ý nghĩa của thao tác, nhưng table/catalog phải hỗ trợ nó; không gọi vào một table V1 tùy ý rồi giả định hoạt động. [API overwritePartitions](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameWriterV2.overwritePartitions.html).

Mẫu khái niệm, không phải bước thực hành bắt buộc:

```python
# Chi dung khi table/catalog da duoc tao va xac minh ho tro Writer V2:
# staged_corrected.writeTo("catalog_name.schema_name.table_name").overwritePartitions()
```

Chưa có catalog/table tương ứng trong lab nên không bỏ comment rồi chạy mẫu này như một lệnh hoàn chỉnh.

Các định dạng lakehouse có thể cung cấp transaction log, kiểm soát xung đột hoặc thao tác thay theo predicate/merge. Tính năng và cú pháp phụ thuộc provider/phiên bản. Không gắn option Parquet V1 vào một định dạng khác rồi coi đó là cấu hình tương đương.

## 16. Schema, null partition và thiết kế cột phân vùng

Ghi append vào cùng root cần giữ schema và kiểu dữ liệu tương thích với hợp đồng dataset. Với raw file path, không có nghĩa mọi file mới được kiểm tra như một table có schema enforcement.

Những vấn đề thường gặp:

- Một batch ghi amount thành string thay vì decimal.
- Cột mới chỉ có ở một số partition/file.
- Cột partition được đổi kiểu hoặc tên.
- Một batch thiếu cột bắt buộc.
- Business_date null hoặc bị tính theo timezone khác.
- Cùng record_id được chuyển từ ngày cũ sang ngày mới nhưng partition ngày cũ không được sửa.

Parquet hỗ trợ một số cách hợp nhất schema khi đọc, nhưng mergeSchema không phải phép sửa dữ liệu hay cơ chế migration toàn bộ table. Nó không bảo đảm mọi thay đổi kiểu đều tương thích và có thể tốn thêm công việc đọc metadata.

Với lab, kiểm tra kiểu theo tên thay vì thứ tự/nullability của schema đọc:

```python
expected_types = {
    "record_id": "string",
    "business_date": "date",
    "amount": "decimal(12,2)",
}

observed_types = {
    field.name: field.dataType.simpleString()
    for field in read_case("baseline").schema.fields
}

assert observed_types == expected_types
```

Business_date null cần được chặn hoặc cách ly theo hợp đồng; không để nó âm thầm thành một partition giá trị thiếu rồi được overwrite cùng những record không liên quan. Kiểm tra cả tính đúng của ngày và phạm vi allowed dates, không chỉ isNotNull.

Khi record chuyển ngày, dynamic overwrite chỉ ngày mới có thể để bản cũ ở ngày cũ. Cần tác động cả partition cũ lẫn mới theo snapshot đầy đủ hoặc một thao tác theo khóa được provider hỗ trợ.

Chọn partition theo mẫu truy vấn và khối lượng:

| Lựa chọn | Lợi ích tiềm năng | Rủi ro |
|---|---|---|
| Ngày nghiệp vụ | Pruning cho truy vấn ngày, backfill theo ngày | Nhiều late update ở các ngày cũ |
| Ngày nạp | Quản lý batch nạp | Không tự pruning đúng ngày nghiệp vụ |
| Ngày + vùng ít giá trị | Pruning thêm một chiều | Nhiều tổ hợp nhỏ |
| Khóa gần unique như record_id | Rất ít khi hợp lý cho thư mục partition thông thường | Số thư mục/tệp nhỏ và metadata lớn |

Số partition lưu trữ phải đủ hữu ích cho pruning nhưng không bùng nổ cardinality. Không partitionBy mọi chiều chỉ vì các cột có sẵn trong DataFrame.

## 17. Kiểm soát số tệp mà không đổi sai ý nghĩa partition

Nhiều lần append nhỏ vào cùng ngày thường tạo thêm nhiều part file nhỏ. Điều này tăng công việc liệt kê, mở file và metadata, dù tổng dữ liệu chưa lớn.

Có thể quan sát số file và kích thước local của một ca:

```python
def file_inventory(name):
    root = case_path(name)
    return [
        {
            "path": str(file.relative_to(root)),
            "bytes": file.stat().st_size,
        }
        for file in sorted(root.rglob("*.parquet"))
    ]

print(file_inventory("baseline"))
print(file_inventory("append_demo"))
```

Không hard-code số file kỳ vọng vì nó phụ thuộc task, partition thực thi, cấu hình writer và các lần ghi. Số byte Parquet cũng không đồng nhất với lượng dữ liệu logic chưa nén.

Các công cụ có vai trò khác nhau:

| Công cụ | Mục đích | Điều cần tránh |
|---|---|---|
| repartition | Phân phối lại công việc, có thể theo cột | Thêm shuffle không cần thiết |
| coalesce | Giảm partition thực thi trong những trường hợp phù hợp | Dồn toàn bộ dữ liệu về một task |
| partitionBy của writer | Bố trí lưu trữ theo cột | Kỳ vọng một file mỗi giá trị |
| Giới hạn số hàng mỗi file nếu writer hỗ trợ | Tránh file quá lớn theo số hàng | Coi đó là kích thước byte cố định |
| Compaction theo cơ chế nền tảng | Gom các file nhỏ trong phạm vi | Ghi đè nguồn đang đọc hoặc lặp dữ liệu |

Spark có cấu hình và hint liên quan số partition/output; AQE cũng có thể ảnh hưởng bố trí thực thi. Đo trên workload thật trước khi đặt một số cố định. [Tuning và partitioning hints](https://spark.apache.org/docs/3.5.10/sql-performance-tuning.html).

`coalesce(1)` trước partitionBy không tạo một file duy nhất cho cả bảng mà vẫn có ý nghĩa partition như mong muốn. Nó có thể làm ít task phải viết nhiều thư mục, giảm mức song song và tạo nút thắt.

Compaction không phải append lại cùng dữ liệu đã có. Nếu đọc một partition rồi append bản đã gom vào root mà vẫn giữ file cũ, số bản ghi sẽ tăng. Cần cơ chế thay/công bố đúng phạm vi, nguồn ổn định và đối soát key/count/sum.

Một số hệ thống có compaction/optimization qua transaction log; với raw Parquet path, phải tự thiết kế ranh giới công bố và xử lý lỗi phù hợp.

## 18. Quy trình ghi có phạm vi và điểm công bố rõ

Một lượt ghi production nên có kế hoạch độc lập với vài dòng API:

```mermaid
flowchart LR
    I[Xác định ý định: append, snapshot hay delta] --> S[Chốt nguồn và phạm vi partition]
    S --> V[Kiểm tra schema, khóa, đầy đủ và ngày]
    V --> T[Materialize staging hoặc snapshot mới]
    T --> C[Áp dụng bằng writer/provider phù hợp]
    C --> R[Đọc lại và đối soát trong/ngoài phạm vi]
    R --> P[Công bố cho consumer]
    P --> L[Ghi receipt, lineage và theo dõi]
```

Hợp đồng lượt ghi nên ghi:

- URI/table đích tuyệt đối và provider.
- Cột partition, kiểu dữ liệu và timezone tạo partition.
- Partition dự định tác động, partition thực có trong dữ liệu và các partition xác nhận rỗng.
- Loại đầu vào: delta hay snapshot, mức đầy đủ và watermark.
- Save mode cùng partition overwrite mode hoặc thao tác transaction cụ thể.
- Cách chống replay, cạnh tranh writer và điều kiện công bố.
- Nguồn phục hồi nếu ghi lỗi hoặc kết quả không đạt.

### Writer đồng thời và reader đang hoạt động

Raw Parquet save mode không tự là một khóa phân tán. Hai job có thể cùng thấy trạng thái cũ, cùng append hoặc thay chồng một ngày, tạo mất cập nhật hoặc dữ liệu lẫn phiên bản.

Ngay cả khi định làm các ngày khác nhau, cần kiểm tra phạm vi thật của writer và chính sách công bố. Một job dùng static root overwrite có thể ảnh hưởng ngày của job khác dù input của hai job không trùng.

Reader có thể đã giữ file index hoặc đang đọc dữ liệu cũ trong khi writer thay file. Tạo DataFrame mới, refresh metadata theo cơ chế nền tảng có thể cần để đọc trạng thái mới, nhưng refresh không biến lượt ghi không nguyên tử thành transaction.

Không bật ignoreMissingFiles hoặc ignoreCorruptFiles chỉ để làm lỗi sau overwrite biến mất. Những option đó có thể cho phép trả dữ liệu đã đọc được và bỏ qua phần thiếu/hỏng theo cấu hình, khiến kết quả không còn đầy đủ theo kỳ vọng. Chỉ dùng khi hợp đồng chấp nhận phần dữ liệu bị bỏ và có quan sát rõ.

### Công bố và phục hồi

Với raw file dataset, có thể thiết kế các phiên bản output bất biến rồi công bố qua một cơ chế metadata/pointer được kiểm soát, nơi consumer chỉ đọc phiên bản đã chốt. Phải kiểm tra tính nguyên tử của **cơ chế công bố thực tế**; một thao tác rename/copy thư mục trên mọi filesystem không có cùng bảo đảm.

Với table transactional, dùng cơ chế commit và kiểm soát xung đột của provider đã xác minh. Giữ thời gian lưu snapshot/version đủ để phục hồi theo yêu cầu.

Một marker _SUCCESS chỉ cho biết một phần của giao thức job đã hoàn tất theo writer; nó không thay test nghiệp vụ, không chứng minh không có record trùng và không tự ghi lại toàn bộ ý định partition cần tác động.

Nếu phát hiện thay quá rộng, dừng công bố thêm, giữ bằng chứng và phục hồi từ snapshot/nguồn đã chốt. Đừng append mù tất cả dữ liệu backup vào đích đang còn một phần, vì có thể tạo trùng. Quyết định tập nào cần thay hoặc xây lại dựa trên đối soát.

## 19. Đọc lại, so trong phạm vi và so ngoài phạm vi

Sau mọi lượt ghi, tạo một DataFrame đọc lại đích. Không dùng chính incoming DataFrame để chứng minh đích đã được ghi đúng.

Với các ca đã chạy tuần tự như bài:

| Ca | Kết quả cuối kỳ vọng | Điều rút ra |
|---|---|---|
| baseline | 6 hàng, 3 ngày, 350.00 | Bản nền độc lập |
| append_demo sau hai lần append | 10 hàng, 4 ngày, 550.00 | Replay append tạo trùng |
| static_demo | 2 hàng, 1 ngày, 120.00 | Root overwrite đã thay rộng |
| dynamic_demo sau replay snapshot | 6 hàng, 3 ngày, 370.00 | Đúng snapshot và phạm vi trong lab |
| partial_demo | 5 hàng, 3 ngày, 340.00 | Delta thiếu không thay được snapshot đầy đủ |
| empty_demo | 6 hàng, 3 ngày, 350.00 | Không có hàng không biểu thị partition cần xóa |
| staging_r2 | 2 hàng, 1 ngày, 120.00 | Bản snapshot riêng đã materialize |

Có thể tổng hợp kết quả đọc lại:

```python
for name in [
    "baseline", "append_demo", "static_demo",
    "dynamic_demo", "partial_demo", "empty_demo",
]:
    print("CASE:", name)
    read_case(name).agg(
        F.count("*").alias("rows"),
        F.countDistinct("record_id").alias("distinct_ids"),
        F.countDistinct("business_date").alias("days"),
        F.sum("amount").alias("amount_total"),
    ).show()
```

Đây là kiểm tra cuối của các ca có mục đích, không cần chạy lặp lại toàn bộ thao tác ghi chỉ để kiểm tra. Nếu một ca trước chưa thực hiện hoặc đã lỗi, ghi đúng trạng thái thay vì dùng bảng kỳ vọng làm kết quả thật.

Bốn lớp đối soát:

| Lớp | Kiểm tra |
|---|---|
| Schema | Cột, kiểu, partition type và trường bắt buộc |
| Nội dung trong phạm vi | Hàng đúng theo khóa, count, sum, xóa/sửa/thêm đúng ý định |
| Nội dung ngoài phạm vi | Những partition cần giữ không bị mất hoặc đổi |
| Công bố/consumer | Đang đọc đúng version/root/table và watermark dự kiến |

Tổng sáu hàng/370 không đủ nếu record nằm sai ngày. Kiểm tra key và partition là một phần của tính đúng, đặc biệt khi sửa ngày nghiệp vụ.

Một bảng chẩn đoán:

| Triệu chứng | Câu hỏi cần kiểm tra |
|---|---|
| Mất các ngày cũ sau sửa một ngày | Có dùng static overwrite ở root không? |
| Mất một số record cùng ngày | Snapshot đầu vào có đầy đủ hay chỉ là delta? |
| Partition cần xóa vẫn còn | Đầu vào rỗng có biểu diễn được ý định xóa không? |
| Trùng record sau rerun | Append có cơ chế idempotency nào? |
| Không thấy cột partition khi đọc con | BasePath có trỏ đúng root không? |
| Filter không pruning như dự kiến | Kiểu dữ liệu và biểu thức filter có phù hợp không? |
| Lỗi file không tồn tại khi ghi | Có đọc chính đích sắp overwrite hoặc writer khác đang thay file không? |
| Schema/column bị sai khi ghi table | API dùng tên hay vị trí cột? Provider/schema đích là gì? |
| Ghi thành công nhưng reader còn cũ | Version được công bố, file index/cache/catalog đã phù hợp chưa? |
| Nhiều file nhỏ | Tần suất append, số task, partition cardinality và cơ chế compaction ra sao? |

Mẫu nhật ký lượt ghi:

```text
Run ID / revision / runtime:
Nguon, snapshot version va watermark:
Target URI/table, provider va catalog:
Partition columns va kieu:
Y dinh ghi: append / delta / partition snapshot / full snapshot:
Partition du kien / partition co hang / partition xac nhan rong:
Save mode va option thuc te:
Kiem tra schema/key/completeness truoc ghi:
Staging va co che cong bo:
Ket qua trong pham vi:
Ket qua ngoai pham vi:
Readback va consumer version:
Concurrency/idempotency duoc ap dung:
Tinh trang loi hoac phan chua xac minh:
Nguon phuc hoi va trang thai cuoi:
```

Giữ log, staging và các ca lab nếu cần làm bằng chứng. Không có bước xóa dữ liệu bắt buộc. Chỉ dừng SparkSession khi đó là phiên riêng của người học và đã hoàn tất quan sát.

## 20. Bài tập và phần tự đối chiếu

### Đề bài

1. Partition lưu trữ business_date có đồng nghĩa một task hoặc một file mỗi ngày không?
2. Hãy tính số hàng và tổng của base, sau append ngày 4 một lần và sau append lại cùng batch.
3. Vì sao ignore không thay thế một cơ chế ghi đúng một lần theo batch?
4. Corrected_day chỉ có ngày 2. Vì sao static overwrite theo root của lab vẫn có thể làm mất ngày 1 và ngày 3?
5. Dynamic overwrite với snapshot đầy đủ ngày 2 phải cho các khóa và tổng nào?
6. Nếu chỉ ghi R201 = 90 bằng dynamic overwrite, số hàng/tổng cuối là bao nhiêu? Vì sao không giữ các hàng cũ cùng ngày?
7. Nếu ý định là xóa ngày 3 nhưng incoming rỗng, dynamic overwrite có tự biết ngày 3 không? Cần metadata gì thêm?
8. Vì sao actual_days đúng {ngày 2} vẫn chưa đủ để kết luận snapshot đúng?
9. Đọc một thư mục business_date=... cần basePath trong tình huống nào?
10. Tại sao không nên đọc một dataset rồi overwrite chính path của nó dựa vào giả định “đã count nên đã đọc xong”?
11. Khi một record đổi từ ngày 1 sang ngày 2, chỉ thay ngày 2 có nguy cơ gì?
12. Writer V2 overwritePartitions có thể dùng tùy ý cho mọi table không?
13. Kể hai kiểm tra cho partition ngoài phạm vi và hai kiểm tra cho partition trong phạm vi.
14. Một job ghi _SUCCESS nhưng record_id bị trùng. Job có thể được coi đã đạt hợp đồng nghiệp vụ chưa?
15. Lập báo cáo cho các ca đã thực hiện; ghi “chưa thực hiện” ở phần chưa chạy và tách kỳ vọng khỏi kết quả quan sát.

### Tự đối chiếu

1. Không. Partition lưu trữ quy định vùng dữ liệu theo cột; số task và file phụ thuộc bố trí thực thi, writer và các lần ghi.
2. Base: 6/350.00. Append một lần: 8/450.00. Append lại: 10/550.00, record_id distinct vẫn 8.
3. Ignore xét đích đã tồn tại theo save mode, không nhận biết batch nào đã áp dụng. Nó có thể bỏ batch mới hợp lệ khi root đã có bản nền.
4. Filter/input chỉ giới hạn hàng mới. Trong ca V1 path root với static spec rỗng, phạm vi dữ liệu cũ bị overwrite bao toàn đích.
5. Ngày 1 giữ R101/R102 = 150. Ngày 2 có R201 = 90 và R203 = 30. Ngày 3 giữ R301/R302 = 100. Tổng 6 hàng/370.00.
6. Ngày 2 chỉ còn R201 = 90; toàn tập 5 hàng/340.00. Dynamic thay nội dung partition chạm tới, không merge theo key.
7. Không. Không có hàng nên không có giá trị partition để chạm tới. Cần phạm vi dự định và trạng thái snapshot hoàn tất/rỗng, cùng thao tác xóa/thay được provider hỗ trợ.
8. Cùng ngày vẫn có thể thiếu record, sai key hoặc sai giá trị. Cần bằng chứng completeness và đối soát nội dung/control metadata.
9. Khi cần tái tạo các cột partition nằm trong phần đường dẫn đã truyền ở trên điểm discovery mặc định; basePath chỉ root dataset.
10. DataFrame tính lười; count không bảo đảm giữ dữ liệu bền vững độc lập khỏi nguồn. File nguồn có thể bị thay trước khi action ghi cần đọc, hoặc Spark chặn thao tác.
11. Record cũ có thể vẫn còn ở ngày 1 trong khi bản mới xuất hiện ngày 2. Cần xử lý cả phạm vi cũ/mới hoặc thao tác theo khóa phù hợp.
12. Không. Cần table/catalog hỗ trợ capability Writer V2 và hiểu đúng ngữ nghĩa provider. Giao diện không tự nâng một raw/V1 table thành transactional table.
13. Ngoài phạm vi: tập ngày vẫn có, count/key/giá trị không đổi theo mức kiểm tra cần thiết. Trong phạm vi: snapshot đủ khóa, giá trị sửa/xóa/thêm đúng; count/sum/kiểu theo hợp đồng.
14. Chưa. Marker không chứng minh unique key, đúng phạm vi hay đúng ngữ nghĩa. Phải đối soát và xử lý trùng theo cơ chế phù hợp.
15. Báo cáo có run ID, đích, source snapshot, mode/options, partition scope và readback thật. Không chép con số kỳ vọng thành bằng chứng thực thi.

Ghi dữ liệu phân vùng đáng tin cậy cần nối đúng ba quyết định: dữ liệu đầu vào đại diện cho điều gì, phạm vi nào được phép thay và cơ chế commit/công bố nào được dùng. Mode append hoặc overwrite chỉ có ý nghĩa đầy đủ khi ba quyết định đó đã rõ.