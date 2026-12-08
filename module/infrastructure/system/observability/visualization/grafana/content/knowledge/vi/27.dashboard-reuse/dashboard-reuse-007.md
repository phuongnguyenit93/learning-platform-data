# Import dashboard có sẵn và ánh xạ lại nguồn dữ liệu

## 1. Mục tiêu bài học

Trong chương **Tái sử dụng dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana giúp người vận hành tạo và dùng lại những dashboard quan sát metrics, logs và traces từ Prometheus, Loki, Tempo hoặc các nguồn tương thích. Thay vì xây mọi panel từ đầu, ta có thể import một dashboard do nhóm khác tạo, từ thư viện Grafana.com hoặc từ tệp JSON đã export.

**Import thành công về mặt giao diện không đồng nghĩa dashboard đã dùng đúng dữ liệu.** Một dashboard có thể mở được nhưng toàn bộ panel báo `No data`, query trỏ nhầm production/staging, biến `instance` không có giá trị, hoặc nút mở trace chuyển sang Tempo ở môi trường khác. Trọng tâm bài học là **ánh xạ lại data sources và kiểm tra hành vi sau import** để dashboard vừa chạy được vừa diễn giải đúng.

Sau bài học, người học có thể:

1. Phân biệt import dashboard, copy/Save as, library panel và dashboard provisioning.
2. Chọn dashboard mẫu phù hợp với exporter, metrics, labels, plugin và phiên bản Grafana.
3. Import qua **Grafana.com dashboard ID/URL**, upload JSON hoặc dán JSON.
4. Phân biệt Grafana.com dashboard ID, dashboard UID, data source UID và database ID.
5. Hiểu cách data source được khai báo bằng tên, kiểu (type), UID, placeholder hoặc variable trong dashboard JSON.
6. Ánh xạ Prometheus, Loki và Tempo tới các data sources thực tế, không dựa hoàn toàn vào default data source.
7. Rà soát panel queries, template variables, annotations, expressions, data links và trace/log correlation.
8. Xử lý những trường hợp import không hiện chọn data source, UID cũ còn sót, thiếu plugin hoặc thiếu metric.
9. Tránh ghi đè dashboard có sẵn, lỗi phân quyền và nhập dashboard từ nguồn không đáng tin.
10. Thực hiện lab, nghiệm thu bằng checklist và quyết định khi nào cần provisioning/Git Sync thay cho import thủ công.

> **Phạm vi:** tên data source, UID, nhãn, metric và giá trị trong ví dụ là giả lập. Giao diện Grafana thay đổi theo phiên bản, chế độ dashboard Classic/V2 Resource và edition. Người học phải xác nhận môi trường thật trước khi chạy; không được suy ra một dashboard đang quan sát production chỉ từ tên hiển thị của nó.

## 2. Vì sao tái sử dụng dashboard cần ánh xạ nguồn?

Dashboard thường chứa **định nghĩa giao diện và truy vấn**, không mang theo dữ liệu quan sát. Khi import vào Grafana mới:

- Panel Time series cần biết gửi PromQL tới **Prometheus/Mimir nào**.
- Panel Logs cần biết gửi LogQL tới **Loki nào**.
- Trace panel/drilldown cần biết gửi TraceQL hoặc trace ID tới **Tempo nào**.
- Template variable có thể lấy options từ một data source riêng.
- Annotations, panel links hoặc data links có thể vẫn giữ liên kết của hệ thống cũ.
- Những metric/label names cụ thể có thể không tồn tại ở nơi mới.

Nếu không kiểm tra, dashboard sẽ có **cấu trúc đúng nhưng phạm vi dữ liệu sai**.

### 2.1. Sơ đồ import và kiểm chứng

~~~mermaid
flowchart TD
    A[Dashboard mẫu: Grafana.com hoặc JSON] --> B[Kiểm tra nguồn và dependencies]
    B --> C[Chuẩn bị data sources tại Grafana đích]
    C --> D[Import và chọn folder/UID]
    D --> E[Map Prometheus / Loki / Tempo]
    E --> F[Kiểm tra panels, variables, annotations]
    F --> G{Metrics/logs/traces đúng scope?}
    G -->|Không| H[Sửa UID, query, labels hoặc links]
    H --> F
    G -->|Có| I[Kiểm tra quyền Viewer và lưu phiên bản]
~~~

### 2.2. “Dùng lại” không phải “sao y”

| Thành phần | Thường tái sử dụng tốt | Cần kiểm tra tại môi trường đích |
|---|---|---|
| Bố cục rows/panels | Có | Vị trí, màn hình hẹp, panel types |
| Visualization options | Thường có | Unit, thresholds, overrides, transformations |
| PromQL/LogQL/TraceQL | Chỉ nếu schema tương thích | Metric names, labels, recording rules, retention |
| Data source references | Phải ánh xạ | UID, type, quyền, tenant, endpoint |
| Variables | Cần hiệu chỉnh | Query/options, All/multi-select, mặc định |
| Drilldown links | Cần kiểm chứng | Dashboard UID, ds UID, trace ID, time range |
| Plugin panels | Cần tương thích | Plugin đã cài, edition và quyền |
| Alerting | Không được giả định đi theo | Rules, contact points và quyền được quản lý riêng |

Dashboard import là **điểm bắt đầu có cấu trúc**, không thay thế bước thiết kế và kiểm chứng theo yêu cầu của nhóm dùng.

## 3. Phân biệt các cách tái sử dụng

| Cách làm | Phù hợp với | Điểm khác |
|---|---|---|
| **Import từ Grafana.com** | Dùng mẫu cộng đồng hoặc chính thức | Chọn dashboard ID/URL và revision; thường cần map nguồn |
| **Import JSON** | Chuyển mẫu giữa môi trường, nhận từ team khác | Kiểm tra model/UID/placeholder; review JSON trước |
| **Save as / Copy dashboard** | Tạo biến thể trong cùng instance | Có thể giữ các datasource references của bản gốc; cần rà soát |
| **Library panel** | Tái sử dụng một panel giữa dashboards | Chia sẻ panel, không thay thế import cả dashboard |
| **Dashboard provisioning** | Triển khai nhất quán bằng file/IaC | JSON/YAML được quản lý ngoài UI; cần quy trình thay đổi |
| **Git Sync** | Quản trị dashboards trong repo ở môi trường hỗ trợ | Import/commit theo workflow repository, không giống import thường |

### 3.1. Không nhầm JSON với dữ liệu

Một JSON dashboard có thể chứa title, panels, queries, field options, datasource references, variables và links. Nó **không tự tạo** Prometheus metrics, Loki logs hay Tempo traces. Không có nguồn dữ liệu phù hợp, import vẫn có thể tạo dashboard trống dữ liệu.

### 3.2. Không nhầm dashboard và panel library

Nếu muốn một panel CPU duy nhất có chung logic cho nhiều dashboards và hỗ trợ cập nhật tập trung, cân nhắc **Library panel**. Nếu muốn toàn bộ bố cục dashboard trên môi trường khác, import JSON hoặc provisioning thường phù hợp hơn.

### 3.3. Không nhầm export nội bộ với export dùng ở instance khác

Trong Grafana hiện hành, màn hình **Export as code** có tùy chọn **Share dashboard with another instance** để loại bỏ một số thông tin gắn với instance nguồn. Với phiên bản cũ, tên tùy chọn có thể là **Export for sharing externally**. Không giả định tệp JSON thường đã chứa đầy đủ placeholders; cần kiểm tra references thực tế.

## 4. Preflight: chọn đúng mẫu và kiểm tra nguồn

Trước khi import, hãy ghi rõ lý do dùng mẫu và những thứ phải có.

### 4.1. Câu hỏi về dashboard mẫu

1. Dashboard phục vụ câu hỏi nào: host USE, ứng dụng RED, Kubernetes hay distributed tracing?
2. Nguồn là dashboard chính thức, cộng đồng, repo nội bộ hay tệp nhận qua chat?
3. Dashboard đang dùng revision/version nào? Chọn bản phù hợp với Grafana đích.
4. Những panel plugins, data source plugins và exporters nào được yêu cầu?
5. Query dựa trên metric raw, recording rules, histograms, log labels hay trace attributes nào?
6. Có hidden variables, annotations, external links, embedded scripts hay transformations nào cần review không?
7. Có đặc tả scope/tenant hoặc yêu cầu security/phân quyền không?

