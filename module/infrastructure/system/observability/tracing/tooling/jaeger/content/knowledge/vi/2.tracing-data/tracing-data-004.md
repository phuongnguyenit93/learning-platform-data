# Span kind và phân biệt phía gửi, nhận, xử lý nội bộ

Trong một trace phân tán, nhiều span có thể cùng mô tả một yêu cầu nghiệp vụ nhưng được tạo ở những dịch vụ và thành phần khác nhau. Một span ghi nhận thao tác gọi dịch vụ từ phía ứng dụng gửi; span khác ghi nhận thao tác tiếp nhận ở dịch vụ đích; các span còn lại mô tả xử lý bên trong từng dịch vụ. Nếu chỉ nhìn tên span hoặc thời lượng, rất dễ nhầm vai trò của chúng và đọc sai quan hệ giữa các thành phần.

OpenTelemetry định nghĩa **span kind** để biểu thị vai trò của thao tác được ghi nhận. Jaeger v2 tiếp nhận dữ liệu trace qua OTLP và giữ thông tin này trong dữ liệu span để người vận hành phân tích luồng gọi, hoạt động nhắn tin và xử lý nội bộ. Hiểu đúng span kind giúp xác định phía gửi, phía nhận, phân biệt giao tiếp đồng bộ với bất đồng bộ, và tìm nguyên nhân khi trace bị đứt đoạn.

## 1. Span kind mô tả điều gì?

Một span biểu diễn một thao tác có thời điểm bắt đầu, thời điểm kết thúc và ngữ cảnh trong trace. Ngoài tên, span còn có trace ID, span ID, quan hệ cha-con hoặc liên kết, thuộc tính, sự kiện và trạng thái. **Span kind** bổ sung câu trả lời cho câu hỏi: thành phần tạo span đang đóng vai trò gì trong thao tác này?

OpenTelemetry định nghĩa năm loại chính:

| Span kind | Vai trò | Ví dụ thường gặp |
|---|---|---|
| **INTERNAL** | Xử lý bên trong một thành phần, không biểu diễn ranh giới gọi từ xa | Kiểm tra quyền, tính giá, áp dụng quy tắc nghiệp vụ, xử lý dữ liệu trong bộ nhớ |
| **SERVER** | Tiếp nhận và xử lý một yêu cầu từ thành phần khác | HTTP handler, RPC server, endpoint nhận request |
| **CLIENT** | Gửi yêu cầu tới một thành phần từ xa và chờ kết quả | Gọi HTTP/RPC, truy vấn cơ sở dữ liệu, gọi một dịch vụ bên ngoài |
| **PRODUCER** | Tạo hoặc gửi thông điệp tới hệ thống truyền tin | Publish sự kiện vào Kafka, gửi message vào queue |
| **CONSUMER** | Nhận hoặc xử lý thông điệp từ hệ thống truyền tin | Consume message, xử lý sự kiện từ topic hoặc queue |

Có thể nhóm chúng theo vai trò tổng quát:

- **Phía gửi:** CLIENT trong lời gọi đồng bộ; PRODUCER trong luồng gửi thông điệp.
- **Phía nhận:** SERVER trong lời gọi đồng bộ; CONSUMER trong luồng nhận thông điệp.
- **Xử lý nội bộ:** INTERNAL.

Span kind mô tả vai trò của **thao tác cụ thể**, không phải nhãn cố định cho cả dịch vụ. Một dịch vụ vừa có thể tạo SERVER span khi nhận HTTP request, vừa tạo CLIENT span khi gọi dịch vụ khác, rồi tạo INTERNAL span khi tính toán dữ liệu. Tương tự, một tiến trình vừa có thể là PRODUCER ở luồng phát sự kiện, vừa là CONSUMER ở luồng xử lý sự kiện.

Span kind cũng không thể hiện thành công hay thất bại. Một CLIENT span vẫn là CLIENT dù request thành công, timeout hoặc trả lỗi. Kết quả được ghi bằng status và các thuộc tính hoặc sự kiện phù hợp. Đừng dùng ERROR để suy ra span là phía gửi hay phía nhận.

## 2. Phân biệt CLIENT và SERVER trong lời gọi đồng bộ

