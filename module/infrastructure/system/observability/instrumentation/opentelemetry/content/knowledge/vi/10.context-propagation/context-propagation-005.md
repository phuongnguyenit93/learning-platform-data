# SpanContext: trace ID, span ID, trace flags và nguồn từ xa

Khi một request đi từ ứng dụng Java/Spring Boot sang dịch vụ khác, OpenTelemetry cần mang theo thông tin nhận diện trace để các span ở hai tiến trình vẫn thuộc cùng một luồng xử lý. Đối tượng trung tâm cho việc này là **SpanContext**. Nó chứa Trace ID, Span ID, trace flags và TraceState; đồng thời cho biết context được tạo trong tiến trình hiện tại hay được nhận từ một nguồn từ xa.

SpanContext là phần định danh và trạng thái tối thiểu của một span cần truyền qua ranh giới tiến trình. Nó không chứa toàn bộ span như thời gian bắt đầu, thời gian kết thúc, events hay attributes. Nhờ phân biệt được từng trường, ứng dụng có thể kiểm tra context, truyền nó qua HTTP hoặc messaging, và tạo span con đúng quan hệ.

Trong module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, SpanContext là nền tảng của distributed tracing. Bài học tập trung vào bốn thành phần được thể hiện rõ trong Java API: trace ID, span ID, trace flags và trạng thái remote; đồng thời giải thích TraceState, tính hợp lệ và cách các trường này đi qua W3C Trace Context.

## 1. SpanContext là gì?

SpanContext là đối tượng bất biến chứa thông tin cần thiết để nhận diện một span trong distributed trace. Khi một span được tạo, nó có SpanContext riêng. Khi context được inject vào carrier và chuyển sang tiến trình khác, dịch vụ nhận có thể extract SpanContext đó để tiếp tục trace.

Các thành phần chính:

| Thành phần | Ý nghĩa | Kích thước/kiểu |
|---|---|---|
| Trace ID | Nhận diện toàn bộ trace | 16 byte, thường biểu diễn 32 ký tự hex |
| Span ID | Nhận diện một span trong trace | 8 byte, thường biểu diễn 16 ký tự hex |
| Trace flags | Các cờ điều khiển/diễn giải trace, trong đó có sampled flag | 8 bit |
| TraceState | Dữ liệu trạng thái mở rộng theo quy ước W3C và vendor | Danh sách key-value có giới hạn |
| Remote flag | Cho biết SpanContext được nhận từ nguồn bên ngoài tiến trình hiện tại | Boolean |

```mermaid
flowchart TD
    A["SpanContext"] --> B["Trace ID<br/>Nhận diện trace"]
    A --> C["Span ID<br/>Nhận diện span"]
    A --> D["TraceFlags<br/>Ví dụ: sampled"]
    A --> E["TraceState<br/>Thông tin mở rộng"]
    A --> F["isRemote<br/>Nguồn local hay remote"]
```

SpanContext không thay thế Span. Span là đơn vị công việc có vòng đời và dữ liệu quan sát; SpanContext là phần thông tin nhận diện và trạng thái của span. Một span có thể kết thúc nhưng SpanContext của nó vẫn được giữ trong dữ liệu đã xuất hoặc được truyền đi.

## 2. Trace ID: nhận diện một trace xuyên dịch vụ

Trace ID nhận diện một trace, tức một luồng xử lý có thể bao gồm nhiều span trên nhiều tiến trình. Các span thuộc cùng trace chia sẻ cùng Trace ID, dù mỗi span có Span ID riêng.

Trong biểu diễn chuẩn W3C Trace Context:

- Trace ID có độ dài 16 byte, được biểu diễn bằng 32 ký tự hexadecimal.
- Trong header W3C, các ký tự hexadecimal của Trace ID được biểu diễn bằng chữ thường.
- Giá trị toàn số 0 là không hợp lệ.
- Trace ID không phải user ID, session ID hay request ID của nghiệp vụ.
- Một Trace ID nên được giữ nguyên qua các ranh giới HTTP, messaging và RPC khi đang tiếp tục cùng trace.

