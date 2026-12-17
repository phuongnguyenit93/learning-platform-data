# Theo dõi thời gian chạy, thông lượng, độ trễ và tỷ lệ lỗi

Một pipeline có trạng thái **SUCCESS** chưa chắc đã phục vụ dữ liệu đúng lúc: job có thể chạy lâu gấp ba lần bình thường, xử lý ít bản ghi hơn dự kiến, tạo ra dữ liệu trễ hoặc âm thầm loại bỏ hàng nghìn sự kiện. Ngược lại, một pipeline đang chạy lâu không nhất thiết bị lỗi nếu khối lượng đầu vào tăng mà thông lượng vẫn đáp ứng mục tiêu.

**Pipeline observability (khả năng quan sát pipeline)** giúp trả lời **đang xảy ra điều gì, xảy ra ở đâu, tác động đến dữ liệu nào và cần điều tra nguyên nhân nào** từ tín hiệu vận hành thực tế. Bốn nhóm chỉ số cơ bản của bài này là **thời gian chạy (runtime/duration)**, **thông lượng (throughput)**, **độ trễ (latency/lag)** và **tỷ lệ lỗi (error rate)**. Chúng phải được đọc cùng trạng thái công bố dữ liệu, chất lượng và thông tin lineage.

Trong module **DATA_ENGINEERING**, các chỉ số này áp dụng cho cả pipeline theo lô và thời gian thực trên kho dữ liệu/lakehouse, Spark, dbt, bộ điều phối và công cụ DataOps. Bài học thuộc chương **Quan sát pipeline** và tập trung vào cách **định nghĩa, đo, hiển thị, cảnh báo và điều tra** bốn chỉ số trên.

## 1. Mục tiêu học tập và phân biệt các chỉ số

Sau bài này, bạn có thể:

1. Định nghĩa runtime, throughput, latency và error rate bằng công thức, đơn vị và mẫu số nhất quán.
2. Phân biệt thời gian chạy của một job với độ trễ dữ liệu từ nguồn đến khi consumer nhìn thấy kết quả.
3. Thiết kế phép đo cho batch, micro-batch, streaming và từng bước trong pipeline.
4. Gắn metrics với logs, traces, run ID, dữ liệu đầu ra và data lineage để truy tìm sự cố.
5. Thiết kế dashboard, SLI/SLO, cảnh báo và quy trình điều tra có thể áp dụng trong DataOps.

| Chỉ số | Câu hỏi chính | Đơn vị ví dụ | Những điều dễ nhầm |
| --- | --- | --- | --- |
| **Runtime / duration** | Một job/task chạy bao lâu từ khi bắt đầu đến khi kết thúc? | giây, phút | Không bao gồm thời gian xếp hàng nếu chỉ tính từ started_at. |
| **Throughput** | Mỗi đơn vị thời gian hệ thống nhận/xử lý/xuất được bao nhiêu dữ liệu? | rows/s, events/s, MB/s | Số bản ghi đầu vào không nhất thiết bằng số bản ghi đầu ra sau filter/aggregate. |
| **Latency** | Dữ liệu mất bao lâu từ một mốc nguồn đến mốc có thể dùng? | ms, giây, phút | Khác runtime; cùng một job có thể chạy nhanh nhưng dữ liệu vẫn cũ. |
| **Lag / backlog** | Còn bao nhiêu dữ liệu đang chờ được tiêu thụ/xử lý? | offsets, events, bytes, giây | Offset lag không tự chuyển thành độ trễ thời gian nếu tốc độ đến thay đổi. |
| **Error rate** | Tỷ lệ đơn vị xử lý nào thất bại hoặc bị từ chối? | %, lỗi/giây | Lỗi theo lần thử job khác lỗi theo logical run và lỗi theo bản ghi. |

**Nguyên tắc:** mỗi chỉ số phải kèm **đối tượng đo**, **điểm bắt đầu/kết thúc**, **đơn vị**, **cửa sổ thời gian**, **cách xử lý retry**, **mẫu số** và **phạm vi dữ liệu**. Nếu thiếu một trong các định nghĩa quan trọng, so sánh giữa hai dashboard có thể sai dù cả hai hệ thống đều tính toán đúng.

## 2. Mô hình các điểm đo trong pipeline

Xét đường đi dữ liệu đơn hàng từ ứng dụng tới báo cáo doanh thu:

~~~mermaid
flowchart LR
    A["Nguồn phát sinh đơn hàng"] --> B["CDC / Kafka"]
    B --> C["Spark ingest / Bronze"]
    C --> D["Spark transform / Silver"]
    D --> E["dbt mart / Gold"]
    E --> F["Dashboard / API"]
    G["Telemetry: metrics, logs, traces"] -. "Thu thập" .-> B
    G -. "Thu thập" .-> C
    G -. "Thu thập" .-> D
    G -. "Thu thập" .-> E
    H["Run metadata + lineage"] -. "Liên kết nguồn/đầu ra" .-> C
    H -. "Liên kết nguồn/đầu ra" .-> E
~~~

Một sự kiện có thể có các mốc:

| Mốc | Ý nghĩa |
| --- | --- |
| **event_at** | Thời điểm sự kiện nghiệp vụ xảy ra ở nguồn; cần xác định độ tin cậy của đồng hồ nguồn. |
| **ingested_at** | Thời điểm hệ thống ingest chấp nhận hoặc ghi bền vững sự kiện. |
| **processing_started_at** | Thời điểm job/partition/micro-batch bắt đầu xử lý. |
| **processing_finished_at** | Thời điểm xử lý xong; kết quả có thể chưa được commit/công bố. |
| **published_at / available_at** | Thời điểm dữ liệu đầu ra đã commit, kiểm tra đạt và consumer có thể truy vấn theo hợp đồng. |
| **observed_at** | Thời điểm hệ thống giám sát ghi nhận phép đo. |

**Đừng dùng observed_at thay cho thời điểm nghiệp vụ**: metric được gửi trễ qua mạng không làm thay đổi thời điểm sự kiện xảy ra. Đối với streaming, kết quả có thể được commit theo từng micro-batch; đối với batch, nhiều task có thể hoàn thành trước khi toàn bộ dataset sẵn sàng.

