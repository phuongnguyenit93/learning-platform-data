# Tránh đưa dữ liệu lớn về driver và thao tác gây mất tính phân tán

## 1. Mục tiêu và phạm vi

Trong một luồng Data Engineering, Spark thường đọc dữ liệu từ vùng thô, làm sạch, ghép dữ liệu tham chiếu và ghi ra bảng phục vụ phân tích hoặc một tầng lakehouse. Dữ liệu có thể được chia trên nhiều executor, nhưng chỉ một lệnh chuyển kết quả về Python cũng có thể biến phần cuối của luồng thành công việc của một máy.

Sau bài này, bạn có thể:

- Phân biệt một biến DataFrame, dữ liệu trong executor và đối tượng Python nằm ở driver.
- Nhận diện thao tác thu toàn bộ dữ liệu, thao tác chỉ thu kết quả nhỏ và thao tác làm giảm số task xử lý.
- Thay vòng lặp Python bằng phép biến đổi, tổng hợp và join phân tán.
- Xác định điều kiện để xem mẫu, tạo báo cáo pandas hoặc gửi dữ liệu ra hệ thống đích.
- Giải thích vì sao tăng bộ nhớ, bật Arrow hoặc đổi sang iterator chưa đủ để sửa thiết kế tập trung dữ liệu.

Ví dụ dùng **PySpark 3.5.10, Python 3.10 và JDK 17**, theo mô hình PySpark cổ điển, xử lý theo lô. Các đoạn mã là hướng dẫn thực hành, chưa phải nhật ký chạy hay số đo hiệu năng. Không cần chủ động tạo tình huống hết bộ nhớ để học chủ đề này.

Dữ liệu trong bài là **bộ dữ liệu tự tạo phục vụ giảng dạy**, không phải số liệu nghiệp vụ được cung cấp. Giá trị `amount_cents` là số nguyên tính bằng cent giả lập; mọi phép đối chiếu dùng cùng đơn vị đó.

## 2. Ranh giới driver và executor

Driver giữ chương trình điều phối, tạo kế hoạch thực thi, lập lịch công việc và nhận kết quả khi ứng dụng yêu cầu. Executor chạy các task trên các partition. Với PySpark, còn có chi phí truyền dữ liệu và chuyển biểu diễn giữa JVM và Python.

Một biến như `events` trong Python không phải danh sách chứa toàn bộ sự kiện. Nó đại diện cho một DataFrame với kế hoạch tính toán. Các lệnh `select`, `filter`, `groupBy` hay `join` thường xây dựng kế hoạch; một action mới yêu cầu thực hiện công việc tương ứng.

```mermaid
flowchart LR
    D[Driver tạo kế hoạch] --> T[Task trên các executor]
    T --> A[Tổng hợp hoặc join phân tán]
    A --> W[Ghi dữ liệu ra hệ thống lưu trữ]
    A --> S[Kết quả nhỏ có giới hạn]
    S --> P[Đối tượng Python tại driver]
    T -. collect toàn bộ dữ liệu .-> R[Danh sách lớn tại driver]
```

Có hai kiểu vấn đề cần tách riêng:

| Vấn đề | Ví dụ | Điểm nghẽn điển hình |
|---|---|---|
| Chuyển nhiều dữ liệu về driver | `df.collect()`, `df.toPandas()` | Bộ nhớ, mạng và xử lý tại driver |
| Dồn xử lý vào quá ít partition | `df.coalesce(1)` trước khi ghi | Một hoặc rất ít task ở executor |
| Phát quá nhiều công việc nhỏ từ driver | Vòng lặp theo từng khóa rồi gọi action | Lập lịch, nhiều lần đọc và độ trễ |
| Tạo trạng thái quá lớn trong một task | Một nhóm khổng lồ hoặc một mảng tổng hợp lớn | Bộ nhớ executor, spill, task kéo dài |

Dồn về một partition **không đồng nghĩa** với thu dữ liệu về driver. Ngược lại, dù có nhiều partition và nhiều executor, `collect()` cuối cùng vẫn yêu cầu kết quả về driver.

Chạy `local[4]` chỉ đặt các vai trò trên cùng máy thực hành. Ranh giới giữa kế hoạch phân tán và đối tượng Python vẫn tồn tại; kết quả chạy được trên mẫu nhỏ chưa chứng minh cách làm sẽ mở rộng.

## 3. Đọc API theo nơi dữ liệu kết thúc

`DataFrame.collect()` trả toàn bộ bản ghi thành một danh sách các `Row`. Danh sách này thuộc chương trình gọi ở driver; không có giới hạn số dòng tự động do tên API ngụ ý. Xem [tài liệu DataFrame.collect](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.collect.html).

| Mẫu mã | Dữ liệu nhận ở Python driver | Điều cần kiểm soát |
|---|---|---|
| `df.collect()` | Toàn bộ các dòng kết quả | Số dòng và độ rộng của toàn bộ kết quả |
| `df.toPandas()` | Toàn bộ kết quả trong pandas DataFrame | Bộ nhớ pandas và bộ nhớ trong quá trình chuyển đổi |
| `df.rdd.collectAsMap()` | Một dictionary | Toàn bộ cặp khóa, giá trị; cả ngữ nghĩa khóa trùng |
| `df.count()` | Một số nguyên | Công việc phía trước vẫn có thể đọc rất nhiều dữ liệu |
| `df.agg(F.sum("x")).first()` | Một dòng tổng hợp | Giá trị tổng hợp phải có kích thước hữu hạn, nhỏ |
| `df.take(20)`, `df.head(20)` | Tối đa 20 dòng | Mỗi dòng có thể rất lớn |
| `df.limit(20)` | Vẫn là DataFrame | Chỉ khi có action mới thực hiện và trả/ghi kết quả |
| `df.toLocalIterator()` | Iterator nhận lần lượt toàn bộ dòng | Partition lớn, thời gian xử lý driver và cách dùng iterator |
| `df.write.parquet(path)` | Thông tin điều khiển, không phải toàn bộ dòng để xử lý Python | Phân bố task và khả năng của hệ thống lưu trữ |

Các mẫu sau là **phản ví dụ để đọc, không chạy trên dữ liệu lớn**:

```python
# KHÔNG CHẠY: tất cả dòng được đưa về driver trước khi lọc/tính.
# rows = events.collect()
# chosen = [r for r in rows if r["category"] == 7]
# total = sum(r["amount_cents"] for r in rows)

# KHÔNG CHẠY: đổi vỏ chứa không thay đổi nơi lưu dữ liệu.
# by_id = {r["id"]: r["amount_cents"] for r in events.collect()}
# all_rows_again = list(events.toLocalIterator())

# KHÔNG CHẠY: phân tán lại sau đó không xóa được đỉnh bộ nhớ đã phát sinh.
# rebuilt = spark.createDataFrame(events.collect(), events.schema)
```

Một lần chuyển sang list, dictionary hoặc pandas đánh dấu ranh giới quan trọng: các phép xử lý tiếp theo trên đối tượng ấy do Python ở driver thực hiện. Tên biến giống nhau không làm dữ liệu tự trở lại executor.

## 4. Đặt ngân sách cho kết quả trước khi chuyển

“Nhỏ” cần được chứng minh từ hình dạng dữ liệu và yêu cầu sử dụng. Chỉ biết số dòng nguồn chưa đủ.

Một ước lượng để thảo luận thiết kế là:

```text
bộ nhớ đỉnh ở driver
≈ dữ liệu kết quả ở biểu diễn nhận về
  + đối tượng Python/pandas
  + bộ đệm và bản sao trong lúc chuyển đổi
  + bộ nhớ nền của ứng dụng
```

