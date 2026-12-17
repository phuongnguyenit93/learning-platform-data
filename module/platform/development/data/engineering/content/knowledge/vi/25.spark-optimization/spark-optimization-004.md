# Nhận diện data skew, hot key và task kéo dài

## 1. Mục tiêu và phạm vi

Một luồng Spark có thể đã chia dữ liệu thành hàng trăm partition nhưng vẫn chậm ở vài task cuối. Để xử lý đúng, kỹ sư dữ liệu cần xác định phần công việc nào bị dồn lại, khóa nào tạo ra sự tập trung đó và liệu dữ liệu có thật sự là nguyên nhân.

Trong bài này, bạn sẽ học cách:

- Phân biệt data skew, hot key và task kéo dài.
- Đọc phân bố thời gian, số bản ghi, byte và spill theo task.
- Kiểm tra tần suất khóa và phân bố partition bằng PySpark.
- Phân biệt lệch do số dòng, độ rộng bản ghi, chi phí tính toán và số cặp join.
- Lập một kết luận chẩn đoán có bằng chứng trước khi đổi cấu hình hoặc thuật toán.

Bài đặt trong phạm vi Data Engineering: đọc dữ liệu theo lô, join, tổng hợp và chuẩn bị đầu ra cho kho dữ liệu hoặc lakehouse. Các nguyên tắc theo dõi hữu ích với nhiều luồng, nhưng ví dụ không mô phỏng trạng thái của Structured Streaming.

Ví dụ dùng **Spark/PySpark 3.5.10, Python 3.10, JDK 17**, theo mô hình PySpark cổ điển. Mọi dữ liệu, bảng số đo minh họa và tình huống trong bài đều **tự tạo để giảng dạy**. Các đoạn mã chưa được thực thi trong quá trình biên soạn; bài không đưa ra kết quả benchmark đã đo.

## 2. Ba khái niệm cần tách riêng

**Data skew** là tình trạng lượng dữ liệu hoặc lượng công việc phân bố không đều giữa các đơn vị xử lý. Trong Spark, có thể nhìn thấy sự lệch ở input partition, shuffle partition, nhóm xử lý hoặc đầu ra join.

**Hot key** là một giá trị khóa có tần suất hoặc chi phí xử lý nổi trội. Nó là một nguyên nhân có thể tạo skew khi phép toán yêu cầu đưa cùng khóa về cùng nơi.

**Task kéo dài**, thường gọi là straggler, là một task chạy lâu hơn phần lớn các task tương đương trong cùng stage. Đây là dấu hiệu cần điều tra, chưa phải kết luận rằng có hot key.

| Quan sát | Có thể suy ra | Chưa thể suy ra |
|---|---|---|
| Một khóa chiếm 90% số dòng | Phân bố khóa rất tập trung | Mọi phép toán trên dữ liệu đều chậm vì khóa đó |
| Một task đọc gấp 40 lần byte trung vị | Có lệch tải dữ liệu của stage | Nguyên nhân chắc chắn là một khóa cụ thể |
| Một task chậm nhưng byte và số dòng bình thường | Có lệch về thời gian hoặc môi trường | Tăng số shuffle partition sẽ sửa được |
| Nhiều task có byte lớn như nhau | Công việc nặng tương đối đồng đều | Có skew nghiêm trọng giữa các task |
| Một executor liên tục có task chậm | Cần kiểm tra executor và nút máy | Dữ liệu của mọi task đó có cùng hot key |

Một nguồn có khóa rất lệch vẫn có thể được quét và lọc khá đều nếu các file đầu vào được chia tốt. Hot key chỉ tác động trực tiếp đến phân bố khi khóa đó liên quan đến cách partition hoặc trạng thái của phép toán.

## 3. Vì sao skew làm kéo dài thời gian cuối stage?

Một task thông thường xử lý một partition của stage. Task không tự chia công việc đang chạy thành nhiều task chỉ vì các executor khác đã rảnh.

```mermaid
flowchart LR
    I[Dữ liệu đầu vào] --> H[Shuffle theo khóa]
    H --> P1[Partition nhỏ]
    H --> P2[Partition nhỏ]
    H --> P3[Partition rất lớn chứa hot key]
    P1 --> F1[Hoàn thành sớm]
    P2 --> F2[Hoàn thành sớm]
    P3 --> T[Task kéo dài]
    T --> S[Stage mới kết thúc]
```

Nếu các task cần thiết khác đã hoàn thành, task lớn cuối cùng giữ lại phần đuôi của stage và có thể chặn công việc phụ thuộc phía sau. Thêm executor khi chỉ còn một task không tự chia partition ấy.

Có hai yếu tố khác cần giữ trong mô hình:

- Khi số partition nhiều hơn số slot xử lý đồng thời, stage chạy qua nhiều lượt task. Thời gian stage chịu cả thời gian chờ lẫn thời gian thực thi.
- Retry, thiếu tài nguyên, khởi động executor hoặc chờ shuffle có thể kéo dài stage mà không xuất phát từ lệch số dòng.

Vì vậy, không cộng tất cả thời gian task rồi gọi đó là thời gian thực của stage. Tổng thời gian task phản ánh lượng tài nguyên đã dùng theo thời gian; thời gian stage phản ánh đường đi thực tế và mức song song.

## 4. Các dạng lệch thường gặp trong luồng dữ liệu

| Dạng lệch | Ví dụ trong Data Engineering | Dữ liệu cần xem |
|---|---|---|
| Lệch số dòng theo khóa | Mã khách hàng mặc định chiếm phần lớn sự kiện | Tần suất khóa, số dòng mỗi shuffle partition |
| Lệch byte | Một số dòng chứa JSON hoặc mảng lớn | Byte đọc, độ dài payload, độ rộng dòng |
| Lệch nhóm | Một phiên hoặc thiết bị có lịch sử quá dài | Kích thước nhóm lớn nhất, trạng thái nhóm |
| Lệch chi phí tính toán | Regex, giải nén, parse hoặc UDF khó ở vài bản ghi | Thời gian CPU, mẫu đầu vào, độ phức tạp |
| Lệch số cặp join | Một khóa lặp nhiều lần ở cả hai phía | Tần suất hai phía và số dòng đầu ra |
| Lệch file đầu vào | Một file rất lớn khó chia nhỏ | File, định dạng, compression, input task |
| Lệch môi trường | Disk chậm, GC, mạng hoặc executor quá tải | Log, executor, fetch wait và tài nguyên máy |

Các dạng này có thể cộng hưởng. Một khóa nhiều dòng, mỗi dòng rộng, join với nhiều bản ghi phía phải sẽ tạo ra tải lớn hơn điều mà một bảng đếm khóa đơn giản thể hiện.

Không đặt mọi trường hợp vào nhãn “skew” rồi dùng cùng một cách sửa. Điều cần biết là **đơn vị công việc nào quá lớn và vì sao nó lớn**.

## 5. Đọc Spark UI theo chuỗi truy vấn, stage và task

Bắt đầu từ truy vấn hoặc job chậm, tìm stage giữ phần đuôi, rồi mở phân bố task của stage ấy. Đối chiếu với toán tử SQL như scan, exchange, join, aggregate hay window.

