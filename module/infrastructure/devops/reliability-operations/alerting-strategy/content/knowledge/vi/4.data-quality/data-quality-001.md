# Xác định nguồn dữ liệu và hợp đồng thu thập tín hiệu

Một cảnh báo chỉ đáng tin cậy khi dữ liệu đầu vào phản ánh đúng trạng thái dịch vụ. Nếu metric bị thiếu, log không có ngữ cảnh, trace không nối được qua các service hoặc sự kiện đến trễ, rule có thể bỏ sót sự cố hay phát cảnh báo sai. Vì vậy, trước khi đặt ngưỡng cảnh báo, đội vận hành cần xác định dữ liệu đến từ đâu, ai chịu trách nhiệm tạo và duy trì dữ liệu, dữ liệu có ý nghĩa gì và hệ thống thu thập phải bảo đảm những điều kiện nào.

Trong module **DEVOPS_ALERTING_STRATEGY**, hợp đồng thu thập tín hiệu là nền tảng để thiết kế cảnh báo có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Hợp đồng giúp các đội thống nhất cách phát ra, vận chuyển, lưu trữ và sử dụng telemetry; nhờ đó việc đặt ngưỡng, grouping, inhibition, định tuyến tới đội trực, điều tra bằng runbook và kiểm thử đường truyền cảnh báo có thể dựa trên dữ liệu nhất quán.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định các nguồn dữ liệu phục vụ giám sát và cảnh báo, gồm metrics, logs, traces, sự kiện và synthetic checks.
2. Phân biệt dữ liệu phản ánh trải nghiệm người dùng với dữ liệu mô tả trạng thái hạ tầng hoặc dependency.
3. Thiết kế hợp đồng thu thập tín hiệu có owner, định nghĩa, schema, nhãn, đơn vị, thời gian, tần suất và yêu cầu chất lượng.
4. Nhận biết rủi ro do dữ liệu thiếu, trễ, sai ngữ nghĩa, cardinality cao hoặc mất liên kết giữa các tín hiệu.
5. Xác minh dữ liệu đủ tin cậy trước khi dùng làm điều kiện cảnh báo production.

## 1. Nguồn dữ liệu và tín hiệu vận hành

**Nguồn dữ liệu (data source)** là thành phần hoặc quy trình tạo ra dữ liệu mà đội vận hành dùng để hiểu tình trạng dịch vụ. Nguồn có thể nằm trong ứng dụng, hạ tầng, nền tảng dữ liệu, hệ thống bên ngoài hoặc một phép kiểm tra chủ động. **Tín hiệu vận hành (operational signal)** là dữ liệu đã được xác định ngữ nghĩa và có thể dùng để đánh giá sức khỏe, trải nghiệm người dùng hoặc rủi ro dịch vụ.

Không phải dữ liệu nào cũng là tín hiệu phù hợp cho cảnh báo. Một bản ghi debug có thể hữu ích khi điều tra nhưng không đủ ổn định để làm điều kiện page. Một metric CPU có thể mô tả mức tải, nhưng không tự chứng minh người dùng đang gặp lỗi. Cần xác định câu hỏi vận hành trước rồi mới chọn nguồn và loại dữ liệu.

### Các loại nguồn thường gặp

| Nguồn / loại dữ liệu | Nội dung | Câu hỏi có thể trả lời |
|---|---|---|
| **Application metrics** | Bộ đếm, gauge và histogram do ứng dụng phát ra | Tỷ lệ request lỗi, độ trễ, số giao dịch thành công thay đổi thế nào? |
| **Infrastructure metrics** | CPU, bộ nhớ, đĩa, mạng, pool và tài nguyên runtime | Thành phần nào đang tiến gần giới hạn? |
| **Logs** | Bản ghi sự kiện có timestamp và ngữ cảnh | Request thất bại vì lỗi nào, ở bước nào và với dependency nào? |
| **Traces** | Các span thể hiện đường đi của request qua nhiều thành phần | Thời gian hoặc lỗi phát sinh ở service hay dependency nào? |
| **Business/domain events** | Sự kiện nghiệp vụ như đơn được tạo, thanh toán hoàn tất hoặc giao dịch bị từ chối | Hành trình người dùng có hoàn tất đúng trạng thái không? |
| **Synthetic checks** | Phép kiểm tra chủ động mô phỏng hành vi người dùng | Một hành trình quan trọng có hoạt động từ góc nhìn bên ngoài không? |
| **External/dependency telemetry** | Trạng thái, quota, latency hoặc lỗi từ hệ thống phụ thuộc | Dependency có đang suy giảm hoặc giới hạn khả năng phục vụ không? |
| **Pipeline/job signals** | Thời gian chạy, số bản ghi xử lý, watermark và trạng thái tác vụ | Dữ liệu hoặc công việc có được xử lý đúng hạn không? |

