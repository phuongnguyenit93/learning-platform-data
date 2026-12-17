# Quản lý kích thước tệp đầu ra và hiện tượng nhiều tệp nhỏ

## 1. Mục tiêu và phạm vi

Một luồng Spark có thể ghi xong nhanh nhưng để lại hàng trăm nghìn tệp rất nhỏ. Công việc tiếp theo phải liệt kê, mở và lập kế hoạch trên các tệp đó, khiến chi phí vận hành tăng dù tổng dung lượng dữ liệu chưa lớn.

Bài này giúp bạn:

- Phân biệt partition xử lý, phân vùng lưu trữ và tệp dữ liệu.
- Giải thích vì sao số task ghi không luôn bằng số tệp cuối cùng.
- Chọn cách dùng `coalesce`, `repartition`, `partitionBy` và `maxRecordsPerFile`.
- Ước lượng mức chia đầu ra từ dung lượng thực tế thay vì chỉ từ số dòng.
- Quan sát kích thước tệp, gộp tệp nhỏ và đối chiếu dữ liệu sau khi viết lại.
- Xây dựng chính sách đầu ra phù hợp cho ingest, xử lý theo lô và tầng lakehouse.

Ví dụ dùng **Spark/PySpark 3.5.10, Python 3.10, JDK 17**, theo mô hình PySpark cổ điển. Phần mã thực hành dùng Parquet theo đường dẫn trong phiên local; không cần cài một table format bổ sung.

Toàn bộ fixture, số liệu tính toán và tình huống trong bài là **dữ liệu tự tạo để giảng dạy**. Các đoạn mã chưa được chạy trong quá trình biên soạn. Những giá trị số tệp hoặc byte được nêu là mô hình, kỳ vọng có điều kiện hoặc ví dụ giả lập, không phải kết quả benchmark đã đo.

## 2. Ba khái niệm thường cùng được gọi là “partition”

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Partition xử lý | Một phần dữ liệu mà task của stage xử lý | DataFrame có 24 partition |
| Phân vùng lưu trữ | Nhóm dữ liệu theo giá trị cột ở lớp lưu trữ | `event_date=2025-01-01/region=0/` |
| Tệp dữ liệu | Một đối tượng vật lý chứa các bản ghi | Một tệp `part-....snappy.parquet` |

Một partition xử lý có thể chứa dữ liệu thuộc nhiều phân vùng lưu trữ. Khi ghi có `partitionBy`, task có thể tạo tệp trong nhiều thư mục.

Ngược lại, cùng một thư mục lưu trữ có thể nhận tệp từ nhiều task và nhiều lần append. Vì vậy:

```text
24 partition xử lý
không đồng nghĩa 24 thư mục lưu trữ
không luôn đồng nghĩa 24 tệp dữ liệu
```

`DataFrameWriter.partitionBy` tổ chức đầu ra theo các cột phân vùng. Với hệ thống tệp, cấu trúc thư mục có dạng tương tự Hive. Xem [tài liệu DataFrameWriter.partitionBy](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameWriter.partitionBy.html).

```mermaid
flowchart LR
    D[DataFrame] --> T1[Task ghi 1]
    D --> T2[Task ghi 2]
    T1 --> P1[Thư mục ngày A]
    T1 --> P2[Thư mục ngày B]
    T2 --> P1
    T2 --> P2
    P1 --> F1[Nhiều tệp dữ liệu]
    P2 --> F2[Nhiều tệp dữ liệu]
```

Trước khi đổi số partition, cần xác định mình muốn thay đổi **mức song song**, **cách chia thư mục** hay **kích thước tệp**. Các mục tiêu liên quan nhưng không phải một tham số duy nhất.

## 3. Vì sao nhiều tệp nhỏ gây tốn kém?

Chi phí đọc dữ liệu không chỉ gồm số byte nội dung. Mỗi tệp có thể kéo theo thao tác liệt kê, đọc metadata, mở kết nối hoặc yêu cầu tới hệ thống lưu trữ và xử lý footer của định dạng.

Một mô hình suy luận đơn giản:

```text
chi phí đọc
≈ chi phí liệt kê và lập kế hoạch
  + số tệp phải mở × chi phí mở
  + chi phí đọc nội dung
  + chi phí giải mã và tính toán
```

Đây không phải công thức benchmark chính xác. Hệ thống có cache, khả năng xử lý song song và chính sách lập kế hoạch riêng, nhưng mô hình giúp giải thích vì sao 100.000 tệp nhỏ có thể kém thuận lợi hơn một số lượng tệp vừa phải chứa cùng dữ liệu.

Tệp quá nhỏ có thể dẫn đến:

- Nhiều thao tác metadata hoặc request trên object storage.
- Nhiều công việc đọc nhỏ, tăng chi phí điều phối.
- Tỷ lệ metadata so với dữ liệu cao hơn.
- Quá trình compaction, sao chép, backup và quản lý snapshot phức tạp hơn.
- Việc khám phá schema hoặc phân vùng mất thời gian.

Tệp rất lớn cũng không tự động tốt. Nếu có quá ít đơn vị công việc hữu ích, mức song song giảm; ghi có thể xuất hiện task kéo dài, và một số tác vụ cập nhật/viết lại phải xử lý phạm vi lớn.

Với Parquet, còn có cấu trúc row group và khả năng chia công việc đọc. Không thể suy ra “một tệp luôn chỉ có một task đọc”. Cũng không thể suy ra “Spark gộp được nhiều tệp vào một input partition nên số tệp không còn quan trọng”.

Mục tiêu là một phân bố tệp phù hợp với dữ liệu, hệ thống lưu trữ và kiểu truy vấn, không phải ít tệp nhất có thể.

## 4. Số tệp đến từ những yếu tố nào?

Đối với ghi Parquet thông thường, mô hình gần đúng là:

```text
số tệp dữ liệu
≈ tổng theo từng task ghi và từng phân vùng lưu trữ có dữ liệu
   của số tệp mà writer cần tạo cho cặp đó
```

Nếu không chia thư mục, không có rollover và mỗi task có dữ liệu, một task thường tạo một tệp. Khi có `partitionBy`, cùng task có thể tạo một tệp cho mỗi tổ hợp giá trị mà nó chạm tới. Giới hạn số record mỗi tệp có thể làm phát sinh thêm tệp cho cùng tổ hợp.

Ví dụ tính toán có điều kiện, chưa chạy:

| Trường hợp | Mô hình kết quả |
|---|---|
| 20 task, không partitionBy, mỗi task có dữ liệu | Khoảng 20 tệp |
| 20 task, mỗi task chạm đủ 10 thư mục | Có thể khoảng 200 tệp |
| 10 thư mục, mỗi thư mục chỉ do một task ghi | Có thể khoảng 10 tệp |
| Một task có 25.000 dòng, giới hạn 10.000 dòng/tệp | Cần 3 tệp cho phần dữ liệu ấy |
| Append cùng mẫu đầu ra 100 lần | Tệp tích lũy qua 100 lần ghi |

Đây không phải hợp đồng số tệp tuyệt đối. Partition rỗng, cơ chế writer, commit, giới hạn record, retry được commit và engine/table format ảnh hưởng đến kết quả. Tệp thành công cần được đếm sau commit; không cộng mọi tệp tạm của các attempt như thể chúng đều thuộc bảng.

Tệp như `_SUCCESS`, metadata, transaction log hoặc checksum không phải tệp dữ liệu để tính trung bình kích thước Parquet. Khi so trước/sau, giữ cùng một định nghĩa.

## 5. Chọn mục tiêu kích thước từ dữ liệu đã ghi

