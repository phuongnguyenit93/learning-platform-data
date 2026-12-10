# Giữ log, metric và trạng thái cuối cùng như artifact

Một reliability test có thể chạy hàng chục phút, tiêm lỗi vào dependency, quan sát failover rồi kiểm tra phục hồi. Nếu runner kết thúc và log tạm bị xóa, metric chỉ còn trên dashboard ngắn hạn hoặc trạng thái cuối không được lưu, nhóm sẽ không thể giải thích vì sao lần chạy đạt hay thất bại. Một kết quả chỉ có giá trị vận hành khi bằng chứng của nó vẫn có thể truy xuất sau khi job CI kết thúc.

Vì vậy, pipeline cần thu thập và lưu **log, metric, trace, metadata của lần chạy và trạng thái cuối cùng** thành một bộ artifact gắn với cùng run ID. Artifact phải đủ để người khác xác định test đã chạy phiên bản nào, fault nào đã được tiêm, workload ra sao, điều gì xảy ra, kết quả được phân loại thế nào và bằng chứng nào hỗ trợ kết luận.

Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, việc lưu bằng chứng hỗ trợ đánh giá SLI/SLO, lỗi dependency, quá tải, soak test, fault injection, failover và phục hồi theo RTO/RPO. Bài học này tập trung vào cách thiết kế collection trong CI để bằng chứng vẫn được giữ khi test fail, bị hủy hoặc runner gặp sự cố.

## 1. Vì sao phải lưu bằng chứng như artifact

Log trên console thường chỉ tồn tại trong thời gian lưu của job. Metric có thể được đẩy đến hệ thống quan sát nhưng bị ghi đè theo retention; trace có thể bị sampling; trạng thái cuối có thể chỉ là một dấu X màu đỏ trong giao diện CI. Những tín hiệu đó hữu ích khi theo dõi trực tiếp, nhưng chưa chắc đủ để điều tra sau vài ngày hoặc so sánh giữa các lần chạy.

Artifact là đầu ra được lưu bền vững và gắn với một lần thực thi. Với reliability test, artifact thường bao gồm:

- **Run manifest:** định danh, thời gian, phiên bản, cấu hình, topology, workload và fault profile.
- **Logs:** log của test runner, service, fault injector, load generator, collector và quy trình recovery.
- **Metrics:** chuỗi thời gian, histogram, kết quả tổng hợp, SLI/SLO và trạng thái tài nguyên.
- **Traces:** trace/span liên quan đến request lỗi, request chậm, failover và recovery.
- **Event timeline:** các mốc baseline, fault start/end, detection, failover, service restore và data reconciliation.
- **Data validation:** kết quả đối soát transaction/event, invariant và RPO.
- **Final status:** kết quả test, trạng thái pipeline, exit code, điều kiện dừng và lý do kết luận.
- **Artifact manifest/checksum:** danh sách file, kích thước, định dạng, hash và thông tin lưu trữ.

Lưu bằng chứng giúp tái dựng nguyên nhân, so sánh regression, kiểm tra lại kết luận và cung cấp dữ liệu cho post-incident review. Artifact cũng giúp phân biệt lỗi sản phẩm với lỗi của test harness hoặc hạ tầng CI.

## 2. Phân biệt kết quả test và trạng thái job CI

Không nên dùng một trường trạng thái duy nhất để diễn tả mọi việc đã xảy ra. Có ít nhất ba lớp trạng thái:

1. **Test result:** kết luận của kịch bản reliability, ví dụ `PASS`, `FAIL` hoặc `INCONCLUSIVE`.
2. **Execution status:** test runner thực sự kết thúc ra sao, ví dụ `COMPLETED`, `TIMED_OUT`, `CANCELLED` hoặc `CRASHED`.
3. **Pipeline/job status:** CI job và các bước hậu xử lý hoàn tất hay không, ví dụ `SUCCESS`, `FAILED`, `CANCELLED` hoặc `ARTIFACT_UPLOAD_FAILED`.

Ba lớp có thể khác nhau. Một test có kết quả `FAIL` nhưng runner và upload artifact đều hoàn tất; pipeline có thể được đánh dấu failed để chặn phát hành. Một test bị cancel trước khi thu đủ dữ liệu có thể là `INCONCLUSIVE`, trong khi job CI là `CANCELLED`. Một test result đã được ghi nhưng bước upload artifact thất bại thì pipeline không thể báo rằng bằng chứng đã được lưu đầy đủ.

