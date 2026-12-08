# Phân biệt cây span với sơ đồ phụ thuộc dịch vụ

Một request `checkout` đi qua API gateway, service checkout, payment và database. Khi mở trace của request đó trong Grafana, người trực thấy một **cây span** với root span và các span con lồng nhau theo quan hệ parent-child. Khi mở **Service Graph**, họ lại thấy các nút checkout, payment, database và những cạnh thể hiện giao tiếp giữa chúng. Hai hình có thể cùng bắt nguồn từ trace data, nhưng trả lời hai câu hỏi khác nhau.

**Cây span** trả lời: “Trong một trace cụ thể, những thao tác nào đã diễn ra, theo quan hệ nhân quả nào, và mỗi thao tác chiếm bao nhiêu thời gian?”. **Sơ đồ phụ thuộc dịch vụ** trả lời: “Trong một khoảng quan sát, những service/component nào giao tiếp với nhau, lưu lượng, lỗi và độ trễ giữa các cạnh ra sao?”.

Bài thuộc chương **Hiển thị trace** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

> **Điểm cốt lõi:** Cây span là cấu trúc bên trong **một trace**. Service graph là **topology tổng hợp** từ các quan hệ giao tiếp được suy ra qua nhiều spans/traces. Một span tree không phải service graph thu nhỏ; một service graph cũng không cho biết thứ tự thao tác chi tiết của một request cụ thể.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **trace, span, root span, child span, span link** và service node/edge.
2. Đọc quan hệ **parent-child** trong cây span và xác định phạm vi của một request.
3. Đọc waterfall/timeline trong Grafana Tempo, hiểu start time, duration, overlap, status, attributes, events và links.
4. Phân biệt **span duration**, **trace duration**, **critical path** và tổng duration cộng dồn.
5. Hiểu vì sao một trace có thể chứa nhiều service, nhưng cây span vẫn thuộc một trace ID.
6. Giải thích service graph là topology giao tiếp tổng hợp theo service/component và time range.
7. Hiểu cách Tempo metrics-generator hoặc Grafana Alloy suy ra service graph từ cặp spans có quan hệ phù hợp.
8. Phân biệt service graph edges với parent-child edges trong một trace tree.
9. Đọc RED metrics (Rate, Errors, Duration) của span metrics và service graph.
10. Biết điều kiện để Service Graph view có dữ liệu: span metrics, service graph metrics và Prometheus-compatible metrics backend được liên kết.
11. Nhận diện ảnh hưởng của sampling, missing spans, propagation, naming, cardinality và retention.
12. Dùng Explore, Search, TraceQL và Service Graph để chuyển từ topology tới trace cụ thể.
13. Liên kết trace với logs Loki, metrics Prometheus và exemplars khi cấu hình hỗ trợ.
14. Điều tra lỗi/latency bằng cách chọn đúng góc nhìn thay vì suy diễn từ một sơ đồ.
15. Kiểm tra dashboard variables, datasource permissions, query limits, Save/reload và provisioning.

## 2. Từ telemetry đến hai góc nhìn

```mermaid
flowchart TD
    A["Ứng dụng instrument spans"] --> B["OpenTelemetry context propagation"]
    B --> C["Trace backend: Tempo"]
    C --> D["Một trace ID"]
    D --> E["Root span + child spans"]
    E --> F["Grafana Trace view: span tree / waterfall"]
    C --> G["Nhiều traces trong time window"]
    G --> H["Metrics-generator hoặc Alloy"]
    H --> I["Span metrics + service graph metrics"]
    I --> J["Prometheus-compatible metrics backend"]
    J --> K["Grafana Service Graph: nodes + edges + RED"]
    F --> L["Chọn span để đọc chi tiết"]
    K --> M["Chọn edge/node để tìm traces liên quan"]
```

Hai luồng hiển thị có quan hệ với nhau nhưng không giống nhau:

- Trace view lấy **các spans thuộc một trace** và trình bày cấu trúc parent-child.
- Service Graph lấy các spans đủ điều kiện, ghép các quan hệ giao tiếp giữa service/component và tạo metrics/topology theo khoảng thời gian.
- Một trace có thể giúp giải thích **một cạnh** trên graph.
- Một cạnh trên graph thường tổng hợp **nhiều request/traces**, không phải một request duy nhất.

### 2.1. So sánh nhanh

| Tiêu chí | Cây span / Trace view | Service dependency graph |
|---|---|---|
| Phạm vi | Một trace ID | Nhiều spans/traces trong time window |
| Đơn vị cơ bản | Span | Service/component node và request edge |
| Quan hệ | Parent-child trong trace | Giao tiếp giữa hai service/component |
| Trình bày | Cây + timeline/waterfall | Node-edge graph |
| Thời gian | Start/duration của từng span | Rate/error/duration tổng hợp trên cạnh/nút |
| Câu hỏi | Request này đã làm gì? | Các service phụ thuộc/gọi nhau thế nào? |
| Độ chi tiết | Operation/span attributes, events, links | Topology và metrics theo nhóm |
| Chọn dữ liệu | Trace ID/Search/TraceQL | Service graph metrics và filters |
| Không thể thay thế | Không cho topology lịch sử toàn hệ thống | Không cho thứ tự thao tác của một request |
| Phù hợp | Debug một request chậm/lỗi | Tìm dependency lỗi, hotspot, thay đổi topology |

### 2.2. Hai hình có thể dùng cùng màu nhưng ngữ nghĩa khác

Trong trace view, một span đỏ thường phản ánh **status/error** của span theo trace data. Trong Service Graph, cạnh đỏ hoặc có error rate cao phản ánh **metrics tổng hợp** theo service pair và time window. Màu phụ thuộc cấu hình visualization; phải đọc legend/tooltip, không mặc định mọi màu đỏ có cùng định nghĩa.

## 3. Mô hình trace: Trace ID và Span ID

Theo OpenTelemetry, trace là tập hợp các spans có cùng **Trace ID**. Mỗi span có **Span ID** riêng và có thể ghi **Parent Span ID** để xác định span trực tiếp gây ra nó.

### 3.1. Các thành phần cốt lõi

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Trace ID | Định danh trace xuyên các service | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Span ID | Định danh một operation trong trace | `00f067aa0ba902b7` |
| Parent Span ID | Span cha trực tiếp, rỗng với root | `b7ad6b7169203331` |
| Name | Tên operation | `POST /checkout` |
| Start time | Thời điểm bắt đầu span | `10:12:34.100 UTC` |
| End time | Thời điểm kết thúc | `10:12:34.820 UTC` |
| Duration | End − Start | `720 ms` |
| Kind | Vai trò span | `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER`, `INTERNAL` |
| Status | Trạng thái span | `OK`, `ERROR`, `UNSET` |
| Attributes | Key-value mô tả operation/resource | `http.request.method=POST` |
| Events | Mốc sự kiện bên trong span | exception, retry event |
| Links | Tham chiếu tới SpanContext khác | producer span của message |

Trace ID nhận diện cả trace; Span ID nhận diện một span. **Không dùng service name làm định danh duy nhất của span** vì một service có thể tạo rất nhiều spans.

### 3.2. Root span và child span

- **Root span** không có parent span trong trace hiện tại; thường đại diện operation cấp cao nhất như một request vào API.
- **Child span** ghi operation được khởi tạo trong phạm vi parent, ví dụ gọi payment hoặc truy vấn database.
- Một span có thể có **nhiều child spans**.
- Child span có thể lại làm parent của các spans sâu hơn.
- Quan hệ parent-child tạo thành cấu trúc cây có hướng, không tạo chu trình trong một trace hợp lệ.

### 3.3. Span links không phải parent-child

Một span có thể chứa links tới một hoặc nhiều SpanContexts khác. Link có thể trỏ tới span trong **cùng trace hoặc trace khác** và không thay đổi parent span ID hay tự đưa span kia thành ancestor.

Dùng links trong các tình huống như:
- Consumer xử lý một batch message được tạo bởi nhiều producer spans.
- Scatter-gather/fan-in kết hợp nhiều công việc độc lập.
- Background job tiếp nối nguyên nhân từ trace trước.
- Causal relationship không phù hợp với một cây parent-child duy nhất.

Vì thế, không phải mọi quan hệ nhân quả trong hệ thống đều có thể được biểu diễn bằng một nhánh cây đơn giản.

### 3.4. Context propagation nối các service

Để backend ghép spans của frontend, checkout và payment vào cùng trace, ứng dụng phải **truyền trace context** qua ranh giới process/protocol phù hợp. Nếu service không propagate context hoặc tự tạo trace mới, request có thể bị tách thành các trace độc lập.

Một hệ thống vẫn có thể tạo spans cục bộ nhưng thiếu liên kết xuyên service. Khi đó trace tree bị cụt, còn Service Graph có thể thiếu/méo cạnh tương ứng.

## 4. Đọc cây span trong Grafana Tempo

