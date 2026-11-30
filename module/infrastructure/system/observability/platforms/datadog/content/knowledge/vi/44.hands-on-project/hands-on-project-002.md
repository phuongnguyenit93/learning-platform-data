# Chuẩn hóa tags và liên kết metrics, logs, traces, profiles

Trong bài thực hành này, bạn chuẩn hóa danh tính telemetry của một ứng dụng gồm hai service, rồi dùng Datadog đi từ biến động tổng hợp tới request, log và profile liên quan. Mục tiêu là chứng minh dữ liệu thuộc đúng môi trường, service và phiên bản, đồng thời hiểu liên kết nào xác định một request cụ thể và liên kết nào chỉ thu hẹp một tập dữ liệu.

Cùng một tag service không tự làm log thuộc một trace. Một metric đã tổng hợp cũng không đại diện riêng cho một request. Profile là dữ liệu lấy mẫu trong một khoảng thời gian, không phải bản ghi đầy đủ mọi lần thực thi. Phân biệt các mức liên kết này giúp việc điều tra có căn cứ.

Bài dùng một đường triển khai tham chiếu với Datadog Java SDK trên môi trường Linux có profiler và trace-to-profile phù hợp. Bạn có thể áp dụng cùng hợp đồng danh tính cho runtime khác, nhưng cần dùng tài liệu cấu hình và khả năng liên kết của runtime đó.

## 1. Kết quả cần hoàn thành

Sau bài thực hành, bạn cần có:

- Một bảng quy ước tags với owner và nguồn cấu hình rõ.
- Hai service phát telemetry với env, service, version đúng.
- Custom metrics lọc/group được theo các dimension đã chọn.
- Logs được parse thành attributes và có correlation IDs khi có active span.
- Một distributed trace nối đúng hai service.
- Profiles của đúng service/version, cùng bằng chứng liên kết được hỗ trợ.
- Một lượt triển khai phiên bản mới có thể phân biệt với phiên bản cũ.
- Báo cáo ngắn về lỗi tag đã thử, cách sửa và giới hạn quan sát.

Không cần bật tất cả tính năng hoặc thu toàn bộ traffic. Chọn phạm vi lab đủ nhỏ để kiểm chứng và ghi cấu hình sampling, indexing cùng khoảng thời gian dùng để kiểm tra.

## 2. Mô hình ứng dụng lab

Luồng tham chiếu:

```text
Người thử
   → checkout-api: GET /checkout
       → pricing-api: GET /quote
       → trả kết quả

Mỗi service:
  logs JSON + spans + custom metrics
  profiler trên runtime được hỗ trợ
```

Các giá trị dùng trong bài:

| Thành phần | env | service | version | team |
| --- | --- | --- | --- | --- |
| Checkout ban đầu | lab | checkout-api | 2.1.0 | commerce |
| Pricing | lab | pricing-api | 1.4.0 | commerce |
| Checkout sau rollout | lab | checkout-api | 2.1.1 | commerce |

Hai service có version khác nhau là bình thường. Version biểu diễn bản code của chính service, không phải một mã chung ép toàn bộ hệ thống giống nhau.

Service giữ tên ổn định qua restart và rollout. Không dùng pod name, container ID hoặc hostname tạm thời làm service name của ứng dụng.

## 3. Điều kiện chuẩn bị và phạm vi

Cần có:

1. Datadog organization/site lab và quyền xem các sản phẩm dùng trong bài.
2. Agent hoặc đường thu đã được xác minh cho metrics, logs, APM và profiles cần dùng.
3. Hai ứng dụng lab có HTTP client/server được instrumentation hỗ trợ.
4. Datadog Java SDK được nạp trước khi ứng dụng khởi chạy.
5. Logging framework và JSON encoder có thể xuất logging context.
6. Runtime/hệ điều hành hỗ trợ các profile và liên kết dự kiến.
7. Cách phát request thử với thời hạn, số lượt và phạm vi rõ.

Ghi phiên bản Agent, SDK, JDK, framework và image của ứng dụng. Không dùng việc đã bật một biến môi trường làm bằng chứng tính năng thực sự hoạt động.

Bài không yêu cầu chuyển credential vào source code. Dùng cơ chế secret hiện có của lab; các ví dụ bên dưới chỉ chứa cấu hình danh tính.

