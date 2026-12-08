# Nhận diện span lỗi, retry, timeout và chuỗi tác động lan truyền

Khi một request chậm hoặc thất bại, một trace trong Jaeger có thể chứa nhiều span liên quan: span của request đầu vào, các lời gọi service phía sau, những lần retry, các thao tác database và các span kết thúc bằng timeout hoặc exception. Đọc từng span riêng lẻ thường chưa đủ để tìm nguyên nhân. Cần xem quan hệ cha-con, thời lượng, trạng thái, timestamp và thứ tự các lần gọi để xác định lỗi bắt đầu ở đâu, thành phần nào chỉ đang chịu ảnh hưởng và vấn đề lan truyền qua hệ thống như thế nào.

Jaeger v2 lưu và truy vấn trace do OpenTelemetry SDK, Java agent hoặc instrumentation khác gửi qua OTLP. Jaeger UI trình bày trace thành timeline và cây span, giúp so sánh thời gian của các thao tác, nhận diện span có trạng thái lỗi và quan sát đường đi của request. Jaeger không tự suy luận nguyên nhân gốc từ một trace; người vận hành phải kết hợp dữ liệu span với kiến trúc dịch vụ, log và metrics để xác minh giả thuyết.

Bài này tập trung vào bốn hiện tượng:

- **Span lỗi**: span biểu diễn thao tác thất bại hoặc có trạng thái ERROR.
- **Retry**: một thao tác được thử lại sau lỗi tạm thời hoặc điều kiện chưa thành công.
- **Timeout**: một thao tác không hoàn tất trong thời hạn được phép.
- **Tác động lan truyền**: lỗi hoặc độ trễ ở một dependency làm tăng thời gian xử lý, lỗi hoặc tải ở các service gọi nó.

## Đọc cấu trúc trace trước khi kết luận

Một trace thường có root span đại diện cho request đầu vào. Các span con thể hiện lời gọi đến service khác, database, message broker hoặc thao tác nội bộ. Trace ID liên kết toàn bộ trace; span ID nhận diện từng span; parent span ID cho biết span nào đã tạo thao tác tiếp theo.

Ví dụ luồng checkout:

~~~text
Trace T: POST /checkout
  checkout-api: POST /checkout
    order-service: create-order
      inventory-service: reserve-stock
      pricing-service: calculate-price
      payment-service: authorize
        payment-provider: POST /authorize
~~~

Trong Jaeger UI, timeline giúp nhìn thấy span nào chạy lâu, span nào thất bại và các nhánh nào chạy song song. Cây span thể hiện quan hệ cha-con; timeline thể hiện thời điểm bắt đầu và thời lượng. Một span con nằm trong thời gian của span cha là điều bình thường vì span cha thường bao gồm thời gian chờ lời gọi con.

Không nên cộng duration của mọi span để suy ra thời gian request. Các span con có thể chạy song song hoặc lồng nhau, vì vậy tổng duration có thể lớn hơn thời gian thực tế của request. Hãy tìm nhánh nằm trên đường quyết định thời điểm request kết thúc, so sánh khoảng chờ và quan hệ phụ thuộc. Critical path là chuỗi thao tác quyết định thời lượng hoàn tất của luồng; một span dài ở nhánh chạy song song có thể không làm tăng latency cuối cùng nếu nhánh đó kết thúc trước các nhánh khác.

### Các trường span cần quan sát

| Trường | Ý nghĩa khi điều tra |
| --- | --- |
| Trace ID | Nhóm các span của cùng một luồng xử lý |
| Span ID / Parent span ID | Xác định thao tác và quan hệ cha-con |
| Span name | Nhận diện thao tác, route, RPC method hoặc dependency |
| Span kind | Phân biệt SERVER, CLIENT, INTERNAL, PRODUCER và CONSUMER |
| Start time / duration | Xác định thời điểm và khoảng thời gian thao tác |
| Status | Cho biết span có trạng thái ERROR hay không |
| Attributes | Mô tả HTTP/RPC status, database operation, retry attempt, error type hoặc dependency |
| Events | Ghi mốc như exception, retry hoặc sự kiện nghiệp vụ |
| Links | Liên kết với context khác mà không tạo quan hệ cha-con trực tiếp |

