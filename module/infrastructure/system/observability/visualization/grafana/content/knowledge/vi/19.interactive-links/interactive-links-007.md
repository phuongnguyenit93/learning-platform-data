# Lọc các panel bằng thao tác chọn dữ liệu theo khả năng được hỗ trợ

> **Chương:** Liên kết tương tác  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Khi thấy `checkout` trong bảng tổng quan hoặc một cột biểu đồ báo lỗi, người trực ca muốn **chọn ngay giá trị đó** để các panel liên quan tập trung vào checkout, thay vì tự mở từng query và thêm bộ lọc. Grafana có thể hỗ trợ hành vi này qua **cross-filtering**: nhấp một giá trị hoặc series trong visualization được hỗ trợ để thêm điều kiện lọc cho dashboard. Nhưng **không phải mọi panel, mọi data source hay mọi phiên bản** đều tự hỗ trợ; hành vi của bộ lọc tương tác cũng khác với lọc một bảng cục bộ và với điều hướng bằng data link.

Bài này giúp người học phân biệt các hình thức tương tác, cấu hình **Filter and Group by / Ad hoc filters**, bật **Filter from values** trên field phù hợp, thực hành với **Table**, **Bar chart** và **Time series** khi đủ điều kiện, xử lý các visualization cần Group by, dùng **Dashboard data source** trong giới hạn được hỗ trợ, và thiết kế **panel-to-panel filtering** bằng data link khi muốn điều khiển biến dashboard.

**Sau bài học, người học có thể:** giải thích phạm vi tác động của từng kiểu lọc; xác minh data source và visualization có hỗ trợ không; tạo bộ lọc dashboard theo nhãn; bật khả năng chọn giá trị trên panel; nhận ra vì sao một panel khác chuyển thành No data; bảo toàn environment, service và time range khi click; kiểm tra tác động tới Prometheus/Loki/Tempo, hiệu năng và quyền truy cập; thiết kế phương án thay thế khi cross-filtering không hoạt động.

## 1. Phân biệt bốn thao tác trông giống nhau

Chữ **filter** xuất hiện ở nhiều nơi trong Grafana. Trước khi cấu hình, phải biết thao tác dự kiến **làm đổi cái gì**.

| Cơ chế | Người dùng thao tác | Phạm vi tác động | Có đổi query nguồn của panel khác? |
|---|---|---|---|
| **Table column filter** | Bấm biểu tượng phễu ở tiêu đề cột, chọn giá trị | **Chính bảng đó** | **Không mặc định**; đây là lọc cột cục bộ |
| **Cross-filtering / Filter from values** | Chọn giá trị ở ô Table, cột Bar chart hoặc series được hỗ trợ; chọn Filter in/out | **Các panel dùng cùng data source và hỗ trợ dashboard filters** | Có thể; dashboard filter được áp vào các query liên quan |
| **Dashboard variable** | Đổi `environment`, `cluster`, `service` ở control | **Những panel/query/link tham chiếu biến** | Có nếu query dùng biến |
| **Data link về chính dashboard** | Nhấp giá trị và mở URL có `var-service=...` | **Trạng thái biến dashboard trong URL đích** | Có nếu panel đích dùng biến tương ứng |
| **Filter data by values transformation** | Người thiết kế đặt điều kiện trong panel editor | **Dữ liệu đã trả về của một panel** | **Không**; không phải bộ điều khiển tương tác dashboard |

**Điểm cốt lõi:** Table column filter không tự khiến Time series bên cạnh chỉ hiển thị checkout. Cross-filtering cần **dashboard-level filter**, một field đã được bật khả năng lọc và data source phù hợp. Data link không nhất thiết tạo dashboard filter: nó có thể chỉ cập nhật biến hoặc điều hướng tới dashboard/Explore khác.

~~~mermaid
flowchart TD
    U["Người xem chọn service = checkout"] --> D{"Chọn cơ chế nào?"}
    D -->|"Column filter"| L["Chỉ Table hiện hàng checkout"]
    D -->|"Cross-filtering"| X["Dashboard Filter: service = checkout"]
    X --> P["Các panel cùng data source, cùng nhãn phù hợp"]
    D -->|"Data link"| V["URL với var-service = checkout"]
    V --> Q["Panel có query tham chiếu biến service"]
    D -->|"Transformation"| T["Điều kiện cố định trong một pipeline panel"]
~~~

**Ví dụ vận hành:** Bảng `Top failing services` hiện `checkout`, `payment` và `inventory`. Nếu mong muốn Time series errors, latency và Logs panel lập tức tập trung vào checkout, người thiết kế phải lựa chọn **cross-filter** hoặc **biến được điều khiển qua data link**, thay vì chỉ bật Column filter của bảng.

## 2. Thuật ngữ và khác biệt theo phiên bản Grafana

Tên gọi trong UI thay đổi theo phiên bản:

- **Ad hoc filters:** tên thường thấy ở Grafana cũ; tạo cặp `key / operator / value` để filter các query dùng data source được hỗ trợ mà không phải thêm thủ công biến vào mỗi query.
- **Filters:** tên hiển thị mới trong các bản Grafana gần đây.
- **Filter and Group by:** trải nghiệm mở rộng tính năng lọc và thêm khả năng chọn chiều Group by, đặc biệt cho **Prometheus và Loki**. Tài liệu Grafana 13.1 dùng tên này và lưu ý schema dashboard vẫn có thể dùng loại `"kind": "AdhocVariable"`.
- **Cross-filtering:** thao tác *trong một visualization*, từ dữ liệu đang nhìn thấy, để thêm hoặc loại trừ một bộ lọc dashboard.
- **Filter from values / Filterable:** cấu hình cho phép người xem chọn giá trị từ một field. Một số UI đặt tên `Filter from values`; tài liệu/override JSON dùng property `filterable`.

**Giới hạn phiên bản:** Việc có Filter and Group by, nhóm điều khiển trong panel, hoặc lựa chọn Filter from values tùy Grafana Cloud/self-managed, version, feature flags và plugin. Ví dụ tính năng Filter and Group by có giai đoạn public preview trong Grafana 13.0 và được mô tả trong tài liệu 13.1. **Không kết luận mọi Grafana 10–12 có đúng UI này.** Trong hệ lab, ghi lại phiên bản thực và tìm tên điều khiển tương đương.

### Bộ lọc dashboard không giống một biến String thông thường

