# Chia sẻ giả và ảnh hưởng của bố trí dữ liệu trên dòng cache

Trong chương trình đa luồng, hai luồng có thể cập nhật hai biến hoàn toàn khác nhau nhưng vẫn làm giảm hiệu năng của nhau. Nguyên nhân có thể nằm ở cách CPU quản lý cache: phần cứng thường theo dõi tính nhất quán của dữ liệu theo **dòng cache (cache line)**, không theo từng biến riêng lẻ. Nếu hai biến độc lập nằm trên cùng một dòng cache và được các lõi CPU khác nhau ghi luân phiên, quyền sở hữu dòng cache có thể liên tục chuyển giữa các lõi.

Hiện tượng đó gọi là **false sharing (chia sẻ giả)**. Các luồng không thực sự cần chia sẻ cùng một biến, nhưng bố trí dữ liệu khiến chúng tranh chấp cùng một đơn vị cache. Vì vậy, cách sắp xếp trường dữ liệu, căn chỉnh, padding và phân chia dữ liệu theo luồng có thể ảnh hưởng đáng kể đến throughput và latency.

Bài học thuộc chương **Mô hình bộ nhớ** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các ví dụ mô tả CPU đa lõi có cache coherent; kích thước dòng cache, giao thức coherence và công cụ đo cụ thể phụ thuộc kiến trúc và nền tảng.

## 1. Dòng cache là gì?

CPU thường không đọc hoặc ghi từng byte trực tiếp từ RAM cho mỗi lệnh. Nó sử dụng các tầng cache để giữ bản sao của những vùng dữ liệu có khả năng được dùng lại.

Một đơn vị dữ liệu thường được di chuyển hoặc theo dõi giữa cache và bộ nhớ được gọi là **cache line**. Khi CPU cần một địa chỉ, phần cứng thường nạp dòng cache chứa địa chỉ đó vào cache. Những byte lân cận cũng được đưa vào cùng dòng.

Ví dụ minh họa với cache line 64 byte:

~~~text
Một cache line:
+---------------------------------------------------------------+
| byte 0 ... byte 63                                             |
+---------------------------------------------------------------+

Các biến nhỏ nằm ở những offset khác nhau trong cùng dòng:
counter_A: offset 0..7
counter_B: offset 8..15
counter_C: offset 16..23
counter_D: offset 24..31
~~~

64 byte là kích thước phổ biến trên nhiều CPU hiện đại, nhưng không phải quy tắc chung cho mọi kiến trúc. Kích thước dòng cache và đơn vị coherence cần được xác nhận theo nền tảng thực tế.

### 1.1. Các tầng cache

Một hệ thống có thể có nhiều tầng cache:

- **L1 cache:** thường nhỏ và rất gần lõi CPU; nhiều thiết kế có cache L1 riêng cho từng lõi.
- **L2 cache:** thường lớn hơn L1; có thể riêng từng lõi hoặc được tổ chức theo cụm.
- **Last-level cache (LLC):** tầng cache cuối trước khi truy cập bộ nhớ chính; có thể được chia sẻ giữa nhiều lõi hoặc nhóm lõi.

~~~mermaid
flowchart TB
    C0["Core 0"] --> L10["L1 / L2 của Core 0"]
    C1["Core 1"] --> L11["L1 / L2 của Core 1"]
    C2["Core 2"] --> L12["L1 / L2 của Core 2"]
    L10 --> LLC["Last-level cache / cache liên kết"]
    L11 --> LLC
    L12 --> LLC
    LLC --> RAM["Bộ nhớ chính"]
~~~

Sơ đồ chỉ minh họa một kiểu tổ chức. Có CPU chia sẻ một số tầng cache, có CPU dùng cache riêng theo lõi hoặc theo cụm; không nên suy ra cấu trúc cụ thể chỉ từ tên L1/L2/L3.

### 1.2. Cache line và locality

Cache khai thác hai dạng locality phổ biến:

- **Temporal locality:** dữ liệu vừa được truy cập có khả năng được truy cập lại sớm.
- **Spatial locality:** dữ liệu ở gần vị trí vừa truy cập có khả năng cũng được sử dụng.

Cache line gom các byte lân cận để tận dụng spatial locality. Điều này có lợi khi chương trình đọc tuần tự một mảng, nhưng cũng tạo ra false sharing khi các luồng ghi những biến độc lập nằm gần nhau.

## 2. Cache coherence và quyền sở hữu dòng cache

Trên hệ thống đa lõi có cache coherent, nhiều lõi có thể giữ bản sao của cùng một dòng cache. Phần cứng cần duy trì quy tắc để các lõi không sử dụng những bản sao ghi mâu thuẫn nhau.

Một nguyên tắc phổ biến là khi một lõi muốn ghi vào dòng cache, nó phải có quyền ghi độc quyền hoặc thực hiện giao thức tương đương. Những bản sao có thể gây xung đột ở lõi khác sẽ bị vô hiệu hóa hoặc được cập nhật theo giao thức.

Nhiều CPU dùng giao thức thuộc họ MESI hoặc biến thể, với các trạng thái khái niệm như:

