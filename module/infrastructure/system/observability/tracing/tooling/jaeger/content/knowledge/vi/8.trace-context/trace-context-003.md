# Định dạng truyền ngữ cảnh Jaeger cũ và giai đoạn chuyển đổi

Trong hệ thống phân tán, một trace chỉ giữ được quan hệ xuyên dịch vụ khi mỗi thành phần truyền tiếp đúng ngữ cảnh truy vết của request. Ngữ cảnh này thường được mang trong HTTP header hoặc metadata của RPC, gồm trace ID, span ID hiện tại và cờ điều khiển. Các hệ thống dùng Jaeger client cũ có thể truyền ngữ cảnh bằng header riêng `uber-trace-id`; những hệ thống khác dùng B3 hoặc W3C Trace Context. Khi chuyển sang OpenTelemetry và Jaeger v2, cần nhận diện các định dạng đang tồn tại, cấu hình propagator tương thích và chuyển đổi theo từng giai đoạn để không làm đứt trace giữa các dịch vụ.

Jaeger v2 tiếp nhận span qua OTLP, nhưng OTLP là giao thức export telemetry từ SDK hoặc Collector tới backend. Nó không thay thế cơ chế propagation giữa ứng dụng với ứng dụng. Một request có thể mang `traceparent` từ dịch vụ A sang B, sau đó B tạo span con và export span qua OTLP tới Jaeger v2. Vì vậy, chuyển backend sang Jaeger v2 chưa tự động chuyển đổi header propagation của toàn bộ ứng dụng. Cần xử lý riêng lớp truyền ngữ cảnh ở các SDK, agent, framework và proxy.

## 1. Ngữ cảnh truy vết được truyền ở đâu?

Khi một dịch vụ nhận request có trace context, instrumentation đọc context từ header hoặc metadata, tạo span server gắn với trace đang có, rồi inject context mới vào request gọi dịch vụ tiếp theo. Mỗi lần inject thường sử dụng span ID của span hiện tại làm parent ID ở phía nhận. Nhờ đó, Jaeger có thể dựng cây span và thể hiện quan hệ giữa các dịch vụ.

Luồng điển hình:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Service A
    participant B as Service B
    participant J as Jaeger v2
    C->>A: Request không có trace context
    A->>A: Tạo trace và server span
    A->>B: Request kèm trace context
    B->>B: Extract context, tạo span con
    B->>J: Export span qua OTLP
    A->>J: Export span qua OTLP
