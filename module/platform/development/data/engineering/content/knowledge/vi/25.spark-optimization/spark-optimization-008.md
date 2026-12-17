# Tối ưu shuffle, spill, bộ nhớ executor và garbage collection

Một tác vụ Spark chậm, spill nhiều hoặc mất executor không có cùng một nguyên nhân. Shuffle có thể lớn vì dữ liệu được đưa qua join quá rộng; spill có thể là cơ chế hợp lệ để hoàn tất sort; executor có thể bị container dừng vì bộ nhớ Python dù JVM heap chưa đầy. Tăng heap trước khi phân biệt các trường hợp này dễ chuyển điểm nghẽn sang nơi khác.

Cách tối ưu có thể kiểm chứng là: **giảm công việc thừa, nhận diện partition hoặc operator gây áp lực, xác định đúng miền bộ nhớ, rồi thử một thay đổi có mục tiêu**. Đích cuối cùng là job hoàn tất đúng dữ liệu, trong thời gian và chi phí phù hợp, thay vì chỉ làm một metric về 0.

Bài dùng **Spark/PySpark 3.5.6** làm mốc API và cấu hình. Phần GC nhắc đến JVM/JDK; phải đối chiếu với JDK thực tế của runtime. Mọi mã và kết quả kỳ vọng bên dưới là **ví dụ giảng dạy chưa được thực thi**. Các bảng số liệu hiệu năng đều được ghi là giả định, không phải benchmark đã chạy.

## 1. Mục tiêu và bối cảnh Data Engineering

Sau bài này, người học có thể:

- Xác định operator tạo shuffle và phân biệt shuffle với spill.
- Đọc các metric task, stage và executor đúng ý nghĩa và đơn vị.
- Giải thích quan hệ giữa kích thước partition, số task đồng thời và bộ nhớ làm việc.
- Phân biệt JVM heap, bộ nhớ Spark quản lý, off-heap, Python và giới hạn container.
- Thiết kế phép thử về truy vấn, partition, executor hoặc GC có expected và điều kiện đối chiếu.
- Giữ đúng hợp đồng join, aggregate, snapshot và công bố khi tối ưu pipeline.

Trong kho dữ liệu hoặc lakehouse, job thường đọc snapshot, lọc, join rồi tổng hợp hoặc sắp xếp để ghi mart. Các bước này tạo tải mạng, đĩa và bộ nhớ khác nhau. Việc điều phối retry hoặc tăng tài nguyên chỉ hữu ích khi biết job cần thêm tài nguyên ở đâu và dữ liệu đầu ra vẫn đúng.

Người học cần biết DataFrame, join, groupBy, lazy execution và cách một action kích hoạt xử lý. Bài tập trung vào batch Spark SQL; công việc streaming có state cần thêm phân tích state store, checkpoint và watermark riêng.

## 2. Nhìn vòng đời dữ liệu trước khi nhìn cấu hình

### 2.1. Shuffle là sự phân phối lại dữ liệu giữa các task

Những thao tác có thể cần shuffle gồm join theo khóa, groupBy, distinct, sắp xếp toàn cục hoặc repartition. Có tạo shuffle thật hay không còn tùy phân bố đầu vào, chiến lược join và kế hoạch đã tối ưu.

~~~mermaid
flowchart LR
    A[Đọc và lọc nguồn] --> B[Biểu diễn hàng cần xử lý]
    B --> C[Map side và ghi shuffle]
    C --> D[Đọc các partition shuffle]
    D --> E[Join, sort hoặc aggregate]
    E --> F[Ghi đầu ra]
    E --> G[Spill tạm khi cần]
    G --> E
~~~

Shuffle bao gồm chi phí phân vùng, serialization, ghi file, truyền/đọc block và xử lý ở phía nhận. “Shuffle write lớn” không có nghĩa toàn bộ số byte ấy đều đã đi qua mạng: có phần được đọc cục bộ. “Remote read lớn” cũng chưa chứng minh mạng là điểm nghẽn nếu thời gian chờ rất thấp và CPU mới là giới hạn.

### 2.2. Spill là đưa dữ liệu trung gian khỏi bộ nhớ theo cơ chế hỗ trợ

Sort hoặc một số cấu trúc xử lý có thể ghi dữ liệu tạm ra đĩa khi không giữ được toàn bộ phần đang làm trong bộ nhớ. Sau đó Spark đọc/merge để tiếp tục.

Spill không tự đồng nghĩa lỗi hoặc thiếu tổng RAM của toàn cluster. Nó có thể xuất hiện vì:

- Một partition lớn hơn khả năng làm việc của task.
- Nhiều task cùng tranh chấp vùng bộ nhớ executor.
- Cache chiếm vùng có thể dùng cho xử lý.
- Operator hoặc cấu trúc dữ liệu có nhu cầu lớn hơn dự kiến.

Không phải mọi cấu trúc đều spill an toàn. Một danh sách tự tạo trong UDF, một hàng khổng lồ hoặc một đối tượng Python lớn có thể gây lỗi trước khi cơ chế spill của Spark giúp được.

Mục tiêu là giảm spill tốn kém khi hợp lý, đồng thời giữ khả năng hoàn tất. “Không spill” mà executor OOM là kết quả tệ hơn.

### 2.3. GC là công việc của JVM, không phải tên khác của spill

Garbage collection thu hồi các đối tượng JVM không còn cần. Áp lực cấp phát và tập đối tượng còn sống ảnh hưởng đến tần suất, thời gian và kiểu hoạt động GC.

Một pipeline có thể:

- Spill nhiều nhưng GC thấp.
- GC nhiều do tạo đối tượng tạm, dù shuffle không lớn.
- JVM heap ổn nhưng Python/native memory tăng mạnh.
- Chậm vì đọc đĩa hoặc mạng, trong khi bộ nhớ chưa phải giới hạn.

Hãy xây giả thuyết từ cả timeline, kế hoạch và metric; không dùng một triệu chứng để đặt tên cho mọi vấn đề.

## 3. Thu thập bằng chứng đúng cấp

### 3.1. Bắt đầu từ execution và stage gây chậm

Ghi lại application ID, SQL execution/query ID, stage ID và attempt. Xem:

1. Action cần hoàn tất là gì: count, collect hay ghi bảng?
2. Phần nào trên đường chạy quan trọng kéo dài?
3. Có mọi task đều nặng, hay chỉ một số task đuôi?
4. Có retry hoặc executor bị mất làm tính lại không?
5. Kế hoạch cuối có đổi do AQE không?

Chỉ so stage có vai trò tương ứng. Nếu kế hoạch thay đổi chiến lược join hoặc thêm/bớt exchange, số stage và số task không còn ánh xạ một–một bằng tên thứ tự.

### 3.2. Ý nghĩa các metric cốt lõi

