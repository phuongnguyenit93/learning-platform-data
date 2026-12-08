# Làm đứt ngữ cảnh có chủ đích rồi chứng minh cách sửa

Bài thực hành này tạo một lỗi có kiểm soát trong chuỗi service để thấy rõ hậu quả khi trace context không được truyền qua ranh giới HTTP hoặc messaging. Sau khi tái hiện, người học sửa bước inject/extract context và dùng Jaeger v2 để chứng minh các span đã nối lại thành một trace thống nhất. Trọng tâm là phân biệt việc gửi span tới Jaeger qua OpenTelemetry/OTLP với việc truyền quan hệ trace giữa các service: OTLP vận chuyển telemetry tới backend, còn context propagation mang Trace ID và Span ID từ thao tác cha sang thao tác con.

Ta dùng một luồng mẫu gồm checkout-api gọi inventory-service rồi gọi pricing-service. Khi context propagation hoạt động, các span thuộc cùng một request có chung Trace ID và quan hệ parent-child hợp lệ. Khi cố ý loại header W3C Trace Context tại một ranh giới, service phía sau có thể tạo một trace root mới. Request nghiệp vụ vẫn thành công, nhưng góc nhìn phân tán bị tách. Bài thực hành sẽ thu thập bằng chứng trước và sau khi sửa thay vì chỉ dựa vào việc UI hiển thị nhiều hay ít trace.

## 1. Mục tiêu và kiến trúc bài lab

Sau bài lab, người học có thể:

- Mô tả vai trò của Trace ID, Span ID và parent span ID.
- Phân biệt OTLP export với context propagation giữa các service.
- Tái hiện lỗi mất trace context tại một ranh giới đã chọn.
- Nhận biết một request nghiệp vụ bị tách thành nhiều trace.
- Sửa cấu hình hoặc middleware inject/extract context.
- Chứng minh kết quả bằng trace ID, parent-child relation và span attributes trong Jaeger.
- Phân biệt lỗi propagation với sampling, exporter failure hoặc storage/query delay.
- Kiểm tra cả HTTP và ranh giới bất đồng bộ nếu hệ thống có message broker.

Kiến trúc mẫu:

~~~text
Client
  |
  v
checkout-api
  |
  | HTTP + traceparent
  v
inventory-service
  |
  | HTTP + traceparent
  v
pricing-service
  |
  v
OpenTelemetry SDK / OTLP
  |
  v
Jaeger v2 Collector pipeline
  |
  v
Trace storage
  |
  v
Jaeger Query / UI
~~~

Các service phát span qua OpenTelemetry SDK hoặc instrumentation tương ứng. Jaeger v2 nhận trace qua OTLP, xử lý pipeline và lưu trữ. Jaeger không tự chèn Trace ID vào request HTTP của ứng dụng; việc inject và extract context do SDK, instrumentation library, framework middleware hoặc adapter của ứng dụng thực hiện.

Bài lab nên chạy trong môi trường development hoặc staging riêng. Chỉ làm đứt header ở một hop thử nghiệm đã xác định, tránh thay đổi proxy dùng chung hoặc traffic production.

## 2. Chuẩn bị môi trường và baseline

Trước khi cố ý tạo lỗi, xác nhận luồng đang hoạt động bình thường. Chuẩn bị:

- Jaeger v2 đang chạy với OTLP receiver được bật và traces pipeline nối tới exporter/storage hợp lệ.
- Ba service mẫu có OpenTelemetry instrumentation.
- Cùng một propagator được cấu hình ở client và server; bài lab dùng W3C Trace Context.
- Đồng hồ hệ thống được đồng bộ để so sánh timestamp.
- Một cách gọi lặp lại cùng endpoint với request ID thử nghiệm.
- Quyền truy cập Jaeger Query API/UI và logs của các service.

Ghi lại endpoint OTLP thực tế của môi trường. 4317 thường là cổng mặc định OTLP/gRPC và 4318 thường là cổng mặc định OTLP/HTTP, nhưng deployment có thể đổi port, bind address hoặc protocol. Đừng thay endpoint đang chạy chỉ vì ví dụ sử dụng giá trị mặc định.

