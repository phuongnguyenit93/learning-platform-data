# Ngữ cảnh thiếu, sai định dạng hoặc đến từ nguồn không đáng tin

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt context không có, context sai định dạng, context hợp lệ nhưng không được sampling và context đến từ nguồn không đáng tin.
- Dùng OpenTelemetry Java API để kiểm tra `SpanContext` sau khi extract.
- Tạo root span an toàn khi không có remote parent hợp lệ hoặc khi chính sách không chấp nhận remote parent.
- Quyết định khi nào tiếp tục remote parent và khi nào bắt đầu trace mới, có thể kèm span link.
- Kiểm soát W3C Baggage, trace flags và headers tại trust boundary.
- Chẩn đoán lỗi propagation ở Java agent, Spring Boot, proxy, HTTP và messaging.
- Kiểm thử các trường hợp thiếu, sai, bị sửa đổi và không đáng tin mà không làm rò rỉ dữ liệu.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Context propagation giúp nối các span khi request đi qua HTTP, RPC hoặc messaging. Tuy nhiên, header có thể bị proxy loại bỏ, bị ghi sai, không tương thích định dạng hoặc được gửi từ client không thuộc trust domain của hệ thống.

Khi service nhận request, không nên giả định mọi `traceparent`, `tracestate` hoặc `baggage` đều hợp lệ và đáng tin. Cũng không nên coi việc không thấy trace ở backend là bằng chứng context đã mất: trace có thể hợp lệ nhưng không được sampling, exporter có thể lỗi hoặc Collector có thể không nhận dữ liệu. Cần phân loại đúng nguyên nhân trước khi chọn cách xử lý.

## 1. Bốn tình huống cần phân biệt

| Tình huống | Dấu hiệu | Ý nghĩa và phản ứng |
|---|---|---|
| Context không có (missing) | Không có header propagation hoặc extract không tìm thấy span context hợp lệ. | Tạo trace mới với root span; không suy đoán parent. |
| Context sai định dạng (malformed/invalid) | Header có nhưng không tuân thủ định dạng hoặc chứa trace/span ID không hợp lệ. | Dùng propagator chuẩn để parse; bỏ qua context không hợp lệ và bắt đầu trace mới theo chính sách. |
| Context hợp lệ nhưng không sampled | `SpanContext` hợp lệ, nhưng sampled flag không được bật hoặc sampler không ghi span. | Context vẫn có thể nối trace; không đồng nhất với missing/invalid. Kiểm tra sampling và export. |
| Context từ nguồn không đáng tin | Context có thể hợp lệ về cú pháp nhưng đến từ client, tenant hoặc hệ thống ngoài trust boundary. | Áp dụng chính sách ingress: tiếp tục parent, bắt đầu root mới hoặc giữ quan hệ bằng link nếu được phép. Lọc baggage. |

Một header có cú pháp hợp lệ không chứng minh nguồn gửi đáng tin. Ngược lại, một context không sampled không phải context sai. Đây là hai trục đánh giá riêng: **tính hợp lệ** và **mức độ tin cậy**; sampling là một thuộc tính khác của trace.

## 2. Context thiếu và context sai định dạng

### 2.1. Context không có

Một request có thể không mang `traceparent` vì:

- Request là điểm bắt đầu tự nhiên của trace, chẳng hạn người dùng gọi trực tiếp API.
- Upstream chưa bật tracing hoặc dùng định dạng propagation khác.
- Proxy, API gateway hoặc service mesh đã loại bỏ header.
- HTTP client, RPC interceptor hoặc message producer chưa inject context.
- Carrier getter đọc sai loại header hoặc sai kiểu dữ liệu.

Khi không có remote parent hợp lệ, server thường tạo một root span mới. Đây là hành vi bình thường đối với request bắt đầu từ bên ngoài hệ thống. Không tạo trace ID giả bằng cách tự ghép chuỗi; hãy để SDK sinh ID hợp lệ.