Đây là mô hình suy luận, không phải công thức đo chính xác. Kích thước tệp Parquet sau nén, kích thước kết quả tuần tự hóa và bộ nhớ đối tượng Python có thể rất khác nhau. Không nên suy ra “tệp 200 MB nên driver còn 300 MB là đủ”.

Trước một action chuyển dữ liệu, hãy trả lời bốn câu:

1. Kết quả có tối đa bao nhiêu dòng, và cơ sở của giới hạn đó là gì?
2. Có cột chuỗi dài, binary, array, map hoặc struct chứa dữ liệu không giới hạn không?
3. Kết quả được dùng để hiển thị, quyết định điều khiển hay xử lý hàng loạt?
4. Nếu nguồn tăng gấp nhiều lần, giới hạn kết quả còn đúng không?

Ví dụ, tổng theo 100 mã danh mục, mỗi dòng gồm một mã số và hai số tổng hợp, có giới hạn tốt hơn nhiều so với “lấy 100 dòng bất kỳ” chứa một cột JSON có thể dài hàng chục MB.

Có thể đặt chính sách ứng dụng: chỉ thu tối đa 1.000 dòng báo cáo, chỉ gồm mã ngắn và chỉ số vô hướng, loại bỏ cột payload. Mức 1.000 là lựa chọn minh họa, không phải ngưỡng an toàn chung của Spark. Một kiểm tra vượt ngưỡng hữu ích là lấy tối đa `ngưỡng + 1` dòng trên một schema đã được kiểm soát; nếu vượt, từ chối chuyển sang dạng cục bộ.

```python
def collect_small_numeric_report(report_df, max_rows=1000):
    # Hợp đồng của hàm: caller chỉ truyền các cột số vô hướng đã chọn.
    rows = report_df.limit(max_rows + 1).collect()
    if len(rows) > max_rows:
        raise ValueError("Báo cáo vượt giới hạn dòng cho driver")
    return rows
```

Hàm này không kiểm tra byte và không biến một schema tùy ý thành an toàn. `limit` giới hạn số bản ghi trong kết quả, không cam kết giới hạn số byte hoặc lượng công việc đọc, join, sắp xếp phía trước. Xem [tài liệu DataFrame.limit](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.limit.html).

## 5. Tạo dữ liệu thực hành ngay trong Spark

Khởi tạo một phiên thực hành cục bộ riêng. Nếu môi trường đã cung cấp biến `spark`, dùng phiên đó và không thay master của cụm.

```python
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.window import Window

spark = (
    SparkSession.builder
    .master("local[4]")  # Chỉ dành cho lab trên một máy.
    .appName("avoid-driver-centralization")
    .config("spark.sql.shuffle.partitions", "8")
    .getOrCreate()
)

N = 1_200_000
assert N % 100 == 0

events = (
    spark.range(0, N, 1, numPartitions=8)
    .withColumn("category", (F.col("id") % 100).cast("int"))
    .withColumn(
        "amount_cents",
        ((F.col("id") % 100) + 1).cast("long")
    )
    .withColumn("payload", F.repeat(F.lit("x"), 128))
)

events.printSchema()
```

`spark.range` tạo nguồn theo partition; bài không tạo trước một danh sách 1,2 triệu phần tử trong Python. `payload` minh họa cột làm rộng bản ghi. Số byte thực tế của DataFrame hoặc bộ nhớ không được suy ra chỉ từ 128 ký tự này.

Schema mong đợi:

```text
id: long
category: integer
amount_cents: long
payload: string
```

Các bất biến được suy ra từ cách sinh dữ liệu:

| Đại lượng | Giá trị kỳ vọng |
|---|---:|
| Số dòng | 1.200.000 |
| Miền `category` | 0 đến 99 |
| Số dòng mỗi danh mục | 12.000 |
| Miền `amount_cents` | 1 đến 100 |
| Tổng `amount_cents` | 60.600.000 |
| Trung bình `amount_cents` | 50,5 |
| Tổng của danh mục k | 12.000 × (k + 1) |

Lý do: mỗi chu kỳ 100 id có đủ các danh mục 0–99 và tổng số tiền là `1 + 2 + ... + 100 = 5.050`. Có 12.000 chu kỳ, nên tổng là `12.000 × 5.050 = 60.600.000`.

Nếu máy thực hành yếu, có thể giảm `N` xuống một bội số dương của 100 và tự tính lại các kỳ vọng. Những con số ở phần đối chiếu bên dưới giữ nguyên giả định `N = 1_200_000`.

## 6. Để Spark lọc và tổng hợp trước

Nhu cầu “tính tổng tiền” không cần toàn bộ giao dịch trong Python. Spark có thể tổng hợp theo partition rồi kết hợp các kết quả trung gian, sau đó trả một số nhỏ về driver.

```python
metrics = events.agg(
    F.count("*").alias("row_count"),
    F.sum("amount_cents").alias("total_cents"),
    F.avg("amount_cents").alias("avg_cents"),
    F.min("category").alias("min_category"),
    F.max("category").alias("max_category")
).first()

assert metrics["row_count"] == 1_200_000
assert metrics["total_cents"] == 60_600_000
assert metrics["avg_cents"] == 50.5
assert metrics["min_category"] == 0
assert metrics["max_category"] == 99
```

Ở đây một dòng gồm các giá trị vô hướng được thu về. Dữ liệu nguồn vẫn được xử lý bởi các task. Kết quả nhỏ không có nghĩa action miễn phí: nguồn, điều kiện lọc và các bước trước tổng hợp vẫn quyết định chi phí.

Tính cho một danh mục cũng giữ điều kiện lọc trong kế hoạch:

```python
category_7 = (
    events
    .filter(F.col("category") == 7)
    .agg(
        F.count("*").alias("row_count"),
        F.sum("amount_cents").alias("total_cents")
    )
    .first()
)

assert category_7["row_count"] == 12_000
assert category_7["total_cents"] == 96_000
```

Đối với nguồn thật, `sum` trên tập rỗng hoặc toàn null có thể trả null. Hợp đồng chất lượng cần nói rõ có được đổi null thành 0 hay không. Bộ dữ liệu tự tạo ở đây có ít nhất một dòng trong mỗi danh mục và không có null, nên các kỳ vọng trên không cần quy tắc thay thế đó.

## 7. Tổng hợp theo nhóm và chọn top-k

Nếu báo cáo cần tổng theo danh mục, hãy giữ kết quả ở dạng DataFrame để tiếp tục lọc, join hoặc ghi:

```python
category_totals = (
    events
    .groupBy("category")
    .agg(
        F.count("*").alias("row_count"),
        F.sum("amount_cents").alias("total_cents")
    )
)
```

Với bộ dữ liệu này, `category_totals` có đúng 100 dòng và chỉ gồm các cột số. Giới hạn đến từ miền danh mục đã biết, không đến từ từ khóa `groupBy`. Nếu nhóm theo `id`, kết quả vẫn có 1,2 triệu dòng.

Chọn năm danh mục có tổng lớn nhất:

```python
top_categories = (
    category_totals
    .orderBy(F.desc("total_cents"), F.asc("category"))
    .limit(5)
)

top_rows = top_categories.collect()
```

Kết quả kỳ vọng:

| category | row_count | total_cents |
|---:|---:|---:|
| 99 | 12.000 | 1.200.000 |
| 98 | 12.000 | 1.188.000 |
| 97 | 12.000 | 1.176.000 |
| 96 | 12.000 | 1.164.000 |
| 95 | 12.000 | 1.152.000 |

