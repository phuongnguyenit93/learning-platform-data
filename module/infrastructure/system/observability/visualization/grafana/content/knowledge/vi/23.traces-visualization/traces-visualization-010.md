# Nhận diện giới hạn do lấy mẫu, thiếu span và dữ liệu chưa đầy đủ

## 1. Vì sao một trace hiển thị chưa chắc đã đầy đủ?

Trong chương **Hiển thị trace** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana được dùng để quan sát traces từ **Tempo** hoặc nguồn tương thích, bên cạnh metrics từ Prometheus và logs từ Loki. Trace giúp người vận hành theo dõi một request qua nhiều service, nhưng dữ liệu hiển thị có thể chỉ là **một phần của hành trình thực tế**.

Một trace có thể chỉ còn root span mà thiếu child spans; có child nhưng mất parent; không có span của một service trung gian; hoặc có vẻ kết thúc trước khi request hoàn tất. Những biểu hiện này không tự động chứng minh service không được gọi hay không có lỗi. Chúng có thể đến từ **sampling**, context propagation bị đứt, instrumentation không tạo span, exporter/collector làm rơi dữ liệu, giới hạn ingest, retention, truy vấn quá sớm hoặc bộ lọc trong Grafana.

Cần phân biệt ba câu hỏi:

1. **Trace có được ghi nhận không?** Có trace ID và ít nhất một span được gửi/lưu?
2. **Trace có đầy đủ không?** Các spans cần thiết có mặt, liên kết parent-child đúng và thời gian hợp lý?
3. **Trace có đại diện cho mọi request không?** Chính sách sampling và khả năng ingest có khiến trace này chỉ là một mẫu của traffic?

Một trace mở được bằng ID chỉ chứng minh hệ thống còn lưu được một phần dữ liệu của trace đó. Nó không chứng minh tất cả spans đã đến, và cũng không chứng minh những request không xuất hiện đã không xảy ra.

**Sau bài học, người học có thể:**

- Phân biệt trace, span, root span, child span, span link, event và trace context.
- Nhận diện trace bị lấy mẫu, span bị thiếu, trace đến muộn và trace bị cắt cụt.
- Giải thích head-based sampling, parent-based sampling và tail-based sampling; biết điểm đặt sampling ảnh hưởng dữ liệu ra sao.
- Kiểm tra propagation của trace context qua HTTP, gRPC, messaging và các ranh giới process.
- Dùng Grafana Tempo/Explore để tìm trace, đọc waterfall, xem attributes/events/status và đối chiếu các nguồn telemetry.
- Khoanh vùng nguyên nhân tại SDK, exporter, OpenTelemetry Collector, transport, Tempo ingest, query và retention.
- Không kết luận sai từ một trace đơn lẻ; ghi nhận giới hạn quan sát và mức độ tin cậy của bằng chứng.
- Thiết kế lab tái hiện missing span/sampling và xây checklist điều tra.

> **Nguyên tắc:** Trace là dữ liệu quan sát được sau instrumentation, sampling và vận chuyển. Grafana chỉ hiển thị dữ liệu mà backend trả về; một span không xuất hiện trên màn hình không đủ để kết luận thao tác tương ứng không xảy ra.

## 2. Mô hình trace và span: những gì có thể bị thiếu?

### 2.1. Trace là một hành trình, span là một đơn vị công việc

Một **trace** gom các spans liên quan đến cùng một operation phân tán, thường được nhận diện bằng **trace_id**. Mỗi **span** mô tả một operation có thời điểm bắt đầu/kết thúc và mang **span_id**. Một span có thể có:

- **trace_id**: định danh trace.
- **span_id**: định danh span trong trace.
- **parent_span_id**: span cha; root span không có parent.
- **name**: tên operation, ví dụ GET /checkout hoặc SELECT orders.
- **start_time**, **end_time** và duration.
- **kind**: INTERNAL, SERVER, CLIENT, PRODUCER, CONSUMER theo OpenTelemetry.
- **attributes**: service, route, status code, database system, peer hoặc các thuộc tính đã instrument.
- **events**: sự kiện có timestamp trong vòng đời span, ví dụ exception event.
- **status**: trạng thái span, có thể unset/OK/ERROR theo semantic conventions.
- **links**: liên kết tới span context khác mà không nhất thiết là quan hệ parent-child.

**Root span** thường đại diện request/operation cấp cao ở entry point. Các child spans biểu diễn công việc bên trong hoặc downstream calls. Một trace có thể có nhiều nhánh song song, không phải luôn là một chuỗi thẳng.

### 2.2. Ví dụ trace hoàn chỉnh

~~~text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
└── API GET /checkout                  SERVER  240 ms
    ├── auth.validate                  INTERNAL  12 ms
    ├── inventory.reserve              CLIENT    80 ms
    │   └── inventory POST /reserve    SERVER    65 ms
    └── orders.insert                  CLIENT    90 ms
        └── PostgreSQL INSERT orders   INTERNAL  72 ms
~~~

Trong ví dụ, span API là root. Span inventory.reserve phía checkout là client call; service inventory nhận request và tạo server span con nếu context được truyền đúng. Database operation có thể là child của orders service. Waterfall giúp thấy duration và quan hệ lồng nhau.

### 2.3. Trace không phải bản ghi request duy nhất

Một request có thể tạo nhiều spans: server, client, database, cache, messaging, retry. Một span cũng có thể bao gồm nhiều events. Vì vậy:

- **Số spans không bằng số requests.**
- Một trace có nhiều spans không có nghĩa có nhiều requests.
- Một span bị thiếu không nhất thiết là request bị mất.
- Một trace ID có thể không có root span trong dữ liệu hiện tại.
- Một operation có thể liên kết qua span links thay vì parent-child, chẳng hạn batch consumer xử lý nhiều message contexts.

Không lấy số rows trong trace search làm tổng số requests của service.

### 2.4. Parent-child, span link và context không giống nhau

