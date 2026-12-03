# Tác vụ, công việc và phân chia đơn vị xử lý

## 1. Vì sao cần chia một công việc thành nhiều đơn vị?

Một chương trình thường phải hoàn thành nhiều việc để tạo ra một kết quả: đọc dữ liệu, kiểm tra đầu vào, tính toán, truy vấn dịch vụ khác, ghi kết quả và cập nhật trạng thái. Một số việc độc lập có thể thực hiện đồng thời; một số việc phải chờ kết quả của việc trước; một số việc có thể chia thành nhiều phần nhỏ để chạy trên nhiều CPU core hoặc worker.

Để điều phối những việc đó, runtime và ứng dụng thường biểu diễn công việc thành các **task (tác vụ)**, **job (công việc)** hoặc **work item (đơn vị công việc)**. Các đơn vị logic này được đưa vào hàng đợi, gắn với dependency, rồi phân phối cho worker hoặc thiết bị xử lý. Worker có thể là OS thread, process, coroutine scheduler, GPU execution unit hoặc một worker ở máy khác.

Bài học thuộc chương **Đồng thời và song song** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là cách phân rã công việc, chọn kích thước đơn vị, xác định phụ thuộc, phân phối cho đơn vị xử lý và cân bằng giữa mức song song với chi phí điều phối.

| Thuật ngữ | Ý nghĩa khái quát |
|---|---|
| **Work / workload** | Công việc hoặc tổng khối lượng công việc cần hoàn thành |
| **Job** | Một đơn vị công việc ở mức nghiệp vụ hoặc mức điều phối; có thể gồm nhiều task |
| **Task** | Đơn vị thực thi logic có trạng thái, đầu vào, kết quả và vòng đời |
| **Work item** | Phần việc được đưa vào hàng đợi để worker nhận và xử lý |
| **Worker** | Thành phần thực hiện task; thường là OS thread, process hoặc worker service |
| **Execution unit** | Đơn vị thực sự được cấp tài nguyên xử lý, ví dụ thread hoặc GPU lane |
| **Scheduler** | Thành phần chọn task nào được worker thực hiện và khi nào |
| **Partitioning** | Chia dữ liệu hoặc công việc thành các phần có thể xử lý riêng |
| **Granularity** | Mức độ lớn/nhỏ của mỗi task hoặc work item |
| **Dependency** | Quan hệ cho biết một task cần kết quả/trạng thái từ task khác |

Các tên gọi **job, task và work item không có một định nghĩa thống nhất cho mọi runtime**. Một hệ thống gọi một request là job, hệ thống khác gọi đó là task; điều quan trọng là xác định đơn vị nào có thể lập lịch, đơn vị nào chứa nhiều bước và đơn vị nào được worker lấy ra thực hiện.

## 2. Phân biệt công việc logic với đơn vị thực thi

Một task không nhất thiết tương ứng với một thread. Task mô tả **việc cần làm**; worker hoặc execution unit mô tả **nơi và phương tiện thực hiện việc đó**.

| Thành phần | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Job** | Mục tiêu công việc tổng thể là gì? | Xử lý một đơn hàng |
| **Task** | Cần thực hiện bước logic nào? | Kiểm tra tồn kho, tính phí, gửi thông báo |
| **Work item** | Worker sẽ lấy phần việc cụ thể nào? | Xử lý nhóm 100 bản ghi |
| **Worker** | Ai nhận và thực hiện phần việc? | Worker thread trong pool |
| **Execution unit** | Tài nguyên nào thực thi lệnh? | CPU core đang chạy OS thread |

~~~mermaid
flowchart TD
    J["Job: xử lý một batch dữ liệu"] --> T1["Task: đọc và kiểm tra"]
    J --> T2["Task: biến đổi dữ liệu"]
    J --> T3["Task: tổng hợp kết quả"]
    T1 --> Q["Work queue"]
    T2 --> Q
    T3 --> Q
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    W1 --> E1["OS thread / execution unit"]
    W2 --> E2["OS thread / execution unit"]
~~~

Sơ đồ chỉ minh họa một cách tổ chức. Trong thực tế, task có thể được runtime chạy trực tiếp trên worker, task có thể tạo thêm work item, hoặc một worker có thể xử lý nhiều task liên tiếp. Task cũng có thể chờ I/O mà không giữ worker thread nếu runtime hỗ trợ asynchronous execution.

### 2.1. Task có vòng đời riêng

Một task thường có một số thông tin:

- Định danh hoặc handle.
- Đầu vào và context cần thiết.
- Trạng thái: created, ready, running, waiting, completed, failed hoặc cancelled.
- Dependency cần chờ.
- Kết quả hoặc lỗi.
- Quy tắc timeout, retry và cancellation nếu có.

Không phải task nào cũng cần lưu tất cả thông tin trên. Một work item đơn giản có thể chỉ là một cặp dữ liệu và hàm xử lý; một task bất đồng bộ có thể cần continuation, promise/future và metadata dài hơn.

### 2.2. Task có thể nhẹ hơn thread

Runtime có thể quản lý hàng nghìn hoặc hàng triệu task logic trên một nhóm worker OS thread nhỏ hơn. Task chỉ chiếm worker khi thực sự được chạy; khi chờ I/O hoặc dependency, nó có thể suspend để worker làm việc khác. Vì vậy không nên giả định mỗi task cần một OS thread riêng.

