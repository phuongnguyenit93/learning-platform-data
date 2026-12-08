# Chọn lớp bản đồ và cách biểu diễn giá trị theo vị trí

## 1. Mục tiêu: dùng bản đồ để trả lời câu hỏi có yếu tố địa lý

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Ở chương **Trực quan chuyên biệt**, bài này tập trung vào **Geomap**: chọn lớp bản đồ (*map layer*) và mã hóa số liệu theo vị trí mà không khiến người xem nhầm lẫn giữa khu vực, mật độ, số lượng và mức độ ảnh hưởng.

Ví dụ: hệ thống checkout phục vụ nhiều khu vực. Khi tỷ lệ lỗi tăng, kỹ sư cần biết **khu vực nào phát sinh nhiều lỗi**, **khu vực nào có tỷ lệ lỗi cao** và **sự cố có tập trung theo vùng hay xảy ra đồng thời ở nhiều nơi**. Bản đồ giúp nhận diện phân bố không gian, nhưng **không thay thế một Time series cho chiều thời gian hoặc Table cho thứ hạng chính xác**.

Sau bài học, bạn có thể:

1. Phân biệt **basemap** (nền địa lý) với **lớp dữ liệu** như markers, heatmap hoặc GeoJSON, và chọn lớp theo câu hỏi vận hành.
2. Chuẩn bị dữ liệu **latitude/longitude, geohash, location lookup hoặc hình học GeoJSON** theo khả năng datasource và phiên bản Grafana.
3. Chọn đúng biến thị giác **kích thước, màu, độ đậm/mật độ, tooltip và legend** cho count, rate, tỷ lệ và latency.
4. Tránh các lỗi nguy hiểm: **đổi lat/lon, đánh đồng tâm vùng với vị trí chính xác, tô màu tỷ lệ không có mẫu số, hiểu heatmap như số lượng tuyệt đối**, hoặc đếm trùng khi join metadata địa lý.
5. Dùng **Explore, Panel Inspect, data links** để đi từ hotspot trên bản đồ sang metrics Prometheus, logs Loki và traces Tempo.
6. Kiểm tra **quyền riêng tư, nguồn tile, hiệu năng và tính ổn định của vị trí** trước khi chia sẻ dashboard.

**Phạm vi:** Grafana Geomap là một visualization; tên lớp và tùy chọn phụ thuộc phiên bản, plugin, datasource và cấu hình triển khai. Các ví dụ dưới đây dùng khả năng cốt lõi của bản đồ và ghi rõ khi một lớp nâng cao chỉ dùng được **nếu môi trường hỗ trợ**. Không mặc định mọi bản cài Grafana có sẵn cùng danh sách lớp, dịch vụ bản đồ hoặc khả năng tô polygon theo metric.

## 2. Khi nào bản đồ có ích và khi nào không nên dùng?

Bản đồ hữu ích khi **vị trí thực sự giải thích khác biệt của dữ liệu**. “Service A chậm hơn service B” có thể chỉ cần bảng hoặc biểu đồ thời gian; “các requests từ một khu vực có độ trễ cao hơn vùng khác” mới có lý do đưa lên bản đồ.

| Câu hỏi | Cách trình bày khởi đầu | Lý do |
| --- | --- | --- |
| Khu vực nào phát sinh nhiều HTTP 5xx trong 15 phút? | **Markers** theo vùng; kích thước theo số lỗi | Dễ tìm vị trí và so mức ảnh hưởng tuyệt đối |
| Khu vực nào có **tỷ lệ lỗi 5xx** cao? | **Markers** tô màu theo tỷ lệ + tooltip có mẫu số | Màu thể hiện ngưỡng; không đánh đồng 10/100 với 1/1 |
| Các sự kiện/người dùng tập trung ở vùng nào? | **Heatmap** nếu dữ liệu điểm và độ dày mẫu phù hợp | Thể hiện mật độ/phân bố tương đối, không phải số lượng chính xác từng điểm |
| Cần tô một tỉnh/quốc gia theo chỉ số tổng hợp? | Lớp **GeoJSON/polygon** nếu phiên bản có và có hình học/khóa ghép đáng tin | Thể hiện phạm vi địa lý; phải kiểm soát hiệu ứng diện tích |
| Muốn xem một tuyến giao vận hoặc các liên kết vùng? | **Route/Network** nếu lớp tương ứng được hỗ trợ và dữ liệu có ý nghĩa tuyến/liên kết | Vị trí hai đầu và giá trị đường nối phải là dữ liệu thật |
| Khu vực nào đứng đầu theo p95 latency, bất kể vị trí? | **Table** hoặc Bar chart, bổ sung Geomap nếu cần | Xếp hạng chính xác tốt hơn trên bảng |
| Error rate tăng từ phút nào sau deploy? | **Time series**, thêm bản đồ chỉ để phân tích theo vùng | Bản đồ tĩnh không cho thấy đầy đủ diễn biến thời gian |

**Quy tắc quyết định:** nếu bỏ vị trí mà câu hỏi vẫn được trả lời đầy đủ, không nhất thiết phải dùng Geomap. Một bản đồ với nhiều điểm màu sắc có thể đẹp nhưng khó đọc hơn một bảng có thứ tự, mẫu số và đơn vị rõ ràng.

## 3. Kiến trúc của Geomap: nền bản đồ và lớp dữ liệu

Một visualization Geomap có hai ý niệm quan trọng:

- **Basemap (lớp nền):** cung cấp đường bờ biển, biên giới, địa hình, tên địa danh và ngữ cảnh địa lý. Nền có thể sử dụng bản đồ dạng tile hoặc một nhà cung cấp khác được cấu hình; lựa chọn cụ thể phụ thuộc cài đặt, giấy phép và chính sách mạng.
- **Data layers (lớp dữ liệu):** vẽ thông tin của bạn lên trên nền: các **điểm (markers)**, vùng mật độ **heatmap**, hình học **GeoJSON** hoặc các kiểu tuyến/liên kết nếu bản Grafana hỗ trợ.

```mermaid
flowchart TD
    A["Datasource: Prometheus / Loki / SQL / Tempo"] --> B["Query ra số liệu có time range và khóa vùng"]
    C["Bảng metadata tọa độ hoặc hình học địa lý"] --> D["Ghép đúng khóa vị trí"]
    B --> D
    D --> E["Grafana data frames"]
    E --> F{"Muốn thể hiện điều gì?"}
    F -->|"Điểm và giá trị cụ thể"| G["Marker layer: vị trí, màu, kích thước"]
    F -->|"Mật độ các sự kiện"| H["Heatmap layer: điểm, trọng số nếu hỗ trợ"]
    F -->|"Phạm vi vùng"| I["GeoJSON/polygon layer nếu hỗ trợ"]
    G --> J["Geomap + basemap + tooltip + data links"]
    H --> J
    I --> J
    J --> K["Explore/Inspect để kiểm chứng và drill down"]
```

**Basemap không tính metric**. Đổi nền từ sáng sang tối hoặc đổi nguồn tile không làm PromQL truy vấn khác đi. Ngược lại, đổi lớp marker thành heatmap làm thay đổi **cách cảm nhận dữ liệu**, ngay cả khi query không đổi.

### 3.1. Các chức năng lớp không luôn có mặt ở mọi phiên bản

**Markers** và **Heatmap** là hai kiểu phổ biến khi làm việc với dữ liệu điểm của Geomap. Các lớp **GeoJSON**, **Route**, **Network**, **Night/Day** hoặc tích hợp bản đồ đặc thù có thể có mặt hoặc thay đổi tên/cấu hình tùy phiên bản, plugin và tính năng. Nếu không thấy một lớp trong editor, **không tự cài plugin lạ trên hệ thống sản xuất**; kiểm tra khả năng bản đang chạy và dùng phương án tương đương được tổ chức phê duyệt.

