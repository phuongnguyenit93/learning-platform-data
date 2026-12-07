# Apache Spark: đồ thị phụ thuộc và kế hoạch xử lý phân tán

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích cách Apache Spark biểu diễn dependency trong RDD lineage.
- Phân biệt narrow dependency và wide dependency, đồng thời nhận diện shuffle boundary.
- Mô tả quan hệ giữa job, stage, task, partition, driver và executor.
- Giải thích vai trò của DAG Scheduler và TaskScheduler trong thực thi phân tán.
- Phân biệt RDD lineage với logical plan và physical plan của DataFrame/SQL.
- Mô tả cách Catalyst phân tích, tối ưu và chọn physical operator.
- Hiểu Adaptive Query Execution (AQE) điều chỉnh kế hoạch dựa trên runtime statistics như thế nào.
- Phân tích ảnh hưởng của partitioning, shuffle, data skew, join strategy và caching.
- Dùng Java RDD API và DataFrame API để quan sát kế hoạch xử lý.
- Đọc Spark UI và explain plan để tìm bottleneck trong pipeline.

Trong **Dataflow Programming**, công việc được mô tả bằng các node và dependency giữa chúng. Apache Spark áp dụng cách nhìn này để xây dựng kế hoạch xử lý dữ liệu phân tán: dữ liệu được chia thành partition, các phép biến đổi tạo dependency, và runtime lập lịch task trên các executor. Spark có thể tối ưu và thực thi pipeline theo từng stage, đồng thời phục hồi một phần công việc dựa trên lineage hoặc cơ chế lưu trữ trung gian.

Khi dùng Spark, cần phân biệt hai lớp kế hoạch. Với RDD API, Spark theo dõi lineage và dependency giữa các RDD. Với DataFrame/SQL API, Spark xây dựng logical plan, tối ưu bằng Catalyst rồi chọn physical plan. Cả hai cuối cùng đều được thực thi phân tán qua job, stage và task, nhưng cách biểu diễn và tối ưu không giống nhau.

Điểm cốt lõi là **graph mô tả quan hệ dữ liệu; scheduler chia công việc thành stage/task và phân phối chúng đến executor**. Một dòng code Java không tương ứng trực tiếp với một task hay một thread. Số partition, dependency, shuffle, physical operator và tài nguyên cluster mới quyết định hình dạng thực thi thực tế.

## 1. Spark trong kiến trúc xử lý phân tán

Một ứng dụng Spark thường có các thành phần:

- **Driver:** chạy chương trình điều khiển, tạo SparkSession/SparkContext, xây dựng kế hoạch và điều phối job.
- **Cluster manager:** cấp phát tài nguyên cho ứng dụng, ví dụ Standalone, YARN hoặc Kubernetes; local mode dùng tiến trình local theo cấu hình.
- **Executor:** process chạy trên worker, thực thi task, giữ dữ liệu cache/shuffle và báo trạng thái về driver.
- **Task:** đơn vị công việc được gửi đến executor, thường xử lý một partition của stage.
- **Partition:** phần dữ liệu logic được xử lý bởi một task tại một stage.

```mermaid
flowchart TD
    APP["Driver application"] --> DAG["DAG Scheduler"]
    DAG --> TASK["Task Scheduler"]
    TASK --> CLUSTER["Cluster manager"]
    CLUSTER --> E1["Executor 1"]
    CLUSTER --> E2["Executor 2"]
    E1 --> T1["Tasks / partitions"]
    E2 --> T2["Tasks / partitions"]
    T1 --> SHUFFLE["Shuffle data"]
    T2 --> SHUFFLE
    SHUFFLE --> NEXT["Downstream stage"]
```

Driver phân tích các phép biến đổi và tạo job khi gặp action. DAG Scheduler chia job thành stage dựa trên dependency, đặc biệt là ranh giới shuffle. TaskScheduler phân phối task đến các executor theo tài nguyên và chính sách locality. Executor thực thi task và trao đổi dữ liệu với executor khác khi cần shuffle.

### 1.1. Driver không xử lý thay toàn bộ dữ liệu

Driver điều phối và giữ metadata cần thiết. Dữ liệu lớn thường được đọc, biến đổi và ghi trên executor. Gọi collect() có thể đưa toàn bộ kết quả về driver; chỉ nên làm với kết quả nhỏ vì driver có giới hạn memory riêng.

### 1.2. Executor là process, task là công việc