| Query variable `service` | Filter and Group by / Ad hoc filters |
|---|---|
| Người thiết kế khai báo tên biến và query có thể chứa `${service:regex}` | Người xem chọn **key, operator, value** dựa trên labels/dimensions được nguồn hỗ trợ |
| Thay giá trị cập nhật **những query tham chiếu biến** | Bộ lọc được thêm tự động vào các query **của data source đích được hỗ trợ** |
| Phù hợp điều hướng Environment → Cluster → Service | Phù hợp điều tra nhanh theo nhiều nhãn mới: service, route, status, namespace... |
| Có thể truyền qua URL `var-service=checkout` | Có thể truyền bằng cú pháp URL riêng cho filter variable |
| Không có mặc định chức năng “click một điểm để đổi biến” | Khi cấu hình cross-filtering, điểm/ô được chọn có thể thêm bộ lọc ngay |

Tài liệu hỗ trợ dashboard filters cho **Prometheus, Loki, InfluxDB, Elasticsearch, OpenSearch**, và một trường hợp đặc biệt là **Dashboard data source**. **Group by** trong Filter and Group by được tài liệu hiện hành nêu rõ cho **Prometheus và Loki**. Không mặc định Tempo TraceQL hoặc một plugin bất kỳ đều có cùng khả năng.

## 3. Điều kiện cần trước khi bật cross-filtering

Một nút lọc hiển thị trên ô giá trị không chỉ phụ thuộc loại panel; cần đủ **bốn điều kiện**:

1. **Data source** hỗ trợ dashboard filter hoặc có cơ chế tương đương được cấu hình đúng.
2. Dashboard có **Filter and Group by / Ad hoc filter control** gắn với data source cần lọc.
3. Visualization nằm trong **nhóm hỗ trợ cross-filtering**; với một số loại phải bật **Group by**.
4. Field dùng để chọn giá trị đã được bật **Standard options → Filter from values** hoặc cung cấp metadata `filterable` đúng cách qua data frame.

Ngoài ra, **nhãn hoặc field dùng làm khóa** phải có nghĩa với các panel nhận filter. Khi một panel có field `service` nhưng panel khác chỉ dùng `job`, thêm filter `service=checkout` có thể trả No data nếu nguồn đó không có nhãn `service`.

### Kiểm tra mô hình nhãn trước

Giả sử Prometheus có series:

~~~text
http_requests_total{
  environment="staging",
  service="checkout",
  cluster="stg-a",
  status="200"
}
~~~

Đây là **metric minh họa**, không phải metric được Grafana tự tạo. Mỗi panel chịu tác động filter cần có khả năng gắn đúng `service` với dữ liệu của nó, kể cả khi query đã aggregation.

Kiểm tra trong **Explore → Prometheus**, ví dụ:

~~~promql
sum by (environment, cluster, service) (
  rate(http_requests_total{environment="staging"}[$__rate_interval])
)
~~~

Nếu query gốc làm mất nhãn service bằng `sum(...)` không group by, cần hiểu **nhãn có còn được giữ trong kết quả để click hay không**. Với Time series, tính năng **Group by** giúp tách theo dimension khi phù hợp. Không bịa thêm nhãn service ở frontend để tạo một bộ lọc tưởng như có thật.

## 4. Những visualization nào hỗ trợ?

Theo tài liệu **Filter and Group by → Cross-filtering** hiện hành, các loại visualization được nêu gồm:

| Visualization | Cross-filtering? | Cần Group by? | Tình huống phù hợp |
|---|---|---|---|
| **Table** | Có, khi field filterable và source hỗ trợ | **Không** | Nhấp một ô `service=checkout` |
| **Bar chart** | Có, khi field trục X filterable | **Không** | Nhấp cột service/route |
| **Time series** | Có, khi điều kiện được đáp ứng | **Có** | Chọn một series sau khi đã group theo nhãn |
| **Histogram** | Có theo điều kiện hỗ trợ | **Có** | Chọn nhóm phân bố khi data/model tương thích |
| **State timeline** | Có theo điều kiện hỗ trợ | **Có** | Lọc theo thực thể/trạng thái được phân nhóm |
| **Status history** | Có theo điều kiện hỗ trợ | **Có** | Lọc theo trạng thái hoặc dimension |
| **Stat, Gauge, Node graph, Canvas, Geomap...** | **Không nằm trong danh sách hỗ trợ nêu trên** | Không suy diễn | Dùng dashboard variables/data links nếu khả dụng |

**Cảnh báo:** Danh sách hỗ trợ phản ánh tài liệu Grafana mới, không đảm bảo cùng tính năng trên mọi phiên bản và mọi plugin. Dù visualization có tên trong bảng, vẫn phải thử với **data source, data frame và field cụ thể**. Việc panel hỗ trợ **Data links** không chứng minh panel cũng hỗ trợ **cross-filtering**.

### Với Time series, Histogram và State timeline

Các loại này yêu cầu Group by theo bảng tài liệu. Trước tiên phải có **dimension để chia dữ liệu thành các nhóm nhận diện được**; sau đó người dùng mới có thể chọn series/giá trị có nhãn tương ứng để thêm filter.

### Với Table và Bar chart

Không bắt buộc dùng Group by của dashboard control, nhưng phải chỉ rõ **field nào có thể lọc**. Một Bar chart có trục X theo service phù hợp hơn biểu đồ có trục X là một số vô danh. Một ô Table chứa `duration_ms=950` có thể được chọn lọc nếu field được đánh dấu, nhưng filter theo giá trị 950 ms không chắc có ích với các query khác.

## 5. Tạo Filter and Group by / Ad hoc filter control

Trong Grafana có tính năng mới:

1. Mở dashboard lab, chọn **Edit**.
2. Chọn **Add new element → Filter and Group by** (hoặc tìm **Ad hoc filters / Filters** trong giao diện phiên bản cũ).
3. Đặt **Name**, ví dụ `incident_filters`, và label hiển thị rõ như **Incident filters**.
4. Chọn **Data source** đang có các panel cần điều khiển, ví dụ Prometheus staging.
5. Nếu dùng Prometheus/Loki và có UI **Enable group by**, bật khi muốn thử Time series hoặc những visualization cần Group by.
6. Nếu cần, giới hạn **Static key dimensions** hoặc dùng danh sách key được kiểm chứng thay vì mở tất cả nhãn không liên quan.
7. Có thể đặt **Default filters** như `environment=staging` khi phạm vi dashboard lab cần bảo đảm rõ ràng.
8. Lưu dashboard và xác nhận control xuất hiện; thử thêm một cặp lọc `service = checkout`.

**Tên và vị trí UI** có thể khác trong các bản trước. Với Grafana đời cũ, thường tạo biến kiểu **Ad hoc filters** trong phần Variables, chọn data source, rồi dùng control để thêm cặp key/operator/value.

### Thế nào là “áp dụng dashboard-wide”?

Control này tự đưa điều kiện vào những query có **cùng data source đích** và được plugin hỗ trợ. Điều đó **không có nghĩa**:

- Một filter của Prometheus chắc chắn tác động tới mọi panel Loki/Tempo.
- Mọi panel dùng cùng source đều có nhãn đó.
- Nó sửa vĩnh viễn câu query PromQL của panel.
- Lọc một environment trong UI sẽ thực thi quyền phân tách môi trường.

