# Lập ngân sách độ trễ, thông lượng và bộ nhớ

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chuyển một yêu cầu hiệu năng mơ hồ thành các mục tiêu có thể đo: **độ trễ (latency), thông lượng (throughput), bộ nhớ (memory)** và chất lượng kết quả.
2. Phân biệt thời gian xử lý, thời gian chờ, độ trễ đầu cuối; hiểu vì sao cần quan sát p50, p95, p99 và phân bố thay vì chỉ nhìn trung bình.
3. Ước lượng tải, số yêu cầu đồng thời và kích thước hàng đợi; vận dụng định luật Little với đơn vị nhất quán.
4. Lập ngân sách tài nguyên cho một request, một batch và một instance; tính cả dữ liệu sống, bản sao tạm, buffer, cache và phần dự phòng.
5. Nhận ra quan hệ đánh đổi giữa batch size, concurrency, queueing, latency và memory.
6. Dùng profiling, benchmark và tải thử đại diện để kiểm chứng giả thuyết trước khi chọn SoA, ECS, SIMD hoặc kỹ thuật tối ưu khác.

## 1. Vì sao phải lập ngân sách trước khi tối ưu?

Một yêu cầu như “API phải nhanh hơn”, “xử lý được nhiều dữ liệu hơn” hoặc “không được tốn RAM” chưa đủ để thiết kế. Mỗi câu đều thiếu ít nhất ba thông tin:

- **Nhanh đến mức nào?** 50 ms, 200 ms hay 2 giây? Đo trung bình hay p95?
- **Nhiều là bao nhiêu?** 100 request/giây, 10.000 request/giây hay một triệu bản ghi mỗi giờ?
- **Tốn bao nhiêu bộ nhớ?** 256 MiB cho một instance, 4 GiB cho cả máy hay một giới hạn bộ nhớ trên từng batch?

Nếu không có con số, nhóm phát triển dễ tối ưu phần dễ nhìn thấy nhưng không phải nút thắt. Ví dụ, chuyển một vòng lặp sang SIMD có thể giảm thời gian tính toán vài mili giây trong khi phần lớn thời gian request đang chờ database. Hoặc tăng số worker giúp xử lý nhiều request hơn nhưng đồng thời làm tăng số bản ghi sống, buffer và bộ nhớ đỉnh.

**Lập ngân sách hiệu năng** là chia mục tiêu tổng thể thành những giới hạn nhỏ hơn, có thể đo và giao trách nhiệm cho từng phần của hệ thống. Với Data-Oriented Programming, việc này còn giúp trả lời:

- Mỗi phép xử lý cần đọc những trường nào?
- Có thể tránh sao chép toàn bộ cấu trúc dữ liệu không?
- Dữ liệu được giữ trong bộ nhớ bao lâu?
- Có thể xử lý theo lô hay cần phản hồi từng phần tử?
- Bố trí dữ liệu có giúp locality hoặc vectorization không?

> Một ngân sách tốt bắt đầu từ tải và mục tiêu sản phẩm, sau đó mới suy ra cách tổ chức dữ liệu và thuật toán.

## 2. Mô tả workload trước khi đặt mục tiêu

**Workload** là đặc điểm công việc mà hệ thống phải xử lý. Hai hệ thống cùng đạt 1.000 request/giây vẫn có thể có yêu cầu tài nguyên rất khác nhau: một hệ thống đọc cache vài trường; hệ thống kia giải mã ảnh hoặc tổng hợp hàng nghìn bản ghi cho mỗi request.

### 2.1. Những thông tin cần thu thập

| Đặc điểm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tải trung bình | Bình quân có bao nhiêu request hoặc phần tử mỗi giây? | 600 request/s |
| Tải đỉnh | Tải cao trong giờ cao điểm hoặc burst là bao nhiêu? | 900 request/s trong 5 phút |
| Mẫu tải | Tăng đều, theo đợt, theo lịch hay đột biến? | Burst khi mở bán |
| Kích thước đầu vào | Payload nhỏ nhất, điển hình và lớn nhất? | 2 KiB trung vị, 40 KiB p99 |
| Công việc mỗi request | Đọc bao nhiêu bản ghi, tính bao nhiêu phép toán, gọi bao nhiêu dịch vụ? | Đọc 1 giỏ, 3 lần truy vấn |
| Mức đồng thời | Bao nhiêu request có thể đang hoạt động cùng lúc? | Khoảng 100–180 |
| Phân bố thao tác | Bao nhiêu phần trăm là đọc, ghi, tìm kiếm, tính toán? | 70% đọc, 20% ghi, 10% báo cáo |
| Điều kiện dữ liệu | Có cache hit, dữ liệu nóng, dữ liệu lệch hoặc batch lớn không? | 80% truy cập vào 10% SKU |
| Yêu cầu đúng | Có cho phép mất dữ liệu, làm tròn hoặc kết quả gần đúng không? | Không mất giao dịch; tiền chính xác |

Không nên chỉ dùng một request “đẹp” để benchmark. Cần chọn dữ liệu đại diện và bao gồm cả trường hợp lớn, dữ liệu lệch, cache miss, lỗi phụ thuộc và tải đồng thời.

### 2.2. Phân biệt tải theo request và tải theo phần tử

Một API nhận 100 request/s nhưng mỗi request xử lý 10.000 bản ghi tương đương một triệu bản ghi/s. Khi phân tích, có thể cần đồng thời đo:

- Request/s: số lần gọi API hoàn tất.
- Item/s: số phần tử nghiệp vụ được xử lý.
- Byte/s: lượng dữ liệu đầu vào/đầu ra.
- Batch/s: số batch hoàn tất và kích thước mỗi batch.
- Operation/s: số phép tính hoặc thao tác lưu trữ quan trọng.

Chọn đơn vị đúng giúp tránh đánh giá sai. Ví dụ, giảm số request/s do gom batch có thể là cải thiện hiệu năng nếu item/s tăng và latency vẫn đạt yêu cầu.

## 3. Lập ngân sách độ trễ (latency budget)

**Độ trễ** là thời gian từ một mốc bắt đầu đến một mốc kết thúc đã xác định. Với API, thường đo từ lúc server nhận request đến lúc response sẵn sàng; với người dùng, có thể cần đo từ thao tác trên giao diện đến khi kết quả hiển thị.

### 3.1. Độ trễ đầu cuối gồm những phần nào?

Một request có thể đi qua nhiều bước:

1. Nhận request, xác thực và giải mã.
2. Chờ được worker xử lý.
3. Đọc dữ liệu từ cache hoặc database.
4. Chuyển đổi và tính toán.
5. Ghi kết quả hoặc gọi dịch vụ ngoài.
6. Mã hóa và gửi response.