### 3.2. Nhiều lớp trên một bản đồ

Nếu bản Grafana hỗ trợ thêm nhiều data layers, một cách bố trí dễ hiểu là:

- Basemap nền sáng có độ tương phản vừa đủ.
- Marker **kích thước theo số requests** và **màu theo tỷ lệ lỗi**.
- Một lớp ranh giới vùng GeoJSON chỉ để tạo ngữ cảnh (nếu có), **không che markers**.
- Tooltip chỉ hiển thị các trường giúp kiểm tra: tên vùng, requests, errors, error rate, time range và đơn vị.

Quá nhiều lớp cùng màu đậm hoặc nhiều legend không thống nhất có thể khiến người xem nhầm ý nghĩa của một điểm. Trong Grafana, mỗi layer có thể có lựa chọn dữ liệu và cấu hình riêng; hãy kiểm tra từng layer thực sự lấy những fields nào.

## 4. Chuẩn bị trường vị trí: tọa độ, geohash, lookup và GeoJSON

Grafana cần một cách xác định **đối tượng địa lý**. Các lựa chọn phụ thuộc vào loại lớp và dữ liệu.

| Cách định vị | Đầu vào minh họa | Dùng khi nào | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Latitude + longitude** | `latitude=10.8231`, `longitude=106.6297` | Có tọa độ điểm hoặc tâm vùng đáng tin | Kiểu numeric, thứ tự hai cột, hệ tọa độ |
| **Geohash** | Một chuỗi geohash hợp lệ được nguồn dữ liệu tạo | Nguồn đã mã hóa ô/điểm bằng geohash | Độ chính xác geohash và lớp/phiên bản hỗ trợ |
| **Location lookup** | Mã vị trí trong danh mục hỗ trợ | Chỉ có mã country/region tương thích với bộ lookup | Mã thực sự được nhận diện; độ chính xác vị trí đại diện |
| **GeoJSON** | Hình học `Point`, `Polygon`, `MultiPolygon` với properties | Cần ranh giới hoặc hình học tùy chỉnh | GeoJSON đúng chuẩn, khóa join, quyền tải dữ liệu và bản Grafana hỗ trợ |

Với cặp latitude/longitude thông dụng, dùng **WGS 84 / EPSG:4326** khi nguồn dữ liệu và lớp yêu cầu tọa độ địa lý theo độ thập phân:

- `latitude` (vĩ độ) trong khoảng **−90 đến +90**.
- `longitude` (kinh độ) trong khoảng **−180 đến +180**.
- Trong tọa độ **GeoJSON**, thứ tự là **[longitude, latitude]**, **không phải** [latitude, longitude].
- Một giá trị `null` hoặc ngoài miền hợp lệ phải được đánh dấu là **không định vị được**. Không tự gán `(0, 0)` thay cho vị trí bị thiếu: điểm đó nằm ngoài khơi Tây Phi, gây hiểu nhầm về phân bố.
- Kiểm tra giá trị thô bằng **Inspect → Data**, không suy rằng một điểm “gần Việt Nam” đã chắc chắn đúng tọa độ.

Ví dụ một GeoJSON **điểm** có cấu trúc hợp lệ (chỉ minh họa hình dạng, không khẳng định Grafana sẽ tự ánh xạ mọi property lên màu/kích thước):

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": {
        "region": "hcm",
        "requests": 30000,
        "errors_5xx": 600,
        "error_pct": 2.0
      },
      "geometry": {
        "type": "Point",
        "coordinates": [106.6297, 10.8231]
      }
    }
  ]
}
```

**Quan trọng:** thành phố/tâm vùng đại diện không phải tọa độ của từng request. Nếu một marker đặt tại trung tâm TP.HCM vì mọi requests có label `region=hcm`, nó biểu diễn **một phép tổng hợp cho khu vực**, không chứng minh các requests xảy ra đúng điểm đó.

## 5. Bộ dữ liệu mẫu nhất quán: sự cố checkout theo khu vực

Giả sử toàn bộ response events của checkout trong **15 phút**, cùng environment `prod`, được quy về bốn vùng. Vị trí dưới đây là **tọa độ đại diện gần trung tâm các thành phố**, không phải vị trí người dùng, data center hoặc thiết bị cụ thể.

| region | latitude | longitude | requests (15m) | errors_5xx (15m) | 5xx rate (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| hanoi | 21.0285 | 105.8542 | 12.000 | 120 | 1,0 |
| danang | 16.0544 | 108.2022 | 1.000 | 100 | 10,0 |
| hcm | 10.8231 | 106.6297 | 30.000 | 600 | 2,0 |
| singapore | 1.3521 | 103.8198 | 8.000 | 24 | 0,3 |
| **Tổng** | — | — | **51.000** | **844** | **≈ 1,65** |

Công thức trên từng vùng là:

```text
error_pct(region, 15m)
    = 100 × errors_5xx(region, 15m) / requests(region, 15m)