| Test result | Execution status | Pipeline status | Diễn giải |
|---|---|---|---|
| PASS | COMPLETED | SUCCESS | Kịch bản đạt và bằng chứng được lưu |
| FAIL | COMPLETED | FAILED | Có tiêu chí reliability bị vi phạm; log/metric vẫn phải được upload |
| INCONCLUSIVE | CANCELLED | CANCELLED | Không đủ dữ liệu để kết luận; lưu phần bằng chứng đã có và lý do hủy |
| INCONCLUSIVE | CRASHED | FAILED | Runner gặp sự cố trước khi kết luận; giữ artifact từng phần và trạng thái crash |
| PASS/FAIL đã xác định | COMPLETED | FAILED | Test đã kết luận nhưng bước hậu xử lý hoặc upload artifact thất bại |

Không chuyển `INCONCLUSIVE` thành `PASS` chỉ vì pipeline không tìm thấy lỗi. Cũng không ghi `FAIL` cho sản phẩm khi nguyên nhân thực tế là load generator hoặc collector bị lỗi; phải lưu execution status và bằng chứng về tính hợp lệ của lần chạy.

## 3. Dùng một run ID chung để liên kết toàn bộ artifact

Mỗi lần test cần một định danh duy nhất, ví dụ `reliability-run-20261210-0042`. ID này được tạo trước khi bắt đầu workload và truyền đến các thành phần cần phát sinh telemetry.

Các định danh liên quan có phạm vi khác nhau:

| Định danh | Phạm vi | Dùng để liên kết |
|---|---|---|
| `test_run_id` | Toàn bộ lần chạy CI/reliability test | Manifest, log, metric annotation, trace attribute, status và artifact index |
| `scenario_id` | Một kịch bản trong lần chạy | Fault type, workload và acceptance criteria |
| `attempt_id` | Một lần lặp | Phân biệt retry của test run hoặc lần chạy độc lập |
| `fault_id` | Một fault event | Injector log, timeline, metric và trace trong cửa sổ fault |
| `trace_id` / `span_id` | Một request và các bước xử lý | Nối trace với log và exemplar metric |
| `request_id` / `transaction_id` | Một thao tác hoặc giao dịch nghiệp vụ | Đối soát kết quả, duplicate và missing writes |

Không dùng `trace_id` làm run ID: một lần chạy thường chứa nhiều request và nhiều trace. Cũng không đưa ID duy nhất của từng request thành label cho mọi metric vì cardinality có thể tăng rất nhanh. Dùng run ID trong manifest/log/trace và annotation hoặc exemplar để nối từ metric sang trace.

Metadata nên được tạo trước khi chạy và không thay đổi trong suốt lần test. Nếu test được chạy lại, tạo `attempt_id` mới và giữ quan hệ với run hoặc pipeline ID cha để không trộn bằng chứng của hai lần chạy.

## 4. Thiết kế bộ artifact có cấu trúc

Một cấu trúc thư mục rõ ràng giúp tìm bằng chứng mà không cần đọc hết log thô:

```text
reliability-run-20261210-0042/
  manifest.json
  final-status.json
  artifact-index.json
  checksums.sha256
  logs/
    test-runner.log
    fault-injector.jsonl
    load-generator.log
    service-events.jsonl
    collector.log
  metrics/
    raw-timeseries.ndjson
    summary.json
    slo-evaluation.json
  traces/
    trace-index.json
    selected-traces.json
  timeline/
    events.jsonl
    recovery-timeline.json
  validation/
    transaction-reconciliation.json
    data-invariants.json
    rto-rpo.json
```

Đây là cấu trúc gợi ý; có thể điều chỉnh theo dung lượng, backend telemetry và quy định lưu trữ. Nếu metric được lưu trong hệ thống time-series bên ngoài, artifact nên chứa truy vấn, time range, labels, snapshot/export hoặc tham chiếu bất biến đủ để truy xuất lại. Chỉ lưu URL dashboard có thể không đủ nếu dashboard hoặc dữ liệu nền hết hạn.

Nên có `artifact-index` liệt kê từng file, loại dữ liệu, kích thước, định dạng, checksum và mô tả. Nhờ đó, consumer có thể phát hiện artifact bị thiếu và biết phần bằng chứng nào không được tạo ra.

