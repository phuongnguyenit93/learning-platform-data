# Trace, span, trace ID, span ID và quan hệ cha con

Trong một hệ thống phân tán, một yêu cầu thường đi qua nhiều tiến trình và dịch vụ trước khi hoàn tất. Ví dụ, một yêu cầu đặt hàng có thể đi từ API gateway đến dịch vụ đơn hàng, gọi dịch vụ tồn kho, ghi dữ liệu vào cơ sở dữ liệu và gửi thông điệp sang dịch vụ thanh toán. Log của từng dịch vụ cho biết điều gì xảy ra tại chỗ, nhưng thường khó ghép chúng thành một câu chuyện xuyên suốt. Distributed tracing giải quyết vấn đề đó bằng cách gắn các thao tác liên quan vào cùng một trace.

Jaeger v2 là backend quan sát trace có thể tiếp nhận dữ liệu từ OpenTelemetry qua OTLP, lưu trữ và cung cấp khả năng truy vấn, trực quan hóa. Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector: dữ liệu đi qua receiver, processor và exporter theo pipeline đã cấu hình trước khi đến backend lưu trữ. Hiểu đúng trace, span, các ID và quan hệ cha con giúp ta đọc được waterfall trong Jaeger, tìm ra đoạn xử lý chậm và xác định vì sao một trace bị thiếu.

## 1. Trace là gì?

**Trace** là tập hợp các span mô tả hành trình xử lý của một yêu cầu hoặc một công việc xuyên qua các thành phần của hệ thống. Trace có một `trace_id` dùng để nhận diện toàn bộ hành trình. Các span trong cùng trace dùng chung `trace_id`, dù chúng được tạo ở những dịch vụ, tiến trình hoặc máy chủ khác nhau.

Một trace thường có:

- Một span gốc (root span), đại diện cho điểm bắt đầu của hành trình được đo.
- Nhiều span con, đại diện cho các thao tác như xử lý HTTP, gọi RPC, truy vấn cơ sở dữ liệu hoặc gửi/nhận thông điệp.
- Thông tin thời gian, trạng thái, thuộc tính và sự kiện của từng span.
- Quan hệ cha con hoặc liên kết giữa những span có liên quan về mặt nhân quả.

Trace không nhất thiết đại diện cho toàn bộ vòng đời nghiệp vụ. Phạm vi trace phụ thuộc vào cách ứng dụng tạo span và truyền ngữ cảnh. Một tác vụ nền chạy độc lập có thể bắt đầu trace mới; một tác vụ bất đồng bộ có thể tiếp tục trace hiện tại hoặc dùng span link để biểu diễn quan hệ với công việc đã tạo ra nó.

Ví dụ, một yêu cầu tạo đơn hàng có thể tạo ra trace sau:

```text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

API Gateway                 POST /orders
  Order Service             create-order
    Inventory Service       reserve-stock
      Database              UPDATE inventory
    Payment Service         authorize-payment
      Payment Provider      POST /authorize
```

Các dòng trên là những span thuộc cùng một trace. Chúng có thể bắt đầu và kết thúc ở những thời điểm khác nhau, đồng thời một số thao tác con có thể chạy song song.

## 2. Span và các thành phần của span

**Span** là đơn vị đo một thao tác có thời điểm bắt đầu, thời điểm kết thúc và ngữ cảnh thực thi. Một span có thể đại diện cho một request đến server, một lời gọi client, một truy vấn SQL, một bước xử lý nội bộ hoặc một lần gửi/nhận thông điệp.

Một span OpenTelemetry thường chứa những trường quan trọng sau:

| Trường | Ý nghĩa | Cách dùng khi phân tích |
|---|---|---|
| `trace_id` | ID chung của trace chứa span | Ghép các span thành một hành trình |
| `span_id` | ID của span hiện tại | Nhận diện thao tác cụ thể |
| `parent_span_id` | ID span cha; span gốc không có parent | Dựng quan hệ gọi và cây span |
| `name` | Tên thao tác, ví dụ `GET /orders/{id}` | Lọc theo operation và đọc waterfall |
| `kind` | Loại span như `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER` | Hiểu vai trò của thao tác trong giao tiếp |
| `start_time` và `end_time` | Thời điểm bắt đầu và kết thúc | Tính thời lượng và thứ tự xử lý |
| `status` | Kết quả, thường là `UNSET`, `OK` hoặc `ERROR` | Tìm thao tác lỗi |
| `attributes` | Các cặp khóa/giá trị mô tả span | Lọc theo HTTP route, mã trạng thái, DB system, v.v. |
| `events` | Sự kiện có timestamp nằm trong span | Xem mốc đáng chú ý như exception hoặc message event |
| `links` | Tham chiếu đến span context khác | Biểu diễn quan hệ nhân quả không phải cha con |