Ví dụ minh họa:

~~~text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
~~~

Giả sử một request đi qua ba dịch vụ:

~~~mermaid
flowchart LR
    A["orders-api<br/>Trace ID = T"] --> B["inventory-api<br/>Trace ID = T"]
    B --> C["payment-api<br/>Trace ID = T"]
~~~

Trace ID giống nhau giúp backend tập hợp các span thành một trace. Nếu dịch vụ nhận tạo một trace mới do không extract được context, Trace ID sẽ khác và luồng xử lý bị chia thành nhiều trace rời rạc.

Không nên tự sinh Trace ID cho từng lời gọi dịch vụ khi mục tiêu là tiếp tục trace hiện có. Hãy để OpenTelemetry SDK tạo trace gốc và propagator truyền định danh đó qua các dịch vụ.

## 3. Span ID: nhận diện từng span trong trace

Span ID nhận diện duy nhất một span trong phạm vi trace. Mỗi span mới có Span ID riêng; quan hệ parent-child được xác định bằng Span ID của parent, trong khi Trace ID cho biết các span thuộc trace nào.

Theo W3C Trace Context:

- Span ID có độ dài 8 byte, được biểu diễn bằng 16 ký tự hexadecimal.
- Trong header W3C, các ký tự hexadecimal của Span ID được biểu diễn bằng chữ thường.
- Giá trị toàn số 0 là không hợp lệ.
- Span ID của một span con mới được tạo bởi tiến trình đang thực hiện span đó.
- Header traceparent truyền Span ID của span đã inject context, tức parent context đối với tiến trình nhận.

Ví dụ:

~~~text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
Span ID: 00f067aa0ba902b7
~~~

Một trace có thể có nhiều Span ID:

~~~text
Trace T
  ├── Span A: 00f067aa0ba902b7
  ├── Span B: b7ad6b7169203331
  └── Span C: 2f4c1a0d6e9b1234
~~~

Nếu dịch vụ B nhận context từ span A rồi tạo span mới, span B có Trace ID của A nhưng Span ID mới. Parent Span ID của B trỏ đến Span ID của A. Không sao chép Span ID của parent vào span con.

### 3.1 Trace ID và Span ID phối hợp như thế nào?

| Câu hỏi | Trường trả lời |
|---|---|
| Các span này có thuộc cùng một trace không? | Trace ID |
| Đây là span cụ thể nào? | Span ID |
| Span này được tạo từ span nào? | Parent Span ID trong quan hệ span |
| Context có được nhận từ tiến trình khác không? | Remote flag |

Trace ID và Span ID là định danh kỹ thuật. Không dùng chúng như bằng chứng xác thực, quyền truy cập hay danh tính người dùng. Một request có Trace ID hợp lệ vẫn phải được kiểm tra authentication và authorization theo cơ chế bảo mật của ứng dụng.

## 4. Trace flags và sampled flag

Trace flags là tập bit được truyền cùng trace context. Trong W3C Trace Context, trường flags có một byte ở dạng hexadecimal. Cờ được biết đến phổ biến nhất là **sampled flag**.

Trong OpenTelemetry Java API, có thể kiểm tra sampled flag:

~~~java
SpanContext spanContext = Span.current().getSpanContext();

boolean sampled = spanContext.getTraceFlags().isSampled();
~~~

Ý nghĩa cơ bản:

- Sampled flag được bật: context báo rằng trace đã được chọn để ghi nhận theo sampling decision.
- Sampled flag không bật: context báo rằng trace không được chọn theo decision hiện tại.
- Đây là trạng thái sampling được truyền đi, không phải cam kết tuyệt đối rằng mọi backend đều đã lưu đầy đủ trace.