Grafana Tempo data source cho phép tìm traces, chạy TraceQL và mở trace trong **Explore trace view**. Trace view trình bày các spans theo quan hệ parent-child và timeline.

### 4.1. Header, minimap và timeline

| Thành phần UI | Công dụng |
|---|---|
| Trace header | Tên root span, Trace ID, metadata tổng quan |
| Search | Tìm/highlight spans theo nội dung phù hợp |
| Minimap | Nhìn tổng thể timeline và zoom vào vùng nhỏ |
| Timeline | Danh sách spans theo cấu trúc cây |
| Expand/collapse children | Mở/thu gọn các spans con |
| Service name | Service tạo span |
| Operation name | Operation được ghi nhận |
| Duration bar | Thời gian span hoạt động trên timeline |
| Span details | Attributes, resource attributes, events, links, status |

Nhấp vào span row để xem details. Dùng minimap để zoom vào khoảng thời gian có thao tác chậm, retry hoặc exception.

### 4.2. Waterfall không phải biểu đồ cộng thời lượng

Ví dụ một request:

```text
Trace: POST /checkout — total 720 ms
0 ms                                                        720 ms
root checkout SERVER  [=======================================]
  validate cart         [====] 60 ms
  call payment CLIENT          [======================] 410 ms
    payment SERVER              [====================] 380 ms
      database CLIENT              [=======] 120 ms
  write order CLIENT                                [======] 95 ms
```

Các spans có thể **chồng lấn** vì fan-out/concurrency. Child spans thường nằm trong khoảng của parent nhưng không nhất thiết mỗi child bắt đầu ngay sau child trước. Vì vậy:

- Không cộng tất cả duration để suy ra trace duration.
- Trace duration theo khoảng từ span bắt đầu sớm nhất tới span kết thúc muộn nhất trong trace; thường trùng root span duration khi root bao trùm toàn bộ công việc, nhưng có thể khác ở trace bất đồng bộ/long-running. Trong TraceQL, `duration` là alias của `span:duration`; dùng `trace:duration` khi muốn lọc theo toàn trace.
- Một child span 380 ms trong parent 410 ms không có nghĩa parent thêm 410 ms ngoài child.
- Parallel calls có thể tổng duration cộng dồn lớn hơn thời gian request thực tế.

### 4.3. Critical path

**Critical path** là chuỗi spans ảnh hưởng tới thời gian hoàn tất end-to-end của trace theo thuật toán/cách phân tích critical path. Span nằm ngoài critical path có thể tốn tài nguyên nhưng không kéo dài response time của request cụ thể theo cùng mức.

Trong Grafana trace view, critical path có thể được highlight trong duration bar tùy version/visualization. Dùng nó để ưu tiên span có tác động tới latency, sau đó mở attributes/events để xác định nguyên nhân. Không coi span dài nhất luôn là critical path nếu có concurrency hoặc timing khác.

### 4.4. Span details: status, attributes, events và links

Khi mở một span, kiểm tra:

- **Span attributes:** HTTP method/status, route, database operation, messaging destination, retry count, peer service.
- **Resource attributes:** `service.name`, service version, deployment environment, k8s namespace/pod, cloud region.
- **Events:** exception, timeout, retry, cancellation, domain event.
- **Status:** OK, ERROR hoặc UNSET.
- **Links:** các span contexts liên quan không nằm trong parent-child tree.

Không giả định mọi exporter gửi đầy đủ exception stack hoặc request attributes; schema và redaction policy phụ thuộc instrumentation.

### 4.5. Status UNSET không tự là thành công

OpenTelemetry có các trạng thái `Unset`, `Ok`, `Error`. `Unset` là mặc định/không được đặt, không tự có nghĩa một operation đã được xác nhận thành công. Nếu dashboard chỉ đếm `ERROR` spans, spans `UNSET` có thể không được tính là error nhưng cũng không nhất thiết đã được xác nhận OK.

HTTP status, exception event và span status có liên quan nhưng không hoàn toàn thay thế nhau. Cần hiểu instrumentation convention của ứng dụng.

## 5. Trace tree minh họa: một request qua nhiều service

Giả sử một request checkout có các spans:

| Span | Service | Kind | Parent | Duration | Status |
|---|---|---|---|---:|---|
| `POST /checkout` | checkout | SERVER | — (root) | 720 ms | OK |
| `validate-cart` | checkout | INTERNAL | checkout root | 60 ms | OK |
| `POST /charge` | checkout | CLIENT | checkout root | 410 ms | OK |
| `POST /charge` | payment | SERVER | checkout CLIENT span | 380 ms | ERROR |
| `SELECT payment_method` | payment | CLIENT | payment SERVER span | 120 ms | OK |
| `write-order` | checkout | CLIENT | checkout root | 95 ms | OK |

Các tên/duration/status là dữ liệu lab giả lập. Một trace tree có thể biểu diễn các spans ở nhiều service vì context được propagate. Tuy nhiên, mỗi span vẫn chỉ là một operation cụ thể với một span ID và parent context. Span `SELECT payment_method` thuộc service `payment`; Service Graph có thể tạo node database riêng từ các DB attributes của client span. Đây là ví dụ cho thấy **service tạo span** và **database component được gọi** là hai khái niệm khác nhau.

### 5.1. Một trace chỉ cho thấy một lần quan sát

Trace mẫu trên cho thấy **một request cụ thể** đã gặp lỗi ở payment. Nó không cho biết:
- Bao nhiêu phần trăm payment requests lỗi.
- Payment có bao nhiêu callers khác.
- Cạnh checkout → payment có lưu lượng bao nhiêu trong 1 giờ.
- Lỗi có ảnh hưởng tất cả replicas hay một instance.
- Sự cố bắt đầu từ lúc nào trong cả hệ thống.

Để trả lời các câu hỏi tổng hợp, cần metrics hoặc Service Graph trên một tập spans/traces và time window thích hợp.

## 6. Service dependency graph là gì?

Service Graph là một **sơ đồ node-edge** biểu diễn quan hệ giao tiếp giữa các service/component trong distributed system.

- **Node:** một service hoặc component được nhận diện từ tracing/resource attributes.
- **Edge:** request/giao tiếp được suy ra giữa client và server, producer và consumer, hoặc loại database interaction được hỗ trợ.
- **Metrics:** request count/rate, failed request rate và duration/latency được tạo từ các cặp spans phù hợp.
- **Time window:** khoảng thời gian dùng để tổng hợp; graph có thể thay đổi theo deployment, traffic hoặc filter.

### 6.1. Graph là topology tổng hợp, không phải một trace

Ví dụ:

```text
              ┌───────────────┐
              │   frontend    │
              └───────┬───────┘
                      │ 120 req/s
                      ▼
              ┌───────────────┐
              │   checkout    │
              └───┬───────┬───┘
                  │       │
          85 req/s│       │35 req/s
                  ▼       ▼
          ┌──────────┐  ┌──────────┐
          │ payment  │  │ inventory│
          └────┬─────┘  └──────────┘
               │
          70 req/s
               ▼
          ┌──────────┐
          │ paymentdb│
          └──────────┘
```

Đây là graph giả lập. Mỗi cạnh tổng hợp quan hệ giao tiếp qua nhiều requests trong time range; không thể đọc sơ đồ này như một request đi lần lượt qua tất cả node.

### 6.2. Cây span và service graph khác ở quan hệ

| Ví dụ quan hệ | Span tree | Service graph |
|---|---|---|
| checkout root → checkout validate | Parent-child trong cùng service | Có thể không tạo edge service-to-service vì cùng service |
| checkout client → payment server | Hai spans liên kết qua parent/context; thể hiện một lần gọi | Có thể tạo edge checkout → payment sau khi processor ghép cặp |
| payment server → payment-db client | Child/client span mô tả DB call | Có thể tạo edge payment → database node nếu attributes/conventions phù hợp |
| Hai requests checkout → payment | Hai cây/trace khác nhau | Gộp vào cùng edge checkout → payment theo time window |
| Batch consumer link tới nhiều producer traces | Span link có thể tham chiếu nhiều trace | Service graph phụ thuộc loại producer/consumer span được hỗ trợ và cách ghép |

Không chuyển từng parent-child edge thành service edge một cách máy móc. Service graph processor tìm các **cặp spans đủ điều kiện** theo span kind và semantic attributes để xác định request giữa hai component.

### 6.3. Một service có thể có nhiều span names

`checkout` có thể tạo `POST /checkout`, `validate-cart`, `reserve-stock`, `authorize-payment`. Service graph thường gom theo **service identity** cho topology; span metrics có thể chi tiết theo operation/span name. Đừng nhầm node service `checkout` với node cho từng operation span.
## 7. Service graph được suy ra như thế nào?

Service graph không đơn thuần đếm mọi child span. Processor phải nhận diện **cặp spans đại diện một lần giao tiếp** giữa hai service/component. Các semantic conventions và span kind giúp xác định vai trò hai phía.

