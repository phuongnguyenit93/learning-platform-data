# Đánh giá adaptive query execution và khả năng tự điều chỉnh

Adaptive Query Execution, viết tắt **AQE**, cho phép Spark SQL dùng thông tin thu được trong lúc chạy để điều chỉnh những phần kế hoạch thực thi còn phù hợp để thay đổi. Nó hữu ích khi ước lượng ban đầu chưa phản ánh dữ liệu thực: một phép lọc làm bảng dimension nhỏ hơn nhiều, shuffle tạo quá nhiều partition nhỏ hoặc một vài partition join lớn vượt trội.

Tuy nhiên, bật AQE không đồng nghĩa mọi truy vấn sẽ đổi kế hoạch hoặc nhanh hơn. Người làm Data Engineering cần xác định **quy tắc nào đã có cơ hội áp dụng, kế hoạch cuối đã đổi gì, kết quả có giữ đúng và chi phí toàn tác vụ thay đổi ra sao**.

Bài dùng **Spark/PySpark 3.5.6** làm mốc. Mọi mã và phác thảo kế hoạch bên dưới là **ví dụ giảng dạy chưa được thực thi**. Các bộ số liệu tính toán hoặc đo giả định được ghi rõ; không có benchmark thực tế trong bài. Dữ liệu S133 được dựng riêng, số tiền có đơn vị giả định **training_amount_unit**, không phải doanh thu kế toán.

## 1. Mục tiêu và bối cảnh sử dụng

Sau bài này, người học có thể:

- Giải thích vì sao Spark cần thông tin runtime ngoài thống kê trước khi chạy.
- Phân biệt gộp partition sau shuffle, đổi join và tách partition join bị skew.
- Đọc kế hoạch ban đầu, kế hoạch cuối và số liệu thực thi của cùng truy vấn.
- Xây một phép so sánh AQE bật/tắt có kiểm soát và giữ đúng kết quả.
- Chọn thay đổi cấu hình theo triệu chứng đã quan sát, tránh coi AQE là cơ chế sửa mọi vấn đề.

Trong kho dữ liệu hoặc lakehouse, một job thường đọc snapshot, lọc, join dimension rồi tổng hợp để tạo mart. Dung lượng và phân bố khóa có thể thay đổi theo batch; cùng một số partition cố định khó phù hợp cho mọi ngày. AQE giúp giảm một phần gánh nặng điều chỉnh thủ công, nhưng vẫn cần schema, phạm vi đọc, khóa join và hợp đồng chất lượng đúng.

Người học cần biết lazy execution, shuffle, partition thực thi, broadcast join và sort-merge join. Không cần thuộc tên mọi cấu hình để bắt đầu đánh giá.

## 2. AQE dùng thông tin nào và thay đổi ở đâu?

### 2.1. Kế hoạch trước khi chạy vẫn phải dựa vào ước lượng

Trước action, Spark lập kế hoạch bằng các thông tin sẵn có như schema, biểu thức lọc, thống kê nguồn và các cấu hình. Có những điều chưa biết chính xác:

- Sau lọc còn bao nhiêu dữ liệu?
- Mỗi partition shuffle nhận bao nhiêu byte?
- Tỷ lệ partition rỗng hoặc rất nhỏ là bao nhiêu?
- Một phía join có thật sự đủ nhỏ để broadcast?
- Có partition nào lớn vượt trội so với phần còn lại?

Tại các ranh giới query stage, chẳng hạn exchange, Spark có thể nhận thêm thống kê từ phần đã materialize. AQE dùng thông tin này để xét lại kế hoạch cho công việc tiếp theo. Nó không “quay ngược thời gian” để xóa chi phí đã phát sinh.

~~~mermaid
flowchart TD
    A[Kế hoạch ban đầu] --> B[Thực thi query stage]
    B --> C[Thông tin runtime]
    C --> D{Có thay đổi hợp lệ và được chọn?}
    D -->|Có| E[Điều chỉnh kế hoạch còn lại]
    D -->|Không| F[Giữ kế hoạch phù hợp]
    E --> G[Thực thi tiếp]
    F --> G
    G --> H[Kết quả và kế hoạch cuối]
~~~

AQE là cơ chế của Spark SQL/DataFrame/Dataset trong phạm vi được runtime hỗ trợ. Nó không tự viết lại một chương trình RDD hoặc mã Python tùy ý thành kế hoạch SQL thích ứng.