```

Có hai hoạt động cần phân biệt:

- **Extract:** đọc header hoặc metadata từ request đến, xác định trace và span cha để tạo context trong tiến trình hiện tại.
- **Inject:** ghi context hiện tại vào request đi ra để dịch vụ kế tiếp tiếp tục trace.

Các SDK gọi cơ chế này là propagator. Propagator biết cách đọc và ghi một định dạng cụ thể, chẳng hạn Jaeger, B3 hoặc W3C Trace Context. Instrumentation của HTTP client/server thường gọi propagator tự động; nếu ứng dụng dùng giao thức nội bộ hoặc message broker, cần bảo đảm context được truyền qua carrier phù hợp.

Collector nhận span đã được SDK tạo và export. Collector không tự động đọc `uber-trace-id` từ request HTTP nghiệp vụ để tạo quan hệ cha-con cho ứng dụng. Việc nối trace qua các dịch vụ diễn ra tại thời điểm instrumentation extract và inject context. Do đó, khi trace bị tách thành nhiều trace ID, hãy kiểm tra propagator ở hai đầu request trước khi kiểm tra Jaeger storage.

## 2. Định dạng Jaeger cũ: uber-trace-id

Jaeger client libraries truyền ngữ cảnh qua HTTP header có tên `uber-trace-id`. Giá trị header có cấu trúc:

```text
uber-trace-id: {trace-id}:{span-id}:{parent-span-id}:{flags}
```

Các trường được phân tách bằng dấu hai chấm:

| Trường | Ý nghĩa | Đặc điểm |
|---|---|---|
| `trace-id` | Định danh trace hiện tại | Có thể là 64-bit hoặc 128-bit theo dạng hex, tùy client và cấu hình |
| `span-id` | Định danh span hiện tại | Thường là 64-bit dạng hex |
| `parent-span-id` | Định danh span cha | Có thể bằng 0 khi span là root theo biểu diễn của client |
| `flags` | Cờ trạng thái của trace | Biểu diễn dạng hex; chứa thông tin như sampled và debug theo quy ước Jaeger |

Ví dụ minh họa:

```text
uber-trace-id: 463ac35c9f6413ad:a2fb4a1d1a96d312:0000000000000000:1
```

Trace ID và span ID là các giá trị hex, không phải chuỗi tùy ý. Cờ sampled thường được biểu diễn trong bit thấp; ý nghĩa cụ thể của flags cần được diễn giải theo phiên bản client và implementation. Không tự sửa flags hoặc chuyển chúng thành boolean bằng cách so sánh toàn bộ byte với một giá trị cố định nếu không kiểm tra bit tương ứng.

Jaeger client cũ có thể sử dụng trace ID 64-bit hoặc 128-bit. Một số hệ thống lưu trace ID dưới dạng 16 ký tự hex, trong khi hệ thống khác dùng 32 ký tự. Khi chuyển đổi sang W3C Trace Context, cần biểu diễn trace ID thành đúng 32 ký tự hex (16 bytes); nếu nguồn chỉ có 64-bit, bridge có thể zero-extend theo quy tắc tương thích đã chọn. Tất cả dịch vụ trong cùng hành trình phải tạo ra cùng một biểu diễn trace ID logic sau chuyển đổi.

Header `uber-trace-id` thuộc định dạng Jaeger cũ. Nó không phải header OTLP và không phải tên header W3C. Nếu một proxy chỉ cho phép một danh sách header cụ thể, cần cho phép header này trong giai đoạn các dịch vụ còn dùng Jaeger client. Khi mọi dịch vụ đã chuyển sang propagator mới, có thể ngừng truyền header cũ sau khi xác nhận không còn consumer phụ thuộc.

## 3. Định dạng B3 single và multi

B3 được sử dụng rộng rãi trong hệ sinh thái tracing, đặc biệt ở các hệ thống từng dùng Zipkin hoặc service mesh có hỗ trợ B3. B3 có hai cách biểu diễn: single-header và multi-header.

### B3 single-header

Dạng single-header dùng header `b3` với các trường phân tách bằng dấu gạch ngang:

```text
b3: {traceId}-{spanId}-{samplingState}-{parentSpanId}
```

Ví dụ minh họa:

```text
b3: 463ac35c9f6413ad-a2fb4a1d1a96d312-1
```

Các trường cuối có thể vắng mặt theo quy tắc B3. Sampling state có thể biểu diễn sampled, not-sampled hoặc debug theo quy ước B3. Khi parse header, không giả định mọi request đều có đủ bốn thành phần.

### B3 multi-header

Dạng multi-header tách các trường thành nhiều HTTP header:

| Header | Ý nghĩa |
|---|---|
| `X-B3-TraceId` | Trace ID |
| `X-B3-SpanId` | Span ID hiện tại |
| `X-B3-ParentSpanId` | Span ID cha, nếu có |
| `X-B3-Sampled` | Trạng thái sampling |
| `X-B3-Flags` | Cờ debug theo quy ước B3 |

Ví dụ:

```http
X-B3-TraceId: 463ac35c9f6413ad
X-B3-SpanId: a2fb4a1d1a96d312
X-B3-Sampled: 1
```

Không nên gửi đồng thời B3 single và multi với các giá trị mâu thuẫn. Nếu hệ thống hỗ trợ cả hai, cần xác định thứ tự ưu tiên và hành vi khi header thiếu hoặc không hợp lệ. Một số thư viện có quy tắc ưu tiên riêng; hãy kiểm tra phiên bản propagator và thống nhất cấu hình ở các dịch vụ.

B3 và Jaeger `uber-trace-id` có thể cùng mang trace ID, span ID và thông tin sampling, nhưng cấu trúc, quy tắc mã hóa và cách biểu diễn flags khác nhau. Không thể đổi tên header `uber-trace-id` thành `b3` rồi mong giá trị được hiểu đúng. Cần dùng propagator hoặc bridge thực hiện chuyển đổi trường và định dạng.

## 4. W3C Trace Context: traceparent và tracestate

W3C Trace Context là định dạng chuẩn hóa để truyền trace context giữa các dịch vụ qua HTTP. Header chính là `traceparent`, có cấu trúc:

```text
traceparent: {version}-{trace-id}-{parent-id}-{trace-flags}
```

Với phiên bản hiện hành phổ biến `00`, cấu trúc có độ dài cố định:

| Trường | Độ dài | Ý nghĩa |
|---|---:|---|
| version | 2 ký tự hex | Phiên bản định dạng |
| trace-id | 32 ký tự hex | Trace ID 128-bit |
| parent-id | 16 ký tự hex | Span ID của caller |
| trace-flags | 2 ký tự hex | Các cờ, trong đó bit sampled nằm ở bit thấp |

Ví dụ:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
```

