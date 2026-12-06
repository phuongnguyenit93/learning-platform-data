# Đẩy nốt dữ liệu (forceFlush), shutdown và thứ tự dừng

OpenTelemetry SDK thường gom telemetry vào bộ đệm trước khi gửi đi. Cách làm này giảm số lần gọi mạng và chi phí xử lý, nhưng tạo ra một khoảng thời gian giữa lúc ứng dụng ghi span, metric hoặc log và lúc exporter chuyển dữ liệu đi. Nếu tiến trình dừng ngay trong khoảng đó, một phần dữ liệu có thể chưa được gửi.

Hai thao tác quan trọng giúp kiểm soát vòng đời telemetry là **forceFlush** và **shutdown**. forceFlush yêu cầu SDK đẩy dữ liệu đang chờ tại thời điểm gọi nhưng vẫn tiếp tục hoạt động. shutdown kết thúc vòng đời provider, xử lý dữ liệu còn tồn và giải phóng tài nguyên. Muốn dừng ứng dụng an toàn, cần phối hợp các thao tác này với việc ngừng nhận request, hoàn tất công việc đang chạy và đóng các thành phần theo đúng thứ tự.

## 1. Vì sao telemetry cần được flush?

Các thành phần OpenTelemetry thường không gửi từng bản ghi ngay khi ứng dụng tạo ra:

- **BatchSpanProcessor** giữ các span đã kết thúc trong hàng đợi rồi gửi theo lô.
- **PeriodicMetricReader** thu thập và xuất metric theo chu kỳ.
- **BatchLogRecordProcessor** gom log record trước khi gửi.
- **OTLP exporter** thực hiện việc chuyển dữ liệu đến Collector hoặc endpoint được cấu hình.

Ví dụ, một request có thể kết thúc và span đã được tạo xong, nhưng span vẫn đang nằm trong hàng đợi của BatchSpanProcessor. Nếu JVM kết thúc trước lần export kế tiếp, span đó có thể chưa đến Collector.

Tương tự, metric có thể đang chờ kỳ đọc tiếp theo của PeriodicMetricReader, còn log record có thể đang nằm trong hàng đợi của batch processor. Vì vậy, ứng dụng cần một cơ chế chủ động đẩy dữ liệu khi có ranh giới quan trọng, đặc biệt là trước khi tiến trình kết thúc.

### 1.1. Buffer giúp tăng hiệu năng nhưng có giới hạn

Batching giảm overhead bằng cách gom nhiều bản ghi vào một lần export. Tuy nhiên, bộ đệm có dung lượng hữu hạn. Khi tốc độ tạo telemetry vượt khả năng gửi, hàng đợi có thể đầy và dữ liệu mới có thể bị loại bỏ theo chính sách của processor.

Flush không thể khôi phục những bản ghi đã bị loại bỏ trước đó. Nó chỉ yêu cầu các thành phần liên quan xử lý phần dữ liệu còn đang chờ. Vì vậy, ngoài việc flush khi cần, cần theo dõi lỗi export, tình trạng queue, độ trễ Collector và khả năng tiếp nhận của backend.

### 1.2. Ba tín hiệu có nhịp xuất khác nhau

| Tín hiệu | Thành phần thường gặp | Hành vi |
|---|---|---|
| Traces | BatchSpanProcessor | Gom các span đã kết thúc và export theo lô |
| Metrics | PeriodicMetricReader | Thu thập và export theo chu kỳ |
| Logs | BatchLogRecordProcessor | Gom log record và export theo lô |

Một lần flush cần tác động đến provider hoặc reader tương ứng. Chỉ gọi flush cho tracer provider không đảm bảo metric và log cũng đã được đẩy. Ứng dụng tự quản lý nhiều provider cần điều phối cả ba tín hiệu.

## 2. Phân biệt forceFlush và shutdown

Hai thao tác có mục đích khác nhau và không thể thay thế tùy tiện cho nhau.

| Tiêu chí | forceFlush() | shutdown() |
|---|---|---|
| Mục đích | Đẩy dữ liệu đang chờ tại thời điểm gọi | Kết thúc vòng đời SDK/provider |
| SDK còn hoạt động sau thao tác? | Có | Không nên tiếp tục sử dụng provider |
| Dùng ở đâu? | Ranh giới công việc cần xác nhận đã flush, checkpoint hoặc trước một bước chuyển giao | Khi ứng dụng chuẩn bị kết thúc |
| Có thể gọi lại? | Có thể gọi khi cần, nhưng không nên gọi quá thường xuyên | Nên xem là thao tác kết thúc vòng đời và điều phối một lần |
| Tác động | Yêu cầu processor/reader/exporter xử lý dữ liệu đang chờ | Flush phần dữ liệu còn lại và đóng processor, reader, exporter |

