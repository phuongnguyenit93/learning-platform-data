# Tích hợp một dịch vụ OpenTelemetry và đối chiếu dữ liệu

## Mục tiêu của bài thực hành

Bài này đưa một dịch vụ Java Spring Boot dùng OpenTelemetry vào Datadog, rồi kiểm chứng dữ liệu bằng một lượt tải có kết quả biết trước. Kết quả cần đạt gồm ba việc: dữ liệu đi đúng đường, danh tính dịch vụ thống nhất giữa các tín hiệu, và số liệu trong Datadog giải thích được bằng hành vi của ứng dụng.

Một màn hình có trace chưa đủ chứng minh tích hợp hoàn chỉnh. Metric có thể thiếu tag môi trường, log có thể chưa mang context, hoặc một tín hiệu đang được gửi hai lần. Vì vậy, bài thực hành đặt các điểm đối chiếu ở ứng dụng, Collector và Datadog.

Sau khi hoàn thành, người học có thể:

- Chọn một đường OTLP cho một dịch vụ, xác định nơi giữ API key và nơi áp dụng cấu hình.
- Kiểm tra resource attributes, kiểu metric, temporality và context của log.
- Đối chiếu request thực tế với custom counter, span nghiệp vụ và log hoàn tất.
- Khoanh vùng sai lệch do thu thập, truyền dữ liệu, ánh xạ, truy vấn hoặc lưu giữ.
- Ghi lại phạm vi tính năng đã xác minh cùng giới hạn về chi phí và độ đầy đủ.

Các ví dụ bên dưới dành cho một lab riêng. Người học thực hiện trong môi trường của mình; nội dung bài không tự cài phần mềm hay gửi dữ liệu vào tài khoản Datadog.

## 1. Chọn kiến trúc và xác định phạm vi

Dùng một ứng dụng và một OpenTelemetry Collector Contrib trên cùng máy hoặc cùng network namespace:

~~~text
HTTP client
    |
    v
otel-checkout :8080
    |
    | OpenTelemetry Java agent
    | traces + metrics + logs, OTLP HTTP/protobuf
    v
Collector 127.0.0.1:4318
    |
    | OTLP HTTP, HTTPS + API key
    v
Datadog OTLP intake của đúng site
    |
    +-- Traces: kiểm tra cấu trúc và độ trễ
    +-- Metrics: kiểm tra tổng counter và tags
    +-- Logs: kiểm tra sự kiện và context
~~~

Đường Collector hiện được Datadog hướng dẫn cho cấu hình mới dùng exporter OTLP HTTP. Ví dụ chính thức tại thời điểm biên soạn dùng Collector Contrib 0.161.0 và yêu cầu từ 0.154.0. Bài chọn 0.161.0 làm mốc cho tên component bên dưới; khi đổi bản, phải kiểm tra lại cấu hình của đúng distribution. [Hướng dẫn Collector của Datadog](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/)

