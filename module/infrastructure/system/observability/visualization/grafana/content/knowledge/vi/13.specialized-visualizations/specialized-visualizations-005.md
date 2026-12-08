# Dùng Canvas để trình bày sơ đồ hệ thống gắn dữ liệu động

Một dashboard Grafana thông thường trả lời câu hỏi “**độ trễ tăng lúc nào?**” bằng biểu đồ thời gian. Khi trực sự cố trên hệ thống gồm gateway, dịch vụ đặt hàng, kiểm kho và thanh toán, người vận hành còn muốn biết “**thành phần nào đang bất thường, nó phụ thuộc vào đâu và nhấn vào đâu để điều tra tiếp?**”. Khi đó, **Canvas visualization** giúp kết hợp một **sơ đồ hệ thống do người thiết kế sắp xếp** với các **giá trị động lấy từ data source** trong cùng một panel.

Bài học thuộc chương **Trực quan chuyên biệt** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Phạm vi module là thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc backend tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning khi phân tích sự cố hệ thống. Bài này tập trung vào cách thiết kế một **sơ đồ có cấu trúc, dễ đọc, gắn dữ liệu sống và có đường điều tra**, thay vì dùng Canvas như một công cụ vẽ trang trí.

> **Cốt lõi:** Canvas trong bài này là **visualization panel của Grafana**, không phải trình biên tập tài liệu. Nó cho phép bố trí các **phần tử trực quan** như chữ, hình, biểu tượng, giá trị metric và đường kết nối (tùy phiên bản), rồi gắn một số phần tử với **field** được trả về từ query. **Sơ đồ topology phải được thiết kế hoặc cập nhật có chủ đích**: Canvas không tự khám phá mọi service/dependency và không tự chứng minh quan hệ nhân quả hay trạng thái khỏe của hệ thống.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích khi nào dùng **Canvas** thay vì Time series, Stat, Node graph hoặc một sơ đồ kiến trúc tĩnh.
2. Phân biệt **phần tử tĩnh** (tên service, chú thích, đường kết nối) và **phần tử động** (giá trị, màu/ngưỡng, trạng thái suy ra từ query).
3. Chuẩn bị các truy vấn Prometheus để lấy **trạng thái scrape**, **error ratio**, **request rate** hoặc **p95 latency** cho các nút trên sơ đồ.
4. Ánh xạ đúng **query/result field/labels** tới phần tử Canvas, tránh lấy nhầm series hoặc trộn nhiều instance.
5. Thiết kế sơ đồ mẫu **Gateway → Checkout → Inventory / Payment**, sử dụng giá trị và nhãn rõ ràng.
6. Thêm đường điều tra từ sơ đồ sang **dashboard chi tiết, Explore Loki và Tempo** khi UI và data links/correlations được cấu hình phù hợp.
7. Phân biệt màu đỏ trên Canvas với **alert rule Firing**, và phân biệt **No data** với trạng thái **Down**.
8. Lưu, mở lại, kiểm tra quyền truy cập, hiệu năng và khả năng bảo trì/provisioning của dashboard Canvas.

## 2. Canvas giải quyết vấn đề gì?

### 2.1. Từ biểu đồ số sang ngữ cảnh kiến trúc

Trong một dashboard vận hành, có thể nhìn thấy:

- Error ratio của checkout tăng.
- p95 latency của checkout cao.
- Một exporter kiểm kho không scrape được.
- Log của payment chứa các dòng timeout.

Từng tín hiệu có giá trị, nhưng người mới tham gia xử lý sự cố có thể chưa biết **checkout gọi inventory trước khi hoàn tất đơn hàng** hoặc **checkout phải liên lạc với payment để thanh toán**. Sơ đồ có cấu trúc giúp người xem định vị tín hiệu trong **ngữ cảnh phụ thuộc**.

Ví dụ kiến trúc giả định:

~~~mermaid
flowchart LR
    U["Người dùng"] --> G["API Gateway"]
    G --> C["Checkout Service"]
    C --> I["Inventory Service"]
    C --> P["Payment Service"]
    C --> D[("Orders Database")]
    I --> DI[("Inventory Database")]
~~~

Đây là một topology **được người thiết kế xác nhận**, không phải thứ mà một số liệu p95 tự tiết lộ. Canvas có thể trình bày lại các nút, mũi tên, tên thành phần và các số động (ví dụ **5xx 2,1%**, **p95 720 ms**) ngay trên layout đó.

### 2.2. Khi nào Canvas mang lại lợi ích?

- **Bản đồ dịch vụ trong phòng trực:** nhìn toàn cảnh các thành phần quan trọng và các chỉ số hiện tại.
- **Sơ đồ phụ thuộc:** đặt nhóm API, queue, database và external dependency đúng vị trí vận hành.
- **Màn hình NOC/SRE:** hiển thị trạng thái đơn giản, ưu tiên dễ nhận biết trước khi đào sâu.
- **Tổng quan một luồng nghiệp vụ:** cho thấy request đi qua đâu và từng chặng có metric nào.
- **Hướng dẫn điều tra:** mỗi nút có thể liên kết tới dashboard hoặc Explore thích hợp.

Canvas **không tự phù hợp** với mọi bài toán. Nếu mục tiêu là tìm spike theo phút, Time series sẽ tốt hơn; nếu muốn tự khám phá topology thay đổi liên tục từ dữ liệu edges/nodes, cần xem khả năng **Node graph** hoặc một giải pháp inventory/topology chuyên dụng.

### 2.3. So sánh các lựa chọn

| Câu hỏi hoặc nhu cầu | Hướng trình bày phù hợp | Lý do |
|---|---|---|
| “Checkout bất thường ở khâu nào trong chuỗi phụ thuộc?” | **Canvas** | Bố trí kiến trúc và metric theo vị trí dễ hiểu |
| “Error ratio tăng lúc 14:05 hay 14:10?” | **Time series** | Cần trục thời gian và độ phân giải |
| “p95 hiện tại có vượt mức cần theo dõi không?” | **Stat/Gauge** hoặc giá trị gắn trên Canvas | Một số nổi bật, có ngưỡng hiển thị |
| “Topology thay đổi thường xuyên, có danh sách nodes/edges động?” | **Node graph** khi dữ liệu và phiên bản hỗ trợ | Hướng tới quan hệ được cung cấp từ dữ liệu |
| “Cần xem từng span trong một trace Tempo” | **Trace view/Explore** | Sơ đồ Canvas không thay thế waterfall spans |
| “Muốn xem toàn bộ logs lỗi trong 15 phút” | **Logs/Table/Explore Loki** | Dữ liệu log có thời điểm, nội dung, nhãn |
| “Chỉ cần sơ đồ kiến trúc để đọc tài liệu” | Ảnh/SVG tài liệu tĩnh | Không cần query, quyền và vận hành Grafana |

**Điểm phân biệt quan trọng:** Canvas thường dùng **vị trí phần tử do tác giả xác định**, không phải một thuật toán layout topology tự động suy từ tất cả traces hoặc network flows.

## 3. Ba lớp của một sơ đồ Canvas

Hãy chia giải pháp thành ba lớp:

1. **Lớp kiến trúc:** các thành phần và quan hệ được xác nhận qua tài liệu/đội sở hữu.
2. **Lớp dữ liệu:** những query có field, labels, thời gian và đơn vị phù hợp với từng nút.
3. **Lớp tương tác:** màu/ngưỡng, nhãn, tooltip, data links và đường điều tra.