### 2.1. forceFlush: đẩy dữ liệu nhưng giữ SDK hoạt động

forceFlush() yêu cầu thành phần SDK đẩy dữ liệu đang được giữ trong bộ đệm. Sau khi hoàn tất, ứng dụng vẫn có thể tiếp tục tạo span, metric và log.

Một số trường hợp có thể cần flush chủ động:

- Một tác vụ nền quan trọng vừa hoàn tất và cần gửi telemetry trước khi chuyển trạng thái.
- Một tiến trình chạy ngắn sắp kết thúc sau khi xử lý một lô công việc.
- Một bài kiểm tra tích hợp cần chờ dữ liệu được chuyển đến exporter kiểm thử.
- Một giai đoạn bảo trì cần đẩy phần dữ liệu đang chờ trước khi chuyển sang bước tiếp theo.

Không nên gọi forceFlush() trên từng request. Flush thường có thể chờ hoạt động export và tạo thêm tải mạng, làm tăng latency hoặc gây nghẽn nếu nhiều luồng cùng gọi. Với ứng dụng phục vụ request liên tục, hãy để batch processor và metric reader hoạt động theo chu kỳ bình thường.

### 2.2. shutdown: đóng vòng đời provider

shutdown() được gọi khi ứng dụng đã ngừng tạo telemetry mới và muốn kết thúc provider. SDK sẽ yêu cầu các processor, reader và exporter hoàn tất phần dữ liệu còn tồn theo khả năng của chúng, sau đó giải phóng tài nguyên.

Sau khi shutdown, không tiếp tục dùng provider đó để tạo telemetry. Những span hoặc log phát sinh muộn có thể không được ghi nhận; exporter và worker nền đã đóng cũng không còn sẵn sàng gửi dữ liệu.

Đối với ứng dụng tự quản lý SDK, cần lưu tham chiếu đến các provider để gọi shutdown. Nếu dùng Java agent hoặc Spring Boot starter quản lý vòng đời SDK, hãy dùng cơ chế lifecycle mà thành phần đó cung cấp; không tự tạo thêm provider toàn cục chỉ để gọi shutdown.

### 2.3. Shutdown đã bao gồm việc hoàn tất dữ liệu đang chờ

Trong SDK Java, shutdown của provider điều phối việc dừng các thành phần bên dưới và hoàn tất dữ liệu đang chờ trước khi đóng chúng. Vì vậy, khi dừng ứng dụng bình thường, gọi shutdown() trên các provider là bước kết thúc chính.

Có thể gọi forceFlush() trước shutdown() khi cần một checkpoint riêng hoặc muốn quan sát kết quả flush trước khi đóng. Nếu không có nhu cầu đó, gọi cả hai liên tiếp thường làm tăng thời gian dừng mà không đem lại nhiều lợi ích vì shutdown vốn đã thực hiện công việc kết thúc.

## 3. API Java cho forceFlush và shutdown

Các provider SDK Java cung cấp thao tác flush và shutdown. Kết quả được biểu diễn bằng CompletableResultCode, cho phép ứng dụng chờ thao tác bất đồng bộ và kiểm tra kết quả.

Các provider thường gặp:

- **SdkTracerProvider** cho traces.
- **SdkMeterProvider** cho metrics.
- **SdkLoggerProvider** cho logs.

Ví dụ minh họa một hàm flush cả ba provider:

~~~java
import io.opentelemetry.sdk.common.CompletableResultCode;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.trace.SdkTracerProvider;

import java.util.concurrent.TimeUnit;

public final class TelemetryFlush {
    private final SdkTracerProvider tracerProvider;
    private final SdkMeterProvider meterProvider;
    private final SdkLoggerProvider loggerProvider;

    public TelemetryFlush(
        SdkTracerProvider tracerProvider,
        SdkMeterProvider meterProvider,
        SdkLoggerProvider loggerProvider
    ) {
        this.tracerProvider = tracerProvider;
        this.meterProvider = meterProvider;
        this.loggerProvider = loggerProvider;
    }

