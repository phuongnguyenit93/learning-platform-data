# Chọn cách hiển thị trace trong Explore hoặc panel hỗ trợ

## 1. Chọn đúng màn hình để đọc một trace

Khi một request checkout mất 2,4 giây, dashboard metrics có thể cho thấy p95 latency tăng, Loki có thể ghi một dòng timeout, nhưng để biết **thời gian bị tiêu tốn ở đâu** cần xem trace. Một trace gồm nhiều spans có quan hệ cha–con; mỗi span thể hiện một thao tác hoặc một đoạn công việc trong request. Cách hiển thị tốt giúp người trực thấy:

- Request đi qua **service, operation và dependency** nào;
- Span nào bắt đầu/kết thúc, kéo dài bao lâu và span nào là con của span khác;
- Thời gian chờ tập trung ở ứng dụng, database, queue hay dịch vụ bên ngoài;
- Span nào có status error, exception hoặc attribute quan trọng;
- Có thể mở **logs, metrics hoặc trace liên quan** từ cùng ngữ cảnh điều tra không.

Trong Grafana, người dùng thường bắt đầu với **Explore** để tìm trace hoặc mở một trace ID cụ thể. Khi muốn đưa trace vào một dashboard cố định, có thể dùng **Trace visualization/panel hỗ trợ trace data** nếu phiên bản Grafana và data source hỗ trợ. Với góc nhìn quan hệ giữa các service, có thể dùng **Service Graph** hoặc Node Graph dựa trên dữ liệu service graph đã được tạo. Đây là các cách nhìn khác nhau, không thay thế lẫn nhau.

Bài học thuộc chương **Hiển thị trace** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **trace**, **span**, **Trace view/waterfall**, **Trace panel** và **Service Graph/Node Graph**.
2. Chọn đúng cách mở trace trong **Grafana Explore** qua search, TraceQL hoặc trace ID.
3. Đọc cấu trúc parent–child, start time, duration, status, attributes, events và links của spans.
4. Viết các truy vấn TraceQL cơ bản theo resource attributes, span attributes, status và duration.
5. Chọn panel hiển thị trace khi query trả đúng trace data và visualization được phiên bản hỗ trợ.
6. Dùng service graph để quan sát quan hệ service khi telemetry và metrics cần thiết đã được cấu hình.
7. Thiết kế drilldown từ trace sang Loki logs, Prometheus metrics, exemplars và runbook.
8. Chẩn đoán trace thiếu span, duration bất thường, No data, sampling, retention, clock skew và lỗi quyền.
9. Kiểm tra dashboard variables, transformations, time range, data links và provisioning mà không làm mất cấu trúc trace.

> **Quy tắc chọn cách nhìn:** Dùng **Explore/Trace view** để tìm và đọc một request cụ thể; dùng **Trace panel** khi cần nhúng một tập trace vào dashboard và phiên bản hỗ trợ; dùng **Service Graph** để hiểu đường đi và quan hệ giữa các dịch vụ ở mức tổng thể. Đừng dùng một Node Graph thay cho waterfall nếu câu hỏi là “span nào đã chờ lâu nhất?”.

## 2. Trace và span: dữ liệu nào đang được trực quan hóa?

### 2.1. Trace là một lần thực thi phân tán

Một trace đại diện cho **một hành trình xử lý** được theo dõi qua một hoặc nhiều thành phần. Ví dụ request `POST /api/checkout` có thể đi qua:

1. API Gateway;
2. Checkout service;
3. Inventory service;
4. Payment service;
5. Database hoặc message broker.

Mỗi thành phần có thể tạo một hoặc nhiều **spans**. Trace ID liên kết những spans thuộc cùng một trace; Span ID nhận diện một span; Parent Span ID thể hiện quan hệ cha–con khi có.

### 2.2. Các trường quan trọng của span

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **Trace ID** | Định danh toàn trace | `4a7d...17d0` |
| **Span ID** | Định danh một span | `a81c...20f1` |
| **Parent Span ID** | Span cha trực tiếp | Span checkout gọi payment |
| **Name/operation** | Tên thao tác | `POST /payments` |
| **Start time** | Thời điểm span bắt đầu | `10:12:03.120` |
| **End time/duration** | Thời điểm kết thúc/độ dài | `1.250 ms` |
| **Status** | Trạng thái theo telemetry | Unset, Ok hoặc Error tùy model |
| **Resource attributes** | Thuộc tính của resource tạo spans | `service.name=checkout` |
| **Span attributes** | Thuộc tính riêng thao tác | `http.response.status_code=503` |
| **Events** | Sự kiện bên trong vòng đời span | Exception event |
| **Links** | Liên kết tới span/trace khác | Liên kết giữa workflow bất đồng bộ |

Không phải mọi trace đều có đủ các trường trên. Nếu instrumentation thiếu parent context, trace có thể bị tách; nếu không ghi exception/status, một span có thể nhìn như bình thường dù log liên quan có lỗi.

### 2.3. Resource attribute khác span attribute

**Resource attributes** mô tả thực thể tạo telemetry, ví dụ service, deployment environment, container hoặc cluster. **Span attributes** mô tả thao tác cụ thể, ví dụ HTTP method, route, status code hoặc database operation.

Một query theo `resource.service.name` tìm traces có resource service phù hợp; query theo `span.http.response.status_code` xét thuộc tính của span. Phân biệt hai loại này giúp tránh tìm nhầm field hoặc lọc sai phạm vi.

Tên attribute có thể thay đổi theo OpenTelemetry semantic conventions, phiên bản SDK và hệ thống instrument. Hãy xem **span details** trong trace thật trước khi viết query dựa trên tên đoán.

## 3. Các cách hiển thị trace trong Grafana

