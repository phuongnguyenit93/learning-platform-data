# Lọc span, sự kiện và nguy cơ làm đứt quan hệ trong trace

## Mục tiêu và bối cảnh

Một hệ thống phân tán có thể tạo ra lượng trace rất lớn. Trong dữ liệu đó có các request health check lặp lại, span nội bộ ít giá trị, event chẩn đoán quá chi tiết hoặc thuộc tính nhạy cảm không nên lưu. OpenTelemetry Collector cung cấp processor để lọc và biến đổi telemetry trước khi ghi vào backend. Jaeger v2 chạy trên Collector framework và có Filter Processor trong bản phân phối tiêu chuẩn, vì vậy có thể áp dụng quy tắc lọc ngay trên pipeline ingest.

Lọc trace cần thận trọng vì trace là một cấu trúc có quan hệ. Mỗi span có `trace_id`, `span_id`, `parent_span_id`, resource, attributes và có thể chứa các span event. Nếu loại một span cha nhưng vẫn giữ span con, dữ liệu còn lại có thể mất quan hệ parent-child. Jaeger v2 cũng cảnh báo Filter Processor có thể làm trace bị đứt. Ngược lại, loại một span event thường chỉ làm mất chi tiết bên trong span; nếu tất cả event bị loại, span vẫn được giữ.

Bài học này giải thích cách lọc span và span event bằng OpenTelemetry Transformation Language (OTTL), cách phân biệt lọc với redaction và sampling, cách đặt processor trong pipeline Jaeger v2, cùng quy trình kiểm chứng để không làm sai lệch trace khi giảm dữ liệu.

## Trace gồm các lớp dữ liệu có quan hệ

Một trace không chỉ là danh sách span độc lập. Dữ liệu có cấu trúc phân cấp:

```text
Resource
  └── Instrumentation Scope
        └── Span
              ├── Attributes
              ├── Events
              └── Links
```

| Thành phần | Vai trò | Hệ quả nếu bị lọc |
|---|---|---|
| Resource | Mô tả nguồn phát như `service.name`, version, pod hoặc namespace | Lọc ở cấp resource có thể loại toàn bộ span thuộc resource đó. |
| Instrumentation scope | Mô tả thư viện hoặc instrumentation phát span | Lọc ở cấp scope có thể loại các span thuộc scope tương ứng. |
| Span | Đại diện thao tác; có trace ID, span ID và quan hệ parent | Loại span có thể để lại span con tham chiếu đến parent không còn tồn tại. |
| Span attributes | Thuộc tính mô tả request, database, messaging hoặc nghiệp vụ | Có thể xóa/biến đổi riêng mà vẫn giữ span. |
| Span event | Sự kiện có timestamp bên trong vòng đời span, ví dụ exception | Loại event làm mất chi tiết; span vẫn có thể được giữ. |
| Span link | Liên kết đến span khác, thường dùng cho quan hệ bất đồng bộ hoặc fan-in | Nếu span được liên kết bị loại, link còn lại có thể trỏ đến dữ liệu không có trong trace được lưu. |

Các trường định danh quan trọng:

- `trace_id` xác định trace.
- `span_id` xác định span.
- `parent_span_id` xác định span cha trong mô hình cây.
- `links` biểu diễn quan hệ bổ sung không nhất thiết là parent-child.
- `service.name` xác định dịch vụ phát span và được Jaeger dùng để nhóm dữ liệu theo service.

Filter Processor chỉ loại telemetry theo điều kiện. Nó không tự tìm span con để xóa theo, không tự chọn parent mới và không viết lại `parent_span_id` để sửa cấu trúc cây. Vì vậy, một quy tắc lọc span phải được đánh giá theo toàn bộ quan hệ trace, không chỉ theo tên hoặc attribute của span đang xét.

## Lọc span và lọc span event khác nhau thế nào?

Filter Processor hỗ trợ điều kiện trên nhiều ngữ cảnh OTTL. Với trace, các ngữ cảnh gồm resource, scope, span và span event. Dữ liệu được đánh giá theo thứ bậc từ mức cao xuống mức thấp.