    public void forceFlush() {
        flush("traces", tracerProvider.forceFlush());
        flush("metrics", meterProvider.forceFlush());
        flush("logs", loggerProvider.forceFlush());
    }

    private void flush(String signal, CompletableResultCode result) {
        result.join(5, TimeUnit.SECONDS);

        if (!result.isDone()) {
            System.err.println("Timed out flushing " + signal);
        } else if (!result.isSuccess()) {
            System.err.println("Failed to flush " + signal);
        }
    }
}
~~~

Mỗi lời gọi có giới hạn chờ 5 giây trong ví dụ. Trong hệ thống thực tế, cần chọn timeout phù hợp với thời gian export, kích thước queue và ngân sách thời gian của tác vụ. Ví dụ này chờ từng tín hiệu tuần tự nên tổng thời gian chờ tối đa có thể lớn hơn một timeout đơn lẻ.

CompletableResultCode không đồng nghĩa dữ liệu chắc chắn đã được ghi bền vững vào hệ thống lưu trữ cuối cùng. Kết quả thành công cho biết thao tác trong pipeline đã hoàn tất theo hợp đồng của các thành phần đang dùng; việc Collector tiếp nhận, xử lý và backend lưu trữ còn phụ thuộc các bước sau.

### 3.1. Kiểm tra kết quả thay vì chỉ gọi flush

Khi chờ CompletableResultCode, cần phân biệt:

- **Hoàn tất thành công:** thao tác đã kết thúc và báo thành công.
- **Hoàn tất thất bại:** một thành phần báo lỗi khi xử lý hoặc export.
- **Hết thời gian chờ:** thao tác chưa hoàn tất trong ngân sách đã đặt.

Không nên bỏ qua trạng thái kết quả trong các tiến trình quan trọng. Hãy ghi nhận lỗi bằng kênh logging vẫn còn hoạt động và có thể quan sát được trong lúc shutdown. Nếu logging bridge đã dùng OTel Logs SDK đang được đóng, thông báo lỗi shutdown cuối cùng có thể không được xuất qua provider đó.

### 3.2. Không đặt timeout quá ngắn hoặc vô hạn

Timeout quá ngắn khiến ứng dụng kết thúc trước khi exporter có cơ hội hoàn tất. Timeout vô hạn có thể khiến tiến trình treo khi Collector mất kết nối hoặc backend phản hồi chậm.

Hãy chọn ngân sách dựa trên:

- Số lượng span, metric data point và log record đang chờ.
- Kích thước batch và giới hạn hàng đợi.
- Timeout của OTLP exporter.
- Độ trễ mạng và khả năng tiếp nhận của Collector.
- Thời gian dừng tối đa do nền tảng triển khai quy định.

Khi deadline chung đã gần hết, không nên tiếp tục chờ từng provider bằng một timeout đầy đủ mới. Hãy dùng một deadline tổng thể và phân bổ thời gian còn lại cho các thao tác.

## 4. Shutdown các provider theo cách có kiểm soát

Khi ứng dụng tự cấu hình SDK, nên có một thành phần sở hữu các provider và chịu trách nhiệm đóng chúng. Thành phần này cần được tạo cùng SDK và chỉ được gọi khi các nguồn tạo telemetry đã dừng.

Ví dụ:

~~~java
import io.opentelemetry.sdk.common.CompletableResultCode;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.trace.SdkTracerProvider;

import java.util.concurrent.TimeUnit;

public final class TelemetryLifecycle {
    private final SdkTracerProvider tracerProvider;
    private final SdkMeterProvider meterProvider;
    private final SdkLoggerProvider loggerProvider;

    public TelemetryLifecycle(
        SdkTracerProvider tracerProvider,
        SdkMeterProvider meterProvider,
        SdkLoggerProvider loggerProvider
    ) {
        this.tracerProvider = tracerProvider;
        this.meterProvider = meterProvider;
        this.loggerProvider = loggerProvider;
    }

    public void shutdown() {
        CompletableResultCode traces = tracerProvider.shutdown();
        CompletableResultCode metrics = meterProvider.shutdown();
        CompletableResultCode logs = loggerProvider.shutdown();

        await("traces", traces);
        await("metrics", metrics);
        await("logs", logs);
    }