Khi filter `service=checkout`, panel của một metric **không có label service** có thể trở thành **No data**. Đây có thể là hệ quả của filter không tương thích, **không chứng minh service vừa ngừng hoạt động**.

## 6. Bật Filter from values cho một field

Để một ô giá trị hoặc series trở thành điểm bắt đầu của cross-filtering, trong panel editor:

1. Mở panel được hỗ trợ (**Table**, **Bar chart** hoặc một loại khác trong danh sách).
2. Vào **Field overrides → Add field override**.
3. Chọn matcher cho field bạn muốn có thể lọc, ví dụ **Fields with name = service** trong Table.
4. **Add override property → Standard options → Filter from values** (tên UI có thể là **Filterable**).
5. Bật công tắc.
6. Lưu panel/dashboard, mở lại ở chế độ xem.
7. Hover ô `service=checkout` hoặc cột Bar chart và tìm thao tác **Filter on this value / Filter out this value** (hay biểu tượng lọc).

### Ví dụ override JSON có giới hạn

Trong dashboard JSON dạng schema tương thích, property có thể được thể hiện như sau:

~~~json
{
  "matcher": {
    "id": "byName",
    "options": "service"
  },
  "properties": [
    {
      "id": "filterable",
      "value": true
    }
  ]
}
~~~

Đây là **một phần tử minh họa trong `fieldConfig.overrides`**, **không phải dashboard JSON hoàn chỉnh**. Tùy schema/version, phải xuất cấu hình từ chính dashboard đang chạy rồi kiểm tra thay vì dán vào một phiên bản khác bằng phỏng đoán.

### Không nhất thiết bật mọi field

Nên cho phép lọc bằng **labels có ý nghĩa vận hành** như `service`, `environment`, `cluster`, `namespace` hoặc `route` khi các panel có cùng định nghĩa. Cân nhắc tránh:

- `request_id` hoặc `trace_id`: cardinality cao, thường phục vụ **data link tới một request/trace**, không phải filter dashboard-wide.
- `duration_ms` hoặc `p95_seconds`: giá trị số có thể không xuất hiện như label ở panel khác.
- `message`: thông điệp log dài, có thể chứa nội dung nhạy cảm và không có ngữ nghĩa key/value nhất quán.
- `user_id`, `session_id`, token: rủi ro quyền riêng tư và cardinality.

**Nguyên tắc:** Bật filter chỉ cho những fields mà người xem có thể **dự đoán** các panel khác sẽ xử lý thế nào khi có điều kiện mới.

## 7. Thực hành với Table: click một ô để lọc các panel khác

Giả sử dashboard lab có ba panel đều dùng **cùng Prometheus data source** và cùng bộ labels `environment`, `cluster`, `service`.

**Panel A — Service health**, đã có data frame dạng bảng:

| environment | cluster | service | requests_per_second | error_ratio |
|---|---|---|---:|---:|
| staging | stg-a | checkout | 125 | 0.024 |
| staging | stg-a | payment | 68 | 0.004 |
| staging | stg-b | inventory | 40 | 0.000 |

**Panel B — Request traffic:** Time series theo service.  
**Panel C — Error ratio:** Time series theo service.

Các giá trị là **giả lập**, không phải kết quả mặc định từ Prometheus. Table A phải thật sự nhận một **field có tên service** với các giá trị checkout/payment/inventory; nếu đang dùng Prometheus series chỉ có **label service**, cần chọn query format/transformations phù hợp rồi xem **Inspect → Data**.

### Chuỗi thao tác mong đợi

1. Mở `Incident filters` và xác nhận có filter `environment=staging`.
2. Trên **Panel A**, bật `Filter from values` cho field `service`.
3. Di chuột lên ô `service=checkout`, bấm biểu tượng **Filter on this value**.
4. Quan sát control dashboard xuất hiện cặp `service = checkout`.
5. Panel B và C phải truy vấn/phản ánh **checkout** trong phạm vi được hỗ trợ.
6. Bấm **Filter out this value** (hoặc thao tác loại trừ tương ứng) để hiểu khác biệt `service != checkout` khi nguồn hỗ trợ.
7. **Gỡ filter hoặc reset** rồi kiểm tra cả ba service xuất hiện lại.

### Điều gì phải được xác minh?

| Trước click | Sau Filter on checkout | Sau gỡ filter |
|---|---|---|
| Panel A: nhiều service | Panel A: checkout theo khả năng filter/query | Panel A: nhiều service |
| Panel B: nhiều series | Panel B: checkout nếu có label/service phù hợp | Panel B: nhiều series |
| Panel C: nhiều series | Panel C: checkout nếu có label/service phù hợp | Panel C: nhiều series |
| Filter control: environment=staging | Có thêm service=checkout | Chỉ còn điều kiện nền hợp lệ |

Nếu Panel C vẫn hiển thị nhiều service, kiểm tra **có đúng cùng data source instance không**, query có nhãn service thật không, backend plugin có hỗ trợ dashboard filter không, và field được chọn có metadata filterable phù hợp không.

## 8. Column filter của Table: tác động khác hoàn toàn

Trong Table visualization có tùy chọn **Table options → Column filter**. Khi bật, một biểu tượng phễu xuất hiện ở **tiêu đề mỗi cột**. Người xem có thể chọn giá trị hoặc một toán tử để chỉ hiển thị những hàng phù hợp **trong bảng đó**.

### Ví dụ

Table có ba hàng checkout/payment/inventory. Người xem mở phễu ở cột `service` và chỉ chọn `checkout`.

**Kết quả mong đợi:** Table A chỉ còn hàng checkout. **Panel B và C không tự thay đổi**, bởi vì đây là **column filtering cục bộ**, không phải một cặp filter được thêm vào dashboard control.

### Cách phân biệt bằng mắt và bằng bằng chứng

| Dấu hiệu | Column filter | Cross-filtering |
|---|---|---|
| Nơi thao tác | **Biểu tượng phễu cạnh tên cột** | **Ô giá trị/cột biểu đồ/series** có thao tác filter |
| Filter xuất hiện trong dashboard control? | Thường **không** | **Có** |
| Tác động ngoài Table đang chọn? | Không mặc định | Có thể ảnh hưởng panel cùng nguồn |
| Làm đổi server query? | Không mặc định; xử lý phần dữ liệu bảng | Dashboard filter có thể đưa vào query của nguồn hỗ trợ |
| Reset | Xóa filter của cột | Xóa/reset filter trong dashboard control |

Đừng báo cáo rằng dashboard “cross-filtering đã hoạt động” chỉ vì Table đã hiện đúng một hàng sau Column filter. Phải quan sát dashboard control và các panel liên quan.