| Loại điều kiện | Dữ liệu bị loại khi điều kiện khớp | Điều gì còn lại? |
|---|---|---|
| Resource | Toàn bộ dữ liệu thuộc resource đó | Resource và các span/event bên dưới không đi tiếp. |
| Scope | Dữ liệu thuộc instrumentation scope tương ứng | Các scope khác của resource vẫn có thể tiếp tục. |
| Span | Span khớp điều kiện | Các span khác trong trace vẫn có thể tiếp tục; quan hệ cha-con có thể bị đứt. |
| Span event | Chỉ event khớp điều kiện | Span cha vẫn còn; các event không khớp vẫn được giữ. |

Nếu một span bị loại ở cấp span, processor không tiếp tục đánh giá điều kiện span event cho span đó. Nếu tất cả span event của một span bị loại, span vẫn được giữ nguyên. Đây là điểm quan trọng khi cần xóa event chẩn đoán hoặc exception detail nhưng vẫn muốn giữ thời lượng, status và quan hệ span.

Các điều kiện trong danh sách lọc được kết hợp theo OR: chỉ cần một điều kiện khớp là telemetry tương ứng bị loại. Nếu muốn kết hợp nhiều tiêu chí cho cùng một quyết định, hãy dùng `and`, `or` và dấu ngoặc ngay trong một biểu thức OTTL.

## OTTL và Filter Processor trong Jaeger v2

OpenTelemetry Transformation Language (OTTL) là ngôn ngữ biểu thức dùng để đọc và biến đổi telemetry. Filter Processor dùng OTTL để quyết định loại resource, span hoặc span event. Những trường thường dùng khi lọc trace gồm:

- `resource.attributes["service.name"]`: tên service phát dữ liệu.
- `span.name`: tên operation.
- `span.kind`: loại span như server, client, internal, producer hoặc consumer.
- `span.status.code`: trạng thái span.
- `span.attributes["http.route"]`: route template của HTTP request nếu instrumentation cung cấp.
- `span.attributes["http.response.status_code"]`: mã HTTP response nếu có.
- `spanevent.name`: tên span event.
- `spanevent.attributes[...]`: thuộc tính của event.

Tên semantic convention và kiểu dữ liệu có thể thay đổi theo phiên bản instrumentation. Trước khi viết rule, hãy xem attribute thực tế trong trace mẫu và xác nhận kiểu của giá trị. Không giả định mọi thư viện đều phát cùng một key.

Jaeger v2.23 liệt kê Filter Processor trong nhóm OpenTelemetry components được đóng gói. Tuy nhiên, cấu hình Filter Processor phụ thuộc phiên bản Collector/Contrib mà binary Jaeger đang sử dụng. Các bản mới hỗ trợ `trace_conditions` với context inference; cấu hình cũ dùng `traces.span` và `traces.spanevent` vẫn được duy trì để tương thích trong các phiên bản hỗ trợ. Hãy đối chiếu tài liệu của đúng bản Jaeger và kiểm tra cấu hình trước khi rollout.

## Ví dụ: loại health-check span và một event không cần thiết

Ví dụ dưới đây dùng cú pháp Filter Processor có context inference (`trace_conditions`). Điều kiện span loại các span health check; điều kiện span event loại event chẩn đoán tên `debug.marker`.

```yaml
processors:
  filter/drop_noise:
    error_mode: ignore
    trace_conditions:
      - span.attributes["http.route"] == "/health"
      - span.name == "GET /health"
      - spanevent.name == "debug.marker"
```

Vì các điều kiện là OR:

- Span có `http.route` bằng `/health` bị loại.
- Span có tên `GET /health` bị loại.
- Span event có tên `debug.marker` bị loại, còn span chứa event đó vẫn được giữ.

Hai điều kiện đầu đánh giá ở ngữ cảnh span; điều kiện cuối đánh giá ở ngữ cảnh span event. Nếu một span khớp điều kiện span, processor loại span trước và không kiểm tra event của span đó.

