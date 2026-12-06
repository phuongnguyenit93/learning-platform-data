# Giới hạn tín hiệu và mức ổn định của từng thành phần contrib

OpenTelemetry Collector xử lý ba tín hiệu chính: traces, metrics và logs. Mỗi receiver, processor, exporter hoặc connector chỉ hỗ trợ một tập tín hiệu nhất định. Ngoài phạm vi hỗ trợ, mỗi component còn có mức ổn định (stability level) riêng. Hai thông tin này cần được xem cùng nhau khi thiết kế pipeline: component có trong binary chưa chắc xử lý được signal đang cần, và component hỗ trợ signal chưa chắc đã đạt mức ổn định phù hợp cho production.

Điều này đặc biệt quan trọng với các component trong `opentelemetry-collector-contrib`. Contrib là tập hợp nhiều tích hợp do cộng đồng đóng góp; nó không phải một mức maturity chung. Có component Contrib đã ổn định, có component còn alpha hoặc đang phát triển. Mức ổn định có thể khác nhau giữa traces, metrics và logs của cùng một component, đồng thời thay đổi theo phiên bản Collector.

## 1. Phân biệt signal support và stability level

Hai câu hỏi phải được kiểm tra độc lập:

1. **Signal support:** component có nhận, xử lý hoặc xuất signal này không?
2. **Stability:** phần hỗ trợ signal đó đang ở mức phát triển nào trong phiên bản cụ thể?

Ví dụ, một processor có thể hỗ trợ traces và logs nhưng không hỗ trợ metrics. Một component khác có thể hỗ trợ cả ba signal nhưng phần metrics mới ở mức alpha trong khi traces đã stable. Không thể suy ra câu trả lời cho câu hỏi thứ nhất từ câu hỏi thứ hai.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Signal support | Component xử lý loại dữ liệu nào? | Receiver chỉ nhận logs; connector nhận traces và tạo metrics |
| Stability level | Phần hỗ trợ đó trưởng thành đến đâu? | Logs stable, metrics beta |
| Binary availability | Component có được build vào executable không? | `filelog` có trong binary Contrib đang chạy |
| Pipeline enablement | Component có được khai báo và nối vào pipeline không? | `filelog/app` được tham chiếu trong `logs/application` |

Một cấu hình chỉ hợp lệ khi tất cả điều kiện cần thiết đều đúng: component có trong binary, hỗ trợ signal của pipeline, có cấu hình tương thích và được nối đúng trong `service.pipelines`.

## 2. Ba signal của Collector

Collector tổ chức pipeline theo signal:

| Signal | Dữ liệu chính | Pipeline ID mẫu | Nguồn thường gặp |
|---|---|---|---|
| Traces | Spans, span events, parent/child và trace context | `traces` hoặc `traces/ingress` | OTLP, receiver từ hệ thống tracing |
| Metrics | Metric instruments đã tổng hợp và data points | `metrics` hoặc `metrics/platform` | OTLP, host metrics, Prometheus scrape |
| Logs | Log records, severity, body, attributes và timestamps | `logs` hoặc `logs/application` | OTLP, filelog, syslog |

Trong YAML, phần đầu của pipeline ID là signal. Ví dụ `traces/edge` vẫn là pipeline traces; `logs/audit` là pipeline logs. Tên sau dấu `/` chỉ phân biệt pipeline, không mở rộng signal support của component.

## 3. Signal support của từng loại component

Mỗi loại component có vai trò khác nhau trong pipeline:

| Loại component | Vai trò | Điều cần kiểm tra |
|---|---|---|
| Receiver | Đưa dữ liệu từ nguồn vào pipeline | Receiver có nhận được signal đang khai báo không? |
| Processor | Biến đổi hoặc điều tiết dữ liệu trong pipeline | Processor có implementation cho signal đó không? |
| Exporter | Gửi dữ liệu ra đích | Exporter có thể xuất signal đó đến backend không? |
| Connector | Nối pipeline, có thể chuyển signal hoặc tạo dữ liệu mới | Connector nhận signal nào và cung cấp signal nào? |
| Extension | Chức năng bổ trợ cho Collector | Extension thường không nằm trong chuỗi signal như processor/exporter; kiểm tra cách bật qua `service.extensions` |