Việc thu năm dòng báo cáo có schema hẹp là hợp lý. Kết quả này không chứng minh việc thu toàn bộ `events` cũng hợp lý.

`orderBy` là phép sắp xếp của Spark, không tự biến DataFrame thành list Python. Với `orderBy(...).limit(k)`, Spark có thể chọn kế hoạch top-k; hãy đọc kế hoạch thay vì giả định mọi trường hợp đều sắp xếp và chuyển toàn bộ dữ liệu về driver. Dù đầu ra nhỏ, hệ thống vẫn có thể phải kiểm tra rất nhiều dòng đầu vào để xác định top-k.

Thứ tự thứ hai `category` làm rõ cách xử lý khi tổng bằng nhau. Nếu yêu cầu là giữ tất cả nhóm đồng hạng ở vị trí thứ năm, cần thiết kế bằng rank và chấp nhận đầu ra có thể lớn hơn năm dòng.

## 8. Xem mẫu với giới hạn dòng và độ rộng

Một mẫu dùng để chẩn đoán chỉ nên mang các trường cần xem. Giới hạn số dòng ở ngay kế hoạch chuyển dữ liệu:

```python
sample_view = (
    events
    .filter(F.col("id") < 20)
    .select(
        "id",
        "category",
        "amount_cents",
        F.substring("payload", 1, 16).alias("payload_preview")
    )
    .orderBy("id")
    .limit(20)
)

sample_rows = sample_view.collect()
assert len(sample_rows) == 20
```

Trong ví dụ này, cả số dòng lẫn nội dung trường hiển thị đều có giới hạn đã biết. `payload_preview` chỉ dùng để quan sát, không dùng thay `payload` khi biến đổi dữ liệu nghiệp vụ.

Hai mẫu sau có ý nghĩa khác nhau:

```python
# Chỉ hiển thị tối đa 20 dòng, cắt ngắn trường khi in.
events.select("id", "category", "amount_cents").show(20, truncate=True)

# Tạo một DataFrame lấy mẫu xác suất; số dòng không có trần cố định.
random_sample = events.sample(withReplacement=False, fraction=0.001, seed=42)

# Nếu cần thu để xem, vẫn đặt trần dòng và chọn schema hẹp.
random_preview = random_sample.select(
    "id", "category", "amount_cents"
).limit(100).collect()
```

Tỷ lệ lấy mẫu là kỳ vọng thống kê, không phải bảo đảm “chắc chắn có tối đa 1.200 dòng”. `show` giúp xem dữ liệu, nhưng cắt ngắn khi in không phải quy tắc làm sạch hoặc giới hạn kích thước dữ liệu nguồn.

Mẫu ngẫu nhiên cũng không đủ để phát hiện chắc chắn bản ghi cực rộng hiếm gặp. Khi schema cho phép chuỗi hoặc array tăng không giới hạn, cần hợp đồng dữ liệu và kiểm tra chất lượng phù hợp thay vì chỉ nhìn vài dòng đẹp.

## 9. Dùng join thay cho dictionary và danh sách khóa ở driver

Một yêu cầu thường gặp là gắn nhãn cho giao dịch bằng bảng danh mục. Tạo dimension nhỏ bằng Spark:

```python
category_dim = (
    spark.range(0, 100, 1, numPartitions=2)
    .select(F.col("id").cast("int").alias("category"))
    .withColumn(
        "parity_label",
        F.when(F.col("category") % 2 == 0, F.lit("even"))
         .otherwise(F.lit("odd"))
    )
)
```

Bảng này có một dòng cho mỗi mã 0–99; tính duy nhất suy ra trực tiếp từ `range`. Với dữ liệu thực, cần kiểm tra khóa trước khi kỳ vọng join bảo toàn số dòng.

Phản ví dụ sau vừa đưa dữ liệu tham chiếu về driver, vừa dễ dẫn đến vòng lặp trên tập giao dịch:

```python
# KHÔNG CHẠY trên nguồn lớn:
# labels = {r["category"]: r["parity_label"]
#           for r in category_dim.collect()}
# result = [(r["id"], labels[r["category"]])
#           for r in events.collect()]
```

Giữ hai phía trong Spark:

```python
enriched = events.join(category_dim, on="category", how="left")

label_totals = (
    enriched
    .groupBy("parity_label")
    .agg(
        F.count("*").alias("row_count"),
        F.sum("amount_cents").alias("total_cents")
    )
)

label_rows = label_totals.orderBy("parity_label").collect()
```

Kỳ vọng:

| parity_label | row_count | total_cents |
|---|---:|---:|
| even | 600.000 | 30.000.000 |
| odd | 600.000 | 30.600.000 |

Danh mục chẵn 0, 2, ..., 98 tương ứng số tiền lẻ 1, 3, ..., 99. Tổng một chu kỳ ở phía này là 2.500. Phía danh mục lẻ có tổng 2.550. Nhân với 12.000 chu kỳ cho ra các giá trị trên.

Nếu chỉ cần các giao dịch có danh mục hợp lệ, dùng semi join:

```python
eligible_keys = category_dim.filter(
    F.col("category") < 10
).select("category")

eligible_events = events.join(
    eligible_keys,
    on="category",
    how="left_semi"
)

unmatched_events = events.join(
    category_dim.select("category"),
    on="category",
    how="left_anti"
)
```

`left_semi` giữ các dòng phía trái có khóa khớp, không cần thu khóa thành list để truyền cho `isin`. `left_anti` phù hợp để tìm dòng không khớp. Với fixture, `eligible_events` có 120.000 dòng, tổng 660.000 cent; `unmatched_events` rỗng.

Một danh sách hằng vài mã do người viết mã xác định, chẳng hạn `isin(1, 2, 3)`, có thể hoàn toàn phù hợp. Vấn đề là dùng `collect()` để dựng danh sách có số lượng không được kiểm soát từ dữ liệu nguồn.

### Khi nào gợi ý broadcast join?

Vì dimension tự tạo chỉ có 100 dòng và hai trường ngắn, có thể cân nhắc:

```python
enriched_broadcast = events.join(
    F.broadcast(category_dim),
    on="category",
    how="left"
)
```

Broadcast join giữ việc xử lý fact phân tán; nó không yêu cầu đưa toàn bộ fact về Python. Phía broadcast phải đủ nhỏ cho quá trình tạo và phân phối quan hệ broadcast cũng như bộ nhớ mỗi executor. Không suy ra bảng “dimension” luôn nhỏ chỉ từ tên bảng.