| Trạng thái | Ý nghĩa khái quát |
| --- | --- |
| **Modified (M)** | Dòng cache đã bị thay đổi tại cache này; bản sao cần được xử lý theo giao thức coherence. |
| **Exclusive (E)** | Cache này có bản sao độc quyền, chưa bị sửa so với trạng thái cần thiết của hệ thống. |
| **Shared (S)** | Có thể có nhiều cache cùng giữ bản sao chỉ đọc theo giao thức. |
| **Invalid (I)** | Bản sao tại cache này không còn hợp lệ để sử dụng trực tiếp. |

Đây là mô hình giải thích; giao thức thực tế có thể có trạng thái bổ sung và chi tiết khác. Điểm quan trọng đối với false sharing là **coherence thường vận hành ở mức cache line**. Một lõi ghi một byte có thể khiến bản sao của cả dòng tại lõi khác bị vô hiệu hóa, dù các lõi đang quan tâm tới những biến khác nhau trong dòng đó.

## 3. False sharing là gì?

**False sharing** xảy ra khi nhiều luồng truy cập các biến khác nhau nhưng những biến đó nằm trên cùng một cache line, và ít nhất một luồng thực hiện ghi khiến coherence phải phối hợp quyền sở hữu dòng.

Ví dụ:

~~~text
Cache line 0 (64 byte, minh họa):
+----------------------+----------------------+
| counter_A (8 bytes)  | counter_B (8 bytes)  |
+----------------------+----------------------+

Core 0 liên tục tăng counter_A
Core 1 liên tục tăng counter_B
~~~

Hai lõi không ghi cùng một biến. Tuy vậy, vì hai counter nằm trong cùng dòng cache, các thao tác ghi có thể làm dòng cache phải chuyển quyền sở hữu giữa Core 0 và Core 1.

~~~mermaid
sequenceDiagram
    participant C0 as Core 0
    participant C1 as Core 1
    participant H as Coherence system
    C0->>H: Yêu cầu quyền ghi cache line chứa counter_A
    H-->>C0: Cấp quyền ghi; bản sao xung đột ở C1 bị vô hiệu hóa
    C1->>H: Yêu cầu quyền ghi cùng line cho counter_B
    H-->>C1: Chuyển quyền; bản sao ở C0 bị vô hiệu hóa
    C0->>H: Ghi counter_A, cần lấy lại quyền
    H-->>C0: Dòng cache lại chuyển về C0
~~~

Hệ quả là dòng cache có thể liên tục "ping-pong" giữa các lõi. CPU phải trao đổi thông điệp coherence và chờ quyền sở hữu, làm giảm hiệu năng dù các biến ở cấp chương trình độc lập.

### 3.1. Vì sao gọi là chia sẻ giả?

Hai luồng không chủ ý trao đổi dữ liệu qua cùng một biến. Chúng chỉ tình cờ truy cập các địa chỉ khác nhau thuộc cùng đơn vị coherence. Việc chia sẻ xuất hiện ở cấp phần cứng do cách bố trí dữ liệu, không phải do ý nghĩa dữ liệu mà ứng dụng mong muốn.

### 3.2. Điều kiện thường gặp

False sharing thường cần các điều kiện:

1. Các biến độc lập nằm trên cùng cache line hoặc cùng đơn vị coherence liên quan.
2. Có ít nhất một luồng ghi vào một phần của dòng.
3. Những luồng chạy trên các lõi hoặc cache cần phối hợp coherence.
4. Tần suất truy cập đủ cao để chi phí chuyển quyền sở hữu trở nên đáng kể.

Nếu mọi luồng chỉ đọc dòng dữ liệu, chúng thường có thể cùng giữ bản sao Shared mà không gây ping-pong do ghi. Nếu chỉ một lõi truy cập, false sharing giữa các lõi không xuất hiện.

## 4. False sharing khác true sharing như thế nào?

**True sharing (chia sẻ thực)** xảy ra khi nhiều luồng thực sự truy cập cùng một vị trí dữ liệu hoặc cùng một biến dùng chung. **False sharing** xảy ra khi các luồng truy cập những vị trí khác nhau nhưng chung cache line.

| Đặc điểm | True sharing | False sharing |
| --- | --- | --- |
| Địa chỉ dữ liệu | Nhiều luồng dùng cùng vị trí/đối tượng | Mỗi luồng dùng vị trí khác nhau |
| Chia sẻ ở cấp logic ứng dụng | Có | Không nhất thiết |
| Coherence contention | Có thể xảy ra | Có thể xảy ra do cùng cache line |
| Giải pháp thường gặp | Giảm cập nhật chung, sharding, đồng bộ hoặc đổi thuật toán | Tách dữ liệu theo cache line, alignment, padding, phân vùng theo luồng |
| Ví dụ | Nhiều worker tăng cùng một bộ đếm toàn cục | Mỗi worker tăng counter riêng nhưng các counter liền kề trong một line |

Hai loại có thể cùng tồn tại. Ví dụ, một chương trình có một bộ đếm toàn cục bị true sharing và các bộ đếm riêng của worker lại bị false sharing.

### 4.1. False sharing không tự động là data race

Nếu hai luồng truy cập hai biến khác nhau và mỗi biến được sử dụng đúng quy tắc đồng bộ của môi trường, false sharing chủ yếu là vấn đề hiệu năng. Coherence vẫn duy trì tính nhất quán của các dòng cache theo giao thức phần cứng.