### 2.2. Context sai định dạng

Với W3C Trace Context, `traceparent` có cấu trúc gồm version, trace ID, parent span ID và trace flags. Các ID phải có độ dài và ký tự phù hợp, đồng thời không được là toàn số 0. Header bị cắt, chứa ký tự không hợp lệ, sai số trường hoặc có ID không hợp lệ sẽ không tạo ra remote `SpanContext` hợp lệ.

Không tự viết parser hoặc cố sửa header bằng cách chèn ký tự, đổi ID hay đoán version. Dùng W3C propagator của OpenTelemetry để kiểm tra và extract. Propagator xử lý validation theo quy tắc định dạng; ứng dụng chỉ nên kiểm tra kết quả extract và áp dụng fallback.

Với `tracestate`, propagator cũng xử lý validation theo quy tắc W3C. Trạng thái không hợp lệ có thể bị loại bỏ; không nên tự sửa chuỗi `tracestate` hoặc dùng nó làm nơi truyền dữ liệu nghiệp vụ.

Nếu `traceparent` hợp lệ nhưng `tracestate` không hợp lệ, implementation có thể loại bỏ `tracestate` trong khi vẫn giữ remote span context hợp lệ. Vì vậy, không nên coi mọi lỗi ở `tracestate` là toàn bộ trace context đều invalid.

### 2.3. Fallback không làm request thất bại

Telemetry là hạ tầng quan sát. Nếu trace context thiếu hoặc sai, request nghiệp vụ thường vẫn phải được xử lý bình thường. Không trả HTTP 400 chỉ vì `traceparent` không hợp lệ, trừ khi một giao thức hoặc hợp đồng riêng của hệ thống quy định rõ điều đó.

Fallback nên:

1. Bỏ qua remote context không hợp lệ.
2. Tạo root span mới bằng SDK.
3. Ghi nhận một chỉ số chẩn đoán có cardinality thấp nếu cần.
4. Không ghi toàn bộ header đầu vào vào log.
5. Tiếp tục xử lý request theo logic nghiệp vụ.

## 3. Không nhầm context hợp lệ nhưng không sampled với context bị thiếu

Trace flags chứa sampled bit. Với một remote parent hợp lệ nhưng không sampled, downstream vẫn có thể extract trace ID và span ID. Parent-based sampler thường tuân theo quyết định sampling của parent, nên span mới có thể không được ghi nhận hoặc export.

Điều này khác với trường hợp extract không tìm thấy `SpanContext` hợp lệ:

- **Valid + sampled:** có context hợp lệ và sampled flag bật; span có thể được ghi nếu sampler/SDK cho phép.
- **Valid + not sampled:** context hợp lệ nhưng quyết định sampling không ghi span; trace context vẫn có thể được inject tiếp.
- **Invalid/missing:** không có remote span context hợp lệ để làm parent; service bắt đầu trace mới theo chính sách.

Một trace không xuất hiện ở backend có thể do sampling, exporter, mạng, Collector hoặc retention. Hãy kiểm tra context và trạng thái exporter riêng biệt trước khi kết luận propagation bị lỗi.

## 4. Kiểm tra kết quả extract trong OpenTelemetry Java

`TextMapPropagator.extract(...)` trả về một `Context`. Có thể lấy `SpanContext` từ context đó bằng `Span.fromContext(...)` và kiểm tra tính hợp lệ.

```java
Context extracted = propagator.extract(
    Context.root(), incomingHeaders, headerGetter);

SpanContext remoteSpanContext = Span.fromContext(extracted).getSpanContext();

boolean hasValidRemoteParent =
    remoteSpanContext.isValid() && remoteSpanContext.isRemote();

boolean remoteParentSampled = hasValidRemoteParent
    && remoteSpanContext.getTraceFlags().isSampled();
```

