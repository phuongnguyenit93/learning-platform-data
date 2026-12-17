# Hiểu application, job, stage, task và quan hệ thực thi

Một chương trình Spark có thể chỉ gồm vài dòng lọc và tổng hợp nhưng sinh ra nhiều job, nhiều stage và hàng nghìn task attempt. Nếu xem những tên đó như các cách gọi khác nhau của cùng một việc, người vận hành dễ đọc sai tiến độ, cộng sai thời gian hoặc tăng tài nguyên ở tầng không giải quyết được vấn đề.

Application là phạm vi chương trình Spark đang hoạt động. Job là một yêu cầu tính toán được bộ lập lịch thực hiện. Stage gom công việc theo các phụ thuộc thực thi; task là đơn vị được gửi tới executor để xử lý một partition của công việc trong stage. Các khái niệm này liên quan đến nhau, nhưng quan hệ thực tế không luôn là một cây chứa nhau đơn giản.

Bài học thuộc chương **Kiến trúc Spark** của module **DATA_ENGINEERING**. Trọng tâm là hiểu các cấp thực thi để vận hành pipeline thu thập/biến đổi dữ liệu, đọc bằng chứng chất lượng, theo dõi nguồn gốc và điều tra tải trên warehouse/lakehouse. Một bước điều phối DataOps hoặc một model dbt dùng engine Spark có thể kích hoạt nhiều đơn vị Spark bên dưới; tên bước nghiệp vụ không thay thế định danh thực thi của Spark.

Sau bài học, người học có thể:

- Phân biệt application, job, stage, task và attempt, cùng vai trò driver/executor.
- Giải thích vì sao transformation thường chưa tính dữ liệu ngay và action dẫn đến việc lập lịch.
- Nhận diện ranh giới shuffle và lý do nhiều phép biến đổi có thể được thực thi trong cùng task.
- Tính số task theo một kế hoạch đã nêu đủ giả định, không suy số task từ số dòng hoặc executor.
- Liên kết SQL execution, job, stage và task trong UI để hiểu thời gian, retry và nút thắt.

> Toàn bộ code, sơ đồ lịch chạy, ID, kết quả và số liệu trong bài là ví dụ học tập, chưa được thực thi. Các ví dụ PySpark cổ điển và tài liệu đối chiếu dùng Spark 3.5.6 để cố định ngữ cảnh, không phải khuyến nghị phiên bản mới nhất. Spark Connect, dịch vụ được quản lý, phiên bản khác hoặc cấu hình tối ưu khác có thể có cách hiển thị và kế hoạch khác. Những số job/stage/task chính xác chỉ áp cho kịch bản đã nêu đủ giả định trong bài.

## 1. Đặt từng khái niệm vào đúng câu hỏi

| Khái niệm | Câu hỏi nó trả lời | Điều không nên đồng nhất |
|---|---|---|
| Application | Chương trình Spark nào đang có vòng đời và tài nguyên này? | Một câu SQL, một cell notebook hoặc một job scheduler bất kỳ |
| Driver | Tiến trình nào điều phối ứng dụng và giao tiếp với bộ lập lịch? | Một executor hoặc một worker node |
| Executor | Tiến trình nào nhận và thực thi task cho application? | Một máy vật lý hoặc một task duy nhất |
| Job | Yêu cầu tính toán nào đang được Spark lập lịch? | Toàn bộ application hoặc một dòng transformation |
| Stage | Nhóm task nào có thể được thực hiện theo một miền phụ thuộc? | Mỗi hàm map/filter hoặc mỗi operator SQL |
| Task | Đơn vị công việc cho một partition của stage là gì? | Một dòng dữ liệu, một file hoặc một CPU cố định |
| Attempt | Lần thử cụ thể nào của stage/task đang hoặc đã chạy? | Một đơn vị dữ liệu mới bắt buộc phải đếm thêm vào kết quả nghiệp vụ |

