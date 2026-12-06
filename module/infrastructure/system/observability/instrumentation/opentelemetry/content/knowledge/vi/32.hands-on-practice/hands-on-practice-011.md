# Điều tra mất dữ liệu hoặc dữ liệu trùng giữa các lớp tích hợp

Khi tích hợp OpenTelemetry vào Java/Spring Boot, telemetry đi qua nhiều lớp: instrumentation tạo span/metric/log record, SDK xử lý context và sampling, exporter gửi OTLP, Collector nhận và xử lý pipeline, rồi backend ingest và lưu dữ liệu. Dữ liệu có thể mất ở bất kỳ điểm nào. Dữ liệu cũng có thể xuất hiện nhiều lần nếu cùng một hoạt động được instrument hoặc thu thập qua nhiều đường.

Bài thực hành này dựng một luồng kiểm tra có thể tái lập, sau đó lần theo từng điểm kiểm soát để tìm nơi telemetry bị mất hoặc bị nhân đôi. Mục tiêu là xác định đúng lớp gây ra vấn đề trước khi thay đổi cấu hình.

## 1. Mô hình đường đi telemetry

Một request đi qua các lớp sau:

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Spring Boot + Java Agent"]
    B --> C["OpenTelemetry SDK"]
    C --> D["OTLP exporter"]
    D --> E["Collector receiver"]
    E --> F["Processors"]
    F --> G["Collector exporter"]
    G --> H["Backend ingest"]
    H --> I["Query / dashboard"]
~~~

Mỗi lớp có một câu hỏi kiểm chứng:

| Lớp | Câu hỏi |
|---|---|
| Instrumentation | Có tạo span, metric hoặc log record không? |
| SDK | Record có được ghi nhận, sampled và đưa vào processor/reader không? |
| Exporter | Có serialize và gửi dữ liệu thành công không? |
| Network/OTLP | Request có đến đúng receiver và đúng protocol không? |
| Collector receiver | Collector có accepted dữ liệu không? |
| Collector processors | Có processor nào filter, sample, transform hoặc drop record không? |
| Collector exporter | Có gửi thành công đến backend không? |
| Backend | Dữ liệu có được ingest, index và giữ lại không? |
| Query/dashboard | Truy vấn có lọc nhầm service, tenant, thời gian hoặc Resource không? |

Không thể kết luận “mất telemetry” chỉ từ việc không thấy dữ liệu trên dashboard. Có thể dữ liệu chưa được tạo, chưa được export, bị drop ở pipeline, bị backend từ chối hoặc chỉ bị truy vấn sai.

## 2. Phân biệt triệu chứng mất dữ liệu và dữ liệu trùng

**Mất dữ liệu** thường biểu hiện bằng số record ở một điểm thấp hơn điểm trước đó hoặc thấp hơn số dự kiến. Ví dụ ứng dụng tạo span nhưng Collector không nhận; Collector nhận nhưng backend không có.

**Dữ liệu trùng** thường biểu hiện bằng cùng một operation hoặc event xuất hiện nhiều lần. Tuy nhiên, hai span cùng Trace ID chưa chắc là duplicate: chúng có thể là hai operation hợp lệ trong cùng trace.

Cần so sánh đúng identity của từng signal:

| Signal | Trường cần đối chiếu |
|---|---|
| Traces | trace_id, span_id, parent_span_id, name, kind, start/end time, Resource |
| Metrics | metric name, Resource, scope, attributes, temporality, start time, timestamp |
| Logs | timestamp, body, severity, trace_id, span_id, Resource, source |
| Collector | receiver accepted/refused, processor dropped, exporter sent/failed |
| Backend | tenant, service, source, ingestion time, query filters |

Hai span có cùng trace_id nhưng span_id khác nhau thường là hai span riêng. Hai record có cùng trace_id, span_id và nội dung giống hệt nhau ở backend có thể là duplicate ingestion hoặc replay; cần so sánh dữ liệu tại Collector để xác định nguồn.

## 3. Dựng lab có một nguồn telemetry chuẩn

Lab sử dụng:

- Một ứng dụng Spring Boot chạy cùng OpenTelemetry Java Agent.
- Một Collector nhận OTLP gRPC.
- Debug exporter để hiển thị dữ liệu Collector nhận.
- Một endpoint tạo đúng một span nghiệp vụ và tăng một counter mỗi lần gọi.
- Một marker cố định để tìm request thử nghiệm.

