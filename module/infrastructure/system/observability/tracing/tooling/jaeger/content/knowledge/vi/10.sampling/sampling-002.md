# Lấy mẫu ở đầu trace (head sampling) tại OpenTelemetry SDK

Head sampling là cách quyết định giữ hay bỏ một trace ngay khi span gốc bắt đầu được tạo. OpenTelemetry SDK thực hiện quyết định này trước khi biết toàn bộ thời lượng, trạng thái hoặc kết quả của request. Nếu trace được chọn, các span con có thể tiếp tục ghi dữ liệu và xuất qua OTLP tới Jaeger v2. Nếu trace bị loại, SDK thường không ghi và không xuất các span thuộc trace đó.

Với Jaeger v2, sampling ở đầu trace nằm chủ yếu ở phía ứng dụng hoặc OpenTelemetry SDK/Java Agent. Jaeger nhận những span đã được xuất tới OTLP receiver; Jaeger không thể khôi phục span mà SDK đã loại trước khi gửi. Vì vậy, cần chọn sampler và tỷ lệ lấy mẫu tại nơi tạo trace, đồng thời bảo đảm các dịch vụ truyền trace context đúng cách để quyết định được giữ nhất quán qua ranh giới dịch vụ.

## 1. Head sampling hoạt động ở thời điểm nào?

Khi ứng dụng bắt đầu một thao tác có instrument, SDK tạo span gốc. Sampler được gọi ngay lúc này để quyết định span có được ghi nhận và đánh dấu sampled hay không. Quyết định được phản ánh trong trace flags của context và có thể được truyền tới các dịch vụ phía sau.

~~~text
Request đến ứng dụng
        |
        v
Tạo root span
        |
        v
OpenTelemetry SDK gọi sampler
        |
        +---- DROP ----------------------> Không ghi / không xuất trace
        |
        +---- RECORD_AND_SAMPLE
                    |
                    v
              Ghi span và events
                    |
                    v
              Inject trace context
                    |
                    v
          Các dịch vụ downstream
                    |
                    v
                 OTLP
                    |
                    v
                Jaeger v2
~~~

Head sampling có các đặc điểm:

- Quyết định được đưa ra sớm, trước khi request hoàn tất.
- SDK có thể bỏ phần lớn trace ngay tại ứng dụng, giảm dữ liệu cần serialize, truyền qua mạng và lưu trữ.
- Các span con cần kế thừa quyết định từ parent để không làm một trace bị chia thành những phần được lấy mẫu và bị loại một cách ngẫu nhiên.
- Sampler không biết trước request có chậm, lỗi hoặc vượt ngưỡng latency hay không.

Ví dụ, nếu tỷ lệ lấy mẫu root trace là 10%, một trace được chọn sẽ tiếp tục mang cờ sampled qua các dịch vụ có context propagation đúng. Một trace bị loại sẽ không tự nhiên xuất hiện trở lại ở Jaeger chỉ vì span con có lỗi.

## 2. Sampling decision và trace flags

OpenTelemetry sampler trả về quyết định cho span khi span được tạo. Trong hoạt động thông thường, hai kết quả dễ gặp nhất là:

| Quyết định | Ý nghĩa | Kết quả quan sát |
| --- | --- | --- |
| **DROP** | Không ghi nhận span | Span không được export tới Jaeger |
| **RECORD_AND_SAMPLE** | Ghi nhận span và đánh dấu sampled | Span được ghi và có thể được SpanProcessor/exporter gửi đi |

OpenTelemetry SDK còn định nghĩa quyết định **RECORD_ONLY** cho trường hợp cần ghi span nhưng không đặt sampled flag. Đây là lựa chọn nâng cao; khi dùng sampler tùy chỉnh, cần kiểm tra cách SDK và SpanProcessor xử lý quyết định này. Với cấu hình head sampling phổ biến, hãy tập trung phân biệt trace bị DROP với trace được RECORD_AND_SAMPLE.

Với W3C Trace Context, trường **traceparent** chứa trace ID, parent span ID và trace flags. Bit thấp nhất của trace flags biểu thị sampled:

- **00**: sampled bit không được đặt.
- **01**: sampled bit được đặt.

Ví dụ minh họa:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
                                                           ^^
                                                           sampled
~~~