~~~mermaid
flowchart TD
    A["Sơ đồ kiến trúc<br/>Gateway → Checkout → Inventory/Payment"] --> C["Grafana Canvas Panel"]
    B["Query data source<br/>Prometheus/Loki/nguồn khác"] --> F["Frames + fields<br/>values, labels, timestamps"]
    F --> C
    C --> V["Nodes, text, metric values,<br/>shapes, connectors"]
    V --> L["Data links / dashboard / Explore<br/>logs, traces khi có cấu hình"]
    L --> X["Điều tra sâu và kiểm chứng"]
~~~

**Một đường nối trong sơ đồ** thường thể hiện quan hệ kiến trúc (checkout gọi payment). **Một đường trên Time series** thể hiện các điểm dữ liệu theo thời gian. Hai đường đó hoàn toàn khác ngữ nghĩa.

### 3.1. Phần tử tĩnh

Ví dụ:

- Text: **API Gateway**, **Checkout**, **Payment**.
- Hình chữ nhật bo góc: khung nhóm “Ứng dụng”.
- Đường nối/mũi tên: phụ thuộc đã được xác nhận.
- Ảnh nền/icon: ký hiệu kiến trúc khi tổ chức cho phép.
- Chú giải: “Xanh = nguồn có dữ liệu trong trạng thái mong đợi; xám = không xác định”.

Phần tử tĩnh **không tự đổi trạng thái** khi backend lỗi. Nếu chỉ vẽ hình chữ nhật màu xanh cho payment, sơ đồ sẽ tiếp tục xanh ngay cả khi payment ngừng hoạt động.

### 3.2. Phần tử động

Ví dụ:

- Giá trị numeric **HTTP 5xx 2,1%** từ Prometheus.
- Trạng thái **scrape = 1/0** của một nhóm exporters.
- **p95 = 0,72 s** từ histogram metric.
- **ERROR log lines/s** từ LogQL metric query.
- Màu hoặc text mapping theo ngưỡng trên một element **nếu phần tử/phiên bản hỗ trợ**.

Không phải mọi element Canvas đều hỗ trợ cùng kiểu liên kết field, color configuration hay interaction. **Tùy phiên bản Grafana**, tên element, menu binding và kiểu dynamic styles có thể thay đổi. Kiểm tra ngay trong editor xem phần tử định dùng có **Data/Field/Color/Links** tương ứng thay vì giả định mọi shape đều tự điều khiển được bằng metrics.

### 3.3. Lớp tương tác

Khi một nút checkout chuyển đỏ, thao tác kế tiếp thường là:

1. Xem dashboard checkout chuyên sâu.
2. Mở Explore Loki với filter **service=checkout**, **env=prod** và time range phù hợp.
3. Tìm log chứa **trace_id** hoặc exemplar.
4. Mở Tempo trace view để xem span hoặc dependency.

Data links được đặt có chủ đích; Canvas **không tự tạo liên kết metrics → logs → traces** nếu data source, labels, trace IDs và quyền truy cập chưa được cấu hình.

## 4. Chuẩn bị dữ liệu động: thiết kế trước khi vẽ

### 4.1. Bảng ánh xạ node → chỉ số

Với sơ đồ giả định, xác định một số metric có ý nghĩa cho người trực:

| Nút trên Canvas | Chỉ số muốn nhìn | Backend ví dụ | Ngữ nghĩa | Chỗ điều tra tiếp |
|---|---|---|---|---|
| API Gateway | 5xx requests/s | Prometheus | Lỗi HTTP tại gateway trong cửa sổ đo | Gateway dashboard/Explore |
| Checkout | Error ratio (%) | Prometheus | Tỷ lệ request checkout trả 5xx | Dashboard checkout, logs |
| Checkout | p95 latency (s) | Prometheus | Phân vị latency trong cửa sổ | Time series chi tiết/Tempo |
| Inventory | Scrape status | Prometheus | Prometheus có scrape được exporter của job không | Targets/log collector |
| Payment | Scrape status | Prometheus | Tình trạng scrape exporter payment | Metrics/logs/traces |
| Orders DB | Connection pool usage | Prometheus hoặc nguồn tương thích | Mức sử dụng pool, **không** phải trạng thái DB toàn diện | Dashboard DB |
| Checkout | ERROR log lines/s | Loki | Tốc độ dòng log đáp ứng filter | Explore Loki |

**Bắt buộc xác định trước** metric/label thực tế. Các tên ở bảng là đề xuất cho lab, **không khẳng định mọi Grafana instance có sẵn** các metric như vậy.

### 4.2. Không gán ý nghĩa quá mức cho up

Prometheus tạo metric **up** cho target được scrape:

- **1:** lần scrape thành công.
- **0:** lần scrape không thành công đối với target đang được giám sát.
- **No data:** có thể không có target/series, bộ lọc sai, mất dữ liệu hoặc hết retention.

**up=1 không chứng minh chức năng nghiệp vụ khỏe mạnh.** Một exporter có thể hoạt động trong khi API liên tục trả 500. Nên ghi nhãn rõ **“Scrape OK/Fail”** thay vì **“Service Healthy/Down”** nếu chỉ dùng up.

### 4.3. Đơn vị là một phần của thiết kế

| Metric | Giá trị backend ví dụ | Cách hiển thị đúng |
|---|---:|---|
| Error ratio | 0,021 | **2,1%** nếu chọn Percent (0.0–1.0) |
| HTTP 5xx rate | 3,5 | **3,5 requests/s** |
| p95 latency | 0,72 | **720 ms** hoặc **0,72 s** theo unit |
| Queue depth | 125 | **125 items** |
| Scrape status | 1 | **Scrape OK**, không phải 100% availability |

Không dùng threshold **5** cho error ratio raw **0,021** nếu ý định là mức **5%**; ngưỡng raw khi dữ liệu ở thang 0–1 là **0,05**. Cần thống nhất cả query lẫn field options.

## 5. Ví dụ truy vấn Prometheus cho Canvas

Các truy vấn dưới đây **giả định metric và labels tồn tại**. Trong lab, thay chúng theo data source và instrumentation thật rồi kiểm tra bằng **Explore** trước khi đưa vào panel.

### 5.1. Query A — Gateway: HTTP 5xx/giây

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="api-gateway",
      status=~"5.."
    }[5m]
  )
)
~~~

Kết quả thường là **một numeric series** với đơn vị **requests/s**, nếu nguồn có dữ liệu. Tính **rate từng counter trước khi sum** để xử lý reset theo từng instance. Khi query trả **No data**, không hiển thị mặc định “0 errors” nếu chưa xác minh rằng metric vẫn có mặt.

### 5.2. Query B — Checkout: error ratio

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

Kết quả là một **tỷ lệ 0–1** khi hai vế có số liệu hợp lệ và mẫu số dương. Cần theo dõi thêm request volume nếu service ít traffic. Mẫu số bằng 0 hoặc query thiếu series cần xử lý như **không đủ thông tin**, không mặc định “checkout khỏe”.

Đề xuất field display: **5xx ratio**, unit **Percent (0.0–1.0)**. Ngưỡng hiển thị (chỉ minh họa) **vàng từ 1%**, **đỏ từ 5%**.

### 5.3. Query C — Checkout: p95 latency

Ví dụ classic Prometheus histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        env="prod",
        service="checkout"
      }[5m]
    )
  )
)
~~~

