# Dùng Geomap khi dữ liệu có tọa độ hoặc định danh vị trí trong Grafana

## 1. Tại sao phải có dữ liệu vị trí trước khi chọn Geomap?

**Geomap** là một kiểu visualization của Grafana dùng để đặt dữ liệu lên **bản đồ địa lý**. Nó phù hợp khi câu hỏi vận hành chứa yếu tố **“ở đâu?”**: khu vực nào có độ trễ cao, điểm hiện diện (PoP) nào mất kết nối, trung tâm dữ liệu nào gần đầy tài nguyên hoặc lỗi tập trung ở những vùng nào.

Một biểu đồ Time series có thể cho biết tỷ lệ lỗi của `checkout` tăng lúc 10:05; bảng Table cho biết `region=ap-southeast` đang có tỷ lệ lỗi 3%; còn Geomap có thể giúp chỉ ra **vùng hoặc điểm quan sát** tương ứng trên bản đồ **khi hệ thống có dữ liệu địa lý đáng tin cậy**.

Trong chương **Trực quan chuyên biệt** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`, người học thiết kế dashboard truy vấn metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Geomap là một phần trong bộ công cụ Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning phục vụ điều tra sự cố hệ thống.

Sau bài này, người học có thể:

1. Nhận diện tình huống **nên/không nên** sử dụng Geomap.
2. Phân biệt **tọa độ latitude/longitude**, **geohash**, **mã địa lý tra cứu được** và **định danh nội bộ cần ánh xạ**.
3. Chuẩn bị data frame có **vị trí + giá trị đo + ngữ cảnh**, chọn lớp điểm/heatmap/phân vùng phù hợp.
4. Liên kết dữ liệu vị trí từ Prometheus, Loki hoặc nguồn bảng tương thích mà không suy diễn sai ngữ nghĩa metric/log/trace.
5. Xử lý lỗi tọa độ, sự thiếu dữ liệu, trùng marker, cardinality, độ phân giải bản đồ và quyền riêng tư.
6. Tạo Geomap có đường drilldown đến Time series, Logs và Tempo Trace view để kiểm chứng bất thường.

> **Quy tắc quyết định:** Chọn Geomap khi **vị trí là một biến giải thích quan trọng** và mỗi bản ghi/chỉ số có **tọa độ hoặc định danh có thể ánh xạ thành vị trí**. Nếu chỉ có tên service hoặc trạng thái lỗi mà không có quan hệ địa lý, Bar chart, Table và Time series thường đúng hơn.

## 2. Geomap có thể trả lời câu hỏi gì?

| Câu hỏi vận hành | Geomap có hữu ích? | Điều kiện dữ liệu |
|---|---|---|
| “PoP nào đang lỗi, nằm ở đâu?” | **Có** | Danh sách PoP với tọa độ hoặc mã vị trí ánh xạ được |
| “Tỷ lệ timeout tập trung ở khu vực nào?” | **Có**, nếu có định nghĩa vùng và tổng hợp đúng | Region/country code hoặc tọa độ gắn với **điểm đo hợp lệ** |
| “Cụm nào có mức dùng CPU cao nhất?” | **Tùy** | Nếu vị trí vật lý của cụm có ích; nếu không, Bar gauge/Table rõ hơn |
| “p95 latency checkout tăng từ lúc nào?” | **Không phải công cụ chính** | Time series tốt hơn để xem diễn biến theo thời gian |
| “Những dòng log ERROR gần nhất là gì?” | **Không phải công cụ chính** | Logs/Table để đọc từng sự kiện |
| “Trace này chậm ở span nào?” | **Không phải công cụ chính** | Tempo Trace view để thấy waterfall |
| “Khách hàng ở quốc gia nào gặp nhiều lỗi hơn?” | **Có điều kiện** | Country code/geo-IP và **mẫu số request** cùng phạm vi |
| “Các data center có cùng cấu hình đang nằm trên bản đồ nào?” | **Có** | Inventory vị trí tĩnh được quản lý |

Không dùng bản đồ như trang trí cho dashboard chỉ vì hệ thống có field `region`. Một region tên `us-east-1` của cloud là **định danh triển khai**, không tự là điểm chính xác của khách hàng, gateway hoặc mọi availability zone. Phải mô tả rõ **điểm được đặt trên bản đồ đại diện cho cái gì**.

### 2.1. Điểm đặt trên bản đồ không phải lúc nào cũng là nguồn phát sinh sự cố

Trong cùng một dashboard, có thể có ít nhất ba loại vị trí:

- **Vị trí hạ tầng:** data center, edge node, gateway hoặc PoP mà hệ thống quản lý.
- **Vị trí suy đoán của client:** quốc gia/thành phố ước lượng từ IP, thường có sai số và chịu ảnh hưởng VPN/NAT.
- **Vị trí nghiệp vụ:** kho hàng, cửa hàng, trạm, thiết bị cảm biến có tọa độ đăng ký.

Ví dụ `error_ratio=0.08` gắn với **PoP Hà Nội** nghĩa là “PoP này đo được 8% lỗi trong tập request của nó”, **không** có nghĩa 8% người dùng ở Hà Nội bị lỗi. Bản đồ không cho biết quan hệ địa lý nào đã được dùng nếu không ghi mô tả nguồn/điểm đo.

## 3. Bốn cách biểu diễn vị trí thường gặp

### 3.1. Tọa độ latitude và longitude (phổ biến, dễ kiểm tra)

Một cách đơn giản là có hai trường số:

- **Latitude (vĩ độ):** nằm trong khoảng `-90..90`, tăng về phía Bắc.
- **Longitude (kinh độ):** thường nằm trong khoảng `-180..180`, tăng về phía Đông.

Trong dữ liệu bản đồ web thông dụng, các tọa độ này thường được biểu diễn theo **WGS84, đơn vị độ thập phân (decimal degrees)**. Ví dụ những tọa độ **xấp xỉ trung tâm thành phố để học**:

| site_id | site_name | latitude | longitude |
|---|---|---:|---:|
| hanoi-edge | Hà Nội (minh họa) | 21.0278 | 105.8342 |
| danang-edge | Đà Nẵng (minh họa) | 16.0544 | 108.2022 |
| hcm-edge | TP. Hồ Chí Minh (minh họa) | 10.8231 | 106.6297 |

Đây **không phải tọa độ cơ sở hạ tầng thực**, không nên dùng để công bố vị trí data center hoặc thiết bị. Một địa điểm thực tế cần lấy tọa độ từ nguồn inventory/GIS có chủ sở hữu và phép kiểm chứng.

Nếu đảo `latitude=10.8231` và `longitude=106.6297`, vĩ độ sẽ vượt 90 và dữ liệu không hợp lệ. Một số điểm sau khi đảo vẫn nằm trong khoảng hợp lệ, nhưng marker xuất hiện ở địa điểm sai; do đó cần kiểm tra bằng mẫu vị trí đã biết thay vì chỉ kiểm tra giới hạn.

### 3.2. Geohash: chuỗi mã hóa một vùng địa lý

**Geohash** biểu diễn một vị trí/ô vùng bằng chuỗi ký tự; độ dài mã liên quan đến mức độ chính xác của ô địa lý. Nếu data source trả `geohash`, Geomap có thể có chế độ xác định vị trí theo field geohash, tùy phiên bản/plugin.

Lưu ý: geohash **không phải mã quốc gia**, và điểm đặt trên bản đồ có thể đại diện ô vùng, không nhất thiết là tọa độ chính xác của sự kiện. Tăng độ chính xác geohash khi không đủ dữ liệu gốc **không** khiến vị trí đo đạc chính xác hơn.

### 3.3. Mã vị trí được hỗ trợ bởi cơ chế lookup

Một số dữ liệu có **country code, region code hoặc địa danh chuẩn** thay vì lat/lon. Geomap có thể cung cấp chế độ **Lookup** hoặc tra cứu vị trí dựa trên tập mã có sẵn ở phiên bản đó.

Ví dụ bảng:

| country_code | request_count | error_ratio |
|---|---:|---:|
| VN | 120000 | 0.018 |
| SG | 42000 | 0.007 |
| JP | 68000 | 0.011 |

Ở đây `VN`, `SG`, `JP` là **ISO 3166-1 alpha-2 country codes**. Muốn dùng lookup, phải kiểm tra **loại mã** mà chế độ tra cứu của Geomap hỗ trợ và cấu hình đúng field. Không suy rằng mọi tên thành phố, mã vùng cloud hoặc địa chỉ tự được Grafana geocode.

Một marker được đặt tại **điểm đại diện của quốc gia** không có nghĩa tất cả request đã phát sinh ở đúng điểm đó. Cần chú giải mức độ tổng hợp (**country-level**) và khi cần nên chọn cách biểu diễn **phân vùng** thay vì đánh dấu một điểm có vẻ rất chính xác.

### 3.4. Định danh nội bộ phải ánh xạ qua bảng vị trí

Hệ thống có thể chỉ lưu `site_id=hcm-edge` hoặc `cluster_id=prod-b`. Đây là **định danh nghiệp vụ**, không phải tọa độ địa lý và thường không tương thích với lookup có sẵn.

Muốn vẽ Geomap, cần một **location dimension table** được quản lý:

| site_id | latitude | longitude | location_precision |
|---|---:|---:|---|
| hanoi-edge | 21.0278 | 105.8342 | city_approx |
| danang-edge | 16.0544 | 108.2022 | city_approx |
| hcm-edge | 10.8231 | 106.6297 | city_approx |

Sau đó **JOIN** dữ liệu quan sát theo `site_id` với bảng dimension để có lat/lon. Bảng nên có khóa duy nhất, người quản lý, hiệu lực theo thời gian khi vị trí thay đổi và độ chính xác công bố rõ. Không dựa vào tên site để đoán tọa độ bằng những quy tắc chuỗi ngẫu nhiên.

## 4. Hình dạng data frame phù hợp cho Geomap

Một hàng thường đại diện **một đối tượng địa lý trong một thời điểm/cửa sổ**. Ví dụ:

| site_id | latitude | longitude | requests_per_second | error_ratio | observed_at |
|---|---:|---:|---:|---:|---|
| hanoi-edge | 21.0278 | 105.8342 | 120 | 0.012 | 10:05 |
| danang-edge | 16.0544 | 108.2022 | 64 | 0.034 | 10:05 |
| hcm-edge | 10.8231 | 106.6297 | 155 | 0.008 | 10:05 |

Trong data frame này:

- `latitude`, `longitude` xác định **điểm đặt marker**.
- `site_id` hoặc `site_name` là **tên hiển thị/nhãn**.
- `requests_per_second` là **kích thước** hoặc thông tin tooltip nếu có một quy tắc scale phù hợp.
- `error_ratio` có thể quyết định **màu** theo threshold, nhưng phải hiểu đây là **tỷ số 0–1**, không phải số phần trăm 0–100.
- `observed_at` cho biết **độ mới của phép đo**, giúp nhận ra marker dùng dữ liệu cũ.

Đây là bảng ví dụ giả định; các giá trị số không đến từ một dashboard production. Bản đồ dùng trường location làm hình học, còn giá trị metric chỉ là **thuộc tính gắn với vị trí**. Nếu không có lat/lon hoặc mã được hỗ trợ, Geomap không tự biết đặt `site_id` ở đâu.

### 4.1. Vì sao một site nên có một hàng cho một snapshot?

Nếu query trả 60 timestamp cho mỗi site và người dùng chọn marker layer, có thể có **60 điểm trùng vị trí** cho cùng site tùy cách xử lý frame/layer. Chúng chồng lên nhau, tăng chi phí và dễ làm màu/tooltip khó hiểu.

Với bản đồ **trạng thái hiện tại**, nên chuẩn bị **một hàng đại diện mỗi site**: chọn query Instant hoặc dùng Reduce/Last theo chủ đích. Với bản đồ **sự kiện theo thời gian**, có thể giữ nhiều hàng nhưng phải lựa chọn layer thích hợp, đặt time range và hiểu các sự kiện đồng tọa độ có thể chồng nhau. Không dùng `Last not null` để giả vờ giá trị cũ là hiện tại khi scrape/ingest đã dừng.

### 4.2. Dữ liệu vị trí tĩnh khác giá trị đo thay đổi

Đối với PoP cố định:

- Bảng inventory cung cấp `site_id → latitude, longitude`.
- Metrics ở Prometheus cung cấp `site_id → request_rate, error_ratio` theo thời gian.
- Khi kết hợp chúng, phải **join theo khóa site đáng tin**, cùng environment và tránh nhân hàng nếu dimension có nhiều bản ghi/phiên bản.

Tọa độ không cần xuất hiện dưới dạng nhãn của mọi metric. Với các thiết bị di chuyển, vị trí có thể **thay đổi theo thời gian**; cần lấy vị trí tương ứng thời điểm đo thay vì ghép mọi mẫu lịch sử với tọa độ mới nhất.

```mermaid
flowchart LR
    I[Inventory vị trí<br/>site_id → lat/lon]
    P[Metrics / Logs<br/>site_id → giá trị đo]
    J[JOIN hoặc Transform<br/>theo khóa và time window]
    F[Data frame<br/>site, lat, lon, value, time]
    G[Geomap layer<br/>marker hoặc heatmap]
    E[Explore / Time series / Logs / Traces]
    I --> J
    P --> J --> F --> G --> E