Data race là vấn đề truy cập bộ nhớ ở cấp mô hình thực thi: các thao tác xung đột trên cùng vị trí không được đồng bộ theo yêu cầu. False sharing không đòi hỏi hai luồng truy cập cùng vị trí; do đó không thể kết luận có data race chỉ từ việc hai biến cùng cache line.

Ngược lại, việc không có false sharing cũng không bảo đảm chương trình không có data race.

## 5. Ví dụ: các bộ đếm riêng của worker

Giả sử một chương trình có bốn worker. Mỗi worker tăng một bộ đếm riêng để theo dõi số tác vụ đã xử lý:

~~~text
counter[0]  // chỉ Worker 0 cập nhật
counter[1]  // chỉ Worker 1 cập nhật
counter[2]  // chỉ Worker 2 cập nhật
counter[3]  // chỉ Worker 3 cập nhật
~~~

Nếu các bộ đếm là số nguyên 8 byte được đặt liên tiếp, chúng có thể cùng nằm trên một cache line 64 byte:

~~~text
Một dòng cache:
+----------+----------+----------+----------+------------------+
| counter0 | counter1 | counter2 | counter3 | phần còn lại     |
|  8 byte  |  8 byte  |  8 byte  |  8 byte  |                  |
+----------+----------+----------+----------+------------------+
     ^          ^          ^          ^
   Core 0     Core 1     Core 2     Core 3
~~~

Mỗi worker cập nhật biến riêng, nhưng bốn worker có thể tranh chấp cùng dòng cache. Nếu bộ đếm được cập nhật rất thường xuyên, chi phí coherence có thể chiếm phần đáng kể thời gian thực thi.

Một bố trí khác dành riêng dòng cache cho mỗi bộ đếm:

~~~text
Cache line 0: [counter0][padding............................]
Cache line 1: [counter1][padding............................]
Cache line 2: [counter2][padding............................]
Cache line 3: [counter3][padding............................]
~~~

Khi các counter thực sự được căn chỉnh và đặt trên các dòng riêng, Worker 0 có thể cập nhật counter0 mà không làm vô hiệu hóa dòng chứa counter1, counter2 hoặc counter3.

Đây là bố trí khái niệm. Padding cần dựa trên kích thước coherence line và alignment của nền tảng; chỉ thêm một số byte tùy ý chưa chắc tách được hai biến khỏi cùng dòng.

## 6. Alignment và padding để tránh false sharing

### 6.1. Căn chỉnh theo cache line

Để tách dữ liệu, cần bảo đảm địa chỉ bắt đầu của mỗi đơn vị được căn chỉnh theo ranh giới cache line và khoảng cách giữa các đơn vị đủ lớn để chúng không dùng chung dòng.

Ví dụ khái niệm với cache line 64 byte:

~~~text
slot_stride = 64 bytes
slot[0] starts at an address divisible by 64
slot[1] starts at slot[0] + 64
slot[2] starts at slot[1] + 64
~~~

Trong triển khai, kích thước dòng cache không nên hard-code nếu phần mềm chạy trên nhiều nền tảng. Cần dùng thông tin nền tảng hoặc một abstraction được dự án lựa chọn. Cũng cần xác minh allocator thực sự trả vùng có alignment yêu cầu.

### 6.2. Padding giữa các trường

Padding là byte không mang dữ liệu nghiệp vụ, được đặt giữa các trường hoặc phần tử để thay đổi vị trí tương đối của chúng. Mục đích là đưa những dữ liệu được ghi độc lập bởi các lõi vào những cache line khác nhau.

Ví dụ cấu trúc khái niệm:

~~~text
struct WorkerCounter:
    value: 8 bytes
    padding: enough bytes to occupy a separate cache line
~~~

Nếu mảng chứa các cấu trúc này, mỗi phần tử cần có stride và alignment thích hợp. Chỉ padding bên trong cấu trúc mà không căn chỉnh phần tử đầu tiên hoặc không bảo đảm stride có thể chưa đủ.

### 6.3. Padding không phải giải pháp miễn phí

Tách mỗi bộ đếm 8 byte thành một vùng 64 byte làm tăng footprint bộ nhớ đáng kể. Hệ quả có thể gồm:

- Tăng dung lượng cache cần dùng.
- Giảm số phần tử nằm trong cùng cache line khi đọc tuần tự.
- Tăng áp lực TLB nếu dữ liệu trải rộng trên nhiều trang.
- Tăng dung lượng heap và chi phí khởi tạo/copy.
- Làm giảm locality nếu các trường vốn thường được truy cập cùng nhau bị tách xa.

Vì vậy, padding nên áp dụng cho dữ liệu nóng và có bằng chứng false sharing, thay vì đệm mọi trường dữ liệu trong chương trình.

## 7. Bố trí dữ liệu theo quyền sở hữu của luồng

Một cách hiệu quả để tránh false sharing là thiết kế dữ liệu theo **quyền sở hữu (ownership)**:

- Mỗi worker có vùng dữ liệu riêng để cập nhật.
- Worker chỉ ghi vào phần dữ liệu do nó sở hữu trong giai đoạn xử lý.
- Việc tổng hợp kết quả diễn ra theo lô hoặc tại điểm đồng bộ.
- Dữ liệu chỉ được chia sẻ khi thật sự cần thiết.