Một executor process có thể có nhiều task chạy đồng thời tùy số core được cấp và cấu hình. Task không đồng nghĩa với một executor hay một thread tồn tại lâu dài. Task được lập lịch để xử lý partition cụ thể.

### 1.3. Cluster manager và Spark scheduler

Cluster manager cấp phát executor resource cho ứng dụng. Spark scheduler quyết định task nào chạy trên executor đã được cấp. Hai lớp có vai trò khác nhau: cluster manager cấp tài nguyên process; Spark phân phối công việc bên trong ứng dụng.

## 2. RDD lineage và dependency graph

RDD (Resilient Distributed Dataset) là abstraction dữ liệu phân tán, bất biến theo mô hình biến đổi. Một RDD được chia thành partition và có thể được tạo từ nguồn dữ liệu hoặc từ RDD khác.

Mỗi transformation như map, filter, flatMap, union hoặc reduceByKey tạo RDD mới và ghi nhận dependency với RDD upstream. Spark dùng lineage để biết cách tái tạo partition khi cần.

Ví dụ:

```mermaid
flowchart LR
    A["Source RDD"] --> B["map"]
    B --> C["filter"]
    C --> D["mapToPair"]
    D --> E["reduceByKey"]
    E --> F["collect / save"]
```

Lineage thể hiện chuỗi dependency logic. Nó không có nghĩa mỗi transformation tạo một process hoặc task riêng. Spark có thể pipeline các narrow transformation trong cùng một stage.

### 2.1. Transformation là lazy

Các transformation như map, filter và reduceByKey không nhất thiết thực thi ngay khi được gọi. Chúng tạo kế hoạch/lineage. Action như count, collect, saveAsTextFile hoặc write mới yêu cầu Spark tính kết quả.

Lazy evaluation cho phép Spark nhìn thấy chuỗi công việc trước khi thực thi và tối ưu hoặc pipeline một số phép biến đổi.

### 2.2. Action tạo job

Một action yêu cầu kết quả từ RDD sẽ khởi tạo job. Mỗi action có thể tạo một job riêng, dù dùng chung RDD lineage. Nếu nhiều action cần cùng kết quả trung gian đắt tiền, persist/cache có thể tránh tính lại sau lần materialize đầu tiên.

### 2.3. Lineage và fault recovery

RDD lineage mô tả cách tính lại dữ liệu. Nếu một partition bị mất, Spark có thể tính lại partition đó từ dependency upstream thay vì yêu cầu toàn bộ ứng dụng chạy lại từ đầu. Điều này phụ thuộc nguồn dữ liệu và các dependency còn khả dụng.

Lineage không thay thế checkpoint hoặc durable storage trong mọi trường hợp. Với lineage quá dài hoặc nguồn khó replay, checkpoint có thể cắt lineage và lưu snapshot bền vững theo cấu hình.

## 3. Narrow dependency và wide dependency

Một khái niệm quan trọng trong RDD graph là mức độ phụ thuộc giữa partition upstream và downstream.

### 3.1. Narrow dependency

Narrow dependency xảy ra khi mỗi partition downstream cần dữ liệu từ một số lượng nhỏ, xác định partition upstream. Ví dụ:

- map: partition output phụ thuộc partition input tương ứng.
- filter: output partition được tạo từ partition input tương ứng.
- mapPartitions: xử lý từng partition riêng.

Spark có thể pipeline nhiều narrow transformation trong cùng một stage, vì không cần trao đổi dữ liệu toàn cục giữa các partition.

```mermaid
flowchart LR
    P1["Parent P1"] --> C1["Child C1"]
    P2["Parent P2"] --> C2["Child C2"]
    P3["Parent P3"] --> C3["Child C3"]
```

### 3.2. Wide dependency

Wide dependency xảy ra khi một partition downstream có thể cần dữ liệu từ nhiều partition upstream. Các phép biến đổi như reduceByKey, groupByKey, repartition và một số join thường tạo shuffle dependency.

```mermaid
flowchart LR
    P1["Parent P1"] --> C1["Child C1"]
    P1 --> C2["Child C2"]
    P2["Parent P2"] --> C1
    P2 --> C2
    P3["Parent P3"] --> C1
    P3 --> C2
```

Downstream partition cần dữ liệu được phân phối lại từ nhiều upstream partition. Spark phải ghi và đọc shuffle data qua local disk/network tùy đường đi và cấu hình.

### 3.3. Shuffle là ranh giới tốn kém

Shuffle có thể bao gồm:

- Serialize record.
- Phân vùng record theo partitioner/key.
- Ghi shuffle output ra local storage.
- Fetch block từ executor khác.
- Deserialize, sort hoặc aggregate ở phía reduce.
- Spill ra disk khi memory không đủ.

Shuffle thường tạo stage boundary trong RDD execution. Nó có chi phí network, disk, CPU và memory; số lượng shuffle lớn có thể làm job chậm đáng kể.

### 3.4. Không phải mọi join đều giống nhau

Join trên RDD có thể cần shuffle cả hai phía nếu partitioning không phù hợp. Nếu một phía nhỏ và có thể broadcast, một chiến lược join khác có thể tránh shuffle lớn. Với DataFrame/SQL, Catalyst có thể chọn broadcast hash join hoặc sort-merge join dựa trên thống kê, cấu hình và khả năng thực thi.

Không nên kết luận chỉ từ tên phép toán. Cần xem partitioner, physical plan và Spark UI.

## 4. Từ lineage đến job, stage và task

Spark chuyển graph logic thành các đơn vị thực thi:

| Đơn vị | Ý nghĩa |
| --- | --- |
| Job | Công việc được khởi tạo bởi một action |
| Stage | Nhóm task có thể thực hiện mà không cần chờ shuffle dependency phía trước |
| Task | Một lần thực thi stage trên một partition |
| Partition | Phần dữ liệu được xử lý bởi task |

```mermaid
flowchart TD
    ACTION["Action: save / collect"] --> JOB["Job"]
    JOB --> STAGE1["Stage 1"]
    STAGE1 --> TASKS1["Tasks for input partitions"]
    TASKS1 --> SHUFFLE["Shuffle boundary"]
    SHUFFLE --> STAGE2["Stage 2"]
    STAGE2 --> TASKS2["Tasks for reduce partitions"]
    TASKS2 --> OUTPUT["Output"]
```

### 4.1. DAG Scheduler

DAG Scheduler phân tích dependency của job và chia thành stage. Với RDD, shuffle dependency là ranh giới chính khiến stage phía sau phải chờ shuffle output từ stage trước.

Scheduler cũng theo dõi trạng thái stage, xử lý task/stage failure và lên lịch lại phần công việc cần thiết khi có thể.

### 4.2. TaskScheduler

TaskScheduler nhận task set của stage và phân phối task đến executor. Nó xem xét resource, locality và trạng thái executor. Task có thể phải chờ nếu cluster thiếu slot hoặc executor bận.

### 4.3. Task thường gắn với partition

Trong một stage thông thường, Spark tạo task cho các partition cần xử lý. Nếu một stage có 200 partition, nó có thể tạo khoảng 200 task cho stage đó; số task chạy đồng thời bị giới hạn bởi số slot tài nguyên khả dụng.

### 4.4. Số stage không bằng số transformation

Nhiều narrow transformation có thể được pipeline trong một stage. Một transformation tạo shuffle có thể tạo ranh giới stage. Vì vậy, không thể đếm số dòng map/filter trong code để suy ra số stage.

### 4.5. Retry và speculative execution

Task thất bại có thể được chạy lại theo policy của Spark. Trong một số cấu hình/workload, speculative execution có thể khởi chạy bản sao của task chậm để giảm tail latency. Vì thế, code trong task không nên chứa side effect bên ngoài không idempotent hoặc không được phối hợp commit.

## 5. Java RDD API: quan sát narrow và wide dependency

Ví dụ sau tạo RDD, thực hiện narrow transformations rồi dùng reduceByKey để tổng hợp theo key:

```java
import java.util.Arrays;
import java.util.List;

import org.apache.spark.SparkConf;
import org.apache.spark.api.java.JavaPairRDD;
import org.apache.spark.api.java.JavaRDD;
import org.apache.spark.api.java.JavaSparkContext;
import scala.Tuple2;

public class RddDependencyDemo {
    public static void main(String[] args) {
        SparkConf conf = new SparkConf()
            .setAppName("RddDependencyDemo")
            .setMaster("local[*]");

        JavaSparkContext sc = new JavaSparkContext(conf);
        try {
            JavaRDD<Integer> source = sc.parallelize(
                Arrays.asList(1, 2, 3, 4, 5, 6, 7, 8),
                4
            );

            JavaRDD<Integer> doubled =
                source.map(value -> value * 2);

            JavaRDD<Integer> filtered =
                doubled.filter(value -> value >= 8);

            JavaPairRDD<Integer, Integer> keyed =
                filtered.mapToPair(value ->
                    new Tuple2<>(value % 3, value)
                );

            // reduceByKey generally introduces a shuffle dependency.
            JavaPairRDD<Integer, Integer> totals =
                keyed.reduceByKey(Integer::sum);

            List<Tuple2<Integer, Integer>> result = totals.collect();
            result.forEach(System.out::println);
        } finally {
            sc.close();
        }
    }
}
```