### 2.1. Các loại tín hiệu cùng hỗ trợ quan sát

- **Metrics:** các chuỗi số theo thời gian, phù hợp dashboard và alert: duration histogram, throughput counter, backlog gauge, error counter.
- **Logs:** sự kiện chi tiết có cấu trúc, ví dụ một task gặp lỗi khi đọc partition nào, thông báo nguyên nhân và cách xử lý.
- **Traces:** chuỗi thao tác/spans có liên kết ngữ cảnh qua nhiều dịch vụ và công việc để chỉ ra bước nào chiếm thời gian; với batch lớn có thể dùng trace theo job/micro-batch và sampling phù hợp.
- **Run metadata:** lịch dự kiến, trạng thái từng lần chạy, phiên bản code, số hàng đọc/ghi, snapshot dữ liệu, retry và thời điểm công bố.
- **Lineage:** quan hệ giữa dữ liệu nguồn, phép biến đổi và đầu ra; hỗ trợ xác định những consumer chịu ảnh hưởng khi một pipeline chậm hoặc sai.

Metrics cho biết **vấn đề bắt đầu khi nào**; logs, traces và metadata giúp điều tra **vì sao**; lineage giúp xác định **ảnh hưởng lan tới đâu**. Không loại nào thay thế hoàn toàn loại còn lại.

## 3. Thời gian chạy: đo đúng phạm vi và phân phối

Với một lần chạy hoàn chỉnh:

\[
\text{runtime\_seconds} = \text{finished\_at} - \text{started\_at}
\]

Nếu job bắt đầu lúc 06:07 và kết thúc lúc 06:25, **runtime = 18 phút = 1.080 giây**. Khi đo trực tiếp trong một tiến trình, nên dùng **đồng hồ đơn điệu (monotonic clock)** cho elapsed time; timestamp UTC được lưu riêng để tương quan logs giữa các hệ thống.

Thời gian từ lịch dự kiến tới kết quả cuối có thể gồm các thành phần khác:

\[
\begin{aligned}
\text{schedule delay} &= \text{started\_at} - \text{scheduled\_at}\\
\text{run duration} &= \text{finished\_at} - \text{started\_at}\\
\text{publish delay} &= \text{available\_at} - \text{finished\_at}\\
\text{time to available} &= \text{available\_at} - \text{scheduled\_at}
\end{aligned}
\]

**Schedule delay** có thể bao gồm việc scheduler phát lệnh muộn, thời gian chờ queue hoặc chờ tài nguyên. Muốn tách riêng, lưu thêm **queued_at**, **resource_allocated_at** và các mốc cần thiết. Không nên dùng chênh lệch timestamp từ hai máy có đồng hồ lệch mà không hiệu chỉnh.

### 3.1. So sánh runtime qua nhiều lần chạy

Một giá trị trung bình có thể che những lần chạy bất thường. Với lịch sử đủ lớn, nên theo dõi:

- **p50 (median):** khoảng giữa của phân phối, đại diện mức thường gặp.
- **p95/p99:** mức thời gian mà khoảng 95%/99% số quan sát không vượt qua, theo phương pháp ước lượng cụ thể.
- **max và các outlier:** nhận diện thời điểm tăng đột biến, retry hoặc backfill.
- **run duration theo stage, partition, dữ liệu đầu vào và phiên bản code:** phục vụ chẩn đoán.

Ví dụ cùng một pipeline chạy 20 phút với 200.000 hàng và 25 phút với 2.000.000 hàng: runtime tăng **25%** nhưng throughput có thể tăng mạnh. Vì vậy cần đọc duration cùng lượng dữ liệu và mức tài nguyên sử dụng, tránh đánh giá hiệu năng chỉ theo số phút.

Với job chạy một lần mỗi ngày, **p99 của vài ngày dữ liệu ít ý nghĩa thống kê**. Hãy hiển thị cỡ mẫu và dùng cửa sổ đủ dài, hoặc báo trực tiếp các lần vượt ngưỡng thay vì suy diễn phân phối từ quá ít mẫu.

### 3.2. Những trường hợp cần quy ước

| Trường hợp | Cách đo khuyến nghị |
| --- | --- |
| Task thất bại sớm | Ghi duration cùng trạng thái **failed**, không chỉ thu thập job thành công. |
| Retry một task | Ghi duration từng **attempt**; nếu cần tổng logical run, tính từ lúc logical run được khởi tạo tới kết quả cuối và chỉ rõ khoảng chờ. |
| Backfill nhiều ngày | Gắn nhãn loại run **backfill** hoặc phạm vi partition để không trộn mù quáng với lịch thường lệ. |
| Streaming query chạy liên tục | Đo thời gian **micro-batch/trigger** hoặc stage, không dùng uptime của tiến trình thay cho thời gian xử lý sự kiện. |
| Job treo không có finished_at | Phát hiện bằng heartbeat, timeout, độ tuổi run đang mở; không bỏ qua chỉ vì chưa có duration cuối. |

## 4. Thông lượng: thống nhất cái gì được đếm

Thông lượng là số đơn vị xử lý trong một khoảng thời gian:

\[
\text{throughput} = \frac{\text{số đơn vị đã đo trong khoảng}}{\text{thời lượng khoảng, tính theo giây}}
\]

Ví dụ một job đọc **540.000 hàng** trong 18 phút:

\[
\text{input throughput} = \frac{540.000}{18 \times 60} = 500\ \text{rows/s}
\]

Tùy pipeline, cần tách các thông lượng khác nhau:

| Chỉ số | Ý nghĩa | Tại sao phải tách? |
| --- | --- | --- |
| **input_rows_per_second** | Hàng nhận hoặc đọc vào trên giây. | Có thể cao dù pipeline lọc bỏ hầu hết dữ liệu. |
| **processed_rows_per_second** | Hàng đã được xử lý theo định nghĩa stage. | Cần nêu xử lý xong nghĩa là gì: parse, validate hay transform. |
| **output_rows_per_second** | Hàng ghi/commit ra đích trên giây. | Sau groupBy, số hàng đầu ra có thể nhỏ hơn rất nhiều so với đầu vào. |
| **bytes_per_second** | Dung lượng dữ liệu đọc/ghi trên giây. | Hữu ích khi kích thước mỗi hàng biến động; phải chỉ rõ MB hay MiB. |
| **events_per_second** | Sự kiện phát sinh/tiêu thụ trên giây trong streaming. | Tốc độ đến khác tốc độ consumer xử lý. |