Trong phiên bản traceparent `00`, bit thấp nhất (mask `0x01`) biểu diễn sampled flag; các bit còn lại được dành cho mở rộng. Hãy để propagator đọc và ghi flags thay vì tự sửa byte flags, để không vô tình làm mất thông tin tương lai.

### 4.1 Sampled không đồng nghĩa với span đã được lưu

Một trace có thể có sampled flag nhưng vẫn không xuất hiện trong giao diện nếu exporter lỗi, Collector loại dữ liệu, backend từ chối hoặc retention đã xóa dữ liệu. Ngược lại, việc không thấy trace trong UI không đủ để kết luận sampled flag đã tắt.

Trong Java API, Span cũng cung cấp isRecording():

~~~java
Span currentSpan = Span.current();

boolean recording = currentSpan.isRecording();
boolean sampled = currentSpan.getSpanContext()
    .getTraceFlags()
    .isSampled();
~~~

Hai giá trị này phục vụ các câu hỏi khác nhau. isRecording() cho biết span hiện tại có đang ghi nhận dữ liệu trong SDK hay không; sampled flag là trạng thái được biểu diễn trong SpanContext và truyền qua propagation. Không dùng chúng để thay đổi kết quả nghiệp vụ.

### 4.2 Parent-based sampling

Trong hệ thống nhiều dịch vụ, ParentBased sampler thường giúp dịch vụ con tôn trọng sampling decision của parent. Nếu request ban đầu được chọn, các dịch vụ tiếp theo thường tiếp tục ghi nhận; nếu parent không được chọn, các dịch vụ con có thể tuân theo decision đó.

Điều này giúp giảm tình trạng một trace có span ở dịch vụ này nhưng thiếu span ở dịch vụ khác chỉ vì mỗi service áp dụng sampling độc lập. Tuy vậy, cấu hình sampler phải được thống nhất và hiểu rõ ở toàn hệ thống. Tail sampling tại Collector là một quyết định khác, diễn ra sau khi Collector nhận được dữ liệu.

## 5. TraceState: thông tin mở rộng theo W3C

TraceState mang các cặp key-value mở rộng do hệ sinh thái hoặc vendor sử dụng. Nó được truyền cùng trace context nhưng tách biệt với Trace ID, Span ID và flags.

Ví dụ một giá trị minh họa:

~~~text
tracestate: vendor-a=value1,vendor-b=value2
~~~

TraceState có thể mang thông tin phục vụ xử lý trace giữa các nền tảng tương thích. Ứng dụng thông thường nên giữ nguyên TraceState qua quá trình extract và inject, trừ khi có lý do cụ thể để cập nhật theo quy ước của vendor.

Một số điểm cần lưu ý:

- TraceState không phải nơi lưu payload request hoặc dữ liệu nghiệp vụ tùy ý.
- Các key phải tuân thủ quy tắc W3C Trace Context.
- Một tracestate có tối đa 32 thành phần và tổng kích thước tối đa 512 byte theo W3C Trace Context.
- Không nên tự nối chuỗi hoặc tự parse TraceState nếu propagator đã hỗ trợ.
- Không đưa token, credential hoặc thông tin cá nhân vào TraceState.

Trong Java API, có thể đọc TraceState từ SpanContext:

~~~java
TraceState traceState = spanContext.getTraceState();
~~~

Phần lớn mã nghiệp vụ không cần đọc hoặc sửa TraceState. Propagator và instrumentation nên quản lý trường này theo chuẩn.

## 6. Remote flag: nguồn context là local hay remote

SpanContext có phương thức isRemote() để cho biết context được nhận từ bên ngoài tiến trình hiện tại hay được tạo trong tiến trình đó.

- **Local SpanContext:** được tạo trong tiến trình hiện tại. Span mới do SDK tạo thường có remote flag là false.
- **Remote SpanContext:** được extract từ carrier đến từ một tiến trình khác. Context này có remote flag là true.