Chạy ví dụ trong môi trường có Spark Java API và dependency tương ứng:

```bash
spark-submit --class RddDependencyDemo --master local[*] application.jar
```

Kết quả collect là một danh sách nhỏ gồm tổng theo key; thứ tự phần tử không được bảo đảm nếu không sort rõ ràng.

### 5.1. Đọc graph của ví dụ

- parallelize tạo source RDD với bốn partition.
- map và filter là narrow transformations.
- mapToPair vẫn xử lý từng partition tương ứng.
- reduceByKey cần gom các giá trị cùng key; thông thường nó tạo shuffle dependency.
- collect là action, kích hoạt job và đưa kết quả về driver.

### 5.2. Vì sao collect phải dùng thận trọng?

collect() đưa toàn bộ kết quả về driver. Với dữ liệu lớn, driver có thể hết heap hoặc gây network transfer lớn. Trong pipeline production, thường ghi ra distributed storage hoặc dùng action/aggregation phù hợp thay vì collect toàn bộ.

## 6. DataFrame và Spark SQL: logical plan đến physical plan

DataFrame là Dataset<Row> trong Java. Thay vì mô tả từng RDD operation, người dùng khai báo phép toán trên schema và column. Spark có thể phân tích biểu thức và tối ưu kế hoạch.

Quy trình khái quát:

1. Parse query hoặc xây dựng DataFrame expression.
2. Phân tích và resolve table, column, type.
3. Tạo analyzed logical plan.
4. Catalyst áp dụng các rule tối ưu để tạo optimized logical plan.
5. Planner chọn physical plan.
6. Runtime thực thi physical operators trên dữ liệu partitioned.

```mermaid
flowchart TD
    CODE["DataFrame / SQL code"] --> PARSE["Parsed logical plan"]
    PARSE --> ANALYZE["Analysis and resolution"]
    ANALYZE --> OPT["Catalyst optimization"]
    OPT --> PHYS["Physical plan selection"]
    PHYS --> AQE["Adaptive optimization at runtime"]
    AQE --> EXEC["Stages and tasks on executors"]
```

### 6.1. Logical plan

Logical plan mô tả ý nghĩa truy vấn: đọc nguồn nào, lọc điều kiện nào, chọn cột nào, group/join ra sao. Nó không nhất thiết chỉ định thuật toán vật lý cụ thể.

### 6.2. Catalyst optimization

Catalyst có thể áp dụng các tối ưu như:

- Predicate pushdown: đẩy filter gần nguồn dữ liệu khi connector hỗ trợ.
- Projection pruning: chỉ đọc các cột cần thiết.
- Constant folding: tính trước biểu thức hằng.
- Simplify expression: rút gọn biểu thức tương đương.
- Reorder hoặc chọn chiến lược join khi có đủ thông tin và điều kiện phù hợp.

Khả năng tối ưu phụ thuộc data source, schema, statistics, expression và phiên bản Spark.

### 6.3. Physical plan

Physical plan chọn operator thực thi, ví dụ:

- File scan hoặc data source scan.
- Filter, Project.
- HashAggregate hoặc SortAggregate.
- BroadcastHashJoin hoặc SortMergeJoin.
- Exchange để phân phối lại partition.
- Sort để sắp xếp dữ liệu.

Physical plan cho biết Spark dự định thực thi bằng operator nào. Một số quyết định có thể thay đổi khi runtime thu thập thêm statistics.

### 6.4. explain()

Có thể quan sát kế hoạch bằng:

```java
Dataset<Row> result = orders
    .filter(col("status").equalTo("PAID"))
    .groupBy("region")
    .agg(sum("amount").alias("total_amount"));

result.explain(true);
```

explain(true) in extended plan, gồm các giai đoạn logical và physical theo phiên bản Spark. Khi phân tích, hãy tìm:

- Filter có được pushdown không?
- Có đọc thừa cột không?
- Có Exchange/shuffle không?
- Join strategy nào được chọn?
- Có sort hoặc aggregate đắt tiền không?
- Có dấu hiệu partition skew không?

