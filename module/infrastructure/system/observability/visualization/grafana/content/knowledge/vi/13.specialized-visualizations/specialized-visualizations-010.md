# Xác minh sơ đồ phản ánh đúng dữ liệu thay vì suy diễn kiến trúc

Trong một dashboard Grafana, **sơ đồ dịch vụ (service graph)** có thể làm hệ thống phân tán trông rất dễ hiểu: `frontend` gọi `checkout`, `checkout` gọi `payment`, còn `payment` truy cập cơ sở dữ liệu. Tuy nhiên, việc một mũi tên xuất hiện trên hình **không tự chứng minh** rằng đó là mọi đường gọi đang tồn tại trong production. Một mũi tên không xuất hiện cũng **không chứng minh** hai dịch vụ không giao tiếp.

Sơ đồ có thể được dựng bằng tay trên **Canvas**, bằng dữ liệu **nodes/edges** trên **Node graph**, hoặc được sinh từ **service graph metrics** thu thập qua tracing. Những cách này có mức độ bằng chứng và giới hạn khác nhau. Nếu không phân biệt **kiến trúc được khai báo**, **quan hệ đã quan sát** và **giả thuyết cần xác minh**, dashboard có nguy cơ biến một hình minh họa thành “sự thật vận hành” sai lệch.

Bài học thuộc chương **Trực quan chuyên biệt** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế Grafana dashboards để truy vấn và trực quan hóa metrics, logs, traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** trong điều tra sự cố. Mục tiêu bài này là xây dựng **sơ đồ có thể truy vết bằng chứng**, thay vì vẽ thêm những kết nối chỉ vì “theo kiến trúc thì chắc phải có”.

## 1. Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Phân biệt sơ đồ **declared topology**, **observed topology** và **inferred topology**.
2. Viết quy ước rõ cho **node, edge, hướng quan hệ, thời gian quan sát, đơn vị thống kê và nguồn dữ liệu**.
3. Nhận diện sự khác nhau giữa **Grafana Node graph**, **Tempo Service Graph** và **Canvas**; xác minh dữ liệu đầu vào phù hợp với từng lựa chọn.
4. Truy vấn/đối chiếu **service graph metrics**, logs và traces để xác nhận một quan hệ giữa hai dịch vụ.
5. Phát hiện bẫy do **sampling, instrumentation thiếu, service naming không đồng nhất, nhãn lọc sai, Top N và aggregation**.
6. Dùng **Explore, Query inspector, Inspect → Data** để kiểm chứng sơ đồ sau các transformations.
7. Ghi nhận những điều **chưa có bằng chứng**, thay vì tự thêm/bỏ node hoặc edge.
8. Tạo tiêu chí nghiệm thu, thông tin provenance và liên kết drill-down để người trực kiểm tra lại từng cạnh.

## 2. Ba loại sơ đồ có thể giống nhau về hình nhưng khác nhau về sự thật

Giả sử tài liệu kiến trúc nói rằng `checkout` sử dụng `payment` và `inventory`. Khi Grafana hiển thị một đồ thị chỉ có `checkout → payment`, có thể xảy ra nhiều tình huống:

- Trong khoảng đang xem, không có request nào cần gọi `inventory`.
- `inventory` có nhận request nhưng không được instrument traces.
- Trace của đường gọi ấy bị sampling loại bỏ.
- Một bên dùng tên service khác, ví dụ `stock-api` thay vì `inventory`.
- Metrics generator đang lỗi, thiếu hoặc không được bật.
- Query chỉ lọc một environment/namespace/tenant.
- Quan hệ trong tài liệu đã lỗi thời.
- Một edge bị ẩn do limit, filter hoặc transformation.

**Không thể chọn một nguyên nhân chỉ từ việc thiếu mũi tên.**

### 2.1. Phân biệt nguồn gốc của một đường nối

| Loại quan hệ | Cơ sở tạo mũi tên | Cách viết nhãn phù hợp | Điều chưa thể kết luận |
|---|---|---|---|
| **Khai báo (declared)** | Thiết kế hệ thống, manifest, inventory, sơ đồ do con người duy trì | “Theo kiến trúc khai báo” | Chưa chứng minh có lưu lượng thực trong khoảng chọn |
| **Quan sát (observed)** | Span-pair, metric dependency, telemetry đã ghi nhận | “Đã quan sát trong 30 phút qua” | Chưa chứng minh quan hệ luôn tồn tại hoặc đã thấy mọi luồng |
| **Suy luận (inferred)** | Ghép nhiều dấu hiệu, heuristic hoặc giả thuyết điều tra | “Giả thuyết — cần xác minh” | Chưa đủ bằng chứng khẳng định đó là cạnh có thật |
| **Kết hợp (hybrid)** | Overlay kiến trúc khai báo với quan sát thực | Hai lớp dữ liệu được phân biệt rõ | Không được dùng một kiểu màu/cạnh làm cả hai loại |

Vì thế, tiêu đề **“Observed service calls — production — Last 30 minutes”** có ý nghĩa chính xác hơn **“Kiến trúc thực tế của toàn hệ thống”** nếu dữ liệu chỉ đến từ traces trong khoảng 30 phút.

### 2.2. “Có quan sát” và “không quan sát” không đối xứng

Một span-pair hợp lệ có thể là bằng chứng **từng có một quan hệ giao tiếp** giữa hai service trong phạm vi ghi nhận. Nhưng việc không tìm thấy span-pair chưa chứng minh quan hệ **không tồn tại**, vì tập quan sát có thể không đầy đủ.

Quy tắc suy luận an toàn:

- **Có cạnh hợp lệ trong telemetry:** có bằng chứng quan sát quan hệ theo định nghĩa nguồn.
- **Không có cạnh:** chưa quan sát được trong tập dữ liệu/khung thời gian đang hỏi; cần kiểm tra coverage.
- **Có cạnh trong tài liệu kiến trúc, không có telemetry:** phân biệt *declared-only* với *observed*.
- **Có cạnh telemetry, không có tài liệu kiến trúc:** đánh dấu *observed-only* để điều tra, không tự cho là thay đổi có chủ đích.

Không biến *No data* thành kết luận *không có kết nối*.

## 3. Định nghĩa “hợp đồng dữ liệu” trước khi vẽ topology

Một sơ đồ tin cậy cần mô tả từng node/edge theo quy tắc đủ kiểm chứng, không chỉ theo hình dạng.

### 3.1. Một node đại diện cho điều gì?

Một node có thể là:

- Một **service**: `checkout`, `payment`.
- Một **workload/deployment**: `checkout-v2`.
- Một **instance/pod**: `checkout-7d9f4...`.
- Một **database/messaging dependency**: `postgres`, `kafka`.
- Một **external/virtual node** đại diện cho bên ngoài chưa instrument đầy đủ.

Chọn **một cấp độ** làm ngữ nghĩa chính. Không thể vừa có node `payment` ở cấp service vừa có `payment-pod-1` ở cấp pod trong cùng một đồ thị mà không thể hiện mối quan hệ cấp bậc riêng.

Danh tính node phải có khóa ổn định. Với môi trường đa cluster/tenant, `service.name=checkout` chưa chắc là duy nhất; có thể cần khóa tổng hợp như:

```text
node_id = environment + "/" + cluster + "/" + namespace + "/" + service_name
```

Đây là **quy ước nội bộ minh họa**. Các thành phần chỉ hợp lệ khi dữ liệu thực cung cấp và chính sách định danh được đội thống nhất.

### 3.2. Một edge đại diện cho điều gì?