Span có status ERROR là tín hiệu quan trọng nhưng không tự động xác định lỗi gốc. Một span cha có thể đánh dấu lỗi vì lời gọi con thất bại; nhiều span trong cùng trace có thể cùng mang trạng thái ERROR do một lỗi ban đầu lan truyền lên các tầng gọi.

## Nhận diện span lỗi

### Status và exception event

OpenTelemetry định nghĩa trạng thái span là UNSET, OK hoặc ERROR. Khi thao tác thất bại, instrumentation có thể đặt status ERROR và ghi exception event. Event exception thường chứa loại exception, thông điệp và stack trace theo semantic convention tương ứng.

Ví dụ:

~~~text
Span: inventory.reserve
  kind = CLIENT
  status = ERROR
  error.type = "InventoryUnavailable"
  event:
    name = "exception"
    exception.type = "InventoryUnavailable"
    exception.message = "reservation rejected"
~~~

Trong Jaeger UI, mở span detail để xem status, attributes và events. Đừng chỉ dựa vào màu sắc hoặc biểu tượng lỗi ở timeline; đọc giá trị thực tế để biết instrumentation đã ghi thông tin gì.

HTTP status, RPC status và exception không phải lúc nào cũng được ánh xạ giống nhau. Hãy dùng semantic conventions và quy tắc instrumentation của thư viện đang chạy. Ví dụ, HTTP client/server có thể áp dụng cách đánh dấu khác nhau cho response 4xx và 5xx; RPC instrumentation có thể đặt status ERROR khi nhận mã lỗi. Một span không có status ERROR cũng chưa chắc nghiệp vụ thành công nếu instrumentation không đặt status hoặc lỗi bị xử lý mà không được ghi lại.

### Phân biệt lỗi gốc và lỗi kéo theo

Giả sử checkout gọi inventory, pricing và payment. Inventory bị timeout; order-service bắt exception và checkout-api trả HTTP 503. Có thể thấy:

- Span CLIENT của checkout gọi order-service có status ERROR.
- Span SERVER của order-service cũng có status ERROR vì request thất bại.
- Span CLIENT từ order-service gọi inventory có status ERROR do timeout.
- Span SERVER của inventory có thể không có, nếu request không đến service hoặc server chưa tạo span.

Trong ví dụ này, span timeout ở lời gọi inventory có thể là điểm bắt đầu của sự cố; span lỗi ở order-service và checkout-api là hậu quả. Tuy nhiên, cần kiểm tra timestamp và log để xác định chính xác. Nếu inventory nhận request và xử lý thành công nhưng response bị mất trên mạng, span server của inventory có thể không lỗi trong khi span client của order-service timeout.

Một nguyên tắc hữu ích là tìm **span lỗi sớm nhất trên đường thời gian**, sau đó kiểm tra dependency mà span đó gọi và các span cha ghi nhận lỗi sau đó. Span lỗi sớm nhất vẫn chưa chắc là nguyên nhân gốc nếu nó chỉ phản ánh một lỗi upstream đã xảy ra trước trace hoặc một dependency khác chưa được instrument.

### Các thuộc tính giúp phân loại lỗi

Ưu tiên semantic conventions phù hợp với loại span. Các thuộc tính thường hữu ích gồm:

| Nhóm | Ví dụ | Cách sử dụng |
| --- | --- | --- |
| HTTP | `http.request.method`, `http.response.status_code`, `http.route` | Xác định request, route và kết quả HTTP |
| RPC | `rpc.system`, `rpc.method`, `rpc.response.status_code` | Xác định giao thức, method và kết quả RPC |
| Network | `server.address`, `server.port`, `network.peer.address` | Xác định dependency đích |
| Error | `error.type`, `exception.type` | Phân loại lỗi mà không cần ghi toàn bộ payload |
| Retry | `retry.attempt`, `retry.max_attempts`, `retry.reason` | Theo dõi lần thử và nguyên nhân retry nếu ứng dụng tự instrument |
| Database | `db.system.name`, `db.operation.name` | Xác định thao tác database bị chậm hoặc thất bại |