Trả p95 latency **ước lượng từ classic histogram buckets**, đơn vị **giây**. Native histogram có cách truy vấn khác; không áp công thức classic **_bucket{le=...}** cho mọi metric. p95 là thống kê phân vị, **không phải độ trễ của từng request**.

Đề xuất field display: **p95 latency**, unit **seconds** hoặc cấu hình tự hiển thị ms, ngưỡng minh họa **0,3 s** và **0,8 s**.

### 5.4. Query D — Inventory: trạng thái scrape

~~~promql
min(
  up{job="inventory"}
)
~~~

Nếu có nhiều target trong job, **min** cho **0** khi ít nhất một target có mẫu up=0, **1** khi các target được xét đều có mẫu up=1. **min không kiểm kê các target đã biến mất khỏi tập kết quả**. Một số target bị mất khỏi discovery có thể không còn series, khiến min vẫn 1.

Đặt nhãn trên Canvas là **Inventory scrape**, không gọi là kiểm tra chức năng inventory. Nếu job chưa tồn tại trong Prometheus, kết quả là No data; cần kiểm tra job thực tế.

### 5.5. Query E — Payment: trạng thái scrape

~~~promql
min(
  up{job="payment"}
)
~~~

Giống D, diễn giải theo sức khỏe **thu thập metric**. Nếu mục tiêu là trạng thái nghiệp vụ payment, cần metric được instrument riêng hoặc điều kiện gồm error rate, availability, latency và mức độ tác động.

### 5.6. Query F — Checkout: request rate

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

Request rate giúp đặt tỷ lệ lỗi trong ngữ cảnh. Một error ratio 100% với 1 request trong nhiều phút rất khác 10% với hàng chục nghìn request; Canvas nên cung cấp cách mở dashboard chi tiết thay vì chỉ tô màu cho người xem.

### 5.7. Bảng liên kết queries với elements

| Query | Element dự kiến | Field hiển thị | Định dạng |
|---|---|---|---|
| A | Giá trị trên Gateway | HTTP 5xx/s | requests/s |
| B | Giá trị dưới Checkout | 5xx ratio | Percent 0–1 |
| C | Giá trị dưới Checkout | p95 | seconds |
| D | Giá trị dưới Inventory | Scrape | 1 → OK, 0 → Fail |
| E | Giá trị dưới Payment | Scrape | 1 → OK, 0 → Fail |
| F | Giá trị dưới Checkout | Traffic | requests/s |

Các chữ **A/B/C/D/E/F** là **refId truy vấn trong panel ví dụ**, không phải ràng buộc rằng Canvas tự hiển thị mọi query theo thứ tự. Khi gắn từng element, cần xác minh **field thực tế đã được chọn**.

## 6. Thiết kế cấu trúc sơ đồ trên Canvas

### 6.1. Layout từ trái sang phải

Một bố cục tối thiểu:

~~~text
+----------------------+
|  Người dùng / Client |
+-----------+----------+
            |
            v
+----------------------+
| API Gateway          |
| HTTP 5xx:  1.3/s     |  <-- Query A
+-----------+----------+
            |
            v
+----------------------+
| Checkout             |
| 5xx ratio:    2.1%   |  <-- Query B
| p95 latency: 720 ms  |  <-- Query C
| Traffic:     85/s    |  <-- Query F
+-----------+----------+
        /        \
       v          v
+--------------+ +--------------+
| Inventory    | | Payment      |
| Scrape: OK   | | Scrape: Fail |  <-- Query D, E
+--------------+ +--------------+
~~~

Tất cả số trong khung trên là **ví dụ giả định**, không phải dữ liệu hệ thống đang chạy. Khi dựng Canvas, chia mỗi node thành hai lớp rõ ràng:

- **Tên node và mũi tên** giữ nguyên theo topology do nhóm xác nhận.
- **Giá trị và trạng thái** lấy từ data frames của queries.

### 6.2. Nguyên tắc bố cục

1. **Luồng đọc rõ:** trái → phải hoặc trên → dưới, thống nhất một cách đọc.
2. **Tách logic và hạ tầng:** nhóm các services, queue, database bằng khung và nhãn.
3. **Không nhồi mọi metric vào một node:** nên chọn 1–3 chỉ số quan trọng, phần còn lại qua links.
4. **Đường nối không cắt chữ hoặc giá trị:** tránh khiến người xem hiểu sai dependency.
5. **Màu có chú giải:** màu sắc thể hiện quy ước, không để màu đỏ/xanh không rõ ngữ nghĩa.
6. **Có phương án không phụ thuộc màu:** kèm text như **Scrape Fail**, **No data**, **p95 0,9 s**, hỗ trợ người xem khó phân biệt màu.
7. **Thử màn hình nhỏ và lớn:** một layout hợp desktop chưa chắc đọc được trên màn hình NOC.
8. **Không chứa secrets:** không vẽ token, mật khẩu, kết nối chứa credentials hoặc tên host nội bộ nhạy cảm khi dashboard có nhiều người xem.

### 6.3. Phân biệt phụ thuộc thật với đồ họa

Mũi tên **Checkout → Payment** có thể mang nghĩa “checkout gọi payment” theo thiết kế kiến trúc. Nó không chứng minh:

- Request hiện tại đang đi qua đường đó.
- Checkout chỉ phụ thuộc payment mà không có fallback.
- Payment là nguyên nhân lỗi khi checkout đỏ.
- Mọi traces đều có cùng đường gọi.

Với dependency dynamic, cần dữ liệu thực về edges hoặc trace analysis; Canvas không tự học topology từ một error ratio. Nếu phụ thuộc thay đổi theo môi trường/phiên bản, phải cập nhật sơ đồ hoặc chọn công cụ topology tự động.

## 7. Các bước tạo Canvas panel trong Grafana

Tên nút, menu và element hỗ trợ có thể khác nhau theo phiên bản. Đi theo **chức năng** thay vì giả định mọi màn hình giống một ảnh chụp giao diện.

### Bước 1 — Kiểm tra data source trước

1. Mở **Explore → Prometheus**.
2. Chạy thử **up** hoặc một metric đã biết có dữ liệu.
3. Kiểm tra labels **job, service, env**, tên metric và đơn vị.
4. Lần lượt chạy truy vấn A–F đã điều chỉnh cho lab.
5. Xác nhận truy vấn đơn giản dùng cho giá trị nút trả **một số hoặc một numeric series dễ chọn**.
6. Ghi chú query nào trả **No data**, tránh tạo sơ đồ màu xanh từ dữ liệu trống.

Nếu backend là Loki hoặc Tempo, kiểm tra riêng khả năng trả dạng dữ liệu mà element Canvas có thể hiển thị. Logs và trace spans thông thường **không tự trở thành một metric value**.

### Bước 2 — Tạo panel với Canvas visualization

1. Vào **Dashboards**, chọn dashboard thực hành có quyền chỉnh sửa hoặc tạo dashboard mới.
2. Chọn **Add visualization / Add panel**.
3. Trong danh sách visualizations, chọn **Canvas** nếu phiên bản Grafana đã bật/hỗ trợ.
4. Đặt tên panel, ví dụ **Checkout service map — live signals**.
5. Chọn data source **Prometheus**; nếu cần nhiều nguồn, dùng **Mixed** theo khả năng phiên bản.

Nếu không thấy Canvas, xác minh phiên bản, cấu hình tính năng và quyền thay đổi dashboard; không tự cài plugin hoặc chỉnh hạ tầng production nếu không được cho phép.

### Bước 3 — Thêm các truy vấn A–F