| Thuộc tính edge | Câu hỏi cần xác nhận | Ví dụ |
|---|---|---|
| **Source** | Đơn vị nào thực sự thực hiện gọi/yêu cầu? | `checkout` |
| **Target** | Đơn vị nào được gọi hoặc nhận thông điệp? | `payment` |
| **Direction** | Mũi tên là caller → callee, producer → consumer hay phụ thuộc khai báo? | `checkout → payment` |
| **Relation type** | HTTP request, RPC, message, database call hay lời khai kiến trúc? | `HTTP client/server` |
| **Time window** | Bằng chứng có trong khoảng nào? | Last 30 minutes |
| **Environment/tenant** | Có cùng production/cluster/tenant? | `prod / cluster-a` |
| **Volume** | Số request hay request/giây? Nguồn dữ liệu gì? | 12,4 req/s theo metrics generator |
| **Error/duration** | Đo từ phía client hay server? Cửa sổ và mẫu tính? | p95 server duration trên 5 phút |
| **Provenance** | Query, metrics generator, trace ID hay event nào tạo edge? | Metric `traces_service_graph_request_total` |
| **Coverage/confidence** | Thu thập đủ chưa? Sampling và giới hạn nào? | Traces đã sample, coverage chưa xác minh |

Hai edges cùng `source/target` có thể khác nhau về giao thức hoặc loại kết nối. Nếu cần phân biệt request HTTP và message Kafka, nên giữ **relation type** trong khóa hoặc mô hình riêng; gộp chúng thành một cạnh “gọi nhau” có thể làm sai hướng và ý nghĩa.

### 3.3. Kiểm tra các bất biến tối thiểu

Trước khi dựng đồ thị:

1. Mỗi node có **ID duy nhất** trong tập được vẽ.
2. Mỗi edge có **ID duy nhất**.
3. `source` và `target` của edge tham chiếu tới các node được định danh nhất quán, hoặc có chính sách rõ để tạo node từ edge.
4. Edge có **hướng** đã được xác nhận, không chỉ vẽ từ vị trí trên màn hình.
5. Các edge thống kê dùng **cùng time range và đơn vị**, hoặc được chú thích khác biệt.
6. Các filters về environment, tenant, cluster, service được áp nhất quán.
7. Không có node/edge trùng vì thay tên service hoặc nhãn được parse không nhất quán.
8. Không có giá trị volume âm hoặc tỷ lệ lỗi vô nghĩa bị hiển thị như số liệu hợp lệ.
9. Các nguồn thiếu dữ liệu được ghi rõ; không tạo edge giả chỉ để lấp khoảng trống.
10. Danh sách những edges bị loại bởi Top N/limit được ghi nhận.

## 4. Grafana Node graph là hình thức hiển thị, không phải công cụ tự khám phá mọi kết nối

**Node graph** là visualization hiển thị các nút và các cạnh. Theo tài liệu Grafana, **tối thiểu cần một data frame chứa edges**, với fields:

| Field tối thiểu của edge | Kiểu thông dụng | Ý nghĩa |
|---|---|---|
| `id` | String | ID duy nhất của cạnh |
| `source` | String | ID node đầu nguồn |
| `target` | String | ID node đích |

Tùy phiên bản/plugin, có thể gửi thêm **frame nodes** với field `id` bắt buộc, và các field tùy chọn như `title`, `subtitle`, `mainstat`, `secondarystat`. Nếu không có frame nodes riêng, Node graph có thể tạo nodes từ dữ liệu edges theo khả năng hỗ trợ. Để Grafana nhận diện dữ liệu đúng dạng, cần kiểm tra **frame name/refId** hoặc metadata tương ứng của plugin.

### 4.1. Dữ liệu minh họa cho edges

Đây là **bảng logic** minh họa dữ liệu đã được xử lý theo cửa sổ 30 phút; **không phải** bằng chứng rằng các dịch vụ mẫu đang thực sự giao tiếp.

| id | source | target | mainstat | secondarystat |
|---|---|---|---|---|
| `checkout-payment-http` | `checkout` | `payment` | `12,4 req/s` | `0,8% lỗi` |
| `checkout-inventory-http` | `checkout` | `inventory` | `5,0 req/s` | `0,1% lỗi` |
| `payment-postgres-db` | `payment` | `postgres` | `8,2 req/s` | `p95 44 ms` |

Một bảng nodes tùy chọn:

| id | title | subtitle |
|---|---|---|
| `checkout` | Checkout API | Service / production |
| `payment` | Payment API | Service / production |
| `inventory` | Inventory API | Service / production |
| `postgres` | PostgreSQL | Database dependency |

**Chú ý:** `mainstat`/`secondarystat` có thể là string hoặc number theo kiểu field và cấu hình của Node graph. Một chuỗi hiển thị `"12,4 req/s"` **không** có nghĩa giá trị đó tự được tính ra từ tên cạnh. Nếu muốn metric thật, phải dựng edge stat từ dữ liệu có kiểm chứng, cùng đơn vị và cửa sổ.

### 4.2. JSON minh họa mô hình dữ liệu, không phải payload API Grafana

```json
{
  "window": {
    "from": "2026-12-08T03:00:00Z",
    "to": "2026-12-08T03:30:00Z"
  },
  "nodes": [
    {"id": "checkout", "title": "Checkout API"},
    {"id": "payment", "title": "Payment API"}
  ],
  "edges": [
    {
      "id": "checkout-payment-http",
      "source": "checkout",
      "target": "payment",
      "relation": "http",
      "observed_requests": 420,
      "evidence": "instrumented client/server spans"
    }
  ]
}
```

Đây là **schema khái niệm để kiểm toán**. Node graph không tự hiểu các trường `window`, `relation`, `observed_requests` hay `evidence` trong JSON này như một format import hoàn chỉnh. Khi dựng panel thực, phải chuyển về **data frames đúng đặc tả Node graph** bằng data source/plugin hoặc transformations được hỗ trợ, đồng thời giữ provenance trong nguồn dữ liệu hoặc metadata/drill-down.

### 4.3. Quy trình đưa dữ liệu vào Node graph

1. Xác định backend nào trả **bảng edges có chứng cứ** (Prometheus metrics được chuyển đổi, SQL/API chứa records quan hệ, hoặc data source plugin tương thích).
2. Tạo query trả `id`, `source`, `target` cho mỗi cạnh, và một tập nodes riêng nếu cần.
3. Trong **Table/Inspect → Data**, xác nhận tên field, kiểu dữ liệu và IDs thực sự có mặt.
4. Chọn **Node graph** rồi kiểm tra các edges đã hiển thị; đừng giải quyết lỗi thiếu ID bằng cách thêm mũi tên thủ công không có nguồn.
5. Nếu dùng transformations hoặc query frame names, xác nhận Node graph nhận đúng **edges** và **nodes** theo phiên bản.
6. Kiểm tra cạnh trùng, node ảo, hướng mũi tên, lỗi filter và thời gian.
7. Mở tooltip/đường dẫn drill-down của từng cạnh và xác minh người xem có thể truy về query/trace.

Node graph **không tự biết sơ đồ kiến trúc sản phẩm**; nó chỉ biểu diễn dữ liệu quan hệ mà bạn cấp. Nếu data source cấp các mối nối sai, một sơ đồ được vẽ rất đẹp vẫn sai.

## 5. Tempo Service Graph: một dạng topology quan sát từ traces đã qua pipeline metrics

Trong hệ sinh thái Grafana, một **Tempo Service Graph** thường xuất phát từ traces và các **metrics sinh từ traces**, không phải từ một danh sách node tự động suy ra bằng cách đọc tên service trong cấu hình dashboard.

Theo tài liệu Grafana, đường dữ liệu điển hình:

```mermaid
flowchart LR
    A["Ứng dụng có tracing instrumentation"] --> B["OpenTelemetry Collector / Grafana Alloy / Tempo ingest"]
    B --> C["Tempo / trace pipeline"]
    C --> D["Metrics generator hoặc Alloy service graphs"]
    D --> E["Prometheus-compatible metrics backend"]
    E --> F["Grafana Tempo data source + linked Prometheus"]
    F --> G["Explore Service Graph / Node graph"]
    C --> H["Traces để drill-down"]
    G --> H
```

Sơ đồ này mô tả **luồng khái niệm**; một hệ thống có thể tạo metrics ở Alloy/collector thay vì Tempo metrics-generator, tùy cách triển khai.

