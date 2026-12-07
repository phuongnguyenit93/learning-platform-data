# Song song giữa các giai đoạn và song song trên phân vùng dữ liệu

Một pipeline dataflow thường gồm nhiều giai đoạn nối tiếp nhau: đọc dữ liệu, kiểm tra, biến đổi, tổng hợp và ghi kết quả. Có hai cách tổ chức song song phổ biến:

- **Song song giữa các giai đoạn (pipeline/stage parallelism):** các giai đoạn khác nhau hoạt động đồng thời trên những phần tử hoặc lô dữ liệu khác nhau. Trong cùng một thời điểm, bản ghi A có thể đang được ghi, bản ghi B đang được biến đổi và bản ghi C đang được đọc.
- **Song song trên phân vùng dữ liệu (data/partition parallelism):** cùng một phép xử lý được áp dụng đồng thời lên nhiều phần dữ liệu độc lập. Ví dụ, bốn worker cùng chuẩn hóa giao dịch nhưng mỗi worker nhận một phân vùng khác nhau.

Hai cách này giải quyết hai loại giới hạn khác nhau và thường được kết hợp. Bài học thuộc chương **Lập lịch** của module **DATAFLOW_PROGRAMMING**, tập trung vào cách phân công công việc cho actor/worker, khai thác quan hệ phụ thuộc, kiểm soát hàng đợi, backpressure, thứ tự và hiệu năng. Các ví dụ sử dụng Java 17, **CompletableFuture** và tư duy của Reactive Streams.

## 1. Hai chiều song song

Hãy hình dung một pipeline xử lý đơn hàng có ba giai đoạn:

1. Đọc đơn hàng từ nguồn.
2. Chuẩn hóa và kiểm tra dữ liệu.
3. Ghi kết quả sang hệ thống đích.

Các giai đoạn của **một đơn hàng** vẫn có quan hệ phụ thuộc: phải đọc xong mới kiểm tra, kiểm tra xong mới ghi. Nhưng khi có nhiều đơn hàng, chúng có thể nằm ở các giai đoạn khác nhau cùng lúc:

```mermaid
flowchart LR
    subgraph Read["Giai đoạn đọc"]
        R1["Đọc đơn B"]
        R2["Đọc đơn C"]
    end
    subgraph Transform["Giai đoạn biến đổi"]
        T1["Kiểm tra đơn A"]
    end
    subgraph Write["Giai đoạn ghi"]
        W1["Ghi đơn trước đó"]
    end
    Read --> Transform --> Write
```

Đây là **pipeline parallelism**: song song theo chiều các giai đoạn. Nó tận dụng thời gian chờ hoặc tài nguyên chuyên biệt của từng bước, nhưng không xóa bỏ phụ thuộc của một phần tử.

Với **data parallelism**, ta giữ nguyên một giai đoạn xử lý, chia dữ liệu thành nhiều phân vùng rồi chạy cùng phép tính trên các phân vùng:

```mermaid
flowchart TD
    A["Tập giao dịch"] --> P["Chia phân vùng"]
    P --> W1["Worker 1<br/>cùng phép biến đổi"]
    P --> W2["Worker 2<br/>cùng phép biến đổi"]
    P --> W3["Worker 3<br/>cùng phép biến đổi"]
    W1 --> M["Gộp kết quả"]
    W2 --> M
    W3 --> M
```

Mỗi worker thực hiện cùng logic nhưng trên dữ liệu khác nhau. Nếu các phân vùng độc lập và có kích thước tương đối cân bằng, ta có thể tăng thông lượng bằng cách bổ sung worker hoặc processor.

### Phân biệt đơn vị được song song hóa

| Tiêu chí | Song song giữa các giai đoạn | Song song trên phân vùng dữ liệu |
| --- | --- | --- |
| Đơn vị song song | Giai đoạn/toán tử khác nhau | Nhiều phần dữ liệu của cùng toán tử |
| Ví dụ | Đọc, biến đổi, ghi hoạt động chồng lấp | Nhiều worker cùng lọc giao dịch |
| Phụ thuộc chính | Thứ tự giai đoạn trong một phần tử | Tính độc lập giữa các phân vùng |
| Tài nguyên | Có thể dùng executor hoặc phần cứng riêng cho từng stage | Nhiều worker thực hiện cùng loại công việc |
| Lợi ích chính | Giảm thời gian nhàn rỗi giữa các stage, tăng throughput của pipeline | Tăng năng lực xử lý của một stage bằng cách chia dữ liệu |
| Rủi ro chính | Stage chậm tạo backlog ở phía trước | Phân vùng lệch tải, state/khóa bị chia sai |
| Cách gộp | Chuyển kết quả sang stage kế tiếp | Gộp kết quả cục bộ hoặc giữ các phân vùng độc lập |

