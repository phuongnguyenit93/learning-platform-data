# Lỗi trả về từ receiver, cơ chế thử lại và ngân sách đệm ở phía gửi

## Mục tiêu và bối cảnh

Ứng dụng đã instrument bằng OpenTelemetry nhưng Jaeger không hiển thị đủ trace. Nguyên nhân có thể nằm ở nhiều chặng: SDK không tạo span, sampler loại span, hàng đợi ở phía gửi bị đầy, exporter không kết nối được, Jaeger receiver từ chối request, pipeline phía Jaeger không chuyển tiếp được dữ liệu hoặc storage gặp lỗi. Để điều tra chính xác, cần hiểu phản hồi từ receiver có ý nghĩa gì, khi nào exporter nên thử lại và bộ đệm ở phía gửi có thể giữ dữ liệu trong bao lâu.

Jaeger v2 nhận trace qua OTLP và xử lý dữ liệu bằng pipeline dựa trên OpenTelemetry Collector. Phía ứng dụng thường có OpenTelemetry SDK, `BatchSpanProcessor` và OTLP exporter. Batch processor giữ span đã kết thúc trong một hàng đợi có giới hạn; exporter gom span thành request OTLP và gửi đến Jaeger. Khi nhận lỗi, exporter có thể thử lại theo chính sách của OTLP. Khi hàng đợi đầy hoặc ứng dụng dừng đột ngột, span chưa gửi có thể bị mất.

Bài học này tập trung vào bốn câu hỏi vận hành:

1. Receiver trả về loại phản hồi nào và phản hồi đó nói gì về trạng thái ingest?
2. Lỗi nào có thể thử lại, lỗi nào cần sửa cấu hình hoặc dữ liệu?
3. Hàng đợi phía gửi giữ được bao nhiêu span và chịu được gián đoạn bao lâu?
4. Làm sao phối hợp retry, batch, timeout và shutdown để giảm mất trace mà không tạo tải lặp quá mức?

## Luồng gửi trace và các ranh giới xác nhận

Một luồng phổ biến:

```mermaid
flowchart LR
    APP[Ứng dụng / instrumentation] --> SDK[OpenTelemetry SDK]
    SDK --> BSP[BatchSpanProcessor queue]
    BSP --> EXP[OTLP exporter]
    EXP -->|gRPC hoặc HTTP| REC[Jaeger v2 OTLP receiver]
    REC --> PROC[Jaeger Collector pipeline]
    PROC --> STOREEXP[Jaeger storage exporter]
    STOREEXP --> DB[(Trace storage)]
```

Mỗi ranh giới có trạng thái riêng:

- **Span được tạo:** instrumentation đã tạo span và span kết thúc. Nếu sampler loại span, nó không đi vào hàng đợi export.
- **Span được enqueue:** `BatchSpanProcessor` đã nhận span vào queue phía SDK. Đây là bộ đệm trong bộ nhớ của tiến trình ứng dụng.
- **Request được gửi:** exporter đã phát request OTLP qua mạng. Request có thể thất bại trước khi tới receiver.
- **Receiver phản hồi thành công:** receiver đã chấp nhận request theo ngữ nghĩa của pipeline đang chạy. Điều này không tự động chứng minh storage đã ghi bền vững.
- **Storage ghi thành công:** backend lưu trace và dữ liệu có thể được query theo cấu hình retention của backend.

Không nên gộp các trạng thái trên thành một khái niệm “đã gửi”. Ví dụ, SDK có thể đã bỏ span vì queue đầy dù Jaeger vẫn khỏe; hoặc Jaeger receiver có thể đã nhận request nhưng một tầng xử lý bất đồng bộ chưa ghi xong storage.

## Các dạng phản hồi từ OTLP receiver

OTLP hỗ trợ gRPC và HTTP. Với gRPC, exporter nhận status code cùng response message. Với HTTP, exporter nhận HTTP status code và nội dung response OTLP. Cần xem cả giao thức, status và nội dung response thay vì chỉ kiểm tra kết nối TCP.