Ví dụ:

~~~text
Worker 0 -> local_stats_0
Worker 1 -> local_stats_1
Worker 2 -> local_stats_2
Worker 3 -> local_stats_3

At aggregation point:
global_stats = sum(local_stats_0 ... local_stats_3)
~~~

Nếu mỗi vùng local_stats được tách khỏi vùng của worker khác theo cache line, các cập nhật thường xuyên có thể diễn ra độc lập. Sau một giai đoạn, chương trình tổng hợp kết quả bằng một lượt đọc hoặc thao tác reduction.

### 7.1. Sharding

**Sharding** là chia một trạng thái hoặc cấu trúc dùng chung thành nhiều phần nhỏ. Mỗi worker cập nhật shard riêng hoặc shard được chọn theo khóa; khi cần đọc tổng thể, hệ thống hợp nhất kết quả.

Ví dụ thay vì mọi worker tăng một bộ đếm toàn cục, mỗi worker tăng bộ đếm cục bộ. Cách này giảm true sharing trên bộ đếm toàn cục và có thể giảm false sharing nếu các bộ đếm cục bộ được bố trí đúng.

Đánh đổi:

- Đọc giá trị tổng hợp có thể cần cộng nhiều shard.
- Bộ nhớ dùng cho trạng thái tăng.
- Cần quy tắc khi worker kết thúc hoặc shard được chuyển giao.
- Nếu shard vẫn nằm cùng cache line, false sharing vẫn có thể tồn tại.

## 8. Array of Structures và Structure of Arrays

Cách tổ chức các trường dữ liệu ảnh hưởng tới những byte nằm cạnh nhau và những luồng nào truy cập chúng.

### 8.1. Array of Structures (AoS)

AoS lưu nhiều bản ghi, mỗi bản ghi chứa các trường của một đối tượng:

~~~text
records = [
    { position, velocity, status },
    { position, velocity, status },
    { position, velocity, status },
    ...
]
~~~

AoS phù hợp khi một luồng xử lý gần như toàn bộ trường của từng bản ghi. Nhưng nếu các luồng khác nhau cập nhật các trường hoặc các bản ghi liền kề, những trường nóng có thể nằm trên cùng cache line.

### 8.2. Structure of Arrays (SoA)

SoA lưu mỗi loại trường thành một mảng riêng:

~~~text
positions = [ ... ]
velocities = [ ... ]
statuses = [ ... ]
~~~

SoA có thể hữu ích khi một công việc xử lý cùng một trường trên nhiều phần tử, hoặc khi các luồng được phân công theo từng mảng. Nó giúp truy cập tuần tự và vectorization trong một số workload.

### 8.3. Không có bố trí luôn tốt hơn

| Đặc điểm | AoS | SoA |
| --- | --- | --- |
| Truy cập nhiều trường của một bản ghi | Thường thuận tiện | Có thể phải truy cập nhiều mảng |
| Quét một trường trên nhiều bản ghi | Có thể đọc cả những trường không cần | Có thể có locality tốt hơn |
| Phân vùng theo bản ghi | Dễ chia từng nhóm bản ghi | Cần chia các mảng theo cùng chỉ số |
| Nguy cơ false sharing | Có thể xảy ra giữa các bản ghi/trường lân cận | Có thể xảy ra ở ranh giới chunk hoặc giữa các phần tử liền kề |
| Tính phù hợp | Phụ thuộc cách truy cập | Phụ thuộc cách truy cập |

Chuyển từ AoS sang SoA không tự loại bỏ false sharing. Nếu hai worker ghi hai phần tử liền kề của cùng mảng, chúng vẫn có thể chia sẻ một cache line. Cần phân vùng theo ranh giới cache line hoặc dùng chunk đủ lớn.

## 9. Phân vùng công việc theo ranh giới cache line

Nếu nhiều worker cùng xử lý một mảng, cách chia chỉ số ảnh hưởng đến ranh giới ghi:

~~~text
Worker 0: elements 0 .. 99
Worker 1: elements 100 .. 199
~~~

Nếu phần tử 99 và 100 nằm trong cùng cache line, hai worker có thể ghi vào hai phần tử khác nhau nhưng vẫn chia sẻ dòng tại ranh giới chunk.

Một cách tổ chức là chọn điểm bắt đầu/kết thúc chunk sao cho ranh giới ghi được căn theo cache line, khi kích thước phần tử và layout cho phép:

~~~text
chunk_bytes = number_of_elements * element_size
chunk boundary is aligned to a cache-line boundary
~~~

Điều này đặc biệt hữu ích với mảng lớn được chia thành các vùng liên tiếp cho worker. Với cấu trúc phức tạp hoặc kích thước phần tử không chia hết cache line, cần tính toán ranh giới thực tế thay vì chỉ chia đều số phần tử.

### 9.1. Tránh hai worker cùng cập nhật ranh giới

Ngay cả khi mỗi worker sở hữu một khoảng chỉ số riêng, phần tử ở đầu/cuối khoảng vẫn có thể nằm chung dòng với phần tử của worker kế tiếp. Có thể:

- Làm tròn ranh giới chunk theo kích thước cache line.
- Thêm padding tại ranh giới nếu dữ liệu cho phép.
- Dùng block lớn hơn để chi phí ranh giới nhỏ so với tổng công việc.
- Chuyển sang local buffer rồi gộp sau.

## 10. Dữ liệu nóng và dữ liệu lạnh

**Hot data** là dữ liệu được truy cập thường xuyên trên đường thực thi quan trọng; **cold data** ít được truy cập hoặc chỉ được dùng ở một số tình huống.

Nếu trường nóng của nhiều worker nằm cạnh các trường lạnh hoặc metadata được cập nhật ở nơi khác, việc bố trí có thể gây cache traffic không cần thiết. Một số thiết kế tách:

- Trường nóng được đọc/ghi thường xuyên.
- Trường lạnh chỉ dùng khi cần.
- Metadata thay đổi theo luồng.
- Metadata chỉ đọc hoặc ít thay đổi.

Tách hot/cold có thể cải thiện locality và giảm false sharing nếu các trường được cập nhật độc lập. Tuy nhiên, tách quá nhiều có thể làm tăng số lần truy cập tới các vùng khác nhau, tăng indirection hoặc làm dữ liệu cần dùng cùng lúc bị phân tán.

## 11. Read-mostly data và false sharing

Nhiều luồng chỉ đọc cùng một cache line thường có thể giữ bản sao Shared mà không phải liên tục chuyển quyền ghi. Nhưng nếu một luồng ghi một trường khác trong cùng dòng, các bản sao của dòng tại những lõi đọc có thể bị vô hiệu hóa.

Ví dụ:

~~~text
Cache line:
  immutable_config   // nhiều luồng chỉ đọc
  update_counter     // một luồng thường xuyên ghi
~~~

Nếu hai trường nằm cùng dòng, việc cập nhật update_counter có thể làm các lõi phải tải lại dòng chứa immutable_config dù nội dung cấu hình không thay đổi.

Trong trường hợp đó, tách dữ liệu ít thay đổi khỏi dữ liệu thường xuyên ghi có thể giúp các bản sao read-mostly ổn định hơn.

## 12. Atomic operation không tự giải quyết false sharing

Một bộ đếm có thể cần atomic operation để nhiều luồng cập nhật cùng một giá trị đúng cách. Nhưng atomic chỉ bảo đảm ngữ nghĩa đồng bộ của thao tác trên biến theo memory model; nó không thay đổi kích thước cache line hoặc đơn vị coherence.

Ví dụ:

~~~text
atomic counter_A
atomic counter_B

Core 0 increments counter_A
Core 1 increments counter_B
~~~

Nếu hai atomic counter nằm trên cùng cache line, các thao tác read-modify-write vẫn có thể tranh chấp quyền sở hữu dòng. Chúng độc lập về địa chỉ nhưng coherence vẫn hoạt động theo cache line.

Cũng không nên bỏ atomic chỉ để giảm false sharing nếu nhiều luồng thật sự cùng cập nhật một biến. Trước tiên cần bảo đảm tính đúng đắn; sau đó tối ưu bố trí và thuật toán.

### 12.1. Memory fence và volatile cũng không phải cách chữa

Memory fence kiểm soát thứ tự quan sát các thao tác bộ nhớ theo memory model; volatile có ý nghĩa khác nhau tùy môi trường và thường không giải quyết contention do cache line. Những cơ chế này không tự tách hai biến khỏi cùng một dòng cache.

Muốn giảm false sharing, cần thay đổi layout, alignment, phân vùng hoặc tần suất cập nhật; không thể chỉ thêm fence hoặc đổi qualifier rồi kỳ vọng coherence contention biến mất.

## 13. Những trường hợp false sharing thường gặp

| Trường hợp | Vì sao có thể xảy ra |
| --- | --- |
| Bộ đếm riêng trong một mảng | Các phần tử liền kề nằm trong cùng cache line. |
| Trường thống kê trong cấu trúc worker | Mỗi worker ghi trường riêng nhưng các cấu trúc được đặt sát nhau. |
| Head/tail của hàng đợi | Hai luồng cập nhật chỉ số khác nhau nằm chung dòng. |
| Cờ trạng thái và bộ đếm | Một luồng cập nhật cờ, luồng khác tăng bộ đếm bên cạnh. |
| Ranh giới chunk của mảng | Hai worker ghi hai phần tử ở hai phía của ranh giới nhưng cùng cache line. |
| Metadata của allocator hoặc runtime | Nhiều luồng cập nhật các trường độc lập trong metadata gần nhau. |
| Read-mostly data cạnh counter | Một trường bị ghi làm vô hiệu hóa bản sao chứa trường chỉ đọc. |

Đây là các vị trí đáng kiểm tra khi profile cho thấy coherence traffic cao hoặc throughput không tăng khi thêm worker. Chúng không tự chứng minh false sharing; cần đo và kiểm tra địa chỉ/layout.

## 14. Phân biệt false sharing với các nguyên nhân chậm khác

Hiệu năng kém trong chương trình đa luồng có thể do nhiều nguyên nhân:

- **True sharing:** nhiều worker cập nhật cùng dữ liệu.
- **False sharing:** các worker cập nhật dữ liệu khác nhau trong cùng cache line.
- **Lock contention:** nhiều worker chờ cùng khóa.
- **Memory bandwidth saturation:** tổng lưu lượng đọc/ghi vượt khả năng bộ nhớ.
- **NUMA locality:** luồng truy cập vùng nhớ đặt gần node CPU khác.
- **Load imbalance:** một số worker có nhiều việc hơn những worker khác.
- **Synchronization overhead:** barrier, atomic hoặc giao tiếp giữa worker quá thường xuyên.

False sharing thường thể hiện qua coherence traffic hoặc cache-to-cache transfers trên các dòng bị ghi qua lại. Chỉ thấy cache miss cao chưa đủ kết luận vì cache miss cũng có thể do working set lớn hoặc truy cập ngẫu nhiên.

## 15. Đo và xác nhận false sharing

Trước khi thay đổi layout, cần xác định có đúng false sharing hay không.

### 15.1. So sánh hiệu năng theo số worker

Một dấu hiệu có thể quan sát:

- Một worker đạt throughput tốt.
- Thêm worker không cải thiện hoặc làm throughput giảm.
- CPU utilization cao nhưng công việc hữu ích tăng ít.
- Hiện tượng rõ hơn khi các worker cập nhật dữ liệu nhỏ, thường xuyên.

Đây chỉ là dấu hiệu, không phải bằng chứng. Lock contention, memory bandwidth hoặc scheduling cũng có thể tạo biểu hiện tương tự.

### 15.2. Profile cache coherence

Tùy CPU và công cụ, có thể quan sát:

- Cache-to-cache transfers.
- HITM hoặc sự kiện tương đương liên quan đến dòng cache bị sửa ở cache khác.
- Cache invalidation / ownership requests.
- Coherence traffic hoặc số lần line transfer.
- Địa chỉ vùng nhớ thường xuyên gây tranh chấp.

Tên event và cách diễn giải phụ thuộc kiến trúc. Một số profiler có chế độ phát hiện false sharing bằng cách liên hệ địa chỉ được truy cập với các luồng và cache line.

### 15.3. Kiểm tra layout và địa chỉ

Để xác minh, cần biết:

1. Địa chỉ bắt đầu của các trường/phần tử.
2. Kích thước từng trường.
3. Alignment và stride của cấu trúc/mảng.
4. Kích thước cache line hoặc coherence granularity.
5. Worker nào đọc/ghi từng địa chỉ.

Nếu hai địa chỉ được ghi bởi các lõi khác nhau nằm trong cùng cache line, đó là bằng chứng cấu trúc hỗ trợ giả thuyết false sharing. Cần tiếp tục đo để xác định mức ảnh hưởng hiệu năng.

### 15.4. Benchmark có kiểm soát

Một benchmark hữu ích nên so sánh:

- Layout ban đầu với layout đã padding/căn chỉnh.
- Cùng số worker, cùng dữ liệu và cùng khối lượng công việc.
- Nhiều lần chạy, có warm-up phù hợp.
- Cả throughput và latency.
- Bộ nhớ sử dụng và tác động tới cache/TLB.

Không nên thay đổi đồng thời thuật toán, số worker, layout và cách đồng bộ nếu mục tiêu là xác định riêng ảnh hưởng của false sharing.

## 16. Các cách giảm false sharing

### 16.1. Tách các biến được ghi độc lập

Đưa dữ liệu thường xuyên được ghi bởi các luồng khác nhau sang các cache line riêng bằng alignment và padding phù hợp.

### 16.2. Dùng dữ liệu cục bộ theo luồng

Mỗi worker tích lũy kết quả trong vùng riêng, sau đó tổng hợp theo lô. Cách này giảm số lần cập nhật vùng dùng chung.

### 16.3. Sharding trạng thái

Thay một cấu trúc cập nhật tập trung bằng nhiều shard. Mỗi worker hoặc nhóm worker có vùng dữ liệu riêng; phép tổng hợp diễn ra khi cần.

### 16.4. Phân vùng mảng theo cache line

Chọn ranh giới chunk sao cho hai worker không ghi vào cùng cache line ở điểm tiếp giáp. Với phần tử nhỏ, có thể cần làm tròn ranh giới theo số byte thay vì số phần tử.

### 16.5. Tách dữ liệu read-mostly và frequently-written

Đặt dữ liệu ít thay đổi ở vùng riêng với bộ đếm/cờ được cập nhật thường xuyên, để việc ghi không làm vô hiệu hóa các bản sao chỉ đọc.

### 16.6. Giảm tần suất ghi

Gom cập nhật vào biến cục bộ hoặc buffer, rồi ghi kết quả theo lô. Cách này giảm số lần yêu cầu quyền ghi cache line.

### 16.7. Cân nhắc cấu trúc dữ liệu khác

AoS, SoA, queue, ring buffer, sharded map hoặc per-worker state có thể tạo layout phù hợp hơn. Cần lựa chọn theo pattern truy cập thực tế, không theo tên kỹ thuật.

## 17. Đánh đổi khi tối ưu bố trí dữ liệu

Giảm false sharing không phải mục tiêu duy nhất. Layout cần cân bằng nhiều yếu tố:

| Thay đổi | Lợi ích tiềm năng | Chi phí/rủi ro |
| --- | --- | --- |
| Padding mỗi counter | Giảm chia sẻ cache line giữa worker | Tăng footprint và áp lực cache/TLB |
| Align mỗi worker slot | Ranh giới dòng rõ ràng | Phụ thuộc cache line size và allocator |
| Chuyển sang SoA | Quét trường liên tục, giảm tải dữ liệu không cần | Có thể làm thao tác theo đối tượng phức tạp hơn |
| Local accumulation | Giảm cập nhật chung | Cần tổng hợp và có thể làm dữ liệu tổng tạm thời cũ |
| Sharding | Giảm contention trên trạng thái trung tâm | Tăng bộ nhớ và chi phí merge |
| Tách hot/cold fields | Cải thiện locality của đường nóng | Tăng số vùng truy cập và indirection |
| Chia chunk theo cache line | Giảm tranh chấp ở ranh giới worker | Có thể tạo chunk không đều hoặc dư dữ liệu |

Một tối ưu chỉ có ý nghĩa nếu cải thiện workload thực tế. Padding quá mức có thể làm working set lớn đến mức gây cache miss nhiều hơn chi phí false sharing ban đầu.

## 18. NUMA và false sharing

Trên hệ thống NUMA, bộ nhớ được tổ chức thành nhiều node gắn với nhóm CPU. Truy cập bộ nhớ ở node gần thường có độ trễ/băng thông khác với truy cập node xa.

False sharing giữa các lõi cùng node đã có thể gây chuyển quyền sở hữu cache line. Nếu các lõi thuộc những node khác nhau, chi phí truyền dòng qua liên kết giữa node có thể cao hơn.

Các biện pháp liên quan:

- Gắn worker với CPU/node phù hợp khi workload yêu cầu.
- Cấp phát dữ liệu gần node mà worker sử dụng theo chính sách first-touch hoặc allocator NUMA.
- Tách cache line được cập nhật độc lập.
- Tránh để một shard bị cập nhật từ nhiều node nếu không cần.

NUMA placement và false sharing là hai vấn đề liên quan nhưng khác nhau. Một vùng nhớ đặt ở node xa có thể chậm dù không có false sharing; một cache line bị ping-pong giữa hai node là tình huống có thể kết hợp cả hai chi phí.

## 19. Ví dụ xuyên suốt: bộ đếm thống kê của worker pool

Một dịch vụ có 8 worker và muốn đếm số yêu cầu mỗi worker đã xử lý. Bố trí ban đầu:

~~~text
worker_counts[8]

Worker i:
    worker_counts[i] += 1

At reporting time:
    total = sum(worker_counts)
~~~

Nếu các phần tử nằm liên tiếp, nhiều worker có thể ghi các counter khác nhau trong cùng cache line. Một thiết kế khác dùng các slot được căn chỉnh:

~~~text
WorkerStats:
    count
    padding_to_cache_line_boundary

worker_stats[8]

Worker i:
    worker_stats[i].count += 1
~~~

Hoặc mỗi worker giữ bộ đếm cục bộ trong trạng thái riêng, sau đó xuất kết quả tại điểm tổng hợp. Cách thứ hai có thể tránh cập nhật bộ đếm dùng chung trong đường nóng.

Trước khi chọn, cần đo:

- Throughput khi tăng từ 1 lên 2, 4 và 8 worker.
- Cache-to-cache transfer hoặc coherence events.
- Kích thước bộ nhớ của worker_stats.
- Thời gian tổng hợp số liệu.
- Latency của các yêu cầu trong điều kiện tải thực.

Nếu padding làm giảm coherence traffic nhưng tăng footprint không đáng kể, đó có thể là lựa chọn phù hợp. Nếu local accumulation đã đủ nhanh và đơn giản hơn, không cần thêm padding phức tạp.

## 20. Quy trình chẩn đoán false sharing

Khi chương trình đa luồng không mở rộng hiệu năng như mong đợi, có thể kiểm tra theo thứ tự:

1. **Xác định dữ liệu nóng:** trường hoặc phần tử nào được ghi thường xuyên?
2. **Xác định quyền sở hữu:** worker nào đọc/ghi từng vùng?
3. **Đo trước khi sửa:** kiểm tra throughput, latency và coherence events.
4. **Kiểm tra địa chỉ:** các biến có cùng cache line không?
5. **Loại trừ true sharing:** các luồng có thực sự cập nhật cùng biến không?
6. **Thử layout tách biệt:** alignment, padding, local state hoặc sharding.
7. **Đo lại với cùng workload:** so sánh cả hiệu năng lẫn bộ nhớ.
8. **Kiểm tra tác động phụ:** cache footprint, TLB, NUMA và thời gian tổng hợp.

| Triệu chứng | Khả năng cần kiểm tra |
| --- | --- |
| Thêm worker nhưng throughput không tăng | False sharing, true sharing, lock contention hoặc băng thông bộ nhớ |
| CPU cao nhưng số tác vụ hoàn tất ít | Cache line ping-pong, spin loop hoặc đồng bộ quá thường xuyên |
| Nhiều counter riêng vẫn tranh chấp | Các counter có thể cùng cache line |
| Padding cải thiện mạnh hiệu năng | Bố trí cũ có thể gây false sharing |
| Padding làm chậm hơn | Footprint/cache/TLB tăng hoặc false sharing không phải nút thắt |
| Chỉ chậm khi worker nằm trên nhiều socket | Coherence traffic liên node hoặc NUMA locality |
| Mảng nhanh khi một worker nhưng chậm khi nhiều worker | Ranh giới chunk hoặc layout ghi đồng thời cần kiểm tra |