Với một lời gọi HTTP hoặc RPC, hai phía thường tạo hai span có vai trò bổ sung cho nhau:

1. Dịch vụ gọi tạo **CLIENT span** trước khi gửi request và kết thúc span sau khi nhận response hoặc gặp lỗi.
2. Dịch vụ được gọi tạo **SERVER span** khi tiếp nhận request và kết thúc khi hoàn thành xử lý, trả response.
3. Context truy vết được truyền qua ranh giới mạng để span ở dịch vụ đích nối vào cùng trace.

Ví dụ: dịch vụ checkout nhận yêu cầu tạo đơn, sau đó gọi dịch vụ inventory để giữ hàng.

~~~text
Trace: POST /checkout
checkout
└── SERVER  POST /checkout
    ├── INTERNAL  validate order
    └── CLIENT  POST /inventory/reservations
        inventory
        └── SERVER  POST /inventory/reservations
            └── INTERNAL  reserve stock
~~~

CLIENT span thuộc về dịch vụ checkout vì checkout là bên khởi tạo lời gọi. SERVER span thuộc về inventory vì inventory là bên tiếp nhận request. Khi context được truyền đúng, SERVER span ở inventory thường có CLIENT span của checkout làm span cha từ xa. Từ góc nhìn trace, quan hệ này giúp lần theo đường đi của request qua ranh giới dịch vụ.

| Câu hỏi khi đọc trace | Cách diễn giải |
|---|---|
| CLIENT span dài bất thường | Dịch vụ gọi mất nhiều thời gian chờ phản hồi, hoặc thao tác mạng/giao tiếp có vấn đề |
| SERVER span dài bất thường | Dịch vụ nhận mất nhiều thời gian xử lý request |
| Có CLIENT nhưng thiếu SERVER tương ứng | Request có thể chưa tới đích, bị chặn trên đường đi, hoặc phía nhận chưa được instrument |
| Có SERVER nhưng trace bắt đầu thành trace mới | Context có thể không được truyền hoặc không được trích xuất ở phía nhận |

Một thao tác truy vấn cơ sở dữ liệu thường được biểu diễn bằng CLIENT span trong ứng dụng vì ứng dụng gửi truy vấn tới database. Nếu database cũng được instrument và xuất trace, nó có thể tạo span phía nhận theo khả năng của công nghệ và bộ instrument đang dùng. Không nên tự tạo SERVER span trong ứng dụng chỉ vì ứng dụng đang “phục vụ” một request; kind phải mô tả đúng thao tác mà span đại diện.

### Quan hệ cha-con không được suy ra chỉ từ span kind

Span kind giúp diễn giải vai trò, còn cấu trúc trace được xác định bằng trace ID, span ID, parent span ID và span link. CLIENT và SERVER không tự động ghép thành một cặp chỉ vì có hai kind đối ứng. Nếu context propagation bị mất, hai span có thể xuất hiện ở hai trace khác nhau dù tên operation và thời điểm gần nhau.

Trong HTTP, W3C Trace Context thường truyền ngữ cảnh bằng header **traceparent** và có thể kèm **tracestate**. Instrumentation ở phía gửi cần inject context vào request; middleware ở phía nhận cần extract context trước khi tạo SERVER span. Các proxy, gateway và thư viện HTTP tùy biến phải giữ hoặc chuyển tiếp header này đúng cách.

## 3. Phân biệt PRODUCER và CONSUMER trong xử lý thông điệp

Với Kafka, RabbitMQ hoặc một message broker khác, giao tiếp thường không có một request và response trực tiếp như HTTP. Ứng dụng phát thông điệp và ứng dụng nhận thông điệp có thể hoạt động ở thời điểm khác nhau, trên các tiến trình khác nhau.

- **PRODUCER** ghi nhận thao tác tạo hoặc gửi message tới broker. Span thường nằm trong trace của nghiệp vụ đã quyết định phát sự kiện.
- **CONSUMER** ghi nhận thao tác nhận hoặc xử lý message. Span thuộc về tiến trình tiêu thụ message.

Ví dụ một API tạo đơn hàng và phát sự kiện OrderCreated:

~~~text
Trace tạo đơn
orders-api
└── SERVER    POST /orders
    ├── INTERNAL  persist order
    └── PRODUCER  publish OrderCreated

