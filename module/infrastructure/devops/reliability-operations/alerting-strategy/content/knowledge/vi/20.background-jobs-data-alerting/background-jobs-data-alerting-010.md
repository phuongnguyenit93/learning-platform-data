# Xử lý cảnh báo phụ thuộc giữa nhiều bước của luồng xử lý

Trong chương **Dữ liệu và tác vụ nền** của `DEVOPS_ALERTING_STRATEGY`, bài học này tập trung vào cách thiết kế cảnh báo khi một workflow gồm nhiều bước có quan hệ phụ thuộc. Một tác vụ nền có thể đi qua các bước nhận dữ liệu, kiểm tra, làm giàu, biến đổi và xuất bản. Một bước lỗi có thể khiến nhiều bước phía sau chờ, bị bỏ qua hoặc hết hạn. Nếu mỗi bước phát một cảnh báo riêng, đội trực dễ nhận hàng chục thông báo cho cùng một nguyên nhân. Nếu chỉ theo dõi bước cuối, đội trực lại có thể phát hiện quá muộn và khó tìm ra điểm bắt đầu của sự cố.

Mục tiêu của cảnh báo phụ thuộc là giúp người trực trả lời được bốn câu hỏi: bước nào thực sự gặp lỗi, những bước nào chỉ bị ảnh hưởng dây chuyền, luồng nghiệp vụ hoặc dữ liệu nào có nguy cơ trễ, và đội nào có khả năng khắc phục nguyên nhân. Cảnh báo phải thể hiện cả quan hệ kỹ thuật trong workflow lẫn tác động tới người dùng hoặc cam kết dữ liệu.

## Mục tiêu học tập

Sau bài học, người vận hành có thể:

- Mô hình hóa workflow thành đồ thị phụ thuộc và phân biệt lỗi gốc với trạng thái bị chặn dây chuyền.
- Theo dõi quan hệ giữa bước tuần tự, nhánh song song, điểm hội tụ và dependency bên ngoài.
- Thiết kế telemetry để liên kết workflow run, stage, dependency, lần retry và dữ liệu bị ảnh hưởng.
- Chọn điều kiện cảnh báo dựa trên deadline, data freshness, SLO và thời gian chờ phụ thuộc.
- Dùng grouping và inhibition để gộp triệu chứng trùng lặp mà vẫn giữ cảnh báo tác động nghiệp vụ.
- Định tuyến cảnh báo tới đúng đội sở hữu workflow, stage hoặc dependency dùng chung.
- Viết runbook và kiểm thử đường truyền cảnh báo với lỗi gốc, lỗi dây chuyền, retry, phục hồi và trường hợp không cần page.

## 1. Mô hình hóa workflow và quan hệ phụ thuộc

### Workflow là một đồ thị có hướng

Một workflow nhiều bước nên được mô tả như một đồ thị có hướng không chu trình (DAG) nếu các bước không có vòng lặp. Mỗi node đại diện cho một stage hoặc một nhóm công việc; mỗi cạnh biểu thị điều kiện để bước sau được phép bắt đầu. Bộ điều phối (scheduler/orchestrator) quản lý trạng thái và quyết định bước nào sẵn sàng chạy.

Ví dụ một pipeline dữ liệu:

```mermaid
flowchart LR
    A[Nhận dữ liệu] --> B[Kiểm tra schema]
    B --> C[Làm giàu dữ liệu]
    C --> D[Tổng hợp]
    D --> E[Xuất bản]
    B --> F[Phân tích chất lượng]
    F --> E
```

Ở ví dụ này, bước xuất bản chỉ sẵn sàng khi cả tổng hợp và phân tích chất lượng hoàn tất. Nếu bước kiểm tra schema lỗi, các bước làm giàu, tổng hợp và xuất bản có thể chuyển sang trạng thái `BLOCKED` hoặc `SKIPPED`. Chúng chưa thực sự chạy và không phải là các lỗi thực thi độc lập.

### Các kiểu phụ thuộc cần nhận diện

| Kiểu phụ thuộc | Ý nghĩa | Hệ quả khi dependency không sẵn sàng |
|---|---|---|
| Tuần tự (linear) | Bước B chỉ chạy sau khi A thành công | B chờ hoặc bị chặn nếu A lỗi |
| Song song (fan-out) | Một bước tạo nhiều nhánh độc lập | Một nhánh lỗi có thể không ảnh hưởng các nhánh khác |
| Hội tụ (fan-in) | Bước tiếp theo cần kết quả từ nhiều nhánh | Một nhánh chậm có thể giữ toàn bộ điểm hội tụ chờ |
| Bắt buộc (hard dependency) | Thiếu kết quả thì không thể tiếp tục đúng nghiệp vụ | Luồng phải dừng, chờ hoặc thất bại theo chính sách |
| Tùy chọn (soft dependency) | Có thể tiếp tục với fallback hoặc dữ liệu thiếu được chấp nhận | Chỉ cảnh báo nếu chất lượng hoặc cam kết đầu ra bị ảnh hưởng |
| Dependency bên ngoài | API, database, object storage, message broker hoặc dịch vụ khác | Nhiều workflow có thể cùng bị ảnh hưởng |