hcm:    100 × 600 / 30000 = 2,0%
danang: 100 × 100 / 1000  = 10,0%
```

Hai mục tiêu điều tra có thể dẫn tới hai cách chọn marker khác nhau:

- **Mức ảnh hưởng tuyệt đối:** `hcm` có **600 lỗi** và nhiều requests nhất; một marker có **kích thước theo errors_5xx** sẽ nổi bật ở đây.
- **Rủi ro tương đối:** `danang` có **10% lỗi**, cao nhất; một marker có **màu theo error_pct** sẽ làm khu vực này đáng chú ý.

Nếu chọn **kích thước theo số lỗi**, **màu theo tỷ lệ lỗi**, tooltip phải hiển thị cả **errors_5xx và requests** để người xem hiểu vì sao `hcm` to hơn nhưng `danang` có màu cảnh báo mạnh hơn.

**Không nên chỉ hiển thị “10%” mà giấu số mẫu**: tỷ lệ 1 lỗi trên 10 requests cũng là 10%, nhưng mức ảnh hưởng và độ ổn định thống kê khác rất nhiều.

### 5.1. Tỷ lệ lỗi toàn hệ thống phải tính theo tổng tử/mẫu

Với dữ liệu mẫu:

```text
total_errors = 120 + 100 + 600 + 24 = 844
total_requests = 12000 + 1000 + 30000 + 8000 = 51000
global_error_pct = 100 × 844 / 51000 ≈ 1,65%
```

**Không lấy trung bình đơn giản** các tỷ lệ `1%`, `10%`, `2%`, `0,3%` để suy ra tỷ lệ lỗi toàn hệ thống. Tỷ lệ tổng phải lấy **tổng errors chia tổng requests**. Khi dùng heatmap hoặc choropleth, nguyên tắc về mẫu số vẫn giữ nguyên.

## 6. Marker layer: vị trí, kích thước, màu và tooltip

Với một hàng dữ liệu cho mỗi vùng, **marker** thường là điểm khởi đầu dễ hiểu nhất.

| Kênh hiển thị | Field nên dùng | Ý nghĩa | Lưu ý |
| --- | --- | --- | --- |
| **Vị trí** | `latitude` và `longitude` | Vùng đại diện trên bản đồ | Không coi centroid là vị trí chính xác của từng sự kiện |
| **Kích thước** | `errors_5xx` hoặc `requests` | Độ lớn tuyệt đối trong cùng khoảng | Dải kích thước cần giới hạn để điểm lớn không che điểm khác |
| **Màu** | `error_pct` hoặc `p95_latency_ms` | Mức độ theo ngưỡng hoặc thang liên tục | Ngưỡng/đơn vị phải gắn với SLI thật |
| **Tooltip** | `region`, `requests`, `errors_5xx`, `error_pct`, thời gian | Cho phép người đọc xác minh nội dung marker | Nêu thời gian, mẫu số, vùng đại diện |
| **Data link** | `region`/`service`/`environment` | Đi tới dashboard chi tiết hoặc Explore | Truyền đúng filter/time range, tránh ID nhạy cảm |

Ví dụ bảng thực hành:

- **Marker size = số HTTP 5xx trong 15 phút**; cỡ lớn gợi ý nhiều lỗi ảnh hưởng, nhưng không nhất thiết tỷ lệ cao.
- **Marker color = 5xx rate (%)**; có thể thử ngưỡng minh họa: `<1%` thấp, `1–5%` cần xem xét, `≥5%` cao. Đây **không phải SLO chuẩn**, phải dùng ngưỡng tổ chức thực tế.
- **Tooltip = “Da Nang — 100 5xx / 1.000 requests (10%), Last 15m”**.

Không sử dụng cùng một legend màu nhưng trộn marker tô theo `req/s` và marker tô theo `%` trong một nhóm mà không phân biệt. Nếu có layer override, field unit của mỗi lớp phải được kiểm tra.

### 6.1. Kích thước điểm không phải diện tích có ý nghĩa tuyệt đối

Nhiều renderer ánh xạ **giá trị dữ liệu** sang **bán kính hoặc kích thước pixel**, có thể dùng min/max hoặc thuật toán scale khác nhau. Một vòng tròn đường kính lớn gấp đôi không chắc đại diện chính xác **gấp đôi số lỗi**. Nếu muốn so sánh các giá trị chính xác, cho tooltip và Table đi kèm.

Ngoài ra, `600 lỗi` của hcm và `100 lỗi` của danang là counts trong một **cửa sổ 15 phút**, không phải tốc độ `600 req/s` hay `100 req/s`. Nên đặt tên kích thước là **5xx count (15m)**.

### 6.2. Nhiều markers trùng tọa độ

Nếu bạn gửi một hàng cho mỗi `(region, service, status)` nhưng cùng centroid, Geomap có thể vẽ nhiều markers chồng nhau. Người xem chỉ thấy marker trên cùng và nghĩ một số service biến mất.

Có các cách xử lý:

1. **Tổng hợp đúng grain ở query**, ví dụ một hàng mỗi region khi mục tiêu là lỗi toàn checkout.
2. **Lọc service bằng dashboard variable**, tránh vẽ tất cả lên cùng centroid.
3. Chọn một kiểu hiển thị nhiều lớp/phân nhóm được phiên bản hỗ trợ nếu cần.
4. Dùng **Table** chi tiết theo service/region bên cạnh Geomap, không ép mọi metric vào một marker.

Không dịch chuyển tọa độ ngẫu nhiên cho các dữ liệu quan trọng mà không ghi rõ, vì có thể khiến người đọc hiểu sai vị trí thực.

## 7. Heatmap layer: mật độ không đồng nghĩa số lượng của từng điểm

**Heatmap địa lý** thường biểu diễn **mật độ hoặc cường độ phân bố của các điểm** bằng màu/độ đậm. Nó phù hợp với dữ liệu có nhiều sự kiện phân bố theo không gian, chẳng hạn tần suất telemetry event theo khu vực nhỏ trong một khung thời gian.

Điểm khác với marker:

- Marker cho phép hỏi **giá trị của một vùng cụ thể là bao nhiêu?** (xem tooltip từng điểm).
- Heatmap giúp hỏi **vùng nào có sự tập trung sự kiện hơn tương đối với các vùng khác?**
- Kích thước vùng nóng có thể phụ thuộc **radius/kernel, zoom, weights và cách tổng hợp** của lớp. Một “vệt nóng” không tự là ranh giới địa lý thật.
- Nếu mỗi region chỉ có một centroid nhưng giá trị `errors_5xx` lớn, heatmap **không có trọng số** có thể coi mỗi centroid như **một điểm**, khiến vùng `600 lỗi` không mạnh gấp sáu lần vùng `100 lỗi`. Nếu phiên bản hỗ trợ **weight field**, hãy kiểm tra nó đang dùng `errors_5xx` hay chỉ đếm số điểm.

**Ví dụ diễn giải sai:** một thành phố có nhiều request logs được gửi đến Loki có thể hiện “nóng” trên heatmap, nhưng đó có thể chỉ do **nhiều traffic**, không phải **tỷ lệ lỗi cao**. Nếu muốn bản đồ rủi ro theo tỷ lệ, cần tính `errors / requests` theo cùng grain và đưa vào encoding được hỗ trợ; heatmap của mật độ log lines không tương đương tỷ lệ lỗi SLO.

### 7.1. Radius và zoom làm thay đổi cảm nhận

Ở mức zoom xa, các hotspot có thể hòa vào nhau. Ở zoom gần, cùng dữ liệu có thể chia thành nhiều vùng nóng nhỏ. Nếu người xem dùng heatmap để so sánh trước và sau sự cố, hãy giữ **cùng time range, cùng định nghĩa điểm/weight và cấu hình layer**, rồi kiểm tra độ nhạy theo zoom.

Heatmap có thể cho biết “chỗ nào dày”, nhưng **khó thể hiện mẫu số và giá trị chính xác**. Một Table `region, requests, errors, error_pct` nên đi kèm nếu quyết định dựa trên ngưỡng hoặc mức ảnh hưởng thật.

## 8. GeoJSON và lớp ranh giới: dùng màu cho vùng chứ không chỉ điểm

Nếu phiên bản Grafana hoặc plugin hỗ trợ **GeoJSON layer**, bạn có thể cung cấp hình học địa lý như `Polygon`/`MultiPolygon` để biểu diễn ranh giới quốc gia, tỉnh, cụm mạng hoặc khu vực do tổ chức định nghĩa. Một lớp như vậy hữu ích khi câu hỏi được xác định **theo một đơn vị hành chính/vùng phủ cụ thể**, chứ không phải vị trí điểm.

Một bài toán tô vùng theo số liệu (thường gọi là *choropleth*) cần các thành phần:

1. **Hình học polygon** được phê duyệt và biết hệ tọa độ, thời điểm cập nhật.
2. **Khóa vùng ổn định** trong polygon properties, ví dụ `region_id`.
3. **Số liệu tổng hợp cùng khóa** và cùng thời gian, ví dụ `errors_5xx` hoặc `error_pct`.
4. **Cơ chế ghép dữ liệu–hình học và tạo style** được lớp/phiên bản hỗ trợ. Không mặc định mọi GeoJSON layer tự động lấy các field từ query để tô polygon theo giá trị.
5. **Legend, no-data color và tooltip** làm rõ giá trị, mẫu số và tập địa lý.

Lỗi thường gặp là một hệ thống dùng tên `Ho Chi Minh City`, hệ thống khác dùng `HCMC`, còn GeoJSON ghi `Thành phố Hồ Chí Minh`. Join theo tên có thể bỏ mất vùng hoặc ghép nhầm. Nên dùng **ID chuẩn hóa** và kiểm tra unmatched regions trước khi tô bản đồ.

### 8.1. Diện tích vùng là một “biến thị giác” dễ gây lệch

Nếu hai vùng có **100 lỗi** như nhau nhưng một vùng chiếm diện tích bản đồ rất lớn, tô cùng màu có thể khiến vùng lớn có vẻ ảnh hưởng nặng hơn vì nó chiếm nhiều pixel hơn. Ngược lại, một vùng đô thị rất nhỏ có tỷ lệ lỗi cao có thể khó nhìn thấy.

Để tránh:

- Dùng **tỷ lệ/giá trị chuẩn hóa** phù hợp khi câu hỏi về rủi ro tương đối, nhưng **hiển thị cả mẫu số**.
- Bổ sung **Table hoặc marker** cho các vùng nhỏ quan trọng.
- Giải thích ranh giới mô tả điều gì: nơi request xuất phát, nơi server đặt, vùng khách hàng hay vùng quản trị.
- Không suy từ **diện tích polygon** ra số người dùng hoặc số request nếu không có dữ liệu tương ứng.

## 9. Route và Network: chỉ vẽ đường khi dữ liệu có quan hệ thật

Một số phiên bản Grafana/lớp bổ sung cho phép vẽ **route/path** hoặc **network links** giữa các vị trí. Đây có thể hữu ích với tuyến vận chuyển, đường dữ liệu giữa các vùng, hoặc đường đi được instrument rõ ràng.

Điều kiện tiên quyết:

- Có **điểm đầu–điểm cuối** hoặc dãy tọa độ thực sự mô tả tuyến/kết nối.
- Có **hướng, thời gian và loại giá trị** phù hợp: bytes/s trên link, latency giữa hai vùng, số request đi qua một tuyến.
- Hướng mũi tên, độ dày, màu và legend **không được ngầm diễn giải thành dòng dữ liệu thực nếu query chỉ biết hai vùng có lỗi tương quan**.
- Cùng một cặp điểm có thể có **hai chiều traffic** khác nhau; gộp hai chiều sẽ mất ngữ nghĩa.

**Không suy ra network route từ một trace Tempo** trừ khi telemetry thực sự cho biết những vị trí hoặc kết nối ấy. Một trace chứa spans của các service không đủ để chứng minh các request đi qua một tuyến địa lý nhất định; dịch vụ có thể được đặt ở nhiều vùng và traffic được cân bằng động.

Nếu bản Grafana đang chạy không cung cấp layer phù hợp, Table/Time series cùng sơ đồ kiến trúc được kiểm chứng có thể tốt hơn một đường kẻ đoán mò.

## 10. Chuẩn bị dữ liệu địa lý trước khi vào Grafana

Nhiều nguồn observability **không tự mang tọa độ**:

- **Prometheus** thường cung cấp labels như `service`, `cluster`, `region`, `zone`; label `region` là **tên hoặc mã vùng**, không phải tọa độ.
- **Loki** lưu log events, timestamps và stream labels; nếu log có địa chỉ IP hoặc region, việc chuyển sang tọa độ cần pipeline enrichment, metadata và kiểm soát quyền riêng tư.
- **Tempo** lưu trace/span attributes; một span có `cloud.region` có thể giúp phân nhóm theo vị trí vùng cloud, nhưng không phải GPS của người dùng.
- **SQL/warehouse** thường thuận tiện để ghép một bảng dimension `region → latitude/longitude` và tổng hợp các sự kiện theo cùng khóa.

```mermaid
flowchart LR
    A["Metrics hoặc events theo region_id"] --> C["Tổng hợp cùng time range"]
    B["Metadata region_id → latitude, longitude"] --> D["Join một-một theo region_id"]
    C --> D
    D --> E["Một hàng cho mỗi region trong query kết quả"]
    E --> F["Geomap markers + Table chi tiết"]
    F --> G["Data link sang Explore, Logs, Traces"]
