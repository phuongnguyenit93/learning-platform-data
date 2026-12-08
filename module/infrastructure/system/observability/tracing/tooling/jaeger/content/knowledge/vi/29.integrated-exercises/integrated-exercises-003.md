# Bổ sung span nghiệp vụ và tìm trace bằng thuộc tính có ý nghĩa

Trace mặc định cho biết service nào gọi service nào, span mất bao lâu và lỗi xuất hiện ở đâu. Nhưng khi điều tra một quy trình nghiệp vụ, chỉ có tên service, HTTP route và status code thường chưa đủ. Người vận hành cần biết span đó đang xử lý đơn hàng nào trong môi trường thử nghiệm, đang ở bước xác nhận thanh toán hay giữ hàng, đang dùng phương thức thanh toán nào và kết quả nghiệp vụ là gì.

Bổ sung span nghiệp vụ nghĩa là tạo các span có tên phản ánh hoạt động quan trọng và gắn attributes có ý nghĩa để giải thích ngữ cảnh xử lý. Sau khi telemetry được gửi qua OTLP đến Jaeger v2, người vận hành có thể mở trace để xem timeline và tìm các trace theo những thuộc tính đã được storage/query hỗ trợ. Việc này cần thiết kế cẩn thận: attributes phải có ý nghĩa ổn định, không chứa bí mật hoặc dữ liệu cá nhân không cần thiết, và không tạo cardinality hay chi phí index vượt khả năng vận hành.

Bài thực hành dùng một luồng đặt hàng gồm checkout, inventory và payment. Mục tiêu là instrument các bước nghiệp vụ, gửi trace đến Jaeger, tìm một giao dịch thử bằng thuộc tính phù hợp và lần theo span chậm hoặc lỗi.

## 1. Mục tiêu và kiến trúc bài lab

Sau bài thực hành, người học có thể:

- Phân biệt Resource attributes, Span attributes và Span events.
- Chọn tên span và thuộc tính nghiệp vụ ổn định.
- Bổ sung span thủ công bằng OpenTelemetry API trong Java.
- Giữ trace context xuyên qua lời gọi HTTP/gRPC.
- Gửi trace qua OTLP đến Jaeger v2.
- Tìm trace theo service, operation và attributes được hỗ trợ.
- Mở trace để xác định bước nghiệp vụ chậm hoặc thất bại.
- Kiểm soát dữ liệu nhạy cảm và cardinality.

Mô hình minh họa:

~~~text
Client
  |
  v
checkout-service
  |  span: checkout.submit
  |
  +----> inventory-service
  |        span: inventory.reserve
  |
  +----> payment-service
           span: payment.authorize
                 |
                 v
             Payment provider

Các service export OTLP
          |
          v
   Jaeger v2 receiver
          |
     trace pipeline
          |
          v
     Trace storage
          |
          v
      Jaeger Query/UI
~~~

Mỗi service tạo span riêng nhưng cùng tham gia một distributed trace khi context propagation hoạt động. Jaeger v2 tiếp nhận trace qua OTLP theo receiver được cấu hình. Storage backend và Query service chịu trách nhiệm lưu, tìm và trả trace; khả năng tìm kiếm từng attribute phụ thuộc cấu hình backend, mapping/index và phiên bản triển khai.

## 2. Xác định câu hỏi nghiệp vụ trước khi thêm attributes

Không nên thêm hàng chục attributes chỉ vì SDK cho phép. Hãy bắt đầu từ câu hỏi mà người trực vận hành cần trả lời:

- Đơn hàng thử nghiệm nào gặp lỗi?
- Lỗi xuất hiện ở checkout, inventory hay payment?
- Phương thức thanh toán nào đang có latency cao?
- Kết quả nghiệp vụ là accepted, declined hay inventory_unavailable?
- Service version nào tạo ra hành vi bất thường?
- Một request đã retry bao nhiêu lần?
- Lời gọi downstream nào chiếm phần lớn thời gian?

