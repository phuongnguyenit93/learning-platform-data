# Ước lượng số truy vấn từ panel, biến và nội dung lặp

> **Chương:** Hiệu năng dashboard  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Bài học tập trung vào ngân sách tải truy vấn phát sinh từ cấu trúc dashboard, các biến và cơ chế lặp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt số panel với số executable query targets và số panel instances thực tế.
2. Phân biệt lượt **truy vấn logic**, HTTP/API requests và lượng công việc thực hiện ở Prometheus, Loki hoặc Tempo.
3. Lập bảng kiểm kê panel thường, panel nhiều targets, library panels và targets ẩn.
4. Tính số lượt truy vấn sơ bộ do repeated panels và repeated rows sinh ra.
5. Nhận biết khi nào hai nhánh repeat được cộng và khi nào các cấp repeat tạo tích số instances.
6. Phân loại Query variables, Datasource variables, Ad hoc filters và variables tĩnh theo nguy cơ tạo truy vấn bổ sung.
7. Ước lượng chi phí refresh variables khi tải dashboard, đổi time range hoặc đổi biến cha.
8. Cộng annotations, dashboard expressions và các nguồn truy vấn phụ khác khi chúng thực sự kích hoạt.
9. Tính số lượt truy vấn trên mỗi lần mở, mỗi tick auto-refresh, mỗi phút và khi có nhiều người xem.
10. Giải thích vì sao một truy vấn rộng có thể nặng hơn nhiều truy vấn nhỏ do cardinality, time range, step và số samples.
11. Đánh giá các yếu tố batching, cache, retry, lazy loading và backend fan-out làm khác biệt giữa ước lượng và phép đo.
12. Dùng Grafana Query Inspector, Network tools và backend telemetry để xác minh số liệu.
13. Tối ưu dashboard mà không làm sai error ratio, p95, scope, liên kết logs/traces hoặc quyền truy cập.
14. Hoàn thành bài lab, bảng ngân sách và kiểm thử trước/sau thay đổi.

**Câu hỏi trung tâm:** “Với các giá trị biến, panels đang hiển thị, chu kỳ làm mới và số người xem cụ thể, dashboard sẽ kích hoạt những truy vấn nào và tạo áp lực lên hạ tầng ở mức nào?”

## 2. Không thể lấy số panel làm số truy vấn

Một dashboard hiển thị 12 panels không đồng nghĩa có đúng 12 truy vấn trong mỗi lượt refresh.

Những lý do phổ biến:

- Một panel chứa query targets A, B, C.
- Một repeated panel tạo nhiều panel instances theo các giá trị của biến.
- Một repeated row nhân các panels thuộc row.
- Các Query variables nạp danh sách options từ datasource.
- Variable phụ thuộc có thể chạy lại khi biến cha đổi.
- Annotations cần thêm các truy vấn để đánh dấu deployment hoặc incident.
- Một panel có thể dùng nhiều datasources và expressions.
- Một số panels không được thực thi ngay vì collapsed row, tab ẩn hoặc lazy loading tùy runtime.
- Mỗi Viewer hoặc báo cáo render có thể mở thêm một phiên truy vấn.
- Auto-refresh làm panel queries chạy lại theo chu kỳ.

Dashboard performance vì vậy phải được xem như **một đồ thị sự kiện và phụ thuộc**, không chỉ một danh sách panel.

### 2.1. Ví dụ gợi mở

Một trang checkout có bốn panels cố định, một repeated panel theo năm services và một repeated row theo ba regions. Thêm ba query variables và hai annotations. Dù người dùng thấy bốn panels ở hàng đầu, số lượt truy vấn logic khi mở trang có thể lớn hơn 20 rất nhiều.

### 2.2. Không phải phép đếm càng thấp càng tốt

Một panel rất rộng có thể thực hiện một PromQL target nhưng quét hàng trăm nghìn series. Một dashboard 20 targets nhỏ, được lọc chặt, đôi khi tải nhẹ hơn.

Mục tiêu là tìm **cân bằng giữa số lần gọi, lượng dữ liệu xử lý, độ trễ và chất lượng điều tra**, chứ không phải giảm mọi thứ về một query.

## 3. Ba lớp số đếm bắt buộc tách biệt

~~~mermaid
flowchart TD
    A["User opens dashboard / changes variable"] --> B["Panel instances + variable queries + annotations"]
    B --> C["Logical datasource query targets"]
    C --> D["Grafana data source API / HTTP requests"]
    D --> E["Plugin / proxy / caching"]
    E --> F["Prometheus / Loki / Tempo operations"]
    F --> G["Series, log bytes, trace spans, CPU and memory"]
~~~

### 3.1. Lượt truy vấn logic

Một target đang được đánh giá một lần được tính là một lượt logic. Nếu một panel có hai targets và được render năm lần vì repeat, ngân sách panel sơ bộ là 10 lượt.

### 3.2. HTTP/API requests

Một HTTP request có thể chứa nhiều targets, hoặc một target có thể làm plugin phát nhiều requests hoặc retries. Browser còn tải dashboard metadata, assets, variables và những APIs khác.

Vì vậy:

\[
\text{Số lượt logic} \ne \text{Số HTTP requests}
\]

trong nhiều trường hợp.

### 3.3. Backend work

Đây là số lượng công việc backend thực tế: samples scanned, series evaluated, logs scanned, traces searched, bytes transferred, CPU, RAM và duration. Một request có thể tiêu tốn nhiều tài nguyên hơn một chục request khác.

### 3.4. Cách ghi số đúng

Nên công bố riêng:

| Lớp | Số liệu | Cách kiểm chứng |
|---|---|---|
| Logic | Query executions / event | Panel/variable inventory và Query Inspector |
| Transport | HTTP requests / event | Browser Network và Grafana logs |
| Backend | Query duration, CPU, bytes, series, samples | Metrics/logs của backend hoặc datasource |

Không báo “dashboard gọi 40 queries” mà không nói 40 targets logic, requests hay backend operations.

## 4. Những gì có thể sinh truy vấn

| Nguồn | Có thể phát sinh gì? | Ghi chú |
|---|---|---|
| Panel thông thường | 1 hoặc nhiều executable targets | Mỗi target có logic riêng |
| Repeated panel | Targets nhân theo số instances | Phụ thuộc giá trị biến được chọn |
| Repeated row | Targets của panels bên trong nhân theo rows | Kiểm tra collapsed/lazy behavior |
| Nested repeated content | Tổ hợp instances | Chỉ nhân khi thực sự tạo cặp instances |
| Library panel | Queries ở từng instance đang dùng | Chia sẻ definition không đồng nghĩa chia sẻ kết quả |
| Query variable | Lấy danh sách lựa chọn từ datasource | Tùy Refresh mode |
| Datasource variable | Liệt kê/chọn datasource | Có thể dùng metadata, không phải PromQL mặc định |
| Ad hoc filter | Khám phá labels/filter options khi cần | Plugin-dependent |
| Constant/Custom/Text box | Không thường query để lấy options | Thay giá trị có thể làm panels requery |
| Annotation | Tải sự kiện trong time range | Tính nếu có truy vấn được kích hoạt |
| Expression | Math/reduce/resample | Có xử lý, không nhất thiết một backend query |
| Transformation | Xử lý data frames | Thường không tự tạo Prometheus query |
| Dashboard links | Điều hướng tới dashboard khác khi click | Không mặc định tải đích trước |
| Explore | Truy vấn khi người dùng mở Explore | Không thuộc load đầu nếu chưa mở |
| Alert evaluation | Scheduler độc lập với browser dashboard | Tính riêng trong backend tổng |
| Report rendering | Một lượt tải dashboard do hệ thống report | Có thể thêm phiên workload |

