# Cảnh báo lỗi tác vụ định kỳ và tác vụ không chạy đúng hạn

Một tác vụ nền có thể không tạo ra lỗi HTTP nào nhưng vẫn làm dịch vụ thất bại: báo cáo không được tạo trước giờ làm việc, đối soát không hoàn tất trước khi chốt sổ, dữ liệu đồng bộ bị cũ hoặc hàng đợi tích tụ cho tới khi người dùng không còn nhận được kết quả đúng hạn. Vì vậy, giám sát tác vụ định kỳ phải phát hiện cả **lần chạy thất bại** lẫn **lần chạy đáng lẽ phải xảy ra nhưng không xảy ra hoặc hoàn tất quá muộn**.

Bài học này thuộc chương **Dữ liệu và tác vụ nền** của module `DEVOPS_ALERTING_STRATEGY` — thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trọng tâm là định nghĩa lịch và hạn hoàn thành, thu thập tín hiệu chạy job, chọn ngưỡng theo mức độ quan trọng, giảm nhiễu và đưa cảnh báo tới đúng đội trực cùng runbook có thể thực hiện.

Sau bài học, bạn có thể:

- Phân biệt job thất bại, không được kích hoạt, chạy trễ, chạy quá lâu và dữ liệu đầu ra bị cũ.
- Xây dựng SLI/SLO cho việc hoàn thành tác vụ theo lịch và đúng hạn.
- Chọn metric, nhãn và ngưỡng phù hợp cho cả lịch cố định lẫn lịch theo ngày làm việc.
- Cấu hình cảnh báo cho lỗi cuối cùng, deadline bị bỏ lỡ, job bị treo và mất tín hiệu giám sát.
- Định tuyến, grouping, inhibition, viết runbook và kiểm thử đường truyền cảnh báo từ metric tới người trực.

## 1. Phân biệt các trạng thái cần cảnh báo

Không nên dùng một cảnh báo chung như “job không khỏe”. Mỗi trạng thái có nguyên nhân và cách xử lý khác nhau.

| Trạng thái | Dấu hiệu | Câu hỏi vận hành |
|---|---|---|
| Chạy thất bại | Một lần chạy kết thúc với trạng thái lỗi sau khi đã hết retry theo chính sách | Lỗi nằm ở logic, dữ liệu đầu vào hay dependency? |
| Không được kích hoạt | Đã qua thời điểm dự kiến nhưng không có lần chạy mới | Scheduler, trigger hay lịch có bị gián đoạn? |
| Chạy trễ | Job bắt đầu hoặc hoàn tất sau thời điểm cam kết | Hàng đợi, worker hay dependency có làm chậm tiến độ? |
| Chạy quá lâu / bị treo | Job vẫn ở trạng thái running vượt thời gian hợp lý | Worker còn tiến triển hay bị deadlock, mất kết nối? |
| Dữ liệu đầu ra bị cũ | Job có thể đã chạy nhưng dữ liệu mới nhất chưa được xuất bản đúng hạn | Job xử lý xong nhưng publish thất bại, hay pipeline upstream chưa có dữ liệu? |
| Mất tín hiệu giám sát | Metric lịch, heartbeat hoặc trạng thái scheduler biến mất | Job thật sự dừng hay exporter/monitoring bị lỗi? |

Các trạng thái có thể liên quan nhưng không đồng nghĩa. Ví dụ, một lần chạy thất bại có thể được retry và hoàn tất trước deadline; người dùng vẫn nhận dữ liệu đúng hạn nhưng hệ thống đang tiêu tốn thêm tài nguyên. Ngược lại, job có thể báo `success` nhưng không cập nhật partition đầu ra, khiến dữ liệu vẫn cũ. Vì vậy, cần đo cả trạng thái thực thi và kết quả mà consumer cần sử dụng.

## 2. Định nghĩa hợp đồng lịch và SLI

Trước khi viết alert, hãy ghi rõ hợp đồng của từng job:

- **Lịch dự kiến:** chạy mỗi 5 phút, mỗi giờ, mỗi ngày lúc 02:00 hay theo ngày làm việc.
- **Mốc bắt đầu:** thời điểm scheduler phải tạo run hoặc worker phải nhận run.
- **Deadline hoàn thành:** thời điểm kết quả phải sẵn sàng cho consumer.
- **Thời gian chạy thông thường:** phân bố runtime, không chỉ lấy một lần chạy gần nhất.
- **Chính sách retry:** số lần thử, khoảng chờ, điều kiện retry và thời điểm kết luận thất bại cuối cùng.
- **Ngoại lệ được phép:** lịch tạm dừng, bảo trì, ngày nghỉ, backfill hoặc lần chạy thủ công.
- **Tác động khi trễ:** consumer nào bị chặn, dữ liệu nào bị cũ và thời điểm nào trở thành khẩn cấp.

Phân biệt thời điểm kích hoạt và deadline hoàn thành. Nếu job được lên lịch lúc 01:00, chạy thường mất 20 phút và dữ liệu phải sẵn sàng lúc 01:45, thì cảnh báo “chưa bắt đầu lúc 01:05” và cảnh báo “chưa có kết quả lúc 01:45” mô tả hai vấn đề khác nhau. Chọn một hoặc cả hai tùy khả năng phát hiện sớm và hành động của đội trực.

### SLI cho tác vụ theo lịch

Một SLI hữu ích là tỷ lệ các lần chạy dự kiến hoàn thành thành công trước deadline:

\[
\text{On-time completion rate} =
\frac{\text{Số lần chạy đủ điều kiện hoàn tất thành công trước deadline}}
{\text{Tổng số lần chạy dự kiến đủ điều kiện}}
\]

Mẫu số là các lần chạy theo lịch đã cam kết, không phải số lần worker thực sự khởi chạy. Nếu chỉ đếm những run đã bắt đầu, job bị scheduler bỏ quên sẽ biến mất khỏi phép đo và SLI có thể vẫn đẹp dù không có dữ liệu mới.

Ví dụ, SLO “99,5% lần chạy đối soát hằng ngày hoàn tất trước 04:00 trong mỗi tháng” phải tính cả những ngày job không được kích hoạt. Các lần chạy được chủ động tạm dừng theo quy trình có thể được loại khỏi mẫu số, nhưng cần ghi nhận trạng thái pause và lý do; không xóa các lần chạy bị bỏ lỡ sau khi sự cố xảy ra.

Với pipeline liên tục, một SLI khác có thể là **data freshness**: tuổi của dữ liệu mới nhất mà consumer có thể đọc. Hai SLI bổ sung cho nhau: job có thể hoàn thành đúng hạn nhưng dữ liệu upstream đã cũ; hoặc job chạy trễ nhưng vẫn hoàn tất trước thời điểm consumer cần dữ liệu.

## 3. Thu thập metric có ý nghĩa vận hành

Metric cần thể hiện trạng thái cuối cùng của mỗi lần chạy logic và tín hiệu tiến độ. Một bộ metric mẫu:

| Metric | Loại / ý nghĩa | Dùng để phát hiện |
|---|---|---|
| `job_runs_total{job,outcome}` | Counter; một lần tăng khi run kết thúc, với `outcome` như `success`, `failed`, `cancelled` | Lỗi cuối cùng và số lần chạy |
| `job_run_attempts_total{job,result}` | Counter; từng attempt, kể cả retry | Retry bất thường và lỗi tạm thời |
| `job_last_success_timestamp_seconds{job}` | Gauge timestamp lần thành công gần nhất | Kết quả không còn mới |
| `job_next_expected_completion_timestamp_seconds{job}` | Gauge deadline hoàn thành kế tiếp theo lịch, đã cộng grace period | Job chưa hoàn tất đúng hạn hoặc scheduler không cập nhật lịch |
| `job_running{job}` | Gauge bằng 1 khi đang chạy, 0 khi không chạy | Trạng thái thực thi hiện tại |
| `job_run_started_timestamp_seconds{job}` | Gauge timestamp bắt đầu run hiện tại | Job chạy quá lâu hoặc bị treo |
| `job_run_duration_seconds{job}` | Histogram thời lượng run | Runtime tăng và ước lượng thời gian hợp lý |
| `job_heartbeat_timestamp_seconds{job}` | Gauge thời điểm tiến triển gần nhất | Worker còn hoạt động hay không |
| `job_schedule_enabled{job}` | Gauge trạng thái lịch được bật | Phân biệt job bị tạm dừng có chủ đích |