Spark UI cung cấp thời gian task, GC, shuffle read, fetch wait, spill và các chỉ số thực thi liên quan. Xem [hướng dẫn Spark Web UI](https://spark.apache.org/docs/3.5.10/web-ui.html).

Một quy trình đọc có mục đích:

1. Xác định execution và lần chạy đang điều tra; tránh lấy số từ hai phiên dữ liệu khác nhau.
2. Tìm stage có nhiều task hoàn thành nhưng còn một số ít task chạy lâu.
3. So task chậm với các task tương đương: thời gian, bản ghi, byte, spill, GC và fetch wait.
4. Kiểm tra task chậm có cùng partition qua các attempt hay thường xuất hiện trên cùng executor.
5. Quay về kế hoạch và khóa của toán tử tạo stage.

Task index hoặc partition id không phải business key. Thấy task 17 chậm không có nghĩa khóa có giá trị 17 bị lệch. Cần truy vấn dữ liệu hoặc suy luận phân vùng để nối hai bằng chứng.

Cũng cần phân biệt:

- **Task chưa được chạy:** có thể đang thiếu slot hoặc tài nguyên.
- **Task đã chạy nhưng chưa xong:** cần xem thời gian thực thi, dữ liệu và chờ đợi.
- **Task được chạy lại:** kiểm tra attempt, lỗi và ảnh hưởng của retry.

Chỉ nhìn thanh tiến độ “199/200” không đủ để quyết định tăng bộ nhớ hoặc bật một tính năng tối ưu.

## 6. Dùng phân bố thay vì chỉ nhìn trung bình

Các số liệu tối thiểu nên ghi cho một stage gồm số task, trung vị, giá trị lớn nhất và một vài phân vị cao của thời gian và lượng dữ liệu. Với ít task, cách tính phân vị có thể khác giữa công cụ; ghi rõ định nghĩa khi cần so sánh chính xác.

Hai tỷ lệ gợi ý:

```text
tỷ lệ thời gian đuôi = thời gian task lớn nhất / trung vị thời gian task

tỷ lệ byte đuôi = byte task lớn nhất / trung vị byte các task
```

Đây là chỉ số điều tra do người vận hành chọn, không phải tiêu chuẩn chẩn đoán bắt buộc của Spark. Nếu trung vị bằng 0, không dùng phép chia như một con số hữu hạn; hãy báo số partition rỗng và các giá trị tuyệt đối.

Ví dụ số đo **giả lập**, không phải kết quả lab:

| Task | Thời gian (giây) | Shuffle read (MiB) |
|---:|---:|---:|
| 0 | 8 | 20 |
| 1 | 9 | 21 |
| 2 | 10 | 22 |
| 3 | 10 | 23 |
| 4 | 11 | 24 |
| 5 | 12 | 25 |
| 6 | 13 | 26 |
| 7 | 240 | 1.024 |

Từ bảng:

- Thời gian trung vị là `(10 + 11) / 2 = 10,5` giây.
- Thời gian lớn nhất gấp khoảng `240 / 10,5 = 22,86` lần trung vị.
- Byte trung vị là `(23 + 24) / 2 = 23,5` MiB.
- Byte lớn nhất gấp khoảng `1.024 / 23,5 = 43,57` lần trung vị.
- Thời gian trung bình là `313 / 8 = 39,125` giây, che khuất sự khác biệt giữa đa số task và task cuối.

Lượng shuffle và thời gian đều tập trung ở task 7 nên **nghi ngờ lệch dữ liệu** là hợp lý. Chưa có bằng chứng khóa nào gây ra lệch, cũng chưa biết phần nào của 240 giây là đọc, tính, spill hoặc chờ.

Nếu task 7 chỉ đọc 24 MiB như các task khác, nhưng mất 240 giây trên một executor có GC kéo dài, hướng điều tra sẽ khác. Giữ dữ kiện và kết luận tách biệt.

## 7. Tạo fixture có một hot key rõ ràng

Khởi tạo phiên lab riêng. Nếu môi trường đã cung cấp `spark`, dùng phiên đó và chỉ thay các cấu hình lab khi bạn kiểm soát được phạm vi ảnh hưởng.

```python
from pyspark.sql import SparkSession, functions as F

spark = (
    SparkSession.builder
    .master("local[4]")  # Chỉ cho thực hành trên một máy.
    .appName("identify-data-skew")
    .config("spark.sql.shuffle.partitions", "8")
    .config("spark.sql.adaptive.enabled", "false")
    .getOrCreate()
)

N = 1_000_000
HOT_ROWS = 900_000

events = (
    spark.range(0, N, 1, numPartitions=10)
    .withColumn(
        "customer_id",
        F.when(F.col("id") < HOT_ROWS, F.lit(0))
         .otherwise((F.col("id") % 100) + 1)
         .cast("int")
    )
    .withColumn(
        "amount_cents",
        ((F.col("id") % 100) + 1).cast("long")
    )
    .withColumn("payload", F.repeat(F.lit("x"), 128))
)
```

AQE được tắt **chỉ để bài thực hành phân bố partition dễ đối chiếu**. Đây không phải lời khuyên tắt AQE trong vận hành.

Fixture được sinh trong Spark bằng `range`, không tạo danh sách một triệu dòng trong Python. Các bất biến của dữ liệu tự tạo:

| Đại lượng | Kỳ vọng |
|---|---:|
| Tổng số dòng | 1.000.000 |
| Dòng có `customer_id = 0` | 900.000 |
| Tỷ trọng khóa 0 | 90% |
| Các khóa còn lại | 1 đến 100 |
| Số dòng mỗi khóa 1–100 | 1.000 |
| Số khóa phân biệt | 101 |
| Tổng `amount_cents` | 50.500.000 |
| Tổng tiền ở khóa 0 | 45.450.000 |
| Tổng tiền ở khóa 1–100 | 5.050.000 |

Số tiền là cent giả lập. Trong mỗi 100 id liên tiếp, `amount_cents` chạy từ 1 đến 100, tổng 5.050. Toàn bộ nguồn có 10.000 chu kỳ; vùng hot có 9.000 chu kỳ. Với khóa lạnh k, mọi dòng có số tiền k nên tổng là `1.000 × k`.

Một triệu dòng có thể chạy nhanh trên máy thực hành. Fixture dùng để nhìn **hình dạng phân bố**, không bảo đảm tạo ra task kéo dài, spill hoặc OOM. Không thêm `sleep` hay cố gây lỗi bộ nhớ để tạo một benchmark giả.

## 8. Đo tần suất khóa mà không thu chi tiết về driver

Đầu tiên lấy một dòng kiểm soát nguồn, rồi tổng hợp phân tán theo khóa:

```python
source_control = events.agg(
    F.count("*").alias("row_count"),
    F.sum("amount_cents").alias("total_cents")
).first()

assert source_control["row_count"] == 1_000_000
assert source_control["total_cents"] == 50_500_000

key_counts = (
    events
    .groupBy("customer_id")
    .agg(F.count("*").alias("n"))
)

key_profile = key_counts.withColumn(
    "share",
    F.col("n") / F.lit(source_control["row_count"])
)

top_keys = (
    key_profile
    .orderBy(F.desc("n"), F.asc("customer_id"))
    .limit(10)
    .collect()
)

assert top_keys[0]["customer_id"] == 0
assert top_keys[0]["n"] == 900_000
```

Driver nhận mười dòng báo cáo hẹp. Việc tính `key_counts` vẫn có thể cần đọc và shuffle nhiều dữ liệu; đầu ra chẩn đoán nhỏ không làm truy vấn chẩn đoán miễn phí.

Các dòng đầu kỳ vọng:

| customer_id | n | share |
|---:|---:|---:|
| 0 | 900.000 | 0,9 |
| 1 | 1.000 | 0,001 |
| 2 | 1.000 | 0,001 |
| 3 | 1.000 | 0,001 |

Có thể lấy thêm một dòng tóm tắt phân bố:

```python
key_control = key_counts.agg(
    F.count("*").alias("key_count"),
    F.min("n").alias("min_rows_per_key"),
    F.max("n").alias("max_rows_per_key"),
    F.sum("n").alias("all_rows")
).first()

assert key_control["key_count"] == 101
assert key_control["min_rows_per_key"] == 1_000
assert key_control["max_rows_per_key"] == 900_000
assert key_control["all_rows"] == 1_000_000
```

Số lượng khóa phân biệt cao không đồng nghĩa phân bố đều. Fixture có 101 khóa nhưng chỉ một khóa đã chiếm 90% dữ liệu.

Với nguồn thật, nên đo đúng khóa của toán tử nghi ngờ. Nếu join theo `(tenant_id, customer_id)`, kiểm tra chỉ `customer_id` có thể bỏ qua hoặc phóng đại sự lệch. Nếu khóa đã qua chuẩn hóa, cast hoặc ghép giá trị mặc định, đo trên biểu thức thực sự dùng để shuffle.

Tỷ trọng top-1 và top-k hữu ích, nhưng cần đặt cạnh khối lượng tuyệt đối. Một khóa chiếm 90% của 100 dòng khác với 90% của 10 tỷ dòng.

## 9. So sánh partition trước và sau shuffle theo khóa

Đếm số dòng của partition hiện tại:

```python
source_partition_counts = (
    events
    .select(F.spark_partition_id().alias("partition_id"))
    .groupBy("partition_id")
    .agg(F.count("*").alias("n"))
)

source_partition_rows = (
    source_partition_counts
    .orderBy("partition_id")
    .collect()
)
```

Trong fixture `range` có 10 partition đầu vào, mỗi partition chứa 100.000 id. Dòng được chia đều ở nguồn mặc dù phân bố khóa rất lệch. Đây là ví dụ quan trọng: **lệch khóa và lệch partition ở một thời điểm không phải cùng một phép đo**.

Sau đó ép chia theo khóa cho mục đích quan sát:

```python
by_customer = events.repartition(8, "customer_id")

observed_partition_counts = (
    by_customer
    .select(F.spark_partition_id().alias("partition_id"))
    .groupBy("partition_id")
    .agg(F.count("*").alias("n"))
)

# Bổ sung partition rỗng để mẫu số luôn là 8 trong phép đối chiếu lab.
all_partition_ids = spark.range(0, 8).select(
    F.col("id").cast("int").alias("partition_id")
)

partition_profile = (
    all_partition_ids
    .join(observed_partition_counts, "partition_id", "left")
    .fillna({"n": 0})
)

partition_rows = partition_profile.orderBy("partition_id").collect()

assert len(partition_rows) == 8
assert sum(row["n"] for row in partition_rows) == 1_000_000
assert max(row["n"] for row in partition_rows) >= 900_000
```

`repartition(8, "customer_id")` dùng phân vùng hash theo biểu thức khóa. Các dòng có cùng khóa đi cùng partition đích, nên toàn bộ 900.000 dòng khóa 0 nằm trong một partition. Các khóa lạnh có thể cùng rơi vào partition ấy. Xem [tài liệu DataFrame.repartition](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.repartition.html).

Không dự đoán partition nào nhận khóa 0 và không kỳ vọng mỗi partition còn lại có số dòng bằng nhau. Hash không bảo đảm chia đều số khóa, càng không bảo đảm chia đều số bản ghi khi tần suất khóa khác nhau.

Trung bình theo 8 partition là 125.000 dòng. Partition lớn nhất ít nhất 900.000 dòng, nên tỷ lệ lớn nhất/trung bình ít nhất là `900.000 / 125.000 = 7,2`. Đây là giới hạn suy ra từ fixture, không phải thời gian task đã đo.

`spark_partition_id()` phụ thuộc phân vùng và lập lịch, không phải định danh dữ liệu ổn định. Chỉ dùng để chẩn đoán tại vị trí cụ thể trong kế hoạch. Xem [tài liệu spark_partition_id](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.functions.spark_partition_id.html).

Truy vấn đếm partition tự tạo thêm bước tổng hợp để báo cáo. Task của bước báo cáo này không nhất thiết là các task đang được chẩn đoán. Khi mở UI, đối chiếu đúng exchange và stage tạo phân bố cần xem.

### Vì sao tăng từ 8 lên 80 partition chưa chia được hot key?

Thay số partition làm thay đổi số đích hash. Nếu vẫn phân vùng chỉ theo `customer_id`, mọi dòng khóa 0 vẫn phải vào một đích. Nhiều partition hơn có thể giúp các khóa khác, nhưng không tự chia 900.000 dòng của khóa 0.

`events.repartition(80)` không chỉ định khóa có thể chia lại dòng trước một phép toán. Tuy nhiên, một join hoặc groupBy theo `customer_id` sau đó có thể tạo exchange theo khóa và dồn khóa 0 trở lại. Luôn nhìn đến partition của toán tử gây nghẽn, không dừng ở số partition của bước trung gian.

## 10. Số dòng đều vẫn có thể lệch byte

Một bản ghi có payload lớn có thể tốn truyền, parse và bộ nhớ hơn nhiều bản ghi hẹp. Fixture độc lập sau chỉ để minh họa độ rộng, không cộng dồn vào `events`:

```python
wide_events = (
    spark.range(0, 50_000, 1, numPartitions=4)
    .withColumn(
        "customer_id",
        (F.col("id") % 100).cast("int")
    )
    .withColumn(
        "payload",
        F.when(
            F.col("customer_id") == 0,
            F.repeat(F.lit("y"), 4096)
        ).otherwise(F.repeat(F.lit("y"), 16))
    )
)

width_profile = (
    wide_events
    .withColumn(
        "payload_utf8_bytes",
        F.length(F.encode("payload", "UTF-8"))
    )
    .groupBy("customer_id")
    .agg(
        F.count("*").alias("n"),
        F.sum("payload_utf8_bytes").alias("payload_bytes")
    )
)

width_preview = (
    width_profile
    .orderBy(F.desc("payload_bytes"), F.asc("customer_id"))
    .limit(5)
    .collect()
)
```

Tất cả 100 khóa có 500 dòng. Tuy nhiên:

- Khóa 0 có `500 × 4.096 = 2.048.000` byte payload UTF-8.
- Mỗi khóa khác có `500 × 16 = 8.000` byte payload UTF-8.
- Tỷ lệ byte payload khóa 0 so với mỗi khóa khác là 256 lần.

Phép đo này chỉ tính nội dung cột payload sau mã hóa UTF-8, không phải shuffle byte, kích thước Parquet hay bộ nhớ đỉnh. Chuỗi lặp còn nén rất tốt. Không suy ra lượng shuffle thực tế bằng cách lấy các số này làm kích thước bản ghi Spark.

Trong nguồn thật, có thể quan sát thêm độ dài mảng, số trường lồng nhau, dữ liệu binary hoặc kích thước tài liệu. Chọn chỉ số đại diện gắn với phép xử lý. Đếm ký tự không đủ để đánh giá mọi kiểu dữ liệu hoặc thuật toán.

Kết luận phù hợp từ ví dụ: tần suất khóa đều nhưng **khối lượng nội dung theo khóa lệch**. Muốn kết luận stage bị skew byte, cần thêm số đo task hoặc partition tương ứng.

## 11. Kiểm tra cả hai phía join và số cặp kết quả

Với equi-join inner chỉ theo khóa k, nếu bên trái có `L_k` dòng và bên phải có `R_k` dòng khớp, khóa đó tạo `L_k × R_k` cặp. Điều kiện lọc bổ sung có thể làm giảm số dòng cuối cùng; công thức cần được dùng đúng với điều kiện join đang xét.

Ví dụ tự tạo:

| Khóa | Dòng trái | Dòng phải | Cặp inner join theo khóa |
|---|---:|---:|---:|
| A | 900.000 | 1 | 900.000 |
| B | 1.000 | 1.000 | 1.000.000 |
| C | 2.000 | 2.000 | 4.000.000 |

Khóa có nhiều dòng nhất ở một phía chưa chắc tạo đầu ra lớn nhất. Khi hai phía đều lặp theo khóa, cần điều tra ngữ nghĩa many-to-many.

Với fixture chính, tạo dimension có khóa duy nhất:

```python
customer_dim = (
    spark.range(0, 101, 1, numPartitions=2)
    .select(F.col("id").cast("int").alias("customer_id"))
    .withColumn(
        "segment",
        F.when(F.col("customer_id") == 0, F.lit("shared"))
         .otherwise(F.lit("regular"))
    )
)

joined = events.join(customer_dim, "customer_id", "inner")

join_control = joined.agg(
    F.count("*").alias("row_count"),
    F.sum("amount_cents").alias("total_cents")
).first()

assert join_control["row_count"] == 1_000_000
assert join_control["total_cents"] == 50_500_000
```

Dimension có một dòng mỗi khóa nên join không nhân bản fact. Nhưng nếu chọn shuffle join theo khóa, fact vẫn có thể bị dồn ở khóa 0. Hai câu hỏi độc lập là “join có nhân bản dữ liệu không?” và “khối lượng join có phân bố đều không?”.

Đối với bảng thật, tính tần suất hai phía trước khi quyết định sửa. Để ước lượng số cặp, join hai bảng tần suất đã tổng hợp thay vì chạy phép join chi tiết có khả năng bùng nổ. Khi nhân số đếm rất lớn, chọn kiểu số đủ miền giá trị, chẳng hạn decimal có độ chính xác phù hợp, và xử lý khả năng tràn số.

Không tự `dropDuplicates` bảng phải để làm join nhanh hơn nếu nhiều dòng mỗi khóa là dữ liệu hợp lệ. Trước hết xác định grain của hai bảng, khóa nghiệp vụ và kiểu join cần thiết.

## 12. Một hot key không tác động giống nhau đến mọi aggregate

So sánh hai ý định:

```python
# Tổng hợp trạng thái nhỏ: số đếm và tổng.
customer_totals = events.groupBy("customer_id").agg(
    F.count("*").alias("n"),
    F.sum("amount_cents").alias("total_cents")
)

# PHẢN VÍ DỤ, không thực thi để tạo một nhóm chứa mọi chi tiết:
# customer_details = events.groupBy("customer_id").agg(
#     F.collect_list("payload").alias("all_payloads")
# )
```

Với count và sum, Spark thường có thể tính tổng hợp cục bộ trước exchange rồi hợp nhất các trạng thái nhỏ. Một triệu dòng ở nguồn không đồng nghĩa một triệu dòng chi tiết phải được gửi vào bước kết hợp cuối của phép tổng hợp.

Ngược lại, nếu yêu cầu giữ mọi payload trong một array, trạng thái của nhóm hot tăng theo dữ liệu chi tiết. Việc trả một dòng mỗi khách hàng không làm trạng thái nhóm nhỏ đi.

Các trường hợp cần xem kỹ:

| Phép xử lý | Đặc điểm liên quan đến nhóm hot |
|---|---|
| Count, sum, min, max | Có thể hợp nhất trạng thái nhỏ |
| Average | Có thể hợp nhất tổng và số phần tử hợp lệ |
| Exact distinct trên miền rất lớn | Trạng thái hoặc quá trình xử lý có thể lớn |
| Gom mọi dòng vào array/list | Trạng thái tăng theo số và độ rộng phần tử |
| Window theo khóa | Có thể cần giữ/sắp xếp nhiều dòng của cùng nhóm |
| Hàm pandas nhận cả nhóm | Nhóm lớn có thể quá bộ nhớ của worker |

Không khẳng định “groupBy này chắc chắn chậm vì top key 90%” chỉ từ tần suất. Hãy đọc kế hoạch xem có partial aggregate, lượng shuffle thực tế và loại trạng thái. Cũng không khẳng định partial aggregate luôn giải quyết mọi skew: độ rộng trạng thái, số khóa và toán tử tiếp theo vẫn cần đánh giá.

Mục tiêu của chẩn đoán là nối **phân bố dữ liệu** với **cách thuật toán xử lý phân bố đó**.

## 13. Tìm hot key do null, giá trị mặc định và chuẩn hóa

Một khóa hot có thể là nhóm nghiệp vụ thật, cũng có thể do nhiều trạng thái khác nhau bị gom vào cùng giá trị.

Các ví dụ cần kiểm tra:

- `NULL`, chuỗi rỗng hoặc mã không hợp lệ bị đổi thành 0.
- Nhiều tên nguồn được chuẩn hóa thành `unknown`.
- Cast thất bại làm mất giá trị khóa theo chế độ xử lý của môi trường.
- Chỉ lấy ngày thay vì timestamp, hoặc chỉ lấy tenant mà bỏ customer.
- Thiếu khóa trong một nhánh ingest khiến cả nhánh dùng cùng mã dự phòng.

Ví dụ nhỏ, độc lập với fixture chính:

```python
raw_keys = spark.createDataFrame(
    [
        (1, "A"),
        (2, " a "),
        (3, None),
        (4, ""),
        (5, "UNKNOWN"),
        (6, "B")
    ],
    "id long, raw_customer_id string"
)

normalized_keys = raw_keys.withColumn(
    "customer_key",
    F.when(
        F.col("raw_customer_id").isNull()
        | (F.trim("raw_customer_id") == ""),
        F.lit("unknown")
    ).otherwise(F.lower(F.trim("raw_customer_id")))
)

normalization_profile = (
    normalized_keys
    .groupBy("customer_key")
    .agg(F.count("*").alias("n"))
)

normalization_profile.orderBy(
    F.desc("n"), F.asc("customer_key")
).show()
```

Kỳ vọng nhóm `unknown` có 3 dòng, `a` có 2 và `b` có 1. Quy tắc đã gộp null, chuỗi rỗng và mã chữ “UNKNOWN” có sẵn. Quy tắc ấy có đúng nghiệp vụ hay không là một câu hỏi chất lượng dữ liệu, không thể quyết định chỉ bằng nhu cầu chia tải.

Trong Spark SQL, null được gom cùng nhóm khi `GROUP BY`, nhưng điều kiện equality thông thường không coi hai null là một cặp khớp. Join null-safe có ngữ nghĩa khác. Xem [quy tắc NULL trong Spark SQL](https://spark.apache.org/docs/3.5.10/sql-ref-null-semantics.html).

Vì vậy, “null nhiều” chưa đủ để dự đoán đầu ra mọi kiểu join. Kiểm tra điều kiện join thực tế và các bước thay thế null trước join. Nếu hai phía đều đổi null thành cùng sentinel, các dòng thiếu khóa có thể khớp với nhau và làm số cặp tăng mạnh.

Trước khi bỏ hoặc tách khóa hot, cần biết:

1. Khóa này là đối tượng thật hay mã dùng chung cho dữ liệu thiếu?
2. Những nguồn, ngày hoặc phiên bản biến đổi nào tạo ra khóa?
3. Tỷ trọng mới tăng đột ngột hay luôn cao?
4. Dữ liệu thiếu khóa cần được giữ, cách ly hay xử lý theo quy tắc nào?

Không xóa 90% số dòng chỉ để stage chạy nhanh. Nếu có lỗi nguồn, sửa và theo dõi lỗi nguồn; nếu dữ liệu hợp lệ, chọn thuật toán giữ đúng kết quả.

## 14. Phân biệt skew dữ liệu với straggler do nguyên nhân khác

Một task chậm là điểm bắt đầu điều tra. Dùng các giả thuyết có thể kiểm chứng:

| Bằng chứng | Giả thuyết ưu tiên | Cần kiểm tra tiếp |
|---|---|---|
| Task chậm có số dòng và byte vượt xa các task khác | Partition hoặc nhóm lớn | Khóa, độ rộng dòng, exchange |
| Số dòng gần nhau, byte chênh lệch lớn | Độ rộng dữ liệu lệch | Payload, array, binary và compression |
| Dòng và byte gần nhau, thời gian CPU khác nhiều | Chi phí tính mỗi dòng khác nhau | Parse, UDF, regex, giải nén, kiểu dữ liệu |
| Task chậm có fetch wait cao | Chờ mạng hoặc nguồn shuffle | Nút phát dữ liệu, lỗi fetch, mạng, disk |
| Nhiều task chậm cùng executor | Vấn đề tài nguyên hoặc nút máy | GC, disk, CPU, workload cùng máy |
| Một partition chậm lặp lại trên các executor khác nhau | Dữ liệu hoặc thuật toán của partition | Nội dung partition và khóa liên quan |
| Task chờ lâu trước khi bắt đầu | Thiếu tài nguyên/lập lịch | Slot, pool, tài nguyên yêu cầu |
| Join tạo nhiều dòng hơn dự kiến | Khóa trùng hoặc quan hệ many-to-many | Grain hai phía, điều kiện join |

Các giả thuyết không loại trừ nhau. Partition lớn có thể gây GC cao; GC cao không tự chứng minh máy lỗi. Fetch wait cao có thể do một executor phát shuffle quá chậm; nó cũng có thể đi cùng lượng shuffle đặc biệt lớn.

Khi so attempt, ghi cả partition, stage, attempt và executor. Retry cùng partition ở máy khác là một bằng chứng hữu ích nhưng chưa phải thí nghiệm kiểm soát hoàn hảo: cache, tải mạng và thời điểm chạy có thể khác.

Không cộng số bản ghi của mọi attempt rồi coi đó là dữ liệu nghiệp vụ thực. Retry hoặc speculative attempt có thể làm cùng công việc xuất hiện nhiều lần trong nhật ký vận hành.

### Vì sao speculation không chữa một partition quá lớn?

Spark có tùy chọn speculative execution để chạy lại các task chậm. Xem [cấu hình spark.speculation](https://spark.apache.org/docs/3.5.10/configuration.html).

Nếu một bản sao của task vẫn phải xử lý cùng partition chứa 900.000 dòng, nó không biến partition đó thành nhiều phần nhỏ. Speculation có thể hữu ích khi một máy bất thường chậm, nhưng có thể thêm tải nếu vấn đề là lượng dữ liệu hoặc thuật toán. Các tác động ghi bên ngoài còn cần thiết kế chịu được retry.

Không bật speculation chỉ vì thanh tiến độ còn một task. Hãy kiểm tra dữ liệu và điều kiện môi trường trước.

## 15. Nhận diện đúng phạm vi của AQE skew join

AQE có thể dùng số liệu lúc chạy để điều chỉnh kế hoạch. Tối ưu skew join trong Spark 3.5.10 có thể chia partition của sort-merge join, kèm nhân bản phần đối ứng khi cần. Nó phụ thuộc loại kế hoạch và cấu hình.

| Cấu hình | Mặc định 3.5.10 |
|---|---|
| `spark.sql.adaptive.enabled` | `true` |
| `spark.sql.adaptive.skewJoin.enabled` | `true` |
| `spark.sql.adaptive.skewJoin.skewedPartitionFactor` | `5.0` |
| `spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes` | `256MB` |

Partition bị xét lệch khi kích thước vượt **cả hai** ngưỡng: hệ số nhân trung vị và ngưỡng byte tuyệt đối. Xem [AQE và skew join](https://spark.apache.org/docs/3.5.10/sql-performance-tuning.html#optimizing-skew-join).

Ví dụ tính toán tự tạo, dùng MiB:

| Trung vị | Partition | So với 5 × trung vị | So với 256 MiB | Vượt cả hai? |
|---:|---:|---|---|---|
| 40 | 500 | 500 > 200 | 500 > 256 | Có |
| 40 | 220 | 220 > 200 | 220 < 256 | Không |
| 100 | 400 | 400 < 500 | 400 > 256 | Không |

Bảng chỉ minh họa điều kiện kích thước; không bảo đảm optimizer sẽ áp dụng trên mọi join.

Trong fixture, payload lặp có khả năng nén mạnh và khối lượng lab nhỏ. Hot key 90% không bảo đảm đạt ngưỡng byte mặc định. Không thấy AQE tách task không chứng minh không có hot key.

Sau khi quan sát lab với AQE tắt, có thể tạo lại truy vấn trong phiên đã bật AQE:

```python
# Chỉ thay trong phiên lab mà bạn kiểm soát.
spark.conf.set("spark.sql.adaptive.enabled", "true")
spark.conf.set("spark.sql.adaptive.skewJoin.enabled", "true")

joined_aqe = events.join(customer_dim, "customer_id", "inner")
joined_aqe.explain(mode="formatted")
```

Đây chưa phải một thử nghiệm chứng minh skew join hoạt động. Dimension rất nhỏ có thể dẫn đến broadcast join; một kế hoạch chưa có action cũng chưa phản ánh đầy đủ điều chỉnh lúc chạy. Cần đối chiếu SQL UI và kế hoạch sau execution có liên quan.

Không hạ mọi ngưỡng trên cụm dùng chung chỉ để làm tính năng xuất hiện trong lab. Một chính sách chia partition quá mạnh có thể tạo thêm task, nhân bản dữ liệu hoặc tăng chi phí shuffle.

AQE không làm mọi hàm xử lý nguyên nhóm tự chia nhỏ đúng nghĩa. Ví dụ, yêu cầu đưa toàn bộ lịch sử một khách hàng vào cùng hàm tùy chỉnh vẫn cần thiết kế riêng.

## 16. Dùng mẫu để thăm dò, dùng phép đo đầy đủ để kết luận

Đếm tần suất toàn bộ khóa có chi phí. Trong nguồn lớn, có thể bắt đầu bằng mẫu để tìm ứng viên hot key, sau đó kiểm tra có mục tiêu hoặc đo đầy đủ ở phạm vi cần thiết.

```python
sample_key_counts = (
    events
    .select("customer_id")
    .sample(withReplacement=False, fraction=0.01, seed=42)
    .groupBy("customer_id")
    .agg(F.count("*").alias("sample_n"))
)

sample_key_counts.orderBy(
    F.desc("sample_n"), F.asc("customer_id")
).show(10)
```

Số dòng mẫu không có trần cố định đúng bằng 1% nguồn. Tần suất mẫu là ước lượng và có sai số. Mẫu có thể bỏ sót khóa hiếm nhưng bản ghi rất rộng hoặc chi phí tính rất cao.

Những cách suy luận dễ sai:

| Cách làm | Vấn đề |
|---|---|
| `limit(10000)` rồi đếm khóa | Các dòng đầu có thể không đại diện toàn nguồn |
| Chỉ đo số khóa phân biệt | Không biết tần suất hay byte của từng khóa |
| Chỉ nhìn mẫu sau join | Có thể bỏ qua quan hệ nhân bản ở hai phía |
| Lấy mẫu cột hẹp rồi kết luận không lệch byte | Đã bỏ trường gây độ rộng |
| Đo cả năm rồi áp cho một ngày | Phân bố theo thời gian có thể khác |
| Chỉ đo partition trước shuffle | Không thấy sự tập trung do exchange tiếp theo |

Với nhiều tenant hoặc nhiều nguồn, đo cả toàn cục và theo phạm vi đang xử lý. Một tenant rất lớn có thể hợp lệ, còn một mã mặc định tăng từ 1% lên 90% trong ngày lại gợi ý lỗi ingest.

Nếu không thể đo toàn bộ nguồn ngay, ghi rõ phạm vi mẫu, tỷ lệ, thời điểm, cột được đo và điều chưa được xác nhận. Không trình bày top key của mẫu như một số đếm chính xác toàn bộ.

## 17. Đo ở đúng vị trí trong kế hoạch

Một luồng có thể có nhiều exchange:

```text
scan
→ filter
→ join theo customer_id
→ groupBy theo region
→ window theo account_id
→ ghi theo ngày
```

Khóa nóng của join có thể không phải khóa nóng của window. Số partition đầu vào cũng có thể khác số partition sau mỗi shuffle.

Dùng kế hoạch để khoanh phạm vi:

```python
events.explain(mode="formatted")
by_customer.explain(mode="formatted")
customer_totals.explain(mode="formatted")
joined.explain(mode="formatted")
```

Cần trả lời:

1. Toán tử nào tạo ra stage có task chậm?
2. Partition được xác định theo khóa hoặc biểu thức nào?
3. Phía trước có filter hoặc partial aggregate làm giảm dữ liệu không?
4. Join dùng broadcast hay shuffle?
5. AQE có gộp hoặc chia partition sau khi có số đo không?
6. Cột chẩn đoán `spark_partition_id` được đánh giá ở vị trí nào?

Một truy vấn `count()` có thể được optimizer loại bỏ các cột và phép tính không cần thiết cho số đếm. Nó không phải benchmark đại diện cho parse toàn bộ payload, UDF, sort hoặc ghi đầu ra thật.

Nếu cần so sánh hiệu năng của hai phương án, dùng action phản ánh sản phẩm thực tế và cùng điều kiện đầu vào. Có thể đối chiếu bằng writer tới các đường dẫn lab mới nếu đó là mục tiêu, nhưng không dùng action phá hoại dữ liệu cũ. Bài này tập trung nhận diện, không yêu cầu tạo tệp đầu ra hay chạy benchmark.

## 18. Từ bằng chứng đến hướng xử lý

Sau khi biết loại lệch, mới chọn hướng can thiệp. Bảng sau là bản đồ quyết định, không phải danh sách cấu hình phải bật:

| Nguyên nhân đã được xác nhận | Hướng cần đánh giá | Điều phải giữ đúng |
|---|---|---|
| Nhiều partition đều quá lớn | Tăng mức chia phù hợp, giảm cột/dòng trước shuffle | Chi phí lập lịch, số tệp và tài nguyên |
| Một hot key của shuffle join | AQE, chiến lược join khác, tách nhánh hot key hoặc salting phù hợp | Kiểu join và số cặp kết quả |
| Dimension đủ nhỏ và có khóa đúng | Cân nhắc broadcast | Ngân sách bộ nhớ và đúng cardinality |
| Aggregate có thể phân rã | Tổng hợp nhiều cấp, giảm trạng thái trung gian | Công thức kết hợp chính xác |
| Nhóm bắt buộc giữ toàn bộ dữ liệu | Đổi yêu cầu/thuật toán hoặc giới hạn nhóm đúng nghiệp vụ | Không bỏ dòng hoặc đổi nghĩa âm thầm |
| Mã mặc định do lỗi nguồn | Sửa mapping, theo dõi hoặc cách ly theo hợp đồng | Truy vết và đối chiếu số lượng |
| File hoặc scan bị lệch | Kiểm tra định dạng, file và cách chia đọc | Tính đúng của nguồn và chi phí lưu trữ |
| Executor hoặc mạng bất thường | Xử lý hạ tầng/tài nguyên | Đo lại sau khi môi trường ổn định |

Salting thêm một thành phần phụ để tách một khóa thành nhiều phần. Với join, cần thiết kế phía đối ứng để các cặp hợp lệ vẫn xuất hiện; thêm salt ngẫu nhiên độc lập cho cả hai phía có thể làm mất cặp. Với tổng hợp, phải hợp nhất lại theo khóa gốc.

Không phải aggregate nào cũng hợp nhất bằng cách cộng kết quả từng phần. Tổng và số đếm có thể cộng; average cần tổng và số phần tử hợp lệ, không lấy trung bình không trọng số của các average. Exact distinct không thể luôn cộng số đếm từng phần khi có phần tử trùng giữa các phần.

Một cách sửa được chấp nhận khi vừa giảm phần đuôi cần thiết, vừa giữ đúng kết quả và chi phí tài nguyên hợp lý. “Task lớn nhất nhanh hơn” chưa đủ nếu toàn job tạo nhiều dữ liệu hơn hoặc làm sai số dòng.

## 19. Một quy trình chẩn đoán có thể lặp lại

Quy trình này áp dụng khi có một execution chậm trong luồng ingest hoặc biến đổi theo lô.

### Bước 1 — Cố định câu hỏi và phạm vi

Ghi truy vấn, nguồn, khoảng dữ liệu, phiên bản mã, cấu hình quan trọng và hành động đầu ra. Ví dụ: “join giao dịch ngày D với dimension khách hàng, ghi bảng fact”, thay vì “Spark chậm”.

Phân biệt dữ liệu ngày D với toàn bộ lịch sử. Nếu đầu vào thay đổi giữa hai lần chạy, số thời gian không đủ để đánh giá một thay đổi cấu hình.

### Bước 2 — Xác định stage tạo phần đuôi

Từ execution, tìm stage có task kéo dài. Ghi số task, số task hoàn thành, phân bố thời gian và tài nguyên. Xem task đã bắt đầu chưa, có retry không và có chờ fetch lớn không.

Không chọn stage có tổng shuffle lớn nhất một cách máy móc. Stage lớn nhưng cân bằng có thể không phải nơi chi phối thời gian chậm của truy vấn.

### Bước 3 — Nối stage với toán tử và khóa

Tìm scan, exchange, join, aggregate hoặc window liên quan. Ghi biểu thức phân vùng thực sự, không chỉ tên cột trước khi chuẩn hóa.

Ví dụ, `coalesce(trim(customer_id), "unknown")` là khóa khác về phân bố so với trường gốc. Một composite key có thể giảm tập trung so với từng thành phần riêng, nhưng chỉ dùng nếu đó là điều kiện nghiệp vụ thật.

### Bước 4 — Phân loại lệch bằng số đo

Đặt cạnh nhau số dòng, byte, thời gian, spill, GC và fetch wait. Chọn giả thuyết ban đầu: lệch bản ghi, độ rộng, nhóm, số cặp join, chi phí tính hay môi trường.

Giữ phần chưa biết. “Chưa có số byte theo partition” là thông tin hữu ích hơn kết luận dứt khoát từ số đếm khóa.

### Bước 5 — Đo phân bố dữ liệu có mục tiêu

Tổng hợp tần suất khóa của đúng nhánh dữ liệu. Kiểm tra null/default, độ rộng và cả hai phía join khi phù hợp. Chỉ đưa báo cáo nhỏ về driver; không dùng `collect()` toàn bộ dữ liệu để tự đếm bằng Python.

Nếu chạy truy vấn chẩn đoán trên nguồn đang thay đổi, dùng snapshot hoặc phạm vi nhất quán mà hệ thống hỗ trợ. Tránh so số dòng nguồn ở thời điểm này với số dòng join ở một thời điểm khác rồi kết luận có mất dữ liệu.

### Bước 6 — Chọn một thay đổi có thể giải thích

Chọn thay đổi gắn với giả thuyết. Nếu hot key là nguyên nhân, tăng số executor đơn thuần không phải bằng chứng đã sửa phân bố. Nếu executor lỗi, salting khóa chưa chắc giúp.

Chỉ thay một nhóm yếu tố đủ nhỏ để giải thích tác động. Ghi rõ các tác dụng phụ có thể xảy ra: thêm shuffle, nhân bản phía join, nhiều file hoặc thêm chi phí tính.

### Bước 7 — Đối chiếu tính đúng và chi phí toàn luồng

Giữ các bất biến phù hợp: số dòng, khóa, null, tổng tiền, số cặp hoặc tập giá trị cần bảo toàn. Sau đó so thời gian thực, tài nguyên và độ dài phần đuôi trong điều kiện tương đương.

Kết quả tối ưu cần có cả “vì sao đúng” và “đã giảm chi phí ở đâu”. Không kết luận thành công chỉ vì không còn một task màu đỏ trên ảnh chụp UI.

## 20. Mẫu báo cáo chẩn đoán cho fixture

Báo cáo dưới đây là **mẫu suy luận từ dữ liệu tự tạo**, không mô tả một execution đã được chạy.

```text
Đối tượng:
  events, 1.000.000 dòng, khóa customer_id.

Câu hỏi:
  Khi repartition theo customer_id, có tạo phân bố dòng lệch không?

Dữ kiện từ cách sinh dữ liệu:
  - Khóa 0 có 900.000 dòng, chiếm 90%.
  - 100 khóa còn lại có 1.000 dòng mỗi khóa.
  - range tạo 10 input partition, mỗi partition 100.000 dòng.

Phép đo dự kiến:
  - Đếm tần suất customer_id.
  - Đếm dòng theo spark_partition_id sau repartition(8, customer_id).
  - Lab giữ AQE tắt khi đối chiếu phân vùng này.

Kỳ vọng có thể kiểm tra:
  - Tổng sau phân vùng vẫn 1.000.000 dòng.
  - Một partition có ít nhất 900.000 dòng.
  - Trung bình theo 8 partition là 125.000 dòng.
  - Max/mean ít nhất 7,2.

Kết luận có cơ sở:
  Hash partition theo customer_id tạo lệch số dòng trong fixture.

Chưa kết luận:
  - Task nào chậm và chậm bao lâu.
  - Có spill, OOM hoặc mạng chậm hay không.
  - AQE skew join có áp dụng trên truy vấn join cụ thể hay không.
  - Khóa 0 là lỗi nghiệp vụ hay dữ liệu hợp lệ.

Bước tiếp theo:
  Gắn phép đo này với kế hoạch và số liệu execution thực tế của
  toán tử cần tối ưu; kiểm tra tính đúng trước khi chọn hướng sửa.
```

Mẫu này tách ba lớp: dữ kiện nguồn, kỳ vọng của phép đo và quan sát lúc chạy. Khi đã chạy thực tế, điền số đo cùng execution/stage/attempt vào phần quan sát; không thay kỳ vọng lý thuyết thành “đã đo” nếu chưa có dữ liệu vận hành.

### Mẫu ghi nhận một sự cố thật

Khi áp dụng vào pipeline của tổ chức, có thể dùng các trường:

| Trường | Nội dung cần ghi |
|---|---|
| Sản phẩm dữ liệu | Bảng, tầng và bước biến đổi đang điều tra |
| Phạm vi nguồn | Snapshot/lần chạy, ngày, tenant hoặc vùng |
| Toán tử | Scan, join, aggregate, window hoặc writer |
| Bằng chứng task | Phân bố thời gian, dòng/byte, spill, GC, fetch wait |
| Bằng chứng khóa | Top key, tỷ trọng, miền, null/default, khóa ghép |
| Giả thuyết | Một nguyên nhân cụ thể có thể kiểm chứng |
| Giới hạn kết luận | Chưa có số đo nào, yếu tố nào thay đổi |
| Đề xuất tiếp theo | Thay đổi hoặc phép đo giúp phân biệt giả thuyết |
| Bất biến | Số dòng, tổng, khóa và quy tắc phải giữ đúng |

Không đưa dữ liệu nhạy cảm hoặc payload đầy đủ vào log chỉ để chứng minh có skew. Thường có thể dùng số đếm, mã đã được xử lý theo quy định của môi trường và mẫu trường tối thiểu cần thiết.

## 21. Thực hành nhận diện mà không tạo tải không cần thiết

Các bước dưới đây dùng đúng fixture chính của bài:

1. Tạo `events` bằng `spark.range`; giữ `N = 1_000_000` và `HOT_ROWS = 900_000`.
2. Kiểm tra số dòng và tổng `amount_cents` bằng một dòng tổng hợp.
3. Tạo `key_counts`, xem top 10 khóa và dòng tóm tắt.
4. Đếm input partition, sau đó đếm partition sau `repartition(8, "customer_id")`.
5. Ghi lại sự khác nhau giữa phân bố nguồn và phân bố sau shuffle.
6. Xem kế hoạch của `customer_totals` để tìm partial aggregate.
7. Tạo `joined`, xem chiến lược join được lựa chọn và đối chiếu số dòng/tổng.
8. Viết một kết luận gồm bằng chứng, điều chưa biết và phép đo tiếp theo.

Nếu trước đó đã bật AQE để xem phần minh họa, cần đưa phiên lab về cấu hình phân vùng đã chọn và tạo lại các DataFrame chẩn đoán trước khi đối chiếu số partition. Không dùng kết quả của hai chế độ như thể cùng điều kiện.

Một đoạn đối chiếu báo cáo khóa:

```python
customer_control = customer_totals.agg(
    F.count("*").alias("groups"),
    F.sum("n").alias("all_rows"),
    F.sum("total_cents").alias("all_cents"),
    F.max(
        F.when(F.col("customer_id") == 0, F.col("n"))
    ).alias("hot_rows"),
    F.max(
        F.when(
            F.col("customer_id") == 0,
            F.col("total_cents")
        )
    ).alias("hot_cents")
).first()

assert customer_control["groups"] == 101
assert customer_control["all_rows"] == 1_000_000
assert customer_control["all_cents"] == 50_500_000
assert customer_control["hot_rows"] == 900_000
assert customer_control["hot_cents"] == 45_450_000
```

Đây là các điều kiện để người học tự chạy và đối chiếu, chưa phải kết quả thực thi của tài liệu.

Nếu muốn giảm dữ liệu trên máy yếu, thay đổi số dòng và ngưỡng hot theo các bội số của 100 để dễ tính lại. Ghi rõ fixture mới; các số kỳ vọng trong bài chỉ áp dụng cho cấu hình gốc.

Không cần thực thi các ví dụ phản diện gom toàn bộ payload. Không cần chạy nhiều lần cùng truy vấn để “thấy máy chậm”. Mục đích thực hành là có phép đo đúng và giải thích được nó.

## 22. Bài tập

Làm phần đề trước khi xem phần tự đối chiếu.

### Bài 1 — Có đủ bằng chứng gọi là skew chưa?

Một stage có 200 task. 199 task mất khoảng 10 giây, một task mất 240 giây.

- Chỉ từ dữ kiện này, có thể khẳng định có hot key không?
- Nêu ba nhóm số liệu cần xem tiếp.
- Nếu task chậm xử lý lượng byte tương đương nhưng luôn chạy trên một executor có GC cao, giả thuyết ưu tiên thay đổi thế nào?

### Bài 2 — Phân bố fixture

Dùng dữ liệu chính với 1.000.000 dòng và 900.000 dòng khóa 0.

- Input `range` có 10 partition đều nhau thì mỗi partition có bao nhiêu dòng?
- Sau hash repartition theo khóa thành 8 partition, partition lớn nhất có ít nhất bao nhiêu dòng?
- Trung bình số dòng và tỷ lệ max/mean tối thiểu là bao nhiêu?
- Tăng thành 80 partition theo cùng khóa có bảo đảm chia nhỏ khóa 0 không?

### Bài 3 — Dự đoán đầu ra join

Một inner join chỉ theo khóa có hai khóa:

| Khóa | Dòng trái | Dòng phải |
|---|---:|---:|
| A | 900.000 | 1 |
| B | 20.000 | 300 |

- Mỗi khóa tạo bao nhiêu cặp?
- Khóa nào tạo đầu ra lớn hơn?
- Nếu phía phải được mong đợi là dimension một dòng mỗi khóa, cần kiểm tra gì trước khi tối ưu?

Không chạy phép join chi tiết để trả lời; dùng số đếm.

### Bài 4 — Null và mã mặc định

Bên trái có 10.000 dòng thiếu khóa, bên phải có 500 dòng thiếu khóa. Tất cả được thay bằng cùng chuỗi `unknown`, sau đó inner join chỉ theo khóa.

- Nếu không có thêm điều kiện lọc, nhóm này tạo bao nhiêu cặp?
- Kết quả có giống join equality trên null trước khi thay thế không?
- Có thể bỏ các dòng này để cải thiện hiệu năng ngay không?

### Bài 5 — Điều kiện AQE

Giả sử hệ số skew là 5 và ngưỡng tuyệt đối là 256 MiB.

- Với trung vị 30 MiB, partition 200 MiB có vượt cả hai ngưỡng không?
- Với trung vị 30 MiB, partition 600 MiB thì sao?
- Dù vượt cả hai, vì sao vẫn chưa thể hứa mọi phép groupBy hay join sẽ tự được chia?

### Bài 6 — Aggregate nào đáng nghi hơn?

Cùng một khóa có 900.000 dòng. Hai phương án tạo báo cáo:

- Phương án A: count và sum.
- Phương án B: gom mọi payload vào array rồi đếm phần tử array ở cuối.

Hãy giải thích khác biệt về trạng thái, partial aggregation và nguy cơ bộ nhớ. Đề xuất cách làm nếu sản phẩm chỉ cần số đếm và tổng tiền.

### Bài 7 — Đọc một mẫu sai phạm vi

Một kỹ sư gọi `events.limit(10000)`, đếm khóa và thấy 100% dòng thuộc khóa 0. Người đó kết luận toàn nguồn chỉ có một khóa.

- Vì sao kết luận sai?
- Với fixture của bài, tỷ trọng thực tế của khóa 0 là bao nhiêu?
- Một phép đo phù hợp hơn là gì?

### Bài 8 — Đánh giá lời đề xuất sửa

Một người đề xuất đồng thời tăng executor gấp đôi, tăng shuffle partition, bật speculation và thêm salt ngẫu nhiên cho cả hai phía join.

- Vì sao khó biết thay đổi nào có ích?
- Vì sao salt ngẫu nhiên độc lập có thể làm sai kết quả?
- Cần ghi nhận điều gì trước khi thử một hướng sửa?

## 23. Tự đối chiếu

**Bài 1.** Chưa đủ để khẳng định hot key. Xem số dòng/byte theo task; spill, GC, fetch wait và thời gian thực thi; partition, executor và attempt. Nếu byte bình thường nhưng máy có GC cao, điều tra tài nguyên và môi trường, đồng thời kiểm tra liệu nội dung hoặc trạng thái của task có gây GC hay không. Không loại trừ dữ liệu chỉ từ một chỉ số.

**Bài 2.** Mỗi input partition có 100.000 dòng. Partition sau hash lớn nhất có ít nhất 900.000 dòng; trung bình theo 8 partition là 125.000 và max/mean ít nhất 7,2. Tăng thành 80 partition theo cùng khóa vẫn đưa mọi dòng khóa 0 vào một đích hash, không bảo đảm chia nhỏ hot key.

**Bài 3.** A tạo `900.000 × 1 = 900.000` cặp. B tạo `20.000 × 300 = 6.000.000` cặp, lớn hơn A. Nếu phía phải phải có một dòng mỗi khóa, kiểm tra tính duy nhất, phiên bản lịch sử, grain và điều kiện hiệu lực thời gian. Chỉ loại trùng khi có quy tắc nghiệp vụ xác định dòng cần giữ.

**Bài 4.** Nhóm sentinel có thể tạo `10.000 × 500 = 5.000.000` cặp. Equality thông thường với null không có cùng hành vi khớp đó. Không tự bỏ dữ liệu: cần hợp đồng xử lý thiếu khóa, truy vết nguồn và đối chiếu trước/sau. Null-safe join cũng cần xem riêng vì có thể coi null là khớp.

**Bài 5.** Với trung vị 30, ngưỡng tương đối là 150 MiB. Partition 200 vượt 150 nhưng chưa vượt 256 nên không đạt cả hai; partition 600 vượt cả hai. Các ngưỡng là một phần điều kiện của tối ưu cụ thể, còn phụ thuộc kế hoạch, loại toán tử, cấu hình và khả năng áp dụng. Đây không phải cơ chế chung để tự chia mọi nhóm dữ liệu.

**Bài 6.** A có thể dùng trạng thái tổng hợp nhỏ rồi hợp nhất. B phải mang nội dung mọi payload trong trạng thái nhóm nên có nguy cơ lớn hơn nhiều, dù cuối cùng chỉ trả một số đếm. Dùng trực tiếp `count("*")` và `sum("amount_cents")`; giữ chi tiết ở bảng nhiều dòng nếu cần truy vấn lại.

**Bài 7.** `limit` không tạo mẫu đại diện toàn nguồn. Các dòng đầu có thể thuộc vùng id hot. Tỷ trọng thực tế là 90%, với 101 khóa. Đếm theo khóa trên toàn phạm vi cần kết luận; hoặc lấy mẫu xác suất để thăm dò và ghi rõ sai số/phạm vi trước khi xác nhận.

**Bài 8.** Nhiều thay đổi cùng lúc làm khó gắn tác động với nguyên nhân. Salt độc lập có thể khiến các dòng cùng khóa gốc không khớp salt, làm mất cặp. Cần giữ baseline về nguồn, kế hoạch, số dòng, tổng, phân bố task và tài nguyên; chọn thay đổi gắn với một giả thuyết, rồi đối chiếu cả kết quả lẫn chi phí.

## 24. Những câu hỏi cần trả lời trước khi gọi tên nguyên nhân

Một kết luận nhận diện tốt cần trả lời được các câu sau:

- **Lệch ở đâu?** Input, shuffle partition, nhóm, join output hay thời gian thực thi?
- **Lệch theo đại lượng nào?** Số dòng, byte, trạng thái, cặp kết quả hay chi phí tính?
- **Liên quan khóa nào?** Khóa đơn, khóa ghép, biểu thức chuẩn hóa hay sentinel?
- **Bằng chứng nào nối với task?** Cùng stage/toán tử, đúng phân vùng và đúng execution?
- **Điều gì còn chưa biết?** Môi trường, mẫu, phiên bản dữ liệu hoặc số liệu chưa thu thập?
- **Cách sửa cần giữ gì?** Grain, số cặp join, null, tổng và các quy tắc nghiệp vụ?

Một hot key là thuộc tính phân bố; một task kéo dài là dấu hiệu lúc chạy. Khi nối được hai lớp bằng kế hoạch và số đo phù hợp, bạn mới có cơ sở chọn cách tối ưu Spark mà vẫn giữ đúng sản phẩm dữ liệu.