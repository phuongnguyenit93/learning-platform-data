# Áp dụng chính sách lấy mẫu và kiểm chứng dữ liệu được giữ

Lấy mẫu traces giúp kiểm soát lượng telemetry được lưu, nhưng chính sách phải giữ được các trace có giá trị chẩn đoán. Trong bài thực hành này, ta cấu hình một ứng dụng Java/Spring Boot tạo ba nhóm request: request bình thường, request lỗi và request chậm. Collector sẽ giữ mọi trace có lỗi, giữ trace có thời lượng vượt ngưỡng và chỉ giữ một tỷ lệ nhỏ của trace bình thường.

Bài thực hành cũng so sánh **head sampling** tại Java SDK với **tail sampling** tại Collector. Head sampling quyết định khi span được tạo; tail sampling chờ dữ liệu của trace rồi mới quyết định. Nếu SDK đã loại một trace trước khi export, Collector không thể khôi phục các span đó. Vì vậy, khi muốn tail sampling lựa chọn theo lỗi hoặc độ trễ, các ứng dụng tham gia phải gửi đủ spans đến Collector.

## 1. Mục tiêu và kết quả cần đạt

Sau bài thực hành, người học có thể:

- Phân biệt head sampling và tail sampling.
- Cấu hình ParentBased TraceIdRatio sampler trong Java SDK.
- Cấu hình tail_sampling processor với các policy lỗi, độ trễ và xác suất.
- Giải thích vì sao không thể giữ trace lỗi nếu head sampler đã loại nó.
- Tạo workload có kết quả biết trước để kiểm chứng dữ liệu được giữ.
- Đếm trace theo Trace ID, không nhầm số span với số trace.
- Nhận diện các nguyên nhân làm trace thiếu span hoặc bị quyết định sai.
- Điều chỉnh decision_wait, num_traces và routing khi triển khai nhiều Collector.

## 2. Kịch bản thực hành

Một dịch vụ checkout-service nhận request và có thể gọi các dịch vụ con. Ta tạo ba loại thao tác:

| Nhóm | Hành vi | Kỳ vọng với tail sampling |
| --- | --- | --- |
| Bình thường | Trả kết quả thành công nhanh | Chỉ giữ khoảng 10% |
| Lỗi | Đánh dấu span ERROR và trả HTTP 500 | Giữ 100% |
| Chậm | Thời lượng trace vượt 1.000 ms | Giữ 100% |

Các policy trong bài được kết hợp theo logic OR: trace được giữ nếu khớp ít nhất một policy. Trace bình thường không khớp hai policy đầu sẽ được xét bởi policy xác suất 10%.

Mục tiêu là kiểm chứng ba kết quả riêng biệt, không chỉ nhìn thấy một vài span trong backend:

1. Trace lỗi luôn có mặt sau khi sampling decision hoàn tất.
2. Trace chậm luôn có mặt sau khi sampling decision hoàn tất.
3. Trong một tập đủ lớn trace bình thường, tỷ lệ được giữ xấp xỉ 10%, không nhất thiết đúng chính xác 10%.

## 3. Phân biệt head sampling và tail sampling

| Tiêu chí | Head sampling | Tail sampling |
| --- | --- | --- |
| Thời điểm quyết định | Khi span bắt đầu | Sau khi Collector nhận đủ dữ liệu cần thiết hoặc hết thời gian chờ |
| Nơi thường cấu hình | Java SDK/Agent | OpenTelemetry Collector |
| Dữ liệu có thể dùng để quyết định | Context và thông tin có tại thời điểm tạo span | Status, duration, attributes và các span đã nhận |
| Tài nguyên ứng dụng | Giảm spans được ghi/export ngay từ đầu | Ứng dụng phải ghi/export các trace ứng viên |
| Giữ mọi lỗi | Không thể dựa vào lỗi phát sinh sau lúc sampler đã quyết định | Có thể giữ nếu Collector nhận được span thể hiện lỗi |
| Độ phức tạp | Thấp hơn | Cao hơn; cần bộ nhớ, thời gian chờ và routing theo Trace ID |

Head sampler thường không biết request sẽ lỗi hay mất bao lâu trong tương lai. Nó quyết định khi span được tạo, trước khi phần lớn xử lý hoàn tất.