Một hệ thống cảnh báo thường kết hợp nhiều nguồn. Metrics phù hợp để đánh giá xu hướng và SLI; logs và traces hỗ trợ điều tra; business events giúp kiểm chứng kết quả nghiệp vụ; synthetic checks phát hiện lỗi qua hành trình hoàn chỉnh. Cần biết giới hạn của từng nguồn để không suy luận quá mức từ một tín hiệu đơn lẻ.

## 2. Chọn nguồn bắt đầu từ câu hỏi và SLI

Hãy bắt đầu bằng việc mô tả điều cần biết. Ví dụ, với dịch vụ checkout:

- Người dùng có hoàn tất giao dịch hợp lệ không? Cần business event hoặc application metric ghi nhận kết quả giao dịch.
- Giao dịch hoàn tất trong thời gian mục tiêu không? Cần đo latency với định nghĩa rõ điểm bắt đầu, điểm kết thúc và tập request được tính.
- Lỗi xảy ra ở bước nào? Cần log có cấu trúc và trace nối qua các thành phần.
- Dịch vụ có sắp cạn tài nguyên không? Cần infrastructure metrics và tín hiệu saturation.
- Hành trình từ bên ngoài có hoạt động không? Cần synthetic check chạy theo lịch và có kết quả theo vùng.

Một **SLI (Service Level Indicator)** nên phản ánh khía cạnh dịch vụ mà người dùng quan tâm, chẳng hạn tỷ lệ request hợp lệ hoàn tất thành công trong thời gian cho phép. Nguồn dữ liệu cần đủ để tính SLI một cách nhất quán. Nếu metric chỉ đếm HTTP 200 nhưng nghiệp vụ thanh toán chưa thực sự hoàn tất, nó có thể báo tốt trong khi trải nghiệm người dùng đã hỏng.

Với mỗi SLI, cần ghi rõ:

- Tập request hoặc giao dịch nào nằm trong mẫu số và tử số.
- Điều kiện nào được xem là thành công, thất bại hoặc bị loại khỏi phép tính.
- Thời gian bắt đầu và kết thúc phép đo.
- Nguồn dữ liệu, cách tổng hợp và độ trễ dữ liệu.
- Cách xử lý retry, request trùng, hủy chủ động và traffic kiểm thử.

Ví dụ, nếu SLI là tỷ lệ checkout thành công, nhóm cần định nghĩa một giao dịch hợp lệ, trạng thái nào xác nhận thanh toán hoàn tất và cách tránh đếm một giao dịch retry nhiều lần. Khi định nghĩa không rõ, các đội có thể tạo hai dashboard với cùng tên SLI nhưng kết quả khác nhau.

## 3. Hợp đồng thu thập tín hiệu là gì?

**Hợp đồng thu thập tín hiệu (signal collection contract)** là thỏa thuận kỹ thuật và vận hành giữa bên tạo dữ liệu, nền tảng thu thập và bên sử dụng dữ liệu. Hợp đồng quy định dữ liệu có ý nghĩa gì, được phát ra theo cách nào, chất lượng tối thiểu ra sao và thay đổi được quản lý như thế nào.

Hợp đồng cần làm rõ ba phía:

1. **Producer:** ứng dụng, agent, exporter, job hoặc hệ thống bên ngoài tạo ra tín hiệu; chịu trách nhiệm về ngữ nghĩa, schema và phát dữ liệu.
2. **Collector/platform:** agent, gateway, OpenTelemetry Collector, message broker hoặc backend tiếp nhận; chịu trách nhiệm vận chuyển, xác thực, xử lý và lưu trữ theo cam kết.
3. **Consumer:** dashboard, SLI, alert rule, hệ thống phân tích hoặc người trực sử dụng dữ liệu; chịu trách nhiệm dùng đúng ý nghĩa và hiểu giới hạn của tín hiệu.