Dùng một request tại một thời điểm để giảm nhiễu. Trong lab, tắt sampling ngẫu nhiên bằng sampler always_on để việc thiếu trace không bị nhầm với sampling.

Ví dụ cấu hình ứng dụng:

~~~bash
JAVA_TOOL_OPTIONS=-javaagent:/otel/opentelemetry-javaagent.jar
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.0.0,deployment.environment.name=lab,lab.run=missing-duplicate
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_METRIC_EXPORT_INTERVAL=5000
OTEL_TRACES_SAMPLER=always_on
~~~

Các giá trị trên dành cho mạng lab cục bộ. Không dùng endpoint plaintext hoặc receiver không xác thực khi mở kết nối ra mạng production.

## 4. Cấu hình Collector làm điểm quan sát

Tạo cấu hình Collector tối giản để nhận cả ba signal và in dữ liệu ra log:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

Trong cấu hình này, debug exporter là điểm quan sát ở cuối pipeline. Nó cho biết record nào đã qua receiver và processor để đến exporter debug.

Nếu Collector dùng nhiều pipeline, ghi rõ pipeline ID và exporter đích. Không thêm filter, tail sampling, routing hoặc transform trong lượt baseline; trước hết cần có một pipeline đơn giản để biết dữ liệu gốc trông như thế nào.

Cú pháp và các component có thể khác theo Collector distribution/version. Xác minh component có trong binary và chạy config validation của đúng bản Collector đang dùng trước khi rollout.

## 5. Tạo một request có thể nhận diện

Trong controller Spring Boot, tạo một span nghiệp vụ và một counter. Java Agent sẽ tự tạo HTTP SERVER span nếu servlet/Spring instrumentation tương thích.

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/diagnostics")
public class DiagnosticsController {
    private final Tracer tracer =
        GlobalOpenTelemetry.get().getTracer("diagnostics");
    private final LongCounter requests =
        GlobalOpenTelemetry.get().getMeter("diagnostics")
            .counterBuilder("diagnostics.request")
            .setDescription("Diagnostic requests")
            .setUnit("{request}")
            .build();

