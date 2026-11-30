# Gửi trực tiếp đến OTLP intake trong trường hợp phù hợp

Gửi trực tiếp nghĩa là OpenTelemetry SDK hoặc exporter của nền tảng chuyển telemetry qua HTTPS đến Datadog, không đi qua Datadog Agent hay OpenTelemetry Collector do bạn vận hành. Lựa chọn này hữu ích khi không thể đặt thêm tiến trình thu thập cạnh ứng dụng, nhưng các trách nhiệm về cấu hình, dữ liệu và độ tin cậy sẽ nằm gần ứng dụng hơn.

Bài học tập trung vào ba tín hiệu metrics, logs và traces: chọn đúng đường gửi, cấu hình exporter, kiểm chứng dữ liệu phục vụ điều tra và nhận biết khi nào cần chuyển sang Collector.

## 1. Chọn direct intake dựa trên ràng buộc triển khai

Datadog khuyến nghị Agent hoặc Collector cho hệ thống production có thể triển khai các thành phần này. Chúng cung cấp nơi tập trung để bổ sung metadata, xử lý tín hiệu và điều khiển sampling. Direct intake phù hợp khi môi trường hạn chế tiến trình phụ, như function ngắn hạn hoặc nền tảng managed. Hãy kiểm tra danh sách managed platform trước khi chọn endpoint theo tín hiệu. [Datadog OTLP intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/).

Ví dụ, nhóm thanh toán chạy một tác vụ đối soát trên dịch vụ managed. Nền tảng cho phép khai báo OTLP exporter nhưng không cho chạy sidecar. Nhóm vẫn cần biết tác vụ nào thất bại, bản phát hành nào gây chậm và bước gọi ngân hàng mất bao lâu. Gửi trực tiếp là một phương án triển khai có thể đánh giá.

Một nhóm khác quản lý toàn bộ Kubernetes cluster, có nhiều dịch vụ và cần xóa thuộc tính nhạy cảm theo chính sách chung. Với bối cảnh đó, chi phí vận hành một Collector có thể đổi lại việc kiểm soát dữ liệu thuận tiện hơn.

| Câu hỏi về hệ thống | Dấu hiệu direct intake phù hợp | Dấu hiệu nên cân nhắc Collector |
|---|---|---|
| Có được chạy tiến trình thu thập riêng không? | Nền tảng không cho phép | Có thể vận hành sidecar, daemon hoặc gateway |
| Metadata cần bổ sung ở đâu? | SDK hoặc nền tảng đã cung cấp đủ | Cần phát hiện tài nguyên và chuẩn hóa chung |
| Chính sách thay đổi thường xuyên không? | Ít dịch vụ, cấu hình tương đối ổn định | Nhiều nhóm cần một chính sách áp dụng tập trung |
| Khóa truy cập được giữ ở đâu? | Backend tin cậy hoặc secret của nền tảng | Cần thu hẹp nơi phân phối khóa |
| Khi mạng gián đoạn, có yêu cầu giữ dữ liệu lâu không? | Chấp nhận mức mất dữ liệu đã định lượng | Cần hàng đợi và cơ chế lưu bền phù hợp |
| Có cần xử lý trace trước khi quyết định giữ không? | Sampling tại SDK đáp ứng nhu cầu | Cần quyết định dựa trên thông tin của cả trace |

Đây là các câu hỏi thiết kế. Một câu trả lời thuận lợi chưa đủ để quyết định thay toàn bộ pipeline.

## 2. Đặt ranh giới rõ giữa instrumentation và export

```mermaid
flowchart LR
    R[Yêu cầu hoặc tác vụ] --> I[Instrumentation]
    I --> S[OpenTelemetry SDK]
    S --> B[Batch và bộ đệm trong tiến trình]
    B --> E[OTLP HTTP exporter]
    E --> D[Datadog intake theo site và tín hiệu]
    D --> Q[Truy vấn và điều tra]
```

Instrumentation tạo span, ghi phép đo hoặc phát log record. SDK xử lý những bản ghi đó. Exporter mã hóa và gửi chúng đến backend. Thay endpoint chỉ thay đích gửi; nó không tự bổ sung instrumentation còn thiếu.

Ví dụ:

- Có HTTP server instrumentation nhưng không có instrumentation cho thư viện truy cập cơ sở dữ liệu: trace có thể thiếu đoạn truy vấn.
- Có metric exporter nhưng ứng dụng chưa đăng ký meter hoặc periodic reader: chưa có cơ sở để mong đợi custom metric.
- Có log exporter nhưng logging framework chưa nối vào OpenTelemetry: dòng ghi ra console chưa chắc trở thành OTLP log record.
- Có biến môi trường exporter nhưng SDK khởi tạo thủ công bỏ qua chúng: cấu hình triển khai chưa tác động đến SDK đang chạy.

