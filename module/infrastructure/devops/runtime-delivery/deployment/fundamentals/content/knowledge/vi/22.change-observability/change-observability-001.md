# Kết hợp nhật ký, số đo và dấu vết yêu cầu để đánh giá phiên bản

Sau khi phát hành một phiên bản, nhóm vận hành cần biết thay đổi đó có cải thiện hệ thống hay đang tạo ra lỗi mới. Một dashboard chỉ hiển thị CPU bình thường chưa đủ để chứng minh luồng nghiệp vụ hoạt động; một log báo lỗi đơn lẻ chưa cho biết lỗi ảnh hưởng bao nhiêu request; một trace chậm chưa nói rõ vấn đề có xuất hiện trên mọi phiên bản hay chỉ ở canary. Để đánh giá release có căn cứ, cần kết hợp **logs**, **metrics** và **traces** với metadata về phiên bản và lần triển khai.

Ba loại telemetry bổ sung cho nhau. Logs ghi lại sự kiện cụ thể và ngữ cảnh tại thời điểm xảy ra; metrics cho biết xu hướng và mức độ phổ biến theo thời gian; traces thể hiện đường đi của một request qua nhiều thành phần. Khi chúng dùng chung định danh release, service, environment và trace/request ID, nhóm có thể chuyển từ dấu hiệu tổng quan đến nguyên nhân cụ thể, rồi quyết định tiếp tục rollout, tạm dừng hay phục hồi.

## 1. Ba tín hiệu quan sát bổ sung cho nhau

### Logs: điều gì đã xảy ra?

Log là bản ghi sự kiện do ứng dụng, runtime, proxy hoặc nền tảng phát ra. Một log hữu ích cho điều tra thường có thời điểm, mức độ nghiêm trọng, service, môi trường, phiên bản, thông điệp và định danh tương quan.

Ví dụ, log có thể cho biết một request tạo đơn bị từ chối vì schema validation, một kết nối database timeout hoặc một lần migration bỏ qua bản ghi không hợp lệ. Log cung cấp chi tiết và ngữ cảnh, nhưng số lượng log lớn khiến khó đánh giá xu hướng nếu không tổng hợp.

### Metrics: vấn đề phổ biến đến mức nào?

Metric là số đo được thu thập theo thời gian, thường dưới dạng counter, gauge hoặc histogram. Chúng giúp theo dõi request rate, error rate, latency, saturation, số lần restart, queue lag và các chỉ số nghiệp vụ.

Metrics giúp trả lời liệu lỗi có tăng sau deployment hay không, latency p95 có vượt SLO không và canary có khác stable không. Chúng thường phù hợp để xây dashboard và alert, nhưng không lưu đầy đủ chi tiết của từng request.

### Traces: request đã đi qua đâu?

Distributed trace biểu diễn một request hoặc transaction qua nhiều service. Trace gồm các span có quan hệ cha-con, thời gian bắt đầu/kết thúc, operation, service và thuộc tính liên quan. Nó giúp xác định request chậm ở gateway, service ứng dụng, database hay dependency bên ngoài.

Trace rất hữu ích khi lỗi xuất hiện trong hệ thống nhiều dịch vụ. Tuy nhiên, không phải mọi request đều nhất thiết được lấy mẫu và trace không thay thế log nghiệp vụ hoặc metric tổng hợp.

| Tín hiệu | Trả lời câu hỏi | Phù hợp để |
|---|---|---|
| Logs | Điều gì đã xảy ra trong một sự kiện cụ thể? | Điều tra lỗi, xem ngữ cảnh, xác định dữ liệu đầu vào đã được kiểm soát |
| Metrics | Sự kiện xảy ra thường xuyên đến mức nào và xu hướng ra sao? | Dashboard, alert, so sánh trước/sau và theo version |
| Traces | Một request đi qua những thành phần nào và mất thời gian ở đâu? | Phân tích latency, dependency và lỗi xuyên dịch vụ |

Không có tín hiệu nào đủ mạnh nếu đứng riêng. Metric báo error rate tăng sẽ cho biết có vấn đề; trace giúp khoanh vùng service chậm; log của span hoặc request tương ứng có thể giải thích lỗi cụ thể.

