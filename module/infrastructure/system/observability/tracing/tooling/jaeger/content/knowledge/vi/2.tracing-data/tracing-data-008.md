# Span link và mô hình đồ thị ngoài quan hệ cha con

## Mục tiêu

Trong một hệ thống phân tán, quan hệ cha con mô tả tốt các lời gọi lồng nhau: một request gọi service khác, service đó truy vấn cơ sở dữ liệu rồi trả kết quả. Tuy nhiên, nhiều quy trình không có một chuỗi gọi duy nhất. Một consumer có thể xử lý một lô thông điệp do nhiều producer tạo ra; một bước tổng hợp có thể chờ nhiều tác vụ độc lập; một công việc nền có thể chạy sau khi request ban đầu đã kết thúc.

OpenTelemetry dùng **span link** để ghi lại quan hệ nhân quả trong những tình huống đó. Jaeger v2 nhận dữ liệu OpenTelemetry qua OTLP và biểu diễn trace như một đồ thị có hướng không chu trình (DAG), có thể bao gồm các liên kết giữa span ngoài cấu trúc cây cha con. Bài này giải thích mô hình, cách tạo link, cách đọc chúng trong Jaeger và cách điều tra khi link bị thiếu.

Sau bài học, bạn có thể:

- Phân biệt `ParentSpanId` với một span link.
- Chọn quan hệ phù hợp cho xử lý bất đồng bộ, batch, fan-out và fan-in.
- Truyền `SpanContext` qua message header và tạo link bằng OpenTelemetry SDK.
- Lần theo các liên kết trong Jaeger v2 và xác định nguyên nhân khi trace graph không đầy đủ.

## Vì sao cây cha con chưa đủ?

Một span có tối đa một parent. Span con kế thừa `TraceId` của parent và lưu `SpanId` của parent trong `ParentSpanId`. Quan hệ này thể hiện operation trực tiếp tạo ra operation tiếp theo. Vì vậy, các cạnh cha con hình thành cây trong một trace.

Mô hình cây trở nên gượng ép khi một operation phụ thuộc vào nhiều nguồn độc lập. Giả sử consumer lấy ba message từ một queue rồi xử lý chung trong một transaction. Mỗi message có thể được tạo trong một trace khác nhau. Chọn một producer làm parent sẽ làm mất quan hệ với hai producer còn lại; tạo ba span con cũng không đúng vì chỉ có một operation xử lý batch. Một span link cho phép consumer tham chiếu cả ba ngữ cảnh nguồn mà không giả vờ rằng chúng có cùng một parent.

## Hai loại quan hệ trong trace

| Đặc điểm | Parent-child | Span link |
|---|---|---|
| Số quan hệ trực tiếp | Một span có tối đa một parent | Một span có thể có không, một hoặc nhiều link |
| Trace ID | Span con dùng cùng `TraceId` với parent | Span được link có thể ở cùng hoặc khác trace |
| Ý nghĩa | Operation trực tiếp khởi tạo operation con | Quan hệ nhân quả hoặc tương quan bổ sung |
| Ảnh hưởng tới membership | Xác định span con thuộc trace của parent | Không thay đổi trace membership |
| Metadata quan hệ | `ParentSpanId` | `SpanContext` đích và attributes của link |

Một link chứa `SpanContext` của span được tham chiếu và một tập attributes tùy chọn mô tả mối quan hệ. `SpanContext` mang các định danh cần thiết như `TraceId` và `SpanId`, cùng thông tin trạng thái trace. Link không đổi `ParentSpanId`, không biến span đích thành parent và không tự gộp hai trace thành một trace.

Có thể hình dung mỗi trace riêng lẻ vẫn có cấu trúc cha con, còn các link bổ sung cạnh nhân quả giữa các nhánh hoặc giữa các trace:

```text
Trace A                                  Trace B
  checkout                                  process-batch
    ├── publish message-1  ────────────────▶   ├── write database
    └── publish message-2  ────────────────▶   └── emit result
          link từ consumer đến producer
```

Trong ví dụ này, `process-batch` có thể là root span của Trace B. Hai link trỏ về hai producer span của Trace A. Các operation ghi database và phát kết quả là con của `process-batch`, vì chúng được thực hiện trong phạm vi operation đó.

### Chọn parent hay link?

- Dùng **parent-child** khi operation hiện tại là một bước lồng trực tiếp trong operation đang hoạt động, chẳng hạn một HTTP client call được thực hiện trong lúc xử lý HTTP request.
- Dùng **link** khi operation có nhiều nguồn nhân quả, khi công việc chạy bất đồng bộ ngoài vòng đời của parent, hoặc khi cần giữ liên hệ với một context thuộc trace khác.
- Có thể dùng **cả hai**. Ví dụ, một HTTP handler nhận callback từ broker có thể giữ HTTP server span làm parent, đồng thời link tới message creation context. Parent mô tả request đang thực thi; link mô tả message đã kích hoạt xử lý.