Không phải mọi cạnh đều có cùng ý nghĩa. Một nhánh báo cáo phụ có thể là tùy chọn, trong khi bước xác thực quyền hoặc kiểm tra tính toàn vẹn có thể là bắt buộc. Cần ghi rõ điều kiện hoàn tất, timeout, fallback và cách xử lý khi mỗi loại dependency lỗi.

### Trạng thái bước và trạng thái workflow

Hãy dùng một tập trạng thái rõ ràng và nhất quán. Một mô hình tham khảo:

| Trạng thái | Diễn giải | Có nên tạo cảnh báo lỗi thực thi? |
|---|---|---|
| `PENDING` | Đang chờ điều kiện hoặc lịch chạy | Không, trừ khi chờ quá lâu |
| `READY` | Đã đủ điều kiện để chạy | Không |
| `RUNNING` | Đang thực thi | Không, trừ khi vượt thời gian dự kiến |
| `SUCCEEDED` | Hoàn tất thành công | Không |
| `RETRYING` | Đang thử lại sau lỗi tạm thời | Theo dõi; cảnh báo khi retry kéo dài hoặc có nguy cơ trễ SLA |
| `FAILED` | Bước thực sự thất bại sau chính sách retry | Có, tùy mức độ ảnh hưởng |
| `BLOCKED` | Không thể chạy vì dependency chưa hoàn tất hoặc lỗi | Thường là triệu chứng; liên kết tới nguyên nhân gốc |
| `SKIPPED` | Được bỏ qua theo điều kiện workflow | Không nếu đúng thiết kế |
| `PARTIAL` | Chỉ một phần partition hoặc nhánh hoàn tất | Đánh giá theo chính sách partial success |
| `CANCELLED` | Bị hủy bởi người dùng hoặc bộ điều phối | Chỉ cảnh báo nếu việc hủy trái kỳ vọng |

Trạng thái `BLOCKED` không tự nói lên nguyên nhân. Nó có thể xuất phát từ một stage trước đó bị lỗi, một dependency ngoài hệ thống không phản hồi, một điều kiện dữ liệu chưa đạt hoặc một lịch chạy chưa tới. Alert cần có `blocked_reason` hoặc quan hệ tham chiếu đến node gây chặn để phân biệt các trường hợp này.

## 2. Phân biệt lỗi gốc, triệu chứng và tác động

### Ba lớp thông tin trong một sự cố

Khi nhiều bước cùng phát cảnh báo, hãy tách ba lớp:

1. **Nguyên nhân gốc (root cause):** thành phần hoặc điều kiện đầu tiên khiến workflow không thể tiếp tục, ví dụ object storage mất kết nối, schema registry không truy cập được, một stage xử lý ném lỗi hoặc cấu hình credential hết hạn.
2. **Triệu chứng dây chuyền (downstream symptom):** các stage phía sau bị `BLOCKED`, hàng đợi chờ tăng, số lần retry tăng hoặc bước hội tụ không thể chạy.
3. **Tác động (business/data impact):** dữ liệu chưa được xuất bản, báo cáo chậm, watermark không tiến lên, đơn hàng chưa được đối soát hoặc cam kết freshness sắp bị vi phạm.

Một sự cố có thể có một nguyên nhân gốc nhưng nhiều tác động. Cũng có thể có nhiều nguyên nhân độc lập cùng lúc, ví dụ hai nhánh song song gặp lỗi ở hai dependency khác nhau. Không nên ép mọi cảnh báo trong một workflow vào một root cause duy nhất nếu bằng chứng cho thấy có nhiều sự cố.

### Cách xác định nguyên nhân gốc

Khi nhận một nhóm cảnh báo, thực hiện lần lượt:

1. Tìm stage đầu tiên chuyển sang `FAILED`, hoặc dependency đầu tiên vượt ngưỡng lỗi/timeout trong khoảng thời gian sự cố bắt đầu.
2. Đối chiếu thời điểm bắt đầu, thời điểm retry, trạng thái dependency và trace của một lần chạy đại diện. Dùng đồng hồ đã đồng bộ và lưu timestamp theo UTC để tránh nhầm thứ tự sự kiện.
3. Kiểm tra cạnh phụ thuộc: stage đang chờ node nào, điều kiện nào chưa thỏa, có fallback hay không, và timeout được tính từ thời điểm nào.
4. Xác nhận stage phía sau có thực sự chạy hay chỉ bị scheduler đánh dấu `BLOCKED`. Nếu chưa chạy, không gán lỗi thực thi cho stage đó.
5. Kiểm tra xem một dependency dùng chung có làm nhiều workflow khác nhau cùng lỗi trong cùng thời điểm hay không.
6. Ghi nhận độ chắc chắn. Nếu chưa xác định được root cause, dùng nhãn `unknown` hoặc `suspected` và tiếp tục điều tra; không gắn nguyên nhân suy đoán thành sự thật.

Đừng chỉ chọn cảnh báo có timestamp sớm nhất làm nguyên nhân gốc. Đồng hồ giữa các máy có thể lệch, metric có thể được scrape trễ, và một stage có thể chỉ phát hiện muộn lỗi đã tồn tại từ trước. Trace, event của scheduler và trạng thái dependency giúp kiểm chứng thứ tự thực tế.

### Ví dụ: một lỗi tạo ra nhiều cảnh báo

