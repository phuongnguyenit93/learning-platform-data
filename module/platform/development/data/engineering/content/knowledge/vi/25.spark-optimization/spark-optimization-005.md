# Điều chỉnh số partition bằng repartition và coalesce

## 1. Số partition là quyết định phân chia công việc

Một pipeline Spark có thể xử lý chậm vì quá ít task lớn hoặc vì quá nhiều task rất nhỏ. Tệp đầu ra nhỏ dày đặc cũng làm tăng công việc liệt kê, mở file và quản lý metadata cho các lần đọc sau.

`repartition` và `coalesce` đều trả một DataFrame mới với cách chia partition khác. Chúng không có mục tiêu tự lọc dữ liệu, deduplicate hay sửa join sai.

Mục tiêu hợp lý là phân chia công việc phù hợp với dữ liệu, tài nguyên và bước tiếp theo. Giảm số partition không luôn giảm wall time; thêm shuffle không luôn làm query chậm hơn.

Bài dùng một batch chuẩn hóa sự kiện quét kiện hàng, sau đó ghi Parquet vào staging. Fixture lớn phục vụ suy luận; lab nhỏ cung cấp dữ liệu và code tự chạy. Các số đo là giả lập, không phải benchmark đo trên cluster thật khi viết bài.

## 2. Ba khái niệm thường bị gọi chung là partition

### 2.1. Execution partition: đơn vị dữ liệu cho task

Ở một ranh giới thực thi, dữ liệu được chia thành các partition. Spark lập task để xử lý chúng theo stage và các yêu cầu của plan.

Nếu một stage có 384 partition và đang có 48 task slot phù hợp, không có nghĩa 384 task chạy cùng lúc. Có thể cần nhiều lượt; số task chạy đồng thời còn phụ thuộc tài nguyên thực, scheduling và workload khác.

Một executor có thể chạy nhiều task theo tài nguyên của nó. Vì vậy:

```text
số partition ≠ số executor ≠ số core ≠ số task đang chạy đồng thời
```

Task retry/speculative còn có thể làm số attempt nhiều hơn số partition của stage.

### 2.2. Storage partition: layout theo cột khi ghi

Ví dụ:

```python
result.write.partitionBy("scan_date").parquet(output_path)
```

Writer tổ chức output theo giá trị scan_date, thường có dạng thư mục như:

```text
output_path/
  scan_date=2026-09-10/
  scan_date=2026-09-11/
  scan_date=2026-09-12/
```

`DataFrameWriter.partitionBy` quyết định layout trên file system theo cột, không trực tiếp có nghĩa “tạo đúng ba execution task”. [API partitionBy](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameWriter.partitionBy.html).

Một thư mục ngày có thể chứa nhiều file do nhiều task ghi vào. Một task cũng có thể ghi vào nhiều thư mục ngày nếu partition dữ liệu của task chứa nhiều ngày.

### 2.3. File: đơn vị vật lý đã được commit

Số file còn phụ thuộc:

- Số task có dữ liệu thật tại bước ghi.
- Các giá trị storage partition mà mỗi task gặp.
- Giới hạn record/file và cơ chế writer/connector.
- Bucket, yêu cầu phân bố hoặc tối ưu write riêng của nền tảng.
- Commit/retry và cách đếm file đã được chấp nhận.

Không tính `_SUCCESS`, log, checksum hoặc file tạm là data file.

Trong trường hợp đơn giản, unpartitioned Parquet, không rollover và mỗi task không rỗng ghi một file, số file có thể bằng số task ghi. Đó là một bộ giả định, không phải công thức cho mọi sink.

### 2.4. Bảng đối chiếu nhanh

| Thao tác/đại lượng | Tác động chính |
|---|---|
| `df.repartition(48)` | Yêu cầu chia lại execution data thành 48 partition qua shuffle phù hợp |
| `df.coalesce(48)` | Gộp execution partition khi giảm số lượng, không thêm shuffle của chính thao tác |
| `write.partitionBy("scan_date")` | Tổ chức output theo giá trị ngày |
| `maxRecordsPerFile` | Giới hạn record mỗi file của writer hỗ trợ |
| Số file đã commit | Kết quả vật lý cần đo sau action |
| `spark.sql.shuffle.partitions` | Cấu hình số partition cho các shuffle SQL thuộc phạm vi cấu hình, không phải mọi read/write |

Khi nói “cần 48 partition”, hãy bổ sung “ở ranh giới nào” và “để phục vụ việc gì”.

## 3. repartition: trả chi phí shuffle để chia lại

### 3.1. Điều chỉnh số lượng

```python
more_parallel = df.repartition(96)
fewer_rebalanced = df.repartition(24)
```

`repartition` có thể tăng hoặc giảm số partition. Trong plan thông thường, nó tạo ranh giới shuffle để phân phối dữ liệu sang các partition mới.

Không có cột phân phối, Spark SQL thường dùng round-robin cho yêu cầu theo số lượng trong các phiên bản classic liên quan. Cần đọc plan/runtime thay vì suy ra mọi partition có đúng cùng số bytes.

Có thể tăng độ song song cho các bước **sau** ranh giới đó. Một file không splittable vẫn phải được đọc theo khả năng nguồn trước khi dữ liệu qua shuffle; repartition phía sau không quay ngược thời gian để chia công việc đọc ban đầu.

### 3.2. Phân phối theo khóa

```python
by_hub = df.repartition(96, "hub_id")
by_date_and_hub = df.repartition(96, "scan_date", "hub_id")
```

Với các biểu thức partition, DataFrame được hash partition theo khóa. Các dòng có cùng bộ giá trị khóa được đưa về cùng partition ở ranh giới đó. [API repartition](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.repartition.html).

Điều này có thể phục vụ yêu cầu join/aggregate tiếp theo nếu distribution tương thích. Không mặc định mọi Exchange sau đó sẽ biến mất: planner còn phải đáp ứng số lượng, khóa, yêu cầu của toán tử và nhánh còn lại.

Hash theo khóa không bảo đảm dữ liệu đều. Nếu một hub chiếm 70% dòng, toàn bộ dòng của hub đó có thể dồn vào một partition của phép hash theo hub.

### 3.3. Số partition được yêu cầu và số partition có dữ liệu

```python
by_date = df.repartition(96, "scan_date")
```

Nếu chỉ có ba ngày khác nhau, ba bộ khóa tạo tối đa ba hash bucket có dữ liệu; collision còn có thể làm ít hơn. Yêu cầu 96 không tách một ngày thành 32 partition.

Đây là khác biệt giữa:

- Số partition của cấu trúc thực thi.
- Số partition không rỗng.
- Độ lệch rows/bytes giữa các partition không rỗng.

Dữ liệu nhiều dòng nhưng ít distinct keys vẫn có thể cho ít task thực sự bận. Khóa null cũng cần được tính trong phân bố, không bỏ qua khi phân tích skew.

### 3.4. Cân bằng rows chưa chắc cân bằng bytes hoặc thời gian

Hai partition có cùng 100.000 dòng có thể có bytes khác xa nếu một bên chứa payload/string dài. Hai task đọc cùng bytes có thể khác thời gian do CPU, I/O, GC, contention hoặc executor khác nhau.

Do đó, sau repartition phải quan sát:

```text
rows/partition
bytes đọc/ghi hoặc shuffle theo task
task duration p50/p95/max
spill, GC và executor behavior
```

Không dùng duy nhất `count / N` để khẳng định partition lớn nhất vừa memory.

### 3.5. Range partitioning là lựa chọn khác

```python
ranged = df.repartitionByRange(48, "scan_id")
```

`repartitionByRange` chia theo khoảng của biểu thức, có thể hữu ích khi workload cần layout liên quan khoảng giá trị. Nó sử dụng sampling cho ước lượng ranh giới, nên phân bố có thể thay đổi giữa lần chạy. Không bảo đảm thứ tự dòng bên trong mỗi partition. [API repartitionByRange](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.repartitionByRange.html).

Nếu cần thứ tự cục bộ, xét `sortWithinPartitions` riêng. Nếu cần output có thứ tự toàn cục, phải xác định và thực hiện yêu cầu order tương ứng; không suy thứ tự toàn bộ từ tên file hoặc partition ID.

### 3.6. Chi phí phải đưa vào phép so sánh

Shuffle có thể bao gồm serialize, ghi/đọc shuffle data, network, buffers và scheduling. Nó cũng có thể tách pipeline để upstream chạy nhiều task rồi downstream xử lý với một mức song song khác.

Một candidate repartition chỉ có ích khi lợi ích chia việc/layout/reuse vượt chi phí thêm vào trong action thực. Không chỉ so thời gian writer sau khi đã tính xong shuffle rồi bỏ thời gian shuffle khỏi baseline.

## 4. coalesce: gộp partition mà không phân phối lại toàn bộ

### 4.1. Cách sử dụng và giới hạn tăng số lượng

```python
smaller = df.coalesce(24)
```

DataFrame coalesce giảm số partition bằng narrow dependency, không thêm shuffle của chính phép gộp. Nếu yêu cầu số lớn hơn hiện tại, nó không tạo thêm partition như repartition. [API coalesce](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.coalesce.html).

Ví dụ, một DataFrame hiện có tám partition:

```text
coalesce(4)   → gộp về bốn partition
coalesce(32)  → không tăng lên 32
repartition(32) → chia lại qua shuffle để có mức yêu cầu 32
```

Các quan sát này phải gắn với ranh giới DataFrame đang xét. Một toán tử downstream vẫn có thể tạo Exchange khác.

### 4.2. Gộp không có nghĩa chia đều

Sơ đồ khái niệm:

```text
Trước:
P0: nhỏ      P1: nhỏ      P2: rất lớn      P3: nhỏ
P4: nhỏ      P5: nhỏ      P6: nhỏ          P7: nhỏ

Gộp:
Q0 nhận một nhóm parent partitions
Q1 nhận một nhóm parent partitions
```

Coalesce không tách P2 rất lớn thành nhiều phần để cân bằng Q0/Q1. Kết quả có thể tiếp tục lệch hoặc một task phải nhận nhiều công việc.

Không dựa vào sơ đồ để dự đoán chính xác parent ID nào được gom với nhau; đó là chi tiết thực thi. Điều cần nhớ là coalesce không cung cấp cơ chế phân phối lại từng dòng như shuffle.

### 4.3. Trường hợp thường phù hợp

Một filter rất chọn lọc để lại ít dữ liệu phân tán trên nhiều partition, và bước tiếp theo chỉ cần ghi kết quả nhỏ. Nếu phân bố còn hợp lý, coalesce có thể giảm task/file overhead mà không thêm shuffle.

Ví dụ:

```python
selected = source.where("is_exportable = true")
export_ready = selected.coalesce(16)
```

Nhưng chỉ biết output nhỏ chưa đủ. Nếu source và filter chưa materialize, coalesce có thể làm phần upstream còn nằm trong cùng narrow lineage chạy với ít task hơn.

### 4.4. Lazy execution làm vị trí coalesce quan trọng

Hai tên biến không tạo ranh giới materialize:

```python
normalized = source.selectExpr(...)
ready = normalized.coalesce(1)
ready.write.parquet(output_path)
```

`normalized` chưa được tính chỉ vì được gán biến. Nếu không có shuffle/cache đã materialize hoặc ranh giới phù hợp ở giữa, một coalesce mạnh có thể làm scan/transform upstream của đoạn đó chạy với ít task hơn mong muốn.

Nếu plan có shuffle trước coalesce:

```text
scan/map upstream → shuffle map stage
                   → coalesced readers/downstream tasks
```

Map stage trước shuffle vẫn có mức song song riêng. Không kết luận coalesce cuối luôn làm **mọi stage trong application** chỉ còn một task.

Khi cần giữ upstream song song rồi giảm task downstream, repartition có thể đáng chi phí shuffle. Persist/materialize cũng có thể tạo cách làm khác nếu có nhu cầu reuse, nhưng cache có chi phí và cần được đưa vào toàn bộ phép so sánh.

### 4.5. coalesce(1) là một quyết định lớn

Với output nhỏ, một task có thể đủ để ghi một artifact đơn giản. Với hàng GiB, coalesce(1) có thể tạo nút cổ chai CPU/I/O, task kéo dài, ít khả năng tận dụng core và phạm vi retry lớn.

Ngay cả coalesce(1) cũng không bảo đảm “một file duy nhất cho mọi query”:

- Writer partitionBy có thể tạo file cho nhiều giá trị partition.
- Giới hạn records/file có thể làm rollover.
- Một sink/connector có quy tắc riêng.
- Metadata và marker file không phải data file.

Nếu người tiêu thụ yêu cầu một file, xác minh kích thước, thời gian, định dạng và giao thức bàn giao thực sự. Không mặc định bảng phân tích phân tán phải ép về một file.

## 5. Chọn số lượng bằng dữ liệu và mục tiêu

### 5.1. Có ít nhất hai bài toán kích thước khác nhau

**Partition xử lý:** ảnh hưởng task duration, memory, shuffle và mức song song.

**File đầu ra:** ảnh hưởng layout, số file, kích thước nén, read overhead và cách dùng của downstream.

Một target 80 MiB **file Parquet nén** không phải giới hạn 80 MiB dữ liệu trong heap. Không gán nó trực tiếp vào một config shuffle rồi cho rằng hai mục tiêu bằng nhau.

### 5.2. Ước lượng số file ban đầu

Nếu output dự kiến có D bytes và mong file trung bình gần T bytes trong trường hợp đơn giản:

```text
N_file_candidate = ceil(D / T)
```

Đây là số để thiết kế thử nghiệm, không phải cam kết filecount. D cần đến từ output đại diện cùng schema/codec, hoặc một ước lượng được ghi rõ.

Nếu output gồm nhiều storage partitions, đánh giá theo từng nhóm. Tổng 3 GiB chia 48 không cho biết một ngày nóng sẽ được viết ra file nào.

### 5.3. Xem core và số lượt task

Gọi C là số task slot thực dùng được trong khoảng đo. Với N task tương đương, số lượt lý tưởng xấp xỉ `ceil(N/C)`.

Ví dụ 192 task và 48 slot gợi ý khoảng bốn lượt. Đây là mô hình đơn giản: task không luôn bằng nhau, executor có thể thay đổi và không phải lúc nào toàn slot cũng thuộc query.