**Đếm các nguồn thật sự hoạt động**, không mặc định một query cho mỗi thành phần có tên.

## 5. Các ký hiệu cho bài toán

| Ký hiệu | Ý nghĩa |
|---|---|
| P | Số panel definitions đang xem xét |
| Iᵢ | Số instances thực thi của panel i |
| Qᵢ | Số executable query targets trong một instance của panel i |
| Lₚ | Tổng lượt truy vấn logic của panels |
| V | Lượt query variables thật sự chạy |
| A | Lượt annotation queries thật sự chạy |
| O | Lượt logic phụ trợ đã được xác minh |
| Nₑ | Tổng lượt logic cho sự kiện e |
| T | Chu kỳ auto-refresh, tính bằng giây |
| U | Số browser sessions/viewers cùng hoạt động |
| R | Số giá trị được dùng để lặp |
| D | Độ dài khoảng thời gian truy vấn |
| Δ | Step đánh giá của time series |
| S | Số series/streams/backend entities có liên quan |

Chỉ dùng ký hiệu để lập kế hoạch; chúng không phải API Grafana.

## 6. Kiểm kê số executable targets của mỗi panel

### 6.1. Bảng panel mẫu

| Panel | Target A | Target B | Target C | Qᵢ |
|---|---|---|---|---:|
| Request rate | PromQL RPS | — | — | 1 |
| Error ratio | PromQL 5xx | PromQL tổng | — | 2 |
| p95 latency | PromQL histogram | — | — | 1 |
| Dependency overview | PromQL errors | PromQL latency | — | 2 |
| Error by service | PromQL 5xx | PromQL total | — | 2 |
| Region RPS | PromQL | — | — | 1 |
| Region errors | PromQL A | PromQL B | — | 2 |

Bốn panel đầu là fixed overview: \(1+2+1+2=6\) lượt logic nếu tất cả được chạy đúng một lần.

### 6.2. Target ẩn có thể vẫn phải tính

Cần phân biệt:

- Target thật sự được disabled;
- Target vẫn query nhưng chỉ bị ẩn khỏi biểu đồ;
- Target dùng làm input cho expression hoặc transformation;
- Target không được nạp vì panel chưa được render;
- Target được trả từ cache.

Không đếm theo số lines được vẽ. Kiểm tra Query Inspector để xác định payload nào được thực thi.

### 6.3. Query trùng nhau ở hai panels

Hai panels có cùng PromQL không bảo đảm backend nhận đúng một query vì batching/dedup/cache phụ thuộc plugin và version. Trong ngân sách logical targets, vẫn đếm mỗi target execution; khi đo backend mới xem kết quả có được chia sẻ không.

### 6.4. Mixed datasource

Một panel chứa Prometheus target và Loki target vẫn có hai executable targets nhưng chi phí khác nhau. Nên tách nguồn trong bảng audit để không dùng chung một mức cost.

## 7. Công thức cơ sở cho panels

Với một sự kiện load hoặc refresh:

\[
L_p \approx \sum_{i=1}^{P} I_i \times Q_i
\]

Trong đó:

- Iᵢ = 1 với panel thông thường;
- Iᵢ có thể lớn hơn 1 với repeated panel/row;
- Qᵢ là số target thực thi trên mỗi instance.

Dấu xấp xỉ nhắc rằng trạng thái UI, hidden/collapsed, plugin behavior và cache có thể làm phép đo khác dự báo.

### 7.1. Ví dụ đơn giản

| Loại | Instances | Targets/instance | Lượt logic |
|---|---:|---:|---:|
| Overview A | 1 | 2 | 2 |
| Overview B | 1 | 1 | 1 |
| Repeated panel C | 5 | 2 | 10 |
| Repeated panel D | 3 | 3 | 9 |
| **Tổng** | | | **22** |

### 7.2. Nhiều targets trong một panel

Một panel Error ratio có A = 5xx count, B = total count và C = một datasource expression kết hợp A/B. Cần biết C là server-side expression hay backend query để quyết định tính vào Qᵢ backend hoặc công việc xử lý O.

### 7.3. Một panel có thể chỉ có một target nhưng nhiều series

Một PromQL sum by(service) trả 40 service series vẫn là một target logic. Không nhân số requests với 40 chỉ vì biểu đồ vẽ 40 lines.

## 8. Repeated panel: nhân số target theo values được chọn

Nếu một panel được lặp theo service với R giá trị và có Q executable targets:

\[
L_{\text{repeat-panel}} \approx R\times Q
\]

Ví dụ:

| Services được chọn | Instances | Targets/instance | Lượt logic |
|---|---:|---:|---:|
| 1 | 1 | 2 | 2 |
| 3 | 3 | 2 | 6 |
| 5 | 5 | 2 | 10 |
| 20 | 20 | 2 | 40 |

### 8.1. Include All là rủi ro riêng

Nếu service variable có 80 lựa chọn và All khiến 80 panel instances được render, một panel 2 targets có thể tạo 160 logical executions cho một lần làm mới. Nhưng custom All, repeat settings và version có thể khiến số instances khác. **Đếm selected instances thực tế**, không chỉ tổng options.

### 8.2. Repeated panel khác một panel nhiều series

Một Time series duy nhất có thể dùng:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

để trả về nhiều services trong một target. Một repeated panel có thể thực thi nhiều queries riêng theo service.

Đổi thiết kế có thể giảm query count nhưng query tổng có thể scan nhiều series. Test performance và khả năng đọc trước khi quyết định.

### 8.3. Replication ở application không đồng nghĩa panel repeat

Nếu metric có labels pod=1..30 và một panel dùng sum by(service), nó không tự biến thành 30 panel queries. Số metric series/labels và số panel instances thuộc hai lớp khác nhau.

## 9. Repeated rows: tính cả các panels bên trong

Giả sử một row chứa ba panels với Q lần lượt 1, 2 và 1 targets, lặp theo bốn regions:

\[
L_{\text{row}}=4\times(1+2+1)=16
\]

### 9.1. Bảng tính

| Region | RPS | Errors | p95 | Tổng |
|---|---:|---:|---:|---:|
| ap-southeast-1 | 1 | 2 | 1 | 4 |
| eu-west-1 | 1 | 2 | 1 | 4 |
| us-east-1 | 1 | 2 | 1 | 4 |
| us-west-2 | 1 | 2 | 1 | 4 |
| **Tổng** | | | | **16** |

### 9.2. Row collapsed

Tùy Grafana version, layout và cơ chế render, nội dung collapsed/ẩn có thể không được query ngay, hoặc có hành vi khác. Phải tách:

- Tải nếu tất cả rows mở;
- Tải theo trạng thái khi người dùng vừa mở dashboard;
- Queries phát sinh khi một row được mở;
- Queries khi refresh sau đó.

Không viết quy tắc cứng rằng collapsed row luôn gọi hoặc không gọi datasource.

### 9.3. Hiệu năng frontend cũng tăng

Một row lặp tạo thêm panels, transforms, legends và DOM components. Kể cả backend có cache, dashboard vẫn có thể chậm do nhiều elements ở browser.

## 10. Repeat độc lập và repeat lồng nhau

### 10.1. Hai nhánh repeat độc lập: cộng

Một repeated panel theo 5 services, Q=2, và một repeated row theo 3 regions chứa hai panels mỗi panel Q=1:

\[
L=5\times2 + 3\times(1+1)=16
\]

### 10.2. Lặp lồng nhau thực: nhân

Nếu dashboard/layout thật sự tạo một instance cho **mỗi cặp** trong 3 regions × 5 services, mỗi instance có 2 targets:

\[
L=3\times5\times2=30
\]

Không mặc định mọi tổ hợp nested repeat được Grafana hỗ trợ trong mọi version. Cần kiểm tra số instances thực.

### 10.3. Số values của con khác giữa các cha

Nếu ba regions có lần lượt 3, 5, 2 services:

\[
L=Q\times(3+5+2)
\]

Với Q=2, \(L=20\).

Không dùng \(R\times S\) cố định khi service options phụ thuộc region.

### 10.4. Table rows không phải repeated panels

Một Table query trả 50 dòng service không tạo 50 backend requests chỉ vì có 50 rows. Repeated panel và records trong data frame là hai khái niệm khác nhau.

## 11. Variables: loại nào tạo query để lấy options?

| Variable | Đặc trưng | Khả năng tạo datasource requests |
|---|---|---|
| Query | Lấy values từ datasource | Có |
| Datasource | Chọn nguồn được cấu hình | Có thể truy vấn metadata, không mặc định PromQL |
| Ad hoc filters | Khám phá label keys/values khi hỗ trợ | Có thể |
| Chained Query | Lựa chọn phụ thuộc variable khác | Có, tùy refresh |
| Custom | Values tĩnh | Thường không cần backend để tải options |
| Constant | Một giá trị cấu hình | Thường không cần backend để tải options |
| Text box | Giá trị người dùng nhập | Thường không cần backend để tải options |
| Interval | Chọn interval | Thường không cần backend để tải options |

### 11.1. Query variable ví dụ

~~~text
Variable: service
Type: Query
Datasource: Prometheus
Example query: label_values(http_requests_total, service)
~~~

Cú pháp label_values thường dùng trong Grafana query variable, không phải một biểu thức PromQL chuẩn được gửi nguyên văn tới endpoint query theo mọi plugin. Có thể dùng label APIs hoặc logic plugin khác.

### 11.2. Variable có thể chậm hơn panel

Query options cho label cardinality rất lớn có thể tốn thời gian đáng kể. Một query variable không mặc định “rẻ hơn” một panel query.

### 11.3. Variable tĩnh vẫn tác động panel

Một Custom variable không chạy query backend để lấy options nhưng khi người dùng đổi giá trị, các panels tham chiếu variable có thể requery.

## 12. Refresh mode của Query variable

Những lựa chọn thường gặp:

- Never;
- On dashboard load;
- On time range change.

Tên option và hành vi chi tiết phụ thuộc phiên bản Grafana, plugin và đường event.

### 12.1. Never

Phù hợp với options ổn định, nhưng không được suy rằng mọi hoàn cảnh đều có 0 lần nạp options từ datasource trong vòng đời dashboard.

### 12.2. On dashboard load

Query options có thể chạy khi mở dashboard. Nếu có nhiều người/viewer sessions, mỗi phiên có thể tạo request mới, trừ khi cache/logic hiện hữu làm giảm.

### 12.3. On time range change

Phù hợp với options phụ thuộc $__range hoặc dữ liệu trong khoảng thời gian đang chọn. Thay time range có thể nạp lại variable và chuỗi biến con.

### 12.4. Auto-refresh khác thao tác đổi time range

Auto-refresh thường query lại panel data; không có một quy tắc phổ quát rằng mọi Query variable với On time range change đều chạy mỗi tick. Phải kiểm tra trong đúng Grafana version.

### 12.5. Thử nghiệm refresh modes

Kiểm tra:

1. Initial dashboard load;
2. Manual refresh;
3. Auto-refresh tick;
4. Đổi Last 1h sang Last 6h;
5. Đổi variable cha;
6. Mở lại browser tab.

Ghi request đã phát sinh và labels/values được tính lại.

## 13. Biến phụ thuộc và cascading queries

Giả sử:

~~~text
environment
    |
    v
cluster
    |
    v
namespace
    |
    v
service
    |
    v
instance
~~~

Đổi environment có thể dẫn đến việc query lại cluster, namespace, service, instance, cùng các panels dùng chúng.

### 13.1. Ngân sách đơn giản

Nếu bốn Query variables con thật sự được nạp lại một lần:

\[
V_{\text{cascade}}\approx4
\]

Nhưng một số plugin/versions có thể phát nhiều metadata calls, bỏ qua variable không bị ảnh hưởng hoặc kết hợp requests. Đây không phải cam kết đúng bốn HTTP requests.

### 13.2. Event đổi variable

\[
N_{\text{variable-change}}
\approx V_{\text{affected}}
+L_{\text{affected panels}}
+A_{\text{affected}}
\]

Cần tính lại số repeated instances sau khi variable values đổi.

### 13.3. Tối ưu variable queries

- Giữ chuỗi dependencies thực sự cần thiết.
- Dùng Custom/Constant khi values ít đổi.
- Tránh query_result quá rộng khi label metadata đáp ứng được.
- Đặt Refresh mode đúng mục đích.
- Scope options theo environment và cluster.
- Đo number of requests và response size của variable.

## 14. Multi-value và Include All

Một Query variable dùng nhiều values có hai tác động độc lập:

1. Mở rộng dữ liệu mà một query target xử lý;
2. Tăng số instances nếu variable điều khiển panel repeat.

### 14.1. Multi-value trong một panel

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"__SVC_FMT__"
  }[$__rate_interval])
)
~~~

Đây là **một target** dù regex có thể chọn nhiều services. Phải kiểm tra Grafana interpolation của variable trong Query Inspector và label semantics. Đừng dùng variables làm security boundary.

### 14.2. Multi-value với repeat

Nếu 25 services được chọn và panel Q=2 lặp đủ 25 lần:

\[
L_{\text{repeat}}=25\times2=50
\]

### 14.3. So sánh hai cách

| Thiết kế | Số logical targets | Điều cần đo |
|---|---:|---|
| Một panel sum by(service) | 1 | Series/cardinality/CPU |
| 25 repeated panels, 1 target | 25 | Concurrency và UI memory |
| 25 repeated panels, 2 targets | 50 | Query count và concurrency |
| Một Table query theo service | 1 | Result rows và transformations |