| Cách hiển thị | Dữ liệu phù hợp | Câu hỏi trả lời tốt | Giới hạn chính |
|---|---|---|---|
| **Explore – Search** | Tìm traces theo service, operation, tags/attributes, thời gian | “Có trace nào chậm/lỗi trong khoảng này?” | UI và filter fields phụ thuộc data source/version |
| **Explore – TraceQL** | Truy vấn traces/spans bằng TraceQL, thường với Tempo | “Tìm trace có span status 5xx và duration dài” | Cần schema/attributes phù hợp và backend hỗ trợ |
| **Trace view / waterfall** | Một trace cụ thể | “Span nào chạy bao lâu, gọi ai, chờ ở đâu?” | Một trace không đại diện toàn bộ phân phối latency |
| **Trace visualization panel** | Trace data frame từ query được hỗ trợ | “Đưa trace hoặc tập trace đã chọn vào dashboard” | Cần phiên bản Grafana/data source hỗ trợ; không phải mọi query đều trả trace frame |
| **Service Graph** | Metrics/service dependency graph được tạo từ tracing telemetry | “Service nào gọi service nào, tỷ lệ lỗi/latency giữa các cạnh?” | Cần cấu hình service graph/metrics generation và dữ liệu đủ |
| **Node Graph** | Data frame dạng node/edge | “Các thành phần liên hệ ra sao?” | Không tự suy ra cấu trúc trace từ bất kỳ bảng dữ liệu nào |
| **Table/Logs panel** | Span attributes hoặc log entries đã truy vấn | “Các trace/span nào có status, route, tenant cụ thể?” | Không thể hiện đầy đủ quan hệ thời gian parent–child như waterfall |

### 3.1. Explore là nơi bắt đầu điều tra

Explore phù hợp khi người trực cần thử nhiều điều kiện, thay đổi time range, chọn trace ID hoặc mở rộng query. Có thể tìm trace bằng giao diện search nếu datasource hỗ trợ, hoặc dùng TraceQL trong Tempo.

### 3.2. Trace panel là góc nhìn nhúng vào dashboard

Một panel kiểu **Traces/Trace visualization** có thể hiển thị trace data frame trong dashboard ở những phiên bản Grafana và data source hỗ trợ. Nó hữu ích khi một dashboard vận hành có query xác định trace hoặc tập trace cần xem.

Không phải panel Time series/Table nào cũng tự hiểu trace hierarchy. Nếu query trả một bảng phẳng hoặc metric series, việc đổi visualization sang Trace không tự tạo parent–child relationships. Hãy xác nhận **query result format** và panel compatibility trong phiên bản thực tế.

### 3.3. Service Graph không phải Trace waterfall

Service Graph tổng hợp quan hệ giữa các services, thường dựa trên spans và metrics/service graph data được tạo bởi Tempo metrics-generator hoặc thành phần tương thích. Nó có thể thể hiện request rate, error rate và latency giữa các service. Nó **không hiển thị từng span của một request** theo timeline.

Nếu service graph trống dù Trace view có dữ liệu, hãy kiểm tra service graph generation, dimensions, remote write/metrics backend và datasource mapping. Không kết luận rằng trace ingestion bị hỏng chỉ từ một panel graph trống.

## 4. Đọc Trace view: waterfall, thời gian và quan hệ cha–con

### 4.1. Waterfall biểu diễn điều gì?

Trace view thường hiển thị các spans theo dạng **cây phân cấp** và thanh thời gian:

- Span cha ở phía trên, spans con được lồng/indent bên dưới;
- Vị trí ngang thể hiện start time tương đối trong trace;
- Độ dài thanh thể hiện duration;
- Khoảng trống giữa các spans có thể phản ánh chờ đợi hoặc công việc không được instrument;
- Màu sắc/biểu tượng có thể thể hiện service, status hoặc loại span tùy UI.

Sơ đồ minh họa:

```mermaid
flowchart TD
    A[Trace root: HTTP POST checkout, 2400 ms]
    B[Checkout handler, 2330 ms]
    C[Inventory lookup, 180 ms]
    D[Payment authorize, 1450 ms]
    E[Database query, 120 ms]
    A --> B
    B --> C
    B --> D
    B --> E
```

Đây là **cấu trúc giả định để giải thích**, không phải dữ liệu trace được đo. Trong trace thực, spans con có thể chồng lấn vì xử lý song song; không cộng duration của mọi span con để suy ra tổng thời gian request.

### 4.2. Duration của span cha và span con không cộng đơn giản

Ví dụ:

| Span | Start tương đối | Duration |
|---|---:|---:|
| Checkout handler (parent) | 0 ms | 1.850 ms |
| Inventory lookup (child) | 90 ms | 180 ms |
| Payment request (child) | 320 ms | 1.250 ms |
| Database query (child) | 1.650 ms | 120 ms |

Các spans con nằm trong khoảng của parent. Tổng duration con là `1.550 ms` nhưng parent dài `1.850 ms`. Khoảng chênh có thể là logic nội bộ, scheduling, serialization hoặc thời gian không được instrument. Nếu spans chạy song song, tổng duration con thậm chí có thể **lớn hơn duration parent**.

### 4.3. Đọc start time và duration

Một span bắt đầu sau request root 40 ms và kéo dài 1.2 s có thể là một dependency chậm. Nhưng phải kiểm tra:

- Span đó có thực sự là **con trong cùng trace** không?
- Có bị **clock skew** giữa các hosts làm lệch timestamp không?
- Duration có đơn vị ms, µs hay ns ở nguồn/data frame?
- Span có bao gồm queue wait, retry hoặc connection setup không?
- Có spans bị mất do sampling hoặc instrumentation không?

### 4.4. Parent–child khác links

Parent–child mô tả cây thực thi thường thấy trong một trace. **Span links** có thể nối các spans/trace khác mà không tạo quan hệ cha–con trực tiếp, thường hữu ích cho xử lý bất đồng bộ, batch hoặc fan-in. Không nên ép mọi quan hệ thành cây tuyến tính khi dữ liệu gốc dùng links.

## 5. Mở trace trong Grafana Explore

### 5.1. Chọn đúng data source