Link không thay thế event. Event ghi một sự kiện tại một thời điểm bên trong span hiện tại; link tham chiếu tới một span context khác. Attributes của span mô tả operation, còn attributes của link mô tả từng quan hệ cụ thể.

## Những tình huống nên dùng span link

### Consumer xử lý nhiều message

Đây là trường hợp điển hình. Producer đưa message creation context vào header của từng message. Khi consumer nhận một batch, nó trích xuất context của từng message và tạo một link tương ứng trên span xử lý batch. Link có thể mang `messaging.message.id` để phân biệt message nào tạo ra quan hệ đó.

Không chọn tùy tiện một message làm parent cho cả batch. Nếu batch có một parent ambient hợp lệ, chẳng hạn HTTP server span đang điều phối việc nhận batch, giữ parent đó và thêm link tới từng message. Nếu không có parent ambient phù hợp, có thể tạo một root span mới với nhiều link.

### Fan-out và fan-in

Một operation có thể phát sinh nhiều tác vụ độc lập (fan-out), sau đó một bước tổng hợp chờ kết quả từ tất cả tác vụ (fan-in). Span tổng hợp có thể link tới các span hoàn tất tác vụ. Cách này giữ được nguồn gốc của từng kết quả mà không áp đặt một thứ tự cha con giả tạo.

### Workflow bất đồng bộ và ranh giới trace

Một request có thể lên lịch công việc chạy sau vài phút hoặc vài giờ. Khi worker bắt đầu, request span ban đầu có thể đã kết thúc. Tạo một trace mới cho công việc nền và link về context đã lên lịch giúp hai vòng đời độc lập vẫn có thể được điều tra cùng nhau.

### Nhiều nguồn dữ liệu hoặc nhiều trigger

Một quy trình đối soát có thể được kích hoạt bởi nhiều event; một tác vụ phân tích có thể tổng hợp dữ liệu từ nhiều pipeline. Mỗi link ghi nhận một nguồn cụ thể. Đặt attributes trên từng link khi metadata khác nhau theo nguồn, thay vì gom các giá trị không đồng nhất vào attributes cấp span.

## Tạo link bằng OpenTelemetry SDK

Ví dụ Go dưới đây minh họa consumer nhận một batch message. Mỗi message chứa trace context trong header theo cơ chế propagation đã cấu hình. Consumer trích xuất `SpanContext`, bỏ qua context không hợp lệ, rồi tạo link trên span batch.

```go
type Message struct {
    ID      string
    Headers propagation.TextMapCarrier
}

func processBatch(
    messages []Message,
    propagator propagation.TextMapPropagator,
    tracer trace.Tracer,
) {
    links := make([]trace.Link, 0, len(messages))

    for _, msg := range messages {
        extracted := propagator.Extract(context.Background(), msg.Headers)
        sc := trace.SpanContextFromContext(extracted)
        if !sc.IsValid() {
            continue
        }

        links = append(links, trace.Link{
            SpanContext: sc,
            Attributes: []attribute.KeyValue{
                attribute.String("messaging.message.id", msg.ID),
            },
        })
    }

    ctx, span := tracer.Start(
        context.Background(),
        "orders.process_batch",
        trace.WithNewRoot(),
        trace.WithSpanKind(trace.SpanKindConsumer),
        trace.WithLinks(links...),
        trace.WithAttributes(
            attribute.String("messaging.system.name", "kafka"),
            attribute.String("messaging.destination.name", "orders"),
            attribute.Int("messaging.batch.message_count", len(messages)),
        ),
    )
    defer span.End()

    processOrders(ctx, messages)
}
```

Các import và kiểu carrier cụ thể phụ thuộc thư viện message broker. `Headers` phải triển khai `propagation.TextMapCarrier`; `propagator` phải tương thích với cách producer inject context. Đoạn mã tập trung vào thao tác tạo link, không phải một consumer Kafka hoàn chỉnh.

`trace.WithNewRoot()` trong ví dụ biểu thị chủ ý tạo trace mới cho batch thay vì chọn một message làm parent. Nếu batch được xử lý bên trong một request hoặc operation ambient có ý nghĩa, hãy truyền context đó vào `tracer.Start` và bỏ `WithNewRoot()`. Span batch khi ấy giữ parent ambient và vẫn có thể chứa link tới tất cả message context.

### Tạo link ngay khi bắt đầu span