Quan hệ parent-child mô tả cấu trúc lồng nhau của một trace. **Span link** liên kết một span với context khác, thường hữu ích cho batch/asynchronous processing hoặc khi một operation liên quan nhiều traces. Link không biến span được liên kết thành child span và không nhất thiết xuất hiện như một nhánh trong cây.

**trace_id** và **span_id** thuộc trace context. **baggage** là cơ chế truyền các key-value context riêng; không thay thế parent span ID và không tự tạo quan hệ trace. Không nhét dữ liệu nhạy cảm vào baggage hoặc span attributes vì chúng có thể được truyền và lưu ở nhiều hệ thống.

## 3. Các dạng trace không đầy đủ và cách gọi chính xác

| Hiện tượng quan sát | Mô tả | Không nên vội kết luận |
| --- | --- | --- |
| Chỉ có root span | Trace chỉ hiển thị entry span | Downstream không được gọi |
| Thiếu một child span | Parent có nhưng operation con không hiện | Child service không chạy |
| Có child nhưng thiếu parent | Span tồn tại, parent context không có trong dữ liệu trả về | Span là root thật |
| Trace bị chia thành nhiều trace IDs | Context bị tạo mới hoặc propagation đứt | Hai phần chắc chắn là hai requests |
| Trace chỉ có một phần thời gian | Spans đến trễ, bị drop hoặc trace kết thúc trước khi flush | Request đã kết thúc sớm |
| Không tìm thấy trace | Sampling, ingest, retention, query scope hoặc sai ID | Request không tồn tại |
| Waterfall có khoảng trống | Span không được tạo, không được lưu, hoặc operation chờ mà không có instrumentation | Service đang idle |
| Span duration âm/không hợp lý | Clock skew, timestamp lỗi hoặc instrumentation sai | Backend xử lý âm thời gian |
| Trace có ERROR nhưng thiếu exception event | Status được set nhưng event không được ghi hoặc bị lọc | Không có exception |
| Có span nhưng thiếu attributes | Instrumentation/collector filtering hoặc semantic conventions khác | Attribute có giá trị rỗng ở ứng dụng |

### 3.1. Missing span là mô tả quan sát, không phải nguyên nhân

Hãy mô tả cụ thể: “Trace X có server span ở checkout nhưng không có client span tới inventory” thay vì kết luận “inventory không được gọi”. Sau đó kiểm tra logs, metrics, access logs, service mesh, network telemetry và code instrumentation để tìm nguyên nhân.

### 3.2. Trace có thể đến không theo thứ tự

Spans được export theo batch và truyền qua mạng; child span có thể đến Tempo trước parent, hoặc các phần trace đến ở những thời điểm khác nhau. Backend có thể hiển thị trace tạm thời chưa đủ, đặc biệt khi request còn chạy hoặc exporter chưa flush. Một lần query ngay sau khi request hoàn tất có thể khác kết quả sau một khoảng chờ.

**Trace completeness là trạng thái theo thời điểm quan sát.** Khi cần bằng chứng đầy đủ, lặp lại truy vấn sau khi pipeline có thời gian flush/ingest và đối chiếu thời điểm cuối của spans.

## 4. Sampling: vì sao một số requests không có trace?

### 4.1. Sampling là quyết định chọn một phần telemetry

Trong hệ thống có hàng triệu requests, lưu mọi span có thể tốn dung lượng, băng thông và chi phí xử lý. Sampling chọn một phần traces để gửi/lưu. Nếu tỷ lệ sampling là 10%, về mặt kỳ vọng chỉ một phần requests được giữ lại theo chính sách; con số thực tế không bảo đảm chính xác 10% trong một cửa sổ nhỏ.

Sampling là **giới hạn chủ động của tập dữ liệu**, không tự động là lỗi. Dashboard cần cho người đọc biết trace search đang phản ánh dữ liệu sampled.

### 4.2. Head-based sampling

**Head-based sampling** quyết định giữ hay bỏ trace ở đầu hành trình, thường tại SDK hoặc nơi nhận request đầu tiên. Quyết định được đưa ra trước khi biết đầy đủ duration, status hoặc lỗi xảy ra về sau.

Ưu điểm:

- Quyết định sớm, dễ triển khai ở SDK hoặc gateway.
- Giới hạn telemetry ngay từ đầu, giảm chi phí gửi/ingest.
- Khi parent-based propagation được cấu hình đúng, các services có thể tuân theo cùng quyết định.

Giới hạn:

- Một request được chọn bỏ có thể không có trace đầy đủ ở mọi service.
- Không biết trước request cuối cùng có ERROR hoặc latency cao; một request hiếm nhưng quan trọng có thể bị bỏ.
- Nếu các service tự quyết định sampling độc lập, trace có thể bị phân mảnh hoặc thiếu spans.

**Parent-based sampler** thường giữ tính nhất quán bằng cách tuân theo sampling decision của parent context; root sampler đưa ra quyết định ban đầu. Cấu hình sai hoặc context không được truyền khiến downstream không biết quyết định trước đó.

### 4.3. Tail-based sampling

**Tail-based sampling** trì hoãn quyết định đến khi đã thu thập đủ hoặc chờ một khoảng thời gian để xem đặc điểm của trace. OpenTelemetry Collector có thể dùng processor tail sampling để giữ trace dựa trên status, latency, attributes hoặc policy.

Ưu điểm:

- Có thể ưu tiên traces có ERROR, duration dài hoặc attributes cần điều tra.
- Có thể giữ một tỷ lệ nhỏ traces thành công và tỷ lệ cao hơn cho traces lỗi.
- Quyết định dựa trên thông tin đến cuối trace, hữu ích khi lỗi chỉ xuất hiện ở downstream.

Giới hạn:

- Collector cần buffer trace trong bộ nhớ và chờ spans đến.
- Cần định tuyến các spans của cùng trace đến cùng tail-sampling decision point/collector instance hoặc dùng cơ chế phù hợp để đảm bảo trace-aware routing.
- Late spans đến sau khi decision đã được đưa ra có thể không được giữ theo cùng policy.
- Cần sizing memory, decision wait, số traces đang chờ, throughput và overload behavior.

Tail sampling không tự động có nghĩa “Tempo đã lưu tất cả rồi mới chọn”. Trong kiến trúc phổ biến, quyết định tail sampling nằm ở **OpenTelemetry Collector trước khi dữ liệu được gửi tới Tempo**. Xác minh pipeline thực tế để biết sampling xảy ra ở SDK, Collector, gateway hay nhiều nơi.

### 4.4. So sánh head và tail

| Tiêu chí | Head-based | Tail-based |
| --- | --- | --- |
| Thời điểm quyết định | Khi trace bắt đầu | Sau khi đã chờ/thu thập spans |
| Biết status/duration cuối? | Không | Có thể biết |
| Tài nguyên | Quyết định sớm, dễ giới hạn ingest | Buffer và giữ trạng thái trace ở Collector |
| Lựa chọn trace lỗi | Không thể dựa vào lỗi xảy ra sau quyết định | Có thể ưu tiên theo status/latency/attributes |
| Rủi ro thiếu spans | Sampling decision không nhất quán hoặc propagation đứt | Late spans, routing sai, buffer/timeout/overload |
| Tình huống dùng | Kiểm soát chi phí, lưu mẫu đều | Giữ traces lỗi/chậm theo policy |

Có thể kết hợp nhiều lớp sampling. Khi đó phải hiểu **mỗi lớp đang drop bao nhiêu**: một trace được SDK giữ vẫn có thể bị Collector drop, và trace qua Collector vẫn có thể bị policy ở tầng khác loại bỏ.

### 4.5. Sampling probability và sample bias

Sampling theo xác suất không đảm bảo các loại requests được đại diện đồng đều nếu traffic có cấu trúc khác nhau, nhiều service hoặc các lớp sampling nối tiếp. Nếu chỉ nhìn những traces được giữ, bạn có thể thấy tỷ lệ lỗi hoặc latency cao hơn/thấp hơn thực tế do policy ưu tiên error/slow traces.

Không dùng số traces sampled để tính request count hay error rate thay cho metrics có semantics và coverage phù hợp. Với tail sampling ưu tiên lỗi, tập trace lưu lại **cố ý thiên lệch về lỗi**; đó là mục tiêu policy, không phải phân phối traffic tự nhiên.

## 5. Context propagation: trace bị đứt ở ranh giới service

### 5.1. Trace context phải được truyền qua lời gọi

Một service chỉ có thể gắn span con vào trace hiện tại nếu nó nhận được context cha và SDK/instrumentation sử dụng context đó khi tạo span. Với HTTP, chuẩn phổ biến là **W3C Trace Context**, gồm header traceparent và tracestate. OpenTelemetry propagator đọc context từ request đến, đặt nó làm active context và inject context vào request đi.

Nếu một service nhận request nhưng không extract context, nó có thể tạo một **trace mới với root span mới**. Khi đó dashboard có hai trace IDs riêng dù nghiệp vụ là một request đi qua nhiều service.

### 5.2. Những ranh giới thường làm mất context

- **HTTP/gRPC:** middleware không cài propagator, header bị proxy/gateway loại bỏ, client tự tạo request mà không inject context.
- **Message broker:** producer không inject context vào message headers hoặc consumer không extract context; message được xử lý sau một khoảng thời gian dài.
- **Async/background jobs:** công việc được đẩy vào queue nhưng context không được lưu cùng job metadata hoặc không được khôi phục khi worker chạy.
- **Batch processing:** một batch có thể chứa nhiều message thuộc nhiều trace khác nhau; dùng span links có thể đúng hơn chọn một parent duy nhất.
- **Thread/task boundary:** context không được truyền qua executor, goroutine/task hoặc callback do framework/custom code quản lý.
- **Cross-language service:** SDKs/propagators khác nhau hoặc custom header mapping không thống nhất.
- **Trust boundary:** hệ thống chủ động loại context đến từ nguồn không tin cậy hoặc tạo root context mới theo chính sách.

### 5.3. W3C traceparent và baggage

Header traceparent mang trace ID, parent span ID và flags cần thiết để downstream tiếp tục trace context. Tracestate có thể mang vendor-specific state. Baggage là dữ liệu key-value được truyền riêng; nó không thay thế traceparent và không phải bằng chứng về parent-child relationship.

Ví dụ minh họa header dạng W3C:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
~~~

Không copy trace IDs hoặc baggage chứa thông tin nhạy cảm vào ticket công khai. Trace IDs là định danh telemetry, không phải bí mật xác thực, nhưng chúng có thể cho phép người có quyền truy cập tra cứu dữ liệu vận hành.

### 5.4. Cách kiểm tra propagation

1. Chọn một request có request ID hoặc trace ID đã biết ở entry service.
2. Mở span SERVER của entry service và ghi nhận trace ID, span ID, start/end time.
3. Tìm client span mà entry service tạo cho downstream.
4. Kiểm tra outgoing request có inject traceparent không, và service downstream có nhận/extract header không.
5. So trace ID trên client span với server span phía downstream; parent span ID phải trỏ tới client span theo instrumentation convention.
6. Nếu trace IDs khác nhau, kiểm tra propagator, middleware, proxy, queue headers, custom context extraction và root span creation.
7. Nếu context đúng nhưng span không có ở Tempo, tiếp tục kiểm tra exporter/collector/ingest thay vì sửa propagation.

**Lưu ý:** client span và server span có thể là các span riêng cho cùng một RPC; chúng không nhất thiết có cùng span ID. Quan hệ trace ID và parent-child mới là điểm cần đối chiếu.

## 6. Pipeline telemetry: span có thể biến mất ở đâu?

