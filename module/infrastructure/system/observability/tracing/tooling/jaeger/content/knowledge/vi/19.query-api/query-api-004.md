# Lấy trace theo ID và tìm trace bằng điều kiện

Jaeger Query cung cấp hai cách tiếp cận dữ liệu trace thường dùng. Khi đã có **trace ID**, ta lấy trực tiếp toàn bộ trace để xem cây span, thời gian, attributes, events và quan hệ giữa các dịch vụ. Khi chưa biết trace ID, ta tìm trace theo service, operation, khoảng thời gian, thời lượng hoặc thuộc tính của span.

Hai thao tác này phục vụ hai giai đoạn điều tra khác nhau: tìm kiếm giúp khoanh vùng các request đáng chú ý; truy xuất theo ID giúp kiểm tra chi tiết một request cụ thể. Jaeger UI thực hiện cả hai, còn ứng dụng và công cụ vận hành có thể gọi Query API để tự động hóa việc tra cứu.

Với Jaeger v2, API được khuyến nghị cho tích hợp chương trình là **QueryService API v3**. API HTTP JSON ổn định chạy trên cổng mặc định **16686** dưới đường dẫn `/api/v3/*`; API gRPC Protobuf ổn định chạy trên cổng **16685**. Một số endpoint `/api/*` cũ vẫn được UI sử dụng nội bộ, nhưng không phải hợp đồng API ổn định cho client bên ngoài.

## 1. Phân biệt truy xuất theo ID và tìm kiếm theo điều kiện

| Thao tác | Đầu vào chính | Kết quả |
| --- | --- | --- |
| Lấy trace theo ID | Một trace ID đã biết | Các span thuộc trace đó |
| Tìm trace | Service, operation, thời gian, duration và attributes | Những trace có span khớp điều kiện |
| Lấy danh sách service | Không cần điều kiện | Tên các service có dữ liệu trong storage |
| Lấy danh sách operation | Service name, có thể kèm span kind | Các operation đã được ghi nhận của service |

Ví dụ:

- Log ứng dụng ghi `trace_id=4bf92f3577b34da6a3ce929d0e0e4736`. Ta dùng ID này để mở đúng trace.
- Một cảnh báo báo rằng `checkout` có nhiều request HTTP 500 trong 15 phút. Ta tìm theo service, operation, thời gian và thuộc tính status code để lấy các trace liên quan.
- Một dashboard cần danh sách operation của `checkout` để xây dựng bộ lọc. Ta gọi endpoint services/operations trước khi tìm trace.

Tìm theo điều kiện không tương đương tìm toàn văn trên mọi nội dung span. Backend có thể chỉ lập chỉ mục một số trường hoặc hỗ trợ một tập phép lọc nhất định. Vì vậy, truy vấn nên bắt đầu bằng service, operation và time range hẹp, sau đó thêm thuộc tính đã được xác nhận có thể tìm kiếm.

## 2. Vai trò của Jaeger Query trong đường đọc dữ liệu

Jaeger Query là lớp đọc dữ liệu giữa Jaeger UI/client và storage backend. Nó nhận truy vấn, chuyển đổi thành thao tác phù hợp với storage extension, đọc trace hoặc kết quả tìm kiếm rồi trả dữ liệu qua HTTP JSON hay gRPC.

~~~text
Jaeger UI / CLI / ứng dụng điều tra
              |
              | HTTP JSON :16686 hoặc gRPC :16685
              v
          jaeger_query
              |
              v
       Storage extension
              |
       +------+------+
       |             |
       v             v
 Elasticsearch   OpenSearch
       |             |
       +------+------+
              |
              v
        Trace / span data
~~~

Client nên truy vấn qua Jaeger Query thay vì tự gọi trực tiếp Elasticsearch hoặc OpenSearch. Query service xử lý định dạng dữ liệu, backend selection và các bước bổ sung mà Jaeger dùng khi trả trace. Truy vấn trực tiếp storage buộc client phụ thuộc vào index mapping nội bộ, có thể thay đổi giữa các phiên bản.

Đối với một triển khai Jaeger v2, cần xác định đúng endpoint Query service và bảo đảm nó trỏ tới cùng storage backend mà Collector/Ingester đã ghi dữ liệu. Nếu Collector ghi vào `primary` nhưng `jaeger_query.storage.traces` trỏ sang backend khác, trace có thể đã được ingest mà không xuất hiện khi tìm kiếm.