Tên metric là quy ước minh họa; hãy dùng chuẩn telemetry hiện có của nền tảng. Điều quan trọng là định nghĩa rõ ngữ nghĩa. `job_runs_total{outcome="failed"}` nên chỉ tăng khi một run logic đã kết luận thất bại sau retry theo chính sách. Một attempt lỗi rồi retry thành công nên được ghi ở `job_run_attempts_total`, không được tính thành một run cuối cùng thất bại.

Với `job_next_expected_completion_timestamp_seconds`, scheduler cần cập nhật deadline kế tiếp theo lịch đã biết. Metric này nên phản ánh thời điểm kết quả phải sẵn sàng, gồm cả grace period đã thống nhất. Nếu scheduler dừng và không cập nhật metric, giá trị cũ sẽ nằm lại trong quá khứ và giúp phát hiện job trễ. Với lịch theo ngày làm việc hoặc lịch có ngày nghỉ, scheduler phải tính deadline theo lịch thực tế, không lấy một chu kỳ giây cố định.

Giữ nhãn ở mức ổn định, số lượng thấp, ví dụ `job`, `pipeline`, `environment`, `region`, `team` và `outcome`. Không đưa `run_id`, `task_id`, tên file, partition tùy ý, user ID hoặc thông điệp exception vào nhãn metric. Các giá trị đó làm cardinality tăng và phù hợp hơn với log hoặc trace. Nếu một job xử lý hàng triệu partition, hãy tổng hợp số liệu theo job hoặc nhóm partition ổn định.

## 4. Chọn ngưỡng theo lịch và deadline

Không dùng cùng một ngưỡng “không chạy trong 24 giờ” cho mọi job. Job chạy mỗi phút cần phát hiện trong vài phút; job tổng hợp hằng ngày có thể chỉ cần cảnh báo sau deadline cộng thời gian đệm.

Với lịch cố định, có thể tính độ mới của lần thành công gần nhất:

```promql
time() - job_last_success_timestamp_seconds{job="hourly-customer-sync"} > 3900
```

Trong ví dụ, job chạy mỗi giờ, deadline cho kết quả được đặt là 60 phút và grace period là 5 phút, nên ngưỡng minh họa là 3.900 giây. Chọn thời gian theo hợp đồng thật, runtime và thời gian consumer có thể chờ. Nếu job có lịch calendar, không nên suy deadline bằng phép cộng giây; dùng timestamp deadline do scheduler tính theo lịch.

Với metric deadline đã bao gồm grace period, có thể cảnh báo khi thời gian hiện tại vượt deadline:

```promql
time() > job_next_expected_completion_timestamp_seconds
and on (job)
job_schedule_enabled == 1
```

Điều kiện `job_schedule_enabled` giúp tránh cảnh báo cho job được tạm dừng có chủ đích. Nếu lịch bị tắt nhưng consumer vẫn cần dữ liệu, việc tắt lịch phải có một cảnh báo hoặc quy trình phê duyệt riêng; không nên để trạng thái pause âm thầm che mất nghĩa vụ cung cấp dữ liệu.

### Cảnh báo theo từng kiểu sự cố

**Run kết thúc thất bại:**

```promql
increase(job_runs_total{outcome="failed"}[15m]) > 0
```

Luật này phát hiện run logic thất bại trong 15 phút gần nhất. Nếu một job tự retry nhiều lần trước khi kết luận, hãy chỉ page khi run cuối cùng thất bại hoặc khi số attempt lỗi vượt ngưỡng gây ảnh hưởng. Với job không quan trọng, có thể tạo warning hoặc ticket.

**Deadline đã bị bỏ lỡ:**

```promql
(
  time() > job_next_expected_completion_timestamp_seconds
)
and on (job)
(job_schedule_enabled == 1)
```

Đặt `for` ngắn phù hợp với grace period và chu kỳ đánh giá. Deadline trong metric đã bao gồm thời gian đệm; không cộng grace period lần thứ hai trong biểu thức.

**Job chạy quá lâu:**

```promql
job_running == 1
and on (job)
(time() - job_run_started_timestamp_seconds > 1800)
```

`1800` giây chỉ là ví dụ 30 phút. Hãy chọn ngưỡng theo runtime percentile và deadline của từng loại job. Một tác vụ backfill có thể chạy nhiều giờ trong khi tác vụ cập nhật trạng thái cần hoàn thành trong vài phút.

**Worker không còn tiến triển:**