Thời lượng span thường được tính bằng `end_time - start_time`. Trong Jaeger UI, mỗi span thường xuất hiện thành một thanh trên biểu đồ waterfall. Thanh dài cho biết thao tác chiếm nhiều thời gian; vị trí của thanh cho biết thao tác diễn ra khi nào so với các span khác.

`attributes` mô tả span, còn `events` đánh dấu một sự kiện tại một thời điểm trong span. Ví dụ, một span xử lý HTTP có thể mang thuộc tính `http.request.method=GET`, `http.route=/orders/{id}` và `http.response.status_code=500`; event có thể ghi nhận exception đã xảy ra. Không nên đưa dữ liệu nhạy cảm như token, mật khẩu hoặc nội dung định danh cá nhân vào attributes hay events.

`service.name` thường được khai báo ở cấp resource để xác định dịch vụ tạo ra span. Resource còn có thể chứa `service.namespace`, `service.version`, `deployment.environment.name`, `k8s.namespace.name` và các thuộc tính môi trường khác. Nếu `service.name` thiếu hoặc thay đổi tùy tiện giữa các instance, việc nhóm và so sánh dịch vụ trong Jaeger sẽ khó chính xác.

## 3. Trace ID và span ID

`trace_id` và `span_id` là hai định danh có phạm vi khác nhau:

- **Trace ID** nhận diện một trace. Theo định dạng W3C Trace Context phổ biến với OpenTelemetry, trace ID có độ dài 16 byte, thường được biểu diễn bằng 32 ký tự thập lục phân.
- **Span ID** nhận diện một span trong trace. Span ID có độ dài 8 byte, thường được biểu diễn bằng 16 ký tự thập lục phân.
- Các span thuộc cùng trace chia sẻ một trace ID, nhưng mỗi span có span ID riêng.
- Span con lưu span ID của span cha trong trường `parent_span_id`. Span gốc không có parent span ID.

Ví dụ một `traceparent` header theo W3C Trace Context:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Header có bốn phần, phân cách bằng dấu gạch ngang:

| Phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Version | `00` | Phiên bản định dạng Trace Context |
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` | Trace đang được truyền |
| Parent ID | `00f067aa0ba902b7` | Span ID của span đang gọi hoặc span cha từ xa |
| Trace flags | `01` | Bit flags; bit thấp nhất biểu thị trạng thái sampled |

Khi một dịch vụ nhận request có `traceparent`, thư viện instrumentation trích xuất ngữ cảnh từ header và tạo server span mới. Server span mới dùng trace ID đã nhận và đặt parent span ID bằng span ID từ xa trong header. Khi server gọi dịch vụ kế tiếp, client span của lời gọi đó trở thành ngữ cảnh cha được truyền tiếp. Nhờ vậy, các dịch vụ độc lập có thể tạo span nhưng vẫn nối chúng vào cùng trace.

Trace ID và span ID là định danh kỹ thuật, không phải nơi lưu dữ liệu nghiệp vụ. Không mã hóa email, số tài khoản hoặc thông tin người dùng vào ID; không tự tái sử dụng một ID cho nhiều thao tác độc lập. Hãy để SDK tạo ID theo cơ chế ngẫu nhiên phù hợp. Cũng không nên dùng trace ID làm nhãn metric có cardinality cao: mỗi request có thể tạo một ID mới, khiến số lượng chuỗi thời gian tăng rất nhanh.

## 4. Quan hệ cha con giữa các span

Quan hệ cha con mô tả cách một thao tác tạo ra hoặc gọi một thao tác khác trong cùng ngữ cảnh xử lý. Nếu span A gọi dịch vụ B và instrumentation tạo span B trong ngữ cảnh của A, span B là con của A. Span A lưu vai trò cha thông qua span ID; span B tham chiếu cha bằng `parent_span_id`.

Ví dụ một trace có cấu trúc:

```text
order-api: POST /orders                 [root]
├── order-service: create-order
│   ├── inventory-service: reserve      [CLIENT/SERVER]
│   │   └── inventory-db: update-stock
│   └── payment-service: authorize      [CLIENT/SERVER]
└── notification: publish-order-created
```

Sơ đồ này biểu diễn cấu trúc minh họa; trong trace thực tế, các span client và server ở hai đầu một lời gọi thường là hai span riêng, có thể nằm ở hai service khác nhau. Chúng liên kết qua context được truyền trong giao thức. Khi đọc trace, hãy kiểm tra cả span ở phía gọi (`CLIENT`) lẫn phía nhận (`SERVER`) để phân biệt thời gian chờ mạng, thời gian xử lý phía server và thời gian ở các dependency tiếp theo.

Quan hệ cha con giúp trả lời các câu hỏi như:

- Thao tác nào khởi phát một chuỗi lời gọi?
- Span nào là con trực tiếp của span đang chậm?
- Thời gian bị tiêu tốn ở dịch vụ hiện tại, ở lời gọi downstream hay trong cơ sở dữ liệu?
- Lỗi xuất hiện đầu tiên ở đâu và được truyền ngược lên các span cha như thế nào?

Không phải mọi quan hệ nhân quả đều phù hợp với parent-child. Với xử lý bất đồng bộ, fan-in/fan-out, batch hoặc công việc được kích hoạt từ nhiều nguồn, **span link** có thể phù hợp hơn. Link tham chiếu đến một span context khác mà không biến span được tham chiếu thành parent. Vì vậy, không nên ép mọi quan hệ giữa các tác vụ thành một cây duy nhất.

## 5. Truyền trace context qua các dịch vụ

Trace chỉ liên tục khi các thành phần truyền và trích xuất đúng context. OpenTelemetry cung cấp cơ chế propagation; W3C Trace Context là định dạng phổ biến cho HTTP. Với HTTP, ứng dụng thường inject `traceparent` và có thể inject thêm `tracestate` vào request đi ra. Ở phía nhận, instrumentation extract các header này trước khi tạo span xử lý.

Trong hệ thống dùng nhiều giao thức:

- HTTP thường truyền context qua header.
- gRPC truyền context qua metadata.
- Hệ thống message queue cần inject context vào message headers khi publish và extract khi consume.
- Với tác vụ chạy theo lịch hoặc được khởi động độc lập, cần quyết định rõ tạo trace mới hay liên kết với trace đã kích hoạt tác vụ.

W3C Baggage là cơ chế truyền các cặp key/value đi kèm context, nhưng baggage khác trace ID và không thay thế span attributes. Chỉ truyền các giá trị thực sự cần thiết; giới hạn kích thước và tránh đưa dữ liệu nhạy cảm vào baggage.

Nếu một dịch vụ không được instrument hoặc không extract context, trace có thể bị đứt thành nhiều trace riêng. Nếu dịch vụ tạo trace mới cho mọi request nội bộ, Jaeger sẽ không thể dựng được hành trình xuyên dịch vụ dù tất cả dịch vụ đều gửi span thành công. Khi điều tra, hãy kiểm tra propagation ở cả hai phía của ranh giới dịch vụ, đặc biệt với proxy, gateway, message broker và worker nền.

## 6. Dữ liệu đi qua Jaeger v2 như thế nào?

Ứng dụng thường dùng OpenTelemetry SDK để tạo span và exporter để gửi chúng đến endpoint OTLP. Jaeger v2 dựa trên kiến trúc OpenTelemetry Collector, vì vậy đường đi của trace được cấu hình thành pipeline. Ở mức khái niệm, pipeline có các phần sau:

1. **Receiver** tiếp nhận dữ liệu, thường là OTLP qua gRPC hoặc HTTP.
2. **Processor** xử lý dữ liệu trước khi xuất, ví dụ batch, giới hạn bộ nhớ, chỉnh sửa attributes hoặc sampling.
3. **Exporter** chuyển trace đến backend lưu trữ được cấu hình cho Jaeger.
4. **Storage** giữ trace theo chính sách và thời hạn lưu trữ của hệ thống.
5. **Query/UI** tìm kiếm trace, đọc chi tiết span và hiển thị quan hệ giữa các dịch vụ.

```mermaid
flowchart LR
    A[Ứng dụng và OpenTelemetry SDK] -->|OTLP| B[Receiver của Jaeger v2]
    B --> C[Processors]
    C --> D[Exporter lưu trữ]
    D --> E[(Trace storage)]
    E --> F[Query service]
    F --> G[Jaeger UI]
