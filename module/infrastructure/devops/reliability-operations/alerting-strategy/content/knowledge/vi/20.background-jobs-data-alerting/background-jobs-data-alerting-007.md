# Dùng tín hiệu hoàn tất và độ mới dữ liệu thay cho chỉ kiểm tra tiến trình

Một worker có thể vẫn chạy, endpoint health vẫn trả lời và container vẫn được scrape thành công trong khi công việc nền đã bị kẹt nhiều giờ. Một tiến trình sống không chứng minh batch đã hoàn tất, checkpoint đã commit hoặc dữ liệu đầu ra đã được cập nhật. Ngược lại, một job có thể hoàn tất hợp lệ với zero record vì nguồn không có dữ liệu mới; cảnh báo chỉ dựa trên số bản ghi bằng 0 sẽ tạo báo động giả.

Đối với job nền và pipeline dữ liệu, tín hiệu quan trọng cần phản ánh **tiến độ có ý nghĩa**, **lần hoàn tất thành công gần nhất** và **độ mới của dữ liệu mà người dùng hoặc hệ thống downstream tiêu thụ**. Process liveness vẫn hữu ích để phát hiện worker biến mất, nhưng cần kết hợp với completion signal, watermark, checkpoint, backlog và freshness để biết công việc có thực sự tiến triển hay không.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt process liveness, heartbeat, progress, completion và data freshness.
- Chọn tín hiệu hoàn tất phù hợp cho batch job, scheduled task và streaming pipeline.
- Thiết kế metric cho lần chạy thành công, checkpoint, watermark, lag và tuổi dữ liệu.
- Phân biệt một lần chạy thành công nhưng không có dữ liệu với job bị kẹt hoặc không nhận được input.
- Đặt freshness budget và ngưỡng cảnh báo theo lịch chạy, SLA dữ liệu và thời gian phản ứng.
- Viết PromQL và quy trình triage để phát hiện job còn sống nhưng không tiến triển.
- Kiểm thử cả tình huống thành công, thất bại, chậm, thiếu dữ liệu và phục hồi.

## 1. Vì sao kiểm tra process còn sống là chưa đủ?

Các tín hiệu thường gặp trả lời những câu hỏi khác nhau:

| Tín hiệu | Nó chứng minh điều gì? | Nó không chứng minh điều gì? |
|---|---|---|
| Process/container đang chạy | Tiến trình chưa dừng hoặc runtime vẫn quan sát thấy nó | Job đã xử lý xong dữ liệu hoặc đang tiến triển |
| HTTP health endpoint trả lời | Thành phần có thể nhận request health check | Worker thread, consumer hoặc pipeline không bị deadlock |
| Prometheus `up == 1` | Target scrape trả lời thành công | Logic nghiệp vụ và dữ liệu đầu ra đang mới |
| Heartbeat của process | Thành phần còn phát tín hiệu định kỳ | Một record hoặc checkpoint mới đã được xử lý |
| Progress heartbeat | Một đơn vị công việc hoặc checkpoint vừa tiến lên | Toàn bộ batch đã hoàn tất và được commit |
| Completion signal | Một run kết thúc theo hợp đồng được định nghĩa | Dữ liệu đầu ra đã đến đúng nơi và đủ chất lượng, nếu chưa kiểm tra commit/output |
| Data freshness/watermark | Dữ liệu có độ mới đến một thời điểm xác định | Mọi bản ghi đều đúng hoặc không có dữ liệu bị mất |

Ví dụ, process `daily-reconciliation` vẫn chạy và `up` bằng 1, nhưng database lock khiến nó không ghi thêm checkpoint. Health check xanh chỉ cho biết tiến trình trả lời được; nó không phát hiện việc reconciliation bị đứng. Nếu theo dõi `job_last_success_timestamp_seconds` hoặc `job_last_progress_timestamp_seconds`, hệ thống có thể phát hiện lần hoàn tất hoặc tiến độ đã quá cũ.

## 2. Định nghĩa hợp đồng hoàn tất cho từng loại job

Trước khi tạo alert, hãy xác định thế nào là “hoàn tất thành công”. Một exit code 0 có thể chưa đủ nếu job ghi dữ liệu bất đồng bộ, publish message hoặc commit checkpoint sau khi phần xử lý chính kết thúc.