Nếu Collector framework trong image chưa hỗ trợ cú pháp context inference, cấu hình legacy tương đương có thể có dạng:

```yaml
processors:
  filter/drop_noise:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
        - 'name == "GET /health"'
      spanevent:
        - 'name == "debug.marker"'
```

Hai cách trên là các dạng cấu hình thay thế cho cùng mục đích; không khai báo cả hai cùng lúc. Cú pháp legacy đặt biểu thức trong context span hoặc spanevent nên trường không cần prefix `span.`/`spanevent.`. Kiểm tra schema và phiên bản component trước khi chọn dạng cấu hình.

## Gắn processor vào pipeline Jaeger v2

Khai báo processor chưa đủ để nó chạy. Cần tham chiếu processor trong `service.pipelines.traces.processors`. Ví dụ sau nhận OTLP, giới hạn bộ nhớ, lọc span/event rồi ghi vào storage:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 80
    spike_limit_percentage: 25
  filter/drop_noise:
    error_mode: ignore
    trace_conditions:
      - span.attributes["http.route"] == "/health"
      - spanevent.name == "debug.marker"
  batch:
    timeout: 5s

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_noise, batch]
      exporters: [jaeger_storage_exporter]
```

Trong pipeline này, dữ liệu đi qua processor theo đúng thứ tự khai báo:

1. `memory_limiter` bảo vệ tiến trình khi bộ nhớ tăng.
2. `filter/drop_noise` loại span/event khớp điều kiện.
3. `batch` gom dữ liệu còn lại trước khi export.
4. `jaeger_storage_exporter` ghi dữ liệu vào backend `local_memory`.

Đây là cấu hình minh họa cho môi trường thử nghiệm. `local_memory` không bền vững khi tiến trình dừng. Trong production, thay storage bằng backend phù hợp và kiểm tra cấu hình durability của exporter. Nếu filter processor không có trong binary tùy chỉnh, Jaeger sẽ báo component không xác định; cần dùng bản phân phối có component hoặc build custom distribution với Collector Builder.

## Lọc span có thể làm đứt trace như thế nào?

### Loại span cha nhưng giữ span con

Giả sử trace ban đầu:

```text
checkout-service  SERVER  POST /checkout   span=A
  |
  +-- inventory-service  CLIENT  reserve    span=B parent=A
        |
        +-- inventory-service SERVER reserve span=C parent=B
```

Nếu filter loại span A nhưng vẫn giữ B và C, trace còn lại có thể như sau:

```text
inventory-service CLIENT reserve    span=B parent=A (A không còn)
  |
  +-- inventory-service SERVER reserve span=C parent=B
```

Span B vẫn tham chiếu `parent_span_id=A`, nhưng span A đã bị loại khỏi dữ liệu được lưu. Jaeger không có đủ span để dựng lại root và có thể hiển thị trace thiếu phần đầu hoặc một nhánh rời. Filter Processor không tự re-parent span B về một root mới.

### Loại span con nhưng giữ span cha

Nếu loại span B, span A và C có thể vẫn còn. Span C khi đó tham chiếu parent B không còn tồn tại. Người xem có thể thấy span C như một phần rời hoặc không có quan hệ mong đợi với span A.

### Loại span ở một service trong lời gọi xuyên dịch vụ

Một quy tắc lọc dựa trên `service.name` có thể loại tất cả span của một dịch vụ. Nếu các service khác vẫn giữ span caller/callee, quan hệ giữa chúng bị mất một phía. Service dependency graph cũng có thể không còn đủ dữ liệu để suy ra dependency đó.

### Loại resource hoặc scope

Điều kiện ở cấp resource có phạm vi lớn hơn điều kiện span. Nếu resource thuộc `service.name=checkout-service` bị loại, toàn bộ span do resource đó phát ra sẽ bị loại. Một rule tưởng như chỉ loại một loại operation có thể vô tình xóa tất cả trace của service nếu đặt ở cấp resource.

## Lọc span event: giữ cấu trúc, giảm chi tiết

Span event là sự kiện nằm trong vòng đời span. Ví dụ phổ biến là exception event với thuộc tính `exception.type`, `exception.message` và `exception.stacktrace`. Event có timestamp riêng nhưng không phải một span độc lập và không có `span_id`/`parent_span_id` như span.

Nếu mục tiêu là loại event debug có tần suất cao nhưng vẫn muốn giữ span và quan hệ giữa các dịch vụ, lọc ở ngữ cảnh `spanevent` thường ít ảnh hưởng đến cấu trúc trace hơn lọc span. Ví dụ:

```yaml
processors:
  filter/drop_debug_events:
    error_mode: ignore
    trace_conditions:
      - spanevent.name == "cache.lookup.detail"
      - spanevent.attributes["debug.level"] == "verbose"
