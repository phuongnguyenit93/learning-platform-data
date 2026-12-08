# Giới hạn của dữ liệu truy vết khi thiếu mã theo dõi, bị lấy mẫu hoặc bị mất span

Jaeger giúp quan sát đường đi của một yêu cầu qua nhiều dịch vụ bằng cách nhóm các span thành trace. Tuy nhiên, một trace trong Jaeger chỉ phản ánh những span đã được tạo, truyền đúng ngữ cảnh, giữ lại qua sampling, gửi thành công và được lưu trữ. Nếu một mắt xích bị thiếu, trace có thể không xuất hiện, bị tách thành nhiều phần hoặc không thể hiện đầy đủ thời gian và quan hệ giữa các dịch vụ.

Trong Jaeger v2, ứng dụng thường được instrument bằng OpenTelemetry và gửi span qua OTLP. Pipeline tiếp nhận có thể gồm receiver, processor và exporter/storage; Query Service và giao diện Jaeger đọc dữ liệu đã lưu. Jaeger không thể tự suy ra một span chưa từng được tạo hoặc khôi phục span đã bị loại bỏ trước khi đến storage. Muốn chẩn đoán chính xác, cần phân biệt ba nhóm vấn đề: thiếu hoặc sai trace context, sampling có chủ đích và mất dữ liệu ngoài dự kiến.

## 1. Trace ID, span ID và ngữ cảnh truyền giữa dịch vụ

### Trace ID dùng để làm gì?

Trace ID định danh một trace xuyên suốt các dịch vụ. Mọi span thuộc cùng một trace phải mang cùng trace ID. Mỗi span còn có span ID riêng; span con lưu parent span ID để thể hiện span nào đã gọi hoặc tạo ra nó.

Với định dạng W3C Trace Context thường dùng trong OpenTelemetry:

- Trace ID có 16 byte, thường hiển thị thành 32 ký tự hexadecimal.
- Span ID có 8 byte, thường hiển thị thành 16 ký tự hexadecimal.
- Trace ID và span ID toàn số 0 không phải định danh hợp lệ.
- Parent span ID cho biết quan hệ cha trực tiếp; nó không thay thế trace ID.

Trace ID trả lời câu hỏi “các span này thuộc cùng một yêu cầu truy vết nào?”. Span ID và parent span ID trả lời “đây là thao tác nào và nó liên hệ với thao tác nào?”. Nếu log chỉ ghi span ID mà không có trace ID, việc mở trace tương ứng sẽ khó khăn hơn nhiều.

### Context propagation giữ trace liền mạch

Khi một dịch vụ gọi dịch vụ khác, instrumentation phải đưa trace context qua ranh giới giao tiếp. Với HTTP, W3C Trace Context thường sử dụng header `traceparent`; với các giao thức khác, OpenTelemetry instrumentation hoặc propagator tương ứng thực hiện inject và extract context. Dịch vụ nhận đọc context từ request, tạo span mới với cùng trace ID và đặt parent theo span gọi đến.

Một header `traceparent` minh họa:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Trong ví dụ, `00` là phiên bản định dạng, phần 32 ký tự tiếp theo là trace ID, phần 16 ký tự kế tiếp là parent span ID, và `01` biểu thị cờ sampled được bật. Header thực tế phải tuân thủ định dạng W3C; không tự ghép chuỗi hoặc thay trace ID bằng một giá trị tùy ý.

Nếu request đến dịch vụ B không mang context hợp lệ, SDK ở B thường tạo một trace mới với root span mới. Khi đó, thao tác ở A và B vẫn có thể được ghi nhận riêng, nhưng Jaeger không thể tự biết chúng là hai phần của cùng một yêu cầu. Trên giao diện, người vận hành có thể thấy hai trace ID khác nhau dù log nghiệp vụ cho thấy chúng phát sinh từ cùng một request.

Các nguyên nhân propagation bị đứt thường gặp:

- Proxy, API gateway hoặc middleware không chuyển tiếp header `traceparent`.
- Dịch vụ dùng propagator khác nhau hoặc cấu hình extract/inject không tương thích.
- Mã ứng dụng tạo span mới nhưng không chạy trong context hiện tại, hoặc không truyền context qua tác vụ bất đồng bộ.
- Hàng đợi, message broker hoặc worker không ghi và khôi phục trace context từ message metadata.
- Header bị xóa, ghi đè hoặc bị kiểm tra sai khi đi qua ranh giới tin cậy.
- Một thành phần tự tạo trace ID mới thay vì tiếp tục context được nhận.

`baggage` có thể mang metadata xuyên dịch vụ, nhưng không thay thế trace ID hoặc parent span ID. Không đưa dữ liệu bí mật, token hay thông tin cá nhân không cần thiết vào baggage vì metadata này có thể được truyền qua nhiều thành phần.

## 2. Điều gì xảy ra khi trace context bị thiếu?

Thiếu trace context không nhất thiết đồng nghĩa ứng dụng không tạo span. Kết quả phụ thuộc vào instrumentation và nơi context bị đứt:

| Tình huống | Kết quả có thể thấy trong Jaeger | Hệ quả phân tích |
|---|---|---|
| Ứng dụng chưa được instrument | Không có span từ ứng dụng đó | Không quan sát được thao tác nội bộ của dịch vụ |
| Dịch vụ nhận request nhưng không extract context | Dịch vụ tạo root span với trace ID mới | Trace bị tách thành nhiều trace |
| Dịch vụ extract được context nhưng không tạo span cho thao tác | Trace có thể nối qua dịch vụ nhưng thiếu chi tiết nội bộ | Không xác định được chính xác thao tác hoặc thời gian bên trong |
| Tác vụ bất đồng bộ không truyền context | Worker có thể tạo trace mới hoặc không có liên kết cha-con | Mất liên hệ giữa request ban đầu và công việc nền |
| Log không ghi trace ID | Trace có thể vẫn tồn tại trong Jaeger | Khó chuyển từ log sang trace để điều tra |

Khi không có trace ID từ log hoặc request, vẫn có thể tìm trace bằng các điều kiện khác nếu span đã được lưu và backend hỗ trợ truy vấn tương ứng: service, operation, khoảng thời gian, tag hoặc thuộc tính. Hãy thu hẹp kết quả bằng thông tin nghiệp vụ không nhạy cảm và xác minh trace ID sau khi tìm thấy. Truy vấn tìm kiếm không thể tìm ra span chưa từng được gửi hoặc đã bị loại trước storage.

Để giữ liên kết qua các ranh giới:

1. Dùng OpenTelemetry instrumentation hoặc propagator chuẩn cho giao thức đang sử dụng.
2. Kiểm tra middleware ở cả phía gửi và nhận có inject/extract context hay không.
3. Với queue hoặc message broker, ghi trace context vào metadata của message và khôi phục nó khi consumer xử lý.
4. Với tác vụ nền được chủ động tách khỏi request, xác định rõ cần tạo quan hệ parent-child hay span link; không gắn một parent giả chỉ để làm timeline trông liền mạch.
5. Ghi `trace_id` và `span_id` vào log theo định dạng nhất quán để có thể đối chiếu log với Jaeger.

## 3. Sampling: giảm lượng dữ liệu và giới hạn quan sát

Sampling là quyết định có chủ đích về việc giữ hay loại trace/span. Hệ thống phân tán có thể tạo lượng span rất lớn; lưu tất cả dữ liệu trong mọi thời điểm làm tăng chi phí mạng, CPU, bộ nhớ và storage. Sampling giúp kiểm soát lượng dữ liệu, nhưng trace bị loại sẽ không có đầy đủ bằng chứng trong Jaeger.

### Head sampling

Head sampling quyết định sớm, thường tại OpenTelemetry SDK khi span gốc được tạo. Quyết định được đưa ra trước khi biết đầy đủ kết quả của request. Nếu trace không được chọn, SDK có thể không ghi hoặc không export các span tương ứng theo sampler và cấu hình đang dùng.