### 7.1. Những cặp span phổ biến

| Giao tiếp | Span phía gọi/phát | Span phía nhận | Ý nghĩa cạnh |
|---|---|---|---|
| HTTP/RPC trực tiếp | `CLIENT` | `SERVER` | Client service gọi server service |
| Messaging | `PRODUCER` | `CONSUMER` | Producer gửi message, consumer xử lý |
| Database | Thường là `CLIENT` có DB attributes | Có thể không có server span tương ứng trong trace | Service gọi database/component |

Đối với database, processor nhận diện database request từ span `CLIENT` có ít nhất một attribute như `db.namespace`, `db.name`, `db.system` hoặc `db.system.name`. Tên database node có thể được chọn theo thứ tự attributes như `peer.service`, `server.address`, địa chỉ peer mạng hoặc danh sách `database_name_attributes` đã cấu hình. Không phải mọi span database đều có đủ attributes để tạo node chính xác.

### 7.2. Một edge cần đủ thông tin ở hai phía

Ví dụ request HTTP:

```text
checkout service                        payment service
    CLIENT span  ----------------------> SERVER span
    span.kind=client                     span.kind=server
    peer.service/payment target          resource.service.name=payment
    trace_id = T1                        trace_id = T1
    parent/context relationship supports pairing
```

Khi processor nhận diện được cặp phù hợp, nó có thể ghi nhận một request edge `checkout → payment`. Processor giữ các spans đủ điều kiện trong bộ nhớ đệm để chờ span đối ứng tới hoặc hết thời gian chờ; nếu chỉ có client span hoặc chỉ có server span, graph có thể thiếu cạnh, lệch số lượng hoặc tạo virtual node khi có peer attribute phù hợp. Processor cần nhìn thấy hai phía của cùng trace: nếu spans của trace bị phân tán tới nhiều metrics-generator/collector instances mà không có cơ chế định tuyến phù hợp, việc ghép cặp có thể thất bại.

### 7.3. Messaging và bất đồng bộ

Một producer tạo message, consumer có thể xử lý sau đó trên worker/process khác. Span producer và consumer có thể có timing không chồng nhau và có thể liên kết bằng trace context hoặc span links. Service graph hỗ trợ các quan hệ producer/consumer theo conventions; tuy vậy, propagation, batch handling và sampling có thể ảnh hưởng việc ghép. Tuy nhiên, **span link tự nó không đồng nghĩa với cặp parent-child mà service graph processor cần để tạo edge**. Với batch consumer có links tới nhiều producer traces, hãy kiểm tra span kinds và parent relationship thực tế; không giả định mỗi link sẽ tạo một cạnh riêng.

Đừng đọc edge messaging như một HTTP call đồng bộ. Thời gian producer gửi message và thời gian consumer xử lý message là hai khoảng khác nhau; latency end-to-end phụ thuộc cách trace/causality được instrument.

### 7.4. Edge không phải lúc nào cũng tương ứng với mọi span con

- Span `INTERNAL` có thể mô tả xử lý trong cùng service, không tạo edge giữa hai service.
- Một client span không có peer/service identity rõ có thể không tạo node đích đúng; nếu server không instrument nhưng client span có peer attribute, processor có thể biểu diễn phía server bằng một virtual node. Chi tiết khác nhau theo implementation: Tempo metrics-generator có cấu hình `peer_attributes`; servicegraph connector trong Alloy/Collector có thể dùng tên mặc định cho phía không instrumented. Kiểm tra đúng component/version thay vì giả định hai processor xử lý giống hệt.
- Một server span có thể bị thiếu do instrumentation ở phía nhận.
- Một span bị filter/drop ở collector hoặc bị sampling trước bước tạo metrics có thể làm cặp không đầy đủ.
- Tên service/DB thiếu hoặc không nhất quán có thể tạo node trùng hay node không xác định.

Do đó graph là **ước lượng topology dựa trên telemetry đủ điều kiện**, không phải sơ đồ kiến trúc được khai báo chính thức.

## 8. Tạo Service Graph metrics: Tempo metrics-generator và Grafana Alloy

Tempo có thể tạo metrics từ traces bằng **metrics-generator** (component tùy chọn). Grafana Alloy hoặc OpenTelemetry Collector cũng có thể tạo span metrics/service graphs trong collector pipeline. Metrics được gửi tới backend tương thích Prometheus để Grafana truy vấn và vẽ.

### 8.1. Luồng metrics-generator trong Tempo

```mermaid
flowchart LR
    A["Ứng dụng / OTel SDK"] --> B["OTLP traces"]
    B --> C["Tempo Distributor / Ingest"]
    C --> D["Trace storage"]
    C --> E["Metrics-generator processors"]
    E --> F["Service graphs"]
    E --> G["Span metrics"]
    F --> H["Prometheus remote_write"]
    G --> H
    H --> I["Prometheus / Mimir / compatible backend"]
    I --> J["Grafana Tempo data source + linked metrics source"]
    J --> K["Service Graph view"]
```

Metrics-generator có thể chạy các processor, thường gồm:
- **Service graphs:** ghép span pairs để tạo metrics giao tiếp giữa client/server hoặc producer/consumer.
- **Span metrics:** tạo RED metrics từ spans theo các dimensions được cấu hình.
- **Host info:** tạo thông tin host từ resource attributes trong cấu hình phù hợp.

Metrics-generator là **tùy chọn**; các processors cũng cần được enable rõ ràng, vì mặc định chúng không tự tạo metrics. Có Tempo và trace search hoạt động không có nghĩa Service Graph metrics đã tự tồn tại. Metrics-generator chỉ tạo metrics từ spans khi được ingest sau thời điểm bật processor; nó không backfill metrics cho các traces đã ingest trước đó.

### 8.2. Luồng tạo metrics trong Grafana Alloy/Collector

Có thể tạo span metrics/service graphs trong collector pipeline trước khi traces được gửi tới Tempo hoặc trước bước sampling, tùy kiến trúc. Lợi ích là metrics có thể đại diện traffic đầy đủ hơn khi collector nhận toàn bộ spans trước khi loại bớt traces.

Cần xác định **chỉ một nơi** chịu trách nhiệm tạo cùng một bộ metrics nếu không có yêu cầu đặc biệt. Nếu vừa metrics-generator trong Tempo vừa Alloy/Collector cùng ghi metrics cho cùng traffic, có nguy cơ:
- Emit nhiều series có labels khác nhau khiến query `sum` double-count.
- Ghi sample trùng/out-of-order khi nhiều writer cùng ghi một label set.
- Tăng cardinality, compute và chi phí.
- Dashboard rate/error rate sai hoặc không ổn định.

### 8.3. Chọn vị trí tạo metrics khi có sampling

| Vị trí tạo metrics | Dữ liệu metrics phản ánh | Hạn chế |
|---|---|---|
| Tempo metrics-generator sau ingest | Các spans đã được Tempo nhận | Nếu upstream đã head-sample/drop, metrics chỉ phản ánh phần được giữ |
| Alloy/Collector trước sampling | Spans collector thấy trước khi sampling | Phải bảo đảm collector thực sự nhận đủ dữ liệu và không có drop trước đó |
| Alloy/Collector sau sampling | Tập spans còn lại sau sampling | Metrics phản ánh sample, không phải tổng traffic thực |

Sampling làm giảm traces được lưu; nó không làm thay đổi lượng traffic thật của ứng dụng. Nếu cần **request rate/error rate gần với toàn bộ traffic**, phải đặt metrics generation ở vị trí nhận spans trước bước sampling/drop có ảnh hưởng, hoặc dùng metrics instrumentation độc lập đã được xác minh.

### 8.4. Remote write và Prometheus-compatible backend

Metrics-generator ghi metrics qua **Prometheus remote-write protocol** tới metrics backend. Backend có thể là Prometheus, Grafana Mimir hoặc dịch vụ tương thích. Cần xác nhận:
- Endpoint/tenant và credentials remote write.
- Network/queue/retry health.
- Retention và scrape/query availability.
- Labels/dimensions và cardinality.
- Metric names có xuất hiện trong backend.
- Grafana data source trỏ đúng backend.

Nếu traces có trong Tempo nhưng metrics không có trong Prometheus, Service Graph view có thể trống dù trace view vẫn hoạt động.
## 9. Span metrics và service graph metrics khác nhau

Hai loại metrics cùng được sinh từ spans nhưng mô tả hai đối tượng khác nhau.

| Metric family | Đối tượng đo | Dimensions điển hình | Câu hỏi |
|---|---|---|---|
| Span metrics | Các span/operation | Service, span name, kind, status, custom attrs | Operation nào nhiều/lỗi/chậm? |
| Service graph metrics | Cạnh giữa các service/components | Client, server, peer/component, status/direction theo processor | Service nào gọi service nào và edge nào lỗi/chậm? |
| Host info | Host/resource metadata | Host ID, node name, source | Span đến từ host nào? |

