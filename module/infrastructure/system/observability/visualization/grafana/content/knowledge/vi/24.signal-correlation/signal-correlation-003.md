# Đi từ trace đến log theo dịch vụ, định danh và thời gian

## 1. Bài toán điều tra

Một request thanh toán đi qua API gateway, checkout service, payment service, database và một nhà cung cấp bên ngoài. Grafana Tempo hiển thị trace có root span checkout và child span gọi payment. Một span kéo dài bất thường. Người trực muốn mở logs liên quan để biết service đã ghi gì: timeout, retry, HTTP status hay database error.

Để đi từ trace đến log chính xác, cần kết hợp ba nhóm thông tin:

- **Dịch vụ/tài nguyên:** service name, namespace, cluster, pod hoặc môi trường.
- **Định danh:** trace ID để tìm logs của toàn trace; span ID để thu hẹp vào một span nếu logs có ghi span ID.
- **Thời gian:** start/end của span và khoảng mở rộng để bù chênh lệch giữa thời điểm span với timestamp log.

Chỉ chọn đúng time range là chưa đủ. Một truy vấn có thể trả logs của nhiều services cùng thời điểm. Chỉ lọc service cũng chưa đủ nếu service ghi hàng nghìn requests đồng thời. Định danh và metadata phải khớp schema thực của Loki.

Bài thuộc chương **Liên kết tín hiệu** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; người học sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Mở logs từ một span trong trace view.
2. Cấu hình **Trace to logs** trên Tempo data source để truy vấn Loki.
3. Ánh xạ span/resource attributes sang đúng Loki stream labels.
4. Chọn time shifts phù hợp với timestamp thực tế.
5. Phân biệt lọc theo **trace ID** với lọc theo **span ID**.
6. Viết custom LogQL query bằng template variables từ trace/span.
7. Phân biệt indexed labels, structured metadata và parsed fields.
8. Kiểm tra kết quả trong Explore và chẩn đoán link không xuất hiện/No data.
9. Hiểu mối quan hệ giữa trace-to-logs và chiều ngược logs-to-trace.
10. Giữ correlation đúng service, tenant, quyền truy cập và phạm vi dữ liệu.

> **Nguyên tắc:** Một link trace → logs chỉ hữu ích khi query tạo ra đúng **dịch vụ + định danh + khoảng thời gian**. Link hiện ra không có nghĩa logs đã khớp; kết quả phải được kiểm chứng bằng query thực và một span mẫu.

## 2. Trace-to-logs là gì?

**Trace to logs** liên kết một span trong trace view tới log records có liên quan. Khi được cấu hình, Grafana hiển thị hành động **Logs for this span** trong span details; chọn nó sẽ mở logs ở data source đã cấu hình, thường là Loki.

Với Tempo, cấu hình nằm trên **Tempo data source**. Nó xác định cách Grafana tạo query tới log data source, gồm data source đích, khoảng thời gian quanh span, ánh xạ tags/attributes sang labels, lọc theo trace ID hoặc span ID và custom query nếu query mặc định không đủ.

Loki data source có cấu hình riêng **Derived fields** để tạo liên kết ngược từ log line tới trace. Hai chiều có mục tiêu khác nhau; bài này tập trung chiều **từ trace/span sang logs**.

### 2.1. Luồng dữ liệu

```mermaid
flowchart LR
    A["Ứng dụng<br/>OpenTelemetry SDK"] --> B["OpenTelemetry Collector"]
    B --> C["Tempo<br/>Trace storage/query"]
    B --> D["Loki<br/>Log storage/query"]
    E["Grafana Explore<br/>Trace view"] --> C
    E -->|"Logs for this span"| F["Trace to logs config"]
    F -->|"service + ID + time"| D
    D --> G["Logs panel / Explore<br/>kết quả liên quan"]
```

Hai đường telemetry được thu thập riêng. Tempo không tự chứa log lines của ứng dụng; Grafana dùng thông tin span để tạo query tới Loki.

### 2.2. Ba nhóm thông tin

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Dịch vụ | Logs thuộc workload nào? | `service.name=checkout` |
| Định danh | Logs thuộc trace/span nào? | `trace_id`, `span_id` |
| Thời gian | Logs xảy ra quanh thao tác nào? | Span 06:12:30–06:12:31, mở rộng ±2 giây |

Thiếu định danh thì time filter có thể trả quá nhiều logs cùng service. Thiếu service filter thì trace ID có thể tìm toàn trace nhưng khó tách logs của từng workload. Time range quá hẹp có thể bỏ sót log dù log thuộc cùng request.

## 3. Hiểu dữ liệu span trước khi cấu hình mapping

Một span thường có thông tin ở hai lớp:

- **Resource attributes:** mô tả service/process/resource phát ra span, như `service.name`, `service.namespace`, `deployment.environment.name`, `k8s.cluster.name`.
- **Span attributes:** mô tả thao tác cụ thể, như `http.request.method`, `http.response.status_code`, `url.path`, `db.system`, `k8s.pod.name`.

Grafana cho phép map tags có trong span sang labels của log data source. Tên và giá trị phải có trong span context tại thời điểm hiển thị.

### 3.1. Resource service name khác tên stream label

Ví dụ span có:

```json
{
  "resource": {
    "service.name": "checkout",
    "service.namespace": "commerce",
    "deployment.environment.name": "prod"
  },
  "span": {
    "name": "POST /payment",
    "http.response.status_code": 504,
    "k8s.pod.name": "checkout-7f8d9c-abc12"
  }
}
```

Loki stream có thể dùng labels:

```text
service_name="checkout"
service_namespace="commerce"
environment="prod"
namespace="commerce"
cluster="cluster-a"
```

Tên attribute ở trace và label ở Loki **không nhất thiết giống nhau**. Ví dụ `service.name` thường được remap thành `service_name`. Không giả định Grafana tự thay dấu chấm thành gạch dưới cho mọi custom tag.

### 3.2. Đừng map field không tồn tại

Nếu span không có `k8s.pod.name`, mapping `pod` không tạo ra giá trị pod. Link có thể không xuất hiện nếu không có tag nào đã cấu hình hiện diện trong span. Nếu chỉ một số spans có tag đó, link có thể chỉ xuất hiện trên các spans ấy.