Các định nghĩa nền tảng về application, driver, executor, job và stage được mô tả trong [Spark Cluster Mode Overview](https://spark.apache.org/docs/3.5.6/cluster-overview.html). Khi điều tra, hãy giữ nguyên cấp định danh: application ID không thay job ID, stage ID không thay task attempt ID.

Một application thường có nhiều job trong suốt thời gian sống. Một job cần các stage phụ thuộc nhau. Một stage có các task theo partition cần xử lý. Nhưng một stage có thể được nhiều job tham chiếu hoặc không cần chạy lại khi kết quả vẫn dùng được; một task có thể có nhiều attempt. Đây là lý do không nên cộng số stage hiển thị của từng job rồi mặc định đó là số stage vật lý khác nhau đã chạy.

## 2. Application, driver và executor

### 2.1 Application là phạm vi sống, không phải một action

Một chương trình batch khởi động Spark, chạy vài phép thống kê rồi ghi kết quả thường là một application có nhiều yêu cầu tính toán. Một notebook có thể giữ cùng application qua nhiều cell; chạy thêm cell không nhất thiết tạo application mới.

Trong cách dùng Spark cổ điển, SparkContext gắn với phạm vi application. SparkSession cung cấp API SQL/DataFrame; tạo hoặc lấy một session không được hiểu máy móc là tạo một application mới mỗi lần. `getOrCreate()` có thể dùng lại session/context đang có. Các kiến trúc client/server như Spark Connect cần được đọc theo mô hình triển khai riêng, không suy từ vòng đời process Python trên máy người dùng.

Một ứng dụng tương tác có thể còn sống sau khi một job đã hoàn tất hoặc thất bại. Trong một chương trình batch, lỗi không được xử lý ở driver có thể khiến chương trình dừng; vì vậy phải xem cả trạng thái job lẫn vòng đời application. “Một job đỏ” và “application đã kết thúc” là hai kết luận khác nhau.

### 2.2 Driver điều phối, executor làm việc theo task

Driver giữ thông tin kế hoạch và trạng thái lập lịch, gửi công việc tới executor và nhận kết quả/trạng thái. Executor chạy task, dùng bộ nhớ/đĩa cho dữ liệu và trao đổi shuffle theo cách engine tổ chức.

Cluster manager cấp tài nguyên cho application; nó không thay vai trò DAGScheduler trong việc chia phụ thuộc job thành stage. Một node có thể chứa nhiều executor process tùy deployment; một executor có thể chạy nhiều task đồng thời nếu được cấp tài nguyên phù hợp. Không dùng từ “worker”, “executor” và “core” thay nhau khi tính concurrency.

```mermaid
flowchart LR
    U["Chương trình / client"] --> D["Driver của application"]
    D --> C["Cluster manager: cấp tài nguyên"]
    C --> E1["Executor 1"]
    C --> E2["Executor 2"]
    D -- "Task và điều phối" --> E1
    D -- "Task và điều phối" --> E2
    E1 -- "Trạng thái / kết quả" --> D
    E2 -- "Trạng thái / kết quả" --> D
    E1 <-- "Dữ liệu shuffle khi cần" --> E2
```

Sơ đồ là quan hệ vai trò rút gọn, không mô tả mọi kênh mạng, dịch vụ shuffle hoặc cơ chế cấp tài nguyên của mọi cluster. Nó cũng không có nghĩa toàn bộ dữ liệu phải đi qua driver: dữ liệu lớn thường được executor đọc/ghi và trao đổi theo kế hoạch; chỉ những kết quả cần trả driver mới đi về driver ở mức tương ứng.

### 2.3 Vòng đời executor khác vòng đời task

Một executor có thể thực thi lần lượt nhiều task của nhiều stage/job trong cùng application. Task hoàn tất không có nghĩa executor kết thúc. Ngược lại, executor bị mất có thể làm task đang chạy lỗi và có thể làm mất cache hoặc shuffle data cần phục hồi, tùy cách cấu hình và khả năng lưu dữ liệu.

Dynamic allocation có thể thay đổi số executor theo thời gian. Số task của stage không tự đổi theo mỗi lần thêm executor; thêm tài nguyên thường làm thay đổi số task chạy cùng lúc hoặc thời gian chờ. Các thay đổi kế hoạch như AQE hoặc repartition là một nhóm nguyên nhân khác cần phân biệt.

## 3. Từ transformation đến công việc thật

### 3.1 Transformation mô tả cách tạo dữ liệu

Các phép như `map`, `filter`, `select` hoặc khai báo một phép tổng hợp thường tạo mô tả dữ liệu mới. Spark có thể trì hoãn tính toán cho đến khi có yêu cầu thực sự cần kết quả. Hướng dẫn [RDD Programming Guide](https://spark.apache.org/docs/3.5.6/rdd-programming-guide.html) giải thích transformation, action và lazy evaluation trong mô hình RDD.

Ví dụ RDD, chưa thực thi:

```python
filtered = orders.filter(lambda row: row[2] == "COMPLETED")
pairs = filtered.map(lambda row: (row[1], row[3]))
```

Hai dòng này chưa có nghĩa Spark đã đọc xong toàn bộ orders và giữ mọi kết quả trung gian. Nó đang xây một quan hệ tính toán để thực hiện khi cần. Nếu không có action hoặc một cơ chế khác yêu cầu materialize dữ liệu, kế hoạch có thể không bao giờ được chạy trên toàn bộ dữ liệu.

Lazy evaluation không có nghĩa mọi lời gọi API hoàn toàn không làm I/O. Tạo DataFrame từ nguồn có thể cần metadata hoặc suy schema, và một số thao tác hỗ trợ có thể phát sinh công việc riêng. Khi thấy job trước action mà mình chú ý, cần kiểm tra call site và hoạt động chuẩn bị, không kết luận Spark vi phạm mô hình chỉ từ vị trí dòng code.

### 3.2 Action yêu cầu một kết quả hoặc tác động

Những thao tác như collect, count hoặc ghi dữ liệu yêu cầu thực hiện tính toán. Tùy API và kế hoạch, một action có thể dẫn tới một hoặc nhiều job. Trường hợp không cần tính phân tán, dữ liệu đã có hoặc tối ưu metadata còn có thể khiến quan sát khác với ví dụ RDD đơn giản.

Vì vậy câu “một action luôn bằng một job” chỉ là một giản lược không đủ dùng cho mọi DataFrame/SQL. Ví dụ các bước broadcast, AQE, thăm dò partition hoặc công việc hỗ trợ có thể tạo nhiều đơn vị lập lịch. Phải nối action/SQL execution với những job thực tế của lần chạy.

Một transformation không tự đồng nghĩa một stage. Một action cũng không tự đồng nghĩa một application. Đây là hai nhầm lẫn nên loại bỏ trước khi đếm bất cứ thứ gì.

### 3.3 Đừng dùng action chỉ để xem kế hoạch

`collect()` đưa toàn bộ kết quả của đối tượng được thu về driver. Nó phù hợp với kết quả nhỏ đã biết trong fixture; dùng nó trên dữ liệu lớn có thể làm driver quá tải. `show()` hoặc `take()` giới hạn kết quả hiển thị, nhưng cách thực hiện và số job của chúng vẫn phụ thuộc API/kế hoạch, không phải một bản sao thu nhỏ chắc chắn của collect.

Để hiểu DataFrame/SQL, hãy xem kế hoạch bằng công cụ như explain theo mục tiêu trước khi ép materialize. Kế hoạch giúp đặt giả thuyết về Exchange và operator, còn UI/event log sau thực thi xác nhận điều đã xảy ra. Không tạo một loạt count/collect để “đo không tốn gì”: mỗi action có thể làm thêm công việc.

## 4. Stage là miền thực thi của các phụ thuộc

### 4.1 Narrow dependency cho phép pipeline

Trong một chuỗi RDD thông thường, filter và map có thể xử lý dữ liệu trong cùng partition mà không cần gom dữ liệu từ nhiều partition khác. Một task có thể đọc từng phần tử, lọc rồi biến đổi trong cùng pipeline. Không cần tạo một stage filter rồi một stage map chỉ vì có hai dòng code.

Một task xử lý partition rỗng vẫn có thể là task hợp lệ của stage. Ví dụ filter loại hết dữ liệu ở partition đó, task vẫn đã được lập lịch và hoàn tất để xác nhận kết quả rỗng. Số dòng đầu ra bằng 0 không có nghĩa scheduler không cần một đơn vị xử lý.

Không phải mọi phép hẹp đều là một hàm map; quan trọng là quan hệ phụ thuộc giữa partition của dữ liệu con và dữ liệu cha. Tối ưu DataFrame/SQL còn có thể gộp, đổi thứ tự hoặc bỏ phép tính theo ngữ nghĩa hợp lệ.

### 4.2 Shuffle thay đổi cách phân bố dữ liệu

Khi phải gom cùng khóa từ nhiều partition về cùng miền xử lý, Spark cần phân phối lại dữ liệu. Với một reduceByKey cần shuffle, phía trước tạo dữ liệu shuffle, phía sau đọc các phần cần thiết để tổng hợp.

Shuffle thường là ranh giới quan trọng để DAGScheduler chia stage trong mô hình RDD. Nhưng không thể đếm mọi `groupBy`, `join` hoặc `repartition` trong mã rồi cộng một stage một cách máy móc: partitioner sẵn có, chiến lược join, Exchange reuse và tối ưu SQL có thể thay đổi công việc thực tế.

Một join broadcast có cách thực hiện khác join shuffle hai phía. Một aggregation có partial aggregate và final aggregate không tự nghĩa là hai job. Cần đọc physical plan và kế hoạch lập lịch tương ứng, không chỉ tên toán tử nghiệp vụ.

### 4.3 Stage không phải một transaction nghiệp vụ

Stage thành công nói rằng phần công việc tính toán của stage đã đạt trạng thái được scheduler chấp nhận. Nó không tự chứng minh dữ liệu đạt test nghiệp vụ hoặc một bộ bảng đã được công bố nguyên tử.

Một pipeline có thể cần các bước validation, commit output, cập nhật catalog và công bố. Những bước đó không luôn tương ứng một-một với stage. Khi điều tra thời gian hoặc lỗi ghi, cần xem cả phase ngoài task computation nếu sink/runtime có chúng.
## 5. Ví dụ xuyên suốt: từ tám đơn hàng đến hai nhóm vùng

### 5.1 Dữ liệu và hạt kết quả

Fixture **S71** là một snapshot học tập cố định có tám đơn hàng. Mỗi order_id xuất hiện một lần, không có null ở các cột dùng trong bài. `net_amount` là số nguyên theo **training_amount_unit**, không phải một đồng tiền thực. Region chỉ có N và S; đây là ký hiệu vùng của bài, không phải một dữ liệu địa lý sản xuất.

Bài không có thông tin thuế, hoàn tiền, giao hàng hoặc thanh toán. Chỉ số tổng net không được tự diễn giải thành doanh thu kế toán. Mục tiêu tính toán là giữ COMPLETED, rồi tính tổng net và số đơn theo region.

Bốn partition đầu vào của fixture được quy định như sau:

| Partition | Order | Region | Status | Net |
|---|---|---|---|---:|
| P0 | O1101 | N | COMPLETED | 100 |
| P0 | O1104 | N | COMPLETED | 60 |
| P1 | O1102 | S | COMPLETED | 80 |
| P1 | O1106 | S | COMPLETED | 70 |
| P2 | O1103 | N | CANCELLED | 50 |
| P2 | O1105 | S | OPEN | 40 |
| P3 | O1107 | N | COMPLETED | 90 |
| P3 | O1108 | S | COMPLETED | 30 |

Tổng cả tám dòng là 520, nhưng hai dòng không COMPLETED bị loại. Sáu đơn được giữ có tổng net 430. Kết quả mong đợi:

| Region | Tổng net | Số đơn COMPLETED |
|---|---:|---:|
| N | 250 | 3 |
| S | 180 | 3 |

Hạt đầu vào là một dòng mỗi đơn; hạt đầu ra là một dòng mỗi vùng. “Số dòng” ở hai vị trí này không có cùng ý nghĩa khi đối chiếu task hoặc tiến độ.

### 5.2 RDD để nhìn ranh giới thực thi rõ hơn

Đoạn PySpark sau chỉ minh họa trong một application thử nghiệm có sẵn SparkContext `sc`, chưa chạy. Nó tạo bốn phần dữ liệu như fixture và dùng đúng hai partition sau shuffle. Hai khóa được điều hướng tường minh để không dựa vào một giả định về hash mặc định:

```python
partition_rows = [
    [
        ("O1101", "N", "COMPLETED", 100),
        ("O1104", "N", "COMPLETED", 60),
    ],
    [
        ("O1102", "S", "COMPLETED", 80),
        ("O1106", "S", "COMPLETED", 70),
    ],
    [
        ("O1103", "N", "CANCELLED", 50),
        ("O1105", "S", "OPEN", 40),
    ],
    [
        ("O1107", "N", "COMPLETED", 90),
        ("O1108", "S", "COMPLETED", 30),
    ],
]

orders = sc.parallelize(partition_rows, 4).flatMap(lambda batch: batch)
selected = orders.filter(lambda row: row[2] == "COMPLETED")
pairs = selected.map(lambda row: (row[1], (row[3], 1)))


def add_totals(left, right):
    return (left[0] + right[0], left[1] + right[1])


def region_partition(region):
    return 0 if region == "N" else 1


grouped = pairs.reduceByKey(
    add_totals,
    numPartitions=2,
    partitionFunc=region_partition,
)

result = grouped.collect()
```

`region_partition` chỉ phù hợp miền khóa N/S đã cho. Không dùng cách “mọi khóa khác vào 1” như một chiến lược phân vùng cân bằng cho dữ liệu thực mà chưa đánh giá phân phối và miền giá trị.

API [RDD.reduceByKey](https://spark.apache.org/docs/3.5.6/api/python/reference/api/pyspark.RDD.reduceByKey.html) cho phép chỉ định số partition và hàm partition; nó cũng hỗ trợ kết hợp cục bộ trước khi dữ liệu được gom theo khóa. Ở fixture, cộng cặp `(net, count)` có tính kết hợp và giao hoán trên các số nguyên nhỏ đã cho, nên thích hợp với cách giảm như vậy. Một phép toán không có các tính chất cần thiết có thể cho kết quả phụ thuộc thứ tự; đó là vấn đề logic, không sửa được bằng đổi số executor.

Sau collect, kết quả chứa hai cặp tương đương:

```text
("N", (250, 3))
("S", (180, 3))
```

Không coi thứ tự liệt kê này là một cam kết sort toàn cục của Spark. Nếu sắp xếp danh sách nhỏ đã collect bằng Python tại driver, đó là một thao tác cục bộ, không phải một job Spark mới. Nếu dùng một phép sort phân tán trước collect, kế hoạch có thể có thêm công việc và không còn là ví dụ một shuffle dưới đây.

### 5.3 Giả định để đếm công việc trong lần action đầu

Bài xét đúng lần `grouped.collect()` đầu tiên của lineage này với các điều kiện:

- Bốn partition P0–P3 được tạo như đã cho, không có công việc phụ khác cần tính vào ví dụ.
- Có một shuffle mới do reduceByKey, với hai partition đích Q0 và Q1.
- Không có cache hoặc shuffle output sẵn để bỏ qua công việc của ví dụ.
- Không có retry, executor mất, stage chạy lại hoặc speculative execution.
- Dữ liệu và cấu hình không đổi trong lúc chạy; không có SQL/AQE tham gia ví dụ RDD này.

Theo kế hoạch RDD đơn giản đó, action tạo một job có hai stage cần thực thi: phía shuffle map có bốn task; phía kết quả có hai task. Tổng là sáu logical task và, do không thử lại, cũng là sáu task attempt.

Những con số này là kết quả suy luận từ điều kiện bài, không phải ảnh chụp UI hoặc log đã quan sát. Thay điều kiện sẽ phải đánh giá lại, đặc biệt khi chuyển sang DataFrame/SQL, dùng dữ liệu đã có hoặc thêm action.

### 5.4 Stage trước shuffle

Stage phía trước thực hiện chuỗi đọc partition học tập, flatMap, filter, map và kết hợp cục bộ khi chuẩn bị shuffle. Nó không chia một task cho từng hàm trong chuỗi.

| Task logic | Partition đầu vào | Dòng đọc | Dòng qua filter | Giá trị kết hợp cục bộ theo vùng |
|---|---|---:|---:|---|
| M0 | P0 | 2 | 2 | N → (160, 2) |
| M1 | P1 | 2 | 2 | S → (150, 2) |
| M2 | P2 | 2 | 0 | Không có giá trị qua filter |
| M3 | P3 | 2 | 2 | N → (90, 1), S → (30, 1) |

M2 vẫn là một task của stage dù filter loại cả hai dòng. Không được giảm số task phía map từ 4 xuống 3 chỉ vì một partition cho đầu ra rỗng.

Với phép kết hợp của fixture, có bốn bản ghi tổng hợp logic cần được chuyển tới bên reduce: một từ P0, một từ P1 và hai từ P3. Đây không phải số file shuffle vật lý hoặc số packet mạng. Số byte phụ thuộc serialization, metadata và implementation, chưa được cung cấp để tính trong bài.

### 5.5 Stage sau shuffle

Hàm partition của ví dụ đưa N về Q0 và S về Q1:

| Task logic | Partition đích | Giá trị cần tổng hợp | Kết quả |
|---|---|---|---|
| R0 | Q0 | N: (160,2) và (90,1) | N: (250,3) |
| R1 | Q1 | S: (150,2) và (30,1) | S: (180,3) |

Hai task không phải “mỗi task một executor cố định”. Chúng được scheduler gán vào executor đủ điều kiện và tài nguyên ở thời điểm chạy. Nếu chỉ có một slot phù hợp, chúng có thể chạy lần lượt; nếu có hai slot, chúng có thể chạy đồng thời.

```mermaid
flowchart LR
    P0["P0: 2 dòng"] --> M0["M0: N 160 / count 2"]
    P1["P1: 2 dòng"] --> M1["M1: S 150 / count 2"]
    P2["P2: 2 dòng"] --> M2["M2: lọc hết"]
    P3["P3: 2 dòng"] --> M3["M3: N 90, S 30"]
    M0 --> Q0["Shuffle Q0: khóa N"]
    M3 --> Q0
    M1 --> Q1["Shuffle Q1: khóa S"]
    M3 --> Q1
    Q0 --> R0["R0: N 250 / count 3"]
    Q1 --> R1["R1: S 180 / count 3"]
    R0 --> D["Driver nhận hai nhóm"]
    R1 --> D
```

Sơ đồ không vẽ M2 tạo dữ liệu cho reducer vì nó không có dòng được giữ. Điều đó không làm biến mất task M2 hoặc nghĩa vụ hoàn tất partition phía trước.

## 6. Task gắn với partition của một stage

### 6.1 Một task có thể xử lý nhiều dòng

Một partition thực có thể chứa hàng triệu dòng. Task xử lý partition đó theo pipeline của stage, không tạo hàng triệu task riêng cho mỗi dòng. Ngược lại, có nhiều partition hơn số dòng được giữ vẫn có thể tạo nhiều task rỗng hoặc rất nhỏ.

Trong fixture, sáu task và sáu đơn COMPLETED tình cờ có cùng số 6. Hai đại lượng có nguyên nhân khác nhau: 4 + 2 task đến từ partition trước/sau shuffle; sáu đơn đến từ điều kiện status. Nếu đổi O1103 thành COMPLETED mà giữ kế hoạch phân vùng, số dòng được giữ tăng nhưng số task theo giả định không tự tăng.

### 6.2 Số task không bằng số executor hoặc core

Giả sử application được cấp hai executor, mỗi executor có một slot task phù hợp trong ví dụ. Stage phía map vẫn có bốn task logic; chỉ tối đa hai task được chạy cùng lúc theo giả định tài nguyên đó. Các task còn lại chờ slot, tạo thành các đợt chạy.

Với task chỉ cần CPU và bỏ qua mọi ràng buộc khác, một ước lượng slot thường liên quan đến tổng executor core và số CPU mỗi task yêu cầu. Nhưng GPU, resource profile, locality, mức cấp tài nguyên và tác vụ đặc biệt có thể giới hạn thêm. Không lấy một công thức core đơn giản làm lời hứa về concurrency của mọi stage.

Có một partition phía kết quả thì một logical task thông thường không tự được chia cho mười executor chỉ vì chúng đang rảnh. Muốn thay cách chia công việc cần kế hoạch partition/operator phù hợp; thêm executor đơn thuần không phá được một partition quá lớn.

### 6.3 Một file không tự là một task

Khi đọc nguồn file, Spark có thể chia một file thành nhiều phần đọc hoặc gom nhiều file nhỏ vào một partition theo khả năng nguồn, định dạng và cấu hình. Một source partition cũng không phải một partition nghiệp vụ trên đường dẫn như `date=...` theo nghĩa một-một bắt buộc.

Vì vậy không đếm file trong bucket rồi coi đó là số task thực thi. Cần xem kế hoạch scan và số partition/task của stage tương ứng. Fixture dùng partition tường minh để tách câu hỏi này khỏi bài toán lập kế hoạch đọc file.

## 7. Thời gian thực và tổng thời gian task

Ví dụ thời gian độc lập dưới đây giữ sáu task của fixture, có hai slot cố định, không retry, không overhead và stage sau chỉ bắt đầu khi stage trước hoàn tất. Thời gian là số giây học tập đã được cho trước, không phải số đo từ dữ liệu tám dòng.

| Task | Slot trong lịch giả định | Bắt đầu | Kết thúc | Thời gian chạy |
|---|---|---:|---:|---:|
| M0 | E1 | 0 | 4 | 4 |
| M1 | E2 | 0 | 6 | 6 |
| M2 | E1 | 4 | 7 | 3 |
| M3 | E2 | 6 | 11 | 5 |
| R0 | E1 | 11 | 19 | 8 |
| R1 | E2 | 11 | 13 | 2 |

Stage phía map kéo dài từ 0 đến 11, không phải 4 + 6 + 3 + 5 = 18 giây thời gian thực. Stage kết quả kéo dài từ 11 đến 19. Tổng thời gian thực của lịch là 19 giây; tổng thời gian chạy các task là 28 task-seconds.

Các thời gian task chồng nhau nên hai số không bằng nhau. Chúng cũng không tự là CPU time: task có thể chờ I/O hoặc shuffle. Trong ứng dụng thật còn có scheduling, serialization, lập kế hoạch, chờ tài nguyên và commit output làm thời gian đầu-cuối khác các tổng rút gọn này.

M2 không có dòng đầu ra vẫn tốn 3 giây theo lịch giả định; có thể tốn đọc/lọc hoặc overhead. Không được lấy thời gian 3 giây này để suy ra một tốc độ đọc thật của Spark, vì bài không cung cấp số byte hay môi trường đo.

R0 chậm hơn R1 làm stage kéo đến giây 19. Cần điều tra phân phối dữ liệu, lượng đọc, code, locality, GC và môi trường trước khi kết luận skew. Trong fixture kết quả nghiệp vụ chỉ có hai vùng, nhưng thời gian được cho độc lập để luyện đọc lịch, không để chứng minh một nguyên nhân hiệu năng cụ thể.
## 8. Logical task, task attempt và stage attempt

### 8.1 Một công việc có thể phải thử nhiều lần

Logical task đại diện phần công việc cần xử lý cho một partition trong stage. Task attempt là một lần thực thi cụ thể của phần việc đó. Nếu một attempt lỗi, scheduler có thể thử lại theo chính sách và điều kiện của runtime; partition không tự trở thành một nhóm dữ liệu nghiệp vụ mới vì phải tính thêm lần nữa.

Xét một biến thể độc lập của fixture: M1 lỗi một lần trước khi hoàn tất, sau đó được thử lại và thành công; mọi task khác thành công ngay lần đầu, không có stage chạy lại và không có speculation.

| Task logic | Số attempt trong biến thể |
|---|---:|
| M0 | 1 |
| M1 | 2 |
| M2 | 1 |
| M3 | 1 |
| R0 | 1 |
| R1 | 1 |

Vẫn có sáu logical task, nhưng có bảy task attempt. Nếu dữ liệu nguồn và phép tính thuần giữ ổn định, kết quả nghiệp vụ vẫn phải là N 250/count 3 và S 180/count 3, không tăng tổng vì M1 được tính hai lần.

Các ID/attempt cụ thể do scheduler cấp, không được suy bằng vị trí hàng trong bảng. Khi lưu bằng chứng, cần đủ application/attempt, stage/attempt và task index/attempt tương ứng để không trộn hai lần chạy khác nhau có cùng số ID cục bộ.

### 8.2 Speculation không phải một partition bổ sung

Một runtime có thể chạy thêm một attempt cho một task bị đánh giá là chậm theo cấu hình speculative execution. Đây là những attempt tranh hoàn tất cùng một phần việc logic; không phải hai partition độc lập cần cộng hai lần vào dữ liệu đầu ra.

Task attempt kết thúc với nhãn bị hủy do attempt khác đã được chấp nhận có thể khác với một lỗi làm cả job thất bại. Muốn diễn giải cần xem lý do kết thúc và trạng thái job/stage liên quan, không chỉ đếm mọi attempt không success là một sự cố dữ liệu.

Speculation giúp một số dạng task chậm do máy/điều kiện thực thi, nhưng không tự chia một key quá lớn thành nhiều phần hợp lệ. Nếu cùng partition có công việc quá nặng một cách xác định, một attempt thứ hai có thể tiếp tục làm công việc nặng tương tự và tốn thêm tài nguyên.

### 8.3 Stage attempt là một cấp khác

Một stage có thể cần chạy lại khi dữ liệu shuffle cần thiết không còn dùng được hoặc khi xảy ra lỗi làm scheduler phải khôi phục một phần phụ thuộc. Khi đọc UI/log, stage ID và stage attempt giúp phân biệt những lần thực thi của cùng stage logic.

Không mặc định mỗi lỗi fetch làm chạy lại toàn application; cũng không mặc định chỉ đúng một task downstream phải thử lại. Phạm vi phục hồi phụ thuộc dữ liệu đã mất, shuffle output còn dùng được và quyết định scheduler. Cần event/log của sự cố để nói chính xác.

Nếu stage có bốn partition nhưng sau nhiều lần khôi phục xuất hiện hơn bốn task attempt trong thống kê, không vội kết luận số partition bị thay đổi. Trước hết kiểm tra attempt, task bị hủy, stage được thử lại và kế hoạch có thay đổi hay không.

### 8.4 Retry không bảo đảm tác dụng phụ bên ngoài chỉ xảy ra một lần

Spark có thể tính lại một partition. Nếu code trong map/foreach gọi API, gửi email hoặc insert không chống trùng vào một hệ thống ngoài, việc lặp có thể tạo tác động nhiều lần, ngay cả khi kết quả tính toán cuối chỉ chấp nhận một task attempt.

Các sink và giao thức commit có cơ chế riêng; không lấy khả năng phục hồi tính toán của Spark làm bảo đảm exactly-once chung cho mọi hàm người dùng. Khi thiết kế ghi bên ngoài, cần khóa nghiệp vụ/request ID, idempotence hoặc transaction/commit protocol phù hợp với sink và đường retry.

Bài không thực hiện side effect nào. Ví dụ collect chỉ thu hai nhóm nhỏ về driver; nó không chứng minh một pipeline ghi production đã được công bố hay đạt mọi điều kiện chất lượng.

## 9. Tái sử dụng dữ liệu và stage giữa các job

### 9.1 Biến Python không phải cache vật lý

Gán `grouped = ...` giữ một đối tượng mô tả tính toán trong chương trình. Nó không tự giữ toàn bộ partition kết quả trong bộ nhớ executor sau mỗi action.

Nếu gọi action khác, Spark có thể phải thực hiện lại công việc cần thiết. Tuy nhiên, câu “không cache thì mọi stage chắc chắn chạy lại từ đầu” cũng quá mạnh: shuffle output vẫn còn và phù hợp có thể được tái sử dụng, nên một stage phụ thuộc được tham chiếu nhưng không cần thực thi lại trong job mới.

Đây là một lý do quan hệ job-stage không luôn là cây thuần túy. Một job mới có thể sử dụng dữ liệu từ một stage đã được vật chất hóa trước đó; số stage được nhắc đến không tự bằng số stage vừa chạy mới.

### 9.2 Persist đánh dấu dữ liệu cần giữ khi được tính

Ví dụ độc lập, chưa thực thi:

```python
from pyspark import StorageLevel

reused = selected.persist(StorageLevel.MEMORY_AND_DISK)
completed_count = reused.count()
regional = reused.map(lambda row: (row[1], (row[3], 1))).reduceByKey(
    add_totals,
    numPartitions=2,
    partitionFunc=region_partition,
)
regional_result = regional.collect()
reused.unpersist()
```

Gọi persist không tự chứng minh dữ liệu đã được tính và lưu hết. Các partition được giữ khi được materialize; mức dùng lại còn phụ thuộc storage level và block thực sự còn dùng được. Tài liệu API [RDD.persist](https://spark.apache.org/docs/3.5.6/api/python/reference/api/pyspark.RDD.persist.html) mô tả việc giữ dữ liệu để dùng lại sau khi được tính.

Ở ví dụ, count trên selected cần kết quả đếm 6; collect trên regional cần hai nhóm tổng hợp. Đây là hai yêu cầu tính toán khác nhau. Cache có thể giúp yêu cầu sau đọc dữ liệu đã giữ thay vì đọc/lọc nguồn lại, nhưng không biến hai action thành một action duy nhất và không tự loại shuffle để gom vùng nếu vẫn cần phân bố lại khóa.

Nếu một action chỉ chạm một phần dữ liệu, không được mặc định mọi partition đã được cache. Nếu executor/block bị mất hoặc dữ liệu bị evict, một phần lineage có thể được tính lại. Unpersist giải phóng yêu cầu giữ dữ liệu tương ứng, không có nghĩa dừng toàn application.

### 9.3 Cache không là nơi lưu trữ đầu ra lâu dài mặc định

Dữ liệu được cache của application không tự trở thành bảng lakehouse đã commit, không tự có schema contract với consumer và không mặc nhiên được application khác dùng như cùng một cache. Nếu cần chia sẻ/giữ lâu, cần một lớp lưu và giao thức phù hợp.

Checkpoint, cache và output table có mục tiêu khác nhau. Checkpoint có thể phục vụ cắt lineage theo cấu hình/cơ chế tương ứng; cache phục vụ dùng lại tính toán; output phục vụ hợp đồng dữ liệu. Không đổi một lệnh persist thành bằng chứng pipeline đã ghi thành công dữ liệu nghiệp vụ.

## 10. Từ RDD sang DataFrame và SQL

### 10.1 Cùng kết quả nghiệp vụ, kế hoạch có thể khác

RDD của fixture cho thấy ranh giới partition/shuffle rõ ràng. Trong pipeline thực tế, DataFrame/SQL thường thuận tiện hơn vì engine có thể tối ưu theo schema và biểu thức. Không nên chuyển mọi công việc sang RDD chỉ để số stage dễ đếm.

Ví dụ DataFrame độc lập dưới đây dùng cùng tám dòng của S71 và schema rõ ràng, chưa thực thi. Nó giả định đã có SparkSession `spark` phù hợp. Việc tạo DataFrame không có mục tiêu giữ đúng partition đầu vào như ví dụ RDD trước.

```python
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    LongType,
)

schema = StructType([
    StructField("order_id", StringType(), False),
    StructField("region", StringType(), False),
    StructField("status", StringType(), False),
    StructField("net_amount", LongType(), False),
])

rows = [row for batch in partition_rows for row in batch]
orders_df = spark.createDataFrame(rows, schema=schema)
summary_df = (
    orders_df
    .where(F.col("status") == F.lit("COMPLETED"))
    .groupBy("region")
    .agg(
        F.sum("net_amount").alias("completed_net_amount"),
        F.count(F.lit(1)).alias("completed_order_count"),
    )
)

summary_df.explain(mode="formatted")
result_df = summary_df.collect()
```

Kết quả nghiệp vụ cần tương đương N 250/count 3 và S 180/count 3. Không chép nguyên kết luận “một job, hai stage, sáu task” từ RDD sang đoạn này: số partition scan, physical plan, AQE và những công việc thực tế khác chưa được khóa cùng giả định.

`explain` hỗ trợ xem kế hoạch, không thực thi toàn bộ query để tạo cùng loại bằng chứng với collect. Tài liệu [DataFrame.explain](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.explain.html) mô tả các dạng kế hoạch có thể in. Thực thi vẫn cần kiểm tra kết quả và các ID/job liên quan nếu mục tiêu là điều tra thực tế.

### 10.2 Logical plan không phải stage DAG

Logical plan biểu diễn ý nghĩa các phép toán. Physical plan chọn cách thực thi như scan, filter, aggregate, sort, exchange hoặc join cụ thể. Scheduler tiếp tục lập công việc thực tế theo các phụ thuộc và dữ liệu cần dùng.

Một kế hoạch tổng hợp thường gặp có thể được minh họa ở mức ý tưởng:

```text
Scan nguồn
  -> Filter status = COMPLETED
  -> Partial aggregate theo region
  -> Exchange phân phối theo region
  -> Final aggregate theo region
  -> Trả kết quả nhỏ về driver
```

Đây không phải output explain đã thu từ đoạn code, và không cam kết tên node/chi tiết của mọi phiên bản. Nó giúp đặt câu hỏi: phép nào đang xử lý cục bộ, phép nào cần Exchange và dữ liệu đã có phân bố phù hợp chưa?

Một operator SQL có thể chạy trong cùng pipeline với operator khác; một operator có thể liên hệ nhiều task trên nhiều partition. Đếm operator không cho số task. Các ký hiệu whole-stage codegen hoặc số nhóm codegen trong explain cũng không phải stage ID của DAGScheduler.

### 10.3 Exchange và query stage của AQE cần đọc đúng cấp

Exchange trong physical plan biểu diễn nhu cầu phân phối/broadcast theo cách được chọn. Shuffle exchange thường liên quan ranh giới công việc giữa phần sinh và phần đọc shuffle. Broadcast có công việc xây/phát dữ liệu riêng; không đồng nhất mọi Exchange với cùng một loại stage/task.

AQE dùng thống kê runtime để điều chỉnh một số lựa chọn, chẳng hạn cách gom partition sau shuffle hoặc chiến lược join, tùy tính năng và cấu hình. Kế hoạch cuối và số task ở một phần downstream có thể khác dự kiến ban đầu. Tài liệu [Spark SQL Performance Tuning](https://spark.apache.org/docs/3.5.6/sql-performance-tuning.html) mô tả các nhóm tối ưu thích ứng đó.

Từ “query stage” trong AQE là một khái niệm ở lớp SQL execution, không nên lấy mọi query stage ID thay cho stage ID mà Jobs/Stages UI dùng. Khi nối bằng chứng cần đúng liên kết của runtime, không ghép hai số giống nhau rồi cho rằng chúng là cùng tài nguyên.

Đặt `spark.sql.shuffle.partitions` là một giá trị ban đầu không đủ để cam kết mọi stage của query có đúng ngần ấy task. Scan stage có partition riêng; AQE hoặc operator khác có thể làm phạm vi thực thi thay đổi. Cũng không áp cấu hình SQL này như số partition của `RDD.reduceByKey` mà ví dụ đã đặt qua tham số riêng.

### 10.4 Một SQL execution có thể liên quan nhiều job

Một yêu cầu SQL/DataFrame có thể cần công việc cho broadcast, subquery, các phần query thích ứng hoặc những yêu cầu hỗ trợ khác. Số job không được suy chỉ từ số dấu chấm phẩy hoặc số lần viết `spark.sql(...)` trong chương trình.

Với UI thực tế, bắt đầu từ SQL execution của action muốn điều tra rồi theo các job/stage được liên kết. Nếu một application có nhiều query đồng thời, cộng toàn bộ Jobs tab có thể trộn những công việc không thuộc action đang xét.

Không phải mọi job đều nhất thiết có một SQL execution tương ứng: RDD action như fixture có thể được đọc từ Jobs/Stages mà không có một SQL plan của DataFrame. Một external orchestrator task cũng có thể bao nhiều SQL execution trong cùng application.

## 11. Đọc Spark UI theo một chuỗi câu hỏi

Spark UI có các trang Jobs, Stages, Executors và SQL khi phù hợp với loại công việc. Trang job liên kết stage; stage detail hỗ trợ xem task và chỉ số; SQL view hỗ trợ nối kế hoạch query với công việc bên dưới. Những thông tin cơ bản này được mô tả trong [Spark Web UI](https://spark.apache.org/docs/3.5.6/web-ui.html).

### 11.1 Bước đầu: xác định đúng application và request

Ghi application ID, phiên bản/runtime, thời điểm, revision và snapshot đầu vào nếu có. Nếu external scheduler đã retry bằng cách submit lại chương trình, có thể đó là application mới, không phải một task attempt bên trong application cũ.

Với một notebook còn sống lâu, hãy tìm action/call site hoặc mô tả công việc của đúng lần thực hiện. Job ID là ID trong phạm vi application tương ứng; cùng job ID ở một application khác không chứng minh cùng dữ liệu hay cùng code.

Bắt đầu bằng câu hỏi cụ thể như “action tổng hợp S71 của request X chậm ở đâu?” giúp tránh gộp một action count chẩn đoán hoặc query của người khác vào cùng một phép đo.

### 11.2 Theo job đến stage đang cản đường hoàn tất

Xác định các stage phải hoàn thành để job trả kết quả, stage nào đang chờ, đã thành công, được dùng lại hoặc gặp lỗi. Đọc DAG và timeline cùng nhau: sơ đồ phụ thuộc không cho biết một stage đã chờ tài nguyên bao lâu.

Nếu thấy stage hiển thị skipped trong một ngữ cảnh tái sử dụng, cần kiểm tra lý do và dữ liệu đã có. Không áp cách hiểu “skipped nghĩa dữ liệu chưa có” từ một công cụ điều phối khác lên mọi trạng thái UI Spark. Ngược lại, thiếu thông tin do log bị rút gọn cũng không được coi là thành công.

### 11.3 Trong stage, so các task cùng loại

Với các task của cùng stage attempt, so phân phối thời gian, input, shuffle read/write, spill, GC và scheduler delay khi runtime có số đo thích hợp. Một task cuối kéo dài có thể liên quan partition lớn, dữ liệu lệch, tài nguyên, locality hoặc code; cần số đo để phân biệt.

Task pending do thiếu slot khác task running nhưng chờ dữ liệu. Thêm executor có thể giúp trường hợp nhiều task đang đợi tài nguyên, nhưng không tự xử lý một key nóng hoặc API bên ngoài bị nghẽn. Nếu chỉ có một task còn lại, xem partition và công việc của nó trước khi tăng hàng loạt executor.

### 11.4 Nối attempt về executor và lỗi gốc

Khi nhiều task trên cùng executor lỗi gần nhau, có thể cần xem tình trạng executor/node hoặc mất kết nối. Khi cùng partition lỗi ở nhiều executor với cùng message, có thể có dữ liệu/code gây lỗi xác định. Đây là các giả thuyết điều tra, chưa phải kết luận chỉ từ một biểu hiện.

Giữ message và stack trace đủ ngữ cảnh, nhưng không chỉ đọc dòng exception cuối cùng ở driver. Nó có thể là lỗi tổng hợp sau nhiều task attempt. Cần tìm attempt/query phase đầu gây vấn đề và dữ liệu/phụ thuộc liên quan.

### 11.5 Kiểm tra đầu ra riêng với kiểm tra tiến độ

Một job hoàn tất không tự xác nhận net đúng 430 hoặc sáu đơn COMPLETED. Với fixture, phải đối chiếu hai nhóm, tổng và count theo yêu cầu. Với pipeline ghi, còn phải xác minh commit và trạng thái consumer theo cơ chế sink.

Sáu task success cũng không chứng minh một system downstream đã nhận dữ liệu đúng một lần. Các cấp tiến độ tính toán và hợp đồng sản phẩm cần bằng chứng riêng, dù có thể được liên kết trong cùng hồ sơ vận hành.
## 12. Giữ bằng chứng sau khi application kết thúc

### 12.1 UI đang chạy và lịch sử là hai nguồn khác nhau

Nếu chỉ xem UI của driver lúc application còn sống, sau khi chương trình dừng có thể không còn cùng endpoint để điều tra. Event log và History Server hỗ trợ đọc lại thông tin thực thi khi đã được cấu hình và giữ đúng dữ liệu. Hướng dẫn [Monitoring and Instrumentation](https://spark.apache.org/docs/3.5.6/monitoring.html) mô tả các cơ chế này.

Ví dụ cấu hình ở mức ý tưởng, chưa được áp dụng:

```text
spark.eventLog.enabled true
spark.eventLog.dir hdfs://training-namenode/shared/spark-events
```

Địa chỉ là ví dụ học tập, không phải một storage đã tồn tại trong môi trường người học. Cần cấu hình quyền ghi/đọc và nơi History Server lấy log theo deployment thực tế. Bật log sau khi một application đã mất bằng chứng không tự tạo lại toàn bộ lịch sử trước đó.

Log có thể bị giữ thiếu, compact hoặc hết retention. Một trang history không có mục nào đó chưa đủ chứng minh công việc chưa từng xảy ra; phải hiểu phạm vi dữ liệu được lưu. Nội dung log cũng có thể chứa SQL, đường dẫn và metadata cần quyền phù hợp.

### 12.2 Dữ liệu tối thiểu để ghép bằng chứng

Một hồ sơ thực thi do hệ thống điều phối tự quản lý có thể gồm:

| Trường | Mục đích |
|---|---|
| External pipeline/run/task attempt | Nối yêu cầu nghiệp vụ với một lần khởi chạy |
| Application ID và application attempt nếu có | Chọn đúng chương trình và lần khởi động |
| Runtime, revision và cấu hình liên quan | Tái hiện điều kiện lập kế hoạch/thực thi |
| Input snapshot/cutoff | Biết dữ liệu nào đã được yêu cầu xử lý |
| Action/query description hoặc SQL execution ID | Khoanh phạm vi công việc cần điều tra |
| Job IDs, stage IDs/attempts | Theo phụ thuộc và trạng thái lập lịch |
| Task index/attempt, executor/query log | Điều tra thử lại hoặc nút thắt cụ thể |
| Output/version và validation | Nối tính toán với trạng thái dữ liệu được chấp nhận |

Đây không phải schema artifact bắt buộc của Spark, mà là một thiết kế liên kết ngữ cảnh. Nhiều hệ thống có ID riêng của dịch vụ; cần giữ mapping thực tế thay vì đổi tên một ID rồi giả rằng nó tương đương application ID.

Nếu orchestrator submit lại một application mới để retry, cần giữ quan hệ giữa hai application. Không cộng mọi task của cả hai rồi gọi là số partition của một lần xử lý. Có thể tính tổng tài nguyên đã tiêu qua các attempt, nhưng phải đặt tên và mẫu số đúng mục tiêu.

## 13. Nhiều job trong cùng một application

### 13.1 Nhiều action không nhất thiết chạy tuần tự tuyệt đối

Trong một luồng chương trình đồng bộ thông thường, action thứ nhất có thể chặn cho đến khi nhận kết quả rồi code mới gọi action thứ hai. Nhưng một application phục vụ nhiều yêu cầu hoặc dùng các luồng/API tương ứng có thể có nhiều job được submit đồng thời.

Cơ chế xếp lịch trong application và cơ chế cấp tài nguyên giữa application là hai tầng khác nhau. Hướng dẫn [Spark Job Scheduling](https://spark.apache.org/docs/3.5.6/job-scheduling.html) mô tả chúng, gồm các lựa chọn scheduler/pool theo cấu hình và cách gọi API.

Không mặc định hai job đang active có tổng task chạy bằng hai lần số slot của application. Chúng chia tài nguyên đã được cấp và phải tuân phụ thuộc/locality/resource requirement. Có thể một job chờ trong khi job kia sử dụng phần lớn tài nguyên.

### 13.2 Phụ thuộc tính toán không thay thế điều phối dữ liệu đích

Hai job độc lập ở scheduler có thể cùng ghi một bảng hoặc path nếu chương trình yêu cầu như vậy. Scheduler có thể điều phối task tính toán mà không tự cung cấp một chính sách nghiệp vụ cho hai writer cạnh tranh hoặc một cơ chế publish chung.

Ví dụ một job tạo kết quả mới còn job khác overwrite cùng path từ dữ liệu cũ. Dù mỗi job có stage/task hợp lệ, trạng thái đích vẫn cần được bảo vệ bởi protocol/sink phù hợp. Cần kiểm soát writer, phiên bản dữ liệu và commit/công bố ở tầng dữ liệu, không suy rằng DAG tự giải quyết mọi tranh chấp bên ngoài.

Một DataOps task hoặc một dbt model cũng có thể chứa nhiều action/job Spark. Nếu task bên ngoài thành công, cần xem nó có bao gồm kiểm tra dữ liệu/công bố hay chỉ hoàn thành lệnh thực thi. Ngược lại, một task bên ngoài retry có thể submit lại toàn bộ application, khác với một task attempt retry bên trong stage.

### 13.3 Pipeline streaming cần thêm một lớp ngữ cảnh

Một application Structured Streaming có thể sống lâu và xử lý nhiều đợt dữ liệu theo trigger/micro-batch trong chế độ tương ứng. Streaming query, batch ID, progress và checkpoint là các khái niệm bổ sung, không đồng nghĩa trực tiếp với job/stage/task.

Không dùng quy tắc “một batch chắc chắn là một job” hoặc “một job là toàn bộ stream” để đọc tiến độ. Bài tập chính của bài là batch RDD/DataFrame, chưa mô tả một hợp đồng exactly-once cho streaming source/sink. Khi sang streaming, vẫn giữ các cấp scheduler nhưng phải nối với query/batch và giao thức xử lý của đường streaming thực tế.

## 14. Từ biểu hiện chậm đến giả thuyết đúng tầng

| Biểu hiện quan sát | Giả thuyết cần kiểm tra | Không nên kết luận ngay |
|---|---|---|
| Application đã có nhưng chưa thấy task chạy | Chờ tài nguyên, khởi tạo, driver đang lập kế hoạch/metadata hoặc code chưa gọi action | Mọi executor đều hỏng |
| Nhiều task pending | Số slot, resource requirement, locality hoặc phụ thuộc | Chỉ cần tăng partition |
| Một task chạy lâu hơn phần lớn task cùng stage | Partition lớn, key nóng, I/O, code, GC hoặc executor chậm | Chắc chắn là skew |
| Shuffle read/write lớn | Phạm vi exchange, join/aggregate, dữ liệu và chiến lược kế hoạch | Mọi shuffle đều nên xóa |
| Nhiều task rất ngắn | Overhead, partition quá nhỏ hoặc nguồn nhiều file nhỏ | Luôn coalesce về một partition |
| Nhiều attempt cho cùng task | Lỗi, speculation hoặc phục hồi stage/shuffle | Nghiệp vụ có thêm dữ liệu mới |
| Job count tăng sau sửa query | Kế hoạch, action phụ, broadcast, AQE hoặc thêm yêu cầu chẩn đoán | Candidate chắc chắn chậm hơn |
| Job hoàn tất nhưng pipeline chưa xong | Commit, validation, catalog, publish hoặc bước ngoài Spark | UI đang sai vì task đã xanh |

Bảng đưa ra giả thuyết, không thay việc đọc metric/log và kiểm tra dữ liệu. Một tối ưu hợp lý phải gắn với loại công việc, tính đúng và số đo. Số job ít hơn không tự tốt hơn; một kế hoạch có thêm bước nhưng giảm lượng dữ liệu lớn có thể nhanh hơn và ngược lại.

### 14.1 Chậm ở driver khác chậm trong executor

Nếu driver dùng nhiều thời gian xử lý metadata, tạo kế hoạch hoặc thu một kết quả quá lớn, thêm executor không chắc giúp. Collect dữ liệu lớn có thể biến driver thành nút thắt dù trước đó nhiều task chạy bình thường.

Nếu executor thiếu bộ nhớ hoặc phải spill nhiều, tăng driver memory cũng không tự giải quyết phần đó. Phải đọc ở đúng process/cấp metric. Một lỗi được in ở driver có thể bắt nguồn từ executor; một task chậm có thể bị ảnh hưởng bởi nguồn hoặc network bên ngoài executor.

### 14.2 Tăng partition thay đổi phân chia công việc, không tự thay ý nghĩa dữ liệu

Thêm partition có thể tăng parallelism khả dụng hoặc giảm công việc mỗi partition, nhưng còn tăng overhead và số phần output tùy đường ghi. Giảm partition có thể giảm overhead nhưng làm một task quá nặng hoặc giảm cơ hội dùng nhiều slot.

Với aggregate theo một key rất nóng, hash partitioning thông thường vẫn đưa cùng key về một vùng reduce theo hợp đồng. Chỉ tăng số reducer không tự chia key đó thành nhiều kết quả hợp lệ rồi ghép lại đúng; cần một thiết kế xử lý/tổng hợp phù hợp nếu thật sự cần.

Fixture có hai vùng và dữ liệu nhỏ chỉ phục vụ học khái niệm. Nó không phải benchmark để chọn số partition hoặc executor cho dữ liệu production.

### 14.3 Đếm stage theo mã nguồn dễ sai ở các pipeline phân nhánh

Một job có thể cần nhiều stage upstream độc lập cùng chuẩn bị dữ liệu rồi hội tụ ở một phần downstream. Thời gian của các stage độc lập có thể chồng nhau nếu tài nguyên và scheduler cho phép; không phải mọi stage đều chạy theo một danh sách hoàn toàn nối tiếp.

Xét một **kịch bản topo độc lập** với S71: stage A và B không phụ thuộc nhau, C cần cả hai. Thời gian thực đã cho của A là 10 giây, B là 7 giây, C là 5 giây. Nếu A/B bắt đầu cùng lúc, đủ tài nguyên, không overhead và C chỉ bắt đầu khi cả hai xong, công việc kết thúc ở giây 15. Nếu A rồi B chạy nối tiếp trước C, tổng là 22 giây.

Cả hai lịch đều dùng cùng đồ thị phụ thuộc nhưng khác điều kiện tài nguyên/lập lịch. Không lấy 10 + 7 + 5 làm wall-clock bắt buộc cho mọi DAG, cũng không dùng 15 như một lời hứa nếu chưa biết có thể chạy A/B đồng thời.

## 15. Những nhầm lẫn cần sửa khi giải thích Spark

| Nhận định | Cách diễn đạt chính xác hơn |
|---|---|
| Mỗi cell notebook là một application | Cell có thể dùng lại application/session đang sống; cần application ID thực tế |
| Một chương trình Spark chỉ có một job | Một application thường có nhiều yêu cầu tính toán và job |
| Một transformation tạo một stage | Các phép có thể pipeline; stage phụ thuộc kế hoạch và ranh giới dữ liệu |
| Mỗi action luôn tạo đúng một job | Đúng với một số ví dụ đơn giản; DataFrame/SQL và công việc hỗ trợ có thể khác |
| Stage SQL codegen là stage scheduler | Cần phân biệt nhóm codegen, query stage AQE và DAGScheduler stage |
| Mỗi task xử lý một dòng | Task xử lý partition của stage, có thể nhiều hoặc không có dòng đầu ra |
| Executor bằng task | Executor là process có thể chạy nhiều task theo thời gian/slot |
| Có 100 task thì cần 100 máy | Task có thể xếp nhiều đợt trên tài nguyên hiện có |
| Task retry phải cộng thêm dữ liệu | Retry là attempt khác của cùng phần việc; side effect ngoài Spark cần protocol riêng |
| Cache đã gọi thì dữ liệu chắc chắn đã tính hết | Cần materialize và kiểm tra block dùng được; cache không tự là output bền vững |
| Mọi stage nhắc trong job đều vừa chạy mới | Có thể tham chiếu dữ liệu đã có/tái sử dụng, phải xem attempt và trạng thái thực tế |
| Job xanh nghĩa dữ liệu nghiệp vụ đúng | Cần validation và hợp đồng commit/công bố tương ứng |

## 16. Một quy trình đọc bằng chứng có thể lặp lại

### Bước 1: Chọn đơn vị đang điều tra

Xác định external request, application và action/query muốn xem. Giữ runtime, code revision và snapshot nếu biết. Không trộn các application retry hoặc các query trong notebook chỉ vì chúng dùng cùng tên ứng dụng.

### Bước 2: Đọc kế hoạch để đặt giả thuyết

Với RDD, theo lineage và partition/dependency. Với DataFrame/SQL, xem physical plan, Exchange và các thông tin adaptive nếu có. Tách điều biết chắc từ cấu hình với điều cần xác nhận khi chạy.

Không gán stage ID từ số thứ tự operator hoặc dòng code. Không dùng toàn bộ số file nguồn làm số task scan khi chưa xem phân chia đọc.

### Bước 3: Theo job và stage thực tế

Dùng UI/event log nối các ID, xác định stage nào cần chạy, đã được dùng lại hoặc gặp vấn đề. Kiểm tra timeline và điều kiện tài nguyên để hiểu công việc đang chờ hay đang tính.

Nếu số stage/task khác dự đoán, xem xét những giả định đã thay: kế hoạch tối ưu, AQE, partition đầu vào, action hỗ trợ, cache hoặc attempt. Không vội sửa code chỉ để số stage khớp một sơ đồ học tập.

### Bước 4: Điều tra task và attempt

So các task cùng stage attempt, xem distribution thời gian/dữ liệu cùng executor và lý do kết thúc. Phân biệt logical partition với tổng attempt có cả retry/speculation.

Không lấy task chạy lâu nhất làm toàn bộ critical path nếu trước nó có thời gian chờ hay những stage khác. Đọc timeline đầu-cuối cùng các chỉ số chi tiết.

### Bước 5: Xác minh kết quả và phạm vi kết luận

Đối chiếu đầu ra theo hạt/khóa/công thức hoặc test chất lượng đã xác định. Với fixture S71, cần hai vùng có count 3 và net 250/180. Với sink ngoài, cần bằng chứng commit, chống trùng hoặc công bố mà pipeline yêu cầu.

Lưu kết luận theo đúng cấp: application còn sống, job đạt, stage/task đã hoàn tất, validation đạt hoặc dữ liệu đã công bố. Không gom mọi ý nghĩa vào một chữ “done” không có phạm vi.

## 17. Bài tập tự thực hành

Các bài dùng fixture S71 và giả định tương ứng đã nêu. Không cần thực thi Python/Spark để trả lời. Những thay đổi ở từng bài là tình huống độc lập, không cộng dồn nếu đề không yêu cầu.

### Bài 1: Phân biệt cấp thực thi

Một notebook giữ application `app-training-71`, gọi hai action trên cùng session. Job thứ nhất hoàn tất, job thứ hai lỗi nhưng lỗi được xử lý và driver vẫn hoạt động.

Có đủ dữ kiện kết luận đã có hai application hoặc application đã chết không? Cần những ID/trạng thái nào để ghi báo cáo đúng cấp? Nếu orchestrator khởi chạy lại toàn chương trình ở một application mới, điều đó khác task retry bên trong application cũ thế nào?

### Bài 2: Tính dữ liệu và task của S71

Với RDD và đúng giả định lần action đầu trong bài:

1. Có bao nhiêu đơn được giữ sau filter và tổng net của chúng?
2. Kết quả theo N/S là gì?
3. Có bao nhiêu job, stage cần thực thi và logical task?
4. Vì sao P2 không có dòng đầu ra nhưng vẫn có task?
5. Có bao nhiêu bản ghi tổng hợp logic được chuyển qua shuffle sau kết hợp cục bộ trong fixture?

### Bài 3: Đổi partition sau shuffle

Giữ bốn partition đầu vào, cùng dữ liệu, cùng phép tính và lần action đầu không retry. Đổi numPartitions phía reduce từ 2 thành 3, nhưng hàm partition vẫn chỉ trả 0 cho N và 1 cho S.

Theo giả định scheduler phải xử lý cả ba partition kết quả, có bao nhiêu task ở mỗi stage và tổng cộng? Q2 có dữ liệu không? Số dòng kết quả nghiệp vụ có tăng thành ba chỉ vì có ba reducer partition không?

### Bài 4: Đếm attempt

Trong biến thể M1 lỗi một lần rồi thành công, các task khác đều thành công ngay lần đầu; không có speculation hoặc stage chạy lại.

Tính logical task và task attempt. Kết quả N/S có được nhân thêm lần nữa vì M1 chạy hai lần không? Nếu M1 tự gọi một API ngoài không chống trùng, điều gì chưa được mô hình phục hồi tính toán bảo đảm?

### Bài 5: Tính lịch với hai và bốn slot

Dùng thời gian riêng của sáu task trong bảng: M0=4, M1=6, M2=3, M3=5, R0=8, R1=2 giây. Với hai slot và lịch đã cho, thời gian thực là bao nhiêu, tổng thời gian task là bao nhiêu?

Xét một biến thể có bốn slot từ đầu, mọi task phía map bắt đầu cùng lúc, stage sau đợi stage trước hoàn tất rồi R0/R1 chạy đồng thời. Giữ thời gian từng task không đổi, không overhead/retry. Công việc kết thúc ở giây nào? Có thể kết luận tăng slot gấp đôi luôn làm thời gian giảm một nửa không?

### Bài 6: Operator và scheduler stage

Một explain có Filter, Project, Partial Aggregate, Exchange và Final Aggregate. Có người đếm năm operator nên kết luận có năm stage và năm task.

Hãy chỉ ra ít nhất ba dữ kiện còn thiếu hoặc ba cách đồng nhất sai. Nếu AQE đổi số partition sau shuffle, cần xem kế hoạch/bằng chứng ở thời điểm nào để biết số task thực tế?

### Bài 7: Hai action và cache

Chương trình gọi persist cho selected rồi count và collect kết quả tổng hợp. Người viết nói persist lập tức tính hết dữ liệu, hai action đã trở thành một job và không còn shuffle.

Hãy sửa từng nhận định. Nếu không dùng persist, có được khẳng định mọi stage luôn chạy lại từ đầu bất kể shuffle output còn tồn tại không?

### Bài 8: Dữ liệu đúng và job thành công

Job của fixture hoàn tất sáu task không retry. Chưa kiểm tra result; sau đó một bước khác sẽ ghi vào hệ thống ngoài.

Những dữ kiện đó đã chứng minh điều gì và chưa chứng minh điều gì về N/S, side effect đúng một lần và trạng thái công bố? Đề xuất bộ bằng chứng cần thêm ở đúng cấp.

## 18. Gợi ý tự đối chiếu

### Đáp án 1

Hai action trên cùng application/session không chứng minh có hai application. Job thứ hai lỗi cũng không chứng minh driver đã chết khi đề nêu lỗi được xử lý và driver còn hoạt động. Báo cáo cần application ID/lần khởi động nếu có, action/query tương ứng, job IDs và trạng thái từng job cùng trạng thái application.

Submit lại toàn chương trình có thể tạo application mới với một vòng đời và tập tài nguyên mới. Task retry bên trong application là một attempt khác của phần việc ở cấp task/stage, không phải mặc định khởi chạy lại mọi bước nghiệp vụ. Cần giữ mapping external attempt tới application để phân biệt hai trường hợp.

### Đáp án 2

Có 6 đơn COMPLETED, tổng net 430. N có 100 + 60 + 90 = 250 và count 3; S có 80 + 70 + 30 = 180 và count 3.

Theo đúng giả định RDD lần đầu, có 1 job, 2 stage cần thực thi, 4 task phía map và 2 task phía kết quả, tổng 6 logical task/6 attempt. P2 vẫn là một partition cần xử lý để biết filter cho kết quả rỗng.

Kết hợp cục bộ cho bốn bản ghi tổng hợp logic: P0 một, P1 một, P2 không có và P3 hai. Đây không phải số file/packet hay số byte shuffle. Số task trùng số dòng được giữ chỉ là trùng hợp trong fixture.

### Đáp án 3

Stage phía map vẫn có 4 task. Stage kết quả có 3 task theo giả định xử lý cả Q0–Q2, tổng 7. Q2 không có khóa do hàm partition chỉ trả 0/1 cho miền N/S của bài, nhưng task rỗng vẫn có thể cần hoàn tất.

Kết quả nghiệp vụ vẫn có hai vùng N và S, không tự thêm một dòng vùng rỗng chỉ vì số partition bằng 3. Trong hệ thống thật, số partition ban đầu và công việc sau tối ưu còn cần được kiểm tra theo kế hoạch tương ứng; bài đang giữ rõ các giả định RDD.

### Đáp án 4

Có 6 logical task và 7 attempt, vì riêng M1 có hai lần thử. Kết quả được chấp nhận không cộng thêm dữ liệu của cùng partition chỉ vì một attempt lỗi rồi được tính lại; vẫn cần N 250/count 3, S 180/count 3 theo dữ liệu/logic đã cho.

Một API ngoài không chống trùng có thể đã nhận tác dụng phụ từ attempt lỗi hoặc attempt chạy lại. Khả năng tính lại của Spark không bảo đảm API đó chỉ có tác động một lần; cần hợp đồng idempotence/transaction/commit phù hợp cho đường ghi ngoài.

### Đáp án 5

Hai slot theo lịch bài: map stage kết thúc giây 11, result stage kết thúc giây 19. Tổng thời gian task là 4 + 6 + 3 + 5 + 8 + 2 = 28 task-seconds, khác thời gian thực 19 giây.

Bốn slot: map stage kết thúc sau max(4,6,3,5)=6 giây. R0/R1 bắt đầu ở giây 6, phần kết quả kéo 8 giây nên công việc kết thúc giây 14. Nó không giảm về 9.5 giây. Phụ thuộc stage, critical path và số task đủ dùng slot giới hạn mức tăng tốc; thực tế còn có overhead và thời gian task có thể đổi theo tài nguyên.

### Đáp án 6

Operator không phải stage hay task một-một. Cần biết physical plan thực tế, ranh giới exchange/dependency, partition từng phần, tối ưu, reuse và attempt. Filter/Project có thể cùng pipeline; một stage có nhiều task theo partition, không phải một task vì có một operator.

Nếu AQE tham gia, cần xem kế hoạch thích ứng/cuối cùng cùng Jobs/Stages/event log của lần thực thi để xác nhận task đã chạy. Số nhóm whole-stage codegen hoặc query stage ID không được tự dùng như DAGScheduler stage ID.

### Đáp án 7

Persist đánh dấu yêu cầu giữ dữ liệu khi các partition được tính, không lập tức chứng minh đã materialize hết. Count và collect vẫn là hai yêu cầu/action riêng; không có phép đồng nhất bắt buộc thành một job. Dữ liệu selected được giữ có thể giảm đọc/lọc lặp nhưng tổng hợp theo region vẫn có thể cần shuffle.

Không persist cũng không cho kết luận mọi stage luôn chạy lại: shuffle output hoặc kết quả khác còn dùng được có thể được tái sử dụng. Phải kiểm tra lineage, block/output thực tế và trạng thái job/stage của lần sau.

### Đáp án 8

Có bằng chứng phần tính toán theo kế hoạch đã đạt trạng thái hoàn tất không retry trong ngữ cảnh đề, chưa có bằng chứng result đúng nghiệp vụ hay hệ thống ngoài đã được ghi/công bố.

Cần đối chiếu hai vùng, count và net theo oracle S71; khi ghi sink ngoài cần kết quả commit/đối soát và cơ chế xử lý side effect/retry phù hợp; khi công bố cần xác minh consumer đang đọc phiên bản đã được chấp nhận. Các bằng chứng này phải liên kết với đúng application/request/input thay vì suy từ số task xanh.

## 19. Dùng đúng cấp để giải thích một lần chạy

Khi đọc một pipeline Spark, hãy bắt đầu bằng application và yêu cầu dữ liệu, theo job tới các stage cần thiết, rồi xuống task/attempt để hiểu công việc thực tế. Partition giải thích cách chia task; shuffle giải thích nhiều ranh giới phụ thuộc; tài nguyên và timeline giải thích mức đồng thời có thể đạt.

Một báo cáo có ích nói rõ phần nào là kế hoạch, phần nào đã quan sát, thời gian nào là wall-clock và trạng thái nào chỉ thuộc tính toán. Từ đó mới nối kết quả Spark với chất lượng, commit và công bố dữ liệu của hệ thống phục vụ.