1. Ở query editor, thêm từng query PromQL.
2. Đặt tên/refId rõ ràng: **A Gateway 5xx**, **B Checkout error ratio**, **C Checkout p95**, **D Inventory scrape**, **E Payment scrape**, **F Checkout traffic** trong mô tả/legend nếu UI cho phép.
3. Chọn một cách lấy **giá trị đại diện** cho mỗi metric:
   - Query trả **instant vector/scalar** tại thời điểm đánh giá, khi panel/data source hỗ trợ và phù hợp.
   - Hoặc query range trả time series và Canvas/transformations chọn **Last/Last not null** có chủ đích.
4. Kiểm tra các kết quả bằng **Inspect → Data** hoặc preview query để biết field nào có số.
5. Nếu một query trả nhiều series theo instance/region, nhóm/label đúng trước khi bind; không dựa vào thứ tự mặc định.

**Lưu ý Last not null:** nếu hiện tại mất dữ liệu, lấy “giá trị không null gần nhất” có thể hiển thị số cũ như thể còn mới. Với tín hiệu sức khỏe, cần bổ sung **freshness/sample presence** hoặc giới hạn thời gian đo, thay vì chỉ dùng Last not null.

### Bước 4 — Vẽ các nhóm và tên service

1. Trong Canvas editor, chọn chức năng thêm element.
2. Thêm shapes/rectangles làm khung **Gateway**, **Checkout**, **Inventory**, **Payment** theo tính năng phiên bản.
3. Thêm text/labels đặt tên dịch vụ.
4. Sắp xếp các node theo hướng luồng request.
5. Thêm connectors/lines/arrows khi Canvas editor hỗ trợ; nếu không, dùng các shape/line hoặc nền kiến trúc phù hợp.
6. Đặt nhóm chú giải **Metrics từ Prometheus; links điều tra sang Loki/Tempo**.

Các element tĩnh cần có tên rõ ràng kể cả khi query chưa trả dữ liệu. Đừng làm tên thành phần biến mất chỉ vì mất metric.

### Bước 5 — Thêm metric-value elements

1. Chọn loại element hiển thị **metric value/number** hoặc element có khả năng bind field theo bản Canvas đang dùng.
2. Ở thiết lập dữ liệu của element, tìm phần **Data**, **Field** hoặc **Value field** tương đương.
3. Chọn field tương ứng Query A cho Gateway.
4. Đặt đơn vị **requests/s**, tên nhãn **HTTP 5xx/s**.
5. Lặp lại cho các query B–F ở đúng vị trí node.
6. Chuyển time range từ **Last 15 minutes** sang **Last 1 hour**, xác nhận số cập nhật hợp lý.
7. Kiểm tra khi query một nguồn trả No data: element phải thể hiện trạng thái thiếu, không dùng số mặc định gây hiểu lầm.

**Điểm cần thử:** Canvas có thể hiển thị nhiều elements nhưng cách chọn field và các chế độ value mapping/threshold không giống từng visualization khác. Hãy dựa vào các tùy chọn **thực có trên element** và kết quả Inspect, không mặc định mọi element đều tự động đọc được mọi series.

### Bước 6 — Gắn màu, ngưỡng và value mappings

Với **error ratio**:

- Input backend: **0,021**.
- Unit: **Percent (0.0–1.0)** → hiển thị khoảng 2,1%.
- Ngưỡng minh họa: xanh dưới 0,01; vàng từ 0,01; đỏ từ 0,05.

Với **scrape status**:

- **1 → Scrape OK**.
- **0 → Scrape Fail**.
- **No data → Unknown / Missing metrics**.

Nếu Canvas element hỗ trợ **threshold-driven color**, áp dụng tại element/field tương ứng và kiểm chứng trực tiếp. Nếu phiên bản chỉ hỗ trợ đổi màu trên metric-value element mà không hỗ trợ shape nền đổi động, hãy dùng giá trị/nhãn trạng thái động đặt trong shape tĩnh. **Không tô toàn bộ hình xanh tĩnh rồi gọi đó là sức khỏe realtime**.

**Threshold trong Canvas chỉ là hiển thị.** Nó không tự tạo alert rule, trạng thái Firing hoặc notification. Muốn cảnh báo tự động phải cấu hình riêng theo cơ chế Grafana Alerting/Prometheus Alertmanager tương ứng.

### Bước 7 — Thêm data links để điều tra

Khi click hoặc thao tác trên element được hỗ trợ, cấu hình link phù hợp:

- **Dashboard checkout chi tiết**: chuyển tới các biểu đồ error ratio, p95, request volume.
- **Explore Loki**: lọc logs theo **env=prod**, **service=checkout** và thời gian cần kiểm tra.
- **Tempo trace view**: mở trace từ **trace_id** có thật trong log/exemplar hoặc correlation được cấu hình.

**Không tự tạo URL trace_id giả.** Một số links yêu cầu data link fields, template variables, time range hoặc cấu hình datasource-specific. Nếu element không hỗ trợ link trực tiếp, có thể dùng một phần tử liên kết được hỗ trợ hoặc đặt **panel/dashboard link** ở khu vực phù hợp.

### Bước 8 — Lưu và mở lại

1. Chọn **Apply** để áp dụng panel vào dashboard.
2. Chọn **Save dashboard** vào folder có quyền.
3. Đặt mô tả dashboard chỉ rõ ý nghĩa màu và dữ liệu.
4. Rời dashboard, mở lại từ danh sách hoặc URL.
5. Kiểm tra positions, labels, data bindings, thresholds, links và các queries vẫn đúng.
6. Thử quyền xem bằng tài khoản phù hợp nếu môi trường cho phép; không mặc định người xem có quyền mọi data source/Explore.

**Apply** và **Save** là hai bước khác nhau. Khi chỉ Apply mà chưa Save dashboard, thay đổi có thể không được giữ sau khi tải lại.

## 8. Định danh field và ánh xạ dữ liệu: nguyên nhân thường gặp khiến nút hiển thị sai

### 8.1. Một panel có nhiều query không đồng nghĩa mỗi node có sẵn giá trị đúng

Giả sử Query D là:

~~~promql
up{job="inventory"}
~~~

Nếu job inventory có ba instances, nó có thể trả **ba series**, ví dụ **up=1**, **up=1**, **up=0**. Một element được bind tới “field đầu tiên” có thể hiển thị **1**, khiến người trực tưởng Inventory OK dù một instance scrape fail.

Cần quyết định ngữ nghĩa:

- Muốn **mọi instance scrape thành công**: dùng **min(up{job="inventory"})** (vẫn chưa phát hiện target hoàn toàn biến mất).
- Muốn **đếm số instance fail đang có series**: dùng **sum(up{job="inventory"} == bool 0)**, với ý nghĩa về các series tồn tại.
- Muốn **tổng số target được scrape thành công**: dùng **sum(up{job="inventory"})**.
- Muốn **trạng thái từng instance**: có thể tạo nhiều elements hoặc chuyển sang bảng/panel chi tiết, không ép một số tổng thành toàn bộ tình trạng.

Chọn query phù hợp trước khi bind, sau đó Inspect schema và chỉ định field rõ ràng.

### 8.2. Không dùng field order làm định danh ổn định

Một query nhiều labels có thể trả các series với thứ tự khác khi target mới xuất hiện hoặc query được thay đổi. Nếu Canvas element chỉ chọn “series thứ 2” thay vì field/series theo tên/labels ổn định, sơ đồ có thể đổi giá trị mà không dễ nhận ra.