Ví dụ giả định `propagator`, `incomingHeaders` và `headerGetter` đã được cấu hình. `Context.root()` tạo nền extract tách biệt với current context của thread, giúp tránh vô tình dùng context còn sót từ request trước. `isValid()` kiểm tra SpanContext có trace ID và span ID hợp lệ; `isRemote()` cho biết context được đánh dấu là remote; sampled flag chỉ là thông tin sampling, không phải kiểm tra hợp lệ.

`SpanContext.isValid()` cho biết có span context hợp lệ hay không; nó không nói lý do extract không tạo được context. Nếu cần phân biệt header không có với header có nhưng không được nhận diện, hãy kiểm tra sự hiện diện của trường propagation qua getter trước khi extract. Khi header có nhưng kết quả không hợp lệ, hãy phân loại thận trọng là `present_but_not_extracted` hoặc `invalid_or_unsupported`: nguyên nhân có thể là malformed header, sai định dạng propagation hoặc carrier adapter không đọc đúng. Không tự viết parser chỉ để suy đoán chi tiết lỗi.

Không cần log trace ID hoặc toàn bộ header trong mọi request. Nếu cần chẩn đoán, ưu tiên metric counter hoặc log có cấu trúc với loại kết quả như `missing`, `invalid`, `accepted` và `rejected_by_policy`.

### 4.1. Tạo server span khi remote parent hợp lệ và được tin cậy

Nếu ingress thuộc trust domain và remote parent hợp lệ, có thể tiếp tục trace từ context đã extract:

```java
SpanContext remote = Span.fromContext(extracted).getSpanContext();

SpanBuilder builder = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER);

if (trustedIngress && remote.isValid() && remote.isRemote()) {
    builder.setParent(extracted);
} else {
    builder.setNoParent();
}

Span serverSpan = builder.startSpan();
try (Scope scope = serverSpan.makeCurrent()) {
    return orderService.submit(request);
} finally {
    serverSpan.end();
}
```

Đây là ví dụ cho server instrumentation do ứng dụng tự quản lý. Trong Spring MVC hoặc HTTP server đã được Java agent instrument, agent/framework thường tự extract và tạo server span; không tạo thêm span thủ công cho cùng request. Chính sách `trustedIngress` phải đến từ cấu hình gateway hoặc deployment, không lấy từ một header do client tự khai báo.

### 4.2. Tạo root span khi không có parent được chấp nhận

Khi context thiếu, sai hoặc không được tin cậy, gọi `setNoParent()` để bảo đảm span bắt đầu trace mới thay vì vô tình kế thừa current context còn sót trên thread:

```java
Span serverSpan = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER)
    .setNoParent()
    .startSpan();
```

Việc đặt rõ `setNoParent()` đặc biệt hữu ích ở ranh giới server do ứng dụng tự instrument. Nếu bỏ qua, builder có thể dùng current context theo quy tắc mặc định; điều đó không phù hợp khi ingress chủ động từ chối remote parent.

## 5. Context hợp lệ nhưng không đáng tin

Một client bên ngoài có thể gửi `traceparent` đúng định dạng với trace ID do chính client lựa chọn. Điều này không cấp quyền truy cập, nhưng nếu hệ thống chấp nhận mọi remote parent, client có thể làm nhiễu trace, tạo quan hệ trace không mong muốn hoặc tác động đến sampling khi dùng parent-based sampler.

Trust policy nên phân loại ingress, ví dụ:

| Nguồn | Chính sách thường dùng |
|---|---|
| Service nội bộ đã xác thực trong cùng trust domain | Có thể tiếp tục remote parent hợp lệ và baggage đã được cho phép. |
| API gateway do tổ chức quản lý | Có thể tiếp tục parent do gateway kiểm soát; lọc metadata từ client trước khi forward. |
| Public client trực tiếp | Cân nhắc bắt đầu root span mới; không tin baggage hoặc sampled flag từ client. |
| Tenant hoặc partner riêng | Áp dụng chính sách theo trust agreement; allow-list baggage và giới hạn sampling. |
| Message broker nội bộ | Chấp nhận context theo producer/consumer trust model và kiểm tra message headers. |

