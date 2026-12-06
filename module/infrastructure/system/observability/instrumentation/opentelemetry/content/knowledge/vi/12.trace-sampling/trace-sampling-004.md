# ParentBased và tính nhất quán theo ngữ cảnh cha

Trong hệ thống Java/Spring Boot có nhiều dịch vụ, một request có thể đi qua gateway, order-service, inventory-service và payment-service. Mỗi dịch vụ tạo các span riêng, nhưng các span cần giữ cùng Trace ID và cùng một quyết định lấy mẫu để backend có thể hiển thị một trace xuyên suốt. Nếu mỗi dịch vụ tự quyết định lấy mẫu độc lập, một trace có thể chỉ còn vài đoạn rời rạc: dịch vụ đầu tiên được giữ lại nhưng các dịch vụ phía sau bị bỏ, hoặc một dịch vụ con được xuất mà không có span cha.

OpenTelemetry cung cấp **ParentBased sampler** để giải quyết vấn đề này. Sampler xem xét Context cha của span mới. Nếu có parent hợp lệ, quyết định sampled của span cha thường được kế thừa; nếu không có parent, sampler gốc (root sampler) quyết định có lấy mẫu trace mới hay không. Cách làm này giúp toàn bộ dịch vụ tôn trọng quyết định được đưa ra tại điểm bắt đầu trace.

ParentBased không phải một thuật toán chọn tỷ lệ riêng cho từng span con. Nó là cơ chế điều phối giữa quyết định của parent và chính sách lấy mẫu cho root span. Hiểu rõ các nhánh parent local/remote, sampled/unsampled và cách truyền sampled flag qua mạng là điều kiện để cấu hình sampling nhất quán.

## Sampling quyết định điều gì?

Khi một span bắt đầu, sampler nhận thông tin về span mới, parent context và các thuộc tính ban đầu để đưa ra quyết định. Trong OpenTelemetry SDK, quyết định thường thuộc một trong ba loại:

| Quyết định | Span có ghi nhận dữ liệu trong tiến trình? | Được đánh dấu sampled và xuất theo pipeline thông thường? |
|---|---|---|
| DROP | Không ghi nhận span | Không |
| RECORD_ONLY | Có ghi nhận trong tiến trình | Không được đánh dấu sampled; thông thường không được xuất như span sampled |
| RECORD_AND_SAMPLE | Có ghi nhận span | Có, span được đánh dấu sampled và đủ điều kiện được SpanProcessor/exporter xử lý |

Sampling thường diễn ra ở thời điểm tạo span. Với head sampling trong SDK, nếu sampler trả về DROP, các span con kế thừa quyết định không sampled có thể không được ghi nhận để xuất. Vì vậy, giảm dữ liệu ngay tại SDK tiết kiệm tài nguyên ứng dụng và mạng, nhưng cũng đồng nghĩa backend không thể phân tích các span đã bị loại bỏ.

Một trace gồm nhiều span nên được xem là một đơn vị quan sát. Nếu các dịch vụ tự sampling độc lập, dữ liệu có thể thiếu parent, thiếu các bước trung gian hoặc chỉ còn một phần của request. ParentBased giúp truyền quyết định từ root đến các span tiếp theo.

## ParentBased hoạt động theo ngữ cảnh cha

ParentBased phân loại parent thành năm trường hợp:

1. Không có parent hợp lệ: dùng root sampler.
2. Parent remote và sampled: dùng nhánh remote-parent-sampled.
3. Parent remote và không sampled: dùng nhánh remote-parent-not-sampled.
4. Parent local và sampled: dùng nhánh local-parent-sampled.
5. Parent local và không sampled: dùng nhánh local-parent-not-sampled.

**Remote parent** là SpanContext được trích xuất từ carrier bên ngoài tiến trình, chẳng hạn HTTP header hoặc message metadata. **Local parent** là span đã tồn tại trong tiến trình hiện tại và được mang trong Context. Sự phân biệt này cho phép chính sách xử lý parent đến từ bên ngoài khác với parent do chính ứng dụng tạo ra.

Với cấu hình mặc định, bốn nhánh có parent thường dùng:

| Trường hợp | Sampler nhánh mặc định | Kết quả |
|---|---|---|
| Không có parent | Root sampler được cấu hình | Root sampler quyết định |
| Remote parent sampled | AlwaysOn | Giữ span con |
| Remote parent not sampled | AlwaysOff | Bỏ span con |
| Local parent sampled | AlwaysOn | Giữ span con |
| Local parent not sampled | AlwaysOff | Bỏ span con |