Nếu xử lý batch với Spark, có thể ghi **rows_read**, **rows_valid**, **rows_rejected**, **rows_written** và **duration** ở từng bước; không gọi toàn bộ các số này là một kiểu throughput duy nhất. Nếu một câu SQL aggregate 540.000 đơn thành 30 dòng doanh thu, output rows/s thấp không đồng nghĩa hiệu năng kém.

### 4.1. Chọn cửa sổ thời gian và mẫu số

Hai cách đo hữu ích là:

- **Throughput theo run:** số hàng / duration của một run, dùng cho so sánh các batch.
- **Throughput theo cửa sổ:** số sự kiện qua một counter trong 1 hoặc 5 phút chia cho số giây của cửa sổ; dùng để theo dõi streaming và biến động tải.

Kết quả có thể khác vì run duration bao gồm lúc chờ I/O, ghi đầu ra hoặc checkpoint, trong khi một counter ở stage khác chỉ đo lúc thực sự tiêu thụ. Hãy công bố chính xác cách tính.

Các bộ đếm cần được thiết kế để **không đếm lại dữ liệu do retry** nếu mục tiêu là đo số bản ghi logic duy nhất. Nếu mục tiêu là đo tải thực tế, việc đọc lại do retry có thể được đếm, nhưng phải dùng tên metric rõ như **input_read_attempt_rows_total** và phân biệt với **distinct_committed_rows**.

## 5. Độ trễ: job nhanh vẫn có thể trả dữ liệu cũ

**Latency** đo khoảng thời gian giữa hai mốc đã chọn. Với streaming, một SLI phổ biến là độ trễ từ thời điểm sự kiện xảy ra đến khi kết quả tương ứng **sẵn sàng cho consumer**:

\[
\text{end-to-end latency} = \text{available\_at} - \text{event\_at}
\]

Có thể phân rã thành:

\[
\begin{aligned}
\text{ingestion latency} &= \text{ingested\_at} - \text{event\_at}\\
\text{processing-to-publish latency} &= \text{available\_at} - \text{ingested\_at}
\end{aligned}
\]

Ví dụ một sự kiện phát sinh lúc **10:00:00**, được ingest lúc **10:00:12**, sẵn sàng ở bảng silver lúc **10:00:40**:

- **Ingestion latency:** 12 giây.
- **Processing-to-publish latency:** 28 giây.
- **End-to-end latency:** 40 giây.

Các phép tính chỉ hợp lệ khi timestamp đại diện đúng sự kiện, thống nhất timezone và đồng hồ của các hệ thống đủ tin cậy. Nếu event_at nằm **trong tương lai** so với available_at do clock skew hoặc dữ liệu nguồn sai, không được đưa giá trị âm vào biểu đồ như một phép đo hợp lệ; cần phân loại lỗi timestamp.

### 5.1. Phân biệt latency, freshness và lag

| Chỉ số | Cách hiểu | Ví dụ |
| --- | --- | --- |
| **Latency** | Thời gian để một sự kiện/batch cụ thể đi từ mốc A đến B. | Sự kiện được nhìn thấy sau 40 giây. |
| **Freshness** | Dữ liệu đang phục vụ có mới như kỳ vọng không, so với thời điểm quan sát và chính sách xuất bản. | Dashboard cần partition D trước 07:00 ngày D+1. |
| **Offset/consumer lag** | Số bản ghi hoặc offset consumer còn chưa đọc so với nguồn. | Kafka có 15.000 event đang chờ, tùy cách tính offset. |
| **Processing lag** | Khoảng cách theo thời gian hoặc dữ liệu giữa tiến độ đầu vào và đầu ra xử lý. | Event-time watermark cách thời gian nguồn mới nhất 2 phút. |

**Freshness không đơn giản luôn bằng NOW() − MAX(event_at)**: một nguồn hợp lệ có thể không có sự kiện mới trong vài giờ. Với batch, freshness nên dựa trên **mốc dữ liệu phải có theo lịch, kỳ dữ liệu và tình trạng quality gate**, thay vì báo lỗi khi hệ thống không phát sinh giao dịch.

**Watermark** trong streaming dùng để quản lý tiến độ event-time và xử lý dữ liệu đến muộn theo semantics của engine; nó không mặc định bằng latency thực tế của mọi sự kiện. Các thuật ngữ **input rate**, **processed rate**, **event-time lag**, **trigger duration** và **state size** cần được theo dõi riêng.

### 5.2. Ví dụ backlog trong streaming

Trong một cửa sổ **5 phút = 300 giây**, topic nhận **90.000 event mới** trong khi consumer đã đọc và xác nhận tiến độ của **75.000 event**. Giả sử **chỉ có một consumer group được xét**, không có việc thay đổi partition hoặc xóa dữ liệu ảnh hưởng phép đếm:

\[
\begin{aligned}
\text{ingress rate} &= 90.000 / 300 = 300\ \text{events/s}\\
\text{consumption rate} &= 75.000 / 300 = 250\ \text{events/s}\\
\Delta\text{backlog} &= 90.000 - 75.000 = 15.000\ \text{events}
\end{aligned}
\]

Backlog đang **tăng 15.000 event mỗi 5 phút** trong ví dụ. Điều này chỉ ra tốc độ tiêu thụ thấp hơn tốc độ đến, nhưng chưa xác định **nguyên nhân**: consumer thiếu tài nguyên, nguồn tăng tải, checkpoint chậm, sink bị nghẽn hoặc dữ liệu cần xử lý phức tạp hơn. Cũng không thể đổi trực tiếp 15.000 event thành một thời gian latency cố định nếu tốc độ đến/tiêu thụ biến động.