Mỗi process ứng dụng chỉ có một SDK chịu trách nhiệm instrumentation và mỗi tín hiệu chỉ có một đường gửi về backend. Không đồng thời gắn Datadog Java tracer, một OTel Java agent và một SDK tự khởi tạo vào cùng process. Datadog cũng nêu nguyên tắc một SDK trên mỗi process để tránh instrumentation trùng. [Instrumentation với OpenTelemetry](https://docs.datadoghq.com/opentelemetry/instrument/)

Phạm vi tối thiểu của bài gồm:

| Thành phần | Có trong lab | Chưa được suy ra từ lab |
|---|---|---|
| HTTP server và span nghiệp vụ | Auto instrumentation HTTP, thêm một span trong mã | Mọi framework hoặc mọi lời gọi bất đồng bộ đều đã được instrument |
| Custom metric | Counter số lần xử lý kết thúc | Toàn bộ APM RED metrics đã được cấu hình |
| Log ứng dụng | Logback được chuyển thành OTel log record | Mọi dòng stdout đều được thu thập |
| Collector | Nhận OTLP, batch, gửi một đích | Có durable queue, HA hoặc khả năng chịu tải production |
| Hạ tầng và sản phẩm khác | Chỉ quan sát thông tin đã thực sự gửi | Host Monitoring, Kubernetes, Profiling, DSM đều tự xuất hiện |

Không thêm host receiver, profiler hoặc một pipeline phụ chỉ để làm đầy giao diện. Nếu mục tiêu sau này cần chúng, mở rộng kiến trúc thành một thay đổi riêng và xác minh lại từng tín hiệu.

## 2. Chuẩn bị trước khi sửa ứng dụng

Cần có một ứng dụng Spring Boot chạy được, dùng SLF4J/Logback; một JDK tương thích; OpenTelemetry Java agent đã ghim phiên bản; Collector Contrib đúng phiên bản; và quyền xem traces, metrics, logs trong một tổ chức Datadog.

Ghi vào biên bản thực hành:

| Mục | Giá trị cần ghi |
|---|---|
| Datadog organization và site | Site thực tế, ví dụ datadoghq.com nếu tổ chức thuộc US1 |
| Java agent | Phiên bản, nguồn tải, checksum hoặc dấu vết artifact |
| Collector | Distribution, phiên bản và cách chạy |
| Ứng dụng | Commit hoặc phiên bản build |
| Dữ liệu mẫu | Chỉ dữ liệu giả, không có thông tin người dùng |
| Thời gian | Múi giờ dùng khi đọc, thời điểm UTC của lượt chạy |
| Danh tính | service=otel-checkout, env=lab, version=0.1.0 |
| Giới hạn | Một instance, tải thấp, thời lượng ngắn |

API key nằm ở môi trường chạy Collector hoặc secret được cấp cho Collector. Ứng dụng chỉ biết địa chỉ Collector. Không đưa key vào repository, log khởi động, ảnh chụp hoặc lệnh tải HTTP của người học.

Ví dụ dùng Linux shell cho cấu hình môi trường và lệnh chạy. Với Windows hoặc một process supervisor, đặt các biến tương đương trong môi trường của đúng process. Biến đặt ở một cửa sổ terminal khác không tự truyền sang process đang chạy.

Nếu app và Collector ở hai container riêng, 127.0.0.1 trong app chỉ chính container app. Khi đó dùng DNS của Collector trong mạng riêng, đổi địa chỉ receiver thích hợp và giới hạn truy cập. Cấu hình loopback bên dưới chỉ đúng khi hai process chia sẻ cùng ngăn mạng.

## 3. Khai báo danh tính trước khi phát sinh dữ liệu

Đặt resource cho ứng dụng:

~~~bash
export OTEL_SERVICE_NAME=otel-checkout
export OTEL_RESOURCE_ATTRIBUTES='deployment.environment.name=lab,service.version=0.1.0,service.instance.id=otel-checkout-lab-1'
~~~

Một instance của lab dùng một giá trị service.instance.id. Nếu chạy thêm replica, mỗi replica phải có định danh riêng ổn định trong vòng đời của nó. Không dùng chung chuỗi mẫu trên mọi replica.

Các thuộc tính chính được đối chiếu như sau:

| Resource của OpenTelemetry | Danh tính cần thấy trong Datadog |
|---|---|
| service.name | service:otel-checkout |
| deployment.environment.name | env:lab |
| service.version | version:0.1.0 |

Datadog có ánh xạ ngữ nghĩa cho ba thuộc tính này. Tên deployment.environment.name thay cho deployment.environment đã bị deprecated; với một đường thu thập khác, cần kiểm tra khả năng hỗ trợ của phiên bản thành phần đang dùng. [Ánh xạ OpenTelemetry sang Datadog](https://docs.datadoghq.com/opentelemetry/mapping/semantic_mapping/)

Resource mô tả thực thể phát tín hiệu. Attribute của một span hoặc metric point mô tả hoạt động cụ thể. Bài dùng lab.mode trên span với ba giá trị normal, slow, error, và outcome trên metric với hai giá trị success, error.

Không đưa URL nguyên dạng, request ID, user ID, token hay nội dung request vào tag của counter. Một request ID có thể hữu ích khi điều tra log nhưng không phải chiều phân nhóm cần thiết cho bài đếm request này. Trước khi bật việc biến mọi resource attribute thành metric tag, chỉ giữ những resource đã kiểm soát.

## 4. Cấu hình Java agent và OTLP

Đặt cấu hình xuất dữ liệu cho process ứng dụng:

~~~bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp
export OTEL_LOGS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
export OTEL_METRIC_EXPORT_INTERVAL=5000
export OTEL_TRACES_SAMPLER=parentbased_always_on

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Đường dẫn JAR là vị trí người học đã cài, không phải tên artifact cần tải bằng mọi giá. Ghim bản agent tương thích và kiểm tra agent được gắn vào đúng process Java.

Địa chỉ chung OTEL_EXPORTER_OTLP_ENDPOINT là base URL. Với HTTP/protobuf, SDK xây dựng đường dẫn tín hiệu như /v1/traces, /v1/metrics và /v1/logs. Nếu dùng biến endpoint riêng cho một tín hiệu, cung cấp URL đúng cho tín hiệu đó; không nhân đôi phần đường dẫn. Cổng và giao thức phải trùng receiver đang mở. [Cấu hình OTLP exporter](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/)

Khoảng xuất metric 5 giây giúp lab quan sát nhanh, không phải yêu cầu cho production. Sampler parentbased_always_on giữ các trace gốc do lượt tải trực tiếp tạo ra và tôn trọng quyết định của parent. Vì vậy, lượt tải trong bài không gửi một remote parent có quyết định không lấy mẫu. Các thuộc tính SDK, exporter và sampler phải được đọc theo phiên bản Java đang dùng. [Cấu hình SDK Java](https://opentelemetry.io/docs/languages/java/configuration/)

Datadog OTLP metrics intake yêu cầu delta. Với counter trong bài, phải thấy monotonic sum có aggregation temporality DELTA ở đầu ra SDK hoặc Collector; việc đặt một biến môi trường chưa phải bằng chứng dữ liệu đã đổi. Cấu hình Java chọn delta không biến mọi loại instrument thành delta, nên không tự coi các JVM metric hoặc UpDownCounter bổ sung là hợp lệ cho đường này. Nếu nhận lỗi cumulative, xác định metric gây lỗi và dùng chuyển đổi được hỗ trợ hoặc tắt luồng bổ sung đó trong lab. [Yêu cầu của OTLP metrics intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/)

Đặc biệt, OTEL_LOGS_EXPORTER=otlp chỉ chọn nơi xuất OTel log records. Nó không tự biến mọi dòng in ra console thành log record. Cần instrumentation/bridge Logback phù hợp với bản Java agent. Ghi một log thử trong active span và xác minh Collector nhận được log record trước khi chạy toàn bộ tải.

Các cấu hình bắt MDC hoặc structured attributes của Logback có phạm vi riêng và có thể thu thập dữ liệu nhạy cảm. Lab không bật capture toàn bộ MDC. [Cấu hình Logback Appender instrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/logback/logback-appender-1.0/javaagent/README.md)

## 5. Tạo một hoạt động có kết quả đối chiếu được

Thêm endpoint lab vào ứng dụng có sẵn. Mã sau minh họa một controller hoàn chỉnh cho phần hành vi; đặt package đúng với cấu trúc của ứng dụng và thêm dependency API io.opentelemetry:opentelemetry-api với phiên bản được quản lý trong build của dự án.

Chỉ dùng API để lấy meter/tracer do agent cung cấp. Không thêm đoạn tạo SdkTracerProvider, SdkMeterProvider hoặc OpenTelemetrySdk thứ hai.

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OtelLabController {
    private static final Logger LOG =
            LoggerFactory.getLogger(OtelLabController.class);
    private static final AttributeKey<String> OUTCOME =
            AttributeKey.stringKey("outcome");

    private final Tracer tracer =
            GlobalOpenTelemetry.getTracer("lab.checkout");
    private final LongCounter completed =
            GlobalOpenTelemetry.getMeter("lab.checkout")
                    .counterBuilder("lab.otel.requests")
                    .setDescription("Completed valid lab work requests")
                    .setUnit("{request}")
                    .build();

    @GetMapping("/lab/work")
    public ResponseEntity<String> work(
            @RequestParam(defaultValue = "normal") String mode) {
        if (!mode.equals("normal")
                && !mode.equals("slow")
                && !mode.equals("error")) {
            return ResponseEntity.badRequest().body("invalid lab mode");
        }

        Span span = tracer.spanBuilder("lab.work").startSpan();
        span.setAttribute("lab.mode", mode);
        String outcome = "success";

        try (Scope scope = span.makeCurrent()) {
            try {
                if (mode.equals("slow")) {
                    Thread.sleep(250);
                }

                if (mode.equals("error")) {
                    outcome = "error";
                    span.setStatus(StatusCode.ERROR, "controlled lab failure");
                    span.setAttribute("lab.outcome", outcome);
                    LOG.error("lab.work completed outcome=error");
                    return ResponseEntity.status(503).body("lab failure");
                }

                span.setAttribute("lab.outcome", outcome);
                LOG.info("lab.work completed outcome=success");
                return ResponseEntity.ok("lab success");
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
                outcome = "error";
                span.recordException(exception);
                span.setStatus(StatusCode.ERROR, "interrupted");
                span.setAttribute("lab.outcome", outcome);
                LOG.error("lab.work completed outcome=error");
                return ResponseEntity.status(503).body("lab interrupted");
            } finally {
                completed.add(1, Attributes.of(OUTCOME, outcome));
            }
        } finally {
            span.end();
        }
    }
}
~~~

Trong lượt tải bình thường của bài, ứng dụng không bị ngắt và chỉ dùng ba mode hợp lệ. Mỗi request hợp lệ tạo đúng một span lab.work, một lần tăng counter và một log hoàn tất do controller phát ra. HTTP server span do auto instrumentation tạo riêng; vì thế tổng mọi span không bằng tổng request.

Đoạn mã đặt log trong scope của span nghiệp vụ. Nếu Logback bridge hoạt động, record có thể mang context của span đó. Body có chữ outcome=success chỉ là văn bản để tìm kiếm; nó chưa bảo đảm Datadog có một facet outcome được parse.

Mã không tạo một transaction thật, không gọi thanh toán, không cố tình làm chậm cơ sở dữ liệu. Đây là cơ chế tạo bằng chứng có giới hạn. Không triển khai endpoint gây lỗi có chủ đích này lên một dịch vụ đang nhận traffic thật.

Nếu bật một framework instrumentation khác tự tạo thêm span quanh controller, vẫn giữ cùng quy ước: chỉ đếm span có tên lab.work do mã này tạo. Ghi nhận mọi span phụ thay vì xóa chúng chỉ để tổng span trùng số request.

## 6. Dựng Collector tối thiểu cho lab

Cấp hai biến cho process Collector:

~~~bash
export DD_SITE=datadoghq.com
# DD_API_KEY được cấp từ secret của môi trường chạy Collector.
# DD_SITE phải là site thực tế của tổ chức.
~~~

Không dùng giá trị site ví dụ nếu tổ chức thuộc một site khác. Xác minh endpoint khả dụng cho site của mình theo tài liệu trước khi gửi.

Nội dung cấu hình lab:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch: {}

exporters:
  otlp_http/datadog:
    endpoint: https://otlp.${env:DD_SITE}
    headers:
      dd-api-key: ${env:DD_API_KEY}
      dd-otel-metric-config: >-
        {"resource_attributes_as_tags": true}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_http/datadog]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_http/datadog]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_http/datadog]