## 3. Lấy trace ID từ log hoặc ứng dụng

Trace ID là định danh của một trace phân tán. OpenTelemetry SDK tạo trace ID khi bắt đầu trace và truyền trace context qua các ranh giới dịch vụ. Ứng dụng có thể đưa trace ID vào log để người vận hành chuyển từ log sang Jaeger.

Ví dụ log có cấu trúc:

~~~json
{
  "timestamp": "2026-12-08T08:30:12.456Z",
  "level": "ERROR",
  "service": "checkout",
  "message": "inventory reservation failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

Trace ID trong ví dụ là chuỗi hexadecimal 32 ký tự, biểu diễn ID 128 bit. Query API v3 cũng chấp nhận trace ID 64 bit được mã hóa thành 16 ký tự hexadecimal để hỗ trợ dữ liệu Jaeger cũ. Hãy truyền ID dưới dạng hexadecimal thuần, không thêm tiền tố `0x`, dấu gạch nối hoặc khoảng trắng.

Span ID nhận diện một span bên trong trace, còn trace ID nhận diện toàn bộ trace. Nếu log chỉ có span ID mà không có trace ID, không thể dùng endpoint lấy trace theo ID trực tiếp. Hãy ghi cả hai trường khi cần điều tra từ log.

## 4. Lấy một trace bằng Query API v3

Endpoint ổn định để lấy một trace:

`GET /api/v3/traces/{traceId}`

Ví dụ:

~~~bash
curl --fail --silent --show-error \
  'http://localhost:16686/api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736'
~~~

Thay `localhost` bằng hostname Query service trong môi trường triển khai. Cổng mặc định là 16686 nhưng có thể được đổi qua cấu hình.

Đường dẫn nhận trace ID 64 hoặc 128 bit ở dạng hexadecimal. Phản hồi HTTP JSON được bọc trong envelope `result`, ví dụ:

~~~json
{
  "result": {
    "resourceSpans": [
      {
        "resource": {
          "attributes": [
            {
              "key": "service.name",
              "value": {
                "stringValue": "checkout"
              }
            }
          ]
        },
        "scopeSpans": []
      }
    ]
  }
}
~~~

Phần `resourceSpans` là cấu trúc OTLP trace data. Một trace có thể chứa nhiều Resource, Scope và Span; không giả định một trace chỉ có một service hoặc một span. Khi viết client, hãy parse envelope `result` rồi xử lý dữ liệu OTLP bên trong.

## 5. Tham số bổ sung khi lấy trace theo ID

Endpoint GetTrace hỗ trợ các tham số query tùy chọn:

| Tham số | Ý nghĩa |
| --- | --- |
| `startTime` | Giới hạn thời điểm bắt đầu tìm trace ID |
| `endTime` | Giới hạn thời điểm kết thúc tìm trace ID |
| `rawTraces=true` | Trả trace như được lưu, bỏ các bước enrich như clock skew adjustment |

Ví dụ lấy trace trong một khoảng thời gian:

~~~bash
curl --get 'http://localhost:16686/api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736' \
  --data-urlencode 'startTime=2026-12-08T08:00:00Z' \
  --data-urlencode 'endTime=2026-12-08T09:00:00Z'
~~~

Thông thường chỉ cần trace ID. Time bounds hữu ích khi backend cần thu hẹp phạm vi đọc hoặc khi hệ thống có chính sách dữ liệu khiến việc tìm kiếm trace ID phụ thuộc thời gian.

`rawTraces=true` phục vụ điều tra dữ liệu gốc. Mặc định, Query service có thể áp dụng enrichment như hiệu chỉnh clock skew để timeline dễ đọc hơn. Khi so sánh dữ liệu lưu với dữ liệu hiển thị, hãy ghi nhận có bật raw mode hay không; hai kết quả có thể khác về cách trình bày thời gian dù cùng trace.

## 6. Tìm trace theo service và operation

Tìm kiếm trace dùng endpoint:

`GET /api/v3/traces`

Các điều kiện cơ bản gồm:

- `query.serviceName`: tên service tạo span.
- `query.operationName`: tên operation/span.
- `query.startTimeMin`: đầu khoảng thời gian, inclusive.
- `query.startTimeMax`: cuối khoảng thời gian, exclusive.
- `query.durationMin` và `query.durationMax`: giới hạn thời lượng span.
- `query.searchDepth`: giới hạn độ sâu/số lượng kết quả tìm kiếm theo khả năng storage.
- `query.attributes`: bản đồ key/value attributes được URL-encode dưới dạng JSON.

Ví dụ tìm request checkout mất ít nhất 500 ms và có HTTP status 500:

~~~bash
curl --get 'http://localhost:16686/api/v3/traces' \
  --data-urlencode 'query.serviceName=checkout' \
  --data-urlencode 'query.operationName=POST /checkout' \
  --data-urlencode 'query.startTimeMin=2026-12-08T08:00:00Z' \
  --data-urlencode 'query.startTimeMax=2026-12-08T09:00:00Z' \
  --data-urlencode 'query.durationMin=500ms' \
  --data-urlencode 'query.searchDepth=100' \
  --data-urlencode 'query.attributes={"http.response.status_code":"500"}'
~~~

Các tham số GET có tiền tố `query.` vì chúng thuộc đối tượng query của API v3. Dùng `--data-urlencode` để shell/curl mã hóa dấu cách, dấu ngoặc nhọn, dấu nháy và ký tự đặc biệt trong JSON.

Tìm kiếm trả về trace có span khớp điều kiện. Kết quả là trace data, không chỉ riêng span đã khớp. Vì vậy, sau khi mở một kết quả, người phân tích vẫn có thể xem các span khác trong cùng trace để hiểu toàn bộ đường đi của request.

## 7. Khoảng thời gian và đơn vị duration

Hai tham số thời gian `startTimeMin` và `startTimeMax` dùng định dạng RFC-3339 với độ chính xác nano giây, ví dụ:

- `2026-12-08T08:00:00Z`
- `2026-12-08T08:00:00.123456789Z`
- `2026-12-08T15:00:00+07:00`

`startTimeMin` là inclusive: span bắt đầu đúng tại mốc này vẫn có thể được trả về. `startTimeMax` là exclusive: span bắt đầu đúng tại mốc kết thúc không thuộc khoảng tìm kiếm.

Duration dùng định dạng thời gian của Go:

| Giá trị | Ý nghĩa |
| --- | --- |
| `100ms` | 100 mili giây |
| `500ms` | Nửa giây |
| `2s` | Hai giây |
| `1m30s` | Một phút ba mươi giây |

Ví dụ:

~~~bash
curl --get 'http://localhost:16686/api/v3/traces' \
  --data-urlencode 'query.serviceName=payment' \
  --data-urlencode 'query.startTimeMin=2026-12-08T08:00:00Z' \
  --data-urlencode 'query.startTimeMax=2026-12-08T08:15:00Z' \
  --data-urlencode 'query.durationMin=2s' \
  --data-urlencode 'query.durationMax=10s' \
  --data-urlencode 'query.searchDepth=50'
~~~

Duration filter áp dụng cho duration của span trong trace. Khi tìm một request chậm, hãy chọn operation phù hợp để tránh một span background dài vô tình làm trace khớp điều kiện trong khi request gốc không chậm.

Đừng nhầm `lookback` của giao diện hoặc API nội bộ cũ với các trường `startTimeMin`/`startTimeMax` của Query API v3. Với API v3, nên truyền khoảng thời gian tuyệt đối rõ ràng để truy vấn có thể tái lập và kiểm tra được.

## 8. Tìm theo attributes hoặc tags

Jaeger UI thường gọi các cặp khóa/giá trị trên span là tags. Với OpenTelemetry, dữ liệu tương ứng nằm trong Span attributes hoặc Resource attributes. Query API v3 gọi điều kiện key/value đơn giản là `attributes`.

Ví dụ các thuộc tính có ích:

| Thuộc tính | Mục đích |
| --- | --- |
| `http.response.status_code` | Tìm request HTTP theo mã phản hồi |
| `http.request.method` | Lọc theo HTTP method |
| `error.type` | Tìm span có loại lỗi cụ thể |
| `db.system.name` | Tìm thao tác với loại database |
| `messaging.destination.name` | Tìm thao tác liên quan topic/queue |
| `deployment.environment.name` | Tách dữ liệu theo môi trường |

Trường `query.attributes` nhận JSON object trong đó key là tên attribute và value là biểu diễn dạng chuỗi. Các attributes được so khớp trên span attributes và Resource attributes. Ít nhất một span phải khớp tất cả attributes được chỉ định.

Ví dụ tìm trace có span mang cả status 500 và environment production:

~~~bash
curl --get 'http://localhost:16686/api/v3/traces' \
  --data-urlencode 'query.serviceName=checkout' \
  --data-urlencode 'query.startTimeMin=2026-12-08T08:00:00Z' \
  --data-urlencode 'query.startTimeMax=2026-12-08T09:00:00Z' \
  --data-urlencode 'query.attributes={"http.response.status_code":"500","deployment.environment.name":"production"}' \
  --data-urlencode 'query.searchDepth=100'
~~~

Hãy dùng đúng tên attribute được instrumentation phát ra. `http.status_code`, `http.response.status_code` và một custom key như `status` không tự động tương đương nhau. Nếu key không tồn tại, sai kiểu hoặc không được backend lập chỉ mục, kết quả có thể rỗng dù trace vẫn được lưu.

Không dùng request ID, user ID hoặc dữ liệu có cardinality rất cao làm điều kiện tìm kiếm chung nếu backend không hỗ trợ lập chỉ mục tương ứng. Không đưa token, cookie, mật khẩu hoặc dữ liệu cá nhân vào attributes chỉ để phục vụ tìm kiếm.

## 9. POST search khi điều kiện phức tạp

Query API v3 hỗ trợ POST tới cùng endpoint `/api/v3/traces` với JSON request body. Cách này dễ đọc hơn khi client tạo query động hoặc cần gửi nhiều điều kiện:

~~~bash
curl --request POST \
  'http://localhost:16686/api/v3/traces' \
  --header 'Content-Type: application/json' \
  --data '{
    "query": {
      "serviceName": "checkout",
      "operationName": "POST /checkout",
      "startTimeMin": "2026-12-08T08:00:00Z",
      "startTimeMax": "2026-12-08T09:00:00Z",
      "durationMin": "500ms",
      "attributes": {
        "http.response.status_code": "500"
      },
      "searchDepth": 100
    }
  }'