Trace flags là tín hiệu được truyền trong context, không phải bằng chứng rằng mọi backend chắc chắn đã lưu span. Exporter có thể lỗi, Collector có thể lọc dữ liệu hoặc storage có thể từ chối ghi. Khi điều tra, cần kiểm tra cả quyết định sampling ở SDK và các chặng OTLP sau đó.

## 3. Các sampler thường dùng trong OpenTelemetry

OpenTelemetry SDK cung cấp các sampler cơ bản:

| Sampler | Cách hoạt động | Trường hợp sử dụng |
| --- | --- | --- |
| **AlwaysOn** | Chọn mọi span gốc | Local development hoặc kiểm thử với lưu lượng nhỏ |
| **AlwaysOff** | Loại mọi span gốc | Tắt tracing tạm thời hoặc kiểm thử cấu hình |
| **TraceIdRatioBased** | Chọn root trace theo một tỷ lệ dựa trên trace ID | Giới hạn lượng trace ở mức ổn định |
| **ParentBased** | Quyết định dựa trên sampling decision của parent; dùng sampler riêng cho root | Giữ quyết định nhất quán qua nhiều dịch vụ |

Trong phần lớn hệ thống phân tán, nên dùng **ParentBased** bọc quanh sampler dành cho root. Ví dụ **ParentBased(TraceIdRatioBased(0.10))** chọn khoảng 10% trace mới bắt đầu tại dịch vụ gốc, rồi giữ quyết định đó cho các span con có parent context hợp lệ.

**TraceIdRatioBased** dùng trace ID để đưa ra lựa chọn có tính xác định. Cùng một trace ID và cùng tỷ lệ thường cho cùng kết quả, giúp giảm khả năng các dịch vụ độc lập đưa ra quyết định khác nhau khi chúng cùng đánh giá một root trace. Tỷ lệ là xác suất mục tiêu trên tập trace đủ lớn; số trace thực tế trong một khoảng thời gian ngắn có thể lệch đáng kể.

Không nên đặt sampler **TraceIdRatioBased** độc lập trên mọi span mà không xét parent. Khi đó, mỗi dịch vụ có thể tự quyết định lấy hoặc bỏ span của mình, tạo ra trace thiếu một số nhánh. **ParentBased** giải quyết vấn đề này bằng cách tôn trọng sampled flag của parent.

## 4. ParentBased giữ trace nhất quán như thế nào?

Một trace phân tán có thể đi qua nhiều tiến trình. Dịch vụ đầu tiên thường tạo root span và quyết định sampling. Khi context được inject vào request hoặc message, các dịch vụ downstream extract parent context rồi tạo span con.

Sampler ParentBased thường áp dụng các nhánh:

| Loại parent context | Quyết định thường dùng |
| --- | --- |
| Không có parent (root span) | Gọi root sampler đã cấu hình |
| Remote parent sampled | Sample span con |
| Remote parent not sampled | Không sample span con |
| Local parent sampled | Sample span con |
| Local parent not sampled | Không sample span con |

Ví dụ: dịch vụ API chọn một trace và đánh dấu sampled. Trace context được truyền qua W3C **traceparent** tới dịch vụ checkout, inventory và payment. Các SDK downstream dùng ParentBased sẽ tiếp tục ghi span của trace đó dù mỗi dịch vụ có tỷ lệ root sampler riêng. Chúng không lấy mẫu lại một cách độc lập đối với span đã có parent.

Ngược lại, nếu API loại trace và gửi context không sampled, các dịch vụ downstream dùng ParentBased sẽ tôn trọng quyết định đó. Đây là hành vi mong muốn để giữ một trace có quyết định nhất quán.

Nếu propagation bị đứt, dịch vụ downstream có thể không nhận ra parent và tạo một root span mới. Khi đó, sampler root của dịch vụ downstream được gọi độc lập. Trong Jaeger, trace có thể bị tách thành hai trace ID hoặc chỉ còn một phần của luồng request. Vì vậy, sampling và context propagation cần được cấu hình cùng nhau.

## 5. Cấu hình head sampling bằng biến môi trường

OpenTelemetry SDK hỗ trợ cấu hình sampler qua các biến môi trường chuẩn:

| Biến | Ý nghĩa |
| --- | --- |
| **OTEL_TRACES_SAMPLER** | Tên sampler |
| **OTEL_TRACES_SAMPLER_ARG** | Tham số của sampler, thường là tỷ lệ cho TraceIdRatioBased |