Trước khi bắt đầu, kiểm tra ba điều độc lập:

1. Một span thử nghiệm từ mỗi service có thể được export tới Jaeger.
2. Query service có thể tìm trace vừa gửi sau khoảng indexing/refresh delay bình thường.
3. Instrumentation có thể tạo span server và client cho các lời gọi HTTP trong luồng.

Nếu baseline chưa có trace, xử lý lỗi ingest/export/storage trước. Không thể dùng bài lab propagation để chẩn đoán một receiver chưa nhận được span.

## 3. Ôn lại W3C Trace Context

W3C Trace Context truyền thông tin trace qua HTTP headers. Header quan trọng nhất là traceparent, có cấu trúc khái quát:

~~~text
version-trace-id-parent-id-trace-flags
~~~

Một giá trị minh họa:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Trong đó:

- Version là phiên bản định dạng.
- Trace ID định danh toàn bộ trace và có 16 byte, thường biểu diễn bằng 32 ký tự hexadecimal.
- Parent ID là Span ID của thao tác đang gửi request và có 8 byte, thường biểu diễn bằng 16 ký tự hexadecimal.
- Trace flags mang cờ như sampled.

Header tracestate có thể mang thông tin vendor-specific bổ sung. Không nên tự tạo hoặc chỉnh sửa traceparent bằng cách nối chuỗi thủ công trong ứng dụng. Hãy để OpenTelemetry propagator thực hiện inject/extract và xác thực định dạng.

Khi service A gọi service B:

1. A đang có active span.
2. HTTP client instrumentation lấy current context.
3. Propagator inject Trace ID, Span ID và flags vào carrier/header.
4. B nhận request.
5. Server instrumentation extract context trước khi tạo server span.
6. Server span của B dùng Trace ID đã nhận và parent ID trỏ tới span phía A.

Nếu bước inject hoặc extract bị bỏ qua, B có thể tạo trace mới độc lập. Request vẫn tới B, nên kiểm thử chức năng đơn thuần có thể không phát hiện lỗi.

## 4. Xác nhận baseline khi propagation đang hoạt động

Gọi endpoint checkout một lần với dữ liệu thử nghiệm. Chờ trace xuất hiện trong Jaeger, sau đó tìm theo service, operation hoặc Trace ID lấy từ response/log đã được cấu hình an toàn.

Trong trace baseline, kiểm tra:

- Có root/server span của checkout-api.
- Có client span biểu diễn lời gọi inventory-service.
- Có server span tương ứng trong inventory-service.
- Có client/server span cho lời gọi pricing-service.
- Các span có cùng Trace ID.
- Parent span ID của mỗi server span khớp Span ID của client span tương ứng theo quan hệ được instrumentation tạo ra.
- Timestamp và duration hợp lý; span con nằm trong khoảng thực thi của request cha.
- Service name và operation name đúng.

Quan hệ thường thấy:

~~~text
checkout-api: HTTP SERVER
  |
  +-- inventory-service: HTTP CLIENT
        |
        +-- inventory-service: HTTP SERVER
              |
              +-- pricing-service: HTTP CLIENT
                    |
                    +-- pricing-service: HTTP SERVER
~~~

Tên span có thể khác theo framework và instrumentation. Hãy đối chiếu Trace ID, Span ID, parent ID, span kind và service.name thay vì dựa vào tên hiển thị.

Ghi lại một Trace ID baseline, số span dự kiến, service xuất hiện và thời gian tổng. Đây là bộ bằng chứng để so sánh sau khi tạo lỗi và sau khi sửa.

## 5. Cố ý làm đứt context tại đúng một ranh giới

Chọn duy nhất một hop, ví dụ checkout-api gọi inventory-service. Trong môi trường lab, cấu hình test proxy hoặc HTTP client wrapper để bỏ header traceparent và tracestate trên request đi qua hop đó. Nếu hệ thống đang dùng thêm propagator khác như B3, hãy xác định rõ propagator được bật; mục tiêu là vô hiệu hóa carrier mà bài test đang dùng, không tạo ra kết quả mơ hồ do một header thay thế vẫn truyền context.