### Thành công đầy đủ

Khi receiver chấp nhận toàn bộ span trong request, nó trả về response thành công theo giao thức. Đây là dấu hiệu exporter có thể hoàn tất request đó và loại batch tương ứng khỏi hàng đợi gửi. Tuy nhiên, mức đảm bảo dữ liệu sau response phụ thuộc pipeline và exporter phía Jaeger: nếu pipeline dùng queue hoặc xử lý nền, response có thể xác nhận dữ liệu đã được tiếp nhận vào pipeline chứ chưa phải ghi bền vững xuống storage.

### Thành công một phần (partial success)

OTLP có response `partial_success` cho trường hợp receiver chấp nhận một phần dữ liệu và từ chối phần còn lại. Response có thể chứa `rejected_spans` cùng `error_message` mô tả lý do. Đây là thông tin quan trọng vì một request đã có span được chấp nhận.

Exporter OTLP không được gửi lại toàn bộ request chỉ vì nhận `partial_success`: những span đã được chấp nhận có thể bị ghi lặp nếu gửi lại. Cần ghi nhận số span bị từ chối, đọc thông báo lỗi và xử lý nguyên nhân ở phía dữ liệu hoặc cấu hình. Partial success không giống một lỗi tạm thời khiến toàn bộ request chưa được chấp nhận.

### Lỗi tạm thời

Lỗi tạm thời cho biết request hiện không thể được xử lý nhưng có khả năng thành công nếu thử lại sau. Ví dụ thường gặp là receiver tạm quá tải, dịch vụ đang khởi động lại, kết nối bị gián đoạn, gateway trả lỗi 503 hoặc gRPC báo `UNAVAILABLE`. Tùy exporter và giao thức, HTTP 429/502/503/504 hoặc các lỗi vận chuyển tương ứng có thể được xem là retryable.

Khi gặp lỗi tạm thời, exporter có thể giữ request hiện tại và thử lại theo chính sách backoff. Nếu hết thời gian retry hoặc queue phía gửi đầy trước khi hệ thống phục hồi, dữ liệu vẫn có thể bị mất. Retry không tạo ra dung lượng bộ nhớ vô hạn.

### Lỗi vĩnh viễn hoặc lỗi cần sửa cấu hình

Một số lỗi không thể khắc phục bằng cách gửi lại cùng request. Ví dụ:

- Endpoint sai, DNS sai hoặc cổng không có receiver tương ứng.
- Giao thức không khớp, ví dụ dùng HTTP cho cổng gRPC.
- TLS certificate, CA, hostname hoặc thông tin xác thực không hợp lệ.
- Payload OTLP sai định dạng, không hợp lệ hoặc không tương thích.
- Tài khoản không có quyền gửi dữ liệu hoặc endpoint bị policy từ chối.
- Component hoặc signal không được receiver hỗ trợ.

Những lỗi này cần sửa endpoint, protocol, certificate, quyền truy cập hoặc instrumentation. Retry liên tục chỉ tiêu tốn CPU, network và thời gian, đồng thời có thể làm queue nhanh đầy hơn.

### Bảng phân loại nhanh