### 9.1. Span metrics tạo RED

RED là:
- **Rate:** số lần operation/request mỗi giây.
- **Errors:** số lần operation thất bại hoặc rate của spans được đánh dấu error.
- **Duration:** phân bố thời gian thực hiện operation, thường dùng histogram để tính quantile.

Một processor span metrics có thể tạo:
- Counter cho số calls.
- Histogram cho duration.

Các metrics cụ thể và labels phụ thuộc phiên bản/cấu hình; ví dụ thường gặp là `traces_spanmetrics_calls_total` và histogram duration tương ứng. Grafana có thể hiển thị rate, error rate và p90/p95/p99 theo span name hoặc filters.

### 9.2. Service graph metrics đo cạnh

Ví dụ metric family:

```promql
traces_service_graph_request_total{
  client="checkout",
  server="payment"
}
```

Đây là counter số request giữa hai phía được processor nhận diện. Metric failed requests thường là `traces_service_graph_request_failed_total`. Service graph processor còn có histogram duration phía server `traces_service_graph_request_server_seconds` và phía client `traces_service_graph_request_client_seconds`; các histogram này cho biết hai phía đo thời gian khác nhau.

Rate có thể được truy vấn bằng:

```promql
sum by (client, server) (
  rate(
    traces_service_graph_request_total[5m]
  )
)
```

Query minh họa; metric name/labels phải kiểm tra trong backend thật. Không mặc định mọi Tempo/Alloy version đều xuất chính xác cùng naming hoặc dimensions.

### 9.3. Không lấy span metrics thay service graph

Span metrics theo operation có thể cho biết `payment POST /charge` chậm, nhưng không tự xác định đầy đủ caller nào gây ra tải đó. Service graph edge `checkout → payment` cho biết quan hệ caller/callee tổng hợp. Hai góc nhìn bổ sung cho nhau.

Ngược lại, service graph edge không hiển thị các thao tác nội bộ trong `payment`; để xem DB query cụ thể hoặc retry, mở trace tree và spans tương ứng.

## 10. RED metrics trên graph: đọc đúng đơn vị

| Chỉ số | Ý nghĩa | Cách đọc |
|---|---|---|
| Request Rate | Calls/requests trên edge mỗi giây | Edge checkout → payment nhận bao nhiêu requests/s? |
| Error Rate | Requests/span calls lỗi theo processor semantics | Edge nào có nhiều lỗi hoặc tỷ lệ lỗi cao? |
| Duration | Phân bố thời gian span/request được đo | p90/p95 duration của edge/operation là bao nhiêu? |

Một số Service Graph view trình bày bảng span metrics và node graph cạnh nhau. Chọn Rate/Error Rate/Duration hoặc node/edge có thể mở chi tiết metric query/traces liên quan, tùy Grafana version.

### 10.1. Rate khác total count

Nếu `rate()` trả 12 requests/s trong 5 phút, đó là **tốc độ trung bình theo cửa sổ**, không phải tổng 12 requests. Tổng requests trong cửa sổ có thể ước tính bằng counter increase, nhưng cần đúng counter, window và semantics.

### 10.2. Error rate có thể là số lỗi/giây, không phải phần trăm

Tên cột “Error Rate” trong một bảng có thể là failed requests/s hoặc một metric ratio tùy visualization/query. Đọc unit/tooltip/query. Không tự diễn giải thành **5%** nếu metric thực là 0.5 errors/s.

Nếu cần error percentage, tính:

\[
\mathrm{error\ percentage} =
100 \times \frac{\mathrm{failed\ requests}}{\mathrm{all\ requests}}
\]

với numerator/denominator cùng edge, time window, sampling policy và label scope. Nếu denominator bằng 0, tỷ lệ không xác định; không đổi thành 0% tự động.

### 10.3. Duration quantile không phải max hoặc average

p90 duration = 90% observations có duration bằng hoặc nhỏ hơn ngưỡng p90 theo histogram/quantile computation. Nó không phải max, không phải trung bình và không cho biết mọi request đều chậm bằng con số đó.

### 10.4. Metrics từ spans không nhất thiết bằng metrics ứng dụng

Service graph/RED metrics dựa trên **spans được nhận diện và giữ lại**. So với Prometheus application counters, số liệu có thể khác do:
- Sampling hoặc spans bị drop.
- Instrumentation không đồng nhất giữa client/server.
- Retries được đếm ở mỗi lớp khác nhau.
- Một request tạo nhiều spans.
- Edge pairing không đủ.
- Time alignment/aggregation khác nhau.

Không dùng trace-derived metrics như số đếm tuyệt đối toàn hệ thống khi chưa xác nhận sampling/completeness.
## 11. Cấu hình Service Graph trong Grafana

Để hiển thị Service Graph, cần có **traces** và **metrics sinh từ traces**. Chỉ cấu hình Tempo datasource để search trace là chưa đủ.

### 11.1. Điều kiện đầu vào

| Thành phần | Điều kiện cần |
|---|---|
| Ứng dụng | Instrument spans có service identity và span kind phù hợp |
| Context propagation | Client/server hoặc producer/consumer spans có quan hệ để ghép |
| Metrics generation | Tempo metrics-generator hoặc Alloy/Collector tạo cả service graph metrics và span metrics |
| Metrics backend | Prometheus-compatible backend nhận metrics |
| Tempo datasource | Grafana kết nối đúng Tempo |
| Service Graph settings | Tempo datasource liên kết metrics datasource chứa graph metrics |
| Permissions | User có quyền query traces và metrics backend |
| Time range | Có dữ liệu trong khoảng được chọn |

### 11.2. Bật generation ở Tempo

Ở kiến trúc tự quản lý, cần:
1. Bật Tempo **metrics-generator** theo mode triển khai.
2. Enable processor **service-graphs** và **span-metrics** theo cấu hình tương ứng; processors có thể disabled mặc định nên phải xác minh danh sách enabled.
3. Cấu hình remote write tới Prometheus-compatible backend.
4. Kiểm tra generator nhận spans, queue/lag và remote write không lỗi. Nếu metrics-generator chỉ được bật hôm nay, nó không tự tạo lại metrics cho traces đã ingest trước đó.
5. Kiểm tra metrics service graph/span metrics xuất hiện ở backend.
6. Kiểm tra cardinality và retention.

Tên processor/cấu trúc YAML có thể khác theo phiên bản Tempo và mode (monolithic/microservices). Dùng tài liệu cấu hình đúng phiên bản, không sao chép một snippet cũ vào production mà chưa kiểm tra.

### 11.3. Cấu hình qua Grafana Alloy

Nếu tạo metrics trong Alloy, cấu hình pipeline để:
- Nhận OTLP traces.
- Chạy service graph connector/processor và span metrics processor phù hợp.
- Gửi trace tới Tempo nếu cần lưu/query.
- Gửi generated metrics tới Prometheus-compatible backend.
- Xác nhận vị trí của sampling processor so với metrics generation.
- Tránh cấu hình hai đường cùng emit một bộ metrics nếu không chủ ý.

Tên component và thuộc tính config của Alloy thay đổi theo release. Kiểm tra Alloy component reference cho version đang triển khai.

### 11.4. Liên kết metrics datasource trong Tempo datasource

Trong Grafana:
1. Mở **Connections / Data sources** (menu có thể khác theo version).
2. Chọn Tempo datasource đang dùng.
3. Mở phần **Service Graph** hoặc các additional settings liên quan.
4. Chọn Prometheus datasource đã nhận service graph/span metrics.
5. Kiểm tra cấu hình span metrics và service graph metrics theo datasource version.
6. Save & test nếu UI cung cấp.
7. Mở Explore/Service Graph view và chọn time range có dữ liệu.

Không chọn nhầm Prometheus datasource của môi trường khác, tenant khác hoặc backend chỉ chứa application metrics mà không nhận trace-derived metrics.

### 11.5. Service Graph view khác Node graph panel

- **Service Graph view** của Tempo là trải nghiệm dựng sẵn dùng metrics span/service graph và hiển thị bảng RED cùng node graph.
- **Node graph panel** là visualization tổng quát trong Grafana, có thể dùng data frame nodes/edges theo schema yêu cầu.
- Một trace view/waterfall không phải Node graph panel.
- Dữ liệu service graph cần metrics backend và mapping; Node graph panel không tự suy ra topology từ mọi trace query.

Nếu muốn tạo dashboard custom, có thể query metrics graph ở Prometheus rồi chuyển thành data frame theo schema node/edge, nhưng phải giữ dimensions và mapping đúng.

## 12. Tìm trace cụ thể: Search, TraceQL và trace view

Service Graph giúp tìm service pair/operation đáng quan tâm. Sau đó cần mở các traces để xem span tree.

### 12.1. Search query builder