Không nên coi explain output là cam kết tuyệt đối về số task thực tế; AQE và runtime conditions có thể điều chỉnh kế hoạch.

## 7. Adaptive Query Execution

Adaptive Query Execution (AQE) cho phép Spark điều chỉnh một số quyết định physical plan khi đã có runtime statistics, thường sau khi một phần shuffle stage hoàn tất.

Các khả năng phổ biến gồm:

- Coalesce shuffle partitions để tránh quá nhiều partition nhỏ.
- Xử lý skewed join partition bằng cách chia partition lệch.
- Thay đổi một số join strategy khi runtime statistics cho thấy lựa chọn khác phù hợp hơn.

### 7.1. Vì sao cần AQE?

Kế hoạch ban đầu dựa trên thông tin có sẵn trước khi đọc hết dữ liệu. Statistics có thể thiếu hoặc không phản ánh đúng phân bố thực tế. Khi Spark quan sát shuffle size và partition size, nó có thể điều chỉnh để giảm task nhỏ hoặc xử lý skew.

### 7.2. AQE không phải phép màu

AQE không loại bỏ chi phí shuffle đã xảy ra, không tự sửa mọi data skew và không đảm bảo kế hoạch luôn nhanh hơn. Hiệu quả phụ thuộc workload, statistics, cấu hình và phiên bản Spark.

### 7.3. Xác minh runtime plan

Khi AQE được bật, physical plan có thể hiển thị adaptive plan và trạng thái ban đầu/final. Hãy đối chiếu explain output, Spark UI và event logs sau khi job chạy để hiểu kế hoạch cuối cùng.

## 8. Shuffle, partitioning và data skew

Shuffle xảy ra khi dữ liệu cần được phân phối lại giữa partition. Đây thường là một trong những chi phí lớn nhất của Spark job.

### 8.1. Partitioning

Partitioning quyết định record được đặt vào partition nào. Với dữ liệu key-value, hash partitioning có thể đưa cùng key đến cùng partition cho aggregation/join.

Chọn số partition quá ít có thể tạo task lớn và thiếu parallelism. Quá nhiều partition tạo nhiều task nhỏ, scheduling overhead và file output nhỏ.

### 8.2. repartition và coalesce

- repartition thường tạo shuffle để phân phối lại dữ liệu và có thể tăng hoặc giảm số partition.
- coalesce thường giảm số partition bằng cách kết hợp partition mà không cần full shuffle nếu không yêu cầu shuffle.

Không dùng coalesce để tăng partition. Khi cần tăng hoặc cân bằng lại dữ liệu, hãy chọn repartition hoặc một chiến lược partitioning phù hợp.

### 8.3. Data skew

Data skew xảy ra khi một số key/partition có lượng dữ liệu lớn hơn nhiều phần còn lại. Ví dụ một key "unknown" xuất hiện ở 40% record. Task xử lý partition nóng trở thành straggler trong khi các task khác đã xong.

Giải pháp có thể gồm:

- Xử lý hoặc lọc key đặc biệt riêng.
- Salting key cho aggregation có thể kết hợp.
- Pre-aggregate trước shuffle.
- Broadcast bảng nhỏ khi phù hợp.
- Dùng AQE skew join optimization.
- Thay đổi partition key hoặc phân phối dữ liệu.

Salting không áp dụng máy móc cho mọi join/aggregation; cần bước merge kết quả sau khi chia key và kiểm chứng semantics.

### 8.4. Broadcast join

Nếu một phía join nhỏ đủ để gửi đến các executor, broadcast join có thể tránh shuffle phía dữ liệu lớn. Nhưng broadcast table phải vừa memory của executor; broadcast quá lớn có thể gây memory pressure hoặc làm executor thất bại.

## 9. Caching, persistence và checkpoint

Spark có thể phải tính lại lineage khi nhiều action dùng chung một kết quả trung gian. persist/cache giúp giữ dữ liệu đã tính để tái sử dụng.

### 9.1. Khi nào cache?

Cache có ích khi:

- Một RDD/DataFrame được dùng nhiều lần.
- Chi phí tính toán lại cao.
- Dữ liệu vừa memory/storage budget.
- Pipeline lặp nhiều vòng như iterative algorithm.

Không cache chỉ vì một DataFrame được tạo ra. Cache một lần dùng có thể tăng memory pressure và làm eviction các dữ liệu hữu ích khác.