Đối với Spark Structured Streaming, cần quan sát thêm **thời lượng trigger/micro-batch**, input/processed rates, state store, số rows per micro-batch, checkpoint progress và commit sink. Nếu một micro-batch kéo dài hơn chu kỳ trigger, các trigger mới có thể phải đợi và độ trễ có nguy cơ tích lũy.

## 6. Tỷ lệ lỗi: định nghĩa rõ đơn vị và retry

Cùng một pipeline có thể có **lỗi thực thi**, **lỗi bản ghi**, **lỗi chất lượng** hoặc **lỗi công bố dữ liệu**. Không nên gộp vào một phần trăm duy nhất.

### 6.1. Tỷ lệ lỗi theo lần thử và logical run

\[
\text{attempt failure rate} =
\frac{\text{số attempt kết thúc FAILED}}{\text{tổng attempt đã kết thúc}} \times 100\%
\]

\[
\text{logical run failure rate} =
\frac{\text{số logical run có trạng thái cuối FAILED}}{\text{tổng logical run đã kết thúc}} \times 100\%
\]

Giả sử lịch có **7 logical run**, một run thất bại ở attempt đầu nhưng retry thành công:

- Tổng **attempt**: 8, trong đó 1 attempt FAILED → **12,5%** lỗi theo attempt.
- Tổng **logical run**: 7, tất cả hoàn tất SUCCESS → **0%** lỗi theo logical run.

Nếu chỉ nhìn 0% logical run failure, đội vận hành có thể bỏ sót hiện tượng flaky hoặc hao tốn tài nguyên do retry. Nếu chỉ nhìn 12,5% attempt failure, lại có thể đánh giá sai mức độ gián đoạn dữ liệu cuối cùng. Cần hiển thị cả hai cùng lịch sử retry.

Mẫu số phải loại hoặc phân loại rõ run còn **RUNNING/PENDING**, **CANCELLED**, **SKIPPED** và **MANUALLY STOPPED**; không mặc định mọi trạng thái chưa SUCCESS đều là FAILED. Với tỷ lệ lỗi của streaming, định nghĩa theo event, micro-batch hoặc lần ghi sink tùy mục tiêu.

### 6.2. Tỷ lệ bản ghi bị từ chối

\[
\text{rejection rate} =
\frac{\text{rejected input rows}}{\text{total input rows evaluated}} \times 100\%
\]

Ví dụ trong batch có **540.000 hàng đầu vào**, **5.400 hàng bị từ chối theo quy tắc kiểm tra**, tỷ lệ là:

\[
5.400 / 540.000 \times 100\% = 1\%
\]

**Rejected** không đồng nghĩa với **filtered by business rule**. Một pipeline lọc đơn CANCELLED khỏi doanh thu không nên tự động coi số đơn CANCELLED là lỗi. Nên có bộ đếm riêng cho bản ghi **không hợp lệ**, **quarantined**, **duplicate**, **filtered intentionally** và **successfully committed** nếu nghiệp vụ cần.

### 6.3. Tỷ lệ lỗi kỹ thuật chưa nói hết chất lượng

| Hiện tượng | Đếm vào đâu? | Bằng chứng cần đối chiếu |
| --- | --- | --- |
| Spark task gặp exception và job FAILED | Run/attempt failure | Log exception, stack trace, stage/task, retry. |
| Bản ghi thiếu trường bắt buộc được đưa vào quarantine | Rejection/validation error | Rule ID, số lượng, phiên bản schema, batch/partition. |
| dbt test uniqueness fail | Data quality violation | Model, test, quan hệ dữ liệu, số hàng vi phạm. |
| Pipeline chạy SUCCESS nhưng mart giao sau deadline | Delivery SLO violation | scheduled_at, available_at, deadline. |
| Bỏ chủ đích đơn CANCELLED khi tính doanh thu | Filter count, không mặc định là error | Quy tắc nghiệp vụ và số hàng lọc. |
| Dữ liệu đầu ra có tổng tiền sai nhưng SQL chạy không lỗi | Semantic/data correctness incident | Đối soát nghiệp vụ, fixture, lineage, snapshot. |

Khi không có attempt hoặc bản ghi nào trong cửa sổ đo, **tỷ lệ lỗi là không xác định (N/A)** chứ không nên tự gán 0%. Một topic không có sự kiện vẫn có thể là trạng thái bình thường; một batch phải chạy mà không hề khởi động lại là sự cố về lịch, không phải “0% errors”.

## 7. Đặt tên và gắn metadata cho metrics có thể truy vết

Một chiến lược instrumentation tốt nên gắn chung các nhãn ổn định:

| Thuộc tính | Ví dụ | Vai trò |
| --- | --- | --- |
| **pipeline_id** | **orders_daily** | Nhóm tất cả lần chạy của cùng pipeline. |
| **stage** | **ingest**, **normalize**, **publish** | Khoanh vùng bước có vấn đề. |
| **environment** | **prod**, **staging**, **ci** | Không trộn chỉ số thử nghiệm vào dashboard production. |
| **status** | **success**, **failed** | Tách kết quả lần chạy/attempt. |
| **run_id** | **orders-2026-12-15-r1** | Liên kết logs, traces, kết quả xuất bản và lineage. |
| **dataset/partition** | **mart.daily_revenue**, **2026-12-15** | Gắn với dữ liệu bị ảnh hưởng. |
| **code_version** | Commit Git hoặc version artifact | Xác định thay đổi nào có thể gây hồi quy. |

**Không đưa tất cả thuộc tính vào nhãn của metric**. Các giá trị có cardinality rất cao như **run_id**, **event_id**, **customer_id**, **trace_id** hoặc partition động sẽ làm số chuỗi thời gian tăng mạnh. Với hệ đo như Prometheus, chỉ dùng nhãn ít biến thể như **pipeline/stage/environment/status**; đặt run ID, partition, commit SHA trong **structured logs, traces hoặc run metadata**, rồi liên kết bằng truy vấn/drill-down.

Các loại phép đo phù hợp:

- **Counter:** tổng số bản ghi đọc, bản ghi bị từ chối, attempt hoàn tất theo trạng thái; chỉ tăng trong vòng đời tiến trình và được hệ giám sát xử lý reset.
- **Histogram:** phân phối duration hoặc latency để tính tỷ lệ vượt ngưỡng và ước lượng p95.
- **Gauge:** độ dài backlog hiện tại, thời gian kể từ lần publication thành công, số run đang chạy hoặc tuổi event cũ nhất đang chờ.
- **Event/run record:** bản ghi có ID duy nhất cho lần chạy và publication; cần để đếm chính xác logical run và chống đếm trùng khi retry/collector gửi lại.

### 7.1. Ví dụ instrument job Python

Ví dụ minh họa với thư viện **prometheus_client**, phù hợp khi exporter có vòng đời đủ dài để hệ giám sát thu thập. Hàm **execute_work** là hàm của ứng dụng, trả về số lượng đầu vào đã xử lý thành công.

~~~python
import time
from prometheus_client import Counter, Histogram

RUNS = Counter(
    "de_pipeline_attempts_completed_total",
    "Number of completed pipeline attempts",
    ["pipeline", "stage", "environment", "status"],
)
ROWS = Counter(
    "de_pipeline_successful_input_rows_total",
    "Input rows processed by successful attempts",
    ["pipeline", "stage", "environment"],
)
DURATION = Histogram(
    "de_pipeline_attempt_duration_seconds",
    "Wall-clock execution duration of each attempt",
    ["pipeline", "stage", "environment"],
    buckets=(1, 5, 10, 30, 60, 120, 300, 600, 1800, 3600),
)

def run_instrumented(execute_work):
    labels = dict(
        pipeline="orders_daily",
        stage="normalize",
        environment="prod",
    )
    started = time.perf_counter()
    status = "failed"
    try:
        input_rows = execute_work()
        # Ví dụ chỉ ghi số rows của attempt thành công.
        ROWS.labels(**labels).inc(input_rows)
        status = "success"
        return input_rows
    finally:
        DURATION.labels(**labels).observe(time.perf_counter() - started)
        RUNS.labels(**labels, status=status).inc()
~~~

Trong ví dụ, **finally** ghi nhận duration và trạng thái kể cả khi hàm xử lý phát sinh exception; exception được truyền tiếp để orchestrator nhận biết lỗi. Bộ đếm **successful_input_rows** cố ý **không tính hàng đã đọc dở khi attempt thất bại**. Nếu cần đo tải thực tế hoặc số rows đã được đọc trước lỗi, phải instrument ngay trong vòng xử lý và dùng tên metric/phép cộng phù hợp.

**Điều kiện vận hành:** code trên mới định nghĩa và cập nhật metrics, chưa cấu hình exporter, collector, endpoint scrape hoặc push. Với batch job ngắn có thể kết thúc trước khi Prometheus kịp scrape, nên cần cơ chế phù hợp như **gửi sự kiện hoàn thành về dịch vụ thu thập**, OpenTelemetry Collector hoặc một cách xuất batch metrics đã được thiết kế riêng. Không mặc định chạy thư viện metrics là dữ liệu tự xuất hiện trên dashboard.

### 7.2. Ví dụ truy vấn chuỗi thời gian

Giả sử các counter/histogram ở trên đã được thu thập thành công trong Prometheus. Các biểu thức sau là **ví dụ truy vấn**, cần điều chỉnh theo label và cấu hình thực tế:

~~~promql
# Throughput hàng từ các attempt thành công trong 5 phút gần đây.
sum(rate(de_pipeline_successful_input_rows_total{
  pipeline="orders_daily", environment="prod"
}[5m]))

# Tỷ lệ attempt FAILED trong 7 ngày; khi không có mẫu, hiển thị N/A.
sum(increase(de_pipeline_attempts_completed_total{
  pipeline="orders_daily", environment="prod", status="failed"
}[7d]))
/
sum(increase(de_pipeline_attempts_completed_total{
  pipeline="orders_daily", environment="prod"
}[7d]))

# Ước lượng p95 duration của attempt trên stage normalize,
# dùng cửa sổ 30 ngày nếu lượng mẫu đủ cho ước lượng.
histogram_quantile(
  0.95,
  sum by (le) (
    rate(de_pipeline_attempt_duration_seconds_bucket{
      pipeline="orders_daily",
      stage="normalize",
      environment="prod"
    }[30d])
  )
)
~~~

**Cảnh báo:** truy vấn throughput dựa trên bộ đếm attempt thành công nên không phản ánh toàn bộ số hàng đọc lại trong attempt thất bại. Tỷ lệ lỗi trong biểu thức là **attempt failure rate**, không phải logical run failure rate. Nếu ít mẫu, histogram p95 chỉ là ước lượng độ phân giải theo bucket và có thể không ổn định. Các counter của tiến trình ngắn hoặc reset giữa lần scrape cần cách thu thập thích hợp để không mất sự kiện.

## 8. Thiết kế dashboard có khả năng dẫn tới hành động

Một dashboard tốt trả lời được ba câu hỏi: **có đáp ứng cam kết? đang giảm hiệu năng ở chặng nào? dữ liệu nào/consumer nào bị ảnh hưởng?**

### 8.1. Các ô thông tin nên có

| Khu vực | Chỉ số hiển thị | Cách đọc |
| --- | --- | --- |
| **Tổng quan pipeline** | Lần công bố thành công gần nhất, trạng thái logical run, deadline tiếp theo, owner | Biết dữ liệu hiện có phục vụ được yêu cầu hay không. |
| **Runtime** | Duration p50/p95, run kéo dài, thời gian queue, thời gian publish, lịch sử theo stage | Biết pipeline chậm ở scheduler, compute hay sink. |
| **Throughput** | Rows/events vào, xử lý và ghi mỗi giây; bytes/s; tổng rows theo run | Biết hiệu năng giảm hay nguồn thay đổi khối lượng. |
| **Latency/freshness** | p50/p95 end-to-end latency, event-time lag, tuổi publication, tỷ lệ hoàn tất đúng hạn | Biết dữ liệu đến consumer trễ bao nhiêu. |
| **Errors** | Attempt failure, logical run failure, rejection rate, quality check failures | Phân biệt lỗi kỹ thuật, lỗi dữ liệu và retry. |
| **Streaming** | Consumer lag, backlog theo partition, checkpoint/state, trigger duration | Phát hiện dồn hàng dù job vẫn RUNNING. |
| **Drill-down** | Link tới run log, trace, code version, dataset/partition, lineage | Chuyển từ triệu chứng sang bằng chứng và phạm vi tác động. |

