# Độ trễ, thông lượng và yêu cầu độ mới của kết quả

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **độ trễ (latency)**, **thông lượng (throughput)** và **độ mới của kết quả (freshness)** trong pipeline batch và streaming.
- Phân rã latency thành thời gian chờ gom batch, chờ queue, xử lý, truyền dữ liệu và công bố kết quả.
- Giải thích vì sao batch lớn thường tăng hiệu quả xử lý nhưng làm bản ghi đầu tiên phải chờ lâu hơn.
- Tính thời gian chờ gom batch, throughput theo batch size và backlog khi tốc độ đến lớn hơn tốc độ xử lý.
- Sử dụng Little's Law để liên hệ số phần tử đang nằm trong hệ thống, throughput và thời gian lưu lại trong điều kiện ổn định.
- So sánh batch, micro-batch và record-at-a-time streaming theo SLA về latency, throughput và freshness.
- Phân biệt event time, processing time, watermark và thời điểm kết quả được nhìn thấy ở downstream.
- Thiết kế SLO, metric và kiểm thử tải để phát hiện bottleneck, tail latency và dữ liệu đã cũ.

Trong **Dataflow Programming**, dữ liệu có thể được xử lý theo lô hoặc đi qua pipeline liên tục. Khi chọn cách tổ chức luồng, ba câu hỏi thường xuất hiện cùng lúc: **một kết quả mất bao lâu mới có? hệ thống xử lý được bao nhiêu dữ liệu? kết quả đang phản ánh dữ liệu mới đến mức nào?** Ba câu hỏi tương ứng với latency, throughput và freshness. Chúng có liên hệ chặt chẽ nhưng không thể thay thế cho nhau.

Một pipeline có throughput cao vẫn có thể tạo kết quả chậm vì chờ đủ batch lớn. Một stream xử lý từng record vẫn có thể cho dashboard cũ nếu downstream bị nghẽn. Một job batch có thể hoàn thành rất nhanh sau khi bắt đầu nhưng dữ liệu đã chờ nhiều giờ trong lịch chạy. Thiết kế tốt cần xác định yêu cầu của cả ba đại lượng thay vì chỉ tối ưu một con số.

## 1. Ba đại lượng cần phân biệt

### 1.1. Độ trễ (latency)

Latency là khoảng thời gian từ một mốc bắt đầu được xác định đến một mốc kết thúc được xác định. Với pipeline xử lý sự kiện, một cách đo phổ biến là:

\[
L_{e2e}=t_{visible}-t_{arrival}
\]

Trong đó:

- `t_arrival`: thời điểm sự kiện đến ranh giới đầu vào được đo.
- `t_visible`: thời điểm kết quả tương ứng có thể được downstream sử dụng.
- `L_e2e`: độ trễ đầu-cuối (*end-to-end latency*).

Phải ghi rõ hai mốc đo. Nếu chỉ đo thời gian CPU trong một operator, ta có **processing time**, không phải latency đầu-cuối. Một record có thể chỉ cần 2 ms CPU nhưng chờ 800 ms trong queue trước khi được xử lý.

### 1.2. Thông lượng (throughput)

Throughput là lượng công việc hoàn tất trong một đơn vị thời gian. Có thể đo theo:

- Records/second: số bản ghi hoàn tất mỗi giây.
- Events/second: số sự kiện được xử lý mỗi giây.
- Bytes/second: lưu lượng dữ liệu xử lý.
- Batches/minute hoặc jobs/hour: số batch/job hoàn tất.

Phải phân biệt **input rate** (tốc độ dữ liệu đi vào), **processing rate** (tốc độ xử lý) và **output/goodput** (tốc độ kết quả hợp lệ được công bố). Một hệ thống có thể nhận 10.000 record/s nhưng chỉ commit được 8.000 record/s; phần chênh lệch đang nằm trong backlog hoặc bị loại bỏ.

### 1.3. Độ mới của kết quả (freshness)

Freshness thể hiện kết quả đang phản ánh dữ liệu mới đến mức nào. Với dữ liệu có event timestamp, một phép đo thường dùng là tuổi của sự kiện mới nhất đã được phản ánh trong kết quả:

\[
FreshnessLag = t_{now}-t_{event,newest\_included}
\]

Giá trị càng nhỏ thì kết quả càng mới. Ví dụ dashboard được cập nhật lúc 10:05 nhưng sự kiện mới nhất trong snapshot có event time 10:00, thì snapshot đã phản ánh dữ liệu cũ khoảng 5 phút tại thời điểm quan sát.

Freshness khác với latency của một record cụ thể. Latency hỏi “sự kiện này mất bao lâu để có kết quả?”; freshness hỏi “kết quả hiện tại đã tụt sau thế giới thực bao lâu?”. Nếu nguồn không phát sự kiện mới, freshness lag có thể tăng dù pipeline không có record nào đang chờ. Khi đó cần phân biệt dữ liệu thực sự không thay đổi với nguồn bị mất kết nối.

### 1.4. So sánh nhanh

| Đại lượng | Câu hỏi | Đơn vị thường gặp | Ví dụ |
| --- | --- | --- | --- |
| Latency | Một record/request chờ bao lâu để có kết quả? | ms, s, min | p95 latency = 250 ms |
| Throughput | Bao nhiêu record được xử lý mỗi giây? | records/s, MB/s | 20.000 records/s |
| Freshness | Kết quả đang phản ánh dữ liệu mới nhất cách hiện tại bao lâu? | ms, s, min | freshness lag = 4 s |