Số logical targets thấp không đồng nghĩa tổng backend work thấp.

## 15. Annotations và nguồn truy vấn ngoài panels

Annotations có thể lấy deployment events, alert state hoặc incident markers theo time range. Nếu một dashboard có hai annotation sources và cả hai đang được query, có thể cộng 2 lượt logic trong sự kiện tương ứng.

### 15.1. Công thức có annotations

\[
N_e\approx L_{p,e}+V_e+A_e+O_e
\]

Trong đó O gồm logic phụ trợ được xác minh, không phải một hằng số mặc định.

### 15.2. Annotations cũng có trigger riêng

Chuyển time range hoặc refresh có thể khiến annotation query chạy lại tùy cấu hình. Cần đo.

### 15.3. Links không tự truy vấn dashboard đích

Một dashboard link/data link chưa click không nên mặc định được tính là toàn bộ query load của destination. Chỉ khi người dùng mở dashboard/Explore đích mới cộng thêm sự kiện mới.

### 15.4. Alert evaluations là workload riêng

Grafana Alerting thường tính alert rules theo scheduler, độc lập với việc dashboard có người xem hay không. Không cộng alert evaluations vào mỗi browser load trừ khi đang lập ngân sách toàn hệ thống.

## 16. Công thức đếm theo sự kiện

\[
N_e\approx
\sum_i I_{i,e}\times Q_{i,e}
+V_e+A_e+O_e
\]

Nêu rõ sự kiện e:

| Sự kiện | Panels | Variables | Annotations |
|---|---|---|---|
| Initial load | Các panel instances cần tải | Tùy modes/cache | Tùy cấu hình |
| Manual refresh | Panel queries đang hoạt động | Tùy implementation | Tùy |
| Auto-refresh tick | Panel queries đang hoạt động | Không mặc định chạy lại mọi biến | Tùy |
| Time range change | Các panel liên quan | Biến phụ thuộc time | Có thể |
| Variable change | Các panel dùng biến | Cascading variables | Tùy |
| Open collapsed row | Các panels mới được kích hoạt | Có thể không | Tùy |
| Open Explore | Truy vấn ở Explore | Độc lập | Có thể |
| Report rendering | Phiên tải dashboard mới | Tùy report settings | Tùy |

### 16.1. Đừng dùng một N cho mọi thao tác

Nếu initial load query variables nhưng auto-refresh chỉ query panels, hai sự kiện có N khác nhau.

### 16.2. Layout và loading strategy ảnh hưởng số thực

Trong một số versions/layouts, các panels chưa trong viewport hoặc collapsed có thể chưa được query. Không có công thức nào thay được việc đếm instances đang hoạt động trong UI thật.

## 17. Bài toán tổng hợp: dashboard checkout

Một dashboard giả định có:

- Bốn fixed panels.
- Một repeated panel Error by service.
- Một repeated row Region detail.
- Ba query variables.
- Hai annotation sources.

### 17.1. Fixed panels

| Panel | Targets | Instances | Lượt |
|---|---:|---:|---:|
| Request rate | 1 | 1 | 1 |
| Error ratio | 2 | 1 | 2 |
| p95 latency | 1 | 1 | 1 |
| Dependency overview | 2 | 1 | 2 |
| **Tổng fixed** | | | **6** |

### 17.2. Repeated panel

Có năm services được chọn, mỗi instance có hai targets:

\[
L_{\text{service}}=5\times2=10
\]

### 17.3. Repeated row

Có ba regions, mỗi row có hai panels với Q=1 và Q=2:

\[
L_{\text{region}}=3\times(1+2)=9
\]

### 17.4. Panels subtotal

\[
L_p=6+10+9=25
\]

### 17.5. Variable và annotations

Giả định **từ phép đo trong lab**:

- Ba query variables chạy một lượt mỗi biến lúc load: V=3.
- Hai annotation sources chạy một lượt mỗi nguồn: A=2.
- Không có logic bổ sung được xác minh: O=0.

### 17.6. Tổng initial load

\[
N_{\text{initial}}=25+3+2=30
\]

Ước lượng: **30 lượt truy vấn logic khi tải ban đầu** theo các giả định trên.

Không khẳng định đó là 30 HTTP requests hoặc 30 truy vấn đi vào Prometheus: plugins có thể batch, retries, cache và một số panel chưa render.

### 17.7. Vì sao kết quả quan sát có thể khác?

- Có row collapsed.
- Selected services/regions không đúng 5/3.
- Target bị disabled.
- Query variable không nạp lại.
- Annotation nguồn tắt.
- Browser/network retry.
- Datasource plugin gộp requests.
- Chỉ một số panels được load theo viewport.
- Query nằm trong panel expression.
- Thử nghiệm thiếu thời gian chờ.

## 18. Auto-refresh: ước lượng lượt/phút

Nếu một tick chạy \(N_{\text{tick}}\) lượt logic và refresh mỗi T giây:

\[
\text{Lượt/phút}\approx
N_{\text{tick}}\times\frac{60}{T}
\]

Đây là trung bình trong điều kiện ticks đều, không có throttling, tab pause hoặc network failures.

### 18.1. Tiếp tục ví dụ

Giả sử auto-refresh query lại 25 panel targets và 2 annotation queries, nhưng không query variables:

\[
N_{\text{tick}}=25+2=27
\]

T = 15 giây, tức 4 ticks/phút:

\[
27\times4=108
\]

Khoảng 108 lượt logic/phút cho một session từ các tick định kỳ.

### 18.2. Nếu variables cũng refresh

Nếu đo cho thấy 3 variables chạy lại ở mỗi tick:

\[
N_{\text{tick}}=25+2+3=30
\]

\[
30\times4=120
\]

Điểm này **phải đo**, không tự chọn câu trả lời dựa vào tên Refresh mode.

### 18.3. So các chu kỳ với N=27

| T | Ticks/phút | Logic/phút/phiên |
|---|---:|---:|
| 5 giây | 12 | 324 |
| 15 giây | 4 | 108 |
| 30 giây | 2 | 54 |
| 60 giây | 1 | 27 |
| 5 phút | 0,2 trung bình | 5,4 trung bình |

Không tồn tại 0,4 lượt logic vật lý; các giá trị lẻ biểu diễn trung bình qua nhiều khoảng quan sát.

### 18.4. Tổng trong 10 phút

Nếu có initial load 30 lượt và đúng 40 ticks, mỗi tick 27 lượt:

\[
N_{10m}=30+40\times27=1110
\]

Số ticks thực có thể lệch theo thời điểm load, browser scheduling và tab state. Đo ticks thay vì giả định đúng 40 trong mọi lần.

## 19. Nhiều viewers và hiệu ứng incident surge

Với U sessions hoạt động độc lập:

\[
N_{\text{sessions}}\approx U\times N_{\text{per-session}}
\]

Đây là cách dự báo workload sơ bộ trước cache/deduplication.

### 19.1. Ba người trực

Với 108 lượt logic/phút mỗi người:

\[
3\times108=324
\]

### 19.2. Hai mươi người cùng mở

\[
20\times108=2160
\]