Một completion contract nên nêu:

- **Run identity:** `job`, `run_id`, partition hoặc batch window nào đang được xử lý.
- **Start/end:** thời điểm bắt đầu và kết thúc của lần chạy.
- **Success condition:** bước nào phải thành công để đánh dấu run hoàn tất.
- **Commit boundary:** output, transaction, offset hoặc checkpoint nào đã được commit bền vững.
- **Expected scope:** partition, tenant, shard hoặc khoảng thời gian dữ liệu cần xử lý.
- **Output evidence:** số bản ghi, checksum, manifest, trạng thái publish hoặc kết quả kiểm tra chất lượng.
- **Empty-run semantics:** khi không có input, trạng thái nào biểu thị hoàn tất hợp lệ.
- **Failure semantics:** retry, partial failure, timeout và trạng thái cần can thiệp.

Ví dụ với batch tổng hợp đơn hàng theo giờ, job chỉ được đánh dấu thành công sau khi output partition của cửa sổ giờ đã được ghi và commit, manifest được cập nhật, rồi mới phát metric `job_last_success_timestamp_seconds`. Nếu chỉ cập nhật timestamp trước khi commit output, cảnh báo freshness có thể báo xanh trong khi dữ liệu thực tế chưa sẵn sàng.

### 2.1. Tách trạng thái run

Một mô hình trạng thái đơn giản:

```text
SCHEDULED
   |
   v
RUNNING -----> FAILED / TIMED_OUT
   |
   v
OUTPUT_COMMITTED
   |--------------------|
   v                    v
COMPLETED_SUCCESS   COMPLETED_EMPTY
                     (không có input, hợp lệ)
```

`COMPLETED_EMPTY` chỉ hợp lệ khi job đã kiểm tra nguồn input, xác nhận không có dữ liệu cần xử lý và commit trạng thái của cửa sổ đó. Nó khác với `NO_INPUT_CHECKED`, `INPUT_UNAVAILABLE` hoặc `RUN_STALLED`. Không gộp mọi trạng thái zero-record vào thành công nếu không biết nguồn dữ liệu có hoạt động hay không.

## 3. Các tín hiệu nên xuất ra

Không cần một metric duy nhất cho mọi loại job. Một bộ tín hiệu tối thiểu có thể gồm:

| Metric/tín hiệu | Loại | Ý nghĩa và cách dùng |
|---|---|---|
| `job_last_attempt_timestamp_seconds` | Gauge timestamp | Lần thử gần nhất bắt đầu hoặc được ghi nhận |
| `job_last_success_timestamp_seconds` | Gauge timestamp | Lần chạy thành công gần nhất sau commit |
| `job_last_progress_timestamp_seconds` | Gauge timestamp | Thời điểm gần nhất có tiến độ thực chất, ví dụ checkpoint tiến lên |
| `job_run_duration_seconds` | Histogram (hoặc gauge riêng cho run đang chạy) | Phân bố thời gian các run đã hoàn tất; gauge riêng có thể đo thời lượng run hiện tại |
| `job_runs_total{result=...}` | Counter | Số run theo kết quả success, failed hoặc empty |
| `job_records_processed_total` | Counter | Số bản ghi đã xử lý; cần diễn giải cùng input và cửa sổ |
| `job_checkpoint_timestamp_seconds` | Gauge timestamp | Thời điểm dữ liệu/checkpoint đã commit tới |
| `pipeline_output_watermark_timestamp_seconds` | Gauge timestamp | Event-time hoặc business-time đã hoàn tất an toàn ở output |
| `pipeline_input_lag_seconds` | Gauge | Độ trễ input so với thời gian kỳ vọng hoặc watermark nguồn |
| `consumer_group_lag_messages` | Gauge | Số message đang chờ consumer xử lý |
| `job_expected_next_run_timestamp_seconds` | Gauge timestamp | Thời điểm lần chạy tiếp theo được kỳ vọng |

Tên metric trên là quy ước minh họa, không phải metric chuẩn có sẵn trong mọi exporter. Hãy chọn tên và label nhất quán, ghi rõ đơn vị và chỉ cập nhật timestamp ở đúng ranh giới nghiệp vụ.