Như vậy, nếu parent đã sampled, span con tiếp tục sampled. Nếu parent không sampled, span con mặc định cũng không sampled. Root sampler chỉ được gọi khi span mới không có parent hợp lệ.

~~~mermaid
flowchart TD
    A["Bắt đầu tạo span"] --> B{"Có parent hợp lệ?"}
    B -->|"Không"| R["Root sampler"]
    B -->|"Có"| C{"Parent remote?"}
    C -->|"Có"| D{"Parent sampled?"}
    C -->|"Không, local"| E{"Parent sampled?"}
    D -->|"Có"| F["Remote parent sampled"]
    D -->|"Không"| G["Remote parent not sampled"]
    E -->|"Có"| H["Local parent sampled"]
    E -->|"Không"| I["Local parent not sampled"]
    F --> J["Quyết định cho span con"]
    G --> J
    H --> J
    I --> J
    R --> J
~~~

Các nhánh mặc định này giúp giữ một quyết định nhất quán trong toàn trace. Nếu muốn thay đổi hành vi ở một nhánh, cần có lý do vận hành rõ ràng và hiểu rằng nhánh đó có thể tạo trace không đầy đủ.

## Root sampler và tỷ lệ lấy mẫu

Root sampler là chính sách áp dụng khi span mới không có parent hợp lệ. Với ParentBased, có thể chọn root sampler luôn lấy mẫu, không lấy mẫu hoặc lấy mẫu theo tỷ lệ Trace ID.

Ví dụ dùng tỷ lệ 10% cho các trace mới:

~~~java
Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.10)
);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(sampler)
    .build();
~~~

Trong ví dụ:

- Root span của trace mới được đánh giá bởi TraceIdRatioBased với tỷ lệ mục tiêu 0.10.
- Nếu root được sampled, các span con mặc định kế thừa sampled decision.
- Nếu root không sampled, các span con mặc định cũng không sampled.
- Span con không tự chạy lại tỷ lệ 10% để quyết định độc lập.

TraceIdRatioBased sử dụng Trace ID để đưa ra quyết định có tính xác định cho cùng một ID. Tỷ lệ 0.10 là tỷ lệ mục tiêu trên tập trace, không phải cam kết chính xác cứ mười request thì có một request được giữ. Lưu lượng thực tế, cách tạo Trace ID và phân bố ID có thể khiến tỷ lệ quan sát trong một cửa sổ ngắn khác 10%.

Không nên cấu hình TraceIdRatioBased độc lập trên từng service nếu mục tiêu là giữ nguyên vẹn trace. Ví dụ, order-service có thể chọn một trace, còn inventory-service lại bỏ span tương ứng do một quyết định độc lập. ParentBased giải quyết điều đó bằng cách chỉ áp dụng root sampler tại nơi bắt đầu trace và kế thừa quyết định ở các tầng sau.

## Ví dụ trace đi qua nhiều dịch vụ

Giả sử request bắt đầu ở order-service rồi gọi inventory-service và payment-service:

~~~mermaid
flowchart LR
    A["order-service<br/>root span"] --> B["inventory-service<br/>child span"]
    B --> C["payment-service<br/>child span"]
~~~

Nếu root sampler chọn sampled:

- order-service tạo root span với sampled flag.
- Khi gọi inventory-service, propagator gửi Trace ID và sampled flag trong trace context.
- inventory-service extract remote parent và ParentBased chọn nhánh remote-parent-sampled.
- Khi inventory-service gọi payment-service, quyết định sampled tiếp tục được truyền.
- Backend nhận được các span sampled trong cùng trace.

Nếu root sampler chọn không sampled:

- order-service không xuất trace theo quyết định head sampling.
- Các service sau extract parent có sampled flag tắt.
- ParentBased mặc định chọn nhánh remote-parent-not-sampled và bỏ các span con.
- Các service không tự lấy mẫu lại để tạo những đoạn trace rời rạc.

Đây là hành vi mong muốn trong phần lớn hệ thống phân tán: một trace được giữ hoặc bỏ theo quyết định thống nhất, thay vì mỗi service tạo ra một phần ngẫu nhiên.

## Sampled flag được truyền qua W3C Trace Context

