# Phân biệt transformation, action và cơ chế đánh giá trì hoãn

## 1. Một biến DataFrame chưa phải kết quả đã được tính xong

Xét đoạn chương trình:

```python
delivered = parcels.filter("status = 'delivered'")
summary = delivered.groupBy("region").sum("fee_vnd")
```

Hai dòng này mô tả một phép xử lý: chọn các kiện đã giao, rồi cộng phí theo vùng. Chúng không chứng minh toàn bộ dữ liệu đã được đọc và tổng phí đã được tính xong.

Trong Spark, cần phân biệt:

- **Transformation:** tạo một biểu diễn dữ liệu mới từ biểu diễn hiện có.
- **Action:** yêu cầu một kết quả cụ thể hoặc yêu cầu thực hiện công việc như ghi dữ liệu.
- **Lazy evaluation:** trì hoãn việc tính kết quả dữ liệu của các transformation cho tới khi có nhu cầu thực thi.

Cách phân biệt này giúp giải thích vì sao đoạn code dựng DataFrame chạy rất nhanh nhưng show/count/write lại lâu; vì sao lỗi xuất hiện ở dòng ghi dù nguyên nhân nằm trong phép biến đổi trước đó; và vì sao thêm các lệnh đếm để debug có thể làm pipeline chậm hơn.

Trong Data Engineering, hiểu điều này giúp xây luồng biến đổi, đo hiệu năng, kiểm tra chất lượng và vận hành kho dữ liệu/lakehouse đúng cách. Bài tập trung vào **batch DataFrame/RDD**, với ví dụ PySpark tự chứa; không giả định đã có dữ liệu hay kiến thức tình huống từ bài khác.

## 2. Transformation: mô tả dữ liệu sẽ được biến đổi ra sao

### 2.1. Kết quả thường vẫn là dữ liệu phân tán

Một transformation tạo ra RDD/DataFrame mới hoặc một bước để xây biểu diễn đó. Ví dụ:

```python
small = parcels.select("parcel_id", "region", "fee_vnd")
delivered = parcels.filter("status = 'delivered'")
by_region = delivered.groupBy("region").agg(
    F.sum("fee_vnd").alias("total_fee_vnd")
)
```

small, delivered và by_region chưa phải danh sách Python đã chứa tất cả kết quả trên máy driver. Chúng là các đối tượng thể hiện dữ liệu phân tán và phép xử lý cần thực hiện.

DataFrame là một tập dữ liệu phân tán có cột được đặt tên; dùng API để thao tác nó không tương đương với thao tác ngay một danh sách cục bộ. [API DataFrame](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.html).

### 2.2. Ví dụ các transformation thường gặp

| API | Ý định xử lý | Giá trị trả về thường dùng |
|---|---|---|
| filter/where | Chọn các dòng thỏa điều kiện | DataFrame mới |
| select | Chọn/tạo các biểu thức cột | DataFrame mới |
| withColumn | Thêm hoặc thay biểu thức một cột | DataFrame mới |
| drop | Bỏ cột | DataFrame mới |
| join | Kết hợp dữ liệu theo điều kiện | DataFrame mới |
| distinct/dropDuplicates | Khử trùng theo ngữ nghĩa API | DataFrame mới |
| orderBy/sort | Yêu cầu sắp xếp | DataFrame mới |
| limit | Giới hạn số dòng kết quả | DataFrame mới |
| groupBy(...).agg(...) | Tổng hợp theo nhóm | DataFrame mới |
| RDD.map/filter/flatMap | Biến đổi phần tử của RDD | RDD mới |

groupBy riêng trả một đối tượng nhóm để tiếp tục gọi aggregate, chưa trả danh sách các nhóm đã materialize.

Tên “sum” hoặc “count” cũng chưa đủ phân loại. Cần xem **đối tượng nhận lệnh và giá trị trả về**:

```python
n = parcels.count()                 # Python int: action
counts = parcels.groupBy("region").count()  # DataFrame: transformation
```

Hai lệnh đều có tên count nhưng có vai trò khác nhau.

### 2.3. Transformation không sửa dữ liệu gốc tại chỗ

Ví dụ:

```python
base = parcels
delivered = base.filter(F.col("status") == "delivered")
```

base vẫn là biểu diễn ban đầu. delivered biểu diễn tập được lọc. Đó không phải một thao tác xóa các dòng khỏi base hoặc cập nhật source table.

Nếu gọi:

```python
base.filter(F.col("status") == "delivered")
result = base.count()
```

mà không dùng giá trị filter trả về, result vẫn đếm base theo biểu diễn của nó.

Gán lại biến như base = base.filter(...) chỉ đổi đối tượng biến Python đang tham chiếu. Nó không tự ghi thay đổi vào bảng nguồn.

### 2.4. Transformation nặng vẫn có thể khai báo rất nhanh

join, distinct, orderBy hay aggregate có thể cần shuffle, nhiều bộ nhớ hoặc nhiều I/O khi thực thi. Nhưng việc gọi API để dựng kế hoạch thường rẻ hơn nhiều so với xử lý dữ liệu thật.

Vì vậy, đo vài mili giây cho dòng groupBy không chứng minh phép tổng hợp rẻ. Nó có thể mới tạo nút kế hoạch chứ chưa thực hiện công việc phân tán cần thiết.

Cũng không suy mỗi transformation sẽ tương ứng một job, stage hay một tệp trung gian. Spark có thể kết hợp hoặc sắp xếp các phần kế hoạch phù hợp với ngữ nghĩa.

## 3. Action: yêu cầu một kết quả hoặc công việc thực sự

### 3.1. Action có nhiều loại đích đến

| Loại action | Ví dụ | Điều cần để ý |
|---|---|---|
| Trả một giá trị nhỏ | DataFrame.count; RDD.reduce | Có thể xử lý nhiều input nhưng trả kết quả nhỏ |
| Trả các dòng về driver | collect; take; head | Phải kiểm soát lượng dữ liệu đưa về |
| Hiển thị kết quả | show | Là yêu cầu lấy/hiển thị dữ liệu, có thể gây tính toán |
| Ghi ra storage/table | write.parquet; write.save; các thao tác ghi tương ứng | Có side effect ở đích và cơ chế commit |
| Thực thi hàm trên dữ liệu | foreach/foreachPartition theo API | Phải xét retry và side effect |

Action không nhất thiết trả dữ liệu lớn về driver. Một phép write có thể để task ghi dữ liệu phân tán ra storage và chỉ trả trạng thái điều phối.

Ngược lại, action trả một số nhỏ cũng không nhất thiết rẻ: để trả tổng số dòng hoặc tổng doanh thu, engine có thể phải xử lý phạm vi input lớn.

### 3.2. limit khác take hoặc show

```python
preview_plan = parcels.limit(5)  # DataFrame mới, chưa lấy 5 dòng về Python
preview_rows = parcels.take(5)  # Yêu cầu lấy tối đa 5 dòng về
parcels.show(5)                 # Yêu cầu hiển thị tối đa 5 dòng
```

limit mô tả giới hạn. take/show yêu cầu kết quả.

Không có orderBy thì “5 dòng đầu” không phải hợp đồng thứ tự nghiệp vụ ổn định. Nếu cần một preview có thứ tự rõ, phải đặt thứ tự phù hợp; và việc sắp xếp có thể làm công việc nặng hơn.

Giới hạn số dòng trả về không bảo đảm chỉ cần đọc cùng số dòng input. Với filter rất chọn lọc, aggregate hoặc sort, Spark có thể phải đọc/xử lý nhiều hơn.