## 5. Thu thập log kể cả khi test thất bại

Một lỗi reliability thường làm chính tiến trình test kết thúc bất thường. Vì vậy, collection phải được đặt trong bước hậu xử lý có điều kiện chạy sau cả success lẫn failure, và cố gắng chạy khi job bị cancel theo khả năng của CI provider.

Các nguồn log cần cân nhắc:

- Test runner: tham số, assertion, exception, test case và exit code.
- Load generator: offered load, request đã gửi, request bị trễ, achieved throughput và lỗi phía generator.
- Fault injector: target, `fault_id`, thời điểm bắt đầu/kết thúc, cường độ và kết quả tác động.
- Service/container: lỗi dependency, retry, circuit breaker, failover, restart và recovery events.
- Telemetry collector: scrape/export errors, dropped spans/logs, buffer overflow và trạng thái kết nối backend.
- Data validation: transaction ID, reconciliation result, missing/duplicate record và invariant violations.
- CI runner/orchestrator: timeout, cancellation, signal, container exit và resource exhaustion.

Log nên ở định dạng có cấu trúc, timestamp UTC và có `test_run_id`, `scenario_id`, service/version cùng correlation ID khi có. Tránh chỉ lưu console output đã bị cắt ngắn; nếu có thể, giữ file log gốc và thêm bản summary để đọc nhanh.

### Thu thập trong khối hậu xử lý

Pipeline thường cung cấp cơ chế như `always`, `finally`, `post` hoặc job phụ thuộc luôn chạy sau test. Cú pháp khác nhau theo CI provider, nhưng nguyên tắc là bước thu thập phải chạy khi test pass hoặc fail. Cần xác minh hành vi thực tế với cancellation, timeout và runner crash; không giả định mọi hook đều chạy sau khi máy runner bị mất đột ngột.

Pseudocode trung lập nền tảng:

```yaml
steps:
  - name: Run reliability scenario
    action: execute-test

  - name: Collect logs, metrics and final state
    run_when: always_after_test_step
    action: export-evidence

  - name: Upload evidence bundle
    run_when: always_after_test_step
    action: upload-artifacts
```

Đây là mô tả logic, không phải cấu hình chạy trực tiếp cho một CI provider cụ thể. Hãy ánh xạ `run_when` sang cơ chế hậu xử lý của nền tảng đang dùng và kiểm tra cả các trạng thái cancel/timeout.

## 6. Lưu metric đủ để tái dựng diễn biến

Một ảnh chụp dashboard ở cuối test thường không đủ cho reliability analysis. Cần giữ chuỗi thời gian hoặc export dữ liệu có thể phân tích lại cho toàn bộ cửa sổ baseline, fault và recovery.

Các metric thường cần:

- Request rate, error rate, success rate và p95/p99 latency.
- Offered arrival rate, achieved throughput và generator scheduling delay.
- Retry count, timeout, connection reset và circuit breaker state.
- Queue depth, oldest message age, enqueue/dequeue rate và drain rate.
- CPU, memory, disk/network I/O, worker/connection pool utilization.
- Replication lag, data age, replica/leader state và quorum events.
- Recovery duration, service restore timestamp và data reconciliation status.

Với histogram, lưu bucket/count/sum hoặc định dạng export giữ được phân phối; không chỉ lưu một giá trị percentile đã tổng hợp. Cần ghi rõ đơn vị, sampling interval, labels và cách tính SLI. Nếu hệ thống quan sát chỉ giữ metric trong thời gian ngắn, export phần time range liên quan trước khi retention xóa dữ liệu.

Không xuất mọi label cardinality cao một cách không kiểm soát. Ưu tiên labels ổn định như service, region, endpoint, status class và scenario type. `test_run_id` nên được dùng qua annotation, metadata hoặc cơ chế exemplar nếu backend hỗ trợ.

## 7. Giữ trace và liên kết log với trace

Trace hữu ích để giải thích một request chậm hoặc lỗi qua nhiều service. Với reliability test, nên giữ:

- Trace lỗi, timeout và request vượt ngưỡng latency.
- Trace đại diện trong baseline để so sánh với fault/recovery.
- Trace của request đi qua failover hoặc dependency fallback.
- Trace liên quan đến transaction được đối soát hoặc nghi ngờ mất/trùng.
- Trace context của message producer/consumer nếu kịch bản bất đồng bộ.