```mermaid
flowchart LR
    A["Nhận request"] --> B["Queue / chờ worker"]
    B --> C["Đọc dữ liệu"]
    C --> D["Biến đổi và tính toán"]
    D --> E["Ghi / gọi dịch vụ"]
    E --> F["Tạo response"]
```

Nếu các bước chạy tuần tự trên critical path, độ trễ đầu cuối gần bằng tổng thời gian từng bước:

\[
T_{\text{total}} \approx \sum_{i=1}^{n} T_i + T_{\text{overhead}}
\]

Nếu một số bước chạy song song, thời gian của nhánh song song thường bị chi phối bởi nhánh lâu nhất, sau đó cộng các bước chờ/join. Vì vậy không được cộng mọi thời gian của các công việc song song như thể chúng chạy tuần tự.

**Phân biệt các thành phần:**

- **Service time:** thời gian hệ thống thực sự thực hiện công việc.
- **Queueing time:** thời gian chờ trước khi được phục vụ hoặc chờ tài nguyên.
- **Network time:** thời gian truyền và chờ qua mạng.
- **Serialization time:** mã hóa/giải mã dữ liệu.
- **Dependency time:** thời gian chờ database, cache, API hoặc hệ thống khác.
- **End-to-end latency:** thời gian tổng mà người dùng hoặc caller quan sát.

Tối ưu vòng lặp chỉ tác động vào phần tính toán. Nếu queueing hoặc database chiếm phần lớn, cải thiện vòng lặp có thể không làm thay đổi đáng kể độ trễ đầu cuối.

### 3.2. p50, p95 và p99 nói điều gì?

Độ trễ là một **phân bố**, không phải một con số cố định.

| Chỉ số | Cách hiểu | Dùng để quan sát |
|---|---|---|
| p50 | 50% request có latency bằng hoặc thấp hơn giá trị này | Trải nghiệm điển hình |
| p90 | 90% request bằng hoặc thấp hơn | Nhóm request chậm hơn thông thường |
| p95 | 95% request bằng hoặc thấp hơn | Mục tiêu phổ biến cho trải nghiệm và SLO |
| p99 | 99% request bằng hoặc thấp hơn | Đuôi phân bố, các request chậm hiếm gặp |
| Maximum | Request chậm nhất trong mẫu đo | Phát hiện outlier; nhạy với kích thước mẫu |

Ví dụ: p50 = 40 ms nhưng p99 = 900 ms nghĩa là đa số request nhanh, song một nhóm nhỏ rất chậm. Trung bình có thể che khuất vấn đề này.

Không nên chỉ nhìn maximum: một timeout mạng đơn lẻ có thể làm maximum tăng mạnh mà không đại diện cho hệ thống. Ngược lại, không nên bỏ qua p99 khi sản phẩm nhạy với request chậm.

**Cần so sánh cùng điều kiện đo:** cùng endpoint, loại payload, vùng mạng, thời gian lấy mẫu, trạng thái cache và mức tải. p99 của một mẫu 100 request không ổn định như p99 của một mẫu lớn hơn nhiều.

### 3.3. Chia ngân sách tổng thành ngân sách thành phần

Giả sử mục tiêu của API báo giá là:

- p95 end-to-end không quá 200 ms.
- p99 end-to-end không quá 350 ms.
- Tỷ lệ lỗi kỹ thuật không vượt ngưỡng SLO riêng.

Có thể phân bổ một **ngân sách thiết kế ban đầu** như sau:

| Thành phần trên critical path | Ngân sách mục tiêu |
|---|---:|
| Nhận request, xác thực, parse | 15 ms |
| Chờ worker/queue | 20 ms |
| Đọc giỏ và chính sách | 55 ms |
| Tính báo giá | 25 ms |
| Ghi hoặc gọi dependency bắt buộc | 55 ms |
| Tạo và gửi response | 10 ms |
| Dự phòng/overhead chưa phân loại | 20 ms |
| **Tổng ngân sách** | **200 ms** |

Đây là cách chia để đặt giả thuyết và trách nhiệm. Nó **không chứng minh** p95 tổng sẽ bằng tổng p95 của từng thành phần. Các percentile không cộng tuyến tính một cách đơn giản vì chúng có phân bố và tương quan khác nhau. Hãy dùng distributed tracing hoặc đo từng span cùng request, rồi xác minh end-to-end.

Nếu hai lời gọi độc lập chạy song song, mỗi lời gọi có thể có ngân sách riêng nhưng thời gian join trên critical path gần với lời gọi chậm hơn. Nếu hai lời gọi chạy tuần tự, cả hai đều tiêu thụ ngân sách tổng.

### 3.4. Từ yêu cầu sản phẩm đến SLO

**SLO (Service Level Objective)** là mục tiêu chất lượng dịch vụ trong một khoảng thời gian, ví dụ “99% request báo giá hoàn tất dưới 350 ms trong cửa sổ 30 ngày”. **SLA** có thể là cam kết với khách hàng; **SLI** là chỉ số được đo để đánh giá mục tiêu.

Cần viết mục tiêu có đủ:

- Phạm vi: endpoint hoặc nhóm thao tác nào?
- Điều kiện: tải, kích thước payload và vùng triển khai nào?
- Chỉ số: p95/p99 latency, tỷ lệ lỗi, tính sẵn sàng?
- Cửa sổ đo: 5 phút, 1 giờ hay 30 ngày?
- Điều kiện loại trừ: request bị client hủy có được tính không?

**Latency budget** là phần thời gian có thể phân bổ cho các bước xử lý. **Error budget** trong thực hành SRE là phần lỗi/vi phạm SLO được chấp nhận trong cửa sổ đo. Hai loại “budget” này liên quan nhưng không phải một khái niệm.

## 4. Lập ngân sách thông lượng (throughput)

**Thông lượng** đo lượng công việc hoàn thành trên một đơn vị thời gian. Đơn vị phải phù hợp với mục tiêu: request/s, giao dịch/s, bản ghi/s, MB/s hoặc batch/s.

### 4.1. Tải đến và năng lực phục vụ

Gọi:

- \(\lambda\): tốc độ request đến (arrival rate), đơn vị request/s.
- \(\mu\): năng lực phục vụ của một worker, đơn vị request/s.
- \(c\): số worker phục vụ song song.

Năng lực lý thuyết tối đa của nhóm worker có thể xấp xỉ \(c\mu\) trong điều kiện đơn giản, nhưng thực tế còn bị giới hạn bởi CPU, database, mạng, lock, connection pool và các dependency dùng chung.