**Điều kiện tiên quyết phổ biến:**

- Traces đủ dữ liệu client/server hoặc producer/consumer theo semantic conventions.
- **Service graph metrics generation** được bật và hoạt động.
- Metrics được gửi đến một backend **Prometheus-compatible**.
- Grafana Tempo data source được liên kết với Prometheus data source chứa metrics đó, theo cấu hình của phiên bản đang dùng.
- Tài khoản có quyền truy vấn đúng instance, tenant và data source.

Chỉ cấu hình Tempo data source để tìm trace ID **không tự tạo** service graph metrics. Một graph trống có thể là do pipeline metrics chưa bật, không phải vì toàn bộ dịch vụ độc lập với nhau.

### 5.1. Service graph metrics thường dùng

| Metric | Kiểu/ý nghĩa | Cách dùng đúng |
|---|---|---|
| `traces_service_graph_request_total` | Counter yêu cầu giữa các cặp service | Tính số/rate quan hệ được ghi nhận |
| `traces_service_graph_request_failed_total` | Counter yêu cầu thất bại giữa các cặp service | Tính rate hoặc tỷ lệ lỗi khi mẫu số hợp lệ |
| `traces_service_graph_request_server_seconds` | Histogram thời gian phía server | Tính latency phân bố theo cặp và cửa sổ |
| `traces_service_graph_request_client_seconds` | Histogram thời gian phía client | Phân tích góc nhìn client nếu pipeline có metric |
| `traces_service_graph_connection_info` | Gauge biểu diễn sự hiện diện edge khi tính năng tương ứng bật | Không mặc định có trong mọi triển khai |

Tên, nhãn và sự hiện diện thực tế phải **được kiểm tra trong Prometheus backend**. Các nhãn thường gặp gồm `client`, `server` và `connection_type`. Mọi metrics không nhất thiết được sinh trong mọi phiên bản/cấu hình.

### 5.2. Kiểm tra metrics thực trong Explore

Chọn data source Prometheus đã được liên kết và thử truy vấn tìm metrics:

```promql
{__name__=~"traces_service_graph_request.*"}
```

Đây là query khám phá, **không nên dùng trực tiếp trên dashboard lớn** nếu cardinality cao. Nếu chưa có kết quả, hãy kiểm tra metrics generator/Alloy, remote write, tenant, labels, quyền và time range. Đừng tự kết luận “không có quan hệ”.

Với counter yêu cầu giữa hai service, một query minh họa để tính tốc độ:

```promql
sum by (client, server) (
  rate(traces_service_graph_request_total[5m])
)
```

Nếu cần phân biệt HTTP và messaging/database, giữ thêm nhãn tương ứng (ví dụ `connection_type` nếu metrics thực sự mang nhãn này) và ghi vào edge identity. Nếu chỉ dùng `sum by (client, server)`, các loại kết nối khác nhau có thể đã được **gộp lại**, nên tên edge “HTTP” có thể sai.

### 5.3. Ví dụ thống kê lỗi theo từng cạnh

Đếm lỗi yêu cầu theo client/server:

```promql
sum by (client, server) (
  rate(traces_service_graph_request_failed_total[5m])
)
```

Tỷ lệ lỗi % trên tập yêu cầu cùng định nghĩa:

```promql
100 *
sum by (client, server) (
  rate(traces_service_graph_request_failed_total[5m])
)
/
sum by (client, server) (
  rate(traces_service_graph_request_total[5m])
)
```

Điều kiện đúng:

1. Cùng cửa sổ và cùng population.
2. Nhãn ghép `client/server` có cùng ý nghĩa, không đổi tên giữa các phía.
3. Lỗi được xác định theo chính sách instrumentation/metrics generator.
4. Mẫu số có dữ liệu và khác 0.
5. Coverage và sampling không khiến hai metric có quy mô sai khác không tương thích.

Nếu metric failed vắng mặt, query có thể trả **không có series** chứ không tự là **0%**. Nếu cần quy tắc thay vắng mặt bằng 0, phải xác minh có request tổng hợp còn được quan sát và instrumentation bảo đảm không có lỗi trong mẫu thực; không tự lấp 0 chỉ để node xanh.

### 5.4. Ví dụ latency và vấn đề cửa sổ tính

Với histogram classic server duration đã được tạo và có series bucket phù hợp:

```promql
histogram_quantile(
  0.95,
  sum by (client, server, le) (
    rate(traces_service_graph_request_server_seconds_bucket[5m])
  )
)
```

Kết quả có đơn vị **giây** nếu metric theo convention `_seconds`. Đây là **p95 ước lượng trên dữ liệu spans đã được pipeline sử dụng** trong cửa sổ, không nhất thiết là p95 của **toàn bộ request production** nếu tracing sampling làm mất một phần luồng hoặc metrics generator chưa bao phủ đầy đủ.

Không cộng các giá trị p95 của nhiều cạnh để suy ra end-to-end p95 của request; phân vị của các tập khác nhau **không cộng tuyến tính** và còn phụ thuộc luồng request thực.

## 6. Traces cung cấp bằng chứng gì cho một cạnh?

Một quan hệ client→server trong service graph thường được nhận diện khi có **client span và server span** phù hợp quan hệ của một request. Với messaging, có thể là **producer/consumer**; với database, bộ phát metrics có thể tạo một **dependency node** dựa trên client span và các thuộc tính database.

### 6.1. Ví dụ trace quan sát được

```text
Trace ID: 9b08a82b7b754b1dbdd0c19ff1d04af2
checkout /confirm       0 ms ─────────────────── 420 ms
  payment authorize    20 ms ────────────── 260 ms
    postgres query     50 ms ─── 94 ms
  inventory reserve   270 ms ───── 350 ms
```

Nếu span attributes và quan hệ cha–con xác nhận:

- `checkout → payment`: một request đã quan sát.
- `payment → postgres`: một dependency quan sát, có thể được biểu diễn như database/virtual node tùy pipeline.
- `checkout → inventory`: một nhánh quan sát trong trace.

Nhưng **không được vẽ cạnh `checkout → postgres`** chỉ vì `postgres` nằm trong cùng trace. Quan hệ gián tiếp không tự là **cuộc gọi trực tiếp**. Cũng không được vẽ `inventory → postgres` nếu trace này không có bằng chứng cho kết nối đó.

### 6.2. Trace đơn lẻ không chứng minh “mọi đường gọi”

Một trace chứng minh **một đường thực thi đã được ghi nhận**, không phải toàn bộ topology. Một đường gọi hiếm có thể không xuất hiện trong 30 phút truy vấn hoặc bị sampling loại bỏ. Bởi vậy:

- Nếu cần phát hiện **một đường gọi có thật**, trace liên quan là bằng chứng tốt.
- Nếu cần xác định **lưu lượng trung bình**, dùng metric tổng hợp có giải thích sampling.
- Nếu cần quyết định một dependency **không còn tồn tại**, cần dữ liệu đầy đủ hơn: instrumentation coverage, khoảng quan sát đủ dài, config/ownership và bằng chứng từ các nguồn độc lập.

### 6.3. Virtual nodes không phải dịch vụ được xác nhận như node thường

Tempo service graph có thể sinh **virtual nodes** để biểu diễn phía giao tiếp bên ngoài hoặc chưa instrument, chẳng hạn một client bên ngoài, database hoặc downstream không có server span.

Một virtual node có thể rất hữu ích, nhưng tên và vị trí của nó thường phụ thuộc **peer attributes và quy tắc suy ra của processor**. Nên hiển thị/ghi chú khác node service đã instrument đầy đủ. Không tự coi virtual node là một microservice do nhóm sở hữu hoặc xác nhận dependency chính xác chỉ từ tên suy ra.

## 7. Sampling, instrumentation và độ phủ làm biến dạng topology như thế nào?

Sơ đồ service graph là một **ảnh quan sát**, nên chất lượng của nó phụ thuộc cách telemetry được tạo và thu thập.