```

Sau lọc, span vẫn có start/end time, status, attributes và quan hệ parent-child; các event khớp điều kiện bị bỏ. Nếu tất cả event trong span bị loại, span vẫn còn. Tuy nhiên, hãy kiểm tra xem event đó có phải bằng chứng cần thiết cho điều tra hay không. Loại exception event có thể làm mất stack trace và chi tiết lỗi, dù span vẫn mang status `Error`.

Không nhầm span event với log record. Một exception có thể được ghi dưới dạng span event, log record hoặc cả hai tùy instrumentation. Lọc span event không tự động xóa log liên quan ở pipeline logs, và ngược lại.

## Dùng Attributes Processor khi cần redaction

Không phải mọi dữ liệu không nên lưu đều cần loại bỏ cả span. Nếu mục tiêu là che thông tin nhạy cảm nhưng vẫn giữ timeline và quan hệ trace, hãy cân nhắc processor biến đổi attributes. Jaeger v2 có Attributes Processor; nó có thể xóa, hash, update hoặc insert thuộc tính theo cấu hình component.

Ví dụ xóa một số thuộc tính khỏi span:

```yaml
processors:
  attributes/redact:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: user.email
        action: delete
      - key: payment.card.number
        action: delete
```

Sau đó thêm `attributes/redact` vào pipeline trước exporter. Nếu cần giữ lại dấu hiệu phân loại, có thể thay giá trị bằng một giá trị đã được chuẩn hóa hoặc hash theo chính sách được phê duyệt. Cần xác nhận các key thực tế có đúng như instrumentation phát ra hay không; nested attributes, resource attributes và event attributes có thể cần cấu hình/component phù hợp khác.

Redaction giữ span nhưng thay đổi nội dung. Filter loại span/event thì bỏ dữ liệu hoàn toàn. Chọn đúng thao tác theo mục tiêu:

| Mục tiêu | Hướng xử lý nên xem xét |
|---|---|
| Xóa token hoặc PII khỏi span nhưng vẫn cần trace | Attributes Processor hoặc Transform Processor phù hợp |
| Loại event debug không cần thiết | Filter theo span event |
| Loại toàn bộ health-check request ít giá trị | Filter span có kiểm soát, sau khi xác minh cấu trúc trace |
| Giảm số trace lưu mà vẫn giữ nguyên trace được chọn | Head sampling hoặc tail sampling |
| Giảm payload do attribute quá dài | Redact, truncate hoặc giới hạn span attribute tại SDK/processor |

Không dựa vào việc chỉ ẩn field trên Jaeger UI để bảo vệ dữ liệu nhạy cảm. Nếu dữ liệu đã được ingest và lưu trong backend, nó vẫn có thể tồn tại trong storage, API hoặc bản sao lưu.

## Lọc span khác với sampling

Filter và sampling đều có thể làm giảm lượng dữ liệu, nhưng chúng đưa ra quyết định ở cấp khác nhau.

| Cơ chế | Đơn vị quyết định | Hành vi | Ảnh hưởng đến quan hệ trace |
|---|---|---|---|
| Span filter | Từng span | Loại span khớp điều kiện | Có thể để lại child span hoặc link bị đứt. |
| Span-event filter | Từng event trong span | Loại event khớp điều kiện | Giữ span và quan hệ span; mất chi tiết event. |
| Head sampling | Trace tại thời điểm bắt đầu, thường trong SDK | Quyết định sớm có ghi/export trace hay không | Nếu sampling nhất quán theo trace, giữ hoặc bỏ cả trace ở nguồn. |
| Tail sampling | Toàn trace sau khi Collector nhận span | Quyết định dựa trên trạng thái, latency hoặc thuộc tính của trace | Có thể giữ/bỏ theo trace, nhưng cần đủ span và routing đúng trace ID. |

Nếu mục tiêu là giữ toàn bộ trace lỗi nhưng bỏ trace thành công ít quan trọng, tail sampling thường phù hợp hơn lọc từng span. Tail sampling phải nhận đủ các span liên quan và các span cùng trace phải được gửi đến cùng sampler instance. Nếu span đã bị filter trước khi tail sampling đánh giá, chính sách có thể không nhìn thấy span lỗi hoặc dependency cần thiết.

Nếu mục tiêu là xóa một operation không bao giờ cần phân tích, span filter có thể hợp lý. Nhưng cần đánh giá xem operation đó có phải parent, child hoặc mắt xích quan trọng trong trace của dịch vụ khác không.

## Thứ tự processor và tác động của từng bước

Processor được chạy theo thứ tự khai báo trong pipeline. Thứ tự quyết định filter nhìn thấy dữ liệu nào và sampling đánh giá trên trace nào.

Một số nguyên tắc:

- Đặt `memory_limiter` sớm để bảo vệ Collector khi tải tăng.
- Đặt processor redaction trước khi telemetry đi đến exporter hoặc hệ thống không được phép nhận dữ liệu nhạy cảm.
- Đặt tail sampling sau các bước cần thiết để gom đủ span và trước batch/export nếu policy cần quan sát toàn trace.
- Nếu tail sampling cần đánh giá lỗi ở span con, không filter span con đó trước sampler.
- Đặt filter span/event theo mục tiêu đã xác định; không đặt rule rộng ở cấp resource khi chỉ muốn loại một operation.
- `batch` thường đặt gần cuối pipeline để gom dữ liệu đã qua các bước xử lý.

Ví dụ thứ tự có redaction và tail sampling:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - attributes/redact
        - tail_sampling
        - filter/drop_known_noise
        - batch
      exporters: [jaeger_storage_exporter]
```