Nếu tốc độ đến kéo dài cao hơn năng lực phục vụ, hàng đợi sẽ tăng:

\[
\lambda > \text{capacity} \quad \Rightarrow \quad \text{backlog có xu hướng tăng}
\]

Khi tải đến thấp hơn năng lực phục vụ, hệ thống có cơ hội xử lý phần backlog và phục hồi. Không nên thiết kế hệ thống chạy sát 100% năng lực trong mọi thời điểm; burst nhỏ hoặc một dependency chậm cũng có thể làm queue và latency tăng nhanh.

### 4.2. Utilization và headroom

**Utilization** là tỷ lệ tài nguyên đang được sử dụng so với khả năng sẵn có. Với mô hình hàng đợi đơn giản, utilization tăng cao thường làm thời gian chờ tăng mạnh, đặc biệt khi workload biến động.

Một mục tiêu khởi đầu có thể là giữ tải đỉnh dự kiến dưới 70–80% năng lực đo được, rồi điều chỉnh theo đặc điểm hệ thống. Đây **không phải hằng số phổ quát**: một pipeline batch có thể chạy sát công suất trong thời gian ngắn; API tương tác cần headroom lớn hơn để hấp thụ burst.

Ví dụ:

- Tải đỉnh dự báo: 900 request/s.
- Năng lực đã kiểm chứng ở điều kiện latency đạt mục tiêu: 1.200 request/s.
- Mức sử dụng ở tải đỉnh: \(900/1200 = 75\%\).

Nếu tải tăng bất ngờ 20%, hệ thống có thể đạt 1.080 request/s, vẫn thấp hơn năng lực đã kiểm chứng. Tuy nhiên cần thử tải theo burst và kiểm tra các dependency dùng chung; số request/s của toàn service không đủ nếu database đã chạm giới hạn.

### 4.3. Định luật Little: liên hệ throughput, latency và concurrency

Định luật Little mô tả một hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số lượng phần tử trung bình đang ở trong hệ thống (ví dụ số request in-flight).
- \(\lambda\): throughput trung bình, request/s.
- \(W\): thời gian trung bình một phần tử ở trong hệ thống, giây.

Ví dụ: service hoàn thành trung bình 900 request/s, mỗi request mất trung bình 120 ms (0,12 giây). Số request trung bình đang in-flight xấp xỉ:

\[
L = 900 \times 0.12 = 108 \text{ request}
\]

**Phải dùng thời gian trung bình trong định luật Little**, không lấy p95 thay vào rồi xem đó là concurrency trung bình. Little's Law áp dụng cho hệ thống ổn định với cách đo ranh giới nhất quán; nó không dự đoán trực tiếp hành vi trong một burst ngắn chưa ổn định.

Con số concurrency có ý nghĩa vận hành: nếu mỗi request giữ 96 KiB dữ liệu tạm, 108 request đồng thời có thể giữ khoảng 10,1 MiB chỉ riêng phần đó. Nếu concurrency tăng lên 500, phần bộ nhớ này tăng gần tuyến tính lên khoảng 46,9 MiB, chưa tính các buffer và object overhead.

## 5. Hàng đợi, concurrency và backpressure

Hàng đợi giúp hấp thụ dao động ngắn giữa tốc độ đến và tốc độ xử lý. Nhưng **queue không tạo thêm năng lực xử lý**. Nếu tốc độ đến luôn vượt năng lực, queue chỉ trì hoãn thời điểm hệ thống quá tải và làm latency tăng.

### 5.1. Vì sao queue dài làm request chậm?

Một request có thể chỉ cần 20 ms CPU, nhưng phải chờ 500 ms trước khi worker rảnh. Service time thấp không đồng nghĩa end-to-end latency thấp.

```mermaid
flowchart TD
    A["Request đến"] --> Q["Queue có giới hạn"]
    Q --> W["Worker rảnh nhận việc"]
    W --> P["Xử lý"]
    P --> D["Hoàn tất"]
    Q -->|Đầy / quá hạn| R["Từ chối, giảm tải hoặc trả lỗi"]
```

Một queue không giới hạn có thể biến tình trạng quá tải thành:

- Latency tăng kéo dài.
- Bộ nhớ tăng do payload và metadata được giữ lại.
- Request hết deadline trước khi được xử lý.
- Retry từ caller tạo thêm tải.
- Hệ thống phục hồi chậm ngay cả sau khi burst kết thúc.

### 5.2. Các cơ chế backpressure

**Backpressure** là cách hệ thống truyền tín hiệu hoặc điều chỉnh tốc độ khi downstream không thể nhận thêm công việc.

| Cơ chế | Cách hoạt động | Khi hữu ích |
|---|---|---|
| Bounded queue | Giới hạn số phần tử hoặc byte trong queue | Tránh backlog chiếm hết bộ nhớ |
| Admission control | Chỉ nhận việc khi còn capacity | Bảo vệ hệ thống khỏi quá tải |
| Rate limiting | Giới hạn tốc độ theo client/tenant | Chia sẻ tài nguyên công bằng |
| Load shedding | Bỏ/từ chối công việc ít ưu tiên khi quá tải | Bảo vệ request quan trọng |
| Deadline propagation | Chuyển thời hạn còn lại tới dependency | Tránh xử lý việc đã hết hạn |
| Cancellation | Dừng công việc khi caller không còn cần | Giảm tài nguyên lãng phí |
| Retry có backoff và jitter | Thử lại sau khoảng chờ tăng dần và lệch ngẫu nhiên | Tránh nhiều client retry cùng lúc |

Không nên retry mọi lỗi. Lỗi validation hoặc quyền truy cập không tự biến mất khi thử lại. Retry chỉ phù hợp với một số lỗi tạm thời, và cần idempotency nếu thao tác có tác động ghi.

### 5.3. Concurrency không phải lúc nào càng cao càng tốt

Tăng worker có thể tăng throughput khi CPU hoặc I/O còn dư. Nhưng quá nhiều worker có thể gây:

- Context switching và tranh chấp lock.
- Nhiều request giữ dữ liệu cùng lúc, tăng RAM.
- Quá nhiều kết nối đến database.
- Cache CPU bị cạnh tranh.
- Downstream bị dồn tải và latency tăng.

Hãy đo throughput, latency, CPU, queue depth, số kết nối và bộ nhớ cùng lúc. Tìm điểm mà tăng concurrency không còn cải thiện throughput hoặc làm p95/p99 vượt mục tiêu.

## 6. Lập ngân sách bộ nhớ