Trace xử lý sự kiện (khi không nối context được)
inventory-worker
└── CONSUMER  process OrderCreated
    └── INTERNAL  update inventory projection
~~~

Để nối luồng bất đồng bộ vào cùng trace, producer inject trace context vào metadata hoặc header của message. Consumer extract context đó trước khi tạo span xử lý. Cách lưu header phụ thuộc broker và client library; cần bảo đảm metadata được giữ nguyên qua serialize, publish, lưu trữ và consume.

Với một message đơn lẻ, consumer span có thể dùng context được truyền từ producer làm remote parent. Tuy nhiên, không phải mọi luồng message đều phù hợp với quan hệ cha-con. Khi một consumer xử lý một batch gồm nhiều message thuộc nhiều trace khác nhau, một span không thể có nhiều parent. Khi đó, **span link** phù hợp hơn: consumer span có thể liên kết tới context của từng message mà không ép tất cả message thành một cây cha-con giả tạo. Link cũng hữu ích cho các luồng tổng hợp hoặc xử lý fan-in.

Không gán CLIENT/SERVER chỉ vì producer và consumer kết nối tới broker qua mạng. Hãy chọn kind theo ngữ nghĩa của thao tác được instrument: gửi message là PRODUCER; nhận hoặc xử lý message là CONSUMER. Các thao tác gọi API đồng bộ bên trong consumer vẫn có thể tạo CLIENT span, còn xử lý nghiệp vụ trong worker có thể tạo INTERNAL span.

## 4. Khi nào nên dùng INTERNAL?

INTERNAL phù hợp với một đơn vị xử lý diễn ra bên trong tiến trình và không đại diện cho việc gửi request hoặc nhận request từ một thành phần khác. Ví dụ:

- Kiểm tra dữ liệu đầu vào và quyền truy cập.
- Tính phí vận chuyển hoặc áp dụng quy tắc giá.
- Chuyển đổi định dạng, chuẩn hóa hoặc mã hóa dữ liệu.
- Tính toán kết quả, xử lý cache cục bộ hoặc tạo projection.
- Chạy một bước xử lý nội bộ trong workflow.

Trong một SERVER span, các INTERNAL span con có thể cho biết thời gian được tiêu thụ ở bước nghiệp vụ nào. Nếu một INTERNAL span lại thực hiện HTTP request, database query hoặc publish message, thao tác giao tiếp đó nên có span riêng với kind tương ứng. Cách tách này giúp phân biệt thời gian xử lý CPU với thời gian chờ dịch vụ hoặc broker.

Không cần tạo span cho mọi hàm hoặc mọi dòng lệnh. Hãy instrument những ranh giới và bước xử lý có ý nghĩa khi điều tra độ trễ, lỗi hoặc luồng nghiệp vụ. Quá nhiều span nhỏ làm trace khó đọc, tăng chi phí ingest và lưu trữ, đồng thời có thể khiến sampling loại bỏ dữ liệu quan trọng.

## 5. Ví dụ tạo span và truyền context

Các thư viện instrumentation HTTP, RPC, database và messaging thường tự đặt span kind phù hợp. Ưu tiên dùng instrumentation chuẩn để tránh thiếu thuộc tính hoặc tạo span trùng lặp. Khi viết instrumentation thủ công, cần chọn kind ngay lúc bắt đầu span.

Ví dụ Go dưới đây minh họa một span gọi dịch vụ từ xa:

~~~go
ctx, span := tracer.Start(
    ctx,
    "POST inventory reservation",
    trace.WithSpanKind(trace.SpanKindClient),
    trace.WithAttributes(
        attribute.String("server.address", "inventory"),
    ),
)
defer span.End()

// Thực hiện lời gọi HTTP/RPC bằng ctx để context được truyền tiếp.
~~~

Ở phía nhận, middleware hoặc instrumentation server tạo SERVER span từ context đã extract:

~~~go
ctx, span := tracer.Start(
    ctx,
    "POST /inventory/reservations",
    trace.WithSpanKind(trace.SpanKindServer),
)
defer span.End()
~~~

Với message broker, producer inject context vào carrier gắn với message:

~~~go
carrier := propagation.MapCarrier{}
otel.GetTextMapPropagator().Inject(ctx, carrier)