Không đưa `run_id`, request ID hoặc ID record có cardinality cao vào labels của Prometheus nếu không có nhu cầu được đánh giá kỹ. Dùng labels hữu hạn như `job`, `environment`, `pipeline`, `partition_group` hoặc `team`; chi tiết từng run nên ở log, trace hoặc hệ thống metadata.

## 4. Phân biệt process heartbeat và progress heartbeat

Một heartbeat có thể chỉ chứng minh event loop hoặc process vẫn hoạt động. Nếu thread xử lý chính bị kẹt nhưng thread health riêng vẫn gửi heartbeat, dashboard có thể xanh trong khi backlog không giảm.

Hãy phân biệt:

- **Process heartbeat:** cập nhật định kỳ khi process còn chạy.
- **Worker heartbeat:** cập nhật khi worker thread/consumer còn thực hiện vòng lặp.
- **Progress heartbeat:** cập nhật sau khi hoàn tất một đơn vị công việc có ý nghĩa, ví dụ commit một partition hoặc xử lý một batch.
- **Completion timestamp:** cập nhật sau khi toàn bộ run đạt completion contract.

Với job xử lý lâu, progress heartbeat giúp phân biệt “đang làm việc” với “đã bị kẹt”. Nhưng không nên cập nhật progress chỉ vì một vòng lặp rỗng hoặc log “still alive”. Chỉ cập nhật sau khi có tiến độ thực tế: offset commit tăng, partition hoàn tất, batch được ghi hoặc checkpoint được lưu.

Nếu job có thể xử lý một tác vụ đơn lẻ trong thời gian dài, định nghĩa progress phù hợp với từng giai đoạn. Ví dụ, job export lớn có thể cập nhật checkpoint theo file hoặc chunk; không yêu cầu mỗi giây phải có record mới.

## 5. Độ mới dữ liệu và freshness budget

Data freshness là khoảng cách giữa thời điểm dữ liệu được kỳ vọng có thể tiêu thụ và thời điểm dữ liệu thực tế đã sẵn sàng. Đừng nhầm thời điểm scrape metric với thời điểm dữ liệu nghiệp vụ được xử lý.

Một cách đo đơn giản:

\[
\text{Data age} = \text{Current time} - \text{Last successful data timestamp}
\]

Ví dụ, pipeline cập nhật bảng tổng hợp mỗi 15 phút. Nếu output watermark gần nhất là 10:00 và hiện tại là 10:28, data age là 28 phút. Nếu hợp đồng dữ liệu yêu cầu freshness dưới 20 phút, pipeline đã vượt budget dù worker vẫn chạy.

**Freshness budget** cần tính đến:

- Tần suất job hoặc lịch cập nhật nguồn.
- Thời gian chạy bình thường và biến động theo tải.
- Độ trễ ingest, queue và xử lý downstream.
- Cho phép dữ liệu đến muộn (late-arriving data) bao lâu.
- Thời gian retry trước khi xem là thất bại.
- Thời gian đội vận hành cần để phản ứng.
- SLO/SLI của consumer hoặc sản phẩm phụ thuộc dữ liệu.

Không dùng một ngưỡng tuổi dữ liệu chung cho mọi pipeline. Dashboard phân tích nội bộ có thể chấp nhận dữ liệu trễ một giờ; fraud detection hoặc inventory realtime có thể cần vài phút hoặc ít hơn.

## 6. Event time, processing time và watermark

Pipeline dữ liệu thường có ít nhất hai mốc thời gian:

- **Event time:** thời điểm sự kiện xảy ra ở nguồn.
- **Processing time:** thời điểm pipeline nhận hoặc xử lý sự kiện.

Một event có thể xảy ra lúc 09:00 nhưng tới pipeline lúc 09:20. Nếu chỉ nhìn thời gian xử lý gần nhất, hệ thống có thể nghĩ dữ liệu mới; nhưng event-time vẫn bị trễ 20 phút. Ngược lại, dữ liệu có event-time cũ có thể được replay hợp lệ trong quá trình backfill.