Ví dụ một dashboard Node Exporter sẽ không có số nếu Prometheus chưa scrape Node Exporter, kể cả bạn đã chọn đúng Prometheus data source.

### 4.2. Bảng inventory trước import

| Mục | Môi trường nguồn (ví dụ) | Môi trường đích (lab) | Cần kiểm |
|---|---|---|---|
| Grafana | Staging Grafana | Lab Grafana | Phiên bản và dashboard model |
| Metrics | Prometheus `prom-old` | `prom-lab` | Query API, metrics và scrape |
| Logs | Loki `loki-old` | `loki-lab` | Tenant, labels, retention |
| Traces | Tempo `tempo-old` | `tempo-lab` | Trace ID lookup, TraceQL |
| Plugin panels | Plugin X | Chưa cài | Cài đặt/chính sách tương thích |
| Dashboard folder | `App Monitoring` | `Training/Imported` | Permissions, quyền sửa |
| Dashboard UID | `checkout-observe` | Chưa có | Có trùng UID không? |
| Environment | production | lab | Không đưa dữ liệu prod vào lab |

Đặt tên data sources rõ mục đích: `prom-lab`, `loki-lab`, `tempo-lab`. Không chỉ dùng tên `Prometheus` cho nhiều tenants nếu người vận hành có thể chọn sai.

### 4.3. Quyền cần thiết

Người import phải có quyền tạo hoặc lưu dashboard trong folder đích. Người quản trị hoặc người được cấp quyền phù hợp cần cấu hình data sources. Quyền xem dashboard không đồng nghĩa quyền truy vấn mọi datasource; trong Grafana Cloud/Enterprise có thể cấu hình query permissions theo nguồn.

Không nên giải quyết lỗi permission bằng cách cấp Admin hàng loạt. Chỉ cấp quyền cần thiết cho nhiệm vụ và đúng tenant.

### 4.4. Lựa chọn mẫu có rủi ro thấp

Ưu tiên mẫu có:

- Mô tả rõ data source và exporter.
- Query và variables có thể xem lại, không phụ thuộc tên metric bí mật.
- Revision được công bố và nguồn đáng tin.
- Ít plugin ngoài lõi hoặc plugin đã được duyệt.
- Link tới tài liệu metric và phạm vi sử dụng.
- Không chứa queries có thể tạo tải lớn ngoài dự kiến.

## 5. Chuẩn bị Prometheus, Loki và Tempo tại Grafana đích

Thêm hoặc xác minh data sources **trước khi import** để bước mapping có đối tượng hợp lệ.

### 5.1. Prometheus

Trong Grafana, mở **Connections → Data sources**, chọn Prometheus phù hợp và dùng **Save & test** (hoặc kiểm tra từ người quản trị nếu nguồn đã provision). Với Explore thử một query có kết quả:

~~~promql
up
~~~

Nếu bài lab cần Node Exporter:

~~~promql
node_cpu_seconds_total
~~~

Nếu một query trả rỗng, kiểm tra job/instance labels và target scrape. Không kết luận data source lỗi chỉ vì metric tùy ứng dụng không tồn tại.

### 5.2. Loki

Xác nhận Loki datasource kết nối được và tenant/header đúng. Dùng Explore tìm một stream có thật; ví dụ khi lab có label `service_name`:

~~~logql
{service_name="checkout"} |= "error"
~~~

Đây là truy vấn minh họa; nếu hệ thống dùng label `app` hoặc `service`, phải thay đúng. Phân biệt No data do label/time range với lỗi kết nối/permission.

### 5.3. Tempo

Xác nhận Tempo datasource có thể mở trace ID hoặc chạy TraceQL search với dữ liệu lab:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Nếu không có traces trong time range, query không trả kết quả dù data source vẫn hoạt động. Kiểm tra tenant, retention và instrumentation.

### 5.4. Đừng tin default data source tự sửa mapping

Chọn `prom-lab` làm **Default** giúp Grafana điền mặc định trong một số thao tác tạo query mới, nhưng **không bảo đảm** nó thay thế UID Prometheus cũ đã được hard-code trong JSON import. Cần nhìn chính từng panel/query/variable.

### 5.5. Ma trận kiểm tra ba tín hiệu

| Data source | Kiểm tra kết nối | Kiểm tra semantics | Đường đi phụ thuộc |
|---|---|---|---|
| Prometheus | `up` hoặc metric có thật | Counter rate, labels, scrape interval | Exemplars → Tempo |
| Loki | LogQL có stream | Service/level/trace_id labels | Derived fields → Tempo |
| Tempo | TraceQL/trace ID | Resource/spans, sampling, retention | Trace to logs/metrics |

Một dashboard đa tín hiệu không được coi là đạt nếu mỗi panel hiển thị dữ liệu của **một tenant khác nhau**.

## 6. Import qua Grafana.com dashboard ID hoặc URL