Ghi `trace_id` và `span_id` trong log có cấu trúc. Ghi `test_run_id`, `scenario_id` và `fault_id` trong resource/span attributes phù hợp. Nếu tracing dùng sampling, lưu sampling policy và số span bị drop. Với test quan trọng, có thể tăng sampling trong phạm vi và thời gian giới hạn để giữ trace cần điều tra, nhưng phải theo dõi tải mà telemetry tạo ra.

Không lưu toàn bộ payload request nếu payload chứa thông tin cá nhân, credential hoặc dữ liệu nhạy cảm. Thay vào đó, giữ ID an toàn, loại thao tác, dependency và trạng thái lỗi đủ để nối các nguồn bằng chứng.

## 8. Ghi trạng thái cuối cùng một cách tường minh

File `final-status` nên được tạo cho mọi lần chạy, kể cả khi test chưa thể kết luận. Nó không chỉ chứa `passed: true/false`; cần ghi kết quả và bối cảnh.

Các trường gợi ý:

- Run/pipeline/job ID, scenario, attempt và thời gian bắt đầu/kết thúc.
- Test result: PASS, FAIL hoặc INCONCLUSIVE.
- Execution status: COMPLETED, TIMED_OUT, CANCELLED hoặc CRASHED.
- Pipeline status và exit code của từng bước quan trọng.
- Acceptance criteria, giá trị quan sát và tiêu chí bị vi phạm.
- Fault injection status và bằng chứng fault đã thực sự tác động.
- SLI/SLO, RTO/RPO và data reconciliation result.
- Lý do kết luận, điều kiện dừng và giới hạn dữ liệu.
- Danh sách artifact đã upload và lỗi upload nếu có.

Ví dụ JSON:

```json
{
  "test_run_id": "reliability-run-20261210-0042",
  "scenario_id": "dependency-failover",
  "attempt_id": "attempt-01",
  "test_result": "FAIL",
  "execution_status": "COMPLETED",
  "pipeline_status": "FAILED",
  "exit_code": 1,
  "fault_verified": true,
  "acceptance": {
    "checkout_success_rate": "PASS",
    "end_to_end_p99": "FAIL",
    "data_invariants": "PASS"
  },
  "recovery": {
    "service_restored": true,
    "rto_result": "PASS",
    "rpo_result": "PASS"
  },
  "artifact_upload": "SUCCESS",
  "reason": "p99 exceeded the approved threshold during the fault window"
}
```

Ví dụ minh họa cấu trúc. Trong hệ thống thực, dùng schema và enum thống nhất, timestamp đầy đủ và giá trị đo thực tế thay cho nhãn rút gọn nếu cần audit.

### Không để bước upload che mất exit code gốc

Một lỗi thường gặp là lệnh upload artifact chạy sau test và vô tình ghi đè exit code của test. Cần lưu exit code của từng bước riêng, giữ `test_result` độc lập và tổng hợp pipeline status theo policy. Nếu test FAIL nhưng upload thành công, kết quả test vẫn FAIL. Nếu test PASS nhưng upload bắt buộc thất bại, pipeline có thể FAILED vì không đáp ứng yêu cầu lưu bằng chứng; không đổi test result thành FAIL nếu chưa có lỗi sản phẩm.

## 9. Thu thập khi cancel, timeout hoặc runner crash

`always`/`finally` thường chỉ đảm bảo bước hậu xử lý chạy khi runner còn sống và CI còn điều phối được job. Nếu máy runner mất nguồn, container bị kill cứng hoặc workspace bị xóa, bước hậu xử lý có thể không chạy.

Để giảm mất bằng chứng:

- Stream log và telemetry đến backend ngoài runner trong lúc test chạy, thay vì chỉ ghi file cục bộ.
- Flush log theo chu kỳ và khi chuyển pha quan trọng; tránh giữ toàn bộ dữ liệu trong buffer đến cuối.
- Ghi event `phase_started`, `fault_started`, `fault_ended` và `recovery_verified` ngay khi xảy ra.
- Dùng collector/sidecar hoặc service độc lập nếu kiến trúc cho phép; theo dõi heartbeat và dropped data.
- Tạo checkpoint hoặc partial manifest định kỳ để nhận biết lần chạy bị gián đoạn.
- Có job hậu xử lý độc lập tìm run chưa có final status và đánh dấu execution status phù hợp.
- Giữ file cục bộ cho đến khi upload được xác nhận; retry upload có giới hạn và checksum để phát hiện lỗi truyền.

