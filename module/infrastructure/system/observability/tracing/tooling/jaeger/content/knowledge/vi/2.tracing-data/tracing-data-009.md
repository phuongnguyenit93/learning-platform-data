# Ánh xạ thuật ngữ OpenTelemetry với tag, log và reference trong định dạng Jaeger cũ

OpenTelemetry (OTel) và Jaeger mô tả cùng một hoạt động truy vết phân tán, nhưng mô hình dữ liệu của chúng dùng những tên trường và cấu trúc khác nhau. Khi đọc trace được xuất từ Jaeger phiên bản cũ, tích hợp hệ thống tương thích hoặc chuyển dữ liệu giữa các định dạng, cần hiểu một thuộc tính OTel sẽ trở thành `tag`, `log`, `reference` hay thông tin `process` nào trong mô hình Jaeger.

Jaeger v2 được xây dựng trên OpenTelemetry Collector. Pipeline hiện đại của Jaeger v2 tiếp nhận trace qua OTLP và xử lý dữ liệu theo các khái niệm của OpenTelemetry. Các thuật ngữ `Process`, `Tag`, `Log` và `Reference` trong bài này mô tả mô hình Jaeger cũ, thường gặp trong Jaeger Thrift và API tương thích. Chúng hữu ích khi đọc dữ liệu lịch sử hoặc làm việc với một bộ chuyển đổi định dạng; không nên hiểu rằng mọi trace đi qua Jaeger v2 đều phải được chuyển thành mô hình cũ.

## 1. Hai mô hình dữ liệu

Trong OpenTelemetry, một trace gồm nhiều span. Mỗi span có định danh, tên, thời điểm bắt đầu và kết thúc, quan hệ cha, loại span, trạng thái, thuộc tính, sự kiện và các liên kết. Thông tin về dịch vụ hoặc tiến trình phát sinh span nằm trong `Resource`; thông tin về thư viện đo đạc nằm trong `InstrumentationScope`.

Trong mô hình Jaeger cũ, một `Span` thường có các trường chính sau:

| Trường Jaeger | Ý nghĩa |
| --- | --- |
| `traceID`, `spanID` | Định danh trace và span |
| `operationName` | Tên thao tác mà span đại diện |
| `startTime`, `duration` | Thời điểm bắt đầu và thời lượng; mô hình Thrift dùng microsecond |
| `references` | Các quan hệ tới span khác, chẳng hạn `CHILD_OF` hoặc `FOLLOWS_FROM` |
| `tags` | Các cặp khóa–giá trị mô tả span |
| `logs` | Các bản ghi sự kiện gắn với span, mỗi bản ghi có thời điểm và danh sách field |
| `process` | Dịch vụ/tiến trình phát sinh span, gồm `serviceName` và các tag của process |

Ba cấu trúc cần phân biệt:

- **Tag** là dữ liệu có cấu trúc dạng khóa–giá trị. Một tag Jaeger có `key`, `type` và `value`; kiểu thường gặp gồm chuỗi, boolean, số nguyên, số thực và dữ liệu nhị phân.
- **Log** trong mô hình Jaeger là một sự kiện gắn với span, không phải một dòng log ứng dụng độc lập. Nó có `timestamp` và danh sách `fields` dạng khóa–giá trị.
- **Reference** mô tả quan hệ giữa span hiện tại và một span được tham chiếu, thông qua loại quan hệ cùng `traceID` và `spanID` của đích.

## 2. Bảng ánh xạ tổng quát