**Concurrency và parallelism không hoàn toàn giống nhau.** Concurrency là nhiều công việc có tiến độ đan xen trong cùng khoảng thời gian; parallelism là nhiều công việc thực sự chạy đồng thời trên các đơn vị thực thi khác nhau. Một pipeline bất đồng bộ có thể concurrent ngay cả khi chỉ có một CPU core.

## 2. Song song giữa các giai đoạn: pipeline parallelism

Trong pipeline, mỗi giai đoạn có thể có hàng đợi đầu vào và một hoặc nhiều worker. Khi một phần tử hoàn thành stage A, nó được chuyển sang stage B; trong khi đó stage A có thể bắt đầu phần tử kế tiếp.

```mermaid
flowchart LR
    S["Source"] --> Q1["Queue 1"]
    Q1 --> A["Stage A<br/>đọc"]
    A --> Q2["Queue 2"]
    Q2 --> B["Stage B<br/>biến đổi"]
    B --> Q3["Queue 3"]
    Q3 --> C["Stage C<br/>ghi"]
    C --> D["Sink"]
```

Ví dụ, giả sử:

- Stage đọc mất 2 ms cho mỗi bản ghi;
- Stage biến đổi mất 5 ms;
- Stage ghi mất 3 ms.

Nếu xử lý một bản ghi từ đầu đến cuối theo cách tuần tự, thời gian xử lý lý tưởng của bản ghi đó là:

\[
L = 2 + 5 + 3 = 10\ \text{ms}
\]

Với pipeline có thể chồng lấp ba giai đoạn, một bản ghi vẫn cần đi qua cả ba stage, nên latency của nó xấp xỉ tổng thời gian các stage (chưa tính queue và overhead). Nhưng khi pipeline đã đầy, mỗi 5 ms có thể hoàn thành một bản ghi nếu stage biến đổi là nút thắt và các stage khác đủ năng lực. Throughput dài hạn bị giới hạn bởi stage chậm nhất.

Với một worker mỗi stage, thời gian phục vụ của stage i là s_i, năng lực lý tưởng của stage đó là:

\[
\mu_i = \frac{1}{s_i}
\]

Thông lượng tối đa của pipeline bị chặn bởi:

\[
X \leq \min_i(\mu_i)
      = \frac{1}{\max_i(s_i)}
\]

Trong ví dụ, năng lực các stage lần lượt là 500, 200 và khoảng 333 bản ghi/giây. Stage biến đổi giới hạn pipeline ở khoảng 200 bản ghi/giây trong điều kiện lý tưởng.

### Tăng số worker cho một stage

Nếu stage B có m_B worker tương đương và công việc có thể phân chia độc lập, năng lực lý tưởng của nó có thể tăng gần m_B/s_B. Với mỗi stage có số worker m_i:

\[
X \leq \min_i\left(\frac{m_i}{s_i}\right)
\]

Đây là cận lý tưởng, giả định worker không tranh chấp tài nguyên và overhead truyền dữ liệu không đáng kể. Trong hệ thống thực, thêm worker có thể không tăng throughput nếu bottleneck nằm ở database, network, lock hoặc một stage khác.

### Khi nào pipeline parallelism hữu ích?

- Các giai đoạn có thời gian xử lý đáng kể và có thể chồng lấp.
- Các giai đoạn sử dụng tài nguyên khác nhau, ví dụ đọc I/O, xử lý CPU, ghi mạng.
- Nguồn có nhiều phần tử hoặc batch để stage trước tiếp tục làm việc khi stage sau xử lý phần tử cũ.
- Có thể đưa dữ liệu qua queue mà không phá vỡ ngữ nghĩa thứ tự cần thiết.

Pipeline parallelism ít hữu ích khi chỉ có một phần tử và mọi giai đoạn phụ thuộc tuần tự, hoặc khi stage sau phải đợi toàn bộ batch của stage trước mới được bắt đầu. Trong các trường hợp đó, không có nhiều công việc độc lập để chồng lấp.