Trace ID và parent ID không được là toàn số 0. `traceparent` mang context tối thiểu cần thiết để nối trace; `tracestate` là header tùy chọn chứa thông tin bổ sung theo định dạng key-value của các vendor. Không được dùng `tracestate` thay cho `traceparent`: nếu không có traceparent hợp lệ, các thành phần OpenTelemetry thường không thể xác định trace cha chỉ từ tracestate.

W3C Trace Context có quy tắc versioning và validation riêng. Nếu header sai độ dài, ký tự hex không hợp lệ hoặc chứa ID bằng 0, propagator có thể bỏ qua context và bắt đầu trace mới. Vì vậy, khi debug trace bị tách, cần kiểm tra header thực tế tại từng hop thay vì chỉ nhìn thấy header có tồn tại hay không.

Sampling flag trong `traceparent` là bitfield. Bit sampled cho biết quyết định sampling được truyền theo trace context; nó không phải toàn bộ chính sách sampling và không thay thế sampler ở SDK hoặc Collector. Các vendor có thể lưu thông tin bổ sung trong `tracestate`, nhưng không nên tự tạo key vendor nếu chưa tuân thủ quy tắc W3C và chính sách tương ứng.

## 5. So sánh các định dạng và quan hệ tương thích

| Tiêu chí | Jaeger `uber-trace-id` | B3 | W3C Trace Context |
|---|---|---|---|
| Header chính | `uber-trace-id` | `b3` hoặc `X-B3-*` | `traceparent`, tùy chọn `tracestate` |
| Trace ID | 64-bit hoặc 128-bit theo client | 64-bit hoặc 128-bit | 128-bit |
| Span ID | 64-bit | 64-bit | 64-bit |
| Sampling | Jaeger flags | Sampling state / debug flags | Trace flags |
| Vendor state | Theo định dạng Jaeger và client | Theo B3 | `tracestate` chuẩn hóa |
| Phạm vi | Hệ thống Jaeger cũ | Nhiều tracing ecosystem | Chuẩn liên vận giữa các hệ thống |
| Cách chuyển đổi | Cần Jaeger propagator hoặc bridge | Cần B3 propagator hoặc bridge | Propagator W3C trong OpenTelemetry |

Các định dạng có cùng mục tiêu nhưng không đồng nhất về biểu diễn. Việc chuyển đổi phải bảo toàn tối thiểu trace ID, span ID cha hiện tại và quyết định sampling theo chính sách đã thống nhất. Nếu nguồn có trace ID 64-bit, đích W3C cần 128-bit; quy tắc mở rộng phải nhất quán trên mọi dịch vụ để các span không bị tách trace.

Không phải mọi thông tin vendor-specific đều có ánh xạ một-một. Ví dụ, flags riêng của Jaeger có thể mang ngữ nghĩa không được biểu diễn đầy đủ trong trace flags W3C. Bridge phải xác định trường nào được giữ, trường nào chuyển vào vendor state nếu phù hợp và trường nào không thể chuyển. Không được âm thầm biến debug flag thành sampled flag hoặc ngược lại nếu điều đó làm thay đổi chính sách thu thập dữ liệu.

## 6. Cấu hình propagator trong giai đoạn chuyển đổi

Trong OpenTelemetry, propagator quyết định định dạng được extract từ request đến và inject vào request đi. Nhiều SDK hỗ trợ cấu hình propagator qua biến môi trường `OTEL_PROPAGATORS`, nhưng danh sách giá trị được hỗ trợ có thể khác theo ngôn ngữ, SDK và phiên bản instrumentation.

Ví dụ cấu hình W3C Trace Context và Baggage trong một môi trường OpenTelemetry:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Nếu hệ thống còn dịch vụ chỉ hiểu B3, có thể cần bật thêm B3 propagator khi SDK hỗ trợ:

```bash
OTEL_PROPAGATORS=tracecontext,baggage,b3
```

Một số implementation hỗ trợ riêng B3 multi-header hoặc Jaeger propagation qua module mở rộng. Không giả định tên propagator `jaeger`, `b3multi` hoặc khả năng composite đều có trong mọi SDK. Hãy kiểm tra tài liệu và danh sách propagator của đúng phiên bản Java Agent, SDK hoặc framework đang chạy. Nếu không có Jaeger propagator trong SDK, cần bridge tương thích ở lớp ứng dụng hoặc proxy có hiểu định dạng; chỉ thêm tên không được hỗ trợ vào biến môi trường không tạo ra khả năng tương thích.