## 2. Gắn telemetry với metadata của release

Để đánh giá một phiên bản, telemetry phải cho biết dữ liệu thuộc release nào. Các thuộc tính nên được chuẩn hóa giữa log, metric và trace:

- `service.name`: tên service hoặc workload.
- `service.version`: phiên bản ứng dụng hoặc release version.
- `deployment.environment`: development, staging hoặc production.
- `deployment.id` hoặc `release.id`: định danh lần triển khai.
- `artifact.digest`: digest bất biến của artifact nếu hệ thống telemetry cho phép ghi nhận an toàn.
- `region`, `cluster` hoặc `namespace`: vị trí vận hành cần thiết cho việc phân đoạn.
- `trace_id` và `span_id`: định danh liên kết các sự kiện trong cùng request.
- `route`, `operation` hoặc loại nghiệp vụ: tên operation đã chuẩn hóa, không chứa dữ liệu nhạy cảm.

Không nhất thiết mọi hệ thống dùng đúng các tên trường trên, nhưng cần có một quy ước chung và mapping rõ ràng. Nếu service A ghi `version`, service B ghi `build` còn gateway không ghi phiên bản backend, việc đối chiếu telemetry sẽ khó và dễ tạo kết luận sai.

Release ID nên được gắn vào deployment event và cấu hình runtime khi instance khởi động. Artifact digest giúp phân biệt hai gói có thể dùng cùng tag hiển thị nhưng nội dung khác nhau. Không đưa toàn bộ commit metadata hoặc thông tin nội bộ nhạy cảm vào endpoint công khai chỉ để phục vụ quan sát.

## 3. Tương quan logs, metrics và traces

Một luồng điều tra thường bắt đầu từ metric tổng hợp, đi đến trace đại diện, rồi xem log có cùng trace hoặc request ID.

```mermaid
flowchart TD
    A[Deployment event: release 4.2.0] --> B[Metrics by service version]
    B --> C{Error rate or latency changed?}
    C -- No --> D[Continue observation window]
    C -- Yes --> E[Select affected route or time window]
    E --> F[Open representative traces]
    F --> G[Find slow or failed spans]
    G --> H[Inspect correlated logs]
    H --> I[Identify code, config or dependency cause]
    I --> J[Continue, pause, rollback or roll forward]
```

Để liên kết được các tín hiệu:

- Gateway tạo hoặc tiếp nhận trace context và truyền tiếp theo chuẩn thống nhất.
- Các service tạo span con và giữ nguyên trace context qua lời gọi đồng bộ.
- Log trong request có `trace_id` hoặc `request_id` tương ứng.
- Metrics có label ổn định như service, environment, version và route đã chuẩn hóa.
- Deployment event ghi thời điểm, target, release ID và artifact digest.
- Dashboard cho phép chuyển từ metric sang trace, rồi từ trace sang log nếu backend hỗ trợ.

Với công việc bất đồng bộ, trace context có thể được truyền qua message header hoặc metadata của job. Cần xác định cách bắt đầu trace mới và liên kết với trace trước bằng span link khi quan hệ không phải một lời gọi đồng bộ đơn giản.

Không nên dùng trace ID làm label metric vì mỗi request có thể tạo một giá trị riêng, làm cardinality tăng rất nhanh. Trace ID phù hợp với log và trace; metrics nên dùng nhãn có tập giá trị hữu hạn.

## 4. Chọn metrics để đánh giá phiên bản

Metrics nên bao phủ cả tình trạng kỹ thuật và kết quả nghiệp vụ. Một số nhóm quan trọng:

### Golden signals

- **Traffic:** số request, message hoặc transaction theo thời gian.
- **Errors:** tỷ lệ request lỗi, timeout, exception hoặc job thất bại.
- **Latency:** thời gian xử lý, thường theo p50, p95 và p99 thay vì chỉ trung bình.
- **Saturation:** mức sử dụng CPU, memory, connection pool, queue hoặc I/O so với khả năng phục vụ.

### Tín hiệu triển khai