    private void await(String signal, CompletableResultCode result) {
        result.join(5, TimeUnit.SECONDS);

        if (!result.isDone()) {
            System.err.println("Timed out shutting down " + signal);
        } else if (!result.isSuccess()) {
            System.err.println("Failed to shut down " + signal);
        }
    }
}
~~~

Ví dụ gọi shutdown trên cả ba provider trước rồi mới chờ từng kết quả. Cách này cho phép các thao tác shutdown bắt đầu gần như cùng thời điểm, nhưng phần chờ vẫn được giới hạn cho từng kết quả. Trong ứng dụng thực tế, nên dùng deadline tổng thể để bảo đảm không vượt quá thời gian nền tảng cho phép.

Không gọi shutdown() từ mỗi request hoặc từ nhiều bean cùng sở hữu một provider. Hãy xác định một nơi duy nhất chịu trách nhiệm lifecycle để tránh đóng provider trong khi luồng khác vẫn đang ghi telemetry.

## 5. Thứ tự dừng ứng dụng an toàn

Dừng telemetry là một phần của quá trình graceful shutdown của ứng dụng. Nếu đóng SDK quá sớm, các request đang xử lý hoặc tác vụ nền vẫn có thể tạo span và log sau khi exporter đã đóng. Nếu chờ quá lâu, nền tảng có thể buộc kết thúc tiến trình trước khi flush hoàn tất.

Một thứ tự dừng hợp lý gồm các bước sau:

~~~text
Nhận tín hiệu dừng
       |
       v
Đánh dấu instance không sẵn sàng nhận traffic mới
       |
       v
Ngừng nhận request và message mới
       |
       v
Chờ request đang chạy và tác vụ nền hoàn tất
       |
       v
Ghi log cuối và kết thúc các span đang hoạt động
       |
       v
Shutdown tracer, meter và logger providers
       |
       v
Đợi kết quả trong shutdown deadline
       |
       v
Đóng tiến trình
~~~

### 5.1. Ngừng nhận công việc mới trước

Khi nhận tín hiệu dừng, instance cần rời khỏi luồng phân phối traffic. Trong Kubernetes, readiness probe hoặc cơ chế điều phối tương đương giúp ngừng gửi request mới đến pod. Web server cũng cần chuyển sang chế độ graceful shutdown để từ chối kết nối mới theo chính sách và xử lý các request đang hoạt động.

Đối với message consumer, cần dừng nhận message mới hoặc tạm ngừng polling trước khi đóng telemetry provider. Nếu consumer vẫn xử lý message sau khi SDK shutdown, các span và log của message đó có thể bị mất.

### 5.2. Chờ request và tác vụ đang chạy

Sau khi ngừng nhận công việc mới, chờ các request đang xử lý hoàn tất trong giới hạn thời gian. Cũng cần dừng scheduler, worker pool, consumer và các tác vụ bất đồng bộ theo thứ tự phụ thuộc của ứng dụng.

Các tác vụ nền phải có cơ chế dừng hoặc drain rõ ràng. Nếu một worker vẫn chạy sau khi provider đã đóng, việc tạo span mới hoặc export metric có thể thất bại hoặc không có hiệu lực.

Không nên kết thúc span của request đang chạy chỉ để flush nhanh. Hãy cho công việc hoàn tất theo chính sách graceful shutdown; nếu hết deadline, ghi nhận rằng một phần công việc và telemetry có thể không được hoàn tất.

### 5.3. Kết thúc span và ghi log cuối

Trước khi shutdown provider, các thao tác đã bắt đầu cần kết thúc span. Các log cuối cùng về trạng thái dừng, số request đã drain hoặc lỗi shutdown nên được ghi khi logging pipeline còn hoạt động.

Nếu có log bridge nối SLF4J/Logback với OTel Logs SDK, việc đóng logger provider quá sớm có thể khiến log phát sinh sau đó không được export. Vì vậy, chỉ shutdown provider sau khi các thành phần có thể tạo log đã hoàn tất phần việc của mình.

### 5.4. Shutdown provider và exporter

Sau khi ứng dụng không còn tạo telemetry mới, gọi shutdown cho các provider mà ứng dụng sở hữu. SDK sẽ điều phối các processor, metric reader và exporter bên dưới.

Khi provider dùng chung exporter hoặc thành phần được quản lý bởi một SDK khác, cần xác định quyền sở hữu để tránh đóng cùng một tài nguyên nhiều lần. Không đóng exporter riêng lẻ nếu provider hoặc processor đã sở hữu và quản lý lifecycle của exporter đó.