Grafana.com có thư viện dashboards chính thức và cộng đồng tại [grafana.com/grafana/dashboards](https://grafana.com/grafana/dashboards/). Chọn dashboard phù hợp mục tiêu quan sát và đọc mô tả yêu cầu data source/plugin.

### 6.1. Các bước import qua UI

Theo tài liệu Grafana hiện hành:

1. Trong instance đích, mở **Dashboards**.
2. Chọn **New → Import dashboard** (tên menu có thể là Import ở phiên bản cũ).
3. Dán **Grafana.com dashboard URL hoặc ID** vào trường được cung cấp.
4. Chọn **Load** để nạp định nghĩa dashboard.
5. Xem title, folder, UID, metric prefixes và các tùy chọn được hiển thị.
6. Nếu Grafana yêu cầu chọn data source, chọn **nguồn đúng hệ thống đích**; với dashboard đa nguồn, rà từng lựa chọn.
7. Chọn **Import**.
8. Mở dashboard mới và thực hiện **nghiệm thu dữ liệu**, không dừng ở thông báo import thành công.

Không dùng một ID số giả tạo từ bài học và mong nó phải tồn tại; người học chọn một dashboard thật trong thư viện hoặc dùng tệp JSON có sẵn tại lab.

### 6.2. Grafana.com ID không phải dashboard UID

Ví dụ URL thư viện có phần ID số:

~~~text
https://grafana.com/grafana/dashboards/<dashboard-catalog-id>
~~~

Đó là **ID trên danh mục Grafana.com** để tìm mẫu. Nó không phải UID của dashboard trong Grafana đích. Sau khi import, dashboard đích sẽ có UID riêng; UID được dùng trong đường dẫn dashboard và trong nhiều liên kết nội bộ.

### 6.3. Khi import không thấy bước chọn nguồn

Không phải mọi JSON đều có data source placeholders để import wizard yêu cầu mapping. Có thể JSON chứa datasource UID cố định, dashboard datasource variable, hoặc panel dùng default/mixed source. Khi đó:

- Hoàn thành import trong folder thử nghiệm nếu bảo đảm không ghi đè.
- Mở một panel → **Edit → Query** và xem data source thực tế.
- Kiểm tra **Dashboard settings → Variables**, annotations và links.
- Nếu UID cũ không tồn tại, thay bằng đúng data source UID tại đích và lưu.
- Chỉ coi mapping đạt sau khi các queries trả dữ liệu **đúng môi trường**.

### 6.4. Nếu thiếu mạng ra Grafana.com

Import bằng URL/ID có thể thất bại nếu môi trường không truy cập được danh mục Grafana.com. Khi được phép, tải JSON từ nguồn tin cậy qua quy trình của tổ chức, review nội dung và dùng **Upload JSON** thay vì mở thêm quyền mạng tùy tiện.

## 7. Import từ tệp JSON hoặc dán JSON

### 7.1. Cách export từ instance nguồn

Trong Grafana hiện hành:

1. Mở dashboard nguồn có quyền export.
2. Chọn **Export → Export as code**.
3. Chọn model phù hợp: **Classic** hoặc **V2 Resource** theo nhu cầu tương thích.
4. Khi chuyển sang instance khác, xem tùy chọn **Share dashboard with another instance** để loại bỏ thông tin gắn với instance nguồn khi được hỗ trợ.
5. **Download file** hoặc **Copy to clipboard**.
6. Review nội dung trước khi đưa vào repo hoặc gửi cho người khác.

Với các phiên bản cũ, UI/export option có thể mang tên khác. **Classic JSON** thường thuận tiện khi trao đổi với nhiều phiên bản/cộng đồng; V2 Resource là model hiện hành cho bố cục nâng cao ở phiên bản mới, không được tự coi hai schema là tương đương.

### 7.2. Import JSON

1. Vào **Dashboards → New → Import dashboard**.
2. Chọn **Upload JSON file** hoặc dán nội dung JSON vào ô tương ứng.
3. Chọn **Load** khi giao diện yêu cầu.
4. Đổi title/folder/UID nếu cần tạo bản thử nghiệm riêng.
5. Chọn data source mapping nếu có lựa chọn.
6. Chọn **Import**, sau đó kiểm tra panels, variables, links và permissions.

### 7.3. Trước khi import tệp từ nguồn không tin cậy

Không tự động tin JSON chỉ vì nó parse được. Review:

- Query expression, regex, range, step và số series có thể tạo.
- Datasource type/UID và các tham chiếu đến nguồn ngoài.
- External URLs, data links, annotations và template variables.
- Plugin IDs, HTML/content và các plugin chưa được duyệt.
- Dashboard UID/title có nguy cơ trùng, folder permissions.
- Thông tin nhạy cảm vô tình xuất hiện trong text panels, URLs hoặc query strings.

Việc import thông thường **không cấp thêm quyền truy vấn backend**; nhưng một tài khoản có sẵn quyền mạnh có thể vô tình chạy queries đắt tiền hoặc truy vấn sai tenant. Nên bắt đầu trong môi trường lab/sandbox và time range hẹp.

## 8. Hiểu đúng tên, kiểu và UID của data source

Đây là phần quan trọng nhất của ánh xạ nguồn. Grafana phân biệt **data source name**, **data source type** và **data source UID**.

### 8.1. Ba thuộc tính khác nhau

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| Name | `Prometheus Lab` | Tên hiển thị để người dùng chọn; có thể được đổi |
| Type/plugin ID | `prometheus`, `loki`, `tempo` | Loại plugin thực hiện query và cấu hình query editor |
| UID | `prom-lab` | Định danh ổn định của data source trong tổ chức Grafana |

Một data source Prometheus có tên mới tại instance đích **không tự có cùng UID** với data source Prometheus ở instance nguồn. Hai UID khác nhau dù URL backend trỏ cùng server; hai data sources có cùng type cũng có thể trỏ hai tenants hoặc environments khác nhau.

### 8.2. Các loại ID dễ nhầm

| Tên trường/khái niệm | Ví dụ minh họa | Không được nhầm với |
|---|---|---|
| Grafana.com catalog ID | `12345` trong URL thư viện | Dashboard UID trong Grafana đích |
| Dashboard UID | `checkout-health-lab` | Data source UID |
| Dashboard database ID (Classic) | `id: 78` | Grafana.com ID, giá trị portable |
| Data source UID | `prom-lab` | Dashboard UID |
| Panel ID | `id: 4` | Dashboard/panel URL stable identity riêng |
| Query refId | `A`, `B` | Data source hoặc dashboard UID |

Dashboard UID được dùng để định danh dashboard và tạo đường dẫn ổn định. Database ID trong Classic JSON có tính nội bộ với instance; không nên dựa vào nó khi di chuyển.

### 8.3. Classic JSON có thể tham chiếu data source bằng object

Đoạn JSON dưới đây **chỉ minh họa một phần của panel**, không phải toàn bộ dashboard có thể import độc lập:

~~~json
{
  "id": 1,
  "title": "HTTP requests per second",
  "type": "timeseries",
  "datasource": {
    "type": "prometheus",
    "uid": "prom-source-old"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum(rate(http_requests_total[5m]))"
    }
  ]
}
~~~

`prom-source-old` là UID ở Grafana nguồn. Nếu instance đích chỉ có `prom-lab`, panel có thể không tìm được data source. Sau import, chỉnh panel để nó tham chiếu đúng `prom-lab`. Mặc dù cả hai cùng type `prometheus`, Grafana không được phép tự đoán backend nào là production hay lab.

Một số Classic dashboards cũ lưu datasource ở dạng chuỗi name hoặc tham chiếu mặc định, trong khi dashboard V2 Resource có schema khác. Hãy kiểm tra model thực tế thay vì tìm một chuỗi JSON cố định cho mọi phiên bản.

### 8.4. Placeholder datasource input trong export dùng lại

Đối với **Classic dashboard JSON đã export theo cách hỗ trợ chia sẻ**, có thể gặp `__inputs` mô tả nguồn cần map và placeholder `${DS_PROMETHEUS}` trong panels.

Đoạn trích minh họa:

~~~json
{
  "__inputs": [
    {
      "name": "DS_PROMETHEUS",
      "label": "Prometheus",
      "type": "datasource",
      "pluginId": "prometheus",
      "pluginName": "Prometheus"
    }
  ],
  "panels": [
    {
      "id": 1,
      "title": "Requests",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "${DS_PROMETHEUS}"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total[5m]))"
        }
      ]
    }
  ]
}
~~~

Importer có thể hiện trường **Prometheus** để chọn nguồn tại Grafana đích, rồi thay placeholder. Nhưng không phải mọi JSON đều có `__inputs`, và không phải mọi reference đều chắc chắn được rewrite. Luôn kiểm tra kết quả trong panel editor và variables, đặc biệt dashboard có **hai data sources cùng type**.

### 8.5. Data source variable khác import input

Một dashboard có thể có biến kiểu **Data source** để người xem chuyển giữa các Prometheus khác nhau sau khi import:

~~~json
{
  "name": "datasource",
  "type": "datasource",
  "query": "prometheus"
}
~~~

Đoạn trên là phần minh họa của `templating.list` ở Classic model. Đây là **dashboard runtime variable**, không phải `__inputs` trong import wizard. Nó có thể cho phép người dùng chọn nguồn trong dashboard, nhưng chỉ khi options/permissions đúng và panel queries thực sự dùng biến đó.

### 8.6. Biến không thay thế datasource UID trong mọi vị trí

Ngay cả khi panel A dùng `$datasource`, panel B có thể hard-code `prom-source-old`; annotation hoặc query variable cũng có thể dùng một UID khác. Cần **inventory toàn bộ references**, không chỉ xem dropdown data source đầu trang.

## 9. Các nơi cần rà soát mapping sau import

Một dashboard có thể chứa references data source ở nhiều cấp. Đây là checklist theo thứ tự ưu tiên:

| Vị trí | Tại sao cần kiểm | Dấu hiệu sai |
|---|---|---|
| **Panel query** | Trực tiếp chạy PromQL/LogQL/TraceQL | Data source not found, query lỗi, sai tenant |
| **Panel với mixed data sources** | Mỗi target có thể dùng loại khác nhau | Một series có dữ liệu, series khác lỗi |
| **Dashboard variables** | Dropdown values truy vấn qua data source | Variable rỗng hoặc không đổi khi chọn environment |
| **Annotations** | Overlay deploy/events từ nguồn riêng | Mất annotations hoặc chỉ có dữ liệu từ staging |
| **Transformations** | Join/reduce của nhiều queries | `No data` do A/B không có cùng timestamps/labels |
| **Data links** | Chuyển từ metric sang log/trace/dashboard khác | Link tới dashboard UID/trace backend cũ |
| **Alert/rule references** | Có thể được quản lý riêng | Import dashboard không tạo đủ alerting workflow |
| **Text/description/links** | Có thể chứa URL và tên nguồn cũ | Chú thích nói production nhưng đang xem lab |
| **Panel plugins** | Cách render phụ thuộc plugin | Missing plugin hoặc panel error |

### 9.1. Rà soát panel queries theo nguồn

Ví dụ dashboard mẫu có ba panels:

| Panel | Data source đúng | Query/cách kiểm |
|---|---|---|
| HTTP 5xx % | Prometheus `prom-lab` | PromQL dùng counter được instrument |
| Error log entries | Loki `loki-lab` | LogQL labels và time range có logs |
| Trace search | Tempo `tempo-lab` | TraceQL hoặc trace ID còn lưu |

Kiểm tra từng panel từ **Edit → Query**. Nếu query trả data nhưng metadata thuộc environment khác, đó vẫn là **mapping sai**.

### 9.2. Kiểm tra dashboard variables

Trong **Dashboard settings → Variables** (hoặc trang cấu hình variables của phiên bản đang dùng), kiểm tra:

- Variable `job`/`instance` lấy dữ liệu từ Prometheus nào.
- Variable `service`/`environment` phụ thuộc những labels thực tế nào.
- Variable `datasource` có bao gồm cả nguồn không được phép chọn không.
- Current selection/default sau import có hợp lệ không.
- `All`, multi-value và chained variables có dùng matcher phù hợp không.

Ví dụ một Query variable dùng cú pháp Grafana để lấy giá trị:

~~~text
label_values(up, job)
~~~

Đây là cú pháp/query mode của Grafana Prometheus variable, **không phải câu lệnh PromQL thuần** để chạy trong một metric panel. Nếu `up` có label `job` khác với mẫu, cần đổi expression.

### 9.3. Kiểm tra annotations

Dashboard được import có thể vẫn dùng annotation từ nguồn cũ. Khi deploy markers biến mất, người xem dễ kết luận sai không có deploy trong incident. Kiểm tra data source của annotation query, tags/labels và thời gian. Không dùng annotation “có lên hình” ở staging làm bằng chứng về production.

### 9.4. Kiểm tra Mixed datasource

Một panel **Mixed** có nhiều targets với datasource riêng. Khi import, data source selector ở cấp panel có thể là `-- Mixed --` trong khi từng target A/B vẫn trỏ UID cũ. Mở từng target để xác nhận.

### 9.5. Kiểm tra Expressions/transformations

Ví dụ:

~~~text
Query A: total HTTP requests/s từ Prometheus Lab
Query B: HTTP 5xx requests/s từ Prometheus Lab
Expression C: 100 * B / A
Transformation: Reduce (Last non-null)
~~~

Nếu A lấy ở lab nhưng B lấy ở prod, tỷ lệ có thể là con số hợp lệ về toán học nhưng **không còn ý nghĩa thống kê**. Sau mapping, xác minh A và B cùng scope và cùng đơn vị, kiểm tra denominator 0/No data.

## 10. Ánh xạ không sửa được mọi khác biệt metric/label

Data source mapping chỉ đổi **nơi gửi query**. Nó không tự dịch tên metrics, labels, recording rules, log streams hay TraceQL attributes.

### 10.1. Prometheus: tên metric khác

Dashboard nguồn dùng:

~~~promql
sum by (service) (
  rate(http_server_requests_seconds_count{
    service=~"$service"
  }[$__rate_interval])
)
~~~

Môi trường đích có thể instrument metric khác:

~~~promql
sum by (service) (
  rate(http_requests_total{
    service=~"$service"
  }[$__rate_interval])
)
~~~

Hai metric names không mặc nhiên tương đương. Phải đối chiếu định nghĩa **request/response population**, units và labels, rồi mới thay query. Không đổi tên chuỗi bằng text replacement nếu semantics chưa rõ.

### 10.2. Counter, gauge và histogram

| Query/metric kiểu mẫu | Khi chuyển môi trường cần xác minh |
|---|---|
| `rate(requests_total[5m])` | Counter còn có cùng reset/scrape semantics không? |
| `node_memory_MemAvailable_bytes` | Node Exporter/Linux có metric này không? |
| `histogram_quantile()` | Có bucket `le` hoặc native histogram phù hợp không? |
| `avg_over_time()` | Gauge và khoảng tính có đúng không? |
| Recording rule | Tên rule và labels có tồn tại trong backend không? |

Không sửa một panel p95 bằng cách thay histogram query thành average duration chỉ để tránh No data. Đó là **đổi câu hỏi đo lường** và phải review title, unit, limits.

### 10.3. Label names và environment

Nguồn cũ có `namespace`, `app`, `cluster`; đích có `k8s_namespace_name`, `service_name` hoặc labels khác. Cần tạo bảng mapping semantics và sửa variables/query từng nơi:

| Nguồn (giả lập) | Đích (giả lập) | Cần xác minh |
|---|---|---|
| `app` | `service` | Một giá trị app có tương ứng một service không? |
| `env` | `environment` | Cùng convention prod/staging không? |
| `pod` | `pod_name` | Labels có thực sự trên mọi metrics không? |
| `http_status` | `status_code` | Là mã số hay string; có cùng phạm vi không? |

Nếu hai sources có labels khác, mapping đúng UID vẫn có thể tạo **No data** cho query selector.

### 10.4. Loki: tên stream labels khác

Mẫu LogQL từ nguồn:

~~~logql
{app="checkout", env="prod"} |= "error"
~~~

Đích có thể dùng:

~~~logql
{service_name="checkout", environment="production"} |= "error"
~~~

Đây không chỉ là thay ký tự: cần xem labels thật và kiểm tra log pipeline, tenant, time range, retention. Một request có thể có nhiều log lines; không gọi kết quả đếm logs là HTTP request error count.

### 10.5. Tempo: resource attributes có thể khác

TraceQL ví dụ:

~~~traceql
{
  resource.service.name = "checkout"
  && span:status = error
}
~~~

Nếu instrumentation không ghi span status error hoặc tên service không trùng, query trống. Kiểm tra một trace thật trong Tempo để biết resource/span attributes. Mapping datasource UID không bổ sung spans còn thiếu.

### 10.6. Time range và retention

Dashboard mẫu có default Last 7 days; Tempo lab chỉ lưu 24 giờ hoặc Loki có retention ngắn. Khi mở dashboard, các panel có thể No data chỉ vì range không còn dữ liệu. Thử **Last 15 minutes/1 hour** phù hợp và absolute range có known events trước khi sửa query.

## 11. Kiểm tra dashboard UID, folder và nguy cơ ghi đè

### 11.1. Dashboard UID cần duy nhất trong tổ chức

UID khác với title. Hai dashboards có title tương tự có thể nằm ở folders khác nhau, nhưng UID phải không xung đột trong phạm vi Grafana organization. Khi import, Grafana có thể yêu cầu xử lý UID trùng; **không chọn overwrite mà chưa có chủ sở hữu phê duyệt**.

| Mục tiêu | Cách làm khuyến nghị |
|---|---|
| Tạo bản lab độc lập | Title khác và UID mới; folder Lab/Imported |
| Chuyển dashboard sang Grafana mới và giữ deep links | Có thể giữ UID cũ nếu chắc chắn không xung đột |
| Cập nhật dashboard production đang có | Review version/diff, backup, quy trình approval |
| Tạo biến thể theo team | Save as/copy với UID mới, kiểm tra data sources |

### 11.2. Database ID không phải khóa di chuyển

Classic JSON có thể có trường `id` và `uid`. `id` là định danh database trong instance, không nên sao chép như một cam kết giữ bản ghi giữa environments. `uid` quan trọng cho URL và references; cân nhắc giữ hay thay dựa trên mục tiêu import.

### 11.3. Folder quyết định tính tìm thấy và quyền

Chọn folder đúng để người dùng tìm được dashboard và để quyền phù hợp. Dashboard nằm đúng `Training/Imported` không có nghĩa data sources đã bị giới hạn query; cần kiểm cả dashboard/folder permissions và data source/backend permissions.

### 11.4. Backup và ghi nhận nguồn

Trước khi thay đổi dashboard có sẵn:

- Xuất bản JSON hoặc giữ commit trong repo theo quy trình tổ chức.
- Ghi dashboard UID/title/folder và người sở hữu.
- Ghi nguồn dashboard ID/URL, revision, Grafana version.
- Lưu bảng mapping nguồn→đích.
- Ghi checklist nghiệm thu và các thay đổi query đã thực hiện.

Trong môi trường quan trọng, dùng version control và review thay vì sửa trực tiếp dashboard production bằng bản import chưa kiểm chứng.

## 12. Plugin, phiên bản và dashboard schema

Một dashboard mẫu có thể phụ thuộc **panel plugin** ngoài lõi Grafana. Khi plugin chưa được cài hoặc không tương thích, UI có thể báo missing plugin dù Prometheus/Loki/Tempo kết nối bình thường.

### 12.1. Kiểm tra plugin dependencies

| Thành phần | Ví dụ | Cách xử lý |
|---|---|---|
| Core Time series/Stat/Table | Có trong Grafana phù hợp | Kiểm tra version và options |
| Third-party panel plugin | Một visualization chuyên dụng | Xin phê duyệt, cài plugin tương thích hoặc thay bằng core panel |
| Data source plugin | Backend ngoài Prometheus/Loki/Tempo | Chỉ map được khi plugin hỗ trợ kiểu query tương ứng |
| Dashboard transformations | Join/reduce hoặc tính toán | Kiểm tra hành vi giữa phiên bản |
| Library panel refs | Panel dùng lại tại instance nguồn | Xác minh refs hoặc chuyển sang panel thường nếu cần |
| Annotations/links | Dẫn sang dashboard/URL khác | Kiểm tra UID, time range, quyền và external hosts |