// Gắn carrier vào header/metadata của message rồi publish.
~~~

Consumer extract context từ header/metadata trước khi tạo span:

~~~go
ctx := otel.GetTextMapPropagator().Extract(
    context.Background(),
    propagation.MapCarrier(messageHeaders),
)
ctx, span := tracer.Start(
    ctx,
    "process OrderCreated",
    trace.WithSpanKind(trace.SpanKindConsumer),
)
defer span.End()
~~~

Đây là các đoạn minh họa API; tên carrier và cách gắn header cần điều chỉnh theo client library của broker. Với xử lý batch, hãy cân nhắc tạo span consumer có links tới context của các message thay vì chọn tùy tiện một message làm parent.

## 6. Đọc span kind trong Jaeger v2

Jaeger v2 nhận trace qua pipeline dựa trên OpenTelemetry Collector. Ở mức khái quát, dữ liệu đi từ ứng dụng qua OTLP receiver, qua các processor được cấu hình, rồi tới exporter hoặc thành phần lưu trữ. Span kind là một phần của dữ liệu span trong OTLP; receiver không cần suy luận kind từ tên operation.

Khi điều tra trong Jaeger:

1. Chọn trace theo trace ID hoặc tìm theo service, operation và khoảng thời gian.
2. Mở từng span, kiểm tra service, operation, thời gian, parent và span kind.
3. Đối chiếu CLIENT với SERVER ở hai dịch vụ trong lời gọi đồng bộ.
4. Đối chiếu PRODUCER với CONSUMER trong luồng message; kiểm tra context hoặc links để xác nhận quan hệ.
5. Mở các INTERNAL span để tìm bước xử lý tiêu tốn thời gian.
6. Kiểm tra status, exception event và thuộc tính để xác định nguyên nhân lỗi.

Span kind cần được đọc cùng các resource attribute và span attribute. **service.name** cho biết dịch vụ tạo span. Các thuộc tính như **server.address**, **server.port**, **rpc.system**, **rpc.service**, **http.route** và thuộc tính messaging phù hợp giúp xác định đích gọi hoặc loại thao tác. Bộ thuộc tính cụ thể phụ thuộc phiên bản semantic conventions và instrumentation đang dùng.

Để phân tích quan hệ giữa dịch vụ, hãy dùng tên dịch vụ ổn định và thông tin đích gọi nhất quán. Các span CLIENT/SERVER có context đúng giúp lần theo quan hệ request; pipeline có thể bổ sung service graph metrics nếu kiến trúc quan sát và cấu hình hỗ trợ. Khả năng hiển thị dependency phụ thuộc pipeline, nơi lưu metrics và tính năng giao diện được bật; chỉ có span kind không bảo đảm Jaeger tự dựng mọi cạnh dịch vụ.

### Span kind và sampling

Sampling quyết định trace hoặc span nào được giữ lại. Span kind không tự làm span được lấy mẫu. Với head sampling ở SDK, quyết định thường được đưa ra sớm khi trace bắt đầu và được truyền qua context. Với tail sampling ở collector, quyết định có thể dựa trên dữ liệu đã nhận đủ của trace, chẳng hạn trạng thái lỗi, độ trễ hoặc thuộc tính; có thể dùng span kind làm điều kiện nếu processor và policy đang triển khai hỗ trợ.

Nếu trace bị thiếu một phía, hãy kiểm tra chính sách sampling ở cả ứng dụng và collector. Sampling không nhất quán giữa các dịch vụ có thể làm trace chỉ còn CLIENT hoặc SERVER span. Tail sampling cũng cần giữ các span của cùng trace đi tới cùng một collector instance hoặc cơ chế xử lý có khả năng gom đủ trace; nếu các span bị phân tán hoặc đến muộn ngoài cửa sổ chờ, trace có thể không đầy đủ.

### Lưu ý khi triển khai trên Kubernetes

Trong Kubernetes, nhiều replica có thể tạo span cho cùng một dịch vụ. Đặt **service.name** ổn định theo tên logic của dịch vụ, không dùng pod name làm tên dịch vụ. Có thể bổ sung service namespace, môi trường triển khai và service instance ID để phân biệt môi trường hoặc replica. Cần cấu hình OTLP endpoint, giao thức, TLS và thông tin xác thực nhất quán giữa workload và Jaeger v2.