## 9. Bar chart: lọc bằng cột có giá trị phân loại

Trong **Bar chart**, cross-filtering thường hợp với **trục X là một dimension** như `service` hoặc `route`. Tài liệu Grafana lưu ý thao tác filter có thể xuất hiện khi **x-axis field filterable** và data source hỗ trợ dashboard filters.

Ví dụ dữ liệu:

| service | errors_per_minute |
|---|---:|
| checkout | 42 |
| payment | 11 |
| inventory | 2 |

Sau khi bật Filter from values trên field `service`, người dùng có thể hover và click cột **checkout**, rồi chọn biểu tượng filter. Dashboard có thêm `service=checkout` và các panel cùng nguồn có thể được lọc.

**Không đồng nhất vị trí trục với tên label:** Bar chart từ một query SQL có field `service` nhưng data source không hỗ trợ ad hoc filters có thể không áp dụng cross-filter giống Prometheus. Khi đó dùng **data link** tới dashboard có biến `service`, hoặc chọn phương án Dashboard data source nếu phù hợp.

### Kiểm tra lỗi dễ gặp

- Field trục X tên `service_name` nhưng override bật `service`: không match.
- Dữ liệu đã được Organize/Rename trước khi override: phải xem field name/display name mà matcher đang nhận.
- Bar chart chỉ hiển thị giá trị “42 lỗi” mà không có trường `service` còn lại: không có khóa phân loại để filter.
- Nhấp cột có thể mở **Data link** thay vì filter nếu panel có tương tác khác; kiểm tra menu và cấu hình của chính panel.

## 10. Time series: Filter on series sau khi Group by

Với Time series, tài liệu cross-filtering hiện hành đánh dấu **Requires Group by = yes**. Đây không phải chỉ bật một legend đẹp; người xem cần một **dimension** để tách series và chọn.

### Kịch bản Prometheus

Một query tổng hợp minh họa:

~~~promql
sum(
  rate(
    http_requests_total{
      environment="staging"
    }[$__rate_interval]
  )
)
~~~

Nếu dashboard có **Filter and Group by** gắn Prometheus:

1. Bật **Enable group by** trong dashboard control.
2. Chọn **Group by = service**, miễn nhãn service tồn tại và query tương thích cơ chế group của nguồn.
3. Xác nhận panel xuất hiện những series nhận diện theo service, ví dụ checkout, payment, inventory.
4. Bật **Filter from values / Filterable** cho field/series thích hợp bằng override.
5. Trong Time series, nhấp một series/giá trị theo khả năng UI, chọn **Filter on this value** để thêm `service=checkout`.
6. Quan sát filter xuất hiện trên dashboard control và các panel cùng nguồn phản ánh scope mới.

**Không đảm bảo Group by luôn viết lại mọi PromQL tùy ý.** Chức năng này thường thích hợp với những query dạng aggregation được nguồn hỗ trợ. Nếu query đã loại nhãn ngay tại nguồn hoặc có phép toán phức tạp, cần kiểm tra kết quả thực và Query Inspector.

### Chọn vào một điểm không nhất thiết là chọn thời gian

Cross-filtering từ một series chủ yếu hoạt động theo **nhãn/giá trị được hỗ trợ**. Chọn một điểm lúc 10:20 không mặc nhiên biến dashboard time range thành 10:20 ± 5 phút. Nếu muốn mở khoảng thời gian của một sự kiện, sử dụng **time picker, zoom, data link hoặc URL time variables** được thiết kế rõ.

### Hành vi Group by được chia sẻ

Theo tài liệu Filter and Group by, khi chọn Group by từ một panel, dimension được áp dụng cho các panel dùng **cùng data source** trong phạm vi tương thích. Đây là thay đổi cấp dashboard, không chỉ một series cục bộ. Đừng dùng Group by nếu sẽ làm các panel tổng quan không còn đúng câu hỏi (ví dụ dashboard vốn cần một số tổng RPS duy nhất).

## 11. Histogram, State timeline và Status history: yêu cầu Group by

Những visualization này được liệt kê là hỗ trợ cross-filtering **khi Group by được bật**, nhưng không nên suy rằng **mọi giá trị hiển thị đều trở thành filter key hợp lệ**.

### Histogram

Histogram nhóm các observations số thành bins, ví dụ độ trễ 100–200 ms, 200–300 ms. Một thao tác click lên bin **không tự đồng nghĩa** query Prometheus/Loki có nhãn `latency_bucket=200–300`. Muốn cross-filter có ý nghĩa, data frame, group dimensions và nguồn cần hỗ trợ mapping giữa series và nhãn filter.

Nếu mục tiêu là xem **những request chậm hơn 500 ms**, thường cần lọc rõ ở log/trace/query số phù hợp hoặc một data link đến drilldown, không giả định một click vào cột Histogram tự chuyển thành điều kiện `duration_ms > 500`.

### State timeline và Status history

Những panel này biểu diễn trạng thái theo thời gian. Khi nguồn cung cấp các dimension hợp lệ và bật Group by, người xem có thể lọc theo thực thể/trạng thái trong phạm vi hỗ trợ. Nhưng việc nhấp một đoạn trạng thái `NotReady` không mặc nhiên tạo bộ lọc cho mọi panel Prometheus khác nếu nhãn hoặc khóa tương ứng **không tồn tại**.

**Thử nghiệm bắt buộc:** Chọn một giá trị có nhãn rõ; kiểm tra dashboard filter control ghi **key/operator/value nào**, sau đó mở một panel khác để xem filter có thật sự được áp dụng đúng.

## 12. Dashboard data source: dùng khi nguồn không hỗ trợ filter trực tiếp

Tài liệu Grafana mô tả một phương án cho nguồn **không có hỗ trợ dashboard filters trực tiếp**: sử dụng **Dashboard data source** để một panel mới tham chiếu dữ liệu của một panel nguồn, rồi cho phép filter trên dữ liệu đó.

### Cách cấu hình tổng quát

1. Dashboard đã có **source panel** dùng data source thật (ví dụ một plugin hoặc SQL query) trả dữ liệu hợp lệ.
2. Thêm một panel mới.
3. Trong phần **Data source** của panel mới, chọn **Dashboard**.
4. Chọn **Source panel** là panel muốn tái sử dụng kết quả.
5. Chọn **Data = All Data**, không chỉ annotations, nếu mục tiêu là lọc dữ liệu thông thường.
6. Bật tùy chọn **Filters** của Dashboard data source theo phiên bản.
7. Chọn visualization và cấu hình field filterable nếu cần; xác minh dữ liệu nhận đúng schema.
8. Lưu, thử thao tác filter và xem panel nguồn/panel tham chiếu thay đổi ra sao.

