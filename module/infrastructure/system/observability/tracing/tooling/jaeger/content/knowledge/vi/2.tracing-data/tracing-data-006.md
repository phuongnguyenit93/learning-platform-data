# Tài nguyên (resource), instrumentation scope và nguồn phát sinh span

Trong Jaeger v2, chất lượng dữ liệu truy vết phụ thuộc vào cách ứng dụng tạo span và gắn thông tin nhận dạng cho span. Jaeger tiếp nhận, xử lý, lưu trữ và cung cấp khả năng truy vấn trace; nó không tự suy ra đầy đủ service, phiên bản ứng dụng hay thư viện đã tạo ra từng operation. Các thông tin đó đến từ OpenTelemetry SDK, instrumentation và những thành phần xử lý telemetry trên đường truyền.

Bài học này phân biệt ba lớp thường xuất hiện cùng nhau trong một trace:

- **Resource** mô tả thực thể đang phát telemetry, chẳng hạn một service instance, process, container hoặc pod.
- **Instrumentation scope** mô tả đơn vị phần mềm tạo telemetry, thường là một instrumentation library, package hoặc module.
- **Span** ghi lại một operation cụ thể đã xảy ra trong ứng dụng hoặc thư viện.

Nắm rõ ba lớp này giúp đặt tên service nhất quán, phân biệt các replica, tìm đúng nguồn tạo span và điều tra trace bị thiếu hoặc bị phân mảnh.

## 1. Vị trí của Resource, scope và span trong luồng Jaeger v2

Một request có thể đi qua nhiều service. Mỗi service hoặc thư viện tạo span bằng OpenTelemetry Tracing API. SDK gắn Resource và instrumentation scope vào span, áp dụng sampling, chạy span processor rồi chuyển dữ liệu qua OTLP. Jaeger v2 nhận dữ liệu ở OTLP receiver và đưa trace qua pipeline được cấu hình để xử lý, lưu trữ và truy vấn.

~~~mermaid
flowchart LR
    A["Request, message hoặc job"] --> B["Ứng dụng và instrumentation"]
    B --> C["Tracer và OpenTelemetry SDK"]
    C --> D["Resource + InstrumentationScope + Span"]
    D --> E["Sampling, SpanProcessor, OTLP Exporter"]
    E --> F["Jaeger v2 OTLP Receiver"]
    F --> G["Trace pipeline processors"]
    G --> H["Jaeger storage exporter"]
    H --> I["Storage backend"]
    I --> J["Query API và Jaeger UI"]
~~~