Ưu điểm của head sampling là giới hạn lượng dữ liệu ngay tại nguồn, giảm tải cho exporter và collector. Hạn chế là khó chọn riêng các request có lỗi hoặc latency cao nếu những đặc điểm đó chỉ xuất hiện ở cuối request. Một request lỗi nhưng đã bị loại ở đầu sẽ không thể được tail sampler phía sau khôi phục.

Với parent-based sampling, quyết định từ parent có ảnh hưởng đến việc lấy mẫu span con. Cách này giúp các dịch vụ tuân theo cùng quyết định của trace context, nhưng cần kiểm tra cờ sampled và cấu hình sampler giữa các dịch vụ. Một dịch vụ tự ý thay đổi cách xử lý context có thể tạo ra trace không nhất quán hoặc thiếu span.

### Tail sampling

Tail sampling trì hoãn quyết định cho đến khi collector nhận được một phần hoặc phần lớn span của trace. Processor có thể giữ trace trong bộ nhớ trong một khoảng chờ, rồi áp dụng chính sách như giữ trace có lỗi, giữ trace vượt ngưỡng duration hoặc lấy một tỷ lệ trace.

Tail sampling cho phép lựa chọn dựa trên kết quả cuối cùng của request, nhưng đòi hỏi tài nguyên và định tuyến phù hợp:

- Các span của cùng trace phải đến cùng một tail-sampling processor để quyết định dựa trên tập dữ liệu nhất quán. Trong hệ thống collector phân tán, thường cần định tuyến theo trace ID.
- Khoảng chờ quyết định phải đủ để nhận span đến muộn, nhưng tăng thời gian chờ sẽ làm tăng bộ nhớ sử dụng.
- Giới hạn số trace đang giữ phải phù hợp với lưu lượng và thời gian chờ. Khi vượt giới hạn, processor có thể phải loại dữ liệu hoặc áp dụng hành vi giới hạn được cấu hình.
- Span đến sau khi quyết định đã được đưa ra có thể không được xử lý như phần đầu của trace; hành vi cụ thể phụ thuộc cấu hình và phiên bản processor.

Tail sampling chỉ có thể chọn trong số span đã đến collector. Nếu SDK đã loại trace bằng head sampling, request chưa được instrument hoặc exporter đã làm mất span, tail sampling không thể tái tạo dữ liệu đó.

### So sánh hai cách lấy mẫu

| Tiêu chí | Head sampling | Tail sampling |
|---|---|---|
| Thời điểm quyết định | Khi bắt đầu trace/span | Sau khi collector nhận span và chờ điều kiện quyết định |
| Nơi thường cấu hình | OpenTelemetry SDK | Collector processor trong pipeline |
| Thông tin dùng để quyết định | Thông tin có tại thời điểm bắt đầu và context từ parent | Thuộc tính, status, duration hoặc span nhận được trong trace |
| Tài nguyên chính | Tại ứng dụng và exporter | Bộ nhớ, CPU và định tuyến tại collector |
| Giới hạn | Không biết trước lỗi hoặc latency cuối cùng | Không thể giữ span chưa đến collector; cần xử lý trace đến muộn |

Không có tỷ lệ sampling chung phù hợp cho mọi dịch vụ. Hãy đặt mục tiêu dựa trên lưu lượng, dung lượng storage, yêu cầu điều tra và mức độ quan trọng của request. Với luồng quan trọng, có thể cần chính sách giữ trace lỗi hoặc một tỷ lệ riêng, nhưng phải kiểm tra chi phí và khả năng đáp ứng của collector/storage.

## 4. Phân biệt sampling với mất span ngoài dự kiến

Một trace thiếu span có thể do sampling, nhưng cũng có thể do lỗi trong quá trình tạo, truyền, xử lý hoặc lưu dữ liệu. Hai trường hợp này cần cách xử lý khác nhau.