| Phản hồi hoặc triệu chứng | Cách hiểu | Hành động phù hợp |
|---|---|---|
| gRPC `OK` / HTTP 2xx, không có partial success | Request được chấp nhận | Xác nhận tiếp bằng metrics/exporter/storage và query trace. |
| OTLP `partial_success` | Một phần span bị từ chối | Không retry nguyên batch; ghi nhận `rejected_spans`, sửa nguyên nhân và kiểm tra dữ liệu. |
| gRPC `UNAVAILABLE` hoặc HTTP 503 | Thường là lỗi tạm thời | Thử lại có giới hạn, backoff và jitter; theo dõi queue. |
| HTTP 429 | Bị giới hạn lưu lượng | Tôn trọng `Retry-After` nếu có; giảm tốc độ gửi hoặc tăng năng lực nhận. |
| HTTP 400/415 hoặc lỗi decode | Request hoặc định dạng không hợp lệ | Sửa payload, Content-Type hoặc protocol; không retry mù. |
| HTTP 401/403 | Xác thực hoặc phân quyền thất bại | Sửa credential, token hoặc policy. |
| Connection refused / DNS failure | Không tới được receiver | Kiểm tra endpoint, DNS, cổng, Service và listener; retry chỉ hữu ích nếu lỗi thực sự tạm thời. |
| Timeout không rõ request đã được xử lý hay chưa | Kết quả chưa xác định | Retry có thể gửi trùng; đối chiếu trace ID/span ID và log/metrics ở receiver. |

Đây là cách phân loại vận hành, không phải bảng ánh xạ tuyệt đối cho mọi exporter. Cần xem implementation OTLP exporter, status code thực tế và response body. Một status như `RESOURCE_EXHAUSTED` có thể phản ánh quá tải tạm thời hoặc giới hạn không thể vượt qua nếu không thay đổi cấu hình.

## Retry trong OTLP exporter

Retry giúp vượt qua gián đoạn ngắn như rolling restart, mất mạng tạm thời hoặc receiver quá tải. Một exporter tuân thủ OTLP sử dụng phân loại lỗi để quyết định có thử lại hay không. Lỗi tạm thời có thể được retry; lỗi vĩnh viễn và response partial success không được xử lý như một request chưa từng được chấp nhận.

### Exponential backoff và jitter

Nếu gửi lại ngay lập tức, nhiều ứng dụng cùng gặp lỗi có thể đồng loạt retry và tạo thêm tải lên receiver vừa phục hồi. Exponential backoff tăng khoảng chờ sau mỗi lần thất bại; jitter thêm độ ngẫu nhiên để phân tán các lần retry.

Ví dụ minh họa với thời gian chờ tăng dần và có jitter:

```text
Lần gửi đầu:        t = 0 s
Thử lại lần 1:      sau khoảng 1 s
Thử lại lần 2:      sau khoảng 2 s
Thử lại lần 3:      sau khoảng 4 s
Thử lại lần 4:      sau khoảng 8 s
...                 cho đến giới hạn retry/time budget
```

Các con số trên chỉ minh họa cách tăng backoff; giá trị thực tế do exporter và cấu hình quyết định. Khi response HTTP có `Retry-After`, exporter có thể sử dụng hướng dẫn thời gian chờ từ server theo quy tắc giao thức.

### Giới hạn thời gian retry

Retry phải có giới hạn. Một request có thể được thử lại trong khoảng thời gian tối đa; khi hết thời gian, exporter cần trả lỗi cho tầng gọi hoặc bỏ request theo chính sách implementation. Giới hạn này ngăn một batch giữ tài nguyên vô thời hạn.

Timeout export và retry budget có quan hệ với nhau nhưng không đồng nghĩa:

- **Export timeout** giới hạn thời gian cho một lần export hoặc một thao tác export theo API SDK.
- **Retry budget/max elapsed time** giới hạn khoảng thời gian tổng mà exporter dành cho các lần thử lại một request.
- **Schedule delay** quyết định thời gian batch processor chờ gom span trước khi bắt đầu export.
- **Queue capacity** giới hạn số span chờ trong bộ nhớ phía SDK.

Tên tùy chọn retry cụ thể khác nhau theo ngôn ngữ và implementation. Không giả định mọi SDK đều cho phép đặt mọi tham số retry bằng cùng một biến môi trường. Hãy kiểm tra tài liệu exporter của ngôn ngữ ứng dụng.

### Tránh retry gây trùng hoặc khuếch đại tải