| Vấn đề | Tác động lên đồ thị | Bước xác minh |
|---|---|---|
| **Head/tail sampling** | Bỏ bớt traces và có thể bỏ các edges hiếm | Kiểm tra sampling policy, vị trí sampler, khả năng scale counts |
| **Thiếu client/server spans** | Không ghép được một cặp trực tiếp, sinh virtual node hoặc mất cạnh | Kiểm tra instrumentation, span kind, parent IDs |
| **Service name không nhất quán** | Một service thành hai nodes hoặc bị nối nhầm | So `service.name`, environment, namespace |
| **Collector/metrics generator lỗi** | Cả graph trống hoặc thiếu nhiều cạnh | Kiểm tra ingestion, queue, generator, remote write |
| **Chỉ đo một phần request** | Request rate/error rate không đại diện toàn hệ thống | So với Prometheus application counters |
| **Lọc tenant/environment** | Cạnh chỉ hiện một phần quần thể | Xác nhận data source, tổ chức, tenant và variables |
| **Time range ngắn** | Không thấy đường gọi ít xảy ra | Thử khoảng quan sát lớn hơn và kiểm tra retention |
| **Cardinality limit** | Series có thể bị giới hạn/drop; graph thiếu dịch vụ | Kiểm tra metrics generator limits và tình trạng scrape |
| **Aggregation quá mức** | Hợp nhất cạnh khác giao thức hoặc khác cluster | Giữ các nhãn định danh cần thiết |
| **Transformations/Top N** | Ẩn node/edge mặc dù backend có quan sát | Inspect Data trước/sau transform, kiểm tra limit |

### 7.1. Vì sao sample count không tự là số request thật?

Giả sử ứng dụng có 100.000 requests nhưng pipeline chỉ lưu khoảng 10% traces. Nếu service graph metrics được sinh **sau khi sample**, một counter đếm khoảng 10.000 yêu cầu đã quan sát không thể tự gọi là **100.000 requests thực**.

Một số triển khai hỗ trợ cơ chế điều chỉnh theo sampling rate/attribute. Tuy nhiên phải chứng minh:

- Sampling rate được gắn chính xác cho từng trace/span liên quan.
- Processor thực sự cấu hình dùng tỷ lệ đó.
- Cách scale counts không phá tính chính xác của error/duration distribution khi sampling không đồng nhất.
- Phần số liệu sau scale được đối chiếu với nguồn độc lập, ví dụ application HTTP counters.

**Độ phủ của graph** cũng không đồng nghĩa độ phủ của trace IDs được tìm thấy bằng cách search thủ công: một pipeline có thể tạo metrics ở vị trí khác với nơi sampling lưu trữ traces.

### 7.2. Đối chiếu với application metrics

Ví dụ app Prometheus counter `http_server_requests_total` cho thấy:

```promql
sum by (service) (
  rate(http_server_requests_total{service="payment"}[5m])
)
```

Service graph metrics lại hiển thị một số request/giây cho cạnh `checkout → payment`:

```promql
sum(
  rate(traces_service_graph_request_total{
    client="checkout",
    server="payment"
  }[5m])
)
```

Hai số **không nhất thiết phải bằng nhau**:

- Application metric có thể đếm inbound requests từ **nhiều callers**, không chỉ checkout.
- Có retry, fan-out, async messaging hoặc client/server instrumentation khác nhau.
- Sampling và vị trí sinh metrics khác nhau.
- Scope, time window, labels, tenant hoặc loại request được đếm khác nhau.

Nếu muốn dùng chúng kiểm tra coverage, phải **chuẩn hóa định nghĩa và phạm vi** trước. Chênh lệch là tín hiệu để điều tra, không tự chứng minh một query sai.

## 8. Prometheus và Loki cũng có thể là bằng chứng quan hệ — nếu metric/event thực sự mã hóa quan hệ

Không phải mọi sơ đồ phải sinh từ Tempo. Một hệ thống có instrumentation ứng dụng ghi rõ **caller/callee** trong metrics cũng có thể tạo quan hệ quan sát được.

### 8.1. Ví dụ metric outbound requests đã có caller/callee

Giả sử hệ thống thực sự phát counter `outbound_requests_total` với labels `caller`, `callee` và `environment`:

```promql
sum by (caller, callee) (
  rate(outbound_requests_total{
    environment="production"
  }[5m])
)
```

Khi tên metric và labels đã được kiểm chứng, kết quả này có thể trả tốc độ yêu cầu outbound cho từng cặp. Nhưng vẫn phải xác nhận:

- Metric đếm **lần gọi được thực hiện** hay chỉ một ý định/retry scheduled?
- Các cặp có được chuẩn hóa theo tên dịch vụ không?
- Một request có thể được đếm nhiều lần bởi sidecar/client/collector không?
- Có đường gọi không được instrument không?
- `callee` là service đích, route, endpoint hay hostname?
- Ngữ nghĩa có khác HTTP calls và asynchronous messages không?

**Không suy ra caller/callee từ metric chỉ có `service` và `status`**. Một counter inbound requests theo service không tự mô tả dịch vụ nào đã gọi đến.

### 8.2. Log event có cấu trúc khác log message tự do

Một log như:

```json
{
  "event": "outbound_request_completed",
  "source_service": "checkout",
  "target_service": "payment",
  "protocol": "http",
  "request_id": "req-42",
  "status_code": 200,
  "event_time": "2026-12-08T03:10:00Z"
}
```

có thể cung cấp bằng chứng cho một edge nếu event đúng nghĩa và pipeline đủ tin cậy. Loki có thể tìm/parse những log này, ví dụ:

```logql
{service_name="checkout"} | json | event="outbound_request_completed"
```

Tuy nhiên query này **trả log events**, chưa tự biến thành data frame `id/source/target` hoặc thống kê request/giây. Muốn dựng graph cần pipeline/transformations/backends tổng hợp hợp lệ.

Cũng cần chú ý:

- Một request có nhiều retries tạo nhiều outbound events. Đếm events ≠ số logical user requests.
- Log bị ghi lặp có thể nhân số edges/volume.
- Field `target_service` do ứng dụng ghi có thể là tên alias hoặc endpoint.
- Log đến muộn hoặc bị drop làm thiếu coverage.
- Một chuỗi text `"calling payment"` trong log thông thường **chưa phải hợp đồng dữ liệu quan hệ**.

**Không nên regex toàn bộ log văn bản để “tự khám phá topology”** mà không có kiểm chứng, vì kết quả có thể lẫn log debug, cấu hình, ví dụ và ngoại lệ.

## 9. Canvas khác Node graph: sơ đồ khai báo và sơ đồ quan sát

Grafana **Canvas** cho phép thiết kế bố cục các thành phần trực quan linh hoạt, có thể gắn giá trị dữ liệu, liên kết hoặc phần tử đồ họa tùy khả năng phiên bản. Điều này hữu ích cho **sơ đồ vận hành theo bố cục cố định** nhưng không mặc định có engine khám phá quan hệ runtime.

### 9.1. Ranh giới ý nghĩa

| Cách trình bày | Điểm mạnh | Rủi ro |
|---|---|---|
| **Canvas vẽ tay** | Bố cục kiến trúc rõ, phù hợp câu chuyện sở hữu hệ thống | Dễ bị hiểu nhầm là mọi kết nối đã được quan sát trong thời gian thực |
| **Node graph từ dữ liệu** | Nodes/edges có thể sinh từ tập quan hệ quan sát | Tập edges thiếu nếu telemetry thiếu hoặc query lọc sai |
| **Tempo Service Graph** | Liên kết traces với metrics RED và các quan hệ phát hiện được | Phụ thuộc metrics generator/Alloy, sampling, instrumentation |
| **Sơ đồ hybrid** | Đặt expected architecture cạnh observed topology để so | Phải phân biệt trực quan nguồn và độ chắc chắn |

Một canvas thủ công có thể hợp lý nếu tiêu đề ghi **“Kiến trúc khai báo của checkout — bản thiết kế được duyệt”**. Nó trở nên sai khi tiêu đề ghi **“Các request đang chạy giữa các dịch vụ”** nhưng không có edge quan sát nào.