Không có một kích thước chuẩn đúng cho mọi hệ thống. Một nhóm có thể bắt đầu đánh giá ở mức hàng trăm MiB mỗi tệp, rồi điều chỉnh theo workload. Con số này là giả thuyết vận hành, không phải bảo đảm hiệu năng.

Gọi:

- `B`: tổng byte dữ liệu đầu ra dự kiến, theo cùng định dạng và compression.
- `T`: byte mục tiêu mỗi tệp.
- `N`: số tệp gần đúng mong muốn.

Ước lượng ban đầu:

```text
N ≈ ceil(B / T)
```

Ví dụ giả lập: đầu ra 24 GiB, mục tiêu 256 MiB:

```text
24 GiB = 24 × 1.024 MiB = 24.576 MiB
N ≈ 24.576 / 256 = 96 tệp
```

Nếu chia thành 12 phân vùng lưu trữ bằng nhau, mỗi phân vùng có 2 GiB và cần khoảng 8 tệp ở mục tiêu đó. Nhưng nếu dữ liệu lệch giữa các phân vùng, cần tính theo từng phân vùng thay vì chia đều toàn bảng.

Một phân vùng chỉ có 12 MiB dữ liệu không thể tạo ra tệp 256 MiB nếu vẫn giữ nguyên ranh giới phân vùng và không chờ thêm dữ liệu. Các lựa chọn có thể là chấp nhận một tệp nhỏ, gộp cửa sổ ingest, thay grain phân vùng hoặc đánh giá lại nhu cầu phân vùng đó.

Ước lượng từ số dòng cần thêm giả định về byte mỗi dòng sau ghi:

```text
dòng mục tiêu mỗi tệp
≈ byte mục tiêu / byte đầu ra trung bình mỗi dòng
```

Schema, loại dữ liệu, entropy, thứ tự, compression và độ lệch làm giả định này thay đổi. Kích thước DataFrame trong bộ nhớ hoặc kích thước JSON nguồn không thay thế được byte Parquet đầu ra.

Đo một lần ghi đại diện, chọn mức chia ban đầu, ghi thử có kiểm soát và quan sát phân bố thực tế. Tránh biến một số dòng/tệp lấy từ bảng này thành quy tắc cố định cho mọi bảng.

## 6. Tạo fixture cho bài thực hành

Khởi tạo phiên lab riêng; nếu môi trường đã cung cấp `spark`, dùng phiên đó và chỉ đổi cấu hình trong phạm vi bạn kiểm soát.

```python
from pyspark.sql import SparkSession, functions as F

spark = (
    SparkSession.builder
    .master("local[4]")  # Chỉ dành cho lab một máy.
    .appName("output-file-sizing")
    .config("spark.sql.shuffle.partitions", "24")
    .config("spark.sql.adaptive.enabled", "false")
    .config("spark.sql.files.maxRecordsPerFile", "0")
    .getOrCreate()
)

N = 240_000

events = (
    spark.range(0, N, 1, numPartitions=24)
    .withColumn(
        "event_date",
        F.date_add(
            F.to_date(F.lit("2025-01-01")),
            (F.col("id") % 4).cast("int")
        )
    )
    .withColumn(
        "region",
        (F.floor(F.col("id") / 4) % 3).cast("int")
    )
    .withColumn(
        "amount_cents",
        ((F.col("id") % 100) + 1).cast("long")
    )
    .withColumn(
        "payload",
        F.sha2(
            F.concat(F.lit("payload-"), F.col("id").cast("string")),
            256
        )
    )
)
```

AQE được tắt trong lab để dễ đối chiếu mức chia đã chọn, không phải khuyến nghị tắt trong sản xuất. Giới hạn record/tệp được đặt bằng 0 để các ví dụ đầu không bị một cấu hình cũ làm rollover ngoài dự kiến.

Fixture được sinh trong Spark. `payload` là chuỗi hex tự tạo có biến thiên, không phải dữ liệu nhạy cảm. Cách sinh này không đại diện đầy đủ mức nén của mọi dữ liệu thật.

Các giá trị kỳ vọng:

| Đại lượng | Kỳ vọng |
|---|---:|
| Tổng số dòng | 240.000 |
| Ngày | 2025-01-01 đến 2025-01-04 |
| Region | 0, 1, 2 |
| Tổ hợp ngày × region | 12 |
| Dòng mỗi tổ hợp | 20.000 |
| Tổng `amount_cents` | 12.120.000 |
| Trung bình `amount_cents` | 50,5 |

Mỗi chu kỳ 12 id có đủ 12 tổ hợp ngày-region. Có 20.000 chu kỳ. Mỗi chu kỳ 100 id có tổng tiền 5.050 cent giả lập; có 2.400 chu kỳ nên tổng là `2.400 × 5.050 = 12.120.000`.

Kiểm tra bằng kết quả tổng hợp nhỏ:

```python
source_control = events.agg(
    F.count("*").alias("row_count"),
    F.sum("amount_cents").alias("total_cents")
).first()

assert source_control["row_count"] == 240_000
assert source_control["total_cents"] == 12_120_000
```

Bộ dữ liệu lab cố ý nhỏ để dễ ghi và kiểm tra. Nó minh họa cách thay đổi bố cục tệp, không nhằm tạo tệp đạt hàng trăm MiB.

## 7. Tạo một lần ghi đối chứng

Mọi đường dẫn dưới đây chỉ dành cho phiên `local[4]`. Chọn thư mục lab mới, chưa tồn tại; khi chạy lại, đổi `run_root`. Các ví dụ dùng `errorifexists`, không ghi đè dữ liệu đã có.

```python
run_root = "./spark_file_layout_lab_run_01"

many_path = run_root + "/plain_many"
coalesced_path = run_root + "/plain_coalesced"
shuffled_path = run_root + "/plain_shuffled"
partitioned_many_path = run_root + "/partitioned_many"
partitioned_clustered_path = run_root + "/partitioned_clustered"
record_cap_path = run_root + "/partitioned_record_cap"

(
    events
    .repartition(80)
    .write
    .mode("errorifexists")
    .option("compression", "snappy")
    .parquet(many_path)
)
```

Lần ghi đối chứng không chia thư mục nghiệp vụ. Với lab đã nêu, 80 partition có dữ liệu thường dẫn đến khoảng 80 tệp Parquet. Hãy đếm sau ghi thay vì viết một assertion số tệp tuyệt đối áp dụng cho mọi engine.

Đường dẫn trong cụm nhiều máy phải là URI lưu trữ dùng chung mà executor truy cập được, với connector và quyền phù hợp. Một thư mục cục bộ trên driver không tự trở thành vùng lưu trữ chung cho executor.

Đầu ra cần dùng trong sản xuất nên có quy ước định danh lần chạy, kiểm soát ghi lặp và cơ chế công bố rõ ràng. Chọn tên thư mục lab mới chỉ giúp thực hành không ghi đè; nó không thay thế thiết kế commit của một bảng.

## 8. Giảm partition bằng coalesce hoặc phân phối lại bằng repartition

### 8.1. `coalesce`: giảm số partition với chi phí shuffle thấp hơn

```python
(
    events
    .coalesce(8)
    .write
    .mode("errorifexists")
    .option("compression", "snappy")
    .parquet(coalesced_path)
)
```

`coalesce` thường dùng phụ thuộc hẹp để gom các partition hiện có, không phân phối lại toàn bộ dòng qua shuffle. Nếu yêu cầu tăng số partition, nó không tạo mức song song lớn hơn hiện tại. Giảm quá mạnh còn có thể làm phần xử lý liên quan chạy trên ít nút hơn. Xem [tài liệu DataFrame.coalesce](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.coalesce.html).

Nó phù hợp khi dữ liệu đã được lọc xuống nhỏ hơn, các partition không quá lệch và cần giảm số task ghi. Nó không bảo đảm kích thước từng partition hoặc tệp bằng nhau.

