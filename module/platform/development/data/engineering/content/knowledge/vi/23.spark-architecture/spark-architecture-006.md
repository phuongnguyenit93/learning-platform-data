# So sánh RDD, DataFrame, Dataset và Spark SQL theo nhu cầu

## 1. Chọn API theo công việc cần làm

Một pipeline đọc dữ liệu thiết bị, lọc bản ghi hợp lệ, join danh mục và tổng hợp theo ngày có thể được viết bằng nhiều API Spark. Cùng một kết quả không có nghĩa mọi cách viết có chi phí phát triển, mức kiểm tra kiểu và khả năng tối ưu giống nhau.

Câu hỏi hữu ích không phải “API nào luôn nhanh nhất?”, mà là:

- Dữ liệu và phép tính có thể biểu diễn bằng cột, biểu thức và phép toán quan hệ không?
- Đội viết bằng Python, Scala, Java hay chủ yếu SQL?
- Cần kiểm tra kiểu ở code nghiệp vụ đến mức nào?
- Có thư viện hoặc thuật toán buộc xử lý object/partition riêng không?
- Cần tích hợp với bảng lakehouse, công cụ dữ liệu và vận hành như thế nào?
- Bằng chứng nào cho thấy lựa chọn phù hợp với workload?

Bài dùng một bộ dữ liệu đo điện năng nhỏ, tự chứa. Các ví dụ mô tả xử lý batch; chúng không phải benchmark hiệu năng hay chương trình đã được chạy trên cluster trong quá trình viết.

## 2. Bốn tên gọi không phải bốn hệ thống tách rời

### 2.1. RDD: tập phần tử phân tán và các hàm xử lý

RDD là tập phần tử được chia partition, hỗ trợ các phép như map, filter và reduceByKey. Người viết có thể xử lý tuple/object hoặc logic theo phần tử/partition.

RDD phù hợp với việc cần kiểm soát ở mức thấp hơn, nhưng engine không tự hiểu nội dung một hàm tùy ý như hiểu một biểu thức SQL.

Ví dụ:

```python
rdd.filter(lambda x: x[4] == "ok")
```

Đoạn này yêu cầu chạy một hàm Python trên các phần tử. Việc người viết biết x[4] là quality không tự cung cấp đầy đủ schema và ngữ nghĩa quan hệ đó cho Spark SQL optimizer.