1. Mở **Explore**.
2. Chọn datasource **Tempo** hoặc tracing datasource tương thích đã cấu hình.
3. Xác nhận đúng Grafana organization/tenant và quyền truy cập.
4. Chọn khoảng thời gian bao phủ event; với incident cũ, dùng absolute From/To theo UTC/timezone đã xác minh.
5. Dùng search UI hoặc TraceQL theo khả năng datasource/version.
6. Chạy truy vấn và xem danh sách kết quả nếu chế độ search trả về nhiều traces.
7. Chọn một trace để mở **Trace view**.
8. Đối chiếu Trace ID, root service/operation, duration, start time và status.

Tên tab, query builder và vị trí nút thay đổi theo Grafana/Tempo version. Hãy dùng chức năng hiện có của instance; không giả định mọi datasource có giao diện search giống nhau.

### 5.2. Mở bằng Trace ID

Khi log hoặc exemplar đã cung cấp Trace ID, có thể dùng chức năng **Trace ID lookup** trong Explore/Tempo datasource nếu được hỗ trợ. Dùng ID đầy đủ theo định dạng nguồn trả về; tránh copy thiếu ký tự hoặc lẫn ID của span.

Trace ID là định danh, không phải search filter thông thường. Một ID hợp lệ vẫn có thể không tìm được vì:

- Trace chưa được ingest hoặc chưa hoàn tất;
- Trace đã hết retention;
- Sampling loại bỏ trace;
- ID được tạo ở một tenant/backend khác;
- Người dùng không có quyền;
- Trace ID propagation bị đứt giữa services.

Không dùng Trace ID làm stream label Loki hoặc label metric Prometheus chỉ để tạo liên kết; cardinality có thể tăng mạnh.

### 5.3. Search theo service, operation và attributes

Nếu search UI hỗ trợ các trường này, bắt đầu bằng phạm vi nhỏ:

- Service/resource service name;
- Operation/span name;
- Span status/error;
- Duration lớn hơn một ngưỡng;
- HTTP status code hoặc route;
- Environment, cluster hoặc tenant nếu đã instrument.

Sau đó mở một trace đại diện, kiểm tra spans và mở rộng điều kiện. Đừng bắt đầu bằng truy vấn toàn bộ traces nhiều ngày nếu chưa xác định retention, giới hạn search và workload.

## 6. TraceQL cơ bản với Tempo

TraceQL là ngôn ngữ truy vấn trace của Tempo. Cú pháp và khả năng cụ thể cần kiểm tra theo phiên bản Tempo/Grafana datasource đang dùng.

### 6.1. Tìm traces theo service

```traceql
{ resource.service.name = "checkout" }
```

Truy vấn tìm traces có resource attribute service name tương ứng. Tên attribute thực tế phải được xác nhận trong spans; một số hệ thống dùng conventions hoặc tên tùy chỉnh khác.

### 6.2. Lọc span có HTTP status lỗi

```traceql
{
  resource.service.name = "checkout"
  && span.http.response.status_code >= 500
}
```

Ví dụ dùng semantic attribute theo convention hiện đại. Nếu instrumentation cũ dùng `http.status_code` hoặc key khác, hãy truy vấn theo attribute có thật trong span details.

### 6.3. Tìm spans duration dài

```traceql
{ resource.service.name = "checkout" } | duration > 1s
```

Điều kiện duration áp dụng theo cú pháp TraceQL của Tempo. Đây là bộ lọc theo duration của span phù hợp truy vấn, không tự khẳng định toàn bộ request root mất hơn 1 giây. Nếu mục tiêu là request tổng thể, cần chọn/diễn giải root span đúng.

### 6.4. Kết hợp điều kiện

```traceql
{
  resource.service.name = "checkout"
  && span.http.response.status_code >= 500
} | duration > 1s
```

Ví dụ kết hợp service, status và duration. Hãy kiểm tra query editor/Explore có hỗ trợ đầy đủ cú pháp này trong version đang triển khai; xem kết quả spans/traces thay vì suy ra chỉ từ việc query chạy thành công.

### 6.5. Status và attributes

Trace/span status có thể là Unset, Ok hoặc Error theo model OpenTelemetry. Một span không có status Error **không nhất thiết** chứng minh request thành công về mặt nghiệp vụ: ứng dụng có thể không set status, instrumentation có thể thiếu hoặc lỗi chỉ được ghi trong event/log. Kết hợp status với HTTP response code, exception events và logs khi cần.

### 6.6. Resource và span attributes

| Loại | Ví dụ attribute | Câu hỏi |
|---|---|---|
| Resource | `resource.service.name` | Service nào phát sinh span? |
| Resource | `resource.deployment.environment.name` (nếu instrument) | Môi trường nào? |
| Span | `span.http.request.method` | HTTP method nào? |
| Span | `span.http.response.status_code` | HTTP status nào? |
| Span | `span.db.system` | Hệ database nào? |
| Span | `span.db.operation.name` hoặc attribute tương ứng | Operation database nào? |
| Span | `span.server.address` | Dependency host nào? |

Các attribute này là ví dụ theo semantic conventions; tên có thể khác theo phiên bản, instrumentation và exporter. **Không tạo query chỉ dựa trên tên ví dụ** trước khi kiểm tra span details.

## 7. Hiển thị trace trong panel

### 7.1. Khi nào nên nhúng trace vào dashboard?

Trace panel hữu ích khi người trực thường xuyên cần mở trace trong cùng dashboard với:

- Error rate và throughput;
- p95/p99 latency;
- Deployment/incident annotations;
- Service/route filters;
- Logs liên quan;
- Link runbook.

Ví dụ một dashboard service có thể có:

| Khu vực | Panel | Mục đích |
|---|---|---|
| Overview | HTTP 5xx ratio | Xác định triệu chứng |
| Overview | p95 latency | Đo mức chậm |
| Logs | Loki logs | Đọc message/exception |
| Tracing | Trace visualization | Xem waterfall của trace đã chọn hoặc tập kết quả |
| Dependencies | Service Graph/Node Graph | Xem quan hệ giữa các service |

### 7.2. Xác nhận Trace visualization được hỗ trợ

Trong Panel editor:

1. Kiểm tra visualization list có **Traces/Trace** hoặc tên tương đương không.
2. Chọn tracing datasource tương thích, ví dụ Tempo.
3. Tạo query trả về **trace data/frame format** mà panel yêu cầu.
4. Kiểm tra preview; xác nhận panel hiển thị spans, parent–child và timing thay vì một bảng phẳng.
5. Thử mở chi tiết span/trace, chuyển time range và kiểm tra links.
6. Lưu dashboard rồi mở bằng viewer có quyền phù hợp.

Nếu panel type không tồn tại hoặc query không trả trace frame, dùng Explore để mở trace; không ép Table/Time series thành trace visualization bằng cách chỉ đổi tên panel. Tính năng, query mode và data frame contract thay đổi theo phiên bản.

### 7.3. Một trace ID cố định có thể hữu ích nhưng không phải dashboard tổng quan

Panel truy vấn một trace ID cố định phù hợp cho **runbook, postmortem hoặc debug một request đã biết**. Dashboard vận hành tổng quan thường cần query/search động hoặc link từ logs/exemplars để đưa trace ID thật vào. Không nên hard-code ID của một request cũ rồi gọi đó là panel theo dõi traces mới.

### 7.4. Query variables và context

Dashboard variables có thể giới hạn service/environment/cluster nếu datasource và TraceQL interpolation hỗ trợ. Khi thiết kế query:

- Xác nhận variable value khớp resource/span attribute;
- Kiểm tra escaping và Multi-value/All;
- Kiểm tra query thực sau interpolation;
- Không để biến tự do nối thành một đoạn TraceQL không kiểm soát.

## 8. Đọc span details để tìm nguyên nhân gần nhất

Khi chọn một span trong Trace view, kiểm tra:

1. **Name:** operation cụ thể là gì?
2. **Service/resource:** span được tạo bởi service nào?
3. **Start/duration:** span bắt đầu lúc nào và kéo dài bao lâu?
4. **Status:** có Error hay không, status được instrument ra sao?
5. **Attributes:** HTTP status, route, peer, database system, messaging destination?
6. **Events:** exception hoặc event quan trọng trong span?
7. **Parent/child:** span được gọi bởi ai, nó gọi những gì?
8. **Links:** có liên kết tới trace/span khác không?
9. **Logs/exemplars:** có bằng chứng liên quan qua trace ID không?

### 8.1. Một ví dụ checkout chậm

| Span | Service | Duration | Quan sát giả định |
|---|---|---:|---|
| HTTP POST /checkout (root) | gateway | 2.400 ms | Tổng request |
| checkout handler | checkout | 2.330 ms | Phần lớn thời gian ở service |
| inventory lookup | inventory | 180 ms | Không phải span dài nhất |
| payment authorize | payment | 1.450 ms | Chậm, có thể là dependency chính |
| SQL SELECT order | checkout-db | 90 ms | Bình thường trong ví dụ |

Điều tra tiếp:

- Mở span payment, xem peer/endpoint, status và events;
- Tìm logs payment cùng trace ID và time range;
- So metrics latency/error của payment service trong cùng cửa sổ;
- Kiểm tra liệu các traces khác cũng chậm ở payment hay chỉ request này;
- Xem retries hoặc spans song song có ảnh hưởng tổng duration không.

Một trace đơn lẻ chỉ mô tả **một request**. Muốn khẳng định p95 toàn dịch vụ, cần metrics/histogram hoặc tập trace đại diện và lưu ý sampling.

### 8.2. Span Error không nhất thiết là root cause

Span con payment có status Error có thể là điểm quan sát lỗi, nhưng root cause có thể ở upstream network, dependency database hoặc config. Span parent có thể chỉ đánh dấu error do lỗi con. Cần tìm **span đầu tiên có lỗi có ý nghĩa**, xem exception/message và đối chiếu các request khác.

### 8.3. Retry và spans chồng lấn

Một client có thể retry payment hai lần. Trace view có thể cho thấy hai spans cùng tên hoặc spans chồng thời gian. Đừng chỉ lấy span dài nhất mà bỏ qua:

- Số lần retry;
- Thời gian backoff;
- Lần đầu lỗi, lần sau thành công;
- Tổng thời gian parent chờ;
- Có duplicate side effects hay không.

## 9. Service Graph và Node Graph: nhìn hệ thống ở mức service

### 9.1. Service Graph trả lời câu hỏi khác trace view

Service Graph mô tả **cạnh giao tiếp giữa các service**, ví dụ:

```mermaid
flowchart LR
    G[API Gateway]
    C[Checkout]
    I[Inventory]
    P[Payment]
    D[Database]
    G --> C
    C --> I
    C --> P
    C --> D
```

Một graph có thể hiển thị request rate, error rate hoặc latency trên các edges khi metrics được tạo và datasource hỗ trợ. Nó giúp xác định **dependency nào đang bất thường** trước khi mở một trace cụ thể.

### 9.2. Điều kiện để Service Graph có dữ liệu

Không phải chỉ có Tempo traces là Grafana tự có Service Graph. Thường cần:

- Spans có resource/service attributes đủ để xác định client/server;
- Trace context được propagate giữa các service;
- Tempo metrics-generator hoặc service graph processor/connector tương thích được cấu hình;
- Metrics/service graph được xuất tới Prometheus-compatible backend;
- Grafana datasource/panel được cấu hình đúng để đọc graph;
- Quyền và time range phù hợp.

Tên cấu hình, metrics và cách bật service graph phụ thuộc Tempo version/deployment. Kiểm tra tài liệu và cấu hình thực tế trước khi provision.

### 9.3. Node Graph panel không tự tạo dependency graph

Node Graph là visualization cho **data frame có nodes và edges**. Cần datasource/query trả cấu trúc đúng (node IDs, source/target, labels, metrics) hoặc dùng nguồn service graph tương thích. Nếu query chỉ trả danh sách spans phẳng, panel Node Graph không tự suy ra quan hệ dependency đáng tin cậy.

### 9.4. Khi nào dùng loại nào?