Không có một chính sách duy nhất phù hợp mọi hệ thống. Điều quan trọng là quyết định được đưa ra ở ranh giới tin cậy có thể kiểm soát, không dựa trên giá trị do request tự khai báo.

### 5.1. Bắt đầu trace mới và giữ liên hệ bằng Span Link

Nếu không muốn dùng remote context làm parent nhưng vẫn cần ghi nhận mối liên hệ, có thể tạo root span và thêm link đến remote `SpanContext` nếu context hợp lệ và chính sách cho phép:

```java
SpanContext remote = Span.fromContext(extracted).getSpanContext();

SpanBuilder builder = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER)
    .setNoParent();

if (remote.isValid() && allowRemoteCorrelation) {
    builder.addLink(remote);
}

Span serverSpan = builder.startSpan();
```

Link biểu diễn quan hệ với một span khác mà không kế thừa nó làm parent. Đây là lựa chọn có thể cân nhắc khi remote context hợp lệ về cú pháp nhưng không được phép điều khiển cây trace nội bộ. Chỉ giữ link nếu tổ chức chấp nhận việc lưu correlation với ID từ nguồn đó; trong một số trust boundary, cần bỏ hoàn toàn remote context.

## 6. Kiểm soát W3C Baggage từ nguồn không đáng tin

Baggage được inject qua các service boundary và có thể được downstream đọc. Vì vậy, baggage từ client hoặc tenant không đáng tin không được forward nguyên trạng.

### 6.1. Allow-list key

Chỉ cho phép các key có mục đích rõ ràng, giá trị giới hạn và không nhạy cảm, ví dụ:

- `workflow`: mã phiên bản quy trình từ tập giá trị được kiểm soát.
- `tenant-tier`: phân loại gói dịch vụ nếu được phép truyền nội bộ.
- `region-hint`: gợi ý định tuyến không mang quyền hạn bảo mật.

Không cho phép key tùy ý trở thành metadata toàn hệ thống. Không đưa token, cookie, user email, số điện thoại, dữ liệu thanh toán hoặc quyền truy cập vào baggage.

### 6.2. Chỉ forward các giá trị đã xác thực

Ở ingress, đọc baggage đã extract, xác thực key và value theo policy rồi tạo baggage mới chỉ gồm các phần tử được cho phép. Không dựa vào baggage để xác định danh tính hoặc quyền của người dùng; các quyết định đó phải dựa trên cơ chế authentication/authorization.

Ví dụ minh họa lọc một giá trị đã biết:

```java
Baggage incomingBaggage = Baggage.fromContext(extracted);
String workflow = incomingBaggage.getEntryValue("workflow");

Baggage.Builder safeBuilder = Baggage.builder();
if ("checkout-v2".equals(workflow) || "checkout-v3".equals(workflow)) {
    safeBuilder.put("workflow", workflow);
}

Context safeContext = safeBuilder.build().storeInContext(Context.root());
```

Ví dụ chỉ minh họa allow-list cho một key. Hệ thống thực tế cần xử lý nhiều key, giới hạn kích thước và chuẩn hóa value. Nếu ingress đã quyết định bắt đầu root trace mới, có thể gắn baggage đã lọc vào context của root span mới như sau:

```java
Span rootSpan = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER)
    .setNoParent()
    .startSpan();

try (Scope scope = rootSpan.storeInContext(safeContext).makeCurrent()) {
    orderService.submit(request);
} finally {
    rootSpan.end();
}
```

Như vậy, baggage được allow-list vẫn có thể đi theo công việc nội bộ, còn root span không kế thừa remote parent đã bị từ chối. Nếu policy yêu cầu bỏ toàn bộ baggage từ ingress, dùng context nền sạch thay vì tạo `safeContext` từ các giá trị đầu vào.

### 6.3. Giới hạn kích thước và logging