Tên attribute thực tế phụ thuộc phiên bản OpenTelemetry Semantic Conventions và instrumentation library. Các key retry trong bảng là ví dụ thuộc tính tùy chỉnh; không phải mọi thư viện đều tự tạo chúng.

## Nhận diện retry trong trace

Retry là cơ chế gửi lại một thao tác sau khi lần thử trước thất bại hoặc chưa nhận được kết quả. Retry có thể giúp vượt qua lỗi mạng ngắn hạn, service tạm bận hoặc lỗi tạm thời của dependency. Tuy nhiên, retry làm tăng số request, kéo dài latency và có thể khuếch đại sự cố khi dependency đã quá tải.

### Một logical operation và nhiều attempt

Một thao tác nghiệp vụ có thể gồm một span bao ngoài và nhiều span CLIENT cho từng attempt:

~~~text
order-service: create-order
  payment-client: authorize (logical operation)
    payment-provider: POST /authorize (attempt 1)  ERROR
    payment-provider: POST /authorize (attempt 2)  ERROR
    payment-provider: POST /authorize (attempt 3)  OK
~~~

Nếu instrumentation chỉ tạo một span cho toàn bộ logical operation, các attempt có thể không hiện thành span riêng. Khi đó, cần bổ sung event hoặc attributes như attempt number, retry reason và tổng số lần thử. Nếu thư viện HTTP/RPC đã tạo span cho từng attempt, tránh tạo thêm span trùng lặp cho cùng một request.

Một số retry middleware chạy bên trong client call và chỉ tạo một span CLIENT cho toàn bộ chuỗi thử. Một số instrumentation khác có thể tạo span riêng cho từng lần gọi. Vì vậy, số span nhìn thấy không luôn bằng số attempt thực tế. Hãy kiểm tra cách instrumentation hoạt động trước khi kết luận không có retry.

### Đọc timeline của retry

Một chuỗi retry thường có các dấu hiệu:

- Nhiều span CLIENT có cùng dependency, method hoặc route.
- Các span attempt xuất hiện liên tiếp trong thời gian của một span logical operation.
- Các lần đầu có status ERROR hoặc event timeout; lần sau có thể thành công.
- Có khoảng chờ giữa các attempt do backoff.
- Tổng duration của logical operation lớn hơn duration của từng attempt.

Ví dụ:

~~~text
12:00:00.000  attempt 1 bắt đầu
12:00:00.300  attempt 1 timeout
12:00:00.300  bắt đầu backoff 200 ms
12:00:00.500  attempt 2 bắt đầu
12:00:00.800  attempt 2 nhận 503
12:00:00.800  bắt đầu backoff 400 ms
12:00:01.200  attempt 3 bắt đầu
12:00:01.350  attempt 3 thành công
12:00:01.350  logical operation hoàn tất
~~~

Trong ví dụ, request thành công cuối cùng vẫn mất khoảng 1,35 giây do hai lần thử và backoff. Nếu chỉ xem span cuối cùng, người vận hành có thể bỏ qua việc dependency đã có hai lần thất bại trước đó.

### Retry storm và khuếch đại lưu lượng

Khi một dependency chậm hoặc lỗi, nhiều service gọi nó có thể cùng retry. Nếu mỗi tầng đều retry, số request đến dependency có thể tăng theo cấp số nhân theo số tầng và số attempt.

Ví dụ ba tầng, mỗi tầng cho phép tối đa ba lần thử, có thể tạo ra nhiều lần gọi lặp đến tầng cuối. Con số thực tế phụ thuộc retry được thực hiện ở tầng nào, có chia sẻ attempt budget hay không và cách client xử lý lỗi. Điều quan trọng là retry ở nhiều tầng có thể làm tải tăng nhanh hơn lưu lượng request gốc.