Tài liệu [Adaptive Query Execution của Spark 3.5.6](https://spark.apache.org/docs/3.5.6/sql-performance-tuning.html#adaptive-query-execution) nêu AQE bật mặc định từ Spark 3.2.0 và giới thiệu các hướng tối ưu chính: gộp partition sau shuffle, đổi chiến lược join và xử lý skew. “Bật mặc định” vẫn cần đối chiếu với cấu hình thực tế của ứng dụng hoặc bản phân phối đang dùng.

### 2.2. Query stage không đồng nhất với mọi cách gọi “stage”

Trong Spark UI, stage của bộ lập lịch thể hiện nhóm task và phụ thuộc thực thi. Trong kế hoạch AQE, ShuffleQueryStage hoặc BroadcastQueryStage mô tả phần được materialize tại một ranh giới exchange.

Hai khái niệm liên quan nhưng không nên đếm tên QueryStage trong explain rồi suy ra chính xác số job hoặc stage trên UI. Tái sử dụng exchange, subquery và cách gọi action cũng ảnh hưởng sơ đồ thực thi.

### 2.3. Những việc khác cần phân biệt

| Cơ chế | Câu hỏi chính |
|---|---|
| AQE | Sau khi biết dữ liệu runtime, có nên thay đổi kế hoạch truy vấn còn lại? |
| Dynamic allocation | Ứng dụng nên có bao nhiêu executor theo tải và chính sách tài nguyên? |
| Predicate pushdown/projection | Có thể đọc ít hàng hoặc cột hơn từ nguồn? |
| Partition pruning | Có thể loại những phần dữ liệu lưu trữ nào? |
| Cache | Có nên giữ và dùng lại kết quả đã tính? |
| Tối ưu layout | File, partition lưu trữ và clustering có phục vụ mẫu truy vấn không? |

Một ứng dụng có thể dùng nhiều cơ chế đồng thời. Executor được tăng lên không tự chứng minh AQE đã đổi kế hoạch; AQE đổi số task đọc shuffle cũng không tự chứng minh cluster đã giảm số executor.

## 3. Gộp partition sau shuffle

### 3.1. Vấn đề nhiều task quá nhỏ

Giả sử một job khởi đầu với số partition shuffle đủ lớn để xử lý ngày có dữ liệu nhiều. Ngày ít dữ liệu, nhiều partition có thể chỉ chứa vài kilobyte hoặc rỗng. Chi phí lập lịch, khởi động task và quản lý shuffle có thể đáng kể so với phần tính toán thật.

AQE có thể gộp các partition shuffle liền kề khi đọc, dựa vào thống kê đầu ra map. Đây là thay đổi ở phía đọc của shuffle phù hợp; nó không đồng nghĩa map stage trước đó chưa từng tạo dữ liệu shuffle.

Một ví dụ số học độc lập:

~~~text
Kích thước các partition gốc, đơn vị MiB:
[2, 3, 1, 4, 2, 2, 1, 1]

Một cách gộp liền kề để hình dung:
[2+3+1] [4+2+2] [1+1]
= [6, 8, 2]
~~~

Ví dụ này chỉ giúp hiểu gộp liền kề. Nó **không phải output của thuật toán Spark**, không cam kết target 8 MiB sẽ luôn tạo đúng ba partition. Yêu cầu phân bố giữa các nhánh kế hoạch, mức song song và các giới hạn khác đều có thể ảnh hưởng.

Quy tắc [CoalesceShufflePartitions trong Spark 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/adaptive/CoalesceShufflePartitions.scala) dùng thống kê map output để gộp và xét những nhóm stage cần phối hợp. Vì vậy không được chọn số partition riêng cho mỗi nhánh mà bỏ qua yêu cầu của operator tiếp theo.

### 3.2. “Advisory size” không phải kích thước cứng

Các cấu hình cần hiểu theo vai trò:

| Cấu hình | Vai trò khi đánh giá |
|---|---|
| spark.sql.shuffle.partitions | Mức ban đầu thường dùng cho shuffle do join/aggregate tạo |
| spark.sql.adaptive.coalescePartitions.initialPartitionNum | Mức ban đầu riêng cho coalescing khi được đặt và có hiệu lực |
| spark.sql.adaptive.coalescePartitions.enabled | Cho phép quy tắc gộp |
| spark.sql.adaptive.advisoryPartitionSizeInBytes | Mốc kích thước tư vấn cho một số tối ưu adaptive |
| spark.sql.adaptive.coalescePartitions.parallelismFirst | Quyết định ưu tiên giữ mức song song khi tính mục tiêu gộp |

Ở Spark 3.5.6, parallelismFirst mặc định là true. Khi đó việc tính mục tiêu còn xét default parallelism, nên không thể chỉ lấy tổng byte chia advisory size rồi khẳng định số partition cuối. Thử false có thể giúp đánh giá chính sách tôn trọng kích thước tư vấn hơn, nhưng phải xem lại mức song song và thời gian task trên cluster cụ thể.

Không đặt số partition ban đầu quá thấp rồi trông chờ coalescing tăng nó cho mọi operator. Gộp partition nhỏ chủ yếu giải quyết hướng giảm; khả năng tách skew có điều kiện riêng. Cũng không đặt số ban đầu lớn tùy ý: metadata, block và chi phí xử lý vẫn tồn tại.

### 3.3. Task ít hơn chưa chắc tốt hơn

Gộp có thể giảm overhead, nhưng gộp quá nhiều khiến mỗi task nặng hơn hoặc cluster không được dùng đủ. Chỉ số cần xem:

- Số task của **đúng stage đọc shuffle** trước và sau.
- Phân bố byte đọc/task và thời gian task.
- Tổng thời gian stage, thời gian chờ lập lịch và tài nguyên đang có.
- Spill, GC và peak execution memory nếu task lớn lên.

Số task cuối không phải chất lượng tối ưu tự thân. Một nghìn task rất nhỏ có thể thừa; một task khổng lồ cũng có thể làm đường chạy bị nối tiếp.

## 4. Đổi chiến lược join khi kích thước thật khác ước lượng

### 4.1. Sort-merge join sang broadcast hash join

Giả sử trước khi chạy, dimension được ước lượng 120 MiB nên không được chọn broadcast theo ngưỡng hiện hành. Sau lọc, thống kê runtime cho thấy phía đó còn 6 MiB. AQE có thể xét chuyển chiến lược nếu join và các điều kiện hỗ trợ cho phép.

Đây là **số liệu giả định để giải thích**, không phải kết quả S133 hay khẳng định rằng 6 MiB luôn được broadcast.

Broadcast có thể giảm nhu cầu sort và thay đổi cách đọc shuffle. Tuy nhiên, một phần shuffle có thể đã materialize trước khi quyết định mới có đủ thông tin. Kế hoạch broadcast ngay từ đầu khi có thống kê tốt có thể tránh được công việc mà quyết định muộn không tránh được.

Cần phân biệt hai ngưỡng:

- spark.sql.autoBroadcastJoinThreshold: tham gia lựa chọn tự động ở kế hoạch thông thường.
- spark.sql.adaptive.autoBroadcastJoinThreshold: dùng trong khung adaptive; nếu không đặt riêng, mặc định theo ngưỡng thông thường.

Không thấy đổi sang broadcast có thể hoàn toàn hợp lý: kích thước chưa đạt, loại join không cho build side mong muốn, hint hoặc phân bố partition ảnh hưởng lựa chọn, hay kế hoạch ban đầu đã là broadcast.

### 4.2. Nhỏ trên shuffle không có nghĩa nhỏ bằng ấy trong bộ nhớ

Số byte runtime dùng cho quyết định không phải cam kết về kích thước hash table trong bộ nhớ của executor. Biểu diễn dữ liệu, metadata và phần cấu trúc join có thể làm mức dùng bộ nhớ lớn hơn số byte thống kê.

Nâng ngưỡng broadcast chỉ vì “dimension thường nhỏ” có thể làm tăng áp lực driver/executor hoặc gây lỗi với một batch khác. Cần kiểm tra cả kích thước, số executor nhận bản broadcast, thời gian truyền và bộ nhớ khi build.

### 4.3. Local shuffle reader

Khi chiến lược mới không còn cần cùng cách phân vùng shuffle trước đó, Spark có thể xét đọc shuffle gần nơi dữ liệu được tạo để giảm truyền qua mạng. Quy tắc [OptimizeShuffleWithLocalRead 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/adaptive/OptimizeShuffleWithLocalRead.scala) xử lý khả năng này.

“Local” ở đây không có nghĩa truy vấn không dùng mạng hoặc mọi block luôn sẵn trên cùng executor. Vị trí dữ liệu, việc mất executor, tài nguyên và kế hoạch thực tế vẫn cần được quan sát.

### 4.4. Shuffled hash join

AQE còn có thể ưu tiên shuffled hash join khi kích thước từng partition đủ nhỏ theo điều kiện cấu hình. Trọng tâm là khả năng build hash map theo partition; không đồng nhất với broadcast cả một phía đến các executor.

Trong Spark 3.5.6, quy tắc [DynamicJoinSelection](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/adaptive/DynamicJoinSelection.scala) xét thống kê kích thước và tỷ lệ partition có dữ liệu. Điều này cũng cho thấy “tổng byte nhỏ” chưa phải điều kiện duy nhất quyết định join.

Khi đánh giá, ghi lại loại join, build side và số liệu bộ nhớ thay vì chỉ viết “AQE tự chọn join tốt hơn”. Một kế hoạch khác chỉ là cơ chế; kết quả đo mới cho biết lợi ích trong tải đang xét.

## 5. Xử lý partition join bị skew

### 5.1. Skew của khóa, skew của byte và task chậm không hoàn toàn giống nhau

Một khóa chiếm 70% số hàng là dấu hiệu lệch phân bố khóa. AQE skew join lại xét kích thước partition shuffle theo byte và các điều kiện của kế hoạch.

Một partition có ít hàng nhưng payload lớn có thể nặng hơn partition có nhiều hàng nhỏ. Một task chậm do UDF gọi dịch vụ ngoài cũng không nhất thiết có partition shuffle lớn. Cần phân biệt triệu chứng trước khi thay ngưỡng skew.

### 5.2. Phải vượt cả ngưỡng tương đối và tuyệt đối

Với cách phát hiện skew join ở phiên bản đang xét, một partition phải lớn hơn:

- Median kích thước partition nhân với skewedPartitionFactor.
- skewedPartitionThresholdInBytes.

Có thể viết điều kiện để học:

~~~text
size(partition) > max(
    median_size × skew_factor,
    absolute_threshold
)
~~~

Đây là điều kiện kích thước để xét skew, chưa phải bảo đảm partition chắc chắn được tách. Còn cần hình dạng join hỗ trợ và khả năng chia các block.

Trong ví dụ giả định:

~~~text
Kích thước 8 partition shuffle, đơn vị MiB:
[8, 9, 10, 10, 10, 11, 12, 220]

median = (10 + 10) / 2 = 10 MiB
factor = 5
absolute threshold = 256 MiB

max(10 × 5, 256) = 256 MiB
~~~

Partition 220 MiB lớn gấp 22 lần median, nhưng chưa vượt ngưỡng tuyệt đối 256 MiB, nên không được coi là skew theo điều kiện trên.

Nếu chỉ thay 220 thành 650 MiB, median vẫn là 10 MiB; 650 vượt cả hai ngưỡng. Ví dụ không nói có thể chia chính xác thành bao nhiêu phần. Một block lớn không chia được theo cách quy tắc cần, yêu cầu phân bố hoặc loại join có thể giới hạn tối ưu.

Quy tắc [OptimizeSkewedJoin của Spark 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/adaptive/OptimizeSkewedJoin.scala) xét ngưỡng, khả năng tách phía join và các yêu cầu kế hoạch. Hướng xử lý là tách phần dữ liệu lớn và có thể lặp lại phần khớp ở phía kia để các task chạy song song.

### 5.3. Tách skew có thể tăng công việc tổng

Mục tiêu là giảm một vài task đuôi kéo dài, không nhất thiết giảm tổng byte hoặc tổng CPU. Nếu một partition phía nhỏ phải được đọc lại cho nhiều phần phía lớn, tổng dữ liệu đọc và số task có thể tăng.

Cần đánh giá:

- Task chậm nhất và các percentile thời gian trong đúng stage.
- Số phần được tách, phần dữ liệu bị lặp và tổng shuffle read.
- Spill, bộ nhớ và tổng thời gian tài nguyên sử dụng.
- Thời gian hoàn tất toàn query, không chỉ một task.

Không kết luận tối ưu thất bại chỉ vì số task tăng. Cũng không kết luận thành công chỉ vì task chậm nhất giảm trong khi thời gian toàn tác vụ hoặc chi phí tăng vượt mục tiêu.

### 5.4. Giới hạn cần nhận biết

- Join loại khác nhau có điều kiện tách phía khác nhau. Không áp bảo đảm của inner join cho mọi outer/semi/anti join.
- Hai phía đều có khóa trùng có thể tạo số hàng đầu ra rất lớn. AQE không sửa quan hệ nhiều–nhiều ngoài ý muốn.
- Skew trong aggregate một khóa không được tự động giải quyết chỉ vì skewJoin.enabled=true.
- Một task chậm do I/O ngoài, GC hoặc tài nguyên dùng chung cần nguyên nhân và cách xử lý khác.
- Không dùng forceOptimizeSkewedJoin như cấu hình mặc định để “ép hệ thống chữa skew”; nó có thể chấp nhận thêm shuffle theo cơ chế được hỗ trợ.

Nếu cần salting hoặc tổng hợp hai cấp, phải kiểm tra lại phép tính và khóa ghép; đó là thay đổi thuật toán dữ liệu, có rủi ro nhân bản hoặc mất hàng nếu triển khai sai.

## 6. Nhìn cấu hình như giả thuyết kiểm tra

Bảng dưới là các giá trị upstream tiêu biểu của **Spark 3.5.6** để đọc bài. Môi trường quản lý sẵn có thể thay chúng.

| Cấu hình | Mặc định/quan hệ ở mốc 3.5.6 |
|---|---|
| spark.sql.adaptive.enabled | true |
| spark.sql.adaptive.coalescePartitions.enabled | true |
| spark.sql.adaptive.coalescePartitions.parallelismFirst | true |
| spark.sql.adaptive.advisoryPartitionSizeInBytes | 64 MiB |
| spark.sql.adaptive.coalescePartitions.initialPartitionNum | Chưa đặt riêng: dùng spark.sql.shuffle.partitions |
| spark.sql.adaptive.autoBroadcastJoinThreshold | Chưa đặt riêng: theo ngưỡng broadcast thông thường |
| spark.sql.adaptive.localShuffleReader.enabled | true |
| spark.sql.adaptive.skewJoin.enabled | true |
| spark.sql.adaptive.skewJoin.skewedPartitionFactor | 5.0 |
| spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes | 256 MiB |
| spark.sql.adaptive.maxShuffledHashJoinLocalMapThreshold | 0 byte |
| spark.sql.adaptive.forceOptimizeSkewedJoin | false |

Tham chiếu các tên và mặc định trong [SQLConf của Spark 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/catalyst/src/main/scala/org/apache/spark/sql/internal/SQLConf.scala). MiB trong bài là 1.048.576 byte; tài liệu Spark có thể hiển thị MB cho các giá trị cấu hình tương ứng.

Đừng sao chép cả bảng thành một bộ “tối ưu chuẩn”. Trước hết cần biết giá trị thực đang chạy, rồi chỉ thử thay đổi phù hợp với một giả thuyết.

Ví dụ đọc một số cấu hình có mặc định cụ thể:

~~~python
keys_to_record = [
    "spark.sql.adaptive.enabled",
    "spark.sql.shuffle.partitions",
    "spark.sql.adaptive.coalescePartitions.enabled",
    "spark.sql.adaptive.coalescePartitions.parallelismFirst",
    "spark.sql.adaptive.advisoryPartitionSizeInBytes",
    "spark.sql.autoBroadcastJoinThreshold",
    "spark.sql.adaptive.skewJoin.enabled",
    "spark.sql.adaptive.skewJoin.skewedPartitionFactor",
    "spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes",
]

for key in keys_to_record:
    print(key, "=", spark.conf.get(key))
~~~

Với cấu hình optional chưa đặt riêng, báo cáo cần phân biệt “unset” với giá trị 0 hoặc -1; ghi cả quan hệ fallback. Không biến lỗi đọc một key sai tên thành kết luận rằng AQE không hoạt động.

Các ngưỡng là tiêu chí tối ưu, không phải bộ giới hạn tài nguyên cứng. advisory size không bằng giới hạn memory/task; ngưỡng broadcast cũng không bảo đảm hash table vừa bộ nhớ.

## 7. S133: fixture nhỏ để kiểm tra kết quả và quan sát kế hoạch

### 7.1. Quy tắc tạo dữ liệu

Fixture có 1.000 đơn hàng với order_id từ 0 đến 999:

| Dải order_id | customer_id | Số hàng | net_amount mỗi hàng |
|---|---|---:|---:|
| 0 đến 699 | 0 | 700 | 100.00 |
| 700 đến 999 | Các khóa 1 đến 30, mỗi khóa 10 hàng | 300 | 100.00 |

Dimension có đúng 31 hàng, customer_id duy nhất:

- Khóa 0 có segment='priority'.
- Các khóa 1 đến 30 có segment='standard'.

Thực hiện inner join theo customer_id rồi tổng hợp theo segment. Không có khóa null, không có khóa không khớp và không có khóa dimension trùng trong ca gốc.

Kết quả kỳ vọng độc lập:

| segment | order_count | net_total |
|---|---:|---:|
| priority | 700 | 70000.00 |
| standard | 300 | 30000.00 |

Tổng count là 1.000; tổng net là 100000.00. Khóa 0 chiếm 70% số hàng, nhưng fixture nhỏ **không bảo đảm** vượt ngưỡng byte để kích hoạt skew join.

### 7.2. Hàm dựng cùng một truy vấn

Giả định spark là session của một tiến trình thực hành riêng. Đoạn mã không tạo hoặc dừng session.

~~~python
from decimal import Decimal

from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, LongType, StringType, DecimalType,
)