**Watermark** biểu thị tiến độ event-time mà pipeline tin rằng đã xử lý đủ an toàn theo quy tắc lateness của nó. Watermark không nhất thiết là timestamp lớn nhất đã nhìn thấy. Một event có timestamp rất mới nhưng các event trước đó còn thiếu có thể không cho phép watermark tiến lên.

Khi thiết kế freshness alert, xác định metric timestamp đang biểu diễn:

- thời điểm record cuối cùng được ingest;
- thời điểm record cuối cùng được xử lý;
- checkpoint/offset đã commit;
- hay watermark event-time đã hoàn tất.

Các ý nghĩa này không thay thế lẫn nhau. Nếu SLO của consumer nói “báo cáo phải đầy đủ tới 10:00”, watermark đã hoàn tất có thể phù hợp hơn timestamp của record cuối cùng được nhận.

## 7. Cảnh báo job scheduled bị trễ hoặc không hoàn tất

Với job chạy theo lịch, tín hiệu trọng tâm là lần hoàn tất thành công gần nhất và lần chạy tiếp theo được kỳ vọng. Một ví dụ job đối soát chạy mỗi giờ, cần tối đa 15 phút để hoàn tất:

```promql
time() - job_last_success_timestamp_seconds{job="orders-reconciliation", environment="production"} > 4500
```

Điều kiện này phát hiện lần thành công gần nhất đã cũ hơn 4.500 giây (75 phút). Ngưỡng ví dụ bao gồm một chu kỳ một giờ và 15 phút grace. Rule thực tế cần chọn ngưỡng theo lịch, runtime bình thường, retry policy và SLA dữ liệu.

Ví dụ alert rule:

```yaml
groups:
  - name: background-job-freshness
    rules:
      - alert: OrdersReconciliationSuccessStale
        expr: |
          time() - job_last_success_timestamp_seconds{
            job="orders-reconciliation",
            environment="production"
          } > 4500
        for: 5m
        labels:
          severity: page
          team: data-platform
        annotations:
          summary: "Orders reconciliation has not completed successfully on time"
          description: "Last successful committed run is older than 75 minutes. Check scheduler, run status, input availability and output commit."
```

Nếu metric được xuất theo từng shard hoặc partition, đừng lấy `max` trên toàn bộ shard rồi vô tình che một shard bị kẹt. Giữ label partition cần thiết hoặc so sánh với inventory partition kỳ vọng. Nếu chỉ có một timestamp tổng thể cho job, hãy bảo đảm nó chỉ được cập nhật sau khi tất cả phần bắt buộc đã hoàn tất.

### 7.1. Phát hiện metric completion biến mất

Nếu job bắt buộc phải có metric last success, có thể phát hiện metric không tồn tại:

```promql
absent(job_last_success_timestamp_seconds{
  job="orders-reconciliation",
  environment="production"
})
```

`absent()` phát hiện không còn series nào khớp selector. Nếu job có nhiều shard, truy vấn này chỉ phát hiện khi toàn bộ series biến mất; một shard biến mất trong khi các shard khác vẫn tồn tại cần inventory kỳ vọng và phép so sánh riêng. Cũng cần phân biệt metric chưa từng được khởi tạo với exporter/scrape bị lỗi.

## 8. Cảnh báo pipeline đang chạy nhưng watermark không tiến

Với pipeline streaming hoặc xử lý liên tục, last successful run có thể không phù hợp vì không có khái niệm một run kết thúc. Thay vào đó, theo dõi watermark, checkpoint, consumer lag và progress timestamp.

Ví dụ freshness alert:

```promql
time() - pipeline_output_watermark_timestamp_seconds{
  pipeline="events-enrichment",
  environment="production"
} > 900
```

Điều kiện này phát hiện output watermark cũ hơn 15 phút. Nó có ý nghĩa khi pipeline được kỳ vọng liên tục tiến watermark; nếu nguồn không có event mới hoặc pipeline có lịch ngừng hoạt động, cần dùng lịch hoạt động và source heartbeat để tránh cảnh báo sai.

Ví dụ phát hiện có input nhưng không có tiến độ xử lý:

```promql
(
  increase(pipeline_input_records_total{pipeline="events-enrichment"}[15m]) > 0
)
and on (pipeline, environment)
(
  increase(pipeline_output_records_total{pipeline="events-enrichment"}[15m]) == 0
)
```

Điều kiện này chỉ là ví dụ và giả định hai counter có cùng labels `pipeline`, `environment`. Nó phát hiện input tăng nhưng output không tăng trong 15 phút. Nếu pipeline lọc bỏ record hợp lệ, cần metric theo số record đã đánh giá hoặc trạng thái hoàn tất, không thể kết luận job bị kẹt chỉ từ output count.

Với consumer, theo dõi lag và tốc độ giảm lag:

```promql
consumer_group_lag_messages{group="billing-enricher"} > 10000
```

Lag cao có thể bình thường trong một đợt burst nếu tốc độ xử lý đang bắt kịp. Kết hợp lag với lag age, input rate, processing rate và deadline dữ liệu để xác định nguy cơ thực tế.

## 9. Phân biệt không có input hợp lệ với pipeline bị kẹt

Không có output mới không luôn luôn là lỗi. Có thể nguồn không có sự kiện, lịch nghỉ, batch window chưa đến hoặc pipeline đã hoàn tất một cửa sổ rỗng hợp lệ. Cũng có thể input bị mất, source connector hỏng hoặc consumer bị kẹt.

| Quan sát | Diễn giải có thể | Kiểm tra tiếp |
|---|---|---|
| Process sống, input rate bằng 0, source heartbeat mới | Có thể không có dữ liệu mới hợp lệ | Lịch nguồn, expected activity và trạng thái source |
| Process sống, input rate tăng, output/checkpoint không tiến | Có thể job bị kẹt hoặc downstream lỗi | Worker progress, retry, exception, DB/write latency và checkpoint commit |
| Process sống, input rate bằng 0, source heartbeat cũ | Có thể source/connector bị dừng | Source health, ingestion lag và kết nối upstream |
| Run kết thúc với zero records và trạng thái `COMPLETED_EMPTY` | Có thể là lần chạy rỗng hợp lệ | Xác nhận source window đã kiểm tra đầy đủ và manifest/checkpoint đã commit |
| Last success mới nhưng output watermark cũ | Run có thể thành công kỹ thuật nhưng chưa cập nhật dữ liệu mục tiêu | Output commit, partition, watermark logic và downstream publish |
| Scrape `up=0` hoặc metric biến mất | Có vấn đề quan sát/telemetry | Exporter, service discovery, scrape config và datasource |

Thiết kế metric để phân biệt `no_input`, `completed_empty`, `input_unavailable`, `processing_stalled` và `completed_success`. Không dùng `records_processed == 0` làm điều kiện duy nhất để page.

## 10. Cảnh báo run duration và tiến độ bị kẹt

Job có thể đang chạy lâu hơn bình thường nhưng vẫn tiến triển. Theo dõi thời lượng run và progress timestamp để phân biệt xử lý chậm với đứng hoàn toàn.