Baggage làm tăng kích thước headers. Giới hạn số key, độ dài value và tổng kích thước. Không log nguyên header `baggage` hoặc `tracestate`, vì chúng có thể chứa dữ liệu nội bộ hoặc giá trị không được phép.

## 7. Trust boundary và sampling

Parent-based sampler thường xem xét trạng thái sampled của remote parent. Nếu một public client có thể tự đặt sampled flag và hệ thống tin flag đó, lượng span được ghi có thể tăng ngoài dự kiến.

Tại ingress không tin cậy, có thể bắt đầu root span mới để sampler nội bộ quyết định sampling thay vì kế thừa quyết định từ remote parent. Nếu cần liên hệ, dùng link khi policy cho phép. Với service nội bộ đã xác thực, tiếp tục parent context thường giúp trace xuyên dịch vụ nhất quán.

Tail sampling ở Collector có thể chọn giữ trace dựa trên lỗi hoặc latency sau khi nhận dữ liệu. Tuy nhiên, nó không loại bỏ yêu cầu kiểm soát remote parent ở ingress và cần Collector nhận đủ span của cùng trace.

Sampling không phải kiểm soát bảo mật. Không dùng trace flags để cấp quyền, giới hạn truy cập hoặc xác định độ tin cậy của request.

## 8. Các nguyên nhân khiến context bị thiếu hoặc bị thay đổi

| Vị trí | Vấn đề có thể xảy ra | Cách kiểm tra |
|---|---|---|
| Client | HTTP client chưa được instrument hoặc không inject. | Kiểm tra Java agent, client library và outgoing headers trong môi trường test. |
| Proxy/gateway | Header bị xóa, lọc hoặc không forward. | Kiểm tra policy allow-list headers và request ở hai phía proxy. |
| Server | Không bật instrumentation hoặc dùng propagator khác. | Kiểm tra server instrumentation, SDK/agent và `OTEL_PROPAGATORS`. |
| Carrier adapter | Getter đọc sai key, sai kiểu hoặc không xử lý case-insensitive headers. | Kiểm thử getter với carrier thật của framework. |
| RPC | Metadata interceptor không được đăng ký hoặc không truyền context. | Kiểm tra client/server interceptor và metadata. |
| Messaging | Producer không ghi header hoặc consumer đọc sai kiểu byte/string. | Kiểm tra message headers và adapter của broker. |
| Async boundary | Context mất khi chuyển thread trong cùng JVM. | Kiểm tra executor wrapping hoặc instrumentation framework. |
| SDK/exporter | Span không được ghi hoặc không export. | Kiểm tra sampler, span processor, exporter logs và Collector. |

HTTP header names không phân biệt chữ hoa/chữ thường theo quy tắc HTTP. Một getter cho carrier tùy chỉnh cần tuân thủ semantics của transport; không giả định mọi `Map` đều tự xử lý điều này.

## 9. Phân biệt lỗi propagation với lỗi export

Các triệu chứng có thể giống nhau nhưng nguyên nhân khác nhau:

| Quan sát | Có thể là lỗi propagation? | Có thể là lỗi export? |
|---|---|---|
| Downstream tạo trace ID mới dù upstream có trace | Có, nếu header mất/invalid hoặc không extract. | Không nhất thiết. |
| Span có trace ID và parent đúng trong ứng dụng nhưng không thấy backend | Không nhất thiết. | Có, nếu exporter/Collector/backend lỗi hoặc sampling không ghi. |
| `SpanContext.isValid()` là false sau extract | Có, context thiếu hoặc invalid. | Chưa liên quan đến export. |
| Span context hợp lệ nhưng sampled flag false | Context vẫn có; sampling có thể không ghi span. | Có thể không có dữ liệu export do quyết định sampling. |
| Collector nhận span nhưng backend không truy vấn được | Không. | Có thể pipeline/exporter/backend/retention gặp vấn đề. |

