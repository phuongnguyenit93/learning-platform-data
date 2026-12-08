# Dùng Node graph cho tập nút và quan hệ có hướng

Trong một hệ thống microservices, biết `checkout` có tỷ lệ HTTP 5xx tăng là chưa đủ để xác định bước nào cần điều tra tiếp. Người trực còn muốn biết **checkout đang gọi dịch vụ nào**, lưu lượng truyền theo từng quan hệ ra sao, và cạnh nào xuất hiện lỗi hoặc độ trễ bất thường. Một **Node graph** trong Grafana có thể thể hiện các thực thể dưới dạng **nút** và các quan hệ giữa chúng dưới dạng **cạnh có hướng**, giúp khám phá cấu trúc phụ thuộc trước khi đi sâu vào Time series, logs hoặc traces.

Bài học thuộc chương **Trực quan chuyên biệt** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong module này, Grafana được dùng để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Nội dung dưới đây tập trung vào cách **mô hình hóa, cung cấp dữ liệu, cấu hình và đọc Node graph** khi các nút có quan hệ *có hướng*, nhất là bản đồ lời gọi giữa các dịch vụ.

Sau bài học, bạn có thể:

- Phân biệt **node**, **edge**, định danh, chiều quan hệ và các thuộc tính ở cấp nút/cấp cạnh.
- Xác định khi nào Node graph phù hợp hơn Time series, Table, State timeline hoặc Trace waterfall.
- Chuẩn bị hai tập dữ liệu **nodes** và **edges** có khóa nhất quán cho panel Node graph.
- Ánh xạ quan hệ `client → server` từ telemetry, kiểm tra nguồn dữ liệu và ý nghĩa các chỉ số RPS, error rate, latency.
- Thiết lập cách tô màu, kích thước, thống kê và liên kết drilldown mà không làm người xem hiểu sai.
- Nhận diện cạnh/nút mất dữ liệu, hướng quan hệ sai, thay đổi topology, graph quá dày và giới hạn của traces có sampling.
- Thực hiện một bài lab có tiêu chí kiểm chứng rõ ràng.

## 1. Node graph biểu diễn điều gì?

Một **đồ thị có hướng** (directed graph) gồm:

- **Nút (node, vertex):** thực thể mà ta đang mô hình hóa, chẳng hạn dịch vụ, hệ thống, queue, database hoặc công việc trong pipeline.
- **Cạnh (edge, directed relation):** liên kết từ một nút **nguồn** (source) tới một nút **đích** (target), ví dụ dịch vụ A gọi dịch vụ B.
- **Thuộc tính:** tên hiển thị, trạng thái, lưu lượng, tỷ lệ lỗi, latency, chủ sở hữu hoặc đường dẫn điều tra.
- **Phạm vi đo:** environment, cluster, region, tenant và cửa sổ thời gian mà graph đang đại diện.

Ví dụ quy ước **mũi tên là chiều lời gọi client → server**:

```mermaid
flowchart LR
    G["gateway"] --> C["checkout"]
    C --> I["inventory"]
    C --> P["payment"]
    I --> D["inventory-db"]
    P --> K["payment-gateway"]
```

Từ sơ đồ này, ta có thể đặt câu hỏi: checkout có gọi inventory không; quan hệ checkout → inventory có bao nhiêu request/s; lỗi trả về xuất hiện tập trung trên cạnh nào? Nhưng sơ đồ **không** tự chứng minh lỗi ở inventory là nguyên nhân của lỗi checkout. Để kết luận, cần kiểm tra thời gian, lỗi, traces và dữ liệu nghiệp vụ.

### Graph có hướng không nhất thiết là cây

Các đồ thị dịch vụ có thể có:

- **Một–nhiều:** checkout gọi cả inventory và payment.
- **Nhiều–một:** checkout, catalog cùng gọi redis.
- **Chu trình:** A gọi B và B gọi A ở các luồng khác nhau; Node graph không mặc định là DAG.
- **Nhiều loại quan hệ:** synchronous HTTP call, asynchronous queue publish/consume, dependency tĩnh hoặc luồng dữ liệu.

Nếu trộn các loại cạnh, người xem cần biết **mũi tên nghĩa là gì**. Một cạnh `producer → queue` không đồng nghĩa một cạnh `caller → callee`. Với hệ thống có nhiều loại tương tác, nên dùng mô hình/nhãn phân biệt, các panels riêng hoặc bộ lọc rõ ràng.

## 2. Khi nào nên dùng Node graph?

Node graph trả lời **“các thành phần liên hệ với nhau thế nào?”**, không phải câu hỏi nào cũng cần một đồ thị.

| Visualization | Câu hỏi phù hợp | Điều không nên kỳ vọng |
| --- | --- | --- |
| **Node graph** | Dịch vụ nào gọi dịch vụ nào, cạnh nào đang có tín hiệu bất thường? | Không tự suy ra topology từ metric đơn lẻ; không chứng minh nhân quả |
| **Time series** | RPS, 5xx, p95 thay đổi lúc nào? | Không thể hiện rõ mạng phụ thuộc nhiều chiều |
| **Table** | So sánh RPS, 5xx và latency trên nhiều cạnh/dịch vụ | Khó hình dung hình dạng mạng gọi giữa các thành phần |
| **Stat/Gauge** | Một KPI nổi bật hiện tại là bao nhiêu? | Không biểu diễn mạng quan hệ |
| **State timeline/Status history** | Trạng thái của từng dịch vụ đổi theo thời gian ra sao? | Không nhất thiết biểu diễn quan hệ giữa các dịch vụ |
| **Trace waterfall** | Một request cụ thể đi qua những spans nào và mất thời gian ở đâu? | Không phải bản đồ tổng hợp của mọi request |
| **Logs trong Explore** | Có lỗi/thông điệp cụ thể nào? | Không tự xây graph và không chứng minh toàn bộ quan hệ |

**Nên chọn Node graph** khi số thực thể và quan hệ ở phạm vi xem vừa đủ để con người theo dõi, và mối quan hệ chính là tín hiệu cần điều tra. Nếu có hàng trăm dịch vụ với hàng nghìn cạnh chằng chịt, hãy chia theo environment, domain, team hoặc nhóm dịch vụ trước. Một graph rất lớn nhưng không thể đọc **không tốt hơn** một Table có bộ lọc và liên kết drilldown.

## 3. Mô hình dữ liệu: hai tập nodes và edges

Để dựng graph, cần chuyển telemetry hoặc dữ liệu phụ thuộc thành **danh sách nút và danh sách cạnh**. Grafana Node graph sử dụng cấu trúc data frames chuyên biệt; một số plugin/query modes hỗ trợ xuất đúng định dạng, trong khi một query metrics thông thường có thể chỉ trả các series số. Tên trường, tùy chọn mở rộng và khả năng của plugin cần kiểm tra theo phiên bản đang sử dụng.

### 3.1. Mỗi nút cần một ID duy nhất

Ví dụ tập nodes cho một environment:

| id | title | subTitle | mainStat | secondaryStat |
| --- | --- | --- | --- | --- |
| `prod/gateway` | gateway | Edge ingress | 1.200 req/s | 0,4% 5xx |
| `prod/checkout` | checkout | Order domain | 320 req/s | 4,8% 5xx |
| `prod/inventory` | inventory | Stock domain | 210 req/s | 2,1% 5xx |
| `prod/payment` | payment | Payment domain | 95 req/s | 0,6% 5xx |

Đây là **dữ liệu minh họa**, không phải kết quả có thật từ Prometheus. Quy tắc quan trọng là:

- `id` định danh **thực thể** được các cạnh tham chiếu, phải ổn định và **không trùng trong tập nodes**.
- `title` là tên người dùng nhìn thấy, có thể ngắn gọn.
- `subTitle` hoặc trường mô tả tương đương (theo schema phiên bản) giúp giải thích vai trò.
- `mainStat` và `secondaryStat` là các thuộc tính hiển thị; phải ghi rõ đơn vị và phép đo, không dùng hai con số không liên quan nhưng thiếu nhãn.

Nếu vừa có `staging/checkout` vừa có `prod/checkout`, **không dùng cùng ID `checkout`** để đại diện hai nút khác nhau. Tên hiển thị có thể giống nhau, nhưng ID phải phản ánh ít nhất phạm vi cần phân biệt (ví dụ environment, service; thêm cluster nếu hai cluster cần hiển thị độc lập).

### 3.2. Mỗi cạnh phải có source và target

Ví dụ tập edges, với quy ước **source là caller, target là callee**:

| id | source | target | mainStat | secondaryStat |
| --- | --- | --- | --- | --- |
| `prod/gateway->checkout` | `prod/gateway` | `prod/checkout` | 300 calls/s | 4,8% lỗi |
| `prod/checkout->inventory` | `prod/checkout` | `prod/inventory` | 180 calls/s | 3,1% lỗi |
| `prod/checkout->payment` | `prod/checkout` | `prod/payment` | 75 calls/s | 0,7% lỗi |

Trong đó:

- `source` và `target` phải **khớp chính xác** với `id` của các nút tương ứng khi cung cấp node frame.
- `id` của cạnh cũng phải **duy nhất** trong tập edges.
- Chỉ số trên cạnh nói về **lời gọi ở quan hệ đó**, không tự bằng chỉ số tổng của nút.
- Khi có nhiều kiểu cạnh giữa cùng cặp nút, dùng ID khác nhau theo kiểu quan hệ nếu muốn hiển thị riêng và plugin hỗ trợ; nếu không, **tổng hợp ở một grain đã thống nhất**.

Ví dụ `gateway → checkout` 300 calls/s và node checkout hiển thị 320 req/s không nhất thiết mâu thuẫn: checkout có thể nhận lưu lượng từ một client khác, retries, định nghĩa metric khác hoặc dữ liệu có độ bao phủ khác. Cần kiểm tra cách đếm trước khi giải thích chênh lệch.

### 3.3. ID và khóa ghép phải nhất quán

Một hàm định danh khái niệm có thể là:

```text
node_id = environment + "/" + service
edge_id = node_id(source) + "->" + node_id(target)
```

Nếu graph có nhiều clusters, có thể định danh thêm `cluster`:

```text
node_id = environment + "/" + cluster + "/" + service
```

Việc lựa chọn khóa là **quyết định mô hình dữ liệu**. Nếu định danh quá rộng, graph gộp nhầm các dịch vụ khác môi trường. Nếu định danh quá chi tiết (mỗi pod là một nút trong graph toàn bộ hệ thống), số lượng nút tăng nhanh và mỗi deploy lại tạo topology khác dù quan hệ nghiệp vụ không đổi.

### 3.4. Cấu trúc data frames mà Node graph cần

Ở các phiên bản Grafana có **Node graph data API** tương ứng, một cách cung cấp dữ liệu phổ biến là hai data frames được nhận diện là **`nodes`** và **`edges`**; phần edges chứa ít nhất các trường `id`, `source`, `target`, và phần nodes (khi có) chứa `id` cùng các trường trình bày tùy chọn. Có phiên bản/đường truy vấn có thể suy ra nút từ edges, nhưng **không nên dựa vào hành vi suy diễn** khi cần tên, chỉ số và thuộc tính riêng cho từng nút.

Ví dụ **mô hình JSON khái niệm**, không phải định dạng export/import hoàn chỉnh của Grafana DataFrame API:

```json
{
  "nodes": [
    {"id":"prod/gateway","title":"gateway","mainStat":"1200 req/s"},
    {"id":"prod/checkout","title":"checkout","mainStat":"320 req/s"},
    {"id":"prod/inventory","title":"inventory","mainStat":"210 req/s"}
  ],
  "edges": [
    {
      "id":"prod/gateway->checkout",
      "source":"prod/gateway",
      "target":"prod/checkout",
      "mainStat":"300 calls/s"
    },
    {
      "id":"prod/checkout->inventory",
      "source":"prod/checkout",
      "target":"prod/inventory",
      "mainStat":"180 calls/s"
    }
  ]
}
```

**Chú ý:** JSON này minh họa **quan hệ và các khóa**, không phải payload có thể dán trực tiếp vào Node graph. Một plugin hoặc data source phải trả kết quả thành các **data frames đúng schema**, tên frame và kiểu field mà panel của phiên bản đó nhận. Không phải mọi nguồn Prometheus/Loki/Tempo đều tự tạo được hai frames này chỉ bằng đổi loại panel.

## 4. Dữ liệu nào đặt ở nút, dữ liệu nào đặt ở cạnh?

Để tránh graph gây hiểu nhầm, phải định nghĩa rõ **grain** và nguồn gốc từng thuộc tính.

| Thuộc tính | Cấp nút | Cấp cạnh | Lý do |
| --- | --- | --- | --- |
| Service name, team, ownership | Phù hợp | Có thể bổ sung | Danh tính và trách nhiệm của dịch vụ |
| Request rate của toàn service | Phù hợp khi đo đúng | Không dùng cho mỗi cạnh | RPS toàn service có thể nhận từ nhiều clients |
| Số calls/s client → server | Không phải số toàn service | Phù hợp | Đo quan hệ cụ thể |
| Error rate của service | Phù hợp khi định nghĩa rõ | Không tự là error rate của mọi cạnh | Dùng đúng numerator/denominator theo nguồn |
| Error rate của lời gọi A → B | Không tự là lỗi toàn B | Phù hợp | Phân biệt lỗi phía client khi gọi dependency |
| p95 latency của một dịch vụ | Phù hợp nếu đo đúng ingress | Có thể có p95 edge riêng | Tránh gán p95 chung vào từng cạnh |
| Thời gian xử lý một request cụ thể | Không phải tổng hợp chung | Có thể là dữ kiện của một trace riêng | Node graph tổng hợp khác Trace waterfall |
| Môi trường, region, cluster | Thuộc khóa/metadata | Thuộc phạm vi lọc | Bảo đảm các đối tượng được so cùng ngữ cảnh |

