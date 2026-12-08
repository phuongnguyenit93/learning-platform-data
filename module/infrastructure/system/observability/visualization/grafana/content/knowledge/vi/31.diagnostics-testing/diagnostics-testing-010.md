# Kiểm tra bộ lọc, liên kết và bố cục dưới nhiều lựa chọn

Một dashboard Grafana có thể hiển thị đúng khi chỉ chọn một service nhưng sai khi chọn nhiều service, trả về dữ liệu rỗng khi chọn All, mở sai dashboard khi bấm liên kết, hoặc vỡ bố cục khi một biến tạo ra hàng chục panels. Những lỗi này thường không xuất hiện trong lần kiểm tra mặc định. Chúng chỉ lộ ra khi **kết hợp nhiều biến, nhiều giá trị, time range, liên kết và kích thước màn hình**.

Bài học thuộc chương **Chẩn đoán và kiểm thử** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Trọng tâm là xây dựng quy trình kiểm thử có thể lặp lại cho **bộ lọc, URL/dashboard/data links, repeated panels và bố cục dưới nhiều lựa chọn**.

> **Nguyên tắc:** Kiểm tra không chỉ từng biến riêng lẻ, mà cả cách các biến tương tác với nhau và ảnh hưởng tới query, link, quyền truy cập và bố cục. Một dashboard “đúng với lựa chọn mặc định” chưa đủ điều kiện phát hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xây dựng ma trận kiểm thử cho single-value, multi-value, All, empty và no-match.
2. Kiểm tra chained variables và thứ tự phụ thuộc giữa environment, region, cluster, namespace, pod và service.
3. Xác minh interpolation đúng với Prometheus/PromQL, Loki/LogQL, Tempo/TraceQL và SQL-like datasources.
4. Phát hiện lỗi do regex, quoting, custom All value, variable name và URL encoding.
5. Kiểm tra dashboard links, panel links và data links truyền đúng variables/time range.
6. Kiểm tra dashboard đích nhận đúng tên biến, giá trị và organization.
7. Xác minh các biến ẩn, biến không đồng bộ URL và biến có giá trị mặc định.
8. Kiểm thử repeated panels/rows/tabs khi chọn một, nhiều hoặc rất nhiều giá trị.
9. Kiểm tra Auto/Custom layout, Rows/Tabs, kích thước viewport và nhãn dài.
10. Kiểm tra panel khi không có dữ liệu, query lỗi, biến stale hoặc người dùng thiếu quyền.
11. Dùng Explore, Query Inspector, Inspect Data và browser DevTools để khoanh vùng.
12. Thiết kế kiểm thử pairwise và ưu tiên tổ hợp có rủi ro cao.
13. Tạo dữ liệu kiểm thử đại diện, tiêu chí expected result và bằng chứng regression.
14. Đánh giá dashboard dưới vai trò Viewer và các datasource/tenant khác nhau.

## 2. Phạm vi kiểm thử: bốn lớp phải cùng đúng

| Lớp | Điều cần xác minh | Ví dụ lỗi |
|---|---|---|
| **Bộ lọc/variables** | Giá trị chọn được nội suy đúng vào query | Multi-value được dùng với matcher exact `=` thay vì regex `=~` |
| **Dữ liệu/query** | Kết quả khớp scope service/environment/time | Chọn All nhưng vô tình match cả môi trường không được phép |
| **Liên kết/URL** | Giữ đúng biến, time range và đích đến | Dashboard đích dùng `cluster` nhưng link gửi `var-k8s_cluster` |
| **Bố cục/interaction** | Panels lặp, tiêu đề, table và nhóm hiển thị ổn định | Chọn 20 services làm 20 panels tràn ngang hoặc khó đọc |

Cần kiểm tra thêm các điều kiện xuyên suốt:
- **Quyền:** Viewer có thấy đúng dữ liệu và mở được đích không?
- **Datasource:** Prometheus, Loki và Tempo có cùng ý nghĩa cho các labels/attributes không?
- **Hiệu năng:** Một tổ hợp lựa chọn có làm variable query hoặc panel query bùng nổ không?
- **Bảo mật:** URL và data links có lộ thông tin không được phép không?
- **Khả năng tái lập:** Có thể mở lại cùng URL và tái hiện đúng lựa chọn/time range không?

### 2.1. Ví dụ dashboard quan sát ứng dụng

Giả sử dashboard có các variables:

| Variable | Ví dụ values | Phụ thuộc |
|---|---|---|
| `environment` | dev, staging, production | Không |
| `region` | ap-southeast-1, ap-northeast-1 | environment |
| `cluster` | prod-a, prod-b | environment + region |
| `namespace` | checkout, payments | cluster |
| `service` | checkout-api, checkout-worker | environment/namespace |
| `pod` | checkout-api-7c8d..., checkout-api-9f3... | service |
| `route` | /checkout, /orders/{id} | service |

Dashboard có panels:
- Prometheus: request rate, 5xx ratio, p95 latency.
- Loki: log errors theo service/namespace.
- Tempo: traces theo service và status.
- Repeated panels: một panel latency cho mỗi service được chọn.
- Dashboard link: sang service detail.
- Data link: từ series/log row sang Explore hoặc trace detail.

Mục tiêu không phải thử tất cả giá trị có thể có trong production. Mục tiêu là tạo các fixture có thể dự đoán và kiểm tra các tình huống đại diện cùng các biên rủi ro cao.

## 3. Hiểu đúng variable và interpolation

Grafana variables là placeholders được sử dụng trong queries, panel titles/descriptions, links và những thành phần dashboard khác. Khi người dùng thay đổi lựa chọn, những thành phần tham chiếu variable được cập nhật theo cơ chế templating.

### 3.1. Single-value và multi-value