```

## 5. Các lớp (layers) và cách mã hóa giá trị

Geomap có khái niệm **basemap** và các **data layers**. Các kiểu layer và tùy chọn có thể thay đổi theo phiên bản Grafana; cần xem UI của plugin đang dùng thay vì giả định tất cả triển khai có cùng tập tính năng.

| Thành phần | Dữ liệu/điều kiện | Mục đích phù hợp | Điều phải kiểm tra |
|---|---|---|---|
| **Basemap** | Nền bản đồ, thường có provider/tile config | Đặt dữ liệu vào bối cảnh địa lý | Chính sách mạng, tile provider, giấy phép/sử dụng |
| **Markers layer** | Lat/lon, geohash hoặc lookup được hỗ trợ | Hiển thị điểm PoP/site/thiết bị | Một điểm đại diện điều gì, size/color scale |
| **Heatmap layer** (nếu hỗ trợ) | Tập điểm với mật độ/trọng số | Phát hiện vùng tập trung sự kiện | Mật độ có thể phản ánh lưu lượng quan sát, không tự là tỷ lệ lỗi |
| **GeoJSON layer** (nếu hỗ trợ) | GeoJSON polygon/đường, thuộc tính ghép dữ liệu | Tô vùng/hình học địa lý | Khóa vùng khớp dữ liệu; file và bản quyền hợp lệ |
| **Các layer bổ sung** | Tùy phiên bản/plugin | Biểu diễn tuyến, mạng hoặc lớp chuyên biệt | Không suy đoán tính năng nếu chưa kiểm tra |

### 5.1. Marker: size, color và tooltip đo những thứ khác nhau

Ví dụ muốn đặt marker của mỗi PoP:

- **Location:** lấy từ `latitude` và `longitude`.
- **Label:** `site_id` hoặc tên PoP.
- **Size:** theo `requests_per_second` để gợi ý **quy mô lưu lượng**, sử dụng scale/giới hạn hợp lý.
- **Color:** theo `error_ratio` với ngưỡng riêng, ví dụ 1% và 3%, nhưng màu chỉ đúng khi query và đơn vị đúng.
- **Tooltip:** hiển thị số request/s, tỷ lệ lỗi, thời điểm sample và nguồn đo.

Không chọn **size bằng số 5xx** và **color bằng error ratio** rồi nói “marker càng to tức là địa điểm càng nguy hiểm” nếu size phản ánh **số lượng** còn color phản ánh **tỷ lệ**. Một PoP lớn có thể có nhiều lỗi tuyệt đối nhưng tỷ lệ thấp; một PoP nhỏ có tỷ lệ cao nhưng mẫu ít.

### 5.2. Heatmap không phải bản đồ “điểm lỗi chính xác”

Heatmap thường làm nổi các vùng có **nhiều điểm quan sát hoặc tổng trọng số cao**. Nếu các log được lấy mẫu không đều, có vùng không gửi dữ liệu hoặc PoP ở nơi đông người phát nhiều log hơn, heatmap có thể chủ yếu phản ánh **cường độ thu thập**, không phải mức rủi ro/khả năng xảy ra lỗi.

Muốn lập bản đồ **error ratio**, cần có **tử số và mẫu số** cùng phạm vi địa lý, cùng điểm đo và khoảng thời gian. Một heatmap số dòng log ERROR **không tự** biểu diễn tỷ lệ HTTP 5xx.

### 5.3. Geomaps nhiều lớp và trùng đối tượng

Bạn có thể thiết kế lớp marker cho PoP và một lớp khác cho vùng logic khi plugin hỗ trợ. Tuy nhiên, tránh đặt hai marker cùng vị trí cho cùng đối tượng rồi để người dùng tưởng có hai sự cố. Nếu nhiều site có tọa độ giống nhau ở mức **city-level**, chúng có thể chồng lên nhau: giải pháp là **aggregate theo thành phố có định nghĩa**, chia nhóm rõ trong tooltip hoặc thiết kế tương tác cho dữ liệu chồng; **không tự tạo tọa độ giả để dàn điểm** vì dễ làm sai bản chất dữ liệu.

## 6. Thiết kế query khi nguồn là Prometheus

Prometheus chuyên lưu **numeric time series** với labels; metric có `site_id` hay `region` chưa có nghĩa là Prometheus tự lưu latitude/longitude của site. Một truy vấn PromQL ví dụ:

```promql
sum by (site_id) (
  rate(
    http_requests_total{service="checkout", environment="prod"}
    [$__rate_interval]
  )
)
```

Giả định `http_requests_total` là counter, `site_id` là nhãn có thật và một request chỉ được đo tại một site theo điểm đo đang xét. Truy vấn trả **requests/s theo site**. Nó **chưa đủ cho Geomap** nếu chỉ có series name/label `site_id`.

### 6.1. Ánh xạ Prometheus metric sang tọa độ

Quy trình khả thi:

1. Trong Explore, xác minh `site_id` thực sự tồn tại và có **cardinality hữu hạn/ổn định**.
2. Dùng query **Instant** nếu muốn mỗi site có một giá trị tổng hợp theo cửa sổ rate tại một evaluation time.
3. Chuẩn hóa kết quả thành bảng `site_id, requests_per_second`.
4. JOIN với dimension `site_id → latitude, longitude` thông qua nguồn dữ liệu, pipeline hoặc transformation Grafana **khi có khóa chung và kiểu field tương thích**.
5. Kiểm tra một site đúng một hàng sau join; dùng Geomap markers với location là coordinate fields.

Với **Mixed data source** và transformations, khả năng join phụ thuộc hình dạng data frame và phiên bản Grafana. Không dựa vào nhãn `region` để yêu cầu bản đồ tự biết vị trí AWS/GCP cluster. Nếu có dữ liệu tọa độ tĩnh, tốt hơn quản lý trong inventory/GIS hoặc một nguồn bảng có chủ sở hữu.

### 6.2. Tỷ lệ lỗi theo site: phải có mẫu số

Giả sử label `status` chứa mã HTTP, tỷ lệ 5xx theo site:

```promql
sum by (site_id) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (site_id) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