Trong Explore với Tempo datasource:
1. Chọn query type **Search**.
2. Chọn service name, span name, duration hoặc attributes có sẵn.
3. Đặt time range phù hợp.
4. Run query.
5. Chọn trace ID để mở trace diagram.
6. Chọn span result nếu cần mở trace và focus vào span tương ứng.

Search giúp lọc trace theo các điều kiện phổ biến. Kết quả có thể bị giới hạn bởi query limit và span limit.

### 12.2. TraceQL editor

Khi cần filter cấu trúc spans hoặc quan hệ parent/child, dùng TraceQL. Ví dụ tìm spans lỗi của service frontend:

```traceql
{ resource.service.name = "frontend" && span:status = error }
```

Một query tìm span operation chậm hơn 500 ms:

```traceql
{ resource.service.name = "payment" && span:duration > 500ms }
```

Muốn tìm trace có tổng khoảng thời gian từ span đầu tiên tới span cuối cùng vượt 2 giây, dùng trace-level intrinsic:

```traceql
{ trace:duration > 2s }
```

Trong TraceQL, `duration` không có scope là alias của `span:duration`, không phải duration toàn trace. Chọn rõ `span:duration` hoặc `trace:duration` để tránh so nhầm operation latency với end-to-end trace duration.

TraceQL query trả về spansets và traces liên quan. Chọn **Traces** hoặc **Spans** table format theo mục đích:
- Traces: nhìn trace-level result.
- Spans: flatten span rows để so sánh/transform từng span.
  
Cú pháp, intrinsic fields và attribute scopes cần theo TraceQL version. Ví dụ là khung học tập; autocomplete trong editor và tài liệu phiên bản là nguồn kiểm chứng.

### 12.3. Structural query khác service graph query

TraceQL có thể tìm spans có quan hệ parent/child trong một trace và lọc các span sets. Service Graph view truy vấn metrics topology tổng hợp. Một TraceQL query không tự tạo metrics remote-write hay service graph nếu pipeline generation chưa được cấu hình.

Ví dụ tìm trace trong đó frontend có một descendant span thuộc payment và span payment bị lỗi:

```traceql
{ resource.service.name = "frontend" } >> { resource.service.name = "payment" && status = error }
```

Toán tử `>>` diễn tả quan hệ descendant trong trace. Nó giúp truy vấn call chain của các trace phù hợp; nó không tạo node/edge topology tổng hợp như Service Graph.

### 12.4. Search không nhất thiết trả trace mới nhất

Tempo search có thể scan song song trong time range và trả về số lượng kết quả đầu tiên đạt limit. Vì vậy kết quả mặc định có thể không phải các trace mới nhất. Nếu cần lấy trace mới nhất, dùng TraceQL hint `with (most_recent=true)` khi phiên bản hỗ trợ; ví dụ `{ status = error } with (most_recent=true)`. Hint này yêu cầu Tempo tìm sâu hơn và có chi phí cao hơn search nhanh mặc định; kiểm tra phiên bản/tài liệu trước khi dùng trong dashboard thường trực.

Không dùng một search result có giới hạn làm bằng chứng rằng **không còn trace nào khác**.

### 12.5. Trace ID và Span ID trong dashboard

Có thể dùng dashboard variable `traceId` để mở một trace cụ thể trong Traces visualization hoặc panel phù hợp. Grafana Traces panel có thể nhận Trace ID qua variable/query. Với bảng TraceQL results, data link có thể truyền field `traceID` của row sang dashboard variable.

Khi cấu hình:
- Giữ Trace ID dạng string.
- Kiểm tra đúng field name trong data frame.
- Truyền UID/slug và variable đích chính xác.
- Giữ time range nếu query cần.
- Kiểm tra người dùng có quyền truy cập Tempo datasource.

Không truyền `spanID` vào biến `traceId` hoặc ngược lại.
## 13. Đọc Service Graph: node, edge và topology theo thời gian

### 13.1. Hướng cạnh

Một cạnh `checkout → payment` thể hiện checkout là phía client/caller và payment là phía server/callee theo quy tắc suy luận của processor. Đọc đúng chiều giúp xác định nơi phát sinh request và nơi xử lý request.

Tuy nhiên:
- Edge có thể đại diện HTTP/RPC, messaging hoặc database interaction theo convention.
- Không phải mọi cạnh đều là request đồng bộ.
- Tên node có thể là service, database component hoặc peer được suy ra.
- Một node database không nhất thiết tương ứng với một service có process riêng.
- Cần xem tooltip/edge metadata để biết chiều, loại và metric.

### 13.2. Edge metrics không phải span tree

Ví dụ Service Graph hiển thị:
- checkout → payment: 80 req/s, error rate 2.5%, p90 430 ms.
- checkout → inventory: 35 req/s, error rate 0.1%, p90 90 ms.

Đây là **metrics tổng hợp** theo edge/time range. Không thể kết luận request cụ thể nào mất 430 ms chỉ từ p90. Mở trace liên quan để xem các spans thực và tìm request mẫu có duration/error phù hợp.

### 13.3. Node metrics và edge metrics

Một service có thể có nhiều incoming/outgoing edges. Nếu node payment có error rate cao:
- Xem các cạnh đi vào payment để xác định callers.
- Xem các cạnh payment → database/other services để tìm downstream.
- Mở span metrics theo operation để tìm route/operation có lỗi.
- Chọn traces liên quan để kiểm tra từng request.

Không cộng error rate của nhiều edges để tạo error rate của node nếu denominators/populations khác nhau.

### 13.4. Topology lịch sử

Service Graph có thể thay đổi theo time range:
- Deployment thêm/bớt service hoặc dependency.
- Feature flag thay đổi luồng gọi.
- Một job nền bắt đầu tạo traffic mới.
- Sampling/telemetry pipeline thay đổi.
- Một dependency chỉ được gọi theo giờ hoặc theo loại request.

Nếu graph khác hôm qua, kiểm tra time range, metrics generation, sampling và service naming trước khi kết luận kiến trúc đã đổi.

### 13.5. Service identity và node trùng

OpenTelemetry dùng resource attribute `service.name` làm định danh quan trọng cho service. Nếu một service phát spans với tên:
- `checkout-api` ở pod A.
- `checkout` ở pod B.
- `checkout-v2` ở phiên bản mới.

Graph có thể hiển thị thành các node khác nhau dù nhóm vận hành coi đó là một service. Cần chuẩn hóa service identity, environment, namespace và deployment metadata theo convention.

Không gộp service names khác nhau bằng một transformation chỉ để đồ thị đẹp; xác nhận chúng thực sự cùng service/ownership trước khi hợp nhất.

## 14. Correlation: từ service graph tới trace, logs và metrics

Service Graph chỉ cho thấy **edge nào cần điều tra**. Trace view giúp tìm request cụ thể; Loki cho log event; Prometheus cho metrics hệ thống/app.

### 14.1. Từ edge tới trace

Trong Service Graph view, có thể chọn node/edge hoặc hàng span metrics để mở thông tin chi tiết/traces phù hợp theo phiên bản và cấu hình. Một workflow:

1. Chọn cạnh có request rate, error rate hoặc duration bất thường.
2. Ghi client/service, server/service, operation filters và time range.
3. Dùng links/traces search nếu Service Graph view cung cấp.
4. Mở một trace phù hợp trong Tempo.
5. Kiểm tra root span và child spans liên quan tới edge.
6. So sánh nhiều traces để phân biệt một outlier với pattern lặp lại.

Nếu chỉ mở một trace, không kết luận nó đại diện mọi request trên cạnh.

### 14.2. Trace to logs

Để mở log liên quan tới span:
- Cần trace/span có attributes hoặc context dùng để liên kết logs.
- Log phải chứa trace ID/span ID hoặc field correlation tương ứng.
- Tempo datasource và Loki datasource phải được cấu hình correlation/data links phù hợp.
- Người dùng cần quyền truy cập cả hai datasource.
- Timestamp/time range và tenant phải tương thích.

Một trace có thể không có log tương ứng nếu ứng dụng không log, log sampling/filtering hoặc retention khác nhau. Thiếu log không chứng minh span không xảy ra.

### 14.3. Trace to metrics và exemplars

Trace có thể liên kết với metrics thông qua:
- **Trace to metrics** query từ span time/service/attributes.
- **Exemplars**: một số metric samples mang trace ID để mở trace mẫu.
- Data links hoặc correlation configuration.

Exemplar không có nghĩa mỗi metric sample đều có trace ID. Tần suất exemplar và trace retention phụ thuộc instrumentation/backend. Nếu không có link, có thể query metric thủ công với cùng service/time window rồi mở trace bằng TraceQL/Search.

### 14.4. Chuẩn hóa labels/attributes giữa tín hiệu

| Khái niệm | Metrics | Logs | Traces |
|---|---|---|---|
| Service | `service`/label theo convention | `service_name` hoặc label tương ứng | Resource `service.name` |
| Environment | `environment` | `environment` | Resource attribute |
| Cluster | `cluster` | `cluster` | Resource attribute |
| Operation | route/operation label nếu có | log field nếu có | Span name/attribute |
| Trace ID | Exemplar/label nếu thiết kế phù hợp | field trong log | Trace ID |
| Request ID | Hạn chế làm metric label | log field | span attribute nếu có |