Không phải mọi component đều hỗ trợ mọi signal. Một receiver chỉ dành cho logs không thể được tham chiếu trong `traces` pipeline. Một processor chỉ có implementation cho traces không thể được thêm vào `metrics` pipeline. Một exporter không hỗ trợ logs cũng không thể xuất log records chỉ vì nó đã được khai báo ở top-level.

Connector cần được xem xét ở cả hai đầu. Ví dụ, connector có thể đóng vai trò exporter ở pipeline traces và receiver ở pipeline metrics để chuyển thông tin span thành metric. Cần kiểm tra cả signal đầu vào lẫn signal đầu ra và maturity tương ứng.

## 4. Ví dụ component và phạm vi signal thường gặp

Bảng dưới đây minh họa phạm vi thường gặp trong hệ sinh thái Collector. Đây không phải ma trận bảo đảm cho mọi release; phiên bản component và distribution đang dùng là nguồn xác nhận cuối cùng.

| Component | Loại | Signal thường hỗ trợ | Ghi chú |
|---|---|---|---|
| `otlp` receiver | Receiver | Traces, metrics, logs | Nhận OTLP qua gRPC/HTTP nếu receiver được build và bật protocol tương ứng |
| `filelog` receiver | Receiver | Logs | Đọc log từ file; không phải receiver traces hoặc metrics |
| `hostmetrics` receiver | Receiver | Metrics | Thu thập số liệu host theo scraper được cấu hình |
| `batch` processor | Processor | Traces, metrics, logs | Gom dữ liệu theo signal trước khi export |
| `attributes` processor | Processor | Traces, metrics, logs | Xử lý attributes theo context mà phiên bản hỗ trợ |
| `otlp` exporter | Exporter | Traces, metrics, logs | Xuất OTLP cho các signal được hỗ trợ trong binary |
| `spanmetrics` connector | Connector | Nhận traces, tạo metrics | Chuyển thông tin span thành metric data; cần nối hai pipeline đúng vai trò |

Ví dụ: `filelog` không thể thay thế `otlp` receiver trong pipeline traces. `hostmetrics` tạo metrics từ host, không đọc log file. `spanmetrics` có hai phía signal khác nhau nên không được hiểu đơn giản là một processor traces thông thường.

## 5. Mức ổn định của component

OpenTelemetry Collector công bố maturity/stability của component theo các mức. Tên và cách hiển thị có thể phụ thuộc tài liệu release, nhưng thường gặp các mức sau:

| Mức | Ý nghĩa thực tế | Cách cân nhắc |
|---|---|---|
| Development | Đang phát triển, hành vi và cấu hình có thể thay đổi đáng kể | Phù hợp thử nghiệm hoặc phát triển; tránh phụ thuộc production quan trọng |
| Alpha | Tính năng còn sớm; breaking changes có thể xảy ra | Dùng khi chấp nhận nâng cấp và kiểm thử thường xuyên |
| Beta | Đã trưởng thành hơn, nhưng vẫn có khả năng thay đổi trước khi stable | Có thể thử trong môi trường giới hạn với kế hoạch nâng cấp rõ |
| Stable | Đạt mức ổn định theo chính sách tương thích của dự án | Phù hợp hơn cho production, vẫn cần đọc release notes |
| Deprecated | Không còn được khuyến nghị; có thể bị loại bỏ ở release tương lai | Lập kế hoạch chuyển sang component thay thế |

Không nên diễn giải các mức này thành cam kết tuyệt đối về chất lượng hoặc không có lỗi. Stable không loại bỏ nhu cầu kiểm thử; Alpha không có nghĩa component chắc chắn không dùng được. Stability mô tả kỳ vọng về maturity và khả năng thay đổi, không thay thế đánh giá chức năng, hiệu năng, bảo mật và độ phù hợp với workload.

## 6. Stability có thể khác nhau theo signal

Một component có thể có trạng thái khác nhau cho từng signal. Ví dụ minh họa:

| Component giả định | Traces | Metrics | Logs |
|---|---|---|---|
| `exampleprocessor` | Stable | Beta | Alpha |

