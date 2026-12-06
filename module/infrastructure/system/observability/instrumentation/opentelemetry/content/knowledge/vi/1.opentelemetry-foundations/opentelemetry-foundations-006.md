# Phân biệt tạo dữ liệu, thu thập, xử lý, lưu trữ và hiển thị

Khi tích hợp OpenTelemetry vào một ứng dụng Java/Spring Boot, việc thấy một dashboard có biểu đồ hoặc một trace trong giao diện quan sát được là kết quả của nhiều công đoạn nối tiếp nhau. Ứng dụng phải tạo ra telemetry; dữ liệu phải được chuyển đến nơi thu thập; các thành phần trong đường đi có thể xử lý dữ liệu; một hệ thống lưu trữ phải tiếp nhận và giữ dữ liệu; cuối cùng giao diện mới có thể truy vấn và trình bày dữ liệu đó.

Năm công đoạn này có liên quan nhưng không đồng nghĩa. Một ứng dụng có thể tạo span thành công nhưng không gửi được span. Collector có thể nhận dữ liệu nhưng loại bỏ dữ liệu vì bộ lọc hoặc giới hạn bộ nhớ. Backend có thể lưu dữ liệu nhưng dashboard không truy vấn đúng nguồn hoặc đúng khoảng thời gian. Phân biệt được từng công đoạn giúp xác định lỗi ở đúng vị trí và thiết kế một đường đi telemetry có thể vận hành ổn định.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, OpenTelemetry được dùng để tích hợp traces, metrics và logs vào ứng dụng Java/Spring Boot với ngữ cảnh thống nhất. Bài học này tập trung vào vai trò của từng công đoạn, cách chúng phối hợp qua OpenTelemetry SDK và Collector, cũng như cách kiểm tra dữ liệu từ lúc được tạo đến khi xuất hiện trên giao diện.

## 1. Bức tranh tổng thể của một đường đi telemetry

Telemetry là dữ liệu mô tả hoạt động của ứng dụng và hạ tầng. Ba tín hiệu thường gặp là:

- **Traces** mô tả đường đi của một yêu cầu qua các thành phần. Một trace gồm nhiều span có quan hệ cha-con hoặc liên kết với nhau.
- **Metrics** là các phép đo được tổng hợp theo thời gian, chẳng hạn số yêu cầu, tỷ lệ lỗi, thời gian xử lý hoặc mức sử dụng bộ nhớ.
- **Logs** ghi lại sự kiện và thông điệp tại một thời điểm. Log có thể bổ sung chi tiết mà trace hoặc metric không thể hiện.

Một đường đi phổ biến có dạng:

```mermaid
flowchart LR
    A["Ứng dụng Java / Spring Boot"] --> B["Tạo telemetry<br/>Instrumentation + API"]
    B --> C["SDK<br/>Sampler, Processor, Exporter"]
    C --> D["OpenTelemetry Collector<br/>Receiver"]
    D --> E["Processor<br/>Lọc, bổ sung, gom lô"]
    E --> F["Exporter"]
    F --> G["Backend lưu trữ"]
    G --> H["UI, truy vấn, dashboard"]
```

Đây là mô hình khái niệm. Trong triển khai thực tế, ứng dụng có thể gửi trực tiếp đến backend hoặc qua một hay nhiều Collector. Một số xử lý diễn ra ngay trong SDK, một số diễn ra ở Collector, và backend có thể tiếp tục lập chỉ mục hoặc tổng hợp dữ liệu. Không phải hệ thống nào cũng cần một thành phần độc lập cho từng ô trong sơ đồ.

| Công đoạn | Câu hỏi cần trả lời | Thành phần thường đảm nhiệm | Kết quả |
|---|---|---|---|
| Tạo dữ liệu | Hoạt động nào của ứng dụng cần được quan sát? | Instrumentation, OpenTelemetry API và SDK | Span, metric point, log record |
| Thu thập | Dữ liệu được chuyển đến đâu và bằng giao thức nào? | SDK exporter, Collector receiver, agent hoặc gateway | Dữ liệu được tiếp nhận tại một điểm |
| Xử lý | Dữ liệu cần được chuẩn hóa, lọc hoặc giảm tải ra sao? | SDK processors và Collector processors | Dữ liệu được điều chỉnh trước khi xuất |
| Lưu trữ | Dữ liệu được giữ, lập chỉ mục và truy vấn ở đâu? | Trace, metrics, logs backend | Dữ liệu có thể được truy vấn trong thời hạn lưu giữ |
| Hiển thị | Người vận hành xem và liên kết dữ liệu như thế nào? | UI, dashboard, truy vấn và cảnh báo | Trace view, biểu đồ, log explorer |

