# Phân tích chi phí serialization, UDF và trao đổi giữa Python với JVM

## 1. Code viết bằng Python không có nghĩa mọi dòng chạy trong Python

Một pipeline PySpark có thể gọi các hàm như `select`, `when`, `sum`, `join` từ chương trình Python, nhưng phần xử lý dữ liệu vẫn được engine Spark thực thi theo plan. Khi thêm Python UDF, một phần dữ liệu phải được đưa sang Python worker rồi nhận kết quả trở lại.

Hai đoạn code có cùng số dòng và cùng công thức vẫn có thể khác đáng kể về:

- Chi phí chuyển biểu diễn và serialization/deserialization.
- Bytes qua ranh giới process.
- Số lần gọi hàm và tạo object.
- Khả năng optimizer nhìn thấy biểu thức.
- Memory của JVM, Python và Arrow/Pandas buffers.
- Hành vi kiểu dữ liệu, null và lỗi.

Bài dùng pipeline phân loại độ trễ request API trước khi ghi bảng phân tích. Fixture lớn là dữ liệu giả lập để suy luận; lab nhỏ cung cấp code và output kỳ vọng. Bài chưa đo benchmark trên cluster thật.

Mục tiêu là tìm đúng ranh giới đắt và chọn cách thực hiện giữ nguyên hợp đồng dữ liệu. Không có một serializer hay một loại UDF luôn nhanh nhất cho mọi workload.

## 2. Bản đồ đường đi từ driver tới executor

### 2.1. Driver Python thường dựng kế hoạch

Trong PySpark classic, các API DataFrame/Column như:

```python
from pyspark.sql import functions as F

result = source.select(
    "request_id",
    F.when(F.col("latency_ms") >= 500, "slow")
     .otherwise("normal")
     .alias("latency_band"),
)
```

mô tả biểu thức cần thực hiện. Python code trên driver giao tiếp với runtime JVM để dựng/điều phối plan. Đây không phải một Python callback được gọi qua Py4J cho từng row của toàn bộ dataset.

Spark Connect có mô hình client/server khác, nên bài tập runtime phía dưới ghim vào **PySpark classic Spark 3.5.7**. Dù ở client nào, cần phân biệt thao tác xây plan với hàm Python thực thi trên dữ liệu.

### 2.2. Python UDF tạo đường xử lý dữ liệu ở worker

Sơ đồ khái niệm cho một nhánh Python UDF:

```text
Driver:
Python dựng query → Spark lập kế hoạch và gửi task

Executor:
JVM scan/filter
    → lấy các cột UDF cần
        → serialize/chuyển batch
            → Python worker nhận và chuyển thành đối tượng
                → chạy logic Python
                    → serialize/chuyển kết quả
                        → JVM nhận kết quả
                            → tiếp tục project/aggregate/write
```

Python worker thường là process liên quan executor/task, không phải chương trình Python trên driver xử lý toàn bộ row. Workers có thể được tái dùng tùy runtime/cấu hình; không giả định mỗi row hoặc mỗi UDF call tạo một process mới.

Chi phí khởi động worker, import thư viện và khởi tạo model có thể xuất hiện ở lần đầu. Nếu workers được tái dùng, lần chạy sau khác điều kiện ban đầu. Ghi trạng thái này khi benchmark.

### 2.3. Cùng máy vẫn có chi phí

Trao đổi JVM/Python worker thường là ranh giới process trên worker host, khác shuffle giữa các executor.

Ngay khi không có network shuffle:

- Dữ liệu vẫn cần được đóng gói/chuyển qua kênh trao đổi.
- Có thể cần chuyển từ biểu diễn nội bộ Spark sang dạng Python/Pandas.
- Output phải phù hợp schema rồi được đưa về engine.
- Hai phía cần buffers và có thể tạo nhiều bản sao tạm.

Không đọc “không có Exchange” thành “không có chi phí trao đổi dữ liệu”.

### 2.4. Phân biệt các loại serialization

| Ranh giới | Ví dụ dữ liệu | Câu hỏi đúng |
|---|---|---|
| Gửi task/closure | Hàm, tham chiếu, cấu hình task | Có capture object quá lớn hoặc khó serialize không? |
| Shuffle/cache ở phạm vi engine | Các record/structure theo execution path | Serializer/biểu diễn nào thực sự được dùng? |
| JVM ↔ Python worker | Input/output của Python UDF | Pickle hay Arrow, schema, batch và row width? |
| Driver collect/toPandas | Kết quả gửi về client | Kết quả có vừa memory driver/client không? |
| Ghi file/table | Parquet/ORC/JSON, commit | Encoding/codec/layout và sink cost? |

Thay một cấu hình ở hàng shuffle không tự thay protocol của hàng Python UDF. Bật Arrow cho một conversion driver cũng không mặc định tối ưu mọi đường UDF.

## 3. Mô hình chi phí: nhiều phần có thể chồng thời gian

### 3.1. Một phân rã để đặt giả thuyết

Với một đoạn Python UDF, có thể nghĩ tới:

```text
T_liên_quan =
  chuẩn bị dữ liệu ở JVM
+ serialize/chuyển vào
+ tạo/chuyển đối tượng Python hoặc Pandas
+ logic hàm
+ serialize/chuyển ra
+ chuyển kết quả về biểu diễn engine
+ startup/import/scheduling có liên quan
```

Đây là các thành phần để điều tra, không phải công thức cộng mọi cột UI thành wall time. Một số hoạt động được pipeline/overlap; nhiều task chạy đồng thời.

Nếu hàm chỉ so sánh một số với threshold, phần logic có thể rất nhỏ so với chi phí ranh giới. Nếu hàm chạy mô hình tính toán nặng, phần logic có thể chi phối hơn.

### 3.2. Mô hình calls và batches

Giả sử có N rows, batch capacity B và mỗi batch có overhead h. Trong mô hình đơn giản:

```text
số batch ≈ ceil(N / B)
batch overhead ≈ số batch × h
logic row-wise ≈ N × chi phí_hàm_mỗi_row
```

Batch lớn hơn có thể giảm số lần đóng gói, nhưng không xóa chi phí N lần logic row-wise. Batch size tối ưu còn bị giới hạn bởi row width, memory, output width và concurrency.

Một task có thể xử lý nhiều batch. Giảm số batch không có nghĩa giảm số task/partition.

### 3.3. Bytes vào và bytes ra đều quan trọng

Một UDF nhận một cột số nhưng trả JSON dài có thể có output bytes lớn hơn nhiều input bytes. Một UDF nhận nguyên struct rộng chỉ để dùng hai trường có thể tạo chi phí chuyển dữ liệu không cần thiết.

Đọc danh sách argument thực sự của Python node. Không mặc định toàn bộ cột của DataFrame đều được gửi vào Python nếu plan chỉ yêu cầu một cột; cũng không mặc định một struct argument là hẹp.

Ưu tiên contract output có kiểu rõ và chỉ chứa thông tin consumer cần. Nếu cần nhiều giá trị liên quan, struct có thể hữu ích, nhưng footprint và cách downstream sử dụng phải được đo.

### 3.4. Memory không chỉ nằm trong heap JVM

Trong cùng khoảng xử lý có thể có:

```text
JVM input/output buffers
Arrow buffers
Python object graph hoặc Pandas arrays
bản sao trung gian khi chuyển kiểu
model/library state
task execution memory khác
```

