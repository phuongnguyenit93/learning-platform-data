# Đo hiệu năng trên dữ liệu đại diện và kiểm tra hồi quy

Một truy vấn chạy nhanh hơn trên 1% dữ liệu chưa chắc nhanh hơn trên batch thật. Mẫu nhỏ có thể làm dimension vừa ngưỡng broadcast, xóa mất khóa nóng, thay tỷ lệ khớp join hoặc bỏ qua chi phí ghi hàng nghìn file. Tương tự, một lần chạy nhanh trên cluster rảnh chưa đủ chứng minh phiên bản mới tốt hơn.

Đo hiệu năng có ích khi nó trả lời được ba câu hỏi: **hai phiên bản có làm cùng công việc đúng không, điều kiện thử có đại diện không và chênh lệch có đủ ổn định để ra quyết định không?** Kiểm tra hồi quy biến câu trả lời đó thành một cơ chế lặp lại khi mã, cấu hình, runtime hoặc dữ liệu thay đổi.

Bài dùng **Spark/PySpark 3.5.6** làm mốc API; ví dụ đo thời gian dùng Python 3.11. Mọi mã là **ví dụ giảng dạy chưa được thực thi**. Dữ liệu S135 là fixture riêng để kiểm tra tính đúng. Các bảng thời gian và tài nguyên ghi rõ là giả định, không phải kết quả benchmark đã chạy.

## 1. Xác định điều cần đo trước khi bấm giờ

### 1.1. Hiệu năng là nhiều mục tiêu

| Đại lượng | Câu hỏi nghiệp vụ/kỹ thuật |
|---|---|
| Thời gian hoàn tất | Batch có sẵn trước hạn phục vụ không? |
| Độ trễ từng lần chạy | Người dùng hoặc tác vụ phụ thuộc phải chờ bao lâu? |
| Throughput | Xử lý được bao nhiêu công việc trong một khoảng thời gian? |
| Tài nguyên | Bao nhiêu CPU, bộ nhớ, I/O, mạng hoặc dung lượng tạm được sử dụng? |
| Chi phí | Tài nguyên được tính tiền và dịch vụ ngoài thay đổi thế nào? |
| Độ ổn định | Có batch đuôi dài, OOM, retry hoặc timeout không? |
| Tính đúng | Dữ liệu được công bố có cùng hợp đồng không? |

Tác vụ Data Engineering thường có nhiều mục tiêu đồng thời. Một job nhanh hơn nhờ gấp đôi tài nguyên có thể phù hợp với hạn chót, nhưng không được mô tả là giảm chi phí nếu chưa đo giá trị đó.

Độ trễ và throughput cũng khác nhau. Tăng số query đồng thời có thể tăng throughput tổng nhưng làm mỗi query chậm hơn. Cần định nghĩa tải đồng thời của phép thử.

### 1.2. Chốt ranh giới thời gian

Một pipeline có thể có các khoảng:

~~~text
Chờ lịch/tài nguyên
  -> Khởi động ứng dụng
  -> Đọc metadata và dữ liệu
  -> Biến đổi
  -> Ghi dữ liệu
  -> Commit/công bố
  -> Kiểm tra hậu xử lý
~~~

Hai thước đo hợp lệ nhưng trả lời câu hỏi khác:

- **Thời gian end-to-end:** từ một mốc tiếp nhận công việc đã định đến khi đầu ra sẵn sàng theo hợp đồng.
- **Thời gian action trong ứng dụng:** từ trước khi dựng/đọc truy vấn trong phạm vi đã chọn đến khi action đồng bộ hoàn tất.

Nếu thay đổi chủ yếu ở khởi động hoặc số file đầu ra, chỉ đo một đoạn aggregate có thể bỏ qua lợi ích hoặc hồi quy quan trọng. Ngược lại, khi nghiên cứu riêng một operator, có thể dùng phép thử hẹp nhưng phải ghi rõ phần bị loại.

Không lấy thời gian stage tốt nhất làm thời gian job. Không bỏ bước commit để so phiên bản mới với baseline có commit rồi gọi đó là cải thiện end-to-end.

### 1.3. Định nghĩa baseline và candidate

Baseline là phiên bản đã định danh rõ: artifact/commit, cấu hình và dependency. Candidate là phiên bản đang đánh giá. Không gọi “mã hiện tại” hoặc “cấu hình hôm qua” là một baseline có thể tái hiện nếu các thành phần đã thay đổi.

Mỗi thử nghiệm cần một giả thuyết cụ thể, chẳng hạn:

> Giảm cột không cần trước một ranh giới xử lý sẽ giảm shuffle của workload W, giữ cùng snapshot và đầu ra, không tăng lỗi hoặc vượt ngân sách bộ nhớ.

Có thể kết quả là hai cách viết cho cùng optimized plan nên không có khác biệt đáng kể. Đó vẫn là một kết quả hữu ích; không cần ép dữ liệu hoặc chọn lần chạy đẹp để chứng minh ý tưởng ban đầu.

## 2. Dữ liệu đại diện là đại diện cho điều gì?

### 2.1. Số hàng và tổng GiB chưa đủ

Các đặc điểm có thể thay đổi đường thực thi Spark:

| Chiều dữ liệu | Ví dụ cần giữ hoặc chủ ý thay |
|---|---|
| Quy mô | Hàng, byte nén, byte giải mã, kích thước dimension |
| Cardinality | Số khóa riêng biệt, số nhóm aggregate |
| Skew | Tỷ lệ khóa nóng và phân bố byte/partition |
| Tương quan | Khách ở vùng nào, trạng thái phân bố theo ngày ra sao |
| Selectivity | Tỷ lệ còn lại sau từng predicate |
| Join | Tỷ lệ khớp, khóa trùng, quan hệ một–nhiều hay nhiều–nhiều |
| Null và giá trị đặc biệt | Khóa thiếu, nhóm UNKNOWN, số tiền biên |
| Độ rộng hàng | Chuỗi dài, struct/array/map, payload lớn |
| Định dạng vật lý | Parquet/ORC/CSV, codec, schema evolution |
| Layout | Số file, kích thước file, partition lưu trữ, clustering |
| Thời gian | Mùa vụ, batch cao điểm, dữ liệu đến muộn |
| Đầu ra | Số nhóm, số partition đích, lượng ghi và commit |

Một sample giữ đúng phân bố từng cột riêng vẫn có thể làm sai tương quan. Ví dụ status='COMPLETED' tập trung ở một vùng, nhưng generator trộn độc lập status và region làm thay tỷ lệ hàng còn sau filter kết hợp.

Khi đánh giá skew, phải xét cả số hàng và byte. Một nhóm ít hàng nhưng chứa chuỗi dài có thể tạo working set lớn hơn nhiều nhóm khác.

### 2.2. Lấy mẫu cần bảo vệ quan hệ

Lấy mẫu fact và dimension độc lập có thể giảm tỷ lệ khớp join ngoài ý muốn. Lấy ngẫu nhiên một phần đơn hàng rồi giữ dimension phù hợp là một cách thiết kế khác với lấy ngẫu nhiên cả hai bảng; hai phép thử trả lời câu hỏi khác nhau.

Lấy mẫu theo khóa có thể giữ nhóm và quan hệ, nhưng cũng có thể loại hoàn toàn khóa nóng. Lấy một khoảng ngày có thể giữ layout thật nhưng chỉ đại diện cho một mùa hoặc một mẫu dữ liệu.

Một thiết kế tốt mô tả:

- Đơn vị lấy mẫu: hàng, khóa nghiệp vụ, file, partition hay khoảng thời gian.
- Tính chất cần bảo toàn.
- Những tính chất chủ ý thay đổi.
- Các ca hiếm nhưng quan trọng được bổ sung riêng.
- Giới hạn của phép suy rộng.