Có thể hình dung năm công đoạn bằng một câu hỏi kiểm tra riêng cho mỗi công đoạn: **đã tạo chưa, đã gửi đến nơi nhận chưa, đã qua xử lý chưa, đã được lưu chưa, và giao diện đã truy vấn đúng chưa?**

## 2. Tạo dữ liệu: biến hoạt động của ứng dụng thành telemetry

Tạo dữ liệu là công đoạn ứng dụng hoặc runtime phát ra thông tin có cấu trúc về những gì đang xảy ra. Đây là trách nhiệm của instrumentation và OpenTelemetry API/SDK. Chỉ cài Collector hoặc dựng dashboard không tự làm cho một ứng dụng có traces, metrics hay logs hữu ích.

### 2.1 Instrumentation quan sát điều gì?

Instrumentation kết nối hoạt động trong chương trình với các tín hiệu OpenTelemetry. Có ba cách thường được kết hợp:

1. **Automatic instrumentation** dùng agent hoặc thư viện tích hợp để quan sát các framework và thư viện phổ biến. Trong Spring Boot, Java agent có thể tạo span cho HTTP server/client, JDBC và một số thành phần được hỗ trợ mà không cần sửa từng lời gọi trong mã nguồn.
2. **Instrumentation qua thư viện** được framework hoặc thư viện tích hợp sẵn. Nó tạo telemetry khi ứng dụng sử dụng các API đã được instrument.
3. **Manual instrumentation** dùng OpenTelemetry API để bổ sung ngữ cảnh nghiệp vụ mà instrumentation tự động không biết, ví dụ bước tính phí, kiểm tra hạn mức hoặc xác nhận thanh toán.

Automatic instrumentation giúp dựng đường đi kỹ thuật nhanh chóng. Manual instrumentation giúp trả lời câu hỏi nghiệp vụ. Một span tên `POST /orders` có thể cho biết endpoint nào được gọi; span `checkout.authorize` có thể cho biết giai đoạn nghiệp vụ nào đang chậm. Không nên tạo span cho mọi dòng lệnh hoặc mọi phương thức nhỏ: span nên biểu diễn một đơn vị công việc có ý nghĩa để người vận hành hiểu được.

### 2.2 Traces và spans

Một **trace** đại diện cho một luồng xử lý có liên quan, thường bắt đầu từ một yêu cầu bên ngoài. Mỗi **span** đại diện cho một đơn vị công việc trong trace. Span có thể chứa:

- Tên và loại thao tác, chẳng hạn server, client, producer hoặc consumer.
- Thời điểm bắt đầu và kết thúc, từ đó xác định thời lượng.
- Trace ID và Span ID; span con còn có quan hệ với span cha.
- Attributes mô tả đối tượng hoặc kết quả, ví dụ `http.request.method`, `http.response.status_code`, `db.system.name`.
- Events ghi lại một sự kiện xảy ra trong khoảng thời gian của span.
- Status cho biết thao tác có lỗi hay không.
- Links để liên kết với span thuộc một trace khác khi quan hệ không phù hợp với mô hình cha-con.

Ví dụ, một yêu cầu tạo đơn hàng có thể tạo trace gồm span nhận HTTP request, span gọi dịch vụ tồn kho, span truy vấn cơ sở dữ liệu và span gọi cổng thanh toán. Nếu context được truyền xuyên dịch vụ, các span có thể cùng nằm trong một trace dù được tạo ở nhiều tiến trình.

### 2.3 Metrics và logs

Metrics trả lời các câu hỏi định lượng: có bao nhiêu yêu cầu, tỷ lệ lỗi là bao nhiêu, độ trễ phân vị thay đổi thế nào, hàng đợi đang dài đến mức nào. Counter phù hợp với số lượng tích lũy; histogram phù hợp với phân bố thời lượng hoặc kích thước; gauge hoặc observable gauge phù hợp với giá trị có thể tăng giảm như số kết nối đang mở.