Tên fields có thể khác giữa hệ thống. Thiết kế mapping thống nhất; không thêm trace_id/request_id làm Prometheus labels hàng loạt vì cardinality tăng nhanh.

### 14.5. Phân biệt correlation với causality

Nếu một metric spike, log errors và trace errors xuất hiện cùng thời điểm, chúng có **tương quan thời gian**. Để xác định nguyên nhân:
- So thứ tự spans trong trace.
- Xác định service nào phát sinh lỗi đầu tiên.
- Kiểm tra downstream/upstream.
- Đối chiếu deployment/config change.
- Xem nhiều trace và metric windows.
- Kiểm tra retry/circuit breaker và clock skew.

Không kết luận service đứng trước trong graph luôn là nguyên nhân; edge chỉ thể hiện giao tiếp.

## 15. Khi nào dùng cây span, khi nào dùng service graph?

| Tình huống | Bắt đầu ở đâu? | Tiếp tục ở đâu? |
|---|---|---|
| Một request cụ thể chậm | Trace view/span tree | Span details, critical path, logs |
| Nhiều requests tới payment lỗi | Service Graph/span metrics | Chọn edge/operation rồi mở traces |
| Không biết service nào gọi database | Service Graph | Trace tree để xem query/operation |
| Một trace bị thiếu child spans | Trace view | Kiểm tra propagation/instrumentation/collector |
| Topology thay đổi theo deployment | Service Graph với absolute ranges | So metrics, service identity và traces |
| Một span có exception event | Trace view | Logs/context, source code, metrics |
| Một edge có latency p95 cao | Service Graph | Traces theo cùng service pair/time window |
| Cần biết call chain của request | Trace view | Root → children → links |
| Cần biết callers của service | Service Graph | Incoming edges và trace samples |

### 15.1. Không chọn góc nhìn sai câu hỏi

- Hỏi **“request này gọi gì?”** → Trace tree.
- Hỏi **“service nào gọi service này?”** → Service Graph.
- Hỏi **“operation nào đang chậm trên nhiều request?”** → Span metrics/RED.
- Hỏi **“log nào giải thích lỗi?”** → Loki liên kết từ span.
- Hỏi **“lưu lượng hệ thống có giảm không?”** → Prometheus/app metrics; trace-derived rate chỉ khi sampling/completeness phù hợp.
## 16. Troubleshooting: trace tree và service graph không khớp

### 16.1. Trace có nhưng Service Graph trống

Kiểm tra theo thứ tự:

1. Metrics-generator hoặc Alloy service graph processor đã được bật chưa?
2. Span metrics và service graph metrics có được tạo không?
3. Metrics có được remote-write thành công tới Prometheus-compatible backend không?
4. Query backend có metric family graph/span metrics trong time range không?
   - Với Tempo metrics-generator, có thể kiểm tra `tempo_metrics_generator_registry_active_series` có lớn hơn 0 không.
   - Kiểm tra `prometheus_remote_storage_samples_failed_total` có tăng liên tục không; metric này giúp phát hiện remote-write failures.
   - Query trực tiếp `traces_service_graph_request_total` và `traces_spanmetrics_calls_total` nếu cấu hình đang dùng các tên mặc định này.
5. Tempo datasource có liên kết đúng metrics datasource không?
6. Time picker có bao phủ lúc spans được ingest/generate không?
7. User có quyền query backend không?
8. Labels/dimensions có bị filter hoặc mismatch không?

**Trace search hoạt động không chứng minh Service Graph metrics đã được cấu hình.**

### 16.2. Trace tree bị cụt hoặc không có spans ở service downstream

Nguyên nhân có thể:
- Trace context không được propagate qua HTTP/RPC/message.
- Downstream chưa instrument hoặc exporter không gửi spans.
- Span bị drop/filter ở SDK/collector.
- Parent context không được truyền đúng.
- Sampling giữ root nhưng loại spans liên quan (tùy sampling strategy).
- Trace query time range/tenant/retention không đúng.
- Trace backend chưa ingest đủ các spans liên quan.

Đừng kết luận downstream không được gọi chỉ vì không thấy child span; đối chiếu logs/metrics/gateway và instrumentation.

### 16.3. Service Graph thiếu edge hoặc node lạ

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Có client span nhưng không có edge | Server span thiếu hoặc pair không match | Span kind, trace context, peer identity |
| Có server span nhưng không có client | Client instrumentation thiếu/drop | SDK/collector và client span |
| Edge tới `unknown`/node không mong muốn | Thiếu service/db attributes | `service.name`, db semantic attrs |
| Node service bị tách đôi | Service names không nhất quán | Resource attributes/version/environment |
| Edge rate thấp hơn app counters | Sampling/drop/pairing khác | Metrics generation location và coverage |
| Edge rate cao bất thường | Duplicate processors/remote write hoặc retries | Kiểm tra hai đường generation |
| Edge biến mất ở time range cũ | Retention hoặc metrics không backfill | Metrics backend retention |
| Graph chỉ hiện một phần topology | Filters/permissions/cardinality/query limits | Datasource config và graph filters |

### 16.4. Duration trong graph khác duration của trace mẫu

Graph có thể hiển thị p90/p95 theo tập spans trong time window; một trace view cho thấy duration của **một trace**. Không mong đợi hai số phải trùng nhau.

So sánh cần:
- Cùng operation/span kind/edge scope.
- Cùng time range.
- Cùng percentile/aggregation.
- Cùng sampling policy và dimensions.
- Hiểu metric generator ghi nhận span duration nào.

### 16.5. Search trả kết quả khác giữa hai lần chạy

Tempo search có thể không deterministic khi kết quả vượt query limit vì nó trả một số lượng kết quả đầu tiên từ parallel scan. Thu hẹp time range, filter service/span/duration, tăng limit trong giới hạn được phép hoặc dùng TraceQL option hỗ trợ thứ tự gần đây. Không dùng thứ tự trả về để suy luận chronology của toàn bộ incident.

### 16.6. TraceQL trả empty result

Kiểm tra:
- Đúng Tempo datasource/tenant.
- Time range bao phủ event.
- Resource attribute hay span attribute scope đúng.
- Status spelling/intrinsic syntax theo TraceQL version.
- Span limit/trace limit.
- Trace retention và ingest delay.

Thử query đơn giản trước, rồi thêm điều kiện từng bước. Không thay toàn bộ biểu thức cùng lúc.

## 17. Cardinality, sampling, retention và chất lượng topology

### 17.1. Cardinality tăng theo dimensions

Span metrics có thể thêm dimensions như service name, operation/span name, span kind, status code và custom attributes. Mỗi dimension có nhiều giá trị làm số time series tăng. Các field như request ID, trace ID, user ID, raw URL hoặc SQL literal có thể làm cardinality bùng nổ.

Service graph cũng có cardinality theo số cặp client/server/component. Cần:
- Dùng service identity và operation names có cardinality thấp.
- Tránh thêm user/request/trace ID vào dimensions.
- Chuẩn hóa route template thay vì URL có path ID.
- Giới hạn custom dimensions.
- Dùng cardinality analysis/dry run theo tài liệu Tempo.
- Theo dõi active series và giới hạn của metrics backend.

### 17.2. Sampling ảnh hưởng trace tree và graph khác nhau

| Tác động | Trace view | Service Graph |
|---|---|---|
| Head sampling trước collector metrics | Một số trace không được lưu | Nếu metrics generation sau sampling, metrics cũng thiếu các request đó |
| Metrics generation trước sampling | Trace vẫn có thể bị giảm | Metrics có thể đại diện nhiều spans hơn |
| Tail sampling | Trace được giữ/loại theo quyết định sau khi đã thấy spans | Vị trí metrics generation quyết định có đo trước hay sau quyết định |
| Span drop giữa pipeline | Cây có thể thiếu nhánh | Cặp edge có thể không đủ để ghép |
| Trace retention hết | Trace ID không còn mở được | Metrics có thể vẫn còn trong Prometheus |

Metrics và traces có retention khác nhau. Một graph edge có thể còn số liệu lịch sử khi trace samples đã hết retention; ngược lại trace còn trong Tempo nhưng metrics backend không giữ khoảng đó.

Với **ratio-based sampling**, Tempo metrics-generator có thể scale một số metrics nếu spans mang sampling ratio attribute và cấu hình `span_multiplier_key` trỏ tới attribute đó. Đây không phải cơ chế tự suy ra traffic bị mất; ratio phải được ghi chính xác trên spans. Cách này không áp dụng tương tự cho tail sampling, nơi quyết định giữ trace phụ thuộc nội dung trace.

### 17.3. Clock skew và thời gian span