| Câu hỏi | Cách nhìn phù hợp |
|---|---|
| Service nào gọi payment nhiều nhất? | Service Graph |
| Request này mất 2,4 giây ở đâu? | Trace view/waterfall |
| Có bao nhiêu trace lỗi theo route? | Trace search/TraceQL, metrics hoặc bảng tổng hợp phù hợp |
| Span nào có HTTP 503? | TraceQL/Trace view |
| Một trace có bao nhiêu retry? | Waterfall và span details |
| Service dependency nào có error rate cao? | Service Graph với metrics đầy đủ |

## 10. Liên kết trace với logs, metrics và exemplars

### 10.1. Trace-to-logs

Nếu log line chứa `trace_id` và Loki đã ingest field đó, có thể cấu hình **derived fields/data links** từ log sang Tempo. Một quy trình:

1. Xác nhận field trace ID thực tế và format (hex/length/case) trong log;
2. Cấu hình derived field hoặc link trong Loki datasource theo khả năng phiên bản;
3. Chọn đúng Tempo datasource và URL/query format;
4. Kiểm tra link từ một log entry thật;
5. Đảm bảo người dùng có quyền xem cả Loki và Tempo.

Không đưa trace ID thành stream label chỉ để link; dùng JSON field hoặc structured metadata theo schema hỗ trợ.

### 10.2. Trace-to-metrics

Metrics thường tổng hợp theo service/route/region và cửa sổ thời gian, trong khi trace ID định danh một request. Một link từ trace sang metrics nên giữ **service/environment/route và time range** nếu có thể; nó không thể biến một trace ID thành metric label nếu metric chưa được instrument theo cách đó.

### 10.3. Exemplars

Exemplar là mẫu quan sát được gắn thêm trace context/trace ID vào một metric sample trong hệ thống hỗ trợ. Từ một điểm trên latency histogram/time series, người trực có thể mở trace đại diện khi:

- Instrumentation/exporter tạo exemplars;
- Prometheus-compatible backend lưu chúng;
- Grafana datasource và trace datasource được cấu hình liên kết;
- Trace ID vẫn tồn tại trong Tempo và người xem có quyền.

Không phải mọi metric sample đều có exemplar. Không thấy link exemplar **không có nghĩa** không có trace; có thể do sampling, instrumentation, backend hoặc retention.

### 10.4. Context phải đồng nhất

Khi đi từ metrics → logs → trace, giữ:

- Service và environment/tenant;
- Absolute time range phù hợp;
- Trace ID đầy đủ nếu link trực tiếp;
- Route/operation nếu có;
- Datasource đúng organization.

Một link mở đúng trace ID nhưng user không có quyền, hoặc trace đã hết retention, vẫn không thể hoàn thành điều tra.

## 11. Sampling, retention và trace completeness

### 11.1. Không phải request nào cũng có trace

Sampling có thể giữ lại một phần traces để kiểm soát chi phí. Một request không xuất hiện trong Tempo có thể vì:

- Head sampling quyết định không ghi;
- Tail sampling loại bỏ trace sau khi xét thuộc tính;
- Collector/exporter mất dữ liệu hoặc queue bị đầy;
- Trace chưa được flush/ingest;
- Backend retention đã hết;
- Trace context propagation không đúng.

Không kết luận “request chưa xảy ra” chỉ vì không tìm được trace ID.

### 11.2. Một trace thiếu spans

Trace có thể hiển thị root span nhưng thiếu payment child span nếu:

- Service payment không instrument;
- Context propagation mất ở HTTP/message boundary;
- Exporter/collector drop span;
- Sampling/retention không nhất quán giữa nguồn;
- Span đến muộn hoặc trace được xem trước khi hoàn tất.

Đối chiếu logs/metrics và collector health. Một trace không đầy đủ có thể vẫn hữu ích nhưng phải ghi rõ giới hạn.

### 11.3. Retention ảnh hưởng liên kết

Log ở Loki có thể còn 30 ngày, metrics ở Prometheus 15 ngày, traces ở Tempo 7 ngày (chỉ là ví dụ). Khi click trace ID từ một log cũ, trace có thể đã hết retention. Thiết kế postmortem cần lưu trace evidence/metadata theo chính sách tổ chức, không giả định link tồn tại vĩnh viễn.

## 12. Timestamp, timezone và clock skew

### 12.1. Trace timing cần đồng hồ nhất quán

Trace view sắp xếp spans theo start time. Nếu host A lệch đồng hồ +300 ms so với host B, một span con có thể nhìn như bắt đầu **trước** parent hoặc thời gian giữa spans âm/không hợp lý. Đây có thể là clock skew, không phải lỗi logic chắc chắn.

Kiểm tra:

- Đồng bộ NTP/chrony trên hosts và containers;
- Timestamp ở collector/exporter;
- Span start/end và duration do SDK tạo;
- Tracing pipeline có chỉnh timestamp hay không;
- Mốc logs/metrics có cùng timezone và độ trễ ingestion không.

### 12.2. Time range của Explore và panel

Search traces theo dashboard range nhưng mở trace details cần phân biệt:

- **Trace start time:** mốc root/trace được ghi nhận;
- **Span start time:** mốc riêng của span;
- **Duration:** độ dài span/trace;
- **Ingestion time:** khi backend nhận dữ liệu.

Một trace có thể bắt đầu ngay trước From nhưng kết thúc trong time range; hành vi search phụ thuộc cách backend lọc. Nếu trace không xuất hiện, mở rộng time range vừa đủ và thử lookup bằng Trace ID trước khi kết luận mất dữ liệu.

### 12.3. Đơn vị duration

Grafana Trace view có thể format duration theo ms/µs/s. Hãy đọc raw attribute và tooltip, tránh tự đổi đơn vị hai lần. Nếu duration là 1.25 s thì tương đương 1.250 ms; không hiểu raw 1.25 thành 1.25 ms chỉ vì đổi nhãn.

## 13. Variables và filters cho TraceQL/panel

### 13.1. Variable theo service

Dashboard có variable `service` với value `checkout`, `payment`. Khi datasource hỗ trợ variable interpolation, query có thể được cấu hình để lọc resource service name theo value đang chọn. Luôn kiểm tra **query thực sau interpolation**.

### 13.2. Variable environment