Nếu receiver đã xử lý request nhưng response bị mất trên đường về, exporter không biết request đã được lưu hay chưa. Thử lại có thể gửi cùng span lần nữa. OTLP không cung cấp một cam kết exactly-once chung cho mọi tuyến ingest và backend. Dùng `trace_id`/`span_id` ổn định giúp điều tra và nhận diện bản ghi lặp, nhưng không nên mặc định mọi storage backend đều deduplicate theo cùng một cách.

Khi receiver trả partial success, không gửi lại toàn bộ request vì có span đã được nhận. Khi receiver trả lỗi tạm thời rõ ràng, retry có backoff. Khi không rõ kết quả do timeout hoặc connection reset, cần cân nhắc khả năng duplicate và dùng metrics/log để xác định trạng thái phía nhận.

## Hàng đợi phía gửi trong BatchSpanProcessor

`BatchSpanProcessor` (BSP) là thành phần SDK gom các span đã kết thúc trước khi gọi exporter. BSP thường có queue giới hạn, batch size, schedule delay và export timeout. Các span được đưa vào queue trong bộ nhớ của ứng dụng; một worker lấy span ra thành batch và gửi đi.

Các tham số chuẩn thường dùng qua biến môi trường OpenTelemetry gồm:

| Biến | Mục đích | Giá trị mặc định theo đặc tả BSP phổ biến |
|---|---|---:|
| `OTEL_BSP_MAX_QUEUE_SIZE` | Số span tối đa chờ trong queue | `2048` |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | Số span tối đa trong một batch export | `512` |
| `OTEL_BSP_SCHEDULE_DELAY` | Khoảng chờ tối đa trước khi export batch theo lịch | `5000` ms |
| `OTEL_BSP_EXPORT_TIMEOUT` | Thời gian giới hạn cho export batch | `30000` ms |

Các SDK có thể có khác biệt về cách hỗ trợ hoặc cấu hình; kiểm tra implementation ngôn ngữ đang dùng. `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT` hoặc `OTEL_EXPORTER_OTLP_TIMEOUT` điều khiển timeout của OTLP exporter theo đặc tả exporter, không thay thế queue size hay schedule delay của BSP.

### Điều gì xảy ra khi queue đầy?

Queue có giới hạn để ứng dụng không tăng bộ nhớ vô hạn khi receiver chậm hoặc mất kết nối. Nếu tốc độ tạo span vượt tốc độ export trong thời gian đủ lâu, queue tăng dần. Khi queue đạt giới hạn, BSP không thể giữ thêm span; span mới có thể bị drop và SDK có thể phát cảnh báo hoặc metric/log tương ứng tùy implementation.

Điều này có nghĩa queue size là ngân sách chịu gián đoạn. Tăng queue giúp hấp thụ burst hoặc outage dài hơn, nhưng tiêu thụ thêm RAM và không giải quyết tình trạng receiver luôn chậm hơn nguồn gửi. Nếu tốc độ export trung bình thấp hơn tốc độ span đầu vào, queue cuối cùng vẫn sẽ đầy dù được tăng lớn.

### Batch size không phải queue size

`MAX_EXPORT_BATCH_SIZE` giới hạn số span được lấy ra trong một lần export. `MAX_QUEUE_SIZE` giới hạn tổng số span đang chờ trong BSP. Ví dụ queue có thể giữ 2048 span trong khi mỗi request export tối đa 512 span. Nếu batch size đặt bằng queue size, exporter có thể tạo request lớn hơn, tăng bộ nhớ tạm và độ trễ xử lý khi receiver hoặc network không đáp ứng tốt.

Batch size cần phù hợp với giới hạn request, kích thước trung bình span, thông lượng và khả năng receiver. Batch lớn giảm overhead trên mỗi span nhưng có thể làm request nặng, tăng latency và làm một lần thất bại ảnh hưởng nhiều span hơn.

## Tính ngân sách đệm phía gửi

Không nên chọn queue size chỉ dựa trên giá trị mặc định. Hãy ước lượng lưu lượng span đỉnh, thời gian gián đoạn muốn chịu được, tốc độ export còn lại trong lúc suy giảm và kích thước span.