Trong test, có thể quan sát `SpanContext` ngay sau extract và span được tạo trước exporter. Điều này giúp tách lỗi ở carrier/propagator khỏi lỗi ở SDK/export pipeline.

## 10. Ghi nhận chẩn đoán mà không tạo thêm rủi ro

Nếu cần theo dõi chất lượng propagation, có thể ghi counter hoặc log có cấu trúc với các outcome có tập giá trị hữu hạn:

| Outcome | Ý nghĩa |
|---|---|
| `accepted` | Remote context hợp lệ và được policy chấp nhận. |
| `missing` | Không có remote span context. |
| `present_but_not_extracted` | Có header propagation nhưng không có span context hợp lệ sau extract; có thể do malformed, không hỗ trợ định dạng hoặc carrier adapter. |
| `untrusted` | Context hợp lệ nhưng bị từ chối theo trust policy. |
| `unsampled` | Context hợp lệ nhưng sampled flag không bật. |

Các outcome này có thể dùng làm metric dimension nếu tập giá trị được cố định. Không gắn raw trace ID, raw baggage, raw header hoặc user ID làm metric label. Tránh log nguyên nội dung header để điều tra; chỉ ghi loại lỗi, protocol, ingress class và kết quả xử lý.

Không đếm `unsampled` như `invalid`. Hai trường hợp có ý nghĩa khác nhau và cần hành động vận hành khác nhau.

## 11. Kiểm thử context thiếu, sai và không đáng tin

Kiểm thử propagation nên bao gồm cả trường hợp bình thường và dữ liệu lỗi.

### 11.1. Trường hợp thiếu header

- Gửi request không có `traceparent`.
- Xác nhận extract không trả `SpanContext` hợp lệ.
- Xác nhận server tạo root span mới.
- Xác nhận request nghiệp vụ vẫn thành công.

### 11.2. Trường hợp header sai định dạng

Thử header bị cắt, trace ID toàn số 0, span ID sai độ dài hoặc ký tự không hợp lệ. Dùng propagator chuẩn; xác nhận không có remote parent hợp lệ và server bắt đầu trace mới theo policy. Không kiểm tra bằng parser tự viết trong production.

### 11.3. Trường hợp remote context hợp lệ nhưng không sampled

Inject một context hợp lệ với sampled flag không bật. Xác nhận `SpanContext.isValid()` vẫn đúng, `getTraceFlags().isSampled()` là false và hệ thống phân loại là `unsampled`, không phải `invalid`.

### 11.4. Trường hợp remote context hợp lệ nhưng không đáng tin

Gửi context có cú pháp hợp lệ từ ingress được đánh dấu untrusted. Xác nhận policy bắt đầu root span mới hoặc bỏ remote context. Nếu dùng link, xác nhận link chỉ được thêm khi policy cho phép.

### 11.5. Trường hợp baggage không được phép

Gửi baggage có key hợp lệ và key bị cấm. Xác nhận chỉ key allow-list được giữ lại; giá trị quá dài hoặc sai format bị loại bỏ theo policy; không có bí mật trong log hoặc downstream headers.

### 11.6. Trường hợp proxy và messaging

Kiểm thử proxy forward đầy đủ headers được phép và trường hợp proxy loại bỏ `traceparent`. Với messaging, kiểm tra producer/consumer giữ đúng encoding của headers và không nhầm byte array với String.

## 12. Quy trình xử lý tại ingress Java/Spring Boot