def build_s133_mart(spark):
    fact_schema = StructType([
        StructField("order_id", LongType(), False),
        StructField("customer_id", LongType(), False),
        StructField("net_amount", DecimalType(12, 2), False),
    ])
    dim_schema = StructType([
        StructField("customer_id", LongType(), False),
        StructField("segment", StringType(), False),
    ])

    fact_rows = [
        (
            order_id,
            0 if order_id < 700 else 1 + (order_id - 700) // 10,
            Decimal("100.00"),
        )
        for order_id in range(1000)
    ]
    dim_rows = [
        (customer_id, "priority" if customer_id == 0 else "standard")
        for customer_id in range(31)
    ]

    facts = spark.createDataFrame(fact_rows, fact_schema)
    customers = spark.createDataFrame(dim_rows, dim_schema)

    return (
        facts.join(customers, "customer_id", "inner")
        .groupBy("segment")
        .agg(
            F.count(F.lit(1)).alias("order_count"),
            F.sum("net_amount").cast("decimal(18,2)").alias("net_total"),
        )
        .select("segment", "order_count", "net_total")
    )
~~~

Dữ liệu và schema được khai báo tường minh. Expected không được tính bằng một bản sao của cùng truy vấn; nó được suy ra từ cách phân bố 700/300 và số tiền cố định.