Nếu chưa có ứng dụng, có thể tạo hai service theo hợp đồng ở phần sau. Nếu đã có ứng dụng tương đương, giữ luồng nghiệp vụ và thay tên ví dụ cho phù hợp, nhưng dùng nhất quán trong toàn bộ bằng chứng.

## 4. Lập hợp đồng tags trước khi cấu hình

Unified Service Tagging của Datadog dùng ba tag env, service và version để nối các góc nhìn telemetry. Version cần phản ánh bản ứng dụng được triển khai. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Bảng hợp đồng của lab:

| Key | Ý nghĩa | Quy ước | Nguồn chịu trách nhiệm |
| --- | --- | --- | --- |
| env | Môi trường thực thi | lab | Cấu hình deploy |
| service | Danh tính logic của ứng dụng | checkout-api hoặc pricing-api | Cấu hình từng workload |
| version | Bản code đang chạy | 2.1.0, 2.1.1, 1.4.0 | Build/deploy |
| team | Nhóm sở hữu | commerce | Metadata ứng dụng/hạ tầng |
| region | Vị trí nếu cần | Giá trị vùng thực của lab | Hạ tầng |
| operation | Loại công việc hữu hạn | checkout, quote | Instrumentation |

Các tag bổ sung chỉ được thêm khi có câu hỏi cần chúng. Không đưa request ID, user ID, timestamp hoặc URL chứa dữ liệu biến đổi vào metric tags.