Pipeline `daily-customer-data` gồm `extract → validate → enrich → aggregate → publish`. Object storage không truy cập được khiến `extract` hết retry và chuyển `FAILED`. Bốn lần chạy tiếp theo bị scheduler đánh dấu `BLOCKED` vì thiếu dữ liệu đầu vào. Bước `publish` chưa chạy nên không có lỗi thực thi ở bước này. Cảnh báo cần chỉ ra object storage hoặc `extract` là điểm lỗi trực tiếp, các bước sau là tác động phụ thuộc, và thời điểm dữ liệu sẽ vượt freshness objective là 06:00 UTC.

Nếu hệ thống gửi năm page riêng cho `extract`, `validate`, `enrich`, `aggregate` và `publish`, người trực phải tự ghép các mảnh thông tin. Nếu chỉ gửi một cảnh báo `workflow failed` mà không nêu stage đầu tiên lỗi, người trực phải tự tìm trong log. Một alert tốt sẽ tóm tắt root cause, danh sách stage bị chặn và tác động tới deadline trong cùng ngữ cảnh.

## 3. Thiết kế dữ liệu quan sát cho dependency

### Sự kiện workflow và stage

Mỗi lần chạy nên có một định danh tương quan xuyên suốt. Sự kiện bắt đầu/kết thúc của workflow và từng stage cần chứa các trường phù hợp:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `workflow` | `daily-customer-data` | Tên workflow ổn định |
| `run_id` | `run-2026-12-01-001` | Định danh một lần chạy trong log/trace |
| `stage` | `enrich` | Stage phát sự kiện |
| `attempt` | `2` | Lần thử thực thi |
| `status` | `FAILED`, `BLOCKED` | Trạng thái hiện tại |
| `dependency` | `customer-profile-api` | Dependency đang được chờ hoặc gọi |
| `dependency_type` | `hard`, `soft`, `external` | Ý nghĩa quan hệ phụ thuộc |
| `blocked_by_stage` | `extract` | Stage gây chặn trực tiếp, nếu có |
| `root_cause_ref` | mã tham chiếu sự cố | Liên kết triệu chứng với nguyên nhân đã xác nhận |
| `scheduled_at` | timestamp UTC | Mốc lịch dự kiến |
| `deadline_at` | timestamp UTC | Hạn hoàn thành nghiệp vụ |
| `started_at`, `finished_at` | timestamp UTC | Tính thời gian chờ và xử lý |
| `partition` | `region=apac` | Phạm vi dữ liệu bị ảnh hưởng; giữ trong log/trace nếu cardinality cao |

Không nhất thiết mọi trường đều phải trở thành metric label. `run_id`, `root_cause_ref`, partition key và ID khách hàng thường có cardinality cao; hãy giữ chúng trong log hoặc trace có kiểm soát truy cập. Metric chỉ nên dùng các chiều có tập giá trị hữu hạn như workflow, stage, environment, region, dependency class, status class và reason code.

### Metric nên có

Một bộ metric tối thiểu có thể bao gồm:

- `background_workflow_runs_total{workflow,status}`: số lần chạy theo trạng thái cuối.
- `background_step_attempts_total{workflow,stage,result}`: số lần thử từng bước theo kết quả.
- `background_step_duration_seconds{workflow,stage}`: histogram thời gian thực thi stage.
- `background_dependency_wait_seconds{workflow,stage,dependency}`: thời gian chờ dependency.
- `background_blocked_steps{workflow,stage,blocked_reason}`: số stage đang bị chặn.
- `background_queue_depth{queue,workflow}` và `background_oldest_pending_timestamp_seconds{queue,workflow}`: độ sâu và tuổi công việc chờ.
- `background_workflow_deadline_misses_total{workflow}`: số lần lỡ deadline.
- `background_data_freshness_lag_seconds{dataset}`: độ trễ dữ liệu so với mốc cần có.
- `background_retry_exhausted_total{workflow,stage,reason}`: số stage hết chính sách retry.
- `background_dlq_messages{queue,reason}`: số thông điệp trong dead-letter queue.

Đặt tên và kiểu metric phù hợp với hệ thống đang dùng. Counter nên tăng đơn điệu và reset theo vòng đời process; gauge thể hiện trạng thái hiện tại; histogram dùng để quan sát phân phối độ trễ thay vì chỉ lấy trung bình.

### Log và trace phải thể hiện cạnh phụ thuộc

Log nên ghi sự kiện rõ ràng như `dependency_wait_started`, `dependency_wait_timeout`, `stage_blocked`, `retry_scheduled`, `stage_unblocked` và `workflow_deadline_at_risk`. Với trace phân tán, tạo span cho workflow và từng stage; span gọi dependency là child span hoặc liên kết bằng trace context phù hợp. Gắn `workflow`, `stage`, `dependency`, `attempt` và `blocked_reason` để người trực chuyển từ alert tới trace của một run cụ thể.

Nếu một stage chờ kết quả từ nhiều nhánh, hãy ghi danh sách dependency chưa hoàn tất hoặc phát event riêng cho từng cạnh. Một trường `waiting=true` không đủ để biết đang chờ nhánh nào. Khi dùng message broker, truyền trace context qua message header và ghi correlation ID để nối producer, queue và consumer.