Mỗi câu hỏi cần một field hoặc span riêng có ý nghĩa rõ ràng. Ví dụ, tên span có thể là checkout.submit, inventory.reserve và payment.authorize. Attributes có thể gồm app.order.id, app.payment.method, app.inventory.result và app.retry.count.

Nên ưu tiên thông tin giúp phân loại, định vị hoặc giải thích hành vi. Không biến trace thành bản sao của toàn bộ payload request/response. Các trường như tên khách hàng, email, địa chỉ, số thẻ, access token hoặc nội dung request đầy đủ thường không cần thiết để điều tra trace.

## 3. Phân biệt Resource attributes, Span attributes và Events

Ba loại dữ liệu có phạm vi và vòng đời khác nhau:

| Loại | Phạm vi | Ví dụ | Dùng khi |
|---|---|---|---|
| Resource attributes | Định danh nguồn tạo telemetry, thường dùng chung cho nhiều span trong process/resource | service.name, service.version, deployment.environment.name | Phân biệt service, phiên bản và môi trường |
| Span attributes | Ngữ cảnh của một operation cụ thể | app.order.id, app.payment.method, http.response.status_code | Lọc hoặc giải thích một bước xử lý |
| Span events | Sự kiện xảy ra tại một thời điểm trong span | payment.retry_scheduled, inventory.reservation_rejected | Ghi mốc có timestamp và attributes riêng |

Resource attribute không nên chứa dữ liệu chỉ đúng với một request. Ví dụ order ID không phải resource attribute vì mỗi request xử lý một đơn hàng khác nhau.

Span attribute phù hợp với giá trị mô tả toàn bộ operation. Event phù hợp với mốc xảy ra bên trong operation, chẳng hạn retry được lên lịch hoặc provider trả về một kết quả cụ thể. Không cần tạo một span mới cho mọi dòng log; chọn span cho operation có thời lượng hoặc ranh giới trách nhiệm rõ ràng, chọn event cho sự kiện tức thời.

## 4. Thiết kế tên span và attributes nhất quán

Tên span nên mô tả operation, không chứa dữ liệu động. Ví dụ tốt:

- checkout.submit
- inventory.reserve
- payment.authorize
- payment.capture

Không nên đặt tên span như checkout.order-847291 hoặc payment.authorize.user-123. Tên động làm khó tổng hợp operation và tăng số lượng giá trị không cần thiết.

Attributes nên dùng namespace riêng cho thuộc tính nghiệp vụ, ví dụ app.order.id hoặc app.payment.method. Tránh đặt tên tùy tiện mỗi service một kiểu như orderId, order_id, id_order và orderIdentifier cho cùng ý nghĩa.

Một bảng thiết kế mẫu:

| Attribute | Kiểu | Ví dụ | Mục đích |
|---|---|---|---|
| app.order.id | string | lab-order-1007 | Định danh giao dịch thử nghiệm |
| app.order.channel | string | web | Phân biệt kênh đơn hàng |
| app.payment.method | string | card | Phân loại phương thức thanh toán |
| app.payment.result | string | approved | Kết quả nghiệp vụ |
| app.inventory.result | string | reserved | Kết quả giữ hàng |
| app.retry.count | integer | 1 | Số lần retry |
| app.checkout.stage | string | payment | Giai đoạn hiện tại |

Các tên app.* ở đây là quy ước minh họa cho domain riêng, không phải OpenTelemetry semantic convention chuẩn. Với HTTP, RPC, database và messaging, ưu tiên semantic conventions tương ứng; chỉ thêm custom attributes cho thông tin nghiệp vụ chưa được chuẩn hóa.

## 5. Đặt Resource attributes cho từng service

Resource attributes giúp người xem biết span được tạo bởi service, version và môi trường nào. Các giá trị nên nhất quán giữa mọi span do cùng process phát ra.

Ví dụ:

~~~text
service.name = checkout-service
service.version = 2.4.1
deployment.environment.name = staging
k8s.namespace.name = observability-lab
~~~