Không nói “sample ngẫu nhiên nên chắc chắn đại diện” khi chưa đối chiếu các chiều ảnh hưởng đến truy vấn.

### 2.3. Dữ liệu tổng hợp cần có hồ sơ

Generator có seed giúp tái tạo một phần ngẫu nhiên, nhưng seed không thay cho hồ sơ generator: phiên bản thuật toán, quy tắc phân phối, schema, cách chia file và các snapshot dimension.

Không nhân bản cùng một hàng hàng triệu lần rồi coi đó là tải lớn tương đương production. Cách đó có thể tạo compression quá tốt, cardinality thấp và skew không thực tế.

Nếu cần dữ liệu đã biến đổi để bảo vệ thông tin nhạy cảm, phép biến đổi phải giữ quan hệ khóa giữa các bảng và những tính chất cần đo. Thay mọi chuỗi bằng một hằng có thể làm sai độ rộng, nén và cardinality. Dữ liệu thử nghiệm cần được chuẩn bị trong phạm vi được phép; không cần đưa dữ liệu thật vào log benchmark.

### 2.4. Các ngưỡng làm việc suy rộng không tuyến tính

Ở quy mô nhỏ, một dimension có thể được broadcast. Khi lớn lên, kế hoạch có thể đổi sang shuffled join. Khi working set vượt bộ nhớ, spill xuất hiện; khi số file tăng, metadata/listing có thể trở thành chi phí chính.

Vì vậy:

~~~text
1% dữ liệu chạy 5 giây
không suy ra
100% dữ liệu chạy đúng 500 giây
~~~

Thử các mức quy mô khác nhau có ích để nhìn điểm chuyển, nhưng không cần một dãy tỷ lệ cố định cho mọi job. Chọn các mức quanh những điều kiện thực sự liên quan: ngưỡng join, khả năng giữ trạng thái, số file hoặc hạn tài nguyên.