Một hợp đồng tốt tránh tình trạng producer đổi tên metric mà không báo trước, collector âm thầm loại bỏ nhãn, hoặc consumer hiểu sai đơn vị. Nó cũng xác định ai xử lý khi dữ liệu không đến, sai định dạng hoặc không còn đủ chất lượng.

### Các trường tối thiểu của hợp đồng

| Trường | Nội dung cần thống nhất |
|---|---|
| `signal_name` | Tên ổn định, có quy ước và không mơ hồ |
| `description` | Ý nghĩa nghiệp vụ hoặc kỹ thuật, điều tín hiệu đo lường |
| `producer` | Service, component, job hoặc nguồn phát dữ liệu |
| `owner_team` | Đội chịu trách nhiệm về dữ liệu và thay đổi |
| `signal_type` | Counter, gauge, histogram, log event, span, domain event hoặc synthetic result |
| `unit` | Đơn vị như requests, seconds, bytes hoặc ratio; ghi rõ phần trăm hay tỷ lệ 0–1 |
| `dimensions` | Nhãn/attribute được phép, định nghĩa và miền giá trị |
| `timestamp_semantics` | Thời điểm sự kiện xảy ra, thời điểm đo hay thời điểm thu thập |
| `emission_frequency` | Tần suất phát hoặc chu kỳ kiểm tra dự kiến |
| `freshness_target` | Độ trễ tối đa để dữ liệu được xem là đủ mới |
| `completeness_target` | Mức độ đầy đủ hoặc tỷ lệ mẫu cần có |
| `retention` | Thời gian lưu và độ phân giải dữ liệu nếu liên quan |
| `transport` | Giao thức, endpoint, topic hoặc pipeline tiếp nhận |
| `schema_version` | Phiên bản schema và chính sách tương thích |
| `quality_checks` | Kiểm tra định dạng, miền giá trị, tính liên tục và tính nhất quán |
| `consumer_use` | SLI, dashboard, alert rule hoặc quy trình sử dụng tín hiệu |

Không phải tín hiệu nào cũng cần mọi trường ở mức chi tiết như nhau. Tuy nhiên, tên, ngữ nghĩa, owner, đơn vị, timestamp, dimensions và yêu cầu chất lượng phải rõ trước khi đưa tín hiệu vào cảnh báo quan trọng.

## 4. Ngữ nghĩa metric, log và trace

### Metrics

Metric cần có tên, kiểu dữ liệu, đơn vị và cách diễn giải. Ba kiểu phổ biến:

- **Counter:** chỉ tăng theo thời gian, dùng cho số request, lỗi hoặc sự kiện. Khi tính tốc độ, thường dùng hàm rate trên một cửa sổ thời gian thay vì so sánh giá trị tuyệt đối giữa các lần khởi động process.
- **Gauge:** giá trị có thể tăng hoặc giảm, như số kết nối đang mở, queue depth hoặc mức sử dụng bộ nhớ.
- **Histogram:** phân phối quan sát như request duration hoặc payload size; phù hợp để tính phân vị và theo dõi đuôi độ trễ khi được cấu hình đúng.

Tên metric và đơn vị phải thống nhất. Ví dụ `http_request_duration_seconds` đo thời gian bằng giây; nếu một nguồn khác gửi millisecond nhưng dùng cùng tên, tổng hợp sẽ sai. Với counter, cần xác định counter reset khi process khởi động lại được xử lý như thế nào. Với histogram, cần thống nhất bucket hoặc cơ chế native histogram để phép tính phân vị có ý nghĩa.

### Logs

Log nên có cấu trúc và trường ổn định như timestamp, severity, service, environment, event name và trace ID khi có thể liên kết với request. Trường thông điệp tự do hữu ích cho con người nhưng khó dùng làm điều kiện cảnh báo bền vững. Nếu cần đếm một loại sự kiện, nên có event name hoặc metric chuyên biệt thay vì phụ thuộc vào việc tìm một đoạn văn bản dễ thay đổi.

