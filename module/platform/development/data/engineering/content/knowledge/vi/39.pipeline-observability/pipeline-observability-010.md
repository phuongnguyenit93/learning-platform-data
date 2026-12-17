# Đánh giá mức bao phủ quan sát và các khoảng trống phát hiện lỗi

## Mục tiêu học tập

Một pipeline có dashboard CPU, log Spark và cảnh báo job thất bại vẫn có thể xuất dữ liệu sai trong nhiều ngày. Job có thể kết thúc thành công nhưng bỏ sót một partition, nhân đôi giao dịch, ghi sai đơn vị tiền, hoặc làm chậm báo cáo ở consumer cuối. Vì vậy, **mức bao phủ quan sát (observability coverage)** phải được đánh giá theo các **kiểu lỗi cần phát hiện và khả năng hành động khi chúng xảy ra**, chứ không chỉ theo số lượng metric, dashboard hay alert.

Bài này thuộc chương **Quan sát pipeline** của module **DATA_ENGINEERING**. Trong bối cảnh thiết kế kho dữ liệu/lakehouse, xử lý batch và thời gian thực, điều phối tác vụ, kiểm tra chất lượng, theo dõi lineage và vận hành bằng dbt, Spark cùng các công cụ DataOps, người học sẽ xây một phương pháp có chứng cứ để tìm ra chỗ hệ thống đang “mù” trước lỗi dữ liệu.

Sau bài học, người học có thể:

1. Phân biệt có telemetry, có luật phát hiện, có alert và **đã thử phát hiện thành công**.
2. Lập bản đồ tài sản dữ liệu, job, phụ thuộc, consumer và kịch bản lỗi cần được quan sát.
3. Xây **ma trận lỗi × tín hiệu × người xử lý**; chỉ rõ khoảng trống theo lớp ingestion, transformation, orchestration, serving và business metric.
4. Tính coverage theo số kịch bản và theo mức độ ảnh hưởng, đồng thời nêu được giới hạn của các chỉ số này.
5. Kết hợp metrics, logs, traces, job/run events, lineage, data quality và kiểm tra từ đầu đến cuối để chẩn đoán lỗi.
6. Thiết kế thử nghiệm phát hiện lỗi có kiểm soát, đo độ trễ cảnh báo, giảm false positive/false negative và tạo backlog cải thiện DataOps.

## 1. Quan sát được gì, phát hiện được gì?

**Monitoring** thường kiểm tra các điều kiện đã biết: job có thất bại không, dữ liệu có đến muộn không, tỷ lệ null có vượt ngưỡng không. **Observability** rộng hơn: hệ thống lưu tín hiệu và ngữ cảnh đủ để người vận hành lý giải tình trạng bên trong, cả với những sự cố chưa có alert dựng sẵn. Đối với dữ liệu, quan sát phải nối được **hạ tầng → job → dataset → chất lượng → consumer → tác động nghiệp vụ**.

Một tín hiệu tốt chưa chắc là một cơ chế phát hiện tốt. Ví dụ:

- Spark ghi `numInputRows=0` cho một micro-batch. Đây là telemetry, nhưng có thể hoàn toàn bình thường khi không có sự kiện đầu vào.
- Một bảng gold có 100.000 dòng. Đây là thống kê; nếu không có baseline, partition, kỳ vọng và thời gian tham chiếu, con số đó không chỉ ra bảng đã thiếu dữ liệu.
- Một dashboard cho thấy doanh thu tăng 100 lần. Người xem có thể nhận ra sự cố, nhưng nếu không có owner, ngưỡng cảnh báo và đường điều tra, lỗi vẫn có thể kéo dài.

Để đánh giá nhất quán, phân biệt năm mức:

| Mức | Điều đã có | Ví dụ | Khoảng trống còn lại |
| --- | --- | --- | --- |
| **0. Unknown** | Chưa xác định tài sản hoặc kịch bản lỗi | Consumer đọc file ngoài catalog | Không biết cần theo dõi gì |
| **1. Instrumented** | Thu được telemetry | Có lag, row count, run status | Chưa có điều kiện nhận biết lỗi |
| **2. Detectable** | Có phép kiểm tra/điều kiện và nguồn dữ liệu đủ tin cậy | Kiểm tra partition thiếu trước 06:30 | Chưa chắc kiểm tra thực sự bắt đúng lỗi |
| **3. Verified detection** | Đã thử tình huống lỗi và thấy detector kích hoạt đúng thời hạn | Cố ý bỏ một partition trong sandbox, alert phát ra | Chưa chắc đến đúng người hoặc có hướng xử lý |
| **4. Actionable** | Alert có owner, ngữ cảnh, severity, runbook và cách xác minh khôi phục | On-call nhận alert có dataset, partition, run ID | Cần tiếp tục đo hiệu quả trong sự cố thực tế |

Mức cao phụ thuộc các mức thấp hơn. Không được gắn nhãn “đã bao phủ” chỉ vì metric có mặt trong hệ thống giám sát. **Coverage là lời khẳng định cần có phạm vi và bằng chứng kiểm thử.**

## 2. Chọn phạm vi đánh giá: theo đường dữ liệu và consumer

Giả sử hệ thống thương mại điện tử xử lý đơn hàng:

```mermaid
flowchart LR
    S["Nguồn đơn hàng / CDC"] --> K["Topic sự kiện"]
    K --> SP["Spark Streaming"]
    SP --> SL["silver.orders"]
    SL --> DB["dbt: fct_revenue"]
    DB --> G["gold.daily_revenue"]
    G --> BI["Dashboard doanh thu"]
    OR["Orchestrator"] -. lên lịch .-> DB
    OR -. điều phối .-> SP
```

Mỗi ranh giới có thể thất bại theo một cách khác:

- **Nguồn/CDC:** producer ngừng phát sự kiện; schema thay đổi không tương thích; bản cập nhật/xóa bị bỏ.
- **Topic/ingestion:** consumer chậm, thiếu partition, đọc lặp offset, DLQ tăng.
- **Spark:** stream vẫn đang RUNNING nhưng backlog tăng, state phình to, một sink commit lỗi hoặc bản ghi bị loại khỏi xử lý.
- **dbt:** lệnh `dbt build` thành công nhưng join nhân số dòng, filter nhầm trạng thái, giá trị tiền sai đơn vị.
- **Gold:** partition thiếu, dữ liệu cũ, kiểm tra uniqueness/quality không đạt, quyền đọc bị đổi.
- **BI/consumer:** cache không refresh, dataset đúng nhưng báo cáo vẫn hiển thị kết quả cũ, hoặc API trả lỗi.

Một inventory dùng để bắt đầu:

| Tài sản | Owner | Độ quan trọng | Kỳ vọng phục vụ | Bằng chứng đang có |
| --- | --- | --- | --- | --- |
| `raw.orders` và luồng CDC | Ingestion team | Cao | Sự kiện đến đều theo điều kiện nguồn | Source audit log, offset, ingest lag |
| `spark.orders_ingest` | Streaming team | Cao | Không tăng backlog kéo dài | Spark query progress, run event, sink commit |
| `silver.orders` | Data platform | Cao | Có khóa và trạng thái bản ghi đúng | Chất lượng dữ liệu, commit/snapshot |
| `dbt.fct_revenue` | Analytics engineering | Cao | Tính đúng metric đã công bố | dbt artifacts, tests, metric reconciliation |
| `gold.daily_revenue` | Data product owner | Rất cao | Sẵn sàng trước 07:00 mỗi ngày theo múi giờ đã chốt | Freshness, quality và publish event |
| `bi.sales_dashboard` | BI team | Cao | Có dữ liệu mới sau publish | Dashboard refresh/result timestamp |

Tên, owner và thời gian trong bài là **giả định học tập**, không phải thông tin của hệ thống thật. Khi triển khai, lấy inventory từ catalog, manifest dbt, job Spark, orchestrator, query history, lineage và xác nhận từ owner. Một consumer không xuất hiện trong log gần đây vẫn có thể là consumer hợp lệ chạy mỗi tháng hoặc theo sự kiện.

### 2.1. Xác định “đích quan sát” theo SLA/SLO

Thay câu “theo dõi pipeline doanh thu”, hãy đặt câu kiểm chứng được: “Với ngày nghiệp vụ D, phiên bản dữ liệu đã được xác minh của `gold.daily_revenue` sẵn sàng cho consumer trước 07:00 ngày D+1 theo múi giờ đã thỏa thuận”. Có thể bổ sung SLO tỷ lệ thành công trong một cửa sổ như 30 ngày, nhưng phải quy định **thế nào là ngày hợp lệ, thời gian nghỉ bảo trì, sự kiện đến trễ, và consumer được coi là đọc được dữ liệu mới từ đâu**.

SLO **end-to-end** khác với SLO của job: job Spark có thể xanh trong khi bảng gold chưa cập nhật, hoặc bảng gold đúng nhưng dashboard cache chưa refresh. Dùng SLI ở **điểm người sử dụng nhận giá trị** cùng các chỉ số thành phần để điều tra.

## 3. Bản đồ các khoảng trống phát hiện lỗi

Ma trận sau là danh sách gợi ý để thiết kế câu hỏi, không phải lời khẳng định mọi nền tảng đều hỗ trợ sẵn các phép đo:

| Lớp | Kịch bản lỗi | Tín hiệu/phép kiểm tra nên có | Vì sao vẫn có thể mù? |
| --- | --- | --- | --- |
| Producer | Nguồn ngừng gửi bản ghi | Heartbeat/producer watermark; đối chiếu sự kiện kỳ vọng | Nguồn thật sự không có giao dịch; không có heartbeat để phân biệt |
| Ingestion | Thiếu partition hoặc một nhánh CDC | Count theo partition, offset, source–sink reconciliation | Tổng count toàn bảng vẫn bình thường |
| Schema | Thêm/xóa/đổi kiểu cột breaking | Schema registry/contract diff, parse/compatibility check | Thay đổi ý nghĩa nghiệp vụ giữ nguyên schema |
| Spark streaming | Backlog/lag kéo dài | Offset lag, input/processed rate, event-time watermark, commit lag | Chỉ theo dõi trạng thái RUNNING |
| Spark batch | Retry/ghi chồng gây trùng | Job ID, batch ID, uniqueness, idempotency test | Job thành công sau retry, nhưng sink đã append hai lần |
| Transform dbt | Join nhân bản ghi | Cardinality/key tests, count trước–sau join | SQL compile thành công và test not_null vẫn xanh |
| Semantic | Đổi đơn vị tiền, timezone hoặc định nghĩa metric | Fixture có expected value; đối soát chỉ số với nguồn chuẩn | Không có chuẩn nghiệp vụ để so sánh |
| Freshness | Dữ liệu có partition mới nhưng nội dung cũ | Phân biệt event time, ingest time, publish time; version | Kiểm tra `MAX(updated_at)` trên dữ liệu producer cập nhật sai |
| Chất lượng | Null, outlier, thay đổi phân phối | Rules theo cột, distribution/drift và baseline mùa vụ | Chọn threshold quá rộng hoặc alert liên tục bị tắt |
| Bảo mật | Dữ liệu nhạy cảm xuất sai nơi | Policy check, permission test, audit, export inventory | Telemetry không kiểm soát export thủ công |
| Serving | BI cache không làm mới | Query từ consumer, refresh status/result version | Chỉ nhìn kết quả của job đẩy dữ liệu |
| Observability | Collector/alerting bị lỗi | Self-monitoring: heartbeat, pipeline ingest lag, dead-letter/error | Không có tín hiệu về chính hệ thống giám sát |

**Khoảng trống phát hiện (detection gap)** là sự thiếu hụt khiến một kiểu lỗi có thể xảy ra mà không được phát hiện đáng tin cậy, đúng thời hạn và đúng tuyến xử lý. Có ít nhất bốn dạng:

1. **Blind spot về tài sản:** không biết dataset, job, export hoặc consumer tồn tại.
2. **Blind spot về tín hiệu:** biết kịch bản lỗi nhưng chưa thu dữ liệu để nhận diện.
3. **Blind spot về logic/kiểm thử:** có metric nhưng không có detector phù hợp hoặc chưa chứng minh nó bắt lỗi.
4. **Blind spot vận hành:** alert xảy ra nhưng sai người nhận, thiếu thông tin hoặc mất quá nhiều thời gian điều tra.