### Ước lượng số span cần giữ

Gọi:

- \(\lambda\): tốc độ span được tạo và đưa vào queue, tính bằng span/giây.
- \(\mu\): tốc độ span exporter có thể gửi thành công, tính bằng span/giây.
- \(Q\): số slot span trong queue.
- \(T\): thời gian gián đoạn cần hấp thụ, tính bằng giây.

Nếu receiver hoàn toàn không nhận dữ liệu trong thời gian \(T\), queue cần ít nhất:

\[
Q \geq \lambda T
\]

Nếu exporter vẫn gửi được nhưng chậm hơn nguồn, backlog tăng với tốc độ xấp xỉ:

\[
\Delta = \max(\lambda - \mu, 0)
\]

Thời gian gần đúng trước khi queue đầy là:

\[
T_{full} \approx \frac{Q_{free}}{\lambda - \mu}
\quad \text{khi } \lambda > \mu
\]

Trong đó \(Q_{free}\) là số slot còn trống tại thời điểm bắt đầu sự cố. Công thức là ước lượng lưu lượng trung bình; production cần dùng peak rate, burst, phân bố kích thước span và safety margin.

### Ví dụ tính queue

Một dịch vụ tạo trung bình 300 span/giây. Muốn chịu được outage OTLP kéo dài 20 giây, giả sử không gửi được span nào trong thời gian đó:

\[
Q \geq 300 \times 20 = 6000\;\text{span}
\]

Queue mặc định 2048 span chỉ hấp thụ được khoảng:

\[
T \approx \frac{2048}{300} \approx 6.8\;\text{giây}
\]

Đây là giới hạn lý thuyết khi queue bắt đầu trống và không có batch đang export. Thực tế cần tính thêm batch đang xử lý, burst, khoảng dừng, memory overhead và các queue khác trong ứng dụng.

### Ước lượng bộ nhớ

Nếu kích thước span trung bình sau khi được SDK biểu diễn trong bộ nhớ là \(S\) byte, bộ nhớ dữ liệu thô của queue xấp xỉ:

\[
M_{queue} \approx Q \times S
\]

Ví dụ, 6000 span với kích thước trung bình 2 KiB cần khoảng 11.7 MiB dữ liệu span trước khi tính object overhead, thuộc tính, allocator, batch đang export và các cấu trúc khác. Vì vậy, dung lượng RAM thực tế sẽ cao hơn phép nhân đơn giản này. Nên đo trong ứng dụng thật và dùng phân vị kích thước span thay vì chỉ lấy trung bình thấp.

### Tốc độ phục hồi và thời gian xả backlog

Sau khi Jaeger phục hồi, exporter phải gửi nhanh hơn tốc độ tạo span để queue giảm. Nếu tốc độ export là \(\mu\) và tốc độ tạo span là \(\lambda\), với \(\mu > \lambda\), thời gian gần đúng để xả backlog (B) là:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

Ví dụ queue còn 6000 span, ứng dụng vẫn tạo 300 span/giây và exporter phục hồi lên 900 span/giây:

\[
T_{drain} \approx \frac{6000}{900 - 300} = 10\;\text{giây}
\]

Nếu \(\mu \leq \lambda\), backlog không giảm. Cần tăng năng lực receiver/exporter, giảm tốc độ span có kiểm soát, điều chỉnh sampling hoặc scale backend. Tăng queue chỉ trì hoãn thời điểm drop.

## Phối hợp queue, retry và timeout

Queue, retry và timeout giải quyết các vấn đề khác nhau. Queue hấp thụ chênh lệch tốc độ trong bộ nhớ; retry xử lý lỗi tạm thời của một request; timeout giới hạn thời gian chờ; batch giảm overhead. Nếu chỉ tăng một tham số mà bỏ qua các tham số còn lại, hệ thống có thể vẫn mất span.