Với Prometheus, một lựa chọn đơn có thể dùng equality matcher:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="$service",
      environment="$environment"
    }[$__rate_interval]
  )
)
```

Khi bật Multi-value, một biến có thể trả về nhiều giá trị. Với Prometheus, Grafana thường nội suy danh sách thành regex alternation, vì vậy dùng regex matcher:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

Ví dụ chọn `checkout-api` và `payments-api` có thể tạo regex tương đương:

```text
(checkout-api|payments-api)
```

Grafana datasource plugin có thể định dạng multi-value khác nhau theo query language. **Không giả định mọi datasource đều dùng regex**:
- Prometheus/InfluxDB dùng regex trong nhiều matcher.
- Graphite có thể dùng glob.
- Elasticsearch dùng Lucene query syntax.
- SQL thường cần danh sách literal/quoted values phù hợp dialect.

Chọn formatter theo datasource và xem query sau interpolation trong Query Inspector.

### 3.2. Dùng formatter phù hợp

Ví dụ với Prometheus:

```promql
http_requests_total{service=~"${service:regex}"}
```

Ví dụ với SQL-like datasource:

```sql
SELECT service, request_count
FROM service_requests
WHERE service IN (${service:sqlstring})
```

`sqlstring` minh họa cách tạo danh sách string có quote theo formatter Grafana hỗ trợ. Cú pháp cuối cùng phải được xác minh với datasource/plugin và SQL dialect đang dùng.

Không dùng `:raw` hoặc ghép chuỗi tùy tiện cho biến do người dùng nhập nếu chưa hiểu rõ cách escaping và rủi ro injection. Đặc biệt với Text box/custom variables, phải giới hạn giá trị hoặc kiểm tra đầu vào.

### 3.3. Include All và Custom all value

Khi bật **Include All option**, Grafana thêm lựa chọn All vào dropdown.

- Nếu Custom all value để trống, Grafana có thể kết hợp tất cả option hiện có thành một expression dài.
- Nếu khai báo Custom all value, giá trị đó được sử dụng như một biểu thức/glob/query fragment phù hợp datasource và **không được tự động escape** như các option thông thường.
- Với Prometheus/LogQL regex matcher, `.*` thường là wildcard phù hợp nếu mục tiêu là mọi label values.
- `.+` chỉ khớp label value không rỗng; `.*` cũng có thể match chuỗi rỗng/missing label theo semantics của regex matcher.

Ví dụ:

```promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}
```

Nếu `service` dùng custom All value `.*`, query có thể rộng hơn danh sách option hiện đang hiển thị. Điều này có thể làm panel lấy cả những service mới hoặc ngoài tập values được variable query liệt kê.

**Test bắt buộc:** so sánh All mặc định với custom All; xác minh đúng tập dữ liệu, cardinality, tenant và performance.

### 3.4. Variable rỗng, không có option và giá trị stale

Phân biệt các trường hợp:
- **Empty selection:** người dùng không chọn value hoặc variable chưa khởi tạo.
- **No options:** variable query không tìm được giá trị trong time range/scope.
- **Stale value:** URL hoặc saved state còn giữ value đã bị xóa khỏi datasource.
- **All:** một lựa chọn hợp lệ, có semantics riêng.
- **Query error:** variable query bị timeout, permission hoặc syntax error.

Không coi cả năm trường hợp là cùng một chuỗi rỗng. Hãy quyết định behavior mong muốn: panel hiển thị No data, có empty-state message, giữ lựa chọn trước, hay yêu cầu người dùng chọn lại. Không silently mở rộng filter sang mọi service khi biến rỗng.

### 3.5. Regex escaping và special characters

Tên service/namespace có thể chứa dấu chấm, dấu gạch, dấu cộng hoặc ký tự đặc biệt. Khi interpolating thành regex, các giá trị phải được escape đúng formatter. Ví dụ `api.v2` nếu không escape có thể được regex hiểu là `api` + ký tự bất kỳ + `v2`.

Test các giá trị:
- `checkout-api`
- `api.v2`
- `worker+async`
- `team-a/service-b`
- Giá trị có khoảng trắng hoặc Unicode nếu hệ thống cho phép.

Dùng `:regex` khi cần regex interpolation; kiểm tra query đã nội suy và chạy trong Explore. Không tự tạo regex từ label hiển thị nếu variable có display text khác raw value.

## 4. Kiểm tra chained variables và phụ thuộc

Chained variables (linked/nested variables) cho phép options của biến con phụ thuộc vào lựa chọn biến cha. Ví dụ:

`environment → region → cluster → namespace → service → pod`

### 4.1. Thứ tự phụ thuộc

- Variable cha phải có giá trị hợp lệ trước khi variable con truy vấn.
- Khi đổi environment, region/cluster/namespace/service/pod cần cập nhật theo tập option mới.
- Khi đổi cluster, namespace và pod không được giữ một giá trị cũ không còn thuộc cluster đó.
- Khi đổi service, route/pod cần phù hợp với service mới.
- Dashboard cần có trạng thái loading/no options rõ khi variable query đang chạy hoặc không trả kết quả.

### 4.2. Kiểm tra cascading behavior

Ví dụ:
1. Chọn `environment=production`.
2. Chọn `region=ap-southeast-1`.
3. Chọn `cluster=prod-a`.
4. Chọn `namespace=checkout`.
5. Chọn `service=checkout-api`.
6. Chọn một pod.
7. Đổi cluster sang `prod-b`.
8. Xác minh namespace/service/pod options được refresh và không còn dùng giá trị stale.
9. Mở Query Inspector để xác nhận panel query dùng lựa chọn mới.

Chained variables có thể tăng số truy vấn và thời gian load khi nhiều cấp phụ thuộc. Không tạo chuỗi quá sâu nếu một biến tổng hợp hoặc drill-down riêng giải quyết được.

### 4.3. Dependency graph

```mermaid
flowchart TD
    A["environment"] --> B["region"]
    A --> C["cluster"]
    B --> C
    C --> D["namespace"]
    D --> E["service"]
    E --> F["pod"]
    E --> G["route"]
    E --> H["Dashboard / Data links"]
```

Đây là dependency graph minh họa. Trong dashboard thật, ghi rõ biến nào phụ thuộc biến nào; không tạo vòng phụ thuộc. Nếu một biến được tham chiếu trong query của biến khác, thay đổi cha có thể kích hoạt nhiều variable queries.

### 4.4. Multi-property variables giữa các nguồn

Cùng một khái niệm có thể có tên khác nhau:
- Prometheus: `service`
- Loki: `service_name`
- Tempo: `resource.service.name`

Một multi-property variable có thể ánh xạ một logical service sang các property tương ứng của từng nguồn, ví dụ tên hiển thị `checkout` nhưng metrics service label là `checkout-api`, logs service label là `checkout`, trace resource service là `checkout-api`. Kiểm tra từng nguồn bằng Explore trước khi tái sử dụng variable chung.

### 4.5. Kiểm tra query load của biến

Với mỗi variable, ghi:
- Datasource và query options.
- Refresh behavior (on dashboard load, on time range change hoặc tùy cấu hình).
- Số option trả về.
- Query duration.
- Các biến phụ thuộc.
- Hành vi khi parent đổi.

Không query toàn bộ pod/container IDs ở phạm vi cluster lớn nếu dashboard chỉ cần service list. Dùng labels có tập values vừa phải và tránh refresh biến con không cần thiết.

## 5. Ma trận kiểm thử lựa chọn

Kiểm tra từng biến riêng chưa đủ; cần kiểm tra **tổ hợp**. Không phải mọi dashboard đều cần exhaustive test toàn bộ giá trị, nhưng phải có test đại diện và các tổ hợp critical.

### 5.1. Các trạng thái bắt buộc

| Trạng thái | Ví dụ | Điều phải xác minh |
|---|---|---|
| Single value | Một service | Query exact scope, panels/links cập nhật |
| Multi-value | 2–3 services | Matcher/formatter và aggregation đúng |
| All | All services | Phạm vi đúng, query cost/cardinality hợp lý |
| Empty | Không có selection | Không query sai scope hoặc mở rộng ngoài ý muốn |
| No options | Service không tồn tại trong time range | Empty state rõ, không crash |
| Stale value | URL chứa service đã xóa | Có cách xử lý và thông báo |
| Special character | `api.v2`, `worker+async` | Escaping/interpolation đúng |
| Parent changed | prod-a → prod-b | Child variables refresh |
| Time range changed | Last 1h → Last 7d | Options/query links đúng theo refresh policy |
| Viewer role | Người chỉ có quyền xem | Không lộ hoặc truy cập vượt quyền |

### 5.2. Ma trận lựa chọn cho dashboard mẫu

| Test ID | Environment | Region | Cluster | Service | Kỳ vọng |
|---|---|---|---|---|---|
| F-01 | production | ap-southeast-1 | prod-a | checkout-api | Panels chỉ hiển thị checkout ở prod-a |
| F-02 | staging | ap-southeast-1 | stg-a | checkout-api | Không có series production |
| F-03 | production | ap-northeast-1 | prod-b | payments-api | Dữ liệu đúng region/cluster |
| F-04 | production | All | All | checkout-api + payments-api | Multi-value/All đúng semantics |
| F-05 | All | All | All | All | Không vượt tenant hoặc permission boundary |
| F-06 | production | ap-southeast-1 | prod-a | No matching service | Empty state rõ |
| F-07 | production | ap-southeast-1 | prod-b | service cũ của prod-a | Child selection được xử lý, không dùng stale |
| F-08 | production | ap-southeast-1 | prod-a | api.v2 | Regex escaping đúng |
| F-09 | production | ap-southeast-1 | prod-a | nhiều services | Repeated panels/layout kiểm soát được |
| F-10 | staging | ap-southeast-1 | stg-a | checkout-api | Links vẫn giữ đúng environment |

Các values trong bảng là fixture minh họa. Thay bằng options thực của môi trường test và ghi rõ expected series/rows.

### 5.3. Pairwise testing và exhaustive testing

Nếu có 5 variables, mỗi variable 5–10 options, số tổ hợp exhaustive có thể tăng rất nhanh. Dùng chiến lược:
- **Exhaustive:** cho các lựa chọn ít giá trị hoặc các cặp critical (production/staging, tenant, datasource).
- **Pairwise:** đảm bảo mọi cặp values giữa hai biến quan trọng được thử ít nhất một lần.
- **Boundary:** 0 option, 1 option, maximum expected options, value dài, ký tự đặc biệt.
- **Negative:** value không tồn tại, quyền bị từ chối, datasource timeout.
- **Regression:** giữ một bộ fixture cố định sau mỗi thay đổi dashboard.

Không dùng pairwise để thay thế exhaustive cho các ranh giới bảo mật. Các cặp environment × tenant × role quan trọng cần được test cụ thể.

### 5.4. Expected result phải có thể kiểm chứng

Không ghi expected result chung chung như “dashboard hoạt động”. Hãy ghi:
- Query sau interpolation.
- Datasource/tenant được dùng.
- Số series/rows mong đợi trong fixture.
- Service/environment/region xuất hiện.
- Time range được truyền.
- URL đích và variable names.
- Panel count và thứ tự layout.
- Trạng thái empty/error nếu fixture không có dữ liệu.

Ví dụ: `F-01` phải trả series có `service="checkout-api"` và `environment="production"`; không xuất hiện `payments-api` hoặc `staging`. Nếu fixture có 2 pods, bảng pod chỉ có đúng 2 rows.

## 6. Kiểm tra Prometheus, Loki và Tempo dưới cùng lựa chọn

### 6.1. Prometheus / PromQL

Multi-value variables thường dùng regex matcher:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      region=~"${region:regex}"
    }[$__rate_interval]
  )
)
```