```

**Độ hạt (grain) phải đúng:** nếu query metrics theo `(region, service)` nhưng bảng location có **nhiều hàng cho cùng region**, phép join một–nhiều có thể nhân counts và làm sai cả màu/kích thước marker. Ngược lại, nếu vị trí lookup không có region mới, hàng bị mất có thể khiến bản đồ trông “ít lỗi hơn” dù query gốc còn đủ dữ liệu.

### 10.1. Chọn rõ loại vị trí đại diện

Một nhãn `region="hcm"` có thể có ít nhất ba ý nghĩa:

1. **Vùng phục vụ của khách hàng** – gần khu vực người dùng.
2. **Vùng đặt hạ tầng** – nơi cluster/server xử lý request.
3. **Vùng phân loại vận hành** – một nhóm quản trị, có thể không trùng ranh giới vật lý.

Nếu dùng điểm đại diện cho khu vực **khách hàng** để kết luận “datacenter ở hcm bị lỗi”, đó là suy luận sai. Dashboard nên ghi rõ **“Regional request origin (aggregated centroid)”** hoặc **“Serving cluster region”** tùy định nghĩa thật. Vị trí chính xác của từng người dùng thường không cần thiết và có thể không được phép lưu.

## 11. SQL ví dụ: một hàng mỗi vùng, cùng cửa sổ và mẫu số

Giả sử có hai bảng PostgreSQL **minh họa** (không phải schema mặc định của Grafana):

- `http_request_events(event_time, environment, region_id, status_code, duration_ms)` – một hàng cho **một HTTP response hoàn tất**, được ghi nhận nhất quán.
- `region_centroids(region_id, latitude, longitude, display_name)` – **mỗi region_id có đúng một hàng** tọa độ đại diện WGS84 và được quản trị đúng.

Truy vấn cho **Format: Table**, trong time range Grafana đang chọn:

```sql
WITH per_region AS (
  SELECT
    region_id,
    COUNT(*) AS requests,
    COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) AS errors_5xx,
    percentile_cont(0.95) WITHIN GROUP (
      ORDER BY duration_ms
    ) AS p95_duration_ms
  FROM http_request_events
  WHERE $__timeFilter(event_time)
    AND environment = 'prod'
  GROUP BY region_id
)
SELECT
  r.region_id AS region,
  l.display_name,
  l.latitude,
  l.longitude,
  r.requests,
  r.errors_5xx,
  ROUND(100.0 * r.errors_5xx / NULLIF(r.requests, 0), 2)
    AS error_pct,
  r.p95_duration_ms
FROM per_region AS r
JOIN region_centroids AS l
  ON l.region_id = r.region_id
ORDER BY r.errors_5xx DESC, r.region_id ASC;
```

**Đọc đúng kết quả:**

- `requests` và `errors_5xx` là **counts trong toàn time range được chọn**, không phải req/s.
- `error_pct` là tỷ lệ 5xx trên **tổng responses cùng region trong cùng khoảng**; dùng unit `Percent (0–100)`.
- `p95_duration_ms` là phân vị của **raw event durations trong vùng**, không phải trung bình các p95 của nhiều service.
- `latitude`, `longitude` đến từ **bảng metadata centroid**, không phải vị trí chính xác từng request.
- `JOIN` có thể loại region không tìm thấy trong metadata. Để kiểm tra dữ liệu bị thiếu, so sánh số regions trước/sau join; có thể dùng `LEFT JOIN` trong một truy vấn chẩn đoán để thấy các trường tọa độ null và sửa metadata.
- Bộ dữ liệu mẫu ở phần 5 được giả định đã qua quá trình tổng hợp và join tương tự.

Nếu dữ liệu nguồn không có rows khi không có traffic, SQL sẽ **không tự tạo một marker `0 requests`** cho vùng ấy. Để nhận biết “vùng không có dữ liệu”, cần danh sách các vùng kỳ vọng và logic left join/đánh dấu `NO_DATA` rõ ràng, không tự điền tọa độ/giá trị 0.

### 11.1. Lọc tọa độ hợp lệ

Trước khi vẽ, kiểm tra:

- `latitude BETWEEN -90 AND 90` và `longitude BETWEEN -180 AND 180` khi không null.
- Không có sentinel `0,0` hoặc `999` được dùng làm tọa độ “không biết”.
- `region_id` không trùng trong `region_centroids`.
- Vị trí metadata đúng **ý nghĩa nghiệp vụ**, không chỉ “gần địa danh” trên bản đồ.
- Thời điểm cập nhật metadata phù hợp khi vùng dịch vụ hoặc hạ tầng thay đổi.

Với dữ liệu có độ chính xác thấp (chỉ có country code), không nên tự tạo tọa độ GPS giả để biểu diễn như điểm chính xác.

## 12. Prometheus: metric có label region chưa đủ để vẽ bản đồ

Nếu Prometheus có counter giả định `http_requests_total` với labels `environment`, `region`, `status`, bạn có thể tính số responses tăng trong 15 phút:

```promql
sum by (region) (
  increase(
    http_requests_total{environment="prod"}[15m]
  )
)
```

Và số 5xx:

```promql
sum by (region) (
  increase(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[15m]
  )
)
```

Tỷ lệ 5xx (%) tính theo cùng region:

```promql
100 *
sum by (region) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (region) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