### 9.2. Cách dùng hybrid mà không đánh tráo bằng chứng

Nếu có nhu cầu overlay các cạnh **declared** và **observed**:

- Dùng **hai panel riêng** hoặc **hai kiểu đường được giải thích rõ** như declared nét đứt, observed nét liền nếu visualization hỗ trợ.
- Gắn nhãn nguồn: inventory/config hay telemetry.
- Có trạng thái **unverified/unknown** cho quan hệ chưa kiểm chứng.
- Chọn time range của lớp observed; không áp khái niệm “Last 30 minutes” lên lớp declared không có thời gian đó.
- Ghi timestamp và owner của bản kiến trúc khai báo.

Đừng sử dụng màu xanh cho cạnh khai báo để hàm ý một request đã chạy thành công. Màu phải có quy tắc rõ, không chỉ trang trí.

## 10. Quy trình xác minh từng cạnh từ sơ đồ về nguồn dữ liệu

Một dashboard điều tra sự cố tốt phải trả lời được: **“Tôi bấm vào cạnh này thì thấy bằng chứng nào?”**

### Bước 1 — Cố định ngữ cảnh

Ghi lại:

- Dashboard/panel, data source UIDs và tenant.
- Thời gian **tuyệt đối** hoặc khoảng tương đối, timezone.
- Variables: `environment`, `cluster`, `namespace`, `service`.
- Độ phân giải query, cửa sổ `rate()` và các giới hạn.
- Phiên bản triển khai và nguồn metrics generator nếu biết.

Nếu một người xem graph trong production còn người khác mở Explore ở staging, hai kết quả không thể coi là kiểm chứng lẫn nhau.

### Bước 2 — Chọn một cạnh quan trọng và đọc nhãn

Ví dụ edge `checkout → payment`, label “12,4 req/s”. Xác nhận:

1. Mũi tên là **caller/client → callee/server**, không phải ngược lại.
2. Con số 12,4 có đơn vị **requests/s**, không phải log lines/s hoặc tổng requests.
3. Cửa sổ tính là 5 phút hay cả khoảng dashboard?
4. Edge có gộp nhiều `connection_type` hoặc nhiều tenants không?
5. Node `payment` có phải tên chuẩn và có thực sự tồn tại ở phạm vi được chọn không?

### Bước 3 — Kiểm tra query dữ liệu trong Explore

Nếu edge đến từ Tempo service graph metrics, dùng Prometheus data source đã liên kết:

```promql
sum(
  rate(traces_service_graph_request_total{
    client="checkout",
    server="payment"
  }[5m])
)
```

Đối chiếu với số được hiển thị ở đúng mốc/cửa sổ, lưu ý differences do Step, reduction và filters. Nếu edge được sinh từ metric khác, phải dùng **query nguồn thực** của chính panel đó, không mặc định tất cả edges đều đến từ Tempo.

### Bước 4 — Xác minh trace khi có thể

Trong Explore/Tempo, tìm traces phù hợp với service và khoảng thời gian. Mở trace có:

- Hai services liên quan.
- Client/server spans và quan hệ parent-child hợp lệ.
- Timestamp đúng khung sự cố.
- Các attributes (nếu có) giúp xác nhận protocol hoặc downstream dependency.

**Một trace phù hợp chứng minh một lần quan sát**, không tự chứng minh request rate. Một trace không tìm thấy có thể do retention hoặc sampling, không tự làm mất hiệu lực của metrics đã tạo ở pipeline khác.

### Bước 5 — Xem logs cùng khoảng

Trong Loki, tìm logs service/client/server cùng thời điểm. Kiểm tra request ID/trace ID nếu ứng dụng đã ghi correlation fields. Logs hỗ trợ giải thích lỗi nhưng không phải mọi log `timeout` đều chứng minh hướng gọi đã vẽ.

### Bước 6 — Kiểm tra data frame và transformations

Ở panel, mở **Inspect → Data** và ghi:

- Các frame và fields `id/source/target`.
- Dữ liệu nodes, cạnh nào bị thiếu endpoint.
- Query nào tạo edge và nguồn stats.
- Các transformations như Join/Filter/Group/Limit đã làm mất hoặc nhân bản edges chưa.
- Có trường rỗng/null/zero bị map thành màu “healthy” không?

Trong **Query inspector**, xem query thực, interval, variables và lỗi backend. Nếu nội dung graph khác với query nguồn, khoanh vùng tại data source plugin hoặc transformation.

### Bước 7 — Ghi kết quả xác minh

Mỗi edge được kiểm tra nên có **biên bản ngắn**:

| Field | Ví dụ |
|---|---|
| Edge ID | `checkout-payment-http` |
| Source → Target | `checkout → payment` |
| Trạng thái bằng chứng | Observed / Declared-only / Inferred / Unverified |
| Khoảng thời gian | `2026-12-08 03:00–03:30 UTC` |
| Nguồn và query | Prometheus `traces_service_graph_request_total` |
| Đơn vị | Requests/s, window 5m |
| Trace/log xác nhận | ID hoặc link có quyền truy cập, nếu có |
| Hạn chế | Sampling, thiếu instrumentation, virtual node |
| Kết luận | “Đã quan sát requests từ checkout tới payment trong khoảng này” |
| Điều chưa thể kết luận | “Không biết có đủ toàn bộ requests và phụ thuộc hay không” |

Không bắt buộc người trực lập bảng thủ công cho mọi cạnh lúc mỗi lần refresh. Nhưng **ít nhất các cạnh quan trọng và quy tắc sinh toàn bộ graph phải có khả năng audit**.

## 11. Các bẫy thường làm sơ đồ trông đúng nhưng sai ý nghĩa

### 11.1. Đường gián tiếp bị vẽ thành cuộc gọi trực tiếp

Trace có `checkout → payment → database`. Nếu query dùng chung trace ID để nối mọi cặp service xuất hiện trong trace, sẽ sinh **cạnh giả `checkout → database`**. Phải xác nhận **span relationship hoặc metric đã định nghĩa cạnh**.

### 11.2. Đổi hướng mũi tên

Một số metrics có nhãn `client/server`, nhưng khi chuyển thành `source/target` người viết transformation có thể đảo hai field. Kiểm tra một trace có known caller và callee, không chỉ dựa vào vị trí trên đồ thị.

### 11.3. Gộp service across environments

`checkout` tại production và `checkout` tại staging cùng tên. Nếu query chỉ `sum by (client, server)` và data source chứa cả hai môi trường, volume có thể bị cộng chung. Cần giữ nhãn môi trường hoặc giới hạn tenant/cluster ngay từ query.

### 11.4. Biến mất do zero traffic hoặc giới hạn cửa sổ

Một dependency có thể chỉ được dùng khi chạy batch vào ban đêm. Trong “Last 15 minutes” không thấy edge; đó là **không quan sát thấy trong cửa sổ**, không phải đã xóa dependency khỏi kiến trúc.

Nếu chính sách lấy Top N dựa trên traffic, cạnh rất ít request có thể bị ẩn. Dashboard cần ghi rõ **“chỉ hiển thị Top N theo lưu lượng”**, có đường mở danh sách đầy đủ khi cần.

### 11.5. Màu đỏ/xanh bị diễn giải quá mức

Node được tô xanh theo **tỷ lệ thành công của các request đã sample** không chứng minh toàn bộ service khỏe. Một node đỏ có thể do một lỗi đã được ghi nhận, nhưng cần biết ngưỡng, mẫu số, cửa sổ và dữ liệu có đầy đủ không.

**Màu threshold trên graph không tự tạo Alerting rule**. Với cảnh báo on-call, cấu hình alert độc lập theo SLI/SLO và policy No Data/Error.

### 11.6. Layout bị hiểu thành cấu trúc mạng vật lý