Trước khi điều tra mạng, hãy xác định cụ thể SDK nào được khởi tạo, provider nào đã đăng ký và instrumentation nào tạo dữ liệu.

## 3. Chọn endpoint theo nền tảng, site và tín hiệu

Endpoint là một phần của cấu hình định tuyến. Cần xác định đồng thời:

1. Nền tảng có endpoint chuyên biệt được Datadog công bố hay không.
2. Organization đang dùng Datadog site nào.
3. Đang gửi traces, metrics hay logs.
4. Exporter thực tế dùng giao thức nào.

Direct trace intake hỗ trợ OTLP qua HTTP với Protobuf hoặc JSON; không hỗ trợ gRPC. Trong bài này dùng `http/protobuf` để giữ ví dụ nhất quán. [Datadog OTLP traces intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/traces/).

Không dùng hostname lấy từ một organization khác chỉ vì tên sản phẩm giống nhau. Cũng không suy rằng ba tín hiệu luôn dùng cùng hostname. Mở trang cấu hình chính thức tương ứng, chọn đúng site rồi lấy URL đầy đủ:

| Giá trị cần chuẩn bị | Trang lấy cấu hình | Phần đường dẫn tín hiệu |
|---|---|---|
| URL traces | [OTLP traces](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/traces/) | `/v1/traces` |
| URL metrics | [OTLP metrics](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/) | `/v1/metrics` |
| URL logs | [OTLP logs](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/logs/) | `/v1/logs` |
| URL dành cho nền tảng managed | [Managed platforms](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/managed_platforms/) | Theo hướng dẫn của nền tảng và tín hiệu |

### Phân biệt endpoint gốc và endpoint riêng từng tín hiệu

Với OTLP/HTTP, biến chung `OTEL_EXPORTER_OTLP_ENDPOINT` là URL gốc để SDK xây dựng đường dẫn tín hiệu. Biến riêng như `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` chứa URL cho traces, gồm đường dẫn cần thiết. Khả năng đọc biến môi trường còn tùy SDK. [Cấu hình OTLP exporter của OpenTelemetry](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/).

Ví dụ minh họa quy tắc URL, không phải địa chỉ Datadog thực:

```text
Biến chung:
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-backend.example.invalid
SDK HTTP xây dựng:
https://otel-backend.example.invalid/v1/traces

Biến riêng:
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://otel-backend.example.invalid/v1/traces
SDK dùng URL riêng đã cấu hình.
```

Địa chỉ có hậu tố `.invalid` chỉ dùng giải thích. Không triển khai nguyên ví dụ này.

Một lỗi thường gặp là đặt URL đã có `/v1/traces` vào biến endpoint gốc, rồi exporter bổ sung đường dẫn thêm lần nữa. Khi chẩn đoán, kiểm tra URL đích cuối cùng sau khi SDK áp dụng cấu hình.

## 4. Cấu hình ví dụ cho một backend tin cậy

Ví dụ sau dùng PowerShell, phù hợp với ứng dụng đã có OpenTelemetry SDK hoặc cơ chế tự cấu hình tương thích. Ba placeholder phải được thay bằng URL HTTPS thật lấy từ tài liệu đúng site. Khóa `DD_API_KEY` phải được hệ thống quản lý secret cung cấp sẵn.

```powershell
if ([string]::IsNullOrWhiteSpace($env:DD_API_KEY)) {
    throw 'Thiếu Datadog API key trong môi trường tiến trình'
}

$env:OTEL_SERVICE_NAME = 'reconciliation-worker'
$env:OTEL_RESOURCE_ATTRIBUTES = 'deployment.environment.name=staging,service.version=2026.11.29'

$env:OTEL_EXPORTER_OTLP_TRACES_PROTOCOL = 'http/protobuf'
$env:OTEL_EXPORTER_OTLP_TRACES_ENDPOINT = '<YOUR_OTLP_TRACES_ENDPOINT>'
$env:OTEL_EXPORTER_OTLP_TRACES_HEADERS = 'dd-api-key=' + $env:DD_API_KEY + ',compute_stats=true'

$env:OTEL_EXPORTER_OTLP_METRICS_PROTOCOL = 'http/protobuf'
$env:OTEL_EXPORTER_OTLP_METRICS_ENDPOINT = '<YOUR_OTLP_METRICS_ENDPOINT>'
$env:OTEL_EXPORTER_OTLP_METRICS_HEADERS = 'dd-api-key=' + $env:DD_API_KEY
$env:OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE = 'delta'

$env:OTEL_EXPORTER_OTLP_LOGS_PROTOCOL = 'http/protobuf'
$env:OTEL_EXPORTER_OTLP_LOGS_ENDPOINT = '<YOUR_OTLP_LOGS_ENDPOINT>'
$env:OTEL_EXPORTER_OTLP_LOGS_HEADERS = 'dd-api-key=' + $env:DD_API_KEY
```