Khoảng 2.160 lượt logic/phút trong mô hình không chia sẻ kết quả.

### 19.3. Peak concurrency khác total volume

Có thể có 100 queries trải đều trong một phút hoặc 100 queries cùng bắt đầu lúc dashboard refresh. Trường hợp thứ hai tạo áp lực concurrency lớn hơn dù tổng đếm bằng nhau.

### 19.4. Browser tab nền

Tab nền có thể bị throttle, pause hoặc vẫn refresh tùy browser/Grafana version. Không tự áp một quy tắc cứng. Thử nghiệm kịch bản on-call thực.

### 19.5. Report jobs và TV/kiosk

Một report renderer, wallboard hoặc tab dùng cả ngày là một session tải dữ liệu bổ sung. Nếu hằng chục báo cáo chạy cùng giờ, cần tính burst ngoài hoạt động của con người.

## 20. Số lượt ít không bảo đảm query nhẹ

Cost thực tế phụ thuộc:

| Yếu tố | Ảnh hưởng |
|---|---|
| Time range D | Dài hơn có thể cần đọc nhiều samples/chunks |
| Step Δ | Nhỏ hơn làm tăng evaluation points |
| Series cardinality S | Nhiều labels và series tăng công việc |
| Query expression | Regex/join/histogram/range functions |
| Source | Prometheus, Loki, Tempo khác công việc |
| Response size | Nhiều points/rows/log lines |
| Cache hit | Giảm backend work khi dùng được |
| Concurrency | Tăng queueing/CPU spike |
| Network | RTT, bytes, retries |
| Data freshness | Ảnh hưởng cache và khả năng đúng |
| Plugin behavior | Batching, caching, fan-out |

### 20.1. Số điểm time series đầu ra

Ước lượng số evaluation points một series:

\[
K\approx\left\lfloor \frac{D}{\Delta}\right\rfloor+1
\]

Nếu S series trả về đầy đủ:

\[
\text{Output points}\approx S\times K
\]

Ví dụ D=6 giờ (21.600 giây), Δ=30 giây, S=200:

\[
K=721,\qquad S\times K=144200
\]

Một query có thể trả gần 144.200 points. Đây là **ước lượng output**, không phải số samples backend đọc để tính range function, vì còn các cửa sổ nhìn lại và cơ chế lưu trữ.

### 20.2. Data scan khác returned rows

Loki query có thể scan rất nhiều bytes nhưng chỉ trả vài lines; Tempo search có thể xử lý nhiều objects hơn số traces trả về. Vì vậy giám sát cả backend scan/work.

## 21. Prometheus: chọn scope và rate window đúng

### 21.1. Query tổng hợp quá rộng

~~~promql
sum by (service, route, status_code, instance) (
  rate(http_requests_total[5m])
)
~~~

Nếu không có filter environment/cluster, query có thể đọc nhiều series và trả nhiều lines.

### 21.2. Lọc theo environment/service

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"${service:regex}"
  }[$__rate_interval])
)
~~~

Ví dụ dùng Grafana variable có multi-value format được xác minh. Query Inspector phải cho thấy interpolation thực và scope đúng.

### 21.3. Classic histogram p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[$__rate_interval])
  )
)
~~~

Label le phải được giữ trong phép tổng hợp classic histogram. Không thay p95 bằng trung bình p95 các instances để giảm queries, vì sai semantics.

### 21.4. Rate interval và scrape interval

Khi rate window quá ngắn so với scrape interval, kết quả có thể không ổn định/No data. $__rate_interval thường hữu ích trong Grafana Prometheus datasource nếu cấu hình scrape đúng; cần kiểm tra giá trị nội suy thực.

### 21.5. Recording rules

Recording rules có thể giảm cost query trực tiếp ở panels nhưng chuyển công việc sang rule evaluation và tăng series lưu trữ. Phải tính tổng chi phí backend, freshness và schema consistency.

## 22. Loki: số requests không đại diện log scan

Một LogQL query:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

có thể scan logs và parse JSON. Nếu lọc service và env không phải stream labels, query cần điều chỉnh theo schema thực.

### 22.1. Repeated log panels

Nếu có 20 repeated Logs panels cùng query 24h, mỗi panel một service, số logic targets có thể là 20 nhưng backend phải scan nhiều streams/chunks.

### 22.2. Scope trước khi parse

Chọn label selector đủ hẹp khi có indexed stream labels phù hợp. Tránh query tất cả services rồi parse hàng triệu lines chỉ để lọc một field.

### 22.3. Dời truy vấn chi tiết sang Explore

Một dashboard overview dùng metrics RED và data link tới Logs khi click có thể giảm nhiều LogQL calls ở mỗi tick. Nhưng vẫn phải giữ khả năng điều tra đúng service/time.

### 22.4. Không nhầm logs không có dữ liệu với logs khỏe

No data có thể do retention, ingest delay, tenant mismatch hoặc log pipeline lỗi. Không zero-fill như bằng chứng không có lỗi.

## 23. Tempo: trace search là workload khác

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Một Tempo search có thể khác đáng kể một PromQL range query về cách backend truy xuất dữ liệu.

### 23.1. Trace link chưa click

Một data link tới Tempo chỉ định URL/trace ID chưa chắc tạo request tới Tempo khi dashboard mở. Chỉ tính query khi tatsächlich có panel Tempo query hoặc người dùng mở link/Explore.

### 23.2. Sampling và retention

Ít traces trả về không nhất thiết query nhẹ hay ứng dụng không có request. Sampling và retention ảnh hưởng tính đại diện.

### 23.3. Cross-signal workflow

Để tính workload đúng, tách:

- Dashboard Prometheus targets;
- Loki panels được chạy ngay;
- Tempo panels được chạy ngay;
- Queries phát sinh khi điều tra sâu;
- Variable metadata discovery.

## 24. Transformations, expressions, batching và cache

### 24.1. Transformations

Join by field, Reduce, Organize fields và Group by thường xử lý data frames đã lấy về. Chúng thường không tự phát thêm PromQL targets nhưng có thể tiêu CPU/RAM phía client hoặc server.

### 24.2. Server-side expressions

Expressions có thể thực thi math/reduce/resample mà không có backend Prometheus call tương ứng. Inventory nên có cột riêng cho expression nodes.

### 24.3. Batching

Một HTTP request /api/ds/query có thể chứa nhiều targets. Vì vậy đếm từ browser Network cần đọc payload, không chỉ số hàng request.

### 24.4. Query caching

Cache của Grafana/backend có thể giảm backend work khi hit, nhưng không mặc định giảm số lượt logic hoặc số requests từ browser. Hit/miss/TTL/tenant behavior phải được xác minh.

### 24.5. Retry

Nếu query lỗi và plugin/browser retry, số attempts thực có thể lớn hơn baseline logical count. Tách retry count để đánh giá lỗi, không gộp vào số instance chuẩn.

### 24.6. Không giả định dedup giữa panels

Hai panels trùng query không nhất thiết chia sẻ một result. Chỉ giảm số backend operations nếu cache/dedup thật có bằng chứng.

## 25. Đo bằng Query Inspector và Network

### 25.1. Query Inspector