~~~

Đây là cấu hình rút gọn do bài thực hành chọn, không phải toàn bộ cấu hình production chính thức. Cú pháp exporter, endpoint và header dựa trên đường OTLP HTTP được Datadog hướng dẫn. [Cấu hình Collector và OTLP HTTP exporter](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/)

Lưu cấu hình ở vị trí người học quản lý, rồi dùng binary đúng distribution, ví dụ:

~~~bash
otelcol-contrib --config ./collector-lab.yaml
~~~

Kiểm tra log khởi động xác nhận cả ba pipeline được khởi tạo, không có component không nhận diện, không có biến môi trường thiếu và không có lỗi xác thực. Nếu bản binary không hỗ trợ tên component này, đối chiếu phiên bản và distribution; không đổi hàng loạt tên từ một ví dụ cũ sang một bản mới bằng phỏng đoán.

Receiver loopback không yêu cầu mở OTLP ra Internet. Khi chuyển sang mạng riêng nhiều máy, thiết kế lại TLS, xác thực và giới hạn nguồn truy cập. HTTPS từ Collector đến Datadog vẫn giữ kiểm tra chứng chỉ; không vô hiệu hóa TLS để bỏ qua lỗi cấu hình.

Header resource_attributes_as_tags bật ánh xạ resource thành metric tags cho luồng của bài. Vì vậy, nếu thêm resource có giá trị thay đổi theo request, chi phí và số chuỗi thời gian có thể tăng. Kiểm soát resource ở đầu nguồn thay vì để một pipeline chung thu mọi thuộc tính tùy ý.