**Cảnh báo về cửa sổ:** `increase(...[15m])` cho **số ước tính trong 15 phút**; `rate(...[5m])` cho **tỷ lệ gần 5 phút cuối** khi được đánh giá Instant. Không gắn nhãn cả hai là “15-minute error rate”. Để vẽ bản đồ kết quả tổng hợp cuối khoảng, chế độ **Instant** có thể thích hợp hơn một **Range query trả nhiều timestamps** khi mỗi marker chỉ cần một giá trị mỗi region.

Các câu này **không có latitude/longitude**. Để Geomap vẽ chính xác, phải bổ sung **metadata vị trí** bằng join đáng tin (ở tầng lưu trữ/query, qua transformations được kiểm tra) hoặc dùng cơ chế **location lookup** có sẵn nếu mã region của bạn thực sự được hỗ trợ. Không mặc định một chuỗi `region="ap-southeast-1"` được Grafana tự hiểu thành tọa độ chính xác của AWS region.

### 12.1. Thiếu series 5xx và số traffic bằng 0

Nếu exporter chỉ sinh series 5xx khi có lỗi, `sum by(region)` ở tử có thể **không trả region** dù tổng traffic còn có dữ liệu. Phép chia khi ấy không tự cho kết quả 0%. Cần thiết kế instrumentation/quy tắc xử lý missing numerator sao cho không đánh đồng “không có lỗi” với “mất telemetry”.

Khi không có traffic, tỷ lệ `0/0` **không xác định**. Một marker màu xanh 0% ở khu vực không còn dữ liệu là tín hiệu nguy hiểm. Có thể dùng một lớp/indicator riêng cho **data freshness**, time range và số mẫu.

## 13. Loki và Tempo: thêm vị trí một cách có trách nhiệm

### 13.1. Loki: vị trí của logs không tự là nơi người dùng gặp lỗi

Ví dụ LogQL đếm các log lines chứa `timeout` theo label `region`, giả định labels đã tồn tại:

```logql
sum by (region) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [15m]
  )
)
```

Kết quả là **số log lines**, không phải số request thất bại. Nếu mỗi retry tạo ba dòng log, marker theo số log có thể lớn hơn những gì request SLI mô tả. Region có thể phản ánh **nơi pod chạy**, không phải vị trí của client.

Một bước làm giàu theo **GeoIP** (nếu hệ thống được phép, có nguồn IP hợp lệ và chính sách bảo mật rõ ràng) cũng chỉ tạo **vị trí ước lượng**, thường gần mức city/region, không phải địa chỉ thực hay GPS. IP của proxy, VPN, CDN hoặc NAT có thể khác nơi người dùng thực ở. Không mặc định địa chỉ IP thuộc quyền được công bố dưới dạng vị trí trên dashboard công khai.

### 13.2. Tempo: trace không có bản đồ địa lý mặc định

Traces/spans trong Tempo có thể chứa `service.name`, `cloud.region` hoặc metadata vùng do instrumentation cung cấp. Nhưng **vị trí các spans** không tự hình thành đường tuyến địa lý của một request. Nếu hệ thống có trace/span metrics theo region và bảng metadata phù hợp, có thể tổng hợp **số traces/spans đã được quan sát** lên bản đồ, với điều kiện hiểu chính sách **sampling**.

Một hot region trong tập traces sampled **không tự tương đương** vùng có tỷ lệ request lỗi cao nhất của toàn hệ thống. Dùng Tempo để **drill down** vào trace ID, xem dependency và span chậm, trong khi tỷ lệ lỗi/traffic của toàn bộ requests nên dựa vào nguồn metrics có coverage phù hợp.

## 14. Màu, kích thước, đơn vị và legend: tránh “nhiều màu nhưng ít thông tin”

### 14.1. Ba loại metric cần ba cách đọc khác nhau

| Metric | Giá trị | Đơn vị và ý nghĩa | Gợi ý hiển thị |
| --- | --- | --- | --- |
| `requests` | 30.000 | Responses **trong 15 phút** | Kích thước marker hoặc cột trong tooltip |
| `errors_5xx` | 600 | Responses lỗi **trong 15 phút** | Kích thước marker nếu ưu tiên impact |
| `error_pct` | 2,0 | **% (0–100)** của 5xx / tổng responses | Màu theo thresholds với mẫu số đi kèm |
| `p95_duration_ms` | 850 | **Mili giây** tại vùng | Màu/tooltip hoặc panel riêng; không cộng các p95 |
| `request_rate` | 300 | **Requests/giây** trong cửa sổ rate | Size/color có thể dùng, nhưng ghi rõ không phải count |
| `sample_age_seconds` | 90 | **Giây** từ mẫu mới nhất tới thời điểm kiểm tra | Tín hiệu freshness riêng, không biến mất khi lỗi 0 |

Ví dụ **ngưỡng thử nghiệm** cho `error_pct`:

- Thấp: dưới 1%.
- Cần điều tra: từ 1% đến dưới 5%.
- Cao: từ 5% trở lên.

Các ngưỡng đó **chỉ phục vụ minh họa**, không phải SLO. Nếu query đã nhân 100, ngưỡng absolute là `1` và `5`, không phải `0.01` và `0.05`. Chọn unit phần trăm 0–100 tương ứng; không nhân 100 thêm một lần khi hiển thị.

### 14.2. Kích thước, sắc độ và diện tích có thể che dấu sai lệch

- Một marker lớn không nhất thiết có **tỷ lệ lỗi cao**, nó có thể chỉ có **nhiều traffic**.
- Một vùng đậm trên heatmap không nhất thiết chứa **nhiều người dùng bị ảnh hưởng**, vì heatmap có thể dựa trên mật độ điểm.
- Polygon rộng không nhất thiết ảnh hưởng nhiều hơn polygon nhỏ.
- Khi đặt cỡ marker min/max, hai giá trị rất khác nhau có thể bị **clamp** vào kích thước tương tự; tooltip phải cho thấy số thực.
- Nếu một metric có **outlier**, thang màu liên tục có thể khiến mọi giá trị bình thường trông giống nhau. Có thể dùng thresholds đã được định nghĩa và một legend rõ.

**Không trộn đơn vị:** `errors_5xx` (count) với `error_pct` (%) không thể cộng, chia thành cùng thang số hoặc dùng chung legend không chú thích. Khi dùng nhiều layers có style khác nhau, gắn nhãn riêng.