Logs ghi lại sự kiện có nội dung cụ thể, chẳng hạn một lần từ chối thanh toán hoặc lỗi kết nối. Log có thể mang Trace ID và Span ID để người vận hành mở trace liên quan. Việc ghi log bằng SLF4J hoặc Logback tự nó chưa bảo đảm log đã trở thành OpenTelemetry log record hay đã được gửi đến backend. Cần có bridge, appender hoặc cấu hình tích hợp phù hợp với logging framework và phiên bản đang dùng.

Ba tín hiệu bổ sung cho nhau:

| Tín hiệu | Phạm vi quan sát | Câu hỏi tiêu biểu |
|---|---|---|
| Trace | Một luồng yêu cầu hoặc tác vụ | Yêu cầu đã đi qua đâu và chậm ở span nào? |
| Metric | Hành vi tổng hợp theo thời gian | Lưu lượng, độ trễ và tỷ lệ lỗi đang biến đổi ra sao? |
| Log | Sự kiện và thông điệp cụ thể | Thành phần đã ghi nhận điều gì tại thời điểm đó? |

### 2.4 Context, resource và semantic conventions

Các tín hiệu hữu ích cần có ngữ cảnh nhất quán.

**Context propagation** truyền thông tin nhận diện trace qua ranh giới tiến trình. Với W3C Trace Context, header `traceparent` thường mang Trace ID, Span ID của ngữ cảnh cha và cờ trace. Dịch vụ nhận request trích xuất context để tạo span con; khi gọi dịch vụ tiếp theo, nó chèn context hiện tại vào request. Nếu một mắt xích không trích xuất hoặc không chèn context, trace có thể bị chia thành nhiều phần rời rạc. Baggage có thể truyền thêm metadata nhỏ giữa các dịch vụ, nhưng không nên chứa mật khẩu, token, dữ liệu cá nhân hoặc giá trị nhạy cảm.

**Resource** mô tả thực thể phát ra telemetry, ví dụ dịch vụ, phiên bản, môi trường và hạ tầng chạy dịch vụ. Các thuộc tính thường dùng gồm `service.name`, `service.namespace`, `service.version` và `deployment.environment.name`. `service.name` cần ổn định và phản ánh tên ứng dụng thực tế, chẳng hạn `orders-api`; không dùng tên module học tập hoặc tên Collector thay cho tên ứng dụng.

**Semantic conventions** chuẩn hóa tên và ý nghĩa thuộc tính. Khi các dịch vụ cùng dùng quy ước cho HTTP, database, messaging và resource, backend có thể truy vấn dữ liệu nhất quán hơn. Tên thuộc tính cụ thể có thể thay đổi theo phiên bản semantic conventions; nên dùng phiên bản thư viện và quy ước thống nhất trong hệ thống.

### 2.5 Ví dụ instrumentation thủ công trong Java

Ví dụ sau tạo một span cho bước xác nhận thanh toán. Giả sử OpenTelemetry SDK đã được cấu hình hoặc Java agent đã khởi tạo OpenTelemetry toàn cục:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;

public void authorizePayment(String provider) {
    Span span = GlobalOpenTelemetry.getTracer("com.example.checkout")
        .spanBuilder("checkout.authorize")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("payment.provider", provider);
        paymentGateway.authorize();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "payment authorization failed");
        throw error;
    } finally {
        span.end();
    }
}
```

Span chỉ được gửi đi nếu nó được ghi nhận và SDK có cấu hình xuất dữ liệu. Việc gọi `startSpan()` không có nghĩa là Collector đã nhận được span. Khi thêm attributes, hãy ưu tiên thông tin có ích cho chẩn đoán; tránh đưa access token, nội dung request nhạy cảm hoặc dữ liệu định danh cá nhân vào telemetry.

Một metric có thể được ghi nhận riêng, ví dụ đếm số lần hoàn tất checkout:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

Meter meter = GlobalOpenTelemetry.getMeter("com.example.checkout");
LongCounter completed = meter.counterBuilder("checkout.completed")
    .setUnit("{checkout}")
    .build();

completed.add(1, Attributes.of(
    AttributeKey.stringKey("checkout.result"), "success"
));
```