Trong ví dụ này, không thể gọi toàn bộ `exampleprocessor` là stable rồi đưa vào cả ba pipeline production mà không xem xét. Nếu dùng cho traces, phần implementation có thể đáp ứng mức ổn định mong muốn; nếu dùng cho metrics hoặc logs, cần chấp nhận rủi ro cao hơn hoặc chọn cách khác.

Một số component có thể không hỗ trợ signal nào đó; khi đó ô tương ứng không có maturity level vì không có implementation cho signal đó. “Không hỗ trợ” khác với “đang alpha”: trạng thái đầu tiên là không có khả năng sử dụng, trạng thái thứ hai là có khả năng nhưng còn ở giai đoạn sớm.

## 7. Contrib không phải một stability level

`opentelemetry-collector-contrib` tập hợp nhiều component tích hợp với hệ thống và sản phẩm bên ngoài. Tính đa dạng này khiến mức hỗ trợ, số maintainer, tần suất release và maturity không đồng đều.

Các nguyên tắc cần nhớ:

- Component thuộc Contrib vẫn có thể đạt Stable cho một hoặc nhiều signal.
- Component trong Core không mặc nhiên phù hợp với mọi workload hoặc mọi signal.
- Một component Contrib có thể Alpha ở signal này nhưng Stable ở signal khác.
- Một distribution có thể loại component khỏi binary dù component tồn tại trong repository.
- Một vendor distribution có thể đóng gói phiên bản hoặc patch khác với upstream.

Do đó, đừng chọn component chỉ dựa trên nhãn Core/Contrib. Hãy xem component documentation, stability theo signal, release notes và binary inventory của đúng môi trường.

## 8. Cấu hình nhiều signal với component đúng vai trò