Khởi động ứng dụng từ môi trường đã thiết lập hoặc khai báo các biến tương ứng bằng cơ chế của nền tảng triển khai. Thiết lập biến trong một cửa sổ terminal không thay đổi môi trường của tiến trình đã chạy trước đó.

Mẫu cấu hình này cần được thu gọn theo tín hiệu thực sự sử dụng. Nếu mới triển khai traces, chỉ bật traces và xác nhận trước khi mở rộng.

Các điểm cần hiểu khi áp dụng:

- `OTEL_SERVICE_NAME` đặt tên dịch vụ ổn định để tìm kiếm và nhóm dữ liệu.
- Resource attributes mô tả môi trường và phiên bản của tiến trình.
- Header `dd-api-key` dùng khóa Datadog cho intake.
- `compute_stats=true` yêu cầu tính trace metrics trên đường direct trace intake.
- Temporality của metrics phải được SDK thực hiện thật; khai báo biến chưa chứng minh SDK đã áp dụng.
- Các biến trên không cài SDK, không tự đăng ký provider và không tự tạo log bridge.

Nếu SDK được cấu hình bằng mã, hãy ánh xạ từng giá trị sang API của phiên bản đang dùng. Một số API nhận URL đầy đủ; một số tách host và URL path. Đọc chữ ký phương thức thay vì chuyển nguyên chuỗi giữa các ngôn ngữ.

Không đưa API key vào mã nguồn, ví dụ gửi cho đồng nghiệp, ảnh chụp cấu hình hoặc log debug. Khi kiểm tra, chỉ ghi nhận khóa có được nạp hay chưa, không in nội dung header.

## 5. Managed platform và serverless cần cấu hình riêng

### Managed platform có endpoint chuyên biệt

Nếu nền tảng xuất hiện trong danh sách hỗ trợ, dùng endpoint chuyên biệt của nó. Datadog chỉ rõ nhóm endpoint này không dùng header `dd-otlp-source`; cần bỏ header đó khi chuyển từ cấu hình generic. Metadata host gửi đến đây không tự đưa host vào Infrastructure Host List. [OTLP intake cho managed platforms](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/managed_platforms/).

Trong thực tế có hai chủ thể có thể xuất dữ liệu:

| Chủ thể export | Nơi khai báo endpoint và key | Việc cần xác nhận |
|---|---|---|
| Exporter do nền tảng quản lý | Trang tích hợp hoặc secret của nền tảng | Nền tảng xuất những tín hiệu nào và gắn metadata nào |
| SDK chạy trong ứng dụng | Môi trường hoặc mã khởi tạo ứng dụng | SDK có tương thích cấu hình endpoint chuyên biệt không |

Trước khi bật exporter trong ứng dụng, kiểm tra nền tảng đã gửi cùng dữ liệu hay chưa. Một log có thể được xuất từ nền tảng và từ SDK cùng lúc; hai đường thành công vẫn có thể tạo bản ghi trùng.

### Serverless theo hướng dẫn cloud tương ứng

Hướng dẫn serverless của Datadog dùng các header traces `dd-api-key`, `dd-otlp-source=serverless` và `compute_stats=true`. SDK phải cung cấp resource attributes theo từng nền tảng; dùng thuộc tính platform để nhận diện workload. [OTLP intake cho serverless](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/serverless/).

Ví dụ sửa riêng dòng header traces khi đã xác định đúng nhánh serverless:

```powershell
$env:OTEL_EXPORTER_OTLP_TRACES_HEADERS = 'dd-api-key=' + $env:DD_API_KEY + ',dd-otlp-source=serverless,compute_stats=true'
```

Không áp dụng dòng này đồng loạt cho mọi managed endpoint. Tên gọi “serverless” trong kiến trúc nội bộ không đủ để suy ra bộ header; cần bám theo đường cấu hình được Datadog công bố cho nền tảng thực tế.

Với function ngắn hạn, còn phải thử trường hợp kết thúc rất nhanh và trường hợp timeout. Bộ đệm nằm trong tiến trình có thể chưa kịp gửi khi runtime dừng hoặc đóng băng. Tích hợp vòng đời, flush và shutdown phải theo SDK cùng runtime đang dùng, có thời hạn rõ ràng.

