# Tương quan Logback hoặc Log4j2 với trace

Một log lỗi thường cho biết ứng dụng đã gặp chuyện gì; trace cho biết lỗi nằm trong lần thực thi nào và liên quan đến những service nào. Trong ứng dụng Java, nối đúng hai tín hiệu giúp người trực đi từ một request chậm tới các log của chính request đó, thay vì dò nhiều dòng có thời gian gần nhau.

Bài học thuộc chương **Java và Spring Boot** của module Datadog, tập trung vào hai lựa chọn logging: **Logback** hoặc **Log4j2**. Bạn sẽ kiểm tra đường đi từ active span, MDC/ThreadContext, log output đến trường Trace ID trong Datadog, sau đó xác nhận liên kết bằng dữ liệu lab.

Mục tiêu là tạo bằng chứng correlation đúng. Bật một cờ cấu hình hoặc nhìn thấy một chuỗi số trong console mới chỉ hoàn thành một phần của đường đi này.

## 1. Những điều kiện để một log nối được với trace

Đường dữ liệu có thể hình dung như sau:

```text
Request đã được instrument
       |
       v
Span đang active khi ứng dụng ghi log
       |
       v
Tracer cung cấp trace/span correlation context
       |
       v
Log event + layout/encoder xuất định danh
       |
       v
Agent/collector gửi log
       |
       v
Datadog parse và nhận diện Trace ID
       |
       v
Tìm log của trace / mở trace từ log
```

Datadog Java tracer hỗ trợ automatic correlation injection với Logback/SLF4J và Log4j2. Log collection vẫn phải được cấu hình riêng. Nếu dùng parser tùy chỉnh, trace ID và span ID cần được giữ dưới dạng chuỗi. [Nguồn: Correlating Java Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/).

Một phép nối cần phân biệt ba khái niệm:

| Khái niệm | Vai trò |
| --- | --- |
| Trace ID | Nhận diện distributed trace của lần thực thi |
| Span ID | Nhận diện bước xử lý đang active lúc ghi log |
| Service, env, version | Khoanh ứng dụng, môi trường và bản phát hành |

Nhiều log trong cùng request có thể có cùng Trace ID. Span ID có thể thay đổi khi ứng dụng ghi log ở những span con khác nhau. Vì vậy, không yêu cầu mọi log của một trace phải có cùng Span ID.

Một trace ID hợp lệ trong log cũng chưa bảo đảm trace đang còn sẵn để xem. Ingestion, sampling và retention của dữ liệu đích cần được kiểm tra riêng.

## 2. Chọn một logging backend thực sự đang chạy

SLF4J là API logging; Logback hoặc Log4j2 có thể là backend xử lý event. File cấu hình chỉ có tác dụng nếu backend và cấu hình tương ứng thực sự được ứng dụng nạp.