Nếu runner crash trước khi tạo final status, một reconciler bên ngoài có thể tạo trạng thái `INCONCLUSIVE` với `execution_status: CRASHED`, nhưng cần ghi rõ trạng thái đó do reconciler suy ra từ CI event/heartbeat. Không tự điền PASS hoặc FAIL khi không có bằng chứng.

## 10. Tính toàn vẹn và tính bất biến của artifact

Artifact có thể bị thiếu, hỏng hoặc thay đổi sau khi upload. Để bảo đảm tính toàn vẹn:

1. Tạo danh sách file sau khi collection hoàn tất.
2. Tính hash/checksum cho từng file và ghi vào artifact index.
3. Upload artifact cùng manifest và checksum.
4. Xác minh số lượng file, kích thước và hash sau upload nếu backend hỗ trợ.
5. Lưu artifact ở nơi có quyền truy cập hạn chế; dùng versioning/object lock/immutable retention nếu yêu cầu audit cần.
6. Không ghi đè artifact của run cũ; mỗi attempt có namespace riêng.
7. Ghi lại upload status, storage reference và thời điểm xác nhận.

Checksum phát hiện thay đổi bytes so với giá trị tham chiếu; nó không tự bảo đảm ai đã tạo artifact. Nếu cần nguồn gốc đáng tin, kiểm soát danh tính pipeline, quyền ghi, chữ ký manifest hoặc provenance theo chính sách tổ chức.

## 11. Bảo mật và quyền riêng tư của bằng chứng

Log, trace và metric có thể chứa dữ liệu nhạy cảm dù mục tiêu ban đầu chỉ là điều tra lỗi. Ví dụ, URL có query token, header authorization, email, số điện thoại, payload thanh toán hoặc SQL chứa dữ liệu thật.

Trước khi lưu artifact:

- Redact credential, token, cookie, private key và secret trước khi ghi hoặc trước khi upload.
- Không đưa dữ liệu cá nhân/production payload vào artifact nếu không có cơ sở và kiểm soát phù hợp.
- Ưu tiên synthetic data, ID giả và payload tối thiểu.
- Giới hạn quyền đọc artifact theo project/role; tránh link công khai hoặc token truy cập dài hạn.
- Mã hóa khi truyền và khi lưu theo chính sách nền tảng.
- Thiết lập retention theo mục đích: debug ngắn hạn, regression trend hoặc audit/DR evidence.
- Ghi audit cho việc tải xuống hoặc chia sẻ artifact nhạy cảm.
- Không đưa secret vào manifest, tên file, label metric hoặc thông báo lỗi.

Redaction phải giữ được khả năng liên kết. Ví dụ, có thể thay email bằng một mã định danh test ổn định để nối log với transaction mà không lộ giá trị gốc. Kiểm tra cả log ứng dụng, test runner, fault injector và load generator; một nguồn phụ cũng có thể vô tình ghi secret.

## 12. Retention, dung lượng và khả năng truy xuất

Reliability test có thể tạo lượng telemetry lớn, đặc biệt với soak test hoặc high-load test. Không nên lưu mọi thứ vô thời hạn, nhưng cũng không nên xóa bằng chứng trước khi điều tra hoặc so sánh hoàn tất.

Thiết kế retention theo loại dữ liệu:

| Artifact | Nội dung | Chính sách có thể áp dụng |
|---|---|---|
| Final status và run manifest | Kết luận, phiên bản, cấu hình, run ID | Lưu lâu hơn log thô để tra cứu lịch sử |
| Summary metric/SLO | Percentile, error rate, throughput, RTO/RPO | Lưu đủ lâu để phân tích xu hướng và regression |
| Raw metric | Chuỗi thời gian chi tiết | Retention theo dung lượng và độ cần thiết điều tra |
| Log/trace chi tiết | Sự kiện, span và lỗi | Retention ngắn hơn hoặc sampling có kiểm soát |
| Data reconciliation | Kết quả invariant, ID và sai lệch | Theo chính sách kiểm toán và dữ liệu của tổ chức |
| Artifact index/checksum | Danh sách và tính toàn vẹn file | Lưu cùng final status để xác minh bundle |