**Giới hạn đáng nhớ:** Nếu dùng nhiều panel nguồn qua Dashboard data source, tài liệu hiện hành lưu ý **chỉ có thể dùng một trong những source panels đó làm nguồn filter tại một thời điểm**. Đừng thiết kế một hệ nhiều panel nguồn rồi mặc định mọi panel đều lọc được đồng thời.

### Nó làm gì và không làm gì?

- Có thể giúp **lọc dữ liệu được tái sử dụng trong các panel tham chiếu** dù data source gốc không hỗ trợ dashboard filter.
- **Không tự thêm khả năng lọc vào backend gốc** hoặc đảm bảo query backend giảm tải.
- **Không tự giải quyết sự khác nhau giữa các nhãn** của nhiều data sources.
- Không phải một quyền truy cập mới; người xem vẫn phải được phép đọc dashboard/data source theo chính sách.

Nếu panel có hàng triệu bản ghi, việc tải tất cả rồi mới filter qua Dashboard data source thường không phải chiến lược hiệu quả; nên lọc tại backend khi có thể.

## 13. Panel-to-panel filtering bằng data link cùng dashboard

Khi không muốn hoặc không thể dùng cross-filtering, Grafana có thể dùng **Data links** để liên kết **về chính dashboard** và đặt một biến bằng giá trị của ô/series được click. Đây là kiểu **panel-to-panel filtering thông qua URL/variable state**, không phải tự động thêm ad hoc filter từ visualization.

### Điều kiện triển khai

1. Dashboard có biến **`service`** kiểu Query/Custom, tên kỹ thuật chính xác.
2. Các panel muốn lọc sử dụng biến đó, ví dụ trong PromQL:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

3. Panel nguồn có field hoặc label **service** để lấy giá trị khi click.
4. Tạo **Data link** trỏ đến cùng dashboard UID, có truyền **current variables** và **time range**.
5. Trong link, đặt **biến service cụ thể** theo giá trị được click, đặt sau phần truyền các biến chung khi dùng Include all variables để giá trị click không bị giá trị cũ ghi đè.

### Ví dụ URL minh họa

Giả sử đây là dashboard URL giả định `/d/LAB123/service-health` và Table có field tên `service`:

~~~text
/d/LAB123/service-health
  ?var-environment=staging
  &var-cluster=stg-a
  &var-service=checkout
  &from=now-30m
  &to=now
~~~

Để xem cấu trúc dễ hơn, URL đã được **ngắt dòng minh họa**; URL thật phải là **một dòng**, giá trị phải được mã hóa phù hợp. Các tham số `var-<name>` là cách Grafana nhận dashboard variables; `from` và `to` điều khiển khoảng thời gian.

Trong **Data link URL editor**, có thể dùng các biến Grafana như:

~~~text
${__all_variables}
${__data.fields["service"]}
${__from}
${__to}
~~~

Ví dụ URL template tự ghép dành cho Table có field `service` trong cùng hàng:

~~~text
/d/LAB123/service-health?${__all_variables}&var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
~~~

**Quan trọng:** `${__all_variables}` có thể chứa `var-service` cũ; theo hướng dẫn panel-to-panel filtering, cần **đặt Include all variables trước giá trị cụ thể** để biến click có thể ghi đè theo hành vi Grafana hỗ trợ. Đây là **template minh họa**: phải thử link đã nội suy ở phiên bản lab, kiểm tra URL encoding và giá trị cuối cùng trong dashboard.

Nếu thay vì Table bạn click Time series có label `service`, có thể cần tham chiếu `${__field.labels.service}` hoặc biến tương ứng với loại data frame. **Đừng sao chép `__data.fields["service"]` cho mọi panel** nếu field không tồn tại; kiểm tra dữ liệu và danh sách link variables trong editor.

### Thời gian không được tự bảo toàn

Một link thiếu `from/to` có thể mở dashboard đích ở time range mặc định, khiến log/traces không còn trùng sự cố. Với data link, có thể dùng `${__url_time_range}` theo cơ chế URL được hỗ trợ, nhưng phải tự tạo dấu `?`/`&` đúng ngữ cảnh; ví dụ trên dùng `${__from}` và `${__to}` để tránh nhập nhằng.

### Kích hoạt “One click” không phải cross-filtering

Một số visualization hỗ trợ **One click data link**. Khi bật, thao tác chọn sẽ điều hướng ngay mà không hiện menu chọn link. Điều này có thể làm người dùng tưởng đã lọc in-place; thực chất **URL được mở** và dashboard load lại với biến mới.

Trong Table, nếu chỉ có một data link, thao tác click có thể mở link trực tiếp; khi có nhiều links, thường xuất hiện menu lựa chọn. Hãy kiểm tra để tương tác **Filter on this value** không bị nhầm với một data link khác.

## 14. Giữ ngữ cảnh qua Prometheus, Loki và Tempo

Trong hệ observability, một dashboard có thể có panels dùng **nhiều data sources**:

| Tín hiệu | Nguồn | Nhãn/thuộc tính thường dùng | Lưu ý tương tác |
|---|---|---|---|
| Metrics | Prometheus | `environment`, `cluster`, `service` | Dashboard filter áp dụng cho các query Prometheus có nhãn phù hợp |
| Logs | Loki | `service` hoặc `service_name`, `cluster` | Có cơ chế filter riêng theo Loki; không mặc định nhận filter Prometheus |
| Traces | Tempo | `resource.service.name`, `trace_id` và attributes | Không mặc định cross-filter bằng Prometheus labels; dùng trace search/data links hỗ trợ |

### Hai cách để liên tín hiệu

**Cách 1 — Có control/filter tương thích tại từng nguồn.** Thiết kế dashboard để Prometheus và Loki có bộ lọc/biến phù hợp theo đúng nhãn của mỗi data source; kiểm tra từng panel. Không kỳ vọng một Filter and Group by control gắn Prometheus sẽ tự lọc Tempo.

**Cách 2 — Dùng dashboard variables hoặc Data links mang cùng ngữ cảnh.** Ví dụ cả PromQL và LogQL đều tham chiếu biến `$service` nhưng có thể cần ánh xạ tên label:

~~~promql
sum by (service) (
  rate(http_requests_total{service=~"${service:regex}"}[$__rate_interval])
)
~~~

~~~logql
{service_name=~"${service:regex}"} |= "timeout"
~~~

Đây là **truy vấn minh họa**. Trong Loki, `service_name` phải là **stream label thật**; nếu giá trị chỉ nằm trong parsed JSON field, cú pháp và chi phí truy vấn sẽ khác. Các selector nên bổ sung environment/cluster khi cần để tránh lọc nhầm service cùng tên ở hai nơi.

### Traces cần khóa tương quan thích hợp