Tail sampler có thể quan sát trạng thái và thời lượng của trace sau khi nhận spans. Đổi lại, Collector phải giữ dữ liệu tạm thời trong bộ nhớ và chờ các span liên quan đến.

## 4. Head sampling bằng ParentBased TraceIdRatio

Với Java SDK hoặc Java Agent, có thể lấy mẫu theo tỷ lệ bằng:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Sampler này áp dụng tỷ lệ cho trace root. Các span con tôn trọng quyết định sampling từ parent, giúp các service trong cùng trace nhất quán hơn.

Ví dụ: nếu root trace được chọn, các span con có parent sampled sẽ tiếp tục được ghi nhận; nếu root bị loại và quyết định được propagate, các span con tuân theo quyết định đó.

Tỷ lệ 0.10 là xác suất lấy mẫu theo Trace ID, không phải quota chính xác cho từng phút. Với một tập nhỏ request, số trace được giữ có thể lệch đáng kể so với 10%.

## 5. Cấu hình Java Agent cho nhánh head sampling

Ví dụ PowerShell:

~~~powershell
$env:OTEL_SERVICE_NAME = "checkout-service"
$env:OTEL_RESOURCE_ATTRIBUTES = "deployment.environment.name=lab"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_TRACES_SAMPLER = "parentbased_traceidratio"
$env:OTEL_TRACES_SAMPLER_ARG = "0.10"

java -javaagent:"C:\otel\opentelemetry-javaagent.jar" -jar .\target\checkout-service.jar
~~~

Các biến môi trường được đọc khi tiến trình khởi động. Khởi động lại JVM sau khi thay đổi cấu hình. Đảm bảo endpoint OTLP trỏ đến receiver đang hoạt động và Java Agent tương thích với phiên bản ứng dụng.

Với nhánh head sampling, Collector chỉ nhận những trace đã được SDK chọn. Nếu một request lỗi nhưng Trace ID không được head sampler chọn, Collector không có dữ liệu để giữ trace đó.

## 6. Vì sao head sampling 10% không phù hợp với mục tiêu giữ mọi lỗi?

Giả sử 1.000 request gồm 20 request lỗi và SDK chỉ lấy mẫu 10% ở head:

- Khoảng 100 trace được gửi đến Collector.
- Một phần trong số 20 trace lỗi có thể không được ghi/export.
- Tail sampler chỉ có thể đánh giá các trace đã đến.
- Các trace lỗi bị SDK loại không thể được Collector khôi phục.

Đây là giới hạn quan trọng của pipeline kết hợp head và tail sampling. Nếu mục tiêu là giữ mọi trace lỗi trong phạm vi đã xác định, không đặt head sampler loại phần lớn trace trước Collector.

## 7. Cấu hình SDK để Collector quyết định tail sampling

Trong nhánh tail sampling của bài thực hành, cấu hình Java Agent ghi nhận tất cả spans:

~~~powershell
$env:OTEL_SERVICE_NAME = "checkout-service"
$env:OTEL_RESOURCE_ATTRIBUTES = "deployment.environment.name=lab"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_TRACES_SAMPLER = "always_on"

java -javaagent:"C:\otel\opentelemetry-javaagent.jar" -jar .\target\checkout-service.jar
~~~

Dùng always_on trong môi trường lab để bảo đảm Collector nhận được trace ứng viên. Trong production, đánh giá throughput, chi phí mạng, CPU, bộ nhớ SDK/Collector và chính sách lưu trữ trước khi bật ghi nhận toàn bộ.

Nếu các service downstream nhận parent context không sampled, sampler kiểu ParentBased có thể tiếp tục loại child spans. Để tail sampling đầy đủ xuyên dịch vụ, cần thống nhất cách ghi nhận ở tất cả service tham gia; không chỉ cấu hình một service đơn lẻ.

## 8. Cấu hình Collector tail sampling

Ví dụ Collector Contrib chạy một instance cho lab:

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
    limit_mib: 1024

  tail_sampling:
    decision_wait: 10s
    num_traces: 10000
    expected_new_traces_per_sec: 100
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1000

      - name: sample-normal-traces
        type: probabilistic
        probabilistic:
          sampling_percentage: 10

  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [debug]
~~~