Bộ nhớ không chỉ là kích thước payload đầu vào. Một request có thể tạo ra nhiều biểu diễn trung gian: chuỗi đã parse, object graph, bản sao đã chuẩn hóa, kết quả tính toán, buffer nén và dữ liệu log.

### 6.1. Phân rã bộ nhớ

Một mô hình ước lượng đơn giản cho một instance:

\[
M_{\text{peak}} \approx
M_{\text{base}} +
M_{\text{live}} +
M_{\text{in-flight}} +
M_{\text{buffers}} +
M_{\text{cache}} +
M_{\text{temporary}} +
M_{\text{runtime}}
\]

Trong đó:

- **Base:** runtime, thư viện, code và cấu trúc nền.
- **Live:** dữ liệu nghiệp vụ đang được giữ lâu dài trong bộ nhớ.
- **In-flight:** trạng thái và dữ liệu của các request/batch đang xử lý.
- **Buffers:** queue, network buffer, batch buffer, vùng giải mã.
- **Cache:** dữ liệu được giữ để giảm truy cập nguồn bên ngoài.
- **Temporary:** object hoặc bản sao trung gian trong lúc biến đổi.
- **Runtime:** allocator, garbage collector, metadata, native memory và stack tùy nền tảng.

Đây là mô hình phân tích, không phải phép cộng chính xác mọi vùng nhớ trên mọi runtime. Một số thành phần có thể chồng lấp hoặc được cấp phát ngoài managed heap. Cần đo đúng chỉ số mà môi trường triển khai giới hạn: heap, RSS, working set, container memory hoặc native memory.

### 6.2. Ước lượng bộ nhớ in-flight

Nếu có \(N\) request đang hoạt động và mỗi request giữ trung bình \(m_r\) byte dữ liệu tạm:

\[
M_{\text{in-flight}} \approx N \times m_r
\]

Ví dụ:

- 160 request đồng thời.
- 96 KiB dữ liệu tạm/request.

\[
160 \times 96 \text{ KiB} = 15{,}360 \text{ KiB} = 15 \text{ MiB}
\]

Đây là phần dữ liệu tạm đã đo hoặc ước lượng, chưa tính toàn bộ overhead của object, allocator và stack. Nếu mỗi request giữ 1 MiB thay vì 96 KiB, cùng concurrency sẽ cần khoảng 160 MiB.

### 6.3. Bộ nhớ của queue và batch

Với queue có \(Q\) phần tử, kích thước payload trung bình \(m_q\):

\[
M_{\text{queue}} \approx Q \times m_q + M_{\text{metadata}}
\]

Queue 50.000 event với payload 256 byte chứa khoảng 12,2 MiB payload thô. Trong runtime dùng object, string và reference, bộ nhớ thực có thể lớn hơn nhiều. Vì vậy nên đo **retained size** hoặc RSS thay vì chỉ nhân kích thước JSON.

Với batch có \(B\) phần tử, mỗi phần tử chiếm trung bình \(m_b\), bộ nhớ batch tối thiểu gần \(B \times m_b\), nhưng phép biến đổi có thể tạo bản sao hoặc index phụ. Batch size lớn tăng khả năng amortize overhead nhưng cũng giữ nhiều dữ liệu hơn và chờ lâu hơn để gom đủ phần tử.

### 6.4. Peak memory quan trọng hơn trung bình

Một service có thể dùng 300 MiB trong phần lớn thời gian nhưng tăng lên 900 MiB khi:

- Tải burst làm nhiều request in-flight.
- Batch lớn được tạo cùng lúc.
- Cache vừa được làm nóng.
- Nhiều bản sao dữ liệu được giữ trong lúc serialize.
- Garbage collector chưa thu hồi object tạm.
- Tác vụ báo cáo chạy đồng thời với API tương tác.

Nếu giới hạn container là 1 GiB, peak 900 MiB có thể gây OOM khi có biến động nhỏ. Cần để **headroom** cho burst, runtime và sai số đo. Một mức dự phòng 20–30% có thể dùng làm giả thuyết ban đầu, nhưng phải điều chỉnh theo độ biến động, chính sách autoscaling và giới hạn môi trường.

### 6.5. Managed heap, RSS và retained memory

Các chỉ số thường gặp:

| Chỉ số | Ý nghĩa gần đúng | Câu hỏi trả lời |
|---|---|---|
| Heap used | Phần heap đang được dùng theo runtime | Có nhiều object đang tồn tại không? |
| Heap committed/reserved | Vùng heap runtime đã cấp/giữ | Runtime có thể giữ bộ nhớ dù object đã được thu hồi không? |
| RSS / working set | Bộ nhớ vật lý resident của process | Process thực sự đang chiếm bao nhiêu RAM? |
| Retained size | Bộ nhớ giữ sống bởi một object/đường tham chiếu | Vì sao dữ liệu không được giải phóng? |
| Allocation rate | Tốc độ tạo object/byte mới | Có quá nhiều cấp phát ngắn hạn không? |
| Peak/high-water mark | Mức cao nhất trong cửa sổ đo | Có nguy cơ vượt giới hạn khi tải đỉnh không? |

Không nên so sánh trực tiếp heap của hai ngôn ngữ/runtime như thể cùng một định nghĩa. Đọc tài liệu runtime và nền tảng triển khai, rồi theo dõi cả heap lẫn RSS khi cần.

## 7. Cân bằng batch size, latency, throughput và memory

**Batch processing** gom nhiều phần tử vào một lượt xử lý. Nó có thể giảm overhead mỗi phần tử, tăng hiệu quả truy cập tuần tự và giúp tận dụng SIMD, nhưng phải chờ đủ phần tử hoặc hết thời gian gom.

### 7.1. Batch lớn và batch nhỏ

| Đặc điểm | Batch nhỏ | Batch lớn |
|---|---|---|
| Thời gian chờ gom đủ phần tử | Thường thấp | Có thể cao |
| Overhead trên mỗi phần tử | Có thể cao | Thường giảm nếu amortize được |
| Bộ nhớ tạm | Thấp hơn | Cao hơn |
| Throughput | Có thể bị giới hạn bởi overhead | Có thể tốt hơn tới một điểm |
| Tail latency | Có thể tốt cho request tương tác | Có thể tăng do chờ batch hoặc xử lý lâu |
| Khả năng phục hồi lỗi | Phạm vi nhỏ hơn | Một batch lỗi có thể ảnh hưởng nhiều phần tử |

### 7.2. Chính sách gom batch theo kích thước hoặc thời gian

Một hệ thống streaming thường flush batch khi đạt một trong hai điều kiện:

- Đủ `maxBatchSize` phần tử.
- Hết `maxWaitMs` kể từ khi bắt đầu gom.

Điều kiện thứ hai giúp dữ liệu ít không phải chờ vô hạn. Khi batch đầy, phải xử lý lỗi theo từng phần tử hay toàn batch? Nếu retry toàn batch, cần tránh áp dụng lại phần tử đã thành công.

Ví dụ TypeScript minh họa một phép biến đổi thuần trên batch:

```typescript
type Event = Readonly<{
  accountId: string;
  amountCents: number;
}>;

type AccountTotal = Readonly<{
  accountId: string;
  totalCents: number;
}>;

function aggregateBatch(events: ReadonlyArray<Event>): AccountTotal[] {
  const totals = new Map<string, number>();

  for (const event of events) {
    if (event.accountId.trim() === "" ||
        !Number.isSafeInteger(event.amountCents)) {
      throw new Error("Event không hợp lệ");
    }

    const next = (totals.get(event.accountId) ?? 0) + event.amountCents;
    if (!Number.isSafeInteger(next)) {
      throw new RangeError("Tổng vượt giới hạn an toàn");
    }
    totals.set(event.accountId, next);
  }

  return Array.from(totals, ([accountId, totalCents]) => ({
    accountId,
    totalCents
  }));
}
```

Hàm này gom các event trong **một batch đã có sẵn**. Nó không quản lý timer, queue, checkpoint, lưu kết quả hoặc retry. Những trách nhiệm đó thuộc lớp điều phối và hạ tầng streaming.

### 7.3. Chọn batch size bằng phép đo

Có thể thử một số kích thước như 32, 64, 128, 256, 512 phần tử và ghi lại:

- Throughput (item/s).
- p50/p95/p99 thời gian chờ từ lúc event đến lúc xử lý xong.
- Thời gian xử lý mỗi batch.
- Peak memory và allocation rate.
- Tỷ lệ lỗi, retry và số phần tử bị xử lý lại.

Đừng chỉ chọn batch có throughput cao nhất. Nếu batch 512 tăng throughput 8% nhưng p99 tăng gấp ba và peak memory vượt budget, nó không phù hợp với API tương tác. Một pipeline offline có thể chấp nhận đánh đổi đó nếu deadline và giới hạn bộ nhớ cho phép.

## 8. Ngân sách bộ nhớ và cách biểu diễn dữ liệu

Data-Oriented Programming khuyến khích mô tả rõ dữ liệu và phép xử lý. Khi khối lượng tăng, cách lưu trữ ảnh hưởng trực tiếp đến số byte phải đọc, số object được cấp phát và tính cục bộ.

### 8.1. Tránh đọc và sao chép trường không cần thiết

Giả sử báo cáo chỉ cần `accountId` và `amountCents` trong bản ghi có 40 trường. Nếu query luôn tải toàn bộ object, hệ thống có thể tốn:

- I/O database và network cho các cột không dùng.
- Bộ nhớ cho object và string không cần.
- CPU để parse/deserialize.
- Allocation và GC cho cấu trúc tạm.

Một **projection** chỉ lấy trường cần thiết có thể giảm dữ liệu đi qua pipeline. Điều này thường là tối ưu dễ hiểu trước khi phải đổi cấu trúc bộ nhớ cấp thấp.

### 8.2. AoS và SoA

**Array of Structures (AoS)** lưu dữ liệu theo từng bản ghi:

```text
[
  { x: 1, y: 2, vx: 0.1, vy: 0.2 },
  { x: 3, y: 4, vx: 0.2, vy: 0.1 },
  { x: 5, y: 6, vx: 0.0, vy: 0.3 }
]
```

**Structure of Arrays (SoA)** lưu mỗi thuộc tính thành một mảng:

```text
x:  [1, 3, 5]
y:  [2, 4, 6]
vx: [0.1, 0.2, 0.0]
vy: [0.2, 0.1, 0.3]
```

| Mẫu truy cập | AoS có thể phù hợp | SoA có thể phù hợp |
|---|---|---|
| Đọc mọi trường của một entity | Có | Có thể cần truy cập nhiều mảng |
| Quét một trường trên hàng triệu entity | Có thể kéo theo trường không cần | Thường thuận tiện hơn |
| Thêm/xóa một entity | Có thể đơn giản theo bản ghi | Phải giữ các mảng đồng bộ |
| Vector hóa phép toán trên một trường | Phụ thuộc bố trí và compiler | Có thể thuận lợi hơn với mảng liên tục |

Trong JavaScript, array chứa object không đảm bảo layout vật lý giống mảng struct trong C. Typed array như `Float32Array` cung cấp vùng lưu trữ số có cấu trúc rõ hơn, nhưng cũng có giới hạn độ chính xác và kiểu dữ liệu.

### 8.3. Data locality và cache

CPU thường lấy dữ liệu theo cache line. Khi vòng lặp truy cập tuần tự một vùng dữ liệu liên tục, phần tử kế tiếp có thể đã được nạp vào cache. Ngược lại, duyệt qua nhiều object rải rác trong bộ nhớ có thể làm tăng cache miss.

**Locality có hai dạng:**

- **Spatial locality:** dữ liệu ở gần nhau được truy cập gần nhau.
- **Temporal locality:** dữ liệu vừa truy cập có khả năng được dùng lại trong khoảng thời gian gần.

Tuy nhiên, cache miss không phải lúc nào cũng là nút thắt. Nếu chương trình chờ network hoặc database, thay AoS bằng SoA có thể không tạo ra khác biệt đáng kể.

### 8.4. ECS và SIMD liên hệ với ngân sách ra sao?

- **ECS (Entity–Component–System):** nhóm entity theo component và system xử lý những nhóm có dữ liệu phù hợp. Với game/simulation, nó có thể giúp kiểm soát dữ liệu được duyệt trong mỗi system và hỗ trợ batch.
- **SIMD (Single Instruction, Multiple Data):** một lệnh hoặc vector operation thực hiện cùng phép toán trên nhiều giá trị. Nó có thể tăng throughput tính toán khi dữ liệu đủ liên tục và phép toán phù hợp.
- **Batch:** gom nhiều phần tử để giảm overhead điều phối, nhưng tăng bộ nhớ tạm và thời gian chờ.
- **SoA:** có thể giúp đọc đúng các cột cần thiết và tạo điều kiện vector hóa.

Không kỹ thuật nào tự động đảm bảo hiệu năng. Phải kiểm tra compiler/runtime có vectorize không, dữ liệu có đủ lớn không, bộ nhớ có phải bottleneck không và chi phí chuẩn bị dữ liệu có lớn hơn phần tiết kiệm hay không.