Ghi rõ retention class, ngày hết hạn và lý do giữ. Với dữ liệu rất lớn, có thể giữ summary và trace/log được chọn lâu hơn, còn raw telemetry được giữ theo cửa sổ ngắn. Tuy nhiên, summary phải đủ metadata để truy lại artifact gốc khi còn trong retention.

Tên artifact nên chứa hoặc liên kết tới project, run ID, scenario và attempt. Tránh tên chung như `latest.zip` vì lần chạy sau có thể ghi đè và làm mất khả năng truy xuất.

## 13. Quy trình CI thu thập và upload bằng chứng

Một pipeline reliability test có thể tổ chức theo luồng sau:

```mermaid
flowchart TD
    A[Create run manifest] --> B[Start log/metric/trace collection]
    B --> C[Run baseline and workload]
    C --> D[Inject fault and observe]
    D --> E[Run recovery and data validation]
    E --> F[Write test result and execution status]
    F --> G[Export logs, metrics, traces and timeline]
    G --> H[Redact and validate artifact set]
    H --> I[Generate index and checksums]
    I --> J[Upload and verify durable storage]
    J --> K[Finalize pipeline status]
```

Thứ tự quan trọng là collection phải bắt đầu trước workload và fault, còn upload phải chạy sau khi có thể export dữ liệu. Final status nên được ghi kể cả khi test thất bại. Pipeline chỉ nên kết thúc sau khi trạng thái lưu artifact đã được xác định.

Quy trình đề xuất:

1. Tạo `test_run_id` và manifest; lưu commit, image digest, config revision, topology, workload và fault plan.
2. Khởi động log/metric/trace collector; kiểm tra heartbeat và quyền ghi.
3. Chạy test; đánh dấu các pha và fault event bằng timestamp cùng ID.
4. Thu kết quả test, exit code, SLI/SLO, RTO/RPO và data reconciliation.
5. Trong bước hậu xử lý luôn chạy, flush/đóng exporter, export dữ liệu và thu log của runner.
6. Redact dữ liệu nhạy cảm, kiểm tra artifact không rỗng và tạo summary.
7. Tạo artifact index/checksum, upload lên storage bền vững.
8. Xác minh upload; ghi storage reference và upload status vào final status.
9. Đặt pipeline status theo cả test result và yêu cầu artifact, giữ nguyên từng trạng thái thành phần.

## 14. Ví dụ thực hành: fault injection làm test thất bại

Giả sử CI chạy kịch bản làm inventory service tăng latency. Test runner phát workload checkout, fault injector ghi `fault_id`, service phát log và trace, collector xuất metric. Trong fault window, p99 vượt ngưỡng; test kết thúc với exit code khác 0.

Một pipeline thiết kế đúng vẫn thực hiện các bước hậu xử lý:

- Thu log runner để biết assertion nào thất bại và exit code.
- Thu fault injector log để xác minh latency đã tác động đúng service và đúng thời gian.
- Export metric từ baseline, fault và recovery để thấy p99, error rate, retry và queue.
- Lưu trace của request chậm và log có cùng `trace_id`/`test_run_id`.
- Lưu kết quả reconciliation để xác nhận có hay không reservation/payment trùng.
- Ghi `test_result: FAIL`, `execution_status: COMPLETED`, `pipeline_status: FAILED` và lý do p99 vượt ngưỡng.
- Tạo checksum, upload artifact và xác minh bundle có thể tải lại.

Nếu bước upload thành công, lần chạy thất bại vẫn có bộ bằng chứng đầy đủ để điều tra. Nếu collector mất dữ liệu và không thể đánh giá tác động, final status phải phản ánh `INCONCLUSIVE` hoặc giới hạn bằng chứng; không được biến việc không thấy lỗi thành PASS.

## 15. Mẫu manifest và final status

Mẫu sau minh họa cách liên kết metadata, trạng thái và artifact. Tên trường có thể điều chỉnh theo schema CI, nhưng ý nghĩa cần thống nhất.

