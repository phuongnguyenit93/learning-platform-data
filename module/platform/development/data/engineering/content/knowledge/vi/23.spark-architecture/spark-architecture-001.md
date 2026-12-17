# Vai trò của driver, executor và cluster manager

## 1. Hiểu thành phần để biết công việc đang chạy ở đâu

Khi một chương trình Spark đọc dữ liệu, tổng hợp rồi ghi vào lakehouse, các dòng code không nhất thiết được xử lý trên máy đang mở notebook. Một phần công việc điều phối nằm ở driver; phần tính toán phân tán chạy trên executor; việc cấp tài nguyên do nền tảng quản lý cụm thực hiện.

Nhầm các vai trò này dẫn đến những quyết định vận hành sai:

- Tăng bộ nhớ executor trong khi driver hết bộ nhớ vì collect dữ liệu.
- Tăng số executor nhưng stage chỉ có vài task.
- Chờ cluster manager sửa lỗi SQL trong ứng dụng.
- Dùng đường dẫn chỉ có trên laptop rồi cho rằng mọi executor đều đọc được.
- Nghĩ driver chết sẽ được một executor tự động thay thế.

Bài học giải thích ba vai trò chính và cách chúng phối hợp. Ví dụ là một luồng xử lý dữ liệu theo lô; cùng nền tảng kiến trúc cũng liên quan tới các ứng dụng streaming, nhưng phục hồi trạng thái streaming cần cơ chế riêng ngoài phạm vi bài.

Phần chính sử dụng **Spark application theo mô hình classic**, trong đó driver điều phối SparkContext. Spark Connect có client tách khỏi driver và được phân biệt ở phần cuối. Cấu hình triển khai cụ thể cần kiểm tra theo phiên bản Spark, cluster manager và dịch vụ thực tế.

## 2. Bức tranh tổng thể của một application

### 2.1. Ba vai trò chính

| Thành phần | Trách nhiệm chính | Ví dụ việc thực hiện |
|---|---|---|
| Driver | Điều phối một Spark application | Xây kế hoạch, phân chia công việc, lập lịch task, theo dõi kết quả |
| Executor | Thực thi công việc phân tán cho application | Đọc partition, lọc, join/tổng hợp, giữ cache/shuffle theo cơ chế sử dụng |
| Cluster manager | Quản lý việc cấp tài nguyên trên cụm | Cấp chỗ chạy executor, áp dụng giới hạn/hàng đợi/quota theo nền tảng |