Có hai chiến lược phổ biến:

- **Extract nhiều định dạng, inject một định dạng chuẩn:** dịch vụ nhận được context từ Jaeger, B3 hoặc W3C nhưng khi gọi dịch vụ tiếp theo chỉ phát W3C. Cách này phù hợp cho quá trình chuyển đổi dần, nếu SDK hỗ trợ composite extraction và có quy tắc ưu tiên rõ ràng.
- **Extract và inject cùng nhiều định dạng trong giai đoạn tương thích:** dùng khi downstream cũ chưa thể nhận W3C. Cần tránh tạo các header có giá trị mâu thuẫn, đồng thời phải xác định cách dịch vụ chọn context nếu nhận nhiều header.

Mục tiêu cuối cùng nên là một định dạng chung, thường là W3C Trace Context cho các dịch vụ OpenTelemetry mới. Duy trì nhiều định dạng lâu dài làm tăng độ phức tạp, khó debug và dễ tạo trace phân mảnh nếu mỗi dịch vụ chọn một header khác nhau.

## 7. Lộ trình chuyển từ Jaeger client sang OpenTelemetry

Không nên chuyển tất cả dịch vụ cùng lúc nếu hệ thống có nhiều nhóm, ngôn ngữ và phiên bản ứng dụng. Một lộ trình theo giai đoạn giúp duy trì trace liên tục và có thể rollback.

### Giai đoạn 1: kiểm kê định dạng hiện tại

Thu thập danh sách dịch vụ, thư viện tracing, phiên bản client, header propagation và transport đang dùng. Kiểm tra cả HTTP, gRPC, message queue và các luồng bất đồng bộ. Một dịch vụ có thể dùng `uber-trace-id` cho HTTP nhưng dùng B3 ở lớp ingress hoặc service mesh.

Ghi nhận nơi tạo root span, nơi extract context và nơi inject context. Xác định proxy có xóa, ghi đè hoặc chuẩn hóa header không. Nếu không biết ranh giới nào đang dùng định dạng cũ, việc thay SDK có thể khiến trace bị đứt mà không có dấu hiệu rõ ràng trong log ứng dụng.

### Giai đoạn 2: thiết lập OpenTelemetry và Jaeger v2

Triển khai Jaeger v2 với receiver OTLP và storage pipeline hoạt động. Cấu hình một ứng dụng thử nghiệm dùng OpenTelemetry SDK hoặc Java Agent gửi OTLP tới Jaeger v2. Xác minh trace được lưu và truy vấn trên UI.

Ở giai đoạn này, chọn W3C Trace Context làm định dạng đích cho các ứng dụng mới. Kiểm tra Resource attributes như `service.name`, `service.version` và `deployment.environment.name` để phân biệt trace từ phiên bản cũ và mới.

### Giai đoạn 3: bật khả năng tương thích ở ranh giới

Cấu hình dịch vụ hoặc gateway có thể extract định dạng cũ và W3C trong giai đoạn chuyển đổi. Khi request đi vào từ một client cũ, bridge đọc `uber-trace-id` hoặc B3, chuyển thành context nội bộ, rồi inject W3C khi gọi dịch vụ mới. Chiều ngược lại chỉ cần phát header cũ nếu downstream chưa hiểu W3C.

Phải xác định rõ thứ tự ưu tiên khi request có nhiều định dạng cùng lúc. Nếu `traceparent` và `uber-trace-id` chứa trace ID khác nhau, không nên tự chọn ngẫu nhiên. Ghi nhận tình huống không nhất quán, áp dụng quy tắc ưu tiên được công bố và tránh nối hai context thành một trace giả.

### Giai đoạn 4: chuyển từng dịch vụ

Chuyển từng nhóm dịch vụ sang OpenTelemetry SDK hoặc agent. Với mỗi dịch vụ, xác minh:

- Extract được context từ upstream cũ và mới trong phạm vi tương thích đã thiết kế.
- Inject đúng định dạng mà downstream cần.
- Trace ID không đổi qua ranh giới chuyển đổi.
- Span ID và parent relationship được tạo mới đúng cách.
- Sampling không bị nâng hoặc hạ ngoài chính sách.
- Trace được export qua OTLP và xuất hiện trong Jaeger v2.