Một cách mô phỏng khác là tạm thời tắt inject ở HTTP client instrumentation của checkout-api trong profile test. Không tắt instrumentation tạo span server hoặc exporter OTLP vì cần giữ các span hai phía để quan sát sự đứt đoạn.

Các nguyên tắc khi tạo lỗi:

- Chỉ áp dụng cho request test hoặc một route lab.
- Ghi lại chính xác hop được thay đổi.
- Không sửa nhiều service cùng lúc.
- Không xóa Trace ID khỏi log hoặc storage.
- Không tắt OTLP exporter.
- Giữ sampling nhất quán để không nhầm missing trace với dropped trace.
- Có cách hoàn nguyên cấu hình ngay sau khi thu thập bằng chứng.

Nếu dùng proxy, ghi lại request headers trước và sau rule trong môi trường thử nghiệm, nhưng không log credential hoặc dữ liệu nhạy cảm. Header names không phân biệt chữ hoa/chữ thường trong HTTP; hãy kiểm tra logic rewrite của proxy theo đúng semantics.

## 6. Gọi lại request và quan sát trace bị tách

Gọi lại cùng endpoint với một request ID mới. Xác nhận request nghiệp vụ vẫn đi qua inventory-service và pricing-service, sau đó tìm các trace trong Jaeger theo service và khoảng thời gian.

Khi context bị đứt ở hop checkout-api → inventory-service, có thể thấy:

- Trace thứ nhất chứa checkout-api và client span gọi inventory-service.
- Trace thứ hai có root/server span mới bắt đầu tại inventory-service.
- Trace thứ hai có Trace ID khác trace của checkout-api.
- pricing-service có thể tiếp tục nằm trong trace mới nếu inventory-service vẫn truyền context xuống.
- Tổng thời gian nhìn từ trace checkout-api không bao gồm đầy đủ thời gian xử lý phía sau ranh giới bị đứt.

Đây là dấu hiệu của context propagation failure, không nhất thiết là span bị mất trong ingest. Cả hai trace vẫn có thể được export và lưu thành công, nhưng quan hệ phân tán giữa chúng đã mất.

Không kết luận chỉ từ việc UI hiển thị hai trace. Có thể một trace bị sampling, truy vấn chưa bao phủ đúng time range hoặc backend chưa index xong. Hãy so sánh Trace ID và parent ID, đồng thời xác nhận logs/metrics receiver và exporter không báo drop.

## 7. Thu thập bằng chứng trước khi sửa

Tạo bảng ghi nhận cho request bị lỗi:

| Bằng chứng | Trace phía checkout | Trace phía inventory |
|---|---|---|
| Trace ID | ID A | ID B |
| Root span | checkout server | inventory server |
| Parent context | Có context từ client | Không có parent từ checkout |
| Service | checkout-api | inventory-service, có thể gồm pricing-service |
| Export status | Đã kiểm tra | Đã kiểm tra |
| Query visibility | Đã kiểm tra | Đã kiểm tra |

Thu thập thêm:

- Thời điểm request và request ID thử nghiệm.
- Trace ID A và Trace ID B.
- Span ID của client span tại checkout.
- Span ID của server span tại inventory.
- Giá trị traceparent trước ranh giới và xác nhận header bị thiếu sau rule test.
- Log instrumentation cho biết server span inventory bắt đầu với remote parent hay root context.
- Metrics receiver/exporter để loại trừ lỗi ingest.

Không cần lưu toàn bộ header của request nếu có nguy cơ chứa token hoặc cookie. Chỉ ghi trường trace context cần thiết trong môi trường test và che thông tin nhạy cảm.

Bằng chứng quan trọng nhất là Trace ID khác nhau và server span ở inventory không có remote parent tương ứng với client span ở checkout. Điều này chứng minh quan hệ trace bị đứt tại ranh giới đã chọn.

## 8. Sửa inject/extract ở HTTP client và server

Khôi phục HTTP client instrumentation hoặc middleware inject context ở checkout-api. Ở inventory-service, bảo đảm server instrumentation extract context từ inbound request trước khi tạo server span.

Thứ tự xử lý đúng về mặt khái niệm:

~~~text
CLIENT SERVICE
  current active span
       |
       v
  propagator.inject(context, request headers)
       |
       v
  send HTTP request