## 3. Phân rã công việc: chia theo việc hay chia theo dữ liệu?

Có nhiều cách chia một workload. Lựa chọn phụ thuộc cấu trúc công việc, dữ liệu, dependency và mục tiêu hiệu năng.

### 3.1. Task parallelism: chia theo công việc

**Task parallelism** chia chương trình thành những loại việc khác nhau có thể chạy đồng thời:

- Một task đọc dữ liệu.
- Một task giải mã dữ liệu.
- Một task tính toán.
- Một task ghi kết quả.

Các task có thể xử lý những phần dữ liệu khác nhau hoặc cùng tương tác với một luồng dữ liệu qua các bước khác nhau.

~~~mermaid
flowchart LR
    A["Đọc dữ liệu"] --> B["Giải mã"]
    C["Tải metadata"] --> D["Kiểm tra"]
    B --> E["Tính toán"]
    D --> E
    E --> F["Ghi kết quả"]
~~~

Task parallelism phù hợp khi công việc có các bước hoặc nhánh chức năng khác nhau. Cần xác định dependency để tránh chạy một bước trước khi dữ liệu đầu vào sẵn sàng.

### 3.2. Data parallelism: chia theo dữ liệu

**Data parallelism** áp dụng cùng một phép xử lý lên nhiều phần dữ liệu độc lập:

~~~text
Input: [D0, D1, D2, D3, D4, D5, D6, D7]

Worker 1: process [D0, D1]
Worker 2: process [D2, D3]
Worker 3: process [D4, D5]
Worker 4: process [D6, D7]
~~~

Mô hình này thường phù hợp với xử lý ảnh theo tile, tính toán vector, phân tích bản ghi, mã hóa block hoặc xử lý batch. Nếu mỗi phần dữ liệu độc lập và phép biến đổi giống nhau, việc chia dữ liệu có thể khá trực tiếp.

### 3.3. Pipeline parallelism: chia theo giai đoạn

Pipeline chia công việc thành các giai đoạn. Mỗi stage xử lý một phần rồi chuyển kết quả cho stage kế tiếp:

~~~mermaid
flowchart LR
    A["Input queue"] --> B["Stage 1<br/>Parse"]
    B --> C["Stage 2<br/>Transform"]
    C --> D["Stage 3<br/>Persist"]
    D --> E["Output"]
~~~

Trong pipeline, nhiều stage có thể xử lý các item khác nhau cùng lúc. Ví dụ, stage 1 đang đọc item thứ 5, stage 2 biến đổi item thứ 4, stage 3 ghi item thứ 3. Throughput phụ thuộc năng lực của stage chậm nhất và cách giới hạn queue giữa các stage.

### 3.4. Mô hình lai

Một job có thể kết hợp nhiều kiểu chia:

- Chia dữ liệu thành partition.
- Mỗi partition gồm nhiều task.
- Task chạy qua pipeline gồm nhiều stage.
- Một stage lại chia thành các subtask song song.

Không nên chia nhỏ ở mọi tầng nếu điều đó tạo quá nhiều queue, dependency và overhead. Mỗi tầng phân rã cần có lý do rõ ràng.

## 4. Xác định task nào có thể chạy độc lập

Chia công việc chỉ có ích khi hiểu được quan hệ giữa các phần. Hai task có thể chạy đồng thời nếu chúng không phụ thuộc vào kết quả chưa sẵn sàng của nhau và không tạo xung đột tài nguyên không được bảo vệ.

### 4.1. Dependency dữ liệu

Task B cần kết quả từ task A:

~~~mermaid
flowchart LR
    A["Task A: đọc và parse"] --> B["Task B: tính toán"]
    B --> C["Task C: lưu kết quả"]
~~~

B không thể bắt đầu phần tính toán phụ thuộc dữ liệu cho tới khi A cung cấp kết quả hợp lệ. Cần biểu diễn dependency thay vì chỉ đưa tất cả task vào queue và hy vọng thứ tự chạy đúng.

### 4.2. Task độc lập

~~~mermaid
flowchart TD
    A["Input"] --> B["Task A"]
    A --> C["Task B"]
    A --> D["Task C"]
    B --> E["Combine"]
    C --> E
    D --> E
~~~

Nếu B, C và D chỉ đọc input bất biến và ghi kết quả vào vùng riêng, chúng có thể chạy đồng thời. Khi cả ba hoàn tất, task `Combine` tổng hợp kết quả.

### 4.3. Dependency qua tài nguyên dùng chung

Hai task có thể không phụ thuộc dữ liệu đầu vào nhưng vẫn xung đột nếu cùng ghi một file, cập nhật một counter hoặc thay đổi cùng một object. Khi đó cần:

- Chia vùng ghi để mỗi task sở hữu dữ liệu riêng.
- Dùng lock hoặc atomic operation.
- Chuyển dữ liệu qua queue/message thay vì ghi trực tiếp cùng vùng.
- Gom kết quả riêng rồi hợp nhất ở một bước.
- Tuần tự hóa thao tác không thể chạy đồng thời.