Theo kiến trúc Spark, application gồm driver và các executor; driver sử dụng SparkContext để làm việc với nền tảng cấp tài nguyên và gửi task tới executor. Executor là process của application, không đồng nghĩa cả máy worker. [Tổng quan thành phần Spark](https://spark.apache.org/docs/latest/cluster-overview.html).

Một sơ đồ khái niệm:

```text
Người dùng / orchestrator
          │ gửi application
          ▼
  Cơ chế khởi chạy trên nền tảng
          │
          ▼
       DRIVER
   kế hoạch + lịch task
       │       ▲
 task  │       │ status / kết quả điều phối
       ▼       │
    EXECUTORS  ◄──── cấp tài nguyên qua cluster manager
       │   ▲
       │   └──── trao đổi shuffle khi kế hoạch yêu cầu
       ▼
   Nguồn / đích dữ liệu dùng chung
   object storage, HDFS, bảng lakehouse, database...
```

Sơ đồ thể hiện trách nhiệm, không phải sơ đồ packet hoặc chuỗi khởi động giống nhau trên mọi nền tảng. Cách yêu cầu tài nguyên/khởi chạy driver khác giữa Standalone, YARN và Kubernetes.

### 2.2. Phân biệt luồng điều khiển và luồng dữ liệu

Driver gửi công việc và nhận trạng thái, nhưng không nhất thiết nhận toàn bộ dữ liệu đầu vào.

Trong một phép tổng hợp:

1. Executor có thể đọc các phần dữ liệu trực tiếp từ nguồn.
2. Executor xử lý và trao đổi dữ liệu shuffle theo kế hoạch.
3. Executor ghi các phần kết quả ra hệ thống lưu trữ.
4. Driver điều phối và nhận thông tin hoàn tất.

Chỉ khi thao tác yêu cầu đưa kết quả về phía driver, chẳng hạn collect, dữ liệu kết quả mới tập trung ở đó theo ngữ nghĩa thao tác.

Cluster manager cũng không phải trạm trung chuyển bắt buộc của dữ liệu bảng. Nó có thể biết yêu cầu tài nguyên, trạng thái container/pod/process, nhưng không vì vậy nắm logic join hoặc đóng vai trò kho dữ liệu của Spark.

### 2.3. Cụm, máy, process và task là các cấp khác nhau

| Cấp | Ý nghĩa | Quan hệ cần nhớ |
|---|---|---|
| Cluster | Tập tài nguyên được quản lý | Có thể phục vụ nhiều application |
| Worker node | Máy/VM/node có thể chạy công việc | Có thể chứa nhiều process/container |
| Executor | Process được cấp cho application | Có thể chạy nhiều task đồng thời theo tài nguyên |
| Task | Đơn vị công việc Spark gửi đi | Một task attempt chạy tại một executor |
| Partition | Một phần dữ liệu logic của công việc | Số partition ảnh hưởng số task ở một stage |

Một node có thể chạy executor của nhiều application nếu nền tảng cho phép và còn tài nguyên. Một application có thể có nhiều executor trên một node hoặc trải trên nhiều node, tùy cách cấp phát.

Do đó:

```text
3 worker node ≠ chắc chắn 3 executor
1 executor   ≠ 1 task trong toàn bộ vòng đời
1 task       ≠ 1 dòng dữ liệu
```

Số executor thực tế phải lấy từ application/nền tảng, không đoán bằng số máy trong cụm.

## 3. Driver: điều phối application

### 3.1. Driver giữ ngữ cảnh và ý định xử lý

Trong mô hình classic, code điều khiển của ứng dụng chạy ở driver. Với DataFrame/SQL, SparkSession là điểm vào phổ biến; SparkContext nằm ở lớp điều phối thực thi phân tán bên dưới. [API SparkSession](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.SparkSession.html).

Driver chịu trách nhiệm kết nối các phần công việc:

- Tiếp nhận code/các thao tác của chương trình.
- Duy trì ngữ cảnh application và cấu hình.
- Xây hoặc tiếp nhận kế hoạch tính toán.
- Theo dõi dependency giữa các phần công việc.
- Gửi task tới executor có thể sử dụng.
- Nhận trạng thái thành công/thất bại và điều phối bước tiếp.
- Trả kết quả về chương trình hoặc hoàn tất việc ghi đích.

Driver không phải chỉ là nút “bấm chạy”. Nếu nó mất khả năng điều phối, executor còn sống không tự biến thành một application có driver thay thế.

### 3.2. Driver lập kế hoạch, executor thực thi phần dữ liệu

Ví dụ code:

```python
daily = (
    events
    .filter("event_date = '2026-12-04'")
    .groupBy("channel")
    .count()
)
```

Việc gọi các API này ở driver mô tả một phép xử lý. Nó không có nghĩa driver dùng vòng lặp Python để đọc mọi event và tự cộng số lượng.

Khi thực thi phân tán, các toán tử vật lý phù hợp chạy trong task trên executor. Driver giữ kế hoạch và quản lý việc thực hiện, trong khi dữ liệu được chia thành các phần.

Với PySpark classic, cần phân biệt code Python điều khiển ở phía driver với code Python chạy trên worker process khi dùng những API cần thực thi Python trên executor. Một biểu thức SQL tích hợp không nhất thiết là một Python UDF chạy theo từng dòng.

### 3.3. Driver cũng cần CPU, bộ nhớ và mạng

Driver có thể chịu tải từ:

- Kế hoạch hoặc metadata của nhiều file/tài nguyên.
- Số lượng lớn task và sự kiện trạng thái.
- Dữ liệu được đưa về bằng collect hoặc chuyển sang đối tượng cục bộ.
- Logic điều khiển tuần tự hoặc xử lý cục bộ do người viết đặt ở driver.
- Broadcast preparation hoặc các thao tác khác tùy kế hoạch.

Vì vậy, “driver chỉ điều phối nên có thể cấp rất ít tài nguyên” là một giả định cần kiểm chứng.

Ngược lại, tăng driver memory không tự giúp một task trên executor đủ bộ nhớ. Hai process có phạm vi tài nguyên riêng.

Driver phải có đường mạng phù hợp để phối hợp với executor. Với driver ở máy ngoài cụm, việc submit thành công chưa chứng minh các executor sẽ kết nối lại được tới driver.

### 3.4. collect là quyết định về vị trí dữ liệu

DataFrame.collect trả toàn bộ các dòng kết quả về phía chương trình gọi ở driver trong mô hình classic. Nó phù hợp khi kết quả đã được giới hạn nhỏ và kiểm soát được; dữ liệu lớn có thể làm thiếu bộ nhớ. [Ngữ nghĩa collect](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.collect.html).

Đối chiếu:

```python
# Đưa toàn bộ dữ liệu kết quả về driver:
rows = events.collect()

# Giữ phép tổng hợp phân tán, chỉ lấy một kết quả nhỏ đã chọn:
sample = (
    events.groupBy("channel")
    .count()
    .orderBy("channel")
    .limit(10)
    .collect()
)
```

Ví dụ thứ hai giới hạn số dòng trả về, nhưng vẫn có thể cần xử lý nhiều dữ liệu để tính tổng hợp. Ít dòng trả về không đồng nghĩa chi phí tính toán nhỏ.

Nếu mục tiêu là tạo một bảng lớn, nên để công việc ghi dữ liệu chạy phân tán theo connector/định dạng thích hợp thay vì thu toàn bộ về driver rồi tự ghi bằng một vòng lặp cục bộ.

### 3.5. Đừng truyền ngữ cảnh driver vào task

Khi một hàm được gửi tới executor, nó không mang theo một driver đang sống bên trong task.

Những đối tượng như SparkSession/SparkContext hoặc một kết nối chỉ hợp lệ tại process driver không phải tài nguyên chia sẻ tự động cho mọi executor. Đóng gói nhầm chúng vào closure có thể gây lỗi serialization hoặc lỗi thực thi.

Nguyên tắc thực hành:

- Dùng API phân tán để mô tả phép tính.
- Chỉ gửi dữ liệu/cấu hình cần thiết có thể được truyền hợp lệ.
- Nếu task cần kết nối tới một dịch vụ ngoài, quản lý kết nối theo phạm vi và cơ chế thực thi phù hợp.
- Không gọi một job Spark lồng trong task bằng cách tái sử dụng SparkContext của driver.

Một biến Python được thay đổi trong task cũng không tự thay đổi biến gốc ở driver. Các bản sao/phạm vi process phải được hiểu đúng. [Closure và biến trong thực thi phân tán](https://spark.apache.org/docs/latest/rdd-programming-guide.html).

## 4. Executor: thực thi và giữ dữ liệu của application

### 4.1. Executor sống qua nhiều task

Executor được cấp cho application và có thể chạy nhiều task nối tiếp hoặc đồng thời. Nó không được tạo mới cho từng dòng, cũng không nhất thiết được tạo mới cho từng job.

Các công việc thường gặp:

- Đọc partition từ nguồn.
- Chạy toán tử lọc, project, join hoặc aggregate theo kế hoạch.
- Giữ dữ liệu được persist/cache theo storage level.
- Ghi/đọc shuffle và dùng bộ nhớ/đĩa cục bộ khi cần.
- Ghi dữ liệu tới sink.
- Báo trạng thái và metric cho driver.

Một task xử lý một phần dữ liệu trong phạm vi stage; những task sau có thể chạy lại trên cùng executor mà không liên quan tới partition trước.

### 4.2. Bộ nhớ executor không phải bộ nhớ dùng chung toàn cụm

Ba executor có heap 6 GiB mỗi executor không tạo ra một heap liên tục 18 GiB cho một task.

Nếu một task cần một cấu trúc quá lớn trong executor đang chạy nó, phần heap còn rảnh trên executor khác không tự được mượn để chứa đối tượng đó.

Điều này giải thích vì sao:

- Tổng RAM cụm lớn vẫn có thể OOM ở một executor.
- Một partition quá lớn hoặc một key lệch có thể gây khó khăn.
- Nhiều task đồng thời trong cùng executor cạnh tranh bộ nhớ.
- Thêm executor chưa chắc sửa được một partition đơn lẻ không thể xử lý.

Cần nhìn phân bố dữ liệu và kế hoạch bên cạnh tổng tài nguyên.

### 4.3. Executor JVM và Python worker là các process khác nhau

Trong PySpark classic, executor thường là JVM process; các tác vụ Python cần thiết có thể dùng Python worker process đi kèm. Bộ nhớ sử dụng của toàn môi trường executor không chỉ có heap JVM.

Khi hệ điều hành/nền tảng dừng container vì vượt giới hạn, việc heap chưa chạm trần không chứng minh không có vấn đề bộ nhớ: có thể còn native memory, Python process, buffer và thành phần khác.

Chi tiết request/limit và thành phần memory overhead phụ thuộc nền tảng/cấu hình. Không dùng một công thức tối giản làm định luật cho mọi ứng dụng PySpark.

### 4.4. Cache và local disk có vòng đời

Dữ liệu cache ở executor giúp tái sử dụng trong application, nhưng không phải bản lưu bền vững thay cho bảng đích.

Executor bị mất có thể kéo theo cache hoặc dữ liệu local liên quan. Spark có các cơ chế tính lại/phục hồi khi đủ dependency và nguồn còn truy cập được, nhưng khả năng và chi phí phụ thuộc loại dữ liệu/cơ chế lưu shuffle.

Nếu cần chia sẻ kết quả bền vững giữa hai application độc lập, ghi ra hệ thống lưu trữ dùng chung hoặc dùng dịch vụ có hợp đồng chia sẻ rõ ràng. Đừng mặc định application thứ hai đọc được cache trong heap của application thứ nhất.


## 5. Cluster manager: cấp tài nguyên trên cụm

### 5.1. Cấp tài nguyên khác với lập lịch task Spark

Có hai câu hỏi khác nhau:

```text
Câu hỏi A: Application này được chạy ở đâu và dùng bao nhiêu tài nguyên?
Câu hỏi B: Task nào của application chạy trên executor nào vào lúc nào?
```

Cluster manager và cơ chế tích hợp nền tảng chủ yếu giải quyết A. Bộ lập lịch trong driver chủ yếu giải quyết B.

Ví dụ, application yêu cầu 3 executor, mỗi executor 4 core. Nền tảng có thể chỉ cấp được 2 executor tại thời điểm đó do quota hoặc thiếu tài nguyên phù hợp. Driver chỉ có thể lập lịch lên các executor đã sẵn sàng; nó không tự biến một request chưa được đáp ứng thành CPU thật.

Ngược lại, khi cả 3 executor đã sẵn sàng nhưng stage chỉ có 2 task, cluster manager không tự chia SQL thành nhiều partition hơn để lấp đầy chúng.

Spark phân biệt quản lý tài nguyên giữa các application với lập lịch công việc bên trong một application. [Phạm vi lập lịch trong Spark](https://spark.apache.org/docs/latest/job-scheduling.html).

### 5.2. Các nền tảng phổ biến

| Nền tảng | Đối tượng cần nhận diện | Vai trò thực hành |
|---|---|---|
| Spark Standalone | Master, worker và các process của application | Quản lý cấp tài nguyên theo cơ chế Standalone |
| Hadoop YARN | ResourceManager, NodeManager, ApplicationMaster, container | Cấp và vận hành tài nguyên ứng dụng trên YARN |
| Kubernetes | API server, scheduler, node, pod | Chạy driver/executor trong pod và áp dụng chính sách tài nguyên |

Không gọi mọi thành phần quản lý cụm là “driver” hoặc “master”.

Trong Standalone, Master là thành phần quản lý cụm; nó khác driver của một application. Trên YARN, ResourceManager cũng không phải Spark driver. Trên Kubernetes, control plane không phải nơi Spark tự động thực thi mọi dòng SQL.

Managed service có thể bọc thêm lớp điều khiển quanh các thành phần này. Giao diện không hiện cluster manager không có nghĩa việc cấp tài nguyên biến mất.

### 5.3. Các trách nhiệm Spark không nhận thay nền tảng

Một request executor có thể bị chờ do:

- Hàng đợi của nhiều application.
- Quota/giới hạn người dùng hoặc namespace.
- Không có node đáp ứng tổ hợp CPU và bộ nhớ.
- Ràng buộc placement, volume hoặc chính sách nền tảng.
- Image/dependency không sẵn sàng khi dùng container.

Driver có thể báo chưa có executor, nhưng để biết vì sao tài nguyên không tới, phải xem trạng thái và event của cluster manager/nền tảng.

Tăng spark.sql.shuffle.partitions không giải phóng quota. Tăng quota cũng không sửa cú pháp SQL sai. Phải tác động vào đúng tầng.

### 5.4. Nền tảng cấp phát không phải orchestrator nghiệp vụ

Cluster manager có thể biết process/pod/container còn chạy, nhưng không tự biết bảng đầu ra đã đáp ứng quy tắc nghiệp vụ.

Orchestrator như một hệ thống lịch chạy có thể:

- Chờ nguồn sẵn sàng.
- Submit application.
- Theo dõi trạng thái application thật.
- Retry theo chính sách.
- Chạy kiểm tra chất lượng.
- Cho phép công bố dữ liệu.

Những việc đó khác với cấp executor. Một pod Running không có nghĩa application hoàn tất; application hoàn tất cũng chưa tự chứng minh dữ liệu đúng và được công bố.

## 6. Driver chạy ở đâu: client mode và cluster mode

### 6.1. Deploy mode nói về vị trí driver

| Deploy mode | Vị trí driver trong mô hình classic | Hệ quả cần xem |
|---|---|---|
| client | Driver ở phía tiến trình client khởi chạy | Máy client phải duy trì process, mạng và tài nguyên phù hợp |
| cluster | Nền tảng khởi chạy driver trong cụm | Xem driver logs/trạng thái ở nền tảng; submission client có vòng đời riêng |

spark-submit hỗ trợ các cách submit/deploy theo cluster manager. Cần kiểm tra tổ hợp ngôn ngữ và nền tảng: không phải mọi ví dụ --master/--deploy-mode đều thay thế lẫn nhau. [Hướng dẫn submit application](https://spark.apache.org/docs/latest/submitting-applications.html).

Client mode không đồng nghĩa local mode. Một driver chạy trên gateway vẫn có thể điều phối rất nhiều executor ở các node khác.

Cluster mode cũng không có nghĩa một application có nhiều driver cùng điều phối chia sẻ trạng thái.

### 6.2. Ví dụ YARN

Với YARN cluster mode, driver chạy trong ApplicationMaster của ứng dụng. Với YARN client mode, driver nằm ở client; ApplicationMaster dùng để yêu cầu tài nguyên từ YARN. [Driver và ApplicationMaster trên YARN](https://spark.apache.org/docs/latest/running-on-yarn.html).

Do đó, không thể lấy vị trí ApplicationMaster trong mọi deploy mode rồi mặc định đó là vị trí driver.

Với một job theo lô được gửi từ hệ thống điều phối, cluster mode thường giúp tách việc thực thi driver khỏi vòng đời máy submit, nếu được cấu hình và theo dõi đúng. Đây là lựa chọn kiến trúc cần xét cùng cách quản lý log, credential, dependency và trạng thái cuối.

### 6.3. Ví dụ Kubernetes

Trong cơ chế cluster mode trên Kubernetes, Spark khởi chạy driver trong pod và driver phối hợp tạo/cấp các executor pod qua tích hợp Kubernetes. Scheduler của nền tảng quyết định placement theo điều kiện tài nguyên và chính sách. [Cách Spark chạy trên Kubernetes](https://spark.apache.org/docs/latest/running-on-kubernetes.html).

Pod executor được tạo chưa chắc đã sẵn sàng nhận task: nó có thể còn Pending, khởi tạo hoặc chưa đăng ký được với driver.

Phải phân biệt:

```text
Request được chấp nhận
     ↓
Pod/container được cấp chỗ chạy
     ↓
Process khởi động
     ↓
Executor đăng ký với driver
     ↓
Task có thể được gửi tới executor
```

Mỗi bước có thể có lỗi riêng. Không đọc một trạng thái ở đầu chuỗi rồi suy toàn bộ chuỗi đã hoàn tất.

### 6.4. Local mode phục vụ học và thử logic

Ví dụ --master local[2] chạy bằng hai worker thread cục bộ, không tạo một cụm hai máy.

Local mode hữu ích để học API, thử biến đổi và tái hiện một số lỗi. Tuy nhiên nó không tái hiện đầy đủ:

- Mạng giữa driver/executor trên nhiều node.
- Quota và hàng đợi cluster manager.
- Khả năng truy cập file/secret trên từng node.
- Phân bố tài nguyên và lỗi máy từ xa.

Một chương trình chạy được local vẫn cần kiểm tra điều kiện triển khai phân tán.

### 6.5. Mạng và file phải theo vị trí process

Trong client mode, laptop có thể truy cập địa chỉ cluster manager, nhưng executor lại không truy cập được địa chỉ driver nằm sau NAT/VPN. Kết quả là submit tiến triển một phần rồi application không thực thi được như mong đợi.

Tương tự, file /home/user/input.csv trên máy client không tự xuất hiện cùng đường dẫn trên mọi executor. Cần dùng nguồn lưu trữ chung có connector/quyền phù hợp hoặc cơ chế phân phối file đúng mục đích.

Với dependency, phân biệt:

- Code ứng dụng và thư viện cần có ở process nào.
- File cấu hình nhỏ được phân phối.
- Dữ liệu lớn được đọc từ storage.
- Credential được cấp an toàn cho driver và executor theo nhu cầu.

Không giải quyết mọi nhu cầu bằng cách collect dữ liệu về driver hoặc sao chép secret vào code.

## 7. Vòng đời một phép xử lý từ submit tới ghi kết quả

### 7.1. Giai đoạn khởi động

Trong một application giả định:

1. Orchestrator submit code, tham số và yêu cầu tài nguyên.
2. Driver được khởi chạy theo deploy mode.
3. SparkSession/SparkContext được tạo theo cấu hình.
4. Application yêu cầu executor qua cơ chế nền tảng.
5. Executor khởi động và đăng ký với driver.

Trình tự chi tiết và một số bước có thể đan xen tùy nền tảng. Điều cần giữ là driver và executor phải có cùng ngữ cảnh application và giao tiếp được trước khi thực thi task hữu ích.

Nếu lỗi ngay trước khi có executor, ưu tiên xem submission/driver startup/resource allocation, thay vì giả định lỗi ở logic đọc partition.

### 7.2. Transformation mô tả công việc, action yêu cầu kết quả

Spark trì hoãn việc tính dữ liệu của các transformation cho tới khi cần thực hiện action. Ví dụ filter và map mô tả các phép biến đổi; action như count/collect/write yêu cầu tính kết quả theo API tương ứng. [Transformations và actions](https://spark.apache.org/docs/latest/rdd-programming-guide.html).

Điều này không có nghĩa mọi dòng tạo DataFrame đều hoàn toàn không có I/O: đọc schema, metadata hoặc chuẩn bị nguồn có thể làm công việc trước action.

Khi đọc log/UI, không đếm số dòng API để đo số task/job. Một action SQL có thể dẫn tới nhiều Spark job hoặc công việc phụ tùy kế hoạch và runtime.

### 7.3. Application, job, stage và task

Một mô hình đọc đủ dùng:

```text
Application
  ├── các action / SQL execution
  │      └── một hoặc nhiều Spark job tùy công việc
  │              └── các stage phụ thuộc nhau
  │                      └── các task / task attempt
  └── driver + executor tồn tại trong vòng đời application
```

Với một stage dữ liệu thông thường, các task xử lý các partition của stage đó. Ranh giới shuffle thường quan trọng vì cần phân phối lại dữ liệu giữa các phần công việc.

Số partition ở stage sau có thể khác stage trước. Không dùng số input file làm số task cho mọi stage; một file có thể được chia, nhiều file có thể được gộp, và shuffle có cách phân vùng riêng.

### 7.4. Driver theo dõi tiến độ, executor trao đổi dữ liệu

Trong aggregate theo channel:

- Task đọc/lọc ở executor tạo kết quả trung gian.
- Khi kế hoạch cần shuffle, dữ liệu được phân phối theo khóa/phân vùng.
- Các task tiếp theo xử lý phần dữ liệu được phân cho chúng.
- Driver quản lý dependency và việc hoàn tất.

Dữ liệu shuffle không có nghĩa toàn bộ được đưa qua heap driver. Tuy nhiên driver vẫn cần thông tin điều phối các task và các khối dữ liệu liên quan.

Adaptive Query Execution có thể điều chỉnh một số phần của kế hoạch, chẳng hạn phân vùng sau shuffle, dựa trên thống kê runtime. Vì vậy số task thật cần xem từ kế hoạch/UI, không chỉ từ một cấu hình ban đầu. [Tối ưu và AQE](https://spark.apache.org/docs/latest/sql-performance-tuning.html).

### 7.5. Kết thúc tính toán khác với dữ liệu đã được chấp nhận

Sau khi task ghi dữ liệu, connector/định dạng và job có cơ chế commit tương ứng. Không suy rằng chỉ cần một executor báo thành công là cả bảng đầu ra đã sẵn sàng cho consumer.

Một pipeline đáng tin cần theo dõi:

- Application/process outcome.
- Việc ghi/commit đầu ra.
- Kiểm tra chất lượng và completeness.
- Quyết định công bố hoặc chuyển con trỏ cho consumer.

Phần tính toán phân tán do Spark điều phối không thay thế toàn bộ giao dịch nghiệp vụ hoặc quy trình publication.


## 8. Fixture tài nguyên: phân biệt partition, core và mức song song

### 8.1. Dữ kiện của application ClickDaily

Đội dữ liệu xử lý snapshot clickstream cho ngày **04/12/2026**. Đây là fixture tự chứa, không phải số đo từ một cluster thật.

```text
Application nghiệp vụ: ClickDaily
Input snapshot: click-snapshot-704
Input size: 24 GiB, với 1 GiB = 2^30 bytes
Kết quả cần ghi: tổng số event theo channel
Deploy mode minh họa: YARN cluster
Dynamic allocation: tắt trong fixture
Executor đã sẵn sàng: 3
Mỗi executor: 4 core lập lịch, heap JVM 6 GiB
Memory overhead được đặt: 2 GiB mỗi executor
spark.task.cpus: 1
Không có yêu cầu GPU/tài nguyên phụ cho task
Không có off-heap hoặc vùng PySpark memory được cấu hình riêng
```

Các giả định để tính lượt chạy:

- Stage đang xét chỉ có những task độc lập sẵn sàng chạy.
- Không có job khác của cùng application dùng các core đó.
- Không có retry, speculative attempt hoặc executor mất.
- Các task có thời gian bằng nhau trong phép tính lý tưởng.
- Bỏ qua chi phí khởi động, truyền dữ liệu và lập lịch.

Đây là mô hình để hiểu mức song song, không phải mô hình dự báo thời gian production.

### 8.2. Tối đa bao nhiêu task đồng thời?

Trong fixture:

```text
Task đồng thời mỗi executor = floor(4 / 1) = 4
Task đồng thời toàn application = 3 × 4 = 12
```

Số core/task là một phần cách Spark xác định tài nguyên lập lịch. Nếu task còn cần GPU hoặc một resource khác, giới hạn đồng thời có thể bị tài nguyên đó chi phối. [Cấu hình executor/task resources](https://spark.apache.org/docs/latest/configuration.html).

Ở đây “12 vị trí” là cách nói về khả năng lập lịch theo giả định. Nó không cam kết 12 task luôn dùng 100% CPU vật lý: task có thể chờ I/O, bị giới hạn CPU hoặc có độ nặng khác nhau.

Trên Kubernetes, CPU request/limit của pod và spark.executor.cores cần được phân biệt. Thay request không tự có cùng nghĩa với đổi mức task parallelism của Spark. [CPU request và executor cores trên Kubernetes](https://spark.apache.org/docs/latest/running-on-kubernetes.html).

### 8.3. Stage S1 có 48 partition

Giả sử runtime của fixture đã xác nhận S1 có 48 task, một task cho mỗi partition của stage. Khi có 12 vị trí:

```text
Số lượt lý tưởng = ceil(48 / 12) = 4
```

Nếu mỗi task mất đúng 10 giây trong mô hình lý tưởng, phần thực thi task cần 40 giây. Thời gian stage thực tế có thể lớn hơn do overhead, locality, I/O và những yếu tố khác.

24 GiB input chia đều cho 48 partition cho trung bình:

```text
24 / 48 = 0.5 GiB mỗi partition
```

Đây chỉ là trung bình kích thước input theo fixture. Nó không chứng minh mọi partition bằng nhau hoặc cần đúng 0.5 GiB heap khi xử lý. Dữ liệu có thể nở khi giải nén, join hoặc tạo đối tượng.

Không suy 48 partition từ 24 GiB bằng một định luật mặc định. Trong bài, 48 là dữ kiện đã quan sát; hệ thống thật phải đọc kế hoạch và metric.

### 8.4. Stage S2 có 8 partition sau shuffle

Trong kế hoạch giả lập, stage S2 có 8 task sẵn sàng. Mặc dù application có 12 vị trí, tối đa chỉ 8 task này có thể chạy đồng thời.

```text
Mức đồng thời tối đa của S2 = min(8, 12) = 8
Vị trí chưa có task S2 để dùng = 12 - 8 = 4
```

Thêm executor không tạo thêm công việc độc lập cho stage hiện tại.

Có thể xem xét cách phân vùng nếu S2 quá nặng, nhưng không đổi số partition chỉ để biểu đồ CPU đầy. Cần xét kích thước task, shuffle, số file đầu ra, chi phí scheduling và AQE theo phiên bản.

### 8.5. Khi mỗi task cần 2 core

Giữ nguyên 3 executor, mỗi executor 4 core, nhưng đổi spark.task.cpus=2 cho phép tính độc lập:

```text
Task đồng thời mỗi executor = floor(4 / 2) = 2
Task đồng thời tổng = 3 × 2 = 6
S1 với 48 task: ceil(48 / 6) = 8 lượt lý tưởng
```

Đổi yêu cầu core của task không tự bảo đảm code task chạy nhanh gấp đôi. Một task không có khả năng tận dụng nhiều CPU có thể vẫn xử lý tương tự, trong khi số task đồng thời giảm.

Cấu hình phải phản ánh nhu cầu thật của workload, không lấy “nhiều core cho task” làm tối ưu mặc định.

### 8.6. Tính memory request có phạm vi

Trong các giả định fixture và mô hình request YARN tương ứng:

```text
Heap tổng executor = 3 × 6 = 18 GiB
Overhead tổng     = 3 × 2 =  6 GiB
Tổng hai phần     = 3 × (6 + 2) = 24 GiB
```

24 GiB ở đây chỉ là tổng hai thành phần executor đã khai trong fixture. Nó chưa gồm driver, các process dịch vụ của cụm hoặc thành phần bổ sung ngoài giả định.

Memory overhead không phải 2 GiB heap bổ sung để mọi đối tượng JVM dùng như cùng một vùng heap. Mô hình bộ nhớ cụ thể cần kiểm tra theo nền tảng.

So input 24 GiB với heap tổng 18 GiB không đủ kết luận job chắc chắn OOM. Spark có thể xử lý theo partition, đọc theo luồng/spill tùy toán tử; ngược lại input nhỏ cũng có thể gây OOM nếu thao tác tạo trạng thái lớn.

### 8.7. Skew làm một task giữ cả stage

Giả sử 7 task S2 kết thúc sau 12 giây, còn 1 task mất 120 giây vì phần dữ liệu nặng hơn nhiều. Phần đuôi stage có thể chỉ còn một task đang chạy dù nhiều core rảnh.

Điều cần điều tra là:

- Kích thước partition và phân bố key.
- Input/shuffle read của task chậm.
- Spill, GC và thời gian chờ I/O.
- Kế hoạch aggregate/join và khả năng điều chỉnh partition.

Không kết luận phải tăng cluster chỉ từ một ảnh chụp “CPU thấp, job chậm”. Một task lớn chưa được chia phù hợp không tự được nhiều executor cùng xử lý chỉ vì thêm máy.

## 9. Chương trình nhỏ để nhận diện code chạy ở đâu

### 9.1. Dữ liệu tự chứa

Đoạn PySpark dưới đây tạo 8 dòng nhỏ để minh họa API. Dữ liệu này **khác fixture tài nguyên 24 GiB**; không dùng số partition/thời gian trong mục 8 cho chương trình nhỏ.

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (
    SparkSession.builder
    .appName("DriverExecutorRolesDemo")
    .getOrCreate()
)

rows = [
    (1, "2026-12-04", "web"),
    (2, "2026-12-04", "web"),
    (3, "2026-12-04", "app"),
    (4, "2026-12-04", "web"),
    (5, "2026-12-04", "app"),
    (6, "2026-12-04", "partner"),
    (7, "2026-12-03", "web"),
    (8, "2026-12-04", "partner"),
]

events = spark.createDataFrame(
    rows,
    "event_id long, event_date string, channel string"
)

daily = (
    events
    .filter(F.col("event_date") == F.lit("2026-12-04"))
    .groupBy("channel")
    .agg(F.count("*").alias("event_count"))
    .orderBy("channel")
)

daily.explain(mode="formatted")

# Chỉ 3 nhóm channel trong dữ liệu học tập này.
result = daily.collect()
for row in result:
    print(row["channel"], row["event_count"])

spark.stop()
```

Kết quả theo thứ tự channel trong dữ liệu học tập:

```text
app 2
partner 2
web 3
```

Không có bước ghi ra hệ thống ngoài. Trong pipeline thật, dữ liệu lớn thường được đọc từ storage dùng chung thay vì tạo toàn bộ danh sách rows trên driver.

### 9.2. Phân loại từng phần

| Code/thao tác | Vai trò chủ yếu |
|---|---|
| Tạo SparkSession và danh sách rows nhỏ | Logic điều khiển ở driver |
| Gọi filter/groupBy/agg | Mô tả phép xử lý qua API từ driver |
| Tính lọc/tổng hợp khi action thực thi | Task phân tán theo kế hoạch |
| explain | Xem kế hoạch; không chứng minh dữ liệu đã được ghi |
| collect | Yêu cầu kết quả và đưa các dòng kết quả về driver |
| Vòng for in kết quả đã collect | Chạy cục bộ ở driver |
| Cấp chỗ chạy executor | Nền tảng cluster manager và tích hợp Spark |
| spark.stop | Kết thúc ngữ cảnh thực thi theo vòng đời application |

Các toán tử có thể được tối ưu hoặc kết hợp; bảng giúp phân biệt trách nhiệm, không khẳng định một API tương ứng đúng một task.

Chương trình không có Python UDF, nên không nên diễn giải mỗi filter/aggregate như một vòng lặp Python theo dòng trên Python worker.

### 9.3. Submit local và submit lên YARN

Ví dụ local để học logic, nếu đã có runtime phù hợp:

```bash
spark-submit   --master "local[2]"   roles_demo.py
```

Ví dụ submit cùng chương trình lên một môi trường YARN đã cấu hình:

```bash
spark-submit   --master yarn   --deploy-mode cluster   --num-executors 3   --executor-cores 4   --executor-memory 6g   --driver-memory 2g   --conf spark.executor.memoryOverhead=2g   --conf spark.task.cpus=1   --conf spark.dynamicAllocation.enabled=false   roles_demo.py
```

Các giá trị resource là minh họa theo fixture, không phải cấu hình khuyến nghị cho dữ liệu 8 dòng. Không cần cấp một cluster chỉ để giải bài học.

Lệnh còn phụ thuộc Spark/Hadoop/runtime, quyền, hàng đợi và dependency của môi trường. “Yêu cầu 3 executor” không bảo đảm tại mọi thời điểm đã có đúng 3 executor sẵn sàng.

### 9.4. Đọc cấu hình ở đúng thời điểm

Tài nguyên khởi chạy như driver memory cần được đặt qua cơ chế launch phù hợp trước khi process liên quan bắt đầu. Đặt cấu hình sau khi SparkContext đã tạo không chắc thay đổi được tài nguyên process đang chạy.

Thực hành tốt là:

- Tách cấu hình deployment khỏi logic nghiệp vụ.
- Ghi lại cấu hình có hiệu lực trong application.
- So yêu cầu với executor thực tế được cấp.
- Không tự hard-code master local vào code sản xuất rồi mong spark-submit đưa nó lên cluster.

Hai application có code giống nhau nhưng configuration/deploy mode khác có thể có hành vi vận hành rất khác.

## 10. Dynamic allocation và nhiều application

### 10.1. Application yêu cầu thay đổi, nền tảng vẫn phải đáp ứng

Dynamic allocation có thể tăng/giảm số executor theo nhu cầu và chính sách Spark. Nó cần cấu hình và cơ chế giữ/phục hồi shuffle phù hợp với nền tảng. Bật một cờ không làm tài nguyên cụm trở nên vô hạn. [Dynamic resource allocation](https://spark.apache.org/docs/latest/job-scheduling.html).

Phân biệt ba số:

```text
Executor được cấu hình/yêu cầu
Executor nền tảng đang cấp hoặc khởi tạo
Executor đã đăng ký và sẵn sàng chạy task
```

Ba số có thể khác nhau trong lúc scale hoặc khi gặp lỗi.

Nếu một stage chỉ có ít task, dynamic allocation không sửa trực tiếp độ lệch hoặc thay nghĩa phép tính. Nó là cơ chế điều chỉnh tài nguyên, cần phối hợp với kế hoạch/phân vùng.

### 10.2. Nhiều application chia sẻ cluster nhưng có ngữ cảnh riêng

Giả sử ClickDaily và InventoryDaily cùng chạy trên YARN. Mỗi application có driver và tập executor riêng theo mô hình đang xét.

Cluster manager điều phối tài nguyên giữa chúng. Driver ClickDaily không tự lập lịch task của InventoryDaily; cache trong executor ClickDaily không tự trở thành bộ nhớ dùng chung cho application kia.

Nếu cả hai cùng đọc/ghi một bảng, cần cơ chế phối hợp ở tầng storage/table format/pipeline. Việc executor tách biệt không tự ngăn xung đột dữ liệu ở sink chung.

### 10.3. Đừng cộng core rồi bỏ qua placement

Một cụm có 12 core rảnh tổng cộng chưa chắc cấp được ngay 3 executor mỗi executor cần 4 core cùng 8 GiB tổng memory theo fixture. Tài nguyên có thể phân mảnh trên các node hoặc bị ràng buộc khác.

Cần nhìn đồng thời:

- Tổ hợp CPU và memory cho mỗi executor.
- Tài nguyên thực còn tại từng node/pool.
- Quota, queue và placement policy.
- Thời gian khởi động và đăng ký.

Thêm nhiều executor nhỏ hoặc ít executor lớn là lựa chọn có đánh đổi, không có quy tắc luôn đúng cho mọi workload.


## 11. Khi thành phần gặp lỗi

### 11.1. Mất executor: driver còn để điều phối phục hồi

Khi executor bị mất, driver có thể phát hiện qua trạng thái/kết nối và điều phối chạy lại công việc cần thiết theo chính sách Spark.

Điều có thể bị ảnh hưởng:

- Task đang chạy tại executor đó.
- Cache hoặc dữ liệu local.
- Shuffle output nếu không còn bản có thể sử dụng.
- Mức song song trong lúc chờ tài nguyên thay thế.

Khôi phục không nhất thiết chỉ là gửi lại đúng một task. Nếu dữ liệu trung gian đã mất, có thể cần tính lại các phần upstream liên quan.

Khả năng phục hồi còn phụ thuộc input truy cập được, retry policy, connector, loại lỗi và cơ chế shuffle. Không hứa mọi lỗi executor đều được sửa thành công tự động.

### 11.2. Fixture retry task có số liệu rõ

Xét riêng stage S1 có 48 task của ClickDaily. Trong tình huống độc lập này:

- Mỗi task được khởi chạy một attempt ban đầu.
- Executor E2 mất khi hai task attempt của nó đang chạy.
- 46 task còn lại hoàn tất thành công.
- Hai task bị mất được chạy lại, mỗi task thành công ở attempt tiếp theo.
- Không có speculative attempt hoặc lỗi nào khác.

Khi đó:

```text
Task logic của stage:       48
Attempt ban đầu:            48
Attempt chạy lại bổ sung:    2
Tổng task attempt:          50
Attempt thành công:        48
Attempt thất bại/bị mất:     2
```

Đếm 50 attempt rồi kết luận stage có 50 partition là sai. Task logic và task attempt khác grain.

Trong khoảng chỉ còn 2 executor, khả năng lập lịch theo giả định cũ tối đa là `2 × 4 = 8` task đồng thời. Khi executor thay thế đăng ký, tài nguyên có thể tăng lại; không mặc định thay thế xảy ra ngay lập tức.

### 11.3. Retry không bảo đảm side effect đúng một lần

Một task có thể đã gọi dịch vụ ngoài rồi bị mất trước lúc driver ghi nhận hoàn tất. Khi chạy lại, lời gọi bên ngoài có thể lặp.

Ví dụ, gửi email hoặc cộng số dư trực tiếp trong hàm task đòi hỏi thiết kế idempotency/transaction phù hợp; không được suy Spark retry sẽ tự khử trùng cho mọi dịch vụ.

Với ghi bảng/file, khả năng commit và xử lý retry phụ thuộc connector/table format/protocol. Cần hiểu hợp đồng sink cụ thể, thay vì gắn nhãn “exactly once” cho mọi code chạy trong executor.

### 11.4. Mất driver: không có executor tự nhận vai trò thay thế

Driver giữ ngữ cảnh điều phối của application. Trong mô hình classic thông thường, driver mất làm application mất khả năng tiếp tục như cũ.

Một nền tảng có thể có cơ chế restart driver/application attempt hoặc orchestrator có thể submit lại. Đó là cơ chế cấp cao hơn, phụ thuộc triển khai; không phải một executor được bầu thành driver rồi tiếp tục toàn bộ trạng thái trong bộ nhớ.

Khi retry ở cấp application:

- Có thể phải tính lại nhiều công việc hơn retry một task.
- Cần biết phần đầu ra nào đã commit.
- Cần quy tắc chạy lại tránh nhân đôi dữ liệu.
- Cần lưu application/attempt ID và nguyên nhân riêng.
- Với streaming, checkpoint và sink semantics cần được xem xét cụ thể.

Đừng coi “driver restart” đồng nghĩa với “đã phục hồi nguyên trạng mọi biến và dữ liệu trước lỗi”.

### 11.5. Cluster manager có vấn đề

Nếu nền tảng cấp phát hoặc control plane gặp sự cố, việc submit/cấp thêm tài nguyên có thể bị ảnh hưởng. Các process đang chạy sẽ tiếp tục hay dừng theo cơ chế nền tảng, cấu hình và loại sự cố.

Không dùng một kết luận chung rằng mất cluster manager luôn làm mọi task dừng ngay, hoặc luôn không ảnh hưởng application.

Điều tra cần tách:

```text
Process còn sống?
Driver và executor còn liên lạc?
Task hiện tại còn tiến triển?
Request mới có được đáp ứng?
Nền tảng có restart/terminate thành phần nào?
```

Trạng thái cuối phải được lấy từ các nguồn phù hợp, không chỉ từ việc giao diện quản lý cụm đang truy cập được hay không.

## 12. Quan sát đúng tầng để xử lý sự cố

### 12.1. Một triệu chứng có thể có nhiều nguyên nhân

| Triệu chứng | Bằng chứng nên xem trước | Không kết luận vội |
|---|---|---|
| Không thấy executor đăng ký | Driver logs, allocation request, nền tảng events, mạng | SQL chậm |
| Executor Pending/container chưa chạy | Queue/quota/placement/image/resource events | Cần tăng partition |
| Nhiều executor idle, một task rất chậm | Task distribution, input/shuffle size, spill/GC/I/O | Thiếu tổng số máy |
| Driver hết bộ nhớ sau collect | Driver heap/logs, lượng dữ liệu trả về | Thiếu executor memory |
| Executor bị kill vì memory limit | Executor logs, container/pod exit reason, heap/native/Python usage | Chỉ cần tăng driver memory |
| Tasks lỗi đọc nguồn | Connector, đường dẫn, quyền và mạng tại executor | Cluster manager cấp sai SQL |
| Executor không liên lạc được driver | Địa chỉ/port/DNS/firewall của driver và executor | Source data bị lỗi |
| Application success nhưng bảng sai | Kiểm tra output/snapshot/logic/publication | Thành phần Spark đã bảo đảm nghiệp vụ |

Bảng là hướng chọn nơi lấy bằng chứng, không phải cây chẩn đoán xác định nguyên nhân từ một dòng log.

### 12.2. Spark UI và log theo process

Spark UI cho phép xem các thông tin như jobs, stages, tasks, executors và storage. Để xem lại sau khi application kết thúc, cần cơ chế event logging và History Server phù hợp. [Giám sát Spark và event logs](https://spark.apache.org/docs/latest/monitoring.html).

Một bộ thông tin vận hành nên liên kết được:

- Job nghiệp vụ/run/attempt của orchestrator.
- Spark application ID và application attempt khi có.
- Driver location và logs.
- Executor ID, node/container/pod và logs.
- SQL execution/job/stage/task attempt liên quan.
- Code revision, input scope và cấu hình có hiệu lực.
- Output/validation/publication theo pipeline.

Không chỉ lưu một ảnh chụp “3 executor” mà bỏ thời điểm. Application có thể từng có 3, rồi còn 2 trong lúc stage chậm.

### 12.3. Đọc nguyên nhân gốc thay vì chỉ lỗi cuối

Driver có thể báo executor lost, nhưng đó là hậu quả. Nền tảng có thể cho biết container bị dừng vì memory limit; executor logs có thể cho biết giai đoạn đang xử lý.

Ngược lại, executor bị mất không tự chứng minh OOM. Có thể có eviction, node failure, lỗi process hoặc vấn đề kết nối. Cần đối chiếu timestamp, exit reason và logs.

Một trình tự điều tra:

1. Xác định application/attempt và thời điểm có vấn đề.
2. Xem driver còn hoạt động và có tiến độ không.
3. So executor requested/registered/lost theo thời gian.
4. Xem stage/task đang chặn và phân bố metric.
5. Đối chiếu nền tảng events với logs process.
6. Kiểm tra nguồn/đích và tính đúng trước khi retry hoặc thay tài nguyên.

Không tăng nhiều cấu hình cùng lúc nếu muốn biết thay đổi nào giải quyết vấn đề.

### 12.4. Quan sát không đồng nghĩa công bố an toàn

Event logs và process logs giúp hiểu cách thực thi. Chúng không tự thay thế:

- Test khóa và tính duy nhất của dữ liệu.
- Đối soát tổng số bản ghi/nghiệp vụ.
- Kiểm tra snapshot/cutoff.
- Kiểm tra việc commit và consumer thấy đúng phiên bản.

Một ứng dụng có thể thực thi đúng kế hoạch sai. Phần DataOps cần nối thông tin hạ tầng với chất lượng và nguồn gốc dữ liệu.

## 13. Phân biệt client của Spark Connect với driver

Trong Spark Connect, client xây/gửi kế hoạch tới server; client không cùng process với Spark driver. Vì thế một notebook sử dụng Connect không nhất thiết đang giữ driver ngay trong process notebook. [Kiến trúc Spark Connect](https://spark.apache.org/docs/latest/spark-connect-overview.html).

Điều cần hỏi khi vận hành:

- Đây là PySpark classic hay Spark Connect?
- Process nào thực sự giữ driver/server của application?
- Logs và tài nguyên driver được quản lý ở đâu?
- Client session và server/application có chính sách vòng đời nào?
- Thao tác lấy dữ liệu về client có giới hạn gì?

Không áp dụng nguyên xi giả định “đóng laptop luôn giết driver” cho mọi kiểu notebook. Cũng không suy Spark Connect làm driver biến mất; vai trò điều phối vẫn cần tồn tại phía server.

Phạm vi quyền và API của Connect khác mô hình classic. Khi đọc code mẫu dùng SparkContext, phải kiểm tra API đó có phù hợp với kiểu kết nối đang dùng.

## 14. Bài tập thực hành

Dùng dữ kiện trong bài để giải. Không cần khởi tạo cluster hoặc chạy công cụ trả phí.

### Bài 1 — Gán trách nhiệm

Với mỗi việc, chọn thành phần chịu trách nhiệm chủ yếu và giải thích ngắn:

1. Phân tích kế hoạch tổng hợp theo channel và điều phối task.
2. Đọc một partition clickstream và tính kết quả cục bộ.
3. Cấp chỗ chạy một executor theo quota/hàng đợi.
4. Theo dõi một task attempt thất bại và điều phối retry.
5. Giữ cache được tạo bởi task của application.
6. Chờ dữ liệu nguồn đến rồi cho phép publication sau validation.

Có việc nào thuộc orchestrator/pipeline thay vì ba vai trò chính không?

### Bài 2 — Tính mức song song và bộ nhớ

Theo fixture ClickDaily với 3 executor × 4 core, spark.task.cpus=1:

1. Tính số task đồng thời tối đa theo giả định.
2. Tính số lượt lý tưởng cho S1 có 48 task.
3. Nếu mỗi task đúng 10 giây, phần thực thi lý tưởng mất bao lâu?
4. S2 có 8 task có thể dùng đồng thời tối đa bao nhiêu vị trí?
5. Tính tổng heap, overhead và tổng hai phần executor.
6. Giải thích vì sao input 24 GiB lớn hơn heap tổng 18 GiB chưa đủ để kết luận OOM.

Sau đó tính lại mức đồng thời/lượt S1 nếu spark.task.cpus=2, giữ các điều kiện khác.

### Bài 3 — Thêm executor nhưng không nhanh hơn

S2 có 8 task. Bảy task kết thúc sau 12 giây; task cuối mất 120 giây. Trong phần đuôi, CPU toàn application thấp. Một người đề nghị tăng từ 3 lên 6 executor rồi cam kết thời gian S2 giảm một nửa.

Đánh giá cam kết đó. Nêu ít nhất ba loại bằng chứng cần xem và hai hướng điều tra trước khi quyết định cấp thêm tài nguyên.

### Bài 4 — collect sai chỗ

Trong chương trình xử lý input 24 GiB, người viết gọi events.collect rồi dùng Python cục bộ để tổng hợp theo channel. Driver hết bộ nhớ. Họ đề nghị tăng executor-memory từ 6g lên 12g.

Giải thích vị trí dữ liệu/công việc gây vấn đề. Đề xuất cách dùng DataFrame để giữ phép tính phân tán và điều kiện có thể lấy kết quả về driver.

### Bài 5 — Client mode và mạng

Driver chạy trên laptop ở client mode. Laptop gửi request tới cluster manager được, executor đã khởi chạy, nhưng executor không kết nối được địa chỉ driver do mạng nội bộ không định tuyến được tới laptop.

Nêu vì sao submit được chưa đủ. So sánh hướng triển khai driver trên gateway phù hợp với hướng dùng cluster mode. Việc chuyển mode có tự làm file input cục bộ trên laptop xuất hiện trên executor không?

### Bài 6 — Đếm task attempt và phân loại phục hồi

Dùng tình huống E2 mất ở mục 11.2:

1. Có bao nhiêu task logic, bao nhiêu attempt và bao nhiêu attempt thành công?
2. Khi chỉ còn 2 executor, mức đồng thời tối đa theo giả định là bao nhiêu?
3. Vì sao mất driver không được giải thích như chạy lại hai task trên executor khác?
4. Nếu task đã gọi một API bên ngoài trước khi bị mất, retry có thể gây điều gì?

### Bài 7 — Chọn bằng chứng theo tầng

Với ba tình huống:

- Executor pod/container chưa được cấp chỗ chạy.
- Một executor bị kill nhưng driver chỉ báo executor lost.
- Application thành công nhưng mart thiếu ngày dữ liệu.

Nêu bằng chứng đầu tiên cần tìm, tầng chịu trách nhiệm điều tra và một kết luận chưa được phép đưa ra chỉ từ triệu chứng.

### Bài 8 — Classic, local và Connect

Đánh giá các câu sau và sửa câu sai:

1. local[2] tạo hai worker node từ xa.
2. Client mode nghĩa là mọi task đều chạy trên laptop.
3. Trong Standalone, Master chính là driver của mọi application.
4. Hai application cùng cluster tự dùng chung cache executor.
5. Notebook dùng Spark Connect luôn là process chứa driver.
6. Đổi CPU request của pod luôn có cùng nghĩa với đổi số task đồng thời của executor.
7. Driver còn sống và mọi task success là đủ chứng minh dữ liệu nghiệp vụ đúng.

## 15. Hướng dẫn tự đối chiếu

### Bài 1

1. Driver và các thành phần lập kế hoạch/lập lịch của Spark trong application.
2. Executor thực thi task.
3. Cluster manager/nền tảng cấp tài nguyên qua tích hợp Spark.
4. Driver điều phối retry theo cơ chế/policy Spark; lỗi cụ thể có thể cần nền tảng cấp tài nguyên thay thế.
5. Executor giữ cache của application theo storage level/cơ chế sử dụng.
6. Orchestrator và quy trình pipeline/validation/publication.

Các tầng phối hợp nhưng không hoán đổi trách nhiệm. Cluster manager không phân tích SQL thay driver; executor không tự quyết định publication nghiệp vụ.

### Bài 2

```text
Task đồng thời với task.cpus=1:     3 × floor(4/1) = 12
S1 lượt lý tưởng:                  ceil(48/12) = 4
Phần task time lý tưởng:           4 × 10 = 40 giây
S2 task đồng thời tối đa:          min(8,12) = 8
Vị trí chưa có task S2 để sử dụng:  4

Heap tổng executor:                3 × 6 = 18 GiB
Overhead tổng executor:            3 × 2 =  6 GiB
Tổng hai phần:                     24 GiB

Với task.cpus=2:
Task đồng thời:                    3 × floor(4/2) = 6
S1 lượt lý tưởng:                  ceil(48/6) = 8
```

40 giây không phải cam kết wall time của application. Còn thời gian startup, metadata, scheduling, I/O và các stage/bước khác.

Input size không bằng working set trong heap. Dữ liệu được xử lý theo partition; một số toán tử có thể spill hoặc cần trạng thái lớn. Cần đo working set và phân bố task để kết luận.

Tổng 24 GiB của hai thành phần chưa gồm driver và tài nguyên dịch vụ khác.

### Bài 3

Không có cơ sở cam kết giảm một nửa. Trong phần đuôi chỉ còn một task của kế hoạch hiện tại; executor bổ sung không tự chia task đó.

Bằng chứng: input/shuffle bytes theo task, phân bố key/partition, spill, GC, thời gian I/O và kế hoạch/AQE thực tế.

Có thể điều tra skew hoặc phân vùng chưa phù hợp; cũng cần xem task cuối chờ I/O hay bị thiếu memory. Sau đó thử điều chỉnh có mục tiêu và xác minh kết quả dữ liệu cùng thời gian/usage.

Nếu bottleneck ở nguồn/đích hoặc một task đơn lẻ, thêm executor có thể không giúp đáng kể.

### Bài 4

collect đưa toàn bộ events về driver. Vòng tổng hợp cục bộ sau đó cũng chạy trên driver. Tăng executor heap không trực tiếp giải quyết bộ nhớ driver chứa các dòng đã collect.

Giữ phép tính bằng groupBy/agg phân tán và ghi kết quả lớn bằng cơ chế phân tán phù hợp. Chỉ collect khi kết quả cuối đủ nhỏ theo phạm vi đã kiểm soát; có thể giới hạn preview khi mục tiêu chỉ là xem mẫu.

Không chỉ tăng driver memory rồi coi cách thu toàn bộ dữ liệu là phù hợp cho mọi quy mô. Đồng thời, tổng hợp ra ít dòng vẫn có thể cần xử lý nhiều input.

### Bài 5

Application cần giao tiếp driver–executor, không chỉ client→cluster manager. Executor đã chạy nhưng không tới được driver vẫn không nhận/phối hợp công việc đúng.

Gateway có kết nối phù hợp giúp duy trì driver ở client mode gần cụm. Cluster mode để nền tảng khởi chạy driver trong cụm, cần log/quyền/dependency và theo dõi trạng thái tương ứng.

Chuyển mode không tự phân phối input file laptop. Phải đưa dữ liệu vào storage dùng chung hoặc dùng cơ chế phân phối file đúng mục đích.

Không đưa credential vào code để giải quyết đường dẫn/mạng.

### Bài 6

Có 48 task logic, 50 task attempt và 48 attempt thành công trong điều kiện fixture. Hai attempt đầu bị mất/thất bại, hai attempt bổ sung thành công.

Chỉ còn 2 executor × 4 core với task.cpus=1 cho tối đa 8 task đồng thời theo giả định.

Mất driver làm mất thành phần điều phối/ngữ cảnh application; executor không được bầu thay thế. Phục hồi bằng restart/retry application phụ thuộc nền tảng và cần xét output/input/state.

API bên ngoài có thể bị gọi lại, gây side effect trùng nếu thiếu idempotency/transaction phù hợp. Spark retry không tự bảo đảm đúng một lần cho mọi API.

### Bài 7

**Tài nguyên chưa được cấp:** xem queue/quota/placement/resource/image events của nền tảng và request từ application. Chưa được kết luận SQL cần tối ưu partition chỉ từ Pending.

**Executor bị kill:** xem exit reason của container/pod/node và executor logs, đối chiếu driver timestamp. Chưa được kết luận chắc chắn heap JVM OOM chỉ từ executor lost.

**Mart thiếu ngày:** xem input snapshot/cutoff, logic lọc, kết quả đối soát, output commit và publication. Tầng pipeline/dữ liệu phải điều tra cùng execution context; application success không chứng minh completeness nghiệp vụ.

### Bài 8

1. Sai: local[2] dùng hai worker thread cục bộ, không tạo hai node từ xa.
2. Sai: client mode nói về driver; task có thể chạy trên executor trong cluster.
3. Sai: Standalone Master quản lý tài nguyên; mỗi application có driver của nó.
4. Sai: cache executor thuộc ngữ cảnh application; chia sẻ bền vững cần cơ chế ngoài phù hợp.
5. Sai: Connect client tách process khỏi driver phía server.
6. Sai: CPU request/limit của pod khác với cấu hình Spark quyết định task parallelism; phải xem cả hai.
7. Sai: execution success cần được nối với kiểm tra dữ liệu, input scope, commit và tiêu chí publication.

## 16. Phạm vi của ví dụ

Các số tài nguyên, partition, thời gian và retry trong bài là fixture học tập. Code/lệnh minh họa chưa được thực thi trên một cluster thật trong quá trình viết bài.

Khi triển khai, kiểm tra Spark version, deploy mode, cluster manager, connector và cấu hình có hiệu lực. Dùng log/UI/metric theo từng process để xác định đúng tầng cần thay đổi, rồi đối chiếu tính đúng của dữ liệu sau thay đổi.