Kiểm tra:
- Query single value và multi-value đều hợp lệ.
- All value có đúng nghĩa wildcard hay danh sách options.
- Regex special characters đã escape.
- Không vô tình group by labels high-cardinality.
- Không trộn staging/production khi chọn All.
- Query Inspector cho thấy query nội suy đúng.
- Số series/rows phù hợp expected fixture.

### 6.2. Loki / LogQL

Ví dụ filter logs:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
|= "ERROR"
```

Tên labels trong Loki có thể khác Prometheus. Nếu variable service ánh xạ sang label `service_name`, query phải dùng đúng label. Kiểm tra:
- Label selector trả đúng streams.
- Multi-value regex match đúng services.
- Line filter không vô tình loại log hợp lệ.
- Parser chỉ dùng khi schema log tương ứng.
- All không tạo query quá rộng hoặc quét toàn bộ tenant.
- Time range và limit giữ payload hợp lý.

### 6.3. Tempo / TraceQL

TraceQL có thể lọc theo resource attributes, ví dụ:

```traceql
{ resource.service.name = "checkout-api" }
```

Không giả định syntax interpolation của variable giống PromQL. Xác minh plugin/version có hỗ trợ biến và formatter mong muốn trong TraceQL. Với variable chứa nhiều service:
- Kiểm tra cách biểu diễn tập giá trị theo TraceQL syntax/version.
- Nếu không có formatter phù hợp, dùng lựa chọn đơn hoặc tách panel/query có kiểm soát.
- Kiểm tra resource attribute thực trong trace.
- Test sampling/retention để phân biệt “không có trace” với query filter sai.

### 6.4. Cross-signal consistency

Một lựa chọn service/environment phải dẫn tới cùng logical workload ở cả ba nguồn, dù label khác nhau:

| Logical dimension | Prometheus | Loki | Tempo |
|---|---|---|---|
| Service | `service` | `service_name` | `resource.service.name` |
| Environment | `environment` | `environment` hoặc `env` | Resource attribute |
| Cluster | `cluster` | `cluster` | Resource attribute |
| Namespace | `namespace` | `namespace` | Resource attribute |
| Trace ID | Exemplar/metric link nếu có | Log field nếu có | Trace ID |

Dùng Explore để xác minh từng mapping. Nếu metrics filter đúng mà logs/trace không đúng, lỗi có thể ở mapping/correlation, không phải dropdown variable.
## 7. Kiểm tra bố cục dưới nhiều lựa chọn và viewport

### 9.1. Auto layout và Custom layout

Grafana hỗ trợ các lựa chọn layout như **Auto** và **Custom**:
- Auto cho phép Grafana sắp xếp panels theo layout tự động.
- Custom cho phép điều khiển vị trí/kích thước panels chi tiết hơn.
- Groupings có thể tổ chức thành Rows hoặc Tabs, tùy cấp lồng và lựa chọn layout.

Không chỉ kiểm tra dashboard trong màn hình rộng của người tạo. Hãy kiểm tra:
- Desktop rộng.
- Laptop tiêu chuẩn.
- Tablet hoặc cửa sổ hẹp.
- Mobile viewport nếu người dùng thực sự hỗ trợ mobile.
- Browser zoom 125%/150%.
- Sidebar/menu mở và đóng.

### 9.2. Kích thước và chiều cao

Ở từng viewport, kiểm tra:
- Panels không chồng lấn hoặc bị cắt.
- Legend, axis labels và table columns còn đọc được.
- Panel title không che dropdown/controls.
- Text panel không tràn ngang.
- Data links và tooltips không bị che.
- Dashboard không tạo khoảng trắng quá lớn giữa các panels.
- Panel có chiều cao đủ cho nội dung nhưng không đẩy phần quan trọng quá xa.

### 9.3. Nhãn dài và dữ liệu bất thường

Test:
- Service/namespace name dài.
- Tên có dấu chấm, gạch dưới, dấu gạch ngang và Unicode.
- Legend có nhiều labels.
- Table có giá trị null, chuỗi dài, số lớn và timestamp.
- Không có series.
- Một series duy nhất.
- Nhiều series hơn mức dự kiến.

Kiểm tra truncation/tooltip/word wrap theo visualization. Không để tên service bị cắt đến mức người trực nhầm `checkout-worker` với `checkout-worker-canary`.

### 9.4. Rows và Tabs có cấu trúc

Dùng Rows khi người dùng cần đọc lần lượt nhiều phần của dashboard; dùng Tabs khi các nhóm là các góc nhìn thay thế nhau. Test:
- Số lượng row/tab tăng khi variable multi-value.
- Nhãn tab dài hoặc trùng.
- Tab đầu tiên và tab cuối có thể truy cập.
- Refresh/reload không mất selected tab ngoài dự kiến.
- Link tới panel trong row/tab đưa đúng phần.
- Group nesting không quá sâu khiến người dùng khó hiểu.

### 9.5. Bố cục khi biến đổi số lượng values

Một bố cục tốt ở 2 services có thể xấu ở 20 services. Chọn ba mức:
- **Small:** 1–2 values.
- **Typical:** số values thường gặp trong on-call.
- **Stress:** số values cao nhưng vẫn nằm trong giới hạn hỗ trợ.

Đặt giới hạn lựa chọn nếu dashboard không được thiết kế cho số lượng lớn. Nếu chọn All có thể tạo quá nhiều repeated panels, cân nhắc chuyển All sang overview aggregate và yêu cầu chọn service cụ thể để drill-down.

## 8. Kiểm tra permissions, empty state và bảo mật

### 10.1. Viewer và Editor

Chạy cùng một bộ test với:
- Owner/Editor để kiểm tra cấu hình.
- Viewer đại diện người dùng dashboard.
- User thiếu quyền datasource hoặc folder nếu cần kiểm thử negative.
- User thuộc tenant/organization khác trong môi trường test nếu có.

Kiểm tra:
- Dropdown variables có hiển thị options theo quyền không?
- Query có bị 403 khi đổi selection không?
- Dashboard link có đưa tới dashboard người nhận được quyền xem không?
- Data link có mở Explore/trace detail được không?
- Panel bị ẩn có còn truy cập qua API/URL không?

Không cấp Admin chỉ để bài test thành công. Ghi rõ quyền cần thiết và đường escalation.

### 10.2. Empty state khác query error

Kiểm tra riêng:
- Query hợp lệ, không có series/rows.
- Query trả giá trị 0.
- Variable query không có options.
- Datasource timeout.
- Permission denied.
- Invalid query/interpolation.

Một panel No data không đồng nghĩa filter sai; query error không phải empty state. Dùng Query Inspector/Explore để phân loại trước khi thay logic variables.

### 10.3. Bảo vệ URL và link

URL có thể được lưu trong browser history, proxy logs, chat tools hoặc ticket. Tránh:
- Token/credential trong query string.
- Customer PII hoặc session ID trong variable.
- Trace IDs nhạy cảm trong link công khai.
- Internal hostnames/endpoints không được phép chia sẻ.
- External data links không có allowlist/review.

`skipUrlSync` giảm việc một variable xuất hiện trong URL nhưng không thay thế access control, redaction và data governance.

### 10.4. Show/hide không thay thế RBAC

Panel/row/tab visibility giúp giảm nhiễu giao diện, không phải quyền bảo mật. Nếu người dùng không được phép xem logs production, phải hạn chế datasource/backend/tenant permissions. Không chỉ ẩn Logs panel rồi cho rằng dữ liệu đã được bảo vệ.
## 9. Kiểm tra URL state và liên kết

### 7.1. Variable trong URL

Grafana thường đồng bộ dashboard variable vào URL dưới dạng:

```text
?var-environment=production&var-service=checkout-api
```

Tên biến trong URL là **variable name**, không phải display label. Nếu biến tên `service` có label “Ứng dụng”, URL dùng `var-service`, không dùng `var-Ứng_dụng`.

Để truyền nhiều giá trị, lặp lại cùng query parameter:

```text
?var-service=checkout-api&var-service=payments-api
```

Kiểm tra URL thật được Grafana sinh ra, đặc biệt khi values có dấu cách, dấu `+`, `/`, Unicode hoặc ký tự đặc biệt. Trình duyệt và URL parser có quy tắc encoding riêng; không ghép URL bằng nối chuỗi thô.

### 7.2. skipUrlSync và biến ẩn

Variable có thể cấu hình `skipUrlSync` để không đồng bộ giá trị vào URL. Điều này hữu ích khi URL không nên chứa biến nội bộ hoặc khi muốn ngăn override qua URL. Tuy nhiên:
- Đây không phải security boundary thay thế RBAC.
- Giá trị vẫn có thể xuất hiện ở query, browser memory hoặc nơi khác.
- Nếu biến bị ẩn, kiểm tra default selection sau save/reload.
- Nếu Include All được bật nhưng variable ẩn, xác minh dashboard đã lưu trạng thái All như mong đợi.

Không đặt credentials, access tokens, customer PII hoặc secrets trong variable values.

### 7.3. Time range trong URL

Dashboard URL có thể dùng `from` và `to` (epoch milliseconds hoặc relative time values), ví dụ:

```text
?from=now-1h&to=now
```

Dashboard link có thể bật **Include current time range** để giữ context. Khi điều tra incident lịch sử, dùng absolute time range để người nhận không bị chuyển sang “Last 1 hour” tại thời điểm họ mở link.

Test:
- Mở link cùng lúc và sau một giờ.
- Kiểm tra timezone.
- Kiểm tra panel có relative time override riêng không.
- Kiểm tra target dashboard có nhận `from`/`to` không.
- Xác minh time range thay đổi có refresh variable query hay không theo cấu hình.

### 7.4. Dashboard links và Data links khác nhau

| Loại link | Vị trí/nguồn | Mục đích |
|---|---|---|
| Dashboard link | Dashboard-level | Chuyển sang dashboard/URL khác với context chung |
| Panel link | Panel-level (nếu cấu hình) | Mở URL/dashboard liên quan panel |
| Data link | Field/series/row | Drill-down từ một giá trị/series cụ thể |
| Explore link | Dashboard/panel/data link tùy cấu hình | Mở dữ liệu gốc để điều tra |

Dashboard links có thể bao gồm current time range và current template variable values. Data links có thể sử dụng field/series values và variable interpolation. Kiểm thử riêng từng loại; đừng chỉ bấm một link ở toolbar rồi kết luận tất cả links hoạt động.

### 7.5. Dùng queryparam formatter cho data links

Ví dụ link sang dashboard khác có các variables cùng tên:

```text
/d/service-detail/service-detail?${var-environment:queryparam}&${var-service:queryparam}&${var-region:queryparam}
```

`queryparam` có thể tạo nhiều parameter cùng tên cho multi-value, ví dụ `var-service=a&var-service=b`. Khi ghép nhiều variables, cần có `&` giữa các formatter. Target dashboard phải có variable names tương ứng; nếu tên khác, phải map rõ ràng.

Nếu muốn truyền toàn bộ template variables, Grafana hỗ trợ built-in `${__all_variables}`. Nhưng hãy cân nhắc URL dài và thông tin được tiết lộ; không gửi tất cả variables một cách mặc định khi chỉ cần service/time range.

### 7.6. Kiểm tra liên kết với giá trị đặc biệt

Test values:
- `checkout-api`
- `api.v2`
- `worker+async`
- `team-a/checkout`
- `service with space`

Với mỗi giá trị:
1. Chọn trên dropdown.
2. Copy URL do Grafana sinh.
3. Mở link trong tab mới/phiên Viewer.
4. So variable raw value với giá trị mong đợi.
5. Mở Query Inspector để kiểm tra query sau interpolation.
6. Bấm dashboard/data link và xác minh URL đích.
7. Xác nhận không có giá trị nhạy cảm trong query string.

Không chỉ nhìn label hiển thị vì display name có thể khác raw value.

### 7.7. Kiểm tra target dashboard và variable mapping

Giả sử dashboard A dùng biến `service`, dashboard B dùng `app`. Nếu link chỉ truyền `var-service`, dashboard B sẽ không tự hiểu đó là `app`. Có hai cách:
- Chuẩn hóa variable names giữa dashboards.
- Map tường minh trong URL đích, ví dụ `var-app=${service}`.

Tương tự, một link có thể truyền `var-environment` nhưng target dashboard không có variable đó. Kiểm tra các trường hợp:
- Variable tồn tại và cùng tên.
- Variable tồn tại nhưng tên khác.
- Variable không tồn tại.
- Variable hidden/constant/skipUrlSync.
- Variable có một, nhiều hoặc All values.

## 10. Kiểm tra repeated panels, rows và tabs

Grafana có thể lặp panels, rows hoặc tabs theo các giá trị của một multi-value variable. Đây là cách tạo dashboard tổng hợp cho nhiều service mà không phải viết tay từng panel.

### 8.1. Repeated panels

Ví dụ repeat panel latency theo variable `service`:
- Chọn một service: một panel.
- Chọn ba services: ba panels.
- Chọn mười services: mười panels, tùy layout và giới hạn thực tế.

Grafana yêu cầu query của panel có sử dụng multi-value variable được chọn làm repeat variable. Với custom layout:
- Repeat direction có thể là Horizontal hoặc Vertical.
- Horizontal cho phép cấu hình Max per row.
- Các panel lặp theo chiều ngang không thể trộn với panel thường khác trên cùng row.
- Các panel được tạo tự động không chỉnh riêng từng bản copy; chỉnh source panel sẽ áp dụng cho các bản lặp.
- Layout changes trên generated copies không được giữ sau khi dashboard reload/refresh vì Grafana tạo lại từ source panel.

Nếu mỗi service cần panel có thresholds/options riêng hoặc vị trí ổn định độc lập, tạo panels riêng thay vì repeat.

### 8.2. Kiểm tra số lượng panels theo lựa chọn

Tạo các test:
- Không chọn/empty (nếu variable cho phép).
- Một service.
- Hai services.
- Số service tối đa thường dùng.
- Giá trị lớn hơn dự kiến để xem graceful behavior.

Kiểm tra:
- Panel count có đúng với số values không?
- Tiêu đề có chỉ rõ service tương ứng không?
- Thứ tự panels có ổn định và dễ quét không?
- Horizontal repeat có Max per row đúng không?
- Vertical repeat có tạo trang cuộn quá dài không?
- Dashboard có bị query bùng nổ hoặc quá tải browser không?
- Reload có tái tạo đúng layout không?

### 8.3. Repeated rows và tabs

Rows/Tabs có thể được lặp theo variable, hữu ích khi mỗi service/cluster cần một nhóm panels. Kiểm tra:
- Chọn nhiều values tạo đúng số nhóm.
- Tabs có tên phân biệt, không bị trùng/blank.
- Rows có thể collapse/expand theo ý định.
- Chọn lại variable không để lại nhóm stale.
- Link tới panel trong nhóm đúng service.
- Khi không có options, dashboard có thông điệp rõ.

### 8.4. Show/hide rules

Dashboard grouping có thể hỗ trợ điều khiển visibility của panels/rows/tabs theo variable, time range hoặc query results (phạm vi hỗ trợ tùy loại element/version). Kiểm tra:
- Điều kiện true/false.
- Empty/no-data result.
- Variable multi-value và All.
- Thay đổi time range.
- Query error.
- Viewer permissions.

Không dùng show/hide như cơ chế bảo mật. Ẩn panel chỉ là hành vi hiển thị; người dùng vẫn có thể truy cập dữ liệu nếu quyền datasource/query cho phép.
## 11. Quy trình kiểm thử end-to-end

### Bước 1 — Chuẩn bị fixture và expected results

Tạo dataset test có giá trị dễ nhận biết:
- Hai environments: staging và production.
- Hai regions: ap-southeast-1 và ap-northeast-1.
- Ít nhất hai clusters.
- Hai namespaces và vài services.
- Pods với tên khác nhau giữa clusters.
- Một service có log errors và trace mẫu.
- Một service không có dữ liệu trong time range.

Ghi số series/rows mong đợi cho từng tổ hợp. Không dùng dữ liệu production có PII làm fixture.

### Bước 2 — Kiểm tra từng variable

Với mỗi variable:
1. Chọn một value.
2. Chọn nhiều values.
3. Chọn All nếu bật.
4. Kiểm tra empty/no options.
5. Kiểm tra special characters.
6. Kiểm tra URL state và save/reload.
7. Ghi query sau interpolation.

### Bước 3 — Kiểm tra chained dependencies

1. Chọn environment cha.
2. Chọn region/cluster.
3. Đổi parent selection.
4. Kiểm tra các child options.
5. Kiểm tra child stale values.
6. Xác nhận panel queries cập nhật đúng.
7. Ghi variable query count/duration nếu có.

### Bước 4 — Kiểm tra cross-signal

- Chọn một service và xác minh Prometheus metrics.
- Mở Loki Explore với cùng logical service/environment.
- Mở Tempo TraceQL với resource attributes tương ứng.
- So sánh labels và tenant.
- Bấm correlations/data links và xác nhận time range/trace context.

### Bước 5 — Kiểm tra links

- Dashboard link: target UID, organization, time range, variables.
- Panel link: đúng panel/destination và context.
- Data link: đúng row/series/field value.
- Explore link: đúng datasource/query.
- Multi-value link: query parameters lặp đúng.
- Variable names khác nhau: mapping rõ.
- Special characters: URL encoding đúng.

### Bước 6 — Kiểm tra layout và repeats

- 1, typical và stress values.
- Horizontal/vertical repeat.
- Max per row.
- Auto/Custom layout.
- Rows/Tabs và show/hide.
- Viewport rộng/hẹp và zoom.
- Nhãn dài, legend dài, table nhiều columns.
- Reload để xác minh layout được tái tạo.

### Bước 7 — Kiểm tra quyền và negative cases

- Viewer được phép.
- Viewer thiếu quyền folder.
- Viewer thiếu quyền datasource.
- Tenant/organization khác nếu có.
- Datasource timeout.
- Query invalid.
- Variable no options/stale.
- Panel hidden nhưng query/data access vẫn bị RBAC bảo vệ.

### Bước 8 — Ghi bằng chứng và kết luận

Mỗi test cần:
- Test ID và dashboard version/UID.
- Variable values/URL/time range.
- User role và datasource.
- Expected result và actual result.
- Query/URL/link đã nội suy.
- Ảnh hoặc log evidence nếu được phép.
- PASS/FAIL/BLOCKED/NOT TESTED.
- Issue owner và bước khắc phục.

## 12. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Single value đúng, multi-value No data | Matcher `=` thay vì `=~`; formatter sai | Xem query interpolation, dùng formatter datasource phù hợp |
| Chọn All làm query quá nặng | Custom All mở rộng scope hoặc option list lớn | Kiểm tra regex/label scope và cardinality |
| All trả cả staging và production | All wildcard không giữ environment boundary | Bắt buộc environment/tenant filter độc lập |
| Value có dấu chấm không match | Regex escaping sai | Dùng `:regex`, inspect query thực |
| Child variable vẫn giữ service cũ | Dependency refresh/stale value | Đổi parent và kiểm tra child options/query |
| Dropdown trống sau đổi time range | Variable query phụ thuộc time range hoặc không có samples | Kiểm tra refresh policy/time scope |
| URL mở đúng dashboard nhưng sai service | Variable name hoặc URL param sai | So `var-<name>` với variable name thật |
| Multi-value URL chỉ nhận một giá trị | Query parameter ghép sai hoặc encoding sai | Lặp cùng `var-name` cho từng value |
| Dashboard link mất time range | Chưa include current time range hoặc URL override | Kiểm tra `from`/`to` và link settings |
| Link sang dashboard khác mất filters | Target variable name khác | Chuẩn hóa hoặc map `var-target` |
| Data link không xuất hiện | Field/series không có giá trị hoặc link scope sai | Inspect Data và field configuration |
| Data link mở sai service | Dùng display label thay raw value | Kiểm tra variable name và field value |
| Link có URL sai với `+`/`/` | URL encoding/concatenation sai | Copy URL do Grafana tạo, test tab mới |
| Repeated panels không tạo bản copy | Variable không bật Multi-value hoặc query không dùng biến | Kiểm tra repeat options và query |
| Repeated panel count quá lớn | Variable có nhiều values hoặc All | Giới hạn values, overview aggregate, drill-down |
| Horizontal repeat xếp lộn xộn | Max per row/layout không phù hợp | Kiểm tra repeat direction và custom layout |
| Chỉnh generated panel bị mất | Generated copies được tạo lại từ source | Chỉnh source panel, reload |
| Rows/Tabs trùng tên | Display labels không unique | Thêm context vào title/label |
| Panel bị tràn trên màn hẹp | Custom grid/long title/table columns | Test viewport, điều chỉnh layout/width/height |
| Một dashboard đẹp ở 2 service nhưng vỡ ở 20 | Chưa stress-test repeated layout | Kiểm tra small/typical/stress counts |
| Viewer thấy No data, Editor có data | RBAC/datasource/tenant khác nhau | So permissions và Query Inspector |
| Panel ẩn nhưng URL vẫn truy cập | Show/hide chỉ là presentation | Áp dụng datasource/backend RBAC |
| Metrics đúng nhưng logs sai service | Label mapping khác giữa nguồn | Kiểm tra `service` vs `service_name` |
| Metrics có nhưng traces trống | Sampling, retention hoặc attribute mapping | Kiểm tra Tempo/TraceQL và sampling |
| Chỉ một browser lỗi layout | Plugin/browser compatibility hoặc viewport | So browser, console và plugin version |
| Link mở được nhưng dữ liệu thay đổi | Relative time range hoặc live data | Dùng absolute time khi cần tái lập |

### 12.1. Dùng Query Inspector để khoanh vùng filter

Khi panel sai dữ liệu:
1. Ghi lựa chọn hiện tại trên dropdown.
2. Mở Query Inspector.
3. Xem query thực sau interpolation.
4. So với query kỳ vọng trong test case.
5. Chạy query trong Explore.
6. Kiểm tra data frames/rows.
7. Xác định lỗi nằm ở variable, query, datasource hay transformation.

Không sửa panel visualization trước khi xác nhận query trả đúng scope.

### 12.2. Dùng URL inspection để khoanh vùng link

Khi link sai:
1. Copy URL được Grafana tạo.
2. Tách `from`, `to`, `orgId`, `var-*` và path/dashboard UID.
3. So variable names với dashboard đích.
4. Kiểm tra lặp query parameters cho multi-value.
5. Kiểm tra URL encoding.
6. Mở link bằng Viewer.
7. Xác minh target dashboard nhận đúng values và datasource.

### 12.3. Dùng browser viewport để khoanh vùng layout

Khi bố cục sai:
1. Ghi viewport width/height và zoom.
2. Chọn cùng một bộ variables để so sánh.
3. Kiểm tra Auto hay Custom layout.
4. Kiểm tra repeated panel count/Max per row.
5. Kiểm tra long titles, legend và table fields.
6. Reload để xác nhận layout generated ổn định.
7. Ghi ảnh trước/sau trong cùng kích thước viewport.
## 13. Case study: dashboard Checkout sai khi chọn nhiều service

### 13.1. Bối cảnh

Một dashboard Checkout có variables:
- `environment`: staging, production.
- `region`: ap-southeast-1, ap-northeast-1.
- `service`: checkout-api, checkout-worker, payments-api.
- `namespace`: checkout, payments.

Dashboard có RPS, 5xx ratio, p95 latency, Logs errors và một data link mở service detail. Test mặc định chỉ chọn `environment=production`, `service=checkout-api` nên mọi panel đều có vẻ đúng.

Các values và kết quả sau đây là **fixture giả lập** để minh họa.

### 13.2. Phát hiện lỗi khi multi-value

Tester chọn:
- `environment=production`.
- `service=checkout-api` và `payments-api`.

RPS panel trả No data. Query Inspector cho thấy:

```promql
http_requests_total{
  service="checkout-api,payments-api",
  environment="production"
}
```

Nguyên nhân là variable Multi-value được dùng với equality matcher. Sửa query theo formatter Prometheus:

```promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}
```

Sau sửa, query trả hai service series như expected fixture.

### 13.3. Phát hiện lỗi khi chọn All

Tester chọn All cho service. Custom All value `.*` làm query lấy cả service thử nghiệm mới được scrape nhưng chưa nằm trong dropdown options. Top services panel có thêm series ngoài tập dự kiến và browser render chậm.

Quyết định:
- Xác định All có nghĩa “tất cả giá trị đã biết” hay “mọi label value có trong backend”.
- Nếu chỉ cần services được phê duyệt, để Grafana kết hợp option list hoặc quản lý allowlist.
- Nếu dùng wildcard, giữ environment/tenant scope độc lập và kiểm tra cardinality.
- Ghi rõ semantics All trong variable description.

### 13.4. Phát hiện lỗi link sang dashboard đích

Dashboard nguồn có variable `service`, dashboard đích dùng `app`. Link gửi `var-service=checkout-api` nên dashboard đích giữ default `app=all-apps`. Người trực tưởng đang xem checkout nhưng thực tế thấy toàn bộ apps.

Sửa link để map rõ:

```text
/d/service-detail/service-detail?var-app=${service}&${var-environment:queryparam}
```

Sau đó:
1. Mở link bằng Viewer.
2. Kiểm tra dashboard đích chọn đúng `app=checkout-api`.
3. Kiểm tra environment và time range.
4. Mở Query Inspector để xác nhận query chỉ có checkout.
5. Test thêm một service có ký tự đặc biệt.

### 13.5. Phát hiện layout khi repeat 12 services

Repeated panel latency được lặp ngang theo variable `service`. Khi chọn 12 services:
- Panel quá hẹp để legend đọc được.
- Title trùng nhau do thiếu service name.
- Browser phải render nhiều panels.
- Link trong từng panel không giữ đúng service.

Sửa:
- Dùng title có variable/service context.
- Đặt Max per row phù hợp và test viewport.
- Với danh sách dài, dùng overview aggregate + service detail drill-down.
- Xác nhận link dùng value của đúng repeated panel.
- Không sửa generated copy riêng; chỉnh source panel.

### 13.6. Kết quả regression

| Test | Trước sửa | Sau sửa |
|---|---|---|
| Single service | PASS | PASS |
| Multi-value Prometheus | No data | PASS, đúng 2 services |
| All service | Lấy ngoài scope | All semantics được ghi rõ |
| Link sang dashboard đích | Giữ default app | PASS, map đúng service |
| Repeat 12 panels | Title/link/layout khó dùng | Có Max per row, title và drill-down |
| Viewer test | Chưa thử | PASS trong sandbox |

Case study cho thấy một dropdown có thể ảnh hưởng đồng thời tới query, URL và bố cục. Kiểm tra riêng từng panel hoặc chỉ thử default value sẽ bỏ sót lỗi liên kết.
## 14. Bài thực hành: xây dựng bộ test cho dashboard đa lựa chọn

### 14.1. Điều kiện lab

Cần Grafana sandbox, dashboard có ít nhất hai variables, một datasource metrics (Prometheus hoặc TestData), và quyền xem Query Inspector/Explore. Loki/Tempo và dashboard đích là tùy chọn. Có tài khoản Viewer test nếu môi trường hỗ trợ.

Không dùng production logs/traces chứa dữ liệu cá nhân. Nếu thiếu datasource/quyền cần thiết, ghi **NOT TESTED**.

### 14.2. Phần A — Tạo variables

1. Tạo variable `environment` với ít nhất staging/production.
2. Tạo variable `service` với single-value, multi-value và Include All.
3. Nếu có thể, tạo chained variable `namespace` hoặc `pod` phụ thuộc service/cluster.
4. Ghi rõ raw value và display label.
5. Xác định custom All value hoặc để mặc định, ghi semantics.
6. Save dashboard và reload.

### 14.3. Phần B — Tạo query kiểm thử

1. Tạo một panel Prometheus RPS có matcher theo service/environment.
2. Chạy single-value query.
3. Chạy multi-value query với regex formatter.
4. Chọn All và kiểm tra scope.
5. Thử service có dấu chấm/dấu cộng.
6. Mở Query Inspector, copy query sau interpolation.
7. So với expected result trong fixture.

Nếu không có Prometheus, dùng datasource tương ứng và ghi formatter/syntax riêng.

### 14.4. Phần C — Kiểm tra chained variable

1. Chọn environment staging.
2. Chọn cluster/namespace thuộc staging.
3. Chuyển environment sang production.
4. Kiểm tra child options được refresh.
5. Chọn service mới và kiểm tra pod/route.
6. Mở Explore để xác nhận query đúng tenant.
7. Ghi lại thời gian và số variable queries nếu có.

### 14.5. Phần D — Kiểm tra dashboard/data links

1. Tạo dashboard link sang một dashboard test có variable name tương ứng.
2. Bật include current time range và current template variables nếu phù hợp.
3. Tạo data link từ field/series có service value.
4. Test một, nhiều và All values.
5. Test variable name khác nhau giữa hai dashboards.
6. Test giá trị có dấu cách, dấu cộng, dấu gạch chéo.
7. Mở URL trong phiên Viewer.
8. Xác minh UID, org, time range và variable selection.

### 14.6. Phần E — Kiểm tra repeat/layout

1. Tạo một panel lặp theo service multi-value.
2. Chọn 1, 3 và số lượng stress values.
3. Thử horizontal/vertical repeat.
4. Cấu hình Max per row.
5. Kiểm tra title/legend/link theo từng service.
6. Kiểm tra Auto/Custom layout.
7. Thử desktop, laptop, viewport hẹp và zoom.
8. Reload để xác minh generated panels được tái tạo đúng.

### 14.7. Phần F — Negative/security tests

1. Dùng một service không tồn tại.
2. Mở URL có stale variable value.
3. Thử variable query timeout hoặc invalid query trong sandbox.
4. Mở link với Viewer thiếu quyền.
5. Xác minh show/hide không thay thế datasource RBAC.
6. Kiểm tra URL không chứa token/PII.
7. Ghi kết quả PASS/FAIL/BLOCKED/NOT TESTED.

### 14.8. Bàn giao lab

Bộ bàn giao tối thiểu:
- Dashboard JSON/UID/version của sandbox.
- Sơ đồ dependency variables.
- Ma trận test values và expected results.
- Query Inspector evidence cho single/multi/All.
- URLs đã test và mapping target variables.
- Ảnh layout ở ít nhất hai viewport.
- Viewer permission test.
- Danh sách lỗi, quyết định sửa và test regression.
- Các mục chưa có môi trường kiểm chứng được đánh dấu NOT TESTED.
## 15. Câu hỏi tự kiểm tra

1. Vì sao test chỉ với default variable value chưa đủ?
2. Single-value và multi-value khác nhau thế nào khi nội suy vào PromQL?
3. Khi nào Prometheus matcher cần dùng `=~` thay cho `=`?
4. Grafana formatter `:regex` giúp xử lý điều gì?
5. Vì sao không thể giả định mọi datasource đều nội suy multi-value thành regex?
6. Include All option khác Custom all value như thế nào?
7. Vì sao custom All wildcard có thể trả thêm service ngoài dropdown options?
8. `.*` khác `.+` trong regex matcher ra sao?
9. Empty selection khác No options, stale value và query error thế nào?
10. Vì sao không nên silently mở rộng query khi variable rỗng?
11. Chained variables là gì?
12. Khi environment cha đổi, cần xác minh những child variables nào?
13. Vì sao chained variables nhiều cấp có thể tăng query load?
14. Multi-property variable giúp giải quyết vấn đề label khác nhau giữa Prometheus/Loki/Tempo thế nào?
15. Pairwise testing khác exhaustive testing ra sao?
16. Những tổ hợp nào cần exhaustive test vì rủi ro bảo mật?
17. Vì sao expected result phải ghi query, rows/series và tenant?
18. Variable name trong URL khác display label thế nào?
19. Làm thế nào truyền multi-value variable qua URL?
20. `skipUrlSync` có phải security control không?
21. Khi nào cần dùng absolute time range trong dashboard link?
22. Dashboard link khác data link ở nguồn dữ liệu và ngữ cảnh thế nào?
23. `queryparam` formatter xử lý multi-value như thế nào?
24. Vì sao target dashboard cần variable name tương ứng hoặc mapping tường minh?
25. Repeated panel cần variable kiểu gì?
26. Giới hạn của generated repeated panels là gì?
27. Horizontal repeat và Max per row ảnh hưởng bố cục thế nào?
28. Vì sao chỉnh layout trên generated copy có thể mất sau reload?
29. Khi nào nên dùng Rows và khi nào nên dùng Tabs?
30. Show/hide rules có thể thay thế RBAC không? Vì sao?
31. Vì sao cần test desktop, viewport hẹp và browser zoom?
32. Các nhãn dài có thể gây lỗi usability nào?
33. Làm thế nào phân biệt No data với 403/query error?
34. Vì sao link có thể hoạt động với Editor nhưng thất bại với Viewer?
35. Tại sao metrics, logs và traces cần mapping service/environment riêng?
36. Những thông tin nào cần lưu trong test evidence?
37. Khi nào pairwise không đủ và cần test cụ thể hơn?
38. Một dashboard có 20 repeated panels cần kiểm tra những yếu tố performance nào?
39. Làm thế nào kiểm tra link giữ đúng service trong từng repeated panel?
40. Điều kiện nào chứng minh dashboard sẵn sàng phát hành dưới nhiều lựa chọn?

## 16. Ghi nhớ

**Bộ lọc phải đúng ở cả ba nơi:** lựa chọn trong dropdown, query sau interpolation và kết quả dữ liệu. Single, multi, All, empty, no options và stale là những trạng thái khác nhau. Prometheus/Loki thường cần regex matcher cho multi-value; datasource khác có formatter và query language khác. Custom All value không tự được escape và có thể mở rộng scope, vì vậy phải kiểm thử riêng.

**Liên kết phải giữ đúng ngữ cảnh:** variable name, selected values, time range, organization và dashboard đích. Multi-value URL có thể lặp cùng query parameter; target dashboard phải có variable name tương ứng hoặc được map tường minh. Data links phụ thuộc field/series context, còn dashboard links chuyển context chung. URL không phải nơi lưu secrets/PII.

**Bố cục phải chịu được số lượng lựa chọn thực tế:** kiểm tra repeated panels/rows/tabs với một, vài và stress values; test Auto/Custom layout, Max per row, nhãn dài, bảng nhiều cột, viewport hẹp và zoom. Generated panels được tạo lại từ source, nên không chỉnh từng bản copy như tài nguyên độc lập.

**Một bộ test tốt ghi expected result và evidence:** query thực, số rows/series, URL đích, layout, quyền Viewer và các tình huống empty/error. Dùng pairwise để giảm số tổ hợp, nhưng test riêng các ranh giới environment/tenant/role quan trọng. Chỉ phát hành khi dữ liệu, links, permissions và trải nghiệm hiển thị cùng đúng.

## 17. Tài liệu tham khảo

1. [Grafana Docs — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): Khái niệm variables, sử dụng trong queries/links và URL synchronization.
2. [Grafana Docs — Add template variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): Multi-value, Include All, Custom all value và datasource-specific interpolation.
3. [Grafana Docs — Advanced variable configurations](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/advanced-variables/): Multi-property variables, chained variables và regex filtering.
4. [Grafana Docs — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): `var-<name>`, multiple values, time range và URL filters.
5. [Grafana Docs — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): Dashboard links, current time range và template variables.
6. [Grafana Docs — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): Field/series links, queryparam formatter và variable mapping.
7. [Grafana Docs — Create dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/): Auto/Custom layout và repeat options.
8. [Grafana Docs — Dashboard groupings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/): Rows/Tabs, repeat options và visibility rules.
9. [Grafana Docs — Configure panel options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): Repeated panels, direction, Max per row và limitations.
10. [Grafana Docs — Dashboard controls](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-controls/): Variables, filters, group by và dashboard controls.
11. [Grafana Learning Path — Test variable interactions](https://grafana.com/docs/learning-paths/interactive-dashboards/test-variable-interactions/): Kiểm tra single/multi-value, chained variables, empty results và query performance.
12. [Grafana Docs — Troubleshoot queries](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/troubleshoot-queries/): Query request/response, query inspector và cách chẩn đoán dữ liệu.
13. [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Stats, request/response, rows và errors.
14. [Grafana Docs — Troubleshoot data sources](https://grafana.com/docs/grafana/latest/datasources/troubleshooting/): Sai time range, query, datasource và permissions.

## 18. Tiêu chí nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Phân biệt single, multi, All, empty, no options và stale |
| **AC-02** | Multi-value interpolation đúng theo datasource |
| **AC-03** | Prometheus multi-value dùng regex matcher phù hợp |
| **AC-04** | Custom All value có semantics rõ và không mở rộng scope ngoài ý muốn |
| **AC-05** | Regex special characters được escape đúng |
| **AC-06** | Chained variables cập nhật options khi parent thay đổi |
| **AC-07** | Không còn child selection stale sau khi đổi environment/cluster |
| **AC-08** | Multi-property mapping giữa Prometheus/Loki/Tempo được xác minh |
| **AC-09** | Expected results ghi rõ query, rows/series và scope |
| **AC-10** | Có test matrix single/multi/All/empty/negative |
| **AC-11** | Pairwise testing được dùng phù hợp và critical security pairs được test riêng |
| **AC-12** | URL sử dụng variable name, không dùng display label |
| **AC-13** | Multi-value URL truyền lặp cùng query parameter |
| **AC-14** | Dashboard links giữ đúng time range và variables khi được bật |
| **AC-15** | Data links dùng đúng field/raw values |
| **AC-16** | Target dashboard mapping variable names rõ ràng |
| **AC-17** | URL encoding hoạt động với special characters |
| **AC-18** | skipUrlSync/hidden variables được kiểm tra sau reload |
| **AC-19** | Repeated panels có số lượng đúng với values |
| **AC-20** | Horizontal/vertical repeat và Max per row được kiểm tra |
| **AC-21** | Generated panels không bị chỉnh riêng theo cách sẽ mất sau reload |
| **AC-22** | Auto/Custom layout và Rows/Tabs được test |
| **AC-23** | Bố cục hoạt động ở viewport rộng/hẹp và zoom |
| **AC-24** | Long labels, empty data và stress selection không làm dashboard unusable |
| **AC-25** | Viewer/RBAC và datasource permissions được kiểm tra |
| **AC-26** | Show/hide không bị dùng thay security controls |
| **AC-27** | Query Inspector/Explore được dùng để xác minh interpolation |
| **AC-28** | Case study/lab có evidence và NOT TESTED đúng chỗ |

## 19. Checklist trước khi phát hành dashboard

### Variables và filters

- [ ] Mỗi variable có tên, label, description và raw values rõ.
- [ ] Single-value và multi-value đều được test.
- [ ] All/custom All có semantics được ghi.
- [ ] Empty/no options/stale values có behavior xác định.
- [ ] Chained variables được test sau khi đổi parent.
- [ ] Regex/SQL formatter và special characters đã xác minh.
- [ ] Không có filter nào vô tình bỏ environment/tenant boundary.
- [ ] Variable queries không quá tốn kém.

### Links và URL state

- [ ] Variable name trong URL đúng với target.
- [ ] Multi-value query parameters lặp đúng.
- [ ] Time range và timezone được truyền đúng.
- [ ] Dashboard links và data links được test riêng.
- [ ] Variable names khác nhau có mapping rõ.
- [ ] Special characters được URL-encode.
- [ ] Hidden/skipUrlSync variables được test sau reload.
- [ ] URL không chứa tokens, secrets hoặc PII.

### Layout và interaction

- [ ] Repeated panels/rows/tabs đúng số lượng.
- [ ] Horizontal/vertical repeat và Max per row phù hợp.
- [ ] Generated panel behavior sau reload đã được hiểu.
- [ ] Auto/Custom layout được test.
- [ ] Desktop/laptop/viewport hẹp/zoom được kiểm tra.
- [ ] Title, legend, table và tooltip không bị cắt khó hiểu.
- [ ] All/stress selection không làm dashboard quá tải.
- [ ] Link trong từng repeated panel dùng đúng service context.

### Quyền và bằng chứng

- [ ] Viewer có quyền mở dashboard và datasource cần thiết.
- [ ] 403, No data, empty result và query error được phân biệt.
- [ ] Show/hide không thay thế RBAC.
- [ ] Explore/Query Inspector evidence được lưu theo policy.
- [ ] Test matrix có expected/actual result và PASS/FAIL.
- [ ] Mục chưa thử ghi NOT TESTED.