Không dùng fixture này làm benchmark I/O hoặc kết luận khả năng chạy trên bảng lakehouse. Nó không có file nguồn, connector, thống kê catalog hoặc kích thước đại diện cho production.

### 7.3. Xem kế hoạch của đúng DataFrame được thực thi

~~~python
from pyspark.sql.types import StringType, LongType, DecimalType


def observe_s133(spark, aqe_enabled):
    previous = spark.conf.get("spark.sql.adaptive.enabled")
    try:
        spark.conf.set(
            "spark.sql.adaptive.enabled",
            "true" if aqe_enabled else "false",
        )

        # Dựng truy vấn mới sau khi đặt cấu hình.
        query = build_s133_mart(spark)

        query.explain(mode="formatted")

        assert [
            (field.name, field.dataType)
            for field in query.schema.fields
        ] == [
            ("segment", StringType()),
            ("order_count", LongType()),
            ("net_total", DecimalType(18, 2)),
        ]

        # Chỉ collect vì đầu ra S133 có đúng hai nhóm.
        rows = query.collect()

        # Quan sát lại chính query đã collect, trước khi khôi phục cấu hình.
        query.explain(mode="formatted")

        return sorted(
            (row.segment, row.order_count, row.net_total)
            for row in rows
        )
    finally:
        spark.conf.set("spark.sql.adaptive.enabled", previous)


expected = [
    ("priority", 700, Decimal("70000.00")),
    ("standard", 300, Decimal("30000.00")),
]

without_aqe = observe_s133(spark, False)
with_aqe = observe_s133(spark, True)

assert without_aqe == expected
assert with_aqe == expected
~~~

Đoạn mã chỉ thay cờ tổng AQE rồi khôi phục giá trị trước đó. Các cấu hình khác của session vẫn có thể ảnh hưởng kế hoạch, nên phải ghi nhận chúng. Chạy tuần tự trong tiến trình riêng; không thay cấu hình trên session dùng chung với job khác.

Schema assertion trên bảo vệ tên, thứ tự và kiểu cột, chủ ý chưa ràng buộc nullable hoặc metadata. Hai phép đối chiếu list giữ được số lần xuất hiện của hàng kết quả; không dùng set để vô tình xóa trùng.

Mục tiêu là kiểm tra tính đúng và quan sát. Không giả định with_aqe bắt buộc xuất hiện một join cụ thể. Nếu kế hoạch ban đầu đã phù hợp hoặc dữ liệu quá nhỏ, việc AQE ít thay đổi không phải lỗi test.

## 8. Đọc kế hoạch trước và sau thực thi

### 8.1. Các dấu hiệu thường gặp

DataFrame.explain(mode="formatted") trình bày cây vật lý và chi tiết node; mode="extended" còn giúp xem các giai đoạn logical plan. Xem [API DataFrame.explain 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.explain.html).

Với truy vấn phù hợp và AQE được áp dụng, có thể gặp:

| Dấu hiệu | Ý nghĩa cần kiểm tra |
|---|---|
| AdaptiveSparkPlan | Kế hoạch được bọc trong khung adaptive |
| isFinalPlan=false | Chưa phải kế hoạch cuối tại thời điểm quan sát |
| isFinalPlan=true | Khung AQE đã chốt kế hoạch cuối cho execution đang xét |
| Initial Plan và Final Plan | Có cơ sở đối chiếu kế hoạch trước/sau nếu bản in có hai phần |
| ShuffleQueryStage/BroadcastQueryStage | Ranh giới đã được biểu diễn thành query stage |
| AQEShuffleRead coalesced | Đọc shuffle với đặc tả partition đã gộp |
| BroadcastHashJoin thay cho SortMergeJoin | Có thay đổi chiến lược join trong hai kế hoạch đang đối chiếu |
| Dấu hiệu skew hoặc partition split | Có điều chỉnh đọc shuffle cho skew; cần đối chiếu node và metric cụ thể |

Tên và cách in có thể thay đổi giữa phiên bản hoặc bản phân phối. Không viết assertion khớp toàn bộ chuỗi explain chỉ để bảo đảm một implementation chi tiết bất biến.

Một phác thảo **giả định**, độc lập với kết quả chạy S133:

~~~text
Trước action:
AdaptiveSparkPlan isFinalPlan=false
  ...
  SortMergeJoin
    Sort
      Exchange hashpartitioning(customer_id, N)
    Sort
      Exchange hashpartitioning(customer_id, N)

Sau action:
AdaptiveSparkPlan isFinalPlan=true
  Final Plan:
    ...
    BroadcastHashJoin
      ...
      BroadcastQueryStage
        ...
  Initial Plan:
    ...
    SortMergeJoin
      ...
~~~

Phác thảo chỉ biểu diễn một khả năng chuyển join. Nó không tuyên bố mọi Exchange biến mất, không mô tả đầy đủ nhánh aggregate và không phải output đã thu được.