~~~

POST giúp tránh việc tự nối JSON vào URL và giảm lỗi encode khi query có nhiều thuộc tính. Trong ứng dụng, hãy tạo object có kiểu rõ ràng rồi serialize bằng JSON library; không nối chuỗi thủ công từ dữ liệu người dùng.

API trả lỗi nếu query không hợp lệ, ví dụ thiếu time range bắt buộc hoặc dùng giá trị duration sai định dạng. Không nên diễn giải mọi phản hồi không có trace là “không có dữ liệu”; hãy phân biệt HTTP/gRPC error với kết quả tìm kiếm hợp lệ nhưng rỗng.

## 10. Structured filter cho điều kiện nâng cao

Ngoài các trường tương thích đơn giản như service, operation, duration và attributes, Query API v3 có thể nhận `query.filter`: một biểu thức JSON có cấu trúc. Ví dụ tìm span có `http.status_code` bằng `500`:

~~~json
{
  "op": "eq",
  "args": [
    {
      "attr": {
        "key": "http.status_code"
      }
    },
    {
      "scalar": {
        "value": "500"
      }
    }
  ]
}
~~~

Khi dùng HTTP GET, JSON filter phải được URL-encode:

~~~bash
curl --get 'http://localhost:16686/api/v3/traces' \
  --data-urlencode 'query.startTimeMin=2026-12-08T08:00:00Z' \
  --data-urlencode 'query.startTimeMax=2026-12-08T09:00:00Z' \
  --data-urlencode 'query.filter={"op":"eq","args":[{"attr":{"key":"http.status_code"}},{"scalar":{"value":"500"}}]}' \
  --data-urlencode 'query.searchDepth=100'