### 3.3. Writer configuration khác thao tác ghi

```python
writer = summary.write.mode("errorifexists")
```

Dòng trên chuẩn bị writer và chế độ ghi. Chưa có đường dẫn/bảng đích và chưa yêu cầu ghi kết quả.

```python
writer.parquet(output_path)
```

Lời gọi parquet mới yêu cầu ghi dữ liệu theo API này. [Ngữ nghĩa DataFrameWriter.parquet](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameWriter.parquet.html).

Đừng nhìn thuộc tính .write rồi cho rằng bảng đã được tạo. Cũng không coi gọi mode/option là một lượt ghi riêng.

Ví dụ trong bài chỉ mô tả thao tác; output_path thật phải là đích được chọn rõ, có quyền và có chính sách chạy lại phù hợp.

### 3.4. collect thay đổi vị trí dữ liệu

collect yêu cầu toàn bộ dòng kết quả và đưa chúng thành dữ liệu cục bộ trong chương trình gọi. Nếu kết quả lớn, driver có thể hết bộ nhớ.

Đối chiếu hai ý định:

```python
all_rows = parcels.collect()  # Toàn bộ dữ liệu kiện hàng

small_summary = (
    parcels.groupBy("region")
    .agg(F.sum("fee_vnd").alias("total_fee_vnd"))
    .orderBy("region")
    .collect()
)
```

Trong fixture chỉ có ba vùng nên summary nhỏ. Trong hệ thống thật, phải kiểm tra số nhóm/kích thước kết quả thay vì suy “đã groupBy thì luôn nhỏ”.

Nếu mục tiêu là xuất một bảng lớn, thường nên dùng action ghi phân tán phù hợp với storage/connector thay vì collect rồi ghi cục bộ.

## 4. Lazy evaluation: giữ kế hoạch cho tới lúc cần kết quả

### 4.1. Luồng từ ý định tới thực thi

```text
Dữ liệu nguồn / biểu diễn đầu vào
           ↓
Các transformation dựng chuỗi phụ thuộc/kế hoạch
           ↓
Action yêu cầu một kết quả cụ thể
           ↓
Chuẩn bị, tối ưu và chọn cách thực thi phù hợp
           ↓
Các job/stage/task cần thiết
           ↓
Kết quả trả về hoặc dữ liệu được ghi ra đích
```