Chỉ dùng `environment` nếu resource/span attributes thật sự có field tương ứng, ví dụ `resource.deployment.environment.name`. Không giả định mọi SDK tự xuất field này. Nếu không có, hãy lọc theo datasource/tenant hoặc bổ sung instrumentation theo thiết kế.

### 13.3. Include All và query rộng

Variable All có thể tạo query rất rộng. Với traces, search toàn bộ services trong nhiều ngày có thể nặng, trả nhiều kết quả hoặc bị giới hạn. Cần:

- Có mặc định service/namespace hữu ích;
- Giới hạn time range;
- Hạn chế số kết quả/search page;
- Dùng thuộc tính chọn lọc và được instrument;
- Kiểm tra query sau interpolation;
- Không để biến tự do tạo TraceQL tùy ý.

### 13.4. Không nhầm variable với quyền

Ẩn service khỏi dropdown không ngăn người dùng sửa URL hoặc query. Tenant isolation và datasource permissions phải kiểm soát backend. Dashboard variables chỉ giúp lọc và điều hướng.

## 14. Transformations và dữ liệu trace

### 14.1. Giữ nguyên cấu trúc trace khi dùng Trace panel

Trace visualization cần data frame/structure nhận diện trace, spans, IDs và quan hệ parent. Nếu dùng transformation:

- Không loại bỏ Trace ID/Span ID/Parent Span ID;
- Không rename field bắt buộc mà visualization cần;
- Không reduce toàn bộ spans thành một số rồi kỳ vọng Trace panel dựng waterfall;
- Không join những traces khác nhau chỉ theo service name nếu mất định danh;
- Kiểm tra query result sau mỗi transformation.

### 14.2. Khi nào Table phù hợp hơn?

Table hữu ích để liệt kê span attributes, status, service, operation và duration cho nhiều kết quả search. Nhưng Table không thay waterfall khi cần xem timing/parent-child. Có thể cung cấp **cả hai panel**: Table để lọc/tìm bản ghi và Trace view để drilldown trace cụ thể.

### 14.3. Reduce/Group không giữ nguyên một trace

Reduce/Group by có thể tổng hợp nhiều spans thành một hàng theo service/status, phù hợp tạo bảng thống kê hoặc metrics-like summary. Sau khi aggregate, quan hệ từng span có thể mất. Nếu mục tiêu là trace view, giữ query output ở dạng trace data.

## 15. Traces trong dashboard: bố cục phục vụ điều tra

Một dashboard service có thể bố trí theo thứ tự:

1. **Service health:** request rate, error ratio, p95/p99 latency;
2. **Change context:** deploy/config annotations;
3. **Logs:** các lỗi/timeout theo service và time range;
4. **Trace search/result:** traces có status error hoặc duration dài;
5. **Trace detail:** trace visualization hoặc link mở Explore;
6. **Dependencies:** Service Graph/Node Graph nếu đã cấu hình;
7. **Runbook:** hướng dẫn điều tra.

### 15.1. Một bố cục minh họa

```mermaid
flowchart TB
    A[Dashboard: Checkout]
    B[Stat: 5xx ratio]
    C[Time series: throughput + p95]
    D[Annotations: deploy / incident]
    E[Logs panel: Loki errors]
    F[Trace search or Trace panel]
    G[Service Graph: dependencies]
    H[Runbook / incident record]
    A --> B
    A --> C
    A --> D
    A --> E
    A --> F
    A --> G
    A --> H
```

Đây là bố cục logic. Không cần đưa mọi trace detail vào một dashboard mặc định; có thể link sang Explore để người trực chọn một trace và xem đầy đủ.

### 15.2. Một panel không nên chứa quá nhiều traces

Nếu truy vấn trả hàng nghìn traces, visualization khó sử dụng và query có thể nặng. Hãy giới hạn theo:

- Service/environment;
- Status/error;
- Duration threshold;
- Time range;
- Route/operation;
- Search limit/page size.

Trace view chi tiết thường hiệu quả hơn khi mở **một trace cụ thể** sau khi đã lọc danh sách.

## 16. Từ Trace view sang điều tra nguyên nhân

Một quy trình thực tế:

1. **Xác nhận triệu chứng** từ Prometheus: error ratio, throughput và latency;
2. **Tìm trace đại diện** trong Tempo theo service/time/status/duration;
3. Mở waterfall, xác định span chậm/lỗi;
4. Mở span details để xem attributes, events, exception và parent;
5. Tìm log cùng trace ID trong Loki;
6. So metrics của dependency trong cùng khoảng thời gian;
7. Kiểm tra deployment/config annotation;
8. So sánh với nhiều traces khác để tránh kết luận từ một request;
9. Ghi rõ dữ kiện, giả thuyết, giới hạn sampling/retention và kết luận đã xác minh.

### 16.1. Ví dụ: payment span chậm

Giả sử p95 checkout tăng từ 250 ms lên 1,8 s. Một trace dài 2,4 s cho thấy payment child span kéo dài 1,45 s.

**Bằng chứng cần kiểm tra:**

- Nhiều traces có payment span chậm hay chỉ một trace?
- Payment service có error/latency metrics cùng thời điểm?
- Loki có timeout/retry logs với trace ID tương ứng?
- Có deployment/config change ngay trước thời điểm?
- Có database/queue spans khác chậm đồng thời?
- Trace được sampling theo tail policy có thiên lệch giữ lại lỗi/chậm không?

Một trace chậm chỉ gợi ý **điểm cần điều tra**. Để kết luận dependency payment là nguyên nhân của p95 checkout, cần metrics/trace population và bằng chứng bổ sung.

### 16.2. Trace root không phải luôn là HTTP request

Root span có thể là consumer xử lý message, scheduled job, batch operation hoặc workflow. Không tự giả định root span là HTTP server span. Đọc span kind, name, attributes và resource trước khi diễn giải.