Không cài plugin không rõ nguồn chỉ để xóa biểu tượng lỗi. Kiểm tra chính sách plugin của tổ chức và bảo mật của nguồn cung cấp.

### 12.2. Classic, V1 Resource và V2 Resource

Grafana hiện có nhiều JSON schema models:

- **Classic:** định dạng dashboard truyền thống, được dùng rộng rãi trong cộng đồng Grafana.com.
- **V1 Resource:** định nghĩa kiểu Kubernetes resource với Classic model trong `spec`; xuất hiện trong các phiên bản chuyển tiếp.
- **V2 Resource:** định dạng mới, hỗ trợ layouts nâng cao và conditional rendering; cấu trúc không giống Classic.

Khi import/export giữa versions, chọn model/format mà cả nguồn và đích hỗ trợ. Không tự thay `panels`/`templating` của Classic vào V2 Resource rồi kỳ vọng import hợp lệ. Với Grafana v12.4 trở về trước, tài liệu provisioning hướng dẫn chọn **Classic** khi cần tương thích.

### 12.3. Hành vi tính năng mới theo phiên bản

Ở các phiên bản Grafana mới, dashboard có thể dùng layout/variables/conditional features mà phiên bản cũ không hỗ trợ. Nếu import ra panel trống, không tìm thấy layout hoặc field option không hoạt động:

1. Xác nhận Grafana version/edition của nguồn và đích.
2. Xem JSON schema/model được export.
3. Kiểm tra plugin và component versions.
4. Chọn bản dashboard tương thích, hoặc chuyển đổi dưới sự kiểm thử.
5. Không lặng lẽ xóa một field chỉ để JSON parse được nếu nó thay đổi meaning.

### 12.4. Data source UID cố định và tính portable

Để dashboards-as-code dễ di chuyển, có thể provision data sources với UID ổn định giữa environments, **khi tổ chức cố ý thiết kế mapping**. Tuy nhiên dùng một UID giống nhau không có nghĩa backend giống nhau: UID ở prod có thể trỏ prod, UID ở lab trỏ lab. Cần có inventory và quyền rõ để tránh nhập nhầm dashboard từ môi trường khác.

## 13. Lab A: import dashboard có sẵn từ thư viện

### 13.1. Mục tiêu và điều kiện

Người học import một dashboard mẫu qua **Grafana.com ID/URL**, ánh xạ tới đúng Prometheus của lab, rồi chứng minh panels đang dùng metrics của lab. Cần Grafana với quyền tạo dashboard, Prometheus `prom-lab` hoạt động, exporter đúng loại và được phép truy cập thư viện hoặc JSON đã tải hợp lệ.

### 13.2. Bước 1 — Chọn dashboard

Mở [Grafana Dashboards](https://grafana.com/grafana/dashboards/) và chọn mẫu có data source Prometheus cùng exporter đang có. Đọc dashboard description, data source requirements, plugin requirements và revision/version. Nếu lab có Node Exporter, có thể chọn mẫu quan sát node; nếu chỉ có application metrics, chọn dashboard RED phù hợp.

### 13.3. Bước 2 — Xác minh Prometheus tại đích

Trong Explore chọn `prom-lab`:

~~~promql
up
~~~

Nếu dashboard dành cho Node Exporter, kiểm tra:

~~~promql
count by (job, instance) (
  node_cpu_seconds_total{mode="idle"}
)
~~~

Xác nhận series và labels tương ứng. Nếu metric không tồn tại, ghi **thiếu dependency**; import sẽ không tự cài exporter.

### 13.4. Bước 3 — Import từ ID/URL

1. Vào **Dashboards → New → Import dashboard**.
2. Dán URL hoặc ID của mẫu đã chọn; chọn **Load**.
3. Đặt title có hậu tố `- Lab` và folder `Training/Imported`.
4. Chọn UID mới để tránh ghi đè.
5. Nếu wizard yêu cầu chọn data source, chọn `prom-lab`.
6. Chọn **Import**.

Không tự nhập một catalog ID giả rồi chờ nó tải được. Không đổi metric prefixes theo phỏng đoán; kiểm tra metric names trước.

### 13.5. Bước 4 — Kiểm các panels

Mở ít nhất ba panels đại diện: Stat, Time series và panel phụ thuộc variable. Với từng panel:

- Query editor có đúng `prom-lab` không?
- Query có dùng metric và labels hiện có trong lab?
- Dữ liệu thuộc job/instance/environment mong muốn?
- Unit, interval, legend và aggregation có hợp lý?
- Với variable All/multi-value, query có mở scope quá rộng?

Dùng **Inspect → Data/Query** để xác minh khi cần. Không đánh giá PASS chỉ vì panel có số.

### 13.6. Bước 5 — Thử variables và lưu kết quả

Đổi instance/job, xác nhận các panels đổi đúng. Nếu dropdown rỗng, kiểm tra data source và query của variable. Ghi dashboard ID/revision, UID mới, folder, data source mapping và những query đã sửa.

| Tiêu chí | Kết quả mong đợi |
|---|---|
| Import | Có dashboard mới trong folder lab |
| UID | Không trùng dashboard đang tồn tại |
| Data source | Từng panel metrics dùng đúng `prom-lab` |
| Variables | Dropdown có options hợp lệ |
| Visualization | Có dữ liệu, unit và legend đúng |
| Bằng chứng | Ghi tên metric/job/instance thực tế |

**Kết quả đạt:** chứng minh được ít nhất ba panels lấy dữ liệu từ Prometheus đích và giải thích được vì sao import chưa đủ để xác nhận mapping.

## 14. Lab B: import JSON đa nguồn Prometheus, Loki, Tempo

Lab thứ hai dùng dashboard ứng dụng checkout giả lập để kiểm tra mapping ba loại tín hiệu, variables, annotations và liên kết điều tra.

### 14.1. Mô hình lab

~~~mermaid
flowchart TD
    A[JSON dashboard từ Grafana nguồn] --> B[Import wizard ở Grafana Lab]
    B --> C[PromQL: prom-lab]
    B --> D[LogQL: loki-lab]
    B --> E[TraceQL: tempo-lab]
    C --> F[Dashboard ứng dụng]
    D --> F
    E --> F
    F --> G[Variables, annotations, data links]
    G --> H[Viewer nghiệm thu]
~~~

### 14.2. Bước 1 — Chuẩn bị mapping

| UID nguồn giả lập | Type | UID đích giả lập | Kiểm chứng |
|---|---|---|---|
| `prometheus-old` | `prometheus` | `prom-lab` | Explore trả metric của lab |
| `loki-old` | `loki` | `loki-lab` | LogQL có log checkout |
| `tempo-old` | `tempo` | `tempo-lab` | TraceQL/trace ID mở được |

Tra cứu UID thật trong data source settings, không sử dụng nguyên giá trị giả lập. Ghi rõ tenant, environment, cluster và quyền của từng nguồn.

### 14.3. Bước 2 — Review JSON và import

Với Classic JSON, kiểm tra các vị trí thường chứa datasource references:

~~~text
dashboard uid / title / schemaVersion
__inputs (nếu có)
panels[*].datasource
panels[*].targets[*].datasource
templating.list[*].datasource
annotations.list[*].datasource
links, data links, plugin-specific settings
~~~

Đây chỉ là danh sách gợi ý; các schema mới có cấu trúc khác. Upload JSON vào **Import dashboard**, đặt UID/folder mới và map từng nguồn nếu wizard hỏi. Nếu không có trường chọn Tempo/Loki, phải kiểm tra và sửa sau import.

### 14.4. Bước 3 — Kiểm queries theo nguồn

Metrics Prometheus, nếu lab có metric/labels ví dụ:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    service="checkout"
  }[5m])
)
~~~

Logs Loki:

~~~logql
{service_name="checkout", environment="lab"}
|= "timeout"
~~~

Traces Tempo:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Ba query chỉ có kết quả nếu lab có dữ liệu tương ứng. Mục tiêu là xác minh **loại dữ liệu, nguồn và scope**, không yêu cầu một con số giả định.