SERVER SERVICE
  receive HTTP request
       |
       v
  propagator.extract(request headers)
       |
       v
  create server span with extracted parent
       |
       v
  execute handler
~~~

Không tạo một Trace ID mới trong code nghiệp vụ để “nối” hai trace. Không tự gán parent Span ID từ log hoặc một giá trị hardcode. OpenTelemetry SDK phải quản lý context và lifecycle span.

Nếu framework đã có instrumentation tự động, ưu tiên cấu hình instrumentation chính thức. Tránh vừa dùng auto-instrumentation vừa tạo một server span thủ công cho cùng handler, vì có thể tạo span trùng hoặc cây span gây hiểu nhầm.

Kiểm tra middleware order. Nếu một middleware tạo server span trước khi context được extract, span có thể đã trở thành root. Middleware extract phải chạy ở ranh giới server trước khi handler instrumentation bắt đầu span. Với client, inject phải diễn ra sau khi active span đã được thiết lập và trước khi request được gửi.

## 9. Ví dụ pseudocode cho propagation

Tên API cụ thể phụ thuộc ngôn ngữ và phiên bản OpenTelemetry SDK. Đoạn dưới mô tả thứ tự, không phải mã copy nguyên trạng cho mọi framework:

~~~text
onIncomingRequest(request):
    parentContext = propagator.extract(request.headers)
    withContext(parentContext):
        createServerSpan(request.route)
        executeHandler()

onOutgoingRequest(request):
    activeContext = currentContext()
    propagator.inject(activeContext, request.headers)
    send(request)
~~~

Với W3C Trace Context, cấu hình propagator ở cả hai service phải tương thích. Nếu một service chỉ extract B3 còn service kia inject W3C traceparent, context sẽ không được nối dù request vẫn mang một header trace khác.

Không nên tự ghi đè traceparent nếu request đã có context hợp lệ. Đối với request đến từ ranh giới không tin cậy, áp dụng trust policy tại gateway; sau đó để instrumentation tạo hoặc tiếp tục context theo chính sách đã chọn.

Sau khi sửa, xác nhận header traceparent xuất hiện trên request test và inventory server span có remote parent. Tránh ghi header này trong log production nếu không cần; Trace ID/Span ID thường đủ cho correlation.

## 10. Kiểm tra context propagation qua nhiều hop

Sửa hop đầu tiên chưa đủ nếu inventory-service gọi pricing-service qua một HTTP client không được instrument. Chạy lại toàn bộ luồng và kiểm tra từng ranh giới:

| Hop | Inject ở client | Extract ở server | Kết quả mong đợi |
|---|---|---|---|
| Client → checkout-api | Theo SDK/client nếu có | checkout server middleware | Root hoặc remote parent đúng theo caller |
| checkout-api → inventory-service | checkout HTTP client | inventory HTTP server | Cùng Trace ID, parent-child đúng |
| inventory-service → pricing-service | inventory HTTP client | pricing HTTP server | Cùng Trace ID, parent-child đúng |

Nếu hop đầu đã đúng nhưng hop thứ hai vẫn đứt, kiểm tra riêng client instrumentation của inventory-service và server instrumentation của pricing-service. Không thay đổi đồng thời tất cả middleware; sửa từng ranh giới và lặp lại bằng chứng.

Nếu service giao tiếp qua gRPC, dùng instrumentation/propagator cho gRPC metadata. Không giả định HTTP header middleware tự động xử lý gRPC metadata. Với message broker, context cần được inject vào message headers/metadata và extract ở consumer.

## 11. Xử lý ranh giới bất đồng bộ và fan-out

Trong hệ thống thực tế, không phải mọi quan hệ đều là một HTTP request đồng bộ. Khi producer gửi message, context cần được ghi vào carrier của message theo propagator. Consumer extract context trước khi tạo consumer span.

Với một message:

~~~text
producer span
    |
    | inject trace context vào message headers
    v
message broker
    |
    | consumer extract context
    v
consumer span
~~~