Khi dùng W3C Trace Context, header traceparent mang Trace ID, Parent Span ID và cờ trace flags. Bit sampled trong flags cho biết trace context có được đánh dấu sampled hay không. Ví dụ dạng header:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Trong ví dụ, flags 01 biểu thị sampled bit được bật. Nếu flags là 00, sampled bit không được bật. Đây là metadata được truyền giữa các dịch vụ để ParentBased có thể phân biệt remote parent sampled và remote parent not sampled.

Ở phía gửi, propagator inject trace context vào HTTP headers hoặc carrier tương ứng. Ở phía nhận, propagator extract context trước khi tạo server span. Nếu không extract đúng, span mới có thể không thấy remote parent và bị coi như root; khi đó root sampler được áp dụng lần nữa và trace có thể bị tách.

tracestate có thể mang thông tin vendor-specific bổ sung, nhưng không nên giả định mọi backend hoặc mọi SDK đều diễn giải giống nhau các trường tùy chỉnh. Với W3C Trace Context, sampled flag trong traceparent là tín hiệu phổ biến để truyền quyết định sampled giữa các dịch vụ.

## Cấu hình ParentBased trong Java/Spring Boot

### Dùng Java SDK

Ứng dụng tự cấu hình SDK có thể đặt ParentBased sampler trên SdkTracerProvider:

~~~java
Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.10)
);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(sampler)
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();
~~~

Đoạn mã chỉ minh họa sampler và tracer provider. Trong ứng dụng thực tế, cần gắn SpanProcessor và exporter theo kiến trúc telemetry của service, đồng thời quản lý shutdown của SDK khi ứng dụng dừng. Nếu Java Agent hoặc Spring Boot starter đã sở hữu SDK, không tạo thêm một provider thứ hai chỉ để đặt sampler mà chưa xác định instrumentation nào đang dùng provider đó.

### Dùng Java Agent hoặc cơ chế autoconfigure

Với Java Agent hoặc OpenTelemetry Java autoconfigure hỗ trợ các biến cấu hình chuẩn, có thể cấu hình:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Tên sampler parentbased_traceidratio biểu thị ParentBased với TraceIdRatioBased làm root sampler. Tham số 0.10 áp dụng cho trace mới không có parent hợp lệ. Các span con tiếp tục quyết định của parent theo các nhánh mặc định.

System properties tương ứng có thể được dùng nếu cơ chế khởi tạo hỗ trợ:

~~~bash
-Dotel.traces.sampler=parentbased_traceidratio
-Dotel.traces.sampler.arg=0.10
~~~

Thứ tự ưu tiên giữa system properties và environment variables tuân theo cơ chế autoconfigure của phiên bản đang dùng. Nếu ứng dụng dùng starter có property binding riêng, hãy xác minh tên cấu hình và cách starter khởi tạo SDK. Không mặc định rằng application.yml, Java Agent và SDK builder thủ công dùng chung một hệ thống property.

## Tùy chỉnh bốn nhánh parent

ParentBased cho phép cấu hình riêng hành vi với local/remote parent sampled/unsampled. Trong Java SDK, có thể dùng builder để thay đổi các nhánh:

~~~java
Sampler sampler = Sampler.parentBasedBuilder(
        Sampler.traceIdRatioBased(0.10))
    .setRemoteParentSampled(Sampler.alwaysOn())
    .setRemoteParentNotSampled(Sampler.alwaysOff())
    .setLocalParentSampled(Sampler.alwaysOn())
    .setLocalParentNotSampled(Sampler.alwaysOff())
    .build();
~~~

Đây là cách khai báo rõ các giá trị mặc định để dễ đọc chính sách. Trong nhiều ứng dụng, chỉ cần Sampler.parentBased(rootSampler) là đủ. Chỉ thay nhánh riêng khi có yêu cầu cụ thể, chẳng hạn một trust boundary hoặc một quy tắc chuyển tiếp đã được thống nhất giữa các nhóm.

Ví dụ, cấu hình remote-parent-not-sampled thành AlwaysOn sẽ khiến service hiện tại ghi span dù upstream đã đánh dấu trace không sampled. Điều này có thể hữu ích trong một số chính sách chuyển tiếp có chủ đích, nhưng sẽ tạo ra trace một phần: backend có thể thấy span ở service sau mà không thấy root hoặc các span trước đó. Tương tự, đặt local-parent-sampled thành AlwaysOff sẽ cắt bỏ một phần trace trong cùng tiến trình.