Không ghi payload dữ liệu nhạy cảm, token, credential hoặc nội dung message đầy đủ vào alert. Chỉ đưa mã tham chiếu và liên kết tới nơi có quyền truy cập phù hợp.

## 4. Đặt SLI/SLO theo luồng và deadline

### Đo kết quả cuối cùng của workflow

Một stage có thể hoàn tất đúng thời gian trong khi toàn workflow vẫn trễ vì điểm hội tụ phải chờ một nhánh khác. Do đó, ngoài SLI từng stage, cần SLI ở cấp workflow hoặc sản phẩm dữ liệu:

- **Tỷ lệ workflow hoàn tất đúng hạn:** số lần chạy hợp lệ hoàn tất trước `deadline_at` chia cho số lần chạy đến hạn trong cùng kỳ.
- **Data freshness:** thời gian từ timestamp của dữ liệu nguồn hoặc watermark đến thời điểm dữ liệu sẵn sàng cho người tiêu dùng.
- **Workflow completion latency:** thời gian từ lịch chạy hoặc lúc nhận trigger đến lúc đầu ra được công bố.
- **Tỷ lệ partial success:** tỷ lệ lần chạy chỉ hoàn tất một phần partition/nhánh; xác định rõ partial có được chấp nhận hay không.
- **Dependency wait:** thời gian một stage chờ một dependency, dùng để phát hiện điểm nghẽn trước khi workflow lỡ deadline.

SLO phải nêu rõ đơn vị đo, cửa sổ thời gian, cách xử lý lần chạy bị hủy hợp lệ, ngày không có dữ liệu nguồn và trạng thái partial. Nếu workflow chạy mỗi giờ, đếm số lần chạy đúng hạn thường dễ hiểu hơn việc chỉ đo uptime của scheduler.

### Cảnh báo theo thời gian còn lại tới deadline

Không chờ workflow chuyển `FAILED` mới cảnh báo. Nếu deadline còn 10 phút nhưng stage bắt buộc dự kiến cần 20 phút, tác động đã có thể xảy ra dù chưa có lỗi cuối cùng.

Ước lượng rủi ro deadline bằng các thành phần:

- Thời gian còn lại đến deadline.
- Thời gian chờ dependency hiện tại và phân vị thời gian chờ lịch sử.
- Thời gian xử lý còn lại của các stage bắt buộc, gồm cả nhánh song song và thời gian tại điểm hội tụ.
- Số lần retry còn lại, backoff và thời gian timeout.
- Độ trễ queue, khả năng cấp worker và giới hạn concurrency.

Một phép ước lượng đơn giản là:

```text
estimated_finish_at = now + estimated_remaining_critical_path_duration
deadline_margin = deadline_at - estimated_finish_at
```

`critical_path` là chuỗi phụ thuộc có tổng thời gian còn lại dài nhất tới đầu ra bắt buộc. Với các nhánh song song, không cộng tất cả thời gian nhánh như thể chúng chạy tuần tự; thời điểm hoàn tất ở điểm hội tụ phụ thuộc vào nhánh chậm nhất. Dùng phân vị phù hợp, chẳng hạn p90 hoặc p95, thay vì chỉ dùng thời gian trung bình để ước lượng rủi ro.

Nếu `deadline_margin` nhỏ hơn thời gian cần thiết để can thiệp, phát cảnh báo sớm. Ngưỡng cụ thể phải dựa trên lịch sử, mức ưu tiên dữ liệu, thời gian phản hồi của đội trực và cam kết với người tiêu dùng.

### Tính SLO khi có dependency lỗi

Phân loại theo tác động và hợp đồng:

- Lỗi của dependency do đội mình vận hành vẫn có thể làm workflow vi phạm SLO; không loại khỏi SLI chỉ vì lỗi xảy ra ở một thành phần khác.
- Dependency của nhà cung cấp bên ngoài chỉ được loại trừ nếu hợp đồng SLO có quy định rõ, có thể đo được và được công bố cho người dùng.
- `BLOCKED` do một stage trước đó lỗi thường được tính vào kết quả workflow nếu làm lỡ deadline hoặc khiến đầu ra không sẵn sàng.
- `SKIPPED` theo quy tắc nghiệp vụ đã định trước không phải lỗi nếu đầu ra vẫn hợp lệ.
- `PARTIAL` chỉ được coi là thành công khi người tiêu dùng chấp nhận tập dữ liệu một phần và hợp đồng mô tả rõ điều đó.

Không dùng số lượng lỗi stage làm đại diện duy nhất cho SLO. Một workflow có thể có nhiều lần retry nhưng cuối cùng vẫn hoàn tất đúng hạn; ngược lại, một stage chậm kéo dài có thể làm nhiều workflow lỡ deadline dù không có lần thực thi nào báo `FAILED`.

## 5. Thiết kế cảnh báo phụ thuộc có thể hành động

### Cảnh báo theo lớp nguyên nhân