Đây chỉ là thứ tự tham khảo. Nếu điều kiện tail sampling phụ thuộc vào span mà `filter/drop_known_noise` sẽ loại, hãy giữ filter sau sampling hoặc điều chỉnh policy. Nếu một quy tắc lọc được dùng để loại dữ liệu nhạy cảm, phải đặt redaction trước mọi thành phần có thể ghi hoặc forward dữ liệu đó. Thứ tự thực tế cần thỏa cả yêu cầu riêng tư, sampling và độ đầy đủ trace.

## OTTL conditions: viết điều kiện chính xác

### Kết hợp nhiều thuộc tính

Nếu chỉ muốn loại health-check của một service cụ thể, không nên dùng điều kiện `span.name == "GET /health"` đơn lẻ nếu nhiều service có cùng operation name. Có thể kết hợp resource và span attribute:

```yaml
trace_conditions:
  - resource.attributes["service.name"] == "checkout-service" and span.attributes["http.route"] == "/health"
```

Với context inference, biểu thức có cả `resource` và `span` được đánh giá ở context thấp hơn phù hợp, trong khi vẫn truy cập resource của span đó. Nếu dùng cú pháp legacy, đặt biểu thức trong `traces.span` và bỏ prefix `span.` theo schema tương ứng.

### Chỉ giữ một nhóm service

Vì Filter Processor loại telemetry khi điều kiện đúng, có thể loại các span ngoài nhóm service cần quan sát:

```yaml
trace_conditions:
  - resource.attributes["service.name"] != "checkout-service" and resource.attributes["service.name"] != "payment-service"
```