Các dấu hiệu trong trace và metrics:

- Số span CLIENT đến cùng dependency tăng đột ngột.
- Nhiều request cùng thất bại theo một mẫu thời gian.
- Duration của logical operation tăng do backoff và các lần thử.
- Dependency có request rate tăng nhưng tỷ lệ thành công giảm.
- Connection pool, thread pool hoặc queue của service gọi bắt đầu bão hòa.

Không nên coi retry thành công là bằng chứng hệ thống khỏe. Nếu phải thử nhiều lần mới thành công, trải nghiệm người dùng vẫn có thể chậm và dependency đang có dấu hiệu bất ổn.

### Ghi retry bằng OpenTelemetry Java

Nếu instrumentation hiện tại không biểu diễn attempt riêng, ứng dụng có thể tạo span hoặc event cho từng lần thử. Ví dụ đơn giản:

~~~java
Span operation = tracer.spanBuilder("payment.authorize")
    .startSpan();

try (Scope scope = operation.makeCurrent()) {
    int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        Span attemptSpan = tracer.spanBuilder("payment.authorize.attempt")
            .startSpan();
        try (Scope attemptScope = attemptSpan.makeCurrent()) {
            attemptSpan.setAttribute("retry.attempt", attempt);
            attemptSpan.setAttribute("retry.max_attempts", maxAttempts);

            paymentClient.authorize();
            attemptSpan.setAttribute("retry.outcome", "success");
            break;
        } catch (RuntimeException exception) {
            attemptSpan.recordException(exception);
            attemptSpan.setStatus(StatusCode.ERROR);
            attemptSpan.setAttribute("retry.outcome", "failure");
            attemptSpan.setAttribute("retry.reason",
                exception.getClass().getSimpleName());

            if (attempt == maxAttempts) {
                operation.recordException(exception);
                operation.setStatus(StatusCode.ERROR);
                throw exception;
            }
        } finally {
            attemptSpan.end();
        }
    }
} finally {
    operation.end();
}
~~~

Đây là ví dụ minh họa cách ghi attempt; mã production cần có chính sách backoff, phân loại lỗi retryable, giới hạn thời gian tổng và xử lý interruption/cancellation phù hợp. Nếu HTTP client đã tạo span CLIENT cho mỗi lần gọi, có thể chỉ cần bổ sung attributes hoặc event trên span tương ứng thay vì bọc thêm một span attempt gây trùng lặp.

Không retry mọi exception. Lỗi xác thực, dữ liệu không hợp lệ hoặc lỗi nghiệp vụ thường không thể khắc phục bằng gửi lại. Với thao tác ghi dữ liệu hoặc thanh toán, cần idempotency key và cơ chế chống thực hiện trùng trước khi bật retry.

## Nhận diện timeout

Timeout xảy ra khi thao tác không hoàn thành trước deadline hoặc thời hạn chờ đã cấu hình. Timeout có thể xuất hiện ở nhiều tầng:

- **Connect timeout**: không thiết lập được kết nối đến dependency trong thời hạn cho phép.
- **Read/response timeout**: đã kết nối hoặc gửi request nhưng không nhận được response kịp thời.
- **Request deadline**: toàn bộ request phải hoàn tất trước một thời điểm giới hạn.
- **Queue timeout**: request chờ lấy connection, worker hoặc slot xử lý quá lâu.
- **Database timeout**: truy vấn hoặc chờ connection database vượt thời hạn.

### Client timeout không đồng nghĩa server đã dừng

Nếu client timeout, span CLIENT có thể kết thúc với lỗi dù server vẫn tiếp tục xử lý. Điều này đặc biệt quan trọng khi request đã đến server nhưng response không quay về trước deadline.

~~~text
Client span: call inventory
  start  12:00:00.000
  end    12:00:01.000  ERROR: deadline exceeded

Server span: reserve inventory
  start  12:00:00.050
  end    12:00:02.400  OK
~~~