Một pipeline OpenTelemetry điển hình:

~~~mermaid
flowchart LR
  A[Application instrumentation / SDK] --> B[Span processor + OTLP exporter]
  B --> C[OpenTelemetry Collector receiver]
  C --> D[Collector processors / sampling / filtering]
  D --> E[Collector exporter]
  E --> F[Tempo distributor / ingest]
  F --> G[Tempo storage / blocks]
  G --> H[Grafana Explore / TraceQL / trace by ID]
~~~

### 6.1. Tại ứng dụng và SDK

Kiểm tra:

- Instrumentation có tạo span cho operation cần quan sát không?
- Span có được end/flush đúng không? Một span chưa end hoặc process exit đột ngột có thể chưa export.
- Sampler SDK đang dùng là gì, tỷ lệ bao nhiêu và root/parent decision ra sao?
- BatchSpanProcessor queue có bị đầy, exporter timeout hay export error không?
- Auto-instrumentation có bị tắt cho route/client/database operation không?
- Attributes/status có được đặt theo semantic conventions và đúng SDK version không?

Nếu không có span được tạo trong ứng dụng, Tempo không thể khôi phục span đó từ trace còn lại.

### 6.2. Tại exporter và OpenTelemetry Collector

Kiểm tra receiver OTLP, pipeline traces, processors và exporter:

- Receiver có nhận được spans không?
- Processor filter/drop, transform hoặc tail_sampling có loại trace/span không?
- Memory limiter, batch queue, retry queue hoặc exporter có báo lỗi/drop không?
- Có giới hạn payload, queue capacity, timeout hoặc backpressure không?
- Collector có restart/OOM hoặc mất dữ liệu trong lúc shutdown không?
- Các spans của cùng trace có được route nhất quán khi tail sampling phân tán không?

Dùng Collector internal telemetry/logs để theo dõi accepted/refused spans, exporter send failures, queue size/capacity, dropped items và processor-specific metrics theo phiên bản. Tên metric có thể khác theo Collector distribution/version; tra danh sách metrics đang được phát ra thay vì đoán tên.

### 6.3. Tại Tempo

Kiểm tra:

- Distributor/ingester có nhận trace payload không?
- Tenant ID hoặc authentication context có đúng không?
- Ingest limits, rate limits, request size, tenant limits và backpressure có gây reject không?
- Ingesters, distributors hoặc storage backend có lỗi/queue backlog không?
- Trace đã được flush/compact vào storage chưa?
- Retention hoặc block deletion có làm trace cũ không còn truy cập được không?

Một trace ID hợp lệ không bảo đảm trace còn trong retention hoặc thuộc đúng tenant đang được Grafana query. Với multi-tenant deployment, kiểm tra datasource/tenant header và quyền của user.

### 6.4. Tại Grafana và truy vấn

Một trace có thể đã được lưu nhưng không xuất hiện trong kết quả search vì:

- Time range không bao phủ start time của trace.
- Service/attribute selector sai tên hoặc sai kiểu.
- Query chỉ tìm trong một tenant/datasource khác.
- TraceQL filter loại span hoặc trace cần xem.
- Dữ liệu mới chưa flush/compact vào block, hoặc query path chỉ tìm trong một phần phạm vi theo cấu hình.
- Trace search có giới hạn kết quả; một trace không nằm trong trang kết quả đầu.
- Người dùng có quyền mở datasource nhưng không có quyền truy cập tenant/trace cần thiết.

Nếu biết trace ID, thử **lookup trực tiếp theo trace ID** trước. Nếu lookup trực tiếp cũng không ra, kiểm tra ingest, tenant, retention và ID; nếu lookup có nhưng search không ra, kiểm tra query/filter/time range và cơ chế search của phiên bản Tempo.

## 7. Cấu hình sampling và cách đọc policy

### 7.1. Head sampler trong SDK

SDK có thể cấu hình root sampler, ví dụ always-on, always-off, trace ID ratio-based hoặc parent-based. Cấu hình cụ thể phụ thuộc ngôn ngữ/SDK. Với hệ thống phân tán, parent-based sampler thường giúp downstream theo quyết định từ context cha thay vì tự chọn độc lập.

Cần ghi lại:

- Sampler type và sampling ratio.
- Service/entry point nào đưa ra quyết định root.
- Downstream có tuân theo parent sampled flag không.
- Có thêm sampler hoặc filter ở gateway/Collector không.
- Quy tắc thay đổi theo environment hay tenant không.

Nếu chỉ service A có 100% sampling nhưng service B có sampler độc lập 10%, trace có thể có A spans nhưng thiếu phần lớn B spans. Tỷ lệ sampling không đồng nhất cần được xem như một giới hạn của trace.

### 7.2. Tail sampling tại OpenTelemetry Collector

Tail sampling thường dùng khi muốn giữ trace theo trạng thái cuối hoặc latency. Ví dụ policy minh họa sau giữ trace có ERROR, trace lâu hơn ngưỡng hoặc một mẫu xác suất 5%:

~~~yaml
processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
~~~

Đây là **mảnh cấu hình minh họa**, chưa phải Collector config hoàn chỉnh: cần khai báo receiver, service pipeline, exporter, các thành phần cần thiết và xác minh schema theo phiên bản processor đang cài. Với các policy độc lập trong ví dụ, trace có thể được giữ nếu khớp một policy; hãy kiểm tra policy-combiner và semantics của bản Collector thực tế.

### 7.3. Những tham số tail sampling cần hiểu