Ví dụ cấu hình Java Agent để chọn khoảng 10% root trace và giữ quyết định của parent:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio \
OTEL_TRACES_SAMPLER_ARG=0.10 \
OTEL_SERVICE_NAME=checkout \
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317 \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
java -javaagent:opentelemetry-javaagent.jar -jar checkout.jar
~~~

Trên Windows PowerShell:

~~~powershell
$env:OTEL_TRACES_SAMPLER = "parentbased_traceidratio"
$env:OTEL_TRACES_SAMPLER_ARG = "0.10"
$env:OTEL_SERVICE_NAME = "checkout"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
java -javaagent:opentelemetry-javaagent.jar -jar checkout.jar
~~~

Tên **parentbased_traceidratio** kết hợp ParentBased với TraceIdRatioBased cho root. Giá trị **0.10** là tỷ lệ 10%; giá trị phải nằm trong khoảng từ 0.0 đến 1.0. Giá trị 0.0 loại toàn bộ root trace, còn 1.0 chọn mọi root trace. Khi thay đổi tỷ lệ, hãy triển khai đồng bộ theo chính sách môi trường và theo dõi lưu lượng thực tế.

Nếu dùng system properties thay vì biến môi trường, Java Agent hỗ trợ các tên thuộc tính tương ứng với tiền tố **otel.**. Ví dụ:

~~~bash
java \
  -Dotel.traces.sampler=parentbased_traceidratio \
  -Dotel.traces.sampler.arg=0.10 \
  -javaagent:opentelemetry-javaagent.jar \
  -jar checkout.jar
~~~

Đừng nhầm **OTEL_TRACES_SAMPLER_ARG** với tỷ lệ áp dụng cho mọi span. Với ParentBased, tỷ lệ được dùng ở root; span có parent sẽ tuân theo quyết định của parent.

## 6. Cấu hình sampler trực tiếp trong Java SDK

Khi ứng dụng tự quản lý OpenTelemetry SDK, có thể cấu hình sampler bằng Java API. Ví dụ:

~~~java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

public final class TelemetryConfig {
    public static SdkTracerProvider createTracerProvider() {
        Sampler sampler = Sampler.parentBased(
            Sampler.traceIdRatioBased(0.10)
        );

        OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://localhost:4317")
            .build();

        return SdkTracerProvider.builder()
            .setSampler(sampler)
            .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
            .build();
    }
}
~~~

Đoạn code chỉ minh họa phần sampler và exporter. Ứng dụng cần đăng ký **SdkTracerProvider** vào **OpenTelemetrySdk**, dùng tracer từ SDK đó và đóng provider khi tiến trình kết thúc để flush dữ liệu còn trong batch. Nếu dùng Java Agent hoặc Spring Boot Starter đã quản lý SDK, không tạo thêm provider độc lập chỉ để đặt sampler; hãy cấu hình sampler qua cơ chế mà agent/starter hỗ trợ.

Một số điểm cần lưu ý:

- Sampler được gắn vào TracerProvider lúc khởi tạo; thay đổi biến môi trường sau khi tiến trình chạy không tự thay đổi sampler.
- Không khởi tạo một TracerProvider mới cho từng request.
- Cùng một ứng dụng nên có một cấu hình sampling rõ ràng cho các tracer dùng chung.
- Nếu ứng dụng có nhiều pipeline hoặc nhiều provider, cần hiểu mỗi provider có thể có sampler và exporter riêng.

## 7. Chọn tỷ lệ sampling theo lưu lượng và ngân sách

Tỷ lệ lấy mẫu cần được chọn dựa trên số request, số span trung bình mỗi trace, kích thước span và thời gian lưu. Không nên chọn một con số chỉ vì nó phổ biến ở hệ thống khác.

Một phép ước lượng đơn giản:

\[
\text{Span/ngày} =
\text{Request/giây} \times 86\,400
\times \text{Span/trace trung bình}
\times \text{Sampling ratio}
\]

Ví dụ, một dịch vụ nhận 100 request/giây, mỗi trace có trung bình 8 span và tỷ lệ lấy mẫu 10%:

\[
100 \times 86\,400 \times 8 \times 0.10
= 6\,912\,000\ \text{span/ngày}
\]