### 5.5. Đặt shutdown deadline phù hợp

Tổng thời gian drain request, dừng worker, flush telemetry và đóng ứng dụng phải nhỏ hơn thời gian kết thúc mà nền tảng cấp cho tiến trình.

Ví dụ, nếu nền tảng cho phép 45 giây trước khi buộc dừng, ứng dụng có thể phân bổ một phần cho drain request, một phần cho worker và phần còn lại cho telemetry shutdown. Đây chỉ là ví dụ lập kế hoạch; giá trị thật phải dựa trên thời gian xử lý request, kích thước telemetry và cấu hình triển khai.

## 6. Tích hợp với Spring Boot

Spring Boot hỗ trợ graceful shutdown cho embedded web server. Có thể bật và đặt thời gian chờ theo từng shutdown phase:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=20s
~~~

Cấu hình trên yêu cầu server dừng nhận request mới theo cơ chế graceful shutdown và giới hạn thời gian cho mỗi lifecycle phase. Đây không phải tổng thời gian đảm bảo cho toàn bộ tiến trình; các phase khác và hook đóng SDK cũng cần nằm trong termination grace period của nền tảng.

Với SDK do ứng dụng tự tạo, có thể quản lý provider bằng một Spring bean và đóng chúng khi ApplicationContext kết thúc. Ví dụ minh họa:

~~~java
import jakarta.annotation.PreDestroy;

public class TelemetryShutdownBean {
    private final TelemetryLifecycle telemetryLifecycle;

    public TelemetryShutdownBean(TelemetryLifecycle telemetryLifecycle) {
        this.telemetryLifecycle = telemetryLifecycle;
    }

    @PreDestroy
    public void closeTelemetry() {
        telemetryLifecycle.shutdown();
    }
}
~~~

Ví dụ dùng `jakarta.annotation.PreDestroy`, phù hợp với Spring Boot 3. Với ứng dụng Spring Boot 2 còn dùng Java EE namespace, import tương ứng là `javax.annotation.PreDestroy` và cần bảo đảm dependency annotation có mặt trong classpath.

Cần bảo đảm các thành phần tạo telemetry đã dừng trước khi bean này đóng provider. Trong ứng dụng có scheduler, consumer hoặc worker riêng, hãy thiết lập lifecycle dependency rõ ràng để các worker được drain trước. Không dựa vào thứ tự ngẫu nhiên giữa các bean để đảm bảo telemetry luôn được flush.

Nếu dùng Java agent hoặc starter quản lý SDK, không tạo TelemetryShutdownBean để đóng một provider khác không thuộc quyền sở hữu của ứng dụng. Hãy để integration đang quản lý SDK thực hiện shutdown. Việc thêm một provider độc lập có thể tạo hai pipeline telemetry và làm dữ liệu bị phân mảnh.

## 7. Các trường hợp dữ liệu vẫn có thể bị mất

Flush và shutdown làm giảm nguy cơ mất telemetry, nhưng không thể bảo đảm dữ liệu luôn được lưu trữ cuối cùng.

| Tình huống | Vì sao dữ liệu có thể mất | Cách giảm rủi ro |
|---|---|---|
| JVM bị kill cưỡng bức | Shutdown hook và lifecycle callback không có cơ hội chạy | Dùng SIGTERM, graceful shutdown và termination grace period đủ dài |
| Hàng đợi batch đã đầy | Bản ghi có thể đã bị loại bỏ trước khi flush | Theo dõi queue, tăng năng lực export và điều chỉnh batch có kiểm soát |
| Collector không truy cập được | Exporter không chuyển được dữ liệu | Kiểm tra retry, timeout, queue và trạng thái Collector |
| Backend từ chối hoặc chậm | Dữ liệu chưa được tiếp nhận hoặc lưu thành công | Theo dõi exporter error và backend ingestion |
| Timeout shutdown quá ngắn | Provider chưa hoàn tất export khi tiến trình kết thúc | Phân bổ shutdown deadline phù hợp |
| Provider bị đóng quá sớm | Request hoặc worker vẫn tạo telemetry sau shutdown | Drain toàn bộ producer trước khi đóng SDK |
| Log phát sinh sau khi logger provider đóng | Logging bridge không còn pipeline nhận log | Ghi log cuối trước khi shutdown logger provider |