Khoảng cách pixel giữa hai node, hướng trên/trái hoặc đường cong trên Node graph thường là **bố cục trực quan do thuật toán hoặc UI quyết định**. Không nên đọc nó thành:

- Khoảng cách vật lý giữa máy chủ.
- Network hops.
- Thứ tự ưu tiên.
- Latency cao/thấp nếu chưa gắn metric và legend.
- Vị trí zone/region.

Nếu có ý định biểu diễn kiến trúc vật lý, cần một dataset phù hợp và chú thích riêng.

### 11.7. So hai time ranges mà không giữ cùng quy tắc sinh graph

Graph trước deploy và graph sau deploy có thể khác chỉ vì:

- Sampling rate đổi.
- Tempo metrics generator mới được bật.
- Service name đổi.
- Time range hoặc volume khác.
- Query dùng filters mới.
- Một bên nằm ngoài retention.
- Edge cutoff/threshold khác.

Khi so topology qua thời gian, ghi **định nghĩa nguồn và độ phủ ở cả hai phía**, không tự kết luận edge mới xuất hiện do thay đổi code nếu nó có thể do thay đổi quan sát.

## 12. Tình huống điều tra: “Checkout gọi thẳng Database” có đúng không?

Một dashboard Node graph cho thấy:

```text
checkout ────────────────> postgres
   |
   └──────> payment ─────> postgres
```

Theo tài liệu kiến trúc, chỉ `payment` được phép truy cập `postgres`. On-call nghi có **đường truy cập trái kiến trúc** từ `checkout`.

### 12.1. Không nên kết luận ngay

Có thể:

1. Có **cuộc gọi thật** trực tiếp từ checkout đến database, cần điều tra.
2. Query graph đã sinh cạnh giả do nối mọi service trong một trace.
3. Cùng tên database xuất hiện ở hai cluster/tenant khác nhau.
4. Graph đang gộp nhiều môi trường.
5. Một virtual database node được suy ra từ client span khác với dịch vụ thực.
6. Edge bị đảo hướng hoặc biến đổi sai fields.
7. Một log configuration cũ bị parse thành quan hệ runtime.

### 12.2. Quy trình kiểm tra

1. Cố định time range và environment của graph.
2. Mở **Inspect → Data** tìm edge `checkout → postgres` và ID/provenance.
3. Xem Query inspector để biết edge từ service graph metrics hay dữ liệu tự xây.
4. Nếu edge từ Tempo, tìm traces/client database spans có source thật là checkout và xác nhận các thuộc tính database/service.
5. Kiểm tra metrics của edge:

   ```promql
   sum(
     rate(traces_service_graph_request_total{
       client="checkout",
       server="postgres"
     }[5m])
   )
   ```

   Query chỉ có ý nghĩa nếu metric và nhãn `server="postgres"` thực sự tồn tại trong pipeline. Node virtual có thể dùng tên khác; cần tra labels thật trước.
6. Đối chiếu logs egress/network events nếu tổ chức đã thu thập và có quyền.
7. Phân loại kết quả: **Observed direct**, **Declared-only**, **Virtual/heuristic**, **Query artifact** hoặc **Insufficient evidence**.

### 12.3. Kết luận mẫu có căn cứ

> “Trong khoảng 03:00–03:30 UTC, Service Graph cho thấy cạnh checkout → postgres. Query nguồn xác nhận metric có nhãn client=checkout/server=postgres. Tuy nhiên, chưa xác minh được client database span trong trace hoặc tên của virtual node. Vì vậy hiện có **quan sát từ metrics generator nhưng chưa đủ bằng chứng khẳng định checkout truy cập trực tiếp database production**. Cần kiểm tra span attributes và nhãn môi trường.”

Nếu tìm thấy một trace client database span hợp lệ từ checkout và cùng môi trường, kết luận có thể cập nhật thành **“đã quan sát ít nhất một direct database call”**; vẫn không tự suy ra tất cả requests đi theo đường đó.

## 13. Chọn visualization và cách trình bày provenance

| Nhu cầu | Cách tiếp cận phù hợp | Nhãn trung thực |
|---|---|---|
| Xem quan hệ calls quan sát theo traces | Tempo Service Graph hoặc Node graph từ service-graph metrics | “Observed calls, from traces, [time range]” |
| Sơ đồ kiến trúc được phê duyệt | Canvas/diagram với metadata owner/version | “Declared architecture — reviewed date” |
| So quan hệ khai báo với quan hệ quan sát | Hai panel hoặc overlay có legend phân biệt | “Declared vs observed; coverage may be incomplete” |
| Điều tra một request cụ thể | Tempo Trace view | “Trace of request [trace ID]” |
| Xem lưu lượng/error/p95 theo từng dependency | Table/Time series kèm service graph | “RED metrics per client/server pair” |
| Kiểm toán edges hiếm hoặc Top N bị ẩn | Table với cột source/target/count/coverage | “Full list under query scope” |
| Tìm thời điểm dependency bắt đầu lỗi | Time series theo cặp service | “Error ratio on observed edge over time” |

Graph và Table bổ trợ nhau: graph giúp phát hiện cấu trúc, Table giúp **đọc chính xác từng cạnh, filter và đơn vị**; trace cung cấp bằng chứng của đường thực thi cụ thể.

### 13.1. Đặt tiêu đề và chú thích đủ rõ

Một panel nên nêu:

- **Observed / Declared / Inferred**.
- Nguồn: Tempo service graph metrics, Prometheus application metrics, structured events hoặc inventory.
- Time range: động theo dashboard hoặc một cửa sổ riêng.
- Ý nghĩa edge: HTTP calls, messaging, database dependencies.
- Điều kiện lọc: environment, cluster, tenant, service.
- Hạn chế: sampling, incomplete instrumentation, Top N, virtual nodes.

Ví dụ:

**“Observed service requests · production · 30 phút gần nhất · Tempo metrics generator · có thể thiếu cạnh do sampling”**

Dùng description/tooltip hoặc panel liên quan để giữ chú thích rõ mà không làm tiêu đề quá dài.

### 13.2. Data links cho từng node/edge

Nếu visualization hỗ trợ data links hoặc context menu với các field liên quan, có thể thiết kế drill-down:

1. Edge `checkout → payment` → **Explore Prometheus** query rate/errors cho chính cặp client/server.
2. Từ hai node → **Loki logs** cùng service, environment, khoảng thời gian.
3. Từ logs có `trace_id` hoặc từ Tempo Service Graph → **trace search/trace view**.
4. Từ trace → quay lại service metrics trong cùng time context.

Điều kiện:

- Truyền đúng giá trị **client/server** và **environment**, không dựa vào tên hiển thị đã đổi.
- Quyền Grafana và backend cho phép mở liên kết.
- Tenant/data source UID hợp lệ trong môi trường.
- Không đưa API token, secrets, request payload nhạy cảm vào URL hoặc metadata của node.
- Link không được chứng minh edge chỉ vì mở được một dashboard; bản thân destination phải cho phép kiểm tra dữ liệu.

## 14. Checklist kiểm tra một Service Graph bị thiếu hoặc sai