### 8.2. `repartition`: trả chi phí shuffle để chia lại

```python
(
    events
    .repartition(8)
    .write
    .mode("errorifexists")
    .option("compression", "snappy")
    .parquet(shuffled_path)
)
```

`repartition` có thể tăng hoặc giảm số partition và tạo bước phân phối lại. Khi chỉ định cột, phân vùng dựa trên các biểu thức đó. Xem [tài liệu DataFrame.repartition](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.repartition.html).

Chia lại không bảo đảm cân bằng byte: hai partition có số dòng gần nhau nhưng payload rất khác vẫn có thể tạo tệp lệch kích thước. Trước khi thêm shuffle chỉ để giảm tệp, cân nhắc chi phí ghi hiện tại, số byte cần di chuyển và lợi ích cho các lần đọc sau.

### 8.3. Vì sao không mặc định `coalesce(1)`?

Một partition cuối có thể tạo một tệp dữ liệu ở trường hợp không partitionBy và không rollover, nhưng phần cuối chỉ còn một task xử lý. Với dữ liệu lớn, đây có thể là điểm nghẽn.

```python
# PHẢN VÍ DỤ, không chạy như quy tắc chung:
# large_df.coalesce(1).write.parquet("one_file_for_everything")
```

Task ghi ấy thường chạy ở executor; không nên gọi nó là “thu toàn bộ về driver”. Vấn đề là mức song song và tải của task cuối.

Một báo cáo rất nhỏ cần xuất một tệp có thể chấp nhận cách này sau khi đã xác định giới hạn. Kho dữ liệu chi tiết thường cần nhiều tệp với kích thước hợp lý và khả năng đọc song song.

## 9. Chia thư mục có thể làm số tệp tăng mạnh

Ghi fixture theo ngày và region nhưng phân phối dòng rộng ra nhiều task:

```python
(
    events
    .repartition(24)
    .write
    .mode("errorifexists")
    .option("compression", "snappy")
    .partitionBy("event_date", "region")
    .parquet(partitioned_many_path)
)
```

Có 12 tổ hợp ngày-region. Nếu mỗi task chạm cả 12 tổ hợp, mô hình đơn giản là `24 × 12 = 288` tệp. Số thực tế cần được đo; phép nhân giúp nhận diện cơ chế phát sinh nhiều tệp.

Một phương án khác gom theo cột thư mục trước khi ghi:

```python
clustered_for_write = events.repartition(
    12, "event_date", "region"
)

(
    clustered_for_write
    .write
    .mode("errorifexists")
    .option("compression", "snappy")
    .partitionBy("event_date", "region")
    .parquet(partitioned_clustered_path)
)
```

Mỗi tổ hợp khóa được đưa về một partition xử lý. Hai tổ hợp khác nhau vẫn có thể cùng rơi vào một partition hash. Do đó, 12 tổ hợp không bảo đảm có đúng 12 task không rỗng.

Trong mô hình ghi Parquet đơn giản của lab, mỗi thư mục sẽ chủ yếu do một task ghi, nên kỳ vọng khoảng một tệp mỗi tổ hợp khi chưa có rollover. **Số partition xử lý và số thư mục không cần khớp một-một** để đạt đặc điểm này.

Bố cục thư mục có thể trông như:

```text
partitioned_clustered/
  event_date=2025-01-01/
    region=0/
      part-....snappy.parquet
    region=1/
      part-....snappy.parquet
    region=2/
      part-....snappy.parquet
  event_date=2025-01-02/
    ...
```