Nên có bộ lọc **môi trường, pipeline, stage, thời gian và loại run**; hiển thị timezone một cách nhất quán, có nhãn đơn vị. Với metric có giá trị 0, N/A hoặc thiếu dữ liệu, dashboard cần phân biệt rõ: **không có lỗi**, **không có lần chạy** và **không thu được telemetry** là ba tình huống khác nhau.

Ví dụ số liệu tuần có thể hiển thị:

- Runtime p95 của **normalize_orders** tăng từ 4 phút lên 12 phút sau một thay đổi code.
- Input rate giữ ổn định, nhưng output rate giảm và rejection rate tăng.
- Dashboard doanh thu chậm 20 phút và lineage cho biết phụ thuộc chính vào bảng **stg.orders**.

Các tín hiệu này hướng điều tra tới **bước normalize, quy tắc validate và thay đổi code** thay vì tự kết luận rằng thiếu tài nguyên Spark. Kết luận nguyên nhân gốc vẫn cần kiểm tra logs, input schema, query plan và trạng thái nguồn.

## 9. Từ metrics tới SLI, SLO và cảnh báo

**SLI (Service Level Indicator)** là phép đo cụ thể về mức phục vụ; **SLO (Service Level Objective)** là mục tiêu định lượng áp vào SLI; **alert** là quy tắc phát tín hiệu khi cần can thiệp. Một **SLA** nếu có là cam kết dịch vụ theo thỏa thuận, không phải mọi ngưỡng nội bộ đều là SLA.

### 9.1. SLO minh họa cho batch

Giả sử **orders_daily** phải xuất bản partition ngày kinh doanh D trước **07:00 ngày D+1**, múi giờ **Asia/Ho_Chi_Minh**, và các kiểm tra chất lượng bắt buộc phải PASS. Khi đó:

\[
\text{on-time publication rate} =
\frac{\text{số partition đúng hạn và quality PASS}}
{\text{tổng partition đến hạn trong kỳ}} \times 100\%
\]

Một mục tiêu **minh họa** là đạt **≥ 99%** trong 90 ngày kinh doanh, tùy quy trình thực tế. Phải định nghĩa rõ:

- **Ngày D và deadline:** ngày kinh doanh, ngày lễ/cuối tuần và múi giờ.
- **Success:** publication có thể đọc, data quality đạt, không chỉ DAG xanh.
- **Denominator:** tổng partition đến hạn; phân biệt partition được miễn có phê duyệt và partition bị thiếu.
- **Late correction/backfill:** cách ghi nhận lần công bố đầu và các lần sửa dữ liệu sau đó.
- **Nguồn bằng chứng:** run metadata, table snapshot/version, quality results và thời điểm consumer có thể truy vấn.

Với batch chạy mỗi ngày, **cảnh báo theo deadline** thường hữu ích hơn một alert về error rate tính trên 5 phút. Ví dụ khi qua 07:00 mà partition D chưa có publication hợp lệ, hệ thống phải cảnh báo ngay, kể cả không có job nào chạy để phát sinh error counter.

### 9.2. SLO minh họa cho streaming

Ví dụ một sản phẩm dữ liệu streaming đặt mục tiêu: **ít nhất 99% sự kiện hợp lệ được công bố trong vòng 120 giây từ event_at**, đo trên cửa sổ 24 giờ với clock nguồn đáng tin cậy. Đây chỉ là mục tiêu giả định; cần có đủ mẫu và quy tắc xử lý dữ liệu muộn, sự kiện lỗi, sự kiện không bao giờ được công bố.

**Không chỉ tính latency từ các sự kiện đã thành công**: nếu sự kiện bị mắc kẹt mãi trong backlog, chúng có thể không xuất hiện trong mẫu latency và làm kết quả đẹp giả. Nên kết hợp với **backlog age**, **undelivered event count** hoặc mẫu số lấy từ những sự kiện đủ điều kiện đến hạn.

### 9.3. Chọn alert có thể hành động

| Điều kiện | Mẫu cảnh báo | Việc đầu tiên cần làm |
| --- | --- | --- |
| Batch thiếu kết quả sau deadline | Partition D chưa available và quality PASS lúc 07:00 D+1. | Tìm run tương ứng, kiểm tra scheduler và stage lỗi. |
| Run bị treo | Thời gian hiện tại trừ started_at vượt ngưỡng, heartbeat mất. | Kiểm tra task/cluster, trạng thái nguồn và timeout. |
| Throughput streaming thấp hơn tốc độ đến kéo dài | Consumer rate thấp hơn producer rate và backlog tăng qua nhiều cửa sổ. | Xác minh nghẽn ở consumer, sink hay compute. |
| End-to-end latency tăng | p95 vượt ngưỡng và/hoặc sự kiện quá tuổi vẫn chờ xử lý. | Kiểm tra queue lag, micro-batch, sink commit. |
| Rejection rate tăng | Tỷ lệ bản ghi không hợp lệ vượt ngưỡng có đủ mẫu. | Kiểm tra schema nguồn, logic validate, batch lỗi. |
| Telemetry biến mất | Job vẫn dự kiến chạy nhưng không có metric/log/heartbeat. | Kiểm tra collector, agent và khả năng job không khởi động. |

Hạn chế nhiễu bằng **khoảng đánh giá phù hợp, yêu cầu đủ mẫu, phân cấp severity, nhóm alert theo nguyên nhân, inhibition/deduplication và quy tắc phục hồi**. Mỗi alert cần một **runbook** nêu owner, đường dẫn dashboard/logs, phương án giảm tác động, cách xác nhận phục hồi và thông tin liên hệ.