Ví dụ duration histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(job_run_duration_seconds_bucket{job="daily-warehouse-load"}[7d])
  )
)
```

Đây là ví dụ nếu instrumentation xuất histogram theo quy ước Prometheus. Với job chỉ chạy một lần mỗi ngày, cửa sổ `[7d]` có thể có ít mẫu; hãy cân nhắc số lần chạy, lịch và cách tổng hợp phù hợp. Không áp dụng phân vị từ quá ít lần chạy như thể nó là baseline ổn định.

Phát hiện progress không cập nhật trong khi backlog còn:

```promql
(
  time() - job_last_progress_timestamp_seconds{
    job="inventory-rebuild",
    environment="production"
  } > 600
)
and on (job, environment)
(
  job_pending_items{job="inventory-rebuild", environment="production"} > 0
)
```

Điều kiện này phát hiện progress timestamp cũ hơn 10 phút khi vẫn còn item chờ. Nếu job có bước xử lý hợp lệ kéo dài hơn 10 phút mà không có checkpoint trung gian, cần chọn timeout phù hợp hoặc instrument progress theo giai đoạn. Đừng cập nhật progress giả chỉ để tránh alert.

## 11. Freshness SLO và tác động downstream

Độ mới dữ liệu thường là một phần của hợp đồng dịch vụ với consumer. Có thể định nghĩa SLI như:

- Tỷ lệ cửa sổ dữ liệu được publish trước deadline.
- Phần trăm thời gian watermark không cũ hơn freshness target.
- Tỷ lệ batch hoàn tất và commit đúng lịch.
- Tỷ lệ partition có checkpoint trong giới hạn lag.
- Thời gian từ event time tới lúc dữ liệu sẵn sàng cho consumer.

Ví dụ, dashboard vận hành yêu cầu dữ liệu không cũ hơn 30 phút trong 99% thời gian mỗi tháng. SLI cần đo tuổi dữ liệu thực tế từ watermark hoặc timestamp output đã commit, không phải thời điểm exporter scrape metric. Alert có thể cảnh báo khi freshness budget bị tiêu thụ nhanh hoặc khi dự báo vượt target trước lần cập nhật tiếp theo.

Hãy xác định consumer nào chịu ảnh hưởng. Một bảng staging chậm có thể chỉ cần ticket; dữ liệu fraud detection hoặc billing dùng để quyết định giao dịch có thể cần page sớm hơn. Nếu pipeline có nhiều consumer, ưu tiên theo mức độ quan trọng và deadline của từng consumer.

## 12. Thiết kế alert theo cấp độ

| Điều kiện | Phản ứng gợi ý | Vì sao |
|---|---|---|
| Process/target không scrape được | Alert telemetry hoặc worker unavailable | Mất khả năng quan sát hoặc worker biến mất |
| Job chưa tới lịch chạy hoặc vẫn trong runtime bình thường | Không page | Chưa vi phạm completion contract |
| Last success sắp vượt freshness budget | Warning/ticket tới owner | Còn thời gian kiểm tra scheduler, input và capacity |
| Last success quá hạn hoặc watermark vượt freshness SLO | Page theo mức quan trọng của consumer | Dữ liệu đã cũ hơn cam kết |
| Input có nhưng progress/checkpoint không tăng và backlog age tăng | Page hoặc incident | Bằng chứng pipeline bị kẹt và tác động đang tới gần |
| Run failed nhưng retry tự phục hồi trước deadline | Theo dõi hoặc warning | Chưa nhất thiết vi phạm SLO |
| Nhiều partition mất tiến độ hoặc consumer quan trọng không có dữ liệu | Incident | Phạm vi tác động lớn hoặc cần phối hợp nhiều đội |

Severity phải theo ma trận tổ chức và SLO của consumer. Cảnh báo cần nêu rõ freshness budget còn lại, lần thành công gần nhất, watermark hiện tại và hành động đầu tiên.

## 13. Quy trình triage cho job nền và pipeline dữ liệu

Khi alert freshness hoặc completion firing:

1. **Xác định hợp đồng:** job chạy theo lịch hay liên tục; chu kỳ, deadline và freshness budget là bao nhiêu?
2. **Xem trạng thái run:** last attempt, last success, run ID, duration, result và thời điểm bắt đầu.
3. **Kiểm tra tiến độ:** progress heartbeat, checkpoint, offset commit, partition và watermark có tăng không?
4. **Kiểm tra nguồn input:** source heartbeat, input rate, ingestion lag và cửa sổ dữ liệu có input hợp lệ không?
5. **Kiểm tra backlog:** queue depth, lag messages, lag age, tốc độ enqueue/dequeue và retry.
6. **Kiểm tra output:** output partition/manifest đã commit chưa, record count hoặc quality check có đạt không?
7. **Khoanh vùng:** một shard/partition hay toàn pipeline; một source hay nhiều source; một consumer hay nhiều consumer?
8. **Kiểm tra lỗi phụ thuộc:** database, object storage, broker, schema registry, credential, quota và network.
9. **Chọn hành động:** retry, replay, backfill, tăng capacity hoặc failover chỉ theo runbook và điều kiện đã phê duyệt.
10. **Xác nhận phục hồi:** completion timestamp, watermark, checkpoint, freshness và downstream consumer đều trở lại mục tiêu.

Nếu dữ liệu đang trễ nhưng pipeline đã bắt đầu backfill, giữ incident/ticket theo dõi cho tới khi watermark bắt kịp và consumer xác nhận dữ liệu sử dụng được. Không đóng chỉ vì process đã khởi động lại.

## 14. Các hành động cần kiểm soát

Một số hành động với job nền có thể gây trùng dữ liệu hoặc mất checkpoint nếu thực hiện sai:

- **Retry:** xác nhận thao tác idempotent hoặc có deduplication key; biết retry có thể tạo side effect nào.
- **Replay/backfill:** xác định time range, partition, output overwrite/append và cách tránh duplicate.
- **Reset offset/checkpoint:** cần phê duyệt và ghi lại giá trị trước/sau; không reset chỉ để làm lag về 0.
- **Tăng concurrency:** kiểm tra capacity downstream, rate limit và lock contention trước khi tăng worker.
- **Skip/mark complete:** chỉ dùng khi có quyết định nghiệp vụ và bằng chứng dữ liệu không cần xử lý.
- **Xóa queue hoặc output:** không dùng như bước triage; có thể làm mất dữ liệu hoặc phá vỡ khả năng đối soát.

Runbook phải nêu điều kiện tiên quyết, quyền cần có, phạm vi tác động, cách rollback và tiêu chí xác nhận sau hành động. Nếu người trực không có quyền hoặc chưa hiểu tác động, chuyển cấp cho owner dữ liệu/job.

## 15. Kiểm thử tín hiệu hoàn tất và freshness

Kiểm thử phải bao phủ cả các trạng thái hợp lệ và lỗi:

| Kịch bản | Tín hiệu mong đợi | Kết quả cảnh báo |
|---|---|---|
| Job chạy đúng lịch, output commit thành công | Last success và checkpoint cập nhật sau commit | Không firing hoặc resolve |
| Job thành công với zero input hợp lệ | `COMPLETED_EMPTY`, manifest/checkpoint được commit | Không page chỉ vì record count bằng 0 |
| Process còn sống nhưng worker bị kẹt | Process heartbeat mới, progress timestamp cũ, backlog còn | Alert stalled/progress stale |
| Scheduler không khởi chạy job | Last success quá cũ hoặc expected run quá hạn | Alert missed/late run |
| Job chạy nhưng output commit thất bại | Attempt mới, success timestamp không cập nhật | Alert failure/stale completion |
| Input connector dừng | Source heartbeat cũ, input rate bằng 0 | Alert source freshness/telemetry |
| Input tăng nhưng output không tiến | Input counter tăng, output/checkpoint đứng | Alert processing stalled |
| Event đến muộn hợp lệ | Processing time mới, event-time/watermark còn trễ | Theo chính sách lateness, không báo sai |
| Backfill đang chạy | Run progress và watermark tiến theo kế hoạch | Theo dõi tiến độ, không coi là job treo |
| Dữ liệu trở lại đúng hạn | Watermark và output freshness bắt kịp | Alert resolve sau điều kiện ổn định |

Thử cả tình huống một partition bị kẹt trong khi các partition khác vẫn tiến. Kiểm tra phép tổng hợp không che shard lỗi. Dùng staging hoặc dữ liệu thử; không cố ý reset offset hoặc làm hỏng production để tạo tình huống test.

## 16. Những lỗi thường gặp

- **Chỉ kiểm tra process hoặc `up`:** worker sống nhưng không tiến triển. Theo dõi progress và completion timestamp.
- **Cập nhật last success trước khi commit:** alert báo xanh dù output chưa bền vững. Cập nhật sau commit boundary.
- **Coi zero records là lỗi:** batch rỗng hợp lệ tạo false positive. Ghi rõ `COMPLETED_EMPTY` và kiểm tra input window.
- **Coi zero records là thành công trong mọi trường hợp:** source connector có thể đã chết. Đối chiếu source heartbeat và expected activity.
- **Dùng scrape timestamp làm data freshness:** exporter mới nhưng dữ liệu nghiệp vụ cũ. Theo dõi timestamp/watermark của dữ liệu.
- **Dùng timestamp record cuối cùng thay watermark:** một event mới có thể che các khoảng dữ liệu còn thiếu. Hiểu semantics watermark và lateness.
- **Lấy max watermark trên mọi partition:** một partition bị kẹt bị che bởi partition khác. Giữ dimension partition kỳ vọng.
- **Alert chỉ theo run duration:** job lớn có thể chạy lâu hợp lệ. Đối chiếu progress, backlog và baseline theo loại run.
- **Retry vô hạn:** lỗi lặp tạo tải và che nguyên nhân. Có retry budget, backoff và escalation.
- **Đóng alert khi process restart:** restart không chứng minh dữ liệu đã bắt kịp. Xác nhận checkpoint, output và freshness.

## 17. Checklist trước khi đưa alert job/data vào production

- [ ] Đã định nghĩa completion contract và commit boundary.
- [ ] Có `last_success` được cập nhật sau khi output/checkpoint commit.
- [ ] Có progress heartbeat hoặc checkpoint cho job chạy lâu.
- [ ] Có source heartbeat/input signal để phân biệt không có dữ liệu với mất nguồn.
- [ ] Có watermark hoặc output freshness metric theo đúng semantics nghiệp vụ.
- [ ] Có lịch chạy, expected next run và grace period rõ ràng cho scheduled job.
- [ ] Có lag/backlog và age metric cho pipeline liên tục.
- [ ] Đã định nghĩa trạng thái hoàn tất rỗng hợp lệ.
- [ ] Không dùng scrape timestamp hoặc process liveness thay cho data freshness.
- [ ] Alert không lấy max tổng thể để che partition/shard bị kẹt.
- [ ] Freshness budget phản ánh SLA/SLO của consumer và thời gian phản ứng.
- [ ] Runbook có nhánh retry/replay/backfill và kiểm soát idempotency/checkpoint.
- [ ] Đã thử job treo, job fail, empty batch, source mất, watermark đứng và phục hồi.

### Bài tập vận dụng

Một pipeline `daily-sales-summary` chạy mỗi giờ. Worker process vẫn sống và Prometheus `up` bằng 1. Lần chạy gần nhất bắt đầu 40 phút trước, nhưng `job_last_success_timestamp_seconds` đã cũ 95 phút. Input counter tăng trong 20 phút gần nhất; output counter không tăng. Watermark đầu ra đứng ở 08:00 dù hiện tại đã 09:35. Job có thể hoàn tất một batch rỗng nếu source xác nhận không có event, nhưng source heartbeat hiện vẫn mới.

Hãy trả lời:

1. Vì sao `up=1` không đủ để kết luận pipeline khỏe?
2. Những tín hiệu nào cho thấy pipeline có input nhưng không tiến triển?
3. Cần kiểm tra những thành phần nào trước khi retry hoặc restart worker?
4. Tín hiệu nào phải được cập nhật sau khi khắc phục để chứng minh dữ liệu đã sẵn sàng?

**Gợi ý đáp án:** `up=1` chỉ xác nhận target scrape được. Last success đã cũ, input counter tăng nhưng output không tăng và watermark đứng cho thấy pipeline có khả năng bị kẹt hoặc không commit. Kiểm tra run state/ID, progress timestamp, checkpoint/offset, lỗi worker, retry, downstream storage, schema và partition trước khi retry. Xác nhận output đã commit, checkpoint tiến, watermark bắt kịp freshness target và consumer đọc được dữ liệu. Nếu không có input, phải có source heartbeat mới và trạng thái `COMPLETED_EMPTY` đã commit; nhưng tình huống này có input tăng nên không thể giải thích bằng batch rỗng.

## Kết luận

Process còn sống chỉ là một tín hiệu liveness. Cảnh báo job nền cần theo dõi lần hoàn tất thành công sau commit, tiến độ thực chất, checkpoint, watermark, input/output lag và tuổi dữ liệu mà consumer sử dụng. Định nghĩa rõ empty-run để không báo sai khi không có dữ liệu hợp lệ; đồng thời phát hiện trường hợp process vẫn khỏe nhưng pipeline không tiến. Kết hợp freshness budget với SLO, kiểm thử từng trạng thái và xác nhận output đã sẵn sàng trước khi đóng sự cố.