Metric này cho biết số lượng checkout theo thuộc tính kết quả. Nếu thêm thuộc tính có quá nhiều giá trị khác nhau, chẳng hạn user ID hoặc order ID, số chuỗi thời gian có thể tăng mạnh. Đây là vấn đề cardinality và có thể làm backend tốn bộ nhớ, chi phí và thời gian truy vấn.

## 3. Thu thập dữ liệu: chuyển telemetry đến điểm tiếp nhận

Sau khi được tạo, telemetry cần rời khỏi tiến trình ứng dụng hoặc được một thành phần khác lấy về. Thu thập mô tả việc nhận và chuyển dữ liệu đến một điểm tiếp nhận; nó không đồng nghĩa với lưu trữ lâu dài.

### 3.1 SDK exporter và Collector receiver

Trong ứng dụng có OpenTelemetry SDK, exporter chuyển tín hiệu ra ngoài. Với OTLP, exporter thường gửi traces, metrics và logs đến Collector hoặc backend hỗ trợ OTLP. Collector nhận dữ liệu bằng receiver tương ứng, thường là OTLP qua gRPC hoặc HTTP.

Hai cổng mặc định thường gặp của OTLP là:

- `4317`: OTLP/gRPC.
- `4318`: OTLP/HTTP.

Client và receiver phải thống nhất giao thức, địa chỉ, TLS và xác thực. Ví dụ, cấu hình exporter dùng HTTP/protobuf phải trỏ đến endpoint HTTP của Collector. Chỉ mở cổng mạng mà không cấu hình receiver hoặc không cho phép kết nối qua network policy vẫn khiến dữ liệu không đến được nơi nhận.

### 3.2 Collector trong kiến trúc thu thập

OpenTelemetry Collector là thành phần trung gian độc lập với ứng dụng, có thể nhận telemetry từ nhiều nguồn, xử lý và xuất đến một hoặc nhiều đích. Một Collector thường được cấu hình theo ba loại thành phần:

- **Receivers** nhận dữ liệu qua OTLP hoặc các giao thức/tích hợp khác.
- **Processors** xử lý dữ liệu trước khi chuyển tiếp.
- **Exporters** gửi dữ liệu đến backend hoặc hệ thống tiếp theo.

Collector có thể chạy gần ứng dụng dưới dạng agent, sidecar hoặc daemon trên mỗi node; cũng có thể chạy tập trung dưới dạng gateway. Agent giúp nhận dữ liệu gần nguồn và giảm việc ứng dụng phải biết địa chỉ backend. Gateway thuận tiện cho việc quản lý chính sách tập trung, định tuyến và xuất dữ liệu đến nhiều đích. Hệ thống lớn có thể kết hợp hai mô hình.

Không bắt buộc mọi ứng dụng phải đi qua Collector. Ứng dụng có thể xuất trực tiếp đến một backend hỗ trợ OTLP. Collector thường hữu ích khi cần tập trung cấu hình, làm giàu resource, lọc dữ liệu, giới hạn tải hoặc đổi đích xuất mà không sửa từng ứng dụng.

### 3.3 Thu thập theo kiểu push và scrape

OTLP từ SDK thường là mô hình push: ứng dụng gửi dữ liệu đến receiver. Metrics cũng có thể được thu thập bằng scrape, trong đó một hệ thống hoặc receiver định kỳ đọc endpoint metrics của ứng dụng. Hai cách này có cách vận hành và yêu cầu mạng khác nhau. Khi thiết kế, cần xác định rõ ai chủ động kết nối, endpoint nào được mở, chu kỳ thu thập là bao lâu và dữ liệu có thể bị trễ đến mức nào.

## 4. Xử lý dữ liệu: chuẩn hóa, lọc và kiểm soát tải

Xử lý là công đoạn điều chỉnh telemetry sau khi tạo hoặc nhận dữ liệu. Mục tiêu có thể là bổ sung thuộc tính, chuẩn hóa tên resource, loại bỏ dữ liệu không cần thiết, giảm tải mạng hoặc áp dụng chính sách sampling. Xử lý có thể diễn ra trong SDK và trong Collector.

### 4.1 Xử lý trong SDK