Python process hoặc native allocation không nhất thiết hiện đầy đủ trong metric heap/peak execution memory của Spark SQL.

Tăng executor heap chưa chắc giải quyết container bị kill do tổng memory ngoài heap. Trước khi đổi tài nguyên, xác định process nào tăng, batch nào lớn và nhóm task nào đồng thời.

## 4. Ưu tiên biểu thức Spark khi ngữ nghĩa phù hợp

### 4.1. Built-in giúp engine nhìn thấy công việc

Các hàm sẵn như when, cast, regexp_extract, from_json, transform trên array, aggregate và window thể hiện ý định trong plan. Engine có cơ hội kết hợp và tối ưu phù hợp với biểu thức được hỗ trợ.

Python UDF chứa logic người dùng mà engine không hiểu sâu theo cách hiểu các biểu thức built-in. Nó còn thêm ranh giới JVM/Python.

Không khẳng định mọi built-in luôn codegen hoặc luôn nhanh hơn. Một biểu thức native phức tạp vẫn cần đo; nhưng với công việc đã có primitive phù hợp, đó là candidate đầu tiên đáng thử.

### 4.2. Ví dụ phân loại độ trễ có hợp đồng đầy đủ

Quy tắc của bài:

| latency_ms | latency_band |
|---|---|
| null | unknown |
| Nhỏ hơn 0 | invalid |
| Từ 0 đến 499, gồm hai đầu | normal |
| Từ 500 trở lên | slow |

Input là LongType số nguyên millisecond, không có NaN/Infinity vì không phải float. Null và số âm được giữ, không loại dòng.

Python function:

```python
def latency_band_python(value):
    if value is None:
        return "unknown"
    if value < 0:
        return "invalid"
    if value >= 500:
        return "slow"
    return "normal"
```

Biểu thức Spark tương ứng:

```python
latency_band_native = (
    F.when(F.col("latency_ms").isNull(), F.lit("unknown"))
     .when(F.col("latency_ms") < 0, F.lit("invalid"))
     .when(F.col("latency_ms") >= 500, F.lit("slow"))
     .otherwise(F.lit("normal"))
)
```

Các nhánh và threshold phải được giữ. Thay bằng `latency_ms > 500` làm row đúng 500 ms đổi nhóm. Đổi null thành normal cũng thay định nghĩa chất lượng dữ liệu.

### 4.3. Rewrite cần kiểm tra kiểu và biên

Ngoài ví dụ số nguyên đơn giản, các khác biệt cần kiểm tra gồm:

- Null so với NaN; empty string so với null.
- Decimal precision/scale và rounding.
- Integer overflow và hành vi ANSI/cast.
- Timestamp/timezone/độ phân giải thời gian.
- Regex/Unicode/collation và quy tắc trim.
- Binary bytes so với số ký tự của string.
- Schema của array/map/struct và phần tử null.
- Lỗi của input malformed.

Ví dụ Python len(text) đếm theo định nghĩa string Python, không mặc định là số UTF-8 bytes. Một expression Spark cần chọn đúng hàm theo hợp đồng; so nhanh mà dùng đơn vị khác không phải tối ưu đúng.

### 4.4. Không dựa vào short-circuit để bảo vệ UDF lỗi

Một người viết có thể thử:

```python
# Không lấy cách viết bên ngoài này làm bảo đảm hàm không gặp null.
F.when(F.col("x").isNotNull(), unsafe_udf("x"))
```

Spark không bảo đảm short-circuit/conditional execution của Python UDF theo kỳ vọng đó; UDF có thể được thực thi nội bộ trên giá trị cần tự bảo vệ. API cũng coi UDF deterministic theo mặc định, và tối ưu có thể làm số invocations khác số lần xuất hiện trong query. [Lưu ý của API udf](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.functions.udf.html).

Đưa null/domain guards vào hàm Python nếu hàm có thể nhận input đó. Nếu hàm không xác định, khai báo phù hợp; việc khai báo không biến side effect thành exactly-once.

Không dùng counter in-memory của Python worker để chứng minh một business row chỉ được gọi đúng một lần qua retry/optimization.

## 5. Scalar Python UDF và Arrow-optimized scalar UDF

### 5.1. Scalar UDF thường vẫn là row-oriented logic

```python
from pyspark.sql.types import StringType

band_scalar = F.udf(
    latency_band_python,
    returnType=StringType(),
    useArrow=False,
)
```

Với loại thông thường này trong phạm vi lab, logic nhận một giá trị rồi trả một giá trị. Engine có thể gom dữ liệu khi trao đổi; không nên mô tả rằng từng row luôn tạo một socket call riêng.

Dù trao đổi theo batch, Python vẫn có số lần evaluation logic theo kiểu scalar. Python object creation và call overhead có thể lớn khi hàm rất đơn giản.

### 5.2. Arrow thay đường trao đổi, không tự vectorize hàm

```python
band_arrow_scalar = F.udf(
    latency_band_python,
    returnType=StringType(),
    useArrow=True,
)
```