~~~

Structured filter có thể biểu diễn các phép so sánh và kết hợp logic như `eq`, `ne`, `gt`, `lt`, `gte`, `lte`, `and`, `or`, `not`, `exists`, `in` hoặc `regex`, tùy khả năng storage. Không phải backend nào cũng hỗ trợ mọi level và operator.

`query.filter` loại trừ lẫn nhau với các trường predicate cũ như `serviceName`, `operationName`, `durationMin`, `durationMax` và `attributes`. Có thể dùng time range và search depth cùng structured filter, nhưng không trộn filter với các predicate legacy trong cùng request.

Trước khi sử dụng filter nâng cao, gọi `/api/v3/capabilities` và đọc phần search/filter capability. Backend công bố những level và operator nó chấp nhận; điều đó là cổng kiểm tra ban đầu, không bảo đảm mọi field cụ thể đều được hỗ trợ. Query service có thể vẫn từ chối filter nếu storage không thực thi được điều kiện.

## 11. Kiểm tra service và operation trước khi tìm

Nếu không chắc tên service hoặc operation, hãy dùng các endpoint tra cứu:

- `GET /api/v3/services`: trả danh sách service name.
- `GET /api/v3/operations?service=checkout`: trả operation của service.
- `GET /api/v3/capabilities`: trả khả năng truy vấn mà deployment hỗ trợ.

