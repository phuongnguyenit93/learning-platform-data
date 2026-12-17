# Lựa chọn broadcast join và chiến lược join phù hợp

## 1. Chọn join để giảm công việc mà vẫn giữ đúng dữ liệu

Một bảng nhỏ đứng cạnh bảng lớn thường gợi ý broadcast join. Tuy nhiên, kích thước file trên object storage, số dòng của bảng và kích thước cấu trúc tra cứu trong executor là ba đại lượng khác nhau.

Broadcast có thể tránh shuffle nhánh lớn cho một phép join. Nó cũng tạo chi phí thu thập, xây dựng và phân phối nhánh nhỏ; khi nhánh đó tăng hoặc nhiều query chạy đồng thời, memory của driver/executor có thể trở thành giới hạn.

Để chọn có căn cứ, cần trả lời theo thứ tự:

1. Join phải giữ/lọc/nhân dòng theo hợp đồng nào?
2. Điều kiện có khóa bằng nhau để dùng hash hoặc sort-merge không?
3. Nhánh nào được phép làm build side?
4. Kích thước sau filter/project có phù hợp trên từng executor không?
5. Planner có statistics, hint và cấu hình gì?
6. Plan cuối cùng và runtime có xác nhận lợi ích không?

Bài dùng một pipeline telemetry giả lập: dữ liệu cảm biến được gắn thông tin trạm từ registry. Đây là bước biến đổi thường gặp khi xây dựng bảng phân tích trong kho dữ liệu hoặc lakehouse.

Các fixture và số đo trong bài là dữ liệu học tập, không phải benchmark đo trên cluster thật. Code PySpark được cung cấp để tự chạy trong môi trường lab; không có thao tác ghi bảng vận hành.

## 2. Chốt ngữ nghĩa trước khi so thuật toán

### 2.1. Join type quyết định điều gì phải được giữ

Giả sử `readings` là các lần đo và `registry` ánh xạ device_id sang site.

| Nhu cầu | Join phù hợp về ý nghĩa |
|---|---|
| Gắn site, giữ cả reading chưa tìm được thiết bị | Left outer từ readings sang registry |
| Chỉ giữ reading có thiết bị tồn tại | Inner hoặc left semi tùy output cần |
| Chỉ cần biết reading có match, không cần cột registry | Left semi |
| Tìm reading không có match để xử lý chất lượng | Left anti |
| Đối soát cả thiết bị không có reading và reading không có registry | Có thể cần full outer |
| So sánh mọi cặp theo yêu cầu rõ ràng | Cross join, với quy mô được kiểm soát |