Đây là số span ước tính được chọn trước khi tính retry, trace nhiều dịch vụ, kích thước attributes/events, overhead giao thức, processor và retention. Cần dùng số liệu thực tế từ SDK/Collector để dự toán dung lượng.

Các yếu tố cần xem xét:

- **Tải đầu vào:** số request hoặc message mỗi giây và mức tăng đột biến.
- **Kích thước trace:** số span, event và attributes trung bình.
- **Ngân sách storage:** dung lượng, thời gian retention, chỉ mục và chi phí truy vấn.
- **Mức độ quan trọng:** dịch vụ thanh toán, đăng nhập hoặc xử lý dữ liệu trọng yếu có thể cần chính sách quan sát khác dịch vụ ít rủi ro.
- **Môi trường:** development thường có thể lấy mẫu 100%; production cần tỷ lệ phù hợp với tải và mục tiêu vận hành.
- **Tính nhất quán:** các dịch vụ cần truyền parent context và áp dụng ParentBased để tránh trace bị cắt đoạn.

Sampling ratio không bảo đảm chính xác một phần mười request trong từng phút. Nó là xác suất mục tiêu trên tập trace; khi số lượng nhỏ, tỷ lệ thực tế có thể dao động. Khi đánh giá, nên quan sát trong khoảng thời gian đủ dài và đối chiếu với lưu lượng request thực.

## 8. Head sampling không biết trước lỗi hoặc độ trễ

Head sampler đưa ra quyết định lúc span bắt đầu. Tại thời điểm đó, SDK chưa biết request sẽ mất bao lâu, kết thúc với status nào hoặc có exception hay không. Vì vậy:

- Không thể dùng head sampling đơn giản để chỉ giữ trace có status ERROR.
- Không thể bảo đảm giữ trace chậm hơn một ngưỡng latency chưa biết tại thời điểm bắt đầu.
- Một trace bị DROP ở SDK không tới Jaeger hoặc Collector để được phân tích sau đó.
- Tăng tỷ lệ sampling giúp tăng khả năng quan sát nhưng cũng tăng chi phí thu thập, truyền và lưu dữ liệu.

Nếu yêu cầu là giữ trace lỗi hoặc trace chậm, có thể cân nhắc tail sampling ở OpenTelemetry Collector. Khi đó, SDK phải xuất đủ trace tới Collector để Collector chờ các span cần thiết rồi mới quyết định giữ hay bỏ. Nếu head sampler đã DROP trace ở ứng dụng, tail sampler không có dữ liệu để khôi phục.

Tail sampling cũng cần định tuyến các span cùng trace tới cùng một Collector instance hoặc một tầng có cơ chế gom trace phù hợp. Nếu các span của cùng trace bị phân tán tới nhiều nơi không chia sẻ trạng thái sampling, quyết định cuối có thể thiếu dữ liệu. Head sampling và tail sampling giải quyết hai mục tiêu khác nhau; hãy lựa chọn dựa trên ngân sách và yêu cầu điều tra.

## 9. Kiểm tra sampling trong Jaeger và pipeline OTLP

Khi thay đổi sampler, hãy xác minh ở nhiều lớp:

1. Xác nhận biến **OTEL_TRACES_SAMPLER** và **OTEL_TRACES_SAMPLER_ARG** có mặt trong đúng tiến trình.
2. Gửi một tập request đủ lớn để quan sát tỷ lệ trace xuất hiện.
3. Kiểm tra span được export tới OTLP receiver của Jaeger hoặc Collector.
4. Tìm trace theo service và khoảng thời gian trong Jaeger UI.
5. So sánh số request ở ứng dụng với số trace được lưu, có tính đến tỷ lệ sampling.
6. Nếu trace có nhiều dịch vụ, kiểm tra các span downstream có cùng trace ID và quyết định sampled nhất quán.

Không nên chỉ dùng số trace hiển thị trong Jaeger để kết luận sampler hoạt động đúng. Dữ liệu có thể bị mất ở exporter, mạng, receiver, processor hoặc storage. Theo dõi metric của SDK/Collector, log exporter và số span accepted/refused/sent/failed để phân biệt sampling có chủ đích với lỗi truyền dữ liệu.