## 3. Song song trên phân vùng dữ liệu: data parallelism

Data parallelism giữ nguyên phép biến đổi nhưng chia tập đầu vào thành các phân vùng. Mỗi worker nhận một partition và xử lý cùng logic:

```text
Input: [r1, r2, r3, r4, r5, r6, r7, r8]

Partition 1: [r1, r2] -> Worker 1 -> kết quả 1
Partition 2: [r3, r4] -> Worker 2 -> kết quả 2
Partition 3: [r5, r6] -> Worker 3 -> kết quả 3
Partition 4: [r7, r8] -> Worker 4 -> kết quả 4

Kết quả cuối = merge/reduce các kết quả partition
```

Nếu phép xử lý trên từng phần tử độc lập, mỗi worker có thể làm việc mà không cần đồng bộ với worker khác cho từng bản ghi. Khi cần kết quả tổng, ta kết hợp các kết quả cục bộ bằng reduce/aggregate.

### Chọn chiến lược phân vùng

| Chiến lược | Cách chia | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| Round-robin | Luân phiên phần tử cho các partition | Phân phối số lượng khá đều khi chi phí mỗi phần tử tương tự | Khó giữ locality hoặc thứ tự theo khóa |
| Hash partitioning | hash(key) mod N | Các phần tử cùng khóa về cùng partition | Key nóng có thể tạo partition lệch tải; thay N có thể đổi ánh xạ |
| Range partitioning | Chia theo khoảng giá trị | Có thể giữ thứ tự theo range và hỗ trợ truy vấn theo miền | Phân bố dữ liệu lệch làm một range quá tải |
| Fixed-size chunk | Chia thành các lô có kích thước cố định | Đơn giản, dễ điều khiển kích thước batch | Chi phí xử lý từng phần tử không đều vẫn gây skew |
| Dynamic work queue | Worker lấy partition tiếp theo khi rảnh | Thích nghi tốt khi thời lượng tác vụ biến động | Cần quản lý retry, thứ tự và tính duy nhất của việc nhận task |

Nếu các bản ghi cùng accountId phải được cập nhật theo thứ tự, hash partitioning theo accountId giúp chúng đi cùng một partition logic. Nếu chia round-robin, hai sự kiện của cùng tài khoản có thể chạy song song và cập nhật sai thứ tự.

### Phân vùng không có nghĩa là mỗi partition luôn độc lập

Trước khi chia dữ liệu, cần xác định phụ thuộc:

- Nếu mỗi phần tử độc lập, có thể chia tùy ý rồi gộp kết quả.
- Nếu phụ thuộc theo khóa, cần đưa cùng khóa tới cùng partition hoặc đồng bộ state tương ứng.
- Nếu cần tổng toàn cục, thường phải có giai đoạn reduce/merge sau khi xử lý cục bộ.
- Nếu cần thứ tự toàn cục, phải có bước sắp xếp hoặc giao thức sequence; partitioning tự nó không tạo ra thứ tự toàn cục.

## 4. Kết hợp pipeline parallelism và data parallelism

Hai kiểu song song thường bổ trợ nhau. Ta có thể chia một stage thành nhiều worker, đồng thời cho các stage khác nhau chồng lấp:

```mermaid
flowchart LR
    S["Source"] --> Q1["Queue"]
    Q1 --> R1["Read worker 1"]
    Q1 --> R2["Read worker 2"]
    R1 --> Q2["Transform queue"]
    R2 --> Q2
    Q2 --> T1["Transform worker 1"]
    Q2 --> T2["Transform worker 2"]
    Q2 --> T3["Transform worker 3"]
    T1 --> Q3["Write queue"]
    T2 --> Q3
    T3 --> Q3
    Q3 --> W1["Write worker"]
    W1 --> D["Sink"]
```

Đây là pipeline trong đó:

- Đọc, biến đổi và ghi là các stage nối tiếp theo phụ thuộc dữ liệu;
- Stage biến đổi có ba worker chạy cùng một phép biến đổi trên các phần tử khác nhau;
- Các queue tách stage để cho phép chồng lấp và hấp thụ burst ngắn.

Một cấu hình như vậy có thể tăng throughput nếu stage biến đổi là bottleneck và ba worker thực sự có đủ CPU/memory. Nếu bottleneck là sink ghi dữ liệu, tăng worker ở stage biến đổi chỉ làm queue ghi dài hơn.