Remote không có nghĩa là một địa chỉ mạng cụ thể, một vùng địa lý hoặc một máy chủ đáng tin cậy. Nó chỉ mô tả nguồn gốc của context theo góc nhìn của tiến trình hiện tại.

Ví dụ dịch vụ A gửi request sang dịch vụ B:

1. A có span hiện tại với SpanContext local.
2. A inject context vào header HTTP.
3. B extract header và nhận một SpanContext remote.
4. B dùng extracted Context làm parent khi tạo span xử lý.
5. Span mới của B có SpanContext local đối với B, dù parent context mà nó kế thừa là remote.

Đây là điểm quan trọng: remote flag mô tả SpanContext được nhận từ bên ngoài, không phải cờ đánh dấu mọi span trong một trace đã từng đi qua mạng.

### 6.1 Kiểm tra remote và valid trong Java

~~~java
SpanContext spanContext = Span.current().getSpanContext();

if (spanContext.isValid()) {
    String traceId = spanContext.getTraceId();
    String spanId = spanContext.getSpanId();
    boolean remote = spanContext.isRemote();
    boolean sampled = spanContext.getTraceFlags().isSampled();
}
~~~

Trong đoạn code trên, Span.current() lấy span đang active. Nếu không có span hợp lệ, SpanContext sẽ không hợp lệ và không nên dùng ID của nó để tạo liên kết hoặc ghi nhận như một trace thật.

Remote flag hữu ích cho chẩn đoán và xử lý propagation. Nó không thay thế kiểm tra validity và cũng không chứng minh context đến từ một dịch vụ đã được xác thực.

## 7. Kiểm tra SpanContext hợp lệ

Một SpanContext hợp lệ cần có Trace ID và Span ID hợp lệ theo quy tắc OpenTelemetry. API cung cấp isValid() để kiểm tra:

~~~java
SpanContext context = Span.current().getSpanContext();

if (!context.isValid()) {
    // Không có span context hợp lệ trong execution hiện tại.
    return;
}

logger.debug(
    "traceId={}, spanId={}, remote={}, sampled={}",
    context.getTraceId(),
    context.getSpanId(),
    context.isRemote(),
    context.getTraceFlags().isSampled()
);
~~~

Không tự kiểm tra bằng cách chỉ xem chuỗi ID có độ dài đúng hay không. ID có thể đúng độ dài nhưng toàn số 0, hoặc context được tạo không đúng quy tắc. Dùng isValid() và để propagator xử lý định dạng header.

Không nên ghi Trace ID và Span ID ở mọi log nếu logging integration đã tự thêm trace correlation. Nếu cần ghi để debug, hãy kiểm soát mức log, retention và quyền truy cập.

### 7.1 SpanContext invalid khác với sampled=false

Hai trạng thái này khác nhau:

| Trạng thái | Ý nghĩa |
|---|---|
| isValid() = false | Không có định danh span hợp lệ |
| isValid() = true, sampled = false | Có context hợp lệ nhưng sampling decision không chọn ghi nhận theo sampled flag |
| isValid() = true, sampled = true | Có context hợp lệ và sampled flag được bật |

Không nhầm một context không hợp lệ với một trace hợp lệ nhưng không được sampling. Trong cả hai trường hợp, ứng dụng không nên tự bịa thêm ID hoặc thay đổi nghiệp vụ.

## 8. W3C Trace Context truyền SpanContext qua HTTP

W3C Trace Context định nghĩa cách biểu diễn và truyền trace context trong header. Hai header chính:

- `traceparent`: mang version, Trace ID, parent Span ID và trace flags.
- `tracestate`: mang thông tin mở rộng theo vendor.

Một giá trị traceparent minh họa:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Cấu trúc:

~~~text
version - trace-id - parent-id - trace-flags
  00        32 hex      16 hex       2 hex
~~~

Trong ví dụ:

- Version là `00`.
- Trace ID là `4bf92f3577b34da6a3ce929d0e0e4736`.
- Parent ID là `00f067aa0ba902b7`.
- Flags là `01`, trong đó sampled bit được bật.