Ví dụ node `inventory` màu đỏ vì error rate toàn dịch vụ cao, trong khi edge `checkout → inventory` không có nhiều lỗi. Có thể lỗi đến từ client khác; cần điều tra **cấp nút** và **cấp cạnh** riêng. Nếu dùng một chỉ số trên edge để tô màu cả node mà không ghi quy tắc, graph có thể khiến người xem hiểu rằng lỗi thuộc về server.

## 5. Lấy dữ liệu quan hệ từ telemetry: không phải truy vấn nào cũng là topology

Prometheus lưu các series metric, Loki lưu log streams, Tempo lưu traces. **Node graph cần danh sách các mối quan hệ**, không chỉ các giá trị rời rạc. Có nhiều cách cung cấp:

1. **Nguồn topology tĩnh:** catalog dịch vụ, hệ thống quản lý kiến trúc hoặc danh sách phụ thuộc do nhóm vận hành duy trì.
2. **Telemetry lời gọi động:** metrics gắn nhãn nguồn–đích (client/server), tạo từ instrumentation, proxy, service mesh hoặc các công cụ chuyển traces thành metrics.
3. **Traces:** quan hệ parent/child giữa spans hoặc lời gọi client/server có thể được tổng hợp thành service graph qua pipeline phù hợp.
4. **Nguồn dữ liệu chuyên dụng/plugin:** backend hoặc plugin trả trực tiếp các frames tương thích với Node graph.

Các lựa chọn có độ đầy đủ và độ tin cậy khác nhau. **Topology tĩnh** có thể chứa quan hệ được cấu hình nhưng chưa có traffic; **graph từ telemetry** chỉ phản ánh những quan hệ đã được quan sát trong cửa sổ và pipeline tương ứng.

### 5.1. Prometheus: metrics theo cặp client/server

Trong một số hệ thống dùng Tempo **metrics-generator** và chức năng service graphs, các metrics về lời gọi có thể xuất hiện ở Prometheus hoặc backend tương thích, thường với labels như `client`, `server`. Tên metric và khả năng phát metrics thay đổi theo cấu hình và phiên bản, nên phải xác minh bằng Explore.

Ví dụ query thường gặp khi thực sự tồn tại metric `traces_service_graph_request_total`:

```promql
sum by (client, server) (
  rate(
    traces_service_graph_request_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

Kết quả là **series calls/s theo cặp client–server**, không phải tự động là Node graph data frame. Nó có thể có labels/nguồn khác nhau theo instrumentation; nếu không có `environment` thì selector ví dụ sẽ trả rỗng. Hãy kiểm tra label names trong dữ liệu thực.

Để dùng làm edges:

- Chuyển `client` thành `source` và `server` thành `target` theo quy ước chiều gọi.
- Tạo `id` duy nhất cho từng cặp trong environment/cluster.
- Đặt giá trị tốc độ vào trường thống kê của cạnh, với unit **calls/s**.
- Xây danh sách nodes từ tập hợp tất cả client và server; bổ sung title và các thuộc tính khác nếu có.
- Chuyển dữ liệu thành các frames mà Node graph panel đang dùng được.

**PromQL thông thường không tự đổi tên các label thành các trường `source`/`target` với schema Node graph hoàn chỉnh.** Cần một lớp query/transform/plugin hoặc dịch vụ dữ liệu trung gian có khả năng dựng những frames đó. Các transformations đơn giản trong panel có thể giúp định hình bảng, nhưng không có bảo đảm rằng mọi phiên bản Grafana sẽ tự biến hai bảng bất kỳ thành Node graph nếu tên frames và field types không đúng.

### 5.2. Ví dụ edge metrics phải nhất quán

Giả sử một backend phát số đếm lời gọi **tổng** và số đếm lời gọi **lỗi** trên cùng cặp nhãn:

```promql
sum by (client, server) (
  rate(
    traces_service_graph_request_failed_total{
      environment="lab"
    }[$__rate_interval]
  )
)
/
sum by (client, server) (
  rate(
    traces_service_graph_request_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

Đây là ví dụ **chỉ áp dụng nếu các metric thực tế có đúng tên, semantics và labels đó**. Nếu lỗi do client được ghi nhận khác lỗi ở server hoặc metric đếm spans thay vì requests, tỷ lệ cần được đặt tên chính xác. Tử và mẫu phải dùng **cùng tập quan hệ/cửa sổ**; khi mẫu số bằng 0 hoặc không có sample, kết quả có thể không xác định hoặc rỗng, không tự là 0%.

Không cộng hoặc lấy trung bình **p95 của các edges** để suy ra p95 toàn service. Phân vị cần tính từ một phân bố phù hợp, ví dụ histogram được tổng hợp đúng theo nhãn, không phải từ các percentiles đã tính riêng.

### 5.3. Dữ liệu từ Loki

Logs có thể chứa `caller`, `callee`, `trace_id`, `status` hoặc tên dependency. Tuy nhiên, nhiều logs chỉ là những sự kiện được ghi một phần; query tìm logs không bảo đảm thấy mọi lời gọi. Nếu dựng edges từ log, phải trả lời:

- Có quy ước **mỗi lời gọi tạo một log** hay có sampling/filter không?
- Trường `caller/callee` được parse tin cậy và có schema ổn định không?
- Log đến backend có bị trễ, mất hay hết retention không?
- Query có giới hạn số log lines khiến một số quan hệ biến mất không?
- Edge stats biểu diễn **số logs** hay **số calls**? Hai đại lượng không mặc định bằng nhau.

Ví dụ query LogQL tìm sự kiện dependency nếu logs có labels phù hợp:

```logql
{service_name="checkout", environment="lab"} |= "inventory"
```

Query này chỉ trả **log lines chứa chuỗi inventory**, không tạo graph có hướng và không chứng minh checkout gọi inventory. Muốn sử dụng làm nguồn topology, cần parse các trường có ngữ nghĩa caller–callee thực sự và xây edges từ đó.

### 5.4. Dữ liệu từ Tempo

Tempo lưu traces và spans; từ đó có thể điều tra **một request** đi qua các dịch vụ. Ví dụ TraceQL trong môi trường hỗ trợ:

```traceql
{ resource.service.name = "checkout" }
```

Trace search trả về các dấu vết phù hợp, **không tự là danh sách cạnh tổng hợp cho Node graph**. Chức năng service graph/metrics-generator (nếu bật) hoặc một pipeline tổng hợp tương đương mới giúp tạo dữ liệu quan hệ ở cấp dịch vụ.

Nếu traces chỉ được lấy mẫu, graph suy từ chúng có thể thiếu những cạnh hiếm hoặc mô tả traffic lệch so với thực tế. Nếu tracing mất propagation/context, một lời gọi có thể xuất hiện thành spans không nối được, tạo topology thiếu. Ghi rõ độ bao phủ telemetry khi dùng graph để điều tra.

## 6. Từ bảng quan hệ sang frames dùng được trong Node graph

Không có một truy vấn PromQL duy nhất dùng được cho mọi phiên bản Grafana và tạo ra toàn bộ graph. Một quy trình đáng tin cậy là chuẩn hóa dữ liệu qua **bảng trung gian có thể kiểm chứng**.

### 6.1. Bảng edges trung gian

| environment | client | server | calls_per_sec | error_rate |
| --- | --- | --- | ---: | ---: |
| prod | gateway | checkout | 300 | 0.048 |
| prod | checkout | inventory | 180 | 0.031 |
| prod | checkout | payment | 75 | 0.007 |

Từ bảng này, xử lý dữ liệu theo thứ tự:

1. Lọc **một environment/cluster** hoặc bảo đảm ID chứa đầy đủ phạm vi.
2. Chuẩn hóa tên client/server; không trộn alias với tên service thực.
3. Tạo node IDs cho **mọi** client và server, loại trùng theo ID.
4. Tạo edge IDs theo từng quan hệ cần hiển thị.
5. Giữ các giá trị số và đơn vị đúng, định nghĩa chính sách null/No data.
6. Trả hai data frames với cấu trúc/tên mà Node graph nhận diện.

### 6.2. Ví dụ logic chuyển đổi (pseudocode)

```text
for each dependency row r:
    src = normalize(r.environment, r.client)
    dst = normalize(r.environment, r.server)
    ensure_node(id=src, title=r.client)
    ensure_node(id=dst, title=r.server)
    add_edge(
        id=src + "->" + dst,
        source=src,
        target=dst,
        mainStat=format_calls_per_sec(r.calls_per_sec),
        secondaryStat=format_percent(r.error_rate)
    )

assert all edge.source and edge.target exist in nodes
assert node IDs unique
assert edge IDs unique
```

Đây là **logic minh họa**, không phải mã có thể chạy trực tiếp trong Grafana. Cách hiện thực phụ thuộc data source/plugin: query SQL có thể trả bảng, một backend ứng dụng có thể xuất data frames đúng schema, hoặc plugin chuyên dụng có thể cung cấp Node graph data API.

### 6.3. Dùng SQL để chuẩn bị dữ liệu có được không?

Có thể dùng một data source SQL hoặc nguồn tương thích nếu backend của bạn thực sự có các bảng phụ thuộc đã tổng hợp và query phù hợp. Ví dụ **bảng logic** với các cột `environment`, `client`, `server`, `calls_per_sec`:

```sql
SELECT
  environment,
  client,
  server,
  calls_per_sec
FROM service_dependency_rates
WHERE environment = 'lab';
```

Query trên chỉ minh họa cách lấy bảng đầu vào; nó **chưa đáp ứng đầy đủ Node graph frame schema**. Nếu cần xây nodes và edges bằng SQL, có thể dùng các query/CTE tương ứng và cơ chế data frame naming của plugin; phải kiểm tra các frame cuối trong **Inspect → Data**. Đừng giả định phép `UNION` của hai bảng khác schema sẽ tự tạo hai frames `nodes` và `edges`.

### 6.4. Các lỗi cấu trúc phải phát hiện trước khi vẽ

| Lỗi | Biểu hiện thường gặp | Cách khắc phục |
| --- | --- | --- |
| `source` hoặc `target` không có ID tương ứng | Cạnh bị bỏ qua/hiển thị bất thường hoặc nút bị suy diễn ngoài ý định | Chuẩn hóa IDs, bổ sung node |
| Trùng node ID cho staging/prod | Hai dịch vụ bị gộp thành một | Bao environment/cluster trong ID |
| Trùng edge ID cho nhiều route | Cạnh bị ghi đè/không phân biệt | Dùng grain thống nhất hoặc tạo ID theo loại quan hệ |
| Query chỉ trả time series có labels | Node graph không nhận diện đúng frames | Chuyển thành đúng `nodes`/`edges` |
| Giá trị thống kê chưa có unit | Người xem không biết 120 là calls/s hay count | Ghi rõ unit và cửa sổ |
| Hướng cạnh đảo `server → client` | Người đọc nhầm dependency | Kiểm tra hợp đồng semantics của nguồn |
| Data frame thiếu một trong các trường bắt buộc | Panel rỗng/báo không đủ dữ liệu | Kiểm tra schema phiên bản, Inspect Data |

Đừng cố sửa những lỗi này bằng cách đổi màu hoặc kéo các nút thủ công: **dữ liệu graph phải đúng trước khi trình bày**.

## 7. Cấu hình Node graph panel có ý nghĩa vận hành

Ở Grafana, vị trí và tên các tùy chọn có thể khác theo phiên bản/edition và data source plugin. Quy trình sau mô tả điều cần kiểm chứng thay vì giả định một giao diện cố định.

### Bước 1 — Đặt mục tiêu và tên panel

Ví dụ: **Checkout dependencies — production, observed calls over 5m**. Tên panel phải nói rõ:

- Graph biểu diễn **lời gọi quan sát** hay **phụ thuộc do cấu hình định nghĩa**.
- Environment/cluster nào nằm trong phạm vi.
- Chỉ số trên edges là **calls/s** hay số count trong khoảng.
- Time range hoặc calculation window có ý nghĩa với số đo.

Không đặt tên “System topology” nếu dữ liệu chỉ đến từ traces được sampling trong một khoảng ngắn; đó là một **bản đồ quan hệ được quan sát**, không nhất thiết là sơ đồ phụ thuộc đầy đủ.

### Bước 2 — Xác minh dữ liệu gốc trong Explore

Với nguồn metrics, kiểm tra query theo `client` và `server`; với nguồn bảng, xem rows; với nguồn traces, xem tên dịch vụ và chất lượng spans. Nếu dữ liệu là câu query PromQL đang trả series, **chưa được coi là Node graph-ready**.

Xác minh:

- Các service names có ổn định và không rỗng không?
- Nguồn biết rõ ai là caller và ai là callee không?
- Có data trong time range đã chọn, hay chỉ một số cạnh không phát sinh traffic?
- Có labels phân biệt environment/cluster và tenant phù hợp không?

### Bước 3 — Cung cấp hai data frames đúng chuẩn

Chọn **Node graph** làm visualization. Sử dụng data source/plugin hoặc cơ chế chuẩn bị kết quả có thể trả danh sách nodes/edges theo schema mà phiên bản đang dùng yêu cầu. Kiểm tra trường bắt buộc `id`, `source` và `target`, tên frame, kiểu dữ liệu và thuộc tính trình bày.

Nếu graph chưa hiển thị, kiểm tra **Inspect → Data** thay vì cho rằng không có quan hệ. Một query trả dữ liệu hợp lệ về mặt backend vẫn có thể **không hợp lệ đối với Node graph visualization**.

### Bước 4 — Chọn một hoặc hai chỉ số trên từng thực thể

Ví dụ cho **edge**:

- **Main stat:** calls/s với cửa sổ `rate` rõ ràng.
- **Secondary stat:** error rate (%) của lời gọi trên cạnh, tính từ cùng tập calls.

Ví dụ cho **node**:

- **Main stat:** ingress requests/s của service.
- **Secondary stat:** p95 latency (ms) hoặc error rate theo định nghĩa thống nhất.

Không nhồi nhiều chỉ số không thể đọc vào nhãn của nút; dùng data links hoặc tooltip/details để hiển thị thêm thuộc tính khi phiên bản panel hỗ trợ.

### Bước 5 — Dùng màu và kích thước một cách nhất quán

Node graph có thể hỗ trợ các trường/cách cấu hình màu, vòng cung thống kê (arc) hoặc thuộc tính trực quan khác tùy schema và phiên bản. Dùng chúng **khi dữ liệu có ngữ nghĩa rõ ràng**.

| Kiểu thể hiện | Ý nghĩa có thể chọn | Rủi ro |
| --- | --- | --- |
| Màu node | Trạng thái sức khỏe service | Dễ nhầm “node đỏ” là thủ phạm |
| Màu edge | Tỷ lệ lỗi/độ trễ của quan hệ | Cần định nghĩa metric và thresholds riêng |
| Độ dày/độ nổi bật edge | Calls/s, nếu có hỗ trợ | Lưu lượng nhiều không đồng nghĩa lỗi nhiều |
| Vòng cung/segments ở node | Tỷ lệ một số trạng thái, khi schema hỗ trợ | Phải rõ denominator và cách chuẩn hóa |
| Subtitle/detail | Team, namespace, environment | Có thể lộ metadata nhạy cảm nếu chia sẻ rộng |

Màu phải có legend hoặc mô tả rõ. Một node màu đỏ có thể nghĩa error rate vượt ngưỡng vận hành đã chọn; nó **không** tự tạo alert rule, và càng không chứng minh node là nguyên nhân gốc của mọi edge đi qua.

### Bước 6 — Tạo đường drilldown

Một Node graph có ích khi người trực từ node/edge có thể mở:

1. **Dashboard chi tiết service:** request rate, error rate, p95, saturation, deploy annotations.
2. **Explore Prometheus:** query nguồn của node/cạnh với bộ lọc tương ứng.
3. **Explore Loki:** logs theo service, environment và time range.
4. **Tempo trace:** trace ID cụ thể từ log/exemplar hoặc từ kết quả truy tìm, không phải ID được đoán từ graph.

Khả năng gắn **data links, context menu hoặc tương tác click node/edge** phụ thuộc phiên bản và cách cung cấp fields. Hãy cấu hình bằng chức năng được hỗ trợ, bấm thử một node/cạnh thật và kiểm tra URL cuối cùng; không giả định mọi sơ đồ Node graph đều có sẵn liên kết qua một lần nhấp.

## 8. Liên kết node/edge với đúng truy vấn điều tra

Giả sử cạnh `checkout → inventory` có 180 calls/s và 3,1% lỗi trong cửa sổ tính.

### 8.1. Drilldown từ cạnh tới metrics

Một query kiểm tra tốc độ lời gọi từ client tới server (với metric ví dụ tồn tại):

```promql
sum(
  rate(
    traces_service_graph_request_total{
      client="checkout",
      server="inventory",
      environment="prod"
    }[5m]
  )
)
```

Đặt query trên đúng Prometheus data source và cùng time range/cửa sổ. Nếu graph đang dùng `environment="lab"` mà link mở `prod`, bạn đang kiểm tra hai đồ thị khác nhau. Nếu graph có nhiều regions nhưng query link chỉ chọn một, phải ghi rõ khác biệt.

### 8.2. Drilldown tới logs

Một query LogQL minh họa:

```logql
{service_name="checkout", environment="prod"} |= "inventory"
```

Query này giúp tìm **logs có nhắc tới inventory**, không trực tiếp chứng minh mọi request tới inventory có log. Nếu logs có trường `dependency` hoặc `server_service`, nên dùng các trường thật được parse/filter tương ứng để tăng độ chính xác.

Khi log có `trace_id` hợp lệ, liên kết tới Tempo với đúng UID để mở một request cụ thể; tránh lấy đường tổng hợp của graph và suy ra một trace ID duy nhất.

### 8.3. Drilldown tới traces

Với Tempo có TraceQL search được hỗ trợ, có thể tìm spans của dịch vụ checkout:

```traceql
{ resource.service.name = "checkout" }
```

Sau đó kiểm tra các traces có dependency liên quan trong cửa sổ sự cố. Nếu muốn tìm đúng client–server call, cú pháp và các span attributes phải phù hợp **dữ liệu instrument và phiên bản TraceQL thực tế**; query chỉ theo service chưa lọc đúng cạnh.

Một trace có span inventory chậm chỉ là bằng chứng về **request đó**. Để giải thích tỷ lệ lỗi 3,1% của cạnh, cần dữ liệu thống kê từ các lời gọi phù hợp cùng window, cùng nhãn và độ bao phủ telemetry.

### 8.4. Giữ thời gian và bộ lọc

Trong các data links hoặc khi chia sẻ kết quả điều tra, giữ:

- **From–To tuyệt đối và timezone**, không chỉ `Last 15 minutes` nếu sự cố đã qua.
- **Service hoặc cặp source–target**, environment, cluster/region, route nếu có.
- **Data source UID/tenant** và quyền của người nhận.
- Query gốc, calculation window `[5m]` hoặc `$__rate_interval` đã nội suy.
- Bằng chứng đã thấy và giới hạn, như sampling, retention hoặc thiếu metrics.

Một link còn mở được không đồng nghĩa nó giữ đầy đủ bộ lọc. Kiểm tra sau khi click, đặc biệt khi chuyển từ tên `client/server` trong metrics sang `service_name` của Loki hoặc `resource.service.name` trong Tempo.

## 9. Graph động, graph tĩnh và biến động theo thời gian

Một topology tĩnh và một service graph suy từ quan sát có thể khác nhau:

| Tình huống | Graph tĩnh | Graph từ telemetry |
| --- | --- | --- |
| Dependency được cấu hình nhưng chưa có traffic | Có thể vẫn chứa cạnh | Có thể không có cạnh trong window |
| Dependency mới xuất hiện sau deploy | Cần cập nhật catalog | Có thể xuất hiện nếu pipeline quan sát được |
| Tracing bị sampling hoặc mất propagation | Không bị ảnh hưởng trực tiếp | Có thể thiếu cạnh hoặc hiện sai cấu trúc |
| Một dịch vụ ngừng hoạt động | Vẫn có nút và cạnh dự kiến | Có thể biến mất hoặc cho giá trị thiếu tùy query |
| Retention của dữ liệu cũ kết thúc | Catalog có thể vẫn còn | Không thể tái hiện cùng graph ở thời điểm cũ |

**Không có cạnh ≠ không có dependency.** Có thể không có traffic, không có sample, query lọc sai, generator chưa chạy, một client chưa instrument hoặc trace không được lưu. Nếu cần graph đủ các dependency thiết kế, cần nguồn topology **độc lập với traffic** và tô trạng thái quan sát vào các cạnh; không chỉ dựa vào kết quả query trong năm phút gần nhất.

### 9.1. Node graph thường thể hiện một ảnh chụp của phạm vi query

Node graph tổng hợp quan hệ trong time range đang chọn. Nó không tự thay thế một Time series theo thời gian. Nếu muốn biết cạnh checkout → inventory có từ lúc nào, tại sao traffic tăng sau deploy, hãy drilldown tới **Time series của edge rate/error rate** hoặc xem hai time ranges khác nhau.

Khi graph thay đổi sau khi zoom:

- **Cửa sổ thời gian khác** có thể chứa các cạnh khác.
- `rate` với window động có thể được làm mượt khác.
- Data source có thể đã thêm/xóa series, hoặc metadata thay đổi.
- Query dùng top-k/filter có thể loại các cạnh ít traffic.

Ghi rõ graph đại diện **observed relationships during the selected range**, không mặc định là kiến trúc đầy đủ.

### 9.2. Hướng quan hệ không phải hướng lan truyền lỗi

Trong mô hình caller → callee, mũi tên `checkout → inventory` nói rằng checkout gọi inventory. Nếu inventory gặp lỗi khiến checkout thất bại, ảnh hưởng có thể lan **ngược chiều mũi tên** tới caller. Nếu checkout gửi dữ liệu lỗi vào inventory, tác động có thể theo chiều gọi. **Hướng dependency không phải chứng minh hướng nguyên nhân.**

Vì vậy, khi đọc một graph với nhiều nút đỏ, đừng “lần theo mũi tên và kết luận root cause” nếu chưa đối chiếu timestamps, lỗi ở cạnh, spans và tình trạng các dependencies.

## 10. Số liệu sai dễ khiến graph đánh lừa

### 10.1. Phân biệt số 0 và quan hệ không được quan sát

Giả sử bảng quan hệ có ba trạng thái:

| Cặp quan hệ | Calls/s | Trạng thái dữ liệu | Diễn giải |
| --- | ---: | --- | --- |
| checkout → inventory | 0 | Counter được quan sát và không tăng trong window đủ mẫu | Có thể là không có lời gọi đo được trong window |
| checkout → payment | — | Không có series sau khi filter | Chưa biết có dependency hay có thiếu telemetry |
| gateway → checkout | 125 | Dữ liệu đủ mẫu | Có lời gọi đang được đo |

Đừng tự biến row thiếu thành edge có **0 calls/s** chỉ để graph giữ nguyên hình dạng. Nhưng cũng đừng kết luận một edge đã bị xóa khỏi kiến trúc chỉ vì query không trả nó.

### 10.2. Sampling gây sai lệch coverage và RPS

Nếu metrics quan hệ được tạo từ **traces đã lấy mẫu**, số calls/s có thể đại diện cho **tập traces được thu thập**, không phải traffic toàn hệ thống. Việc nhân ngược theo sampling ratio chỉ hợp lệ nếu biết chính sách lấy mẫu và mẫu đại diện đủ cho phép suy rộng; với head-/tail-based sampling phụ thuộc lỗi/latency, phép suy rộng đơn giản có thể lệch rất lớn.

Vì thế, đừng đặt mainStat “Total traffic” khi số liệu thực chất là sampled spans. Ghi “observed calls/s from traces” hoặc một mô tả tương đương theo nguồn thực tế.

### 10.3. Cộng lỗi theo cạnh dễ đếm trùng

Một request đi qua gateway → checkout → inventory, khi thất bại có thể sinh lỗi ở **nhiều cạnh**. Cộng errors của tất cả edges để suy ra **số request người dùng bị lỗi** có thể đếm trùng. Tương tự, tổng RPS trên mọi edges không phải ingress RPS của hệ thống vì một request có thể tạo nhiều downstream calls.

Chỉ số cấp edge trả lời **mỗi quan hệ có bao nhiêu lời gọi**, không phải “toàn hệ thống có bao nhiêu yêu cầu độc lập”.

### 10.4. Không lấy tổng p95 của các cạnh

p95 trên gateway → checkout và p95 trên checkout → inventory không thể cộng lại để khẳng định end-to-end p95. Các percentiles không có tính cộng đơn giản; duration của từng span cũng có thể chồng nhau hoặc một lời gọi có retries. Muốn xem end-to-end latency, dùng metric đo toàn request hoặc trace cụ thể và phân bố phù hợp.

### 10.5. Query trả lỗi nhưng graph vẫn còn số cũ

Trong một số cấu hình hiển thị/caching, người xem có thể thấy số từ lần chạy trước hoặc query hiện tại chỉ trả một phần frame. Luôn đối chiếu freshness, lỗi của query và thời gian cập nhật. “Graph vẫn có các nút” không khẳng định tất cả các nguồn đang hoạt động.

## 11. Hiệu năng, tính dễ đọc và giới hạn triển khai

### 11.1. Tránh graph quá dày

Nếu Node graph có nhiều nút và cạnh, các nhãn đè nhau và việc xác định hướng rất khó. Grafana có các giới hạn trực quan hóa/độ lớn dữ liệu tùy phiên bản. Trước khi dựa vào graph vận hành:

1. Lọc theo environment/cluster/team hoặc service được chọn.
2. Xây **graph một hoặc hai bước phụ thuộc** quanh một dịch vụ trọng tâm.
3. Tối ưu query, giảm số series và dữ liệu phải chuyển về frontend.
4. Đặt tên ngắn gọn và giữ tooltip/details cho thuộc tính mở rộng.
5. Có bảng/danh sách các cạnh để người dùng kiểm tra những quan hệ không đọc rõ trên đồ thị.

Nếu dùng **Top N** theo traffic, phải ghi rõ chỉ hiển thị những cạnh có calls/s lớn nhất. Một dependency hiếm nhưng là nguồn lỗi nghiêm trọng có thể bị loại khỏi Top N.

### 11.2. Hạn chế cardinality

Không tự động đưa mọi pod, route parameter, trace ID hay request ID thành node. Chúng có thể tạo hàng nghìn thực thể và graph thay đổi liên tục. Dùng service/namespace/cluster ở cấp graph tổng quan; khi cần theo pod/route thì drilldown bằng panel riêng với khóa phù hợp.

### 11.3. Giữ tính ổn định khi provisioning

Khi dashboard được quản lý qua provisioning hoặc version control:

- Giữ đúng **data source UID** và plugin đã được cài/cho phép ở môi trường đích.
- Kiểm chứng schema node/edge frames sau khi nâng cấp Grafana hoặc plugin.
- Tránh thay đổi tùy tiện quy tắc node ID, vì data links và hành vi hiển thị có thể phụ thuộc IDs.
- Kiểm tra lại fields hiển thị, màu/thresholds, quy tắc lọc, time range và các links.
- Bảo đảm quyền truy vấn dữ liệu production và tenant được thực thi ở backend/data source; ẩn node trên visualization **không** phải phân quyền.

Một dashboard JSON import thành công nhưng graph rỗng có thể do plugin không trả frames phù hợp, data source UID không tồn tại hoặc người xem thiếu quyền. Đừng kết luận hệ thống không có quan hệ.

### 11.4. Bảo mật khi chia sẻ

Tên service, namespace, endpoint hoặc dependency có thể tiết lộ kiến trúc nội bộ. Khi chia sẻ link, ảnh chụp hoặc dữ liệu graph, tuân thủ chính sách truy cập của tổ chức. Không nhúng token, credentials, cookies hoặc địa chỉ nội bộ nhạy cảm vào node details/data links ngoài phạm vi được phép.

## 12. Quy trình chẩn đoán Node graph không hiện đúng

| Triệu chứng | Lớp cần xem trước | Cách kiểm tra |
| --- | --- | --- |
| Panel trống nhưng Explore có time series | Data frame/schema | Query trả series số, chưa có frames `nodes`/`edges` |
| Có nút nhưng thiếu cạnh | Source/target/ID hoặc dữ liệu | Mỗi edge tham chiếu đúng node IDs; query có quan hệ không |
| Cạnh đảo chiều | Quy ước client/server | Lấy một request/trace biết trước để kiểm tra caller → callee |
| Một node gộp cả lab và prod | Khóa định danh | ID phải chứa phạm vi cần phân biệt |
| Có quá nhiều nodes sau deploy | Grain quá chi tiết | Nên nhóm ở service thay vì pod khi xem tổng quan |
| Lưu lượng cạnh cao nhưng node thấp | Khác định nghĩa metric/cửa sổ | Ingress khác downstream, retries, coverage và sampling |
| Rất nhiều nút đỏ không rõ nguyên nhân | Màu/thresholds sai nghĩa | Màu dựa trên metric nào, quyền, dữ liệu mới hay cũ |
| Không thấy payment trong graph | Không quan sát được hoặc query lọc | Kiểm tra time range, labels, generator, sampling, retention |
| Bấm node không mở đúng logs | Data link/variables | Service name, environment, UID, From–To, mapping labels |
| Panel chậm hoặc khó tương tác | Cardinality/topology dày | Lọc phạm vi, giảm edges, dùng graph tập trung |
| Graph thay đổi khi zoom | Time window/step/top-k | Kiểm tra query options và cửa sổ đánh giá |
| Import dashboard xong graph rỗng | Provisioning/plugin/schema/UID | Kiểm tra instance, plugin version, data source và Inspect Data |

### Checklist kiểm tra từng lớp

1. **Nguồn:** metric, log hoặc trace có dữ liệu trong đúng time range và tenant không?
2. **Ngữ nghĩa:** ai là source/target, cạnh là call hay quan hệ khác?
3. **Khóa:** các IDs có duy nhất, ổn định và khớp tham chiếu không?
4. **Frames:** plugin đã trả đúng dữ liệu Node graph và kiểu field chưa?
5. **Thống kê:** count/rate/error rate có đơn vị và window phù hợp không?
6. **Hiển thị:** màu, nhãn, tooltip và legend có thể đọc đúng không?
7. **Liên kết:** drilldown giữ time range, environment và quyền?

## 13. Kịch bản điều tra: checkout lỗi khi gọi inventory

**Dữ liệu giả định:** tại 14:10 UTC, dashboard báo 5xx của checkout tăng. Node graph hiển thị:

| Edge | Calls/s | Tỷ lệ lỗi được đo |
| --- | ---: | ---: |
| gateway → checkout | 300 | 4,8% |
| checkout → inventory | 180 | 3,1% |
| checkout → payment | 75 | 0,7% |

Graph định nghĩa mũi tên từ caller đến callee. Một người trực có thể chọn cạnh **checkout → inventory** để kiểm tra vì tỷ lệ lỗi ở đó cao hơn cạnh payment, nhưng không nên kết luận ngay inventory là nguyên nhân gốc.

### Bước A — Kiểm tra tính đáng tin của graph

Xác nhận graph đang xem **production**, time range chứa sự cố, query `rate` dùng cùng cửa sổ với các thống kê, các cạnh có đủ sample. Nếu dữ liệu từ sampled traces, ghi chú coverage và không coi calls/s là traffic tuyệt đối.

### Bước B — So sánh metrics theo thời gian

Mở Time series của lỗi/s và calls/s riêng cho checkout → inventory, cùng thời gian với lỗi gateway → checkout. Quan sát:

- Lỗi inventory xuất hiện **trước, đồng thời hay sau** lỗi checkout?
- Traffic/request mix có đổi?
- Cạnh payment có lỗi tương tự không?
- Có deploy hoặc thay đổi network trong khoảng đó không?

Chỉ sự trùng thời điểm không đủ chứng minh nguyên nhân; cần thêm dữ liệu.

### Bước C — Tìm logs và traces

Từ checkout, tìm logs có thông điệp timeout/response lỗi liên quan inventory; nếu có trace ID, mở trace trong Tempo và kiểm tra span checkout → inventory, retries, timeout, cùng end-to-end duration.

Nếu một trace cho thấy inventory span chậm, nó giải thích **request đó**. Muốn kết luận diện rộng, đối chiếu thêm nhiều traces và metrics thống kê; không dùng một trace làm đại diện cho mọi request.

### Bước D — Ghi nhận kết luận theo mức chứng cứ

**Nhận định được phép:** “Trong cửa sổ sự cố, lỗi trên lời gọi checkout → inventory tăng; logs/traces của một số request ghi nhận timeout ở dependency này. Đây là hướng điều tra ưu tiên.”

**Nhận định chưa đủ bằng chứng:** “Inventory chắc chắn là nguyên nhân gốc khiến mọi người dùng checkout thất bại.” Cần kiểm tra chiều diễn biến, độc lập nguồn lỗi, chất lượng telemetry và các yếu tố liên quan.

## 14. Bài thực hành: dựng Node graph quan hệ có hướng

### Dữ liệu lab

Bạn được cung cấp hai bảng mẫu hoặc nguồn dữ liệu lab tương đương:

**Nodes**

| id | title | mainStat |
| --- | --- | --- |
| `lab/gateway` | gateway | 600 req/s |
| `lab/checkout` | checkout | 210 req/s |
| `lab/inventory` | inventory | 130 req/s |
| `lab/payment` | payment | 70 req/s |

**Edges**

| id | source | target | mainStat | secondaryStat |
| --- | --- | --- | --- | --- |
| `lab/gateway->checkout` | `lab/gateway` | `lab/checkout` | 200 calls/s | 2% lỗi |
| `lab/checkout->inventory` | `lab/checkout` | `lab/inventory` | 120 calls/s | 5% lỗi |
| `lab/checkout->payment` | `lab/checkout` | `lab/payment` | 65 calls/s | 0,5% lỗi |

Các giá trị đều **giả lập để học**. Nếu Grafana lab có data source plugin hoặc TestData tương thích Node graph, dùng nó theo hướng dẫn quản trị của môi trường. Nếu không có nguồn có thể xuất hai frames đúng schema, bạn vẫn có thể hoàn thành **phần mô hình hóa và kiểm chứng logic**, đồng thời ghi rõ `PANEL_RENDER=NOT_VERIFIED`. Không tự cài plugin trái chính sách hoặc coi ví dụ JSON ở mục 3 là dữ liệu import hoàn chỉnh.

### Phần A — Xây mô hình

1. Viết quy ước **source → target là caller → callee**.
2. Xác minh các node IDs không trùng và mọi source/target của edges đều có trong nodes.
3. Chỉ ra vì sao `lab/checkout` khác `prod/checkout` dù title có thể giống.
4. Thêm một cạnh `inventory → payment` vào bảng lab và giải thích vì sao đây là một quan hệ mới, không đồng nghĩa payment trở thành caller của inventory.
5. Chỉ rõ ý nghĩa thống kê trên nút và trên cạnh; đừng coi RPS toàn service là RPS của mỗi edge.

### Phần B — Cấu hình panel

6. Chọn nguồn dữ liệu lab có thể trả đúng Node graph data frames `nodes` và `edges`, kiểm tra schemas bằng Inspect Data.
7. Tạo panel Node graph và xác nhận có bốn nút, ba cạnh ban đầu với đúng chiều.
8. Hiển thị calls/s và error rate ở cạnh; đặt mô tả/unit theo dữ liệu giả lập.
9. Nếu phiên bản hỗ trợ, tô màu cạnh theo error rate với thresholds **được ghi rõ là ngưỡng lab**, không phải ngưỡng SLO thật.
10. Kiểm tra một trường hợp cạnh có source không tồn tại; quan sát lỗi và sửa ID.

### Phần C — Gắn dữ liệu động khi có nguồn

11. Trong Explore, xác nhận có metric hoặc bảng chứa `client`, `server` và lượng lời gọi cùng time range. Nếu dùng Tempo metrics-generator, kiểm tra metric và nhãn thực tế trước khi copy ví dụ.
12. Đưa dữ liệu về grain **mỗi cặp client/server trong một environment**, chuyển thành IDs và hai frames tương thích với Node graph.
13. Thử thay time range và quan sát cạnh nào biến mất; giải thích **không quan sát được** khác **không có dependency**.
14. Thêm link từ cạnh checkout → inventory sang dashboard/Explore tương ứng, giữ environment và From–To, nếu panel/plugin hỗ trợ.

### Phần D — Diễn giải và bàn giao

15. Chọn một cạnh có error rate cao, lập danh sách query và bằng chứng cần dùng để điều tra tiếp.
16. Nếu có Loki/Tempo, mở logs và traces của khoảng phù hợp; phân biệt thống kê trên cạnh với request trace cụ thể.
17. Ghi phiên bản Grafana/plugin, nguồn và UID, time range, quy ước chiều cạnh, metric semantics, dữ liệu thiếu và hạn chế sampling.
18. Báo cáo những chức năng **PASS/FAIL/UNKNOWN/NOT_VERIFIED** thay vì đánh dấu thành công toàn bộ khi chưa xuất được data frames thật.

### Phiếu kết quả

| Mục kiểm chứng | Cách ghi |
| --- | --- |
| Phạm vi graph | lab / service level / caller → callee |
| Nguồn dữ liệu và UID | … |
| Data frame nodes/edges đúng schema? | PASS/FAIL/NOT_VERIFIED |
| Node IDs / Edge IDs duy nhất? | PASS/FAIL |
| Source/target đúng chiều? | PASS/FAIL |
| Calls/s và error rate có cùng window? | PASS/FAIL/UNKNOWN |
| Units, màu, nhãn và tooltip rõ nghĩa? | PASS/FAIL |
| Mất dữ liệu có bị biến thành 0? | Có/Không + lý do |
| Link sang Explore/logs/traces giữ ngữ cảnh? | PASS/FAIL/NOT_VERIFIED |
| Hạn chế về sampling, retention, số nút/cạnh | … |
| Kết luận điều tra và giả thuyết chưa chứng minh | … |

**Tiêu chí đạt:** người học xây được mô hình **nút–cạnh có định danh rõ, cạnh có hướng nhất quán**, hiểu vì sao query metrics thường cần chuẩn hóa thành data frames phù hợp, phân biệt thống kê node với edge, kiểm tra graph bằng dữ liệu gốc và dùng liên kết để chuyển sang điều tra chi tiết.

## 15. Câu hỏi tự kiểm tra

**1. Trong graph `checkout → inventory`, mũi tên có luôn chứng minh inventory gây lỗi checkout không?**  
Không. Nếu quy ước là caller → callee, mũi tên chỉ hướng lời gọi. Nguyên nhân sự cố phải được kiểm chứng bằng metrics, logs, traces và thời gian.

**2. Vì sao mỗi node cần ID riêng, ngay cả khi hai dịch vụ cùng tên?**  
Để tránh gộp các thực thể khác environment/cluster. Title phục vụ hiển thị; ID dùng để phân biệt và ghép edges.

**3. Có query PromQL trả labels `client`, `server` và `rate`. Chọn Node graph panel là đủ chưa?**  
Chưa. Cần chuyển kết quả thành data frames đúng Node graph schema, có nguồn/đích và IDs hợp lệ; khả năng chuyển phụ thuộc plugin/phiên bản.

**4. Một edge thiếu trong graph thu thập từ traces có nghĩa dependency không tồn tại?**  
Không. Có thể không có traffic trong cửa sổ, sampling làm thiếu spans, instrument chưa đủ, ingest lỗi, query sai hoặc retention đã hết.

**5. Tổng calls/s trên tất cả edges có phải traffic của người dùng ở gateway không?**  
Không. Một ingress request có thể tạo nhiều downstream calls, retries và lời gọi nội bộ, nên cộng mọi edges thường đếm nhiều lần.

**6. Có thể lấy trung bình p95 trên hai edges để suy ra p95 toàn service không?**  
Không. Percentiles không cộng/trung bình đơn giản. Cần phân bố/histogram thích hợp hoặc metric end-to-end.

**7. Vì sao node và edge phải có định nghĩa thống kê riêng?**  
Node mô tả thực thể, edge mô tả một quan hệ. Lấy RPS tổng của node gắn lên mọi edge sẽ làm sai lưu lượng từng dependency.

**8. Nếu panel có màu đỏ, điều đó có đồng nghĩa Grafana-managed alert đã kích hoạt?**  
Không. Màu có thể chỉ là quy tắc hiển thị; alerting cần rule và evaluation độc lập theo cấu hình phù hợp.

**9. Khi chia sẻ Node graph cho người trực khác, cần giữ những gì?**  
Data source UID, phạm vi environment/cluster, From–To tuyệt đối, quy ước chiều cạnh, query/cửa sổ, ý nghĩa stats, quyền và giới hạn telemetry.

## Ghi nhớ

**Node graph biểu diễn một tập thực thể và các quan hệ có hướng giữa chúng.** Muốn graph đáng tin, phải định nghĩa **nút là ai, cạnh có nghĩa gì, source → target theo quy ước nào**, rồi cung cấp các data frames `nodes`/`edges` có **IDs duy nhất và tham chiếu hợp lệ**. Chỉ số ở cấp node khác chỉ số ở cấp edge; sự vắng mặt của cạnh không tự chứng minh không có dependency; màu hoặc độ dày không chứng minh nguyên nhân gốc. Khi có đầy đủ dữ liệu và quyền, kết hợp Node graph với Time series, Explore, Loki và Tempo sẽ giúp người trực đi từ **bản đồ phụ thuộc** tới **bằng chứng của từng lời gọi và request** một cách có kiểm chứng.