| Loại tín hiệu | Điều kiện gợi ý | Hành động mong đợi |
|---|---|---|
| Stage lỗi gốc | Stage bắt buộc hết retry hoặc phát lỗi không thể phục hồi | Điều tra stage và dependency trực tiếp |
| Dependency dùng chung suy giảm | Timeout/error rate tăng trên nhiều workflow gọi cùng dependency | Đội sở hữu dependency kiểm tra sức khỏe và thay đổi gần nhất |
| Downstream bị chặn | Số stage `BLOCKED` hoặc thời gian chờ tăng sau lỗi gốc | Gắn vào alert root cause; hiển thị danh sách tác động |
| Deadline có nguy cơ | Ước lượng critical path vượt thời gian còn lại | Ưu tiên phục hồi nhánh quan trọng, bổ sung năng lực hoặc kích hoạt fallback |
| Freshness vi phạm | Data lag vượt SLO hoặc watermark đứng yên quá ngưỡng | Xác định dataset, workflow và bước giữ watermark |
| Queue backlog | Tuổi message/công việc cũ nhất tăng liên tục | Kiểm tra consumer, concurrency, dependency và tốc độ enqueue |
| DLQ tăng | Message không thể xử lý sau retry hoặc lỗi schema | Phân tích reason, sửa dữ liệu/consumer và replay an toàn |

Một cảnh báo tốt nêu rõ workflow, stage đầu tiên lỗi, dependency liên quan, số nhánh bị ảnh hưởng, deadline gần nhất, tuổi dữ liệu và runbook. Ví dụ: “`daily-customer-data` không truy cập được object storage tại `extract`; 3 stage phía sau đang blocked; freshness còn 18 phút trước SLO.” Thông tin này giúp người trực quyết định ngay việc cần làm.

### Chọn mức độ ưu tiên

- **Page:** workflow quan trọng đã vi phạm hoặc sắp vi phạm deadline, nhiều workflow cùng bị ảnh hưởng bởi dependency dùng chung, hoặc đầu ra phục vụ giao dịch/đối soát không thể tiếp tục.
- **Ticket hoặc cảnh báo mức thấp:** một nhánh tùy chọn bị lỗi nhưng đầu ra chính vẫn đúng hạn, retry đang tiến triển và còn đủ deadline margin.
- **Theo dõi dashboard:** một lần retry đơn lẻ, một message bị bỏ qua theo quy tắc, hoặc một nhánh không bắt buộc được đánh dấu `SKIPPED` đúng thiết kế.

Mức độ ưu tiên nên dựa trên số workflow/dataset bị ảnh hưởng, độ quan trọng, thời gian còn lại và khả năng phục hồi. Một dependency lỗi trong một nhánh phụ có thể ít nghiêm trọng; cùng dependency đó lỗi trên nhánh thanh toán hoặc đối soát có thể cần page ngay.

### Ví dụ PromQL

Các truy vấn sau là ví dụ; thay metric và label theo telemetry thực tế.

Tốc độ stage thất bại theo workflow và stage:

```promql
sum by (workflow, stage) (
  rate(background_step_attempts_total{result="failed"}[5m])
)
```

Số stage đang bị chặn theo workflow:

```promql
sum by (workflow, blocked_reason) (
  background_blocked_steps
)
```

Tuổi công việc chờ lâu nhất, với gauge timestamp được cập nhật theo queue:

```promql
time() - background_oldest_pending_timestamp_seconds
```

Tỷ lệ workflow hoàn tất đúng hạn, nếu hệ thống phát counter riêng cho run hợp lệ và run đúng hạn:

```promql
sum by (workflow) (rate(background_workflow_runs_total{status="completed_on_time"}[1h]))
/
clamp_min(
  sum by (workflow) (rate(background_workflow_runs_total{status=~"completed_on_time|completed_late|failed"}[1h])),
  1e-9
)
```

Tỷ lệ timeout khi gọi dependency:

```promql
sum by (dependency) (
  rate(background_dependency_requests_total{result="timeout"}[5m])
)
/
clamp_min(
  sum by (dependency) (rate(background_dependency_requests_total[5m])),
  1e-9
)
```

Các truy vấn phải dùng cùng định nghĩa mẫu số và cùng điểm instrument. Nếu một stage không phát event khi bị scheduler chặn, metric stage failure có thể không phản ánh tác động workflow; khi đó cần metric workflow-level và blocked-state riêng.

## 6. Grouping và inhibition theo quan hệ phụ thuộc

### Grouping để gom cảnh báo cùng sự cố

Group các alert có cùng phạm vi xử lý, thường theo `alertname`, `environment`, `workflow` hoặc `dependency`, `region` và `severity`. Nếu một dependency dùng chung gây lỗi cho nhiều workflow, group theo dependency để đội sở hữu dependency nhận một sự cố tổng hợp có danh sách workflow bị ảnh hưởng.

Nếu một workflow có nhiều stage bị chặn bởi cùng root cause, group theo workflow và nguyên nhân để thông báo chứa danh sách stage. Trường `stage` chỉ nên nằm trong group key khi từng stage cần người nhận hoặc hành động khác nhau. Đưa `run_id`, message ID, partition ID hoặc customer ID vào group key sẽ tạo quá nhiều nhóm và làm mất khả năng gộp sự cố.

### Inhibition để giảm cảnh báo dây chuyền

Inhibition có thể suppress alert triệu chứng khi alert nguyên nhân gốc đã firing và hai alert có cùng phạm vi phụ thuộc. Ví dụ:

- Alert `ObjectStorageUnavailable` đang firing cho `dependency=object-storage`, `region=ap-southeast-1`.
- Alert `StageBlocked` phát ra cho các stage downstream cùng region và cùng dependency.
- Khi alert dependency gốc hoạt động, có thể inhibit các alert `StageBlocked` tương ứng để tránh page lặp.

Điều kiện match phải đủ chặt. Nếu chỉ match `workflow` trong khi nhiều dependency khác nhau có thể lỗi trong cùng workflow, inhibition có thể che mất sự cố độc lập. Nên match các chiều như environment, region và dependency; nếu root cause thuộc stage nội bộ, dùng `root_cause_stage` hoặc nhãn nguyên nhân có tập giá trị hữu hạn.

Không inhibit cảnh báo deadline hoặc freshness nếu chúng thể hiện tác động người dùng cần biết. Người trực vẫn cần thấy rằng dữ liệu sắp trễ, dù alert dependency đã cho biết nguyên nhân. Có thể hạ mức hoặc group cảnh báo tác động vào cùng incident thay vì loại bỏ hoàn toàn.

### Quy tắc thực hành

- Alert root cause nên có `cause_type`, `dependency` hoặc `source_stage` ổn định.
- Alert downstream nên có `blocked_by` hoặc `root_cause_ref` trong log/annotation để truy ngược.
- Inhibit chỉ áp dụng khi source alert đã firing và các chiều phạm vi thực sự tương ứng.
- Nếu source alert mất hoặc không phát được, triệu chứng downstream phải có khả năng phát cảnh báo độc lập khi deadline/freshness bị đe dọa.
- Khi sự cố root cause được resolve, các cảnh báo downstream cần tự trở lại trạng thái bình thường khi dependency được mở khóa; không để inhibition giữ trạng thái sai.

## 7. Định tuyến tới đúng đội sở hữu

Workflow thường đi qua nhiều ranh giới đội. Định tuyến theo người có thể xử lý nguyên nhân gốc, đồng thời thông báo cho owner chịu trách nhiệm đầu ra.

| Nguyên nhân hoặc tác động | Người nhận chính | Người cần được thông báo |
|---|---|---|
| Lỗi logic hoặc triển khai trong stage | Đội sở hữu workflow/stage | Owner dữ liệu hoặc sản phẩm nếu đầu ra bị trễ |
| Database, object storage, broker hoặc API dùng chung lỗi | Đội platform/owner dependency | Các workflow owner có dữ liệu bị ảnh hưởng |
| Schema hoặc dữ liệu nguồn không hợp lệ | Đội sở hữu nguồn dữ liệu/data producer | Đội pipeline nhận dữ liệu |
| Queue backlog do thiếu consumer/worker | Đội vận hành nền tảng hoặc đội sở hữu consumer | Workflow owner khi deadline có nguy cơ |
| DLQ tăng do message không tương thích | Đội sở hữu producer/consumer theo reason | Đội dữ liệu hoặc sản phẩm liên quan |
| Deadline hoặc freshness vi phạm | Owner của workflow hoặc dataset | Đội dependency/root cause đang xử lý |

Nếu một dependency dùng chung ảnh hưởng nhiều sản phẩm, alert nên đến đội sở hữu dependency làm primary route và gửi thông báo tới các workflow owner liên quan. Tránh tạo nhiều page độc lập cho từng workflow khi cùng một đội platform đang xử lý một sự cố duy nhất.

Mỗi alert cần có owner rõ ràng, kênh trực, severity, dashboard, runbook và điều kiện resolve. Nếu không biết owner, đó là khoảng trống vận hành cần được xử lý trước khi đưa workflow vào production.

## 8. Runbook điều tra sự cố phụ thuộc

Khi nhận alert, người trực có thể làm theo trình tự sau:

1. **Xác nhận tác động:** kiểm tra workflow, dataset/đầu ra, số run bị ảnh hưởng, deadline gần nhất, freshness lag và mức ưu tiên của dữ liệu.
2. **Tìm điểm lỗi đầu tiên:** mở DAG và lịch sử run; xác định stage đầu tiên `FAILED`, dependency timeout hoặc cạnh chưa thỏa. Kiểm tra stage phía sau có thực sự chạy hay chỉ bị `BLOCKED`.
3. **Xác định phạm vi chung:** truy vấn các workflow khác gọi cùng dependency, cùng queue, cùng region hoặc cùng phiên bản cấu hình. Nếu nhiều workflow bị ảnh hưởng cùng lúc, ưu tiên kiểm tra dependency dùng chung.
4. **Đọc log và trace:** dùng workflow run ID, stage, attempt và correlation ID để theo request/message. Xem lỗi gốc, thời gian chờ, timeout, backoff, trạng thái broker và response của dependency.
5. **Đánh giá retry và khả năng phục hồi:** xác nhận số lần retry còn lại, backoff, idempotency, duplicate delivery và nguy cơ tạo dữ liệu trùng. Không tăng retry vô hạn nếu dependency đang hỏng hoặc message không thể xử lý.
6. **Chọn biện pháp giảm thiểu:** khôi phục dependency, rollback thay đổi, điều chỉnh concurrency có kiểm soát, tạm dừng nhánh không quan trọng, dùng fallback đã được kiểm thử hoặc chuyển message lỗi sang DLQ theo quy trình.
7. **Mở khóa downstream an toàn:** khi root cause đã được khắc phục, xác nhận scheduler tiếp tục các stage bị chặn. Kiểm tra checkpoint, watermark, partition và dữ liệu đầu vào để tránh bỏ sót hoặc xử lý lặp.
8. **Xác nhận đầu ra:** kiểm tra workflow hoàn tất, dữ liệu đúng và đủ, freshness phục hồi, deadline tiếp theo có thể đạt và không còn backlog bất thường.
9. **Ghi nhận sự cố:** lưu root cause, các stage bị ảnh hưởng, thời gian phát hiện/khôi phục, tác động, thay đổi đã thực hiện và alert nào bị nhiễu hoặc bị thiếu.