### Ví dụ tính năng lực theo stage

| Stage | Thời gian mỗi phần tử/worker | Số worker | Năng lực lý tưởng |
| --- | ---: | ---: | ---: |
| Read | 2 ms | 1 | 500 phần tử/s |
| Transform | 5 ms | 3 | 600 phần tử/s |
| Write | 3 ms | 1 | khoảng 333 phần tử/s |

Throughput pipeline tối đa theo các giả định đơn giản bị giới hạn bởi:

\[
X \leq \min(500,600,333) = 333\ \text{items/s}
\]

Stage write là bottleneck. Tăng worker transform thêm nữa không giúp pipeline vượt 333 items/s. Có thể cần tối ưu sink, tăng năng lực ghi hoặc batch write nếu hợp đồng đích cho phép.

### Chia batch hay chia phần tử?

Batching có thể giảm overhead mỗi lần gọi dịch vụ hoặc ghi database. Nhưng batch quá lớn làm tăng latency, bộ nhớ và thời gian chờ để đủ batch. Batch quá nhỏ có thể làm chi phí điều phối chiếm tỷ lệ lớn. Chọn kích thước batch theo:

- Thời gian gom batch tối đa;
- Kích thước payload và bộ nhớ;
- Khả năng xử lý song song của downstream;
- Ngữ nghĩa thứ tự và tính nguyên tử;
- Hành vi retry nếu một batch thất bại.

## 5. Lập lịch: ai chạy, chạy khi nào và trên tài nguyên nào?

Lập lịch trong dataflow quyết định actor/task nào được chạy khi các phụ thuộc đã sẵn sàng và tài nguyên có thể cấp phát. Với hai chiều song song, scheduler cần quyết định cả:

1. **Lịch giữa các stage:** khi nào chuyển dữ liệu từ queue của stage trước sang stage sau, và phân bổ bao nhiêu worker cho mỗi stage.
2. **Lịch giữa các partition:** partition nào được worker xử lý tiếp, partition nào cần giữ thứ tự hoặc affinity.

### Static scheduling và dynamic scheduling

**Static scheduling** xác định lịch hoặc cách phân công trước khi chạy, dựa trên đồ thị và thông tin đã biết. Nó hữu ích khi workload và quan hệ phụ thuộc ổn định, chẳng hạn SDF có production/consumption rate cố định. Lịch tĩnh có thể giảm overhead điều phối và giúp ước lượng buffer.

**Dynamic scheduling** chọn công việc trong lúc chạy dựa trên queue, trạng thái worker, độ sẵn sàng của token và tải hiện tại. Nó phù hợp với workload có thời gian xử lý biến động, số tác vụ phát sinh theo dữ liệu hoặc môi trường phân tán. Đổi lại, cần quản lý overhead, fairness, retry và trạng thái.

Một hệ thống có thể dùng lịch tĩnh ở cấp topology nhưng dynamic scheduling ở cấp task/partition. Ví dụ, pipeline có ba stage cố định, nhưng worker của stage transform lấy partition từ một hàng đợi dùng chung.

### Các chính sách phân công thường gặp

- **Round-robin:** lần lượt gán task cho worker. Đơn giản khi task tương đối đồng đều.
- **Work stealing:** worker rảnh lấy task từ queue của worker khác. Hữu ích khi thời gian xử lý không đều.
- **Affinity scheduling:** cố định cùng key/partition vào worker hoặc vùng state nhất định để giữ locality và giảm chuyển state.
- **Priority scheduling:** ưu tiên task theo deadline, loại công việc hoặc mức quan trọng; cần tránh starvation cho task ưu tiên thấp.
- **Batch scheduling:** gom nhiều phần tử thành một đơn vị để giảm overhead, đổi lại tăng latency chờ gom.

Không có chính sách tối ưu cho mọi workload. Cần chọn theo chi phí xử lý, yêu cầu thứ tự, trạng thái cục bộ, độ trễ và tính công bằng.

## 6. Queue, backpressure và cân bằng tốc độ

Queue giữa các stage giúp tách tốc độ xử lý, nhưng cũng có thể che giấu bottleneck. Nếu stage A tạo dữ liệu nhanh hơn stage B tiêu thụ, queue giữa chúng tăng dần:

```mermaid
flowchart LR
    A["Stage A<br/>500 items/s"] --> Q["Queue<br/>tăng dần"]
    Q --> B["Stage B<br/>200 items/s"]
```

Trong ví dụ, đầu vào vượt năng lực stage B khoảng 300 items/s. Nếu không giới hạn queue, bộ nhớ có thể tăng không giới hạn và latency ngày càng cao.

**Backpressure** truyền tín hiệu về phía upstream để điều tiết lượng dữ liệu phát ra khi downstream không theo kịp. Tùy framework, cơ chế có thể là demand theo số phần tử, bounded channel, semaphore, giới hạn concurrency hoặc từ chối admission.

Các nguyên tắc:

- Dùng queue có giới hạn phù hợp với kích thước payload và thời gian chờ cho phép.
- Khi queue đầy, xác định rõ hành vi: chặn producer, giảm demand, từ chối, ghi tạm hoặc drop theo chính sách.
- Không coi tăng buffer là cách giải quyết throughput dài hạn nếu consumer luôn chậm hơn producer.
- Đo queue depth, thời gian chờ, tốc độ enqueue/dequeue và số lần bị backpressure.
- Giới hạn số partition/task đang hoạt động để tránh mở quá nhiều state và kết nối cùng lúc.

### Bounded concurrency không đồng nghĩa bounded queue

Giới hạn số tác vụ đang chạy giúp bảo vệ tài nguyên, nhưng nếu ứng dụng vẫn tạo hàng triệu future và xếp chúng vào một queue không giới hạn, bộ nhớ vẫn có thể cạn. Cần kiểm soát cả **admission**, **số tác vụ đang chạy** và **số tác vụ đang chờ**.

Với Java CompletableFuture, executor mặc định của supplyAsync không phải là cơ chế backpressure. CompletableFuture cũng không tự giới hạn số future được tạo. Ứng dụng cần semaphore, bounded executor, demand-aware publisher hoặc một cơ chế admission riêng.

Trong Reactive Streams, subscriber dùng request(n) để báo số phần tử mà nó sẵn sàng nhận thêm. Demand này hỗ trợ điều tiết luồng giữa publisher và subscriber; nó **không tự quyết định có bao nhiêu worker chạy song song**. Một operator bất đồng bộ có thể giới hạn số inner task đang hoạt động và lượng prefetch riêng. Nếu mỗi phần tử tạo nhiều tác vụ con, cần giới hạn cả concurrency của các tác vụ con để demand ở ngoài không bị biến thành một lượng công việc nội bộ không giới hạn. Các thư viện thường cung cấp operator song song hoặc tham số concurrency, nhưng tên gọi và cách truyền demand khác nhau; hãy kiểm tra hợp đồng của thư viện đang dùng.

## 7. Thứ tự và state khi chia partition

Song song dữ liệu có thể làm thay đổi thứ tự hoàn tất. Nếu các partition độc lập và đầu ra chỉ cần tập kết quả, có thể không cần khôi phục thứ tự toàn cục. Nếu cần thứ tự theo khóa hoặc vị trí, phải đưa điều kiện đó vào cách phân vùng và cách gộp.

| Yêu cầu | Thiết kế phù hợp |
| --- | --- |
| Thứ tự theo accountId | Hash partition theo accountId, xử lý tuần tự trong từng key/partition |
| Không cần thứ tự, chỉ cần tổng | Aggregate cục bộ rồi reduce kết quả |
| Cần thứ tự đầu vào ban đầu | Gắn sequence/index, reorder ở điểm hợp |
| State lớn theo khóa | State store phân vùng, quản lý TTL/checkpoint |
| Cần join dữ liệu từ nhiều nguồn theo key | Co-partition theo cùng khóa hoặc shuffle tới partition chung |

### Data skew

Nếu một partition có nhiều dữ liệu hoặc nhiều key nóng hơn các partition khác, một số worker sẽ hoàn tất sớm trong khi worker chứa partition nặng vẫn bận. Đây là **data skew**. Thêm worker không tự giải quyết nếu partition nặng không thể chia nhỏ hoặc một key bắt buộc phải tuần tự.

Biện pháp có thể gồm:

- Chọn khóa phân vùng phù hợp với phân bố thực tế;
- Chia nhỏ partition lớn hoặc dùng dynamic work queue cho task độc lập;
- Xử lý key nóng bằng chiến lược hai giai đoạn (partial aggregate rồi merge) nếu phép gộp cho phép;
- Theo dõi thời gian xử lý, kích thước và queue depth theo partition;
- Giữ đúng thứ tự/state theo key khi nghiệp vụ yêu cầu.