## 4. Thiết kế telemetry đủ để nối các triệu chứng

### 4.1. Metrics: đo tình trạng, chất lượng và việc hoàn tất

Đừng chỉ dùng CPU, memory và thời gian chạy. Với pipeline dữ liệu cần ít nhất các nhóm sau:

| Nhóm metric | Ví dụ | Cần gắn với ngữ cảnh nào? |
| --- | --- | --- |
| Execution | Run success/fail, duration, retry, task failure | Job, run, environment, phiên bản release |
| Throughput | Input/output rows, bytes, batches, events/s | Source, sink, partition, cửa sổ thời gian |
| Latency | Ingestion delay, processing delay, publish delay, consumer freshness | Phân biệt timestamp/event time/processing time |
| Streaming | Offset lag, watermark lag, state rows/bytes, sink commit | Query/consumer group, topic/partition, checkpoint |
| Data quality | Null/duplicate ratio, key uniqueness, schema, row count, distribution | Dataset version, partition, contract, định nghĩa |
| Business | Tổng số đơn, doanh thu, số khách hàng theo ngày | Đơn vị, currency, timezone, logic hủy/hoàn |
| Serving | Query success, dashboard refresh age, version được consumer đọc | Consumer, region, cache policy |
| Collector health | Số event thu, độ trễ ingest, số lỗi parsing/dropped event | Collector version, queue, export destination |

**Metric cardinality:** không nên gắn `order_id`, email, raw SQL hay dữ liệu nhạy cảm vào label vì có thể tăng chi phí đột biến và rò thông tin. Gắn nhãn có số giá trị hữu hạn như tên job, môi trường, dataset ID, severity, trạng thái; để run ID và chi tiết record trong log/trace có quyền truy cập phù hợp.

### 4.2. Logs: phục vụ điều tra, tránh ghi dữ liệu nhạy cảm

Log có cấu trúc thường cần `timestamp`, `level`, `service/job`, `environment`, `run_id`, `release_id`, `dataset`, `partition`, `event_type`, `error_code`, `attempt` và tham chiếu snapshot/offset nếu có.

Ví dụ sự kiện **minh họa**, không phải định dạng bắt buộc:

```json
{
  "time": "2026-11-18T23:55:00Z",
  "level": "ERROR",
  "job": "daily_revenue",
  "run_id": "run-20261119-001",
  "release_id": "revenue-r42",
  "dataset": "gold.daily_revenue",
  "business_date": "2026-11-18",
  "check_id": "daily_revenue_sum_parity",
  "status": "FAILED",
  "observed_total": 97000.00,
  "expected_total": 970.00,
  "metric_unit": "currency_major_unit",
  "incident_key": "gold.daily_revenue:2026-11-18:sum_parity"
}
```

Các giá trị tổng ở đây chỉ là dữ liệu ví dụ đã giả định. Trong hệ thống thật không ghi payload chứa email, số điện thoại, token bí mật, credential hoặc các giá trị có thể nhận dạng người vào log. Log có thể có retention/permission khác bảng dữ liệu, cần đưa vào quản trị vòng đời.

### 4.3. Traces và liên kết run

Một trace hữu ích liên kết đường đi của yêu cầu/dữ liệu qua nhiều dịch vụ, ví dụ từ ingestion gateway đến bước Spark write và sự kiện publish. Trong batch, một run hoặc một lần xử lý partition có thể là đơn vị tương quan thay vì từng bản ghi. Trong streaming, span trên từng event thường quá tốn kém; có thể lấy mẫu và lưu liên kết với batch/offset để điều tra.

**Không giả định trace tự có lineage chính xác.** Trace đo luồng thực thi qua các thành phần; lineage diễn giải quan hệ dataset, job, cột và nguồn gốc. Hai loại dữ liệu bổ trợ nhau khi có cùng định danh job/run/dataset. Với OpenTelemetry/OpenLineage hoặc công cụ khác, cần kiểm tra khả năng tích hợp thực tế và độ bao phủ của connector; bản thân tên công cụ không bảo đảm mọi source/sink được ghi nhận.

### 4.4. Data quality và bằng chứng ở mức business

Kiểm tra không dừng ở null/unique. Hệ thống cần quy tắc gắn với **data contract** và mục đích consumer:

- **Đủ dữ liệu:** partition/ngày/số đối tượng kỳ vọng theo mùa vụ; đối soát sự kiện nguồn–sink.
- **Đúng dữ liệu:** kiểu, giá trị cho phép, khóa, thứ tự update/delete CDC.
- **Đúng định nghĩa:** doanh thu theo đơn vị tiền chính, timezone, loại trừ đơn hủy, định nghĩa “khách hàng hoạt động”.
- **Đúng thời điểm:** dữ liệu được publish và đọc được trước SLA; phân biệt event time với thời điểm load.
- **Đúng quyền:** role/tenant chỉ thấy dữ liệu được phép, không có export không kiểm soát.

Test chất lượng dữ liệu phải có **phạm vi, thời điểm và data version**. Một test trên sample nhỏ hay một snapshot cũ có thể pass trong khi partition production mới đã lỗi.

## 5. Đánh giá coverage bằng kịch bản lỗi có trọng số

### 5.1. Thiết lập danh mục kịch bản

Đơn vị đánh giá nên là **một kịch bản lỗi tại một sản phẩm dữ liệu và một môi trường**. Ví dụ “đơn hàng bị lặp sau Spark retry trong production”, không chỉ “Spark có metrics”.

Với mỗi kịch bản, ghi:

| Trường | Ý nghĩa |
| --- | --- |
| `scenario_id` | Mã duy nhất để không đếm lặp cùng một lỗi |
| `asset/consumer` | Dataset/job và người sử dụng bị ảnh hưởng |
| `failure_mode` | Điều có thể sai và điều kiện phát sinh |
| `impact_weight` | Trọng số ưu tiên theo mức tác động, có quy tắc nhất quán |
| `signal_source` | Metric, log, trace, test, lineage hoặc nguồn kiểm chứng khác |
| `detector` | Biểu thức/ngưỡng/logic nhận diện; tần suất chạy |
| `detection_target` | Giới hạn thời gian cần phát hiện theo mức độ rủi ro |
| `test_evidence` | Fault injection/replay/sự cố thật có xác nhận, thời gian và kết quả |
| `alert_route/runbook` | Owner, severity, cách điều tra và phục hồi |
| `status` | Unknown / Instrumented / Detectable / Verified / Actionable |

Trọng số có thể xét tác động tiền, nghiệp vụ, riêng tư, số consumer, độ khó phục hồi và tần suất. Trong bài, dùng trọng số **1 đến 5 chỉ để minh họa**; đây không phải chuẩn chung và không thay cho đánh giá rủi ro của tổ chức.

### 5.2. Hai cách tính và giới hạn

Gọi `N` là số kịch bản đã đưa vào phạm vi; `v_i=1` nếu kịch bản i đã được **kiểm thử phát hiện thành công trong thời hạn yêu cầu**, còn lại `v_i=0`. Gọi `w_i` là trọng số tác động.

\[
\text{Coverage}_{\text{count}} = \frac{\sum_{i=1}^{N} v_i}{N}\times100\%
\]

\[
\text{Coverage}_{\text{weighted}} =
\frac{\sum_{i=1}^{N} w_i v_i}{\sum_{i=1}^{N}w_i}\times100\%
\]

Nên báo cáo **riêng** tỷ lệ kịch bản có route/runbook đã thử, tỷ lệ phát hiện quá thời gian mục tiêu và các khoảng trống rất nghiêm trọng. Không gộp một chỉ số “đẹp” để che các lỗi P1 chưa phát hiện được.

Hai công thức chỉ đo **tập kịch bản đã liệt kê**. Nếu inventory thiếu consumer, denominator quá nhỏ và coverage có thể ảo cao. Do đó báo cáo cần đi kèm:

- Quy mô và cách tạo inventory, môi trường và thời điểm đánh giá.
- Tỷ lệ tài sản đã có owner, mức độ kiểm chứng lineage/runtime.
- Số kịch bản chưa biết/chưa kiểm thử và lý do bị loại khỏi phạm vi.
- Mức độ tin cậy của evidence: thử nghiệm gần đây, phạm vi dữ liệu và phiên bản detector.

### 5.3. Ví dụ tính toán

Trong pipeline ở mục 2, nhóm chọn sáu kịch bản độc lập và thử trên môi trường cách ly:

| ID | Kịch bản | Trọng số `w_i` | Phát hiện đạt mục tiêu? | Bằng chứng minh họa |
| --- | --- | ---: | --- | --- |
| F1 | Thiếu partition `raw.orders` đến hạn | 5 | **Có** | Quality/freshness alert sau khi mô phỏng thiếu partition |
| F2 | Schema source đổi kiểu breaking | 4 | **Có** | Contract/parse gate chặn bản không tương thích |
| F3 | dbt chuyển sai cents → tiền chính | 5 | **Không** | Job và null tests xanh, metric sai nhưng không có đối soát |
| F4 | Spark stream backlog tăng kéo dài | 4 | **Có** | Lag alert kích hoạt trong cửa sổ thử |
| F5 | Retry Spark append trùng sự kiện | 3 | **Không** | Sink count tăng nhưng không có kiểm tra key/run idempotency |
| F6 | BI cache không refresh sau khi gold publish | 2 | **Không** | Chỉ có metric ở gold, thiếu quan sát từ consumer |

Tổng trọng số là **5 + 4 + 5 + 4 + 3 + 2 = 23**. Ba kịch bản F1, F2, F4 được xác minh, trọng số tương ứng **5 + 4 + 4 = 13**:

\[
\text{Coverage}_{\text{count}} = 3/6 = 50\%, \qquad
\text{Coverage}_{\text{weighted}} = 13/23 \approx 56{,}5\%.
\]

Đây là kết quả **của mô hình ví dụ**, không phản ánh môi trường thực tế. Dù phần lớn tín hiệu hạ tầng và schema có sẵn, **lỗ hổng mức nghiệp vụ F3 có trọng số cao nhất vẫn còn**. Sau khi bổ sung detector, chỉ được chuyển F3 thành “Có” nếu đã chạy thử lỗi cents → tiền chính và alert thực sự phát ra đúng thời gian cần thiết.

### 5.4. Đo chất lượng phát hiện ngoài tỷ lệ coverage

Coverage không kể hết hiệu quả hệ thống cảnh báo. Cần quan sát:

- **Detection latency:** thời gian từ khi điều kiện lỗi bắt đầu có thể quan sát được đến khi detector xác nhận; xác định rõ mốc dùng để tính.
- **Alert delivery latency:** thời gian từ detector phát hiện đến khi đúng tuyến nhận cảnh báo.
- **Time to acknowledge / time to mitigate / time to recover:** các mốc phản ứng và phục hồi; không nhập nhằng thời gian sửa nguyên nhân với thời gian dịch vụ đã khôi phục.
- **False positive:** báo động khi điều kiện được xem là sự cố thực tế không xảy ra; **false negative:** tình huống lỗi nằm trong phạm vi nhưng detector bỏ sót.
- **Noise và dedup:** số cảnh báo trùng cho cùng sự cố, tần suất tắt/tạm hoãn cảnh báo.
- **Coverage theo phiên bản và thời gian:** detector có thể mất tác dụng sau schema change, đổi lịch hoặc nâng cấp connector.

Tỷ lệ false negative không thể đo chính xác từ những sự cố **chưa từng được phát hiện**. Vì vậy cần fault injection, kiểm thử lịch sử và kiểm toán độc lập để ước lượng thay vì suy từ số alert có mặt.

## 6. Phép đo cụ thể cho dbt, Spark và lakehouse

### 6.1. dbt: test pass chưa chứng minh metric đúng

dbt có thể cung cấp `manifest.json`, `run_results.json`, SQL đã biên dịch và kết quả test; dùng chúng để ghi:

- Node/model nào được chọn chạy, trạng thái, thời gian, invocation ID và phiên bản.
- Test nào đã chạy trên model/partition nào; test nào **không chạy** không được suy ra là pass.
- Quan hệ model/source, materialization, database/schema và consumer downstream.

Khai báo test ví dụ:

```yaml
version: 2
models:
  - name: fct_revenue
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: order_date
        data_tests:
          - not_null
```

Các test trên chỉ hợp lệ khi `fct_revenue` có **một dòng trên mỗi đơn**. Chúng không chứng minh `amount` đã chia 100, không kiểm tra doanh thu sau điều kiện join, và không cho biết dashboard đã nhận dữ liệu mới. Phải bổ sung business fixture và đối soát tổng tiền/đơn hàng theo khoảng ngày đã chốt.

Một phép kiểm tra phát hiện sai đơn vị có thể đối soát tập dữ liệu chuẩn từ `raw.orders` với `fct_revenue` trên **cùng snapshot, trạng thái đơn hàng, currency và business date**. Nếu dữ liệu bao gồm hoàn tiền, thuế hoặc nhiều đồng tiền, công thức kỳ vọng phải thể hiện chính sách nghiệp vụ trước khi tạo cảnh báo.

### 6.2. SQL kiểm tra ngày bị trùng và tổng doanh thu

Ví dụ sử dụng một bảng có một dòng trên mỗi `order_id`, cột `amount` theo đơn vị tiền chính:

```sql
-- Tập dữ liệu minh họa: cần chạy với snapshot và ngày nghiệp vụ
-- đã chốt, theo dialect SQL của hệ thống thực tế.
SELECT
    order_date,
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(amount) AS total_amount,
    SUM(CASE WHEN amount IS NULL THEN 1 ELSE 0 END) AS null_amounts
FROM gold.order_revenue
WHERE order_date = DATE '2026-11-18'
GROUP BY order_date;
```

Nếu `row_count > distinct_orders` thì có nhiều dòng chung `order_id` trong ngày, **chỉ là lỗi khi hợp đồng quy định duy nhất theo khóa này**. Nếu bảng là line items hoặc CDC, kết quả trên không đủ kết luận. Tương tự, một tổng tiền có giá trị không đủ để biết đúng/sai nếu chưa có expected total hoặc baseline kiểm chứng.

Đặt detector thành hành động rõ ràng: thu metric sau mỗi publish, so sánh count/tổng với nguồn canonical, gắn run ID và version, alert khi vượt sai số **được owner ký nhận**. Tránh hardcode ngưỡng “tăng 10% là lỗi” cho mọi ngày khi dữ liệu có mùa vụ, chương trình khuyến mại hoặc thay đổi kinh doanh.

### 6.3. Spark Structured Streaming: RUNNING không đồng nghĩa khỏe

Spark Structured Streaming có các chỉ số tiến độ như input rows, processed rows per second, batch duration và watermark/state metrics khi query và runtime hỗ trợ. Một query đang chạy có thể vẫn:

- Chậm hơn tốc độ nguồn phát, làm backlog tăng.
- Không ghi sink đúng dù nhận input.
- Bị nghẽn một partition; trung bình toàn stream nhìn vẫn bình thường.
- Đã commit output nhưng metadata quan sát đến muộn hoặc thiếu.
- Xử lý trễ/duplicate/delete không như định nghĩa nghiệp vụ.

Nên so sánh **nguồn có gì, stream đã xử lý gì, sink đã commit gì**, theo cùng window/offset và chính sách watermark. Ví dụ giám sát:

| Tín hiệu | Điều kiện tham khảo | Tránh diễn giải sai |
| --- | --- | --- |
| Source offset / consumer lag | Backlog tăng liên tục vượt mục tiêu | Lag bằng 0 có thể do nguồn đã ngừng phát |
| Event-time freshness | Event mới nhất đã xử lý chậm hơn kỳ vọng | Không nhầm event time với ingest time |
| Batch duration | Batches kéo dài hơn trigger/sức xử lý | Một batch dài có thể là backfill có chủ đích |
| State store growth | State rows/bytes tăng ngoài dự kiến | Join/window có state lớn là bình thường tùy logic |
| Sink commit success | Output commit theo batch/transaction thành công | “Process rows” không tự xác minh write end-to-end |
| Duplicate/missing events | Key/offset parity theo hợp đồng | At-least-once/retry có thể tạo bản ghi lặp nếu sink không idempotent |

Không mặc định mọi connector đều lộ offset, output version và column lineage. Cần ghi coverage theo từng source/sink/phiên bản tích hợp, không đánh đồng việc bật một listener với quan sát đầy đủ.

### 6.4. Freshness có nhiều đồng hồ

Ví dụ:

| Đồng hồ | Đại diện | Câu hỏi |
| --- | --- | --- |
| `event_time` | Thời điểm nghiệp vụ sinh giao dịch | Giao dịch mới nhất thuộc thời gian nào? |
| `ingested_at` | Thời điểm hệ thống nhận dữ liệu | Nguồn đang đến trễ bao lâu? |
| `processed_at` | Thời điểm job xử lý | Pipeline có backlog không? |
| `published_at` | Thời điểm dữ liệu đã commit/được công bố | Dataset đã sẵn sàng để đọc chưa? |
| `consumer_refresh_at` | Thời điểm consumer cập nhật/đọc phiên bản mới | Người dùng cuối có thấy dữ liệu mới chưa? |

Nếu một producer cập nhật trường `updated_at` sai, việc dùng `MAX(updated_at)` để đo freshness có thể đánh lừa. Kiểm tra nên dùng nhiều bằng chứng độc lập và chỉ công bố “đã sẵn sàng” khi dữ liệu **đúng và đủ** cho kỳ nghiệp vụ liên quan.

## 7. Thiết kế cảnh báo có thể hành động

Một alert hữu ích cần nêu rõ **điều gì thất bại, sản phẩm dữ liệu nào bị ảnh hưởng, đến hạn khi nào, bằng chứng nào hỗ trợ và ai chịu trách nhiệm**.

Ví dụ payload theo quy ước nội bộ:

```yaml
alert_id: "daily-revenue-parity-2026-11-18"
severity: P1
status: FIRING
environment: production
dataset: gold.daily_revenue
business_date: "2026-11-18"
signal: revenue_parity_failed
observed: 97000.00
expected: 970.00
unit: currency_major_unit
source_snapshot: "<source-snapshot-id>"
sink_snapshot: "<sink-snapshot-id>"
run_id: "<dbt-or-spark-run-id>"
owner: analytics-oncall
runbook: "<link-runbook>"
first_seen: "<timestamp-with-timezone>"
```

Payload là ví dụ; severity P1 chỉ có ý nghĩa khi tổ chức đã định nghĩa phân cấp và phản ứng tương ứng. Trong triển khai thật, expected/observed không nên lấy từ cùng một phép biến đổi lỗi. Nếu dùng hai phép tính cùng chia sai 100, đối soát có thể “pass giả”.

### 7.1. Một detector cần có hợp đồng cảnh báo

| Nội dung | Câu hỏi kiểm tra |
| --- | --- |
| Signal & query | Tín hiệu lấy ở đâu, trong thời gian nào, có phụ thuộc collector không? |
| Threshold & baseline | Ngưỡng gắn với SLA, mùa vụ, business rule hay historical model nào? |
| Evaluation cadence | Kiểm tra bao lâu một lần; có đủ thời gian để phát hiện trước SLA? |
| Severity | Lỗi ảnh hưởng bao nhiêu consumer, data loss/privacy/metric sai ở mức nào? |
| Routing | Ai là primary/backup; khi không ACK sẽ escalation như thế nào? |
| Dedup/inhibition | Nhiều job thất bại từ một nguồn có gây cảnh báo lặp không? |
| Evidence | Dataset, partition, job/run, release, snapshot, query và time window |
| Action | Có thể pause, retry, backfill, restore hoặc forward repair bằng runbook nào? |
| Recovery | Điều kiện đóng alert là gì: dữ liệu đúng, SLA trở lại hay chỉ job chạy? |

Thực tế cần tránh hai thái cực: **cảnh báo mọi biến động** gây mệt mỏi, hoặc **tăng threshold quá rộng** khiến lỗi quan trọng đi qua. Một bộ detector theo tuyến nguyên nhân–triệu chứng giúp gửi một incident chính kèm các alert phụ liên quan.

### 7.2. Giám sát chính hệ thống observability

Khi exporter, collector, queue, backend hoặc notification service hỏng, dashboard có thể trống và người vận hành hiểu sai thành “không có lỗi”. Cần chỉ số sức khỏe và tín hiệu độc lập như:

- Heartbeat hoặc sự kiện canary định kỳ từ một nguồn thử có kỳ vọng cụ thể.
- Độ trễ từ event emit → ingest → evaluate → notify.
- Số event/metric bị drop, lỗi parse, queue backlog, retry và dead-letter.
- Phát hiện không có telemetry trong khi job/scheduler vẫn đang hoạt động.
- Thử gửi thông báo tới kênh trực và xác nhận quyền/route còn hợp lệ.

Heartbeat cũng phải có owner và chính sách khi mất; một collector báo `UP` không bảo đảm mọi job đều được quan sát.

## 8. Kiểm chứng độ bao phủ bằng thử nghiệm phát hiện lỗi

Không thể khẳng định detector bắt được lỗi chỉ bằng cách đọc cấu hình. Với hệ thống dữ liệu, hãy dùng **fault injection có kiểm soát** trên môi trường cách ly, fixture, hoặc replay một sự cố đã được làm sạch dữ liệu nhạy cảm.

### 8.1. Quy trình thử một kịch bản

1. **Chọn lỗi và tiêu chí mong đợi.** Ví dụ F3: đưa giá trị `85000` cents vào logic cần xuất `850.00` đơn vị tiền, thử bản transform bị bỏ phép chia.
2. **Cô lập dữ liệu và thời gian.** Dùng input synthetic, dataset riêng, ngày nghiệp vụ giả định; không làm hỏng dữ liệu production.
3. **Xác nhận nguồn quan sát đang hoạt động.** Lưu version detector, môi trường, collector và trạng thái pipeline.
4. **Kích hoạt lỗi.** Thực thi job trên fixture lỗi hoặc replay sự kiện an toàn có dấu `test_run_id`.
5. **Quan sát đường phát hiện.** Ghi giờ phát sinh điều kiện, giờ evaluation, alert, giao tới đúng owner và acknowledgment.
6. **Đo kết quả.** Detector bắt đúng lỗi trong giới hạn thời gian không? Có báo sai kịch bản hay báo lặp? Có đủ runbook để xử lý?
7. **Dọn tình huống thử và lưu evidence.** Xác nhận dữ liệu thử không lọt consumer thật; ghi kết quả PASS/FAIL, giới hạn và người xác minh.

Một kịch bản có thể PASS ở mức phát hiện nhưng FAIL ở mức hành động nếu alert không gửi đến đội trực, thiếu đường dẫn dataset hoặc không có lệnh/điều kiện phục hồi đã diễn tập. Nên báo cáo **hai trạng thái** này riêng.

### 8.2. Mẫu biên bản fault injection

```yaml
scenario_id: F3
dataset: gold.daily_revenue
environment: isolated-test
fault: "amount_cents được cộng như đơn vị tiền chính"
test_input:
  amount_cents: 85000
expected_business_amount: 850.00
detector: daily_revenue_sum_parity
detection_deadline: "<thoi-han-theo-SLO>"
evidence:
  release_ref: "<git-commit-or-image-digest>"
  run_id: "<test-run-id>"
  start_time: "<timestamp>"
  detection_time: "<timestamp-neu-co>"
  notification_time: "<timestamp-neu-co>"
result: "FAIL_NEEDS_DETECTOR"
owner: analytics-engineering
remediation_ticket: "<ticket-id>"
```

Đây là cấu trúc ghi nhận minh họa, không phải đầu ra tự động từ một công cụ. Nếu thí nghiệm không thu được thời điểm phát hiện, ghi **không phát hiện** thay vì tự điền giá trị và tính latency.

### 8.3. Có thể dùng sự cố thật làm bằng chứng không?