Kết quả là **tỷ số 0–1** khi dữ liệu hợp lệ, không phải 0–100. Dùng color thresholds theo đúng giá trị thô, ví dụ 0.01 và 0.03 nếu chính sách giả định cảnh báo ở 1% và 3%. Phải kiểm tra sự tương thích nhãn `site_id` của tử/mẫu, kết quả khi mẫu số bằng 0 và những site thiếu series. **No data không có nghĩa 0% lỗi**.

Không lấy trung bình số học các error ratio của site rồi gọi đó là tỷ lệ lỗi của quốc gia. Nếu các site có lượng request khác nhau, tỷ lệ tổng hợp phải dựa trên **tổng 5xx / tổng request** cùng tập hợp; riêng cách nhóm theo tọa độ không quyết định công thức đúng.

## 7. Ví dụ PostgreSQL: JOIN định danh site sang tọa độ

Giả sử có hai bảng:

- `site_locations(site_id, latitude, longitude, display_name)`: danh mục vị trí đáng tin cậy; mỗi `site_id` có một dòng hợp lệ.
- `site_health(site_id, observed_at, requests_per_second, error_ratio)`: dữ liệu đo định kỳ, mỗi site có thể có nhiều timestamp.

Một query **PostgreSQL trong Grafana** để lấy **bản ghi gần cuối phạm vi truy vấn nhất** của mỗi site:

```sql
WITH latest AS (
  SELECT DISTINCT ON (site_id)
    site_id,
    observed_at,
    requests_per_second,
    error_ratio
  FROM site_health
  WHERE $__timeFilter(observed_at)
  ORDER BY site_id, observed_at DESC
)
SELECT
  l.site_id,
  l.display_name,
  l.latitude,
  l.longitude,
  h.observed_at AS "time",
  h.requests_per_second,
  h.error_ratio
FROM latest AS h
JOIN site_locations AS l USING (site_id)
ORDER BY l.site_id;
```

Ví dụ này chỉ dùng được sau khi có hai bảng/field phù hợp. `$__timeFilter` là macro của plugin PostgreSQL trong Grafana; `DISTINCT ON` là cú pháp PostgreSQL, **không phải SQL chung** cho mọi backend. Cần dùng tài khoản database có quyền đọc tối thiểu.

**Quan trọng:** “gần cuối phạm vi” **không tự có nghĩa dữ liệu còn tươi**. Nếu site ngừng cập nhật từ nhiều giờ trước nhưng dashboard chọn Last 24 hours, query vẫn có thể trả giá trị cũ. Có thể bổ sung kiểm tra độ tươi với thời điểm tham chiếu của phạm vi và quy tắc dữ liệu, hoặc hiển thị `observed_at` rõ trong tooltip. Không tự điền 0 cho site thiếu row.