Với RDD, Spark ghi nhận các transformation và tính khi action cần kết quả; kết quả RDD chưa persist có thể được tính lại ở action sau. [Transformations, actions và tính trì hoãn của RDD](https://spark.apache.org/docs/latest/rdd-programming-guide.html).

Với DataFrame/SQL, cần thêm lớp kế hoạch quan hệ và tối ưu. Người viết mô tả điều cần tính; Spark lựa chọn cách thực hiện trong các giới hạn ngữ nghĩa và khả năng engine/nguồn.

### 4.2. Lazy không có nghĩa tuyệt đối không có I/O trước action

Khi tạo DataFrame từ file/table, Spark có thể cần:

- Tra catalog hoặc metadata.
- Liệt kê file/partition.
- Đọc/infer schema theo nguồn và tùy chọn.
- Kiểm tra một số thông tin hoặc liên lạc với hệ thống ngoài.

Vì thế “chưa có action thì tuyệt đối không có mạng, đọc đĩa hay job nào” là một cách hiểu quá mạnh.

Ý chính của lazy evaluation là **chưa tính toàn bộ kết quả dữ liệu của chuỗi transformation ngay lúc khai báo**. Nó không hứa mọi API chuẩn bị nguồn đều không làm việc.

Cung cấp schema rõ khi phù hợp giúp kiểm soát bước đọc và tránh phụ thuộc vào suy đoán kiểu, nhưng không loại bỏ mọi hoạt động metadata.

### 4.3. Action chỉ yêu cầu những gì cần cho kết quả đó

Nếu action chỉ cần đếm dòng, một biểu thức cột không ảnh hưởng số dòng có thể không cần được tính trong kế hoạch của action đó.

Tương tự, Spark có thể bỏ cột không dùng hoặc áp dụng tối ưu tại nguồn nếu connector hỗ trợ. Không được suy rằng một action đã chạm mọi giá trị/cột trong DataFrame.

Hệ quả vận hành: count thành công không chứng minh mọi phép tính cột sẽ thành công khi ghi hoặc collect các cột đó.

### 4.4. Một action không phải luôn đúng một Spark job

Số job/stage/task phụ thuộc kế hoạch, nguồn, shuffle, broadcast, adaptive execution và các bước phụ trợ.

Không đếm action trong code để khẳng định số job UI phải bằng đúng con số đó. Có thể dùng số action để nhận diện các điểm yêu cầu tính toán, rồi dùng UI/logs để quan sát công việc thật.

Ranh giới action là ranh giới về nhu cầu kết quả, không phải công thức cố định chuyển số dòng API thành số task.


## 5. Fixture tự chứa: tính phí giao hàng theo vùng

### 5.1. Dữ kiện và yêu cầu

Một đội dữ liệu cần tổng hợp phí của các kiện **đã giao trong ngày 09/12/2026**.

Quy ước của fixture:

- Mỗi dòng là một kiện hàng trong snapshot bất biến parcel-snapshot-901.
- parcel_id không trùng trong snapshot.
- ship_date là chuỗi ngày định dạng YYYY-MM-DD để ví dụ không phụ thuộc timezone.
- fee_vnd là số nguyên theo đơn vị đồng; không có giá trị NULL trong fixture gốc.
- Chỉ status=delivered và ship_date=2026-12-09 được đưa vào báo cáo.
- Các trạng thái cancelled/returned và ngày khác bị loại theo yêu cầu này.

Đây là dữ liệu học tập, không phải dữ liệu vận hành hoặc quy tắc tính phí chung cho ngành giao hàng.

| parcel_id | ship_date | region | fee_vnd | status |
|---:|---|---|---:|---|
| 1 | 2026-12-09 | north | 12000 | delivered |
| 2 | 2026-12-09 | north | 18000 | delivered |
| 3 | 2026-12-09 | south | 15000 | delivered |
| 4 | 2026-12-09 | south | 7000 | cancelled |
| 5 | 2026-12-09 | central | 9000 | delivered |
| 6 | 2026-12-09 | central | 11000 | delivered |
| 7 | 2026-12-09 | north | 5000 | returned |
| 8 | 2026-12-09 | south | 20000 | delivered |
| 9 | 2026-12-08 | north | 10000 | delivered |
| 10 | 2026-12-09 | central | 6000 | cancelled |

### 5.2. Tạo dữ liệu nhỏ với schema rõ

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (
    SparkSession.builder
    .appName("TransformationActionDemo")
    .getOrCreate()
)

rows = [
    (1, "2026-12-09", "north", 12000, "delivered"),
    (2, "2026-12-09", "north", 18000, "delivered"),
    (3, "2026-12-09", "south", 15000, "delivered"),
    (4, "2026-12-09", "south", 7000, "cancelled"),
    (5, "2026-12-09", "central", 9000, "delivered"),
    (6, "2026-12-09", "central", 11000, "delivered"),
    (7, "2026-12-09", "north", 5000, "returned"),
    (8, "2026-12-09", "south", 20000, "delivered"),
    (9, "2026-12-08", "north", 10000, "delivered"),
    (10, "2026-12-09", "central", 6000, "cancelled"),
]

schema = (
    "parcel_id long, ship_date string, region string, "
    "fee_vnd long, status string"
)

parcels = spark.createDataFrame(rows, schema=schema)
```

Danh sách rows đã được tạo cục bộ bởi Python vì chỉ có 10 dòng. Lazy evaluation không làm việc tạo danh sách Python đó trở nên phân tán hay trì hoãn.

Ví dụ cố ý dùng input nhỏ để người học tự kiểm tra kết quả. Không lấy cách tạo danh sách toàn bộ dữ liệu trên driver làm mẫu ingest cho một nguồn lớn.

### 5.3. Chỉ dựng chuỗi transformation

```python
eligible = (
    parcels
    .filter(
        (F.col("ship_date") == F.lit("2026-12-09"))
        & (F.col("status") == F.lit("delivered"))
    )
    .select("parcel_id", "region", "fee_vnd")
)

regional = (
    eligible
    .groupBy("region")
    .agg(
        F.count("*").alias("parcel_count"),
        F.sum("fee_vnd").alias("total_fee_vnd"),
    )
)
```

Tại đây:

- eligible biểu diễn sáu kiện phù hợp với yêu cầu.
- regional biểu diễn kết quả theo ba vùng.
- Chưa có lời gọi yêu cầu trả các dòng kết quả về Python.
- Chưa có thao tác ghi bảng đầu ra.

Câu “eligible có sáu kiện” là kết quả có thể suy từ dữ liệu fixture; không phải tuyên bố dòng gán eligible đã chạy một count ngầm.

### 5.4. Action thứ nhất yêu cầu số dòng

```python
eligible_count = eligible.count()
print(eligible_count)
```

Kết quả cần có là 6, ứng với parcel_id 1, 2, 3, 5, 6 và 8.

Action này yêu cầu số dòng của eligible. Nó không yêu cầu tính tổng phí theo vùng của regional, dù biến regional đã được dựng trước đó.

Một nhánh chưa được action sử dụng không tự trở thành công việc bắt buộc chỉ vì biến của nó đã tồn tại trong chương trình.

### 5.5. Action thứ hai yêu cầu bảng tổng hợp

```python
regional_rows = regional.orderBy("region").collect()

for row in regional_rows:
    print(
        row["region"],
        row["parcel_count"],
        row["total_fee_vnd"],
    )
```

Kết quả đối chiếu theo thứ tự region:

```text
central 2 20000
north 2 30000
south 2 35000
```

Tổng các nhóm là 6 kiện và 85000 đồng. Hai kiện cancelled, một kiện returned và kiện ngày 08/12 không được tính.

collect phù hợp với fixture ba dòng kết quả. [Hợp đồng collect](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.collect.html) cần được cân nhắc lại nếu số nhóm/kích thước kết quả production lớn.

### 5.6. Hai action không tự tạo cache chung

eligible_count là một Python int. Nó không chứa toàn bộ sáu dòng eligible để regional_rows dùng lại.

Nếu chưa có cache/persist hoặc cơ chế tái sử dụng phù hợp, action sau có thể thực hiện lại phần upstream mà nó cần. Việc gán cùng biến eligible chỉ tái sử dụng mô tả dữ liệu, không tự lưu các partition đã tính.

Điều này không bắt buộc số scan hay số job phải giống hệt hai lần: hai action có nhu cầu khác nhau, có thể được tối ưu khác nhau, và hệ thống có nhiều lớp cache/metadata khác. Muốn biết thực tế phải quan sát kế hoạch và metric.

### 5.7. Sơ đồ phụ thuộc và nhánh chưa dùng

```text
parcels
   │
   └─ filter ngày + trạng thái
          │
          └─ select cột
                 │
              eligible
               /     \
              /       \
       count action    groupBy + agg
            │                │
       Python int         regional
                             │
                        orderBy + collect
                             │
                        Python Rows
```

Nếu chương trình chỉ gọi eligible.count rồi kết thúc, nhánh aggregate chưa có yêu cầu kết quả sẽ không tự được thực thi toàn bộ.

Nếu tạo thêm:

```python
expensive_unused = eligible.orderBy("fee_vnd")
```

nhưng không dùng nó trong một action nào, việc sort của nhánh đó không tự trở thành bước bắt buộc cho count của eligible.

## 6. Lazy evaluation giúp tối ưu như thế nào?

### 6.1. Trì hoãn giúp engine thấy mục đích cuối

Nếu mỗi select/filter đều tạo một bảng trung gian đầy đủ ngay lập tức, pipeline có thể đọc/ghi nhiều dữ liệu không cần thiết.

Khi thấy chuỗi kế hoạch cùng nhu cầu action, engine có cơ hội:

- Loại cột không cần cho kết quả.
- Áp dụng điều kiện lọc ở vị trí hợp lệ.
- Kết hợp các toán tử hoặc tránh bước trung gian không cần.
- Chọn chiến lược thực thi theo schema/thống kê.
- Điều chỉnh một số phần kế hoạch từ thông tin runtime.

Khả năng thực tế phụ thuộc engine, connector, biểu thức và phiên bản. Không coi mọi phép filter đều được push xuống nguồn hoặc mọi join đều có chiến lược tối ưu như nhau. [Các cơ chế tối ưu DataFrame/SQL](https://spark.apache.org/docs/latest/sql-performance-tuning.html).

### 6.2. Hai mức kế hoạch cần phân biệt

| Mức | Mô tả | Ví dụ câu hỏi |
|---|---|---|
| Logical plan | Cần tính gì theo các phép toán quan hệ | Lọc kiện nào, nhóm theo gì, tính cột nào? |
| Physical plan | Dự định thực hiện bằng toán tử/chiến lược nào | Có exchange/shuffle, aggregate hay scan nào? |

Không đồng nhất mỗi dòng Python với một nút vật lý. Một số phép có thể kết hợp; một số nhu cầu tạo thêm bước thực thi.

Trong một truy vấn có AQE, kế hoạch vật lý cuối có thể khác phần kế hoạch xem trước. Điều đó không có nghĩa code nghiệp vụ được phép tùy ý đổi nghĩa.

### 6.3. Dùng explain để xem kế hoạch

```python
regional.explain(mode="formatted")
```

explain hiển thị kế hoạch để phân tích. Nó không phải action lấy toàn bộ dòng kết quả hay chứng nhận đã ghi dữ liệu. Các mode như extended và formatted cung cấp mức hiển thị khác nhau. [API explain](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.explain.html).

Khi đọc output, chú ý:

- Các cột scan hoặc biểu thức đầu vào.
- Vị trí filter.
- Aggregate.
- Exchange/shuffle nếu có.
- Những chi tiết runtime/adaptive được hiển thị.

Tên toán tử và bố cục output có thể đổi theo phiên bản. Ví dụ input 10 dòng cục bộ không nhất thiết có cùng scan node như file Parquet production.

Không khẳng định predicate pushdown thành công chỉ từ việc thấy filter trong code. Cần nhìn đúng phần kế hoạch/metric nguồn.

### 6.4. Metadata inspection khác materialization

Các thao tác như xem schema, tên cột hoặc explain thường phục vụ đọc metadata/kế hoạch. Chúng không đòi hỏi lấy toàn bộ các dòng kết quả như collect.

Tuy vậy, metadata có thể cần được tra cứu từ nguồn hoặc server. Đừng biến sự phân biệt này thành cam kết “mọi thao tác metadata luôn không có I/O”.

Trong notebook, việc hiển thị một DataFrame có thể tự yêu cầu preview nếu môi trường bật eager evaluation. Khi phân tích action, phải tính cả hành vi hiển thị của notebook, không chỉ các dòng show viết rõ trong cell. [DataFrame quickstart và notebook eager evaluation](https://spark.apache.org/docs/latest/api/python/getting_started/quickstart_df.html).

## 7. Kiểm tra dữ liệu phải tạo nhu cầu đúng

### 7.1. count không xác minh mọi biểu thức cột

Giả sử cần tạo một cột phí sau phép biến đổi phức tạp:

```python
enriched = eligible.withColumn(
    "adjusted_fee_vnd",
    some_expression_using_fee
)
```

some_expression_using_fee là biểu thức minh họa, chưa được định nghĩa để chạy trong bài.

Nếu chỉ gọi enriched.count, kết quả cần là số dòng. Nếu biểu thức mới không ảnh hưởng số dòng và optimizer có thể bỏ nó, action đếm không bắt buộc tính cột adjusted_fee_vnd.

Do đó, một kiểm tra cần thiết phải tham chiếu những giá trị/điều kiện cần kiểm tra, chẳng hạn aggregate trên cột đã biến đổi hoặc kiểm tra các dòng vi phạm đúng quy tắc.

### 7.2. Gom các metric cần thiết vào một action phù hợp

Với fixture eligible, có thể yêu cầu số dòng và tổng phí cùng một kết quả nhỏ:

```python
quality_metrics = (
    eligible
    .agg(
        F.count("*").alias("eligible_count"),
        F.sum("fee_vnd").alias("total_fee_vnd"),
        F.count(
            F.when(
                F.col("fee_vnd").isNull() | (F.col("fee_vnd") < 0),
                F.lit(1)
            )
        ).alias("invalid_fee_count"),
    )
    .collect()[0]
)
```

Kết quả fixture: eligible_count=6, total_fee_vnd=85000, invalid_fee_count=0.

Việc gom metric này tránh ba lời gọi action riêng chỉ để lấy ba con số. Nó không có nghĩa mọi metric chất lượng của mọi hệ thống đều có thể tính chung hoặc một action luôn có một job.

Nếu input rỗng, count trả 0 còn sum có thể NULL theo ngữ nghĩa aggregate. Phải định nghĩa cách xử lý trường hợp rỗng; không tự biến NULL thành 0 nếu điều đó làm mất thông tin cần cho nghiệp vụ.

### 7.3. Phạm vi kiểm tra cần được công bố

Kiểm tra eligible chỉ bao phủ các kiện đúng ngày và status đã chọn. Nó không tự kiểm tra giá trị fee của cancelled, returned hoặc ngày khác.

Nếu yêu cầu chất lượng áp dụng cho toàn snapshot, cần kiểm tra parcels ở phạm vi đó. Không dùng một action thành công trên nhánh đã lọc để chứng nhận mọi bản ghi nguồn.


## 8. Tính lại và cache: tái sử dụng dữ liệu khác với tái sử dụng kế hoạch

### 8.1. Biến Python không tự giữ kết quả phân tán

Trong fixture:

```python
n = eligible.count()
totals = eligible.groupBy("region").agg(
    F.sum("fee_vnd").alias("total_fee_vnd")
).collect()
```

Cả hai action đều dùng eligible, nhưng n chỉ giữ số 6. Không có một bản “eligible đã tính xong” tự động được đặt vào biến n hay vào biến eligible để bảo đảm tái sử dụng.

Kết quả các action có thể được tạo từ những kế hoạch tối ưu khác nhau. Việc quan sát lặp lại phần scan/biến đổi không nhất thiết là lỗi của Spark; đó có thể là hệ quả của việc yêu cầu nhiều kết quả mà chưa lưu phần trung gian cần dùng chung.

### 8.2. cache/persist khai báo ý định giữ dữ liệu

cache hoặc persist cho Spark biết muốn giữ dữ liệu khi nó được tính, theo storage level tương ứng. Lời gọi đó không có nghĩa toàn bộ partition đã được tính và lưu ngay lập tức. [API cache](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.cache.html).

Một ví dụ tự giải phóng dữ liệu đã persist:

```python
from pyspark import StorageLevel

eligible_cached = eligible.persist(StorageLevel.MEMORY_AND_DISK)

try:
    # Đây là action cần số dòng, đồng thời tạo nhu cầu tính dữ liệu được persist.
    n = eligible_cached.count()

    totals = (
        eligible_cached
        .groupBy("region")
        .agg(F.sum("fee_vnd").alias("total_fee_vnd"))
        .orderBy("region")
        .collect()
    )

    print(n)
    for row in totals:
        print(row["region"], row["total_fee_vnd"])
finally:
    eligible_cached.unpersist()
```

Với fixture, n=6 và tổng theo vùng vẫn là central 20000, north 30000, south 35000. Cache là quyết định thực thi/tái sử dụng, không được phép làm thay đổi nghĩa nghiệp vụ của dữ liệu xác định này.

Storage level trong ví dụ được chọn rõ; không giả định mặc định cache giống nhau giữa mọi API và phiên bản.

### 8.3. Action đầu có thể chỉ cần một phần dữ liệu

Ví dụ:

```python
cached = eligible.cache()
cached.show(2)
```

Không được kết luận show(2) đã làm đầy toàn bộ cache. Một action chỉ cần một phần kết quả có thể chỉ làm một phần partition được tính/giữ.

Nếu cần kiểm tra tình trạng cache, xem Storage tab và kế hoạch/metric thực tế. Một cờ cho biết DataFrame được đánh dấu persist không chứng minh tất cả partition đã materialize thành công. [Quan sát dữ liệu đã cache trong Spark SQL](https://spark.apache.org/docs/latest/sql-performance-tuning.html).

Cũng không thêm count để “warm cache” một cách máy móc nếu không cần. Action warm-up có chi phí; cần tính nó vào tổng workload khi đánh giá lợi ích.

### 8.4. Chọn đúng phần dùng chung

Trong luồng giao hàng, hai nhánh cùng dùng dữ liệu đã lọc ngày và status. Nếu phần đó nặng và được dùng nhiều lần, nó có thể là ứng viên persist.

Không nhất thiết cache toàn parcels:

- Có thể chứa nhiều ngày/cột không cần.
- Chiếm memory/disk và làm chậm công việc khác.
- Không chắc được tái sử dụng đủ lần.
- Có thể chặn một số cơ hội tối ưu ở các nhánh nếu đặt ranh giới lưu không phù hợp.

Với 10 dòng học tập, cache chủ yếu để hiểu cơ chế. Trong hệ thống thật, quyết định bằng kích thước, chi phí tính lại, số nhánh sử dụng, tài nguyên và quan sát.

### 8.5. Cache không phải snapshot bền vững hoặc giao dịch

Nếu cache bị loại, executor mất hoặc một phần chưa được materialize, Spark có thể phải tính lại từ lineage/nguồn theo cơ chế hỗ trợ.

Vì thế không dùng cache làm bảo đảm duy nhất rằng hai action luôn nhìn đúng một phiên bản dữ liệu trong mọi tình huống nguồn thay đổi. Cần cơ chế snapshot/version/cutoff của nguồn hoặc materialization bền vững phù hợp.

Fixture gốc dùng input bất biến để tập trung vào lazy evaluation. Với nguồn production có thể bị sửa/xóa giữa hai action, phải ghi rõ cách đọc nhất quán và khả năng chạy lại.

Cache cũng không bảo đảm một hàm có side effect chỉ được gọi một lần.

### 8.6. Phân biệt cache, checkpoint và ghi bảng trung gian

| Cơ chế | Mục đích chính trong ngữ cảnh bài | Điều không nên mặc định |
|---|---|---|
| cache/persist | Tái sử dụng dữ liệu đã tính theo storage level | Không phải lưu vĩnh viễn hay cắt mọi dependency |
| checkpoint | Tạo điểm materialize để rút ngắn/cắt kế hoạch theo API | Không tự là một bảng nghiệp vụ đã được công bố |
| write rồi đọc lại | Tạo một đầu ra có định danh trong storage | Không tự có tính đúng/atomicity như mọi table format |

Một API trả DataFrame vẫn có thể có tùy chọn yêu cầu thực thi sớm. Ví dụ DataFrame.checkpoint có tham số eager; do đó quy tắc “cứ trả DataFrame là hoàn toàn lazy” chỉ là mẹo nhập môn, không phải phân loại đầy đủ mọi API. [API checkpoint và tham số eager](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.checkpoint.html).

Muốn dùng checkpoint/ghi trung gian thật, cần đích lưu, quyền, retention và hợp đồng khôi phục đúng. Bài không tạo các đầu ra đó.

## 9. Đo thời gian phải bao gồm action phù hợp

### 9.1. Đo thời gian dựng kế hoạch khác đo thời gian tính

Đoạn sau chỉ đo một phần chuẩn bị kế hoạch:

```python
from time import perf_counter

started = perf_counter()
candidate = eligible.groupBy("region").agg(
    F.sum("fee_vnd").alias("total_fee_vnd")
)
planning_seconds = perf_counter() - started
```

planning_seconds không thể được báo là “thời gian xử lý tổng phí” nếu chưa yêu cầu kết quả.

Để đo cả nhu cầu lấy kết quả của fixture:

```python
started = perf_counter()
candidate = eligible.groupBy("region").agg(
    F.sum("fee_vnd").alias("total_fee_vnd")
)
candidate_rows = candidate.orderBy("region").collect()
observed_seconds = perf_counter() - started
```

observed_seconds gồm công việc trong khoảng đo, bao gồm nhu cầu trả kết quả. Nó vẫn không tự là thời gian từ schedule tới publication của cả pipeline.

Với workload ghi bảng, benchmark cần đo action ghi tương ứng và kiểm tra kết quả theo tiêu chí; dùng count thay write có thể đo một kế hoạch khác.

### 9.2. So cùng loại công việc

Các cặp so sánh dễ sai:

- Lần A chỉ dựng plan, lần B collect.
- Lần A đọc lạnh, lần B dùng cache.
- Lần A chỉ count, lần B tính một UDF và ghi đủ cột.
- Lần A xem vài dòng, lần B tổng hợp toàn phạm vi.
- Lần A dùng snapshot 1 ngày, lần B dùng cả tháng.
- Lần A chưa có executor, lần B đã warm runtime.

Ghi rõ action, input, cấu hình, trạng thái cache, code revision và những phần thời gian được bao gồm. Không giải thích toàn bộ khác biệt bằng “lazy evaluation” khi còn các yếu tố khác.

### 9.3. Mô hình chi phí cache giả lập

Xét một workload lớn giả lập có hai action liên tiếp cùng cần một phần upstream. Đây là mô hình số độc lập để luyện cách cộng chi phí, không phải thời gian chạy của 10 dòng dữ liệu trong fixture.

Giả định mọi thành phần thời gian sau là nối tiếp, không chồng lấp:

```text
Tính upstream cần dùng chung:             40 giây mỗi lần
Phần riêng của action thứ nhất:            2 giây
Phần riêng của action thứ hai:             8 giây
Ghi dữ liệu cache khi materialize lần đầu: 10 giây
Đọc cache cho action thứ hai:              3 giây
Cache còn đầy đủ, không có retry/eviction.
```

Không cache, và theo giả định cả hai action phải tính lại cùng upstream:

```text
(40 + 2) + (40 + 8) = 90 giây
```

Có cache và lần tính đầu phục vụ action thứ nhất:

```text
(40 + 10 + 2) + (3 + 8) = 63 giây
```

Chênh lệch là 27 giây trong mô hình này. Nếu chỉ dùng một action, thêm chi phí cache có thể làm tổng lâu hơn. Nếu cache không vừa hoặc nguồn đã được tối ưu mạnh, con số thực tế cũng khác.

Không báo action thứ hai 11 giây rồi bỏ qua chi phí 52 giây của lần đầu. Quyết định cache phải xét cả workload cần phục vụ.

### 9.4. Quan sát công việc thật

Kết hợp thời gian tại chương trình với:

- SQL execution và kế hoạch thực thi.
- Job/stage/task timeline.
- Input scan, shuffle, spill và executor metrics.
- Cache storage/partition đã materialize.
- Trạng thái nguồn/đích và kết quả kiểm tra dữ liệu.

Spark UI và event logs/History Server hỗ trợ xem công việc đã thực hiện. [Tài liệu giám sát Spark](https://spark.apache.org/docs/latest/monitoring.html).

Một khoảng thời gian quanh dòng Python không tự cho biết phần nào chờ tài nguyên, đọc nguồn, tính toán hay ghi/commit.

## 10. Lỗi xuất hiện muộn và cách kiểm tra đúng

### 10.1. Không phải mọi lỗi đều đợi action

Có ít nhất ba nhóm:

| Thời điểm | Ví dụ | Cách hiểu |
|---|---|---|
| Code Python được thực hiện | Sai cú pháp, sai tham số/API | Có thể lỗi ngay khi dựng chương trình |
| Phân tích/kế hoạch/metadata | Không tìm thấy cột hoặc nguồn theo cơ chế API | Có thể lỗi trước hoặc tại lúc cần phân tích |
| Thực thi dữ liệu | UDF gặp giá trị lỗi, executor OOM, lỗi đọc/ghi | Có thể chỉ lộ khi task thực sự xử lý dữ liệu |

Vị trí thông báo lỗi phụ thuộc API, phiên bản và lúc engine cần phân tích. Không dạy quy tắc “mọi lỗi transformation chỉ xảy ra ở action”.

### 10.2. Lỗi ở action có thể bắt nguồn từ transformation

Giả sử tạo một bản lỗi từ fixture, đổi phí parcel_id=3 thành -15000. Ví dụ UDF sau chỉ để minh họa việc đánh giá biểu thức, không phải cách kiểm tra chất lượng được khuyến nghị cho mọi workload:

```python
@F.udf("long")
def require_nonnegative_fee(value):
    if value is None or value < 0:
        raise ValueError("fee_vnd must be nonnegative")
    return value

bad_rows = [
    (pid, day, region, -15000 if pid == 3 else fee, status)
    for pid, day, region, fee, status in rows
]

bad_parcels = spark.createDataFrame(bad_rows, schema=schema)

bad_eligible = bad_parcels.filter(
    (F.col("ship_date") == "2026-12-09")
    & (F.col("status") == "delivered")
)

bad_checked = bad_eligible.withColumn(
    "checked_fee_vnd",
    require_nonnegative_fee(F.col("fee_vnd"))
)
```

Việc tạo bad_checked không chứng minh UDF đã xử lý mọi dòng.

Một count chỉ cần số dòng và có thể không thực hiện biểu thức checked_fee_vnd nếu biểu thức đó được optimizer bỏ khỏi kế hoạch. Không dùng count như một phép kiểm tra bắt buộc gọi UDF.

Khi action thực sự yêu cầu các giá trị đó:

```python
bad_checked.select("parcel_id", "checked_fee_vnd").collect()
```

thì giá trị âm của parcel_id=3 làm ví dụ kiểm tra này thất bại khi được đánh giá theo hàm đã định nghĩa. Lỗi có thể được bọc trong thông báo của task/Python worker/Spark; cần xem nguyên nhân bên trong.

Không cần chạy cố ý gây lỗi để hoàn thành các bài tập trong bài.

### 10.3. show thành công chưa chứng minh mọi dòng hợp lệ

show với ít dòng có thể chưa chạm partition hoặc bản ghi có lỗi. count có thể chưa cần biểu thức cột có lỗi. Một action khác yêu cầu nhiều dữ liệu/cột hơn có thể thất bại sau đó.

Một kiểm tra chất lượng cần:

- Phạm vi dữ liệu đã định nghĩa.
- Biểu thức và cột thực sự cần đánh giá.
- Một action tạo nhu cầu cho kết quả kiểm tra.
- Tiêu chí pass/fail, kể cả trường hợp rỗng/NULL.
- Bằng chứng execution và kết quả được lưu phù hợp.

Nếu kiểm tra giá trị không âm, phép aggregate/filter bằng biểu thức tích hợp thường dễ quan sát và ít phức tạp hơn việc nhét exception vào UDF. Cách chọn còn tùy yêu cầu cụ thể.

### 10.4. Debug từ kế hoạch tới dữ liệu

Khi write lỗi ở một cột đã tạo từ trước:

1. Xác định action và phạm vi input thật.
2. Đọc lỗi gốc trong driver/executor, không chỉ dòng write cuối.
3. Xem plan để biết biểu thức nào được yêu cầu.
4. Dùng input nhỏ đã kiểm soát để tái hiện.
5. Kiểm tra đúng các giá trị/cột liên quan bằng action có mục đích.
6. Sửa logic hoặc dữ liệu và xác minh lại kết quả.

Đừng bỏ cột lỗi để count thành công rồi kết luận pipeline đã được sửa, nếu output nghiệp vụ vẫn cần cột đó.


## 11. Side effect, tính xác định và dữ liệu nguồn

### 11.1. Không dùng transformation làm lời hứa gọi dịch vụ đúng một lần

Giả sử một hàm trong map/UDF vừa tính cột vừa gửi thông báo hoặc cập nhật một hệ thống ngoài.

Có nhiều khả năng làm số lần gọi không như người viết tưởng:

- Chưa có action nên hàm chưa được yêu cầu thực thi.
- Nhánh hoặc biểu thức không cần cho kết quả nên không được đánh giá.
- Action tiếp theo tính lại upstream.
- Task/stage được chạy lại sau lỗi.
- Cơ chế thực thi tạo thêm attempt theo cấu hình.

Vì vậy, số dòng code map không phải số lần side effect sẽ xảy ra; số dòng dữ liệu cũng không tự là số lời gọi duy nhất được đảm bảo.

Thiết kế transformation như phép tính có kết quả rõ, không dựa vào side effect để chứng minh dữ liệu đã được xử lý. Với tác động bên ngoài, dùng API/connector và quy tắc idempotency/transaction thích hợp.

### 11.2. print trong task không phải nhật ký đầy đủ của pipeline

Một lệnh print trong hàm executor có thể:

- Xuất hiện ở log executor thay vì notebook.
- Chưa xuất hiện vì chưa có nhu cầu đánh giá.
- Xuất hiện nhiều lần do tính lại/retry.
- Không xuất hiện cho mọi bản ghi nếu action chỉ cần một phần dữ liệu.

Không dùng số dòng print làm kiểm tra completeness hoặc đếm nghiệp vụ.

Một metric nên có grain và phương pháp thu thập rõ. Khi cần đếm dữ liệu, dùng phép tổng hợp kết quả theo định nghĩa, không dựa vào việc một hàm có vẻ đã được gọi đủ lần.

### 11.3. Tính bất biến của kế hoạch không đóng băng thế giới bên ngoài

Một DataFrame được dựng từ đường dẫn/table không tự là bản sao bền vững của dữ liệu ở thời điểm gán biến.

Nếu nguồn thay đổi giữa hai action, hành vi quan sát còn phụ thuộc connector, cách liệt kê file, snapshot/isolation và cơ chế cache. Không giả định luôn đọc lại cùng dữ liệu; cũng không giả định mọi nguồn luôn nhìn thấy dữ liệu mới ngay lập tức.

Để đối soát các kết quả từ nhiều action:

- Dùng snapshot/version hoặc input scope được kiểm soát.
- Lưu cutoff/định danh input cùng run.
- Tránh sửa/xóa nguồn đang được đọc theo một cách không có hợp đồng nhất quán.
- Khi cần, materialize kết quả trung gian bằng một thiết kế rõ ràng.

Fixture parcel-snapshot-901 cố ý bất biến để các action có kết quả xác định về nghiệp vụ.

### 11.4. Biểu thức không xác định cần được hiểu theo hợp đồng API

Nếu một phép biến đổi phụ thuộc thời gian, số ngẫu nhiên hoặc dịch vụ ngoài đang thay đổi, hai lần đánh giá có thể không tương đương theo cùng cách với một phép cộng số nguyên thuần túy.

Không suy rằng cache là cơ chế tái hiện dữ liệu hoàn chỉnh hoặc mọi action sẽ dùng lại đúng cùng giá trị bên ngoài. Cần hiểu cách API quản lý seed, thời điểm đánh giá và dữ liệu nguồn.

Khi mục tiêu là một báo cáo có thể đối chiếu, ưu tiên input/version và tham số xác định; ghi những yếu tố ngoài tầm kiểm soát thay vì che chúng dưới nhãn “lazy”.

## 12. Áp dụng vào một pipeline Data Engineering

### 12.1. Tách xây kế hoạch khỏi điểm cần kết quả

Có thể tổ chức code thành các hàm trả DataFrame:

```python
def select_eligible(parcels_df, business_date):
    return (
        parcels_df
        .filter(
            (F.col("ship_date") == F.lit(business_date))
            & (F.col("status") == F.lit("delivered"))
        )
        .select("parcel_id", "region", "fee_vnd")
    )


def summarize_by_region(eligible_df):
    return (
        eligible_df
        .groupBy("region")
        .agg(
            F.count("*").alias("parcel_count"),
            F.sum("fee_vnd").alias("total_fee_vnd"),
        )
    )
```

Hai hàm này dựng phép xử lý và trả DataFrame. Chúng không gọi show/count/collect/write bên trong.

Nhờ vậy, bên điều phối có thể chủ động quyết định:

- Khi nào lấy metric.
- Khi nào cache một phần dùng chung.
- Khi nào ghi dữ liệu.
- Khi nào đo thời gian.
- Kiểm tra gì trước publication.

Không có quy tắc cấm mọi action trong mọi hàm thư viện. Điều quan trọng là hợp đồng hàm phải rõ: nó chỉ dựng plan hay thực sự tính/ghi dữ liệu.

### 12.2. Tránh các action debug vô tình lặp lại công việc

Ví dụ dễ làm chậm pipeline:

```python
stage_a = transform_a(source)
print(stage_a.count())

stage_b = transform_b(stage_a)
stage_b.show(20)

stage_c = transform_c(stage_b)
print(stage_c.count())

stage_c.write.parquet(output_path)
```

transform_a/b/c và source/output_path trong đoạn này là ký hiệu minh họa, chưa được định nghĩa để chạy.

Có ít nhất bốn điểm yêu cầu dữ liệu rõ: count, show, count và write. Chúng không tự chia sẻ toàn bộ công việc đã tính.

Cần hỏi mỗi điểm đo có mục đích vận hành hay chỉ còn sót từ debug. Các metric cần giữ có thể được gom hợp lý, persist khi có lợi hoặc thu qua cơ chế quan sát phù hợp. Không xóa kiểm tra chất lượng cần thiết chỉ để giảm số action.

### 12.3. Một trình tự xử lý có chủ đích

Với báo cáo giao hàng:

1. Resolve input snapshot và ngày nghiệp vụ.
2. Dựng eligible và regional bằng transformation.
3. Xem schema/plan khi cần phân tích.
4. Yêu cầu metric chất lượng trên đúng phạm vi/cột.
5. Chọn persist nếu nhiều nhánh nặng dùng chung và có lợi ích.
6. Thực hiện action ghi vào đích được quản lý.
7. Kiểm tra đầu ra/commit và quyết định publication.
8. Giải phóng dữ liệu persist sau khi không còn cần.

Việc “metrics pass trước write” còn cần input nhất quán để write thực sự dùng cùng dữ liệu/logic đã kiểm tra. Không dùng cache đơn thuần để hứa điều đó trong mọi điều kiện nguồn thay đổi.

### 12.4. Giới hạn phạm vi batch của bài

Trong Structured Streaming, DataFrame biểu diễn luồng không bị chặn theo một batch hữu hạn như fixture này. Không thay read bằng readStream rồi gọi count/collect như batch mà mong cùng vòng đời.

Một streaming query có cách khởi chạy, tiến độ, state và checkpoint riêng. Khi làm việc với luồng thời gian thực, cần học hợp đồng đó thay vì gộp mọi kiểu thực thi thành một action đồng bộ kết thúc ngay.

Tương tự, các môi trường notebook/server từ xa có thể thêm bước gửi plan, phân tích hoặc preview tự động. Khi đo/debug, xác định đúng API và kiểu kết nối đang dùng.

### 12.5. Kết thúc session khi phù hợp với vòng đời ứng dụng

Sau khi hoàn tất ví dụ độc lập, có thể kết thúc SparkSession:

```python
spark.stop()
```

Không đặt stop ngay giữa các đoạn ví dụ rồi tiếp tục dùng DataFrame từ session đã dừng. Trong notebook/dịch vụ dùng chung, vòng đời session cần theo cách môi trường đó quản lý.

Dừng session không thay thế việc xác minh kết quả action hoặc giải thích nguyên nhân dữ liệu sai.

## 13. Bài tập thực hành

Dùng duy nhất dữ liệu và giả định trong bài. Có thể giải bằng đọc code và tính tay, không cần khởi chạy cluster.

### Bài 1 — Phân loại thao tác

Phân loại các câu sau thành transformation, action, thao tác đọc kế hoạch/metadata hoặc khai báo cấu hình/lưu trữ. Nêu giá trị trả về/chủ đích giúp bạn phân loại:

```python
a = eligible.filter(F.col("fee_vnd") > 10000)
b = eligible.groupBy("region").count()
c = eligible.count()
d = eligible.limit(2)
e = eligible.take(2)
eligible.explain(mode="formatted")
cached = eligible.persist(StorageLevel.MEMORY_AND_DISK)
writer = regional.write.mode("errorifexists")
writer.parquet(output_path)
```

Riêng persist: vì sao không thể kết luận toàn bộ dữ liệu đã materialize chỉ từ lời gọi đó?

### Bài 2 — Tính kết quả và hiểu phạm vi

Với fixture parcel-snapshot-901, tính:

1. Số dòng parcels.
2. Số dòng sau khi chỉ lọc ship_date=2026-12-09.
3. Số dòng eligible sau cả hai điều kiện.
4. Số dòng regional.
5. parcel_count và total_fee_vnd từng vùng.
6. Tổng phí của eligible.

Nếu chạy dòng filter mà không dùng giá trị trả về, rồi gọi parcels.count, kết quả có đổi theo filter đó không?

### Bài 3 — Nhánh nào được yêu cầu thực thi?

Xét:

```python
eligible = select_eligible(parcels, "2026-12-09")
regional = summarize_by_region(eligible)
unused = eligible.orderBy("fee_vnd")
result = eligible.count()
```

Trước khi chương trình kết thúc, có action nào được viết rõ? Nhánh aggregate và sort unused có bắt buộc phải tính đầy đủ không? Nếu thêm regional.count, số trả về là số kiện hay số nhóm?

Có thể khẳng định số Spark job chính xác chỉ từ các dòng code này không?

### Bài 4 — Đánh giá lợi ích cache

Dùng mô hình thời gian ở mục 9.3. Tính tổng thời gian cho hai action không cache, có cache và phần chênh lệch.

Nếu chỉ còn action thứ nhất, so tổng của hai lựa chọn theo cùng giả định. Vì sao chỉ báo “action thứ hai mất 11 giây” chưa đủ để kết luận lợi ích toàn pipeline?

Một người gọi cache rồi show(2) và tuyên bố mọi partition đã được lưu. Bạn cần phản hồi thế nào?

### Bài 5 — count thành công nhưng cột lỗi

Trong ví dụ bad_checked, phí parcel_id=3 âm. Một người gọi bad_checked.count và thấy 6, rồi kết luận UDF kiểm tra không âm đã chạy thành công trên mọi kiện.

Chỉ ra vì sao kết luận không hợp lệ. Action nào trong bài tạo nhu cầu dùng checked_fee_vnd? Nếu show ít dòng thành công, đã đủ chứng minh toàn input không có lỗi chưa?

Đề xuất một cách kiểm tra không âm bằng biểu thức tích hợp và action có mục đích.

### Bài 6 — Đo hiệu năng đúng công việc

Hai báo cáo benchmark:

- A đo từ trước groupBy.agg tới ngay sau khi hàm trả DataFrame.
- B đo từ trước groupBy.agg tới sau collect kết quả.

A nhanh hơn B rất nhiều. Có thể kết luận A là một cách tổng hợp hiệu quả hơn không?

Nêu các điều kiện cần ghi khi so hai phiên bản pipeline. Nếu pipeline production ghi bảng lớn, tại sao chỉ dùng count thay cho write có thể đo sai nhu cầu?

### Bài 7 — Side effect và nguồn thay đổi

Một UDF tính phí vừa gọi API gửi thông báo. Pipeline có hai action và có task được retry. Người viết thêm cache rồi hứa mỗi kiện chắc chắn chỉ gửi một thông báo.

Đánh giá lời hứa này. Nêu thiết kế phù hợp hơn cho side effect.

Ở một vấn đề độc lập, metric chất lượng được tính ở action thứ nhất nhưng nguồn bị thay đổi trước action ghi. Việc dùng cùng biến DataFrame có bảo đảm cùng dữ liệu không? Cần giữ thông tin/cơ chế nào để đối soát?

### Bài 8 — Sửa luồng xử lý mà giữ kiểm tra cần thiết

Thiết kế một luồng cho báo cáo giao hàng gồm:

- Dựng eligible và regional.
- Lấy số kiện, tổng phí và số giá trị phí NULL/âm.
- Ghi báo cáo theo region tới một đích được quản lý.
- Theo dõi execution và chỉ publication sau điều kiện đã định nghĩa.

Nêu rõ đâu là transformation, đâu là action, chỗ nào có thể cân nhắc persist và khi nào unpersist. Phân biệt explain với kiểm chứng dữ liệu đã được tính.

Không cần cung cấp URI thật, credential hoặc thực hiện thao tác ghi.

## 14. Hướng dẫn tự đối chiếu

### Bài 1

| Thao tác | Phân loại/chủ đích |
|---|---|
| filter | Transformation, trả DataFrame mới |
| groupBy(...).count | Transformation, trả DataFrame số lượng theo nhóm |
| eligible.count | Action, yêu cầu số dòng và trả một số |
| limit | Transformation, thêm giới hạn vào kế hoạch |
| take | Action, yêu cầu tối đa số dòng về chương trình |
| explain | Đọc/in kế hoạch; không materialize toàn kết quả |
| persist | Khai báo ý định giữ dữ liệu theo storage level |
| write.mode | Chuẩn bị writer/cấu hình mode |
| writer.parquet | Action ghi dữ liệu ra đích |

persist không tự tính toàn bộ partition ngay khi gọi. Dữ liệu được giữ khi công việc thực sự yêu cầu tính theo cơ chế của Spark; action chỉ đọc một phần cũng chưa chứng minh cache đầy.

output_path cần được định nghĩa đúng trước khi chạy thao tác ghi thật. Bài chỉ phân loại API.

### Bài 2

```text
parcels:                         10 dòng
Chỉ lọc ngày 2026-12-09:           9 dòng
eligible:                         6 dòng
regional:                         3 dòng

central: 2 kiện, 20000 đồng
north:   2 kiện, 30000 đồng
south:   2 kiện, 35000 đồng
Tổng:    6 kiện, 85000 đồng
```

Các ID được tính là 1, 2, 3, 5, 6, 8.

Một filter không được dùng giá trị trả về không sửa parcels tại chỗ. parcels.count vẫn là 10 trong fixture gốc.

### Bài 3

Chỉ có eligible.count là action được viết rõ trong đoạn đó. Nó yêu cầu số dòng eligible, không tự yêu cầu bảng regional hoặc thứ tự của unused.

Nhánh aggregate và sort unused không bắt buộc tính đầy đủ chỉ vì đối tượng đã được dựng. Nếu thêm regional.count, kết quả là 3 nhóm, không phải 6 kiện.

Không biết số Spark job chính xác chỉ từ số action/dòng API. Cần xem kế hoạch và execution thực tế; các bước metadata/runtime cũng có thể khác theo môi trường.

### Bài 4

```text
Hai action không cache:
  (40 + 2) + (40 + 8) = 90 giây

Hai action có cache:
  (40 + 10 + 2) + (3 + 8) = 63 giây

Tiết kiệm theo mô hình:
  90 - 63 = 27 giây

Chỉ action thứ nhất:
  Không cache = 40 + 2 = 42 giây
  Có cache    = 40 + 10 + 2 = 52 giây
```

Trong trường hợp một action, cache làm tăng 10 giây theo dữ kiện giả lập. Action thứ hai 11 giây không bao gồm 52 giây đầu và không đủ để đánh giá tổng.

show(2) chỉ tạo nhu cầu cho preview, không bảo đảm materialize mọi partition. Xem Storage tab/kế hoạch/metric, đồng thời xác định việc làm đầy cache có thật sự cần và có lợi.

### Bài 5

count có thể không cần biểu thức checked_fee_vnd; optimizer có thể loại phần không ảnh hưởng số dòng. Con số 6 không chứng nhận UDF đã đánh giá mọi phí.

Action select parcel_id, checked_fee_vnd rồi collect trong bài thực sự yêu cầu các giá trị đã kiểm tra. Với dữ kiện âm và hàm đã định nghĩa, biểu thức đó thất bại khi được đánh giá. show ít dòng cũng chưa chứng minh không có lỗi ở phần khác.

Một kiểm tra tích hợp có mục đích, trên đúng phạm vi:

```python
invalid_count = (
    bad_eligible
    .filter(
        F.col("fee_vnd").isNull()
        | (F.col("fee_vnd") < 0)
    )
    .count()
)
```

Trong bản dữ liệu lỗi đã mô tả, invalid_count=1. Quyết định pass/fail phải xử lý con số đó theo chính sách đã định nghĩa, không bỏ kiểm tra rồi tiếp tục ghi như dữ liệu hợp lệ.

### Bài 6

Không thể kết luận A tốt hơn: A chủ yếu đo dựng kế hoạch, B tạo nhu cầu tính và lấy dữ liệu kết quả. Hai khoảng đo khác phạm vi.

Cần ghi input snapshot/size/scope, code, action, cấu hình runtime/resource, trạng thái cache, startup và những phần thời gian đã tính. Khi so tối ưu, giữ mục tiêu/kết quả nghiệp vụ tương đương.

count có thể bỏ cột/biểu thức không cần cho số dòng, trong khi write cần tính dữ liệu output và thực hiện I/O/commit. Benchmark count không tự thay thế benchmark write.

### Bài 7

Cache không bảo đảm side effect đúng một lần. Dữ liệu có thể chưa materialize, có tính lại/retry hoặc các hành vi thực thi khác. Một biểu thức không được yêu cầu cũng có thể không chạy.

Tách phép tính khỏi side effect khi có thể; dùng sink/connector có hợp đồng phù hợp và định danh idempotency hoặc transaction theo hệ thống ngoài. Ghi nhận kết quả tác động bằng cơ chế đáng tin, không đếm print/UDF invocation để chứng minh.

Cùng biến DataFrame giữ kế hoạch, không tự giữ snapshot nguồn vĩnh viễn. Cần snapshot/version/cutoff và cơ chế đọc/ghi nhất quán theo connector/nền tảng, cùng provenance của run. Cache có thể hỗ trợ hiệu năng, không thay thế hợp đồng nhất quán đó.

### Bài 8

Một thiết kế hợp lý:

1. Resolve parcel-snapshot-901 và ngày nghiệp vụ.
2. Gọi select_eligible và summarize_by_region để dựng DataFrame.
3. explain khi cần xem filter/aggregate/exchange, không coi đó là đã kiểm chứng dữ liệu.
4. Dùng aggregate chứa count, sum và invalid count, rồi một action lấy metric nhỏ.
5. Nếu nhiều nhánh cần cùng eligible và lợi ích đã xác định, persist trước action đầu; không chỉ dùng một biến để giả định đã cache.
6. Thực hiện action ghi regional bằng cơ chế storage/table phù hợp ở một đích theo run được quản lý.
7. Kiểm tra output/commit và điều kiện publication; nguồn/logic phải nhất quán với phạm vi đã kiểm tra.
8. unpersist khi mọi consumer trong application đã xong, kể cả đường lỗi bằng cleanup phù hợp.

Không bắt buộc cache cho fixture 10 dòng. Không bỏ metric chất lượng chỉ để giảm action. Cần quan sát execution thực tế thay vì cam kết số job từ code.

## 15. Phạm vi của ví dụ

Dữ liệu giao hàng và mô hình thời gian trong bài là fixture học tập tự chứa. Code minh họa chưa được thực thi trên một cluster thật trong quá trình viết bài.

Khi áp dụng, kiểm tra phiên bản Spark, kiểu kết nối, connector, snapshot và kế hoạch có hiệu lực. Dùng action đúng nhu cầu để xác minh kết quả; dùng UI/logs/metric để biết công việc đã thực hiện, và dùng kiểm tra nghiệp vụ để quyết định dữ liệu có thể được công bố hay chưa.
