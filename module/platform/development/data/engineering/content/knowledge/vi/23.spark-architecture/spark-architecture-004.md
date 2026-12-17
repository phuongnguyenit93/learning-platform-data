# Nhận diện narrow dependency, wide dependency và shuffle

Trong một pipeline Spark, hai đoạn mã cùng trả về kết quả đúng có thể có chi phí rất khác nhau. Một đoạn chỉ lọc và đổi cột trong từng partition; đoạn khác phải gom các bản ghi cùng khóa từ nhiều partition, ghi dữ liệu trung gian rồi đọc lại. Nhận diện sự khác biệt này giúp người làm kỹ thuật dữ liệu hiểu ranh giới stage, đọc kế hoạch thực thi và tìm nguyên nhân chậm khi xây kho dữ liệu hoặc lakehouse.

Bài học tập trung vào dữ liệu theo lô, dùng RDD để nhìn rõ quan hệ partition và DataFrame để quan sát physical plan. Các ví dụ là tình huống tự tạo, không phải benchmark. Đoạn mã cùng đầu ra được ghi là kỳ vọng để người học tự chạy; bài không khẳng định đã thực thi Spark hoặc đo hiệu năng.

Sau bài học, người học có thể:

- Giải thích narrow dependency, wide dependency và shuffle bằng quan hệ giữa các partition.
- Dự đoán nơi cần phân phối lại dữ liệu, sau đó kiểm tra bằng lineage, physical plan và Spark UI.
- Phân biệt shuffle với broadcast, lấy kết quả về driver và sắp xếp cục bộ.
- Nhận biết tác động của partitioner, coalesce, repartition và AQE.
- Đề xuất giảm chi phí shuffle mà vẫn giữ đúng ngữ nghĩa dữ liệu.

## 1. Dependency nằm giữa các partition, không nằm giữa tên hàm

Một RDD là tập dữ liệu phân tán gồm nhiều partition. Khi tính một partition đầu ra, Spark cần biết phải đọc những partition cha nào. **Dependency** mô tả quan hệ đó.

Các khái niệm cần phân biệt:

| Khái niệm | Vai trò |
|---|---|
| Transformation | Tạo cách tính một tập dữ liệu mới, thường chưa thực thi ngay |
| Action | Yêu cầu kết quả hoặc hiệu ứng đầu ra, kích hoạt công việc cần thiết |
| Partition | Một phần dữ liệu logic mà task có thể xử lý |
| Task | Đơn vị công việc gửi tới executor |
| Stage | Nhóm công việc có thể thực thi cùng một phần đồ thị, thường được tách bởi shuffle |
| Executor | Tiến trình thực thi task và giữ dữ liệu ứng dụng |
| Dependency | Quan hệ cần đọc giữa dữ liệu con và dữ liệu cha |