Log cần phân biệt thời điểm sự kiện xảy ra với thời điểm collector nhận được bản ghi. Khi ứng dụng mất kết nối và gửi log bù sau đó, hai thời điểm này giúp nhận ra dữ liệu trễ. Nội dung log không nên chứa mật khẩu, token, thông tin thanh toán hoặc dữ liệu cá nhân không cần thiết; cần có chính sách che hoặc loại bỏ trường nhạy cảm trước khi lưu trữ và chia sẻ.

### Traces

Trace cần có trace ID và span ID nhất quán để liên kết các bước của cùng một request. Span nên ghi rõ service, operation, thời gian bắt đầu/kết thúc, trạng thái và dependency liên quan. Context propagation phải được duy trì qua HTTP, message queue và các ranh giới bất đồng bộ nếu muốn nối được toàn bộ hành trình.

Sampling có thể giảm chi phí lưu trữ, nhưng cần hiểu ảnh hưởng của nó. Nếu chỉ giữ một phần trace, không thể mặc định số trace quan sát được là tổng số request hoặc dùng chúng như một phép đếm đầy đủ cho SLI. Các lỗi quan trọng có thể cần tail-based sampling hoặc chính sách giữ mẫu riêng; quyết định phải được kiểm tra theo lưu lượng và chi phí.

## 5. Thiết kế nhãn và thuộc tính có kiểm soát

Nhãn (labels) của metrics và attributes của logs/traces giúp phân tách dữ liệu theo service, environment, region, version hoặc dependency. Chúng hỗ trợ điều tra và định tuyến, nhưng mỗi chiều phân tách làm tăng số chuỗi thời gian hoặc kích thước dữ liệu.

**Cardinality** là số tổ hợp giá trị khác nhau của các nhãn. Những giá trị biến đổi liên tục như user ID, email, session ID, request ID hoặc URL có ID động có thể tạo cardinality rất cao, làm tăng chi phí và gây áp lực lên hệ thống lưu trữ. Không đưa các giá trị định danh từng request hoặc người dùng vào label của metric. Nếu cần tra cứu chi tiết, dùng log hoặc trace với quyền truy cập và chính sách lưu giữ phù hợp.

Một bộ nhãn nền tảng thường có thể gồm:

- `service`: định danh ổn định của service.
- `environment`: môi trường như production hoặc staging.
- `region` hoặc `zone`: vùng triển khai theo tập giá trị hữu hạn.
- `version`: phiên bản hoặc release đang chạy, có quy ước rõ.
- `operation`: tên thao tác đã chuẩn hóa, không chứa đường dẫn động.
- `status` hoặc `error_type`: nhóm kết quả với số lượng giá trị hữu hạn.

Không cần gắn tất cả nhãn vào mọi tín hiệu. Hãy chỉ giữ những chiều có giá trị cho câu hỏi vận hành. Tên đội sở hữu có thể được tra cứu từ service catalog dựa trên `service`, tránh việc cùng một service có các giá trị `team` khác nhau giữa nhiều producer.

## 6. Chất lượng dữ liệu: đầy đủ, đúng, mới và nhất quán

Một tín hiệu có thể tồn tại nhưng vẫn không đủ tin cậy để cảnh báo. Cần đánh giá ít nhất các khía cạnh sau:

| Khía cạnh | Câu hỏi kiểm tra | Dấu hiệu lỗi |
|---|---|---|
| **Completeness** | Có đủ sự kiện hoặc mẫu theo dự kiến không? | Khoảng trống metric, thiếu log theo một region, số event thấp bất thường |
| **Accuracy** | Giá trị có phản ánh đúng sự kiện và đơn vị không? | Đếm trùng, sai đơn vị, trạng thái thành công bị gán nhầm |
| **Freshness** | Dữ liệu đến trong thời gian cho phép không? | Timestamp cũ, pipeline lag, watermark đứng yên |
| **Consistency** | Các nguồn có cùng định nghĩa và trạng thái không? | Dashboard và SLI tính khác nhau, tên service không đồng nhất |
| **Validity** | Dữ liệu có đúng schema và miền giá trị không? | Nhãn không hợp lệ, giá trị âm ở metric không cho phép, event thiếu trường bắt buộc |
| **Uniqueness** | Một sự kiện có bị ghi nhận lặp ngoài dự kiến không? | Duplicate event hoặc retry làm tăng số giao dịch |
| **Availability** | Nguồn và pipeline có sẵn sàng phát/nhận dữ liệu không? | Collector mất kết nối, exporter ngừng, backend không nhận mẫu |