Đảm bảo các workload dùng propagator tương thích, thường là W3C Trace Context, và middleware không loại bỏ header. Nếu một request đi qua ingress, service mesh hoặc gateway, hãy kiểm tra việc truyền context ở từng ranh giới. Thời gian hệ thống giữa các node cũng cần được đồng bộ; clock skew có thể làm thứ tự hoặc thời lượng giữa các span trông bất thường dù span kind được gán đúng.

## 7. Chẩn đoán trace thiếu hoặc sai vai trò

| Triệu chứng | Kiểm tra ưu tiên |
|---|---|
| Có span ở dịch vụ gọi nhưng không thấy span ở dịch vụ nhận | Đích request, lỗi mạng, middleware instrumentation, OTLP export của dịch vụ nhận và sampling |
| Hai dịch vụ có span nhưng nằm ở hai trace khác nhau | Header traceparent, propagator, inject/extract context và proxy/gateway |
| Có PRODUCER nhưng không có CONSUMER | Message có được publish/consume không, header có được lưu và chuyển tiếp không, consumer có export OTLP không |
| Consumer batch chỉ nối với một message | Xem lại mô hình parent và span link; một span chỉ có một parent |
| Tất cả span đều là INTERNAL | Kiểm tra instrumentation library, cấu hình thủ công và vị trí bắt đầu span |
| CLIENT span bị tạo hai lần cho một request | Kiểm tra đồng thời auto-instrumentation và instrumentation thủ công |
| Span có mặt nhưng trace bị thiếu từng đoạn | Kiểm tra sampler, processor lọc/drop, giới hạn bộ nhớ, lỗi export và lưu trữ |
| Kind đúng nhưng thời lượng hoặc thứ tự giữa dịch vụ bất thường | Kiểm tra timestamp, đồng bộ đồng hồ, retry và cách đo thời điểm bắt đầu/kết thúc |

Khi Jaeger không hiển thị dữ liệu, lần theo pipeline theo từng chặng: ứng dụng có tạo span không; exporter có gửi OTLP tới đúng endpoint không; receiver có nhận dữ liệu không; processor có loại bỏ hoặc làm rơi span không; exporter/storage có báo lỗi không; và dữ liệu đã được lưu để truy vấn chưa. Kiểm tra log và metric của từng thành phần giúp khoanh vùng nơi dữ liệu biến mất.

Nếu CLIENT có mặt nhưng SERVER không có, đừng kết luận ngay dịch vụ đích không xử lý request. Có thể request chưa tới đích, server chưa được instrument, server export thất bại hoặc sampler loại bỏ span. Nếu SERVER xuất hiện ở một trace mới, ưu tiên kiểm tra context propagation. Nếu cả hai span đều có nhưng thời lượng không khớp, kiểm tra retry, timeout và đồng hồ hệ thống.

## 8. Quy trình kiểm tra nhanh

Khi xem một trace có nhiều dịch vụ, hãy lần lượt trả lời:

- Span đang xem mô tả thao tác nội bộ, gửi request, nhận request, gửi message hay xử lý message?
- Kind có đúng với góc nhìn của thành phần tạo span không?
- Với lời gọi đồng bộ, CLIENT và SERVER có nằm trong cùng trace và có quan hệ parent phù hợp không?
- Với message bất đồng bộ, context có được inject/extract; nếu xử lý nhiều message, links có phù hợp hơn parent không?
- service.name và thuộc tính đích gọi có đủ để xác định dịch vụ liên quan không?
- Sampling, processor và lưu trữ có làm mất một phần trace không?

Khi phân loại đúng span kind, người vận hành có thể đọc trace theo đúng ranh giới giao tiếp: CLIENT/PRODUCER thể hiện phía khởi tạo gửi dữ liệu, SERVER/CONSUMER thể hiện phía tiếp nhận, còn INTERNAL thể hiện công việc diễn ra bên trong thành phần. Kết hợp thông tin này với context propagation, quan hệ span và pipeline OTLP của Jaeger v2 sẽ giúp xác định nơi phát sinh độ trễ, lỗi hoặc mất dữ liệu truy vết.