Datadog chuẩn hóa metric/span tags theo quy tắc riêng; log attributes có cách phân biệt chữ hoa/thường khác. Chọn lowercase và cách viết ổn định để giảm bất nhất ngay từ nguồn. [Getting Started with Tags](https://docs.datadoghq.com/getting_started/tagging/)

Một hợp đồng phải ghi giá trị đúng, không chỉ ghi tên key. env:lab, env:test và env:development không tự trở thành cùng một scope.

## 5. Phân biệt danh tính ứng dụng và hạ tầng

Host có thể chạy nhiều service hoặc nhiều môi trường. Không gán một service của ứng dụng lên host dùng chung rồi kỳ vọng mọi dữ liệu kế thừa đều đúng.

Ví dụ:

```text
Host metadata:
  owner_platform:shared-compute
  region:<vùng thực tế>

Checkout workload:
  env:lab
  service:checkout-api
  version:2.1.0
  team:commerce
```

Tag cấp host mô tả host; tag cấp workload mô tả workload. Với metric hạ tầng dùng chung, không ép version của một ứng dụng lên toàn host nếu không có quan hệ một-một.

Tags có thể được gán qua Agent, integration, API hoặc DogStatsD; trong container, cấu hình workload và Autodiscovery là các điểm cần đối chiếu. [Assigning Tags](https://docs.datadoghq.com/getting_started/tagging/assigning_tags/)

Khi nghiệm thu, đánh dấu tín hiệu nào phải có version. Custom metrics ứng dụng và profiles trong bài cần version để so rollout; một host metric chung có thể chỉ có phạm vi host/region phù hợp.

## 6. Cấu hình danh tính tại workload

Với đường Docker tham chiếu, đặt biến SDK và labels tương ứng trên container ứng dụng. Đây là mảnh cấu hình để ghép vào deployment lab đã có, không phải một Compose hoàn chỉnh:

```yaml
checkout-api:
  environment:
    DD_ENV: "lab"
    DD_SERVICE: "checkout-api"
    DD_VERSION: "2.1.0"
    DD_LOGS_INJECTION: "true"
    DD_PROFILING_ENABLED: "true"
    DD_AGENT_HOST: "<agent-host-đã-xác-minh>"
  labels:
    com.datadoghq.tags.env: "lab"
    com.datadoghq.tags.service: "checkout-api"
    com.datadoghq.tags.version: "2.1.0"

pricing-api:
  environment:
    DD_ENV: "lab"
    DD_SERVICE: "pricing-api"
    DD_VERSION: "1.4.0"
    DD_LOGS_INJECTION: "true"
    DD_PROFILING_ENABLED: "true"
    DD_AGENT_HOST: "<agent-host-đã-xác-minh>"
  labels:
    com.datadoghq.tags.env: "lab"
    com.datadoghq.tags.service: "pricing-api"
    com.datadoghq.tags.version: "1.4.0"
```

Không đặt cả hai service trên container Agent. Agent có danh tính của nó, khác danh tính ứng dụng.

Kiểm tra địa chỉ Agent theo topology. Loopback trong container ứng dụng không mặc định là Agent trên node. Logs, DogStatsD và APM cũng có thể dùng các transport hoặc cấu hình riêng, nên một địa chỉ đúng cho một tín hiệu chưa chứng minh mọi tín hiệu đúng.

Trên Kubernetes hoặc cách triển khai khác, dùng cơ chế tương ứng và đối chiếu giá trị runtime. Tránh nhập version ở nhiều nơi không có kiểm soát; tốt hơn là lấy chúng từ cùng metadata build/deploy.

## 7. Xác minh SDK và profiler được nạp

Ví dụ lệnh khởi động Java trong môi trường lab đã có SDK:

```shell
java -javaagent:/opt/datadog/dd-java-agent.jar -jar checkout-app.jar
```

Đường dẫn chỉ minh họa, cần thay bằng artifact đã quản lý của môi trường. Không nạp thêm một SDK khác chỉ để có một API instrumentation nếu chưa rõ provider và pipeline.

Với Java, profiler có thể bật cùng SDK bằng cấu hình phù hợp; tham số javaagent phải ở phía JVM trước jar ứng dụng. Kiểm tra yêu cầu runtime hiện hành và dữ liệu profiler thực nhận. [Enabling the Profiler](https://docs.datadoghq.com/profiler/enabling/java/)

Ghi lại:

```text
Checkout:
  SDK version:
  JDK và hệ điều hành:
  env/service/version runtime:
  Agent endpoint:
  Tracing hoạt động:
  Profiler hoạt động:

Pricing:
  các trường tương tự
```

Không chỉ đọc giá trị trong manifest. Startup diagnostics, trạng thái runtime và dữ liệu ở Datadog phải phù hợp với cấu hình dự kiến.

## 8. Hợp đồng endpoint để tạo dữ liệu

Ứng dụng lab cần các hành vi hữu hạn:

| Mode | Hành vi | Kỳ vọng quan sát |
| --- | --- | --- |
| normal | Checkout gọi Pricing và trả thành công | Trace xuyên hai service, logs và count |
| cpu | Một đoạn tính toán hữu hạn trong Checkout | CPU work có thể thấy ở profile khi đủ mẫu |
| wait | Chờ một dependency thử hoặc delay hữu hạn | Latency tăng nhưng không đồng nghĩa CPU tăng tương ứng |
| error | Lỗi kiểm thử có chủ đích | Log lỗi và span lỗi theo instrumentation |

Các mode chỉ có trong lab hoặc cơ chế thử được phép, không phải endpoint quản trị công khai trên production.

Mã giả:

```text
handle_checkout(mode):
    log_json("checkout.started", mode)
    call_pricing_using_instrumented_client()

    if mode == "cpu":
        run_bounded_cpu_work()
    if mode == "wait":
        wait_for_bounded_test_dependency()
    if mode == "error":
        record_expected_test_failure()
        log_json("checkout.failed", mode)
        return controlled_error_response()

    increment_checkout_completed_metric()
    log_json("checkout.completed", mode)
    return success_response()
```

Log phải được ghi trong active request span khi cần liên kết request. Mode không được chèn thông tin người dùng vào tag/resource.

Ghi rõ counter “completed” chỉ tăng sau thành công. Số lượt gọi endpoint, số lượt thử và số hoàn tất không nhất thiết bằng nhau.

## 9. Chuẩn hóa custom metrics

Chọn hai metric nhỏ:

```text
lab.checkout.completed
  Ý nghĩa: số checkout hoàn tất thành công
  Cách gửi: count theo event
  Tags: env, service, version, team

lab.checkout.queue_depth
  Ý nghĩa: số item đang chờ tại thời điểm đo
  Cách gửi: gauge
  Tags: env, service, team
```

Queue depth chỉ thêm version nếu đối tượng đo gắn với version đó. Nếu mọi replica cùng đọc một queue chung, cần quy định chủ thể đo và cách tổng hợp để tránh cộng lại cùng trạng thái.

Với DogStatsD client, truyền các tags cần thiết theo khả năng client hoặc cơ chế enrichment đã xác minh. Không suy rằng DD_ENV và DD_VERSION trong tracer tự gắn cho mọi metric do thư viện khác gửi.

DogStatsD count được chuẩn hóa theo thời gian và có thể lưu dạng rate; cần đọc type và dùng cách biểu diễn phù hợp khi đối chiếu lượng hoàn tất. [Metric Submission: DogStatsD](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/)

Query minh họa sau khi xác minh metric thực tế:

```text
sum:lab.checkout.completed{env:lab,service:checkout-api} by {version}.as_count()
```

Đọc lượng theo bucket/cửa sổ, không mặc định mỗi điểm là một request. Không gắn Trace ID vào metric để cố biến metric thành dữ liệu từng request.

## 10. Kiểm chứng metric trước khi liên kết tín hiệu

Trong Metrics Explorer:

1. Tìm đúng tên không filter để xác nhận có dữ liệu.
2. Thêm env:lab.
3. Thêm service:checkout-api.
4. Group theo version nếu metric được thiết kế có dimension này.
5. Kiểm tra type, unit và cửa sổ.
6. So với số thành công mà nguồn lab đã xác nhận.

Kết quả cần ghi:

```text
Tên metric:
Type thực tế:
Unit:
Tags thực nhận:
Query:
Cửa sổ UTC:
Số thành công nguồn:
Kết quả theo cửa sổ metric:
Giải thích chênh lệch nếu có:
```

Một đường metric có env đúng chưa chứng minh version đúng. Kiểm tra từng dimension cần dùng cho rollout.

Nếu metric không có version nhưng có trong traces, tìm đúng nguồn tạo metric. Sửa tracer configuration không nhất thiết sửa client metrics độc lập.

## 11. Chuẩn hóa logs thành dữ liệu có cấu trúc

Mỗi event cần timestamp, mức độ, message/event name và danh tính. Ví dụ mẫu cấu trúc, các correlation IDs phải lấy từ SDK ở thời điểm ghi:

```json
{
  "timestamp": "<thời-gian-UTC-thực-tế>",
  "level": "INFO",
  "message": "checkout.completed",
  "env": "lab",
  "service": "checkout-api",
  "version": "2.1.0",
  "team": "commerce",
  "test_case": "normal",
  "dd.trace_id": "<trace-id-do-SDK-cung-cấp>",
  "dd.span_id": "<span-id-do-SDK-cung-cấp>"
}
```

Đây là template, không phải event có ID hợp lệ để gửi nguyên xi.

Bật log injection không tự bảo đảm JSON encoder xuất mọi trường trong logging context. Kiểm tra một dòng raw tại nguồn rồi event đã parse ở Datadog.

Datadog log–trace correlation cần các ID và danh tính ở attributes đã được parse; log và trace được sampling độc lập, nên log có ID vẫn có thể tham chiếu trace không được ingest hoặc giữ lại. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

Không coi một dòng message chứa chuỗi “trace_id=...” là đã hoàn thành parsing. Trường dùng cho correlation phải được nhận diện đúng.

## 12. Kiểm tra official service và ánh xạ attributes

Ở Log Explorer, mở một event và xem:

- Official service có đúng checkout-api không.
- env và version có đúng giá trị runtime không.
- Trace ID/Span ID có được nhận diện không.
- Timestamp có đúng lúc request chạy không.
- level có được dùng đúng cho severity/status không.
- Giá trị có nằm ở path khác do nesting hoặc encoder không.

Reserved service của log phục vụ chuyển từ Logs sang APM; nó cần cùng danh tính service khi dùng cả hai sản phẩm. Reserved attributes và standard attributes có vai trò riêng trong chuẩn hóa log. [Attributes and Aliasing](https://docs.datadoghq.com/logs/log_configuration/attributes_naming_convention/)

Nếu pipeline nhận app_service nhưng official service vẫn là tên image, chỉ đổi filter sang app_service chưa sửa đầy đủ danh tính. Chọn mapping/remapping phù hợp và kiểm tra lại event mới trong scope lab.

Tránh tạo nhiều trường gần nghĩa như service, app.service, application_name mà không có quy ước. Nếu cần giữ nguồn cũ để tương thích, ghi rõ trường chuẩn và consumer nào dùng nó.

## 13. Bật và kiểm chứng Java log injection

Trong đường lab, đặt DD_LOGS_INJECTION=true rõ ràng và dùng logging framework được hỗ trợ. JSON output phải xuất correlation context.

Tài liệu Java hướng dẫn automatic injection và lưu ý cấu hình reserved attribute nếu ID nằm ở path khác dd.trace_id. Nếu không có active span thì không có ID hợp lệ để liên kết request. [Correlating Java Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/)

Thực hiện một request normal, chọn log ghi bên trong handler và so:

```text
Log service = service của span đang hoạt động
Log version = version process đang phục vụ
Log Trace ID = Trace ID theo biểu diễn tương thích
Log Span ID = span tại thời điểm ghi log
```

Log startup hoặc scheduled task ngoài request không cần bị ép có Trace ID của request gần nhất. Không sao chép ID cũ vào MDC toàn process để làm xuất hiện nút liên kết.

Với async, bảo đảm context được truyền và scope được đóng. Nếu một log của request B chứa ID request A, đây là lỗi cần điều tra, không phải thành công correlation.

Giữ ID dạng chuỗi theo SDK và parsing hỗ trợ. Không chuyển ID dài qua số thực hoặc tự cắt để làm hai biểu diễn trông giống nhau.

## 14. Kiểm chứng distributed trace giữa hai service

Gửi một request normal và xác minh:

```text
Checkout entry:
  service=checkout-api, env=lab, version=2.1.0

Checkout client → Pricing:
  context được inject theo SDK

Pricing entry:
  service=pricing-api, env=lab, version=1.4.0
  cùng distributed trace theo thiết kế
  parent nối tới span gửi tương ứng
```

Không sửa service của Pricing thành checkout-api để “thống nhất”. Thống nhất là mỗi danh tính mang đúng ý nghĩa ở mọi tín hiệu của chính service đó.

Nếu trace tách làm hai:

1. Kiểm tra client/server có instrumentation phù hợp không.
2. Kiểm tra context rời Checkout và tới Pricing.
3. Kiểm tra propagator và policy tiếp tục trace.
4. Kiểm tra spans có tới cùng site/org không.
5. Tách lỗi propagation khỏi sampling/export.

Same service tag không ghép hai trace. Quan hệ cần được tạo bằng context đúng khi request đi qua ranh giới.

## 15. Liên kết logs với trace của một request

Trong cửa sổ mới có dữ liệu:

1. Chọn một trace của checkout-api trong env:lab.
2. Mở span ghi event checkout.completed.
3. Đi tới logs liên quan theo khả năng giao diện.
4. Mở event và kiểm tra ID, service, version.
5. Từ log quay lại trace nếu dữ liệu tương ứng còn có thể truy cập.
6. Chọn một log của Pricing cùng request và kiểm tra service riêng của nó.

Bằng chứng cần là ID và danh tính đúng, không chỉ hai tab mở gần nhau về thời gian.

Một trace có nhiều spans nên log có thể gắn Span ID khác entry span. Điều đó hợp lệ nếu log phát tại span con đúng. Kiểm tra active span thay vì ép mọi log trỏ về root.

Nếu một log có ID nhưng không mở được trace, xem phạm vi thời gian, site, ingestion và retention. Không đổi ID thủ công để làm một liên kết xuất hiện.

Ghi một trường hợp giới hạn, chẳng hạn log ngoài active span hoặc trace không được giữ, cùng cách giải thích. Hiểu giới hạn là một phần nghiệm thu.

## 16. Liên kết metrics với logs và traces bằng phạm vi

Metrics tổng hợp giúp phát hiện lúc nào, ở service/version nào có biến động. Từ đó chọn đúng khoảng và scope để tìm request mẫu.

Chuỗi điều tra:

```text
Metric theo env/service/version và thời gian
→ scope tương ứng trong traces
→ một trace đại diện
→ logs có correlation IDs
```

Ví dụ metric hoàn tất của version 2.1.1 giảm trong một cửa sổ. Lọc traces và logs đúng version đó, xem lỗi hoặc thời lượng rồi chọn request cụ thể.

Đây là liên kết theo tập dữ liệu và thời gian. Không tuyên bố một điểm metric là một request riêng, và không cần thêm trace_id làm metric tag.

Một số metric hạ tầng không có application version. Trong trường hợp ấy, nối qua host/container/resource và thời gian phù hợp, đồng thời ghi giới hạn. Trên host dùng chung, CPU node không thể tự quy toàn bộ cho một service chỉ vì nó chạy trên node đó.

## 17. Kiểm chứng profiles của đúng service/version

Tạo workload hữu hạn đủ để profiler thu được mẫu qua các kỳ cần thiết. Tìm profile theo env:lab, service và version, rồi xác minh:

- Khoảng thời gian khớp workload.
- Runtime/process đúng service.
- Profile type có ý nghĩa với mode đang chạy.
- Version cũ và mới có thể được phân biệt.
- Không có một service giả do tên image hoặc binary fallback ngoài dự kiến.

Với mode cpu, mong đợi công việc tính toán có thể xuất hiện nếu đủ mẫu. Với mode wait, latency tăng không yêu cầu CPU tăng tương ứng. Chọn profile type được runtime hỗ trợ để điều tra.

Không tăng tải vô hạn chỉ để có một frame đẹp. Workload cần có giới hạn và không làm host lab mất khả năng hoạt động.

Profiles là dữ liệu lấy mẫu. Không thấy một method ngắn trong một kỳ chưa đủ kết luận method không chạy hoặc tag sai. Kiểm tra runtime, thời gian và mức workload trước.

## 18. Đi từ trace sang profile và hiểu giới hạn

Datadog có liên kết tracing/profiling khi ứng dụng và runtime hỗ trợ. Với Java, tài liệu trace-to-profile nêu hỗ trợ Linux/macOS và giới hạn trên Windows; custom spans cần scope activation phù hợp để liên kết. [Investigate Slow Traces or Endpoints](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/)

Đường lab tham chiếu dùng môi trường đáp ứng khả năng đó. Trên runtime khác, ghi đúng điều kiện theo tài liệu, không chỉ bật cùng tags rồi mặc định có mọi tính năng.

Thực hiện:

1. Chọn một trace/span có thời lượng phù hợp với đợt workload.
2. Mở phần Profiles khi tính năng có sẵn.
3. Xác minh service/version/process và thời gian.
4. Xem vùng code hoặc timeline được liên kết.
5. Đối chiếu một profile cùng scope trong giao diện profiling.

Không coi profile là bản ghi toàn bộ instruction của request. Nó cung cấp mẫu hoặc dữ liệu theo cơ chế hỗ trợ, giúp tìm giả thuyết về CPU, allocation hoặc chờ.

Nếu profiler có dữ liệu nhưng tab liên kết không có, xem khả năng runtime, scope activation và thời gian. Không đổi service tag tùy ý để chữa một hạn chế tính năng.

## 19. Tạo traffic thử có số lượng giới hạn

Một kế hoạch minh họa:

| Lượt | Mode | Số request | Mục tiêu |
| --- | --- | ---: | --- |
| 1 | normal | 20 | Xác minh đường cơ bản |
| 2 | cpu | 10 | Tạo mẫu công việc CPU hữu hạn |
| 3 | wait | 10 | Phân biệt latency và CPU |
| 4 | error | 5 | Xác minh lỗi/log/trace |

Điều chỉnh thời lượng và nhịp theo năng lực lab. Đây không phải load test xác định công suất.

Ví dụ gọi một lượt từ shell có curl, sau khi endpoint đã triển khai theo hợp đồng:

```shell
curl --max-time 10 "http://localhost:8080/checkout?mode=normal"
```

Địa chỉ minh họa chỉ đúng nếu ứng dụng lab được expose tại đó. Error mode có thể trả phản hồi lỗi có chủ đích; ghi rõ kết quả nguồn thay vì gọi mọi phản hồi khác 200 là lỗi hệ thống ngoài dự kiến.

Ghi thời gian UTC bắt đầu/kết thúc, version và số thành công/thất bại. Đó là đối chứng khi đọc count, logs, trace mẫu và profiles.

Không yêu cầu số log bằng số request nếu handler ghi nhiều event. Không yêu cầu số trace tìm được bằng mọi request khi đang dùng sampling.

## 20. Triển khai version mới và kiểm chứng phạm vi

Giữ service=checkout-api, env=lab; đổi code hoặc artifact lab sang version=2.1.1. Cập nhật cả metadata deployment và giá trị runtime theo nguồn build đã chọn.

Pricing vẫn version=1.4.0 nếu không được triển khai lại với code mới. Đừng đổi version của dependency chỉ để các bảng trông giống nhau.

Lặp workload normal và một mode cần quan sát. Trong khoảng rollout có thể tồn tại cả 2.1.0 và 2.1.1; ghi thời gian overlap.

Kiểm tra:

| Tín hiệu | Câu hỏi |
| --- | --- |
| Custom metric | Group version có cả tập dự kiến không? |
| Logs | Event mới có đúng official service và version không? |
| Traces | Checkout mới có 2.1.1, Pricing vẫn 1.4.0 không? |
| Profiles | Có profile của runtime 2.1.1 không? |
| Container metrics | Metadata workload có cập nhật phù hợp không? |

So các cửa sổ tải tương đương nếu đánh giá thay đổi hiệu năng. Mục tiêu chính ở bước này là chứng minh danh tính rollout; vài chục request chưa đủ để kết luận một thay đổi p99 nhỏ là có ý nghĩa.

## 21. Bài thử lỗi tag có chủ đích

Chỉ thực hiện trong lab, mỗi lần một lỗi và có cấu hình khôi phục.

### Lỗi A: env của metric khác traces

Đổi nguồn tags của custom metrics thành env:test trong khi tracer vẫn env:lab. Query env:lab mất metric nhưng traces còn.

Cần chứng minh tên metric không filter có dữ liệu và tag thực nhận khác. Sửa đúng client metrics hoặc nguồn metadata; không nới mọi query production để bao cả giá trị sai.

### Lỗi B: log có trường riêng nhưng official service sai

Cho một tuyến log giữ app_service=checkout-api nhưng official service nhận tên khác. Mở event để phân biệt hai trường.

Sửa mapping và nguồn danh tính theo quy ước lab. Xác minh event mới, liên kết log–trace và consumer liên quan.

### Lỗi C: version mới chỉ đổi ở tracer

Giữ label/container metadata hoặc client metrics ở 2.1.0, tracer đã 2.1.1. So các tín hiệu cùng cửa sổ để tìm điểm bất nhất.

Sửa nguồn cấu hình chung và kiểm tra rollout hoàn tất. Không sửa dữ liệu lịch sử để giả rằng chúng luôn đồng nhất.

### Lỗi D: JSON encoder bỏ correlation context

Giữ tracing hoạt động và log injection bật, nhưng không xuất ID ra JSON. Raw log không có trường nên backend không thể parse ra ID.

Khôi phục encoder/context phù hợp và kiểm tra event trong active span. Không tạo ID giả trong processor.

Với mỗi lỗi, ghi triệu chứng, nguồn sai, bằng chứng, thay đổi và kết quả sau sửa.

## 22. Bảng chẩn đoán khi chưa liên kết được

| Hiện tượng | Kiểm tra ưu tiên |
| --- | --- |
| Cả tín hiệu không có | Đường thu, endpoint, site/org và thời gian |
| Không filter có, có filter thì mất | Giá trị tag thực nhận |
| Trace có, metric thiếu version | Nguồn tạo/enrich custom metrics |
| Log có ID trong message nhưng không liên kết | Parsing, attribute path và kiểu ID |
| Log service khác span service | Official service và mapping |
| Async log trỏ request khác | Context capture/activation và cleanup |
| Profile có nhưng trace-to-profile không có | Hỗ trợ runtime, scope và thời gian |
| Version mới xuất hiện ở một tín hiệu | Metadata/runtime/client chưa cùng nguồn |
| CPU host không có version ứng dụng | Phạm vi hạ tầng dùng chung |
| Log có ID nhưng trace không tìm được | Sampling, retention, site và cửa sổ |

Bắt đầu từ một event hoặc request biết rõ, không từ một dashboard tổng hợp nhiều service. Một biểu đồ tổng đẹp có thể che một nhánh thiếu tags.

Ghi rõ “chưa đủ bằng chứng” khi không biết tập dữ liệu có được giữ hay không. Đừng biến mọi hiện tượng thành lỗi tagging.

## 23. Giữ cardinality và chi phí trong phạm vi lab

Ba tag chuẩn cần giá trị có vòng đời rõ. Service không đổi theo request; env là tập hữu hạn; version đổi theo bản code được triển khai.

Các dimension bổ sung cần trả lời một câu hỏi. Trước khi thêm tag cho metric, hỏi:

- Có cần lọc/group theo nó không?
- Có bao nhiêu giá trị và tổ hợp?
- Có ổn định qua thời gian không?
- Nó có thể chứa thông tin người dùng hoặc bí mật không?
- Có phù hợp đặt ở log/span attribute thay vì metric tag không?

Không đưa Trace ID/Span ID thành metric tags để phục vụ correlation. Dùng chúng ở nơi có ý nghĩa theo request, còn metrics giữ dimension tổng hợp.

Theo dõi lượng dữ liệu trước/sau lab, cấu hình sampling và profile workload. Kết thúc các mode thử và cấu hình tạm theo kế hoạch. Không để error/debug workload tiếp tục chạy chỉ vì đã chụp đủ ảnh minh chứng.

Tag team giúp tìm owner nhưng không tự chứng minh mọi sản phẩm đã được phân bổ chi phí theo tag đó. Kiểm tra cơ chế quản trị riêng nếu dự án cần báo cáo chi phí.

## 24. Hồ sơ nghiệm thu

Mẫu báo cáo:

```text
Kiến trúc và runtime:
Site/org lab:
Phiên bản Agent/SDK/JDK:
Nguồn metadata chuẩn:
Bảng env/service/version/team:

Workload và cửa sổ UTC:
Metric:
  tên, type, unit, tags, query và đối chứng
Logs:
  raw event, parsed identity, ID paths
Trace:
  Trace ID, các service, parent/span mong đợi
Profile:
  service/version/runtime/time và type
Liên kết:
  metric scope → trace mẫu
  trace → logs → trace
  trace/span → profile khi được hỗ trợ

Rollout:
  version cũ/mới và bằng chứng theo tín hiệu
Lỗi chủ đích:
  triệu chứng, nguyên nhân, sửa và readback dữ liệu mới
Sampling/indexing:
  cấu hình và giới hạn ảnh hưởng kết quả
Usage/overhead:
  quan sát trong phạm vi lab
Cấu hình tạm đã kết thúc:
Hạn chế còn lại:
```

Ảnh chụp hoặc liên kết query cần có scope và thời gian đủ để người khác kiểm tra. Không đưa API key, payload nhạy cảm hoặc thông tin không liên quan vào báo cáo.

Một nút chuyển trang hoạt động chưa đủ nghiệm thu. Cần kiểm tra các ID/danh tính và chứng minh liên kết đưa tới đúng dữ liệu.

## 25. Tiêu chí hoàn tất và tự kiểm tra

| Tiêu chí | Đạt khi |
| --- | --- |
| Quy ước | env/service/version có ý nghĩa, owner và nguồn rõ |
| Runtime | Cấu hình thực nhận phù hợp artifact/deployment |
| Metrics | Tags/type/unit và aggregation đúng hợp đồng |
| Logs | Structured attributes và official service đúng |
| Correlation IDs | Lấy từ active context, parse đúng, không ID giả |
| Distributed trace | Hai service giữ danh tính riêng và quan hệ đúng |
| Profiles | Đúng runtime/service/version/thời gian |
| Trace-to-profile | Kiểm chứng trong nền tảng hỗ trợ, nêu giới hạn |
| Rollout | Phân biệt được dữ liệu version cũ và mới |
| Chẩn đoán | Ít nhất một lỗi tag được chứng minh và sửa đúng nguồn |
| Quản trị | Không có dimension vô hạn hoặc workload thử bỏ quên |

Trả lời các câu hỏi:

1. Vì sao service của hai ứng dụng không được đặt giống nhau?
2. Vì sao cùng env/service/version chưa đủ để log thuộc một request?
3. Vì sao metric không nên có Trace ID làm tag?
4. Log có ID nhưng trace không còn tìm được có luôn là lỗi injection không?
5. Profile không hiện một method ngắn có chứng minh method chưa chạy không?
6. Version của dependency có cần đổi khi chỉ Checkout rollout không?
7. Khi official log service sai nhưng custom field đúng, cần kiểm tra lớp nào?
8. Bằng chứng nào cho thấy đã sửa nguồn cấu hình thay vì chỉ nới query?

Kết quả của bài là một chuỗi điều tra có danh tính nhất quán: metrics giúp chọn phạm vi và thời điểm, traces giúp xem đường thực thi, logs cung cấp sự kiện của request, profiles giúp tìm giả thuyết ở cấp code. Mỗi bước giữ đúng ngữ nghĩa và giới hạn của tín hiệu, để liên kết dữ liệu phục vụ quyết định vận hành.