Trong panel menu/editor, đường vào Query Inspector có thể khác theo version. Ghi:

- Datasource type/UID;
- Executed targets/refIds;
- Query expression;
- Time range, step và interval;
- Request payload;
- Response timing;
- Number of series/data points nếu UI cung cấp;
- Query errors;
- Transformations nếu cần.

### 25.2. Browser Network

Dùng Developer Tools với một browser session lab. Lọc các data query endpoints và phân loại:

- Panel requests;
- Variable option requests;
- Annotation requests;
- Dashboard metadata;
- Plugin assets;
- Retries;
- Other API calls.

Không suy từ tổng Network requests rằng có chừng đó PromQL executions.

### 25.3. Backend telemetry

Nếu có quyền, đo query duration, timeout, active requests, scanned samples/bytes hoặc truy vấn chậm bằng công cụ của từng backend. Mỗi sản phẩm/version có tên metric và API khác nhau.

### 25.4. Trình tự thử nghiệm

~~~text
T0: Reset/ghi browser state
T1: Mở dashboard, chờ data ổn định
T2: Đếm initial load
T3: Chờ một auto-refresh tick
T4: Đếm panel, variable, annotation requests
T5: Đổi service hoặc environment
T6: Đếm variable cascade và panel refresh
T7: Mở một collapsed row hoặc tab
T8: Đếm các queries phát sinh thêm
~~~

### 25.5. Chốt bối cảnh phép đo

Ghi Grafana version, dashboard UID, time range, refresh interval, variables, browser state, caching, datasource versions, sample count, và số sessions. Nếu thiếu bối cảnh, các con số khó so trước/sau.

## 26. Bảng ngân sách mẫu hoàn chỉnh

| Hạng mục | Công thức | Số lượt logic |
|---|---|---:|
| Fixed panels | 1+2+1+2 | 6 |
| Repeated service panel | 5×2 | 10 |
| Repeated region rows | 3×(1+2) | 9 |
| **Panel subtotal** | 6+10+9 | **25** |
| Query variables on load | 3×1 | 3 |
| Annotation queries on load | 2×1 | 2 |
| **Initial load** | 25+3+2 | **30** |
| Panel targets/tick | Theo 25 active | 25 |
| Annotations/tick | Giả định 2 | 2 |
| Variables/tick | Giả định 0 | 0 |
| **Refresh tick** | 25+2 | **27** |
| Ticks/phút | 60/15 | 4 |
| **Một Viewer/phút** | 27×4 | **108** |
| **Ba Viewers/phút** | 108×3 | **324** |

Mọi giả định có thể được thay bằng số đo. Không coi đây là benchmark Grafana hoặc giới hạn an toàn áp dụng chung.

### 26.1. Lập thêm cột peak All

Nếu service=All tăng từ 5 lên 50 instances, phần service repeat từ 10 tăng lên 100. Panel subtotal mới:

\[
6+100+9=115
\]

Không thay đổi cấu trúc khác, mức panel load tăng rất mạnh chỉ do variable lựa chọn.

### 26.2. Ước lượng theo khoảng

Nếu variable values và lazy rendering không cố định, báo một khoảng:

~~~text
Typical  : 20–30 logical executions/load
Peak All : 60–130 logical executions/load
Observed : đo theo các scenario và phiên bản
~~~

Đây là ví dụ trình bày, không phải kết quả đo thật.

## 27. Tối ưu trước tiên từ cấu trúc dashboard

### 27.1. Giảm repeated instances mặc định

Không đặt All mặc định nếu sẽ dựng rất nhiều panel instances. Cho phép người trực chọn một service/region trước khi mở detail.

### 27.2. Tách overview và drill-down

Overview nên trả lời: RPS, error ratio, p95, top dependencies và trạng thái dữ liệu. Logs/traces chi tiết có thể mở qua data link khi cần, thay vì query ở mọi tick.

### 27.3. Giảm query variable không cần thiết

Danh sách cố định có thể dùng Custom/Constant; dynamic options cần query nhưng nên có Refresh mode và scope hợp lý.

### 27.4. Tăng refresh interval có căn cứ

Dashboard đang quan sát dịch vụ có scrape interval 30 giây thường không cần tự refresh 5 giây chỉ vì nhìn “real-time”. Chọn khoảng theo SLO, ingestion delay và nhu cầu người trực.

### 27.5. Giữ khả năng tìm service nóng

Một panel Top N hoặc Table overview có thể giúp chọn service trước khi mở detail, nhưng không được làm mất tổng traffic, error severity hoặc dữ liệu còn lại nếu điều đó ảnh hưởng quyết định.

### 27.6. Giảm series và output points

Scope labels theo environment/service; chọn step hợp lý; giảm cardinality không cần thiết; tổng hợp ở backend khi đúng semantics.

### 27.7. Đánh giá recording rules/caching

Sử dụng khi workload lặp lại, tốn CPU và đủ lợi ích; tính cả rule evaluation, storage, stale risk và tenant isolation.

### 27.8. Đo lại sau mỗi thay đổi

Không gộp nhiều tối ưu cùng lúc rồi chỉ nhìn dashboard có vẻ nhanh hơn. Dùng cùng time range/variable selections, so các lớp logic/transport/backend và data correctness.

## 28. Những tối ưu sai làm mất tính chính xác

| Tối ưu sai | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ giữ một query sum toàn hệ thống | Mất service/region scope | Overview + drill-down |
| Avg p95 từng pod | Percentile sai | Aggregate histogram buckets |
| Tăng step quá lớn | Che latency spikes | Resolution theo câu hỏi |
| Bỏ environment filter | Query sai tenant và tốn cost | Scope chặt |
| Query All mặc định | Repeated instances bùng nổ | Chọn một giá trị |
| Cache vô hạn | Hiển thị dữ liệu stale | TTL/freshness |
| Zero-fill No data | Che lỗi scrape | Unknown/Error state |
| Tắt annotations | Mất mốc deployment | Giữ marker quan trọng |
| Dồn mọi dữ liệu vào một Table | Browser transformation nặng | Giới hạn rows/fields |
| Bỏ query variables bắt buộc | Filter stale | Refresh đúng nhu cầu |
| Loại logs/traces links | Mất khả năng điều tra | Lazy drill-down |
| Chỉ giảm panels | Có thể giữ query scan rộng | Đo backend cost |

## 29. Case study: chọn All gây bão hòa dashboard

### 29.1. Hiện tượng

Dashboard Application Health hoạt động bình thường khi service=checkout, nhưng khi on-call chọn All, Grafana trở nên chậm và một số panels timeout. Đồng thời có nhiều người mở cùng dashboard.

### 29.2. Các dữ kiện giả định

- 60 service values;
- Một repeated panel 2 targets;
- Ba region rows, mỗi row chứa hai panels Q=1 và Q=2;
- Fixed panels có 8 targets;
- 2 annotation queries;
- Refresh 10 giây;
- 3 người xem.

### 29.3. Ước lượng

\[
L_p=8+60\times2+3\times(1+2)=137
\]

Với annotations/tick = 2, variables/tick = 0:

\[
N_{\text{tick}}=137+2=139
\]