Trong tracing, sampler quyết định span nào được ghi nhận và xuất đi. Span processor nhận span khi bắt đầu hoặc kết thúc; batch span processor gom span thành lô để xuất hiệu quả hơn. Với metrics, SDK dùng metric reader và aggregation để tạo metric point theo chu kỳ hoặc theo cách export được cấu hình. Với logs, log record processor điều phối việc xử lý và xuất log record.

Xử lý trong SDK có lợi thế là quyết định sớm, giảm dữ liệu rời khỏi tiến trình. Đổi lại, SDK chỉ nhìn thấy dữ liệu trong phạm vi ứng dụng và quyết định sampling ở đầu trace có thể được đưa ra trước khi biết toàn bộ kết quả của request.

### 4.2 Xử lý trong Collector

Collector processor hoạt động giữa receiver và exporter. Một pipeline có thể dùng các processor như:

- **memory_limiter** kiểm soát lượng dữ liệu giữ trong bộ nhớ và tạo áp lực ngược hoặc từ chối dữ liệu khi vượt giới hạn.
- **batch** gom nhiều bản ghi trước khi xuất để giảm số lần gửi.
- **attributes** thêm, cập nhật hoặc xóa thuộc tính.
- **resource** chỉnh sửa thuộc tính mô tả resource.
- **filter** loại bỏ dữ liệu theo điều kiện.
- **transform** biến đổi cấu trúc hoặc giá trị theo quy tắc.
- **tail_sampling** quyết định giữ hay loại bỏ trace dựa trên thông tin của trace đã hoàn tất.

Tên processor và tùy chọn cấu hình phụ thuộc bản phân phối Collector và phiên bản đang chạy. Chỉ bật một processor khi bản Collector có component đó; bản core và bản contrib không nhất thiết đóng gói cùng tập component.

Thứ tự processor có ý nghĩa. Nếu lọc theo một thuộc tính, thuộc tính đó phải tồn tại trước thời điểm lọc. Nếu muốn bổ sung thuộc tính resource để phân loại dữ liệu, cần bảo đảm bước bổ sung nằm trước bước định tuyến hoặc lọc sử dụng thuộc tính ấy.

### 4.3 Head sampling và tail sampling

**Head sampling** ra quyết định ở đầu trace, thường trong SDK khi span gốc bắt đầu. Ví dụ, hệ thống có thể giữ một tỷ lệ nhỏ trace bình thường để giảm chi phí. Quyết định sớm giúp giới hạn dữ liệu và tài nguyên ngay tại nguồn, nhưng không biết trước request sẽ kết thúc thành công hay thất bại.

**Tail sampling** ra quyết định sau khi Collector nhận đủ các span của trace hoặc sau một khoảng chờ được cấu hình. Chính sách có thể ưu tiên trace có lỗi, thời lượng dài hoặc thuộc tính quan trọng. Cách này giữ được nhiều trace có giá trị chẩn đoán hơn, nhưng cần bộ nhớ, thời gian chờ và định tuyến nhất quán để các span của cùng trace đến đúng nơi ra quyết định.

Khi dùng tail sampling trong môi trường phân tán, cần thiết kế cách phân phối trace sao cho các span thuộc cùng trace được xử lý cùng một nhóm Collector. Nếu span bị chia đến nhiều gateway độc lập, mỗi gateway có thể chỉ nhìn thấy một phần trace và quyết định sampling sai. Head sampling và tail sampling có thể được kết hợp, nhưng head sampling loại bỏ trace ngay từ nguồn thì Collector không thể khôi phục phần đã bị loại bỏ.

### 4.4 Bảo vệ dữ liệu và giới hạn cardinality

Telemetry có thể chứa thông tin nhạy cảm nếu instrumentation ghi nguyên URL, query, header, câu lệnh hoặc dữ liệu nghiệp vụ. Cần xác định trường nào được phép thu thập, loại bỏ hoặc che dữ liệu nhạy cảm trước khi xuất ra khỏi vùng tin cậy. Baggage cũng phải được xem là dữ liệu có thể lan truyền qua nhiều dịch vụ.