RDD có dependency và cơ chế thực thi/phục hồi của Spark; nó không phải một danh sách cục bộ lớn được chia thủ công. [Khái niệm và API RDD](https://spark.apache.org/docs/latest/rdd-programming-guide.html).

### 2.2. DataFrame: dữ liệu có schema và biểu thức cột

DataFrame tổ chức dữ liệu theo các cột có tên và kiểu Spark SQL. Các phép select, filter, join và aggregate cho engine biết cấu trúc dữ liệu cũng như ý định phép tính.

Ví dụ:

```python
df.filter(F.col("quality") == "ok")
```

quality là cột có thể được phân tích theo schema. Biểu thức bằng là một toán tử engine nhận diện được, khác với một thân hàm tùy ý.

DataFrame là dữ liệu phân tán, không đồng nghĩa pandas DataFrame đã nằm trọn trên driver. Việc gọi collect/toPandas là một quyết định đưa dữ liệu về chương trình và cần kiểm soát kích thước.

### 2.3. Dataset[T]: kiểu object gắn với kế hoạch Spark SQL

Typed Dataset cho phép làm việc với kiểu miền nghiệp vụ T trong Scala/Java, chẳng hạn Dataset[MeterReading] hoặc Dataset<MeterReading>. Encoder ánh xạ kiểu object đó sang biểu diễn nội bộ của Spark SQL. [API Dataset và encoder](https://spark.apache.org/docs/latest/api/scala/org/apache/spark/sql/Dataset.html).

Dataset kết hợp hai nhóm thao tác:

- Các phép typed như map/filter trên object T.
- Các phép quan hệ theo cột và biểu thức, có thể trả về DataFrame/Dataset[Row].

Không suy rằng mọi thao tác trên Dataset đều được kiểm tra toàn bộ schema tại compile time. Phép gọi cột bằng chuỗi vẫn có thể cần phân tích theo schema khi chạy.

### 2.4. Spark SQL: module/engine và giao diện ngôn ngữ SQL

Trong cách so sánh API, “viết Spark SQL” thường có nghĩa dùng câu SELECT, CTE, JOIN, GROUP BY hoặc các lệnh SQL phù hợp để mô tả công việc.

SQL query có thể được gọi qua spark.sql và trả một DataFrame/Dataset kết quả. Nó không tạo một cơ sở dữ liệu riêng chỉ vì được viết bằng chuỗi SQL.

Spark SQL, DataFrame và Dataset cùng sử dụng nền tảng thực thi structured của Spark. Việc đổi từ DSL sang SQL không mặc định đổi sang một engine tính toán nhanh/chậm hơn. [Quan hệ giữa Spark SQL, DataFrame và Dataset](https://spark.apache.org/docs/latest/sql-programming-guide.html).

### 2.5. Quan hệ trong Scala/Java và Python

```text
Scala:
  DataFrame là tên gọi/alias của Dataset[Row]
  Dataset[MeterReading] là typed Dataset của một kiểu miền

Java:
  Dataset<Row> biểu diễn DataFrame
  Dataset<MeterReading> biểu diễn typed Dataset tương ứng

Python:
  PySpark cung cấp DataFrame
  Không có typed Dataset[T] tương đương API Scala/Java
```

Python type hint hoặc dataclass có thể giúp tổ chức code Python, nhưng không biến PySpark DataFrame thành typed Dataset của Spark.

Một danh sách Python chứa object cũng không phải Dataset[T] phân tán chỉ vì người viết đặt tên biến là dataset.

## 3. Bảng so sánh theo nhu cầu

| Tiêu chí | RDD | DataFrame | Typed Dataset | Spark SQL |
|---|---|---|---|---|
| Cách mô tả chính | Hàm trên phần tử/partition | Cột, biểu thức và phép toán quan hệ | Object T cùng typed/relational operations | Truy vấn/lệnh SQL |
| Schema quan hệ để engine dùng | Không tự có đầy đủ từ object/hàm | Có schema Spark SQL | Có ánh xạ qua encoder và schema nội bộ | Dùng schema của table/view/query |
| API trong bài | PySpark RDD | PySpark DataFrame | Scala Dataset[T] | SQL qua spark.sql |
| Ngôn ngữ cho typed object API | Scala/Java có RDD kiểu; Python động | Python/Scala/Java và các API hỗ trợ khác | Scala/Java | SQL và ngôn ngữ chủ gọi SQL |
| Optimizer thấy thân hàm tùy ý? | Không hiểu như biểu thức quan hệ | Thấy biểu thức built-in; UDF có giới hạn | Typed lambda có phần opaque; relational expressions rõ hơn | Thấy biểu thức SQL; UDF có giới hạn |
| Phù hợp thường gặp | Thuật toán/kiểm soát đặc thù cần mức RDD | ETL có cấu trúc, thư viện pipeline | Code miền nghiệp vụ JVM cần kiểu T | Biến đổi bảng, mô hình phân tích, đội mạnh SQL |
| Trách nhiệm cần chú ý | Serialization, partitioning và logic tổ hợp | Schema, NULL, biểu thức, kế hoạch | Encoder, ranh giới typed/untyped, object processing | Schema, NULL, truy vấn, catalog/view và quyền |
| Không bảo đảm | “Thấp hơn nên nhanh hơn” | “Có schema nên dữ liệu luôn đúng” | “Typed nên không còn lỗi runtime” | “Viết SQL là tự tối ưu mọi workload” |

Bảng là hướng lựa chọn, không phải thang xếp hạng hiệu năng. Một phần xử lý có thể cần kết hợp API, nhưng mỗi lần chuyển ranh giới phải có lý do.

## 4. Kiểu dữ liệu, schema và chất lượng là ba lớp khác nhau

### 4.1. Kiểu trong ngôn ngữ lập trình

Trong Scala:

```scala
case class MeterReading(
  reading_id: Long,
  reading_day: String,
  site: String,
  raw_wh: Long,
  quality: String
)
```

Nếu một lambda nhận MeterReading gọi sai một field không tồn tại, compiler có thể phát hiện. RDD[MeterReading] cũng hưởng kiểm tra kiểu của Scala ở code thao tác object; strong typing không phải đặc quyền riêng của Dataset.

Trong Python, thao tác theo vị trí tuple có thể sai chỉ số hoặc dùng nhầm giá trị mà không được bắt bởi một compiler Scala tương đương.

### 4.2. Schema của dữ liệu phân tán

Schema mô tả tên và kiểu cột theo Spark SQL, cùng các thuộc tính liên quan. DataFrame/SQL có thể phát hiện việc tham chiếu một cột không có trong schema khi phân tích kế hoạch.

Ví dụ:

```python
df.select("raw_watts")
```

Nếu chỉ có raw_wh, lỗi được phát hiện khi API/engine cần phân tích theo schema. Không khẳng định mọi môi trường đều báo tại chính xác một thời điểm.

Typed Dataset chuyển từ DataFrame sang T cũng cần schema/encoder tương thích. Code biên dịch được không chứng minh file nguồn thực tế có đúng các cột/kiểu/NULL mà T mong đợi.

### 4.3. Chất lượng và ngữ nghĩa nghiệp vụ

Một raw_wh kiểu Long vẫn có thể âm, thuộc ngày sai, bị trùng reading_id hoặc đến từ thiết bị không đúng phạm vi.

Cả bốn cách viết đều cần kiểm tra nghiệp vụ. Các lớp bảo vệ bổ sung nhau:

```text
Compiler/type checker:
  code có hợp lệ theo kiểu của ngôn ngữ không?

Schema/analyzer:
  các cột và biểu thức có tương thích với dữ liệu được khai báo không?

Data quality:
  giá trị, khóa, phạm vi và quan hệ có đáp ứng yêu cầu nghiệp vụ không?
```

Đừng xóa test nghiệp vụ chỉ vì đã chuyển sang Dataset[T], và đừng coi có DataFrame schema là đã xác minh uniqueness/completeness.

### 4.4. NULL và các phép tổng hợp phải được thống nhất

SQL có ngữ nghĩa NULL; Python object logic có thể dùng None theo cách khác. Khi chuyển API, cần giữ cùng hợp đồng.

Ví dụ:

- COUNT(*) khác COUNT(raw_wh) nếu có NULL.
- SUM bỏ qua NULL theo ngữ nghĩa aggregate, và tập rỗng có thể cho NULL.
- Python cộng một số với None có thể lỗi nếu không xử lý.
- So sánh với NULL/None phải dùng biểu thức phù hợp, không thay tùy ý bằng 0.
- Primitive/object/Option trong Dataset cần được thiết kế tương ứng với khả năng vắng dữ liệu.

Fixture của bài không có NULL để người học đối chiếu phép tính trước. Sau đó vẫn phải bổ sung chính sách NULL khi áp dụng cho nguồn thật.

## 5. Optimizer nhìn thấy điều gì?

### 5.1. Biểu thức rõ giúp engine có cơ hội tối ưu

So sánh cùng một ý định:

```python
# Biểu thức built-in theo cột:
df.filter(
    (F.col("reading_day") == "2026-12-11")
    & (F.col("quality") == "ok")
)

# Hàm Python trên object/row:
df.rdd.filter(
    lambda r: r["reading_day"] == "2026-12-11"
    and r["quality"] == "ok"
)
```

Ở cách thứ nhất, engine thấy điều kiện trên các cột. Tùy nguồn/kế hoạch, nó có thể loại cột không dùng, áp dụng filter sớm hoặc push predicate hợp lệ xuống nguồn.

Ở cách thứ hai, phần logic trong lambda không tự được Spark SQL hiểu và đẩy về file scan như một biểu thức quan hệ.

Điều này không có nghĩa mọi filter built-in chắc chắn được pushdown. Phải xem connector, biểu thức và kế hoạch thực tế.

### 5.2. UDF không biến mất chỉ vì được gọi qua DataFrame hoặc SQL

Nếu DataFrame.withColumn hoặc SQL SELECT gọi một UDF, phần thân UDF có thể không có mức khả kiến như một chuỗi toán tử built-in.

Một phép xử lý đơn giản bằng built-in thường đáng cân nhắc trước UDF, nhất là khi UDF tạo thêm serialization hoặc chuyển qua Python.

Tuy nhiên, không dùng khẩu hiệu “UDF luôn sai” để bỏ logic đặc thù thật sự cần. Cần so lựa chọn, hợp đồng kiểu/NULL và chi phí thực thi bằng bằng chứng.

### 5.3. Typed lambda cũng có giới hạn tối ưu

Dataset.map với một hàm Scala có thể thuận tiện cho logic miền nghiệp vụ. Encoder giúp chuyển đổi biểu diễn object, nhưng không có nghĩa optimizer hiểu mọi điều kiện bên trong hàm như SQL.

Một lựa chọn thực tế là giữ phần lọc/project/join/aggregate thông thường ở dạng cột/SQL, chỉ dùng typed object processing cho phần logic đem lại lợi ích rõ.

Không cần chuyển toàn pipeline sang một kiểu API duy nhất để có kiến trúc nhất quán. Cần ranh giới và hợp đồng đầu vào/đầu ra rõ.

### 5.4. So hiệu năng bằng kế hoạch và workload

Các yếu tố có thể chi phối nhiều hơn tên API:

- Phạm vi đọc và cột cần dùng.
- Shuffle, join cardinality và skew.
- Loại nguồn, partition và kích thước file.
- Bộ nhớ, CPU, GC và serialization.
- Action thực hiện, cache và lượng kết quả trả về driver.
- Thống kê/kế hoạch/adaptive execution của runtime.

Các cơ chế như cache, partition tuning, join strategy và AQE nằm ở lớp kế hoạch/thực thi structured. [Hướng dẫn tối ưu Spark SQL/DataFrame](https://spark.apache.org/docs/latest/sql-performance-tuning.html).

Không lấy một lần chạy trên vài dòng để kết luận DataFrame, Dataset hoặc RDD luôn hơn API khác cho dữ liệu production.


## 6. Fixture: tổng hợp điện năng đã hiệu chỉnh theo khu vực

### 6.1. Dữ kiện đầy đủ

Một đội dữ liệu cần tổng hợp các reading hợp lệ ngày **11/12/2026** theo site.

Quy ước:

- Snapshot bất biến: meter-snapshot-611.
- Mỗi dòng là một reading; reading_id duy nhất trong fixture.
- raw_wh là số nguyên đơn vị Wh, không có NULL.
- Chỉ reading_day=2026-12-11 và quality=ok được tính.
- Mỗi site có đúng một hệ số hiệu chỉnh trong bảng danh mục.
- factor là số nguyên; quy tắc học tập là adjusted_wh=raw_wh×factor.
- Giữ số nguyên Wh trong tính toán; không dùng float để làm phép đối chiếu trong bài.
- Chưa thực hiện phép chuyển đơn vị hoặc quy tắc hóa đơn thực tế nào.

Bảng readings:

| reading_id | reading_day | site | raw_wh | quality |
|---:|---|---|---:|---|
| 1 | 2026-12-11 | A | 100 | ok |
| 2 | 2026-12-11 | A | 200 | ok |
| 3 | 2026-12-11 | B | 50 | ok |
| 4 | 2026-12-11 | B | 70 | bad |
| 5 | 2026-12-11 | C | 300 | ok |
| 6 | 2026-12-11 | C | 20 | ok |
| 7 | 2026-12-11 | A | 40 | estimated |
| 8 | 2026-12-10 | B | 90 | ok |

Danh mục hiệu chỉnh:

| site | area | factor |
|---|---|---:|
| A | north | 2 |
| B | south | 3 |
| C | north | 1 |

Kết quả cần có gồm area, reading_count và adjusted_wh. Cả hai bảng nhỏ trong bài để có thể tính tay; cách tạo danh sách cục bộ không phải mẫu ingest cho dữ liệu lớn.

### 6.2. Tạo cùng input cho DataFrame và SQL

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (
    SparkSession.builder
    .appName("ChooseSparkApiDemo")
    .getOrCreate()
)

reading_rows = [
    (1, "2026-12-11", "A", 100, "ok"),
    (2, "2026-12-11", "A", 200, "ok"),
    (3, "2026-12-11", "B", 50, "ok"),
    (4, "2026-12-11", "B", 70, "bad"),
    (5, "2026-12-11", "C", 300, "ok"),
    (6, "2026-12-11", "C", 20, "ok"),
    (7, "2026-12-11", "A", 40, "estimated"),
    (8, "2026-12-10", "B", 90, "ok"),
]

factor_rows = [
    ("A", "north", 2),
    ("B", "south", 3),
    ("C", "north", 1),
]

readings = spark.createDataFrame(
    reading_rows,
    "reading_id long, reading_day string, site string, "
    "raw_wh long, quality string",
)

factors = spark.createDataFrame(
    factor_rows,
    "site string, area string, factor long",
)
```

Schema và input giống nhau là điều kiện đầu để so ngữ nghĩa. Nếu một ví dụ tự bỏ dòng lỗi còn ví dụ khác giữ, chúng không còn là hai cách biểu diễn cùng yêu cầu.

## 7. Cách 1: DataFrame với biểu thức built-in

### 7.1. Lọc, join và tổng hợp

```python
valid = readings.filter(
    (F.col("reading_day") == F.lit("2026-12-11"))
    & (F.col("quality") == F.lit("ok"))
)

adjusted = (
    valid
    .join(factors, on="site", how="inner")
    .select(
        "reading_id",
        "area",
        (F.col("raw_wh") * F.col("factor"))
            .alias("adjusted_wh"),
    )
)

df_result = (
    adjusted
    .groupBy("area")
    .agg(
        F.count("*").alias("reading_count"),
        F.sum("adjusted_wh").alias("adjusted_wh"),
    )
)

df_result.orderBy("area").show()
```

Phần lớn đoạn này là dựng DataFrame/kế hoạch. show là điểm yêu cầu kết quả. Với dữ liệu nhỏ của bài, output đối chiếu:

```text
area   reading_count  adjusted_wh
north  4              920
south  1              150
```

Cách viết dùng tên cột và built-in operations nên schema, filter, join và aggregate hiện rõ trong kế hoạch.

### 7.2. Những điều code này chưa tự bảo đảm

Inner join phù hợp với giả định fixture rằng mọi site hợp lệ có đúng một factor. Trong hệ thống thật:

- Thiếu factor có thể làm mất reading qua inner join.
- Trùng site trong factors có thể nhân dòng và nhân tổng.
- factor sai đơn vị vẫn tạo một phép nhân hợp lệ về kiểu.
- Dữ liệu ngoài phạm vi có thể lọt vào nếu điều kiện thiếu.

Vì vậy cần kiểm tra khóa danh mục, tỷ lệ match và phạm vi nghiệp vụ. API DataFrame không thay thế các kiểm tra này.

### 7.3. Khi DataFrame là lựa chọn tự nhiên

DataFrame thường phù hợp khi:

- Pipeline viết bằng Python và xử lý dữ liệu có cấu trúc.
- Cần tạo phép biến đổi từ các hàm có thể tái sử dụng.
- Có tham số/cột động nhưng vẫn muốn giữ biểu thức có cấu trúc.
- Dễ kết hợp với thư viện Python điều phối và API storage.
- Đội có thể đọc kế hoạch, schema và các biểu thức cột.

Không cần chuyển sang RDD chỉ để gọi một hàm lọc hoặc nhân hai cột. Các biểu thức built-in đã mô tả trực tiếp nhu cầu đó.

## 8. Cách 2: Spark SQL với cùng ngữ nghĩa

### 8.1. Tạo view và truy vấn

```python
readings.createOrReplaceTempView("meter_readings_demo")
factors.createOrReplaceTempView("site_factors_demo")

sql_result = spark.sql("""
    WITH valid AS (
        SELECT reading_id, site, raw_wh
        FROM meter_readings_demo
        WHERE reading_day = '2026-12-11'
          AND quality = 'ok'
    ),
    adjusted AS (
        SELECT
            v.reading_id,
            f.area,
            v.raw_wh * f.factor AS adjusted_wh
        FROM valid AS v
        INNER JOIN site_factors_demo AS f
          ON v.site = f.site
    )
    SELECT
        area,
        COUNT(*) AS reading_count,
        SUM(adjusted_wh) AS adjusted_wh
    FROM adjusted
    GROUP BY area
""")

sql_result.orderBy("area").show()
```

Kết quả vẫn phải là north: 4 reading, 920 Wh; south: 1 reading, 150 Wh.

Temp view trong ví dụ đăng ký tên để truy vấn DataFrame trong session. Nó không tự tạo bảng dữ liệu bền vững hay materialize toàn bộ input.

Spark hỗ trợ chạy SQL trong chương trình và chuyển giữa query với DataFrame. [Khởi tạo và sử dụng SQL/DataFrame](https://spark.apache.org/docs/latest/sql-getting-started.html).

### 8.2. SQL và DataFrame có thể phối hợp

Ví dụ dùng SQL cho phần biến đổi có tính bảng, rồi DataFrame cho một bước đóng gói trong thư viện:

```python
report = sql_result.select(
    "area",
    "reading_count",
    "adjusted_wh",
)
```

Đây không phải đọc lại dữ liệu qua một engine SQL khác. report tiếp tục biểu diễn kế hoạch structured.

Không cần ép mọi logic vào một chuỗi SQL khổng lồ nếu các phần hàm DataFrame giúp kiểm soát hợp đồng tốt hơn. Ngược lại, không cần dịch các CTE rõ ràng thành nhiều lớp hàm khó đọc chỉ để tránh SQL.

### 8.3. Khi SQL là lựa chọn tự nhiên

SQL phù hợp khi:

- Đội phân tích/kỹ sư dữ liệu cùng review mô hình bảng.
- Nhiệm vụ chủ yếu là filter, join, aggregate, window và xây mart.
- Dự án dùng công cụ quản lý model/test/lineage theo SQL.
- Cần biểu diễn phép tính gần với định nghĩa nghiệp vụ được review.

Với dự án dùng dbt trên nền tảng Spark/lakehouse được hỗ trợ, SQL model còn nằm trong quy trình dependency/test/artifact của công cụ. Chọn SQL không tự cấp các tính năng đó cho một chuỗi spark.sql độc lập; phải có quy trình/công cụ tương ứng.

### 8.4. Không nội suy dữ liệu không kiểm soát thành SQL

Ngày và tên view trong ví dụ là literal/tên cố định của fixture. Với input bên ngoài, cần cơ chế truyền tham số hoặc dựng biểu thức an toàn theo API/phiên bản đang dùng.

Không ghép chuỗi tùy ý cho tên cột/table hoặc giá trị rồi coi đó là cách duy nhất viết SQL động. Với nhu cầu dựng nhiều điều kiện, DataFrame Column API có thể giúp tránh nhầm quote/type.

## 9. Cách 3: RDD để thấy phần trách nhiệm người viết nhận thêm

### 9.1. Cùng yêu cầu bằng tuple và pair RDD

Ví dụ dùng **PySpark classic có SparkContext/RDD**, không dành cho môi trường chỉ cung cấp Spark Connect:

```python
sc = spark.sparkContext

readings_rdd = sc.parallelize(reading_rows, 2)
factors_rdd = sc.parallelize(factor_rows, 2)

valid_pairs = (
    readings_rdd
    .filter(
        lambda r:
            r[1] == "2026-12-11" and r[4] == "ok"
    )
    .map(lambda r: (r[2], r[3]))
)

factor_pairs = factors_rdd.map(
    lambda f: (f[0], (f[1], f[2]))
)

# (site, (raw_wh, (area, factor)))
joined_rdd = valid_pairs.join(factor_pairs)

# (area, (reading_count_contribution, adjusted_wh))
area_pairs = joined_rdd.map(
    lambda x: (
        x[1][1][0],
        (1, x[1][0] * x[1][1][1]),
    )
)

rdd_result = area_pairs.reduceByKey(
    lambda a, b: (a[0] + b[0], a[1] + b[1])
)

small_output = sorted(rdd_result.collect())

for area, (reading_count, adjusted_wh) in small_output:
    print(area, reading_count, adjusted_wh)
```

Kết quả vẫn là:

```text
north 4 920
south 1 150
```

collect chỉ phù hợp vì fixture có hai nhóm. Việc dùng RDD không làm dữ liệu trả về driver tự nhỏ đi.

### 9.2. Trách nhiệm và khả năng đọc code

So với DataFrame/SQL, người đọc phải hiểu:

- r[1], r[2], r[3], r[4] tương ứng cột nào.
- Cấu trúc tuple lồng nhau sau join.
- Key/value được chọn ra sao.
- Hàm reduce có đúng tính kết hợp cần thiết không.
- Kiểu số và chính sách NULL/error được xử lý thế nào.
- Partitioning/shuffle và serialization cần quan sát.

Có thể dùng named structure để code dễ đọc hơn, nhưng vẫn không tự biến hàm tùy ý thành biểu thức quan hệ của optimizer.

Trong ví dụ cộng số nguyên, phép reduce có thể cộng phần tử từng nhóm phù hợp. Không thay bằng một hàm bất kỳ rồi giả định luôn có kết quả đúng khi Spark tổ hợp dữ liệu theo các thứ tự khác nhau.

### 9.3. RDD hợp lý khi nào?

RDD đáng cân nhắc khi có bằng chứng rằng nhu cầu đòi hỏi:

- Thuật toán hoặc cấu trúc dữ liệu không biểu diễn thuận tiện bằng API structured.
- Xử lý theo partition với kiểm soát đặc thù.
- Tích hợp mã cũ/RDD library chưa thể thay ngay.
- Điều khiển một số hành vi key/partition theo hợp đồng mức thấp.

Không chọn RDD chỉ vì input là JSON/log “không có cấu trúc đẹp”. DataFrame có thể biểu diễn struct, array, map và dữ liệu bán cấu trúc sau khi parse phù hợp.

Trước khi dùng RDD cho parsing, xem built-in functions và data source có đáp ứng không. Nếu phải dùng RDD ở một vùng hẹp, có thể đưa đầu ra đã chuẩn hóa trở lại DataFrame với schema rõ.


## 10. Cách 4: typed Dataset trong Scala

### 10.1. Cùng input, dùng kiểu miền nghiệp vụ

Đoạn sau dành cho một môi trường Scala/Spark tương thích, có SparkSession tên spark. Nó sử dụng lại **cùng dữ kiện bằng cách khai báo đầy đủ**, không phụ thuộc vào biến Python.

```scala
import org.apache.spark.sql.Dataset
import org.apache.spark.sql.functions._
import spark.implicits._

case class MeterReading(
  reading_id: Long,
  reading_day: String,
  site: String,
  raw_wh: Long,
  quality: String
)

case class SiteFactor(
  site: String,
  area: String,
  factor: Long
)

case class AdjustedReading(
  reading_id: Long,
  area: String,
  adjusted_wh: Long
)

case class AreaTotal(
  area: String,
  reading_count: Long,
  adjusted_wh: Long
)

val readingsDs: Dataset[MeterReading] = Seq(
  MeterReading(1L, "2026-12-11", "A", 100L, "ok"),
  MeterReading(2L, "2026-12-11", "A", 200L, "ok"),
  MeterReading(3L, "2026-12-11", "B", 50L, "ok"),
  MeterReading(4L, "2026-12-11", "B", 70L, "bad"),
  MeterReading(5L, "2026-12-11", "C", 300L, "ok"),
  MeterReading(6L, "2026-12-11", "C", 20L, "ok"),
  MeterReading(7L, "2026-12-11", "A", 40L, "estimated"),
  MeterReading(8L, "2026-12-10", "B", 90L, "ok")
).toDS()

val factorsDs: Dataset[SiteFactor] = Seq(
  SiteFactor("A", "north", 2L),
  SiteFactor("B", "south", 3L),
  SiteFactor("C", "north", 1L)
).toDS()

val validDs = readingsDs.filter { r =>
  r.reading_day == "2026-12-11" && r.quality == "ok"
}
```

Các field r.reading_day và r.quality thuộc kiểu MeterReading. Compiler kiểm tra lời gọi field theo kiểu đó.

Các encoder cho case class trong ví dụ được cung cấp qua implicits phù hợp của SparkSession. Encoder là cơ chế ánh xạ object JVM với biểu diễn Spark SQL, không phải bản thân phép kiểm tra dữ liệu nghiệp vụ. [Vai trò Encoder[T]](https://spark.apache.org/docs/latest/api/scala/org/apache/spark/sql/Encoder.html).

### 10.2. Kết hợp relational join với typed output

```scala
val adjustedDs: Dataset[AdjustedReading] =
  validDs.toDF().as("r")
    .join(
      factorsDs.toDF().as("f"),
      col("r.site") === col("f.site"),
      "inner"
    )
    .select(
      col("r.reading_id").as("reading_id"),
      col("f.area").as("area"),
      (col("r.raw_wh") * col("f.factor")).as("adjusted_wh")
    )
    .as[AdjustedReading]
```

Ở đây .toDF đưa về biểu diễn theo Row/cột trong cùng lớp structured; không có collect về driver.

.as[AdjustedReading] yêu cầu schema có thể được ánh xạ phù hợp sang AdjustedReading. Nó không sửa dữ liệu sai, không tự tạo một phép cast bất kỳ theo mong muốn và không chứng minh site đã match đầy đủ.

Phép join dùng tên cột theo chuỗi. Compiler Scala không thể chỉ từ chuỗi col("r.site") chứng minh mọi schema nguồn tương lai có cột đó.

### 10.3. Typed map và reduceGroups

```scala
val contributions: Dataset[AreaTotal] =
  adjustedDs.map { r =>
    AreaTotal(
      area = r.area,
      reading_count = 1L,
      adjusted_wh = r.adjusted_wh
    )
  }

val typedResult: Dataset[AreaTotal] =
  contributions
    .groupByKey(_.area)
    .reduceGroups { (a, b) =>
      AreaTotal(
        area = a.area,
        reading_count = a.reading_count + b.reading_count,
        adjusted_wh = a.adjusted_wh + b.adjusted_wh
      )
    }
    .map(_._2)

typedResult.orderBy("area").show()
```

Kết quả cần khớp north: 4, 920 và south: 1, 150.

Trong từng group, area giống nhau; phép cộng count và Wh theo fixture có thể tổ hợp phù hợp. Hàm reduceGroups phải đáp ứng tính kết hợp và giao hoán cần thiết để tránh kết quả phụ thuộc thứ tự xử lý. [Hợp đồng reduceGroups](https://spark.apache.org/docs/latest/api/scala/org/apache/spark/sql/KeyValueGroupedDataset.html).

Ví dụ này minh họa typed API, không khuyến nghị thay mọi GROUP BY SUM bằng typed reduceGroups. Với tổng hợp quan hệ đơn giản, groupBy/agg hoặc SQL thường ngắn gọn và bộc lộ phép tính rõ hơn cho kế hoạch.

### 10.4. Dataset phát huy ở ranh giới miền nghiệp vụ

Dataset có thể phù hợp khi:

- Ứng dụng đã dùng Scala/Java.
- Có kiểu object miền rõ và thư viện xử lý typed.
- Kiểm tra field/type trong code đem lại lợi ích bảo trì.
- Logic tùy biến thực sự tự nhiên khi nhận/trả T.
- Đội hiểu encoder và ranh giới typed/relational.

Không chuyển toàn bộ hệ sinh thái Python sang Scala chỉ vì nghe “Dataset type-safe”. Chi phí ngôn ngữ, thư viện, triển khai và khả năng vận hành phải được cân nhắc cùng lợi ích.

Không gọi typed Dataset là “RDD nhanh hơn” rồi bỏ qua object conversion hoặc phần lambda opaque trong kế hoạch.

## 11. Đối chiếu bốn cách viết trên cùng yêu cầu

### 11.1. Tính tay để kiểm tra ngữ nghĩa

Các reading được tính: 1, 2, 3, 5 và 6.

```text
Site A: (100 + 200) × 2 = 600 Wh, 2 reading
Site B: 50 × 3          = 150 Wh, 1 reading
Site C: (300 + 20) × 1  = 320 Wh, 2 reading

north: A + C = 920 Wh, 4 reading
south: B     = 150 Wh, 1 reading
Tổng:          1070 Wh, 5 reading
```

reading_id=4 bị loại vì bad; id=7 bị loại vì estimated; id=8 thuộc ngày trước.

Cả bốn ví dụ phải giữ ngữ nghĩa này. Một code ngắn hơn nhưng đếm cả id=8 không phải một tối ưu hợp lệ.

### 11.2. Đối chiếu DataFrame và SQL bằng tập nhiều phần tử

Có thể so kết quả đã chọn cùng thứ tự cột:

```python
columns = ["area", "reading_count", "adjusted_wh"]
left = df_result.select(*columns)
right = sql_result.select(*columns)

left_only = left.exceptAll(right)
right_only = right.exceptAll(left)

left_diff_count = left_only.count()
right_diff_count = right_only.count()

print(left_diff_count, right_diff_count)
```

Với fixture, cả hai bằng 0. So hai chiều tránh bỏ sót kết quả chỉ có ở một phía; exceptAll giữ ý nghĩa về số lần xuất hiện thay vì tự khử trùng như một phép set không quan tâm duplicate.

Đây là hai action đối chiếu, có thể kích hoạt tính toán. Không chèn chúng vào mọi run production mà không xét mục đích/chi phí. Khi viết kiểm tra thật, có thể chọn cách phù hợp hơn với độ lớn và hợp đồng kết quả.

Chỉ so count hoặc tổng toàn bộ chưa đủ: một vùng thừa và một vùng thiếu có thể triệt tiêu ở một chỉ số tổng.

### 11.3. Đừng so thứ tự mặc định

Không có yêu cầu orderBy hoặc một hợp đồng ordering phù hợp thì dữ liệu phân tán không bảo đảm thứ tự trình bày nghiệp vụ ổn định.

Trong ví dụ, orderBy/sorted chỉ giúp đọc hai dòng output. Chúng không phải điều kiện để phép tổng theo area đúng.

Khi kiểm tra, so theo khóa/nội dung và xử lý duplicate; đừng báo sai khác chỉ vì collect trả dòng theo thứ tự khác.

### 11.4. Kiểu số lớn có thể làm khác ngữ nghĩa

Fixture có số nhỏ nên phép nhân/cộng Long an toàn trong phạm vi bài. Production cần xét:

- Miền giá trị tối đa và khả năng overflow.
- Decimal precision/scale nếu có số thập phân.
- Quy tắc làm tròn và đơn vị.
- Khác biệt Python int với kiểu số cố định của SQL/JVM.
- Cấu hình ANSI/cast và hành vi lỗi.

Không suy phép cộng Python, Scala Long và Spark SQL BIGINT có cùng hành vi ở ngoài miền giá trị. Spark SQL có các quy tắc lỗi/ép kiểu liên quan ANSI cần kiểm tra theo cấu hình/runtime. [ANSI và lỗi số học](https://spark.apache.org/docs/latest/sql-ref-ansi-compliance.html).

Với tiền hoặc đo lường, chọn kiểu số và kiểm tra miền trước khi dùng một benchmark để quyết định API.

## 12. Ranh giới chuyển API có chi phí và hệ quả

### 12.1. DataFrame sang RDD

```python
rows_rdd = readings.rdd
```

Đây là yêu cầu dùng biểu diễn Row trong API RDD. Không tự là collect, nhưng các thao tác RDD tiếp theo không được Spark SQL hiểu như chuỗi phép toán cột.

Khi quay lại DataFrame:

```python
restored = spark.createDataFrame(
    rows_rdd,
    schema=readings.schema,
)
```

Phải có schema và dữ liệu thực sự tương thích. Đưa RDD trở lại DataFrame cho các bước sau không làm optimizer nhìn ngược vào mọi thân hàm đã chạy ở đoạn RDD.

Không chuyển DataFrame→RDD→DataFrame chỉ để đổi tên cột hoặc nhân hệ số; đó là nhu cầu đã có trong built-in API.

### 12.2. toDF/as[T] khác collect

Trong Scala, chuyển typed Dataset sang DataFrame hoặc ánh xạ lại kiểu T phù hợp vẫn có thể giữ công việc phân tán.

collect đưa kết quả về driver/chương trình gọi. Chuyển từ distributed object sang danh sách cục bộ là ranh giới dữ liệu lớn hơn nhiều về bộ nhớ và khả năng scale.

Đừng dùng collect làm “cầu nối API” nếu mục tiêu là tiếp tục xử lý một bảng lớn phân tán.

### 12.3. Python UDF và thư viện ngoài

PySpark DataFrame DSL thông thường mô tả biểu thức Spark, không đồng nghĩa mọi dòng dữ liệu chạy qua một vòng lặp Python.

Khi gọi Python UDF hoặc một API xử lý batch/partition bằng Python, có thể thêm ranh giới serialization và process. Các cơ chế vectorized/Arrow có hợp đồng riêng; chúng không tự làm mọi hàm Python được tối ưu như built-in SQL.

Nếu phải dùng thư viện ngoài:

1. Xác định dữ liệu/cột thực sự cần đưa tới hàm.
2. Chọn API phù hợp theo hỗ trợ của runtime.
3. Giữ hợp đồng kiểu/NULL/error.
4. Đo chi phí và quan sát kế hoạch.
5. Kiểm tra việc retry và side effect nếu có tác động ngoài.

Không đưa credential hoặc một kết nối driver không hợp lệ vào closure rồi mong mọi executor tự dùng được.

### 12.4. Spark Connect giới hạn lựa chọn

Spark Connect dùng client/server và gửi kế hoạch tới server. Nó không hỗ trợ toàn bộ API classic, đặc biệt không cung cấp RDD/SparkContext như ví dụ RDD ở trên. [Phạm vi Spark Connect](https://spark.apache.org/docs/latest/spark-connect-overview.html).

Do đó, trước khi chọn RDD vì logic đặc thù, cần kiểm tra môi trường có cho phép API đó không. Một nền tảng chỉ có DataFrame/SQL/Connect có thể cần giải pháp structured hoặc dịch vụ xử lý khác, thay vì lách qua API private.

Khả năng của từng API theo Connect còn phụ thuộc phiên bản. Không chỉ xem ngôn ngữ Python/Scala rồi suy hỗ trợ hoàn toàn giống nhau.

## 13. Chọn theo tình huống thực tế

### 13.1. ETL bảng và mô hình lakehouse

Nếu công việc là đọc Parquet/table, lọc ngày, join dimension, aggregate, window và ghi mart, bắt đầu với DataFrame hoặc SQL thường là lựa chọn hợp lý.

Cơ sở:

- Schema và ý định quan hệ rõ.
- Dễ kết hợp với catalog/table format/connector.
- Dễ review quy tắc nghiệp vụ dạng bảng.
- Có kế hoạch để phân tích scan, join và shuffle.

Giữa DataFrame và SQL, ưu tiên cách đội có thể bảo trì, kiểm tra và quan sát tốt. Không quyết định chỉ từ việc một bên nhìn ngắn hơn trong một ví dụ.

### 13.2. Parser hoặc thuật toán tùy biến

Input là một định dạng đặc thù không tự động buộc dùng RDD. Trước tiên xem data source/built-in parser và biểu diễn struct/array/map.

Nếu thư viện xử lý object/partition không thể biểu diễn phù hợp bằng structured API và cần khả năng classic, một đoạn RDD hoặc typed processing có thể có lý do. Giữ đoạn đó nhỏ, đo được và đưa output về schema ổn định để các phần quan hệ tiếp theo dễ vận hành.

Nếu cần loại một dòng lỗi, định nghĩa luồng quarantine và thống kê lỗi; đừng dùng broad exception để trả None rồi lặng lẽ mất dữ liệu.

### 13.3. Dịch vụ Scala/Java có kiểu miền

Dataset[T] có thể giúp giữ hợp đồng typed trong một dịch vụ đã dùng JVM. Cần xác định:

- T mô tả dữ liệu nào và nullability ra sao.
- Encoder có hỗ trợ kiểu đó không.
- Những đoạn nào thật sự cần object lambda.
- Những đoạn nào nên dùng cột/SQL để bộc lộ phép toán.
- Cách kiểm tra schema nguồn và dữ liệu khi decode.

Không hứa thay đổi một case class sẽ tự migrate bảng dữ liệu hoặc schema file cũ.

### 13.4. Đội mạnh SQL, nhiều người cùng review

SQL có thể là ngôn ngữ chung của analytics engineer, data engineer và reviewer nghiệp vụ. CTE/model có tên rõ thường dễ đối chiếu với yêu cầu.

Vẫn cần quy ước cho:

- SQL dialect và phiên bản runtime.
- Parameter/cấu hình môi trường.
- Test khóa, null, join cardinality và completeness.
- Revision, artifact và lineage.
- Query plan/metric và publication.

Chọn SQL không tự tạo tất cả quy trình DataOps đó.

### 13.5. Pipeline kết hợp có ranh giới rõ

Một kiến trúc có thể là:

```text
Nguồn bất biến / dữ liệu thô
           ↓
DataFrame + schema + parse/kiểm tra
           ↓
Vùng logic tùy biến typed/RDD nếu thực sự cần
           ↓
DataFrame/SQL cho join và tổng hợp
           ↓
Bảng đích + kiểm tra + publication
```

Không bắt buộc có vùng typed/RDD. Mỗi ranh giới cần trả lời được: nó giải quyết điều gì, đầu vào/đầu ra có hợp đồng nào, chi phí gì và cách điều tra lỗi ở đâu.


## 14. Đánh giá lựa chọn bằng bằng chứng

### 14.1. Chốt hợp đồng kết quả trước khi đo

Với báo cáo điện năng, hợp đồng gồm:

```text
Input: meter-snapshot-611 và snapshot factors tương ứng
Phạm vi: reading_day=2026-12-11, quality=ok
Join: site, với yêu cầu đúng một factor cho mỗi site hợp lệ
Grain output: một dòng mỗi area
Đơn vị: adjusted Wh nguyên theo quy tắc fixture
Kết quả chuẩn: north (4,920), south (1,150)
```

Nếu một phiên bản dùng inner join còn phiên bản khác dùng left join và tự fill factor=1, chúng không còn là hai triển khai cùng hợp đồng.

Không bắt đầu bằng việc so thời gian rồi mới hỏi hai output có cùng nghĩa không.

### 14.2. Kiểm tra tính đúng ở các ranh giới

Các trường hợp cần cân nhắc ngoài fixture gốc:

| Tình huống | Vấn đề có thể xảy ra | Điều phải quyết định |
|---|---|---|
| raw_wh NULL | SQL aggregate và object code có hành vi khác | Giữ unknown, loại, fail hay chính sách khác? |
| Site thiếu danh mục | Inner join bỏ reading | Phải fail/quarantine hay chấp nhận loại? |
| Danh mục trùng site | Join nhân dòng | Khóa danh mục và xử lý version nào? |
| Reading trùng khóa | Tổng bị nhân | Khóa nghiệp vụ và quy tắc dedup |
| raw_wh/factor ngoài miền | Overflow hoặc kết quả vô nghĩa | Kiểu số, range check và chính sách lỗi |
| Tập hợp lệ rỗng | Aggregate có thể có NULL/không có nhóm | Output và alert mong đợi |
| Nguồn thay đổi giữa action | Hai kết quả không cùng snapshot | Cơ chế đọc nhất quán và provenance |
| Retry task/application | Side effect có thể lặp | Idempotency/commit của sink |

API đúng ngữ nghĩa không cứu được một hợp đồng dữ liệu thiếu. Mỗi dòng cần chính sách nghiệp vụ và cách kiểm tra phù hợp.

### 14.3. So kế hoạch trước khi giải thích chênh lệch thời gian

Với DataFrame và SQL:

```python
df_result.explain(mode="formatted")
sql_result.explain(mode="formatted")
```

Xem nguồn scan, cột dùng, filter, join, exchange và aggregate. Các truy vấn tương đương có thể cho kế hoạch tương tự; không cam kết output explain phải giống từng ký tự.

Với Dataset có typed lambda, xem phần object processing và ranh giới serialization. Với RDD, cần đọc dependency/stage/task và metric phù hợp thay vì mong có cùng khả năng giải thích relational plan.

Một kế hoạch xem trước không thay thế execution metric hoặc chứng minh optimizer đã chọn đúng chiến lược cho mọi phân bố dữ liệu.

### 14.4. Đo cùng action và cùng trạng thái môi trường

Một benchmark có thể ghi:

- Revision và phiên bản runtime/adapter/connector liên quan.
- Snapshot, phạm vi và schema input.
- Cấu hình tài nguyên, partition và chế độ adaptive.
- Action cuối cùng: collect nhỏ, count hay write đủ output.
- Cache state và chi phí materialize nếu dùng cache.
- Wall time cùng metric scan/shuffle/spill/GC.
- Kết quả đối chiếu và giới hạn mẫu đo.

Không so RDD.collect toàn bộ bảng với DataFrame.count rồi gọi đó là so API. Hai action yêu cầu công việc khác nhau.

Không đo thời gian tạo biến DataFrame/SQL rồi so với thời gian một RDD action. Transformation/kế hoạch lazy và thực thi dữ liệu là các phạm vi khác nhau.

### 14.5. Một ví dụ ra quyết định có điều kiện

Giả sử workload production cũng có cấu trúc như fixture nhưng lớn hơn. Đội đang dùng Python và có nhiều model lọc/join/tổng hợp thông thường.

Một lựa chọn có căn cứ:

> Dùng DataFrame cho các hàm pipeline cần tái sử dụng và SQL cho phần model được đội review theo ngôn ngữ bảng. Giữ các phép tính bằng built-in expressions. Chỉ dùng RDD ở vùng có yêu cầu chưa được structured API đáp ứng, sau khi xác minh hỗ trợ môi trường và chi phí.

Nếu đội đã có thư viện Scala typed object với hợp đồng rõ, Dataset có thể được chọn cho vùng đó. Không cần kết luận lựa chọn Python ở trên là quy tắc cho đội Scala.

Một ghi chú quyết định nên nêu nhu cầu, lợi ích, giới hạn và bằng chứng. “Nhanh nhất” khi chưa đo workload tương đương là một tuyên bố quá mức.

## 15. Một số nhầm lẫn cần tránh

### 15.1. “RDD không có schema nên xử lý được mọi dữ liệu dễ hơn”

RDD có thể chứa object linh hoạt, nhưng người viết phải chịu trách nhiệm parse, kiểu giá trị, NULL/error và ngữ nghĩa tổ hợp. Tính linh hoạt có thể làm tăng công việc bảo trì.

DataFrame không chỉ dành cho bảng phẳng: dữ liệu lồng nhau có thể dùng struct/array/map khi được parse đúng. Một chuỗi JSON đầu vào không tự xác định API duy nhất.

### 15.2. “DataFrame chậm vì viết bằng Python”

PySpark DataFrame built-in thường mô tả kế hoạch Spark; nó không phải mặc định một vòng lặp Python trên từng dòng.

Phần Python UDF hoặc xử lý object có thể có chi phí riêng. Cần nhìn phép toán thực tế và ranh giới ngôn ngữ, không suy từ phần mở rộng .py của file.

### 15.3. “Dataset typed nên không có lỗi runtime”

Compiler giúp bắt một số lỗi code theo T. Schema nguồn, NULL, encoder, overflow, input sai và điều kiện nghiệp vụ vẫn cần kiểm chứng.

Ngay trong Dataset, select/expr/SQL dùng tên cột chuỗi không có cùng kiểu kiểm tra với r.raw_wh trong lambda typed.

### 15.4. “SQL luôn nhanh hơn DataFrame”

Cả hai có thể diễn đạt cùng phép toán structured và dùng cùng nền tảng thực thi. Nếu một bên dùng UDF hoặc làm khác join/filter, chênh lệch không chỉ do SQL hay DSL.

Chọn cách viết để giữ ngữ nghĩa, khả năng tối ưu và khả năng bảo trì. Xem kế hoạch/metric nếu cần quyết định hiệu năng.

### 15.5. “Chuyển qua lại API là miễn phí”

Không phải mọi phép chuyển đều collect, nhưng có thể thêm object conversion, serialization hoặc mất khả năng tối ưu xuyên qua hàm tùy ý.

Giữ schema/kiểu ở ranh giới và giải thích lý do chuyển. Không lấy việc code vẫn chạy làm bằng chứng chi phí không đáng kể.

### 15.6. “Schema khớp nghĩa là có thể công bố dữ liệu”

Schema chỉ là một lớp hợp đồng. Cần thêm kiểm tra phạm vi, khóa, cardinality join, đơn vị và kết quả nghiệp vụ.

Một báo cáo north=1520 do danh mục A trùng vẫn có schema hoàn toàn hợp lệ. Đó là lỗi dữ liệu/logic cần được phát hiện riêng.

## 16. Bài tập thực hành

Các tình huống dưới đây độc lập trừ khi đề yêu cầu dùng fixture gốc. Không cộng dồn các thay đổi danh mục/NULL giữa các bài.

### Bài 1 — Chọn API theo nhu cầu

Với mỗi tình huống, chọn API khởi đầu hợp lý, nêu lý do và một điều phải kiểm chứng:

1. Đội Python cần đọc bảng, lọc ngày, join dimension và ghi mart.
2. Đội analytics cần review nhiều CTE/window theo định nghĩa nghiệp vụ.
3. Dịch vụ Scala có thư viện logic nhận/trả object miền được kiểm tra kiểu.
4. Một thuật toán batch đặc thù cần xử lý partition và không biểu diễn thuận tiện bằng structured API hiện có.
5. Pipeline chỉ có môi trường Spark Connect nhưng một người định dùng spark.sparkContext.parallelize.

Không cần ép cả năm tình huống vào một API duy nhất.

### Bài 2 — Tính kết quả fixture

Tính:

- Số reading trong snapshot.
- Số reading được chọn sau điều kiện ngày và quality.
- Tổng adjusted_wh theo site.
- Số reading và adjusted_wh theo area.
- Tổng Wh toàn bộ output.

Nêu ID nào bị loại và lý do. Vì sao bốn cách viết phải giữ đúng các điều kiện này trước khi so hiệu năng?

### Bài 3 — Phân biệt các lớp kiểm tra

Đánh giá các phát biểu:

1. Python dataclass làm PySpark DataFrame thành Dataset[Dataclass].
2. DataFrame trong Scala là Dataset[Row].
3. RDD[MeterReading] trong Scala không có lợi ích kiểm tra kiểu nào.
4. Dataset[MeterReading] bảo đảm raw_wh không âm.
5. col("raw_wh") được compiler Scala kiểm tra tên cột giống r.raw_wh.
6. Encoder tự migrate schema nguồn không tương thích.

Sửa câu sai và nêu lớp bảo vệ nào cần thêm.

### Bài 4 — Join nhân dòng hoặc mất dòng

**Tình huống A độc lập:** thêm một dòng danh mục giống hệt ("A","north",2) vào factors. Dùng nguyên inner join và aggregate của fixture.

Tính số dòng sau join, north/south reading_count và adjusted_wh. Tổng toàn bộ là bao nhiêu? Chỉ so schema có phát hiện được không?

**Tình huống B độc lập:** quay về fixture gốc rồi xóa factor của site B. Tính output inner join. Cần kiểm tra gì để tránh mất reading mà không hay biết?

### Bài 5 — NULL và tương đương giữa API

Trong một tình huống độc lập, giữ fixture gốc nhưng raw_wh của reading_id=3 là NULL. Không tự fill hoặc loại dòng. quality/ngày vẫn hợp lệ, factor B vẫn có.

Theo ngữ nghĩa Spark SQL/DataFrame:

1. COUNT(*) của nhóm south là bao nhiêu?
2. COUNT(adjusted_wh) của south là bao nhiêu?
3. SUM(adjusted_wh) của south là gì?
4. Nếu RDD dùng phép nhân Python trên None thì có thể xảy ra gì?

Nêu chính sách cần định nghĩa trước khi tuyên bố hai triển khai tương đương. Không chọn thay NULL bằng 0 chỉ để test qua nếu chưa có quy tắc nghiệp vụ.

### Bài 6 — Chuyển API và optimizer

Một kỹ sư dùng spark.read.parquet, chuyển .rdd để filter bằng lambda, tạo lại DataFrame rồi groupBy. Họ nói optimizer sẽ tự biến toàn bộ pipeline về cùng predicate pushdown như filter built-in.

Đánh giá phát biểu đó. Đề xuất cách viết nếu nhu cầu chỉ là lọc reading_day/quality và nhân factor. Nêu một trường hợp ranh giới RDD/typed processing có thể có lý do thật.

### Bài 7 — So hiệu năng có cùng mục tiêu

Một thử nghiệm báo:

- SQL chỉ được đo tới lúc spark.sql trả DataFrame.
- DataFrame được đo tới sau write đủ output.
- RDD được đo tới sau collect toàn bộ input về driver.

Có thể xếp hạng API từ ba con số không? Thiết kế lại cách so gồm điều kiện input, action, cache, tài nguyên, tính đúng và metric cần xem.

Vì sao hai output cùng count chưa đủ chứng minh tương đương?

### Bài 8 — Thiết kế pipeline và quyết định lựa chọn

Thiết kế ngắn cho workload meter-snapshot-611, gồm ingest/schema, kiểm tra danh mục, lọc, hiệu chỉnh, tổng hợp, đối chiếu và publication.

Chọn API cho từng phần cần thiết và nêu ranh giới nếu có. Ghi ít nhất một lý do không cần chuyển qua RDD/Dataset cho phép tính đơn giản trong fixture.

Nếu tổ chức buộc dùng Scala và đã có thư viện kiểu miền, quyết định có thể thay đổi ở đâu? Cần giữ những hợp đồng nào dù đổi API?

## 17. Hướng dẫn tự đối chiếu

### Bài 1

1. DataFrame là khởi đầu phù hợp trong đội Python cho ETL có cấu trúc; kiểm tra schema, join cardinality, kế hoạch và output.
2. SQL tự nhiên cho đội cùng review phép toán bảng/CTE/window; vẫn cần revision, test và runtime/cấu hình rõ.
3. Dataset[T] có thể hợp lý cho vùng logic Scala typed; kiểm tra encoder/schema/NULL và mức cần object processing.
4. RDD có thể được cân nhắc trong môi trường classic nếu yêu cầu thật sự cần; kiểm tra partition, serialization, khả năng tổ hợp và chi phí.
5. Cần đổi thiết kế hoặc môi trường được hỗ trợ: Connect không cung cấp RDD/SparkContext tương đương classic. Không dùng private API để giả định tương thích.

Lựa chọn có thể kết hợp SQL và DataFrame trong cùng lớp structured, không buộc đặt ranh giới bằng collect.

### Bài 2

```text
Snapshot: 8 reading
Hợp lệ:   5 reading, ID 1,2,3,5,6

Site A: 600 Wh, 2 reading
Site B: 150 Wh, 1 reading
Site C: 320 Wh, 2 reading

north:  920 Wh, 4 reading
south:  150 Wh, 1 reading
Tổng:  1070 Wh, 5 reading
```

ID 4 quality=bad, ID 7 quality=estimated, ID 8 ngày 2026-12-10.

Nếu không giữ cùng lọc/join/đơn vị/khóa, các cách viết giải các bài toán khác nhau. Một kết quả nhanh hơn do bỏ dữ liệu cần thiết không phải tối ưu hợp lệ.

### Bài 3

1. Sai. Dataclass/type hints giúp code Python theo công cụ tương ứng, không tạo typed Dataset API của Spark.
2. Đúng trong quan hệ API Scala đang xét.
3. Sai. Scala vẫn kiểm tra kiểu của RDD[T] và các thao tác object; RDD không tự có đầy đủ schema/optimizer structured.
4. Sai. Long hợp lệ về kiểu vẫn có thể âm; cần range/business checks.
5. Sai. Chuỗi tên cột cần analyzer/schema xác minh; truy cập field typed do compiler kiểm tra theo T.
6. Sai. Encoder ánh xạ object với biểu diễn Spark SQL; schema và dữ liệu nguồn phải tương thích theo hợp đồng, không tự migrate theo mong muốn.

Cần kết hợp kiểm tra code/type, schema/analyzer và data quality.

### Bài 4

**A — Trùng factor A:**

Hai reading A đều match hai dòng danh mục, nên A tạo 4 dòng thay vì 2.

```text
Sau join: 7 dòng

north:
  reading_count = 6
  adjusted_wh   = 1200 (A bị nhân đôi) + 320 (C) = 1520

south:
  reading_count = 1
  adjusted_wh   = 150

Tổng: 7 reading theo kết quả join, 1670 Wh
```

Schema vẫn đúng, nên không phát hiện bằng schema đơn thuần. Cần uniqueness của danh mục theo key/version, join match/cardinality và đối soát với input hợp lệ.

**B — Thiếu factor B:**

Inner join bỏ reading_id=3. Output chỉ còn north: 4 reading, 920 Wh; không có nhóm south. Tổng sau join là 4 dòng và 920 Wh.

Kiểm tra left-anti/missing match hoặc một phép đối soát tương ứng trước khi chấp thuận kết quả. Việc dùng left join rồi tự chọn hệ số mặc định cũng là thay đổi nghiệp vụ cần được định nghĩa, không phải sửa kỹ thuật vô điều kiện.

### Bài 5

Nhóm south vẫn có một reading match, nhưng adjusted_wh là NULL do input NULL.

```text
COUNT(*)             = 1
COUNT(adjusted_wh)    = 0
SUM(adjusted_wh)      = NULL
```

Đây là hệ quả khác nhau của đếm dòng, đếm giá trị không NULL và aggregate. [Ngữ nghĩa NULL trong Spark SQL](https://spark.apache.org/docs/latest/sql-ref-null-semantics.html).

RDD Python nhân None với một số nguyên theo cách trực tiếp có thể phát sinh lỗi kiểu, nếu code không xử lý. Không được coi đó tự là cùng hành vi với SQL trả NULL.

Cần quyết định unknown value có làm fail/quarantine, được giữ NULL hay có quy tắc thay thế được phê duyệt; đồng thời thống nhất count, sum, kiểu output và trường hợp rỗng.

### Bài 6

Phát biểu quá mạnh. Logic lambda trong RDD không tự được optimizer structured nhìn xuyên và đẩy thành filter ở Parquet scan chỉ vì bước sau đã tạo lại DataFrame.

Dùng filter theo Column/SQL và phép nhân built-in nếu đó là toàn bộ nhu cầu. Xem plan/metric để xác minh cột/filter thực sự được áp dụng ở đâu.

Một thư viện thuật toán hoặc parsing partition đặc thù chưa có cách structured phù hợp có thể biện minh cho vùng RDD/typed processing. Phải giới hạn ranh giới, quản lý schema, lỗi và đo chi phí.

### Bài 7

Không thể xếp hạng: ba phép đo khác công việc. SQL chủ yếu dựng plan; DataFrame thực hiện output write; RDD đưa toàn input về driver.

Một thử nghiệm hợp lý cần:

- Cùng snapshot/schema/phạm vi và quy tắc join/NULL/kiểu số.
- Cùng kết quả cuối và action tương đương.
- Tài nguyên/runtime/partition có ghi nhận, trạng thái cache được kiểm soát.
- Tính cả materialization/warm-up nếu thuộc workload cần phục vụ.
- Đối chiếu nội dung theo khóa, duplicate và giá trị.
- Xem wall time, scan/shuffle/spill/serialization/GC theo khả năng quan sát.

Hai output có thể cùng số dòng nhưng khác area/tổng Wh hoặc trùng một vùng, thiếu vùng khác. Count không chứng minh nội dung tương đương.

### Bài 8

Một phương án phù hợp:

1. Đọc input và factor snapshot bằng DataFrame với schema/đơn vị rõ.
2. Kiểm tra reading_id và uniqueness/site coverage của danh mục.
3. Dùng DataFrame hoặc SQL để lọc ngày/quality, join và tính adjusted_wh.
4. Group theo area bằng built-in aggregate.
5. Đối chiếu số reading và tổng theo fixture/tiêu chí production trên cùng input.
6. Ghi bằng connector/table format được quản lý, kiểm tra commit/output.
7. Chỉ publication sau tiêu chí dữ liệu và vận hành; lưu revision/input/config/lineage phù hợp.

Không cần RDD/Dataset để nhân hai cột và SUM/COUNT thông thường. Giữ phép toán structured giúp hợp đồng rõ và tránh ranh giới object không cần thiết.

Nếu tổ chức dùng Scala với thư viện miền typed, có thể dùng Dataset ở vùng logic đó, rồi phối hợp relational API cho join/aggregate. Vẫn phải giữ input scope, khóa/join cardinality, NULL, đơn vị, miền số, output grain và kiểm tra nghiệp vụ.

## 18. Phạm vi của ví dụ

Dữ liệu và code trong bài phục vụ học cách lựa chọn API, chưa được thực thi hoặc benchmark trên một cluster thật trong quá trình viết.

Khi triển khai, xác minh đúng phiên bản Spark, ngôn ngữ, kiểu kết nối và khả năng connector. Chọn API bằng yêu cầu công việc, hợp đồng dữ liệu và bằng chứng từ kế hoạch/thực thi; việc chuyển API không tự tạo ra chất lượng dữ liệu hoặc khả năng publication đáng tin.