### 7.1. Nếu vị trí có hiệu lực theo thời gian

Nếu một `site_id` đổi tọa độ hoặc thiết bị di chuyển, JOIN với vị trí hiện tại có thể vẽ **dữ liệu lịch sử tại địa điểm mới**. Khi đó dimension phải có khoảng hiệu lực (`valid_from`/`valid_to`) hoặc nguồn vị trí theo timestamp; query cần ghép vị trí hợp lệ **tại thời điểm số đo phát sinh**. Đây là phần quan trọng đối với logistics, IoT hoặc mobile telemetry.

## 8. Dữ liệu Loki và Tempo: địa lý có thể là thuộc tính, không phải tọa độ sẵn có

### 8.1. Loki: từ log JSON tới bảng điểm hoặc metric vùng

Một log có thể chứa field `site_id`, `country_code` hoặc tọa độ theo schema ứng dụng:

```json
{
  "level": "error",
  "service": "checkout",
  "site_id": "danang-edge",
  "country_code": "VN",
  "message": "upstream timeout",
  "trace_id": "4f2c8ab40ff14708a68237b613bad4d1"
}
```

Ví dụ LogQL để khám phá log có cấu trúc:

```logql
{service="checkout", environment="prod"} | json
```

Kết quả ban đầu là **log records**, chưa chắc đã là numeric table đủ `latitude/longitude` cho Geomap. Có thể trích field, chuyển kiểu số và JOIN inventory theo `site_id` bằng pipeline/transformations phù hợp. Không đưa giá trị nhạy cảm như IP cá nhân hoặc địa chỉ chính xác vào marker/tooltip nếu không được phép.

Muốn tính **số dòng log ERROR trong cửa sổ 5 phút theo site**:

```logql
sum by (site_id) (
  count_over_time(
    {service="checkout", environment="prod"}
      | json
      | level="error"
    [5m]
  )
)
```

Truy vấn chỉ có ý nghĩa nếu `site_id` có sẵn trong stream label hoặc được trích đúng từ log JSON, và danh sách site có cardinality phù hợp. Kết quả là **log lines/5-minute window**, không phải HTTP 5xx requests, cũng không tự có tọa độ; vẫn cần ánh xạ vị trí. Khi log bị sampling/drop hoặc một request sinh nhiều dòng, số log không đại diện tỷ lệ request lỗi.

### 8.2. Tempo: traces không tự trở thành điểm Geomap

Tempo lưu spans với thuộc tính, thời gian và quan hệ dịch vụ. Ví dụ TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

Truy vấn tìm traces liên quan dịch vụ, **không tạo marker vị trí** trừ khi telemetry có thuộc tính địa lý phù hợp và có bước xử lý dữ liệu. Kể cả trace chứa `geo.country` hay `site_id`, cần hiểu đó là địa điểm của **client**, **edge** hay **server**; đồng thời xét sampling và retention trước khi tính tỷ lệ theo vùng.

Đối với điều tra request chậm, **Trace view/waterfall** vẫn phù hợp hơn việc đặt từng span lên bản đồ. Geomap có thể là điểm vào drilldown: chọn PoP có error ratio cao → mở Time series và Loki logs cùng site/time range → tìm `trace_id` để mở Tempo.

## 9. Cấu hình Geomap panel từng bước

Tùy phiên bản Grafana và data source/plugin, tên trường hoặc các loại layer có thể khác nhau. Quy trình dưới đây nhấn mạnh những gì cần xác minh:

1. **Explore trước:** chọn đúng data source/tenant, kiểm tra query và khái niệm vị trí. Xác định metric là counter, gauge hay dữ liệu đã được tổng hợp.
2. **Chuẩn hóa bảng:** bảo đảm ít nhất có `latitude` và `longitude` dạng number, hoặc geohash/mã lookup được hỗ trợ, cùng field giá trị cần hiển thị.
3. **Tạo panel và chọn Geomap.** Chọn basemap/tile provider hoạt động trong mạng của Grafana và phù hợp chính sách vận hành.
4. **Thêm/chọn data layer**, ví dụ **Markers**. Chọn chế độ vị trí phù hợp (coordinates/geohash/lookup), chỉ định đúng field của query.
5. **Chọn value field** cho size hoặc color theo mục tiêu: request count/rate, error ratio, latency hay số thiết bị. Không trộn unit.
6. **Thiết lập ngưỡng/scale:** nếu `error_ratio` trả 0–1, threshold 3% theo giá trị thô là `0.03` ở chế độ Absolute, không phải 3. Ghi chú chiều cao/thấp là tốt/xấu.
7. **Đặt tooltip và legend:** site_id, địa điểm, điểm đo, unit, timestamp, từ/mẫu của tỷ lệ và độ chính xác location.
8. **Kiểm tra zoom/center:** mở bản đồ quanh vùng có dữ liệu; tránh đặt zoom quá gần tạo ảo giác tọa độ chính xác.
9. **Kiểm tra missing và overlap:** site không có location, trùng tọa độ, trường lat/lon đảo, giá trị ngoài phạm vi, giá trị cũ, site không được scrape.
10. **Thêm data links/drilldown:** từ marker đến dashboard hoặc Explore được lọc bằng `site_id`, cùng environment và khoảng thời gian. Khi có log trace ID, liên kết tới Tempo.
11. **Thử variables:** với `environment`, `service`, `region`, cần kiểm tra tên nhãn đúng ở mỗi nguồn; variables không thay thế phân quyền backend/tenant.
12. **Lưu và quản lý:** đặt mô tả nguồn vị trí, độ chính xác, cách tổng hợp, thresholds, giới hạn. Nếu dùng dashboard provisioning, cập nhật mã nguồn qua quy trình review.

### 9.1. Các thiết lập hình thức cần hiểu

| Thiết lập | Mục tiêu | Cạm bẫy |
|---|---|---|
| **Location mode** | Tìm tọa độ từ đúng field | Nhầm mã site nội bộ với country code có thể lookup |
| **Marker size** | Biểu diễn độ lớn của đại lượng số | Marker nhỏ/không thấy nếu scale không phù hợp hoặc giá trị bằng 0 |
| **Marker color** | Biểu diễn trạng thái/nhóm/ngưỡng | Dùng màu cho error ratio nhưng chú giải lại ghi requests/s |
| **Tooltip** | Đưa số chính xác và bối cảnh | Không hiển thị mốc thời gian/độ chính xác location gây hiểu lầm |
| **Initial view/zoom** | Cho người xem nhìn đủ phạm vi | Zoom quá gần có thể gợi cảm giác độ chính xác không có thật |
| **Layer ordering/visibility** | Kết hợp nhiều lớp | Lớp che nhau hoặc điểm bị render trùng |
| **Refresh và time range** | Thay dữ liệu theo thời gian | Map snapshot dùng Last not null có thể giữ dữ liệu đã cũ |
| **Basemap** | Nền hiển thị địa lý | Có thể phụ thuộc dịch vụ tile ngoài mạng/điều khoản sử dụng |

## 10. Cách đọc bản đồ để không suy ra sai kết luận

### 10.1. Số lượng và tỷ lệ khác nhau

Giả sử:

| Site | Requests trong 5 phút | HTTP 5xx | 5xx ratio |
|---|---:|---:|---:|
| hanoi-edge | 10000 | 100 | **1%** |
| danang-edge | 200 | 20 | **10%** |
| hcm-edge | 30000 | 150 | **0,5%** |

Nếu kích thước marker theo **số 5xx**, HCM có thể lớn hơn Đà Nẵng vì 150 lỗi so với 20 lỗi. Nếu màu theo **5xx ratio**, Đà Nẵng có thể đỏ hơn vì 10%. Cả hai cách đều đúng **nếu định nghĩa và chú giải rõ ràng**, nhưng dẫn đến những nhận định khác nhau: số người/request có thể bị ảnh hưởng và mức bất thường trên từng tập request.

Không tính “tỷ lệ lỗi chung” bằng trung bình `(1%+10%+0.5%)/3` vì ba site có lưu lượng khác nhau. Với bộ số liệu này, tỷ lệ tổng là:

\[
\frac{100+20+150}{10000+200+30000}=\frac{270}{40200}\approx 0.00672 = 0.672\%
\]

### 10.2. Geo-IP là ước lượng, không phải vị trí chính xác của người dùng

Nếu backend gán country/city theo IP, cần lưu ý **VPN, NAT, mạng di động, proxy, CDN, định tuyến** có thể làm sai vùng. Một marker đặt tại tâm quốc gia chỉ đại diện **vùng tổng hợp**, không phải địa chỉ hay tọa độ chính xác của người dùng. Không tạo bản đồ địa chỉ cá nhân hoặc kết hợp dữ liệu chi tiết dễ tái định danh khi chưa có cơ sở, quyền và mục đích phù hợp.

### 10.3. Mật độ điểm không đồng nghĩa mật độ lỗi

Vùng có nhiều điểm trên bản đồ có thể do nhiều thiết bị, nhiều request, nhiều log hoặc cơ chế lấy mẫu dày hơn. Muốn biết vùng nào có **error ratio cao**, phải tính trên một population, mẫu số và khoảng thời gian nhất quán. Nếu site bị mất telemetry, **không thấy marker** không có nghĩa site khỏe; nên có cách theo dõi inventory và tình trạng gửi dữ liệu riêng.

### 10.4. Tọa độ không phải ranh giới địa lý