## 9. Ví dụ tổng hợp: lập budget cho một API báo giá

Giả sử một service báo giá giỏ hàng có yêu cầu:

- Tải trung bình: 600 request/s.
- Tải đỉnh dự kiến: 900 request/s.
- p95 latency mục tiêu: không quá 200 ms.
- p99 latency mục tiêu: không quá 350 ms.
- Giới hạn bộ nhớ container: 512 MiB.
- Giá trị tiền phải chính xác theo đơn vị đồng; không được bỏ giao dịch.
- Năng lực load test đã xác nhận: 1.200 request/s trong điều kiện p95 vẫn dưới mục tiêu.

### 9.1. Budget latency

| Thành phần | Mục tiêu |
|---|---:|
| Parse và xác thực | 15 ms |
| Queue/worker wait | 20 ms |
| Đọc giỏ và chính sách | 55 ms |
| Tính toán | 25 ms |
| Ghi/gọi dependency bắt buộc | 55 ms |
| Response | 10 ms |
| Dự phòng | 20 ms |
| **Tổng** | **200 ms** |

Nếu tracing cho thấy đọc dữ liệu chiếm 100 ms thay vì 55 ms, ta đã vượt budget thành phần. Hãy xác định nguyên nhân: query chậm, thiếu index, pool cạn, cache miss hay mạng. Tối ưu phép tính từ 25 ms xuống 5 ms vẫn không bù được phần đọc dữ liệu tăng 45 ms nếu các bước tuần tự.

### 9.2. Budget throughput và concurrency

Năng lực đã kiểm chứng là 1.200 request/s. Tải đỉnh 900 request/s tương ứng 75% công suất đo được. Với thời gian trung bình 120 ms:

\[
L = 900 \times 0.12 = 108 \text{ request in-flight trung bình}
\]

Để chịu burst, ta thử tải lên 1.080 request/s (tăng 20%) và quan sát p95/p99, queue depth, CPU, database pool. Không suy ra rằng 1.200 request/s luôn an toàn trong mọi điều kiện; kết quả chỉ có giá trị với môi trường và workload đã thử.

### 9.3. Budget memory

Giả sử đo được hoặc ước lượng ban đầu:

| Thành phần | Budget |
|---|---:|
| Runtime và nền ứng dụng | 250 MiB |
| Cache dữ liệu | 100 MiB |
| Buffer cố định | 40 MiB |
| In-flight request (160 × 96 KiB) | 15 MiB |
| Temporary allocation đỉnh | 25 MiB |
| **Tổng dự kiến** | **430 MiB** |
| **Headroom so với 512 MiB** | **82 MiB (~16%)** |

Budget này còn khá sát nếu tải biến động. Có thể giảm cache, giảm bản sao tạm, giới hạn concurrency hoặc tăng giới hạn container. Nhưng phải đo peak thực tế và tính cả native memory, metadata, stack và GC; không được xem 430 MiB là cam kết chính xác chỉ vì phép cộng khớp.

### 9.4. Chọn thứ tự tối ưu

Từ budget, thứ tự điều tra hợp lý có thể là:

1. Kiểm tra query và pool vì đọc dữ liệu chiếm 55 ms mục tiêu và có thể là phần tốn thời gian nhất.
2. Xem queue depth và concurrency khi tải tăng để tránh backlog không giới hạn.
3. Đo allocation và peak memory để xác định 25 MiB temporary có đến từ sao chép object hay serialize.
4. Nếu profiling cho thấy tính toán thật sự đáng kể, xem lại cách duyệt dòng hàng và dữ liệu cần đọc.
5. Chỉ thử batch/SoA/SIMD khi workload có đủ phần tử và phép đo chỉ ra lợi ích.

**Không nên chuyển tiền tệ sang Float32Array** để tối ưu phép tính tiền. Yêu cầu đúng của nghiệp vụ quan trọng hơn tốc độ giả định; tối ưu phải giữ nguyên độ chính xác và quy tắc làm tròn.

## 10. Đo lường: benchmark, load test và profiling

Ba công cụ trả lời ba câu hỏi khác nhau:

| Phương pháp | Câu hỏi | Ví dụ |
|---|---|---|
| Microbenchmark | Một hàm/thuật toán cụ thể tốn bao nhiêu thời gian? | Đo `calculateQuote` trên 10, 100, 10.000 dòng |
| Load test | Toàn hệ thống phản ứng ra sao dưới tải và concurrency? | 900 request/s, burst lên 1.080 request/s |
| Profiling | CPU, bộ nhớ và thời gian đang tiêu thụ ở đâu? | CPU flame graph, heap profile, allocation rate |
| Distributed tracing | Mỗi request mất thời gian ở span nào? | API → cache → database → payment |

### 10.1. Benchmark cần ổn định

Một benchmark hữu ích cần:

- Dùng input đại diện, bao gồm kích thước nhỏ, điển hình và lớn.
- Warm-up runtime/JIT nếu môi trường có cơ chế biên dịch động.
- Lặp đủ số lần và báo phân bố, không chỉ một lần chạy.
- Tránh benchmark bị ảnh hưởng bởi log, network hoặc tác vụ nền không liên quan nếu mục tiêu là đo hàm.
- So sánh cùng máy, runtime, cấu hình và dữ liệu.
- Kiểm tra kết quả tính đúng trước khi so sánh tốc độ.

Microbenchmark có thể giúp chọn thuật toán, nhưng không thay thế load test. Một hàm nhanh hơn 30% có thể không tạo ra thay đổi đáng kể ở endpoint nếu nó chỉ chiếm 2% thời gian.

### 10.2. Load test phải mô phỏng cách tải đến

Các mẫu tải nên cân nhắc:

- **Constant rate:** tốc độ ổn định để tìm năng lực bền vững.
- **Ramp-up:** tăng tải dần để tìm điểm latency bắt đầu tăng nhanh.
- **Burst:** tải tăng đột ngột để đánh giá queue và headroom.
- **Soak test:** chạy lâu để phát hiện memory leak, cache phình hoặc suy giảm theo thời gian.
- **Mixed workload:** kết hợp read/write/batch theo tỷ lệ gần thực tế.

Không dùng một load test ngắn làm bằng chứng cho mọi điều kiện. Cần ghi lại cấu hình máy, phiên bản ứng dụng, dataset, cache state, số worker và giới hạn database.

### 10.3. Đo bộ nhớ theo vòng đời

Chụp snapshot tại các thời điểm:

1. Sau khi process khởi động.
2. Sau warm-up và làm nóng cache.
3. Khi tải ổn định.
4. Khi tải đỉnh/burst.
5. Sau khi tải giảm và hệ thống đã có thời gian thu hồi object.