Triển khai theo nhóm nhỏ, theo dõi tỷ lệ trace có đủ span xuyên dịch vụ và rollback nếu propagation bị đứt. Không chỉ kiểm tra một span riêng lẻ; cần thực hiện một request đi qua ít nhất hai hoặc ba dịch vụ để xác minh quan hệ cha-con.

### Giai đoạn 5: loại bỏ header cũ

Khi không còn downstream phụ thuộc `uber-trace-id` hoặc B3, ngừng inject các header cũ. Tiếp tục theo dõi log gateway và metric để phát hiện client còn gửi định dạng cũ. Chỉ xóa bridge sau khi đã xác nhận không còn dịch vụ, job nền, consumer và proxy phụ thuộc.

Sau khi cutover, giữ tài liệu quy ước W3C và kiểm thử propagation như một phần của kiểm thử tích hợp. Nếu cần hỗ trợ một hệ thống bên ngoài còn dùng định dạng cũ, đặt bridge tại ranh giới tích hợp thay vì buộc toàn bộ mạng nội bộ tiếp tục phát nhiều định dạng.

## 8. Những lưu ý khi chuyển trace ID và sampling

Trace ID phải được giữ nguyên logic khi chuyển định dạng. Nếu Jaeger client cũ dùng trace ID 64-bit, bridge cần ánh xạ sang W3C 128-bit theo quy tắc nhất quán, ví dụ zero-extend phần 64-bit vào trường 128-bit. Không để mỗi dịch vụ tự chọn cách padding hoặc đổi byte order khác nhau. Trace ID W3C được biểu diễn bằng 32 ký tự hex, không phải Base64.

Span ID hiện tại trong header propagation đại diện cho span cha mà dịch vụ nhận sẽ liên kết tới. Khi service B nhận context từ A, B tạo span mới có span ID riêng và parent ID trỏ tới span của A. Không sao chép span ID của A làm span ID của B; điều đó gây trùng định danh và phá cấu trúc trace.

Sampling cũng cần được chuyển đổi có chủ đích. Jaeger flags, B3 sampling state và W3C trace flags có biểu diễn khác nhau. Hãy xác định cách ánh xạ sampled/not-sampled, debug và các trạng thái đặc biệt. Không giả định mọi bit trong flags cũ tương đương bit sampled của W3C. Nếu chính sách có tail sampling, cần bảo đảm việc propagation không làm mất trace ID và gateway nhận đủ span để đưa ra quyết định.

`tracestate` có thể mang thông tin vendor-specific, nhưng không phải nơi tùy tiện nhét toàn bộ Jaeger flags. Chỉ giữ thông tin có định nghĩa rõ và tuân thủ giới hạn, cú pháp W3C. Nếu không có ánh xạ an toàn, ghi nhận rằng metadata vendor-specific không được bảo toàn và đánh giá ảnh hưởng trước khi cutover.

## 9. Kiểm tra propagation qua HTTP và message queue

Một kiểm thử tích hợp nên tạo request từ dịch vụ đầu tiên, gọi qua một dịch vụ downstream và xác minh tất cả span có cùng trace ID trong Jaeger. Có thể kiểm tra header tại ranh giới bằng log debug đã loại bỏ dữ liệu nhạy cảm, hoặc bằng test instrumentation chuyên biệt.

Với HTTP, kiểm tra:

1. Request đầu vào có header nào: `uber-trace-id`, B3 hay `traceparent`.
2. Server instrumentation extract đúng context và tạo span server.
3. HTTP client inject context theo định dạng đã chọn.
4. Proxy/ingress giữ nguyên header cần thiết.
5. Dịch vụ downstream extract đúng trace ID và parent ID.
6. Cả hai dịch vụ export span qua OTLP tới Jaeger v2.

Với message queue, propagation không nhất thiết dùng HTTP header. Context thường được inject vào message metadata hoặc carrier của messaging framework. Producer phải ghi context vào message; consumer extract trước khi tạo span xử lý. Nếu message được batch hoặc một consumer xử lý nhiều message, có thể cần span links thay vì một parent duy nhất. Hãy dùng instrumentation của messaging hoặc API propagation tương ứng, không tự chuyển các trường HTTP header vào payload nghiệp vụ một cách thiếu kiểm soát.

Khi qua các job nền hoặc scheduler, trace context có thể cần được lưu trong metadata của job để tiếp tục khi worker thực thi. Cần phân biệt tiếp tục trace hiện tại với tạo trace mới có link tới trace nguồn. Lựa chọn phụ thuộc mô hình nghiệp vụ và quan hệ nhân quả giữa công việc.