| Khái niệm OpenTelemetry | Biểu diễn trong Jaeger cũ | Lưu ý |
| --- | --- | --- |
| `Resource` attribute `service.name` | `process.serviceName` | Đây là tên dịch vụ dùng để nhóm trace theo service trong Jaeger. |
| Các Resource attribute khác | `process.tags` | Ví dụ `service.version`, `deployment.environment.name`, `service.instance.id`. |
| `Span.name` | `operationName` | Tên thao tác của span. |
| `trace_id`, `span_id` | `traceID`, `spanID` | Giữ nguyên định danh logic; cách mã hóa trên wire có thể khác. |
| `parent_span_id` | Reference loại `CHILD_OF` | Biểu diễn span cha trực tiếp. |
| `SpanKind` | Tag `span.kind` | Giá trị thường gặp: `internal`, `server`, `client`, `producer`, `consumer`. |
| Span attributes | `span.tags` | Mỗi thuộc tính trở thành một tag nếu kiểu dữ liệu được bộ chuyển đổi hỗ trợ. |
| Span events | `span.logs` | Tên event thường được đặt trong field `event`; các event attribute trở thành field khác. |
| Span links | Reference, thường là `FOLLOWS_FROM` | Reference giữ định danh span được liên kết; các thuộc tính của link có thể không được giữ đầy đủ. |
| Span status | Tag biểu diễn trạng thái/lỗi | Mô hình cũ không có trường status tương đương trực tiếp; quy tắc tag phụ thuộc bộ chuyển đổi. |
| `InstrumentationScope` | Không có trường tương đương trực tiếp trong mô hình Jaeger cũ | Một số bộ chuyển đổi giữ tên/phiên bản scope bằng tag; một số có thể bỏ qua. |

Bảng trên mô tả cách ánh xạ thường dùng. Tên tag cụ thể, cách xử lý giá trị phức tạp và mức độ giữ lại metadata còn phụ thuộc phiên bản exporter, translator và định dạng đích. Khi cần tương thích chính xác, hãy kiểm tra phiên bản bộ chuyển đổi đang chạy và xác minh bằng trace mẫu.

## 3. Resource trở thành Process và process tags

`Resource` mô tả thực thể tạo ra telemetry. Trong Jaeger cũ, phần tương ứng được gom vào đối tượng `Process` gắn với span.

- `service.name` được dùng làm `process.serviceName`.
- Các Resource attribute khác thường trở thành `process.tags`.
- Những giá trị như phiên bản dịch vụ, môi trường triển khai, vùng chạy và định danh instance thường nằm ở process tags.

Ví dụ Resource:

```yaml
service.name: checkout-api
service.version: "2.4.1"
deployment.environment.name: production
service.instance.id: checkout-api-7c9d
```

Trong mô hình Jaeger cũ, dữ liệu có thể được biểu diễn khái niệm như sau:

```json
{
  "process": {
    "serviceName": "checkout-api",
    "tags": [
      {"key": "service.version", "type": "string", "value": "2.4.1"},
      {"key": "deployment.environment.name", "type": "string", "value": "production"},
      {"key": "service.instance.id", "type": "string", "value": "checkout-api-7c9d"}
    ]
  }
}
```

Đây là điểm cần kiểm tra đầu tiên khi Jaeger hiển thị service là `unknown_service` hoặc trace không được nhóm dưới tên dịch vụ mong muốn: xác nhận SDK đã đặt `service.name` trong Resource và receiver/processor không xóa hoặc ghi đè thuộc tính này. Đừng đặt `service.name` thành span tag nếu mục tiêu là xác định service của process.

`InstrumentationScope` mô tả thư viện hoặc phạm vi instrumentation tạo span, ví dụ tên package và phiên bản thư viện. Mô hình Jaeger cũ không có trường scope độc lập tương đương với cấu trúc OTel hiện đại. Nếu cần giữ metadata này khi xuất sang định dạng cũ, hãy xác nhận translator có chuyển nó thành tag hay không; đừng mặc định mọi exporter đều giữ lại.

## 4. Span attributes trở thành Span tags

`Span.attributes` mô tả chi tiết của một thao tác, chẳng hạn phương thức HTTP, mã phản hồi, tên truy vấn cơ sở dữ liệu hoặc định danh đơn hàng. Trong mô hình Jaeger cũ, chúng thường được chuyển thành `tags` của chính span.

Ví dụ:

```yaml
name: GET /orders/{orderId}
kind: SERVER
attributes:
  http.request.method: GET
  http.route: /orders/{orderId}
  http.response.status_code: 200
  user.tier: premium
```

Các tag tương ứng có thể được biểu diễn như sau:

```json
[
  {"key": "span.kind", "type": "string", "value": "server"},
  {"key": "http.request.method", "type": "string", "value": "GET"},
  {"key": "http.route", "type": "string", "value": "/orders/{orderId}"},
  {"key": "http.response.status_code", "type": "int64", "value": 200},
  {"key": "user.tier", "type": "string", "value": "premium"}
]
```