Cấu hình dùng debug exporter để quan sát trace được giữ trong lab. Thay bằng OTLP exporter tới backend khi đã kiểm chứng policy. Tail sampling processor thuộc Collector Contrib/K8s distribution và hiện có mức ổn định beta cho traces; xác nhận binary đang chạy có component này và kiểm tra schema đúng phiên bản trước khi triển khai.

## 9. Hiểu cách các policy kết hợp

Trong ví dụ, ba policy được khai báo:

- keep-errors: giữ trace có span status ERROR.
- keep-slow-traces: giữ trace có duration từ 1.000 ms trở lên.
- sample-normal-traces: giữ xác suất 10% của trace còn lại.

Các policy cấp cao nhất được đánh giá theo logic OR: chỉ cần một policy trả quyết định sample thì trace được giữ. Do đó, policy xác suất 10% không làm giảm tỷ lệ giữ của trace đã khớp policy lỗi hoặc latency.

Nếu cần điều kiện AND, ví dụ chỉ giữ trace vừa lỗi vừa thuộc một service cụ thể, dùng policy and với các sub-policy phù hợp. Đừng giả định danh sách policy mặc định là AND.

## 10. Ý nghĩa của status_code và latency policy

Policy status_code xét trạng thái của span trong trace. Để giữ trace lỗi, instrumentation phải đặt status ERROR cho span liên quan. HTTP server instrumentation có thể tự gán trạng thái theo semantics và phiên bản; trong bài lab, ta đặt rõ status để kết quả dễ kiểm chứng.

Policy latency tính thời lượng trace dựa trên thời điểm bắt đầu sớm nhất và kết thúc muộn nhất trong các span mà Collector nhận được. Nó không chỉ đo thời gian của một span riêng lẻ.

Điều này có nghĩa một trace có thể vượt ngưỡng do một span async kết thúc muộn. Ngược lại, nếu span cuối cùng bị mất hoặc chưa đến trước quyết định, duration mà Collector quan sát có thể thấp hơn thời lượng thực tế.

## 11. Chuẩn bị endpoint Spring Boot cho lab

Ví dụ controller dùng HTTP server span do Java Agent tạo. Ba endpoint tạo ba nhóm trace:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/lab")
public class SamplingLabController {

    @GetMapping("/ok")
    public Map<String, String> ok() {
        Span.current().setAttribute("lab.case", "normal");
        return Map.of("result", "ok");
    }

    @GetMapping("/slow")
    public Map<String, String> slow() throws InterruptedException {
        Span.current().setAttribute("lab.case", "slow");
        Thread.sleep(1200);
        return Map.of("result", "slow");
    }

    @GetMapping("/error")
    public ResponseEntity<Map<String, String>> error() {
        Span.current().setAttribute("lab.case", "error");
        Span.current().setStatus(StatusCode.ERROR);
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(Map.of("result", "error"));
    }
}
~~~

Đây là endpoint dành cho lab. Thread.sleep chỉ được dùng để tạo độ trễ có kiểm soát trong môi trường thử nghiệm; không dùng cách này để mô phỏng latency trong production. Khi dùng Java Agent, xác nhận Spring MVC server instrumentation đang hoạt động để request tạo server span.

Nếu dùng Spring Boot starter hoặc SDK thủ công, cần bảo đảm HTTP instrumentation và OTLP exporter được cấu hình tương đương.

## 12. Khởi động Collector và ứng dụng

Thứ tự triển khai:

1. Chọn Collector Contrib/K8s distribution có OTLP receiver, memory_limiter, tail_sampling, batch và debug exporter.
2. Lưu cấu hình Collector vào file lab.
3. Chạy lệnh validate theo binary và phiên bản đang dùng, ví dụ:

~~~powershell
otelcol-contrib validate --config=.\collector.yaml
~~~

4. Khởi động Collector.
5. Cấu hình Java Agent với always_on và endpoint OTLP.
6. Khởi động ứng dụng Spring Boot.
7. Xác nhận receiver đang lắng nghe cổng 4317 hoặc 4318.
8. Gửi request thử và đọc output của debug exporter.

Không chuyển sang bước kiểm thử policy nếu Collector không khởi động được hoặc Java Agent chưa gửi được spans.

## 13. Gửi request tạo trace lỗi và trace chậm