| Tham số | Tăng lên sẽ giúp | Tác dụng phụ cần cân nhắc |
|---|---|---|
| Queue size | Giữ được nhiều span hơn khi receiver chậm | Tăng RAM; queue đầy muộn hơn nhưng không loại bỏ overload kéo dài. |
| Batch size | Giảm số request và overhead giao thức | Request lớn hơn, memory tạm cao hơn, có thể tăng latency và phạm vi ảnh hưởng khi lỗi. |
| Schedule delay | Gom được nhiều span trước khi export | Tăng độ trễ trước khi trace rời ứng dụng. |
| Export timeout | Cho phép export lâu hơn | Worker có thể bị chiếm lâu, backlog tăng và shutdown kéo dài. |
| Retry budget | Chịu được gián đoạn dài hơn | Giữ request/tài nguyên lâu hơn; có thể tăng duplicate hoặc kéo dài thời gian drain. |

Một cấu hình vận hành hợp lý thường có:

- Queue đủ cho outage mục tiêu đã tính toán, với giới hạn RAM rõ ràng.
- Batch size nhỏ hơn queue size và phù hợp với kích thước request receiver chấp nhận.
- Schedule delay phù hợp yêu cầu độ trễ của tracing.
- Timeout lớn hơn thời gian export bình thường ở phân vị cao nhưng có giới hạn.
- Retry có backoff, jitter và giới hạn thời gian; không retry permanent error hoặc partial success.
- Metric/alert cho dropped spans, queue utilization, export failures và receiver refused spans.

## Flush và shutdown của ứng dụng

Khi ứng dụng dừng, BSP có thể còn span trong queue. SDK cung cấp thao tác `ForceFlush` và `Shutdown` tùy ngôn ngữ để yêu cầu export các span đang chờ và đóng provider. Nên gọi shutdown có giới hạn thời gian trong graceful shutdown path trước khi process thoát.

Ví dụ khái quát trong Go:

```go
ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
defer cancel()

if err := tracerProvider.Shutdown(ctx); err != nil {
    logger.Error("shutdown tracing provider", "error", err)
}
```

Đoạn mã minh họa cần được tích hợp vào lifecycle thực tế của ứng dụng. Shutdown chỉ có thể cố gắng export các span còn trong queue trong khoảng thời gian được cấp. Nếu receiver không truy cập được hoặc exporter hết retry budget, các span chưa gửi vẫn có thể mất. Không nên chờ vô hạn trong shutdown vì sẽ làm ứng dụng không thể dừng đúng hạn.

Với Kubernetes, `terminationGracePeriodSeconds` phải đủ cho ứng dụng nhận tín hiệu dừng, ngừng nhận request mới, flush telemetry và thoát. Nếu grace period ngắn hơn export timeout hoặc thời gian flush, Pod có thể bị kill trước khi queue được xả hết. Cần tính đồng thời shutdown deadline, timeout của exporter và thời gian chờ của orchestration.

## Chẩn đoán mất span từ phía gửi đến Jaeger

Hãy kiểm tra theo thứ tự từ nguồn phát đến receiver và storage:

1. **Span có được tạo không?** Xác nhận instrumentation chạy, span kết thúc và sampler không loại span.
2. **Queue có nhận span không?** Kiểm tra cấu hình BSP, log/metric dropped spans và queue utilization nếu SDK cung cấp.
3. **Exporter có gửi không?** Kiểm tra endpoint, protocol, TLS, headers, timeout và lỗi retry.
4. **Receiver phản hồi gì?** Phân biệt success, partial success, transient error và permanent error; lưu lại status/message.
5. **Pipeline Jaeger có xử lý không?** Kiểm tra processor filter/sampling, memory limiter, exporter queue và lỗi ghi storage.
6. **Query có đọc đúng không?** Kiểm tra service name, trace ID, time range, retention và backend mà query đang dùng.

Các metric Collector thường giúp định vị:

| Metric | Câu hỏi cần trả lời |
|---|---|
| `otelcol_receiver_accepted_spans` | Receiver đã chấp nhận bao nhiêu span? |
| `otelcol_receiver_refused_spans` | Receiver từ chối bao nhiêu span? |
| `otelcol_exporter_sent_spans` | Exporter phía Jaeger đã gửi/ghi thành công bao nhiêu span theo ngữ nghĩa component? |
| `otelcol_exporter_send_failed_spans` | Có bao nhiêu span export thất bại? |

Tên metric và nhãn có thể thay đổi theo phiên bản Collector framework được đóng gói. Hãy xem `/metrics` của đúng image đang chạy và đối chiếu log component. Ở phía ứng dụng, tên metric queue/drop phụ thuộc SDK và ngôn ngữ; không giả định mọi SDK đều phát cùng một metric.

### Ma trận triệu chứng và hướng xử lý

| Triệu chứng | Nơi kiểm tra đầu tiên | Hành động |
|---|---|---|
| Không có trace nào từ một service | SDK, sampler, endpoint | Xác nhận span được tạo, sampler giữ span và exporter trỏ đúng Jaeger OTLP receiver. |
| Queue tăng liên tục | BSP queue, export rate và receiver latency | Kiểm tra lỗi retry, receiver capacity và batch; scale hoặc giảm tải có kiểm soát. |
| SDK báo queue full/dropped spans | BSP max queue size và RAM process | Tính lại queue budget; tăng chỉ khi có RAM và thời gian outage mục tiêu hợp lý. |
| Nhiều lỗi `UNAVAILABLE`/HTTP 503 | Receiver, network, overload | Dùng backoff; kiểm tra restart, CPU/memory, connection limit và storage back-pressure. |
| Partial success có rejected spans | Receiver response và payload | Không retry nguyên batch; xác định lý do từ chối và sửa span/attributes hoặc giới hạn. |
| HTTP 401/403 hoặc TLS error | Auth/TLS config | Sửa credential, CA, hostname, token hoặc policy. |
| Export timeout rồi trace có thể xuất hiện lặp | Đường phản hồi và storage | Đối chiếu trace ID/span ID; đánh giá retry sau kết quả không xác định. |
| Receiver accepted tăng nhưng UI thiếu trace | Pipeline, storage exporter và query | Kiểm tra processor, queue/export error, storage alias, retention và time range. |
| Mất span khi restart hoặc deploy | SDK shutdown và orchestration grace period | Flush/shutdown có timeout; tăng grace period phù hợp và giám sát flush failure. |

## Ví dụ thiết lập BSP queue ở phía ứng dụng

Các biến sau là ví dụ theo tên biến chuẩn của OpenTelemetry Batch Span Processor. Cần kiểm tra SDK ngôn ngữ ứng dụng hỗ trợ biến nào và đơn vị thời gian.

```bash
export OTEL_BSP_MAX_QUEUE_SIZE=8192
export OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
export OTEL_BSP_SCHEDULE_DELAY=2000
export OTEL_BSP_EXPORT_TIMEOUT=10000
export OTEL_EXPORTER_OTLP_TRACES_TIMEOUT=10000
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger:4318/v1/traces
export OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
```

Ví dụ này tăng queue lên 8192 span, export batch tối đa 512 span và rút schedule delay xuống 2 giây. Các giá trị chỉ minh họa cho tải giả định; trước khi áp dụng cần tính RAM, peak span rate, thời gian outage mục tiêu và khả năng nhận của Jaeger. Timeout 10 giây cũng không có nghĩa exporter sẽ giữ request vô hạn; retry budget của implementation vẫn là giới hạn riêng.

Khi dùng Docker Compose, truyền các biến vào container ứng dụng tạo span, không phải chỉ vào container Jaeger. BSP nằm trong tiến trình gửi. Jaeger receiver không thể tăng queue của SDK từ phía server.