Quy tắc này có phạm vi rộng: nó loại dữ liệu từ mọi service khác. Trong hệ thống có nhiều dependency, các span bị loại có thể làm mất bằng chứng của đường đi request. Chỉ dùng khi pipeline thực sự chỉ phục vụ tập service đó và chấp nhận giới hạn dependency visibility.

### Lọc theo trạng thái hoặc thời lượng

Ví dụ điều kiện lọc span không lỗi và ngắn hơn một giây:

```yaml
trace_conditions:
  - (span.end_time - span.start_time) < Duration("1s") and span.status.code != STATUS_CODE_ERROR
```

Điều kiện này loại span thành công có duration dưới một giây. Nó có thể làm mất span con nhanh trong một trace chậm hoặc lỗi ở span cha, vì vậy không nên dùng để “chỉ giữ span chậm” nếu mục tiêu là phân tích toàn bộ trace. Khi cần giữ trace có latency cao, dùng tail sampling theo duration của trace thay vì loại từng span ngắn.

### Tránh điều kiện mơ hồ

- Kiểm tra key có tồn tại trước khi so sánh nếu dữ liệu có thể thiếu.
- Xác nhận kiểu attribute: string, integer, boolean hoặc enum.
- Dùng route template ổn định thay vì URL chứa ID động.
- Dùng `and` khi phải đồng thời khớp nhiều điều kiện; nhiều dòng điều kiện riêng lẻ được kết hợp OR.
- Kiểm tra điều kiện với span có attribute thiếu, status unset và resource không đầy đủ.
- Ghi rõ lý do của mỗi rule và chủ sở hữu để tránh các rule cũ tiếp tục xóa dữ liệu cần thiết.

## `error_mode` và nguy cơ loại cả payload do lỗi biểu thức

Filter Processor có `error_mode` để quy định cách xử lý khi OTTL expression gặp lỗi lúc chạy. Các chế độ phổ biến:

| Chế độ | Hành vi khi biểu thức lỗi |
|---|---|
| `ignore` | Ghi log lỗi và tiếp tục đánh giá điều kiện tiếp theo; thường là lựa chọn phù hợp để lỗi một điều kiện không làm rơi cả payload. |
| `silent` | Bỏ qua lỗi mà không ghi log; khó điều tra hơn. |
| `propagate` | Đẩy lỗi lên pipeline; payload liên quan có thể bị loại khỏi Collector. |

Nên khai báo tường minh `error_mode: ignore` trong các rule lọc mới, trừ khi có lý do rõ ràng để làm lỗi cấu hình trở thành lỗi pipeline. Tuy nhiên, `ignore` không có nghĩa biểu thức sai sẽ được coi là điều kiện false một cách an toàn trong mọi trường hợp; lỗi được ghi nhận và điều kiện tiếp theo được xét. Cần giám sát log để phát hiện rule không chạy như dự kiến.

Nếu chọn `propagate`, một lỗi OTTL do thiếu attribute, sai kiểu hoặc hàm không hỗ trợ có thể làm payload bị drop. Khi đó, một lỗi cú pháp/logic lọc có thể gây mất trace diện rộng. Hãy kiểm thử rule trên dữ liệu đại diện trước khi bật ở production.

## Kiểm thử rule trước khi áp dụng

Không nên triển khai rule lọc trực tiếp vào production mà không quan sát tác động. Quy trình kiểm thử:

1. Thu một tập trace mẫu gồm request thành công, request lỗi, trace nhiều service, trace có async span, trace có span link và trace có exception event.
2. Ghi lại số span/event và quan hệ parent-child trước khi lọc.
3. Chạy rule trên môi trường thử nghiệm hoặc Collector riêng với cùng phiên bản component.
4. So sánh số span bị loại, số event bị loại và cấu trúc trace sau xử lý.
5. Xác nhận các trace quan trọng vẫn còn root span, span lỗi, span dependency và các quan hệ cần cho điều tra.
6. Kiểm tra trường hợp attribute không tồn tại, giá trị null, type khác dự kiến và biểu thức lỗi.
7. Chạy tải đại diện để đo CPU, memory và throughput của processor.
8. Triển khai theo từng bước, theo dõi refused/dropped telemetry và khả năng tìm trace trong Jaeger.