N thấp hơn C có thể bỏ trống tài nguyên; N rất lớn với task ngắn có thể tăng overhead. Không có một tỷ lệ N/C đúng cho mọi workload.

### 5.4. Đặt giới hạn cho task lớn và task nhỏ

Theo dõi phân bố thay vì chỉ average:

| Quan sát | Câu hỏi |
|---|---|
| p50 rất ngắn, nhiều task | Chi phí scheduling/mở file có chi phối không? |
| Max bytes rất lớn | Có skew hoặc parent partition không được tách không? |
| Nhiều spill/GC | Partition hoặc số task đồng thời có vượt headroom không? |
| Nhiều core rỗi, vài task còn chạy | Có tail do skew hoặc giảm partition quá mạnh không? |
| File nhỏ theo mọi ngày | Có quá nhiều writer task chạm mỗi ngày không? |
| Một ngày chỉ có một file khổng lồ | Có hash repartition chỉ theo ngày không? |

Một file target hợp lý phải đi cùng thời gian vận hành, khả năng retry và nhu cầu đọc sau. Tuning số file mà làm job chậm gấp nhiều lần có thể không đạt mục tiêu chung.


## 6. AQE, cấu hình và partition cuối cùng

### 6.1. Phân biệt coalesce API với coalesce của AQE

`df.coalesce(48)` là một yêu cầu trong chương trình.

AQE coalescing là việc engine gộp các post-shuffle read partitions khi có statistics runtime và cấu hình phù hợp. Hai cơ chế không phải một lời gọi được tự động thêm giống hệt vào Python code.

Các cấu hình liên quan gồm:

- `spark.sql.adaptive.enabled`.
- `spark.sql.adaptive.coalescePartitions.enabled`.
- `spark.sql.adaptive.advisoryPartitionSizeInBytes`.
- `spark.sql.adaptive.coalescePartitions.parallelismFirst`.
- Số partition ban đầu của shuffle thuộc phạm vi adaptive.