```mermaid
flowchart LR
    EVENT["Event xảy ra"] --> ARRIVE["Event đến pipeline"]
    ARRIVE --> PROCESS["Queue + xử lý"]
    PROCESS --> VISIBLE["Kết quả visible"]
    EVENT -.->|"Freshness dựa trên event time mới nhất"| VISIBLE
    ARRIVE -.->|"Latency bắt đầu"| VISIBLE
    PROCESS -.->|"Throughput đếm kết quả hoàn tất theo thời gian"| VISIBLE
```

## 2. Phân rã latency đầu-cuối

Một record đi qua pipeline có thể trải qua nhiều giai đoạn:

\[
L_{e2e}=L_{ingest}+L_{batch}+L_{queue}+L_{process}+L_{transfer}+L_{commit}
\]

Trong đó:

- `L_ingest`: thời gian nhận, decode và xác thực đầu vào.
- `L_batch`: thời gian chờ gom đủ batch hoặc chờ timer flush.
- `L_queue`: thời gian chờ task/record được lấy ra xử lý.
- `L_process`: thời gian biến đổi, tính toán và join dữ liệu.
- `L_transfer`: thời gian truyền kết quả qua channel, broker hoặc network.
- `L_commit`: thời gian ghi bền và làm kết quả có thể đọc ở downstream.

Đây là cách phân rã cho một đường đi tuần tự. Với DAG có các nhánh chạy song song, thời gian chờ join thường bị chi phối bởi nhánh hoàn tất muộn nhất; không thể cộng toàn bộ thời gian của mọi nhánh như thể chúng chạy tuần tự.

### 2.1. Ví dụ latency theo từng giai đoạn

| Giai đoạn | Thời gian |
| --- | ---: |
| Nhận và decode | 4 ms |
| Chờ batch | 80 ms |
| Chờ queue | 25 ms |
| Xử lý | 18 ms |
| Truyền kết quả | 7 ms |
| Commit/visible | 6 ms |
| **Tổng** | **140 ms** |

Trong ví dụ này, tối ưu CPU từ 18 ms xuống 9 ms chỉ giảm latency 9 ms. Nếu yêu cầu p95 dưới 100 ms, phần chờ batch 80 ms mới là điểm cần xem xét đầu tiên.

### 2.2. Đo latency theo percentile

Không nên chỉ báo cáo latency trung bình. Phân bố thời gian thường có đuôi dài do GC, retry, queue burst, network hoặc một số key bị skew.

| Chỉ số | Ý nghĩa |
| --- | --- |
| p50 | Một nửa số mẫu có latency không vượt giá trị này |
| p90 | 90% số mẫu có latency không vượt giá trị này |
| p95 | 95% số mẫu có latency không vượt giá trị này |
| p99 | 99% số mẫu có latency không vượt giá trị này |
| max | Giá trị lớn nhất trong tập đo; nhạy với outlier |

Ví dụ p50 = 40 ms nhưng p99 = 2.000 ms cho thấy đa số request nhanh, nhưng một nhóm nhỏ bị chậm nghiêm trọng. Với trải nghiệm người dùng hoặc deadline nghiệp vụ, tail latency thường quan trọng hơn trung bình.

### 2.3. Chọn mốc đo đúng

- Dùng đồng hồ monotonic như `System.nanoTime()` để đo khoảng thời gian trong cùng tiến trình; không dùng `currentTimeMillis()` để tính duration vì đồng hồ hệ thống có thể được điều chỉnh.
- Dùng timestamp wall-clock/event-time để liên hệ sự kiện với thời gian nghiệp vụ, nhưng cần chú ý clock skew giữa các máy.
- Đo tại ranh giới đầu vào và thời điểm kết quả thực sự được commit/visible, không chỉ tại lúc callback kết thúc.
- Gắn trace/correlation ID để phân rã latency của cùng một record qua nhiều operator.

## 3. Throughput và nút thắt cổ chai

Trong pipeline tuần tự có các stage với năng lực xử lý ổn định `μ1`, `μ2`, ..., `μn`, throughput dài hạn bị giới hạn bởi stage chậm nhất:

\[
\mu_{pipeline}\leq \min(\mu_1,\mu_2,\ldots,\mu_n)
\]

Nếu stage được scale ngang, năng lực tổng có thể tăng gần theo số worker trong một số điều kiện, nhưng còn phụ thuộc partitioning, contention, I/O và overhead điều phối.

```mermaid
flowchart LR
    SOURCE["Source: 12k/s"] --> A["Decode: 20k/s"]
    A --> B["Enrich: 8k/s"]
    B --> C["Aggregate: 15k/s"]
    C --> SINK["Sink"]
```

Trong sơ đồ, `Enrich` là bottleneck ở 8.000 record/s nếu các con số là năng lực bền vững trên cùng đơn vị đo. Tăng decode từ 20.000 lên 30.000 record/s không làm throughput toàn pipeline vượt 8.000 record/s. Có thể cần tăng worker cho Enrich, cache dữ liệu tra cứu, batch request hoặc giảm chi phí xử lý của stage này.

### 3.1. Input rate lớn hơn processing rate

Gọi:

- `λ`: tốc độ record đi vào.
- `μ`: tốc độ record được xử lý hoàn tất.
- `Q(t)`: backlog tại thời điểm `t`.

Nếu tốc độ ổn định và `λ > μ`, backlog tăng xấp xỉ:

\[
Q(t)=Q(0)+(\lambda-\mu)t
\]

Ví dụ source phát 5.000 record/s, consumer xử lý 4.000 record/s. Backlog tăng khoảng 1.000 record/s; sau 60 giây có thể tích lũy thêm 60.000 record nếu không có backpressure, lưu bền, mở rộng năng lực hoặc loại bỏ dữ liệu.

Queue lớn chỉ trì hoãn thời điểm đầy. Nó không làm năng lực xử lý tăng lên.

### 3.2. Little's Law

Trong một hệ thống ổn định, với cùng ranh giới đo:

\[
L=\lambda W
\]

Trong đó:

- `L`: số phần tử trung bình đang ở trong hệ thống, gồm phần tử chờ và/hoặc đang xử lý tùy ranh giới đo.
- `λ`: throughput trung bình qua hệ thống.
- `W`: thời gian lưu lại trung bình của một phần tử trong cùng ranh giới.

Ví dụ hệ thống xử lý ổn định 500 record/s và trung bình có 2.000 record đang chờ hoặc xử lý. Thời gian lưu lại trung bình xấp xỉ:

\[
W=\frac{L}{\lambda}=\frac{2000}{500}=4\text{ s}
\]

Little's Law mô tả hệ thống ổn định trong dài hạn; không nên dùng nó như công thức dự báo chính xác cho backlog đang tăng không ổn định, hoặc khi `L`, `λ`, `W` được đo ở các ranh giới khác nhau.

## 4. Batch size ảnh hưởng latency và throughput như thế nào?

Batch gom nhiều record thành một đơn vị xử lý. Cách này có thể giảm chi phí cố định cho mỗi lần gọi database, network, serializer hoặc GPU kernel. Đổi lại, record đầu tiên phải chờ các record tiếp theo đến hoặc chờ timer flush.

### 4.1. Thời gian gom đủ batch

Giả sử record đến đều với tốc độ `λ` record/giây và batch được flush khi có đủ `B` record. Thời gian từ record đầu tiên đến record thứ B xấp xỉ:

\[
T_{fill}\approx\frac{B-1}{\lambda}
\]

Nếu record đến đều, thời gian chờ của các record trong batch lần lượt xấp xỉ:

\[
\frac{B-1}{\lambda},\frac{B-2}{\lambda},\ldots,0
\]

Thời gian chờ trung bình do gom batch:

\[
W_{batch}\approx\frac{B-1}{2\lambda}
\]

Đây là ước lượng với tốc độ đến đều, không có burst và batch được tính từ record đầu tiên. Nếu lưu lượng thay đổi, thời gian gom thực tế cũng thay đổi.

**Ví dụ:** `B=100`, tốc độ đến `λ=500 record/s`:

- Thời gian để batch đầy khoảng `99/500 = 0,198 s`.
- Thời gian chờ trung bình do gom batch khoảng `99/(2×500) = 0,099 s`.
- Record đầu tiên chờ gần 198 ms trước khi batch đầy; record cuối gần như không chờ giai đoạn gom.

### 4.2. Flush theo kích thước hoặc thời gian

Hệ thống micro-batch thường flush khi xảy ra điều kiện đầu tiên:

- Batch đạt `maxBatchSize`.
- Đã hết `maxWait` kể từ khi record đầu tiên vào batch.
- Source hoặc partition báo kết thúc.
- Có tín hiệu flush đặc biệt theo nghiệp vụ.

```mermaid
flowchart TD
    IN["Record đến"] --> ADD["Thêm vào batch hiện tại"]
    ADD --> SIZE{"Đã đủ maxBatchSize?"}
    SIZE -->|"Có"| FLUSH["Flush batch"]
    SIZE -->|"Không"| TIMER{"Đã hết maxWait?"}
    TIMER -->|"Có"| FLUSH
    TIMER -->|"Không"| ADD
    FLUSH --> PROCESS["Xử lý batch"]
    PROCESS --> RESET["Tạo batch tiếp theo"]
```

Timer giới hạn thời gian record đầu tiên phải chờ gom batch, nhưng không giới hạn toàn bộ end-to-end latency. Sau khi flush, batch vẫn có thể chờ queue, worker, I/O và commit.

### 4.3. Batch lớn amortize chi phí cố định

Giả sử xử lý một batch kích thước `B` mất:

\[
T(B)=T_0+B\cdot t
\]

Trong đó `T0` là chi phí cố định mỗi batch và `t` là chi phí trung bình cho một record. Throughput trong giai đoạn xử lý batch xấp xỉ:

\[
Throughput(B)=\frac{B}{T_0+B\cdot t}
\]

Khi B tăng, chi phí cố định được chia cho nhiều record hơn nên throughput có thể tăng và tiến gần `1/t`. Tuy nhiên, công thức không bao gồm thời gian gom batch, queue wait, contention và chi phí bộ nhớ; nó chỉ minh họa lợi ích amortize setup cost.

### 4.4. Batch size quá lớn

Batch quá lớn có thể gây:

- Record đầu batch chờ lâu hơn.
- Tăng memory footprint và áp lực GC.
- Một batch lỗi làm nhiều record phải retry hoặc xử lý lại.
- Thời gian xử lý một batch dài làm tăng tail latency.
- Ít batch hơn khiến worker khó cân bằng tải nếu partition bị skew.

Vì vậy, chọn batch size cần xét đồng thời throughput, latency, freshness, bộ nhớ và phạm vi retry.