### 14.5. Bước 4 — Variables và annotations

Kiểm tra `service`, `environment`, `instance` và các variable phụ thuộc. Nếu nguồn dùng `env` còn đích dùng `environment`, sửa query variable, panel selector, description và link theo mapping đã thống nhất. Với deploy annotations, kiểm tra data source và time range.

### 14.6. Bước 5 — Theo hành trình metrics → logs → traces

Cho Viewer thực hiện:

> Từ spike HTTP 5xx, mở logs hoặc traces cùng service/environment/thời gian. Hãy xác nhận bằng chứng nằm trong cùng incident.

Kiểm tra links có giữ time range/variables; Loki query chọn tenant và labels đúng; exemplar có trỏ đúng Tempo; trace ID còn retention. Không có exemplar thì thử Explore trace search, không kết luận trace không tồn tại.

### 14.7. Bước 6 — Nghiệm thu Viewer

| Nguồn/điểm kiểm | PASS khi | Cần sửa khi |
|---|---|---|
| Prometheus | Metrics thuộc lab và labels đúng | Trỏ nhầm prod hoặc metric thiếu |
| Loki | Logs đúng stream và thời gian | Tenant/label selector sai |
| Tempo | Trace đúng tenant/ID | UID/link sai, retention/sampling |
| Variables | All/multi-value hoạt động | Dropdown rỗng hoặc scope sai |
| Annotations | Deploy event đúng môi trường | Mất hoặc lẫn event staging |
| Links | Giữ context cần thiết | Explore/Tempo mở sai range |
| Viewer | Xem trong quyền được cấp | Bị denied hoặc cần Admin |

**Kết quả đạt:** ba data sources đã được kiểm chứng độc lập và Viewer hoàn thành ít nhất một luồng điều tra mà không tự chỉnh query editor.

## 15. Provisioning và Git Sync: khi nào không nên import thủ công?

Import UI thích hợp cho học tập và thử nghiệm. Khi một tổ chức vận hành nhiều environments/clusters, cập nhật thủ công dễ tạo **configuration drift**: mỗi nơi giữ một phiên bản query, UID hoặc variable khác nhau.

### 15.1. Provision data source trước dashboard

Grafana hỗ trợ cấu hình data source bằng YAML. Ví dụ **minh họa**, không chứa credentials:

~~~yaml
apiVersion: 1
datasources:
  - name: prom-lab
    type: prometheus
    uid: prom-lab
    access: proxy
    url: http://prometheus:9090
~~~

`http://prometheus:9090` giả định Grafana có thể truy cập hostname đó qua mạng/container network. Nếu Grafana chạy trong container, `localhost` thường chỉ container Grafana, không tự trỏ tới Prometheus trên host.

UID có thể cố định trong provisioning. Khi dashboard dùng `prom-lab`, hệ thống được chuẩn bị cùng UID sẽ giảm việc map thủ công, nhưng chỉ khi chủ động thiết kế UID cho đúng backend và tenant.

### 15.2. Dashboard provisioning khác data source provisioning

- **Data source provisioning:** tạo nguồn, UID, URL, auth và cấu hình query.
- **Dashboard provisioning:** tạo/cập nhật dashboard và folder theo nguồn cấu hình ngoài UI.

Provision dashboard **không bảo đảm** data source đã tồn tại, có metrics đúng hay được phép truy vấn. Trong luồng triển khai tự động, kiểm tra data source readiness và quyền trước khi publish dashboard.

### 15.3. UI edit có thể bị ghi đè

Theo tài liệu Grafana, nếu `allowUiUpdates: true`, sửa dashboard provisioned qua UI có thể lưu vào database; tuy nhiên **khi nguồn provisioning thay đổi, Grafana ghi đè database dashboard**. Nếu `allowUiUpdates: false`, người dùng không thể save thay đổi provisioned dashboard trong UI.

Do đó:

1. Không coi thao tác map UID trong UI của dashboard provisioned là sửa lâu dài.
2. Đưa thay đổi vào file/repo nguồn theo quy trình review.
3. Quản lý UID/folder, chú ý xung đột khi deploy.
4. Giữ bản rollback và kiểm tra lần import/deploy tiếp theo.

### 15.4. Git Sync trong phiên bản hỗ trợ

Grafana có Git Sync/as-code workflow cho dashboard ở môi trường hỗ trợ. Theo thông báo phát hành ngày 23/06/2026, từ Grafana **v13.1**, việc import JSON qua UI vào Git Sync–provisioned folder có thể đi qua bước chọn repository path, branch, commit message và workflow; tính năng phụ thuộc phiên bản/cấu hình.

Khác import thường:

- Repository path có ý nghĩa đối với xung đột tệp.
- Dashboard UID vẫn cần duy nhất trong organization.
- Thay đổi có thể cần review/merge trước khi hiển thị.
- Không nên tự giả định mọi instance có Git Sync hoặc dùng cùng quyền.

### 15.5. Chọn cách tái sử dụng theo mục tiêu

| Nhu cầu | Cách phù hợp |
|---|---|
| Học import và dùng mẫu 1 lần | Import UI |
| Copy dashboard trong cùng instance | Save as/Copy |
| Dùng một panel chuẩn ở nhiều dashboard | Library panel |
| Triển khai dashboard lên nhiều clusters | Provisioning/IaC với UID mapping rõ |
| Cần review, diff và history | Repo + Git Sync/IaC |
| Migrate dashboard production | Export/import có backup, quản lý UID, nghiệm thu |

## 16. Bảo mật, chi phí truy vấn và quản trị dashboard từ bên ngoài

Một dashboard JSON không cần chứa mã thực thi mới gây rủi ro: nó có thể đưa người xem tới URL không tin cậy, lộ thông tin nội bộ trong text panels hoặc chạy truy vấn rất đắt trên một backend lớn.

### 16.1. Checklist review trước khi import

1. **Nguồn:** ai phát hành, revision nào, có được tổ chức duyệt không?
2. **Plugin:** có plugin bên thứ ba chưa tin cậy hoặc không tương thích không?
3. **Queries:** có wildcard/regex rộng, time range dài, high-cardinality grouping không?
4. **Links:** external URLs và dashboard UID có dẫn tới nơi không mong muốn không?
5. **Sensitive content:** text panels, query strings, descriptions, variable defaults có chứa token/PII không?
6. **Mapping:** có thể vô tình chọn Prometheus production thay cho lab không?
7. **Overwrite:** dashboard UID/title/folder có xung đột với bảng đang vận hành không?

### 16.2. Thử với time range hẹp

Ban đầu, thử một số panels trong khoảng ngắn như Last 15 minutes, rồi mở rộng khi đã hiểu cardinality và chi phí query. Đừng bật auto-refresh rất dày cho dashboard có nhiều queries nặng ngay sau import. Nếu query plugin không được duyệt, dừng ở bước review; không cài plugin chỉ để “chạy được”.

### 16.3. Truy cập dữ liệu đúng quyền

Một data source được kết nối thành công không có nghĩa mọi Viewer nên truy vấn nó. Cần kiểm tra folder/dashboard permissions, quyền data source và quyền của backend tenant. Không dùng workaround bằng cách gắn data source production vào dashboard training để né thiếu dữ liệu.

### 16.4. Không nhầm import với external sharing

Import không tự mở dashboard ra Internet. Nhưng dashboard sau import có thể được share/snapshot/export theo quyền và tính năng của Grafana. Trước khi chia sẻ, kiểm tra tenant, data links, biến, retention, PII và chính sách tổ chức.

### 16.5. Có owner và version

Ghi người chịu trách nhiệm, dashboard source URL/ID/revision, Grafana version, mapping sources và danh sách plugin/metrics dependencies. Nếu không có owner, một dashboard nhập từ cộng đồng có thể bị bỏ quên nhưng vẫn được nhiều người tin dùng.

## 17. Nghiệm thu trước khi đưa dashboard vào sử dụng

Không định nghĩa “PASS” chỉ bằng việc panels không còn báo lỗi. Hãy chấm theo **nguồn đúng, số đo đúng, đường đi đúng, quyền đúng**.

### 17.1. Ma trận test cases