Có, nếu xác định được bản chất lỗi, phạm vi dữ liệu, thời điểm và detector đã kích hoạt **trước khi có can thiệp thủ công**. Sự cố thật là bằng chứng quan trọng nhưng không nên chủ động gây lỗi production để kiểm thử. Một sự cố mà khách hàng báo trước detector của tổ chức thường cho thấy **khoảng trống phát hiện hoặc thời gian phát hiện không đạt**, dù sau đó metric có thể xác nhận lỗi.

Việc kiểm tra phải lặp lại khi đổi schema, business metric, data contract, pipeline topology, engine version hoặc collector. Kết quả từ sáu tháng trước không tự chứng minh detector còn hiệu lực sau đợt nâng cấp.

## 9. Ưu tiên khắc phục theo rủi ro và chi phí

Sau khi tính coverage, tạo backlog gắn **lỗ hổng với hậu quả**, không chỉ ghi “thêm metric”. Ví dụ từ ma trận mục 5:

| Ưu tiên gợi ý | Khoảng trống | Hành động cụ thể | Bằng chứng đóng |
| --- | --- | --- | --- |
| Cao | F3 – doanh thu sai đơn vị, trọng số 5 | Thêm fixture và đối soát tổng tiền từ nguồn độc lập trước publish; alert tới metric owner | Lỗi cents → tiền chính được phát hiện đúng hạn trong test |
| Cao | F5 – duplicate sau retry, trọng số 3 | Kiểm tra uniqueness theo khóa hợp đồng, batch ID, sink idempotency | Replay cùng batch không làm tăng bản ghi; detector báo khi giả lập trùng |
| Trung bình | F6 – BI cache cũ, trọng số 2 | Đo thời điểm refresh và version consumer thực sự đọc; gắn SLA end-to-end | Chặn refresh thử nghiệm và nhận alert ở BI owner |

Thứ tự có thể đổi nếu chi phí khôi phục, consumer hoặc yêu cầu pháp lý khác; trọng số 1–5 không phải quyết định duy nhất. Trước khi hoàn tất ticket, cần có:

- Owner có trách nhiệm và thời hạn.
- Detector, ngưỡng/baseline, nguồn metric và runbook.
- Tác động đến chi phí, cardinality, độ trễ và quyền truy cập.
- Kiểm thử bình thường **không báo lỗi**, kiểm thử có lỗi **phát hiện đúng**.
- Cập nhật lại inventory, evidence và bảng coverage; nếu kịch bản mới xuất hiện phải thêm vào mẫu số.

**Nguyên tắc ưu tiên:** một detector bắt được lỗi tiền nghiêm trọng thường có giá trị hơn nhiều dashboard máy chủ chưa gắn với quyết định hành động. Nhưng đừng bỏ giám sát tài nguyên: hạ tầng vẫn là bằng chứng quan trọng để giải thích nguyên nhân khi dữ liệu không đạt.

## 10. Kịch bản điều tra: job xanh nhưng báo cáo sai

Giả sử pipeline doanh thu có phiên bản `r42`, dbt và Spark đều báo **SUCCESS**, `gold.daily_revenue` có partition mới trước 07:00. Tuy nhiên dashboard cho biết tổng tiền của ngày nghiệp vụ là **97.000,00**, trong khi hai đơn hàng gốc có số tiền 85.000 cents và 12.000 cents, với quy tắc **100 cents = 1 đơn vị tiền chính**.

Giá trị đúng:

\[
85.000/100 + 12.000/100 = 850 + 120 = 970.
\]

Như vậy tổng đang phục vụ **cao hơn 100 lần**. Đội DataOps cần thực hiện chuỗi điều tra:

1. **Chặn kết luận “pipeline khỏe” từ SUCCESS.** Xác minh data version của dashboard và kết quả đối soát trên cùng ngày/snapshot.
2. **Đọc lineage** từ raw đến staging, fact, Spark aggregate và dashboard để tìm đoạn chuyển đổi đơn vị.
3. **Dùng release/run IDs** để kiểm tra lần nào bắt đầu xuất sai; xem compiled SQL dbt, Spark write và lịch sử commit của gold.
4. **Xác định phạm vi:** ngày/partition, bảng trung gian, consumer nào đã nhận số sai, có dữ liệu hợp lệ mới cần giữ không.
5. **Kích hoạt runbook sửa dữ liệu phù hợp:** rollback code khi cần, repair/backfill có kiểm soát, tránh restore snapshot xóa mất dữ liệu hợp lệ mới.
6. **Xác minh đã phục hồi:** tổng 970,00, khóa và số đơn đúng, dashboard refresh phiên bản mới, alert đóng theo dữ liệu thực chứ không theo trạng thái job.

Trong hệ thống chỉ có alert khi job thất bại, tình huống này là **detection gap F3**. Sau sự cố, không nên chỉ thêm dashboard tổng tiền; cần chuẩn hóa định nghĩa tiền, tạo fixture 85.000 → 850,00, đối soát nguồn độc lập và kiểm thử detector bằng cách tái tạo lỗi trong môi trường cách ly.

## 11. Bài tập thực hành: đánh giá coverage và đề xuất cải thiện

### 11.1. Đề bài

Đội DataOps đang phục vụ `gold.daily_revenue` với SLA sẵn sàng trước 07:00 theo múi giờ đã thỏa thuận. Một kiểm toán nội bộ nêu sáu kịch bản F1–F6 và kết quả thử như mục 5.3, cùng các điều kiện:

- F1, F2, F4 đã phát hiện đúng thời hạn trong lần thử gần nhất.
- F3, F5, F6 chưa có bằng chứng phát hiện đạt, dù job hiện vẫn có dashboard vận hành.
- F3 có thể làm sai metric doanh thu; F5 có thể làm nhân bản giao dịch khi retry; F6 khiến BI hiển thị snapshot cũ.
- Mỗi alert sản xuất cần owner và runbook; giả định F1 và F4 đã có đầy đủ, còn F2 chưa có escalation khi reviewer chính vắng mặt.

Hãy:

1. Tính coverage theo số kịch bản và trọng số.
2. Chỉ ra **ít nhất ba loại khoảng trống khác nhau** trong bối cảnh này.
3. Giải thích tại sao có thể xem F2 là “verified detection” nhưng chưa phải “actionable”.
4. Lập kế hoạch fault injection an toàn cho F3 và F5, nêu input, detector, thời hạn và bằng chứng PASS/FAIL.
5. Đề xuất cách xác nhận dashboard đã đọc **đúng phiên bản dữ liệu** thay vì chỉ đọc được HTTP 200.
6. Nêu bốn điều cần đưa vào báo cáo coverage để tránh diễn giải sai chỉ số.

### 11.2. Gợi ý tự đối chiếu

1. **Theo số kịch bản:** 3/6 = **50%**. **Theo trọng số:** (5 + 4 + 4)/(5 + 4 + 5 + 4 + 3 + 2) = 13/23 ≈ **56,5%**.
2. F3 thiếu kiểm tra **semantic correctness**; F5 thiếu phát hiện **idempotency/duplicate**; F6 thiếu **consumer freshness**. F2 còn khoảng trống **alert routing/escalation** ở lớp vận hành.
3. F2 được test phát hiện schema breaking, nhưng không có người xử lý dự phòng khi reviewer vắng mặt; vì vậy không đủ mức actionable.
4. F3: fixture 85.000 cents phải thành 850,00, cố ý bỏ phép chia, yêu cầu đối soát alert trong mục tiêu. F5: tái chạy cùng batch ID vào sink cách ly, theo dõi khóa trùng và cảnh báo; kết quả phải phân biệt lỗi sink với metric nguồn.
5. Lưu version/snapshot ở gold khi publish và ghi version/time được dashboard thực sự đọc sau refresh; thử trường hợp cache giữ phiên bản cũ dù source đã có phiên bản mới.
6. Phải nêu phạm vi asset/consumer, phương pháp chọn kịch bản và mẫu số, trọng số/rule đánh giá, ngày/phiên bản detector, evidence và các kịch bản chưa được kiểm chứng.

## 12. Sai lầm phổ biến khi xây hệ thống quan sát

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đếm số dashboard/metric làm coverage | Thấy nhiều đồ thị nhưng không biết bắt lỗi gì | Dùng danh mục kịch bản và bằng chứng phát hiện |
| Chỉ đo Spark/dbt SUCCESS | Bỏ qua sai nghiệp vụ, thiếu dữ liệu, cache cũ | DQ, metric parity, consumer SLI |
| Tính coverage trên những tài sản đã biết | Mẫu số nhỏ gây tỷ lệ ảo cao | Khám phá lineage/runtime, hỏi owner, ghi unknown |
| Trộn `event_time` với `processing_time` | Alert freshness sai hoặc bỏ qua dữ liệu trễ | Định nghĩa đồng hồ, watermark, window rõ ràng |
| Cho mọi bảng một ngưỡng row count | Báo động sai theo mùa vụ hoặc bỏ lọt thiếu partition | Baseline và contract theo dataset/ngày/partition |
| Lấy expected từ cùng logic lỗi | Hai bên cùng sai, detector vẫn pass | Nguồn canonical/fixture độc lập và code review |
| Thêm run ID/email vào metric labels | Tăng cardinality và lộ dữ liệu | Label giới hạn, chi tiết trong log/traces có quyền |
| Có alert nhưng không có owner | Sự cố bị bỏ qua | Route, backup, escalation, runbook |
| Dùng event START làm bằng chứng output | Job fail vẫn bị coi là thành công | Kiểm tra commit/result và consumer state |
| Không giám sát collector | Mất telemetry được hiểu sai thành hệ thống khỏe | Heartbeat, lag, dropped event, synthetic probe |
| Không thử detector sau khi đổi schema | Test cũ không còn đại diện cho hệ thống | Fault injection/canary khi topology/version thay đổi |
| Đóng cảnh báo khi chạy lại job xanh | Dữ liệu downstream hoặc cache vẫn sai | Recovery check theo quality và end-to-end SLI |

## 13. Checklist đánh giá định kỳ

- [ ] Có danh mục dataset, job, topic, export, BI consumer và owner trong môi trường đang xét.
- [ ] Kỳ vọng SLA/SLO của data product được diễn đạt bằng thời điểm, chất lượng và nơi consumer nhận dữ liệu.
- [ ] Các lỗi cần phát hiện được liệt kê theo ingestion, transform, streaming, serving, semantic và security.
- [ ] Mỗi kịch bản có mức tác động, nguồn tín hiệu, detector và mục tiêu phát hiện.
- [ ] Phân biệt rõ instrumented, detectable, verified detection và actionable.
- [ ] Có metrics, logs, run IDs, data version và lineage đủ nối triệu chứng với đường dữ liệu.
- [ ] Data tests và đối soát kiểm tra business semantics, không chỉ job/process status.
- [ ] Freshness phân biệt event time, ingest time, publish time và consumer refresh.
- [ ] Collector, notifier và đường escalation được tự quan sát/kiểm thử.
- [ ] Mỗi detector quan trọng có thử nghiệm lỗi và thử nghiệm bình thường được lưu evidence.
- [ ] Báo cáo coverage nêu rõ mẫu số, phạm vi, trọng số, phiên bản, thiếu hụt và giới hạn.
- [ ] Gap có owner, backlog ưu tiên, runbook, test đóng lỗi và lần đánh giá lại.

## Kết luận

**Quan sát pipeline đủ tốt khi những lỗi quan trọng có khả năng được phát hiện, giải thích và xử lý trong thời gian cần thiết.** Logs, metrics, traces và lineage là nền tảng; data quality, business reconciliation và tín hiệu từ consumer cho biết dữ liệu đã thực sự đáp ứng mục tiêu hay chưa. Một đồ thị telemetry đầy đủ không đồng nghĩa detector đã bắt được các lỗi cần quan tâm.

Khi đội Data Engineering xây danh mục kịch bản có trọng số, đo coverage trên bằng chứng đã thử, theo dõi độ trễ cảnh báo và đưa các khoảng trống vào backlog DataOps, họ có thể ưu tiên đúng việc: phát hiện sớm dữ liệu sai, giảm tác động downstream và cải thiện liên tục độ tin cậy của warehouse/lakehouse.