Đối với metrics, không dùng giá trị có độ biến thiên lớn làm nhãn nếu không có lý do rõ ràng. User ID, session ID, request ID và order ID thường phù hợp hơn với trace hoặc log có kiểm soát, không phù hợp làm chiều phân nhóm metric đại trà. Việc giới hạn cardinality cần được cân nhắc ngay ở bước instrumentation và tiếp tục kiểm soát trong pipeline.

## 5. Lưu trữ dữ liệu: giữ telemetry để truy vấn

Lưu trữ là trách nhiệm của backend tiếp nhận và giữ dữ liệu. Collector có thể buffer tạm thời trong quá trình xử lý hoặc gửi lại khi có lỗi, nhưng không nên được xem là kho lưu trữ telemetry dài hạn. Nếu tiến trình Collector bị dừng hoặc dữ liệu vượt khả năng buffer, dữ liệu có thể mất tùy cấu hình.

Các hệ thống lưu trữ thường chuyên biệt theo tín hiệu:

- Trace backend lưu span và quan hệ giữa các span, hỗ trợ tìm trace theo thời gian, service, duration hoặc thuộc tính được lập chỉ mục.
- Metrics backend lưu chuỗi thời gian và hỗ trợ truy vấn, tổng hợp, tính rate hoặc percentile.
- Logs backend lưu log record, hỗ trợ tìm kiếm theo thời gian, nội dung và thuộc tính.

Một nền tảng quan sát có thể cung cấp cả ba loại lưu trữ trong cùng sản phẩm; cũng có thể ghép nhiều backend chuyên biệt. Ví dụ thường gặp gồm Jaeger hoặc Grafana Tempo cho traces, Prometheus hoặc Grafana Mimir cho metrics, và Loki hoặc Elasticsearch cho logs. Đây là các lựa chọn triển khai, không phải thành phần bắt buộc của OpenTelemetry.

Khi thiết kế lưu trữ, cần quyết định:

- **Retention**: dữ liệu được giữ bao lâu và có chính sách xóa hoặc archive nào.
- **Indexing**: thuộc tính nào được lập chỉ mục để truy vấn nhanh.
- **Dung lượng và chi phí**: lưu lượng, kích thước bản ghi, sampling và thời hạn lưu giữ ảnh hưởng trực tiếp đến chi phí.
- **Độ sẵn sàng**: backend có cần replication, backup và khả năng phục hồi hay không.
- **Phân quyền**: ai được xem traces, metrics và logs của môi trường hoặc dịch vụ nào.

Sampling ở SDK hoặc Collector làm thay đổi tập trace được lưu. Retention ở backend quyết định dữ liệu đã lưu còn truy vấn được trong bao lâu. Hai chính sách này giải quyết hai vấn đề khác nhau.

## 6. Hiển thị dữ liệu: biến dữ liệu đã lưu thành thông tin có thể hành động

Hiển thị là công đoạn người vận hành tương tác với dữ liệu đã được backend lưu và cung cấp qua truy vấn. Dashboard, trace explorer, log explorer và cảnh báo đều thuộc lớp này. Giao diện không tự tạo telemetry; nó chỉ có thể trình bày dữ liệu mà nguồn truy vấn trả về.

Một số cách liên kết thường dùng:

- Từ metric về tỷ lệ lỗi hoặc độ trễ, mở một trace đại diện để xem span nào có vấn đề.
- Từ log có Trace ID và Span ID, mở trace liên quan để hiểu thứ tự xử lý.
- Từ trace, chuyển sang các log cùng trace hoặc metric trong cùng khoảng thời gian để so sánh với trạng thái chung của dịch vụ.
- Dùng exemplar hoặc liên kết tương đương, nếu metrics backend và UI hỗ trợ, để nối một điểm đo với trace mẫu.

Để liên kết hiệu quả, các tín hiệu phải có resource nhất quán, đồng hồ hệ thống đủ đồng bộ và các ID ngữ cảnh được giữ nguyên qua quá trình xuất. Nếu log không mang trace context, trace UI và log UI có thể vẫn hoạt động riêng lẻ nhưng khó điều hướng từ cái này sang cái kia.

Dashboard cần thể hiện đơn vị, khoảng thời gian, bộ lọc service và môi trường rõ ràng. Một biểu đồ không có dữ liệu có thể do ứng dụng chưa tạo metric, exporter không gửi, Collector không nhận, backend chưa lưu, truy vấn chọn sai tên metric hoặc dashboard đang lọc nhầm service. Vì vậy, kiểm tra từng công đoạn sẽ hiệu quả hơn việc chỉ sửa dashboard.