1. **Xác định trust class của ingress.** Phân biệt internal service, gateway quản lý, partner và public client.
2. **Extract bằng propagator chuẩn.** Dùng W3C propagator hoặc định dạng đã thống nhất; không tự parse headers.
3. **Kiểm tra kết quả extract.** Dùng `Span.fromContext(extracted).getSpanContext()` và `isValid()`; xem sampled flag riêng.
4. **Áp dụng trust policy.** Chỉ tiếp tục remote parent từ nguồn được chấp nhận; nếu từ chối, dùng root span rõ ràng.
5. **Lọc baggage.** Allow-list key/value, giới hạn kích thước và loại bỏ dữ liệu nhạy cảm.
6. **Tạo span.** Tiếp tục parent hoặc bắt đầu root theo quyết định; chỉ thêm link khi được phép.
7. **Ghi chẩn đoán tối thiểu.** Dùng outcome có cardinality thấp, không log toàn bộ headers.
8. **Kiểm thử end-to-end.** Xác minh trace ID, parent, sampled behavior, proxy và Collector.

Trong ứng dụng đã dùng Java agent, nhiều bước extract và tạo server span do agent thực hiện tự động. Khi cần trust policy đặc biệt, triển khai ở gateway hoặc middleware phù hợp với kiến trúc; không tạo thêm server span thủ công trùng với span của agent.

## 13. Những nhầm lẫn thường gặp

- **Không thấy trace trong backend nghĩa là không có context.** Có thể context hợp lệ nhưng không sampled hoặc exporter/Collector gặp lỗi.
- **Context không sampled là context invalid.** `isValid()` và sampled flag trả lời hai câu hỏi khác nhau.
- **Header đúng cú pháp là đáng tin.** Validation chỉ kiểm tra định dạng, không xác minh danh tính nguồn gửi.
- **Trace ID là credential.** Trace ID không được dùng để xác thực hoặc phân quyền.
- **Baggage có thể forward nguyên trạng.** Baggage cần allow-list, giới hạn kích thước và lọc tại trust boundary.
- **Khi từ chối remote parent có thể bỏ qua current context.** Cần dùng `setNoParent()` rõ ràng để tránh kế thừa context còn sót trên thread.
- **Span link và parent có cùng ngữ nghĩa.** Parent tạo quan hệ cây; link chỉ ghi nhận quan hệ với span khác.
- **Telemetry lỗi phải làm request thất bại.** Thiếu hoặc invalid context thường nên được xử lý bằng fallback observability, không làm gián đoạn nghiệp vụ.

## 14. Checklist tự đánh giá

- [ ] Tôi phân biệt missing, invalid, unsampled và untrusted context.
- [ ] Tôi dùng propagator chuẩn thay vì tự parse hoặc sửa `traceparent`.
- [ ] Tôi kiểm tra `SpanContext.isValid()` và `isRemote()` sau extract.
- [ ] Tôi kiểm tra sampled flag riêng với validity.
- [ ] Tôi tạo root span khi không có parent được chấp nhận và dùng `setNoParent()` rõ ràng.
- [ ] Tôi có trust policy cho internal service, gateway, partner và public client.
- [ ] Tôi chỉ dùng span link khi correlation được policy cho phép.
- [ ] Tôi allow-list baggage và loại bỏ dữ liệu nhạy cảm.
- [ ] Tôi phân biệt propagation failure với sampling/export failure.
- [ ] Tôi kiểm thử header thiếu, malformed, unsampled, untrusted, proxy và messaging.

## Kết luận

Context propagation cần xử lý cả tính hợp lệ lẫn độ tin cậy của dữ liệu nhận vào. Context thiếu hoặc sai định dạng thường được bỏ qua để tạo root span mới; context hợp lệ nhưng không sampled vẫn có thể mang trace identity và không nên bị phân loại là invalid. Context hợp lệ từ nguồn không đáng tin cần được xử lý theo trust policy: tiếp tục parent, bắt đầu trace mới hoặc giữ liên hệ bằng link khi được phép. Trong Java/Spring Boot, hãy dùng propagator chuẩn, kiểm tra `SpanContext`, lọc baggage, đặt `setNoParent()` khi chủ động từ chối remote parent và kiểm thử riêng propagation, sampling cùng export. Cách phân loại rõ ràng giúp hệ thống quan sát được request mà không để metadata bên ngoài chi phối trace nội bộ hoặc làm lộ dữ liệu.
