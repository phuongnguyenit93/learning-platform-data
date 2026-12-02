# Phân biệt OTel API, SDK, Collector và Datadog SDK

OpenTelemetry không phải một tiến trình duy nhất cần cài vào hệ thống. Nó gồm các đặc tả, API, SDK, instrumentation, protocol và công cụ thu/xử lý dữ liệu. Vì vậy, câu “ứng dụng đã dùng OTel” chưa cho biết code gọi API nào, implementation nào đang tạo telemetry, dữ liệu đi qua đâu và Datadog nhận được những tính năng gì.

Bài học này phân biệt OTel API, OTel SDK, OTel Collector và Datadog SDK theo trách nhiệm cùng vị trí chạy. Mục tiêu là chọn và kiểm tra một đường observability có thể giải thích được, không gắn nhầm cấu hình của thành phần này vào thành phần khác.

## 1. Bảng phân biệt bốn thành phần

| Thành phần | Thường ở đâu? | Trách nhiệm chính | Không tự đảm nhiệm điều gì? |
| --- | --- | --- | --- |
| OTel API | Trong ứng dụng/thư viện | Interface để ghi telemetry và tương tác context | Không tự cấu hình backend hoặc bảo đảm dữ liệu được gửi |
| OTel SDK | Trong process ứng dụng theo mô hình SDK/agent tương ứng | Implementation, xử lý, sampling/aggregation và export theo signal | Không tự là một Collector hoặc kho tìm kiếm |
| OTel Collector | Tiến trình riêng theo topology triển khai | Nhận, xử lý và chuyển telemetry giữa các nguồn/đích | Không tự có locals hay business context chưa được tạo/thu |
| Datadog SDK | Trong process ứng dụng, có thể được nạp qua language agent | Instrumentation và implementation/capabilities theo Datadog cùng hỗ trợ OTel cụ thể | Không phải Datadog Agent hoặc OTel Collector |