Khi người xem phát hiện checkout chậm và muốn mở request cụ thể, cần **trace ID thực** từ log/exemplar/span link hoặc query TraceQL được hỗ trợ. Việc cross-filter theo `service=checkout` không tạo ra một trace ID. Thêm data link tới Tempo phải tôn trọng sampling, retention và permissions; nếu traces đã hết hạn, link không thể phục hồi dữ liệu.

## 15. Khi chọn giá trị, cần hiểu Filter in và Filter out

Hai hành động khác nhau:

- **Filter on this value:** thêm một điều kiện giữ các đối tượng khớp, ví dụ `service = checkout`.
- **Filter out this value:** thêm điều kiện loại trừ, ví dụ `service != checkout` khi source/operator hỗ trợ.

Nếu đã có `environment=staging` và chọn thêm `service=checkout`, phạm vi thường tương đương **staging AND checkout**. Nếu chọn `service!=checkout`, những service khác trong staging vẫn còn.

### Các vấn đề biên

| Tình huống | Rủi ro | Cách kiểm tra |
|---|---|---|
| Chọn hai filter cùng khóa nhưng mâu thuẫn | Tập kết quả có thể rỗng | Xem filter control và toán tử |
| Filter bằng chuỗi có ký tự đặc biệt | Sai escaping hoặc value không khớp | Quan sát query nội suy/URL thật |
| Metric không có nhãn được filter | No data không có nghĩa service hỏng | So labels gốc trong Explore |
| Filter out một service | Có thể để lại rất nhiều services | Kiểm tra cardinality và số series |
| Đã có bộ lọc environment rồi click production | Dễ mâu thuẫn scope | Giải thích đang ở staging hay production |
| Group by làm thay số series | Người xem tưởng traffic tăng | So total và breakdown theo cùng data |
| Click một giá trị numeric | Không tương đương threshold | Xem key/operator/value được tạo |

**Mọi phép lọc đều làm thay đổi câu hỏi đang được hỏi.** Người dùng cần thấy rõ filter còn hiệu lực và có cách reset trước khi kết luận trạng thái toàn hệ thống.

## 16. No data sau click: lỗi hay kết quả hợp lệ?

Giả sử Panel A có label `service=checkout` nhưng Panel B đang đo CPU của nodes và **không có label service**. Người dùng click checkout, Panel B chuyển thành **No data**.

Ba giả thuyết cần phân biệt:

1. **Dữ liệu thật không còn:** query nguồn vẫn hợp lệ nhưng không có observations trong time range.
2. **Filter không tương thích:** nhãn `service` không tồn tại trong metric của Panel B hoặc bị loại bởi aggregation.
3. **Sai data source/permission:** Panel B dùng nguồn khác hoặc yêu cầu quyền chưa đáp ứng; filter có thể không tác động hoặc query thất bại.

### Quy trình chẩn đoán

1. Ghi lại **filter đang có** trong dashboard control.
2. Mở **Query inspector** của panel No data và xem query/request nếu được cung cấp.
3. Dùng **Explore** chạy query nguồn với cùng time range, sau đó thử thêm/bỏ điều kiện filter để thấy khác biệt.
4. Kiểm tra field/label bị click có đúng **tên kỹ thuật** không, không chỉ tên hiển thị.
5. Xác nhận source instance của các panel có giống nhau không.
6. Xóa filter mới thêm rồi quan sát Panel B có dữ liệu trở lại không.
7. Nếu có lại, thiết kế lại scope hoặc chọn cơ chế điều hướng khác thay vì coi đó là lỗi telemetry.

**Đừng thay No data bằng 0** một cách tự động để bảng “luôn xanh”. Thiếu dữ liệu và giá trị bằng không không đồng nghĩa; đặc biệt khi incident liên quan ngừng thu thập metrics/logs.

## 17. Hiệu năng, cardinality và bảo mật khi lọc tương tác

Cross-filtering hữu ích để điều tra nhưng có thể làm dashboard truy vấn lại nhiều panel; Group by có thể tăng số series. Việc click càng nhiều không đồng nghĩa cách làm càng hiệu quả.

### Các rủi ro hiệu năng

| Rủi ro | Ví dụ | Cách giảm |
|---|---|---|
| Nhiều query refresh theo filter | Dashboard có 30 panel Prometheus | Chọn dashboard overview gọn và drilldown riêng |
| Group by cardinality cao | Tách request theo `user_id`, `path` động hoặc `trace_id` | Chỉ cho phép dimensions hữu ích, có giới hạn |
| Lọc dữ liệu sau khi đã tải | Dashboard data source tái sử dụng bảng rất lớn | Lọc/aggregate tại backend nếu có thể |
| Filter out quá rộng | Loại một service làm lộ hàng nghìn service khác | Giới hạn environment/cluster trước |
| Chọn All hoặc nhiều filters phức tạp | Selector/pattern lớn, nhiều thay đổi context | Xem query inspector, latency và số series |
| Nhiều người click dashboard TV | Refresh nhiều phiên người dùng | Thiết kế quyền và cadence phù hợp |

**Cách đo:** ghi thời gian query, số series, time range, labels và tải backend **trước/sau cùng một thao tác lọc**. Đừng kết luận cross-filtering giảm tải vì hình chỉ còn một đường; nếu dùng Dashboard data source, phép lọc có thể xảy ra sau khi dữ liệu đã được query.

### Phân quyền và dữ liệu nhạy cảm

- **Dashboard filter không phải quyền truy cập.** Người xem có quyền truy vấn data source có thể truy vấn phạm vi khác theo quyền nguồn.
- **Đừng bật Filter from values cho token/user identifier** hoặc thông điệp log chứa thông tin nhạy cảm.
- **Data links và URL** có thể đưa giá trị service, trace ID hay tham số khác vào lịch sử trình duyệt, log truy cập và nội dung được chia sẻ. Chỉ truyền dữ liệu phù hợp.
- Cross-filtering không tự cấp quyền đọc Loki/Tempo; panel/link cần cơ chế truy cập ở Grafana và backend.
- Nếu tổ chức cần tách tenant/environment, thực thi ở **quyền data source/backend**, không chỉ đặt một Default filter.

## 18. Triển khai bằng dashboard JSON/provisioning

Khi dashboard được quản lý qua **Git, API, provisioning hoặc IaC**, thao tác bật Filter from values và thêm Filter and Group by control phải được lưu vào **cấu hình nguồn chính thức**. Sửa trên UI mà không cập nhật nguồn có thể bị ghi đè khi deploy.

### Những cấu hình cần review

| Phần | Kiểm tra |
|---|---|
| **Variables / filters** | Data source UID/instance, type `AdhocVariable` hoặc representation tương thích, default filters, Group by |
| **Field overrides** | Matcher đúng field; `filterable: true` khi version/schema hỗ trợ |
| **Panel queries** | Có nhãn/dimension được filter; không mất environment/cluster |
| **Data links** | Dashboard UID đích, URL/variables/time range, encoding và quyền |
| **Visualizations** | Thuộc danh sách cross-filter supported và yêu cầu Group by đúng |
| **Datasource compatibility** | Prometheus/Loki/nguồn khác có plugin và phiên bản hỗ trợ |