Các spans ở nhiều process/host phụ thuộc đồng hồ hệ thống. Clock skew có thể làm:
- Child span nhìn như bắt đầu trước parent.
- Timeline có khoảng âm hoặc overlap bất thường.
- Duration giữa client/server lệch.
- Trace duration và metrics duration khó so.

Kiểm tra NTP/clock synchronization, timestamp source và exporter. Không tự sửa thứ tự cây dựa vào thanh waterfall nếu parent IDs đã xác định quan hệ; cây chủ yếu theo **parent references**, timeline theo timestamp.

### 17.4. Retry và edge counts

Một request từ checkout tới payment có thể retry 3 lần. Trace có thể có 3 client spans/payment server spans; service graph edge request count có thể phản ánh **các calls được ghép** theo processor semantics, không nhất thiết bằng số user transactions ở checkout.

Định nghĩa rõ “request” là incoming business request, outgoing RPC call, message delivery hay database call. Không so trực tiếp counters ở các lớp khác nhau mà không quy đổi.

### 17.5. Không coi graph là sơ đồ inventory chính thức

Service Graph chỉ hiển thị quan hệ được suy ra từ telemetry đủ điều kiện trong time range. Một dependency hiếm, chưa được gọi, bị sampling/drop hoặc thiếu instrumentation có thể không hiện. Dùng service catalog/CMDB/architecture map nếu cần **danh sách đầy đủ các service dự kiến**, rồi đối chiếu với graph quan sát được.
## 18. Tình huống điều tra: payment chậm trên nhiều requests

### 18.1. Quan sát từ Service Graph

Trong time range 10:00–10:30 UTC, Service Graph hiển thị cạnh checkout → payment:
- Request rate tăng từ baseline 40 lên 90 calls/s.
- Error rate tăng.
- p90 duration cao hơn bình thường.
- Cạnh checkout → inventory gần như ổn định.

Các con số là **giả lập**. Chúng chỉ cho biết edge checkout/payment có vấn đề trong khoảng xem, chưa chứng minh payment là nguyên nhân gốc.

### 18.2. Chuyển sang trace cụ thể

1. Chọn edge checkout → payment hoặc span metrics liên quan.
2. Dùng link/search để tìm traces có span operation tương ứng.
3. Lọc service payment, duration cao hoặc status error.
4. Mở một trace và đọc root span.
5. Mở child/client/server spans của payment.
6. Kiểm tra database span, retry events, HTTP status, exception và peer attributes.
7. Xem critical path để biết span nào ảnh hưởng latency end-to-end.
8. Lặp lại với nhiều traces, không chỉ một request.

### 18.3. Correlate với logs và metrics

- Mở logs Loki theo service/payment, time range và trace ID nếu log có correlation field.
- Xem Prometheus application counters/latency histogram để so với trace-derived metrics.
- Kiểm tra DB metrics, connection pool, saturation và error counters.
- Xác minh deployment/config changes và các dependency khác.
- Ghi lại bằng chứng và giả thuyết riêng biệt.

### 18.4. Một kết luận đúng mức

Ví dụ kết luận tốt:

> Trong khoảng 10:00–10:30 UTC, edge checkout → payment có p90 duration và error rate tăng theo trace-derived metrics. Nhiều traces mẫu cho thấy payment server spans kéo dài và có exception khi gọi database. Prometheus database pool metrics cũng tăng saturation trong cùng khoảng. Đây là bằng chứng củng cố giả thuyết database pool là yếu tố liên quan; cần tiếp tục xác minh thay đổi cấu hình/traffic trước khi kết luận nguyên nhân cuối cùng.

Không kết luận “payment là nguyên nhân” chỉ vì node payment có màu đỏ. Có thể lỗi phát sinh ở dependency phía sau hoặc request shape/traffic mix thay đổi.

## 19. Bài thực hành: phân biệt span tree và service graph

### Điều kiện lab

Cần Grafana với Tempo datasource và traces có nhiều spans qua ít nhất hai services. Để thực hành Service Graph view, cần thêm service graph/span metrics được tạo bởi Tempo metrics-generator hoặc Grafana Alloy/Collector và được ghi vào Prometheus-compatible backend đã liên kết trong Tempo datasource.

Nếu chỉ có trace storage, vẫn thực hành được phần span tree; đánh dấu Service Graph phần chưa có metrics là **NOT TESTED**, không tự tạo kết quả giả.

### Phần A — Đọc một trace tree

1. Mở Explore và chọn Tempo datasource.
2. Chọn Search, lọc service/span/time range phù hợp.
3. Chạy query và mở một trace ID.
4. Ghi Trace ID, root span, service và total duration.
5. Expand child spans để xem parent-child tree.
6. Mở một span, ghi span ID, parent ID, kind, status, attributes.
7. Xem events/links nếu có.
8. Quan sát minimap/timeline và critical path.
9. Ghi nhận spans có overlap/concurrency.
10. Giải thích vì sao không cộng duration mọi spans để ra trace duration.

### Phần B — Xác minh cấu trúc và context

1. Tìm một client span và server span liên quan.
2. So service identity, span kind, trace context và parent relationship.
3. Kiểm tra trace ID có được giữ xuyên service không.
4. Tìm một span link nếu dataset có batch/async processing.
5. Phân biệt link với parent-child.
6. Nếu thiếu downstream span, ghi các giả thuyết instrumentation/propagation/drop/retention.

### Phần C — Mở Service Graph view

Chỉ làm nếu metrics đã được tạo:

1. Kiểm tra Tempo metrics-generator/Alloy service graph processor.
2. Kiểm tra span metrics và service graph metrics ở Prometheus-compatible backend.
3. Kiểm tra Tempo datasource liên kết đúng metrics datasource.
4. Mở Service Graph view.
5. Chọn cùng time range với trace investigation.
6. Xem node, edge, rate, error rate và duration.
7. Chọn một cạnh checkout → payment và ghi lại hướng cạnh.
8. So với một trace cụ thể có liên quan.
9. Giải thích vì sao edge metrics không nhất thiết bằng duration của trace mẫu.

### Phần D — Tạo metric query kiểm tra

Nếu backend có metric names ví dụ:

```promql
sum by (client, server) (
  rate(traces_service_graph_request_total[5m])
)
```

Kiểm tra:
- Metric có tồn tại không?
- Labels thực có phải client/server không?
- Query trả series trong time range không?
- Có sampling/drop/duplicate generator không?
- Unit là requests/s hay total count?

Không sao chép metric name/label giả định nếu backend đang dùng naming khác.

### Phần E — TraceQL

1. Mở TraceQL editor trong Explore.
2. Tìm error spans theo service.
3. Tìm spans có duration vượt ngưỡng lab.
4. Thử Table Format Traces và Spans.
5. Chọn một span từ kết quả và mở trace view.
6. Đối chiếu span row với tree.
7. Thử thu hẹp time range và query limits.
8. Ghi nhận search result limit không đại diện toàn bộ traces.

### Phần F — Correlation đa tín hiệu

1. Từ span có trace ID, thử mở log liên quan trong Loki.
2. Từ metric exemplar nếu có, thử mở trace.
3. Dùng cùng service/environment/cluster/time range.
4. Đối chiếu event time và ingestion/retention.
5. Nếu không có log/trace link, kiểm tra cấu hình correlation và permissions.
6. Không suy missing log/trace thành không có request.

### Phần G — Save/readback

1. Tạo dashboard thử nghiệm với TraceQL/Trace visualization hoặc panel phù hợp.
2. Dùng variable Trace ID nếu cần mở một trace cụ thể.
3. Thêm data link từ trace result field đúng.
4. Save và reload.
5. Thử bằng Viewer có quyền datasource.
6. Nếu dashboard provisioned, kiểm tra source-of-truth/readback.
7. Ghi các bước chưa có nguồn/quyền là NOT TESTED.

### Phiếu nghiệm thu

| Mã | Tiêu chí đạt |
|---|---|
| **AC-01** | Định nghĩa được trace, span, root span và child span |
| **AC-02** | Phân biệt Trace ID với Span ID |
| **AC-03** | Đọc đúng parent-child trong trace tree |
| **AC-04** | Phân biệt span links với parent-child |
| **AC-05** | Đọc timeline/duration và không cộng duration chồng lấn |
| **AC-06** | Hiểu critical path và span status UNSET |
| **AC-07** | Định nghĩa Service Graph node/edge |
| **AC-08** | Phân biệt graph tổng hợp với một trace tree |
| **AC-09** | Giải thích cách ghép client/server và producer/consumer spans |
| **AC-10** | Nêu điều kiện metrics-generator hoặc Alloy để tạo graph |
| **AC-11** | Kiểm tra Prometheus-compatible backend và datasource link |
| **AC-12** | Phân biệt span metrics với service graph metrics |
| **AC-13** | Đọc đúng RED metrics và units |
| **AC-14** | Giải thích sampling, missing spans, retention và cardinality |
| **AC-15** | Dùng Explore/Search/TraceQL để mở trace cụ thể |
| **AC-16** | Correlate logs/metrics khi có trace ID/exemplars |
| **AC-17** | Chẩn đoán graph trống/edge thiếu theo pipeline |
| **AC-18** | Save/reload/dashboard variables/RBAC/provisioning được kiểm tra |
## 20. Checklist trước khi bàn giao dashboard trace