## 7. Ví dụ đường đi telemetry cho ứng dụng Spring Boot

Giả sử có dịch vụ `orders-api` chạy Spring Boot. Java agent tự động instrument HTTP server, HTTP client và JDBC; nhóm phát triển bổ sung span cho bước xác nhận đơn hàng. Ứng dụng xuất OTLP đến Collector trong mạng nội bộ.

### 7.1 Cấu hình ứng dụng gửi OTLP

Ví dụ chạy ứng dụng với OpenTelemetry Java agent:

```bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Các biến môi trường minh họa:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging
```

Endpoint phải trỏ đến địa chỉ mà ứng dụng thực sự truy cập được. Ví dụ trên dùng OTLP/HTTP và cổng 4318. Nếu dùng OTLP/gRPC, cần cấu hình endpoint và protocol tương ứng với receiver gRPC, thường ở cổng 4317. Trong môi trường production, cần cấu hình TLS, xác thực, network policy và quyền truy cập phù hợp; không nên mở receiver không xác thực ra mạng công cộng.

Java agent có thể tự tạo telemetry cho các thư viện được hỗ trợ. Để có dữ liệu nghiệp vụ, ứng dụng vẫn cần bổ sung instrumentation thủ công ở các điểm quan trọng. Cần kiểm tra phiên bản agent, các instrumentation có bật hay không và exporter nào được cấu hình cho từng tín hiệu.

### 7.2 Cấu hình Collector tối giản để kiểm tra đường đi

Cấu hình sau nhận OTLP cho cả ba tín hiệu, giới hạn bộ nhớ, gom lô và xuất ra debug exporter để kiểm tra. Debug exporter phù hợp cho thử nghiệm; khi triển khai thật, thay nó bằng exporter của backend cần sử dụng.

```yaml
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
    limit_mib: 400
    spike_limit_mib: 100
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  debug:
    verbosity: basic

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
```

Collector chỉ chạy được cấu hình nếu bản phân phối có các component được khai báo. Khi chạy container, cần ánh xạ cổng phù hợp và đặt ứng dụng với Collector trong mạng có thể kết nối. Trong môi trường nhiều replica, các giới hạn bộ nhớ phải được tính theo tài nguyên thực tế của từng Collector.

Khi ứng dụng phát telemetry, có thể lần theo đường đi:

1. Java agent hoặc instrumentation thủ công tạo span, metric point và log record.
2. SDK áp dụng sampler và processor phù hợp, sau đó exporter gửi OTLP.
3. OTLP receiver của Collector tiếp nhận dữ liệu.
4. Processor áp dụng giới hạn bộ nhớ và gom lô.
5. Debug exporter in thông tin telemetry ra log của Collector.
6. Khi đã xác nhận dữ liệu đến Collector, cấu hình exporter backend để gửi dữ liệu đến kho lưu trữ.
7. UI truy vấn backend và hiển thị trace, metric hoặc log.

Debug exporter chỉ xác nhận Collector đã xử lý đến bước exporter debug. Nó không chứng minh dữ liệu đã được lưu vào backend hay xuất hiện trên dashboard.

### 7.3 Theo dõi một request xuyên dịch vụ

Giả sử client gửi request tạo đơn hàng đến `orders-api`. HTTP server instrumentation tạo server span và trích xuất `traceparent` từ request. Khi `orders-api` gọi `inventory-api`, HTTP client instrumentation tạo client span và chèn context hiện tại vào request tiếp theo. `inventory-api` trích xuất context để tạo span server cùng trace. Khi truy vấn database, instrumentation JDBC tạo span tương ứng.

Trong quá trình này, ứng dụng có thể tăng metric số đơn hàng hoàn tất và ghi log khi xác nhận đơn hàng thất bại. Nếu log record được tích hợp trace context, log mang cùng Trace ID với trace. Backend lưu các tín hiệu, còn giao diện cho phép người vận hành mở trace để xem span database hoặc lời gọi dịch vụ gây chậm, rồi đối chiếu với log và metric cùng thời điểm.