## 5. Batch, micro-batch và streaming

| Đặc điểm | Batch | Micro-batch | Record-at-a-time streaming |
| --- | --- | --- | --- |
| Đơn vị xử lý | Tập dữ liệu lớn | Nhóm nhỏ theo size/time | Từng record hoặc event |
| Thời điểm chạy | Theo lịch hoặc khi có đủ dữ liệu | Flush định kỳ hoặc đủ batch | Khi record đến và downstream có demand |
| Latency thường gặp | Cao hơn, phụ thuộc lịch và kích thước lô | Trung bình/thấp hơn batch lớn | Có thể thấp, nhưng còn queue và xử lý |
| Throughput | Cao với xử lý tuần tự hóa/bulk | Cao nhờ amortize overhead | Có thể thấp hơn nếu overhead mỗi record lớn |
| Freshness | Theo chu kỳ job | Theo chu kỳ flush | Có thể gần thời gian thực |
| Bộ nhớ | Có thể lớn nếu tải cả tập | Giới hạn theo batch/queue | Phụ thuộc buffer, state và in-flight records |
| Lỗi/retry | Thường theo job/partition/batch | Theo batch hoặc record | Thường theo record, window hoặc checkpoint |
| Phù hợp | Báo cáo lớn, ETL định kỳ, backfill | Near-real-time analytics, ingest hiệu quả | Cảnh báo, sự kiện tương tác, cập nhật liên tục |

Streaming không tự động có latency thấp: một operator có thể đợi window đóng, một subscriber có thể thiếu demand hoặc sink có thể nghẽn. Batch không nhất thiết luôn chậm: batch nhỏ chạy liên tục hoặc job được kích hoạt theo sự kiện có thể đáp ứng freshness tốt. Phải đo toàn pipeline.

### 5.1. Ví dụ chọn mô hình theo yêu cầu

| Bài toán | Yêu cầu chính | Hướng khởi đầu |
| --- | --- | --- |
| Tạo báo cáo tài chính cuối ngày | Đầy đủ, nhất quán, không cần cập nhật từng giây | Batch theo ngày, kiểm tra đối soát |
| Dashboard doanh thu gần thời gian thực | Freshness vài giây, throughput lớn | Micro-batch ngắn hoặc streaming aggregate |
| Phát hiện giao dịch bất thường | Latency thấp, xử lý theo sự kiện | Streaming với giới hạn in-flight và state theo key |
| Backfill lịch sử nhiều tháng | Throughput và khả năng retry theo partition | Batch song song có quota tài nguyên |
| Đồng bộ chỉ mục tìm kiếm | Freshness vài phút, tải có burst | Micro-batch theo size/time, durable queue |

## 6. Windowing và freshness trong streaming

Streaming thường tạo kết quả tổng hợp theo cửa sổ (*window*). Cửa sổ làm rõ phạm vi dữ liệu được gom, nhưng cũng tạo độ trễ chờ đóng cửa sổ hoặc chờ dữ liệu trễ.

### 6.1. Tumbling window

Tumbling window có kích thước cố định và không chồng lấn. Ví dụ tổng số đơn trong mỗi phút:

```mermaid
flowchart LR
    W1["10:00-10:01"] --> R1["Aggregate 1"]
    W2["10:01-10:02"] --> R2["Aggregate 2"]
    W3["10:02-10:03"] --> R3["Aggregate 3"]
```

Nếu kết quả chỉ được phát khi cửa sổ một phút đóng, sự kiện đến ngay sau đầu cửa sổ có thể phải chờ gần một phút trước khi có aggregate cuối cùng. Sự kiện đến sát cuối cửa sổ chờ ít hơn. Đây là latency do ngữ nghĩa cửa sổ, không nhất thiết là do xử lý chậm.

### 6.2. Processing time và event time

- **Processing time:** thời điểm engine nhận hoặc xử lý record.
- **Event time:** thời điểm sự kiện xảy ra theo timestamp trong dữ liệu.
- **Ingestion time:** thời điểm hệ thống ingest record, thường được gán tại ranh giới nhận dữ liệu.

Nếu mạng chậm hoặc source gửi lại dữ liệu cũ, processing time có thể khác event time đáng kể. Window theo processing time phản ánh lúc hệ thống nhìn thấy dữ liệu; window theo event time phản ánh lúc sự kiện xảy ra.

### 6.3. Watermark và dữ liệu đến trễ

Watermark biểu diễn tiến độ event-time mà engine ước lượng theo quy tắc của nguồn. Khi watermark vượt qua cuối cửa sổ, engine có thể phát kết quả theo chính sách. Watermark không chứng minh tuyệt đối rằng không còn sự kiện cũ hơn; event đến sau watermark có thể được xử lý theo allowed lateness, phát correction/retraction hoặc đưa vào nhánh late-data.

Ví dụ cửa sổ `10:00–10:01` có allowed lateness 10 giây. Engine có thể chờ watermark vượt cuối cửa sổ và thêm khoảng chấp nhận late event trước khi chốt kết quả cuối. Chi tiết thời điểm phát phụ thuộc engine, trigger và cấu hình; không thể suy ra chỉ từ kích thước cửa sổ.

### 6.4. Freshness của aggregate

Một aggregate có thể được phát lúc 10:01:05 nhưng chỉ phản ánh sự kiện đến event time 10:00:50. Freshness lag khi đó xấp xỉ 15 giây tại thời điểm phát, dù processing latency của những record vừa đến có thể rất thấp.