Nếu heap không giảm ngay sau burst, điều đó chưa đủ kết luận memory leak: runtime có thể giữ vùng heap đã cấp để tái sử dụng. Cần xem retained object, đường tham chiếu và RSS qua thời gian. Memory leak là dữ liệu không còn cần nhưng vẫn bị giữ sống; allocation cao là một vấn đề khác.

### 10.4. Theo dõi nhiều chỉ số cùng lúc

Một dashboard hữu ích cho service có thể gồm:

- Request rate và completion rate.
- p50/p95/p99 latency.
- Error rate và timeout.
- Queue depth, queue wait time.
- Active worker/concurrency.
- CPU utilization và throttling.
- Heap, RSS, peak memory, allocation rate.
- Database latency, pool saturation, cache hit ratio.
- Batch size và processing time/item.

Nếu chỉ nhìn CPU, ta có thể không nhận ra queue đang tăng do database. Nếu chỉ nhìn heap, ta có thể bỏ qua RSS do native buffer. Hiệu năng cần được đánh giá bằng một **bức tranh tài nguyên có liên hệ**.

## 11. Quy trình lập ngân sách và xử lý khi vượt budget

Có thể dùng quy trình sau cho một tính năng mới hoặc một service đang chậm:

1. **Xác định workload:** request/s, item/s, payload, mix thao tác, burst và dữ liệu lớn.
2. **Đặt SLO:** p95/p99 latency, throughput bền vững, tỷ lệ lỗi và giới hạn bộ nhớ.
3. **Vẽ critical path:** đánh dấu bước tuần tự, song song, I/O và queue.
4. **Chia latency budget:** phân bổ thời gian cho từng span, có phần dự phòng.
5. **Tính concurrency:** dùng Little's Law với throughput và thời gian trung bình; kiểm tra bằng telemetry.
6. **Lập memory budget:** base + live + in-flight + buffers + cache + temporary + runtime; dành headroom.
7. **Thử tải và profiling:** xác định bottleneck dưới workload đại diện.
8. **Chọn thay đổi nhỏ nhất có tác động:** query projection, index, giảm copy, bounded queue, batch hoặc bố cục dữ liệu.
9. **Đo lại cùng điều kiện:** xác nhận latency, throughput, memory và tính đúng đều đạt.
10. **Theo dõi sau triển khai:** quan sát drift của workload, dữ liệu và dependency; cập nhật budget khi điều kiện thay đổi.

### Khi vượt latency budget

- Nếu queue wait tăng: kiểm tra concurrency, admission control, tốc độ đến và năng lực downstream.
- Nếu database span tăng: kiểm tra query plan, index, connection pool, dữ liệu đọc và round-trip.
- Nếu CPU span tăng: profile hàm nóng, thuật toán, allocation và mẫu truy cập.
- Nếu network tăng: kiểm tra kích thước payload, số lần gọi, vùng triển khai và retry.
- Nếu p99 tăng nhưng p50 ổn: tìm outlier, lock, GC pause, cold path, dữ liệu lệch và dependency có tail latency cao.

### Khi vượt throughput budget

- Tìm giới hạn thực sự: CPU, DB, network, lock, queue hay quota dịch vụ ngoài.
- Giảm công việc không cần: projection, cache hợp lý, bỏ bước lặp, tránh tải toàn bộ dữ liệu.
- Xem batch khi nhiều phần tử có thể xử lý chung mà vẫn đáp ứng latency.
- Scale worker chỉ khi downstream còn capacity; scale tầng ứng dụng không giải quyết database đã bão hòa.
- Dùng backpressure để ngăn hệ thống nhận nhiều hơn khả năng xử lý bền vững.

### Khi vượt memory budget

- Tìm object được giữ lâu, cache không giới hạn, queue backlog và bản sao tạm.
- Giới hạn concurrency và queue bằng số phần tử hoặc byte.
- Dùng streaming/projection thay vì tải toàn bộ dataset.
- Giảm batch size hoặc xử lý theo chunk.
- Cân nhắc buffer tái sử dụng/pooling khi profiling chứng minh allocation là vấn đề và việc quản lý vòng đời an toàn.
- Kiểm tra cả native memory, stack, runtime và container limit.

## 12. Các đánh đổi cần đưa vào quyết định

| Thay đổi | Lợi ích có thể có | Chi phí/rủi ro |
|---|---|---|
| Tăng concurrency | Tăng throughput khi còn capacity | Tăng in-flight memory, contention, downstream load |
| Tăng batch size | Giảm overhead mỗi phần tử, tăng throughput | Tăng queue wait, peak memory, phạm vi retry |
| Cache thêm dữ liệu | Giảm I/O và latency đọc | Tăng memory, invalidation và stale data |
| Sao chép dữ liệu bất biến | Dễ theo dõi trạng thái, giảm chia sẻ mutable | Tăng allocation và memory bandwidth |
| Mutation có sở hữu | Giảm copy trong vòng lặp lớn | Cần kiểm soát aliasing và quyền sửa |
| SoA | Quét cột và vector hóa có thể hiệu quả | Nhiều mảng, đồng bộ index, code phức tạp hơn |
| SIMD | Tăng throughput phép toán phù hợp | Phụ thuộc phần cứng/runtime, xử lý tail/alignment |
| Giảm precision | Giảm memory/băng thông | Có thể làm sai kết quả; không phù hợp mọi miền |
| Scale-out | Tăng năng lực tổng | Tăng chi phí và áp lực lên shared dependency |

Không có lựa chọn tối ưu độc lập với yêu cầu. Với dữ liệu tài chính, tính đúng và quy tắc làm tròn có thể quan trọng hơn giảm vài byte. Với mô phỏng vật lý, precision phù hợp và throughput có thể là ưu tiên. Với API tương tác, tail latency và thời gian chờ có thể quan trọng hơn throughput cực đại.

## 13. Mẫu bảng ngân sách để dùng trong dự án

Có thể bắt đầu bằng một bảng đơn giản, sau đó thay số giả định bằng số đo:

| Nhóm | Chỉ số | Mục tiêu | Đo ở đâu | Trạng thái |
|---|---|---:|---|---|
| Latency | p95 end-to-end | ≤ 200 ms | API histogram | Chưa đo |
| Latency | p99 end-to-end | ≤ 350 ms | API histogram | Chưa đo |
| Throughput | Sustained request rate | ≥ 900 request/s | Load test | Chưa đo |
| Throughput | Peak tested capacity | ≥ 1.200 request/s | Load test | Chưa đo |
| Queue | Max queue wait | ≤ 20 ms mục tiêu | Queue metrics | Chưa đo |
| Memory | Container peak | ≤ 512 MiB | Runtime/container metrics | Chưa đo |
| Memory | In-flight memory | ≤ 20 MiB mục tiêu | Heap/profile + concurrency | Chưa đo |
| Correctness | Mất/cộng đôi giao dịch | 0 theo hợp đồng | Integration/replay test | Chưa đo |