- [ ] Định nghĩa rõ dashboard đang trả lời câu hỏi về một trace hay topology nhiều services.
- [ ] Trace ID và Span ID được phân biệt đúng.
- [ ] Parent-child relationships được đọc từ span context, không suy chỉ từ vị trí trên màn hình.
- [ ] Span links được phân biệt với parent-child.
- [ ] Root span, start time, duration và status có ý nghĩa rõ.
- [ ] Không cộng duration chồng lấn để suy ra end-to-end duration.
- [ ] Critical path được dùng theo semantics của visualization/version.
- [ ] Status UNSET không tự được gọi là OK.
- [ ] Service Graph được giải thích là topology tổng hợp từ các spans đủ điều kiện.
- [ ] Hướng client/server hoặc producer/consumer trên edge được xác minh.
- [ ] Database node có attributes đủ để định danh.
- [ ] Metrics-generator hoặc Alloy service graph processor đã được cấu hình nếu cần graph.
- [ ] Span metrics và service graph metrics tồn tại ở Prometheus-compatible backend.
- [ ] Tempo datasource liên kết đúng metrics datasource.
- [ ] Sampling location và completeness được ghi rõ.
- [ ] Không có hai processor cùng emit duplicate metrics ngoài chủ ý.
- [ ] Cardinality dimensions không chứa request/trace/user IDs không cần thiết.
- [ ] Time range, tenant, service identity và filters nhất quán.
- [ ] RED metrics có unit/aggregation rõ; rate không nhầm với count hoặc percent.
- [ ] TraceQL/Search query limits không bị hiểu là toàn bộ traces.
- [ ] Correlation links tới Loki/Prometheus/Tempo được thử với quyền Viewer.
- [ ] Không đưa PII/secrets vào span attributes hoặc URLs.
- [ ] Retention của trace và metrics backend được xem xét riêng.
- [ ] Dashboard Save/reload và variables được kiểm tra.
- [ ] Provisioning source-of-truth/readback đạt nếu áp dụng.

## 21. Câu hỏi tự kiểm tra

1. Trace và span khác nhau ở đâu?
2. Một trace ID có thể chứa spans của nhiều services không?
3. Root span khác child span như thế nào?
4. Parent Span ID cho biết điều gì?
5. Span link khác parent-child relationship ở điểm nào?
6. Vì sao batch consumer có thể cần span links?
7. Vì sao trace context propagation quan trọng?
8. Trace view hiển thị những thành phần UI nào?
9. Waterfall timeline biểu diễn duration như thế nào?
10. Vì sao không cộng duration tất cả spans để tính trace duration?
11. Critical path là gì và vì sao span dài nhất không luôn là critical path?
12. Status UNSET có tự chứng minh operation thành công không?
13. Service Graph node và edge đại diện điều gì?
14. Vì sao một service graph edge có thể tổng hợp nhiều traces?
15. Cây span và service graph khác nhau ở phạm vi và quan hệ ra sao?
16. Những cặp span kind nào có thể giúp suy ra service graph edge?
17. Database node cần những loại attributes nào để được nhận diện?
18. Vì sao một INTERNAL span thường không tạo service-to-service edge?
19. Metrics-generator trong Tempo có phải component bắt buộc không?
20. Grafana Alloy có thể tạo service graph/span metrics ở đâu trong pipeline?
21. Vì sao phải liên kết Prometheus-compatible datasource với Tempo datasource?
22. Span metrics khác service graph metrics như thế nào?
23. RED là viết tắt của những tín hiệu nào?
24. Error Rate trên graph có luôn là phần trăm không?
25. p90 duration khác max và average ra sao?
26. Sampling trước metrics generation ảnh hưởng graph metrics như thế nào?
27. Vì sao hai processor cùng tạo metrics có thể double-count?
28. Vì sao request_id/trace_id không nên là dimensions metrics mặc định?
29. Vì sao graph thiếu edge không chứng minh service không giao tiếp?
30. Trace tree bị cụt có thể do những nguyên nhân nào?
31. Vì sao Search của Tempo có thể trả danh sách khác giữa hai lần chạy?
32. TraceQL giúp gì khi cần query quan hệ spans?
33. Từ một edge bất thường, quy trình nào giúp tìm trace cụ thể?
34. Làm thế nào liên kết span với Loki logs và Prometheus metrics?
35. Vì sao correlation theo thời gian không tự chứng minh causality?
36. Khi nào nên dùng Trace view, khi nào nên dùng Service Graph?
37. Vì sao service graph không thay thế service catalog/CMDB?
38. Retention trace và metrics khác nhau có thể tạo hiện tượng gì?
39. Clock skew có thể làm timeline nhìn bất thường như thế nào?
40. Cần bằng chứng gì trước khi kết luận một service là nguyên nhân sự cố?

## Ghi nhớ

**Cây span** mô tả các operation thuộc **một trace**, với root span, child spans, parent IDs, timeline, status, attributes, events và links. Nó giúp điều tra một request cụ thể, tìm thao tác chậm/lỗi và đọc critical path. Span link có thể nối các quan hệ causal không phù hợp với một cây parent-child đơn giản.

**Service dependency graph** mô tả topology giao tiếp **tổng hợp giữa services/components** trong time range. Nó được suy ra từ các cặp spans đủ điều kiện và thường dựa trên metrics tạo bởi Tempo metrics-generator hoặc Grafana Alloy/Collector, sau đó ghi vào Prometheus-compatible backend. Grafana cần truy cập Tempo traces và đúng metrics datasource để hiển thị Service Graph view.

Hai góc nhìn bổ sung nhau: graph giúp tìm edge/service cần chú ý; trace tree giúp giải thích request cụ thể. Luôn kiểm tra sampling, span pairing, service identity, cardinality, retention, units và quyền truy cập. Không coi graph là inventory đầy đủ, không coi một trace là đại diện mọi requests và không kết luận nguyên nhân chỉ từ màu node/edge.

## Tài liệu tham khảo

- [Grafana Docs — Traces in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/trace-integration/): trace header, minimap, timeline, span details và critical path.
- [Grafana Docs — Traces visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/traces/): Traces panel và dashboard variable Trace ID.
- [Grafana Tempo Docs — Visualize tracing data](https://grafana.com/docs/tempo/latest/visualize-traces/): Search, TraceQL, RED metrics, exemplars và Service Graph view.
- [Grafana Tempo Docs — Service graphs](https://grafana.com/docs/tempo/latest/metrics-from-traces/service_graphs/): cách processor suy ra service topology từ span pairs.
- [Grafana Tempo Docs — Enable service graphs](https://grafana.com/docs/tempo/latest/metrics-from-traces/service_graphs/enable-service-graphs/): bật service graph qua metrics-generator hoặc Grafana Alloy.
- [Grafana Tempo Docs — Metrics-generator](https://grafana.com/docs/tempo/latest/reference-tempo-architecture/components/metrics-generator/): vai trò, cách nhận spans và remote-write metrics backend.
- [Grafana Tempo Docs — Metrics-generator configuration examples](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-generator/configuration-examples/): bật processors, cấu hình remote write và kiểm tra metrics.
- [Grafana Tempo Docs — Choose where to generate metrics](https://grafana.com/docs/tempo/latest/metrics-from-traces/where-to-generate-metrics/): tác động của sampling và vị trí tạo metrics.
- [Grafana Tempo Docs — Service graph view](https://grafana.com/docs/tempo/latest/metrics-from-traces/service_graphs/service-graph-view/): bảng RED metrics, node graph và thao tác drill-down.
- [Grafana Docs — Service Graph and Service Graph view](https://grafana.com/docs/grafana/latest/datasources/tempo/service-graph/): điều kiện cấu hình datasource và metric families.
- [Grafana Docs — TraceQL editor](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-editor/): truy vấn cấu trúc parent/child và spansets.
- [Grafana Tempo Docs — Construct TraceQL queries](https://grafana.com/docs/tempo/latest/traceql/construct-traceql-queries/): intrinsic fields, scope và structural operators; phân biệt `span:duration` với `trace:duration`.
- [Grafana Docs — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/): khả năng Search, TraceQL, Service Graph và trace correlations.
- [OpenTelemetry — Trace data model](https://opentelemetry.io/docs/specs/otel/trace/data-model/): trace/span IDs, parent-child và span links.
- [OpenTelemetry — Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/): root/child spans, status semantics và link behavior.
- [OpenTelemetry — Traces concepts](https://opentelemetry.io/docs/concepts/signals/traces/): spans, attributes, events, links và status.