### 9.2. Persistence level

RDD persistence level quyết định dữ liệu giữ ở memory, memory-and-disk hoặc disk theo API và phiên bản. DataFrame cache có storage semantics mặc định của Spark SQL. Chọn storage level theo kích thước, khả năng recompute và tài nguyên executor.

### 9.3. Checkpoint

Checkpoint lưu dữ liệu trung gian bền vững và có thể cắt lineage dài. Nó hữu ích khi lineage quá sâu hoặc muốn giảm chi phí phục hồi. Checkpoint cần storage được cấu hình và có chi phí materialize/ghi dữ liệu.

Cache tối ưu tái sử dụng trong quá trình chạy; checkpoint phục vụ độ bền và rút ngắn lineage. Hai cơ chế không thay thế hoàn toàn nhau.

## 10. Đọc Spark UI để hiểu graph thực thi

Spark UI là công cụ quan trọng để so sánh kế hoạch với thực tế. Các trang thường cần xem:

| Khu vực | Câu hỏi |
| --- | --- |
| Jobs | Action nào tạo job và job nào chậm? |
| Stages | Stage nào có shuffle read/write hoặc task skew? |
| Tasks | Có task chậm bất thường, spill hoặc GC cao không? |
| SQL | Physical plan/operator nào đang chạy? |
| Storage | Cache/persist có được materialize và giữ lại không? |
| Executors | Executor nào thiếu memory, bận hoặc mất kết nối? |
| Environment | Cấu hình runtime nào đang có hiệu lực? |

### 10.1. Dấu hiệu shuffle đắt

- Shuffle read/write lớn.
- Fetch wait tăng.
- Disk spill cao.
- Stage sau shuffle có nhiều task rất chậm.
- Network throughput bão hòa.

### 10.2. Dấu hiệu skew

Nếu phần lớn task hoàn tất nhanh nhưng một vài task kéo dài lâu hơn nhiều, xem input size, shuffle read, spill và key distribution. Median có thể bình thường trong khi p99 task duration rất cao.

### 10.3. Dấu hiệu partition quá nhỏ

Nhiều task rất ngắn, scheduler overhead lớn và output có nhiều file nhỏ có thể cho thấy partition quá nhỏ. Điều chỉnh partition count cần dựa trên kích thước dữ liệu và tài nguyên cluster.

## 11. Java DataFrame API: quan sát logical và physical plan

Ví dụ sau đọc dữ liệu order, lọc giao dịch đã thanh toán, nhóm theo region và tính tổng amount:

```java
import static org.apache.spark.sql.functions.col;
import static org.apache.spark.sql.functions.sum;

import org.apache.spark.sql.Dataset;
import org.apache.spark.sql.Row;
import org.apache.spark.sql.SparkSession;

public class DataFramePlanDemo {
    public static void main(String[] args) {
        SparkSession spark = SparkSession.builder()
            .appName("DataFramePlanDemo")
            .master("local[*]")
            .getOrCreate();

        try {
            Dataset<Row> orders = spark.read()
                .parquet("data/orders");

            Dataset<Row> regionalTotals = orders
                .filter(col("status").equalTo("PAID"))
                .groupBy("region")
                .agg(sum("amount").alias("total_amount"));

            // Inspect parsed/analyzed/optimized logical and physical plans.
            regionalTotals.explain(true);

            // The write is an action and triggers execution.
            regionalTotals.write()
                .mode("overwrite")
                .parquet("output/regional-totals");
        } finally {
            spark.stop();
        }
    }
}
```

Chạy trong môi trường đã đóng gói Spark dependencies:

```bash
spark-submit --class DataFramePlanDemo --master local[*] application.jar
```

### 11.1. Đọc kế hoạch

Filter theo status có thể được đẩy gần file scan nếu data source hỗ trợ predicate pushdown. Projection pruning có thể tránh đọc cột không cần thiết. GroupBy/aggregation thường cần phân phối lại dữ liệu theo region, vì vậy physical plan có thể chứa Exchange.

Kế hoạch cụ thể phụ thuộc file format, schema, statistics, cấu hình và phiên bản Spark. Luôn kiểm tra plan thực tế.

### 11.2. explain không chạy thay action

explain hiển thị kế hoạch để kiểm tra. Action như write, count hoặc collect mới thực thi job. Khi cần hiểu runtime behavior, đối chiếu explain trước khi chạy với Spark UI sau khi chạy.