Đây là **mẫu minh họa**, không phải số liệu đã đo từ một sản phẩm. Khi dùng trong dự án, mỗi dòng cần có owner, cửa sổ đo, workload, nguồn telemetry và cách xử lý khi vi phạm.

### Phân biệt mục tiêu, giả định và kết quả

- **Target:** mức hệ thống cần đạt.
- **Assumption:** giả định dùng để thiết kế, cần kiểm chứng.
- **Measurement:** số liệu thực tế thu được trong một môi trường và workload cụ thể.
- **Limit:** giới hạn cứng của nền tảng hoặc hợp đồng.
- **Headroom:** phần năng lực còn lại để hấp thụ biến động.

Không đổi một giả định thành “kết quả benchmark” trong báo cáo. Ví dụ, tính Little's Law từ 900 request/s và 120 ms là **ước lượng concurrency trung bình theo giả định**, không chứng minh hệ thống thực sự có 108 request in-flight.

## 14. Bài tập tự luyện

### Bài 1 — tính concurrency

Một API hoàn thành 500 request/s. Thời gian trung bình từ lúc nhận tới lúc hoàn tất là 80 ms.

- Tính số request in-flight trung bình theo định luật Little.
- Nếu latency trung bình tăng lên 200 ms trong khi throughput giữ nguyên, concurrency trung bình thay đổi thế nào?
- Vì sao không thể kết luận p95 bằng 80 ms?

**Gợi ý:** đổi mili giây thành giây; dùng \(L=\lambda W\). Little dùng thời gian trung bình, không phải percentile.

### Bài 2 — chia latency budget

Một request có mục tiêu p95 là 250 ms. Tracing cho thấy parse 10 ms, queue 70 ms, database 90 ms, tính toán 15 ms và response 10 ms.

- Tổng thời gian các span tuần tự là bao nhiêu?
- Thành phần nào đang tiêu thụ ngân sách lớn nhất?
- Có nên ưu tiên SIMD cho phép tính 15 ms không? Vì sao?
- Cần đo thêm gì để xác định queue wait có tăng theo tải không?

**Gợi ý:** cộng các span tuần tự được 195 ms, còn 55 ms cho overhead/dự phòng theo phép phân tích đơn giản. Queue và database là các ứng viên cần điều tra trước khi tối ưu phép tính nhỏ; phải xác minh critical path và phân bố thực tế.

### Bài 3 — tính memory budget

Một service có giới hạn 768 MiB. Base/runtime 300 MiB, cache 180 MiB, buffer 60 MiB. Có 240 request in-flight, mỗi request giữ 512 KiB dữ liệu tạm. Temporary peak khác là 40 MiB.

- Ước lượng tổng bộ nhớ theo mô hình đơn giản.
- Headroom còn lại là bao nhiêu?
- Nếu concurrency tăng gấp đôi, điều gì xảy ra?
- Nêu hai cách giảm memory mà không làm sai kết quả nghiệp vụ.

**Gợi ý:** 240 × 512 KiB = 120 MiB; tổng là 700 MiB, headroom khoảng 68 MiB. Tăng gấp đôi concurrency thêm 120 MiB và vượt giới hạn trong mô hình này. Có thể giới hạn concurrency, giảm bản sao, streaming hoặc giảm cache có kiểm soát.

### Bài 4 — batch và latency

Một pipeline nhận event với tốc độ trung bình 2.000 event/s. Batch 100 event mất 10 ms xử lý, batch 1.000 event mất 65 ms xử lý.

- Tính throughput xử lý lý thuyết nếu chỉ xét thời gian xử lý batch.
- Tại sao chưa thể kết luận batch 1.000 tốt hơn?
- Cần đo những chỉ số nào?

**Gợi ý:** 100/0,010 = 10.000 event/s; 1.000/0,065 ≈ 15.385 event/s. Nhưng còn thời gian gom batch, queueing, memory, p95/p99 end-to-end, retry và kích thước payload.

### Bài 5 — chọn kỹ thuật tối ưu

Một endpoint mất 400 ms p95; 320 ms nằm ở truy vấn database, 50 ms ở network và 30 ms ở tính toán. Bạn định chuyển phép tính sang SIMD.

- Giả thuyết này có phù hợp với số liệu không?
- Nêu ba hướng điều tra có khả năng tác động lớn hơn.
- Khi nào SIMD mới đáng thử?

**Gợi ý:** phần tính toán chỉ chiếm 7,5% tổng latency theo phép cộng đơn giản; SIMD không giải quyết 320 ms database. Hãy xem query plan/index, projection và số round-trip/cache; chỉ thử SIMD khi profiling chứng minh phép tính trên dữ liệu lớn là bottleneck.

## 15. Ghi nhớ

- **Định nghĩa workload trước:** tải trung bình/đỉnh, payload, mẫu truy cập, mix thao tác và yêu cầu đúng.
- **Latency là phân bố:** quan sát p50/p95/p99, critical path, queue wait và dependency; không chỉ nhìn trung bình.
- **Throughput phải có đơn vị:** request/s có thể che giấu số item hoặc byte xử lý trong mỗi request.
- **Concurrency liên hệ với latency và throughput:** dùng \(L=\lambda W\) khi hệ thống ổn định, với đơn vị nhất quán.
- **Memory là tổng nhiều vùng:** base, live, in-flight, queue, buffer, cache, temporary và runtime; quan tâm peak và headroom.
- **Batch và concurrency có đánh đổi:** có thể tăng throughput nhưng cũng tăng queueing, latency và memory.
- **Đo trước khi tối ưu:** profiling và load test quyết định có nên dùng projection, SoA, ECS, batch hoặc SIMD.

Lập ngân sách không phải dự đoán chính xác mọi chi phí ngay từ đầu. Đó là cách biến mục tiêu thành giả thuyết định lượng, đo thực tế, tìm nút thắt và cập nhật thiết kế. Trong lập trình định hướng dữ liệu, hiểu rõ **dữ liệu nào được đọc, được giữ bao lâu, được sao chép ở đâu và được xử lý theo mẫu nào** giúp cân bằng tính dễ hiểu với latency, throughput và memory.