Không nên đổi khóa phân vùng chỉ để cân bằng tải mà quên rằng nó có thể phá vỡ key affinity hoặc thứ tự của state.

## 8. Ví dụ Java 17: song song giữa các giai đoạn bằng CompletableFuture

Đoạn code sau tạo một chuỗi phụ thuộc cho từng đơn hàng: đọc → chuẩn hóa → ghi. Mỗi stage dùng một executor riêng. Các stage của **cùng một đơn hàng** chạy theo quan hệ phụ thuộc; nhưng nhiều đơn hàng có thể đồng thời nằm ở các stage khác nhau.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class StageParallelismDemo {
    record RawOrder(String id, String rawAmount) {}
    record Order(String id, long amountCents) {}

    static RawOrder read(String id) {
        return new RawOrder(id, "1250");
    }

    static Order normalize(RawOrder raw) {
        return new Order(raw.id(), Long.parseLong(raw.rawAmount()));
    }

    static String write(Order order) {
        return "saved:" + order.id() + ":" + order.amountCents();
    }

    public static void main(String[] args) {
        ExecutorService readPool = Executors.newFixedThreadPool(2);
        ExecutorService transformPool = Executors.newFixedThreadPool(3);
        ExecutorService writePool = Executors.newFixedThreadPool(2);

        try {
            List<String> ids = List.of("O-1", "O-2", "O-3", "O-4");

            List<CompletableFuture<String>> jobs = ids.stream()
                .map(id -> CompletableFuture
                    .supplyAsync(() -> read(id), readPool)
                    .thenApplyAsync(StageParallelismDemo::normalize,
                        transformPool)
                    .thenApplyAsync(StageParallelismDemo::write,
                        writePool))
                .toList();

            // Chờ tất cả công việc; list giữ thứ tự ID ban đầu.
            CompletableFuture.allOf(
                jobs.toArray(new CompletableFuture<?>[0])
            ).join();

            List<String> results = jobs.stream()
                .map(CompletableFuture::join)
                .toList();

            results.forEach(System.out::println);
        } finally {
            readPool.shutdown();
            transformPool.shutdown();
            writePool.shutdown();
        }
    }
}
```

Kết quả minh họa:

```text
saved:O-1:1250
saved:O-2:1250
saved:O-3:1250
saved:O-4:1250
```

Điều cần quan sát:

1. thenApplyAsync chuyển mỗi bước sang executor của stage tương ứng.
2. Một đơn hàng phải hoàn thành read trước normalize, rồi mới write.
3. Khi đơn hàng O-1 đang ở stage write, O-2 có thể ở transform và O-3 có thể ở read.
4. allOf là barrier đợi tất cả future. Việc lấy kết quả theo danh sách jobs giữ thứ tự đầu vào trong list, không phải thứ tự hoàn tất.

Đây là ví dụ nhỏ để thấy cách biểu diễn pipeline. Các executor tạo bằng newFixedThreadPool dùng queue chờ không giới hạn; không nên sao chép cấu hình này cho tải lớn mà không có admission control. CompletableFuture không tự cung cấp backpressure; hệ thống thực cần giới hạn số yêu cầu được nhận và số tác vụ chờ ở từng stage.

## 9. Ví dụ Java 17: song song trên phân vùng dữ liệu

Ví dụ sau áp dụng cùng một phép biến đổi/tổng hợp lên nhiều chunk của danh sách. Mỗi chunk là một partition được gửi tới worker pool; kết quả cục bộ được cộng lại:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class PartitionParallelismDemo {
    static List<List<Integer>> partition(List<Integer> input, int size) {
        List<List<Integer>> parts = new ArrayList<>();
        for (int start = 0; start < input.size(); start += size) {
            int end = Math.min(start + size, input.size());
            parts.add(List.copyOf(input.subList(start, end)));
        }
        return parts;
    }

    static long processPartition(List<Integer> values) {
        // Cùng một phép tính được chạy trên mỗi partition.
        return values.stream()
            .filter(value -> value % 2 == 0)
            .mapToLong(value -> (long) value * value)
            .sum();
    }

    public static void main(String[] args) {
        List<Integer> input = List.of(
            1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12
        );
        List<List<Integer>> partitions = partition(input, 3);

        ExecutorService workers = Executors.newFixedThreadPool(4);
        try {
            List<CompletableFuture<Long>> partials = partitions.stream()
                .map(part -> CompletableFuture.supplyAsync(
                    () -> processPartition(part), workers
                ))
                .toList();

            CompletableFuture.allOf(
                partials.toArray(new CompletableFuture<?>[0])
            ).join();

            long total = partials.stream()
                .mapToLong(CompletableFuture::join)
                .sum();

            System.out.println("Partitions: " + partitions);
            System.out.println("Partial sums: " + partials.stream()
                .map(CompletableFuture::join).toList());
            System.out.println("Total: " + total);
        } finally {
            workers.shutdown();
        }
    }
}
```