Một bộ kiểm thử nên có các trường hợp sau:

| Trường hợp | Kỳ vọng |
|---|---|
| Health-check span không có child | Span bị loại theo rule; trace health-check không còn nếu không có span khác. |
| Health-check span có child span cần giữ | Phải quyết định rõ có chấp nhận orphan child hay không; thường cần rule theo trace hoặc giữ cả parent. |
| Span có exception event | Event quan trọng vẫn còn nếu rule chỉ nhắm event debug. |
| Span có nhiều event, tất cả đều khớp điều kiện event | Span vẫn tồn tại nhưng không còn event. |
| Trace có span cha ở service A và child ở service B | Rule không được vô tình loại A hoặc B nếu cần dependency đầy đủ. |
| Span thiếu attribute được dùng trong rule | Rule không được làm rơi toàn bộ payload do lỗi ngoài ý muốn. |
| Span có status Error nhưng thời lượng ngắn | Vẫn được giữ nếu policy ưu tiên trace lỗi. |

## Chẩn đoán khi trace bị thiếu hoặc quan hệ bị đứt

| Triệu chứng trong Jaeger | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Trace không có root span | Root bị filter hoặc trace context/instrumentation không tạo root | Kiểm tra span filter, điều kiện resource, `parent_span_id` và dữ liệu đầu vào. |
| Span con xuất hiện nhưng parent không có | Parent span bị filter hoặc không được gửi | Kiểm tra rule span, sampling ở SDK và các collector trước Jaeger. |
| Một service biến mất khỏi dependency graph | Span của service đó bị lọc, sampling hoặc instrumentation thiếu | So sánh pipeline rule, receiver/exporter metrics và trace trước lọc. |
| Span vẫn có nhưng không còn exception detail | Span event bị filter hoặc instrumentation không ghi event | Kiểm tra điều kiện `spanevent`, log và status của span. |
| Trace có ít span hơn sau thay đổi config | Filter conditions quá rộng hoặc thứ tự processor thay đổi | Đếm span trước/sau, xem OTTL debug log và kiểm tra condition OR. |
| Mất toàn bộ batch sau một lỗi điều kiện | `error_mode: propagate` hoặc processor lỗi | Đọc log Collector, đổi sang `ignore` sau khi đánh giá và sửa biểu thức. |
| Span nhạy cảm vẫn xuất hiện trong storage | Rule nhắm sai key hoặc chỉ ẩn trên UI | Kiểm tra raw span/attributes và đặt redaction trước exporter. |
| Trace lỗi biến mất nhưng trace thành công còn | Filter loại span lỗi hoặc tail-sampling policy không giữ trace | Kiểm tra status/error attributes, thứ tự filter/tail sampling và SDK sampling. |

### Quy trình điều tra theo pipeline

1. Xác nhận ứng dụng gửi span đến receiver Jaeger hay Collector trung gian.
2. Kiểm tra số span receiver chấp nhận và số span exporter gửi thành công.
3. Xem cấu hình `service.pipelines.traces.processors` để xác định đúng thứ tự processor đang chạy.
4. Kiểm tra mọi `filter` instance, điều kiện OTTL và `error_mode`.
5. Bật debug logging có giới hạn trong môi trường thử nghiệm để xem điều kiện có khớp hay không; debug OTTL có thể rất nhiều log.
6. So sánh trace mẫu trước/sau filter bằng trace ID, span ID và parent span ID.
7. Kiểm tra tail sampling, storage exporter, backend và query nếu receiver đã nhận span nhưng UI vẫn thiếu dữ liệu.

Không nên chỉ nhìn số trace trên UI để kết luận filter làm mất dữ liệu. Trace có thể bị head sampling ở SDK, tail sampling ở Collector, hết retention hoặc lỗi storage. Cần xác định tầng nào đã loại dữ liệu.