Không nên kết luận false sharing chỉ vì padding làm chương trình nhanh hơn một lần. Cần lặp lại phép đo và kiểm soát biến động do scheduler, CPU frequency, cache warm-up và tải nền.

## 21. Những ngộ nhận thường gặp

**“Hai biến khác nhau thì không thể tranh chấp cache.”** Không. Chúng có thể nằm trên cùng cache line và gây coherence traffic khi có ghi.

**“False sharing đồng nghĩa với data race.”** Không. Hai luồng có thể cập nhật các biến độc lập đúng quy tắc nhưng vẫn gây false sharing về hiệu năng.

**“Chỉ cần thêm padding là hết false sharing.”** Không chắc. Cần alignment và stride phù hợp với coherence line; padding sai vị trí hoặc thiếu căn chỉnh có thể không tách được dữ liệu.

**“Cache line luôn là 64 byte.”** Không. 64 byte phổ biến nhưng phải xác minh theo kiến trúc và nền tảng.

**“Atomic operation loại bỏ false sharing.”** Không. Atomic bảo đảm ngữ nghĩa cập nhật, nhưng các atomic độc lập vẫn có thể cùng cache line.

**“Memory fence giải quyết cache line ping-pong.”** Không. Fence kiểm soát thứ tự bộ nhớ, không tách dữ liệu hoặc loại bỏ yêu cầu quyền sở hữu dòng.

**“SoA luôn tốt hơn AoS.”** Không. Layout phù hợp phụ thuộc trường nào được truy cập cùng nhau và cách công việc được chia giữa các worker.

**“Padding càng nhiều càng tốt.”** Không. Padding làm tăng footprint, cache pressure và TLB pressure; chỉ nên dùng khi lợi ích được đo xác nhận.

**“Nếu cache miss thấp thì chắc chắn không có false sharing.”** Không. Coherence traffic có thể đáng kể mà không biểu hiện đơn giản như một tỷ lệ cache miss tổng hợp.

## 22. Câu hỏi tự kiểm tra

**Tình huống 1.** Hai worker tăng hai biến đếm khác nhau. Vì sao chúng vẫn có thể làm giảm hiệu năng của nhau?

Nếu hai biến nằm trên cùng cache line, mỗi lần một worker ghi có thể khiến bản sao dòng ở lõi kia bị vô hiệu hóa. Các lõi phải tranh quyền sở hữu cùng dòng dù biến logic khác nhau.

**Tình huống 2.** Hai luồng chỉ đọc cùng một cache line. Có nhất thiết xảy ra false sharing không?

Thông thường không có ping-pong do ghi nếu không luồng nào thay đổi dòng. Các bản sao chỉ đọc có thể cùng tồn tại theo coherence protocol.

**Tình huống 3.** Hai atomic counter nằm cạnh nhau trong mảng. Atomic có loại bỏ false sharing không?

Không. Atomic bảo vệ thao tác trên từng counter; coherence vẫn có thể vận hành trên toàn cache line chứa cả hai counter.

**Tình huống 4.** Vì sao padding một counter thành một cache line có thể làm chương trình chậm hơn?

Footprint tăng, làm giảm mật độ dữ liệu trong cache và có thể tăng áp lực TLB hoặc bộ nhớ. Nếu false sharing không phải nút thắt chính, chi phí padding có thể lớn hơn lợi ích.

**Tình huống 5.** Hai worker ghi hai phần tử ở hai phía của ranh giới chunk. Vì sao vẫn cần kiểm tra cache line?

Hai phần tử có thể khác nhau nhưng nằm trong cùng một cache line nếu ranh giới chunk cắt giữa dòng. Cần căn chỉnh ranh giới theo byte/cache line hoặc dùng local buffer.

**Tình huống 6.** Một profiler báo coherence traffic cao. Có thể kết luận ngay là false sharing không?

Không. True sharing, lock contention hoặc các thao tác đồng bộ khác cũng có thể tạo coherence traffic. Cần xác định địa chỉ và luồng đọc/ghi để phân biệt.

## Tổng kết

False sharing xảy ra khi các luồng thao tác trên dữ liệu độc lập nhưng dữ liệu đó nằm chung một cache line. Vì coherence thường theo dõi quyền sở hữu ở cấp dòng cache, một luồng ghi có thể làm bản sao của dòng tại lõi khác bị vô hiệu hóa và buộc dòng cache chuyển qua lại giữa các lõi.

Giảm false sharing thường bắt đầu bằng việc xác định dữ liệu nóng và quyền sở hữu theo worker, sau đó đo coherence traffic và kiểm tra địa chỉ/layout. Alignment, padding, sharding, local accumulation, SoA/AoS phù hợp và phân vùng theo ranh giới cache line đều có thể hữu ích, nhưng mỗi cách có chi phí về bộ nhớ, cache, TLB và độ phức tạp. **Bố trí dữ liệu nên phản ánh cách chương trình thực sự đọc/ghi và chia công việc**, thay vì chỉ dựa vào hình dạng logic của cấu trúc dữ liệu.