Ví dụ:

~~~bash
curl --fail --silent --show-error \
  'http://localhost:16686/api/v3/services'

curl --get 'http://localhost:16686/api/v3/operations' \
  --data-urlencode 'service=checkout'

curl --fail --silent --show-error \
  'http://localhost:16686/api/v3/capabilities'
~~~

Service name thường lấy từ Resource attribute `service.name`. Operation name thường lấy từ span name. Với HTTP, nên dùng route template như `GET /orders/{orderId}` thay vì URL thực tế chứa ID động. Tên không ổn định khiến người dùng khó chọn operation và làm dữ liệu phân tán thành nhiều nhóm.

`spanKind` là tham số tùy chọn của endpoint operations. Khi cần tách operation phía `SERVER` khỏi lời gọi `CLIENT`, có thể truyền span kind tương ứng theo giá trị mà API hỗ trợ.

## 12. Giới hạn của backend và khả năng tìm kiếm

Query API thống nhất cách gọi, nhưng khả năng tìm kiếm cuối cùng phụ thuộc storage backend. Elasticsearch/OpenSearch thường hỗ trợ tìm theo service, operation, thời gian và tag tốt hơn các backend key-value. Một backend khác có thể hỗ trợ truy xuất trace theo ID nhưng có giới hạn ở truy vấn tag hoặc phép lọc nâng cao.

Endpoint `/api/v3/capabilities` giúp client biết một số đặc tính của deployment:

- Có cho phép tìm mà không cần service name hay không.
- Structured filter hỗ trợ các level nào: span, resource, scope, event hoặc link.
- Những operator nào được hỗ trợ.
- Có hỗ trợ pagination hay không.
- Có đảm bảo các điều kiện AND khớp trên cùng một span hay không.

Đặc biệt, `sameSpanConjunction` cho biết backend có bảo đảm nhiều điều kiện trong một conjunction được khớp trên cùng một span. Nếu capability này là false, backend có thể thỏa các điều kiện khác nhau bằng các span khác nhau trong cùng trace. Khi kết quả phụ thuộc vào việc hai attributes cùng nằm trên một span, cần kiểm tra capability thay vì mặc định mọi backend đều có cùng semantics.

Nếu backend không hỗ trợ structured filter, query service có thể chỉ chấp nhận các trường tìm kiếm cơ bản và từ chối predicate không thể biểu diễn. Không được bỏ qua lỗi filter rồi coi kết quả rỗng là hợp lệ; điều đó có thể khiến điều tra bỏ sót trace.

## 13. Phân biệt tìm trace và tìm span

Trace search trả về toàn bộ trace nếu có span khớp điều kiện. Span search có mục tiêu khác: chỉ trả những span thỏa điều kiện. Query API v3 có endpoint `/api/v3/spans` cho thao tác FindSpans, nhưng khả năng này phụ thuộc backend và có thể trả `UNIMPLEMENTED` nếu storage không hỗ trợ.

Hãy chọn đúng thao tác:

| Nhu cầu | API phù hợp |
| --- | --- |
| Xem toàn bộ request phân tán khi biết ID | `GET /api/v3/traces/{traceId}` |
| Tìm request có ít nhất một span khớp điều kiện | `GET` hoặc `POST /api/v3/traces` |
| Tìm các span riêng lẻ khớp predicate | `/api/v3/spans`, nếu capability cho phép |

Khi điều tra lỗi liên dịch vụ, trace search thường hữu ích hơn vì nó trả cả các span liên quan để dựng lại đường đi của request. Span search phù hợp với tác vụ phân tích dữ liệu span hoặc lọc tập span cụ thể.