| Dấu hiệu | Sampling có chủ đích | Mất span ngoài dự kiến |
|---|---|---|
| Quy tắc | Có sampler hoặc sampling processor được cấu hình | Có thể không có quy tắc loại dữ liệu tương ứng |
| Tính lặp lại | Thường theo tỷ lệ hoặc điều kiện xác định | Có thể tăng khi tải cao, mạng lỗi hoặc backend quá tải |
| Tín hiệu vận hành | Có thể quan sát quyết định và số lượng trace bị loại theo policy | Có thể có queue đầy, export retry, refused spans, lỗi ghi storage hoặc dropped counter |
| Hướng xử lý | Xem lại policy, tỷ lệ và yêu cầu quan sát | Tìm điểm thất thoát trong SDK, mạng, collector và storage |

Đừng kết luận sampling chỉ vì trace không xuất hiện. Nếu sampling được cấu hình ở SDK, một trace không được chọn có thể không bao giờ đến Jaeger. Ngược lại, nếu trace đã được chọn nhưng export thất bại, đó là vấn đề truyền dữ liệu cần điều tra.

## 5. Những điểm có thể làm span bị mất

Dữ liệu truy vết đi qua nhiều thành phần. Một lỗi ở bất kỳ đoạn nào cũng có thể khiến Jaeger chỉ nhận được một phần trace.

### Trong ứng dụng và OpenTelemetry SDK

- Instrumentation không bao phủ thao tác hoặc đường đi của request.
- Sampler loại trace theo chính sách.
- Span processor hoặc exporter có hàng đợi giới hạn; khi ứng dụng quá tải, hàng đợi có thể đầy.
- Ứng dụng kết thúc đột ngột trước khi dữ liệu trong hàng đợi được export.
- Exporter không kết nối được endpoint OTLP, timeout hoặc gặp lỗi xác thực/TLS.
- Cấu hình endpoint, giao thức hoặc encoding không khớp với receiver.

### Trên đường truyền và tại collector

- Mạng gián đoạn, DNS sai, proxy hoặc firewall chặn kết nối.
- Receiver từ chối dữ liệu do giới hạn kích thước, số kết nối hoặc tải.
- Collector thiếu CPU/bộ nhớ, bị restart hoặc bị giới hạn tài nguyên.
- Processor lọc hoặc loại span theo cấu hình.
- Queue của exporter đầy, retry hết hạn hoặc exporter không gửi được đến backend.
- Tail-sampling processor nhận thiếu span, định tuyến sai hoặc hết giới hạn bộ nhớ.

### Tại storage và truy vấn

- Backend không sẵn sàng, từ chối ghi hoặc hết dung lượng.
- Chỉ mục chưa cập nhật hoặc dữ liệu chưa thể truy vấn ngay sau ingest.
- Retention đã xóa trace cũ.
- Query Service kết nối nhầm backend, dùng sai cửa sổ thời gian hoặc có bộ lọc loại kết quả.
- Người vận hành có trace ID nhưng đang tìm trong môi trường, cluster hoặc storage khác.

Jaeger UI chỉ có thể hiển thị những gì Query Service đọc được từ storage. Kết quả rỗng không tự chứng minh rằng ứng dụng không phát sinh request; cần lần theo trạng thái từ SDK đến backend.

## 6. Chẩn đoán trace bị tách hoặc thiếu span trong Jaeger v2

### Bước 1: xác nhận trace ID ở từng chặng

Chọn một request có thể tái hiện. Ghi nhận trace ID ở log của dịch vụ đầu vào và các dịch vụ được gọi. Nếu dịch vụ đầu vào và dịch vụ phía sau có trace ID khác nhau, kiểm tra header `traceparent`, middleware inject/extract và context trong tác vụ bất đồng bộ.

Nếu không có trace ID trong log, tìm theo service, operation, time range và thuộc tính phù hợp. Khi tìm được trace, so sánh trace ID và parent span ID của các span để xem quan hệ bị đứt ở đâu.

### Bước 2: xác nhận span có được tạo và export