| Triệu chứng | Nguyên nhân có thể | Việc xác minh |
|---|---|---|
| Graph hoàn toàn trống | Chưa bật service graphs, thiếu linked Prometheus, sai tenant, không có traces | Kiểm tra metrics generator/Alloy, data source liên kết, sample metric trong Explore |
| Có traces nhưng không có edges | Thiếu client/server span pairs hoặc metrics generator chưa sinh metrics | Kiểm tra span kinds, parent links và remote write |
| Có một số nodes nhưng mất service quan trọng | Sampling, instrumentation, time range, filter, high cardinality | So telemetry coverage và metric theo service |
| Tên node không giống inventory | `service.name` sai, virtual node hoặc tên không được chuẩn hóa | Đối chiếu resource/peer attributes |
| Cạnh sai hướng | Source/target mapping bị đảo hoặc producer/consumer bị hiểu nhầm | So một trace đã biết caller/callee |
| Cạnh bất ngờ | Gộp environments, heuristic, virtual node hoặc query join sai | Inspect fields, query labels, trace proof |
| Volume edge thấp hơn application RPS | Sampling hoặc khác population/cadence | Đối chiếu sampling, source metric và filters |
| Node/edge báo 0% lỗi khi thiếu dữ liệu | Fill zero, vắng series hoặc mẫu số rỗng | Xem raw frames và biểu thức ratio |
| Graph trông khác sau refresh | Khung thời gian trượt, các edges hiếm không còn mẫu | Cố định absolute range và so query |
| Tooltip/edge stat không khớp | Reductions/units khác, nhiều frames hoặc transformations | So query trực tiếp và Inspect → Data |
| Graph chậm/khó đọc | Quá nhiều nodes/edges, high cardinality, không lọc | Thu hẹp scope, xem Table, giảm nhãn không thiết yếu |
| Graph đúng nhưng Service Graph table trống | Span metrics riêng chưa được sinh, dù service graph metrics có | Kiểm tra metric `traces_spanmetrics_*` và cấu hình span metrics |

Trong hệ sinh thái Grafana mới, phần **Service Graph view** có thể dùng **span metrics** riêng để tạo bảng thống kê bên cạnh node graph. Do vậy, **node graph hiển thị được nhưng bảng chi tiết trống** không nhất thiết là lỗi của dữ liệu edge; cần kiểm tra đúng nhóm metrics tương ứng.

## 15. Bảo mật, ownership và provisioning

Một sơ đồ topology có thể làm lộ **tên dịch vụ, đường phụ thuộc, database, cluster, tài nguyên nội bộ và cấu trúc hạ tầng**. Vì vậy việc đưa graph vào dashboard cần tuân thủ chính sách truy cập giống các panel metrics/logs/traces khác.

| Lớp | Kiểm tra bắt buộc |
|---|---|
| **Dashboard/folder** | Quyền Viewer/Editor/Admin hoặc RBAC cụ thể phù hợp |
| **Data source** | Quyền query Tempo, Prometheus, Loki và tenant liên quan |
| **Metrics generator/collector** | Chỉ các thành phần được phép mới sửa cấu hình sampling, labels, processors và remote write |
| **Node/edge metadata** | Không chứa secrets, token, request body hoặc thông tin nhạy cảm không cần thiết |
| **Data links** | Link không bỏ qua quyền của nguồn đích; không đặt credential trong query/URL |
| **Provisioning/GitOps** | Query, transformations, source/target mapping, UID, field options và panel links có trong cấu hình được quản lý |
| **Owner** | Có người chịu trách nhiệm định nghĩa “edge”, xử lý virtual nodes và coverage |

Khi dashboard được provision từ Git, chỉnh sửa thủ công trên UI có thể bị ghi đè. Cần kiểm tra **nguồn cấu hình chính**, review các thay đổi và readback trên instance đích. Nếu không có quyền bật metrics generator, đừng tự tạo edges “thay thế” không có chứng cứ; nên ghi **blocker về dữ liệu** và phối hợp với người quản lý telemetry.

### 15.1. Kiểm soát cardinality mà không che sai sự thật

Service graph metrics có thể tăng cardinality khi thêm các nhãn biến thiên rất cao như request ID, pod UID hoặc endpoint thô. Cần giới hạn dimensions theo khả năng backend và nhu cầu điều tra.

Nhưng khi giảm nhãn:

- Không loại environment/cluster nếu điều đó làm gộp hai service khác nhau.
- Không dùng tên service hiển thị đã normalize làm ID nếu có nguy cơ collision.
- Không ẩn edges hiếm mà vẫn ghi “toàn bộ dependencies”.
- Chọn aggregation giữ đúng **cấp độ đối tượng** và **relation type**.

Giải pháp thường là **một graph cấp service rõ ràng**, Table/drill-down cấp instance và bộ lọc có kiểm soát — thay vì cố vẽ mọi pod cùng lúc.

## 16. Bài thực hành: xác minh một service graph dựa trên telemetry

### Điều kiện

Có Grafana và quyền xem Explore. Phần service graph dùng Tempo, metrics generator/Alloy và Prometheus-compatible backend **nếu môi trường đã có**; nếu chưa, người học vẫn có thể làm phần kiểm tra với một bảng edges mẫu được gắn nhãn “minh họa”, nhưng **không được gọi đó là topology đã quan sát trong production**. Không yêu cầu chỉnh sửa collector/rules của production trong bài lab.

### Phần A — Kiểm tra nguồn metric

1. Mở **Explore → Prometheus**.
2. Kiểm tra metric `traces_service_graph_request_total` có mặt không:

   ```promql
   traces_service_graph_request_total
   ```

3. Nếu có, liệt kê nhãn `client`, `server` và `connection_type` thực tế.
4. Chạy query `sum by (client,server)(rate(traces_service_graph_request_total[5m]))` và chọn cặp có dữ liệu dương, ghi time range và đơn vị.
5. Chạy query failed rate hoặc latency nếu metrics tương ứng có sẵn; không thay metric vắng mặt bằng một con số giả.
6. Nếu metric trống, ghi **“chưa xác minh được service graph metrics”** và danh sách điều kiện cần kiểm tra. Không gọi hệ thống “không có edges”.

### Phần B — Kiểm tra Service Graph view

1. Mở Explore, chọn **Tempo**, tìm chế độ **Service Graph** nếu phiên bản và data source hỗ trợ.
2. Xác nhận Tempo data source đã liên kết với Prometheus backend có metrics generator output.
3. Chọn khoảng thời gian vừa kiểm tra ở phần A; đối chiếu nodes/edges với các cặp `client/server`.
4. Mở một node/edge có dữ liệu, kiểm tra rate/error/duration và legend.
5. Nếu hỗ trợ, mở một trace liên quan và xác nhận client/server span relationship.
6. Ghi những edges có metrics nhưng chưa có trace tìm thấy, cùng lý do có thể: sampling, retention, filters.
7. Kiểm tra một virtual node nếu có và giải thích vì sao không được đồng nhất với một service được instrument đầy đủ.

### Phần C — Kiểm tra Node graph data frames

1. Trong môi trường thử, chuẩn bị bảng `edges` gồm `id`, `source`, `target` từ **nguồn quan sát hợp lệ hoặc dữ liệu minh họa gắn nhãn rõ**.
2. Nếu cần, chuẩn bị frame `nodes` với ID/tên thống nhất; kiểm tra từng edge tham chiếu đúng node IDs.
3. Chọn Node graph, quan sát hướng và số edges.
4. Dùng **Inspect → Data** để phát hiện cạnh trùng, ID thiếu, fields sai kiểu hoặc transformations làm mất edges.
5. Thử tạo bản sao query bị đảo source/target trong **dashboard lab**, quan sát đồ thị sai và sửa lại sau khi đối chiếu bằng chứng.
6. Thêm mô tả về provenance, scope và sampling; không đặt tên “Kiến trúc chuẩn” cho dữ liệu minh họa.
7. Dùng Table kèm cột `source,target,rate,evidence` để kiểm tra thủ công.

### Phần D — So observed với declared

1. Lập một danh sách **declared dependencies** từ tình huống lab được cung cấp trong bài, không tự đọc thêm file dự án khác.
2. Lập danh sách **observed edges** từ metrics/traces có thật trong lab nếu có.
3. Phân loại:

   | Edge | Declared? | Observed trong cửa sổ? | Kết luận |
   |---|---|---|---|
   | `checkout → payment` | Có | Có | Có bằng chứng quan sát |
   | `checkout → inventory` | Có | Chưa thấy | **Unverified**, không xóa khỏi kiến trúc |
   | `checkout → postgres` | Không | Có từ metric, chưa xác minh span | Cần kiểm tra direct call/virtual/query |
   | `payment → postgres` | Có | Có | Có bằng chứng nhưng vẫn kiểm tra cấp môi trường |