Ví dụ `"kind": "AdhocVariable"` trong schema mới **không có nghĩa giao diện chắc chắn hiển thị nhãn “Ad hoc filters”**: tên UI có thể là Filters hoặc Filter and Group by.

**Không tự chế toàn bộ cấu trúc dashboard JSON** từ một override minh họa. Hãy cấu hình qua UI của phiên bản đích, export, review diff và cập nhật Git/provisioning theo quy trình tổ chức. Sau import, thử click lại để chắc field matcher và control vẫn hoạt động.

## 19. Troubleshooting: lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Không thấy **Filter on this value** | Thiếu filter control, field chưa filterable, visualization/source không hỗ trợ | Kiểm tra bốn điều kiện phần 3 |
| Table lọc một hàng nhưng Time series không đổi | Đang dùng **Column filter** chứ không phải cross-filter | Bật Filter from values, xem dashboard control |
| Bar chart click không có filter | Field trục X chưa filterable hoặc thiếu hỗ trợ source | Override đúng field và kiểm tra plugin |
| Time series chỉ có một tổng, không có series theo service | Chưa group theo dimension hoặc query làm mất nhãn | Bật Group by khi hỗ trợ; kiểm tra output labels |
| Click series nhưng không biết được thêm điều kiện nào | Không xem filter control hoặc filter dựa trên label khác dự kiến | Kiểm tra key/operator/value sau click |
| Sau click, một panel khác **No data** | Panel đó không có nhãn được filter hoặc data thật trống | Query inspector, Explore, tạm gỡ filter |
| Prometheus đổi, Loki không đổi | Filter gắn Prometheus, khác data source | Dùng biến/link hoặc filter control riêng cho Loki |
| Tempo không có cross-filter như Time series | Traces/TraceQL không được hỗ trợ cùng cách | Mở trace bằng data link hoặc Explore/TraceQL phù hợp |
| Group by làm panel rất chậm | Series cardinality cao | Giới hạn labels/scope, tổng hợp tại nguồn |
| Filter out không tạo dữ liệu như mong đợi | Có filter khác mâu thuẫn hoặc thiếu nhãn | Đọc tất cả filters và operator |
| Reset filter rồi panel vẫn trống | Query gốc/time range/quyền/datasource có vấn đề | Explore nguồn trước khi kết luận filter |
| Dashboard data source lọc không như ý | Chưa bật Filters/All Data, chọn sai Source panel | Kiểm tra cấu hình tham chiếu và giới hạn nguồn |
| Nhiều Dashboard source panels không lọc đồng thời | Chỉ một source panel được dùng để filtering tại một thời điểm | Chọn một nguồn chuẩn hoặc thiết kế lại |
| Data link về dashboard mất lựa chọn Cluster | Không truyền current variables hoặc tên biến không khớp | Include all variables; kiểm tra URL `var-cluster` |
| Data link về dashboard mất time range | Thiếu `from/to` | Dùng built-in time variables, kiểm tra URL thật |
| Click một giá trị mở Explore thay vì lọc | Panel có data link/action khác | Kiểm tra thiết lập link và menu tương tác |
| Sau nâng cấp không thấy override như cũ | Thay đổi UI/schema hoặc plugin | Xem version docs, export và thử lại |
| Dashboard hoạt động khi sửa UI nhưng mất sau deploy | Provisioning ghi đè thay đổi | Cập nhật cấu hình nguồn rồi readback |
| Filter theo ID làm dashboard vô cùng nhiều lựa chọn | Dùng field cardinality cao | Giới hạn filterable fields, chọn trace link thay thế |
| Người dùng xem được production dù filter mặc định staging | Bộ lọc không phải cơ chế phân quyền | Sửa permission/tenant controls ở backend |

**Thứ tự gỡ lỗi:** xác nhận phiên bản và panel → data source → dashboard Filter control → field filterable → Group by nếu cần → key/value trên filter → query sau click → scope/time range → quyền và provisioning.

## 20. Lab tổng hợp: từ một ô Table tới nhiều panel

**Bối cảnh:** Có dashboard lab `Checkout investigation` với data source Prometheus và ba loại panel: Table liệt kê dịch vụ, Time series HTTP RPS, Time series HTTP 5xx. Có thể thêm Loki logs và Tempo trace link nếu môi trường đã có dữ liệu tương ứng.

### Pha A — Xác minh điều kiện

1. Ghi phiên bản Grafana Cloud/self-managed và khả năng Filter and Group by/Ad hoc filters thực tế.
2. Kiểm tra Prometheus có metric với labels `environment`, `cluster`, `service`; nếu không có metric ví dụ, dùng metric thật phù hợp.
3. Trong Explore, xác nhận `service=checkout` và `service=payment` có series hợp lệ.
4. Tạo Table trả field `service` theo một cách dữ liệu được plugin hỗ trợ; xem **Inspect → Data** để biết field name thật.
5. Tạo Time series RPS và 5xx cho cùng môi trường staging; dùng đơn vị requests/s đúng.

### Pha B — Bật cross-filtering trên Table

6. Thêm Filter and Group by control cho Prometheus source; đặt default `environment=staging` khi phù hợp.
7. Trong Table, thêm field override `Filter from values` cho field `service`.
8. Lưu và thử **Filter on this value** từ ô checkout.
9. Ghi lại filter control và kiểm tra cả ba panel có phản ánh scope đúng.
10. Thử **Filter out checkout**, rồi reset; xác nhận các giá trị cũ trở lại.
11. Bật **Column filter** riêng trên Table, chọn checkout và quan sát sự khác biệt: các Time series không tự đổi nếu đó chỉ là lọc cột.

### Pha C — Bar chart và Time series

12. Nếu có Bar chart hợp lệ theo service, bật Filter from values trên field trục X rồi click một cột; xác nhận key/operator/value.
13. Nếu Grafana/nguồn hỗ trợ Group by, bật Group by theo service và thử Time series cross-filter sau khi field/series có thuộc tính filterable.
14. Ghi những loại visualization không hỗ trợ hoặc không hiển thị nút filter; **không coi thiếu hỗ trợ là lỗi do người học**.
15. Nếu có Histogram hoặc State timeline, thử chỉ khi đã xác nhận Group by và dữ liệu có group labels hợp lý.

### Pha D — Data link thay thế

16. Tạo biến `service` trong dashboard hoặc dùng dashboard lab có sẵn biến phù hợp.
17. Viết query của một panel tham chiếu `${service:regex}`.
18. Tạo Data link trên Table service, trỏ về dashboard hiện tại, lấy giá trị bằng `${__data.fields["service"]}` khi field có thật.
19. Truyền Environment/Cluster và `from/to`; thử click và xác nhận query đích đổi service đúng, time range vẫn giữ.
20. Giải thích sự khác biệt giữa **filter control tự nhận click** và **data link mở dashboard với variable mới**.