Driver lập lịch công việc; executor chạy các task. Một action có thể dẫn đến một hoặc nhiều job tùy API và kế hoạch. Một stage có nhiều task, không phải một task cho mỗi dòng mã. [Kiến trúc và thuật ngữ Spark](https://spark.apache.org/docs/3.5.6/cluster-overview.html).

Ví dụ với bốn partition đầu vào, chuỗi `filter → map` có thể được thực hiện bởi các task xử lý từng partition, không cần tạo một stage riêng cho mỗi phép biến đổi.

Số partition không bằng số executor. Bốn partition có thể chạy trên một executor có nhiều luồng, hoặc lần lượt trên một số tài nguyên nhỏ hơn. Cũng không có cam kết mỗi partition luôn nằm trên một máy cố định suốt ứng dụng.

## 2. Narrow dependency: đọc trực tiếp các partition cha được chỉ định

Trong quan hệ narrow, Spark có thể tính partition con từ các partition cha được xác định trực tiếp, không cần bước shuffle để gom lại dữ liệu theo đích. Mẫu phổ biến nhất là một partition con đọc một partition cha, như map và filter.

```mermaid
flowchart LR
    P0[P0: đầu vào] --> F0[lọc P0] --> M0[đổi giá trị P0]
    P1[P1: đầu vào] --> F1[lọc P1] --> M1[đổi giá trị P1]
    P2[P2: đầu vào] --> F2[lọc P2] --> M2[đổi giá trị P2]
```

Các chuỗi như trên có thể được pipeline: một task đọc dữ liệu cha rồi áp dụng nhiều phép biến đổi liên tiếp.

Mã nguồn Spark biểu diễn `NarrowDependency` bằng cơ chế tìm các partition cha cho một partition con và nêu khả năng pipeline. Đây là quan hệ trên đồ thị tính toán, không phải một nhãn “nhanh” áp cho mọi hàm. [Dependency trong Spark 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/core/src/main/scala/org/apache/spark/Dependency.scala).

Cần tránh ba suy luận sai:

- Narrow không luôn là một cha → một con. Coalesce không shuffle có thể gom nhiều partition cha vào một partition con.
- Narrow không có nghĩa số hàng không đổi. Filter có thể bỏ nhiều hàng; flatMap có thể tạo rất nhiều hàng.
- Narrow không bảo đảm không có mạng hoặc không dùng đĩa. Task vẫn có thể đọc file từ object storage, đọc block ở nơi khác hoặc dùng bộ nhớ/đĩa trong tính toán.

Điểm cần xác định là **có thêm bước phân phối lại dữ liệu qua shuffle giữa các partition hay không**. Một Python UDF rất tốn CPU vẫn có thể nằm trong phần không shuffle.

## 3. Wide dependency và shuffle: dữ liệu phải gặp nhau theo đích

Giả sử một merchant xuất hiện ở nhiều partition. Muốn tính đúng tổng của merchant trên toàn tập, không thể chỉ cộng riêng từng partition rồi coi mỗi tổng cục bộ là kết quả cuối.

Trong quan hệ wide thường gặp, một partition đầu ra cần các phần đóng góp từ nhiều partition đầu vào. Spark dùng shuffle để tổ chức các phần đóng góp theo partition đích.

```mermaid
flowchart LR
    P0[P0: M1, M2] --> Q0[Q0: khóa M2]
    P0 --> Q1[Q1: khóa M1, M3]
    P1[P1: M1, M3] --> Q1
    P2[P2: M1, M2, M3] --> Q0
    P2 --> Q1
```

Sơ đồ là minh họa logic. Không phải mọi cặp partition đều có dữ liệu để truyền; cũng không phải mọi bản ghi chắc chắn đi sang một máy khác. Một shuffle có thể đọc cả block cục bộ lẫn block từ executor khác.

Một tiến trình shuffle thường gồm:

1. Phía tạo dữ liệu xác định partition đích của từng khóa hoặc từng bản ghi.
2. Có thể tổng hợp cục bộ nếu phép toán hỗ trợ.
3. Dữ liệu được serialize và tạo đầu ra shuffle.
4. Phía nhận đọc các phần thuộc partition đích từ các đầu ra trước đó.
5. Phía nhận hợp nhất, tổng hợp, join hoặc sắp xếp theo yêu cầu.

Shuffle bổ sung I/O, serialization, truyền dữ liệu và quản lý dữ liệu trung gian. Nó là một cơ chế cần thiết của nhiều phép toán phân tán, không phải mặc định là lỗi thiết kế. [Cơ chế shuffle của RDD](https://spark.apache.org/docs/3.5.6/rdd-programming-guide.html#shuffle-operations).

## 4. Nhìn dữ liệu cần gặp nhau, rồi mới nhìn tên phép toán

Ba câu hỏi có ích:

1. Mỗi partition hiện có đủ thông tin để tính đúng đầu ra của nó không?
2. Các bản ghi cùng khóa hoặc cùng thứ tự toàn cục đã ở đúng nơi chưa?
3. Spark có metadata chứng minh cách phân vùng đó hay phải phân phối lại?

Ví dụ:

| Mục tiêu | Dữ liệu cần thiết | Dự đoán ban đầu |
|---|---|---|
| Chỉ giữ đơn paid | Mỗi hàng tự xác định được trạng thái | Không cần shuffle cho riêng phép lọc |
| Đổi amount từ số nguyên sang chuỗi hiển thị | Mỗi giá trị tự tính được | Không cần shuffle cho riêng phép đổi |
| Tổng tiền mỗi merchant trên tập chưa phân vùng theo merchant | Các hàng cùng merchant từ nhiều partition | Thường cần shuffle |
| Sắp thứ tự toàn bộ tập theo số tiền | Cần quan hệ thứ tự giữa các partition | Thường cần phân vùng lại theo khoảng rồi sort |
| Join hai tập chưa có bố trí phù hợp | Các hàng khớp khóa phải gặp nhau | Có thể shuffle hoặc broadcast tùy chiến lược |
| Gom bốn partition thành hai, không cân bằng lại hàng | Đọc các partition cha theo nhóm | Có thể narrow |

Tên `join` không đủ để kết luận “hai phía đều shuffle”. Tương tự, một `reduceByKey` có thể không cần **thêm shuffle mới** nếu đầu vào đã có partitioner phù hợp và metadata đó được giữ đúng.

Một pipeline cũng có thể vừa có phần narrow, vừa có ranh giới wide. Nói “toàn bộ job là narrow” dễ làm mất thông tin quan trọng về từng cạnh trong đồ thị.

## 5. Shuffle thường là ranh giới stage, không phải ranh giới mọi hàm

Với chuỗi đơn giản:

```text
đọc dữ liệu → filter → map → reduceByKey → mapValues → collect
```

Nếu đầu vào chưa có partitioner phù hợp:

```mermaid
flowchart LR
    subgraph S1[Phần trước shuffle]
        R[Đọc partition] --> F[filter] --> M[map] --> A[Tổng hợp cục bộ]
    end
    A --> X[Shuffle theo key]
    subgraph S2[Phần sau shuffle]
        B[Hợp nhất theo key] --> V[mapValues] --> C[Trả kết quả]
    end
    X --> B
```

Trong một lượt RDD collect đầu tiên đơn giản như vậy, thường thấy một shuffle map stage và một result stage. Số stage/job thực tế còn chịu ảnh hưởng của action, đầu vào, cache, shuffle đã có, các nhánh khác và lần chạy trước. Đừng ghi cứng “mỗi wide operation luôn thêm đúng một job”.

Cũng không đồng nhất các thuật ngữ sau:

- **Scheduler stage** là stage trong Jobs/Stages của Spark.
- **WholeStageCodegen** là nhóm operator được biên dịch chung trong Spark SQL.
- **AQE query stage** là một thành phần của kế hoạch thích nghi.

Các mã `*(1)`, `*(2)` trong explain thường là codegen id; không dùng chúng như Stage ID của bộ lập lịch. Đối chiếu bằng SQL tab và Jobs/Stages khi cần liên hệ hai cách nhìn.

## 6. Chuẩn bị lab RDD và DataFrame

Môi trường tham chiếu là Spark/PySpark `3.5.6`, Python `3.11`, JDK `17`, chế độ Spark cổ điển có `SparkContext`. Đây là phiên bản cố định cho minh họa, không phải khuyến nghị chọn phiên bản cho production.

Người học cần môi trường Spark đã được cài đặt và hoạt động, driver và Python worker dùng phiên bản Python tương thích. Lab không hướng dẫn cài đặt hoặc thiết lập cluster.

Mở một phiên PySpark mới, ví dụ:

```powershell
pyspark --master "local[4]" --conf spark.sql.shuffle.partitions=2 --conf spark.sql.adaptive.enabled=false --conf spark.sql.autoBroadcastJoinThreshold=-1
```

Sau khi vào Python shell:

```python
from operator import add
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, LongType, StringType
)

print("Spark:", spark.version)
print("Master:", sc.master)
print("UI:", sc.uiWebUrl)

spark.conf.set("spark.sql.shuffle.partitions", "2")
spark.conf.set("spark.sql.adaptive.enabled", "false")
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
```

Trong PySpark shell, `spark` và `sc` đã có sẵn. Nếu dùng notebook, cần kiểm tra đúng runtime và SparkContext hiện tại; tạo builder mới không tự thay master của context đã tồn tại. Spark Connect không cung cấp cùng bề mặt RDD cho lab này.

Ba cấu hình SQL được đặt để dễ quan sát plan ban đầu. `spark.sql.shuffle.partitions` không điều khiển mọi RDD shuffle; với RDD bài sẽ truyền số partition rõ ràng. Tắt AQE và tự broadcast chỉ phục vụ so sánh, không phải bộ cấu hình tối ưu phổ quát.

Giữ phiên Spark đang chạy để xem UI theo URL được in. Chế độ local vẫn có thể thực hiện shuffle; nó chỉ không đại diện chi phí mạng nhiều máy. Các số byte và thời gian phải được đo trong môi trường cụ thể, không lấy từ kết quả kỳ vọng của bài.

## 7. Dữ liệu tự tạo và đáp án độc lập

Mỗi hàng có dạng `(order_id, merchant, status, amount_cents)`. Dùng số nguyên cent để phép cộng trong lab tránh sai số số thực.

```python
buckets = [
    [
        (1, "M1", "paid", 1000),
        (2, "M1", "paid", 2000),
        (3, "M2", "pending", 3000),
    ],
    [
        (4, "M1", "paid", 1500),
        (5, "M3", "paid", 4000),
        (6, "M2", "cancelled", 5000),
    ],
    [
        (7, "M2", "paid", 2500),
        (8, "M1", "paid", 500),
        (9, "M3", "paid", 1000),
    ],
    [
        (10, "M3", "pending", 700),
        (11, "M2", "paid", 1000),
        (12, "M3", "paid", 2000),
    ],
]

base = (
    sc.parallelize(buckets, 4)
    .flatMap(lambda rows: rows)
    .setName("orders_12_rows")
)

def partition_snapshot(rdd):
    return sorted(
        rdd.mapPartitionsWithIndex(
            lambda index, rows: [(index, list(rows))]
        ).collect()
    )

print("Partitions:", base.getNumPartitions())
print(partition_snapshot(base))
```

Hàm snapshot là một action và đưa dữ liệu về driver, chỉ phù hợp tập 12 hàng của lab. Không dùng kiểu `list(rows)` hoặc collect toàn bộ partition như vậy trên dữ liệu lớn.

Với cách khởi tạo bốn bucket trên bốn partition, kiểm tra bố trí quan sát được:

| Partition minh họa | order_id | Số hàng paid |
|---|---|---:|
| P0 | 1, 2, 3 | 2 |
| P1 | 4, 5, 6 | 2 |
| P2 | 7, 8, 9 | 3 |
| P3 | 10, 11, 12 | 2 |

Tự tính kết quả cuối:

| Merchant | Đơn paid | Tổng cent | Tiền hiển thị |
|---|---|---:|---:|
| M1 | 1, 2, 4, 8 | 5000 | 50.00 |
| M2 | 7, 11 | 3500 | 35.00 |
| M3 | 5, 9, 12 | 7000 | 70.00 |
| Toàn bộ | 9 đơn | 15500 | 155.00 |

M1 có hai hàng paid ngay trong P0, đồng thời còn xuất hiện ở P1 và P2. Dữ kiện này giúp phân biệt tổng hợp cục bộ với kết quả toàn cục.

Không gán partition ID của Spark SQL theo bảng này. Sau khi chuyển sang DataFrame hoặc qua shuffle, cách bố trí và hàm băm có thể khác. Merchant nào về partition nào chỉ được xác định cụ thể trong ví dụ RDD có hàm phân vùng tùy chỉnh ở dưới.

## 8. Quan sát chuỗi narrow bằng RDD

Tạo các phép biến đổi:

```python
paid = base.filter(lambda row: row[2] == "paid").setName("paid_orders")

pairs = (
    paid
    .map(lambda row: (row[1], row[3]))
    .setName("merchant_amount_pairs")
)

print(base.getNumPartitions())
print(paid.getNumPartitions())
print(pairs.getNumPartitions())
print(pairs.toDebugString().decode("utf-8"))
```

Ba RDD dự kiến đều có bốn partition. Filter không gom các partition rỗng hoặc cân bằng lại dữ liệu; một partition có thể ít hàng hơn các partition khác nhưng vẫn giữ slot partition của nó.

Hai phép biến đổi trên chưa yêu cầu các hàng M1 ở những partition khác nhau gặp nhau. Chúng tạo chuỗi narrow.

Kích hoạt tính toán có nhãn để tìm trong UI:

```python
sc.setJobGroup(
    "narrow_case",
    "Loc paid va tao cap merchant-amount, khong tong hop"
)

observed_pairs = sorted(pairs.collect())
print(observed_pairs)
```

Kết quả kỳ vọng, không phụ thuộc thứ tự collect ban đầu:

```text
[
  ('M1', 500),
  ('M1', 1000),
  ('M1', 1500),
  ('M1', 2000),
  ('M2', 1000),
  ('M2', 2500),
  ('M3', 1000),
  ('M3', 2000),
  ('M3', 4000)
]
```

`sorted(...)` ở đây là hàm Python chạy **sau collect trên driver**. Nó không phải `RDD.sortByKey()` và không thêm một distributed shuffle. Cách trình bày này chỉ an toàn do kết quả lab rất nhỏ.

Xem Jobs/Stages cho job group `narrow_case`. Với nguồn parallelize nhỏ này, không có bước shuffle do filter/map. Nếu UI có dữ liệu shuffle từ các job khác, phải chọn đúng job thay vì đọc tổng toàn ứng dụng.

`toDebugString()` hiển thị lineage, không phải bằng chứng về thời gian hoặc số byte đã truyền. PySpark có thể gộp nhiều bước Python vào một `PythonRDD`; không yêu cầu mỗi map/filter phải xuất hiện thành một dòng riêng trong lineage.

## 9. Thêm reduceByKey và chỉ rõ dữ liệu phải di chuyển

Định nghĩa hàm phân vùng để kết quả bố trí dễ giải thích:

```python
def merchant_bucket(merchant):
    return int(merchant[1:])

totals = (
    pairs.reduceByKey(
        add,
        numPartitions=2,
        partitionFunc=merchant_bucket
    )
    .setName("merchant_totals")
)

def format_cents(cents):
    return f"{cents // 100}.{cents % 100:02d}"

formatted = totals.mapValues(format_cents).setName("formatted_totals")

print("Input partitioner:", pairs.partitioner)
print("Output partitions:", totals.getNumPartitions())
print(totals.toDebugString().decode("utf-8"))
```

Trong lần này, `pairs` chưa có partitioner chứng minh các khóa cùng merchant đã được gom. Reduce cần phân phối theo hàm đích. Với hai partition, chỉ số đích là kết quả hàm modulo 2:

| Merchant | merchant_bucket | Partition đích |
|---|---:|---:|
| M1 | 1 | Q1 |
| M2 | 2 | Q0 |
| M3 | 3 | Q1 |

Cùng partition đích không có nghĩa cùng key: M1 và M3 vẫn là hai nhóm tổng hợp riêng.

`reduceByKey` hỗ trợ kết hợp cục bộ trước khi gửi kết quả sang phía nhận và yêu cầu hàm reduce có tính kết hợp, giao hoán. Phép cộng số nguyên đáp ứng yêu cầu của lab. [API reduceByKey](https://spark.apache.org/docs/3.5.6/api/python/reference/api/pyspark.RDD.reduceByKey.html).

Các tổng cục bộ minh họa:

| Partition nguồn | Phần đóng góp sau cộng cục bộ |
|---|---|
| P0 | M1 = 3000 |
| P1 | M1 = 1500; M3 = 4000 |
| P2 | M2 = 2500; M1 = 500; M3 = 1000 |
| P3 | M2 = 1000; M3 = 2000 |

Có tám cặp đóng góp logic sau cộng cục bộ thay vì chín hàng paid. Con số này giải thích phép toán; đừng kỳ vọng mục “shuffle records” của mọi giao diện PySpark phải hiện đúng tám, vì có serialization, batching và các đơn vị metric khác nhau.

Kích hoạt action:

```python
sc.setJobGroup(
    "wide_case",
    "Tong merchant voi shuffle theo hai partition"
)

result = sorted(formatted.collect())
print(result)
```

Kỳ vọng:

```text
[('M1', '50.00'), ('M2', '35.00'), ('M3', '70.00')]
```

Trong lineage thường thấy `ShuffledRDD` ở phần tổng hợp. Trong UI, tìm stage ghi shuffle và stage đọc shuffle của action này. `mapValues` sau reduce chỉ đổi giá trị trong partition đã có, không cần shuffle mới; API này cũng giữ partitioning của RDD cặp khóa-giá trị. [API mapValues](https://spark.apache.org/docs/3.5.6/api/python/reference/api/pyspark.RDD.mapValues.html).

Khi thực hiện thêm `partition_snapshot(totals)`, đó là một action bổ sung. Spark có thể tận dụng đầu ra shuffle đã được tạo trước đó; số stage thực sự chạy của action sau có thể khác action đầu. Ghi rõ job đang quan sát.

So sánh có mục đích với cách gom toàn bộ giá trị:

```python
grouped_sum = (
    pairs
    .groupByKey(numPartitions=2, partitionFunc=merchant_bucket)
    .mapValues(sum)
)

print(sorted(grouped_sum.collect()))
```

Kỳ vọng tổng giống nhau. Nhưng groupByKey phải giữ các giá trị của từng key để tạo nhóm, còn reduceByKey có thể gộp thành các tổng nhỏ hơn. Không kết luận tỷ lệ nhanh/chậm từ fixture này. Khi chỉ cần tổng, đừng tạo cả danh sách giá trị theo key nếu không có yêu cầu dùng danh sách đó.

## 10. Cùng reduceByKey, nhưng có thể không thêm shuffle mới

Đây là thí nghiệm riêng, thực hiện sau khi đã hiểu lần reduce từ đầu vào chưa phân vùng.

Tạo và materialize một RDD đã phân vùng:

```python
partitioned = (
    pairs
    .partitionBy(2, merchant_bucket)
    .persist()
    .setName("paid_pairs_partitioned")
)

sc.setJobGroup(
    "prepare_partitioner",
    "Tao va luu RDD da partitionBy"
)

print("Materialized rows:", partitioned.count())
print("Partitioner:", partitioned.partitioner)
print(partition_snapshot(partitioned))
```

Bước chuẩn bị đã phải shuffle từ `pairs`. Persist chỉ lưu dữ liệu khi có action; nó không làm chi phí phân vùng ban đầu biến mất.

Tính cả tổng tiền và số đơn bằng tuple:

```python
def merge_amount_count(left, right):
    return (left[0] + right[0], left[1] + right[1])

preserved = partitioned.mapValues(lambda cents: (cents, 1))

reused = preserved.reduceByKey(
    merge_amount_count,
    numPartitions=2,
    partitionFunc=merchant_bucket
)

print("Partitioner retained:", preserved.partitioner == partitioned.partitioner)
print(reused.toDebugString().decode("utf-8"))

sc.setJobGroup(
    "reuse_partitioner",
    "Tong hop voi partitioner phu hop da co"
)

print(sorted(reused.collect()))
```

Kỳ vọng:

```text
[('M1', (5000, 4)), ('M2', (3500, 2)), ('M3', (7000, 3))]
```

Trong nhánh PySpark tham chiếu, quá trình combine gọi partitionBy; nếu partitioner hiện có bằng partitioner yêu cầu, partitionBy trả lại RDD thay vì tạo một shuffle mới. Thí nghiệm dùng cùng hàm `merchant_bucket` và cùng số partition để giữ điều kiện này. [Mã nguồn partitionBy và combineByKey](https://raw.githubusercontent.com/apache/spark/v3.5.6/python/pyspark/rdd.py).

Lineage `reused` vẫn chứa shuffle đã xảy ra khi tạo `partitioned`. Cần trả lời “có thêm shuffle sau mapValues không”, không chỉ tìm chữ `ShuffledRDD` ở bất kỳ đâu trong toàn bộ lineage.

Đối chứng bằng map thông thường:

```python
metadata_lost = partitioned.map(
    lambda item: (item[0], (item[1], 1))
)

reshuffled = metadata_lost.reduceByKey(
    merge_amount_count,
    numPartitions=2,
    partitionFunc=merchant_bucket
)

print("After map:", metadata_lost.partitioner)
print(reshuffled.toDebugString().decode("utf-8"))

sc.setJobGroup(
    "lost_partitioner",
    "Tong hop sau map khong giu metadata partitioner"
)

print(sorted(reshuffled.collect()))
```

Hai kết quả vẫn phải giống nhau. Map ở đây không đổi key thực tế nhưng mặc định không giữ partitioner metadata. Spark không có bằng chứng cần thiết nên có thể phải phân vùng lại ở reduce kế tiếp.

Không tùy tiện đặt `preservesPartitioning=True` cho một hàm có thể đổi key. Metadata sai có thể khiến Spark bỏ bước phân phối cần thiết và tạo kết quả sai. Chỉ giữ partitioner khi ngữ nghĩa thực sự bảo đảm nó vẫn hợp lệ.

Sau khi hoàn tất thí nghiệm:

```python
partitioned.unpersist()
```

Tránh thêm partitionBy trước mọi phép reduce với hy vọng sẽ nhanh hơn. Nếu chỉ dùng một lần, bạn có thể đã chuyển chi phí shuffle sang bước chuẩn bị mà chưa giảm tổng công việc.

## 11. Coalesce và repartition: số partition không chứng minh loại dependency

Từ `pairs` có bốn partition, so sánh:

```python
fewer_narrow = pairs.coalesce(2, shuffle=False)
fewer_shuffle = pairs.repartition(2)

print("coalesce:", fewer_narrow.getNumPartitions())
print("repartition:", fewer_shuffle.getNumPartitions())

print(fewer_narrow.toDebugString().decode("utf-8"))
print(fewer_shuffle.toDebugString().decode("utf-8"))

sc.setJobGroup("coalesce_two", "Gom partition khong shuffle")
print(sorted(fewer_narrow.collect()))

sc.setJobGroup("repartition_two", "Phan phoi lai thanh hai partition")
print(sorted(fewer_shuffle.collect()))
```

Cả hai dự kiến có hai partition và cùng chín cặp dữ liệu. Khác biệt là cách đạt được bố trí đó:

| Cách làm | Cơ chế | Hệ quả cần cân nhắc |
|---|---|---|
| Coalesce không shuffle | Gom các partition cha theo nhóm | Có thể giữ lệch tải; giảm mức song song |
| Repartition | Phân phối lại dữ liệu qua shuffle | Tốn chi phí trao đổi nhưng có thể bố trí lại công việc |
| RDD coalesce với shuffle=True | Cho phép thêm shuffle | Không còn là ví dụ narrow như cột đầu |

API RDD có tham số `shuffle` rõ ràng. Vì vậy chỉ thấy từ `coalesce` mà không đọc tham số là chưa đủ. [API RDD.coalesce](https://spark.apache.org/docs/3.5.6/api/python/reference/api/pyspark.RDD.coalesce.html).

Một sơ đồ narrow nhiều-cha-một-con:

```mermaid
flowchart LR
    P0[P0] --> Q0[Q0 đọc P0 và P1]
    P1[P1] --> Q0
    P2[P2] --> Q1[Q1 đọc P2 và P3]
    P3[P3] --> Q1
```

Sơ đồ minh họa một cách gom, không hứa đúng ánh xạ parent ID mà mọi phiên bản coalescer sẽ chọn.

`coalesce(1)` có thể khiến một phần lớn công việc chạy với mức song song rất thấp. Không có shuffle mới vẫn có thể chậm hơn một phương án có shuffle. Tránh ép mọi đầu ra thành một partition chỉ để có một tệp nhỏ đẹp trong thư mục, nhất là khi dữ liệu lớn.

Tăng số partition bằng coalesce không shuffle không tạo thêm mức song song theo ý muốn. Muốn phân phối lại lên nhiều partition hơn, cần một cơ chế như repartition và chấp nhận chi phí tương ứng.

## 12. DataFrame: đọc physical plan của phép tổng hợp

Tạo DataFrame từ cùng RDD, khai báo schema để tránh suy luận kiểu:

```python
schema = StructType([
    StructField("order_id", LongType(), False),
    StructField("merchant", StringType(), False),
    StructField("status", StringType(), False),
    StructField("amount_cents", LongType(), False),
])

orders_df = spark.createDataFrame(base, schema=schema)

paid_df = (
    orders_df
    .where(F.col("status") == "paid")
    .select("order_id", "merchant", "amount_cents")
)

merchant_totals_df = (
    paid_df
    .groupBy("merchant")
    .agg(F.sum("amount_cents").alias("total_cents"))
)

paid_df.explain("formatted")
merchant_totals_df.explain("formatted")
```

Trong `paid_df`, dự kiến thấy scan, filter và project; riêng việc lọc và chọn cột không yêu cầu một shuffle mới.

Trong tổng hợp theo merchant, với đầu vào chưa được SQL planner biết là phân vùng phù hợp và AQE đang tắt, thường thấy dạng:

```text
HashAggregate: merchant, sum cuối
+- Exchange hashpartitioning(merchant, 2)
   +- HashAggregate: merchant, partial_sum
      +- Project / Filter
         +- Scan
```

Đây là sơ đồ rút gọn để đọc quan hệ, không phải chuỗi output nguyên văn của mọi runtime. ID biểu thức, tên scan, codegen và một số operator có thể khác.

Đọc plan từ dưới lên:

1. Scan đọc đầu vào.
2. Filter loại trạng thái không paid.
3. Partial aggregate cộng cục bộ.
4. Exchange gom phần đóng góp theo merchant.
5. Aggregate cuối tạo tổng toàn cục.

Chạy đúng truy vấn đang quan sát:

```python
sc.setJobGroup(
    "df_aggregate",
    "DataFrame tong merchant co Exchange"
)

df_result = sorted(
    (row["merchant"], row["total_cents"])
    for row in merchant_totals_df.collect()
)
print(df_result)
```

Kỳ vọng:

```text
[('M1', 5000), ('M2', 3500), ('M3', 7000)]
```

Không dùng `merchant_totals_df.count()` làm bằng chứng duy nhất về chi phí của truy vấn lấy đủ các cột kết quả. Action count tạo yêu cầu kết quả khác, và optimizer có thể loại những phép tính không cần cho việc đếm.

RDD partitioner và SQL output partitioning là hai lớp metadata khác nhau. Một RDD đã partitionBy rồi chuyển thành DataFrame không mặc nhiên khiến Catalyst biết và tận dụng bố trí theo cột như mong muốn. Hãy kiểm tra plan thay vì suy từ hành động đã làm ở API khác.

So sánh repartition theo cột với coalesce của DataFrame:

```python
paid_df.repartition(2, "merchant").explain("formatted")
paid_df.coalesce(2).explain("formatted")
```

Repartition theo cột tạo yêu cầu phân vùng hash theo biểu thức; coalesce giảm partition bằng dependency narrow. API DataFrame coalesce không có tham số shuffle như API RDD; khi cần phân phối lại dùng repartition. [DataFrame.repartition](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.repartition.html), [DataFrame.coalesce](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.coalesce.html).

Nếu thêm `repartition(2, "merchant")` trước groupBy, Spark có thể dùng phân vùng đó cho bước tổng hợp thay vì thêm một exchange khác. Tuy nhiên, partial aggregation có thể bị đặt sau một exchange do người dùng ép thêm, làm lượng dữ liệu trao đổi tăng so với kế hoạch ban đầu. Đếm exchange và xem vị trí partial aggregate; đừng mặc định repartition sớm là tối ưu.

## 13. Join: shuffle join và broadcast join cần đọc khác nhau

Tạo dimension merchant với mỗi merchant đúng một vùng:

```python
region_schema = StructType([
    StructField("merchant", StringType(), False),
    StructField("region", StringType(), False),
])

regions_df = spark.createDataFrame(
    sc.parallelize(
        [("M1", "North"), ("M2", "South"), ("M3", "North")],
        2
    ),
    schema=region_schema
)
```

Tình huống A: yêu cầu chiến lược merge cho phép nối bằng khóa:

```python
merge_join_df = (
    paid_df
    .hint("merge")
    .join(regions_df.hint("merge"), on="merchant", how="inner")
)

merge_join_df.explain("formatted")
```

Với hai đầu vào như lab, dự kiến thấy `SortMergeJoin`, sort cục bộ và exchange theo merchant ở các phía cần đáp ứng phân phối. Sort trong nhánh join không tự đồng nghĩa một shuffle riêng; exchange mới là nơi cần kiểm tra phân phối dữ liệu.

Chạy và chỉ thu tập nhỏ để đối chiếu:

```python
sc.setJobGroup("df_merge_join", "Join theo khoa voi chien luoc merge")

merge_rows = sorted(
    (row["order_id"], row["merchant"], row["region"], row["amount_cents"])
    for row in merge_join_df.collect()
)
print(merge_rows)
```

Tình huống B: đánh dấu dimension nhỏ để broadcast:

```python
broadcast_join_df = paid_df.join(
    F.broadcast(regions_df),
    on="merchant",
    how="inner"
)

broadcast_join_df.explain("formatted")

sc.setJobGroup("df_broadcast_join", "Join voi dimension broadcast")

broadcast_rows = sorted(
    (row["order_id"], row["merchant"], row["region"], row["amount_cents"])
    for row in broadcast_join_df.collect()
)

print(broadcast_rows)
print("Same output:", merge_rows == broadcast_rows)
```

Trong phép nối equi-inner phù hợp của lab, dự kiến thấy `BroadcastHashJoin` và `BroadcastExchange` cho dimension. Chín đơn paid vẫn là chín hàng sau join vì dimension có một hàng mỗi merchant. Kết quả hai chiến lược phải giống nhau.

`broadcast()` đánh dấu DataFrame làm ứng viên cho broadcast join. Đây vẫn là trao đổi dữ liệu: dimension được đưa đến các nơi cần nó, tiêu tốn bộ nhớ và có thể mất thời gian chuẩn bị. Nó không phải kiểu shuffle gom cả hai phía theo key. [API broadcast](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.functions.broadcast.html).

Trong Spark SQL, join hint còn phụ thuộc khả năng hỗ trợ của loại join; không mọi hint đều được chọn trong mọi tình huống. Lab dùng equi-inner join để minh họa một trường hợp phù hợp.

Các giới hạn cần giữ:

- Một phía trước broadcast có thể đã shuffle để tổng hợp hoặc chuẩn bị dữ liệu. Broadcast join không xóa chi phí đó.
- Nếu sau join còn groupBy region, có thể cần shuffle tiếp cho bước tổng hợp region.
- Broadcast một bảng quá lớn có thể gây áp lực bộ nhớ hoặc timeout. Không ép broadcast chỉ vì muốn “không có shuffle”.
- Dimension bị trùng merchant sẽ làm tăng số hàng join theo ngữ nghĩa quan hệ; đổi chiến lược join không tự sửa dữ liệu trùng.

Không đánh đồng `BroadcastExchange` với `Exchange hashpartitioning`. Cùng từ exchange chỉ ra một hình thức trao đổi, nhưng cách phân phối và chi phí khác nhau.

## 14. Sort cục bộ, sort toàn cục và các phép toán dễ nhầm

So sánh hai truy vấn:

```python
local_sort_df = paid_df.sortWithinPartitions("amount_cents", "order_id")
global_sort_df = paid_df.orderBy("amount_cents", "order_id")

local_sort_df.explain("formatted")
global_sort_df.explain("formatted")
```

`sortWithinPartitions` chỉ bảo đảm thứ tự bên trong từng partition. Nó không tạo thứ tự toàn cục giữa các partition. [API sortWithinPartitions](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.sortWithinPartitions.html).

Với đầu vào nhiều partition của lab:

| Truy vấn | Dấu hiệu thường thấy | Bảo đảm |
|---|---|---|
| sortWithinPartitions | Sort cục bộ, không cần exchange mới chỉ vì local sort | Mỗi partition có thứ tự |
| orderBy | Exchange theo range rồi Sort | Thứ tự toàn cục theo các cột được yêu cầu |

Dữ liệu có thể đã có thuộc tính phân vùng/thứ tự cần thiết hoặc optimizer có thể thay đổi kế hoạch. Kết luận cuối dựa trên plan thực tế, không phải một bảng tên hàm áp cho mọi đầu vào.

Trên fixture nhỏ, chạy:

```python
sc.setJobGroup("df_global_sort", "Sap xep toan cuc tap paid nho")

print([
    (row["order_id"], row["amount_cents"])
    for row in global_sort_df.collect()
])
```

Kỳ vọng thứ tự amount tăng, rồi order_id tăng khi amount bằng nhau:

```text
[(8, 500), (1, 1000), (9, 1000), (11, 1000),
 (4, 1500), (2, 2000), (12, 2000), (7, 2500), (5, 4000)]
```

`orderBy(...).limit(k)` có thể có một kế hoạch top-k chuyên biệt; không suy nó giống hoàn toàn việc sắp xếp và xuất toàn bộ tập.

Các phép toán khác cần đặt câu hỏi phân phối:

- `distinct` hoặc `dropDuplicates` toàn cục thường phải đối chiếu các hàng/khóa từ nhiều partition.
- Window có `partitionBy(key)` thường yêu cầu gom theo key và sort theo thứ tự trong nhóm.
- Window không có partition key có thể đưa dữ liệu vào một partition cho yêu cầu toàn cục, tạo nút thắt.
- `union` bản thân thường nối các partition, không tự dedup; nếu sau đó distinct thì câu hỏi shuffle nằm ở bước distinct.
- `collect` chuyển kết quả về driver. Dù không phải shuffle giữa các executor, nó vẫn có chi phí truyền và giới hạn bộ nhớ driver.

Không dùng “có sort” như tiêu chí duy nhất để kết luận có shuffle. Sort cục bộ có thể dùng nhiều CPU và spill dù không thêm exchange phân phối.

## 15. AQE có thể thay đổi kế hoạch và số partition sau shuffle

Adaptive Query Execution dùng thống kê lúc chạy để điều chỉnh một số phần của Spark SQL. Nó có thể gộp partition sau shuffle, thay chiến lược join hoặc xử lý một số trường hợp lệch tải. Bài đã tắt AQE ở đầu để kế hoạch cơ bản dễ quan sát. [AQE trong Spark 3.5.6](https://spark.apache.org/docs/3.5.6/sql-performance-tuning.html#adaptive-query-execution).

Thí nghiệm riêng:

```python
spark.conf.set("spark.sql.adaptive.enabled", "true")
spark.conf.set("spark.sql.adaptive.coalescePartitions.enabled", "true")

adaptive_totals_df = (
    paid_df
    .groupBy("merchant")
    .agg(F.sum("amount_cents").alias("total_cents"))
)

adaptive_totals_df.explain("formatted")

sc.setJobGroup("df_aqe", "Tong hop voi AQE bat")

adaptive_result = sorted(
    (row["merchant"], row["total_cents"])
    for row in adaptive_totals_df.collect()
)

print(adaptive_result)
adaptive_totals_df.explain("formatted")
```

So sánh trước/sau action, tìm `AdaptiveSparkPlan`, final plan, query stage hoặc adaptive shuffle reader nếu xuất hiện trong runtime.

Với dữ liệu rất nhỏ, AQE có thể gộp các partition shuffle. Không hứa chắc một số partition cuối cùng chỉ từ cấu hình `spark.sql.shuffle.partitions=2`. Số ban đầu và số thực thi sau điều chỉnh là hai thông tin cần ghi riêng.

Gộp partition **sau shuffle** không có nghĩa shuffle trước đó chưa từng xảy ra. Map output có thể đã được tạo để AQE đọc thống kê rồi mới chọn cách đọc. Tương tự, một join đổi chiến lược khi chạy có thể vẫn chịu một phần chi phí chuẩn bị ban đầu.

Không áp dụng kết luận AQE của DataFrame trực tiếp cho RDD `reduceByKey`. Chúng thuộc các cơ chế lập kế hoạch khác nhau.

Sau thí nghiệm, nếu tiếp tục so sánh kế hoạch tĩnh của các mục trước:

```python
spark.conf.set("spark.sql.adaptive.enabled", "false")
```

Tạo lại truy vấn cần đo và ghi rõ cấu hình tại thời điểm tạo/thực thi. Không so một truy vấn đã chạy có AQE với một truy vấn mới không AQE rồi bỏ qua sự khác biệt này.

## 16. Đọc UI để xác nhận điều đã dự đoán

Một cách đọc có trình tự:

1. Chọn đúng application và action/job group.
2. Từ Jobs, xem DAG và các stage liên quan.
3. Tìm stage tạo shuffle output và stage đọc shuffle.
4. Với DataFrame/SQL, đối chiếu SQL tab và physical plan.
5. Mở task metrics để xem phân bố thời gian và lượng dữ liệu, không chỉ tổng.

UI có các metric shuffle read/write, đọc cục bộ/từ xa, fetch wait, spill và task duration. Shuffle read có thể bao gồm cả đọc local lẫn remote. [Spark Web UI](https://spark.apache.org/docs/3.5.6/web-ui.html).

Phiếu quan sát:

| Bằng chứng | Câu hỏi cần trả lời |
|---|---|
| Lineage RDD | Shuffle mới nằm ở cạnh nào? Có phải shuffle cũ trong tổ tiên không? |
| Physical plan | Exchange là hash/range/single-partition hay broadcast? |
| Shuffle write | Stage nào tạo đầu ra và lượng dữ liệu bao nhiêu? |
| Shuffle read | Stage nào nhận dữ liệu, local và remote có đặc điểm gì? |
| Task duration | Đều nhau hay một số task kéo dài? |
| Spill | Có áp lực cấu trúc tổng hợp/sort và I/O trung gian không? |
| Output | Kết quả và grain có còn đúng sau thay đổi không? |

Một số cách diễn giải cần tránh:

- Remote shuffle read bằng 0 trong local mode không chứng minh không có shuffle.
- Nhiều shuffle byte không tự chứng minh nghẽn mạng; serialization, disk hoặc các task chậm cũng có thể là thành phần lớn.
- Spill memory và spill disk không phải hai số đo cùng dạng để trừ trực tiếp. Cách biểu diễn dữ liệu trong bộ nhớ và trên đĩa có thể khác.
- Tổng thời gian các task không bằng thời gian thực của job do task có thể chạy song song.
- Một stage có nhiều task hơn không bảo đảm nhanh hơn; overhead và kích thước task cũng quan trọng.
- “Skipped stage” trong một action sau có thể do đã có đầu ra dùng lại, không đồng nghĩa một phép biến đổi bị loại khỏi logic kết quả.

Không lấy Stage ID cụ thể trong một ảnh chụp làm quy tắc. ID thay đổi theo các action chẩn đoán, lần thử lại và lịch sử phiên Spark.

Trong lab, `partition_snapshot`, count, collect và các thí nghiệm khác đều tạo thêm công việc. Tách nhãn action giúp không gộp chúng vào một phép đo rồi kết luận sai về pipeline chính.

## 17. Chi phí shuffle và skew cần nhìn theo phân bố dữ liệu

Một ước lượng tư duy cho chi phí, không phải phương trình benchmark:

```text
Chi phí trao đổi =
  tạo dữ liệu cần trao đổi
  + serialize và ghi
  + đọc/truyền các block
  + hợp nhất, tổng hợp hoặc sort phía nhận
  + chờ các phần chậm và điều phối
```

Đầu ra cuối có ba hàng không có nghĩa chỉ ba hàng dữ liệu phải được xử lý. Để tạo ba tổng, Spark vẫn phải đọc các đơn liên quan và kết hợp phần đóng góp.

Các yếu tố chính:

| Yếu tố | Vì sao ảnh hưởng |
|---|---|
| Số byte trước exchange | Nhiều cột và payload lớn tăng dữ liệu trao đổi |
| Mức lặp key mỗi partition | Tổng hợp cục bộ có thể giảm nhiều đóng góp |
| Số key phân biệt | Nhiều nhóm làm tăng trạng thái tổng hợp |
| Phân bố key | Key nóng có thể dồn công việc vào ít partition |
| Số partition đích | Quá ít dễ quá tải; quá nhiều dễ tăng overhead |
| Chiến lược join | Quyết định phía nào phải phân phối và giữ cấu trúc gì |
| Bộ nhớ và đĩa | Ảnh hưởng spill, GC và tốc độ I/O |
| Khả năng tái sử dụng | Cache/partitioning đúng chỗ có thể tránh làm lại |

**Skew** là lệch phân bố công việc hoặc dữ liệu. Ví dụ một key chiếm phần lớn bản ghi có thể về cùng một partition hash. Chỉ tăng số partition đích không tự chia key đó sang nhiều partition khi phép phân vùng vẫn dựa trên cùng key.

Nhưng cần đo trước khi kết luận. Một task chậm có thể do đọc file lớn, executor gặp GC, tài nguyên bị cạnh tranh hoặc lỗi thử lại, không nhất thiết do key skew.

Với phép cộng có thể tổng hợp cục bộ, nhiều hàng của cùng key trong một partition có thể được gộp sớm. Vì vậy “key có nhiều hàng” chưa đủ dự đoán số byte shuffle của reduceByKey. Với groupByKey hoặc join nhiều-nhiều, trạng thái và lượng đầu ra có thể lớn hơn đáng kể.

Các hướng xử lý skew như chia key có kiểm soát rồi tổng hợp hai bước chỉ phù hợp khi giữ được ngữ nghĩa. Không thêm một salt ngẫu nhiên vào key rồi bỏ bước hợp nhất cuối; điều đó sẽ tạo nhiều nhóm cho cùng merchant và sai kết quả.

Trong lab, M1 và M3 cùng về Q1 theo hàm tùy chỉnh. Điều này minh họa việc nhiều key khác nhau chia sẻ một partition; không phải một benchmark skew lớn hoặc cách chọn partitioner tối ưu cho mọi hệ thống.

## 18. Giảm shuffle bằng thay đổi có thể chứng minh đúng

Ưu tiên giảm dữ liệu không cần thiết trước ranh giới trao đổi và tránh làm lại công việc:

| Hướng thay đổi | Cần chứng minh |
|---|---|
| Lọc sớm | Điều kiện lọc giữ nguyên tập kết quả theo yêu cầu |
| Chọn cột cần thiết | Các bước sau không cần những cột đã bỏ |
| Tổng hợp cục bộ/từng bước | Phép kết hợp có đúng tính chất và grain |
| Dùng reduceByKey thay groupByKey để tính tổng | Không có bước sau cần toàn bộ danh sách giá trị |
| Giữ partitioner khi chỉ đổi value | Key và quy tắc phân vùng vẫn hợp lệ |
| Tái sử dụng bố trí dữ liệu | Có nhiều lần sử dụng đủ để bù chi phí chuẩn bị/lưu |
| Broadcast phía nhỏ phù hợp | Dữ liệu và cấu trúc build vừa tài nguyên; join hỗ trợ |
| Bỏ repartition thừa | Yêu cầu phân phối/thứ tự của bước sau vẫn được đáp ứng |

Một ví dụ dễ làm sai: lọc một cột ở phía phải của outer join trước hoặc sau join có thể cho ngữ nghĩa khác nhau. Không chuyển filter qua ranh giới chỉ vì muốn giảm byte shuffle mà chưa kiểm tra kết quả.

Một ví dụ khác: muốn trung bình amount của merchant, không thể lấy trung bình không trọng số của trung bình từng partition nếu số hàng khác nhau. Cần mang cả tổng và số lượng, rồi chia ở cuối:

```text
Trung bình toàn cục = tổng các tổng cục bộ / tổng các số lượng cục bộ
```

Thí nghiệm tuple `(total_cents, order_count)` trong mục 10 đã tạo trạng thái phù hợp cho cách tính này. Tính phần chia theo kiểu số và độ chính xác nghiệp vụ cần thiết.

Đừng xóa shuffle khi chính yêu cầu là đưa các khóa từ nhiều nơi về cùng nhóm. Mục tiêu là dữ liệu được trao đổi đúng mức, tại đúng chỗ, với phân bố và chiến lược phù hợp.

Phân biệt ba cách dùng từ partition:

- `RDD.partitionBy`: phân vùng RDD key-value bằng partitioner.
- `Window.partitionBy`: khai báo nhóm logic của window.
- `DataFrameWriter.partitionBy`: tổ chức đầu ra theo các cột phân vùng, thường thành bố trí thư mục của định dạng ghi.

Chúng không có cùng lời hứa về số task, số tệp hay số shuffle. Việc một bảng Parquet có thư mục theo merchant cũng không tự chứng minh mọi truy vấn đọc bảng đó đã có distribution phù hợp cho join hoặc groupBy.

Khi thử tối ưu, giữ cùng dữ liệu, cấu hình liên quan và trạng thái cache đủ rõ để so sánh. Xác nhận kết quả trước, rồi mới so thời gian, byte shuffle, spill và phân bố task. Fixture nhỏ này phù hợp học cơ chế; đánh giá hiệu năng cần dữ liệu đại diện.

## 19. Bài tập nhận diện và dự đoán

### Đề bài

1. Trong `base → filter paid → map merchant-amount`, vì sao không cần gom các hàng cùng merchant? Số partition dự kiến là bao nhiêu?
2. Tính tổng cent và số đơn paid của từng merchant từ fixture, không dùng output Spark làm đáp án chuẩn.
3. Với đầu vào pairs chưa có partitioner, vì sao reduceByKey cần shuffle? M1 được tổng hợp từ những partition nào trong bố trí minh họa?
4. Theo merchant_bucket và hai partition đích, key nào về Q0, key nào về Q1? M1 và M3 chung partition có làm chúng bị gộp thành một key không?
5. Vì sao mapValues sau reduce không thêm shuffle? Nó có nghĩa toàn bộ lineage không còn shuffle không?
6. Coalesce từ bốn xuống hai partition không shuffle và repartition xuống hai có khác nhau không, dù cả hai có cùng số partition?
7. Trong thí nghiệm mục 10, tại sao reduceByKey sau mapValues có thể không thêm shuffle, còn sau map thường lại cần?
8. Physical plan có BroadcastExchange. Có thể kết luận nó là hash shuffle của cả hai phía join không?
9. Vì sao sortWithinPartitions không thay thế orderBy khi yêu cầu toàn cục?
10. AQE làm số partition đọc sau shuffle giảm xuống. Có thể kết luận shuffle ban đầu đã biến mất không?
11. Tăng số shuffle partition có chắc sửa được một key nóng không? Cần xem metric nào để kiểm chứng giả thuyết skew?
12. So sánh hai đề xuất: “thêm repartition trước mọi groupBy” và “đọc plan, vị trí partial aggregate rồi đo”. Đề xuất nào có bằng chứng tốt hơn, vì sao?
13. Viết báo cáo cho một thí nghiệm đã chạy hoặc dự định chạy, ghi rõ phần chưa có số đo.

### Gợi ý thực hành mở rộng

Trên một nhánh thử nghiệm riêng, vẫn dùng fixture nhỏ:

- Giữ cùng truy vấn tổng hợp, lần lượt đặt shuffle partition là 2 và 4; tắt AQE để quan sát cấu hình cơ bản.
- Kiểm tra tổng và số nhóm không đổi; đừng yêu cầu merchant luôn ở cùng partition ID.
- Bật AQE, tạo lại truy vấn và quan sát final plan sau action.
- So sánh join merge và broadcast có cùng chín hàng cùng tổng amount hay không.
- Quan sát một action chạy lần đầu với một action dùng lại dữ liệu đã materialize; ghi trạng thái cache và đầu ra shuffle có thể tái sử dụng.

Mỗi lần thay một yếu tố chính để giải thích được khác biệt. Không ghi thời gian hoặc số byte giả định vào cột “đã đo”.

## 20. Tự đối chiếu và phiếu quan sát

### Đáp án định hướng

1. Filter và map chỉ cần nội dung từng partition, chưa yêu cầu tổng theo key trên toàn tập. Base, paid và pairs dự kiến đều có 4 partition.
2. M1: 4 đơn, 5000 cent. M2: 2 đơn, 3500 cent. M3: 3 đơn, 7000 cent. Toàn bộ 9 đơn và 15500 cent.
3. Merchant xuất hiện ở nhiều partition và chưa có bố trí được chứng minh phù hợp. M1 có đóng góp ở P0, P1 và P2; tổng cục bộ P0 là 3000, P1 là 1500, P2 là 500.
4. M2 về Q0; M1 và M3 về Q1. Phép tổng hợp vẫn phân biệt key, nên hai tổng M1 và M3 không bị nhập thành một tổng.
5. Chỉ đổi value, không cần chuyển key sang partition khác, và mapValues giữ partitioner. Shuffle để tạo totals vẫn là tổ tiên trong lineage.
6. Khác cơ chế. Coalesce không shuffle gom parent partition và có thể giữ lệch tải; repartition phân phối lại dữ liệu với chi phí shuffle. Số partition bằng nhau không chứng minh hai dependency giống nhau.
7. MapValues giữ metadata partitioner phù hợp với cùng số partition và hàm phân vùng. Map thường mặc định làm mất metadata đó, nên reduce cần thiết lập lại phân vùng dù key thực tế chưa đổi.
8. Không. Broadcast phân phối phía build cho các nơi dùng nó. Cần đọc loại join và từng exchange, đồng thời kiểm tra các bước phía trước/sau join.
9. Thứ tự cục bộ không ràng buộc quan hệ giữa partition. OrderBy cần bảo đảm thứ tự theo yêu cầu toàn tập; plan có thể thêm range exchange và sort.
10. Không. AQE có thể gộp cách đọc sau khi map output shuffle đã được tạo. Phải phân biệt số partition dự kiến ban đầu với final plan.
11. Không chắc. Một key vẫn đi về một hash partition theo cùng quy tắc. Xem lượng dữ liệu theo task, duration, số hàng/key, spill, fetch wait và tình trạng executor để phân biệt skew với các nguyên nhân khác.
12. Đọc plan và đo có bằng chứng tốt hơn. Repartition ép thêm có thể thay vị trí partial aggregate hoặc thêm trao đổi không cần thiết; cần kiểm tra ngữ nghĩa và tổng chi phí.
13. Báo cáo ghi version, query/action, input, cấu hình, cache, dự đoán và metric thực tế. Nếu chưa chạy, ghi “chưa thực hiện”, không dùng các số kỳ vọng làm benchmark.

Mẫu phiếu quan sát:

```text
Thí nghiệm:
Spark/PySpark, Python, Java:
Master, executor/tài nguyên nếu có:
Dữ liệu, số hàng, grain và phân bố key:
API và action đang quan sát:
Partition đầu vào / partitioner hoặc SQL distribution:
Cấu hình SQL shuffle, AQE, broadcast liên quan:
Dự đoán narrow/wide tại từng cạnh:
Lineage hoặc physical plan trước action:
Job group / job / stage / SQL execution quan sát:
Shuffle write và read, local/remote:
Task duration, spill và dấu hiệu skew:
Final plan nếu dùng AQE:
Kết quả dữ liệu và phép đối chiếu:
Cache hoặc đầu ra được tái sử dụng:
Giới hạn của thí nghiệm:
Kết luận và bước tiếp theo:
```

Khi đã hoàn tất quan sát trong một phiên lab riêng, có thể dừng ứng dụng:

```python
spark.stop()
```

Không dừng SparkContext của một notebook hoặc dịch vụ dùng chung chỉ để kết thúc ví dụ.

Nhận diện dependency là bước nối yêu cầu dữ liệu với cách Spark thực thi. Hãy giải thích dữ liệu cần gặp nhau ở đâu, chỉ ra ranh giới trong lineage hoặc plan, rồi dùng metric và kết quả để xác nhận cách hiểu đó.