```promql
job_running == 1
and on (job)
(time() - job_heartbeat_timestamp_seconds > 300)
```

Heartbeat phải được cập nhật khi có tiến triển thực tế, chẳng hạn hoàn thành một batch hoặc chuyển trạng thái. Nếu chỉ cập nhật theo timer độc lập với công việc, worker bị treo vẫn có thể gửi heartbeat đều đặn và làm cảnh báo mất tác dụng.

**Mất metric deadline của một job quan trọng:**

```promql
absent(job_next_expected_completion_timestamp_seconds{
  job="daily-ledger-reconcile"
})
```

Metric biến mất có thể do exporter, scheduler hoặc cấu hình scrape. Đây là một cảnh báo về khả năng quan sát; cần định tuyến tới đội sở hữu telemetry hoặc scheduler. Có thể dùng `up` để kiểm tra target scrape, nhưng `up == 1` không chứng minh job đã chạy hoặc dữ liệu đã được xuất bản.

### Ví dụ rule Prometheus

Ví dụ dưới đây minh họa hai luật cho job quan trọng. Các tên job, đội, thời lượng và receiver phải được thay bằng cấu hình thực tế:

```yaml
groups:
  - name: background-job-health
    rules:
      - alert: BackgroundJobRunFailed
        expr: increase(job_runs_total{outcome="failed"}[15m]) > 0
        for: 1m
        labels:
          severity: page
          team: data-platform
          category: background-job
        annotations:
          summary: "Tác vụ nền {{ $labels.job }} kết thúc thất bại"
          description: "Có run thất bại trong 15 phút gần nhất. Kiểm tra log run, retry và dependency."
          runbook_url: "https://docs.example.com/runbooks/background-job-failure"

      - alert: BackgroundJobDeadlineMissed
        expr: |
          (time() > job_next_expected_completion_timestamp_seconds)
          and on (job) (job_schedule_enabled == 1)
        for: 2m
        labels:
          severity: page
          team: data-platform
          category: background-job-deadline
        annotations:
          summary: "Tác vụ {{ $labels.job }} đã quá hạn hoàn thành"
          description: "Deadline kế tiếp đã qua. Kiểm tra scheduler, hàng đợi, worker và dữ liệu đầu ra."
          runbook_url: "https://docs.example.com/runbooks/background-job-deadline"
```

`for: 2m` là thời gian duy trì để tránh dao động rất ngắn, không phải grace period chung cho mọi job. Deadline phải được tính đúng từ scheduler. Nếu một job có thể bỏ lỡ nhiều kỳ trong thời gian dài, nên bổ sung số kỳ bị bỏ lỡ hoặc tuổi dữ liệu để người trực đánh giá quy mô.

## 5. Đánh giá tác động và mức độ cảnh báo

Một job thất bại không phải lúc nào cũng cần đánh thức đội trực. Mức độ ưu tiên phụ thuộc vào dữ liệu hoặc luồng nghiệp vụ nào bị ảnh hưởng và thời gian còn lại trước khi consumer cần kết quả.

| Mức xử lý | Điều kiện tham khảo | Hành động |
|---|---|---|
| Page | Job trọng yếu không hoàn tất trước deadline; dữ liệu phục vụ giao dịch hoặc đối soát bị cũ; nhiều kỳ liên tiếp bị bỏ lỡ; downstream đang bị chặn | Đội trực xác nhận tác động, bắt đầu runbook và cập nhật bên phụ thuộc |
| Warning / ticket | Một lần chạy lỗi nhưng còn thời gian retry; job không trọng yếu bị trễ; runtime hoặc queue lag tăng nhưng chưa ảnh hưởng consumer | Đội sở hữu điều tra trong khung thời gian đã thống nhất |
| Dashboard / theo dõi | Attempt lỗi đơn lẻ đã retry thành công; runtime dao động trong giới hạn; backfill đã được phê duyệt | Theo dõi xu hướng và kiểm tra khi có thay đổi |

Ví dụ, job tổng hợp báo cáo nội bộ có thể trễ 20 phút mà chưa ảnh hưởng người dùng. Job cấp dữ liệu tồn kho cho checkout nếu quá hạn có thể làm người dùng thấy số lượng sai và cần page sớm. Một job chạy đúng giờ nhưng xuất bản dữ liệu rỗng hoặc thiếu partition vẫn có thể là sự cố; nên theo dõi số bản ghi, số partition, watermark hoặc checksum phù hợp với nghiệp vụ.