## 12. Các nguyên tắc tối ưu kế hoạch

1. Giảm dữ liệu sớm bằng filter có thể pushdown.
2. Chỉ chọn cột cần thiết để giảm I/O và shuffle payload.
3. Giảm dữ liệu trước shuffle bằng pre-aggregation nếu semantics cho phép.
4. Chọn partition count phù hợp với data size và cluster slots.
5. Kiểm tra skew trước khi tăng executor count.
6. Dùng broadcast join khi bảng nhỏ và memory đủ.
7. Cache kết quả được tái sử dụng nhiều lần, không cache mọi stage.
8. Kiểm tra spill và executor memory khi aggregation/sort lớn.
9. Dùng AQE khi phù hợp và xác minh final plan.
10. Tránh collect dữ liệu lớn về driver.
11. Tránh UDF nếu biểu thức SQL/DataFrame built-in có thể biểu diễn logic, vì UDF có thể hạn chế optimizer.
12. Đo throughput, task duration, shuffle, GC và p95/p99 thay vì chỉ dựa vào wall-clock một lần.

## 13. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi mỗi transformation là một stage | Ước lượng sai số stage | Xem dependency và shuffle boundary |
| Coi mỗi partition là một executor | Hiểu sai mức parallelism | Task chạy trên executor slot; một executor có thể chạy nhiều task |
| Nghĩ transformation chạy ngay | Không hiểu lazy evaluation | Xác định action kích hoạt job |
| Gọi collect với dữ liệu lớn | Driver hết memory | Ghi distributed output hoặc aggregate |
| Bỏ qua shuffle | Network/disk cost tăng bất ngờ | Xem wide dependency và Exchange |
| Tăng partition vô hạn | Task nhỏ, scheduler overhead, file nhỏ | Đo partition size và task duration |
| Giảm partition quá mạnh | Task lớn, thiếu parallelism | Chọn partition count theo workload |
| Không xử lý data skew | Một vài task kéo dài | Salting, pre-aggregation, AQE hoặc partition strategy |
| Cache mọi DataFrame | Memory pressure và eviction | Cache khi có reuse và kiểm tra storage |
| Nhầm cache với checkpoint | Lineage dài hoặc durability không đúng mong đợi | Chọn cơ chế theo mục tiêu |
| Tin plan ban đầu là plan cuối | Bỏ qua AQE/runtime changes | Xem final adaptive plan và Spark UI |
| Side effect trong task không idempotent | Retry/speculation tạo duplicate | Idempotent sink, transaction hoặc commit protocol |
| Dùng UDF cho mọi phép tính | Giảm cơ hội tối ưu | Ưu tiên built-in expression khi có thể |

## 14. Quy trình phân tích một Spark job

1. **Xác định action:** tìm action nào khởi tạo job và output cần tạo.
2. **Đọc lineage hoặc logical plan:** xác định nguồn, transformation, join và aggregate.
3. **Tìm dependency:** phân biệt narrow và wide; đánh dấu shuffle.
4. **Đọc stage graph:** xác định stage nào chờ shuffle stage trước.
5. **Kiểm tra partition:** số partition, kích thước và phân bố key.
6. **Đọc physical plan:** tìm Exchange, join strategy, scan, sort và aggregate.
7. **Kiểm tra AQE:** xem adaptive plan và runtime changes.
8. **Mở Spark UI:** so sánh task duration, shuffle, spill, GC và executor utilization.
9. **Tìm skew/straggler:** xem p50/p95/p99 và task input size.
10. **Đề xuất thay đổi nhỏ:** pushdown, projection, partitioning, broadcast hoặc pre-aggregate.
11. **Benchmark lại:** giữ input và semantics giống nhau.
12. **Kiểm tra correctness:** so sánh output, duplicate/lost records và side effect khi retry.

## 15. Bài tập thực hành

### Bài 1: narrow hay wide?

Phân loại các transformation sau theo trường hợp thông thường:

1. map.
2. filter.
3. mapPartitions.
4. reduceByKey.
5. groupByKey.
6. repartition.

### Bài 2: stage boundary

Một RDD graph gồm source -> map -> filter -> mapToPair -> reduceByKey -> map -> save.

1. Transformation nào thường tạo shuffle?
2. Vì sao map/filter trước reduceByKey có thể nằm cùng stage?
3. Action nào khởi tạo job?

### Bài 3: job, stage, task

Một action xử lý RDD có 80 partition đầu vào và một shuffle sang 20 partition đầu ra.