**Khuyến nghị:**

1. Giữ một query/refId hoặc một field được đặt tên rõ cho mỗi giá trị quan trọng.
2. Dùng labels ổn định như **service, env, region**, tránh request ID.
3. Gộp có chủ đích trong PromQL/LogQL để giảm ambiguity.
4. Khi backend schema thay đổi, mở Inspect và xác nhận từng binding.
5. Đặt label/legend không trùng nhau cho các chỉ số khác đơn vị.

### 8.3. Transformations có thể thay đổi field đến Canvas

Nếu dùng **Join by field**, **Reduce**, **Labels to fields**, **Organize fields** hoặc **Filter fields by name**, data frames sau transformation có thể có số field/tên field khác trước.

Ví dụ:

- Query B trả series “Value” với error ratio.
- Query C cũng trả series “Value” với p95.
- Sau khi merge/organize, hai field bị đổi tên giống nhau hoặc bị ẩn.
- Element checkout có thể bind nhầm **p95** vào vị trí **error ratio**.

Giải pháp: giữ tên field duy nhất, kiểm tra dữ liệu **trước/sau transformation**, làm phép tính và grouping đúng ở backend khi hợp lý. Không thêm transformations phức tạp chỉ vì Canvas là sơ đồ.

### 8.4. No data, stale và giá trị gần nhất

Trong một sơ đồ trạng thái, dữ liệu thiếu có ba kiểu ảnh hưởng:

| Tình huống | Nếu trình bày cẩu thả | Cách thể hiện an toàn hơn |
|---|---|---|
| Query trả đúng số **0** | Bị hiểu là “không có dữ liệu” | Ghi đúng metric/unit và value mapping |
| Query **No data** | Dùng màu xanh mặc định | **Unknown / No metrics** |
| Chỉ có mẫu cũ, reducer dùng Last not null | Cứ giữ trạng thái OK | Bổ sung freshness metric/kiểm tra mốc quan sát |
| Query lỗi/timeout | Giá trị cũ vẫn được tin như realtime | Hiển thị lỗi/unknown và theo dõi data source |
| Một instance biến mất khỏi target discovery | Aggregation vẫn có kết quả 1 | So với inventory target kỳ vọng hoặc signal absence riêng |

Canvas là nơi **tiêu thụ kết quả query**, không thể suy bổ sung tính đầy đủ dữ liệu khi backend không ghi nhận mẫu. Tính an toàn phải bắt đầu ở metric và phép tổng hợp.

## 9. Gắn nhiều backend: Prometheus, Loki, Tempo

### 9.1. Khi nào dùng Mixed?

Nếu cùng Canvas panel cần:

- **Prometheus** cho request rate, p95, error ratio.
- **Loki** cho tốc độ log ERROR (numeric series).
- Một nguồn khác cho queue depth hay DB state.

Có thể chọn **Mixed data source** để mỗi query dùng backend riêng, nếu môi trường và visualization hỗ trợ các field tương ứng. Mixed không phải một database kết hợp và không tự join các nguồn.

Ví dụ LogQL metric query:

~~~logql
sum(
  rate(
    {service="checkout", env="prod"}
      | json
      | level="error"
    [5m]
  )
)
~~~

Giá trị trả về là **ERROR log lines/giây**, không phải HTTP 5xx requests/giây. Nếu logs không phải JSON hoặc dùng level **ERROR** viết hoa, hãy thay query phù hợp. Không suy một dòng log tương ứng một request lỗi.

### 9.2. Traces từ Tempo: ưu tiên liên kết điều tra

Trace view thể hiện tập spans, duration và mối quan hệ cha–con. **Không ép một trace raw thành một numeric value** trong Canvas chỉ vì trace có timestamps.

Cách tích hợp thường hợp lý hơn:

1. Canvas cho thấy checkout p95/error ratio đang bất thường.
2. Nhấn vào checkout mở dashboard hoặc Explore Loki.
3. Lọc log cùng time range, tìm **trace_id**.
4. Mở Tempo trace view qua data link/correlation/derived field đã cấu hình.
5. Kiểm tra span nào chậm/lỗi và phụ thuộc có thực sự liên quan không.

Nếu backend và phiên bản hỗ trợ **TraceQL metrics** hoặc metrics sinh từ traces, có thể dùng numeric aggregate phù hợp; cần hiểu **sampling, query semantics và schema** trước khi hiển thị.

### 9.3. Cảnh báo sai khi hai nguồn cập nhật khác tốc độ

Prometheus scrape định kỳ; Loki phụ thuộc log ingestion; traces có sampling. Vì vậy:

- Checkout 5xx rate có thể tăng trước khi log ERROR xuất hiện.
- Loki ERROR rate có thể No data khi stream không có dòng phù hợp.
- Tempo có thể không chứa trace cho request gây lỗi.
- Mỗi nguồn có retention, độ trễ và time range khác nhau.

Canvas nên có chú giải **từng chỉ số là gì**, tránh dùng màu chung “Healthy” khi một nguồn chỉ nói về scrape và nguồn kia nói về lỗi ứng dụng.

## 10. Ngưỡng trực quan không phải alert rule

Ví dụ Checkout error ratio được tô đỏ khi từ **5%**. Đây là **thông tin hiển thị** để người đang xem sơ đồ dễ phát hiện.

Một alert rule thực sự cần:

- Query và condition có ngữ nghĩa đúng.
- Lịch **evaluation**.
- **Pending period** hoặc điều kiện duy trì.
- Chính sách **No Data/Error**.
- Labels, routing, **notification policy/contact point**, quyền và trạng thái vận hành.

Sơ đồ Canvas **không tự phát tin** khi một rectangle hoặc metric-value element chuyển đỏ. Ngược lại, alert có thể Firing khi Canvas xanh do query, biến dashboard, time range, threshold hoặc reducer khác.

**Khuyến nghị:** Nếu topology map dùng để trực ca, gắn link vào dashboard/alert detail và ghi rõ nguồn trạng thái. Đừng coi màu Canvas là nguồn sự thật duy nhất của incident status.

## 11. Tính hữu ích của connections và background trong Canvas

### 11.1. Khi nào dùng connectors?

Đường nối giữa Gateway → Checkout → Inventory/Payment nên biểu thị dependency đã được kiến trúc xác nhận. Nếu loại connection element hỗ trợ thay đổi kiểu/màu hoặc nhãn theo data field, chỉ kích hoạt khi nguồn dữ liệu **thực sự đo được trạng thái của cạnh**; một p95 cao của node payment không đủ chứng minh **đường Gateway → Payment lỗi**.

### 11.2. Khi nào dùng background image?

Một ảnh nền sơ đồ có thể hữu ích nếu tổ chức đã có bản vẽ chuẩn. Nhưng cần kiểm tra:

- Ảnh có được phép đưa vào dashboard và chia sẻ không?
- URL/asset có truy cập được với mọi người xem hợp lệ không?
- Bố cục khi resize có làm các metric overlays lệch khỏi node không?
- Ảnh có bị đổi mà Canvas elements giữ tọa độ cũ không?
- Sơ đồ nền có chứa thông tin nội bộ nhạy cảm không?

Đối với một sơ đồ đơn giản, **shapes/text/connectors nằm trong Canvas** thường dễ cập nhật hơn việc cố đặt metric overlay lên một screenshot phức tạp.

### 11.3. Tránh trang trí lấn át tín hiệu