**Task độc lập về mặt nghiệp vụ chưa chắc độc lập về mặt bộ nhớ hoặc tài nguyên.**

## 5. Dependency graph và critical path

### 5.1. Directed acyclic graph (DAG)

Một nhóm task có dependency có thể được biểu diễn thành **directed acyclic graph (DAG)**. Mỗi node là task; cạnh có hướng thể hiện task đích cần task nguồn hoàn tất hoặc cung cấp dữ liệu trước.

~~~mermaid
flowchart TD
    A["A: Load"] --> C["C: Transform"]
    B["B: Read config"] --> C
    C --> D["D: Validate"]
    C --> E["E: Calculate"]
    D --> F["F: Commit"]
    E --> F
~~~

Trong ví dụ, A và B có thể chạy đồng thời. C phải chờ cả A và B. D và E có thể chạy đồng thời sau C. F phải chờ cả D và E.

### 5.2. Critical path

**Critical path (đường găng)** là chuỗi dependency có tổng thời gian thực thi dài nhất, quyết định thời gian hoàn tất sớm nhất của job trong mô hình không bị giới hạn tài nguyên ngoài các dependency.

Nếu task A mất 4 ms, B mất 6 ms, C mất 5 ms và D phải chờ A/B rồi mới chạy, thời gian tổng không chỉ là tổng tất cả task; các nhánh độc lập có thể chồng thời gian. Nhánh dài nhất quyết định thời điểm các bước cuối có thể bắt đầu.

### 5.3. Nhiều worker không thể vượt qua dependency

Tăng số worker không giúp chạy task C trước khi input từ A và B sẵn sàng. Nếu critical path dài, thêm worker chỉ giúp xử lý các nhánh song song; muốn giảm thời gian hoàn tất phải tối ưu chính các bước trên đường găng hoặc thay đổi dependency hợp lệ.

## 6. Granularity: task lớn hay task nhỏ?

**Granularity** mô tả lượng công việc hữu ích trong mỗi task. Task nhỏ tạo nhiều cơ hội phân phối linh hoạt; task lớn giảm số lần lập lịch và quản lý.

### 6.1. Task quá nhỏ

Nếu một task chỉ thực hiện vài phép toán nhưng phải trả chi phí tạo task, đưa vào queue, chuyển context và thu kết quả, overhead có thể lớn hơn công việc hữu ích.

Ví dụ, chia một phép tính 1 ms thành 10.000 task, mỗi task làm khoảng 0,1 microsecond, có thể khiến runtime dành phần lớn thời gian cho scheduling thay vì tính toán.

### 6.2. Task quá lớn

Task quá lớn có thể:

- Giữ worker lâu và giảm cơ hội cân bằng tải.
- Tạo straggler nếu một partition có dữ liệu khó hơn phần khác.
- Khó hủy hoặc điều chỉnh ưu tiên giữa chừng.
- Làm giảm khả năng tận dụng worker khi số task ít hơn số core.
- Tăng latency của các công việc nhỏ phải chờ task lớn hoàn tất.

### 6.3. Công thức tư duy đơn giản

Giả sử mỗi task có `g` đơn vị công việc hữu ích và chi phí điều phối trung bình `s`. Tỷ lệ overhead có thể hình dung:

\[
overhead\ ratio \approx \frac{s}{g+s}
\]

Khi `g` quá nhỏ so với `s`, overhead chiếm tỷ lệ lớn. Khi `g` quá lớn, worker khó phân phối lại phần việc và cân bằng tải. Mục tiêu là chọn granularity đủ lớn để amortize overhead nhưng đủ nhỏ để phân phối linh hoạt.

### 6.4. Chọn granularity theo workload

| Đặc điểm | Hướng cân nhắc |
|---|---|
| Công việc rất ngắn, đồng đều | Gom nhiều item thành batch/chunk |
| Công việc dài, thời lượng khác nhau | Chia nhỏ hơn để cân bằng tải |
| Có dependency nhiều tầng | Giữ task theo đơn vị có kết quả rõ và dependency dễ biểu diễn |
| I/O có độ trễ lớn | Task có thể đại diện một thao tác async; giới hạn concurrency |
| CPU-bound và cần locality | Chunk đủ lớn để dữ liệu liên tiếp được xử lý trên cùng worker |
| Có yêu cầu hủy nhanh | Tránh task quá dài không có điểm kiểm tra cancellation |

## 7. Chunking: gom nhiều phần tử thành một work item

Khi xử lý mảng hoặc batch, có thể chia dữ liệu thành các **chunk**:

~~~text
N = 1000 records
chunk_size = 100

work items:
    [0..99]
    [100..199]
    [200..299]
    ...
    [900..999]
~~~

Mỗi worker lấy một chunk và xử lý tuần tự các phần tử bên trong. Cách này giảm số lần enqueue/dequeue so với tạo một task cho mỗi record.

### 7.1. Chunk cố định

Chunk cố định dễ tính offset và quản lý. Nó phù hợp khi chi phí mỗi phần tử gần như đồng đều. Nếu dữ liệu có độ khó không đều, một chunk có thể mất lâu hơn hẳn các chunk khác và trở thành straggler.

### 7.2. Chunk động