Ví dụ dưới đây dùng OTLP receiver cho cả ba signal, filelog receiver cho logs và hostmetrics receiver cho metrics. `batch` và `otlp` exporter được dùng ở các pipeline tương ứng:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

  filelog/application:
    include:
      - /var/log/application/*.log

  hostmetrics:
    collection_interval: 30s
    scrapers:
      cpu:
      memory:

processors:
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]

    metrics:
      receivers: [otlp, hostmetrics]
      processors: [batch]
      exporters: [otlp]

    logs:
      receivers: [otlp, filelog/application]
      processors: [batch]
      exporters: [otlp]
```

Ví dụ minh họa signal routing; các trường cấu hình cần được kiểm tra theo Collector version và component distribution. `tls.insecure: true` chỉ dành cho môi trường thử nghiệm/mạng được kiểm soát; production cần cấu hình TLS và xác thực phù hợp. Binary phải có `filelog` và `hostmetrics` nếu dùng hai receiver đó.

Điểm cần quan sát:

- `otlp` receiver nhận traces, metrics và logs.
- `filelog/application` chỉ được nối vào logs pipeline.
- `hostmetrics` chỉ được nối vào metrics pipeline.
- `batch` được dùng cho các signal mà component hỗ trợ.
- `otlp` exporter cần hỗ trợ và được cấu hình cho từng signal pipeline.

Nếu component type có trong binary nhưng không hỗ trợ signal được tham chiếu, cấu hình sẽ không hợp lệ hoặc pipeline không thể khởi tạo theo yêu cầu. Hãy kiểm tra error message bằng đúng binary và release.

## 9. Connector có thể chuyển đổi giữa các signal

Connector đặc biệt vì nó có thể nhận dữ liệu ở pipeline nguồn và cung cấp dữ liệu cho pipeline đích. Ví dụ `spanmetrics` nhận spans từ traces pipeline rồi tạo metrics cho metrics pipeline.

```mermaid
flowchart LR
    A[OTLP receiver] --> B[Traces pipeline]
    B --> C[spanmetrics connector]
    C --> D[Metrics pipeline]
    D --> E[OTLP exporter]
```

Khi dùng connector, cần kiểm tra:

1. Signal đầu vào mà connector nhận.
2. Signal đầu ra mà connector cung cấp.
3. Cách tham chiếu connector ở phía exporter của pipeline nguồn.
4. Cách tham chiếu connector ở phía receiver của pipeline đích.
5. Stability level của cả phần input và output nếu tài liệu công bố riêng.

Không phải connector nào cũng chuyển signal. Một số connector có thể nối hoặc tổng hợp dữ liệu theo chức năng cụ thể. Đọc tài liệu component thay vì suy luận từ tên hoặc loại connector.

## 10. Mức ổn định ảnh hưởng quyết định production như thế nào?

Chọn component cho production nên cân bằng nhu cầu chức năng với khả năng chấp nhận thay đổi:

| Tình huống | Cách chọn |
|---|---|
| Pipeline cốt lõi, ảnh hưởng trực tiếp đến dữ liệu quan sát | Ưu tiên component stable cho đúng signal |
| Tích hợp nguồn dữ liệu đặc thù chỉ có ở Contrib | Đánh giá component theo signal, maturity, maintainer và release cadence |
| Component Alpha là cách duy nhất lấy dữ liệu cần thiết | Thử nghiệm có giới hạn, pin version và chuẩn bị phương án thay thế |
| Component Beta phục vụ workload quan trọng | Chạy integration/load tests và có rollback plan |
| Component Deprecated | Lập kế hoạch migration; tránh tạo phụ thuộc mới |
| Component không hỗ trợ signal cần thiết | Chọn component khác hoặc thay đổi kiến trúc pipeline |

Với component Alpha/Beta, cần xác định rõ ai theo dõi release notes, ai chịu trách nhiệm cập nhật cấu hình và thời gian xử lý breaking changes. Không nên nâng Collector version trong production chỉ vì một component mới có tính năng mong muốn mà chưa thử compatibility.

## 11. Kiểm tra signal support và maturity theo phiên bản

Trước khi viết YAML, xác định chính xác Collector distribution và version được triển khai. Sau đó kiểm tra tài liệu component của release tương ứng:

1. Tìm component theo tên type, không chỉ theo tên instance `type/name`.
2. Xác nhận component nằm trong receiver/processor/exporter/connector/extension section nào.
3. Xác nhận signal được hỗ trợ.
4. Ghi lại stability level cho từng signal mà pipeline cần.
5. Kiểm tra các trường cấu hình, defaults và breaking changes của version.
6. Xác nhận component thực sự có trong binary.

Lệnh kiểm tra binary thường dùng:

```bash
otelcol --version
otelcol components
```

Nếu dùng Contrib hoặc vendor executable, thay bằng tên binary thực tế, ví dụ `otelcol-contrib`. Danh sách component cho biết component đã được build vào binary; nó không luôn thay thế tài liệu stability theo signal. Nếu output của binary không hiển thị đầy đủ maturity, đối chiếu release documentation hoặc metadata module tương ứng.

## 12. Validate cấu hình không thay thế đánh giá stability

Lệnh validate có thể xác nhận cấu trúc YAML, component type và một số lỗi cấu hình:

```bash
otelcol validate --config=/etc/otelcol/config.yaml
```

Subcommand có thể khác theo version/distribution; kiểm tra `--help` của executable đang dùng. Một cấu hình validate thành công chỉ cho thấy binary có thể đọc và khởi tạo cấu hình theo khả năng kiểm tra của lệnh. Nó không chứng minh:

- Component đã đạt Stable.
- Mọi signal được xử lý đúng về mặt nghiệp vụ.
- Component đáp ứng tải production.
- Không có data loss hoặc memory pressure.
- Backend nhận đúng schema và semantics.

Vì vậy, validate cần đi kèm integration tests, load tests phù hợp và quan sát runtime metrics/logs của Collector.

## 13. Quy trình nâng cấp Collector và component Contrib

Khi nâng Collector version, không chỉ kiểm tra executable có khởi động. Cần đánh giá thay đổi của từng component được sử dụng:

1. Ghi lại version Collector, distribution và component list hiện tại.
2. Đối chiếu release notes của Collector và các component liên quan.
3. Kiểm tra signal support có thay đổi không.
4. Kiểm tra stability level có tăng, giảm hoặc chuyển Deprecated không.
5. Kiểm tra cấu hình, default, semantic conventions và field bị đổi tên.
6. Build hoặc lấy đúng distribution candidate; xác nhận binary inventory.
7. Validate config bằng binary candidate.
8. Chạy test cho từng signal, connector và nhánh pipeline.
9. Chạy thử với tải đại diện, theo dõi memory, queue, export errors và dropped data.
10. Rollout theo từng môi trường và giữ khả năng rollback.

Không nâng riêng một module Contrib lên version tùy ý nếu nó không tương thích release line của Collector đang dùng. Với custom distribution, pin module versions theo manifest và build lại toàn bộ binary theo quy trình có thể tái lập.

## 14. Ghi nhận ma trận component cho hệ thống

Một bảng kiểm kê giúp nhóm vận hành biết vì sao mỗi component được đưa vào binary và pipeline nào phụ thuộc vào nó.

| Component ID | Loại | Signal cần dùng | Stability theo signal | Pipeline | Chủ sở hữu |
|---|---|---|---|---|---|
| `otlp` | Receiver | Traces, metrics, logs | Ghi theo release đã xác minh | Tất cả pipeline OTLP | Platform |
| `filelog/application` | Receiver | Logs | Ghi theo release đã xác minh | `logs/application` | Runtime |
| `hostmetrics` | Receiver | Metrics | Ghi theo release đã xác minh | `metrics/platform` | Platform |
| `batch` | Processor | Signal pipeline tương ứng | Ghi theo release đã xác minh | Traces/metrics/logs | Platform |
| `otlp` | Exporter | Signal đích | Ghi theo release đã xác minh | Tất cả pipeline xuất | Observability |

Các ô stability trong bảng vận hành nên được điền từ release đang chạy, không copy cố định từ tài liệu cũ. Có thể bổ sung version, ngày xác minh, link release notes và quyết định chấp nhận rủi ro.

## 15. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Component có trong binary nhưng pipeline báo không hỗ trợ signal | Component không có implementation cho signal đó | Kiểm tra signal support của đúng version |
| Cấu hình chạy với traces nhưng lỗi khi thêm metrics | Maturity hoặc signal support khác nhau | Xem trạng thái riêng cho metrics và schema cấu hình |
| Cho rằng mọi Contrib đều Alpha | Nhầm repository với stability level | Kiểm tra maturity theo component và signal |
| Cho rằng component Stable ở một signal thì tất cả signal đều Stable | Stability có thể khác giữa các signal | Ghi ma trận riêng cho từng signal |
| `otelcol components` có component nhưng config vẫn lỗi | Component ID, signal hoặc fields cấu hình sai | Kiểm tra type/name, pipeline và version docs |
| Connector không đưa dữ liệu sang pipeline đích | Chưa nối đúng vai trò input/output hoặc signal | Kiểm tra cả hai pipeline và connector semantics |
| Nâng version làm config cũ không còn hợp lệ | Breaking changes hoặc deprecation | Đọc release notes, validate và test trước rollout |
| Pipeline validate thành công nhưng production drop dữ liệu | Validation không kiểm tra tải/runtime behavior | Load test và theo dõi dropped items/export errors |

## Checklist lựa chọn component

- [ ] Xác định signal cần nhận, xử lý và xuất.
- [ ] Xác nhận component type có trong binary triển khai.
- [ ] Kiểm tra signal support của component theo đúng version.
- [ ] Kiểm tra stability level riêng cho từng signal cần dùng.
- [ ] Không coi Core/Contrib là stability level.
- [ ] Kiểm tra receiver, processor, exporter và connector theo đúng vai trò.
- [ ] Với connector, xác nhận signal input và output.
- [ ] Ưu tiên Stable cho pipeline production quan trọng; ghi nhận rủi ro nếu dùng Alpha/Beta.
- [ ] Có kế hoạch migration cho component Deprecated hoặc không còn duy trì.
- [ ] Validate bằng binary mục tiêu và test từng pipeline signal.
- [ ] Ghi lại version, maturity, component owner và release notes trong ma trận vận hành.

Signal support cho biết component có thể xử lý loại telemetry nào; stability level cho biết mức trưởng thành của implementation đó trong một phiên bản cụ thể. Với Contrib, hai thông tin này có thể khác nhau giữa traces, metrics và logs của cùng component. Hãy kiểm tra ma trận theo release, xác nhận component có trong binary, nối đúng signal pipeline và thử nghiệm trước khi triển khai. Cách đánh giá theo từng signal giúp tránh dùng nhầm component, giảm rủi ro breaking changes và giữ pipeline Collector ổn định khi nâng cấp.
