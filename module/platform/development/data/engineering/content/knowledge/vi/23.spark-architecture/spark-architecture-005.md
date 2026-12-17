# Phân tích partition và phân bố dữ liệu trên các executor

Một Spark application có nhiều executor vẫn có thể chỉ sử dụng một phần nhỏ tài nguyên nếu dữ liệu được chia thành quá ít phần hoặc một phần quá lớn. Ngược lại, tăng partition rất nhiều có thể tạo hàng loạt task nhỏ và thêm overhead mà không giải quyết được một khóa nóng. Để chọn cách xử lý, cần biết dữ liệu được chia ở bước nào, task nào xử lý phần đó và phần việc được đặt trên executor nào trong lần chạy thực tế.

Partition là đơn vị chia dữ liệu của một RDD hoặc một phần kế hoạch DataFrame. Executor là tiến trình thực thi task; nó không sở hữu vĩnh viễn những partition cùng số thứ tự. Phân tích đúng phải tách **cách chia dữ liệu**, **cách lập lịch công việc** và **vị trí các block dữ liệu đang có**.

Bài học thuộc chương **Kiến trúc Spark** của module **DATA_ENGINEERING**. Nội dung giúp vận hành các luồng biến đổi trong warehouse/lakehouse, điều tra chậm hoặc lệch tải, tổ chức ghi đầu ra và kết nối bằng chứng Spark với điều phối/chất lượng DataOps. Khi dbt hoặc một công cụ khác tạo query trên Spark, cách phân chia công việc vẫn phụ thuộc kế hoạch Spark thực tế, không được xác định chỉ bằng tên model hay lịch job.

Sau bài học, người học có thể:

- Phân biệt partition xử lý, partition lưu trữ, shuffle partition và executor.
- Đo phân bố theo số dòng, số byte, thời gian và tài nguyên mà không nhầm chúng là cùng một chỉ số.
- Giải thích vì sao cùng số partition vẫn có thể cho tải rất khác nhau.
- Chọn giữa giữ nguyên, repartition, coalesce, thay khóa phân bố hoặc tối ưu thích ứng theo giả thuyết cụ thể.
- Kiểm tra tính đúng dữ liệu và tác động chi phí sau mỗi thay đổi cách phân chia.

> Mọi cấu hình, code, sơ đồ, số liệu đo và kết quả trong bài là ví dụ học tập, chưa được thực thi. Ví dụ PySpark cổ điển và nguồn đối chiếu dùng Spark 3.5.6 để cố định ngữ cảnh, không phải khuyến nghị phiên bản mới nhất. Không có số partition, kích thước hoặc ngưỡng skew nào trong bài được đưa ra như mặc định tối ưu cho production. Spark Connect, runtime được quản lý và phiên bản khác cần đối chiếu khả năng/API tương ứng.

## 1. “Partition” có nhiều nghĩa

| Khái niệm | Nó chia hoặc mô tả cái gì? | Không nên đồng nhất với |
|---|---|---|
| Partition của RDD/DataFrame ở một điểm kế hoạch | Các phần dữ liệu để tính toán phân tán | Một executor cố định |
| Partition đầu vào/scan | Các phần đọc được nguồn và kế hoạch scan tạo ra | Một file nguồn bắt buộc |
| Shuffle partition | Miền dữ liệu sau một lần phân phối lại | Một partition đầu vào có cùng ID |
| Partition lưu trữ/bảng | Cách tổ chức dữ liệu theo cột/transform ở lớp lưu | Một task hoặc một file duy nhất |
| Block cache | Một phần dữ liệu đã được materialize và giữ theo storage level | Một bản ghi lâu dài trong bảng đầu ra |
| Executor | Tiến trình được cấp tài nguyên để chạy task và giữ dữ liệu liên quan | Một partition hay một node vật lý duy nhất |

Một partition lưu trữ theo ngày có thể chứa nhiều file; một lần đọc có thể tạo nhiều task hoặc gom nhiều file nhỏ vào một phần đọc. Sau join hoặc aggregate, dữ liệu có thể được chia lại theo một khóa khác hoàn toàn. Vì thế, nói “bảng có 30 partition” mà không chỉ lớp nào chưa đủ để tính số task hoặc mức song song.

### 1.1 Partition chỉ có nghĩa trong một ngữ cảnh dữ liệu

Partition 0 của RDD A không mặc định là cùng dữ liệu hoặc cùng executor với partition 0 của RDD B. Sau shuffle, ID partition thuộc bố cục mới. Một query khác hoặc AQE có thể tạo cách chia khác.

Không dùng partition ID làm khóa nghiệp vụ, định danh lâu dài của bản ghi hoặc bằng chứng một record luôn ở cùng máy. Nó có ích để phân tích một điểm thực thi đã được xác định, trong phạm vi kế hoạch và lần chạy tương ứng.

### 1.2 Dữ liệu có thể chưa tồn tại vật lý ở mọi partition

Một DataFrame/RDD có thể mới là mô tả tính toán, chưa materialize đầy đủ. Biết đối tượng có một số partition không chứng minh các partition đó đã được đọc, cache hoặc ghi ra nơi bền vững.

Nếu một action chỉ cần một phần dữ liệu, không tự suy mọi partition đã hoàn tất tính toán. Nếu gọi cache/persist, dữ liệu thường được giữ khi được tính theo đường thực thi; việc yêu cầu cache không phải bằng chứng mọi block đang có và còn dùng được.

## 2. Partition liên hệ với task và executor ra sao?

### 2.1 Task xử lý phần việc của partition trong stage

Ở mức task thông thường, một stage lập những đơn vị xử lý theo partition cần thực hiện. Một task có thể đọc rất nhiều dòng hoặc không có dòng đầu ra sau filter. Số task logic không được suy từ số dòng nghiệp vụ.