Cơ chế cập nhật và in kế hoạch cuối được thể hiện trong [AdaptiveSparkPlanExec 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/adaptive/AdaptiveSparkPlanExec.scala). Kế hoạch cuối giúp giải thích công việc đã chọn, nhưng riêng isFinalPlan=true không chứng minh đầu ra đã được commit an toàn vào bảng đích.

### 8.2. Phải gắn với cùng execution

Một lỗi quan sát thường gặp:

~~~python
query = build_s133_mart(spark)
query.count()
query.explain(mode="formatted")
~~~

count tạo công việc tính số hàng trên query; Spark có thể tối ưu bỏ các giá trị không cần cho phép đếm. Bản explain sau đó của DataFrame gốc không phải bằng chứng đầy đủ về kế hoạch của phép count vừa chạy.

Ở fixture S133, collect toàn bộ hai hàng của query giúp quan sát đúng DataFrame cần đối chiếu. Với production, không dùng collect lớn để lấy kế hoạch cuối; xem execution của action thật trong Spark SQL UI hoặc lịch sử sự kiện.

Tương tự:

- show hoặc take chỉ yêu cầu một phần kết quả, có thể không đại diện công việc xuất toàn bộ.
- write có kế hoạch và execution cần quan sát tại chính câu lệnh ghi.
- Một query đã cache có thể đọc nguồn cache thay vì đường đi ban đầu.
- Dựng lại query rồi explain không chứng minh đó là kế hoạch cuối của lần chạy trước.
- Thay cấu hình sau khi kế hoạch đã tạo không phải cách đáng tin để so sánh hai chế độ.

### 8.3. Không thấy AdaptiveSparkPlan chưa đủ để kết luận cấu hình sai

Một phép scan/filter đơn giản có thể không có exchange hoặc cơ hội thích hợp để AQE được chèn. Có truy vấn không được hỗ trợ hoặc có ranh giới đặc biệt. Quy tắc [InsertAdaptiveSparkPlan của Spark 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/adaptive/InsertAdaptiveSparkPlan.scala) xét điều kiện áp dụng thay vì bọc mọi kế hoạch một cách máy móc.

Trước khi đổi cấu hình, hỏi:

1. Đây có đúng Spark SQL/DataFrame batch đang xét không?
2. Session và runtime nào thực sự chạy action?
3. Truy vấn có exchange hoặc cấu trúc phù hợp không?
4. Bản in là trước action, giữa quá trình hay sau execution nào?
5. Log có thông báo không áp dụng hoặc fallback không?

Không ép forceApply chỉ để có chữ AdaptiveSparkPlan trong explain. Mục tiêu là thay đổi công việc có ích, không phải tạo một nhãn kế hoạch.

## 9. Thiết kế thí nghiệm đánh giá AQE

### 9.1. Chốt câu hỏi trước khi chọn cấu hình

Một câu hỏi tốt có triệu chứng và tiêu chí rõ:

- “Nhiều task đọc shuffle rất nhỏ có làm tăng thời gian không?”
- “Một phía join sau lọc đủ nhỏ nhưng kế hoạch đầu vẫn dùng sort-merge?”
- “Một vài task join kéo dài vì partition lớn có thể được chia không?”
- “AQE giảm thời gian nhưng có tăng tổng chi phí quá mục tiêu không?”

Câu hỏi “AQE có tốt không?” quá rộng. Nó dễ dẫn đến bật/tắt nhiều thứ rồi không biết thay đổi nào tạo tác dụng.

### 9.2. Kiểm soát các yếu tố nền

Giữ nguyên hoặc ghi nhận đủ để giải thích:

| Yếu tố | Vì sao cần kiểm soát |
|---|---|
| Snapshot và phạm vi dữ liệu | Dung lượng và phân bố khóa quyết định lựa chọn runtime |
| Phiên bản mã và schema | Truy vấn khác không phải phép so sánh cấu hình đơn thuần |
| Runtime và connector | Quy tắc, defaults và thống kê có thể khác |
| Số partition ban đầu | Thay cùng lúc với AQE sẽ trộn hai tác động |
| Static broadcast và hints | Có thể làm join ban đầu khác trước khi AQE can thiệp |
| Tài nguyên/executor thực cấp | Mức song song và local read chịu ảnh hưởng |
| Cache và thứ tự chạy | Lần sau nhanh hơn có thể do dữ liệu nóng |
| Terminal action | count, collect và write không phải cùng lượng công việc |
| Đích ghi và commit | Chi phí sink có thể che lợi ích trong phần SQL |
| Tải đồng thời | Cluster hoặc nguồn bị tranh chấp làm phép đo biến động |

Dùng namespace đầu ra thử nghiệm riêng cho mỗi lần đo khi ghi dữ liệu. Không dọn cache hoặc xóa output của job khác để tạo điều kiện benchmark.

### 9.3. Một ma trận thí nghiệm tối thiểu

Bắt đầu với hai chế độ:

| Chế độ | Thay đổi chính | Mục đích |
|---|---|---|
| A | AQE tắt | Baseline với cùng truy vấn, tài nguyên và mức shuffle ban đầu |
| B | AQE bật | Đo tác động tổng của các quy tắc đang có hiệu lực |

Nếu B khác A, mới tách thêm yếu tố theo triệu chứng:

| Chế độ bổ sung | Giữ AQE bật, thay một yếu tố | Câu hỏi |
|---|---|---|
| C | Tắt coalescing | Lợi ích có chủ yếu từ giảm task nhỏ không? |
| D | Tắt skew join | Task đuôi có phụ thuộc cách tách skew không? |
| E | Tắt adaptive automatic broadcast | Thay join có tạo khác biệt không? |
| F | Đổi parallelismFirst trong thử nghiệm | Chính sách gộp nào hợp mức song song hiện có? |

“Tắt adaptive automatic broadcast” phải hiểu đúng: nếu static planning đã chọn broadcast, tắt ngưỡng adaptive không làm kế hoạch ban đầu tự biến thành sort-merge. Hint broadcast cũng là một yếu tố khác cần kiểm soát.

Sau mỗi thay đổi, tạo truy vấn mới và quan sát lại initial plan. Không dùng cùng một DataFrame đã materialize để đại diện cho mọi chế độ. Các biến thể đo tổng thể cần cùng hợp đồng kết quả; nếu chưa bảo đảm điều đó, dừng kết luận hiệu năng.

### 9.4. Thí nghiệm riêng để quan sát chuyển join

Trong một tiến trình thử nghiệm cô lập, người học có thể thử:

~~~text
spark.sql.autoBroadcastJoinThreshold = -1
spark.sql.adaptive.autoBroadcastJoinThreshold = 16MB
spark.sql.adaptive.enabled = true
~~~

Đây là **cấu hình phòng thực hành để giảm cơ hội static automatic broadcast và cho phép adaptive xét broadcast**, không phải bộ khuyến nghị production. Các hint và lựa chọn join khác vẫn có thể ảnh hưởng; phải xem kế hoạch ban đầu trước khi nói có chuyển đổi.

Một bảng nhỏ chưa bảo đảm được chuyển. Tỷ lệ partition rỗng, điều kiện join, thống kê và việc hình thành stage có thể khiến lựa chọn khác. Nếu muốn kiểm tra skew join riêng, tránh để adaptive broadcast lấy mất cơ hội quan sát shuffled join; thiết kế một thí nghiệm khác, không tăng/giảm ngưỡng ngẫu nhiên cho tới khi thấy tên node mong muốn.