## 17. Troubleshooting: Trace view hoặc panel không hiển thị như mong đợi

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Trace ID lookup không có kết quả | ID sai, trace chưa ingest, sampling, retention, tenant/quyền | Copy full ID từ nguồn, kiểm tra time/tenant và datasource |
| Explore search trống | Sai time range/service attribute/TraceQL | Thử service đã biết, mở rộng time range vừa phải, inspect attributes |
| Trace panel không có option | Grafana version/plugin không hỗ trợ | Dùng Explore hoặc nâng cấp theo compatibility plan |
| Trace panel trống dù Explore có trace | Query frame không đúng format/panel compatibility | Kiểm tra query result và data frame contract |
| Waterfall thiếu child span | Context propagation/instrumentation/export/sampling | Kiểm tra parent IDs, collector và service instrumentation |
| Span con xuất hiện trước parent | Clock skew hoặc timestamp sai | Kiểm tra NTP và span timestamps |
| Duration hiển thị lệch 1.000 lần | Nhầm seconds/ms/µs | Xác minh raw unit và formatter |
| Không thấy status error | Status chưa được set hoặc attribute khác convention | Xem span attributes, events và logs |
| TraceQL filter không khớp | Attribute name/type không đúng | Inspect span details, sửa theo schema thật |
| Service Graph trống | Chưa cấu hình metrics-generator/graph processor hoặc backend | Kiểm tra trace pipeline, service graph metrics và datasource |
| Node Graph chỉ hiện bảng trống | Query không trả node/edge frame | Kiểm tra schema node IDs/source/target |
| Link Loki → Tempo hỏng | Derived field/trace ID format/datasource mapping sai | Kiểm tra ID và URL/link config |
| Không mở được trace từ log | Quyền hoặc tenant khác nhau | Kiểm tra RBAC và datasource access |
| Trace cũ không còn | Retention đã hết | Kiểm tra policy và lưu bằng chứng theo quy trình |
| Search rất chậm | Time range rộng, query quá rộng, nhiều spans | Thu hẹp service, time range và attributes |
| Dashboard filter không áp dụng | Variable interpolation/field không tồn tại | Inspect query sau interpolation |
| Transformations làm mất waterfall | ID/parent fields bị xóa hoặc frame bị đổi | Gỡ transformations từng bước và kiểm tra trace frame |

### 17.1. Quy trình debug khi trace không xuất hiện

```mermaid
flowchart TD
    A[Không thấy trace]
    B{Trace ID đầy đủ<br/>và đúng datasource/tenant?}
    C[Kiểm tra ID, datasource,<br/>org/tenant và quyền]
    D{Time range và search<br/>attribute có đúng?}
    E[Kiểm tra UTC/time range,<br/>resource/span attributes]
    F{Trace có được ingest<br/>và còn retention?}
    G[Kiểm tra sampling, collector,<br/>exporter và retention]
    H{Query trả trace frame<br/>đúng panel format?}
    I[Kiểm tra Explore trước,<br/>rồi query frame/transformations]
    J[Đối chiếu logs/metrics<br/>và ghi giới hạn dữ liệu]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Không rõ| G
    F -->|Có| H
    H -->|Không| I
    H -->|Có| J
    G --> J
```

## 18. Bảo mật và quyền khi hiển thị trace

Trace attributes có thể chứa dữ liệu nhạy cảm: URL query, email, user ID, order ID, database statement, payload hoặc exception text. Khi hiển thị trong Explore/Trace panel:

- Không instrument secrets, access tokens, cookies hoặc payload nhạy cảm;
- Áp dụng masking/redaction ở instrumentation/collector trước khi lưu;
- Kiểm soát Tempo tenant và datasource permissions;
- Không đưa trace ID, user ID hoặc raw attributes nhạy cảm vào dashboard URL;
- Giới hạn quyền truy cập log/trace theo tổ chức và môi trường;
- Không coi việc ẩn cột/field trong Grafana là biện pháp bảo mật backend;
- Kiểm tra Data links và derived fields để không mở URL từ dữ liệu không đáng tin cậy.

Trace ID thường không phải bí mật xác thực, nhưng vẫn có thể là định danh liên kết đến hoạt động người dùng; xử lý theo chính sách dữ liệu của tổ chức.

## 19. Provisioning và tương thích phiên bản

Dashboard-as-code cần quản lý cả query và visualization:

1. **Grafana version:** có Trace visualization/Trace panel không?
2. **Datasource plugin:** Tempo query mode, TraceQL và trace frame tương thích không?
3. **Dashboard UID/panel ID:** links và drilldowns có giữ đúng khi clone/import không?
4. **Variables:** service/environment/tenant values có hợp với resource attributes?
5. **Transformations:** có làm mất Trace ID/Span ID/Parent Span ID hoặc đổi data frame không?
6. **Datasource links:** Loki ↔ Tempo ↔ Prometheus mapping có đúng ở từng môi trường?
7. **Service Graph:** metrics-generator/processor và Prometheus datasource đã được cấu hình chưa?
8. **Permissions:** viewer có quyền query traces/logs/metrics cần thiết không?
9. **Retention:** các link trace từ log/incident cũ còn hiệu lực bao lâu?

Không tự thêm field JSON giả định để bật Trace panel hoặc Service Graph. Hãy cấu hình trong instance test, export dashboard từ đúng phiên bản và kiểm tra lại sau provisioning.

## 20. Bài thực hành: tìm span làm checkout chậm

**Bối cảnh giả định:** checkout production có traces được gửi tới Tempo; logs ở Loki; metrics ở Prometheus. Một alert báo p95 latency tăng. Mục tiêu là tìm trace, đọc waterfall và liên kết bằng chứng.

### Phần A — Khám phá trace data

1. Mở Grafana Explore, chọn Tempo datasource.
2. Tìm traces của `resource.service.name="checkout"` theo TraceQL hoặc search UI có sẵn.
3. Chọn một trace, ghi Trace ID, root span, service, operation, start time và duration.
4. Mở waterfall, xác định ít nhất ba spans con và parent IDs.
5. Mở span details, ghi status, HTTP attributes, events và exception nếu có.
6. Kiểm tra span attributes thực tế; không giả định field names theo ví dụ trong bài.

### Phần B — Tìm trace lỗi/chậm