Kết quả:

```text
Partitions: [[1, 2, 3], [4, 5, 6], [7, 8, 9], [10, 11, 12]]
Partial sums: [4, 52, 64, 244]
Total: 364
```

Ở đây, mọi partition chạy cùng processPartition, nhưng trên phần tử khác nhau. Phép tổng hợp cục bộ có thể gộp bằng phép cộng vì tổng số nguyên trong miền không tràn có tính kết hợp. List partials giữ thứ tự partition ban đầu; nếu chỉ cần tổng cuối, thứ tự đó không ảnh hưởng đến giá trị.

Trong thực tế, cần cân nhắc kích thước partition và chi phí điều phối. Chunk quá nhỏ làm tăng số task và overhead; chunk quá lớn có thể gây skew và giảm khả năng cân bằng tải. Ví dụ dùng long; dữ liệu có nguy cơ vượt giới hạn kiểu cần có chính sách overflow hoặc kiểu số phù hợp.

## 10. Kết hợp cả hai kiểu song song

Một ứng dụng thực có thể dùng pipeline nhiều stage, mỗi stage lại có nhiều partition worker:

```text
Source
  -> Read stage (2 workers)
  -> Normalize stage (4 workers, partition by customerId)
  -> Aggregate stage (3 workers, keyed state)
  -> Write stage (2 workers, batched sink)
```

Thiết kế này đặt ra các câu hỏi:

- Các worker ở cùng stage có thực sự xử lý độc lập không?
- Các stage có cùng partition key không, hay cần shuffle dữ liệu giữa stage?
- Khi đổi partition count, state được di chuyển hoặc tái phân vùng thế nào?
- Có cần thứ tự theo key xuyên suốt nhiều stage không?
- Stage nào là bottleneck và queue nào đang tích tụ?
- Kết quả aggregate có thể merge song song hay phải tuần tự?

### Khi cần shuffle giữa các stage

Stage đọc có thể phân vùng theo sourceId, trong khi stage tổng hợp cần phân vùng theo customerId. Khi đó dữ liệu phải được **repartition/shuffle** để mọi bản ghi cùng customer được chuyển tới cùng partition logic. Shuffle có chi phí serialize, network, buffer và có thể thay đổi thứ tự đến.

Nếu stage kế tiếp cần state theo key, việc shuffle là một phần của tính đúng đắn chứ không chỉ là tối ưu. Sau shuffle, cần dùng key và sequence/version để duy trì đúng semantics.

### Cân bằng số worker theo bottleneck

Không nhất thiết mọi stage có cùng số worker. Hãy đo:

- Service time và throughput của từng stage;
- CPU, memory, I/O và network utilization;
- Queue depth và queue wait time giữa các stage;
- Partition size, skew và thời gian xử lý dài nhất;
- Retry, timeout, cancellation và tỷ lệ lỗi.

Sau đó phân bổ worker theo năng lực cần thiết. Nếu stage I/O đang chờ mạng, tăng worker có thể hữu ích đến một ngưỡng; nếu stage CPU đã bão hòa, thêm worker có thể làm tranh chấp CPU nặng hơn.