OTel định nghĩa API, yêu cầu SDK, dữ liệu/protocol và các thành phần thu nhận. API và implementation cần được phân biệt dù chúng cùng thuộc hệ sinh thái OpenTelemetry. [Tài liệu OpenTelemetry Components](https://opentelemetry.io/docs/concepts/components/).

Để tránh nhập nhằng, trong bài “upstream OTel SDK” chỉ implementation SDK của dự án OpenTelemetry; “Datadog SDK” chỉ SDK do Datadog cung cấp. Cả hai có thể tham gia một kiến trúc dùng OTel APIs, nhưng không nên tự cài chồng chúng mà chưa xác định ai sở hữu provider và instrumentation.

## 2. OTel API: hợp đồng mà code sử dụng

API cung cấp các interface cho những việc như:

- Lấy tracer và tạo span.
- Tạo metric instruments để ghi measurement.
- Ghi log telemetry hoặc tích hợp logging theo API phù hợp.
- Truy cập và truyền context phục vụ correlation.

Ví dụ Java minh họa cho một ranh giới nghiệp vụ, giả định `tracer` đã được implementation đúng cấp và `calculateQuote()` là logic có sẵn:

```java
Span span = tracer.spanBuilder("orders.quote").startSpan();
try (Scope ignored = span.makeCurrent()) {
    calculateQuote();
} finally {
    span.end();
}
```

Đoạn code thể hiện ý định quan sát: có một thao tác tính giá, nó có khoảng thời gian và context. Nó không nói ai xử lý span hay gửi tới Datadog qua endpoint nào.

API có thể có no-op implementation khi không có runtime implementation được cài đúng. Do đó, ứng dụng biên dịch và chạy được với API không chứng minh telemetry đã được tạo hoặc export. [Tài liệu OpenTelemetry Java API](https://opentelemetry.io/docs/languages/java/api/).

Với thư viện dùng chung, phụ thuộc API giúp không ép mọi ứng dụng dùng cùng backend. Nhưng ứng dụng chủ vẫn phải chọn và cấu hình implementation phù hợp.

## 3. SDK: biến lời gọi API thành dữ liệu có vòng đời

SDK/implementation xử lý các phần còn lại theo signal và cấu hình:

| Công việc | Ví dụ |
| --- | --- |
| Cấp provider và đối tượng API | TracerProvider, MeterProvider hoặc LoggerProvider tương ứng |
| Quản lý resource | Nhận diện service/version/environment của nguồn phát |
| Sampling traces | Quyết định dữ liệu được ghi/xuất theo cơ chế hỗ trợ |
| Xử lý spans | Processor, batching và lifecycle |
| Tổng hợp measurements | Aggregation, collection interval và temporality phù hợp metric |
| Export | Chuyển dữ liệu tới receiver/backend bằng exporter được cấu hình |
| Flush/shutdown | Xử lý dữ liệu đang chờ khi process kết thúc theo cơ chế SDK |

Không phải mọi ngôn ngữ đóng gói hoặc cấu hình các phần giống nhau. Một language agent có thể cài SDK/instrumentation lúc startup mà application code không tự tạo provider. Một ứng dụng khác khởi tạo SDK bằng code hoặc autoconfiguration.

Các câu hỏi cần trả lời khi kiểm tra runtime:

```text
Implementation nào đang đăng ký provider?
Ai khởi tạo nó và vào thời điểm nào?
Exporter nào đang dùng cho từng signal?
Queue/batch/sampling có cấu hình gì?
Lỗi export được quan sát ở đâu?
```

Một biến `OTEL_EXPORTER_OTLP_ENDPOINT` không tự làm mọi ứng dụng gửi OTLP. Nó chỉ có tác dụng nếu implementation/autoconfiguration đang chạy đọc và hỗ trợ biến đó.

## 4. Instrumentation là nơi dữ liệu được tạo hoặc được thu

Instrumentation và SDK có quan hệ nhưng không cùng khái niệm:

| Loại instrumentation | Ví dụ |
| --- | --- |
| Tự động/zero-code | Language agent instrument HTTP server, JDBC hoặc client được hỗ trợ |
| Thư viện | Integration gọi API khi hoạt động của thư viện xảy ra |
| Thủ công | Code ứng dụng tạo span nghiệp vụ hoặc metric |
| Thu từ bên ngoài process | Receiver đọc host metrics, file logs hoặc scrape endpoint được cung cấp |

SDK là implementation xử lý tín hiệu từ instrumentation. Collector có thể nhận dữ liệu từ các nguồn ngoài process, nhưng chỉ cài Collector không tự tạo một span bên trong method tính giá của ứng dụng.

Tương tự, bật một exporter không làm code chưa instrument xuất hiện thành traces. Muốn thấy một thao tác, phải có nguồn tạo hoặc thu tín hiệu tương ứng.

Ví dụ một service đã có logs ra stdout nhưng chưa có spans. Collector/file receiver có thể thu logs theo cấu hình, nhưng không vì thế mà có cây HTTP → service → SQL đầy đủ. Cần instrumentation và context thích hợp cho tracing.

## 5. OTLP là protocol, không phải API hoặc Collector

OpenTelemetry Protocol, thường viết OTLP, mô tả cách truyền dữ liệu telemetry giữa các thành phần. Một SDK có thể export OTLP; Collector hoặc một receiver khác có thể nhận OTLP.

```text
API call trong code
    ↓ implementation
Telemetry được SDK xử lý
    ↓ exporter/protocol
OTLP request
    ↓ receiver
Collector, Datadog Agent hoặc đích được hỗ trợ
```

Những câu không tương đương:

| Phát biểu | Thực sự nói điều gì? |
| --- | --- |
| “Code dùng OTel API” | Bề mặt instrumentation |
| “SDK export OTLP” | Implementation đang dùng protocol export đó |
| “Có Collector” | Có một process nhận/xử lý/chuyển dữ liệu |
| “Datadog nhận OTel data” | Có một đường ingest hỗ trợ cho dữ liệu ấy |

OTLP gRPC và OTLP HTTP là các cách truyền khác nhau. Endpoint, protocol, TLS và đường dẫn theo signal phải khớp giữa exporter và receiver. Không đổi mỗi port rồi mặc định hai protocol tương thích.

Các cổng 4317 cho gRPC và 4318 cho HTTP thường gặp trong cấu hình OTLP. Chúng không đồng nghĩa cổng trace intake 8126 của mô hình Datadog tracer đã trở thành OTLP receiver.

## 6. Collector: một tầng xử lý telemetry bên ngoài ứng dụng

Collector có thể được triển khai cạnh workload, trên host/node hoặc dưới dạng gateway. Nó giúp tập trung những việc như batching, resource enrichment, filtering, routing và xử lý theo các component được build/configure.

Các thành phần chính:

| Component | Vai trò |
| --- | --- |
| Receiver | Nhận hoặc thu telemetry từ nguồn hỗ trợ |
| Processor | Xử lý dữ liệu trong pipeline, chẳng hạn batch hoặc transform |
| Exporter | Gửi telemetry tới đích tiếp theo |
| Connector | Nối pipeline hoặc chuyển/đưa dữ liệu giữa các pipeline theo chức năng |
| Extension | Khả năng vận hành bổ sung, không mặc định là đường export telemetry |

Các component phải có trong distribution và được nối vào `service.pipelines` hoặc phần service phù hợp mới tham gia hoạt động. Chỉ khai một receiver/exporter ở đầu YAML chưa làm pipeline dùng nó. [Tài liệu Collector Configuration](https://opentelemetry.io/docs/collector/configuration/).

Collector có thể nhận nhiều nguồn và gửi nhiều đích khi cấu hình hỗ trợ, nhưng mỗi đích vẫn cần credentials, mapping và vận hành riêng. Một lỗi queue, giới hạn memory hoặc export failure ở Collector có thể làm dữ liệu trễ/mất dù SDK ứng dụng đang phát bình thường.

Collector không phải backend observability có retention, Trace Explorer, dashboard và monitor chỉ vì nó nhận được spans. Phần lưu/tìm/phân tích vẫn cần một backend hoặc hệ thống tiếp theo.

## 7. Ví dụ cấu hình để nhìn ranh giới Collector

Ví dụ lab sau chỉ nhận OTLP HTTP traces trên loopback rồi ghi thông tin debug cơ bản của Collector. Nó không gửi dữ liệu tới Datadog:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Cấu hình giả định binary/distribution đang dùng có các component tương ứng. Loopback chỉ nhận được từ topology phù hợp trên cùng network namespace; khi có container/gateway, cần thiết kế endpoint và quyền truy cập theo deployment thật.

Điều ví dụ giúp phân biệt:

```text
Ứng dụng phải phát OTLP HTTP traces tới receiver
Collector xử lý batch và chuyển tới debug exporter
Không có Datadog exporter/OTLP intake hợp lệ ở cuối
→ Không thể suy rằng dữ liệu đã xuất hiện trong Datadog
```

Để gửi backend, thay đích theo hướng dẫn hiện hành cho pipeline được chọn. Không biến debug output chi tiết thành cách thu dài hạn trên dữ liệu thật ngoài ý định.

## 8. Datadog SDK: implementation và instrumentation trong ứng dụng

Datadog SDK có cách cài theo ngôn ngữ: Java agent, launcher/import, thư viện hoặc cơ chế injection tương ứng. Nó có thể tạo auto instrumentation, nhận custom API calls và cung cấp những khả năng Datadog theo runtime/version.

Datadog SDK và Datadog Agent khác nhau:

| Thành phần | Nơi chạy trong mô hình thông thường |
| --- | --- |
| Datadog Java SDK qua `dd-java-agent.jar` | Bên trong JVM ứng dụng |
| Datadog Agent | Process riêng trên host/node hoặc môi trường triển khai |
| OTel Collector | Process riêng xử lý pipeline OTel |

“Java agent” là cơ chế nạp instrumentation vào JVM, không phải cách gọi khác của Collector agent deployment hoặc Datadog Agent.

Datadog có hỗ trợ OpenTelemetry APIs theo ngôn ngữ và signal. Với đường API support phù hợp, code có thể gọi interface OTel còn implementation là Datadog; không cần tự thêm upstream SDK/exporter thứ hai vào cùng mô hình. [Tài liệu OpenTelemetry API Support của Datadog](https://docs.datadoghq.com/opentelemetry/instrument/ddot_sdks/api_support/).

Khả năng API support, auto instrumentation và backend feature support là ba ma trận cần kiểm tra riêng. “Dùng OTel API” không tự chứng minh mọi thư viện instrumentation của upstream OTel đều chạy được nguyên vẹn trên mọi Datadog SDK.

## 9. Phân biệt API support với chế độ OTel/OTLP của Datadog

Một Datadog SDK có thể hỗ trợ lời gọi OTel API nhưng vẫn dùng semantics/transport Datadog theo cấu hình. Ngược lại, các DDOT SDKs được Datadog mô tả có thể phát traces, metrics và logs theo OpenTelemetry Semantic Conventions qua OTLP ở những tổ hợp được hỗ trợ.

Đây là những lựa chọn liên quan nhưng khác cấp:

```text
Code gọi API nào?
Implementation nào chạy?
Semantics/resource/attributes theo quy ước nào?
Từng signal export bằng protocol nào và tới đâu?
```

DDOT là cách gọi của Datadog cho các SDK/Collector distribution OTel tương ứng; trạng thái phát hành và support cần kiểm tra ở tài liệu phiên bản hiện tại. Một số khả năng Datadog vẫn cần Agent đi kèm dù signals chính đi OTLP qua Collector. [Tài liệu Using DDOT SDKs](https://docs.datadoghq.com/opentelemetry/instrument/ddot_sdks/).

Không chỉ đổi một endpoint rồi coi toàn bộ stack đã chuyển. Metrics, logs, propagation, resource attributes, processors và tính năng đặc thù cần được xác minh theo signal.

## 10. Ba đường dữ liệu thường gặp vào Datadog

### Đường A: Datadog SDK qua Datadog Agent

```text
Auto/custom instrumentation
        ↓
Datadog SDK trong process
        ↓ protocol theo cấu hình SDK
Datadog Agent
        ↓
Datadog
```

Trong đường này, có thể dùng OTel API custom instrumentation nếu SDK hỗ trợ và đã cấu hình phù hợp. Không cần một Collector riêng chỉ để code có import từ OTel API.

### Đường B: SDK phát OTLP qua Collector

```text
Instrumentation → SDK hỗ trợ OTLP
                       ↓
                 OTel Collector
                 receive/process/export
                       ↓
                    Datadog
```

SDK có thể là upstream OTel SDK hoặc DDOT SDK theo kiến trúc đã chọn. Collector cần pipeline gửi tới Datadog bằng phương án được hỗ trợ, chẳng hạn OTLP intake hoặc Datadog components theo tài liệu hiện hành. Không mặc định mọi Collector distribution đều chứa mọi Datadog component. [Hướng dẫn cấu hình Collector cho Datadog](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/).

### Đường C: Upstream OTel SDK tới OTLP endpoint của Agent

```text
OTel instrumentation + upstream SDK
                 ↓ OTLP
Datadog Agent có OTLP endpoint được bật
                 ↓
              Datadog
```

Agent có khả năng OTLP ingest không đồng nghĩa đã có một Collector process riêng. Tài liệu của đường này có yêu cầu deployment/support theo host cùng giới hạn tính năng; cần đối chiếu trước khi dùng Agent làm receiver cho topology khác. [Tài liệu Datadog Agent OTLP Endpoint](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/).

Đây không phải danh sách mọi kiến trúc có thể có. Nó cho thấy “không có Collector riêng” và “có dùng OTel” hoàn toàn có thể cùng đúng.

## 11. Một request đi qua các lớp như thế nào?

Ví dụ `orders-api` nhận HTTP request rồi gọi `payments-api`:

```text
HTTP request vào orders
    ↓ instrumentation server
Span entry được tạo bằng API/implementation tương ứng
    ↓ context được truyền trong process
Span nghiệp vụ và span client
    ↓ propagation trên request ra ngoài
payments nhận context và tạo span liên quan
    ↓ xử lý/export từ từng process
Collector hoặc Agent theo topology
    ↓ ingest backend
Trace được tìm và mở trong Datadog
```

Những lỗi cần đặt đúng tầng:

| Hiện tượng | Tầng cần kiểm tra trước |
| --- | --- |
| Không có span nghiệp vụ | Instrumentation/API/implementation và nhánh code |
| Mỗi service thành một trace riêng | Context propagation và integration ở biên |
| SDK có span nhưng Collector không nhận | Exporter, protocol, endpoint và mạng |
| Collector nhận nhưng Datadog không có | Export pipeline, credentials/site và backend ingest |
| Có trace mới nhưng thiếu lịch sử tìm kiếm | Sampling/retention/indexing và query scope |

Collector không tự suy lại quan hệ parent/child chính xác nếu ứng dụng không truyền context đúng. Nó cũng không thể lấy lại span đã bị SDK bỏ trước khi export chỉ bằng cách tăng retention ở cuối.

## 12. Resource attributes và semantic conventions

OTel Resource mô tả nguồn phát telemetry, chẳng hạn service và version. Span attributes mô tả thao tác cụ thể. Không gắn mọi thông tin ứng dụng vào cùng một nơi mà không phân biệt ý nghĩa.

Ví dụ resource concept:

```text
service.name = orders-api
service.version = 2.7.1
deployment.environment.name = prod
```

Ví dụ span nghiệp vụ:

```text
span name = orders.quote
orders.channel = web
orders.item_count = 3
```

Các key nghiệp vụ ở ví dụ là do ứng dụng định nghĩa. Với HTTP/database/messaging, kiểm tra semantic conventions và integration hiện có trước khi tạo một bộ key khác cùng ý nghĩa.

Datadog cần mapping phù hợp để nhận diện `service`, `env`, `version`, operation/resource và các khả năng phân tích. Không mặc định một tag có tên tương tự được map đúng trong mọi phiên bản đường ingest.

Khi chuyển pipeline, kiểm tra trên telemetry đã nhận: service có bị đổi, environment có thiếu, metric unit/temporality có giữ đúng và query dashboard có còn khớp không. Cùng protocol không bảo đảm mọi quy ước hiển thị giống nhau.

## 13. Sampling và tạo metrics cần được đặt đúng chỗ

Có thể có nhiều quyết định chọn dữ liệu:

| Vị trí | Ví dụ quyết định |
| --- | --- |
| SDK trong process | Head sampling hoặc giới hạn theo implementation |
| Collector | Filtering, probabilistic/tail sampling khi component/topology hỗ trợ |
| Backend | Retention/indexing theo sản phẩm |

Dữ liệu bị loại trước một tầng không tự xuất hiện ở tầng sau. Nếu chỉ 10% traces tới Collector, một bước tạo metrics từ spans ở Collector không mặc định có mẫu số của 100% traffic.

Các khả năng APM cần RED metrics có thể yêu cầu bước tạo thống kê phù hợp, tách khỏi đường xuất spans đã chọn mẫu. Tài liệu Collector cho Datadog hướng dẫn các component và thứ tự pipeline theo phương án; không suy rằng cứ có traces là mọi APM graph đã có dữ liệu đầy đủ.

Cũng cần tránh hai nguồn tạo cùng metric ngoài ý định. Ví dụ SDK, connector và một công cụ khác đều phát request count với ý nghĩa gần nhau nhưng tag khác có thể làm dashboard khó diễn giải hoặc cộng trùng.

Ghi rõ nguồn của từng chỉ số:

```text
Request count lấy từ đâu?
Nó dựa trên traffic hay spans đã sample?
Error rate dùng mẫu số nào?
Latency distribution có cùng phạm vi không?
```

## 14. Tránh chạy hai implementation chồng nhau ngoài ý định

Một lỗi phổ biến là ứng dụng đã có Datadog Java agent, sau đó thêm upstream OTel agent hoặc tự đăng ký OTel SDK/provider/exporter chỉ để làm API hoạt động.

Các hệ quả có thể có:

- Auto instrumentation trùng tạo hai span cho một thao tác.
- Hai pipeline gửi cùng một loại dữ liệu tới backend.
- Context giữa các provider không nối như kỳ vọng.
- Sampling/resource config khác nhau.
- Overhead và volume tăng mà không có thêm bằng chứng hữu ích.

Chọn người sở hữu cho mỗi signal và integration:

| Phần | Câu hỏi sở hữu |
| --- | --- |
| Provider | SDK nào đăng ký implementation? |
| HTTP/JDBC instrumentation | Agent/thư viện nào tạo spans? |
| Custom API | API calls nối vào implementation nào? |
| Export | Ai gửi và gửi tới đâu? |
| Resource | Nguồn cấu hình nào là chính? |

Một kiến trúc có nhiều SDK hoặc đường thu có thể được thiết kế có chủ đích, nhưng cần chứng minh khả năng tương tác và phân tách phạm vi. Không biến việc cài thêm thư viện thành cách thử ngẫu nhiên cho telemetry bị thiếu.

## 15. Feature support không chỉ là nhận được OTLP

OTLP giải quyết truyền dữ liệu theo protocol; nó không tự tạo tính năng runtime như profiling, live debugging hoặc context đặc thù của một integration.

Khi chọn upstream SDK, Datadog SDK/DDOT, Collector hoặc Agent, đối chiếu:

| Nhóm yêu cầu | Điều cần kiểm tra |
| --- | --- |
| Dữ liệu cơ bản | Traces, metrics, logs của đúng signal/protocol |
| Runtime instrumentation | Framework/library và ngôn ngữ |
| Tính năng Datadog | Profiling, Live Debugger, DBM correlation hoặc khả năng khác cần dùng |
| Host/container | Receiver/Agent thu infrastructure và tagging |
| Vận hành | Remote config, diagnostics và thành phần hỗ trợ |
| Mapping | Resource, metric types, semantics và query hiện có |

Datadog công bố ma trận compatibility theo SDK và đường ingest; một số tính năng cần Agent đi kèm hoặc không có ở đường upstream cụ thể. Dùng ma trận này khi thiết kế, không suy feature parity từ một trace đã xuất hiện. [Tài liệu Datadog and OpenTelemetry Compatibility](https://docs.datadoghq.com/opentelemetry/compatibility/).

Tính di động của API giúp giảm thay đổi ở code instrumentation. Nó không bảo đảm đổi backend mà mọi dashboard, monitor, retention, metric name và tính năng vận hành đều giữ nguyên.

## 16. Cách chọn kiến trúc cho một service

Bắt đầu bằng yêu cầu của service cùng hệ thống observability hiện có:

| Bối cảnh | Hướng cân nhắc |
| --- | --- |
| Đã dùng Datadog SDK, cần custom spans bằng API chuẩn | Kiểm tra OTel API support của SDK hiện tại |
| Đã có upstream OTel instrumentation và Collector | Giữ ownership rõ, cấu hình ingest/mapping Datadog theo đường hỗ trợ |
| Cần xử lý/routing telemetry tập trung | Collector cùng pipeline và vận hành phù hợp |
| Muốn dùng Agent hiện có nhận OTLP | Kiểm tra OTLP endpoint, local topology và feature limits |
| Cần khả năng runtime đặc thù Datadog cùng OTel workflow | Đối chiếu Datadog SDK/DDOT và Agent requirements theo phiên bản |
| Thư viện cần dùng được trong nhiều ứng dụng | Phụ thuộc API, để application owner chọn implementation |

Không cần đưa Collector vào chỉ vì code dùng OTel API. Cũng không bỏ Collector chỉ vì SDK có exporter nếu nhóm đang cần transform, routing hoặc chính sách vận hành tập trung.

Mỗi tầng thêm một trách nhiệm và một điểm cần quan sát. Quyết định hợp lý là tầng nào giải quyết yêu cầu thật, ai vận hành nó và bằng chứng nào chứng minh đường dữ liệu hoạt động.

## 17. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Cài API là đã gửi telemetry | Cần implementation, instrumentation và export hoạt động |
| SDK và Collector là một process | SDK thường trong ứng dụng, Collector là tầng riêng |
| Collector tự thấy mọi method/locals | Cần nguồn instrumentation/thu tương ứng |
| OTLP là tên SDK | OTLP là protocol |
| Dùng OTel API buộc phải chạy Collector | Đường dữ liệu phụ thuộc implementation và receiver |
| Datadog SDK không thể dùng OTel API | Có hỗ trợ theo ngôn ngữ/signal/version |
| OTel API support nghĩa tự chuyển sang OTLP | API, semantics và transport là các lựa chọn riêng |
| Java agent là Datadog Agent | Một bên trong JVM, một bên là process thu nhận riêng |
| Khai exporter trong YAML là pipeline đã dùng | Cần component trong binary và được nối vào service pipeline |
| Mọi component Datadog đều có trong mọi Collector | Kiểm tra distribution/build |
| Nhận được trace nghĩa feature parity đầy đủ | Kiểm tra compatibility theo khả năng cần dùng |
| Tăng retention cứu được span đã bị SDK bỏ | Tầng sau không khôi phục dữ liệu chưa nhận |

## 18. Bài thực hành

Chọn một service thử nghiệm và vẽ đường dữ liệu thực tế của nó. Không cần cài đồng thời mọi phương án.

Thực hiện:

1. Chỉ ra instrumentation nào tạo HTTP, dependency và custom telemetry.
2. Xác định API mà code gọi và implementation/provider đang chạy.
3. Ghi exporter/protocol/endpoint cho từng signal.
4. Nếu có Collector, liệt kê receiver, processor, exporter/connector và pipeline thật sự dùng chúng.
5. Nếu có Agent, ghi vai trò nhận telemetry, thu host hoặc hỗ trợ tính năng/runtime config.
6. Tạo một request thử và theo bằng chứng từ ứng dụng tới Datadog.
7. Kiểm tra service/env/version, trace context và số span để phát hiện trùng hoặc đứt.
8. Nêu vị trí sampling và nguồn request/error/latency metrics.
9. Chọn một trường hợp thiếu dữ liệu và xác định tầng cần kiểm tra đầu tiên.
10. Giải thích phần nào có thể thay implementation/backend với ít thay đổi và phần nào vẫn cần migration riêng.

Bài thực hành đạt mục tiêu khi có thể mô tả rõ ai tạo telemetry, ai xử lý trong process, ai vận chuyển/xử lý bên ngoài và Datadog nhận dữ liệu qua đường nào, cùng những giới hạn tính năng của kiến trúc đó.