### 14.3. Missing values phải là trạng thái nhìn thấy được

Một region không có tọa độ, không có metric hoặc mẫu số bằng 0 **không tương đương** một region có error rate bằng 0%. Nên có:

- Cờ `NO_LOCATION` khi không có tọa độ đáng tin.
- Cờ `NO_DATA` hoặc `STALE` khi thiếu telemetry hoặc số liệu quá cũ.
- Cờ `NO_TRAFFIC` khi có bằng chứng requests bằng 0 nhưng cần phân biệt ratio không xác định.
- Một **Table liệt kê các vùng kỳ vọng nhưng không có marker**, vì chúng dễ bị bỏ qua hoàn toàn trên bản đồ.

Các cờ trên là **quy ước thiết kế dữ liệu của dashboard**, không phải tên trạng thái GeoMap mặc định của Grafana.

## 15. Thời gian, dữ liệu thưa và chuyển động của bản đồ

Geomap không tự trả lời câu hỏi **“điểm nóng bắt đầu từ phút nào?”** nếu mỗi region chỉ có một hàng snapshot. Cần phân biệt:

- **Instant query / snapshot**: một kết quả cho mỗi region ở thời điểm đánh giá; phù hợp với bản đồ trạng thái hoặc tổng trong một cửa sổ xác định.
- **Range query**: nhiều mốc thời gian cho cùng region; nếu đưa thẳng tất cả vào layer markers, có thể tạo nhiều điểm chồng nhau ở cùng tọa độ.
- **Time picker**: chọn khoảng dữ liệu được truy vấn; không phải cửa sổ tính toán trong `rate(...[5m])` hoặc `increase(...[15m])` một cách tự động.
- **Auto-refresh**: chỉ cập nhật dữ liệu mà browser truy vấn được; nó không khiến logs/traces ingest nhanh hơn.

Với `requests trong last 15m`, tên panel cần ghi rõ đó là **cửa sổ trượt 15 phút**, giá trị có thể thay đổi mỗi lần refresh. Khi muốn điều tra “từ lúc nào”, người dùng nên mở một **Time series cùng region/time range** với marker đã chọn.

Nếu dữ liệu logs/traces đến muộn, marker ở khu vực có thể tạm nhỏ hoặc nhạt hơn thực tế. Không dùng một snapshot ngay tại `now` làm bằng chứng cuối cùng về mức ảnh hưởng nếu pipeline có ingestion lag đáng kể. Cân nhắc hiển thị **sample age/ingest lag** hoặc dùng time range kết thúc lùi phù hợp khi mục tiêu là số liệu đã hoàn thiện.

## 16. Chọn basemap: địa lý, khả năng truy cập và chính sách

Basemap cung cấp ngữ cảnh nhưng phụ thuộc **dịch vụ bản đồ, tiles, mạng và giấy phép**.

Khi chọn nền, kiểm tra:

| Tiêu chí | Câu hỏi cần hỏi | Vì sao quan trọng |
| --- | --- | --- |
| **Độ tương phản** | Nền có làm marker và text khó đọc không? | Nền quá đậm có thể che tín hiệu cảnh báo |
| **Chi tiết phù hợp** | Cần quốc gia, thành phố hay tuyến mạng? | Quá chi tiết làm mất trọng tâm, quá thô không định vị được |
| **Nguồn tile** | Tiles được tải từ đâu, có cho phép hệ thống truy cập không? | Air-gapped/private deployment có thể không tải được nền |
| **Giấy phép/ghi công** | Có cần attribution, API key, giới hạn sử dụng không? | Tránh vi phạm điều khoản nhà cung cấp |
| **Quyền riêng tư** | Khi tải bản đồ từ bên ngoài, có thông tin nào bị truyền ra? | Phải kiểm tra request URL, tọa độ, IP người xem và chính sách dữ liệu |
| **Độ tin cậy** | Nền có sẵn khi datasource lỗi hoặc mất Internet không? | Bản đồ trống nền không được hiểu là thiếu metric |
| **Tính nhất quán** | Có cố định style/zoom để so sánh nhiều thời điểm không? | Nền hoặc zoom thay đổi dễ gây so sánh sai |

Nhiều triển khai dùng nền bản đồ theo cấu hình Grafana (ví dụ các tile sources công khai hoặc riêng). **Không khẳng định** một nhà cung cấp nào luôn miễn phí, khả dụng, được cấp phép hoặc luôn được cài sẵn. Trước khi dùng nền ngoài, kiểm tra chính sách tổ chức và cấu hình thực tế của Geomap.

**Phân biệt lỗi nền và lỗi dữ liệu:** nếu tiles không tải được nhưng markers vẫn hiện, đó có thể là lỗi **basemap network/API key/CORS hoặc CSP**; không nhất thiết do Prometheus/Loki/Tempo không trả metric. Ngược lại, nền xuất hiện bình thường nhưng không có markers có thể do query/field mapping/coordinates.

## 17. Hiệu năng, quyền riêng tư và an toàn dữ liệu vị trí

### 17.1. Cardinality và mật độ điểm

Một bản đồ chứa 50 điểm vùng thường dễ hiểu hơn một bản đồ chứa 500.000 request events. Khi dữ liệu quá dày:

- **Aggregate theo vùng và khoảng thời gian** phù hợp ở datasource.
- Giảm số points/series theo mục tiêu; không chọn một mẫu không đại diện rồi gọi đó là phân bố thật.
- Dùng heatmap khi câu hỏi là mật độ, marker/cluster khi cần điểm cụ thể, bảng Top N khi cần ranking.
- Tránh chuyển toàn bộ logs/traces thô qua browser chỉ để vẽ nhiều markers.
- Kiểm tra **query duration, frame size, time range, refresh rate và độ trễ render**.

### 17.2. Vị trí nhạy cảm

Tọa độ chính xác có thể tiết lộ **vị trí người dùng, nhân viên, thiết bị, điểm triển khai hoặc hạ tầng nhạy cảm**. Một dashboard chia sẻ ra ngoài không nên vô tình công bố các điểm đó.

Thực hành an toàn:

1. **Dùng độ chính xác thấp nhất đủ dùng**, ví dụ vùng/tỉnh hoặc centroid được phê duyệt thay vì GPS cá nhân.
2. Áp dụng **phân quyền datasource/dashboard** và kiểm soát người có thể xem raw data, Explore, URL data links.
3. Nếu nguồn tile bên ngoài hoặc plugin gửi requests tới bên thứ ba, đánh giá **dữ liệu nào có thể lộ qua request** trước khi bật.
4. Không đưa **IP, trace ID, user ID, API key** vào tooltip hoặc URL dashboard công khai khi không cần thiết.
5. Với các vị trí chỉ được suy đoán (GeoIP, region lookup), hiển thị **mức độ ước lượng** rõ ràng; không giới thiệu đó là vị trí chính xác.
6. Tôn trọng chính sách lưu giữ và xử lý dữ liệu; không “anonymize” bằng cách chỉ đổi màu marker nếu tọa độ vẫn định danh người dùng.

## 18. Kết nối bản đồ với Explore, logs và traces để điều tra sự cố

Một bản đồ tốt là **điểm bắt đầu** chứ không phải đích cuối của điều tra.

```mermaid
flowchart TD
    A["Geomap: region=danang màu cảnh báo 10% lỗi"] --> B["Tooltip: 100 lỗi / 1000 requests, Last 15m"]
    B --> C["Table: so sánh với hanoi, hcm, singapore"]
    C --> D["Time series Prometheus: error rate, traffic, latency theo region"]
    D --> E["Explore Loki: logs checkout cùng region và time range"]
    E --> F["Tempo: trace ID được xác minh, xem spans/dependencies"]
    F --> G["Đối chiếu dữ liệu, sự kiện deploy, nguồn telemetry, kết luận"]
```