Nếu tổ chức có SLO theo tháng, có thể tính burn rate từ tỷ lệ lần chạy dự kiến không hoàn tất đúng hạn so với error budget của SLO. Ví dụ, SLO 99,5% cho phép 0,5% lần chạy đủ điều kiện không đạt deadline. Burn rate cao trong cửa sổ ngắn có thể kích hoạt page; burn rate thấp kéo dài có thể tạo warning. Với job chạy ít lần, số mẫu nhỏ làm tỷ lệ biến động mạnh; hãy xem từng lần bỏ lỡ và mức ảnh hưởng thay vì chỉ dựa vào phần trăm.

## 6. Giảm nhiễu bằng grouping và inhibition

Một pipeline có thể gồm nhiều job phụ thuộc. Khi upstream không tạo dữ liệu, hàng loạt downstream sẽ báo thiếu đầu vào hoặc quá hạn. Nếu gửi từng alert riêng, người trực có thể xử lý triệu chứng ở nhiều nơi và bỏ lỡ nguyên nhân gốc.

**Grouping** gom các cảnh báo cùng loại hoặc cùng phạm vi thành một thông báo. Với job nền, các nhãn nhóm thường hữu ích là `environment`, `pipeline`, `team`, `severity` và `alertname`. Chỉ group theo `job` khi đội trực cần tách từng job để hành động. Không group theo `run_id`, partition ID hay task ID.

Ví dụ cấu hình Alertmanager:

```yaml
route:
  receiver: platform-default
  group_by: [environment, pipeline, team, alertname, severity]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="data-platform"
        - severity="page"
      receiver: data-platform-oncall
    - matchers:
        - severity="warning"
      receiver: data-ops-triage
```

**Inhibition** có thể ẩn cảnh báo downstream khi đã có cảnh báo upstream mô tả cùng sự cố. Ví dụ, nếu `PipelineUpstreamUnavailable` đã page cho pipeline `daily-ledger`, cảnh báo `BackgroundJobInputMissing` của các job con trong cùng pipeline có thể được inhibition:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="PipelineUpstreamUnavailable"
      - severity="page"
    target_matchers:
      - alertname="BackgroundJobInputMissing"
    equal: [environment, pipeline]