Một marker đặt tại tọa độ trung tâm của tỉnh/quốc gia **không mô tả diện tích hoặc đường biên của vùng**. Nếu câu hỏi yêu cầu phân tích vùng, polygon/GeoJSON layer hoặc bảng theo region code có thể thích hợp hơn, với dữ liệu ranh giới có nguồn đáng tin cậy. Không phóng to marker để ngầm biểu diễn toàn bộ địa bàn khi không có định nghĩa bán kính.

## 11. Chẩn đoán khi Geomap không hiển thị như mong muốn

| Triệu chứng | Cần kiểm tra | Hướng xử lý |
|---|---|---|
| Không có marker dù query có số | Thiếu location fields hoặc chọn nhầm location mode | Xem raw data frame và trường lat/lon/geohash/lookup |
| Tọa độ ở giữa đại dương | Lat/lon đảo, sai đơn vị, dấu âm hoặc CRS | Kiểm tra từng trường bằng điểm mẫu đã biết, đổi về WGS84 decimal degrees |
| Tất cả marker nằm cùng chỗ | Dữ liệu gán tọa độ city/region chung, join sai hoặc query nhiều dòng/site | Kiểm tra khóa dimension, phép tổng hợp và độ chính xác location |
| Site nội bộ không hiện trên lookup | `site_id` không phải mã được hỗ trợ | JOIN với bảng inventory lat/lon, không coi mọi mã là geocode |
| Marker quá lớn/nhỏ | Size field sai unit, scale hoặc có outlier | Kiểm tra giá trị raw, dùng scale có căn cứ |
| Màu đỏ dù tỷ lệ lỗi nhỏ | Query trả 0–1 nhưng threshold dùng 3 thay 0.03 | Đồng bộ đơn vị của query với field thresholds |
| Map có marker cũ sau mất scrape | Reduce Last not null hoặc lấy sample cuối trong cửa sổ rộng | Hiển thị observed_at, giới hạn tuổi mẫu, kiểm tra `up`/pipeline |
| Không thấy một site trong vùng | Filter/tenant/retention, thiếu hàng join hoặc null location | So inventory và tập site có dữ liệu, không tự thêm số 0 |
| Có nhiều marker trùng lên nhau | Nhiều timestamps/site, nhiều site dùng cùng tọa độ đại diện | Chọn snapshot, aggregate theo khóa thực, ghi rõ mức chính xác |
| Basemap trắng nhưng marker có dữ liệu | Tile server, mạng, proxy, policy hoặc cấu hình nền | Kiểm tra basemap provider và khả năng tải tile |
| Heatmap đậm ở vùng traffic cao | Đang biểu diễn count/density thay vì ratio | Tách câu hỏi “số lỗi” khỏi “tỷ lệ lỗi” |
| Link marker mở Explore `No data` | Thiếu time range, sai tên label, không đủ quyền/tenant, hết retention | Truyền ngữ cảnh, đối chiếu query, quyền và dữ liệu |

### 11.1. Kiểm tra từ nguồn đến hình học

```mermaid
flowchart TD
    A[Geomap không hiển thị đúng]
    B{Query có dữ liệu numeric?}
    C[Kiểm tra data source,<br/>time range, auth, ingest]
    D{Có location hợp lệ?}
    E[Kiểm tra lat/lon, geohash,<br/>lookup hoặc site mapping]
    F{Một hàng/site và<br/>join đúng khóa?}
    G[Giảm dữ liệu theo time,<br/>sửa dimension/join]
    H{Size, color, tooltip<br/>đúng unit?}
    I[Kiểm tra scale, threshold,<br/>freshness và legend]
    J[Kiểm chứng bằng Table,<br/>Explore và site mẫu]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Không| G
    F -->|Có| H
    H -->|Không| I
    H -->|Có| J
```

## 12. Tình huống thực hành: dashboard PoP theo vị trí

**Bối cảnh giả định:** một đội SRE vận hành ba edge PoP tại Hà Nội, Đà Nẵng và TP. Hồ Chí Minh. Mỗi PoP có `site_id`, tọa độ inventory và metrics HTTP ở Prometheus; Loki có log chứa `site_id`, Tempo lưu traces. Nhóm muốn nhanh chóng trả lời: **“Lỗi tập trung ở site nào, site đó ở đâu, và cần mở dữ liệu nào để điều tra?”**

### Bước A — Chuẩn bị vị trí và metrics

1. Trong Explore, xác minh `http_requests_total` là counter có nhãn `site_id`, `service`, `environment` và `status` (hoặc thay bằng nhãn thực). Xác nhận mỗi request được đo một lần ở đúng điểm.
2. Chuẩn bị bảng inventory gồm `site_id`, `latitude`, `longitude`; xác minh tọa độ chỉ là **xấp xỉ** hay vị trí PoP đã được phép công bố.
3. Chạy PromQL requests/s theo site và 5xx ratio theo site ở mục 6. Xem các site thiếu dữ liệu, sample age và giá trị 0/No data.
4. JOIN dữ liệu theo `site_id`, bảo đảm mỗi site có **một hàng** và giá trị field number hợp lệ. Nếu join làm nhân số hàng, phải sửa trước khi vẽ.

### Bước B — Thiết kế Geomap