Một executor có thể xử lý nhiều partition theo thời gian và nhiều task đồng thời nếu được cấp tài nguyên phù hợp. Một partition có thể được tính lại ở executor khác khi retry, cache mất hoặc scheduler chọn vị trí khác. Mô tả vai trò executor/task nằm trong [Spark Cluster Mode Overview](https://spark.apache.org/docs/3.5.6/cluster-overview.html).

Nếu application có 12 partition cần xử lý và 4 slot đủ điều kiện, có thể cần nhiều đợt task. Không phải phải có 12 executor, và cũng không phải 4 slot làm số partition tự đổi thành 4.

### 2.2 Một slot là một giả định tài nguyên, không phải một máy

Trong một ví dụ chỉ cần CPU, số slot có thể ước lượng từ tổng tài nguyên executor và CPU mà mỗi task yêu cầu. Nhưng GPU, resource profile, locality và mức tài nguyên thực được cấp có thể làm concurrency khác đi.

Khi nói “4 slot” trong bài, hiểu là có thể chạy tối đa bốn task đang xét đồng thời theo điều kiện đã cho, không phải một lời khẳng định chung về mọi executor có 4 core. Driver core cũng không tự được cộng vào tài nguyên xử lý task của executor.

### 2.3 Vị trí task và vị trí dữ liệu không hoàn toàn giống nhau

Dữ liệu đầu vào có thể ở HDFS, object storage hoặc một nguồn khác. Cache block hoặc shuffle block có thể nằm ở executor/dịch vụ liên quan theo cấu hình. Task được lập ở một vị trí và có thể đọc dữ liệu cục bộ hoặc qua mạng.

Vì vậy câu “partition Q0 ở executor E1” cần được làm rõ:

- Task đang xử lý Q0 chạy trên E1 trong attempt nào?
- Cache block của Q0 đang có một bản ở E1 hay nhiều bản ở nhiều nơi?
- Shuffle block mà task Q0 phải đọc được sinh ở những executor nào?
- Đang nói vị trí lưu bền vững của đầu vào hay một dữ liệu tạm trong application?

Không có một ánh xạ duy nhất, bất biến từ partition tới executor cho mọi ý nghĩa trên.

```mermaid
flowchart LR
    P0["Partition P0"] --> T0["Task attempt cho P0"]
    P1["Partition P1"] --> T1["Task attempt cho P1"]
    P2["Partition P2"] --> T2["Task attempt cho P2"]
    T0 --> E1["Executor E1"]
    T1 --> E2["Executor E2"]
    T2 --> E1
    S["Nguồn / cache / shuffle block"] -- "Đọc theo kế hoạch" --> E1
    S -- "Đọc theo kế hoạch" --> E2
```

Đây là một cách gán task giả định ở một thời điểm. Nếu task P1 được thử lại trên E1, dữ liệu logic cần xử lý vẫn thuộc P1, còn vị trí thực thi đã đổi. Không tạo một khóa dữ liệu bằng cách ghép executor ID vào order_id chỉ để ghi nhận sự thay đổi đó.

## 3. Tình huống học tập: 12 đơn và một khóa nóng

Fixture **S81** là một snapshot cố định gồm 12 đơn. Mỗi order_id không null và xuất hiện đúng một lần. Customer_key chỉ có HOT, A và B; HOT là một ký hiệu để học phân bố, không phải một giá trị cần đặc biệt xử lý trong mọi hệ thống thực.

Tất cả đơn đều thuộc tập hợp mà bài cần xử lý; không có filter trạng thái hoặc bản ghi bị loại. Net amount dùng **training_amount_unit**, không phải tiền tệ thực. Bài không cung cấp thanh toán, thuế hoặc dữ liệu hạch toán. Tổng net chỉ là một phép đối chiếu giữ nguyên dữ liệu qua thay đổi bố cục.

### 3.1 Bố cục ban đầu L0

| Partition | Order | Customer key | Net |
|---|---|---|---:|
| P0 | O1201 | HOT | 10 |
| P0 | O1202 | HOT | 20 |
| P0 | O1203 | HOT | 30 |
| P0 | O1204 | HOT | 40 |
| P0 | O1205 | HOT | 50 |
| P0 | O1206 | HOT | 60 |
| P1 | O1207 | HOT | 70 |
| P1 | O1208 | HOT | 80 |
| P2 | Không có dòng | — | — |
| P3 | O1209 | A | 90 |
| P3 | O1210 | A | 100 |
| P3 | O1211 | B | 110 |
| P3 | O1212 | B | 120 |

L0 có số dòng theo partition là **[6, 2, 0, 4]**, tổng 12. Net tương ứng là **[210, 150, 0, 420]**, tổng 780.

Theo khóa nghiệp vụ:

| Customer key | Số đơn | Tổng net |
|---|---:|---:|
| HOT | 8 | 360 |
| A | 2 | 190 |
| B | 2 | 230 |

Tỷ trọng HOT theo số dòng là 8/12 ≈ 66.7%. Net lớn ở P3 không làm P3 tự trở thành partition có nhiều byte hoặc thời gian nhất: net là giá trị nghiệp vụ, không phải số đo kích thước.

### 3.2 Bố cục L1 gom cùng customer key

Bài đặt một hàm phân vùng học tập tường minh:

```text
h(HOT) = 0
h(A)   = 1
h(B)   = 2
Số partition đích = 4
```

Đây không phải kết quả hash mặc định của Spark. Theo hàm này, sau khi chuyển tất cả dòng tới partition tương ứng, L1 có:

| Partition mới | Customer key | Số dòng | Tổng net |
|---|---|---:|---:|
| Q0 | HOT | 8 | 360 |
| Q1 | A | 2 | 190 |
| Q2 | B | 2 | 230 |
| Q3 | Không có dòng | 0 | 0 |

L1 vẫn có 4 partition, nhưng vector số dòng đổi từ [6,2,0,4] thành **[8,2,2,0]**. Tổng dòng và tổng net vẫn 12/780. Cùng số partition không có nghĩa cùng phân bố hoặc cùng mức song song hữu ích.

Nếu task downstream phải xử lý từng dòng của HOT trong Q0, phần đó chỉ có một partition theo bố cục L1. Thêm nhiều executor không tự chia Q0 thành những phần độc lập. Nếu thao tác downstream là aggregate có thể kết hợp cục bộ, lượng dữ liệu thật qua shuffle có thể khác số dòng đầu vào; vì vậy cần xét operator chứ không chỉ tần suất khóa.

### 3.3 Chỉ số phân bố đơn giản

Với toàn bộ partition, kể cả rỗng:

| Bố cục | Mean số dòng | Median số dòng | Max | Max/median |
|---|---:|---:|---:|---:|
| L0 | 3 | 3 | 6 | 2 |
| L1 | 3 | 2 | 8 | 4 |

Median L0 là (2 + 4)/2 = 3; median L1 là (2 + 2)/2 = 2. Mean không đổi vì tổng dòng và số partition không đổi. Tỷ số chỉ giúp mô tả độ lệch ở phép đo này, không tự quyết định có cần tối ưu hay định nghĩa một ngưỡng skew phổ quát.

Nếu median bằng 0, không được chia rồi trình bày một con số hữu hạn tùy ý. Hãy báo trường hợp nhiều partition rỗng, tỷ lệ không rỗng và các quantile phù hợp. Nếu chỉ quan sát partition không rỗng, phải ghi rõ mẫu số khác để tránh so hai báo cáo không cùng định nghĩa.

### 3.4 Hai câu hỏi độc lập

“L1 giữ nguyên dữ liệu không?” và “L1 có chạy nhanh hơn không?” cần bằng chứng khác nhau. Kiểm tra count/khóa/net hỗ trợ câu hỏi thứ nhất. Kế hoạch, số byte, thời gian task, shuffle, spill và tài nguyên hỗ trợ câu hỏi thứ hai.

S81 quá nhỏ để làm benchmark. Các bố cục trong bài chỉ giúp giải thích nguyên lý và luyện phép đối chiếu. Không dùng kết quả tính tay 12 dòng để chọn kích thước partition cho hàng TB dữ liệu.
## 4. Đo phân bố tại một điểm dữ liệu xác định

### 4.1 Luôn ghi vị trí trong kế hoạch

Một báo cáo “partition lệch” cần nói lệch ở scan trước filter, sau filter, sau một Exchange hay trước bước ghi. Bố cục có thể đổi giữa các vị trí đó. Số partition của một DataFrame trung gian không tự mô tả task của mọi action downstream.

Hồ sơ phép đo nên giữ application, query/action, stage/attempt nếu có, revision, snapshot đầu vào và cấu hình ảnh hưởng phân chia. Một thay đổi nguồn hoặc AQE có thể làm kết quả khác giữa hai lần action; không so chúng như cùng một trạng thái nếu chưa xác minh.

Để tránh gây thêm tải không cần thiết, ưu tiên metric sẵn có từ lần thực thi cần điều tra. Chỉ thêm probe/action khi nó trả lời một câu hỏi còn thiếu; count toàn dữ liệu hoặc gom thống kê cũng là công việc thật.

### 4.2 RDD: trả một bản thống kê cho mỗi partition

Đoạn code dưới đây tạo L0 của S81 trong một SparkContext cổ điển `sc` đã có và thu thống kê nhỏ, chưa thực thi:

```python
partition_groups = [
    [
        ("O1201", "HOT", 10),
        ("O1202", "HOT", 20),
        ("O1203", "HOT", 30),
        ("O1204", "HOT", 40),
        ("O1205", "HOT", 50),
        ("O1206", "HOT", 60),
    ],
    [("O1207", "HOT", 70), ("O1208", "HOT", 80)],
    [],
    [
        ("O1209", "A", 90),
        ("O1210", "A", 100),
        ("O1211", "B", 110),
        ("O1212", "B", 120),
    ],
]

orders = sc.parallelize(partition_groups, 4).flatMap(lambda group: group)


def summarize_partition(partition_id, rows):
    row_count = 0
    net_total = 0
    for order_id, customer_key, net_amount in rows:
        row_count += 1
        net_total += net_amount
    yield (partition_id, row_count, net_total)


stats_l0 = orders.mapPartitionsWithIndex(summarize_partition).collect()
```

Hàm duyệt iterator, không chuyển toàn bộ partition thành list để đếm. Nó yield một dòng ngay cả khi iterator rỗng, nên P2 được ghi rõ `(2, 0, 0)`. Collect ở đây chỉ nhận bốn bản thống kê học tập, không thu cả một dataset production về driver.

API [RDD.mapPartitionsWithIndex](https://spark.apache.org/docs/3.5.6/api/python/reference/api/pyspark.RDD.mapPartitionsWithIndex.html) cung cấp chỉ số partition cho hàm xử lý từng partition. Chỉ số đó không phải executor ID. Nếu có nhiều partition, ngay cả metadata tổng hợp cũng cần giới hạn hoặc lưu theo cách phù hợp thay vì mặc định collect mọi thứ.

Để tạo L1 theo đúng hàm học tập:

```python
def fixture_partition(customer_key):
    return {"HOT": 0, "A": 1, "B": 2}[customer_key]


by_customer = (
    orders
    .map(lambda row: (row[1], row))
    .partitionBy(4, fixture_partition)
    .values()
)

stats_l1 = by_customer.mapPartitionsWithIndex(summarize_partition).collect()
```

Đoạn này không aggregate hay loại duplicate; nó thay cách phân bố các dòng nguyên vẹn. Khi đi qua shuffle, các dòng cùng customer_key được đưa về một miền partition theo hàm đã chọn. Output mong đợi theo tay là Q0 8/360, Q1 2/190, Q2 2/230, Q3 0/0.

Một action đo ở L0 và action đo L1 có thể tạo công việc khác nhau; code trên không cố định số job/stage hoặc vị trí executor. Nó cũng không đo số byte thật của representation trong shuffle/cache. Kết luận được giới hạn ở các trường thống kê mà hàm thực sự tính.

### 4.3 DataFrame: gắn partition ID quan sát trước tổng hợp

Với một DataFrame đã có tên `df`, chứa order_id/customer_key/net_amount tương ứng, một probe minh họa có thể là:

```python
from pyspark.sql import functions as F

observed = df.withColumn("_probe_partition_id", F.spark_partition_id())
partition_summary = (
    observed
    .groupBy("_probe_partition_id")
    .agg(
        F.count(F.lit(1)).alias("row_count"),
        F.sum("net_amount").alias("net_total"),
    )
)
```

`_probe_partition_id` cần được hiểu là giá trị được tính tại vị trí đó của dữ liệu, trước phần tổng hợp thống kê. Chính groupBy có thể cần Exchange riêng; partition chứa dòng thống kê đầu ra không nhất thiết là partition mà giá trị `_probe_partition_id` mô tả.

Hàm [spark_partition_id](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.functions.spark_partition_id.html) có tính phụ thuộc cách phân chia/lập lịch và không phải khóa ổn định của dữ liệu. Kiểm tra physical plan và lần action tương ứng để biết probe đang quan sát phần nào. Không lưu ID này làm thuộc tính nghiệp vụ rồi kỳ vọng nó giữ nguyên qua mọi repartition hoặc action.

Một partition rỗng không có dòng để phát ra một `_probe_partition_id`, nên bảng groupBy chỉ liệt kê những partition có dữ liệu quan sát. Nếu cần đủ cả rỗng, phải ghép với tập partition thực tế của đúng điểm/lần chạy hoặc dùng cách đo RDD phù hợp với runtime. Không tự điền 0 từ một số partition ban đầu nếu AQE/kế hoạch cuối đã thay đổi phạm vi.

Trong PySpark cổ điển, các API RDD có thể hỗ trợ quan sát partition, nhưng chuyển từ DataFrame sang RDD và thêm action có chi phí/hành vi riêng. Không giả định mọi API `.rdd` có sẵn trong Spark Connect hoặc dịch vụ client/server khác.

### 4.4 Không đo kích thước partition bằng tổng giá trị kinh doanh

Tổng net 420 của P3 không có đơn vị byte. Số lượng customer distinct cũng không phải byte. Nếu cần đánh giá dung lượng, dùng số đo của scan, shuffle, cache hoặc một estimator đã nêu rõ representation.

Một ước lượng độ dài JSON/chuỗi serialize chỉ là proxy của representation đó. Nó không tự bằng kích thước nén trên storage, bộ nhớ giải nén, hash table khi join hoặc đối tượng Python trong UDF. Cần ghi nguồn/đơn vị của mỗi phép đo và hạn chế của nó.

## 5. Số dòng, số byte và lượng công việc có thể lệch khác nhau

### 5.1 Các trục đo độc lập

| Trục | Ví dụ số đo | Câu hỏi phù hợp |
|---|---|---|
| Số dòng | Count trên partition quan sát | Dữ liệu chia có đều theo lượng bản ghi không? |
| Dung lượng đầu vào | Input bytes theo task/scan | Mỗi phần đọc có lớn khác nhau không? |
| Dung lượng shuffle | Shuffle read/write bytes/records | Sau Exchange, phần nào nhận/gửi nhiều dữ liệu? |
| Bộ nhớ và spill | Peak execution memory/spill theo chỉ số runtime | Representation/tính toán có gây áp lực bộ nhớ không? |
| Thời gian | Task duration, CPU, GC, fetch wait khi có | Phần việc nào đang quyết định thời gian hoàn tất? |
| Vị trí | Executor, host, locality của attempt | Có liên hệ với node hoặc nguồn dữ liệu cụ thể không? |

Dòng có mảng, chuỗi hoặc payload lớn có thể tốn nhiều byte hơn một dòng nhỏ. Hai partition cùng số byte đọc có thể có chi phí CPU khác nhau nếu một phía chạy biểu thức/UDF nặng hoặc sinh nhiều hàng khi join. “Phân bố đều” luôn cần đi kèm trục đang xét.

### 5.2 Ca dung lượng M81, độc lập với S81

Xét một bộ thống kê học tập khác, **M81**, gồm bốn partition scan. Mỗi partition có 1 triệu dòng; input bytes đã đo theo giả định là:

| Partition scan | Số dòng | Input MiB | Thời gian task giả định |
|---|---:|---:|---:|
| V0 | 1,000,000 | 64 | 4 giây |
| V1 | 1,000,000 | 64 | 4 giây |
| V2 | 1,000,000 | 64 | 4 giây |
| V3 | 1,000,000 | 640 | 40 giây |

MiB ở đây bằng 2^20 byte. M81 không phải phóng to 12 đơn S81 và không cung cấp tổng net; không cộng các ca lại thành một dataset. Thời gian được cho để tính lịch, không là kết quả benchmark hay quy luật byte luôn quyết định runtime.

Theo số dòng, max/median = 1. Theo input bytes, max/median = 640/64 = 10. Tổng input là 832 MiB, mean 208 MiB, median 64 MiB. Một báo cáo chỉ row_count sẽ không thấy lệch dung lượng này.

Nếu có bốn slot từ đầu, bốn task bắt đầu cùng lúc và không overhead/retry, stage kéo dài 40 giây trong lịch giả định. Tổng task duration là 52 task-seconds. Ba slot rảnh sau giây 4 không tự chia tiếp V3; một logical partition quá lớn vẫn có thể giữ đuôi dài.

### 5.3 Tính một số partition để đặt giả thuyết

Với 832 MiB và một kích thước ứng viên học tập 128 MiB ở cùng representation, phép ước lượng là:

```text
N_ước_lượng = ceil(832 / 128) = 7
```

Con số 7 không tự bảo đảm mỗi partition không vượt 128 MiB. Nó chỉ là một giả thuyết về mức chia trung bình nếu có cách phân bố đủ tốt. Key skew, file không thể split, range sampling hoặc representation khác có thể làm kết quả không như dự kiến.

Một biến thể lý tưởng có thể chia thành sáu phần 128 MiB và một phần 64 MiB, với cùng tốc độ/chi phí tuyến tính đã giả định, tương ứng sáu task 8 giây và một task 4 giây. Có bốn slot, không overhead và không thêm chi phí tái phân phối, một lịch hai đợt có thể kết thúc ở giây 16.

Đây là phép so lý tưởng để thấy tác dụng chia phần nặng; không phải lời hứa repartition sẽ biến 40 thành 16 giây. Nếu phải trả thêm một shuffle lớn hoặc nguồn không chia được như vậy, tổng đầu-cuối cần đo lại. Không dùng input bytes nén làm giới hạn cứng cho bộ nhớ xử lý giải nén.

## 6. Repartition thay bố cục bằng cách phân phối lại

### 6.1 Không theo khóa: chia lại để có thêm cơ hội song song

Ví dụ DataFrame, chưa thực thi:

```python
more_parallel = df.repartition(8)
```

Lời gọi này yêu cầu một bố cục mới có tám partition qua cơ chế phân phối lại của DataFrame. Nó có thể giúp tăng hoặc giảm số phần, nhưng không tự cam kết chia chính xác cùng số byte hoặc cùng thời gian xử lý. Nếu bước sau lại cần partition theo khóa khác, có thể phát sinh Exchange nữa.

API [DataFrame.repartition](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.repartition.html) mô tả cách chỉ định số partition và các biểu thức phân vùng. Đổi N là một lựa chọn kế hoạch cần đo chi phí shuffle và lợi ích downstream, không phải một thao tác miễn phí để gọi ở cuối mọi bước.

### 6.2 Theo khóa: giữ cùng khóa trong cùng miền hash

Ví dụ khác, độc lập:

```python
by_customer_df = df.repartition(8, "customer_key")
```

Với phân vùng theo khóa, những dòng cùng giá trị được gom theo cách phân vùng tương ứng, không được chia đều chỉ để mỗi partition có cùng lượng dữ liệu. Khóa HOT chiếm nhiều dòng vẫn là một điểm cần xem xét. Nhiều partition hơn không làm một giá trị HOT tự trở thành tám giá trị độc lập.

Các khóa khác nhau có thể hash về cùng partition; số khóa distinct không bằng số partition không rỗng. Không giả định HOT/A/B của DataFrame sẽ rơi vào ID 0/1/2 như hàm RDD học tập đã chỉ định. Nếu cần biết, phải quan sát kế hoạch/lần chạy đúng cách.

Phân vùng theo một cột ít giá trị, chẳng hạn status chỉ có vài trạng thái, có thể làm nhiều partition rỗng hoặc một phần rất lớn. Nếu cột có nhiều null, những giá trị null cũng cần được xét theo semantics của operator; không thay null thành các giá trị ngẫu nhiên làm đổi hợp đồng dữ liệu chỉ để biểu đồ đều hơn.

### 6.3 Range partitioning phục vụ một mục tiêu khác

Ví dụ chưa thực thi:

```python
by_range = df.repartitionByRange(8, "order_id")
```

Range partitioning chia theo các miền giá trị được xác định từ cơ chế của engine, có thể dùng sampling. Nó có ích khi bố cục theo khoảng phù hợp bước tiếp theo, nhưng không tự cam kết từng partition có cùng byte hoặc mọi dòng trong mỗi partition đã được sort theo thứ tự đầu ra cần dùng.

Cần phân biệt range distribution, `sortWithinPartitions` và một yêu cầu global order. Các mục tiêu này có chi phí và bảo đảm khác nhau. API [DataFrame.repartitionByRange](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.repartitionByRange.html) mô tả cách gọi và giới hạn liên quan; không suy một lần lấy mẫu luôn tạo cùng ranh giới ở mọi lần chạy.

Với bài toán lookup/range scan hoặc ghi đầu ra, hãy chọn khóa dựa trên mục tiêu cụ thể và phân phối thực, thay vì coi hash/range là hai tên thay thế tùy ý cho cùng một điều kiện “cân bằng”.

## 7. Coalesce giảm số phần mà không tự cân lại dữ liệu

### 7.1 Gom phần có thể giữ nguyên đuôi nặng

Với DataFrame, coalesce thường dùng để giảm số partition bằng phụ thuộc hẹp, tránh một lần shuffle phân phối lại toàn bộ như repartition. API [DataFrame.coalesce](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.coalesce.html) nêu hành vi và lưu ý khi giảm rất mạnh.

Ví dụ, chưa thực thi:

```python
fewer_parts = df.coalesce(2)
```

Không có bảo đảm chung rằng giảm bốn phần của L0 thành hai sẽ tạo [6,6]. Một cách gom khả dĩ là P0+P1 thành 8 dòng và P2+P3 thành 4 dòng. Cách gom khác phụ thuộc kế hoạch/thực thi; bài không coi [8,4] là output chắc chắn của Spark coalesce.

Nếu một partition đã có 640 MiB, coalesce chỉ gom mà không chia partition đó thành các phần nhỏ hơn thì không giải quyết được nó quá lớn. Nó còn có thể thêm dữ liệu vào cùng task. Coalesce hợp lý khi thật sự muốn giảm overhead sau khi dữ liệu co lại và phân bố hiện tại phù hợp.

### 7.2 Coalesce quá sớm có thể giảm cả công việc upstream

Vì phụ thuộc hẹp cho phép pipeline, giảm xuống rất ít partition có thể khiến phần công việc trước đó trong cùng đoạn thực thi dùng ít task hơn. Không chỉ bước ghi cuối bị giảm parallelism.

Một lựa chọn khác có thể là repartition gần chỗ cần thay bố cục, chấp nhận shuffle để tách các đoạn công việc. Cần xem physical plan và thời gian đầu-cuối trước khi chọn; không có nguyên tắc “coalesce luôn nhanh hơn vì không shuffle” cho mọi pipeline.

Không nhầm `DataFrame.coalesce(n)` với hàm SQL `coalesce(cột1, cột2, ...)` chọn giá trị không null. Chúng trùng tên nhưng giải quyết các bài toán khác nhau.
## 8. Phân bố trên executor: đọc theo thời gian và theo loại dữ liệu

### 8.1 Tổng số task của executor chưa mô tả tải

Giả sử cùng stage có bốn task và một lịch gán mỗi executor hai task. Hai executor đều “chạy hai partition”, nhưng một phía có thể đọc 128 MiB còn phía kia đọc 704 MiB trong ca M81. Số task bằng nhau không chứng minh công việc bằng nhau.

Cũng có thể một executor chạy nhiều task nhỏ vì chúng hoàn tất nhanh, trong khi executor khác giữ một task nặng gần hết thời gian. Nhìn cuối job thấy executor thứ nhất có nhiều completed tasks hơn không tự nghĩa scheduler chia không công bằng hoặc dữ liệu của nó nhiều hơn.

Cần xem theo timeline: tại một thời điểm có bao nhiêu task active, chúng thuộc stage/attempt nào, đọc bao nhiêu và đang đợi gì. Tổng task của toàn application trộn nhiều giai đoạn có thể che vùng lệch đang quyết định thời gian hoàn tất.

### 8.2 Task placement có điều kiện, không phải vòng chia cố định

Scheduler xét tài nguyên và các điều kiện phù hợp như locality/preferred locations khi có. Một task chưa được chạy có thể chờ tài nguyên hoặc điều kiện lập lịch, không nhất thiết thiếu dữ liệu. Một task đã chạy trên E1 có thể được retry trên E2.

Không suy rằng partition_id modulo số executor sẽ cho executor được chọn. Cũng không dùng tên host từ một lần quan sát làm cam kết cho lần action sau. Executor thêm/bớt hoặc bị mất sẽ thay phạm vi tài nguyên và vị trí dữ liệu còn dùng được.

Nếu cần chứng minh một tác vụ thật chạy ở đâu, lấy executor/host của đúng task attempt từ UI/event log. `spark_partition_id()` hoặc `mapPartitionsWithIndex` chỉ cho ID partition ở điểm tính tương ứng, không trả một mapping scheduler vĩnh viễn.

### 8.3 Cache làm xuất hiện vị trí block, không khóa vĩnh viễn task vào máy

Một DataFrame/RDD được cache có thể có block trên một hoặc nhiều executor theo storage level và điều kiện thực tế. Điều đó ảnh hưởng cơ hội locality và chi phí đọc, nhưng task vẫn cần được scheduler thực hiện theo tình trạng tài nguyên.

Nếu block mất hoặc không còn dùng được, Spark có thể phải tính lại phần dữ liệu theo lineage hoặc đọc từ nơi khác. Không kết luận cached partition “thuộc” một executor đến hết vòng đời bảng. Cache của application cũng không tự là một lớp lưu trữ chung, bền vững cho mọi application khác.

Phân bố dung lượng cache lệch có thể khiến một executor chịu áp lực bộ nhớ/eviction nhiều hơn. Nhưng trước khi repartition để sửa, cần biết dữ liệu có được dùng lại đủ để trả chi phí shuffle hay không và có operator nào thực sự cần bố cục khác.

### 8.4 Shuffle tạo một quan hệ nhiều-nhiều giữa nơi sinh và nơi đọc

Một map task có thể tạo dữ liệu cho nhiều shuffle partition. Một reduce-side task đọc partition đích có thể cần block từ nhiều map task/executor. Không có nghĩa toàn bộ dữ liệu của Q0 đã nằm ở một executor duy nhất trước khi task Q0 bắt đầu.

Trong L1, các dòng HOT ban đầu ở P0/P1 phải được đưa về cùng miền Q0 theo hàm học tập. Task xử lý Q0 có thể phải đọc dữ liệu từ nhiều vị trí. Shuffle read cục bộ và từ xa là các thông tin hữu ích, nhưng lượng đọc mạng không được suy chỉ từ customer_key.

Một executor bị mất có thể làm ảnh hưởng đến task đang chạy hoặc dữ liệu tạm mà task khác cần, tùy cơ chế shuffle/cache và cấu hình. Khi thấy task attempt tăng, phải phân biệt tái tính vì mất dữ liệu với việc bố cục partition được đổi có chủ đích.

## 9. Phân loại skew trước khi sửa

### 9.1 Lệch kích thước phần đọc

Một số file/partition đầu vào có thể lớn hơn hoặc khó chia hơn phần còn lại. Nếu nút thắt ở scan, thay số shuffle partition sau scan có thể giúp các bước sau nhưng không nhất thiết làm scan hiện tại nhanh hơn.

Cần xem định dạng có splittable không, compression, cách nguồn tạo input split, cấu hình đọc và khả năng pruning. Không giải một file đọc nguyên khối bằng lời hứa tăng `spark.sql.shuffle.partitions` sẽ tự chia nó từ lúc scan.

Nhiều file rất nhỏ là một vấn đề khác: scheduler/metadata/open-file overhead có thể lớn dù từng task đọc ít. Việc gom file ở lớp lưu, kế hoạch scan hoặc tổ chức output có thể đáng xem hơn là tăng executor mà chưa đo.

### 9.2 Lệch do khóa

HOT có 8/12 dòng trong S81. Nếu bước sau phân vùng chỉ theo customer_key, mọi dòng HOT vẫn có cùng giá trị phân vùng và có thể dồn vào một miền lớn. Thêm partition có thể giúp phân tán các khóa khác nhưng không tự chia HOT.

Cần xem operator: với sum có partial aggregation hiệu quả, nhiều dòng HOT có thể được gộp cục bộ trước shuffle. Với một phép join hoặc xử lý bắt buộc giữ từng dòng, tác động của HOT có thể khác. Không kết luận groupBy sum sẽ nhận nguyên mọi dòng nguồn qua mạng chỉ từ histogram khóa ban đầu.

Tần suất null/default key cũng cần được xem. Nếu rất nhiều dữ liệu thiếu customer được gán cùng một sentinel, sentinel có thể thành khóa nóng. Cách sửa dữ liệu thiếu phải theo nghiệp vụ; không chia ngẫu nhiên null thành nhiều “khách hàng” giả làm thay đổi hạt để che skew.

### 9.3 Lệch do mở rộng dữ liệu khi join

Xét một tình huống độc lập: dimension dự kiến có đúng một dòng mỗi customer_key. Vì lỗi dữ liệu, HOT có hai dòng dimension khớp; A và B mỗi khóa một dòng. Một inner join đơn giản theo khóa giữ mọi match sẽ cho:

```text
HOT: 8 dòng fact × 2 match = 16 dòng
A:   2 dòng × 1 match     =  2 dòng
B:   2 dòng × 1 match     =  2 dòng
Tổng đầu ra              = 20 dòng
```

Nếu net của fact được lặp cho từng match, tổng net đầu ra là 360×2 + 190 + 230 = **1,140**, thay vì 780. Đây là fanout so với hợp đồng dimension duy nhất, không phải chỉ mất cân bằng do chọn thiếu partition.

Repartition có thể thay cách chạy nhưng không sửa điều kiện join hoặc uniqueness sai. Cần kiểm tra cardinality/khóa của dimension và hạt đầu ra. Nếu quan hệ nhiều-nhiều thực sự có chủ đích, phải định nghĩa phép tính chỉ số phù hợp; không tự deduplicate một dòng tùy ý chỉ để số dòng về 12.

### 9.4 Lệch chi phí xử lý dù byte tương đương

Hai phần cùng số dòng/byte có thể khác thời gian vì một phía gọi UDF nặng hơn theo nội dung, xử lý mảng lớn hơn, đợi nguồn ngoài hoặc gặp vấn đề trên executor. GC, spill và contention cũng có thể làm task chậm.

Nếu cùng một partition chậm ở nhiều executor với dữ kiện tương đương, nghi ngờ dữ liệu/operator có cơ sở hơn. Nếu nhiều partition khác nhau chỉ chậm trên cùng một executor, cần xem điều kiện node/compute. Đây là dấu hiệu để điều tra, không là một phép kết luận tự động không cần log.

### 9.5 Phân bố output khác phân bố input

Một filter có thể loại gần hết dữ liệu của nhiều partition, còn explode/join có thể làm nở mạnh một số phần. Bố cục ban đầu đều không bảo đảm sau mọi operator vẫn đều.

Đo gần nút thắt có ích hơn chỉ đo số dòng nguồn. Với một query nhiều Exchange, ghi rõ metric nào thuộc cạnh nào của kế hoạch. Không trộn input bytes trước join với shuffle bytes sau aggregate rồi so như cùng một representation.

## 10. Xử lý khóa nóng mà giữ đúng phép tính

### 10.1 Ưu tiên hiểu khả năng kết hợp trước khi thêm salt

Một số aggregate như sum/count có thể tách thành các tổng cục bộ rồi gộp tiếp. Engine thường có các tối ưu phù hợp, nên trước tiên xem physical plan và metric để biết bottleneck còn ở đâu. Không thêm một lớp biến đổi phức tạp khi partial aggregate đã đủ giảm dữ liệu và vấn đề thực ở chỗ khác.

Nếu cần chia thêm nhóm nóng, salting là một cách tạo khóa phụ để chia công việc rồi loại khóa phụ ở bước tổng hợp cuối. Nó có điều kiện đúng dữ liệu và có chi phí thêm, không phải cách dùng chung cho mọi join/aggregate.

### 10.2 Salting có kiểm soát cho sum/count trong S81

Bài chia riêng HOT thành hai nhóm logic theo số cuối order_id chẵn/lẻ; A/B giữ salt 0:

| Nhóm logic | Order của S81 | Count | Tổng net |
|---|---|---:|---:|
| HOT, salt 0 | O1202, O1204, O1206, O1208 | 4 | 200 |
| HOT, salt 1 | O1201, O1203, O1205, O1207 | 4 | 160 |
| A, salt 0 | O1209, O1210 | 2 | 190 |
| B, salt 0 | O1211, O1212 | 2 | 230 |

Sau khi gộp bỏ salt, HOT trở về count 8/net 360; A/B giữ 2/190 và 2/230. Tổng toàn bộ vẫn count 12/net 780.

Đoạn DataFrame minh họa, chưa thực thi, giả định order_id có định dạng như fixture và net_amount là số nguyên phù hợp:

```python
from pyspark.sql import functions as F

order_number = F.regexp_extract(F.col("order_id"), r"(\d+)$", 1).cast("long")

salted = df.withColumn(
    "_salt",
    F.when(
        F.col("customer_key") == F.lit("HOT"),
        F.pmod(order_number, F.lit(2)),
    ).otherwise(F.lit(0)),
)

partial = salted.groupBy("customer_key", "_salt").agg(
    F.sum("net_amount").alias("partial_net"),
    F.count(F.lit(1)).alias("partial_count"),
)

restored = partial.groupBy("customer_key").agg(
    F.sum("partial_net").alias("net_total"),
    F.sum("partial_count").alias("order_count"),
)
```

Bốn nhóm logic không bảo đảm rơi vào bốn partition vật lý khác nhau; hash collision, số partition và kế hoạch thích ứng có thể làm khác. Cần quan sát phân bố/task thật để biết salting có trả chi phí của nó không. Số cuối order_id chỉ là cách chia xác định trong bài, không chứng minh mọi ID production có phân phối đều hoặc định dạng hợp lệ.

Salt không được trở thành một chiều nghiệp vụ vô tình còn lại trong mart cuối. Phải gộp bỏ nó theo đúng phép toán. Nếu tính average, cần dùng tổng và count thích hợp, không lấy trung bình không trọng số của các average nhóm. Nếu tính distinct, không cộng các distinct count khi những tập giá trị có thể giao nhau giữa các salt.

### 10.3 Salting join cần một thiết kế khác

Với join, chỉ thêm salt ngẫu nhiên ở cả hai phía có thể làm những dòng lẽ ra phải khớp không gặp nhau. Một kỹ thuật cho một số equi-join là chia bên fact theo salt và nhân các dòng dimension cần thiết sang các salt tương ứng, rồi join cả khóa và salt.

Cách đó cần dimension đủ nhỏ/đủ kiểm soát, cardinality đúng và chi phí replication chấp nhận được. Phải kiểm tra không tạo fanout ngoài mục tiêu và không bỏ match. Không áp vào outer join, non-equi join hoặc dữ liệu có nhiều match với cùng một lập luận chưa kiểm chứng.

Broadcast hoặc các tối ưu skew join của runtime có thể là lựa chọn khác nếu điều kiện hỗ trợ phù hợp. Không ép broadcast một phía chưa biết kích thước hoặc bỏ kiểm tra bộ nhớ chỉ vì muốn tránh shuffle.

## 11. AQE và số partition được thực thi cuối cùng

Kế hoạch SQL có thể được điều chỉnh từ thống kê runtime khi AQE và các tính năng tương ứng được áp dụng. Ví dụ có thể gom những phần nhỏ sau shuffle hoặc xử lý một số tình huống skew join. Nguồn đối chiếu là [Spark SQL Performance Tuning](https://spark.apache.org/docs/3.5.6/sql-performance-tuning.html).

Vì thế, số partition được cấu hình ban đầu không phải lúc nào là số task downstream cuối cùng. Cần xem initial/final/adaptive plan và stage/task của chính action đang phân tích. Một thay đổi AQE có thể làm số ID/partition quan sát khác đi, nhưng không tự chứng minh dữ liệu bị mất.

AQE không thay thế hợp đồng chất lượng, không tự sửa dimension trùng khóa hoặc bảo đảm mọi loại operator/hot key đều được chia hoàn hảo. Tính năng cụ thể còn phụ thuộc phiên bản, cấu hình và loại kế hoạch. Đặt một giá trị advisory size cũng không biến nó thành giới hạn bộ nhớ cứng cho mỗi task.

Nếu đang làm một phép thử kiểm soát để hiểu tác động riêng của repartition, hãy ghi rõ trạng thái AQE và giữ các cấu hình khác phù hợp. Nếu muốn đánh giá performance production có AQE, không được tắt nó trong thử nghiệm rồi dùng số task cố định đó làm dự đoán chắc chắn cho production.

## 12. Partition ghi đầu ra và bố cục bảng

### 12.1 `partitionBy` của writer là tổ chức lưu trữ

Ví dụ chỉ minh họa vào một path thử nghiệm mới, chưa được tạo hay ghi:

```python
(
    df.write
    .mode("errorifexists")
    .partitionBy("customer_key")
    .parquet("hdfs://training-namenode/outputs/partition-demo/run-example")
)
```

Với dạng ghi file tương ứng, partitionBy tổ chức output theo giá trị cột, như các vùng dữ liệu customer_key=HOT/A/B. API [DataFrameWriter.partitionBy](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrameWriter.partitionBy.html) mô tả mục tiêu đó. Nó không có nghĩa sẽ có đúng ba task, mỗi vùng đúng một file hoặc mỗi vùng được một executor sở hữu mãi.

Một task ghi có thể chạm nhiều storage partition; một storage partition có thể nhận file từ nhiều task/lần ghi. Giới hạn số record/file, writer behavior, Exchange do kế hoạch cần, AQE và table format đều có thể ảnh hưởng output. Không suy số file cuối chỉ từ `df.repartition(8)` hoặc số giá trị customer_key.

### 12.2 Chọn cột lưu trữ vì workload, không chỉ vì muốn chia đều một lần ghi

Partition lưu trữ có thể giúp pruning khi query lọc theo cột/transform phù hợp, nhưng quá nhiều giá trị nhỏ có thể tạo nhiều metadata/file nhỏ. Một customer_key có cardinality rất cao không tự trở thành lựa chọn tốt để partition bảng chỉ vì query có groupBy khách hàng.

Cần xem cách consumer lọc dữ liệu, retention, kích thước vùng, lịch ghi và khả năng compaction của hệ thống. Table format có thể dùng transform/hidden partition thay vì biểu diễn đúng directory như ví dụ Parquet; không áp cấu trúc đường dẫn đơn giản cho mọi lakehouse.

### 12.3 `coalesce(1)` không là hợp đồng một file toàn dataset

Giảm xuống một partition có thể tạo một nút thắt ghi và giảm parallelism của đoạn upstream. Nếu writer còn chia theo cột hoặc có giới hạn records/file/cơ chế output riêng, không nên cam kết một file cho toàn bộ dataset chỉ từ `coalesce(1)`.

Nếu yêu cầu sản phẩm thật sự cần một artifact nhỏ duy nhất, có thể thiết kế bước xuất riêng sau khi đã giảm dữ liệu về quy mô phù hợp. Không buộc một bảng phân tán lớn đi qua một task chỉ để tiện nhìn file.

### 12.4 Thay bố cục không đồng nghĩa migration an toàn

Repartition trước write thay cách tính/ghi của lần đó; thay partitioning của một bảng tồn tại còn liên quan schema/metadata, khả năng reader/writer, dữ liệu cũ và giao thức commit. Cần kế hoạch theo nền tảng, không chỉ thêm một dòng `.partitionBy(...)` vào pipeline đang overwrite production.

Sau thay đổi, kiểm tra hạt, số dòng/khóa, tổng hoặc oracle nghiệp vụ, đường đọc consumer và kích thước/số file phù hợp. Tốc độ một lần ghi tốt hơn nhưng tạo rất nhiều file nhỏ cho các query sau có thể làm chi phí đầu-cuối xấu đi.
## 13. Đọc Spark UI để nối partition với thực thi

### 13.1 Bắt đầu từ query/action, không từ tổng của toàn application

Một application có thể chạy nhiều job, nhiều query và nhiều stage. Executors tab tổng hợp cả vòng đời có thể hữu ích cho bức tranh tài nguyên, nhưng không tự chỉ ra partition nào của query cần điều tra bị lệch.

Hãy chọn đúng application và request/SQL execution nếu có, theo tới job/stage liên quan, rồi so các task của cùng stage attempt. Tài liệu [Spark Web UI](https://spark.apache.org/docs/3.5.6/web-ui.html) mô tả những trang và chỉ số này. Số operator trong SQL plan không bằng số task; số task đã chạy trên executor cũng không bằng số partition độc nhất của toàn pipeline.

Với một truy vấn nhiều Exchange, cần phân biệt stage sinh shuffle và stage đọc shuffle. Task phía map đọc input của nó, còn task phía reduce có thể đọc block từ nhiều map task. Chỉ nhìn một tổng Shuffle Write của application sẽ khó xác định phần dữ liệu nào tạo đuôi dài.

### 13.2 So phân phối task trong cùng stage attempt

Những câu hỏi có ích gồm:

- Median, p95 và max của task duration khác nhau thế nào, với cách tính quantile đã biết?
- Task chậm có input/shuffle read lớn hơn, hay cùng kích thước nhưng CPU/GC/wait khác?
- Spill xuất hiện trên một phần dữ liệu hay trên nhiều task đồng thời?
- Task pending vì chưa có slot hay task active đang đợi fetch/nguồn khác?
- Các task chậm có tập trung ở một executor/host hay cùng partition chậm qua nhiều attempt?
- Có failed, killed hoặc speculative attempt làm tổng tài nguyên khác số task logic không?

Metric cần được đọc theo định nghĩa của runtime. Peak execution memory không tự bằng tổng RSS của executor; disk spill và memory spill cũng không phải hai số có thể cộng tùy ý rồi gọi là dung lượng dữ liệu nguồn. Một số metric là thời gian, số byte hoặc bộ đếm ở các phạm vi khác nhau.

Một task có nhiều shuffle read bytes nhưng thời gian hợp lý có thể đang làm đúng phần công việc lớn hơn. Một task có ít input nhưng rất chậm có thể bị ảnh hưởng bởi code hoặc môi trường. Không gắn nhãn mọi task cuối cùng là skew nếu chưa có bằng chứng về phân bố.

### 13.3 Nối task attempt về executor đúng lần thực thi

Giả sử Q0 được chạy trên executor E2 và lỗi, sau đó chạy lại trên E5. Nếu cộng cả hai attempt, có thể nhìn thấy hai executor đọc cùng phần dữ liệu. Không kết luận dữ liệu nghiệp vụ bị nhân đôi chỉ từ điều đó; cần biết attempt nào được chấp nhận và sink có protocol gì.

Nếu phân tích cân bằng tải, nên giữ riêng logical partition, attempt và executor. Có thể tính tổng tài nguyên thực tiêu tốn gồm các lần thử lỗi, nhưng đặt tên chỉ số đúng mục tiêu. Không so một bên chỉ successful task với một bên gồm mọi attempt rồi gọi là một phép so partition tương đương.

Executor ID là định danh runtime, không phải một mã máy bền vững hoặc một khóa thích hợp để phân vùng bảng nghiệp vụ. Khi application retry hoặc tài nguyên thay đổi, cùng tên host cũng chưa chứng minh cùng điều kiện tài nguyên.

### 13.4 Cảnh báo về suy luận từ locality

Locality mô tả mức gần giữa task và dữ liệu theo thông tin engine có. Đọc từ xa không tự là lỗi: object storage vốn được truy cập qua mạng, và giữ task chờ quá lâu để có locality tốt hơn cũng có chi phí.

Một cache block cục bộ có thể giúp một action dùng lại dữ liệu, nhưng nếu một executor có nhiều block lớn và ít bộ nhớ, nó vẫn có thể spill hoặc evict. Tối ưu không chỉ là “đưa mọi thứ về local”; cần đo thời gian đầu-cuối và sức ép tài nguyên.

Một báo cáo vị trí nên nói rõ đang quan sát nguồn, cache, shuffle hay task placement. Từ “dữ liệu nằm trên E1” mà không có lớp này có thể làm người đọc hiểu sai chính phần cần sửa.

## 14. Chọn kích thước partition theo công việc và tài nguyên

### 14.1 Không có một kích thước tốt cho mọi representation

Kích thước file nén trên storage, số byte scan đọc, shuffle bytes và dữ liệu giải nén trong bộ nhớ có thể khác đáng kể. Một task join còn cần hash table hoặc buffer; Python UDF có thể cần representation khác phía JVM.

Nếu một executor chạy nhiều task đồng thời, chúng chia tài nguyên executor. Một ước lượng thô “bộ nhớ executor chia số task” chỉ là điểm khởi đầu để đặt câu hỏi, vì còn cache, overhead, execution/storage management, native/Python process và các giới hạn khác. Không dùng nó như một quota bộ nhớ chính xác cho từng partition.

Tăng số core/task đồng thời trên cùng lượng bộ nhớ có thể làm nhiều phần dữ liệu cùng cần bộ nhớ hơn và tăng spill/GC. Tăng partition có thể giảm phần việc mỗi task, nhưng lại tăng overhead; cần cân bằng theo query và số đo thật.

### 14.2 Cấu hình scan và cấu hình shuffle có phạm vi khác nhau

Những tham số liên quan file scan như `spark.sql.files.maxPartitionBytes` và ước lượng chi phí mở file áp dụng ở lớp lập kế hoạch đọc file được hỗ trợ. Chúng không trở thành giới hạn chung cho mọi RDD, nguồn JDBC hay mọi stage sau shuffle.

`spark.sql.shuffle.partitions` liên quan số phần được dùng cho các Exchange SQL trong phạm vi phù hợp, không tự đổi số split scan hoặc số partition của một RDD đã chỉ định bằng API riêng. Các mục min/max partition của scan có thể là gợi ý hoặc bị ràng buộc bởi nguồn, không phải cam kết mọi lần đều có đúng một số task cố định.

Đọc cấu hình đã resolve của chính runtime và physical plan, sau đó xác nhận bằng stage/task cuối cùng. Không sửa một tham số chỉ vì tên có chữ partition mà chưa biết nó tác động phần chậm nào.

### 14.3 Nhiều đợt task không tự là lãng phí

Có nhiều partition hơn slot thường cho phép executor nhận các task tiếp theo khi task nhỏ hoàn tất, tăng khả năng cân bằng trong một số workload. Không cần số partition luôn bằng số slot để “dùng hết cluster”.

Nhưng hàng trăm nghìn task cực ngắn có thể làm chi phí lập lịch và metadata lớn. Vấn đề cần đo là thời gian hữu ích so với overhead và độ lệch task, không phải chỉ số đợt chạy. Một task dài với nhiều dữ liệu có thể hợp lý nếu vẫn nằm trong giới hạn bộ nhớ và không gây đuôi quá lớn so với SLA.

### 14.4 So thời gian đầu-cuối của một thay đổi

Một repartition có thể làm stage downstream nhanh hơn nhưng thêm shuffle trước đó. Một coalesce có thể làm ghi ít file hơn nhưng chậm phần tính upstream. Một bố cục tốt cho ghi hôm nay có thể làm query consumer ngày mai quét nhiều hơn.

Vì vậy kết quả thử nên gồm cả thời gian/chi phí của việc đổi bố cục và các bước bị tác động, không chỉ một stage được chọn sau khi đã trả phí shuffle. Nếu dữ liệu được dùng lại nhiều lần, có thể phân bổ chi phí theo một workload đã định, nhưng phải nói rõ số lần dùng và vòng đời lưu.

Không chọn phương án chỉ vì giảm số job/task. Một kế hoạch nhiều task cân bằng có thể hoàn tất nhanh hơn kế hoạch một task lớn; một shuffle thêm có thể đáng giá nếu nó tránh một bottleneck lớn. Cần bằng chứng thay cho một quy tắc đếm đơn giản.

## 15. Một phép thử phân vùng có thể đánh giá lại

### 15.1 Giữ một baseline và một thay đổi có giả thuyết

Ví dụ giả thuyết: “Bước sau Exchange theo customer_key bị một task giữ phần HOT quá lâu; chia công việc phù hợp trước aggregate có thể giảm đuôi mà giữ kết quả”. Đây cụ thể hơn câu “tăng partition cho nhanh”.

Giữ snapshot, code nghiệp vụ, runtime và compute đủ tương đồng. Ghi rõ thay đổi là repartition, coalesce, salting, AQE hay bố cục nguồn. Nếu thay nhiều thứ cùng lúc, cần chấp nhận khả năng khó quy nguyên nhân hoặc tổ chức thêm phép thử để phân biệt.

Không chạy baseline/candidate cùng overwrite một path hoặc bảng rồi so kết quả cuối. Cần namespace/output riêng hoặc một cơ chế điều phối phù hợp, để hai thử nghiệm không tác động lẫn nhau ngoài phần tài nguyên đã biết.

### 15.2 Kiểm tra tính đúng trước khi chấm tốc độ

Với S81, các điều kiện trước/sau thay bố cục phải gồm:

| Kiểm tra | Kỳ vọng |
|---|---:|
| Số dòng nguyên vẹn trước aggregate | 12 |
| Order_id distinct | 12 |
| Null order_id | 0 |
| Tổng net | 780 |
| HOT | Count 8, net 360 |
| A | Count 2, net 190 |
| B | Count 2, net 230 |

Count và tổng là các kiểm tra hữu ích nhưng chưa đủ tự chứng minh mọi dòng giữ nguyên: một dòng mất và một dòng trùng có thể bù tổng/count trong một số dữ liệu. Nếu mục tiêu chỉ thay bố cục, đối chiếu theo order_id và giá trị hoặc một phép multiset có định nghĩa phù hợp giúp kiểm tra đầy đủ hơn.

Với một phép join, cần kiểm tra cardinality/hạt mong đợi. Kết quả 20 dòng/net 1,140 của ca dimension HOT bị trùng không được chấp nhận chỉ vì các task sau repartition chạy cân hơn. Phân bố đẹp không sửa một kết quả sai hợp đồng.

### 15.3 Ghi cả kết quả đo và giới hạn

Một báo cáo gọn có thể chứa:

```text
Điểm dữ liệu: sau Exchange theo customer_key, trước operator X
Input snapshot: S81 hoặc snapshot sản xuất đã định danh
Thay đổi: baseline -> candidate, cấu hình/phương án cụ thể
Tính đúng: các đối chiếu theo hạt và oracle
Phân bố: số partition, rỗng/không rỗng, dòng/byte, quantile
Thực thi: task/attempt, tài nguyên, thời gian, shuffle/spill/GC
Đầu-cuối: gồm cả chi phí đổi bố cục và ghi đầu ra
Giới hạn: dữ liệu nhỏ, cache khác, chưa đo consumer hoặc điều kiện khác
```

Đây là mẫu mô tả do bài đặt, không phải artifact chuẩn Spark. Những ô chưa có số đo phải được ghi là chưa đo, không điền giá trị suy từ net amount hay từ một hình minh họa.

Cache warm/cold, tải nền và dynamic allocation có thể làm kết quả dao động. Số lần đo và cách so cần phù hợp với quyết định; không lặp vô hạn tới khi candidate có một lần nhanh hơn rồi chỉ giữ lần đó.

### 15.4 Chấp nhận hoặc bác bỏ giả thuyết

Nếu repartition giảm đuôi downstream nhưng tổng đầu-cuối tăng và không mang lại lợi ích consumer, có thể phương án không đáng triển khai. Nếu dữ liệu vẫn lệch theo HOT, cần xem key/operator thay vì tiếp tục nhân N mà không đổi cách chia khóa.

Nếu task chậm chuyển theo cùng executor chứ không theo partition, xem điều kiện executor trước. Nếu fanout làm dữ liệu tăng từ 12 lên 20, sửa/giải thích quan hệ join trước. Một phép thử có ích là phép thử làm rõ nguyên nhân, kể cả khi kết luận là không cần thay partition.

## 16. Quy trình phân tích partition cho một pipeline thực tế

### Bước 1: Khoanh điểm chậm và hợp đồng dữ liệu

Chọn application/query/action, stage và đầu ra cần phục vụ. Ghi hạt, khóa, filter, join và dữ liệu đầu vào. Không tối ưu một bảng thống kê phụ nếu thời gian chủ yếu nằm ở một scan khác.

### Bước 2: Đọc kế hoạch và cấu hình đúng phạm vi

Xác định scan, Exchange, join/aggregate, AQE và thao tác ghi. Biết số partition nào là yêu cầu ban đầu, số nào là quan sát cuối, ID nào là query stage và ID nào là scheduler stage.

Kiểm tra API/runtime hỗ trợ trước khi thêm probe. Một notebook Spark Connect không mặc định có mọi API RDD giống Spark cổ điển.

### Bước 3: Thu metric sẵn có rồi bổ sung phép đo cần thiết

Xem task distribution trong UI/event log; nối về executor/host và attempt. Nếu còn thiếu histogram hoặc thống kê khóa, tạo phép đo tổng hợp có phạm vi, giữ cả partition rỗng khi đó là mục tiêu.

Không collect toàn bộ dữ liệu chỉ để xem phân bố. Không groupBy partition ID rồi nhầm partition của bảng thống kê với partition đầu vào được gắn nhãn.

### Bước 4: Phân loại nguyên nhân

Tách lệch số dòng, byte, key, chi phí operator, fanout, file layout và điều kiện executor. Kiểm tra dữ liệu có mất/nhân dòng không trước khi cho rằng mọi khác biệt chỉ thuộc performance.

Một biểu hiện có thể có nhiều nguyên nhân. Ví dụ HOT vừa có nhiều fact vừa có dimension trùng làm fanout; sửa một phần có thể vẫn còn bottleneck. Ghi rõ những điều đã xác minh và những giả thuyết còn mở.

### Bước 5: Chọn một thay đổi có mục tiêu

Giữ nguyên nếu không có vấn đề đáng xử lý. Nếu cần, chọn thay scan/file layout, repartition, coalesce, khóa phân bố, salting hoặc tính năng AQE phù hợp với operator và nền tảng.

Đừng áp salting làm thay đổi hạt cuối hoặc tính average/distinct sai. Đừng dùng coalesce để mong chia phần quá lớn. Đừng tăng executor để hứa một partition đơn sẽ được xử lý song song tự động.

### Bước 6: Kiểm tra và đo lại đầu-cuối

Đối chiếu hạt/khóa/giá trị, kế hoạch/task cuối, tài nguyên và output file/consumer liên quan. Giữ điều kiện đầu vào đủ tương đồng để so. Báo phần chưa đo hoặc các sai khác môi trường còn ảnh hưởng kết luận.

### Bước 7: Triển khai theo phạm vi và tiếp tục quan sát

Phát hành cấu hình/mã đã được kiểm tra, không chỉ chỉnh một session notebook rồi coi job production đã đổi. Theo dõi phân phối khi dữ liệu tăng hoặc key nóng thay đổi; một bố cục phù hợp snapshot hôm nay có thể không còn phù hợp về sau.

Giữ nguồn gốc thay đổi, runtime và bằng chứng để người vận hành khác hiểu vì sao chọn phương án. Cleanup dữ liệu thử cần đúng namespace và không làm mất đầu ra production hoặc bằng chứng đang cần giữ.

## 17. Những suy luận dễ sai

| Nhận định | Điều cần sửa |
|---|---|
| 4 partition nghĩa là 4 executor | Partition là phần dữ liệu; scheduler gán task trên tài nguyên thực được cấp |
| P0 luôn ở E0 | ID partition không có mapping executor cố định |
| Một file là một task | Scan có thể chia file hoặc gom nhiều file theo nguồn/kế hoạch |
| Dòng bằng nhau nghĩa bộ nhớ bằng nhau | Representation và operator có chi phí khác nhau |
| Tổng tiền lớn nghĩa partition lớn | Giá trị nghiệp vụ không phải số byte |
| Tăng số hash partition sẽ chia HOT | Cùng key vẫn vào cùng miền tương ứng; phải xét operator/cách chia |
| Coalesce luôn cân bằng mà không tốn gì | Nó gom phần, có thể giữ đuôi nặng và giảm upstream parallelism |
| Có bốn salted group thì có bốn task | Nhóm logic và partition vật lý không có quan hệ một-một bắt buộc |
| AQE sẽ sửa mọi skew | Phạm vi tối ưu có điều kiện, không sửa hạt/khóa sai |
| `partitionBy(customer_key)` tạo đúng ba file | Storage partition, task và file output là các lớp khác nhau |
| Một task chậm nghĩa skew dữ liệu | Cần so byte, code, wait, GC, locality và executor |
| Tổng bằng nhau nghĩa không mất dòng | Sai lệch có thể bù nhau; cần đối chiếu theo hạt/khóa phù hợp |

## 18. Bài tập tự thực hành

Các bài dùng S81, L0/L1 hoặc ca M81 đã nêu. Mỗi tình huống độc lập trừ khi đề yêu cầu nối tiếp. Không cần chạy Python/Spark hay tạo file dữ liệu để giải; mọi code trong bài vẫn chưa được thực thi.

### Bài 1: Tính phân bố L0 và L1

Từ S81, tính tổng dòng, tổng net và count/net theo HOT/A/B. Với L0 và L1, tính mean, median, max và max/median theo số dòng, có tính cả partition rỗng.

Vì sao mean bằng nhau nhưng phân bố L1 có thể khó xử lý hơn cho một operator phải giữ từng dòng của HOT? Có được lấy net 420 của P3 để kết luận P3 có nhiều byte nhất không?

### Bài 2: Partition và executor

L1 có Q0–Q3. Application có hai executor, mỗi executor một slot phù hợp. Q0 chạy trên E1; một attempt Q0 lỗi và được thử lại trên E2.

Có bao nhiêu logical partition ở L1? Q0 có trở thành một partition mới chỉ vì đổi executor không? Có thể khẳng định mỗi executor giữ đúng hai partition mãi không? Cần lấy loại bằng chứng nào để biết vị trí task và block cache thực tế?

### Bài 3: Đọc số liệu M81

M81 có bốn partition, mỗi phần 1 triệu dòng, input MiB là [64,64,64,640], thời gian task [4,4,4,40] giây. Có bốn slot, bắt đầu đồng thời, không overhead/retry.

Tính tổng/mean/median input MiB, max/median theo dòng và theo byte, thời gian thực stage và tổng task duration. Số dòng có đủ phát hiện lệch dung lượng này không?

### Bài 4: Ước lượng bảy partition

Dùng tổng 832 MiB của M81 và mục tiêu ứng viên 128 MiB, tính số partition theo phép chia làm tròn lên. Tại sao kết quả đó không bảo đảm mỗi phần nhỏ hơn hoặc bằng 128 MiB?

Trong biến thể lý tưởng gồm sáu task 8 giây và một task 4 giây, bốn slot, không overhead hoặc phí shuffle, hãy cho một lịch kết thúc ở giây 16. Những giả định nào làm kết quả này chưa phải dự đoán production?

### Bài 5: Repartition theo HOT

Một người đổi `df.repartition(4, 'customer_key')` thành `df.repartition(100, 'customer_key')` và hứa tám dòng HOT sẽ nằm đều trên 100 partition.

Nhận định có đúng không? Các khóa khác nhau có chắc nằm ở partition khác nhau không? Với aggregate sum/count, cần xem khả năng nào của kế hoạch trước khi quyết định thêm salt?

### Bài 6: Salting đúng phép toán

Dùng hai nhóm HOT salt 0 có count 4/net 200 và salt 1 có count 4/net 160. Gộp lại theo customer_key cho kết quả gì? Các nhóm A/B giữ nguyên như bảng bài.

Xét một ví dụ average riêng: nhóm X có sum 90/count 9, nhóm Y có sum 30/count 1. Average không trọng số của hai average là bao nhiêu, average đúng của tập hợp là bao nhiêu? Vì sao phép gộp cần giữ sum/count?

### Bài 7: Join nở dữ liệu

Dimension được kỳ vọng duy nhất theo customer_key nhưng HOT có hai dòng khớp, A/B một dòng. Fact là S81 và inner join giữ mọi match.

Tính số dòng và tổng net đầu ra nếu net fact lặp theo match. Tăng partition có tự sửa lỗi so với hợp đồng dimension không? Trước khi deduplicate, cần làm rõ điều gì?

### Bài 8: Partition rỗng trong probe

Một probe DataFrame gắn spark_partition_id rồi groupBy ID để đếm dòng. Nó chỉ trả ba ID; người viết kết luận dữ liệu chắc chắn chỉ có ba partition, không có partition rỗng.

Kết luận đó thiếu gì? Phân biệt ID đã gắn ở đầu vào probe với partition vật lý của bảng thống kê sau groupBy. Khi cần cả rỗng trong PySpark cổ điển, cách nào trong bài có thể yield một dòng cho mỗi partition?

### Bài 9: Coalesce và output

Một pipeline có một partition rất lớn, muốn giảm đuôi bằng `coalesce(1)` rồi ghi `partitionBy(customer_key)`. Người viết nói thao tác này vừa cân tải vừa bảo đảm một file toàn dataset.

Hãy sửa hai nhận định đó. Những câu hỏi nào về output và workload consumer cần được đặt trước khi thay bố cục?

## 19. Gợi ý tự đối chiếu

### Đáp án 1

S81 có 12 dòng/net 780. HOT count 8/net 360, A count 2/net 190, B count 2/net 230. L0 [6,2,0,4] có mean 3, median 3, max 6, max/median 2. L1 [8,2,2,0] có mean 3, median 2, max 8, max/median 4.

Mean giữ nguyên vì tổng dòng và số phần giữ nguyên, nhưng L1 gom mọi HOT vào Q0. Nếu operator cần xử lý từng dòng ở Q0, phần đó có thể kéo đuôi trong khi các task khác hết việc; cần số đo thực để chấm mức ảnh hưởng. Net 420 là giá trị nghiệp vụ, không chứng minh byte hoặc runtime của P3 lớn nhất.

### Đáp án 2

Có bốn logical partition ở bố cục L1. Q0 được thử lại trên E2 vẫn là phần dữ liệu logic đó trong ngữ cảnh đang xét, với attempt/vị trí khác. Không có bảo đảm mỗi executor giữ đúng hai partition mãi; task assignment và block placement là hai thông tin riêng có thể thay đổi.

Dùng task attempt executor/host từ UI/event log cho vị trí thực thi và thông tin storage/cache block tương ứng nếu cần biết block đang có ở đâu. Partition ID không thay thế executor ID hoặc bằng chứng block còn tồn tại.

### Đáp án 3

Tổng input 832 MiB; mean 208 MiB; median 64 MiB. Max/median theo dòng bằng 1, theo byte bằng 10. Bốn task cùng bắt đầu thì stage kéo 40 giây; tổng duration 4+4+4+40 = 52 task-seconds.

Row count không đủ phát hiện lệch byte này. Thời gian đã được đề cho độc lập để tính lịch; chưa đủ suy mọi chậm là do byte hoặc một throughput cố định của production.

### Đáp án 4

Ceil(832/128)=7. Đây là ước lượng trung bình theo một representation cụ thể. Key/file skew, khả năng split, sampling, overhead và sự khác nhau giữa byte input/byte trong bộ nhớ làm nó không là giới hạn cứng cho từng phần.

Một lịch lý tưởng: bốn task 8 giây chạy ở 0–8; hai task 8 giây còn lại chạy ở 8–16, task 4 giây chạy ở 8–12 trên slot khác. Kết thúc giây 16. Kết luận này giả định chia hoàn hảo, đủ bốn slot, thời gian tuyến tính đã cho, không phí shuffle, không retry, không thay đổi code/nguồn và không overhead. Những điều đó phải được đo/xác minh chứ không có sẵn trong production.

### Đáp án 5

Không. Phân vùng hash theo customer_key không tự chia một giá trị HOT thành nhiều nhóm chỉ vì N tăng. Khóa khác nhau cũng có thể hash về cùng partition; không có một quan hệ một-một giữa distinct key và partition.

Với sum/count, xem partial aggregation, lượng dữ liệu thật sau kết hợp, AQE/kế hoạch và metric trước. Nếu cần salt, phải kiểm tra lợi ích và gộp lại đúng; không thêm phức tạp chỉ từ histogram nguồn.

### Đáp án 6

HOT gộp lại count 8, net 360. Toàn bộ kết quả với A/B là 12/780. Bốn nhóm salted logic không tự chứng minh có bốn partition vật lý khác nhau.

Average X=90/9=10, Y=30/1=30; trung bình không trọng số của hai average là 20. Average đúng của tập hợp là (90+30)/(9+1)=12. Cần gộp tổng và count tương ứng, không cộng hoặc lấy trung bình các average mà bỏ trọng số. Ví dụ average này độc lập, không thay đổi số liệu S81.

### Đáp án 7

HOT cho 16 dòng, A/B mỗi nhóm 2, tổng 20. Net bị lặp thành 360×2+190+230=1,140. Nếu dimension phải duy nhất, đây là fanout vi phạm hạt, không được sửa bằng tăng N.

Trước deduplicate cần quy tắc lựa chọn bản hợp lệ, effective time hoặc hợp đồng quan hệ phù hợp. Nếu nhiều match có chủ đích thì phải định nghĩa cách tính chỉ số/hạt; không chọn ngẫu nhiên một dòng để làm tổng về kỳ vọng.

### Đáp án 8

GroupBy chỉ thấy ID có ít nhất một dòng phát ra. Partition rỗng không có dòng để mang ID, nên ba ID không đủ kết luận không còn partition thứ tư rỗng. Cần tập partition thực tế của đúng điểm/lần chạy hoặc phép đo bao quát rỗng.

ID gắn vào dòng mô tả vị trí tính giá trị đó, còn groupBy thống kê có thể shuffle và tạo bố cục output khác. Trong RDD cổ điển, hàm mapPartitionsWithIndex yield một bản thống kê ngay cả khi iterator rỗng như ví dụ bài có thể giữ các phần rỗng; vẫn cần hiểu chi phí action và phạm vi runtime.

### Đáp án 9

Coalesce(1) gom phần và có thể giảm parallelism; nó không chia partition lớn để cân tải. Writer partitionBy tổ chức lớp lưu theo giá trị, không cam kết một file toàn dataset từ một partition tính toán.

Cần biết kích thước dữ liệu/representation, phạm vi ghi, hành vi writer/table format, số/kích thước file mong muốn, cách consumer pruning/đọc, concurrency và vòng đời compaction. Nếu sản phẩm cần một file nhỏ duy nhất, có thể là một bước xuất riêng sau tổng hợp phù hợp, không phải cách ép bảng lớn qua một task mặc định.

## 20. Kết nối bố cục dữ liệu với bằng chứng thực thi

Khi phân tích một partition, hãy nói rõ nó thuộc điểm dữ liệu nào, đo bằng dòng hay byte, được task attempt nào xử lý và metric nào cho thấy nút thắt. Khi nói phân bố trên executor, hãy phân biệt vị trí thực thi với vị trí cache/shuffle hoặc nguồn lưu trữ.

Một thay đổi phân vùng có thể giải thích được khi nó giữ đúng hạt và giá trị, giảm vấn đề đã xác định và được đo cả chi phí đầu-cuối. Repartition, coalesce, AQE và các kỹ thuật xử lý khóa nóng khi đó là những lựa chọn có điều kiện, gắn với workload cụ thể và kết quả có thể đối chiếu.