```

Endpoint OTLP mặc định thường dùng cổng `4317` cho gRPC và `4318` cho HTTP, nhưng endpoint, giao thức, TLS và đường dẫn có thể được thay đổi theo cấu hình triển khai. Cần bảo đảm SDK gửi đúng giao thức và endpoint mà receiver đang lắng nghe. Các component lưu trữ và query phải được cấu hình phù hợp với phiên bản Jaeger v2 và backend storage đang triển khai.

Một pipeline nhận được span chưa có nghĩa span đã được lưu và có thể truy vấn. Receiver có thể nhận dữ liệu nhưng processor loại bỏ span; exporter có thể lỗi khi ghi; storage có thể hết dung lượng hoặc áp dụng retention; query có thể trỏ nhầm backend. Khi kiểm tra, hãy theo dõi số liệu và log ở từng chặng thay vì chỉ nhìn trạng thái tiến trình Jaeger.

## 7. Đọc trace trong Jaeger UI

Khi mở một trace, hãy đọc từ span gốc xuống các span con và đối chiếu thời lượng, trạng thái, loại span cùng attributes. Một cách phân tích có hệ thống:

1. Tìm trace theo trace ID nếu đã có ID từ log, response header hoặc báo lỗi. Nếu chưa có ID, tìm theo service, operation, khoảng thời gian, thời lượng hoặc tag phù hợp.
2. Xác định span gốc và operation đại diện cho request cần điều tra.
3. Tìm các span dài bất thường, span có status `ERROR`, hoặc khoảng thời gian lớn giữa các thao tác.
4. Mở span đáng chú ý để xem `service.name`, span kind, attributes, events và thông tin lỗi.
5. Lần theo parent-child để tìm dependency gây chậm; so sánh client span với server span tương ứng.
6. Kiểm tra service graph để nhận diện dịch vụ phụ thuộc và luồng gọi thường xuyên.

Ví dụ, nếu span `POST /orders` mất 2 giây và span con `authorize-payment` chiếm 1,7 giây, hãy mở tiếp các span của payment service. Nếu client span chờ lâu nhưng server span phía nhận ngắn, cần điều tra mạng, hàng đợi hoặc thời gian chờ trước khi request đến server. Nếu server span dài, xem các span con và events để xác định xử lý nội bộ hay dependency nào chiếm thời gian.

Service graph phụ thuộc vào dữ liệu span và cách instrumentation mô tả quan hệ dịch vụ. `service.name` nhất quán và các span client/server được tạo đúng giúp đồ thị có ý nghĩa. Một đồ thị thiếu cạnh không nhất thiết chứng minh dịch vụ không giao tiếp; có thể một phía chưa được instrument, span bị sampling hoặc propagation bị đứt.

## 8. Sampling và ảnh hưởng đến trace

Sampling quyết định trace nào được giữ lại để giảm băng thông, CPU, bộ nhớ và chi phí lưu trữ. Hai cách thường gặp là:

- **Head sampling** quyết định sớm khi trace bắt đầu, thường dựa trên xác suất hoặc quy tắc. Cách này tiết kiệm tài nguyên ở các chặng sau, nhưng có thể bỏ qua một trace trước khi biết request đó có lỗi hay chậm hay không.
- **Tail sampling** đợi nhận đủ một phần dữ liệu của trace rồi mới quyết định dựa trên thuộc tính như lỗi, thời lượng hoặc service. Cách này giữ được trace đáng chú ý tốt hơn, nhưng cần bộ nhớ, thời gian chờ và định tuyến span phù hợp.

Với head sampling, quyết định sampled thường được truyền trong trace flags để các dịch vụ phía sau tuân theo cùng quyết định. Nếu mỗi dịch vụ tự lấy mẫu độc lập, trace có thể chỉ còn một số span rời rạc. Cấu hình parent-based sampling giúp span con kế thừa quyết định của context cha trong những trường hợp thích hợp.

Tail sampling cần gom các span của cùng trace về cùng một sampler trong khoảng thời gian chờ. Khi chạy nhiều collector replica, định tuyến không nhất quán có thể đưa span của một trace đến nhiều replica; mỗi replica chỉ thấy một phần trace và đưa ra quyết định thiếu thông tin. Cần dùng cơ chế định tuyến có tính nhất quán theo trace ID hoặc một kiến trúc tập trung phù hợp với tải và khả năng chịu lỗi.

Khi không tìm thấy trace, hãy xác minh sampling trước khi kết luận hệ thống không gửi dữ liệu. Một trace không được chọn lấy mẫu có thể không xuất hiện trong storage dù ứng dụng vẫn hoạt động bình thường. Ngược lại, nếu trace có mặt nhưng thiếu một số span, hãy kiểm tra propagation, sampling không nhất quán, lỗi exporter hoặc mất dữ liệu ở collector.

## 9. Triển khai và vận hành trong Kubernetes

Trong Kubernetes, ứng dụng thường gửi OTLP đến một Service trỏ tới Jaeger v2 collector hoặc collector gateway. Endpoint cần dùng DNS nội bộ ổn định, ví dụ tên Service trong namespace, thay vì địa chỉ IP của một Pod có thể thay đổi. Cấu hình instrumentation nên cung cấp tối thiểu tên dịch vụ và môi trường triển khai để trace có thể được lọc và nhóm đúng.

Một số điểm cần kiểm tra khi triển khai:

- Đặt `service.name` ổn định cho từng dịch vụ; bổ sung namespace, version và environment khi hữu ích.
- Cấu hình OTLP endpoint, protocol, TLS và authentication nhất quán giữa ứng dụng với receiver.
- Chỉ mở cổng cần thiết giữa workload và collector; kiểm tra NetworkPolicy, service discovery và DNS.
- Cấp CPU, bộ nhớ và giới hạn hàng đợi phù hợp cho collector. Theo dõi queue, retry, dropped spans và lỗi export.
- Chọn mô hình collector phù hợp: DaemonSet có thể thu thập gần workload; gateway Deployment thuận tiện cho tập trung, xử lý và định tuyến. Một hệ thống có thể kết hợp cả hai.
- Cấu hình storage có độ bền, dung lượng và retention phù hợp. Không dựa vào filesystem tạm của Pod cho dữ liệu cần tồn tại sau khi Pod bị thay thế.
- Với tail sampling, thiết kế routing để span cùng trace đến đúng sampler; kiểm thử khi scale replica và khi Pod khởi động lại.
- Theo dõi tình trạng receiver, processor, exporter, query và storage riêng biệt. Collector sẵn sàng nhận request không đồng nghĩa storage đang ghi thành công.

Ở môi trường phát triển, cấu hình đơn giản có thể đủ để xác minh luồng OTLP. Ở production, cần kiểm tra khả năng chịu tải, bảo mật endpoint, chính sách lưu trữ, sao lưu và quyền truy cập UI theo yêu cầu vận hành của tổ chức.

## 10. Chẩn đoán trace hoặc span bị thiếu

Hãy xác định phạm vi vấn đề trước: toàn bộ trace không xuất hiện, trace có nhưng thiếu span, hay trace có đủ span nhưng không tìm thấy qua truy vấn. Mỗi trường hợp dẫn đến hướng kiểm tra khác nhau.

| Triệu chứng | Nguyên nhân có thể | Kiểm tra tiếp theo |
|---|---|---|
| Không tìm thấy trace | SDK chưa export, endpoint sai, receiver không lắng nghe, trace bị sampling | Kiểm tra cấu hình SDK, OTLP endpoint, log receiver và sampling decision |
| Trace bị tách thành nhiều trace | Context không được inject/extract hoặc header bị proxy loại bỏ | Kiểm tra `traceparent` qua từng hop và instrumentation ở cả hai phía |
| Trace có nhưng thiếu span của một service | Service chưa instrument, span bị drop, exporter lỗi hoặc sampling không nhất quán | Kiểm tra SDK, collector metrics/logs và quyết định sampling |
| Span xuất hiện nhưng service/operation khó lọc | `service.name` thiếu, không ổn định hoặc span name chứa giá trị động | Chuẩn hóa resource attributes và đặt operation name có tính ổn định |
| Span có trạng thái lỗi nhưng thiếu chi tiết | Không ghi status/event/exception hoặc attributes không đủ | Kiểm tra instrumentation và cách ghi nhận exception |
| Collector nhận dữ liệu nhưng Jaeger không truy vấn được | Exporter lỗi, storage không sẵn sàng, sai cấu hình backend hoặc retention | Kiểm tra exporter, storage health, cấu hình query và thời hạn lưu |
| Trace tail sampling không đầy đủ | Span của cùng trace đi đến nhiều sampler replica hoặc sampler hết bộ nhớ | Kiểm tra routing theo trace ID, decision wait, giới hạn bộ nhớ và tải |
| Thứ tự thời gian giữa dịch vụ khó hiểu | Đồng hồ các node lệch hoặc thời điểm span không được ghi đúng | Kiểm tra đồng bộ thời gian và instrumentation timestamp |

Các bước kiểm tra thực tế nên đi từ ngoài vào trong:

1. Xác nhận ứng dụng có tạo span và SDK có cấu hình exporter hay không.
2. Kiểm tra log ứng dụng và collector để tìm lỗi kết nối, TLS, authentication, timeout hoặc retry.
3. Kiểm tra receiver có nhận request; sau đó xem processor có loại bỏ dữ liệu do sampling, memory limiter hay filter hay không.
4. Kiểm tra exporter có ghi thành công vào storage và storage còn dung lượng, kết nối, quyền ghi hay không.
5. Kiểm tra query service đang đọc đúng backend, đúng khoảng thời gian và đúng điều kiện lọc.
6. Nếu chỉ thiếu span ở một đoạn, kiểm tra context propagation và sampling giữa hai dịch vụ ở hai đầu đoạn đó.

Không nên chỉ dựa vào một trace ID để kết luận mọi thứ. Đối chiếu trace với log có ghi trace ID/span ID, metric về số span nhận và xuất, cùng log lỗi của collector. Cách đối chiếu này giúp phân biệt lỗi instrumentation, mất dữ liệu trên đường truyền, lỗi lưu trữ và giới hạn do sampling.

## 11. Thực hành tốt

- Dùng OpenTelemetry SDK và propagator tương thích giữa các dịch vụ; thống nhất chuẩn truyền context.
- Đặt `service.name` và operation name ổn định, có ý nghĩa. Tránh đưa ID người dùng hoặc giá trị request duy nhất vào tên span.
- Tạo span cho thao tác có giá trị chẩn đoán; không tạo quá nhiều span nhỏ đến mức làm tăng chi phí và nhiễu khi đọc trace.
- Dùng span kind phù hợp để phân biệt server, client, producer, consumer và xử lý nội bộ.
- Ghi status và exception đúng cách; thêm attributes có chọn lọc để hỗ trợ lọc và phân tích.
- Dùng span links cho quan hệ bất đồng bộ hoặc quan hệ nhân quả không phù hợp với cây cha con.
- Thiết kế sampling dựa trên mục tiêu vận hành. Kiểm tra quyết định sampling xuyên suốt các dịch vụ và bảo đảm tail sampler nhận đủ span của mỗi trace.
- Theo dõi dropped spans, queue, retry, exporter errors và sức khỏe storage; đặt cảnh báo trước khi dữ liệu bị mất kéo dài.
- Thiết lập retention và kiểm soát quyền truy cập. Trace có thể chứa thông tin nhạy cảm nếu instrumentation thu thập dữ liệu quá rộng.
- Dùng trace ID trong log tương quan để chuyển từ một lỗi trong log sang trace tương ứng trong Jaeger.

## 12. Tóm tắt

Trace biểu diễn hành trình xử lý xuyên dịch vụ; span là một thao tác có thời gian, trạng thái và dữ liệu mô tả. Trace ID nhóm các span thuộc cùng hành trình, span ID nhận diện từng thao tác, còn `parent_span_id` thể hiện quan hệ cha con. Context propagation giữ cho các dịch vụ tiếp tục cùng trace; span links biểu diễn những quan hệ nhân quả không phải cha con.

Trong Jaeger v2, trace được tiếp nhận qua pipeline dựa trên OpenTelemetry Collector, xử lý rồi xuất đến storage để query service và UI có thể tìm kiếm, hiển thị. Khi phân tích một trace, hãy lần theo cây span, đối chiếu thời lượng và trạng thái, kiểm tra sampling và xác minh từng chặng receiver–processor–exporter–storage. Trong Kubernetes, endpoint OTLP, service identity, routing, tài nguyên collector và storage bền vững đều ảnh hưởng trực tiếp đến khả năng quan sát đầy đủ hành trình request.