Header traceparent không truyền toàn bộ dữ liệu span. Nó chỉ mang phần context cần thiết để dịch vụ tiếp tục trace. Attributes, events và thời lượng của span vẫn được ghi nhận trong telemetry của từng tiến trình.

### 8.1 Inject context ở phía gửi

OpenTelemetry dùng TextMapPropagator để ghi context vào carrier, ví dụ map header HTTP:

~~~java
Map<String, String> headers = new HashMap<>();

TextMapPropagator propagator = openTelemetry
    .getPropagators()
    .getTextMapPropagator();

TextMapSetter<Map<String, String>> setter =
    (carrier, key, value) -> carrier.put(key, value);

propagator.inject(Context.current(), headers, setter);
~~~

Context.current() chứa span hiện tại nếu span đang được kích hoạt. Propagator tạo các header theo định dạng được cấu hình, thường là W3C Trace Context. Không tự ghép Trace ID và Span ID thành traceparent.

### 8.2 Extract context ở phía nhận

Dịch vụ nhận dùng cùng propagator để đọc carrier:

~~~java
TextMapGetter<Map<String, String>> getter =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier.get(key);
        }
    };

Context extractedContext = propagator.extract(
    Context.root(),
    incomingHeaders,
    getter
);
~~~

Sau khi extract, có thể đọc SpanContext remote:

~~~java
SpanContext remoteParent = Span.fromContext(extractedContext)
    .getSpanContext();

if (remoteParent.isValid()) {
    logger.debug(
        "remote traceId={}, remote spanId={}, remote={}",
        remoteParent.getTraceId(),
        remoteParent.getSpanId(),
        remoteParent.isRemote()
    );
}
~~~

Khi dùng Java agent hoặc HTTP instrumentation đã hỗ trợ propagation, việc inject/extract thường được thực hiện tự động. Chỉ triển khai thủ công ở ranh giới chưa được instrument để tránh tạo header trùng hoặc làm mất context.

### 8.3 Tạo span con từ extracted Context

Để span xử lý request kế thừa remote parent, truyền extracted Context vào SpanBuilder:

~~~java
Span serverSpan = tracer.spanBuilder("orders.handle-request")
    .setParent(extractedContext)
    .setSpanKind(SpanKind.SERVER)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    orderService.handle();
} finally {
    serverSpan.end();
}
~~~

SpanContext của parent là remote. Span mới được tạo tại dịch vụ nhận là local đối với tiến trình này. Trace ID được giữ nguyên; Span ID mới được tạo cho server span.

Ví dụ này áp dụng khi ứng dụng tự tạo server span ở ranh giới request. Nếu Java agent hoặc framework instrumentation đã tạo SERVER span, hãy dùng span đó và chỉ bổ sung span nghiệp vụ bên trong để tránh span trùng.

Nếu không có parent context hợp lệ, SDK có thể tạo một root span mới. Không tự tạo một parent giả chỉ để ép request vào một trace có sẵn.

## 9. SpanContext và Baggage không phải cùng một thứ

SpanContext mang định danh và trạng thái của trace. Baggage mang các cặp key-value tùy chọn được truyền qua các dịch vụ để cung cấp thêm ngữ cảnh.

| Nội dung | SpanContext | Baggage |
|---|---|---|
| Mục đích | Nhận diện span và trace, truyền sampling state | Truyền metadata bổ sung |
| Thành phần | Trace ID, Span ID, flags, TraceState, remote state | Các cặp key-value |
| Vai trò với parent-child | Xác định parent context | Không xác định parent |
| Dùng cho authentication? | Không | Không |
| Ví dụ | Trace ID và parent Span ID | tenant tier hoặc processing region nếu được phép |