## 6. Metrics: temporality phải đúng trước khi gửi

Direct metrics intake yêu cầu delta đối với dữ liệu có aggregation temporality; cumulative bị từ chối. Nếu SDK hỗ trợ, dùng `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta`; nếu không, cấu hình bằng API của SDK. Theo tài liệu hiện hành từ ngày 01/09/2026, explicit và exponential histogram được lưu native; các trường `histograms`, `summaries` trong header metric config bị bỏ qua. [Datadog OTLP metrics intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/).

### Hiểu delta qua một ví dụ đếm

Giả sử tác vụ ghi một phép tăng counter cho mỗi hồ sơ xử lý. Ba khoảng liên tiếp xử lý 8, 5 và 9 hồ sơ:

| Khoảng quan sát | Hồ sơ trong khoảng | Tổng từ lúc khởi động |
|---|---:|---:|
| 0–10 giây | 8 | 8 |
| 10–20 giây | 5 | 13 |
| 20–30 giây | 9 | 22 |

Dãy delta là 8, 5, 9, đi cùng cửa sổ thời gian tương ứng. Dãy cumulative là 8, 13, 22, cùng tích lũy từ điểm bắt đầu. Nếu đổi nhãn temporality của dãy cumulative thành delta mà giữ nguyên giá trị, phép cộng sẽ thành 43 thay vì 22.