Đối với pipeline quan trọng, có thể dùng cảnh báo nhiều cửa sổ hoặc burn-rate nếu SLO có error budget phù hợp; không áp dụng máy móc alert 5 phút cho một job chỉ chạy mỗi ngày.

## 10. Quy trình điều tra khi pipeline chậm hoặc lỗi

Giả sử báo cáo doanh thu chưa xuất hiện lúc 07:00 dù DAG của ngày trước đó từng thành công. Một quy trình điều tra dựa trên quan sát:

1. **Xác định tác động:** partition/ngày kinh doanh nào thiếu; dashboard/API nào đang đọc bản cũ; deadline, mức độ ưu tiên và chủ sở hữu.
2. **Tìm logical run và publication:** lịch dự kiến, started/finished, trạng thái cuối, attempt/retry, version mã, snapshot dữ liệu và quality gate.
3. **Phân rã thời gian:** chậm trước khi chạy, trong Spark/dbt, ở bước kiểm tra hay ở commit/publish? So với baseline của cùng kiểu run và khối lượng.
4. **Đối chiếu thông lượng/đầu vào:** nguồn có phát dữ liệu đủ không; rows đọc/ghi thay đổi thế nào; backlog có tăng; có bản ghi bị quarantine?
5. **Đọc logs/traces và lineage:** lỗi ở task nào, có schema change, secret hết hạn, queue/sink nghẽn, commit conflict hay consumer phụ thuộc đang bị ảnh hưởng?
6. **Giảm tác động:** tạm đánh dấu dữ liệu cũ, chặn publication sai, mở rộng tài nguyên hoặc retry/backfill có kiểm soát theo runbook; thông báo consumer nếu ảnh hưởng cam kết.
7. **Xác minh phục hồi:** dữ liệu mới thực sự có thể truy vấn, kiểm tra chất lượng PASS, backlog giảm, latency và throughput trở về mức chấp nhận.
8. **Hậu kiểm:** ghi root cause, mốc thời gian, phạm vi ảnh hưởng, gaps trong instrumentation/alert và bổ sung regression test.

**Ví dụ phân loại nhanh:**

| Triệu chứng | Giả thuyết nên kiểm tra | Tránh kết luận quá sớm |
| --- | --- | --- |
| Runtime tăng, input rows cũng tăng, throughput không giảm | Tải nguồn lớn hơn bình thường. | Không mặc định code hồi quy. |
| Runtime tăng, input không đổi, CPU thấp, I/O wait cao | Nghẽn sink, storage, network hoặc khóa truy cập. | Không mặc định tăng executor sẽ giải quyết. |
| Runtime bình thường nhưng publication trễ | Queue trước job, kiểm tra quality, commit hoặc lịch dashboard. | Không chỉ xem task duration. |
| Streaming job RUNNING, backlog tăng đều | Rate tiêu thụ thấp hơn rate đến hoặc commit/checkpoint chậm. | Không coi RUNNING là khỏe mạnh. |
| Run SUCCESS, rejection rate tăng, dashboard sai | Schema/semantics nguồn đổi hoặc chất lượng xuống. | Không dùng trạng thái xanh làm bằng chứng dữ liệu đúng. |
| Không có metric mới nhưng job vẫn chạy trong logs | Telemetry collector/exporter có sự cố. | Không khẳng định throughput bằng 0. |

## 11. Chất lượng dữ liệu đo được và chất lượng phép đo

Quan sát tốt đòi hỏi **định nghĩa chính xác**, dữ liệu telemetry đáng tin cậy và khả năng kiểm tra sự thiếu vắng. Một số phép kiểm tra chính:

| Kiểm tra | Mục tiêu |
| --- | --- |
| Đồng bộ thời gian | Dùng UTC trong timestamp lưu trữ, hiển thị timezone rõ; đo duration bằng monotonic khi thích hợp. |
| Bản ghi hoàn tất | Mỗi attempt và logical run có trạng thái cuối, started/ended, version, số hàng và run ID. |
| Chống đếm trùng | Collector xử lý việc gửi lại sự kiện/kết quả; run metadata có ID duy nhất cho phép suy ra số logical run đúng. |
| Metric units | Tên metric và dashboard xác định giây, số hàng, byte; không trộn MB với MiB hoặc ms với s. |
| Counter reset | Collector và truy vấn rate/increase xử lý restart; không lấy raw delta âm làm thông lượng. |
| Cardinality | Nhãn có tập giá trị hạn chế; run_id và record ID nằm ở log/trace thay vì nhãn metric. |
| Số mẫu | Khi cửa sổ không có attempt hoặc event, trả N/A và bổ sung cảnh báo thiếu dữ liệu theo lịch. |
| Mức độ đầy đủ | Bao gồm cả thất bại, retry, cancellation và publish không hoàn tất theo quy ước đã nêu. |
| Bảo mật telemetry | Không log token, credential hoặc payload cá nhân; kiểm soát quyền truy cập logs/trace. |

Một bài học quan trọng là **pipeline observability không chỉ đo dữ liệu, mà còn phải quan sát chính hệ thống đo**. Nếu collector ngừng hoạt động, dashboard có thể đứng yên trong khi workload vẫn hoạt động; cần heartbeat hoặc mốc thời gian cập nhật telemetry để phân biệt mất phép đo với hệ thống thật sự dừng.

## 12. Bài thực hành: tính và diễn giải chỉ số batch/streaming

### Bối cảnh

Nhóm Data Engineering vận hành pipeline **orders_daily** theo lịch hằng ngày và một consumer streaming đọc topic sự kiện đơn hàng. Các dữ kiện là **giả định độc lập**, mọi thời điểm của phần batch theo **Asia/Ho_Chi_Minh**.

**Phần A — Batch:** với partition ngày kinh doanh **15/12/2026**, job được lên lịch lúc **06:00 ngày 16/12/2026**, bắt đầu lúc **06:08**, xử lý xong lúc **06:28** và công bố dữ liệu có thể truy vấn lúc **06:32**. Job đọc **720.000 hàng**, trong đó **7.200 hàng bị từ chối do vi phạm quy tắc đầu vào**, các hàng còn lại được xử lý thành công. Hợp đồng yêu cầu publication trước hoặc đúng **06:30 ngày 16/12** và quality checks bắt buộc đã PASS. Không có retry trong lần chạy này.