Trước khi thêm mapping, mở trace mẫu và xem resource attributes, span attributes, service/operation name, trace ID, span ID và các tag có giá trị rỗng/null.

### 3.3. Chuẩn hóa tên service

Trace resource có thể ghi `checkout-api`, Loki label ghi `checkout`, Kubernetes workload ghi `checkout-deployment` và dashboard variable ghi `checkout-prod`. Nếu không thống nhất, hãy xác định mapping có chủ đích. Không tự suy ra các tên gần giống nhau là cùng một service.

## 4. Chuẩn bị Loki logs để có thể liên kết

Để query từ span hoạt động, logs phải được gửi tới Loki với metadata và định danh phù hợp.

Ví dụ log JSON:

```json
{
  "timestamp": "2026-12-08T06:12:30.450Z",
  "level": "error",
  "service_name": "payment",
  "service_namespace": "commerce",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "upstream timeout",
  "status": 504
}
```

### 4.1. Indexed labels

Loki stream selector dùng **indexed labels**. Ví dụ:

```logql
{service_name="payment", environment="prod"}
```

Labels nên có cardinality thấp và mô tả nguồn log ổn định, như service, environment, namespace hoặc cluster. Mỗi tổ hợp label values tạo một stream; labels có quá nhiều giá trị khác nhau làm tăng số streams và chi phí ingest/query.

### 4.2. Structured metadata

Các giá trị có cardinality cao như `trace_id`, `span_id` hoặc một số pod identifiers có thể phù hợp hơn với **structured metadata**, tùy cấu hình Loki. Metadata gắn với log entry nhưng không tạo thêm stream index label cho từng giá trị.

Không thể đặt structured metadata key vào stream selector như thể nó là indexed label. Cần dùng pipeline filter trong custom query.

### 4.3. Parsed fields

Nếu trace ID nằm trong JSON body hoặc logfmt text, LogQL parser có thể trích xuất:

```logql
{service_name="payment", environment="prod"}
  | json
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

Parser tạo field để lọc trong query; field đó không tự biến thành indexed stream label. Hãy kiểm tra field name và kiểu dữ liệu sau parse.

### 4.4. Định danh cần được ghi trong log

Để lọc theo trace ID hoặc span ID, ứng dụng phải đưa ID tương ứng vào log record (trong body hoặc metadata phù hợp). Nếu log chỉ có request ID, không thể tự động lọc theo trace ID trừ khi có mapping/translation đáng tin cậy.

## 5. Cấu hình Trace to logs trên Tempo data source

Trước khi cấu hình, cần có Tempo data source truy vấn được traces, Loki data source truy vấn được logs, ứng dụng phát traces và logs có định danh chung như trace ID (hoặc service name/time context đủ tin cậy), cùng quyền Editor/Admin để chỉnh data source trừ trường hợp cấu hình bằng provisioning.

### 5.1. Các bước cấu hình

1. Mở **Connections → Data sources**.
2. Chọn Tempo data source cần cấu hình.
3. Tìm phần **Trace to logs**.
4. Ở **Data source**, chọn Loki data source.
5. Cấu hình **Span start time shift** và **Span end time shift**.
6. Thêm **Tags** để map span/resource attributes sang Loki label names.
7. Chọn **Filter by trace ID** và/hoặc **Filter by span ID** nếu logs có các ID đó.
8. Nếu query mặc định không đáp ứng schema, bật **Use custom query** và viết LogQL.
9. Chọn **Save & test**.

Tên/vị trí menu có thể khác theo Grafana release. Nếu fields bị khóa, data source có thể đang được provisioning hoặc là datasource Cloud được quản lý sẵn; cập nhật nguồn provisioning hoặc tạo bản sao có thể chỉnh sửa theo chính sách quản trị.

### 5.2. Chọn đúng data source đích

Nếu dashboard có nhiều Loki datasources, đặt tên rõ như `Loki-prod`, `Loki-staging` và `Loki-archive`. Một Tempo trace thuộc production mà query nhầm Loki staging có thể hiện link nhưng trả No data.

### 5.3. Save & test chưa đủ

Save & test có thể xác minh một phần kết nối/cấu hình. Sau đó phải mở trace thực, chọn span có tags, click **Logs for this span**, kiểm tra query và xác minh logs trả về đúng service/time/ID.

## 6. Mapping tags: nối thuộc tính span với Loki labels

Trong Trace to logs, mỗi **Tag** ánh xạ tên attribute từ span sang tên label trong Loki.

| Span/resource attribute | Loki label | Mục đích |
| --- | --- | --- |
| `service.name` | `service_name` | Chọn service |
| `service.namespace` | `service_namespace` | Chọn namespace ứng dụng |
| `cluster` hoặc `k8s.cluster.name` | `cluster` | Chọn cluster |
| `namespace` hoặc `k8s.namespace.name` | `namespace` | Chọn namespace Kubernetes |
| `hostname` | `hostname` | Chọn host nếu label tồn tại |
| `k8s.pod.name` | `pod` | Chọn pod nếu phù hợp schema |

Attribute key thực tế phụ thuộc OpenTelemetry semantic conventions, SDK và instrumentation; Loki label name phải khớp dữ liệu ingest.

### 6.1. Default tags

Grafana Tempo Trace to logs có các default tags phổ biến:

- `cluster`
- `hostname`
- `namespace`
- `pod`
- `service.name` (remap thành `service_name`)
- `service.namespace` (remap thành `service_namespace`)

Nếu không cấu hình custom tags, Grafana dùng các default này. Cơ chế remap dấu chấm thành gạch dưới chỉ áp dụng cho các default tags được tài liệu hóa. Với custom tags, cần nhập rõ tên Loki label đã remap.

### 6.2. Tên label phải khớp chính xác

Ví dụ Loki có `service_name` nhưng mapping nhập `service.name` ở phía Loki label sẽ không khớp. Đây là lỗi có thể làm correlation im lặng không trả kết quả, không nhất thiết hiện lỗi cấu hình.

Hãy mở Explore → Loki, chạy selector bằng chính label name/value dự kiến. Nếu selector không trả dữ liệu, mapping cần được sửa trước khi kiểm tra trace link.

### 6.3. Chỉ cấu hình tag thực sự tồn tại

Grafana tạo query từ các tags có mặt trong span. Nếu không có tag nào đã map có giá trị, **Logs for this span** có thể không xuất hiện. Khi chỉ một vài tags có mặt, query có thể được tạo với phần tags đó; kết quả có thể rộng hơn mong muốn.

Không thêm nhiều tags chỉ để “lọc kỹ”. Chọn các thuộc tính ổn định và thực sự tồn tại trên spans cần điều tra.

### 6.4. Cardinality: không dùng trace ID làm stream label

Mỗi trace ID và span ID thường có giá trị gần như duy nhất. Đưa chúng thành Loki indexed labels sẽ tạo cardinality rất cao và có thể dẫn đến hàng trăm nghìn hoặc hàng triệu streams.

Ưu tiên service_name, namespace, cluster làm indexed labels khi có cardinality hợp lý; trace_id và span_id làm structured metadata hoặc parsed fields. Pod/host làm label chỉ khi cardinality và quy mô hệ thống đã được đánh giá.

## 7. Span start time shift và span end time shift

Span timestamp và log timestamp không phải lúc nào cũng trùng nhau tuyệt đối. Span có thể bắt đầu khi request được nhận, trong khi log được ghi sau một bước xử lý; hoặc logger/collector có timestamp lệch một chút.

Trace to logs có hai tùy chọn:

- **Span start time shift:** dịch mốc bắt đầu của cửa sổ query.
- **Span end time shift:** dịch mốc kết thúc của cửa sổ query.

Tài liệu Grafana hiện hành mô tả mặc định là `0` cho cả hai. Một điểm bắt đầu phổ biến là `-2s` cho start shift và `2s` cho end shift; với thao tác chậm/batch có thể thử khoảng rộng hơn, chẳng hạn 5 giây, rồi kiểm tra lại.

### 7.1. Ví dụ tính time window

Span bắt đầu 06:12:30.000 và kết thúc 06:12:31.200. Nếu start shift = `-2s` và end shift = `2s`:

- Query bắt đầu: 06:12:28.000.
- Query kết thúc: 06:12:33.200.

Khoảng mở rộng giúp lấy log được ghi ngay trước/sau span boundary.

### 7.2. Chọn shift theo loại thao tác

| Loại span | Cách bắt đầu thử | Vì sao |
| --- | --- | --- |
| HTTP request ngắn | `-2s` / `2s` | Bù lệch timestamp nhỏ |
| DB query | `-2s` / `2s` | Lấy logs ở trước/sau thao tác |
| Batch job | Có thể mở rộng vài giây hoặc hơn | Logs có thể phát ra quanh boundary |
| Async queue consumer | Điều chỉnh theo thời điểm publish/consume | Event có thể nằm ngoài span xử lý |
| Trace kéo dài | Kiểm tra time range thực và custom query | Một span riêng không đại diện toàn trace |

Các giá trị là điểm bắt đầu thử nghiệm, không phải cấu hình bắt buộc cho mọi hệ thống.

### 7.3. Quá hẹp và quá rộng

- Quá hẹp: không lấy được log do timestamp ghi trễ, clock skew hoặc logger ghi trước span.
- Quá rộng: lấy nhiều log không liên quan, đặc biệt với service traffic cao.

Không tăng shift vô hạn để “chắc chắn có logs”. Hãy so timestamp của span với raw log record, kiểm tra clock synchronization và mở rộng từng bước.

### 7.4. Time shift không sửa timestamp

Time shift chỉ mở rộng cửa sổ truy vấn. Nó không sửa timestamp đã ingest, không thay đổi start/end của span và không chứng minh một log xảy ra bên trong chính thao tác đó.

## 8. Filter by trace ID và Filter by span ID

Tempo Trace to logs cung cấp hai toggles quan trọng.

### 8.1. Filter by trace ID

Khi bật, Grafana lọc logs theo **trace ID**. Điều này phù hợp khi muốn tìm toàn bộ log records được ghi trong quá trình một request/trace chạy qua nhiều services.

Nó không giới hạn kết quả vào riêng span đang được chọn. Logs từ nhiều spans trong cùng trace có thể xuất hiện, tùy service tags và time window.

Điều kiện: ứng dụng phải ghi trace ID vào log lines hoặc metadata theo cách query có thể lọc. Nếu logs không chứa trace ID, chức năng có thể chỉ còn lọc theo time range.

### 8.2. Filter by span ID

Khi bật, Grafana lọc logs theo **span ID**, phù hợp khi cần logs của một thao tác cụ thể.

Điều kiện: log records phải chứa span ID. Nếu chỉ ghi trace ID, span ID filter không thể phân biệt logs của các spans trong cùng trace.

### 8.3. So sánh

| Tiêu chí | Filter by trace ID | Filter by span ID |
| --- | --- | --- |
| Phạm vi | Toàn trace | Một span |
| Giá trị lọc | Trace ID | Span ID |
| Logs phải có | Trace ID | Span ID |
| Dùng khi | Xem toàn bộ hành trình request | Xem logs của một thao tác |
| Rủi ro | Kết quả rộng hơn span đang chọn | Không có kết quả nếu logs không ghi span ID |

### 8.4. Link “Logs for this span” có thể trả logs toàn trace

Tên hành động là Logs for this span, nhưng khi Filter by trace ID bật, query lọc theo trace ID. Do đó kết quả có thể gồm logs của **toàn bộ trace**, không chỉ trong span đang chọn.

Nếu cần đúng logs của span hiện tại, cần log có span ID và bật Filter by span ID, hoặc viết custom query sử dụng span ID.

### 8.5. Khi không có trace/span ID trong logs

Nếu logs không ghi ID, query có thể dựa vào service tags và time window. Kết quả chỉ là logs cùng service trong khoảng thời gian, không đảm bảo cùng request. Không gọi đó là logs chính xác của một trace. Cần bổ sung trace context vào logging pipeline nếu yêu cầu điều tra theo request.

## 9. Use custom query: khi query mặc định chưa đủ

Query mặc định phù hợp khi span tags map chính xác sang Loki indexed labels và trace/span IDs có thể lọc theo cấu hình.

Bật **Use custom query** khi trace ID nằm trong JSON body hoặc structured metadata; pod/host được lưu trong structured metadata thay vì indexed label; cần lọc theo span ID và trace ID bằng pipeline parser; hoặc cần chuẩn hóa field names và query nhiều điều kiện.

Khi bật Use custom query, hai toggles **Filter by trace ID** và **Filter by span ID** bị disable vì custom query chịu trách nhiệm lọc trực tiếp.

### 9.1. Template variables có sẵn

Tempo Trace to logs custom query hỗ trợ các biến từ trace/span:

| Variable | Ý nghĩa |
| --- | --- |
| ${__tags} | Sinh các tag matchers từ mapping đã cấu hình |
| ${__span.spanId} | Span ID đang chọn |
| ${__span.traceId} | Trace ID của span |
| ${__span.duration} | Duration của span |
| ${__span.name} | Tên span |
| ${__span.tags} | Namespace truy cập span tags |
| ${__trace.traceId} | Trace ID |
| ${__trace.duration} | Duration toàn trace |
| ${__trace.name} | Tên trace |

Biến phải được viết trong dạng ${...}. Với tag key có dấu chấm, dùng bracket notation, ví dụ `VAR_SPAN_TAG_HTTP`. Chỉ dùng biến trong query khi dữ liệu tương ứng có mặt trên trace/span.

### 9.2. Query cơ bản theo service và trace ID

Nếu Loki có indexed label `service_name` và log body theo logfmt:

```logql
{${__tags}} | logfmt | trace_id="${__trace.traceId}"
```

${__tags} đưa mapped label filters vào stream selector. `logfmt` trích xuất fields từ log body; pipeline filter giữ logs có trace ID đúng.

Nếu log là JSON, thay parser bằng `json`:

```logql
{${__tags}} | json | trace_id="${__trace.traceId}"
```

Đảm bảo parser output field đúng tên `trace_id`. Nếu field là `traceId` hoặc `traceID`, sửa query cho đúng schema.

### 9.3. Query theo đúng span ID

Nếu mỗi log record có trace ID và span ID:

```logql
{${__tags}} | json | trace_id="${__span.traceId}" | span_id="${__span.spanId}"
```

Query này thu hẹp logs vào span đang chọn, với điều kiện log body/metadata được parser trích xuất thành fields đúng tên.

### 9.4. Structured metadata không đặt trong stream selector

Giả sử `pod` được lưu trong Loki structured metadata chứ không phải indexed label. Query tự động dạng:

```logql
{pod="checkout-7f8d9c-abc12"}
```

sẽ không hoạt động như mong muốn vì `pod` không phải stream label.

Dùng custom query để chuyển điều kiện vào pipeline:

```logql
{${__tags}} | pod="${__span.tags["k8s.pod.name"]}" |= "${__trace.traceId}"
```

Đây là mẫu theo cách Loki query structured metadata; kiểm tra tên metadata key, parser/filter và data format thực tế.

### 9.5. Nếu trace ID nằm trong log text nhưng chưa parse

Có thể dùng line filter nếu body có chuỗi ID:

```logql
{${__tags}} |= "${__trace.traceId}"
```

Cách này tìm chuỗi trace ID trong log line. Nó có thể match ở vị trí bất kỳ của message, nên nếu có nhiều field chứa cùng chuỗi hoặc định dạng không thống nhất, hãy dùng parser/filter cụ thể hơn.

### 9.6. Custom query phải được kiểm tra độc lập

Không chỉ nhìn nút Logs for this span. Hãy copy query đã nội suy vào Explore Loki với cùng time range, kiểm tra stream selector, pipeline stages và số log records. Nếu custom query có lỗi cú pháp hoặc biến không được nội suy, link có thể hiện nhưng không trả kết quả.

## 10. Trace tags và Loki metadata: ánh xạ theo đúng nơi lưu

Một thuộc tính span có thể tương ứng với một trong ba dạng dữ liệu ở Loki:

| Dạng dữ liệu Loki | Có dùng trong stream selector? | Cách lọc |
| --- | --- | --- |
| Indexed stream label | Có | `{service_name="checkout"}` |
| Structured metadata | Không | Pipeline filter, custom query |
| Parsed field từ body | Không trước parser | Parser rồi label filter |

### 10.1. Ví dụ cùng tên, khác vị trí

Span có `k8s.pod.name`. Ở Loki:

- Nếu pod được ingest thành indexed label `pod`, có thể map tag sang `pod`.
- Nếu pod được lưu structured metadata `pod`, cần custom query/pipeline filter.
- Nếu pod nằm trong JSON body, dùng `| json` rồi filter field tương ứng.

Tên hiển thị giống nhau không cho biết storage layer. Kiểm tra Loki labels, structured metadata và parsed fields trước khi chọn query.

### 10.2. Mapping không tự di chuyển metadata

Thêm mapping `k8s.pod.name → pod` trong Tempo data source không chuyển pod thành Loki stream label. Mapping chỉ tạo điều kiện query theo tên label đích. Nếu Loki lưu pod ở metadata, phải viết query đúng tầng lưu trữ.

### 10.3. Một số services không có cùng attributes

Một số spans có `service.name`, một số spans có `service.name` và `k8s.pod.name`. Nếu mapping gồm cả hai, Grafana chỉ dùng tags có mặt; một link vẫn có thể xuất hiện khi ít nhất một mapped tag có giá trị. Hãy thiết kế query đủ an toàn khi chỉ còn một điều kiện service.

## 11. Service name, namespace và môi trường phải thống nhất

Trong hệ thống microservices, một trace có thể chứa spans từ nhiều services. Query từ span checkout cần mở logs của checkout, không phải mọi logs của cluster.

### 11.1. Service mapping

| Trace resource | Loki stream label |
| --- | --- |
| `service.name=checkout` | `service_name="checkout"` |
| `service.name=payment` | `service_name="payment"` |
| `service.namespace=commerce` | `service_namespace="commerce"` |

Nếu Loki dùng `app` thay cho `service_name`, mapping phải trỏ đến `app`. Không sửa label name bằng suy đoán.

### 11.2. Environment mapping

Một trace có thể mang `deployment.environment.name=prod` nhưng Loki dùng `environment`. Có thể thêm mapping tương ứng nếu attribute có trong span/resource và Loki label thực sự tồn tại.

Không dựa vào dashboard variable `environment` để thay thế quyền tenant. Filter environment giúp giới hạn kết quả, còn authorization phải được enforce ở backend/data source.

### 11.3. Namespace/cluster giúp phân biệt workload

Hai clusters có thể chạy cùng service name. Mapping cluster/namespace có thể giảm việc lấy nhầm logs từ môi trường khác. Chọn labels có cardinality hợp lý, và đảm bảo trace resource ghi cùng giá trị với Loki.

### 11.4. Pod không luôn là label tốt

Pod name thay đổi thường xuyên; ở hệ thống lớn có thể tạo nhiều stream. Nếu chỉ cần service logs, mapping service/namespace/cluster có thể đủ. Chỉ map pod khi có nhu cầu điều tra cụ thể và cardinality/retention đã được đánh giá.

## 12. Time range và định danh phải phối hợp

Một trace ID có thể duy nhất, nhưng query logs vẫn cần khoảng thời gian để giới hạn phạm vi và tránh quét quá nhiều dữ liệu.

### 12.1. Khi trace ID có mặt trong log

Filter trace ID giúp tìm logs thuộc trace trong cửa sổ query. Tuy nhiên logs có thể được ghi trễ; time shift cần bao quanh span boundary phù hợp.

### 12.2. Khi không có trace ID trong log

Lúc này service tag + time window là cơ chế lọc chính. Kết quả có thể gồm nhiều request cùng service trong khoảng. Không gọi đó là logs chính xác của một trace.

### 12.3. Span dài hoặc trace dài

Nếu một span kéo dài 20 phút, start/end shifts ±2 giây chỉ mở rộng quanh hai đầu, không cắt bỏ phần ở giữa; span window vốn đã kéo dài 20 phút. Nếu query logic chỉ dùng timestamp của selected span, nó không nhất thiết lấy logs của mọi spans khác trong trace.

Muốn lấy logs của toàn trace, dùng trace ID filter và hiểu cách time window được tạo; kiểm tra query thực tế được sinh ra.

### 12.4. Clock skew và ingest delay

Logs và traces có thể đi qua collector khác nhau. Clock lệch hoặc timestamp được gán tại ingest thay vì event time có thể làm logs nằm ngoài window. Hãy kiểm tra timestamp raw và đồng bộ clock trước khi tăng shifts quá lớn.

## 13. Đọc query được sinh ra và xác minh kết quả

Khi click **Logs for this span**, Grafana tạo query theo cấu hình Tempo. Để xác minh:

1. Mở trace và chọn span.
2. Chọn Logs for this span.
3. Xem Loki query đã được tạo/nội suy.
4. Xác nhận stream selector chứa service/namespace/cluster đúng.
5. Xác nhận trace ID hoặc span ID filter đúng nếu đã bật.
6. Xác nhận time range mở rộng đúng.
7. Chạy lại query trong Explore Loki nếu cần.
8. Mở log details, kiểm tra raw timestamp, trace ID/span ID và message.
9. So một log entry với span attributes và thời gian.

### 13.1. Kết quả rộng hơn dự kiến

Nếu Filter by trace ID bật, kết quả có thể bao gồm logs của nhiều spans trong cùng trace. Đây là hành vi mong đợi. Nếu muốn một span cụ thể, dùng span ID hoặc custom query lọc span ID.

### 13.2. Kết quả chỉ có logs cùng service/time

Nếu log không có trace ID, query có thể chỉ lọc bằng service tags và time range. Kết quả là **ngữ cảnh cùng thời gian**, không phải bằng chứng mọi dòng thuộc request đang điều tra.

### 13.3. Query trả quá nhiều dòng

Thu hẹp theo service, namespace, cluster, trace ID/span ID nếu có; giảm time shift hợp lý; thêm filter theo route/status khi span có attributes và logs lưu tương ứng. Không thêm high-cardinality indexed labels chỉ để làm query hẹp hơn.

## 14. Trace to logs khác Trace correlations

Grafana có nhiều cơ chế liên kết.

### 14.1. Trace to logs

- Cấu hình trên Tempo data source.
- Có mapping tags, time shifts, filter by trace ID/span ID và custom query.
- Dùng để điều hướng từ span tới logs liên quan.

### 14.2. Trace correlations

Grafana có cơ chế **Trace correlations** cho các link tùy biến dựa trên trace/span attributes, có thể trỏ tới data source hoặc URL bên ngoài. Nó được cấu hình riêng trong khu vực Correlations/Plugins and data theo phiên bản, linh hoạt hơn các thiết lập mặc định của Tempo.

Dùng khi cần link theo điều kiện nghiệp vụ đặc thù, ví dụ mở trang incident management theo incident ID, deployment record theo version, service catalog theo service name hoặc query khác tới log/search backend.

Không dùng Trace correlations để thay thế một Trace to logs query đã đủ đáp ứng; hai tính năng có cấu hình và mục đích khác nhau.

## 15. Chiều ngược logs → trace là cấu hình bổ sung

Trace to logs trên Tempo data source tạo đường **span → logs**. Muốn từ log line quay lại trace, cấu hình **Derived fields** trên Loki data source.

### 15.1. Loki Derived fields

- Trích xuất trace ID từ log body hoặc metadata phù hợp.
- Chọn Internal link tới Tempo data source.
- Dùng query value tương ứng, thường ${__value.raw}.
- Regex cần capture group đúng ID nếu chọn Regex in log line.

### 15.2. Không nhầm hai chiều

| Hướng | Nơi cấu hình | Kết quả |
| --- | --- | --- |
| Trace/span → logs | Tempo datasource: Trace to logs | Logs for this span |
| Log → trace | Loki datasource: Derived fields | Link mở trace từ log line |

Cấu hình Tempo thôi không tự tạo link trên mọi log line. Cấu hình Loki thôi cũng không tạo Logs for this span trong trace view.

## 16. Bảo mật và phân quyền khi correlation

Trace attributes và logs có thể chứa service names, tenant IDs, URLs, user identifiers, request payloads, SQL statements hoặc thông tin nhạy cảm khác.

- Cấp quyền đọc Tempo và Loki theo cùng chính sách tenant/environment.
- Không coi trace ID là bí mật thay cho authentication.
- Không cho một trace ở tenant A query logs của tenant B.
- Tránh mapping tag chung như `cluster` nếu giá trị không phân biệt tenant đủ chặt.
- Không đưa token, cookie hoặc PII vào span attributes để rồi custom query hiển thị.
- Review quyền dashboard sharing, datasource permissions và logs download.
- Dùng service account/quyền read-only phù hợp cho dashboard điều tra.
- Nếu datasource được provisioning, quản lý secrets bằng cơ chế bảo mật của môi trường, không hardcode vào ví dụ hoặc Git.

Một link hiện ra không chứng minh user có quyền truy cập an toàn ở mọi backend. Backend và datasource phải enforce authorization; filter trong query chỉ giới hạn kết quả, không thay ACL.

## 17. Provisioning Trace to logs

Tempo data source có thể được provision cùng cấu hình **`tracesToLogsV2`** trong YAML datasource. Cách này hữu ích khi dashboard và datasource được quản lý qua Git/CI/CD.

Một cấu hình provisioning có thể chứa target log datasource UID, span start/end time shifts, tags mapping, filter by trace ID/span ID và custom query enablement/LogQL template.

Schema chi tiết có thể thay đổi theo Grafana version; dùng tài liệu provisioning tương ứng để lấy đúng keys/format. Không copy YAML fragment từ version khác rồi triển khai thẳng production.

### 17.1. Datasource được provision có thể read-only trong UI

Nếu các trường Trace to logs bị khóa, datasource có thể được quản lý bằng provisioning hoặc Cloud configuration. Hãy cập nhật source file/quy trình quản trị hoặc tạo bản sao editable được cấp phép. Sửa tạm UI không bảo đảm cấu hình sẽ tồn tại sau reload.

### 17.2. Kiểm thử sau khi deploy

1. Xác nhận Tempo và Loki datasource UID.
2. Kiểm tra tag mapping và custom query trong source.
3. Deploy lên staging.
4. Mở trace mẫu, kiểm tra Logs for this span.
5. Xác minh query và kết quả.
6. Kiểm tra tenant/environment.
7. Lặp lại sau reload/restart để chắc cấu hình được lưu.

## 18. Bài thực hành A — Cấu hình trace → Loki logs theo service

**Mục tiêu:** mở logs của service đang được chọn trong trace.

1. Chuẩn bị Tempo datasource có traces lab và Loki datasource có logs lab.
2. Một span mẫu có `service.name=checkout`; Loki có stream label `service_name="checkout"`.
3. Connections → Data sources → Tempo → Trace to logs, chọn Loki.
4. Đặt start shift `-2s`, end shift `2s` để bắt đầu thử.
5. Thêm mapping `service.name → service_name`.
6. Nếu span có namespace/cluster và Loki labels tương ứng, thêm mapping phù hợp.
7. Save & test, mở trace lab, chọn span checkout.
8. Kiểm tra Logs for this span có xuất hiện và Loki query chứa service label đúng.

**Tiêu chí đạt:** mở được logs của đúng service và giải thích vai trò tag mapping.

## 19. Bài thực hành B — Lọc theo trace ID và span ID

**Mục tiêu:** so sánh phạm vi hai chế độ lọc.

Dataset lab có ba log records cùng trace:

| Log | trace_id | span_id | service |
| --- | --- | --- | --- |
| A | T1 | S1 | checkout |
| B | T1 | S2 | payment |
| C | T1 | S3 | payment |

1. Bật Filter by trace ID, chọn span S2 và click Logs for this span. Có thể thấy A, B, C tùy tag mapping/time window.
2. Đảm bảo logs có span_id; bật Filter by span ID và thử lại với S2. Kết quả dự kiến chỉ chứa logs mang S2 trong phạm vi query.
3. Bỏ field span_id khỏi dataset test và thử lại. Ghi vì sao không thể thu hẹp theo span.

**Tiêu chí đạt:** phân biệt toàn trace với một span và không gọi kết quả trace-wide là log của riêng span.

## 20. Bài thực hành C — Time shifts và timestamp alignment

**Mục tiêu:** chọn khoảng thời gian vừa đủ để lấy logs liên quan.

Span: 06:12:30.000–06:12:31.200. Logs được ghi ở 06:12:29.700 và 06:12:32.100.

1. Đặt start/end shift `0`, click Logs for this span và ghi những dòng có/không xuất hiện.
2. Đặt start shift `-2s`, end shift `2s`; chạy lại và ghi kết quả.
3. Thử shift lớn hơn, ví dụ 30 giây, quan sát logs không liên quan tăng ra sao.
4. Xác định timestamp raw, event time và ingest time.
5. Chọn shift tối thiểu đủ bao phủ log liên quan.

**Tiêu chí đạt:** giải thích vì sao default 0 có thể thiếu logs và vì sao shift quá rộng gây nhiễu.

## 21. Bài thực hành D — Mapping service, namespace và cluster

Span:

```text
service.name=payment
service.namespace=commerce
k8s.cluster.name=cluster-a
k8s.namespace.name=payments
```

Loki labels:

```text
service_name="payment"
service_namespace="commerce"
cluster="cluster-a"
namespace="payments"
```

1. Map từng span attribute sang Loki label đúng.
2. Thử nhập nhầm `service.name` làm label đích và xác nhận query không match.
3. Sửa thành `service_name`.
4. Mở span payment và xác minh query selector.
5. Thử trace ở cluster-b để kiểm tra cluster filter.

**Tiêu chí đạt:** mapping khớp schema và ngăn lấy nhầm logs từ workload khác.

## 22. Bài thực hành E — Custom query khi trace ID nằm trong JSON

Log body:

```json
{"service_name":"checkout","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","span_id":"00f067aa0ba902b7","message":"payment timeout"}
```

1. Map `service.name → service_name`.
2. Bật Use custom query.
3. Dùng query mẫu:

```logql
{${__tags}} | json | trace_id="${__trace.traceId}"
```

4. Chọn span, click Logs for this span.
5. Kiểm tra query đã nội suy, parser output và logs trả về.
6. Thử query span-specific:

```logql
{${__tags}} | json | trace_id="${__span.traceId}" | span_id="${__span.spanId}"
```

**Tiêu chí đạt:** lọc đúng trace và span theo fields JSON; biết custom query thay thế toggles tự động.

## 23. Bài thực hành F — Structured metadata và custom query

**Mục tiêu:** lọc metadata không phải indexed label.

Giả sử Loki stream chỉ có `service_name`, còn `pod` và `trace_id` được lưu structured metadata.

1. Mở Loki Explore và xác minh schema.
2. Thử selector có service_name và pod; ghi nhận nó không dùng được cho metadata không index.
3. Bật custom query trong Tempo Trace to logs.
4. Dùng pipeline filter cho metadata theo query syntax Loki hỗ trợ.
5. So kết quả với logs thực.
6. Không thêm pod/trace ID vào indexed labels chỉ để làm bài test pass nếu chưa đánh giá cardinality.

**Tiêu chí đạt:** phân biệt indexed labels với structured metadata và viết query đúng tầng dữ liệu.

## 24. Bài thực hành G — Chẩn đoán link không xuất hiện hoặc trả No data

Với một span mẫu:

1. Xác nhận Loki datasource tồn tại và query được.
2. Xem span có ít nhất một tag đã map với value.
3. Kiểm tra Loki label name/value có khớp chính xác.
4. Kiểm tra Filter by trace ID/span ID có bật đúng điều kiện logs.
5. Nếu custom query bật, kiểm tra toggles tự động đã bị disable và query thực sự lọc ID.
6. Mở rộng time shift có kiểm soát.
7. Chạy query trực tiếp trong Loki Explore.
8. Kiểm tra environment/tenant.
9. Xem quyền truy cập và query errors.
10. Ghi nguyên nhân cụ thể: missing tag, label mismatch, field location, time window, ID absent, auth/tenant hoặc retention.

**Tiêu chí đạt:** tìm được nguyên nhân có thể kiểm chứng, không kết luận chung chung “Grafana lỗi”.

## 25. Bài thực hành H — So sánh query mặc định và custom query

| Trường hợp | Query mặc định | Custom query |
| --- | --- | --- |
| service.name map sang indexed service_name | Phù hợp | Không cần |
| Trace ID được query theo cơ chế chuẩn | Phù hợp nếu logs có ID | Có thể dùng |
| trace_id trong JSON body | Có thể không đủ | Dùng `json` pipeline |
| pod ở structured metadata | Không dùng selector mặc định | Pipeline filter |
| Cần filter span ID chính xác | Tùy cấu hình và field có mặt | Query tường minh |
| Nhiều field/logic nghiệp vụ | Giới hạn | Linh hoạt hơn |

1. Tạo hai cấu hình lab cùng data source.
2. Thử một span có service.name, trace ID và logs JSON.
3. Ghi query được sinh ra ở chế độ mặc định.
4. Bật custom query, chạy query tương đương.
5. So kết quả và độ dễ bảo trì.
6. Giữ cấu hình đơn giản nhất vẫn đáp ứng nhu cầu.

**Tiêu chí đạt:** không bật custom query nếu tag mapping/query mặc định đã đáp ứng; biết custom query phải tự chịu trách nhiệm về filters.

## 26. Troubleshooting: link không hiện, query quá rộng hoặc sai logs

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không thấy Logs for this span | Chưa chọn Loki datasource | Kiểm tra Tempo Trace to logs |
| Link chỉ hiện ở vài spans | Chỉ một số spans có mapped tags | Mở span attributes/resource |
| Link không hiện dù span có service | Tên attribute/tag mapping sai | Kiểm tra key và value thực |
| Link hiện nhưng No data | Loki label mismatch | Chạy selector trực tiếp trong Loki Explore |
| service.name không match service_name | Custom tag remap chưa đúng | Map explicit sang service_name |
| Query trả logs nhiều services | Thiếu service/namespace/cluster filter | Bổ sung tag mapping hoặc custom query |
| Filter by trace ID không thu hẹp | Logs không ghi trace ID hoặc field chưa parse | Kiểm tra body/metadata và query |
| Kết quả rộng hơn span đang chọn | Filter by trace ID lấy toàn trace | Dùng span ID/custom query nếu có field |
| Filter by span ID không trả gì | Logs không chứa span ID | Bổ sung span ID vào log context hoặc dùng trace ID |
| Link không lấy log sát đầu/cuối span | Shift = 0 hoặc quá hẹp | Thử start -2s/end +2s rồi đo |
| Link trả quá nhiều logs | Shift quá rộng hoặc filter thiếu | Thu hẹp window và service scope |
| Pod mapping không match | Pod ở structured metadata, không phải label | Dùng custom pipeline filter |
| Custom query lỗi | Sai LogQL/variable syntax | Copy query đã nội suy vào Loki Explore |
| Custom query bật nhưng trace filter toggle mờ | Hành vi thiết kế | Thêm trace/span filter trực tiếp vào query |
| ${__tags} không có pod | Tag không hiện diện trên span | Kiểm tra span/resource attributes |
| Tag có mặt nhưng query quá rộng | Chỉ một mapped tag được đưa vào query | Kiểm tra tags được nội suy |
| Logs không có trace ID | Logging context propagation chưa bật | Instrument logger/collector |
| Logs có trace ID sai | Field format/casing không nhất quán | Chuẩn hóa trace context fields |
| Trace ID đúng nhưng không tìm logs | Tenant/environment khác hoặc retention | Kiểm tra datasource/tenant/time |
| Logs time lệch trace | Clock skew hoặc timestamp ingest | Kiểm tra raw timestamps và NTP |
| Logs production hiện trong staging | Mapping thiếu environment/tenant | Sửa datasource/authorization/filter |
| Chỉ query được một số services | Schema/log pipeline không đồng nhất | Chuẩn hóa labels/structured metadata |
| Datasource fields bị khóa | Datasource provisioned/Cloud managed | Cập nhật provisioning hoặc clone được phép |
| Sau restart mất mapping | UI change không được lưu vào source | Cập nhật `tracesToLogsV2` provisioning |
| Link mở nhưng user không đọc được | RBAC/tenant policy | Kiểm tra quyền ở cả Tempo và Loki |
| Trace-to-logs hoạt động một chiều | Chưa cấu hình Loki Derived fields | Cấu hình chiều logs→trace nếu cần |

## 27. Checklist trước khi phát hành trace-to-logs

1. **Backend:** Tempo datasource đang truy vấn được trace?
2. **Logs datasource:** Loki hoặc nguồn log đích đã hoạt động?
3. **Span tags:** service/resource attributes thực sự có trong spans?
4. **Mapping:** tên Loki labels khớp chính xác?
5. **Default tags:** đã hiểu remap service.name/service.namespace?
6. **Custom tags:** đã ghi tên đích sau remap?
7. **Cardinality:** không đưa trace/span IDs thành indexed labels?
8. **Metadata:** biết pod/trace fields nằm ở label, structured metadata hay body?
9. **Time shift:** start/end có phù hợp timestamp log thực?
10. **Clock:** logs/traces có lệch thời gian không?
11. **Trace ID:** logs có trace ID đúng format?
12. **Span ID:** logs có span ID nếu muốn filter riêng span?
13. **Filter scope:** hiểu trace ID filter trả toàn trace?
14. **Custom query:** nếu bật, tự lọc trace/span ID?
15. **Template variables:** tags/trace/span variables có nội suy đúng?
16. **Query test:** query đã chạy trực tiếp trong Loki Explore?
17. **Service:** kết quả đúng service đang chọn?
18. **Environment:** không lẫn staging/production?
19. **Tenant:** header/permissions đúng?
20. **No data:** đã kiểm tra label mismatch, time range, ID và retention?
21. **Logs→trace:** có cần cấu hình Loki Derived fields riêng?
22. **Trace correlations:** có thực sự cần link rule-based tùy chỉnh?
23. **Provisioning:** `tracesToLogsV2` được lưu đúng nguồn?
24. **Privacy:** logs/attributes không lộ secrets/PII?
25. **RBAC:** người dùng chỉ đọc data sources được cấp quyền?
26. **Regression:** thử span có tags, thiếu tag, logs không ID, query lỗi và tenant sai?

## 28. Câu hỏi tự kiểm tra

**Câu 1.** Trace to logs trên Tempo data source dùng để làm gì?

*Đáp án:* Tạo đường từ span trong trace view tới logs liên quan ở log data source, thường là Loki.

**Câu 2.** Vì sao phải map service.name sang service_name?

*Đáp án:* Span attribute và Loki stream label có thể dùng tên khác nhau; query cần đúng tên label đã ingest.

**Câu 3.** Mặc định start/end time shift là bao nhiêu theo tài liệu Grafana hiện hành?

*Đáp án:* 0; -2s và 2s là giá trị bắt đầu phổ biến để thử, không phải bắt buộc.

**Câu 4.** Filter by trace ID có chỉ lấy logs của span đang chọn không?

*Đáp án:* Không. Nó lọc logs theo trace ID, có thể gồm logs của toàn trace.

**Câu 5.** Khi nào Filter by span ID hoạt động?

*Đáp án:* Khi log records có span ID và query có thể lọc đúng field đó.

**Câu 6.** Nếu không có trace ID trong logs thì sao?

*Đáp án:* Query có thể fallback về time-range filtering; kết quả chỉ là logs cùng phạm vi thời gian/service, không chắc thuộc request đó.

**Câu 7.** Vì sao tag mapping đúng tên nhưng link vẫn không xuất hiện?

*Đáp án:* Span có thể không chứa mapped tag nào có giá trị; link chỉ xuất hiện khi có ít nhất một tag phù hợp.

**Câu 8.** ${__tags} làm gì trong custom query?

*Đáp án:* Nội suy các tag filters đã map vào cú pháp query của log data source, chỉ dùng tags có trong span.

**Câu 9.** Vì sao structured metadata không thể đặt trong stream selector với pod?

*Đáp án:* Stream selector chỉ lọc indexed labels; structured metadata phải được lọc trong pipeline/custom query.

**Câu 10.** Bật Use custom query thì hai filter toggles thế nào?

*Đáp án:* Filter by trace ID/span ID bị disable; custom query chịu trách nhiệm lọc trực tiếp.

**Câu 11.** Time shift lớn có luôn tốt hơn không?

*Đáp án:* Không. Nó có thể lấy nhiều logs không liên quan và tăng chi phí query.

**Câu 12.** Cấu hình Tempo Trace to logs có tự tạo link từ Loki log line về trace không?

*Đáp án:* Không. Chiều logs→trace cần cấu hình Loki Derived fields riêng.

## 29. Tài liệu tham khảo chính thức và lưu ý phiên bản

Giao diện và các tùy chọn Trace to logs có thể thay đổi theo Grafana release. Đối chiếu với phiên bản đang vận hành:

- [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): data source đích, time shifts, tag mappings, trace/span ID filters, custom query, Loki Derived fields và provisioning.
- [Grafana — Configure the Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/): Trace to logs, Trace to metrics, Trace to profiles và custom query variables.
- [Grafana — Additional settings and custom query variables](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/additional-settings/): các biến span/trace và cài đặt datasource.
- [Grafana — Troubleshoot Tempo data source issues](https://grafana.com/docs/grafana/latest/datasources/tempo/troubleshooting/): link không hiện, query không trả data, tag mismatch, structured metadata và time shifts.
- [Grafana Loki — Log queries](https://grafana.com/docs/loki/latest/query/log_queries/): stream selectors, parser và pipeline filters.
- [Grafana Loki — Labels](https://grafana.com/docs/loki/latest/get-started/labels/): label cardinality và cách tổ chức labels/metadata.
- [Grafana — Trace correlations](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/trace-correlations/): các link tùy chỉnh theo trace/span context.

Các tên service, labels, IDs, timestamp và LogQL trong bài là ví dụ huấn luyện. Cần thay bằng schema thực và kiểm tra query trong Explore trước khi áp dụng vào production.

## 30. Tổng kết

Để **đi từ trace đến log theo dịch vụ, định danh và thời gian**, cấu hình Trace to logs trên Tempo data source để chọn đúng Loki datasource, map resource/span attributes sang đúng Loki labels và đặt time shifts phù hợp. Filter by trace ID hữu ích để xem logs của toàn trace; filter by span ID chỉ thu hẹp chính xác khi logs có span ID. Khi schema logs dùng JSON, structured metadata hoặc fields khác mặc định, bật custom query và dùng các biến như ${__tags}, ${__trace.traceId} và ${__span.spanId} để tạo LogQL phù hợp.

Điều cần kiểm chứng là query được sinh ra thực sự khớp **service, tenant, định danh và thời gian**. Tag mapping không tự chuyển metadata thành index label; time shift không sửa timestamp; link không tạo logs; và kết quả cùng thời điểm không tự chứng minh thuộc cùng request. Khi cần chiều ngược, cấu hình Loki Derived fields riêng. Một correlation đáng tin giúp người trực mở đúng logs từ span và tiếp tục điều tra mà không trộn services, bỏ sót do time skew hoặc làm tăng cardinality không cần thiết.