- **decision_wait:** thời gian chờ để nhận thêm spans trước khi quyết định. Quá ngắn có thể bỏ lỡ spans đến muộn; quá dài làm tăng buffer/memory.
- **num_traces:** sức chứa trace đang chờ xử lý của processor. Khi quá tải, trace có thể bị loại hoặc processor báo lỗi theo behavior/version.
- **expected_new_traces_per_sec:** ước lượng tốc độ trace mới để processor sizing/operation.
- **Policies:** tiêu chí giữ trace theo status, latency, attributes, probabilistic hoặc điều kiện khác.
- **Trace-aware routing:** các spans cùng trace cần tới cùng decision point để policy có đủ dữ liệu; load balancing ngẫu nhiên từng span có thể chia trace qua nhiều Collector instances.
- **Late spans:** spans đến sau quyết định có thể không thay đổi kết quả sampling đã được gửi.

Không sao chép các con số 10s/50.000/1.000 vào production mà chưa sizing. Đánh giá throughput, số spans mỗi trace, memory, latency, collector replicas, overload và failover.

### 7.4. Sampling nhiều tầng

Ví dụ SDK giữ 50%, Collector tail sampler giữ một số traces trong tập nhận được, và backend có ingest limit. Tỷ lệ trace cuối cùng không đơn giản là một tỷ lệ duy nhất nếu các policy không độc lập hoặc ưu tiên theo attributes. Ghi nhận rõ từng tầng và dùng metrics về dropped spans/traces để giải thích coverage.

### 7.5. Không dùng sampled traces làm mẫu số request

Để tính tổng request, request rate, error rate hoặc SLO, ưu tiên metrics được instrument đúng và có semantics rõ. Trace sampling phục vụ điều tra chi tiết, không thay thế metric counters. Tail sampler ưu tiên ERROR làm tập trace lưu lại thiên lệch; tỷ lệ lỗi tính trên tập đó sẽ không đại diện traffic tự nhiên.

## 8. Tìm và kiểm tra trace trong Grafana Tempo

### 8.1. Bắt đầu từ Explore

Trong Grafana, mở **Explore**, chọn Tempo data source và dùng cách tìm phù hợp với bằng chứng đang có:

- **Trace ID lookup:** dùng khi log, exemplar hoặc client đã cung cấp trace ID cụ thể.
- **TraceQL search:** dùng khi muốn tìm traces/spans theo service, span attributes, status hoặc thời gian.
- **Search UI:** dùng khi phiên bản Tempo/Grafana cung cấp form chọn service, operation, duration và tags.
- **Service graph / metrics:** dùng để phát hiện quan hệ service và xu hướng tổng hợp; đây không phải danh sách đầy đủ mọi trace.

Tên tab và vị trí control có thể khác giữa Grafana/Tempo versions. Xác nhận Tempo data source UID, tenant, time range và quyền truy cập trước khi kết luận không có trace.

### 8.2. Tra cứu bằng trace ID trước khi tìm kiếm rộng

Khi đã có trace ID từ log hoặc exemplar:

1. Sao chép đúng trace ID, giữ nguyên độ dài và ký tự hex.
2. Chọn đúng Tempo datasource/tenant.
3. Mở trace trực tiếp bằng trace ID.
4. Kiểm tra trace có span nào, root span nào, start/end time và service names.
5. Nếu không tìm thấy, kiểm tra ID từ log có đúng trace context không, tenant, retention và ingest.
6. Nếu direct lookup thành công nhưng TraceQL search không thấy, kiểm tra time range, filter, attributes và giới hạn search.

Trace ID lookup và search là hai đường truy vấn khác nhau. Một trace có thể tra cứu được bằng ID nhưng không thỏa query selector; ngược lại, search có thể trả trace IDs nhưng một trace cụ thể đã hết retention khi người dùng mở.

### 8.3. TraceQL search

TraceQL cho phép lọc traces/spans theo resource và span attributes. Ví dụ selector minh họa tìm dữ liệu của service checkout:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Một selector có thể thêm điều kiện về attributes/status khi các field đó thực sự được ghi và được hỗ trợ trong phiên bản Tempo đang dùng. Ví dụ tên HTTP status attribute có thể khác do instrumentation/semantic convention/version; kiểm tra span details để biết key thực tế.

**Search chỉ tìm trong dữ liệu Tempo đang có và có thể truy vấn theo cấu hình backend.** Kết quả rỗng có thể do:
- Không có spans trong time range.
- Trace bị sampling hoặc bị drop trước khi ingest.
- Service name/attribute key/value không đúng.
- Attribute không được instrument hoặc bị Collector transform/remove.
- Tenant/datasource khác.
- Query syntax/field type không phù hợp.
- Search limits, retention hoặc backend chưa hoàn tất ingest.

Không dùng query rỗng làm bằng chứng hệ thống không phát sinh request.

### 8.4. Đọc waterfall và span details

Khi mở trace:

- Xác định **root span** và service đầu vào.
- Đọc cây parent-child và các span links nếu UI thể hiện.
- So sánh start time, end time và duration; kiểm tra span con có vượt ngoài khoảng cha hay không.
- Mở span details để xem service/resource attributes, status, events, links và IDs.
- Tìm exception event hoặc status ERROR, nhưng nhớ rằng lỗi có thể được biểu diễn qua status mà không có exception event.
- Kiểm tra span name và kind: CLIENT/SERVER pair có thể là hai spans riêng cho cùng một RPC.
- Nếu thiếu một service, so sánh client span ở caller với server span ở callee.
- Ghi lại trace ID, span ID và thời điểm quan sát để có thể tái hiện.

Một khoảng trống giữa hai spans không tự động là thời gian service idle. Có thể là queue wait, network delay, operation không được instrument, span bị sampling/drop hoặc child span chưa tới.

### 8.5. Dùng time range và filter có kiểm soát

Khi trace search rỗng, mở rộng time range một cách có chủ đích và bỏ từng filter để xác định điều kiện nào loại kết quả. Không thay đổi đồng thời service, environment, status và time range vì sẽ khó tìm nguyên nhân.

Nếu trace bắt đầu trước time range nhưng một child span nằm trong range, cách backend search trả kết quả phụ thuộc query/search semantics. Với trace ID đã biết, direct lookup thường là kiểm tra rõ hơn.