- Replica desired, available và ready.
- Thời gian startup, rollout duration và số lần restart.
- Số instance chưa đồng bộ hoặc chưa nhận được cấu hình.
- Tỷ lệ smoke test pass/fail và thời gian hoàn tất.
- Số lần retry, rollback, rollout pause hoặc deployment failure.

### Tín hiệu nghiệp vụ

- Tỷ lệ tạo đơn hoặc thanh toán thành công.
- Tỷ lệ hoàn tất workflow.
- Số job xử lý thành công, thất bại hoặc trễ.
- Tỷ lệ dữ liệu bị từ chối hoặc đưa vào quarantine.
- Số giao dịch trùng, đơn bị bỏ dở hoặc thao tác phải hoàn tác.

Một phiên bản có thể giữ error rate kỹ thuật thấp nhưng làm giảm conversion hoặc tăng số workflow bỏ dở. Vì vậy, không nên đánh giá release chỉ bằng CPU, memory và HTTP 5xx.

## 5. So sánh stable và canary một cách công bằng

Khi rollout theo canary, mục tiêu là xác định liệu phiên bản mới có hành vi khác đáng kể so với phiên bản ổn định trong điều kiện tương đương hay không.

Để so sánh có ý nghĩa:

- Phân đoạn metric theo `service.version` hoặc `release.id`.
- So sánh cùng route, method, loại giao dịch và region khi có thể.
- Dùng cùng khoảng thời gian hoặc cùng chu kỳ tải.
- Theo dõi cả số request và tỷ lệ lỗi; tỷ lệ từ mẫu rất nhỏ có thể dao động mạnh.
- Kiểm tra phân bố latency, đặc biệt p95/p99, thay vì chỉ xem trung bình.
- Xem xét traffic mix và tenant mix có khác nhau không.
- Xác định phiên bản backend thực tế của request, không chỉ dựa vào trọng số router đã cấu hình.

Ví dụ, canary chỉ nhận request đọc đơn giản còn stable nhận phần lớn giao dịch ghi thì so sánh error rate tổng hợp có thể không công bằng. Cần phân đoạn theo operation hoặc điều chỉnh cohort để hai nhóm có workload tương đồng.

Nếu canary nhận rất ít request, một lỗi nghiêm trọng có thể chưa xuất hiện trong mẫu. Cần kết hợp synthetic test, kiểm thử chức năng có chủ đích và thời gian quan sát đủ dài. Không nên coi vài request thành công là bằng chứng chắc chắn về độ ổn định.

## 6. Dùng SLO và error budget làm ngưỡng đánh giá

Service Level Indicator (SLI) là phép đo chất lượng dịch vụ, ví dụ tỷ lệ request thành công hoặc latency dưới ngưỡng. Service Level Objective (SLO) là mục tiêu đặt cho SLI trong một cửa sổ thời gian. Error budget là phần lỗi được phép trong mục tiêu đó.

Khi đánh giá release, có thể dùng các guardrail như:

- Tỷ lệ request thành công không thấp hơn ngưỡng đã định.
- p95 hoặc p99 latency không vượt giới hạn trong thời gian quan sát.
- Tỷ lệ giao dịch nghiệp vụ thành công không suy giảm quá mức cho phép.
- Saturation không duy trì ở vùng có nguy cơ gây sập hoặc queue backlog tăng liên tục.
- Không có lỗi dữ liệu nghiêm trọng hoặc vi phạm bảo mật.

Ngưỡng cụ thể phải dựa trên SLO của dịch vụ và mức rủi ro nghiệp vụ. Không nên sao chép một ngưỡng chung cho mọi service. Một endpoint nội bộ ít quan trọng và một API thanh toán cần tiêu chí khác nhau.

Error budget có thể giúp quyết định tốc độ phát hành. Nếu dịch vụ đã tiêu thụ gần hết budget, nhóm có thể tăng mức kiểm soát hoặc trì hoãn thay đổi không cấp thiết. Release gây burn rate cao là tín hiệu cần dừng mở rộng và điều tra.

## 7. Đánh dấu deployment event trên timeline

Dashboard cần thể hiện thời điểm các thay đổi quan trọng diễn ra. Deployment annotation giúp liên kết biến động metric với release:

- Bắt đầu và kết thúc rollout.
- Thời điểm từng region hoặc cohort nhận phiên bản mới.
- Thay đổi traffic weight.
- Thời điểm migration hoặc backfill bắt đầu/kết thúc.
- Lúc smoke test đạt hoặc thất bại.
- Sự kiện pause, rollback hoặc roll-forward.

Annotation nên chứa release ID, service, environment, target và người hoặc pipeline khởi tạo. Không cần đưa thông tin bí mật hoặc payload request vào event.

Khi xem biểu đồ trước/sau deployment, cần chú ý những thay đổi khác xảy ra cùng thời điểm như traffic peak, batch job, sự cố dependency hoặc thay đổi hạ tầng. Tương quan thời gian là bằng chứng để điều tra, nhưng chưa tự chứng minh deployment là nguyên nhân duy nhất.

## 8. Thiết kế log có cấu trúc và hữu ích

Log dạng cấu trúc giúp hệ thống truy vấn và lọc chính xác hơn so với thông điệp văn bản tự do. Một bản ghi minh họa:

```json
{
  "timestamp": "2026-12-02T09:30:15Z",
  "severity": "ERROR",
  "service": "orders-api",
  "version": "4.2.0",
  "environment": "production",
  "release_id": "rel-2026-1202-07",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "req-8f31",
  "route": "POST /orders",
  "error_code": "PAYMENT_PROVIDER_TIMEOUT",
  "message": "Payment authorization timed out"
}
```

Các giá trị trên chỉ minh họa. Log thực tế nên thống nhất tên trường, timestamp, severity và cách biểu diễn lỗi.

Một log tốt nên:

- Ghi sự kiện có ý nghĩa và có thể hành động.
- Phân biệt lỗi ứng dụng, lỗi dependency, lỗi cấu hình và lỗi đầu vào.
- Có context đủ để truy vấn nhưng không sao chép toàn bộ request payload.
- Ghi release/version để biết lỗi thuộc phiên bản nào.
- Có correlation ID để nối với trace và các log liên quan.
- Dùng severity nhất quán, tránh ghi mọi tình huống bình thường ở mức ERROR.
- Có sampling hoặc rate limit cho log lặp nhiều để tránh làm đầy hệ thống lưu trữ.

Không ghi password, access token, session cookie, secret, dữ liệu thẻ hoặc thông tin cá nhân không cần thiết. Cần redact dữ liệu nhạy cảm ở nguồn phát hoặc pipeline thu thập; chỉ xóa ở dashboard là chưa đủ nếu dữ liệu thô vẫn được lưu.

## 9. Tracing qua nhiều service

Trong kiến trúc phân tán, một request có thể đi qua gateway, orders-api, inventory, payment và message broker. Trace giúp nhìn toàn bộ chuỗi span và xác định nơi phát sinh latency hoặc lỗi.

Một trace có thể cho thấy:

- Gateway mất 12 ms để xác thực và định tuyến.
- Orders API mất 25 ms để kiểm tra request.
- Inventory mất 40 ms để giữ hàng.
- Payment provider mất 1.8 giây rồi timeout.
- Orders API retry thêm một lần và tổng request vượt deadline.

Nhìn riêng metric latency của orders-api có thể cho thấy request chậm nhưng chưa chỉ ra dependency nào gây ra. Trace làm rõ phần thời gian chờ nằm ở payment provider và giúp nhóm đánh giá liệu phiên bản mới thay đổi timeout hoặc retry behavior hay không.

Để trace hữu ích, cần truyền context qua HTTP, RPC và message header theo chuẩn tương thích. Khi một service không truyền context, trace bị đứt đoạn và khó liên kết. Với batch hoặc fan-out, dùng span link hoặc trace relationship phù hợp thay vì giả định mọi công việc đều nằm trong một chuỗi cha-con đơn giản.

## 10. Sampling và cardinality

Trace và log có thể tạo lượng dữ liệu lớn. Sampling giúp giảm chi phí lưu trữ và xử lý, nhưng cần bảo đảm vẫn thu được trace lỗi và request chậm.

Các cách thường dùng:

- Head-based sampling quyết định lấy mẫu sớm dựa trên xác suất hoặc thuộc tính ban đầu.
- Tail-based sampling quyết định sau khi đã quan sát trace, có thể ưu tiên giữ lỗi hoặc latency cao.
- Adaptive sampling điều chỉnh tỷ lệ theo tải hoặc policy.

Sampling cần được hiểu khi phân tích. Không thấy trace của một request không có nghĩa request không xảy ra. Nếu sampling thay đổi giữa stable và canary, so sánh số trace thô có thể sai lệch.

Cardinality cao cũng là rủi ro với metrics. Không dùng user ID, email, order ID, trace ID hoặc request ID làm label metric có số giá trị không giới hạn. Thay vào đó, dùng label hữu hạn như service, version, environment, route template, status class và region. ID chi tiết có thể được lưu trong log hoặc trace có kiểm soát.

## 11. Dashboard đánh giá một lần phát hành

Dashboard release nên giúp người vận hành trả lời nhanh ba câu hỏi: phiên bản nào đang chạy, hệ thống có khỏe không và thay đổi nào có thể giải thích biến động.

Một bố cục hữu ích gồm:

**Release context:** release ID, artifact digest, commit, environment, target, rollout stage và thời điểm deploy.

**Traffic and errors:** request rate, error rate, timeout, retry và phân đoạn stable/canary.

**Latency:** p50/p95/p99 theo route và version; có thể bổ sung histogram để xem phân bố.

**Saturation and capacity:** CPU, memory, throttling, connection pool, queue lag, database I/O và replica availability.

**Business outcomes:** giao dịch thành công, workflow hoàn tất, dữ liệu lỗi hoặc các chỉ số quan trọng với dịch vụ.

**Drill-down:** liên kết đến trace, log, deployment event, smoke test và change record.

Dashboard nên có khoảng thời gian so sánh trước và sau deployment, nhưng phải chú ý seasonality và thay đổi traffic. Nếu một dịch vụ có chu kỳ tải theo giờ hoặc ngày, so sánh với cùng khung thời gian lịch sử có thể hữu ích hơn so sánh vài phút liền kề.

## 12. Alerting và quyết định tiếp tục rollout

Alert nên kích hoạt khi một điều kiện có ý nghĩa vận hành vượt ngưỡng trong thời gian đủ để giảm nhiễu. Có thể dùng alert theo SLO burn rate, error rate, latency, saturation hoặc lỗi nghiệp vụ.

Trong rollout, có thể đặt guardrail cụ thể:

- Dừng tăng canary weight khi error rate hoặc latency vượt ngưỡng.
- Tự động pause khi readiness thất bại hoặc replica mới liên tục restart.
- Cảnh báo khi database connection hoặc queue lag tăng bất thường.
- Dừng rollout nếu smoke test critical fail.
- Yêu cầu người vận hành quyết định khi tín hiệu không đủ mẫu hoặc các metric mâu thuẫn.

Không nên tự động rollback chỉ dựa trên một spike metric ngắn nếu hệ thống có thể chịu dao động bình thường. Ngược lại, lỗi dữ liệu, vi phạm bảo mật hoặc thao tác phá hủy có thể yêu cầu dừng ngay dù tỷ lệ lỗi tổng thể thấp.

Quyết định nên kết hợp mức độ nghiêm trọng, phạm vi ảnh hưởng, thời gian kéo dài, độ tin cậy của telemetry và khả năng phục hồi. Automation cần có điều kiện dừng rõ, log lại lý do và không tiếp tục tăng traffic trong khi đang có cảnh báo chưa được giải quyết.

## 13. Ví dụ: đánh giá Orders API sau canary

Giả sử `orders-api` phiên bản `4.2.0` nhận 5% traffic production, còn `4.1.3` tiếp tục nhận 95%. Sau vài phút, dashboard cho thấy error rate tổng thể gần như không đổi nhưng p99 latency tăng.

Nhóm phân đoạn metrics theo version và route, nhận thấy p99 của `4.2.0` cao hơn rõ rệt trên `POST /orders`, trong khi `GET /orders` không thay đổi. Trace của một số request chậm cho thấy span gọi payment provider chiếm phần lớn thời gian. Các log cùng trace ID ghi nhận `PAYMENT_PROVIDER_TIMEOUT` và một lần retry.