Advisory size là mục tiêu tham khảo cho dữ liệu shuffle, không phải lời hứa mọi file output có đúng kích thước đó. [AQE coalescing](https://spark.apache.org/docs/3.5.7/sql-performance-tuning.html#coalescing-post-shuffle-partitions).

### 6.2. Không khẳng định AQE sửa mọi yêu cầu partition

Ở Spark 3.5.7, rule AQE coalescing chỉ áp dụng cho các shuffle origin được hỗ trợ; explicit repartition theo số không được đối xử như mọi shuffle tự sinh. [Rule coalescing của Spark 3.5.7](https://github.com/apache/spark/blob/v3.5.7/sql/core/src/main/scala/org/apache/spark/sql/execution/adaptive/CoalesceShufflePartitions.scala).

Vì vậy, cả hai câu sau đều quá rộng:

```text
“Bật AQE thì repartition(48) chắc chắn còn ít hơn 48.”
“Đã gọi repartition(48) thì toàn bộ query luôn chỉ có 48 task.”
```

Cần xem từng ranh giới, phiên bản và downstream operators. Một join/aggregate mới có thể thêm Exchange sau repartition; writer cũng có thể có yêu cầu riêng.

Lưu initial và final plan, đọc final shuffle readers và task count của execution liên quan. Không chỉ đọc giá trị cấu hình rồi suy ra runtime.

### 6.3. Các cấu hình không thay thế nhau

| Cấu hình | Phạm vi câu hỏi |
|---|---|
| `spark.sql.files.maxPartitionBytes` | Cách gom/chia input file scan được hỗ trợ |
| `spark.sql.shuffle.partitions` | Số partition cho các shuffle SQL liên quan |
| AQE advisory size | Mục tiêu điều chỉnh post-shuffle data khi rule áp dụng |
| `spark.sql.files.maxRecordsPerFile` | Giới hạn record ghi ra một file |
| Writer/table-specific settings | Quy tắc ghi, phân bố, tối ưu file của connector |

`maxRecordsPerFile` là record limit, không phải giới hạn bytes. File có số dòng giống nhau vẫn có thể khác kích thước nén. [Các cấu hình file SQL](https://spark.apache.org/docs/3.5.7/configuration.html#runtime-sql-configuration).

Không điều chỉnh maxPartitionBytes của **read** rồi coi đó là target file size của **write**. Không đổi shuffle.partitions toàn session để chữa riêng một output mà chưa xem các join/aggregate khác.

### 6.4. SQL hints và API

SQL có các hint như:

```sql
SELECT /*+ COALESCE(48) */ *
FROM normalized_scans;

SELECT /*+ REPARTITION(48) */ *
FROM normalized_scans;

SELECT /*+ REPARTITION(48, hub_id) */ *
FROM normalized_scans;
```

Spark cũng có REBALANCE hint cho một số mục tiêu cân bằng output; trong phạm vi tài liệu Spark 3.5.7, hint này cần AQE. [Partitioning hints](https://spark.apache.org/docs/3.5.7/sql-ref-syntax-qry-select-hints.html#partitioning-hints).

Đừng thêm nhiều hint trái ý nhau rồi đoán chúng cộng tác theo thứ tự viết. Kiểm tra optimized/final plan và giữ ý định dễ giải thích.

## 7. Fixture lớn: giảm file nhỏ trong batch quét kiện hàng

### 7.1. Input và hợp đồng dữ liệu

Batch đọc snapshot `parcel_scan_s41` bất biến, chuẩn hóa schema và giữ các sự kiện đã được xác nhận hợp lệ.

| Dữ kiện | Giá trị |
|---|---|
| Output logic sau chuẩn hóa | 12.000.000 scan events |
| Grain | Một dòng trên mỗi `scan_id` duy nhất, không null |
| Các cột giữ | `scan_id, parcel_id, hub_id, scan_date, weight_gram` |
| `weight_gram` | Số nguyên gram, không null; tổng vừa kiểu số được dùng |
| Phạm vi ngày | 2026-09-10, 2026-09-11, 2026-09-12 |
| Transform trong đoạn khảo sát | Filter/project/biểu thức chuẩn hóa xác định; không có join/aggregate/shuffle khác |
| Layout của thử nghiệm chính | Parquet unpartitioned trong staging riêng cho từng run |
| Codec/options | Giữ nguyên ở các candidate |
| Record rollover | Không áp giới hạn làm tách file thêm trong thử nghiệm chính |

Đối chiếu nghiệp vụ:

| scan_date | Số dòng | SUM(weight_gram) |
|---|---:|---:|
| 2026-09-10 | 2.000.000 | 4.000.000.000 |
| 2026-09-11 | 2.000.000 | 4.200.000.000 |
| 2026-09-12 | 8.000.000 | 17.800.000.000 |
| Tổng | 12.000.000 | 26.000.000.000 |

Ngày 12 chiếm `8.000.000 / 12.000.000 = 66,67%` số dòng. Số file và tên part-file không nằm trong định danh nghiệp vụ; chúng được phép thay đổi khi tối ưu layout.

### 7.2. Baseline có nhiều file nhỏ và tail

Trước thay đổi, đoạn scan/chuẩn hóa có 384 execution partitions, dữ liệu phân bố không đều. Stage có thể dùng tối đa 48 task slot trong khoảng đo.

Baseline P0 ghi 384 data files đã commit, tổng 3.840 MiB Parquet trong fixture. Kích thước trung bình:

```text
3.840 / 384 = 10 MiB/file
```

Average không cho thấy toàn bộ phân bố: median file 8 MiB và file lớn nhất 120 MiB. Nhiều file nhỏ vẫn tồn tại đồng thời với vài task lớn.

Mục tiêu của đội vận hành trong tình huống này là:

- Giữ đúng toàn bộ scan events.
- Giảm nhiều file quá nhỏ.
- Thử file trung bình khoảng 80 MiB.
- Giữ wall time write/commit và task tail phù hợp.
- Không vượt tài nguyên hiện có chỉ để đạt một filecount đẹp.

80 MiB là target chọn cho fixture, không phải khuyến nghị chung cho mọi lakehouse.

### 7.3. Ước lượng candidate

Từ output đại diện:

```text
N_file_candidate = ceil(3.840 / 80) = 48
```

Với 48 slot, 48 task ghi cân đối có thể sử dụng một lượt slot đầy đủ ở bước ghi. Chưa biết upstream và bytes theo task có cân đối hay không.

Ba candidate độc lập:

```python
# normalized là cùng một logic DataFrame trong mỗi run.
p0 = normalized
c48 = normalized.coalesce(48)
r48 = normalized.repartition(48)
c1 = normalized.coalesce(1)
```

`c1` chỉ là phương án so sánh để thấy ảnh hưởng giảm mạnh; không cộng dồn thành `coalesce(48).repartition(48).coalesce(1)`.

### 7.4. Plan khái niệm

Để nhìn rõ tác động của hai API, **thử nghiệm chính tắt AQE** trong session lab. Không suy từ đó rằng production nên tắt AQE.

```text
P0:
Write Parquet
└─ Project/Filter/Normalize
   └─ Scan [384 input partitions]

C48:
Write Parquet
└─ Coalesce 48
   └─ Project/Filter/Normalize
      └─ Scan [384 parent partitions]

R48:
Write Parquet
└─ Exchange RoundRobinPartitioning(48)
   └─ Project/Filter/Normalize
      └─ Scan [384 input partitions]

C1:
Write Parquet
└─ Coalesce 1
   └─ Project/Filter/Normalize
      └─ Scan [384 parent partitions]
```

Với C48/C1 trong fixture, không có materialized boundary trước coalesce của đoạn này. Các parent partitions được xử lý trong số task coalesced ít hơn. Vì vậy, coalesce ảnh hưởng cả độ song song của đoạn scan/chuẩn hóa đang khảo sát.

Với R48, upstream có thể chạy 384 map tasks theo tài nguyên hiện có, rồi 48 downstream tasks đọc shuffle và ghi output. Điều này không làm tất cả 384 map tasks chạy đồng thời.

### 7.5. Kết quả runtime giả lập

Tất cả run dùng cùng snapshot, logic, tài nguyên 48 slot, sink/options và đích staging mới. Wall đo từ đầu action write đến write/commit trả thành công. Các kiểm tra correctness sau đó được đo riêng.

Không có failed/speculative attempts trong bảng. `MiB = 1.048.576 bytes`.

| Metric | P0 | C48 | R48 | C1 |
|---|---:|---:|---:|---:|
| Task của đoạn scan/chuẩn hóa khảo sát | 384 | 48 | 384 map tasks | 1 |
| Task ghi output | 384 | 48 | 48 | 1 |
| Shuffle written thêm bởi phương án | 0 | 0 | 5.120 MiB | 0 |
| Data files đã commit | 384 | 48 | 48 | 1 |
| Tổng file bytes, làm tròn cho fixture | 3.840 MiB | 3.840 MiB | 3.840 MiB | 3.840 MiB |
| Median file size | 8 MiB | 54 MiB | 79 MiB | 3.840 MiB |
| Max file size | 120 MiB | 420 MiB | 96 MiB | 3.840 MiB |
| Wall write/commit | 240 giây | 210 giây | 180 giây | 1.620 giây |

File bytes có thể thay đổi theo row grouping/compression khi chia lại. Fixture làm tròn tổng bằng nhau để tập trung vào phân chia; không phải quy luật mọi candidate luôn sinh cùng tổng bytes.

Các dữ kiện hỗ trợ:

- C48 giảm filecount mà không thêm shuffle, nhưng còn task/file lớn vì không tách lại dữ liệu đều.
- R48 trả thêm 5.120 MiB shuffle written nhưng giảm tail của trường hợp này; wall thấp hơn P0/C48.
- C1 không thêm shuffle nhưng làm mức song song quá thấp cho output này.
- C48 và R48 có cùng 48 file nhưng không có cùng phân bố kích thước hoặc wall time.

Không lấy 5.120 MiB shuffle so trực tiếp với 3.840 MiB Parquet để tính “dữ liệu bị nhân”. Chúng khác biểu diễn và ranh giới.

### 7.6. Đọc phép so sánh đúng phạm vi

So R48 với P0:

```text
Giảm filecount = (384 - 48) / 384 = 87,5%
Giảm wall      = (240 - 180) / 240 = 25%
Speedup        = 240 / 180 = 1,33 lần
```

R48 nhanh hơn C48 `(210 - 180) / 210 ≈ 14,29%` theo wall của cặp số đo đã cho. Chưa thể khái quát mọi workload cần giảm partition đều nên repartition.

C1 có một file nhưng wall `1.620 / 240 = 6,75 lần` baseline. Ít file nhất không phải phương án tốt nhất của fixture.

Một bộ số đo chưa mô tả p95 vận hành. Cần thực nghiệm lặp phù hợp với biến động môi trường và lưu cả run lỗi/retry. Không suy cloud bill từ phần trăm wall khi chưa biết usage và mô hình giá.

### 7.7. Đối chiếu dữ liệu sau ghi

Mọi candidate hợp lệ phải có:

- 12.000.000 scan_id, cùng tập định danh và tính duy nhất.
- Cùng giá trị các cột cho mỗi scan_id.
- Count và tổng weight theo từng ngày đúng bảng đầu.
- Schema/đơn vị/null policy đúng hợp đồng.
- Output đã commit hoàn chỉnh, không đọc cả file tạm của attempts.

Chỉ tổng 26.000.000.000 gram bằng nhau chưa chứng minh các dòng giống nhau. Với dữ liệu lớn, thực hiện đối chiếu sai khác theo khóa bằng cách phân tán phù hợp.

Repartition có thể thay thứ tự, partition ID và file chứa từng dòng. Không kiểm thử tính đúng bằng thứ tự collect chưa có orderBy hoặc bằng tên part-file.

## 8. Biến thể layout theo ngày: 48 partition không có nghĩa 48 file

Biến thể này vẫn dùng cùng logical output, nhưng sink được đổi thành `partitionBy("scan_date")`. Vì thay layout, kết quả runtime không được cộng vào hoặc coi là cùng thí nghiệm unpartitioned ở phần 7.

### 8.1. Hash chỉ theo ngày

```python
by_date = normalized.repartition(48, "scan_date")
by_date.write.partitionBy("scan_date").parquet(output_path)
```

Chỉ có ba giá trị ngày. Trong biến thể fixture, chúng hash vào ba bucket khác nhau, nên chỉ ba partition không rỗng trước write.

Ngày nóng có tám triệu rows dồn vào một partition. Nếu mỗi task ghi một file cho mỗi ngày và không có rollover, fixture tạo ba file, trong đó file ngày nóng rất lớn.

Phân bố file bytes giả lập:

| scan_date | Filecount | Tổng bytes |
|---|---:|---:|
| 2026-09-10 | 1 | 640 MiB |
| 2026-09-11 | 1 | 640 MiB |
| 2026-09-12 | 1 | 2.560 MiB |

Tổng vẫn 3.840 MiB. Gọi repartition(48, scan_date) không làm mỗi ngày có 16 file.

### 8.2. Repartition theo số lượng, rồi partitionBy ngày

```python
spread = normalized.repartition(48)
spread.write.partitionBy("scan_date").parquet(output_path)
```

Giả sử trong fixture mỗi trong 48 task đều gặp đủ ba ngày, writer tạo một file trên mỗi cặp task/ngày, không rollover:

```text
48 task × 3 ngày = 144 data files
```

Mỗi ngày có 48 file. Trung bình các nhóm:

- Ngày 10: `640 / 48 ≈ 13,33 MiB/file`.
- Ngày 11: cũng khoảng `13,33 MiB/file`.
- Ngày 12: `2.560 / 48 ≈ 53,33 MiB/file`.

Đây là kết quả theo giả định mỗi task gặp mọi ngày, không phải filecount bảo đảm cho mọi input.

Trong mô hình một file trên mỗi cặp task/storage-partition không rỗng:

```text
filecount = số cặp (task, giá trị storage partition) có dữ liệu
```

Không phải cứ 48 execution partitions là 48 output files.

### 8.3. Chia một ngày thành nhiều nhóm công việc

Nếu cần giữ storage layout theo ngày nhưng phân tán ngày nóng, có thể thử thêm một khóa phụ ổn định để chia công việc:

```python
from pyspark.sql import functions as F

prepared = normalized.withColumn(
    "_write_group",
    F.pmod(F.xxhash64("scan_id"), F.lit(16))
)

candidate = (
    prepared
    .repartition(48, "scan_date", "_write_group")
    .drop("_write_group")
)

candidate.write.partitionBy("scan_date").parquet(output_path)
```

Đây là phân phối phục vụ write, không thay scan_id hay thêm cột nghiệp vụ vào output. Không partitionBy _write_group nếu hợp đồng storage chỉ yêu cầu scan_date.

Các giới hạn cần hiểu:

- 16 nhóm phụ không có nghĩa chính xác 16 file mỗi ngày.
- Bộ khóa có thể hash collision vào cùng execution partition.
- Một task có thể nhận nhiều bộ khóa/ngày và writer vẫn có quy tắc riêng.
- Hash chia rows không bảo đảm bytes và CPU bằng nhau.
- Dùng 16 cho mọi ngày có thể tạo nhiều file nhỏ ở ngày ít dữ liệu.

Số nhóm cần có căn cứ từ quy mô từng ngày và thử nghiệm. Với table format có cơ chế phân bố/write riêng, sử dụng khả năng phù hợp của connector và xác nhận kết quả thay vì áp một công thức filecount chung.

### 8.4. Layout là cam kết với reader tiếp theo

PartitionBy theo scan_id có cardinality hàng triệu thường tạo layout khó quản lý. Partition theo ngày cũng cần xem query pruning và phân bố theo ngày.

Đánh giá cùng nhau:

```text
chi phí ghi hiện tại
+ metadata/filecount
+ pruning và công việc đọc sau
+ compaction/maintenance
+ khả năng retry/commit
```

Không chỉ tối ưu số file toàn batch rồi bỏ qua một thư mục nóng chứa file khổng lồ hoặc nhiều thư mục rất nhỏ.


## 9. Lab PySpark: quan sát số partition và bảo toàn dữ liệu

### 9.1. Input nhỏ, xác định đầy đủ

Lab có 24 dòng:

```text
scan_id      = 1..24
weight_gram  = scan_id × 100
scan_date:
  scan_id 1..18  → 2026-09-12
  scan_id 19..21 → 2026-09-10
  scan_id 22..24 → 2026-09-11
```

Tổng weight là:

```text
(1 + 2 + ... + 24) × 100 = 300 × 100 = 30.000 gram
```

| Ngày | Số dòng | Tổng gram |
|---|---:|---:|
| 2026-09-10 | 3 | 6.000 |
| 2026-09-11 | 3 | 6.900 |
| 2026-09-12 | 18 | 17.100 |

Đây là bộ dữ liệu độc lập với fixture 12 triệu dòng. Nó dùng để học API và đọc phân bố, không đo performance thực tế.

### 9.2. Code hoàn chỉnh, không ghi file

Chạy trong process PySpark classic lab có Java/Spark tương thích. `local[2]` và tắt AQE chỉ giúp quan sát ranh giới partition rõ hơn. Không dùng DataFrame.rdd trong môi trường chỉ hỗ trợ Spark Connect rồi kỳ vọng API giống classic.

```python
from datetime import date

from pyspark.sql import SparkSession, functions as F

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("lesson-repartition-coalesce")
    .config("spark.sql.adaptive.enabled", "false")
    .config("spark.sql.shuffle.partitions", "12")
    .getOrCreate()
)

base = (
    spark.range(0, 24, 1, numPartitions=6)
    .select(
        (F.col("id") + 1).alias("scan_id"),
        F.to_date(
            F.when(F.col("id") < 18, F.lit("2026-09-12"))
             .when(F.col("id") < 21, F.lit("2026-09-10"))
             .otherwise(F.lit("2026-09-11"))
        ).alias("scan_date"),
        ((F.col("id") + 1) * 100).alias("weight_gram"),
    )
)

cases = [
    ("base_6", base),
    ("coalesce_3", base.coalesce(3)),
    ("repartition_3", base.repartition(3)),
    ("coalesce_12", base.coalesce(12)),
    ("repartition_12", base.repartition(12)),
    ("hash_date_12", base.repartition(12, "scan_date")),
]


def partition_summary(partition_id, iterator):
    count = 0
    total_gram = 0
    dates = set()

    for row in iterator:
        count += 1
        total_gram += row["weight_gram"]
        dates.add(row["scan_date"].isoformat())

    # Một record nhỏ trên mỗi partition, kể cả partition rỗng.
    yield (partition_id, count, total_gram, sorted(dates))


expected = [
    (
        scan_id,
        date(2026, 9, 12) if scan_id <= 18
        else date(2026, 9, 10) if scan_id <= 21
        else date(2026, 9, 11),
        scan_id * 100,
    )
    for scan_id in range(1, 25)
]

for name, frame in cases:
    print("\nCASE:", name)
    print("Partitions at this boundary:", frame.rdd.getNumPartitions())
    frame.explain(mode="formatted")

    # collect ở đây chỉ nhận tối đa 12 summary records.
    stats = sorted(
        frame.rdd.mapPartitionsWithIndex(partition_summary).collect()
    )
    print("partition_id, rows, gram, dates:", stats)
    print("nonempty:", sum(1 for item in stats if item[1] > 0))

    assert sum(item[1] for item in stats) == 24
    assert sum(item[2] for item in stats) == 30000

    # Action riêng, chỉ 24 dòng hữu hạn để đối chiếu multiset.
    actual = sorted(
        (row["scan_id"], row["scan_date"], row["weight_gram"])
        for row in frame.collect()
    )
    assert actual == expected

# Sau filter rất chọn lọc, dữ liệu còn ở vài parent partitions.
selected = base.where(F.col("scan_id") % 8 == 0)
selected_small = selected.coalesce(2)

selected_rows = sorted(
    (row["scan_id"], row["weight_gram"])
    for row in selected_small.collect()
)
assert selected_rows == [(8, 800), (16, 1600), (24, 2400)]
print("Selected rows:", selected_rows)
print("Selected gram:", sum(row[1] for row in selected_rows))
```

Code được cung cấp để tự chạy; bài không tuyên bố đã xác minh output text plan trên một installation cụ thể. Cấu hình và cách in node có thể khác giữa phiên bản.

### 9.3. Điều cần thấy và điều không nên giả định

Ở phạm vi lab đã tắt AQE:

| Case | Số partition tại ranh giới mong đợi | Đặc điểm |
|---|---:|---|
| base_6 | 6 | Input range đã chia sáu |
| coalesce_3 | 3 | Gộp, không thêm shuffle của chính coalesce |
| repartition_3 | 3 | Exchange chia lại |
| coalesce_12 | 6 | Không tăng từ 6 lên 12 |
| repartition_12 | 12 | Có thể tăng số lượng |
| hash_date_12 | 12 | Tối đa ba partition không rỗng do chỉ ba ngày |

Không yêu cầu các partition ID có dữ liệu phải trùng một bảng ID viết sẵn. Hash collision và cách phân phối là lý do quan sát actual stats.

`partition_summary` phát một summary cho cả partition rỗng, nên `len(stats)` có thể lớn hơn số partition không rỗng. Nếu chỉ groupBy `spark_partition_id()` trên rows, partition rỗng không phát dòng và sẽ không hiện trong kết quả.

Không dùng rows/partition đo được ở một action để gắn chắc từng row vào partition ID của mọi action sau. Partition ID là thông tin thực thi, không phải business key.

### 9.4. Kiểm tra bảo toàn dữ liệu

Tất cả case của input đầy đủ phải giữ 24 rows, 30.000 gram và cùng từng bộ giá trị. Thứ tự dòng và cách nhóm partition có thể thay đổi.

Filter cuối chỉ giữ scan IDs 8, 16, 24. Tổng còn `800 + 1.600 + 2.400 = 4.800 gram`. Coalesce không tạo ra việc giảm 24 xuống ba rows; predicate mới là nguyên nhân.

Lab dùng nhiều action để quan sát. Nó không phải cách benchmark tốc độ giữa API: mỗi action có thể chạy lại lineage, chịu JIT/cache và chi phí khởi động khác nhau.

### 9.5. Nếu muốn tự khảo sát file output

Phần code trên không ghi file. Khi tự làm lab write, dùng các đích staging riêng cho từng candidate và giữ cùng format/codec/options.

Ghi unpartitioned và partitionBy ngày là hai thí nghiệm khác nhau. Với mỗi thí nghiệm, thu:

```text
full plan/action/execution
số task ghi và attempts
data files đã commit
file size min/p50/p95/max và tổng bytes
filecount/bytes theo storage partition
đối chiếu rows/keys/values sau đọc lại
wall time của write và commit
```

Không chỉ xem getNumPartitions rồi báo filecount. Đọc output đã commit bằng phương pháp phù hợp với connector, bỏ marker/tạm khỏi phép đếm.

## 10. Quy trình điều chỉnh trong một pipeline thật

### 10.1. Bắt đầu từ mục tiêu cụ thể

Các mục tiêu khác nhau dẫn đến vị trí thay đổi khác nhau:

| Vấn đề | Câu hỏi đầu tiên |
|---|---|
| Scan có rất nhiều task nhỏ | Input layout/file scan configuration có phù hợp không? |
| Transform nặng nhưng chỉ có ít task | Có ranh giới repartition trước transform cần thiết không? |
| Shuffle join/aggregate có task lệch | Khóa/phân bố/runtime AQE ra sao? |
| Output nhiều file nhỏ | Có bao nhiêu writer tasks chạm từng storage partition? |
| Một task cuối kéo dài | Có coalesce quá mạnh hoặc một hot key không? |
| Muốn giữ một nhóm dữ liệu cùng nơi | Cần partition theo khóa nào, ở ranh giới nào? |

Không sửa tất cả bằng `coalesce(1)` hoặc tăng shuffle.partitions toàn cục.

### 10.2. Đọc plan và lineage trước khi chọn vị trí

Tìm scan, filter, Exchange, join, aggregate, coalesce và write. Đánh dấu ranh giới đã materialize nếu có.

Một số tình huống:

```text
scan → filter rất mạnh → write nhỏ
  có thể thử coalesce trước write, nhưng xem ảnh hưởng upstream

scan ít partition → transform CPU nặng → write
  muốn tăng song song transform thì repartition phải nằm trước đoạn cần chia

scan → transform nặng → repartition → write
  repartition sau transform không làm transform trước đó nhanh lại

scan → shuffle aggregate → coalesce → write
  mức song song map stage và downstream coalesced stage là hai phạm vi
```

Nếu đặt repartition trước filter rất chọn lọc, có thể shuffle nhiều dữ liệu rồi mới bỏ đi. Nếu đặt sau một transform nặng đang chạy ít task, lại quá muộn để hỗ trợ transform đó. Vị trí cần theo bottleneck thực.

### 10.3. Lấy phân bố và byte unit đúng

Tối thiểu cần:

- Số partition đang xét, số partition không rỗng.
- Rows và bytes theo task hoặc nhóm.
- Task duration distribution và các task lớn nhất.
- Shuffle read/write, spill, GC theo scope.
- Filecount và file bytes đã commit.
- Số core/task slot thực sự dùng được.
- Input/schema/codec và cấu hình có liên quan.

Bytes ở input file nén, shuffle và file output khác nhau. Nếu dùng target file nén để tính candidate N, ghi rõ nguồn của D/T; nếu dùng target shuffle data, đừng gọi nó là file size.

Để tính file average, lấy tổng data file bytes chia số data files đúng scope. Không lấy tổng output cả table chia filecount chỉ của ngày nóng.

### 10.4. Chọn một thay đổi có thể giải thích

Một giả thuyết tốt cho fixture phần 7:

> P0 có nhiều file nhỏ và một số parent partitions lệch. R48 thêm shuffle để chia lại trước write; nếu giảm tail đủ lớn, wall write/commit có thể giảm dù phải ghi/đọc shuffle.

Giả thuyết cho C48 khác:

> Nếu dữ liệu sau filter còn nhỏ và không quá lệch, gộp về 48 có thể giảm task/file overhead mà không thêm shuffle; cần kiểm tra việc giảm song song upstream.

Không đồng thời đổi N, codec, input layout, số executor và sink rồi quy lợi ích cho repartition. Nếu cần thay đổi nhiều yếu tố trong một phương án sản phẩm, ghi rõ đó là phương án tổng hợp và không gán cơ chế riêng khi chưa có bằng chứng.

### 10.5. Benchmark cùng action, cùng ranh giới thời gian

Giữ cùng snapshot/cutoff, query logic, runtime/connector, tài nguyên, sink/options và trạng thái cache đã xác định. Dùng output path riêng cho từng run hoặc cơ chế staging phù hợp.

Đo end-to-end action cần tối ưu. Nếu pipeline vận hành ghi bảng, count không thay thế full write: projection, encode, file handling và commit có thể khác.

Ghi cả run thất bại, task retry và executor loss. Cặp run có external contention cần được chú thích; không chọn riêng baseline chậm nhất và candidate nhanh nhất.

Khi dùng cache để thử riêng write, công bố đó là benchmark write từ cache. Không bỏ thời gian tạo cache khỏi candidate rồi so với baseline đọc nguồn đầy đủ.

### 10.6. Chấp nhận candidate qua ba nhóm bằng chứng

1. **Dữ liệu:** cùng hợp đồng rows/keys/values, null/unit và output hoàn tất.
2. **Thực thi:** plan/task distribution đúng cơ chế dự đoán, không chỉ tên API.
3. **Vận hành:** wall, memory/spill, file layout, retry và chi phí maintenance phù hợp.

Một candidate có ít file hơn nhưng một file quá lớn, task không đáp ứng SLA hoặc đọc sau tệ hơn có thể chưa đạt mục tiêu.

Với table format có transaction/compaction hoặc tối ưu write, đo tác động trong đúng stack. Repartition trước write có thể trùng hoặc xung đột với distribution của connector; không thêm Exchange theo thói quen.

### 10.7. Giữ giả định tăng trưởng trong quyết định

Một batch 100 MiB có thể coalesce ít partition; cùng logic với batch 20 GiB có thể cần phương án khác.

Nếu chọn N từ output size, ghi cách ước lượng và cách xử lý ngày tăng đột biến. Một số ít batch đại diện không chứng minh không bao giờ skew.

Không coi số partition là metadata nghiệp vụ bất biến. N có thể thay khi nguồn, schema, payload, codec, phần cứng hoặc downstream thay đổi.

## 11. Những hiểu lầm cần nhận diện

| Hiểu lầm | Cách diễn giải đúng |
|---|---|
| Coalesce không shuffle nên luôn nhanh hơn | Nó có thể giảm song song và giữ skew; đo toàn action |
| Repartition giảm số lượng thì không cần shuffle | Repartition thường chia lại qua shuffle cả khi giảm |
| Coalesce tăng được parallelism như repartition | Coalesce không dùng để tăng số partition |
| 48 partition nghĩa 48 executor | Một partition được xử lý bằng task theo stage/tài nguyên |
| Hash theo ngày giúp mỗi ngày chia đều 48 phần | Cùng ngày vẫn về cùng hash bucket của khóa đó |
| Repartition(N) bảo đảm mỗi partition bằng bytes | Cần đo row width, phân bố và task runtime |
| PartitionBy tạo đúng một file mỗi ngày | Nhiều task/rollover có thể tạo nhiều file |
| maxRecordsPerFile giới hạn file đúng số MiB | Nó giới hạn record, không bảo đảm bytes |
| Bật AQE thì mọi explicit N đều bị bỏ | Rule áp dụng theo version/origin/operator; đọc final plan |
| Coalesce(1) là cách chuẩn để xuất mọi bảng | Chỉ phù hợp khi quy mô và hợp đồng artifact cho phép |

Các thao tác phân vùng còn có thể làm lộ phụ thuộc sai vào thứ tự hoặc partition ID. Nếu pipeline dùng một ID được tạo từ cách chia partition như định danh nghiệp vụ ổn định, cần xác định lại hợp đồng đó; repartition không có nhiệm vụ giữ các ID thực thi giống nhau.

## 12. Bài tập tự làm

Dùng fixture lớn phần 7 cho bài 1–5 và 8; input nhỏ phần 9 cho bài 6. Bài 7 có dữ kiện riêng. Các biến thể trong đề độc lập.

### Bài 1 — Phân biệt bốn số lượng

Một execution có 384 input partitions, tại một stage chỉ có 48 slot, trước write coalesce về 24; writer partitionBy ba ngày. Một đồng nghiệp kết luận “24 partition nghĩa 24 executor và 24 file”.

Chỉ ra hai suy luận sai. Cần thêm dữ kiện gì để tính filecount?

### Bài 2 — Chọn API

Chọn thao tác đầu tiên để thử, kèm một giới hạn cần kiểm tra:

1. DataFrame tám partition, muốn tăng task cho transform phía sau lên khoảng 64.
2. Filter để lại output nhỏ trên hàng trăm partition tương đối cân đối, muốn giảm xuống 16 trước ghi.
3. Có 200 partition nhưng bytes lệch rất mạnh, muốn giảm số lượng và phân phối lại.
4. Muốn cùng hub_id về cùng partition cho bước tiếp theo.

Vì sao không dùng một lời gọi coalesce cho tất cả bốn?

### Bài 3 — Kích thước và cải thiện

Từ fixture:

1. Tính average file của P0.
2. Tính candidate N với target 80 MiB.
3. Tính mức giảm filecount và wall của R48 so P0.
4. Tính C1 chậm gấp mấy lần P0.
5. Vì sao 5.120 MiB shuffle không mâu thuẫn với output Parquet 3.840 MiB?

### Bài 4 — Vị trí coalesce

Một pipeline chưa materialize:

```text
scan 384 parent partitions → chuẩn hóa CPU nặng → coalesce(1) → write
```

Một pipeline khác có shuffle boundary trước coalesce:

```text
scan/map nhiều task → shuffle → coalesce(1) → write
```

Điều gì có thể khác về độ song song upstream? Có thể nói mọi stage của cả hai pipeline đều có một task không?

### Bài 5 — Layout theo ngày

Dùng biến thể phần 8:

1. Repartition(48, scan_date) có ba ngày và ba hash bucket không rỗng trong fixture. Số ngày nóng được chia thành bao nhiêu partition ở boundary đó?
2. Repartition(48) rồi partitionBy ngày, mỗi task gặp đủ ba ngày, không rollover: có bao nhiêu file?
3. Average file của ngày nóng nếu ngày đó 2.560 MiB và có 48 file?
4. Thêm khóa phụ 16 nhóm có bảo đảm 16 file mỗi ngày không?

### Bài 6 — Bảo toàn dữ liệu trong lab

Trên 24 dòng phần 9:

1. Tổng weight và số dòng theo từng ngày là gì?
2. Base sáu partition gọi coalesce(12) có tăng lên 12 không?
3. Repartition(12, scan_date) có thể có bao nhiêu partition không rỗng tối đa?
4. Sau filter scan_id chia hết cho tám rồi coalesce(2), còn IDs nào và tổng gram?
5. Có thể lấy partition_id làm khóa nghiệp vụ ổn định qua mọi case không?

### Bài 7 — Rollover theo record

Một file writer đơn giản nhận bốn task không rỗng, mỗi task có đúng 300.000 rows, không partitionBy và không retry. Giới hạn là 100.000 records/file; giả sử writer tạo file theo giới hạn này, không có cơ chế chia thêm khác.

Tính số file. Có đủ dữ liệu để tính mỗi file bao nhiêu MiB không? Nếu task có cùng record count nhưng payload string khác độ dài, điều gì có thể xảy ra?

### Bài 8 — Đọc bằng chứng và chọn kết luận

Một candidate R48 giữ 12 triệu rows và tổng 26 tỷ gram, nhưng chưa đối chiếu theo scan_id/ngày. Nó có 48 file và wall 180 giây trong một run.

1. Đã đủ kết luận mọi dòng đúng chưa?
2. Đã đủ kết luận p95 production là 180 giây chưa?
3. Nếu count chạy nhanh hơn nhưng write chậm hơn, metric nào quyết định mục tiêu của fixture?
4. Nêu hai bằng chứng tiếp theo nên lấy trước khi chấp nhận.

## 13. Hướng dẫn tự đối chiếu

### Bài 1

Số execution partitions không phải số executor. Task được scheduler phân công theo tài nguyên; 24 partition không yêu cầu 24 executor.

Filecount còn phụ thuộc các cặp task/ngày không rỗng, writer, rollover và commit. Cần biết task nào gặp ngày nào và quy tắc tạo file; chỉ biết có ba ngày chưa đủ.

Trong mô hình một file trên mỗi cặp task/ngày, không rollover, số file là số cặp không rỗng. Nếu đủ cả ba ngày ở mỗi trong 24 task, số file là 72; đó là dữ kiện bổ sung, không có sẵn trong đề ban đầu.

### Bài 2

1. Thử repartition(64) trước transform cần thêm song song. Xem chi phí shuffle và khả năng đọc nguồn; không bảo đảm bước trước boundary được chia thêm.
2. Thử coalesce(16), nhưng xem phân bố và tác động lên upstream chưa materialize.
3. Thử repartition với N candidate hợp lý, đo bytes/task/tail sau chia lại; coalesce không tự tách parent quá lớn.
4. Thử repartition(N, hub_id) nếu đúng nhu cầu distribution; kiểm tra hot hub và yêu cầu toán tử sau.

Coalesce không tăng số partition, không phân phối theo khóa tùy ý và không cân lại từng dòng qua shuffle.

### Bài 3

```text
P0 average     = 3.840 / 384 = 10 MiB/file
N candidate    = ceil(3.840 / 80) = 48
Giảm filecount = (384 - 48) / 384 = 87,5%
Giảm wall      = (240 - 180) / 240 = 25%
C1/P0 wall     = 1.620 / 240 = 6,75 lần
```

Shuffle bytes và Parquet output dùng biểu diễn/codec/ranh giới khác nhau. Không cần bằng nhau và chênh lệch không chứng minh mất hoặc nhân dòng. Kiểm tra dữ liệu bằng hợp đồng rows/keys/values.

### Bài 4

Ở pipeline đầu, coalesce mạnh có thể làm đoạn narrow scan/chuẩn hóa chạy với ít task, vì chưa có materialized boundary tách nó.

Ở pipeline sau, map stage trước shuffle giữ mức song song của nó; coalesce ảnh hưởng phần đọc shuffle/downstream. Không thể nói mọi stage đều một task.

Cần đọc physical plan, stage mapping và task counts thực tế. Nếu muốn so một phương án giữ upstream song song bằng repartition/cache, đưa toàn bộ chi phí thêm vào phép đo.

### Bài 5

Ngày nóng vẫn vào một hash bucket ở boundary chỉ theo scan_date. Nó không được tách thành 16 hay 48 partition chỉ nhờ tăng N.

Nếu mỗi trong 48 task gặp cả ba ngày và mỗi cặp tạo một file:

```text
48 × 3 = 144 files
```

Ngày nóng average `2.560 / 48 ≈ 53,33 MiB/file`.

Khóa phụ 16 nhóm không bảo đảm 16 file/ngày do hash collision, nhiều bộ khóa trên một task và writer behavior. Cần quan sát filecount/bytes theo ngày sau commit.

### Bài 6

Có 24 dòng và tổng 30.000 gram:

| Ngày | Rows | Gram |
|---|---:|---:|
| 2026-09-10 | 3 | 6.000 |
| 2026-09-11 | 3 | 6.900 |
| 2026-09-12 | 18 | 17.100 |

Coalesce(12) không tăng base sáu partition lên 12. Hash theo ba ngày có tối đa ba partition không rỗng, có thể ít hơn nếu collision.

Filter giữ 8, 16, 24; tổng 4.800 gram. Predicate giảm số dòng, coalesce chỉ gộp cách chia.

Partition_id không phải khóa nghiệp vụ ổn định. Giữ scan_id và đối chiếu giá trị theo nó, không theo task/file chứa dòng.

### Bài 7

Mỗi task tạo `300.000 / 100.000 = 3` file, tổng `4 × 3 = 12` file theo các giả định đã cho.

Chưa biết schema, độ dài giá trị, encoding/codec và bytes thực, nên chưa tính MiB/file. Cùng số records nhưng string rộng/nén khác có thể tạo file bytes khác nhau.

Không diễn giải maxRecordsPerFile là target bytes hoặc quy tắc phân chia execution partitions.

### Bài 8

Chưa đủ chứng minh mọi dòng đúng: dữ liệu có thể bị gắn sai giá trị/nhóm hoặc mất và lặp dòng theo cách bù tổng. Cần đối chiếu tập scan_id, uniqueness và giá trị, gồm summary theo ngày.

Một run không chứng minh p95 production. Cần các lần đo và workload đại diện, cùng ghi biến động/attempts.

Mục tiêu fixture là wall write/commit và layout output với correctness. Count là action khác và không thay thế việc đo write.

Bằng chứng tiếp theo có thể gồm:

- Đối chiếu theo scan_id/ngày và đọc output đã commit.
- Final plan, task/bytes distribution, tail và spill.
- File size distribution theo đúng layout.
- Các run lặp với input/tài nguyên/cache được mô tả.

Chọn số lần và tình huống đo theo biến động thực, không coi một con số cố định luôn đủ.

## 14. Ghi lại quyết định theo ranh giới thực thi

Một ghi chú tuning ngắn có thể giữ đủ:

```text
Input snapshot và phạm vi:
Grain/keys/đơn vị cần bảo toàn:
Bottleneck hoặc mục tiêu layout:
Boundary cần thay đổi:
N hiện tại / nonempty / distribution:
Nguồn size estimate và đơn vị:
Task slots thực dùng được:
Candidate API + N + cột, vị trí trong lineage:
AQE/config/runtime/connector:
Initial/final plan và task mapping:
Action/sink và ranh giới wall:
Data files đã commit, bytes và distribution:
Correctness:
Kết quả, trade-off và giới hạn:
Điều kiện cần xem lại khi dữ liệu tăng:
```

Với fixture, R48 hữu ích vì chia lại dữ liệu trước write, giảm tail và giảm file nhỏ trong scope đã đo. Với output nhỏ/cân đối khác, coalesce có thể đủ và tránh chi phí shuffle. Quyết định dựa trên ranh giới, phân bố và action cụ thể sẽ bền hơn một quy tắc “luôn repartition” hoặc “luôn coalesce”.