Sáu ticks/phút:

\[
139\times6=834
\]

Ba sessions:

\[
3\times834=2502
\]

Mô hình cho khoảng **2.502 lượt logic/phút**, chưa tính initial loads, variable cascades, retries hoặc backend fan-out.

### 29.4. Không kết luận từ số học một mình

Nếu một số rows collapsed hoặc không được render, count thực có thể thấp hơn. Caching có thể giảm backend scan; Loki panels lớn vẫn có thể gây tải cao với count thấp. Phải đo.

### 29.5. Biện pháp

1. Đổi default service sang một value cụ thể.
2. Giữ overview tổng hợp theo service.
3. Dời repeated detail sang dashboard riêng.
4. Thay logs panels nặng bằng links tới Explore.
5. Tăng refresh interval có căn cứ.
6. Kiểm tra query filters, step và histogram.
7. Đo p95 query duration, response size, browser load.
8. Giữ data links và role permissions.

### 29.6. Tiêu chí nghiệm thu

Không đánh dấu thành công chỉ vì ít panel hơn. Cần cả dữ liệu RPS/5xx/p95 đúng, query errors giảm, Viewer mở được và backend không vượt budget.

## 30. Lab: tự đo query budget trong Grafana

### 30.1. Điều kiện

- Grafana lab có dashboard được phép chỉnh sửa;
- Prometheus hoặc datasource tương thích có metric lab;
- Có Query Inspector và browser Network theo policy;
- Có tối thiểu một variable Query và một repeated panel;
- Không tải thử production;
- Có thể làm thêm Loki/Tempo nếu có nguồn thật.

### 30.2. Bước A — Ghi baseline

| Trường | Giá trị |
|---|---|
| Grafana version | Build thật |
| Dashboard UID | UID lab |
| Datasource UID | Prometheus lab |
| Time range | Absolute 1 giờ |
| Refresh | Off |
| Variable selections | service=checkout |
| Sessions | 1 |
| Cache state | Ghi rõ hoặc Unknown |
| Plugins | Versions thực |

### 30.3. Bước B — Ba fixed panels

Tạo Request rate (1 target), Error ratio (2 targets) và p95 (1 target). Nếu metric không có, thay bằng metric lab đúng schema và ghi lý do.

~~~promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    status_code=~"5.."
  }[5m])
)
~~~

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{environment="lab"}[5m])
  )
)
~~~

### 30.4. Bước C — Tạo variables

Tạo environment (Custom hoặc Query), service (Query), region nếu label có thật. Ghi query option, dependencies và Refresh modes.

### 30.5. Bước D — Repeated panel

Tạo panel có hai targets lặp theo service. Chọn 1, 3, 5 services và so với công thức 2, 6, 10 logical executions nếu mọi instance được query.

### 30.6. Bước E — Repeated row

Tạo row hai panels mỗi panel một target, lặp theo hai regions:

\[
2\times(1+1)=4
\]

Thử trạng thái row mở và collapsed. Đo request behavior thay vì giả định.

### 30.7. Bước F — Initial load

Cộng fixed targets (4), repeated service (10 khi chọn 5), repeated region (4), variable queries thực và annotations thực. Lập bảng theo từng nguồn.

### 30.8. Bước G — Query Inspector

Cho mỗi panel, lưu target refIds, query, datasource, time range, step, response duration, số series/points và lỗi.

### 30.9. Bước H — Browser Network

Mở dashboard sạch trong một session. Đếm và phân loại data query requests, variable requests, annotation requests, dashboard metadata. Đọc payload để phát hiện batching.

### 30.10. Bước I — Auto-refresh

Chọn 30 giây hoặc khoảng an toàn trong lab. Quan sát ít nhất vài ticks; ghi panel/variable/annotation requests cho mỗi tick.

### 30.11. Bước J — Biến cha

Thay environment hoặc service. Ghi số variable queries cascade, repeated instances mới và panel requests mới.

### 30.12. Bước K — Tối ưu

Thực hiện ít nhất hai cải tiến:

- Bỏ All làm default của repeat;
- Giảm repeat instances;
- Thay một panel detail bằng link;
- Đổi variable tĩnh sang Custom;
- Chỉnh refresh interval;
- Scope query theo service/region;
- Giảm output series/points hợp lý.

### 30.13. Bước L — So trước/sau

| KPI | Baseline | Sau tối ưu | Bằng chứng |
|---|---|---|---|
| Panel instances | | | UI |
| Executable targets/load | | | Inventory |
| Variable queries/load | | | Network |
| Logical targets/tick | | | Inspector |
| HTTP requests/tick | | | Network |
| Query duration p95 | | | Backend/UI |
| Returned series/points | | | Inspector |
| Dashboard ready time | | | Browser |
| Correctness | | | RPS/errors/p95 |
| Viewer access | | | RBAC test |

### 30.14. Bước M — Viết kết luận

Nêu assumptions, forecast, actual measured counts, lý do chênh lệch, hiệu năng trước/sau, rủi ro còn lại và rollback path.

## 31. Ma trận nghiệm thu

| ID | Điều kiện | PASS khi |
|---|---|---|
| P-01 | Panel inventory | Đủ panel definitions |
| P-02 | Query targets | Đúng executable targets |
| P-03 | Repeated panel | Đúng instances theo selection |
| P-04 | Repeated row | Có kiểm tra collapsed behavior |
| P-05 | Nested repeat | Không nhân sai nhánh độc lập |
| P-06 | Query variables | Refresh modes được ghi |
| P-07 | Cascading variables | Đo ảnh hưởng đổi cha |
| P-08 | Annotations | Tính khi thực sự query |
| P-09 | Initial load | Có N ban đầu |
| P-10 | Auto-refresh | Có N/tick đo thực |
| P-11 | Time range change | Quan sát requests |
| P-12 | Multi-value/All | Có kịch bản peak |
| P-13 | Logical vs HTTP | Không đánh đồng |
| P-14 | Backend cost | Có duration/size |
| P-15 | Prometheus | Grouping/step/cardinality đúng |
| P-16 | Loki | Không scan rộng ngoài ý |
| P-17 | Tempo | Tính khi query kích hoạt |
| P-18 | Transformations | Tách CPU và DS queries |
| P-19 | Cache/retry | Có ghi assumptions |
| P-20 | Multi-user | Có kịch bản U |
| P-21 | Correctness | SLO/error/latency đúng |
| P-22 | Freshness | No data/stale khác zero |
| P-23 | RBAC | Đúng Viewer và tenant |
| P-24 | Budget | Có ngưỡng do nhóm duyệt |
| P-25 | Rollback | Có source revision và phương án |

Kết quả PASS/FAIL/BLOCKED/NOT APPLICABLE cần bằng chứng, không chỉ công thức trên giấy.

## 32. Sai lầm thường gặp