### 9.5. Phân biệt fixture và dữ liệu benchmark

S133 kiểm tra số học và semantics. Một benchmark hữu ích cần snapshot đủ đại diện về:

- Dung lượng sau lọc, chiều rộng hàng và kích thước shuffle thực.
- Số khóa, độ lệch khóa và partition byte.
- Tỷ lệ khớp của join, tính duy nhất của dimension và số hàng đầu ra.
- Loại file, số file, cách partition lưu trữ và phân bố task nguồn.
- Phạm vi tài nguyên mà job thực sự được cấp.

Không nhân bản nguyên cùng một hàng hàng triệu lần rồi giả định đã mô phỏng production. Compression, cardinality và skew có thể khác hoàn toàn. Chỉ tăng tỷ lệ khóa nóng cũng chưa chứng minh block shuffle có thể chia như mong muốn.

## 10. Đánh giá kết quả bằng metric đúng cấp

### 10.1. Ba lớp bằng chứng

Một kết luận đáng tin gồm ba lớp:

1. **Tính đúng:** kết quả đáp ứng hợp đồng, số hàng và tổng kiểm soát phù hợp.
2. **Cơ chế:** initial/final plan và metrics cho thấy quy tắc liên quan đã hoặc chưa áp dụng.
3. **Giá trị thực tế:** thời gian, tài nguyên, độ ổn định hoặc chi phí đáp ứng mục tiêu.

Chỉ có lớp 2 chưa đủ để kết luận nhanh hơn. Chỉ có lớp 3 mà không kiểm tra lớp 1 có thể đang đo một truy vấn bỏ sót dữ liệu.

### 10.2. Các metric nên ghi lại