Kiểm tra instrumentation ở đoạn code liên quan, sampler của SDK và cấu hình span processor/exporter. Xác minh endpoint OTLP, giao thức gRPC hoặc HTTP, TLS/xác thực và lỗi export. Nếu có thể, dùng một request kiểm thử được chọn sampling rõ ràng trong môi trường phù hợp để xác nhận đường truyền.

Không bật sampling 100% trên hệ thống tải lớn chỉ để thử trong thời gian dài. Hãy dùng một môi trường kiểm thử hoặc một phạm vi request giới hạn, sau đó khôi phục chính sách vận hành.

### Bước 3: kiểm tra pipeline collector

Với pipeline Jaeger v2, kiểm tra receiver OTLP đã nhận dữ liệu chưa, các processor có lọc hoặc sampling không, và exporter/storage có ghi thành công không. Đọc log collector tại cùng thời điểm request phát sinh. Nếu dùng tail sampling, kiểm tra định tuyến theo trace ID, thời gian chờ quyết định và các giới hạn trace đang giữ.

Các tên metric collector thường hữu ích gồm:

| Metric thường gặp | Ý nghĩa điều tra |
|---|---|
| `otelcol_receiver_accepted_spans` | Số span receiver chấp nhận |
| `otelcol_receiver_refused_spans` | Số span receiver từ chối |
| `otelcol_processor_dropped_spans` | Số span bị processor loại bỏ, nếu processor phát metric này |
| `otelcol_exporter_sent_spans` | Số span exporter gửi thành công theo cách metric của exporter định nghĩa |
| `otelcol_exporter_send_failed_spans` | Số span gửi thất bại |

Tên, nhãn và mức độ sẵn có của metric có thể khác theo phiên bản Collector, bản phân phối và cấu hình telemetry. Hãy kiểm tra danh sách metric thực tế của Jaeger v2 đang chạy, đồng thời so sánh chênh lệch bộ đếm trong cùng khoảng thời gian. Một metric tăng không nhất thiết chứng minh span cụ thể nào bị mất; cần ghép với log, trace ID và số liệu từng pipeline khi có.

### Bước 4: xác nhận storage và truy vấn

Kiểm tra lỗi exporter, backend, dung lượng, quyền ghi, index và retention. Xác nhận Query Service đang dùng đúng storage và truy vấn với khoảng thời gian đủ rộng, đúng service và không áp dụng bộ lọc duration/tag quá chặt. Nếu backend vừa nhận dữ liệu, chờ độ trễ ingest/index theo đặc tính triển khai rồi tìm lại.

### Bước 5: so sánh các span cùng trace

Nếu đã tìm thấy trace nhưng thiếu một nhánh, kiểm tra span cha có tồn tại không, span con có cùng trace ID không và parent span ID có trỏ tới span đã lưu không. Span con có thể vẫn tồn tại dù span cha bị mất; ngược lại, một span cha có thể xuất hiện mà không có các span con do sampling hoặc lỗi export. Dùng timestamp và log để xác định chặng nào không có dữ liệu.

## 7. Ví dụ: một trace bị tách tại ranh giới HTTP

Giả sử luồng request là:

```text
Client -> API Gateway -> Order Service -> Inventory Service
```

Gateway tạo span với trace ID `4bf92f3577b34da6a3ce929d0e0e4736`. Gateway chuyển tiếp request đến Order Service cùng header `traceparent`. Order Service tiếp tục cùng trace ID và tạo span con. Nhưng middleware ở Order Service không inject header khi gọi Inventory Service. Inventory Service không nhận được context nên tạo một trace mới.

Kết quả trong Jaeger có thể là:

```text
Trace A: Gateway
  └── Order Service

Trace B: Inventory Service
```

Người vận hành nhìn thấy hai trace thay vì một trace xuyên suốt. Nếu chỉ tìm theo trace ID của Gateway, trace B sẽ không xuất hiện. Cách khắc phục là cấu hình propagator và middleware HTTP ở Order Service, xác minh header được inject và extract ở hai đầu, rồi gửi lại request kiểm thử. Không cần thay đổi trace ID bằng tay.