Không thay các nhánh mặc định chỉ để “cứ có request là service nào cũng có span”. Nếu cần quan sát một thao tác độc lập, hãy tạo trace mới với ranh giới nghiệp vụ rõ ràng; nếu cần giữ nguyên trace xuyên dịch vụ, hãy kế thừa parent decision.

## Local parent và remote parent khác nhau ở đâu?

Sự khác biệt local/remote không nói rằng parent remote quan trọng hơn parent local. Nó mô tả nơi SpanContext được tạo:

- **Local parent:** span cha được tạo trong cùng tiến trình và đang có trong Context. Ví dụ một controller span gọi service span rồi database span.
- **Remote parent:** SpanContext đến từ một tiến trình khác thông qua propagation. Ví dụ server span của inventory-service nhận context từ client span của order-service.

Nếu propagation bị thiếu, parent remote có thể không được nhận diện. Server span khi đó trở thành root theo góc nhìn SDK và dùng root sampler. Kết quả là inventory-service có thể tự chọn sampled khác với order-service. Vì vậy, tính nhất quán của ParentBased phụ thuộc vào cả sampler lẫn việc inject/extract context chính xác.

Khi dùng Java Agent hoặc Spring Boot instrumentation, HTTP server/client thường được instrument tự động. Nếu tự tạo instrumentation, phải bảo đảm extract context trước khi tạo server span và inject context khi gửi request đi. Không tạo thêm server span thủ công nếu Agent đã tạo span biên cho cùng request.

## ParentBased và head sampling

ParentBased thường được dùng như một head sampler ở SDK. Quyết định được đưa ra khi span bắt đầu, trước khi biết toàn bộ kết quả của trace. Ưu điểm là giảm dữ liệu sớm và giữ quyết định thống nhất qua parent context. Nhược điểm là root sampler không biết request cuối cùng có lỗi hay chậm hay không nếu các thuộc tính đó chỉ xuất hiện sau khi thao tác kết thúc.

Ví dụ, TraceIdRatioBased 10% không đảm bảo mọi trace có lỗi đều được giữ. Một request lỗi có thể nằm trong 90% trace bị bỏ nếu root đã quyết định không sampled trước khi lỗi xảy ra.

Nếu cần giữ trace dựa trên kết quả cuối cùng như lỗi, latency cao hoặc thuộc tính xuất hiện ở span sau, có thể cân nhắc tail sampling ở Collector. Tuy nhiên, Collector chỉ có thể quyết định trên những span mà nó nhận được. Nếu SDK ParentBased đã DROP trace và không gửi các span đó, Collector không có dữ liệu để chọn lại.

Một kiến trúc tail sampling thường cấu hình SDK gửi đủ các span cần thiết đến Collector, sau đó Collector gom span theo Trace ID trong một khoảng chờ và quyết định giữ hoặc bỏ toàn trace. Điều này tăng lưu lượng mạng, bộ nhớ, yêu cầu định tuyến và độ phức tạp vận hành. Khi dùng tail sampling, cần bảo đảm các span cùng Trace ID đến cùng một nhóm xử lý tail sampler và thiết kế queue/buffer theo tải.

## ParentBased trong hệ thống có nhiều điểm vào

Một trace có thể bắt đầu từ nhiều nguồn:

- HTTP request đi vào gateway.
- Message consumer nhận message từ broker.
- Scheduled job tự khởi chạy.
- Batch job hoặc tác vụ nền được tạo độc lập.

Với HTTP hoặc message có remote parent hợp lệ, ParentBased kế thừa sampled decision từ upstream. Với scheduled job hoặc batch job không có parent, root sampler áp dụng chính sách cho trace mới. Nếu tác vụ nền được submit từ một request và cần tiếp tục trace đó, phải capture và truyền Context trong tiến trình hoặc propagation metadata phù hợp; nếu không, nó có thể trở thành root và dùng root sampler độc lập.

Không nên dùng một root sampler riêng cho từng service để mô phỏng các nguồn vào. Hãy xác định ranh giới nào thực sự tạo trace mới, ranh giới nào tiếp tục trace cũ và bảo đảm Context được truyền qua cả bất đồng bộ lẫn giao thức mạng.

## Kiểm thử tính nhất quán theo parent

Kiểm thử ParentBased cần bao phủ root và bốn nhánh parent:

| Trường hợp | Context đầu vào | Kỳ vọng với cấu hình mặc định |
|---|---|---|
| Root | Không có parent hợp lệ | Theo root sampler |
| Remote sampled | Remote SpanContext có sampled flag | Span mới sampled |
| Remote not sampled | Remote SpanContext không có sampled flag | Span mới không sampled |
| Local sampled | Span cha trong tiến trình được sampled | Span mới sampled |
| Local not sampled | Span cha trong tiến trình không sampled | Span mới không sampled |

Ngoài việc kiểm tra sampler unit test, cần có integration test qua hai dịch vụ hoặc một test harness mô phỏng inject/extract:

1. Tạo root span ở service A với root sampler có quyết định xác định.
2. Inject Context vào carrier bằng propagator.
3. Extract carrier ở phía service B.
4. Tạo span mới dưới Context đã extract.
5. Kiểm tra Trace ID, parent span ID và sampled flag của span con.
6. Lặp lại với root sampled và root not sampled.

Với kiểm thử tỷ lệ, dùng sampler hoặc Trace ID được chọn để tạo cả trường hợp sampled và not sampled. Không chỉ gửi một số ít request rồi kết luận tỷ lệ 10% sai; tỷ lệ là mục tiêu thống kê, không phải lịch phân bổ đều từng request.

## Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Service đầu có trace nhưng service sau không có span | Parent sampled flag bị tắt, exporter không gửi hoặc server không extract đúng context | Kiểm tra traceparent, propagator và ParentBased branch |
| Service sau có span nhưng thiếu root span | Service sau không nhận được parent hoặc nhánh remote-parent-not-sampled bị override | Kiểm tra inject/extract và cấu hình các nhánh |
| Mỗi service giữ một tỷ lệ trace khác nhau | Các service dùng root sampler độc lập hoặc propagation bị đứt | Dùng ParentBased và xác minh Context qua từng hop |
| Trace lỗi không xuất hiện | Head sampler đã DROP trước khi biết request lỗi | Cân nhắc tail sampling và gửi đủ dữ liệu cần thiết đến Collector |
| Tác vụ nền thành trace mới ngoài dự kiến | Context không được truyền qua executor hoặc message metadata | Capture Context hoặc propagate trace context theo ranh giới tác vụ |
| Tăng tỷ lệ root nhưng không thay đổi tỷ lệ span con theo cách mong đợi | ParentBased chỉ dùng root sampler khi không có parent | Đánh giá root span và sampled flag, không tính lại tỷ lệ cho mỗi child |

## Checklist cấu hình ParentBased trong production

- Xác định rõ nơi bắt đầu trace và nơi chỉ tiếp tục trace đã có.
- Chọn root sampler phù hợp với mục tiêu lưu lượng, chi phí và khả năng điều tra.
- Dùng ParentBased để span con kế thừa quyết định của parent.
- Hiểu và ghi nhận chính sách cho local-parent-sampled, local-parent-not-sampled, remote-parent-sampled và remote-parent-not-sampled.
- Không override nhánh parent chỉ để tạo các đoạn trace độc lập ngoài chủ đích.
- Bảo đảm propagator inject/extract W3C Trace Context hoặc định dạng đã thống nhất.
- Kiểm tra sampled flag qua gateway, service mesh, HTTP client/server và message broker.
- Xác minh Java Agent, Spring Boot starter hoặc SDK builder thực sự sở hữu sampler đang chạy.
- Phân biệt head sampling ở SDK với tail sampling ở Collector.
- Nếu dùng tail sampling, bảo đảm Collector nhận được các span cần thiết và cùng trace được định tuyến nhất quán.
- Kiểm thử root sampled/not sampled và cả local/remote parent branches.
- Theo dõi tỷ lệ sampled, số span bị drop, lưu lượng OTLP và trace bị thiếu đoạn.

ParentBased giúp các service Java/Spring Boot tôn trọng quyết định lấy mẫu đã được đưa ra ở parent. Root sampler quyết định trace mới; các span có parent hợp lệ đi theo nhánh local hoặc remote tương ứng và mặc định kế thừa sampled flag. Nhờ đó, hệ thống giảm nguy cơ mỗi dịch vụ chỉ xuất một phần trace. Tính nhất quán này chỉ hoạt động khi Context được truyền đúng qua executor và qua mạng, vì vậy sampler, propagator và instrumentation cần được kiểm tra như một chuỗi thống nhất.