```

Chỉ dùng quy tắc này nếu hai alert thực sự cùng nguyên nhân và có chung các nhãn trong `equal`. Một job downstream có thể hỏng độc lập dù upstream cũng đang lỗi; nếu có bằng chứng lỗi riêng như crash hoặc lỗi ghi dữ liệu, cần giữ cảnh báo đó. Inhibition quá rộng sẽ che mất sự cố thứ hai.

Với lịch tạm dừng, bảo trì hoặc backfill, dùng silence có thời hạn, lý do, người chịu trách nhiệm và phạm vi cụ thể. Nếu trạng thái pause là một phần của nghiệp vụ, hãy xuất metric `job_schedule_enabled` và có quy trình kiểm soát thay đổi lịch. Không dùng silence vô thời hạn để che một job đã ngừng hoạt động.

## 7. Định tuyến tới đội trực và nội dung alert

Mỗi cảnh báo cần có owner rõ ràng. Các nhãn thường dùng gồm:

- `team`: đội chịu trách nhiệm job hoặc pipeline.
- `service` hoặc `pipeline`: hệ thống nghiệp vụ sở hữu dữ liệu.
- `job`: tên job ổn định.
- `environment` và `region`: phạm vi bị ảnh hưởng.
- `severity`: `page`, `warning` hoặc mức đã thống nhất.
- `category`: `job-failure`, `job-deadline`, `job-stuck` hoặc `telemetry`.

Alertmanager dùng nhãn để chọn receiver và lịch trực. Kiểm tra cả route mặc định, thứ tự route, receiver khi thiếu `team` và hành vi khi job mới chưa được gán owner. Một cảnh báo page không có người nhận là một lỗ hổng vận hành.

Nội dung thông báo nên cho biết job nào, pipeline nào, deadline dự kiến, lần thành công gần nhất, trạng thái hiện tại, số kỳ bị bỏ lỡ, loại kết quả và dashboard/runbook liên quan. `summary` cần ngắn để người trực nhận diện; `description` nên nói rõ điều kiện firing và bước kiểm tra đầu tiên. Không đưa log dài hoặc dữ liệu nhạy cảm vào annotation.

## 8. Runbook xử lý job thất bại hoặc quá hạn

Runbook nên dẫn người trực từ việc xác nhận tín hiệu tới phục hồi dữ liệu, không dừng lại ở thao tác restart job.

1. **Xác nhận deadline:** kiểm tra lịch, múi giờ, ngày làm việc, trạng thái pause và grace period. Xác nhận alert không phát sinh từ cấu hình lịch cũ hoặc clock skew.
2. **Xác định trạng thái run:** xem run cuối cùng, outcome, thời điểm bắt đầu/kết thúc, số attempt, heartbeat và lỗi cuối. Phân biệt chưa được trigger, đang chờ queue, đang chạy, bị treo hay đã thất bại.
3. **Khoanh vùng nguyên nhân:** kiểm tra scheduler, queue depth, worker capacity, dependency, quyền truy cập, secret, quota, dữ liệu đầu vào và thay đổi triển khai gần nhất.
4. **Đánh giá tác động:** xác định kỳ dữ liệu hoặc partition nào bị thiếu, consumer nào bị chặn, dữ liệu đã cũ bao lâu và deadline nghiệp vụ tiếp theo.
5. **Chọn cách phục hồi:** retry run, khởi động worker, khôi phục dependency hoặc chạy backfill theo quy trình. Kiểm tra tính idempotent và khả năng xử lý trùng trước khi replay; không khởi chạy đồng thời nhiều run có thể ghi đè dữ liệu.
6. **Xác minh kết quả:** kiểm tra run kết thúc thành công, dữ liệu đầu ra đầy đủ, watermark/freshness cập nhật và consumer đọc được kết quả. Xác nhận các kỳ bị bỏ lỡ đã được bù.
7. **Đóng và ghi nhận:** chỉ đóng alert sau khi trạng thái khỏe trở lại qua cửa sổ xác nhận phù hợp. Ghi timeline, nguyên nhân, phạm vi dữ liệu ảnh hưởng, hành động giảm thiểu và việc cần theo dõi.

Runbook phải nêu người escalation khi scheduler, storage hoặc dependency thuộc đội khác. Nếu job không thể phục hồi trước deadline nghiệp vụ, cần có hướng thông báo cho owner dữ liệu và consumer để họ biết dữ liệu nào chưa đáng tin cậy.

## 9. Kiểm thử toàn bộ đường truyền cảnh báo

Kiểm thử một biểu thức PromQL chưa chứng minh rằng đội trực sẽ nhận được cảnh báo đúng lúc. Hãy kiểm tra từ metric, rule, Alertmanager tới receiver và hành động trong runbook.

Các trường hợp nên có trong bộ kiểm thử:

1. **Run thành công đúng hạn:** không phát page; timestamp lần thành công và deadline kế tiếp được cập nhật.
2. **Attempt lỗi rồi retry thành công:** ghi nhận attempt lỗi nhưng không kết luận run logic thất bại; xác nhận alert không page sai.
3. **Run thất bại cuối cùng:** counter `job_runs_total{outcome="failed"}` tăng và cảnh báo tới đúng đội.
4. **Không có trigger hoặc deadline bị bỏ lỡ:** timestamp deadline ở quá khứ, lịch vẫn bật và alert firing sau grace period.
5. **Job chạy quá lâu hoặc mất heartbeat:** cảnh báo phân biệt được run chậm với worker không còn tiến triển.
6. **Job tạm dừng có chủ đích:** không page deadline trong thời gian pause đã phê duyệt; trạng thái pause vẫn có thể được kiểm toán.
7. **Mất metric hoặc exporter:** cảnh báo telemetry riêng xuất hiện, không bị nhầm với job thất bại.
8. **Upstream lỗi:** grouping và inhibition gom triệu chứng downstream đúng phạm vi, nhưng vẫn giữ cảnh báo lỗi độc lập.
9. **Lịch calendar:** kiểm tra múi giờ, đổi giờ mùa hè nếu môi trường có áp dụng, ngày nghỉ, ngày cuối tháng và lịch chạy bù.
10. **Thông báo end-to-end:** kiểm tra receiver, lịch trực, nội dung, dashboard, runbook và bước escalation trong môi trường thử nghiệm.

Có thể dùng `promtool test rules` với dữ liệu mẫu để xác nhận điều kiện firing và nhãn. Với lịch phụ thuộc thời gian, hãy kiểm thử scheduler bằng clock giả lập hoặc dữ liệu deadline cố định; không đợi tới ngày chạy thật mới biết quy tắc xử lý ngày nghỉ sai. Sau khi thay đổi lịch, metric, ngưỡng, nhãn hoặc receiver, chạy lại các trường hợp liên quan.

## 10. Các lỗi thiết kế thường gặp

- **Chỉ cảnh báo khi có exception:** bỏ sót trường hợp scheduler không kích hoạt job. Theo dõi deadline dự kiến độc lập với lần chạy thực tế.
- **Chỉ đo số run đã bắt đầu:** làm biến mất các kỳ không được trigger khỏi mẫu số SLI. Dùng số lần chạy dự kiến theo lịch.
- **Dùng chu kỳ cố định cho lịch calendar:** sai lệch ở ngày nghỉ, cuối tháng hoặc khi đổi múi giờ. Để scheduler xuất timestamp deadline theo lịch thực tế.
- **Page mỗi attempt lỗi:** tạo nhiễu khi retry tự phục hồi. Tách attempt failure khỏi terminal run outcome.
- **Không đo data freshness:** job có thể báo thành công nhưng dữ liệu không được publish hoặc bị thiếu. Theo dõi watermark, freshness và tính đầy đủ nếu nghiệp vụ yêu cầu.
- **Coi `up == 1` là job khỏe:** scrape thành công không chứng minh job chạy hoặc kết quả đúng hạn. Theo dõi trạng thái job riêng.
- **Dùng heartbeat không gắn với tiến triển:** worker treo vẫn gửi heartbeat. Cập nhật heartbeat tại các checkpoint công việc có ý nghĩa.
- **Restart hoặc replay thiếu kiểm soát:** có thể tạo dữ liệu trùng hoặc ghi đè. Xác minh idempotency, checkpoint và phạm vi backfill trước khi chạy lại.
- **Inhibition quá rộng:** che cảnh báo của job độc lập. Chỉ ghép theo các nhãn pipeline và môi trường thực sự cùng nguyên nhân.
- **Thiếu owner và runbook:** người trực nhận được alert nhưng không biết đội nào xử lý hoặc dữ liệu nào cần kiểm tra.

## 11. Checklist trước khi đưa cảnh báo vào vận hành

- [ ] Có lịch dự kiến, múi giờ, deadline hoàn thành và grace period được owner xác nhận.
- [ ] Mẫu số SLI gồm mọi lần chạy dự kiến đủ điều kiện, kể cả lần không được trigger.
- [ ] Run outcome được tách khỏi attempt/retry outcome.
- [ ] Có metric cho lần thành công gần nhất, deadline kế tiếp, trạng thái running và heartbeat khi cần.
- [ ] Có cách phát hiện metric hoặc exporter bị mất.
- [ ] Ngưỡng phản ánh cadence, runtime, consumer deadline và mức độ quan trọng của dữ liệu.
- [ ] Pause, maintenance, backfill và lịch ngày nghỉ có trạng thái kiểm soát rõ ràng.
- [ ] Nhãn metric ổn định, cardinality thấp và không chứa định danh run hoặc dữ liệu nhạy cảm.
- [ ] Alert có owner, severity, phạm vi, deadline, dashboard và runbook.
- [ ] Grouping gom đúng pipeline; inhibition không che sự cố độc lập.
- [ ] Receiver và lịch trực đã được kiểm tra bằng thông báo thử.
- [ ] Runbook có bước phục hồi an toàn, xác minh dữ liệu và bù các kỳ bị bỏ lỡ.
- [ ] Đã kiểm thử các trường hợp thành công, thất bại, không trigger, trễ, treo, pause và mất telemetry.

Một cảnh báo tác vụ nền có thể hành động phải trả lời được bốn điều: **job nào đáng lẽ phải hoàn tất, deadline đã qua bao lâu, dữ liệu hoặc consumer nào đang bị ảnh hưởng và ai cần làm bước gì tiếp theo**. Khi lịch, kết quả thực thi và độ mới dữ liệu được đo riêng nhưng liên kết với nhau, đội vận hành có thể phát hiện cả lỗi rõ ràng lẫn những lần chạy âm thầm bị bỏ lỡ.