Spring Boot thường đưa Logback vào qua logging starter. Khi muốn dùng Log4j2, cần chọn starter tương ứng và xử lý dependency của logging starter mặc định theo hướng dẫn Boot, thay vì thêm cả hai backend rồi chờ ứng dụng tự chọn đúng. [Nguồn: Spring Boot Logging](https://docs.spring.io/spring-boot/how-to/logging.html).

Bài học có hai nhánh:

| Nhánh | Cấu hình ứng dụng minh họa | Thành phần JSON |
| --- | --- | --- |
| Logback | `logback-spring.xml` | LogstashEncoder |
| Log4j2 | `log4j2-spring.xml` và JSON event template | JsonTemplateLayout |

Chọn một nhánh cho mỗi lần thử. Không cần chuyển logger của dự án chỉ để có correlation nếu logger hiện tại đã được hỗ trợ.

Trước khi sửa layout, ghi lại phiên bản Spring Boot, logger, tracer và encoder/layout. Các thư viện cần tương thích với nhau; không sao chép số phiên bản cũ từ một ví dụ rồi coi đó là bộ dependency phù hợp cho dự án.

## 3. Chuẩn bị tracing và log injection rõ ràng

Ví dụ lab dùng service `orders-api`, environment `lab`, version `lesson-18-007`. Giả định Agent đã tiếp nhận APM và bạn đã có `dd-java-agent.jar` phù hợp.

Một lệnh JVM minh họa cho PowerShell:

```powershell
java "-javaagent:C:/observability/dd-java-agent.jar" "-Ddd.service=orders-api" "-Ddd.env=lab" "-Ddd.version=lesson-18-007" "-Ddd.logs.injection=true" "-Ddd.trace.agent.url=http://127.0.0.1:8126" -jar C:/lab/orders-api.jar
```

Thay đường dẫn và Agent URL bằng giá trị thực tế. Các tùy chọn JVM đứng trước `-jar`. Trong container, địa chỉ loopback phải được hiểu trong network namespace của container đang chạy.

`DD_LOGS_INJECTION` hoặc system property `dd.logs.injection` điều khiển việc injection định danh correlation. Ví dụ đặt tường minh để trạng thái của bài lab dễ kiểm tra. [Nguồn: Java SDK logging configuration](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Cờ này không thay appender, không tự làm mọi dòng console trở thành JSON và không thay cấu hình collection của Agent. Hãy xác nhận request tạo được trace trước, rồi kiểm tra log output trong chính request đó.

Không cần thêm custom span cho mỗi câu log. Một event nằm trong active span của request đã có thể sử dụng context phù hợp.

## 4. Dùng pattern để kiểm tra nhanh ở Logback

Nếu cần nhìn trực tiếp các trường correlation trong môi trường lab, một pattern Logback có thể dùng:

```xml
<configuration>
    <appender name="LAB_CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%date{ISO8601} %-5level [%thread] trace_id=%X{dd.trace_id} span_id=%X{dd.span_id} %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="LAB_CONSOLE"/>
    </root>
</configuration>
```

`%X{...}` đọc giá trị trong MDC khi layout định dạng log event. [Nguồn: Logback layouts](https://logback.qos.ch/manual/layouts.html).

Pattern này giúp kiểm tra tại nguồn: log có định danh hay không? Nó chưa định nghĩa cách Datadog parse log thành các trường correlation. Nếu format hiện tại là raw text, cần integration/parser nhận diện đúng định dạng và remap ID nếu cần.

Cũng không ghép JSON bằng một pattern như `{"message":"%msg"}` rồi mặc nhiên coi đó là JSON hợp lệ. Dấu nháy, xuống dòng và stack trace có thể làm kết quả sai nếu không được encoder xử lý.

Khi đã xác nhận tại nguồn, bài lab chuyển sang structured JSON để kiểm tra đường collection và parsing rõ ràng hơn.

## 5. Nhánh Logback: xuất JSON cùng các MDC fields cần thiết

Trong ứng dụng dùng Logback, thêm dependency `net.logstash.logback:logstash-logback-encoder` ở phiên bản tương thích với Logback/JDK của dự án. Ví dụ cấu hình sau dùng file để Agent tail; thư mục phải tồn tại và tài khoản ứng dụng có quyền ghi.

Đặt cấu hình dự kiến trong `logback-spring.xml` của ứng dụng:

```xml
<configuration>
    <appender name="CORRELATED_FILE"
              class="ch.qos.logback.core.FileAppender">
        <file>C:/lab/logs/orders.json</file>
        <append>true</append>

        <encoder class="net.logstash.logback.encoder.LogstashEncoder">
            <includeMdcKeyName>dd.trace_id</includeMdcKeyName>
            <includeMdcKeyName>dd.span_id</includeMdcKeyName>
            <includeMdcKeyName>lab_case</includeMdcKeyName>
            <includeMdcKeyName>lab_run_id</includeMdcKeyName>
            <customFields>{"service":"orders-api","env":"lab","version":"lesson-18-007"}</customFields>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CORRELATED_FILE"/>
    </root>
</configuration>
```

LogstashEncoder hỗ trợ xuất MDC fields và cho phép chọn key cần giữ. Khi có danh sách include, các MDC fields khác không tự được thêm vào danh sách đó. Mặc định các MDC values được ghi dưới dạng text. [Nguồn: Logstash Logback Encoder — MDC fields](https://github.com/logfellow/logstash-logback-encoder#mdc-fields).

Ở đây, service/env/version là giá trị lab cố định để ví dụ dễ đối chiếu. Khi triển khai thật, cần gắn chúng với cấu hình phát hành của ứng dụng, tránh để log ghi một version cũ trong khi tracer đã dùng version mới.

Không dùng một MDC value writer chuyển trace ID thành kiểu số. Định danh không phải đại lượng để cộng, làm tròn hoặc sắp xếp theo giá trị số.

Nếu dự án đã có structured encoder khác, trước hết xem JSON thực tế của nó. Bạn có thể chỉ cần giữ các MDC fields đúng, thay vì thay toàn bộ hệ thống logging.

## 6. Nhánh Log4j2: dùng JSON Template Layout

Với ứng dụng dùng Log4j2, bảo đảm logging backend được chọn đúng và có module `org.apache.logging.log4j:log4j-layout-template-json` tương thích với Log4j2 đang dùng.

Ví dụ `log4j2-spring.xml`:

```xml
<Configuration>
    <Appenders>
        <File name="CORRELATED_FILE"
              fileName="C:/lab/logs/orders.json"
              append="true">
            <JsonTemplateLayout
                eventTemplateUri="classpath:correlated-event.json"/>
        </File>
    </Appenders>

    <Loggers>
        <Root level="INFO">
            <AppenderRef ref="CORRELATED_FILE"/>
        </Root>
    </Loggers>
</Configuration>
```

Trong resources của ứng dụng, event template `correlated-event.json` có thể mô tả rõ từng trường:

```json
{
  "timestamp": {
    "$resolver": "timestamp",
    "pattern": {
      "format": "yyyy-MM-dd'T'HH:mm:ss.SSSXXX",
      "timeZone": "UTC"
    }
  },
  "status": {
    "$resolver": "level",
    "field": "name"
  },
  "message": {
    "$resolver": "message",
    "stringified": true
  },
  "service": "orders-api",
  "env": "lab",
  "version": "lesson-18-007",
  "dd.trace_id": {
    "$resolver": "mdc",
    "key": "dd.trace_id",
    "stringified": true
  },
  "dd.span_id": {
    "$resolver": "mdc",
    "key": "dd.span_id",
    "stringified": true
  },
  "lab_case": {
    "$resolver": "mdc",
    "key": "lab_case"
  },
  "lab_run_id": {
    "$resolver": "mdc",
    "key": "lab_run_id"
  },
  "stack_trace": {
    "$resolver": "exception",
    "field": "stackTrace",
    "stackTrace": {
      "stringified": true
    }
  }
}
```

JsonTemplateLayout có resolver cho message, level, exception và MDC; `mdc` lấy dữ liệu từ Thread Context Map. Template cho phép quyết định vị trí và cách biểu diễn giá trị trong JSON. [Nguồn: Apache Log4j JSON Template Layout](https://logging.apache.org/log4j/2.x/manual/json-template-layout.html).

Sau khi ứng dụng chạy, kiểm tra JSON thực tế. Nếu không có active span, resolver không tạo ra một định danh trace hợp lệ chỉ vì key đã có trong template.

Ví dụ này giữ định danh ở vị trí rõ ràng. Nếu bạn bọc toàn bộ context trong một object như `contextMap`, đường dẫn attribute sau parse có thể khác; phần cấu hình nhận diện Trace ID phải xét đúng đường dẫn đó.

## 7. Gửi log bằng một đường collection xác định

Hai nhánh JSON phía trên đều ghi file lab `C:/lab/logs/orders.json`. Trên Agent, cần bật log collection, rồi cấu hình tail đúng file.

Ví dụ cấu hình tổng thể của Agent cần có:

```yaml
logs_enabled: true
```

Ví dụ phần collection của integration riêng:

```yaml
logs:
  - type: file
    path: "C:/lab/logs/orders.json"
    service: orders-api
    source: java
    tags:
      - env:lab
      - version:lesson-18-007
```

Đây là các đoạn cấu hình ở hai cấp khác nhau; không đặt `logs_enabled` như một phần tử trong danh sách `logs`.

Datadog hướng dẫn thu thập Java logs bằng Agent tail file và dùng JSON để giữ stack trace trong cùng log event, đồng thời trích xuất các attributes. [Nguồn: Java Log Collection](https://docs.datadoghq.com/logs/log_collection/java/).

Trong môi trường container đã thu stdout, có thể chọn console JSON và collection theo container thay cho file. Hãy xác định một đường đi của từng log event, tránh thu cùng log qua cả stdout và file mà không chủ ý.

Khi có log tại file nhưng chưa thấy trong Datadog, kiểm tra path từ góc nhìn Agent, quyền đọc, trạng thái log collection và nơi dữ liệu được gửi. Chưa cần chỉnh trace injection nếu log chưa tới intake.

## 8. Tạo log bên trong request đã được instrument

Đoạn controller sau dùng SLF4J nên có thể dùng trong một trong hai nhánh backend logging đã chọn. Thêm vào ứng dụng Spring Boot web đã có tracing:

```java
import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CorrelationLabController {

    private static final Logger LOG =
            LoggerFactory.getLogger(CorrelationLabController.class);

    @GetMapping("/lab/log-correlation/{id}")
    public ResponseEntity<Map<String, String>> lookup(
            @PathVariable("id") String id,
            @RequestParam(name = "run", defaultValue = "run-a") String run,
            @RequestParam(name = "fail", defaultValue = "false") boolean fail) {

        String previousCase = MDC.get("lab_case");
        String previousRun = MDC.get("lab_run_id");

        MDC.put("lab_case", "java-spring-boot-007");
        MDC.put("lab_run_id", run);

        try {
            LOG.info("Lookup started id={}", id);

            if (fail) {
                IllegalStateException simulated =
                        new IllegalStateException("Simulated lookup failure");
                LOG.error("Lookup failed id={}", id, simulated);
                return ResponseEntity.status(503)
                        .body(Map.of("state", "failed"));
            }

            LOG.info("Lookup completed id={}", id);
            return ResponseEntity.ok(Map.of("state", "ready"));

        } finally {
            restore("lab_case", previousCase);
            restore("lab_run_id", previousRun);
        }
    }

    private static void restore(String key, String previous) {
        if (previous == null) {
            MDC.remove(key);
        } else {
            MDC.put(key, previous);
        }
    }
}
```

Code chỉ quản lý hai MDC keys của bài lab. Nó không tự ghi đè `dd.trace_id`, không xóa toàn bộ MDC và không tạo trace ID riêng.

Việc khôi phục giá trị cũ giúp scope này không để lại nhãn cho request tiếp theo trên thread được tái sử dụng. Với những MDC keys khác của ứng dụng hoặc tracer, trách nhiệm quản lý thuộc về thành phần đã tạo chúng. [Nguồn: Logback MDC](https://logback.qos.ch/manual/mdc.html).

Gửi một request thành công và một request lỗi:

```powershell
curl.exe -i "http://127.0.0.1:8080/lab/log-correlation/42?run=run-a&fail=false"
```

```powershell
curl.exe -i "http://127.0.0.1:8080/lab/log-correlation/43?run=run-b&fail=true"
```

ID và mã run trong bài là dữ liệu thử nghiệm. Khi dùng nhãn nghiệp vụ thật, chỉ ghi thông tin cần thiết cho điều tra.

## 9. Kiểm tra output trước khi kiểm tra giao diện

Mở một log event thực tế của run-a. Kỳ vọng cần xác nhận:

| Thành phần | Kiểm tra |
| --- | --- |
| Event JSON | Mỗi event là JSON hợp lệ, không mất nội dung message |
| Trace ID | Có định danh do tracer tạo, giữ dưới dạng chuỗi |
| Span ID | Phản ánh active span ở lúc ghi log |
| Lab fields | Đúng `lab_case` và `lab_run_id` |
| Service/env/version | Khớp ứng dụng đang tạo trace |
| Timestamp | Phản ánh thời điểm ghi log với timezone rõ ràng |
| Stack trace | Nằm trong event lỗi và giữ được nội dung cần thiết |

Một output minh họa về cấu trúc:

```json
{
  "message": "Lookup completed id=42",
  "service": "orders-api",
  "env": "lab",
  "version": "lesson-18-007",
  "dd.trace_id": "<TRACE_ID_DO_TRACER_TAO>",
  "dd.span_id": "<SPAN_ID_DANG_ACTIVE>",
  "lab_case": "java-spring-boot-007",
  "lab_run_id": "run-a"
}
```

Các placeholder không phải định danh có thể mở trace. Hãy dùng dữ liệu do ứng dụng thực sự tạo để kiểm chứng.

Không chuyển ID sang `long`, `double` hoặc số JavaScript để chuẩn hóa. Cũng không tự cắt một trace ID chỉ vì muốn nó có cùng độ dài với ví dụ khác. Định dạng và độ dài có thể phụ thuộc tracer/propagation; hãy để các thành phần hỗ trợ xử lý chúng và giữ nguyên chuỗi từ nguồn.

Nếu output đã mất ID, việc thêm remapper ở Datadog không thể suy ra ID đúng của request.

## 10. Parse đúng trường rồi mới xét correlation

Một JSON log có `dd.trace_id` cần được Datadog nhận diện thành Trace ID dành cho correlation. Với đường JSON chuẩn, reserved attribute mapping có thể xử lý tự động; nếu format hoặc vị trí khác, cần kiểm tra cấu hình nhận diện thực tế. [Nguồn: Correlated Logs Not Showing Up in the Trace ID Panel](https://docs.datadoghq.com/tracing/troubleshooting/correlated-logs-not-showing-up-in-the-trace-id-panel/).

So sánh ba cấu trúc giả định:

| Output sau parse | Điều cần kiểm tra |
| --- | --- |
| `dd.trace_id` | Có được nhận diện bởi reserved mapping không? |
| `contextMap.dd.trace_id` | Mapping có xét đường dẫn lồng nhau này không? |
| `application.trace` | Có parser/remapper cho trường tùy chỉnh không? |

Nếu custom parser trích ID vào `application.trace`, một Trace Remapper có thể dùng trường này làm nguồn. Biểu diễn processor dự kiến:

```json
{
  "type": "trace-id-remapper",
  "name": "Correlation from application trace",
  "is_enabled": true,
  "sources": ["application.trace"]
}
```

Đây là ví dụ cấu hình, không phải lời gọi API. Trace Remapper chỉ định attribute chứa trace ID liên quan tới log; nó không tạo mới một trace. [Nguồn: Trace Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/trace_remapper/).

Chỉ thêm processor khi đã xác định cần thiết. Nếu pipeline đang nhận diện đúng `dd.trace_id`, việc thêm nhiều remapper hoặc đổi schema có thể làm quy trình khó kiểm tra hơn.

Với raw text, cần parse ID ra thành chuỗi trước, rồi mới remap. Kiểm tra parser trên log thật, bao gồm event lỗi có exception, thay vì chỉ thử một dòng thành công đơn giản.

## 11. Xác minh từ log tới trace và từ trace tới log

Trong Log Explorer, bắt đầu bằng phạm vi lab:

```text
service:orders-api env:lab @lab_case:java-spring-boot-007 @lab_run_id:run-a
```

Mở một event và xem Trace ID được Datadog nhận diện. Dùng chức năng liên kết để mở trace, rồi xác nhận:

- Resource đúng endpoint vừa gọi.
- Service và environment đúng ứng dụng.
- Mốc thời gian khớp request đã gửi.
- Log vừa chọn thuộc đúng trace đó.

Sau đó đi theo chiều ngược lại: mở Logs trong trace panel và chọn chế độ correlation theo **Trace ID**.

Panel cũng có thể hiển thị logs theo host, container hoặc pod trong khoảng thời gian của trace. Những log đó cung cấp bối cảnh hạ tầng, nhưng không tự chứng minh cùng một lần thực thi. [Nguồn: các chế độ Logs của trace panel](https://docs.datadoghq.com/tracing/troubleshooting/correlated-logs-not-showing-up-in-the-trace-id-panel/#overview).

Làm tương tự với run-b. Kiểm tra log lỗi cùng exception nằm trong trace của request lỗi, và log run-a không bị gắn nhầm sang run-b.

Một bằng chứng hoàn chỉnh nên lưu log event, Trace ID, route, mã run, thời gian và đường collection. Một ảnh console có ID không đủ xác nhận toàn bộ chuỗi đã hoạt động.

## 12. Thread Context và công việc bất đồng bộ

Log4j2 Thread Context hỗ trợ map và stack gắn thông tin với thread. Các giá trị tự thêm cần được dọn đúng scope; Log4j2 có `CloseableThreadContext` để hỗ trợ việc này. [Nguồn: Apache Log4j Thread Context](https://logging.apache.org/log4j/2.x/manual/thread-context.html).

Tuy nhiên, sao chép MDC hoặc ThreadContext sang một task mới không đồng nghĩa đã truyền active tracing context. Đó là hai trách nhiệm cần phân biệt:

| Trách nhiệm | Kết quả |
| --- | --- |
| Truyền tracing context | Span của công việc có quan hệ đúng trong trace |
| Truyền logging context tùy chỉnh | Log có các nhãn ứng dụng mong muốn |
| Xuất logging context | Layout thực sự ghi các trường ra output |

Với executor, scheduler hoặc reactive pipeline, hãy kiểm tra integration và active context ở vị trí log được ghi. Một log lúc tạo task và một log lúc task thực thi có thể nằm ở những thời điểm và scope khác nhau.

Không sửa một khoảng trống context bằng cách giữ Trace ID của request trước trong một biến static hoặc MDC sống quá lâu. Cách đó có thể tạo liên kết sai, nghiêm trọng hơn việc không có liên kết.

Nếu cần manual injection vì đường logging riêng chưa được hỗ trợ, lấy ID từ tracing API của context đang active, quản lý scope và khôi phục giá trị sau khi dùng. Nếu không có span active, không tạo một ID giả để lấp chỗ trống. Bài lab ưu tiên automatic injection để giảm các điểm quản lý thủ công.

## 13. Có ID nhưng trace thiếu, hoặc trace có nhưng logs thiếu

Datadog mô tả trường hợp log có Trace ID nhưng trace không sẵn do trace không được ingest hoặc không được retain. Việc này có thể xảy ra dù injection đúng. Logs cũng có cơ chế exclusion/quota riêng. [Nguồn: Log has a trace ID but the associated trace is missing](https://docs.datadoghq.com/logs/troubleshooting/#log-has-a-trace-id-but-the-associated-trace-is-missing).

Phân biệt các tình huống:

| Quan sát | Bước kiểm tra tiếp theo |
| --- | --- |
| Log nguồn không có ID | Active span, injection, logger thực tế, layout |
| Nguồn có ID, log Datadog thiếu ID | Collector, parsing, đổi schema hoặc xử lý field |
| Datadog nhận diện ID, trace không mở được | Ingestion/retention APM, thời gian và quyền xem |
| Trace có, log không xuất hiện | Collection, log level, index, exclusion, quota và time range |
| Log của request khác xuất hiện | Context leakage hoặc đang xem theo host/time |

Nếu thiếu logs chỉ ở một khoảng thời gian, kiểm tra cả timestamp và quyền truy cập. Log bị đặt lệch timezone có thể nằm ngoài cửa sổ đang xem; quota hoặc restriction query cũng có thể làm dữ liệu không xuất hiện với người điều tra. [Nguồn: Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/).

Đừng tăng mọi mức logging hoặc sampling trước khi biết tầng nào mất dữ liệu. Một thay đổi nhỏ có giả thuyết rõ sẽ giúp xác định nguyên nhân nhanh hơn và tránh tạo thêm lượng log khó đọc.

## 14. Bài thực hành có các kiểm tra đối chứng

Thực hiện trong môi trường lab được phép thay đổi. Chọn Logback hoặc Log4j2, giữ cấu hình tracing và endpoint như phần trước.

### Bước 1 — Ghi trạng thái ban đầu

Lưu logger/backend, phiên bản tracer, cấu hình injection, format output, đường collection và mapping Trace ID đang dùng.

Xác nhận một request tạo được trace. Nếu APM chưa nhận dữ liệu, giải quyết đường tracing trước khi dùng correlation làm tiêu chí thành công.

### Bước 2 — Tạo hai request có mã run khác nhau

Gửi run-a thành công và run-b lỗi. Ghi thời điểm, HTTP response và hai nhóm log ở nguồn.

Kỳ vọng: log của mỗi request có định danh phù hợp; các MDC keys của run-a không xuất hiện nhầm trong run-b. Không dùng thread name để suy rằng hai request phải cùng hoặc khác trace.

### Bước 3 — Xác nhận tại nguồn và sau parse

Đối chiếu JSON nguồn với event trong Datadog:

- Hai ID có giữ nguyên chuỗi không?
- Tên/path của trường có thay đổi không?
- Message và exception có còn cùng một event không?
- Service/env/version có khớp dữ liệu APM không?

Nếu không khớp, khoanh vùng từ collector tới pipeline thay vì sửa code controller.

### Bước 4 — Thử một lỗi layout trong lab

Trong một lần chạy riêng, cố ý dùng output không xuất trace/span fields, hoặc bỏ chúng khỏi danh sách include của encoder. Phát sinh request mới.

Quan sát rằng trace vẫn có thể tồn tại, trong khi log mới không có đủ định danh để nối. Khôi phục layout rồi thử lại bằng mã run mới.

Mục tiêu là chứng minh injection và serialization là những bước khác nhau. Không dùng dữ liệu cũ để kết luận cấu hình mới đã hiệu lực.

### Bước 5 — Kiểm tra log ngoài request context

Tạo hoặc quan sát một log khởi động không nằm trong request đã instrument. Không yêu cầu nó có Trace ID của một HTTP request.

Nếu log ngoài context lại mang ID của request trước, hãy ưu tiên điều tra scope và cleanup. Một trường trống hoặc không có định danh trong trường hợp không có active span không tự là lỗi.

### Bước 6 — Xác nhận hai chiều trong giao diện

Từ log mở đúng trace; từ trace chọn logs theo Trace ID và tìm được log đã dùng. Ghi một bảng kết quả:

| Run | Logger | ID ở nguồn | ID sau parse | Mở đúng trace | Log theo Trace ID | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| run-a | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Baseline |
| run-b | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Event lỗi |
| Lỗi layout | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Đối chứng |
| Sau khôi phục | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Xác nhận cuối |

Khôi phục cấu hình lab và dừng traffic thử sau khi hoàn tất. Không coi việc bật injection thành công là bằng chứng rằng mọi đường logging của ứng dụng đều đã được kiểm tra.

## 15. Tự đánh giá bằng một quy trình chẩn đoán ngắn

Khi nhận phản ánh “Logback hoặc Log4j2 không nối được trace”, hãy đi theo thứ tự:

1. Xác định logger/backend và config thực sự được nạp.
2. Tìm log của một request đã biết trong file/stdout.
3. Kiểm tra active context và định danh đã được xuất.
4. Đối chiếu event sau collection/parsing.
5. Xác nhận Datadog nhận diện đúng trường Trace ID.
6. Mở trace và kiểm tra dữ liệu đích còn sẵn.
7. Đi ngược từ trace tới logs bằng chế độ Trace ID.

Một kết luận tốt nêu rõ bước nào đã pass và bước nào chưa có bằng chứng. Ví dụ: “JSON nguồn có ID dạng chuỗi; pipeline chuyển nó sang path lồng nhau chưa nằm trong mapping” hữu ích hơn “MDC không hoạt động”.

Bạn đã hoàn thành mục tiêu của bài khi giải thích được cả ba trường hợp: log không xuất ID, log có ID nhưng chưa được nhận diện, và log đã nhận diện ID nhưng trace không còn sẵn. Khi các bước được tách rõ, correlation trở thành một đường điều tra có thể kiểm chứng trong vận hành Java và Spring Boot.