Một bản đồ dùng 10 màu, 20 icons và animation liên tục có thể khiến người trực bỏ qua điểm bất thường. Nên dùng:

- Tối đa một quy ước màu nhất quán cho trạng thái.
- Tên thành phần và metric units rõ ràng.
- Các nhóm bố trí theo domain.
- Link chi tiết thay cho nhét toàn bộ log/trace text lên Canvas.
- Khoảng trống giữa node đủ để người xem đọc trong thời gian ngắn.

## 12. Kiểm tra time range, refresh và độ mới dữ liệu

Canvas chứa **giá trị động** nên người xem dễ mặc nhiên xem chúng là **realtime**. Nhưng số trên panel phụ thuộc:

1. **Dashboard time range** (Last 15 minutes, Last 1 hour, khoảng cố định).
2. **Refresh interval** (bao lâu truy vấn được chạy lại).
3. **Query step/Max data points**.
4. **Range window** như **rate(...[5m])**.
5. **Ingestion lag/retention** của từng backend.
6. Phép **Reduce Last/Last not null** và cách xử lý No data.

Ví dụ panel dùng **Last 24 hours** và Reduce **Max** cho p95; Canvas hiển thị **1,2 s** có thể là **p95 cao nhất từng được tính trong 24 giờ**, không phải “p95 hiện tại”. Phải ghi rõ trên nhãn như **Max p95 (24h)** nếu cố ý dùng phép đó.

### 12.1. Chọn tín hiệu hiện tại có trách nhiệm

Với sơ đồ trực ca, thường cần:

- Request rate hoặc error ratio trên một **cửa sổ ngắn đủ mẫu**.
- p95 trên cửa sổ đã được định nghĩa.
- Trạng thái metrics/health có freshness hợp lệ.
- Refresh interval phù hợp với chi phí query.
- Dòng chữ **Data as of** hoặc dấu thời gian dữ liệu khi phiên bản/đầu ra cho phép.

Nếu mất dữ liệu gần thời điểm hiện tại, không giữ số cũ màu xanh mà không báo **stale**.

### 12.2. Chú ý khi zoom nhiều ngày

Khi zoom ra nhiều ngày, Grafana có thể tăng query step. Một query dùng **$__rate_interval** trên Prometheus có thể tự đổi cửa sổ rate theo độ phân giải. Vì thế cùng một Canvas element có thể hiển thị số khác chỉ do dashboard time range thay đổi.

Nếu ngưỡng được hiểu là “lỗi trong 5 phút gần nhất”, hãy dùng query/cửa sổ nhất quán với định nghĩa, hoặc giải thích rõ cách cửa sổ thay đổi theo time range. Một bản đồ kiến trúc có nút màu đỏ không đủ để diễn giải các phương pháp tổng hợp phức tạp.

## 13. Phân quyền và provisioning

### 13.1. Quyền truy cập của tác giả và người xem

Một dashboard Canvas có thể có hai nhóm quyền khác nhau:

- **Quyền sửa dashboard/folder** để bố trí elements, links và queries.
- **Quyền truy vấn data sources** để đọc Prometheus, Loki, Tempo và các nguồn liên quan.

Một người có thể xem dashboard nhưng không truy vấn được một data source/Explore cụ thể; khi đó một số node hoặc links có thể không hoạt động. Cần kiểm tra với vai trò người dùng thực tế theo RBAC/cấu hình tổ chức.

**Không coi variable/filter trong Canvas là ranh giới bảo mật.** Nếu data source cho phép truy vấn quá rộng, ẩn một trường trên UI không ngăn người có quyền truy vấn xem dữ liệu qua đường khác.

### 13.2. Provisioning và vận hành theo phiên bản

Dashboard Grafana có thể được xuất/lưu cấu hình dạng dashboard JSON, hoặc được quản lý bằng provisioning/API/GitOps theo kiến trúc của tổ chức.

Khi quản lý Canvas theo mã nguồn:

1. Lưu dashboard theo luồng kiểm soát thay đổi đã được cho phép.
2. Xác minh **panel type**, cấu trúc Canvas elements và options hỗ trợ ở phiên bản Grafana đích.
3. Không hard-code UID data source giả định giữa dev/staging/prod nếu môi trường dùng UIDs khác; cấu hình theo cơ chế provisioning phù hợp.
4. Kiểm tra các links, folder IDs/UIDs, dashboard variables và permissions sau deploy.
5. Review thay đổi topology; tránh trường hợp kiến trúc đã đổi nhưng sơ đồ vẫn phản ánh đường gọi cũ.
6. Xác nhận metric names/labels vẫn tồn tại và không bị đổi sau thay đổi instrumentation.

**Một Canvas đẹp ở development không bảo đảm tự hiển thị chính xác ở production** nếu data source, permissions, plugin capabilities hoặc schema metrics khác nhau.

## 14. Hiệu năng và khả năng bảo trì

Một Canvas panel phức tạp có thể chứa nhiều elements và rất nhiều queries. Tính năng hiển thị có thể chạy được trên dashboard nhỏ nhưng nặng khi nhân bản nhiều lần.

### 14.1. Nguyên tắc hiệu năng

- **Chỉ query những metric thật cần hiển thị** trên sơ đồ.
- Dùng PromQL/LogQL để **lọc service/env và tổng hợp trước khi trả về** khi backend hỗ trợ.
- Tránh hàng trăm series theo instance nếu Canvas chỉ cần một giá trị có ngữ nghĩa rõ.
- Giới hạn time range/refresh interval phù hợp với màn hình trực ca.
- Đừng thực hiện query Loki rộng trên mọi log chỉ để vẽ một số ERROR/s.
- Dùng Query inspector để kiểm tra query chậm, data frame lớn và query lỗi.
- Nếu phải hiển thị topology lớn, chia theo domain/team và liên kết giữa dashboards.
- Không đặt cùng một điều kiện ở hàng chục elements theo cách khó bảo trì nếu có thể chuẩn hóa query/metric ở backend.

### 14.2. Nguyên tắc bảo trì

| Vấn đề | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Sơ đồ sai topology | Dependency đã đổi nhưng đường nối cũ | Giao owner review kiến trúc định kỳ |
| Binding nhầm series | Payment hiện số checkout | Đặt query/field name ổn định, Inspect Data |
| Tên element trùng | Hai node cùng “Value” | Dùng nhãn service/metric cụ thể |
| Màu xanh nhưng dữ liệu cũ | Last not null giữ mẫu cũ | Thêm freshness/No data state |
| Quá nhiều màu | Khó nhận biết node quan trọng | Rút gọn color scheme, thêm text status |
| Canvas chậm | Nhiều query/series và refresh quá nhanh | Tối ưu backend query, chia panels |
| Click node không mở đúng nơi | Link mất variables/UID | Kiểm thử links ở môi trường đích |
| Provisioning làm mất layout | Schema/options khác phiên bản | Kiểm thử tương thích trước rollout |

## 15. Kịch bản thực hành: Checkout lỗi sau deploy

Giả sử có deployment lúc **14:05**, và lúc **14:08** Canvas hiển thị các dữ liệu giả định:

| Thành phần | Dữ liệu Canvas | Giá trị | Điều có thể nói |
|---|---|---:|---|
| Gateway | HTTP 5xx/s | 4,2 | Gateway trả lỗi 5xx ở tốc độ ước lượng này |
| Checkout | Error ratio | 7,0% | Checkout có tỷ lệ lỗi vượt ngưỡng minh họa |
| Checkout | p95 latency | 1,1 s | Các request ở đuôi chậm theo histogram metric |
| Inventory | Scrape | 1 | Exporter đang scrape thành công, chưa đủ chứng minh business OK |
| Payment | Scrape | 0 | Scrape exporter thất bại, cần phân biệt lỗi exporter/target với lỗi payment |
| Checkout | Traffic | 120 requests/s | Có lưu lượng đáng kể |

### 15.1. Trình tự điều tra có căn cứ

1. **Xác nhận số liệu:** Mở Query inspector hoặc dashboard chi tiết, kiểm tra chính xác labels **env=prod**, **service=checkout** và time range/cửa sổ **[5m]**.
2. **Không suy từ sơ đồ:** Payment có scrape=0 không chứng minh payment là nguyên nhân 5xx của checkout; cần bằng chứng request-level.
3. **Kiểm tra Time series:** Error ratio/traffic/p95 tăng từ trước hay sau 14:05?
4. **Mở Explore Loki:** Lọc checkout và payment trong khoảng 14:00–14:15; xem timeout, retry, dependency error, trace_id.
5. **Mở Tempo:** Từ trace_id hoặc exemplar thật, xem spans gọi payment và database.
6. **Đối chiếu deployment:** Xem phiên bản đang chạy, cấu hình thay đổi, route lỗi và hành vi rollback/mitigation.
7. **Đánh giá phục hồi:** Kiểm tra các signals cùng định nghĩa sau xử lý; kiểm tra riêng exporter scrape health.
8. **Ghi nhận giới hạn:** Nếu logs hoặc traces bị sampling/retention/ingest lag, nêu rõ không đủ dữ liệu cho kết luận chắc chắn.

### 15.2. Không suy nhân quả từ màu của nút

Một node đỏ cho biết **một điều kiện hiển thị** đã đạt. Nó không chứng minh:

- Node là nguồn gốc sự cố.
- Tất cả downstream dependency đều lỗi.
- Cả một request cụ thể đã đi qua node.
- Điều kiện đã duy trì đủ lâu để alert Firing.
- Người trực đã nhận notification.

**Hình ảnh hỗ trợ ưu tiên điều tra; bằng chứng từ metrics/logs/traces và kiến trúc thực tế mới giúp xác định nguyên nhân.**

## 16. Bài thực hành từng bước

### Bài A — Canvas tối thiểu với ba nodes

**Mục tiêu:** Tạo panel Canvas có ba khung **Gateway**, **Checkout**, **Payment** và ít nhất ba metric values động.

1. Trong Explore, xác nhận có data source Prometheus và metric **up** hoặc metric có thật trong lab.
2. Tạo dashboard thực hành và chọn Canvas.
3. Thêm ba query tương ứng ba node; có thể dùng **min(up{job="..."})** sau khi thay job đúng thực tế.
4. Thêm ba khung, tên node và các đường nối tĩnh.
5. Thêm một metric-value element cho mỗi node, bind vào đúng query/field.
6. Áp dụng value mapping cho **1/0**, nếu element hỗ trợ.
7. Đặt mô tả **“Scrape status, không phải sức khỏe nghiệp vụ”**.
8. Save dashboard, mở lại và kiểm tra binding của cả ba elements.

**Tiêu chí đạt:** Khi Inspect, mỗi số trên Canvas có thể truy ngược tới query/field cụ thể; không dùng một giá trị tĩnh để giả làm dữ liệu động.

### Bài B — Thêm checkout error ratio và p95

**Mục tiêu:** Hiển thị thêm hai metric không cùng đơn vị dưới Checkout.

1. Chạy query error ratio (0–1) và p95 latency (seconds) trong Explore.
2. Thêm queries ở panel và kiểm tra dạng kết quả.
3. Thêm hai metric-value elements dưới node Checkout.
4. Đặt một element **Percent (0.0–1.0)**, một element **seconds/milliseconds**.
5. Áp dụng màu/ngưỡng minh họa nếu được hỗ trợ.
6. Giả lập kiểm thử bằng việc chọn một time range có dữ liệu khác nhau; **không cố gây lỗi production**.
7. Ghi rõ query nào trả No data và biểu diễn Unknown.

**Tiêu chí đạt:** Người xem không nhầm 0,07 là 0,07% hoặc 0,72 s là 0,72 ms; tên metric và window được thể hiện rõ.

### Bài C — Chuyển từ Canvas sang điều tra

**Mục tiêu:** Đặt ít nhất một đường đi điều tra hợp lệ.

1. Từ node Checkout, thêm link tới dashboard chi tiết nếu có.
2. Kiểm tra link dùng đúng **service**, **env**, time range hoặc biến đã có.
3. Nếu Loki được cấp quyền, thử link hoặc thao tác mở Explore và lọc service.
4. Nếu có log chứa trace_id và Tempo, kiểm tra đường mở trace thực tế.
5. Nếu không có trace_id, **không tự dựng URL trace giả**; chỉ ghi lại điều kiện còn thiếu.
6. Mở link bằng vai trò người dùng thông thường để kiểm tra quyền.

**Tiêu chí đạt:** Người trực có thể từ node bất thường đi đến dữ liệu chứng cứ mà không phải đoán tên service hoặc môi trường.

### Bài D — Khả năng chịu lỗi dữ liệu

**Mục tiêu:** Thử cách Canvas phản ánh dữ liệu không còn hợp lệ.

1. Chọn một query/field mà lab cho phép tạo **No data** bằng cách thay time range sang khoảng không có mẫu; không sửa metric nguồn.
2. Quan sát node: còn hiển thị số cũ không? Có Unknown/No data không?
3. Kiểm tra reducer như **Last not null** nếu có.
4. Khôi phục time range; xác minh dữ liệu xuất hiện trở lại.
5. Viết quy tắc xử lý trạng thái thiếu một cách có thể giải thích cho người trực.

**Tiêu chí đạt:** Người học không gọi No data là **Healthy**, không biến dữ liệu thiếu thành 0 tùy tiện.