Một shutdown thành công ở phía ứng dụng không phải bằng chứng tuyệt đối rằng dữ liệu đã được ghi bền vững trong backend. Khi yêu cầu độ tin cậy cao, cần theo dõi cả kết quả export, Collector queue và tình trạng tiếp nhận của backend.

## 8. Kiểm thử flush và shutdown

Nên kiểm tra vòng đời telemetry bằng exporter kiểm thử hoặc Collector thử nghiệm để xác nhận dữ liệu được gửi đúng lúc.

Một bài kiểm thử có thể thực hiện các bước:

1. Khởi tạo SDK với exporter kiểm thử.
2. Tạo một span và kết thúc span.
3. Ghi một metric measurement.
4. Ghi một log record nếu Logs SDK được bật.
5. Gọi forceFlush() trên các provider.
6. Xác nhận exporter kiểm thử đã nhận dữ liệu mong đợi.
7. Gọi shutdown() và xác nhận các thành phần đã kết thúc.
8. Xác minh ứng dụng không tiếp tục sử dụng provider đã đóng.

Các tình huống nên kiểm thử thêm:

- Exporter phản hồi chậm hơn timeout.
- Collector không sẵn sàng khi shutdown bắt đầu.
- Hàng đợi có nhiều dữ liệu hơn một batch.
- Request đang chạy khi server nhận tín hiệu dừng.
- Worker bất đồng bộ còn hoạt động trong lúc ApplicationContext đóng.
- Một provider flush thất bại nhưng các provider khác vẫn cần được shutdown.

Không chỉ kiểm tra rằng phương thức shutdown đã được gọi. Hãy kiểm tra dữ liệu đến exporter, kết quả hoàn tất, timeout và hành vi khi có lỗi.

## 9. Nguyên tắc vận hành

- Dùng batching và periodic export cho hoạt động bình thường; chỉ forceFlush tại ranh giới có mục đích rõ ràng.
- Không forceFlush trên mỗi request hoặc trong đường xử lý latency nhạy cảm.
- Dùng shutdown để kết thúc vòng đời provider và xử lý phần telemetry còn chờ.
- Chỉ shutdown sau khi request, worker và consumer đã ngừng tạo telemetry.
- Chờ kết quả bất đồng bộ với deadline hữu hạn.
- Ghi nhận timeout và lỗi export bằng kênh logging còn hoạt động.
- Đảm bảo một thành phần duy nhất sở hữu lifecycle của từng provider và exporter.
- Không tự đóng SDK do Java agent hoặc starter quản lý.
- Cấu hình graceful shutdown của ứng dụng nhỏ hơn termination grace period của nền tảng.
- Kiểm thử cả shutdown bình thường, exporter lỗi và tiến trình bị dừng khi còn công việc.

## 10. Checklist trước khi đưa vào production

- [ ] Đã xác định provider nào sở hữu traces, metrics và logs.
- [ ] Đã xác định batch processor, metric reader và exporter tương ứng.
- [ ] Đã hiểu forceFlush() chỉ đẩy dữ liệu đang chờ và SDK tiếp tục hoạt động.
- [ ] Đã hiểu shutdown() là thao tác kết thúc vòng đời provider.
- [ ] Không gọi forceFlush cho từng request.
- [ ] Đã chọn timeout flush và shutdown dựa trên ngân sách thực tế.
- [ ] Đã có quy trình ngừng nhận traffic và drain request đang chạy.
- [ ] Đã dừng scheduler, consumer và worker trước khi đóng provider.
- [ ] Đã ghi log cuối trước khi shutdown logger provider.
- [ ] Đã cấu hình Spring Boot graceful shutdown và termination grace period phù hợp.
- [ ] Đã kiểm thử exporter chậm, Collector mất kết nối và shutdown timeout.
- [ ] Đã xác minh traces, metrics và logs thực sự đến exporter trong bài kiểm thử.

## Kết luận

forceFlush() giúp đẩy telemetry đang chờ trong khi SDK vẫn tiếp tục hoạt động; shutdown() kết thúc vòng đời provider và xử lý dữ liệu còn lại trước khi giải phóng tài nguyên. Khi dừng một ứng dụng Java/Spring Boot, hãy ngừng nhận công việc mới, chờ request và worker hoàn tất, ghi log cuối, rồi shutdown các provider với deadline hữu hạn. Thứ tự này giúp giảm dữ liệu bị bỏ sót và tránh đóng exporter khi ứng dụng vẫn còn tạo telemetry.