Mỗi service nên có service.name riêng và giá trị service.version phản ánh bản build đang chạy. Môi trường phải được gán nhất quán để không nhầm trace staging với production.

Trong Java OpenTelemetry SDK, Resource thường được gắn vào SdkTracerProvider hoặc cấu hình thông qua OpenTelemetry auto-instrumentation/SDK setup. Cách cấu hình cụ thể phụ thuộc cách ứng dụng khởi tạo SDK. Không gắn order ID hoặc user ID vào Resource vì các giá trị đó thay đổi theo request và làm sai ý nghĩa của resource identity.

## 6. Bổ sung span thủ công trong Java

Auto-instrumentation thường tạo span cho HTTP server/client, database và framework. Span thủ công bổ sung ngữ cảnh nghiệp vụ mà instrumentation tự động không biết.

Ví dụ Java với OpenTelemetry API:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public OrderResult submitOrder(Tracer tracer, Order order) {
    Span span = tracer.spanBuilder("checkout.submit").startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("app.order.id", order.getLabId());
        span.setAttribute("app.order.channel", order.getChannel());
        span.setAttribute("app.checkout.stage", "started");

        OrderResult result = processOrder(order);

        span.setAttribute("app.checkout.result", result.getCode());
        span.setAttribute("app.checkout.stage", "completed");
        return result;
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        span.setAttribute("app.checkout.result", "failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

Ví dụ giả định ứng dụng đã có Tracer được khởi tạo và Order có các getter tương ứng. Không tạo một Tracer mới cho mỗi request; lấy Tracer từ OpenTelemetry instance được quản lý theo vòng đời ứng dụng.

Phải kết thúc span trong finally để không giữ span mở khi có exception. Scope được đóng bằng try-with-resources để khôi phục context trước đó. Nếu bắt exception chỉ để ghi telemetry, hãy ném lại hoặc xử lý theo semantics nghiệp vụ; không nuốt lỗi chỉ để trace có vẻ thành công.

## 7. Ghi attributes đúng kiểu và đúng thời điểm

OpenTelemetry API hỗ trợ các kiểu dữ liệu cơ bản như string, boolean, long và double, cùng các dạng collection được API tương ứng hỗ trợ. Chọn kiểu ổn định giữa các phiên bản service.

Ví dụ:

~~~java
span.setAttribute("app.payment.method", "card");
span.setAttribute("app.payment.approved", true);
span.setAttribute("app.retry.count", 1L);
span.setAttribute("app.payment.amount", 42.50);
~~~

Không chuyển một số tiền thành chuỗi nếu cần thống kê hoặc so sánh số học ở nơi khác; nhưng cũng không ghi số tiền thật nếu trace không cần thông tin đó. Với dữ liệu nghiệp vụ nhạy cảm, có thể ghi currency, amount bucket hoặc kết quả phân loại thay vì giá trị đầy đủ.

Không ghi cùng một key với kiểu khác nhau ở các service. Nếu app.retry.count lúc là string "1", lúc là integer 1, backend mapping hoặc query semantics có thể không nhất quán. Định nghĩa schema attributes và review thay đổi như một phần của instrumentation contract.

## 8. Dùng Span events cho mốc nghiệp vụ

Một span có thể kéo dài vài trăm mili giây hoặc vài giây, trong thời gian đó nhiều sự kiện có thể xảy ra. Events giúp ghi mốc cụ thể mà không cần tạo span con cho từng sự kiện nhỏ.

Ví dụ:

~~~java
span.addEvent("inventory.reservation_started");
span.addEvent("inventory.reservation_completed");
~~~

Có thể thêm attributes vào event nếu API overload và phiên bản SDK hỗ trợ. Ví dụ event payment.retry_scheduled có thể mang retry number và delay bucket. Cần tránh ghi payload nhạy cảm vào event vì event cũng được lưu trong trace.

Dùng span con khi một bước có thời lượng, trách nhiệm hoặc lời gọi độc lập cần phân tích. Dùng event khi chỉ cần đánh dấu một mốc trong vòng đời span hiện tại.

## 9. Giữ trace context xuyên qua các service

Để checkout, inventory và payment xuất hiện trong cùng một trace, context phải được truyền qua các ranh giới process. Với HTTP/gRPC, OpenTelemetry instrumentation thường inject/extract W3C Trace Context qua headers hoặc metadata. Với messaging, cần propagation theo carrier và semantics của messaging instrumentation.

Nếu mỗi service tạo root span mới, Jaeger sẽ hiển thị các trace riêng rẽ dù chúng cùng xử lý một order. Khi đó không thể thấy toàn bộ critical path.

Kiểm tra:

- Client instrumentation có inject trace context không?
- Server instrumentation có extract context không?
- Gateway hoặc proxy có xóa header propagation không?
- Messaging producer/consumer có truyền context qua message headers không?
- Custom executor/thread pool có giữ context theo SDK/context integration không?
- Có code nào tạo span với root context ngoài chủ đích không?

Không tự truyền order ID như cách thay thế trace context. Order ID liên kết nghiệp vụ; trace context liên kết quan hệ cha/con giữa các span. Hai loại định danh giải quyết hai bài toán khác nhau.

## 10. Thực hành luồng đặt hàng với ba service

Tạo một request thử có order ID riêng, ví dụ lab-order-1007. Luồng:

1. checkout.submit nhận request và gắn app.order.id.
2. inventory.reserve gọi inventory service và ghi app.inventory.result.
3. payment.authorize gọi payment service và ghi app.payment.method cùng app.payment.result.
4. checkout.submit ghi kết quả cuối cùng và kết thúc span.
5. Các service export span qua OTLP đến Jaeger v2.

Một trace hoàn chỉnh có thể trông như sau:

~~~text
checkout.submit
  |-- inventory.reserve
  |     |-- database.reserve_stock
  |
  |-- payment.authorize
        |-- payment_provider.authorize
~~~

Các span con phải giữ parent relationship đúng. Nếu payment provider là external dependency, client span có thể mô tả lời gọi ra ngoài; nếu có một service payment nội bộ, server span ở service đó sẽ nối vào trace thông qua propagated context.

Dùng cùng app.order.id trên các span liên quan để tìm giao dịch thử nghiệm. Tuy nhiên, chỉ ghi order ID trên những span thực sự cần thiết; tránh lan truyền dữ liệu nghiệp vụ rộng hơn phạm vi điều tra.

## 11. Gửi trace qua OTLP đến Jaeger v2

Jaeger v2 có thể nhận trace qua OTLP receiver được bật trong cấu hình. Ứng dụng có thể gửi OTLP gRPC hoặc HTTP tùy endpoint và protocol đã cấu hình.

Cần xác nhận:

- Receiver OTLP được bật.
- Endpoint host/port đúng với deployment.
- Protocol gRPC hay HTTP khớp với SDK exporter.
- TLS/auth được cấu hình đúng nếu endpoint yêu cầu.
- NetworkPolicy cho phép ứng dụng đến receiver.
- Pipeline traces nối receiver với processor và storage exporter.
- Storage backend hoạt động và Query service đọc đúng backend.

Không giả định port mặc định hoặc endpoint path giống nhau trong mọi Jaeger v2 distribution. Lấy giá trị từ config và Service đang chạy. Client export success chỉ xác nhận receiver đã nhận request theo protocol; vẫn cần kiểm tra exporter/storage và truy vấn lại trace.

## 12. Tìm trace theo service và operation trước

Khi bắt đầu điều tra, nên dùng service và khoảng thời gian trước khi thêm business attribute:

1. Mở Jaeger Query/UI.
2. Chọn service checkout-service.
3. Chọn operation checkout.submit.
4. Chọn khoảng thời gian có request lab-order-1007.
5. Dùng filter status/duration nếu có mục tiêu cụ thể.
6. Giới hạn số kết quả vừa đủ để mở trace mẫu.

Service/operation giúp thu hẹp dữ liệu và xác nhận instrumentation cơ bản hoạt động. Nếu không có kết quả, kiểm tra Resource service.name, time range, sampling và storage trước khi nghi ngờ business attributes.

Các trường UI, tên filter và API query có thể thay đổi theo Jaeger version/distribution. Dùng Query UI/API của release đang triển khai để xác minh cách nhập tag và kiểu giá trị.

## 13. Tìm trace bằng business attributes

Sau khi xác nhận trace tồn tại, thêm filter cho attribute nghiệp vụ đã được lưu và hỗ trợ search. Ví dụ có thể tìm theo app.order.id với giá trị lab-order-1007 nếu storage/query deployment index và hỗ trợ key đó.

Một quy trình:

1. Chọn đúng service và time range.
2. Thêm tag filter app.order.id với giá trị fixture.
3. Nếu cần, thêm app.payment.result hoặc app.payment.method.
4. Giới hạn số kết quả.
5. Mở trace và xác nhận trace ID cùng span chứa attribute.
6. Kiểm tra timeline để xác định bước chậm hoặc lỗi.

Không phải mọi attribute xuất hiện trong span detail đều tìm kiếm được. Khả năng search phụ thuộc storage schema, mapping/index và Query service. Nếu filter không trả kết quả, mở trace theo ID hoặc tìm theo service/time trước để xác nhận attribute có thực sự được ghi. Sau đó kiểm tra backend có index field và query API hỗ trợ điều kiện đó hay không.

## 14. Phân tích trace tìm được

Khi mở trace, không chỉ đọc tổng duration. Hãy xác định:

- Root span nào đại diện request nghiệp vụ?
- Service nào chiếm thời gian lớn nhất?
- Span con nào nằm trên critical path?
- Có khoảng trống giữa parent và child do queue hoặc async processing không?
- Lỗi nằm ở service nội bộ hay external dependency?
- Retry có làm tăng tổng duration không?
- Attributes nghiệp vụ cho biết kết quả ở bước nào?
- Trace có đủ span và context propagation không?

Ví dụ payment.authorize mất 1.8 giây trong khi inventory.reserve chỉ mất 30 ms. Nếu child span payment_provider.authorize chiếm gần toàn bộ thời gian, nhóm có thể tập trung vào provider hoặc network thay vì checkout database.

Một trace là một mẫu của một request, không phải thống kê toàn bộ traffic. Dùng metrics để xác định xu hướng và trace để giải thích một request cụ thể.

## 15. Phân biệt attributes tìm kiếm với dữ liệu chỉ dùng để hiển thị

Một số attributes hữu ích để xem khi mở trace nhưng không nhất thiết phù hợp để index. Cần phân loại:

| Nhóm dữ liệu | Ví dụ | Khuyến nghị |
|---|---|---|
| Phân loại ổn định | payment.method, order.channel, result | Có thể phù hợp cho search/aggregation nếu backend hỗ trợ |
| Định danh giao dịch | order.id, payment.reference | Chỉ index khi có nhu cầu lookup rõ ràng và đã đánh giá cardinality |
| Dữ liệu cá nhân | email, phone, address | Không ghi nếu không có nhu cầu và cơ sở xử lý phù hợp |
| Bí mật | access token, card number, password | Tuyệt đối không ghi vào span |
| Dữ liệu động lớn | raw URL, SQL parameters, request body | Tránh; dùng route template hoặc thông tin đã rút gọn |

Trace search theo order ID có thể rất hữu ích khi điều tra một giao dịch cụ thể, nhưng order ID thường có cardinality cao. Nếu index tất cả order IDs trên toàn bộ retention, storage có thể tăng đáng kể. Có thể chọn index một tập field được phê duyệt, dùng log correlation hoặc lưu business ID trong attribute không index nếu chỉ cần xem sau khi mở trace.

## 16. Kiểm soát cardinality và chi phí index

Cardinality tăng khi một attribute có nhiều giá trị khác nhau. Service name có cardinality thấp; order ID hoặc user ID có thể có hàng triệu giá trị.

Trước khi index attribute, đánh giá:

- Số lượng giá trị duy nhất mỗi ngày.
- Số span chứa attribute.
- Retention của trace.
- Chi phí mapping/index và query.
- Tần suất cần search theo field.
- Có thể dùng log/metrics hoặc trace ID lookup thay thế không.

Các dimension như payment.method, order.channel, result và environment thường có tập giá trị hữu hạn, dễ kiểm soát. app.order.id là high-cardinality; chỉ bật indexing nếu storage backend và workload có đủ capacity, và có use case cụ thể.

Không đưa trace ID, span ID, request ID, session ID hoặc user ID vào metric labels. Trace ID đã là định danh của trace; dùng nó làm metric dimension sẽ tạo cardinality rất cao.

## 17. Bảo vệ dữ liệu nghiệp vụ và tenant

Trace có thể được lưu lâu và được nhiều nhóm vận hành truy cập. Trước khi thêm attributes, phân loại dữ liệu theo chính sách của tổ chức.

Thực hành an toàn:

- Dùng ID giả lập trong lab.
- Không ghi số thẻ, token, password hoặc secret.
- Không ghi email/phone nếu không cần thiết.
- Dùng enum hoặc bucket thay cho payload chi tiết.
- Giới hạn quyền truy cập trace theo tenant/role.
- Áp dụng retention phù hợp.
- Mask hoặc drop attributes nhạy cảm ở instrumentation/Collector processor.
- Kiểm tra debug logs và exporter output không làm lộ dữ liệu.

Nếu có multi-tenancy, tenant context phải được xác minh bằng authentication/authorization. Một span attribute app.tenant.id do ứng dụng gửi không tự chứng minh quyền truy cập tenant và không được dùng thay cho trusted tenant context.

## 18. Kiểm thử khi attribute không xuất hiện trong search

Khi Jaeger không tìm thấy trace theo app.order.id, kiểm tra theo thứ tự:

1. Xác nhận trace tồn tại bằng service/time hoặc trace ID.
2. Mở trace detail và xác nhận attribute nằm trên span mong muốn.
3. Kiểm tra key chính xác, bao gồm namespace và chữ hoa/thường.
4. Xác nhận kiểu dữ liệu đúng.
5. Kiểm tra attribute nằm ở Resource hay Span scope.
6. Xác minh storage mapping/index có hỗ trợ search field.
7. Kiểm tra Query API/ UI có hỗ trợ tag filter đó.
8. Xem xét refresh/index visibility và retention.
9. Xác nhận tenant scope và quyền query.
10. Thử với attribute có cardinality thấp đã được index để tách lỗi cấu hình khỏi dữ liệu.

Nếu attribute chỉ nằm ở event, không giả định tag search có thể lọc theo event attribute. Nếu attribute nằm ở Resource, cần xác minh Query backend có đưa resource attributes vào search fields theo schema hiện tại hay không.

## 19. Bài lab: tìm một đơn hàng có payment chậm

Dùng dữ liệu thử nghiệm:

| Thành phần | Giá trị |
|---|---|
| Service | checkout-service |
| Operation | checkout.submit |
| Order ID | lab-order-1007 |
| Payment method | card |
| Payment result | approved hoặc declined |
| Marker | lab.run=jaeger-business-span |

Thực hiện:

1. Instrument checkout.submit và thêm app.order.id, app.order.channel.
2. Instrument inventory.reserve và thêm app.inventory.result.
3. Instrument payment.authorize và thêm app.payment.method, app.payment.result.
4. Bổ sung event khi payment retry được lên lịch.
5. Đảm bảo HTTP/gRPC propagation giữ cùng trace context.
6. Gửi request thử và ghi timestamp UTC.
7. Chờ pipeline export/flush và storage index dữ liệu.
8. Tìm service checkout-service và operation checkout.submit.
9. Thêm filter app.order.id nếu backend/query hỗ trợ.
10. Mở trace, kiểm tra các span con và xác định span có duration lớn nhất.
11. Tạo một lần thử lỗi có kiểm soát, dùng order ID mới.
12. Tìm trace lỗi theo app.payment.result hoặc status/error filter.
13. So sánh trace thành công và thất bại để xác định nhánh xử lý khác nhau.

Kết quả mong đợi: người học tìm được đúng trace thử, thấy span checkout/inventory/payment trong cùng trace, xác định kết quả nghiệp vụ và chỉ ra bước gây latency hoặc lỗi. Nếu search theo order ID không hoạt động nhưng trace ID mở được, ghi nhận đó là vấn đề index/query capability chứ không nhất thiết là instrumentation thất bại.

## 20. Checklist nghiệm thu bài lab

- [ ] Resource attributes xác định đúng service, version và environment.
- [ ] Span names ổn định, không chứa ID động.
- [ ] Span nghiệp vụ có attributes cần thiết.
- [ ] Event được dùng cho mốc tức thời phù hợp.
- [ ] Trace context nối các service thành một trace.
- [ ] OTLP receiver nhận trace từ workload thử.
- [ ] Jaeger Query lấy được trace theo ID.
- [ ] Service/operation search trả đúng kết quả.
- [ ] Business attribute xuất hiện trong span detail.
- [ ] Search filter theo attribute hoạt động nếu backend hỗ trợ.
- [ ] Trace thành công và trace lỗi đều được kiểm tra.
- [ ] Không có PII, credential hoặc secret trong span.
- [ ] Cardinality và index cost đã được đánh giá.
- [ ] Tenant authorization và retention được giữ đúng.
- [ ] Kết quả có trace ID và timestamp để người khác lặp lại.

## 21. Thực hành tốt

- Thiết kế attributes từ câu hỏi nghiệp vụ và use case điều tra.
- Tách Resource attributes, Span attributes và Span events.
- Dùng tên span ổn định theo operation, không nhúng ID động vào tên.
- Ưu tiên OpenTelemetry semantic conventions cho HTTP, RPC, database và messaging.
- Dùng namespace riêng cho custom business attributes.
- Giữ kiểu dữ liệu và tên key nhất quán giữa service.
- Tạo span thủ công cho ranh giới nghiệp vụ có thời lượng hoặc trách nhiệm rõ ràng.
- Kết thúc span trong mọi nhánh thực thi và ghi exception/status đúng semantics.
- Bảo đảm trace context propagation qua HTTP, gRPC và messaging.
- Chỉ index high-cardinality attributes khi có nhu cầu và capacity được đánh giá.
- Dùng trace ID/log correlation khi không cần search trên mọi business ID.
- Không ghi bí mật, token hoặc dữ liệu cá nhân không cần thiết.
- Xác minh search behavior theo Jaeger v2 distribution và storage backend thực tế.

## 22. Tóm tắt

Bổ sung span nghiệp vụ giúp trace giải thích một request đang thực hiện bước nào và kết quả ra sao. Resource attributes mô tả service/process, Span attributes mô tả operation cụ thể, còn Span events đánh dấu sự kiện theo thời gian. Khi thiết kế nhất quán, người vận hành có thể kết hợp service, operation và business attributes để tìm trace phù hợp rồi lần theo critical path.

Trong Jaeger v2, cần bảo đảm ứng dụng gửi telemetry qua OTLP, trace context được truyền xuyên service và Query/storage hỗ trợ các attribute được dùng làm filter. Không phải mọi field hiển thị trong span đều được index. Đặc biệt, business ID có cardinality cao và dữ liệu nhạy cảm cần được kiểm soát trước khi lưu hoặc index. Hoàn thành bài lab khi có thể tìm lại trace thử, xác nhận các span nghiệp vụ và xác định bước chậm/lỗi bằng dữ liệu có ý nghĩa.