Client đã bỏ cuộc sau một giây, nhưng server hoàn tất sau 2,4 giây. Nếu server tiếp tục xử lý sau khi client timeout, tài nguyên vẫn bị sử dụng; retry từ client có thể tạo thêm request song song và làm tải tăng.

Với gRPC, deadline có thể được truyền đến server và cancellation được báo khi deadline hết hạn, nhưng server phải xử lý cancellation đúng cách. Với HTTP, việc client đóng kết nối không bảo đảm mọi tầng downstream dừng công việc ngay lập tức. Kiểm tra hành vi framework, server và database driver khi request bị hủy.

### Đọc duration và thời gian chờ

Một span CLIENT kéo dài đúng gần timeout đã cấu hình là dấu hiệu cần điều tra, nhưng chưa đủ để xác định nguyên nhân. Hãy kiểm tra:

- Span CLIENT bắt đầu trước hay sau khi lấy connection từ pool.
- Có span con ở server hay không.
- Server span kéo dài bao lâu và kết thúc với status nào.
- Có DNS, TLS handshake, connection establishment hoặc queue wait được instrument riêng không.
- Client timeout xảy ra trước khi server bắt đầu hay trong lúc server xử lý.
- Có retry ngay sau timeout hay không.

Nếu server span không xuất hiện, có thể request chưa đến server, server chưa instrument hoặc context propagation bị đứt. Nếu server span có và tiếp tục sau khi client timeout, cần điều tra xử lý cancellation và tác động của công việc chạy nền.

### Timeout và clock skew

Timestamp của span được tạo bởi đồng hồ của tiến trình tương ứng. Nếu đồng hồ giữa các node lệch nhau, thứ tự span có thể trông bất thường hoặc span con dường như bắt đầu trước span cha. Hãy đồng bộ thời gian bằng NTP hoặc dịch vụ đồng bộ của hạ tầng và kiểm tra log timestamp trước khi kết luận request có thứ tự không hợp lý.

Duration của một span được tính từ start/end time của chính span đó. Khi đồng hồ hệ thống thay đổi hoặc instrumentation ghi timestamp sai, duration có thể không phản ánh đúng thời gian thực. Không nhầm clock skew với thời gian chờ mạng hoặc late-arriving telemetry.

## Chuỗi tác động lan truyền qua dependency

Một service thường phụ thuộc vào nhiều thành phần khác. Khi một dependency chậm, các service phía trên có thể giữ request lâu hơn, chiếm thread/connection và tạo thêm retry. Tác động có thể lan từ một service cục bộ sang nhiều tầng gọi.

Ví dụ:

~~~mermaid
flowchart TD
    A["API Gateway"] --> B["checkout-api"]
    B --> C["order-service"]
    C --> D["inventory-service"]
    C --> E["payment-service"]
    D --> F["inventory database"]
    E --> G["payment provider"]
    F --> H["Database connection pool"]
    G --> I["Provider rate limit"]
~~~

Giả sử inventory database phản hồi chậm:

1. Inventory service giữ request lâu hơn vì query database chậm.
2. Order service chờ inventory nên span CLIENT kéo dài.
3. Checkout API chờ order service nên request gốc tăng latency.
4. Client phía ngoài có thể timeout và retry checkout.
5. Retry làm tăng thêm request đến order và inventory.
6. Connection pool của inventory bị giữ lâu, request mới phải xếp hàng.
7. Queue wait tăng, tạo thêm timeout và retry ở các tầng phía trên.

Một nguyên nhân cục bộ có thể tạo ra biểu hiện lỗi ở nhiều service. Nếu chỉ xem dashboard tổng hợp, mọi service đều có thể trông như đang lỗi; trace giúp tìm dependency đầu tiên có thời lượng hoặc trạng thái bất thường.

### Phân biệt nguyên nhân và tác động

Khi đọc trace, hãy tìm:

- Span đầu tiên có lỗi hoặc thời lượng bất thường trên đường xử lý.
- Dependency được span CLIENT gọi đến.
- Span SERVER tương ứng ở service nhận, nếu có.
- Các span cha kết thúc sau đó với status ERROR hoặc timeout.
- Những nhánh song song có bị ảnh hưởng hay vẫn hoàn tất bình thường.

Nếu nhiều span cha cùng báo lỗi nhưng chỉ một dependency có timeout đầu tiên, dependency đó là ứng viên nguyên nhân. Nếu không có span server tương ứng, kiểm tra network, load balancer, service discovery, instrumentation và propagation trước khi kết luận server không xử lý request.

### Fan-out và tác động của một nhánh chậm

Một request có thể gọi đồng thời nhiều dependency. Nếu request chỉ hoàn tất khi tất cả nhánh bắt buộc hoàn thành, nhánh chậm nhất có thể quyết định latency cuối cùng.

~~~text
checkout-api: aggregate-checkout
  ├── inventory: 80 ms
  ├── pricing: 120 ms
  ├── customer-profile: 90 ms
  └── promotion: 1,800 ms  <-- nhánh chậm nhất
~~~

Trong ví dụ, promotion mất 1,8 giây; các nhánh khác kết thúc sớm. Nếu checkout chờ promotion, nhánh này nằm trên critical path. Nếu promotion là tùy chọn và được xử lý bất đồng bộ, nó có thể không ảnh hưởng thời gian trả response. Cần hiểu logic nghiệp vụ và cách ứng dụng join các nhánh trước khi quy kết.

### Tác động của retry đến tải hệ thống

Khi dependency chậm, request có thể chờ timeout rồi retry. Nếu nhiều client cùng retry theo chu kỳ giống nhau, chúng có thể tạo burst traffic vào đúng thời điểm dependency đang phục hồi. Backoff có jitter, giới hạn số attempt và retry budget giúp giảm đồng bộ hóa và khuếch đại lưu lượng.

Các biện pháp giảm tác động:

- Đặt deadline tổng cho request và chia timeout hợp lý cho từng dependency.
- Giới hạn số lần retry và chỉ retry lỗi tạm thời.
- Dùng exponential backoff có jitter và retry budget.
- Dùng circuit breaker để tạm ngừng gọi dependency đang lỗi kéo dài.
- Dùng bulkhead hoặc giới hạn concurrency để một dependency không chiếm hết tài nguyên của service.
- Đặt connection pool và queue limit phù hợp; theo dõi thời gian chờ lấy connection.
- Ưu tiên trả lỗi nhanh hoặc degraded response cho chức năng tùy chọn thay vì giữ request vô thời hạn.
- Bảo đảm thao tác retry an toàn bằng idempotency key hoặc cơ chế deduplication.

Trace cho biết biểu hiện và quan hệ thời gian; metrics và log giúp xác nhận quy mô, trạng thái tài nguyên và nguyên nhân hạ tầng.

## Đọc một trace lỗi trong Jaeger UI

### Tìm trace phù hợp

Mở Jaeger UI, chọn service và operation có liên quan, rồi giới hạn time range quanh thời điểm người dùng báo lỗi. Nếu log ứng dụng đã ghi trace ID, tìm trực tiếp theo ID để tránh điều kiện service/operation không khớp.

Có thể ưu tiên các điều kiện:

- Service và operation của request đầu vào.
- Span có status ERROR hoặc HTTP/RPC status bất thường.
- Khoảng thời gian lớn hơn ngưỡng latency cần điều tra.
- Attributes thể hiện dependency, error type, retry attempt hoặc timeout.

Tên tag cụ thể phụ thuộc instrumentation và storage backend. Một số trường có thể hiển thị trong span detail nhưng không được index để search. Nếu không tìm thấy theo tag, mở trace theo ID và kiểm tra span detail.

### Đọc timeline

Khi mở trace:

1. Xác định root span và duration tổng của request.
2. Tìm span con kéo dài nhất trên nhánh quyết định thời gian hoàn tất.
3. Kiểm tra status và events của span đó.
4. Xem span có nhiều attempt đến cùng dependency không.
5. So sánh client span với server span tương ứng.
6. Tìm khoảng chờ giữa các lần retry và thời điểm timeout.
7. Kiểm tra các span cha có ghi nhận lỗi sau khi dependency thất bại hay không.