## 9. Xác định span thiếu bằng cách so sánh các bằng chứng

### 9.1. Caller có client span nhưng callee không có server span

Tình huống:

~~~text
checkout API SERVER
└── inventory POST /reserve CLIENT
    [không thấy inventory SERVER span]
~~~

Các khả năng:

- Request chưa đến inventory hoặc bị gateway/network chặn.
- Inventory nhận request nhưng server instrumentation chưa bật.
- Inventory tạo span nhưng context/trace ID không khớp.
- SDK sampler hoặc Collector policy loại span/trace.
- Exporter/Collector/Tempo ingest drop hoặc chưa flush.
- Trace search filter/time range/tenant không đúng.

**Cách kiểm tra:** đối chiếu inventory access logs, request ID, service metrics, gateway logs và server span của các request khác. Nếu access log xác nhận request đến nhưng server span không có, tập trung vào instrumentation/export pipeline ở inventory.

### 9.2. Có server span nhưng không có client span ở caller

Có thể downstream nhận request từ một thành phần khác, hoặc client instrumentation ở caller bị tắt. Cũng có thể caller span bị sampling/drop nhưng downstream span được giữ bởi sampler không nhất quán. Kiểm tra trace ID, parent span ID, propagation decision và client library instrumentation.

### 9.3. Có span nhưng thiếu root

Một trace có child span nhưng không có root trong dữ liệu trả về có thể do:

- Root span bị drop hoặc không export.
- Trace bắt đầu từ upstream service ngoài phạm vi instrumented.
- Sampling/propagation tạo trace fragment.
- Query filter chỉ trả một phần spans.
- Root span đã hết retention hoặc chưa ingest.

Không tự đặt span còn lại làm root nghiệp vụ. Kiểm tra parent span ID, trace ID, service entry point và nguồn upstream.

### 9.4. Span con bắt đầu trước parent hoặc kết thúc sau parent

Có thể do:

- Clock skew giữa hosts/containers.
- Timestamp được tạo sai hoặc unit sai.
- Parent span kết thúc quá sớm do code end span trước khi async work hoàn tất.
- Child span được tạo trong background task không còn nằm trong lifetime dự kiến của parent.
- Context propagation hoặc span lifetime bị quản lý sai.

Đối chiếu clock synchronization (NTP/chrony), timestamps ở từng host, instrumentation và lifecycle. Một số UI/backend có thể cảnh báo clock skew; cảnh báo này không tự giải thích mọi missing span.

### 9.5. Trace có status ERROR nhưng không thấy exception

OpenTelemetry status và exception event là hai tín hiệu khác nhau. Application có thể set span status ERROR mà không record exception event; Collector cũng có thể lọc attributes/events. Kiểm tra code instrumentation, event recording, processor config và log tương ứng. Không suy ra “không có exception” chỉ vì event list trống.

## 10. Phân biệt sampling với lỗi ingest bằng các chỉ số phụ trợ

### 10.1. Dấu hiệu sampling có chủ đích

- Sampling configuration có tỷ lệ hoặc parent-based policy được khai báo.
- Số spans được SDK/Collector gửi thấp hơn số operation theo metrics, theo tỷ lệ đã thiết kế.
- Một số traces được giữ đầy đủ trong khi requests khác không có trace.
- Tail sampler metrics/logs cho thấy policy decision và trace volume phù hợp.
- Các service tuân theo cùng sampled flag hoặc policy.

Sampling chỉ là giả thuyết cho đến khi xác nhận config/telemetry của sampler.

### 10.2. Dấu hiệu drop hoặc lỗi pipeline

- Exporter báo failed send, timeout, queue full hoặc retry exhausted.
- Collector ghi nhận refused/dropped spans hoặc processor errors.
- Tempo distributor/ingester báo rate limit, payload rejected, tenant limit hoặc backend/storage errors.
- Drop xảy ra đồng loạt theo thời điểm/tenant/collector node.
- Trace chỉ thiếu spans ở một service hoặc sau một processor cụ thể.

Tìm metrics/logs của từng tầng quanh cùng thời điểm. Tên internal metrics và log fields có thể đổi theo Collector distribution/Tempo version; tra metrics thực tế được expose và dashboards chính thức của phiên bản triển khai.

### 10.3. So sánh với metrics và logs

| Bằng chứng | Có thể xác nhận | Không thể tự xác nhận |
| --- | --- | --- |
| Prometheus request counter/rate | Có hoạt động request theo instrumentation và labels | Một request cụ thể có trace hay không |
| Loki access/application logs | Một log event đã được ghi và ingest | Toàn bộ spans của request đã được lưu |
| Tempo trace | Những spans còn lại của trace trong backend | Tất cả requests đều được sampled |
| Collector accepted/dropped telemetry | Pipeline có nhận/drop dữ liệu theo metrics | Operation nào bị mất nếu không có correlation ID |
| Gateway/service mesh metrics | Request/response/latency ở lớp proxy | Span nội bộ application có tồn tại |
| Deployment/restart events | Process lifecycle và thời điểm thay đổi | Missing span chắc chắn do restart |

**Dùng request ID/trace ID chung khi có thể.** Nếu không có khóa tương quan, hãy nói rõ bằng chứng chỉ cho thấy các sự kiện xảy ra gần cùng thời điểm, không khẳng định chúng thuộc cùng request.

## 11. Service graph, span metrics và exemplars cũng chịu ảnh hưởng của sampling

Tempo có thể tạo service graph metrics và span metrics thông qua **metrics-generator** khi được cấu hình. Những metrics này được suy ra từ spans đã đến pipeline metrics-generator. Nếu spans bị sampling/drop trước đó, edge counts, request rates, error rates hoặc latency distributions được tạo từ traces có thể không đại diện toàn bộ traffic.