Để cải thiện freshness, có thể:

- Dùng cửa sổ ngắn hơn hoặc trigger phát kết quả từng phần.
- Giảm allowed lateness nếu nghiệp vụ chấp nhận bỏ/sửa ít dữ liệu trễ hơn.
- Tăng năng lực xử lý để watermark tiến nhanh hơn.
- Theo dõi source lag và phân biệt nguồn im lặng với consumer bị nghẽn.
- Phát snapshot provisional rồi phát correction khi dữ liệu trễ đến, nếu downstream hỗ trợ cập nhật.

Mỗi lựa chọn có trade-off giữa độ mới, tính đầy đủ và số lần cập nhật kết quả.

## 7. Queueing, burst và tail latency

Latency thường tăng mạnh khi utilization tiến gần giới hạn năng lực. Khi worker gần như luôn bận, một burst nhỏ cũng có thể tạo queue chờ dài.

### 7.1. Utilization

Với một worker đơn giản, nếu tốc độ đến là `λ` và năng lực phục vụ là `μ`, utilization lý tưởng:

\[
\rho=\frac{\lambda}{\mu}
\]

Khi `ρ` tiến gần 1, hệ thống có ít khoảng trống để hấp thụ biến động. Nếu `ρ > 1` kéo dài, backlog tăng. Với nhiều worker, mô hình cần xét tổng năng lực và phân phối task; công thức đơn giản này chỉ là trực giác cho một server ổn định.

### 7.2. Burst và buffer

Buffer hữu hạn giúp hấp thụ burst ngắn. Nếu source phát 4.000 record/s trong 5 giây nhưng consumer có thể xử lý 5.000 record/s sau burst, một queue đủ lớn có thể hấp thụ đỉnh và sau đó được làm rỗng. Nếu source duy trì 6.000 record/s trong khi consumer chỉ xử lý 4.000 record/s, queue sẽ tiếp tục tăng.

Backpressure giúp điều tiết source khi downstream chậm. Durable queue/log giúp giữ backlog qua thời gian dài hơn, nhưng cần retention, quota dung lượng và chính sách khi consumer lag quá mức.

### 7.3. Vì sao p99 tăng trước khi throughput giảm?

Khi hệ thống gần bão hòa, một số request gặp queue dài hoặc retry, làm tail latency tăng trước khi throughput trung bình giảm rõ rệt. Nếu chỉ theo dõi throughput tổng, ta có thể bỏ lỡ dấu hiệu sắp quá tải. Nên theo dõi đồng thời p50/p95/p99, queue depth, oldest pending age, error/retry rate và resource utilization.

## 8. Thiết kế SLA/SLO cho batch và streaming

Một yêu cầu “gần thời gian thực” chưa đủ cụ thể. Cần chuyển nó thành chỉ tiêu đo được.

Ví dụ SLO cho pipeline cập nhật dashboard:

| Chỉ tiêu | Mục tiêu minh họa | Cách đo |
| --- | --- | --- |
| End-to-end latency | p95 dưới 3 giây | Event arrival đến lúc snapshot visible |
| Freshness lag | p95 dưới 5 giây | Now trừ event time mới nhất trong snapshot |
| Throughput | 20.000 event/s bền vững | Số event hợp lệ được commit mỗi giây |
| Backlog | Không tăng liên tục trong tải mục tiêu | Queue depth và consumer lag |
| Completeness | Không mất event thuộc phạm vi cam kết | Đối soát offset/count/checkpoint |

Các con số trên chỉ là ví dụ. SLA/SLO thật phải dựa trên nhu cầu người dùng, năng lực hạ tầng và chi phí. Nếu throughput yêu cầu cao hơn năng lực bền vững, latency và freshness cuối cùng sẽ xấu đi hoặc hệ thống phải áp dụng backpressure/overflow.

### 8.1. Đừng dùng một SLO thay cho tất cả

- Latency p95 tốt không bảo đảm freshness tốt nếu source ngừng gửi dữ liệu.
- Freshness tốt ở snapshot mới nhất không bảo đảm mọi event lịch sử đã được xử lý đầy đủ.
- Throughput cao không bảo đảm kết quả được commit bền vững; có thể mới chỉ đo records read hoặc records emitted.
- Backlog thấp không bảo đảm pipeline khỏe nếu source đang mất dữ liệu hoặc bị reject.

Nên đo rõ mốc **received**, **processed**, **emitted**, **committed** và **visible** để biết hệ thống đang báo cáo giai đoạn nào.

## 9. Java 17: đo latency, throughput và freshness

Ví dụ sau mô phỏng một pipeline xử lý tuần tự. Mỗi sample ghi lại:

- `eventTime`: thời điểm sự kiện xảy ra theo wall-clock.
- `receivedNanos`: thời điểm nhận trong tiến trình.
- `visibleNanos`: thời điểm kết quả được công bố trong tiến trình.