Jaeger v2 được xây dựng trên nền tảng OpenTelemetry Collector và có thể đảm nhiệm vai trò collector, query, ingester hoặc all-in-one tùy cấu hình triển khai. Trong pipeline nhận trace, receiver tiếp nhận dữ liệu, processor có thể gom lô hoặc làm giàu dữ liệu, còn exporter chuyển span tới storage. Có thể đặt một OpenTelemetry Collector riêng phía trước Jaeger để thu thập hoặc xử lý telemetry trước khi chuyển tiếp. [Tài liệu kiến trúc Jaeger v2](https://www.jaegertracing.io/docs/2.2/architecture/).

Cần phân biệt hai việc:

1. **Tạo span** xảy ra ở ứng dụng hoặc instrumentation library. Span mô tả operation được quan sát.
2. **Tiếp nhận và lưu span** xảy ra ở Jaeger hoặc Collector. Backend không thể tạo lại một span chưa từng được instrumentation phát ra hoặc đã bị loại bỏ trước khi export.

Một trace là tập hợp các span có cùng TraceId và các quan hệ nhân quả được biểu diễn bằng ParentSpanId hoặc links. Trace không phải một bản ghi duy nhất được gửi đi trong một request OTLP; các span của cùng trace có thể đến ở những batch, resource và instrumentation scope khác nhau. [Mô hình dữ liệu trace của OpenTelemetry](https://opentelemetry.io/docs/specs/otel/trace/data-model/).

## 2. Resource: thực thể phát sinh telemetry

Resource là tập thuộc tính nhận dạng thực thể mà telemetry được tạo ra cho thực thể đó. Trong tracing, Resource thường đại diện cho service instance, process, container, pod, host hoặc môi trường cloud. Nhiều span có thể dùng chung một Resource vì chúng được phát ra từ cùng một thực thể chạy ứng dụng.

Ví dụ, một deployment có ba replica của service **checkout-api**. Cả ba replica thuộc cùng một service, nhưng mỗi replica là một instance riêng:

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| **service.name** | **checkout-api** | Tên logic của service |
| **service.namespace** | **commerce** | Nhóm logic chứa service |
| **service.version** | **2026.12.0** | Phiên bản service đang chạy |
| **service.instance.id** | **pod-uid-7f3a...** | Định danh một instance cụ thể |
| **deployment.environment.name** | **production** | Môi trường triển khai |
| **k8s.cluster.name** | **prod-ap-southeast-1** | Cluster Kubernetes |
| **k8s.namespace.name** | **commerce-prod** | Namespace của Kubernetes |
| **k8s.pod.name** | **checkout-api-7f3a** | Pod đang chạy ứng dụng |
| **telemetry.sdk.language** | **java** | Ngôn ngữ của OpenTelemetry SDK |
| **telemetry.sdk.version** | **1.x** | Phiên bản SDK |

### 2.1. Các thuộc tính nhận dạng service

**service.name** là thuộc tính quan trọng nhất để nhận diện service phát telemetry. Giá trị này phải ổn định giữa các replica của cùng một service. Ví dụ, tất cả pod của **checkout-api** đều dùng **service.name=checkout-api**, không đặt tên theo pod như **checkout-api-7f3a** hoặc **checkout-api-7f3b**.

Nếu không cấu hình tên service, SDK có thể dùng giá trị dự phòng dạng **unknown_service** hoặc **unknown_service:<process>**. Những giá trị này khiến dữ liệu khó phân nhóm và làm việc tìm service trong Jaeger kém rõ ràng. Hãy đặt tên rõ ràng bằng cấu hình SDK hoặc biến môi trường **OTEL_SERVICE_NAME**.

**service.namespace** nhóm các service có liên quan về mặt logic, ví dụ **commerce**, **identity** hoặc **platform**. Nó không đồng nghĩa với **k8s.namespace.name**. Một bên là namespace logic của hệ thống; bên kia là namespace triển khai trong Kubernetes. Hai giá trị có thể trùng nhau nhưng không bắt buộc.

**service.version** giúp đối chiếu latency hoặc lỗi giữa các phiên bản phát hành. **service.instance.id** phân biệt các instance của cùng một service. Theo semantic conventions, **service.name** giữ nguyên giữa các replica theo chiều ngang; **service.instance.id** phải phân biệt được từng instance trong cùng cặp **service.namespace** và **service.name**. [Service semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/service/).

### 2.2. Chọn đúng thuộc tính cho đúng phạm vi

Resource chứa thông tin tương đối ổn định trong vòng đời của thực thể chạy ứng dụng. Các dữ liệu thay đổi theo từng request hoặc operation nên được đặt ở span attribute hoặc span event.

Ví dụ:

- **service.name=checkout-api** là Resource attribute.
- **service.instance.id** và **k8s.pod.name** là Resource attribute.
- **http.request.method**, **http.route**, **db.system.name** mô tả operation và thường thuộc span.
- **order.id**, **user.id** hoặc mã request nếu thực sự cần cho điều tra phải được cân nhắc kỹ về cardinality và quyền riêng tư; không đưa chúng vào Resource dùng chung cho mọi span.

Không đưa token, mật khẩu, session secret hoặc dữ liệu cá nhân nhạy cảm vào Resource hay span attribute. Các thuộc tính có cardinality rất cao cũng có thể làm tăng chi phí lưu trữ, lập chỉ mục và truy vấn.

## 3. Instrumentation scope: đơn vị phần mềm tạo telemetry

Instrumentation scope là đơn vị logic của phần mềm mà telemetry được gắn với. Scope thường đại diện cho instrumentation library, framework, package, class hoặc module. Một scope thường được nhận dạng bằng bộ giá trị:

- **name**: tên đơn vị phần mềm, nên đủ rõ để phân biệt nguồn phát telemetry.
- **version**: phiên bản của library hoặc đơn vị phần mềm, nếu có.
- **schema_url**: URL mô tả schema telemetry mà scope tuân theo, nếu có.
- **attributes**: các thuộc tính bổ sung của scope, nếu cần.

Trong OpenTelemetry, ứng dụng lấy Tracer từ TracerProvider bằng một tên scope. Các span được tạo từ Tracer đó mang cùng instrumentation scope. Với thư viện instrumentation, tên và phiên bản của chính thư viện thường là lựa chọn phù hợp. Với instrumentation viết trong ứng dụng, có thể dùng tên package hoặc module nghiệp vụ, ví dụ **com.acme.checkout**. [Khái niệm instrumentation scope](https://opentelemetry.io/docs/concepts/instrumentation-scope/).

### 3.1. Scope khác Resource như thế nào?

Một service có thể phát span từ nhiều scope khác nhau. Ví dụ **checkout-api** có thể tạo:

- Span HTTP server từ instrumentation của framework web.
- Span truy vấn cơ sở dữ liệu từ instrumentation của JDBC hoặc driver tương ứng.
- Span nghiệp vụ từ tracer do nhóm phát triển tự tạo.

Các span này có thể dùng chung Resource **checkout-api**, nhưng scope khác nhau vì chúng được tạo từ những thư viện hoặc module khác nhau.

| Lớp dữ liệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Resource | Thực thể nào đang chạy và phát telemetry? | **checkout-api**, instance **pod-7f3a** |
| Instrumentation scope | Đơn vị phần mềm nào tạo telemetry? | **io.opentelemetry.jdbc**, **com.acme.checkout** |
| Span | Operation nào đã được quan sát? | **SELECT orders**, **POST /checkout** |

Không dùng tên instrumentation scope để thay cho **service.name**. Một thư viện HTTP có thể được dùng bởi nhiều service; scope nhận diện thư viện đó, còn Resource nhận diện service đang chạy nó.

### 3.2. Khi nào cần quan tâm tới scope?

Scope hữu ích khi điều tra sự khác biệt giữa các nguồn instrumentation. Ví dụ, cùng một service có span HTTP và span database; nếu latency chỉ tăng ở span do database instrumentation tạo ra, việc nhận diện scope giúp khoanh vùng thư viện hoặc phiên bản có liên quan.

Nếu tự tạo tracer, hãy đặt tên có ý nghĩa và ổn định. Tránh tạo tên scope động theo request, user hoặc pod. Nếu có thể, cung cấp cả phiên bản để đối chiếu thay đổi giữa các lần nâng cấp instrumentation.

## 4. Nguồn phát sinh span và cấu trúc một span

Span đại diện cho một operation trong ứng dụng hoặc thư viện. Instrumentation gọi Tracing API khi operation bắt đầu, cập nhật span trong quá trình thực thi và kết thúc span khi operation hoàn thành. Span ghi nhận operation đã xảy ra; nó không điều khiển logic thực thi của ứng dụng.

Các nguồn span phổ biến gồm:

- **Inbound server instrumentation**: ghi nhận request đi vào HTTP server hoặc RPC server.
- **Outbound client instrumentation**: ghi nhận request ứng dụng gửi tới service hoặc hệ thống bên ngoài.
- **Database instrumentation**: ghi nhận truy vấn hoặc thao tác với database.
- **Messaging instrumentation**: ghi nhận publish, receive hoặc xử lý message.
- **Framework và thư viện**: tự động tạo span khi instrumentation tương ứng được bật.
- **Manual instrumentation**: lập trình viên tạo span cho một bước nghiệp vụ mà instrumentation tự động không thể mô tả đủ rõ.

Một span thường chứa các trường sau:

| Trường | Vai trò |
|---|---|
| **TraceId** | Định danh trace mà span thuộc về |
| **SpanId** | Định danh duy nhất của span trong trace |
| **ParentSpanId** | Span cha, nếu có |
| **Name** | Tên operation, ví dụ **POST /checkout** |
| **Kind** | Vai trò của span trong giao tiếp |
| **StartTimestamp**, **EndTimestamp** | Thời điểm bắt đầu và kết thúc |
| **Attributes** | Thuộc tính mô tả operation |
| **Events** | Sự kiện có timestamp xảy ra trong operation |
| **Links** | Quan hệ với span khác ngoài mô hình cha-con |
| **Status** | Trạng thái kết quả, chẳng hạn **Error** |

### 4.1. SpanKind mô tả vai trò của operation

Các loại SpanKind chính:

- **SERVER**: xử lý request đến từ bên ngoài, ví dụ API nhận **POST /checkout**.
- **CLIENT**: gửi request tới hệ thống khác, ví dụ **checkout-api** gọi **payment-api**.
- **PRODUCER**: tạo hoặc gửi message cho xử lý bất đồng bộ.
- **CONSUMER**: nhận hoặc xử lý message.
- **INTERNAL**: operation nội bộ không trực tiếp đại diện cho request gửi hoặc nhận qua ranh giới bên ngoài.

Không nên dùng một span để mô tả đồng thời hai vai trò. Ví dụ, khi **checkout-api** nhận request rồi gọi **payment-api**, span SERVER mô tả request đến **checkout-api**; một span CLIENT riêng mô tả lời gọi đi tới **payment-api**.

### 4.2. Quan hệ cha-con và context propagation

Các span trong cùng trace chia sẻ TraceId. Span con lưu ParentSpanId trỏ tới SpanId của span cha. Khi request đi qua ranh giới service, context propagation truyền TraceId và SpanId hiện tại qua giao thức, thường bằng W3C Trace Context với header **traceparent**. Service tiếp theo đọc context này để tạo span con hoặc span có quan hệ phù hợp.

Nếu mỗi service tự tạo root span mà không truyền context, Jaeger có thể hiển thị các trace riêng lẻ thay vì một trace phân tán xuyên suốt. Với xử lý bất đồng bộ hoặc fan-out, links có thể biểu diễn quan hệ nhân quả không phù hợp với mô hình một span cha duy nhất.

Tên span nên thể hiện loại operation, không chứa định danh biến thiên của từng request. Ví dụ **GET /orders/{orderId}** dễ nhóm và phân tích hơn **GET /orders/982173**, trong khi mã đơn hàng nếu cần có thể là span attribute được kiểm soát.

## 5. Resource và scope được đóng gói trong OTLP như thế nào?

Trong mô hình trace OTLP, dữ liệu được tổ chức theo cấu trúc logic **ResourceSpans → ScopeSpans → Span**:

~~~text
ResourceSpans
├── Resource
│   ├── service.name = "checkout-api"
│   ├── service.namespace = "commerce"
│   ├── service.version = "2026.12.0"
│   └── service.instance.id = "pod-7f3a"
└── ScopeSpans
    ├── InstrumentationScope
    │   ├── name = "com.acme.checkout"
    │   └── version = "3.4.1"
    └── Spans
        ├── Span: POST /checkout
        │   ├── trace_id
        │   ├── span_id
        │   ├── parent_span_id
        │   ├── kind = SERVER
        │   └── attributes
        └── Span: calculate-total
            ├── trace_id
            ├── span_id
            ├── parent_span_id
            ├── kind = INTERNAL
            └── attributes
~~~

Đây là sơ đồ khái niệm để minh họa cách nhóm dữ liệu, không phải payload JSON OTLP có thể gửi trực tiếp. Một ResourceSpans nhóm các span cùng Resource; bên trong có thể có nhiều ScopeSpans. Mỗi ScopeSpans nhóm các span được tạo từ cùng instrumentation scope.

Việc nhóm theo Resource và scope độc lập với việc các span thuộc cùng trace hay không. Một request OTLP có thể mang span của nhiều trace; ngược lại, các span của một trace có thể được gửi ở nhiều request, thuộc nhiều Resource và nhiều scope. Backend dựng lại trace dựa vào TraceId, SpanId, ParentSpanId và links, không dựa vào ranh giới batch OTLP.

Điều này có ý nghĩa thực tế: một trace đi qua **checkout-api**, **inventory-api** và **payment-api** sẽ có Resource tương ứng cho từng service. Mỗi service có thể phát span từ nhiều instrumentation scope. Jaeger dùng quan hệ trace để ghép hành trình request, trong khi Resource và scope cung cấp ngữ cảnh để biết span đến từ đâu.

## 6. Cấu hình Resource khi gửi trace tới Jaeger v2

Với các OpenTelemetry SDK hỗ trợ cấu hình qua biến môi trường, có thể đặt tên service, metadata và OTLP endpoint như sau:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2026.12.0,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4318
~~~

Trong ví dụ này, ứng dụng gửi trace bằng OTLP HTTP/protobuf tới receiver của Jaeger v2 qua cổng 4318. Nếu dùng OTLP gRPC, cấu hình protocol và endpoint phải khớp với receiver đang mở, thường là cổng 4317. Tên DNS, cổng, TLS và đường mạng phải phù hợp với môi trường triển khai thực tế.

### 6.1. Bổ sung thông tin instance trong Kubernetes

Trong Kubernetes, có thể dùng Downward API để cung cấp thông tin pod cho container. Ví dụ sau giả định một pod chạy một service instance:

~~~yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: OTEL_SERVICE_NAME
    value: checkout-api
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.namespace=commerce,service.version=2026.12.0,service.instance.id=$(POD_UID),k8s.namespace.name=$(POD_NAMESPACE),k8s.pod.name=$(POD_NAME)
~~~

Kubernetes mở rộng các biến đã khai báo trước trong giá trị **env**, vì vậy hãy đặt POD_NAME, POD_UID và POD_NAMESPACE trước OTEL_RESOURCE_ATTRIBUTES. Nếu một pod chứa nhiều process hoặc nhiều container cùng phát telemetry cho cùng service, cần bảo đảm **service.instance.id** phân biệt đúng instance theo cách triển khai đó; không mặc định dùng chung một ID cho các process độc lập.

Có thể thu thập thêm metadata Kubernetes bằng resource detector hoặc Kubernetes Attributes Processor trong Collector. Khi dùng processor, cần bảo đảm Collector có quyền đọc metadata Kubernetes và có thể liên kết chính xác telemetry với pod nguồn. Không gán **service.instance.id** ở Collector nếu Collector không xác định chắc chắn instance đã phát span.

### 6.2. Vai trò của pipeline Jaeger v2

Luồng xử lý trace điển hình:

1. Ứng dụng tạo span, gắn Resource và scope bằng OpenTelemetry SDK.
2. SDK áp dụng sampler và span processor; chỉ những span được giữ lại và export mới đi tiếp.
3. OTLP exporter gửi span tới OTLP receiver của Jaeger v2 hoặc Collector đứng trước Jaeger.
4. Trace pipeline chạy các processor đã cấu hình, chẳng hạn batch, memory limiter hoặc tail sampling nếu phù hợp.
5. Jaeger storage exporter ghi span vào storage backend.
6. Query service đọc dữ liệu để Jaeger UI hiển thị trace.

Tên receiver, processor và exporter phải tồn tại trong bản phân phối Jaeger đang dùng và được khai báo trong pipeline tương ứng. Với triển khai production, cần tính đến lưu lượng đỉnh, khả năng đáp ứng của storage và cơ chế buffer. Tài liệu Jaeger v2 mô tả lựa chọn ghi trực tiếp vào storage hoặc dùng Kafka làm lớp đệm khi cần tách collector và ingester. [Kiến trúc và lựa chọn triển khai Jaeger v2](https://www.jaegertracing.io/docs/2.2/architecture/).

## 7. Phân tích một trace trong Jaeger

Giả sử một request đặt hàng đi qua ba service:

1. **frontend-api** nhận request và tạo span SERVER.
2. **frontend-api** gọi **checkout-api**, tạo span CLIENT.
3. **checkout-api** nhận request và tạo span SERVER; sau đó tạo span INTERNAL để tính tổng đơn hàng.
4. **checkout-api** gọi **inventory-api** và **payment-api**, mỗi lời gọi có span CLIENT tương ứng.
5. Hai service phía sau tạo span SERVER khi tiếp nhận request.

Khi đọc trace trong Jaeger, hãy đi theo ba câu hỏi:

- **Service nào thực hiện operation?** Đọc Resource, đặc biệt là **service.name**, **service.namespace**, **service.version** và **service.instance.id**.
- **Thành phần phần mềm nào tạo span?** Kiểm tra instrumentation scope name và version nếu dữ liệu có cung cấp.
- **Operation nào đã xảy ra và mất bao lâu?** Đọc span name, kind, timestamp, attributes, events, status và quan hệ cha-con.

Ví dụ, nhiều span của **checkout-api** có thể đến từ cùng một service instance nhưng khác scope. Nếu span HTTP chậm, hãy so sánh với span database hoặc span nghiệp vụ cùng trace để tìm đoạn thời gian tăng bất thường. Nếu một phiên bản instrumentation tạo ra span thiếu thuộc tính, scope version giúp khoanh vùng thay đổi sau khi nâng cấp thư viện.

Không suy ra service từ tên span hoặc tên scope. Span **execute** có thể xuất hiện ở nhiều service và nhiều thư viện; Resource mới cung cấp ngữ cảnh nhận diện service phát telemetry.

## 8. Chẩn đoán dữ liệu thiếu hoặc phân nhóm sai

Hãy kiểm tra theo thứ tự từ nơi tạo span đến nơi truy vấn. Cách này giúp xác định dữ liệu bị thiếu ở SDK, đường truyền OTLP, pipeline hay storage.

| Hiện tượng | Điểm cần kiểm tra | Hướng xử lý |
|---|---|---|
| Service hiển thị là **unknown_service** | **OTEL_SERVICE_NAME**, Resource do SDK tạo | Đặt **service.name** ổn định và khởi động lại workload |
| Mỗi pod xuất hiện như một service riêng | Giá trị **service.name** có chứa pod name hoặc ID động không | Dùng cùng **service.name** cho mọi replica; chuyển định danh replica sang **service.instance.id** và **k8s.pod.name** |
| Không phân biệt được các replica | **service.instance.id**, **k8s.pod.name** | Bổ sung định danh instance duy nhất, kiểm tra Resource của từng pod |
| Không biết thư viện nào tạo span | Instrumentation scope name/version | Cấu hình tracer có tên rõ ràng; cập nhật instrumentation để xuất scope |
| Trace bị tách thành nhiều trace | **traceparent**, context propagation ở client/server, messaging propagator | Bật instrumentation phù hợp và kiểm tra inject/extract context ở mỗi ranh giới |
| Không thấy span nào | Instrumentation, sampler, exporter, endpoint, receiver và traces pipeline | Kiểm tra lần lượt SDK, protocol/cổng OTLP, receiver, processor, exporter và storage |
| Trace chỉ có một phần span | Head sampling ở SDK, tail sampling ở Collector, lỗi export hoặc storage quá tải | Kiểm tra sampling policy, lỗi gửi dữ liệu, queue và khả năng ghi của storage |

Một số điểm cần nhớ khi điều tra:

- **Sampling ở SDK xảy ra sớm.** Span bị loại bởi sampler trước khi export sẽ không xuất hiện trong Jaeger. Collector không thể khôi phục span chưa được gửi.
- **Tail sampling cần đủ dữ liệu để ra quyết định.** Nếu cấu hình tail sampling ở Collector, cần xem xét việc gom các span của cùng trace, thời gian chờ và chính sách khi Collector quá tải.
- **Protocol và port phải khớp.** OTLP/gRPC thường dùng 4317; OTLP HTTP thường dùng 4318. Gửi HTTP tới receiver chỉ bật gRPC hoặc ngược lại sẽ gây lỗi tiếp nhận.
- **Pipeline phải nối đủ receiver, processor và exporter.** Có receiver đang mở không đồng nghĩa traces pipeline đã được cấu hình để ghi dữ liệu vào storage.
- **Storage và query là hai chặng riêng.** Receiver có thể đã nhận span nhưng UI chưa truy vấn được nếu exporter ghi lỗi, storage không khả dụng hoặc khoảng thời gian tìm kiếm không phù hợp.
- **Scope không thay thế instrumentation.** Có scope name rõ ràng không đảm bảo mọi operation đều có span; cần kiểm tra instrumentation có thực sự tạo span cho operation cần quan sát hay không.

Khi cần xác nhận Collector đã nhận span, có thể dùng debug exporter trong môi trường kiểm thử hoặc bật logging phù hợp theo cấu hình Jaeger v2. Chỉ bật ở phạm vi và thời gian cần thiết vì dữ liệu span có thể chứa thông tin nhạy cảm; không ghi payload nhạy cảm vào log vận hành.

## 9. Nguyên tắc triển khai

- Dùng **service.name** ổn định cho tất cả replica của cùng service.
- Cung cấp **service.version** và thông tin môi trường để so sánh giữa các lần phát hành.
- Dùng **service.instance.id** để phân biệt instance; giữ **service.namespace** riêng với **k8s.namespace.name**.
- Chỉ đặt thông tin tương đối ổn định ở Resource; đặt dữ liệu theo request ở span attribute hoặc event.
- Đặt tên instrumentation scope rõ ràng, có phiên bản khi có thể.
- Tạo span cho operation có ý nghĩa; dùng SpanKind đúng vai trò và truyền context qua ranh giới service.
- Tránh tên span chứa ID biến thiên và tránh thuộc tính có cardinality cao nếu không có nhu cầu điều tra rõ ràng.
- Kiểm soát dữ liệu nhạy cảm trước khi export và trước khi bật debug logging.
- Kiểm tra sampling, OTLP receiver, pipeline và storage khi trace bị thiếu.

## 10. Checklist thực hành

Trước khi xem một trace là đủ ngữ cảnh để phân tích, hãy xác nhận:

- [ ] Các service đã đặt **service.name** ổn định và dễ nhận diện.
- [ ] Các replica có **service.instance.id** phù hợp.
- [ ] Resource có thông tin phiên bản và môi trường cần thiết.
- [ ] **service.namespace** không bị nhầm với Kubernetes namespace.
- [ ] Instrumentation scope thể hiện được library hoặc module tạo span.
- [ ] Span có tên operation rõ ràng, SpanKind hợp lý và timestamp hợp lệ.
- [ ] Context được truyền qua các lời gọi đồng bộ hoặc bất đồng bộ.
- [ ] Sampler và exporter của SDK hoạt động theo chính sách mong muốn.
- [ ] OTLP protocol, endpoint và receiver của Jaeger v2 khớp nhau.
- [ ] Trace pipeline có exporter ghi được vào storage backend.

## Tài liệu tham khảo

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.2/architecture/)
- [OpenTelemetry — Resources](https://opentelemetry.io/docs/concepts/resources/)
- [OpenTelemetry — Service semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/service/)
- [OpenTelemetry — Instrumentation scope](https://opentelemetry.io/docs/concepts/instrumentation-scope/)
- [OpenTelemetry — Traces data model](https://opentelemetry.io/docs/specs/otel/trace/data-model/)