Exemplars liên kết một metric sample với trace ID giúp chuyển từ metric bất thường sang trace cụ thể. Nhưng exemplar chỉ tồn tại khi instrumentation/backend tạo và lưu exemplar, trace tương ứng được giữ và người dùng có quyền truy cập. Không phải mọi metric point đều có exemplar.

Khi dùng service graph:

- Kiểm tra metrics-generator đang nhận traces từ đúng tenant và pipeline.
- Xem sampling policy có áp dụng trước metrics-generator không.
- So sánh service graph request counts với Prometheus application counters.
- Xác nhận edge/peer attributes và service names được instrument đầy đủ.
- Không dùng service graph derived from sampled traces làm số liệu kiểm toán request chính xác nếu không có hiệu chỉnh/coverage được chứng minh.

## 12. Clock skew, late spans và trace lifecycle

### 12.1. Clock skew

Distributed tracing so sánh timestamps của spans trên nhiều hosts. Nếu clock giữa các nodes lệch, waterfall có thể hiển thị span con bắt đầu trước parent hoặc duration/overlap khó hiểu. Đồng bộ clock giúp timeline đáng tin hơn, nhưng parent-child relationship vẫn được xác định bằng context IDs, không phải chỉ bằng thứ tự timestamp.

### 12.2. Late spans và flush

Span thường được export khi kết thúc hoặc khi batch processor flush. Nếu request còn chạy, exporter chưa flush hoặc queue đang retry, trace backend có thể chưa có đủ spans khi query. Tail sampler còn chờ decision window; spans đến sau thời điểm quyết định có thể bị xử lý khác.

Khi điều tra trace mới:

1. Ghi thời điểm request hoàn tất.
2. Chờ khoảng flush/ingest phù hợp với pipeline.
3. Tra cứu lại cùng trace ID.
4. So số spans và end time giữa các lần query.
5. Nếu trace vẫn thiếu, kiểm tra exporter/collector/ingester và retention.

Không đặt một khoảng chờ cố định cho mọi hệ thống; dựa vào batch timeout, collector queue, tail-sampling decision wait và ingest latency thực tế.

### 12.3. Retention và trace cũ

Tempo lưu traces theo retention/storage policy. Trace ID có thể đã từng tồn tại nhưng không còn tra cứu được khi dữ liệu hết retention hoặc block bị xóa. Search index/metadata và trace block có thể có vòng đời khác nhau theo kiến trúc/version. Ghi lại thời điểm request, retention và tenant khi điều tra trace cũ.

## 13. Quy trình điều tra trace không đầy đủ

~~~mermaid
flowchart TD
  A[Trace thiếu span hoặc không tìm thấy] --> B{Có trace ID chính xác?}
  B -- Có --> C[Lookup trực tiếp theo ID trong đúng Tempo tenant]
  B -- Không --> D[Search theo service, attributes và time range]
  C --> E{Có ít nhất một span?}
  D --> E
  E -- Không --> F[Kiểm tra sampling, ingest, retention, tenant và ID]
  E -- Có --> G[Đọc root, parent-child, links và timestamps]
  G --> H{Caller client span có nhưng callee server span thiếu?}
  H -- Có --> I[Kiểm tra propagation, callee instrumentation và export]
  H -- Không --> J[Kiểm tra SDK, processor, Collector và Tempo pipeline]
  I --> K[Đối chiếu logs, metrics, gateway và request ID]
  J --> K
  K --> L[Chờ flush/ingest và query lại cùng trace ID]
  L --> M[Ghi rõ phần đã xác minh và phần chưa biết]
~~~

### 13.1. Bằng chứng tối thiểu cần thu thập

- Trace ID, span IDs, tenant và Tempo datasource UID.
- Thời gian request theo UTC, time range và thời điểm query.
- Danh sách spans hiện có: service, name, kind, parent ID, start/end, status.
- Caller client span và downstream server span nếu có.
- Sampling policy ở SDK/Collector và quyết định sample nếu có telemetry.
- Exporter/Collector accepted, dropped, retry, queue và error metrics.
- Tempo ingest/limit/tenant/retention status.
- Request ID/access logs, Prometheus counters và gateway/service mesh metrics.
- Grafana version, Tempo version, Collector distribution/version và query/filter đã dùng.

Không đưa headers bí mật, tokens, baggage nhạy cảm, customer payload hoặc PII vào báo cáo chia sẻ.

## 14. Bài thực hành A — phân biệt sampling với propagation bị đứt

### 14.1. Trace giả định

Một request checkout có log request ID đã biết và các spans:

~~~text
Trace T1:
checkout SERVER
└── inventory CLIENT
    [không thấy inventory SERVER]

Trace T2:
inventory SERVER
~~~

Giả sử access log inventory có cùng request ID nhưng trace ID của server span là T2, khác T1.

### 14.2. Nhiệm vụ

1. Nêu ít nhất ba giả thuyết có thể tạo ra hai trace IDs.
2. Kiểm tra traceparent ở outgoing request và incoming request.
3. Kiểm tra inventory middleware có extract context không.
4. Kiểm tra SDK sampler của checkout và inventory có parent-based decision không.
5. Kiểm tra Collector có filter/tail sampling hoặc route trace qua nhiều instances không.
6. Đối chiếu access logs, request ID, trace IDs và thời gian.
7. Viết kết luận tách rõ bằng chứng và giả thuyết.

### 14.3. Đáp án gợi ý

Các giả thuyết gồm propagation không được inject/extract, inventory tạo root span mới, context bị proxy/queue loại, SDK samplers độc lập, hoặc spans bị drop ở một tầng pipeline. Chỉ nhìn hai trace IDs không đủ chọn một nguyên nhân. Nếu incoming traceparent không còn T1, điều tra trước ranh giới nhận request; nếu context đúng nhưng span T1 không có trong Tempo, điều tra SDK/exporter/Collector/ingest.

**Tiêu chí đạt:** người học không nhầm client span và server span là một span; có thể chỉ ra chính xác điểm context bị đứt hoặc ghi nhận chưa đủ bằng chứng.