Một số điểm cần nhớ:

1. `SpanKind` là thuộc tính cấu trúc của span trong OTel, nhưng thường được thể hiện bằng tag `span.kind` ở mô hình Jaeger cũ. Giá trị `server` và `client` giúp phân biệt góc nhìn của hai span trong cùng một request.
2. Kiểu dữ liệu của tag có ý nghĩa. Ví dụ mã trạng thái HTTP là số nguyên; không nên chuyển thành chuỗi nếu truy vấn hoặc bộ lọc đang mong đợi kiểu số.
3. Các thuộc tính dạng mảng hoặc cấu trúc phức tạp có thể bị tuần tự hóa thành chuỗi, chuyển đổi theo quy tắc riêng hoặc bị lược bỏ. Không giả định mọi kiểu OTel đều có biểu diễn tương đương trong tag Jaeger cũ.
4. Tên thuộc tính thường được giữ nguyên. Khi đổi semantic convention, hãy kiểm tra tên key thực tế trong trace trước khi sửa truy vấn Jaeger hoặc dashboard.

Span status cũng cần được chú ý. OTel có `Unset`, `Ok` và `Error`, cùng mô tả trạng thái. Mô hình Jaeger cũ không có trường status chuyên biệt trong cấu trúc span nói trên. Một translator có thể biểu diễn trạng thái bằng tag như `error=true`, `otel.status_code` hoặc `otel.status_description`; quy ước thực tế phụ thuộc exporter. Vì vậy, nếu giao diện hoặc cảnh báo dựa trên tag `error`, hãy kiểm tra dữ liệu đầu ra thay vì suy ra rằng mọi span có OTel status `Error` đều chắc chắn có đúng tag đó.

## 5. Span events trở thành Jaeger logs

OTel event là một sự kiện có tên, thời điểm và tập thuộc tính, gắn với vòng đời của một span. Trong mô hình Jaeger cũ, event thường được chuyển thành một phần tử trong `logs` của span. Thời điểm event trở thành `timestamp`; tên event và các thuộc tính của nó trở thành `fields`.

Ví dụ OTel event:

```yaml
name: exception
timestamp: 2026-12-08T10:15:30.125Z
attributes:
  exception.type: TimeoutError
  exception.message: payment provider timed out
  exception.stacktrace: "..."
```

Biểu diễn Jaeger khái niệm:

```json
{
  "logs": [
    {
      "timestamp": 1796724930125000,
      "fields": [
        {"key": "event", "type": "string", "value": "exception"},
        {"key": "exception.type", "type": "string", "value": "TimeoutError"},
        {"key": "exception.message", "type": "string", "value": "payment provider timed out"},
        {"key": "exception.stacktrace", "type": "string", "value": "..."}
      ]
    }
  ]
}
```

Giá trị `timestamp` trong ví dụ là Unix time tính bằng microsecond để minh họa mô hình Jaeger cũ; translator chịu trách nhiệm đổi từ đơn vị thời gian của OTel sang đơn vị đích. Không lấy con số minh họa làm timestamp cố định.

Không nên nhầm `logs` này với log ứng dụng được gửi qua một pipeline logging riêng. Nó là event nằm bên trong span, nên chỉ xuất hiện cùng trace nếu event được SDK ghi nhận và bộ chuyển đổi giữ lại. Nếu span có mặt nhưng event biến mất, hãy kiểm tra instrumentation có tạo event không, processor có lọc event không và translator có hỗ trợ chuyển event sang log không.

## 6. Parent span và Span links trở thành References

`Reference` trong Jaeger cũ mô tả quan hệ của span hiện tại với một span khác. Hai loại thường gặp là:

- `CHILD_OF`: span hiện tại là con của span được tham chiếu. Đây là cách biểu diễn quan hệ cha trực tiếp của OTel thông qua `parent_span_id`.
- `FOLLOWS_FROM`: span hiện tại có quan hệ theo sau hoặc phụ thuộc về mặt nhân quả vào span được tham chiếu. Span links thường được ánh xạ sang loại này khi chuyển sang mô hình Jaeger cũ.

Ví dụ một span có `parent_span_id`:

```json
{
  "references": [
    {
      "refType": "CHILD_OF",
      "traceID": "4bf92f3577b34da6a3ce929d0e0e4736",
      "spanID": "00f067aa0ba902b7"
    }
  ]
}
```