Nếu biết các context nguồn lúc tạo span, hãy truyền chúng qua `trace.WithLinks(...)` ngay trong lời gọi `tracer.Start`. Head sampler chỉ có thể xét thông tin đã có tại thời điểm ra quyết định. Thêm link sau khi span đã bắt đầu vẫn ghi nhận được quan hệ, nhưng link đó có thể đến quá muộn để ảnh hưởng tới head sampling.

Nếu không thể biết context từ đầu, SDK có thể cung cấp API thêm link sau khi tạo span. Hãy dùng cách này có chủ đích và hiểu rằng quyết định sampling ban đầu không thể quay lại để xét link mới.

## Jaeger v2 tiếp nhận và hiển thị link như thế nào?

Jaeger v2 được xây dựng trên framework OpenTelemetry Collector. Trong một triển khai thông thường, dữ liệu đi qua các thành phần sau:

```text
Ứng dụng / OpenTelemetry SDK
          │ OTLP gRPC :4317 hoặc HTTP :4318
          ▼
Jaeger v2 Collector pipeline
  OTLP receiver → processors → Jaeger storage exporter
                                      │
                                      ▼
                                Trace storage
                                      │
                                      ▼
                         Jaeger Query API và UI
```

Link được tạo ở phía instrumentation và được mang trong dữ liệu trace OTLP. Receiver tiếp nhận span; processors được cấu hình có thể gom batch, giới hạn bộ nhớ, làm giàu hoặc lọc dữ liệu; storage exporter ghi span vào backend. Query service đọc dữ liệu đã lưu để Jaeger UI trình bày trace. Jaeger v2 không tự suy ra link chỉ từ tên service hay message ID: ứng dụng hoặc instrumentation phải gửi link trong span.

Jaeger UI có trace view dạng timeline và các cách xem khác như graph, flame graph, bảng thống kê hoặc JSON. Với dữ liệu OpenTelemetry, Jaeger mô hình hóa trace như DAG nhờ span links, thay vì chỉ xem trace như một cây. Một link có thể nối tới span cùng trace hoặc span thuộc trace khác; vì thế khi điều tra, hãy xem cả trace ID và span ID của đích link thay vì giả định mọi span liên quan đều nằm trong cùng một trace.

### Cách kiểm tra một link trong Jaeger

1. Mở trace chứa span consumer, worker hoặc bước tổng hợp.
2. Chọn span cần kiểm tra và xem chi tiết span, phần link hoặc dữ liệu JSON tương ứng trong giao diện phiên bản đang chạy.
3. Ghi lại `TraceId` và `SpanId` của từng context được link; đối chiếu với span nguồn nếu trace đó còn được lưu.
4. Kiểm tra attributes trên link, ví dụ `messaging.message.id`, để xác định message hoặc dependency cụ thể.
5. Nếu link dẫn sang trace khác, mở trace đích theo `TraceId` đó. Đừng chỉ tìm span nguồn bằng cách giới hạn kết quả vào trace ID của consumer.

Tên nhãn và cách bố trí chi tiết có thể thay đổi theo phiên bản UI. JSON trace là cách hữu ích để xác nhận payload thực tế khi giao diện không làm nổi bật một loại link như mong đợi.

## Sampling, giới hạn và tính đầy đủ của đồ thị

Span link ghi lại quan hệ nhân quả; nó không bảo đảm rằng tất cả span ở hai đầu đều được lưu. Producer và consumer có thể được sampling độc lập. Vì vậy, consumer span có thể tồn tại nhưng producer span được tham chiếu đã bị loại khỏi trace storage, hoặc ngược lại. Khi đó link vẫn có giá trị như một tham chiếu tới context nguồn, nhưng người vận hành không thể mở đầy đủ span đích.

Một số điểm cần kiểm tra:

- **Head sampling:** Nếu quyết định sampling cần dựa trên link, tạo link ngay khi bắt đầu span. Link thêm muộn không thể tác động tới quyết định head sampling đã hoàn tất.
- **Tail sampling:** Collector có thể quyết định giữ trace sau khi đã quan sát dữ liệu, nhưng chính sách và cách phân vùng trace cần được thiết kế phù hợp. Các trace được nối bằng link không mặc nhiên được giữ hoặc loại bỏ cùng nhau.
- **Giới hạn SDK:** SDK có thể giới hạn số link được ghi trên một span. Kiểm tra giới hạn link và số lượng link bị loại bỏ trong dữ liệu exportable nếu nghi ngờ một batch lớn bị cắt bớt.
- **Processor và bộ lọc:** Processor lọc span có thể làm mất một đỉnh của đồ thị. Rà soát filter, sampling processor và các bước biến đổi trên đường ingest khi số link hoặc span không khớp với phía ứng dụng.
- **Retention và storage:** Span nguồn có thể đã hết thời gian lưu, bị xóa hoặc chưa được ghi thành công. Một link hợp lệ không đồng nghĩa span đích còn khả dụng trong storage.