4. Với cạnh lệch giữa declared/observed, ghi **giả thuyết**, query kiểm tra và kết quả thay vì vẽ lại bằng trực giác.
5. Kiểm tra trường hợp **Last 15 minutes** so với **Last 24 hours**: edges ít xảy ra có thể chỉ có ở khoảng dài.

### Phần E — Kiểm tra bàn giao

1. Đặt title mô tả **Observed/Declared** và time range.
2. Hiển thị hướng gọi và units, giải thích cách tính error ratio nếu có.
3. Tạo data link/drill-down tới Explore hoặc Table/trace theo khả năng phiên bản.
4. Mở bằng tài khoản có quyền xem phù hợp; kiểm tra các links tới Prometheus/Loki/Tempo.
5. Save dashboard, reload và xác minh query, transformations, mapping, data source UID.
6. Nếu dashboard quản lý bằng provisioning, kiểm chứng bản đã deploy phản ánh đúng nguồn cấu hình.

### Phiếu nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Phân biệt được declared, observed và inferred; biết trường hợp “chưa xác minh” |
| **AC-02** | Mô tả được node/edge identity, hướng gọi, time range, unit và provenance |
| **AC-03** | Đọc được edges frame với `id/source/target` và kiểm tra được nguồn của edge |
| **AC-04** | Nếu có Tempo Service Graph, xác nhận metrics generator/Alloy và Prometheus data source liên kết |
| **AC-05** | Dùng query cụ thể kiểm tra ít nhất một cặp client/server hoặc báo đúng blocker dữ liệu |
| **AC-06** | Giải thích được sampling, instrumentation và virtual nodes làm graph thiếu/méo thế nào |
| **AC-07** | Không suy cạnh trực tiếp từ hai service cùng xuất hiện trong một trace |
| **AC-08** | Đối chiếu Inspect Data với graph, phát hiện một lỗi mapping/filter/transform trong lab |
| **AC-09** | Khi graph trống, không kết luận hệ thống không có dependencies |
| **AC-10** | Có đường drill-down để kiểm chứng, có notes về scope và sampling |
| **AC-11** | Dashboard sau Save/readback còn đúng UID, filters, data links và quyền truy cập |
| **AC-12** | Không dùng graph để khẳng định nguyên nhân sự cố chỉ từ màu hoặc layout |

## 17. Checklist trước khi công bố sơ đồ

- [ ] Tiêu đề phân biệt **observed topology** với **declared architecture**.
- [ ] Nodes có ID ổn định và cấp độ rõ: service, pod, database hay virtual node.
- [ ] Edges có ID, source, target và **định nghĩa relation** cụ thể.
- [ ] Mũi tên có **hướng đã kiểm chứng** từ dữ liệu, không dựa vào layout.
- [ ] Có **time range, environment, tenant/cluster, unit** và cửa sổ tính.
- [ ] Nếu là Service Graph, metrics generation thực sự được bật và được query từ đúng Prometheus data source.
- [ ] Sampling và instrumentation coverage đã được ghi rõ hoặc đánh dấu **chưa xác minh**.
- [ ] Không gộp nhiều loại kết nối hoặc môi trường nếu điều đó đổi ý nghĩa edge.
- [ ] Không dùng “vắng cạnh” làm chứng cứ quan hệ không tồn tại.
- [ ] Virtual nodes được phân biệt với services đã instrument.
- [ ] Tránh tạo cạnh trực tiếp từ quan hệ gián tiếp trong cùng trace.
- [ ] Đã kiểm tra **Top N, filters, thresholds, transformations** không che cạnh quan trọng.
- [ ] Edge stats có **đơn vị và nguồn rõ**, không nhầm samples/s với requests/s toàn hệ thống.
- [ ] Dùng **Explore, Query inspector và Inspect → Data** để đối chiếu ít nhất các edges quan trọng.
- [ ] Mỗi cạnh cần điều tra có khả năng mở **traces/logs/metrics tương ứng** khi quyền cho phép.
- [ ] Graph không làm lộ secrets hoặc cấu trúc nhạy cảm cho tài khoản không được phép.
- [ ] Cấu hình lưu/provisioning có review, owner và kiểm tra sau triển khai.

## 18. Câu hỏi tự kiểm tra

1. Một đường `checkout → payment` trong Service Graph chứng minh điều gì? Nó chưa chứng minh điều gì?
2. Vì sao một edge vắng mặt trong 15 phút không đủ để kết luận dependency đã bị xóa?
3. Cần ba field tối thiểu nào để đưa dữ liệu edges vào Grafana Node graph?
4. Tại sao phải phân biệt node service đã instrument với virtual node?
5. Tempo Service Graph được sinh từ traces theo pipeline nào và cần backend metrics gì?
6. Tại sao `traces_service_graph_request_total` có thể thấp hơn số requests từ application counter?
7. Nếu sampling chỉ còn 10% traces, có thể gọi counter service graph là toàn bộ request traffic không? Cần xác minh gì?
8. Vì sao cùng một trace có `checkout → payment → database` không đủ để vẽ `checkout → database`?
9. Khi thấy một edge có `client=checkout, server=payment`, bạn kiểm chứng chiều mũi tên thế nào?
10. Nếu node graph và table cạnh bên cho thống kê khác nhau, cần xem Query inspector và transformations nào?
11. Vì sao layout gần/xa của nodes không mô tả khoảng cách mạng vật lý?
12. Một query Loki chỉ chứa chuỗi `"calling payment"` có đủ chứng minh một dependency runtime không?
13. Điều gì xảy ra nếu query gộp nhãn production và staging?
14. Khi graph có nhiều hơn 100 edges, dùng Top N cần chú thích gì?
15. Khi nào nên dùng Canvas và đặt nhãn declared thay vì khẳng định observed?
16. Nếu một node đỏ, bạn cần những số liệu/cửa sổ/ngưỡng nào trước khi kết luận service lỗi?
17. Một sơ đồ có data links nhưng link mở dashboard khác có tự trở thành bằng chứng đúng không?
18. Vì sao việc lưu dashboard qua provisioning không tự sửa thiếu instrumentation trong backend?

## Ghi nhớ

**Sơ đồ trực quan không tạo ra sự thật mới.** Node graph chỉ hiển thị các nodes/edges mà data source cung cấp. Tempo Service Graph phụ thuộc pipeline tạo service graph metrics từ traces và có thể thiếu cạnh do sampling, instrumentation hoặc cấu hình. Canvas có thể minh họa kiến trúc khai báo nhưng không tự chứng minh lưu lượng thực đang đi qua các mũi tên.

Để sơ đồ đáng tin, cần giữ rõ **loại bằng chứng → thời gian và phạm vi → định nghĩa node/edge → nguồn query → coverage → kiểm tra từng cạnh**. Mỗi khi thiếu dữ liệu, hãy đánh dấu **chưa quan sát/chưa xác minh**, không tự vẽ cạnh dựa trên giả thuyết và cũng không xóa cạnh kiến trúc chỉ vì graph trống. Sơ đồ tốt giúp on-call phát hiện **quan hệ nào được quan sát, bằng dữ liệu nào và có thể kiểm chứng lại ở đâu**.

## Tài liệu tham khảo

- [Grafana Docs — Node graph panel](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/node-graph/): cấu trúc frames nodes/edges và các field bắt buộc.
- [Grafana Docs — Service Graph and Service Graph view](https://grafana.com/docs/grafana/latest/datasources/tempo/service-graph/): pipeline traces → metrics → đồ thị; cách truy vấn Service Graph.
- [Grafana Tempo Docs — Service graphs](https://grafana.com/docs/tempo/latest/metrics-from-traces/service_graphs/): nhãn client/server, metric, virtual nodes, sampling và cách nhận diện span-pairs.
- [Grafana Tempo Docs — Troubleshoot Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/troubleshooting/): chẩn đoán metrics generator, data source link và Service Graph table.
- [Grafana Tempo Docs — Choose where to generate metrics from traces](https://grafana.com/docs/tempo/latest/metrics-from-traces/where-to-generate-metrics/): giới hạn do sampling và vị trí tạo metrics.