## 14. Phân trang và giới hạn kết quả

Truy vấn rộng có thể trả nhiều trace và tạo tải lớn lên Query service/storage. Hãy:

1. Luôn đặt khoảng thời gian hẹp nhất có thể.
2. Bắt đầu bằng service và operation cụ thể.
3. Thêm duration hoặc attribute để giảm tập kết quả.
4. Đặt `searchDepth` phù hợp thay vì yêu cầu một tập không giới hạn.
5. Kiểm tra capabilities trước khi dựa vào pagination hoặc filter nâng cao.

`searchDepth` là giới hạn tìm kiếm tối đa; cách backend thực thi có thể khác nhau và không phải lúc nào cũng tương đương một SQL LIMIT chính xác. Đừng dùng giá trị rất lớn để thay cho một truy vấn có phạm vi tốt.

Query API v3 cũng có thao tác trả trace summaries nhẹ hơn để xây dựng trang kết quả. Với backend hỗ trợ pagination, client có thể dùng `pageSize` và gửi lại `pageToken` do server trả về. Token là opaque: giữ nguyên chính xác giá trị server trả về, không tự giải mã hoặc chỉnh sửa. Kiểm tra `paginated` trong capabilities trước khi dựa vào hành vi này.

## 15. API nội bộ cũ và lý do nên dùng API v3

Jaeger UI v2.23 vẫn giao tiếp với Query service qua một số endpoint JSON nội bộ dưới `/api/*`. Ví dụ, UI có thể lấy trace qua:

`GET /api/traces/{trace-id}`

Các endpoint này được đánh dấu **internal** và tài liệu Jaeger nói rõ chúng không phải API công khai ổn định, có thể thay đổi. Không nên xây dựng ứng dụng bên ngoài phụ thuộc vào cấu trúc JSON hoặc tham số của chúng.

Đối với tích hợp chương trình, ưu tiên:

- HTTP JSON Query API v3 trên cổng 16686, đường dẫn `/api/v3/*`.
- gRPC `jaeger.api_v3.QueryService` trên cổng 16685 khi client dùng Protobuf.

API v3 dùng dữ liệu OTLP cho trace và có OpenAPI/IDL để sinh client. Điều này giảm phụ thuộc vào chi tiết nội bộ của Jaeger UI và giúp client theo dõi hợp đồng API rõ ràng hơn.

## 16. Xử lý lỗi và trường hợp không có kết quả

Một truy vấn có thể thất bại hoặc trả kết quả rỗng vì nhiều lý do:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| HTTP 400 / InvalidArgument | Thiếu time range, ID sai định dạng hoặc query không hợp lệ | Kiểm tra tham số, RFC-3339 và duration format |
| HTTP 404 khi lấy trace ID | Trace không còn trong storage hoặc ID sai | Xác nhận trace ID, retention và backend Query đang đọc |
| HTTP 501 / Unimplemented với span search | Backend không hỗ trợ FindSpans | Dùng trace search hoặc kiểm tra capabilities |
| HTTP 5xx | Query service hoặc storage gặp lỗi | Kiểm tra log Query, kết nối storage và sức khỏe cụm |
| Kết quả rỗng | Sai service/operation, khoảng thời gian, tag hoặc trace không được lưu | Mở rộng từng điều kiện và kiểm tra pipeline ingest |
| Search thiếu một số trace | Sampling, retention hoặc index không đầy đủ | Kiểm tra sampling policy, storage và index |
| Structured filter bị từ chối | Backend không hỗ trợ level/operator hoặc field | Đọc `/api/v3/capabilities` và lỗi trả về |
| Query quá chậm | Time range rộng, cardinality cao hoặc storage quá tải | Thu hẹp điều kiện, kiểm tra index và tải backend |

HTTP API v3 có thể trả lỗi theo cấu trúc gateway với thông tin `grpcCode`, `httpCode`, `message` và `httpStatus`. Client nên kiểm tra cả HTTP status lẫn nội dung lỗi. Không parse mọi response như một trace envelope thành công.

Nếu truy xuất theo ID thành công nhưng tìm theo attributes không có kết quả, trace vẫn tồn tại; vấn đề có thể nằm ở indexability hoặc tên/kiểu attribute. Nếu cả ID lookup lẫn search đều thất bại, kiểm tra retention, storage backend, trace ID và đường ingest trước.