| Metric/quan sát | Câu hỏi giúp trả lời | Giới hạn cần nhớ |
|---|---|---|
| Shuffle write | Operator tạo bao nhiêu dữ liệu shuffle? | Không bằng toàn bộ lưu lượng mạng |
| Shuffle read local/remote | Task đọc block từ đâu, dung lượng bao nhiêu? | Tổng byte nhỏ vẫn có thể chờ nhiều block nhỏ |
| Fetch wait | Task có thời gian chờ lấy shuffle không? | Cần xem cùng timeline và nguyên nhân nguồn |
| Memory bytes spilled | Lượng dữ liệu biểu diễn trong bộ nhớ đã được đưa qua spill | Không phải lượng RAM đang dùng |
| Disk bytes spilled | Byte được ghi ra đĩa bởi spill theo metric | Không bằng memory spill và không phải toàn disk usage |
| Peak execution memory | Đỉnh bộ nhớ của các cấu trúc thực thi mà metric theo dõi | Không phải tổng RSS hay tổng heap của executor |
| JVM GC time | Tín hiệu hoạt động GC của JVM trong phạm vi đo | Không phải số đo CPU riêng của từng task |
| Task duration | Công việc nào tạo đuôi dài? | Cần phân bố, không chỉ trung bình |
| Container/OS RSS | Mức bộ nhớ resident của tiến trình/nhóm tiến trình | Khác heap used và giới hạn Spark quản lý |
| Disk utilization/latency/free space | Spill và shuffle có bị giới hạn đĩa không? | Cần metric hệ thống hoặc nền tảng |