Span link khác parent. Một span có thể liên kết tới span thuộc trace khác, hoặc tới nhiều span, mà không biến các span đó thành cha trực tiếp. Khi chuyển link thành `FOLLOWS_FROM`, reference giữ định danh trace/span đích nhưng có thể không giữ đầy đủ các thuộc tính đi kèm link. Vì vậy:

- Dùng `parent_span_id`/`CHILD_OF` để dựng cây cha–con.
- Dùng link/`FOLLOWS_FROM` để hiểu quan hệ liên kết hoặc phụ thuộc bổ sung.
- Không tự đổi mọi link thành quan hệ cha–con; làm vậy sẽ tạo ra cấu trúc trace sai.
- Nếu nghiệp vụ phụ thuộc vào thuộc tính của link, hãy xác minh translator có giữ chúng hay cần một biểu diễn bổ sung.

## 7. Ví dụ ghép các thành phần

Giả sử OTel tạo span `POST /payments` từ dịch vụ `checkout-api`. Span có Resource, một parent, một số thuộc tính và event báo lỗi. Khi xuất sang mô hình Jaeger cũ, hình dạng dữ liệu có thể tương tự ví dụ rút gọn sau:

```json
{
  "traceID": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanID": "00f067aa0ba902b7",
  "operationName": "POST /payments",
  "startTime": 1796724930000000,
  "duration": 125000,
  "references": [
    {
      "refType": "CHILD_OF",
      "traceID": "4bf92f3577b34da6a3ce929d0e0e4736",
      "spanID": "b9c7c989f97918e1"
    }
  ],
  "tags": [
    {"key": "span.kind", "type": "string", "value": "server"},
    {"key": "http.request.method", "type": "string", "value": "POST"},
    {"key": "http.response.status_code", "type": "int64", "value": 503},
    {"key": "error", "type": "bool", "value": true}
  ],
  "logs": [
    {
      "timestamp": 1796724930125000,
      "fields": [
        {"key": "event", "type": "string", "value": "exception"},
        {"key": "exception.type", "type": "string", "value": "TimeoutError"},
        {"key": "exception.message", "type": "string", "value": "payment provider timed out"}
      ]
    }
  ],
  "process": {
    "serviceName": "checkout-api",
    "tags": [
      {"key": "service.version", "type": "string", "value": "2.4.1"},
      {"key": "deployment.environment.name", "type": "string", "value": "production"}
    ]
  }
}
```

Đây là ví dụ minh họa cấu trúc và vị trí của dữ liệu, không phải payload OTLP hay cấu hình Jaeger v2 có thể gửi trực tiếp. Timestamp và duration của mô hình Jaeger cũ được biểu diễn bằng microsecond. Tag `error` cũng chỉ là quy ước minh họa; cần dùng đúng quy tắc mà exporter thực tế tạo ra.

## 8. Ánh xạ này xuất hiện ở đâu trong Jaeger v2?

Trong Jaeger v2, có thể hình dung đường đi của trace như sau:

```mermaid
flowchart LR
    A[Ứng dụng dùng OTel SDK] -->|OTLP| B[Jaeger v2 receiver]
    B --> C[Collector processors]
    C --> D[Storage exporter]
    D --> E[Trace storage]
    E --> F[Jaeger Query và UI]
    C -.-> G[Bộ chuyển đổi tương thích định dạng cũ]
    G -.-> H[Jaeger Span: Process, tags, logs, references]
```

Ở pipeline hiện đại, hãy ưu tiên giữ dữ liệu theo mô hình OTel xuyên suốt receiver, processor và storage exporter mà Jaeger v2 hỗ trợ. Việc chuyển `Resource` thành `Process`, event thành `Log` hoặc link thành `Reference` chỉ liên quan khi một ranh giới tương thích yêu cầu mô hình Jaeger cũ. Điều này giúp tránh nhầm lẫn giữa khái niệm OTel gốc và cách một translator cụ thể tuần tự hóa dữ liệu.