| Sai lầm | Vấn đề | Sửa đúng |
|---|---|---|
| Số panels = số queries | Nhiều targets/repeat | I×Q |
| 1 target = 1 HTTP | Batching/fan-out | Xem payload |
| Repeated row chỉ tính một lần | Instances nhân theo values | Tính từng row |
| Hai repeat độc lập luôn nhân | Sai cấu trúc | Vẽ graph lặp |
| Nested repeat luôn cộng | Có thể sinh tích instances | Đếm actual instances |
| All chỉ là filter | Có thể mở hàng chục panels | Peak scenario |
| Variable chỉ query một lần | Có refresh/cascade | Đo từng event |
| Every auto tick refresh all variables | Không universal | Đo version thật |
| Collapsed row luôn không query | Không universal | Quan sát |
| Link tới Tempo luôn query ngay | Chưa click chưa chắc query | Đếm theo event |
| Query count nhỏ = backend rẻ | Có thể scan nhiều series/logs | Đo duration/bytes |
| Transformations luôn là datasource query | Xử lý data frames | Tách lớp |
| Cache hit xóa logical count | Có thể chỉ giảm backend work | Báo ba số |
| Chỉ đo một user | Incident nhiều sessions | Nhân U và stress test |
| Tăng step quá lớn | Che spikes | Giữ resolution |
| Avg p95 từng pod | Percentile sai | Histogram |
| Zero-fill No data | Che telemetry failure | Freshness |
| Bỏ data links để giảm tải | Mất khả năng điều tra | Lazy drill-down |

## 33. Bài tập tự đánh giá

### Bài A — Panel thường

Sáu panels, mỗi panel hai executable targets, không có repeat: dự báo bao nhiêu lượt? Nếu một target bị hide, vì sao chưa thể trừ ngay một lượt?

### Bài B — Repeated panels

Một panel Q=3 lặp theo 8 services. Tính lượt logic. Nếu All chọn 40 services, tải theo công thức tăng mấy lần?

### Bài C — Repeated rows

Hai regions, mỗi row có bốn panels với Q lần lượt 1, 2, 2, 1. Tính nếu tất cả row instances được query.

### Bài D — Repeat độc lập và lồng nhau

Nhánh service 4×2 và nhánh region 3×2 độc lập khác gì nested 4×3×2? Tính hai trường hợp.

### Bài E — Query variables

environment → cluster → namespace → service. Đổi environment ảnh hưởng những queries nào? Vì sao không nhất thiết đúng ba HTTP requests?

### Bài F — Auto-refresh

N/tick=40, T=20 giây. Tính logic/phút/session và cho năm người xem.

### Bài G — Mười phút

Initial load 32, N/tick=25, có đúng 40 ticks trong 10 phút.

**Đáp án:** 32 + 40×25 = 1.032 lượt logic/session.

### Bài H — Batch

Targets A và B gửi chung một HTTP request. Phân biệt số targets, browser requests và backend operations.

### Bài I — Series

Một target sum by(service) trả 500 series. Có thể tốn hơn 10 targets nhỏ không? Nêu ba phép đo cần có.

### Bài J — Loki

Một dashboard có 20 repeated Logs panels, mỗi panel quét 24 giờ. Làm sao giảm tải mà vẫn điều tra được logs?

### Bài K — Tempo

Dashboard có data link đến trace detail nhưng chưa click. Có nên tính trace search vào mỗi auto-refresh tick?

### Bài L — Annotations

Vì sao chỉ đếm panels có thể thiếu workload từ deployment markers?

### Bài M — Row collapsed

Vì sao phải đo ở Grafana thực trước khi tuyên bố row collapsed tiết kiệm mọi target bên trong?

### Bài N — Query Inspector

Ghi ít nhất sáu thông số từ Query Inspector/Network để hỗ trợ benchmark.

### Bài O — Cache

Backend scan work giảm nhưng browser request count giữ nguyên sau cache. Đây có thể là tối ưu thành công không? Giải thích.

### Bài P — Incident

Bình thường U=2 và T=60s. Khi incident U=25 và T=10s, giữ nguyên N/tick. Tốc độ logic workload tăng bao nhiêu?

**Đáp án:** (25/2)×(60/10)=75 lần theo mô hình trước cache/throttling.

## 34. Checklist trước khi công bố

- [ ] Có dashboard UID, owner và câu hỏi vận hành.
- [ ] Đã liệt kê panels và executable targets.
- [ ] Đã xác định targets ẩn, disabled, expressions.
- [ ] Đã đếm repeated panel instances.
- [ ] Đã đếm repeated row instances.
- [ ] Đã kiểm tra nhánh repeat cộng hay nhân.
- [ ] Đã kiểm tra collapsed/lazy rendering.
- [ ] Đã ghi Query variable refresh modes.
- [ ] Đã ghi variable dependencies.
- [ ] Đã test multi-value và All.
- [ ] Đã ghi annotation requests khi kích hoạt.
- [ ] Đã tách initial load, refresh tick, time range/variable changes.
- [ ] Đã tính N/load và N/tick.
- [ ] Đã tính N/phút và kịch bản nhiều viewers.
- [ ] Không đồng nhất logical count với HTTP requests.
- [ ] Đã kiểm tra request batching/retries/cache.
- [ ] Đã đo backend query duration/size nếu có quyền.
- [ ] Đã kiểm tra Prometheus rate window, step và cardinality.
- [ ] Đã kiểm tra Loki scan scope.
- [ ] Đã phân biệt Tempo search và trace link chưa click.
- [ ] Đã kiểm tra transformations/expressions.
- [ ] Đã xác minh error ratio/p95 semantics.
- [ ] Đã phân biệt No data/stale/zero.
- [ ] Đã kiểm tra Viewer RBAC và datasource/tenant.
- [ ] Có performance budget theo SLO và hạ tầng.
- [ ] Có peak All và incident surge scenarios.
- [ ] Đã đo trước và sau tối ưu theo cùng bối cảnh.
- [ ] Giữ links sang Loki/Tempo để điều tra khi cần.
- [ ] Có source revision và rollback.
- [ ] Đã thử lại sau thay Grafana/datasource/backend version.

## 35. Ghi nhớ

**Số panel không phải số lượt truy vấn.** Bắt đầu bằng số panel instances thật sự được render, nhân số executable targets tương ứng, sau đó cộng các Query variables, annotation queries và nguồn khác chỉ khi chúng chạy ở sự kiện đang đo. Công thức sơ bộ:

\[
N_e\approx\sum_i I_{i,e}Q_{i,e}+V_e+A_e+O_e
\]

Khi có auto-refresh, nhân lượt/tick với số ticks trong khoảng thời gian; khi có nhiều sessions, đưa U vào kịch bản tải. Nhưng số lượt logic, browser HTTP requests và backend processing là **ba đại lượng khác nhau**. Một query Prometheus quét nhiều series hoặc LogQL scan rộng có thể tốn hơn rất nhiều queries nhỏ.

Cách làm thực tiễn là **kiểm kê → ước lượng → đo Query Inspector/Network/backend → tối ưu → kiểm chứng lại**. Giảm repeats không cần thiết, tránh All mặc định, chọn đúng variable refresh modes, time range/step và giữ drill-down có chủ đích. Dashboard chỉ thực sự có hiệu năng tốt khi nó vẫn cung cấp dữ liệu đúng, kịp thời và hữu ích cho quyết định xử lý sự cố.