Không coi span dài nhất trong toàn trace luôn là nguyên nhân. Span đó có thể nằm trên nhánh không chặn response, hoặc chính nó đang chờ một span con khác. Hãy theo dõi quan hệ và logic join để xác định critical path.

### So sánh nhiều trace

Một trace đơn lẻ có thể là trường hợp bất thường. Tìm thêm các trace cùng service/operation trong cùng khoảng thời gian:

- Trace thành công có thời lượng bình thường để làm baseline.
- Trace lỗi có cùng dependency và cùng error type.
- Trace chậm nhưng thành công để tìm điểm nghẽn trước khi phát sinh lỗi.
- Trace có nhiều retry để đánh giá mức độ phổ biến.

So sánh span tương ứng giữa trace bình thường và trace lỗi giúp nhận diện dependency mới xuất hiện, thời gian chờ tăng hoặc retry policy thay đổi.

## Ví dụ điều tra: payment provider timeout và retry

Giả sử khách hàng gửi yêu cầu thanh toán. Jaeger hiển thị:

~~~text
checkout-api: POST /checkout                    2,450 ms  ERROR
  order-service: create-order                   2,420 ms  ERROR
    payment-service: authorize                  2,350 ms  ERROR
      payment-provider: POST /authorize #1     1,000 ms  ERROR
      payment-provider: POST /authorize #2     1,000 ms  ERROR
      payment-provider: POST /authorize #3       250 ms  OK
~~~

Phân tích:

1. Root span kéo dài 2,45 giây; phần lớn thời gian nằm trong payment authorization.
2. Hai attempt đầu timeout sau khoảng một giây.
3. Attempt thứ ba thành công, nhưng tổng thời gian vẫn cao vì hai lần chờ và backoff.
4. Các span cha mang ERROR có thể phản ánh một lần thử hoặc trạng thái nghiệp vụ cuối cùng; cần kiểm tra code có đánh dấu lỗi dù attempt cuối thành công hay không.
5. Nếu payment provider có server span, so sánh thời gian xử lý phía provider với thời gian client chờ. Nếu không có server span, kiểm tra provider có hỗ trợ tracing và context có được truyền qua ranh giới hay không.
6. Đối chiếu metrics của provider: request rate, timeout rate, latency và rate limit trong cùng khoảng thời gian.

Một kết quả điều tra có thể là provider phản hồi chậm trong một giai đoạn, hai request đầu bị timeout ở client nhưng vẫn tiếp tục xử lý phía provider. Retry thứ ba tạo thêm một authorization request. Nếu thao tác thanh toán không có idempotency key, hệ thống có nguy cơ xử lý giao dịch trùng. Đây là lý do phải kết hợp trace với log nghiệp vụ và cơ chế idempotency trước khi thay đổi retry policy.

## Ghi span lỗi và retry bằng OpenTelemetry

Với Java SDK, có thể ghi exception, status và attributes cần thiết trên span. Ví dụ:

~~~java
Span span = tracer.spanBuilder("inventory.reserve").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("retry.attempt", 2);
    span.setAttribute("dependency.name", "inventory-db");
    inventoryRepository.reserve();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR, "inventory reservation failed");
    span.setAttribute("error.type",
        exception.getClass().getSimpleName());
    throw exception;
} finally {
    span.end();
}
~~~

Đây là ví dụ minh họa; instrumentation database hoặc framework có thể đã tạo span riêng cho query. Không tạo span thủ công trùng với span tự động nếu không có mục đích rõ ràng. Hãy dùng semantic conventions cho thuộc tính chuẩn và giới hạn custom attributes vào thông tin hữu ích cho điều tra.