Ví dụ tình huống: API nhận 10.000 request, cấu hình tỷ lệ root 10%. Về lý thuyết khoảng 1.000 trace được chọn. Nếu chỉ có 600 trace trong Jaeger, cần kiểm tra request nào được SDK chọn, exporter có gửi thành công không, Collector có filter hoặc sampling thêm không và storage có từ chối ghi không. Không tự động tăng tỷ lệ lên 20% trước khi xác định nguyên nhân chênh lệch.

## 10. Các lỗi head sampling thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không có trace trong Jaeger | Sampler đặt AlwaysOff hoặc tỷ lệ bằng 0 | Kiểm tra sampler và tham số arg |
| Chỉ thấy một phần dịch vụ trong trace | Propagation bị đứt hoặc downstream không dùng ParentBased | Kiểm tra W3C propagator và cấu hình SDK ở từng dịch vụ |
| Trace lỗi không xuất hiện | Root trace bị loại trước khi biết kết quả lỗi | Tăng tỷ lệ có kiểm soát hoặc cân nhắc tail sampling |
| Tỷ lệ trace dao động mạnh theo phút | Số request trong cửa sổ đo nhỏ | Đo trong khoảng thời gian dài hơn và so sánh với request count |
| Biến sampling thay đổi nhưng hành vi không đổi | Tiến trình chưa restart hoặc SDK được cấu hình bằng code ghi đè biến môi trường | Kiểm tra cấu hình hiệu lực và khởi động lại workload |
| Một số trace có trace ID khác nhau ở downstream | Không extract được parent context hoặc tạo root span mới | Kiểm tra header traceparent qua HTTP/message broker |
| Jaeger ít trace hơn số span được chọn | Exporter lỗi, Collector lọc, storage lỗi hoặc truy vấn sai khoảng thời gian | Kiểm tra log và metric ở từng chặng OTLP |

Khi dùng Java Agent, kiểm tra log khởi động để chắc chắn agent đã nạp đúng cấu hình. Khi dùng SDK thủ công, kiểm tra nơi tạo TracerProvider và xác nhận sampler thực tế đã được truyền vào builder. Nếu một thư viện tự cấu hình SDK khác, hãy xác định provider nào đang tạo span trước khi thay đổi cấu hình.

## 11. Bài thực hành

Tạo một ứng dụng Java có endpoint HTTP và gửi trace qua OTLP tới Jaeger v2. Chạy thử cùng một tập request với các cấu hình:

1. **AlwaysOn:** gửi 100 request và quan sát toàn bộ trace.
2. **AlwaysOff:** gửi 100 request và xác nhận trace không được export từ SDK.
3. **ParentBased(TraceIdRatioBased(0.10)):** gửi một tập request lớn hơn, ước lượng tỷ lệ trace được chọn và so sánh với mục tiêu 10%.
4. Tạo một dịch vụ downstream nhận trace context từ dịch vụ đầu tiên. Xác nhận span con tuân theo sampled flag của parent.
5. Tắt propagation ở downstream rồi gửi request mới. Quan sát trace ID và sampling decision thay đổi khi downstream tạo root span độc lập.
6. Cố ý tạo một request chậm hoặc lỗi. Xác nhận head sampling không thể biết trước kết quả này khi quyết định ở root span.
7. Nếu có Collector hỗ trợ tail sampling, thử gửi trace với SDK sampling phù hợp rồi so sánh cách giữ trace lỗi/chậm với head sampling.

Người học hoàn thành khi giải thích được thời điểm sampler được gọi, phân biệt DROP và RECORD_AND_SAMPLE, cấu hình được ParentBased cùng TraceIdRatioBased, đọc sampled flag trong trace context, ước lượng lượng span theo tỷ lệ và xác định được vì sao trace lỗi có thể không xuất hiện trong Jaeger.

## 12. Tài liệu tham khảo

- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/): khái niệm head sampling, parent-based và trace ID ratio.
- [OpenTelemetry – Trace SDK sampling specification](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling): quyết định sampler và hành vi ghi span.
- [OpenTelemetry – SDK environment variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): OTEL_TRACES_SAMPLER và OTEL_TRACES_SAMPLER_ARG.
- [OpenTelemetry Java – Samplers](https://opentelemetry.io/docs/languages/java/sdk/#sampler): cấu hình sampler trong Java SDK.
- [W3C – Trace Context](https://www.w3.org/TR/trace-context/): traceparent và trace flags.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): nhận trace OTLP và truy vấn dữ liệu trong Jaeger UI.