## 15. Bài thực hành B — đánh giá tác động của head/tail sampling

### 15.1. Chính sách giả định

- SDK head sampler giữ 20% root traces.
- Collector tail sampler giữ tất cả trace có status ERROR trong tập đã nhận.
- Collector tail sampler giữ thêm 5% trace còn lại theo probabilistic policy.
- Tempo chỉ nhận những traces Collector export.

### 15.2. Nhiệm vụ

1. Vẽ luồng quyết định sampling từ SDK tới Collector.
2. Giải thích tại sao tail sampler không thể giữ một ERROR trace mà SDK đã drop hoàn toàn.
3. Nêu yêu cầu routing để spans của cùng trace tới đúng tail-sampling instance.
4. Nêu ảnh hưởng của decision_wait quá ngắn với child span đến muộn.
5. Giải thích vì sao số trace được giữ không phải tổng requests hoặc error rate.
6. Đề xuất metrics/logs để giám sát dropped spans, exporter queue và tail sampler capacity.
7. Viết chú thích dashboard mô tả sampling policy và giới hạn dữ liệu.

### 15.3. Đáp án gợi ý

Tail sampler chỉ có thể quyết định trên spans mà Collector nhận được. Nếu head sampler đã loại trace ở SDK, Collector không có dữ liệu để giữ lại. Với cấu hình giả định, ERROR traces trong 20% được SDK gửi có thể được giữ; 5% baseline chỉ áp dụng cho tập trace còn lại đã tới Collector theo policy cụ thể. Tỷ lệ thực tế phụ thuộc policy composition, routing, late spans và overload; không thể nhân tỷ lệ một cách máy móc nếu các lớp sampling phụ thuộc nhau.

**Tiêu chí đạt:** mô tả đúng điểm ra quyết định, không tuyên bố tail sampling phục hồi telemetry đã bị drop trước đó và biết cách ghi chú coverage trên dashboard.

## 16. Checklist trước khi kết luận một trace bị thiếu

- [ ] Có trace ID chính xác, tenant và Tempo datasource UID?
- [ ] Đã thử direct trace ID lookup trước khi kết luận search không có kết quả?
- [ ] Time range có bao phủ thời điểm request/span không?
- [ ] Trace có thể đang ingest/flush hoặc tail-sampling decision chưa hoàn tất?
- [ ] Root span, child spans, parent IDs, span links và span kinds đã được phân biệt?
- [ ] Đã kiểm tra traceparent/tracestate qua HTTP/gRPC/message boundaries?
- [ ] Các service dùng propagator và parent-based sampling nhất quán?
- [ ] Đã xác minh head/tail sampling và từng lớp filter/drop?
- [ ] Collector có exporter errors, queue saturation, refused/dropped spans hoặc restart?
- [ ] Tempo có ingest limits, tenant mismatch, retention hoặc storage issues?
- [ ] Query TraceQL dùng đúng resource/span attribute names và field types?
- [ ] Search limits, time range, filters và quyền datasource đã được xem xét?
- [ ] Clock skew/timestamps và span lifecycle có thể giải thích waterfall bất thường?
- [ ] Logs/metrics/gateway có request ID hoặc bằng chứng tương quan độc lập?
- [ ] Service graph/span metrics/exemplars có bị ảnh hưởng bởi sampling không?
- [ ] Kết luận phân biệt điều đã xác minh với giả thuyết/chưa đủ dữ liệu?
- [ ] Dashboard có ghi rõ sampling policy và không dùng sampled traces làm request denominator?

**Kết luận:** Một trace chỉ là tập spans được instrument, chọn qua sampling, export, ingest và truy vấn thành công. Thiếu span có thể do context propagation, instrumentation, sampling, Collector, Tempo hoặc cách tìm kiếm; trace chưa đầy đủ tại một thời điểm cũng có thể chỉ là late arrival. Hãy **tra cứu theo trace ID, kiểm tra parent-child và context, theo dấu pipeline từng tầng, đối chiếu metrics/logs và ghi rõ sampling coverage** trước khi kết luận về hành vi của hệ thống.

## 17. Tài liệu tham khảo chính thức

- OpenTelemetry — Traces: https://opentelemetry.io/docs/concepts/signals/traces/
- OpenTelemetry — Context propagation: https://opentelemetry.io/docs/concepts/context-propagation/
- OpenTelemetry — Sampling: https://opentelemetry.io/docs/concepts/sampling/
- OpenTelemetry — Collector tail sampling processor: https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor
- OpenTelemetry — Collector troubleshooting: https://opentelemetry.io/docs/collector/troubleshooting/
- W3C — Trace Context: https://www.w3.org/TR/trace-context/
- Grafana — Tempo: https://grafana.com/docs/tempo/latest/
- Grafana — TraceQL: https://grafana.com/docs/tempo/latest/traceql/
- Grafana — Trace discovery and search: https://grafana.com/docs/tempo/latest/traceql/trace-search/
- Grafana — Configure Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — Explore traces: https://grafana.com/docs/grafana/latest/explore/trace-integration/
- Grafana — Tempo metrics-generator: https://grafana.com/docs/tempo/latest/metrics-generator/
- Grafana — Tempo service graphs: https://grafana.com/docs/tempo/latest/metrics-generator/service_graphs/
- Grafana — Exemplars: https://grafana.com/docs/grafana/latest/fundamentals/exemplars/

Tên UI, TraceQL fields, collector processor schema, internal metrics và các tùy chọn sampling phụ thuộc Grafana, Tempo, OpenTelemetry SDK/Collector versions. Khi làm trên môi trường thật, đối chiếu tài liệu đúng phiên bản, đọc config đang chạy và dùng trace IDs/logs/metrics đã được phép truy cập. Không tuyên bố một trace đầy đủ hoặc pipeline đã hoạt động chỉ từ một screenshot waterfall.