Nhóm so sánh cấu hình timeout/retry của hai phiên bản, phát hiện `4.2.0` đã tăng số lần retry trong khi deadline tổng không đổi. Điều này làm request chờ lâu hơn và tăng tải lên dependency. Nhóm tạm dừng tăng canary weight, đánh giá tác động nghiệp vụ và quyết định sửa cấu hình hoặc roll forward theo release policy. Sau khi thay đổi được xác minh, họ chạy lại smoke test và quan sát canary trong cửa sổ mới.

Ví dụ này cho thấy metric phát hiện xu hướng, trace khoanh vùng dependency và log cung cấp error code cụ thể. Metadata version giúp xác định thay đổi nào liên quan đến hiện tượng.

## 14. Những lỗi thường gặp khi kết hợp telemetry

**Không gắn version vào telemetry:** dashboard không phân biệt stable và canary. Chuẩn hóa service version và release ID trên mọi tín hiệu.

**Dùng trace ID làm metric label:** cardinality tăng rất cao và làm hệ thống metrics quá tải. Chỉ dùng ID chi tiết trong trace/log.

**Không truyền trace context:** trace bị đứt giữa các service hoặc message worker. Chuẩn hóa propagation qua giao thức và queue.

**Chỉ xem trung bình latency:** p95/p99 xấu đi nhưng trung bình vẫn bình thường. Theo dõi histogram và percentile.

**So sánh workload khác nhau:** canary nhận loại request nhẹ hơn stable. Phân đoạn theo route, operation, region và traffic mix.

**Log quá ít hoặc quá nhiều:** thiếu context để điều tra hoặc chi phí tăng do log lặp. Chọn event có ý nghĩa, structured logging và sampling phù hợp.

**Ghi dữ liệu nhạy cảm:** token hoặc payload cá nhân xuất hiện trong log. Redact tại nguồn và giới hạn quyền truy cập telemetry.

**Coi deployment là nguyên nhân duy nhất:** metric thay đổi cùng lúc với traffic peak hoặc dependency incident. Kiểm tra timeline và các yếu tố đồng thời.

**Alert không gắn hành động:** nhiều cảnh báo nhưng không rõ ai xử lý hoặc phải làm gì. Mỗi alert quan trọng cần owner, runbook và điều kiện escalation.

## 15. Checklist quan sát trước và sau deployment

Trước khi phát hành:

- Service, version, environment và release ID được chuẩn hóa trong telemetry.
- Logs có cấu trúc, severity nhất quán và correlation ID.
- Trace context được truyền qua các service và message path quan trọng.
- Metrics bao phủ traffic, errors, latency, saturation và kết quả nghiệp vụ.
- Dashboard có phân đoạn stable/canary và deployment annotation.
- SLO, guardrail và cửa sổ quan sát đã được xác định.
- Sampling và cardinality phù hợp với tải dự kiến.
- Log/trace không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.

Trong và sau rollout:

- Xác minh release ID và artifact digest đang chạy ở từng target.
- So sánh metrics theo version, route, region và loại workload tương đương.
- Theo dõi error rate, p95/p99, saturation, dependency health và business outcomes.
- Drill down từ metric sang trace và log khi có bất thường.
- Ghi deployment event, traffic shift, smoke test và quyết định vận hành.
- Dừng mở rộng khi guardrail quan trọng thất bại hoặc dữ liệu telemetry không đủ tin cậy.
- Lưu bằng chứng, thời gian quan sát và kết luận release trong deployment record.

Kết hợp logs, metrics và traces giúp nhóm đánh giá phiên bản từ cả xu hướng tổng thể lẫn nguyên nhân ở từng request. Khi telemetry được gắn với release identity, có thể so sánh stable và canary trên workload tương đương, đồng thời bảo vệ dữ liệu và kiểm soát cardinality, quyết định rollout sẽ dựa trên bằng chứng rõ ràng hơn thay vì một vài dấu hiệu rời rạc.