AQE dùng thống kê runtime nên có thể thay kế hoạch khi dữ liệu thay đổi. Tài liệu [Adaptive Query Execution của Spark 3.5.6](https://spark.apache.org/docs/3.5.6/sql-performance-tuning.html#adaptive-query-execution) là cơ sở để hiểu vì sao cần lưu cả kế hoạch ban đầu và cuối, thay vì suy từ quy mô hoặc cấu hình đơn thuần.

## 3. Xây bộ workload thay vì một con số benchmark

Một bộ thử có thể phân tầng:

| Ca | Mục đích | Kết luận được phép |
|---|---|---|
| Fixture nhỏ | Kiểm tra semantics và expected độc lập | Phát hiện lỗi logic cụ thể |
| Batch điển hình | Đại diện tải thường gặp | Đánh giá hành vi thông thường trong phạm vi chọn |
| Batch cao điểm | Dung lượng hoặc cardinality lớn | Kiểm tra biên thời gian và tài nguyên |
| Batch lệch | Khóa nóng, hàng rộng hoặc partition lớn | Kiểm tra straggler, spill và độ ổn định |
| Layout bất lợi nhưng hợp lệ | Nhiều file nhỏ hoặc schema/layout đã biết | Kiểm tra chi phí metadata/scan phù hợp |
| Tải đồng thời | Nhiều công việc theo mô hình dùng thật | Đánh giá cạnh tranh và throughput |

Đây là gợi ý vai trò, không yêu cầu mỗi dự án luôn có sáu bộ dữ liệu. Chọn theo rủi ro của thay đổi. Đổi connector cần ca tích hợp thật; sửa phép join cần kiểm tra cardinality và các ngưỡng liên quan; thay bố trí executor cần quan sát tài nguyên.

Tách ca lỗi hợp đồng khỏi ca hiệu năng hợp lệ. Nếu dimension trùng phải làm batch thất bại theo chính sách, hãy kiểm tra dừng đúng và không công bố; không so thời gian “thành công nhanh” khi candidate âm thầm bỏ dữ liệu lỗi.

Một thay đổi được chấp nhận cho workload điển hình nhưng làm batch cao điểm OOM là hồi quy cần được xem xét, dù trung bình chung đẹp hơn.

## 4. Khóa snapshot và môi trường để tái hiện

### 4.1. Manifest cho phép thử

Một hồ sơ mô tả tối thiểu:

~~~yaml
experiment_id: training-s135-plan-v1
baseline_artifact: <immutable-artifact-id>
candidate_artifact: <immutable-artifact-id>
dataset_version: <snapshot-or-manifest-id>
dataset_profile_version: <profile-id>
query_parameters:
  start_date: "2026-11-01"
  end_date_exclusive: "2026-11-03"
runtime:
  spark: "3.5.6"
  python: <exact-runtime-version>
  java: <exact-runtime-version>
  connector: <exact-connector-version>
resources:
  executor_shape: <record-actual-shape>
  allocation_policy: <fixed-or-dynamic-policy>
measurement:
  scope: read-build-write-parquet
  cache_state: <declared-state>
  terminal_action: parquet-write
  validation_timed: false
~~~

Đây là mẫu nội dung, chưa phải file được tạo hoặc lệnh chạy. Các placeholder phải được thay bằng dữ kiện thật khi thực hiện.

dataset_version phải nhận diện dữ liệu bất biến theo cơ chế nguồn. “Đường dẫn bảng hiện tại” chưa đủ nếu dữ liệu được cập nhật trong lúc thử. Với lakehouse, giữ đúng API/snapshot bảng; đọc file vật lý bỏ qua metadata có thể thay đổi dữ liệu cần xử lý.

### 4.2. Ghi cả ý định lẫn tài nguyên thực cấp

Dòng submit nói 20 executor không chứng minh mọi lúc ứng dụng đều có 20 executor. Dynamic allocation, hàng đợi và giới hạn node có thể làm tài nguyên thực khác.

Lưu hình dạng executor, heap/overhead, core, tổng mức song song, chính sách cấp phát, cấu hình SQL liên quan và timeline thay đổi. Có thể baseline và candidate có cấu hình khác theo mục tiêu, nhưng phải xem đó là một biến của thử nghiệm.

Các cấu hình deployment có thể cần áp dụng trước khi tiến trình khởi tạo. Xem [Spark Configuration 3.5.6](https://spark.apache.org/docs/3.5.6/configuration.html). Không thay executor heap bằng một lệnh session giữa lần chạy rồi giả định tiến trình hiện có đã được mở rộng.

### 4.3. Khi nào hai lần thử không còn so sánh trực tiếp được?

- Snapshot hoặc phạm vi ngày khác.
- Một phía đọc cache, phía kia đọc storage.
- Connector, runtime, codec hoặc schema khác mà chưa được khai báo.
- Đích ghi có trạng thái hoặc phương thức commit khác.
- Một phía được thêm nhiều core hoặc chạy lúc tải nền khác.
- Validation hoặc cleanup bị tính thời gian chỉ ở một phía.
- Thay đổi kiểu dữ liệu làm mất hoặc làm tròn kết quả khác hợp đồng.

Không nhất thiết vứt bỏ mọi lần thử có biến động. Giữ dữ kiện và phân loại rõ; những lần đó có thể phục vụ phân tích vận hành, nhưng không được gán chắc chênh lệch cho đúng một thay đổi mã.

## 5. Kiểm tra tính đúng trước khi so tốc độ

### 5.1. “Nhanh hơn vì làm ít việc hơn” có thể là lỗi

Một candidate có thể trông nhanh do:

- Bỏ nhóm khóa null hoặc khóa dimension không khớp.
- Đổi left join thành inner join.
- Dùng dropDuplicates làm mất bản ghi hợp lệ.
- Cắt sai ngày cuối hoặc bỏ dữ liệu đến muộn.
- Chỉ tính count mà không tính các cột đầu ra nặng.
- Nuốt lỗi rồi trả trạng thái thành công.
- Ghi thiếu partition hoặc không hoàn tất bước công bố.

Cần kiểm tra hợp đồng kết quả trước khi xếp hạng hiệu năng. Baseline cũng có thể có lỗi, nên so candidate với baseline chưa đủ cho mọi thay đổi: dùng expected độc lập cho ca nhỏ và các invariant có ý nghĩa.

### 5.2. S135: fixture nhỏ để bảo vệ semantics

Đầu vào có tám đơn hàng. net_amount có kiểu Decimal(12,2), đơn vị giả định **training_amount_unit**; không phải doanh thu kế toán.

| order_id | order_date | customer_id | status | net_amount |
|---|---|---|---|---:|
| E01 | 2026-11-01 | C1 | COMPLETED | 100.00 |
| E02 | 2026-11-01 | C1 | COMPLETED | 50.00 |
| E03 | 2026-11-01 | C2 | CANCELLED | 80.00 |
| E04 | 2026-11-02 | C2 | COMPLETED | 75.00 |
| E05 | 2026-11-02 | null | COMPLETED | 25.00 |
| E06 | 2026-11-02 | C3 | OPEN | 40.00 |
| E07 | 2026-11-03 | C1 | COMPLETED | 60.00 |
| E08 | 2026-11-01 | C9 | COMPLETED | 30.00 |

Dimension có khóa customer_id duy nhất, không null:

| customer_id | region |
|---|---|
| C1 | north |
| C2 | south |
| C3 | west |

Hợp đồng báo cáo:

1. Chọn order_date trong khoảng [2026-11-01, 2026-11-03).
2. Chỉ lấy status='COMPLETED', nguồn đã chuẩn hóa status.
3. Left join dimension theo customer_id.
4. Hàng không khớp, gồm khóa fact null, có region='unknown'.
5. Mỗi đơn được tính một lần; không tự loại các đơn có cùng khách.
6. Tổng hợp theo ngày và region, tạo order_count và net_total Decimal(18,2).

Expected độc lập:

| order_date | region | order_count | net_total |
|---|---|---:|---:|
| 2026-11-01 | north | 2 | 150.00 |
| 2026-11-01 | unknown | 1 | 30.00 |
| 2026-11-02 | south | 1 | 75.00 |
| 2026-11-02 | unknown | 1 | 25.00 |

Có năm đơn được chọn, tổng net=280.00. E03 và E06 bị loại theo status; E07 nằm đúng ngày biên bị loại. E05/E08 phải được giữ dù không có dimension khớp.

### 5.3. Mã ví dụ có schema và tham số tường minh

Giả định spark do môi trường cung cấp; mã không tạo hoặc dừng SparkSession.

~~~python
from datetime import date
from decimal import Decimal

from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, DateType,
    DecimalType, LongType,
)

order_schema = StructType([
    StructField("order_id", StringType(), False),
    StructField("order_date", DateType(), False),
    StructField("customer_id", StringType(), True),
    StructField("status", StringType(), False),
    StructField("net_amount", DecimalType(12, 2), False),
])
customer_schema = StructType([
    StructField("customer_id", StringType(), False),
    StructField("region", StringType(), False),
])

order_rows = [
    ("E01", date(2026, 11, 1), "C1", "COMPLETED", Decimal("100.00")),
    ("E02", date(2026, 11, 1), "C1", "COMPLETED", Decimal("50.00")),
    ("E03", date(2026, 11, 1), "C2", "CANCELLED", Decimal("80.00")),
    ("E04", date(2026, 11, 2), "C2", "COMPLETED", Decimal("75.00")),
    ("E05", date(2026, 11, 2), None, "COMPLETED", Decimal("25.00")),
    ("E06", date(2026, 11, 2), "C3", "OPEN", Decimal("40.00")),
    ("E07", date(2026, 11, 3), "C1", "COMPLETED", Decimal("60.00")),
    ("E08", date(2026, 11, 1), "C9", "COMPLETED", Decimal("30.00")),
]
customer_rows = [
    ("C1", "north"), ("C2", "south"), ("C3", "west"),
]

orders = spark.createDataFrame(order_rows, order_schema)
customers = spark.createDataFrame(customer_rows, customer_schema)


def build_report(orders, customers, start_date, end_date):
    selected = (
        orders.filter(
            (F.col("order_date") >= F.lit(start_date))
            & (F.col("order_date") < F.lit(end_date))
            & (F.col("status") == "COMPLETED")
        )
        .select("order_id", "order_date", "customer_id", "net_amount")
    )
    enriched = (
        selected.join(customers, "customer_id", "left")
        .withColumn("region", F.coalesce(F.col("region"), F.lit("unknown")))
    )
    return (
        enriched.groupBy("order_date", "region")
        .agg(
            F.count(F.lit(1)).alias("order_count"),
            F.sum("net_amount").cast("decimal(18,2)").alias("net_total"),
        )
        .select("order_date", "region", "order_count", "net_total")
    )


report = build_report(
    orders, customers, date(2026, 11, 1), date(2026, 11, 3)
)

assert [
    (field.name, field.dataType) for field in report.schema.fields
] == [
    ("order_date", DateType()),
    ("region", StringType()),
    ("order_count", LongType()),
    ("net_total", DecimalType(18, 2)),
]

actual = sorted(
    (r.order_date, r.region, r.order_count, r.net_total)
    for r in report.collect()
)
expected = [
    (date(2026, 11, 1), "north", 2, Decimal("150.00")),
    (date(2026, 11, 1), "unknown", 1, Decimal("30.00")),
    (date(2026, 11, 2), "south", 1, Decimal("75.00")),
    (date(2026, 11, 2), "unknown", 1, Decimal("25.00")),
]
assert actual == expected
~~~

collect phù hợp ở đây vì đầu ra có bốn hàng. Không dùng fixture này để kết luận tốc độ của nguồn Parquet, connector hay job lớn.

Schema assertion kiểm tra tên, thứ tự và kiểu, gồm precision/scale; nullable/metadata chủ ý chưa thuộc điều kiện so sánh này. Dùng Decimal để expected tiền giả định không phụ thuộc sai số float. List giữ số lần xuất hiện của hàng; chuyển sang set có thể che lỗi nhân bản.

Khi kiểm tra candidate, gọi chính hàm candidate trên fixture và đối chiếu cùng expected. Không tạo expected bằng cách gọi lại candidate hoặc chỉ copy SQL của nó.

### 5.4. Đối chiếu kết quả lớn

Các kiểm tra thường bổ sung nhau:

| Kiểm tra | Bắt được | Chưa chứng minh |
|---|---|---|
| Schema | Đổi tên/kiểu/thứ tự theo hợp đồng | Giá trị đúng |
| Count theo nhóm | Mất/nhân hàng ở mức nhóm | Mọi giá trị giống nhau |
| Tổng kiểm soát | Sai một số phép cộng | Hai hàng đổi sai bù trừ nhau |
| Khóa duy nhất và tỷ lệ null | Vi phạm hợp đồng cụ thể | Toàn bộ nội dung tương đương |
| So sánh multiset đầy đủ | Khác hàng và số lần xuất hiện theo chính sách | Semantics nghiệp vụ độc lập nếu cả hai cùng sai |
| Fingerprint/hash | Phát hiện nhanh nhiều thay đổi | Bằng chứng tương đương tuyệt đối |

Fingerprint cần quy tắc canonical về cột, kiểu, null và hàng trùng; vẫn có khả năng va chạm. Hash file Parquet không phải phép so sánh dữ liệu logic: tên file, cách chia file, metadata hoặc thứ tự vật lý có thể đổi trong khi tập hàng không đổi.

Với dữ liệu có kiểu hỗ trợ và yêu cầu so sánh chính xác, có thể dùng exceptAll hai chiều sau khi đã chuẩn hóa schema:

~~~python
def assert_same_multiset(left, right):
    left_contract = [
        (f.name, f.dataType) for f in left.schema.fields
    ]
    right_contract = [
        (f.name, f.dataType) for f in right.schema.fields
    ]
    assert left_contract == right_contract

    assert left.exceptAll(right).limit(1).count() == 0
    assert right.exceptAll(left).limit(1).count() == 0
~~~

exceptAll giữ hàng trùng và ghép cột theo vị trí; xem [DataFrame.exceptAll 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.exceptAll.html). Hàm trên chưa có chính sách tolerance cho float và không phải giải pháp cho mọi kiểu phức tạp.

Với fixture nhỏ, assertDataFrameEqual cũng hữu ích; cần đặt chính sách thứ tự và tolerance rõ. Xem [API assertDataFrameEqual 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/api/pyspark.testing.assertDataFrameEqual.html). Không coi một helper so schema là bảo đảm tự động cho mọi chi tiết hợp đồng.

Đối chiếu đầy đủ có thể tốn shuffle và thời gian. Thực hiện ngoài cửa sổ đo đã định hoặc tính như một phần chính thức của cả hai phía nếu đó là công việc production. Không validate baseline trước rồi đo candidate trên dữ liệu đã được làm nóng mà gọi cả hai cùng trạng thái lạnh.

## 6. Bấm giờ action thật, không chỉ dựng DataFrame

### 6.1. Lazy execution dễ tạo phép đo sai

Đoạn dưới thường chủ yếu đo việc dựng kế hoạch:

~~~python
start = perf_counter()
report = build_report(orders, customers, start_date, end_date)
elapsed = perf_counter() - start
~~~

Nó chưa chắc đọc toàn bộ dữ liệu hoặc thực hiện join/aggregate. Phải tiêu thụ đầu ra bằng action phù hợp.

count chỉ yêu cầu số hàng; Spark có thể bỏ các biểu thức giá trị không cần cho đếm. show/take chỉ lấy một phần. collect lớn đưa dữ liệu về driver và có thể tạo điểm nghẽn hoặc OOM không tồn tại trong job ghi bảng.

Chọn terminal action từ yêu cầu thực. Nếu cần ghi mart, đo cùng định dạng, codec, partitioning và giao thức công bố thích hợp.

### 6.2. Một runner tối thiểu cho phạm vi đọc–dựng–ghi

~~~python
from time import perf_counter


def run_write_trial(
    *,
    make_query,
    output_uri,
    experiment_id,
    variant,
    trial_id,
):
    started = perf_counter()

    # Factory phải tạo DataFrame mới từ snapshot đã khóa;
    # không trả một kết quả cache/materialize từ lần thử trước.
    query = make_query()

    (
        query.write
        .mode("errorifexists")
        .parquet(output_uri)
    )
    elapsed = perf_counter() - started

    return {
        "experiment_id": experiment_id,
        "variant": variant,
        "trial_id": trial_id,
        "status": "SUCCEEDED",
        "scope": "factory-and-parquet-write",
        "elapsed_s": elapsed,
        "output_uri": output_uri,
    }
~~~

Đây là runner minh họa, chưa được gọi. make_query phải đọc cùng snapshot và dùng tham số đã chốt. Mỗi trial nhận một output_uri thử nghiệm mới, không chồng lấn nguồn hoặc output của trial khác.

perf_counter đo khoảng thời gian bằng đồng hồ phù hợp đo elapsed; xem [time.perf_counter trong Python 3.11](https://docs.python.org/3.11/library/time.html#time.perf_counter). Nó không tự đo CPU executor, cluster startup hoặc thời gian chờ trước khi runner được gọi.

errorifexists giúp phát hiện output bị tái sử dụng thay vì ghi đè ngoài ý muốn; xem [DataFrameWriter.mode 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameWriter.mode.html). Phạm vi đo gồm việc writer thực hiện; nó chưa bao gồm một cơ chế công bố nhiều bảng hay orchestration bên ngoài runner.

Nếu action lỗi, hàm không trả SUCCEEDED. Bộ chạy bên ngoài phải ghi trial FAILED/TIMED_OUT, thời gian đã chạy, lỗi và ID chẩn đoán; không bỏ lần thất bại khỏi tập dữ liệu để làm median của candidate đẹp hơn.

Runner chưa có lưu log, timeout, chính sách cleanup hay validation; đó là các phần cần tích hợp theo môi trường. Không giả định việc gọi hàm trả về đã chứng minh dữ liệu đáp ứng expected.

### 6.3. Tách chẩn đoán khỏi cửa sổ đo theo chính sách

In explain hoặc profile dữ liệu trước action có thể làm một phần metadata/planning sớm hơn. Nếu scope gồm planning/metadata, cần tránh vô tình đưa chúng ra ngoài chỉ ở một phía.

Có thể chạy một lượt chẩn đoán riêng để lưu plan, và dùng Spark UI/event log của trial đo để lấy kế hoạch thực thi. Nếu chủ ý đo action trên query đã chuẩn bị sẵn, ghi đúng tên scope đó và chuẩn bị hai phía giống nhau.

Sau một phép write, explain DataFrame nguồn không nhất thiết phản ánh đầy đủ execution của lệnh ghi. Lấy đúng SQL execution của action đã đo. API [DataFrame.explain 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.explain.html) giúp xem kế hoạch; nó không thay metric thực thi.

## 7. Kiểm soát cache, warm-up và thứ tự chạy

### 7.1. “Cold” phải có định nghĩa

Có nhiều lớp trạng thái nóng/lạnh:

- DataFrame/table cache của Spark.
- JVM và code generation đã khởi động.
- Metadata/catalog đã được truy cập.
- Cache filesystem, hệ điều hành hoặc dịch vụ lưu trữ.
- Connector, kết nối và dữ liệu phía nguồn ngoài.
- Executor được cấp sẵn hay phải khởi động.

unpersist một DataFrame không xóa mọi lớp cache. Khởi động SparkSession mới cũng không bảo đảm storage lạnh hoặc JVM mới. Vì vậy mô tả chính xác trạng thái kiểm soát được, chẳng hạn “không dùng Spark cache, ứng dụng mới, trạng thái cache storage không được bảo đảm”.

Không dọn cache toàn cục, xóa file tạm của job khác hoặc làm lạnh một dịch vụ dùng chung chỉ để tạo phép thử. Chọn môi trường thử và quy trình được quản lý, rồi ghi rõ giới hạn.

### 7.2. Warm-up là một phần của thiết kế

Nếu đo trạng thái đã khởi động ổn định, quy định warm-up trước khi xem kết quả, thực hiện tương đương cho baseline và candidate, và lưu số lượt warm-up.

Nếu mục tiêu là thời gian cold start, không bỏ lượt đầu rồi chỉ báo lượt sau. Có thể báo hai phạm vi riêng: cold start và steady state.

Không loại lượt chậm bằng lý do “chắc là warm-up” sau khi nhìn thấy candidate thua. Tiêu chí loại hoặc phân loại trial phải được chốt trước và có bằng chứng.

### 7.3. Xen kẽ thay vì luôn baseline trước

Chạy A nhiều lần rồi B nhiều lần dễ trộn tác động theo thời gian: cluster rảnh dần, dữ liệu nóng hơn hoặc nguồn ngoài thay tải.

Có thể dùng các block cân bằng như ABBA, hoặc ngẫu nhiên hóa thứ tự trong các cặp/block với lịch đã lưu. Điều này giảm một số thiên lệch theo thứ tự, nhưng không tự xóa carryover cache giữa các lượt. Cần thiết kế cache và khoảng môi trường phù hợp.

Nếu dùng phép so sánh cặp, ghép các trial theo điều kiện gần nhau đã định trước. Không ghép lần baseline chậm nhất với candidate nhanh nhất.

Tải đồng thời cũng cần một lịch rõ: số công việc, thời điểm nộp và loại truy vấn. Một benchmark cô lập không cho phép suy ngay throughput khi có nhiều job cạnh tranh.

## 8. Thu metric để giải thích nguyên nhân

Thời gian toàn action là chỉ số ra quyết định; metric thấp hơn giúp hiểu nguyên nhân. Hai lớp này không thay cho nhau.

| Lớp | Dữ kiện nên lưu |
|---|---|
| Trial | Variant, dataset version, tham số, thứ tự chạy, trạng thái, elapsed |
| SQL execution | Initial/final plan, join/aggregate/exchange, query ID |
| Stage/task | Task count, phân bố thời gian, byte/partition, retry |
| I/O | Input, shuffle local/remote, output, file count theo phạm vi |
| Bộ nhớ | Spill, peak execution memory, heap/RSS và lỗi nếu thu được |
| Runtime | GC đúng cấp, executor/core thực cấp, JDK/connector |
| Output | Schema, count/tổng kiểm soát, validation và commit |
| Chi phí | Đại lượng được nền tảng tính tiền, nguồn và thời điểm định giá |

Spark UI có các metric SQL/stage/task cho phân tích này; xem [Web UI 3.5.6](https://spark.apache.org/docs/3.5.6/web-ui.html). Không lấy tổng dung lượng file ứng viên làm input bytes thực đọc, hoặc tổng task runtime làm CPU time.

Các quy tắc đọc dữ kiện:

- Không cộng Memory bytes spilled và Disk bytes spilled thành một “tổng RAM+đĩa”.
- Không cộng peak memory của các task ở thời điểm khác nhau rồi gọi đó là RSS đồng thời.
- GC task có thể phản ánh hoạt động chung của executor; không cộng tùy ý để tính tỷ lệ pause toàn query.
- Task count của một stage không bằng số file đầu ra trong mọi layout.
- Shuffle ít hơn không bảo đảm tổng job nhanh hơn nếu sink hoặc nguồn trở thành giới hạn.

Bật event log trước khi chạy nếu cần xem lịch sử sau khi ứng dụng kết thúc; xem [Monitoring and Instrumentation 3.5.6](https://spark.apache.org/docs/3.5.6/monitoring.html). Lưu log và metric theo trial; ảnh chụp một màn hình thường thiếu thông tin để tái hiện.

Đừng bắt buộc initial/final plan giống hệt giữa hai phiên bản. Candidate có thể cải thiện nhờ kế hoạch khác. Plan diff là bằng chứng chẩn đoán cần diễn giải, không phải một assertion chuỗi ký tự để chặn mọi đổi mới.

## 9. Tóm tắt số đo mà không che độ biến động

### 9.1. Giữ dữ liệu thô

Mỗi trial nên có một bản ghi riêng. Không chỉ lưu một giá trị trung bình cuối cùng. Trạng thái thành công, thất bại, timeout, invalid do môi trường và warm-up phải phân biệt.

Một lần thử lỗi không có elapsed thành công không được nhập bằng 0. Một timeout không được biến thành thời gian hoàn tất bằng đúng ngưỡng timeout; đó là quan sát chưa hoàn tất cùng thông tin kiểm duyệt tương ứng, cần báo riêng.

Nếu cần loại một trial do sự cố môi trường được xác minh, giữ bản ghi và lý do. Không xóa các điểm bất lợi cho candidate.

### 9.2. Công thức có chiều rõ ràng

Với T_A là thời gian baseline và T_B là thời gian candidate theo cùng cách tóm tắt:

~~~text
Mức giảm thời gian = (T_A - T_B) / T_A × 100%
Hệ số nhanh hơn    = T_A / T_B
Mức hồi quy       = (T_B - T_A) / T_A × 100%
~~~

Dương ở công thức “mức giảm” có nghĩa nhanh hơn; dương ở “mức hồi quy” có nghĩa chậm hơn. Ghi tên cột rõ để tránh đổi dấu trong dashboard.

Nếu workload xử lý cùng số hàng N, throughput đơn giản là N/T. Nhưng “hàng đầu vào”, “hàng sau lọc” và “hàng đầu ra” khác nhau. Chọn một đơn vị nhất quán; không dùng số hàng tăng do join lỗi để báo throughput tốt hơn.

### 9.3. Ví dụ số liệu giả định

Giả sử năm cặp trial cùng điều kiện đã được kiểm soát:

| Cặp | A, giây | B, giây |
|---|---:|---:|
| 1 | 100 | 90 |
| 2 | 104 | 94 |
| 3 | 96 | 86 |
| 4 | 102 | 92 |
| 5 | 98 | 88 |

Median A=100 giây, median B=90 giây:

- Mức giảm theo hai median là 10%.
- Hệ số là 100/90 ≈ 1,11 lần.
- Khoảng quan sát A là 96–104 giây, B là 86–94 giây.

Đây là bài tính từ số giả định, không phải bằng chứng candidate nào đã đạt. Năm trial chưa đủ để ước lượng đáng tin một percentile đuôi cao như p95 của workload production.

Có thể phân tích chênh lệch hoặc tỷ lệ theo cặp rồi tóm tắt. Median của tỷ lệ theo cặp không bắt buộc bằng tỷ lệ của hai median. Chọn quy tắc trước, ghi chính xác cách tính và dùng cùng quy tắc khi đặt gate.

### 9.4. Mean, median và tail trả lời các câu hỏi khác

Median ít bị một vài lượt rất dài kéo lệch, nhưng có thể che rủi ro tail. Mean có ích cho thời gian/tài nguyên trung bình khi các quan sát phù hợp mục tiêu, nhưng cũng cần xem phân bố và sự cố.

Với hạn chót vận hành, xem tỷ lệ hoàn tất trong hạn và các batch đuôi dài trên đủ dữ kiện. Không suy p95 đáng tin từ một số ít lượt chạy hoặc từ percentile task thay cho percentile job.

Nếu cần khoảng tin cậy hoặc kiểm định thống kê, phương pháp phải phù hợp thiết kế: cặp, block, sự phụ thuộc giữa các lượt và thước đo đang dùng. Bootstrap trên vài điểm có thể cho một khoảng nhưng không tạo thêm thông tin đại diện. Không biến một p-value nhỏ thành bảo đảm lợi ích có ý nghĩa kinh doanh.

Khi thử nhiều candidate rồi chỉ chọn cái nhanh nhất, có nguy cơ chọn nhiễu. Xác nhận trên các lượt hoặc workload dành riêng chưa dùng để chỉnh, đồng thời giữ lịch sử những phương án đã thử.

### 9.5. Chênh lệch nhỏ hơn nhiễu

Nếu cùng baseline trên môi trường đó dao động 15%, một chênh lệch candidate 2% thường cần thêm bằng chứng. Không có quy tắc luôn phải chạy đúng một số lần; số trial phụ thuộc nhiễu, chi phí phép thử và mức thay đổi cần phát hiện.

Có ba quyết định hợp lệ:

- Có bằng chứng đạt các mục tiêu đã chốt.
- Có bằng chứng hồi quy hoặc sai hợp đồng.
- Chưa đủ bằng chứng; cần điều tra hoặc thử thêm.

“Chưa đủ bằng chứng” không được đổi thành PASS chỉ vì candidate có median nhỉnh hơn trong một lần tổng hợp.

## 10. Thiết kế gate hồi quy có ý nghĩa

### 10.1. Đặt chính sách trước khi nhìn candidate

Một gate hiệu năng thường cần:

- Metric và phạm vi đo.
- Workload/dataset case bắt buộc.
- Quy tắc tóm tắt và điều kiện chất lượng trial.
- Ngưỡng tương đối cùng ngưỡng tuyệt đối nếu phù hợp.
- Các giới hạn cứng như thời hạn, OOM hoặc sai kết quả.
- Quy tắc điều tra lại khi nhiễu hoặc môi trường không hợp lệ.

Ngưỡng phải phản ánh mức suy giảm thực sự quan trọng và mức nhiễu đã quan sát. Không có “mọi job chậm trên 5% đều fail” như một chuẩn chung của Spark.

### 10.2. Ví dụ chính sách tương đối và tuyệt đối

Chính sách **giả định cho một workload cụ thể**:

~~~text
Gắn cờ hồi quy thời gian khi đồng thời:
  tăng hơn 5% theo median đã định
  và tăng hơn 3 giây

Ngoài ra:
  sai kết quả -> fail
  vi phạm thời hạn cứng đã chốt -> fail
  lỗi/OOM mới liên quan candidate -> điều tra chặn chấp nhận
  dữ kiện thử không đủ hợp lệ -> inconclusive
~~~

Ví dụ baseline median=100 giây, candidate=107 giây: tăng 7% và 7 giây, vượt cả hai ngưỡng. Baseline=2 giây, candidate=2,3 giây: tăng 15% nhưng chỉ 0,3 giây, chưa kích hoạt chính sách kết hợp trên.

Chính sách ấy chủ ý không bắt mọi suy giảm ở tác vụ rất ngắn. Nếu độ trễ ngắn quan trọng, cần ngưỡng khác. Một gate tương đối có thể đạt trong khi vẫn vi phạm thời hạn tuyệt đối; hai điều kiện phải được xét riêng.

### 10.3. Không để trung bình toàn bộ che một ca quan trọng

Giả sử candidate nhanh ở ngày điển hình nhưng OOM ở ngày cao điểm. Không lấy thời gian của những lần thành công cộng lại rồi gọi bộ workload đạt.

Có thể dùng các điều kiện bắt buộc theo case, và nếu cần điểm tổng hợp thì trọng số phải xuất phát từ workload/mục tiêu đã định. Không lấy trung bình các phần trăm tùy tiện rồi suy ra tổng thời gian hoặc tổng chi phí.

Khi thay đổi chỉ nhắm một nhóm workload, giới hạn rollout theo nhóm đó nếu có bằng chứng và cơ chế phù hợp. Không áp toàn hệ thống từ một case đẹp.

### 10.4. Hồi quy không chỉ là elapsed tăng

Các hồi quy có thể gồm:

- Mất/nhân hàng, đổi schema hoặc sai quy tắc null.
- OOM, timeout hoặc retry nhiều hơn.
- Tăng spill, peak RSS hay file nhỏ vượt mục tiêu vận hành.
- Tăng chi phí mặc dù latency giảm.
- Một job chiếm tài nguyên làm chậm tác vụ khác.
- Commit hoặc trạng thái công bố không còn đúng.

Metric cơ chế như spill chỉ nên là gate khi có lý do cụ thể. Một thuật toán nhanh và ổn định hơn có thể dùng một phần spill hợp lệ; không chặn chỉ vì mọi bộ đếm chưa giảm.

## 11. Đưa kiểm tra hồi quy vào CI và vận hành

### 11.1. Chia cấp theo loại bằng chứng và chi phí

| Cấp kiểm tra | Khi nào hữu ích | Bằng chứng chính |
|---|---|---|
| Logic trên fixture nhỏ | Thay biểu thức, filter, join, aggregate | Expected độc lập, schema và ca biên |
| Integration nhỏ | Thay adapter, định dạng hoặc packaging | Đọc/ghi đúng với dependency và runtime |
| Smoke hiệu năng | Phát hiện lỗi rất lớn, scan nhầm hoặc thất bại sớm | Hoàn tất, phạm vi dữ liệu, metric thô |
| Benchmark trên môi trường kiểm soát | Thay đổi có thể ảnh hưởng latency/tài nguyên | Lặp workload đại diện và so baseline |
| Quan sát rollout | Xác nhận hành vi trong tải thực | Thời gian, lỗi, tài nguyên, chất lượng và commit |

Không cần mỗi thay đổi chú thích chạy một cluster lớn. Ngược lại, đổi connector hoặc chiến lược ghi không thể chỉ dựa vào fixture DataFrame trong bộ nhớ.

Runner CI dùng máy chia sẻ có thể phù hợp phát hiện hồi quy rất lớn nhưng không đủ ổn định để gate chênh lệch vài phần trăm. Đo nhiễu baseline của môi trường trước khi đặt một gate chặt.

Một bài kiểm tra logic không nên assert “fixture này phải chạy dưới 0,1 giây” trên mọi máy. Chi phí khởi động JVM và tải nền không phải semantics cần bảo vệ. Chỉ đặt timeout tổng hợp lý để tránh treo, với mục đích và phạm vi riêng.

### 11.2. Artifact kết quả cần đủ để người khác đánh giá

Lưu một báo cáo có các nhóm thông tin:

~~~text
Experiment
  - baseline/candidate artifact và cấu hình
  - dataset snapshot, profile và query parameters
  - runtime/dependency và tài nguyên thực cấp

Trials
  - thứ tự, trạng thái, elapsed, cache/warm-up policy
  - application/query/stage IDs
  - output URI, validation và commit status
  - link đến event log/metric/diagnostic phù hợp

Analysis
  - quy tắc tóm tắt, dữ liệu thô và độ dao động
  - kế hoạch và thay đổi cơ chế đã quan sát
  - thời gian, tài nguyên, lỗi và giới hạn diễn giải

Decision
  - pass / regression / inconclusive
  - lý do theo chính sách đã chốt
  - phạm vi triển khai và điều kiện quay về
~~~

Đây là cấu trúc báo cáo, không phải dữ kiện đã thu. Khi chưa có metrics hoặc chưa validate, viết rõ missing/not-run; không điền 0 vào ô chưa đo.

Giữ log theo chính sách truy cập và thời gian lưu của dự án. Không nhúng secret, token hay toàn bộ bản ghi nhạy cảm trong artifact benchmark.

### 11.3. Baseline phải được quản lý như một phiên bản

Không tự thay baseline bằng candidate sau mỗi lượt “đạt” mà không giữ lịch sử. Cách đó có thể làm các suy giảm nhỏ tích lũy qua nhiều lần thay đổi.

Khi cần đổi baseline do runtime, hạ tầng hoặc dữ liệu chuẩn mới:

1. Ghi lý do và phiên bản baseline mới.
2. Chạy phép so sánh cầu nối trong phạm vi có thể để hiểu chênh lệch.
3. Giữ kết quả cũ để theo dõi dài hạn.
4. Cập nhật threshold bằng bằng chứng về mục tiêu và nhiễu, không để che một lần thất bại.

Một threshold được nới sau khi nhìn candidate cần được giải thích công khai trong quy trình dự án. Không dùng “môi trường hơi chậm” làm lý do mặc định bỏ qua gate.

### 11.4. Điều tra lại có giới hạn

Nếu trial bị lỗi hạ tầng đã xác minh, có thể chạy lại theo chính sách. Nhưng giữ nguyên trial cũ, lý do và số lần chạy lại.

Không retry benchmark cho đến khi có một lần PASS rồi bỏ các lần còn lại. Nếu candidate thường thất bại hoặc chỉ thỉnh thoảng rất nhanh, đó là thông tin về độ ổn định cần được báo.

Nếu tín hiệu không rõ, phân loại inconclusive và xác định bước tiếp theo: môi trường riêng hơn, thêm trial, profile dữ liệu, hoặc đối chiếu plan/metric ở phần gây khác biệt. Không buộc hệ thống chỉ có PASS/FAIL rồi giấu tình trạng thiếu bằng chứng.

### 11.5. Rollout xác nhận điều kiện thật

Sau khi benchmark đạt, triển khai theo phạm vi dự án và đối chiếu batch thực thích hợp. Theo dõi cả các tác vụ liên quan: một job dùng nhiều tài nguyên hơn có thể làm downstream hoặc job cùng cluster chậm.

Tách regression do mã khỏi thay đổi đầu vào khi chẩn đoán, nhưng vẫn bảo vệ mục tiêu người dùng. Một job chậm vì dữ liệu tăng hợp lệ có thể cần capacity hoặc tối ưu mới, dù đó không phải lỗi của commit gần nhất.

Một phép viết lại giữ đúng tập hàng không tự bảo đảm retry idempotent hoặc công bố nhiều bảng nguyên tử. Các hợp đồng vận hành đó cần được kiểm tra như phần riêng của pipeline.

## 12. Đọc một báo cáo benchmark theo thứ tự có ích

Khi nhận kết luận “candidate nhanh hơn 20%”, hãy kiểm tra theo trình tự:

1. **Cùng công việc:** snapshot, tham số, terminal action và kết quả có tương đương?
2. **Dữ liệu có đại diện:** profile có giữ selectivity, join, skew và layout liên quan?
3. **Điều kiện có thể so:** runtime, tài nguyên, cache, tải nền và scope?
4. **Số đo có đủ:** trial thô, trạng thái, thứ tự và độ dao động?
5. **Cách tính đúng:** phần trăm, speedup, median/mean và đơn vị?
6. **Cơ chế hợp lý:** plan và metric có hỗ trợ giả thuyết?
7. **Đánh đổi rõ:** memory, spill, retry, cost, file layout và các workload khác?
8. **Quyết định có phạm vi:** gate nào đạt, case nào chưa rõ, rollout áp dụng ở đâu?

Không cần mọi cải thiện đều phải có một thay đổi tên operator. Code generation, biểu diễn hoặc I/O có thể thay đổi mà cây kế hoạch khái quát giống nhau. Tuy nhiên, khi chưa giải thích được chênh lệch, mức tin cậy và phạm vi kết luận phải phản ánh điều đó.

Một mẫu câu kết luận tốt:

> Trên snapshot X và môi trường Y, candidate giữ đúng kết quả đã đối chiếu. Theo N trial với chính sách cache Z, median action ghi giảm A%, trong khi tài nguyên B thay đổi C%. Case cao điểm đạt thời hạn; case lệch cần thêm dữ kiện. Kết luận áp dụng cho phạm vi workload đã đo.

Các ký hiệu ở trên phải được thay bằng dữ kiện thật, không tự điền số đẹp. Nếu chưa có case cao điểm hoặc đối chiếu kết quả, nêu thiếu sót đó trước khi quyết định mở rộng.

## 13. Những phép đo dễ gây kết luận sai

| Mẫu kết luận | Vấn đề | Cách sửa |
|---|---|---|
| “Dựng DataFrame nhanh hơn nên job nhanh hơn” | Chưa thực thi action đầy đủ | Đo action tiêu thụ đầu ra cần thiết |
| “B chạy sau nhanh hơn A” | Cache, warm-up hoặc tải nền | Lịch thử cân bằng và chính sách trạng thái rõ |
| “1% dữ liệu đủ vì schema giống” | Mất ngưỡng join, skew hoặc layout | Đối chiếu profile và các mức quy mô liên quan |
| “Count và tổng tiền giống nên dữ liệu bằng nhau” | Có thể đổi sai bù trừ | So sánh thêm khóa/nhóm/multiset theo hợp đồng |
| “Hai file hash khác nên candidate sai” | Encoding/metadata/chia file khác | So dữ liệu logic |
| “Chỉ báo các lần thành công” | Che độ ổn định và timeout | Giữ mọi trial cùng trạng thái |
| “Spill thấp hơn nên chắc tốt hơn” | Có thể tăng memory/OOM hoặc chậm hơn | Xem toàn action và tài nguyên |
| “Task p95 giảm nên job p95 giảm” | Hai cấp phân bố khác nhau | Đo từng đại lượng đúng cấp |
| “Tổng core runtime là tiền phải trả” | Mô hình tính giá có thể khác | Dùng dữ liệu tài nguyên/billing thích hợp |
| “Plan đổi nên chặn hồi quy” | Đổi kế hoạch có thể là cải thiện | Dùng plan diff để chẩn đoán |
| “Chênh 1% là chắc nhanh hơn” | Có thể nằm trong nhiễu | Đánh giá độ dao động và mức cần phát hiện |
| “Nới threshold rồi đạt” | Chính sách bị điều chỉnh theo kết quả | Giữ lịch sử và lý do dựa trên bằng chứng |

Không loại bỏ mọi phép đo đơn giản. Một stopwatch có scope đúng vẫn có ích. Điều cần tránh là rút kết luận vượt quá thông tin nó cung cấp.

## 14. Bài tập thực hành

Các bài sau độc lập. S135 chỉ phục vụ những câu hỏi được nêu; các bảng trial là **số giả định để tập phân tích**.

### Bài 1 — Candidate đổi loại join

Giữ toàn bộ fixture S135 và các filter, nhưng candidate đổi left join thành inner join. Candidate chạy nhanh hơn trên một phép thử.

1. Tính kết quả mart mới.
2. Tính số đơn và tổng net.
3. Có thể chấp nhận như một tối ưu của cùng hợp đồng không?

### Bài 2 — Tổng kiểm soát chưa đủ

Hai đầu ra độc lập, mỗi bên có hai hàng và tổng amount=100.00:

~~~text
Baseline:  (K1, 40.00), (K2, 60.00)
Candidate: (K1, 50.00), (K2, 50.00)
~~~

Count và SUM có phát hiện lỗi không? Nêu một phép đối chiếu phù hợp.

### Bài 3 — Tính mức thay đổi

Năm cặp trial có thời gian:

| Cặp | Baseline, giây | Candidate, giây |
|---|---:|---:|
| 1 | 100 | 90 |
| 2 | 104 | 94 |
| 3 | 96 | 86 |
| 4 | 102 | 92 |
| 5 | 98 | 88 |

Tính median, mức giảm theo hai median và speedup. Có thể dùng năm điểm để tuyên bố p95 production giảm đúng 10% không?

### Bài 4 — Áp dụng gate kết hợp

Dùng chính sách giả định: gắn cờ khi median tăng **hơn 5% và hơn 3 giây**, ngoài các gate correctness/thời hạn riêng.

Xét ba ca:

| Ca | Baseline | Candidate |
|---|---:|---:|
| G1 | 100 giây | 107 giây |
| G2 | 2 giây | 2,3 giây |
| G3 | 100 giây | 105 giây |

Ca nào kích hoạt điều kiện kết hợp? Nếu G3 có thời hạn cứng 104 giây thì đánh giá thêm thế nào?

### Bài 5 — Mẫu dữ liệu làm đổi join

Sample 1% có dimension 4 MiB, khóa nóng biến mất và mọi file đều nằm trên local disk. Snapshot thật có dimension 400 MiB, một khóa chiếm 35% hàng và dữ liệu nằm trên storage ngoài.

Liệt kê những lý do không được nhân thời gian sample với 100 để dự báo job thật. Đề xuất các profile và ca cần bổ sung.

### Bài 6 — Trial thất bại

Candidate có năm lượt được nộp: bốn lượt thành công trong 80 giây, một lượt timeout sau 300 giây. Baseline có năm lượt thành công, mỗi lượt 100 giây.

Một báo cáo chỉ tính median các lượt thành công rồi kết luận “candidate đạt mọi yêu cầu vì nhanh hơn 20%”.

Chỉ ra phần thông tin bị bỏ và cách quyết định phù hợp hơn. Không tự gán thời gian hoàn tất 300 giây cho lượt timeout.

### Bài 7 — Sai scope đo

Baseline đọc snapshot, tính đủ cột rồi ghi Parquet. Candidate chỉ count trên DataFrame đã cache. Các số đo là 120 giây và 5 giây.

Vì sao tỷ lệ 24 lần không chứng minh candidate nhanh hơn trong cùng job? Thiết kế lại scope và điều kiện tối thiểu.

### Bài 8 — Cùng kết quả, khác tài nguyên

Giả định hai phương án đã có dữ kiện đủ tin cậy và cùng kết quả:

| Đại lượng | A | B |
|---|---:|---:|
| Thời gian toàn action | 200 giây | 160 giây |
| Tài nguyên tính tiền theo đơn vị đã xác định | 10 đơn vị | 13 đơn vị |

Tính mức giảm thời gian và thay đổi tài nguyên tính tiền. Hãy nêu hai mục tiêu workload có thể dẫn đến hai quyết định khác nhau.

## 15. Đáp án và hướng tự đối chiếu

### Bài 1

Inner join loại E05 với customer_id null và E08 với C9 không có dimension. Kết quả còn:

| order_date | region | order_count | net_total |
|---|---|---:|---:|
| 2026-11-01 | north | 2 | 150.00 |
| 2026-11-02 | south | 1 | 75.00 |

Tổng có ba đơn, net=225.00, ít hơn hợp đồng 2 đơn và 55.00. Không chấp nhận như tối ưu cùng yêu cầu. Nếu nghiệp vụ thật sự đổi chính sách giữ hàng không khớp, đó là thay đổi chức năng cần expected và đánh giá riêng.

### Bài 2

Count vẫn là hai và tổng vẫn là 100.00 nên hai kiểm tra ấy không phát hiện thay đổi. So theo khóa và amount, hoặc dùng multiset đầy đủ với schema phù hợp, sẽ phát hiện cả hai hàng khác.

Có thể bổ sung các invariant nhưng không gọi fingerprint hay một vài tổng kiểm soát là chứng minh tuyệt đối khi chúng chỉ là tín hiệu.

### Bài 3

Median baseline=100 giây, candidate=90 giây; mức giảm 10%, speedup≈1,11 lần.

Không suy ra p95 production giảm đúng 10%. Mẫu nhỏ chỉ có năm trial giả định, chưa đại diện phân bố đuôi production; percentile job cũng khác percentile task.

### Bài 4

- G1: tăng 7% và 7 giây, vượt cả hai ngưỡng nên gắn cờ.
- G2: tăng 15% nhưng 0,3 giây, chưa vượt ngưỡng tuyệt đối; không kích hoạt điều kiện kết hợp.
- G3: tăng đúng 5%, không phải hơn 5%; không kích hoạt điều kiện kết hợp dù tăng 5 giây.

Nếu G3 cần hoàn tất không quá 104 giây, candidate 105 giây vi phạm thời hạn riêng. Gate tương đối đạt không xóa gate tuyệt đối.

Ví dụ cho thấy cần viết rõ toán tử > hay >= và chính sách ở ranh giới. Không thay nó sau khi nhìn dữ liệu.

### Bài 5

Dimension có thể đổi từ broadcast sang shuffled join; khóa nóng và phân bố partition đổi; file/storage và metadata khác; throughput, cache, bộ nhớ và spill có thể vượt điểm chuyển. Dung lượng tăng không chỉ nhân số hàng.

Bổ sung profile kích thước sau lọc, cardinality/skew, tỷ lệ khớp, độ rộng hàng, số/kích thước file, layout và storage. Thử workload điển hình, cao điểm và lệch trên môi trường thích hợp, rồi giữ giới hạn diễn giải của mỗi ca.

Không cần làm dữ liệu tổng hợp y hệt mọi hàng production; cần giữ các tính chất quyết định câu hỏi đo.

### Bài 6

Median của các lượt thành công là 80 giây, nhưng đó là **median có điều kiện trên thành công**, đã loại mất tín hiệu timeout. Chưa thể kết luận đạt mọi yêu cầu.

Giữ năm trial, báo tỷ lệ/trạng thái hoàn tất, timeout và diagnostic. Điều tra nguyên nhân liên quan candidate hay môi trường; áp chính sách reliability và thời hạn đã định. Một quan sát chưa hoàn tất sau 300 giây không có thời gian hoàn tất bằng 300 giây, và không được nhập 0.

Nếu lỗi hạ tầng được xác minh cần chạy lại, giữ bản ghi cũ và lý do. Không retry đến khi có đủ năm lần đẹp rồi xóa dấu vết.

### Bài 7

Hai phía khác terminal action và trạng thái nguồn. count có thể không tính các cột cần ghi; cache bỏ qua một phần đọc/tính. Tỷ lệ 120/5=24 chỉ mô tả hai công việc đã nêu, không phải cùng job.

Thiết kế lại: cùng snapshot, query semantics, tài nguyên, runtime, phạm vi thời gian, cache policy và cùng ghi Parquet với cấu hình/đích thử nghiệm tương đương. Mỗi trial dùng output mới, validate ngoài cửa sổ đo theo cùng quy tắc và giữ dữ liệu thô nhiều lượt.

Nếu muốn nghiên cứu riêng truy vấn trên cache, đặt scope đó cho cả hai và giới hạn kết luận tương ứng.

### Bài 8

Thời gian giảm (200−160)/200=20%. Tài nguyên tính tiền tăng (13−10)/10=30%.

Workload có hạn chót chặt có thể chấp nhận tăng tài nguyên để hoàn tất sớm nếu các điều kiện khác đạt. Workload nền ưu tiên chi phí có thể giữ A hoặc tìm phương án khác. Không có quyết định chung chỉ từ một phần trăm nhanh hơn.

Đại lượng “đơn vị tính tiền” ở đây đã được giả định xác định; trong thử nghiệm thật phải lấy đúng mô hình nền tảng, không thay bằng task runtime rồi gọi cùng tên.

## 16. Quy trình áp dụng ngắn gọn cho một thay đổi Spark

1. Viết câu hỏi, baseline/candidate và điều kiện chấp nhận trước.
2. Kiểm tra semantics trên fixture với expected độc lập, gồm ca biên liên quan.
3. Chọn snapshot/workload đại diện và lưu profile/manifest.
4. Chốt scope, terminal action, tài nguyên, cache/warm-up và lịch trial.
5. Chạy các trial theo thiết kế, giữ mọi trạng thái và diagnostic.
6. Đối chiếu kết quả, kế hoạch và metric, rồi tóm tắt theo quy tắc đã định.
7. Phân loại pass, regression hoặc inconclusive; ghi rõ đánh đổi và giới hạn.
8. Triển khai theo phạm vi có bằng chứng, theo dõi batch thật và giữ baseline lịch sử.

Một kết luận hiệu năng tốt có thể được người khác tái hiện và phản biện. Nó nói rõ công việc nào đã được làm, dữ liệu và điều kiện nào đã dùng, bằng chứng nào hỗ trợ quyết định và phần nào còn chưa được chứng minh.