Một luồng phân tích khả thi:

1. **Chọn vùng:** tooltip của `danang` cho thấy 10% 5xx trong 15 phút, với 100 lỗi/1.000 responses.
2. **Kiểm tra quy mô:** `hcm` chỉ có 2% nhưng 600 lỗi; xác định câu hỏi là *rủi ro tỷ lệ* hay *mức ảnh hưởng tuyệt đối*.
3. **Kiểm tra thời gian:** mở Time series lọc `region=danang` để biết lỗi bắt đầu khi nào và traffic có tăng/giảm đồng thời không.
4. **Mở Explore Loki:** dùng label `region` và `service` phù hợp để tìm logs trong cùng time range. Nếu không có log, kiểm tra labels/ingest trước khi kết luận không có lỗi.
5. **Truy tìm trace Tempo:** đi từ trace ID có thật hoặc data links/derived fields được cấu hình; kiểm tra spans, thời gian và dependency chậm. Không suy rằng mọi request đều có trace nếu sampling đang bật.
6. **Xác minh:** đối chiếu query gốc, labels, mẫu số, vị trí metadata và các tín hiệu độc lập; sau khi khắc phục, kiểm tra cả **error rate, error count và data freshness**.

Khi cấu hình **data links** trên một marker hoặc bảng chi tiết, hãy truyền biến `region`, `service`, `environment` và time range theo cách phiên bản Grafana hỗ trợ. **Test thực tế từng link**: không phải mọi layer hoặc phần tử marker đều hỗ trợ cùng hành vi click/tooltip.

## 19. Thực hành trong Grafana: từ bảng số liệu đến Geomap

Bài thực hành có thể dùng PostgreSQL giả định ở phần 11, datasource hiện có trả ra các fields tương đương, hoặc bộ dữ liệu minh họa ở phần 5 để thiết kế lý thuyết. Không cần tạo mới nguồn dữ liệu hay cài plugin nếu môi trường không cho phép.

### Bước 1 — Viết câu hỏi cụ thể

Mục tiêu: **“Trong 15 phút được chọn, khu vực nào có số 5xx nhiều nhất và khu vực nào có tỷ lệ 5xx cao nhất?”** Quyết định dùng **một bản đồ marker** và **một Table** để tránh chỉ đọc màu hoặc kích thước.

### Bước 2 — Kiểm tra query trong Explore

Với SQL, chạy truy vấn ở phần 11 theo schema thật và **Format: Table** nếu plugin cho chọn. Kiểm tra mỗi `region` có đúng một hàng, `latitude`/`longitude` numeric hợp lệ, các cột `requests`, `errors_5xx` và `error_pct` đúng đơn vị. Nếu dùng Prometheus, lấy snapshot theo `region` và xác định cách bổ sung metadata tọa độ đã được quản lý.

### Bước 3 — Tạo panel Geomap

Tạo panel trên dashboard thực hành hoặc bản sao có quyền sửa. Chọn **Geomap**. Trong cấu hình lớp, chọn **Markers** nếu được hỗ trợ, chọn **Location mode = Coordinates** (hoặc tên tương đương), ánh xạ `latitude` và `longitude`. Kiểm tra markers nằm gần các vị trí đại diện của Hà Nội, Đà Nẵng, TP.HCM và Singapore.

### Bước 4 — Chọn size và color có ý nghĩa

Cấu hình **size theo `errors_5xx`** và **color theo `error_pct`** bằng các field/style controls mà phiên bản hỗ trợ. Chọn màu/thresholds minh họa; bảo đảm unit `Percent (0–100)` cho tỷ lệ. Nếu plugin không hỗ trợ mã hóa đồng thời hai fields trực tiếp như mong đợi, dùng **hai marker layers/panels tách biệt** hoặc một Table bổ trợ, không gán nhầm field.

### Bước 5 — Thử Heatmap và đọc khác biệt

Trong bản thực hành, thử chuyển sang Heatmap. Quan sát các hotspots có phản ánh **mật độ điểm** hay **trọng số errors_5xx** (nếu hỗ trợ). Ghi lại tại sao bốn centroids không phù hợp để suy mật độ request từng phố; nên tránh diễn giải hotspot như GPS khách hàng.

### Bước 6 — Thêm Table kiểm chứng

Thêm Table `region | requests | errors_5xx | error_pct`, sort giảm theo `errors_5xx`. Đối chiếu: **hcm đứng đầu theo số lỗi; danang đứng đầu theo tỷ lệ lỗi**. Thử sắp theo `error_pct` trong Table và giải thích vì sao thứ tự thay đổi mà dữ liệu bản đồ không đổi.

### Bước 7 — Kiểm tra dữ liệu thiếu và tọa độ sai

Tạm dùng một trường hợp không có tọa độ, ví dụ một region không tồn tại trong metadata **trên bản thực hành**. Mở Inspect → Data để xác định nó bị `null` hay mất hàng do join. Sửa metadata/query, **không điền mặc định (0,0)**. Thử hoán đổi latitude/longitude trên dữ liệu mô phỏng và quan sát vị trí sai; khôi phục mappings đúng sau phép thử.

### Bước 8 — Kiểm tra nền, zoom và bảo mật

Thử nền phù hợp chính sách và bảo đảm labels/markers rõ trên cả nền sáng/tối nếu có. Nếu tile không tải được, kiểm tra lỗi nền riêng với lỗi query. Rà soát tooltip, tọa độ và data links để không lộ IP cá nhân, token hoặc định danh nhạy cảm.

### Bước 9 — Drill down và lưu

Từ marker `danang` hoặc hàng trong Table, thử mở dashboard chi tiết/Explore cùng vùng và time range. Với Loki/Tempo, chỉ theo liên kết thật đã cấu hình. Sau đó lưu dashboard nếu có quyền; với dashboard được **provisioning** quản lý, sửa nguồn cấu hình/Git theo quy trình hoặc dùng bản sao được phép. Reload và kiểm tra các lớp, mappings, units, legend, vị trí và links còn đúng.

## 20. Case study: bản đồ “đỏ nhất” không phải nơi nhiều lỗi nhất

Một dashboard hiển thị bốn markers theo vùng. Marker **Đà Nẵng** được tô đỏ vì có **10% 5xx**, trong khi marker **TP.HCM** được tô vàng do chỉ **2% 5xx**. Người trực ca định ưu tiên Đà Nẵng ngay vì màu đỏ nhất.

Khi mở tooltip và Table, nhóm thấy:

- Đà Nẵng: **100 lỗi / 1.000 requests**.
- TP.HCM: **600 lỗi / 30.000 requests**.
- Hà Nội: **120 lỗi / 12.000 requests**.
- Singapore: **24 lỗi / 8.000 requests**.

Nếu mục tiêu là **giảm số request lỗi tuyệt đối**, TP.HCM đáng chú ý vì có **600 lỗi**. Nếu mục tiêu là tìm khu vực có **tỷ lệ lỗi bất thường**, Đà Nẵng cần điều tra vì 10% cao hơn các vùng khác. **Cả hai mục tiêu đều hợp lệ**, nhưng cần nói rõ tiêu chí ưu tiên.

Điều tra còn phát hiện marker của một vùng mới không xuất hiện vì query SQL dùng `INNER JOIN` mà bảng `region_centroids` chưa có mã vùng mới. Bản đồ trông ít điểm hơn không có nghĩa hệ thống ít lỗi hơn.