## Những sai lầm thường gặp

- **Retry mọi lỗi:** lỗi cấu hình, authentication hoặc payload sai không tự hết khi gửi lại.
- **Retry partial success:** có thể gửi lặp span đã được receiver chấp nhận.
- **Coi receiver success là storage durable:** pipeline có queue hoặc batch bất đồng bộ có thể xác nhận trước khi backend ghi xong.
- **Tăng queue không tính RAM:** mỗi process có thể giữ hàng nghìn span; nhiều replica nhân tổng bộ nhớ lên đáng kể.
- **Tăng batch size bằng queue size:** request quá lớn làm tăng memory tạm và phạm vi ảnh hưởng khi thất bại.
- **Không đo tốc độ phục hồi:** nếu exporter sau outage không nhanh hơn tốc độ tạo span, backlog không thể giảm.
- **Không flush khi shutdown:** queue trong RAM mất khi process bị kill.
- **Nhầm queue SDK với queue Collector:** hai bộ đệm nằm ở hai process khác nhau, có giới hạn và cơ chế back-pressure khác nhau.
- **Giả định exactly-once:** timeout sau khi server đã xử lý có thể dẫn đến retry và duplicate.

## Checklist vận hành

- [ ] Xác định rõ SDK, BSP và OTLP exporter đang dùng ở phía gửi.
- [ ] Ghi nhận receiver response status và partial success details.
- [ ] Retry chỉ cho lỗi tạm thời, có backoff/jitter và giới hạn thời gian.
- [ ] Không retry nguyên request khi response là partial success.
- [ ] Tính queue size theo peak span rate và outage mục tiêu.
- [ ] Ước lượng RAM queue bằng kích thước span thực tế và overhead.
- [ ] Đảm bảo tốc độ export sau phục hồi lớn hơn tốc độ span đầu vào.
- [ ] Đặt batch size, schedule delay và export timeout theo SLO và năng lực receiver.
- [ ] Gọi ForceFlush/Shutdown trong graceful shutdown với deadline phù hợp.
- [ ] Theo dõi dropped/refused spans, exporter failures, queue và storage health.
- [ ] Xác minh trace bằng trace ID trong Jaeger UI sau khi gửi thử.

## Ghi nhớ

Receiver response cho biết trạng thái của request OTLP, nhưng cần phân biệt success đầy đủ, partial success, lỗi tạm thời và lỗi vĩnh viễn. Chỉ lỗi tạm thời mới phù hợp với retry; retry cần backoff, jitter và giới hạn thời gian. Partial success không được gửi lại nguyên batch vì một phần span đã được chấp nhận.

Ở phía gửi, BatchSpanProcessor giữ span trong queue RAM có giới hạn. Queue size quyết định khả năng chịu outage, batch size quyết định lượng span mỗi lần export, còn timeout và retry budget giới hạn thời gian chờ. Hãy tính queue theo peak span rate, outage mục tiêu, kích thước span và năng lực drain sau phục hồi. Cuối cùng, flush/shutdown đúng cách và kiểm tra metrics ở cả sender lẫn Jaeger để xác định chính xác tầng làm mất dữ liệu.

## Tài liệu tham khảo

- [OpenTelemetry Protocol – OTLP Specification](https://opentelemetry.io/docs/specs/otlp/): response, partial success và hành vi export theo giao thức.
- [OpenTelemetry Protocol – Exporter](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): retry, timeout, backoff và cấu hình OTLP exporter.
- [OpenTelemetry SDK – Batch Span Processor](https://opentelemetry.io/docs/specs/otel/trace/sdk/): queue, batch size, schedule delay, export timeout và shutdown.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queue, retry, back-pressure và giới hạn bảo vệ Collector.
- [Jaeger v2 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/): xác nhận ingest, queue của storage exporter và giới hạn độ bền dữ liệu.
- [Jaeger v2 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): metric receiver/exporter và theo dõi lỗi ingest.