Baggage không thay thế Trace ID hoặc Span ID. Nếu cần đưa một giá trị baggage vào span attributes hoặc log fields, hãy thực hiện có chủ đích và kiểm soát dữ liệu. Không truyền bí mật hoặc thông tin cá nhân trong baggage vì nó có thể đi qua nhiều dịch vụ và được xuất ra ngoài.

## 10. Các lỗi thường gặp khi làm việc với SpanContext

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Trace bị tách giữa hai dịch vụ | Không inject hoặc extract trace context | Kiểm tra propagator và header ở cả hai phía |
| Span con có Trace ID khác parent | Dùng Context.root() hoặc không truyền extracted Context | Đặt extracted Context làm parent khi tiếp tục trace |
| Span ID bị lặp giữa các span | Tự sao chép Span ID hoặc tự tạo ID | Để SDK tạo Span ID mới cho mỗi span |
| Remote flag luôn false | Đang kiểm tra SpanContext của span local mới tạo thay vì context đã extract | Kiểm tra SpanContext lấy trực tiếp từ extracted Context |
| Context invalid nhưng vẫn được dùng | Không kiểm tra isValid() | Bỏ qua ID không hợp lệ và xử lý request như root context nếu phù hợp |
| Trace flags không thống nhất | Sampler hoặc propagation bị cấu hình khác nhau | Kiểm tra ParentBased sampler và traceparent ở từng hop |
| TraceState bị mất | Middleware không truyền tracestate hoặc tự ghi đè header | Giữ nguyên carrier và dùng propagator |
| Backend không có trace dù sampled=true | Exporter, Collector hoặc backend lỗi | Kiểm tra pipeline sau khi context đã được tạo |

Các nguyên tắc thực hành:

- Dùng Trace ID để nhóm span cùng trace.
- Dùng Span ID để nhận diện từng span.
- Dùng TraceFlags để hiểu sampling state được truyền.
- Dùng TraceState theo quy ước W3C/vendor, không làm nơi chứa payload.
- Dùng isRemote() để phân biệt nguồn context, không xem nó là thông tin xác thực.
- Dùng isValid() thay vì tự kiểm tra chuỗi ID.
- Dùng propagator để inject/extract; không tự parse hoặc ghép traceparent.
- Dùng extracted Context làm parent khi tiếp tục trace qua dịch vụ.

## 11. Quy trình chẩn đoán propagation trong Java/Spring Boot

Khi một trace không liền mạch, kiểm tra theo trình tự:

1. Xác nhận span nguồn có SpanContext hợp lệ.
2. Kiểm tra Trace ID và Span ID ở span nguồn.
3. Xác nhận HTTP client hoặc producer đã inject traceparent.
4. Xác nhận request/message thực sự mang header hoặc metadata đến dịch vụ nhận.
5. Kiểm tra receiver hoặc instrumentation đã extract context.
6. Kiểm tra extracted SpanContext có isValid() và isRemote() đúng kỳ vọng.
7. Xác nhận SpanBuilder dùng extracted Context làm parent.
8. So sánh Trace ID của span mới với Trace ID của parent; hai giá trị phải giống nhau khi đang tiếp tục cùng trace.
9. Kiểm tra sampled flag, SDK recording state, exporter và Collector nếu trace vẫn không xuất hiện.
10. Kiểm tra TraceState và baggage có được truyền theo chính sách đã cấu hình.

Một trace xuyên dịch vụ chỉ đáng tin cậy khi các dịch vụ giữ được định danh và quan hệ parent context đúng cách. SpanContext cung cấp các trường tối thiểu để làm điều đó: Trace ID nhận diện trace, Span ID nhận diện span, TraceFlags truyền sampling state, TraceState mang metadata mở rộng theo chuẩn, còn remote flag cho biết context được nhận từ bên ngoài tiến trình hiện tại. Khi hiểu đúng từng trường và dùng propagator thay cho thao tác header thủ công, ứng dụng Java/Spring Boot có thể nối các span qua nhiều dịch vụ mà vẫn giữ ngữ cảnh nhất quán.