Cột phân vùng có thể được khôi phục từ đường dẫn khi Spark đọc từ gốc bộ dữ liệu. Nếu chỉ đọc một thư mục con, việc suy luận cột phụ thuộc gốc discovery; `basePath` giúp chỉ rõ ranh giới cần nhận diện. Xem [partition discovery của Parquet](https://spark.apache.org/docs/3.5.10/sql-data-sources-parquet.html#partition-discovery).

### Giới hạn của cách gom hoàn toàn theo cột phân vùng

Nếu một ngày-region có 500 GiB còn các tổ hợp khác rất nhỏ, đưa toàn bộ tổ hợp lớn vào một partition xử lý sẽ tạo task rất nặng. Cách giảm tệp này không phù hợp cho mọi quy mô.

Một phân vùng lưu trữ lớn thường cần nhiều task và nhiều tệp. Mục tiêu không phải luôn “mỗi thư mục một tệp”, mà là một số lượng tệp tương ứng với khối lượng của thư mục đó.

## 10. `maxRecordsPerFile` là trần số dòng, không phải mục tiêu byte

Cấu hình `spark.sql.files.maxRecordsPerFile` giới hạn số record ghi vào một tệp. Mặc định 0 nghĩa là không đặt giới hạn record theo cấu hình này. Xem [cấu hình Spark SQL](https://spark.apache.org/docs/3.5.10/configuration.html).

Có thể đặt riêng cho một lần ghi:

```python
(
    clustered_for_write
    .write
    .mode("errorifexists")
    .option("compression", "snappy")
    .option("maxRecordsPerFile", 5_000)
    .partitionBy("event_date", "region")
    .parquet(record_cap_path)
)
```

Trong đường ghi file của Spark 3.5.10, tùy chọn writer này được lấy trước giá trị cấu hình phiên. Xem [mã nguồn FileFormatWriter của Spark 3.5.10](https://github.com/apache/spark/blob/v3.5.10/sql/core/src/main/scala/org/apache/spark/sql/execution/datasources/FileFormatWriter.scala).

Mỗi tổ hợp fixture có 20.000 dòng. Nếu một writer xử lý toàn bộ tổ hợp đó, trần 5.000 dòng dẫn đến bốn phần dữ liệu, thay vì một. Với 12 tổ hợp, mô hình dự kiến là khoảng 48 tệp, chưa phải số đo thực tế.

Ba điều cần nhớ:

- Cùng 5.000 dòng, tệp chứa chuỗi dài và tệp chứa số nhỏ có thể khác byte đáng kể.
- Tùy chọn chỉ chia thêm khi đủ nhiều record; nó không gộp tệp đã nhỏ.
- Đặt ngưỡng quá thấp có thể tự tạo ra hiện tượng nhiều tệp nhỏ.

Giới hạn này hữu ích để hạn chế tệp quá lớn theo số dòng hoặc theo ràng buộc hệ thống tiêu thụ. Nếu mục tiêu là byte sau compression, cần hiệu chỉnh từ số đo và theo dõi phân bố thực tế.

Không nhầm nó với `spark.sql.files.maxPartitionBytes`: tham số sau liên quan cách Spark lập partition **đọc** cho nguồn file, không phải lệnh “ghi tệp đúng 128 MiB”.

## 11. Chọn cột phân vùng theo truy vấn và khối lượng

`partitionBy` có thể giúp loại bớt thư mục không liên quan khi truy vấn lọc theo cột phân vùng. Nhưng càng nhiều tổ hợp giá trị, dữ liệu càng dễ bị chia thành nhiều phần nhỏ.

| Cột dự định phân vùng | Câu hỏi cần trả lời |
|---|---|
| Ngày sự kiện | Truy vấn có thường lọc theo ngày? Mỗi ngày có đủ dữ liệu? |
| Giờ | Có cần độ hạt giờ? Dữ liệu mỗi giờ có quá ít không? |
| Region | Số region có giới hạn và truy vấn có dùng không? |
| Customer id | Có quá nhiều khách hàng với ít dữ liệu mỗi người không? |
| Event id hoặc timestamp chính xác | Có gần như một giá trị mỗi dòng không? |

Phản ví dụ:

```python
# KHÔNG CHẠY để tạo hàng trăm nghìn thư mục trong lab:
# events.write.partitionBy("id").parquet("too_many_directories")
```

Fixture có 240.000 id khác nhau. Phân vùng theo id sẽ chia nhỏ dữ liệu tới mức gần một dòng mỗi thư mục, dù trước đó chỉ có ít task xử lý.

Đánh giá số **tổ hợp**, không chỉ số giá trị từng cột. Nếu có dữ liệu cho 365 ngày và 1.000 tenant mỗi ngày, có thể có tới 365.000 tổ hợp ngày-tenant. Trên thực tế số tổ hợp có dữ liệu có thể ít hơn tích các miền, nên đo phân bố thực tế.

Nên ghi lại:

- Số phân vùng lưu trữ có dữ liệu trong một lần ghi và trong toàn bảng.
- Byte và số tệp mỗi phân vùng.
- Tần suất truy vấn lọc theo các cột đó.
- Tần suất append, cập nhật và dữ liệu đến muộn.
- Mức lệch giữa phân vùng lớn nhất và các phân vùng điển hình.

Một tenant nhỏ có thể không cần thư mục riêng trong mọi tầng. Có thể giữ tenant làm cột dữ liệu và chọn kỹ thuật bố trí phù hợp với hệ thống, thay vì buộc mọi tiêu chí lọc trở thành thư mục.

## 12. Chia nhiều writer cho phân vùng lớn

Nếu một phân vùng lưu trữ lớn cần khoảng 16 tệp, cần đủ đơn vị xử lý hữu ích để nhiều task ghi vào cùng thư mục. Có thể cân nhắc phân phối thêm theo một thành phần phụ trong kế hoạch, rồi chỉ giữ các cột nghiệp vụ làm phân vùng lưu trữ.

Ví dụ ý tưởng trên fixture:

```python
with_writer_shard = events.withColumn(
    "_writer_shard",
    F.pmod(F.xxhash64("id"), F.lit(4)).cast("int")
)

distributed_for_write = (
    with_writer_shard
    .repartition(24, "event_date", "region", "_writer_shard")
    .drop("_writer_shard")
)

# Nếu tự thử, phải ghi tới một đường dẫn lab mới:
# distributed_for_write.write.mode("errorifexists") \
#     .partitionBy("event_date", "region") \
#     .parquet(run_root + "/partitioned_multi_writer")
```

Thành phần phụ chỉ điều khiển phân phối ở ví dụ, không tạo thêm tầng thư mục vì không truyền cho `partitionBy`. Không dùng `_writer_shard` như khóa nghiệp vụ.

Bốn giá trị phụ không bảo đảm đúng bốn tệp cho mỗi thư mục. Các nhóm có thể cùng rơi vào một partition hash, dữ liệu có thể lệch, writer có thể rollover và cơ chế ghi của bảng có thể yêu cầu phân phối khác. Cần kiểm tra kế hoạch cùng số tệp thực tế.

Ví dụ này dành cho ghi Parquet theo đường dẫn trong phạm vi bài. Khi dùng DataSource V2 hoặc table format, writer có thể có yêu cầu distribution, clustering và file sizing riêng. Ưu tiên cơ chế được hỗ trợ của hệ thống đó thay vì áp dụng một mẹo Spark giống nhau cho mọi bảng.

Nếu khối lượng giữa các phân vùng chênh lệch rất lớn, một số lượng shard cố định cho mọi khóa cũng chưa tối ưu. Phân vùng nhỏ có thể bị chia vụn còn phân vùng lớn vẫn quá nặng. Chính sách theo byte của từng nhóm hoặc công cụ compaction của bảng có thể phù hợp hơn.

## 13. Đếm tệp và đo byte vật lý sau khi ghi

Không thể đánh giá bố cục chỉ từ `df.rdd.getNumPartitions()`. Cần inventory các tệp dữ liệu đã được commit.

Hàm dưới đây chỉ dành cho **lab nhỏ dùng PySpark cổ điển**. Nó gọi Hadoop FileSystem qua JVM và giữ metadata trong Python với trần số mục. Đây không phải thiết kế inventory cho hàng triệu tệp hay Spark Connect.

```python
def lab_parquet_inventory(root, max_entries=20_000):
    jvm = spark.sparkContext._jvm
    hconf = spark.sparkContext._jsc.hadoopConfiguration()
    root_path = jvm.org.apache.hadoop.fs.Path(root)
    fs = root_path.getFileSystem(hconf)

    iterator = fs.listFiles(root_path, True)
    metadata = []
    scanned_entries = 0

    while iterator.hasNext():
        status = iterator.next()
        scanned_entries += 1
        if scanned_entries > max_entries:
            raise ValueError(
                "Vượt phạm vi inventory lab; dùng metadata/inventory "
                "phù hợp cho hệ thống lớn"
            )

        path = status.getPath()
        if path.getName().endswith(".parquet"):
            metadata.append(
                (
                    path.toString(),
                    int(status.getLen()),
                    path.getParent().toString()
                )
            )

    return spark.createDataFrame(
        metadata,
        "file_path string, size_bytes long, storage_dir string"
    )
```

Chỉ gọi sau khi lần ghi lab hoàn thành và không có writer đồng thời trên đường dẫn đó. Bộ lọc đuôi `.parquet` phù hợp với đầu ra lab; một bảng thật cần biết tập tệp nào thuộc snapshot hợp lệ, không chỉ dựa vào tên tệp.

`FileSystem.listFiles` hỗ trợ liệt kê tệp theo đường dẫn và cờ đệ quy. Xem [API Hadoop FileSystem](https://hadoop.apache.org/docs/r3.3.4/api/org/apache/hadoop/fs/FileSystem.html).

Tạo báo cáo tổng quát:

```python
def summarize_lab_files(file_inventory, small_threshold_bytes):
    return (
        file_inventory
        .agg(
            F.count("*").alias("file_count"),
            F.sum("size_bytes").alias("total_bytes"),
            F.min("size_bytes").alias("min_bytes"),
            F.avg("size_bytes").alias("avg_bytes"),
            F.max("size_bytes").alias("max_bytes"),
            F.percentile_approx(
                "size_bytes", [0.1, 0.5, 0.9], 10_000
            ).alias("p10_p50_p90_bytes"),
            F.sum(
                F.when(
                    F.col("size_bytes") < small_threshold_bytes,
                    F.lit(1)
                ).otherwise(F.lit(0))
            ).alias("small_file_count")
        )
        .withColumn(
            "small_file_ratio",
            F.when(
                F.col("file_count") > 0,
                F.col("small_file_count") / F.col("file_count")
            )
        )
    )

many_inventory = lab_parquet_inventory(many_path)
clustered_inventory = lab_parquet_inventory(
    partitioned_clustered_path
)

# 128 KiB chỉ là ngưỡng minh họa cho lab nhỏ.
summarize_lab_files(many_inventory, 128 * 1024).show(
    truncate=False
)
summarize_lab_files(clustered_inventory, 128 * 1024).show(
    truncate=False
)
```

Không có tệp thì một số aggregate trả null; cần phân biệt “bộ dữ liệu rỗng hợp lệ” với “không tìm thấy đầu ra mong đợi”. Hàm không biến đường dẫn sai hoặc lần ghi lỗi thành kết quả thành công.

Trong sản xuất, dùng metadata của table format, inventory của hệ thống lưu trữ hoặc cơ chế phân tán phù hợp. Không lấy hàng triệu đường dẫn về list tại driver chỉ để viết một báo cáo nhỏ.

## 14. Nhìn phân bố theo từng phân vùng lưu trữ

Trung bình toàn bảng có thể che khuất hàng nghìn thư mục rất nhỏ. Đo thêm số tệp và byte theo thư mục cuối:

```python
folder_profile = (
    clustered_inventory
    .groupBy("storage_dir")
    .agg(
        F.count("*").alias("file_count"),
        F.sum("size_bytes").alias("total_bytes"),
        F.min("size_bytes").alias("min_bytes"),
        F.max("size_bytes").alias("max_bytes")
    )
)

folder_profile.orderBy(
    F.desc("file_count"), F.desc("total_bytes")
).show(20, truncate=False)
```

Với fixture, thư mục cuối là tổ hợp ngày-region. Trong hệ thống khác, cần chọn đúng grain của phân vùng bảng; thư mục cha trực tiếp chưa chắc luôn tương ứng một phân vùng nghiệp vụ.

Các chỉ số nên giữ trong DataOps:

| Chỉ số | Điều nó giúp phát hiện |
|---|---|
| Tổng số tệp dữ liệu hợp lệ | Tăng trưởng metadata và file count |
| Tổng byte | Quy mô dữ liệu thực |
| p10, p50, p90, min, max kích thước | Tệp rất nhỏ hoặc rất lớn bị che bởi trung bình |
| Tỷ lệ tệp dưới ngưỡng | Mức phân mảnh theo số lượng |
| Tỷ trọng byte nằm trong tệp nhỏ | Phân biệt nhiều tệp vụn với phần lớn dữ liệu đều vụn |
| Số tệp/byte mỗi phân vùng | Phân vùng bị chia quá nhỏ hoặc hot partition |
| Tốc độ tạo tệp theo thời gian | Lỗi thiết kế append, micro-batch hoặc backfill |

Ví dụ giả lập: một bảng có 9.900 tệp 20 KiB và 100 tệp 256 MiB. Tệp nhỏ chiếm 99% số tệp, nhưng phần byte của chúng nhỏ hơn nhiều so với nhóm 256 MiB. Cần cả số lượng lẫn byte để đánh giá lợi ích compaction và chi phí liệt kê.

Ngưỡng “nhỏ” nên có phạm vi áp dụng: bảng nào, tầng nào, loại tệp nào và thời điểm nào. Một phân vùng đang nhận dữ liệu có thể chưa đủ lớn; một phân vùng đã đóng nhiều ngày nhưng vẫn có hàng nghìn tệp vụn cần chính sách khác.

## 15. AQE hỗ trợ mức chia nhưng không cam kết byte tệp

AQE có thể gộp các shuffle partition nhỏ dựa trên số liệu lúc chạy. `spark.sql.adaptive.advisoryPartitionSizeInBytes` là mục tiêu tham khảo cho partition trong tối ưu thích nghi, không phải kích thước tệp Parquet sau nén. Xem [AQE trong hướng dẫn tối ưu Spark SQL](https://spark.apache.org/docs/3.5.10/sql-performance-tuning.html#adaptive-query-execution).

Một đoạn cấu hình để thảo luận, không phải bộ tham số bắt buộc cho mọi pipeline:

```python
# Chỉ thay trong phiên lab mà bạn kiểm soát.
spark.conf.set("spark.sql.adaptive.enabled", "true")
spark.conf.set(
    "spark.sql.adaptive.coalescePartitions.enabled", "true"
)
spark.conf.set(
    "spark.sql.adaptive.advisoryPartitionSizeInBytes",
    str(64 * 1024 * 1024)
)
```

Cần xem cả chính sách ưu tiên mức song song và kế hoạch cụ thể. Không suy ra một tham số 64 MiB sẽ tạo mọi tệp đầu ra đúng 64 MiB.

Những khác biệt vẫn tồn tại:

- Byte shuffle và byte định dạng cột sau compression không giống nhau.
- Một task có thể ghi vào nhiều thư mục.
- Giới hạn record hoặc cơ chế writer có thể chia thêm tệp.
- Phân bố cột lưu trữ và các lần append quyết định số tệp tích lũy.
- Không phải mọi kế hoạch chia partition rõ ràng đều được AQE xử lý giống nhau.

Các ví dụ trước đặt AQE tắt để dễ đối chiếu. Nếu bật rồi làm lại, tạo lại truy vấn, ghi đường dẫn mới và ghi nhận chế độ thực tế. Đừng so số tệp từ hai cấu hình khác nhau như thể chỉ thay đổi một lệnh `coalesce`.

### Cấu hình đọc không sửa dữ liệu đã ghi

Spark có thể ghép nhiều tệp nhỏ vào một input partition để đọc, tùy cách lập kế hoạch nguồn file. Điều đó không viết lại các tệp nhỏ trong storage và không loại bỏ mọi chi phí mở/liệt kê.

Vì vậy, điều chỉnh tham số đọc là một hướng riêng với chỉnh writer hoặc compaction. Cần đo đúng phần chi phí đang gặp: lập kế hoạch, mở tệp, đọc, shuffle hay ghi.

## 16. Append nhiều lần và micro-batch làm tệp tích lũy

Một lần ghi có ít tệp chưa bảo đảm bảng sẽ ít tệp sau một tháng. Các lần append thường tạo tệp mới; chúng không tự nối byte vào tệp Parquet cũ theo cách một tệp văn bản đơn giản có thể được nối.

Ví dụ tính toán độc lập: cứ 5 phút có một lần ghi, mỗi lần chạm 12 phân vùng và tạo một tệp trong mỗi phân vùng.

```text
số lần ghi mỗi ngày = 24 × 60 / 5 = 288
số tệp mới mỗi ngày = 288 × 12 = 3.456
```

Nếu mỗi lần chỉ có ít dữ liệu, tất cả có thể là tệp nhỏ dù mỗi phân vùng chỉ nhận một tệp trong từng lần ghi.

Các hướng đánh giá:

| Tình huống | Hướng cần cân nhắc |
|---|---|
| Luồng batch quá nhỏ, độ trễ cho phép tăng | Gộp cửa sổ xử lý để có nhiều dữ liệu mỗi lần |
| Streaming cần độ trễ thấp | Chấp nhận tệp nhỏ ban đầu và có cơ chế tối ưu sau |
| Dữ liệu đến muộn nhiều ngày | Theo dõi tệp mới theo các phân vùng lịch sử bị chạm |
| Backfill chia quá nhiều job nhỏ | Điều phối theo phạm vi đủ lớn và kiểm soát lần ghi lặp |
| Nhiều writer cùng bảng | Dùng cơ chế commit, concurrency và tối ưu của bảng |

Tăng khoảng thời gian micro-batch có thể giảm tần suất ghi nhưng ảnh hưởng độ trễ và khối lượng mỗi batch. Không thay đổi mà bỏ qua SLA.

Một pipeline cần nhận diện lần chạy và kiểm soát ghi lặp. Chạy lại cùng dữ liệu bằng append có thể tạo cả tệp mới lẫn bản ghi trùng; giảm file count sau đó không tự sửa tính đúng.

## 17. Compaction: viết lại dữ liệu thành bố cục phù hợp hơn

Compaction đọc các tệp dữ liệu nhỏ và viết lại thành một tập tệp khác có bố cục tốt hơn. Nó là một phép viết lại dữ liệu, không chỉ đổi tên tệp.

Với Parquet, không nối nhị phân nhiều tệp bằng công cụ `cat`, copy nối tiếp hoặc thao tác tương tự rồi coi kết quả là một tệp Parquet hợp lệ. Định dạng có metadata và cấu trúc riêng; hãy dùng reader/writer hoặc công cụ hỗ trợ định dạng.

Phản ví dụ nguy hiểm do đọc lười và ghi đè cùng nguồn:

```python
# KHÔNG CHẠY:
# old = spark.read.parquet(existing_path)
# old.coalesce(8).write.mode("overwrite").parquet(existing_path)
```

Việc tạo biến `old` chưa đọc xong toàn bộ dữ liệu. Ghi đè đường dẫn đang là nguồn có thể xóa các tệp trước khi task cần đọc, gây lỗi hoặc mất dữ liệu. Không giải quyết vấn đề này bằng cách giả định `cache()` luôn bảo vệ đầy đủ trong mọi tình huống.

Trong lab, ghi sang đường dẫn mới:

```python
compacted_path = run_root + "/partitioned_compacted"

old_layout = spark.read.parquet(partitioned_many_path)

(
    old_layout
    .repartition(12, "event_date", "region")
    .write
    .mode("errorifexists")
    .option("compression", "snappy")
    .partitionBy("event_date", "region")
    .parquet(compacted_path)
)

new_layout = spark.read.parquet(compacted_path)
```

Ví dụ giữ nguyên các phân vùng nghiệp vụ và gom tổ hợp nhỏ của fixture. Với phân vùng lớn, chọn mức chia phù hợp thay vì dồn mọi dữ liệu cùng khóa vào một task.

Đây là tạo **một bản đầu ra mới để đối chiếu**, chưa phải công bố thay thế một bảng đang có người đọc. Không append bản compacted trở lại cùng nguồn rồi giữ cả hai tập tệp, vì như vậy có thể nhân đôi dữ liệu.

## 18. Đối chiếu dữ liệu sau khi viết lại

Số tệp ít hơn chưa đủ để kết luận compaction thành công. Cần đối chiếu cả dữ liệu và bố cục.

Đối với fixture:

```python
canonical_columns = [
    "id", "event_date", "region", "amount_cents", "payload"
]

left_data = old_layout.select(*canonical_columns)
right_data = new_layout.select(*canonical_columns)

# So tên và kiểu cột theo cùng thứ tự; không dựa vào thứ tự đọc tự nhiên.
assert (
    left_data.schema.simpleString()
    == right_data.schema.simpleString()
)

left_control = left_data.agg(
    F.count("*").alias("row_count"),
    F.sum("amount_cents").alias("total_cents")
).first()

right_control = right_data.agg(
    F.count("*").alias("row_count"),
    F.sum("amount_cents").alias("total_cents")
).first()

assert left_control.asDict() == right_control.asDict()
assert right_control["row_count"] == 240_000
assert right_control["total_cents"] == 12_120_000

# exceptAll giữ ngữ nghĩa bản sao; hai phía đã chọn cùng thứ tự cột.
missing = left_data.exceptAll(right_data).limit(1).count()
extra = right_data.exceptAll(left_data).limit(1).count()

assert missing == 0
assert extra == 0
```

Hai phép `exceptAll` là đối chiếu chi tiết phù hợp cho lab. Chúng có thể tốn shuffle đáng kể trên bảng rất lớn; quy trình sản xuất cần chiến lược kiểm chứng theo snapshot, phân vùng và hợp đồng dữ liệu phù hợp. Chỉ count và sum có thể bỏ sót các lỗi hoán đổi, thay đổi trường hoặc bản ghi bù trừ.

Đo bố cục mới:

```python
before_inventory = lab_parquet_inventory(
    partitioned_many_path
)
after_inventory = lab_parquet_inventory(compacted_path)

summarize_lab_files(before_inventory, 128 * 1024).show(
    truncate=False
)
summarize_lab_files(after_inventory, 128 * 1024).show(
    truncate=False
)
```

Không kỳ vọng tổng byte trước và sau bằng nhau tuyệt đối. Compression, metadata, cách gom dòng và số footer có thể làm kích thước thay đổi dù tập bản ghi giống nhau.

Bài không yêu cầu đo thời gian để tuyên bố tăng tốc. Nếu bạn tự so hiệu năng đọc, giữ cùng truy vấn, cùng cột, điều kiện lọc, môi trường và chính sách cache; ghi nhận cả thời gian lập kế hoạch và thực thi khi công cụ cho phép.

## 19. Công bố đầu ra và bảo trì bảng lakehouse

Đường dẫn Parquet thuần và bảng có transaction không có cùng cơ chế quản lý tệp.

Với bộ dữ liệu theo đường dẫn, việc tạo bản compacted ở đường dẫn mới chưa tự chuyển người đọc sang bản mới. Luồng công bố cần có ranh giới nhất quán: phạm vi dữ liệu nào đã được xác nhận, người đọc sử dụng phiên bản nào, cách xử lý writer đồng thời và cách quay lại khi có sự cố.

Không giả định đổi tên thư mục trên mọi object storage là thao tác nguyên tử giống nhau. Hành vi phụ thuộc filesystem, connector và cơ chế publish. Không tự xóa tập tệp cũ chỉ vì bản mới có đủ số dòng trong một kiểm tra đơn giản.

Với table format như Delta Lake, Iceberg hoặc Hudi, tập tệp hợp lệ được quản lý bởi metadata, snapshot hoặc transaction của bảng. Không di chuyển/xóa tệp dữ liệu trực tiếp để “tối ưu” bên ngoài giao thức bảng.

Ví dụ, Delta Lake cung cấp cơ chế compaction và các tùy chọn tối ưu bố cục riêng. Cú pháp, phiên bản và tính năng hỗ trợ cần được đối chiếu với hệ thống đã triển khai. Xem [tài liệu tối ưu Delta Lake](https://docs.delta.io/optimizations-oss/).

| Thao tác | Câu hỏi phải rõ trước khi vận hành |
|---|---|
| Viết lại tệp nhỏ | Snapshot hoặc phạm vi nào được viết lại? |
| Commit kết quả | Có xử lý xung đột với writer khác không? |
| Đọc đồng thời | Người đọc thấy tập tệp nhất quán nào? |
| Xóa tệp cũ | Có còn snapshot, time travel hoặc job đọc cần chúng không? |
| Lập lịch tối ưu | Khi nào dữ liệu đủ ổn định và đủ lợi ích để viết lại? |

Compaction và dọn tệp cũ là hai việc khác nhau. Sau một commit tối ưu, tệp cũ có thể vẫn cần được giữ theo chính sách retention hoặc snapshot. Không suy ra “đã có tệp mới nên xóa ngay tệp cũ”.

`OPTIMIZE` hoặc lệnh tương tự không phải câu lệnh phổ quát có sẵn cho mọi đường dẫn Parquet trong Spark. Chỉ dùng cú pháp được table format/engine và phiên bản thực tế hỗ trợ.

## 20. Xây dựng chính sách kích thước tệp theo vòng đời dữ liệu

Một chính sách có thể tách dữ liệu đang nhận và dữ liệu đã ổn định:

| Phạm vi | Đặc điểm | Chính sách có thể đánh giá |
|---|---|---|
| Dữ liệu mới trong cửa sổ ingest | Chưa đủ khối lượng, cần độ trễ thấp | Chấp nhận tệp ban đầu nhỏ, theo dõi tốc độ phát sinh |
| Phân vùng đã đóng | Ít thay đổi, được đọc nhiều | Compaction có chọn lọc khi số tệp/byte vượt điều kiện |
| Phân vùng có dữ liệu đến muộn | Liên tục bị chạm lại | Tối ưu theo tuổi và số tệp mới, tránh viết lại quá thường xuyên |
| Bảng nhỏ toàn phần | Không đủ byte để chia nhiều | Ít tệp vừa với quy mô, tránh nhiều thư mục vụn |
| Phân vùng rất lớn | Cần nhiều writer và reader | Đủ nhiều tệp, kiểm soát tệp cực lớn và task đuôi |

Ví dụ chính sách giả lập của một nhóm dữ liệu:

```text
Phạm vi:
  Phân vùng ngày đã qua ít nhất 2 ngày và không có writer hiện tại.

Ứng viên:
  Có trên 500 tệp dữ liệu hợp lệ,
  đồng thời ít nhất 80% số tệp nhỏ hơn 16 MiB.

Hành động đề xuất:
  Ước lượng file count theo byte thực của phân vùng,
  tạo kế hoạch compaction theo cơ chế bảng hỗ trợ.

Kiểm chứng:
  Snapshot/phạm vi đúng, số dòng và quy tắc dữ liệu bảo toàn,
  phân bố tệp được cải thiện, chi phí toàn luồng chấp nhận được.

Theo dõi:
  Số tệp, byte, thời gian bảo trì, tác động truy vấn,
  và tốc độ tệp nhỏ xuất hiện trở lại.
```

Các ngưỡng 2 ngày, 500 tệp, 80% và 16 MiB là ví dụ tự tạo, không phải khuyến nghị chung. Điều kiện cần gắn với độ trễ dữ liệu, workload và chi phí nền tảng.

Không lập lịch viết lại toàn bộ bảng mỗi giờ chỉ vì có một ít tệp nhỏ mới. Có thể tối ưu phạm vi cần thiết, ưu tiên phân vùng bị đọc nhiều hoặc có mức phân mảnh cao.

Nếu tệp nhỏ xuất hiện trở lại ngay sau compaction, cần sửa nguồn phát sinh: quá nhiều lần append, quá nhiều writer chạm cùng phân vùng, quá nhiều tổ hợp thư mục hoặc ngưỡng record quá thấp. Compaction lặp liên tục có thể chỉ che một thiết kế ingest chưa phù hợp.

## 21. Đọc dấu hiệu vận hành và chọn hành động

Spark UI giúp quan sát số task, thời gian, shuffle, output và tài nguyên của stage ghi. Xem [hướng dẫn Spark Web UI](https://spark.apache.org/docs/3.5.10/web-ui.html).

Kết hợp số đo execution với inventory sau commit:

| Dấu hiệu | Giả thuyết cần kiểm tra | Hành động có mục tiêu |
|---|---|---|
| Nhiều task ghi rất ít byte | Quá nhiều partition xử lý | Giảm mức chia hoặc đánh giá AQE |
| Mỗi task tạo nhiều tệp trong nhiều thư mục | Dòng bị phân tán rộng theo cột lưu trữ | Phân phối theo khóa ghi khi phù hợp |
| Nhiều thư mục chỉ có vài dòng | Grain phân vùng quá nhỏ | Đánh giá cột phân vùng và cửa sổ ingest |
| Số tệp tăng đều dù mỗi lần ghi ít tệp | Append/micro-batch tích lũy | Điều phối ingest và compaction theo vòng đời |
| Một task ghi kéo dài, các executor rảnh | Quá ít partition hoặc dữ liệu lệch | Tăng mức song song hữu ích và xử lý hot partition |
| Kích thước tệp rất lệch dù số dòng gần nhau | Độ rộng hoặc compression khác | Đo byte, schema và phân bố dữ liệu |
| Ghi nhanh nhưng đọc chậm ở khâu lập kế hoạch | Metadata/file count quá cao | Kiểm tra inventory, listing và bố cục |
| Giảm tệp nhưng thời gian ghi tăng mạnh | Chi phí shuffle hoặc giảm song song | Cân bằng lợi ích đọc với chi phí viết |

Đừng chẩn đoán chỉ từ số tệp. Một bảng 100 TiB với vài trăm nghìn tệp có thể có bối cảnh khác hẳn bảng 10 GiB với cùng số lượng tệp.

Cũng đừng coi thời gian của một lần `count()` là bằng chứng mọi truy vấn nhanh hơn. Các truy vấn lọc theo ngày, đọc vài cột, join, hoặc cập nhật có thể chịu tác động khác nhau. Mục tiêu bố cục nên gắn với các truy vấn tiêu biểu của sản phẩm dữ liệu.

## 22. Quy trình thực hành và biên bản đối chiếu

Bạn có thể thực hành các bước sau trên một thư mục lab mới:

1. Sinh fixture và kiểm tra số dòng, tổng tiền.
2. Ghi `plain_many` với 80 partition.
3. Ghi `plain_coalesced` và `plain_shuffled` với 8 partition.
4. Ghi `partitioned_many` và `partitioned_clustered`.
5. Ghi `partitioned_record_cap` với trần 5.000 record/tệp.
6. Dùng inventory lab đo số tệp, byte và phân bố theo thư mục.
7. Tạo `partitioned_compacted` từ bản nhiều tệp.
8. Đối chiếu dữ liệu và giải thích sự khác nhau của bố cục.

Các lần ghi tạo các bản sao của cùng fixture để so sánh, không phải những lần append cần cộng lại thành một nguồn nghiệp vụ.

Mẫu ghi nhận:

| Biến thể | Partition xử lý dự kiến | PartitionBy | Trần record/tệp | Số tệp đã đo | Byte p50 đã đo |
|---|---:|---|---:|---:|---:|
| plain_many | 80 | Không | Không đặt | Tự điền | Tự điền |
| plain_coalesced | 8 | Không | Không đặt | Tự điền | Tự điền |
| plain_shuffled | 8 | Không | Không đặt | Tự điền | Tự điền |
| partitioned_many | 24 | Ngày, region | Không đặt | Tự điền | Tự điền |
| partitioned_clustered | 12 theo khóa | Ngày, region | Không đặt | Tự điền | Tự điền |
| partitioned_record_cap | 12 theo khóa | Ngày, region | 5.000 | Tự điền | Tự điền |

Đừng điền kỳ vọng lý thuyết vào cột “đã đo”. Nếu chưa chạy, ghi “chưa chạy”. Nếu thay AQE, cấu hình writer hoặc fixture, ghi lại điều kiện mới.

Các đối chiếu hình dạng cần làm:

- `plain_many` và hai bản 8 partition khác nhau ra sao về số tệp và chi phí shuffle?
- `partitioned_many` có thể có nhiều tệp hơn `plain_many` dù ít task hơn không?
- `partitioned_clustered` có bao nhiêu thư mục, và số task không rỗng có cần bằng số thư mục không?
- Trần record có làm tệp nhỏ hơn theo số dòng nhưng tăng số tệp không?
- Số dòng và nội dung có giữ nguyên qua compaction không?

Không phải mọi lần chạy phải khớp mô hình số tệp chính xác. Khi khác, kiểm tra partition rỗng, config phiên, kế hoạch thực tế, AQE, record cap và writer trước khi kết luận Spark ghi sai.

## 23. Bài tập

Làm đề trước rồi dùng phần tự đối chiếu.

### Bài 1 — Ba lớp phân chia

Một DataFrame có 20 partition xử lý. Writer dùng `partitionBy("event_date", "region")`, có 30 tổ hợp ngày-region và mỗi task đều chạm đủ 30 tổ hợp.

- Có thể kỳ vọng khoảng bao nhiêu tệp trong mô hình đơn giản không rollover?
- Có chắc chỉ có 20 tệp không?
- Số thư mục dữ liệu có bao nhiêu tổ hợp?

### Bài 2 — Ước lượng file count

Một đầu ra có 18 GiB Parquet, mục tiêu thử nghiệm là 256 MiB/tệp.

- Số tệp gần đúng là bao nhiêu?
- Nếu 18 phân vùng lưu trữ có cùng 1 GiB mỗi phân vùng thì mỗi phân vùng cần khoảng bao nhiêu tệp?
- Nếu một phân vùng chỉ có 10 MiB, có thể buộc nó tạo tệp 256 MiB mà vẫn giữ ranh giới và dữ liệu hiện tại không?

### Bài 3 — Trần record

Một task ghi 23.000 dòng vào cùng một thư mục. Writer đặt `maxRecordsPerFile = 5.000`.

- Theo mô hình rollover theo số dòng, cần bao nhiêu tệp?
- Có bảo đảm mọi tệp nhỏ hơn 128 MiB không?
- Tham số này có gộp 1.000 tệp nhỏ đã có không?

### Bài 4 — Tích lũy append

Cứ 10 phút có một lần ghi. Mỗi lần tạo một tệp trong mỗi 8 phân vùng.

- Một ngày có bao nhiêu lần ghi?
- Mỗi ngày tạo bao nhiêu tệp?
- Nếu mỗi lần đã có “một tệp mỗi phân vùng”, vì sao vẫn có thể cần compaction?

### Bài 5 — Chọn phân vùng lưu trữ

Một bảng có 2 triệu khách hàng nhưng đa số chỉ có vài sự kiện mỗi ngày. Truy vấn thường lọc ngày, đôi khi tìm một khách hàng.

- Có nên mặc định `partitionBy("event_date", "customer_id")`?
- Cần đo những yếu tố nào?
- Có thể giữ customer id làm cột dữ liệu mà không dùng làm thư mục không?

### Bài 6 — Đánh giá `coalesce(1)`

Một bảng 400 GiB được ghi sau `coalesce(1)` để giảm tệp. Phần cuối chỉ còn một task.

- Dữ liệu có nhất thiết bị đưa về Python driver không?
- Thêm executor có tự chia task cuối không?
- Hướng bố cục phù hợp hơn là gì?

### Bài 7 — Compaction và tính đúng

Một chương trình đọc Parquet ở `source_path`, tạo DataFrame, rồi ghi đè lại cùng `source_path`.

- Vì sao tạo biến DataFrame chưa bảo đảm nguồn đã được đọc xong?
- Cách thực hành an toàn hơn trong bài là gì?
- Nếu ghi compacted bằng append vào cùng đường dẫn mà vẫn giữ tệp cũ, rủi ro dữ liệu là gì?

### Bài 8 — Nhận diện tham số

Một kỹ sư đặt `spark.sql.files.maxPartitionBytes = 128 MiB` và kỳ vọng mọi tệp ghi ra đúng 128 MiB.

- Kỳ vọng sai ở đâu?
- Vì sao đặt advisory partition size của AQE cũng chưa bảo đảm byte tệp?
- Muốn định cỡ đầu ra, cần đo đại lượng nào?

### Bài 9 — Đọc báo cáo file count

Hai bố cục chứa cùng dữ liệu:

| Bố cục | Số tệp | Tổng byte | Byte p50 |
|---|---:|---:|---:|
| A | 20.000 | 40 GiB | 400 KiB |
| B | 200 | 39 GiB | 180 MiB |

- Có thể kết luận dữ liệu B bị mất chỉ vì tổng byte nhỏ hơn không?
- Có thể kết luận mọi truy vấn B nhanh hơn chỉ từ bảng này không?
- Cần bổ sung kiểm chứng gì?

## 24. Tự đối chiếu

**Bài 1.** Mô hình đơn giản là `20 × 30 = 600` tệp. 20 là số partition xử lý, không phải trần tổng số tệp khi mỗi task ghi nhiều tổ hợp thư mục. Có 30 tổ hợp phân vùng lưu trữ có dữ liệu. Số thực tế phụ thuộc writer và các điều kiện đã nêu.

**Bài 2.** `18 × 1.024 / 256 = 72` tệp. Mỗi 1 GiB cần khoảng 4 tệp ở mục tiêu 256 MiB. Một phân vùng 10 MiB không có đủ dữ liệu để tạo 256 MiB mà không thay đổi dữ liệu hoặc ranh giới/cửa sổ. Có thể chấp nhận tệp nhỏ đó và đánh giá nhu cầu phân vùng.

**Bài 3.** `ceil(23.000 / 5.000) = 5` tệp: bốn phần đủ 5.000 dòng và một phần 3.000 dòng trong mô hình đơn giản. Không có trần byte từ số dòng nếu độ rộng bản ghi không bị giới hạn. Tham số không gộp tệp cũ.

**Bài 4.** Một ngày có `24 × 60 / 10 = 144` lần ghi, tạo `144 × 8 = 1.152` tệp. Mỗi lần có ít tệp không ngăn tích lũy qua nhiều lần append. Nếu mỗi tệp rất nhỏ và chi phí đọc/metadata cao, cần chính sách gộp theo vòng đời hoặc điều chỉnh ingest.

**Bài 5.** Không nên quyết định chỉ vì có truy vấn theo khách hàng. Cần đo số tổ hợp ngày-khách hàng có dữ liệu, byte mỗi tổ hợp, kiểu truy vấn, khả năng pruning và chi phí metadata. Có thể giữ customer id làm cột, dùng phân vùng ngày phù hợp và đánh giá cơ chế bố trí/tối ưu khác mà hệ thống hỗ trợ.

**Bài 6.** Một task ghi thông thường ở executor, không nhất thiết là Python driver. Thêm executor không chia partition duy nhất. Nên giữ nhiều đơn vị ghi để có nhiều tệp với kích thước phù hợp, đồng thời kiểm tra độ lệch và công cụ tiêu thụ có thể đọc tập tệp.

**Bài 7.** DataFrame là kế hoạch lười; action ghi có thể mới kích hoạt đọc. Ghi sang đường dẫn mới, đối chiếu, rồi dùng quy trình công bố được thiết kế cho hệ thống. Append bản viết lại vào cùng tập dữ liệu có thể làm bản ghi xuất hiện hai lần vì cả tệp cũ và mới cùng được đọc.

**Bài 8.** `maxPartitionBytes` điều khiển lập partition đọc của nguồn file, không quy định byte tệp ghi. AQE dùng số byte và kế hoạch shuffle, khác byte Parquet sau compression; task còn có thể chạm nhiều thư mục và rollover. Cần đo số tệp dữ liệu hợp lệ, phân bố byte vật lý và byte theo từng phân vùng đầu ra.

**Bài 9.** Không. Compression, metadata và cách gom dòng có thể làm byte khác nhau khi dữ liệu vẫn bằng nhau. Cũng chưa thể khẳng định mọi truy vấn nhanh hơn. Cần đối chiếu dữ liệu theo hợp đồng, đo các truy vấn đại diện trong điều kiện tương đương, xem chi phí ghi/compaction và kiểm tra bố cục theo các phân vùng được truy cập.

## 25. Quyết định đầu ra trước khi thêm một lệnh repartition

Một thiết kế đầu ra có cơ sở cần trả lời được:

- **Dữ liệu được chia theo gì ở storage?** Các cột phân vùng có phục vụ truy vấn và đủ khối lượng không?
- **Mỗi lần ghi chạm bao nhiêu tổ hợp?** Task có tạo tệp trong quá nhiều thư mục không?
- **Tệp tích lũy thế nào?** Một lần ghi ít tệp nhưng hàng nghìn lần append có thể tạo nhiều tệp nhỏ.
- **Byte mục tiêu dựa trên phép đo nào?** Định dạng, compression, schema và phân bố có đại diện không?
- **Cách sửa ảnh hưởng song song ra sao?** Giảm tệp có tạo task quá lớn hoặc thêm shuffle tốn kém không?
- **Viết lại được kiểm chứng và commit thế nào?** Tập bản ghi, snapshot, concurrency và retention cần được giữ đúng.

Kích thước tệp là kết quả của cả kế hoạch xử lý, cách chia lưu trữ và vòng đời ghi dữ liệu. Quản lý tốt cần điều chỉnh writer cùng cơ chế bảo trì và quan sát đầu ra thực tế, thay vì áp dụng một số partition cố định cho mọi pipeline.