Khi cấu hình pipeline nhận OTLP, hãy bảo đảm receiver được nối vào traces pipeline, các processor không vô tình xóa Resource attribute hoặc event, và exporter ghi dữ liệu vào storage đích. Việc đặt `service.name` đúng ở Resource đặc biệt quan trọng vì đây là cơ sở nhận diện dịch vụ. Nếu cần xuất sang một hệ thống Jaeger cũ, hãy kiểm tra riêng khả năng chuyển đổi span links, event attributes, kiểu tag và status.

## 9. Chẩn đoán dữ liệu thiếu hoặc khác kỳ vọng

Khi một trace hiển thị khác với dữ liệu OTel ban đầu, kiểm tra theo vị trí dữ liệu mong đợi:

| Triệu chứng | Nơi cần kiểm tra |
| --- | --- |
| Service có tên `unknown_service` hoặc bị nhóm sai | Resource có `service.name` chưa; processor có sửa/xóa Resource attribute không |
| Không thấy phiên bản hoặc môi trường dịch vụ | Giá trị nằm trong Resource hay Span attributes; translator có giữ process tags không |
| Không thấy HTTP/database attribute | SDK có ghi span attribute không; tag có bị lọc, đổi kiểu hoặc đổi tên không |
| Không thấy exception/event | SDK có ghi event không; processor và translator có giữ event cùng timestamp/fields không |
| Cây trace bị đứt | `trace_id`, `span_id`, `parent_span_id` có nhất quán không; reference `CHILD_OF` có được giữ không |
| Quan hệ link biến mất | Translator có hỗ trợ Span links không; reference `FOLLOWS_FROM` và thuộc tính link có được giữ không |
| Không nhận diện được span lỗi | Kiểm tra OTel status và tag đầu ra thực tế; đừng giả định mọi exporter đều tạo `error=true` |
| Thiếu toàn bộ span hoặc thiếu một phần trace | Kiểm tra sampling ở SDK/Collector, processor filter, hàng đợi exporter, lỗi gửi và giới hạn lưu trữ |

Sampling cần được xem xét riêng với ánh xạ định dạng. Nếu span đã bị loại trước khi tới Jaeger, không có bước chuyển `tag`, `log` hay `reference` nào có thể khôi phục nó. Tương tự, batch hoặc retry giúp xử lý tải và lỗi tạm thời nhưng không thể khôi phục dữ liệu đã bị processor loại bỏ.

Một quy trình xác minh ngắn cho tích hợp:

1. Tạo một trace thử có `service.name`, một span cha–con, vài span attributes, một event và một span link.
2. Gửi trace qua đúng OTLP endpoint và traces pipeline đang dùng.
3. Kiểm tra trace ở Jaeger Query/UI: service, operation, tag, event và quan hệ span có xuất hiện đúng không.
4. Nếu có bước xuất sang định dạng Jaeger cũ, kiểm tra payload sau translator để xác nhận `process`, `tags`, `logs` và `references`.
5. Lặp lại với status lỗi, thuộc tính số, thuộc tính mảng và link khác trace để phát hiện giới hạn chuyển đổi.

## 10. Ghi nhớ khi đọc dữ liệu Jaeger cũ

- Resource mô tả dịch vụ/tiến trình; trong mô hình cũ, hãy tìm `process.serviceName` và `process.tags`.
- Span attributes thường nằm trong `span.tags`; hãy giữ nguyên key và kiểu dữ liệu khi truy vấn.
- Span events thường nằm trong `span.logs`; mỗi log có timestamp và fields.
- Parent span được biểu diễn bằng reference `CHILD_OF`; span links thường được biểu diễn bằng `FOLLOWS_FROM` và có thể mất metadata của link.
- Status và InstrumentationScope không có ánh xạ một-một trong mô hình Jaeger cũ; kiểm tra quy tắc của exporter/translator.
- Jaeger v2 ưu tiên pipeline dựa trên OpenTelemetry và OTLP. Chỉ dùng cách hiểu `Process`/`Tag`/`Log`/`Reference` khi đọc dữ liệu cũ hoặc xử lý ranh giới tương thích.

Nắm được các quy tắc này giúp phân biệt lỗi instrumentation, lỗi pipeline và mất mát do chuyển đổi định dạng. Khi chẩn đoán, hãy lần theo nơi dữ liệu được tạo, xử lý và tuần tự hóa để xác định chính xác thuộc tính hoặc quan hệ nào đã thay đổi.