### Pha E — Mở rộng và chẩn đoán

21. Nếu có Loki, thử panel Logs theo `service_name` hoặc label thật; giải thích vì sao filter Prometheus không tự động điều khiển Loki.
22. Nếu có `trace_id` trong logs, tạo một data link đi Tempo phù hợp, kiểm tra tồn tại của trace và quyền; không tạo trace ID giả.
23. Chủ động thử một panel không có label service và quan sát **No data** sau cross-filter; gỡ filter, so query trong Explore.
24. Đo độ trễ/tổng series trước và sau một filter; ghi rõ nếu dùng Dashboard data source thì lọc có thể nằm sau query nguồn.
25. Lưu dashboard, reload, kiểm tra control, override và các links không mất; nếu có provisioning, cập nhật từ nguồn quản lý.

### Rubric nghiệm thu

| Bằng chứng | PASS khi |
|---|---|
| Phân loại đúng | Phân biệt Column filter, Cross-filter, Variable và Data link |
| Data source | Nêu plugin/instance và version hỗ trợ |
| Field filterable | Override bật đúng field và click thấy nút filter |
| Dashboard filter | Click checkout sinh key/operator/value hợp lệ |
| Phạm vi | Các panel cùng nguồn được lọc đúng; panel thiếu nhãn được xử lý rõ |
| Group by | Chỉ dùng khi source/visualization hỗ trợ và có dimension thật |
| Reset | Có thể xóa filter và khôi phục nhìn tổng quan |
| Data link | Chọn giá trị từ đúng field/label, giữ environment/time range |
| Liên tín hiệu | Không nhầm Prometheus cross-filter với quyền hoặc lọc Tempo |
| Hiệu năng/quyền | Không nhầm ít series trên UI với quyền bảo mật hoặc giảm tải chắc chắn |
| Bảo trì | Sau Save/Reload/Provisioning vẫn hoạt động |

### Câu hỏi tự đánh giá

1. Vì sao bật Column filter ở Table không đủ để lọc Time series khác?
2. Cross-filtering cần những điều kiện gì về data source, filter control, visualization và field?
3. Khi nào Time series cần Group by để chọn một series làm filter?
4. Table có field tên `service`, cần bật override nào để cho phép người xem filter bằng ô?
5. Click checkout khiến panel CPU trở thành No data: có chứng minh CPU service mất telemetry không?
6. Vì sao Group by theo `trace_id` thường không thích hợp với dashboard tổng quan?
7. Phân biệt Filter on this value và Filter out this value.
8. Một filter control chọn Prometheus có tự lọc panel Loki không? Vì sao?
9. Khi nào nên chọn Data link về chính dashboard thay vì cross-filtering?
10. Một link về dashboard giữ được service nhưng mất time range: thiếu gì?
11. Trong URL Grafana, `var-service=checkout` có ý nghĩa gì?
12. Vì sao `${__data.fields["service"]}` không phải cú pháp phù hợp cho mọi Time series?
13. Data source Dashboard hỗ trợ filter theo cách nào và có giới hạn gì khi có nhiều source panels?
14. Click một bin Histogram có tự biến thành LogQL `duration_ms > 500` không?
15. Bộ lọc dashboard có ngăn người dùng có quyền nguồn truy cập dữ liệu production không?
16. Tại sao cần kiểm tra cả số series, query latency và time range khi tối ưu tương tác?
17. Nếu dashboard do provisioning quản lý, cần giữ những thay đổi nào ở cấu hình nguồn?

## 21. Checklist trước khi dùng trên dashboard thực tế

1. **Xác định mục tiêu tương tác:** lọc một bảng, thay filter dashboard, đổi variable hay mở trang khác.
2. **Kiểm tra phiên bản và data source:** Ad hoc filters/Filters/Filter and Group by có thể khác UI và khả năng.
3. **Chỉ bật trên visualization được hỗ trợ**; nhớ điều kiện Group by của Time series/Histogram/State timeline/Status history.
4. **Đánh dấu field filterable có chủ đích:** ưu tiên service, cluster, route; tránh ID nhạy cảm/cardinality cao.
5. **Xem key/operator/value sinh ra sau click**; đừng chỉ nhìn biểu đồ có ít đường đi.
6. **Kiểm tra những panel cùng nguồn:** nhãn thật, query đã aggregation, tình trạng No data.
7. **Phân biệt source khác:** Prometheus, Loki và Tempo cần scope/mapping/permission riêng.
8. **Giữ lựa chọn nền:** environment, cluster và time range phải được kiểm chứng sau filter.
9. **Có hành động reset rõ ràng:** người xem phải biết filter nào đang hoạt động và cách xóa.
10. **Dùng data links cho đường đi khác:** truyền đúng service/trace ID, giữ current variables và time range.
11. **Không dùng filter làm quyền:** thực thi RBAC/tenant policy ở backend và hạn chế dữ liệu nhạy cảm.
12. **Đo chi phí thật:** số query, latency, labels/series và cardinality sau Group by hoặc Filter out.
13. **Không che missing telemetry:** No data phải được giải thích, không tự chuyển thành healthy/zero.
14. **Kiểm tra trên thiết bị sử dụng:** hover trên desktop khác touch trên mobile hoặc kiosk TV.
15. **Lưu và kiểm thử lại:** dashboard JSON/provisioning, override `filterable` và data links không bị mất sau triển khai.

**Ghi nhớ:** Trong Grafana, “click vào dữ liệu để lọc” là **một khả năng có điều kiện**, không phải chức năng tự động của mọi panel. Cross-filtering kết nối **giá trị được chọn → dashboard filter → query của các panel cùng nguồn**, còn Column filter chỉ đổi bảng và Data link đổi ngữ cảnh qua URL. Muốn tính năng tương tác thật sự giúp điều tra sự cố, phải chuẩn hóa nhãn, chọn visualization có hỗ trợ, bảo toàn thời gian/môi trường, xử lý No data và xác minh kết quả bằng query thật.

### Tài liệu tham khảo chính thức

- [Grafana — Filter and Group by controls, Cross-filtering, Dashboard data source và panel-to-panel filtering](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/filter-group-by/).
- [Grafana — Table visualization: Column filtering và Apply filters from the table](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/).
- [Grafana — Bar chart: Apply filters from the bar chart](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/bar-chart/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Dashboard URL variables, filters và time range](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/).
- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/).
- [Grafana — What's new in Grafana 13.0](https://grafana.com/docs/grafana/latest/whatsnew/whats-new-in-v13/whats-new-in-v13-0/).