1. Stage trước shuffle có thể có bao nhiêu task?
2. Stage sau shuffle có thể có bao nhiêu task?
3. Vì sao không nhất thiết 100 task chạy đồng thời?

### Bài 4: collect

Một DataFrame có 200 triệu row và code gọi collect().

1. Dữ liệu được đưa về đâu?
2. Rủi ro chính là gì?
3. Đề xuất cách ghi kết quả phù hợp hơn.

### Bài 5: DataFrame plan

Một query đọc 30 cột, lọc theo status nhưng chỉ chọn region và amount rồi groupBy region.

1. Predicate pushdown có thể giúp gì?
2. Projection pruning giúp gì?
3. Vì sao aggregation có thể tạo Exchange?

### Bài 6: data skew

Một key chiếm 45% record trong reduceByKey; một task chậm hơn phần còn lại rất nhiều.

1. Đây là dấu hiệu gì?
2. Nêu ba hướng xử lý.
3. Vì sao chỉ tăng executor count có thể không giải quyết triệt để?

### Bài 7: cache và checkpoint

Một DataFrame được dùng trong bốn action; lineage cũng dài và chi phí recompute lớn.

1. Cache/persist có thể giúp gì?
2. Checkpoint có mục tiêu gì khác?
3. Cần cân nhắc tài nguyên nào?

### Bài 8: AQE

Plan ban đầu có nhiều shuffle partition rất nhỏ và join partition bị skew.

1. AQE có thể điều chỉnh những gì?
2. Vì sao phải xem final plan?
3. AQE có loại bỏ mọi chi phí shuffle không?

### Đáp án tham khảo

- **Bài 1:** map, filter và mapPartitions thường là narrow; reduceByKey, groupByKey và repartition thường là wide vì cần gom/phân phối dữ liệu giữa partition.
- **Bài 2:** reduceByKey thường tạo shuffle. map/filter/mapToPair là narrow nên có thể pipeline trong cùng stage. save là action khởi tạo job.
- **Bài 3:** Stage trước có thể có khoảng 80 task; stage sau khoảng 20 task theo số partition của stage đó. Số task chạy đồng thời phụ thuộc executor slots, CPU và tài nguyên.
- **Bài 4:** collect đưa kết quả về driver. Driver có thể hết heap hoặc network transfer quá lớn. Ghi distributed output, aggregate trước hoặc chỉ collect sample nhỏ.
- **Bài 5:** Predicate pushdown giảm row đọc từ nguồn nếu connector hỗ trợ. Projection pruning giảm số cột đọc. Aggregation theo region cần gom cùng key, thường cần Exchange/shuffle.
- **Bài 6:** Đây là data skew. Có thể salting key rồi merge, pre-aggregate, xử lý hot key riêng, broadcast bảng nhỏ hoặc dùng AQE skew optimization. Tăng executor không làm partition nóng tự chia đều nếu key/partition strategy vẫn giữ nguyên.
- **Bài 7:** Cache/persist tránh tính lại kết quả dùng nhiều lần. Checkpoint lưu snapshot bền vững và cắt lineage. Cần xem executor memory/disk, storage path, cache eviction và chi phí ghi/đọc.
- **Bài 8:** AQE có thể coalesce shuffle partitions, xử lý skew partition và thay đổi join strategy theo runtime statistics. Final plan cho biết điều chỉnh thực tế. AQE không xóa chi phí shuffle đã xảy ra và không bảo đảm mọi job nhanh hơn.

## Tổng kết

Apache Spark biểu diễn xử lý phân tán qua dependency graph. Với RDD, lineage liên kết các RDD; narrow dependency thường được pipeline trong cùng stage, còn wide dependency thường cần shuffle và tạo stage boundary. Action khởi tạo job; DAG Scheduler chia stage; TaskScheduler phân phối task xử lý partition đến executor. Với DataFrame/SQL, Catalyst phân tích và tối ưu logical plan rồi chọn physical plan; AQE có thể điều chỉnh một số quyết định khi có runtime statistics. Hiệu năng phụ thuộc partitioning, shuffle, skew, join strategy, cache và tài nguyên executor. Muốn hiểu một job, hãy đọc lineage/plan, xác định Exchange và stage, sau đó đối chiếu Spark UI để tìm task chậm, spill, shuffle và memory pressure. Đừng suy ra số task hay parallelism từ số dòng code; hãy dựa vào partition, scheduler và tài nguyên thực tế.