Spark UI có SQL metrics và chi tiết stage/task cho phép xem thời gian, shuffle, spill, GC và các chỉ số liên quan. Xem [Web UI của Spark 3.5.6](https://spark.apache.org/docs/3.5.6/web-ui.html). Tên metric cụ thể phụ thuộc operator; luôn ghi node/stage và đơn vị.

| Mục | Điều cần nhìn |
|---|---|
| Thời gian toàn action | Từ công việc cùng phạm vi đến hoàn tất, gồm phần ghi khi đó là yêu cầu |
| Thời gian stage | Giai đoạn nào nằm trên đường chạy quan trọng |
| Task duration | Median, percentile cao, max; không chỉ số trung bình |
| Task count | Của đúng stage, tránh cộng lẫn mọi stage |
| Shuffle write/read | Tổng byte và phần đọc lại; local/remote khi có |
| Byte hoặc hàng mỗi partition | Cơ sở đánh giá coalescing/skew |
| Spill/GC/memory | Dấu hiệu task hoặc hash map lớn lên |
| Broadcast | Thời gian, kích thước và build side |
| Tài nguyên thực cấp | Executor, core và thay đổi trong lần chạy |
| Kết quả/commit | Số hàng, hợp đồng schema và trạng thái đầu ra |

Percentile task của stage này không được so trực tiếp với tổng thời gian query. Khi kế hoạch thay đổi số stage, tìm các phần công việc tương ứng và vẫn đối chiếu tổng action.

Đừng dùng tổng executor runtime rồi gọi đó là CPU đã dùng nếu metric không đo CPU. Chi phí tính tiền cũng phụ thuộc mô hình cấp phát của nền tảng. Ghi đúng tên đại lượng thay vì thay một chỉ số sẵn có bằng một khái niệm hấp dẫn hơn.

### 10.3. Lặp phép đo và ghi nhận dao động

Một lần A 120 giây, B 84 giây là chênh lệch quan sát, chưa đủ chứng minh nguyên nhân. Cần các lần chạy có thứ tự được kiểm soát, trạng thái dữ liệu nóng/lạnh rõ và tải nền được ghi nhận.

Có thể báo cáo median cùng khoảng dao động hoặc percentile phù hợp trên tập lần chạy. Ghi số lần chạy; không lấy percentile đáng tin từ vài điểm ít ỏi rồi trình bày như thống kê ổn định.

Nếu AQE cải thiện chủ yếu những batch bị skew, trung bình chung trên mọi ngày có thể che tác dụng. Phân nhóm workload theo mẫu dữ liệu có lý do rõ, không chọn riêng những lần chạy đẹp để kết luận.

## 11. Những vấn đề AQE không tự giải quyết

### 11.1. Sai semantics hoặc chất lượng đầu vào

AQE không làm khóa dimension trở thành duy nhất, không tự chọn phiên bản đúng khi nguồn trùng khóa và không khôi phục hàng đã bị filter sai. Nếu inner join bỏ những khóa chưa có dimension, đó có thể là semantics hiện có của truy vấn, không phải lỗi adaptive.

Trước khi benchmark:

- Kiểm tra cardinality mong muốn của join.
- Định nghĩa cách xử lý null và khóa không khớp.
- Kiểm tra khoảng xử lý, snapshot và schema.
- Dùng tổng kiểm soát hoặc expected độc lập phù hợp.

Nếu kết quả thay đổi bất thường khi bật AQE, điều tra ngay. Không chấp nhận sai số số hàng như một cái giá của tối ưu.

### 11.2. Phụ thuộc vào thứ tự hoặc định danh partition vật lý

Không có ORDER BY thì thứ tự hàng DataFrame không phải hợp đồng ổn định. AQE có thể đổi cách phân bố và đọc dữ liệu; mã vô tình dựa vào thứ tự vật lý có thể lộ lỗi.

Một số điểm cần xem:

- first/last hoặc collect_list khi không có yêu cầu thứ tự đầy đủ.
- Dùng spark_partition_id như một khóa nghiệp vụ.
- Tạo ID từ giả định số partition hoặc vị trí hàng.
- Biểu thức ngẫu nhiên và tính toán không xác định.
- Aggregate float có thể khác ở mức làm tròn khi thứ tự cộng thay đổi.

Đặt khóa sắp xếp và quy tắc phân xử khi thực sự cần thứ tự; chọn kiểu số và tolerance theo yêu cầu miền dữ liệu. S133 dùng Decimal và expected chính xác cho phép cộng đơn giản, nên không dùng vấn đề float để hợp thức hóa khác biệt nghiệp vụ.

### 11.3. Scan quá rộng, UDF chậm hoặc I/O ngoài

AQE không thay cho projection, predicate pushdown hay chọn đúng snapshot. Đọc quá nhiều file/cột có thể là chi phí chính trước khi có thống kê shuffle để thích ứng.

Nếu phần chậm là Python UDF tính toán đắt hoặc gọi API ngoài, việc đổi join có thể không tác động nhiều. Cần đo operator liên quan và cân nhắc lại biểu thức, batching hoặc adapter I/O.

Một executor bị GC kéo dài, mạng chậm hoặc nguồn lưu trữ bị giới hạn cũng không nên được mặc định gọi là skew join.

### 11.4. Output file và compaction

Gộp task đọc shuffle có thể ảnh hưởng phần ghi downstream, nhưng số task không luôn bằng số file cuối. partitionBy khi ghi, nhiều partition lưu trữ, quy tắc writer và các ranh giới khác đều ảnh hưởng.

REBALANCE là một hint riêng có thể giúp phân bố output ở mức best effort và phụ thuộc AQE; xem [Partitioning Hints 3.5.6](https://spark.apache.org/docs/3.5.6/sql-ref-syntax-qry-select-hints.html#partitioning-hints). Nó không cam kết mọi file có đúng advisory size, cũng không thay thế công việc compact các file đã ghi trong lịch sử.

Không dùng coalesce(1) như bằng chứng AQE đã tối ưu output. Đây là quyết định khác có thể tạo một điểm nghẽn nối tiếp.

### 11.5. Structured Streaming

Không suy từ thí nghiệm batch rằng AQE sẽ thay đổi tùy ý các partition của truy vấn streaming có state. Ở mốc Spark 3.5.6, điều kiện chèn adaptive plan loại các logical plan streaming trong [InsertAdaptiveSparkPlan](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/adaptive/InsertAdaptiveSparkPlan.scala).

Một công việc batch thực hiện bên trong một cơ chế như foreachBatch cần được đánh giá theo chính session, kế hoạch và cấu hình có hiệu lực của nó. Không xem đó là bảo đảm AQE của toàn luồng streaming. State store, checkpoint, watermark và restart có hợp đồng riêng.

## 12. Chẩn đoán theo triệu chứng

| Quan sát | Giả thuyết cần kiểm tra | Bằng chứng tiếp theo |
|---|---|---|
| AQE bật nhưng không có adaptive node | Query không có cấu trúc phù hợp, không hỗ trợ hoặc quan sát sai execution | Cấu hình thực, plan đầy đủ, log và action thật |
| Có adaptive node nhưng plan gần như giữ nguyên | Kế hoạch đầu đã phù hợp hoặc chưa đạt điều kiện đổi | Kích thước runtime, initial join, ngưỡng và hints |
| Vẫn nhiều task nhỏ | Sai stage đang xem, chính sách parallelism, yêu cầu phân bố hoặc coalescing không có hiệu lực | AQEShuffleRead, cấu hình và byte/task |
| Không chuyển broadcast dù bảng “nhỏ” | Đo kích thước khác, join/hint không phù hợp, tỷ lệ partition rỗng hoặc chưa đủ runtime stats | Build side, thống kê stage và initial plan |
| Không tách khóa rất nóng | Không vượt ngưỡng byte, không đúng shuffled join hoặc block không chia được | Kích thước partition và điều kiện skew |
| Task ít hơn nhưng query chậm hơn | Giảm song song, task lớn gây spill hoặc bottleneck khác | Timeline, memory, spill, tải cluster |
| Task đuôi giảm nhưng tổng shuffle tăng | Dữ liệu phía khớp bị lặp khi chia skew | Split/replication và tổng tài nguyên |
| Đầu ra tăng nhiều lần | Khóa dimension trùng hoặc join nhiều–nhiều | Kiểm tra cardinality và tính duy nhất |
| Kế hoạch có đổi nhưng tổng thời gian không giảm | Scan hoặc sink chiếm phần lớn, overhead adaptive hoặc tải nền | Phân rã thời gian toàn action |

Một thay đổi cấu hình tốt phải gắn với hàng cụ thể trong bảng chẩn đoán, một giả thuyết và phép đo xác nhận. Không chỉnh nhiều ngưỡng cùng lúc chỉ để giảm một con số trên UI.

## 13. Đưa kết quả đánh giá vào vận hành

### 13.1. Chọn theo mục tiêu của workload

Một pipeline mart phải hoàn tất trước giờ phục vụ báo cáo có thể ưu tiên giảm thời gian đuôi. Một tác vụ nền không gấp có thể ưu tiên tổng tài nguyên. Cùng một cấu hình có thể tạo đánh đổi khác nhau giữa hai workload.

Quyết định nên ghi rõ:

- Workload và snapshot đại diện đã dùng.
- Cấu hình trước/sau, cơ chế AQE đã quan sát.
- Điều kiện đối chiếu kết quả.
- Mức cải thiện và dao động.
- Chi phí hoặc rủi ro bộ nhớ phát sinh.
- Phạm vi triển khai và điều kiện quay về cấu hình đã kiểm chứng.

Không nâng ngưỡng toàn hệ thống từ kết quả của một query nhỏ. Một batch khác có dimension hoặc hàng rộng hơn có thể phản ứng khác.

### 13.2. Theo dõi đủ để giải thích thay đổi

Trong DataOps, lưu phiên bản artifact, phiên bản runtime, snapshot nguồn, phạm vi batch, cấu hình liên quan và query ID. Khi cần điều tra, chúng kết nối thay đổi mã, dữ liệu và execution.

Theo dõi cả dấu hiệu dữ liệu lẫn tài nguyên:

- Số hàng sau lọc và sau join.
- Tính duy nhất của khóa dimension và tỷ lệ không khớp.
- Kích thước shuffle và phân bố byte/task.
- Loại join và tình trạng coalescing/skew khi có thể thu thập.
- Thời gian hoàn tất, thất bại, OOM, retry và spill.

Một ngày không còn chuyển broadcast có thể chỉ vì dimension tăng hợp lệ. Không báo regression chỉ từ việc tên join thay đổi; xem mục tiêu thời gian, bộ nhớ và dữ liệu thực tế.

### 13.3. Rollout có phạm vi và phép đối chiếu

Thử trên job hoặc batch đại diện trong môi trường thích hợp, kiểm tra kết quả trước khi mở rộng. Khi ghi đầu ra so sánh, dùng namespace riêng hoặc cơ chế công bố thử nghiệm được dự án hỗ trợ.

AQE không phải cơ chế giao dịch, retry idempotent hay phục hồi dữ liệu. Việc job có kế hoạch cuối tốt hơn không thay điều kiện commit, kiểm tra chất lượng và công bố mart của pipeline.

## 14. Bài tập thực hành

Các bài dưới đây độc lập. Không gộp dữ liệu sửa đổi của bài này vào expected của bài khác.

### Bài 1 — Khóa nóng trong fixture nhỏ

S133 có 70% hàng ở customer_id=0 nhưng không thấy skew join split. Một người kết luận skewJoin.enabled đã hỏng.

Hãy nêu ít nhất ba điều phải kiểm tra trước khi kết luận. Dữ liệu 70% cho biết điều gì và chưa cho biết điều gì?

### Bài 2 — Ngưỡng phát hiện skew

Một ca độc lập có:

~~~text
median_size = 40 MiB
skew_factor = 5
absolute_threshold = 128 MiB
~~~

Xét các partition 180 MiB, 200 MiB và 240 MiB. Partition nào vượt điều kiện kích thước? Nếu một partition vượt, có bảo đảm số split cụ thể không?

Đây là cấu hình giả định của bài tập, không phải toàn bộ mặc định Spark.

### Bài 3 — Kế hoạch cuối và kết quả

Một truy vấn có Initial Plan là SortMergeJoin, Final Plan là BroadcastHashJoin, isFinalPlan=true. Chưa có kết quả đối chiếu và chưa có thời gian/metrics.

Có thể kết luận những gì? Còn thiếu gì để nói “AQE cải thiện job và đầu ra đã được công bố đúng”?

### Bài 4 — Dimension trùng

Giữ facts S133, nhưng dimension có thêm một bản sao của hàng customer_id=0, segment='priority'. Vẫn dùng inner join và groupBy như cũ.

Tính số hàng sau join, order_count và net_total theo segment. AQE có nên tự loại bản sao không?

### Bài 5 — Phân biệt cải thiện thời gian và tài nguyên

Bảng sau là **số liệu giả định để tập phân tích**, không phải benchmark đã chạy. Giả sử hai chế độ có cùng kết quả và đây là các giá trị đại diện đã được xác minh qua những lần chạy có kiểm soát:

| Đại lượng | AQE tắt | AQE bật |
|---|---:|---:|
| Thời gian hoàn tất cùng action | 120 giây | 84 giây |
| Thời gian task lớn nhất của stage join tương ứng | 45 giây | 12 giây |
| Tổng thời gian chạy các task trên toàn query | 3600 giây | 4320 giây |

Tính mức giảm thời gian toàn action, hệ số nhanh hơn và mức thay đổi tổng task runtime. Có thể nói chi phí tính tiền giảm theo cùng tỷ lệ không?

### Bài 6 — Muốn đúng 10 partition cuối

Một job shuffle 640 MiB, advisory size 64 MiB. Người phát triển khẳng định AQE phải tạo đúng 10 partition.

Chỉ ra vì sao phép chia này chưa đủ. Cần xem thêm những cấu hình và yêu cầu nào?

### Bài 7 — Loại mất dimension

Ca độc lập: bỏ hàng customer_id=0 khỏi dimension gốc S133. AQE bật và truy vấn dùng inner join.

Expected của mart là gì? Vì sao không được gọi đây là lỗi AQE làm mất 700 hàng?

## 15. Đáp án và hướng tự đối chiếu

### Bài 1

70% là tỷ lệ số hàng của một khóa, chưa phải kích thước byte của partition shuffle. Cần xem:

- Join cuối có phải loại shuffled join và hình dạng được hỗ trợ để tách skew không, hay đã chuyển broadcast?
- Partition có vượt cả ngưỡng tương đối lẫn ngưỡng tuyệt đối không?
- Có block phù hợp để chia và các yêu cầu kế hoạch cho phép không?
- Có đang xem đúng execution/stage sau action không?
- Cấu hình AQE/skew thực tế có hiệu lực trong session đó không?

Với 1.000 hàng nhỏ, không kích hoạt ngưỡng hàng trăm MiB là điều bình thường. Không hạ ngưỡng production chỉ để fixture này hiện chữ skew.

### Bài 2

Ngưỡng là max(40×5, 128) = 200 MiB. Điều kiện là **lớn hơn**, nên:

- 180 MiB: không vượt.
- 200 MiB: bằng ngưỡng, không vượt.
- 240 MiB: vượt điều kiện kích thước.

240 MiB chỉ là ứng viên theo kích thước; loại join, cách chia block, target và yêu cầu phân bố còn quyết định việc tách. Không suy ra chính xác số split từ 240/64.

### Bài 3

Có bằng chứng kế hoạch vật lý đã đổi từ loại join này sang loại join khác trong execution đang xét và adaptive plan đã được chốt. Chưa chứng minh chạy nhanh hơn hoặc tiết kiệm tài nguyên.

Cần đối chiếu kết quả/schema, phạm vi đầu vào, thời gian và metrics cùng action, dao động giữa các lần chạy, cùng trạng thái ghi/commit nếu có output. isFinalPlan=true không thay thế trạng thái công bố dữ liệu của pipeline.

### Bài 4

Mỗi hàng fact của customer_id=0 khớp hai hàng dimension, nên 700 fact đó tạo 1.400 hàng join. 300 fact thuộc các khóa còn lại vẫn tạo 300 hàng.

| segment | order_count | net_total |
|---|---:|---:|
| priority | 1400 | 140000.00 |
| standard | 300 | 30000.00 |

Tổng sau join là 1.700 hàng; tổng net là 170000.00. AQE phải bảo toàn semantics của join, không tự xóa hàng dimension chỉ để làm đầu ra “đẹp”.

Nếu nghiệp vụ yêu cầu dimension duy nhất, kiểm tra khóa và quyết định xử lý trùng trước join. Việc đó thuộc hợp đồng dữ liệu.

### Bài 5

- Thời gian giảm: (120−84)/120 = 30%.
- Hệ số nhanh hơn: 120/84 ≈ 1,43 lần.
- Tổng task runtime tăng: (4320−3600)/3600 = 20%.

Task đuôi giảm phù hợp với một khả năng giảm straggler, nhưng cần kế hoạch/metrics để gán cho quy tắc cụ thể. Tài nguyên tổng có thể tăng do cách chia hoặc đọc lặp.

Tổng task runtime không tự bằng CPU time hay đơn vị tính tiền của nền tảng. Không kết luận chi phí giảm 30%. Quyết định còn phụ thuộc mục tiêu thời gian, tài nguyên cấp phát và mô hình chi phí.

### Bài 6

advisory size là mốc tư vấn, không phải phép chia tạo partition cố định. Cần xét parallelismFirst, số partition ban đầu, phân bố byte theo partition, khả năng gộp liền kề, các nhánh cần phối hợp và yêu cầu phân bố của operator.

Khi có skew split hoặc các shuffle khác, số task tại từng stage cũng có thể khác. Nếu hệ thống downstream có một yêu cầu chính xác về số output, phải thiết kế và kiểm chứng riêng; không gán yêu cầu đó cho AQE.

### Bài 7

Inner join không có đối tác dimension cho 700 hàng khóa 0 nên chỉ còn:

| segment | order_count | net_total |
|---|---:|---:|
| standard | 300 | 30000.00 |

Đây là semantics của inner join với dữ liệu mới. Nếu cần giữ cả các đơn chưa có dimension, phải chọn chính sách nghiệp vụ phù hợp, chẳng hạn left join cùng nhãn chưa phân loại và cổng theo dõi tỷ lệ không khớp. Không đổi loại join chỉ để phục hồi một tổng kiểm soát mà chưa xác định yêu cầu.

## 16. Tự kiểm tra trước khi chốt cấu hình

- Đã ghi nhận runtime, cấu hình có hiệu lực và snapshot nguồn?
- Đã xác nhận expected hoặc các điều kiện chất lượng độc lập?
- Initial và final plan thuộc cùng action/execution cần đánh giá?
- Đã chỉ ra cơ chế cụ thể thay đổi, hoặc giải thích hợp lý vì sao không đổi?
- Metric được so ở đúng stage/operator và có đơn vị rõ?
- Terminal action, cache, tài nguyên và thứ tự chạy có thể so sánh?
- Đã phân biệt thời gian hoàn tất với tài nguyên tổng và chi phí tính tiền?
- Đã kiểm tra batch lớn, dữ liệu lệch và rủi ro bộ nhớ phù hợp phạm vi triển khai?
- Đầu ra ghi/commit và retry vẫn đáp ứng hợp đồng của pipeline?
- Quyết định có phạm vi áp dụng và điều kiện quay về cấu hình đã kiểm chứng?

AQE nên được xem như một cộng sự điều chỉnh kế hoạch theo thông tin runtime trong những ranh giới được hỗ trợ. Người vận hành vẫn cần xác định dữ liệu đúng, công việc cần làm và bằng chứng cho thấy thay đổi đó có ích với workload của mình.