Cấu hình này không có bước cumulativetodelta. Nó dựa vào counter nguồn đã là delta. Khi cần nhận thêm cumulative sums hoặc histogram từ nguồn khác, thiết kế chuyển đổi thích hợp rồi thử với chính metric đó. Chuyển cumulative sang delta cần giữ trạng thái theo chuỗi; việc đổi Collector xử lý một chuỗi hoặc restart có thể ảnh hưởng các điểm đầu tiên. [Delta temporality trong OpenTelemetry](https://docs.datadoghq.com/opentelemetry/guide/otlp_delta_temporality/)

### Giới hạn về trace metrics

Một custom counter tên lab.otel.requests không thay thế cấu hình APM RED metrics. Cấu hình tối thiểu trên cũng không có connector tính RED trước sampling.

Nếu cần các số liệu tổng hợp phục vụ các trang APM, mở rộng theo cấu hình span_metrics connector đầy đủ trong hướng dẫn Datadog, đặt điểm tính trước bước giảm mẫu tại Collector và kiểm tra dữ liệu mà Collector thực sự nhận được. Không bật đồng thời hai cơ chế tính cùng bộ trace metrics. [Trace metrics từ OpenTelemetry](https://docs.datadoghq.com/opentelemetry/integrations/trace_metrics/)

Trong bài này, việc nghiệm thu traces dựa trên mẫu trace tìm được và span nghiệp vụ có context đúng. Không lấy một trang tổng hợp trống làm bằng chứng rằng Collector chưa gửi bất kỳ span nào.

## 7. Kiểm tra từng chặng trước lượt tải chính

Khởi động Collector trước ứng dụng. Gọi một request normal, một slow và một error để làm nóng. Ghi lại khoảng thời gian làm nóng; không cộng các request này vào lượt đo chính.

Xác minh theo thứ tự:

1. Client nhận được HTTP status đúng.
2. Ứng dụng có một log hoàn tất cho request thử.
3. Collector nhận được dữ liệu của service otel-checkout cho từng tín hiệu.
4. Collector không báo lỗi export liên tục, queue không tích tụ vô hạn.
5. Datadog tìm được ít nhất một dữ liệu tương ứng trong đúng site, service, env và thời gian.

Có thể tạm thêm debug exporter để xem một lượng nhỏ dữ liệu giả ngay trong lab. Nó là một nhánh xuất cục bộ để chẩn đoán, không phải một đường gửi thứ hai về Datadog. Không để verbosity cao chạy lâu hoặc xuất payload thật.

Khi xem record ở Collector, ghi lại:

| Tín hiệu | Những trường cần kiểm tra |
|---|---|
| Trace | service.name, deployment.environment.name, service.version, trace ID, span ID, parent span ID, tên lab.work, lab.mode |
| Metric | Tên lab.otel.requests, unit, monotonic sum, DELTA, outcome, resource, thời gian điểm |
| Log | Nội dung hoàn tất, severity, timestamp, resource, TraceId và SpanId có giá trị |

Không cần chép toàn bộ payload. Một mẫu đã lược dữ liệu nhạy cảm cùng tên phiên bản cấu hình đủ để minh họa cấu trúc.

Collector có internal telemetry để xem lỗi nhận, lượng dữ liệu qua pipeline, lỗi export, queue và tài nguyên của process. Mặc định có endpoint Prometheus nội bộ ở cổng 8888; tên metric và cách cấu hình có thay đổi theo phiên bản, nên đọc danh sách đang được binary cung cấp thay vì chép tên từ một dashboard cũ. [Internal telemetry của Collector](https://opentelemetry.io/docs/collector/internal-telemetry/)

Metric “accepted spans” đo span, không đo request; metric “accepted metric points” đo điểm xuất, không đo giá trị counter; metric “sent log records” có thể gồm nhiều logger. Chỉ so sánh các đơn vị giống nhau.

## 8. Chạy lượt tải có kết quả biết trước

Dừng traffic khác vào endpoint lab. Sau warm-up, đợi các batch trước được xuất và chọn một mốc T0. Chạy tuần tự 35 request:

| Mode | Số request | HTTP mong đợi | Kết quả counter | Log hoàn tất |
|---|---:|---|---|---:|
| normal | 20 | 200 | success tăng 20 | 20 |
| slow | 10 | 200 | success tăng 10 | 10 |
| error | 5 | 503 | error tăng 5 | 5 |
| Tổng | 35 | 30 thành công, 5 lỗi có chủ đích | success=30; error=5 | 35 |

Lệnh tải ví dụ:

~~~bash
for i in $(seq 1 20); do
  curl -sS -o /dev/null -w '%{http_code}\n'     'http://127.0.0.1:8080/lab/work?mode=normal'
done

for i in $(seq 1 10); do
  curl -sS -o /dev/null -w '%{http_code}\n'     'http://127.0.0.1:8080/lab/work?mode=slow'
done

for i in $(seq 1 5); do
  curl -sS -o /dev/null -w '%{http_code}\n'     'http://127.0.0.1:8080/lab/work?mode=error'
done
~~~

Không bật retry ở client. Mỗi lần retry thực sự đến handler là một lần xử lý khác và sẽ tăng counter. Không dùng curl --fail theo cách khiến một vòng lặp dừng ở lỗi 503 có chủ đích mà không ghi nhận đủ lượt.

Ghi thời điểm kết thúc T1, sau đó chờ nhiều hơn một chu kỳ xuất metric, batch và độ trễ ingest quan sát được. Giữ ứng dụng chạy trong thời gian đó; kill process ngay khi curl kết thúc có thể bỏ dữ liệu còn trong bộ đệm.

Chọn khoảng truy vấn bao trùm đầy đủ các khoảng delta của lượt chạy và dữ liệu đến trễ, nhưng loại được warm-up. Với lab chỉ một instance, có thể để một khoảng yên lặng giữa warm-up và T0, rồi kiểm tra timestamp của điểm delta tại Collector. Nếu điểm đầu của cửa sổ còn chứa request warm-up, chưa đủ điều kiện đòi tổng đúng 35.

Để tránh nhầm lần chạy trước, ghi khoảng thời gian UTC rõ ràng hoặc dùng một giá trị version riêng cho mỗi phiên thử có kiểm soát. Không tạo tag run ID mới vô hạn trên metric chỉ để tiện lọc.

## 9. Đối chiếu metrics trong Datadog

Tìm metric theo tên thực tế đã được ingest, mở metadata để kiểm tra kiểu, đơn vị và tags. Nếu tên bị chuẩn hóa, ghi cả tên tại nguồn và tên tìm thấy ở backend.

Bộ lọc phải chỉ chọn service otel-checkout, env lab, version của phiên thử và instance đang đo nếu có nhiều instance. Dùng tổng trên các series phù hợp và tổng theo thời gian để đếm toàn bộ request trong cửa sổ.

Một truy vấn có thể có dạng sau sau khi xác minh metric được backend biểu diễn như count và tên được giữ:

~~~text
sum:lab.otel.requests{service:otel-checkout,env:lab,version:0.1.0} by {outcome}.as_count()
~~~

Truy vấn trên cho các bucket count theo thời gian; để kiểm tra lượt tải, lấy tổng các bucket trong cửa sổ. Điểm cao nhất trên đồ thị không phải tổng lượt chạy. Nếu giao diện hiển thị một loại khác, trước hết xác minh mapping và temporality; không thêm hàm chuyển đổi chỉ để ép biểu đồ ra số mong muốn.

Kết quả cần giải thích:

~~~text
completed_success = 30
completed_error   = 5
completed_total   = 35
error_fraction    = 5 / 35 ≈ 14,29%
~~~

Đây là tỷ lệ lỗi của lượt tải giả định, không phải một SLO production. Nếu query đang là requests/second, cần tích phân theo khoảng thời gian thích hợp hoặc chuyển sang cách đọc count đúng ngữ nghĩa. Không cộng trực tiếp các giá trị rate rồi gọi kết quả là số request.

Counter delta là số tăng trong từng khoảng xuất. Không lấy điểm delta sau trừ điểm delta trước. Với một nguồn cumulative, việc tính chênh lệch cần xét reset; hai phép đọc khác nhau này không được trộn.

Khi metric nhiều hơn 35, lần lượt kiểm tra:

- Cửa sổ còn chứa warm-up hoặc traffic ngoài lượt chạy.
- Handler được gọi lại do retry.
- Có hai instance cùng nhận tải.
- Có SDK hoặc nhánh pipeline gửi trùng.
- Tổng truy vấn cộng nhầm cả metric nghiệp vụ và metric HTTP tự động.

Khi metric ít hơn 35, kiểm tra dữ liệu đến trễ, lỗi export, cumulative bị từ chối, lọc thiếu series, cửa sổ cắt điểm delta hoặc process dừng trước lần xuất cuối.

Không kết luận “gửi trùng luôn làm số tăng gấp đôi”. Hành vi backend còn phụ thuộc danh tính series và timestamp. Cần chứng minh đường gửi và nội dung điểm dữ liệu, không suy ngược duy nhất từ một tỷ lệ trên dashboard.

## 10. Đối chiếu traces và độ trễ

Trong khoảng T0–T1 đã mở rộng thích hợp, tìm service/env của lab và mở các trace cho cả ba mode. Với từng mẫu, kiểm tra:

1. Có server span cho request HTTP khi framework instrumentation được hỗ trợ.
2. Có span lab.work dưới context của request đó.
3. lab.mode đúng với lời gọi.
4. Request error có lỗi được đánh dấu trên span nghiệp vụ; HTTP server span phản ánh status 503.
5. Span slow dài hơn normal, với khoảng chờ khoảng 250 ms trong hành vi thử.
6. Timestamp và version phù hợp với lượt chạy.

Độ trễ HTTP gồm cả thời gian ngoài span nghiệp vụ, chẳng hạn xử lý framework và ghi phản hồi. Không yêu cầu thời lượng server span bằng chính xác 250 ms. Với chỉ 35 request, percentile là bằng chứng minh họa; kết luận tối ưu hiệu năng cần lượt tải lớn hơn và điều kiện ổn định hơn.

Nếu 35 request đều tạo một span lab.work ở Collector, có thể dùng 35 span này làm đối chiếu ở điểm thu thập. Tổng số span trên mọi operation có thể lớn hơn nhiều vì một request có server span và các child span khác.

Tại backend, khả năng tìm lại toàn bộ span còn phụ thuộc lấy mẫu, ingest, indexing, retention và chế độ truy vấn. Ghi rõ đang xem dữ liệu nào. Không dùng số span tìm được trong một tập đã giảm mẫu để khẳng định counter nguồn sai.

Nếu có head sampling trước Collector, connector phía sau chỉ có thể tính từ những span Collector nhận được. Nếu thêm tail sampling, ghi vị trí của bước đó trong sơ đồ và đối chiếu trước/sau riêng. Không gọi tỷ lệ trace còn lại là tỷ lệ lỗi thực của hệ thống.

Đối với context, có trace ID giống nhau chưa đủ. Parent span ID phải trỏ đúng span cha và quan hệ thời gian phải hợp lý. Một span nghiệp vụ rời khỏi server span thường gợi ý scope/context bị mất hoặc một SDK khác đang phát dữ liệu.

## 11. Đối chiếu logs và liên kết với trace

Lọc log của service/env/version trong cùng khoảng thời gian, rồi chỉ đếm thông điệp “lab.work completed”. Không đếm mọi log của Spring Boot, access log, agent hoặc Collector.

Mục tiêu của mã mẫu là 35 log hoàn tất: 30 success và 5 error. Điều này chỉ đạt ở Datadog khi log bridge, pipeline, bộ lọc và chính sách lưu giữ cho phép lưu toàn bộ tập nhỏ của lab.

Chọn một log success và một log error:

- Nội dung và timestamp phù hợp với request.
- Resource cho ra service/env/version đúng.
- Trace ID và span ID tồn tại trong trường context mà đường OTLP sử dụng.
- Thao tác mở trace từ log dẫn đến đúng trace, đúng span nghiệp vụ hoặc context liên quan.
- Từ trace, bộ lọc log liên quan tìm được sự kiện cùng request nếu tính năng và dữ liệu hỗ trợ.

Một chuỗi trace ID trong message chưa chứng minh correlation đã hoạt động. Nếu không có liên kết, so sánh record OTLP ở Collector với trường backend nhận được. Không tự chuyển ID thành số dấu phẩy động hoặc cắt bớt ký tự để làm khớp hình thức hiển thị.

Nếu log hoàn tất xuất hiện hai bản nhưng custom counter vẫn đúng 35, kiểm tra ứng dụng có vừa gửi OTLP logs vừa bị một Agent tail stdout/file hay không. Hai bản có thể có tag hoặc pipeline khác nhau. Xác định và giữ đúng một đường cho loại log này.

Nếu log không có TraceId/SpanId ngay tại Collector, sửa điểm tạo log hoặc bridge/context trước. Một remapper ở backend không thể khôi phục context chưa từng được ghi.

Nếu Collector có đủ 35 log mà truy vấn chỉ có 30, kiểm tra bộ lọc severity, exclusion, indexing, retention, timezone và quyền truy cập. Chỉ đếm log đã index không nhất thiết đại diện mọi log được intake tiếp nhận.

## 12. Lập bảng bằng chứng ba điểm

Hoàn thành một bảng theo số đo thực tế, không điền “PASS” từ cấu hình dự định:

| Điều cần chứng minh | Ứng dụng/client | Collector | Datadog |
|---|---|---|---|
| Request đã chạy | 30 HTTP 200; 5 HTTP 503 | Không dùng tổng span để suy số request | Mẫu trace phản ánh đúng các mode |
| Counter hoàn tất | Mã tăng một lần mỗi request hợp lệ | Tổng delta success=30, error=5 | Tổng theo đúng cửa sổ và series tương ứng |
| Log hoàn tất | 35 lần gọi logger trong handler | 35 record phù hợp nếu bridge không lọc | Số log và phạm vi truy vấn được giải thích |
| Danh tính | Ba resource cấu hình | Ba resource trong payload | service/env/version cùng giá trị |
| Context | Log nằm trong scope lab.work | TraceId/SpanId và parent đúng | Mở được liên kết phù hợp |
| Pipeline | Một SDK, một đích OTLP | Một nhánh gửi Datadog cho mỗi tín hiệu | Không có bản sao do đường thu khác |
| Độ trễ | Slow có chờ chủ đích | Duration tương ứng | Phân biệt được normal với slow |

Nếu có sai lệch, thêm ba cột: giá trị đo, giả thuyết và bằng chứng bác bỏ/xác nhận. Ví dụ “log ít vì sampling” chưa đủ; cần chỉ ra bước sampling nào, đầu vào nào và số lượng tại hai phía.

Chỉ kết luận theo phạm vi có bằng chứng. Ví dụ hợp lệ: “Custom counter của một instance đối chiếu đúng 35 request trong lượt thử; một log error liên kết được đến span lab.work; chưa xác minh toàn bộ trace retention.” Kết luận này hữu ích hơn câu “OpenTelemetry đã hoạt động” không có điều kiện.

## 13. Thử một sai lệch có kiểm soát rồi phục hồi

Chọn một tình huống trong môi trường lab. Mỗi lần chỉ đổi một yếu tố, ghi trạng thái trước, chạy một lượt nhỏ, sửa về cấu hình tốt rồi chạy lại.

| Tình huống | Dấu hiệu dự kiến | Điểm phân biệt nguyên nhân |
|---|---|---|
| App trỏ nhầm cổng/giao thức | Một hoặc nhiều tín hiệu không đến Collector | Exporter app lỗi, receiver không có dữ liệu tương ứng |
| env của một nguồn khác lab | Dữ liệu vẫn đến nhưng truy vấn thiếu | Resource tại Collector khác bộ lọc backend |
| Logback bridge không hoạt động | App có console log, Collector không có OTel log record | Chưa phải lỗi index Datadog |
| Metric nguồn còn cumulative | Trace/log có thể đúng, metric lỗi | Temporality và lỗi phản hồi metrics |
| Lọc nhầm version | Dữ liệu nằm ở bản khác | Tra rộng có kiểm soát rồi so resource |
| Hai đường thu cùng log | Log nhiều hơn counter/traffic | Truy nguyên nguồn OTLP và nguồn tail |

Không tạo lỗi mạng diện rộng hay đổi API key thật để diễn tập. Có thể kiểm tra giả thuyết bằng cách đọc cấu hình và mẫu payload trước; chỉ sửa một endpoint lab khi đã có cách phục hồi.

Sau khi khôi phục, phải thấy dữ liệu của lượt mới, không chỉ thấy dữ liệu cũ còn trong một cửa sổ rộng. Ghi mốc thời gian mới và kiểm tra pipeline không còn lỗi liên tục.

## 14. Nếu cần so sánh với một tích hợp Datadog đã có

Có thể muốn biết dịch vụ dùng upstream OTel cho kết quả khác bản đang dùng Datadog SDK như thế nào. Thực hiện tuần tự trên cùng môi trường ổn định, hoặc dùng hai process tách biệt có version/instance phân biệt rõ. Không bật hai SDK trong cùng process để “so trực tiếp”.

Giữ giống nhau ở các yếu tố kiểm soát:

- Cùng commit hành vi nghiệp vụ và cùng 35 request.
- Cùng tài nguyên, trạng thái warm-up và điều kiện phụ thuộc.
- Cùng ý nghĩa của success/error và phạm vi tính latency.
- Cùng khoảng thời gian quan sát hoàn chỉnh sau khi drain.
- Ghi riêng sampling, pipeline, retention và chính sách log.

So sánh ngữ nghĩa trước: 35 lần hoàn tất có được tính đủ không, lỗi có gắn đúng hoạt động không, context có xuyên được lời gọi cần theo dõi không. Sau đó mới so tên operation, resource name, metric name, số child span và trường log.

Hai SDK có thể tạo tập span hoặc metadata khác nhau. Bảng đối chiếu cần phân biệt “khác mô hình instrumentation” với “mất dữ liệu”. Không yêu cầu mọi tên metric, số span và thuộc tính giống từng byte.

Với một tính năng sản phẩm như profiling, bảo mật runtime hoặc một phép phân tích đặc thù, chỉ đánh dấu có hỗ trợ sau khi kiểm tra đường thu thập và tài liệu của chính tính năng đó. Việc gửi OTLP ba tín hiệu không tự chứng minh các khả năng này.

## 15. Ghi nhận chi phí và kết thúc lab

Sau lượt thử, ghi ít nhất:

| Nhóm | Điều cần quan sát |
|---|---|
| Ứng dụng | CPU, bộ nhớ, latency và lỗi khi bật agent |
| Collector | CPU/RSS, queue, lỗi export và lượng dữ liệu |
| Metrics | Số metric phát sinh, số tổ hợp tags thực tế |
| Logs | Số record và dung lượng, nguồn nào gửi nhiều |
| Traces | Lượng span mỗi request và quyết định sampling |
| Chẩn đoán | Debug exporter đã được tắt, payload mẫu đã được lược |

Không quy chi phí chỉ từ số request. Một request có thể tạo nhiều span và log; một resource attribute mới có thể nhân số series của nhiều metric. Bài chọn bộ giá trị nhỏ để người học thấy mối quan hệ này trước khi mở rộng.

Dừng bộ sinh tải, đợi dữ liệu cần thiết được xuất, tắt debug exporter và dừng các process lab theo cách có shutdown bình thường. Gỡ endpoint gây lỗi hoặc giữ nó chỉ trong profile lab. Thu hồi secret tạm theo quy trình của môi trường; không xóa dữ liệu hoặc cấu hình của các dịch vụ khác.

Biên bản hoàn tất nên chứa phiên bản artifact, sơ đồ đường gửi, cấu hình đã lược secret, mốc thời gian lượt chạy, kết quả bảng ba điểm và các giới hạn chưa xác minh. Tài liệu này giúp người khác tái lập phép đối chiếu mà không cần biết mật khẩu hay đọc lại toàn bộ log.

## 16. Tiêu chí nghiệm thu bài thực hành

Bài thực hành đạt khi người học trình bày được bằng chứng cho các mục sau:

1. Một process ứng dụng dùng một SDK và một đường gửi mỗi tín hiệu về Datadog.
2. Collector nhận đủ ba loại tín hiệu của dịch vụ; lỗi export nếu có đã được giải thích.
3. service, env và version thống nhất giữa payload nguồn và dữ liệu backend.
4. Counter hợp lệ có temporality đúng, tổng success=30 và error=5 trong cửa sổ đối chiếu đầy đủ.
5. Có trace normal, slow và error với span lab.work, quan hệ parent hợp lý và độ trễ giải thích được.
6. Có log phát trong active span, context tới Collector và ít nhất một liên kết log–trace được xác minh ở backend.
7. Sai lệch do sampling, query, index hoặc dữ liệu đến trễ được phân biệt với mất dữ liệu ở đầu nguồn.
8. Một tình huống sai lệch có kiểm soát đã được khoanh vùng và phục hồi.
9. Các giới hạn về APM RED metrics, hạ tầng, tính năng bổ sung và chi phí được ghi rõ.
10. Không còn debug exporter hoặc endpoint lỗi mở ngoài phạm vi lab.

Nếu một mục chưa đạt, giữ nguyên kết quả đo và ghi việc cần làm tiếp. Không sửa số đếm, nới cửa sổ không kiểm soát hoặc bỏ một nguồn dữ liệu để tạo ra một kết quả “đẹp”. Giá trị của bài nằm ở khả năng giải thích đường đi của từng tín hiệu và kiểm chứng kết quả bằng dữ liệu.