## 17. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| Không tìm thấy Canvas trong danh sách visualization | Khác phiên bản hoặc chưa hỗ trợ/cấu hình tính năng | Xác nhận Grafana instance, quyền và khả năng Canvas |
| Thêm Canvas nhưng không có giá trị động | Chưa có query hoặc chưa bind field | Kiểm tra query preview, metric-value element và lựa chọn field |
| Tất cả nút hiển thị cùng một số | Cùng bind field mặc định | Gắn từng element với query/field riêng, Inspect schema |
| Payment xanh trong khi một instance scrape fail | Chọn một series thay vì gộp đúng | Kiểm tra grouping/labels, thử min(up) theo mục tiêu |
| Dịch vụ hiện Healthy từ up=1 dù trả HTTP 500 | up chỉ đo scrape exporter | Đổi nhãn **Scrape OK**, thêm error/latency/SLI |
| Số Checkout bị sai sau thêm query mới | Field order/tên trùng thay đổi | Đặt tên/refId ổn định, kiểm tra binding sau thay đổi |
| Error ratio 0,07 nhưng Canvas hiện 0,07% | Nhầm unit Percent | Dùng Percent (0.0–1.0) hoặc đổi query có chủ đích |
| p95 0,8 s bị hiểu là 0,8 ms | Sai đơn vị | Chọn unit seconds hoặc nhân 1000 và dùng ms |
| Nút xanh khi query No data | Màu shape tĩnh hoặc reducer giữ số cũ | Thêm Unknown/freshness indicator, phân biệt tĩnh/động |
| Query quá chậm | Trả nhiều series, regex rộng, time range lớn | Thu hẹp filter, aggregate tại backend, kiểm tra Inspector |
| Link đến Loki không lọc đúng service | Variable/URL mapping sai | Kiểm tra link templates và labels thực tế |
| Không mở được Tempo trace | Thiếu trace ID, quyền, sampling/retention | Kiểm tra derived field/correlation và data source |
| Đường nối sai dependency | Topology viết tay đã lỗi thời | Review lại với chủ hệ thống, cập nhật hoặc dùng nguồn topology động |
| Mixed chỉ hiện Prometheus | Loki query chưa trả numeric series/bind sai | Kiểm tra từng query trong Explore và field mapping |
| Shape không đổi màu theo metric | Element/phiên bản không hỗ trợ dynamic style | Đổi màu metric-value element hỗ trợ; dùng text status; không giả tính năng |
| Dashboard mở lại mất thay đổi | Mới Apply, chưa Save | Save dashboard, kiểm tra folder/URL và quyền |
| Người xem thấy No data còn người tạo xem đủ | Quyền data source/tenant khác nhau | Kiểm tra RBAC nguồn và folder |
| Canvas sai layout khi chuyển màn hình | Shapes/overlays phụ thuộc kích thước | Thử nhiều kích thước, giảm chi tiết và canh lại bố cục |
| Thay metric labels mà nút không cập nhật | Query/filter không còn khớp | Inspect và chỉnh đúng label; kiểm thử sau deploy |
| Panel màu đỏ nhưng không có thông báo | Threshold không phải alert rule | Kiểm tra rule evaluation, trạng thái và notification policy |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Canvas có thể tự suy ra tất cả quan hệ checkout → inventory → payment chỉ từ metric error ratio không?

**Câu 2.** Một node Inventory hiển thị **up=1**. Có thể kết luận inventory phục vụ nghiệp vụ bình thường không?

**Câu 3.** Vì sao cần xác định field hoặc query cụ thể cho mỗi metric-value element thay vì chọn “series đầu tiên”?

**Câu 4.** Một Canvas node chuyển đỏ theo ngưỡng error ratio. Grafana có tự gửi notification cho on-call không?

**Câu 5.** Error ratio raw trong Prometheus là **0,07**. Muốn hiển thị **7%**, nên dùng unit/thang nào?

**Câu 6.** Một element sử dụng **Last not null** vẫn hiển thị “Scrape OK” sau khi data source ngừng trả mẫu. Rủi ro là gì?

**Câu 7.** Tại sao không nên dùng nội dung của một trace Tempo bất kỳ làm bằng chứng tất cả requests đều đi qua cùng dependency?

**Câu 8.** Khi có nhiều nodes và edges thay đổi rất thường xuyên, vì sao có thể cần xem Node graph hoặc giải pháp topology động thay vì một Canvas do người thiết kế tự bố trí?

**Câu 9.** Nếu muốn từ node Checkout đi tới các logs của service ở đúng thời gian incident, cần kiểm tra điều kiện gì?

**Câu 10.** Một dashboard Canvas được provisioning sang production, nhưng các data source UIDs khác environment test. Điều gì có thể xảy ra?

### Gợi ý đáp án

1. **Không.** Cần topology/edges từ kiến trúc hoặc nguồn dữ liệu quan hệ phù hợp; metric error ratio không mã hóa mọi dependency.
2. **Không.** up=1 chỉ nói Prometheus scrape target thành công; chức năng ứng dụng cần metrics và bằng chứng khác.
3. Vì một query có thể trả nhiều series và thứ tự/labels có thể thay đổi; nếu bind sai, nút hiển thị metric của thành phần khác.
4. **Không.** Threshold hiển thị và alert rule/notification là hai lớp riêng.
5. Dùng **Percent (0.0–1.0)** với giá trị raw 0,07; hoặc chủ động nhân 100 và dùng Percent (0–100).
6. Dữ liệu cũ bị trình bày như realtime, có thể che mất gián đoạn thu thập.
7. Traces có thể bị sampling hoặc phụ thuộc vào route/feature; một trace không đại diện tất cả request.
8. Canvas layout thường được tác giả đặt thủ công, có thể khó bảo trì khi topology động; một visualization chuyên mô hình nodes/edges phù hợp hơn.
9. Quyền Loki, đúng labels service/env, time range và cách cấu hình data link/variable/Explore.
10. Query có thể No data/lỗi vì tham chiếu sai nguồn; cần ánh xạ UID và kiểm thử provisioning trên environment đích.

## 19. Checklist trước khi bàn giao

- [ ] Tôi đã xác định **Canvas cần giải quyết câu hỏi vận hành gì**, không chỉ tạo hình minh họa.
- [ ] Topology trên sơ đồ có owner xác nhận, mũi tên/connection có ý nghĩa rõ.
- [ ] Tôi phân biệt các element **tĩnh** và **động**.
- [ ] Mỗi giá trị động có **query/data source/field** đúng và đã Inspect.
- [ ] Metric labels, time range, query window và unit phù hợp với từng nút.
- [ ] Tôi không gọi **up=1** là chứng cứ đầy đủ của service health.
- [ ] Tôi phân biệt **0**, **No data**, stale và lỗi query.
- [ ] Tôi không để giá trị cũ màu xanh che data source đang mất dữ liệu.
- [ ] Tôi giữ màu, value mappings và nhãn thống nhất, có chú giải dễ đọc.
- [ ] Tôi không nhầm **threshold màu** với **alert rule/notification**.
- [ ] Data links tới dashboard/Explore Loki/Tempo đã được kiểm thử theo quyền và labels.
- [ ] Tôi không để credentials, trace ID giả hoặc dữ liệu nhạy cảm trong links/labels.
- [ ] Tôi đã kiểm tra layout ở kích thước màn hình phù hợp và trong trạng thái No data.
- [ ] Tôi không kéo quá nhiều series về một Canvas chỉ để hiển thị vài số.
- [ ] Tôi biết ai chịu trách nhiệm cập nhật sơ đồ khi kiến trúc thay đổi.
- [ ] Tôi đã Apply, Save dashboard, mở lại và kiểm tra mọi query, binding, link.
- [ ] Nếu dashboard được provisioning, tôi đã xác nhận tương thích phiên bản và data source mapping.

## 20. Ghi nhớ

**Grafana Canvas** phù hợp để trình bày **một sơ đồ hệ thống do người thiết kế chủ động sắp xếp** với **các giá trị động từ backend**. Phần tử tĩnh giải thích **thành phần và phụ thuộc**; field bindings, thresholds và value mappings giúp người xem nhận biết **các tín hiệu đang được quan sát**; data links dẫn tới Time series, logs và traces để điều tra.

Một nút màu đỏ **không tự chứng minh nguyên nhân sự cố**, một nút màu xanh từ **up=1** **không chứng minh ứng dụng khỏe toàn diện**, và một giá trị từ **Last not null** có thể là số cũ khi mất dữ liệu. Sơ đồ thực sự hữu ích khi **nguồn metric chính xác, tên/đơn vị rõ, missing data minh bạch, topology được xác nhận, quyền truy cập đúng và links điều tra hoạt động**. Đó là cách dùng Canvas để hỗ trợ phân tích sự cố trên Prometheus, Loki và Tempo thay vì chỉ vẽ một bức tranh kiến trúc đẹp.