Spark có cơ chế tự lựa chọn và có thể nhận gợi ý broadcast, nhưng loại join và kế hoạch cụ thể vẫn có ràng buộc. Hãy xem [hướng dẫn điều chỉnh hiệu năng Spark SQL](https://spark.apache.org/docs/3.5.10/sql-performance-tuning.html) và xác nhận bằng kế hoạch thực thi. Không ép broadcast một bảng tham chiếu đang tăng không giới hạn để tránh shuffle bằng mọi giá.

## 10. Ghi dữ liệu bằng writer phân tán

Nếu đích cần toàn bộ giao dịch đã làm giàu, hãy dùng writer thay vì thu toàn bộ về Python rồi ghi từng dòng.

Ví dụ dưới đây chỉ dành cho phiên `local[4]`. Đặt một thư mục lab mới, chưa tồn tại; chọn `errorifexists` để tránh ghi đè kết quả cũ ngoài ý muốn.

```python
# Chỉ cho lab cục bộ. Đổi tên thư mục khi thực hành lại.
lab_output = "./spark_driver_boundary_lab_run_01"

(
    enriched
    .select("id", "category", "amount_cents", "parity_label")
    .write
    .mode("errorifexists")
    .parquet(lab_output)
)
```

Kết quả Parquet thường là một thư mục với nhiều tệp dữ liệu và thông tin liên quan. Không có yêu cầu mặc định rằng mọi kết quả phải là một tệp đơn.

Trong cụm nhiều máy, thay đường dẫn lab bằng URI của hệ thống lưu trữ dùng chung mà executor truy cập được, đúng với connector và quyền của môi trường. Đường dẫn cục bộ trên driver không tự trở thành nơi lưu trữ dùng chung.

Nếu người tiêu thụ thực sự cần một tệp CSV nhỏ, hãy tạo báo cáo tổng hợp có giới hạn trước, rồi xử lý yêu cầu xuất tệp ở lớp phù hợp. Không dùng nhu cầu “mở bằng Excel” làm lý do gộp hàng trăm GB vào một task.

Số partition ghi cần cân bằng với kích thước dữ liệu và hệ thống đích. Quá nhiều partition có thể tạo tệp nhỏ; quá ít partition làm giảm khả năng song song. Điều chỉnh sau khi biết kích thước đầu ra dự kiến, thay vì đặt `coalesce(1)` cho mọi luồng.

## 11. `toLocalIterator` giảm đỉnh lưu giữ nhưng vẫn đi qua driver

`toLocalIterator()` cho phép nhận lần lượt các dòng, nhưng toàn bộ kết quả vẫn sẽ đi qua driver nếu bạn duyệt hết iterator. Tài liệu mô tả bộ nhớ có thể tương ứng partition lớn nhất; bật prefetch có thể cần tới hai partition lớn nhất. Xem [tài liệu DataFrame.toLocalIterator](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.toLocalIterator.html).

```python
# Chỉ minh họa trên báo cáo 100 dòng đã biết giới hạn.
for row in category_totals.orderBy("category").toLocalIterator(
    prefetchPartitions=False
):
    print(row["category"], row["total_cents"])
```

Điều gì vẫn cần kiểm soát?

- Một partition lệch lớn vẫn gây áp lực bộ nhớ.
- Phần xử lý Python trong vòng `for` chạy ở driver.
- Duyệt toàn bộ dữ liệu lớn vẫn tốn băng thông và thời gian.
- Tốc độ của API hoặc cơ sở dữ liệu được gọi trong vòng lặp có thể trở thành điểm nghẽn.

Các cách dùng sau làm mất lợi ích lưu giữ từng phần:

```python
# KHÔNG CHẠY với kết quả lớn:
# rows = list(events.toLocalIterator())
# saved = []
# for row in events.toLocalIterator():
#     saved.append(row)
```

Iterator phù hợp khi kết quả cuối cùng thực sự phải được tiêu thụ tuần tự tại driver, tổng lượng dữ liệu và partition đã có ngân sách, đồng thời không giữ lại mọi dòng. Nó không phải cách thay tên `collect` để tiếp tục xử lý hàng loạt bằng một máy.

## 12. pandas và Arrow: chọn đúng vị trí thực thi

`toPandas()` tạo một pandas DataFrame chứa toàn bộ kết quả tại driver; chỉ dùng khi kết quả dự kiến nhỏ. Xem [tài liệu DataFrame.toPandas](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.toPandas.html).

Một biểu đồ 100 danh mục có thể dùng pandas sau tổng hợp. Trong fixture, schema chỉ có ba trường số và miền danh mục cố định:

```python
# Đoạn tùy chọn: môi trường phải có pandas tương thích.
small_category_report = category_totals.select(
    "category", "row_count", "total_cents"
).orderBy("category")

report_pdf = small_category_report.toPandas()
assert len(report_pdf) == 100
```

Dòng `assert` sau chuyển đổi chỉ đối chiếu fixture; nó không bảo vệ bộ nhớ trước chuyển đổi. Với nguồn thật, giới hạn phải được xác lập hoặc kiểm tra trước khi gọi `toPandas`. Bật Arrow có thể cải thiện cách truyền dữ liệu giữa Spark và pandas, nhưng kết quả pandas vẫn là dữ liệu cục bộ và vẫn phải vừa bộ nhớ driver.

Cần phân biệt ba API:

| API | Nơi xử lý dữ liệu người dùng | Rủi ro cần lưu ý |
|---|---|---|
| `toPandas()` | Driver sau khi thu kết quả | Toàn bộ kết quả cục bộ |
| `mapInPandas()` | Python worker của các task trên executor | Kích thước batch, kiểu dữ liệu, bản sao trong hàm |
| `groupBy(...).applyInPandas()` | Python worker xử lý từng nhóm | Nhóm lớn hoặc lệch có thể không vừa bộ nhớ |

`mapInPandas` làm việc với iterator của các pandas batch và trả lại một Spark DataFrame. Đừng biến iterator đó thành list rồi ghép toàn bộ partition nếu mục tiêu là giữ giới hạn batch. Tham số giới hạn số record mỗi Arrow batch cũng không phải giới hạn byte cứng. Xem [tài liệu DataFrame.mapInPandas](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.mapInPandas.html).

Đối với grouped `applyInPandas`, một nhóm được đưa vào bộ nhớ để xử lý và có thể gây OOM khi nhóm rất lớn. Có nhiều nhóm không chứng minh mọi nhóm nhỏ. Xem [tài liệu GroupedData.applyInPandas](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.GroupedData.applyInPandas.html).

Nếu chỉ cần `amount_cents * 2`, dùng biểu thức Spark:

```python
doubled = events.withColumn(
    "double_amount_cents",
    F.col("amount_cents") * F.lit(2)
)
```

Không cần đưa pandas hay UDF vào một phép toán đã có sẵn. Các API Python chạy trên executor hữu ích khi có logic thư viện chuyên biệt, nhưng đòi hỏi thiết kế bộ nhớ ở cấp task.

## 13. Một dòng kết quả vẫn có thể rất lớn

Giới hạn dòng không giới hạn kích thước giá trị bên trong dòng. Một phép tổng hợp có thể tạo ra một array chứa hàng triệu phần tử:

```python
# PHẢN VÍ DỤ, KHÔNG CHẠY để tạo mảng lớn:
# one_huge_row = events.agg(
#     F.collect_list("payload").alias("all_payloads")
# )
# value = one_huge_row.first()
```

Ở đây `first()` chỉ nhận một dòng, nhưng `all_payloads` chứa dữ liệu của toàn bộ nguồn. Áp lực bộ nhớ có thể xuất hiện khi tạo trạng thái tổng hợp ở executor, trước cả lúc đưa kết quả về driver.

Các mẫu cùng nhóm rủi ro:

- `collect_list` giữ toàn bộ phần tử trong nhóm, kể cả phần tử lặp.
- `collect_set` loại phần tử trùng nhưng tập phân biệt vẫn có thể rất lớn.
- `array_agg`, cấu trúc map hoặc chuỗi ghép từ toàn bộ bản ghi có thể giấu dữ liệu lớn trong một ô.
- `groupBy("id")` với khóa gần như duy nhất không làm giảm đáng kể số dòng.
- `distinct().collect()` vẫn nguy hiểm nếu có rất nhiều giá trị phân biệt.

Nên giữ các giá trị chi tiết ở dạng nhiều dòng trong bảng quan hệ. Nếu báo cáo cần thống kê, dùng số đếm, tổng hoặc chỉ số đã xác định. Nếu cần một vài ví dụ mỗi nhóm, giới hạn dòng trong từng nhóm trước khi gom thành cấu trúc nhỏ, và chỉ gom khi thực sự cần dạng cấu trúc đó.

Ví dụ lấy ba id nhỏ nhất của mỗi danh mục:

```python
per_category_order = Window.partitionBy("category").orderBy("id")

three_per_category = (
    events
    .select("id", "category", "amount_cents")
    .withColumn("rn", F.row_number().over(per_category_order))
    .filter(F.col("rn") <= 3)
    .drop("rn")
)
```

Với 100 danh mục, đầu ra có đúng 300 dòng. Trong nguồn khác, giới hạn là `3 × số danh mục có dữ liệu`; nếu số danh mục tăng không giới hạn thì đầu ra tổng thể vẫn có thể lớn. Window còn có thể yêu cầu shuffle và sắp xếp, nên đầu ra nhỏ không xóa chi phí thượng nguồn.

Không thay `row_number` bằng `rank` hoặc `dense_rank` rồi mặc định vẫn có tối đa ba dòng mỗi nhóm. Khi có nhiều dòng đồng hạng, các hàm rank có thể giữ nhiều hơn số vị trí được chọn.

## 14. Một partition và một driver là hai vấn đề khác nhau

Phản ví dụ:

```python
# KHÔNG DÙNG như mặc định cho dữ liệu lớn:
# events.coalesce(1).write.parquet("some_output")
# events.repartition(1).write.parquet("some_other_output")
```

Cả hai hướng đều làm đầu ra có một partition. Task xử lý partition ấy thông thường chạy trên executor, không phải Python driver. Hệ thống vẫn có thể nghẽn vì chỉ còn một task ở phần cuối.

`coalesce(1)` có thể làm một phần công việc phía trước cũng chạy trên ít nút hơn. `repartition(1)` tạo shuffle nên công việc trước shuffle có thể song song, nhưng sau shuffle vẫn có một partition đích. Xem [tài liệu DataFrame.coalesce](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.coalesce.html).

Một trường hợp khác là window toàn cục:

```python
# PHẢN VÍ DỤ về điểm nghẽn, không cần thực thi trong lab:
# global_window = Window.orderBy("id")
# globally_numbered = events.withColumn(
#     "rn", F.row_number().over(global_window)
# )
```

Không có `partitionBy`, phép đánh số yêu cầu một thứ tự trên toàn bộ tập và Spark thường phải gom đầu vào window về một partition. Nếu nghiệp vụ cần thứ tự trong từng danh mục, thêm `partitionBy("category")` đúng nghĩa nghiệp vụ. Nếu nghiệp vụ thực sự cần thứ tự toàn cục, không được tự ý phân nhóm chỉ để tăng tốc; cần đánh giá lại thuật toán, quy mô và yêu cầu kết quả.

Một tổng vô hướng toàn cục như `sum` cũng có bước kết hợp cuối, nhưng bước đó có thể chỉ nhận các tổng trung gian nhỏ. Hình chữ “một” ở cuối kế hoạch chưa đủ để kết luận: hãy hỏi partition cuối nhận toàn bộ chi tiết hay chỉ trạng thái tổng hợp nhỏ.

Để chọn số partition ghi, xem đồng thời tổng kích thước đầu ra, độ lệch khóa, số task có thể chạy đồng thời và số tệp phù hợp cho đích. Không có một số partition cố định tốt cho mọi bảng.

## 15. Tránh vòng lặp điều khiển hàng loạt job

Một chương trình có thể không thu nhiều dữ liệu về driver nhưng vẫn mất khả năng mở rộng vì dùng driver để phát rất nhiều action:

```python
# PHẢN VÍ DỤ, không dùng cho báo cáo nhiều nhóm:
# totals = {}
# for category in range(100):
#     totals[category] = (
#         events.filter(F.col("category") == category)
#         .agg(F.sum("amount_cents").alias("total"))
#         .first()["total"]
#     )
```

Mỗi lượt yêu cầu một action riêng và có thể lặp lại công việc đọc hoặc tính toán. Khi số khóa tăng, chi phí điều phối và thời gian chờ tích lũy. `groupBy("category").agg(...)` biểu đạt cùng nhu cầu bằng một kế hoạch tổng hợp theo nhóm.

Tương tự, đừng lấy danh sách mọi khóa về driver rồi chạy một truy vấn, một lần ghi hoặc một lần gọi API cho từng khóa nếu có thể biểu đạt thành một phép xử lý theo tập hợp.

Cache có thể giảm việc tính lại một nhánh dùng nhiều lần, nhưng không sửa vòng lặp phát hàng nghìn job, không làm kết quả `collect` nhỏ hơn và không tăng bộ nhớ Python driver. Chỉ cache khi có tái sử dụng đủ rõ, có ngân sách bộ nhớ/lưu trữ, và biết lúc nào bỏ cache.

### Khi thực sự phải xử lý Python trên executor

Không phải mọi API RDD đều thu dữ liệu về driver:

```python
# Vẫn là biến đổi phân tán; chưa có action thu toàn bộ kết quả.
amounts_rdd = events.select("amount_cents").rdd.map(
    lambda row: row["amount_cents"]
)
```

Tuy nhiên, chuyển DataFrame sang RDD có thể mất cơ hội tối ưu biểu thức SQL và thêm chi phí chuyển đối tượng sang Python. Với phép toán sẵn có trong Spark SQL, ưu tiên biểu thức và hàm tích hợp. Tránh kết luận sai rằng chỉ cần thấy `.rdd` là dữ liệu đã về driver; hãy tìm action và nơi dữ liệu được tiêu thụ.

Một hàm chạy trên executor cũng phải giữ trạng thái có giới hạn. `rows = list(iterator)` bên trong `mapPartitions` chuyển vấn đề thành bộ nhớ executor theo partition. Không thu về driver không đồng nghĩa không có nguy cơ OOM.

Không gọi `spark.read`, `spark.sql` hoặc tạo job Spark lồng bên trong hàm xử lý từng dòng/task để tra cứu dữ liệu. Chuẩn bị DataFrame tham chiếu và join trong kế hoạch bên ngoài.

## 16. Ghi sang hệ thống ngoài từ executor cần hợp đồng vận hành

Nếu đích có connector Spark phù hợp, ưu tiên writer của connector. Khi phải tự tích hợp qua `foreachPartition`, hàm được thực thi theo partition trên executor và không trả toàn bộ dòng về driver.

Mã dưới đây là **khung thiết kế, không chạy nguyên trạng**. `open_sink_client` và `upsert_batch` là các điểm tích hợp giả định, không phải API sẵn có:

```python
# MÃ KHUNG: phải cài đặt client và hợp đồng đích trước khi dùng.
#
# from itertools import islice
#
# def write_partition(rows):
#     client = open_sink_client()  # Kết nối tạo tại executor.
#     try:
#         while True:
#             batch = list(islice(rows, 500))
#             if not batch:
#                 break
#             client.upsert_batch(
#                 [
#                     {
#                         "id": row["id"],  # Khóa nghiệp vụ ổn định.
#                         "amount_cents": row["amount_cents"]
#                     }
#                     for row in batch
#                 ]
#             )
#     finally:
#         client.close()
#
# events.select("id", "amount_cents").foreachPartition(write_partition)
```

Giới hạn 500 dòng ở đây chỉ minh họa batch; vẫn cần giới hạn kích thước bản ghi và byte mỗi yêu cầu theo API đích.

Các điều kiện cần làm rõ trước khi vận hành:

| Điều kiện | Vì sao liên quan đến tính phân tán |
|---|---|
| Client và thư viện có trên executor | Hàm không chạy trong tiến trình Python driver |
| Khóa ghi ổn định và upsert/idempotency phù hợp | Retry task có thể gửi lại cùng dữ liệu |
| Timeout và chính sách retry hữu hạn | Task không bị treo hoặc retry vô hạn |
| Số kết nối và tốc độ toàn cụm | Mỗi partition tự hạn tốc không tự bảo đảm quota chung |
| Batch hữu hạn, không giữ toàn partition | Tránh chuyển OOM từ driver sang executor |
| Theo dõi lỗi và đối chiếu dữ liệu đích | Action thành công chưa tự chứng minh không trùng hoặc không thiếu |

Không tuyên bố “exactly once” chỉ vì dùng `foreachPartition`. Một lần ghi bên ngoài có thể đã thành công trước khi task bị đánh dấu lỗi; Spark có thể thử lại. Thiết kế transaction, deduplication hoặc khóa idempotency tùy hệ thống đích.

Cũng không dùng `foreachPartition` để tăng số yêu cầu đến mức quá tải dịch vụ. Số partition, số task đồng thời và giới hạn toàn cụm phải phù hợp với năng lực đích. Nếu không có cơ chế phối hợp tốc độ thích hợp, ghi dữ liệu phân tán ra tầng trung gian rồi nạp bằng công cụ đích có thể dễ vận hành hơn.

## 17. Cấu hình bộ nhớ là hàng rào, không thay thế thiết kế

`spark.driver.maxResultSize` giới hạn tổng kích thước kết quả đã tuần tự hóa của các partition cho mỗi action; vượt mức có thể khiến job bị hủy. Giá trị mặc định trong Spark 3.5.10 là `1g`; `0` nghĩa là không giới hạn. Đây không phải trần bộ nhớ pandas hay Python. `spark.driver.memory` điều khiển bộ nhớ JVM driver; ở client mode cần đặt khi khởi chạy, chẳng hạn bằng `--driver-memory`, trước khi JVM đã chạy. Xem [cấu hình Spark](https://spark.apache.org/docs/3.5.10/configuration.html).

Không tăng ngưỡng hoặc tắt giới hạn chỉ để làm một lệnh thu dữ liệu lớn tiếp tục chạy. Hãy xác định tại sao ứng dụng cần toàn bộ kết quả, rồi tổng hợp, lọc, join hoặc ghi phân tán.

Nếu driver chỉ cần báo cáo nhỏ nhưng vẫn gặp sự cố, điều tra riêng tiến trình JVM, tiến trình Python và giới hạn tài nguyên của container hoặc máy chạy. Tăng heap JVM không tự cấp thêm bộ nhớ hữu dụng cho mọi thành phần.

Thứ tự xử lý hợp lý:

1. Xác định action và kết quả nào đang đi về driver.
2. Loại bỏ cột, dòng hoặc cấu trúc không cần thiết trước action.
3. Giữ xử lý hàng loạt trong Spark và ghi qua writer.
4. Đặt hợp đồng giới hạn cho kết quả thực sự cần cục bộ.
5. Định cỡ tài nguyên theo kết quả đo và cơ chế triển khai.

Không đưa lệnh cấu hình khởi chạy của một môi trường cụ thể vào mọi notebook rồi mặc định nó có hiệu lực. Kiểm tra cấu hình thực tế của phiên và môi trường đã triển khai.

## 18. Quan sát kế hoạch và dấu hiệu vận hành

Dùng `explain` trước action để xem hình dạng kế hoạch:

```python
category_totals.explain(mode="formatted")
enriched_broadcast.explain(mode="formatted")
three_per_category.explain(mode="formatted")
```

Các dấu hiệu nên tìm và câu hỏi tương ứng:

| Dấu hiệu | Câu hỏi cần trả lời |
|---|---|
| `Exchange` | Dữ liệu được chia lại vì join, aggregate, window hay yêu cầu partition nào? |
| `SinglePartition` | Partition này nhận dữ liệu chi tiết lớn hay kết quả trung gian nhỏ? |
| `HashAggregate` | Số nhóm và kích thước trạng thái tổng hợp có được kiểm soát không? |
| `BroadcastHashJoin` / `BroadcastExchange` | Phía broadcast có thực sự nhỏ và đúng khóa không? |
| `Window` và `Sort` | Có phân nhóm đúng nghiệp vụ, và nhóm lớn nhất có thể lớn đến đâu? |

Tên toán tử, số stage và số task có thể thay đổi theo cấu hình, optimizer và AQE. Không dùng một bản kế hoạch mẫu làm chuỗi ký tự phải khớp tuyệt đối. `explain` cũng không tự chứng minh đủ bộ nhớ cho hành động thu kết quả: cần đọc cả action trong mã gọi.

Khi người học chạy lab, có thể quan sát Jobs, Stages, SQL và Executors trong Spark UI. Chú ý số task, chênh lệch thời gian task, shuffle, spill, GC, kích thước kết quả và giai đoạn nhận kết quả. Xem [hướng dẫn Spark Web UI](https://spark.apache.org/docs/3.5.10/web-ui.html).

Tách các giả thuyết trước khi thay đổi:

| Hiện tượng | Giả thuyết cần kiểm tra | Hướng sửa theo nguyên nhân |
|---|---|---|
| Task đã gần xong nhưng Python driver tăng RAM mạnh | `collect`, `toPandas` hoặc dựng list/dict lớn | Giảm kết quả cục bộ, giữ xử lý trong Spark |
| Một task ghi chạy lâu, phần lớn executor rảnh | `coalesce(1)`, ít partition hoặc lệch phân bố | Xem phân bố và số partition |
| Một nhóm pandas gây lỗi bộ nhớ | Nhóm quá lớn hoặc lệch khóa | Đổi thuật toán, giới hạn/thiết kế nhóm đúng nghĩa |
| Rất nhiều job nhỏ từ cùng một vòng lặp | Action theo từng khóa | Tổng hợp/join theo tập hợp |
| Driver ổn nhưng executor spill hoặc OOM | Partition, trạng thái nhóm hoặc batch quá lớn | Giảm trạng thái, xử lý lệch, định cỡ task |
| Đích báo quá nhiều yêu cầu | Tổng concurrency của executor vượt quota | Điều phối tốc độ và chọn cơ chế nạp thích hợp |

Spill hoặc một task chậm không tự chứng minh có `collect`. Ngược lại, không thấy executor OOM cũng không chứng minh driver an toàn. Cần kết hợp mã nguồn, kế hoạch, log và số đo đúng tiến trình.

## 19. Ghép thành một luồng xử lý có ranh giới rõ ràng

Một luồng xử lý theo lô có thể tách đầu ra chi tiết và đầu ra báo cáo. Chi tiết tiếp tục nằm ở Spark; driver chỉ nhận số đối chiếu và báo cáo rất nhỏ.

Các biến `events` và `category_dim` được tạo từ fixture ở trên. Đoạn dưới đây là một ví dụ liền mạch, không phải kết quả đã thực thi:

```python
# 1. Loại payload vì sản phẩm đầu ra không cần trường này.
fact_input = events.select("id", "category", "amount_cents")

# 2. Join trong Spark; dimension của fixture có khóa duy nhất.
fact_output = fact_input.join(
    F.broadcast(category_dim),
    on="category",
    how="left"
)

# 3. Một dòng đối chiếu chỉ chứa các số vô hướng.
control = fact_output.agg(
    F.count("*").alias("row_count"),
    F.sum("amount_cents").alias("total_cents"),
    F.sum(
        F.when(F.col("parity_label").isNull(), F.lit(1))
         .otherwise(F.lit(0))
    ).alias("missing_label_count")
).first()

assert control["row_count"] == 1_200_000
assert control["total_cents"] == 60_600_000
assert control["missing_label_count"] == 0

# 4. Báo cáo có đúng 100 nhóm đối với fixture này.
report_output = (
    fact_output
    .groupBy("category")
    .agg(
        F.count("*").alias("row_count"),
        F.sum("amount_cents").alias("total_cents")
    )
)

# 5. Driver chỉ nhận top 5 hẹp, không nhận dữ liệu chi tiết.
dashboard_rows = (
    report_output
    .orderBy(F.desc("total_cents"), F.asc("category"))
    .limit(5)
    .collect()
)

assert len(dashboard_rows) == 5
assert dashboard_rows[0]["category"] == 99
assert dashboard_rows[0]["total_cents"] == 1_200_000

# 6. Chỉ dùng đường dẫn này trong phiên lab local.
# Mỗi lần thực hành phải chọn run_id mới chưa có.
run_root = "./spark_driver_boundary_lab_run_02"

(
    fact_output
    .write
    .mode("errorifexists")
    .parquet(run_root + "/detail")
)

(
    report_output
    .write
    .mode("errorifexists")
    .parquet(run_root + "/category_report")
)
```

Luồng trên có các ranh giới cụ thể:

- Dữ liệu chi tiết 1,2 triệu dòng đi từ nguồn Spark qua join đến writer.
- Driver nhận một dòng đối chiếu gồm ba số và năm dòng dashboard.
- Không có list chứa toàn bộ id, giao dịch hay payload.
- Không có partition ghi bị ép thành một chỉ để tạo một tệp.

Các action đối chiếu, thu top-k và ghi có thể làm Spark tính lại các nhánh liên quan. Bài minh họa ranh giới dữ liệu, không khẳng định đây là số action hay chiến lược cache tối ưu. Với luồng sản xuất, lựa chọn lưu trung gian, persist, checkpoint hoặc tái sử dụng phụ thuộc chi phí nguồn, tài nguyên và yêu cầu nhất quán.

Hai lệnh ghi Parquet là hai thao tác riêng. Ví dụ không cung cấp transaction nguyên tử cho cả hai thư mục và không phải giải pháp publish bảng lakehouse. Luồng sản xuất cần cơ chế commit, nhận diện lần chạy và xử lý khi chỉ một đầu ra đã ghi thành công.

### Chuyển yêu cầu báo cáo thành hợp đồng dữ liệu

Giả sử người dùng hỏi: “Cho tôi tổng tiền theo danh mục và vài dòng để kiểm tra”. Hợp đồng phù hợp có thể là:

| Sản phẩm | Hình dạng | Nơi tiêu thụ |
|---|---|---|
| Chi tiết đã làm giàu | Số dòng tăng theo nguồn | Bảng/tệp phân tán |
| Tổng theo danh mục | Tối đa số mã danh mục hợp lệ | Spark hoặc lớp báo cáo |
| Top 5 danh mục | Tối đa 5 dòng số liệu | Driver/dashboard |
| Mẫu kiểm tra | Tối đa 20 dòng với cột hiển thị giới hạn | Log hoặc màn hình lab |

Nếu ngày mai số danh mục tăng từ 100 lên một triệu, hợp đồng cho “tổng theo danh mục” thay đổi về khả năng thu cục bộ. Top 5 vẫn giới hạn đầu ra, nhưng việc tính top 5 có thể tốn hơn. Mẫu kiểm tra vẫn cần kiểm soát trường rộng. Mỗi sản phẩm có giới hạn riêng; không dùng một kết luận “báo cáo nhỏ” cho toàn bộ luồng.

## 20. Các kiểm tra người học có thể tự thực hiện

Các đoạn dưới đây là kiểm tra đối chiếu cho fixture. Chúng chưa được chạy trong quá trình biên soạn. Mỗi action đều có chi phí; trong vận hành thật cần gộp số đo hợp lý thay vì gọi lặp chỉ để in log.

### 20.1. Kiểm tra miền và số dòng mỗi nhóm

```python
group_control = category_totals.agg(
    F.count("*").alias("group_count"),
    F.min("row_count").alias("min_rows"),
    F.max("row_count").alias("max_rows"),
    F.sum("row_count").alias("all_rows"),
    F.sum("total_cents").alias("all_cents")
).first()

assert group_control["group_count"] == 100
assert group_control["min_rows"] == 12_000
assert group_control["max_rows"] == 12_000
assert group_control["all_rows"] == 1_200_000
assert group_control["all_cents"] == 60_600_000
```

Chỉ một dòng kết quả đi về Python. Để tránh hiểu nhầm, các kiểm tra này xác minh dữ liệu tự tạo và phép tính; chúng không đo RAM hoặc chứng minh mọi nguồn thật đều an toàn.

### 20.2. Kiểm tra join có nhân bản dòng hay không

Trong fixture, dimension có 100 khóa duy nhất. Khi dùng dimension thật, một khóa trùng có thể làm left join nhân bản giao dịch. Đây là lỗi chất lượng và cũng có thể làm kết quả lớn hơn dự kiến.

Một truy vấn kiểm tra khóa trùng không cần thu toàn bộ khóa lỗi:

```python
duplicate_dim_keys = (
    category_dim
    .groupBy("category")
    .count()
    .filter(F.col("count") > 1)
)

has_duplicate_key = len(
    duplicate_dim_keys.select("category").limit(1).collect()
) > 0

assert not has_duplicate_key
```

Kiểm tra chỉ thu tối đa một mã số. Công việc tìm khóa trùng vẫn có thể cần tổng hợp toàn bộ dimension. Nếu có lỗi, ghi tập khóa lỗi bằng Spark; chỉ lấy mẫu hẹp để chẩn đoán.

### 20.3. Đối chiếu tập được chọn và tập không khớp

```python
eligible_control = eligible_events.agg(
    F.count("*").alias("row_count"),
    F.sum("amount_cents").alias("total_cents")
).first()

assert eligible_control["row_count"] == 120_000
assert eligible_control["total_cents"] == 660_000

assert len(
    unmatched_events.select("id").limit(1).collect()
) == 0
```

Với danh mục 0–9, một chu kỳ có 10 giao dịch và tổng `1 + ... + 10 = 55`. Có 12.000 chu kỳ nên số dòng là 120.000 và tổng là 660.000.

### 20.4. Đọc lại sản phẩm lab bằng Spark

Nếu đã tự chạy phần ghi ở mục 19 thành công, đối chiếu tệp đầu ra mà không đưa chi tiết về Python:

```python
saved_detail = spark.read.parquet(run_root + "/detail")

saved_control = saved_detail.agg(
    F.count("*").alias("row_count"),
    F.sum("amount_cents").alias("total_cents")
).first()

assert saved_control["row_count"] == 1_200_000
assert saved_control["total_cents"] == 60_600_000
```

Số dòng và tổng tiền là hai bất biến hữu ích, nhưng không chứng minh đầy đủ mọi trường dữ liệu đều đúng. Đối với nguồn nghiệp vụ, bổ sung kiểm tra khóa, null, miền giá trị, thời điểm dữ liệu và quy tắc biến đổi phù hợp. Không cần thu toàn bộ bảng về driver để làm các kiểm tra theo tập hợp này.

## 21. Bài tập

Làm phần đề trước, sau đó dùng phần tự đối chiếu.

### Bài 1 — Chọn vị trí tính tổng

Một chương trình lấy toàn bộ `events.collect()`, rồi dùng `sum` của Python để tính tổng `amount_cents`.

- Viết lại để chỉ trả tổng và số dòng về driver.
- Nêu hai giá trị kỳ vọng của fixture.
- Giải thích vì sao một dòng kết quả nhỏ chưa chứng minh action đọc ít dữ liệu.

### Bài 2 — Lọc bằng một tập khóa

Một bảng tham chiếu chứa danh mục 0–9 được tạo từ `category_dim`. Người viết mã định thu các khóa về list rồi gọi `isin`.

- Thay bằng semi join.
- Tính số dòng và tổng tiền kỳ vọng.
- Nếu bảng tham chiếu có khóa trùng, semi join và inner join khác nhau thế nào về số dòng phía trái?

### Bài 3 — Nhận diện một dòng khổng lồ

Xem biểu thức không thực thi sau:

```python
# events.agg(
#     F.collect_list(F.struct("id", "payload")).alias("details")
# ).limit(1).collect()
```

- `limit(1)` có bảo đảm kết quả vừa bộ nhớ không?
- Áp lực bộ nhớ có thể xuất hiện ở những nơi nào?
- Nếu yêu cầu là lưu mọi chi tiết để truy vấn lại, đầu ra thích hợp là gì?

### Bài 4 — Đánh giá một lời đề xuất pandas

Một báo cáo nhóm theo `customer_id` có thể có 12 triệu khách hàng, gồm mã, tổng tiền và array id giao dịch. Một người đề xuất bật Arrow rồi `toPandas()`.

- Chỉ ra hai giới hạn cần làm rõ trước khi chuyển.
- Đề xuất cách tạo biểu đồ top 20 khách hàng mà không thu mọi khách hàng.
- Có thể dùng `assert len(pdf) < 1000` sau `toPandas` để bảo vệ bước chuyển không?

### Bài 5 — Phân biệt điểm nghẽn

Một job không có `collect` hoặc `toPandas`, nhưng gọi `coalesce(1)` trước ghi 400 GB Parquet. Chỉ một task chạy phần cuối.

- Dữ liệu có nhất thiết về driver không?
- Tăng số executor có tự làm task cuối song song hơn không?
- Cần thay đổi yêu cầu đầu ra hoặc phân vùng thế nào?

### Bài 6 — Iterator và tích lũy

Một ứng dụng duyệt `events.toLocalIterator()` và thêm mọi dòng vào `saved_rows`, sau đó dựng pandas từ `saved_rows`.

- Điểm nào làm mất lợi ích lưu giữ từng phần?
- Bỏ list nhưng gọi API tuần tự cho 1,2 triệu dòng đã giải quyết tính mở rộng chưa?
- Nêu điều kiện của một cách ghi từ executor an toàn khi có retry.

### Bài 7 — Top ba trong từng nhóm

Bạn cần tối đa ba giao dịch có số tiền cao nhất mỗi danh mục; khi bằng tiền, ưu tiên id nhỏ hơn.

- Viết window có phân nhóm và thứ tự rõ ràng.
- Với 100 danh mục, giới hạn tổng số dòng là bao nhiêu?
- Nếu thay `row_number` bằng `rank`, giới hạn đó còn chắc chắn đúng không?

## 22. Tự đối chiếu

**Bài 1.** Dùng `events.agg(F.count("*").alias("n"), F.sum("amount_cents").alias("s")).first()`. Kỳ vọng `n = 1_200_000`, `s = 60_600_000`. Spark vẫn phải thực hiện phần kế hoạch cần thiết để tính hai đại lượng; kích thước kết quả và chi phí đầu vào là hai khía cạnh khác nhau.

**Bài 2.** Dùng `events.join(category_dim.filter(F.col("category") < 10).select("category"), "category", "left_semi")`. Kỳ vọng 120.000 dòng và 660.000 cent. Semi join kiểm tra tồn tại và không nhân bản một dòng trái chỉ vì nhiều dòng phải cùng khóa; inner join tạo một dòng cho mỗi cặp khớp nên có thể nhân bản.

**Bài 3.** Không có bảo đảm. Một dòng chứa array của toàn bộ dữ liệu vẫn rất lớn. Trạng thái tổng hợp có thể quá lớn ở executor; kết quả khi thu về có thể quá lớn ở driver. Giữ chi tiết dưới dạng nhiều dòng và ghi bằng Spark vào bảng hoặc tệp phân tán.

**Bài 4.** Cần giới hạn số khách hàng và kích thước array trong mỗi dòng, cùng ngân sách bộ nhớ của biểu diễn cục bộ. Tạo tổng vô hướng theo khách hàng, chọn `orderBy(desc("total_cents"), asc("customer_id")).limit(20)`, chỉ chọn cột mã và tổng cần vẽ, rồi mới chuyển kết quả nhỏ. Kiểm tra `len` sau chuyển đổi xảy ra quá muộn để bảo vệ bước chuyển.

**Bài 5.** Task cuối thường ở executor. Thêm executor không tăng số task của partition duy nhất đó. Đánh giá lại nhu cầu một tệp, giữ nhiều partition đầu ra với kích thước phù hợp và để công cụ đọc xử lý một tập tệp.

**Bài 6.** `append` giữ lại toàn bộ dòng và tạo đỉnh bộ nhớ theo toàn tập. Bỏ list chỉ giảm lưu giữ; mạng và vòng lặp driver vẫn có thể giới hạn thông lượng. Ghi từ executor cần batch hữu hạn, giới hạn tổng concurrency, timeout, retry có kiểm soát và cơ chế idempotency/deduplication ở đích.

**Bài 7.** Một lời giải:

```python
top_three_window = (
    Window
    .partitionBy("category")
    .orderBy(F.desc("amount_cents"), F.asc("id"))
)

top_three_events = (
    events
    .select("id", "category", "amount_cents")
    .withColumn("rn", F.row_number().over(top_three_window))
    .filter(F.col("rn") <= 3)
    .drop("rn")
)
```

Giới hạn là 300 dòng khi có tối đa 100 danh mục. Nếu dùng rank với thứ tự không bảo đảm duy nhất, đồng hạng có thể làm vượt ba dòng mỗi nhóm. Trong mã trên, `id` là duy nhất nên thứ tự đã phá hòa; vẫn nên chọn `row_number` để diễn đạt trực tiếp yêu cầu “tối đa ba dòng”. Không cần thu 300 dòng về driver nếu đầu ra tiếp tục được join hoặc ghi bằng Spark.

## 23. Nguyên tắc áp dụng khi viết một luồng Spark

Trước khi hoàn thành một bước xử lý, kiểm tra ranh giới kết quả:

- **Tính theo tập hợp:** dùng filter, biểu thức, aggregate và join thay vòng lặp trên bản ghi tại driver.
- **Thu có hợp đồng:** chỉ chuyển kết quả đã giới hạn số dòng và độ rộng; tránh cột chứa tập hợp không giới hạn.
- **Ghi đúng nơi:** dùng writer phân tán cho dữ liệu chi tiết, giữ số partition phù hợp với đầu ra.
- **Xem đúng điểm nghẽn:** phân biệt driver, executor, partition lớn, nhóm lớn và nhiều job nhỏ.
- **Định cỡ sau khi rõ thuật toán:** cấu hình bộ nhớ và giới hạn kết quả hỗ trợ một thiết kế đã có ngân sách.

Một DataFrame lớn vẫn có thể xử lý tốt khi chi tiết tiếp tục phân tán và đầu ra cục bộ có giới hạn. Điểm cần quyết định trong mỗi action là: dữ liệu nào sẽ kết thúc ở driver, tại sao nó cần ở đó, và giới hạn của nó được chứng minh bằng điều gì?