Với retry, nên ghi attempt trên từng span CLIENT hoặc event tương ứng. Với timeout, ghi loại timeout và dependency; không đưa toàn bộ exception message nếu có thể chứa URL, query, token hoặc dữ liệu nhạy cảm. Exception stack trace có thể hữu ích nhưng cần chính sách lọc và kiểm soát truy cập trace.

## Kết hợp trace, log và metrics

Trace trả lời request đã đi qua những thành phần nào và mất thời gian ở đâu. Log cung cấp thông điệp cụ thể, stack trace và chi tiết sự kiện. Metrics cho biết vấn đề xảy ra trên một request hay đang ảnh hưởng diện rộng.

Một quy trình điều tra hiệu quả:

1. Dùng metrics để phát hiện latency, error rate, retry rate hoặc queue depth tăng.
2. Chọn một trace đại diện trong khoảng thời gian bất thường.
3. Tìm span đầu tiên có status ERROR hoặc duration tăng bất thường.
4. Dùng trace ID và span ID để tìm log tương ứng ở service liên quan.
5. Đối chiếu metrics dependency, connection pool, thread pool và hạ tầng.
6. Xác định lỗi gốc, tác động kéo theo và biện pháp giới hạn khuếch đại.

Không dùng số trace đã sampling làm tổng request hoặc tỷ lệ lỗi chính xác nếu chính sách lấy mẫu thiên lệch theo lỗi/latency. Dùng metrics backend cho SLO và tỷ lệ tổng thể; dùng trace được giữ để điều tra chi tiết.

## Checklist điều tra span lỗi, retry và timeout

| Câu hỏi | Dấu hiệu cần xác nhận |
| --- | --- |
| Root span thất bại hay chỉ một span con? | Status và events ở từng cấp span |
| Span lỗi đầu tiên nằm ở service nào? | Timestamp, status và dependency được gọi |
| Có retry không? | Nhiều client attempt, retry event/attributes và khoảng backoff |
| Timeout xảy ra ở client hay server? | So sánh client span, server span, deadline và cancellation |
| Server còn xử lý sau client timeout không? | Server span kết thúc muộn hơn client span |
| Có retry amplification không? | Request/attempt rate tăng ở dependency và nhiều tầng cùng retry |
| Nhánh lỗi có nằm trên critical path không? | Thời gian hoàn tất của các nhánh và logic join |
| Các service có cùng trace context không? | Trace ID, parent span ID và propagation |
| Có lỗi tài nguyên đi kèm không? | Connection pool, thread pool, queue, CPU, memory và rate limit |
| Biện pháp giảm tác động đã phù hợp chưa? | Deadline, retry budget, backoff+jitter, circuit breaker, bulkhead và idempotency |

## Thực hành tốt

- Instrument cả client và server ở ranh giới dịch vụ để so sánh thời gian hai phía.
- Ghi status ERROR, exception event và error type phù hợp; không suy ra nguyên nhân chỉ từ màu span.
- Biểu diễn từng retry attempt hoặc ghi event/attribute đủ để nhận diện số lần thử.
- Đặt deadline tổng và timeout riêng cho dependency; bảo đảm timeout không vượt thời gian request còn lại.
- Chỉ retry lỗi tạm thời; giới hạn attempt, dùng backoff có jitter và retry budget.
- Dùng idempotency key cho thao tác có side effect như thanh toán hoặc tạo đơn hàng.
- Kiểm tra server có dừng công việc khi client hủy request hay không.
- Theo dõi queue, connection pool và concurrency để phát hiện tác động lan truyền.
- Dùng trace để tìm critical path, không cộng duration của các span lồng nhau hoặc chạy song song.
- Đối chiếu trace với log và metrics để phân biệt lỗi gốc, triệu chứng và phạm vi ảnh hưởng.
- Giữ span attributes có giá trị vận hành; không ghi token, mật khẩu, payload nhạy cảm hoặc dữ liệu cá nhân.
- Đánh giá sampling trước khi dùng trace để so sánh tỷ lệ lỗi và latency tổng thể.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry – Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry Java – Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java – API](https://opentelemetry.io/docs/languages/java/api/)