    @GetMapping("/{caseId}")
    public Map<String, String> run(@PathVariable String caseId) {
        Span span = tracer.spanBuilder("diagnostics.run").startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("lab.case", caseId);
            span.setAttribute("lab.run", "missing-duplicate");
            requests.add(
                1,
                Attributes.of(
                    AttributeKey.stringKey("result"),
                    "success"
                )
            );

            return Map.of("caseId", caseId, "result", "ok");
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

Đây là ví dụ dùng OpenTelemetry API với global instance do Java Agent khởi tạo. Nếu ứng dụng tự cấu hình SDK, có thể inject OpenTelemetry từ bean/provider do ứng dụng quản lý; không tạo SDK/provider mới cho mỗi request.

Mỗi lần gọi endpoint, kỳ vọng:

- Một HTTP SERVER span do Java Agent tạo.
- Một INTERNAL span tên diagnostics.run.
- Một counter increment cho metric diagnostics.request.
- Cùng Resource service.name=orders-api và lab.run=missing-duplicate.
- INTERNAL span có parent là SERVER span.
- Một response HTTP thành công.

Không đưa caseId động vào metric attributes. Trong lab chỉ gắn caseId vào span để tìm một request; metric chỉ dùng result có tập giá trị nhỏ.

## 6. Tạo mốc baseline trước khi điều tra

Khởi động Collector và ứng dụng, chờ hai process sẵn sàng. Gửi đúng một request:

~~~bash
curl -i http://localhost:8080/diagnostics/case-001
~~~

Ghi lại timestamp và response. Sau một chu kỳ export metrics và batch timeout, kiểm tra log Collector:

~~~bash
docker compose logs --since=2m otel-collector
~~~

Tìm các marker:

- service.name=orders-api
- lab.run=missing-duplicate
- lab.case=case-001
- diagnostics.run
- diagnostics.request

Tạo bảng baseline:

| Điểm kiểm soát | Kết quả mong đợi cho một request |
|---|---|
| HTTP response | 1 response thành công |
| Java Agent | 1 HTTP SERVER span |
| Custom instrumentation | 1 INTERNAL span |
| SDK metric | Counter tăng 1 |
| Collector traces pipeline | Nhận 2 span |
| Collector metrics pipeline | Nhận metric point sau chu kỳ export |
| Collector logs pipeline | Chỉ có record nếu ứng dụng/bridge thực sự gửi OTel LogRecord |

Không khẳng định mỗi request phải tạo đúng một log record nếu chưa cấu hình log bridge. Application log in ra console không tự động trở thành OTLP logs signal.

## 7. Lập sổ đối chiếu theo từng hop

Khi xảy ra sự cố, ghi số liệu tại từng lớp thay vì chỉ xem kết quả backend.

| Hop | Bằng chứng cần thu thập |
|---|---|
| Ứng dụng | Request count, span/metric/log record được tạo |
| SDK | Sampler decision, processor/reader activity, queue/drop |
| Exporter | Export attempts, success/failure, retry/timeout |
| OTLP receiver | Accepted/refused records theo signal |
| Collector processor | Dropped records và lý do nếu có |
| Collector exporter | Sent/failed records, queue và retry |
| Backend | Ingest count, rejection, tenant và storage |
| Query | Time range, service/resource filter, retention |

Với Collector, các internal metrics thường có tên theo nhóm receiver, processor và exporter, ví dụ các metric accepted/refused, dropped, sent/failed. Tên metric cụ thể và trạng thái deprecated có thể thay đổi theo phiên bản. Dùng telemetry metrics của đúng Collector build để tìm metric tương ứng; không chép một tên metric cũ vào dashboard mà chưa xác minh.

Sổ đối chiếu cần ghi cùng khoảng thời gian và cùng signal. Không so số span với số request nếu mỗi request có nhiều span.

## 8. Điều tra mất trace ở lớp instrumentation

Triệu chứng: request trả HTTP 200 nhưng Collector không nhận span.

Kiểm tra theo thứ tự:

1. Java Agent có được nạp qua JAVA_TOOL_OPTIONS hoặc -javaagent không?
2. Agent có tương thích với JDK, Spring Boot và servlet container không?
3. Instrumentation cho HTTP server có được bật không?
4. Request có đi qua server/framework được hỗ trợ không?
5. Sampler có giữ trace không?
6. Có code tạo span nhưng không end span không?
7. Có custom SDK/provider thay thế global provider của agent không?

Bật agent debug tạm thời:

~~~bash
OTEL_JAVAAGENT_DEBUG=true
OTEL_JAVAAGENT_LOGGING=simple
~~~

Đọc log container để xác nhận agent startup và instrumentation discovery. Debug agent logs không phải traces và cũng không phải logs signal.

Nếu không có span ở bước instrumentation, sửa agent loading hoặc compatibility trước khi kiểm tra Collector. Collector không thể nhận span mà ứng dụng chưa tạo.

## 9. Điều tra mất trace ở SDK và sampling

Nếu instrumentation đã tạo span nhưng trace không export, kiểm tra:

- ParentBased/TraceIdRatioBased sampler và ratio.
- Parent context có sampled flag hay không.
- Span có được end không.
- Span processor có được khởi tạo không.
- BatchSpanProcessor queue có đầy không.
- Exporter có được cấu hình là otlp không.
- Shutdown hook có flush telemetry không.

Trong lab dùng always_on để loại trừ sampling khỏi phép thử. Sau khi baseline hoạt động, bật lại sampler production và ghi rõ tỷ lệ sampled.

Nếu dùng BatchSpanProcessor, span có thể chưa xuất hiện ngay sau response. Chờ batch schedule hoặc forceFlush khi chạy test tự động. Khi process bị kill -9 hoặc container bị xóa ngay sau request, dữ liệu trong bộ đệm có thể chưa được export.

Không dùng sampling để xử lý lỗi exporter. Sampling giảm số trace được chọn; nó không sửa endpoint, TLS, authentication hoặc queue failure.

## 10. Điều tra mất dữ liệu ở OTLP exporter và network

Nếu SDK đã có span nhưng Collector không nhận:

- Xác nhận endpoint trong container là hostname Collector, không phải localhost.
- Xác nhận cổng và protocol khớp: gRPC 4317 hoặc HTTP/protobuf 4318.
- Kiểm tra DNS và kết nối từ application container.
- Kiểm tra TLS trust chain, hostname, client certificate và token nếu bật bảo mật.
- Kiểm tra timeout, retry và exporter send failure.
- Xác nhận Collector receiver đang lắng nghe trên interface phù hợp.

Với Docker Compose, localhost bên trong container ứng dụng trỏ về container ứng dụng. Dùng tên service trong cùng Compose network, ví dụ otel-collector:4317.

Không kết luận OTLP receiver lỗi chỉ vì curl GET đến cổng gRPC không trả response HTTP thông thường. Dùng exporter SDK hoặc công cụ OTLP/gRPC tương ứng để kiểm tra protocol.

## 11. Điều tra Collector receiver và processor drop

Nếu receiver accepted dữ liệu nhưng debug exporter không thấy đủ record, kiểm tra pipeline:

- Signal có pipeline tương ứng không?
- Receiver có được khai báo trong pipeline đó không?
- Processor có filter hoặc drop rule không?
- Tail sampling có giữ trace không?
- Transform có thay đổi Resource/attributes hoặc loại record không?
- Memory limiter có từ chối dữ liệu khi áp lực bộ nhớ cao không?
- Routing có chuyển record sang exporter khác không?

Đối chiếu accepted/refused tại receiver với processor dropped và exporter sent/failed. Không so sánh các counter tích lũy từ lúc process khởi động với một cửa sổ request ngắn mà không lấy delta.

Với tail sampling, Collector phải nhận các span cần thiết trước khi ra quyết định. Nếu trace bị chia giữa nhiều Collector instance mà không có cơ chế định tuyến trace-aware phù hợp, các span của cùng trace có thể không cùng đến một tail-sampling processor; kết quả có thể thiếu hoặc giữ trace không nhất quán.

## 12. Điều tra mất dữ liệu ở Collector exporter và backend

Nếu debug exporter thấy record nhưng backend không có:

1. Kiểm tra exporter endpoint và protocol.
2. Kiểm tra authentication, tenant header và quyền ingest.
3. Kiểm tra TLS và hostname verification.
4. Kiểm tra exporter queue, retry, timeout và send failure.
5. Kiểm tra backend quota, rate limit và payload rejection.
6. Kiểm tra backend ingest delay và indexing delay.
7. Kiểm tra query đúng tenant, service, time range và retention.

Collector exporter có thể gửi thành công đến endpoint nhưng backend vẫn xử lý bất đồng bộ trước khi record xuất hiện trong query. Phân biệt thời điểm receiver accepted, exporter acknowledged, backend ingested và backend searchable.

Nếu backend từ chối một phần dữ liệu, lấy thông báo lỗi/response status và xác định signal hoặc payload nào bị từ chối. Không chỉ nhìn trạng thái Pod Collector là Running để kết luận pipeline khỏe.

## 13. Phân biệt sampling với data loss

Sampling là quyết định có chủ đích để giảm lượng trace được ghi nhận. Data loss là record đã được chọn hoặc đã được nhận nhưng không đến đích theo kỳ vọng.

| Dấu hiệu | Sampling | Data loss |
|---|---|---|
| Sampler decision | Record bị loại theo policy | Record được chọn nhưng thất bại ở một lớp |
| Collector receiver | Có thể không nhận trace bị head-sampled | Có thể nhận ít hơn số record đã tạo |
| Exporter failure | Không nhất thiết có | Có thể tăng |
| Dropped/refused metrics | Không nhất thiết tăng | Có thể tăng |
| Trace completeness | Phụ thuộc sampling policy | Có thể thiếu span ngoài policy |
| Cách xử lý | Điều chỉnh policy nếu cần | Sửa lớp gây mất |

Head sampling có thể loại trace trước khi exporter gửi. Tail sampling loại trace ở Collector sau khi receiver nhận spans. Khi điều tra, phải biết sampling diễn ra ở đâu và đo số record tại đúng điểm đó.

## 14. Nhận diện duplicate span trong một trace

Hai span cùng Trace ID có thể là quan hệ cha-con hợp lệ. Để nhận diện duplicate, so sánh:

- Span ID.
- Parent Span ID.
- Name và Span Kind.
- Start/end timestamps.
- Resource và instrumentation scope.
- Attributes/events.
- Source và ingestion time nếu backend cung cấp.

Một HTTP SERVER span và một INTERNAL span con có cùng Trace ID là cấu trúc bình thường. Hai SERVER span gần như giống nhau cho cùng request có thể đến từ hai lớp instrumentation cùng tạo server span, nhưng cần xem Parent Span ID và thời gian để xác nhận.

Nếu hai record có cùng trace_id và span_id, cùng payload và cùng thời gian nhưng xuất hiện hai lần ở backend, nghi ngờ duplicate export/ingestion hoặc backend replay. Hãy kiểm tra chúng đã có hai bản ở debug exporter của Collector chưa.

Retry hoặc timeout riêng lẻ chưa chứng minh dữ liệu bị nhân đôi. Một lần gửi có thể đã được receiver xử lý nhưng client không nhận được xác nhận; cần đối chiếu cùng span identity ở Collector và backend trước khi kết luận có replay/duplicate.

## 15. Nguyên nhân duplicate từ instrumentation

Các nguyên nhân thường gặp:

- Hai Java Agent hoặc bytecode instrumentation agent cùng instrument một thư viện.
- Automatic instrumentation và custom instrumentation cùng tạo span đại diện cho cùng một operation.
- Spring/Micrometer Observation và OpenTelemetry instrumentation bị bridge hoặc instrument chồng lấn ngoài ý muốn.
- Hai logging appender/bridge cùng gửi một log event.
- Một instrumentation được bật ở cả application library và agent.
- Một client wrapper tự tạo span trong khi HTTP client đã được agent instrument.

Custom span bổ sung cho operation nghiệp vụ thường là hợp lệ. Duplicate xảy ra khi hai span cùng đại diện cho một operation ở cùng ranh giới mà không có semantics riêng.

Để xử lý:

1. Liệt kê các agent được nạp vào JVM.
2. Liệt kê instrumentation auto và custom đang bật.
3. Chọn một cơ chế làm chủ span ở từng boundary.
4. Giữ custom span cho logic nghiệp vụ thực sự khác biệt.
5. Tắt một instrumentation chồng lấn trong môi trường thử nghiệm.
6. Gửi lại cùng một request và so sánh span tree.

Không xóa custom span chỉ vì cùng Trace ID với auto span. Trace ID được thiết kế để nhóm nhiều span của cùng một trace.

## 16. Nguyên nhân duplicate từ SDK và exporter

Một ứng dụng có thể vô tình gửi cùng một operation qua hai SDK/provider độc lập hoặc hai exporter cùng đẩy đến cùng backend.

Kiểm tra:

- Java Agent đã cung cấp SDK/global OpenTelemetry chưa?
- Ứng dụng có tự tạo SdkTracerProvider hoặc OpenTelemetrySdk riêng không?
- Có nhiều OTLP exporter được đăng ký cho cùng signal không?
- Cùng telemetry có được gửi trực tiếp đến backend và qua Collector rồi lại được hợp nhất không?
- Có exporter hoặc log appender tùy chỉnh gửi cùng record hai lần không?

Nếu cần fan-out đến nhiều backend, cấu hình fan-out có chủ đích và chấp nhận mỗi backend nhận một bản. Nếu hai luồng sau đó được nhập vào cùng một dataset, cần tránh ingest cùng nguồn hai lần hoặc dùng source identity rõ ràng.

Không tạo provider mới trong mỗi request. Provider và exporter thường là thành phần có vòng đời ứng dụng, được khởi tạo một lần.

## 17. Nguyên nhân duplicate trong Collector pipeline

Collector có thể đưa cùng một receiver vào nhiều pipeline cùng signal hoặc fan-out qua nhiều exporter. Đây có thể là cấu hình đúng nếu muốn gửi dữ liệu đến nhiều đích, nhưng sẽ tạo nhiều bản nếu các đích sau đó cùng ghi vào một backend hoặc cùng một dataset.

Ví dụ hai pipeline traces dùng chung receiver:

~~~yaml
service:
  pipelines:
    traces/debug-copy:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    traces/backend-copy:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
~~~

Mỗi pipeline nhận luồng dữ liệu của receiver và export đến một đích riêng. Nếu debug exporter và backend là hai đích khác nhau thì đây là fan-out, không phải duplicate trong một backend. Nếu cả hai đích cuối cùng ghi vào cùng một dataset, record có thể xuất hiện hai lần.

Kiểm tra pipeline ID, exporter endpoint và routing. Không chỉ đếm số dòng debug exporter vì debug output có thể được in nhiều lần khi có nhiều pipeline hoặc nhiều exporter chủ đích.

## 18. Nguyên nhân duplicate logs từ nhiều đường thu thập

Log thường bị nhân đôi khi cùng một application event đi qua hai cơ chế:

- Logging appender/bridge gửi LogRecord qua OTLP.
- Filelog receiver hoặc container log collector đọc stdout/stderr của cùng event.
- Một appender gửi console và một appender gửi OTLP, trong khi node agent cũng tail console.
- Logback additivity khiến event đi qua cả child appender và root appender.
- Sidecar và DaemonSet cùng thu thập một file/container stream.

Chọn một đường làm nguồn chính cho từng loại log. Nếu cố ý dùng cả hai, thêm source identity để phân biệt và tránh đưa hai bản vào cùng dataset mà không có dedup policy.

Không giả định Java Agent internal logs là application logs. Internal logs có thể được thu từ stderr, nhưng không tự động là OTel logs signal.

## 19. Nguyên nhân duplicate metrics

Metric duplicate thường khó nhận ra vì backend có thể cộng gộp hoặc tạo nhiều time series:

- Hai meter provider instrument cùng một operation.
- Cùng metric được export từ hai SDK.
- Collector nhận cùng telemetry qua hai đường.
- Prometheus scrape cùng endpoint từ hai target.
- Resource attributes hoặc labels khác nhau khiến backend tạo series riêng.
- Một metric được bridge từ Micrometer và OpenTelemetry nhưng cùng biểu diễn một measurement.

Đối chiếu metric name, unit, type, temporality, Resource và attributes. Xác định backend đang cộng, ghi đè hay giữ riêng các series có cùng tên.

Không dùng tên metric giống nhau để kết luận duplicate. Cùng tên nhưng khác Resource hoặc dimensions có thể là hai series hợp lệ. Ngược lại, cùng measurement được export hai lần có thể làm counter tăng gấp đôi.

## 20. Dùng source identity để truy vết nguồn

Trong lab hoặc canary, có thể thêm Resource attribute ít cardinality để phân biệt nguồn:

~~~text
service.name=orders-api
deployment.environment.name=lab
telemetry.source=java-agent
rollout.cohort=control
~~~

Nếu một luồng khác đến từ log collector hoặc SDK riêng, gắn source identity tương ứng theo schema nội bộ. Dùng tên và giá trị ổn định, tránh gắn request ID hoặc timestamp vào Resource.

Resource attribute có thể ảnh hưởng metric cardinality nếu backend chuyển nó thành dimension. Chỉ thêm những thuộc tính cần thiết và kiểm tra cách backend lưu chúng.

## 21. Đối chiếu logs với traces và metrics

Khi một request bị thiếu hoặc duplicate, dùng một marker chung ở mức phù hợp:

- Trace: lab.case hoặc correlation ID trong span attribute.
- Log: cùng marker trong structured field.
- Metric: chỉ dùng dimension ít cardinality như result hoặc endpoint template; không dùng ID riêng từng request.
- Resource: service.name, environment và cohort.

Log trong active span có thể chứa trace_id/span_id nếu logging integration hỗ trợ. Nếu log không có trace context, kiểm tra Context propagation và bridge. Không tạo metric label từ trace_id chỉ để nối metrics với traces; dùng exemplar nếu backend hỗ trợ.

## 22. Kiểm tra Collector internal telemetry

Collector có thể expose metrics nội bộ về receiver, processor và exporter. Những metric này giúp xác định:

- Receiver accepted/refused records.
- Processor dropped records.
- Exporter sent/failed records.
- Queue size/capacity.
- Retry và send latency.
- Memory limiter refusal.
- Component health và restart.

Tên metric, label và endpoint telemetry phụ thuộc Collector version/distribution. Hãy xem cấu hình telemetry của đúng bản và scrape endpoint nội bộ theo cách triển khai của bạn. Không expose endpoint internal metrics ra mạng không tin cậy.

So sánh delta của counter trong cùng cửa sổ thời gian. Counter tích lũy không giảm khi dữ liệu được gửi thành công; cần tính chênh lệch giữa hai thời điểm hoặc dùng rate/increase trong hệ thống metrics.

## 23. Bảng triệu chứng và chẩn đoán nhanh

| Triệu chứng | Điểm nghi ngờ đầu tiên | Bằng chứng cần xem |
|---|---|---|
| Request thành công nhưng không có span | Agent/instrumentation hoặc sampling | Agent startup, sampler, span processor |
| Có span local nhưng Collector không nhận | OTLP exporter/network | Export failure, endpoint, protocol, TLS |
| Receiver accepted nhưng debug exporter thiếu record | Collector processor/pipeline | Dropped metrics, filter, tail sampling |
| Debug exporter có dữ liệu nhưng backend không có | Collector exporter/backend | Queue, retry, auth, quota, ingest delay |
| Trace có hai SERVER span cho một request | Instrumentation chồng lấn | Agent list, span kind, parent IDs, timestamps |
| Cùng span ID xuất hiện hai lần ở backend | Duplicate ingestion/replay | So sánh Collector output và backend ingest |
| Một log event xuất hiện hai lần | Hai đường log collection/appender | Source, appender, filelog receiver |
| Counter tăng gấp đôi | Instrumentation/provider hoặc ingest path trùng | Meter provider, Resource, temporality, scrape targets |
| Trace thiếu downstream span | Service chưa instrument hoặc propagation bị mất | Instrumentation coverage, traceparent forwarding |
| Một số record mất khi tải cao | Queue/memory/backpressure | Queue utilization, memory limiter, exporter failures |

## 24. Quy trình điều tra có kiểm soát

Thực hiện theo trình tự sau:

1. Chọn một request thử nghiệm có marker và ghi timestamp.
2. Ghi số request và kết quả HTTP ở application.
3. Xác nhận span/metric/log record được tạo ở instrumentation.
4. Xác nhận sampler decision và SDK/exporter configuration.
5. Kiểm tra exporter attempt/failure và endpoint OTLP.
6. Kiểm tra Collector receiver accepted/refused.
7. Kiểm tra processor dropped và routing.
8. Kiểm tra Collector exporter sent/failed, queue và retry.
9. Kiểm tra backend ingest, tenant, indexing và query.
10. Nếu duplicate, so sánh identity và source tại Collector trước khi kiểm tra backend.
11. Chỉ thay đổi một lớp mỗi lần và gửi lại cùng request.
12. Ghi lại cấu hình trước/sau cùng bằng chứng.

Khi không có dữ liệu ở một điểm, điểm ngay trước đó là nơi cần kiểm tra tiếp. Khi có hai bản ở backend, lần ngược xem hai bản đã xuất hiện ở Collector hay chỉ phát sinh sau export/ingest.

## 25. Thử nghiệm mô phỏng mất dữ liệu

Chỉ thực hiện trong lab:

**Thử nghiệm A — Sai endpoint**

- Đặt endpoint OTLP của ứng dụng sang một hostname không tồn tại.
- Gửi một request.
- Xác nhận ứng dụng vẫn có thể trả response nhưng exporter báo lỗi kết nối.
- Collector không nhận span tương ứng.
- Khôi phục endpoint đúng và xác nhận dữ liệu xuất hiện.

**Thử nghiệm B — Processor filter**

- Thêm filter processor chỉ để loại một span/attribute có marker thử nghiệm.
- Gửi cùng request.
- Xác nhận receiver accepted nhưng processor dropped tăng hoặc debug output không còn record đó.
- Bỏ filter và chạy lại.

Cấu hình filter phụ thuộc component/version và cần viết điều kiện đúng với schema đang dùng. Không áp dụng filter thử nghiệm lên pipeline production.

**Thử nghiệm C — Sampling**

- Dùng sampler ratio thấp trong môi trường lab.
- Gửi nhiều request.
- Quan sát trace được chọn và không được chọn.
- Trả về always_on để khôi phục baseline.

Không gọi đây là data loss nếu sampler loại trace đúng policy.

## 26. Thử nghiệm mô phỏng dữ liệu trùng

Chỉ thực hiện trong lab:

**Thử nghiệm A — Tạo hai span đại diện cùng operation**

- Giữ HTTP auto instrumentation.
- Tạo thêm một manual SERVER span đại diện cùng request.
- Gửi một request.
- So sánh hai SERVER span theo tên, kind, thời gian và parent.
- Loại bỏ manual span sai semantics; giữ span INTERNAL nếu cần ghi operation nghiệp vụ.

**Thử nghiệm B — Fan-out Collector**

- Tạo hai pipeline traces cùng nhận từ OTLP receiver.
- Một pipeline dùng debug exporter, pipeline còn lại export đến backend thử nghiệm.
- Xác nhận mỗi đích nhận một bản.
- Nếu hai đích cùng ghi vào một dataset, xác nhận truy vấn có thể thấy hai bản.
- Xóa pipeline fan-out không cần thiết.

**Thử nghiệm C — Hai đường thu thập logs**

- Gửi cùng application event qua console và OTLP logging appender.
- Cấu hình log collector đọc console.
- Quan sát hai record có cùng body/trace context nhưng source khác nhau.
- Chọn một đường hoặc chuẩn hóa source/dedup policy.

## 27. Những điều không nên làm khi điều tra

- Không bật debug ở mọi service và mọi Collector cùng lúc nếu chưa cần.
- Không thay sampler, exporter, Collector config và backend query đồng thời.
- Không tăng queue vô hạn để che lỗi backpressure.
- Không tắt TLS/authentication trong production để thử kết nối.
- Không xóa queue hoặc persistent storage trước khi xác định dữ liệu cần giữ.
- Không dùng số dòng log debug làm số span chính xác khi có fan-out.
- Không coi mọi span cùng Trace ID là duplicate.
- Không dùng trace_id/request_id làm metric label.
- Không ghi token, authorization header hoặc dữ liệu nhạy cảm vào marker.
- Không kết luận data loss chỉ vì backend query chưa index xong.

## 28. Checklist kết thúc điều tra

- [ ] Có request marker và cửa sổ thời gian xác định.
- [ ] Đã xác nhận instrumentation có tạo record.
- [ ] Đã kiểm tra sampler và SDK processor.
- [ ] Đã kiểm tra OTLP exporter và network.
- [ ] Đã kiểm tra receiver accepted/refused.
- [ ] Đã kiểm tra processor dropped và pipeline routing.
- [ ] Đã kiểm tra exporter sent/failed, queue và retry.
- [ ] Đã kiểm tra backend ingest, tenant, index và query filter.
- [ ] Duplicate được phân loại theo span/log/metric identity.
- [ ] Đã kiểm tra agent/provider/appender/Collector fan-out.
- [ ] Đã kiểm tra nhiều đường thu thập logs.
- [ ] Đã xác định điểm đầu tiên dữ liệu mất hoặc xuất hiện lần hai.
- [ ] Chỉ thay đổi một lớp mỗi lần và tái hiện lại.
- [ ] Đã khôi phục cấu hình lab sau các thử nghiệm fault injection.
- [ ] Có ghi lại nguyên nhân, bằng chứng và hành động khắc phục.

## 29. Kết luận

Điều tra telemetry mất hoặc trùng cần lần theo dữ liệu qua toàn bộ đường đi từ instrumentation và SDK đến exporter, OTLP, Collector pipeline và backend. Với dữ liệu bị mất, xác định điểm cuối cùng còn thấy record rồi kiểm tra lớp kế tiếp. Với dữ liệu trùng, so sánh identity của span/log/metric và truy ngược nguồn để phân biệt hai operation hợp lệ với hai bản của cùng một record.

Một request marker, baseline đơn giản và sổ đối chiếu theo từng hop giúp thu hẹp phạm vi nhanh hơn việc thay nhiều cấu hình cùng lúc. Khi đã xác định nguồn, sửa đúng lớp gây lỗi, chạy lại cùng request và xác nhận dữ liệu chỉ xuất hiện đúng số lần mong đợi. Sau đó mới khôi phục sampling, routing, security và backend topology theo cấu hình vận hành thực tế.