Không xóa hàng đợi, bỏ qua bước xác thực, replay toàn bộ dữ liệu hoặc tăng concurrency trên production khi chưa hiểu tính idempotent và tác động tới dependency. Nếu cần replay, dùng checkpoint hoặc phạm vi partition xác định, có kiểm soát trùng lặp và kế hoạch rollback.

## 9. Ví dụ xử lý theo các dạng dependency

### Ví dụ A: Dependency bắt buộc bị lỗi

`extract` cần đọc object storage. Storage timeout trên diện rộng, `extract` retry theo backoff rồi hết retry; `validate`, `enrich` và `publish` bị chặn. Cảnh báo root cause gửi đội storage/platform. Alert workflow hiển thị số stage bị chặn và freshness margin. Các alert stage blocked có thể bị inhibit theo cùng dependency/region; cảnh báo deadline vẫn hiển thị để owner dữ liệu biết mức tác động.

### Ví dụ B: Một nhánh tùy chọn bị lỗi

Sau `validate`, workflow tách thành `enrich-profile` và `build-core-record`. Nhánh hồ sơ chỉ bổ sung thuộc tính hiển thị, có fallback dùng dữ liệu gần nhất; nhánh core record là bắt buộc. Nếu API hồ sơ timeout nhưng fallback vẫn đáp ứng hợp đồng, workflow có thể hoàn tất với trạng thái degraded. Tạo ticket hoặc cảnh báo mức thấp cho đội enrichment, ghi rõ dữ liệu nào dùng fallback. Không page nếu SLO đầu ra chính vẫn đạt và chất lượng dữ liệu còn trong giới hạn chấp nhận.

### Ví dụ C: Điểm hội tụ chờ một nhánh chậm

Ba nhánh xử lý partition chạy song song. Hai nhánh hoàn tất trong 5 phút; nhánh thứ ba chờ database 25 phút. Bước tổng hợp không thể chạy vì fan-in cần cả ba nhánh. Chỉ số thời gian của từng nhánh cho thấy nhánh thứ ba là critical path. Cảnh báo nên nêu partition/nhánh chậm trong log và trace, thời gian chờ database và deadline margin. Không gán lỗi cho bước tổng hợp vì nó chưa bắt đầu.

### Ví dụ D: Dữ liệu không hợp lệ

`validate` từ chối file do schema version không được hỗ trợ. Đây là lỗi hợp đồng dữ liệu hoặc thay đổi producer, không phải overload của worker. Ghi reason code `schema_incompatible`, đưa file vào quarantine/DLQ theo chính sách, route tới owner producer và thông báo pipeline owner. Không retry liên tục cùng payload nếu không có thay đổi dữ liệu hoặc schema.

### Ví dụ E: Consumer backlog và retry tạo tải ngược

Message broker nhận dữ liệu nhanh hơn tốc độ consumer xử lý. Queue depth và tuổi message tăng; consumer liên tục retry khi dependency chậm, làm giảm throughput. Cảnh báo cần chỉ ra consumer lag, oldest message age, retry rate và dependency wait. Đội consumer kiểm tra concurrency, thời gian xử lý và backoff; đội dependency xác minh sức khỏe dịch vụ. Tăng consumer chỉ khi dependency còn đủ năng lực và thao tác không phá vỡ thứ tự hoặc giới hạn tài nguyên.

## 10. Kiểm thử toàn bộ đường truyền cảnh báo

Một bài kiểm thử tốt chứng minh từ sự kiện gốc tới thông báo cuối cùng: telemetry đúng, root cause được xác định, triệu chứng được group/inhibit đúng, cảnh báo tác động vẫn còn, và người nhận có thể mở runbook.

Thực hiện trong staging hoặc môi trường thử nghiệm có giới hạn:

1. **Stage đơn lẻ thất bại:** làm một stage bắt buộc lỗi có kiểm soát; xác nhận alert root cause có workflow, stage, reason, attempt và runbook.
2. **Lỗi lan truyền:** cho các stage downstream chuyển `BLOCKED`; xác nhận chúng được liên kết với nguyên nhân gốc và không tạo nhiều page độc lập.
3. **Dependency dùng chung:** mô phỏng một dependency ảnh hưởng hai workflow; xác nhận alert được group theo dependency, route tới đúng owner và hiển thị cả hai workflow bị ảnh hưởng.
4. **Nhánh tùy chọn:** làm một nhánh soft dependency lỗi nhưng fallback hoạt động; xác nhận workflow có thể degraded/partial theo thiết kế và không page sai.
5. **Fan-in:** làm một nhánh song song chậm; xác nhận cảnh báo critical path hoặc deadline margin được phát trước khi đầu ra lỡ hạn.
6. **Retry và DLQ:** xác nhận backoff, giới hạn retry, idempotency, DLQ và quy trình replay hoạt động; message lỗi không tạo vòng lặp vô hạn.
7. **Inhibition:** bật root-cause alert và kiểm tra triệu chứng tương ứng được suppress; đồng thời xác nhận alert deadline/freshness vẫn hiển thị. Tắt root-cause alert để kiểm tra fallback cảnh báo khi inhibition không còn hiệu lực.
8. **Phục hồi:** khôi phục dependency, mở khóa downstream và xác nhận alert resolve, backlog giảm, watermark tiến lên và đầu ra đầy đủ.
9. **Kiểm tra âm tính:** stage được `SKIPPED` đúng quy tắc, retry thành công trong deadline hoặc nhánh optional dùng fallback không được tạo page.
10. **Kiểm tra định tuyến:** xác nhận thông báo đến đúng on-call/đội owner, có liên kết dashboard, trace, runbook và thông tin tác động.

Không cố tình làm hỏng dependency production hoặc tạo backlog lớn để kiểm tra. Nếu cần kiểm thử production, dùng canary/fault injection được phê duyệt, giới hạn phạm vi, có điều kiện dừng và người giám sát.

## 11. Những lỗi thiết kế thường gặp

- **Page mọi stage `BLOCKED`:** biến một lỗi gốc thành nhiều page. Liên kết blocked stage với root cause và group theo phạm vi phụ thuộc.
- **Chỉ cảnh báo stage `FAILED`:** bỏ lỡ workflow đang chờ lâu hoặc sắp trễ deadline. Theo dõi blocked duration, queue age, freshness và deadline margin.
- **Không phân biệt hard và soft dependency:** nhánh phụ lỗi có thể làm gián đoạn toàn bộ workflow không cần thiết. Định nghĩa fallback và điều kiện hoàn tất cho từng cạnh.
- **Chỉ nhìn từng stage:** mỗi stage đều đạt thời gian riêng nhưng fan-in vẫn chờ một nhánh chậm. Theo dõi critical path và SLI cấp workflow.
- **Inhibit quá rộng:** một alert dependency che mất sự cố độc lập ở workflow khác. Match theo dependency, environment, region và phạm vi phù hợp.
- **Inhibit cả cảnh báo tác động:** người trực không thấy deadline hoặc freshness đang vi phạm. Giữ alert về tác động nghiệp vụ hoặc gắn vào incident tổng hợp.
- **Dùng run ID làm metric label:** cardinality tăng nhanh. Giữ ID trong log/trace; metric dùng label có tập giá trị giới hạn.
- **Retry không giới hạn:** làm tăng tải lên dependency và trì hoãn phát hiện lỗi vĩnh viễn. Dùng retry budget, backoff, jitter và phân loại lỗi retryable/non-retryable.
- **Replay không có idempotency:** tạo bản ghi trùng hoặc cập nhật sai dữ liệu. Xác nhận checkpoint, idempotency key và phạm vi replay trước khi chạy lại.
- **Không có owner cho dependency:** alert được gửi tới đội không thể thay đổi hoặc khôi phục thành phần lỗi. Gắn owner và runbook cho mọi dependency quan trọng.

## 12. Checklist trước khi đưa workflow vào vận hành

- [ ] DAG mô tả đúng hard/soft dependency, nhánh song song và điểm hội tụ.
- [ ] Mỗi stage có trạng thái, timeout, retry policy, owner và cách xử lý khi lỗi.
- [ ] Event workflow/stage có run ID, attempt, dependency, blocked reason và timestamp UTC.
- [ ] Metric phân biệt failed, blocked, retrying, partial, queue age, dependency wait và freshness.
- [ ] ID có cardinality cao chỉ nằm trong log/trace; metric label có tập giá trị hữu hạn.
- [ ] SLI/SLO đo kết quả workflow và deadline, không chỉ uptime hoặc thời gian từng stage.
- [ ] Cảnh báo có root cause, stage bị ảnh hưởng, deadline margin, dataset/đầu ra và runbook.
- [ ] Grouping gộp triệu chứng cùng nguyên nhân; inhibition match đủ chặt.
- [ ] Cảnh báo deadline/freshness vẫn hiển thị khi alert root cause đang firing.
- [ ] Routing có owner cho workflow, stage và dependency dùng chung.
- [ ] Runbook có bước phục hồi, mở khóa downstream, kiểm tra checkpoint và xác nhận dữ liệu.
- [ ] Kiểm thử đã bao gồm lỗi gốc, lỗi dây chuyền, nhánh optional, fan-in, retry, DLQ, inhibition và recovery.

Khi quan hệ phụ thuộc được thể hiện rõ trong telemetry và alert, đội trực có thể tập trung vào điểm gây lỗi, biết chính xác workflow nào đang bị ảnh hưởng và ưu tiên phục hồi theo deadline. Grouping và inhibition giúp giảm cảnh báo trùng lặp, trong khi SLO và freshness bảo đảm tác động tới người dùng vẫn được nhìn thấy cho tới khi luồng dữ liệu thực sự phục hồi.