| ID | Kiểm thử | Điều kiện đạt |
|---|---|---|
| V1 | Dashboard UID và folder | Không ghi đè dashboard cũ; đúng folder |
| V2 | Đổi time range | Panels cập nhật đúng dữ liệu |
| V3 | Chọn service/environment | Không trộn production/staging |
| V4 | Prometheus queries | Metric, labels và đơn vị hợp lệ |
| V5 | Loki queries | Logs đúng stream, tenant, thời gian |
| V6 | Tempo queries | Trace/TraceQL tìm đúng dữ liệu |
| V7 | Query variables | Dropdown có giá trị hợp lệ |
| V8 | All/multi-value | Query scope và legend phản ánh lựa chọn |
| V9 | Annotations | Sự kiện đúng nguồn/time |
| V10 | Data links | Chuyển đúng dashboard/Explore/time |
| V11 | Mixed datasource A/B | Mỗi target dùng đúng nguồn |
| V12 | Missing metrics | No data được giải thích, không biến thành 0 |
| V13 | Viewer permission | Không cần Admin, không truy cập vượt quyền |
| V14 | Query performance | Không tạo tải bất thường |
| V15 | Plugin/layout | Không thiếu plugin hoặc unsupported panel |
| V16 | Bảo mật | Không lộ secrets/PII hoặc public links |

Nếu dashboard không có Tempo, V6 có thể ghi **Not applicable** thay vì PASS. Nếu đáng ra có Tempo nhưng chưa có backend, ghi **Blocked**; không bỏ qua.

### 17.2. Kiểm bằng sự kiện đã biết

Chọn một sự kiện lab/historical có thật, ví dụ thời điểm `http_requests_total` tăng và log sample cùng service. Dashboard phải giúp người xem tìm thấy chúng trong **cùng time range và tenant**. Cách này có giá trị hơn mở dashboard Last 24h rồi lướt qua vài đường biểu đồ.

### 17.3. So sánh với Explore

Nếu panel và Explore cho giá trị khác:

1. Kiểm tra cùng data source UID.
2. Kiểm tra cùng query/time range/timezone/step.
3. Kiểm tra variables đã nội suy, selectors và labels.
4. Kiểm tra transformations, value mappings và Stat reducer.
5. Kiểm tra relative time/time shift riêng của panel.

Không mặc định một panel sai vì Stat dùng Max còn Explore hiển thị chuỗi. Nhưng Description/legend cần diễn giải đúng reduction.

### 17.4. Nghiệm thu bằng tác vụ Viewer

Một Viewer không phải người import nên thực hiện:

> Tìm service có HTTP 5xx tăng trong khoảng lab, kiểm chứng request rate và mở logs/trace liên quan, không cần người nhập dashboard chỉ đường.

Nếu Viewer phải tự sửa data source mỗi lần mở panel hoặc không tìm được link, dashboard chưa sẵn sàng cho vận hành.

### 17.5. Biên bản nghiệm thu có thể sao chép

~~~text
Dashboard title / UID / folder:
Source: Grafana.com ID/URL hoặc JSON revision:
Grafana version:
Dashboard model: Classic / V1 / V2:
Owner:
Import date:

Source data sources -> destination:
Prometheus: __________ -> __________
Loki:       __________ -> __________
Tempo:      __________ -> __________

Metric/label dependencies:
Plugins:
Dashboard variables:
Annotations:
Drilldowns:
Viewer test role:
Known event / absolute time range:
Test cases PASS / FAIL / BLOCKED / N/A:
Các thay đổi đã sửa:
Các điểm chưa đạt và người phụ trách:
Người xác nhận nghiệm thu:
~~~

Biên bản nên được lưu theo quy trình của nhóm, không nhất thiết nằm trong Grafana. Không đưa passwords, tokens hoặc raw customer data vào biên bản.

## 18. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và xử lý |
|---|---|---|
| Import wizard không nạp ID | Không truy cập được Grafana.com, ID sai hoặc quyền/network hạn chế | Xác minh URL và nguồn; dùng JSON đã tải hợp lệ |
| Import báo JSON không hợp lệ | Sai syntax/model/schema hoặc tệp không phải dashboard | Review format Classic/V2 và version |
| Import đòi data source không có | Chưa tạo nguồn hoặc thiếu plugin | Tạo/provision nguồn đúng type, sau đó map |
| Import không hỏi chọn nguồn | JSON không có placeholders hoặc dùng UID cố định | Mở panel/variable, kiểm tra UID thủ công |
| Panel báo datasource not found | UID nguồn vẫn còn trong JSON | Chọn lại datasource ở đúng target và lưu |
| Panels vẫn trỏ production | Map sai source/tenant hoặc UID prod tồn tại | Kiểm tra UID, URL, tenant và label scope |
| Chỉ một trong hai Prometheus đúng | Dashboard có hai inputs cùng type nhưng mapping chưa đầy đủ | Rà từng target, variable, annotation và plugin field |
| Prometheus panel No data | Metric/label/recording rule không tồn tại hoặc range sai | Explore, so metric definition và labels |
| Loki panel No data | Stream label/tenant/retention khác | Kiểm tra LogQL selector và time range |
| Tempo panel No data | Không có spans, attr khác, sampling/retention | TraceQL search, trace ID và tenant |
| Chọn All nhưng kết quả trống | Query dùng `=` thay vì regex với multi-value | Kiểm tra interpolation và matcher `=~` |
| Dropdown variable trống | Variable đang dùng UID cũ hoặc query sai | Edit variable, datasource, query/options |
| Annotations biến mất | Annotation query trỏ nguồn cũ | Sửa datasource, filter và scope |
| Data link mở sai môi trường | UID dashboard/Tempo cũ hoặc biến không truyền | Kiểm tra link settings, time range, tenant |
| Missing plugin | Plugin panel chưa cài hoặc không tương thích | Xem requirements, cài plugin được duyệt hoặc thay core |
| UID collision/overwrite warning | Dashboard UID đã tồn tại | Đổi UID cho bản lab, backup trước migration |
| Không lưu được dashboard | Không đủ quyền hoặc dashboard provisioned | Xem folder rights/`allowUiUpdates` và source IaC |
| Sửa UI rồi lại quay về cũ | Provisioning/Git Sync ghi đè | Sửa repo/nguồn quản lý chính |
| Query timeout | All variable/cardinality/time range quá rộng | Thu hẹp selection, tối ưu query và interval |
| Dashboard có số nhưng sai đơn vị | Metric semantic khác hoặc formatter cũ | Xác minh query, Unit, transforms, panel description |

### 18.1. Cây chẩn đoán

~~~mermaid
flowchart TD
    A[Dashboard import xong nhưng không đúng] --> B{Có lỗi datasource?}
    B -->|Có| C[Kiểm tra type, UID, plugin và quyền]
    B -->|Không| D{Query có data trong Explore?}
    D -->|Không| E[Metric/label, tenant, range, retention]
    D -->|Có| F{Panel hiển thị đúng?}
    F -->|Không| G[Variables, transformations, reducer, Unit]
    F -->|Có| H{Links và Viewer hoạt động?}
    H -->|Không| I[UID dashboard, Tempo/Loki, quyền và time range]
    H -->|Có| J[Nghiệm thu và quản lý phiên bản]
~~~

### 18.2. Không “sửa” No data bằng dữ liệu giả

Không thay metric bằng một metric khác chỉ vì nó có số. Không đổi No data thành 0 nếu backend/selector bị thiếu. Không dùng data source production để lấp phần trống của dashboard lab. Mỗi thay đổi phải chứng minh **cùng câu hỏi và population** trước khi coi là tương đương.

## 19. Bài tập tự kiểm tra và checklist

### Bài tập A — Import thành công nhưng No data

**Tình huống:** bạn import dashboard Node Exporter, chọn Prometheus đúng và nhận thông báo thành công, nhưng tất cả panels rỗng. Có nên đổi sang Prometheus khác cho tới khi hiện số?

**Đáp án:** không. Dùng Explore xác minh `up` và `node_cpu_seconds_total` trên **đúng nguồn đích**. Kiểm tra exporter/metric dependency, job/instance labels và time range. Nếu chưa scrape Node Exporter, cần thiết lập nguồn dữ liệu hợp lệ, không chọn ngẫu nhiên backend khác.

### Bài tập B — Hai UID khác nhau

**Tình huống:** hai data sources đều là Prometheus, cùng tên hiển thị “Metrics”, nhưng UID khác. Điều gì cần kiểm?

**Đáp án:** URL/backend, tenant, environment và UID thực tế được panel/variable tham chiếu. Type và name giống nhau không chứng minh dữ liệu cùng scope.

### Bài tập C — Không có mapping picker