Duration dùng `System.nanoTime()`; freshness dùng event timestamp và đồng hồ wall-clock. Trong hệ thống phân tán, hai máy cần đồng bộ thời gian hoặc dùng thêm watermark/offset để diễn giải freshness đáng tin cậy.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class PipelineMetricsDemo {
    record Sample(
        String id,
        Instant eventTime,
        long receivedNanos,
        long visibleNanos
    ) {}

    static double percentileMs(List<Long> values, double percentile) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("No samples");
        }
        List<Long> sorted = new ArrayList<>(values);
        Collections.sort(sorted);
        int index = (int) Math.ceil(percentile * sorted.size()) - 1;
        index = Math.max(0, Math.min(index, sorted.size() - 1));
        return sorted.get(index) / 1_000_000.0;
    }

    static void report(
        List<Sample> samples,
        long measurementStart,
        long measurementEnd
    ) {
        List<Long> latencyNanos = samples.stream()
            .map(s -> s.visibleNanos() - s.receivedNanos())
            .toList();

        double elapsedSeconds =
            (measurementEnd - measurementStart) / 1_000_000_000.0;
        double throughput = samples.size() / elapsedSeconds;

        Instant newestIncludedEvent = samples.stream()
            .map(Sample::eventTime)
            .max(Instant::compareTo)
            .orElseThrow();
        long freshnessMs = Duration.between(
            newestIncludedEvent, Instant.now()).toMillis();

        System.out.printf("records=%d%n", samples.size());
        System.out.printf("throughput=%.1f records/s%n", throughput);
        System.out.printf("latency p50=%.2f ms%n", percentileMs(latencyNanos, 0.50));
        System.out.printf("latency p95=%.2f ms%n", percentileMs(latencyNanos, 0.95));
        System.out.printf("latency p99=%.2f ms%n", percentileMs(latencyNanos, 0.99));
        System.out.printf("freshness lag=%d ms%n", freshnessMs);
    }

    public static void main(String[] args) throws InterruptedException {
        List<Sample> samples = new ArrayList<>();
        long start = System.nanoTime();

        for (int i = 1; i <= 100; i++) {
            Instant eventTime = Instant.now();
            long received = System.nanoTime();

            // Mô phỏng xử lý; thay bằng công việc thực tế của pipeline.
            Thread.sleep(1);

            long visible = System.nanoTime();
            samples.add(new Sample("E-" + i, eventTime, received, visible));
        }

        long end = System.nanoTime();
        report(samples, start, end);
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac PipelineMetricsDemo.java
java PipelineMetricsDemo
```

Các con số thay đổi theo máy và tải. Ví dụ này đo throughput của vòng mô phỏng từ lúc bắt đầu đến khi hoàn tất 100 record, latency từ lúc nhận đến lúc visible của từng record và freshness theo event time mới nhất trong tập kết quả.

**Giới hạn:** ví dụ dùng một thread và `Thread.sleep` để minh họa phép đo, không phải benchmark. `eventTime` và `Instant.now()` dùng đồng hồ wall-clock cùng tiến trình; khi event timestamp đến từ máy khác, clock skew có thể làm freshness sai. Không dùng kết quả chạy mẫu này để chọn capacity production.

## 10. Java: gom micro-batch theo size hoặc timeout

Đoạn mã sau minh họa cách lấy một batch từ bounded queue. Batch kết thúc khi đạt `maxBatchSize` hoặc hết `maxWait` kể từ khi phần tử đầu tiên được lấy. `BlockingQueue.put()` ở phía producer sẽ chờ khi queue đầy, qua đó tạo backpressure trong tiến trình.

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;

public class MicroBatchCollector {
    record Event(String id, long payloadBytes) {}

    static List<Event> nextBatch(
        BlockingQueue<Event> queue,
        int maxBatchSize,
        Duration maxWait,
        BooleanSupplier producerFinished
    ) throws InterruptedException {
        if (maxBatchSize <= 0 || maxWait.isNegative() || maxWait.isZero()) {
            throw new IllegalArgumentException("Invalid batch policy");
        }

        Event first = queue.poll(100, TimeUnit.MILLISECONDS);
        if (first == null) {
            return List.of();
        }

        List<Event> batch = new ArrayList<>(maxBatchSize);
        batch.add(first);
        long deadline = System.nanoTime() + maxWait.toNanos();

        while (batch.size() < maxBatchSize && !producerFinished.getAsBoolean()) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                break;
            }
            Event next = queue.poll(remaining, TimeUnit.NANOSECONDS);
            if (next == null) {
                break;
            }
            batch.add(next);
        }

        return List.copyOf(batch);
    }
}
```

Ví dụ này chỉ cung cấp hàm gom batch; caller cần lặp gọi `nextBatch`, xử lý batch trả về và quản lý lifecycle của producer. Khi producer kết thúc, caller phải bảo đảm mọi event còn trong queue được drain hết trước khi dừng consumer. Nếu producer có thể kết thúc trong lúc batch đang chờ, `producerFinished` giúp collector không phải chờ đủ `maxWait` khi đã biết sẽ không có event mới.

Trong production, nên cân nhắc thêm giới hạn tổng byte của batch, xử lý exception ở sink, retry theo batch/record, shutdown signal rõ ràng và metric cho batch size thực tế, batch wait time, queue depth và flush reason.

## 11. Cách chọn batch size và flush interval

Một quy trình thực tế:

1. Xác định SLO latency/freshness và throughput mục tiêu.
2. Đo tốc độ đến trung bình, burst và kích thước payload.
3. Ước tính thời gian gom batch theo `B` và `λ`.
4. Đo thời gian xử lý batch theo nhiều kích thước; không giả định throughput tăng tuyến tính vô hạn.
5. Chọn `maxBatchSize` và `maxWait` để giới hạn cả latency lẫn memory.
6. Kiểm tra p95/p99 khi sink chậm, queue gần đầy hoặc có retry.
7. Đo freshness theo event time/offset, không chỉ theo thời điểm flush.
8. Thử nghiệm với burst, nguồn im lặng, dữ liệu trễ và restart.

### 11.1. Ví dụ cân bằng batch size

Giả sử:

- Source trung bình 2.000 record/s.
- Batch size mục tiêu 200 record.
- Thời gian xử lý batch trung bình 30 ms.
- Chi phí cố định cho mỗi batch đã được tối ưu.

Thời gian gom đủ 200 record theo tốc độ đều xấp xỉ:

\[
T_{fill}=\frac{199}{2000}=99.5\text{ ms}
\]

Thời gian chờ gom trung bình xấp xỉ 49,75 ms. Thời gian xử lý batch là 30 ms, nên phần latency tối thiểu của record đầu tiên đã có khoảng 129,5 ms trước khi cộng queue, truyền và commit. Nếu SLO p95 là 100 ms, batch size 200 có thể không phù hợp dù throughput xử lý batch rất tốt.

Có thể giảm batch size, đặt timer flush ngắn hơn hoặc dùng streaming cho nhánh cần phản hồi nhanh. Một lựa chọn khác là tách đường xử lý: nhánh cảnh báo đi theo stream, nhánh báo cáo đi theo batch.

## 12. Các lỗi thường gặp khi đọc metric

| Nhầm lẫn | Vì sao sai | Cách đo đúng |
| --- | --- | --- |
| Throughput cao nghĩa là latency thấp | Batch lớn có thể xử lý nhanh nhưng record phải chờ gom | Đo latency per-record và batch wait |
| Latency thấp nghĩa là freshness tốt | Source có thể ngừng gửi hoặc dữ liệu đã cũ trước khi ingest | Đo event-time lag và source health |
| Queue depth thấp nghĩa là pipeline khỏe | Producer có thể bị reject hoặc không phát dữ liệu | Đối chiếu input, output, error và dropped count |
| Trung bình thấp nghĩa là mọi request nhanh | Tail latency có thể rất cao | Theo dõi p50/p95/p99 và max |
| Flush interval là end-to-end latency | Sau flush còn queue, processing và commit | Đo từ arrival đến visible |
| Đếm record emitted là record đã lưu bền | Sink có thể chưa commit hoặc transaction thất bại | Đo committed/visible records riêng |
| Watermark hiện tại là không còn late event | Watermark là tiến độ ước lượng theo chính sách | Theo dõi late events và correction |
| Tăng batch size luôn tăng throughput | Có thể tăng memory, GC, retry cost và tail latency | Benchmark nhiều batch size dưới tải thực |

## 13. Quan sát vận hành và kiểm thử tải

Một dashboard cho batch/stream nên có các metric:

| Metric | Mục đích |
| --- | --- |
| `input_records_total` | Tổng số record được nhận |
| `processed_records_total` | Số record đã xử lý |
| `committed_records_total` | Số record đã commit bền vững |
| `records_per_second` | Throughput theo stage và toàn pipeline |
| `end_to_end_latency` | Latency từ input đến visible |
| `queue_wait_seconds` | Thời gian chờ trong queue |
| `batch_wait_seconds` | Thời gian chờ gom batch |
| `batch_size` | Kích thước batch thực tế |
| `batch_flush_total{reason}` | Số lần flush theo size, timer hoặc end-of-stream |
| `queue_depth` | Backlog hiện tại |
| `oldest_pending_age` | Tuổi record đang chờ lâu nhất |
| `freshness_lag_seconds` | Độ trễ event-time của dữ liệu mới nhất đã phản ánh |
| `watermark_lag_seconds` | Độ trễ watermark theo định nghĩa engine |
| `late_records_total` | Số record đến trễ |
| `retry_total` / `dropped_total` | Mức retry và mất dữ liệu |

Tên metric ở đây là gợi ý, cần chuẩn hóa theo hệ thống thực tế. Không đưa `eventId` hoặc `requestId` duy nhất vào label có cardinality cao; dùng log/trace cho định danh từng record.

### 13.1. Các kịch bản kiểm thử

- **Steady state:** source phát ổn định ở tốc độ mục tiêu; kiểm tra throughput, p95/p99 và freshness.
- **Burst:** tăng tốc độ đến trong thời gian ngắn; kiểm tra buffer có hấp thụ được và backlog có giảm sau burst không.
- **Overload kéo dài:** `λ > μ`; xác nhận backpressure, reject hoặc durable spill hoạt động theo hợp đồng.
- **Low traffic:** không đủ batch size; kiểm tra timer flush có giới hạn thời gian chờ không.
- **Slow sink:** tăng thời gian commit; kiểm tra queue depth và freshness lag.
- **Late data:** phát record có event time cũ sau watermark; kiểm tra correction/late-data policy.
- **Restart:** dừng và khởi động lại worker; kiểm tra batch đang giữ, checkpoint và duplicate.
- **Skew:** một key có lưu lượng cao hơn nhiều key khác; kiểm tra partition và tail latency.

## 14. Bài tập thực hành

### Bài 1: phân biệt ba chỉ số

Một dashboard vừa được cập nhật lúc 10:05:00. Sự kiện mới nhất trong snapshot có event time 10:04:52. Một sự kiện `E-77` xảy ra lúc 10:04:50 và kết quả của nó visible lúc 10:04:53.

1. Latency của `E-77` tính từ event time đến visible là bao nhiêu?
2. Freshness lag của snapshot tại 10:05:00 là bao nhiêu?
3. Vì sao hai giá trị không giống nhau?

### Bài 2: tính batch wait

Record đến đều với tốc độ 400 record/s. Batch size là 80.

1. Thời gian gom batch tối đa từ record đầu tiên đến record thứ 80 xấp xỉ bao nhiêu?
2. Thời gian chờ gom trung bình trong batch xấp xỉ bao nhiêu?
3. Nếu SLO p95 end-to-end là 100 ms, batch size 80 có cần xem xét lại không? Vì sao?

### Bài 3: throughput và backlog

Pipeline nhận 3.500 record/s và xử lý 3.000 record/s. Queue ban đầu rỗng, tốc độ ổn định trong 2 phút.

1. Backlog tăng bao nhiêu record/s?
2. Sau 2 phút có khoảng bao nhiêu record tồn đọng?
3. Nêu ba cách xử lý và trade-off.

### Bài 4: Little's Law

Một pipeline ổn định có throughput 250 record/s và trung bình 1.500 record đang chờ hoặc xử lý trong ranh giới đo.

1. Thời gian lưu lại trung bình xấp xỉ bao nhiêu?
2. Nếu throughput không đổi nhưng số record trong hệ thống tăng gấp đôi, thời gian lưu lại trung bình thay đổi ra sao?
3. Vì sao không nên áp dụng trực tiếp công thức cho hệ thống backlog tăng liên tục?

### Bài 5: chọn batch, micro-batch hay stream

Đề xuất mô hình cho ba yêu cầu:

1. Báo cáo đối soát cần dữ liệu đầy đủ, có thể chạy mỗi đêm.
2. Dashboard cần cập nhật trong vòng 5 giây với hàng chục nghìn sự kiện mỗi giây.
3. Cảnh báo gian lận cần kết quả trong vài trăm mili giây.

Giải thích cách đo latency, throughput và freshness cho từng trường hợp.

### Bài 6: watermark và dữ liệu trễ

Một cửa sổ event-time kết thúc lúc 10:01. Kết quả được phát lúc 10:01:08. Một record có event time 10:00:55 đến lúc 10:01:12.

1. Vì sao record này có thể được xem là late event?
2. Kết quả đã phát có thể được xử lý thế nào?
3. Watermark có bảo đảm không còn record cũ hơn không?

### Đáp án tham khảo

- **Bài 1:** Latency của E-77 là 3 giây. Freshness lag của snapshot là 8 giây. Latency đo một event cụ thể từ lúc xảy ra đến khi visible; freshness đo tuổi event mới nhất được phản ánh trong snapshot tại thời điểm quan sát.
- **Bài 2:** `T_fill ≈ (80-1)/400 = 197,5 ms`; thời gian chờ gom trung bình khoảng `98,75 ms`. Chỉ riêng thời gian gom trung bình đã gần SLO 100 ms và record đầu chờ gần 197,5 ms, nên batch size 80 không phù hợp nếu p95 end-to-end phải dưới 100 ms; cần giảm batch hoặc flush timer sớm hơn.
- **Bài 3:** Chênh lệch là 500 record/s; sau 120 giây backlog tăng khoảng 60.000 record. Có thể backpressure source (giữ dữ liệu nhưng tăng chờ), mở rộng/tối ưu consumer (tốn tài nguyên), hoặc spill sang durable storage (cần retention và xử lý lag). Tăng queue RAM chỉ trì hoãn lúc đầy.
- **Bài 4:** `W=L/λ=1500/250=6 giây`. Nếu L tăng gấp đôi trong khi throughput giữ nguyên và hệ thống vẫn ổn định, W trung bình tăng xấp xỉ gấp đôi thành 12 giây. Khi backlog tăng không ổn định, các giả định steady-state của Little's Law không còn phù hợp để dự báo trực tiếp.
- **Bài 5:** (1) Batch theo đêm, đo thời gian hoàn tất job, số record commit và freshness tính từ thời điểm dữ liệu đầu vào được chốt. (2) Micro-batch ngắn hoặc streaming aggregate, đo p95 latency, event-time freshness lag và sustained throughput. (3) Streaming theo record, giới hạn queue/concurrency, đo p95/p99 từ event arrival đến quyết định visible và theo dõi backlog.
- **Bài 6:** Record có event time thuộc cửa sổ đã đóng nhưng đến sau thời điểm phát kết quả nên có thể là late event. Engine có thể bỏ, đưa vào late-data stream hoặc phát correction/retraction tùy allowed lateness. Watermark là ước lượng tiến độ event-time, không bảo đảm tuyệt đối rằng không còn event cũ hơn.

## Tổng kết

Latency đo thời gian để một record có kết quả; throughput đo lượng công việc hoàn tất mỗi đơn vị thời gian; freshness đo mức độ mới của dữ liệu được phản ánh trong kết quả hiện tại. Batch size lớn có thể tăng throughput nhờ giảm chi phí cố định, nhưng làm tăng thời gian gom và memory; streaming có thể giảm thời gian chờ nhưng vẫn chịu queue, window, backpressure và sink latency. Muốn chọn đúng mô hình, cần đo end-to-end latency theo percentile, throughput đã commit, freshness theo event time/offset và backlog cùng lúc. SLO rõ ràng, buffer có giới hạn và kiểm thử steady state/burst/overload giúp pipeline đáp ứng đồng thời yêu cầu tốc độ xử lý và độ mới của kết quả.