Temporality thuộc mô hình Sum, Histogram và ExponentialHistogram. Gauge biểu diễn giá trị lấy mẫu ở một thời điểm, không có cùng ý nghĩa tích lũy đó. Vì vậy không lấy hiệu giữa hai giá trị nhiệt độ hoặc số kết nối hiện tại chỉ để “đổi gauge sang delta”. [Mô hình dữ liệu metrics của OpenTelemetry](https://opentelemetry.io/docs/specs/otel/metrics/data-model/).

Ví dụ trên là phép minh họa số học, không phải yêu cầu ứng dụng tự trừ counter. SDK phù hợp sẽ quản lý phép tổng hợp cùng mốc thời gian.

### Đừng kiểm chứng bằng việc “thấy một đường trên biểu đồ”

Với custom metric đối soát, cần trả lời:

- Phép đo đại diện cho hồ sơ bắt đầu, hoàn tất hay thất bại?
- Một lần retry có tạo phép đo mới không?
- Đơn vị của duration là giây hay mili giây?
- Khi tiến trình khởi động lại, chuỗi dữ liệu được nhận diện thế nào?
- Metric có gắn mã hồ sơ hoặc request ID khiến số chuỗi tăng mạnh không?
- Số liệu từ một workload có đang đi qua cả direct exporter và pipeline cũ không?

Đặt tên metric và dimensions trước khi cấu hình dashboard. Ví dụ dùng trạng thái hữu hạn `result=success|failure` sẽ dễ kiểm soát hơn dùng toàn bộ thông báo exception làm dimension.

Khi xem percentile histogram, kiểm tra kiểu metric, đơn vị và cấu trúc bucket phù hợp với thời gian cần phân tích. Một p99 có hình dáng hợp lý chưa chứng minh dữ liệu gốc có độ phân giải phù hợp gần ngưỡng cảnh báo.

## 7. Traces và số liệu APM là hai kết quả cần xác minh

Datadog không mặc định tính trace metrics cho traces gửi trực tiếp. Header `compute_stats=true` bật việc tính này; hướng Collector được khuyến nghị có thể tính APM trace metrics trước sampling. [Cấu hình trace metrics khi direct ingest](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/traces/).

Đặt ba điểm quan sát trong một ví dụ:

```text
100 yêu cầu đến ứng dụng
    |
    +-- SDK quyết định ghi/xuất 10 trace
              |
              +-- Direct intake nhận các span đã xuất
                         |
                         +-- Thống kê từ dữ liệu intake nhận được
```

Đây là tình huống giả định để nhận diện giới hạn dữ liệu. Nếu SDK loại bỏ thông tin trước exporter, một header gửi đến backend không thể tạo lại các span chưa từng được xuất. Không suy ra rằng bật tính thống kê sẽ phục hồi đầy đủ mọi yêu cầu đã bị sampling loại bỏ.

Vì vậy, tách hai tiêu chí nghiệm thu:

| Tiêu chí | Cách đánh giá trong thử nghiệm nhỏ |
|---|---|
| Có trace để điều tra | Tìm được request thử, xem các span và quan hệ cha con |
| Có số liệu lưu lượng, lỗi, độ trễ phù hợp | So với số yêu cầu và lỗi chủ động tạo, có xét sampling và cửa sổ thời gian |

Một trace có thể gồm lời gọi API ngoài, truy vấn dữ liệu và xử lý nội bộ. Khi debug, đối chiếu span name, span kind, status, thời gian và quan hệ giữa các dịch vụ. Cùng tên service chưa chứng minh context đã truyền xuyên qua HTTP hoặc hàng đợi.

Nếu mục tiêu là SLO dựa trên toàn bộ yêu cầu, cần chọn nguồn đo bảo toàn ý nghĩa đó. Có thể dùng metric nghiệp vụ hoặc HTTP metric được thiết kế độc lập với việc giữ trace, rồi đối chiếu với traces phục vụ điều tra.

## 8. Logs cần một đường tạo OTLP log record thực sự

OTLP logs intake nhận dữ liệu qua exporter HTTP. Tài liệu còn mô tả tùy chọn `keep_raw_message`: mặc định body JSON có thể được phân tách thành thuộc tính; bật tùy chọn này giữ body dưới dạng chuỗi `message`. Chỉ thay đổi khi có nhu cầu parsing rõ ràng. [Datadog OTLP logs intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/logs/).

Từ phía ứng dụng, cần phân biệt:

```text
Logging framework
    -> bridge hoặc appender OpenTelemetry
    -> LoggerProvider và processor
    -> OTLP log exporter
    -> Datadog logs intake
```

Ghi JSON ra stdout có thể là một pipeline khác, phụ thuộc nền tảng có thu console log hay không. Một HTTP POST chứa JSON tùy ý cũng không tự trở thành OTLP/HTTP JSON hợp lệ.

Ví dụ log phục vụ đối soát nên thể hiện kết quả và ngữ cảnh kỹ thuật:

```json
{
  "message": "Reconciliation batch completed",
  "batch.result": "success",
  "batch.records": 22,
  "dependency": "bank-gateway"
}
```

Đây chỉ là body minh họa, không phải envelope để gửi trực tiếp vào OTLP endpoint. SDK tạo resource, scope, timestamp và các trường chuẩn của log record.

Khi log được tạo trong context của một span, kiểm tra SDK/bridge có đưa trace ID và span ID vào trường tương ứng hay không. Nếu xử lý chuyển sang luồng hoặc tác vụ bất đồng bộ, context phải đi cùng công việc. Không tự sinh một trace ID mới cho log rồi kỳ vọng nó liên kết với trace hiện có.

Trong thử nghiệm, tạo một lỗi chủ động, lấy trace của request đó và tìm log liên quan. Nếu không liên kết được, kiểm tra context và mapping trước khi sửa mọi log pipeline cùng lúc.

## 9. Metadata quyết định khả năng tìm lại dữ liệu

Ở đường direct, resource detection cần thực hiện trong SDK hoặc nền tảng trước khi export. Datadog hướng dẫn dùng resource attributes của platform cho serverless và managed workloads thay vì đặt `host.name` tùy tiện. [Hostname và tagging cho direct OTLP intake](https://docs.datadoghq.com/opentelemetry/config/hostname_tagging/).

Một bộ nhận diện tối thiểu trong ví dụ:

| Ý nghĩa | Giá trị minh họa | Mục đích |
|---|---|---|
| Dịch vụ | `reconciliation-worker` | Tìm workload |
| Môi trường | `staging` | Tách thử nghiệm và vận hành |
| Phiên bản | `2026.11.29` | So sánh bản phát hành |
| Nền tảng | Thuộc tính đúng với cloud/runtime | Gắn telemetry vào tài nguyên phù hợp |
| Kết quả nghiệp vụ | Tập hữu hạn đã định nghĩa | Phân tích tỷ lệ thành công |

Các giá trị minh họa không thay danh sách resource attributes bắt buộc của nền tảng. Dùng detector được SDK hỗ trợ hoặc khai báo theo hướng dẫn tương ứng.

Đừng tạo một hostname mới cho mỗi lần gọi function chỉ để dễ tìm. Nếu cần phân biệt một execution, chọn trường phù hợp và xem xét nơi trường đó xuất hiện. Một định danh hữu ích để tìm trace chưa chắc nên được biến thành dimension của mọi metric.

Cũng cần kiểm tra dữ liệu hiển thị sau ingestion. Một thuộc tính có trong payload chưa chứng minh nó được lập chỉ mục hoặc trở thành tag theo cách nhóm đang truy vấn.

## 10. Bộ đệm, batch và vòng đời là phần của thiết kế

Direct export sử dụng tài nguyên và kết nối mạng của tiến trình ứng dụng. Khi đường truyền chậm, đội vận hành cần biết dữ liệu chờ ở đâu, chờ tối đa bao lâu và bị bỏ ở điều kiện nào.

Giả sử một workload tạo trung bình 120 span mỗi giây. Nếu đích không nhận trong 20 giây thì phát sinh 2.400 span chờ gửi. Với kích thước giả định 1 KiB mỗi span, riêng phần dữ liệu xấp xỉ 2,34 MiB, chưa gồm đối tượng trong bộ nhớ, metadata và overhead. Đây là ước lượng dung lượng cho bài tập, không phải số mặc định của SDK.

Từ đó cần thử:

- Kích thước queue hữu hạn và hành vi khi queue đầy.
- Batch size cùng khoảng export có phù hợp lưu lượng không.
- Timeout của exporter có làm tác vụ giữ tài nguyên quá lâu không.
- Flush khi shutdown có bị giới hạn bởi thời gian nền tảng cho phép không.
- Lỗi exporter có quan sát được mà không tạo vòng lặp log lỗi liên tục không.

Batch lớn giảm số request nhưng tăng dữ liệu có thể nằm trong một lần gửi. Batch nhỏ giảm thời gian chờ ở tải thấp nhưng tăng số request. Chọn theo số đo của workload, không chỉ theo throughput lúc tải cao.

Không gọi flush đồng bộ sau mọi request chỉ để chắc chắn “đã gửi”. Nếu tích hợp nền tảng yêu cầu flush ở một ranh giới vòng đời, hãy giới hạn thời gian và đo tác động đến độ trễ thực tế.

### Giới hạn payload của intake

Theo tài liệu hiện hành, giới hạn mỗi request trước nén là:

| Tín hiệu | Kích thước tối đa |
|---|---:|
| Metrics | 5,1 MiB |
| Logs | 5,1 MiB |
| Traces | 15 MiB |

HTTP 413 yêu cầu giảm kích thước batch hoặc điều chỉnh tần suất flush. Nén payload không làm mất giới hạn tính trên kích thước chưa nén. [Giới hạn Datadog OTLP intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/).

Một log exception quá lớn có thể làm hỏng cả giả định “mỗi batch chỉ có vài bản ghi”. Ngoài giới hạn số bản ghi, cần kiểm soát kích thước thuộc tính và body từ nguồn.

## 11. Phân biệt chấp nhận giao thức và dữ liệu có thể sử dụng

OTLP/HTTP có phản hồi partial success với mã HTTP 200 và số phần tử bị từ chối trong body. Theo đặc tả, client không retry toàn request khi nhận partial success. Vì vậy chỉ đếm HTTP thành công là chưa đủ. [Đặc tả phản hồi OTLP](https://opentelemetry.io/docs/specs/otlp/).

Không giả định mọi SDK đều hiển thị chẩn đoán ở cùng nơi. Xác định logger hoặc telemetry nội bộ của phiên bản đang dùng, rồi thu thập thông tin lỗi đã che khóa và payload nhạy cảm.

| Hiện tượng | Kiểm tra trước | Hướng xử lý |
|---|---|---|
| Không có kết nối ra ngoài | DNS, route, proxy, chính sách egress | Thử từ đúng runtime chạy ứng dụng |
| Lỗi TLS | Trust store, chứng chỉ, proxy | Sửa cấu hình tin cậy phù hợp |
| HTTP 401 hoặc 403 | Key, site, endpoint cuối cùng | Đối chiếu cấu hình và quyền truy cập; không in key |
| HTTP 404 | Hostname và URL path | Kiểm tra cách SDK ghép endpoint |
| HTTP 400 | Encoding, envelope, kiểu dữ liệu | Xem lỗi chi tiết và cấu hình exporter |
| HTTP 413 | Payload trước nén | Giảm batch và dữ liệu quá lớn |
| HTTP 429 hoặc lỗi tạm thời | Chẩn đoán exporter, giới hạn và retry của SDK | Điều chỉnh tải, backoff và queue theo khả năng SDK |
| Trace có nhưng số liệu APM thiếu | Header thống kê và sampling trước intake | Đối chiếu bằng lưu lượng thử đã biết |
| Metrics thiếu | Temporality và periodic reader | Xác nhận dữ liệu SDK thực sự export |
| Logs thiếu | Bridge, provider và vòng đời ứng dụng | Tạo log record thử có thể nhận diện |

Bảng là thứ tự điều tra gợi ý, không khẳng định mỗi mã lỗi chỉ có một nguyên nhân. Dùng body phản hồi và ngữ cảnh runtime để thu hẹp.

Khi mất kết nối sau khi gửi, client có thể không biết server đã nhận hay chưa. Đừng xây quy trình dựa trên giả định telemetry được giao chính xác một lần. Khả năng trùng dữ liệu là một giới hạn cần tính đến khi đổi đường xuất hoặc retry. [Giới hạn xác nhận và trùng dữ liệu của OTLP](https://opentelemetry.io/docs/specs/otlp/).

## 12. Quản lý secret và dữ liệu ngay từ nguồn

Đường direct đưa API key đến exporter của ứng dụng hoặc nền tảng. Dùng secret manager, kiểm soát nơi đọc secret và luân chuyển khóa theo quy trình của tổ chức.

Không nhúng khóa Datadog intake vào JavaScript phát cho trình duyệt, ứng dụng client hoặc cấu hình có thể tải công khai. Với telemetry phía người dùng, chọn cơ chế sản phẩm phù hợp với môi trường client thay vì tái sử dụng mẫu backend trong bài.

Trước khi export, xác định dữ liệu nào thực sự cần:

| Dữ liệu | Lựa chọn cho ví dụ đối soát |
|---|---|
| Kết quả xử lý | Tập hữu hạn success/failure |
| Thời gian gọi dependency | Giá trị duration và đơn vị rõ ràng |
| Token hoặc mật khẩu | Không thu thập |
| Nội dung giao dịch đầy đủ | Không dùng làm log mặc định |
| URL chứa định danh khách hàng | Chuẩn hóa route hoặc loại phần nhạy cảm |
| Thông báo lỗi từ hệ thống ngoài | Giới hạn và xử lý trước khi ghi |

Bỏ Collector không có nghĩa bỏ được chính sách dữ liệu. Nếu không có điểm xử lý tập trung trước egress, thư viện instrumentation và mã ứng dụng cần thực hiện phần kiểm soát tương ứng.

Datadog xử lý dữ liệu sau ingestion có thể giúp việc tìm kiếm và hiển thị, nhưng không thay thế mục tiêu ngăn dữ liệu nhạy cảm rời runtime ngay từ đầu.

## 13. Thử nghiệm có số liệu đối chiếu

Thiết kế một đợt thử nhỏ ở môi trường riêng. Không dùng số liệu production biến động để chứng minh cấu hình mới đúng.

### Chuẩn bị

Ghi lại service, environment, version, SDK/exporter, endpoint theo tín hiệu và thời gian thử. Chỉ ghi nhận tên secret hoặc trạng thái đã nạp; không lưu giá trị khóa trong biên bản.

Chọn một đường gửi cho từng tín hiệu. Tạm thời không bật đồng thời đường nền tảng và SDK nếu chúng thu cùng nguồn.

### Tạo tải biết trước

Một kịch bản minh họa:

1. Gửi 20 yêu cầu thành công.
2. Gửi 2 yêu cầu tạo lỗi có chủ đích.
3. Mỗi yêu cầu ghi một metric “đã hoàn tất”.
4. Một lỗi tạo log với thông điệp nhận diện an toàn.
5. Một yêu cầu gọi dependency chậm có kiểm soát.
6. Đợi ít nhất các chu kỳ export đã cấu hình, sau đó kết thúc ứng dụng đúng vòng đời.

Nếu muốn đối chiếu 22 trace trong đợt thử, phải cấu hình sampling thử tương ứng và biết instrumentation tạo những span nào. Không lấy số mọi span để so trực tiếp với số request.

### Đối chiếu kết quả

| Tín hiệu hoặc hành vi | Bằng chứng mong đợi |
|---|---|
| Traces | Tìm được request chậm và vị trí thời gian tăng |
| Lỗi | Request lỗi mang trạng thái và thông tin cần điều tra |
| Logs | Tìm được log thử, kiểm tra context liên quan |
| Counter nghiệp vụ | Tổng theo cửa sổ phù hợp với 22 lần hoàn tất |
| Histogram duration | Đơn vị đúng, phản ánh request chậm |
| Nhận diện | Service, môi trường và phiên bản đúng |
| Exporter | Không có lỗi lặp, partial rejection chưa xử lý hoặc queue đầy |
| Shutdown | Tác vụ ngắn không mất dữ liệu cuối theo mức chấp nhận đã đặt |

Thử thêm một lần chặn egress trong thời gian ngắn, rồi khôi phục. Quan sát bộ nhớ, độ trễ ứng dụng, lỗi exporter và phần dữ liệu bị mất hoặc trùng. Mục tiêu là đo giới hạn của cấu hình, không tạo kỳ vọng lưu bền từ queue trong RAM.

## 14. Đánh giá chi phí bằng dữ liệu thu được

Direct intake giảm một thành phần do nhóm vận hành, nhưng vẫn phát sinh telemetry, request mạng, tài nguyên SDK và công sức duy trì cấu hình.

Trong ví dụ đối soát, thu thập ít nhất:

- Số span, log record và metric series theo môi trường.
- Lượng dữ liệu xuất theo giờ và lúc cao điểm.
- Số request export, tỷ lệ lỗi và thời gian retry.
- CPU, bộ nhớ và độ trễ tác vụ trước/sau khi bật telemetry.
- Thuộc tính nào tạo nhiều giá trị nhất nhưng ít được dùng để điều tra.

Không suy tổng hóa đơn từ số request OTLP. Cách tính sản phẩm, loại dữ liệu và chính sách lưu giữ cần được xem theo tài khoản thực tế. Mục tiêu ở đây là tạo đầu vào đủ tốt cho quyết định thu thập.

Một điều chỉnh có thể là bỏ log thành công quá chi tiết nhưng giữ metric tổng và trace cần thiết. Một điều chỉnh khác là chuẩn hóa route trước khi ghi span để tránh cardinality từ đường dẫn có mã giao dịch. Mỗi thay đổi cần giữ được câu hỏi vận hành mà tín hiệu phải trả lời.

## 15. Khi nào chuyển khỏi direct intake

Xem lại quyết định khi xuất hiện các nhu cầu như:

- Nhiều dịch vụ phải lặp lại cùng chính sách redaction và resource attributes.
- API key phải phân phối đến quá nhiều runtime.
- Cần xử lý tín hiệu hoặc quyết định sampling tập trung.
- Bộ đệm trong ứng dụng không đáp ứng thời gian gián đoạn dự kiến.
- Nhóm cần thu thêm tín hiệu hạ tầng và quản lý metadata thống nhất.

Khi chuyển sang Agent hoặc Collector, lập bảng một đường xuất chủ sở hữu cho mỗi tín hiệu. Thử trên một nhóm instance nhỏ, so sánh cùng tải và thời gian, rồi tắt đường direct cũ theo kế hoạch. Không dựa vào việc backend sẽ tự khử trùng dữ liệu từ hai pipeline.

Một bản ghi quyết định ngắn có thể gồm:

```text
Workload: reconciliation-worker
Lý do chọn direct: runtime không cho chạy Collector
Tín hiệu: traces, metrics nghiệp vụ, logs lỗi
Nguồn endpoint: tài liệu đúng platform và Datadog site
Secret: cấp qua cơ chế quản lý secret của nền tảng
SDK: ghi rõ ngôn ngữ và phiên bản đã thử
Sampling: ghi rõ chính sách và ảnh hưởng đến phép đo
Mất dữ liệu: có giới hạn được kiểm chứng bằng thử gián đoạn
Chủ sở hữu: nhóm vận hành dịch vụ
Điều kiện xem lại: thêm dịch vụ hoặc cần xử lý tập trung
```

## 16. Bài tập vận dụng

Bạn có một function thực hiện gọi API ngoài rồi ghi kết quả vào kho dữ liệu. Function chạy ngắn, nền tảng có tùy chọn xuất OTLP và ứng dụng cũng đã có SDK.

Hãy thiết kế phương án bằng cách trả lời:

1. Đường xuất hiện tại do nền tảng hay SDK sở hữu? Có tín hiệu nào bị xuất hai lần?
2. Có endpoint chuyên biệt cho nền tảng không? URL đã chọn thuộc đúng site chưa?
3. Exporter dùng HTTP/Protobuf và đường dẫn từng tín hiệu thế nào?
4. Metrics có temporality và đơn vị nào?
5. Trace metrics được tính ở đâu, từ những span nào?
6. Function kết thúc nhanh thì dữ liệu cuối được xử lý ra sao?
7. Thuộc tính nào cần để tìm workload, thuộc tính nào không nên thành metric dimension?
8. Một request chậm có thể được lần từ trace sang log bằng bằng chứng gì?
9. Nếu mạng gián đoạn 30 giây, lượng dữ liệu chờ và mức mất có thể chấp nhận là bao nhiêu?
10. Điều kiện nào khiến nhóm phải chuyển sang Collector?

Kết quả tốt là một sơ đồ đường đi, cấu hình đã điền đúng endpoint, danh sách secret được tham chiếu, kịch bản thử và kết quả đối chiếu. Khả năng tìm được một trace là bước đầu; phương án vận hành cần giải thích được ý nghĩa dữ liệu, giới hạn mất dữ liệu và chi phí của toàn bộ đường gửi.