Gửi lần lượt:

~~~powershell
Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/ok

1..10 | ForEach-Object {
    Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/slow |
        Out-Null
}

1..10 | ForEach-Object {
    try {
        Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/error |
            Out-Null
    } catch {
        # HTTP 500 là kết quả mong đợi của bài lab.
    }
}
~~~

Kết quả mong đợi:

- /lab/ok trả HTTP 200 và tạo trace bình thường.
- /lab/slow mất ít nhất khoảng 1.200 ms và tạo trace vượt ngưỡng 1.000 ms.
- /lab/error trả HTTP 500 và span được đặt status ERROR.

Tail sampler cần chờ decision_wait trước khi quyết định. Với cấu hình lab là 10 giây, chờ hơn khoảng thời gian này trước khi kết luận trace không được giữ.

## 14. Tạo đủ mẫu cho policy xác suất

Một trace bình thường đơn lẻ có thể được giữ hoặc bị loại bởi policy 10%. Điều đó không chứng minh policy sai. Cần tạo một tập đủ lớn để đánh giá tỷ lệ.

Ví dụ tạo 500 request bình thường bằng PowerShell:

~~~powershell
1..500 | ForEach-Object {
    Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/ok |
        Out-Null
}
~~~

Request /lab/ok đơn lẻ ở bước trước chỉ là smoke test; không tính nó vào tập 500 request dùng để đo tỷ lệ. Đợi Collector hoàn tất các sampling decision. Đếm số Trace ID khác nhau được giữ cho nhóm normal; không đếm số span vì một trace có thể có nhiều spans.

Với 500 trace độc lập và tỷ lệ 10%, kỳ vọng trung bình khoảng 50 trace được giữ. Kết quả thực tế dao động quanh giá trị này do lấy mẫu xác suất; không yêu cầu đúng chính xác 50.

## 15. Bảng kết quả cần kiểm chứng

Ghi kết quả thực tế vào bảng:

| Nhóm | Số trace gửi | Số trace giữ | Kỳ vọng |
| --- | ---: | ---: | --- |
| Error | 10 | 10 | Giữ toàn bộ nếu Collector nhận đủ trace và span có status ERROR |
| Slow | 10 | 10 | Giữ toàn bộ nếu duration quan sát được vượt 1.000 ms |
| Normal | 500 | Xấp xỉ 50 | Xấp xỉ 10%, có dao động |
| Tổng | 520 | Thay đổi theo kết quả normal | Không cộng số span thay cho số trace |

Các con số Error và Slow là workload mục tiêu của bài lab. Nếu không giữ đủ, kiểm tra trước tiên việc SDK có export spans, span status/duration và decision_wait. Không vội điều chỉnh tỷ lệ probabilistic để sửa lỗi instrumentation.

## 16. Xác minh dữ liệu được giữ bằng Trace ID

Với debug exporter, tìm các span được export và nhóm theo Trace ID:

- Mọi span trong một trace được giữ phải có cùng Trace ID.
- Trace lỗi phải có span status ERROR.
- Trace chậm phải có duration quan sát được vượt ngưỡng.
- Trace bình thường chỉ xuất hiện theo tỷ lệ policy.
- Không có trace nào được kết luận là bị loại trước khi hết decision_wait.

Nếu dùng backend tracing, truy vấn theo service.name và khoảng thời gian của lab. Mở từng trace và kiểm tra span tree, status, duration và attributes. Lưu lại Trace ID của ít nhất một trace lỗi, một trace chậm và một trace bình thường được giữ để làm bằng chứng.

## 17. Phân biệt số trace, số span và số request

Một request có thể tạo nhiều spans: server span, client span, database span và các span nội bộ. Vì vậy:

- Request count là số request nghiệp vụ.
- Trace count là số Trace ID khác nhau.
- Span count là tổng số thao tác được ghi trong các trace.

Không lấy exporter sent spans chia cho receiver accepted spans để suy ra tỷ lệ trace được giữ nếu mỗi trace có số span khác nhau. Hãy nhóm theo Trace ID hoặc dùng công cụ backend có thống kê trace riêng.

Metrics nghiệp vụ như request counter vẫn cần được thu thập độc lập. Trace sampling không thay thế metrics đầy đủ cho request rate hoặc SLO.