Trong Spark 3.5.7, Arrow Python UDF sử dụng Arrow để chuyển dữ liệu/serialization hiệu quả hơn nhưng vẫn thực thi hàm scalar theo row. Đây là khác biệt quan trọng với một Pandas UDF dùng phép toán vectorized. [Arrow Python UDFs](https://spark.apache.org/docs/3.5.7/api/python/user_guide/sql/arrow_pandas.html#arrow-python-udfs).

Arrow không chuyển latency_band_python thành Catalyst expression và không xóa process boundary. Nó cũng không bảo đảm zero-copy trên toàn đường Spark → Python objects → Spark.

### 5.3. Cấu hình cần đúng scope và thời điểm

Khi `useArrow=None` hoặc không đặt, cấu hình `spark.sql.execution.pythonUDF.arrow.enabled` tham gia quyết định của scalar UDF theo phiên bản. Đặt useArrow rõ trong thí nghiệm giúp tránh thay đổi global session làm hai candidate khác ngoài ý định.

Không nhầm cấu hình này với `spark.sql.execution.arrow.pyspark.enabled` thường dùng cho các conversion như toPandas/createDataFrame. Tên có Arrow chưa có nghĩa cùng phạm vi.

Arrow/Pandas/Python và schema phải tương thích với Spark version trên executors. Không chỉ cài thư viện ở driver rồi cho rằng workers đã có cùng môi trường.

### 5.4. Type coercion vẫn là phần của correctness

Các đường pickled và Arrow có thể khác cách xử lý khi Python function trả kiểu không khớp returnType. Không dựa vào implicit conversion để “sửa hộ” một hàm trả string nhưng khai báo integer.

Hãy:

```text
khai báo schema đúng
→ trả Python values đúng loại
→ kiểm tra null/biên/malformed
→ đối chiếu candidate theo từng business key
```

Một candidate nhanh vì một số giá trị bị chuyển thành null hoặc lỗi sớm chưa đáp ứng hợp đồng.


## 6. Pandas UDF: batch API cần logic phù hợp

### 6.1. Series-to-Series giữ số dòng và thứ tự tương ứng

Một scalar Pandas UDF nhận một hoặc nhiều Pandas Series của batch nội bộ và trả Series cùng độ dài. Batch không phải toàn bộ cột của dataset. [API pandas_udf](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.functions.pandas_udf.html).

Ví dụ cùng hợp đồng phân loại:

```python
import pandas as pd
from pyspark.sql.functions import pandas_udf

@pandas_udf("string")
def band_pandas(values: pd.Series) -> pd.Series:
    out = pd.Series("normal", index=values.index, dtype="object")
    out.loc[values.isna()] = "unknown"
    out.loc[values.lt(0).fillna(False)] = "invalid"
    out.loc[values.ge(500).fillna(False)] = "slow"
    return out
```

Null được xử lý riêng. Các mask so sánh không được phép vô tình đổi null thành normal.

Bài dùng số nguyên và threshold đơn giản. Với phép số học trên giá trị lớn, precision/nullable dtype của Pandas cần được kiểm tra riêng; không suy mọi LongType/DecimalType đều đi qua Pandas mà không có thay đổi biểu diễn.

### 6.2. Pandas API không tự bảo đảm vectorization hiệu quả

Đoạn sau vẫn gọi hàm Python cho từng phần tử theo cách apply:

```python
@pandas_udf("string")
def band_with_apply(values: pd.Series) -> pd.Series:
    return values.apply(latency_band_python)
```

Nó có đường trao đổi batch nhưng chưa khai thác cùng kiểu phép toán mask/vectorized như candidate trên. Một số string operations cũng có đường thực thi/object allocation khác nhau; “dùng Pandas” không tự tạo SIMD hay mã máy tối ưu cho mọi hàm.

Đo throughput và footprint với schema/value distribution thực. Nếu chỉ là vài phép when, native expression có thể tránh cả đường Python.

### 6.3. Batch size là record limit, không phải memory limit

`spark.sql.execution.arrow.maxRecordsPerBatch` giới hạn số row của các Arrow batches thuộc phạm vi hỗ trợ. Một partition có thể thành nhiều batch. [Cấu hình Arrow batch](https://spark.apache.org/docs/3.5.7/api/python/user_guide/sql/arrow_pandas.html#setting-arrow-batch-size).

10.000 row số nguyên khác xa 10.000 row chứa string/array lớn. Batch lớn hơn có thể giảm overhead chuyển batch nhưng tăng memory tạm; batch nhỏ quá có thể làm overhead chi phối.

Không đặt batch size lớn nhất máy từng chạy thành công cho mọi workload. Cần xét:

- Số cột/độ rộng và giá trị cực lớn.
- Output có nở ra không.
- Số worker/task đồng thời.
- Pandas/native library copies.
- Memory của container và các process.
- Phân bố thời gian task, không chỉ average.

Không chia dữ liệu thành ít partition hơn chỉ để giảm số batch: partition size và batch size là hai quyết định khác nhau.

### 6.4. Grouped Pandas không tương đương scalar batch

`groupBy(...).applyInPandas(...)` trong Spark 3.5.7 cần shuffle và đưa cả group vào memory cho hàm. Một group rất lớn có thể gây OOM; maxRecordsPerBatch không phải công cụ chia nhỏ group này. [API applyInPandas](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.GroupedData.applyInPandas.html).

Nếu chỉ phân loại latency của từng request, thêm groupBy rồi applyInPandas là đổi execution shape không cần thiết.

Với công việc thực sự cần toàn group, kiểm tra group cardinality/bytes lớn nhất, key skew và schema output. Không chỉ dùng average group size.

`mapInPandas` là API khác, làm việc với iterator các Pandas DataFrame và có thể thay đổi số dòng output. Khi dùng nó để lọc/expand rows, phải kiểm tra grain/cardinality theo hợp đồng, không áp luật cùng độ dài của Series-to-Series một cách máy móc.

### 6.5. Iterator API có thể hỗ trợ khởi tạo theo phạm vi phù hợp

Một số Pandas UDF dạng iterator cho phép khởi tạo state/library một lần cho iterator xử lý rồi dùng qua nhiều batch.

Hữu ích khi model initialization tốn kém, nhưng:

- Không coi state local là shared global trên toàn application.
- Worker/task retry có thể khởi tạo lại.
- Model có footprint riêng và có thể nhân theo worker concurrency.
- Không suy “khởi tạo một lần” thành exactly-once nghiệp vụ.
- Output order/cardinality/schema vẫn phải đúng API.

Nếu built-in không diễn đạt được thuật toán Python/library chuyên biệt, chọn batch/iterator API phù hợp là một hướng hợp lý. Quyết định dựa trên workload, không trên việc loại bỏ Python bằng mọi giá.

## 7. Giảm công việc đi qua ranh giới Python

### 7.1. Đưa filter độc lập tới trước khi hợp lệ

Nếu chỉ cần request ngày đích và route thuộc phạm vi báo cáo, lọc theo các cột gốc trước UDF có thể giảm số row cần Python xử lý.

```python
selected = (
    source
    .where(F.col("event_date") == F.lit(target_date))
    .where(F.col("route_class") == F.lit("public"))
)

scored = selected.withColumn(
    "latency_band", band_scalar("latency_ms")
)
```

Phải xác minh plan thật đặt filter ở đâu. Viết withColumn/filter theo thứ tự code không bảo đảm engine thực thi từng dòng theo thứ tự đó; optimizer có thể rewrite.

Không đưa filter phụ thuộc output UDF lên trước bằng một điều kiện khác gần giống nếu chưa chứng minh tương đương. Lọc số âm/null chỉ để UDF đỡ làm việc đã đổi hợp đồng bài này.

### 7.2. Chỉ truyền argument cần thiết

Nếu hàm chỉ cần latency_ms:

```python
band_scalar("latency_ms")
```

không cần truyền:

```python
band_from_struct(F.struct("*"))
```

rồi đọc một field trong Python. Nguyên struct có thể chứa payload/header/body lớn và các cột không liên quan.

Column pruning có thể giảm input Python node, nhưng cần đọc plan/metric. Không tính byte saving từ schema logic nếu actual argument/encoding chưa xác nhận.

### 7.3. Tránh chuyến đi về lặp lại không cần thiết

Một chuỗi có thể có dạng:

```text
JVM expression
  → Python UDF A
    → JVM operation
      → Python UDF B
        → JVM write
```

Nếu A/B độc lập hoặc có thể gom hợp lý, planner có thể batch/combine một số Python expressions trong điều kiện phù hợp. Không đếm mỗi withColumn là một chuyến đi process chắc chắn.

Đọc số Python evaluation nodes và argument/dependency của từng node. Nếu nhiều ranh giới thật sự tồn tại, cân nhắc:

- Thay phần đơn giản bằng built-in.
- Gom phần Python liên quan khi giữ schema rõ và không trả payload thừa.
- Giữ filter/projection độc lập ở engine.
- Tránh quay về DataFrame.rdd rồi lại createDataFrame nếu không có nhu cầu phù hợp.

Gom tất cả vào một UDF khổng lồ cũng có thể làm mất tối ưu cột/filter và khó kiểm tra. Mục tiêu là giảm ranh giới cần thiết và lượng dữ liệu qua nó, không chỉ giảm số dòng code.

### 7.4. Closure và thư viện là một nguồn chi phí khác

Một UDF capture object lớn từ driver có thể làm task/closure payload tăng hoặc không serialize được. Ví dụ vô tình tham chiếu self chứa SparkSession, connection hoặc toàn bảng lookup là dấu hiệu cần sửa thiết kế.

Các hướng xem xét:

- Giữ closure nhỏ, chỉ chứa tham số cần thiết.
- Phân phối dependencies đúng môi trường workers.
- Dùng lookup join nếu đó là quan hệ dữ liệu phù hợp.
- Dùng broadcast variable cho một object nhỏ khi API/workload phù hợp, với lifecycle và memory được tính.
- Dùng khởi tạo theo iterator/worker scope phù hợp cho thư viện/model, đo startup và replication.

Broadcast một object không xóa chi phí per-row UDF, không tạo Catalyst join và không làm object lớn tự vừa memory.

### 7.5. Không sửa nhầm bằng Kryo hoặc collect

`spark.serializer=KryoSerializer` liên quan các đường serialization phía JVM/RDD được cấu hình. Nó không tự đổi scalar Python UDF từ pickle sang Arrow, không xóa Python calls và không viết lại UDF thành built-in. [Phạm vi data serialization trong Spark](https://spark.apache.org/docs/3.5.7/tuning.html#data-serialization).

Tương tự, collect/toPandas không là cách tăng tốc phân tán bằng việc “bỏ JVM”. ToPandas đưa toàn bộ kết quả vào memory phía driver; Arrow hỗ trợ conversion không biến nó thành xử lý phân tán. [API toPandas](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.toPandas.html).

Nếu kết quả thực sự nhỏ và cần phân tích local, điều đó có thể đúng mục tiêu. Với hàng triệu request chi tiết, cần đánh giá memory và yêu cầu output trước khi đưa về driver.

## 8. Fixture lớn: phân loại 12 triệu request

### 8.1. Input và output contract

Batch đọc snapshot bất biến `api_requests_q18`, chứa 36 triệu request của ba ngày. Ngày đích `2026-07-09` có 12 triệu rows.

| Thuộc tính | Hợp đồng |
|---|---|
| Grain | Một output trên mỗi request_id của ngày đích |
| request_id | Duy nhất, không null |
| latency_ms | LongType, null/âm được giữ và phân loại |
| latency_band | string thuộc normal/slow/unknown/invalid |
| Threshold slow | Từ 500 ms trở lên |
| Output columns | request_id, event_date, latency_ms, latency_band |
| Action thực nghiệm | Write toàn bộ output vào staging, cùng format/options |
| Schema/logic khác | Không đổi giữa các candidate |

Count kỳ vọng:

| latency_band | Rows |
|---|---:|
| normal | 9.000.000 |
| slow | 2.400.000 |
| unknown | 480.000 |
| invalid | 120.000 |
| Tổng | 12.000.000 |

Không lọc unknown/invalid để làm UDF nhanh. Chúng là dữ liệu chất lượng cần giữ trong output của bài.

Tập request_id và cặp latency_ms/latency_band của từng request phải giống nhau giữa candidate. Count theo band chỉ là một lớp đối chiếu.

### 8.2. Bốn candidate độc lập

- **S**: Scalar Python UDF, useArrow=False.
- **A**: Cùng scalar function và returnType, useArrow=True.
- **P**: Series-to-Series Pandas UDF dùng masks.
- **N**: Biểu thức Spark when theo cùng quy tắc.

Mỗi candidate nhận latency_ms, không nhận raw payload/struct rộng. Cùng predicate ngày được áp trước node phân loại trong plan đã quan sát.

Không đổi batch size/tài nguyên/codec riêng cho một candidate mà không báo. Các dependency/version cần cho A/P đã được xác nhận ở cả driver/workers trong fixture.

Cấu hình thực nghiệm giả lập:

```text
Spark runtime       3.5.7 classic, cùng distribution/connector
Python/Pandas/Arrow  giữ cùng version phù hợp ở mọi worker
Available slots     32 trong khoảng đo
Input/cache         cùng snapshot; không materialize Spark cache
Output              staging riêng từng run; cùng sink/options
AQE/config khác     giữ nguyên
Failed/speculative  không có
Wall boundary       bắt đầu write → write/commit thành công
```

Không gọi count làm benchmark phân loại. Nếu output UDF không được consumer cần, optimizer có thể bỏ computation đó ở một action count. Write giữ cột latency_band buộc output được tính trong phạm vi fixture.

### 8.3. Physical evidence

Sơ đồ rút gọn:

```text
S:
Write
└─ Project [output và kết quả band]
   └─ BatchEvalPython [band_scalar(latency_ms)]
      └─ Scan/Filter ngày đích

A:
Write
└─ Project [output và kết quả band]
   └─ ArrowEvalPython [band_arrow_scalar(latency_ms)]
      └─ Scan/Filter ngày đích

P:
Write
└─ Project [output và kết quả band]
   └─ ArrowEvalPython [band_pandas(latency_ms)]
      └─ Scan/Filter ngày đích

N:
Write
└─ Project [CASE WHEN ...]
   └─ Scan/Filter ngày đích
```

Tên/wrapper/eval type có thể khác giữa version. Cùng ArrowEvalPython không chứng minh A và P cùng cách gọi logic: A vẫn scalar, P nhận Series batch.

N không có Python evaluation node cho biểu thức phân loại này. Driver của toàn application vẫn là Python, và các phần khác nếu có có thể tiếp tục dùng Python; phạm vi kết luận là đoạn phân loại.

### 8.4. Runtime của cặp run đại diện

Các số dưới đây là telemetry giả lập, làm tròn. `MiB = 1.048.576 bytes`.

| Metric cùng scope | S | A | P | N |
|---|---:|---:|---:|---:|
| Source input của ngày đích | 3.072 MiB | 3.072 MiB | 3.072 MiB | 3.072 MiB |
| Rows qua phần phân loại | 12.000.000 | 12.000.000 | 12.000.000 | 12.000.000 |
| Data sent to Python workers | 384 MiB | 128 MiB | 128 MiB | Không có node Python |
| Data returned from Python workers | 144 MiB | 96 MiB | 96 MiB | Không có node Python |
| Max Python worker RSS quan sát | 90 MiB | 156 MiB | 224 MiB | Không áp dụng cho đoạn này |
| Output rows | 12.000.000 | 12.000.000 | 12.000.000 | 12.000.000 |
| Wall write/commit | 360 giây | 252 giây | 216 giây | 144 giây |

Metric sent/returned là serialized bytes qua ranh giới Python theo operator; không phải toàn bộ network traffic của cluster và không phải process memory. [SQL Python metrics](https://spark.apache.org/docs/3.5.7/web-ui.html#sql-metrics).

RSS là quan sát process từ hệ đo lab, khác Spark peak execution memory. Không cộng max RSS của mọi worker ở các thời điểm khác nhau thành peak đồng thời chính xác của toàn cluster.

Bytes sent của Arrow thấp hơn trong fixture không chứng minh mọi schema đều thấp hơn cùng tỷ lệ. Encoding/giá trị/output type có thể làm kết quả khác.

Cùng 128/96 MiB ở A/P nhưng wall khác nhau cho thấy bytes không giải thích hết thời gian. P còn khác cách thực hiện logic/batch/object; cần đo sâu hơn nếu muốn phân rã chính xác.

### 8.5. Ba cặp chạy và phép tính

| Lượt thực nghiệm | S | A | P | N |
|---|---:|---:|---:|---:|
| 1 | 354 giây | 246 giây | 210 giây | 138 giây |
| 2 | 360 giây | 252 giây | 216 giây | 144 giây |
| 3 | 366 giây | 258 giây | 222 giây | 150 giây |
| Median | 360 giây | 252 giây | 216 giây | 144 giây |

So median với S:

```text
A giảm wall = (360 - 252) / 360 = 30%
P giảm wall = (360 - 216) / 360 = 40%
N giảm wall = (360 - 144) / 360 = 60%
N speedup   = 360 / 144 = 2,5 lần
```

Đây là kết quả của fixture này. Không biến nó thành tỷ lệ quảng cáo chung cho Arrow/Pandas/native.

Ba run cũng chưa đủ để kết luận p95/p99 production. Không suy bill giảm 60% từ wall nếu chưa biết usage, allocation và mô hình giá.

### 8.6. Không quy toàn bộ chênh lệch cho serialization

Sang N, pipeline bỏ cả ranh giới Python, Python function/object overhead và thay cách engine nhìn biểu thức. Chênh lệch 216 giây giữa S/N không phải phép đo riêng thời gian serialization.

Sang A, vẫn có chuyển đổi/object/logic scalar và mức memory khác. Muốn đo chi tiết cần profiling/instrumentation đúng phiên bản, task distribution và các thử nghiệm kiểm soát bổ sung.

Kết luận đúng cho fixture:

> Với cùng input/output và điều kiện đã ghi, N giữ ngữ nghĩa, loại Python evaluation node của đoạn phân loại và giảm median wall từ 360 xuống 144 giây. Arrow/Pandas cũng cải thiện trong bộ số đo này nhưng tiếp tục có ranh giới Python và footprint cần theo dõi.

Không kết luận Python UDF luôn không phù hợp. Một thư viện chuyên biệt chưa có biểu thức engine tương đương có thể cần Python; khi đó tối ưu argument/batch/algorithm/init và resource là công việc đúng.


## 9. Lab tự chạy: cùng output qua bốn cách thực hiện

### 9.1. Input và kết quả đầy đủ

Lab có 13 request. Chỉ ngày `2026-07-09` được chọn.

| request_id | latency_ms | event_date | band kỳ vọng nếu thuộc ngày đích |
|---:|---:|---|---|
| 1 | null | 2026-07-09 | unknown |
| 2 | -1 | 2026-07-09 | invalid |
| 3 | 0 | 2026-07-09 | normal |
| 4 | 499 | 2026-07-09 | normal |
| 5 | 500 | 2026-07-09 | slow |
| 6 | 501 | 2026-07-09 | slow |
| 7 | 2.000 | 2026-07-09 | slow |
| 8 | 12 | 2026-07-09 | normal |
| 9 | -20 | 2026-07-09 | invalid |
| 10 | 100 | 2026-07-09 | normal |
| 11 | 498 | 2026-07-09 | normal |
| 12 | null | 2026-07-09 | unknown |
| 13 | 5.000 | 2026-07-08 | Không thuộc input phân loại |

Bộ input nhỏ này độc lập với fixture 12 triệu request. Request_id duy nhất; latency_ms khai báo LongType nullable. Không có floating-point NaN/Infinity trong input.

### 9.2. Điều kiện môi trường

Dùng PySpark classic 3.5.7 hoặc môi trường đã xác nhận hỗ trợ các API/options tương ứng, Java/Python/Pandas/PyArrow tương thích ở worker.

Code không cài package, không đọc nguồn thật và không ghi file. `local[2]` dành cho process lab riêng. Các phép collect bị giới hạn bởi input hữu hạn 12 output rows, không phải mẫu collect toàn bảng vận hành.

### 9.3. Code hoàn chỉnh

```python
from datetime import date

import pandas as pd
import pyarrow as pa

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.functions import pandas_udf
from pyspark.sql.types import (
    StructType, StructField, LongType, DateType, StringType,
)

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("lesson-python-jvm-boundary")
    .config("spark.sql.shuffle.partitions", "4")
    .config("spark.sql.execution.arrow.maxRecordsPerBatch", "4")
    .getOrCreate()
)

print("Spark:", spark.version)
print("Pandas:", pd.__version__)
print("PyArrow:", pa.__version__)

schema = StructType([
    StructField("request_id", LongType(), False),
    StructField("latency_ms", LongType(), True),
    StructField("event_date", DateType(), False),
])

target_day = date(2026, 7, 9)
previous_day = date(2026, 7, 8)

rows = [
    (1, None, target_day),
    (2, -1, target_day),
    (3, 0, target_day),
    (4, 499, target_day),
    (5, 500, target_day),
    (6, 501, target_day),
    (7, 2000, target_day),
    (8, 12, target_day),
    (9, -20, target_day),
    (10, 100, target_day),
    (11, 498, target_day),
    (12, None, target_day),
    (13, 5000, previous_day),
]

source = spark.createDataFrame(rows, schema)
selected = (
    source
    .where(F.col("event_date") == F.lit(target_day))
    .select("request_id", "event_date", "latency_ms")
)


def latency_band_python(value):
    if value is None:
        return "unknown"
    if value < 0:
        return "invalid"
    if value >= 500:
        return "slow"
    return "normal"


band_scalar = F.udf(
    latency_band_python,
    returnType=StringType(),
    useArrow=False,
)
band_arrow_scalar = F.udf(
    latency_band_python,
    returnType=StringType(),
    useArrow=True,
)


@pandas_udf("string")
def band_pandas(values: pd.Series) -> pd.Series:
    out = pd.Series("normal", index=values.index, dtype="object")
    out.loc[values.isna()] = "unknown"
    out.loc[values.lt(0).fillna(False)] = "invalid"
    out.loc[values.ge(500).fillna(False)] = "slow"
    return out


def band_native(column):
    return (
        F.when(column.isNull(), F.lit("unknown"))
         .when(column < 0, F.lit("invalid"))
         .when(column >= 500, F.lit("slow"))
         .otherwise(F.lit("normal"))
    )


cases = [
    (
        "scalar",
        selected.withColumn(
            "latency_band", band_scalar(F.col("latency_ms"))
        ),
    ),
    (
        "arrow_scalar",
        selected.withColumn(
            "latency_band", band_arrow_scalar(F.col("latency_ms"))
        ),
    ),
    (
        "pandas",
        selected.withColumn(
            "latency_band", band_pandas(F.col("latency_ms"))
        ),
    ),
    (
        "native",
        selected.withColumn(
            "latency_band", band_native(F.col("latency_ms"))
        ),
    ),
]

expected = [
    (1, None, "unknown"),
    (2, -1, "invalid"),
    (3, 0, "normal"),
    (4, 499, "normal"),
    (5, 500, "slow"),
    (6, 501, "slow"),
    (7, 2000, "slow"),
    (8, 12, "normal"),
    (9, -20, "invalid"),
    (10, 100, "normal"),
    (11, 498, "normal"),
    (12, None, "unknown"),
]

expected_counts = {
    "normal": 5,
    "slow": 3,
    "unknown": 2,
    "invalid": 2,
}

for name, frame in cases:
    print("\nCASE:", name)
    frame.explain(mode="formatted")

    # Collect cần cả cột band, nên computation này phải cung cấp kết quả.
    # Chỉ 12 rows hữu hạn được đưa về driver trong lab.
    actual = sorted(
        (r["request_id"], r["latency_ms"], r["latency_band"])
        for r in frame.select(
            "request_id", "latency_ms", "latency_band"
        ).collect()
    )
    assert actual == expected

    # Summary local của kết quả đã thu để tránh thêm một action
    # chỉ phục vụ đối chiếu 12 rows nhỏ.
    counts = {}
    for _, _, band in actual:
        counts[band] = counts.get(band, 0) + 1
    assert counts == expected_counts

    print(actual)
    print(counts)
```

Batch limit bốn rows ở đây chỉ giúp thể hiện lab có thể dùng nhiều batch; không phải khuyến nghị production. Nó cũng không bảo đảm mỗi partition có đúng bốn rows hoặc cả dataset có đúng ba batch: các batch được tạo trong phạm vi partition và execution path.

Nếu environment thiếu dependency hoặc không hỗ trợ useArrow, ghi đúng lỗi và version. Không âm thầm bỏ candidate rồi báo đã so đủ bốn. Bài cung cấp code/kỳ vọng, chưa chạy code trên installation cụ thể.

### 9.4. Quan sát plan và output

Tìm các node Python evaluation ở S/A/P và biểu thức CASE WHEN ở N. Xác nhận UDF nhận latency_ms thay vì struct toàn row.

Không yêu cầu ID của node/codegen/stage giống một bản mẫu. Dùng UI execution tương ứng nếu cần final plan/runtime; explain trước action có thể còn là initial/adaptive plan.

Output phải giữ request 1–12 và loại request 13 theo ngày. Nhóm normal gồm 3,4,8,10,11; slow gồm 5,6,7; unknown gồm 1,12; invalid gồm 2,9.

Việc chuyển strategy không được biến request đúng 500 thành normal hoặc bỏ hai unknown. Cùng tổng count 12 nhưng phân band sai vẫn là lỗi.

### 9.5. Lab này chưa phải benchmark

12 rows quá nhỏ; startup/import/scheduling có thể chi phối. Thứ tự loop cũng có thể tạo khác biệt do warm state. Không kết luận từ thời gian local rằng một loại API nhanh hơn bao nhiêu trên 12 triệu rows.

Để benchmark lớn, dùng snapshot đại diện, write đầy đủ cột output, cùng tài nguyên/sink/config và ghi cả warm/cold worker state. Không tạo payload ngẫu nhiên khác cho từng candidate rồi gọi đó là cùng input.

## 10. Đọc metric và profiling mà không gán sai nguyên nhân

### 10.1. Bắt đầu từ cùng một SQL execution

Một application có thể có nhiều action. Gắn bằng chứng với:

```text
application/attempt
→ action và SQL execution
→ initial/final plan
→ Python operator và metrics
→ associated jobs/stage attempts/tasks
→ executor/Python worker process
```

Không lấy bytes Python của một count hoặc show rồi so với wall của write. Không cộng một node được reuse nhiều lần như thể dữ liệu đã được gửi lại khi không có bằng chứng.

### 10.2. Metric sent/returned nói được gì?

Chúng cho biết lượng serialized data đi qua Python operator theo hệ đo. Chúng hữu ích để:

- Xác nhận relation/input argument có rộng hơn dự kiến không.
- So hai candidate cùng scope.
- Phát hiện output nở lớn.
- Kết hợp rows để xem byte density.
- Khoanh vùng khi Python boundary còn tồn tại.

Chúng không trực tiếp cho:

- Thời gian CPU của serialize.
- Tổng RAM/Python object size.
- Tổng network traffic của cluster.
- Băng thông ổn định của socket.
- Thời gian hàm Python thuần.
- Số business rows bị mất khi bytes giảm.

Nếu runtime không công bố metric cần thiết, ghi unknown/not observed. Không thay bằng 0.

### 10.3. Task deserialization không phải toàn bộ Python data conversion

Một cột task deserialization thường liên quan việc chuẩn bị task/closure. Nó không tự đo đầy đủ mọi batch row chuyển JVM → Python → JVM trong thời gian task chạy.

Tương tự, result serialization của task không nhất thiết là metric trả output từng row của UDF về JVM.

Đọc định nghĩa metric của phiên bản/công cụ. Đừng chọn cột có chữ serialization rồi quy toàn bộ bottleneck Python vào nó.

### 10.4. Thời gian có grain khác nhau

Nếu tổng Python CPU của nhiều worker là 1.800 giây-process trong wall 120 giây, không tự mâu thuẫn: nhiều worker chạy song song.

Nếu một Python operator time bao gồm waiting/conversion, không gọi đó là riêng CPU function. Nếu GC/fetch wait nằm trong executor run time, không cộng chúng thêm lần nữa để dựng wall.

Các bước phù hợp:

1. Xem timeline và phân bố task.
2. So rows/bytes và resource theo cùng stage/attempt.
3. Xác định CPU-bound, wait hoặc startup qua bằng chứng.
4. Dùng profiler phù hợp API/runtime khi cần tách function hot spots.
5. Giữ scope của số đo trong kết luận.

Không bật đồng thời mọi loại profiling trên production theo thói quen. Profiling có overhead và hỗ trợ khác nhau giữa UDF/API/version; chọn môi trường/coverage đủ trả lời giả thuyết.

### 10.5. Python memory và native library threads

Pandas/PyArrow/model có thể giữ native buffers. Python RSS tăng không luôn thể hiện trong Python heap profiler; JVM heap khỏe cũng không bảo đảm container đủ memory.

Một executor có nhiều task có thể có nhiều workers hoạt động. Nếu mỗi worker dùng thêm 300 MiB, tổng footprint còn phụ thuộc số worker đồng thời và các process khác.

Một thư viện số có multithreading riêng có thể làm nhiều task cạnh tranh CPU. Không dùng chỉ “CPU thấp ở JVM” để kết luận executor đang rảnh.

Ghi process-level resource và thread/concurrency của library khi nó có ý nghĩa. Worker reuse còn có thể giữ model/library state giữa task; lifecycle đó cần được tính.

### 10.6. Skew không biến mất nhờ Arrow

Task có nhiều rows hoặc row payload lớn vẫn có thể kéo dài. Batch giúp cách chuyển/xử lý, không tự chia một hot group hay cân bằng input.

Nếu grouped Pandas gặp một key hàng triệu rows, giảm maxRecordsPerBatch có thể không chia group. Nếu scalar UDF có một input cực lớn, record limit cũng không bảo đảm từng record vừa memory.

Kiểm tra distribution theo task/group và kích thước giá trị lớn nhất. Không chỉ thay serializer trước khi biết nguồn tail.

## 11. Thiết kế thử nghiệm tối ưu có thể kiểm chứng

### 11.1. Viết hợp đồng trước rewrite

Ghi:

```text
Business key và grain:
Input snapshot/schema/đơn vị:
Null/NaN/empty policy:
Biên số và rounding:
Timestamp/timezone nếu có:
Malformed input và error policy:
Cardinality/order contract của API:
Output schema và consumer:
```

Với bài phân loại, business key là request_id, threshold 500 inclusive, null/âm giữ lại, output một row trên mỗi request. Đây là phần không được đổi khi so API.

Nếu domain có Long/Decimal cực lớn, timestamp sát timezone transition hoặc Unicode, bổ sung input hữu hạn đúng những tình huống đó. Không kiểm tra chỉ trên vài giá trị đẹp rồi kết luận tương đương toàn domain.

### 11.2. Chọn giả thuyết hẹp

Các giả thuyết khác nhau cần evidence khác nhau:

| Giả thuyết | Evidence mong đợi |
|---|---|
| UDF đơn giản bị chi phí boundary chi phối | Native candidate bỏ Python node, cùng output và cải thiện runtime |
| Argument struct quá rộng | Plan/metrics cho bytes gửi giảm sau projection đúng |
| Scalar Python call overhead còn lớn | Arrow scalar vẫn chậm hơn batch logic phù hợp, với profiler nếu cần quy nguyên nhân |
| Startup/import nặng | Timeline/cold-vs-warm worker và init scope |
| Batch lớn gây memory pressure | Process memory/tail/failure theo batch settings có kiểm soát |
| Group quá lớn | Group cardinality/bytes và task failure của grouped API |

Không dùng một kết quả wall duy nhất để xác nhận mọi giả thuyết cùng lúc.

### 11.3. Benchmark phải tiêu thụ kết quả UDF

Một lỗi phổ biến:

```python
with_band = source.withColumn("band", band_scalar("latency_ms"))
with_band.count()
```

Count chỉ cần số row; optimizer có thể loại biểu thức band nếu nó không ảnh hưởng count. Sau đó người đo tưởng UDF cực nhanh dù chưa buộc tính output đó.

Chọn action thực tế cần output:

- Write giữ band và các cột bắt buộc.
- Aggregate/group theo band nếu mục tiêu là aggregate đó.
- Collect chỉ khi output bị giới hạn nhỏ và đúng mục tiêu lab.

Nếu mục tiêu vận hành là write chi tiết, groupBy band cũng là action/plan khác. Nó có ích để correctness nhưng không tự thay benchmark write.

### 11.4. Giữ điều kiện so sánh và runtime thật

Lưu revision, snapshot/cutoff, Spark/Python/Pandas/PyArrow, dependency/model revision, configs, tài nguyên sẵn có, số partition và sink/options.

Warm JVM, cache nguồn, worker reuse, import/model init và concurrent workloads có thể làm thời gian đổi. Định nghĩa cold/warm scope và lưu thứ tự thực nghiệm.

Không warm candidate bằng một action đắt rồi bỏ warmup khỏi tổng nếu baseline phải trả chi phí đó trong mục tiêu so sánh. Nếu chỉ đo steady state, nói rõ và đo startup riêng.

Tính đúng được kiểm tra riêng theo key/values; thời gian kiểm tra phải được tính nhất quán hoặc tách rõ khỏi ranh giới benchmark.

### 11.5. Một thay đổi, đủ evidence, rồi mới mở rộng

Bắt đầu bằng thay biểu thức phân loại, giữ mọi thứ khác. Nếu tiếp tục project/filter/batch tuning, tạo candidate mới và mô tả scope.

Nếu đổi đồng thời batch size, executor count và UDF implementation, có thể đánh giá phương án tổng thể nhưng không quy phần trăm cho riêng Arrow.

Khi các check phù hợp đã pass, không cần tạo một dãy microbenchmark vô hạn. Chuyển sang điều kiện vận hành còn chưa rõ: dữ liệu lớn, null/type edge, concurrency và reliability theo yêu cầu thực.

## 12. Chọn cách xử lý theo công việc thực

| Công việc | Hướng xem xét |
|---|---|
| So sánh số, case/when, cast, string/date/JSON có primitive phù hợp | Thử built-in trước, kiểm tra ngữ nghĩa |
| Thư viện Python scalar cần thiết, logic không quá đắt | Đánh giá scalar UDF/Arrow và thu hẹp arguments |
| Phép toán batch/vectorized của Pandas/NumPy phù hợp | Pandas UDF với schema/length/memory được kiểm soát |
| Model cần init rồi xử lý nhiều batch | Iterator API phù hợp, đo init/concurrency/footprint |
| Toàn group cần thuật toán Python riêng | Grouped API, xác minh group max/skew/shuffle |
| Cần tạo/lọc số row linh hoạt theo batch | mapInPandas hoặc API phù hợp, kiểm tra cardinality |
| Lookup dữ liệu quan hệ | Xem join/table thay vì dictionary UDF tùy ý |
| Side effect vào hệ ngoài | Thiết kế write/idempotency phù hợp, không dựa UDF exactly-once |

Không có primitive built-in phù hợp không có nghĩa phải collect toàn bộ về driver. Spark có các API Python phân tán, nhưng chọn đúng contract và đo cost.

Một UDF cần thư viện chuyên biệt có thể đáng giữ. Tối ưu tốt là làm rõ nơi nó có giá trị và giảm công việc/boundary không cần thiết quanh nó.

## 13. Bài tập tự làm

Bài 1–5 và 8 dùng fixture/lý thuyết; bài 6 dùng lab; bài 7 có dữ kiện riêng. Các biến thể độc lập.

### Bài 1 — Phân biệt đường thực thi

Đánh giá các phát biểu:

1. Viết F.when bằng Python nghĩa mỗi row gọi Python worker.
2. Python UDF tạo ranh giới trao đổi dữ liệu ở executor, khác driver dựng plan.
3. Không có Exchange nên không có chi phí chuyển JVM/Python.
4. useArrow=True biến hàm scalar thành một Pandas vectorized function.
5. ArrowEvalPython trong plan đủ để kết luận hai candidate có cùng logic execution.

Nêu cách sửa các phát biểu chưa đúng.

### Bài 2 — Tính cải thiện của fixture

Từ median S=360, A=252, P=216, N=144 giây:

1. Tính phần trăm giảm wall của A/P/N so S.
2. Tính speedup của N.
3. Tổng sent+returned của S và A là bao nhiêu MiB?
4. Có được gọi chênh lệch 216 giây S/N là riêng thời gian serialization không?

### Bài 3 — Batch và memory model

Một scalar batch workload có 120 partition, mỗi partition đúng 100.000 rows. Bỏ qua mọi overhead/giới hạn khác và giả sử batches được chia đầy theo record cap:

1. Với cap 10.000, tổng batch là bao nhiêu?
2. Với cap 5.000, tổng batch là bao nhiêu?
3. Một mô hình dự trù có 1 KiB input/row, cap 10.000, hệ số tổng input/output/copies là ba và tám worker đồng thời. Tính dự trù MiB.
4. Vì sao con số đó không là peak memory bảo đảm, và không áp nguyên cho một group 500.000 rows của applyInPandas?

### Bài 4 — Chọn thay đổi đầu tiên

Một UDF chỉ phân loại latency_ms nhưng nhận struct chứa cả header/body JSON. Plan xác nhận struct được gửi sang Python.

Nêu hai candidate hợp lý và bằng chứng cần so. Nếu chỉ bật Kryo cho application, có đủ để nói đã sửa Python serialization không?

### Bài 5 — Benchmark và metric

Một người gọi withColumn(UDF).count(), thấy 5 giây, rồi so với write chi tiết 80 giây của native candidate.

Nêu hai vấn đề trong phép so sánh. Task deserialization có phải toàn thời gian chuyển từng batch UDF không? Sent bytes có phải memory footprint không?

### Bài 6 — Đối chiếu lab

1. Request nào bị filter ngày loại?
2. ID nào thuộc normal/slow/unknown/invalid?
3. Nếu thay >=500 bằng >500, row nào đổi nhóm?
4. Nếu bỏ null trước UDF, output còn bao nhiêu rows và đã giữ hợp đồng chưa?
5. Cùng 12 output rows có đủ correctness không?

### Bài 7 — Grouped Pandas và skew

Một groupBy(key).applyInPandas có median group 100 rows nhưng max group 2.000.000 rows. Người viết giảm maxRecordsPerBatch từ 10.000 xuống 1.000 và kết luận group lớn chắc được chia thành 2.000 lần gọi độc lập.

Nhận xét kết luận trong phạm vi Spark 3.5.7. Nêu hai bằng chứng cần lấy và một hướng khác cần cân nhắc nếu phép tính có built-in aggregate tương đương.

### Bài 8 — Ngữ nghĩa, retry và kết luận

Một UDF gọi dịch vụ ngoài để lấy nhãn, tăng counter trong worker và được bọc bởi when(x is not null). Người viết nói mỗi request chắc gọi dịch vụ đúng một lần, còn row null chắc không gọi.

Nêu hai bảo đảm đang bị suy ra sai. Nếu cần kết quả ổn định/idempotent, cần thiết kế điều gì? Cuối cùng, ba run fixture có chứng minh p95 production hay bill giảm 60% không?

## 14. Hướng dẫn tự đối chiếu

### Bài 1

1. Sai: F.when dựng biểu thức engine, không mặc định là Python callback theo row.
2. Đúng theo mô hình classic của bài.
3. Sai: process boundary và conversion vẫn có chi phí dù không shuffle.
4. Sai: Arrow scalar tối ưu đường trao đổi nhưng logic vẫn row-wise.
5. Sai: ArrowEvalPython có thể phục vụ các eval types khác nhau; cần đọc API, function và plan details.

Phân biệt code driver, scalar callback, batch function và exchange của engine.

### Bài 2

```text
A: (360 - 252) / 360 = 30%
P: (360 - 216) / 360 = 40%
N: (360 - 144) / 360 = 60%
N speedup = 360 / 144 = 2,5 lần

S serialized boundary bytes = 384 + 144 = 528 MiB
A serialized boundary bytes = 128 + 96  = 224 MiB
```

Bytes hai chiều được cộng ở đúng scope đó; không gọi tổng thành network traffic toàn cluster.

216 giây chênh S/N còn gồm thay đổi Python calls/object/conversion và khả năng tối ưu engine, không đo riêng serialization. Cần instrumentation/thử nghiệm khác nếu muốn phân rã.

### Bài 3

```text
Cap 10.000: 120 × ceil(100.000 / 10.000) = 1.200 batch
Cap 5.000:  120 × ceil(100.000 / 5.000)  = 2.400 batch

Input một batch = 10.000 KiB = 9,765625 MiB
Nhân hệ số 3   = 29,296875 MiB/worker
Tám worker     = 234,375 MiB
```

Đây là mô hình với hệ số giả định. Row width biến động, output/copies/library state/process khác có thể làm footprint đổi. Nó không tính đủ mọi peak của JVM/Python/container.

Grouped applyInPandas đưa whole group vào memory theo contract của phiên bản; maxRecordsPerBatch không tự chia group thành các hàm độc lập. Cần xử lý group size/algorithm/skew theo đúng yêu cầu.

### Bài 4

Candidate thứ nhất: thay phân loại bằng built-in tương đương, kiểm tra output theo key và Python node biến mất.

Candidate thứ hai nếu cần giữ Python: chỉ truyền latency_ms thay struct rộng; giữ cùng function/schema và kiểm tra plan/serialized bytes/runtime/memory.

Kryo không tự chuyển protocol Python UDF, bỏ callback hay rewrite expression. Không đủ evidence để nói đã sửa đúng ranh giới.

### Bài 5

Count có thể bỏ computation UDF không được tiêu thụ; write native phải tính/encode/commit output. Hai action và công việc khác nhau, nên thời gian không so trực tiếp.

Task deserialization không là tổng data conversion của UDF batches. Sent bytes là serialized data qua node, không là Python/JVM peak memory hoặc CPU time.

Benchmark cần action cùng tiêu thụ band, cùng input/schema/sink/config/tài nguyên và cùng ranh giới đo.

### Bài 6

Request 13 bị loại do ngày 2026-07-08.

- Normal: 3,4,8,10,11.
- Slow: 5,6,7.
- Unknown: 1,12.
- Invalid: 2,9.

Dùng >500 làm request 5 (đúng 500) chuyển từ slow sang normal.

Bỏ null làm output còn 10 rows, mất hai unknown và vi phạm hợp đồng giữ mọi request ngày đích.

12 rows chưa đủ chứng minh nhãn/giá trị đúng. Đối chiếu theo request_id, latency_ms và band, gồm các biên.

### Bài 7

Kết luận chia group bằng batch cap không đúng với applyInPandas ở Spark 3.5.7. Group lớn vẫn có thể cần đưa toàn bộ vào memory.

Lấy max group rows/bytes và phân bố key; xem task/worker memory, failure/log/timeline của group lớn. Median 100 không giới hạn max.

Nếu phép tính có native aggregate tương đương, thử nó để engine dùng cơ chế aggregate phù hợp thay whole-group Pandas. Nếu thuật toán thật sự cần whole group, đánh giá cách chia/thiết kế lại chỉ khi bảo toàn ngữ nghĩa.

### Bài 8

Không có bảo đảm mỗi request gọi dịch vụ đúng một lần do task retry/recompute/optimization và vòng đời workers. Counter local không là nhật ký exactly-once phân tán.

When bên ngoài không là bảo đảm short-circuit của Python UDF; guards cần nằm trong hàm nếu input đặc biệt có thể làm lỗi.

Kết quả ổn định cần chốt nguồn/phiên bản dịch vụ hoặc dữ liệu lookup theo contract, kiểm soát side effects/idempotency và cơ chế retry phù hợp. Không dùng cache/UDF counter thay thiết kế đó.

Ba run fixture không chứng minh p95 production hay bill giảm 60%. Wall và usage/pricing/tail là các bằng chứng khác nhau.

## 15. Lưu kết luận theo đúng ranh giới chi phí

Một hồ sơ ngắn cho thay đổi UDF có thể gồm:

```text
Mục đích và grain output:
Input snapshot/schema/đơn vị:
Null/biên/precision/timezone contract:
API cũ và candidate:
Spark/Python/Pandas/PyArrow/library versions:
Các argument thật sự gửi vào Python:
Số Python evaluation nodes và eval type:
Rows, sent/returned bytes, định nghĩa metric:
Batch/partition/concurrency và worker state:
Driver/JVM/Python/native memory coverage:
Action/sink và ranh giới wall:
Correctness theo business key:
Kết quả đo và cơ chế được evidence hỗ trợ:
Điều chưa phân rã/chưa chứng minh:
Điều kiện cần đo lại khi dữ liệu/library tăng:
```

Trong fixture phân loại độ trễ, native expression phù hợp vì quy tắc đơn giản đã có primitive Spark tương đương. Với công việc Python chuyên biệt, cùng cách đọc plan/metric và kiểm tra contract giúp chọn batch, argument và resource phù hợp mà không nhầm serialization với toàn bộ thời gian xử lý.