5. Tạo panel **PoP health map**. Chọn Geomap, layer **Markers**, location từ `latitude`/`longitude`.
6. Cấu hình label = `site_id`, size = `requests_per_second`, color = `error_ratio` với threshold giả định 1%/3% (raw 0.01/0.03). Chú giải rõ kích thước và màu khác ý nghĩa.
7. Cho tooltip chứa tên site, requests/s, 5xx ratio, `observed_at` và ghi chú độ chính xác vị trí.
8. Đặt initial zoom/center bao phủ ba điểm; xác minh vị trí bằng Table và mẫu địa điểm đã biết.
9. Thử rút mất tọa độ một site và tạo hai hàng cùng `site_id`. Ghi nhận bản đồ phản ứng và cách làm sạch đúng thay vì tự đặt marker giả.

### Bước C — Kiểm chứng và drilldown

10. Giả sử site Đà Nẵng có 20 lỗi/200 request (**10%**), Hà Nội 100/10.000 (**1%**), TP. Hồ Chí Minh 150/30.000 (**0,5%**). Xác định site nào có **nhiều lỗi tuyệt đối** và site nào có **tỷ lệ lỗi cao nhất**.
11. Chọn site Đà Nẵng, mở Time series error ratio/throughput cho site đó quanh thời điểm lỗi. Sau đó vào Loki lọc theo `site_id` và khoảng thời gian, tìm log timeout.
12. Nếu có `trace_id` từ log, mở trace tương ứng ở Tempo để xem span và dependency. Nêu vì sao một trace không đủ chứng minh p95 toàn site.
13. Thử một site mất scrape trong 15 phút. Không coi marker mất/giữ màu cũ là site khỏe; bổ sung kiểm tra freshness và phạm vi dữ liệu.
14. Lưu dashboard với descriptions: vị trí đại diện gì, tọa độ chính xác đến đâu, cách chọn unit/threshold, dữ liệu source, người có quyền xem và quy trình provisioning.

### Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng cần trình bày |
|---|---|
| Quyết định Geomap | Giải thích vì sao yếu tố “ở đâu” giúp điều tra |
| Location fields | Lat/lon đúng hệ, hoặc định danh có mapping rõ ràng |
| Data frame | Có một bản ghi/điểm phù hợp, site ID, metrics, timestamps |
| Công thức | Requests/s khác error ratio; tỷ lệ có mẫu số đúng |
| Marker encoding | Size, color, label, tooltip có đơn vị/ý nghĩa khác nhau |
| Missing data | Biết phát hiện site không có tọa độ, No data, giá trị cũ |
| Drilldown | Chuyển từ site → Time series → Loki → Tempo đúng time range |
| Vận hành và riêng tư | Chỉ dùng tọa độ được phép công bố, quyền/tenant và retention phù hợp |

## 13. Tự kiểm tra kiến thức

1. Một bảng chỉ có `site_id="hcm-edge"` và `request_rate` nhưng không có lat/lon. Có vẽ Geomap ngay không? Cần thêm dữ liệu gì?
2. Phân biệt **tọa độ lat/lon**, **geohash**, **country code có lookup** và **định danh site nội bộ**.
3. Một marker tại tâm quốc gia có chứng minh người dùng đang ở đúng điểm tọa độ đó không?
4. Vì sao không thể so ba site bằng trung bình đơn giản ba `error_ratio` để suy ra tỷ lệ lỗi cả hệ thống?
5. Query trả 60 timestamps/site nhưng bản đồ cần một trạng thái hiện tại. Nên xác định quy tắc tổng hợp nào?
6. Nếu marker mất sau khi đổi `environment`, bạn kiểm tra điều gì trước khi tuyên bố site đã ngừng hoạt động?
7. Nếu log chứa `trace_id` nhưng không có vị trí, có thể dùng trace ID như lat/lon không?
8. Vì sao heatmap số log ERROR không tự là heatmap xác suất HTTP 5xx?

**Gợi ý:** (1) cần mapping `site_id` sang vị trí; (2) chỉ lat/lon và geohash mang thông tin hình học, lookup phụ thuộc danh mục chuẩn được hỗ trợ, site ID cần dimension; (3) không; (4) mẫu số khác nhau; (5) Instant/Reduce có kiểm soát và độ tươi; (6) labels, quyền, time range, ingest, join; (7) không; (8) một request có thể tạo nhiều log, cần tổng request cùng vùng.

## 14. Ghi nhớ

**Geomap chỉ nên dùng khi vị trí địa lý là thành phần có ý nghĩa của câu hỏi vận hành và dữ liệu có khả năng ánh xạ đến vị trí một cách kiểm chứng được.** Có thể dùng tọa độ WGS84, geohash, mã địa lý được lookup hỗ trợ hoặc định danh nội bộ đã JOIN với bảng vị trí. Một marker là điểm đại diện cho site, vùng hay client theo **định nghĩa dữ liệu**, không phải bằng chứng về tọa độ chính xác của mọi request. Muốn đọc bản đồ đúng, phải giữ rõ **đơn vị, mẫu số, time range, độ chính xác, độ tươi, mức sampling và quyền riêng tư**. Kết hợp Geomap với Time series, Table, Explore, Logs và Tempo Trace view giúp đi từ câu hỏi “ở đâu bất thường?” sang “bất thường xảy ra khi nào, ảnh hưởng đến ai và tín hiệu nào giải thích được?” mà không nhầm vị trí hiển thị với nguyên nhân sự cố.