## 17. Bảo mật và hiệu năng của Query API

Query API có thể trả attributes, events và thông tin nội bộ của request. Hãy bảo vệ endpoint theo chính sách truy cập telemetry của tổ chức:

- Chỉ mở cổng Query cho mạng hoặc client cần thiết.
- Dùng TLS ở ingress/reverse proxy và xác thực người gọi theo kiến trúc triển khai.
- Không ghi trace ID hoặc query chứa dữ liệu nhạy cảm vào log công khai.
- Giới hạn time range và search depth ở các client tự động.
- Tránh cho phép dashboard gửi truy vấn rộng liên tục.
- Áp dụng retention và quyền truy cập phù hợp với dữ liệu trace.

Trace ID không phải thông tin xác thực. Biết một trace ID không nên được xem là bằng chứng người gọi có quyền đọc trace. Kiểm soát truy cập phải được thực hiện ở mạng, gateway hoặc lớp xác thực phù hợp với môi trường.

## 18. Quy trình điều tra thực tế

Một quy trình có thể lặp lại khi nhận được báo cáo lỗi:

1. Lấy trace ID từ log ứng dụng hoặc correlation metadata.
2. Gọi GetTrace để kiểm tra trace có tồn tại.
3. Nếu chưa có ID, liệt kê service và operation.
4. Tìm theo service, operation và time range ngắn.
5. Thêm duration hoặc attributes để khoanh vùng lỗi.
6. Mở trace phù hợp, kiểm tra span lỗi và các dependency liên quan.
7. Nếu cần tự động hóa, dùng API v3 HTTP hoặc gRPC thay vì endpoint UI nội bộ.
8. Ghi lại query, thời gian truy vấn và trace ID để người khác có thể tái lập.

Ví dụ: alert cho biết payment có P95 tăng trong khoảng 08:00–08:15. Bắt đầu tìm service `payment` trong khoảng đó, chọn operation xử lý thanh toán, thêm `durationMin=1s`, sau đó tìm status lỗi hoặc `error.type`. Khi có trace ID, lấy toàn bộ trace và kiểm tra service nào tạo span chậm nhất.

## 19. Bài thực hành

Triển khai Jaeger v2 với một ứng dụng demo có hai service `checkout` và `inventory`. Gửi trace OTLP và ghi trace ID vào log ứng dụng.

Thực hiện:

1. Gọi `/api/v3/services` và xác nhận hai service xuất hiện.
2. Gọi `/api/v3/operations?service=checkout` để lấy operation name.
3. Lấy một trace bằng `GET /api/v3/traces/{traceId}` và đọc cấu trúc `result.resourceSpans`.
4. Tìm trace theo service, operation và time range.
5. Thêm `durationMin=500ms` để chỉ lấy request chậm.
6. Thêm attributes `http.response.status_code=500` để tìm request lỗi.
7. Thử POST JSON body thay cho GET query string.
8. Gọi `/api/v3/capabilities` và ghi lại các filter/storage capabilities.
9. Thử structured filter nếu backend hỗ trợ; xác nhận server trả lỗi rõ ràng khi dùng operator không được hỗ trợ.
10. So sánh GetTrace mặc định với `rawTraces=true` để nhận biết ảnh hưởng của enrichment.

Người học hoàn thành khi phân biệt được truy xuất theo trace ID và tìm kiếm theo điều kiện, gọi được Query API v3, dùng đúng định dạng thời gian/duration, lọc được attributes, kiểm tra được capability của storage và chẩn đoán được trường hợp trace tồn tại nhưng không xuất hiện trong kết quả search.

## 20. Tài liệu tham khảo

- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): cổng Query, API v3 ổn định, API HTTP nội bộ và truy xuất trace.
- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): vai trò Query service, Collector, Ingester và storage.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): chạy Jaeger và truy cập UI/API.
- [Jaeger v2.23 – Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/): search page, lookback, max result limit và trace UI.
- [Jaeger QueryService API v3 – OpenAPI](https://github.com/jaegertracing/jaeger-idl/blob/main/swagger/api_v3/query_service.openapi.yaml): schema HTTP API, trace retrieval, query fields và capabilities.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): trace ID, span ID, span context và mô hình trace.