Nếu `inventory-api` không nhận được context, nó có thể tạo trace mới. Khi đó, mỗi dịch vụ vẫn có telemetry riêng nhưng người vận hành không nhìn thấy một trace xuyên dịch vụ. Đây là dấu hiệu cần kiểm tra propagation, proxy/gateway và cấu hình instrumentation ở ranh giới HTTP hoặc messaging.

## 8. Chẩn đoán khi dữ liệu không xuất hiện

Không có dữ liệu trên dashboard chưa đủ để kết luận instrumentation bị lỗi. Hãy kiểm tra lần lượt từ nguồn đến giao diện:

| Dấu hiệu | Công đoạn cần kiểm tra | Câu hỏi và cách xác minh |
|---|---|---|
| Không có span hoặc metric ngay trong ứng dụng | Tạo dữ liệu | Agent đã được nạp chưa? Instrumentation có hỗ trợ thư viện đang dùng không? Manual span có được kết thúc và metric có được ghi nhận không? |
| Ứng dụng báo lỗi export hoặc timeout | Thu thập | Endpoint, cổng, protocol, DNS, TLS, xác thực và network policy có đúng không? |
| Collector không nhận dữ liệu | Thu thập | Receiver đã bật trong pipeline chưa? Ứng dụng có gửi đúng signal và đúng địa chỉ không? |
| Collector nhận nhưng dữ liệu không đi tiếp | Xử lý | Processor có filter hoặc sampling loại dữ liệu không? Có lỗi exporter, giới hạn bộ nhớ hoặc hàng đợi đầy không? |
| Collector export thành công nhưng backend không tìm thấy dữ liệu | Lưu trữ | Exporter có trỏ đúng backend và tenant không? Backend có từ chối dữ liệu hoặc áp dụng retention/indexing không? |
| Backend có dữ liệu nhưng dashboard trống | Hiển thị | Datasource, khoảng thời gian, tên metric, bộ lọc service và truy vấn có đúng không? |
| Trace bị tách giữa các dịch vụ | Tạo dữ liệu và thu thập | W3C Trace Context có được trích xuất và chèn ở mỗi ranh giới không? Có proxy hoặc messaging consumer làm mất context không? |
| Log không mở được trace liên quan | Tạo dữ liệu và hiển thị | Log có Trace ID/Span ID không? Backend và UI có cấu hình liên kết đúng không? |

Một quy trình thực tế là xác nhận trước một tín hiệu đơn giản ở nguồn, sau đó kiểm tra receiver và exporter của Collector, rồi kiểm tra backend bằng truy vấn trực tiếp trước khi xem dashboard. Cách làm này thu hẹp phạm vi lỗi và tránh nhầm vấn đề hiển thị với vấn đề thu thập.

## 9. Những nhầm lẫn cần tránh

- **Instrumentation không phải Collector.** Instrumentation tạo telemetry trong ứng dụng; Collector nhận và chuyển tiếp telemetry.
- **Exporter không phải backend.** Exporter là thành phần gửi dữ liệu; backend là nơi tiếp nhận, lưu trữ và phục vụ truy vấn.
- **Collector không mặc nhiên là kho lưu trữ.** Collector có thể buffer tạm thời nhưng cần backend để giữ dữ liệu lâu dài.
- **Sampling không phải retention.** Sampling quyết định dữ liệu nào được giữ lại trước hoặc trong pipeline; retention quyết định dữ liệu đã lưu tồn tại bao lâu.
- **Có log không đồng nghĩa có trace.** Logging framework có thể ghi thông điệp mà không tạo span hoặc không mang trace context.
- **Có telemetry không đồng nghĩa có dashboard.** Backend, datasource, truy vấn và bộ lọc hiển thị đều phải được cấu hình đúng.
- **Có trace ở một dịch vụ không bảo đảm có trace xuyên dịch vụ.** Context propagation phải hoạt động tại mọi ranh giới giao tiếp.

Khi thiết kế hệ thống, hãy xác định rõ nơi tạo từng tín hiệu, đường truyền đến Collector, các bước xử lý, backend lưu trữ và cách người vận hành truy vấn. Việc phân định trách nhiệm theo năm công đoạn giúp kiểm soát chất lượng dữ liệu, chi phí và khả năng chẩn đoán của hệ thống OpenTelemetry.