## 18. Kiểm chứng head sampling riêng biệt

Sau khi hoàn thành nhánh tail sampling, đổi cấu hình Java Agent sang:

~~~powershell
$env:OTEL_TRACES_SAMPLER = "parentbased_traceidratio"
$env:OTEL_TRACES_SAMPLER_ARG = "0.10"
~~~

Khởi động lại JVM và tạo một tập request mới. Quan sát:

- Trace root được lấy mẫu theo tỷ lệ dựa trên Trace ID.
- Span con tuân theo quyết định của parent khi dùng ParentBased.
- Các trace không được chọn không được export đến Collector.
- Policy tail sampling không thể giữ lại trace đã bị SDK loại.

So sánh số Trace ID được Collector nhận giữa hai lần chạy. Nhánh always_on gửi toàn bộ trace ứng viên; nhánh ratio chỉ gửi phần được head sampler chọn.

## 19. Kiểm soát decision_wait và late spans

decision_wait là khoảng thời gian Collector chờ trước khi đánh giá trace theo chiến lược sampling đang dùng. Nếu quá ngắn:

- Span cuối có thể đến sau khi quyết định đã được đưa ra.
- Policy latency có thể đánh giá trace khi chưa có đủ span.
- Trace có thể bị giữ thiếu span hoặc bị loại vì chưa thấy lỗi.
- Span đến muộn có thể không được ghép vào trace đã quyết định.

Nếu quá dài:

- Nhiều trace ở trạng thái chờ cùng lúc.
- Bộ nhớ Collector tăng.
- Thời gian telemetry xuất hiện trong backend tăng.
- Queue và shutdown có thể phức tạp hơn.

Chọn decision_wait dựa trên phân bố thời lượng trace, độ trễ mạng, batch/export delay và thời gian hoàn tất async work. Đo p95/p99 thời gian trace hoàn tất thay vì chọn một con số tùy ý.

## 20. Ước lượng num_traces và bộ nhớ

Tail sampler giữ trace trong bộ nhớ trong lúc chờ quyết định. Một ước lượng ban đầu:

~~~text
active traces ≈ new traces per second × decision_wait seconds
~~~

Ví dụ 100 trace/giây và decision_wait 10 giây tạo khoảng 1.000 trace đang chờ trong điều kiện tải đều. Cần thêm headroom cho burst, trace dài, span đến muộn và kích thước trace.

num_traces là giới hạn số trace được giữ trong bộ nhớ của processor. Nếu vượt giới hạn, hành vi overflow có thể làm trace cũ bị loại hoặc gây backpressure tùy cấu hình/phiên bản. Theo dõi memory và metric nội bộ của tail sampler; không chỉ tăng num_traces mà không tính heap.

expected_new_traces_per_sec giúp processor chuẩn bị cấu trúc dữ liệu theo lưu lượng dự kiến. Nó không thay thế num_traces và không phải giới hạn tốc độ.

## 21. Scale tail sampling nhiều Collector

Tail sampling là stateful. Tất cả spans của cùng một Trace ID phải đến cùng Collector instance để có thể đưa ra quyết định đầy đủ.

Nếu nhiều Collector tail sampler nằm sau load balancer round-robin, các spans của một trace có thể bị chia sang nhiều instance. Mỗi instance chỉ nhìn thấy một phần trace và có thể đưa ra quyết định sai.

Mô hình thường dùng:

~~~mermaid
flowchart TD
    A[Java services] --> B[Stateless OTLP ingress]
    B --> C[Load balancing by Trace ID]
    C --> D[Tail sampler 1]
    C --> E[Tail sampler 2]
    D --> F[Trace backend]
    E --> F
~~~

Dùng routing theo Trace ID, ví dụ load_balancing exporter trong Collector Contrib, để giữ các span của cùng trace trên cùng downstream instance. Tên component hiện hành là load_balancing; alias loadbalancing cũ đã deprecated. Cần kiểm tra hành vi khi membership thay đổi và khi Collector restart.

Ví dụ khung exporter ở tầng ingress:

~~~yaml
exporters:
  load_balancing/tail:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 1s
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - tail-collector-1:4317
          - tail-collector-2:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [load_balancing/tail]
~~~