## 8. Ví dụ: phân biệt sampling với exporter thất bại

Một dịch vụ xử lý 1.000 request trong một khoảng thời gian. SDK được cấu hình head sampling với tỷ lệ 10%. Về nguyên tắc, chỉ một phần trace được chọn để ghi và export; tỷ lệ quan sát thực tế có thể dao động quanh mục tiêu theo cách sampler hoạt động và mẫu lưu lượng. Những trace không được chọn không phải là lỗi export.

Trong một đợt tải khác, sampler vẫn giữ nguyên tỷ lệ nhưng exporter gặp timeout và hàng đợi bị đầy. Khi đó, số trace thực tế đến Jaeger có thể thấp hơn số trace được chọn. Cần kiểm tra lỗi exporter, queue và metric send failure để nhận biết sự cố truyền dữ liệu. Tăng sampling rate không giải quyết được queue hoặc backend đang quá tải; nó có thể làm áp lực nặng hơn.

Khi đánh giá mức đầy đủ, hãy so sánh các đại lượng có cùng phạm vi và thời điểm: số span được tạo/được chọn ở SDK nếu có thể đo, số span receiver chấp nhận, số span processor loại, số span exporter gửi thành công và dữ liệu có thể truy vấn. Không so sánh trực tiếp các bộ đếm khác đơn vị, khác nhãn hoặc khác pipeline rồi kết luận có một tỷ lệ mất chính xác.

## 9. Thực hành vận hành để giảm khoảng trống quan sát

- Chuẩn hóa OpenTelemetry SDK, propagator và cách instrument giữa các dịch vụ.
- Bảo đảm HTTP middleware và message consumer tiếp tục trace context qua ranh giới đồng bộ và bất đồng bộ.
- Ghi trace ID và span ID vào log có cấu trúc; không ghi dữ liệu nhạy cảm không cần thiết vào span attributes hoặc baggage.
- Chọn sampling dựa trên lưu lượng, yêu cầu điều tra và ngân sách storage; ghi lại nơi quyết định sampling được thực hiện.
- Nếu dùng tail sampling, định tuyến tất cả span của cùng trace đến cùng processor và đặt giới hạn bộ nhớ, thời gian chờ theo tải thực tế.
- Theo dõi lỗi export, queue, receiver refused, processor dropped và exporter send failure ở SDK/collector/backend.
- Kiểm tra sức khỏe storage, dung lượng và retention; bảo đảm Query Service truy vấn đúng backend.
- Thực hiện request kiểm thử định kỳ qua nhiều dịch vụ và cả đường đi bất đồng bộ để xác minh trace ID, parent-child và span dự kiến.
- Khi thay đổi cấu hình collector hoặc sampling, quan sát số liệu trước và sau thay đổi để phát hiện phần dữ liệu bị giảm ngoài dự kiến.

## 10. Những giới hạn cần nhớ

Trace là dữ liệu quan sát được, không phải bản ghi đầy đủ tuyệt đối của mọi hoạt động trong hệ thống. Trace ID giúp nhóm các span khi context được truyền đúng; nó không thể nối các span có context bị mất nếu không còn thông tin liên kết. Sampling chủ động giảm dữ liệu theo chính sách; tail sampling chỉ quyết định trên span đã đến collector. Mất span do lỗi SDK, mạng, collector hoặc storage cần được điều tra tại đúng chặng gây thất thoát.

Khi một trace không đầy đủ, hãy xác định trước trace ID có được giữ xuyên dịch vụ hay không, sau đó xác minh sampling policy, rồi lần theo số liệu nhận, xử lý và export đến storage. Cách tiếp cận này giúp phân biệt giới hạn quan sát có chủ đích với sự cố làm mất dữ liệu trong pipeline Jaeger v2, đồng thời tránh kết luận sai về nguyên nhân của lỗi hoặc độ trễ ứng dụng.