Với batch hoặc fan-in, một consumer operation có thể nhận nhiều message thuộc nhiều trace khác nhau. Không nên giả lập một parent duy nhất nếu semantics không đúng; OpenTelemetry span links có thể phù hợp hơn để thể hiện quan hệ với nhiều context nguồn.

Kiểm tra message headers có được serializer, broker connector và consumer giữ nguyên không. Một middleware HTTP có thể hoạt động đúng nhưng context vẫn mất khi chuyển qua Kafka, queue hoặc scheduled job nếu không có logic carrier riêng.

## 12. Phân biệt propagation failure với sampling và ingest failure

Không tìm thấy trace trong Jaeger không đồng nghĩa context propagation bị đứt. Có ba nhóm lỗi khác nhau:

| Nhóm lỗi | Dấu hiệu | Bằng chứng cần tìm |
|---|---|---|
| Propagation failure | Các service có trace riêng, Trace ID khác nhau, parent bị thiếu | Header/carrier không được inject hoặc extract |
| Sampling/filtering | Một số span/trace không được ghi dù request có chạy | Sampling decision, trace flags, processor filter và dropped metrics |
| Ingest/storage failure | Span được tạo nhưng không tới Query hoặc chỉ lưu một phần | OTLP receiver, exporter retry, storage write và query visibility |

W3C trace flags có sampled bit, nhưng không nên chỉ nhìn bit đó để kết luận toàn bộ sampling behavior của pipeline. Collector có thể có processor/filter hoặc tail sampling; backend cũng có thể từ chối ghi.

Trong bài lab, giữ sampling đủ cao cho request thử nghiệm và xác nhận receiver/exporter hoạt động trước khi cố ý làm đứt context. Nếu không, kết quả có thể bị nhiễu bởi sampling hoặc storage.

## 13. Chứng minh bản sửa trong Jaeger

Sau khi khôi phục inject/extract, gửi lại request với request ID mới. Chờ khoảng indexing/refresh delay đã đo trong môi trường rồi tìm trace bằng Query API/UI.

So sánh với baseline và lần lỗi:

| Tiêu chí | Baseline tốt | Khi cố ý làm đứt | Sau khi sửa |
|---|---|---|---|
| Trace ID | Một ID xuyên suốt | Hai ID hoặc nhiều trace độc lập | Một ID xuyên suốt |
| Server span inventory | Có parent từ checkout | Trở thành root mới | Có remote parent từ checkout |
| Pricing service | Nối trong cùng trace | Nối theo trace bị tách phía sau | Nối lại trong cùng trace |
| Root duration | Bao phủ luồng đồng bộ | Không bao phủ phần sau ranh giới | Bao phủ luồng đồng bộ |
| Query result | Một trace đầy đủ | Nhiều trace rời | Một trace đầy đủ |

Kiểm tra chi tiết:

1. Root span thuộc checkout-api.
2. Client span checkout gọi inventory.
3. Server span inventory có cùng Trace ID và parent ID khớp client span.
4. Client/server span của pricing tiếp tục cùng Trace ID.
5. Span status, events và attributes không bị mất do processor.
6. Tổng duration hợp lý so với thời gian request đo từ client.
7. Trace có thể được tìm bằng Trace ID qua Query API sau khi backend cập nhật index.

Để chứng minh quan hệ, dùng Trace ID và parent span ID; không chỉ dựa vào màu sắc hoặc vị trí span trên giao diện.

## 14. Tự động hóa kiểm thử propagation

Nên biến bài lab thành kiểm thử hồi quy để lỗi không quay lại sau khi đổi framework, proxy hoặc SDK.

Một test có thể:

1. Gửi request với correlation ID riêng.
2. Thu Trace ID từ response header/log test hoặc test exporter.
3. Kiểm tra server span của service A và client span tới B.
4. Kiểm tra server span của B có cùng Trace ID.
5. Kiểm tra parent span ID khớp với span gọi.
6. Lặp lại với service C.
7. Xác nhận không có root trace ngoài dự kiến cho cùng request.
8. Chạy test qua proxy/ingress thật của môi trường staging.

Test nên kiểm tra cấu trúc span qua in-memory exporter hoặc telemetry test harness nếu có thể, sau đó có một smoke test end-to-end tới Jaeger để xác nhận OTLP pipeline và Query. Không phụ thuộc hoàn toàn vào việc truy vấn ngay lập tức nếu backend có indexing delay.