Đây là cấu hình minh họa cho mạng lab; production cần TLS/auth phù hợp, resolver phản ánh membership thật và cùng Trace ID phải luôn được định tuyến nhất quán. Hai tail Collector đích chạy receiver OTLP cùng tail_sampling processor.

## 22. Metrics và logs không tự động tuân theo trace sampling

Tail_sampling processor xử lý traces pipeline. Nó không tự động lấy mẫu metrics hoặc logs theo cùng policy.

- Metrics SDK vẫn ghi và export metrics theo cấu hình riêng.
- Logs vẫn có thể được export ngay cả khi trace liên quan bị loại.
- Log record có Trace ID không bảo đảm trace đó được giữ.
- Metrics tạo trực tiếp từ instrument không tự giảm theo trace sampling.
- Metrics được tạo từ traces sau sampling chỉ phản ánh tập trace còn lại.

Không dùng trace sampling để tính request total chính xác. Dùng metrics pipeline cho counter và SLO; dùng traces để điều tra các request đại diện hoặc request được policy ưu tiên.

## 23. Kiểm tra sampling policy có đang khớp dữ liệu thật

Policy phụ thuộc vào dữ liệu span mà instrumentation phát ra:

| Policy | Điều kiện cần kiểm tra |
| --- | --- |
| status_code | Span có StatusCode.ERROR hay không |
| latency | Span start/end time có đầy đủ và trace đã hoàn tất chưa |
| string_attribute | Key/value có đúng tên, kiểu và phạm vi không |
| numeric_attribute | Giá trị có đúng kiểu số và nằm trong khoảng không |
| probabilistic | Trace ID có được nhận đầy đủ và policy có được áp dụng không |
| span_count | Trace có đủ số spans theo ngưỡng không |

Trước khi triển khai policy mới, quan sát một số trace chưa sampling để xác nhận attributes, status, Resource và span names thực tế. Một policy dùng key sai có thể không khớp trace nào nhưng cấu hình vẫn hợp lệ.

## 24. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy trace lỗi | SDK head sampler đã loại trace | Dùng always_on trong nhánh tail sampling và kiểm tra exporter |
| Trace lỗi không có status ERROR | Instrumentation không đặt status | Kiểm tra HTTP instrumentation hoặc set status rõ trong lab |
| Trace chậm không được giữ | Duration dưới ngưỡng hoặc span cuối chưa đến | Kiểm tra timestamps và tăng decision_wait phù hợp |
| Trace bình thường không xuất hiện | Policy xác suất có thể đã loại | Tạo tập lớn hơn và kiểm tra tỷ lệ thống kê |
| Trace có span thiếu | Decision quá sớm hoặc spans bị chia Collector | Kiểm tra decision_wait và Trace ID routing |
| Collector memory tăng | num_traces/decision_wait lớn hoặc burst | Sizing lại, theo dõi active traces và giới hạn |
| Trace bị drop trước sampling | Tail sampler overflow hoặc trace quá lớn | Kiểm tra processor metrics, capacity và maximum trace size |
| Tỷ lệ giữ vượt dự kiến | Policy OR giữ nhiều nhóm hoặc trace khớp nhiều policy | Xem từng policy và dùng and/drop khi cần |
| Không có output từ debug exporter | Pipeline chưa tham chiếu exporter hoặc receiver chưa nhận | Kiểm tra service.pipelines và OTLP endpoint |
| Một service có trace mới | Propagation hoặc sampler không nhất quán | Kiểm tra traceparent và sampler ở tất cả service |
| Multi-replica cho kết quả không ổn định | Round-robin chia spans cùng trace | Route theo Trace ID tới cùng tail sampler |

## 25. Bài tập mở rộng

Sau khi hoàn thành kịch bản chính, thử các thay đổi sau:

1. Đổi latency threshold từ 1.000 ms thành 500 ms và so sánh số trace giữ.
2. Thêm policy string_attribute để giữ trace có attribute lab.priority=critical.
3. Dùng policy and để giữ trace vừa thuộc service checkout-service vừa có status ERROR.
4. Tắt policy probabilistic và đo mức giảm trace bình thường.
5. Đặt decision_wait quá ngắn rồi tạo request có span async hoàn tất muộn.
6. Giảm num_traces dưới mức active trace và quan sát overflow.
7. Chạy hai Collector tail sampler sau load balancer round-robin để thấy trace bị chia.
8. Chuyển sang routing theo Trace ID và so sánh độ đầy đủ của trace.
9. Chạy head sampling 10% rồi bật tail policy giữ lỗi; ghi nhận các lỗi bị mất trước Collector.
10. Đưa cấu hình sampling vào version control và viết test xác nhận policy.