Spark UI mô tả metric task và stage, gồm shuffle, spill, GC và peak execution memory. Xem [Web UI của Spark 3.5.6](https://spark.apache.org/docs/3.5.6/web-ui.html). Khi xuất báo cáo, giữ nguyên tên, đơn vị và cấp đo của metric.

Không lấy Memory bytes spilled + Disk bytes spilled để tính “tổng dữ liệu spill”: hai số mô tả các biểu diễn khác nhau của cùng quá trình. Memory spill có thể lớn hơn disk spill vì biểu diễn và nén; tỷ lệ giữa chúng không phải một hệ số cố định cho mọi job.

TaskMetrics cũng cung cấp các trường có phạm vi riêng; xem [mã TaskMetrics 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/core/src/main/scala/org/apache/spark/executor/TaskMetrics.scala). Một counter tích lũy không được diễn giải như ảnh chụp bộ nhớ tại một thời điểm.

### 3.3. Cẩn thận khi cộng GC của các task đồng thời

GC là hoạt động chung trong executor JVM. Các task chạy chồng thời gian có thể cùng ghi nhận ảnh hưởng của một khoảng GC. Vì vậy, cộng thời gian GC task rồi chia wall-clock query không cho một tỷ lệ duy nhất về thời gian ứng dụng bị dừng.

Để chẩn đoán sâu, kết hợp log GC theo executor, timeline, heap trước/sau GC và các metric cùng khoảng thời gian. Không gọi tổng task runtime là CPU time; nó bao gồm nhiều phần việc và chờ đợi khác nhau.

### 3.4. Giữ lịch sử đủ để điều tra

Nếu cần xem lại sau khi ứng dụng kết thúc, cấu hình event log trước khi chạy và dùng hệ thống lịch sử được môi trường hỗ trợ. Xem [Monitoring and Instrumentation 3.5.6](https://spark.apache.org/docs/3.5.6/monitoring.html). Log executor và log nền tảng vẫn cần để phân tích OOM, container kill hoặc đĩa đầy.

Không ghi đầy dữ liệu nhạy cảm vào log để tiện debug. Snapshot/version, schema, tổng kiểm soát và mã lỗi thường hữu ích hơn việc in mọi hàng.

## 4. Giảm shuffle bằng cách giảm dữ liệu cần phân phối

### 4.1. Lọc và chọn đúng cột

Đưa điều kiện nghiệp vụ và tập cột cần dùng vào biểu thức Spark SQL rõ ràng. Catalyst có thể tự đẩy filter/projection qua những bước an toàn, nên thay vị trí dòng select chưa chắc tạo kế hoạch mới.

Kiểm tra nút Exchange và các cột đi vào operator:

- Có payload lớn bị kéo qua join vì UDF nhận toàn bộ hàng?
- Có cột chỉ dùng cho chẩn đoán nhưng vẫn đi đến bước sort?
- Có thể lọc snapshot/partition trước khi join mà vẫn giữ đúng dữ liệu đến muộn?
- Có phải SELECT * ở đầu ra mới là yêu cầu đang làm hàng rộng?

Không xóa khóa join, cột điều kiện hoặc cột cần tính kết quả chỉ để giảm kích thước.

### 4.2. Giảm các exchange không cần thiết

Một số mẫu đáng xem lại:

- repartition rồi ngay sau đó groupBy theo một khóa khác.
- distinct toàn hàng để che lỗi join nhân bản.
- orderBy toàn bộ dữ liệu chỉ để file đầu ra “trông có thứ tự”.
- coalesce(1) trên dữ liệu lớn.
- Ghi/đọc một lớp trung gian mà không có nhu cầu tái sử dụng hay hợp đồng vận hành.

Không phải mọi exchange đều có thể bỏ. Phân phối theo khóa hoặc thứ tự có thể là điều kiện của operator. Dùng explain và logic nghiệp vụ để phân biệt chi phí cần thiết với chi phí phát sinh do tổ chức mã.

### 4.3. Chọn join phù hợp với dữ liệu thật

Broadcast một phía nhỏ có thể tránh shuffle theo khóa của phía lớn trong những loại join phù hợp. Tuy nhiên, broadcast tạo dữ liệu và cấu trúc build cần bộ nhớ ở các executor; kích thước file nén không bằng kích thước hash table.

Bảng dimension trùng khóa có thể làm nổ số hàng đầu ra. Đó là vấn đề cardinality và hợp đồng dữ liệu; tăng executor hoặc đổi join không tự sửa.

AQE có thể gộp partition nhỏ, đổi join hoặc hỗ trợ tách skew trong các điều kiện của nó. Xem [Performance Tuning và AQE 3.5.6](https://spark.apache.org/docs/3.5.6/sql-performance-tuning.html#adaptive-query-execution). Nó là một phần của bằng chứng kế hoạch, không thay thế việc kiểm tra tính đúng.

### 4.4. Tổng hợp sớm chỉ khi bảo toàn nghĩa

Nếu dimension duy nhất và chỉ cần tổng theo thuộc tính dimension, đôi khi có thể tổng hợp fact theo khóa dimension trước, rồi join tập nhỏ hơn.

Nhưng bước này có thể thêm một shuffle, không giảm đủ dữ liệu hoặc đổi semantics nếu bỏ các cột cần thiết. SUM và COUNT có thể tổng hợp nhiều cấp bằng cách cộng kết quả bộ phận; AVG cần giữ cả tổng và số phần tử thích hợp. Không lấy trung bình của các trung bình khi nhóm có kích thước khác nhau.

Các phép như distinct count, percentile hoặc logic theo thứ tự có điều kiện khác. Cần chứng minh phép viết lại trước khi đo hiệu năng.

## 5. Kích thước partition và mức đồng thời quyết định working set

### 5.1. Trung bình chỉ là phép tính khởi đầu

Một ví dụ **giả định** có 96 GiB dữ liệu shuffle:

~~~text
96 GiB = 98.304 MiB

192 partition  -> trung bình 512 MiB/partition
768 partition  -> trung bình 128 MiB/partition
~~~

Đây là phép chia dung lượng, không phải cách tính nhu cầu heap. Shuffle thường là biểu diễn đã serialize/nén; hash map, sort buffer và dữ liệu giải mã có working set khác.

Trung bình cũng che skew. Nếu một partition 6 GiB và hàng trăm partition nhỏ, tăng số partition không chắc chia được một khóa nóng: các hàng cùng khóa vẫn đi đến cùng bucket hash ở một shuffle theo khóa.

### 5.2. Tăng partition khi nào?

Có cơ sở thử tăng số partition khi nhiều task đều xử lý phần dữ liệu quá lớn, spill/working set cao và cluster còn khả năng song song phù hợp.

Phải kiểm tra đánh đổi:

- Thêm task và block có tăng overhead rõ không?
- Mỗi task có thực sự nhỏ hơn?
- Có đang giảm partition bằng một bước coalesce phía sau?
- AQE cuối cùng có gộp lại phần lớn chúng không?
- Có một khóa hoặc một hàng quá lớn mà việc tăng số bucket không giải quyết?

spark.sql.shuffle.partitions liên quan nhiều shuffle SQL; nó không sửa số task của mọi nguồn đọc hoặc mọi RDD. Cấu hình đọc file, phân vùng RDD và đặc tả repartition tường minh có phạm vi khác.

### 5.3. Ít task đồng thời hơn có thể giảm áp lực bộ nhớ

Giả sử executor cho chạy tám task đồng thời, mỗi task có thể cần một cấu trúc xử lý lớn. Working set cộng dồn có thể vượt vùng thực thi dù từng task riêng lẻ xử lý được.

Giảm số task đồng thời bằng hình dạng executor hoặc tài nguyên/task phù hợp có thể làm giảm spill và OOM, nhưng cũng giảm mức song song nếu tổng tài nguyên không đổi. Phải so cả thời gian toàn job và tài nguyên được cấp.

Phép tính H/C, với H là heap và C là số task, chỉ là một gợi ý thô. Spark không chia đều cố định toàn heap cho mỗi task; còn cache, đối tượng dùng chung, vùng ngoài quản lý và nhu cầu thay đổi theo thời gian.

Không tự đặt “mỗi core cần đúng một số GiB” thành quy tắc cho mọi workload. Sort, hash aggregate, Python UDF và scan có nhu cầu rất khác nhau.

### 5.4. Một executor lớn và nhiều executor nhỏ có đánh đổi

| Hình dạng | Khả năng có lợi | Đánh đổi cần đo |
|---|---|---|
| Nhiều core trên một executor | Dùng chung dữ liệu/cache và giảm một số overhead tiến trình | Nhiều task cạnh tranh heap; lỗi một executor ảnh hưởng nhiều task |
| Ít core, nhiều executor | Working set đồng thời mỗi JVM thấp hơn, tách miền lỗi | Nhiều bản broadcast, tiến trình và overhead hơn |
| Heap lớn hơn | Tăng chỗ cho working set/cached data thích hợp | Không giải quyết Python/native tự động; GC và tài nguyên node đổi |
| Tăng overhead | Tăng ngân sách ngoài heap ở môi trường hỗ trợ | Không tăng vùng execution trong JVM heap |

Đừng chỉ giữ tổng GiB mà bỏ qua tổng core, vị trí executor và dung lượng đĩa trên node. Hai hình dạng “cùng bộ nhớ” có thể có mức song song và chi phí vận hành khác.

## 6. Bản đồ bộ nhớ của executor

### 6.1. JVM heap không phải toàn bộ bộ nhớ tiến trình

~~~mermaid
flowchart TD
    A[Giới hạn tài nguyên executor/container] --> B[JVM heap]
    A --> C[Native và overhead JVM]
    A --> D[Python worker và thư viện native]
    A --> E[Vùng off-heap Spark nếu bật]
    B --> F[Execution và storage do Spark quản lý]
    B --> G[Đối tượng khác trong heap]
~~~

Sơ đồ là bản đồ khái niệm. Cách cluster manager yêu cầu và giới hạn tài nguyên phải được kiểm tra riêng; nó không khẳng định các vùng có kích thước cố định hoặc hoàn toàn độc lập trong mọi runtime.

- **Execution memory** phục vụ các cấu trúc thực thi được Spark quản lý.
- **Storage memory** phục vụ lưu trữ dữ liệu cache/persist trong phạm vi đó.
- **Heap ngoài vùng quản lý** còn chứa các đối tượng, metadata và cấu trúc khác.
- **Native/direct memory** có thể gồm buffer, JVM internals và thư viện.
- **Python memory** nằm ngoài JVM heap dù cùng thuộc tài nguyên executor/container.
- **Spark off-heap** là vùng được cấu hình riêng cho những cơ chế hỗ trợ; không phải mọi đối tượng tự chuyển ra đó.

### 6.2. Unified memory là ranh giới mềm

Trong cơ chế unified on-heap ở Spark 3.5.6, có thể dùng mô hình học:

~~~text
M = (H - 300 MiB) × spark.memory.fraction
R = M × spark.memory.storageFraction
~~~

M là vùng chia sẻ execution/storage; R là ranh giới storage được bảo vệ trong cơ chế thu hồi tương ứng, không phải cache được cấp sẵn chắc chắn. Hai bên có thể dùng vùng còn trống theo quy tắc; execution có thể thu hồi phần cache mượn vượt ranh giới khi thích hợp.

Tham khảo [UnifiedMemoryManager 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/core/src/main/scala/org/apache/spark/memory/UnifiedMemoryManager.scala). Mô hình này không phải công thức cho toàn RSS và không đảm bảo task có chừng ấy byte khả dụng.

Ví dụ **tính toán giả định** với H=8 GiB=8.192 MiB, fraction=0,6 và storageFraction=0,5:

~~~text
M = (8.192 - 300) × 0,6 = 4.735,2 MiB
R = 4.735,2 × 0,5 = 2.367,6 MiB
~~~

Phần còn lại của heap không phải “RAM thừa nên có thể lấy hết cho shuffle”. Nó cần cho những đối tượng khác và biên vận hành. Cũng không được nói execution luôn chỉ có M/2: ranh giới mềm thay đổi theo sử dụng.

Tăng spark.memory.fraction làm vùng quản lý lớn hơn nhưng thu hẹp phần heap còn lại. Tăng storageFraction không phải cách thêm tổng bộ nhớ. Chỉ thử các thay đổi này sau khi chứng minh cạnh tranh giữa cache và execution, và đo lại cả GC/OOM; không dùng chúng như bước đầu mặc định.

### 6.3. Ngân sách container ở YARN/Kubernetes

Các trường cấu hình cần phân biệt:

| Cấu hình | Ý nghĩa cần kiểm tra |
|---|---|
| spark.executor.memory | Ngân sách heap JVM của executor |
| spark.executor.memoryOverhead | Ngân sách ngoài heap theo môi trường hỗ trợ |
| spark.memory.offHeap.enabled / size | Vùng Spark off-heap khi được bật và dùng |
| spark.executor.pyspark.memory | Ngân sách/giới hạn Python theo hỗ trợ nền tảng |

Trong các môi trường YARN/Kubernetes được tài liệu mô tả, yêu cầu bộ nhớ có thể cộng heap, overhead, off-heap và PySpark được cấu hình riêng. Nếu không đặt PySpark riêng, Python cùng chia sẻ không gian ngoài heap liên quan. Xem [Application Properties và bộ nhớ executor 3.5.6](https://spark.apache.org/docs/3.5.6/configuration.html#application-properties).

Ví dụ **tính ngân sách giả định**, với mọi thành phần đã được đặt tường minh và off-heap bật:

~~~text
Heap              8.192 MiB
Overhead          2.048 MiB
Spark off-heap    1.024 MiB
PySpark riêng     2.048 MiB
--------------------------
Tổng             13.312 MiB = 13 GiB
~~~

Đây là phép cộng tài nguyên yêu cầu theo giả định, không phải dự báo RSS của lần chạy. Không cộng thêm ngân sách Python lần nữa nếu nó chưa được tách riêng mà đã phải nằm trong overhead theo cách triển khai.

Khả năng giới hạn Python phụ thuộc nền tảng và Python resource module. Không coi một thiết lập trong bài chạy trên Windows như bằng chứng giới hạn bộ nhớ ở cluster Linux đã hoạt động.

### 6.4. Phân loại lỗi trước khi tăng bộ nhớ

| Quan sát | Hướng điều tra đầu tiên |
|---|---|
| JVM OutOfMemoryError: Java heap space | Heap, operator/cấu trúc gây cấp phát, hàng/partition lớn, cache và concurrency |
| GC overhead hoặc pause lặp kéo dài | Allocation, tập đối tượng còn sống, heap và collector/log JVM |
| Container bị dừng vì vượt memory limit | Log cluster manager, RSS tiến trình, native/Python, ngân sách yêu cầu |
| Python MemoryError/worker bị chết | Working set Python, Arrow/batch, UDF và dữ liệu nhóm |
| Direct buffer/native allocation lỗi | Buffer/native memory và tải đồng thời, không chỉ heap |
| No space left on device | Dung lượng đĩa cục bộ dùng cho shuffle/spill/cache |
| FetchFailed sau khi executor mất | Điều tra sự kiện mất executor gốc trước khi tăng retry |
| Driver OOM khi collect | Khối lượng đưa về driver; tăng executor không sửa nguồn lỗi |

Mã thoát đơn lẻ như 137 không đủ để khẳng định nguyên nhân OOM; cần log/diagnostic của hệ thống đã dừng tiến trình. Một FetchFailed có thể là hậu quả của mất block sau lỗi bộ nhớ hoặc đĩa.

### 6.5. Cấu hình tài nguyên phải có hiệu lực khi khởi chạy

Heap, core và nhiều cấu hình deployment cần được đặt trước khi executor được tạo, qua cơ chế submit của nền tảng. spark.conf.set giữa một session đang chạy không phải cách mở rộng heap của JVM đã tồn tại.

Ví dụ **minh họa chưa chạy**, không phải cấu hình chuẩn:

~~~text
spark-submit --executor-memory 8g --executor-cores 4 --conf spark.executor.memoryOverhead=2g job.py
~~~

Phải tính cả tài nguyên driver, giới hạn node, khả năng xếp executor và chính sách cluster. Xem giá trị thực ở cấu hình ứng dụng và tài nguyên được cấp; không chỉ nhìn dòng lệnh định gửi.

## 7. Spill: giảm nguyên nhân trước khi tăng khả năng chịu đựng

### 7.1. Xác định operator và phân bố

Với spill lớn, truy ngược đúng node: sort, join hay aggregate? Sau đó xem mọi task hay một vài task.

- Mọi task cùng nặng: có thể partition trung bình lớn, hàng rộng hoặc quá nhiều task đồng thời.
- Một vài task rất nặng: kiểm tra skew, khóa null/unknown gom nhiều hàng, hoặc giá trị đặc biệt.
- Đầu ra aggregate nhỏ nhưng trạng thái lớn: xem số khóa, collect_list/collect_set hoặc cấu trúc trung gian.
- Spill tăng sau cache: xem vòng đời cache và phần dữ liệu thật sự được tái sử dụng.

Không dùng distinct để làm nhỏ đầu vào nếu duplicate là dữ liệu hợp lệ. Không bỏ khóa null chỉ vì đó là khóa nóng nếu nghiệp vụ cần giữ chúng.

### 7.2. Tránh trạng thái một nhóm không có giới hạn

Ví dụ groupBy(customer_id).agg(collect_list("payload")) có thể tạo một danh sách cực lớn cho khách nóng. Thêm partition không chia khóa ấy thành các kết quả độc lập mà vẫn giữ một list duy nhất theo yêu cầu.

Cần đặt lại yêu cầu đầu ra nếu phù hợp: tổng hợp số liệu, giữ top-k có quy tắc, lưu chi tiết thành bảng khác hoặc chia xử lý theo một chiều nghiệp vụ rõ ràng. Đây là thay đổi hợp đồng cần được kiểm chứng, không phải chỉnh một con số partition.

Trong Python, grouped operations có thể đưa nhiều dữ liệu của nhóm vào worker; không giả định Arrow batch size luôn chặn được kích thước của mọi kiểu grouped operation.

### 7.3. Cache phải có vòng đời

Cache giúp khi có tái sử dụng đủ để bù chi phí nạp và giữ dữ liệu. Cache toàn nguồn trước lọc có thể giữ nhiều cột/hàng không cần; cache mọi bước có thể làm execution và storage tranh chấp.

Mẫu nguyên tắc:

~~~python
# Giả định reusable là DataFrame thực sự được dùng nhiều lần.
cached = reusable.persist()
try:
    # Các action cần tái sử dụng cached.
    run_actions(cached)
finally:
    cached.unpersist()
~~~

Đây là phác thảo, run_actions phải được định nghĩa trong ứng dụng. persist riêng lẻ chưa thực thi dữ liệu; cần action để materialize. Chỉ unpersist tài nguyên do công việc sở hữu, không dọn cache toàn cục của người khác.

Cách lưu cache của DataFrame SQL khác với một số hướng dẫn về object RDD đã serialize. Không áp trực tiếp tùy chọn storage level của RDD Scala vào mọi DataFrame PySpark rồi kỳ vọng cùng biểu diễn.

### 7.4. Đĩa cục bộ vẫn phải được thiết kế

Shuffle và spill cần dung lượng, throughput và độ trễ đĩa phù hợp. Bộ nhớ lớn hơn không thay thế việc theo dõi dung lượng trống, I/O wait và giới hạn ephemeral storage.

Không xóa tay file shuffle của ứng dụng đang chạy để giải phóng đĩa. Dùng cơ chế quản lý tài nguyên và dọn vòng đời của môi trường. Nếu dùng nhiều đường dẫn scratch, xác nhận chúng thực sự nằm trên thiết bị/dung lượng phù hợp và không bị cluster manager ghi đè cấu hình.

## 8. Garbage collection: đo allocation và tập đối tượng còn sống

### 8.1. Thu log đúng executor và đúng JDK

Trước khi chỉnh collector, ghi nhận:

- Phiên bản JDK và collector thực sự được chọn.
- Heap tối đa/đang dùng và thời điểm các pause hoặc chu kỳ GC.
- Dung lượng còn lại sau GC, tốc độ cấp phát và số lần tăng áp lực.
- Executor/stage nào trùng với pause hoặc lỗi.
- Cache và số task đồng thời ở thời điểm đó.

Log driver không thay cho log executor đang có vấn đề. Cú pháp cờ GC của JDK 8 khác hệ logging của các JDK mới; không chép nguyên một bộ cờ từ ví dụ cũ. Dùng cơ chế Java options lúc khởi chạy do runtime hỗ trợ và tài liệu đúng JDK.

Oracle mô tả các collector có mục tiêu và yêu cầu khác nhau, nên lựa chọn mặc định không phải luôn tối ưu cho mọi ứng dụng. Xem [Introduction to Garbage Collection Tuning, JDK 17](https://docs.oracle.com/en/java/javase/17/gctuning/introduction-garbage-collection-tuning.html). Tài liệu này không đồng nghĩa yêu cầu mọi job Spark phải dùng JDK 17 hoặc một collector cụ thể.

### 8.2. Đọc hình dạng trước/sau GC

Hai tình huống giả định:

| Dấu hiệu | Giả thuyết cần kiểm tra |
|---|---|
| Cấp phát nhanh, GC thường xuyên nhưng heap sau GC giảm nhiều | Nhiều đối tượng ngắn hạn và allocation churn |
| Heap sau GC vẫn cao, pause hoặc chu kỳ lặp mà thu hồi ít | Tập đối tượng còn sống lớn, cache/retained state hoặc rò rỉ cần điều tra |
| RSS tăng nhưng heap used ổn | Python/native/direct/off-heap hoặc phần khác ngoài heap |
| Chỉ một executor bất thường | Phân bố dữ liệu/tài nguyên, task đặc thù hoặc lỗi cục bộ |
| Mọi executor cùng áp lực ở một operator | Working set, concurrency hoặc biểu diễn dữ liệu chung |

Đây là giả thuyết, không phải kết luận tự động. Tên các thế hệ và kiểu pause phụ thuộc collector; không áp một mô hình Young/Old đơn giản như mô tả đầy đủ của mọi collector.

### 8.3. Giảm đối tượng thừa trước khi tinh chỉnh collector

Các hướng thường có giá trị để thử:

- Dùng biểu thức DataFrame/SQL thích hợp thay cho vòng lặp tạo nhiều đối tượng JVM hoặc Python tùy ý.
- Giảm cột và hàng trung gian trước những operator nặng.
- Không chuyển qua lại DataFrame–RDD–đối tượng tùy ý nếu không cần.
- Không tạo map/list chứa toàn bộ một partition trong mã người dùng.
- Dùng cache có chọn lọc và vòng đời rõ.
- Giữ broadcast hoặc closure chỉ chứa dữ liệu cần thiết.
- Giảm working set/task hoặc số task tranh chấp khi bằng chứng cho thấy cần.

Trong RDD JVM với custom object, serializer và cấu trúc đối tượng có thể ảnh hưởng kích thước và allocation. Tuy nhiên, đổi spark.serializer sang Kryo không tự thay thế toàn bộ đường xử lý nội bộ Spark SQL hay cách dữ liệu được xử lý trong Python worker.

Tài liệu [Tuning Spark 3.5.6](https://spark.apache.org/docs/3.5.6/tuning.html) bàn về serialization, object memory và GC. Hãy xác định workload là RDD object, SQL hoặc Python trước khi áp một hướng dẫn cho đúng ranh giới.

### 8.4. Khi nào thử heap hoặc collector?

Chỉ thử tăng heap hoặc đổi collector sau khi đã có dấu hiệu nó giải quyết vấn đề đang đo. Kiểm tra lại:

- Pause, throughput và dung lượng còn sống có cải thiện không?
- Thời gian toàn action có giảm hay chỉ chuyển thời gian từ GC sang I/O?
- Tài nguyên node/container và số executor xếp được có đổi không?
- Heap lớn hơn có làm mất mức song song tổng hoặc tăng khoảng dừng khác?
- Job có ổn trên batch lớn và trường hợp skew không?

Không có một ngưỡng “GC trên X% là luôn lỗi” phù hợp mọi workload. Trước tiên phải biết tỷ lệ được tính bằng đại lượng nào và nó có nằm trên đường chạy quan trọng không.

Off-heap cũng cần ngân sách và giới hạn; nó không chuyển mọi đối tượng Java/Python ra khỏi GC. Tăng overhead không làm heap tự lớn lên. Đổi collector không sửa một join nhân dữ liệu hàng nghìn lần.

## 9. S134: kiểm tra phép giảm dữ liệu trước join

### 9.1. Dữ kiện và hợp đồng

Dữ liệu học tập S134 có tám dòng hàng, mỗi line_id duy nhất. net_amount đã được tính đúng ở lớp trước, kiểu Decimal(12,2), không null. Đơn vị là training_amount_unit.

| line_id | product_id | region | status | net_amount |
|---|---|---|---|---:|
| L01 | P1 | north | COMPLETED | 100.00 |
| L02 | P1 | north | COMPLETED | 60.00 |
| L03 | P2 | north | CANCELLED | 80.00 |
| L04 | P2 | south | COMPLETED | 90.00 |
| L05 | P3 | south | COMPLETED | 40.00 |
| L06 | P1 | south | COMPLETED | 70.00 |
| L07 | P3 | north | OPEN | 30.00 |
| L08 | P2 | north | COMPLETED | 110.00 |

Mỗi dòng còn có payload được tạo bằng "training-payload-" + line_id, không dùng cho kết quả.

Dimension có đúng một hàng cho mỗi product_id:

| product_id | category |
|---|---|
| P1 | essentials |
| P2 | essentials |
| P3 | premium |

Yêu cầu: chỉ lấy COMPLETED, inner join dimension, rồi tổng hợp theo region và category, tạo số dòng hàng và tổng net. Mỗi sản phẩm có đúng một category trong snapshot. Không có product null hoặc không khớp ở ca gốc.

Expected tính độc lập:

| region | category | line_count | net_total |
|---|---|---:|---:|
| north | essentials | 3 | 270.00 |
| south | essentials | 2 | 160.00 |
| south | premium | 1 | 40.00 |

Tổng sáu dòng COMPLETED là 470.00. North essentials = 100+60+110; south essentials = 90+70.

### 9.2. Tạo fixture nhỏ có kiểu rõ

Giả định spark là session do môi trường cung cấp. Không tạo hoặc dừng session trong các hàm biến đổi.

~~~python
from decimal import Decimal

from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, DecimalType,
)

fact_schema = StructType([
    StructField("line_id", StringType(), False),
    StructField("product_id", StringType(), False),
    StructField("region", StringType(), False),
    StructField("status", StringType(), False),
    StructField("net_amount", DecimalType(12, 2), False),
    StructField("payload", StringType(), False),
])
dim_schema = StructType([
    StructField("product_id", StringType(), False),
    StructField("category", StringType(), False),
])

compact_rows = [
    ("L01", "P1", "north", "COMPLETED", "100.00"),
    ("L02", "P1", "north", "COMPLETED", "60.00"),
    ("L03", "P2", "north", "CANCELLED", "80.00"),
    ("L04", "P2", "south", "COMPLETED", "90.00"),
    ("L05", "P3", "south", "COMPLETED", "40.00"),
    ("L06", "P1", "south", "COMPLETED", "70.00"),
    ("L07", "P3", "north", "OPEN", "30.00"),
    ("L08", "P2", "north", "COMPLETED", "110.00"),
]
fact_rows = [
    (
        line_id, product_id, region, status,
        Decimal(amount), "training-payload-" + line_id,
    )
    for line_id, product_id, region, status, amount in compact_rows
]

facts = spark.createDataFrame(fact_rows, fact_schema)
products = spark.createDataFrame([
    ("P1", "essentials"),
    ("P2", "essentials"),
    ("P3", "premium"),
], dim_schema)
~~~

### 9.3. Hai cách tính cùng yêu cầu

Cách trực tiếp:

~~~python
def direct_mart(facts, products):
    return (
        facts.filter(F.col("status") == "COMPLETED")
        .join(products, "product_id", "inner")
        .groupBy("region", "category")
        .agg(
            F.count(F.lit(1)).alias("line_count"),
            F.sum("net_amount").cast("decimal(18,2)").alias("net_total"),
        )
        .select("region", "category", "line_count", "net_total")
    )
~~~

Cách tổng hợp trước theo product_id và region:

~~~python
def preaggregated_mart(facts, products):
    partial = (
        facts.filter(F.col("status") == "COMPLETED")
        .select("product_id", "region", "net_amount")
        .groupBy("product_id", "region")
        .agg(
            F.count(F.lit(1)).alias("partial_count"),
            F.sum("net_amount").cast("decimal(18,2)").alias("partial_net"),
        )
    )

    return (
        partial.join(products, "product_id", "inner")
        .groupBy("region", "category")
        .agg(
            F.sum("partial_count").cast("long").alias("line_count"),
            F.sum("partial_net").cast("decimal(18,2)").alias("net_total"),
        )
        .select("region", "category", "line_count", "net_total")
    )
~~~

Ca này giảm sáu dòng COMPLETED xuống năm nhóm product–region trước join: P1/north có hai dòng, các nhóm khác mỗi nhóm một dòng. Đó là giảm số dòng logic, chưa chứng minh giảm tổng shuffle hoặc tăng tốc.

Cách thứ hai có thể thêm aggregate/exchange. Bản trực tiếp cũng có thể được Catalyst prune payload và có partial aggregation phù hợp. Nếu sản phẩm ít lặp, hoặc dimension được broadcast hiệu quả, tổng hợp sớm có thể không đáng chi phí.

Không gọi cách thứ hai là “bản tối ưu đã đạt” trước khi đo. Nó là một ứng viên viết lại có phép kiểm tra semantics rõ.

### 9.4. Đối chiếu expected và schema

~~~python
from pyspark.sql.types import LongType

expected = [
    ("north", "essentials", 3, Decimal("270.00")),
    ("south", "essentials", 2, Decimal("160.00")),
    ("south", "premium", 1, Decimal("40.00")),
]

for build_query in (direct_mart, preaggregated_mart):
    query = build_query(facts, products)

    assert [
        (field.name, field.dataType)
        for field in query.schema.fields
    ] == [
        ("region", StringType()),
        ("category", StringType()),
        ("line_count", LongType()),
        ("net_total", DecimalType(18, 2)),
    ]

    # Chỉ collect vì đây là fixture ba hàng đầu ra.
    actual = sorted(
        (row.region, row.category, row.line_count, row.net_total)
        for row in query.collect()
    )
    assert actual == expected
~~~

Schema assertion chủ ý kiểm tra tên, thứ tự và kiểu; nullable/metadata chưa là điều kiện của ví dụ. List giữ được số lần xuất hiện của hàng, không xóa trùng như set.

Khi đưa phép viết lại vào dữ liệu lớn, phải bổ sung ca sản phẩm không khớp, dimension trùng, null nếu hợp đồng cho phép và biên tổng Decimal. Cast trung gian sang Decimal(18,2) cũng là một lựa chọn giới hạn biểu diễn; cần kiểm tra tổng thực tế không vượt hợp đồng.

### 9.5. Quan sát kế hoạch, không suy ra từ dòng code

~~~python
direct = direct_mart(facts, products)
candidate = preaggregated_mart(facts, products)

direct.explain(mode="formatted")
candidate.explain(mode="formatted")
~~~

Xem tập cột qua Exchange, partial/final aggregate, loại join và kế hoạch AQE sau action. Không giả định bản trực tiếp mang payload qua mạng chỉ vì dòng select không viết sớm; optimizer có thể đã loại nó.

Fixture tám hàng không tạo benchmark bộ nhớ. Không thêm một chuỗi payload khổng lồ vào local session rồi cố gây OOM để “chứng minh” bài học. Dùng snapshot thử nghiệm có kích thước đại diện và ngân sách tài nguyên được kiểm soát khi đo.

## 10. Quy trình thí nghiệm cho job thực

### 10.1. Chọn một giả thuyết

Ví dụ: “Các task reduce đều lớn và spill nặng; tăng partition ban đầu có thể giảm working set/task.” Hoặc: “Python RSS chạm giới hạn trong grouped UDF; tăng JVM heap không giải quyết miền bộ nhớ này.”

Mỗi giả thuyết cần ba thứ:

- Dấu hiệu ban đầu và metric đang dùng.
- Một thay đổi chính.
- Kết quả mong đợi cùng điều kiện không được làm xấu.

Không cùng lúc tăng heap, giảm core, đổi join và đổi collector rồi gán công cho một yếu tố.

### 10.2. Giữ nền so sánh được

Giữ hoặc ghi nhận snapshot, mã, schema, runtime/JDK, connector, tài nguyên thực cấp, AQE, cache, terminal action, đích ghi và tải đồng thời.

count có thể bỏ tính các cột không cần cho đếm. show chỉ lấy một phần kết quả. Nếu job thật ghi mart, phép đo nên tiêu thụ đúng đầu ra cần ghi theo cùng quy trình, trong namespace thử nghiệm riêng.

Một lần chạy sau nhanh hơn có thể do cache hoặc warm-up. Lặp đủ để nhìn độ dao động và có thứ tự thử được kiểm soát; không lấy một lần đẹp nhất làm kết luận.

### 10.3. Mẫu báo cáo một thử nghiệm

| Trường | Nội dung cần lưu |
|---|---|
| Phạm vi | Snapshot/version, số hàng và dạng workload |
| Thay đổi | Một khác biệt cấu hình hoặc mã có mục tiêu |
| Tính đúng | Schema, khóa, count/tổng kiểm soát hoặc expected |
| Kế hoạch | Exchange, join/aggregate và final AQE plan liên quan |
| Hiệu năng | Thời gian toàn action, stage/task distribution |
| Tài nguyên | Shuffle, spill, GC đúng cấp, memory/RSS, disk, retry |
| Đánh đổi | Mức song song, tài nguyên cấp thêm, chi phí có cơ sở |
| Kết luận | Chấp nhận, giữ để đo thêm hoặc quay về baseline |

Không dùng “spill giảm 80%” như kết luận đủ. Cần biết job có nhanh hơn, ổn hơn, đầu ra đúng và tài nguyên nào tăng.

## 11. Chẩn đoán theo triệu chứng và chọn bước tiếp theo

| Triệu chứng | Điều nên kiểm tra trước | Thử nghiệm có mục tiêu |
|---|---|---|
| Shuffle tăng đột biến sau sửa mã | Join cardinality, khóa trùng, cột qua Exchange | Khôi phục hợp đồng khóa, giảm dữ liệu không cần |
| Nhiều task đều spill lớn | Kích thước partition, concurrency và cache | Thử partition nhỏ hơn hoặc giảm cạnh tranh |
| Một vài task spill/đuôi rất lớn | Skew byte, khóa nóng/null, hàng rất rộng | AQE phù hợp hoặc thuật toán xử lý skew có kiểm chứng |
| GC cao, heap sau GC vẫn cao | Tập đối tượng còn sống, cache, cấu trúc giữ dữ liệu | Giảm retained state, kiểm tra working set |
| GC thường xuyên, thu hồi nhiều | Allocation churn và biểu diễn đối tượng | Giảm đối tượng tạm hoặc đường chuyển đổi |
| Container bị kill, heap chưa đầy | RSS Python/native và giới hạn tài nguyên | Điều chỉnh đúng miền bộ nhớ hoặc kích thước batch |
| Disk spill cao và I/O chậm | Đĩa local, dung lượng trống, mức đồng thời | Giảm nguyên nhân spill và thiết kế scratch phù hợp |
| Fetch wait cao | Remote read, block nhỏ, executor mất, nguồn đĩa/mạng | Phân tích sự kiện gốc và phân bố block |
| Job chậm sau tăng heap | Tổng executor/core được cấp, GC và locality | So lại hình dạng tài nguyên và đường chạy |
| Spill về 0 nhưng OOM | Cấu trúc không spill được, working set ngoài quản lý | Sửa thuật toán/nhóm/hàng lớn thay vì chỉ tăng ngưỡng |

Thay đổi một cấu hình retry để che lỗi bộ nhớ có thể khiến cluster làm lại cùng công việc nặng nhiều lần. Hãy giải thích thất bại đầu tiên trước, rồi mới quyết định retry hợp lý cho lỗi tạm thời.

## 12. Vận hành thay đổi trong pipeline dữ liệu

### 12.1. Giữ hợp đồng kết quả như một điều kiện triển khai

Một tối ưu hợp lệ phải giữ đúng tập dữ liệu cần xử lý và ý nghĩa đầu ra. Với job kho dữ liệu/lakehouse, kiểm tra:

- Snapshot và phạm vi thời gian, gồm chính sách dữ liệu đến muộn.
- Cardinality của join và tính duy nhất của dimension.
- Schema, precision/scale và quy tắc null.
- Số hàng cùng tổng kiểm soát có đơn vị phù hợp.
- Trạng thái commit/công bố và khả năng retry.

Không bỏ bản ghi lỗi hoặc khóa nóng chỉ để tránh OOM rồi ghi nhận job thành công. Nếu nghiệp vụ cần quarantine hoặc giới hạn đầu vào, đó phải là chính sách tường minh có theo dõi số lượng.

### 12.2. Theo dõi thay đổi dữ liệu cùng tài nguyên

Lưu phiên bản artifact, runtime/JDK, cấu hình có hiệu lực, snapshot, query ID và các metric chính. Một batch sau có nhiều sản phẩm hoặc payload rộng hơn có thể dùng bộ nhớ khác dù mã không đổi.

Cảnh báo nên giúp phân biệt:

- Dung lượng tăng hợp lệ.
- Khóa trùng hoặc join nhiều–nhiều ngoài ý muốn.
- Layout/file nguồn thay đổi.
- Regression do mã hoặc dependency.
- Tài nguyên cấp ít hơn hay tải nền khác.

Đánh giá trên nhiều batch đại diện, gồm ngày lớn và phân bố lệch. Một thiết lập vừa đủ cho fixture hoặc ngày trung bình có thể thiếu biên cho ngày cao điểm.

### 12.3. Có phạm vi áp dụng và cách quay về

Thử theo job hoặc nhóm workload, ghi rõ tiêu chí chấp nhận và cấu hình baseline đã kiểm chứng. Giữ kết quả thử nghiệm ở vùng riêng trước khi công bố theo quy trình dự án.

Nếu giảm core/executor nhưng tăng số executor, kiểm tra lại số bản broadcast, ngân sách ngoài heap và cách xếp tài nguyên trên node. Nếu tăng heap, kiểm tra container limit và collector/JDK. Nếu đổi aggregate, kiểm tra expected cùng những ca lỗi/ngữ nghĩa phù hợp.

Tối ưu tài nguyên không thay giao thức commit. Job nhanh hơn nhưng tạo đầu ra một phần khi lỗi vẫn cần được sửa theo hợp đồng công bố và idempotence.

## 13. Bài tập thực hành

Các bài dưới đây độc lập, không cộng dồn các biến thể dữ liệu. Những số liệu metric là **giả định để tập phân tích**.

### Bài 1 — Kích thước partition trung bình

Một stage có 96 GiB shuffle và ban đầu 192 partition. Một phương án thử dùng 768 partition, giữ cùng dữ liệu và cùng quy tắc phân vùng.

1. Tính trung bình MiB/partition của hai phương án.
2. Có thể dùng các số đó làm lượng heap/task chắc chắn không?
3. Nếu một khóa chiếm 40% dữ liệu, có bảo đảm tăng bucket sẽ chia được khóa đó không?

### Bài 2 — Tính vùng bộ nhớ quản lý

Executor heap 8 GiB, mô hình unified on-heap của bài dùng reserve 300 MiB, fraction=0,6 và storageFraction=0,5.

1. Tính M và R theo MiB.
2. Có thể nói execution luôn có đúng M/2 không?
3. Có thể lấy toàn bộ phần còn lại của heap đưa thêm cho shuffle mà không có đánh đổi không?

### Bài 3 — Tính yêu cầu tài nguyên

Giả định YARN/Kubernetes dùng phép cộng ngân sách theo bài, đã đặt tường minh:

~~~text
Heap: 8 GiB
Overhead: 2 GiB
Spark off-heap: 1 GiB, đang bật
PySpark riêng: 2 GiB
~~~

Tính tổng yêu cầu. Giải thích vì sao tăng overhead thêm 1 GiB không tăng M trong công thức on-heap.

### Bài 4 — Hiểu spill

Một báo cáo có Memory bytes spilled=320 GiB và Disk bytes spilled=80 GiB.

Một người viết: “Job dùng thêm 400 GiB RAM và đĩa do spill.” Hãy sửa cách diễn giải. Cần quan sát gì để biết spill có đang làm job chậm?

### Bài 5 — Phân tích thử nghiệm partition

Giả sử đây là số liệu đại diện đã có từ các lần đo có kiểm soát, hai phương án cho cùng kết quả:

| Đại lượng | A | B |
|---|---:|---:|
| Partition ban đầu | 192 | 768 |
| Thời gian toàn action | 240 giây | 180 giây |
| Disk bytes spilled | 60 GiB | 15 GiB |
| Tổng task runtime | 4000 giây | 4800 giây |

Tính mức giảm thời gian, mức giảm disk spill và mức thay đổi tổng task runtime. Có đủ cơ sở nói B rẻ hơn 25% không? Cần xem số partition/task cuối như thế nào nếu AQE đang bật?

### Bài 6 — Dimension trùng trong S134

Giữ facts S134 nhưng thêm bản sao hàng dimension P1/essentials. Vẫn dùng inner join và aggregate như cũ.

1. Tính expected theo region/category.
2. Tổng count và net mới là bao nhiêu?
3. Tăng heap hoặc đổi join có sửa hợp đồng dimension duy nhất không?

### Bài 7 — GC chồng thời gian

Một executor chạy hai task cùng lúc. Trong một khoảng, JVM có một sự kiện GC dài 1 giây, và metric của cả hai task đều ghi nhận 1 giây GC trong khoảng chúng chạy.

Có thể cộng thành 2 giây pause vật lý của JVM không? Nêu bằng chứng bổ sung cần dùng.

### Bài 8 — Python RSS và container kill

Một job dùng Python UDF có heap used chưa chạm trần nhưng container bị dừng vì vượt giới hạn bộ nhớ. Người phát triển định tăng spark.memory.fraction và đổi collector JVM.

Nêu hướng điều tra phù hợp hơn và vì sao hai thay đổi dự kiến chưa đánh trúng bằng chứng.

## 14. Đáp án và hướng tự đối chiếu

### Bài 1

96 GiB = 98.304 MiB. Trung bình là 512 MiB ở A và 128 MiB ở B.

Đây là kích thước shuffle trung bình, không phải working set sau giải mã hoặc hash/sort. Cần xét biểu diễn, cardinality, số task đồng thời và kích thước cực đại.

Các hàng cùng một khóa vẫn được gom theo quy tắc phân vùng của shuffle. Tăng số bucket không bảo đảm chia một khóa nóng. Cần xem AQE skew trong join phù hợp hoặc một phép viết lại có semantics đúng.

### Bài 2

~~~text
M = (8.192 - 300) × 0,6 = 4.735,2 MiB
R = 4.735,2 × 0,5 = 2.367,6 MiB
~~~

Execution/storage chia sẻ vùng theo ranh giới mềm; M/2 không phải quota execution cố định. Phần ngoài M còn phục vụ đối tượng khác và biên vận hành. Tăng fraction có đánh đổi, không tạo thêm heap.

### Bài 3

Tổng là 8+2+1+2 = 13 GiB, tương đương 13.312 MiB theo giả định tài nguyên đã nêu.

Overhead là miền ngân sách khác; tăng nó không thay H trong công thức M. Muốn hiểu toàn executor cần kết hợp cả heap và memory ngoài heap, không quy mọi vùng về một biến.

### Bài 4

Hai metric mô tả dữ liệu được tính theo biểu diễn khác nhau trong quá trình spill; không cộng chúng thành lượng RAM+đĩa sử dụng đồng thời. 320 GiB memory spill không phải đỉnh RAM đã giữ, 80 GiB disk spill cũng không phải toàn dung lượng disk của ứng dụng.

Xem operator/stage gây spill, phân bố theo task, thời gian I/O, đĩa local, shuffle read/write, retry và toàn thời gian action. Nếu spill lớn nhưng job ổn và đáp ứng mục tiêu, có thể không cần triệt tiêu bằng mọi giá.

### Bài 5

- Thời gian giảm (240−180)/240 = 25%.
- Disk spill giảm (60−15)/60 = 75%.
- Tổng task runtime tăng (4800−4000)/4000 = 20%.

B nhanh hơn theo số liệu giả định nhưng không được gọi rẻ hơn 25% từ đó. Tổng task runtime không đồng nhất CPU time hay tiền; cần mô hình tính giá và tài nguyên thực cấp.

Nếu AQE bật, xem số task/đặc tả đọc shuffle cuối của các stage tương ứng. 768 là số ban đầu, không tự bảo đảm có đúng 768 task ở mọi giai đoạn. Kết luận về nguyên nhân giảm phải kết hợp final plan và metrics.

### Bài 6

Ba dòng COMPLETED của P1 được nhân đôi qua dimension. Tổng phần thêm là 230.00 và thêm ba dòng.

| region | category | line_count | net_total |
|---|---|---:|---:|
| north | essentials | 5 | 430.00 |
| south | essentials | 3 | 230.00 |
| south | premium | 1 | 40.00 |

Tổng count=9, net=700.00. North có P1 net 160×2 cộng P2 net110; south essentials có P1 net70×2 cộng P2 net90.

Cả hai cách query của bài, nếu vẫn giữ đúng phép join hiện tại, đều có thể trả kết quả nhân bản này. Việc hai implementation bằng nhau chưa chứng minh hợp đồng dimension đã đúng. Cần kiểm tra tính duy nhất và xử lý dữ liệu theo chính sách trước khi công bố.

Tăng heap hoặc đổi chiến lược join chỉ thay cách thực hiện, không tự xóa trùng khóa.

### Bài 7

Không. Một sự kiện GC 1 giây được quan sát trong hai task chồng thời gian không biến thành hai giây pause vật lý. Dùng log GC/timeline theo executor, khoảng thời gian thực và heap trước/sau để giải thích.

Cộng metric task có thể hữu ích như một tín hiệu quy mô ảnh hưởng nếu hiểu phạm vi, nhưng không thay thế wall-clock pause hoặc tỷ lệ thời gian của toàn query.

### Bài 8

Kiểm tra diagnostic của cluster manager xác nhận memory kill, RSS các tiến trình Python/JVM và native, số worker/task đồng thời, dữ liệu mỗi nhóm/batch, việc chuyển dữ liệu và các đối tượng Python giữ lại.

Sau đó cân nhắc giảm working set Python, thay biểu thức UDF bằng SQL nếu đúng nghĩa, giới hạn xử lý phù hợp hoặc điều chỉnh ngân sách ngoài heap/PySpark theo môi trường hỗ trợ. Cần kiểm tra lại kết quả và mức dùng tài nguyên.

spark.memory.fraction thay vùng quản lý on-heap; collector JVM không thu hồi đối tượng Python. Hai thay đổi đó chưa giải quyết bằng chứng chính đang có và có thể thêm đánh đổi không cần thiết.

## 15. Tự kiểm tra trước khi chốt một tối ưu

- Đã xác định đúng action, query/stage/attempt và phần gây chậm?
- Đã phân biệt shuffle, spill, heap, RSS và GC thay vì gộp thành “thiếu RAM”?
- Đã kiểm tra cardinality, khóa join, null và expected?
- Metric có đúng đơn vị, cấp đo và khoảng thời gian?
- Có xem phân bố task và partition lớn nhất, không chỉ trung bình?
- Kế hoạch AQE cuối và cấu hình thực cấp đã được ghi nhận?
- Chỉ thay một yếu tố chính và giữ terminal action có thể so sánh?
- Đã đo thời gian cùng tài nguyên, độ dao động và các thất bại?
- Cấu hình deployment có hiệu lực trước khi executor khởi tạo?
- Đầu ra commit, retry và phạm vi rollout vẫn đáp ứng hợp đồng pipeline?

Một cấu hình tốt là cấu hình có bằng chứng cho workload cụ thể. Giảm dữ liệu phải phân phối, giảm working set không cần thiết và đo đúng miền tài nguyên thường giúp tìm quyết định rõ ràng hơn việc tăng mọi loại bộ nhớ cùng lúc.