**Tình huống:** import JSON xong không được hỏi chọn Loki/Tempo. Có thể kết luận Grafana tự map đúng không?

**Đáp án:** không. JSON có thể hard-code UID hoặc dùng datasource variable/mixed source. Mở từng panel target, variables, annotations và links để kiểm tra; sửa và thử lại bằng Explore.

### Bài tập D — Ý nghĩa của placeholder

**Tình huống:** JSON có `__inputs` định nghĩa `DS_PROMETHEUS` và panel dùng `${DS_PROMETHEUS}`. Hai thành phần này phục vụ việc gì?

**Đáp án:** `__inputs` mô tả data source input cần lựa chọn tại bước import; placeholder cho phép thay reference bằng data source đích khi importer hỗ trợ. Sau import vẫn cần xác minh refs đã được thay đúng.

### Bài tập E — Mẫu Node Exporter thiếu metric

**Tình huống:** dashboard dùng `node_memory_MemAvailable_bytes` nhưng metric không có trong Prometheus lab. Có thể sửa dashboard bằng `process_resident_memory_bytes` không?

**Đáp án:** không thể thay thế trực tiếp. Metric đầu là memory available ở Linux host; metric sau thường là resident memory của process, khác population và đơn vị/ý nghĩa. Cần xem thiết kế dashboard và nguồn hợp lệ.

### Bài tập F — All variable

**Tình huống:** variable `service` bật Multi-value, query dùng `service="$service"`. Khi chọn All, panel No data. Nguyên nhân có thể?

**Đáp án:** interpolation multi-value/All có thể tạo chuỗi không khớp exact matcher `=`. Kiểm tra cách Grafana escape/interpolate và dùng matcher regex `=~` phù hợp với query, không mặc định mọi nguồn/query đều cùng cú pháp.

### Bài tập G — Dashboard UID trùng

**Tình huống:** import bản lab có UID bằng dashboard production đã tồn tại; import wizard gợi ý overwrite. Làm gì?

**Đáp án:** không overwrite nếu chưa được phê duyệt. Chọn UID mới, folder lab, backup và review mục đích migration trước khi động vào bản production.

### Bài tập H — Panel metrics đúng, trace sai

**Tình huống:** panel Prometheus hiển thị checkout lab; exemplar mở Tempo production. Tại sao dashboard chưa đạt?

**Đáp án:** data source mapping và correlation destination chưa cùng scope. Kiểm tra Prometheus exemplar destination, Tempo datasource UID/tenant và trace ID; không coi trace khác môi trường là bằng chứng cho metric lab.

### Bài tập I — Provisioned dashboard bị trả về trạng thái cũ

**Tình huống:** sửa UID nguồn trên UI, save thành công nhưng hôm sau dashboard lại trỏ UID cũ. Giải thích?

**Đáp án:** provisioning/Git Sync có thể đồng bộ lại định nghĩa từ file/repo. Thay đổi phải được cập nhật vào nguồn được quản lý, review và triển khai lại; không phụ thuộc chỉ vào sửa UI.

### Bài tập J — JSON từ Grafana mới sang Grafana cũ

**Tình huống:** dashboard export dạng V2 Resource với layout mới, instance đích là Grafana cũ. Cần làm gì?

**Đáp án:** kiểm tra compatibility của schema/version, chọn export Classic nếu nguồn hỗ trợ và mục đích cho phép, hoặc nâng cấp/chuyển đổi dưới kiểm thử. Không xóa các fields mới ngẫu nhiên để JSON parse được.

### Bài tập K — Logs và requests

**Tình huống:** sau import, Loki panel hiển thị 300 lines chứa ERROR; nhóm đổi title thành “300 requests lỗi”. Có hợp lệ không?

**Đáp án:** không. Log entries không ánh xạ 1:1 tới requests. Cần metrics phù hợp cho request error ratio/count và Description nêu rõ LogQL đang đếm logs.

### Bài tập L — Kiểm chứng multi-source

**Tình huống:** cả ba nguồn Prometheus, Loki, Tempo đều trả dữ liệu, nhưng Prometheus là prod, Loki là staging, Tempo là lab. Có được chấm PASS không?

**Đáp án:** không. Hệ thống có data nhưng **correlation không cùng population, tenant và environment**; yêu cầu map và kiểm chứng lại.

### Checklist trước khi hoàn thành

**Trước import**

- [ ] Xác định dashboard phục vụ câu hỏi nào và chọn đúng nguồn/revision.
- [ ] Kiểm tra Grafana version/schema và plugin dependencies.
- [ ] Xác minh data sources, metric/log/trace schema và quyền.
- [ ] Review JSON/links/queries và yếu tố nhạy cảm nếu nhận từ ngoài.
- [ ] Chọn folder lab, UID không trùng, tránh overwrite.

**Trong/sau import**

- [ ] Biết dùng Grafana.com ID/URL, upload JSON hoặc paste JSON.
- [ ] Phân biệt Grafana.com ID, dashboard UID, data source UID và database ID.
- [ ] Kiểm tra `__inputs`, placeholder, hard-coded UID và dashboard datasource variables.
- [ ] Map từng Prometheus/Loki/Tempo đến nguồn và tenant chính xác.
- [ ] Rà panels, Mixed targets, variables, annotations, transformations và links.
- [ ] Kiểm tra metric names/labels thay vì đổi nguồn ngẫu nhiên khi No data.
- [ ] Thử All/multi-value, time range và các trạng thái dữ liệu thiếu.
- [ ] Kiểm tra drilldown logs/traces và trace ID đúng environment.
- [ ] Cho Viewer thực hiện nhiệm vụ nghiệm thu.

**Bàn giao**

- [ ] Ghi nguồn dashboard, revision, owner, UID/folder và phiên bản.
- [ ] Lưu bảng mapping nguồn→đích và các thay đổi query.
- [ ] Ghi tests PASS/FAIL/BLOCKED/N/A.
- [ ] Đưa dashboard quan trọng vào provisioning/IaC khi phù hợp.
- [ ] Không công bố dashboard hoặc kết luận vận hành trước khi kiểm chứng.

## 20. Tài liệu tham khảo chính thức

### Grafana dashboard import, export và schema

- [Grafana — Import dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/import-dashboards/): quy trình import JSON, ID/URL và bước chọn datasource.
- [Grafana — Share dashboards and panels / Export as code](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/): xuất JSON, lựa chọn chia sẻ sang instance khác.
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/): Classic, V1 Resource và V2 Resource.
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): quản lý số lượng và mục đích dashboard.

### Grafana data sources, quản trị và as-code

- [Grafana — Data sources](https://grafana.com/docs/grafana/latest/datasources/): tổng quan data sources và quyền cấu hình.
- [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): kết nối, Save & test, variables và exemplars.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): quyền truy vấn, quản lý và quản trị datasource.
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): UID cố định, datasource/dashboard provisioning và rủi ro overwrite.
- [Grafana — Git Sync](https://grafana.com/docs/grafana/latest/as-code/git-sync/use-git-sync/): quản lý tài nguyên từ repository.
- [Grafana — Git Sync import dashboards into synced folders (v13.1)](https://grafana.com/whats-new/2026-06-23-git-sync--import-dashboards-from-the-ui-to-simplify-adding-them-in-a-synced-folder/): đặc điểm của workflow import vào repo đã provision.

### Các nguồn truy vấn trong dashboard

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): expressions, labels, selectors và time ranges.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `histogram_quantile()` và các phép đo thường có trong dashboard mẫu.
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): log stream selectors, filters và metric queries.
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): tìm traces và spans trong Tempo.

**Ghi nhớ:** **import dashboard là chuyển định nghĩa hiển thị, không phải chuyển dữ liệu hay bảo đảm tính tương thích.** Hãy kiểm tra nguồn dashboard, schema, plugin và phụ thuộc; map **đúng type, UID, tenant và môi trường** cho Prometheus, Loki, Tempo; rà cả panels, variables, annotations, links và transformations. Mapping data source không tự dịch metric names/labels. Một dashboard chỉ được coi là sẵn sàng khi Viewer kiểm chứng được dữ liệu đúng phạm vi, drilldown đúng ngữ cảnh và không có nguy cơ ghi đè hoặc lộ thông tin. Với triển khai nhiều môi trường, quản lý mapping bằng provisioning/IaC và kiểm thử hồi quy thay vì sửa thủ công lâu dài.