Với mỗi thay đổi, ghi lại cấu hình, số trace gửi, số trace giữ, số trace thiếu span và lý do. Không chỉ ghi kết quả “đã chạy”; cần giải thích vì sao kết quả thay đổi.

## 26. Tiêu chí hoàn thành

Bài thực hành được xem là hoàn thành khi có đủ bằng chứng:

- [ ] Java Agent gửi traces đến Collector qua OTLP.
- [ ] Tail sampler nhận được trace ứng viên từ ứng dụng.
- [ ] Trace lỗi được giữ sau khi decision hoàn tất.
- [ ] Trace chậm vượt ngưỡng được giữ.
- [ ] Tập trace bình thường có tỷ lệ giữ xấp xỉ policy xác suất.
- [ ] Đếm theo Trace ID riêng biệt, không đếm span thay trace.
- [ ] Có bằng chứng một trace được giữ với đầy đủ các span mong đợi.
- [ ] Head sampling và tail sampling được chạy/so sánh riêng.
- [ ] Hiểu giới hạn không thể khôi phục trace đã bị head sampler loại.
- [ ] Collector có đủ capacity và routing đúng nếu chạy nhiều replica.
- [ ] Metrics request vẫn phản ánh traffic độc lập với trace sampling.

## 27. Checklist triển khai production

- [ ] Xác định mục tiêu: giảm volume, giữ lỗi, giữ latency cao hay ưu tiên service/tenant.
- [ ] Chọn head sampling, tail sampling hoặc phối hợp có hiểu rõ dữ liệu bị mất ở từng tầng.
- [ ] Nếu dùng tail sampling để giữ lỗi, bảo đảm SDK không loại trace ứng viên trước Collector.
- [ ] Đồng bộ sampler và propagation giữa các service.
- [ ] Xác nhận attributes/status cần cho policy thực sự được phát ra.
- [ ] Đặt decision_wait theo thời lượng trace và độ trễ thực tế.
- [ ] Sizing num_traces theo throughput, wait window và burst.
- [ ] Theo dõi overflow, dropped-too-early và sampling decision latency nếu phiên bản phát các metric đó.
- [ ] Route toàn bộ spans cùng Trace ID đến cùng tail sampler instance.
- [ ] Đặt memory limiter và giám sát heap.
- [ ] Kiểm tra tác động của shutdown/restart đến trace đang chờ.
- [ ] Không dùng trace sample làm tổng request chính xác.
- [ ] Kiểm thử policy bằng dữ liệu đại diện trước khi rollout.
- [ ] Ghi version Collector Contrib và cấu hình policy vào source control.

Chính sách lấy mẫu chỉ có giá trị khi có thể chứng minh dữ liệu cần thiết đã được giữ. Head sampling giảm chi phí sớm nhưng không thể chọn dựa trên lỗi hoặc độ trễ xảy ra sau lúc tạo span. Tail sampling cho phép quyết định theo nội dung trace, nhưng cần Collector stateful, thời gian chờ, bộ nhớ và routing theo Trace ID. Với kịch bản Java/Spring Boot này, hãy gửi đủ trace ứng viên đến Collector, giữ mọi lỗi và trace chậm theo policy, lấy mẫu xác suất phần bình thường, rồi xác minh bằng Trace ID và span tree thay vì chỉ nhìn tổng số spans.

## Tài liệu tham khảo

- [OpenTelemetry Java SDK configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry SDK environment variables — sampler configuration](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry Collector — Scaling with the tail sampling processor](https://opentelemetry.io/docs/collector/scaling/#tail-sampling-processor)
- [OpenTelemetry Collector — Gateway deployment and load-balancing exporter](https://opentelemetry.io/docs/collector/deploy/gateway/)
- [OpenTelemetry Collector Contrib — Load Balancing Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
- [OpenTelemetry sampling concepts](https://opentelemetry.io/docs/concepts/sampling/)