Inner join trả các cặp khớp; left outer giữ nhánh trái khi không khớp và bổ sung null ở nhánh phải. Semi/anti trả các dòng của nhánh trái theo điều kiện có/không có match. [Ngữ nghĩa các loại JOIN](https://spark.apache.org/docs/3.5.7/sql-ref-syntax-qry-select-join.html).

Nếu cần giữ reading chưa có registry, đổi left join thành inner để chạy nhanh đã thay hợp đồng. Việc mất các reading này có thể làm dashboard chất lượng đẹp hơn nhưng che đi dữ liệu cần xử lý.

### 2.2. Cardinality thường quan trọng hơn tên thuật toán

Với equi-join theo khóa không null, gọi:

- `L(k)` là số dòng nhánh trái có khóa k.
- `R(k)` là số dòng nhánh phải có khóa k.

Số dòng inner join do khóa k tạo ra là:

```text
L(k) × R(k)
```

Với left outer, khóa không có match vẫn tạo một output cho mỗi dòng trái. Nếu mỗi khóa registry có tối đa một dòng, số output bằng số reading. Nếu registry có nhiều phiên bản cho cùng khóa mà query không chọn phiên bản, left join có thể nhân dòng.

Ví dụ ba reading của device D7 gặp hai registry rows của D7 sẽ tạo sáu join rows. Broadcast hash join và sort-merge join đều phải giữ các match hợp lệ đó. Không có thuật toán nào được phép tự bỏ match chỉ để giảm công việc.

Dùng `dropDuplicates("device_id")` mà không có quy tắc chọn phiên bản có thể loại dữ liệu tùy ý. Nếu bảng là SCD, cần khóa/điều kiện hiệu lực hoặc snapshot hiện hành đã xác định; đó là quyết định nghiệp vụ trước khi tối ưu.

### 2.3. Null và khóa ghép

Theo phép so sánh `=`, null không khớp với null. Spark cung cấp toán tử null-safe `<=>` khi hợp đồng yêu cầu null khớp null. [Null semantics của Spark SQL](https://spark.apache.org/docs/3.5.7/sql-ref-null-semantics.html#comparison-operators).

Trong pipeline telemetry, device_id null có nghĩa “chưa có định danh”. Bài dùng `=` và giữ reading đó như unmatched qua left join; không tự gắn vào một registry row có khóa null.

Nếu khóa thực là `(tenant_id, device_id)`, chỉ join device_id có thể ghép dữ liệu của hai tenant. Hashing một khóa sai nhanh hơn không làm output đúng hơn.

Kiểm tra schema và chuẩn hóa khóa theo hợp đồng. Một cast, lower/trim hoặc UDF tùy ý có thể đổi định nghĩa bằng nhau, làm mất match hoặc gây nhiều match. Không coi đó chỉ là mẹo hiệu năng.

### 2.4. Filter trong ON và WHERE không luôn tương đương

Hai query sau trả lời hai câu hỏi khác nhau:

```sql
-- Giữ mọi reading; chỉ dùng registry đang được bật để bổ sung thông tin.
SELECT r.reading_id, d.site
FROM readings r
LEFT JOIN registry d
  ON r.device_id = d.device_id
 AND d.enabled = TRUE;
```

```sql
-- Sau left join, chỉ giữ output có d.enabled = TRUE.
SELECT r.reading_id, d.site
FROM readings r
LEFT JOIN registry d
  ON r.device_id = d.device_id
WHERE d.enabled = TRUE;
```

Ở query thứ hai, unmatched có d.enabled null và không vượt qua WHERE. Các thiết bị disabled cũng bị bỏ.

Trong fixture chính của bài, registry đã là snapshot đúng phạm vi và không có điều kiện enabled. Không chuyển filter qua ranh giới outer join chỉ để làm nhánh broadcast nhỏ mà chưa xác minh ngữ nghĩa.

## 3. Các chiến lược join đang đánh đổi điều gì?

### 3.1. Broadcast hash join: phân phối nhánh build, probe nhánh còn lại

Với khóa bằng nhau, một nhánh nhỏ được chuyển thành quan hệ tra cứu và phân phối tới executor cần dùng. Các task của nhánh streamed/probe dò khóa mà không cần phân vùng lại nhánh lớn chỉ để đồng vị trí các khóa của phép join đó.

Sơ đồ khái niệm:

```text
registry nhỏ → thu thập/xây dựng → broadcast → executor A/B/C
                                                   ↑
readings partition 1/2/3 → task probe trên các executor
```

Hai vai trò:

- Build side: nhánh được dùng để xây cấu trúc tra cứu.
- Streamed/probe side: dòng đi qua và tìm match trong cấu trúc đó.

Trong left outer `readings LEFT JOIN registry` dùng broadcast hash, registry là nhánh build phù hợp trong Spark 3.5.7. Không mặc định “bên nào ít dòng hơn thì được build” cho mọi join type.

Broadcast không bảo đảm toàn query không có shuffle. Trước join có thể có deduplicate/repartition; sau join có thể aggregate, window hoặc ghi theo phân bố khác.

### 3.2. Sort-merge join: đưa cùng khóa về cùng nơi rồi merge

Với equi-join và khóa phù hợp để sắp xếp, plan thường cần:

```text
trái  → Exchange theo khóa → Sort ─┐
                                   ├→ SortMergeJoin
phải  → Exchange theo khóa → Sort ─┘
```

Nếu phân bố/thứ tự đã được đáp ứng hoặc có reuse, một số công việc có thể không cần tạo lại. Đọc plan thực thay vì mặc định lúc nào cũng có đủ hai shuffle mới.

Sort-merge thường là candidate hợp lý khi cả hai nhánh lớn đến mức không phù hợp broadcast. Chi phí gồm di chuyển dữ liệu và sort; phân vùng lệch có thể tạo task đuôi dài.

Không kết luận sort-merge sai chỉ vì nhìn thấy Sort. Với hai bảng lớn, nó có thể là lựa chọn vận hành ổn định hơn broadcast nhánh vượt ngân sách memory.

### 3.3. Shuffled hash join: build theo partition

Shuffled hash đưa dữ liệu về các partition tương ứng rồi xây hash structure cho build side tại từng partition. Khác với broadcast hash, không yêu cầu mọi executor giữ toàn bộ nhánh nhỏ.

Đánh đổi:

- Vẫn có thể phải shuffle hai nhánh.
- Có thể tránh sort trong kế hoạch phù hợp.
- Memory phụ thuộc kích thước build partition và số task đồng thời.
- Một partition lớn bất thường có thể làm build task thiếu memory dù tổng bảng có vẻ vừa.

Không lấy `tổng bytes / số partition` làm giới hạn bảo đảm cho partition lớn nhất. Cần xem phân bố và ảnh hưởng của skew/AQE.

### 3.4. Broadcast nested loop và Cartesian: có broadcast chưa chắc có hash lookup

Nếu điều kiện chỉ là khoảng, như:

```sql
SELECT r.reading_id, b.band_name
FROM readings r
JOIN bands b
  ON r.value_milli >= b.lower_bound
 AND r.value_milli < b.upper_bound;
```

thì query không có equi-key. Broadcast một bảng bands nhỏ không tự biến nó thành hash join theo value. Plan có thể chọn BroadcastNestedLoopJoin theo điều kiện và runtime.

Trong trường hợp tổng quát, việc xét cặp có thể tăng theo tích hai input. Nhánh phải 200 dòng nghe nhỏ, nhưng 8 triệu dòng trái vẫn tạo không gian tới 1,6 tỷ cặp cần xét ở cách làm lồng nhau không có tối ưu bổ sung. Đây là ước lượng quy mô cặp, không phải metric so sánh đã đo.

Một equi-key cộng residual condition là trường hợp khác:

```sql
ON r.sensor_type = b.sensor_type
AND r.value_milli >= b.lower_bound
AND r.value_milli < b.upper_bound
```

Engine có thể dùng sensor_type làm khóa và kiểm tra điều kiện còn lại trên các candidate. Điều đó không bảo đảm ít candidate nếu mỗi sensor_type vẫn có nhiều dòng bands.

Cartesian product chỉ đúng khi thực sự cần mọi tổ hợp. Thiếu điều kiện join là lỗi cần xử lý ở query; đừng dùng nhiều executor để che một tích Descartes ngoài ý muốn.

### 3.5. Phạm vi hỗ trợ phải gắn với phiên bản

Bảng sau áp dụng cho **broadcast hash join thông thường trong Spark 3.5.7**, với equi-key và kiểu khóa được hỗ trợ:

| Join type | Build side có thể chọn |
|---|---|
| Inner | Trái hoặc phải |
| Left outer | Phải |
| Right outer | Trái |
| Left semi / left anti thông thường | Phải |
| Full outer | Không dùng BHJ thông thường |

Quy tắc build side và giới hạn này nằm trong JoinSelection của phiên bản đã ghim; broadcast nested loop có phạm vi khác. [Mã chọn build side](https://github.com/apache/spark/blob/v3.5.7/sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst/optimizer/joins.scala), [các chiến lược vật lý](https://github.com/apache/spark/blob/v3.5.7/sql/core/src/main/scala/org/apache/spark/sql/execution/SparkStrategies.scala).

Không đổi full outer thành left outer để làm một hint có hiệu lực. Nếu engine/runtime triển khai có tối ưu khác hoặc phiên bản khác, kiểm tra tài liệu và actual plan tương ứng.

Các phép anti join đặc biệt với null, như một số biểu thức NOT IN, có thể được rewrite khác phép left anti đơn giản. Không áp dụng máy móc bảng trên để suy ngữ nghĩa NOT IN khi tập bên phải chứa null.

## 4. Khi nào nhánh broadcast thực sự “nhỏ”?

### 4.1. Đo relation sau filter và projection

Đối tượng cần đánh giá là nhánh đi vào join:

```python
registry_for_join = (
    registry_snapshot
    .select("device_id", "site")
)
```

Nếu query chỉ cần device_id/site, không kéo thêm JSON cấu hình lớn, binary payload hoặc lịch sử không dùng vào nhánh broadcast.

Nhưng chỉ project hẹp khi cột bị bỏ không cần cho output, join hoặc filter. Loại cột cần thiết rồi thêm một lookup khác sau đó có thể chuyển chi phí sang bước mới.

Tương tự, filter chọn snapshot/ngày/tenant có thể làm relation nhỏ hơn nếu nó đúng yêu cầu. “Broadcast bảng registry” là cách nói thiếu phạm vi; nên ghi “broadcast registry_snapshot_r12 sau projection device_id/site”.

### 4.2. Phân biệt bốn loại kích thước

| Đại lượng | Dùng để làm gì | Không đại diện trực tiếp cho |
|---|---|---|
| File bytes trên storage | Layout và chi phí đọc nguồn | Hash table trong heap |
| Estimated size của plan | Quyết định planning theo statistics | Số đo runtime chắc chắn |
| Bytes truyền/serialized của broadcast | Chi phí phân phối theo hệ đo | Tổng peak memory executor |
| Kích thước cấu trúc đã build và buffers liên quan | Dự trù memory, đo theo công cụ phù hợp | Chỉ kích thước file nén |

Tên `data size` ở BroadcastExchange cần đọc theo metric của runtime, không tự gọi là tổng network bytes của toàn cluster.

Một bảng Parquet nén 10 MiB có thể cần nhiều hơn 10 MiB khi được giải mã và xây cấu trúc. Không có hệ số giãn nở cố định cho mọi schema/engine. Số cột, kiểu string/binary, null, số match và cấu trúc nội bộ đều ảnh hưởng.

### 4.3. Ngân sách trên từng executor, không cộng heap cả cluster

Giả sử một lab đã đo/ước lượng được:

```text
E = 12 executor cần sử dụng broadcast
B = 12 MiB dữ liệu serialized dùng cho mô hình truyền
H = 96 MiB phần memory dự trù cho một broadcast tại mỗi executor
Q = 3 broadcast độc lập cùng tồn tại trên mỗi executor
M = 768 MiB headroom dành cho nhóm công việc này trên một executor
```

Các số H/M là ngân sách của fixture, không phải công thức suy từ B và không phải Spark default.

Theo mô hình dự trù đơn giản:

```text
B × E = 144 MiB             quy mô bản sao truyền tới 12 executor
H × Q = 288 MiB/executor    phần memory dự trù cho 3 broadcast
M - H × Q = 480 MiB         phần headroom còn lại trong mô hình
```

Đây không phải phép tính lưu lượng mạng thực tế: broadcast có cơ chế phân phối, nén, reuse, retry và topology riêng. Cũng không nhân thêm một bản H cho mỗi task rồi khẳng định engine sao chép nguyên hash table theo task.

Tuy nhiên, mô hình đủ để bác bỏ lập luận “cluster có 24 GiB heap nên broadcast 2 GiB luôn vừa”. Mỗi executor cần đáp ứng phần dữ liệu nó sử dụng, cùng task buffers, cache, các query khác và memory ngoài phạm vi mô hình.

Driver cũng cần headroom cho đường xây dựng/thu thập của broadcast. Nâng heap executor không tự giải quyết mọi lỗi xảy ra ở driver.

### 4.4. Concurrency và tăng trưởng có thể làm quyết định đổi chiều

Một snapshot mới khiến H dự trù tăng từ 96 lên 640 MiB. Nếu Q vẫn là ba:

```text
640 × 3 = 1.920 MiB/executor > 768 MiB
```

Candidate này không còn phù hợp ngân sách đã cho, dù mỗi broadcast riêng lẻ có vẻ thấp hơn heap 2 GiB.

Các cách tiếp cận cần được đánh giá theo tình huống:

- Project/filter đúng hơn để giảm relation.
- Giữ statistics và dự báo tăng trưởng phù hợp.
- Dùng chiến lược không phát toàn nhánh tới mỗi executor.
- Điều chỉnh tài nguyên/concurrency khi có căn cứ và đo lại.
- Tránh giữ nhiều bản broadcast độc lập không cần thiết.

Cache một DataFrame không đồng nghĩa cache một broadcast hash relation dùng được vĩnh viễn cho mọi query. Cơ chế reuse cụ thể phải được xác nhận bằng plan/runtime; không dự trù Q bằng 1 chỉ vì cùng tên biến.

### 4.5. Broadcast không sửa mọi dạng skew

BHJ có thể tránh việc hash-partition nhánh lớn theo một khóa cực nóng chỉ để thực hiện join. Điều này có thể giảm loại skew do shuffle join gây ra.

Nhưng nó không tự:

- Chia lại input partition vốn đã lệch.
- Làm một file khổng lồ đọc nhanh như file nhỏ.
- Loại bỏ nhiều match do dimension trùng khóa.
- Cân bằng aggregate theo khóa nóng sau join.
- Giảm output bắt buộc của một many-to-many join.

Phân biệt skew của phân phối input, skew của shuffle và số dòng output. Nếu output tự nó quá lớn, đổi thuật toán chỉ xử lý một phần chi phí.


## 5. Planner, threshold, hint và AQE

### 5.1. Threshold là điều kiện planning, không phải giấy bảo đảm memory

Hai cấu hình thường cần phân biệt:

| Cấu hình | Vai trò |
|---|---|
| `spark.sql.autoBroadcastJoinThreshold` | Ngưỡng tự động broadcast khi planning theo size/statistics |
| `spark.sql.adaptive.autoBroadcastJoinThreshold` | Ngưỡng tự động broadcast trong adaptive framework |

Ở Spark 3.5.7, ngưỡng adaptive khi chưa đặt riêng dùng giá trị của ngưỡng thông thường. `spark.sql.broadcastTimeout` là thời gian chờ broadcast, không phải ngân sách memory. [Cấu hình join và AQE](https://spark.apache.org/docs/3.5.7/sql-performance-tuning.html).

Bài không yêu cầu học thuộc default. Khi điều tra, ghi giá trị hiệu lực và phiên bản của môi trường.

Một relation có estimate dưới threshold vẫn có thể gặp áp lực memory khi build, do estimate/biểu diễn/concurrency. Ngược lại, relation thật nhỏ nhưng estimate thiếu hoặc quá cao có thể không được tự chọn broadcast.

Đặt threshold lớn hơn chỉ mở rộng điều kiện tự động chọn; nó không tạo thêm heap. Đổi cấu hình ở session dùng chung còn có thể tác động nhiều query ngoài query đang tối ưu.

### 5.2. Automatic selection trước, hint có lý do khi cần

Một quá trình chọn hợp lý:

```text
query đúng + nhánh hẹp + statistics phù hợp
    → xem initial plan
        → nếu chọn chiến lược phù hợp: đo runtime
        → nếu chưa phù hợp: điều tra estimate/config/khả năng hỗ trợ
            → thử hint trong candidate có kiểm soát
```

Không cần thêm BROADCAST vào mọi lookup chỉ vì nó hiện đang nhỏ. Automatic planning có cơ hội thích ứng khi kích thước thay đổi; hint cần được duy trì cùng giả định kích thước của nó.

Một hint có lý do khi đội vận hành biết nhánh nhỏ nhưng statistics chưa phản ánh đúng, hoặc cần thử chiến lược cụ thể trong phạm vi benchmark. Ghi được vì sao hint tồn tại, dữ liệu nào làm giả định hết hiệu lực và cách theo dõi.

### 5.3. Cách viết hint đúng nhánh

SQL dùng alias rõ ràng:

```sql
SELECT /*+ BROADCAST(d) */
       r.reading_id,
       r.device_id,
       r.value_milli,
       d.site
FROM readings AS r
LEFT JOIN registry_for_join AS d
  ON r.device_id = d.device_id;
```

PySpark dùng DataFrame của nhánh build:

```python
from pyspark.sql import functions as F

enriched = (
    readings.alias("r")
    .join(
        F.broadcast(registry_for_join).alias("d"),
        F.col("r.device_id") == F.col("d.device_id"),
        "left",
    )
)
```

`functions.broadcast` đánh dấu DataFrame cho broadcast join; nó không phải action tự thu dữ liệu về một Python dictionary. [API broadcast](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.broadcast.html).

`spark.sparkContext.broadcast` là cơ chế broadcast biến ở mức SparkContext; nó không thay thế DataFrame join bằng cách đưa một DataFrame vào hàm đó. Collect dimension thành dictionary rồi tra bằng Python UDF còn có thể làm mất duplicate/null semantics và thêm ranh giới xử lý Python.

### 5.4. Hint không luôn được áp dụng

BROADCAST hint có thể được ưu tiên ngay cả khi estimated size vượt auto threshold. Tuy nhiên, strategy vẫn phải hỗ trợ join type/điều kiện. Khi nhiều join hints xung đột, Spark có thứ tự ưu tiên; điều cần làm trong code vận hành là giữ một ý định rõ ràng và kiểm tra plan/log. [Quy tắc join hints](https://spark.apache.org/docs/3.5.7/sql-ref-syntax-qry-select-hints.html#join-hints).

Không đọc “có BROADCAST trong SQL” thành “đã chạy BroadcastHashJoin”. Các khả năng gồm:

- Hint gắn sai alias/phạm vi.
- Build side không hợp lệ cho join type.
- Query không có equi-key và chọn nested loop.
- Rewrite làm nhánh/điều kiện khác với điều người viết nghĩ.
- Hint bị thay thế hoặc không được dùng theo quy tắc engine.

Đặt ngưỡng auto bằng -1 không có nghĩa chắc chắn loại bỏ mọi broadcast trong một query có explicit hint hoặc đường chọn thuật toán khác. Phải nêu mục tiêu là tắt automatic selection ở scope nào và đọc actual plan.

### 5.5. AQE có thể đổi lựa chọn sau khi công việc đã bắt đầu

AQE có thể dùng runtime statistics để đổi sort-merge sang broadcast hash và điều chỉnh shuffle readers. Quyết định muộn có lợi nhưng không thu hồi công việc upstream đã materialize.

Phân biệt:

```text
Initial BHJ:
  có thể tránh shuffle chuẩn bị cho join ngay từ đầu

Initial SMJ → final BHJ:
  có thể đã ghi shuffle trước lúc chuyển strategy
```

Nếu chỉ nhìn final BHJ rồi khẳng định không có shuffle bytes, kết luận có thể sai.

Lưu initial và final plan của cùng execution; các wrapper/ID thay đổi theo runtime. Không lấy plan của count thay cho plan của write: count có thể không cần một số cột mà write phải tính.

### 5.6. Không dùng timeout để thay điều tra nguyên nhân

Broadcast timeout có thể liên quan nhánh build chậm, tài nguyên driver/executor, đọc nguồn, lịch chạy hoặc phân phối dữ liệu. Một lỗi chờ không tự chứng minh nhánh build quá lớn, cũng không chứng minh chỉ cần tăng timeout.

Các câu hỏi cần tách:

1. Nhánh build đã đọc xong chưa?
2. Thời gian collect/build nằm ở đâu?
3. Driver có memory/GC/lỗi hay bị nghẽn không?
4. Executor có nhận và sử dụng broadcast được không?
5. Có nhiều query cạnh tranh hoặc executor bị thay thế không?
6. Output/build cardinality có vượt dự kiến vì join trước đó không?

Tăng timeout có thể phù hợp khi công việc hợp lệ cần lâu hơn và tài nguyên đáp ứng; nó không chữa OOM hay output nhân dòng.

## 6. Fixture lớn: làm giàu 8 triệu reading

### 6.1. Dữ kiện và hợp đồng

Pipeline đọc snapshot `telemetry_t28` và `registry_r12` bất biến. Registry mô tả vị trí thiết bị tại snapshot r12; bài không thực hiện join lịch sử theo event time.

| Dữ kiện | Giá trị |
|---|---|
| Reading của ngày đích `2026-10-18` | 8.000.000 dòng |
| Khóa `reading_id` | Duy nhất, không null |
| `device_id` ở readings | Có thể null |
| Registry sau chọn snapshot/project | 200.000 device_id duy nhất, không null |
| Cột registry cần dùng | `device_id, site` |
| Site hợp lệ | alpha, beta, gamma, delta; không null |
| Reading có match | 7.400.000 |
| Reading không match | 600.000, gồm 100.000 khóa null và 500.000 khóa không có registry |
| `value_milli` | Số nguyên cùng đơn vị milliunit, không null |
| Hợp đồng output | Một dòng cho mỗi reading; site chưa biết gắn __unknown__ |

`__unknown__` là nhãn dành riêng, không trùng site hợp lệ. Không bỏ reading chưa match và không gắn chúng vào một site thật.

Query nền, chưa thêm strategy hint:

```sql
SELECT
    r.reading_id,
    r.device_id,
    r.value_milli,
    COALESCE(d.site, '__unknown__') AS site,
    d.device_id IS NOT NULL AS registry_matched
FROM telemetry_t28 AS r
LEFT JOIN registry_r12 AS d
  ON r.device_id = d.device_id
WHERE r.reading_date = DATE '2026-10-18'
```

Bảng registry của fixture chỉ chứa snapshot đã xác định và các cột cần dùng. Nếu trong môi trường thật có toàn lịch sử, phải tạo relation đúng snapshot trước khi dùng query này.

Output để đối chiếu theo site:

| site | output rows | SUM(value_milli) |
|---|---:|---:|
| alpha | 3.000.000 | 900.000.000 |
| beta | 2.000.000 | 600.000.000 |
| gamma | 1.400.000 | 420.000.000 |
| delta | 1.000.000 | 300.000.000 |
| __unknown__ | 600.000 | 180.000.000 |
| Tổng đối chiếu | 8.000.000 | 2.400.000.000 |

Các nhóm là số liệu fixture; không cần giả định mọi reading trong nhóm có cùng giá trị. Tổng ở cuối là dữ liệu kiểm tra, không phải dòng được thêm vào output.

### 6.2. Giữ đúng action khi đo

Action thực nghiệm là ghi toàn bộ output enrichment vào vùng staging riêng cho từng run, cùng định dạng/options và cùng quy tắc commit. Không chỉ chạy count.

Ranh giới wall time: bắt đầu action write đến khi write/commit trả thành công. Kiểm tra tính đúng sau ghi được ghi thời gian riêng, không âm thầm cộng cho một candidate và bỏ khỏi candidate khác.

Mỗi run dùng đích staging mới, tránh việc overwrite một output có sẵn làm thay đổi phạm vi công việc. Bài mô tả thử nghiệm; không yêu cầu người học ghi vào một đường dẫn production.

Các điều kiện cố định trong fixture:

```text
runtime                  Spark 3.5.7 classic, cùng connector
input                    telemetry_t28 + registry_r12
executor                 12 executor, 4 core/executor
executor heap            2 GiB/executor
AQE                      bật
auto broadcast threshold 16 MiB
adaptive threshold       16 MiB
Spark cache input        chưa materialize
sink                     cùng loại staging và options
failed/speculative       không có
```

“Chưa cache Spark” không khẳng định cache nguồn/OS giống hệt. Lịch thực nghiệm đã kiểm soát các điều kiện sẵn có trong fixture; khi áp dụng thật phải ghi thêm giới hạn của môi trường.

### 6.3. Hai candidate chỉ đổi strategy hint

- **J0**: `MERGE(r, d)` để khảo sát sort-merge; final plan được quan sát là SortMergeJoin LeftOuter.
- **J1**: `BROADCAST(d)` để khảo sát broadcast; final plan được quan sát là BroadcastHashJoin LeftOuter BuildRight.

Không đồng thời đổi snapshot, số executor, projection và sink. Đây là thí nghiệm so strategy có chủ đích, không chứng minh automatic planner lúc nào cũng chọn J0.

Việc hint MERGE được dùng trong baseline lab không có nghĩa bắt buộc giữ MERGE trong production. Nếu automatic plan đã phù hợp, có thể tránh hint sau khi đánh giá bằng cùng quy trình.

### 6.4. Plan J0 và J1

Rút gọn phần join, bỏ expression ID và wrapper ghi:

```text
J0:
Project [reading_id, device_id, value_milli, site, matched]
└─ SortMergeJoin [device_id], [device_id], LeftOuter
   ├─ Sort [device_id]
   │  └─ Exchange hashpartitioning(device_id, 384)
   │     └─ Scan/Filter telemetry ngày đích
   └─ Sort [device_id]
      └─ Exchange hashpartitioning(device_id, 384)
         └─ Scan/Project registry_r12

J1:
Project [reading_id, device_id, value_milli, site, matched]
└─ BroadcastHashJoin [device_id], [device_id], LeftOuter, BuildRight
   ├─ Scan/Filter telemetry ngày đích
   └─ BroadcastExchange [hashed device_id]
      └─ Scan/Project registry_r12
```

Sơ đồ mô tả kế hoạch được ghi nhận trong fixture, không bảo đảm mọi runtime in cùng text. Sink có thể thêm yêu cầu phân bố, nên số shuffle toàn query cần đọc ở full plan/runtime.

Ở đây J1 không có fact Exchange phục vụ join. Nếu sau này thêm groupBy site, Exchange mới cho aggregate có thể xuất hiện; không quy nó thành “broadcast thất bại”.

### 6.5. Số đo của một cặp run đại diện

`MiB = 1.048.576 bytes`. Các metric được giữ đúng scope; serialized broadcast và operator data size là hai trường riêng, không dùng lẫn.

| Metric | J0 | J1 |
|---|---:|---:|
| Telemetry input bytes của source tasks | 1.536 MiB | 1.536 MiB |
| Registry input bytes của source tasks | 8 MiB | 8 MiB |
| Fact shuffle written cho join | 640 MiB | 0 |
| Registry shuffle written cho join | 10 MiB | 0 |
| BroadcastExchange data size | Không có | 24 MiB |
| Serialized bytes dùng cho mô hình phân phối | Không áp dụng | 12 MiB |
| Join output rows | 8.000.000 | 8.000.000 |
| Matched / unmatched | 7.400.000 / 600.000 | 7.400.000 / 600.000 |
| Peak process memory lớn nhất đã quan sát trên executor | 1.180 MiB | 1.310 MiB |
| Wall write/commit | 216 giây | 144 giây |

Process memory là phép quan sát của hệ đo lab, không phải chỉ riêng memory BHJ. Không lấy `1.310 - 1.180 = 130 MiB` rồi coi đó là kích thước hash table chính xác: task concurrency và peak xảy ra ở thời điểm khác nhau.

Cùng registry source 8 MiB nhưng broadcast operator data size 24 MiB và serialized model 12 MiB không mâu thuẫn. Chúng mô tả các dạng/ranh giới khác nhau.

Cần map SQL operator metrics tới job/stage/task và executor metrics để đánh giá memory, thời gian, shuffle và retry. [SQL và stage metrics trong Spark UI](https://spark.apache.org/docs/3.5.7/web-ui.html#sql-tab).

### 6.6. Ba cặp run và cách kết luận

Các cặp run giả lập dùng cùng ranh giới wall:

| Cặp | J0 | J1 |
|---|---:|---:|
| 1 | 210 giây | 138 giây |
| 2 | 216 giây | 144 giây |
| 3 | 222 giây | 150 giây |
| Median của ba run mỗi phía | 216 giây | 144 giây |

Từ median:

```text
Giảm wall = (216 - 144) / 216 = 33,33%
Speedup   = 216 / 144         = 1,5 lần
```

Bằng chứng hỗ trợ kết luận J1 tránh 650 MiB shuffle ghi phục vụ join trong cặp đại diện, giữ đúng output và giảm median wall ở ba cặp đã cho.

Không kết luận:

- Scan nguồn giảm 33,33%: input bytes không giảm.
- Memory giảm: peak process memory quan sát ở J1 cao hơn.
- Cloud bill giảm 33,33%: chưa có mô hình usage/giá.
- Đã biết p95/p99 ổn định: ba run không đủ để khái quát tail vận hành.
- Dimension lớn bao nhiêu cũng nên broadcast: relation và concurrency có thể tăng.

Đội vận hành còn cần giới hạn giả định của hint, cảnh báo tăng trưởng và kế hoạch thay đổi khi relation vượt ngân sách.

### 6.7. Tính đúng phải vượt qua kiểm tra tổng đơn giản

Hai candidate phải giữ:

- Tập reading_id và tính duy nhất ở output.
- Một dòng trên mỗi reading.
- Matched/unmatched theo cùng định nghĩa, gồm 100.000 device_id null.
- Site và value_milli đúng cho từng reading.
- Schema/nullability theo hợp đồng đích.
- Kết quả theo từng site và tổng 2.400.000.000 milliunit.
- Commit của sink thành công, không xuất bản output chưa hoàn tất.

Số dòng và tổng giá trị bằng nhau vẫn có thể che việc gắn sai site. Với output lớn, kiểm tra sai khác theo reading_id bằng phương pháp phân tán phù hợp; checksum đơn lẻ không chứng minh từng dòng giống nhau.

Nếu registry_r12 bất ngờ có duplicate key, dừng giải thích hiệu năng theo giả định một match. Trước hết xác định lại cardinality và sửa nguồn/logic theo quy tắc nghiệp vụ.


## 7. Thực hành nhỏ: cùng left join, hai chiến lược

### 7.1. Input hữu hạn và độc lập với fixture lớn

Bộ dữ liệu này có chín reading, trong đó một reading ngoài ngày đích. Không gán metric 8 triệu dòng hay 144 giây cho chương trình.

| reading_id | device_id | value_milli | reading_date |
|---:|---:|---:|---|
| 101 | 11 | 1.000 | 2026-10-18 |
| 102 | 12 | 2.000 | 2026-10-18 |
| 103 | 11 | 1.500 | 2026-10-18 |
| 104 | 99 | 500 | 2026-10-18 |
| 105 | null | 700 | 2026-10-18 |
| 106 | 13 | 3.000 | 2026-10-18 |
| 107 | 14 | 1.200 | 2026-10-18 |
| 108 | 12 | 800 | 2026-10-18 |
| 109 | 11 | 10.000 | 2026-10-17 |

| device_id | site |
|---:|---|
| 11 | alpha |
| 12 | beta |
| 13 | gamma |
| 14 | alpha |
| 15 | delta |

Registry có khóa duy nhất và site không null. Device 99 không tồn tại; device 15 không phát reading trong ngày đích.

Mục tiêu: giữ tám reading ngày `2026-10-18`, gắn site hoặc nhãn __unknown__, kiểm tra kết quả của hai strategy.

### 7.2. Code lab

Chạy trong một process PySpark classic dành riêng cho lab, đã có Java/Spark tương thích. Code tạo DataFrame và không ghi file. Các cấu hình tắt automatic broadcast chỉ phục vụ việc nhìn rõ hai candidate; không sao chép chúng vào session dùng chung.

```python
from datetime import date

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, LongType, StringType, DateType,
)

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("lesson-select-join-strategy")
    .config("spark.sql.shuffle.partitions", "8")
    .config("spark.sql.adaptive.enabled", "true")
    .config("spark.sql.autoBroadcastJoinThreshold", "-1")
    .config("spark.sql.adaptive.autoBroadcastJoinThreshold", "-1")
    .getOrCreate()
)

readings_schema = StructType([
    StructField("reading_id", LongType(), False),
    StructField("device_id", LongType(), True),
    StructField("value_milli", LongType(), False),
    StructField("reading_date", DateType(), False),
])
registry_schema = StructType([
    StructField("device_id", LongType(), False),
    StructField("site", StringType(), False),
])

target_day = date(2026, 10, 18)
readings_rows = [
    (101, 11, 1000, target_day),
    (102, 12, 2000, target_day),
    (103, 11, 1500, target_day),
    (104, 99, 500, target_day),
    (105, None, 700, target_day),
    (106, 13, 3000, target_day),
    (107, 14, 1200, target_day),
    (108, 12, 800, target_day),
    (109, 11, 10000, date(2026, 10, 17)),
]
registry_rows = [
    (11, "alpha"),
    (12, "beta"),
    (13, "gamma"),
    (14, "alpha"),
    (15, "delta"),
]

readings = spark.createDataFrame(readings_rows, readings_schema)
registry = spark.createDataFrame(registry_rows, registry_schema)

selected = (
    readings
    .where(F.col("reading_date") == F.lit(target_day))
    .select("reading_id", "device_id", "value_milli")
)
registry_for_join = registry.select("device_id", "site")


def make_enrichment(strategy):
    if strategy == "broadcast":
        dimension = F.broadcast(registry_for_join)
    elif strategy == "merge":
        dimension = registry_for_join.hint("merge")
    else:
        raise ValueError("unknown lab strategy")

    return (
        selected.alias("r")
        .join(
            dimension.alias("d"),
            F.col("r.device_id") == F.col("d.device_id"),
            "left",
        )
        .select(
            F.col("r.reading_id").alias("reading_id"),
            F.col("r.device_id").alias("device_id"),
            F.col("r.value_milli").alias("value_milli"),
            F.coalesce(
                F.col("d.site"), F.lit("__unknown__")
            ).alias("site"),
            F.col("d.device_id").isNotNull().alias("registry_matched"),
        )
    )


merge_result = make_enrichment("merge")
broadcast_result = make_enrichment("broadcast")

print("Spark version:", spark.version)
print("Auto threshold:",
      spark.conf.get("spark.sql.autoBroadcastJoinThreshold"))
print("Adaptive threshold:",
      spark.conf.get("spark.sql.adaptive.autoBroadcastJoinThreshold"))

print("MERGE before action")
merge_result.explain(mode="formatted")
print("BROADCAST before action")
broadcast_result.explain(mode="formatted")


def normalize(rows):
    # reading_id là duy nhất, nên có thể sort bằng nó trên input nhỏ này.
    return sorted(
        (
            row["reading_id"],
            row["device_id"],
            row["value_milli"],
            row["site"],
            row["registry_matched"],
        )
        for row in rows
    )


# Input đã khai báo tối đa 8 output với registry duy nhất.
# Không collect bảng chi tiết lớn trong pipeline thật.
merge_rows = normalize(merge_result.collect())
broadcast_rows = normalize(broadcast_result.collect())

expected = [
    (101, 11, 1000, "alpha", True),
    (102, 12, 2000, "beta", True),
    (103, 11, 1500, "alpha", True),
    (104, 99, 500, "__unknown__", False),
    (105, None, 700, "__unknown__", False),
    (106, 13, 3000, "gamma", True),
    (107, 14, 1200, "alpha", True),
    (108, 12, 800, "beta", True),
]

assert merge_rows == expected
assert broadcast_rows == expected
assert sum(row[2] for row in broadcast_rows) == 10700
assert sum(1 for row in broadcast_rows if row[4]) == 6

print(broadcast_rows)
print("MERGE after action")
merge_result.explain(mode="formatted")
print("BROADCAST after action")
broadcast_result.explain(mode="formatted")
```

Bài cung cấp code và kết quả kỳ vọng, chưa chạy chương trình trong một installation Spark cụ thể. Nếu runtime không nhận một hint hoặc in plan khác, ghi lại version/warning và tìm final operator của execution tương ứng.

Ngưỡng tự động -1 trong code không ngăn explicit broadcast hint. Đây là một điều cần quan sát, không phải mâu thuẫn.

### 7.3. Đọc plan đúng câu hỏi của lab

Ở candidate merge, tìm `SortMergeJoin`, loại `LeftOuter` và yêu cầu Exchange/Sort thực tế.

Ở candidate broadcast, tìm:

```text
BroadcastHashJoin ... LeftOuter ... BuildRight
└─ nhánh registry có BroadcastExchange
```

Không tìm FileScan của Parquet: input được tạo từ Python, không đọc file. Các estimate của DataFrame local cũng không đại diện metadata một bảng lakehouse.

Sau action, classic runtime có thể hiện final adaptive plan. Dùng SQL UI của action tương ứng khi cần xác nhận execution cuối. Nếu chỉ còn initial plan, công bố giới hạn này.

Hai collect là hai action riêng. Thời gian của chúng không phải benchmark công bằng cho pipeline lớn: input quá nhỏ, JVM khởi động, cache và lần chạy trước có thể chi phối. Lab kiểm tra ngữ nghĩa và cách yêu cầu/đọc strategy.

### 7.4. Tự đối chiếu output nhỏ

| site | output rows | SUM(value_milli) |
|---|---:|---:|
| alpha | 3 | 3.700 |
| beta | 2 | 2.800 |
| gamma | 1 | 3.000 |
| __unknown__ | 2 | 1.200 |
| Tổng | 8 | 10.700 |

Reading 109 bị filter ngày loại trước join. Device 15 không tạo một dòng chỉ vì nó có trong registry: đây là left outer từ readings.

Nếu chỉ đổi thuật toán hợp lệ, output phải giữ các số này. Nếu đổi sang inner, hai unmatched bị bỏ và đó là query khác.

### 7.5. Thử biến thể riêng có kiểm soát

Sau khi hiểu input gốc, có thể tự tạo một DataFrame registry khác thêm `(12, "beta")`. Không sửa registry gốc khi đang so hai strategy.

Dự đoán trước:

- Hai reading 102/108 mỗi reading có hai match.
- Output có 10 join rows.
- Tổng value_milli tăng thêm `2.000 + 800 = 2.800`, thành `13.500`.
- Beta có bốn output rows và tổng `5.600`.
- Cả merge và broadcast đều phải phản ánh duplicate matches.

Biến thể cho thấy vì sao kiểm tra uniqueness là điều kiện của hợp đồng “một output trên mỗi reading”. Một BROADCAST hint không có nghĩa “lookup chỉ lấy match đầu tiên”.

## 8. Quy trình chọn strategy cho một pipeline thật

### 8.1. Bước 1: viết hợp đồng join ngắn, kiểm tra được

Trước khi tuning, ghi:

```text
Grain nhánh trái:
Khóa và uniqueness nhánh phải:
Join type:
Null/unmatched phải xử lý thế nào:
Snapshot hoặc điều kiện thời gian:
Cột output cần giữ:
Cardinality kỳ vọng:
Action/sink thực:
```

Nếu không thể điền uniqueness hoặc thời gian hiệu lực, chưa có nền tảng để khẳng định output một-một.

Với pipeline telemetry, reading_id là grain, registry device_id duy nhất theo snapshot r12, left outer giữ unmatched. Đó là cơ sở tính đúng cho thí nghiệm.

### 8.2. Bước 2: chuẩn bị relation nhỏ đúng yêu cầu

Project cột cần thiết, filter đúng snapshot/tenant/phạm vi. Xác nhận các biến đổi được phản ánh trong optimized/physical plan.

Không chạy count toàn dimension ở mọi run chỉ để “đo nhỏ” nếu điều đó tạo thêm scan đắt; dùng nguồn metadata/metric phù hợp và ghi độ tin cậy.

Khi cần kiểm tra dữ liệu, chọn cách thực hiện có chủ đích và tính chi phí riêng. Một sample không chứng minh toàn bảng duy nhất hoặc luôn đủ nhỏ để broadcast.

### 8.3. Bước 3: phân loại điều kiện

```text
Có equi-key?
├─ Có:
│   ├─ Có build side hợp lệ, đủ nhỏ trên từng executor?
│   │   └─ Thử automatic/BHJ, kiểm tra memory và plan
│   └─ Không đủ nhỏ:
│       └─ So SMJ/SHJ theo partition, skew và tài nguyên
└─ Không:
    └─ Đánh giá nested loop/Cartesian và số candidate pairs
       trước khi broadcast chỉ vì một phía ít dòng
```

Đây là cây câu hỏi, không phải bản sao đầy đủ thứ tự rule của Catalyst. Runtime có thể tận dụng dữ liệu đã phân bố, reuse hoặc tối ưu riêng của connector.

Với join nhiều bảng, kiểm tra intermediate relation. Hai dimension nhỏ không bảo đảm intermediate sau join nhỏ, nhất là khi một khóa bị nhân nhiều lần.

### 8.4. Bước 4: xác nhận ngân sách và khả năng tăng trưởng

Ghi ít nhất:

- Estimate và số đo của relation sau filter/project.
- Schema/cột rộng, duplicate và null policy.
- Driver/executor headroom.
- Số broadcast khác cùng tồn tại và số task/query đồng thời.
- Kích thước lớn nhất có thể gặp, không chỉ một ngày yên ắng.
- Timeout và triệu chứng failure nếu có.
- Cách cảnh báo hoặc xem lại hint khi giả định thay đổi.

Không cần thiết lập một “ngưỡng MB chuẩn” dùng cho mọi đội. Cùng 100 MiB có thể phù hợp ở một workload nhưng không phù hợp ở workload có heap nhỏ và nhiều lookup đồng thời.

### 8.5. Bước 5: xem initial và final plan

Xác nhận:

| Mục | Câu hỏi |
|---|---|
| Join operator | BHJ, SMJ, SHJ, BNLJ hay strategy khác? |
| Join type | Có còn đúng outer/semi/anti theo yêu cầu? |
| Build side | Có đúng relation muốn broadcast/build không? |
| Equi/residual condition | Khóa và filter còn đúng không? |
| Exchange | Trước/sau join phục vụ việc gì? |
| AQE | Strategy ban đầu có đổi ở plan cuối không? |
| Projection | Có cột rộng không dùng bị kéo đi không? |

Không đặt mục tiêu “plan càng ngắn càng tốt”. Một plan ngắn có thể chứa nested loop rất đắt; một Exchange bổ sung có thể cần cho output đúng.

### 8.6. Bước 6: đo action vận hành, kiểm tra correctness và trade-off

So cùng input/snapshot, action, sink, cấu hình và tài nguyên. Ghi trạng thái cache cũng như nguồn biến động không kiểm soát được.

Đo phù hợp với giả thuyết:

- Tránh shuffle: đọc bytes/records và stage liên quan.
- Giảm sort: đọc operator và task distribution.
- Memory: xem build path, driver/executor process, GC và task concurrency.
- Đuôi chậm: xem p50/p95/max task và workload variation.
- Write: xem output/commit, không chỉ SQL compute.
- Reliability: giữ cả run thất bại, retry và executor loss.

Không cộng thời gian tất cả task thành wall time; các task chạy song song. Không lấy median task duration làm p95 end-to-end.

Chấp nhận candidate khi đúng kết quả, lợi ích đủ rõ trong scope đo và tài nguyên đáp ứng các giả định vận hành. Lưu lý do nếu giữ hint.

## 9. Các quyết định thường gặp

### 9.1. Dimension nhỏ, equi-left-join, khóa duy nhất

BHJ build right là candidate tự nhiên nếu đủ ngân sách. Ưu tiên relation hẹp và statistics phù hợp, rồi kiểm tra planner.

Nếu auto plan đã BHJ, thêm explicit broadcast hint không tự làm nó chạy nhanh hơn. Giá trị của thay đổi phải thể hiện ở plan/runtime hoặc mục tiêu ổn định đã xác định.

### 9.2. Hai phía lớn, không nhánh nào đủ nhỏ toàn bộ

SMJ thường là điểm xuất phát hợp lý khi khóa hỗ trợ sort. SHJ có thể là candidate nếu build partitions đủ nhỏ, phân bố/tài nguyên phù hợp.

Không thử broadcast nguyên một nhánh chỉ vì tổng heap cluster đủ lớn. Cần mô hình mỗi executor và đường xây dựng ở driver.

### 9.3. Full outer với một phía nhỏ

Không suy ra BHJ hợp lệ từ kích thước. Với phạm vi Spark 3.5.7 của bài, full outer không dùng BHJ thông thường.

Giữ ngữ nghĩa full outer và xem strategy được hỗ trợ. Nếu muốn tách query thành nhiều nhánh, phải chứng minh output multiset/null semantics tương đương và đánh giá toàn bộ scan/shuffle tăng thêm; đó là thay đổi logic cần kiểm tra riêng.

### 9.4. Chỉ cần existence

Nếu chỉ muốn giữ reading có registry, left semi diễn đạt nhu cầu trực tiếp. Nó không lấy cột registry và không nhân dòng trái theo số match bên phải như inner join thông thường.

Nhưng đây chỉ là lựa chọn đúng khi yêu cầu output thực sự là existence. Nếu cần site, semi không đáp ứng. Nếu hợp đồng cần đếm mọi cặp match, semi cũng đã đổi bài toán.

Với anti join tìm unmatched, xác định null policy và khác biệt với NOT IN. Kiểm tra bằng các dòng null hữu hạn trước khi dùng cho dữ liệu lớn.

### 9.5. Khoảng/range join với bảng luật nhỏ

Tính số candidate pairs, độ chồng lấn các khoảng và số match kỳ vọng. Broadcast nested loop có thể chấp nhận cho bảng rất nhỏ nhưng không miễn phí.

Nếu có khóa nhóm theo sensor_type/tenant, giữ khóa đó trong điều kiện khi nó đúng nghiệp vụ. Không tự bịa khóa bucket chỉ để nhanh mà không xử lý ranh giới khoảng; một giá trị sát biên có thể bị bỏ hoặc lặp match.

### 9.6. Nhiều lookup trong một query

Đánh giá cả tổng broadcast giữ đồng thời, không chỉ từng dimension một. Một query có ba BHJ có thể làm headroom giảm đáng kể khi nhiều query cùng chạy.

Không mặc định mọi broadcast cùng bảng sẽ reuse. Đọc plan có reuse và metrics theo execution; các projection/filter khác nhau có thể tạo relation khác.

Cũng không cần ép tất cả lookup cùng một strategy. Một registry nhỏ có thể broadcast trong khi bảng sự kiện lớn khác dùng shuffle join.

## 10. Bài tập tự làm

Bài 1–5 và 7–8 dùng dữ kiện của fixture lớn/phần lý thuyết. Bài 6 dùng input nhỏ phần 7. Các biến thể là độc lập, không cộng dồn.

### Bài 1 — Chọn ngữ nghĩa trước strategy

Chọn loại join cho ba yêu cầu:

1. Gắn site và giữ reading chưa có registry.
2. Chỉ giữ reading có match, không cần site.
3. Tìm reading không có match để đưa vào hàng đợi xử lý chất lượng.

Nếu registry có duplicate device_id, yêu cầu nào vẫn diễn đạt kiểm tra existence mà không cần tạo mọi cặp match? Null device_id được xử lý ra sao với `=`?

### Bài 2 — Số dòng left join

Fixture có 8.000.000 reading, registry unique, 7.400.000 matched và 600.000 unmatched. Tính số output của left join và inner join.

Trong một biến thể, có 20.000 reading matched thuộc các khóa registry xuất hiện đúng hai lần thay vì một; các khóa khác giữ nguyên. Left join tạo bao nhiêu output? Broadcast hint có thể giữ output ở 8 triệu mà vẫn bảo toàn mọi match không?

### Bài 3 — Ngân sách broadcast

Dùng E=12, B=12 MiB, H=96 MiB, Q=3, M=768 MiB:

1. Tính quy mô bản sao serialized theo mô hình B×E.
2. Tính phần memory dự trù trên từng executor và headroom còn lại.
3. Nếu H tăng lên 640 MiB còn Q=3, candidate có phù hợp M không?
4. Vì sao không dùng B×E làm network bytes đã đo hoặc H×Q làm peak process memory chính xác?

### Bài 4 — Khả năng hỗ trợ và hint

Đánh giá các đề xuất trong phạm vi Spark 3.5.7:

1. `readings LEFT JOIN registry` với BROADCAST(registry), có equi-key.
2. Cùng left join nhưng ép broadcast nhánh readings làm BHJ build left.
3. Full outer có một phía 1 MiB, nên chắc chắn BHJ.
4. Chỉ có điều kiện value nằm trong khoảng, nên broadcast chắc tạo BHJ.
5. Đặt auto threshold -1 thì explicit BROADCAST chắc chắn không còn tác dụng.

Nêu operator/build side hoặc bằng chứng phải xem để tránh suy luận sai.

### Bài 5 — Diễn giải benchmark

Từ median 216 giây của J0 và 144 giây của J1:

1. Tính phần trăm giảm wall và speedup.
2. Tính tổng shuffle written phục vụ join của J0 từ bảng metric.
3. Viết một kết luận có cơ chế và một giới hạn.
4. Có thể kết luận scan giảm hoặc memory giảm không?

### Bài 6 — Tính output nhỏ

Dùng input phần 7:

1. Reading ID nào đi vào left join sau filter ngày?
2. ID nào unmatched? Tổng value_milli của chúng?
3. Tổng output, tổng value_milli và summary theo site?
4. Với registry thêm một dòng `(12, "beta")`, output rows và tổng thay đổi thế nào?
5. Nếu thay left join bằng inner trên input gốc, còn bao nhiêu dòng và tổng bao nhiêu?

### Bài 7 — Chọn bước điều tra timeout

Một query từng chạy thành công với BROADCAST(d) nay timeout. Input fact không đổi nhưng dimension vừa bổ sung cột JSON rộng và một số join upstream. Chưa có số đo actual relation size, driver memory hay plan cuối.

Nêu ba việc cần xác minh trước khi tăng broadcastTimeout. Có đủ bằng chứng để kết luận lỗi do mạng không?

### Bài 8 — Điều kiện range và output explosion

Có 8 triệu reading và 200 dòng rule, chỉ dùng hai bất đẳng thức của value, không có equi-key.

1. Quy mô cặp tổng quát có thể lên tới bao nhiêu?
2. Broadcast rule có bảo đảm hash lookup không?
3. Nếu các khoảng chồng nhau, số output có thể vượt số reading không?
4. Nêu hai dữ kiện cần xác nhận trước khi quyết định nested loop có chấp nhận được.

## 11. Hướng dẫn tự đối chiếu

### Bài 1

1. Left outer từ readings.
2. Left semi khi chỉ cần existence.
3. Left anti khi tìm không match.

Semi/anti diễn đạt có/không match ở nhánh trái, không cần sinh mọi cặp registry duplicates. Các reading trùng nhau sẵn ở nhánh trái vẫn được giữ theo ngữ nghĩa đó; semi không phải DISTINCT toàn bộ input.

Với `=`, device_id null không match registry. Left outer giữ nó như unmatched, semi không giữ, anti giữ. Nếu dùng null-safe equality, phải xét lại theo hợp đồng và dữ liệu null nhánh phải.

### Bài 2

Registry unique nên left join có 8.000.000 output, inner có 7.400.000 output.

Biến thể duplicate tạo thêm một match cho mỗi trong 20.000 reading:

```text
8.000.000 + 20.000 = 8.020.000 output rows
```

Broadcast phải bảo toàn mọi match như strategy hợp lệ khác. Không thể tự giữ 8 triệu output mà vẫn nói không đổi multiset kết quả; muốn một match cần quy tắc dimension/query khác.

### Bài 3

Theo mô hình:

```text
B × E = 12 × 12 = 144 MiB
H × Q = 96 × 3 = 288 MiB/executor
M - H × Q = 768 - 288 = 480 MiB/executor
```

Khi H=640 MiB, ba broadcast cần dự trù 1.920 MiB/executor, vượt M=768 MiB.

B×E chỉ là quy mô logical copies của mô hình; phân phối thực có topology/nén/retry/reuse. H×Q là khoản dự trù đã giả định, chưa gồm toàn bộ task/cache/process và không mô tả thời điểm peaks. Cần số đo riêng để kết luận network hoặc peak memory.

### Bài 4

1. BHJ build right là candidate hợp lệ về join type/khóa; vẫn phải kiểm tra size, memory và actual plan.
2. BHJ build left không phù hợp left outer trong phạm vi phiên bản của bài.
3. Full outer không dùng BHJ thông thường chỉ vì một phía nhỏ.
4. Không có equi-key nên có thể là BroadcastNestedLoopJoin; broadcast không bảo đảm hash lookup.
5. Ngưỡng tự động -1 không vô hiệu hóa explicit broadcast hint trong mọi trường hợp.

Đọc operator, join type, BuildLeft/BuildRight, Exchange và log warning của cùng execution. Đừng chỉ kiểm tra chuỗi BROADCAST trong SQL.

### Bài 5

Giảm wall `(216 - 144) / 216 = 33,33%`; speedup `216 / 144 = 1,5 lần`.

J0 ghi shuffle phục vụ join `640 + 10 = 650 MiB` trong cặp đại diện.

Kết luận phù hợp: “J1 giữ đúng output và tránh 650 MiB shuffle ghi cho join, đồng thời median wall giảm 33,33% ở ba cặp đã cho. Kết quả chưa chứng minh p95 vận hành hoặc mức an toàn khi registry/concurrency tăng.”

Source input bytes không giảm. Peak process memory quan sát của J1 cao hơn J0, nên không có bằng chứng memory giảm. Cũng chưa được quy peak chênh lệch thành riêng kích thước hash relation.

### Bài 6

Sau filter ngày có IDs 101–108. Unmatched là 104 (device 99) và 105 (device null), tổng `500 + 700 = 1.200`.

Input gốc cho tám output và tổng `10.700`:

- Alpha: ba rows/3.700.
- Beta: hai rows/2.800.
- Gamma: một row/3.000.
- __unknown__: hai rows/1.200.

Thêm registry duplicate device 12 làm reading 102/108 mỗi reading có hai match. Output thành 10 rows, tổng `10.700 + 2.800 = 13.500`; beta thành bốn rows/5.600.

Thay bằng inner trên input gốc loại 104/105: còn sáu rows, tổng `10.700 - 1.200 = 9.500`. Đây là thay ngữ nghĩa, không phải riêng thay strategy.

### Bài 7

Có thể xác minh:

1. Nhánh d đi vào join sau upstream/filter/project thực sự có bao nhiêu dòng/bytes, có duplicate hoặc output explosion không?
2. Cột JSON có cần cho join/output và có bị mang vào BroadcastExchange không?
3. Thu thập/build/phân phối đang chậm ở đâu; driver/executor memory, GC, log và các workload đồng thời ra sao?

Chưa đủ bằng chứng quy lỗi cho mạng. Timeout là triệu chứng chờ; tăng thời gian chờ không chữa relation build quá lớn hoặc OOM.

### Bài 8

Quy mô tổng quát là `8.000.000 × 200 = 1.600.000.000` cặp. Đây là không gian cặp có thể phải xét, không phải một metric đã đo của engine.

Broadcast không bảo đảm hash lookup khi không có equi-key. Các khoảng chồng lấn có thể cho nhiều match trên mỗi reading, nên output vượt 8 triệu.

Cần xác nhận số rule thực sau filter, độ chồng lấn/cardinality kỳ vọng, candidate pairs theo nhóm nếu có và số đo runtime trên workload đại diện. Memory vừa không đồng nghĩa CPU/tổng thời gian chấp nhận được.

## 12. Ghi lại lý do lựa chọn để vận hành lâu dài

Một quyết định join tốt có thể được ghi ngắn gọn như sau:

```text
Mục đích join:
Grain và hợp đồng output:
Snapshot, khóa, null và uniqueness:
Relation sau filter/project:
Estimate và runtime size; đơn vị/định nghĩa:
Join type và build side được hỗ trợ:
Driver/executor headroom, concurrency và tăng trưởng:
Cấu hình/hint và lý do:
Initial/final plan của execution:
Action/sink được đo:
Correctness:
Runtime so với baseline:
Giới hạn bằng chứng:
Điều kiện cần xem lại hint/strategy:
```

Với fixture telemetry, BROADCAST(d) có giá trị vì tránh công việc shuffle của phép join và vẫn giữ đủ reading, trong điều kiện memory đã xác định. Khi registry rộng hơn, nhiều lookup chạy đồng thời hoặc yêu cầu chuyển sang join khác, quyết định cần được đánh giá lại bằng cùng chuỗi bằng chứng.