```yaml
reliability_ci_artifact:
  test_run_id: reliability-run-20261210-0042
  pipeline:
    provider: approved-ci-provider
    pipeline_id: pipeline-reference
    job_id: job-reference
    attempt_id: attempt-01
  source:
    commit: approved-commit
    application_image_digest: approved-image-digest
    config_revision: approved-config-revision
  scenario:
    scenario_id: inventory-latency
    workload_profile: approved-workload
    fault_id: inventory-fault-01
  timestamps:
    started_at: approved-utc-timestamp
    fault_started_at: approved-utc-timestamp
    fault_ended_at: approved-utc-timestamp
    finished_at: approved-utc-timestamp
  result:
    test_result: FAIL
    execution_status: COMPLETED
    pipeline_status: FAILED
    exit_code: 1
    reason: approved-threshold-exceeded
  recovery:
    service_restored: true
    rto_result: PASS
    rpo_result: PASS
    reconciliation: PASS
  artifacts:
    - path: logs/test-runner.log
      sha256: checksum-value
    - path: metrics/summary.json
      sha256: checksum-value
    - path: timeline/recovery-timeline.json
      sha256: checksum-value
  upload:
    status: SUCCESS
    storage_reference: immutable-artifact-reference
    retention_class: approved-retention
```

Các giá trị trên chỉ là ví dụ minh họa. Không đưa credential hoặc dữ liệu nhạy cảm vào manifest. Nếu một file không được tạo, artifact index cần ghi trạng thái `missing` cùng lý do thay vì giả vờ bundle đầy đủ.

## 16. Kiểm tra tính đầy đủ của artifact trước khi kết thúc job

Một bước validation cuối nên kiểm tra:

- Có manifest và final status cho đúng `test_run_id` không?
- Có log runner, load generator và fault injector nếu các thành phần đó đã chạy không?
- Có metric cho toàn bộ cửa sổ baseline/fault/recovery không?
- Có event timeline và mốc recovery không?
- Có dữ liệu validation/reconciliation nếu kịch bản có yêu cầu kiểm tra dữ liệu không?
- Mỗi file có kích thước hợp lệ, định dạng đọc được và checksum không?
- Artifact index có phản ánh file thiếu, file rỗng và lỗi exporter không?
- Upload có được xác nhận và storage reference có thể truy xuất theo quyền không?
- Final status có phân biệt test result, execution status và pipeline status không?

Validation không nên yêu cầu một file không liên quan đến kịch bản. Thay vào đó, manifest cần chỉ rõ artifact nào là bắt buộc theo scenario. Ví dụ, test chỉ kiểm tra timeout không nhất thiết có transaction reconciliation; test failover database thì bằng chứng dữ liệu và RTO/RPO là bắt buộc.

## 17. Những sai lầm thường gặp

- **Chỉ lưu console log.** Bỏ mất metric time series, trace và trạng thái dữ liệu cần để giải thích kết quả.
- **Chỉ upload khi test pass.** Lần chạy FAIL thường là lần cần bằng chứng nhất.
- **Dựa vào hook `always` mà không kiểm tra cancel/crash.** Runner mất đột ngột có thể không chạy được hậu xử lý.
- **Không dùng run ID chung.** Log, metric và trace của nhiều lần chạy có thể bị ghép nhầm.
- **Chỉ lưu ảnh dashboard.** Không thể truy vấn lại dữ liệu hoặc tính percentile theo cách khác.
- **Để upload ghi đè exit code test.** Kết quả test và trạng thái artifact bị nhầm lẫn.
- **Không kiểm tra checksum hoặc upload result.** File có thể bị thiếu/hỏng dù job báo upload xong.
- **Không redaction trước khi lưu.** Artifact có thể làm lộ token, secret hoặc dữ liệu cá nhân.
- **Retention quá ngắn hoặc không có quy tắc.** Bằng chứng biến mất trước khi điều tra hoặc so sánh regression.
- **Ghi final status quá sớm.** Status nói PASS trong khi data reconciliation hoặc upload chưa hoàn tất.

Giữ log, metric và trạng thái cuối cùng như artifact biến một lần reliability test thành bằng chứng có thể kiểm tra lại. Mỗi bundle cần định danh chung, đủ dữ liệu theo kịch bản, trạng thái test/execution/pipeline tách biệt, checksum, quyền truy cập và retention rõ ràng. Đặc biệt, collection và upload phải được thiết kế để vẫn giữ được phần bằng chứng quan trọng khi test fail hoặc bị gián đoạn; nhờ đó nhóm có thể điều tra lỗi, xác minh SLI/SLO, đo phục hồi và đưa ra quyết định dựa trên dữ liệu có thể truy xuất.