Nhóm khắc phục bằng cách:

1. Sửa metadata vị trí và kiểm tra các regions không ghép được trước khi hiển thị.
2. Giữ **màu theo tỷ lệ**, **kích thước theo lỗi tuyệt đối**, tooltip có **mẫu số và time range**.
3. Dùng Table và Time series để đối chiếu số, độ mới, diễn biến theo thời gian.
4. Kiểm tra logs và traces theo từng vùng, đồng thời phân biệt region phục vụ với địa lý người dùng.
5. Ghi rõ **“Điểm đánh dấu là tâm khu vực tổng hợp, không phải vị trí GPS của request”**.

**Bài học:** bản đồ truyền tải “ở đâu” rất mạnh, nhưng có thể khiến người xem đánh đồng **màu sắc, diện tích, mật độ, tỷ lệ và số lượng**. Phải chủ động mã hóa và giải thích từng đại lượng.

## 21. Lỗi thường gặp và cách sửa

| Lỗi hoặc dấu hiệu | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Đổi `latitude` và `longitude` | Marker sai lục địa hoặc biến mất | Kiểm tra miền giá trị, thứ tự và Inspect dữ liệu |
| GeoJSON dùng tọa độ `[lat, lon]` | Điểm/polygon lệch vị trí | Dùng `[longitude, latitude]` |
| Dùng `(0,0)` khi thiếu vị trí | Tạo hotspot ảo ngoài biển | Giữ `null`/NO_LOCATION và báo dữ liệu thiếu |
| Dùng centroid thành phố như GPS từng request | Khẳng định sai độ chính xác | Ghi rõ vị trí đại diện/aggregation |
| Marker to = traffic lớn nhưng được mô tả là tỷ lệ lỗi cao | Nhầm count với rate | Tách size và color, thêm tooltip mẫu số |
| Heatmap nhiều log lines được gọi “số request lỗi” | Một request phát nhiều logs | Đổi tên metric đúng log lines hoặc dùng request metrics |
| Tô tỷ lệ theo vùng mà thiếu requests | Vùng ít mẫu có thể đỏ nhất | Hiển thị tử, mẫu và cờ đủ mẫu |
| Tính trung bình các error% của regions | Tỷ lệ toàn hệ thống sai | Tổng errors / tổng requests |
| GeoJSON polygon có tên vùng không khớp | Vùng mất màu hoặc ghép sai | Join bằng mã chuẩn hóa, kiểm tra unmatched |
| Join metadata một-nhiều | Nhân hàng và số lỗi | Bảo đảm mỗi region một centroid hợp lệ |
| Cố vẽ trace như tuyến mạng địa lý | Ngụ ý một đường đi chưa được đo | Chỉ vẽ route khi có dữ liệu tuyến/đầu–cuối thật |
| Một region không có marker được xem là “0 lỗi” | Che No data/không có tọa độ | Có Table vùng kỳ vọng và tình trạng dữ liệu |
| Nền bản đồ không tải nhưng kết luận datasource lỗi | Nhầm lỗi tile với query | Kiểm tra basemap và data layers riêng |
| Màu/size dùng chung legend cho count và % | Người xem đọc sai đơn vị | Đặt tên field, thresholds, legend rõ |
| Lấy vị trí IP làm GPS chắc chắn | Sai địa lý và nguy cơ lộ thông tin | Ghi độ chính xác GeoIP, xử lý riêng tư |
| Refresh liên tục một bản đồ có nhiều điểm thô | Tăng tải datasource/UI | Tổng hợp đúng grain, đo query/render cost |

## 22. Checklist và câu hỏi tự kiểm tra

Trước khi công bố một Geomap panel, hãy xác nhận:

- [ ] **Vị trí** thực sự liên quan tới câu hỏi; nếu không, đã cân nhắc Table/Time series.
- [ ] Tôi đã phân biệt **basemap** với **data layers**.
- [ ] Mỗi lớp có mục tiêu rõ: **marker, heatmap, polygon/GeoJSON hoặc tuyến** khi được hỗ trợ.
- [ ] Tọa độ **latitude/longitude** đúng thứ tự, miền giá trị, hệ quy chiếu và độ chính xác.
- [ ] Nếu dùng **location lookup**, mã vùng thật sự được bộ lookup hỗ trợ.
- [ ] Mỗi region có **grain** dữ liệu hợp lý, không bị nhân hàng bởi join.
- [ ] **Size, color, weight và legend** ánh xạ đúng metric, đơn vị và cửa sổ thời gian.
- [ ] Tỷ lệ `errors / requests` có **mẫu số cùng tập** và không bị tính như trung bình các tỷ lệ.
- [ ] Region thiếu vị trí, thiếu dữ liệu hoặc không có traffic **không được trình bày như 0% lỗi**.
- [ ] Tôi hiểu điểm/circle/heatmap/polygon là **ký hiệu**, không tự chứng minh số người dùng hay mức độ ảnh hưởng.
- [ ] Các layer được cấu hình vừa đủ cho **hiệu năng và khả năng đọc**.
- [ ] Đã kiểm tra **nguồn tile, attribution, mạng, giấy phép, quyền riêng tư và chia sẻ**.
- [ ] Data links sang Explore/Logs/Traces được kiểm tra bằng time range và filters đúng.
- [ ] Dashboard hoặc provisioning đã được lưu và đọc lại theo đúng quyền.

**Bài tập 1 — chọn lớp:** Một hệ thống có 50 data center với tọa độ chính xác và `bytes/s` theo center. Câu hỏi là “site nào đang truyền nhiều nhất?”. Bạn chọn marker, heatmap hay polygon? Bạn sẽ dùng size/color thế nào và cần Table bổ sung không?

**Bài tập 2 — mẫu số:** Từ bảng ở phần 5, tính tỷ lệ 5xx toàn hệ thống. Tại sao không được lấy trung bình bốn tỷ lệ vùng? Nếu region `danang` chỉ có 10 requests và 1 lỗi mà vẫn 10%, bạn phải thay đổi tooltip/điều kiện đủ mẫu ra sao?

**Bài tập 3 — vị trí:** Một dòng GeoJSON có tọa độ `[106.6297, 10.8231]`, còn truy vấn SQL có `latitude=10.8231, longitude=106.6297`. Hai cách có mâu thuẫn không? Hãy giải thích thứ tự tọa độ và tác hại của việc dùng giá trị `(0,0)` cho region thiếu metadata.

**Bài tập 4 — Heatmap:** Bạn có một triệu dòng log chứa `timeout` của service checkout; 60% dòng đến từ một region. Có thể nói 60% requests lỗi đến từ region đó không? Những dữ liệu/phép tính nào còn thiếu?

**Bài tập 5 — Incident drilldown:** Marker Đà Nẵng có màu đỏ `10%`, marker TP.HCM to nhất vì `600 5xx`. Hãy đề xuất một thứ tự điều tra dựa trên mục tiêu giảm lỗi tuyệt đối, và một thứ tự khác khi mục tiêu là xác định SLI bất thường. Nêu cách dùng Explore Prometheus, Loki và Tempo để kiểm chứng cùng region/time range.

**Ghi nhớ:** trong Grafana Geomap, **vị trí** chỉ trả lời “ở đâu”, còn **màu, kích thước, mật độ và hình học vùng** trả lời những câu hỏi **khác nhau**. Một bản đồ đáng tin cần vị trí được xác minh, metric có đơn vị/mẫu số rõ ràng, lớp hiển thị đúng mục đích và đường điều tra sâu đến dữ liệu nguồn.