## 10. Chẩn đoán trace bị phân mảnh khi chuyển đổi

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Mỗi dịch vụ xuất hiện một trace riêng | Propagator upstream và downstream không cùng định dạng hoặc extract thất bại | Kiểm tra header tại ranh giới và log propagator |
| Dịch vụ cũ không nối được với dịch vụ mới | Downstream chỉ đọc `uber-trace-id` hoặc B3, trong khi upstream chỉ inject W3C | Bật bridge hoặc cấu hình propagator tương thích |
| Trace ID thay đổi tại một hop | Mapping 64-bit/128-bit không nhất quán hoặc context bị tạo mới | So sánh trace ID trước/sau chuyển đổi và kiểm tra ID padding/byte order |
| Span cha-con không đúng | Nhầm span ID hiện tại với parent ID hoặc dùng sai carrier | Kiểm tra span ID được inject và parent ID được extract |
| Trace bị sample khác kỳ vọng | Flags Jaeger/B3 được ánh xạ sai sang W3C trace flags | Kiểm tra quy tắc sampling và sampler ở SDK |
| Có cả traceparent và uber-trace-id nhưng không thống nhất | Hai header được tạo từ context khác nhau hoặc proxy ghi đè | Quy định precedence, ghi nhận conflict và loại bỏ header mâu thuẫn |
| HTTP trace nối được nhưng message trace bị đứt | Context không được inject vào message metadata | Kiểm tra producer/consumer instrumentation và carrier |
| Header không tới dịch vụ đích | Ingress, proxy hoặc service mesh lọc header | Kiểm tra allowlist, rewrite và chính sách truyền header |

Để khoanh vùng, chọn một request có trace ID biết trước và quan sát tại từng hop. So sánh header đầu vào với context được extract, sau đó kiểm tra header đầu ra. Nếu trace ID đã thay đổi trước khi export OTLP, lỗi nằm ở propagation hoặc instrumentation. Nếu trace ID và quan hệ span đúng nhưng Jaeger không có dữ liệu, tiếp tục kiểm tra exporter OTLP, Collector pipeline, sampling và storage.

Không log toàn bộ header nếu request có chứa token hoặc thông tin xác thực. Khi ghi log propagation, chỉ giữ các trường trace cần thiết và tuân thủ chính sách dữ liệu. Tránh để header trace do client không tin cậy tự quyết định tenant hoặc quyền truy cập; trace context phục vụ tương quan telemetry, không phải cơ chế xác thực.

## 11. Checklist chuyển đổi an toàn

- Kiểm kê mọi định dạng đang được dùng: Jaeger `uber-trace-id`, B3 single/multi và W3C Trace Context.
- Xác định propagator và phiên bản thư viện ở từng dịch vụ, proxy và message consumer.
- Chọn W3C Trace Context làm định dạng chung cho dịch vụ OpenTelemetry mới.
- Thiết lập khả năng extract định dạng cũ trong giai đoạn chuyển tiếp nếu SDK hoặc bridge hỗ trợ.
- Thống nhất quy tắc ưu tiên khi request chứa nhiều header propagation.
- Bảo toàn trace ID, tạo span ID mới cho mỗi span và giữ đúng parent relationship.
- Ánh xạ sampling flags có chủ đích; không đồng nhất debug flag với sampled flag.
- Kiểm thử HTTP, gRPC và message queue xuyên nhiều dịch vụ.
- Xác minh trace được export qua OTLP, lưu trong Jaeger v2 và hiển thị đầy đủ trên UI.
- Chỉ ngừng phát header cũ khi không còn downstream phụ thuộc.
- Gỡ bridge sau khi metric và log xác nhận không còn traffic dùng định dạng cũ.

Jaeger v2 tiếp nhận trace qua OTLP, còn việc nối span giữa các dịch vụ phụ thuộc propagator ở ứng dụng và các thành phần trung gian. Hiểu `uber-trace-id`, B3 và W3C Trace Context giúp duy trì tương quan trong giai đoạn chuyển từ Jaeger client cũ sang OpenTelemetry. Một kế hoạch chuyển đổi có kiểm thử tại từng ranh giới sẽ giữ trace ID và quan hệ cha-con nhất quán, giảm nguy cơ phân mảnh trace và giúp Jaeger tiếp tục cung cấp bức tranh đầy đủ về request xuyên dịch vụ.