7. Chạy TraceQL lọc checkout và HTTP response status >=500 nếu attribute tồn tại.
8. Chạy truy vấn duration >1s; xác định filter áp dụng lên span phù hợp hay root span theo query semantics.
9. So sánh một trace chậm với một trace bình thường cùng service/route.
10. Đếm retries hoặc spans lặp, xem các khoảng chồng lấn.

### Phần C — Hiển thị trong panel

11. Kiểm tra Panel editor có Traces/Trace visualization trong phiên bản hiện tại không.
12. Nếu có, tạo panel query trả trace frame tương thích; nếu không, thêm link mở Explore.
13. Thử dashboard variable service/environment và Multi-value; kiểm tra query sau interpolation.
14. Tạo Table nhỏ để hiển thị service, operation, duration, status và trace ID; giữ waterfall cho trace detail.
15. Thử transformation và xác minh không làm mất ID/parent relationship.

### Phần D — Service Graph và liên kết tín hiệu

16. Mở Service Graph nếu môi trường đã cấu hình service graph metrics.
17. Nếu graph trống, kiểm tra metrics-generator/processor và backend thay vì giả định trace không có.
18. Từ một log có trace ID trong Loki, mở Tempo qua derived field/link nếu đã cấu hình.
19. Từ một exemplar trên metric panel nếu có, mở trace tương ứng.
20. Đối chiếu latency/error metrics của payment với span payment trong cùng time range.

### Phần E — Viết kết luận có bằng chứng

21. Ghi lại span có duration lớn nhất và quan hệ parent/child.
22. Ghi rõ một trace chỉ đại diện một request; dùng nhiều traces/metrics để đánh giá xu hướng.
23. Kiểm tra sampling, retention, clock skew và quyền.
24. Viết kết luận gồm fact, giả thuyết, bằng chứng logs/metrics/traces và phần chưa xác định.

### Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| Data model | Phân biệt Trace ID, Span ID, Parent, resource và span attributes |
| Explore | Chọn đúng datasource, time range, mở trace ID |
| TraceQL | Query service, status và duration theo attributes thật |
| Waterfall | Đọc parent/child, start, duration và spans chồng lấn |
| Panel | Xác nhận trace data frame và compatibility |
| Service Graph | Nêu điều kiện metrics generation/processor |
| Multi-signal | Trace ↔ Loki logs ↔ Prometheus metrics/exemplars |
| Data quality | Nhận biết sampling, retention, missing spans, clock skew |
| Security | Không lộ secrets/PII, đúng tenant/RBAC |
| Analysis | Không suy luận p95/root cause từ một trace |

## 21. Câu hỏi tự kiểm tra

1. Trace ID và Span ID khác nhau ở phạm vi nào?
2. Vì sao Trace view hiển thị nhiều spans nhưng một trace vẫn chỉ đại diện một request/workflow?
3. Waterfall biểu diễn duration và quan hệ parent–child như thế nào?
4. Vì sao không cộng duration của mọi span con để tính duration root?
5. Span links khác parent–child ở điểm nào?
6. Khi nào dùng Explore Trace view thay Trace panel?
7. Vì sao Trace panel có thể trống dù Explore mở được trace?
8. Service Graph cần thêm dữ liệu/cấu hình gì ngoài việc ingest traces?
9. Node Graph có tự suy ra edges từ một bảng spans bất kỳ không?
10. Query `{ resource.service.name = "checkout" }` lọc theo resource hay span attribute?
11. Nếu HTTP status attribute có tên khác, cần làm gì trước khi sửa TraceQL?
12. Điều kiện `duration > 1s` có nhất thiết lọc root span không?
13. Vì sao status Unset không chứng minh request thành công?
14. Trace không tìm thấy có đồng nghĩa request không tồn tại không?
15. Sampling và retention ảnh hưởng việc mở trace ID thế nào?
16. Clock skew có thể khiến waterfall trông bất hợp lý ra sao?
17. Vì sao trace_id không nên thành stream label Loki?
18. Exemplar khác trace ID trong metric label như thế nào?
19. Vì sao một span payment 1,45s không tự chứng minh p95 payment là 1,45s?
20. Transformations nào có thể phá cấu trúc Trace panel?

**Gợi ý:** (1) toàn trace vs một span; (2) sampling/population và một lần thực thi; (3) thanh thời gian và cây spans; (4) spans có thể chồng lấn; (5) link không tạo parent trực tiếp; (6) tìm/đọc một trace cụ thể; (7) query frame/panel compatibility; (8) service graph processor/metrics-generator và backend; (9) không; (10) resource; (11) inspect span attributes/schema; (12) không; (13) instrumentation có thể không set status; (14) không; (15) trace có thể bị loại hoặc hết hạn; (16) span con nhìn bắt đầu trước parent; (17) cardinality cao; (18) exemplar gắn trace context vào sample; (19) một span/request không đại diện phân phối; (20) xóa IDs/parent fields, reduce hoặc flatten data frame.

## 22. Ghi nhớ

**Chọn cách hiển thị trace trong Explore hoặc panel hỗ trợ** bắt đầu bằng việc hiểu trace data và câu hỏi cần trả lời. **Explore/Trace view** phù hợp tìm và đọc một request với Trace ID, spans và waterfall; **Trace visualization panel** chỉ dùng khi Grafana version, datasource và query frame hỗ trợ; **Service Graph/Node Graph** giúp hiểu quan hệ service nhưng cần graph data/metrics được tạo và không thay thế span timeline. Khi điều tra, đọc đúng **resource/span attributes, parent–child, start time, duration, status, events và links**; dùng TraceQL theo schema thật. Kết nối Loki logs, Prometheus metrics và exemplars bằng trace ID/context hợp lệ; giữ time range, tenant và quyền truy cập. Luôn xét sampling, retention, missing spans và clock skew. Một trace chậm giúp tìm điểm cần kiểm tra, nhưng không tự đại diện p95 hay chứng minh root cause. Trace visualization có giá trị khi **cấu trúc được giữ nguyên, ngữ cảnh đúng và bằng chứng có thể đối chiếu**.