## 11. Lỗi thường gặp và cách tránh

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Tăng worker cho stage không phải bottleneck | Queue ở stage sau vẫn tăng, tài nguyên bị lãng phí | Đo năng lực và queue theo stage trước khi scale |
| Chia dữ liệu mà bỏ qua phụ thuộc theo key | Cập nhật state sai thứ tự hoặc race condition | Partition theo key hoặc đồng bộ state |
| Dùng một queue không giới hạn giữa các stage | Bộ nhớ và latency tăng không kiểm soát | Bounded queue, admission control và backpressure |
| Chia partition quá nhỏ | Scheduling/serialization overhead lớn | Chọn chunk size cân bằng giữa overhead và khả năng phân phối |
| Chia partition quá lớn | Skew, worker rảnh phải chờ worker nặng | Dynamic task queue hoặc chia nhỏ workload phù hợp |
| Giữ thứ tự toàn cục không cần thiết | Buffer tăng, head-of-line blocking | Chỉ giữ thứ tự trong phạm vi nghiệp vụ yêu cầu |
| Gộp kết quả cục bộ bằng phép không kết hợp | Kết quả thay đổi khi đổi số worker | Dùng associative combiner hoặc giữ thứ tự tuần tự |
| Tạo nhiều future nhưng không giới hạn admission | Executor queue và heap tăng | Giới hạn số công việc đang chạy và đang chờ |
| Retry mà không có idempotency | Side effect hoặc aggregate bị tính trùng | Idempotency key, deduplication và checkpoint |
| Thay partition count mà không xử lý state | Mất locality hoặc trạng thái bị chia sai | Repartition state có version/checkpoint rõ ràng |

## 12. Bài tập tự kiểm tra

**Câu 1.** Một pipeline có các stage đọc, biến đổi và ghi. Khi đơn hàng A đang được ghi, đơn hàng B đang biến đổi. Đây là loại song song nào?

*Đáp án:* Song song giữa các giai đoạn (pipeline parallelism): các stage khác nhau cùng làm việc trên những phần tử khác nhau.

**Câu 2.** Bốn worker cùng thực hiện phép lọc giao dịch, mỗi worker nhận một partition khác nhau. Đây là loại song song nào?

*Đáp án:* Song song dữ liệu (data/partition parallelism): cùng một phép biến đổi được áp dụng lên nhiều phân vùng.

**Câu 3.** Stage A xử lý 1000 item/s, stage B xử lý 400 item/s và stage C xử lý 700 item/s. Throughput pipeline một worker mỗi stage bị giới hạn ở mức nào trong mô hình lý tưởng?

*Đáp án:* Tối đa 400 item/s, do stage B là bottleneck. Nếu đầu vào vẫn là 1000 item/s, queue trước B sẽ tăng nếu không có backpressure hoặc điều tiết.

**Câu 4.** Các sự kiện cùng accountId cập nhật số dư. Có thể chia round-robin rồi cho worker xử lý song song không?

*Đáp án:* Không an toàn nếu thứ tự cập nhật theo tài khoản có ý nghĩa. Nên partition theo accountId hoặc dùng cơ chế đồng bộ/sequence phù hợp.

**Câu 5.** Một stage có ba worker nhưng một partition chiếm 80% dữ liệu. Vì sao throughput không tăng gần ba lần?

*Đáp án:* Data skew khiến worker xử lý partition nặng trở thành bottleneck, trong khi các worker khác rảnh. Cần xem lại khóa/chia partition hoặc dùng partial aggregation nếu phép gộp cho phép.

**Câu 6.** Tạo 100.000 CompletableFuture rồi chỉ dùng fixed thread pool 4 worker có bảo đảm bộ nhớ được giới hạn không?

*Đáp án:* Không. Fixed thread pool giới hạn số thread nhưng queue chờ mặc định không giới hạn. Cần admission control/bounded queue hoặc xử lý theo lô có giới hạn.

## Ghi nhớ

**Song song giữa các giai đoạn** cho phép các stage khác nhau xử lý chồng lấp trên nhiều phần tử; **song song trên phân vùng dữ liệu** cho phép nhiều worker cùng thực hiện một phép biến đổi trên các phần dữ liệu độc lập. Một pipeline mạnh thường kết hợp cả hai: stage được nối theo phụ thuộc, bên trong stage có thể có nhiều partition worker.

Muốn tăng hiệu năng mà vẫn giữ đúng ngữ nghĩa, hãy xác định bottleneck, chọn khóa và chiến lược phân vùng, cấp worker theo năng lực từng stage, kiểm soát queue/backpressure, giữ thứ tự đúng phạm vi và quản lý state/retry. Số worker lớn hơn chỉ hữu ích khi công việc thực sự có thể chia nhỏ và tài nguyên downstream có thể tiếp nhận tốc độ xử lý tăng thêm.