Không dùng một Trace ID cố định cho nhiều lần chạy. Mỗi request test cần context riêng để tránh kết quả từ lần chạy trước làm test pass giả.

## 15. Troubleshooting khi bản sửa chưa nối được trace

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Header traceparent không được gửi | Client instrumentation chưa bật hoặc inject bị bỏ qua | Kiểm tra client middleware và outbound carrier |
| Header có nhưng server tạo root mới | Extract chạy sai thứ tự hoặc propagator không tương thích | Kiểm tra server middleware và propagator |
| Trace ID giống nhau nhưng parent relation sai | Span được tạo ở sai thời điểm hoặc context bị ghi đè | Kiểm tra active context và lifecycle span |
| HTTP hop đúng, gRPC hop đứt | Context không được inject/extract qua metadata | Kiểm tra gRPC instrumentation |
| Async consumer tạo trace mới | Message headers không giữ context | Kiểm tra producer inject và consumer extract |
| Chỉ thiếu một số span | Sampling, processor filter hoặc exporter failure | Kiểm tra sampling decision và dropped metrics |
| Có trace nhưng Query chưa tìm thấy | Indexing/refresh delay hoặc query filter sai | Kiểm tra storage acknowledgement và chờ visibility |
| Trace có nhiều root span | Có nhiều context độc lập hoặc instrumentation trùng | Kiểm tra propagation và duplicate server instrumentation |
| Context sai giữa các request đồng thời | Dùng biến global hoặc thread-local không an toàn | Kiểm tra context scope và async context propagation |

Khi có nhiều root span trong cùng một trace, điều đó không tự động là lỗi: một số mô hình có thể có span links hoặc nhiều root tùy cách ghép dữ liệu. Hãy đối chiếu semantics của ứng dụng và instrumentation trước khi kết luận. Với luồng HTTP đồng bộ đơn giản của bài lab, server span downstream thường cần có parent từ client span upstream.

## 16. Checklist chứng minh đã sửa context propagation

- [ ] Bài lab chạy trong namespace/môi trường thử nghiệm cô lập.
- [ ] Jaeger v2 OTLP receiver và traces pipeline hoạt động trước khi thử lỗi.
- [ ] Baseline có một Trace ID và các span HTTP client/server mong đợi.
- [ ] Đã chọn và ghi lại đúng một ranh giới để cố ý làm đứt context.
- [ ] Chỉ header/carrier propagation bị tác động; exporter OTLP vẫn hoạt động.
- [ ] Lần lỗi cho thấy Trace ID tách biệt hoặc downstream root span không có remote parent.
- [ ] Receiver/exporter/storage được kiểm tra để loại trừ ingest failure.
- [ ] Đã khôi phục inject ở client và extract ở server.
- [ ] Propagator và carrier tương thích ở cả hai phía.
- [ ] Middleware extract chạy trước khi tạo server span.
- [ ] HTTP, gRPC hoặc messaging boundary được kiểm tra theo transport thực tế.
- [ ] Lần chạy sau sửa có cùng Trace ID xuyên suốt các service.
- [ ] Parent span ID của downstream khớp client span tương ứng.
- [ ] Trace được tìm thấy qua Jaeger Query sau visibility delay.
- [ ] Sampling, attributes và span count được kiểm tra để xác nhận completeness.
- [ ] Có regression test hoặc smoke test cho propagation.
- [ ] Cấu hình fault injection đã được hoàn nguyên sau bài lab.

Bằng chứng sửa thành công là request sau sửa tạo một trace thống nhất: các service có cùng Trace ID, server span downstream nhận đúng parent context, và trace đầy đủ có thể truy vấn trong Jaeger v2. OTLP bảo đảm đường chuyển telemetry tới backend theo cấu hình; W3C Trace Context cùng instrumentation bảo đảm quan hệ giữa các thao tác được giữ qua ranh giới service. Kiểm tra riêng hai cơ chế này giúp phân biệt một trace bị tách với span thực sự bị mất trong pipeline ingest/storage.