Nên xác định ngưỡng chất lượng cho từng tín hiệu quan trọng. Ví dụ, nếu metric request rate không cập nhật trong vài phút, alert rule có thể không thấy lỗi vì không có mẫu mới. Một cảnh báo “no data” hoặc kiểm tra freshness cần phát hiện trường hợp này. Nếu chỉ kiểm tra giá trị metric mà không kiểm tra sự hiện diện của dữ liệu, pipeline hỏng có thể khiến dashboard trông yên tĩnh trong lúc dịch vụ thực sự gặp sự cố.

Đối với event bất đồng bộ, cần quy định cách xử lý event đến trễ, sai thứ tự, trùng lặp và retry. Đối với counter, cần hiểu reset. Đối với dữ liệu tổng hợp, cần ghi rõ cửa sổ thời gian và cách xử lý khoảng trống. Những quy tắc này ảnh hưởng trực tiếp đến ngưỡng và độ tin cậy của cảnh báo.

## 7. Ví dụ hợp đồng tín hiệu cho checkout

Ví dụ sau mô tả hợp đồng cho metric tỷ lệ request checkout lỗi. Nó minh họa cấu trúc và quy ước; tên metric, exporter và ngưỡng thực tế phải được đội sở hữu xác nhận.

```yaml
signal_name: checkout_request_errors_total
description: "Tổng số request checkout kết thúc với lỗi theo phân loại chuẩn"
producer: checkout-api
owner_team: commerce-platform
signal_type: counter
unit: requests
dimensions:
  service: [checkout-api]
  environment: [production, staging]
  region: [region-a, region-b]
  error_type: [timeout, dependency, validation, internal]
timestamp_semantics: event_time
emission_frequency: on_each_request_completion
freshness_target: "new samples visible within 60 seconds"
schema_version: "1.0"
quality_checks:
  - counter_is_monotonic_between_resets
  - label_values_match_allowed_set
  - no_request_or_user_identifiers_in_labels
  - samples_present_for_active_instances
consumer_use:
  - checkout_error_ratio
  - checkout_slo_burn_rate_alert
```

Một truy vấn Prometheus minh họa tỷ lệ request lỗi trong năm phút:

```promql
sum(rate(checkout_request_errors_total{environment="production"}[5m]))
/
sum(rate(checkout_requests_total{environment="production"}[5m]))
```

Truy vấn chỉ có ý nghĩa nếu hai metric dùng cùng tập request, cùng nhãn phân loại, cùng đơn vị đếm và cùng cách xử lý retry. Nếu metric lỗi đếm mỗi lần thử còn metric tổng đếm mỗi giao dịch cuối cùng, tỷ lệ có thể bị sai. Cần xác định rõ mẫu số, hành vi retry và trường hợp loại trừ trước khi dùng truy vấn làm SLI hoặc alert condition.

## 8. Thu thập, vận chuyển và lưu trữ dữ liệu

Hợp đồng không dừng ở định nghĩa dữ liệu. Cần mô tả đường đi từ producer tới consumer:

1. Ứng dụng hoặc exporter tạo tín hiệu với schema và nhãn đã thống nhất.
2. Agent hoặc collector nhận dữ liệu, gắn metadata môi trường cần thiết và kiểm tra định dạng.
3. Pipeline vận chuyển dữ liệu tới backend qua giao thức được hỗ trợ, có cơ chế retry hoặc buffer phù hợp.
4. Backend xác nhận dữ liệu được lưu với độ phân giải và thời gian lưu đã định.
5. Dashboard, SLI và alert rule đọc dữ liệu từ nguồn đã được xác định.
6. Cơ chế health check của chính pipeline xác nhận dữ liệu vẫn đến đúng hạn.

Với từng chặng, hãy xác định hành vi khi mất kết nối, đầy buffer, quá tải, lỗi xác thực hoặc schema không tương thích. Retry không giới hạn có thể làm tăng tải khi backend phục hồi; buffer hữu hạn có thể làm mất dữ liệu nếu thời gian gián đoạn kéo dài. Cần chọn chính sách phù hợp với mức độ quan trọng của tín hiệu và hiểu rõ liệu pipeline bảo đảm at-most-once, at-least-once hay một cơ chế khác.