## Chẩn đoán khi link bị thiếu hoặc không mở được

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Consumer không có link | Instrumentation chưa tạo link hoặc chỉ gán message ID thành attribute của span | Kiểm tra code tạo span và OTLP payload trước khi gửi |
| Link tồn tại nhưng không có span đích | Producer bị sampling, retention hết hạn hoặc export thất bại | Dùng `TraceId`/`SpanId` trong link để tìm kiếm; đối chiếu sampling và trạng thái ingest |
| Chỉ có một link trong batch | Chỉ một message header được inject/extract thành công hoặc SDK áp dụng giới hạn link | Kiểm tra từng carrier, `SpanContext.IsValid()` và dropped link count |
| Link trỏ sai workflow | Header bị ghi đè, tái sử dụng hoặc context cũ bị gắn nhầm message | Kiểm tra vòng đời message, nơi inject/extract và message ID trên link |
| Trace bị đứt sau collector | Processor lọc span hoặc dữ liệu bị loại trong pipeline | Kiểm tra cấu hình filter/sampling và log, metric của Collector |
| Link có ID nhưng không tìm thấy trace | Nhầm `SpanId` với `TraceId`, hoặc trace nguồn không còn trong storage | Dùng đúng `TraceId` để tìm trace, sau đó đối chiếu `SpanId` bên trong |

Một quy trình điều tra hiệu quả là so sánh ba điểm: context được inject vào message ở producer, context được extract ở consumer, và link được export qua OTLP. Nếu hai điểm đầu khớp nhưng điểm cuối thiếu, tập trung vào instrumentation hoặc SDK. Nếu payload OTLP đã có link nhưng Jaeger không lưu hoặc không truy vấn được, kiểm tra collector pipeline, storage và phiên bản thành phần.

## Thực hành: theo dấu một batch message

Giả sử service `checkout` phát hai message `order-101` và `order-102` lên topic `orders`. Consumer `fulfillment` nhận cả hai trong một batch rồi ghi dữ liệu vào database.

1. Tại producer, bảo đảm message context được inject riêng vào header của từng message. Mỗi message cần giữ đúng context của operation tạo ra nó.
2. Tại consumer, extract context từ từng message. Xác minh `TraceId` và `SpanId` hợp lệ trước khi thêm link.
3. Tạo một span `orders.process_batch`, đặt `SpanKind` phù hợp với operation xử lý và gắn link cho từng message. Thêm message ID vào attributes của từng link.
4. Export qua OTLP tới Jaeger v2. Kiểm tra receiver đang mở đúng endpoint và pipeline traces có exporter ghi vào storage.
5. Trong Jaeger, mở consumer trace, kiểm tra hai link và lần theo hai producer trace. Xác minh span database là con của span batch, còn producer spans là các đỉnh được nối bằng link.
6. Thử sampling hoặc lọc một producer span trong môi trường thử nghiệm để quan sát khác biệt giữa link còn tồn tại và span đích không còn truy vấn được.

Kết quả mong đợi là một consumer span có thể giữ nhiều quan hệ nguồn, trong khi các operation nội bộ của consumer vẫn được tổ chức bằng parent-child. Đồ thị kết hợp này phản ánh đúng cả cấu trúc thực thi lẫn quan hệ nhân quả giữa các workflow.

## Nguyên tắc ghi nhớ

- Parent-child trả lời: **operation nào trực tiếp tạo ra operation này?**
- Span link trả lời: **operation này có liên hệ nhân quả với những span context nào khác?**
- Một span chỉ có tối đa một parent nhưng có thể có nhiều link.
- Link có thể nối các trace khác nhau và không thay đổi `TraceId` hoặc `ParentSpanId` của span hiện tại.
- Context phải được inject, truyền qua message hoặc ranh giới bất đồng bộ, rồi extract đúng cách trước khi tạo link.
- Jaeger v2 lưu và trình bày dữ liệu OpenTelemetry; tính đúng đắn của link bắt đầu từ instrumentation và được duy trì qua pipeline, sampling và storage.

## Tài liệu tham khảo

- [Jaeger v2 Features](https://www.jaegertracing.io/docs/2.23/features/) — trace DAG, span links và các chế độ hiển thị trong Jaeger UI.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — vai trò collector/query, pipeline và các thành phần OpenTelemetry Collector.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/) — cấu trúc `Link`, `SpanContext`, parent và quy tắc tạo span.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — khác biệt giữa parent-child và links trong mô hình trace.
- [OpenTelemetry Messaging Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/) — propagation, batch receiving và liên kết giữa producer/consumer.