**Phần B — Streaming:** trong **5 phút**, topic nhận **120.000 event**, consumer xử lý và xác nhận tiến độ **90.000 event**. Giả sử không có replay, xóa topic, thay đổi partition hoặc consumer khác làm thay đổi phép đếm.

**Phần C — Retry:** trong một kỳ có **18 logical run** đã kết thúc. Tổng cộng có **20 attempt** đã kết thúc, gồm **2 attempt FAILED** rồi được retry thành công; tất cả **18 logical run** kết thúc ở trạng thái SUCCESS.

### Yêu cầu

1. Tính **runtime**, **schedule delay**, **publish delay**, **time to available** của phần A; đơn vị phút.
2. Tính **input throughput (rows/s)** và **rejection rate (%)** của phần A. Có thể kết luận job đạt cam kết về thời điểm công bố không?
3. Tính **ingress rate**, **consumption rate** và thay đổi backlog của phần B. Có thể suy ngay end-to-end latency từ ba số này không?
4. Tính **attempt failure rate** và **logical run failure rate** của phần C. Giải thích vì sao hai tỷ lệ khác nhau.
5. Đề xuất dashboard gồm ít nhất sáu phép đo và hai alert có thể hành động để phát hiện các rủi ro trong ba phần.
6. Nếu sau khi chạy xong không còn metric mới nhưng log cho thấy Spark tiếp tục xử lý dữ liệu, nêu một giả thuyết và bước kiểm tra để phân biệt lỗi telemetry với lỗi pipeline.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Câu 1.** Runtime = 06:28 − 06:08 = **20 phút**. Schedule delay = 06:08 − 06:00 = **8 phút**. Publish delay = 06:32 − 06:28 = **4 phút**. Time to available = 06:32 − 06:00 = **32 phút**.

**Câu 2.** Thông lượng đầu vào = 720.000 / (20 × 60) = **600 rows/s**. Tỷ lệ bản ghi bị từ chối = 7.200 / 720.000 × 100% = **1%**. Publication lúc 06:32, trễ **2 phút** so với hạn 06:30, nên **vi phạm cam kết thời điểm** dù job và quality checks đã PASS. Việc 1% rejection có chấp nhận được hay không phải so với quy tắc chất lượng cụ thể; đề bài chưa cho ngưỡng.

**Câu 3.** Ingress = 120.000 / 300 = **400 events/s**. Consumption = 90.000 / 300 = **300 events/s**. Backlog tăng **30.000 events** trong cửa sổ 5 phút. Không thể tính chính xác latency end-to-end nếu thiếu timestamp theo từng event, điều kiện xử lý/sink và thông tin tiến độ; backlog chỉ là tín hiệu áp lực hàng đợi.

**Câu 4.** Attempt failure rate = 2 / 20 × 100% = **10%**. Logical run failure rate = 0 / 18 × 100% = **0%**. Retry giúp logical run thành công cuối cùng nhưng vẫn tạo thất bại ở cấp attempt, chi phí và khả năng trễ.

**Câu 5.** Ví dụ dashboard: runtime và schedule delay; input/output rates; backlog; p95 end-to-end latency; quality rejection rate; attempt/logical run failure; last successful publication và status quality. Alert 1: quá 06:30 mà partition chưa có publication đạt chất lượng. Alert 2: tốc độ consumption thấp hơn ingress và backlog tăng qua nhiều cửa sổ hoặc độ trễ của sự kiện vượt SLO. Gắn runbook và owner rõ.

**Câu 6.** Có thể exporter/collector ngừng gửi dữ liệu hoặc hệ thống giám sát mất kết nối. Kiểm tra heartbeat/scrape health, logs của collector, endpoint metrics và dấu thời gian mẫu cuối; đối chiếu tiến độ Spark, run log và kết quả sink trước khi kết luận pipeline không xử lý.

</details>

## 13. Checklist triển khai quan sát pipeline trong DataOps

- [ ] Mỗi stage có **pipeline ID, owner, môi trường và định nghĩa đơn vị đo** nhất quán.
- [ ] Runtime ghi cả attempt thất bại, queue/schedule delay và publish delay khi cần.
- [ ] Throughput tách input/processed/output; quy định cách đếm retry và dữ liệu bị lọc.
- [ ] Latency xác định đúng mốc nguồn/đích và thời gian UTC; freshness theo kỳ dữ liệu và cam kết.
- [ ] Streaming theo dõi ingress/consumption rate, backlog, event-time progress và checkpoint.
- [ ] Error rate phân biệt attempt, logical run, rejected records và quality violations.
- [ ] Dashboard có baseline, p95 khi đủ mẫu, sample count, trạng thái N/A và đường drill-down.
- [ ] Mọi alert có owner, severity, thời gian đánh giá, runbook và điều kiện xác minh phục hồi.
- [ ] Log/trace/run metadata liên kết được với dataset, partition, code version và lineage.
- [ ] Telemetry không làm lộ dữ liệu nhạy cảm; label cardinality và tài nguyên lưu trữ được kiểm soát.
- [ ] Đã thử các tình huống **job treo, retry, backlog tăng, nguồn ngừng phát, quality fail và mất collector**.
- [ ] Các sự cố đã xử lý được dùng để bổ sung kiểm thử, ngưỡng cảnh báo và tài liệu vận hành.

Một pipeline đáng quan sát cho phép trả lời đồng thời: **job chạy bao lâu, xử lý được bao nhiêu, dữ liệu đến nơi chậm ra sao, thất bại ở cấp độ nào và ai đang chịu ảnh hưởng**. Khi những câu trả lời này được gắn với run ID, metadata, chất lượng, lineage và lịch công bố, kỹ sư Data Engineering có thể phát hiện sớm hiện tượng xuống cấp, khoanh vùng nguyên nhân và phục hồi dịch vụ có bằng chứng.