Đối với dữ liệu dùng cho cảnh báo khẩn, độ trễ thu thập phải nhỏ hơn đáng kể so với thời gian phản hồi mong muốn. Nếu metric chỉ xuất hiện sau mười phút nhưng cảnh báo cần phát hiện trong hai phút, nguồn hoặc pipeline chưa đáp ứng hợp đồng. Cần tính cả chu kỳ scrape, batch interval, processing delay và evaluation interval của alert rule.

## 9. Quản lý thay đổi schema và phiên bản

Tên metric, trường log, span attribute hoặc domain event có thể thay đổi khi ứng dụng phát triển. Thay đổi không tương thích có thể làm dashboard trống, truy vấn lỗi hoặc cảnh báo ngừng hoạt động mà không ai nhận ra.

Áp dụng các nguyên tắc sau:

- Thay đổi schema cần có owner, lý do, phiên bản và consumer bị ảnh hưởng.
- Ưu tiên bổ sung trường tùy chọn trước khi loại bỏ hoặc đổi nghĩa trường đang dùng.
- Không tái sử dụng tên metric cho một ý nghĩa hoặc đơn vị khác.
- Nếu cần chuyển đổi lớn, duy trì giai đoạn song song để consumer chuyển sang schema mới.
- Kiểm tra dashboard, SLI, alert rule và runbook trước khi phát hành thay đổi.
- Theo dõi tín hiệu cũ và mới trong thời gian chuyển tiếp, rồi loại bỏ tín hiệu cũ theo kế hoạch.

Một thay đổi có thể hợp lệ về mặt code nhưng vẫn phá vỡ hợp đồng vận hành. Vì vậy, việc review instrumentation và schema nên nằm trong quy trình thay đổi service, cùng với kiểm thử cảnh báo liên quan.

## 10. Kiểm tra hợp đồng trước khi dùng tín hiệu để cảnh báo

Với mỗi tín hiệu quan trọng, hãy xác nhận:

1. Có câu hỏi vận hành hoặc SLI cụ thể mà tín hiệu trả lời không?
2. Producer, owner và consumer đã được xác định chưa?
3. Tên, ngữ nghĩa, kiểu dữ liệu, đơn vị và timestamp có rõ ràng không?
4. Nhãn và attributes có tập giá trị được kiểm soát, không tạo cardinality quá cao không?
5. Có yêu cầu freshness, completeness và availability phù hợp với thời gian phát hiện không?
6. Pipeline có cơ chế quan sát tình trạng thu thập và phát hiện no-data không?
7. Schema có version và quy trình thay đổi tương thích không?
8. Dữ liệu có được bảo vệ, giới hạn truy cập và loại bỏ thông tin nhạy cảm không cần thiết không?
9. Truy vấn SLI hoặc alert rule có được kiểm tra với dữ liệu mẫu, retry, reset và tình huống thiếu dữ liệu không?
10. Đã thử đường đi từ producer tới backend, rule và thông báo tới đúng đội trực chưa?

Nếu một tín hiệu không có định nghĩa rõ hoặc không đáp ứng độ mới cần thiết, hãy ghi nhận khoảng trống và khắc phục trước khi dựa vào nó cho page. Khi hợp đồng được duy trì, các đội có thể thay đổi ứng dụng và nền tảng mà vẫn giữ được ý nghĩa của dữ liệu vận hành.

## Kết luận

Xác định nguồn dữ liệu là bước đầu để xây dựng tín hiệu vận hành đáng tin cậy. Hợp đồng thu thập thống nhất producer, collector và consumer về ngữ nghĩa, schema, đơn vị, nhãn, timestamp, tần suất, độ mới, chất lượng và cách quản lý thay đổi. Khi metrics, logs, traces, business events và synthetic checks được thu thập đúng cách, có kiểm tra tính đầy đủ và liên tục, đội vận hành có cơ sở vững chắc để tính SLI/SLO, đặt ngưỡng cảnh báo và điều tra sự cố mà không bị đánh lừa bởi dữ liệu sai hoặc thiếu.