Với chunk động, worker lấy phần việc tiếp theo khi hoàn tất phần hiện tại. Cách này giúp cân bằng khi thời lượng item khác nhau, nhưng có thêm chi phí truy cập queue và có thể làm mất locality nếu chunk quá nhỏ.

### 7.3. Chunk thích nghi hoặc guided scheduling

Một số scheduler bắt đầu với chunk lớn rồi giảm kích thước khi lượng việc còn lại ít. Cách này giảm overhead ở đầu vòng lặp và cải thiện cân bằng ở cuối. Quy tắc giảm chunk tùy runtime/thư viện.

## 8. Phân phối công việc: static và dynamic scheduling

### 8.1. Static scheduling

Với **static scheduling**, công việc được chia và gán trước cho worker:

~~~text
Worker 1: items 0..249
Worker 2: items 250..499
Worker 3: items 500..749
Worker 4: items 750..999
~~~

Ưu điểm:

- Ít overhead queue ở runtime.
- Có thể giữ locality tốt vì worker thường xử lý vùng dữ liệu ổn định.
- Dễ dự đoán khi thời gian mỗi phần việc đồng đều.
- Có thể hỗ trợ deterministic partitioning.

Hạn chế:

- Nếu thời lượng mỗi phần khác nhau, worker nhanh có thể rảnh trong khi worker khác còn bận.
- Khó thích nghi khi tải thay đổi trong lúc chạy.
- Một partition lớn bất thường có thể kéo dài toàn bộ job.

### 8.2. Dynamic scheduling

Với **dynamic scheduling**, work item được đưa vào queue chung hoặc queue phân tán; worker lấy việc khi sẵn sàng:

~~~mermaid
flowchart TD
    P["Producer tạo work items"] --> Q["Work queue"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    W1 --> Q
    W2 --> Q
    W3 --> Q
~~~

Dynamic scheduling thích nghi tốt khi thời gian task khác nhau. Đổi lại, queue có thể thành điểm contention, thứ tự thực thi khó dự đoán hơn và dữ liệu có thể bị xử lý trên worker không gần vùng nhớ ban đầu.

### 8.3. So sánh

| Tiêu chí | Static | Dynamic |
|---|---|---|
| Phân công | Trước khi chạy hoặc theo partition cố định | Khi worker sẵn sàng |
| Overhead lập lịch | Thường thấp | Thường cao hơn do queue/coordination |
| Cân bằng tải | Tốt nếu workload đồng đều | Thích nghi tốt hơn với workload không đều |
| Locality | Có thể dễ giữ vùng dữ liệu cố định | Có thể phải di chuyển work giữa worker |
| Tính dự đoán | Thường dễ dự đoán hơn | Thứ tự hoàn thành biến động hơn |
| Phù hợp | Vòng lặp đều, batch ổn định | Task có thời lượng khác nhau hoặc tải thay đổi |

Không có lựa chọn tốt nhất cho mọi bài toán. Một số runtime hỗ trợ hybrid: chia static theo vùng lớn, rồi chia dynamic bên trong mỗi vùng.

## 9. Work stealing và cân bằng tải

### 9.1. Ý tưởng work stealing

Trong runtime có nhiều worker, mỗi worker có thể có hàng đợi task riêng. Khi worker hết việc, nó **steal** một task từ queue của worker khác thay vì chờ toàn hệ thống.

~~~mermaid
flowchart TD
    Q1["Queue Worker 1: A, B, C"] --> W1["Worker 1"]
    Q2["Queue Worker 2: D"] --> W2["Worker 2"]
    Q3["Queue Worker 3: empty"] --> W3["Worker 3"]
    W3 -. "steal task" .-> Q1
    W3 --> R["Thực hiện task lấy được"]
~~~

Work stealing có thể giảm thời gian worker nhàn rỗi khi task được tạo không đồng đều hoặc có cấu trúc phân nhánh. Nhiều runtime dùng deque để owner và thief lấy task theo hai đầu khác nhau, nhưng chi tiết phụ thuộc triển khai.

### 9.2. Vì sao work stealing không miễn phí?

- Worker phải kiểm tra queue của worker khác.
- Thao tác steal cần đồng bộ hoặc thuật toán lock-free phù hợp.
- Task có thể chạy trên core khác, làm giảm cache/NUMA locality.
- Queue rỗng hoặc contention cao làm tăng overhead.
- Một số task có affinity hoặc trạng thái không thể di chuyển tùy ý.

### 9.3. Load balancing

**Load balancing** phân phối công việc sao cho các worker có mức tải phù hợp, giảm tình trạng một worker bận lâu trong khi worker khác rảnh. Nó có thể dựa trên queue length, thời gian dự kiến, số task, dữ liệu locality hoặc feedback từ runtime.

Load balancing hoàn hảo thường không thể đạt nếu thời lượng task không biết trước, dependency phức tạp hoặc tài nguyên khác nhau. Mục tiêu là giảm straggler và idle time mà không tạo quá nhiều chi phí điều phối.

## 10. Số worker và mức concurrency

Số task có thể lớn hơn số worker. Scheduler giữ task trong queue và chỉ một số task được thực thi đồng thời.

### 10.1. CPU-bound workload

Với công việc chủ yếu tính toán, số worker chạy song song thường được cân nhắc theo số CPU core khả dụng và mức cạnh tranh với workload khác. Nếu tạo quá nhiều worker CPU-bound, chúng tranh CPU, tăng context switch và có thể giảm cache locality.

Số worker bằng số core là một điểm xuất phát có thể thử, không phải quy tắc cố định. Cần xét SMT/hyper-threading, quota container, CPU affinity, NUMA, thời gian blocking và các process khác cùng chạy.

### 10.2. I/O-bound workload

Với công việc thường chờ network hoặc storage, số task đang tồn tại có thể lớn hơn nhiều số worker CPU. Async runtime có thể suspend task đang chờ để worker tiếp tục việc khác.

Tuy nhiên, tạo vô hạn task vẫn có thể làm cạn bộ nhớ, socket, file descriptor, connection pool hoặc queue. Cần giới hạn concurrency theo năng lực tài nguyên, không chỉ theo số core.

### 10.3. Phân biệt ba số lượng

| Số lượng | Ý nghĩa |
|---|---|
| **Total tasks** | Tổng số task đã tạo hoặc đang được quản lý |
| **Runnable tasks** | Task sẵn sàng chạy nhưng có thể đang chờ worker |
| **Active workers** | Worker hiện đang thực hiện công việc |

Một hệ thống có 100.000 task nhưng chỉ 32 worker không có nghĩa 100.000 task đang chạy song song. Tại một thời điểm, số task thực sự thực thi bị giới hạn bởi worker và tài nguyên xử lý.

## 11. Bounded queue, backpressure và admission control

### 11.1. Vấn đề queue không giới hạn

Nếu producer tạo work item nhanh hơn tốc độ worker xử lý, queue tăng liên tục. Điều đó có thể dẫn tới:

- Tăng bộ nhớ giữ input và task metadata.
- Tăng thời gian chờ trước khi xử lý.
- Làm request cũ chiếm tài nguyên trong khi request mới tiếp tục đến.
- Cạn connection, file descriptor hoặc buffer.
- Khi quá tải, hệ thống có thể sụp đổ theo kiểu dây chuyền.

### 11.2. Bounded queue

**Bounded queue** giới hạn số work item hoặc tổng dung lượng được phép chờ. Khi queue đầy, producer phải chờ, từ chối, giảm tốc độ hoặc áp dụng chính sách thay thế.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Bounded work queue"]
    Q --> W["Worker pool"]
    Q -->| "Queue full" | B["Backpressure / reject / wait"]
    B --> P
~~~

### 11.3. Backpressure

**Backpressure** truyền tín hiệu rằng downstream không xử lý kịp, yêu cầu upstream giảm tốc hoặc ngừng gửi thêm việc. Nó có thể được thực hiện qua:

- Chặn producer khi queue đầy.
- Trả lỗi/429 hoặc yêu cầu retry sau.
- Giảm số request được nhận đồng thời.
- Điều chỉnh tốc độ đọc từ nguồn dữ liệu.
- Dùng credit/token để giới hạn số item đang bay.
- Gộp hoặc bỏ item cũ nếu semantics cho phép.

### 11.4. Admission control

**Admission control** quyết định có nhận thêm job hay không dựa trên tài nguyên và mục tiêu dịch vụ. Một hệ thống có thể từ chối sớm request khi worker pool, queue hoặc downstream dependency đã quá tải, thay vì nhận mọi request rồi để chúng chờ vô hạn.

Giới hạn queue và concurrency không chỉ là tối ưu hiệu năng; chúng bảo vệ hệ thống khỏi việc tạo nhiều công việc hơn khả năng hoàn thành.

## 12. Cân bằng tải khi chi phí mỗi task khác nhau

Một số workload có dữ liệu lệch (skew): phần lớn item xử lý nhanh nhưng một số item cần rất nhiều thời gian. Chia đều số lượng item không bảo đảm chia đều khối lượng công việc.

Ví dụ:

~~~text
Partition A: 100 items × 1 ms  = 100 ms
Partition B: 100 items × 1 ms  = 100 ms
Partition C: 100 items × 8 ms  = 800 ms
Partition D: 100 items × 1 ms  = 100 ms
~~~

Nếu mỗi partition gắn cứng với một worker, worker C có thể trở thành straggler. Những worker khác hoàn tất sớm và chờ.

Một số cách xử lý:

- Chia chunk nhỏ hơn để worker lấy việc động.
- Ước lượng chi phí và phân bổ partition theo tổng công việc thay vì số item.
- Tách các item nặng thành task riêng.
- Dùng work stealing.
- Đặt timeout hoặc giới hạn cho một số loại task.
- Theo dõi thời gian xử lý thực tế để điều chỉnh partition ở batch sau.

Chia quá nhỏ lại tăng queue overhead và có thể làm mất locality. Cần chọn granularity theo phân phối thời lượng, không chỉ theo giá trị trung bình.

## 13. Locality, affinity và dữ liệu đi cùng task

Một task không chỉ tiêu thụ CPU; nó còn truy cập dữ liệu, cache, bộ nhớ NUMA, file, socket và các tài nguyên khác. Di chuyển task sang worker khác có thể cân bằng CPU nhưng làm dữ liệu phải được truy cập từ xa hoặc cache phải nạp lại.

### 13.1. Data locality

**Data locality** là mức độ gần nhau giữa nơi thực thi và dữ liệu cần truy cập. Có thể cải thiện bằng cách:

- Chia dữ liệu thành partition và gắn task với partition.
- Giữ task xử lý dữ liệu gần worker đã nạp hoặc tạo dữ liệu.
- Dùng batch để tái sử dụng cache.
- Tránh copy dữ liệu lớn không cần thiết.
- Đưa computation tới nơi dữ liệu nằm khi hệ thống phân tán hỗ trợ.

### 13.2. Affinity

**Affinity** là ràng buộc hoặc gợi ý để task/thread chạy trên một worker, core, NUMA node hoặc máy nhất định. Affinity có thể cải thiện locality, nhưng quá cứng sẽ làm giảm khả năng cân bằng tải.

Ví dụ, một task giữ trạng thái lớn trong cache của worker 1 có thể chạy tốt hơn nếu tiếp tục ở worker đó. Nhưng nếu worker 1 đang quá tải còn worker 2 rảnh, việc giữ affinity có thể kéo dài thời gian hoàn thành.

### 13.3. Task migration

Di chuyển task giữa worker có thể cần chuyển trạng thái, context và dữ liệu liên quan. Với task nhẹ, chi phí có thể nhỏ; với task giữ nhiều dữ liệu hoặc có thread affinity, chi phí có thể lớn. Một runtime có thể chỉ cho phép migration tại điểm suspend/resume an toàn.

## 14. Đồng bộ và chia sẻ trạng thái giữa các task

Phân chia công việc không tự làm cho dữ liệu an toàn khi nhiều task cùng chạy.

### 14.1. Chia vùng sở hữu

Một thiết kế thường dễ mở rộng là mỗi task ghi vào vùng dữ liệu riêng, sau đó có bước tổng hợp:

~~~text
Worker 1 → result[0]
Worker 2 → result[1]
Worker 3 → result[2]

Combine task:
    đọc result[0..2]
    tạo output cuối
~~~

Cách này giảm ghi đồng thời vào một biến chung. Cần bảo đảm combine chỉ chạy sau khi các task con hoàn tất.

### 14.2. Shared mutable state

Nếu nhiều task cùng cập nhật một object, cần lock, atomic operation, transactional update hoặc cơ chế đồng bộ tương đương. Một counter dùng chung có thể trở thành contention point; một map dùng chung có thể cần lock hoặc partition theo key.

### 14.3. Message passing

Thay vì chia sẻ pointer tới dữ liệu mutable, task có thể gửi message chứa dữ liệu hoặc ownership tới task khác. Message passing giúp ranh giới trách nhiệm rõ hơn, nhưng vẫn cần xử lý queue, copy/serialization, ordering và backpressure.

### 14.4. Deterministic reduction

Khi tổng hợp kết quả song song, thứ tự cộng hoặc kết hợp có thể thay đổi. Với số thực dấu phẩy động, phép cộng không có tính kết hợp tuyệt đối do làm tròn; kết quả có thể khác nhẹ giữa các lịch chạy. Nếu cần tái lập chính xác, cần định nghĩa thứ tự reduction hoặc dùng thuật toán phù hợp.

## 15. Vòng đời task: tạo, chạy, chờ và hoàn tất

Một task có thể đi qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Ready: Được enqueue
    Ready --> Running: Worker nhận task
    Running --> Waiting: Chờ dependency / I/O
    Waiting --> Ready: Điều kiện hoàn tất
    Running --> Completed: Thành công
    Running --> Failed: Lỗi
    Ready --> Cancelled: Hủy trước khi chạy
    Waiting --> Cancelled: Hủy khi đang chờ
    Running --> CancelRequested: Có yêu cầu hủy
    CancelRequested --> Cancelled: Task hợp tác dừng
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

Đây là mô hình tổng quát; không phải runtime nào cũng có đủ trạng thái hoặc cho phép hủy task đang chạy ngay lập tức.

### 15.1. Completion và result

Task có thể trả kết quả trực tiếp, future/promise, message hoặc cập nhật một vùng kết quả được đồng bộ. Task cha hoặc bước tiếp theo cần biết khi nào kết quả sẵn sàng.

### 15.2. Failure propagation

Nếu task con thất bại, hệ thống cần quy định:

- Job cha thất bại ngay hay chờ các task khác?
- Có retry không và retry bao nhiêu lần?
- Task nào cần rollback hoặc cleanup?
- Kết quả một phần có được giữ lại không?
- Lỗi có được gửi tới caller hay dead-letter queue?

Retry chỉ an toàn khi thao tác idempotent hoặc có cơ chế tránh thực hiện trùng. Không nên retry vô hạn một công việc gây lỗi cố định hoặc đang làm quá tải dependency.

### 15.3. Cancellation

Cancellation có thể là cooperative: task kiểm tra tín hiệu dừng tại điểm an toàn, kết thúc công việc và giải phóng tài nguyên. Task đang chạy CPU-bound dài mà không có điểm kiểm tra có thể không phản hồi hủy ngay.

Nếu task đã gửi yêu cầu tới hệ thống bên ngoài, hủy task không nhất thiết đảo ngược thao tác đó. Cần phân biệt hủy việc chờ kết quả với hủy tác động đã xảy ra ở downstream.

## 16. Nested tasks và nguy cơ cạn worker

Một task có thể tạo task con rồi chờ chúng hoàn tất. Nếu tất cả worker đều đang chạy task cha và mỗi task cha block chờ task con trong cùng pool, không còn worker rảnh để chạy task con. Đây là dạng **thread pool starvation** hoặc deadlock do cấu trúc chờ.

~~~text
Worker 1 chạy Parent A → chờ Child A
Worker 2 chạy Parent B → chờ Child B
Queue: Child A, Child B

Không còn worker để chạy child tasks.
~~~

Một số cách tránh:

- Dùng async await/non-blocking wait để parent không giữ worker trong lúc chờ.
- Dùng scheduler có hỗ trợ work-first/help-join hoặc worker tham gia thực hiện task con khi chờ.
- Tránh chặn worker pool bằng blocking operation không được kiểm soát.
- Tách pool cho loại công việc blocking và CPU-bound khi phù hợp.
- Giới hạn độ sâu hoặc số lượng task con.

Không phải mọi nested task đều nguy hiểm; vấn đề nằm ở việc worker bị giữ trong khi chờ task cần chính pool đó để chạy.

## 17. Ví dụ: xử lý batch dữ liệu theo partition

Giả sử một dịch vụ cần phân tích 1 triệu bản ghi. Mỗi bản ghi được parse, kiểm tra và tính điểm; sau đó kết quả được tổng hợp.

### 17.1. Chia công việc

~~~text
Job: analyze_dataset
    Task 1: load metadata
    Task 2: create partitions
    Task 3..N: process each partition
    Final task: aggregate results
~~~

Nếu mỗi partition có 10.000 bản ghi, có khoảng 100 work item. Worker pool có thể có 8 worker; mỗi worker nhận task tiếp theo khi hoàn tất chunk hiện tại.

### 17.2. DAG xử lý

~~~mermaid
flowchart TD
    A["Load metadata"] --> B["Partition 1"]
    A --> C["Partition 2"]
    A --> D["Partition N"]
    B --> E["Aggregate"]
    C --> E
    D --> E
    E --> F["Persist summary"]
~~~

Trong triển khai, các partition có thể được tạo sau khi metadata sẵn sàng; chúng được đưa vào queue và chạy song song. Aggregate chỉ chạy khi mọi partition cần thiết hoàn tất.

### 17.3. Chọn kích thước chunk

- Chunk quá nhỏ làm queue có nhiều item và tăng overhead.
- Chunk quá lớn khiến worker xử lý lâu, khó cân bằng khi dữ liệu lệch.
- Chunk vừa phải giúp amortize overhead nhưng vẫn có đủ work item để worker lấy việc.
- Dynamic scheduling hữu ích nếu chi phí mỗi bản ghi khác nhau.

Có thể đo thời gian xử lý mỗi chunk, queue wait time, worker utilization và p95/p99 để điều chỉnh kích thước.

## 18. Ví dụ: dịch vụ xử lý request với pipeline và backpressure

Một dịch vụ nhận request có thể có pipeline:

1. Nhận và xác thực request.
2. Đọc dữ liệu từ storage hoặc service khác.
3. Thực hiện tính toán.
4. Ghi kết quả.
5. Trả response.

~~~mermaid
flowchart LR
    I["Incoming requests"] --> Q1["Bounded input queue"]
    Q1 --> P["Parse / validate workers"]
    P --> Q2["Bounded processing queue"]
    Q2 --> C["Compute workers"]
    C --> Q3["Persistence queue"]
    Q3 --> S["Storage workers"]
    S --> O["Response / completion"]
    Q1 -. "full" .-> B["Backpressure / reject"]
    Q2 -. "full" .-> B
    Q3 -. "full" .-> B
~~~

Mỗi stage có năng lực xử lý khác nhau. Nếu storage chậm, queue trước storage có thể tăng. Nếu không giới hạn queue, toàn bộ hệ thống có thể giữ quá nhiều request và dữ liệu trung gian. Bounded queue giúp truyền backpressure về upstream.

Task xử lý I/O có thể suspend thay vì giữ worker trong suốt thời gian chờ; compute stage thường cần worker CPU. Tách pool hoặc giới hạn concurrency theo từng loại công việc giúp một stage không chiếm hết worker của stage khác.

## 19. Đo lường hiệu quả phân chia công việc

Không thể đánh giá partitioning chỉ bằng số worker hoặc số task. Cần đo thời gian thực thi, thời gian chờ và overhead điều phối.

| Chỉ số | Ý nghĩa |
|---|---|
| **Task count / task creation rate** | Có bao nhiêu task và tốc độ tạo task |
| **Queue depth** | Có bao nhiêu work item đang chờ |
| **Queue wait time** | Task chờ bao lâu trước khi worker nhận |
| **Task execution time** | Thời gian worker thực hiện phần việc |
| **Worker utilization** | Worker bận/rảnh bao nhiêu |
| **Load skew / straggler time** | Mức chênh lệch thời gian giữa các partition |
| **Throughput** | Số job/request/item hoàn tất trong một đơn vị thời gian |
| **Latency p50/p95/p99** | Độ trễ điển hình và phần đuôi phân phối |
| **Scheduling overhead** | Chi phí tạo, enqueue, dispatch, đồng bộ và hoàn tất task |
| **Memory per task** | Bộ nhớ metadata, input và state task đang giữ |
| **Cancellation/retry rate** | Tần suất task bị hủy hoặc chạy lại |

### 19.1. Dấu hiệu cần điều tra

- Queue tăng liên tục: producer nhanh hơn consumer hoặc downstream bị nghẽn.
- Worker rảnh nhưng task chờ: có thể có dependency, affinity hoặc scheduler bottleneck.
- Một worker chạy lâu hơn nhiều: partition skew hoặc straggler.
- Số task tăng nhưng throughput không tăng: granularity quá nhỏ, contention hoặc tài nguyên đã bão hòa.
- CPU thấp nhưng latency cao: I/O, lock, queue hoặc dependency chậm.
- CPU cao và context switch tăng: oversubscription hoặc task quá nhỏ.
- Memory tăng theo queue depth: work item giữ input/result lớn hoặc queue không được giới hạn.

### 19.2. Quy trình tối ưu

1. Xác định mục tiêu: throughput, latency, deadline, chi phí hoặc fairness.
2. Đo baseline trên workload đại diện.
3. Xác định dependency và critical path.
4. Đo phân phối thời gian task, không chỉ trung bình.
5. Thử granularity/chunk size và số worker khác nhau.
6. So sánh static/dynamic scheduling và locality.
7. Kiểm tra queue depth, memory footprint và backpressure.
8. Xác nhận kết quả đúng khi task chạy theo thứ tự khác nhau hoặc bị retry/cancel.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mỗi task là một thread.” | Task là đơn vị logic; nhiều task có thể chạy trên một worker thread. |
| “Nhiều task hơn nghĩa là song song nhiều hơn.” | Số task có thể lớn; concurrency thực tế bị giới hạn bởi worker và tài nguyên. |
| “Chia đều số item là cân bằng tải.” | Chi phí mỗi item có thể khác nhau; cần xét thời gian thực thi và straggler. |
| “Task càng nhỏ càng tận dụng CPU tốt.” | Task quá nhỏ làm scheduling/queue overhead lấn át công việc hữu ích. |
| “Task càng lớn càng hiệu quả.” | Task quá lớn giảm khả năng cân bằng, hủy và phản hồi. |
| “Static scheduling luôn nhanh hơn dynamic.” | Static ít overhead hơn khi tải đều; dynamic tốt hơn khi thời lượng task biến động. |
| “Work stealing không có chi phí.” | Steal cần đồng bộ và có thể làm giảm locality. |
| “Thêm worker luôn tăng throughput.” | Oversubscription, contention và downstream bottleneck có thể làm throughput giảm. |
| “Task độc lập về nghiệp vụ thì không cần đồng bộ.” | Chúng vẫn có thể ghi chung dữ liệu hoặc cạnh tranh tài nguyên. |
| “Async task tự tạo parallelism.” | Async giúp chờ hiệu quả; parallelism cần nhiều execution unit chạy thật sự đồng thời. |
| “Hủy task nghĩa là rollback mọi tác động.” | Tác động đã gửi tới hệ thống ngoài có thể không đảo ngược được. |
| “Queue càng lớn càng chống quá tải tốt.” | Queue vô hạn làm tăng memory và latency; backpressure cần giới hạn công việc đang chờ. |
| “Worker rảnh nghĩa scheduler hoạt động kém.” | Có thể không có task ready do dependency hoặc I/O. |
| “Tăng priority giải quyết mọi straggler.” | Task nặng, dependency hoặc dữ liệu lệch cần phân rã/cân bằng phù hợp. |

## 21. Cách tư duy về task và phân chia đơn vị xử lý

~~~text
          WORKLOAD / JOB
                |
       PHÂN RÃ CÔNG VIỆC
                |
      TASKS + DEPENDENCY DAG
                |
       CHỌN GRANULARITY
         (task / chunk)
                |
       SCHEDULER / QUEUE
                |
      PHÂN PHỐI CHO WORKERS
                |
       CPU / I/O / GPU / NODE
                |
       KẾT QUẢ + ERROR/CANCEL
                |
        AGGREGATE / COMPLETE
~~~

Một thiết kế tốt bắt đầu từ việc xác định **công việc cần hoàn thành**, phân rã nó thành task có đầu vào/kết quả rõ, biểu diễn dependency, chọn granularity phù hợp rồi phân phối cho worker theo tải và locality. Bounded queue, backpressure, cancellation và failure handling giữ cho hệ thống hoạt động ổn định khi tải thay đổi.

Khi đánh giá một mô hình concurrency/parallelism, hãy hỏi **task là đơn vị logic nào, worker nào thực thi, phần việc có độc lập không, kích thước task có phù hợp không, scheduler cân bằng ra sao và hệ thống phản ứng thế nào khi queue đầy hoặc task lỗi**. Phân biệt đúng job, task, work item và execution unit giúp tổ chức xử lý hiệu quả mà không phụ thuộc vào một ngôn ngữ lập trình cụ thể.