## Nguyên tắc thiết kế rule an toàn

- Ưu tiên loại span/event có giá trị thấp đã được xác định rõ; không lọc chỉ vì tên span lạ hoặc ít xuất hiện.
- Trước khi loại span, kiểm tra nó có phải root, parent, child quan trọng hoặc đầu mối dependency không.
- Khi mục tiêu là riêng tư, ưu tiên redact attribute thay vì loại cả span nếu vẫn cần giữ quan hệ trace.
- Khi mục tiêu là bỏ event chi tiết, lọc span event để giữ span và timeline.
- Khi mục tiêu là giảm trace volume, cân nhắc head/tail sampling thay vì filter từng span.
- Viết điều kiện cụ thể, dùng service/route/status phù hợp và kiểm thử attribute thiếu.
- Đặt `error_mode` tường minh và theo dõi lỗi OTTL.
- Kiểm tra thứ tự processor, đặc biệt khi tail sampling cần thấy các span bị filter.
- Lưu lại lý do, phạm vi, người sở hữu và ngày rà soát của mỗi rule.
- Định kỳ đánh giá lại rule khi service, instrumentation hoặc semantic conventions thay đổi.

## Checklist trước khi triển khai filter

- [ ] Đã xác định mục tiêu: giảm noise, bảo vệ dữ liệu, giảm chi phí hay loại một operation cụ thể.
- [ ] Đã xác định rule áp dụng ở cấp resource, scope, span hay span event.
- [ ] Đã kiểm tra quan hệ parent-child và span links bị ảnh hưởng.
- [ ] Đã cân nhắc redaction hoặc sampling thay cho span-level filtering.
- [ ] Đã xác nhận phiên bản Jaeger/Collector hỗ trợ cú pháp OTTL đang dùng.
- [ ] Đã kiểm tra các điều kiện OR và biểu thức `and`/`or`.
- [ ] Đã đặt `error_mode` tường minh.
- [ ] Đã chạy thử trên trace thành công, trace lỗi, trace async và trace nhiều service.
- [ ] Đã xác nhận span root, error span và dependency quan trọng vẫn được giữ.
- [ ] Đã kiểm tra số span/event bị drop và log lỗi OTTL.
- [ ] Đã triển khai có kiểm soát và có cách rollback rule.

## Ghi nhớ

Filter Processor của Jaeger v2 có thể loại span và span event bằng OTTL. Điều kiện ở cấp span có thể làm mất parent hoặc child mà không sửa quan hệ còn lại; điều kiện ở cấp span event chỉ loại event và giữ span, kể cả khi mọi event bị loại. Vì vậy, lọc span có nguy cơ làm trace không còn đầy đủ và cần được đánh giá trên toàn bộ cấu trúc trace.

Hãy phân biệt filter với redaction và sampling. Dùng Attributes Processor để xóa thông tin nhạy cảm khi vẫn cần giữ span; dùng span-event filter khi chỉ muốn bỏ chi tiết event; dùng tail sampling khi cần chọn cả trace theo lỗi hoặc latency. Đặt processor đúng thứ tự, khai báo `error_mode` rõ ràng và kiểm thử trace trước/sau lọc để bảo đảm dữ liệu còn lại vẫn trả lời được câu hỏi vận hành.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): các processor được Jaeger v2 đóng gói, gồm Filter Processor và cảnh báo về broken traces.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu trúc pipeline, processor, exporter và extension.
- [OpenTelemetry Collector – Filter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor): OTTL conditions, context span/spanevent, error modes và hành vi loại telemetry.
- [OpenTelemetry – Transforming telemetry](https://opentelemetry.io/docs/collector/transforming-telemetry/): ví dụ filter và transform dữ liệu trước khi export.
- [OpenTelemetry Collector – Components](https://opentelemetry.io/docs/collector/components/): vai trò và cách kết hợp receiver, processor, exporter, connector và extension.
